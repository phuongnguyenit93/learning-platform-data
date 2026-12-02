# Phân tích endpoint và resource có độ trễ cao

Một endpoint có p95 lớn nhất chưa chắc là nơi cần xử lý trước. Nó có thể là tác vụ báo cáo vốn mất nhiều giây và vẫn đạt mục tiêu, trong khi endpoint thanh toán vừa chậm gấp nhiều lần dù có giá trị tuyệt đối nhỏ hơn. Phân tích latency cần đặt độ trễ cạnh lưu lượng, baseline, mục tiêu và kết quả của người dùng.

Datadog APM giúp quan sát service/resource và mở các traces để xem thao tác nào chiếm thời gian. Quy trình có căn cứ đi từ phạm vi và mức ảnh hưởng đến đường thực thi, rồi kiểm chứng giả thuyết bằng các tín hiệu liên quan. Một trace chậm là bằng chứng về một trường hợp, không tự đại diện mọi request.

Bài học dùng hệ thống HTTP tổng hợp để phân tích endpoint/resource chậm, đồng thời giữ rõ giới hạn instrumentation, sampling và cách tổng hợp.

## 1. Endpoint, resource và operation trong phân tích

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Endpoint | Điểm giao tiếp theo mô hình ứng dụng | HTTP method cùng route |
| Resource APM | Danh tính công việc được instrumentation dùng để nhóm spans | `POST /checkout` |
| Operation | Loại thao tác span | Xử lý request HTTP, gọi HTTP client, query database |
| Service | Thành phần ứng dụng | `checkout-api` |

Một resource không bắt buộc là endpoint HTTP: nó có thể mô tả query, tác vụ nền hoặc loại thao tác khác. Khi so latency, chọn những dữ liệu có cùng ý nghĩa ranh giới.

### 1.1. Route cần được chuẩn hóa

Những URL:

```text
GET /orders/1001
GET /orders/1002
```

có thể cần được nhóm thành `GET /orders/{order_id}` theo khả năng instrumentation/framework. Nếu mỗi mã riêng tạo resource mới, thống kê theo endpoint bị chia nhỏ và khó đánh giá.

Ngược lại, gộp mọi route thành một resource như `HTTP request` có thể che một endpoint xấu trong trung bình service. Chuẩn hóa cần giữ khác biệt nghiệp vụ cần thiết.

### 1.2. Không trộn server span với client span

Span request vào service và span service gọi một phụ thuộc có ranh giới khác nhau. Thời lượng lời gọi client không tự là latency endpoint nhận tại server.

Đọc operation, service và resource cùng nhau. Tên tương tự chưa chứng minh hai biểu đồ đang đo cùng một thao tác.

## 2. Chốt phạm vi trước khi chọn endpoint chậm

Ghi rõ:

```text
Organization/site
Service và môi trường
Khoảng thời gian và timezone
Operation/resource cần phân tích
Version, region hoặc nhóm triển khai nếu có
Nguồn thống kê latency đang dùng
```

Một góc APM service/resource có thể cung cấp lưu lượng, lỗi và latency theo dữ liệu thực tế. Các tên màn hình cùng khả năng chi tiết phụ thuộc tài khoản và triển khai; cần xác nhận metric/query đứng sau kết quả.

### 2.1. Phân biệt tập thống kê với tập trace tìm được

Metrics/thống kê APM và danh sách traces được giữ có thể dùng các cơ chế tổng hợp/lựa chọn khác nhau. Không dùng số trace chậm nhìn thấy để tính trực tiếp phần trăm request bị chậm nếu tập đó không đủ đại diện.

Nếu nguồn được lấy mẫu trước khi tạo thống kê đang dùng, giới hạn đó cũng cần được hiểu. Không mặc định mọi biểu đồ APM đều đầy đủ theo cùng một cách.

### 2.2. Chọn đúng cửa sổ triệu chứng

