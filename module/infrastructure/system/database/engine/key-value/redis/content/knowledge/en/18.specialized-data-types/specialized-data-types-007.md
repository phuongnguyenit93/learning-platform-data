# Count-Min Sketch: ước lượng tần suất xuất hiện trong Redis

## 1. Bài toán: đếm hàng triệu loại sự kiện mà không lưu hàng triệu bộ đếm

Trong hệ thống Redis phục vụ ứng dụng Java, nhiều tác vụ cần biết **một giá trị xuất hiện bao nhiêu lần**, chẳng hạn:

- Mã sản phẩm `sku:42` đã được xem bao nhiêu lần?
- Một từ khóa tìm kiếm xuất hiện bao nhiêu lần trong một giờ?
- Một URL, loại lỗi hoặc mã thiết bị xuất hiện thường xuyên đến mức nào?
- Những giá trị nào **có thể** là nguồn lưu lượng lớn để cần kiểm tra tiếp?

Nếu tập giá trị khác nhau ít, có thể dùng Hash chứa một bộ đếm chính xác cho mỗi item:

```redis
HINCRBY lab:exact:views sku:42 1
HINCRBY lab:exact:views sku:77 1
HGET lab:exact:views sku:42
```

Nhưng khi có hàng triệu URL hoặc truy vấn tìm kiếm khác nhau, Redis Hash cần lưu **tên của từng item và giá trị đếm**; số lượng phần tử và bộ nhớ có thể tăng liên tục.

**Count-Min Sketch (CMS)** là cấu trúc dữ liệu xác suất giúp ước lượng **tần suất của một item** với bộ nhớ chủ yếu do kích thước bảng đếm được chọn lúc tạo, thay vì phải lưu từng item. CMS đổi độ chính xác tuyệt đối lấy mức sử dụng bộ nhớ và chi phí thao tác có thể kiểm soát.

Trong Redis, các lệnh thường dùng mang tiền tố `CMS.`, ví dụ `CMS.INITBYPROB`, `CMS.INCRBY`, `CMS.QUERY`, `CMS.MERGE` và `CMS.INFO`. Chúng chỉ có trên deployment hỗ trợ **Count-Min Sketch** (RedisBloom hoặc khả năng probabilistic data tương ứng, tùy bản Redis). Một Redis server chỉ có String, Hash, List, Set và Sorted Set truyền thống **không tự có** các lệnh `CMS.*`.

**Mục tiêu học tập**

1. Giải thích nguyên lý bảng đếm nhiều hàng và va chạm hash.
2. Phân biệt **số lần xuất hiện**, **số phần tử khác nhau** và **sự hiện diện của phần tử**.
3. Hiểu `width`, `depth`, `error`, `probability` và quan hệ với bộ nhớ, CPU, sai số.
4. Dùng đúng `CMS.INITBYDIM`, `CMS.INITBYPROB`, `CMS.INCRBY`, `CMS.QUERY`, `CMS.MERGE`, `CMS.INFO`.
5. Nhận biết giới hạn: giá trị trả có thể bị ước lượng cao, không thể liệt kê mọi item, không tự tạo bảng Top-K.
6. Thiết kế khóa theo ngày/tenant, TTL, Redis Cluster và tích hợp qua Java client.

## 2. CMS khác một bộ đếm và HyperLogLog ở đâu?

Giả sử luồng sự kiện là:

```text
sku:42, sku:77, sku:42, sku:91, sku:42, sku:77
```

Từ luồng đó có ba thống kê khác nhau:

| Câu hỏi | Kết quả chính xác trong ví dụ | Cấu trúc Redis nên cân nhắc |
| --- | --- | --- |
| Có **bao nhiêu sự kiện**? | 6 | `INCR` trên String số. |
| Có **bao nhiêu item khác nhau**? | 3 | `SCARD` trên Set (exact) hoặc HyperLogLog `PFCOUNT` (approximate). |
| `sku:42` xuất hiện **bao nhiêu lần**? | 3 | `HINCRBY` (exact) hoặc `CMS.QUERY` (approximate). |
| Item nào có **tần suất cao nhất**? | `sku:42` | Tập bộ đếm chính xác/Sorted Set, hoặc Top-K chuyên biệt kết hợp kiểm chứng. |

CMS trả lời câu hỏi **tần suất theo một item đã biết**. Nó không thay thế HyperLogLog để ước lượng cardinality, cũng không thay thế Bloom filter để kiểm tra sự hiện diện với xác suất dương tính giả.

**Quan trọng:** `CMS.QUERY sketch "sku:42"` trả tần suất **ước lượng** của `sku:42`. Nó không cho biết danh sách các item từng gặp, vì sketch không lưu danh sách đó.

## 3. Cơ chế hoạt động: width, depth và min

Một CMS tiêu chuẩn có **`depth` hàng**, mỗi hàng chứa **`width` ô đếm**. Mỗi item được ánh xạ qua một hàm băm tương ứng tới một ô ở **mỗi hàng**.

```text
                   Count-Min Sketch

                       width = 6
             ┌────┬────┬────┬────┬────┬────┐
 hash_1(x) ->│  2 │  7 │  1 │  0 │  5 │  3 │  Hàng 1
             ├────┼────┼────┼────┼────┼────┤
 hash_2(x) ->│  0 │  3 │  6 │  4 │  1 │  2 │  Hàng 2
             ├────┼────┼────┼────┼────┼────┤
 hash_3(x) ->│  4 │  0 │  2 │  5 │  3 │  1 │  Hàng 3
             └────┴────┴────┴────┴────┴────┘

                       depth = 3
```

Các số trong hình chỉ để minh họa cấu trúc; vị trí thật do hàm băm và nội dung item quyết định.

Khi nhận một sự kiện mới có item `x` và trọng số dương `c`, về mặt ý tưởng CMS:

1. Tính vị trí cột của `x` trong từng hàng.
2. Tăng ô tương ứng ở mỗi hàng lên `c`.
3. Khi truy vấn `x`, đọc các ô tương ứng và trả **giá trị nhỏ nhất**.

