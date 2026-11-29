# t-digest: ước lượng phân vị của luồng số liệu

## 1. Bài toán: p95 và p99 trong hệ thống có hàng triệu phép đo

Một ứng dụng Java thường phải theo dõi thời gian phản hồi của HTTP API, truy vấn database, tác vụ nền, kích thước payload hoặc thời gian xử lý sự kiện. Nếu một API có hàng triệu request mỗi ngày, lưu toàn bộ số đo rồi sắp xếp để tính percentile chính xác có thể tiêu tốn nhiều RAM, CPU, băng thông và dung lượng lưu trữ.

Giả sử ứng dụng thống kê các độ trễ:

~~~text
8, 9, 9, 10, 11, 11, 12, 15, 18, 120   (đơn vị: ms)
~~~

Giá trị trung bình là `22,3 ms`, trong khi 9/10 request hoàn tất trong nhiều nhất 18 ms. Chỉ nhìn trung bình có thể che khuất phần đuôi phân phối, nơi những request chậm nhất ảnh hưởng mạnh đến trải nghiệm người dùng.

Các câu hỏi vận hành quan trọng là:

- **p50**: mức độ trễ điển hình ở khoảng giữa phân phối là bao nhiêu?
- **p90**: khoảng 90% phép đo nằm phía dưới mức độ trễ nào?
- **p95** và **p99**: vùng đuôi chậm của hệ thống lớn đến đâu?
- Trong một giờ, khoảng bao nhiêu phần request có độ trễ dưới **200 ms**?
- Nếu có 20 instance Java, làm thế nào tổng hợp thống kê toàn cụm **mà không gửi mọi phép đo thô**?

**t-digest** giải quyết các câu hỏi đó bằng một **sketch thống kê xấp xỉ**. Nó tóm tắt phân phối các mẫu số dưới dạng cấu trúc gọn, có thể bổ sung mẫu mới và hợp nhất các sketch. Trong Redis, bộ lệnh `TDIGEST.*` cung cấp khả năng tạo, cập nhật, ước lượng phân vị, CDF và gộp dữ liệu theo cửa sổ. <https://redis.io/docs/latest/develop/data-types/probabilistic/t-digest/>

### Mục tiêu bài học

Sau bài này, người học có thể:

1. Giải thích percentile/quantile và vì sao p95 khác trung bình.
2. Dùng `TDIGEST.CREATE`, `TDIGEST.ADD`, `TDIGEST.QUANTILE` và `TDIGEST.CDF`.
3. Phân biệt quan sát gốc với thống kê **xấp xỉ**, hiểu `COMPRESSION` và giới hạn sai số.
4. Dùng `TDIGEST.INFO`, `TDIGEST.MIN`, `TDIGEST.MAX`, `TDIGEST.TRIMMED_MEAN`.
5. Dùng `TDIGEST.MERGE` đúng ngữ nghĩa `OVERRIDE` và tránh đếm lặp.
6. Thiết kế time bucket, retention, TTL, Redis Cluster và luồng cập nhật từ ứng dụng Java.
7. Xác định khi nào nên dùng t-digest và khi nào cần dữ liệu gốc hoặc histogram khác.

## 2. Phân vị là gì? Phân biệt p50, p95, p99 và trung bình

**Phân vị q (quantile)** là một giá trị liên quan vị trí `q` trong phân phối, với `q` là một tỷ lệ từ `0` đến `1`. **Percentile p** là cách diễn đạt tương ứng dưới dạng phần trăm: p95 tương ứng quantile `0.95`.

| Chỉ số | Tỷ lệ truy vấn | Cách đọc hữu ích |
|---|---:|---|
| p50 | `0.50` | Trung vị hay điểm giữa phân phối |
| p90 | `0.90` | Mức mà khoảng 90% giá trị nằm về phía dưới |
| p95 | `0.95` | Phân vị thứ 95, thường theo dõi tail latency |
| p99 | `0.99` | Phân vị thứ 99, nhạy với nhóm request chậm |
| p99.9 | `0.999` | Đuôi rất cao, cần nhiều mẫu và đánh giá độ tin cậy |

Để tính **chính xác** một percentile, ta thường sắp các mẫu và chọn hoặc nội suy theo một quy ước xác định. Các thư viện thống kê có nhiều cách chọn vị trí/nội suy; vì vậy hai hệ thống có thể báo p95 khác một chút trên tập mẫu nhỏ dù không có lỗi.

Ví dụ mẫu đã sắp xếp:

~~~text
[10, 11, 12, 13, 14, 15, 16, 17, 18, 100]
~~~

Với một quy tắc nearest-rank đơn giản, p50 gần `14`, p90 gần `18` và p95 có thể chạm `100`. Với quy tắc nội suy, giá trị có thể khác. **Không dùng ví dụ nhỏ để cam kết TDIGEST.QUANTILE luôn trả đúng kết quả của một quy tắc percentile chính xác cụ thể.**

### Vì sao không chỉ đo average?

~~~text
999 request: 10 ms
  1 request: 5000 ms
~~~

Trung bình chỉ khoảng 15 ms, nhưng request chậm nhất mất 5 giây. p50/p95 có thể vẫn rất thấp, còn p99.9 hoặc max giúp nhìn vùng đuôi xa hơn. Khi xây SLO, phải chọn percentile và cửa sổ quan sát theo trải nghiệm cần bảo vệ; không có một percentile đúng cho mọi nghiệp vụ.

### Tỷ lệ không phải số request

`p95 = 200 ms` không có nghĩa **95 request** hoặc **95 ms**. Nó mô tả vị trí trong một phân phối có đơn vị của phép đo, ở đây là mili giây. Việc nói “95% request nhanh hơn 200 ms” là cách diễn đạt gần đúng; đối với dữ liệu xấp xỉ, phần trăm thực tế có thể lệch và các quan sát bằng đúng ngưỡng cần được xử lý nhất quán.

## 3. Vì sao cần một sketch thay vì lưu toàn bộ các mẫu?

Muốn tính p99 chính xác từ `N` mẫu, hệ thống cần một cách lưu hoặc lập chỉ mục các giá trị đủ để xác định vị trí. Một cách trực tiếp là:

~~~text
receive sample -> append to array -> sort -> pick position
~~~

Với hàng triệu mẫu mỗi cửa sổ, việc chuyển tất cả sang Java để sort có thể gây:

- Sử dụng nhiều RAM/heap và hoạt động garbage collector.
- Tăng byte qua mạng và thời gian serialize/deserialize.
- Chi phí lưu trữ dữ liệu chi tiết không cần thiết cho dashboard.
- Phụ thuộc vào một máy tính thống kê toàn bộ dữ liệu.
- Khó gộp kết quả từ nhiều instance hoặc nhiều vùng triển khai.

t-digest lưu một mô hình tóm tắt bằng các **cụm quan sát** (thường được gọi là *centroid*), mỗi cụm đại diện cho vùng giá trị và trọng số của những mẫu mà nó tóm tắt. Tùy phân phối và thiết lập compression, các cụm có thể mịn hơn gần vùng đuôi, nơi percentile cao/thấp thường quan trọng.

~~~text
Các quan sát thô:
  10, 10, 11, 11, 12, 12, 13, 14, ... 850, 1200
           |
           v
        t-digest
  [những centroid và trọng số tóm tắt phân phối]
           |
           +--> ước lượng p50 / p95 / p99
           +--> ước lượng CDF tại một ngưỡng
           +--> merge với sketch khác
~~~

**Đánh đổi:** mô hình giữ thông tin tổng hợp thay vì tất cả sự kiện. Nó tiết kiệm hơn khi cần thống kê luồng lớn, nhưng **không thể khôi phục chính xác toàn bộ danh sách mẫu**, người tạo ra từng mẫu hay một event cụ thể từ t-digest.

## 4. Phân biệt t-digest với các kiểu dữ liệu Redis khác

| Cấu trúc | Câu hỏi tốt nhất | Có giữ từng giá trị gốc không? |
|---|---|---|
| Redis String counter | Tổng số event, tổng byte, số request | Không, chỉ counter đã tổng hợp |
| List/Stream | Xem lại từng event, theo thứ tự đến | Có thể, tùy retention |
| Sorted Set | Tập các member với score, truy vấn thứ tự/rank | Giữ từng member được ghi |
| HyperLogLog | Có khoảng bao nhiêu giá trị phân biệt? | Không; ước lượng distinct |
| Count-min sketch | Tần suất ước lượng của một item là bao nhiêu? | Không; ước lượng frequency |
| Top-K | Item nào xuất hiện thường xuyên nhất? | Chỉ thống kê top item gần đúng |
| **t-digest** | Giá trị p95/p99 hoặc phần mẫu dưới ngưỡng là bao nhiêu? | **Không; ước lượng phân phối số** |

Không dùng `PFCOUNT` của HyperLogLog để tính p95. Không dùng `TDIGEST.QUANTILE` để hỏi có bao nhiêu user ID duy nhất. Các cấu trúc xác suất giải quyết **những loại thống kê khác nhau**.

Đối với Redis chuyên biệt, t-digest thường phục vụ observability/analytics, trong khi Streams có thể cung cấp nguồn event để tạo digest và giữ sự kiện trong khoảng thời gian cần thiết.

## 5. Điều kiện tiên quyết: Redis hỗ trợ TDIGEST.*

Các lệnh t-digest thuộc nhóm dữ liệu xác suất của Redis; tài liệu Redis ghi nhận nhóm `TDIGEST.*` trong **RedisBloom từ phiên bản 2.4.0** và các sản phẩm Redis có cung cấp chức năng tương thích. Cách phân phối có thể khác giữa Redis Open Source, Redis Stack, Redis Software và Redis Cloud. <https://redis.io/docs/latest/commands/tdigest.create/>

