# Thiết lập SLI, SLO và điều kiện cảnh báo cho API và công việc nền tảng

Internal Developer Platform (IDP) cung cấp những năng lực mà lập trình viên sử dụng mỗi ngày: service catalog, template, self-service API, provisioning, deployment, artifact registry, identity, secrets và các dịch vụ dùng chung. Khi một năng lực nền tảng suy giảm, nhiều nhóm có thể cùng bị ảnh hưởng. Vì vậy, đội nền tảng cần đo độ tin cậy theo kết quả mà người dùng nhận được và thiết lập cảnh báo đủ sớm để xử lý trước khi tác động lan rộng.

Service Level Indicator (SLI) là phép đo định lượng một thuộc tính độ tin cậy. Service Level Objective (SLO) là mục tiêu đặt cho SLI trong một khoảng thời gian. Alert là tín hiệu yêu cầu con người hoặc hệ thống hành động khi có triệu chứng, mức tiêu thụ error budget hoặc điều kiện vận hành cần chú ý. Ba khái niệm có liên quan nhưng phục vụ các mục đích khác nhau: SLI cho biết điều gì đang xảy ra, SLO xác định mức độ đáng tin cậy cần đạt, còn alert kích hoạt hành động.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, cần thiết lập SLI/SLO cho cả API đồng bộ lẫn công việc nền tảng bất đồng bộ. API có thể trả lời nhanh nhưng workflow tạo database vẫn bị kẹt trong queue; worker có thể xử lý nhiều job nhưng phần lớn hoàn tất quá thời hạn; provisioning có thể báo thành công nhưng tài nguyên tạo ra sai cấu hình. Bài học này trình bày cách định nghĩa SLI theo hành trình người dùng, chọn SLO, tính error budget và tạo điều kiện cảnh báo có thể hành động.

## 1. Độ tin cậy từ góc nhìn người sử dụng nền tảng

Độ tin cậy của IDP được cảm nhận qua khả năng hoàn thành công việc. Developer muốn tìm được template, tạo service, cấp tài nguyên, triển khai và nhận kết quả có thể dự đoán. Một API trả HTTP 200 nhưng chỉ ghi yêu cầu vào queue mà không bao giờ hoàn tất không phải là một trải nghiệm đáng tin cậy.

Các hành trình quan trọng có thể gồm:

- Tìm và đọc metadata của một service trong catalog.
- Tạo repository hoặc service mới từ template.
- Gửi yêu cầu tạo database, queue hoặc môi trường.
- Nhận kết quả provisioning trong thời gian cam kết.
- Publish artifact và tải artifact khi deploy.
- Lấy credential hoặc workload identity để gọi dependency.
- Tạo deployment và theo dõi rollout.
- Đọc dashboard, log hoặc trace khi cần điều tra.

Mỗi hành trình có thể đi qua nhiều thành phần. Đo uptime của portal riêng lẻ không phản ánh được độ tin cậy của toàn bộ hành trình. SLI nên đo kết quả tại ranh giới mà người dùng quan tâm, đồng thời có metric nội bộ để chẩn đoán từng bước.

## 2. Phân biệt SLI, SLO, SLA và alert

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| SLI | Đang đo thuộc tính nào và kết quả thực tế ra sao? | 99,92% yêu cầu provisioning hợp lệ hoàn tất trong 15 phút |
| SLO | Mục tiêu nội bộ cần đạt trong cửa sổ nào? | Ít nhất 99,5% yêu cầu hợp lệ hoàn tất trong 15 phút trong 30 ngày |
| SLA | Cam kết chính thức với khách hàng/người dùng và hệ quả nếu không đạt | Cam kết dịch vụ trong hợp đồng hoặc chính sách nội bộ có điều khoản cụ thể |
| Alert | Khi nào cần điều tra hoặc hành động? | Burn rate cao cho thấy error budget có thể cạn nhanh |

SLO thường là công cụ quản trị kỹ thuật và ưu tiên công việc. SLA có thể bao gồm cam kết pháp lý, tín dụng dịch vụ hoặc điều khoản bồi hoàn. Không nên tự động xem một SLO nội bộ là SLA.

Alert không phải là một SLO khác. Alert có thể dựa trên burn rate, triệu chứng trực tiếp, saturation hoặc lỗi của telemetry. Một metric vượt ngưỡng trong vài giây chưa chắc cần page; một SLO đang bị tiêu thụ nhanh có thể cần phản ứng ngay cả khi từng metric riêng lẻ chưa chạm ngưỡng cố định.

## 3. Chọn hành trình và thuộc tính cần đo

Trước khi chọn metric, hãy xác định ai sử dụng năng lực, mục tiêu công việc là gì và thất bại được nhìn thấy như thế nào.

Ví dụ với self-service database provisioning:

1. Developer xác thực và chọn service/environment.
2. Portal gửi request tới API.
3. API xác thực quyền và policy.
4. Workflow tạo job và đưa vào queue.
5. Worker gọi cloud/database provider.
6. Hệ thống kiểm tra cấu hình và trạng thái tài nguyên.
7. Catalog cập nhật trạng thái và thông báo kết quả.

```mermaid
flowchart TD
    A[Developer gửi yêu cầu] --> B[API xác thực và tiếp nhận]
    B --> C[Đưa job vào queue]
    C --> D[Worker provision resource]
    D --> E[Kiểm tra resource readiness]
    E --> F[Cập nhật service catalog]
    F --> G[Thông báo hoàn tất]
    B -.-> H[SLI API acceptance]
    G -.-> I[SLI end-to-end completion]
    C -.-> J[Queue age và enqueue delay]
    D -.-> K[Worker duration và provider errors]
```

