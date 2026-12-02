# Sai số, chi phí bộ nhớ và lựa chọn đếm chính xác trong Redis HyperLogLog

## 1. Bài toán: đếm số đối tượng duy nhất

Một nền tảng học trực tuyến muốn báo cáo **số tài khoản khác nhau đã học Redis trong ngày**, thay vì số lượt truy cập. Một tài khoản vào trang 20 lần vẫn đóng góp đúng **một user** cho chỉ số *daily active users* (DAU). Khi có hàng triệu lượt truy cập, giữ toàn bộ ID chỉ nhằm đếm cardinality có thể tốn nhiều bộ nhớ.

**HyperLogLog (HLL)** là cấu trúc xác suất trong Redis dùng để **ước lượng số phần tử phân biệt** (*approximate distinct count*) từ một bản tóm tắt nhỏ. Redis HLL thường có mức sai số chuẩn tương đối xấp xỉ **0,81%**, với phần dữ liệu register ở biểu diễn dense khoảng **12 KiB** cho một key HLL, gần như không phụ thuộc số lượng ID đã quan sát.

Đánh đổi quan trọng: HLL **không giữ danh sách member** để tra cứu hay xóa riêng từng ID và **không bảo đảm kết quả chính xác đến đơn vị**. Nếu hệ thống cần giới hạn đúng 100 suất đăng ký, cấp thưởng chính xác một lần hoặc kiểm toán từng người dùng, cần giải pháp khác.

Bài học thuộc chương **HyperLogLog** của mô-đun Redis. Kiến thức này kết nối với Set, Bitmap, thiết kế key/TTL, Redis Cluster, Java/Jedis và đo hiệu năng.

Sau bài này, bạn sẽ có khả năng:

1. Giải thích cardinality, sai số có dấu, sai số tuyệt đối và độ lệch chuẩn tương đối.
2. Phân biệt mức sai số “khoảng 0,81%” với một giới hạn sai số tối đa.
3. Hiểu bộ nhớ register dense/sparse, cách đo `STRLEN` và `MEMORY USAGE`.
4. Dùng đúng `PFADD`, `PFCOUNT`, `PFMERGE`, đặc biệt khi hợp các cửa sổ thời gian.
5. Lựa chọn HLL, Redis Set, Bitmap hoặc cơ sở dữ liệu theo yêu cầu đếm chính xác.
6. Biết các rủi ro TTL, không thể xóa một element, Redis Cluster, retry và nguồn dữ liệu sai.
7. Tự tổ chức phép đo so sánh sai số, RAM và thời gian xử lý bằng số liệu đại diện.

## 2. Định nghĩa “duy nhất” trước khi chọn cấu trúc

Cho luồng event:

~~~text
1) user=u11, lesson=redis, action=view
2) user=u22, lesson=redis, action=view
3) user=u11, lesson=redis, action=view
4) user=u33, lesson=redis, action=view
5) user=u22, lesson=redis, action=view
~~~

Ở đây có **5 event** nhưng **3 user khác nhau**: `{u11,u22,u33}`.

| Metric | Cần phân biệt theo | Kết quả trên dữ liệu mẫu |
|---|---|---:|
| Page views | Từng event | 5 |
| Distinct users | `userId` | 3 |
| Distinct sessions | `sessionId` | Chưa đủ dữ liệu |
| Distinct user–lesson pairs | Cặp `(userId,lessonId)` | 3 |
| Distinct users trong 7 ngày | Hợp các userId xuất hiện ở 7 ngày | Không nhất thiết bằng tổng DAU |

HLL không biết chuỗi đầu vào là user ID hay session ID. Ứng dụng phải thống nhất **đối tượng được đếm**, cách chuẩn hóa ID, timezone, cửa sổ thời gian, bộ lọc bot, định nghĩa sự kiện hợp lệ và phiên bản metric.

Ví dụ: nếu service A gửi `user-42`, service B gửi `USER-42`, HLL nhận hai chuỗi byte khác nhau. Nếu cùng một người được thay ID sau khi hợp nhất tài khoản, HLL cũng không tự cập nhật lịch sử. Sai định nghĩa ID có thể gây sai lệch lớn hơn nhiều so với sai số vốn có của thuật toán.

**Tính đúng của đầu vào và độ chính xác của bộ ước lượng là hai vấn đề khác nhau.** Một HLL có sai số thống kê nhỏ vẫn trả lời sai câu hỏi nếu producer gửi không đúng dữ liệu nghiệp vụ.

## 3. Nguyên lý HLL: bản tóm tắt thay vì danh sách ID

Redis Set giữ từng member như `u11`, `u22`. Redis HLL dùng phép băm (hash) và các **register** để thu được thông tin thống kê liên quan tới cardinality. Một element được băm để quyết định register và quan sát đặc điểm các bit của giá trị băm, thay vì lưu ID nguyên vẹn.

~~~mermaid
flowchart LR
  A["Luồng ID: u11, u22, u11, u33..."] --> B["Hash + cập nhật register"]
  B --> C[("Redis HyperLogLog")]
  C --> D["PFCOUNT: ước lượng distinct"]
  A --> E[("Redis Set: lưu các member")]
  E --> F["SCARD: đếm chính xác"]
~~~

Có thể hình dung:

1. Mỗi ID được ánh xạ thành một giá trị băm.
2. Một phần bit chọn register; phần còn lại mang thông tin thống kê.
3. Redis cập nhật tóm tắt nếu thông tin mới có ích cho register đó.
4. Bộ ước lượng tổng hợp các register và áp dụng hiệu chỉnh để suy ra số ID phân biệt.

Đây là mô tả trực giác, không phải toàn bộ thuật toán hay công thức hiệu chỉnh của Redis. Điểm cần ghi nhớ là **không có bảng ánh xạ register → danh sách ID**. Do đó, HLL không thể hỗ trợ `SISMEMBER`, liệt kê member hoặc `SREM` như Redis Set.

### 3.1. HLL được lưu dưới Redis String nội bộ

Redis HLL được biểu diễn dưới dạng một dữ liệu nhị phân đặc biệt trong Redis String. Vì vậy `TYPE hll-key` thường trả `string`, **không phải `hyperloglog`**.