Trên instance thử nghiệm được cấp quyền:

~~~redis
PING
COMMAND INFO TDIGEST.CREATE
COMMAND INFO TDIGEST.QUANTILE
~~~

Nếu `TDIGEST.CREATE` trả lỗi `unknown command`, server hoặc deployment hiện tại chưa có tính năng tương ứng. Trong bản Redis tích hợp nhiều tính năng, `MODULE LIST` không nhất thiết phản ánh đầy đủ mọi khả năng; kiểm tra lệnh được hỗ trợ trên server thật.

Không tự thay đổi Redis production để thử module. Các ví dụ trong bài dùng prefix `lab:td:` và giả định instance có lệnh t-digest, đủ bộ nhớ, được cấp quyền `@tdigest` phù hợp.

## 6. TDIGEST.CREATE: tạo sketch trước khi thêm mẫu

Cú pháp:

~~~text
TDIGEST.CREATE key [COMPRESSION compression]
~~~

Ví dụ:

~~~redis
TDIGEST.CREATE lab:td:api:latency COMPRESSION 100
# OK
~~~

Tạo một sketch rỗng cho độ trễ API. `COMPRESSION` là tham số số nguyên dương kiểm soát sự đánh đổi **độ chính xác và bộ nhớ**. Giá trị mặc định thường là `100`; giá trị lớn hơn như `1000` có thể cải thiện độ chính xác nhưng sử dụng nhiều RAM hơn.

### Vì sao phải CREATE?

Không giống một số cấu trúc Redis tự được tạo khi ghi phần tử đầu tiên, **`TDIGEST.ADD` không tự tạo sketch nếu key chưa tồn tại**. Vì vậy thứ tự đúng là:

~~~redis
TDIGEST.CREATE lab:td:new COMPRESSION 100
TDIGEST.ADD lab:td:new 10 20 30
~~~

Nếu gọi `TDIGEST.ADD lab:td:missing 10` trước khi tạo, lệnh sẽ báo lỗi thay vì âm thầm tạo sketch. Ứng dụng cần thiết kế quy trình khởi tạo một lần, xử lý trường hợp tạo trùng và quyền sở hữu key.

### CREATE không phải thao tác reset dữ liệu đang có

Nếu key đã tồn tại, không nên gọi `TDIGEST.CREATE` và giả định cấu trúc sẽ bị thay một cách an toàn. Để xóa toàn bộ quan sát trong một sketch đã tồn tại, có `TDIGEST.RESET`; còn nếu cần đổi compression/schema, hãy chọn một key mới và có kế hoạch chuyển luồng ghi. Không xóa dữ liệu nghiệp vụ bằng `DEL` chỉ để “chữa lỗi key exists”.

## 7. TDIGEST.ADD: đưa nhiều giá trị số vào cùng một sketch

Cú pháp:

~~~text
TDIGEST.ADD key value [value ...]
~~~

Ví dụ trên key đã tạo:

~~~redis
TDIGEST.ADD lab:td:api:latency 10 11 10 15 12 9 11 13 20 45
# OK

TDIGEST.ADD lab:td:api:latency 8.5 19.7 200.2
# OK
~~~

Mỗi đối số là **một quan sát số**. Nếu có hai request cùng mất 10 ms, hãy thêm giá trị `10` **hai lần**; t-digest không phải Set loại bỏ phần tử trùng.

### ADD không trả số lượng mẫu

`TDIGEST.ADD` trả phản hồi trạng thái như `OK` khi lệnh hợp lệ, không trả list mẫu hoặc percentile mới. Để xem thông tin cấu trúc, dùng `TDIGEST.INFO`; để ước lượng phân vị, dùng `TDIGEST.QUANTILE`.

### Chọn đúng đại lượng đo

~~~text
latency_ms:
  10, 20, 50, 200

payload_bytes:
  1024, 4096, 8192
~~~

**Không trộn số đo khác đơn vị vào cùng một digest.** Digest chứa `10` không biết đó là 10 ms, 10 byte hay 10 request; ý nghĩa phải được quy định bằng tên key, schema đo lường và code producer.

## 8. TDIGEST.QUANTILE: ước lượng p50, p95, p99

Cú pháp:

~~~text
TDIGEST.QUANTILE key quantile [quantile ...]
~~~

Các quantile là **tỷ lệ từ 0 đến 1**:

~~~redis
TDIGEST.QUANTILE lab:td:api:latency 0.50 0.90 0.95 0.99
~~~

Redis trả **một giá trị ước lượng cho mỗi tỷ lệ** theo đúng thứ tự tham số:

~~~text
Kết quả 1 -> giá trị gần p50
Kết quả 2 -> giá trị gần p90
Kết quả 3 -> giá trị gần p95
Kết quả 4 -> giá trị gần p99
~~~

Không hard-code giá trị cụ thể cho một tập mẫu nhỏ trong kiểm thử phân vị nếu không muốn ràng buộc vào thuật toán, nội suy và phiên bản t-digest.

### Lỗi phổ biến: truyền 95 thay vì 0.95

~~~redis
TDIGEST.QUANTILE lab:td:api:latency 95
~~~

Lệnh trên **không phải** cách hỏi p95; tham số phải là `0.95`. Khi giao diện người dùng gửi percentile từ `0` đến `100`, Java phải chuyển:

\[
q=\frac{p}{100}.
\]

Ví dụ `p = 99` thành `q = 0.99`. Xác thực input trước khi gửi lệnh, không âm thầm sửa các giá trị ngoài khoảng `[0,1]`.

### Ước lượng không phải một lời bảo đảm tuyệt đối

Một digest có thể trả p99 rất gần kết quả chính xác trong một phân phối, nhưng lệch hơn trong phân phối khác hoặc khi số mẫu ít. Tài liệu Redis mô tả t-digest là cấu trúc **ước lượng**; cần đo sai số bằng dữ liệu đại diện nếu dùng để đánh giá SLO quan trọng.

## 9. TDIGEST.CDF: hỏi một ngưỡng thuộc vùng nào của phân phối

`QUANTILE` nhận **tỷ lệ** rồi trả **giá trị**. `CDF` nhận **giá trị** rồi trả **tỷ lệ ước lượng**.

~~~text
TDIGEST.CDF key value [value ...]
~~~

Ví dụ:

~~~redis
TDIGEST.CDF lab:td:api:latency 50 100 200
~~~

Kết quả có ba số trong khoảng `0..1`:

~~~text
CDF tại 50 ms
CDF tại 100 ms
CDF tại 200 ms
~~~

Nếu CDF ước lượng tại `200` là `0.97`, có thể nói ngưỡng 200 ms nằm gần phân vị 97% theo quy tắc CDF của sketch. Cần hiểu **quy tắc xử lý các giá trị bằng ngưỡng**.

### CDF của Redis không đơn giản là đếm mọi giá trị <= X

Theo định nghĩa được Redis sử dụng, giá trị CDF tại ngưỡng `x` ước lượng:

