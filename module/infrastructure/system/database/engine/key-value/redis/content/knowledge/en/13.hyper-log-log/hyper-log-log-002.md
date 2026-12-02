# `PFADD`, `PFCOUNT` và `PFMERGE` trong Redis HyperLogLog

## 1. Bài toán: đếm số phần tử khác nhau mà không lưu mọi phần tử

Trong một nền tảng học tập hoặc dịch vụ web, chúng ta thường cần biết **có bao nhiêu người dùng duy nhất** truy cập hôm nay, có bao nhiêu thiết bị khác nhau gửi sự kiện, hoặc có bao nhiêu lượt tìm kiếm mang nội dung khác nhau trong một khoảng thời gian. Đếm **số sự kiện** tương đối dễ: tăng một bộ đếm bằng `INCR`. Nhưng đếm **số giá trị khác nhau** (*distinct count*, hay *cardinality*) khó hơn, vì cùng một người có thể phát sinh hàng trăm sự kiện.

Một cách chính xác là lưu các ID vào Redis Set:

```redis
SADD lab:visitors:exact user:42 user:77 user:42
SCARD lab:visitors:exact
```

Set loại bỏ phần tử trùng và `SCARD` trả đúng số lượng phần tử hiện có. Đánh đổi là Redis phải lưu thông tin về **từng member**: khi số ID duy nhất lên tới hàng triệu, bộ nhớ thường tăng theo lượng dữ liệu.

**HyperLogLog (HLL)** giải quyết một nhu cầu khác: *ước lượng số phần tử phân biệt bằng bộ nhớ nhỏ, gần như cố định*, chấp nhận một sai số thống kê. Redis cung cấp ba lệnh cốt lõi:

- **`PFADD`**: đưa một hoặc nhiều giá trị vào bộ ước lượng HLL.
- **`PFCOUNT`**: lấy số lượng phân biệt **ước lượng** của một HLL hoặc hợp nhiều HLL.
- **`PFMERGE`**: gộp các bộ ước lượng thành một HLL đích có thể lưu và tiếp tục sử dụng.

Ba lệnh này bổ sung cho những kiến thức về String, Set, Bitmap, TTL, Redis Cluster và Java client. HLL rất hữu ích cho **analytics gần đúng**, nhưng không thể thay thế Set nếu nghiệp vụ cần kiểm tra một ID cụ thể có tồn tại hay không.

**Mục tiêu học tập**

1. Phân biệt đếm tổng sự kiện, đếm chính xác giá trị khác nhau và ước lượng cardinality.
2. Giải thích ý nghĩa tham số, giá trị trả về và tính chất của `PFADD`, `PFCOUNT`, `PFMERGE`.
3. Hiểu cơ chế phác thảo xác suất (*probabilistic sketch*), sai số và giới hạn bộ nhớ.
4. Thiết kế phép hợp lượt truy cập theo ngày/nhóm mà không đếm trùng người dùng.
5. Nhận diện giới hạn: không liệt kê member, không xóa một member, không dùng HLL cho điều kiện bảo mật hoặc tính tiền chính xác.
6. Áp dụng TTL, namespace, Redis Cluster và Java Lettuce trong tình huống thực tế.

## 2. HyperLogLog lưu gì bên trong?

HLL **không** phải một tập chứa danh sách các phần tử đầu vào. Nó xử lý giá trị đầu vào thành dữ liệu tóm tắt; từ đặc điểm thống kê của các giá trị băm, thuật toán ước lượng có bao nhiêu giá trị khác nhau đã được quan sát.

Ở mức khái niệm:

```text
Sự kiện từ ứng dụng
  user:42    user:77    user:42    user:91    user:77
     |          |          |          |          |
     v          v          v          v          v
  băm dữ liệu và cập nhật các thanh ghi (registers)
                       |
                       v
               HLL sketch nhỏ gọn
                       |
                       v
                 PFCOUNT ~ 3
```

Vì HLL không giữ danh sách ID, bạn không thể hỏi “`user:42` có trong HLL hay chưa?” hoặc lấy lại toàn bộ người dùng đã ghi vào sketch. Hai giá trị khác nhau còn có thể tác động đến cùng phần thông tin tóm tắt; việc ước lượng chỉ dựa vào sketch, không phải danh mục member chính xác.

Redis HLL thông dụng có khoảng **16.384 thanh ghi**. Khi dùng biểu diễn dày (*dense*), một HLL chiếm khoảng **12 KiB cho phần thanh ghi**, cộng phần metadata/overhead triển khai; khi mới có ít dữ liệu, biểu diễn thưa (*sparse*) có thể nhỏ hơn. Dung lượng thực tế còn phụ thuộc phiên bản, nội dung và cách cấp phát bộ nhớ của Redis. Đây là mức bộ nhớ rất nhỏ so với việc giữ hàng triệu ID riêng lẻ.

Độ lệch chuẩn tương đối điển hình của ước lượng HLL Redis khoảng **0,81%**. Điều đó **không** có nghĩa kết quả luôn nằm trong khoảng ±0,81% so với số thật. Đây là đặc trưng sai số thống kê của thuật toán, không phải bảo đảm tuyệt đối cho mỗi truy vấn.

