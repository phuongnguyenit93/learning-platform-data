# Phân biệt sức khỏe tài nguyên với hành vi dịch vụ đối với người dùng

Internal Developer Platform (IDP) giúp lập trình viên tạo dịch vụ, triển khai và vận hành ứng dụng theo những lộ trình chuẩn. Khi theo dõi một ứng dụng, nhóm thường nhìn vào CPU, memory, trạng thái Pod, số replica hoặc tình trạng của database. Những tín hiệu này cho biết tài nguyên và thành phần hạ tầng đang hoạt động ra sao, nhưng chưa đủ để kết luận người dùng có sử dụng dịch vụ thành công hay không.

Một Pod có thể ở trạng thái `Ready`, CPU và memory đều bình thường, trong khi API trả lỗi do logic nghiệp vụ, truy vấn chậm hoặc dependency bị giới hạn. Ngược lại, một node có thể báo mức sử dụng CPU cao nhưng ứng dụng vẫn đáp ứng latency và availability mục tiêu nhờ có capacity dự phòng. Vì vậy, observability cần phân biệt **sức khỏe tài nguyên (resource health)** với **hành vi dịch vụ đối với người dùng (user-facing service behavior)**, sau đó liên kết hai góc nhìn để tìm nguyên nhân.

## 1. Hai góc nhìn trả lời hai câu hỏi khác nhau

Resource health tập trung vào trạng thái của các thành phần chạy ứng dụng: node, container, Pod, process, database, queue, cache, network và storage. Nó trả lời câu hỏi “các thành phần có đang hoạt động trong giới hạn kỹ thuật không?”.

User-facing service behavior tập trung vào kết quả mà người dùng hoặc hệ thống gọi nhận được: request có thành công không, phản hồi có đủ nhanh không, dữ liệu có đúng không và luồng nghiệp vụ có hoàn tất không. Nó trả lời câu hỏi “dịch vụ có đáp ứng kỳ vọng của người sử dụng không?”.

| Góc nhìn | Tín hiệu thường dùng | Câu hỏi vận hành |
|---|---|---|
| Resource health | CPU, memory, disk, network, Pod readiness, restart, connection pool, queue depth | Thành phần nào đang thiếu tài nguyên hoặc gặp lỗi? |
| Service behavior | Request success rate, latency, error rate, throughput, timeout, kết quả nghiệp vụ | Người dùng có hoàn thành công việc không? |
| User journey | Tỷ lệ hoàn tất luồng, thời gian hoàn tất, lỗi theo bước, trải nghiệm trình duyệt/ứng dụng | Toàn bộ hành trình có hoạt động như mong đợi không? |

Hai góc nhìn bổ sung cho nhau. Chỉ theo dõi tài nguyên dễ bỏ sót lỗi nghiệp vụ; chỉ theo dõi request có thể cho biết dịch vụ đang lỗi nhưng khó xác định nguyên nhân hạ tầng. IDP nên trình bày cả hai và liên kết chúng qua service ID, environment, deployment version và trace context.

## 2. Vì sao trạng thái tài nguyên không đại diện cho trải nghiệm người dùng

Trạng thái của một thành phần thường chỉ mô tả một điều kiện kỹ thuật tại một thời điểm. Ví dụ, Kubernetes đánh dấu Pod `Ready` khi readiness probe thành công. Điều đó cho biết Pod đáp ứng điều kiện sẵn sàng do nhóm định nghĩa; nó không chứng minh mọi request nghiệp vụ đều thành công hoặc mọi dependency đều khỏe.

Một số tình huống thường gặp:

- Pod `Ready` nhưng endpoint trả HTTP 500 vì lỗi xử lý dữ liệu.
- CPU và memory bình thường nhưng database query chậm làm latency API tăng.
- Tất cả replica hoạt động nhưng một vùng người dùng không truy cập được do DNS, CDN hoặc định tuyến mạng.
- Database báo `available` nhưng connection pool của ứng dụng đã cạn.
- Queue và worker đều chạy nhưng message bị xử lý trễ, khiến người dùng chờ kết quả quá lâu.
- Health endpoint trả HTTP 200 nhưng luồng thanh toán hoặc tạo đơn hàng thất bại.
- CPU node cao nhưng request vẫn đáp ứng SLO nhờ autoscaling và capacity dự phòng.

