# Incident command, nhật ký sự cố và postmortem trên Alibaba Cloud

## 1. Mục tiêu học tập và bối cảnh

Một hệ thống ứng dụng trên Alibaba Cloud có thể bị gián đoạn dù đã thiết kế VPC, ECS, ACK, RDS, OSS, giám sát và CI/CD đúng nguyên tắc. Ví dụ: bản phát hành Java/Spring Boot mới làm tăng lỗi HTTP 5xx, một thay đổi RAM khiến workload mất quyền đọc OSS, RDS hết connection hoặc cấu hình mạng chặn lưu lượng tới dịch vụ nội bộ. Khi sự cố xảy ra, nhóm cần **khôi phục khả năng phục vụ trước**, đồng thời giữ bằng chứng, truyền thông nhất quán và cải thiện hệ thống sau khi ổn định.

**Incident command** là cơ chế chỉ huy và phân vai trong lúc ứng cứu. **Nhật ký sự cố (incident log/timeline)** là bản ghi có thời điểm về sự kiện, giả thuyết, quyết định, hành động và kết quả. **Postmortem** là hoạt động phân tích sau sự cố để giải thích tác động, các yếu tố góp phần và biện pháp ngăn tái diễn; không phải một buổi tìm người chịu lỗi.

Trong chương **Vận hành và quản lý thay đổi** của module `CLOUD_PROVIDERS_ALIBABA`, bài này liên hệ quy trình vận hành với các dịch vụ Alibaba Cloud như Container Service for Kubernetes (ACK), Elastic Compute Service (ECS), ApsaraDB RDS, Application Real-Time Monitoring Service (ARMS), CloudMonitor, Simple Log Service (SLS), ActionTrail, RAM, OSS và các luồng triển khai GitOps.

Sau bài học, người học có thể:

1. Phân biệt incident, alert, problem, change và major incident.
2. Tổ chức đội ứng cứu với **Incident Commander (IC)**, Operations Lead, Communications Lead, Scribe và chuyên gia kỹ thuật.
3. Xác định mức độ nghiêm trọng và lựa chọn nhịp cập nhật phù hợp.
4. Duy trì nhật ký sự cố theo dòng thời gian, tách **sự kiện đã xác nhận** khỏi giả thuyết và ghi lại quyết định/rollback.
5. Phối hợp tín hiệu từ ARMS, CloudMonitor, SLS, ActionTrail, ACK/RDS và hệ thống CI/CD để điều tra.
6. Tổ chức khôi phục, tuyên bố kết thúc sự cố và viết **blameless postmortem** có hành động khắc phục đo được.
7. Thực hành một kịch bản sự cố có điều phối, diễn tập truyền thông và đánh giá chất lượng quy trình.

**Tình huống xuyên suốt:** dịch vụ `order-api` chạy Spring Boot trên ACK, truy cập RDS và OSS, nhận traffic từ ALB. Sau một đợt canary `v2`, tỷ lệ lỗi 5xx tăng và khách hàng không thể tạo đơn hàng. Các thời điểm, số liệu, tên dịch vụ và SLO trong ví dụ đều là **giả định phục vụ học tập**, không phải kết quả đo của một hệ thống thật.

## 2. Những khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event** | Một sự kiện quan sát được trong hệ thống | Pod mới khởi động, RDS connection tăng |
| **Alert** | Tín hiệu cảnh báo vượt ngưỡng hoặc điều kiện | Tỷ lệ 5xx trên 5% trong 5 phút |
| **Incident** | Gián đoạn hoặc suy giảm dịch vụ có tác động cần xử lý | Khách không thể đặt hàng |
| **Major incident** | Incident có ảnh hưởng đủ lớn để kích hoạt cơ chế chỉ huy/chia vai và truyền thông thường xuyên | API thanh toán ngừng phục vụ nhiều tenant |
| **Problem** | Nguyên nhân hoặc nhóm nguyên nhân cần phân tích và giải quyết lâu dài | Cơ chế connection pooling thiếu bảo vệ |
| **Change** | Thay đổi cấu hình/mã/hạ tầng có kiểm soát | Deploy `order-api:v2`, sửa security group |
| **Mitigation** | Biện pháp giảm tác động ngay, chưa chắc khắc phục nguyên nhân gốc | Chuyển traffic về v1 |
| **Resolution/Recovery** | Dịch vụ trở lại mức đáp ứng đã xác minh | 5xx và p95 trở về ngưỡng trong cửa sổ giám sát |
| **Postmortem** | Phân tích sau sự cố, tài liệu hóa bài học và hành động | Timeline, yếu tố góp phần, action items |

Một alert có thể là false positive, không phải mọi alert đều cần mở incident. Ngược lại, khách hàng có thể báo sự cố trước khi metric phát cảnh báo. Không đánh đồng **hết alert** với **hết tác động tới người dùng**; phải xác minh giao dịch nghiệp vụ đã hoạt động trở lại.

### 2.1. Ba đồng hồ cần theo dõi

- **Detection time:** lúc hệ thống hoặc con người phát hiện có dấu hiệu bất thường.
- **Acknowledgement/response time:** lúc người trực xác nhận đã nhận và bắt đầu xử lý.
- **Recovery time:** lúc tính năng bị ảnh hưởng trở lại đáp ứng SLO/tiêu chí nghiệp vụ.

Cần ghi cả **incident start** là thời điểm tác động được xác định bắt đầu, có thể sớm hơn detection time. Không mặc định thời điểm alert phát ra là thời điểm sự cố bắt đầu.

Một số chỉ số vận hành:

```text
Time to detect (TTD) = detection_time - incident_start_time
Time to acknowledge = acknowledge_time - detection_time
Time to mitigate     = mitigation_effective_time - incident_start_time
Time to recover      = verified_recovery_time - incident_start_time
```

Định nghĩa MTTR có thể khác giữa tổ chức (mean time to repair/recover/resolve). Trong báo cáo, phải ghi **MTTR đang đo từ mốc nào tới mốc nào**, không dùng chữ viết tắt mà không định nghĩa.

## 3. Từ kỹ thuật xử lý lỗi tới Incident Command System

Trong sự cố nhỏ, một người có thể tự xem log và sửa cấu hình. Khi nhiều nhóm cùng tham gia, không có người điều phối sẽ dẫn tới các lỗi: hai người sửa cùng resource, giả thuyết chưa được xác nhận bị coi là kết luận, truyền thông mâu thuẫn và không ai ghi lại thay đổi.

**Incident Commander (IC)** chịu trách nhiệm **điều phối phản ứng**, không nhất thiết là người giỏi nhất về database hoặc Kubernetes. IC giữ mục tiêu khôi phục, phân công rõ và quyết định khi nào chuyển hướng điều tra, tạm dừng deploy, escalate hoặc tuyên bố sự cố đã được kiểm soát.

### 3.1. Cơ cấu vai trò

| Vai trò | Trách nhiệm chính | Không nên làm |
| --- | --- | --- |
| **Incident Commander** | Xác định scope/severity, đặt mục tiêu, phân vai, quyết định ưu tiên, kiểm soát rủi ro của thao tác | Tự debug mọi thứ khiến mất góc nhìn tổng thể |
| **Operations/Technical Lead** | Điều phối chẩn đoán, khắc phục, xác minh health, phân việc cho SME | Thay đổi production không thông báo và không lưu log |
| **Communications Lead** | Cập nhật stakeholder/customer/status page theo lịch, nêu điều đã biết/chưa biết | Công bố nguyên nhân hoặc ETA chưa có bằng chứng |
| **Scribe/Timeline Keeper** | Ghi sự kiện, giả thuyết, lệnh thay đổi, quyết định, link bằng chứng và mốc thời gian | Chỉ ghi kết luận cuối cùng mà bỏ quá trình diễn tiến |
| **Subject-Matter Experts (SME)** | Phân tích các hệ thống cụ thể: ACK, Java, RDS, networking, IAM, SLS | Tự ý triển khai nhiều biện pháp song song không được điều phối |
| **Customer/Business Liaison** | Ghi nhận tác động khách hàng, ưu tiên nghiệp vụ và liên hệ hỗ trợ | Diễn giải kỹ thuật thiếu kiểm chứng thành cam kết với khách |