Bắt đầu từ khoảng có dấu hiệu xấu, giữ thêm bối cảnh trước/sau phù hợp. Cửa sổ quá dài có thể làm đỉnh ngắn bị làm phẳng hoặc trộn nhiều deployments.

Dữ liệu đến muộn, đồng hồ hoặc timestamp sai cũng có thể làm các tín hiệu lệch nhau. Ghi thời gian sự kiện trước khi đối chiếu với logs và thay đổi.

## 3. Xem latency cùng traffic, lỗi và mục tiêu

Giả sử cùng một khoảng quan sát có dữ liệu minh họa:

| Resource | Request trong khoảng | p95 baseline | p95 hiện tại | Bối cảnh |
| --- | --- | --- | --- | --- |
| `POST /checkout` | 4.000 | 400 ms | 1.800 ms | Luồng phục vụ quan trọng, tăng rõ |
| `GET /reports/monthly` | 30 | 6.000 ms | 6.200 ms | Tác vụ nặng đã biết, cần đối chiếu mục tiêu riêng |
| `GET /catalog` | 50.000 | 80 ms | 130 ms | Mức tăng nhỏ hơn nhưng ảnh hưởng nhiều request |

Bảng không đặt ngưỡng chung. Mức ưu tiên phải dựa trên mục tiêu, tỷ lệ request bị ảnh hưởng, lỗi/timeout và khả năng giảm tác động.

### 3.1. Giá trị tuyệt đối và thay đổi đều có ý nghĩa

Có thể mô tả:

```text
Mức tăng tuyệt đối = latency hiện tại - baseline

Hệ số thay đổi = latency hiện tại / baseline
```

Với checkout, p95 tăng 1.400 ms và bằng 4,5 lần baseline trong ví dụ. Nếu baseline bằng 0 hoặc không đáng tin, phép chia không có cùng ý nghĩa.

Không dùng hệ số lớn của một giá trị rất nhỏ để tự xếp cao hơn mọi tác động khác. Cũng không bỏ qua một endpoint vốn chậm nếu nó đã vượt mục tiêu.

### 3.2. Percentile cần số mẫu

p95/p99 ở một resource ít request có thể dao động mạnh. Đọc số request và cửa sổ, xem đủ các chu kỳ hoạt động liên quan.

Không lấy trung bình p95 của từng host hoặc từng phút rồi gọi đó là p95 của toàn tập. Percentile gộp cần dữ liệu/phép tổng hợp phân bố phù hợp.

### 3.3. Đừng chỉ nhìn request thành công

Một request timeout hoặc bị hủy có thể không nằm trong cùng tập duration hoàn tất mà người dùng đang xem, tùy instrumentation. Nếu lỗi chậm bị loại khỏi query, latency success có thể trông tốt hơn trong khi trải nghiệm người dùng xấu.

Phân tích cả status/outcome theo hợp đồng, timeout, traffic và các giới hạn đo. Không giả định mọi hủy request đều được ghi như một duration bình thường.

## 4. Chọn một resource và kiểm tra phân bố

Sau khi ưu tiên checkout, xem:

- Average, median và các percentile khả dụng.
- Lưu lượng cùng tỷ lệ/số lỗi phù hợp.
- Biến động theo thời gian.
- Nhóm version/region/instance có khác nhau không.
- Những loại request hoặc outcome nào đang chiếm tập.

### Average khác phần đuôi

Average tăng có thể phản ánh một phần lớn traffic chậm hơn hoặc một nhóm nhỏ rất chậm. p95 cao giúp thấy phần đuôi nhưng chưa cho biết cơ chế.

Nếu có phân bố hoặc cách chia nhóm hỗ trợ, dùng chúng để hiểu hình dạng thay đổi. Không suy từ một percentile rằng mọi request đều có cùng duration đó.

### Ngưỡng chậm cần nghĩa

Một số request trên ngưỡng T chỉ có thể được tính khi nguồn/phép phân tích hỗ trợ tập quan sát đó. Không suy chính xác “bao nhiêu request trên T” chỉ từ p95 và request count.