Không dùng `SET`, `APPEND`, `SETRANGE` hoặc `INCR` trên key đã dành cho HLL; thao tác như vậy có thể làm hỏng định dạng HLL. Hãy giữ namespace key HLL riêng và chỉ dùng những lệnh `PF*` phù hợp.

Nếu một key String chứa JSON thông thường mà bị gọi `PFCOUNT`, Redis có thể báo lỗi do dữ liệu không phải cấu trúc HLL hợp lệ. Chỉ xem kết quả `TYPE = string` **không đủ** xác nhận key là HLL hợp lệ.

## 4. Sai số 0,81%: hiểu đúng khái niệm thống kê

### 4.1. Độ lệch chuẩn tương đối không phải sai số tối đa

Redis HLL thường sử dụng **16.384 register** (`2^14`). Mức *relative standard error* (RSE) lý thuyết theo mô hình HyperLogLog thông dụng xấp xỉ:

\[
\mathrm{RSE} \approx \frac{1.04}{\sqrt{m}}
\]

Với `m = 16.384`:

\[
\frac{1.04}{128} = 0.008125 \approx 0.8125\%.
\]

Đây là **độ lệch chuẩn tương đối gần đúng của estimator**, không phải một bảo đảm rằng mọi kết quả nằm trong khoảng ±0,81% so với giá trị thật. Một kết quả cụ thể có thể sai ít hơn hoặc nhiều hơn. Hiệu chỉnh đối với tập nhỏ và điều kiện dữ liệu thực tế còn khiến phân bố sai số khác một mô hình đơn giản.

Nếu biết cardinality thật `N > 0` và số ước lượng `\hat N`, định nghĩa:

\[
\text{Sai số có dấu} = \hat N-N
\]
\[
\text{Sai số tương đối} = \frac{\hat N-N}{N}\times100\%.
\]

Sai số âm nghĩa là ước lượng thấp hơn số thật; dương nghĩa là cao hơn. Không chia cho 0 khi tập thật rỗng: phải xử lý trường hợp `N=0` riêng.

### 4.2. Sai số tuyệt đối tăng theo quy mô N

Dùng RSE 0,8125% để minh họa **mức độ lệch chuẩn tuyệt đối tham khảo**, không phải biên cứng:

| Distinct thật N | Độ lệch chuẩn tuyệt đối gần đúng `0,008125 × N` |
|---:|---:|
| 1.000 | Khoảng 8 |
| 10.000 | Khoảng 81 |
| 100.000 | Khoảng 813 |
| 1.000.000 | Khoảng 8.125 |
| 10.000.000 | Khoảng 81.250 |

Nếu số user thật là 100.000 mà HLL trả **99.540** (ví dụ giả định), sai số có dấu là `-460`, tức `-0,46%`. Sai số đó nhỏ hơn 0,8125% trong một lần đo, nhưng **không chứng minh lần sau cũng nằm trong phạm vi này**.

Với một hệ thống thanh toán, lệch vài chục hoặc vài nghìn người có thể không chấp nhận được. Với một dashboard marketing hiển thị xu hướng hàng triệu khách truy cập, sai số xác suất cùng tỷ lệ có thể phù hợp nếu đã được phê duyệt trong hợp đồng báo cáo.

### 4.3. Đếm đúng với dữ liệu nhỏ không biến HLL thành Set

Với ba ID `u11,u22,u33`, `PFCOUNT` thường trả 3. Redis có các cơ chế biểu diễn và hiệu chỉnh cho miền cardinality nhỏ. Nhưng vẫn phải hiểu:

- HLL không có bảo đảm đếm chính xác từng ID trong mọi trường hợp.
- Một ID mới có thể không làm thay đổi register và không làm tăng `PFCOUNT`.
- Kết quả `PFCOUNT` bằng số thật ở một bộ dữ liệu nhỏ **không phải phép chứng minh thuật toán là chính xác**.
- Không thể suy ra một ID cụ thể từng xuất hiện chỉ từ cardinality ước lượng.

### 4.4. Xu hướng nhỏ có thể bị che bởi nhiễu ước lượng

Ví dụ giả định:

~~~text
Hôm qua:  PFCOUNT ≈ 1.000.000
Hôm nay:  PFCOUNT ≈ 1.003.000

Chênh lệch quan sát ≈ +0,3%
~~~

Mức thay đổi 0,3% nhỏ hơn RSE tham khảo của một phép ước lượng. **Không nên tuyên bố chắc chắn mức tăng thật là 0,3% chỉ từ hai số HLL** nếu chưa đánh giá độ bất định, tính tương quan của ước lượng, dữ liệu ingestion và các yếu tố mùa vụ.

Nếu cần phát hiện thay đổi rất nhỏ, hãy đối chiếu với nguồn đếm chính xác, thử nghiệm nhiều bộ dữ liệu hoặc sử dụng phương pháp thống kê/ước lượng khác được kiểm định phù hợp.

**Không lấy hiệu hai `PFCOUNT` làm số user mới chính xác**, đặc biệt khi số lượng đầu vào lớn nhưng phần thay đổi nhỏ.

## 5. Bộ nhớ của Redis HLL: sparse, dense và chi phí toàn hệ thống

### 5.1. Vì sao thường nghe “khoảng 12 KiB”?

Với **16.384 register**, mỗi register dùng **6 bit** ở dạng dense:

\[
16.384 \times 6\ \mathrm{bit} = 98.304\ \mathrm{bit}
= 12.288\ \mathrm{byte} = 12\ \mathrm{KiB}.
\]

Đây là kích thước vùng register dense, **không phải tổng RAM chính xác của một Redis key**. Header, key name, metadata và allocator vẫn có chi phí bổ sung.

Khi ít dữ liệu, HLL có thể ở dạng **sparse** nhỏ hơn nhiều so với dense. Khi lượng thông tin tăng, Redis có thể chuyển sang dense. Đối với một HLL, số ID tăng từ hàng nghìn lên hàng triệu **không làm kích thước register tăng tỷ lệ tuyến tính như việc lưu tất cả member**.

### 5.2. Đừng nhầm độ dài payload với RAM và cardinality