\[
\operatorname{CDF}(x)
\approx
\frac{\#\{v<x\}+\frac{1}{2}\#\{v=x\}}{N}.
\]

Nghĩa là:

- Các quan sát **nhỏ hơn x** được tính toàn bộ.
- Các quan sát **bằng x** được tính **một nửa trọng số**.
- Tổng được chia cho số quan sát `N`.

Ví dụ dữ liệu có các giá trị trùng:

~~~text
10, 10, 10, 20
~~~

Theo công thức trên, CDF tại 10 ứng với `(0 + 0.5 × 3)/4 = 0.375` theo định nghĩa midpoint, không phải `3/4 = 0.75`. Tùy cách t-digest biểu diễn các cụm, phản hồi là **ước lượng** của quy tắc này, không phải một phép đếm thô từng event.

Vì vậy, nếu SLO được định nghĩa thật chặt là “số request với `latency <= 200ms` chia tổng số request”, một bộ đếm chính xác cho điều kiện đó có thể phù hợp hơn việc chỉ đọc CDF xấp xỉ ở ngưỡng có nhiều giá trị bằng nhau.

## 10. Đọc đúng chiều hỏi: QUANTILE và CDF

| Câu hỏi | Lệnh | Tham số đầu vào | Kết quả |
|---|---|---|---|
| p95 khoảng bao nhiêu ms? | `TDIGEST.QUANTILE` | `0.95` | Giá trị ước lượng, đơn vị ms |
| Khoảng bao nhiêu mẫu dưới ngưỡng 200ms? | `TDIGEST.CDF` | `200` | Tỷ lệ ước lượng 0..1 |
| Giá trị tối thiểu/tối đa đã ghi? | `TDIGEST.MIN` / `TDIGEST.MAX` | Không cần lượng tử | Min/max của quan sát |
| Giá trị ứng với thứ hạng k? | `TDIGEST.BYRANK` | Rank k | Giá trị ước lượng |
| Rank xấp xỉ của giá trị x? | `TDIGEST.RANK` | Giá trị x | Rank ước lượng |

**CDF và QUANTILE không phải hai hàm nghịch đảo hoàn hảo** trên mọi đầu vào do dữ liệu rời rạc, nhiều giá trị trùng, quy tắc half-tie và xấp xỉ của sketch. Không bắt buộc `CDF(QUANTILE(0.95)) == 0.95` chính xác đến chữ số cuối.

## 11. TDIGEST.RANK, REVRANK, BYRANK và BYREVRANK

Redis còn hỗ trợ truy vấn liên quan tới thứ hạng:

~~~text
TDIGEST.RANK key value [value ...]
TDIGEST.REVRANK key value [value ...]
TDIGEST.BYRANK key rank [rank ...]
TDIGEST.BYREVRANK key reverse_rank [reverse_rank ...]
~~~

Ví dụ:

~~~redis
TDIGEST.RANK lab:td:api:latency 10 50 200
TDIGEST.REVRANK lab:td:api:latency 10 50 200
TDIGEST.BYRANK lab:td:api:latency 0 1 2
TDIGEST.BYREVRANK lab:td:api:latency 0 1 2
~~~

### Rank khác percentile

- `TDIGEST.RANK` ước lượng vị trí của một **giá trị**, với các quan sát bằng giá trị đó được tính theo quy tắc half-tie.
- `TDIGEST.REVRANK` ước lượng vị trí theo thứ tự **từ lớn xuống nhỏ**.
- `TDIGEST.BYRANK` nhận vị trí rank rồi ước lượng **giá trị** ở đó.
- `TDIGEST.BYREVRANK` tương tự nhưng từ phía giá trị cao.

Rank thường bắt đầu từ `0`, nhưng cần xem cách lệnh xử lý rank vượt phạm vi và dữ liệu rỗng theo tài liệu server. Đừng biến thứ hạng xấp xỉ thành một mã định danh chính xác cho event hoặc user.

### Khi nào cần RANK thay vì CDF?

Một API trực quan hóa muốn biết “giá trị 150 ms đứng khoảng vị trí thứ mấy trong 10 triệu quan sát?” có thể dùng `RANK`. Nếu chỉ muốn “khoảng bao nhiêu phần trăm số đo nằm dưới 150 ms?”, dùng `CDF`.

Các phép đổi `rank / N` chỉ là diễn giải gần đúng, cần xem định nghĩa ties, rank và số quan sát của sketch.

## 12. TDIGEST.MIN và TDIGEST.MAX: hai chỉ số bổ sung quan trọng

Cú pháp:

~~~redis
TDIGEST.MIN lab:td:api:latency
TDIGEST.MAX lab:td:api:latency
~~~

Redis t-digest ghi nhận giá trị nhỏ nhất và lớn nhất **chính xác theo quan sát đã thêm**, khác với percentile cần ước lượng. Trên sketch rỗng, `MIN` và `MAX` có thể trả `nan`; cần xử lý ở client.

### Vì sao vẫn đo max khi đã có p99?

Trong một giây, 99% request có thể dưới 50 ms nhưng 1% request chậm nhiều giây. p99 và max trả lời **hai câu hỏi khác nhau**:

- p99: đuôi mà khoảng 99% phép đo nằm phía dưới.
- max: phép đo cao nhất đã ghi trong cửa sổ, có thể rất bất thường.

Max dễ bị chi phối bởi một outlier; p99 có thể ổn định hơn khi đủ mẫu. Tùy mục tiêu, dashboard nên có cả count, error rate, trung bình, percentile và max, không thay tất cả bằng một số duy nhất.

## 13. TDIGEST.TRIMMED_MEAN: trung bình sau khi loại đuôi

Giá trị trung bình thường nhạy với outlier. **Trung bình cắt ngọn** (*trimmed mean*) chỉ dùng phần trung tâm của phân phối, loại khoảng tỷ lệ thấp/cao ở hai đuôi:

~~~text
TDIGEST.TRIMMED_MEAN key low_quantile high_quantile
~~~

Ví dụ:

~~~redis
TDIGEST.TRIMMED_MEAN lab:td:api:latency 0.10 0.90
~~~

Đây là **ước lượng trung bình của vùng giữa p10 và p90** của phân phối, không phải p50 và cũng không phải trung bình chính xác của tất cả quan sát. Với dữ liệu latency nhiều outlier, trimmed mean có thể bổ sung góc nhìn ổn định hơn.

Điều kiện đầu vào: hai tỷ lệ thuộc miền hợp lệ và `low < high`. Không dùng `10 90` thay `0.10 0.90`. Redis t-digest không thay thế việc giữ số liệu thô nếu báo cáo tài chính/kiểm toán cần tính toán chính xác đến từng mẫu.

## 14. TDIGEST.INFO: đọc trạng thái của sketch

~~~redis
TDIGEST.INFO lab:td:api:latency
~~~

Lệnh trả thông tin triển khai và thống kê như:

- **Compression**: tham số compression đang sử dụng.
- **Capacity** và các thông tin liên quan centroid/buffer.
- **Merged/Unmerged nodes**: trạng thái những nhóm centroid đã/đang hợp nhất.
- **Merged/Unmerged weight**: trọng số các quan sát đang được giữ.
- **Observations**: tổng số quan sát đã thêm theo thống kê của cấu trúc.
- **Total compressions**: số lần nén/hợp nhất nội bộ.
- **Memory usage**: ước tính dung lượng của sketch.

Tên field cụ thể và cách hiển thị có thể khác theo phiên bản Redis/Bloom. Không nên parse `TDIGEST.INFO` bằng “dòng thứ 5 luôn là observations”; hãy sử dụng tên trường và parser có kiểm thử.

### Kiểm tra số mẫu và độ tin cậy

Một p99 được tính trên 12 quan sát **không có ý nghĩa thống kê giống** p99 trên 12 triệu quan sát. Trước khi báo số p99, hệ thống cần biết:

- Đã có bao nhiêu quan sát trong cửa sổ?
- Bao nhiêu phần tử bị mất do log/stream drop hoặc lỗi cập nhật?
- Các mẫu có cùng đơn vị, định nghĩa đo và điều kiện lọc không?
- Phân phối có nhiều giá trị lặp hoặc một nhóm outlier rất xa không?
- Digest đang dùng compression bao nhiêu?

Thêm biến đếm riêng hoặc dùng thông tin observations nếu cần điều kiện **minimum sample count** trước khi tin vào p99 của một cửa sổ ngắn.

## 15. COMPRESSION: đánh đổi RAM, CPU và độ chính xác

`COMPRESSION` không phải tỷ lệ nén byte như gzip và cũng không phải phần trăm sai số. Đây là **tham số điều khiển cấu trúc của t-digest**, thường ảnh hưởng số lượng/độ mịn các centroid.

Ví dụ:

~~~redis
TDIGEST.CREATE lab:td:low-compression COMPRESSION 50
TDIGEST.CREATE lab:td:normal COMPRESSION 100
TDIGEST.CREATE lab:td:high-compression COMPRESSION 1000
~~~

Với cùng một bộ mẫu lớn và cùng thứ tự cập nhật, hãy so sánh:

~~~redis
TDIGEST.QUANTILE lab:td:low-compression 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:normal 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:high-compression 0.5 0.95 0.99
TDIGEST.INFO lab:td:normal
~~~

Không chạy các truy vấn trên nếu ba sketch chưa được nạp cùng dữ liệu; đây là khung thí nghiệm.

### Chọn compression thế nào?

| Mục tiêu | Hướng lựa chọn |
|---|---|
| Theo dõi dashboard tổng quát, nhiều key/cửa sổ | Bắt đầu với giá trị mặc định và đo sai số |
| Theo dõi p99 trong phân phối nhiều outlier | Thử compression cao hơn và kiểm tra trên dữ liệu thật |
| Hàng nghìn tenant × nhiều cửa sổ | Tính tổng RAM, không tăng compression đồng loạt |
| Cần percentile đúng đến từng mẫu | Xem xét thống kê chính xác hoặc giữ dữ liệu gốc |
| Dữ liệu rất ít trong cửa sổ | Tăng compression không giải quyết vấn đề thiếu mẫu |

Không có quy tắc “compression 1000 đảm bảo p99 sai dưới 1%” cho mọi phân phối. Muốn phát biểu về sai số, phải benchmark bằng **độ lệch theo giá trị**, **độ lệch theo rank**, hoặc độ lệch phù hợp SLO trên dữ liệu đại diện.

## 16. Sai số của percentile: rank error khác value error

Giả sử percentile chính xác p99 có giá trị 200 ms, còn sketch báo 205 ms:

\[
\operatorname{valueError}=205-200=5\text{ ms}.
\]

Nhưng trong một phân phối rất dốc gần p99, sai số rank rất nhỏ có thể biến thành sai số thời gian lớn:

~~~text
99.0% các request: <= 200 ms
 0.9% các request: 200..300 ms
 0.1% các request: 10,000 ms
~~~

Một sai lệch nhỏ của vị trí phân vị ở gần ranh giới đuôi có thể khiến ước lượng nhảy mạnh về giá trị. Vì vậy, dashboard nên hiển thị thêm **sample count**, window và cảnh báo khi tập mẫu quá ít.

### Đo chất lượng trên dữ liệu thực

Một thí nghiệm kiểm tra:

1. Thu một tập mẫu đại diện trong lab.
2. Tính percentile chính xác bằng phép sort theo một quy ước đã chọn.
3. Nạp cùng các mẫu vào t-digest với vài mức compression.
4. So p50, p90, p95, p99, p99.9 theo value và rank.
5. Lặp cho phân phối đều, skewed, heavy-tail, nhiều giá trị trùng và nhiều outlier.
6. Đo RAM/CPU/cập nhật/merge và độ trễ truy vấn.

Đây là một bài **đánh giá độ chính xác**, khác với bước readback kỹ thuật của STEP 4; không khẳng định bài đã chạy benchmark chỉ vì có nội dung hướng dẫn.

## 17. TDIGEST.MERGE: tổng hợp phân phối từ nhiều sketch

Khi có nhiều instance, thường mỗi instance/cửa sổ tự cập nhật một digest rồi tổng hợp:

~~~text
api-instance-1 -- t-digest A --\
api-instance-2 -- t-digest B ----+--> merged t-digest -> p50/p95/p99
api-instance-3 -- t-digest C --/
~~~

Cú pháp:

~~~text
TDIGEST.MERGE destination-key numkeys source-key [source-key ...]
              [COMPRESSION compression] [OVERRIDE]
~~~

Ví dụ đầy đủ:

~~~redis
TDIGEST.CREATE lab:td:node-a COMPRESSION 100
TDIGEST.CREATE lab:td:node-b COMPRESSION 100
TDIGEST.ADD lab:td:node-a 10 20 30 40 50
TDIGEST.ADD lab:td:node-b 15 25 35 45 55

TDIGEST.MERGE lab:td:combined 2 lab:td:node-a lab:td:node-b
# OK

TDIGEST.QUANTILE lab:td:combined 0.5 0.9 0.99
~~~

Sketch kết quả đại diện cho **phân phối kết hợp các quan sát**, không phải trung bình của hai percentile đầu vào.

### Không lấy trung bình hai p95!

Giả sử:

~~~text
Nhóm A: 1.000 request, tất cả 10 ms
Nhóm B:   100 request, tất cả 1.000 ms
~~~

Giá trị trung bình của p95 hai nhóm là:

\[
(10+1000)/2=505\text{ ms}.
\]

Nhưng phân phối gộp có 1.100 request, trong đó **100/1.100 ≈ 9,1%** nằm ở 1.000 ms. Do đó p95 của phân phối gộp nằm ở vùng khoảng **1.000 ms** theo định nghĩa vị trí thông thường, không phải 505 ms.

**Muốn lấy p95 toàn cụm, phải merge phân phối/sketch (hoặc dữ liệu thô), không lấy trung bình p95.** Việc lấy trung bình có trọng số p95 theo request count cũng không nói chung cho kết quả đúng.

## 18. MERGE vào destination đã tồn tại: không có OVERRIDE là cộng thêm

Ngữ nghĩa rất dễ gây nhầm:

- Nếu `destination-key` **chưa tồn tại**, `TDIGEST.MERGE` tạo một sketch mới từ các source.
- Nếu destination **đã tồn tại**, `TDIGEST.MERGE` mặc định **gộp thêm** các source vào dữ liệu hiện có của destination.
- Nếu muốn **thay thế** toàn bộ nội dung destination bằng kết quả merge mới, dùng `OVERRIDE`.

Ví dụ:

~~~redis
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b OVERRIDE
# OK
~~~

Nếu job chạy định kỳ mà gọi lặp:

~~~redis
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b
~~~

lần thứ hai có thể **đếm lại** các quan sát từ source đã gộp lần đầu. Đây là lỗi tính thống kê nghiêm trọng, dù lệnh đều trả `OK`.

### Quy tắc chọn cách merge

| Tình huống | Phương án |
|---|---|
| Tạo kết quả mới ở key chưa tồn tại | `TDIGEST.MERGE dest 2 sourceA sourceB` |
| Tính lại dashboard từ cùng các bucket tại mỗi lần refresh | `TDIGEST.MERGE dest 2 sourceA sourceB OVERRIDE` |
| Chủ ý cộng thêm một nhóm mẫu **chưa bao giờ gộp** | Có thể merge vào destination hiện có, nhưng phải theo dõi idempotency |
| Gộp từ nhiều source theo event replay | Tránh gộp trùng; có metadata/version hoặc xây lại bằng OVERRIDE |

### COMPRESSION khi merge

Nếu không chỉ định `COMPRESSION`:

- Destination **không tồn tại** hoặc có `OVERRIDE`: compression được chọn theo mức **lớn nhất của các source**.
- Destination **đang tồn tại** và **không** có `OVERRIDE`: compression hiện có của destination không tự thay đổi.

Có thể chỉ định tường minh:

~~~redis
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b COMPRESSION 200 OVERRIDE
~~~

Lựa chọn compression cho kết quả nên dựa trên mục tiêu độ chính xác và ngân sách RAM, không chỉ dựa vào những nguồn đang tồn tại.

## 19. Merge và Redis Cluster: các key cần cùng hash slot

`TDIGEST.MERGE` là lệnh **đa khóa**. Trong Redis Cluster, phải tuân thủ ràng buộc key cùng hash slot khi thao tác nhiều khóa; nếu không có thể nhận lỗi `CROSSSLOT`. Các lệnh chỉ thao tác **một digest key** như `TDIGEST.ADD` hay `TDIGEST.QUANTILE` định tuyến theo slot của key đó.

Ví dụ key tương thích với merge trong cluster:

~~~text
metrics:{api-latency:2026-11-29T10}:node-a
metrics:{api-latency:2026-11-29T10}:node-b
metrics:{api-latency:2026-11-29T10}:combined
~~~

Ba key có hash tag giống nhau:

~~~redis
TDIGEST.MERGE metrics:{api-latency:2026-11-29T10}:combined 2 metrics:{api-latency:2026-11-29T10}:node-a metrics:{api-latency:2026-11-29T10}:node-b OVERRIDE
~~~

**Đánh đổi:** cùng hash tag giúp merge nhưng dồn dữ liệu của nhóm đó vào **cùng một shard**. Nếu tất cả tenant cùng dùng một tag, dễ tạo hot shard. Với môi trường phân tán, cân nhắc merge ở tầng Java/collector, dùng một shard aggregator được thiết kế riêng, hoặc cấu trúc telemetry ngoài Redis phù hợp. Không giả định một lệnh Redis có thể merge tùy ý giữa hai hash slot.

## 20. Không có lệnh xóa chính xác một quan sát khỏi t-digest

Một t-digest được thiết kế để **thêm** quan sát và **ước lượng phân phối**, không phải bảng có thể định vị từng hàng.

Nếu đã thêm:

~~~redis
TDIGEST.ADD lab:td:api:latency 100
~~~

không có lệnh tương ứng kiểu:

~~~text
TDIGEST.REMOVE key 100   (không phải API t-digest Redis chuẩn)
~~~

để xóa **chính xác một** mẫu 100 ms đã thêm. Nếu cần sửa/xóa sample vì dữ liệu sai, phải:

- Xây lại digest từ nguồn sự kiện còn được giữ.
- Dùng kiến trúc bucket để bỏ nguyên cửa sổ và merge các bucket còn hiệu lực.
- Lưu một cấu trúc dữ liệu có thể chỉnh sửa từng event nếu yêu cầu nghiệp vụ đòi hỏi.

Việc “thêm một mẫu âm để bù một mẫu dương” **không trừ trọng số**, mà chỉ thêm thêm một giá trị âm vào phân phối, làm thống kê sai.

## 21. TDIGEST.RESET và DEL: khác nhau ở vòng đời key

Nếu muốn xóa toàn bộ quan sát trong một sketch **đang tồn tại**:

~~~redis
TDIGEST.RESET lab:td:api:latency
# OK
~~~

`TDIGEST.RESET` làm rỗng và khởi tạo lại sketch. Không dùng nó nếu còn cần thống kê cũ để tính p95 theo cửa sổ.

Nếu muốn loại bỏ toàn bộ khóa Redis:

~~~redis
DEL lab:td:api:latency
~~~

`DEL` xóa key t-digest hoàn toàn; thao tác có thể ảnh hưởng retention và khả năng tính lại. Sau khi bị xóa, nếu muốn thêm mẫu vào cùng tên key phải `TDIGEST.CREATE` mới, vì `TDIGEST.ADD` không tự tạo key.

Trong ứng dụng thực, **không** gọi RESET hoặc DEL chỉ để “thử lại” sau lỗi tạm thời. Khi cần làm sạch một khoảng thời gian, hãy đặt tên key theo bucket/time window và có chính sách xóa có chủ đích.

## 22. Thiết kế cửa sổ thời gian: t-digest không tự biết “5 phút gần nhất”

t-digest không lưu mốc thời gian riêng của mỗi quan sát cho thao tác truy vấn window. Nếu ứng dụng nạp tất cả latency của nhiều tháng vào một digest:

~~~text
metrics:latency:all-time
~~~

`TDIGEST.QUANTILE key 0.95` ước lượng p95 của **toàn bộ quan sát đã đưa vào**, không phải “p95 5 phút gần nhất” chỉ vì câu hỏi của dashboard nói vậy.

### Bucket theo phút

Thiết kế:

~~~text
metrics:latency:2026-11-29T10:00
metrics:latency:2026-11-29T10:01
metrics:latency:2026-11-29T10:02
...
~~~

Mỗi bucket nhận các phép đo trong một phút tương ứng. Muốn có p95 trong 5 phút vừa qua, merge **năm bucket** tương ứng vào một digest kết quả:

~~~text
T0   T1   T2   T3   T4
 |    |    |    |    |
 +----+----+----+----+--> TDIGEST.MERGE rolling
                                |
                                +--> TDIGEST.QUANTILE rolling 0.95
~~~

### Vì sao bucket hữu ích?

- Có thể **loại bỏ cả bucket cũ** khỏi cửa sổ bằng cách không đưa nó vào lần merge kế tiếp.
- Không cần “remove” từng sample khỏi t-digest.
- Giữ được thống kê cho nhiều mức thời gian (5 phút/1 giờ/1 ngày) nếu metadata đủ.
- Dễ áp TTL hoặc dọn key cũ theo retention.

**Không dùng kết quả merge lần trước rồi tiếp tục cộng các bucket đã có mặt** nếu muốn chính xác window trượt; dùng `OVERRIDE` hoặc destination mới cho mỗi lần làm mới, tránh đếm lặp.

## 23. Cửa sổ trượt và độ chính xác của ranh giới thời gian

Với bucket một phút, một truy vấn “5 phút gần nhất tính đến giây hiện tại” thường chỉ có **độ phân giải theo phút**, không chính xác tuyệt đối từng giây. Nếu muốn cửa sổ từ 10:03:42 đến 10:08:42, merge năm hoặc sáu bucket một phút sẽ chứa/thiếu phần quan sát ở rìa.

Các lựa chọn:

| Yêu cầu | Hướng thiết kế |
|---|---|
| Dashboard mỗi phút, chấp nhận sai lệch ranh giới ~1 phút | Bucket 1 phút |
| SLO theo cửa sổ 5 phút có độ chính xác thời gian cao | Bucket nhỏ hơn, ví dụ 10 giây; xét thêm chi phí |
| Báo cáo cuối ngày | Bucket theo giờ/ngày hoặc merge các bucket đã đóng |
| Phân vị đúng theo bất kỳ khoảng tùy ý | Lưu dữ liệu gốc ở hệ thống time-series/analytics phù hợp |

Bucket quá nhỏ tạo **nhiều key** và nhiều lần merge; bucket quá lớn làm việc loại cửa sổ cũ kém chính xác. Cần chọn dựa trên lưu lượng, số series (route × method × tenant × status) và ngân sách RAM.

### Late-arriving events

Nếu một phép đo tạo lúc 10:01 nhưng tới collector lúc 10:04, có thể:

- Ghi vào bucket theo **event time** 10:01 (nếu bucket còn tồn tại).
- Ghi vào bucket theo **ingest time** 10:04 và chấp nhận định nghĩa khác.

Hai cách cho kết quả window khác nhau. Phải thống nhất với dashboard và chính sách lateness. Nếu bucket 10:01 đã hết TTL, cần đường backfill hoặc chính sách bỏ event muộn được ghi rõ.

## 24. TTL, eviction và persistence của sketch

TTL áp dụng cho **key t-digest**, không cho từng quan sát:

~~~redis
TDIGEST.CREATE lab:td:minute:demo COMPRESSION 100
EXPIRE lab:td:minute:demo 86400
~~~

Khi key hết hạn, **toàn bộ sketch** biến mất. Redis không tự giảm số quan sát theo thời gian trong một digest còn sống. Nếu một key được khởi tạo lại sau hết hạn, phải `TDIGEST.CREATE` mới trước khi `TDIGEST.ADD`.

### Tạo và đặt TTL là hai thao tác

~~~redis
TDIGEST.CREATE lab:td:minute:demo2 COMPRESSION 100
EXPIRE lab:td:minute:demo2 3600
~~~

Nếu client crash giữa hai lệnh, key có thể tồn tại mà không có TTL. Nếu yêu cầu tất cả bucket tự hết hạn, cần cơ chế khởi tạo atomically ở Redis (transaction/script phù hợp và xử lý lỗi), hoặc job kiểm tra/đối soát những key thiếu TTL.

### Redis có mất dữ liệu đã ADD không?

Một lệnh `TDIGEST.ADD` trả `OK` xác nhận server đã thực hiện lệnh, **không** có nghĩa AOF đã fsync, replica đã nhận thay đổi hoặc backup đã có bản mới. Khi failover, một số mẫu gần thời điểm sự cố có thể bị thiếu tùy chính sách persistence/replication. Với thống kê quan trọng, cân nhắc giữ event trong Streams/database có retention thích hợp để có thể tái dựng digest.

Eviction cũng có thể làm key biến mất trước TTL nếu deployment cấu hình chính sách loại bỏ key dưới áp lực bộ nhớ. Với hệ thống metrics, cần phát hiện mất bucket thay vì mặc định rằng “không có digest” nghĩa là không có request.

## 25. Java client: ví dụ với Jedis có API t-digest

Redis có tài liệu ví dụ **Jedis** hỗ trợ những lệnh t-digest qua các phương thức như `tdigestCreate`, `tdigestAdd`, `tdigestQuantile` và `tdigestMerge`. Ví dụ dưới đây dùng cú pháp client Java phổ biến trong các phiên bản hỗ trợ Probabilistic Data Types:

~~~java
import redis.clients.jedis.Jedis;
import java.util.List;

public class RedisTDigestLatencyDemo {
    public static void main(String[] args) {
        String a = "lab:td:java:instance-a";
        String b = "lab:td:java:instance-b";
        String combined = "lab:td:java:combined";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // Chỉ dành cho lab: tạo các key mới hoặc làm sạch
            // các key do chính bài tập sở hữu trước khi chạy.
            jedis.del(a, b, combined);

            jedis.tdigestCreate(a);
            jedis.tdigestCreate(b);

            jedis.tdigestAdd(a, 11.0, 12.0, 13.0, 35.0, 120.0);
            jedis.tdigestAdd(b, 10.0, 15.0, 18.0, 20.0, 90.0);

            List<Double> p = jedis.tdigestQuantile(a, 0.50, 0.95, 0.99);
            System.out.println("Instance A p50/p95/p99 ~= " + p);

            jedis.tdigestMerge(combined, a, b);
            System.out.println("Combined p95 ~= " +
                jedis.tdigestQuantile(combined, 0.95));

            // Không lặp tDigestMerge(combined, a, b) nếu
            // không chủ đích cộng lại toàn bộ nguồn!
        }
    }
}
~~~