Một người có thể kiêm nhiệm ở P2/P3 nếu nhân sự ít, nhưng với major incident nên **tách IC khỏi người trực tiếp chạy lệnh thay đổi**. Nếu phải bàn giao IC, ghi rõ **thời điểm, người nhận, tình trạng hiện tại, rủi ro và hành động đang chạy**.

```mermaid
flowchart TB
    D[Alert / Customer report] --> IC[Incident Commander]
    IC --> OPS[Operations Lead]
    IC --> COMMS[Communications Lead]
    IC --> SCRIBE[Scribe]
    OPS --> APP[Application SME]
    OPS --> DB[Database SME]
    OPS --> CLOUD[Cloud / ACK / Network SME]
    APP --> MIT[Mitigation & Validation]
    DB --> MIT
    CLOUD --> MIT
    SCRIBE --> LOG[(Incident Timeline)]
    COMMS --> UPDATE[Status / Stakeholder Updates]
    MIT --> IC
```

### 3.2. Quy tắc điều hành cuộc gọi ứng cứu

1. IC tuyên bố incident ID, mức nghiêm trọng, tác động đang biết và mục tiêu trước mắt.
2. Mỗi hành động trên production phải có **owner duy nhất** và thời điểm xác nhận; IC hoặc Technical Lead nắm các thay đổi đang thực hiện.
3. Mỗi giả thuyết được nói rõ là **giả thuyết**, nêu quan sát nào xác nhận/bác bỏ và thời hạn xem xét.
4. Chỉ một luồng thông báo chính thức ra ngoài do Communications Lead quản lý.
5. Scribe ghi **ai làm gì, khi nào, trên resource nào, kết quả ra sao**, và liên kết bằng chứng.
6. Nếu cuộc gọi có nhiều nhóm, ưu tiên thông báo ngắn, xác thực và quyết định; thảo luận kỹ thuật sâu có thể chuyển breakout nhưng phải báo kết quả về IC.
7. Khi có sự cố bảo mật, giữ bí mật bằng chứng nhạy cảm và kích hoạt quy trình bảo mật/pháp chế của tổ chức.

## 4. Phân cấp severity và cơ chế kích hoạt

Không có hệ thống phân cấp P0/P1/P2/P3 chung cho mọi công ty. Bảng dưới là **khung minh họa** để nhóm tự hiệu chỉnh theo hợp đồng/SLA, số tenant, phạm vi chức năng và mức rủi ro dữ liệu.

| Mức | Ví dụ tác động | Cách ứng cứu gợi ý | Truyền thông gợi ý |
| --- | --- | --- | --- |
| **P0 / Critical** | Dịch vụ cốt lõi ngừng hoàn toàn; mất hoặc lộ dữ liệu nghiêm trọng | Kích hoạt major incident ngay, IC + nhiều SME, ưu tiên phục hồi và bảo toàn chứng cứ | Cập nhật thường xuyên theo lịch của tổ chức, kênh ngoài nếu ảnh hưởng khách |
| **P1 / High** | Lỗi hoặc suy giảm rõ ở lượng người dùng đáng kể; thanh toán/đặt hàng bị ảnh hưởng | Có IC, Operations Lead, Scribe, bridge và owner | Theo cadence công bố, ví dụ 15–30 phút |
| **P2 / Medium** | Một tính năng/nhóm khách hàng bị ảnh hưởng, có workaround | On-call điều phối, escalate nếu vượt thời gian xử lý | Nội bộ/nhóm liên quan, ví dụ mỗi 30–60 phút |
| **P3 / Low** | Suy giảm nhỏ, ít tác động hiện tại | Ticket/backlog có owner, theo dõi | Theo kênh hỗ trợ thông thường |

**Severity dựa trên tác động**, không dựa riêng vào CPU 95% hay số pod restart. Một pod crash nhưng có đủ replica có thể chỉ là event; sai quyền IAM khiến một tenant lớn không thể thanh toán có thể là P1 dù CPU bình thường.

Khi chưa biết chính xác phạm vi, ghi **mức tạm thời** và review lại sau khi có dữ liệu. Có thể nâng hoặc hạ severity theo quan sát mới; lưu lý do trong timeline. Sự cố mất dữ liệu hoặc an toàn thông tin cần theo quy trình chuyên biệt, không chỉ theo ngưỡng 5xx.

### 4.1. Điều kiện kích hoạt major incident

Các ví dụ:

- Khách hàng không thể thực hiện hành động kinh doanh cốt lõi trên diện rộng.
- SLO error budget bị tiêu hao nhanh và tiếp tục tăng.
- Cần nhiều nhóm thay đổi thành phần hạ tầng phụ thuộc lẫn nhau.
- Có nghi vấn rò rỉ dữ liệu, truy cập trái phép, mất dữ liệu hoặc cấu hình quyền đặc biệt nguy hiểm.
- Khôi phục vượt ngưỡng thời gian xử lý bình thường hoặc liên tục xảy ra cùng một lỗi.

Không đợi xác định nguyên nhân gốc rồi mới mở incident; mục tiêu của cơ chế này chính là **phối hợp trong điều kiện chưa chắc chắn**.

## 5. Quy trình ứng cứu theo các giai đoạn

```mermaid
flowchart LR
    A[Detect & Triage] --> B[Declare & Assign Roles]
    B --> C[Stabilize / Contain]
    C --> D[Investigate & Mitigate]
    D --> E[Verify Recovery]
    E --> F{SLO / nghiệp vụ đạt?}
    F -->|Chưa| D
    F -->|Đạt| G[Communicate Resolution]
    G --> H[Postmortem & Follow-up]
```

### 5.1. Detect & Triage — phát hiện và xác nhận

1. Ghi thời điểm alert/customer report, nguồn phát hiện, dịch vụ, môi trường và triệu chứng.
2. Xác định liệu tác động có đang xảy ra hay chỉ là nhiễu giám sát: request thành công/thất bại, loại người dùng, vùng, tenant, giao dịch nghiệp vụ.
3. Phân loại tạm thời và gán người nhận trách nhiệm; xác nhận người on-call đã phản hồi.
4. Tìm nhanh các thay đổi gần thời điểm bắt đầu: deploy image, chỉnh RAM policy, security group, RDS parameters, ALB routing, scaling.
5. Nếu ảnh hưởng lớn, kích hoạt IC và war room; tránh nhiều nhóm độc lập thay đổi production.

**Triage không có nghĩa là chứng minh root cause.** “Bắt đầu sau deploy v2” chỉ là tương quan thời gian; lỗi có thể do RDS bão hòa, traffic tăng hoặc sự cố bên ngoài cùng lúc.

### 5.2. Declare & Assign Roles — công bố và phân việc

IC mở một mã incident, ví dụ `INC-2026-1129-01`, đặt một nguồn thông tin chính và một kênh bridge. Ghi rõ:

```text
Incident ID:      INC-2026-1129-01
Title:            order-api 5xx increase after rollout
Severity:         P1 (provisional)
Start (UTC):      <confirmed or estimated>
Detection (UTC):  <alert timestamp>
Incident Commander: <person/role>
Operations Lead:    <person/role>
Communications Lead:<person/role>
Scribe:             <person/role>
Affected scope:     <region, services, tenants, functions>
Current customer impact: <known/unknown>
Immediate goal:     <restore checkout/order creation>
Next status update: <UTC time>
Source of truth:    <incident document / ticket URL>
```