Sơ đồ cho thấy vì sao cần đo cả bước API tiếp nhận lẫn kết quả end-to-end. Các metric queue và worker giúp giải thích nơi phát sinh độ trễ.

Từ góc nhìn người dùng, hành trình chỉ hoàn tất khi tài nguyên sẵn sàng và thông tin truy cập được cung cấp an toàn. API response `202 Accepted` chỉ xác nhận yêu cầu đã được tiếp nhận. Vì vậy, cần ít nhất một SLI cho khả năng tiếp nhận API và một SLI khác cho tỷ lệ/thời gian hoàn tất workflow.

### 3.1. Chọn ranh giới đo

Đặt SLI ở điểm mà người dùng có thể quan sát hoặc xác minh. Ví dụ:

- API SLI đo từ khi request hợp lệ tới khi response được trả.
- Workflow SLI đo từ khi request được chấp nhận tới khi resource sẵn sàng.
- Deployment SLI đo từ khi rollout bắt đầu tới khi workload đạt trạng thái healthy.
- Artifact SLI đo khả năng publish/pull artifact đã được policy chấp thuận.

Metric nội bộ như worker CPU, queue depth hoặc provider API latency giải thích nguyên nhân nhưng không thay thế SLI kết quả.

### 3.2. Phân loại request hợp lệ

Định nghĩa denominator rõ ràng. Request không hợp lệ do thiếu trường bắt buộc hoặc bị từ chối vì requester không có quyền thường không nên tính là lỗi availability của nền tảng. Tuy nhiên, request bị từ chối do policy là một kết quả sản phẩm cần theo dõi riêng để phát hiện policy sai hoặc trải nghiệm khó hiểu.

Lỗi 429 do hệ thống tự áp dụng rate limit có thể được tính là lỗi nếu người dùng đã ở trong phạm vi sử dụng được cam kết. Lỗi 4xx do người dùng gửi dữ liệu sai thường được loại khỏi SLI thành công, nhưng cần thống kê riêng. Lỗi provider hoặc lỗi nội bộ khi xử lý request hợp lệ thường phải tính vào SLI thất bại.

## 4. Định nghĩa SLI cho API

API thường cần đo availability, latency và đôi khi correctness hoặc freshness. Không nên chỉ đo tỷ lệ HTTP 2xx vì một response thành công có thể không phản ánh kết quả nghiệp vụ.

### 4.1. Availability SLI

Một cách định nghĩa phổ biến:

\[
SLI_{availability}=\frac{\text{số request hợp lệ hoàn tất thành công}}{\text{tổng số request hợp lệ}}
\]

Ví dụ, API catalog có 99.950 request hợp lệ thành công trên 100.000 request trong cửa sổ đo thì availability SLI là 99,95%.

Định nghĩa “thành công” cần chỉ rõ:

- HTTP status nào được coi là thành công.
- Timeout và connection reset được tính thế nào.
- Request bị hủy bởi client có được tính không.
- Rate limit do nền tảng áp dụng có tính vào lỗi không.
- Response có đúng schema hoặc chứa kết quả cần thiết không.
- Request được chuyển tới provider nhưng provider thất bại có tính là lỗi không.

Với API tạo job, `202 Accepted` có thể là thành công của SLI tiếp nhận, nhưng không phải thành công của SLI hoàn tất công việc.

### 4.2. Latency SLI

Có thể định nghĩa latency SLI là tỷ lệ request hợp lệ hoàn tất dưới một ngưỡng thời gian:

\[
SLI_{latency}=\frac{\text{request hợp lệ có latency}\leq T}{\text{tổng request hợp lệ}}
\]

Ví dụ: ít nhất 99% request đọc catalog hoàn tất trong 300 ms. Đây là định nghĩa dễ gắn với SLO theo sự kiện. Dashboard vẫn nên hiển thị p50, p95 và p99 để phân tích phân phối latency.

Không nên dùng latency trung bình làm chỉ số duy nhất vì một số ít request rất chậm có thể bị che khuất. Cần xác định thời điểm bắt đầu/kết thúc đo và xử lý request bị timeout.

### 4.3. Correctness SLI

Một API có thể trả thành công nhưng kết quả sai: trả metadata cũ, tạo tài nguyên sai owner hoặc bỏ sót field. Với hành trình quan trọng, cần SLI correctness dựa trên kiểm tra schema, invariant hoặc kết quả đối chiếu.

Ví dụ, tỷ lệ yêu cầu tạo service có owner, repository và policy reference đúng như request đã được chấp thuận. Correctness thường cần synthetic check hoặc reconciliation vì không thể suy ra từ HTTP status.

### 4.4. Freshness SLI

Với service catalog, dashboard hoặc inventory đồng bộ bất đồng bộ, dữ liệu có thể tồn tại nhưng đã cũ. Freshness đo độ trễ từ khi thay đổi nguồn phát sinh tới khi trạng thái mới xuất hiện ở nơi người dùng đọc.

Ví dụ: 99% thay đổi service metadata xuất hiện trong catalog trong vòng 2 phút. Cần định nghĩa timestamp nguồn, timestamp nhận và xử lý event đến trễ.

### 4.5. Phân tách theo route và operation

Không nên gộp mọi API vào một SLI nếu có hành vi và mức quan trọng khác nhau. `GET /catalog` có thể cần latency thấp; `POST /provisioning` cần tiếp nhận ổn định và hoàn tất theo thời hạn dài hơn. Có thể định nghĩa SLO theo nhóm operation hoặc journey.

## 5. Định nghĩa SLI cho công việc nền tảng bất đồng bộ