| Lệnh/chỉ số | Giá trị đo | Không có nghĩa là |
|---|---|---|
| `PFCOUNT key` | Cardinality ước lượng | Số ID chắc chắn chính xác |
| `STRLEN key` | Byte của String biểu diễn HLL | Số ID hay độ dài của ID gốc |
| `MEMORY USAGE key` | RAM Redis ước lượng cho key/value | Tổng RAM của toàn bộ deployment |
| `INFO memory` | Thông tin bộ nhớ của Redis instance | Chỉ bộ nhớ của một HLL |
| `DBSIZE` | Số Redis key trong database hiện tại | Tổng distinct member HLL |

Không so sánh trực tiếp `PFCOUNT = 1.000.000` với `STRLEN ≈ 12.000` như thể một trong hai sai. Chúng đo hai đại lượng hoàn toàn khác nhau.

### 5.3. Mỗi key HLL có bộ nhớ riêng

Kích thước gần cố định chỉ có ý nghĩa **cho một HLL**, không phải cho vô hạn key.

| Số HLL đã ở dạng dense | Phần register ước tính (chưa overhead) |
|---:|---:|
| 1 | 12 KiB |
| 100 | 1.200 KiB (~1,17 MiB) |
| 1.000 | 12.000 KiB (~11,72 MiB) |
| 10.000 | 120.000 KiB (~117,19 MiB) |

Nếu hệ thống tạo HLL cho từng user × từng bài × từng ngày, tổng key có thể bùng nổ. Phải thiết kế **số key, thời gian lưu, kích thước namespace và chính sách hết hạn** trước khi kết luận HLL luôn rẻ.

### 5.4. So sánh với Set và Bitmap

| Cấu trúc | Cardinality | Membership | Dữ liệu lưu | Đặc tính bộ nhớ |
|---|---|---|---|---|
| **HLL** | Ước lượng | Không hỗ trợ tra cứu ID | Registers/sketch | Gần cố định theo số distinct |
| **Redis Set** | Chính xác với member đang lưu | `SISMEMBER` | Danh sách member | Tăng theo số và kích thước ID |
| **Bitmap** | Chính xác nếu offset không va chạm | `GETBIT` theo ID số | Dãy bit đến offset lớn nhất | Gọn khi ID dày đặc; tốn khi ID thưa/lớn |
| **Database** | Có thể đếm chính xác theo truy vấn | Theo schema/index | Bản ghi và chỉ mục | Tùy dữ liệu, index, lưu trữ và query |

Với vài chục member nhỏ, một Redis Set có thể là lựa chọn đơn giản và hợp lý hơn. Với hàng triệu UUID chỉ cần distinct xấp xỉ, HLL đặc biệt hấp dẫn. Với số nguyên từ 0 đến 1 triệu và cần membership chính xác, Bitmap cũng đáng đánh giá.

## 6. PFADD: ghi phần tử vào bộ ước lượng

### 6.1. Cú pháp và thực hành

~~~redis
PFADD key element [element ...]
~~~

Thử trên Redis học tập:

~~~redis
DEL app:lab:hll:visitors:day1
PFADD app:lab:hll:visitors:day1 u11 u22 u33
PFCOUNT app:lab:hll:visitors:day1
PFADD app:lab:hll:visitors:day1 u22
PFCOUNT app:lab:hll:visitors:day1
~~~

Trên dữ liệu nhỏ, số ước lượng có thể trùng 3 ở cả hai lần đọc. Việc gửi `u22` lần thứ hai không làm HLL lưu thêm một bản sao ID; HLL vốn không lưu các ID như Set.

### 6.2. Hiểu đúng phản hồi PFADD

`PFADD` trả:

- `1` nếu **ít nhất một register nội bộ đã bị thay đổi**;
- `0` nếu không register nào thay đổi.

**Nó không trả số ID mới** theo nghĩa `SADD` của Redis Set. ID thực sự mới vẫn có thể không làm thay đổi register, nên `PFADD == 0` **không chứng minh ID đã tồn tại**.

Sai lầm nghiêm trọng:

~~~text
if PFADD key userId == 1:
    cấp thưởng đăng nhập lần đầu
~~~

Không được dùng HLL để xác định sự kiện lần đầu cần chính xác. Nếu cần trao thưởng đúng một lần, sử dụng unique constraint, Redis Set với logic nguyên tử hoặc một hệ thống giao dịch có thẩm quyền.

### 6.3. Idempotency không đồng nghĩa exactly-once

Gửi lại cùng ID không làm số distinct có ý nghĩa tăng thêm theo cách đếm lặp event. Nhưng điều này chỉ nói về **trạng thái HLL**, không bảo đảm thông điệp chưa bị xử lý lặp ở cơ sở dữ liệu, thanh toán hay hệ thống thông báo.

Nếu client timeout sau `PFADD`, retry là chấp nhận được cho mục tiêu **ước lượng distinct**, nhưng không thể suy ra từ phản hồi liệu lần trước đã được Redis xử lý hay chưa.

## 7. PFCOUNT: đếm một HLL hoặc hợp nhiều HLL

### 7.1. Một key

~~~redis
PFCOUNT app:lab:hll:visitors:day1
TYPE app:lab:hll:visitors:day1
STRLEN app:lab:hll:visitors:day1
MEMORY USAGE app:lab:hll:visitors:day1
~~~

`PFCOUNT` trả số distinct **ước lượng**. Nếu key chưa tồn tại, nó trả 0. Nếu key đang là String không đúng định dạng HLL, lệnh có thể báo lỗi.

Một lưu ý vận hành: `PFCOUNT` với một HLL có thể **cập nhật cache cardinality bên trong biểu diễn HLL** để lần đọc tiếp theo nhanh hơn. Do đó, không nhất thiết hoàn toàn “read-only” ở mức nội bộ, dù ứng dụng không thấy một member nào bị thay đổi. Điều này không làm kết quả trở thành chính xác.

### 7.2. Nhiều key: đếm hợp, không cộng các ngày

Cú pháp:

~~~redis
PFCOUNT key1 key2 [key3 ...]
~~~

Chuẩn bị hai HLL:

~~~redis
DEL app:lab:hll:day1 app:lab:hll:day2
PFADD app:lab:hll:day1 u11 u22 u33
PFADD app:lab:hll:day2 u22 u33 u44
PFCOUNT app:lab:hll:day1
PFCOUNT app:lab:hll:day2
PFCOUNT app:lab:hll:day1 app:lab:hll:day2
~~~