Một hội thoại chat không tự động trở thành bản ghi bền vững; cần trích link quyết định, giữ audit trail và bảo đảm thành viên mới có thể đọc incident summary mà không phải xem hàng trăm tin nhắn.

### 5.3. Stabilize / Contain — ngăn tác động lan rộng

Các biện pháp có thể cân nhắc:

- Tạm dừng rollout hoặc thay đổi cấu hình liên quan.
- Chặn traffic tới một revision lỗi, rollback image hoặc chuyển blue-green selector về bản ổn định.
- Giảm tải hoặc giới hạn traffic không quan trọng để bảo vệ DB/queue và SLO cốt lõi.
- Cách ly workload/credential bị nghi tấn công theo quy trình an ninh.
- Đảm bảo không có hai kỹ sư cùng sửa một đối tượng ACK, RAM hoặc ALB ở các hướng đối nghịch.

Mitigation phải **cân bằng tốc độ phục hồi và tác động phụ**. Ví dụ tăng số replica khi RDS đã hết connection có thể khiến sự cố nặng hơn. Khi nghi mất dữ liệu hoặc xâm nhập, một số thao tác restart/xóa pod/log có thể phá hủy bằng chứng cần bảo toàn.

### 5.4. Investigate & Mitigate — điều tra và xử lý

Operations Lead chia các giả thuyết có thể kiểm tra:

| Giả thuyết | Dấu hiệu hỗ trợ | Phép kiểm tra | Điều chỉnh có kiểm soát |
| --- | --- | --- | --- |
| Bản `v2` gây regression | 5xx chỉ ở revision mới | ARMS metric/log theo `service.version`, compare v1/v2 | Dừng rollout, revert source GitOps |
| RDS connection pool cạn | Timeout DB, connection tăng, latency truy vấn | ARMS trace, RDS/CloudMonitor, log pool | Giảm concurrency, chỉnh pool an toàn, kiểm tra query |
| Secret/permission bị thay | `AccessDenied`, STS/IAM 403 sau một thay đổi | ActionTrail, RAM policy, OSS/RDS logs | Khôi phục policy có review hoặc đổi credential |
| Network/security group đổi | Request timeout tới dependency, lỗi theo subnet | VPC/SG/ACK NetworkPolicy, flow logs khi bật | Khôi phục rule đúng phạm vi |
| Node/cluster thiếu capacity | Pod Pending/OOM, readiness không đạt | ACK events, node pressure, HPA/requests | Giảm surge, bổ sung capacity theo quota |
| ALB/Ingress routing sai | Request đi nhầm backend hoặc không tới pod Ready | ALB health, ingress/controller logs, endpoints | Chỉnh routing/Service theo runbook |

Với mỗi giả thuyết, ghi bằng chứng **ủng hộ và phản bác**. Nếu kết quả không phù hợp, loại bỏ hoặc sửa giả thuyết; không lặp thử nghiệm không kiểm soát.

### 5.5. Verify Recovery — xác minh hồi phục

Sau mitigation, cần quan sát đủ thời gian để xác nhận:

- Request hợp lệ thành công từ nhiều đường đi quan trọng (không chỉ `/health`).
- Error rate và p95/p99 trở về giới hạn trong thời gian quan sát đã định.
- RDS, cache, queue, OSS và dependency không còn bị dồn lỗi hoặc backlog bất thường.
- Số replica/pod Ready, ALB healthy targets, autoscaling và alerts ổn định.
- Không còn tác động khách hàng kéo dài do job backlog, giao dịch bị treo hoặc cache bẩn.
- Có xác nhận từ owner nghiệp vụ hoặc synthetic tests khi phù hợp.

**Recovery ≠ root cause resolved.** Có thể đóng giai đoạn ứng cứu khi dịch vụ đã ổn định sau rollback nhưng tiếp tục điều tra nguyên nhân gốc ở postmortem/problem ticket.

## 6. Nhật ký sự cố: cấu trúc, thời gian và bằng chứng

Nhật ký tốt phải giúp trả lời: **lúc nào xảy ra chuyện gì, ai biết gì tại thời điểm đó, vì sao chọn hành động nào, kết quả ra sao?** Nó không chỉ ghi các câu “đã xử lý xong”.

### 6.1. Các trường tối thiểu

| Trường | Cách ghi |
| --- | --- |
| Time (UTC) | Mốc thời gian ISO 8601 có múi giờ, ví dụ `2026-11-29T07:18:00Z` |
| Source | ARMS metric, SLS log, CloudMonitor alert, ActionTrail, ACK event, customer report |
| Type | Observation / Hypothesis / Decision / Action / Result / Update |
| Actor/Owner | Vai trò hoặc người thực hiện, tránh nhầm giữa người đề xuất và người phê duyệt |
| Description | Câu ngắn, chính xác, không dùng kết luận chưa được chứng minh |
| Evidence | URL dashboard/query, event ID, deployment revision, change ID, log/trace ID đã ẩn dữ liệu nhạy cảm |
| Status/Next step | Planned / Running / Completed / Failed; việc gì và ai làm tiếp |

Ví dụ bảng timeline:

| Thời điểm UTC | Loại | Nội dung | Chủ sở hữu/bằng chứng |
| --- | --- | --- | --- |
| 07:01 | Observation | Canary `order-api:v2` tăng từ 5% lên 20% | Git commit/revision |
| 07:05 | Observation | ARMS ghi nhận 5xx tổng tăng từ 0,3% lên 4,8% | Link metric; window 5 phút |
| 07:07 | Decision | Mở P1; tạm dừng rollout; lập nhóm ứng cứu | IC |
| 07:09 | Hypothesis | v2 có thể gây lỗi timeout khi ghi RDS | App SME; chờ trace |
| 07:12 | Action | Đặt traffic về stable theo quy trình GitOps | Ops Lead; PR/commit |
| 07:16 | Result | Traffic stable ~100%; lỗi bắt đầu giảm | ALB/Ingress metrics |
| 07:24 | Observation | 5xx dưới 1% trong 10 phút; create order test PASS | SLS/ARMS/synthetic test |
| 07:28 | Decision | Tuyên bố phục hồi, bắt đầu theo dõi ổn định | IC |

Các số là ví dụ; cần làm rõ **định nghĩa khoảng quan sát**. Ví dụ “5xx dưới 1% trong 10 phút” chỉ hợp lý nếu dashboard thực sự đo dữ liệu 10 phút và có đủ request.

### 6.2. Bốn loại câu cần phân biệt

- **Quan sát đã xác nhận:** “07:05Z, có 120 lỗi 5xx/2.500 request trong cửa sổ 5 phút trên ALB”.
- **Giả thuyết:** “có thể v2 thay đổi logic retry và gây tải DB”.
- **Quyết định:** “ưu tiên giảm traffic canary để giữ đơn hàng thành công”.
- **Hành động và kết quả:** “07:12Z đã cập nhật commit; 07:16Z ALB metric cho thấy traffic v2 còn rất thấp”.

Không ghi “v2 làm sập DB” trước khi chứng minh chuỗi nhân quả. Trong postmortem, có thể bổ sung phân tích mới nhưng không nên sửa lại timeline khiến các ghi nhận tại thời điểm ứng cứu mất dấu. Sửa lỗi thực tế bằng **bản đính chính có timestamp** hoặc hệ thống có version history.

### 6.3. Múi giờ và đồng hồ hệ thống