Do đó, không nên suy ra service health trực tiếp từ Pod status, node status hoặc một dashboard tài nguyên. Cần đo kết quả qua điểm tiếp xúc gần người dùng nhất có thể và xác định rõ các hành vi quan trọng của dịch vụ.

## 3. Xác định hành vi quan trọng từ góc nhìn người dùng

Trước khi chọn metric, hãy xác định người dùng kỳ vọng điều gì từ dịch vụ. Với API, đó có thể là tạo đơn hàng, truy vấn trạng thái hoặc xác thực. Với worker nền, đó có thể là xử lý message trong một thời hạn. Với giao diện web, đó có thể là tải trang, đăng nhập và hoàn tất một biểu mẫu.

Một cách làm hiệu quả là lập bản đồ các hành trình chính:

| Hành trình | Kết quả người dùng mong đợi | Tín hiệu có thể đo |
|---|---|---|
| Đăng nhập | Người dùng được xác thực và vào hệ thống | Login success rate, latency, lỗi theo loại |
| Tạo đơn hàng | Đơn được ghi nhận và có mã xác nhận | Order completion rate, thời gian hoàn tất, lỗi validation/server |
| Tra cứu đơn hàng | Trạng thái đơn hiển thị đúng và đủ nhanh | Query success rate, latency, tỷ lệ dữ liệu thiếu |
| Xử lý message | Công việc nền hoàn thành trong thời hạn | Completion rate, queue age, processing duration, retry count |
| Tải trang chính | Nội dung chính hiển thị và có thể tương tác | Page load, Core Web Vitals phù hợp, JavaScript error rate |

Không phải mọi request đều có cùng ý nghĩa. Một endpoint health check có thể được gọi thường xuyên nhưng không đại diện cho hành trình nghiệp vụ. Một request trả mã 2xx cũng có thể chứa kết quả nghiệp vụ thất bại trong response body. Vì vậy, cần định nghĩa “thành công” theo hợp đồng dịch vụ và kết quả mà người dùng thực sự nhận được.

## 4. Dùng các tín hiệu vàng để theo dõi dịch vụ

Bốn tín hiệu vàng (Golden Signals) là latency, traffic, errors và saturation. Chúng cung cấp một điểm bắt đầu thực tế để quan sát dịch vụ.

| Tín hiệu | Ý nghĩa | Ví dụ đo lường |
|---|---|---|
| Latency | Thời gian xử lý request hoặc công việc | p50, p95, p99 theo route hoặc operation |
| Traffic | Khối lượng yêu cầu dịch vụ đang xử lý | Request/second, message/second, concurrent sessions |
| Errors | Yêu cầu thất bại hoặc kết quả không đạt | HTTP 5xx, timeout, exception, nghiệp vụ thất bại |
| Saturation | Mức độ gần chạm giới hạn năng lực | CPU throttling, memory pressure, connection pool usage, queue backlog |

Latency cần được phân tích theo percentile vì trung bình có thể che giấu nhóm request rất chậm. Error rate cần có mẫu số rõ ràng và phân loại lỗi có thể hành động. Traffic giúp đặt các tín hiệu khác vào bối cảnh tải. Saturation giúp dự đoán khi nào hệ thống sẽ không còn đủ năng lực.

Golden Signals không thay thế các chỉ số đặc thù nghiệp vụ. Dịch vụ đặt hàng có thể cần theo dõi tỷ lệ đơn được xác nhận; hệ thống xử lý thanh toán cần theo dõi giao dịch được chấp nhận và đối soát; worker cần theo dõi tuổi message lâu nhất và tỷ lệ hoàn tất đúng hạn.

## 5. Thiết kế SLI và SLO theo kết quả người dùng

