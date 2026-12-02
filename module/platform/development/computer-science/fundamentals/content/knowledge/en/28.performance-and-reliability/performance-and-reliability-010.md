# Quan sát bằng log, metric, trace và lựa chọn bằng chứng phù hợp

Khi một ứng dụng chậm, trả lỗi hoặc hoạt động không ổn định, câu hỏi quan trọng không chỉ là **“hệ thống có vấn đề không?”** mà còn là **“bằng chứng nào giúp xác định vấn đề xảy ra ở đâu, khi nào, với ai và vì sao?”**.

Giả sử người dùng báo thao tác đặt hàng đôi khi mất hơn hai giây. Máy chủ vẫn chạy, CPU trung bình chỉ 25%, và kiểm thử đơn vị đều đạt. Có thể chương trình đang chờ kết nối cơ sở dữ liệu, nghẽn mạng, tranh chấp khóa, gọi dịch vụ bên ngoài chậm, hoặc chỉ một số yêu cầu gặp đường xử lý bất thường. Một con số CPU riêng lẻ không đủ trả lời.

Ba loại tín hiệu quan sát phổ biến giúp ghép bức tranh đó:

- **Log (nhật ký sự kiện):** ghi nhận điều gì đã xảy ra tại một thời điểm, kèm ngữ cảnh.
- **Metric (chỉ số):** biểu diễn đại lượng có thể tổng hợp và theo dõi theo thời gian, ví dụ tỉ lệ lỗi, độ trễ và mức sử dụng tài nguyên.
- **Trace (dấu vết thực thi phân tán):** nối các bước xử lý có quan hệ nhân quả của một yêu cầu hoặc luồng công việc để thấy đường đi và thời gian ở từng giai đoạn.

Mỗi loại bằng chứng có thế mạnh và giới hạn. Kỹ năng cốt lõi là **bắt đầu từ triệu chứng cần giải thích**, chọn loại tín hiệu có khả năng kiểm chứng giả thuyết, sau đó đối chiếu các bằng chứng để đi từ quan sát đến nguyên nhân có thể xác nhận.

Bài học thuộc nền tảng khoa học máy tính vì nó kết nối cách chương trình thực thi với **đồng hồ và thời gian**, **lập lịch hệ điều hành**, **mạng**, **cơ sở dữ liệu**, **cấu trúc dữ liệu**, **thuật toán tổng hợp thống kê** và **độ tin cậy của dịch vụ**.

## 1. Quan sát hệ thống là gì?

Trong một chương trình nhỏ, lập trình viên có thể đặt breakpoint, xem biến và đọc kết quả. Nhưng trong hệ thống đang phục vụ nhiều người dùng, các vấn đề khó hơn:

- Yêu cầu được xử lý qua nhiều luồng, tiến trình hoặc máy.
- Lỗi xảy ra không thường xuyên và khó tái hiện trên máy phát triển.
- Hệ thống có nhiều hàng đợi, bộ nhớ đệm, cơ sở dữ liệu và dịch vụ ngoài.
- Việc gắn debugger hay bật log quá chi tiết có thể làm thay đổi hiệu năng.
- Đôi khi triệu chứng xuất hiện trước khi chúng ta biết câu hỏi cần điều tra.

**Observability (khả năng quan sát)** là khả năng suy luận về trạng thái và hành vi bên trong dựa trên tín hiệu có thể thu thập từ bên ngoài. Log, metric và trace là những nguồn dữ liệu quan trọng, nhưng khả năng quan sát còn phụ thuộc việc định nghĩa hành vi cần đo, giữ ngữ cảnh, tổ chức dữ liệu, truy vấn và đặt câu hỏi đúng.

**Monitoring (giám sát)** là hoạt động theo dõi những tín hiệu đã lựa chọn, phát hiện điều kiện bất thường và cảnh báo khi cần phản ứng. Observability giúp điều tra cả những câu hỏi chưa biết trước; monitoring thường tập trung vào các điều kiện và mục tiêu đã định nghĩa.

Chúng bổ sung cho nhau: giám sát phát hiện dấu hiệu suy giảm; dữ liệu quan sát giúp giải thích suy giảm và đánh giá biện pháp khắc phục.

### 1.1. Câu hỏi trước, công cụ sau

| Câu hỏi điều tra | Bằng chứng thường hữu ích |
| --- | --- |
| Tỉ lệ yêu cầu lỗi có tăng không? | Metric đếm yêu cầu và lỗi |
| Một yêu cầu cụ thể lỗi gì? | Log có ID tương quan, trace |
| Yêu cầu chậm ở bước nào? | Trace và span duration |
| Có bao nhiêu kết nối DB đang được dùng? | Gauge và metric của pool |
| Lỗi xuất hiện sau bản phát hành nào? | Metric chia theo phiên bản, log deployment |
| Vì sao một giao dịch bị từ chối? | Log sự kiện nghiệp vụ theo hợp đồng |
| Tiến trình tiêu tốn CPU ở hàm nào? | CPU profiler, kết hợp metric và trace |
| Người dùng có đạt mục tiêu độ trễ? | Metric latency và định nghĩa SLI/SLO |

Không nên kỳ vọng một loại dữ liệu trả lời tất cả câu hỏi.

## 2. Log: bằng chứng về các sự kiện cụ thể

**Log** là bản ghi của một sự kiện, thường có thời gian, mức độ, tên sự kiện và các thuộc tính mô tả bối cảnh.

Ví dụ log có cấu trúc:

```json
{
  "timestamp": "2026-11-29T08:10:15.230Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "production",
  "event": "db_connection_acquire_failed",
  "trace_id": "c43d92477ac04ec6afaa3a17f46bbfc9",
  "span_id": "c1a13d6bde4982af",
  "route": "/orders",
  "db_pool": "primary",
  "wait_ms": 1000,
  "error_type": "PoolTimeoutError"
}
```

Đây là **dữ liệu minh họa**, không phải bản ghi thực tế. Các trường trả lời được: lỗi gì, dịch vụ nào, ở môi trường nào, lúc nào, liên quan yêu cầu nào và đã chờ bao lâu.

### 2.1. Log dạng văn bản và log có cấu trúc

Log tự do:

```text
Order failed at 08:10, database connection problem
```

Log có cấu trúc sử dụng các trường ổn định giúp tìm kiếm, nhóm và liên kết:

- `service`, `environment`, `version`: phân biệt thành phần và bản phát hành.
- `event`: tên loại sự kiện có ý nghĩa, ví dụ `order_created`.
- `trace_id`, `span_id` hoặc `request_id`: liên kết hoạt động giữa các bước.
- `duration_ms`, `status_code`, `error_type`: dữ kiện phục vụ chẩn đoán.
- `timestamp`: mốc thời gian có múi giờ rõ ràng, thường chuẩn UTC.

Thông điệp cho con người vẫn hữu ích, nhưng tên trường có cấu trúc giúp máy truy vấn đáng tin hơn việc phân tích câu chữ tự do.

### 2.2. Chọn mức độ log

| Mức thông dụng | Dùng khi | Ví dụ |
| --- | --- | --- |
| DEBUG | Cần diễn giải chi tiết khi điều tra | Đã chọn nhánh thuật toán nào |
| INFO | Sự kiện vận hành bình thường nhưng có giá trị | Bắt đầu hoặc hoàn tất một tác vụ |
| WARN | Tình trạng bất thường vẫn có thể phục hồi | Hàng đợi vượt ngưỡng cảnh báo |
| ERROR | Một thao tác thất bại hoặc không đáp ứng hợp đồng | Ghi DB thất bại |
| FATAL/CRITICAL | Tiến trình không còn đáp ứng điều kiện hoạt động | Không nạp được cấu hình bắt buộc |