Với worker, queue và workflow engine, throughput cao không đồng nghĩa công việc được hoàn tất đúng hạn. Cần đo kết quả, độ trễ và backlog.

### 5.1. Completion success ratio

\[
SLI_{completion}=\frac{\text{số job hợp lệ hoàn tất thành công}}{\text{tổng job hợp lệ đã đến hạn đánh giá}}
\]

Denominator cần tính cả job thất bại và job chưa hoàn tất sau deadline. Nếu chỉ tính job đã kết thúc, các job bị kẹt lâu sẽ biến mất khỏi mẫu số và SLI có thể trông tốt giả tạo.

### 5.2. Completion within deadline

Đối với workflow provisioning, có thể đo tỷ lệ job hoàn tất trước deadline:

\[
SLI_{deadline}=\frac{\text{job hợp lệ hoàn tất trước deadline}}{\text{tổng job hợp lệ đã đến deadline}}
\]

Ví dụ: 99% yêu cầu tạo môi trường staging hoàn tất trong 20 phút. Job vẫn đang chạy sau 20 phút phải được tính là chưa đạt, dù cuối cùng có thể hoàn tất.

### 5.3. Queue age và backlog

Queue depth cho biết số lượng job đang chờ; queue age cho biết job cũ nhất đã chờ bao lâu. Một queue có 1.000 job mới phát sinh trong một đợt batch có thể ít đáng lo hơn queue chỉ có 10 job nhưng job cũ nhất đã chờ nhiều giờ.

Nên đo:

- Số job pending theo queue và priority.
- Tuổi của job cũ nhất.
- Thời gian từ enqueue tới start.
- Processing duration.
- Retry count và dead-letter count.
- Tỷ lệ job hoàn tất trước deadline.
- Tỷ lệ job thất bại vĩnh viễn hoặc cần can thiệp thủ công.

### 5.4. Freshness và schedule adherence

Với scheduled job hoặc đồng bộ định kỳ, đo thời điểm dữ liệu được cập nhật lần cuối và độ trễ so với lịch. Một job chạy thành công nhưng bắt đầu muộn nhiều giờ có thể không đáp ứng mục tiêu nghiệp vụ.

### 5.5. Resource readiness

Provisioning không nên được tính hoàn tất chỉ vì provider API trả thành công. Có thể cần kiểm tra resource tồn tại, cấu hình đúng, network/identity hoạt động và catalog được cập nhật. Định nghĩa ready state rõ theo từng loại resource.

## 6. SLI cho các năng lực cụ thể của IDP

Mỗi capability có hành trình và tiêu chí hoàn tất riêng.

| Capability | SLI gợi ý | Điều cần xác định |
|---|---|---|
| Service catalog | Availability, read latency, metadata freshness | Catalog có hiển thị owner/version/trạng thái mới nhất không? |
| Template bootstrap | Success ratio, completion time, correctness | Repository, pipeline và policy có được tạo đầy đủ không? |
| Self-service API | Valid request success, latency | Phân biệt accept request và hoàn tất workflow |
| Infrastructure provisioning | Completion within deadline, resource readiness | Provider operation, network, identity và catalog sync |
| Artifact registry | Push/pull success, digest verification availability | Quyền truy cập và tính toàn vẹn artifact |
| Identity/secrets | Token issuance success, credential freshness, revoke latency | Credential có đúng scope và hết hạn/thu hồi đúng lúc không? |
| Deployment platform | Rollout success, deployment duration, rollback rate | Healthy state và thời gian phục hồi |
| Observability | Telemetry freshness, query availability | Người dùng có dữ liệu đủ mới để điều tra không? |

Không cần đặt SLO cho mọi metric. Chọn những capability quan trọng, có người dùng rõ ràng và có cách đo đáng tin cậy. Metric chẩn đoán có thể được theo dõi mà không trở thành SLI cam kết.

## 7. Thiết kế SLI event-based và tránh sai lệch mẫu số

Một SLI tốt có denominator ổn định và phản ánh các sự kiện mà người dùng thực sự quan tâm.

### 7.1. Good event và bad event

Với availability, good event là request hợp lệ hoàn tất đúng tiêu chí; bad event là request hợp lệ không đạt. Với latency, good event là request hoàn tất trong ngưỡng; bad event là request chậm hoặc timeout.

Với async job, mỗi job cần một định danh ổn định và trạng thái kết thúc có thể xác định. Job bị retry không nên bị đếm thành nhiều request độc lập nếu người dùng chỉ gửi một yêu cầu. Có thể đo ở cả hai lớp: request-level journey và attempt-level worker reliability.

### 7.2. Pending job và job chưa đến hạn

Job chưa đến deadline chưa nhất thiết là lỗi. Job đã quá deadline nhưng vẫn pending phải được tính là bad event cho SLI completion-within-deadline. Cần thiết kế query để job pending không biến mất khỏi denominator.

### 7.3. Exclusion có kiểm soát

Có thể loại trừ request do người dùng hủy, dữ liệu test hoặc maintenance window đã công bố nếu policy cho phép. Mọi exclusion phải được định nghĩa trước, có lý do và không được thêm sau sự cố chỉ để làm đẹp SLI.

### 7.4. Low traffic

Với dịch vụ ít request, tỷ lệ theo cửa sổ ngắn có thể dao động mạnh. Có thể dùng synthetic probe hoặc đo theo event dài hơn, nhưng synthetic check cần đại diện cho hành trình thật và không được tính trùng với traffic production nếu denominator không phù hợp.

### 7.5. Missing telemetry

Không có metric không đồng nghĩa không có lỗi. Nếu collector, exporter hoặc pipeline telemetry ngừng hoạt động, SLI có thể bị thiếu dữ liệu. Cần alert riêng cho telemetry freshness/ingestion và hiển thị trạng thái “unknown” thay vì coi là 100% healthy.

