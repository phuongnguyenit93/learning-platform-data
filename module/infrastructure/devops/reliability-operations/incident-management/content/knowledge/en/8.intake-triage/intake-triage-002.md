# Xác minh triệu chứng có xảy ra thực tế hay không

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Tiếp nhận và đánh giá

Một cảnh báo chuyển sang trạng thái firing không tự động chứng minh người dùng đang gặp sự cố. Một biểu đồ tăng đột biến có thể phản ánh lỗi thật, dữ liệu bị trễ, bộ đếm vừa reset, một nhóm request rất nhỏ hoặc quy tắc đo chưa phù hợp. Ngược lại, dashboard tổng thể vẫn xanh trong khi một khu vực, một tenant hoặc một hành trình quan trọng đang thất bại.

Trong quản lý sự cố, người tiếp nhận cần kiểm chứng **triệu chứng được mô tả có thực sự xảy ra, xảy ra ở đâu, với ai, trong khoảng thời gian nào và bằng chứng nào hỗ trợ kết luận đó**. Việc này giúp đội ứng phó phân biệt sự suy giảm thực tế với nhiễu đo lường, đồng thời nhận ra khi hệ thống quan sát đang mất khả năng nhìn thấy dịch vụ.

Bài học này nằm trong năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Xác minh triệu chứng tạo ra nền tảng dữ kiện đáng tin cậy cho các quyết định tiếp theo.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Viết một mô tả triệu chứng có thể kiểm chứng, xác định rõ hành vi, đối tượng, môi trường, phạm vi và thời gian.
2. Phân biệt sự cố thật, cảnh báo hợp lệ nhưng chưa có ảnh hưởng người dùng được xác nhận, cảnh báo sai do đo lường và khoảng trống quan sát.
3. Kiểm tra ý nghĩa metric, cửa sổ thời gian, mẫu số, độ mới, độ liên tục và cách tổng hợp dữ liệu.
4. Đối chiếu metrics với logs, traces, synthetic monitoring, real-user monitoring và phản hồi từ người dùng.
5. Đánh giá bằng chứng theo phân đoạn và baseline, tránh để số liệu tổng hợp che khuất nhóm bị ảnh hưởng.
6. Ghi kết luận cùng mức độ tin cậy, dữ kiện chưa biết và bước kiểm chứng kế tiếp.

## 2. Một triệu chứng cần được mô tả như thế nào?

Một câu như “dịch vụ chậm” chưa đủ để kiểm chứng. Hãy chuyển nó thành một phát biểu có thể quan sát:

- **Ai hoặc thành phần nào:** người dùng thật, synthetic probe, workload nội bộ hay một dịch vụ downstream.
- **Làm gì:** đăng nhập, tìm kiếm, tạo đơn, thanh toán, đọc API hoặc xử lý message.
- **Kỳ vọng là gì:** phản hồi thành công, độ trễ dưới ngưỡng, dữ liệu được cập nhật trong thời hạn.
- **Thực tế quan sát được:** timeout, mã lỗi, kết quả sai, request bị mất hoặc độ trễ tăng.
- **Ở đâu và khi nào:** production/staging, region, tenant, phiên bản, endpoint và khoảng thời gian có múi giờ.
- **Tần suất và quy mô:** số lần thử, số lần thất bại, tổng lưu lượng, tỷ lệ và nhóm bị ảnh hưởng.

Ví dụ:

| Mô tả mơ hồ | Mô tả có thể kiểm chứng |
|---|---|
| “Login đang lỗi” | “Từ 09:12 đến 09:18 ICT, request đăng nhập production tại region ap-southeast-1 có tỷ lệ HTTP 401 tăng từ mức nền khoảng 0,4% lên 12%; cần xác minh theo tenant và phiên bản ứng dụng.” |
| “API rất chậm” | “Trong cửa sổ 5 phút kết thúc lúc 09:18 ICT, p95 của endpoint tạo đơn tăng từ 350 ms lên 2,4 s; tổng số request và phân bố theo region đang được kiểm tra.” |
| “Monitoring chết” | “Các target của nhóm checkout không có mẫu scrape mới trong 6 phút; trạng thái dịch vụ chưa thể xác nhận từ nguồn metrics này.” |

Mô tả thứ ba cố ý không kết luận dịch vụ hỏng. Nó nêu chính xác điều đang biết: nguồn quan sát không cung cấp dữ liệu mới.