Tên và cách ánh xạ mức độ có thể khác theo thư viện. Không nên coi mọi phản hồi 4xx là lỗi hệ thống nghiêm trọng: ví dụ người dùng nhập dữ liệu không hợp lệ có thể là hành vi dự kiến.

### 2.3. Điểm mạnh và giới hạn của log

**Log mạnh khi cần biết sự kiện chi tiết** như loại ngoại lệ, trạng thái của một tác vụ hoặc nguyên nhân một nhánh xử lý bị từ chối. Tuy nhiên:

- Log chỉ tồn tại nếu mã hoặc hạ tầng đã ghi nhận sự kiện.
- Một số log có thể bị mất do tiến trình chết, đệm ghi hoặc giới hạn thu thập.
- Lượng log lớn gây chi phí lưu trữ và truy vấn.
- Timestamp của các máy khác nhau có thể lệch; chỉ sắp xếp theo giờ chưa chắc xác định được quan hệ nhân quả.
- Log có thể chứa thông tin nhạy cảm nếu thu thập không cẩn thận.
- Đếm số dòng log lỗi không phải lúc nào cũng bằng số yêu cầu lỗi: một yêu cầu có thể ghi nhiều dòng, hoặc không ghi dòng nào.

Để đếm tỉ lệ lỗi đáng tin, thường cần **metric theo yêu cầu** thay vì suy từ số dòng log.

## 3. Metric: quan sát xu hướng và mức độ ảnh hưởng

**Metric** là đại lượng số được đo lặp lại, đi kèm thời gian và một số thuộc tính (label/dimension). Metric hữu ích để trả lời các câu hỏi như: hệ thống có đang chậm hơn bình thường, bao nhiêu yêu cầu bị lỗi, tài nguyên có đang cạn và xu hướng thay đổi thế nào?

Ví dụ:

```text
http_requests_total{service="order-api",route="/orders",status_class="2xx"} 120034
http_requests_total{service="order-api",route="/orders",status_class="5xx"} 324
db_pool_connections_in_use{service="order-api",pool="primary"} 32
worker_queue_depth{service="order-api",queue="orders"} 117
```

Tên và giá trị chỉ nhằm minh họa. Cách đặt metric và label phải thống nhất với hệ thống thu thập thực tế.

### 3.1. Counter, gauge và histogram

| Loại | Ý nghĩa | Ví dụ | Cách đọc đúng |
| --- | --- | --- | --- |
| **Counter** | Số sự kiện tích lũy, thông thường chỉ tăng giữa các lần reset | Tổng yêu cầu HTTP, tổng lỗi | Xem mức tăng hoặc tốc độ tăng theo thời gian |
| **Gauge** | Giá trị có thể tăng hoặc giảm | Số kết nối đang sử dụng, độ dài hàng đợi | Xem giá trị hiện tại và diễn biến |
| **Histogram** | Phân phối các giá trị quan sát | Thời gian đáp ứng, kích thước payload | Xem bucket, tổng, số mẫu và phân vị ước lượng |
| **Summary** | Thống kê tập quan sát, có thể gồm quantile ở phía ứng dụng | Thời gian một thao tác | Chú ý phạm vi và khả năng gộp thống kê |

Một **counter** có thể về 0 khi tiến trình khởi động lại; không được hiểu rằng số yêu cầu thực đã giảm. Hệ thống truy vấn thường dùng tốc độ thay đổi và xử lý reset theo quy tắc riêng.

Một **gauge** là ảnh chụp của một đại lượng theo thời gian; nếu chỉ lấy mẫu mỗi phút, có thể bỏ sót một đỉnh tăng trong vài giây.

Một **histogram** thường gom quan sát vào các bucket. Với Prometheus classic histogram, các chuỗi `_bucket` là các bộ đếm **tích lũy theo ngưỡng** `le`; không nên cộng trực tiếp các bucket tích lũy như thể chúng là các nhóm rời nhau.

### 3.2. Tỉ lệ lỗi thay vì một con số lỗi

Giả sử trong 5 phút:

- Dịch vụ A xử lý 10.000 yêu cầu và có 50 lỗi.
- Dịch vụ B xử lý 100 yêu cầu và có 20 lỗi.

Tỉ lệ lỗi:

\[
\mathrm{ErrorRate}_A = \frac{50}{10\,000}=0{,}5\%
\]

\[
\mathrm{ErrorRate}_B = \frac{20}{100}=20\%.
\]

B có ít lỗi tuyệt đối hơn nhưng **tỉ lệ ảnh hưởng lớn hơn nhiều**. Khi theo dõi độ tin cậy, cần đặt số lỗi trong bối cảnh tổng số yêu cầu và loại yêu cầu.

Nếu có rất ít yêu cầu, tỉ lệ phần trăm có thể biến động mạnh. Báo cáo nên xem cả **mẫu số**, khoảng quan sát và sự khác biệt giữa lỗi người dùng (ví dụ 4xx do nhập sai) và lỗi hệ thống (thường 5xx, timeout hoặc kết quả nghiệp vụ sai).

### 3.3. Độ trễ trung bình chưa đủ

Giả sử 99 yêu cầu mất 50 ms, một yêu cầu mất 5.000 ms. Độ trễ trung bình là:

\[
\frac{99\times50+5\,000}{100}=99{,}5\ \mathrm{ms}.
\]

Trung bình gần 100 ms có thể che giấu một yêu cầu chậm đến 5 giây. Do đó, nên quan sát **phân phối độ trễ** và các phân vị phù hợp:

- `p50`: khoảng một nửa số quan sát không vượt quá giá trị này.
- `p95`: khoảng 95% số quan sát không vượt quá giá trị này.
- `p99`: nhấn mạnh nhóm yêu cầu ở phần đuôi phân phối.

Định nghĩa và cách tính phân vị phụ thuộc thuật toán và phương pháp nội suy, đặc biệt khi số mẫu nhỏ. Phân vị từ histogram thường là **ước lượng** chịu ảnh hưởng ranh giới bucket. Không nên lấy trung bình trực tiếp `p95` của từng máy để suy ra `p95` toàn hệ thống: phải gộp phân phối hoặc bucket một cách hợp lệ.

### 3.4. Ví dụ truy vấn chuỗi thời gian

Nếu hệ thống dùng Prometheus với classic histogram tên `http_request_duration_seconds`, một truy vấn mẫu cho p95 trên toàn bộ các instance của dịch vụ là:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="order-api"
    }[5m])
  )
)
```

Truy vấn này **chỉ phù hợp** khi metric thực tế là classic histogram với bucket đúng quy ước và các instance có cấu hình bucket tương thích. Với native histogram hoặc metric khác, cú pháp và cách tổng hợp sẽ khác. Ngoài ra, p95 ở phạm vi toàn dịch vụ không cho biết chính xác một yêu cầu cụ thể nào đã chậm; lúc đó cần trace hoặc log liên quan.

## 4. Trace: theo dõi đường đi của một yêu cầu

Trong hệ thống gồm nhiều thành phần, một yêu cầu có thể đi qua:

```mermaid
flowchart LR
    C["Ứng dụng khách"] --> G["Gateway"]
    G --> O["Order API"]
    O --> P["Pricing service"]
    O --> D[("Database")]
    O --> M["Message broker"]
    M --> W["Notification worker"]