Tập thật:

~~~text
Ngày 1: {u11, u22, u33}, 3 người khác nhau
Ngày 2: {u22, u33, u44}, 3 người khác nhau

Tổng distinct theo ngày = 3 + 3 = 6 user-ngày
Distinct của hợp 2 ngày = 4 user (u11,u22,u33,u44)
~~~

`PFCOUNT day1 day2` **ước lượng cardinality của hợp**, không phải tổng số hai số đếm riêng lẻ. Với ví dụ nhỏ này, kết quả thường gần hoặc bằng 4, nhưng về bản chất vẫn là ước lượng.

Không được cộng DAU của bảy ngày rồi công bố đó là weekly unique users nếu người dùng có thể quay lại ở nhiều ngày.

### 7.3. Độ phức tạp và cache

`PFCOUNT` với một HLL có chi phí nhỏ, giới hạn bởi sketch có dung lượng nhỏ, và có thể dùng giá trị cached. Khi truyền nhiều key, Redis phải kết hợp các HLL và tổng công việc tăng theo **số key**.

Một lời gọi `PFCOUNT` với hàng nghìn HLL có thể tạo tải đáng kể nếu thực hiện liên tục. Với dashboard, cân nhắc tiền tính HLL tổng hợp hoặc cache kết quả có cơ chế invalidation, TTL và xử lý dữ liệu muộn.

## 8. PFMERGE: lưu hợp nhiều HLL

Cú pháp:

~~~redis
PFMERGE destkey sourcekey [sourcekey ...]
~~~

`PFMERGE` kết hợp các sketch nguồn và ghi kết quả thành HLL đích để dùng lại. Khác với `PFCOUNT key1 key2` chỉ trả số đếm, `PFMERGE` **tạo hoặc cập nhật key đích**.

~~~redis
DEL app:lab:hll:union
PFMERGE app:lab:hll:union app:lab:hll:day1 app:lab:hll:day2
PFCOUNT app:lab:hll:union
TYPE app:lab:hll:union
~~~

Nếu hai ngày có tập nguồn như trên, HLL đích ước lượng gần 4 distinct users.

**Những giới hạn không thể bỏ qua:**

1. Chỉ merge các HLL dùng **cùng định nghĩa và chuẩn hóa ID**, cùng phạm vi metric cần hợp.
2. Một HLL tổng hợp **không tự theo dõi** source sau lệnh `PFMERGE`. Nếu ngày 1 nhận thêm event muộn, cần cập nhật hoặc tính lại bản tổng hợp.
3. PFMERGE không cung cấp phép trừ: không thể dùng một lệnh để “bỏ tác động của ngày cũ” khỏi sketch union.
4. Chọn key đích riêng, kiểm soát TTL/retention, không vô tình ghi đè HLL nguồn.
5. Nếu nguồn nằm ở nhiều hash slot trong Redis Cluster, lệnh nhiều key có thể gặp `CROSSSLOT`.

### 8.1. Cửa sổ 7 ngày và late events

~~~text
hll:daily:2026-11-23
hll:daily:2026-11-24
hll:daily:2026-11-25
...
hll:daily:2026-11-29
~~~

Đếm unique 7 ngày có thể dùng `PFCOUNT` với 7 key hoặc `PFMERGE` chúng vào một HLL tổng hợp rồi `PFCOUNT`. Khi một ngày hết hạn, không thể trừ HLL đó khỏi union; phải tính lại hợp từ các ngày còn hiệu lực.

Nếu một ngày nhận event muộn sau khi sketch tuần được tạo, sketch tổng hợp có thể stale. Cần cơ chế rebuild hoặc update phù hợp với quy tắc đóng cửa sổ dữ liệu.

## 9. Khi nào bắt buộc đếm chính xác?

### 9.1. Những quyết định không được dựa vào ước lượng HLL

Dùng nguồn đếm chính xác khi:

- Giới hạn **100 suất** một khóa học: user thứ 101 phải bị từ chối.
- Tính tiền theo **số tài khoản duy nhất** trong hóa đơn có yêu cầu đối soát.
- Cấp thưởng hoặc chứng chỉ **đúng một lần** cho user.
- Kiểm tra user đã đăng ký, đã mua hay có quyền truy cập.
- Kiểm toán, xử lý tranh chấp hoặc truy tìm từng ID cụ thể.
- Cần xóa một user cụ thể hoặc hiệu chỉnh trạng thái thành viên.

HLL không trả membership, không xóa riêng element và cho kết quả gần đúng. Tiết kiệm RAM không thể thay thế tính đúng của ràng buộc nghiệp vụ.

### 9.2. Redis Set: đếm và truy vấn chính xác từng member

~~~redis
DEL app:lab:exact:course
SADD app:lab:exact:course u11 u22 u33
SCARD app:lab:exact:course
SISMEMBER app:lab:exact:course u22
SREM app:lab:exact:course u22
SCARD app:lab:exact:course
~~~

`SCARD` trả chính xác số member **đang lưu trong Set**. `SISMEMBER` kiểm tra một ID và `SREM` xóa member đó. Bộ nhớ tăng theo cardinality và kích thước member, nhưng Set cung cấp những chức năng HLL không có.

**Quan trọng:** Set không tự giải quyết race condition “chỉ thêm nếu còn chỗ”. Hai client có thể cùng thấy `SCARD = 99` rồi cùng thêm, vượt 100 chỗ. Cần một thao tác check-and-add nguyên tử bằng script/transaction hoặc nguồn database có transaction/constraint.

### 9.3. Bitmap: chính xác khi offset không va chạm

Nếu user có ID số nguyên liên tục, ổn định, giới hạn miền:

~~~redis
DEL app:lab:exact:bitmap
SETBIT app:lab:exact:bitmap 11 1
SETBIT app:lab:exact:bitmap 22 1
SETBIT app:lab:exact:bitmap 33 1
BITCOUNT app:lab:exact:bitmap
GETBIT app:lab:exact:bitmap 22
~~~