- Chọn **UTC** cho timeline chính; ghi rõ timezone nếu xuất dữ liệu từ console theo giờ địa phương.
- Ghi phân biệt **event time**, **log ingestion time**, **alert firing time**, **triage time** và **human action time**.
- Với SLS, trường timestamp event và thời gian thu thập có thể khác nhau nếu collector backlog hoặc hệ thống lệch giờ.
- Với ActionTrail và CI/CD, đối chiếu timestamp của audit/API call, thời điểm Git commit và thời điểm thực tế resource thay đổi.
- Nếu nguồn thời gian lệch nhau, ghi mức không chắc chắn: “khoảng 07:02–07:04Z” tốt hơn khẳng định sai chính xác từng giây.

### 6.4. Quy tắc lưu bằng chứng

Lưu link tới dashboard SLS/ARMS/CloudMonitor, trace ID, alert ID, change ID, revision, image digest và audit trail. **Không chép plaintext token, customer PII, payload nhạy cảm hoặc thông tin bảo mật toàn diện** vào tài liệu incident phổ biến rộng. Giới hạn quyền đọc theo nhóm được phép và lưu chứng cứ theo chính sách retention/forensics. Nếu log trong SLS sắp hết retention, cần quyết định giữ bằng chứng sớm theo quy trình bảo mật, tránh thay đổi TTL tùy tiện.

## 7. Thu thập bằng chứng trên Alibaba Cloud

### 7.1. Nguồn dữ liệu quan trọng

| Dịch vụ/công cụ | Dữ liệu cần quan sát | Câu hỏi hỗ trợ |
| --- | --- | --- |
| **CloudMonitor** | ECS CPU/RAM/network, RDS metrics, tài nguyên cloud và alarm | Hạ tầng có chạm giới hạn hoặc bất thường đồng thời? |
| **ARMS** | APM, latency, request/error rate, distributed trace và dependency | Bản v2 hay RDS/OSS đang làm request chậm? |
| **Simple Log Service (SLS)** | Structured logs, error_type, trace_id, status, log của container/gateway | Request nào lỗi, exception cụ thể là gì? |
| **ActionTrail** | Alibaba Cloud API activity và sự kiện thay đổi quyền/tài nguyên theo phạm vi hỗ trợ | Ai/role nào đã thay đổi cấu hình cloud và khi nào? |
| **ACK/Kubernetes** | Deployment revision, events, pod readiness, restart, HPA, node capacity | Rollout đã hoàn thành chưa, pod có bị OOM/Pending? |
| **ALB/Ingress** | Request code, backend health, target group/route, latency | Lỗi bắt đầu tại gateway hay application backend? |
| **RDS** | Connection count, CPU/IOPS, slow queries, database errors | DB hết connection hoặc bị lock/truy vấn chậm? |
| **OSS/RAM/KMS** | AccessDenied, audit operations, role/policy/key state | Lỗi truy cập dữ liệu hay quyền tạm đã hết hạn? |
| **GitOps/CI/CD** | Commit, image digest, deployment/rollout history, sync status | Có thay đổi nào gần thời điểm sự cố? |

Không phải mọi nguồn được bật sẵn hoặc có cùng retention. Đội vận hành cần xác định dịch vụ/region/tài khoản nào đang có quyền truy cập và thu thập log trước khi incident xảy ra. Nếu không có trace của request vì sampling, dùng metrics/logs để bù đắp; không kết luận “không có lỗi” chỉ vì không tìm được trace.

### 7.2. Ví dụ truy vấn SLS để điều tra HTTP 5xx

Giả định Standard Logstore đã parse JSON thành field `service`, `environment`, `status_code`, `latency_ms`, `error_type` và có field indexes với type phù hợp; nếu chưa có index, câu truy vấn sẽ không hoạt động như mong muốn.

Truy vấn tìm bản ghi 5xx trong **time range đã chọn trên console**:

```text
service:order-api and environment:prod and status_code>=500
```

Thống kê số lỗi theo loại:

```sql
service:order-api and status_code>=500 |
SELECT error_type, COUNT(*) AS errors
GROUP BY error_type
ORDER BY errors DESC
LIMIT 20
```

Theo dõi tổng request và số server error theo phút (chỉ đúng khi **mỗi HTTP request tạo một event request-summary**):

```sql
service:order-api |
SELECT
  date_trunc('minute', __time__) AS minute,
  COUNT(*) AS total,
  COUNT_IF(status_code >= 500 AND status_code < 600) AS server_errors
GROUP BY minute
ORDER BY minute ASC
LIMIT 1000
```

Nếu một request ghi nhiều log event, `COUNT(*)` sẽ đếm event chứ không phải request; nên dùng metric HTTP server/gateway đầy đủ hoặc thiết kế request-summary riêng. Khi cần p95, field `latency_ms` phải được index đúng kiểu số và phải xác nhận ý nghĩa latency là thời gian phía app hay gateway.

Truy vấn tìm `trace_id` cụ thể:

```text
trace_id:8eaf6b7d209b49d68f8f327be234891b
```

Trace ID trên là ví dụ, không liên hệ hệ thống thật. Nếu cần trích bằng chứng vào postmortem, ưu tiên link bảo vệ quyền truy cập thay vì xuất toàn bộ log chứa dữ liệu nhạy cảm.

### 7.3. Lệnh kubectl phục vụ quan sát rollout

```bash
# Chạy trên namespace/môi trường đã được phép; chỉ đọc trạng thái.
kubectl -n commerce get deployment order-api -o wide
kubectl -n commerce rollout status deployment/order-api --timeout=60s
kubectl -n commerce describe deployment order-api
kubectl -n commerce get pods -l app=order-api -o wide
kubectl -n commerce get events --sort-by=.lastTimestamp
```

Lưu ý `rollout status` có thể trả kết quả lỗi timeout khi rollout chưa hoàn tất, nhưng không phải hành động khôi phục. Muốn đọc log pod cần chọn đúng container/revision và thời gian, chú ý pod đã restart có thể cần `kubectl logs --previous` nếu vẫn còn dữ liệu. Các lệnh quan sát cũng cần Kubernetes RBAC đúng phạm vi.

Nếu đang dùng Argo CD/Flux/Argo Rollouts, trạng thái của Deployment có thể không phản ánh đầy đủ traffic split hoặc sync của nguồn Git; cần kiểm tra **controller thực tế sở hữu rollout**.

### 7.4. Liên kết hành động cloud với thay đổi ứng dụng

Giả sử lỗi `OSS AccessDenied` xuất hiện lúc 07:05Z. Tìm ở ActionTrail xem có đổi RAM role/bucket policy hay không; trong CI/CD xem có đưa bản `v2` dùng role mới hay không; trong SLS kiểm tra error_type; trong ARMS kiểm tra request nào thất bại. Chỉ khi các chứng cứ khớp, nhóm mới có cơ sở nói thay đổi quyền là một yếu tố gây lỗi.

ActionTrail phản ánh các API events được dịch vụ hỗ trợ và theo cấu hình/kỳ lưu trữ đang có; nó không thay thế log ứng dụng hoặc audit tại database. Cần ghi link, event ID và giới hạn bằng chứng khi điều tra.

## 8. Quyết định mitigation và rollback dưới áp lực

Trong incident, ưu tiên giảm tác động lên người dùng, nhưng mỗi hành động có rủi ro phụ. IC nên yêu cầu Operations Lead mô tả **lợi ích dự kiến, phạm vi tác động, cách xác minh và cách quay lại** trước khi thực hiện thay đổi đáng kể.