```text
estimate(x) = min(counter[0][h0(x)],
                  counter[1][h1(x)],
                  ...,
                  counter[depth-1][h(x)])
```

### Vì sao phải lấy min?

Nhiều item khác nhau có thể bị **va chạm hash** vào cùng một ô. Ô đếm khi đó phản ánh nhiều item, nên có thể lớn hơn tần suất thật của riêng `x`.

Giả sử một item thật sự xuất hiện 20 lần, nhưng các ô của nó ở ba hàng có giá trị:

```text
Hàng 1: 26   (20 lần của x và 6 lần do va chạm)
Hàng 2: 21   (20 lần của x và 1 lần do va chạm)
Hàng 3: 24   (20 lần của x và 4 lần do va chạm)
estimate(x) = min(26, 21, 24) = 21
```

Truy vấn ước lượng **21** dù số thật là **20**. Lấy min giúp giảm ảnh hưởng của va chạm so với lấy trung bình hoặc cộng các ô.

Với luồng chỉ có cập nhật **không âm**, counters chưa bị tràn, CMS chuẩn thường có tính chất:

```text
trueFrequency(x) <= estimate(x)
```

Nó có xu hướng **ước lượng cao** do va chạm, không phải lỗi ngẫu nhiên hai phía như nhiều thuật toán khác. Đây là tính chất cần hiểu khi dùng CMS để nhận diện ứng viên có tần suất lớn.

Nếu deployment cho phép **giảm bộ đếm bằng increment âm**, hoặc counter bị tràn/bão hòa, các bảo đảm một phía dựa trên mô hình chỉ tăng **không còn được áp dụng máy móc**.

## 4. Sai số: width quyết định mức lệch, depth quyết định xác suất

Trong mô hình CMS chuẩn với các hash phù hợp và cập nhật không âm, một cách diễn giải phổ biến là:

```text
f(x) <= f_hat(x) <= f(x) + ε × T
                         với xác suất ít nhất 1 - δ
```

Trong đó:

- `f(x)`: tần suất thật của item `x`.
- `f_hat(x)`: tần suất ước lượng từ sketch.
- `T`: **tổng trọng số sự kiện đã cập nhật**, không phải số item khác nhau.
- `ε` (*error*): tỷ lệ sai số phụ thuộc bề rộng `width`.
- `δ` (*probability*): ngưỡng xác suất vượt sai số, liên quan đến độ sâu `depth`.

Ví dụ:

```text
T = 1.000.000 lượt
ε = 0,001  (0,1% tổng số lượt)
δ = 0,01   (1% xác suất không giữ được giới hạn sai số trên)

Ngưỡng sai số cộng thêm: ε × T = 1.000 lượt
```

Với một item thật có 20.000 lượt, giới hạn theo mô hình thống kê là ước lượng không vượt 21.000 với xác suất ít nhất 99% cho điều kiện tương ứng. **Không** có nghĩa “mọi item sai tối đa 0,1% của chính số lượt item đó”.

### Hệ quả cho item hiếm

Nếu `T=10.000.000` và `ε=0,001`, độ lệch cộng thêm có thể lên tới **10.000** trong ngưỡng được mô tả. Một item xuất hiện 5 lần có thể có ước lượng quá cao để dùng cho một quyết định cần độ chính xác đơn vị.

Để phân biệt các item tần suất vài chục, phải chọn error nhỏ hơn nhiều, giảm miền dữ liệu hoặc dùng bộ đếm chính xác cho nhóm item quan trọng.

### Thay đổi width/depth ảnh hưởng gì?

- **Tăng width:** ít va chạm trên mỗi hàng hơn, giảm kích thước sai số; phải dùng nhiều bộ nhớ hơn.
- **Tăng depth:** nhiều cơ hội có ít nhất một hàng va chạm nhỏ, giảm xác suất sai số lớn; tăng bộ nhớ và số thao tác hash/counter mỗi lần.
- **Giảm error:** Redis thường cần width lớn hơn.
- **Giảm probability (δ):** Redis thường cần depth lớn hơn, vì muốn xác suất thất bại nhỏ hơn.

Tham số `probability = 0,01` **không có nghĩa CMS sai 1% số đếm**. Nó nói về khả năng vượt ngưỡng sai số đã yêu cầu. Và `error=0,001` cũng **không bảo đảm** ước lượng của mọi item luôn sát đúng 0,1% giá trị riêng.

## 5. Chọn kích thước bằng CMS.INITBYDIM và CMS.INITBYPROB

Redis cung cấp hai cách khởi tạo cơ bản.

### Cách A — Khai báo kích thước cụ thể

```redis
CMS.INITBYDIM lab:cms:dim 2000 5
CMS.INFO lab:cms:dim
```

Cú pháp:

```redis
CMS.INITBYDIM key width depth
```

Trong ví dụ, `width=2000` là số ô đếm mỗi hàng, `depth=5` là số hàng. Chọn cách này khi bạn đã có kết quả benchmark, biết ngân sách bộ nhớ hoặc cần các sketch có **kích thước giống nhau để merge**.

### Cách B — Khai báo sai số mục tiêu

```redis
CMS.INITBYPROB lab:cms:prob 0.001 0.01
CMS.INFO lab:cms:prob
```

Cú pháp:

```redis
CMS.INITBYPROB key error probability
```

Trong ví dụ, `error=0,001` tương ứng tỷ lệ 0,1% tổng lượng cập nhật, còn `probability=0,01` là mức xác suất vượt giới hạn sai số. Redis chọn các kích thước nội bộ dựa trên hai ngưỡng. Không mặc định kết quả width/depth trùng `2000 × 5` trong ví dụ khởi tạo thủ công; hãy đọc `CMS.INFO`.

**Cả hai lệnh khởi tạo** trả `OK` khi tạo thành công và báo lỗi nếu key đích đã tồn tại. Không nên gọi `CMS.INITBYPROB` mỗi lần web request chỉ để “bảo đảm sketch có sẵn”; khởi tạo cần thực hiện trong quy trình tạo namespace/key có kiểm soát tranh chấp.

### Định cỡ RAM từ số ô đếm