Ví dụ nếu cardinality thực là 1.000.000, độ lệch chuẩn tương đối 0,81% tương ứng khoảng 8.100 phần tử. Kết quả có thể dao động; không nên trình bày `PFCOUNT` như số đếm chính xác trong báo cáo pháp lý hoặc quyết toán.

### HLL có phải kiểu Redis riêng?

Redis lưu HLL dưới một **String có định dạng nội bộ đặc biệt**. Vì vậy:

```redis
PFADD lab:hll:type user:42
TYPE lab:hll:type
MEMORY USAGE lab:hll:type
```

`TYPE` thường trả `string`, dù key được thao tác qua `PFADD`/`PFCOUNT`. Tuy nhiên, **không phải mọi String đều là một HLL hợp lệ**. Ghi đè key HLL bằng `SET key "text"` có thể phá định dạng; những lệnh HLL tiếp theo có thể báo lỗi dữ liệu HLL không hợp lệ. Cũng không được giải mã `GET` của HLL như chuỗi ID hoặc văn bản.

## 3. `PFADD`: ghi nhận giá trị vào bộ ước lượng

### Cú pháp

```redis
PFADD key element [element ...]
```

`key` là tên Redis key lưu sketch; `element` là giá trị được đưa vào HLL. Có thể gửi nhiều phần tử trong một lệnh. Khi cần nhận diện một người dùng duy nhất, hãy truyền **cùng một định danh đã chuẩn hóa** ở mọi lần quan sát.

```redis
PFADD lab:hll:day1 user:42 user:77 user:42
PFCOUNT lab:hll:day1
PFADD lab:hll:day1 user:91
PFCOUNT lab:hll:day1
```

Với tập nhỏ như ví dụ, `PFCOUNT` thường trả gần 2 rồi gần 3, và thường là đúng các giá trị đó. **Không được dựa vào ví dụ nhỏ để kết luận `PFCOUNT` luôn chính xác** khi có nhiều phần tử.

### Giá trị trả về của `PFADD`: điểm dễ hiểu sai

`PFADD` trả:

- `1` nếu ít nhất một thanh ghi/cấu trúc nội bộ của HLL đã thay đổi sau lệnh, hoặc sketch mới được tạo;
- `0` nếu không có thay đổi nội bộ cần thiết.

**Đây không phải Boolean “member mới đã được thêm vào một Set”.** Một element hoàn toàn mới vẫn có thể không làm thay đổi các thanh ghi; khi đó `PFADD` trả `0`. Ngược lại, `PFADD` không trả số phần tử mới khi bạn gửi nhiều element.

Không được viết logic kiểu:

```text
if (PFADD key userId == 1) {
    grantRewardForFirstVisit();
}
```

Lý do: `1`/`0` phản ánh **thay đổi sketch**, không xác nhận chính xác lần đầu của một user. Nếu nghiệp vụ trao thưởng một lần, tính tiền theo số người duy nhất hoặc ngăn tái sử dụng token, cần dùng Set, trạng thái giao dịch hoặc cơ chế kiểm tra chính xác khác.

### Thêm lặp lại cùng một giá trị

```redis
PFADD lab:hll:repeat user:42
PFADD lab:hll:repeat user:42
PFADD lab:hll:repeat user:42
PFCOUNT lab:hll:repeat
```

Về khái niệm, cả ba lần đều mô tả **một** giá trị phân biệt; các lần gửi lặp lại không biến sketch thành bộ đếm sự kiện. Tuy nhiên, không sử dụng riêng trạng thái `PFADD` để biết một request có phải lần quan sát đầu hay không.

### Chi phí thực thi

`PFADD` xử lý một element với chi phí nhỏ theo kích thước sketch; khi cung cấp `M` element, tổng công việc tỷ lệ với `M` và kích thước các giá trị băm. Về thực hành, gửi một nhóm element trong một lệnh có thể giảm số round-trip so với gửi từng lệnh, nhưng không nên tạo payload quá lớn khiến request Redis hoặc bộ nhớ ứng dụng tăng đột biến.

## 4. `PFCOUNT`: ước lượng cardinality của một hoặc nhiều HLL

### Một key

```redis
PFCOUNT key
```

`PFCOUNT` trả **số nguyên ước lượng** về lượng giá trị khác nhau đã được đưa vào HLL. Nếu key không tồn tại, kết quả thường là `0`; nếu key tồn tại nhưng không chứa HLL hợp lệ, Redis có thể báo lỗi.

Ví dụ:

```redis
PFADD lab:hll:week user:1 user:2 user:3 user:2
PFCOUNT lab:hll:week
```

Ta kỳ vọng ước lượng gần **3**, không gần 4. Dữ liệu đầu vào trùng lặp giúp minh họa cardinality, không chứng minh không có sai số trong mọi trường hợp.