`BITCOUNT` đếm số bit 1 **chính xác**. Nhưng nếu hai user cùng được gán một offset (chẳng hạn do `hash(uuid) % N`), số user bị đếm thiếu. Offset rất lớn cũng làm Redis String nở ra đến byte chứa offset đó, kể cả chỉ có một bit 1.

Bitmap thường hiệu quả khi miền ID **dày đặc** và ánh xạ ID → offset được duy trì chính xác; Set thích hợp hơn khi dùng UUID bất kỳ và cần lấy lại danh sách ID.

### 9.4. Database COUNT(DISTINCT) và unique constraint

Trên kho sự kiện có dữ liệu hợp lệ, có thể dùng truy vấn khái niệm:

~~~sql
SELECT COUNT(DISTINCT user_id)
FROM learning_events
WHERE event_day = DATE '2026-11-29'
  AND event_type = 'LESSON_COMPLETED';
~~~

Kết quả có thể chính xác với những bản ghi và điều kiện mà transaction đọc nhìn thấy. Đổi lại, chi phí query trên dữ liệu lớn có thể cao và cần partition/index/materialized aggregate.

Khi phải **ngăn ghi trùng**, unique constraint trên khóa nghiệp vụ ở database thường quan trọng hơn việc chỉ đếm distinct sau khi ghi. Với thanh toán hoặc dữ liệu không thể tái dựng, nguồn giao dịch có thẩm quyền nên quyết định correctness; Redis HLL có thể làm dashboard gần đúng.

### 9.5. Ma trận lựa chọn

| Yêu cầu | HLL | Set | Bitmap | DB/nguồn sự thật |
|---|---|---|---|---|
| DAU/UV rất lớn, chấp nhận sai số thống kê | **Rất phù hợp** | Có thể tốn RAM | Phù hợp nếu ID dày đặc | Dùng để thẩm định/đối chiếu |
| Cardinality chính xác tới từng ID | Không | Có | Có nếu offset không va chạm | Có theo schema và transaction |
| Tra user đã có hay chưa | Không | Có | Có | Có |
| Xóa đúng một ID | Không | Có | Có thể clear bit | Có |
| Hợp cửa sổ ngày/tuần | Có, kết quả gần đúng | Có, kết quả chính xác | BITOP khi mapping đồng nhất | Có thể aggregate |
| ID dạng UUID thưa | Rất phù hợp để đếm | Phù hợp | Cần dense mapping | Phù hợp |
| Giới hạn suất, tiền, audit | Không dùng làm nguồn quyết định | Có thể hỗ trợ, cần atomicity | Có thể hỗ trợ, cần atomicity | Thường cần transaction/constraint |
| Liệt kê ID | Không | Có | Phải duyệt và map ngược | Có |

## 10. HLL không hỗ trợ phép xóa hoặc phép trừ chính xác

Xét hai nhóm:

~~~text
A = {u11, u22, u33}
B = {u22, u33, u44}

|A| = 3
|B| = 3
|A ∪ B| = 4
|A ∩ B| = 2
~~~

HLL hỗ trợ **ước lượng cardinality của hợp** bằng `PFCOUNT A B` hoặc `PFMERGE`. Nó không trả ra các member trong giao hoặc một số đếm giao chính xác.

Theo lý thuyết tập hợp:

\[
|A \cap B| = |A| + |B| - |A \cup B|.
\]

Nếu thay cả ba đại lượng bằng **ước lượng HLL**, sai số có thể bị khuếch đại khi giao nhỏ so với hai tập lớn. Ví dụ hai tập mỗi tập gần một triệu ID nhưng chỉ có vài nghìn ID chung: sai số tuyệt đối ở các ước lượng lớn có thể cùng cỡ với lượng giao cần đo. Không xem phép trừ đó là đếm giao chính xác.

**Không có lệnh `PFREM`** để loại bỏ một element khỏi HLL. Nếu một user yêu cầu xóa dữ liệu, hoặc một loạt bot/event bị xác định không hợp lệ, ứng dụng thường phải:

1. **Tái dựng HLL** từ nguồn event đã lọc hợp lệ.
2. Hoặc chờ hết retention và tạo các cửa sổ mới theo chính sách, nếu phù hợp.
3. Hoặc dùng Set/DB làm cấu trúc chính nếu cần xóa ID thường xuyên.

Không được suy rằng HLL tự động “ẩn danh tuyệt đối” hoặc miễn mọi yêu cầu quản trị dữ liệu chỉ vì không thể liệt kê từng member. Chính sách quyền riêng tư phụ thuộc toàn bộ hệ thống, log, nguồn dữ liệu và quy định áp dụng.

## 11. Key design, TTL và cửa sổ thời gian

### 11.1. Tên key phải cho biết đo cái gì

~~~text
hll:<env>:<metric>:<tenant>:<window>:v<schema-version>

hll:prod:daily-active-users:tenant42:2026-11-29:v1
hll:prod:unique-lesson-viewers:tenant42:lesson77:2026-11-29:v1
hll:prod:unique-buyers:tenant42:2026-W48:v1
~~~

Cần xác định:

- Element là `userId`, `sessionId` hay cặp ghép có định dạng ổn định?
- Có tách tenant không?
- Cửa sổ là ngày UTC, ngày theo timezone doanh nghiệp hay ngày của mỗi user?
- Event muộn còn được ghi vào cửa sổ cũ hay không?
- Khi thay bộ lọc bot hoặc định nghĩa metric, có cần tạo `v2` thay vì trộn dữ liệu?
- Key HLL tổng hợp tồn tại bao lâu, có thể tái dựng từ nguồn nào?

Dùng userId đã chuẩn hóa, không nhúng email/token hay dữ liệu bí mật vào **tên key**; cân nhắc logging/ACL đối với những ID được truyền trong request.

### 11.2. TTL là của toàn bộ HLL key

~~~redis
PFADD app:lab:hll:daily:day1 u11 u22
EXPIRE app:lab:hll:daily:day1 604800
TTL app:lab:hll:daily:day1
PFADD app:lab:hll:daily:day1 u33
TTL app:lab:hll:daily:day1
~~~

`PFADD` trên HLL đang tồn tại thông thường **không tự gia hạn TTL**. Nếu HLL hết hạn và được tạo lại bằng `PFADD`, key mới không tự có TTL. Hai lệnh `PFADD` và `EXPIRE` gửi riêng có thể gặp khoảng lỗi nếu client mất kết nối ở giữa.

