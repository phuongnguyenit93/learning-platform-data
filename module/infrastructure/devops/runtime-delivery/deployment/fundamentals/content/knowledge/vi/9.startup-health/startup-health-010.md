# Quan sát lỗi chỉ xuất hiện sau khi ứng dụng bắt đầu nhận lưu lượng

Một ứng dụng có thể khởi động thành công, vượt qua health check và báo trạng thái sẵn sàng, nhưng vẫn phát sinh lỗi ngay khi bắt đầu nhận yêu cầu thực tế. Một số request bị timeout, độ trễ tăng, connection pool cạn, cache miss tăng đột biến hoặc một luồng nghiệp vụ trả kết quả sai. Những lỗi này thường không xuất hiện khi chỉ kiểm tra tiến trình hoặc gọi một endpoint health đơn giản.

Nguyên nhân là **khởi động thành công không đồng nghĩa với khả năng phục vụ ổn định dưới tải thực tế**. Trong lúc khởi động, ứng dụng có thể chưa thực hiện đầy đủ các nhánh xử lý, chưa tạo đủ kết nối, chưa làm nóng cache, chưa gặp tranh chấp đồng thời hoặc chưa chạm tới giới hạn tài nguyên. Khi lưu lượng đi vào, các điều kiện này mới bộc lộ.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc quan sát lỗi sau khi bắt đầu nhận traffic là một phần quan trọng của xác minh sau triển khai. Nhóm cần theo dõi phiên bản mới trong điều kiện tải tăng dần, phân biệt lỗi do ứng dụng với lỗi do phụ thuộc, đặt tiêu chí dừng rollout và giữ khả năng thu hẹp lưu lượng hoặc khôi phục khi cần.

## 1. Vì sao health check đạt nhưng ứng dụng vẫn lỗi?

Health check thường xác nhận một tập điều kiện giới hạn. Ví dụ, liveness có thể chỉ xác nhận tiến trình còn phản hồi; readiness có thể kiểm tra ứng dụng đã hoàn tất khởi tạo và có thể nhận request. Các kiểm tra này rất cần thiết, nhưng không thể đại diện cho mọi luồng nghiệp vụ và mọi mức tải.

Một instance có thể trả HTTP 200 ở endpoint /health trong khi:

- Endpoint tạo đơn hàng timeout do database chậm.
- Request thanh toán thất bại vì credential hoặc endpoint bên ngoài không đúng.
- Một số route gọi dịch vụ phụ thuộc chưa được kiểm tra.
- Connection pool đã gần cạn khi nhiều request chạy đồng thời.
- Cache chưa được làm nóng nên độ trễ tăng mạnh.
- Một nhánh xử lý chỉ lỗi với payload lớn hoặc dữ liệu hiếm gặp.
- Worker nền không theo kịp tốc độ tạo thông điệp.
- Ứng dụng xử lý tốt một request thử nhưng lỗi khi nhiều request cùng cập nhật một bản ghi.

Cần phân biệt ba lớp xác minh:

| Lớp xác minh | Câu hỏi | Ví dụ |
|---|---|---|
| Startup | Tiến trình đã khởi tạo đủ để tiếp tục kiểm tra chưa? | Cấu hình được đọc, listener đã bind, module bắt buộc đã nạp |
| Readiness/health | Instance có thể nhận lưu lượng theo điều kiện được định nghĩa không? | Readiness endpoint trả trạng thái sẵn sàng, dependency bắt buộc có thể truy cập |
| Hành vi dưới traffic | Ứng dụng có xử lý đúng và ổn định các yêu cầu thực tế không? | Tỷ lệ lỗi, độ trễ, giao dịch thành công, backlog và tài nguyên nằm trong ngưỡng |

Health check là tín hiệu cần thiết để điều phối instance, còn quan sát traffic và kiểm thử nghiệp vụ mới cho biết phiên bản có đáp ứng yêu cầu vận hành hay không.

Không nên để liveness phụ thuộc vào mọi dịch vụ bên ngoài. Nếu database hoặc API của nhà cung cấp tạm thời chậm, liveness thất bại có thể khiến nền tảng liên tục khởi động lại các instance vốn vẫn có thể phục vụ một phần chức năng, làm sự cố lan rộng hơn. Readiness có thể phản ánh việc instance có đủ điều kiện nhận traffic cho luồng chính hay không; liveness nên tập trung vào việc tiến trình còn hoạt động và có thể tự phục hồi hay không.

## 2. Những nguyên nhân chỉ xuất hiện khi có lưu lượng