Redis có thể lưu/cache kết quả ước lượng để tránh tính toán lại khi sketch chưa thay đổi; việc đếm một key có chi phí nhỏ, nhưng không nên suy ra rằng hàng triệu phép đo trên hàng triệu key khác nhau hoàn toàn miễn phí CPU, mạng hoặc quyền truy cập.

### Nhiều key: ước lượng của hợp, không phải tổng

```redis
PFCOUNT key1 key2 [key3 ...]
```

Khi truyền nhiều HLL, Redis ước lượng **lượng giá trị khác nhau trong hợp của các key**, không cộng trực tiếp kết quả `PFCOUNT` riêng rẽ.

```redis
PFADD lab:hll:monday user:1 user:2 user:3
PFADD lab:hll:tuesday user:2 user:3 user:4
PFCOUNT lab:hll:monday
PFCOUNT lab:hll:tuesday
PFCOUNT lab:hll:monday lab:hll:tuesday
```

Diễn giải:

```text
Thứ hai:  {user:1, user:2, user:3}   -> khoảng 3
Thứ ba:   {user:2, user:3, user:4}   -> khoảng 3
Hợp:      {user:1, user:2, user:3, user:4} -> khoảng 4

Sai: 3 + 3 = 6 người duy nhất trong hai ngày.
Đúng: sử dụng PFCOUNT trên nhiều HLL để ước lượng hợp ~4.
```

`PFCOUNT key1 key2` **không tạo một HLL kết quả mới để lưu dài hạn**: Redis tạo phép kết hợp phục vụ câu hỏi đếm tại thời điểm lệnh. Nếu cần lưu sketch của cả giai đoạn để tiếp tục gộp hay đếm sau này, dùng `PFMERGE`.

Chi phí `PFCOUNT` trên nhiều key tăng theo số HLL nguồn và phải đọc/xử lý thông tin của mỗi sketch. Vì vậy, tránh đếm hợp hàng nghìn HLL cho mỗi request hot path nếu có thể duy trì sẵn một sketch tổng hợp và cập nhật theo chu kỳ.

## 5. `PFMERGE`: gộp các HLL thành một sketch đích

### Cú pháp và mục đích

```redis
PFMERGE destkey sourcekey [sourcekey ...]
```

`PFMERGE` kết hợp thông tin HLL từ các nguồn và lưu kết quả vào **key đích**. Lệnh trả `OK` khi thành công, **không trả cardinality**. Muốn biết số phần tử phân biệt được ước lượng, gọi `PFCOUNT destkey` sau đó.

Ví dụ dùng một tên key đích mới trong môi trường thử nghiệm:

```redis
PFADD lab:hll:merge:day1 user:10 user:20 user:30
PFADD lab:hll:merge:day2 user:20 user:40
PFMERGE lab:hll:merge:both lab:hll:merge:day1 lab:hll:merge:day2
PFCOUNT lab:hll:merge:both
```

Kết quả `PFCOUNT` thường gần **4**, vì `user:20` đã được quan sát ở cả hai ngày và chỉ tính là một giá trị phân biệt trong hợp.

### HLL đích tồn tại từ trước

Điểm vận hành quan trọng: với Redis, **nội dung HLL đích hiện có cũng được tính khi gộp**. Vì thế, chạy `PFMERGE` nhiều lần vào một key đích đã có dữ liệu có thể làm sketch đích tích lũy những quan sát cũ. Không được mặc nhiên xem lệnh này như “thay thế hoàn toàn bằng đúng tập nguồn mới” khi đích đã tồn tại.

Ví dụ:

```redis
PFADD lab:hll:accumulated user:old
PFMERGE lab:hll:accumulated lab:hll:merge:day1
PFCOUNT lab:hll:accumulated
```

Kết quả có thể phản ánh cả `user:old` và những ID trong `lab:hll:merge:day1`. Nếu mục tiêu là tạo một bản tổng hợp **chỉ cho cửa sổ mới**, hãy sử dụng key đích mới hoặc quy trình thay thế được kiểm soát; đừng xóa key báo cáo đang được ứng dụng khác đọc mà không lên kế hoạch chuyển đổi.

### So sánh `PFCOUNT` nhiều key và `PFMERGE`

| Nhu cầu | `PFCOUNT a b` | `PFMERGE dest a b` rồi `PFCOUNT dest` |
| --- | --- | --- |
| Muốn một con số ước lượng tức thời | Phù hợp. | Có bước ghi key dư nếu chỉ cần một lần. |
| Muốn giữ sketch hợp để dùng lần sau | Không tạo sketch đích. | Tạo/cập nhật sketch đích. |
| Muốn `PFADD` tiếp vào sketch tổng hợp | Không có key kết quả. | Có thể `PFADD dest element` sau merge. |
| Cần quản lý TTL của kết quả | Không có kết quả lưu riêng. | Key đích có TTL/vòng đời riêng phải quản lý. |
| Phạm vi nhiều key trong Cluster | Phải thỏa điều kiện cùng hash slot của lệnh đa key. | Các key nguồn/đích phải ở các slot phù hợp. |

Không có phương pháp nào trong hai cách biến số ước lượng thành số chính xác. Kết quả vẫn mang sai số thống kê của HLL.