## 8. Chọn mục tiêu SLO

SLO cần đủ tham vọng để bảo vệ trải nghiệm nhưng không đặt cao đến mức không thể đạt hoặc tiêu tốn nguồn lực không tương xứng.

Khi chọn target, cân nhắc:

- Mức quan trọng của journey đối với developer.
- Tác động khi capability không hoạt động.
- Số team và service phụ thuộc.
- Độ trễ mà người dùng có thể chấp nhận.
- Khả năng kiểm soát của đội nền tảng.
- Chất lượng dữ liệu đo và lịch sử vận hành.
- Chi phí cần thiết để cải thiện thêm độ tin cậy.
- Dependency bên ngoài và các giới hạn provider.

### 8.1. SLO theo tier

Có thể phân loại capability theo tier:

| Tier | Ví dụ | Định hướng SLO |
|---|---|---|
| Critical | Identity, deployment control plane, provisioning core | Mục tiêu cao, alert nhanh và recovery plan rõ |
| Standard | Service catalog, artifact metadata, shared developer API | Mục tiêu ổn định theo giờ làm việc hoặc toàn thời gian tùy nhu cầu |
| Best effort | Preview environment, báo cáo không thiết yếu, thử nghiệm | Mục tiêu thấp hơn hoặc không có SLO chính thức; giới hạn kỳ vọng rõ |

Tier cần phản ánh mức tác động và dependency, không chỉ tên đội sở hữu. Một dịch vụ best effort có thể trở thành critical nếu nhiều workflow quan trọng phụ thuộc vào nó.

### 8.2. Mục tiêu ban đầu là giả thuyết

Nếu chưa có dữ liệu, bắt đầu với SLO tạm thời, đo trong vài chu kỳ và điều chỉnh sau khi hiểu baseline. Không nên đặt 99,99% chỉ vì con số nghe có vẻ tốt. Mỗi chữ số bổ sung làm error budget nhỏ hơn và tăng yêu cầu vận hành.

### 8.3. Cửa sổ thời gian

SLO có thể dùng rolling window 7, 28 hoặc 30 ngày. Rolling window giúp đánh giá trạng thái hiện tại liên tục. Calendar window có thể phù hợp cho báo cáo tài chính hoặc hợp đồng nhưng dễ tạo ranh giới tháng gây hiệu ứng reset.

### 8.4. SLO nhiều chỉ số

Một capability có thể có SLO availability và latency. Cần nêu rõ từng objective. Không nên gộp thành một con số duy nhất nếu người dùng không thể hiểu thuộc tính nào đang không đạt.

## 9. Tính error budget

Error budget là phần bad event được phép trong cửa sổ SLO.

Nếu availability SLO là 99,9%, error budget ratio là:

\[
1-0.999=0.001=0.1\%
\]

Với 100.000 request hợp lệ trong cửa sổ, ngân sách lỗi tương ứng là khoảng 100 request không đạt. Đây là ví dụ theo request count; với SLO theo latency hoặc job completion, cách tính dựa trên số event đủ điều kiện tương ứng.

### 9.1. Error budget còn lại

Nếu bad event thực tế là 40 trên tổng 100.000 request và budget cho phép 100 bad event, đã dùng 40% error budget và còn 60%.

### 9.2. Budget không phải số lỗi cố định cho mọi thời điểm

Số request thay đổi theo traffic. Với event-based SLI, error budget là tỷ lệ trên denominator trong cửa sổ. Khi traffic thấp, một lỗi có thể tạo ra tỷ lệ lớn; khi traffic cao, số lỗi tuyệt đối có thể lớn nhưng tỷ lệ vẫn nhỏ. Cần xem cả tỷ lệ và số lượng tác động.

### 9.3. Sử dụng budget trong quyết định kỹ thuật

Khi budget còn nhiều, team có thể tiếp tục phát hành và thử nghiệm trong giới hạn. Khi budget cạn hoặc burn rate cao, có thể ưu tiên reliability work, giảm thay đổi rủi ro hoặc tạm dừng release không khẩn cấp. Đây là policy tổ chức cần công bố trước, không nên quyết định tùy tiện sau mỗi incident.

## 10. Burn rate và tốc độ tiêu thụ error budget

Burn rate so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi cho phép theo SLO.

\[
BurnRate=\frac{Observed\ error\ ratio}{Allowed\ error\ ratio}
\]

Nếu SLO 99,9% cho phép bad event ratio 0,1% và tỷ lệ lỗi quan sát là 1%, burn rate bằng 10. Điều đó có nghĩa error budget đang bị tiêu thụ nhanh gấp 10 lần tốc độ tương ứng với mục tiêu.

Burn rate hữu ích hơn một ngưỡng lỗi cố định khi traffic và cửa sổ thời gian thay đổi. Nó giúp đánh giá tốc độ cạn budget và tạo alert theo mức độ tác động.

### 10.1. Multi-window, multi-burn-rate alert

Một mô hình phổ biến yêu cầu burn rate cao trên cả cửa sổ dài và ngắn trước khi page. Cửa sổ dài xác nhận vấn đề kéo dài; cửa sổ ngắn giúp phát hiện vấn đề vẫn đang diễn ra. Điều này giảm cảnh báo do spike rất ngắn.

Ví dụ minh họa cho SLO 30 ngày:

| Mẫu | Cửa sổ dài | Cửa sổ ngắn | Ý nghĩa gần đúng |
|---|---|---|---|
| Burn 14,4x | 1 giờ | 5 phút | Có thể tiêu thụ khoảng 2% budget trong 1 giờ |
| Burn 6x | 6 giờ | 30 phút | Có thể tiêu thụ khoảng 5% budget trong 6 giờ |
| Burn 3x | 1 ngày | 2 giờ | Có thể tiêu thụ khoảng 10% budget trong 1 ngày |