Service Level Indicator (SLI) là phép đo định lượng một khía cạnh chất lượng dịch vụ. Service Level Objective (SLO) là mục tiêu đặt cho SLI trong một cửa sổ thời gian. SLI/SLO nên mô tả hành vi mà người dùng quan tâm, không chỉ trạng thái tài nguyên.

Ví dụ SLI về availability của API có thể được định nghĩa:

\[
\text{Availability} = \frac{\text{Số request hợp lệ thành công}}{\text{Tổng số request hợp lệ}} \times 100\%
\]

Định nghĩa cần nêu rõ request nào được tính vào mẫu số, cách xử lý request bị hủy bởi client, lỗi do người dùng gửi dữ liệu không hợp lệ và lỗi từ dependency. Nếu loại trừ một nhóm request, phải có lý do và được công bố để tránh làm đẹp chỉ số.

Ví dụ SLO:

| SLI | Mục tiêu minh họa | Cửa sổ |
|---|---:|---|
| Availability của API tạo đơn | 99,9% request hợp lệ thành công | 30 ngày |
| Latency p95 của truy vấn trạng thái | Dưới 400 ms | 7 ngày |
| Xử lý message đúng hạn | 99% message hoàn tất trong 2 phút | 30 ngày |
| Tỷ lệ hoàn tất hành trình thanh toán | 99,5% giao dịch hợp lệ hoàn tất hoặc có kết quả xác định | 30 ngày |

Các con số chỉ là ví dụ; mục tiêu thực tế phải dựa trên nhu cầu người dùng, chi phí và khả năng vận hành. Không nên chọn SLO chỉ vì nền tảng hiện tại dễ đạt con số đó. Một SLO tốt giúp nhóm ra quyết định về độ tin cậy và ưu tiên cải tiến.

## 6. Đo trải nghiệm từ gần người dùng nhất có thể

Metrics ở phía server có thể bỏ sót lỗi nằm trên đường đi từ người dùng đến dịch vụ. DNS, TLS, CDN, gateway, mạng client, browser hoặc ứng dụng di động đều có thể ảnh hưởng đến trải nghiệm.

Có thể kết hợp ba phương pháp:

- **Server-side telemetry:** đo request tại gateway và ứng dụng, cung cấp latency, status code, throughput và dependency spans.
- **Synthetic monitoring:** chạy các hành trình kiểm tra có lịch từ một hoặc nhiều vị trí, ví dụ đăng nhập bằng tài khoản thử nghiệm và tạo một bản ghi giả lập.
- **Real User Monitoring (RUM):** thu thập tín hiệu hiệu năng và lỗi từ phiên sử dụng thật của browser hoặc ứng dụng, theo chính sách quyền riêng tư.

Synthetic monitoring giúp kiểm tra định kỳ và có thể phát hiện sự cố trước khi có người dùng báo. RUM phản ánh đa dạng thiết bị, mạng và khu vực nhưng cần kiểm soát dữ liệu cá nhân, consent và sampling. Server telemetry giúp điều tra phía backend. Kết hợp các nguồn sẽ cho bức tranh đầy đủ hơn.

Không nên ghi lại nội dung form, token, thông tin xác thực hoặc dữ liệu cá nhân không cần thiết trong RUM hay trace. Dữ liệu quan sát cần được lọc, giới hạn retention và phân quyền phù hợp.

## 7. Phân biệt health check kỹ thuật với kiểm tra hành trình nghiệp vụ

Health check thường có nhiều mục đích:

- **Liveness:** tiến trình còn hoạt động hay cần khởi động lại?
- **Readiness:** instance có thể nhận traffic không?
- **Startup:** ứng dụng đã khởi động xong chưa?
- **Synthetic/business check:** một luồng nghiệp vụ đại diện có thực hiện được không?

Liveness không nên thất bại chỉ vì một dependency tạm thời không truy cập được; nếu không, runtime có thể restart liên tục mà không giải quyết nguyên nhân. Readiness có thể kiểm tra điều kiện cần để nhận traffic, nhưng không nên phụ thuộc quá nhiều vào mọi dịch vụ phụ trợ nếu điều đó khiến tất cả instance bị loại cùng lúc.

