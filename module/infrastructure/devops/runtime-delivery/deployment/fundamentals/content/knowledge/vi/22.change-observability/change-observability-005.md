# Phân tách số đo theo phiên bản, môi trường và nhóm lưu lượng

Một lần triển khai có thể làm thay đổi hành vi của chỉ một nhóm request, một region hoặc một nhóm người dùng. Nếu dashboard chỉ hiển thị số liệu tổng hợp của toàn bộ service, lỗi của phiên bản mới có thể bị che khuất bởi lưu lượng lớn vẫn đang chạy trên phiên bản cũ. Ngược lại, một thay đổi ở môi trường staging có thể bị hiểu nhầm là vấn đề production nếu số liệu không được gắn rõ môi trường.

Để đánh giá một release chính xác, telemetry cần cho biết request đến từ phiên bản nào, chạy ở môi trường nào và thuộc nhóm lưu lượng nào. Những chiều phân tách này giúp so sánh phiên bản mới với baseline, nhận diện cohort bị ảnh hưởng, quan sát canary và quyết định tiếp tục, tạm dừng hoặc rollback.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào cách phân tách metric, log và trace theo version, environment và traffic cohort. Người học sẽ biết cách chọn nhãn có giá trị, thiết kế dashboard so sánh, đọc số liệu trong rollout, tránh cardinality quá cao và xây dựng promotion gate dựa trên bằng chứng có thể truy vết.

## 1. Vì sao cần phân tách số đo?

Metric tổng hợp trả lời câu hỏi hệ thống đang hoạt động ra sao ở mức toàn cục. Nhưng trong lúc rollout, toàn cục không phải lúc nào cũng phản ánh đúng tình trạng của phiên bản mới.

Ví dụ, một service có 100 instance:

- 90 instance chạy phiên bản 4.1.0 với error rate 0,2%.
- 10 instance chạy phiên bản 4.2.0 với error rate 4%.

Nếu gộp tất cả request và giả sử traffic mỗi instance tương đương, error rate toàn service chỉ khoảng 0,58%. Con số tổng thể có thể trông thấp, trong khi phiên bản mới đang có lỗi cao hơn đáng kể. Nếu không phân tách theo version, nhóm vận hành có thể mở rộng canary quá sớm.

Tương tự, metric trung bình toàn hệ thống có thể che giấu:

- Một region có latency cao hơn các region khác.
- Một nhóm tenant gặp lỗi do dữ liệu đặc thù.
- Một loại client gửi payload mà phiên bản mới xử lý sai.
- Một môi trường có cấu hình hoặc dependency khác.
- Một nhóm request mới được định tuyến qua canary.
- Một loại giao dịch có tỷ lệ thất bại tăng trong khi các giao dịch khác bình thường.

### 1.1. Ba chiều phân tách cốt lõi

| Chiều | Câu hỏi trả lời | Ví dụ giá trị |
|---|---|---|
| Version | Code hoặc artifact nào xử lý request? | 4.1.0, 4.2.0, image digest |
| Environment | Request chạy ở đâu? | development, test, staging, production |
| Traffic cohort | Request thuộc nhóm lưu lượng nào? | stable, canary, internal, mobile, tenant tier |

Ba chiều này có thể kết hợp với service, region, route, outcome và release ID. Tuy nhiên, không nên thêm mọi thuộc tính có sẵn vào mọi metric. Cần chọn dimensions đủ để phân tích mà không làm tăng cardinality hoặc lộ dữ liệu nhạy cảm.

### 1.2. Phân tách không thay thế số liệu tổng hợp

Dashboard vẫn cần hiển thị trạng thái tổng thể để phát hiện ảnh hưởng diện rộng. Các biểu đồ theo version, environment và cohort giúp giải thích phần nào tạo nên trạng thái tổng thể.

Một cách đọc hữu ích:

1. Xem SLI tổng thể để biết hệ thống có đang vi phạm SLO không.
2. Phân tách theo version để tìm khác biệt giữa bản mới và bản ổn định.
3. Phân tách theo cohort, region hoặc route để xác định phạm vi ảnh hưởng.
4. Đối chiếu log và trace để tìm nguyên nhân.
5. Đưa kết quả vào quyết định rollout.

## 2. Định nghĩa version identity nhất quán

Một request cần được gắn với phiên bản thực sự xử lý nó. Chỉ dùng tên tag có thể gây nhầm lẫn nếu tag bị ghi đè hoặc không duy nhất giữa service.