Các ngưỡng này là ví dụ thường dùng để minh họa cách thiết kế; cần hiệu chỉnh theo SLO, độ nhạy, traffic và khả năng phản ứng của đội.

### 10.2. Cửa sổ ngắn và dài cần cùng phát hiện một vấn đề

Điều kiện alert nên dùng cùng SLI và cùng cách tính bad event. Nếu cửa sổ dài dùng request-level errors nhưng cửa sổ ngắn dùng pod restarts, kết quả AND không còn mang cùng ý nghĩa.

### 10.3. Alert cho slow burn

Không phải mọi vấn đề đều đốt budget rất nhanh. Có thể dùng ticket hoặc cảnh báo mức thấp khi burn rate vừa phải kéo dài nhiều giờ/ngày. Mục tiêu là phát hiện xu hướng trước khi budget cạn mà không page liên tục.

## 11. Thiết lập điều kiện cảnh báo cho API

Alert API nên tập trung vào triệu chứng người dùng gặp phải và mức độ kéo dài.

Những điều kiện thường hữu ích:

- Availability SLI giảm dưới ngưỡng trong cửa sổ đủ dài.
- SLO burn rate vượt ngưỡng multi-window.
- p95/p99 latency tăng và tỷ lệ request chậm vượt mục tiêu.
- Timeout hoặc 5xx tăng đồng thời ở nhiều instance/region.
- API không nhận được request thành công từ synthetic probe.
- Tỷ lệ response schema invalid hoặc correctness check thất bại.
- Telemetry không cập nhật hoặc metrics pipeline bị gián đoạn.

### 11.1. Không page chỉ vì CPU cao

CPU cao có thể là tải bình thường. Nếu latency, error rate và queue đều ổn định, chưa chắc cần page. CPU saturation kéo dài có thể tạo ticket capacity hoặc cảnh báo nếu dự báo sắp ảnh hưởng SLO.

### 11.2. Phân biệt client error và server error

4xx có thể phản ánh input không hợp lệ hoặc quyền truy cập bị từ chối; 5xx thường chỉ ra lỗi phía server/provider. Tuy nhiên, 429 do nền tảng tự rate-limit có thể là một phần của trải nghiệm không đạt. Alert cần dùng phân loại lỗi đúng với SLI.

### 11.3. Synthetic check

Synthetic check có thể xác minh một hành trình đơn giản từ bên ngoài như đọc catalog hoặc tạo yêu cầu test. Không nên để probe tạo tài nguyên thật không kiểm soát. Dùng tenant/resource test, cleanup tự động và identity riêng. Synthetic failure cần được đối chiếu với real-user telemetry trước khi kết luận phạm vi.

## 12. Thiết lập điều kiện cảnh báo cho công việc nền tảng

Async workflow có thể tiếp tục trả lời API bình thường trong khi job bị kẹt. Alert cần quan sát cả queue và kết quả cuối.

Các điều kiện có thể áp dụng:

- Tỷ lệ job hoàn tất trước deadline giảm dưới SLO.
- Job oldest age vượt giới hạn.
- Queue depth tăng liên tục trong khi completion rate không tăng tương ứng.
- Retry hoặc dead-letter rate tăng bất thường.
- Worker concurrency cạn hoặc không có worker active.
- Provider API latency/error tăng và gây ảnh hưởng tới completion SLI.
- Provisioned resource không đạt ready state trong thời hạn.
- Workflow stuck ở một state lâu hơn ngưỡng.
- Reconciliation phát hiện tài nguyên tạo thành công nhưng catalog không cập nhật.

### 12.1. Queue depth cần có ngữ cảnh

Queue depth tăng không nhất thiết là incident nếu worker đang xử lý nhanh và job chưa quá deadline. Kết hợp depth với oldest age, enqueue rate, completion rate và deadline miss để xác định vấn đề.

### 12.2. Phân biệt backlog tăng và worker chết

Backlog có thể tăng do tải tăng, provider chậm hoặc worker không hoạt động. Cần metric worker heartbeat, active concurrency, processing duration và provider error để phân loại. Alert nên liên kết tới dashboard và runbook tương ứng.

### 12.3. Job bị kẹt

Một workflow có thể mắc ở `pending_approval`, `provisioning`, `waiting_for_provider` hoặc `catalog_sync`. Mỗi state cần timeout kỳ vọng, owner và cách recovery. Alert nên chỉ ra state, tuổi job và request ID an toàn để điều tra.

## 13. Phân loại alert theo hành động

Không phải alert nào cũng cần đánh thức người trực.

| Mức | Khi nào dùng | Hành động |
|---|---|---|
| Page / Critical | Tác động người dùng đang diễn ra, burn rate cao hoặc core capability unavailable | On-call phản ứng ngay theo incident process |
| Warning | SLI suy giảm hoặc saturation có nguy cơ ảnh hưởng trong thời gian gần | Điều tra trong giờ làm việc hoặc theo SLA nội bộ |
| Ticket | Xu hướng dài hạn, capacity, drift hoặc việc cần cải tiến | Tạo backlog có owner và due date |
| Informational | Thay đổi trạng thái hoặc sự kiện phục vụ ngữ cảnh | Ghi nhận, không yêu cầu phản ứng ngay |

### 13.1. Alert phải có owner

Mỗi alert cần service/team owner, severity, environment, runbook, dashboard và điều kiện clear. Alert không có owner dễ bị bỏ qua hoặc chuyển vòng quanh giữa các nhóm.