## 6. Minh họa trọn một luồng analytics theo ngày và tuần

**Bài toán:** ứng dụng Java cần đo lượng người dùng duy nhất theo ngày và theo tuần. Một user có thể tạo nhiều sự kiện cùng ngày và xuất hiện trong nhiều ngày.

Đề xuất tên khóa:

```text
analytics:unique-users:daily:2026-11-27
analytics:unique-users:daily:2026-11-28
analytics:unique-users:daily:2026-11-29
analytics:unique-users:weekly:2026-w48
```

Khi thu nhận sự kiện đã xác thực, ứng dụng xác định ID ổn định rồi ghi vào HLL ngày:

```redis
PFADD analytics:unique-users:daily:2026-11-27 user:42 user:77
PFADD analytics:unique-users:daily:2026-11-28 user:42 user:91
PFADD analytics:unique-users:daily:2026-11-29 user:42 user:77 user:99
```

Đếm từng ngày:

```redis
PFCOUNT analytics:unique-users:daily:2026-11-27
PFCOUNT analytics:unique-users:daily:2026-11-28
PFCOUNT analytics:unique-users:daily:2026-11-29
```

Đếm hợp ba ngày trực tiếp:

```redis
PFCOUNT analytics:unique-users:daily:2026-11-27 analytics:unique-users:daily:2026-11-28 analytics:unique-users:daily:2026-11-29
```

Hoặc tạo sketch tổng hợp (dùng key đích được chuẩn bị phù hợp):

```redis
PFMERGE analytics:unique-users:weekly:2026-w48 analytics:unique-users:daily:2026-11-27 analytics:unique-users:daily:2026-11-28 analytics:unique-users:daily:2026-11-29
PFCOUNT analytics:unique-users:weekly:2026-w48
```

Cùng một `user:42` xuất hiện nhiều ngày nhưng chỉ góp **một** giá trị phân biệt vào hợp. Với số lượng nhỏ ở ví dụ, tổng hợp thường gần 4 ID (`42`, `77`, `91`, `99`). Khi dùng production, nên kết hợp chính sách chốt kỳ, dữ liệu đến muộn (*late events*), timezone và cách tạo lại báo cáo. Việc merge lặp lại với key đích cũ có thể làm báo cáo “tuần hiện tại” không loại bỏ được dữ liệu ngoài cửa sổ nếu không thiết kế lại key đích.

**Một lưu ý nghiệp vụ:** đếm “unique users” cần định nghĩa thế nào là một user. Nếu một người dùng đăng nhập từ nhiều thiết bị và các hệ thống gửi các định danh khác nhau, HLL có thể đếm đó là nhiều giá trị. Sai số do định danh sai hoặc pipeline thiếu sự kiện **khác hẳn** sai số thống kê 0,81% của HLL.

## 7. Sai số: hiểu thống kê thay vì coi là số thật

### Sai số thường được diễn giải thế nào?

HyperLogLog Redis có sai số tương đối điển hình khoảng 0,81%. Với cardinality thực `N`, có thể dùng mức xấp xỉ `0,0081 × N` để hình dung **độ lệch chuẩn** của ước lượng, không phải khoảng sai số chắc chắn.

| Cardinality thực giả định | 0,81% của N | Cách hiểu |
| ---: | ---: | --- |
| 1.000 | Khoảng 8 | Mức biến động thống kê tham khảo, không phải ±8 chắc chắn. |
| 100.000 | Khoảng 810 | Không bảo đảm kết quả luôn trong khoảng 99.190–100.810. |
| 1.000.000 | Khoảng 8.100 | Sai số tuyệt đối có thể đáng kể dù sai số tương đối nhỏ. |
| 10.000.000 | Khoảng 81.000 | Không phù hợp yêu cầu quyết toán chính xác từng phần tử. |

Đối với cardinality nhỏ, kết quả có thể trùng với số chính xác nhờ các hiệu chỉnh của thuật toán; không được hiểu điều đó như một đặc tính bảo đảm cho mọi đầu vào. Việc merge nhiều HLL cũng giữ bản chất ước lượng, không “cộng dồn để tăng độ chính xác” theo một phép tính đơn giản.

### Không có danh sách member để kiểm chứng hoặc xóa riêng

HLL chỉ có thông tin tổng hợp. Nó **không hỗ trợ**:

- Liệt kê tất cả user đã đóng góp vào sketch.
- Kiểm tra chính xác user X có nằm trong sketch hay không.
- Xóa riêng user X rồi có ngay ước lượng đã trừ phần đóng góp của họ.
- Trả số lượng chính xác người dùng giao nhau giữa hai sketch.

Có thể ước lượng độ lớn giao theo công thức tập hợp `|A ∩ B| = |A| + |B| - |A ∪ B|`, với ba kết quả đều là số ước lượng từ HLL. Tuy nhiên, sai số có thể **khuếch đại mạnh** khi phần giao nhỏ hoặc các tập gần giống nhau. Đây không phải lệnh đếm giao chính xác và phải được đánh giá thống kê trước khi dùng làm KPI.