Với các triển khai CMS dùng **counter 4 byte**, phần bộ đếm thô ước tính:

```text
memoryCounters = width × depth × 4 bytes
               = 2.000 × 5 × 4
               = 40.000 bytes (khoảng 39,1 KiB)
```

Chưa tính key, metadata sketch và chi phí cấp phát của Redis. Ở các phiên bản Redis mới hơn có thể hỗ trợ **kích thước counter tùy chọn** (ví dụ 1/2/4/8 byte từ Redis 8.12 trên những triển khai hỗ trợ), nên không áp dụng cứng công thức 4 byte cho mọi môi trường. Kích thước cell ảnh hưởng giới hạn đếm tối đa và xử lý tràn; cần kiểm tra phiên bản, tùy chọn khởi tạo và `CMS.INFO`.

Nếu ứng dụng có 10.000 key CMS, ngay cả 40 KB cho các ô mỗi key đã khoảng **400 MB phần counter thô**; cộng thêm chi phí metadata, TTL và Redis server. Không gọi CMS là “bộ nhớ không đáng kể” khi tạo sketch riêng cho hàng triệu tenant/item.

## 6. Kiểm tra Redis có hỗ trợ CMS trước khi chạy

Các lệnh `CMS.*` thuộc khả năng dữ liệu xác suất. Tùy deployment, chúng đến từ RedisBloom, Redis Stack hoặc Redis đã tích hợp tính năng tương ứng.

Trên Redis thử nghiệm:

```redis
INFO server
COMMAND INFO CMS.INITBYDIM CMS.INITBYPROB CMS.INCRBY CMS.QUERY CMS.MERGE CMS.INFO
```

Nếu có quyền, có thể kiểm tra thêm:

```redis
MODULE LIST
```

Nếu `COMMAND INFO` cho thấy lệnh CMS không có, server đang kết nối có thể không hỗ trợ, hoặc bản phân phối/phiên bản khác mong đợi. Đừng thay lệnh `CMS.QUERY` bằng `GET` rồi nghĩ Redis String thông thường biết tính tần suất. `MODULE LIST` cũng không phải chứng cứ duy nhất vì một số bản Redis tích hợp trực tiếp tính năng.

Cần phân biệt lỗi:

- **Unknown command:** server không đăng ký lệnh cần thiết.
- **NOPERM:** ACL của tài khoản không cho phép lệnh hoặc key.
- **Missing key:** sketch chưa được khởi tạo.
- **Wrong type:** key đã chứa kiểu khác; namespace bị trùng hoặc dùng sai.
- **Invalid parameter:** width, depth, error, probability hoặc increment không hợp lệ với phiên bản.

Không tự nâng quyền ứng dụng chỉ để thử `MODULE LIST` trên hệ thống quản lý. Nên sử dụng tài khoản chẩn đoán với quyền tối thiểu khi cần kiểm tra.

## 7. CMS.INCRBY: ghi nhận tần suất theo item

Cú pháp:

```redis
CMS.INCRBY key item increment [item increment ...]
```

Sketch **phải được khởi tạo trước**. Một câu lệnh có thể tăng nhiều item, với số nguyên cộng thêm tương ứng. Lệnh trả một **dãy số đếm ước lượng sau cập nhật**, theo thứ tự các item được truyền, không phải `OK` và cũng không phải số item mới.

Ví dụ dùng key mới:

```redis
CMS.INITBYPROB lab:cms:views 0.001 0.01
CMS.INCRBY lab:cms:views sku:42 3
CMS.INCRBY lab:cms:views sku:77 2 sku:91 1
CMS.INCRBY lab:cms:views sku:42 4
CMS.QUERY lab:cms:views sku:42 sku:77 sku:91
```

Trong ví dụ lý tưởng không va chạm đáng kể, các ước lượng gần `7`, `2`, `1`. Số được trả bởi `CMS.INCRBY ... sku:42 4` là **ước lượng hiện tại sau khi cộng 4**, không nhất thiết bằng `4`.

### Khi nào dùng increment lớn hơn 1?

Nếu một batch thống kê cho biết `sku:42` được xem 1.000 lần, có thể dùng:

```redis
CMS.INCRBY lab:cms:views sku:42 1000
```

Lệnh xử lý một trọng số 1.000 thay vì gửi 1.000 lệnh riêng. Nhưng batch phải đã được tổng hợp **đúng nghiệp vụ**; một retry gửi lại cùng batch có thể làm tần suất tăng lần nữa. CMS **không tự loại trùng sự kiện hoặc batch**.

### Increment âm và khác biệt phiên bản

Mô hình CMS cơ bản là **insert-only với increment không âm**. Một số phiên bản Redis/CMS mới hơn hỗ trợ increment âm hoặc kích thước cell khác nhau; bản cũ có thể từ chối increment âm. Vì vậy:

1. **Không mặc định** `CMS.INCRBY key item -1` chạy được trên mọi môi trường.
2. Nếu cần giảm/xóa số lần xuất hiện, phải kiểm tra version/counter/underflow behavior và thử trong môi trường kiểm thử.
3. Khi dùng phép giảm, **không áp dụng nguyên xi** cam kết “ước lượng không thấp hơn số thật” của mô hình CMS chỉ tăng.
4. Nếu nghiệp vụ yêu cầu sửa/cancel giao dịch chính xác, ưu tiên bộ đếm exact hoặc tái tạo sketch từ dữ liệu sự kiện tin cậy.

Với dữ liệu quan trọng, kiểm tra phản hồi lỗi **overflow/underflow** và không tiếp tục báo cáo một ước lượng như hợp lệ sau khi thao tác cập nhật thất bại.

## 8. CMS.QUERY: đọc tần suất ước lượng

Cú pháp:

```redis
CMS.QUERY key item [item ...]
```

Ví dụ:

```redis
CMS.QUERY lab:cms:views sku:42
CMS.QUERY lab:cms:views sku:42 sku:77 sku:91 sku:missing
```