### 13.2. Alert phải có hành động

Trước khi tạo alert, hãy trả lời: người nhận cần làm gì khi alert kích hoạt? Nếu không có hành động cụ thể, có thể chỉ cần dashboard hoặc ticket định kỳ.

### 13.3. Deduplication và grouping

Một sự cố có thể tạo nhiều alert từ nhiều pod hoặc region. Group theo service, environment, symptom và incident context để giảm noise. Không gộp các lỗi có owner hoặc hành động khắc phục khác nhau vào một alert không thể xử lý.

## 14. Ví dụ rule và query minh họa

Các ví dụ sau dùng Prometheus/PromQL và tên metric giả định. Cần ánh xạ với instrumentation thực tế và kiểm thử query trước khi triển khai.

### 14.1. API availability ratio

```promql
sum(rate(idp_api_requests_total{route="catalog", outcome="good"}[5m]))
/
sum(rate(idp_api_requests_total{route="catalog", eligible="true"}[5m]))
```

Query này minh họa tỷ lệ request good trên request đủ điều kiện. Nếu metric không có `eligible` label, cần thiết kế instrumentation để phân biệt request hợp lệ và request bị loại trừ.

### 14.2. Tỷ lệ latency đạt ngưỡng

```promql
sum(rate(idp_api_request_duration_seconds_bucket{route="catalog", le="0.3"}[5m]))
/
sum(rate(idp_api_requests_total{route="catalog", eligible="true"}[5m]))
```

Query dùng histogram bucket để đo tỷ lệ request hoàn tất trong 300 ms. Cần xác minh bucket `le="0.3"` tồn tại và denominator khớp với số request được quan sát trong histogram.

### 14.3. Queue oldest age

```promql
max(idp_queue_oldest_job_age_seconds{queue="provisioning"})
```

Đây là metric hỗ trợ alert backlog. Cần kết hợp với deadline miss hoặc completion SLI để tránh page khi queue có job đang chờ hợp lệ.

### 14.4. Completion within deadline

```promql
sum(rate(idp_workflow_jobs_total{workflow="database-provision", result="completed_within_deadline"}[30m]))
/
sum(rate(idp_workflow_jobs_total{workflow="database-provision", eligible="true"}[30m]))
```

Metric cần được phát khi job hoàn tất hoặc khi job vượt deadline. Nếu job pending sau deadline không được đưa vào bad-event counter, query sẽ đánh giá quá cao SLI.

### 14.5. Alert rule minh họa

```yaml
groups:
  - name: idp-api-reliability
    rules:
      - alert: IDPCatalogHighErrorRate
        expr: |
          (
            sum(rate(idp_api_requests_total{route="catalog", outcome="bad"}[1h]))
            /
            sum(rate(idp_api_requests_total{route="catalog", eligible="true"}[1h]))
          ) > 0.0144
          and
          (
            sum(rate(idp_api_requests_total{route="catalog", outcome="bad"}[5m]))
            /
            sum(rate(idp_api_requests_total{route="catalog", eligible="true"}[5m]))
          ) > 0.0144
        for: 2m
        labels:
          severity: page
          service: idp-catalog
          team: platform
        annotations:
          summary: "Catalog API đang tiêu thụ error budget nhanh"
          runbook: "https://runbooks.example.invalid/idp/catalog"
```

Ngưỡng `0.0144` ở đây chỉ là ví dụ minh họa cho một SLO cụ thể, không phải giá trị dùng chung. Trong production, nên tính burn rate từ SLO đã khai báo và dùng recording rule để tránh lặp query dài. URL trong ví dụ là placeholder cần thay bằng runbook thật.

## 15. Cảnh báo về telemetry và chất lượng phép đo

SLI chỉ đáng tin khi dữ liệu đo có chất lượng. Cần theo dõi chính pipeline quan sát.

Các tình huống cần phát hiện:

- Exporter không scrape được.
- Metrics ingestion bị trễ hoặc drop sample.
- Label cardinality tăng đột biến.
- Histogram bucket thay đổi hoặc bị thiếu.
- Clock skew làm sai thứ tự event.
- Worker không phát event khi job quá hạn.
- Job retry bị đếm thành nhiều user request.
- Dashboard query lỗi nhưng alert engine vẫn dùng dữ liệu cũ.

Nên có SLI hoặc alert riêng cho telemetry freshness, scrape success, ingestion lag và rule evaluation health. Nếu dữ liệu không đủ, trạng thái SLO phải là unknown hoặc data gap; không được mặc định là healthy.

### 15.1. Cardinality

Không đưa user ID, request ID, job ID hoặc resource ID có số lượng lớn vào label metric. Dùng log/trace để lưu định danh chi tiết và metric label ổn định như service, environment, route template, workflow type hoặc result class.

### 15.2. Instrumentation consistency

Các service nên dùng convention và thư viện instrumentation chung khi có thể. Cần định nghĩa đơn vị, bucket, outcome và cách đếm retry. Nếu mỗi team đo latency hoặc error khác nhau, dashboard và SLO sẽ khó so sánh.

## 16. Dashboard SLO và error budget

Dashboard nên hiển thị:

- SLI hiện tại và xu hướng trong rolling window.
- Target SLO và thời gian còn lại của cửa sổ.
- Error budget tổng, đã dùng và còn lại.
- Burn rate theo nhiều cửa sổ.
- Số lượng request/job good và bad.
- Phân tách theo route, workflow, environment và region khi cần.
- Deployment hoặc policy change gần đây.
- Dependency và saturation liên quan.
- Alert đang mở, owner và runbook.