### 2.1. Tải đồng thời và giới hạn tài nguyên

Một ứng dụng có thể xử lý tốt từng request riêng lẻ nhưng suy giảm khi nhiều request chạy cùng lúc. Các giới hạn thường gặp gồm:

- Số kết nối database tối đa hoặc kích thước connection pool.
- Số worker, thread hoặc event-loop đang hoạt động.
- CPU và bộ nhớ của container.
- Giới hạn file descriptor hoặc socket.
- Giới hạn connection tới cache, broker hay API bên ngoài.
- Lock contention khi nhiều request cập nhật cùng tài nguyên.
- Hàng đợi nội bộ tăng nhanh hơn tốc độ xử lý.

Ví dụ, mỗi request cần một kết nối database trong khoảng 200 ms. Khi lưu lượng tăng, số request đồng thời vượt quá số kết nối trong pool. Các request mới phải chờ lấy connection, khiến độ trễ tăng và cuối cùng timeout. Endpoint health có thể vẫn phản hồi vì nó không cần database hoặc dùng một đường xử lý nhẹ hơn.

Cần quan sát cả số request đang xử lý, thời gian chờ connection, số kết nối đang dùng, số worker bận và mức sử dụng CPU/bộ nhớ. Chỉ nhìn CPU trung bình có thể bỏ qua tình trạng một pool hoặc một dependency đã bão hòa.

### 2.2. Cache lạnh và dữ liệu chưa được nạp

Sau khi instance mới khởi động, cache trong bộ nhớ thường rỗng. Request đầu tiên có thể phải truy vấn database, tải cấu hình hoặc gọi dịch vụ bên ngoài để lấy dữ liệu. Nếu nhiều request cùng lúc gây cache miss, hệ thống có thể tạo ra một đợt truy vấn lớn.

Các biểu hiện thường thấy:

- Độ trễ cao trong vài phút đầu rồi giảm dần.
- Tỷ lệ cache miss tăng sau mỗi lần rollout.
- Database có tải tăng dù số request không đổi.
- Một số key phổ biến tạo ra nhiều truy vấn trùng lặp.
- Request đầu tiên cho một nhóm dữ liệu chậm hơn đáng kể.

Biện pháp có thể gồm warm-up có kiểm soát, cache preloading, request coalescing hoặc giới hạn tốc độ nạp dữ liệu. Warm-up phải dùng request an toàn, tránh tạo giao dịch thật hoặc làm tăng tải đột biến lên dependency.

### 2.3. JIT, lazy initialization và tác vụ khởi tạo trễ

Một số runtime biên dịch mã trong lúc chạy (JIT), tải module theo nhu cầu hoặc khởi tạo client khi có request đầu tiên. Do đó, thời gian xử lý request đầu tiên có thể cao hơn bình thường.

Nếu một module chỉ được nạp khi người dùng gọi một route cụ thể, startup probe không phát hiện lỗi của module đó. Tương tự, một client tích hợp có thể chỉ tạo kết nối khi chức năng tương ứng được sử dụng lần đầu.

Nhóm nên xác định thành phần nào được khởi tạo lười, route nào cần được gọi để kích hoạt và liệu có thể kiểm tra trước khi mở traffic hay không. Không nên biến warm-up thành cách che giấu lỗi khởi tạo; nếu module không thể khởi tạo, hệ thống cần phát hiện và báo trạng thái rõ ràng.

### 2.4. Dữ liệu và nhánh nghiệp vụ chưa được kiểm tra

Smoke test thường dùng một payload nhỏ và dữ liệu đơn giản. Traffic thật có thể chứa:

- Bản ghi cũ hoặc dữ liệu không đầy đủ.
- Giá trị biên, chuỗi dài hoặc payload lớn.
- Tenant có cấu hình khác biệt.
- Người dùng có quyền khác nhau.
- Trạng thái nghiệp vụ hiếm gặp.
- Dữ liệu mới được tạo bởi phiên bản trước.

Một phiên bản mới có thể chạy tốt với dữ liệu thử nhưng lỗi khi gặp dữ liệu production. Cần kiểm tra tương thích schema, dữ liệu cũ, quyền truy cập và các trường hợp nghiệp vụ đại diện.

### 2.5. Tranh chấp đồng thời và race condition

Race condition xuất hiện khi kết quả phụ thuộc vào thứ tự thực thi của các thao tác đồng thời. Lỗi có thể không xuất hiện trong kiểm thử tuần tự nhưng xuất hiện khi nhiều request cùng đọc và cập nhật trạng thái.