### Khi sai số chưa đủ tốt

Nếu cần chính xác tuyệt đối về số tài khoản, hóa đơn, quota, số người nhận thưởng hoặc dữ liệu có quy định kiểm toán, nên dùng Set hoặc dữ liệu có khóa duy nhất và kiểm soát giao dịch. Có thể dùng HLL song song cho dashboard nhanh, nhưng phải ghi rõ tên chỉ số là **ước lượng** và có kênh đối soát số thật khi cần.

## 8. Thiết kế bộ nhớ: so với Set và Bitmap

HLL hấp dẫn vì bộ nhớ gần như không tăng tuyến tính theo lượng ID phân biệt. So sánh ở mức khái niệm:

| Cấu trúc | Lưu được danh sách phần tử? | Cardinality | Bộ nhớ tăng theo |
| --- | --- | --- | --- |
| Redis Set | Có thể lấy member. | **Chính xác** bằng `SCARD`. | Số lượng và kích thước member, cấu trúc nội bộ. |
| Bitmap trên String | Cần bảng ánh xạ index ↔ ID để diễn giải. | **Chính xác** số bit bật bằng `BITCOUNT`. | Offset lớn nhất, không phải số bit 1. |
| HyperLogLog | **Không**. | **Ước lượng** bằng `PFCOUNT`. | Sketch nhỏ, gần cố định, thường tối đa khoảng 12 KiB phần dữ liệu dày. |
| Bộ đếm String | Không. | Đếm tổng lượt sự kiện nếu tăng đúng. | Kích thước giá trị số, nhưng không loại trùng ID. |

**Ví dụ định cỡ:** 10.000 key HLL ở biểu diễn dày, mỗi key có phần sketch khoảng 12 KiB, đã tương ứng xấp xỉ 120 MiB payload sketch; còn có overhead per-key, metadata và bộ cấp phát. Vì vậy “mỗi HLL chỉ khoảng 12 KiB” không có nghĩa tạo hàng triệu key HLL là miễn phí.

Để quan sát:

```redis
TYPE lab:hll:week
MEMORY USAGE lab:hll:week
STRLEN lab:hll:week
INFO memory
```

`STRLEN` trên key HLL cho biết độ dài **byte của biểu diễn String**, không phải số user đã ghi nhận. `MEMORY USAGE` phản ánh bộ nhớ ước tính gắn với key và giá trị; `INFO memory` giúp đánh giá toàn Redis instance. Số liệu cụ thể có thể khác nhau giữa sparse và dense, giữa các phiên bản cũng như cấu hình Redis.

HLL không đặc biệt thích hợp khi chỉ có một vài ID và cần biết chính xác chúng là ai. Trong trường hợp đó, một Set nhỏ có thể vừa đơn giản vừa đáp ứng đủ nghiệp vụ.

## 9. `PFADD`, `PFCOUNT` và `PFMERGE` với TTL và vòng đời

HLL là một **Redis key**, nên TTL thông thường được đặt ở **cấp key**, không phải từng giá trị đã đưa vào sketch:

```redis
PFADD lab:hll:ttl user:42
EXPIRE lab:hll:ttl 86400
TTL lab:hll:ttl
```

Sau khi key hết hạn, toàn bộ sketch biến mất. Không tồn tại lệnh đặt TTL riêng cho `user:42` bên trong HLL. Một sự kiện có ID trong sketch không tự hết hạn khi thời gian của chính sự kiện đó trôi qua.

### Chọn retention phù hợp

- **Theo ngày:** tạo key riêng mỗi ngày; có thể đặt hạn khi kỳ đã được chốt và bảo đảm giữ đủ thời gian để xử lý dữ liệu đến muộn.
- **Theo tuần/tháng:** cân nhắc tạo sketch tổng hợp riêng bằng `PFMERGE`, có ngày chốt, tránh tích lũy các ngày nằm ngoài cửa sổ.
- **Dữ liệu có hạn cố định:** dùng `EXPIREAT`/mốc thời gian tuyệt đối nếu cần hết hạn cả key vào cùng một deadline đã tính đúng múi giờ.
- **Dữ liệu có yêu cầu lưu giữ hoặc xóa theo người:** HLL không hỗ trợ xóa một phần tử; cần chọn kiến trúc có thể dựng lại sketch từ dữ liệu nguồn đã lọc, hoặc cấu trúc dữ liệu khác đáp ứng quy định.

`PFADD` cập nhật sketch nhưng không nên được hiểu là tự gia hạn TTL cho key đang có. Nếu nghiệp vụ cần sliding TTL, phải thiết kế thao tác TTL rõ ràng. Khi dùng `PFMERGE`, **key kết quả có vòng đời riêng**; không mặc định TTL nguồn được cộng, kế thừa hay áp dụng đúng cho đích. Kiểm tra `TTL destkey` và đặt TTL đích theo chính sách sau khi merge.

### Khi nào không nên gộp mọi thời điểm vào một HLL?