```

Khi người dùng gặp lỗi, biết “Order API có lỗi” có thể chưa đủ. Ta cần xem liệu lỗi phát sinh khi tính giá, đợi DB, gửi message hay bước khác.

**Distributed trace** là biểu diễn quá trình xử lý một luồng công việc qua các thành phần liên quan. Trace thường gồm nhiều **span**, mỗi span mô tả một đơn vị hoạt động và mốc thời gian của nó.

Một span có thể chứa:

- Tên thao tác, ví dụ `HTTP POST /orders` hoặc `DB INSERT orders`.
- Thời điểm bắt đầu, kết thúc hoặc thời lượng.
- Các thuộc tính như tên dịch vụ, phương thức, route, hệ quản trị DB.
- Trạng thái và thông tin lỗi khi có.
- `trace_id` liên kết các span trong cùng dấu vết.
- `span_id` định danh một span; quan hệ parent/child và đôi khi span link thể hiện mối liên hệ giữa các thao tác.

### 4.1. Một trace minh họa

```text
Trace: 7f3b... (tổng thời gian phía server khoảng 810 ms)

POST /orders                        ├────────────────────────────────────┤ 810 ms
  validate_request                 ├──┤                                    20 ms
  acquire_db_connection               ├──────────────────────────┤         620 ms
  INSERT orders                                                   ├──┤      35 ms
  send_event                                                       ├───┤    60 ms
  serialize_response                                                   ├─┤  15 ms
  overhead / đoạn chưa instrument                             ...         60 ms
```

Các số đo và vị trí trong sơ đồ là **giả định**, được rút gọn để minh họa. Thông điệp quan trọng: phần lớn độ trễ quan sát được nằm ở **chờ lấy kết nối DB**, không phải thời gian thực thi câu SQL.

Không được mặc định cộng mọi span để ra tổng elapsed time: span có thể **lồng nhau** hoặc **chạy song song**. Trace của một yêu cầu thường giúp xác định **critical path (đường găng)**, tức chuỗi hoạt động quyết định thời gian hoàn thành.

### 4.2. Trace khác log ra sao?

- **Log** ghi một sự kiện: “không lấy được kết nối DB trong thời hạn”.
- **Trace** cho thấy vị trí của thao tác lấy kết nối trong toàn bộ yêu cầu và thời lượng nó chiếm.
- **Metric** cho thấy triệu chứng đó có lặp lại trên hàng nghìn yêu cầu hay chỉ một nhóm nhỏ.

Trace mang ngữ cảnh cho một đường xử lý cụ thể; metric mạnh hơn trong đánh giá xu hướng và tỉ lệ ảnh hưởng toàn hệ thống; log thường cung cấp chi tiết ngoại lệ hoặc quyết định nghiệp vụ.

### 4.3. Propagation: giữ cùng ngữ cảnh giữa các dịch vụ

Khi Order API gọi Pricing Service, nếu không truyền ngữ cảnh, hai dịch vụ có thể tạo hai trace rời rạc và khó nối với nhau. Một cơ chế tiêu chuẩn phổ biến là truyền ngữ cảnh trace qua header như `traceparent` theo W3C Trace Context.

Cần phân biệt:

- **Trace ID:** định danh dấu vết cho luồng xử lý liên quan.
- **Span ID:** định danh thao tác trong dấu vết đó.
- **Request ID/correlation ID:** một ID ứng dụng dùng liên kết log hoặc xử lý nghiệp vụ; có thể hữu ích nhưng **không tự tạo đầy đủ cấu trúc distributed trace**.

Dịch vụ nhận ngữ cảnh sẽ tiếp tục hoặc liên kết các span theo quan hệ thích hợp. Các tác vụ bất đồng bộ qua hàng đợi có thể dùng span link khi quan hệ cha-con trực tiếp không phù hợp.

### 4.4. Hạn chế của trace

- Nếu không instrument một bước, trace có thể xuất hiện “khoảng trống”.
- Nếu không truyền ngữ cảnh, các span bị tách thành nhiều trace.
- Nếu lấy mẫu, không phải mọi yêu cầu đều có trace chi tiết.
- Đồng hồ giữa các máy có thể lệch; không nên suy diễn quan hệ thứ tự chỉ từ timestamp tuyệt đối.
- Một trace chậm không chứng minh **mọi** yêu cầu đều chậm.
- Trace duration là thời gian trôi qua của hoạt động, **không đồng nghĩa CPU time**.
- Trace có thể chứa metadata nhạy cảm nếu đặt attribute tùy tiện.

Để kết luận một nguyên nhân mang tính hệ thống, cần tìm sự lặp lại và kiểm chứng bằng metric, log hoặc dữ liệu chuyên biệt.

## 5. Bảng lựa chọn bằng chứng: hỏi gì, đo gì?

| Triệu chứng hoặc câu hỏi | Tín hiệu bắt đầu | Tín hiệu bổ sung | Tránh suy luận |
| --- | --- | --- | --- |
| p95 latency tăng | Metric latency theo route/version | Trace của yêu cầu chậm | CPU cao chắc chắn gây chậm |
| Tỉ lệ lỗi 5xx tăng | Counter yêu cầu/lỗi | Log lỗi, trace thất bại | Mọi 4xx đều là lỗi hệ thống |
| Chỉ một người dùng gặp lỗi | Log theo correlation ID | Trace và trạng thái liên quan | Một trường hợp phản ánh toàn bộ |
| CPU của dịch vụ tăng | Metric CPU/quota | CPU profiler, flame graph | Trace span dài là CPU làm việc dài |
| DB chậm | Metric truy vấn, pool, kết nối | Trace DB span, slow query log, query plan | Mọi chậm trễ nằm ở SQL |
| Bộ nhớ tăng liên tục | Metric RSS, heap, GC | Heap profile, log GC | Chỉ cần log request là tìm được leak |
| Hàng đợi tăng | Gauge queue depth, lag, throughput | Trace enqueue/dequeue, log lỗi worker | Queue dài luôn do thiếu worker |
| Lỗi sau triển khai | Metric chia theo phiên bản | Deployment log, trace, change history | Bản triển khai chắc chắn là nguyên nhân |
| Giao dịch sai số tiền | Log/bản ghi nghiệp vụ có kiểm soát | Truy vết trạng thái, kiểm thử đối chiếu | Dashboard “xanh” chứng minh dữ liệu đúng |
| Timeout bất thường | Timeout counter, latency distribution | Trace critical path, log timeout | Retry nhiều lần sẽ giải quyết |

**Nguyên tắc:** metric giúp đặt vấn đề ở quy mô tổng thể; trace định vị hành trình; log giải thích sự kiện và lỗi cụ thể. Khi câu hỏi liên quan tính toán CPU ở mức hàm, **profiler** thường là bằng chứng trực tiếp hơn cả ba loại.

## 6. Case study: tìm nguyên nhân API đặt hàng chậm

Giả sử dịch vụ `order-api` phục vụ 100 request/giây. Sau một đợt tăng tải, nhóm vận hành nhận được thông báo các yêu cầu tạo đơn chậm. Các số liệu dưới đây đều là **ví dụ giả định**.

### Bước 1 — Xác nhận triệu chứng bằng metric

Trước thời điểm tăng tải:

- p95 latency của `POST /orders`: khoảng 180 ms.
- Tỉ lệ timeout: 0,1%.
- Số kết nối DB trong pool đang sử dụng: 10/32.
- Độ dài hàng đợi chờ kết nối: gần 0.

Sau khi tăng tải:

- p95 latency: khoảng 950 ms.
- Tỉ lệ timeout: 3,5%.
- Số kết nối đang sử dụng: 32/32.
- Số yêu cầu đợi kết nối: tăng cao.

**Kết luận được hỗ trợ:** dịch vụ có suy giảm về độ trễ và timeout, trùng với hiện tượng pool DB đầy. Đây là **tương quan cần điều tra**, chưa đủ kết luận chính xác nguyên nhân gốc.

### Bước 2 — Mở một trace chậm

Một trace có tổng elapsed khoảng 900 ms, trong đó:

| Giai đoạn | Elapsed quan sát |
| --- | ---: |
| Kiểm tra dữ liệu | 15 ms |
| Chờ lấy kết nối từ DB pool | 680 ms |
| Chạy truy vấn DB | 45 ms |
| Gửi event | 70 ms |
| Các giai đoạn/overhead khác | 90 ms |
| **Tổng minh họa theo chuỗi tuần tự** | **900 ms** |

**Giả thuyết mạnh hơn:** yêu cầu bị chậm chủ yếu ở việc **đợi kết nối DB**, không phải ở câu truy vấn đang thực thi trên DB. Việc tối ưu một hàm CPU dùng 5 ms khó đem lại cải thiện đáng kể.

### Bước 3 — Đọc log của trace liên quan

```json
{
  "level": "WARN",
  "event": "db_pool_wait_exceeded",
  "service": "order-api",
  "trace_id": "7f3b8a1c4d5e6f7091a2b3c4d5e6f708",
  "pool": "primary",
  "wait_ms": 680,
  "in_use": 32,
  "pool_capacity": 32
}
```

Log cho thấy cơ chế cấp kết nối thực sự ghi nhận thời gian chờ dài. Nhưng câu hỏi tiếp theo vẫn cần giải đáp: **vì sao các kết nối bị giữ lâu hoặc vì sao số yêu cầu cùng lúc tăng?**

### Bước 4 — Kiểm tra bằng chứng ở tầng DB

Nhóm có thể xem:

- Thời gian giữ kết nối trong ứng dụng.
- Số giao dịch đang mở lâu, lock wait và truy vấn chậm.
- Có luồng nào quên trả kết nối về pool hay không.
- Số request đồng thời và giới hạn worker.
- Thay đổi code hoặc cấu hình gần thời điểm suy giảm.

Giả sử trace và metric giao dịch cho thấy nhiều kết nối bị giữ trong lúc gọi API thanh toán. Đây là bằng chứng cụ thể của lỗi thiết kế vòng đời tài nguyên: kết nối DB đang được giữ **trong thời gian chờ mạng không liên quan đến giao dịch DB**.

### Bước 5 — Khắc phục và kiểm chứng

Một thay đổi phù hợp là rút ngắn vùng sử dụng kết nối, kết thúc giao dịch trước khi gọi dịch vụ ngoài nếu **quy tắc nhất quán nghiệp vụ cho phép**. Nếu cần giao dịch xuyên nhiều bước, phải thiết kế lại quy trình đáng tin cậy, không đơn giản ngắt transaction rồi bỏ qua hậu quả.

Sau thay đổi, nhóm xác minh trên cùng loại tải:

- p95 latency có giảm không?
- Tỉ lệ timeout có về mức mong muốn không?
- Thời gian đợi pool và số kết nối đang sử dụng thay đổi thế nào?
- Có phát sinh lỗi tính nhất quán, ghi đơn trùng hoặc mất giao dịch không?

Trường hợp này minh họa chuỗi **metric → trace → log → bằng chứng chuyên biệt → thử giả thuyết → đo lại**. Một kết luận tốt có thể được người khác kiểm tra và phản bác bằng dữ liệu.

## 7. Thiết kế log hữu ích cho việc điều tra

### 7.1. Log sự kiện có ngữ nghĩa

Tên log nên biểu đạt hoạt động có ý nghĩa, ví dụ:

- `order_validation_failed`.
- `payment_authorization_timed_out`.
- `db_connection_acquire_failed`.
- `message_publish_retried`.
- `migration_completed`.

Tránh lặp hàng nghìn dòng như “đã vào hàm A” mà không có ngữ cảnh. Ghi thông tin tại **ranh giới nghiệp vụ, I/O, xử lý lỗi và thay đổi trạng thái quan trọng** thường hữu ích hơn.

### 7.2. Ví dụ Python: structured logging và elapsed time

```python
import json
import logging
from time import perf_counter

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("order-api")