Ví dụ, hai request cùng kiểm tra số lượng tồn kho trước khi trừ hàng. Nếu thao tác kiểm tra và cập nhật không được bảo vệ bằng transaction hoặc cơ chế đồng bộ phù hợp, hệ thống có thể bán vượt số lượng. Một health check đơn giản không thể phát hiện lỗi này.

Cần có kiểm thử concurrency cho luồng quan trọng, kiểm tra transaction boundary, tính idempotent và quy tắc khóa hoặc cập nhật nguyên tử.

### 2.6. Timeout, retry và giới hạn của dịch vụ phụ thuộc

Một dependency có thể phản hồi nhanh khi tải thấp nhưng chậm khi nhiều request cùng gọi. Retry không kiểm soát có thể nhân số request lên và làm sự cố lan rộng.

Các dấu hiệu:

- Timeout tăng theo tỷ lệ traffic.
- Số lần retry tăng mạnh.
- Circuit breaker liên tục mở.
- Connection pool bị chiếm bởi request đang chờ.
- Tỷ lệ lỗi tập trung ở một dependency cụ thể.

Cần đặt timeout theo ngân sách thời gian của luồng nghiệp vụ, giới hạn retry, dùng backoff và jitter, đồng thời bảo đảm thao tác có side effect có cơ chế idempotency trước khi retry.

## 3. Những tín hiệu cần theo dõi khi mở traffic

Không nên chỉ dựa vào một chỉ số duy nhất. Một nhóm quan sát tốt kết hợp tín hiệu về lưu lượng, lỗi, độ trễ, tài nguyên và kết quả nghiệp vụ.

### Golden signals

Bốn nhóm tín hiệu thường dùng:

- **Traffic:** số request hoặc giao dịch theo thời gian.
- **Errors:** tỷ lệ request lỗi, lỗi theo mã phản hồi và lỗi nghiệp vụ.
- **Latency:** độ trễ trung bình và các percentile như p50, p95, p99.
- **Saturation:** mức sử dụng hoặc thời gian chờ ở tài nguyên giới hạn như CPU, memory, connection pool và worker pool.

Ngoài ra, cần quan sát các chỉ số đặc thù của ứng dụng:

- Tỷ lệ giao dịch hoàn tất thành công.
- Tỷ lệ thanh toán được xác nhận.
- Số đơn hàng bị treo hoặc xử lý lặp.
- Độ dài hàng đợi và tuổi thông điệp cũ nhất.
- Tỷ lệ cache hit/miss.
- Số connection đang mở và thời gian chờ connection.
- Tỷ lệ lỗi theo route, tenant, vùng và phiên bản.

### RED và USE

Hai cách tổ chức metric có thể bổ sung cho golden signals:

- **RED:** Rate, Errors, Duration — số request, lỗi và thời gian xử lý cho mỗi dịch vụ hoặc endpoint.
- **USE:** Utilization, Saturation, Errors — mức sử dụng, mức bão hòa và lỗi của tài nguyên.

RED giúp nhìn hành vi request; USE giúp tìm giới hạn ở CPU, memory, network, disk, connection pool hoặc worker. Khi độ trễ tăng, kết hợp hai góc nhìn giúp xác định liệu nguyên nhân nằm ở xử lý ứng dụng hay tài nguyên/phụ thuộc.

### Theo dõi theo phiên bản

Khi triển khai canary hoặc rolling update, metric cần phân biệt phiên bản cũ và mới. Nếu chỉ xem tỷ lệ lỗi tổng thể, lỗi ở một nhóm Pod mới có thể bị che bởi lượng traffic lớn vẫn đi tới phiên bản cũ.

Nên gắn các nhãn phù hợp như:

- Service và endpoint/route.
- Version hoặc image digest.
- Environment và region.
- Instance hoặc workload revision.
- Kết quả nghiệp vụ và loại lỗi.

Tránh tạo nhãn có cardinality quá cao như request ID hoặc user ID trong metric. Các định danh chi tiết nên được lưu ở log hoặc trace có kiểm soát.

## 4. Kết hợp metric, log và distributed tracing

Mỗi loại dữ liệu quan sát trả lời một câu hỏi khác nhau:

| Nguồn | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Vấn đề xảy ra thường xuyên tới mức nào và xu hướng ra sao? | Error rate, p95 latency, pool saturation |
| Logs | Một request hoặc thành phần đã ghi nhận điều gì? | Timeout tới database, validation error, exception |
| Traces | Thời gian và lỗi phát sinh ở bước nào trong chuỗi gọi? | Request chậm ở payment provider hoặc query database |