### Phân biệt năm trạng thái

| Trạng thái đánh giá | Ý nghĩa | Hành động |
|---|---|---|
| **Symptom confirmed** | Có bằng chứng đủ mạnh rằng hành vi ngoài dự kiến đã xảy ra | Ghi phạm vi và chuyển tiếp cho điều tra/ứng phó |
| **Symptom likely** | Có nhiều dấu hiệu nhất quán nhưng còn thiếu một phép xác minh quan trọng | Tiếp tục thu thập bằng chứng; giữ đánh giá tạm thời |
| **Not observed yet** | Đã kiểm tra trong phạm vi cụ thể nhưng chưa thấy triệu chứng | Ghi rõ phạm vi, thời gian và giới hạn phép kiểm tra |
| **Measurement/alert artifact** | Điều kiện cảnh báo xuất phát từ lỗi truy vấn, dữ liệu hoặc cách đo | Ghi bằng chứng, sửa/định tuyến vấn đề monitoring theo quy trình |
| **Observability gap** | Không đủ dữ liệu đáng tin cậy để xác nhận hoặc bác bỏ triệu chứng | Escalate khoảng trống quan sát; tìm nguồn độc lập |

“Không quan sát thấy” không đồng nghĩa “không xảy ra”. Một phép thử chỉ bao phủ một region, một tài khoản hoặc một loại request không thể bác bỏ vấn đề ở những phân đoạn khác. Tương tự, cảnh báo có thể đúng về mặt kỹ thuật — ví dụ CPU vượt ngưỡng — nhưng chưa chứng minh hành trình người dùng bị suy giảm. Hãy ghi riêng **tính hợp lệ của điều kiện alert** và **sự tồn tại của triệu chứng dịch vụ**.

## 3. Quy trình xác minh có hệ thống

### Bước 1 — Chốt phát biểu cần kiểm chứng

Viết một câu ngắn theo cấu trúc:

> Trong [khoảng thời gian], [đối tượng/phân đoạn] thực hiện [hành vi] tại [môi trường/vị trí] gặp [kết quả thực tế], khác với [kỳ vọng/baseline].

Gắn phát biểu đó với alert ID, ticket hoặc báo cáo người dùng. Nếu có nhiều triệu chứng, tách chúng thành các phát biểu riêng. Ví dụ, “login thất bại” và “trang chủ tải chậm” có thể liên quan nhưng cần được xác minh độc lập trước khi gộp.

### Bước 2 — Đọc đúng ý nghĩa của phép đo

Trước khi tin một biểu đồ, xác định:

- Metric đo **điều gì**, đơn vị nào và được tạo ở đâu.
- Metric là counter, gauge, histogram hay summary.
- Nhãn nào xác định service, endpoint, region, status code, tenant hoặc phiên bản.
- Giá trị là tổng, trung bình, tỷ lệ, percentile hay tốc độ thay đổi.
- Cửa sổ đánh giá và ngưỡng alert là gì; alert cần bao nhiêu lần đánh giá liên tiếp.
- Dữ liệu thiếu được xem là zero, null, stale hay firing theo cấu hình.
- Query có loại trừ request bị hủy, health check hoặc traffic nội bộ hay không.

Ví dụ, “số lỗi tăng” có thể chỉ là tổng số lỗi tăng do lưu lượng tăng. “Tỷ lệ lỗi tăng” lại có thể dao động mạnh khi chỉ có vài request. Cần xem đồng thời số lỗi tuyệt đối, tổng request và tỷ lệ.

### Bước 3 — Xác minh dữ liệu còn mới và liên tục

Kiểm tra timestamp của mẫu mới nhất, khoảng trống scrape, độ trễ ingest, trạng thái exporter/collector và thay đổi nhãn. Với counter, xem có reset do process restart hoặc thay đổi instance không. Với gauge, xác định nguồn có ngừng cập nhật nhưng vẫn giữ giá trị cũ hay không.

Nếu một chuỗi dữ liệu biến mất, đừng tự thay giá trị thiếu bằng zero. Zero có nghĩa đã đo và không có sự kiện; missing có nghĩa không có phép đo đáng tin cậy. Hai trạng thái này dẫn đến kết luận khác nhau.