def find_order(repo, order_id: str, trace_id: str):
    started = perf_counter()

    try:
        order = repo.find_by_id(order_id)
        elapsed_ms = (perf_counter() - started) * 1000

        logger.info(json.dumps({
            "event": "order_lookup_completed",
            "trace_id": trace_id,
            "duration_ms": round(elapsed_ms, 2),
            "found": order is not None,
        }))

        return order
    except Exception as exc:
        elapsed_ms = (perf_counter() - started) * 1000

        logger.exception(json.dumps({
            "event": "order_lookup_failed",
            "trace_id": trace_id,
            "duration_ms": round(elapsed_ms, 2),
            "error_type": type(exc).__name__,
        }))
        raise
```

Ví dụ giả định `repo.find_by_id` là lời gọi đồng bộ. Mã đo **elapsed time của thao tác repository**; không khẳng định đó là CPU time hay thời gian riêng của máy DB. `logger.exception` trong nhánh lỗi ghi cả stack trace, nên hệ thống thu thập log phải kiểm soát dữ liệu nhạy cảm từ exception và traceback.

Trong ứng dụng thực tế, `trace_id` nên được lấy từ ngữ cảnh trace đã được nhận/truyền qua các dịch vụ. Không nên tạo một ID mới tùy ý cho từng hàm bên trong cùng request.

### 7.3. Log quá nhiều cũng làm xấu hệ thống

Log đồng bộ với khối lượng lớn có thể tăng độ trễ và chi phí I/O. Log chứa body, token, mật khẩu hoặc thông tin cá nhân có thể tạo rủi ro nghiêm trọng. Những biện pháp thường cần thiết:

- Không ghi mật khẩu, token truy cập, khóa bí mật, thông tin thanh toán hay toàn bộ payload nhạy cảm.
- Chỉ ghi các trường được phê duyệt; che/mã hóa dữ liệu khi phù hợp.
- Giới hạn kích thước sự kiện và số dòng ở đường xử lý nóng.
- Quản lý thời gian lưu, quyền truy cập và xóa log theo chính sách.
- Ghi lỗi ở ranh giới phù hợp để tránh cùng một exception bị log lặp nhiều lần mà không thêm giá trị.
- Dùng sampling/rate limit cho log quá nhiều; vẫn giữ tín hiệu quan trọng về lỗi và mức độ ảnh hưởng.

## 8. Thiết kế metric: làm sao đo đúng và tránh bùng nổ nhãn?

### 8.1. Chọn tên và đơn vị nhất quán

Đại lượng phải có nghĩa rõ ràng và đơn vị nhất quán. Ví dụ:

| Metric | Loại | Đơn vị | Ý nghĩa |
| --- | --- | --- | --- |
| `http_requests_total` | Counter | request | Số yêu cầu nhận/hoàn thành theo quy ước |
| `http_request_duration_seconds` | Histogram | giây | Phân phối độ trễ HTTP |
| `db_pool_connections_in_use` | Gauge | kết nối | Số kết nối đang được sử dụng |
| `queue_messages_pending` | Gauge | message | Số message đang đợi |
| `process_cpu_seconds_total` | Counter | giây CPU | Thời gian CPU tích lũy được đo cho tiến trình |
| `job_failures_total` | Counter | lỗi | Số lần tác vụ thất bại theo định nghĩa |

Phải ghi rõ sự kiện được đếm ở thời điểm nào: “yêu cầu nhận được” và “yêu cầu hoàn thành” không đồng nhất khi có request đang xử lý hoặc bị hủy.

### 8.2. Cardinality: số chuỗi thời gian phát sinh

Mỗi tổ hợp giá trị label tạo ra một chuỗi thời gian riêng. Ví dụ metric với:

- 5 giá trị `service`.
- 20 giá trị `route`.
- 5 giá trị `status_class`.

Có thể sinh tối đa:

\[
5\times20\times5=500\ \text{chuỗi}.
\]

Nếu thêm label `user_id` với 100.000 giá trị, số kết hợp tiềm năng tăng đến 50 triệu. Không phải mọi tổ hợp nhất thiết xuất hiện, nhưng rủi ro lưu trữ và truy vấn có thể rất lớn.

**Tránh label có cardinality cao** như `user_id`, `order_id`, `request_id`, `trace_id`, đường dẫn có ID thật hoặc thông điệp lỗi tùy ý. Các định danh chi tiết phù hợp hơn trong log hoặc trace với chính sách bảo mật và lấy mẫu.

Đối với URL, ưu tiên route chuẩn hóa như `/orders/{id}` thay vì `/orders/12345`.

### 8.3. Chọn khoảng đo và mẫu số

Khi so sánh tỉ lệ lỗi, cần bảo đảm tử số và mẫu số cùng:

- Khoảng thời gian.
- Môi trường và nhóm instance.
- Định nghĩa request thành công/thất bại.
- Phạm vi loại bỏ những truy cập không liên quan khi cần.

Nếu hệ thống không có request trong khoảng đo, `error / total` không xác định do mẫu số bằng 0; đừng tự động coi đây là 0% lỗi hoặc 100% sẵn sàng nếu đặc tả chỉ số chưa quy định.

### 8.4. Metric không chứa nguyên nhân

Số liệu `db_pool_connections_in_use = 32` cho biết kết nối đã được sử dụng hết trong thời điểm đo. Nó **không tự chứng minh** DB quá yếu. Có thể do giao dịch giữ kết nối lâu, kết nối bị rò rỉ, ứng dụng gọi DB quá nhiều hoặc nhiều truy vấn bất thường. Phải bổ sung dữ kiện khác trước khi sửa.

## 9. Instrument trace hiệu quả

### 9.1. Đặt span ở những ranh giới quan trọng

Các span thường có ích tại:

- Xử lý request vào (HTTP/RPC).
- Truy vấn và giao dịch DB.
- Gọi API hoặc dịch vụ ngoài.
- Gửi/nhận message và xử lý tác vụ nền.
- Thao tác cache quan trọng.
- Bước nghiệp vụ phức tạp khi cần đo riêng.

Không cần tạo span cho mọi phép cộng hoặc mỗi dòng mã. Quá nhiều span làm tăng overhead và khiến trace khó đọc.

### 9.2. Ví dụ khái niệm với OpenTelemetry

Đoạn dưới minh họa API kiểu Python của OpenTelemetry; để thực sự xuất trace cần cài thư viện và cấu hình SDK/exporter thích hợp.

```python
from opentelemetry import trace