Kết quả là một mảng số nguyên theo đúng thứ tự item được hỏi. Với tập ví dụ nhỏ và va chạm ít, một item chưa từng xuất hiện có thể trả `0`. **Nhưng không có bảo đảm rằng mọi item chưa từng gặp luôn trả 0**: item lạ có thể va chạm với item đã cập nhật ở tất cả các hàng và nhận một ước lượng dương.

Vì vậy:

- `CMS.QUERY > 0` **không chứng minh item từng xuất hiện**.
- `CMS.QUERY = 0` trong mô hình chỉ tăng, chưa tràn, thường cho thấy không có cập nhật dương đã ghi nhận cho item đó, nhưng không thay thế nguồn dữ liệu kiểm toán hay kiểm tra bảo mật.
- Giá trị lớn chỉ nên được xem như **ước lượng** trước khi dùng làm quyết định nghiệp vụ có chi phí cao.

Không có lệnh CMS kiểu `CMS.GETALL` để liệt kê danh sách item. Muốn khảo sát top SKU trong tập ứng viên, ứng dụng cần biết danh sách SKU từ catalog, Set/Top-K, bảng dữ liệu hoặc luồng sự kiện khác.

## 9. CMS.INFO: quan sát cấu hình và tổng trọng số

```redis
CMS.INFO lab:cms:views
```

Thông tin cơ bản của sketch gồm:

| Trường | Ý nghĩa | Tránh hiểu sai |
| --- | --- | --- |
| `width` | Số ô đếm mỗi hàng. | Không phải số item được lưu. |
| `depth` | Số hàng/băm của sketch. | Không phải số lần truy vấn. |
| `count` | Tổng trọng số cập nhật trong sketch theo ngữ nghĩa triển khai. | **Không phải** số item khác nhau và không phải một tần suất riêng lẻ. |

Với `CMS.INITBYPROB`, hãy dùng `CMS.INFO` để biết width/depth **thực tế**, rồi tính sai số theo tổng lượng cập nhật và ước tính mức dùng RAM. Một số phiên bản hỗ trợ counter cell size có thể trả thêm thuộc tính tương ứng.

Đọc thêm chi phí bộ nhớ:

```redis
MEMORY USAGE lab:cms:views
INFO memory
INFO commandstats
```

`MEMORY USAGE` phản ánh bộ nhớ Redis cấp phát cho sketch theo cơ chế tương ứng; `INFO memory` phản ánh mức dùng của cả server. Không suy luận tổng RSS bằng `width × depth × 4` hay lấy `CMS.INFO count` làm chỉ số unique users.

**Giám sát hữu ích:** chiều rộng/sâu, trọng số tổng, dung lượng key, số lỗi cập nhật, tỷ lệ retry, p95/p99 latency, số sketch theo tenant/period, TTL và độ lệch thực tế so với một mẫu đếm exact.

## 10. CMS.MERGE: hợp nhất tần suất giữa nhiều nguồn

Cú pháp:

```redis
CMS.MERGE destination numKeys source [source ...] [WEIGHTS weight ...]
```

`CMS.MERGE` kết hợp các bảng đếm của nhiều sketch; nó trả `OK` khi thành công, **không** trả tần suất hay danh sách item.

**Điều kiện rất quan trọng:** tất cả sketch nguồn **và sketch đích phải tồn tại và có cùng `width`/`depth`** theo ngữ nghĩa lệnh thông dụng. Không được bỏ bước khởi tạo đích rồi mặc định Redis tạo nó khi merge. Cần lựa chọn cấu hình thống nhất cho những sketch có dự định hợp nhất.

Ví dụ:

```redis
CMS.INITBYDIM lab:cms:day1 2000 5
CMS.INITBYDIM lab:cms:day2 2000 5
CMS.INITBYDIM lab:cms:both 2000 5

CMS.INCRBY lab:cms:day1 sku:42 10 sku:77 4
CMS.INCRBY lab:cms:day2 sku:42 6 sku:91 2

CMS.MERGE lab:cms:both 2 lab:cms:day1 lab:cms:day2
CMS.QUERY lab:cms:both sku:42 sku:77 sku:91
CMS.INFO lab:cms:both
```

Trong tình huống không có va chạm, kết quả gần `sku:42 = 16`, `sku:77 = 4`, `sku:91 = 2`. Đó là **tổng số lượt sự kiện theo item** từ hai ngày, không phải số lượng người dùng duy nhất của hai ngày.

### WEIGHTS: nhân trọng số của nguồn

```redis
CMS.INITBYDIM lab:cms:weighted 2000 5
CMS.MERGE lab:cms:weighted 2 lab:cms:day1 lab:cms:day2 WEIGHTS 1 3
CMS.QUERY lab:cms:weighted sku:42
```

Trong ví dụ, trọng số của ngày 2 được nhân 3 theo cách kết hợp bộ đếm của lệnh. Kết quả gần `10 + 3 × 6 = 28` với `sku:42` nếu không có va chạm. Đây là **thống kê có trọng số**, không còn là tổng lượt truy cập thật không trọng số; chỉ dùng khi nghiệp vụ có ý nghĩa tương ứng.

**Cảnh báo merge:**

- `numKeys` phải bằng số lượng sketch nguồn; số `WEIGHTS` cần khớp số nguồn.
- Kích thước khác nhau sẽ bị từ chối; `INITBYPROB` cùng giá trị có thể cho kích thước phù hợp nhưng vẫn nên xác nhận bằng `CMS.INFO`.
- Nếu một sketch đích đã chứa dữ liệu, cần hiểu chính xác ngữ nghĩa ghi đè/tổng hợp của phiên bản hiện tại trước khi dùng làm báo cáo nhiều kỳ. Cách dễ kiểm soát là dùng **key đích mới, đã khởi tạo và chưa ghi sự kiện** cho mỗi kỳ tổng hợp.
- Không merge nguồn chứa dữ liệu chồng thời gian ngoài cửa sổ báo cáo mà không có quy tắc chống đếm đôi.
- Không kỳ vọng có thể **trừ một sketch cũ khỏi sketch tổng** để có sliding window chính xác.

Với Redis Cluster, lệnh nhiều key yêu cầu bố trí slot phù hợp; xem phần thiết kế Cluster bên dưới.