Với metric theo ngày, thiết kế **hạn hết hiệu lực tuyệt đối** cùng cửa sổ retention thay vì làm mới TTL 7 ngày sau mọi event. Nếu cần ghi và đặt TTL nguyên tử, có thể dùng script/transaction phù hợp với key và quy tắc nghiệp vụ.

### 11.3. Sự kiện muộn và dữ liệu đã chốt

Cần quyết định một event xảy ra 23:59 UTC nhưng đến pipeline sau nửa đêm được ghi vào **ngày event** hay **ngày xử lý**. Đó là một phần của hợp đồng DAU.

Nếu ngày cũ nhận sự kiện muộn sau khi đã tạo HLL tuần, bản union tuần có thể **stale**. Lập kế hoạch rebuild/refresh. Nếu key ngày đã hết TTL, không tự tạo lại key không TTL ngoài chính sách; có thể phải xử lý dữ liệu bù ở kho nguồn.

## 12. Redis Cluster và các phép hợp nhiều key

`PFADD key ...` và `PFCOUNT key` làm việc với **một key**. Trên Redis Cluster, client cluster định tuyến theo hash slot.

`PFCOUNT key1 key2 ...` và `PFMERGE dest key1 key2 ...` lại sử dụng **nhiều key**. Redis Cluster yêu cầu các key liên quan cùng hash slot; khác slot có thể báo `CROSSSLOT`.

Ví dụ nhóm các ngày của **cùng tenant**:

~~~text
hll:daily:{tenant42}:2026-11-28
hll:daily:{tenant42}:2026-11-29
hll:weekly:{tenant42}:2026-W48
           ^--------^
           cùng hash tag
~~~

Có thể kiểm tra bằng:

~~~redis
CLUSTER KEYSLOT hll:daily:{tenant42}:2026-11-28
CLUSTER KEYSLOT hll:daily:{tenant42}:2026-11-29
~~~

Các key cùng tag có cùng slot. Nhưng gom toàn bộ mọi tenant vào một tag cố định như `{all-hll}` gây điểm nóng, làm giảm phân tán tải. Với tenant lớn, cần cân bằng giữa khả năng merge trên server và phân hoạch dữ liệu.

Nếu các HLL nguồn đã nằm ở các node/slot khác nhau, không thể giả định một `PFCOUNT` multi-key sẽ tự tổng hợp phân tán. Cần thiết kế cách tổng hợp khác được kiểm thử, có thể liên quan đến định tuyến, tái dựng nguồn hoặc thư viện sketch hỗ trợ quy trình thích hợp.

## 13. Java/Jedis: ví dụ đếm theo ngày và hợp hai ngày

Ví dụ giả định Redis lab chạy tại `127.0.0.1:6379`, client có quyền thao tác và dự án dùng Jedis tương thích.

~~~java
import redis.clients.jedis.Jedis;

public class HyperLogLogDemo {
    private static final String DAY1 = "app:lab:hll:java:day1";
    private static final String DAY2 = "app:lab:hll:java:day2";
    private static final String UNION = "app:lab:hll:java:union";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(DAY1, DAY2, UNION);

            long changed = jedis.pfadd(DAY1, "u11", "u22", "u33");
            long changedDuplicate = jedis.pfadd(DAY1, "u22");
            jedis.pfadd(DAY2, "u22", "u33", "u44");

            long day1Estimate = jedis.pfcount(DAY1);
            long day2Estimate = jedis.pfcount(DAY2);
            long unionEstimate = jedis.pfcount(DAY1, DAY2);

            jedis.pfmerge(UNION, DAY1, DAY2);
            long mergedEstimate = jedis.pfcount(UNION);

            System.out.println("PFADD changed registers: " + changed);
            System.out.println("PFADD duplicate changed: " + changedDuplicate);
            System.out.println("Day 1 estimate: " + day1Estimate);
            System.out.println("Day 2 estimate: " + day2Estimate);
            System.out.println("Union estimate: " + unionEstimate);
            System.out.println("Merged estimate: " + mergedEstimate);

            jedis.del(DAY1, DAY2, UNION); // Chỉ dọn key lab.
        }
    }
}
~~~

Các API hoặc overload có thể khác nhau giữa phiên bản Jedis. Trong production cần cấu hình connection pool, timeout, ACL/TLS, phương án retry và client hỗ trợ Redis Cluster nếu có clustering.

**Đọc đúng ý nghĩa:** `changed` và `changedDuplicate` phản ánh register có thay đổi không, **không trả số user mới**. `unionEstimate` ước lượng hợp hai ngày, không phải tổng `day1Estimate + day2Estimate`. `PFMERGE` tạo key tổng hợp phải được quản lý TTL riêng.

### 13.1. Chuẩn hóa đầu vào ở Java

Mọi dịch vụ phải gửi **cùng chuỗi byte cho cùng ID logic**. Nếu service A gửi `"USER-42"` và service B gửi `"user-42"`, HLL sẽ xem chúng là hai element khác byte, trừ khi producer chủ động chuẩn hóa theo hợp đồng ID.

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

String userId = "user-42";
String canonical = Normalizer.normalize(
    userId.trim(), Normalizer.Form.NFC
);
byte[] bytes = canonical.getBytes(StandardCharsets.UTF_8);
~~~

Lựa chọn lower-case hay không là **quy tắc ID nghiệp vụ**, không thể áp dụng tùy ý với mọi loại định danh. Không trộn email, UUID, session ID và user ID trong cùng metric.

## 14. Kiểm chứng sai số và bộ nhớ bằng thí nghiệm

### 14.1. So sánh trên cùng tập dữ liệu

Tạo hai key lab:

~~~text
app:lab:benchmark:hll   -> PFADD từng ID
app:lab:benchmark:set   -> SADD cùng ID
~~~

Sau khi nạp danh sách ID, kể cả những event lặp, đo:

~~~redis
PFCOUNT app:lab:benchmark:hll
SCARD app:lab:benchmark:set
STRLEN app:lab:benchmark:hll
MEMORY USAGE app:lab:benchmark:hll
MEMORY USAGE app:lab:benchmark:set
INFO memory
~~~