Kiểm tra nghiệp vụ nên được chạy ở một lớp riêng với dữ liệu và tài khoản thử nghiệm an toàn. Ví dụ, kiểm tra “tạo đơn thử nghiệm và truy vấn được mã đơn” hữu ích hơn một endpoint luôn trả `200 OK`. Tuy nhiên, synthetic check cũng cần tránh tạo dữ liệu thật hoặc phát sinh thanh toán thật.

## 8. Liên kết hành vi dịch vụ với tài nguyên và dependency

Khi SLI suy giảm, nhóm cần xác định liệu nguyên nhân đến từ ứng dụng, tài nguyên, mạng hay dependency. Muốn làm được điều đó, các tín hiệu phải được liên kết qua các định danh và ngữ cảnh nhất quán.

Các thuộc tính thường hữu ích:

- `service.name` hoặc `serviceId` để nhận diện dịch vụ.
- `deployment.environment` hoặc environment ID.
- Phiên bản ứng dụng, commit SHA và artifact digest.
- Instance, Pod, container, node hoặc resource ID.
- Route, operation hoặc message type đã chuẩn hóa.
- Trace ID và span ID để nối request qua các dịch vụ.
- Dependency name và loại lỗi.

OpenTelemetry cung cấp cách chuẩn hóa traces, metrics và logs. Trace context giúp nối một request từ gateway qua ứng dụng đến database hoặc dịch vụ bên ngoài. Log nên có trace ID hoặc correlation ID để người vận hành tìm được các sự kiện liên quan.

Không nên dùng user ID, email, raw URL chứa tham số tự do hoặc trace ID làm metric label có cardinality cao. Những giá trị đó có thể làm tăng mạnh chi phí lưu trữ và truy vấn. Dùng route template, service name, environment và mã lỗi có giới hạn tập giá trị; giữ định danh chi tiết trong trace hoặc log có kiểm soát.

## 9. Đọc dấu hiệu kết hợp để tìm nguyên nhân

Không có một metric đơn lẻ đủ để xác định nguyên nhân. Cần đọc tín hiệu người dùng cùng tài nguyên và dependency trong cùng khoảng thời gian.

| Quan sát từ người dùng | Resource/dependency signals | Hướng điều tra ban đầu |
|---|---|---|
| Latency p95 tăng, error rate bình thường | CPU throttling tăng | Kiểm tra CPU request/limit, tải và scheduling |
| Latency tăng, database query span kéo dài | DB connection pool gần đầy hoặc lock tăng | Kiểm tra query, pool, transaction và database saturation |
| Request timeout tăng ở một vùng | DNS, network error hoặc gateway latency tăng | Kiểm tra route, DNS, TLS, ingress và network path |
| HTTP 5xx tăng, CPU/memory bình thường | Exception hoặc lỗi dependency tăng | Kiểm tra application logs, traces và thay đổi gần đây |
| API khỏe nhưng kết quả nghiệp vụ chậm | Queue age hoặc consumer lag tăng | Kiểm tra worker throughput, retry và backlog |
| Một tenant bị chậm, tenant khác bình thường | Quota hoặc resource usage lệch mạnh | Kiểm tra noisy neighbor và giới hạn tenant |

Đây là hướng điều tra, không phải quy tắc kết luận tự động. Ví dụ CPU throttling có thể cùng xuất hiện với latency cao nhưng nguyên nhân gốc là một thay đổi thuật toán làm tăng CPU demand. Trace, profiling và so sánh trước/sau deployment giúp xác nhận giả thuyết.

## 10. Xây dựng dashboard theo câu hỏi vận hành

Dashboard nên được tổ chức theo câu hỏi người dùng cần trả lời, thay vì chỉ liệt kê mọi metric mà hệ thống thu thập được.

Một trang service overview có thể gồm:

1. **User-facing outcome:** availability, latency, error rate, throughput và SLO.
2. **Business journey:** tỷ lệ hoàn tất các luồng quan trọng, lỗi theo bước và thời gian hoàn tất.
3. **Runtime health:** replica ready, restart, CPU, memory, throttling và saturation.
4. **Dependencies:** database, cache, broker, external API và network latency.
5. **Recent changes:** deployment, config change, feature flag và policy change.
6. **Incidents and alerts:** sự cố đang mở, mức độ, owner và runbook.

Mỗi biểu đồ nên có đơn vị, cửa sổ thời gian, nguồn dữ liệu và ngưỡng mục tiêu. Dashboard tổng quan cần giúp người xem nhận biết dịch vụ đang đáp ứng SLO hay không; dashboard điều tra có thể cung cấp drill-down theo route, region, instance hoặc dependency.

Không nên đặt hàng chục biểu đồ tài nguyên ở đầu trang trong khi không có tín hiệu trải nghiệm người dùng. Hãy bắt đầu bằng kết quả dịch vụ rồi cho phép đi sâu đến tài nguyên liên quan.

## 11. Định nghĩa health summary mà không che giấu các chiều chất lượng

Một trạng thái tổng hợp như `healthy`, `degraded` hoặc `unavailable` có thể hữu ích trên catalog, nhưng cần định nghĩa cách tính. Có thể xây dựng health summary từ nhiều điều kiện:

- `healthy`: các SLI quan trọng đạt mục tiêu, dữ liệu đủ mới và không có incident nghiêm trọng.
- `degraded`: dịch vụ vẫn phục vụ nhưng một hoặc nhiều SLI quan trọng đang xấu đi hoặc vượt ngưỡng cảnh báo.
- `unavailable`: hành trình hoặc chức năng cốt lõi không thể sử dụng theo tiêu chí đã định nghĩa.
- `unknown`: không đủ dữ liệu, nguồn telemetry lỗi hoặc dữ liệu đã quá cũ.

Không nên dùng trạng thái tài nguyên làm điều kiện duy nhất. Một Pod restart có thể chưa ảnh hưởng người dùng nếu replica khác vẫn phục vụ; ngược lại, tất cả Pod có thể `Ready` nhưng dịch vụ vẫn degraded vì downstream. Nếu tổng hợp nhiều SLI, cần công bố SLI nào là critical và cách xử lý dữ liệu thiếu.

Giao diện nên hiển thị lý do của health summary và liên kết đến metric nguồn. Ví dụ: “Suy giảm — latency p95 của `POST /orders` vượt SLO trong 10 phút” hữu ích hơn một nhãn đỏ không có ngữ cảnh.

## 12. Cảnh báo theo tác động người dùng và SLO

Cảnh báo chỉ dựa vào CPU hoặc memory thường tạo nhiều thông báo mà chưa chắc có tác động. Cảnh báo chỉ dựa vào lỗi request cũng có thể đến quá muộn nếu saturation đang tăng nhanh. Nên kết hợp cảnh báo triệu chứng (symptom-based) và nguyên nhân (cause-based).

- **Symptom-based alert:** SLO burn rate tăng, availability giảm hoặc latency vượt mục tiêu. Đây là tín hiệu gần với tác động người dùng.
- **Cause-based alert:** CPU throttling, disk gần đầy, queue backlog, connection pool cạn hoặc replication lag. Đây là tín hiệu giúp phát hiện và điều tra nguyên nhân.

Với SLO dựa trên error budget, multi-window/multi-burn-rate alert có thể phát hiện tốc độ tiêu thụ ngân sách bất thường mà vẫn giảm cảnh báo giả. Ngưỡng cụ thể cần được thiết kế theo SLO, cửa sổ và mức độ quan trọng của dịch vụ.

Alert nên có owner, mức độ, mô tả tác động, dashboard, runbook và hành động tiếp theo. Tránh gửi cảnh báo chỉ vì CPU vượt một ngưỡng ngắn nếu không có hành động phù hợp. Ngược lại, nếu hành trình cốt lõi không dùng được, cần cảnh báo dù tài nguyên vẫn bình thường.

## 13. Xem xét dependency và tác động lan truyền