**Điều kiện chạy:** Redis có hỗ trợ `TDIGEST.*`, dependency Jedis có phương thức t-digest tương ứng, network/ACL cho phép thao tác. Nếu API client có thay đổi giữa các phiên bản, đối chiếu tài liệu/Javadoc dependency đang được dùng. Không thêm username/password cố định trong source production; dùng cấu hình kết nối, ACL/TLS và secret management.

Ví dụ sử dụng `Jedis` để tránh phải tự triển khai binary protocol cho từng lệnh. Ứng dụng đang dùng Lettuce có thể sử dụng một extension hỗ trợ t-digest hoặc cơ chế **custom command dispatch**; không trộn hai client trong production nếu kiến trúc chỉ cần một.

### Về phép merge lặp

Trong ví dụ, `combined` mới được tạo ở lần merge đầu. Nếu chạy cùng lệnh merge lần thứ hai trên **destination tồn tại** mà không `OVERRIDE`, các quan sát ở `a` và `b` có thể bị cộng thêm lần nữa. Với job refresh dashboard, dùng Redis command `TDIGEST.MERGE ... OVERRIDE` từ client hỗ trợ tùy chọn hoặc xây kết quả vào key mới, rồi thay thế/đổi tên theo quy trình có kiểm soát.

## 26. Java: tổ chức bộ đo latency có rào chắn