Một quy trình điều tra có thể bắt đầu từ metric phát hiện tỷ lệ lỗi tăng ở phiên bản mới, sau đó lọc log theo version và trace ID để tìm route hoặc dependency gây lỗi.

Log nên có correlation ID hoặc trace ID để nối các bước xử lý. Không ghi password, token, secret hoặc dữ liệu cá nhân không cần thiết. Khi log payload nghiệp vụ, cần che hoặc loại bỏ trường nhạy cảm.

Tracing phân tán đặc biệt hữu ích khi request đi qua nhiều dịch vụ. Nó giúp phân biệt thời gian xử lý trong ứng dụng với thời gian chờ database, broker hoặc API ngoài. Sampling cần được thiết kế để vẫn giữ đủ trace của lỗi và request chậm; sampling quá thấp có thể bỏ lỡ sự cố hiếm gặp.

## 5. Thiết kế bước xác minh sau khi bắt đầu nhận traffic

Một lần triển khai nên có các giai đoạn xác minh rõ ràng. Không nên chuyển toàn bộ traffic ngay khi Pod mới đạt readiness.

Quy trình tổng quát:

1. **Khởi động instance:** xác nhận startup hoàn tất và tiến trình không có lỗi khởi tạo.
2. **Readiness:** xác nhận instance có thể nhận request theo điều kiện được định nghĩa.
3. **Smoke test:** gọi một số endpoint và luồng nghiệp vụ an toàn với dữ liệu kiểm thử.
4. **Warm-up có kiểm soát:** kích hoạt module hoặc cache cần thiết nếu thiết kế yêu cầu.
5. **Mở traffic nhỏ:** đưa một tỷ lệ request giới hạn tới phiên bản mới.
6. **Quan sát:** so sánh lỗi, độ trễ, saturation và chỉ số nghiệp vụ với baseline.
7. **Mở rộng từng bước:** tăng tỷ lệ khi điều kiện tiếp tục được đáp ứng.
8. **Xác minh sau mở rộng:** tiếp tục theo dõi trong khoảng thời gian đủ để bao phủ chu kỳ tải và tác vụ nền.

~~~mermaid
flowchart TD
    A["Khởi động instance mới"] --> B["Startup check"]
    B --> C["Readiness check"]
    C --> D["Smoke test và warm-up an toàn"]
    D --> E["Mở một tỷ lệ traffic nhỏ"]
    E --> F["Theo dõi lỗi, latency, saturation và nghiệp vụ"]
    F --> G{"Các ngưỡng đạt?"}
    G -->|Có| H["Tăng dần traffic"]
    H --> I["Xác minh sau mở rộng"]
    I --> J{"Ổn định qua chu kỳ quan sát?"}
    J -->|Có| K["Hoàn tất rollout"]
    J -->|Không| L["Dừng mở rộng và điều tra"]
    G -->|Không| L
    L --> M["Thu hẹp traffic hoặc rollback"]
~~~

Khoảng thời gian quan sát cần phù hợp với hành vi của hệ thống. Một API có lưu lượng liên tục có thể được đánh giá trong vài phút; một job chạy theo giờ hoặc tác vụ batch ban đêm cần chu kỳ quan sát dài hơn để xác minh.

## 6. Canary và tăng traffic theo từng bước

Canary deployment đưa phiên bản mới tới một phần nhỏ traffic trước khi mở rộng. Mục tiêu là phát hiện lỗi với phạm vi ảnh hưởng giới hạn.

Một cách tăng traffic minh họa:

| Giai đoạn | Tỷ lệ traffic mới | Điều kiện tiếp tục |
|---|---:|---|
| Canary đầu tiên | 1–5% | Readiness đạt, không có lỗi nghiêm trọng |
| Bước tiếp theo | 10–25% | Error rate và latency gần baseline |
| Mở rộng | 50% | Không có dấu hiệu saturation hoặc suy giảm nghiệp vụ |
| Hoàn tất | 100% | Các chỉ số ổn định qua khoảng quan sát đã định |

Các tỷ lệ chỉ là ví dụ. Dịch vụ ít traffic có thể cần thời gian dài hơn để thu thập đủ request; dịch vụ có traffic lớn có thể dùng tỷ lệ nhỏ nhưng vẫn có số lượng request đáng kể.