Cũng cần kiểm tra đồng hồ giữa máy chủ, collector và hệ thống lưu trữ. Sự lệch thời gian có thể khiến log, trace và metric dường như không liên quan dù chúng nói về cùng một request.

### Bước 4 — Tìm bằng chứng độc lập

Đối chiếu ít nhất một nguồn có cơ chế thu thập khác với nguồn đã kích hoạt cảnh báo, nếu có thể:

- Metric dịch vụ với synthetic check từ bên ngoài.
- Dashboard với log có request ID.
- Trace downstream với báo cáo lỗi từ client.
- Monitoring nội bộ với phản hồi hỗ trợ khách hàng.
- Health endpoint với một giao dịch nghiệp vụ được kiểm soát.

Hai dashboard dùng cùng một collector và cùng một metric không phải hai nguồn độc lập. Một alert và biểu đồ dựng từ chính query đó cũng không phải hai xác nhận riêng biệt.

### Bước 5 — Phân đoạn để tránh che khuất

So sánh theo các chiều phù hợp: region, availability zone, tenant, phiên bản, endpoint, loại client, phương thức xác thực hoặc nhóm request. Kiểm tra cả nhóm thành công và nhóm thất bại để tìm điểm khác biệt.

Số liệu toàn hệ thống có thể vẫn tốt khi một phân đoạn nhỏ bị lỗi. Ví dụ, 2% request toàn cầu có thể thất bại, nhưng toàn bộ request tại một region hoặc một nhóm khách hàng lại thất bại 100%. Khi phân đoạn, cần bảo vệ dữ liệu nhạy cảm và tránh tạo truy vấn cardinality quá lớn làm hệ thống quan sát quá tải.

### Bước 6 — Tái hiện có kiểm soát khi cần

Nếu phép kiểm tra có thể thực hiện an toàn, thử lại đúng hành trình, endpoint, region và điều kiện liên quan. Ghi request ID, thời gian, kết quả, latency và môi trường. Ưu tiên synthetic hoặc tài khoản kiểm thử được phê duyệt. Không tạo tải lớn, không chạy thử nghiệm phá hoại trên production, không lặp giao dịch có thể phát sinh thanh toán/đơn hàng thật và không dùng payload chứa dữ liệu cá nhân.

Một lần thử thành công chỉ chứng minh lần thử đó thành công. Nó không bác bỏ lỗi gián đoạn, lỗi theo tenant hoặc lỗi xuất hiện ở tải cao. Nếu cần kiểm tra có tác động, chuyển cho owner có quyền và runbook phù hợp.

### Bước 7 — Kết luận có giới hạn và đặt bước tiếp theo

Ghi trạng thái đánh giá, bằng chứng ủng hộ, bằng chứng trái chiều, phạm vi đã kiểm tra, khoảng trống còn lại và người chịu trách nhiệm kiểm tra tiếp. Đặt thời điểm xem xét lại nếu tín hiệu đang thay đổi.

Không chờ mọi điều chưa biết được giải quyết mới báo cáo. Khi ảnh hưởng có khả năng nghiêm trọng, chuyển thông tin tạm thời cho Incident Commander theo quy trình, ghi rõ phần nào là dữ kiện và phần nào là giả thuyết.

## 4. Kiểm chứng metrics: tránh đọc sai số liệu

### Tỷ lệ lỗi cần có mẫu số

Giả sử hệ thống có metric counter tổng số request theo status code. Hai đại lượng cần xem cùng lúc là tốc độ request lỗi và tốc độ tất cả request:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Có thể tính tỷ lệ bằng cách chia hai đại lượng tương ứng. Tên metric và nhãn trong ví dụ chỉ mang tính minh họa; hệ thống thực tế có thể dùng metric hoặc label khác.

Nếu lỗi tăng từ 1 lên 10 request mỗi phút nhưng tổng lưu lượng tăng từ 100 lên 10.000 request mỗi phút, tỷ lệ lỗi đã giảm. Ngược lại, 5 lỗi trên 5 request là 100% nhưng chưa cho biết quy mô tác động. Luôn ghi cả số lượng, mẫu số và tỷ lệ.

### Percentile cần được đọc cùng lưu lượng

Với histogram, truy vấn p95 có thể có dạng:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Percentile ở lưu lượng rất thấp có thể biến động mạnh. Nếu một cửa sổ chỉ có vài request, p95 không đại diện ổn định cho trải nghiệm của số đông. Kiểm tra request count, phân bố latency và nhiều cửa sổ liên tiếp. Đừng thay p95 bằng trung bình một cách máy móc; trung bình cũng có thể che khuất nhóm request chậm.