### 2.1. Những metadata version nên có

- Service name.
- Release version dễ đọc.
- Artifact digest hoặc immutable build identity.
- Build ID hoặc source revision khi cần điều tra.
- Deployment/release ID.
- Config revision nếu cấu hình có thể làm thay đổi hành vi.

Version label trên metric thường nên là giá trị ngắn, ổn định và dễ lọc. Digest đầy đủ có thể được lưu trong release metadata hoặc log/trace resource attribute; với metric, cân nhắc dùng version label ngắn gắn với release registry để tránh nhãn quá dài.

### 2.2. Không nhầm version khai báo với version thực tế

Deployment manifest có thể khai báo một image digest nhưng runtime có thể chưa cập nhật tất cả instance, hoặc một số instance cũ vẫn còn phục vụ request. Vì vậy, telemetry nên phản ánh identity của process/container đang thực sự xử lý request.

Sau deploy, đối chiếu:

- Desired image/version trong workload spec.
- Runtime-observed image identity.
- Version metadata do ứng dụng xuất ra.
- Release record và artifact digest đã được phê duyệt.

Nếu một instance báo version không khớp release record, cần điều tra trước khi coi rollout hoàn tất.

### 2.3. Version metadata phải đi xuyên qua telemetry

Version có thể được gắn ở:

- Metric resource attributes hoặc labels.
- Log fields.
- Trace resource attributes.
- Deployment event.
- Release annotation trên dashboard.
- Alert notification.

Tên trường nên thống nhất giữa các nguồn. Nếu metric dùng app_version, log dùng buildVersion và trace dùng service.revision, hệ thống phân tích cần một quy tắc mapping rõ ràng.

## 3. Phân tách theo environment

Môi trường xác định nơi workload chạy và các điều kiện vận hành xung quanh nó. Cùng một artifact có thể được deploy ở nhiều môi trường nhưng traffic, cấu hình, dependency và mức độ quan trọng khác nhau.

### 3.1. Environment label

Các giá trị thường gặp:

- development
- test hoặc integration
- staging hoặc pre-production
- production

Nên dùng tập giá trị chuẩn thay vì nhiều cách viết như prod, production, live và prd cùng tồn tại. Nếu tổ chức có region hoặc tenant environment riêng, cần định nghĩa rõ quan hệ giữa environment và deployment target.

### 3.2. Không so sánh trực tiếp các môi trường không tương đương

Staging có thể có ít replica hơn, dữ liệu nhỏ hơn, dependency sandbox hoặc traffic tổng hợp. Latency staging thấp hơn production không chứng minh production sẽ đạt cùng kết quả. Ngược lại, staging có thể chậm hơn do tài nguyên nhỏ nhưng không phản ánh code regression.

Khi so sánh:

- Xác định khác biệt về instance size và replica.
- Ghi config revision và feature flag.
- Ghi dependency version và topology.
- Xác định traffic là thật, replay hay synthetic.
- So sánh các chỉ số có cùng semantics.

Staging phù hợp để kiểm tra readiness và một số đặc tính hiệu năng; production canary mới cung cấp bằng chứng trên traffic và dependency production thực tế, nhưng cần giới hạn phạm vi và có guardrail.

### 3.3. Tách môi trường khỏi region

Environment và region là hai dimensions khác nhau. Ví dụ production ở ap-southeast-1 và production ở ap-southeast-2 vẫn thuộc cùng environment nhưng có topology và dependency riêng.

Không nên gộp region vào environment value như production-sg, production-au nếu hệ thống cần phân tích region độc lập. Dùng environment=production và region=ap-southeast-1 sẽ hỗ trợ lọc, nhóm và so sánh rõ hơn.

## 4. Định nghĩa traffic cohort

Traffic cohort là nhóm request được phân loại theo một quy tắc có ý nghĩa đối với rollout hoặc phân tích hành vi. Cohort có thể dựa trên cách định tuyến, loại client, đặc điểm nghiệp vụ hoặc nhóm người dùng.

### 4.1. Cohort theo rollout

Ví dụ:

- stable: request được phục vụ bởi phiên bản ổn định.
- canary: request được phân tuyến đến candidate.
- shadow: bản sao request gửi đến candidate, không trả response cho client.
- control: nhóm đối chứng giữ nguyên hành vi cũ.
- treatment: nhóm nhận thay đổi mới.