| Phương án | Khi có thể hữu ích | Rủi ro/điểm cần xác minh |
| --- | --- | --- |
| Giảm traffic canary / abort rollout | Regression chỉ ở version mới | Weighted traffic thực tế, GitOps controller, thời gian cập nhật route |
| Chuyển blue-green về môi trường cũ | Green lỗi nhưng blue còn phục vụ | Schema dữ liệu và session/event tương thích |
| Rollback Deployment image | Bản mới lỗi logic hoặc config | Thời gian thay pod, readiness, graceful shutdown, state trong Git |
| Tạm tắt feature flag | Lỗi trong chức năng có toggle | Flag có thực sự ngắt đường lỗi? Có thay đổi dữ liệu không? |
| Tăng replica | Application CPU bound, có đủ dependency capacity | RDS/cache có thể bị quá tải hơn, thiếu quota/IP/node |
| Giảm tải/rate limit | Bảo vệ dependency khỏi quá tải, ưu tiên giao dịch cốt lõi | Ảnh hưởng khách hàng, cần thông báo, tránh chặn nhầm |
| Khôi phục security group/RAM policy | Sai cấu hình quyền/mạng được xác nhận | Không mở quyền rộng hơn cần thiết; kiểm tra audit |
| Failover/DR | Vùng hoặc hạ tầng chính mất khả năng phục vụ | RPO/RTO, đồng bộ dữ liệu, tính nhất quán và DNS/traffic cutover |

**Không tự động cho rằng rollback ứng dụng = rollback database.** Nếu `v2` đã ghi định dạng không tương thích, `v1` có thể không đọc được. Đối với dữ liệu, ưu tiên migration tương thích kiểu **expand → migrate → contract**, idempotent events và chuẩn bị rollback ở lớp nghiệp vụ trước khi phát hành.

### 8.1. GitOps và “drift quay lại”

Nếu `order-api` được Argo CD/Flux quản lý, lệnh:

```bash
kubectl -n commerce rollout undo deployment/order-api
```

có thể cứu tình huống tạm thời, nhưng **GitOps controller có thể đưa image lỗi quay lại** vì bản `v2` vẫn trong Git. Runbook cần gồm bước cập nhật/revert commit trong repository, kiểm tra sync status và khôi phục health. Với Argo Rollouts, dùng đúng cơ chế abort/rollback của controller và cập nhật nguồn sự thật; tránh nhiều công cụ đồng thời chỉnh traffic weight.

### 8.2. Freeze thay đổi và quản lý quyền

Khi đang có major incident, có thể tạm dừng các deploy/change không phục vụ khắc phục để giảm nhiễu. Tuy nhiên **change freeze không đồng nghĩa cấm mọi thay đổi khẩn cấp**: thay đổi ứng cứu vẫn phải có owner, review phù hợp và log hành động. Nếu cần mở rộng quyền RAM tạm để chẩn đoán, ghi rõ hạn sử dụng và thu hồi sau incident.

## 9. Truyền thông trong và ngoài tổ chức

Một incident chưa được giải quyết vẫn cần thông tin cập nhật đáng tin cậy. Communications Lead nên giữ một thông điệp chính, đồng bộ với IC, có thời điểm cập nhật tiếp theo.

### 9.1. Nội dung status update chuẩn

Một bản cập nhật tốt trả lời năm câu hỏi:

1. **Điều gì đang xảy ra?** Mô tả triệu chứng và tính năng bị ảnh hưởng bằng ngôn ngữ khách hàng hiểu.
2. **Ai/cái gì bị ảnh hưởng?** Region, dịch vụ, tenant hoặc nhóm request; nêu “đang xác minh” nếu chưa chắc.
3. **Nhóm đang làm gì?** Tạm dừng rollout, chuyển về stable, theo dõi RDS...
4. **Trạng thái hiện tại?** Investigating, Identified, Mitigating, Monitoring hoặc Resolved theo quy ước tổ chức.
5. **Khi nào cập nhật tiếp?** Thời điểm rõ ràng kèm timezone; không hứa ETA khôi phục nếu chưa có cơ sở.

### 9.2. Mẫu thông báo nội bộ

```text
[INC-2026-1129-01] P1 — order-api errors
Time: 2026-11-29 07:10 UTC
Status: Investigating / Mitigating
Impact: Một số request tạo đơn hàng tại region <region> lỗi 5xx.
Evidence: ALB/ARMS tăng lỗi từ khoảng 07:05 UTC; phạm vi khách hàng đang xác minh.
Action: Đã tạm dừng canary v2; nhóm ứng cứu kiểm tra RDS và đường routing.
Next update: 07:25 UTC.
Owner: Incident Commander / Communications Lead
```

### 9.3. Mẫu thông báo hướng khách hàng

```text
Chúng tôi đang điều tra tình trạng một số yêu cầu tạo đơn hàng bị lỗi
tại <dịch vụ/khu vực được xác nhận>. Nhóm kỹ thuật đã thực hiện các
biện pháp giảm tác động và tiếp tục theo dõi khả năng phục vụ.
Chúng tôi sẽ cập nhật tiếp vào <thời điểm, múi giờ>.
```

Thông báo ngoài cần được duyệt theo quy trình tổ chức, đặc biệt khi có dữ liệu cá nhân, bảo mật hoặc nghĩa vụ hợp đồng. **Không phỏng đoán nguyên nhân, đổ lỗi vendor/nhân sự, đưa số liệu chưa kiểm chứng hoặc cam kết thời điểm phục hồi vô căn cứ.**

### 9.4. Cadence và handoff

Nếu P1 yêu cầu cập nhật mỗi 15–30 phút, Communications Lead phải gửi thông báo ngay cả khi chưa có tiến triển lớn: “đang điều tra, không có thêm thay đổi đã xác nhận, lần cập nhật kế tiếp...”. Nếu IC đổi severity hoặc có chuyển hướng tác động, cập nhật không chờ tới lịch. Khi chuyển ca, người nhận cần biết tình trạng service, hành động đang chạy, rủi ro, owner, incident ID và thời điểm cập nhật tiếp.

## 10. Khi nào tuyên bố incident đã phục hồi?

Nên tách ba mốc:

- **Mitigated:** đã giảm đáng kể tác động nhưng còn lỗi/trễ, hoặc chưa chắc ổn định.
- **Recovered/Resolved:** dịch vụ đáp ứng các điều kiện vận hành/nghiệp vụ được thống nhất trong một khoảng quan sát đủ.
- **Closed:** đã hoàn tất thông báo, lưu chứng cứ, giao follow-up và quy trình hậu sự cố cần thiết.

Ví dụ điều kiện `order-api`:

| Chỉ số | Ngưỡng lab minh họa | Cách xác minh |
| --- | --- | --- |
| HTTP 5xx | Dưới 1% ít nhất 15 phút, đủ số request | ALB/ARMS request counters |
| Latency | p95 dưới 400 ms theo workload cần bảo vệ | ARMS / metric histogram ứng dụng |
| Readiness | Số replica cần thiết Ready, không còn rollout lỗi | ACK controller/pods |
| Giao dịch | Tạo đơn hàng thử thành công; queue/retry backlog được kiểm tra | Synthetic/business checks |
| Dependency | RDS/OSS/network không còn tình trạng bất thường nghiêm trọng | CloudMonitor, RDS metrics, SLS |
| Giám sát | Alert không còn firing do nguyên nhân đang xử lý; telemetry vẫn hoạt động | Alert status và data freshness |

Các ngưỡng là minh họa; tổ chức phải dùng SLO thật. Nếu traffic quá thấp, một dashboard xanh không chứng minh mọi thứ đã ổn; cần synthetic test, kiểm tra người dùng bị ảnh hưởng và theo dõi các trường hợp ngoại lệ.

IC ghi quyết định “Resolved” cùng bằng chứng và owner theo dõi sau phục hồi. Không đóng incident nếu đang còn backlog dữ liệu, mất giao dịch hoặc ảnh hưởng bảo mật chưa được xử lý mà không mở ticket theo dõi với mức ưu tiên tương ứng.

## 11. Postmortem: phân tích có hệ thống, không đổ lỗi

