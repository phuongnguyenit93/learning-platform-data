# Đối chiếu các trace đại diện trước và sau thay đổi của ứng dụng

Khi triển khai phiên bản ứng dụng mới, trace giúp xác định thay đổi đã ảnh hưởng đến đường đi của request như thế nào. Bằng cách so sánh các trace đại diện trước và sau thay đổi, đội vận hành có thể nhận ra span mới xuất hiện, lời gọi downstream tăng hoặc giảm, thời gian chờ database thay đổi, lỗi phát sinh và sự khác biệt trong quan hệ giữa các dịch vụ. Việc đối chiếu có giá trị nhất khi hai trace mô tả cùng một loại thao tác, cùng điều kiện tải và có đủ ngữ cảnh về phiên bản ứng dụng.

Trong Jaeger v2, ứng dụng gửi span qua OpenTelemetry/OTLP, Collector pipeline xử lý rồi ghi vào storage; Jaeger Query cung cấp các trace để phân tích. Jaeger UI giúp tìm và mở từng trace, nhưng người phân tích vẫn cần chọn mẫu so sánh có kiểm soát. Một trace trước thay đổi và một trace sau thay đổi có thời lượng khác nhau chưa đủ chứng minh phiên bản mới nhanh hơn hoặc chậm hơn. Cần đối chiếu service, operation, dữ liệu đầu vào, tải, sampling, cấu trúc span và các dependency liên quan.

## 1. Mục tiêu và phạm vi của phép so sánh

Trước khi mở trace, xác định câu hỏi cần trả lời. Ví dụ:

- Thay đổi cache có giảm số lần gọi database và thời gian chờ database không?
- Thay đổi cách gọi API có làm giảm số span client hoặc số lần retry không?
- Một refactor có tạo thêm lời gọi dịch vụ hoặc kéo dài critical path không?
- Phiên bản mới có làm tăng lỗi, timeout hoặc span mang trạng thái ERROR không?
- Một thay đổi cấu hình có làm thay đổi sampling, propagation hoặc mức độ đầy đủ của trace không?

Mỗi câu hỏi cần một đơn vị so sánh rõ ràng, thường là cùng service và operation. Nếu thay đổi chỉ tác động tới `POST /orders`, không nên lấy trace `GET /health` làm mẫu đối chiếu. Nếu thay đổi chỉ được bật cho một tenant hoặc một loại request, phải chọn trace có cùng nhóm điều kiện đó.

Một phép so sánh tốt tách ba lớp:

1. **Hành vi ứng dụng:** span nào được tạo, thứ tự gọi, số lần gọi, status và thuộc tính.
2. **Hiệu năng:** thời lượng end-to-end, thời lượng từng span, thời gian chờ và mức độ song song.
3. **Độ tin cậy của dữ liệu:** sampling, span bị thiếu, Resource attributes và sự khác biệt trong instrumentation.

Jaeger hiển thị dữ liệu trace đã được gửi và lưu thành công. Nếu phiên bản mới thay đổi sampling hoặc instrumentation, tập trace nhìn thấy có thể khác ngay cả khi hành vi ứng dụng không đổi. Vì vậy, phải kiểm tra độ tin cậy của dữ liệu trước khi diễn giải kết quả.

## 2. Chuẩn bị nhãn phiên bản để phân biệt trace

Cách đơn giản nhất để phân biệt trace trước và sau rollout là gắn phiên bản vào Resource attributes. Các thuộc tính thường dùng gồm:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `service.name` | `checkout` | Nhận diện dịch vụ |
| `service.version` | `2.7.0` hoặc `2.8.0` | Phân biệt phiên bản ứng dụng |
| `deployment.environment.name` | `staging`, `production` | Phân biệt môi trường |
| `service.namespace` | `commerce` | Nhóm dịch vụ theo miền |
| `k8s.namespace.name` | `commerce-prod` | Xác định namespace Kubernetes |
| `k8s.pod.name` | `checkout-7d9c...` | Hỗ trợ khoanh vùng instance |

`service.name` nên giữ ổn định giữa các phiên bản của cùng dịch vụ; dùng `service.version` để biểu diễn phiên bản phát hành. Nếu đổi `service.name` mỗi lần rollout, danh sách service và biểu đồ quan hệ có thể bị chia thành nhiều service logic, khiến việc so sánh khó khăn.