Không được gộp shadow với canary. Shadow xử lý bản sao request và response không được trả về client; canary xử lý request thật và response có thể ảnh hưởng người dùng. Tác động và cách diễn giải metric của hai nhóm khác nhau.

### 4.2. Cohort theo loại traffic

Có thể phân loại theo:

- web, mobile, partner API hoặc internal service.
- route hoặc API family.
- read, write hoặc background operation.
- loại giao dịch như create, update, checkout.
- tenant tier hoặc nhóm tính năng.
- synthetic check, replay hoặc user traffic.

Chỉ nên đưa cohort vào telemetry nếu nó giúp trả lời một câu hỏi vận hành hoặc nghiệp vụ cụ thể. Nếu một dimension chỉ phục vụ báo cáo không liên quan đến quyết định release, có thể giữ nó ở analytics/event store thay vì metric time series.

### 4.3. Cohort cần ổn định và có định nghĩa

Một cohort phải có quy tắc phân loại có thể tái tạo. Ví dụ, nếu cohort canary được xác định bởi route policy revision, release record cần lưu policy revision và thời điểm thay đổi.

Tránh đổi ý nghĩa của cohort giữa chừng. Nếu tỷ lệ canary thay đổi từ 5% lên 20%, tên cohort vẫn là canary nhưng cần ghi nhận traffic weight theo thời gian để giải thích số lượng request. Nếu thay đổi tiêu chí thành viên, cần version hóa cohort definition hoặc ghi rollout stage.

### 4.4. Tránh đưa định danh cá nhân vào label

Không dùng user ID, email, session ID, order ID hoặc raw tenant ID làm metric label. Các giá trị này tạo cardinality rất cao và có thể chứa dữ liệu nhạy cảm.

Nếu cần so sánh nhóm tenant hoặc user, hãy dùng cohort đã phân loại với số lượng giá trị giới hạn, ví dụ tenant_tier=standard/enterprise, client_type=web/mobile hoặc experiment_group=control/treatment. Phân tích từng entity nên dùng trace/log hoặc analytics store có quyền và retention phù hợp, không dùng nhãn metric không giới hạn.

## 5. Thiết kế dimensions và labels

Labels cho phép lọc và nhóm metric. Mỗi tổ hợp label có thể tạo một time series riêng, do đó thêm một dimension có nhiều giá trị sẽ làm tăng số series.

### 5.1. Bộ dimensions cơ bản

Một bộ labels tham khảo cho service triển khai:

| Dimension | Ví dụ | Cardinality dự kiến |
|---|---|---|
| service | orders-api | Thấp |
| environment | production, staging | Thấp |
| version | 4.1.0, 4.2.0 | Thấp đến trung bình |
| cohort | stable, canary, shadow | Thấp |
| region | ap-southeast-1 | Thấp |
| route | /orders, /checkout | Trung bình nếu chuẩn hóa |
| method | GET, POST | Thấp |
| outcome | success, client_error, server_error | Thấp |

Bộ nhãn thực tế cần điều chỉnh theo service. Không nhất thiết mọi metric đều có tất cả dimensions. Ví dụ, metric queue consumer có thể cần topic và consumer group; metric HTTP cần method và route.

### 5.2. Chuẩn hóa route

Không gắn URL cụ thể có ID vào label:

~~~text
/orders/847201
/orders/847202
~~~

Hãy chuẩn hóa thành route template:

~~~text
/orders/{order_id}
~~~

Điều này giữ thông tin endpoint mà không tạo một series cho mỗi order. Với route động hoặc GraphQL, cần định nghĩa nhóm operation có cardinality giới hạn.

### 5.3. Cardinality và chi phí

Số series có thể tăng theo tích số các dimensions. Ví dụ 5 service × 4 environment × 8 version × 3 cohort × 6 region × 20 route tạo ra tối đa 576.000 tổ hợp trước khi tính method, status và các labels khác. Không phải mọi tổ hợp đều tồn tại, nhưng ví dụ cho thấy labels kết hợp có thể tăng nhanh.

Biện pháp:

- Chỉ thêm label khi có use case rõ.
- Chuẩn hóa route và error class.
- Không dùng ID duy nhất hoặc timestamp làm label.
- Giới hạn tập giá trị của cohort.
- Tách dimension chi tiết sang log/trace.
- Theo dõi active series và ingestion cost.

### 5.4. Labels có giá trị rỗng hoặc không xác định

Nếu một số instance không xuất version hoặc environment, dashboard có thể tạo nhóm unknown và làm kết quả khó đọc. Cần bảo đảm metadata được cấu hình nhất quán khi khởi động workload.