`SCARD` là số member chính xác **với dữ liệu đang lưu**; `PFCOUNT` là ước lượng. `STRLEN` của HLL là byte bản tóm tắt, không phải số ID. `MEMORY USAGE` phản ánh overhead và cấp phát thực tế của Redis.

### 14.2. Các biến cần khảo sát

| Thử nghiệm | Điều cần quan sát |
|---|---|
| 100, 10.000, 100.000, 1.000.000 ID | Sai số và RAM theo cardinality |
| ID ngắn, UUID, chuỗi UTF-8 | Chi phí Set; chuẩn hóa ID |
| 1×, 10×, 100× event trùng lặp | Distinct khác tổng event |
| Hai ngày trùng user một phần | Union khác tổng distinct ngày |
| Nhiều HLL sparse và dense | Kích thước từng HLL thay đổi |
| HLL theo tenant/ngày/lesson | Tổng số key và retention |
| PFCOUNT nhiều key trong Cluster | Hash slot, độ trễ và hotspot |

Thử **nhiều tập ID khác nhau** ở cùng cardinality để có phân bố sai số, không chỉ một lần chạy tình cờ trùng giá trị thật. Báo cáo cả sai số có dấu và trị tuyệt đối; cân nhắc p95 sai số và p95 latency là **hai chỉ số khác nhau**.

Công thức cho mỗi phép thử với `N_i > 0`:

\[
e_i = \frac{\hat{N_i}-N_i}{N_i}.
\]

Đối với case `N=0`, chỉ báo giá trị ước lượng và trạng thái key thay vì chia phần trăm cho 0.

### 14.3. Kết quả minh họa, không phải benchmark đã chạy

~~~text
Set cardinality:      1.000.000  (số thật trong test)
PFCOUNT:                999.700  (ví dụ giả định)
Sai số:                     -300  (-0,03%)
HLL register dense:       12 KiB + overhead
RAM của Set:           tùy ID, Redis version và allocator
~~~

Đây là **số liệu giả định để giải thích cách báo cáo**, không phải kết quả benchmark thực. Khi thử trên hệ thống thật, ghi rõ phiên bản Redis, cấu hình, kiểu key, số key, TTL, memory, CPU, network bytes và latency p95/p99.

### 14.4. Chẩn đoán trong vận hành

Nếu có quyền phù hợp:

~~~redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
TTL app:lab:hll:visitors:day1
MEMORY USAGE app:lab:hll:visitors:day1
~~~

`SLOWLOG` phản ánh thời gian thực thi lệnh trên Redis khi vượt ngưỡng, không bao gồm toàn bộ thời gian chờ network hoặc connection pool phía Java. Hãy đo độ trễ từ ứng dụng và server; theo dõi số key HLL, TTL, byte và tỷ lệ lỗi ingestion.

## 15. Sai sót thường gặp và cách xử lý

| Triệu chứng | Giải thích | Biện pháp |
|---|---|---|
| PFCOUNT khác số thật | Đây là estimator có sai số thống kê | Xác định tolerance; kiểm chứng với Set/DB |
| PFADD trả 0 với ID mới | Không register nào thay đổi | Không xem phản hồi như phép membership |
| Số DAU cao bất thường | Trộn ID, user nhiều định danh, bot hoặc sai timezone | Chuẩn hóa nguồn và định nghĩa metric |
| Unique tuần bằng tổng unique ngày | Đã cộng từng ngày thay vì hợp | `PFCOUNT` nhiều HLL hoặc `PFMERGE` |
| Cần xóa một user khỏi HLL | HLL không hỗ trợ xóa element | Rebuild từ nguồn hoặc dùng Set/DB |
| PFCOUNT trả 0 sau khi từng có dữ liệu | Key đã hết TTL/xóa/sai tên | Kiểm tra key, retention, pipeline |
| PFCOUNT báo lỗi định dạng | Key bị dùng làm String/JSON thường | Tách namespace, không sửa raw bytes HLL |
| CROSSSLOT khi PFMERGE | Nguồn và đích khác hash slot | Hash tag hoặc chiến lược hợp khác |
| RAM vẫn tăng nhanh | Rất nhiều HLL/key, retention dài | Ước lượng số key × size và đo thực tế |
| Dashboard kết luận tăng trưởng nhỏ quá chắc chắn | Chênh lệch gần nhiễu estimator | Dùng sai số, xác minh bằng số liệu chính xác |
| Giới hạn 100 chỗ bằng PFCOUNT | Ước lượng không đáp ứng ràng buộc cứng | Dùng DB/Set + atomic check-and-add |
| User đã xóa vẫn ảnh hưởng báo cáo | Sketch không thể loại riêng ID | Rebuild, version metric, thực thi chính sách retention |

## 16. Tình huống thiết kế thực tế

### 16.1. Dashboard DAU/WAU

Một website ghi `userId` vào HLL theo ngày và dùng union để ước lượng WAU. Người quản lý chấp nhận sai số thống kê đã mô tả rõ, vì quyết định chỉ dựa trên xu hướng tổng quát.

Cần kiểm tra: định nghĩa active user, bot filtering, sự kiện đến trễ, retention, sự đồng nhất của ID sau hợp nhất tài khoản và sai số thực nghiệm. Nếu cùng chỉ số đó được dùng để quyết toán hóa đơn, phải có nguồn đếm chính xác riêng.

### 16.2. 100 suất đăng ký

Một khóa học còn đúng một chỗ. Không thể dùng `PFCOUNT` để biết chắc người đăng ký tiếp theo có làm vượt sức chứa hay không. Phương án đúng phải kiểm soát membership và sức chứa **nguyên tử**, thường bằng cơ sở dữ liệu có transaction/unique constraint hoặc Redis Set cùng script check-and-add có điều kiện và nguồn sự thật phù hợp.

### 16.3. Thống kê 30 ngày

Có 30 HLL theo ngày. Để biết số người dùng có mặt trong ít nhất một ngày, phải lấy hợp, không cộng 30 ước lượng. Nếu muốn cửa sổ trượt, khi ngày cũ rời cửa sổ phải xây lại hợp từ 29 ngày còn lại và ngày mới; HLL không có phép trừ một sketch khỏi union.