Nếu tất cả sự kiện từ năm này qua năm khác được `PFADD` vào một key, HLL chỉ ước lượng lượng ID khác nhau **từ trước tới nay**. Bạn không thể yêu cầu nó “trừ hết những người chỉ xuất hiện tháng trước” để lấy đúng số **30 ngày gần nhất**. Cần thiết kế key theo thời gian và tổng hợp đúng các cửa sổ cần báo cáo. Gộp bằng `PFMERGE` là phép hợp, không hỗ trợ phép trừ để xóa ảnh hưởng của HLL nguồn cũ.

## 10. Redis Cluster: phép hợp nhiều key phải đúng hash slot

Redis Cluster phân phối khóa theo hash slot. Một HLL là **một key**, nằm trên một primary; nội dung sketch không tự trải sang nhiều primary.

- `PFADD key element` và `PFCOUNT key` thao tác trên một key, phù hợp với cơ chế định tuyến key của cluster client.
- `PFCOUNT key1 key2` là lệnh nhiều key; muốn chạy trực tiếp trong Redis Cluster, các key phải thuộc **cùng hash slot**.
- `PFMERGE dest src1 src2` cũng phải thỏa điều kiện cùng slot giữa key đích và các key nguồn.

Ví dụ đặt hash tag có chủ đích:

```text
analytics:{tenant42}:day:2026-11-28
analytics:{tenant42}:day:2026-11-29
analytics:{tenant42}:week:2026-w48
```

Phần `{tenant42}` giống nhau giúp các key vào cùng slot, cho phép gộp trực tiếp theo nghiệp vụ một tenant. Tuy nhiên, **tất cả các key có cùng hash tag sẽ tập trung vào cùng một slot**, nên có thể gây hot slot nếu một tenant rất lớn. Không áp dụng một hash tag toàn hệ thống chỉ để tránh `CROSSSLOT`.

Nếu các HLL nguồn bắt buộc nằm ở nhiều slot vì cần phân tán tải, có thể thiết kế tổng hợp ở tầng ứng dụng hoặc một dịch vụ aggregation, với cơ chế vận chuyển sketch phù hợp và kiểm soát độ nhất quán. Không đơn giản cộng các kết quả `PFCOUNT` riêng lẻ rồi gọi đó là “unique users toàn cluster”, bởi người dùng có thể xuất hiện ở nhiều nguồn.

## 11. Dùng trong Java với Lettuce