Hành vi người dùng phụ thuộc vào toàn bộ đường đi của request. Một API có thể gọi identity provider, database, cache, message broker và dịch vụ bên ngoài. Một dependency chậm có thể kéo latency toàn luồng tăng dù tài nguyên của API vẫn bình thường.

Distributed tracing giúp thấy thời gian của từng span và xác định dependency nào chiếm phần lớn thời gian. Cần phân biệt lỗi do dependency trả về, timeout do client, retry từ ứng dụng và lỗi xảy ra ở chính dịch vụ. Với asynchronous workflow, trace có thể cần context propagation qua message headers hoặc correlation ID.

Không nên đánh dấu toàn bộ dịch vụ unhealthy chỉ vì một dependency phụ trợ không quan trọng gặp lỗi. Cần phân loại dependency theo mức quan trọng và xác định hành vi fallback. Nếu cache không sẵn sàng nhưng database vẫn phục vụ được với latency chấp nhận được, service health có thể degraded nhẹ; nếu identity provider không sẵn sàng và người dùng không thể đăng nhập, hành trình xác thực có thể unavailable.

## 14. Đánh giá sức khỏe theo từng nhóm người dùng và khu vực

Số liệu tổng thể có thể che giấu vấn đề cục bộ. Một dịch vụ có thể khỏe ở một region nhưng lỗi ở region khác; một phiên bản browser hoặc nhóm tenant có thể gặp lỗi riêng. Nếu phù hợp và tuân thủ quyền riêng tư, nên phân tích theo các chiều có cardinality được kiểm soát như region, client type, API route, environment và tenant tier.

RUM và synthetic checks có thể chạy từ nhiều vị trí để phát hiện khác biệt về DNS, CDN, TLS hoặc network. Server-side metrics có thể phân nhóm theo region và deployment. Không nên đưa thông tin cá nhân hoặc định danh người dùng trực tiếp vào nhãn metric.

Khi một nhóm người dùng bị ảnh hưởng, giao diện IDP nên thể hiện phạm vi và thời điểm. Điều này giúp nhóm vận hành ưu tiên xử lý theo tác động thực tế thay vì chỉ nhìn vào phần trăm lỗi tổng hợp.

## 15. Liên kết thay đổi triển khai với thay đổi hành vi

Khi SLI suy giảm, lịch sử deployment và cấu hình giúp xác định thay đổi gần đây có liên quan hay không. Mỗi telemetry record hoặc dashboard nên cho phép phân tích theo release, version, commit hoặc artifact digest khi có thể.

Một quy trình điều tra tham khảo:

1. Xác định hành trình và SLI đang suy giảm, thời điểm bắt đầu và nhóm người dùng bị ảnh hưởng.
2. So sánh latency, error rate và throughput trước/sau thay đổi.
3. Kiểm tra deployment, feature flag, cấu hình runtime và thay đổi dependency trong cùng cửa sổ.
4. Dùng trace và log để xác định đoạn xử lý hoặc dependency bất thường.
5. Đối chiếu resource health để tìm saturation, restart hoặc giới hạn tài nguyên.
6. Chọn hành động như rollback, tắt feature flag, scale hoặc khắc phục dependency theo quyền và runbook.
7. Xác minh SLI phục hồi và cập nhật incident timeline.

Tương quan thời gian không tự chứng minh quan hệ nhân quả. Cần bằng chứng từ trace, profile, log, thay đổi cấu hình hoặc thử nghiệm có kiểm soát trước khi kết luận.

## 16. Ví dụ: tài nguyên khỏe nhưng hành trình đặt hàng thất bại

`orders-api` chạy ba replica. Dashboard hạ tầng cho thấy CPU ở mức 35%, memory 50%, không có Pod restart và cả ba Pod đều `Ready`. Tuy nhiên, người dùng báo thao tác đặt hàng thường timeout.

Dashboard dịch vụ cho thấy latency p95 của `POST /orders` tăng từ 300 ms lên 2,4 giây, error rate tăng và tỷ lệ hoàn tất đơn giảm. Distributed trace chỉ ra thời gian chờ ở database tăng mạnh. Database vẫn báo trạng thái instance `available`, nhưng connection pool phía ứng dụng gần đầy và một số query giữ lock lâu.