Chọn T theo mục tiêu hoặc giả thuyết, không lấy một con số tùy ý vì biểu đồ trông dễ đọc.

## 5. Thu hẹp theo nhóm có ý nghĩa

```mermaid
flowchart TD
    S[Service và môi trường] --> R[Resource cần ưu tiên]
    R --> V[So version và mốc deploy]
    R --> G[So region/cluster hoặc nhóm triển khai]
    R --> O[So outcome hoặc nhóm request]
    V --> T[Chọn traces đại diện]
    G --> T
    O --> T
    T --> H[Kiểm tra giả thuyết bằng tín hiệu bổ sung]
```

### 5.1. Version

So phiên bản mới/cũ khi có traffic và loại request đủ tương đương. Tuổi tiến trình, warm-up, cache và tỷ lệ phân phối traffic có thể khác.

Một version vừa triển khai có 10 request không nên được so như nhóm cũ có hàng nghìn request mà không ghi giới hạn.

### 5.2. Region hoặc nhóm triển khai

Một vùng chậm có thể liên quan phụ thuộc, tuyến mạng, công suất hoặc cấu hình riêng. Metadata phải có trên nguồn theo quan hệ đúng.

Nếu chỉ một phần spans có region, kết quả nhóm không tự bao phủ toàn bộ traffic. Kiểm tra phần thiếu trước khi kết luận các vùng còn lại bình thường.

### 5.3. Outcome và loại công việc

Checkout có thể có nhánh giỏ hàng nhỏ/lớn hoặc phương thức xử lý khác. Nếu phiên bản mới nhận nhiều công việc nặng hơn, latency chung có thể tăng dù mỗi nhóm không đổi.

Chỉ dùng các chiều đã có hợp đồng và được phép thu. Không đưa payload hay ID từng khách hàng vào tags chỉ để có thể chia nhỏ mọi trường hợp.

## 6. Chọn traces đại diện, không chỉ trace chậm nhất

Một tập điều tra có thể gồm:

| Trace cần xem | Mục đích |
| --- | --- |
| Trace chậm có triệu chứng rõ | Định vị thao tác kéo dài |
| Trace bình thường cùng resource | So cấu trúc và đường thực thi |
| Trace lỗi/timeout | Đọc kết quả thất bại và retry |
| Trace của nhóm version/region khác | Kiểm tra phạm vi giả thuyết |

Giữ service/env, operation/resource và thời gian tương đương khi có thể. Trace chậm nhất có thể là trường hợp hiếm hoặc bị ưu tiên giữ, chưa đại diện phần lớn request.

### Những điều cần ghi cho mỗi trace

- Duration của span request đang phân tích.
- Span con và các lời gọi phụ thuộc chính.
- Lỗi, retries, số lời gọi lặp.
- Phần thời gian chưa được instrument.
- Parent, service và resource có đúng ngữ cảnh không.
- Metadata version/tài nguyên liên quan.

Một trace phân tán có thể có root ở service khác. Phân tích request vào checkout ở span phù hợp, không tự lấy global root làm latency checkout.

## 7. Đọc timeline: đường nào chặn hoàn thành?

Một trace tổng hợp:

| Thao tác | Bắt đầu tương đối | Kết thúc | Duration |
| --- | --- | --- | --- |
| Checkout request | 0 ms | 900 ms | 900 ms |
| Validate | 0 ms | 50 ms | 50 ms |
| Inventory call | 50 ms | 150 ms | 100 ms |
| Payment call | 50 ms | 650 ms | 600 ms |
| Save order | 650 ms | 800 ms | 150 ms |

Inventory và payment chạy song song trong ví dụ. Nếu checkout cần chờ cả hai trước khi lưu, payment đang chặn đoạn đó lâu hơn.

### 7.1. Không cộng mọi span

Tổng duration bao ngoài và mọi span con đếm trùng thời gian. Cộng hai lời gọi song song cũng không cho thời gian thực trôi qua của đoạn.