Không lấy trực tiếp một số bất kỳ từ request làm latency mà không kiểm tra. Dưới đây là pseudocode thể hiện luồng xử lý của collector:

~~~java
void recordLatency(String route, long durationNanos, Instant eventTime) {
    // route phải nằm trong allowlist/template định tuyến ổn định,
    // không phải path gốc chứa ID user/order sinh key vô hạn.
    String routeKey = normalizeRouteTemplate(route);
    double millis = durationNanos / 1_000_000.0;

    if (!Double.isFinite(millis) || millis < 0 || millis > 300_000) {
        recordInvalidSample();
        return;
    }

    String bucket = eventTime.truncatedTo(ChronoUnit.MINUTES).toString();
    String key = "metrics:latency:" + routeKey + ":" + bucket;

    ensureDigestInitializedWithTtl(key); // xử lý đồng thời, ACL, lỗi, TTL
    tdigestAdd(key, millis);              // TDIGEST.ADD
}
~~~

Đây là **pseudocode**: các hàm `normalizeRouteTemplate`, `ensureDigestInitializedWithTtl` và `tdigestAdd` là logic ứng dụng cần triển khai, không phải hàm có sẵn của Jedis/Lettuce.

### Tránh cardinality explosion

Không đặt key theo URL raw:

~~~text
metrics:latency:/orders/1001
metrics:latency:/orders/1002
metrics:latency:/orders/1003
~~~

Thay bằng **route template**:

~~~text
metrics:latency:/orders/{id}
~~~

Khi kết hợp route, tenant, status code, HTTP method, data center và thời gian, số key tăng theo **tích số lượng chiều phân loại**. Vì mỗi digest có chi phí bộ nhớ và metadata riêng, đây có thể là rủi ro vận hành lớn hơn số mẫu trên một key.

## 27. Khởi tạo sketch đồng thời: hai worker CREATE cùng một key

Trong hệ thống nhiều instance Java, hai worker có thể cùng nhận mẫu đầu tiên của một bucket:

~~~text
Worker A: kiểm tra EXISTS bucket = 0
Worker B: kiểm tra EXISTS bucket = 0
Worker A: TDIGEST.CREATE bucket
Worker B: TDIGEST.CREATE bucket -> key đã tồn tại
~~~

Việc `EXISTS` rồi `CREATE` bằng hai lệnh riêng không phải một thao tác nguyên tử. Không nên coi lỗi “key already exists” từ worker B là lý do xóa key A đã tạo.

Các hướng thiết kế:

1. Một **collector duy nhất** sở hữu việc tạo bucket cho một nhóm series.
2. Dùng cơ chế khởi tạo điều kiện/transaction/script phù hợp, có kiểm tra kiểu và xử lý tranh chấp.
3. Cho phép lỗi **already exists** có chủ đích rồi thử `ADD` nếu xác minh đúng kiểu t-digest và đúng schema bucket.
4. Tạo bucket trước theo lịch, bảo đảm TTL và quyền sở hữu rồi mới nhận mẫu.