## 11. CMS không tự tìm ra Top-K hoặc heavy hitters

Hãy phân biệt:

```text
CMS.QUERY(key, "sku:42")       -> Ước lượng tần suất của item biết trước
TOPK.LIST(key)                -> Danh sách ứng viên top item, trên server hỗ trợ TopK
ZREVRANGE(key, 0, 9, ...)     -> Top item từ dữ liệu exact đã đưa vào Sorted Set
```

CMS không lưu bảng ánh xạ item → counter riêng như Hash. Nó chỉ có bảng đếm đã bị nhiều item chia sẻ. Do đó Redis không có cách trực tiếp liệt kê mọi tên item từ một CMS.

### Nhận diện ứng viên vượt ngưỡng

Giả sử cần cảnh báo những SKU có hơn 10.000 lượt trong ngày:

1. Lấy **danh sách SKU ứng viên** từ catalog/luồng sự kiện/Top-K tracker khác.
2. Chạy `CMS.QUERY` cho các SKU ứng viên.
3. Nếu estimate lớn hơn ngưỡng, đánh dấu **ứng viên cần kiểm chứng**.
4. Với quyết định tốn tiền hoặc có tác động tới khách hàng, xác minh bằng số đếm exact hoặc dữ liệu sự kiện nguồn.

Trong mô hình CMS chỉ tăng, estimate có thể cao hơn thật do va chạm; ngưỡng có thể gây **false positive** khi chỉ dùng estimate. Ngược lại, nếu estimate thực sự dưới ngưỡng, item không thể có tần suất thật lớn hơn estimate trong giả định lý thuyết đã nêu.

**Top-K module** được thiết kế cho mục tiêu giữ ứng viên tần suất cao. **Sorted Set** thích hợp khi ứng dụng duy trì điểm exact; với mỗi item, dùng `ZINCRBY` nhưng số member/bộ nhớ tăng theo số item phân biệt. Chọn cấu trúc theo yêu cầu nghiệp vụ thay vì dùng CMS cho cả ba bài toán.

## 12. Thiết kế khóa, TTL và cửa sổ thời gian

CMS không tự biết “hôm nay”, “tuần này” hoặc “30 phút gần nhất”. Mỗi sketch chỉ tóm tắt các cập nhật đã được ghi vào **key** của nó. Muốn thống kê theo thời gian, cần đặt tên và vòng đời của key tương ứng.

Ví dụ:

```text
metrics:cms:views:tenant42:2026-11-28
metrics:cms:views:tenant42:2026-11-29
metrics:cms:views:tenant42:week-48
```

Trong một thiết kế **1 key mỗi ngày**, ứng dụng:

- Chọn đúng ngày theo định nghĩa nghiệp vụ và timezone thống nhất.
- Khởi tạo sketch với width/depth giống các ngày muốn merge.
- Ghi `CMS.INCRBY` mỗi khi có sự kiện, hoặc cộng theo batch đã xử lý idempotency.
- Gắn TTL cho **toàn key sketch**, không cho từng item.
- Khi cần báo cáo hai ngày, `CMS.MERGE` vào một sketch đích được khởi tạo riêng.

Ví dụ TTL:

```redis
CMS.INITBYDIM lab:cms:ttl 2000 5
CMS.INCRBY lab:cms:ttl sku:42 1
EXPIRE lab:cms:ttl 172800
TTL lab:cms:ttl
```

Ở đây 172.800 giây tương ứng **48 giờ**. Lệnh `EXPIRE` áp dụng cho **toàn bộ sketch**; không thể đặt TTL khác nhau cho `sku:42` và `sku:77` trong cùng key. Cập nhật `CMS.INCRBY` không nên được hiểu là tự động gia hạn TTL; ứng dụng phải chọn chính sách rõ ràng.

### Cửa sổ trượt

Một key CMS tổng hợp “30 ngày gần nhất” không tự loại đóng góp của ngày đã ra khỏi cửa sổ. Cách an toàn hơn về ý nghĩa là giữ **sketch theo từng ngày/giờ**, sau đó tạo sketch tổng hợp cho đúng những khoảng cần báo cáo, hoặc chuyển sang mô hình exact/event store khi cần cửa sổ cập nhật liên tục và có thể xóa chính xác.

Với 30 key mỗi tenant, cần dự toán **tổng số sketch** và RAM. Nếu tenant có lưu lượng rất thấp, dùng riêng một CMS lớn cho mỗi ngày có thể lãng phí hơn dùng một bộ đếm exact nhỏ.

### Sự kiện đến muộn và retry

Nếu sự kiện hôm qua đến hôm nay, chọn key theo **event time** hay **processing time** phải được thống nhất. Nếu sketch hôm qua đã hết TTL, cập nhật muộn có thể thất bại hoặc phải khởi tạo lại theo quy trình được phê duyệt. Nếu batch gửi lại sau timeout, CMS có thể **cộng trùng**. Lập kế hoạch dedup theo ID sự kiện/batch hoặc dùng nguồn dữ liệu có thể rebuild để giữ chất lượng thống kê.

## 13. Redis Cluster, replication và durability

### Cluster định tuyến theo key

Một CMS là **một Redis key**. Redis Cluster phân phối key theo hash slot; mọi ô đếm trong cùng một sketch không tự được phân tán theo item lên nhiều primary. Một key nhận hàng trăm nghìn cập nhật/giây có thể trở thành **hot key** dù cluster có nhiều node.

Nếu `CMS.MERGE` thao tác trực tiếp trên nhiều key trong Cluster, các key nguồn và đích cần thuộc hash slot phù hợp với ràng buộc đa key của lệnh. Có thể dùng hash tag có chủ đích:

```text
metrics:{tenant42}:cms:2026-11-28
metrics:{tenant42}:cms:2026-11-29
metrics:{tenant42}:cms:week-48
```

Ba key có cùng `{tenant42}` được định tuyến cùng slot, giúp merge trong cùng nhóm. **Đánh đổi:** nếu đặt toàn bộ ngày/cửa sổ của một tenant rất lớn vào cùng slot, tải có thể tập trung. Không áp dụng một hash tag chung cho mọi tenant chỉ để tránh `CROSSSLOT`.