### Kiểm tra counter reset và khoảng trống dữ liệu

Counter có thể quay về giá trị thấp sau khi process khởi động lại. Dùng hàm tính rate phù hợp với hệ thống metrics để xử lý reset; quan sát restart và số instance cùng thời điểm. Một đường biểu đồ tụt về zero đột ngột có thể là restart hoặc mất dữ liệu, không nhất thiết là lưu lượng thực sự biến mất.

Đối với dữ liệu được tổng hợp từ nhiều instance, kiểm tra xem query đã tổng hợp đúng chiều hay chưa. Tính rate sau khi cộng các counter có thể tạo kết quả sai khi counter reset riêng lẻ; với Prometheus, thông thường cần áp dụng rate trên từng chuỗi trước rồi mới sum.

### Đọc cảnh báo theo cửa sổ và điều kiện kích hoạt

Một alert có thể yêu cầu điều kiện vượt ngưỡng trong nhiều lần đánh giá, có thời gian pending, hoặc dùng cửa sổ dài hơn biểu đồ đang mở. Hãy kiểm tra rule gốc, thời điểm bắt đầu firing, thời điểm dữ liệu được ghi nhận và thời điểm notification đến người trực. Điều này giúp phân biệt sự cố bắt đầu muộn với cảnh báo được gửi muộn.

## 5. Đối chiếu logs, traces và monitoring người dùng

| Nguồn | Có thể xác nhận điều gì? | Giới hạn cần nhớ |
|---|---|---|
| **Metrics** | Xu hướng, tỷ lệ, khối lượng, độ trễ, saturation | Tổng hợp có thể che khuất phân đoạn; metric có thể stale hoặc sai nhãn |
| **Application logs** | Lỗi cụ thể, exception, request ID, thông điệp nghiệp vụ | Log có thể bị sampling, drop, redact hoặc ghi không đồng nhất |
| **Distributed traces** | Request đi qua service nào, span nào chậm/lỗi | Sampling có thể bỏ qua trace lỗi; thiếu trace không chứng minh không có lỗi |
| **Synthetic monitoring** | Một hành trình kiểm thử từ vị trí và điều kiện đã định | Không đại diện toàn bộ người dùng, tenant, thiết bị hay tải |
| **Real-user monitoring (RUM)** | Trải nghiệm thực trên client và phân đoạn người dùng | Phụ thuộc SDK, consent, sampling, mạng client và chất lượng dữ liệu |
| **Support/user reports** | Hành vi mà người dùng thực sự gặp | Thường thiếu request ID, thời gian chính xác hoặc mẫu số |

Khi dùng logs, tìm theo khoảng thời gian và mã tương quan; đối chiếu event time với ingestion time. Tránh kết luận từ một dòng log rời rạc nếu chưa xác định request có thất bại ở phía client hay đã được retry thành công.

Khi dùng traces, xem cả span cha và span con. Một span timeout ở downstream có thể là nơi lỗi bộc lộ, trong khi nguyên nhân lại nằm ở pool kết nối, DNS hoặc phụ thuộc xa hơn. Ghi trace ID và span ID để người điều tra có thể mở lại bằng chứng. Nếu trace sampling không giữ lại lỗi, tìm logs hoặc metrics bổ sung thay vì coi “không tìm thấy trace” là bằng chứng phủ định.

Synthetic probe cần được đọc theo vị trí, tần suất, phiên bản script, DNS resolver, credential kiểm thử và trạng thái runner. Một runner lỗi có thể khiến mọi probe trên runner đó thất bại. Một probe đơn lẻ lỗi nhưng các điểm đo độc lập đều thành công có thể là sự cố đường đo; vẫn cần xác minh trước khi bỏ qua.

## 6. Baseline, đối chứng và phạm vi thời gian

Không phải dịch vụ nào cũng có cùng một ngưỡng “bình thường”. So sánh với baseline phù hợp:

- Cùng ngày trong tuần và thời điểm nếu traffic có chu kỳ.
- Cùng region hoặc nhóm tenant tương đương.
- Cùng phiên bản ứng dụng và loại request.
- Khoảng thời gian ngay trước sự kiện, nhưng tránh dùng một giai đoạn vốn đã suy giảm làm baseline.
- SLO/SLI đã công bố, nếu có, và ngưỡng vận hành của đội.