Không dùng `DEL bucket` để “thử lại CREATE” trong trường hợp tranh chấp: có thể xóa quan sát mà worker khác vừa ghi.

## 28. Kết nối t-digest với Redis Streams và xử lý sự kiện

Ứng dụng Java có thể ghi latency event vào Stream, sau đó một collector đọc và cập nhật digest:

~~~text
Java service
    |
    | XADD metrics:latency:events * route ... durationMs ...
    v
Redis Stream (retention có kiểm soát)
    |
    | XREADGROUP / consumer group
    v
Metrics collector
    |
    | TDIGEST.ADD bucket <durationMs>
    v
t-digest bucket -> TDIGEST.MERGE -> p95/p99 dashboard
~~~

Mô hình này có lợi khi muốn **rebuild** sketch hoặc tách tải thu thập metrics khỏi request xử lý chính. Nhưng có một vấn đề quan trọng:

~~~text
collector: TDIGEST.ADD thành công
collector: crash trước XACK
consumer group: giao lại event
collector mới: TDIGEST.ADD cùng sample lần nữa
~~~

Tất cả lệnh đều có thể hợp lệ, nhưng digest đã **đếm trùng** một quan sát. `TDIGEST.ADD` không có dedup theo event ID. Vì vậy cần đánh giá:

- Một consumer duy nhất cho mỗi shard/partition thời gian.
- Idempotency/dedup với ID event và retention được kiểm soát.
- Gộp thay đổi digest và trạng thái ack theo một cơ chế nhất quán **nếu nằm trên cùng Redis node/slot và được thiết kế tương thích**.
- Xây lại sketch từ nguồn sự kiện khi có sai lệch.
- Chấp nhận thống kê best-effort khi chi phí exactly-once quá cao cho mục tiêu telemetry.

Không tuyên bố có **exactly-once** chỉ vì `XREADGROUP` và `TDIGEST.ADD` đều là lệnh Redis. Chúng giải quyết hai bước nghiệp vụ khác nhau.

## 29. Bộ đếm chính xác và t-digest nên bổ sung nhau

Một bộ metrics sản xuất có thể duy trì song song:

~~~text
requests_total                    -> Counter chính xác theo quy ước ghi
requests_errors_total             -> Counter lỗi
latency_sum_ms                    -> Tổng độ trễ
latency_tdigest                   -> Phân phối ước lượng
latency_max_ms                    -> Giá trị tối đa
~~~

Với dữ liệu đầy đủ, có thể tính average từ `sum/count` và percentile từ digest. Tuy nhiên, nếu các đường cập nhật nằm trong **những lệnh khác nhau**, counters và digest có thể không hoàn toàn đồng nhất sau lỗi hoặc failover. Cần cùng một hợp đồng retry/idempotency và chấp nhận mức sai số của hệ metrics.

### SLO với ngưỡng cố định

Giả sử SLO là “99% request dưới 200 ms”. Ngoài p99 ước lượng, có thể duy trì hai counter:

~~~text
requests_total
requests_at_or_below_200ms
~~~

Tỷ lệ `good / total` được đếm theo ngưỡng rõ ràng, tránh sự khác biệt half-tie của `TDIGEST.CDF` ở ngưỡng. Đây có thể là chỉ số phù hợp hơn để đánh giá SLO cố định, còn t-digest giúp phân tích toàn bộ hình dạng phân phối và những percentile chưa định nghĩa trước.

## 30. Độ phức tạp, bộ nhớ và tác động trên Redis server

t-digest tiết kiệm hơn lưu hàng triệu quan sát thô khi chỉ cần thống kê phân phối, nhưng **không miễn phí**:

| Thao tác | Tài nguyên cần lưu ý |
|---|---|
| `TDIGEST.CREATE` | Cấp phát cấu trúc ban đầu, phụ thuộc compression |
| `TDIGEST.ADD` | Xử lý các mẫu mới và cập nhật/ghép nhóm centroid |
| `TDIGEST.QUANTILE` | Đọc dữ liệu tóm tắt để ước lượng nhiều phân vị |
| `TDIGEST.CDF` | Tính tỷ lệ ước lượng từ tóm tắt |
| `TDIGEST.MERGE` | Đọc và hợp nhất nhiều sketch, có thể tốn CPU/bộ nhớ |
| `TDIGEST.INFO` | Trả metadata về compression, samples và memory |
| `TDIGEST.RESET` | Làm rỗng toàn bộ thống kê của key |

Theo tài liệu Redis, `TDIGEST.ADD` có chi phí theo **số mẫu đưa vào trong lệnh**, còn `MERGE` phụ thuộc số centroid và số source. Đừng suy “gửi một triệu giá trị vào một lệnh ADD = O(1)” hoặc “merge hàng nghìn key hoàn toàn miễn phí”.

### Theo dõi trong production

~~~redis
TDIGEST.INFO metrics:latency:some-bucket
MEMORY USAGE metrics:latency:some-bucket
INFO memory
INFO stats
SLOWLOG GET 10
~~~

Lưu ý `MEMORY USAGE` phản ánh mức sử dụng bộ nhớ của **key** theo cách Redis đo, còn `TDIGEST.INFO` cho thông tin nội bộ sketch. `SLOWLOG` chỉ ghi nhận thời gian server xử lý lệnh theo điều kiện cấu hình, không gồm toàn bộ network/Java-side latency.

Không chạy `KEYS metrics:*` trên instance có nhiều key để chẩn đoán thường xuyên. Nếu cần khám phá key, dùng `SCAN` theo đợt và hiểu rằng SCAN không tạo snapshot nhất quán khi keyspace thay đổi.

## 31. Dữ liệu đầu vào: sai đơn vị, NaN và outlier

Một phép đo sai có thể ảnh hưởng sketch trong cả cửa sổ. Các lỗi thường gặp:

| Lỗi | Ví dụ | Hậu quả |
|---|---|---|
| Nhầm đơn vị | Gửi `5_000_000` nanosecond như 5.000.000 ms | Đuôi phân phối vọt lên sai |
| Số âm không hợp lệ | HTTP latency = `-3` | Dữ liệu không hợp nghĩa nghiệp vụ |
| NaN/Infinity | Kết quả tính toán lỗi | Redis có thể từ chối hoặc tạo vấn đề khi parse |
| Giá trị bằng nhau rất nhiều | Độ trễ làm tròn về `100` ms | CDF tại 100ms bị ảnh hưởng bởi half-tie |
| Clock/time mismatch | Sự kiện cũ đi vào bucket mới | Percentile window sai |
| Duplicate event | Retry `TDIGEST.ADD` cùng mẫu | Trọng số của mẫu bị đếm nhiều lần |
| Missing samples | Collector mất mạng không backfill | Phân phối bị thiên lệch |

Với latency thường yêu cầu `duration >= 0`, đúng đơn vị và có bound hợp lý. Nhưng **không tùy tiện cắt bỏ mọi outlier lớn** chỉ vì chúng làm p99 xấu: những request 30 giây có thể chính là sự cố cần phát hiện. Nếu phải clamp dữ liệu, đặt quy tắc rõ ràng, theo dõi số mẫu bị clamp và giữ nguồn điều tra.

### Phân chia theo trạng thái

Nếu API trả 500 sau 10 ms, còn request thành công mất 100 ms, phải quyết định liệu p95 latency bao gồm **tất cả request** hay chỉ request thành công. Hai dashboard có thể đều đúng theo định nghĩa nhưng không so sánh trực tiếp được. Tên series, labels và tài liệu SLO phải nói rõ phạm vi.

## 32. Một digest toàn hệ thống có thể che giấu vấn đề từng tenant

Giả sử:

~~~text
tenant A: 1.000.000 request, p95 ~ 20 ms
tenant B:     1.000 request, p95 ~ 900 ms
~~~

P95 toàn cụm có thể gần nhóm A do số mẫu của A áp đảo, dù tenant B đang trải nghiệm rất tệ. Nếu vấn đề yêu cầu cô lập tenant, nên duy trì digest **theo nhóm có ý nghĩa** hoặc chỉ số bổ sung.

Không phân tách vô hạn theo từng user/session: số lượng sketch tăng theo số label combination và có thể làm Redis tràn RAM. Cần:

- Chọn các nhãn có cardinality thấp/được giới hạn.
- Có quota số time bucket và series.
- Giữ các tenant quan trọng hoặc các cohort được quản lý.
- Cân nhắc telemetry system chuyên dụng khi số chiều và số kỳ lớn.

### Privacy và dữ liệu cá nhân

t-digest không lưu từng event nguyên vẹn, nhưng các sketch của một nhóm có **rất ít mẫu** vẫn có thể tiết lộ giá trị xấp xỉ của một cá nhân hoặc request. Không coi sketch là kỹ thuật ẩn danh được chứng minh; áp ACL, retention, aggregation threshold và phân quyền dashboard tương ứng với độ nhạy của dữ liệu.

## 33. Khi nào không nên dùng t-digest?

Không phù hợp nếu yêu cầu là:

1. **Exact percentile** với sai số bằng 0, phục vụ quyết toán/kiểm toán hoặc quyết định cần xác minh từng mẫu.
2. **Xóa/sửa từng quan sát** sau khi đã ingest.
3. **Truy xuất event gốc** và các field liên quan đến từng giá trị.
4. **Phân vị của một cửa sổ tùy ý chính xác tới mili giây** mà không có dữ liệu gốc/bucket đủ mịn.
5. **Thống kê tập cực nhỏ**, nơi có thể lưu và tính chính xác đơn giản hơn.
6. **Đếm distinct ID**, ước lượng thành viên tồn tại, hay xếp hạng các item phổ biến.
7. **Ràng buộc exactly-once** mà kiến trúc ingest không xử lý duplicate/retry.