Nếu dữ liệu được shard theo tenant/nguồn khác slot, không thể chỉ cộng các kết quả `CMS.QUERY` từng shard rồi coi đó là kết quả tương đương sketch đã merge trong mọi hoàn cảnh. Cần định nghĩa cách tổng hợp phù hợp, bởi sai số va chạm và các trọng số ở từng sketch có thể khác nhau.

### Replication và persistence

CMS là dữ liệu trong Redis; các đặc tính phục hồi phụ thuộc deployment, cấu hình RDB/AOF, replication và khả năng tương thích module/tính năng. Không tự coi CMS là nguồn dữ liệu kiểm toán bền vững nếu hệ thống chỉ giữ cache volatile. Nếu sketch mất sau failover hoặc hết hạn, cần có pipeline có thể **replay/rebuild** từ event source đáng tin cậy.

Chọn định kỳ backup/snapshot dựa theo RPO/RTO của thống kê và kiểm tra thực tế các node có cùng khả năng đọc định dạng CMS.

## 14. Tích hợp Java: ưu tiên API có hỗ trợ CMS

Trong hệ sinh thái Java có nhiều Redis client. **Không nên giả định** mọi giao diện RedisCommands của Lettuce hoặc Jedis ở mọi phiên bản đều có phương thức CMS giống nhau. Redis CMS thuộc nhóm lệnh chuyên biệt; hãy dùng phiên bản client/module hỗ trợ hoặc API custom command phù hợp, với xử lý lỗi rõ ràng.

Ví dụ với **Jedis** ở phiên bản có hỗ trợ `cmsInitByProb`, `cmsIncrBy`, `cmsQuery` và `cmsInfo`:

```java
import redis.clients.jedis.Jedis;
import java.util.List;
import java.util.Map;

public class RedisCountMinSketchExample {
    public static void main(String[] args) {
        // Chỉ chạy trên Redis thử nghiệm có Count-Min Sketch.
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String key = "lab:cms:java-demo";

            // Một key mới chỉ được khởi tạo một lần.
            jedis.cmsInitByProb(key, 0.001d, 0.01d);

            long afterSku42 = jedis.cmsIncrBy(key, "sku:42", 10L);
            jedis.cmsIncrBy(key, "sku:77", 4L);
            jedis.cmsIncrBy(key, "sku:42", 3L);

            List<Long> estimates = jedis.cmsQuery(key, "sku:42", "sku:77");
            Map<String, Object> info = jedis.cmsInfo(key);

            System.out.println("sku:42 after first batch ~ " + afterSku42);
            System.out.println("sku:42 estimate ~ " + estimates.get(0));
            System.out.println("sku:77 estimate ~ " + estimates.get(1));
            System.out.println("width=" + info.get("width"));
            System.out.println("depth=" + info.get("depth"));
            System.out.println("total count=" + info.get("count"));
        }
    }
}
```

**Phân tích:**

- `afterSku42` là số đếm **ước lượng sau cập nhật**, không phải xác nhận giao dịch chỉ xảy ra một lần.
- `cmsQuery` trả một danh sách kết quả cùng thứ tự với các item được hỏi.
- `cmsInfo` cho biết width/depth/count của sketch, không phải toàn bộ tên item.
- Nếu chạy lại `main` với cùng key, `cmsInitByProb` có thể báo lỗi key đã tồn tại; ví dụ được thiết kế cho **key thử nghiệm mới**.

Ở production, quy trình **khởi tạo key** nên đặt trong bước provisioning hoặc logic điều phối có kiểm tra tranh chấp; request thông thường chỉ gửi increment/query sau khi key đã sẵn sàng.

### Những điều cần làm trong dịch vụ Java thật

1. **Chuẩn hóa ID:** `sku:42` khác `SKU:42`, `42` và một mã đã bị đổi format. Nên dùng định danh bất biến và tenant namespace.
2. **Định nghĩa event:** một request retry có được tính lại không? Có dedup theo eventId hay chỉ cần thống kê gần đúng?
3. **Giới hạn input:** độ dài item, số item mỗi batch, lượng increment, quyền tenant và tần suất gọi API.
4. **Xử lý lỗi:** phân biệt key chưa init, ACL, overflow, timeout và Redis Cluster redirect.
5. **Quản lý client:** dùng TLS, auth/ACL, connection lifecycle và timeout; không tạo một client mới cho mỗi HTTP request.
6. **Quan sát:** metric của bản ghi được gửi, batch retry, `CMS.INFO`, bộ nhớ Redis và mẫu exact để ước lượng sai số thật.

CMS là một thống kê xác suất; **không** dùng riêng nó để áp quota chính xác, tính phí hóa đơn, trừ tồn kho hoặc chặn quyền của user.

## 15. Vận hành: độ phức tạp, bộ nhớ và độ tin cậy

| Lệnh | Chi phí đặc trưng | Lưu ý |
| --- | --- | --- |
| `CMS.INITBYDIM` | Cấp phát sketch theo width/depth. | Thao tác khởi tạo, không chạy trên mọi request. |
| `CMS.INITBYPROB` | Chọn kích thước theo ngưỡng rồi cấp phát. | Cần kiểm tra cấu hình và chi phí RAM. |
| `CMS.INCRBY` | Xử lý `M` item, mỗi item cập nhật theo depth. | Batching giảm round-trip nhưng increment quá lớn có thể tràn. |
| `CMS.QUERY` | Xử lý `M` item, đọc depth ô mỗi item. | Chỉ hỏi theo danh sách item đã biết. |
| `CMS.MERGE` | Kết hợp các sketch nguồn có kích thước bằng nhau. | Chi phí tăng theo số nguồn/kích thước sketch; thêm I/O và RAM đích. |
| `CMS.INFO` | Trả metadata của sketch. | `count` không phải distinct count. |

Redis docs thường mô tả thao tác trên **một item** CMS có chi phí gần hằng số đối với kích thước sketch đã chọn; nhưng nếu tăng depth, mỗi item cần thao tác với nhiều hàng hơn. Với `CMS.MERGE`, số nguồn lớn và sketch rộng/sâu vẫn có thể tạo tải CPU/memory. “O(1)” theo số item phân biệt không có nghĩa mọi cấu hình CMS có cùng thời gian chạy.