tracer = trace.get_tracer("order-api")


def place_order(order_input, repository):
    with tracer.start_as_current_span("place_order") as span:
        span.set_attribute("app.operation", "place_order")

        order = validate_and_prepare(order_input)

        with tracer.start_as_current_span("orders.save"):
            repository.save(order)

        span.set_attribute("app.result", "accepted")
        return order.id
```

Ở đây, span `orders.save` nằm trong span `place_order`. Nếu repository có instrumentation DB, nó có thể tạo các span con tiếp theo. Không đưa nội dung đơn hàng, thông tin cá nhân hoặc token vào attribute chỉ vì trace giúp truy vấn thuận tiện.

### 9.3. Không nhầm span duration với CPU time

Một span `orders.save` dài 500 ms có thể gồm 490 ms chờ DB và 10 ms CPU, hoặc ngược lại. Trace cho biết **thời lượng thao tác**, còn nguyên nhân cần được xác định bằng span con, log, metric hạ tầng hay profiler.

Tương tự, span của client HTTP thường bao gồm chờ mạng và phía server; không thể dùng nó để kết luận server đã sử dụng CPU bao nhiêu.

### 9.4. Sampling: hiệu quả và đánh đổi

Ghi mọi trace có thể quá tốn tài nguyên. Các cách thường gặp:

- **Head-based sampling:** quyết định lấy mẫu gần đầu luồng yêu cầu theo tỉ lệ hoặc quy tắc.
- **Tail-based sampling:** quyết định sau khi đã có thêm thông tin về trace, có thể ưu tiên trace lỗi hoặc chậm.
- **Rule-based sampling:** ưu tiên một số loại hoạt động, ví dụ thao tác thanh toán hay lỗi hiếm.

Lấy mẫu 1% nghĩa là nhiều yêu cầu sẽ **không có trace lưu trữ**. Một trace của lỗi hiếm có thể bị bỏ sót khi head sampling. Tail sampling đòi hỏi cơ chế giữ/thu thập trace tạm thời và tăng chi phí. Vì vậy, không nên dùng **số trace lỗi đã lưu** làm mẫu số trực tiếp để tính tỉ lệ lỗi toàn bộ dịch vụ nếu chưa điều chỉnh theo thiết kế sampling.

## 10. Kết nối log, metric và trace thành chuỗi bằng chứng

Muốn điều tra nhanh, các tín hiệu cần chia sẻ ngữ cảnh thích hợp.

```mermaid
flowchart TD
    A["Metric: p95 latency tăng ở POST /orders"] --> B["Chọn route, version, thời điểm"]
    B --> C["Trace: request chậm"]
    C --> D["Span: chờ kết nối DB"]
    D --> E["Log cùng trace_id: pool timeout / wait"]
    E --> F["DB & pool metrics: giao dịch giữ lâu"]
    F --> G["Giả thuyết và kiểm chứng bằng thay đổi có kiểm soát"]