Trong những trường hợp đó, có thể dùng Sorted Set cho tập kích thước vừa phải cần rank chính xác, lưu event trong Streams/database/time-series, histogram có bucket cố định hoặc một nền tảng analytics chuyên dụng.

## 34. Case study: p95/p99 của API theo 5 phút gần nhất

Yêu cầu:

~~~text
Service: checkout-api
Endpoint: POST /checkout
Units: milliseconds
Window: 5 minutes
Metrics: p50, p95, p99, sample count
Update frequency: every minute
Retention buckets: 2 hours
~~~

### Thiết kế đề xuất

1. Mọi instance Java đo latency bằng monotonic clock (`System.nanoTime()`) rồi đổi sang ms.
2. Route được chuẩn hóa thành template `POST:/checkout`, tránh key theo order ID.
3. Collector xác định bucket phút theo event timestamp đã được quy định.
4. Mỗi bucket sở hữu một digest tạo với compression đo kiểm được, ví dụ `100`.
5. `TDIGEST.ADD` các giá trị hợp lệ vào bucket.
6. Mỗi phút, dashboard merge năm bucket cần thiết bằng `OVERRIDE` vào destination riêng cho window đó.
7. Truy vấn `TDIGEST.QUANTILE dest 0.5 0.95 0.99` và `TDIGEST.INFO dest`.
8. Kết quả hiển thị kèm sample count, mốc cửa sổ, nguồn dữ liệu và thời gian tính gần nhất.
9. Bucket hết hạn sau retention phù hợp; kết quả merge có TTL ngắn hơn bucket.

### Sơ đồ