Không tự gán giá trị mặc định có thể gây hiểu nhầm như production nếu không xác định được môi trường. Dùng giá trị unknown rõ ràng và tạo alert về thiếu metadata.

## 6. Những metric nên phân tách

Không phải metric nào cũng cần cùng dimensions. Hãy chọn theo loại tín hiệu và mục tiêu rollout.

### 6.1. Request rate

Request rate cho biết mỗi version/cohort đang nhận bao nhiêu traffic. Đây là mẫu số quan trọng khi đọc error rate và latency.

Ví dụ truy vấn Prometheus mang tính minh họa:

~~~promql
sum by (service, environment, version, cohort) (
  rate(http_requests_total[5m])
)
~~~

Nếu candidate chỉ nhận một lượng request rất nhỏ, số lỗi tuyệt đối thấp không đủ chứng minh tỷ lệ lỗi tốt. Cần xem cả request volume và error ratio.

### 6.2. Error rate

Error rate cần được tính theo nhóm có cùng semantics:

~~~promql
sum by (service, environment, version, cohort) (
  rate(http_requests_total{outcome="error"}[5m])
)
/
sum by (service, environment, version, cohort) (
  rate(http_requests_total[5m])
)
~~~

Query chỉ đúng nếu instrumentation gắn outcome nhất quán và bộ lọc error phản ánh định nghĩa lỗi của service. Cần phân biệt client error do input, server error, dependency failure và lỗi nghiệp vụ. Không phải mọi HTTP 4xx đều là lỗi của release.

### 6.3. Latency

Latency nên được theo dõi bằng histogram để có thể tổng hợp bucket giữa instance. Theo dõi p50, p95 và p99 theo version/cohort, nhưng luôn xem số request trong cửa sổ đo.

Ví dụ:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, version, cohort) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Không nên lấy trung bình các p95 riêng của từng instance để tạo p95 toàn service. Cần tổng hợp histogram bucket rồi mới tính quantile. Summary quantile thường không thể cộng gộp chính xác giữa instance theo cách histogram bucket làm được.

### 6.4. Saturation và tài nguyên

CPU, memory, thread pool, connection pool, queue depth, disk I/O và network saturation giúp giải thích vì sao latency hoặc error tăng.

Phân tách theo version và environment khi tài nguyên thực sự gắn với instance/version. Với database dùng chung, metric database không tự thuộc riêng một version; có thể liên kết qua client connection label, service identity hoặc trace, nhưng cần tránh gán sai nguyên nhân.

### 6.5. Business metrics

Một release có thể không làm HTTP error tăng nhưng làm tỷ lệ nghiệp vụ thành công giảm. Ví dụ:

- Checkout completion rate.
- Payment authorization success.
- Order creation success.
- Inventory reservation conflict.
- Tỷ lệ giao dịch bị từ chối theo lý do.

Business metric cần định nghĩa rõ numerator/denominator và cohort. Không nên dùng số lượng event thô nếu traffic giữa stable và canary khác nhau đáng kể.

## 7. So sánh stable và canary một cách công bằng

Canary analysis so sánh candidate với baseline để phát hiện regression trước khi mở rộng. So sánh cần tính đến quy mô và thành phần traffic.

### 7.1. So sánh tỷ lệ, không chỉ số lượng

Giả sử stable nhận 100.000 request với 200 lỗi, canary nhận 5.000 request với 30 lỗi:

- Stable error rate = 200 / 100.000 = 0,2%.
- Canary error rate = 30 / 5.000 = 0,6%.

Canary có ít lỗi tuyệt đối hơn nhưng tỷ lệ lỗi cao gấp ba. Vì vậy, dashboard cần hiển thị cả request volume, error count và error ratio.

### 7.2. Cửa sổ thời gian phải tương đương

So sánh stable và canary trong cùng time window hoặc các cửa sổ có điều kiện tải tương đương. Không nên so canary trong giờ cao điểm với baseline stable ở giờ thấp điểm mà không điều chỉnh.

Nên:

- Đồng bộ thời gian và timezone.
- Hiển thị thời điểm bắt đầu rollout và từng stage.
- So sánh các cửa sổ đủ dài để có mẫu đại diện.
- Loại trừ thời gian warm-up nếu metric chưa phản ánh steady state, nhưng vẫn theo dõi warm-up riêng.
- Ghi rõ cửa sổ đo và số mẫu.

### 7.3. Thành phần traffic có thể gây sai lệch