Khi so sánh canary, cần đối chiếu phiên bản mới với phiên bản ổn định trong cùng khoảng thời gian và điều kiện tương tự. Nếu traffic khác nhau về tenant, vùng hoặc loại request, kết quả có thể không phản ánh đúng chất lượng phiên bản.

Canary cũng cần xét tác động tới dữ liệu. Nếu phiên bản mới ghi schema hoặc sự kiện khác định dạng, traffic nhỏ vẫn có thể tạo dữ liệu không tương thích với phiên bản cũ. Vì vậy, kiểm tra tương thích dữ liệu và khả năng khôi phục phải diễn ra trước khi mở canary.

## 7. Xác định baseline và ngưỡng dừng

Một ngưỡng chỉ có ý nghĩa khi được so sánh với hành vi bình thường của dịch vụ. Baseline có thể lấy từ phiên bản ổn định trước đó, cùng khung thời gian hoặc một tập dữ liệu tham chiếu đã xác định.

Ví dụ các điều kiện dừng:

- Tỷ lệ lỗi của phiên bản mới vượt baseline một mức đã định.
- p95 hoặc p99 latency tăng liên tục và vượt SLO.
- Tỷ lệ giao dịch thành công giảm.
- Database connection pool hoặc worker pool bão hòa.
- Hàng đợi tăng không có dấu hiệu tiêu thụ trở lại.
- Readiness của instance mới liên tục thất bại.
- Xuất hiện lỗi dữ liệu, giao dịch trùng hoặc sai trạng thái.
- Lỗi bảo mật hoặc xác thực nghiêm trọng xuất hiện.

Không nên chỉ đặt ngưỡng theo giá trị tuyệt đối. Ví dụ, 2% lỗi có thể bình thường với một luồng thử nghiệm không quan trọng nhưng là bất thường nghiêm trọng với thao tác thanh toán. Ngưỡng nên gắn với SLO và mức độ quan trọng nghiệp vụ.

Cũng cần định nghĩa cửa sổ đánh giá, số mẫu tối thiểu và cách xử lý khi traffic quá thấp. Nếu chỉ có một request thất bại, không nên kết luận như khi hàng nghìn request cùng lỗi; nhưng lỗi nghiêm trọng như ghi sai dữ liệu có thể cần dừng ngay dù số mẫu ít.

## 8. Phân biệt lỗi phiên bản mới với lỗi nền có sẵn

Khi traffic tăng, hệ thống có thể phát sinh lỗi vốn đã tồn tại nhưng trước đó ít xuất hiện. Nhóm cần xác định liệu thay đổi mới có làm tăng lỗi hay chỉ trùng thời điểm với một sự cố khác.

Một số cách so sánh:

- So sánh phiên bản mới với phiên bản cũ trong cùng thời gian.
- So sánh cùng route, loại request, tenant và region.
- Kiểm tra dependency error rate và latency.
- Đối chiếu thời điểm thay đổi cấu hình, secret, schema hoặc routing.
- Kiểm tra log/trace có gắn version và deployment revision.
- Quan sát liệu lỗi biến mất khi traffic được chuyển về phiên bản cũ hay không.

Nếu cả phiên bản cũ và mới cùng lỗi, nguyên nhân có thể nằm ở dependency, hạ tầng hoặc traffic spike. Nếu lỗi tập trung ở phiên bản mới, cần kiểm tra khác biệt artifact, cấu hình, runtime và hành vi xử lý.

Không nên vội rollback chỉ dựa trên một chỉ số tổng thể nếu rollback có thể gây rủi ro dữ liệu hoặc làm mất tương thích. Tuy nhiên, khi có dấu hiệu mất dữ liệu, sai giao dịch hoặc rủi ro bảo mật, nhóm cần dừng mở rộng ngay theo quyền và điều kiện đã xác định.

## 9. Kiểm tra các loại lỗi theo biểu hiện