**Blameless postmortem** đặt câu hỏi “tại sao quyết định hoặc thao tác đó có vẻ hợp lý tại thời điểm ấy?” thay vì “ai gây ra lỗi?”. Mục tiêu là tìm các điều kiện hệ thống khiến một hành động bình thường có thể gây tác động lớn: kiểm thử thiếu đường lỗi, cảnh báo không phủ vùng rủi ro, quy trình approval không kiểm tra dependency, rollback không được diễn tập, tài liệu runbook lỗi thời...

Blameless **không đồng nghĩa bỏ qua trách nhiệm**. Nhóm vẫn phải ghi hành động, quyền và hệ thống; các hành vi cố ý, gian lận hoặc vi phạm chính sách an toàn được xử lý theo quy trình phù hợp và không bị che giấu bằng thuật ngữ blameless.

### 11.1. Khi nào tổ chức postmortem?

Thường nên có postmortem nếu:

- P0/P1, mất dữ liệu, ảnh hưởng bảo mật hoặc sự cố vượt SLO/error budget quan trọng;
- Sự cố lặp lại có mẫu hình chung;
- Near miss: sai cấu hình suýt gây ảnh hưởng lớn nhưng được chặn bởi guardrail;
- Thao tác khôi phục phức tạp bộc lộ khoảng trống về quy trình/observability.

Nên chốt **deadline và owner** sớm sau khi phục hồi. Mốc như “bản nháp trong vài ngày làm việc” là quy ước nội bộ, không phải yêu cầu của Alibaba Cloud. Cần đủ thời gian thu thập bằng chứng trước khi retention của logs/traces hết hạn.

### 11.2. Cấu trúc postmortem

Một tài liệu có thể gồm:

1. **Thông tin chung:** incident ID, severity, trạng thái, date/time, owner, reviewer, affected regions/services.
2. **Executive summary:** mô tả điều xảy ra và hệ quả bằng 3–6 câu, tránh jargon không cần thiết.
3. **Customer/business impact:** số request, số tenant, thời gian bị ảnh hưởng, mức mất/độ trễ dữ liệu và giới hạn đo.
4. **Detection/response:** nguồn phát hiện, thời gian phản hồi, thời gian mitigation/recovery.
5. **Timeline:** sự kiện từ trước khi xảy ra cho tới khi hoàn tất phục hồi, link bằng chứng và quyết định.
6. **Contributing factors:** chuỗi kỹ thuật và điều kiện tổ chức/kỹ thuật giúp lỗi lan rộng.
7. **What went well / What could improve:** điều hữu ích và khoảng trống trong ứng cứu.
8. **Corrective/preventive actions:** owner, deadline, acceptance criteria, priority và trạng thái.
9. **Follow-up:** kiểm thử regression, drill, chủ sở hữu action items và thời gian review hiệu quả.

### 11.3. Phân tích nhân quả thay vì “5 Whys” máy móc

Ví dụ giả định:

```mermaid
flowchart TD
    A[Order creation 5xx tăng] --> B[Ứng dụng timeout khi lấy DB connection]
    B --> C[Canary v2 tăng concurrency / retry]
    B --> D[RDS connection gần giới hạn]
    C --> E[Load test không bao phủ retry under failure]
    C --> F[Rollout tiếp tục khi p95 và 5xx đang xấu]
    D --> G[Không có alert pool saturation theo version]
    F --> H[Chưa có automatic analysis gate]
```

Câu chuyện “người triển khai quên bấm rollback” không giải thích hệ thống. Những câu hỏi hữu ích hơn:

- Tại sao v2 gây tải database nhiều hơn dự kiến?
- Vì sao pre-production test không tạo điều kiện tương đương?
- Vì sao deployment không tự tạm dừng khi lỗi tăng?
- Vì sao metric DB pool saturation không có dashboard/alert?
- Tại sao runbook rollback không đề cập GitOps reconciliation?

Không bắt buộc mọi sự cố có một **root cause duy nhất**. Một lỗi có thể cần nhiều điều kiện đồng thời mới tạo tác động; tài liệu phải ghi các yếu tố góp phần và mức chắc chắn.

### 11.4. Tránh hindsight bias

Khi sự cố đã giải quyết, bằng chứng nhìn như hiển nhiên. Nhưng tại 07:07Z, nhóm có thể chưa có trace hoặc chưa biết RDS đang quá tải. Postmortem phải phân biệt **điều biết tại thời điểm ứng cứu** với **điều học được sau đó**. Đây là cách xác định cải tiến thực tế cho alert, dashboard và runbook.

## 12. Action items phải kiểm chứng được

Một postmortem dài mà không tạo thay đổi thì không có nhiều giá trị. Mỗi action item nên có **vấn đề cụ thể, owner, mức ưu tiên, hạn hoàn thành, điều kiện nghiệm thu và cách xác minh hiệu quả**.

| Action | Owner (ví dụ) | Ưu tiên | Điều kiện nghiệm thu |
| --- | --- | --- | --- |
| Bổ sung kiểm thử retry/connection-pool trong CI hoặc staging | App Team | P1 | Load test tái hiện kịch bản, có threshold và kết quả PASS |
| Gắn dashboard và alert RDS pool saturation | Observability Team | P1 | Alert phát hiện kịch bản test trước khi error rate vượt ngưỡng |
| Thêm canary analysis gate theo 5xx/p95 và minimum sample size | Platform Team | P1 | Canary bị tạm dừng khi giả lập regression trên staging |
| Cập nhật runbook rollback GitOps | Release Owner | P1 | Diễn tập revert commit và xác nhận không bị sync lại v2 |
| Chuẩn hóa timeline template/UTC và link ActionTrail | SRE | P2 | Một buổi drill dùng template, reviewer xác nhận đủ bằng chứng |
| Đánh giá giới hạn DB connection và capacity headroom | DBA/Platform | P2 | Có sizing report và cảnh báo sớm khi tăng tải |

Không để action “cải thiện monitoring” mà không biết **metric nào**, **ngưỡng nào** và **kiểm thử nào chứng minh**. Với action có chi phí, ghi dự kiến thêm log/trace storage, ARMS/CloudMonitor usage hoặc compute để người phê duyệt cân nhắc.

### 12.1. Phân loại hành động theo hiệu quả

- **Prevent:** giảm xác suất sự cố tái diễn (kiểm thử tải, schema validation, IAM policy review).
- **Detect:** phát hiện sớm hơn (alert theo dependency, synthetic monitoring, error-budget burn rate).
- **Mitigate:** giảm blast radius (canary 5%, circuit breaker, quota, rollback automation).
- **Recover:** giảm thời gian hồi phục (runbook, backup/restore drill, GitOps revert nhanh).

Đừng chỉ thêm cảnh báo cho tất cả hậu quả. Cảnh báo nhiều nhưng không actionable có thể gây mệt mỏi cho on-call. Ưu tiên hành động phù hợp nguyên nhân và đo hiệu quả qua các lần diễn tập.

## 13. Ví dụ hoàn chỉnh: sự cố sau canary Spring Boot trên ACK

### 13.1. Kiến trúc ban đầu

```mermaid
flowchart LR
    U[Client] --> ALB[ALB/Ingress]
    ALB --> APIv1[order-api v1 stable]
    ALB --> APIv2[order-api v2 canary]
    APIv1 --> RDS[(RDS)]
    APIv2 --> RDS
    APIv1 --> OSS[(OSS)]
    APIv2 --> OSS
    APIv1 --> ARMS[ARMS/SLS]
    APIv2 --> ARMS
    RDS --> MON[CloudMonitor]
    DEPLOY[CI/GitOps] --> APIv2
```

Giả sử `v2` đưa vào cơ chế retry request DB mới. Khi canary tăng từ 5% lên 20%, lượng truy vấn lại tăng, connection pool gần cạn và cả stable lẫn canary có thể bị ảnh hưởng qua RDS dùng chung. Điều này minh họa vì sao **canary giới hạn traffic v2 nhưng chưa chắc giới hạn được blast radius của dependency dùng chung**.