Canary có thể nhận traffic khác stable do:

- Route policy hoặc session affinity.
- Một số tenant được đưa vào canary có workload đặc thù.
- Mobile/web client có payload khác nhau.
- Region hoặc time zone khác.
- Canary chỉ nhận request đọc, trong khi stable nhận cả đọc và ghi.

Nếu traffic không tương đương, error rate tổng có thể không phải so sánh công bằng. Có thể phân tầng theo route, client type, region hoặc operation class, sau đó so sánh trong từng tầng.

### 7.4. Control và treatment

Với thử nghiệm có nhóm đối chứng, cần định nghĩa:

- Control: nhóm tiếp tục dùng hành vi/phiên bản hiện tại.
- Treatment: nhóm nhận thay đổi mới.
- Assignment rule: cách request hoặc user được gán vào nhóm.
- Exposure: nhóm thực sự nhận được thay đổi.
- Outcome: chỉ số được dùng để đánh giá.

Assignment nên ổn định trong thời gian thử nghiệm nếu nghiệp vụ cần nhất quán theo user/session. Nếu một người dùng lúc ở control, lúc ở treatment, dữ liệu có thể nhiễu hoặc trải nghiệm không nhất quán.

### 7.5. Cỡ mẫu và độ bất định

Một canary nhận rất ít request có thể chưa đủ dữ liệu để kết luận. Ví dụ 1 lỗi trên 20 request tạo ra tỷ lệ 5%, nhưng ước lượng còn biến động lớn. Cần xem số mẫu, khoảng thời gian, mức độ nghiêm trọng và đặc tính sự cố.

Không nên tiếp tục rollout chỉ vì chưa quan sát thấy lỗi khi traffic quá thấp. Có thể cần tăng thời gian quan sát, bổ sung synthetic checks hoặc test có kiểm soát. Với quyết định có tác động lớn, dùng phương pháp thống kê phù hợp để đánh giá chênh lệch và độ bất định thay vì dựa vào một ngưỡng tỷ lệ đơn lẻ.

## 8. Dashboard cho rollout

Một dashboard rollout nên giúp trả lời nhanh: phiên bản mới đang nhận bao nhiêu traffic, có khác baseline không, nhóm nào bị ảnh hưởng và có đủ bằng chứng để tiến bước tiếp theo không.

### 8.1. Bố cục dashboard gợi ý

| Khu vực | Nội dung |
|---|---|
| Release context | Release ID, service, artifact digest, version, config revision, stage |
| Traffic split | Request rate và tỷ lệ traffic theo stable/canary/shadow |
| Reliability | Error rate, timeout, availability và business success |
| Latency | p50/p95/p99 theo version và cohort |
| Saturation | CPU, memory, connection pool, queue và dependency |
| Segmentation | Region, route, client type và cohort |
| Change timeline | Deploy, scale, config change, traffic shift, pause và rollback |
| Decision | Gate pass/fail/inconclusive, owner và thời điểm đánh giá |

### 8.2. Luôn hiển thị denominator

Biểu đồ tỷ lệ cần hiển thị số request hoặc số giao dịch làm mẫu số. Một tỷ lệ 0% từ 3 request không có cùng ý nghĩa với 0% từ 300.000 request.

Với metric business, hiển thị cả số giao dịch đủ điều kiện, số thành công và tỷ lệ. Nếu một cohort không có đủ exposure, hiển thị trạng thái insufficient data thay vì tô màu xanh như đã đạt.

### 8.3. Đánh dấu sự kiện triển khai

Dashboard cần annotation cho:

- Deployment start/completion.
- Candidate version bắt đầu nhận traffic.
- Thay đổi traffic weight.
- Config hoặc feature flag revision.
- Migration start/completion.
- Pause, resume và rollback.

Annotation giúp liên hệ thay đổi với biến động metric. Nếu không có timeline, người phân tích có thể nhầm một đợt traffic tăng hoặc dependency incident với tác động của release.

### 8.4. Dashboard tổng thể và dashboard phân tích

Dashboard tổng thể cho on-call xem sức khỏe service và SLO. Dashboard rollout tập trung vào candidate/baseline, dimensions và quyết định release. Có thể liên kết hai dashboard để người vận hành chuyển từ tín hiệu tổng thể đến phân tích chi tiết.

## 9. Kết hợp metric, log và trace