Tối ưu inventory từ 100 xuống 50 ms có thể chưa giảm latency request nếu payment 600 ms vẫn là điểm chờ bắt buộc. Cần đọc quan hệ phụ thuộc và thời điểm bắt đầu/kết thúc.

### 7.2. Khoảng trống không tự là CPU

Từ 800 đến 900 ms chưa được các child spans trong bảng giải thích. Có thể là code chưa instrument, scheduling, queue, khóa hoặc thao tác khác.

Không gán toàn bộ khoảng đó cho serialization hay CPU chỉ vì chưa có span database. Cần thêm bằng chứng: custom span có mục đích, profiler hoặc dữ liệu runtime phù hợp.

### 7.3. Đồng hồ và ranh giới phía client/server

Một client span và server span của cùng lời gọi có thể có duration khác vì ranh giới đo khác, mạng và các phần chờ ở phía gọi. Đồng hồ giữa tiến trình cũng cần đủ tin cậy để đọc timeline.

Không lấy chênh lệch đơn giản làm một con số mạng chính xác nếu chưa hiểu điểm đo và instrumentation.

## 8. Những giả thuyết thường cần kiểm tra

### 8.1. Phụ thuộc chậm

Quan sát: lời gọi dependency chiếm phần lớn đường chặn hoàn thành.

Kiểm tra thêm:

- Có nhiều traces cùng mẫu hay chỉ một trường hợp?
- Phía dependency có latency/lỗi/tài nguyên tương ứng không?
- Lời gọi có gồm chờ kết nối hoặc retry theo instrumentation không?
- Region/tuyến gọi hoặc payload class có khác không?

Client span dài là bằng chứng phạm vi lời gọi chậm, chưa đủ kết luận mã server dependency là nguyên nhân duy nhất.

### 8.2. Chờ connection pool hoặc worker pool

Một request có thể chờ trước khi lời gọi thực sự được gửi. Nếu instrumentation không bao phủ phần chờ, dependency metrics có thể bình thường trong khi request vẫn chậm.

Xem pool/queue metrics được hỗ trợ, thread/runtime state, logs hoặc custom span tại ranh giới cần thiết. Tăng pool không tự là cách sửa đúng: nguồn phía sau có thể không chịu nổi concurrency lớn hơn.

### 8.3. Retry nối tiếp

Nhiều lần thử có thể kéo dài tổng latency dù một số request cuối cùng thành công. Log lỗi trung gian và child span lỗi phải được đọc cùng outcome cuối.

Kiểm tra số lần thử, timeout, khoảng chờ giữa các lần và mức tải bổ sung. Đừng chỉ giảm timeout để biểu đồ bớt dài nếu nó làm tỷ lệ thất bại tăng ngoài mục tiêu.

### 8.4. N+1 hoặc nhiều lời gọi nhỏ

Một endpoint có thể tạo nhiều query/lời gọi ngắn nhưng nối tiếp. Không có một span đơn lẻ rất dài, song tổng đường thực thi vẫn lớn.

So số lượng thao tác theo quy mô request; kiểm tra loại query, logic lặp và nguồn có thể batch/cache. Số span lớn cũng cần xác nhận không phải instrumentation trùng.

### 8.5. CPU, allocation hoặc GC

Nếu trace có đoạn xử lý nội bộ dài và metrics runtime phù hợp, profiler có thể giúp tìm stack dùng CPU/allocation theo khả năng hỗ trợ.

CPU profile không tự mô tả mọi thời gian chờ. GC metrics và pauses cần cùng thời gian, scope và workload. Một biểu đồ heap tăng chưa tự chứng minh memory leak gây chậm.

### 8.6. Cold start, warm-up hoặc cache

Nhóm vừa triển khai có thể khác nhóm đã chạy lâu. Kiểm tra tuổi tiến trình, cache miss, tạo kết nối và traffic phân phối.

Đừng bỏ qua hoàn toàn nếu hiện tượng ảnh hưởng người dùng, nhưng tách nó khỏi kết luận rằng steady-state logic mới chậm hơn.