### 13.2. Timeline giả định

| UTC | Sự kiện | Bằng chứng/diễn giải |
| --- | --- | --- |
| 07:00 | GitOps đưa v2 lên canary 5% | PR/image digest/sync event |
| 07:01 | Canary tăng lên 20% | Argo Rollouts/Ingress configuration |
| 07:05 | ALB 5xx lên 4,8%, p95 900 ms | ARMS/ALB dashboard |
| 07:06 | CloudMonitor cho thấy RDS connection tăng bất thường | RDS metric |
| 07:07 | On-call xác nhận lỗi tạo đơn hàng, mở P1 | Incident ID, Scribe |
| 07:08 | IC phân vai Ops/Comms/Scribe/DB SME | Incident log |
| 07:10 | Tạm dừng rollout, khóa các deploy khác trong phạm vi ảnh hưởng | GitOps/runbook |
| 07:12 | Giảm traffic canary về stable, rollback cấu hình v2 trong Git | PR/change ID |
| 07:16 | Error rate bắt đầu giảm, DB connection về gần baseline | ALB/ARMS/CloudMonitor |
| 07:24 | 5xx dưới 1% trên cửa sổ đủ mẫu, synthetic order test PASS | Monitoring và business check |
| 07:28 | IC tuyên bố recovered và mở ticket theo dõi | Incident summary |
| 08:00 | Lập danh sách bằng chứng và action items ban đầu | Postmortem draft |

Đây là một tình huống học tập; không thể kết luận retry ở v2 là nguyên nhân gốc chỉ từ timeline. Cần code diff, trace, số retry, SQL/connection metrics và phép thử tái hiện có kiểm soát.

### 13.3. Phép tính tác động

Nếu tổng 20.000 request tạo đơn hàng trong cửa sổ ảnh hưởng có 1.200 request trả 5xx, tỷ lệ lỗi request là:

```text
1.200 / 20.000 × 100 = 6%
```

Nhưng số **đơn hàng không được tạo** có thể khác 1.200 vì client retry hoặc backend đã commit giao dịch trước khi trả lỗi. Muốn báo tác động nghiệp vụ cần kiểm tra idempotency key, database transaction và số giao dịch duy nhất bị ảnh hưởng. Không đồng nhất HTTP 5xx với số khách hàng bị mất đơn hàng.

### 13.4. Hành động ứng cứu và quyết định

IC chọn mitigation “giảm canary và dừng mở rộng” thay vì ngay lập tức tăng 10 replica, vì RDS connection đã gần giới hạn; tăng replica có thể mở thêm pool và làm nặng vấn đề. Operations Lead chịu trách nhiệm thực hiện thay đổi GitOps, DB SME theo dõi connection/slow query, Scribe ghi revision/commit/timestamp, Communications Lead cập nhật khách hàng theo cadence đã công bố.

### 13.5. Postmortem rút gọn

**Tóm tắt:** Canary v2 thay đổi chiến lược retry; trong giai đoạn 20% traffic xuất hiện nhiều DB retries, làm tăng connection pressure và tỷ lệ 5xx. Mitigation là dừng canary, trả traffic về stable, xác minh p95 và 5xx. Nhóm cần kiểm tra kỹ lại retry policy và điều kiện tải đã tái hiện trước khi kết luận nhân quả cuối cùng.

**Điểm tốt:** có metrics ALB/ARMS, RDS và quy trình revert Git; Scribe ghi rõ mốc phát hành và mitigation.

**Điểm chưa tốt:** canary gate chưa xét DB pool saturation; thiếu load test khi RDS trả lỗi; một số log thiếu version label.

**Cải tiến:** kiểm thử retry có giới hạn, bảo vệ connection pool, canary analysis gate theo error rate/p95, alert RDS saturation, diễn tập rollback và xác minh tính đúng của idempotent order creation.

## 14. Quản lý thay đổi trong và sau incident

Incident response thường có **emergency change**: rollback image, mở lại quyền IAM đúng, sửa security group, giảm traffic hoặc thay thông số DB. Đây vẫn là thay đổi production và cần kiểm soát.

### 14.1. Mẫu change log trong incident

```text
Incident ID:         INC-2026-1129-01
Change ID:           CHG-XXXX
Proposed action:     Revert canary traffic to stable
Owner/executor:      <Ops Lead>
Approver:            <IC / authorized approver>
Target:              <ACK namespace/service/rollout>
Expected effect:     Reduce 5xx by removing v2 traffic
Risk/side effects:   <connection draining, in-flight requests>
Rollback of action:  <restore previous routing if validated>
Start time UTC:      <...>
End time UTC:        <...>
Evidence:            <Git commit, Argo sync, ARMS graphs>
Result:              <measured outcome>
```

Không cấp quyền RAM quá rộng chỉ vì cần chạy nhanh; trong trường hợp phải dùng break-glass access, ghi người cấp, thời gian, lý do, scope và bước thu hồi sau incident. Giữ ActionTrail/audit events nếu chúng thuộc phạm vi bằng chứng.

### 14.2. Kết nối postmortem và change management

Các action items có thể trở thành:

- Change request sửa cấu hình GitOps/alert/RAM;
- Ticket cải tiến ứng dụng và kiểm thử hồi quy;
- Capacity review cho ECS/ACK/RDS, backup/DR drill;
- Cập nhật runbook/đào tạo on-call;
- Quy trình phê duyệt kiểm soát rủi ro trước phát hành.

Với action cần thay đổi hạ tầng (ví dụ thêm replica hoặc nâng RDS), phải dự toán **chi phí** và đánh giá load/availability; tăng năng lực không thay thế sửa lỗi logic.

## 15. Bài thực hành diễn tập incident command

**Đề bài:** tổ chức một tabletop drill hoặc lab staging cho kịch bản “`order-api` tăng lỗi 5xx sau canary v2”. Không gây lỗi có chủ ý trên production hoặc tác động dữ liệu khách hàng thật.

### 15.1. Chuẩn bị

1. Tạo incident template và kênh giao tiếp trong hệ thống được phép.
2. Chia các vai IC, Operations Lead, Communications Lead, Scribe và ít nhất một SME.
3. Chuẩn bị dashboard giả lập hoặc staging có ARMS/SLS/CloudMonitor, log và timeline sample; không cần tạo tài nguyên phát sinh phí nếu tabletop là đủ mục tiêu.
4. Đặt severity matrix và chu kỳ cập nhật; giả định region/tenant bị ảnh hưởng.
5. Chuẩn bị thông tin thay đổi gần sự cố: GitOps rollout v2, RDS connection spike và một cảnh báo 5xx.
6. Ghi số liệu baseline: RPS, error rate, p95, health, số order transaction thành công trong lab.

### 15.2. Diễn tập theo vòng

| Giai đoạn | Tín hiệu phát cho đội | Kết quả phải tạo |
| --- | --- | --- |
| T0: Detect | Alert 5xx tăng; customer report | Ack, mở incident ID, severity tạm |
| T1: Declare | Nhiều nhóm cùng vào war room | IC phân vai và nêu immediate goal |
| T2: Investigate | RDS connection tăng, trace DB timeout | Hypothesis và kế hoạch kiểm chứng |
| T3: Mitigate | Có tùy chọn rollback v2 hoặc scale pod | Decision log với lý do, risk, owner |
| T4: Recover | Error rate giảm, synthetic order test PASS | Tiêu chí recovery và cập nhật trạng thái |
| T5: Review | Timeline hoàn chỉnh, bằng chứng và điểm trống | Draft postmortem và action items |

### 15.3. Mẫu nhật ký thực hành