Dùng cả cửa sổ ngắn để phát hiện thay đổi nhanh và cửa sổ dài để nhận ra xu hướng. Đánh dấu thời điểm deploy, thay đổi cấu hình, chuyển traffic, bảo trì hoặc thay đổi quy tắc đo. Sự trùng nhau về thời gian là đầu mối điều tra, không tự chứng minh quan hệ nhân quả.

### Chuẩn hóa thời gian

Lưu thời gian sự kiện ở UTC hoặc kèm múi giờ rõ ràng. Phân biệt:

- **Event time:** thời điểm request hoặc sự kiện thực sự xảy ra.
- **Ingestion time:** thời điểm hệ thống observability nhận dữ liệu.
- **Alert time:** thời điểm rule đánh giá điều kiện và chuyển trạng thái.
- **Notification time:** thời điểm người trực nhận được thông báo.

Khi so sánh các nguồn, dùng một khoảng thời gian thống nhất và tính đến độ trễ ingest. Nếu log đến muộn 90 giây, một tìm kiếm chỉ lấy dữ liệu mới nhất có thể bỏ qua chính request liên quan.

## 7. Ma trận quyết định sau khi xác minh

| Bằng chứng | Đánh giá | Việc nên làm |
|---|---|---|
| Nhiều nguồn độc lập cùng xác nhận hành vi lỗi trong một phạm vi | Symptom confirmed | Chuyển tiếp với phạm vi và mốc thời gian đã xác nhận |
| Một nguồn đáng tin cho thấy lỗi, nguồn khác chưa đủ dữ liệu | Symptom likely hoặc observability gap | Giữ đánh giá tạm thời, tìm phép đo độc lập |
| Alert firing nhưng query sai đơn vị/nhãn hoặc dữ liệu stale | Measurement/alert artifact có bằng chứng | Ghi lại nguyên nhân của tín hiệu; chuyển owner monitoring |
| Chỉ một probe lỗi, các probe khác khỏe và runner có vấn đề | Có thể là lỗi phép đo; cần kiểm chứng runner | Kiểm tra runner, lặp probe an toàn và theo dõi hành trình thật |
| Metrics ổn nhưng báo cáo người dùng nhất quán theo một tenant | Symptom likely/confirmed theo bằng chứng người dùng và kiểm tra mục tiêu | Phân đoạn theo tenant và client, không dựa vào aggregate |
| Không có metrics, logs cũng mất, người dùng báo lỗi | Observability gap kèm tín hiệu ảnh hưởng | Escalate cả khả năng sự cố dịch vụ lẫn mất telemetry |

Chỉ gắn nhãn **false positive** khi có bằng chứng cho thấy điều kiện alert không phản ánh hiện tượng mà rule được thiết kế để phát hiện, chẳng hạn query dùng sai đơn vị hoặc dữ liệu stale bị hiểu thành giá trị hiện tại. Nếu metric đúng nhưng chưa thấy ảnh hưởng người dùng, hãy mô tả chính xác: “điều kiện metric đã xảy ra, chưa xác nhận suy giảm hành trình”. Cách ghi này giữ lại thông tin hữu ích cho SRE và người sở hữu SLO.

## 8. Tình huống thực hành

### Tình huống A — p95 tăng mạnh trên một cửa sổ rất ít request

Alert báo p95 của endpoint tìm kiếm tăng từ 400 ms lên 4 giây. Khi kiểm tra:

- Cửa sổ 5 phút chỉ có 3 request.
- Một request là synthetic probe từ một runner có DNS lookup bất thường.
- Các request còn lại và RUM không cho thấy latency tăng.
- Request count toàn hệ thống thấp hơn nhiều so với giờ cao điểm.

**Kết luận hợp lý:** phép đo p95 trong cửa sổ ít mẫu chưa đại diện cho trải nghiệm chung; có một probe bất thường cần điều tra. Chưa có đủ bằng chứng để khẳng định dịch vụ tìm kiếm suy giảm trên diện rộng. Ghi rõ probe, runner, trace ID, số mẫu và tiếp tục theo dõi bằng nguồn độc lập.

Không nên đóng alert chỉ vì RUM đang ổn: endpoint có thể có lỗi ở nhóm người dùng chưa được lấy mẫu. Cũng không nên mở incident diện rộng chỉ dựa trên một percentile với ba mẫu.