~~~mermaid
flowchart LR
    A["Java API instance 1"] --> C["Collector / event stream"]
    B["Java API instance 2"] --> C
    C --> D["Digest bucket phút T-4"]
    C --> E["Digest bucket phút T-3"]
    C --> F["Digest bucket phút T-2"]
    C --> G["Digest bucket phút T-1"]
    C --> H["Digest bucket phút T"]
    D --> I["TDIGEST.MERGE OVERRIDE"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["TDIGEST.QUANTILE 0.5 0.95 0.99"]
    J --> K["Dashboard + count + timestamp"]
~~~

### Rủi ro và cách phòng tránh

| Rủi ro | Kiểm soát |
|---|---|
| Một bucket chưa được tạo | Khởi tạo an toàn; phân biệt key thiếu với không có sample |
| Job merge chạy lại | Sử dụng `OVERRIDE` để không đếm lặp |
| Một bucket hết TTL quá sớm | Retention lớn hơn độ trễ dữ liệu tối đa dự kiến |
| Một instance dùng đơn vị microseconds | Validate units và schema khi ingest |
| Có quá ít mẫu để xem p99 | Kèm sample count và cảnh báo low-sample |
| Cluster khác slot | Quy hoạch hash tag hoặc tổng hợp ở tầng collector |
| Reader replay trùng event | Idempotency/dedup hoặc tái dựng từ event source |
| Mất Redis primary/replica | Backup/persistence phù hợp, có đường phục hồi |

## 35. Thực hành A — Tạo sketch và nạp mẫu

Trên Redis lab có t-digest:

~~~redis
TDIGEST.CREATE lab:td:exercise:a COMPRESSION 100
TDIGEST.ADD lab:td:exercise:a 10 20 30 40 50 60 70 80 90 100
TDIGEST.INFO lab:td:exercise:a
~~~

**Câu hỏi:** số quan sát là bao nhiêu? **Kỳ vọng:** 10 mẫu được nạp. Không tự suy “10 mẫu nên dùng 10 byte”; bộ nhớ còn phụ thuộc cấu trúc và compression.

**Thử sai có kiểm soát:** `TDIGEST.ADD lab:td:exercise:missing 42` trước CREATE. Quan sát thông báo lỗi; giải thích vì sao pipeline phải quản lý khởi tạo sketch.

## 36. Thực hành B — QUANTILE và cách nhập phần trăm

Giữ sketch bài A:

~~~redis
TDIGEST.QUANTILE lab:td:exercise:a 0.5 0.9 0.95 0.99
~~~

**Câu hỏi:** có bao nhiêu phản hồi? Tại sao không nhập `50 90 95 99`?

**Kỳ vọng:** bốn giá trị ước lượng, mỗi giá trị tương ứng một phân vị. Redis mong tỷ lệ trong miền 0..1. Không yêu cầu mọi giá trị phải trùng tuyệt đối một thuật toán nearest-rank trên 10 mẫu.

## 37. Thực hành C — CDF và giá trị trùng

~~~redis
TDIGEST.CREATE lab:td:exercise:c
TDIGEST.ADD lab:td:exercise:c 10 10 10 20
TDIGEST.CDF lab:td:exercise:c 10 15 20
~~~

**Câu hỏi:** vì sao CDF tại 10 không được diễn giải đơn giản là “3/4 số mẫu <= 10”?

**Đáp án:** Redis dùng quy tắc kết hợp số mẫu nhỏ hơn ngưỡng và **một nửa** số mẫu bằng ngưỡng trong định nghĩa CDF. Giá trị thực nhận vẫn là ước lượng từ sketch; cần phân biệt với phép đếm chính xác theo điều kiện `<=`.

## 38. Thực hành D — MIN, MAX và trimmed mean

~~~redis
TDIGEST.CREATE lab:td:exercise:d
TDIGEST.ADD lab:td:exercise:d 10 11 12 13 14 1000
TDIGEST.MIN lab:td:exercise:d
TDIGEST.MAX lab:td:exercise:d
TDIGEST.TRIMMED_MEAN lab:td:exercise:d 0.1 0.9
~~~

**Kỳ vọng:** MIN là 10, MAX là 1000, còn trimmed mean ước lượng dựa trên vùng giữa p10/p90. Thảo luận vì sao không coi trimmed mean là average của toàn bộ 6 mẫu.

## 39. Thực hành E — Merge và nguy cơ đếm hai lần

~~~redis
TDIGEST.CREATE lab:td:exercise:e:a
TDIGEST.CREATE lab:td:exercise:e:b
TDIGEST.ADD lab:td:exercise:e:a 1 2 3 4 5
TDIGEST.ADD lab:td:exercise:e:b 6 7 8 9 10

TDIGEST.MERGE lab:td:exercise:e:merged 2 lab:td:exercise:e:a lab:td:exercise:e:b
TDIGEST.INFO lab:td:exercise:e:merged

TDIGEST.MERGE lab:td:exercise:e:merged 2 lab:td:exercise:e:a lab:td:exercise:e:b OVERRIDE
TDIGEST.INFO lab:td:exercise:e:merged
~~~

**Kỳ vọng:** cả lần đầu lẫn lần dùng `OVERRIDE` đều đại diện cho tổng 10 quan sát. Nếu chạy merge **không OVERRIDE** lần nữa, số quan sát của destination có thể tăng thêm vì source được cộng lại.

**Giải thích:** muốn refresh một materialized digest từ cùng source, `OVERRIDE` có ý nghĩa “tính lại và thay” thay vì “cộng thêm”.

## 40. Thực hành F — So sánh compression

Hãy tạo ba sketch:

~~~redis
TDIGEST.CREATE lab:td:exercise:f:50 COMPRESSION 50
TDIGEST.CREATE lab:td:exercise:f:100 COMPRESSION 100
TDIGEST.CREATE lab:td:exercise:f:500 COMPRESSION 500
~~~

Nạp **cùng một tập mẫu** đủ lớn (ví dụ xuất từ một bài benchmark do người học tự tạo) vào cả ba, sau đó:

~~~redis
TDIGEST.QUANTILE lab:td:exercise:f:50 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:exercise:f:100 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:exercise:f:500 0.5 0.95 0.99
TDIGEST.INFO lab:td:exercise:f:50
TDIGEST.INFO lab:td:exercise:f:500
~~~

**Nhiệm vụ:** so sánh giá trị ước lượng, memory và chi phí cập nhật. Không kết luận cao hơn chắc chắn tốt hơn trong mọi điều kiện; chọn theo sai số chấp nhận được và ngân sách.

## 41. Thực hành G — Thiết kế window với bucket

Cho ba bucket phút:

~~~text
10:00 -> latency 10 10 20
10:01 -> latency 20 30 40
10:02 -> latency 50 60 70
~~~

Viết chuỗi lệnh:

1. Tạo một digest cho mỗi phút.
2. Thêm mẫu đúng bucket.
3. Merge cả ba vào `lab:td:window:3min`.
4. Truy vấn p50/p95 của window.
5. Khi chuyển sang cửa sổ 10:01..10:03, làm sao loại bucket 10:00 mà không có `TDIGEST.REMOVE`?

**Đáp án ý tưởng:** tạo thêm bucket 10:03 rồi `TDIGEST.MERGE` lại từ ba bucket 10:01, 10:02 và 10:03 vào destination có `OVERRIDE`. Không cộng trực tiếp thêm vào digest của cửa sổ cũ, vì các mẫu 10:00 vẫn còn và có thể bị đếm lặp.

## 42. Thực hành H — SLO và đếm đúng

Một dịch vụ có 1.000 request, trong đó 980 request có latency `<= 200 ms`, còn 20 request chậm hơn.

**Câu hỏi:**

1. Tỷ lệ đạt SLO theo phép đếm chính xác là bao nhiêu?
2. Có nên dùng duy nhất `TDIGEST.CDF key 200` để báo cáo đúng tuyệt đối số request `<= 200` không?
3. Nếu tất cả 980 request bằng chính xác 200 ms thì việc xử lý giá trị bằng ngưỡng ảnh hưởng thế nào?

**Đáp án:** tỷ lệ chính xác là `980/1000 = 98%`. CDF là ước lượng và sử dụng quy tắc half-tie cho giá trị bằng ngưỡng; một counter riêng cho request đạt threshold có thể phù hợp hơn khi SLO cần phân loại exact.

## 43. Thực hành I — Đọc p95 của hai nhóm không được lấy trung bình

~~~text
Nhóm A: 1.000 request ở 10 ms
Nhóm B: 100 request ở 1.000 ms
~~~

**Câu hỏi:** có thể lấy `(p95_A + p95_B) / 2` không? Nếu cân theo số request thì có đảm bảo đúng không?

**Đáp án:** không; percentile **không có tính tuyến tính** như tổng/average. Cần merge hai phân phối/sketch hoặc tính trên các mẫu gốc. Mẫu có 100 request chậm chiếm khoảng 9,1% toàn bộ, nên p95 của tổng nằm ở nhóm chậm, khác xa 505 ms.

## 44. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “TDIGEST.QUANTILE nhận 95 để tính p95.” | Truyền `0.95`, vì percentile được biểu diễn dưới dạng tỷ lệ 0..1. |
| “TDIGEST.ADD tự tạo key khi chưa tồn tại.” | Phải `TDIGEST.CREATE` trước khi ADD. |
| “TDIGEST.ADD loại giá trị trùng như Set.” | Mỗi giá trị thêm là một quan sát, kể cả các giá trị bằng nhau. |
| “p99 chính là average của 1% request chậm nhất.” | p99 là **phân vị**, không phải trung bình của một nhóm. |
| “p95 sketch luôn chính xác tuyệt đối.” | t-digest cho **ước lượng**, độ chính xác phụ thuộc dữ liệu và cấu hình. |
| “CDF(x) đếm chính xác số mẫu <= x.” | CDF ước lượng tỷ lệ với quy tắc **nửa trọng số** cho mẫu bằng x. |
| “CDF và QUANTILE là nghịch đảo hoàn hảo.” | Có sai số, ties và quy ước phân vị. |
| “Compression 100 đảm bảo sai số dưới 1%.” | Compression không trực tiếp là phần trăm sai số; phải đo thực nghiệm. |
| “Compression càng lớn thì miễn phí.” | Có thể tăng RAM và chi phí tính toán. |
| “Merge p95 bằng trung bình p95 của các máy.” | Phải merge **các sketch/phân phối**, không trung bình percentile. |
| “MERGE vào destination cũ sẽ tự thay dữ liệu.” | Mặc định gộp thêm; dùng `OVERRIDE` nếu cần tính lại. |
| “MERGE lại cùng source là idempotent.” | Không OVERRIDE có thể đếm trùng quan sát. |
| “t-digest tự xóa mẫu khi qua 5 phút.” | Không có expiry theo từng sample; cần bucket/window/retention. |
| “RESET xóa một mẫu sai.” | RESET xóa **toàn bộ quan sát** trong sketch. |
| “Sketch chứa đủ event để tìm request cụ thể.” | Không thể tái tạo danh sách sự kiện gốc từ tóm tắt. |
| “Một digest trong Cluster tự trải trên mọi shard.” | Một key thuộc một slot/node; merge đa khóa bị ràng buộc slot. |
| “XREADGROUP + ADD tự đảm bảo exactly-once.” | Retry có thể ADD trùng nếu thiếu idempotency/coordination. |
| “Số mẫu quá ít vẫn cho p99 đáng tin.” | Phải xét sample count và độ không chắc chắn của percentile. |
| “TDIGEST.MIN/MAX đều chỉ là ước lượng giống p99.” | Redis lưu **min/max chính xác** của mẫu trong sketch. |
| “Redis trả OK là dữ liệu durable ở mọi replica.” | Thành công lệnh khác bảo đảm fsync/replication/failover. |

## 45. Checklist triển khai t-digest an toàn

- [ ] Đã xác nhận Redis hỗ trợ `TDIGEST.*` trên môi trường triển khai?
- [ ] Mỗi digest đo **một đại lượng và một đơn vị** nhất quán?
- [ ] Phân vị cần báo là p50/p95/p99 hay một ngưỡng SLO cố định?
- [ ] Đã dùng quantile dạng `0.95` thay vì `95`?
- [ ] Đã hiểu CDF có quy tắc half-tie cho giá trị bằng ngưỡng?
- [ ] Có validate NaN/Infinity, số âm, giá trị bất thường và đơn vị đầu vào?
- [ ] Có bộ đếm sample count và cảnh báo cửa sổ có quá ít mẫu?
- [ ] Compression được benchmark về sai số, memory và latency?
- [ ] Tên key có giới hạn cardinality theo route/tenant/status/time?
- [ ] Key được tạo đúng trước ADD, không dùng DELETE để giải quyết tranh chấp CREATE?
- [ ] Có chính sách TTL cho từng bucket và xử lý sketch bị hết hạn/eviction?
- [ ] Cửa sổ thời gian có định nghĩa event time/ingest time, độ phân giải và late events?
- [ ] MERGE có `OVERRIDE` khi refresh từ cùng các source?
- [ ] Có phân biệt total quantile với average của percentile theo từng máy?
- [ ] Redis Cluster có kế hoạch hash slot hoặc aggregator riêng cho multi-key MERGE?
- [ ] Với event replay, có xử lý duplicate, checkpoint và idempotency?
- [ ] Có đường backfill từ dữ liệu gốc khi cần sửa/rebuild digest?
- [ ] Persistence/replication/backup đáp ứng mục tiêu thống kê quan trọng?
- [ ] Dashboard hiển thị window, số mẫu, thời gian tính và mức độ xấp xỉ?
- [ ] Có kiểm soát ACL/TLS và nguy cơ tiết lộ dữ liệu ở cohort quá nhỏ?
- [ ] Đã so sánh t-digest với histogram, Sorted Set, raw events và telemetry backend phù hợp?

## 46. Tổng kết

**t-digest** là cấu trúc dữ liệu chuyên biệt trong Redis cho phép **ước lượng phân vị của một luồng giá trị số** mà không cần giữ và sắp xếp toàn bộ quan sát. `TDIGEST.CREATE` khởi tạo sketch, `TDIGEST.ADD` nạp từng mẫu, `TDIGEST.QUANTILE` ước lượng p50/p95/p99, còn `TDIGEST.CDF` ước lượng tỷ lệ quan sát ở một ngưỡng với quy tắc xử lý **một nửa trọng số của giá trị bằng ngưỡng**. `TDIGEST.INFO`, `MIN`, `MAX` và `TRIMMED_MEAN` giúp quan sát thêm đặc điểm phân phối.

Đối với hệ thống Java nhiều instance, `TDIGEST.MERGE` giúp tạo thống kê toàn cụm từ các sketch phân tán. Phải nhớ rằng **merge vào destination đã tồn tại mặc định cộng thêm**, nên job làm mới từ cùng nguồn cần `OVERRIDE` hoặc một đích mới để tránh đếm lặp. t-digest không xóa riêng từng mẫu và không tự thực hiện rolling window; muốn p95 của 5 phút gần nhất, hãy dùng **time bucket có retention**, merge các bucket đúng kỳ và quản lý TTL.

t-digest đặc biệt hữu ích cho observability, phân tích latency và những thống kê ước lượng trên luồng dữ liệu lớn. Để triển khai an toàn, kết hợp **kiểm tra đơn vị, giới hạn cardinality, đếm số mẫu, đo sai số, xử lý retry/idempotency, Redis Cluster, replication/persistence và khả năng tái tạo từ nguồn sự kiện**. Khi cần phân vị chính xác tuyệt đối hoặc truy vết từng mẫu, chọn một mô hình dữ liệu có thể giữ và xử lý dữ liệu gốc thay vì kỳ vọng sketch thay thế toàn bộ lịch sử.

## Tài liệu tham khảo

- [Redis — t-digest overview](https://redis.io/docs/latest/develop/data-types/probabilistic/t-digest/) — đặc điểm cấu trúc, quantile, CDF, rank và merge.
- [Redis — TDIGEST.CREATE](https://redis.io/docs/latest/commands/tdigest.create/) — khởi tạo, tham số compression và yêu cầu bộ nhớ.
- [Redis — TDIGEST.ADD](https://redis.io/docs/latest/commands/tdigest.add/) — nạp quan sát số vào sketch đã tạo.
- [Redis — TDIGEST.QUANTILE](https://redis.io/docs/latest/commands/tdigest.quantile/) — ước lượng giá trị theo phân vị.
- [Redis — TDIGEST.CDF](https://redis.io/docs/latest/commands/tdigest.cdf/) — ước lượng cumulative fraction tại một ngưỡng.
- [Redis — TDIGEST.MERGE](https://redis.io/docs/latest/commands/tdigest.merge/) — gộp sketch và ngữ nghĩa OVERRIDE.
- [Redis — TDIGEST.INFO](https://redis.io/docs/latest/commands/tdigest.info/) — compression, quan sát và bộ nhớ.
- [Redis — Probabilistic data types with Jedis](https://redis.io/docs/latest/develop/clients/jedis/prob/) — cách dùng t-digest với Java client.