## 9. Đối chiếu với logs và tài nguyên

### Logs

Từ trace, dùng tương quan hợp lệ khi có để đọc timeout, retry, error type và kết quả nghiệp vụ. Request ID không tự là trace ID; fields và định dạng phải được nhận diện đúng.

Không thu toàn body hoặc token chỉ để giải thích latency. Nhóm payload, kích thước được phép hoặc các trường phân loại có thể đủ cho câu hỏi.

### Host/container

Xem đúng tài nguyên và vòng đời tại thời điểm request. Host có nhiều workload; CPU host không tự là CPU của riêng service.

Throttling, restart, giới hạn bộ nhớ hoặc I/O có thể cung cấp thêm bằng chứng, nhưng phải cùng phạm vi và thời gian. Không ép log/span gắn với host collector chỉ vì thiếu nguồn.

### Profiles

Chọn đúng service/version và khoảng. Profile cả tiến trình trong một khoảng không tự là profile riêng của request chậm, trừ khi khả năng liên kết tương ứng được hỗ trợ và đã xác nhận.

### Sự kiện thay đổi

Deploy/config/scale gần thời điểm latency tăng tạo giả thuyết. Cần thêm cơ chế và phạm vi, không dùng trùng thời gian như bằng chứng nhân quả duy nhất.

## 10. Xếp ưu tiên hành động bằng tác động

Có thể ghi cho mỗi resource:

| Tiêu chí | Ý nghĩa |
| --- | --- |
| Mức vi phạm mục tiêu | Khoảng cách với yêu cầu phục vụ của endpoint |
| Quy mô | Traffic, số request bị ảnh hưởng hoặc lỗi theo nguồn phù hợp |
| Phần đuôi | p95/p99 cùng số mẫu và tính ổn định |
| Tính quan trọng | Vai trò hành trình và trách nhiệm vận hành |
| Bằng chứng cơ chế | Có giả thuyết đã được kiểm tra đến đâu? |
| Khả năng giảm tác động | Hành động nào có phạm vi và cách kiểm chứng? |

Không cần gộp thành một điểm số tùy ý nếu chưa có cách giải thích. Bảng giúp thảo luận rõ vì sao chọn checkout trước report hoặc ngược lại.

Một endpoint chậm nhưng ít request vẫn có thể quan trọng. Một endpoint nhanh hơn nhưng rất nhiều lỗi cũng có thể cần ưu tiên hơn bài toán latency.

## 11. Kiểm chứng một thay đổi

Sau khi có giả thuyết và hành động được phép:

1. Ghi mốc thay đổi, version/cấu hình và phạm vi.
2. Giữ query cùng resource/operation, đơn vị và cửa sổ tương đương.
3. Xác nhận traffic và loại request đủ để so sánh.
4. Xem latency, lỗi và kết quả phục vụ cùng nhau.
5. Mở traces mới để kiểm tra thao tác nghi ngờ đã thay đổi chưa.
6. Đối chiếu tài nguyên/pool/dependency nếu chúng thuộc giả thuyết.
7. Ghi tác động phụ hoặc giới hạn.

Latencies giảm khi traffic đã dừng không chứng minh cải thiện. Một timeout rút ngắn có thể giảm thời lượng request nhưng tăng lỗi; cần đánh giá cả hai.

Một cache mới có thể làm request nhanh hơn nhưng thay tính mới của dữ liệu. Đó là đánh đổi của hệ thống cần được quyết định theo mục tiêu, không chỉ đồ thị latency.

## 12. Ví dụ kết luận có bằng chứng

Cách ghi quá rộng:

```text
Checkout chậm vì payment.
```

Cách ghi có thể đánh giá:

```text
Trong khoảng điều tra, p95 checkout tăng cùng traffic gần mức baseline.
Các traces đại diện của version mới có hai attempt payment nối tiếp;
logs tương quan ghi nhận timeout lần đầu rồi retry. Nhóm version cũ
không có cùng tỷ lệ retry trong tập quan sát. Sau khi khôi phục cấu hình
đã kiểm chứng, retry và latency giảm trong điều kiện traffic tương đương.
Tập trace chi tiết chịu chính sách lựa chọn dữ liệu nên quy mô ảnh hưởng
được đánh giá bằng nguồn thống kê APM phù hợp.
```