| Biểu hiện sau khi mở traffic | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| p95 tăng nhưng error rate chưa tăng | Cache lạnh, JIT, query chậm, pool chờ | So sánh latency theo route, cache hit, pool wait và trace |
| Timeout tăng theo concurrency | Pool cạn, worker bão hòa, dependency chậm | Kiểm tra queue depth, connection usage, thread/event loop và downstream latency |
| Chỉ một số tenant lỗi | Cấu hình hoặc dữ liệu riêng tenant, quyền khác nhau | Phân tích theo tenant/route, kiểm tra config và dữ liệu đại diện |
| Request đầu tiên lỗi, request sau thành công | Lazy initialization, cache hoặc token chưa sẵn sàng | Kiểm tra startup path, khởi tạo client và warm-up |
| Lỗi trùng giao dịch hoặc trạng thái sai | Retry không idempotent, race condition | Kiểm tra idempotency key, transaction và thứ tự xử lý |
| Worker backlog tăng | Consumer chậm, lỗi xử lý hoặc concurrency thấp | Theo dõi publish/consume rate, retry và tuổi thông điệp |
| Phiên bản mới lỗi nhưng phiên bản cũ ổn | Regression hoặc khác biệt cấu hình/runtime | So sánh digest, config revision, trace và kết quả test |
| Cả hai phiên bản cùng lỗi | Dependency, hạ tầng hoặc traffic spike | Kiểm tra dịch vụ dùng chung, network, capacity và lịch thay đổi |

Bảng này giúp thu hẹp hướng điều tra. Cần xác nhận bằng log, metric, trace và dữ liệu thực tế trước khi kết luận nguyên nhân.

## 10. Kiểm thử tải và kiểm thử hành vi đồng thời

Kiểm thử tải trước triển khai giúp phát hiện giới hạn trước khi người dùng thật chịu tác động. Các loại kiểm thử thường dùng:

- **Load test:** kiểm tra hệ thống ở mức tải dự kiến.
- **Stress test:** tăng tải vượt mức dự kiến để tìm giới hạn và hành vi khi quá tải.
- **Spike test:** mô phỏng lưu lượng tăng đột ngột.
- **Soak test:** duy trì tải trong thời gian dài để phát hiện rò rỉ bộ nhớ, suy giảm hoặc backlog tích lũy.
- **Concurrency test:** kiểm tra nhiều thao tác đồng thời trên dữ liệu và tài nguyên dùng chung.

Mô hình tải nên phản ánh hành vi thực tế: tỷ lệ đọc/ghi, kích thước payload, phân bố endpoint, tenant, thời gian giữ kết nối và các đợt traffic tăng. Chỉ gửi nhiều request giống hệt nhau có thể bỏ qua các nhánh nghiệp vụ quan trọng.

Không dùng dữ liệu thật nhạy cảm hoặc thực hiện giao dịch thật trong môi trường kiểm thử nếu chưa có quy trình kiểm soát. Có thể dùng dữ liệu đã ẩn danh, sandbox của nhà cung cấp hoặc mô phỏng dependency.

## 11. Warm-up và chuyển traffic an toàn

Warm-up có thể giúp giảm độ trễ ban đầu, nhưng phải được thiết kế cẩn thận.

Các hoạt động warm-up có thể gồm:

- Nạp cấu hình và metadata cần thiết.
- Tạo kết nối tới dependency.
- Nạp một số cache key phổ biến.
- Kích hoạt route hoặc module có lazy initialization.
- Khởi tạo pool và kiểm tra khả năng truy cập.
- Chạy truy vấn đọc không gây thay đổi dữ liệu.

Warm-up không nên tạo thanh toán, đơn hàng, email hoặc tác động nghiệp vụ thật. Nếu cần kiểm tra ghi, dùng transaction rollback, dữ liệu thử có kiểm soát hoặc endpoint test được thiết kế riêng.

Khi chuyển traffic, cần bảo đảm instance mới đã đạt readiness và đủ capacity. Có thể dùng load balancer, service mesh hoặc ingress để chuyển từng tỷ lệ. Với kết nối dài hạn như WebSocket hoặc streaming, việc chuyển traffic có thể cần xử lý session và drain connection.

### Connection draining

Khi đưa instance cũ ra khỏi load balancer, cần cho các request đang chạy đủ thời gian hoàn tất nếu thiết kế cho phép. Nếu đóng process ngay, request dài hoặc tác vụ đang xử lý có thể bị ngắt. Thời gian termination grace và cơ chế shutdown cần phù hợp với timeout của client và thời lượng request.

## 12. Backpressure và bảo vệ hệ thống khi tải tăng

Khi tốc độ request vượt khả năng xử lý, ứng dụng cần có cách kiểm soát thay vì tiếp tục nhận vô hạn.

Các cơ chế thường dùng:

- Giới hạn concurrency hoặc kích thước queue.
- Trả lỗi có kiểm soát như 429 hoặc 503 khi quá tải.
- Dùng rate limiting theo client hoặc tenant.
- Giới hạn retry và tránh retry storm.
- Dùng circuit breaker cho dependency đang lỗi.
- Tách pool tài nguyên cho các nhóm công việc khác nhau.
- Đưa công việc có thể trì hoãn vào hàng đợi bền vững.
- Ưu tiên luồng nghiệp vụ quan trọng khi capacity bị giới hạn.