Nhóm điều tra kiểm tra query plan, transaction duration và số connection. Họ phát hiện một thay đổi gần đây làm truy vấn kiểm tra tồn kho quét nhiều bản ghi hơn. Sau khi tối ưu query và triển khai bản sửa, latency và tỷ lệ hoàn tất phục hồi. Trong suốt sự cố, resource health của API không cho thấy bất thường rõ ràng; tín hiệu user-facing mới chỉ ra tác động và trace giúp xác định dependency gây chậm.

Ví dụ cho thấy cần theo dõi đồng thời kết quả người dùng, ứng dụng và tài nguyên. Nếu chỉ dựa vào CPU/memory hoặc trạng thái Pod, nhóm có thể bỏ lỡ nguyên nhân và mất thời gian tăng tài nguyên không cần thiết.

## 17. Quyền riêng tư, chất lượng và chi phí telemetry

Observability có thể thu thập lượng dữ liệu lớn và chứa thông tin nhạy cảm. Cần xác định dữ liệu nào thực sự cần cho vận hành, ai được xem và lưu trong bao lâu.

Các nguyên tắc:

- Không ghi password, access token, cookie, private key hoặc payload nhạy cảm vào logs/traces.
- Redact hoặc tokenize dữ liệu cá nhân trước khi gửi đến nền tảng quan sát.
- Dùng sampling cho traces và RUM khi lưu toàn bộ không cần thiết; bảo đảm sampling không làm mất tín hiệu của lỗi quan trọng.
- Giới hạn cardinality của metric labels và tránh nhãn có giá trị tự do.
- Đặt retention theo mục đích điều tra, SLO và yêu cầu tuân thủ.
- Phân quyền dashboard, logs và traces theo service ownership và phân loại dữ liệu.
- Theo dõi chi phí ingest, lưu trữ, truy vấn và cảnh báo.

Thiếu telemetry làm khó điều tra, nhưng thu thập mọi thứ cũng không phải giải pháp. Nên bắt đầu từ câu hỏi vận hành và SLI, sau đó chọn metric, log, trace hoặc event cần thiết.

## 18. Mẫu thiết kế observability theo góc nhìn người dùng

Trước khi đưa một dịch vụ lên IDP, nhóm ứng dụng và nhóm nền tảng có thể thống nhất:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| User journeys | Những hành trình nào quan trọng với người dùng? |
| Success criteria | Thế nào là một request hoặc giao dịch thành công? |
| SLI/SLO | Availability, latency, correctness hoặc completion được đo ra sao? |
| Golden Signals | Traffic, errors, latency và saturation nào phù hợp? |
| Resource health | Node, Pod, container, database, queue và network được theo dõi ở đâu? |
| Dependency map | Những dependency nào ảnh hưởng trực tiếp đến hành trình? |
| Correlation | Service ID, environment, version, release và trace context được liên kết thế nào? |
| Synthetic/RUM | Có cần kiểm tra từ vị trí người dùng hoặc đo trải nghiệm client không? |
| Health summary | Quy tắc healthy, degraded, unavailable và unknown là gì? |
| Alerting | Cảnh báo nào phản ánh tác động người dùng; ai nhận và xử lý? |
| Dashboard | Người dùng có thể đi từ SLI đến trace, log và resource liên quan không? |
| Privacy/cost | Dữ liệu nhạy cảm, cardinality, sampling và retention được kiểm soát ra sao? |

Phân biệt sức khỏe tài nguyên với hành vi dịch vụ giúp nhóm không nhầm trạng thái kỹ thuật với kết quả người dùng nhận được. Khi IDP kết hợp SLI/SLO, tín hiệu hành trình, resource metrics và distributed tracing trong cùng ngữ cảnh dịch vụ, lập trình viên có thể phát hiện tác động sớm, điều tra đúng lớp và đưa ra quyết định vận hành dựa trên trải nghiệm thực tế.