Ví dụ không tuyên bố mọi request có cùng nguyên nhân và không dùng số trace giữ lại làm tổng traffic.

## 13. Chất lượng instrumentation cần xem lại khi nào?

Những dấu hiệu:

- Resource tách theo ID riêng hoặc gộp quá rộng.
- Service/env/version không nhất quán.
- Parent spans đứt giữa các service.
- Thời gian nội bộ lớn nhưng không có điểm đo cần thiết.
- Không phân biệt retry attempt với kết quả cuối.
- Tags có cardinality cao mà không giúp quyết định.
- Dữ liệu lỗi cần thiết chỉ có trong message không được nhận diện.

Bổ sung instrumentation theo câu hỏi còn thiếu. Không tạo mọi span/tag có thể để bù một giả thuyết chưa được xác định.

Kiểm tra overhead và dữ liệu cần bảo vệ khi mở rộng. Thay tracer/schema có thể đổi thống kê, nên ghi mốc cùng các đối tượng phụ thuộc.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn p95 cao nhất mà bỏ mục tiêu/baseline | Ưu tiên sai phạm vi | So tác động, traffic và yêu cầu endpoint |
| Nhìn một trace chậm rồi khái quát mọi request | Kết luận vượt tập dữ liệu | Chọn nhiều trường hợp và nguồn thống kê phù hợp |
| Cộng mọi child duration | Đếm trùng và sai đường chặn | Đọc lồng nhau/song song |
| Khoảng không có span được coi là CPU | Bỏ nguồn chờ hoặc thiếu instrumentation | Dùng tín hiệu bổ sung theo giả thuyết |
| Client span dài được coi là server chắc chắn chậm | Bỏ qua pool, mạng và retry | Kiểm tra ranh giới đo và phía dependency |
| Chỉ xem success latency | Che timeout/lỗi chậm | Đọc outcome và giới hạn tập dữ liệu |
| Trung bình p95 từng host/phút | Percentile tổng sai | Dữ liệu phân bố cùng phép gộp đúng |
| So version không cùng loại traffic | Nhầm composition với regression | Phân nhóm có nghĩa và ghi giới hạn |
| Sau sửa chỉ xem latency | Bỏ tác động lên lỗi/kết quả | Xác nhận nhiều tín hiệu cùng mục tiêu |

## 15. Bài thực hành phân tích một endpoint chậm

Trong môi trường lab hoặc dữ liệu được phép:

1. Chọn service/env và một resource có route chuẩn hóa.
2. Ghi latency, traffic, lỗi, baseline và mục tiêu liên quan.
3. Xác định nguồn thống kê cùng giới hạn của nó.
4. So một chiều version/region/outcome có ý nghĩa khi dữ liệu hỗ trợ.
5. Mở trace chậm và trace bình thường tương đương.
6. Vẽ timeline chính, chỉ ra lồng nhau/song song và đoạn chưa giải thích.
7. Chọn tối đa vài giả thuyết có thể kiểm tra, nêu bằng chứng cần thêm.
8. Dùng logs, dependency/runtime metrics hoặc profile phù hợp để thu hẹp.
9. Mô tả phép kiểm chứng sau thay đổi mà vẫn xem traffic và lỗi.
10. Viết kết luận gồm phạm vi, cơ chế được ủng hộ cùng giới hạn còn lại.

Bài học hoàn tất khi người học đi từ resource chậm đến một giả thuyết có bằng chứng và cách xác nhận kết quả. Datadog APM giúp nối mức ảnh hưởng với đường thực thi, còn việc đọc đúng phạm vi, số mẫu, timeline và kết quả phục vụ giữ cuộc điều tra tránh những kết luận chỉ dựa trên một con số latency.