Backpressure giúp bảo vệ hệ thống khỏi quá tải dây chuyền. Tuy nhiên, phải xác định hành vi nghiệp vụ phù hợp: một yêu cầu thanh toán không thể bị loại bỏ âm thầm; ứng dụng cần trả trạng thái rõ ràng và hỗ trợ client xử lý an toàn.

## 13. Quyết định tiếp tục, dừng hoặc rollback

Khi quan sát thấy lỗi sau khi mở traffic, nhóm cần thực hiện theo kế hoạch đã xác định trước:

1. Dừng tăng tỷ lệ traffic mới.
2. Xác định phạm vi lỗi và phiên bản bị ảnh hưởng.
3. Đối chiếu metric, log, trace và dependency health.
4. Xác định lỗi có gây sai dữ liệu hoặc side effect không.
5. Nếu cần, chuyển traffic về phiên bản ổn định hoặc tắt feature flag.
6. Kiểm tra readiness và các luồng nghiệp vụ sau khi chuyển.
7. Theo dõi để xác nhận lỗi giảm và hệ thống phục hồi.
8. Ghi lại artifact, config revision, thời điểm và quyết định.

Không phải lúc nào rollback cũng là lựa chọn an toàn. Nếu phiên bản mới đã ghi dữ liệu theo schema mới, phiên bản cũ có thể không đọc được. Khi đó cần xem xét roll-forward, compatibility layer hoặc một kế hoạch khôi phục dữ liệu riêng.

Một quyết định dừng nên dựa trên tiêu chí đã thống nhất và quyền được giao. Người trực có thể được trao quyền dừng rollout để bảo vệ dịch vụ, ngay cả khi quyết định cuối cùng về rollback cần service owner hoặc incident commander.

## 14. Ví dụ: phát hiện lỗi khi tăng traffic cho dịch vụ đơn hàng

Giả sử phiên bản mới của **orders-api** đã được triển khai lên production. Startup probe và readiness đều đạt. Smoke test tạo một đơn hàng thử thành công. Nhóm chuyển 5% traffic sang phiên bản mới.

Sau vài phút, p95 latency tăng gấp đôi và tỷ lệ timeout khi ghi đơn hàng tăng. Metric cho thấy connection pool của phiên bản mới thường xuyên đạt giới hạn; trace cho thấy phần lớn thời gian bị chờ lấy connection, trong khi database latency của truy vấn riêng lẻ không tăng đáng kể.

Nhóm thực hiện:

1. Dừng tăng traffic từ 5% lên 25%.
2. So sánh pool usage và request concurrency giữa phiên bản cũ và mới.
3. Xem log để xác định phiên bản mới mở connection lâu hơn do một thay đổi trong vòng đời transaction.
4. Chuyển traffic mới về phiên bản ổn định theo kế hoạch.
5. Xác nhận tỷ lệ timeout và p95 trở về baseline.
6. Tạo artifact sửa lỗi, kiểm thử concurrency và load test trước lần rollout tiếp theo.

Trong ví dụ này, health check và smoke test đều đạt vì chúng không tạo đủ concurrency để làm cạn pool. Canary đã giới hạn phạm vi ảnh hưởng và cho nhóm cơ hội phát hiện regression trước khi toàn bộ người dùng bị tác động.

~~~mermaid
sequenceDiagram
    participant LB as Load Balancer
    participant New as Phiên bản mới
    participant DB as Database
    participant Obs as Hệ thống quan sát
    LB->>New: Chuyển 5% request
    New->>DB: Lấy connection cho request
    DB-->>New: Cấp connection
    New->>DB: Thực hiện truy vấn
    DB-->>New: Trả kết quả
    Obs->>New: Thu thập latency, pool usage và lỗi
    Obs-->>LB: Cảnh báo timeout/p95 tăng
    LB->>New: Dừng tăng traffic
    LB->>LB: Chuyển traffic về phiên bản ổn định
~~~

## 15. Những nhầm lẫn thường gặp

**“Readiness đạt nghĩa là ứng dụng đã hoạt động tốt.”** Readiness chỉ phản ánh các điều kiện được kiểm tra. Nó không chứng minh mọi route, dependency và luồng nghiệp vụ hoạt động đúng dưới tải.