### Tình huống B — dashboard toàn cầu xanh nhưng một phân đoạn đăng nhập thất bại

Alert tổng thể về HTTP 5xx không firing. Support nhận nhiều báo cáo khách hàng tại region eu-west-1 không đăng nhập được. Điều tra ban đầu cho thấy:

- Request count toàn cầu vẫn bình thường.
- Một nhóm tenant tại eu-west-1 có tỷ lệ HTTP 401 tăng mạnh.
- Lỗi bắt đầu sau khi một phiên bản client mới được phát hành cho nhóm đó.
- Synthetic dùng tài khoản kiểm thử toàn cầu vẫn thành công.

**Kết luận hợp lý:** có triệu chứng thật trong một phân đoạn, dù dashboard 5xx tổng thể không phát hiện. Cần xác minh ý nghĩa của 401 trong luồng đăng nhập, phân đoạn tenant/phiên bản và hành vi client. Synthetic chưa bao phủ đúng nhóm chịu ảnh hưởng nên không bác bỏ báo cáo người dùng.

### Tình huống C — metrics biến mất cùng lúc người dùng báo lỗi

Các target checkout không có scrape mới trong 7 phút. Cùng lúc, đội hỗ trợ báo khách không hoàn tất được đơn hàng. Logs ứng dụng cũng có khoảng trống ingest.

**Kết luận hợp lý:** trạng thái dịch vụ chưa thể xác minh từ observability hiện có; có tín hiệu ảnh hưởng độc lập từ người dùng. Ghi đây là observability gap và báo điều phối theo mức rủi ro. Kiểm tra collector, network và nguồn đo thay thế. Không chuyển giá trị missing thành zero hoặc đóng cảnh báo là đã khôi phục.

## 9. Mẫu ghi nhận bằng chứng

Dùng mẫu ngắn sau trong incident ticket. Mỗi mục cần liên kết tới truy vấn hoặc nguồn dữ liệu có quyền truy cập:

~~~yaml
symptom_statement: "Checkout production timeout tại region ap-southeast-1"
time_window:
  start: "2026-12-01T02:12:00Z"
  end: "2026-12-01T02:18:00Z"
  timezone_display: "ICT (UTC+7)"
scope_checked:
  environment: production
  region: ap-southeast-1
  journey: checkout
observations:
  - source: "HTTP metrics"
    finding: "Timeout rate tăng; request count và denominator đã được kiểm tra"
    evidence_link: "URL dashboard/query trong incident thực tế"
  - source: "Synthetic"
    finding: "Hai lần kiểm tra độc lập thất bại"
    evidence_link: "URL probe result"
contradicting_evidence:
  - "Các region khác chưa thấy cùng triệu chứng"
assessment: symptom_confirmed
confidence: medium
limitations:
  - "Chưa xác định được toàn bộ tenant bị ảnh hưởng"
next_check:
  owner: "On-call checkout"
  action: "Phân đoạn theo tenant và đối chiếu trace ID"
  due: "Theo nhịp cập nhật incident"
~~~

Các giá trị trong mẫu chỉ minh họa cấu trúc. Thay thời gian, môi trường, đường dẫn và người phụ trách bằng dữ liệu của incident thật; không sao chép thông tin giả định vào hồ sơ vận hành.

Khi báo cáo bằng lời, có thể dùng cấu trúc:

> “Đã xác nhận [triệu chứng] trong [phạm vi] từ [thời điểm]. Bằng chứng gồm [nguồn 1] và [nguồn 2]. [Nguồn/nhóm] chưa được kiểm tra hoặc cho kết quả khác. Đánh giá hiện tại là [trạng thái, confidence]. Bước tiếp theo là [phép kiểm chứng], owner [vai trò].”