```

Những trường thường giúp liên kết:

| Trường | Vai trò | Đặt ở đâu hợp lý |
| --- | --- | --- |
| `service.name` | Nhận diện dịch vụ | Metric, log, trace |
| `deployment.environment` | Phân biệt môi trường | Metric, log, trace |
| `service.version` | Liên hệ với phát hành | Metric có số phiên bản giới hạn, log, trace |
| `http.route` | Nhóm request theo route chuẩn hóa | Metric, trace, log |
| `trace_id` | Nối sự kiện cụ thể với trace | Log và trace; tránh làm label metric |
| `span_id` | Nối log với span cụ thể | Log và trace |
| `error_type` | Gom loại lỗi | Log, trace; metric nếu số giá trị được kiểm soát |
| `request_id` | Hỗ trợ truy tìm request | Log; có thể nằm trong trace nếu phù hợp |

Các tên trường chỉ là quy ước minh họa; nếu dùng tiêu chuẩn telemetry cụ thể, cần theo phiên bản semantic convention của hệ thống đó.

**Exemplar** là một cơ chế mà một số nền tảng metric hỗ trợ để gắn một quan sát mẫu với định danh như trace ID, giúp chuyển từ điểm dữ liệu trên biểu đồ sang trace liên quan. Không phải mọi metric backend hoặc đường ống thu thập đều hỗ trợ exemplar; cần kiểm tra cấu hình trước khi dựa vào tính năng này.

## 11. Quan sát độ tin cậy qua SLI, SLO và cảnh báo

Thu thập dữ liệu nhiều không tự tạo ra dịch vụ đáng tin. Cần định nghĩa **mức chất lượng được mong đợi từ góc nhìn người dùng**.

- **SLI (Service Level Indicator):** chỉ báo đo mức chất lượng, ví dụ tỉ lệ request thành công hay tỉ lệ request đủ nhanh.
- **SLO (Service Level Objective):** mục tiêu định lượng cho SLI trong một khoảng thời gian.
- **SLA (Service Level Agreement):** cam kết theo thỏa thuận với khách hàng, có thể có hậu quả nếu không đạt; không đồng nhất với mục tiêu kỹ thuật nội bộ.

### 11.1. Ví dụ chỉ số sẵn sàng

Giả sử dịch vụ định nghĩa một request là **good** khi trả kết quả hợp lệ và đúng hạn; các request nằm trong phạm vi đo là **eligible**.

\[
SLI_{\text{availability}}
=\frac{\text{số request good}}{\text{số request eligible}}.
\]

Nếu trong tháng có 1.000.000 request đủ điều kiện và 999.200 request được phân loại good:

\[
SLI=\frac{999\,200}{1\,000\,000}=99{,}92\%.
\]

Nếu SLO là 99,9% cho cùng khoảng thời gian thì ví dụ này đạt mục tiêu. Cách phân loại timeout, 4xx, request do kiểm thử hoặc traffic nội bộ phải được định nghĩa thống nhất; không thể đo dựa trên việc nhìn metric tên `errors_total` một cách tùy ý.

### 11.2. Error budget

Với SLO 99,9% trên 1.000.000 request đủ điều kiện:

\[
\text{error budget}=1\,000\,000\times(1-0{,}999)=1\,000\ \text{request xấu}.
\]

Nếu quan sát có 800 request xấu, ngân sách lỗi còn 200 request trong mô hình request-based này. Error budget giúp quyết định mức chấp nhận thay đổi/rủi ro, nhưng **không có nghĩa được phép cố ý tạo lỗi** cho đủ ngân sách.

### 11.3. Alert dựa trên tác động

Cảnh báo thường hữu ích hơn khi dựa trên triệu chứng có ảnh hưởng rõ đến người dùng:

- Tỉ lệ request không thành công hoặc trễ quá hạn tăng.
- SLO bị tiêu hao nhanh trong một khoảng thời gian.
- Khả năng xử lý cốt lõi bị suy giảm.
- Hàng đợi tăng và có nguy cơ vượt deadline.

CPU 90% có thể là tín hiệu cần quan sát, nhưng chưa chắc gây mất chất lượng. Ngược lại, DB connection pool đầy có thể làm yêu cầu chậm dù CPU thấp.

Một alert chất lượng nên nói rõ: **điều gì đang bị ảnh hưởng**, **phạm vi**, **thời gian**, **bằng chứng chính** và đường dẫn tới biểu đồ/trace/runbook hữu ích.

## 12. Bằng chứng mạnh, yếu và cách tránh kết luận vội

### 12.1. Quan sát khác với giả thuyết nguyên nhân

Ví dụ:

- **Quan sát:** p95 của `POST /orders` tăng từ 180 lên 950 ms.
- **Quan sát:** nhiều trace chậm có span `db.pool.acquire` kéo dài.
- **Quan sát:** pool đang dùng 32/32 kết nối và lượng yêu cầu chờ tăng.
- **Giả thuyết:** kết nối DB bị giữ quá lâu hoặc pool không đủ năng lực cho tải thực.
- **Kiểm chứng:** đo thời gian giữ kết nối, số giao dịch dài, tốc độ cấp/trả kết nối và thử thay đổi có kiểm soát.

Sự trùng thời điểm giữa một deployment và một sự cố **là manh mối, chưa phải bằng chứng nhân quả hoàn chỉnh**. Có thể tải tăng đúng lúc hoặc dịch vụ phụ thuộc gặp sự cố.

### 12.2. Kiểm tra chất lượng của bằng chứng

Trước khi tin một con số hoặc trace, hãy hỏi:

1. **Phạm vi:** số liệu áp dụng cho route, phiên bản, môi trường, instance và nhóm người dùng nào?
2. **Thời gian:** timestamp, múi giờ, khoảng tổng hợp, độ trễ đưa dữ liệu lên hệ thống quan sát có đúng không?
3. **Định nghĩa:** metric đếm request nhận, request hoàn thành hay lỗi retry? Đơn vị ms hay giây?
4. **Lấy mẫu:** trace/log có bị sample hoặc drop không? Mẫu có đại diện không?
5. **Tính toàn vẹn:** các span có bị thiếu do mất propagation; metric có reset; exporter có lỗi?
6. **Tính độc lập:** có nguồn khác xác nhận không, hay các chỉ số đều được tính từ cùng một dữ liệu sai?
7. **Khả năng tái hiện:** có thể chỉ ra cùng hiện tượng qua một yêu cầu khác hoặc một lần chạy kiểm soát không?

### 12.3. Đừng lấy thiếu dữ liệu làm bằng chứng không có lỗi

Không có log `ERROR` không chứng minh không có lỗi. Có thể mã không ghi log, collector ngừng hoạt động hoặc lỗi chỉ thể hiện bằng dữ liệu nghiệp vụ sai.

Không thấy trace chậm cũng chưa chắc mọi request đều nhanh: có thể chỉ lấy mẫu 1%, exporter mất dữ liệu hoặc một bước chưa instrument.

Một hệ thống quan sát cần tự giám sát **sức khỏe đường ống telemetry**: số bản ghi bị drop, lỗi exporter, độ trễ ingestion, khả năng truy vấn, mức độ mất span và tình trạng clock khi cần.

## 13. Chi phí, bảo mật và tác động của telemetry

### 13.1. Telemetry không miễn phí

Việc thêm log, metric và trace làm phát sinh:

- CPU, RAM, đĩa và lưu lượng mạng.
- Chi phí collector, lưu trữ, index và truy vấn.
- Công sức duy trì cấu hình, nhãn và các dashboard.
- Overhead ở đường xử lý nóng, đôi khi làm sai lệch chính số đo đang quan sát.

Phải chọn **độ chi tiết**, **thời gian lưu** và **chính sách sampling** dựa trên nhu cầu điều tra và mục tiêu dịch vụ.

Metric tổng hợp phù hợp với dữ liệu dài hạn về xu hướng. Log và trace chi tiết có thể giữ trong khoảng thời gian ngắn hơn hoặc chỉ giữ mẫu cần thiết, tùy yêu cầu pháp lý và vận hành.

### 13.2. Giữ ranh giới dữ liệu nhạy cảm

Không đưa các dữ liệu sau vào log, trace attribute hay metric label nếu chưa có căn cứ và cơ chế bảo vệ phù hợp:

- Mật khẩu, access token, API key, private key.
- Số thẻ thanh toán, mã xác thực, thông tin tài khoản nhạy cảm.
- Nội dung yêu cầu mang dữ liệu cá nhân.
- Giá trị ID không cần thiết cho điều tra khi có thể được liên kết sang hồ sơ riêng có kiểm soát.

Không nên xem trace là vùng an toàn hơn log: trace cũng được truyền, lưu, tìm kiếm và cấp quyền truy cập. Metric label có cardinality cao còn có thể gây rò rỉ danh tính qua hệ thống giám sát.

Cần áp dụng kiểm soát truy cập, chính sách lưu/xóa, giảm thiểu dữ liệu thu thập và quy tắc che thông tin tại điểm ghi nhận, không chỉ sau khi đã xuất lên hệ thống.

### 13.3. Ưu tiên theo giá trị điều tra

Có thể bắt đầu từ một bộ tín hiệu nhỏ nhưng có ý nghĩa:

1. Mỗi dịch vụ có request count, error count và latency distribution theo route chuẩn hóa.
2. Các phụ thuộc quan trọng có số lần gọi, thời lượng, lỗi, timeout và trạng thái pool/hàng đợi.
3. Log lỗi có cấu trúc và liên kết được với ngữ cảnh request.
4. Trace bao phủ đường đi chính giữa các dịch vụ và các I/O quan trọng.
5. Cảnh báo phản ánh SLI/SLO và tác động đến người dùng.

Sau đó thêm telemetry tại những điểm điều tra thực tế thường thiếu bằng chứng.

## 14. Quy trình điều tra sự cố bằng ba loại tín hiệu

```mermaid
flowchart TD
    S["Triệu chứng: người dùng báo chậm/lỗi"] --> Q["Xác định route, thời gian, phạm vi"]
    Q --> M["Metric: xác nhận mức độ và xu hướng"]
    M --> H{"Có trace liên quan?"}
    H -->|"Có"| T["Trace: tìm giai đoạn chậm/lỗi"]
    H -->|"Không"| L["Log có tương quan và metric chuyên biệt"]
    T --> L
    L --> V["Kiểm tra giả thuyết qua DB/profiler/queue/config"]
    V --> C{"Có bằng chứng đủ mạnh?"}
    C -->|"Chưa"| Q
    C -->|"Có"| F["Thay đổi có kiểm soát"]
    F --> R["Đo lại triệu chứng và tác dụng phụ"]