**“Một smoke test thành công đủ để mở 100% traffic.”** Một request thử không đại diện cho concurrency, dữ liệu đa dạng, tải cao điểm hoặc tác vụ nền. Cần tăng traffic theo bước và quan sát.

**“CPU thấp thì hệ thống không bị quá tải.”** Connection pool, worker pool, lock, queue hoặc dependency có thể bão hòa trong khi CPU vẫn thấp.

**“Lỗi sau deploy chắc chắn do code mới.”** Lỗi có thể do traffic spike, dependency, dữ liệu, cấu hình hoặc một sự kiện đồng thời. Cần so sánh phiên bản và các thành phần dùng chung.

**“Retry nhiều hơn sẽ làm request thành công.”** Retry không kiểm soát có thể tạo tải lớn hơn và gây trùng side effect. Cần timeout, backoff, giới hạn retry và idempotency.

**“Warm-up bằng cách gọi endpoint nghiệp vụ thật là an toàn.”** Request warm-up có thể tạo đơn hàng, thanh toán hoặc thông báo. Chỉ dùng thao tác không gây side effect hoặc dữ liệu thử được kiểm soát.

**“Rollback image sẽ giải quyết mọi lỗi.”** Dữ liệu đã ghi và migration có thể không tương thích với phiên bản cũ. Cần xác định cách khôi phục ứng dụng và dữ liệu riêng.

## 16. Checklist quan sát sau khi bắt đầu nhận traffic

Trước khi mở traffic:

- Startup và readiness check có hoạt động đúng không?
- Các dependency bắt buộc đã được kiểm tra từ instance mới chưa?
- Smoke test có bao phủ các luồng nghiệp vụ quan trọng không?
- Cache, JIT hoặc lazy initialization có cần warm-up an toàn không?
- Có đủ capacity và giới hạn concurrency phù hợp không?
- Metric, log và trace có phân biệt phiên bản mới/cũ không?
- Baseline và ngưỡng dừng đã được xác định chưa?
- Có người theo dõi và người có quyền dừng rollout không?
- Có kế hoạch drain connection, giảm traffic và rollback/roll-forward không?

Trong khi mở traffic:

- Traffic thực tế tới phiên bản mới có đúng tỷ lệ dự kiến không?
- Error rate, p95/p99 latency và saturation có nằm trong ngưỡng không?
- Connection pool, worker pool, cache và queue có dấu hiệu bão hòa không?
- Tỷ lệ giao dịch thành công và dữ liệu có chính xác không?
- Lỗi có tập trung theo route, tenant, region hoặc dependency không?
- Phiên bản mới có khác biệt bất thường so với baseline không?
- Có cần dừng tăng traffic hoặc chuyển về phiên bản ổn định không?

Sau khi hoàn tất:

- Phiên bản mới đã trải qua khoảng quan sát phù hợp với chu kỳ tải chưa?
- Các tác vụ nền và hàng đợi có xử lý bình thường không?
- Tỷ lệ lỗi và độ trễ có ổn định sau khi mở rộng không?
- Có ghi lại artifact digest, config revision và quyết định rollout không?
- Các cảnh báo tạm thời hoặc chế độ debug đã được đưa về trạng thái vận hành bình thường chưa?

## 17. Kết nối quan sát traffic với quyết định phát hành

Lỗi chỉ xuất hiện sau khi ứng dụng nhận traffic cho thấy kiểm tra trước khi mở lưu lượng và kiểm tra sau khi mở lưu lượng phải được xem là hai giai đoạn liên tiếp. Startup và readiness xác nhận instance có thể tham gia; smoke test xác nhận một số luồng cơ bản; canary và quan sát dưới tải xác nhận hành vi thực tế.

Nhóm cần chuẩn bị baseline, metric theo phiên bản, log và trace có thể liên kết, ngưỡng dừng, người có quyền quyết định và phương án khôi phục trước khi tăng traffic. Khi tín hiệu đạt, có thể mở rộng từng bước. Khi lỗi xuất hiện, cần dừng mở rộng, giới hạn blast radius và chọn rollback hoặc roll-forward dựa trên trạng thái ứng dụng lẫn dữ liệu.

Quy trình này giúp nhóm phát hiện regression trong phạm vi nhỏ, phân biệt lỗi ứng dụng với vấn đề phụ thuộc hoặc hạ tầng, và chỉ hoàn tất phát hành khi phiên bản mới chứng minh được khả năng phục vụ ổn định trong điều kiện gần với tải thực tế.