Với async workflow, dashboard nên hiển thị queue age và deadline miss cùng completion SLI. Chỉ hiển thị số job hoàn tất có thể che giấu các job đang bị kẹt.

## 17. Quy tắc sử dụng error budget

Error budget giúp ưu tiên giữa feature delivery và reliability work. Cần công bố trước cách sử dụng để tránh tranh luận trong lúc incident.

Một policy tham khảo:

- Budget còn khỏe: tiếp tục phát hành theo quy trình thông thường.
- Budget tiêu thụ nhanh: xem xét giảm rủi ro release, tăng giám sát và điều tra nguyên nhân.
- Budget gần cạn: ưu tiên reliability work, hạn chế thay đổi không khẩn cấp.
- Budget cạn: kích hoạt review với owner và platform leadership; chỉ tiếp tục thay đổi rủi ro khi có quyết định phù hợp.

Không nên dùng budget như hình phạt cho team. Mục tiêu là tạo tín hiệu để đưa ra quyết định dựa trên độ tin cậy và tác động người dùng.

### 17.1. Không dùng budget để bỏ qua incident

Budget còn lại không có nghĩa tổ chức được phép bỏ qua sự cố nghiêm trọng, vi phạm bảo mật hoặc mất dữ liệu. Một số điều kiện cần phản ứng ngay dù SLO chưa bị ảnh hưởng nhiều.

### 17.2. Budget và thay đổi phụ thuộc

Nếu IDP phụ thuộc provider bên ngoài, cần đo SLI ở ranh giới người dùng và theo dõi provider dependency riêng. Không nên loại trừ mọi lỗi provider khỏi SLO nếu người dùng vẫn không thể hoàn thành công việc; có thể tách attribution để phân tích nguyên nhân nhưng vẫn tính tác động vào user-facing SLI.

## 18. Quản trị SLO trong IDP

SLO cần owner và quy trình review. Một cấu hình SLO nên lưu:

- Service/capability ID và owner team.
- User journey và SLI definition.
- Good/bad event criteria và exclusions.
- Target, rolling window và data source.
- Alert policy, severity và runbook.
- Policy sử dụng error budget.
- Ngày bắt đầu hiệu lực và version.
- Dependency và giới hạn đo lường đã biết.

### 18.1. SLO as code

Lưu định nghĩa SLO, query và alert rule trong version control giúp review, test và truy vết thay đổi. Pipeline có thể kiểm tra schema, query syntax, owner, runbook và sự tồn tại của datasource trước khi publish.

### 18.2. Review định kỳ

Review SLO theo chu kỳ hoặc khi journey, traffic, dependency, tier hay business criticality thay đổi. Nếu SLO thường xuyên không đạt, cần quyết định nâng reliability, thay target dựa trên nhu cầu thực hoặc thay đổi kiến trúc. Không nên chỉ tăng target hoặc sửa denominator để báo cáo đẹp hơn.

### 18.3. Tránh SLO vanity

Một SLO chỉ đo metric dễ thu thập nhưng không liên quan tới kết quả người dùng có thể tạo cảm giác an toàn giả. Ví dụ, uptime của portal không đủ đại diện cho khả năng provisioning hoàn tất. Mỗi SLO cần gắn với một hành trình hoặc thuộc tính mà người dùng thực sự quan tâm.

## 19. Ví dụ hoàn chỉnh: SLO cho API catalog

Giả sử `GET /catalog` là API được developer sử dụng thường xuyên.

**Availability SLI:** request hợp lệ nhận response đúng schema và không có server error/timeout chia cho tổng request hợp lệ. Các request sai schema do client được loại khỏi denominator và thống kê riêng.

**Latency SLI:** tỷ lệ request hợp lệ hoàn tất trong 300 ms. Dashboard hiển thị p50/p95/p99 để hỗ trợ phân tích.

**SLO minh họa:** availability ít nhất 99,9% và 99% request hợp lệ hoàn tất trong 300 ms trên rolling window 30 ngày.

**Alert:** page khi multi-window burn rate availability cao; warning khi latency SLI giảm kéo dài; ticket khi cache hit ratio hoặc capacity trend có nguy cơ làm giảm SLO.

**Runbook:** kiểm tra API gateway, catalog database, cache, dependency identity và telemetry ingestion; xác định thay đổi gần nhất; giảm tải hoặc rollback theo quy trình.

SLO này đo trải nghiệm đọc catalog. Nó không tự đại diện cho khả năng tạo service từ template hoặc hoàn tất provisioning; các journey đó cần SLI riêng.

## 20. Ví dụ hoàn chỉnh: SLO cho database provisioning workflow

Giả sử developer gửi yêu cầu tạo database staging qua IDP. API trả `202 Accepted` và workflow chạy bất đồng bộ.

**SLI tiếp nhận:** tỷ lệ request hợp lệ được API chấp nhận và tạo request ID thành công.

**SLI hoàn tất:** tỷ lệ request hợp lệ hoàn tất provisioning trong 20 phút, bao gồm database ready, network access đúng policy và catalog record được cập nhật.

**SLI correctness:** tỷ lệ resource được tạo với owner, encryption, region, backup và network policy đúng cấu hình đã được duyệt.

**SLO minh họa:** 99% request hợp lệ hoàn tất trong 20 phút trên rolling window 30 ngày; 99,9% request hợp lệ được tiếp nhận thành công.

**Alert:** page khi completion SLI burn nhanh hoặc worker/provider outage khiến job quá deadline; warning khi oldest job age tăng; ticket khi retry hoặc dead-letter rate tăng kéo dài.

**Dashboard:** hiển thị request rate, accepted/rejected, queue age, worker concurrency, provider API latency, completion time, deadline miss, dead-letter và resource readiness.