Metric cho biết xu hướng và mức độ; log ghi lại sự kiện chi tiết; trace cho thấy đường đi của một request qua nhiều service. Ba nguồn cần chia sẻ metadata nhất quán để điều tra theo version/cohort.

### 9.1. Correlation fields

Log và trace có thể chứa:

- service.name
- service.version hoặc service.revision
- deployment.environment
- release.id
- artifact.digest
- traffic.cohort
- region
- trace_id và span_id
- route template hoặc operation name

Tên attribute cụ thể phụ thuộc telemetry convention. Nên chuẩn hóa schema và tránh tạo nhiều trường gần giống nhau cho cùng một ý nghĩa.

### 9.2. Metric-to-trace exemplars

Một số hệ thống hỗ trợ exemplar để liên kết một điểm đo histogram với trace mẫu. Khi p95 tăng ở candidate, operator có thể mở trace đại diện để xem dependency nào chậm hoặc đoạn code nào tạo latency.

Exemplar chỉ là mẫu, không phải toàn bộ request. Cần bảo đảm trace được lấy mẫu phù hợp và có metadata version/release để truy vết.

### 9.3. Sampling không được làm mất bằng chứng quan trọng

Head-based sampling có thể bỏ trace trước khi biết request có lỗi hay không. Tail-based sampling có thể ưu tiên giữ trace lỗi hoặc latency cao nhưng cần tài nguyên collector và chính sách rõ.

Trong rollout, có thể tăng sampling cho candidate hoặc giữ toàn bộ trace lỗi trong giới hạn cho phép. Cần tránh ghi payload nhạy cảm hoặc token vào trace attribute.

### 9.4. Log volume và version

Log debug của candidate có thể tăng đột biến. Theo dõi log volume theo version/cohort và cấu hình retention phù hợp. Không dùng version hoặc cohort làm lý do ghi thêm dữ liệu cá nhân; chỉ ghi metadata cần thiết.

## 10. Alert và rollout gate theo dimensions

Alert tổng thể có thể phát hiện sự cố rộng. Alert theo version/cohort phát hiện regression cục bộ trước khi nó ảnh hưởng toàn service.

### 10.1. Các loại điều kiện

- Error ratio của candidate cao hơn baseline quá ngưỡng.
- p95/p99 của candidate vượt SLO hoặc tăng so với stable.
- Business success rate của treatment giảm.
- Dependency saturation tăng khi candidate nhận traffic.
- Runtime version không khớp release record.
- Một cohort quan trọng không có telemetry hoặc thiếu sample.
- Shadow workload làm tăng primary latency hoặc downstream load.

### 10.2. Baseline và absolute threshold

Có thể dùng cả hai:

- **Absolute threshold:** candidate vượt giới hạn cố định như error budget hoặc latency SLO.
- **Relative threshold:** candidate xấu hơn stable baseline một mức được định nghĩa.

Chỉ dùng relative threshold có thể bỏ qua tình huống cả stable và candidate cùng xấu. Chỉ dùng absolute threshold có thể bỏ qua regression nhỏ nhưng có ý nghĩa khi baseline vốn rất tốt.

### 10.3. Trạng thái gate

Gate nên có ít nhất ba kết quả:

- **PASS:** dữ liệu đủ và mọi điều kiện bắt buộc đạt.
- **FAIL:** có vi phạm rõ ràng hoặc regression vượt ngưỡng.
- **INCONCLUSIVE:** thiếu mẫu, telemetry lỗi hoặc thời gian quan sát chưa đủ.

Inconclusive không nên tự động được coi là pass. Tùy chính sách, pipeline có thể pause và yêu cầu thêm thời gian hoặc kiểm tra.

### 10.4. Hysteresis và tránh alert dao động

Metric có thể dao động quanh ngưỡng. Có thể yêu cầu điều kiện vi phạm liên tục trong một khoảng thời gian, hoặc dùng ngưỡng mở/đóng khác nhau để tránh pause/resume liên tục.

Không nên kéo dài thời gian chờ đến mức che giấu một sự cố nghiêm trọng. Với lỗi bảo mật, mất dữ liệu hoặc business invariant bị vi phạm, có thể cần dừng ngay bất kể thời gian trung bình.

## 11. Bảo đảm chất lượng telemetry

Quyết định rollout chỉ đáng tin nếu dữ liệu đo đầy đủ, chính xác và đến đúng lúc.

### 11.1. Kiểm tra instrumentation

Trước rollout, xác minh:

- Mọi instance xuất service, version và environment.
- Cohort được gắn theo cùng quy tắc routing.
- Route được chuẩn hóa.
- Error outcome được phân loại nhất quán.
- Histogram bucket phù hợp với latency cần quan sát.
- Metric không thiếu hoặc bị duplicate.
- Clock và timestamp đồng bộ.

### 11.2. Missing telemetry

Nếu candidate không phát metric do lỗi instrumentation, dashboard có thể trống và bị hiểu nhầm là không có lỗi. Cần theo dõi telemetry freshness, scrape success, dropped samples và số instance đang xuất dữ liệu.

Một gate tốt phải kiểm tra cả metric chính và khả năng quan sát metric đó. Thiếu telemetry ở candidate là trạng thái inconclusive hoặc fail theo policy, không phải bằng chứng thành công.

### 11.3. Cardinality và label churn

Version thay đổi theo release là điều bình thường, nhưng nếu mỗi build tạo nhiều label khác nhau hoặc mỗi request có ID riêng, số series sẽ tăng nhanh. Cần:

- Giới hạn version label theo retention.
- Dọn series cũ theo chính sách lưu trữ.
- Tránh build ID duy nhất trên metric nếu không cần phân tích time series theo từng build.
- Đặt release ID chi tiết trong event/log/trace.
- Theo dõi active series, dropped samples và ingestion cost.

## 12. Ví dụ: đánh giá canary cho checkout-api

Giả sử checkout-api đang chạy phiên bản 6.3.2. Candidate 6.4.0 được mở canary 5% traffic production. Nhóm muốn đánh giá error rate, p95 latency và checkout completion.

### 12.1. Thiết lập cohort

- stable: 95% request tiếp tục đến 6.3.2.
- canary: 5% request được định tuyến đến 6.4.0.
- environment: production.
- region: ap-southeast-1 và ap-southeast-2.
- client_type: web và mobile.
- route: checkout operation được chuẩn hóa.

Không đưa user ID hoặc order ID vào metric labels. Nếu cần điều tra một giao dịch cụ thể, dùng trace ID hoặc log đã được kiểm soát.

### 12.2. Kết quả giả định trong một cửa sổ 15 phút

| Nhóm | Request | Error | Error rate | p95 latency | Checkout thành công |
|---|---:|---:|---:|---:|---:|
| Stable 6.3.2 | 120.000 | 240 | 0,20% | 420 ms | 98,4% |
| Canary 6.4.0 | 6.000 | 48 | 0,80% | 610 ms | 97,1% |

Canary có request volume nhỏ hơn nhưng error rate cao gấp bốn và p95 tăng 190 ms. Checkout completion cũng thấp hơn. Các tín hiệu này cho thấy candidate cần được điều tra trước khi tăng traffic.

### 12.3. Phân tầng thêm

Khi phân tách theo client_type và region, nhóm phát hiện:

- Web ở cả hai region có error rate gần baseline.
- Mobile ở ap-southeast-2 có timeout tăng.
- Trace cho thấy candidate gọi một dependency shipping chậm hơn ở region này.

Nếu chỉ xem metric tổng, nguyên nhân theo cohort/region có thể bị che khuất. Nhóm có thể pause rollout, kiểm tra dependency path và giữ stable phục vụ phần traffic còn lại.

Các số liệu trong ví dụ chỉ minh họa cách đọc dashboard, không phải ngưỡng khuyến nghị chung. Quyết định thực tế cần dựa trên SLO, số mẫu, mức độ lỗi và tác động nghiệp vụ.

## 13. Những lỗi thường gặp khi phân tách số đo

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ xem metric tổng service | Regression của candidate bị che khuất | Phân tách theo version và cohort |
| Gộp staging với production | Số liệu môi trường không tương đương | Environment label chuẩn |
| Dùng tag mutable làm version | Một version label có thể trỏ đến artifact khác | Gắn immutable release identity |
| Không ghi traffic weight | Khó giải thích thay đổi request volume | Ghi rollout stage/weight theo thời gian |
| Dùng user ID làm metric label | Cardinality tăng mạnh và rủi ro riêng tư | Cohort giới hạn; chi tiết dùng log/trace |
| So sánh số lỗi tuyệt đối | Cohort nhỏ có vẻ tốt dù tỷ lệ lỗi cao | Hiển thị denominator và ratio |
| So p95 trung bình của instance | Quantile tổng bị tính sai | Tổng hợp histogram bucket trước |
| So sánh traffic khác thành phần | Kết luận sai do mix shift | Phân tầng theo route/client/region |
| Không ghi config revision | Khó phân biệt code change với config drift | Gắn config metadata vào release |
| Gate coi thiếu metric là pass | Candidate không quan sát được vẫn được mở rộng | INCONCLUSIVE khi thiếu dữ liệu |
| Cohort definition thay đổi không ghi nhận | So sánh qua thời gian không nhất quán | Version hóa assignment/routing policy |
| Không gắn deployment annotation | Khó liên hệ metric với thay đổi | Ghi release timeline lên dashboard |