### 16.4. So sánh overlap của hai nhóm

Hai tập mỗi tập gần một triệu ID nhưng chỉ vài nghìn ID chung. Phép tính `|A| + |B| - |A∪B|` dùng các ước lượng có thể sai rất lớn về tỷ lệ ở phần giao. Nếu cần số giao chính xác, dùng dữ liệu gốc, Set hoặc phương pháp chuyên dụng được đánh giá sai số cho bài toán overlap.

### 16.5. Quyền xóa dữ liệu

Nếu một user yêu cầu loại đóng góp khỏi một báo cáo, Redis HLL không có danh sách để xóa chính xác một ID. Thiết kế cần giữ nguồn có thể tái dựng, quy tắc đóng cửa sổ và xóa/rebuild aggregate theo chính sách dữ liệu; không mặc định HLL miễn các trách nhiệm về quyền riêng tư.

## 17. Bài thực hành

Thực hiện trên Redis học tập, chỉ dùng key có prefix `app:lab:`. Không dùng `FLUSHDB` hoặc `FLUSHALL` trên môi trường chung.

### Bài 1 — Element trùng và phản hồi PFADD

~~~redis
DEL app:lab:hll:exercise1
PFADD app:lab:hll:exercise1 alice bob carol
PFCOUNT app:lab:hll:exercise1
PFADD app:lab:hll:exercise1 alice bob
PFCOUNT app:lab:hll:exercise1
TYPE app:lab:hll:exercise1
STRLEN app:lab:hll:exercise1
~~~

**Yêu cầu:** giải thích PFADD trả 0/1 nghĩa gì; vì sao TYPE là String; vì sao STRLEN không phải cardinality. Kết quả trùng 3 trong ví dụ nhỏ có chứng minh HLL luôn chính xác không?

### Bài 2 — Hợp hai HLL

~~~redis
DEL app:lab:hll:a app:lab:hll:b app:lab:hll:union
PFADD app:lab:hll:a u1 u2 u3 u4
PFADD app:lab:hll:b u3 u4 u5
PFCOUNT app:lab:hll:a
PFCOUNT app:lab:hll:b
PFCOUNT app:lab:hll:a app:lab:hll:b
PFMERGE app:lab:hll:union app:lab:hll:a app:lab:hll:b
PFCOUNT app:lab:hll:union
~~~

**Yêu cầu:** nêu distinct thật của từng tập và hợp; giải thích tại sao tổng 4 + 3 không bằng distinct của hợp; giải thích tại sao union đã tạo không tự thay đổi nếu sau đó `PFADD` thêm vào source.

### Bài 3 — Tính sai số tham khảo

Với RSE 0,8125%, tính độ lệch chuẩn tuyệt đối tham khảo cho 50.000 và 2.000.000 unique users. Giải thích tại sao đó không phải mức lệch tối đa và vì sao tác động nghiệp vụ khác nhau.

### Bài 4 — Đo RAM

Tạo 10.000 ID giả lập từ `user-000001` tới `user-010000`, đưa cùng ID vào HLL và Set. Đọc `PFCOUNT`, `SCARD`, `STRLEN` và `MEMORY USAGE`. Thử với 100.000 ID, so sánh RAM cùng sai số; ghi rõ phiên bản Redis và kích thước key.

### Bài 5 — Chọn giải pháp đúng

Chọn và giải thích cho ba trường hợp: dashboard 50 triệu UV chấp nhận sai số; giới hạn 30 suất không thể vượt; hệ thống ID liên tục 0–2 triệu cần kiểm tra hoàn thành chính xác. Nêu tính đúng, membership, TTL, chi phí RAM và cách xử lý concurrency.

### Bài 6 — HLL theo ngày trên Redis Cluster

Thiết kế key theo ngày, timezone và tenant; xác định hash tag cho phép hợp các HLL của một tenant; tránh dồn mọi tenant về một slot; đặt retention; xử lý event muộn; đặt chính sách rebuild HLL tuần và lưu dữ liệu nguồn đủ để đối soát.

## 18. Câu hỏi tự kiểm tra

1. HLL trả số distinct chính xác hay ước lượng?
2. Mức ~0,81% là sai số tối đa hay độ lệch chuẩn tương đối?
3. HLL dense có bao nhiêu register, mỗi register bao nhiêu bit và phần register khoảng bao nhiêu KiB?
4. `PFADD` trả 0 có chứng minh ID đã xuất hiện trước đó không?
5. Vì sao `TYPE` của một key HLL thường trả `string`?
6. `PFCOUNT` nhiều key khác việc cộng `PFCOUNT` từng key ra sao?
7. `PFMERGE` làm gì và vì sao cần TTL riêng cho key kết quả?
8. Vì sao HLL không thể kiểm tra membership hoặc xóa một ID?
9. Với 10.000 key HLL, tại sao bộ nhớ toàn hệ thống không thể xem là chỉ 12 KiB?
10. Vì sao Bitmap chỉ đếm chính xác user nếu ánh xạ offset không va chạm?
11. Vì sao Set có thể thích hợp để giới hạn đăng ký nhưng vẫn cần thao tác nguyên tử?
12. Vì sao lấy hiệu hai số HLL lớn không cho một kết quả tăng trưởng nhỏ chính xác?
13. Cần làm gì khi biết ngày cũ nhận event muộn sau khi đã PFMERGE thành tuần?
14. Trong Redis Cluster, yêu cầu nào áp dụng cho `PFCOUNT` multi-key và `PFMERGE`?
15. Chỉ số nào nên được dùng để đo độ chính xác HLL và chi phí triển khai thực tế?

**Ghi nhớ:** HyperLogLog đổi khả năng đếm **chính xác từng ID**, tra cứu member và xóa element lấy **ước lượng distinct với bộ nhớ nhỏ, gần cố định**. Mức ~0,81% mô tả sai số chuẩn tương đối, **không phải giới hạn sai số tuyệt đối**. Dùng HLL cho số liệu tổng hợp chấp nhận xấp xỉ; dùng Redis Set, Bitmap hoặc nguồn giao dịch khi phải đúng từng ID. Luôn quản lý định nghĩa metric, ID, TTL, phép hợp, số key, Redis Cluster và khả năng tái dựng.