## 10. Những lỗi suy luận cần tránh

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Alert firing nghĩa là outage | Alert đo một điều kiện cụ thể, không phải toàn bộ trải nghiệm | Xác minh triệu chứng và ảnh hưởng riêng |
| Dashboard xanh nghĩa là không có lỗi | Aggregate và sampling có thể che khuất phân đoạn | Chia theo region, tenant, endpoint và client |
| Không có log/trace nghĩa là request không lỗi | Có thể sampling, ingest lag hoặc collector mất dữ liệu | Kiểm tra chất lượng pipeline và nguồn khác |
| Tỷ lệ lỗi cao luôn có tác động lớn | Mẫu số có thể rất nhỏ | Xem request count, tỷ lệ và tầm quan trọng hành trình |
| Một lần thử thành công bác bỏ incident | Lỗi có thể gián đoạn hoặc chỉ xảy ra trong điều kiện cụ thể | Lặp phép thử an toàn và phân đoạn đúng |
| Hai biểu đồ cùng tăng là hai bằng chứng độc lập | Chúng có thể dùng cùng nguồn và cùng query | Xác định nguồn gốc dữ liệu của từng phép đo |
| Tương quan với deploy chứng minh deploy gây lỗi | Có thể có thay đổi khác hoặc trùng hợp | Ghi thành giả thuyết và kiểm tra bằng chứng |
| Dữ liệu missing được coi là zero | Missing không nói gì về giá trị thực | Giữ trạng thái unknown/stale và điều tra telemetry |
| Đóng alert khi hết firing | Alert có thể tự hồi phục trong khi hành trình còn lỗi | Xác minh hành vi người dùng và tiêu chí phục hồi |

## 11. Bài tập tự kiểm tra

**Câu 1.** Alert báo CPU 95% trong 10 phút. Dashboard request latency và error rate vẫn bình thường. Bạn có thể kết luận dịch vụ đang outage không?

**Gợi ý:** Chưa. Alert chứng minh điều kiện CPU theo rule đã xảy ra nếu dữ liệu hợp lệ. Cần xem saturation ảnh hưởng tới workload nào, xu hướng, hàng đợi, latency, lỗi và SLO. Đây có thể là rủi ro sắp xảy ra hoặc vấn đề hiệu năng nội bộ chưa tạo triệu chứng người dùng.

**Câu 2.** Một dashboard cho thấy error rate 0%, nhưng timestamp của mẫu cuối cùng cách đây 12 phút. Điều này có xác nhận dịch vụ khỏe không?

**Gợi ý:** Không. Giá trị cũ không phải quan sát hiện tại. Ghi nhận dữ liệu stale, kiểm tra collector và đối chiếu nguồn khác.

**Câu 3.** Synthetic đăng nhập thành công ở ba region, nhưng khách hàng của một tenant báo lỗi liên tục. Bước tiếp theo là gì?

**Gợi ý:** Kiểm tra tenant, loại credential, phiên bản client, policy và đường định tuyến của tenant đó. Synthetic chỉ đại diện cho tài khoản và đường đi đã cấu hình.

**Câu 4.** Alert 5xx tăng ngay sau deploy. Có nên thông báo “deploy gây outage” không?

**Gợi ý:** Chưa. Có thể nói “5xx tăng sau thời điểm deploy; deploy là một giả thuyết đang được kiểm chứng”. Đối chiếu phiên bản, instance mới/cũ, request path và thay đổi đồng thời.

## 12. Checklist hoàn tất xác minh

- [ ] Đã viết phát biểu triệu chứng có đối tượng, hành vi, phạm vi và thời gian.
- [ ] Đã phân biệt tính hợp lệ của alert với việc triệu chứng dịch vụ có thực sự xảy ra.
- [ ] Đã kiểm tra metric, đơn vị, nhãn, cửa sổ, ngưỡng và mẫu số.
- [ ] Đã xác minh độ mới, khoảng trống, reset và độ trễ ingest của dữ liệu.
- [ ] Đã đối chiếu nguồn độc lập phù hợp, ghi rõ nguồn nào dùng chung pipeline.
- [ ] Đã phân đoạn theo chiều có thể làm thay đổi kết luận.
- [ ] Đã xem xét baseline và các giới hạn của phép thử.
- [ ] Đã ghi bằng chứng trái chiều và điều chưa biết.
- [ ] Đã chọn trạng thái đánh giá cùng confidence phù hợp.
- [ ] Đã giao owner và phép kiểm chứng tiếp theo; đã báo điều phối khi mức rủi ro yêu cầu.

**Đầu ra của bước xác minh** là một kết luận có giới hạn, truy nguyên được tới bằng chứng và nêu rõ phần chưa biết. Kết luận đó cho phép đội incident quyết định điều tra, huy động hoặc tiếp tục quan sát với nhận thức chung về mức độ chắc chắn của dữ liệu.