## 14. Checklist quan sát rollout theo dimensions

### Metadata

- [ ] Mỗi instance xuất service name, version và environment.
- [ ] Version gắn với artifact/release identity có thể truy vết.
- [ ] Config revision và rollout ID được ghi lại.
- [ ] Cohort có định nghĩa và assignment rule ổn định.
- [ ] Region, route và client type được chuẩn hóa khi cần.

### Metrics

- [ ] Request rate và denominator hiển thị theo version/cohort.
- [ ] Error rate được phân loại nhất quán.
- [ ] Latency histogram có bucket phù hợp.
- [ ] Saturation và dependency metric có thể đối chiếu.
- [ ] Business outcome được đo theo nhóm đủ điều kiện.
- [ ] Dashboard phân biệt stable, canary và shadow.

### Chất lượng dữ liệu

- [ ] Không có user/order/session ID trong metric labels.
- [ ] Cardinality và active series nằm trong giới hạn.
- [ ] Missing telemetry và scrape failure được phát hiện.
- [ ] Thời gian và cửa sổ so sánh nhất quán.
- [ ] Cohort sample size được hiển thị.
- [ ] Config, routing và deployment events có annotation.

### Rollout decision

- [ ] Baseline và absolute threshold được xác định trước.
- [ ] Gate có PASS, FAIL và INCONCLUSIVE.
- [ ] Regression được xem theo version và cohort.
- [ ] Có owner xử lý alert và quyết định pause/rollback.
- [ ] Kết quả được lưu cùng release evidence.

## 15. Đo lường chất lượng change observability

Một số chỉ số có thể dùng để đánh giá chính hệ thống quan sát thay đổi:

- **Version attribution coverage:** tỷ lệ request/metric có version hợp lệ.
- **Environment attribution coverage:** tỷ lệ telemetry có environment chuẩn.
- **Cohort attribution coverage:** tỷ lệ request thuộc đúng cohort theo routing policy.
- **Telemetry freshness:** độ trễ từ lúc phát sinh đến lúc metric có thể truy vấn.
- **Missing series rate:** tỷ lệ instance hoặc cohort không xuất metric bắt buộc.
- **Cardinality growth:** mức tăng active time series theo release.
- **Canary decision latency:** thời gian cần để có đủ dữ liệu cho quyết định.
- **Segmentation detection rate:** số regression chỉ xuất hiện ở một version/cohort được phát hiện trước khi mở rộng.
- **Runtime version mismatch count:** số instance báo version không khớp release record.
- **Gate inconclusive rate:** tỷ lệ lần đánh giá không đủ bằng chứng để kết luận.

Các chỉ số này giúp phát hiện khi telemetry không đủ tốt để hỗ trợ release decision. Ví dụ, version attribution coverage thấp khiến dashboard so sánh thiếu tin cậy dù metric tổng vẫn có dữ liệu.

## 16. Kết luận

Phân tách số đo theo version, environment và traffic cohort giúp nhận diện tác động của một release trong khi nhiều phiên bản hoặc nhóm request cùng tồn tại. Version cho biết code nào xử lý request; environment mô tả điều kiện triển khai; cohort cho biết request thuộc nhóm routing hoặc nghiệp vụ nào. Kết hợp thêm region, route và client type có thể khoanh vùng regression cụ thể.

Thiết kế telemetry cần cân bằng khả năng phân tích với cardinality, quyền riêng tư và độ tin cậy của dữ liệu. Dashboard nên hiển thị request volume, denominator, tỷ lệ lỗi, latency, business outcome và timeline thay đổi. Rollout gate cần phân biệt pass, fail và inconclusive; khi thiếu mẫu hoặc thiếu telemetry, không nên coi đó là bằng chứng thành công. Khi metric, log, trace và release metadata dùng chung identity, đội ngũ có thể đánh giá candidate, pause hoặc rollback dựa trên tác động quan sát được thay vì số liệu tổng hợp dễ che khuất vấn đề.