Ví dụ thiết lập Resource attributes trong ứng dụng dùng OpenTelemetry:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.version=2.8.0,deployment.environment.name=production,service.namespace=commerce
```

Trong Kubernetes, giá trị phiên bản có thể được truyền từ image tag hoặc metadata của bản phát hành. Hãy bảo đảm mọi replica của cùng một rollout báo cùng `service.version`. Nếu một Deployment chạy đồng thời hai phiên bản trong quá trình rolling update, trace sẽ mang version của đúng pod đã xử lý request.

Không nên dùng `service.version` làm nhãn thay thế cho danh tính đã xác thực. Resource attributes là dữ liệu telemetry do ứng dụng hoặc Collector cung cấp; chúng hỗ trợ phân tích nhưng không phải cơ chế phân quyền. Nếu gateway cần tin cậy phiên bản để định tuyến hoặc kiểm soát truy cập, cần xác minh nguồn metadata theo thiết kế bảo mật.

## 3. Chọn trace đại diện trước và sau thay đổi

Trace đại diện cần phản ánh cùng một loại request và có ngữ cảnh tương đương. Không nhất thiết phải chọn trace nhanh nhất hoặc chậm nhất. Một trace cực đoan có thể do dữ liệu đầu vào đặc biệt, cache miss, retry hoặc sự cố tạm thời.

Nên chọn nhiều nhóm mẫu:

- **Trace gần median:** phản ánh hành vi phổ biến của nhóm request.
- **Trace gần p95 hoặc vùng đuôi chậm:** cho thấy thay đổi ảnh hưởng đến request chậm như thế nào.
- **Trace lỗi:** nếu mục tiêu thay đổi liên quan đến độ tin cậy hoặc xử lý exception.
- **Trace có cùng điều kiện nghiệp vụ:** cùng route, loại thao tác, nhóm dữ liệu hoặc dependency.

Ví dụ một bộ mẫu:

| Nhóm | Trước thay đổi | Sau thay đổi | Mục đích |
|---|---|---|---|
| Request thông thường | Trace gần median của version 2.7.0 | Trace gần median của version 2.8.0 | So sánh hành vi điển hình |
| Request chậm | Trace gần p95 của version 2.7.0 | Trace gần p95 của version 2.8.0 | So sánh đuôi latency |
| Request lỗi | Trace có lỗi tương ứng ở version 2.7.0 | Trace lỗi cùng loại ở version 2.8.0 | So sánh xử lý lỗi |
| Request có cache miss | Trace có điều kiện cache miss trước rollout | Trace cùng điều kiện sau rollout | Đánh giá thay đổi cache |

Nếu chỉ có một trace cho mỗi phiên bản, kết quả chỉ là một trường hợp minh họa. Hãy xem thêm nhiều trace và metrics tổng hợp để tránh nhầm biến động ngẫu nhiên với ảnh hưởng của code.

### Điều kiện ghép cặp

Khi chọn hai trace, kiểm tra:

- Cùng `service.name` và operation.
- Cùng môi trường triển khai.
- Cùng loại request hoặc nhóm dữ liệu đầu vào.
- Cùng trạng thái cache nếu cache ảnh hưởng lớn tới đường đi.
- Cùng nhóm dependency và cấu hình liên quan.
- Không có khác biệt rõ rệt về tải, retry hoặc sự cố hạ tầng.
- Có đủ span ở các bước cần so sánh.

Nếu không thể tìm hai trace có cùng điều kiện, ghi rõ khác biệt đó trong kết quả phân tích. Không cố ghép hai request khác bản chất chỉ để tạo một cặp so sánh.

## 4. Tìm trace của hai phiên bản trong Jaeger UI

Một quy trình tìm kiếm điển hình:

1. Chọn đúng service, ví dụ `checkout`.
2. Chọn operation cần kiểm tra, chẳng hạn `POST /orders`.
3. Đặt khoảng thời gian trước rollout và tìm trace của version cũ.
4. Mở trace detail, ghi lại trace ID, version, duration và các span quan trọng.
5. Chuyển sang khoảng thời gian sau rollout, giữ nguyên service và operation.
6. Lọc hoặc kiểm tra Resource attribute `service.version` để chọn trace version mới.
7. Chọn trace có điều kiện tương đương với mẫu trước thay đổi.
8. Mở hai trace ở hai tab hoặc ghi lại thông tin cần đối chiếu.

Khả năng tìm kiếm trực tiếp theo Resource attribute tùy thuộc phiên bản Jaeger UI, Query API và storage backend. Một thuộc tính có thể hiển thị trong trace detail nhưng không được backend hỗ trợ làm điều kiện tìm kiếm. Nếu không lọc được theo `service.version`, hãy mở trace và kiểm tra Resource, hoặc dùng nhãn/điều kiện mà backend hiện tại hỗ trợ.

Giữ nguyên các điều kiện tìm kiếm khi so sánh hai giai đoạn. Nếu trace trước được tìm trong 10 phút còn trace sau được tìm trong 2 giờ, tập mẫu có thể khác về tải và thời điểm. Cần ghi lại lookback, operation, tag filter, duration filter và giới hạn số kết quả.

Nếu rolling update khiến hai phiên bản cùng hoạt động trong một khoảng thời gian, có thể tìm hai nhóm version trong cùng cửa sổ thời gian. Cách này giúp giảm khác biệt do tải theo giờ, nhưng vẫn phải kiểm tra request mix và việc phân phối traffic giữa các replica.

## 5. So sánh tổng thời lượng và critical path

Bắt đầu bằng Duration của root/server span hoặc trace tổng thể. Duration phản ánh thời gian end-to-end trong trace; không cộng duration của mọi span vì các span con có thể chạy song song hoặc lồng nhau.

Sau đó xác định critical path: chuỗi thao tác và thời gian chờ chi phối lúc request hoàn tất. Trong waterfall, span kéo dài nhất không phải lúc nào cũng là nguyên nhân duy nhất; một span con có thể chạy song song với nhánh khác và không nằm trên đường quyết định thời điểm kết thúc request.

Ví dụ:

| Chỉ số | Trước 2.7.0 | Sau 2.8.0 | Nhận xét |
|---|---:|---:|---|
| Root span duration | 920 ms | 610 ms | Tổng thời gian giảm |
| Database span | 420 ms | 180 ms | Có thể liên quan đến tối ưu truy vấn |
| Payment client span | 260 ms | 250 ms | Gần như không đổi |
| Số lần gọi inventory | 3 | 1 | Có thể đã loại bỏ lời gọi dư |
| Retry count | 1 | 0 | Cần xác nhận bằng thuộc tính hoặc log |

Số liệu trên chỉ minh họa cách ghi nhận. Khi phân tích thực tế, hãy lấy duration và thuộc tính từ trace cụ thể, đồng thời xem nhiều mẫu. Nếu root span giảm nhưng database span không đổi, thay đổi có thể nằm ở logic trước hoặc sau database. Nếu một span giảm nhưng request tổng thể không đổi, có thể nhánh đó chạy song song và không nằm trên critical path.

Không suy ra hiệu năng tổng thể từ một cặp trace. Dùng trace để hiểu cơ chế, rồi dùng histogram hoặc metrics latency để kiểm tra thay đổi trên lượng request lớn hơn. Các percentile p50, p95 và p99 giúp đánh giá phân bố trước/sau khi điều kiện tải và cách đo tương đương.

## 6. So sánh cây span và thứ tự gọi dependency

Mở trace detail và so sánh cây span theo từng tầng:

- Root/server span: request được nhận và hoàn tất.
- Span nội bộ: các bước xử lý nghiệp vụ hoặc tính toán.
- Client span: lời gọi HTTP, RPC, database hoặc messaging.
- Span server ở downstream: xử lý request tương ứng tại dịch vụ được gọi.
- Events và links: exception, retry, message hoặc quan hệ bất đồng bộ.

Một bảng đối chiếu hữu ích:

| Câu hỏi | Trace trước | Trace sau |
|---|---|---|
| Có span mới hoặc bị mất không? | Ghi tên và lý do dự kiến | Ghi tên và lý do dự kiến |
| Số lần gọi dependency | Số span client tương ứng | Số span client tương ứng |
| Thứ tự gọi | Tuần tự hay song song | Tuần tự hay song song |
| Có retry không? | Số lần và dấu hiệu | Số lần và dấu hiệu |
| Có exception/status ERROR không? | Span và event liên quan | Span và event liên quan |
| Quan hệ cha-con | Parent span ID và trace ID | Parent span ID và trace ID |

Nếu version mới thay một lời gọi đồng bộ bằng xử lý bất đồng bộ, cây span có thể thay đổi đáng kể. Một span mới không nhất thiết là regression; nó có thể phản ánh instrumentation chi tiết hơn. Hãy phân biệt thay đổi trong hành vi ứng dụng với thay đổi trong mức độ instrument.

Nếu một nhánh span biến mất, kiểm tra liệu code đã bỏ lời gọi đó, instrumentation đã thay đổi, context propagation bị mất hay sampling/filter loại dữ liệu. Không kết luận rằng ứng dụng không còn gọi dependency chỉ vì trace không hiển thị span tương ứng.

## 7. So sánh thuộc tính, trạng thái và lỗi

Span attributes giúp hiểu request cụ thể: HTTP method, route, response status, database operation, retry count, cache hit/miss hoặc loại nghiệp vụ. Khi so sánh trước/sau, chọn một tập thuộc tính có ý nghĩa và kiểm tra cả tên, kiểu dữ liệu lẫn giá trị.

Ví dụ:

| Thuộc tính | Trước thay đổi | Sau thay đổi | Câu hỏi |
|---|---|---|---|
| `http.response.status_code` | `200` | `200` | Kết quả HTTP có giữ nguyên? |
| `app.cache.result` | `miss` | `hit` | Cache có hoạt động theo dự kiến? |
| `app.retry.count` | `1` | `0` | Có giảm retry? |
| `db.operation.name` | `SELECT` | `SELECT` | Có thay đổi loại truy vấn? |
| `error.type` | Không có | `TimeoutError` | Có lỗi mới xuất hiện? |

Các tên `app.*` trong bảng là thuộc tính tùy chỉnh minh họa; ứng dụng phải instrument chúng một cách nhất quán. Không phải mọi phiên bản Jaeger hoặc storage đều hỗ trợ tìm kiếm mọi thuộc tính. Có thể cần mở span để xem chi tiết.

Kiểm tra span status và exception events. Một span có status ERROR có thể chỉ ra lỗi ở thao tác cụ thể; root span có thể vẫn thành công nếu ứng dụng xử lý lỗi và trả response hợp lệ. Ngược lại, response HTTP 200 không đảm bảo mọi downstream operation đều thành công theo nghiệp vụ. Cần đọc cả status, exception event và thuộc tính nghiệp vụ phù hợp.

Không đưa token, cookie, mật khẩu hoặc dữ liệu cá nhân vào bảng so sánh. Khi chia sẻ trace ID hoặc ảnh chụp trace detail, tuân thủ chính sách truy cập và loại bỏ dữ liệu nhạy cảm.

## 8. Nhận diện khác biệt do sampling và instrumentation

Hai tập trace trước và sau chỉ có thể so sánh nếu biết cách dữ liệu được thu thập. Một thay đổi có thể đồng thời thay đổi SDK, sampler hoặc Collector pipeline. Khi đó, số lượng trace và cấu trúc span có thể thay đổi vì cách quan sát, không chỉ vì code nghiệp vụ.

Các điểm cần kiểm tra:

- Head sampling ở SDK có cùng tỷ lệ và cùng loại sampler không?
- Tail sampling ở Collector có cùng policy, `decision_wait` và giới hạn không?
- Có filter processor mới loại bỏ một nhóm span hoặc thuộc tính không?
- Java Agent hoặc SDK instrumentation có được nâng cấp không?
- Propagator có thay đổi khiến một số dịch vụ tạo trace mới thay vì nối vào trace hiện tại không?
- Storage hoặc Query có thay đổi giới hạn kết quả và khả năng index không?

Nếu phiên bản mới giữ nhiều trace lỗi hơn do tail sampling policy, tỷ lệ trace lỗi trong UI có thể tăng dù tỷ lệ lỗi thực tế không đổi. Nếu SDK giảm head sampling, số trace nhìn thấy có thể giảm. Vì vậy, so sánh số trace trong UI không thay thế cho metrics request count, error rate và latency.

Khi thay đổi instrumentation, ghi nhận phiên bản agent/SDK và cấu hình exporter như một phần của rollout. Nếu có thể, tách thay đổi code và thay đổi sampling thành các đợt riêng để biết nguyên nhân của khác biệt.

## 9. Ví dụ: đánh giá thay đổi tối ưu cache

Giả sử phiên bản `2.8.0` thay đổi logic cache của dịch vụ checkout. Mục tiêu là giảm số lần truy vấn database trong request tạo đơn hàng.

Trước rollout, trace đại diện có các span:

```text
checkout POST /orders       920 ms
├── validate-order           40 ms
├── cache lookup             15 ms  (miss)
├── database SELECT         420 ms
├── payment request         260 ms
└── inventory request       180 ms
```

Sau rollout, trace tương đương có dạng:

```text
checkout POST /orders       610 ms
├── validate-order           38 ms
├── cache lookup              8 ms  (hit)
├── payment request         250 ms
└── inventory request       175 ms
```

Trong ví dụ, nhánh database SELECT không còn xuất hiện ở trace sau vì cache hit. Tuy nhiên, một trace không đủ chứng minh mọi request đều có cache hit. Cần chọn nhiều trace có cùng loại request, kiểm tra thuộc tính cache, rồi đối chiếu tỷ lệ cache hit và database latency bằng metrics.

Kết luận hợp lý ở cấp trace là: với request mẫu này, đường đi sau thay đổi không có span database SELECT, cache ghi nhận hit và root duration thấp hơn. Kết luận về toàn hệ thống cần thêm bằng chứng từ nhiều trace và metrics trước/sau trong điều kiện tải tương đương.

Nếu sau rollout xuất hiện trace chậm hơn, hãy xem nhóm cache miss, cold start, invalidation hoặc lock contention. Một thay đổi cache có thể cải thiện request thường nhưng làm tăng độ trễ ở một nhóm request khác. Phân tích cả median và đuôi chậm để không bỏ qua regression theo trường hợp.

## 10. Lập bảng kết quả và phân biệt bằng chứng với giả thuyết

Sau khi mở các trace đại diện, ghi lại kết quả trong một bảng thống nhất:

| Hạng mục | Trước thay đổi | Sau thay đổi | Mức độ kết luận |
|---|---|---|---|
| Service/version | `checkout / 2.7.0` | `checkout / 2.8.0` | Metadata quan sát được |
| Operation | `POST /orders` | `POST /orders` | Cùng thao tác |
| Root duration | 920 ms | 610 ms | Quan sát trên mẫu |
| Database calls | 1 span | 0 span | Cần xác nhận bằng cache/metrics |
| Retry | 1 | 0 | Quan sát nếu thuộc tính được instrument |
| Error status | Không | Không | Chỉ trên trace mẫu |
| Sampling/config | Ghi rõ policy | Ghi rõ policy | Điều kiện so sánh |

Tách ba loại thông tin:

- **Quan sát:** dữ liệu đọc trực tiếp từ trace, như duration, span name, status hoặc attribute.
- **Giả thuyết:** giải thích có thể có, như cache hit giúp loại bỏ truy vấn database.
- **Xác nhận:** bằng chứng bổ sung từ metrics, logs, profile, database hoặc thử nghiệm tải.

Không viết “phiên bản mới nhanh hơn 34%” chỉ dựa trên một cặp trace. Có thể nói “trace mẫu giảm từ 920 ms xuống 610 ms”, sau đó nêu rõ cần kiểm tra phân bố latency trên nhiều request. Nếu có số liệu tổng hợp, ghi rõ khoảng thời gian, số request, percentile và điều kiện tải.

## 11. Chẩn đoán khi không thể đối chiếu hai trace

| Vấn đề | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm được trace của version mới | Resource version thiếu, sai service hoặc rollout chưa phát request | Kiểm tra Resource attributes và thời gian rollout |
| Trace ID khác nhau giữa hai dịch vụ | Context propagation bị mất hoặc format thay đổi | Kiểm tra `traceparent`, B3 và propagator |
| Cây span khác nhiều dù code ít thay đổi | SDK/agent instrumentation thay đổi hoặc span bị filter | So sánh phiên bản instrumentation và pipeline |
| Version mới có ít trace hơn | Head sampling, tail sampling hoặc traffic giảm | Kiểm tra sampling config và metrics request count |
| Duration chênh lệch mạnh | Request input, cache state, tải hoặc dependency khác nhau | Ghép mẫu theo điều kiện và đối chiếu metrics |
| Span downstream bị thiếu | Downstream chưa instrument, sampling hoặc export lỗi | Kiểm tra Collector, propagation và storage |
| Thuộc tính không thể tìm kiếm | Storage không index trường hoặc kiểu dữ liệu thay đổi | Mở trace detail và xác minh khả năng query |
| Trace mới có service name khác | `service.name` bị đổi theo phiên bản hoặc cấu hình | Chuẩn hóa service name, dùng `service.version` để phân biệt |

Nếu không thể tìm hai trace tương đương, ghi rõ lý do và chọn một phương pháp so sánh khác, chẳng hạn nhóm trace theo operation và version trong cùng cửa sổ thời gian. Không ép ghép cặp bằng cách bỏ qua khác biệt về request hoặc tải.

## 12. Quy trình đối chiếu trong một lần rollout

Một quy trình thực hành có thể áp dụng cho mỗi lần phát hành:

1. **Trước rollout:** xác nhận `service.name`, `service.version`, environment và sampling policy được ghi trong trace.
2. **Chọn baseline:** tìm trace của operation quan trọng ở phiên bản hiện tại; lưu trace ID và điều kiện tìm kiếm.
3. **Triển khai phiên bản mới:** ghi nhận thời điểm rollout, image/version và phạm vi traffic.
4. **Chờ dữ liệu ổn định:** bảo đảm phiên bản mới đã xử lý đủ request đại diện, không chọn trace trong lúc pod liên tục restart.
5. **Chọn candidate:** tìm trace cùng service/operation và điều kiện tương đương ở phiên bản mới.
6. **So sánh root span:** ghi Duration, status và thời gian end-to-end.
7. **So sánh span tree:** xác định span mới/mất, số lần gọi, thứ tự, song song, retry và dependency.
8. **So sánh attributes/events:** kiểm tra cache, response code, exception và metadata.
9. **Đối chiếu metrics/logs:** xác nhận thay đổi trên tập request lớn hơn và loại trừ biến động hạ tầng.
10. **Đưa ra quyết định:** tiếp tục rollout, theo dõi thêm hoặc rollback theo tiêu chí đã định trước.

Nếu rollout theo canary, có thể so sánh trace của canary và stable trong cùng khoảng thời gian. Tuy nhiên, phải kiểm tra traffic routing và điều kiện đầu vào có tương đương. Canary có thể nhận một nhóm request khác với stable do cấu hình định tuyến hoặc feature flag.

Đặt tiêu chí đánh giá trước khi triển khai, ví dụ p95 latency không tăng quá ngưỡng, error rate không tăng và số lần gọi database không tăng ngoài dự kiến. Trace giúp giải thích cơ chế bên dưới các chỉ số; metrics mới là cơ sở phù hợp hơn để đánh giá xu hướng trên toàn bộ traffic.

## 13. Checklist trước khi kết luận thay đổi ứng dụng

- Hai trace cùng service, operation và môi trường.
- Có `service.version` để phân biệt bản phát hành.
- Điều kiện request, cache, dữ liệu đầu vào và dependency tương đương.
- Khoảng thời gian và bộ lọc tìm kiếm được ghi lại.
- Sampling policy và instrumentation không thay đổi ngoài phạm vi đã biết.
- Root duration được so sánh riêng với duration của span con.
- Span tree, số lần gọi, thứ tự và critical path đã được xem xét.
- Status, exception, retry và các thuộc tính quan trọng đã được đối chiếu.
- Trace bị thiếu được kiểm tra về propagation, sampling và export.
- Kết luận tách rõ quan sát, giả thuyết và bằng chứng xác nhận.
- Metrics/logs được dùng để kiểm tra kết quả trên lượng request đủ lớn.
- Có tiêu chí tiếp tục rollout hoặc rollback được xác định trước.

Đối chiếu trace trước và sau thay đổi giúp giải thích ứng dụng đã thay đổi đường đi của request, thời gian chờ và quan hệ dependency ra sao. Chọn các trace tương đương, phân biệt phiên bản bằng Resource attributes, đọc root span cùng cây span và kiểm tra sampling sẽ làm cho phép so sánh đáng tin cậy hơn. Jaeger v2 cung cấp góc nhìn chi tiết ở cấp request; kết hợp góc nhìn này với metrics và logs giúp đánh giá tác động của bản phát hành trên toàn hệ thống.