Nếu API tiếp nhận đạt 99,99% nhưng workflow completion chỉ đạt 92%, người dùng vẫn có trải nghiệm provisioning kém. Hai SLI cho thấy rõ vấn đề nằm sau bước tiếp nhận.

## 21. Quy trình triển khai SLI/SLO và alert

Một quy trình triển khai có thể gồm:

1. Chọn capability và user journey quan trọng.
2. Xác định owner, user expectation và failure mode.
3. Định nghĩa good/bad event, denominator và exclusion.
4. Kiểm tra dữ liệu telemetry và instrumentation hiện có.
5. Tạo SLI query và kiểm thử với dữ liệu lịch sử.
6. Chọn target và rolling window dựa trên baseline/tác động.
7. Tính error budget và xác định policy sử dụng.
8. Thiết kế alert theo symptom và multi-window burn rate.
9. Gắn owner, severity, dashboard và runbook.
10. Chạy thử ở chế độ observe hoặc non-paging để hiệu chỉnh.
11. Đưa vào vận hành và review noise, missed incident, budget burn.
12. Cập nhật khi journey hoặc dependency thay đổi.

## 22. Những sai lầm thường gặp

**Chỉ đo uptime của portal.** API hoặc worker phía sau có thể lỗi trong khi trang vẫn mở. Hãy đo user journey end-to-end.

**Coi HTTP 202 là workflow thành công.** Request mới chỉ được tiếp nhận. Hãy có SLI riêng cho completion và deadline.

**Chỉ tính job đã kết thúc.** Job bị kẹt biến mất khỏi denominator. Hãy tính job quá hạn chưa hoàn tất là bad event.

**Dùng average latency.** Tail latency bị che khuất. Hãy đo tỷ lệ đạt ngưỡng và theo dõi percentile.

**Không định nghĩa request hợp lệ.** Client error và platform failure bị trộn lẫn. Hãy công bố denominator và exclusion.

**Đặt SLO quá cao theo cảm tính.** Error budget nhỏ đến mức mọi thay đổi đều bị coi là rủi ro. Hãy dựa trên user need, baseline và chi phí reliability.

**Alert theo mọi metric vượt ngưỡng.** Người trực nhận quá nhiều cảnh báo không có hành động. Hãy ưu tiên symptom, burn rate và severity.

**Page vì queue depth đơn lẻ.** Queue có thể tăng tạm thời mà job vẫn hoàn tất đúng hạn. Hãy kết hợp oldest age và deadline miss.

**Không giám sát telemetry.** Metrics mất khiến SLO có vẻ khỏe. Hãy phát hiện data gap và trạng thái unknown.

**Không có owner hoặc runbook.** Alert không dẫn tới hành động. Hãy gắn trách nhiệm và bước điều tra cụ thể.

**Thay denominator sau sự cố.** SLO mất khả năng so sánh. Hãy version hóa định nghĩa và review thay đổi minh bạch.

## 23. Danh sách kiểm tra thiết kế

- [ ] SLI gắn với user journey và capability cụ thể.
- [ ] Có owner chịu trách nhiệm cho SLO.
- [ ] Good event, bad event và eligible denominator được định nghĩa.
- [ ] Client error, policy denial, timeout và provider failure được phân loại rõ.
- [ ] API có SLI availability và latency phù hợp.
- [ ] Async job có completion, deadline, queue age và retry/dead-letter metrics.
- [ ] Job pending quá deadline được tính đúng trong SLI.
- [ ] Resource readiness và correctness được kiểm tra khi cần.
- [ ] SLO target và rolling window có lý do rõ ràng.
- [ ] Error budget và burn rate được tính từ cùng một SLI.
- [ ] Alert multi-window được kiểm thử và hiệu chỉnh.
- [ ] Alert phản ánh symptom hoặc hành động cần thiết.
- [ ] Mỗi alert có owner, severity, dashboard và runbook.
- [ ] Có cảnh báo riêng cho telemetry freshness và missing data.
- [ ] Metric label có cardinality được kiểm soát.
- [ ] Dashboard hiển thị SLI, SLO, budget và dependency context.
- [ ] SLO/alert rule được version hóa và review như code.
- [ ] Có quy trình review định kỳ và policy sử dụng error budget.

## 24. Bài tập áp dụng

Chọn hai capability của IDP: một API đọc service catalog và một workflow tạo môi trường staging. Với mỗi capability, định nghĩa user journey, good event, bad event, denominator, latency/deadline và exclusion. Đề xuất một SLO availability hoặc completion cùng một SLO latency/freshness nếu phù hợp.

Tiếp theo, tính error budget cho một cửa sổ 30 ngày và mô phỏng burn rate tăng gấp 6 lần. Thiết kế alert multi-window, phân biệt page, warning và ticket. Với workflow staging, mô phỏng API trả `202` nhưng worker bị kẹt trong queue; chỉ ra dashboard và alert nào giúp phát hiện vấn đề trước khi developer phải gửi ticket. Cuối cùng, viết runbook ngắn xác định owner, bước kiểm tra và điều kiện đóng alert.

## Kết luận

SLI/SLO và alert cần phản ánh khả năng developer hoàn thành công việc trên IDP. API cần đo availability, latency và correctness phù hợp; công việc nền tảng cần đo completion, deadline, freshness, queue age và resource readiness. Khi denominator rõ, SLO có target và cửa sổ hợp lý, error budget được sử dụng để ưu tiên reliability work và alert tập trung vào triệu chứng có thể hành động, đội nền tảng có thể phát hiện suy giảm sớm và cải thiện độ tin cậy dựa trên tác động thực tế tới các nhóm phát triển.