```markdown
# INC-EXERCISE-001 — order-api 5xx

Severity: P1 (training scenario)
Status: Investigating / Mitigating / Monitoring / Resolved
Incident start (UTC): ...
Detected (UTC): ...
IC / Ops / Comms / Scribe: ...
Affected services and region: ...
Known customer impact: ...
Immediate objective: ...
Next update (UTC): ...

## Timeline
| UTC timestamp | Type | Evidence/fact | Owner | Decision/result |
| --- | --- | --- | --- | --- |
| ... | Observation | ... | ... | ... |

## Hypotheses
| Hypothesis | Evidence for | Evidence against | Test/owner |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

## Mitigation
Change: ...
Approver / executor: ...
Start/end time UTC: ...
Validation criteria: ...
Actual outcome: ...

## Communication
Latest status update: ...
Next update: ...

## Recovery
Time verified UTC: ...
Metrics and business checks: ...
Remaining risks: ...
```

### 15.4. Tiêu chí đánh giá

| Nhóm | Tiêu chí |
| --- | --- |
| Chỉ huy | Có IC rõ ràng, phân vai, nêu mục tiêu và owner cho từng hành động |
| Nhận định | Phân biệt observation/hypothesis, có evidence và mức độ không chắc chắn |
| Timeline | Có timestamp UTC, incident ID, change IDs, quyết định và kết quả |
| Khắc phục | Có lựa chọn mitigation hợp lý theo rủi ro, rollback hoặc cách đảo ngược |
| Truyền thông | Cập nhật đúng cadence, không đưa ETA/nguồn gốc chưa chắc |
| Recovery | Xác minh request nghiệp vụ và SLO, không chỉ pod Ready |
| Postmortem | Không đổ lỗi, có contributing factors và ít nhất ba action items đo được |
| Bảo mật/chi phí | Không lộ secret/log nhạy cảm, nêu rủi ro khi mở quyền hoặc tăng capacity |

Sau diễn tập, đánh giá khoảng trống có hệ thống: thiếu quyền đọc SLS/ARMS, khó tìm ActionTrail, không biết ai sở hữu GitOps controller, timeline thiếu múi giờ hoặc không có đường kiểm chứng nghiệp vụ. Chuyển chúng thành action items có owner.

## 16. Những lỗi thường gặp

1. **Không có Incident Commander:** mọi người tự hành động, không ai ưu tiên phục hồi và điều phối thay đổi.
2. **Quá sớm tuyên bố root cause:** tương quan sau deploy bị ghi thành kết luận nhân quả.
3. **Không ghi timeline ngay từ đầu:** sau vài giờ, đội không nhớ ai thay gì và vào lúc nào.
4. **Chỉ log thời điểm ứng dụng phát sinh lỗi:** bỏ qua detection, acknowledgement, mitigation và validation timestamps.
5. **Không phân biệt giờ UTC và giờ địa phương:** timeline các nguồn ARMS/SLS/ActionTrail không khớp.
6. **Không kiểm tra tác động nghiệp vụ:** alert hết firing nhưng đơn hàng trong queue vẫn kẹt.
7. **Rollback Kubernetes nhưng không sửa GitOps:** controller đồng bộ lại bản lỗi.
8. **Tăng replica khi dependency đã bão hòa:** RDS/cache/queue bị quá tải hơn.
9. **Dùng một postmortem để tìm người gây lỗi:** nhóm tránh ghi nhận sai sót và các điều kiện hệ thống không được cải thiện.
10. **Action item mơ hồ:** “thêm monitoring” không có chủ sở hữu hoặc điều kiện nghiệm thu.
11. **Không bảo vệ bằng chứng nhạy cảm:** token, dữ liệu khách hàng hoặc log security lan qua chat rộng quyền.
12. **Không bàn giao khi đổi ca:** người mới lặp thử nghiệm hoặc thực hiện thay đổi trái kế hoạch.
13. **Nhầm recovery với closure:** chưa xử lý backlog, quyền tạm hoặc follow-up mà đã coi xong toàn bộ.
14. **Mọi alert đều thành P1:** đội bị quá tải và bỏ lỡ sự cố thực sự nghiêm trọng.
15. **Chỉ đo chi phí sau khi tăng năng lực:** thay đổi khẩn cấp để lại tài nguyên chạy vượt nhu cầu lâu dài.

## 17. Câu hỏi tự kiểm tra

1. Incident, alert, problem và change khác nhau ở đâu? Một alert CPU 95% có chắc là incident không?
2. Vì sao IC không nên mặc định là người giỏi kỹ thuật nhất và tự chạy tất cả lệnh?
3. Severity nên được xác định theo mức tác động hay theo giá trị tuyệt đối của metric?
4. Trong nhật ký sự cố, làm thế nào phân biệt quan sát, giả thuyết, quyết định và hành động?
5. Vì sao timestamp event trong SLS có thể khác thời điểm phát alert của CloudMonitor/ARMS?
6. Nếu 5xx tăng ngay sau `v2`, cần những bằng chứng nào trước khi xác định v2 là nguyên nhân?
7. Khi RDS đã cạn connection, tại sao tăng replica `order-api` có thể nguy hiểm?
8. Sau `kubectl rollout undo`, vì sao GitOps có thể đưa `v2` trở lại?
9. Những tiêu chí nào đủ để tuyên bố recovered nếu HTTP 5xx đã giảm nhưng queue còn backlog?
10. Postmortem không đổ lỗi khác gì với việc bỏ qua trách nhiệm thay đổi production?
11. Một hành động “cải thiện monitoring” cần được cụ thể hóa như thế nào để kiểm chứng đã hoàn thành?
12. Nếu sự cố có dấu hiệu rò rỉ dữ liệu, cách ghi nhật ký và lưu bằng chứng phải thay đổi ra sao?
13. Làm sao tính tác động số lượng đơn hàng hỏng khi một số client tự retry và backend dùng idempotency key?
14. Khi nào cần nâng severity hoặc bàn giao IC dù chưa biết nguyên nhân gốc?
15. Bạn sẽ cải thiện những gì sau diễn tập nếu đội mất 20 phút mới xác định được ai có quyền đọc ActionTrail?

## 18. Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ đối chiếu thao tác theo sản phẩm/phiên bản được triển khai. Chính sách severity, update cadence và postmortem cần được tổ chức xác định; đây không phải cấu hình bắt buộc do Alibaba Cloud áp dụng.

- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/): phân vai và điều phối major incidents.
- [Google SRE Book — Postmortem Culture](https://sre.google/sre-book/postmortem-culture/): xây dựng postmortem có hệ thống, không đổ lỗi.
- [Google SRE Workbook — Incident Response](https://sre.google/workbook/incident-response/): tổ chức ứng cứu, chuẩn bị quy trình và diễn tập.
- [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/): metrics, alarms và tài nguyên hạ tầng.
- [Alibaba Cloud — Application Real-Time Monitoring Service](https://www.alibabacloud.com/help/en/arms/): traces, lỗi và giám sát ứng dụng.
- [Alibaba Cloud — Simple Log Service](https://www.alibabacloud.com/help/en/sls/): thu thập, index và truy vấn log.
- [Alibaba Cloud — ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/): sự kiện API và audit thay đổi tài nguyên.
- [Alibaba Cloud — ACK](https://www.alibabacloud.com/help/en/ack/): Kubernetes workloads, Deployment, logs và events.
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout status, conditions và rollback.
- [Argo CD Documentation](https://argo-cd.readthedocs.io/): GitOps desired state và reconciliation.

**Điểm cần ghi nhớ:** sự cố vận hành không chỉ là bài toán tìm và sửa bug. Một quy trình có **Incident Commander rõ ràng, timeline có bằng chứng, communication nhất quán, mitigation an toàn và postmortem với action items kiểm chứng được** giúp Alibaba Cloud workload phục hồi nhanh hơn, giảm tác động khách hàng và biến sự cố thành cải tiến bền vững về độ tin cậy, bảo mật và chi phí.