```

Một quy trình thực tế:

**Bước 1 — Viết rõ triệu chứng.** “P95 của `POST /orders` trên production tăng từ khoảng 200 ms lên 900 ms trong 15 phút” tốt hơn “hệ thống bị chậm”.

**Bước 2 — Xác định tác động.** Bao nhiêu request/user bị ảnh hưởng, lỗi hay chỉ chậm, ở khu vực, phiên bản, route hoặc thời điểm nào?

**Bước 3 — So sánh với baseline.** Xem số liệu trước đó với cùng phạm vi và loại tải, đánh dấu deployment hay sự kiện bất thường.

**Bước 4 — Chọn ví dụ đại diện.** Mở trace chậm và trace bình thường, so sánh các span và thời lượng.

**Bước 5 — Tìm log liên quan.** Theo `trace_id`, `request_id` hoặc sự kiện nghiệp vụ có kiểm soát. Không tìm bằng toàn bộ payload cá nhân.

**Bước 6 — Điều tra phần phụ thuộc.** Đối với CPU dùng profiler; đối với DB xem connection pool, truy vấn, lock; đối với mạng xem timeout và dịch vụ đích; đối với hàng đợi xem lag và throughput.

**Bước 7 — Phân biệt dữ kiện với suy luận.** Ghi rõ quan sát, giả thuyết, phép kiểm chứng và giới hạn của bằng chứng.

**Bước 8 — Kiểm chứng sau thay đổi.** Đo lại latency, error, resource, chất lượng nghiệp vụ và tác động trên toàn hệ thống, tránh kết luận chỉ vì một chỉ số đã giảm.

## 15. Tình huống so sánh: cùng triệu chứng, bằng chứng khác nhau

### 15.1. CPU cao nhưng request vẫn nhanh

Metric cho thấy CPU 85–95%, p95 latency vẫn dưới mục tiêu và tỉ lệ lỗi ổn định. Đây có thể là hệ thống đang tận dụng CPU tốt cho một tải tính toán dự kiến. Cần kiểm tra khả năng chịu tải tăng và biên an toàn, nhưng không nên vội kết luận có sự cố.

Nếu muốn biết CPU dành thời gian cho hàm nào, hãy dùng **profiling**. Trace chủ yếu mô tả elapsed time, có thể gợi ý thao tác cần profile nhưng không thay thế CPU sampling.

### 15.2. CPU thấp nhưng request rất chậm

Metric cho thấy CPU 12%, p95 tăng lên nhiều giây; trace cho thấy span gọi dịch vụ ngoài chiếm đa số thời lượng. Log ghi timeout và retry. Đây là dấu hiệu cần kiểm tra **độ trễ của phụ thuộc, timeout, backoff, số kết nối và chính sách retry**.

Đổi thuật toán tính tổng tiền có thể không giúp được.

### 15.3. Nhiều log lỗi nhưng metric tỉ lệ lỗi vẫn thấp

Có thể một request log lại cùng exception ở ba lớp, hoặc một tác vụ nền liên tục retry gây nhiều dòng log nhưng không trực tiếp tương ứng với HTTP lỗi. Cần thống nhất **đơn vị đếm** trước khi so sánh hai nguồn.

### 15.4. P99 tăng nhưng p50 không đổi

Phân vị thấp ổn định có thể có nghĩa phần lớn request vẫn nhanh, trong khi một nhóm nhỏ gặp lock contention, GC, timeout hoặc trường hợp dữ liệu đặc biệt. Nên phân tích trace của **các request thuộc đuôi phân phối**, phân nhóm theo route/version và kiểm tra tác vụ nền.

### 15.5. Sau triển khai xuất hiện lỗi chỉ ở một phiên bản

Metric phân theo `service.version` có thể cho thấy bản mới có tỉ lệ lỗi cao hơn. Log và trace giúp xác định hành vi liên quan. Nhưng cần so sánh loại request và lượng tải của hai phiên bản, nhất là trong canary, trước khi khẳng định chính bản phát hành gây ra lỗi.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Ghi log cho mọi dòng mã | Chi phí cao, dữ liệu nhiễu | Ghi sự kiện có ý nghĩa, kiểm soát mức log |
| Chỉ đo CPU và RAM | Không nhìn thấy DB, mạng, queue hoặc lock | Đo latency và các phụ thuộc quan trọng |
| Gắn `user_id` vào mọi metric | Cardinality tăng rất mạnh | Dùng label hữu hạn; ID chi tiết trong log/trace có bảo vệ |
| Cộng mọi span thành tổng latency | Đếm trùng span lồng nhau/song song | Phân tích elapsed của root span và critical path |
| Xem trace là toàn bộ traffic | Bỏ sót yêu cầu không được lấy mẫu | Dùng metric để đánh giá tỉ lệ toàn hệ thống |
| Tính tỉ lệ lỗi bằng số dòng log | Một request có thể ghi nhiều log | Dùng counter theo request, xác định mẫu số |
| Lấy trung bình các p95 của từng instance | Không phản ánh phân phối tổng | Gộp histogram/bucket hợp lệ rồi tính quantile |
| Đọc metric counter như gauge | Sai khi counter reset hoặc tăng | Dùng tốc độ tăng trên cửa sổ phù hợp |
| Thấy tương quan rồi kết luận nguyên nhân | Dễ sửa sai chỗ | Tìm bằng chứng bổ sung và thử nghiệm có kiểm soát |
| Chỉ giám sát độ sẵn sàng máy chủ | Không phát hiện giao dịch nghiệp vụ sai | Thêm SLI theo hành vi người dùng |
| Log request body chứa dữ liệu nhạy cảm | Tạo rủi ro riêng tư/bảo mật | Giảm thiểu dữ liệu và phân quyền telemetry |
| Cảnh báo trên mọi biến động nhỏ | Báo động giả, mệt mỏi cảnh báo | Dựa trên tác động, ngưỡng có căn cứ và thời gian |
| Kết luận “không có lỗi” vì thiếu log | Có thể bị drop hoặc thiếu instrumentation | Giám sát đường ống telemetry, kết hợp nhiều nguồn |

## 17. Bài tập thực hành

### Bài tập 1 — Chọn loại bằng chứng

Một API có tỉ lệ timeout tăng từ 0,2% lên 6% trong 10 phút. Hãy nêu loại bằng chứng nên xem đầu tiên để xác nhận mức độ ảnh hưởng, rồi nêu cách xác định một request lỗi cụ thể đang bị chậm ở bước nào.

*Gợi ý:* Dùng metric request/timeout theo thời gian, route và version; dùng trace để xem đường đi cụ thể; đối chiếu log lỗi theo trace ID.

### Bài tập 2 — Tính tỉ lệ lỗi

Trong 5 phút, dịch vụ X xử lý 8.000 request với 80 request lỗi; dịch vụ Y xử lý 200 request với 10 lỗi. Hãy tính tỉ lệ lỗi từng dịch vụ và giải thích vì sao chỉ so sánh số lỗi tuyệt đối dễ gây hiểu nhầm.

*Gợi ý:* X: 1%; Y: 5%.

### Bài tập 3 — Cardinality

Một metric có label `route` (10 giá trị), `status_class` (5 giá trị) và `region` (3 giá trị). Tối đa có bao nhiêu tổ hợp? Điều gì xảy ra nếu thêm `request_id` với 1 triệu giá trị?

*Gợi ý:* 10 × 5 × 3 = 150; khi thêm request ID có thể lên tới 150 triệu tổ hợp tiềm năng, phụ thuộc tổ hợp thực tế.

### Bài tập 4 — Tránh đếm trùng trace

Một trace gồm root span 600 ms; bên trong là span DB 300 ms và HTTP client 200 ms, hai span này không chồng nhau. Có đúng là tổng thời gian request = 600 + 300 + 200 = 1.100 ms không? Nếu không, phải hiểu thế nào?

*Gợi ý:* Root span đã chứa các span con; elapsed tổng vẫn khoảng 600 ms. Cần xem khoảng không được instrument và overhead.

### Bài tập 5 — Khi nào dùng profiler?

Dashboard cho thấy CPU tăng liên tục, nhưng không có nhiều lỗi hay request chờ DB. Trace cho biết thao tác `serialize_report` dài 350 ms. Hãy lựa chọn bằng chứng để biết CPU đang chạy trong hàm con nào.

*Gợi ý:* CPU profiler/flame graph; trace chỉ giúp xác định phạm vi thời gian và thao tác nghi vấn.

### Bài tập 6 — Đánh giá một kết luận

Một người nói: “Ngay sau deployment A, p99 tăng. Vậy A chắc chắn gây chậm.” Hãy viết ba câu hỏi hoặc kiểm tra cần làm trước khi chấp nhận kết luận.

*Gợi ý:* So sánh canary và bản cũ trong cùng loại tải; xem dịch vụ phụ thuộc và các sự kiện cùng thời gian; đối chiếu log/trace liên quan đến hành vi mới.

### Bài tập 7 — Chọn SLI

Một chức năng tạo đơn có mục tiêu “99,9% yêu cầu hợp lệ phải hoàn thành với kết quả đúng trong 800 ms, tính trong 30 ngày”. Hãy đề xuất tử số, mẫu số, cách phân loại timeout và một nhóm metric cần thu thập.

*Gợi ý:* Tử số là request hợp lệ đáp ứng đúng và dưới 800 ms; mẫu số là toàn bộ request hợp lệ thuộc phạm vi đo. Phải xác định quy tắc request hủy, retry và điều kiện loại trừ trước khi tính.

### Bài tập 8 — Thiết kế bộ tín hiệu tối thiểu

Cho hệ thống gồm API đặt hàng, PostgreSQL và hàng đợi gửi email. Hãy đề xuất:

1. Ba metric chính để phát hiện suy giảm.
2. Ba sự kiện log có cấu trúc.
3. Các span cần có cho đường đi tạo đơn.
4. Một ID giúp liên kết log và trace.
5. Hai nguyên tắc tránh lộ dữ liệu nhạy cảm.

*Gợi ý:* Metric request duration/error rate/DB pool hoặc queue lag; log khi lưu đơn thất bại, publish message lỗi, worker retry; trace HTTP → DB → broker, với span link khi cần cho xử lý bất đồng bộ.

## 18. Câu hỏi tự kiểm tra

1. Sự khác nhau cơ bản giữa log, metric và trace là gì?
2. Vì sao metric phù hợp để đánh giá tỉ lệ ảnh hưởng hơn việc đếm số dòng log?
3. Tại sao trace chỉ của một request không chứng minh tất cả request đều chậm?
4. Root span và các span con có quan hệ thời gian thế nào khi xuất hiện chồng lấp?
5. Khi nào cần CPU profiler thay vì chỉ xem trace duration?
6. Counter khác gauge và histogram ở những điểm nào?
7. Vì sao không nên dùng `user_id` hay `trace_id` làm metric label?
8. Điều gì khiến hai metric cùng tên chưa chắc so sánh trực tiếp được?
9. SLI/SLO giúp ưu tiên điều tra và cảnh báo như thế nào?
10. Có thể kiểm chứng giả thuyết “DB pool là nút thắt” bằng những dữ kiện nào?
11. Vì sao thiếu log lỗi không chứng minh hệ thống không có lỗi?
12. Cần kiểm soát dữ liệu riêng tư và chi phí telemetry ở những đâu?

## 19. Tổng kết

**Log** cho biết những sự kiện đã xảy ra và ngữ cảnh của chúng. **Metric** cho biết xu hướng, quy mô ảnh hưởng và mức sử dụng tài nguyên theo thời gian. **Trace** nối các hoạt động của một luồng xử lý để xác định nơi tiêu tốn thời gian hoặc phát sinh lỗi. Khi cần biết CPU đang thực thi hàm nào, **profiler** cung cấp bằng chứng bổ sung chuyên biệt.

Đừng bắt đầu bằng việc bật mọi loại log hay dựng một dashboard thật lớn. Hãy xác định câu hỏi cần trả lời, chọn phép đo đúng phạm vi và đơn vị, liên kết dữ liệu bằng ngữ cảnh có kiểm soát rồi phân biệt rõ **điều đã quan sát** với **giả thuyết cần kiểm chứng**.

Một hệ thống có khả năng quan sát tốt giúp nhóm phát triển phát hiện suy giảm sớm, phân tích nguyên nhân bằng bằng chứng có thể kiểm tra lại và đánh giá tác động của thay đổi lên hiệu năng, tính đúng đắn và độ tin cậy của phần mềm.