### Kiểm tra dữ liệu và thời gian đáp ứng

```redis
CMS.INFO lab:cms:views
MEMORY USAGE lab:cms:views
TTL lab:cms:views
INFO memory
INFO commandstats
```

Theo dõi **sai số có đo lường** bằng cách duy trì một tập nhỏ item có bộ đếm chính xác từ Hash/SQL/event log, sau đó so sánh `CMS.QUERY` ở từng mức tần suất. Cần kiểm tra cả item rất hiếm và rất phổ biến, dữ liệu phân phối lệch mạnh (*skew*), giờ cao điểm và tình huống update/error.

Không dùng `CMS.INFO count` để tự động điều chỉnh width/depth của **một sketch đã có** mà không có quy trình tạo key mới: các tham số cấu trúc chủ chốt được chọn lúc khởi tạo. Nếu cần sai số nhỏ hơn, thường phải tạo sketch mới với cấu hình thích hợp và **replay từ nguồn sự kiện**; không thể luôn chuyển một sketch nhỏ thành sketch lớn mà phục hồi đầy đủ các thông tin đã mất do va chạm.

## 16. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân hoặc hiểu lầm | Hướng xử lý |
| --- | --- | --- |
| `CMS.INCRBY` trả lỗi key không tồn tại. | CMS không được tự tạo như một số lệnh String/Hash. | Khởi tạo qua `CMS.INITBYDIM` hoặc `CMS.INITBYPROB`. |
| `CMS.INITBYPROB` lỗi khi chạy lại. | Key đã tồn tại. | Khởi tạo một lần, dùng key mới cho bài thử; không xóa dữ liệu production bừa bãi. |
| `CMS.QUERY` cao hơn Hash exact. | Va chạm counter gây ước lượng cao. | Đo sai số theo `ε × T`, tăng width khi tạo sketch mới. |
| `CMS.QUERY` cho item chưa từng thấy trả số dương. | Item đó va chạm với các item khác ở mọi hàng. | Không dùng CMS để xác nhận membership. |
| `CMS.INFO count` bị xem là số user duy nhất. | Đây là tổng trọng số cập nhật, không phải cardinality. | Dùng HyperLogLog hoặc Set theo đúng bài toán. |
| Merge thất bại vì width/depth không bằng nhau. | Các sketch được tạo bằng cấu hình khác. | Xác minh `CMS.INFO`; tạo đích và nguồn cùng cấu hình. |
| `CMS.MERGE` báo thiếu key. | Source hoặc destination chưa được khởi tạo. | Khởi tạo cả key đích và các nguồn trước khi merge. |
| `CMS.INCRBY` với số âm bị từ chối. | Phiên bản Redis/CMS không hỗ trợ hoặc ràng buộc counter. | Xem compatibility; dùng mô hình exact cho phép giảm chính xác. |
| `CMS.INCRBY` báo overflow. | Ô đếm đạt giới hạn biểu diễn của phiên bản/cell size. | Giới hạn increment, chọn kích thước cell/bộ phân đoạn phù hợp, có kế hoạch rebuild. |
| Giảm probability nhưng RAM tăng. | Cần tăng depth để giảm xác suất sai số lớn. | Đặt error/probability theo SLO thống kê và RAM. |
| Tạo hàng trăm nghìn key CMS làm Redis đầy RAM. | Mỗi sketch có bảng counter/metadata riêng. | Dự toán số key × bytes, chia retention hợp lý. |
| Redis báo `unknown command CMS.QUERY`. | Server chưa có Count-Min Sketch capability. | Kiểm tra `COMMAND INFO`, Redis version/edition/module. |
| Dữ liệu tháng trước vẫn ảnh hưởng thống kê 30 ngày. | Sketch tổng không tự loại đóng góp cũ. | Key theo kỳ và rebuild/merge lại cửa sổ đúng. |
| Batch retry làm count tăng quá mức. | CMS không có cơ chế dedup của sự kiện. | Dedup ở pipeline hoặc event store, retry có idempotency. |
| Cluster báo `CROSSSLOT` khi merge. | Các sketch nhiều key ở slot khác nhau. | Dùng hash tag có chủ đích hoặc tổng hợp theo kiến trúc riêng. |
| Cần biết 10 URL phổ biến nhất nhưng CMS không liệt kê được. | CMS chỉ ước lượng với các item đã biết. | Dùng Top-K tracker hoặc tập ứng viên kèm kiểm chứng. |

## 17. Thực hành trên Redis thử nghiệm

Chỉ thực hành với các key prefix `lab:` mới. Không xóa hoặc ghi đè key khác nếu đó có thể là dữ liệu của người dùng/worker khác.

### Bài A — Khởi tạo, cập nhật và truy vấn

```redis
CMS.INITBYPROB lab:exercise:cms:a 0.001 0.01
CMS.INCRBY lab:exercise:cms:a page:home 100 page:course 20 page:search 5
CMS.INCRBY lab:exercise:cms:a page:home 50
CMS.QUERY lab:exercise:cms:a page:home page:course page:search page:missing
CMS.INFO lab:exercise:cms:a
```

Ghi lại `width`, `depth`, `count`. Dự đoán vì sao `page:home` thường gần 150 nhưng không thể khẳng định estimate cho mọi input luôn chính xác. Nếu `page:missing` trả dương, giải thích nguyên nhân va chạm.

### Bài B — Thay đổi độ rộng và độ sâu

```redis
CMS.INITBYDIM lab:exercise:cms:small 20 2
CMS.INITBYDIM lab:exercise:cms:large 2000 5
CMS.INFO lab:exercise:cms:small
CMS.INFO lab:exercise:cms:large
MEMORY USAGE lab:exercise:cms:small
MEMORY USAGE lab:exercise:cms:large
```