Ví dụ dưới đây dùng Lettuce đồng bộ với Redis standalone thử nghiệm; thao tác tương tự về nghĩa dữ liệu khi kết nối Redis Cluster bằng **client phù hợp** và bố trí slot đúng cho lệnh đa key.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class HyperLogLogExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            String day1 = "lab:hll:java:day1";
            String day2 = "lab:hll:java:day2";
            String merged = "lab:hll:java:merged";

            // Mỗi userId ổn định là một giá trị phân biệt.
            redis.pfadd(day1, "user:42", "user:77", "user:42");
            redis.pfadd(day2, "user:42", "user:91");

            Long estimate1 = redis.pfcount(day1);
            Long estimate2 = redis.pfcount(day2);
            Long estimateUnion = redis.pfcount(day1, day2);

            // Dùng key đích mới trong ví dụ để tránh gộp dữ liệu cũ.
            redis.pfmerge(merged, day1, day2);
            Long persistedUnionEstimate = redis.pfcount(merged);

            System.out.println("day1~" + estimate1);
            System.out.println("day2~" + estimate2);
            System.out.println("union~" + estimateUnion);
            System.out.println("merged~" + persistedUnionEstimate);
        } finally {
            client.shutdown();
        }
    }
}
```

Ví dụ chỉ minh họa cách gọi `pfadd`, `pfcount`, `pfmerge` qua API Lettuce ở phiên bản có hỗ trợ. `estimateUnion` và `persistedUnionEstimate` thường rất gần nhau khi hai phép tính dùng cùng tập dữ liệu; cả hai vẫn là ước lượng.

Trong ứng dụng thực tế:

1. **Chuẩn hóa ID ở điểm thu nhận:** cùng người dùng phải luôn được gửi bằng cùng biểu diễn, ví dụ `user:42`, không lẫn `42`, `USER:42` hay email thay đổi.
2. **Tách tenant và phạm vi thống kê:** dùng key có prefix ổn định, tránh gộp nhầm ID giữa hai hệ thống khác nghĩa.
3. **Có chính sách data retention:** tạo key theo ngày, đặt TTL và chỉ merge những nguồn thuộc đúng cửa sổ báo cáo.
4. **Chọn khi nào tạo hợp:** nếu dashboard hỏi nhiều lần cùng một hợp ổn định, duy trì sketch tổng hợp có kiểm soát; nếu chỉ hỏi thỉnh thoảng, `PFCOUNT` nhiều nguồn có thể đơn giản hơn.
5. **Theo dõi lỗi và độ trễ:** timeout, reconnect, khả năng ghi lặp lại và tính nhất quán khi sự kiện đến muộn; thao tác HLL không thay thế độ tin cậy của pipeline dữ liệu.
6. **Dùng cấu hình bảo mật đầy đủ:** TLS, ACL, kết nối đúng endpoint, timeout và giới hạn nguồn dữ liệu; tránh ghi nguyên văn ID nhạy cảm vào log.

## 12. Độ phức tạp và điểm cần đo hiệu năng

| Lệnh | Công việc chính | Đặc trưng chi phí |
| --- | --- | --- |
| `PFADD key element` | Băm phần tử và cập nhật sketch. | Nhỏ, gần hằng số theo kích thước HLL cho mỗi element; phụ thuộc kích thước input. |
| `PFADD key e1 ... eM` | Xử lý `M` element. | Tăng theo số element. |
| `PFCOUNT key` | Ước lượng cardinality của một HLL. | Bộ nhớ sketch có giới hạn nhỏ; Redis có thể tận dụng cached estimate. |
| `PFCOUNT key1 ... keyN` | Tổng hợp tạm sketch từ `N` nguồn để ước lượng hợp. | Tăng theo số sketch nguồn và lượng dữ liệu nội bộ cần xử lý. |
| `PFMERGE dest src1 ... srcN` | Gộp sketch và ghi vào key đích. | Tăng theo số nguồn; có thêm chi phí ghi key đích. |

Đừng đồng nhất chi phí xử lý lệnh trên server với độ trễ end-to-end của ứng dụng Java: số lượng round-trip, độ dài danh sách tham số, tải Redis, network và cấu hình client vẫn đáng kể.

Quan sát khi cần:

```redis
INFO commandstats
INFO memory
MEMORY USAGE lab:hll:week
TTL lab:hll:week
```

`INFO commandstats` tổng hợp số lần và thời gian xử lý lệnh trên server theo phiên bản/cấu hình; không tự phân biệt một câu `PFCOUNT` đơn key với câu nhiều key theo chi tiết nghiệp vụ. Muốn đánh giá thật, đo trên số lượng HLL, tần suất ghi, số nguồn merge và môi trường gần production; quan sát p95/p99 latency cùng bộ nhớ/CPU.

## 13. Sai lầm thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `PFADD` trả `0` nên ứng dụng kết luận user đã tồn tại. | `0` chỉ nói sketch không đổi, không chứng minh trùng member. | Không dùng `PFADD` thay cho kiểm tra membership chính xác. |
| `PFADD` trả `1` nhưng số `PFCOUNT` không tăng đúng một. | Giá trị trả không phải số user mới; estimate có sai số. | Phân biệt thay đổi register với thay đổi cardinality ước lượng. |
| Tổng số unique ba ngày nhỏ hơn tổng `PFCOUNT` từng ngày. | Có user xuất hiện ở nhiều ngày. | Dùng `PFCOUNT` đa key hoặc `PFMERGE` để lấy hợp. |
| Merge lại nhưng key đích giữ user của kỳ cũ. | HLL đích đã tồn tại và nội dung của nó được gộp. | Dùng key đích cho từng kỳ, có kế hoạch tái tạo và TTL. |
| `TYPE` trả `string` thay vì `hyperloglog`. | HLL là biểu diễn đặc biệt trên Redis String. | Đây là hành vi bình thường; không ghi đè bằng `SET`. |
| Redis báo dữ liệu HLL không hợp lệ. | Key chứa String thường hoặc nội dung đã bị ghi đè/hỏng. | Xác minh loại key, nguồn ghi, tách namespace cho HLL. |
| HLL trả kết quả khác số Set chính xác. | Sai số thống kê hoặc khác biệt định danh/pipeline. | So sánh cùng tập dữ liệu đầu vào và định nghĩa unique, đánh giá sai số. |
| Không thể hỏi user X có tồn tại hay xóa user X. | Sketch không lưu danh sách member. | Dùng Set/DB gốc, hoặc dựng lại HLL đã lọc khi cần. |
| `PFCOUNT` nhiều key báo `CROSSSLOT`. | Key nguồn ở các hash slot khác nhau trong Cluster. | Thiết kế hash tag hoặc tổng hợp ngoài một lệnh đa key. |
| Key HLL không tự mất khi sang ngày mới. | Không đặt TTL; mốc thời gian trong tên key không phải TTL. | Đặt retention phù hợp cho key. |
| Dashboard dùng số HLL làm căn cứ thanh toán chính xác. | HLL là ước lượng, không có cam kết sai số tuyệt đối. | Tách báo cáo analytics gần đúng khỏi số liệu quyết toán. |
| Có 100.000 HLL nhỏ nên bộ nhớ tổng tăng nhiều. | Mỗi key có sketch và overhead riêng. | Dự toán tổng key count, kích thước và chiến lược gom/retention. |

## 14. Bài thực hành trên Redis thử nghiệm

Chỉ thực hiện với các key `lab:` được kiểm soát; tránh xóa những key đang phục vụ ứng dụng khác. Trước khi thực hành, nhớ rằng kết quả HLL có thể **không đúng tuyệt đối** với số lượng thực.

### Bài A — Phân biệt `PFADD` và đếm distinct

```redis
PFADD lab:practice:hll:a user:1 user:2 user:1
PFCOUNT lab:practice:hll:a
PFADD lab:practice:hll:a user:1
PFADD lab:practice:hll:a user:3
PFCOUNT lab:practice:hll:a
```

Trả lời: tại sao không thể coi kết quả `PFADD` là số user mới? Vì sao `PFCOUNT` thường gần 2 rồi gần 3, dù các lệnh `PFADD` nhận tổng số element lớn hơn?

### Bài B — So sánh `PFCOUNT` của từng ngày và phép hợp

```redis
PFADD lab:practice:hll:day1 u:a u:b u:c
PFADD lab:practice:hll:day2 u:b u:c u:d
PFCOUNT lab:practice:hll:day1
PFCOUNT lab:practice:hll:day2
PFCOUNT lab:practice:hll:day1 lab:practice:hll:day2
```

Hãy vẽ sơ đồ Venn cho hai tập ID thực tế. Kỳ vọng về số distinct của hợp là bao nhiêu? Giải thích vì sao cộng hai estimate đơn lẻ là sai khi `u:b` và `u:c` xuất hiện ở cả hai ngày.

### Bài C — Tạo sketch tổng hợp bằng `PFMERGE`

```redis
PFMERGE lab:practice:hll:union lab:practice:hll:day1 lab:practice:hll:day2
PFCOUNT lab:practice:hll:union
TYPE lab:practice:hll:union
MEMORY USAGE lab:practice:hll:union
```

So sánh estimate của `lab:practice:hll:union` với `PFCOUNT` trên hai key nguồn. Sau đó thử thêm một ID mới vào key union, kiểm tra `PFCOUNT` và giải thích vì sao key union có thể tiếp tục được cập nhật.

### Bài D — Chọn mô hình cho dữ liệu lớn

Một hệ thống Java có 40 triệu sự kiện truy cập mỗi ngày nhưng chỉ khoảng 2 triệu user duy nhất. Cần dashboard báo số unique theo ngày/tuần, còn hệ thống trao thưởng chỉ cho phép một user nhận thưởng một lần.

Đề xuất:

1. Cấu trúc Redis dùng để ước lượng unique cho dashboard.
2. Cấu trúc hoặc database dùng để quyết định chính xác người đã nhận thưởng.
3. Key pattern theo ngày, chính sách TTL và cách kết hợp thành báo cáo tuần.
4. Cách xử lý dữ liệu đến muộn hoặc một user xuất hiện ở nhiều ngày.
5. Rủi ro khi dùng `PFADD` trả `1` làm bằng chứng “lần đầu”.
6. Nếu chạy Redis Cluster, cách bố trí slot để merge và đánh đổi tải của một hash tag.

### Câu hỏi tự đánh giá

1. `PFADD` trả `1` có đồng nghĩa đã phát hiện chính xác một ID mới không?
2. `PFCOUNT a b` trả tổng hai estimate hay estimate của **hợp**?
3. `PFMERGE` trả cardinality hay một trạng thái hoàn thành? Muốn lấy cardinality của đích phải gọi lệnh nào?
4. Vì sao kết quả `PFCOUNT` có thể khác `SCARD` trên cùng tập ID?
5. HLL có thể cho biết danh sách người dùng đã quan sát hoặc loại một user đơn lẻ không?
6. Vì sao hai user có thể bị đếm thành hai giá trị dù là cùng người thực, bất kể thuật toán HLL đúng?
7. Tại sao một sketch HLL có thể có kích thước gần cố định khi số unique tăng rất lớn?
8. `PFMERGE` vào key đích đã tồn tại có thể gây vấn đề gì cho thống kê cửa sổ 7 ngày?
9. Nếu cần phép hợp hai key HLL trong Redis Cluster, yêu cầu hash slot là gì?
10. Vì sao HLL không nên là nguồn duy nhất để thực hiện nghĩa vụ thanh toán, giới hạn quota hoặc quyền truy cập?

## 15. Ghi nhớ

**`PFADD` cập nhật sketch**, không xác nhận chính xác member mới; **`PFCOUNT` trả số lượng phân biệt ước lượng** của một hoặc nhiều sketch; **`PFMERGE` lưu hợp các sketch vào key đích**. HLL dùng bộ nhớ nhỏ và gần cố định, đánh đổi bằng sai số thống kê cùng việc không hỗ trợ liệt kê, kiểm tra thành viên hay xóa riêng một element.

Khi thiết kế Redis cho analytics trong ứng dụng Java, hãy chuẩn hóa định danh, tách key theo giai đoạn/tenant, hiểu rõ TTL cấp key và tình huống đích merge đã có dữ liệu. Với Redis Cluster, lệnh hợp nhiều key cần bố trí cùng hash slot hoặc chọn chiến lược tổng hợp riêng. **Dùng HyperLogLog cho số liệu gần đúng; dùng Set hoặc nguồn dữ liệu có tính duy nhất chính xác khi nghiệp vụ đòi kết quả tuyệt đối.**