Nạp **cùng một tập item và trọng số** vào cả hai sketch qua `CMS.INCRBY` hoặc chương trình Java thử nghiệm. So sánh `CMS.QUERY` với bộ đếm exact: sketch nhỏ có xu hướng va chạm nhiều hơn. Vì hash và dữ liệu cụ thể ảnh hưởng kết quả, không dự đoán rằng mỗi item chắc chắn có sai số lớn.

### Bài C — Merge thống kê giữa hai ngày

```redis
CMS.INITBYDIM lab:exercise:cms:day1 2000 5
CMS.INITBYDIM lab:exercise:cms:day2 2000 5
CMS.INITBYDIM lab:exercise:cms:merged 2000 5
CMS.INCRBY lab:exercise:cms:day1 x 30 y 10
CMS.INCRBY lab:exercise:cms:day2 x 20 z 5
CMS.MERGE lab:exercise:cms:merged 2 lab:exercise:cms:day1 lab:exercise:cms:day2
CMS.QUERY lab:exercise:cms:merged x y z
```

Kết quả kỳ vọng khi va chạm ít: `x ≈ 50`, `y ≈ 10`, `z ≈ 5`. Vì sao merge yêu cầu sketch có cùng width/depth? Vì sao đây là **tổng tần suất sự kiện**, không phải phép hợp cardinality giống HyperLogLog?

### Bài D — Ước lượng sai số theo tải dự kiến

Một website có 50 triệu lượt trang/ngày và muốn tìm các URL có trên 100.000 lượt. Nếu chọn `error=0,001`, ngưỡng sai số theo tổng lượt là:

```text
ε × T = 0,001 × 50.000.000 = 50.000 lượt
```

Hãy đánh giá: một URL thật có 60.000 lượt liệu có thể bị ước lượng thành trên 100.000 trong một trường hợp va chạm lớn không? Với yêu cầu cảnh báo/khóa tự động, tại sao phải kiểm chứng bằng số liệu exact? Thử một error nhỏ hơn và tính tác động dự kiến tới width/RAM.

### Bài E — Thiết kế dịch vụ Java có giới hạn TTL

Thiết kế hệ thống `GET /analytics/products/{sku}/frequency?day=...` và pipeline ghi lượt xem. Nêu:

- Key pattern phân tách tenant/ngày.
- Cách provisioning sketch, đặt TTL và xử lý sự kiện đến muộn.
- Cách chuẩn hóa SKU, chống batch retry đếm đôi.
- Chính sách error/probability dựa trên tổng lượt và ngưỡng cần phát hiện.
- Khả năng Redis Cluster và merge các ngày.
- Trường hợp nào cần giữ bộ đếm exact thay vì tin ngay `CMS.QUERY`.

### Câu hỏi tự kiểm tra

1. CMS khác `PFCOUNT` của HyperLogLog ở câu hỏi nghiệp vụ nào?
2. Vì sao `estimate(x)` sử dụng **giá trị nhỏ nhất** qua nhiều hàng?
3. Với cập nhật chỉ tăng, va chạm thường làm kết quả cao hơn hay thấp hơn số thật?
4. Trong `CMS.INITBYPROB`, `error` và `probability` đại diện cho điều gì?
5. Nếu tổng lượt tăng gấp 10 lần còn error giữ nguyên, sai số cộng thêm theo lý thuyết thay đổi ra sao?
6. `CMS.INFO count` có phải số item khác nhau không?
7. Một item chưa từng xuất hiện có thể nhận `CMS.QUERY > 0` không?
8. `CMS.INCRBY key x 10` trả increment hay estimate mới?
9. Vì sao `CMS.MERGE` cần width/depth giống nhau và đích được tạo trước?
10. CMS có thể liệt kê top 10 item mà không có nguồn danh sách ứng viên không?
11. Khi nào increment âm làm các bảo đảm lý thuyết phải được xem lại?
12. Vì sao TTL của một sketch không tương đương TTL cho từng item đã được đếm?
13. Redis Cluster có tự chia các ô đếm của một CMS key qua nhiều primary không?
14. Với quyết định hạn chế quyền truy cập hoặc xuất hóa đơn, vì sao không nên chỉ dùng CMS?

## 18. Ghi nhớ

**Count-Min Sketch ước lượng tần suất của một item đã biết**, sử dụng bảng đếm có nhiều hàng và lấy giá trị **min** để giảm tác động của va chạm. `width` liên quan mức sai số, `depth` liên quan xác suất vượt ngưỡng; sai số lý thuyết thường phụ thuộc **tổng số lượt cập nhật** chứ không phải chỉ tần suất riêng của item.

Trong Redis, cần **khởi tạo** bằng `CMS.INITBYDIM` hoặc `CMS.INITBYPROB`, **cập nhật** bằng `CMS.INCRBY`, **truy vấn** bằng `CMS.QUERY`, xem cấu hình qua `CMS.INFO` và **kết hợp** các sketch cùng kích thước bằng `CMS.MERGE`. CMS không hỗ trợ liệt kê item, không tự tìm top-K, không tự dedup sự kiện và không có TTL riêng cho từng item. Tích hợp Java cần kiểm tra khả năng CMS của server/client, kiểm soát retry, giới hạn RAM và đánh giá sai số bằng dữ liệu exact trước khi áp dụng cho quyết định quan trọng.

### Tài liệu tham khảo

- Redis Docs — [Count-min sketch](https://redis.io/docs/latest/develop/data-types/probabilistic/count-min-sketch/).
- Redis command reference — [CMS.INITBYDIM](https://redis.io/docs/latest/commands/cms.initbydim/), [CMS.INITBYPROB](https://redis.io/docs/latest/commands/cms.initbyprob/), [CMS.INCRBY](https://redis.io/docs/latest/commands/cms.incrby/), [CMS.QUERY](https://redis.io/docs/latest/commands/cms.query/), [CMS.MERGE](https://redis.io/docs/latest/commands/cms.merge/), [CMS.INFO](https://redis.io/docs/latest/commands/cms.info/).
- Redis Docs — [Java/Jedis probabilistic data types](https://redis.io/docs/latest/develop/clients/jedis/prob/) để đối chiếu phiên bản API và sự thay đổi về kích thước counter.
