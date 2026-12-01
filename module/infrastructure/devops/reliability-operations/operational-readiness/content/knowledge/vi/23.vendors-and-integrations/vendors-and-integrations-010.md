# Ghi nhận rủi ro còn lại khi nhóm không kiểm soát được phụ thuộc

Một dịch vụ production hiếm khi hoạt động độc lập. Ứng dụng có thể phụ thuộc vào cloud provider, DNS, identity provider, payment gateway, SaaS, nhà cung cấp dữ liệu, nền tảng gửi thông báo, thư viện hoặc đội vận hành của một hệ thống dùng chung. Nhóm sở hữu dịch vụ có thể thiết kế timeout, retry, cache, circuit breaker và phương án dự phòng, nhưng không thể trực tiếp điều khiển thời điểm nhà cung cấp gặp sự cố, thứ tự khôi phục, thay đổi nền tảng hoặc hành vi của các khách hàng khác dùng chung hạ tầng.

Phần rủi ro vẫn tồn tại sau khi đã áp dụng các biện pháp kiểm soát được gọi là rủi ro còn lại (residual risk). Nhóm cần ghi nhận rõ rủi ro này, đánh giá tác động đến dịch vụ và người dùng, xác định người có thẩm quyền chấp nhận, đặt thời hạn xem xét và theo dõi các điều kiện khiến quyết định phải được mở lại. Ghi một dòng “phụ thuộc vendor” hoặc “SLA do nhà cung cấp bảo đảm” không đủ để chứng minh dịch vụ sẵn sàng.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc ghi nhận residual risk là một phần của quyết định đưa dịch vụ vào production. Service Owner cần hiểu dependency, SLI/SLO, năng lực, cảnh báo, runbook và phương án ứng phó. Operational Readiness Review (ORR) cần xem cả biện pháp giảm thiểu lẫn rủi ro chưa thể loại bỏ, bằng chứng hỗ trợ, người chịu trách nhiệm và quyết định chấp nhận có giới hạn. Một rủi ro được ghi nhận không tự động được phép tồn tại; nó cần đi qua đúng thẩm quyền và tiêu chí readiness của tổ chức.

## 1. Hiểu rủi ro phụ thuộc và rủi ro còn lại

Rủi ro phụ thuộc xuất hiện khi một khả năng quan trọng của dịch vụ nằm ngoài quyền kiểm soát trực tiếp của nhóm sở hữu. Phụ thuộc có thể là nhà cung cấp bên ngoài, nền tảng dùng chung trong tổ chức, dịch vụ do đội khác sở hữu hoặc một chuỗi nhà thầu phụ.

### 1.1. Các loại phụ thuộc thường gặp

| Nhóm | Ví dụ | Điều nhóm dịch vụ thường không kiểm soát hoàn toàn |
|---|---|---|
| Cloud và hạ tầng | Compute, storage, managed database, network, region | Sự cố nền tảng, lịch bảo trì, quota, thứ tự phục hồi, thay đổi dịch vụ |
| Identity và bảo mật | SSO, MFA, KMS, certificate authority, secrets manager | Availability, chính sách xác thực, key service, quy trình khôi phục |
| Network và naming | ISP, DNS provider, CDN, WAF, certificate validation | Routing, propagation, global outage, control plane |
| Giao dịch và thanh toán | Payment gateway, banking API, fraud provider | Từ chối giao dịch, latency, quota, settlement và dispute |
| SaaS và nền tảng vận hành | Ticketing, monitoring, paging, CI/CD, source control | Gián đoạn tenant, API limit, data export, thay đổi tính năng |
| Dữ liệu bên ngoài | Data feed, geocoding, market data, address validation | Độ mới, độ chính xác, tính đầy đủ và quyền sử dụng dữ liệu |
| Nhà thầu và hỗ trợ | Managed service, support provider, chuyên gia on-call | Năng lực nhân sự, thời gian phản hồi, lịch trực, knowledge retention |
| Phần mềm và chuỗi cung ứng | Open-source package, vendor agent, runtime, container image | Lỗ hổng, end-of-life, maintainer availability, provenance |

### 1.2. Phân biệt dependency, risk, issue và residual risk

- **Dependency:** thành phần hoặc bên khác mà dịch vụ cần để thực hiện một chức năng.
- **Risk:** khả năng một sự kiện chưa chắc chắn xảy ra và gây ảnh hưởng đến mục tiêu.
- **Issue:** vấn đề đã xảy ra hoặc điều kiện không phù hợp đang tồn tại và cần xử lý.
- **Inherent risk:** mức rủi ro trước khi tính đến các kiểm soát cụ thể.
- **Residual risk:** phần rủi ro còn lại sau khi đánh giá các kiểm soát hiện có và hiệu lực thực tế của chúng.

Ví dụ: payment gateway là dependency. Gateway có thể ngừng phục vụ trong giờ cao điểm là risk. Gateway hiện đang trả timeout 20% là issue. Sau khi có circuit breaker, retry có giới hạn và phương án thanh toán thay thế, vẫn còn khả năng cả hai gateway cùng lỗi hoặc phương án dự phòng không đủ capacity; đó là residual risk.

Không dùng risk register để che giấu một issue đã biết. Nếu một kiểm soát bắt buộc đang không hoạt động, ghi nhận issue, owner và kế hoạch khắc phục riêng; đánh giá residual risk của dịch vụ trong thời gian issue còn tồn tại.

### 1.3. Vòng đời đánh giá rủi ro

~~~mermaid
flowchart TD
    A[Identify dependency] --> B[Describe risk scenario]
    B --> C[Assess inherent risk]
    C --> D[Identify and test controls]
    D --> E[Assess residual risk]
    E --> F{Within risk appetite?}
    F -->|No| G[Mitigate, avoid or escalate]
    F -->|Yes, with authority| H[Accept with guardrails and expiry]
    G --> I[Track actions and reassess]
    H --> I
    I --> J[Monitor triggers and review]
~~~

Quy trình này không dừng ở lúc điền risk register. Rủi ro cần được đánh giá lại khi dependency, workload, control hoặc business impact thay đổi.

## 2. Xác định phụ thuộc và mức độ quan trọng đối với dịch vụ

Không phải mọi vendor đều tạo cùng một mức rủi ro. Một dịch vụ gửi email có thể tạm trì hoãn thông báo; một payment provider có thể chặn toàn bộ giao dịch; một identity provider có thể khóa cả người dùng lẫn đội vận hành.

### 2.1. Lập dependency inventory

Với mỗi dependency, ghi:

- Tên dịch vụ, nhà cung cấp hoặc đội sở hữu.
- Chức năng được sử dụng và luồng nghiệp vụ liên quan.
- Endpoint, region, tenant, account hoặc integration ID cần thiết.
- Mức độ quan trọng và service tier.
- Owner nội bộ, backup owner và contact/escalation của vendor.
- SLA/SLO, support plan, quota và maintenance window.
- Data classification, dữ liệu gửi/nhận và nơi xử lý.
- Failure mode, giới hạn đã biết và các dependency bậc hai.
- Timeout, retry, rate limit, circuit breaker và fallback hiện tại.
- Phương án thay thế, thời gian chuyển đổi và điều kiện quay lại.
- Ngày đánh giá gần nhất và bằng chứng được dùng.

### 2.2. Vẽ dependency chain và failure domain

Một integration có thể phụ thuộc vào nhiều thành phần mà nhóm không nhìn thấy trực tiếp. Ví dụ:

~~~mermaid
flowchart LR
    U[Người dùng] --> S[Checkout service]
    S --> P[Payment API]
    P --> I[Vendor identity]
    P --> N[Vendor network / DNS]
    P --> B[Banking network]
    S --> O[Internal observability]
    O --> X[External SaaS]
~~~

Nếu hai vendor khác nhau cùng dùng một cloud region, DNS provider hoặc identity platform, chúng có thể không độc lập khi xảy ra sự cố lớn. Một hợp đồng với hai nhà cung cấp không tự động tạo ra hai failure domain.

### 2.3. Xác định criticality theo luồng nghiệp vụ

Đánh giá dependency theo câu hỏi:

- Nếu dependency mất 5 phút, 1 giờ hoặc 1 ngày thì người dùng không thể làm gì?
- Có thể tiếp tục ở degraded mode không?
- Có thể lưu công việc và xử lý sau không?
- Dữ liệu có thể mất, trùng, sai hoặc trở nên stale không?
- Có ảnh hưởng đến thanh toán, an toàn, bảo mật, quyền riêng tư hoặc nghĩa vụ hợp đồng không?
- Đội có thể tiếp tục vận hành nếu chính công cụ quản trị dependency bị lỗi không?
- Có thể chuyển sang phương án khác trong RTO không?

Một dependency có thể critical đối với một journey nhưng không critical đối với toàn bộ service. Ghi phạm vi ảnh hưởng cụ thể thay vì chỉ gán nhãn “critical vendor”.

### 2.4. Phân biệt dependency trực tiếp và gián tiếp

Dependency trực tiếp được gọi hoặc sử dụng bởi ứng dụng. Dependency gián tiếp có thể nằm trong đường xử lý của vendor, như cloud provider, DNS, identity, subprocessor, data center hoặc dịch vụ cấp chứng thư. Nếu không có thông tin đầy đủ về chuỗi phụ thuộc, ghi rõ mức độ không chắc chắn và yêu cầu vendor cung cấp bằng chứng hoặc thông tin phù hợp.

Không giả định vendor không công bố dependency nghĩa là không có dependency. Thiếu khả năng quan sát chuỗi cung ứng là một rủi ro cần ghi nhận.

## 3. Viết risk statement có thể đánh giá

Một risk statement tốt mô tả nguyên nhân, sự kiện và tác động. Cách viết này giúp người đọc hiểu điều gì có thể xảy ra, vì sao và hậu quả đối với dịch vụ.

### 3.1. Cấu trúc cause-event-impact

~~~text
Do [nguyên nhân hoặc điều kiện],
có thể xảy ra [sự kiện không chắc chắn],
dẫn đến [tác động đối với người dùng, dịch vụ hoặc tổ chức].
~~~

Ví dụ:

“Do payment provider là điểm xử lý duy nhất cho một số loại thẻ và nhóm dịch vụ không kiểm soát được thời gian khôi phục của provider, provider có thể gián đoạn trong giờ giao dịch cao điểm, dẫn đến giao dịch không hoàn tất, error budget bị tiêu thụ nhanh và doanh thu bị ảnh hưởng.”

Ví dụ khác:

“Do hệ thống paging phụ thuộc vào một SaaS và kênh đăng nhập của SaaS dùng cùng identity provider chính, khi identity provider gặp sự cố đội on-call có thể không nhận hoặc không xác nhận được page, dẫn đến thời gian phát hiện và ứng phó incident kéo dài.”

### 3.2. Tránh mô tả quá chung

Các câu như “vendor có thể lỗi”, “SaaS không ổn định” hoặc “có nguy cơ phụ thuộc bên thứ ba” không xác định được hành động. Cần làm rõ:

- Chức năng nào của vendor được sử dụng.
- Điều kiện hoặc failure mode cụ thể.
- Phạm vi và nhóm người dùng bị ảnh hưởng.
- Mức thời gian hoặc giới hạn có ý nghĩa.
- Kiểm soát nào đang giảm thiểu.
- Phần nào vẫn nằm ngoài quyền kiểm soát.

### 3.3. Tách rủi ro kỹ thuật và rủi ro nghiệp vụ

Một timeout không phải lúc nào cũng là tác động cuối cùng. Chuyển thành hậu quả có ý nghĩa:

| Failure mode | Tác động kỹ thuật | Tác động dịch vụ/nghiệp vụ |
|---|---|---|
| Payment API timeout | Request chờ và retry | Giao dịch thất bại hoặc trạng thái thanh toán không xác định |
| DNS provider outage | Hostname không phân giải | Người dùng và workload không kết nối được endpoint |
| SaaS monitoring outage | Dashboard/alert không khả dụng | On-call phát hiện chậm, incident kéo dài |
| Vendor data feed stale | Dữ liệu cập nhật chậm | Quyết định nghiệp vụ dựa trên dữ liệu cũ |
| Cloud region disruption | Resource unavailable | Mất một phần hoặc toàn bộ khả năng phục vụ |
| Support response delayed | Không nhận được hỗ trợ chuyên môn | RTO có thể vượt mục tiêu |

### 3.4. Gắn risk với SLI/SLO và RTO/RPO

Với mỗi risk scenario, xác định chỉ số hoặc mục tiêu có thể bị ảnh hưởng:

- Availability và success rate của user journey.
- Latency hoặc thời gian hoàn tất nghiệp vụ.
- Error budget burn rate.
- Queue age, backlog và data freshness.
- RTO/RPO và thời gian phục hồi dependency.
- Tỷ lệ giao dịch cần manual reconciliation.
- Thời gian phát hiện, xác nhận và escalates incident.

Không gắn mọi risk với một SLO chung. Ví dụ payment provider có thể ảnh hưởng payment success rate trong khi website availability vẫn xanh.

## 4. Đánh giá likelihood, impact và uncertainty

Đánh giá rủi ro không cần tạo ra độ chính xác giả. Dùng phương pháp thống nhất của tổ chức, ghi rõ giả định và phân biệt điều đã biết với điều chưa biết.

### 4.1. Đánh giá likelihood

Likelihood có thể xem xét:

- Lịch sử incident và outage của vendor.
- Tần suất bảo trì và thay đổi nền tảng.
- Incident công khai hoặc advisory đã được xác minh.
- Mức độ trưởng thành của kiểm soát và DR của vendor.
- Độ phức tạp, số tầng và số failure domain trong dependency chain.
- Tần suất quota/rate limit hoặc capacity constraint đã gặp.
- Mức độ thay đổi API, schema, certificate hoặc authentication.
- Tần suất và kết quả kiểm thử nội bộ.
- Thời gian kể từ lần test gần nhất và khoảng trống evidence.

Không coi việc “chưa từng gặp lỗi” là bằng chứng likelihood bằng không. Có thể là do quan sát chưa đủ lâu, chưa từng thử đúng failure mode hoặc vendor không cung cấp lịch sử phù hợp.

### 4.2. Đánh giá impact

| Chiều | Câu hỏi |
|---|---|
| Người dùng | Bao nhiêu người, tenant hoặc journey bị ảnh hưởng? |
| Availability | Có vi phạm SLO hoặc SLA bên ngoài không? |
| Latency | Thời gian hoàn thành có vượt giới hạn nghiệp vụ không? |
| Data | Có mất, trùng, sai, stale hoặc lộ dữ liệu không? |
| Security/privacy | Có ảnh hưởng identity, access, secret hoặc dữ liệu cá nhân không? |
| Financial | Có mất giao dịch, chi phí khôi phục hoặc nghĩa vụ bồi hoàn không? |
| Compliance/contract | Có nghĩa vụ thông báo, lưu trữ hoặc điều khoản hợp đồng bị ảnh hưởng không? |
| Operations | Đội có thể phát hiện, điều tra và khôi phục trong RTO không? |
| Reputation | Có làm giảm niềm tin hoặc ảnh hưởng đối tác không? |

### 4.3. Dùng thang điểm có định nghĩa

Nếu tổ chức dùng ma trận likelihood/impact, phải dùng định nghĩa và ngưỡng đã được phê duyệt. Ví dụ minh họa:

| Mức | Likelihood | Impact |
|---|---|---|
| 1 - Thấp | Hiếm trong bối cảnh và thời hạn đánh giá | Tác động nhỏ, có workaround, không ảnh hưởng mục tiêu dịch vụ |
| 2 - Trung bình | Có thể xảy ra hoặc đã có tín hiệu tương tự | Một nhóm người dùng/journey bị ảnh hưởng có giới hạn |
| 3 - Cao | Có tiền lệ hoặc điều kiện dễ tái diễn | SLO quan trọng có thể vi phạm, recovery cần phối hợp nhiều đội |
| 4 - Rất cao | Đang xảy ra, lặp lại hoặc xác suất đáng kể | Ảnh hưởng diện rộng, dữ liệu/an toàn/nghĩa vụ quan trọng có nguy cơ |

Không tự áp dụng bảng này nếu tổ chức đã có risk matrix khác. Không cộng hoặc nhân điểm một cách máy móc khi chưa có hướng dẫn. Nếu một chiều có impact nghiêm trọng như an toàn hoặc mất dữ liệu, cần tuân theo rule escalation riêng dù tổng điểm số học thấp.

### 4.4. Ghi uncertainty và evidence gap

Mỗi đánh giá nên ghi:

- Nguồn dữ liệu và ngày thu thập.
- Khoảng thời gian dữ liệu bao phủ.
- Mức độ tin cậy và giới hạn của nguồn.
- Những giả định về capacity, support và recovery.
- Điều vendor không công bố hoặc chưa xác minh.
- Kiểm soát chưa được thử hoặc chỉ thử một phần.
- Cách uncertainty có thể làm thay đổi risk rating.

Nếu không biết vendor có thể khôi phục trong 4 giờ hay 4 ngày, không được ghi RTO 4 giờ chỉ vì hợp đồng nói support phản hồi trong 4 giờ. Response time không đồng nghĩa với service restoration time.

## 5. Đánh giá kiểm soát hiện có và hiệu lực thực tế

Kiểm soát là biện pháp làm giảm likelihood, impact hoặc thời gian phát hiện/khôi phục. Cần đánh giá cả thiết kế lẫn việc kiểm soát có hoạt động trong điều kiện thật hay không.

### 5.1. Các nhóm kiểm soát

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Preventive | Ngăn hoặc giảm khả năng sự kiện xảy ra | Quota, validation, least privilege, network segmentation, change review |
| Detective | Phát hiện sự kiện sớm | Synthetic check, SLI alert, vendor status feed, audit log |
| Responsive | Giảm tác động khi sự kiện xảy ra | Circuit breaker, rate limit, failover, degraded mode, traffic shift |
| Recovery | Khôi phục trạng thái dịch vụ | Restore, replay, reconciliation, alternate provider, manual procedure |
| Governance | Bảo đảm có owner và quyết định phù hợp | Contract review, risk acceptance, escalation, periodic reassessment |

### 5.2. Kiểm soát kỹ thuật cho vendor outage

Tùy loại dependency, cân nhắc:

- Timeout hữu hạn và phù hợp với deadline nghiệp vụ.
- Retry có giới hạn, exponential backoff và jitter.
- Circuit breaker để tránh khuếch đại lỗi.
- Bulkhead và concurrency limit để bảo vệ tài nguyên nội bộ.
- Queue và deferred processing khi công việc có thể hoàn tất sau.
- Idempotency và reconciliation khi kết quả giao dịch không xác định.
- Cache hoặc stale-read mode nếu nghiệp vụ cho phép.
- Secondary provider hoặc alternate route đã được kiểm thử.
- Graceful degradation và thông báo rõ cho người dùng.
- Monitoring độc lập với chính vendor đang được giám sát.

Không bật retry vô hạn hoặc failover tự động nếu chưa hiểu semantics. Chuyển sang provider thứ hai có thể tạo giao dịch trùng, khác kết quả fraud check, khác dữ liệu hoặc vi phạm thứ tự xử lý.

### 5.3. Kiểm soát hợp đồng và vận hành

Kiểm tra:

- SLA availability, support response và service credit.
- Maintenance notice và change notification.
- Incident communication và status update.
- RTO/RPO hoặc cam kết khôi phục nếu có.
- Data export, retention, deletion và exit assistance.
- Security incident notification và audit evidence.
- Subprocessor disclosure và thay đổi chuỗi cung ứng.
- Quota, rate limit và quy trình nâng hạn mức.
- Quyền kiểm tra, báo cáo assurance và phạm vi chứng nhận.

Hợp đồng và service credit có thể giảm một phần rủi ro thương mại, nhưng không tự khôi phục dịch vụ, dữ liệu hoặc niềm tin của người dùng. Không xem SLA là biện pháp kiểm soát kỹ thuật thay thế cho fallback và recovery test.

### 5.4. Đánh giá hiệu lực kiểm soát

Với từng kiểm soát, ghi:

- Owner và cách vận hành.
- Phạm vi được bảo vệ.
- Điều kiện kích hoạt.
- Bằng chứng thiết kế.
- Bằng chứng kiểm thử gần nhất.
- Kết quả, lỗi và giới hạn đã phát hiện.
- Tần suất review.
- Dependency của chính kiểm soát đó.

Ví dụ: “Có secondary payment provider” chưa đủ. Cần biết credential có sẵn, routing có thể chuyển, provider phụ có quota/capacity, dữ liệu giao dịch có tương thích, test gần nhất khi nào và ai có quyền bật.

### 5.5. Không tính trùng hiệu quả của kiểm soát

Hai biện pháp có thể phụ thuộc cùng một nền tảng nên không độc lập. Ví dụ, hai kênh alert cùng dùng một identity provider hoặc hai provider DNS cùng đặt trên một cloud region. Khi đánh giá residual risk, xem các kiểm soát có chung failure mode không.

## 6. Xác định và mô tả residual risk

Residual risk là kết quả đánh giá sau khi đã tính đến các kiểm soát đang thực sự tồn tại và có bằng chứng. Nó phải mô tả phần không thể loại bỏ hoặc chưa thể giảm thêm trong thời gian hiện tại.

### 6.1. Các nguyên nhân thường khiến rủi ro còn tồn tại

- Nhóm không sở hữu hạ tầng hoặc không thể thay đổi hành vi vendor.
- Không có nhà cung cấp thay thế tương thích.
- Chuyển đổi provider cần nhiều tuần hoặc nhiều tháng.
- Vendor không công bố đủ thông tin về failure domain hoặc subprocessor.
- Contract không có cam kết RTO/RPO phù hợp.
- Fallback tồn tại nhưng chưa đủ capacity cho peak traffic.
- Dữ liệu hoặc giao dịch không thể chuyển đổi an toàn giữa provider.
- Phương án manual chỉ hoạt động trong giờ làm việc.
- Tooling dự phòng vẫn phụ thuộc identity, DNS hoặc network chính.
- Chi phí, thời gian hoặc rủi ro chuyển đổi khiến biện pháp bổ sung chưa khả thi.

### 6.2. Mẫu residual risk statement

~~~text
Risk ID:
Service / journey:
Dependency / vendor:
Risk owner:

Cause:
Event:
Impact:

Inherent risk:
Controls in place:
Control evidence and test date:
Control limitations:
Residual risk:
Likelihood / impact / uncertainty:
Affected SLI/SLO, RTO/RPO:

Treatment decision:
Acceptance authority:
Acceptance rationale:
Conditions / guardrails:
Expiry / review date:
Trigger for reassessment:
Action owner and due date:
Evidence links:
~~~

### 6.3. Ví dụ residual risk hoàn chỉnh

**Risk ID:** VND-PAY-014  
**Dependency:** Payment provider chính cho một số phương thức thanh toán.  
**Cause:** Nhóm không kiểm soát hạ tầng, lịch phục hồi hoặc capacity của provider. Provider phụ không hỗ trợ toàn bộ loại giao dịch.  
**Event:** Provider chính gián đoạn trong thời gian cao điểm.  
**Impact:** Một nhóm người dùng không thể thanh toán; availability SLI của checkout suy giảm; giao dịch có trạng thái không xác định cần reconciliation.

**Controls in place:** timeout theo deadline, retry giới hạn cho lỗi được phép, circuit breaker, cảnh báo theo payment success rate, queue cho một số tác vụ có thể trì hoãn, secondary provider cho nhóm giao dịch tương thích và runbook chuyển tuyến.

**Control evidence:** fault-injection test trong staging; test chuyển provider cho nhóm giao dịch được hỗ trợ; dashboard theo provider; runbook đã được owner review.

**Limitations:** Secondary provider không hỗ trợ một số recurring payment và giao dịch hoàn tiền. Không có quyền điều khiển thời gian phục hồi của provider chính. Chưa thử chuyển toàn bộ peak traffic.

**Residual risk:** Trong outage kéo dài của provider chính, một nhóm giao dịch vẫn thất bại hoặc cần xử lý thủ công; một số giao dịch có thể cần đối soát trước khi retry.

**Treatment decision:** Chấp nhận có thời hạn trong giới hạn phương thức thanh toán đã xác định, với điều kiện cảnh báo, thông báo người dùng, reconciliation và giới hạn tải chuyển sang provider phụ hoạt động.

**Owner/authority:** Payment Service Owner sở hữu risk; người có thẩm quyền theo risk policy phê duyệt acceptance.  
**Review trigger:** Thay đổi SLO, tăng traffic, provider thay đổi API, incident lớn hoặc secondary provider mở rộng phạm vi.  
**Expiry:** Ngày review được ghi trong risk register; acceptance hết hiệu lực nếu quá hạn mà chưa được tái phê duyệt.

Ví dụ này không chứng minh rủi ro đã được chấp nhận trong một tổ chức cụ thể. Nó minh họa thông tin cần có để người có thẩm quyền đưa ra quyết định có căn cứ.

## 7. Chọn phương án xử lý rủi ro

Sau khi đánh giá residual risk, nhóm cần chọn cách xử lý. “Chấp nhận” chỉ là một lựa chọn và phải có người có thẩm quyền quyết định.

### 7.1. Bốn hướng xử lý chính

| Hướng | Khi phù hợp | Ví dụ |
|---|---|---|
| Avoid | Có thể loại bỏ hoạt động hoặc dependency tạo rủi ro | Không dùng một API không đáp ứng yêu cầu dữ liệu |
| Mitigate/reduce | Có biện pháp làm giảm likelihood hoặc impact | Thêm timeout, fallback, quota, monitoring hoặc DR test |
| Transfer/share | Một phần hậu quả hoặc trách nhiệm được chia sẻ qua hợp đồng/bảo hiểm | Service credit, support agreement, liability terms |
| Accept | Residual risk nằm trong appetite và người có thẩm quyền đồng ý | Chấp nhận downtime giới hạn với degraded mode và review date |

Transfer/share không xóa trách nhiệm vận hành của Service Owner. Một điều khoản bồi thường không thể thay thế nghĩa vụ bảo vệ người dùng, khôi phục dịch vụ hoặc xử lý dữ liệu.

### 7.2. Khi nào không nên accept

Không nên chấp nhận chỉ vì:

- Vendor nói “không có sự cố đáng kể”.
- Hợp đồng có service credit.
- Không còn thời gian trước ngày go-live.
- Không biết ai chịu trách nhiệm.
- Chưa ước lượng được impact hoặc phạm vi dữ liệu.
- Kiểm soát quan trọng chưa được thử.
- Rủi ro có thể vi phạm chính sách, luật, hợp đồng hoặc ngưỡng an toàn.
- Người đề nghị acceptance cũng tự phê duyệt vượt thẩm quyền.

Nếu thiếu thông tin trọng yếu, quyết định phù hợp có thể là yêu cầu evidence, giới hạn rollout, trì hoãn một capability hoặc escalates đến risk authority.

### 7.3. Gắn acceptance với guardrail

Nếu tổ chức chấp nhận rủi ro, có thể kèm:

- Giới hạn traffic, tenant, region hoặc chức năng.
- Feature flag để tắt integration.
- Ngưỡng SLI/alert và người nhận page.
- Giới hạn thời gian degraded mode.
- Manual fallback có capacity và staffing xác định.
- Quy trình reconciliation và kiểm tra dữ liệu.
- Điều kiện dừng rollout hoặc rollback.
- Thông báo người dùng hoặc stakeholder.
- Trigger để mở lại quyết định khi vendor status thay đổi.

Guardrail cần có cách đo và người chịu trách nhiệm. Một điều kiện như “theo dõi chặt chẽ” không đủ cụ thể.

## 8. Quyền sở hữu và thẩm quyền chấp nhận

Vendor không thể thay thế trách nhiệm của tổ chức đối với dịch vụ của mình. Rủi ro phát sinh từ dependency phải có owner nội bộ, kể cả khi nguyên nhân nằm hoàn toàn bên ngoài.

### 8.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Service Owner | Sở hữu impact đối với dịch vụ, SLI/SLO và kế hoạch xử lý |
| Dependency/Vendor Owner | Quản lý quan hệ, thông tin kỹ thuật, support path và thay đổi từ vendor |
| Risk Owner | Theo dõi risk statement, controls, action, trigger và review |
| Security/Privacy/Compliance | Đánh giá rủi ro thuộc phạm vi chuyên môn và nghĩa vụ liên quan |
| Procurement/Legal | Hỗ trợ hợp đồng, điều khoản, exit và trách nhiệm thương mại |
| SRE/Operations | Đánh giá khả năng phát hiện, ứng phó, degraded mode và recovery |
| Risk Authority | Chấp nhận residual risk trong phạm vi thẩm quyền đã được quy định |
| ORR Chair/Review Board | Tổng hợp bằng chứng và đưa ra readiness recommendation theo governance |

Một người có thể đảm nhiệm nhiều vai trò ở dịch vụ nhỏ, nhưng phải phân biệt người đề xuất, người chịu trách nhiệm và người phê duyệt khi chính sách yêu cầu độc lập.

### 8.2. Thẩm quyền theo mức rủi ro

Tổ chức cần quy định ai có thể chấp nhận mức risk nào. Ví dụ, Service Owner có thể chấp nhận rủi ro vận hành thấp trong appetite; rủi ro cao liên quan dữ liệu, bảo mật hoặc nghĩa vụ khách hàng có thể cần CISO, DPO, business executive hoặc risk committee. Đây là ví dụ về mô hình governance, không phải phân quyền mặc định.

Không tự suy ra người có thẩm quyền từ chức danh hoặc quyền truy cập kỹ thuật. Dùng policy và delegation matrix hiện hành của tổ chức.

### 8.3. Acceptance phải có thời hạn

Một quyết định acceptance cần:

- Ngày bắt đầu và ngày hết hạn/review.
- Phạm vi service, environment, tenant và chức năng.
- Risk statement và residual rating được phê duyệt.
- Lý do chấp nhận và các lựa chọn đã cân nhắc.
- Guardrail và điều kiện bắt buộc.
- Owner theo dõi và người nhận thông báo.
- Trigger khiến acceptance mất hiệu lực hoặc cần đánh giá lại.

Không dùng “accepted indefinitely”. Khi hết hạn, risk phải được đánh giá lại; trạng thái không tự động kéo dài chỉ vì chưa có người cập nhật.

## 9. Xây dựng risk register có thể vận hành

Risk register là danh sách rủi ro có cấu trúc để theo dõi từ lúc phát hiện đến khi đóng, chuyển hướng xử lý hoặc chấp nhận. Nó không nên chỉ là bảng văn bản được cập nhật một lần trước go-live.

### 9.1. Các trường nên có

| Trường | Mục đích |
|---|---|
| Risk ID | Định danh ổn định |
| Title | Tên ngắn mô tả rủi ro |
| Service/journey | Phạm vi bị ảnh hưởng |
| Dependency/vendor | Nền tảng hoặc bên liên quan |
| Risk statement | Cause-event-impact |
| Inherent rating | Mức trước kiểm soát |
| Existing controls | Kiểm soát đang hoạt động |
| Evidence | Link, ngày và kết quả kiểm thử |
| Residual rating | Mức sau kiểm soát |
| Uncertainty | Khoảng trống thông tin và giả định |
| Treatment | Avoid, mitigate, transfer/share hoặc accept |
| Risk owner | Người nội bộ chịu trách nhiệm theo dõi |
| Acceptance authority | Người có thẩm quyền phê duyệt |
| Guardrails | Điều kiện và giới hạn |
| Action/deadline | Công việc còn lại và thời hạn |
| Review/expiry | Ngày đánh giá lại hoặc hết hiệu lực |
| Reassessment trigger | Sự kiện mở lại đánh giá |
| Status | Open, treating, accepted, expired, closed |

### 9.2. Ví dụ risk register dạng YAML

~~~yaml
risks:
  - id: VND-OBS-003
    title: "Mất kênh paging SaaS"
    service: "checkout"
    dependency: "external-paging-platform"
    statement:
      cause: "Kênh paging phụ thuộc một SaaS và identity provider dùng chung"
      event: "Không gửi hoặc xác nhận được page trong outage"
      impact: "On-call phát hiện chậm, kéo dài thời gian giảm thiểu"
    inherent:
      likelihood: high
      impact: high
    controls:
      - "Synthetic alert delivery test"
      - "Secondary contact tree"
      - "Offline escalation list"
    evidence:
      last_test: "2026-10-15"
      result: "Secondary contact tree passed"
    residual:
      likelihood: medium
      impact: high
      uncertainty: "Chưa kiểm thử đồng thời outage của SaaS và IdP"
    treatment: mitigate
    owner: "operations-owner"
    action:
      description: "Diễn tập mất đồng thời paging SaaS và primary IdP"
      due_date: "2027-01-15"
    review_date: "2027-01-20"
    status: treating
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Không sao chép ngày, mức rating hoặc tên owner vào risk register thật nếu chưa được xác minh.

### 9.3. Tránh các lỗi dữ liệu trong risk register

- Một risk ID chỉ đại diện một risk scenario có thể theo dõi.
- Không dùng cùng một risk ID cho nhiều service có impact và owner khác nhau nếu không có mô hình parent/child rõ.
- Tách action item khỏi risk statement.
- Không đánh dấu closed chỉ vì action đã tạo ticket.
- Không đánh dấu accepted nếu thiếu authority hoặc expiry.
- Lưu lịch sử thay đổi rating và acceptance.
- Link evidence đến nguồn có quyền truy cập và version rõ.
- Định kỳ kiểm tra risk owner còn đúng sau thay đổi tổ chức.

## 10. Quản lý vendor assurance và bằng chứng

Vendor có thể cung cấp SLA report, status page, audit report, certification, penetration test summary hoặc business continuity statement. Mỗi loại bằng chứng có phạm vi và giới hạn khác nhau.

### 10.1. Các loại evidence

| Evidence | Có thể hỗ trợ đánh giá | Không tự chứng minh |
|---|---|---|
| SLA/service report | Availability đã báo cáo và service credit threshold | RTO thực tế, khả năng phục hồi cho tenant của mình |
| Status page/incident history | Tình trạng và thông báo sự cố | Tính đầy đủ của mọi incident hoặc root cause |
| SOC/assurance report | Thiết kế và vận hành một số kiểm soát trong phạm vi báo cáo | Mọi cấu hình tenant hoặc mọi yêu cầu riêng của dịch vụ |
| ISO/certification | Hệ thống quản lý trong phạm vi chứng nhận | Không có outage hoặc mọi control luôn hiệu quả |
| Penetration test summary | Một số kết quả kiểm tra bảo mật trong phạm vi và thời điểm cụ thể | Không có lỗ hổng khác hoặc không có rủi ro vận hành |
| DR test summary | Vendor đã thử một số recovery scenario | RTO/RPO của integration cụ thể hoặc failover của mình hoạt động |
| Support plan | Kênh, giờ và mức phản hồi hỗ trợ | Thời gian khôi phục dịch vụ |
| Architecture/security questionnaire | Thông tin do vendor khai báo | Độ chính xác nếu không có xác minh độc lập |

### 10.2. Đánh giá phạm vi và thời hạn evidence

Khi nhận evidence, ghi:

- Đơn vị phát hành và người xác nhận.
- Phạm vi dịch vụ, region, product và subprocessor.
- Kỳ báo cáo và ngày hiệu lực.
- Các control được kiểm tra và ngoại lệ.
- Ý kiến kiểm toán hoặc qualification.
- Phần dịch vụ không nằm trong phạm vi.
- Điều kiện thay đổi kể từ ngày báo cáo.

Một báo cáo assurance cũ hoặc không bao gồm region đang sử dụng không nên được coi là bằng chứng đầy đủ cho dependency hiện tại.

### 10.3. Theo dõi thay đổi vendor

Các trigger cần theo dõi:

- Vendor thông báo thay đổi API, schema, endpoint hoặc authentication.
- Thay đổi region, subprocessor hoặc data residency.
- Thay đổi SLA, support tier, quota hoặc pricing.
- Thay đổi lịch maintenance hoặc deprecation.
- Incident nghiêm trọng hoặc lặp lại.
- Chứng nhận hết hạn hoặc phạm vi assurance thay đổi.
- Thay đổi quyền sở hữu, tình trạng tài chính hoặc chiến lược sản phẩm có thể ảnh hưởng continuity.
- Vendor chấm dứt sản phẩm hoặc thông báo end-of-life.

Không cần biến mọi thay đổi thương mại thành incident kỹ thuật. Đánh giá xem thay đổi có tác động đến dependency, risk assumptions, controls hoặc exit plan hay không.

## 11. Fallback, exit strategy và khả năng giảm phụ thuộc

Residual risk có thể giảm nếu tổ chức có khả năng tiếp tục dịch vụ khi vendor không khả dụng hoặc rời khỏi thị trường. Nhưng phương án dự phòng phải thực tế, có capacity, dữ liệu và người chịu trách nhiệm.

### 11.1. Các mức fallback

- **Graceful degradation:** tắt hoặc giới hạn chức năng phụ thuộc vendor.
- **Queue and defer:** lưu công việc an toàn và xử lý sau.
- **Cache/stale mode:** dùng dữ liệu gần nhất nếu nghiệp vụ cho phép và hiển thị freshness.
- **Alternate provider:** chuyển sang nhà cung cấp khác.
- **Manual operation:** thực hiện thủ công trong giới hạn thời gian và capacity.
- **Exit/migration:** chuyển dữ liệu, cấu hình và workload sang giải pháp khác.

### 11.2. Kiểm tra phương án thay thế

Với alternate provider, xác minh:

- Chức năng và API có tương thích không?
- Dữ liệu, token, idempotency và transaction state có thể chuyển không?
- Quota/capacity có đáp ứng peak load không?
- Credential, DNS, certificate và routing đã sẵn sàng chưa?
- Có failure domain chung với vendor chính không?
- Có cần thay đổi hợp đồng, consent hoặc thông báo khách hàng không?
- Thời gian chuyển và quay lại có nằm trong RTO không?
- Có thể chạy song song hoặc shadow traffic an toàn không?

### 11.3. Exit plan

Exit plan nên bao gồm:

- Trigger kích hoạt, người quyết định và thẩm quyền.
- Data export format, API và giới hạn export.
- Data mapping, reconciliation và kiểm tra completeness.
- Secret, key, certificate và credential rotation.
- DNS, routing, integration endpoint và client update.
- Migration, parallel run, cutover và rollback.
- Data deletion/retention theo hợp đồng và chính sách.
- Chi phí, timeline, nguồn lực và hỗ trợ vendor.
- Cách xác minh service đạt SLI/SLO sau khi chuyển.

Không xem “có thể export CSV” là exit plan hoàn chỉnh. Cần biết dữ liệu có đủ, đúng schema, có thể nhập vào nền tảng khác và được kiểm chứng nghiệp vụ hay không.

### 11.4. Concentration risk

Nhiều dịch vụ có thể phụ thuộc vào cùng một cloud provider, identity provider, DNS provider hoặc SaaS. Một outage đơn lẻ có thể ảnh hưởng nhiều luồng đồng thời.

Đánh giá:

- Tỷ lệ critical workload phụ thuộc cùng vendor.
- Các dependency chung nằm trong cùng region/account/tenant.
- Có khả năng chuyển sang provider khác không.
- Chi phí và thời gian chuyển đổi.
- Khả năng vendor hỗ trợ khi nhiều khách hàng cùng gặp outage.

Multi-vendor chỉ giảm concentration risk khi các đường thực sự độc lập và tổ chức có khả năng vận hành chúng.

## 12. Theo dõi residual risk trong vận hành

Risk acceptance không kết thúc trách nhiệm theo dõi. Risk owner phải quan sát trigger, xác nhận guardrail và mở lại đánh giá khi giả định không còn đúng.

### 12.1. Tín hiệu theo dõi

- Availability, latency, error rate và quota của vendor.
- Thời gian vendor phản hồi và thời gian khôi phục thực tế.
- Số lần fallback, degraded mode hoặc manual intervention.
- Tỷ lệ giao dịch lỗi, duplicate, unknown outcome hoặc cần reconciliation.
- Queue age, backlog và data freshness.
- Certificate/credential expiry và auth failures.
- Vendor status, incident advisory và maintenance notice.
- Support case quá hạn hoặc không có cập nhật.
- Kết quả DR/failover test và action còn mở.

### 12.2. Trigger mở lại risk assessment

Ví dụ:

- Vendor có incident vượt ngưỡng đã định.
- SLO của dịch vụ bị ảnh hưởng bởi dependency.
- Quota giảm hoặc peak usage tiến gần giới hạn.
- Secondary provider không đạt capacity.
- Vendor thay đổi region, subprocessor hoặc authentication.
- Hợp đồng/SLA hoặc support tier thay đổi.
- Evidence assurance hết hạn hoặc có ngoại lệ mới.
- Action mitigation quá hạn.
- Risk acceptance sắp hết hiệu lực.
- Sự cố cho thấy impact hoặc likelihood lớn hơn giả định.

### 12.3. Cảnh báo và escalation

Risk register nên liên kết với alert/runbook khi có thể đo tự động. Ví dụ, vendor API latency tăng kéo dài có thể tạo alert kỹ thuật; acceptance expiry có thể tạo task nhắc owner và risk authority. Một cảnh báo sắp hết hạn acceptance không phải là page kỹ thuật, nhưng cần có người xử lý trước ngày hết hạn.

Khi trigger xảy ra, risk owner cần:

1. Xác minh tín hiệu và mức độ ảnh hưởng.
2. Thông báo Service Owner và các owner liên quan.
3. Áp dụng guardrail hoặc fallback đã phê duyệt.
4. Cập nhật risk statement/rating nếu giả định thay đổi.
5. Escalate nếu vượt appetite hoặc acceptance không còn hợp lệ.
6. Ghi evidence và quyết định mới.

## 13. Ví dụ: chấp nhận rủi ro của monitoring SaaS

Giả sử dịch vụ dùng một nền tảng SaaS để lưu metrics, dashboard và gửi page. Nhóm không kiểm soát hạ tầng của SaaS; hệ thống này cũng dùng identity provider chung để đăng nhập.

### 13.1. Risk statement

Do metrics, alert routing và dashboard phụ thuộc một SaaS, đồng thời đường đăng nhập phụ thuộc identity provider bên ngoài, khi SaaS hoặc IdP gặp sự cố đội on-call có thể mất dashboard và không nhận page, dẫn đến phát hiện chậm và kéo dài thời gian xử lý incident.

### 13.2. Controls in place

- Synthetic heartbeat kiểm tra đường gửi alert.
- Alert critical có thêm route đến một kênh paging/contact độc lập.
- Contact tree và runbook offline được lưu trong kho kiểm soát.
- Một số metric quan trọng được thu thập qua hệ thống độc lập.
- On-call đã diễn tập mở incident channel bằng phương thức dự phòng.

### 13.3. Phần rủi ro còn lại

- Không phải mọi dashboard và log đều có bản sao độc lập.
- Một số người trực vẫn cần IdP chính để truy cập cloud console.
- Kênh paging dự phòng có giới hạn về loại alert và escalation.
- Chưa thử outage đồng thời của SaaS, IdP và network chính.

### 13.4. Quyết định và guardrail mẫu

Risk owner đề xuất chấp nhận có thời hạn nếu:

- Critical page đã được xác minh đến người nhận qua route độc lập.
- Offline contact pack còn mới và được bảo vệ.
- Service Owner có thể xác minh health bằng synthetic và control-plane signal độc lập.
- Emergency access đã được thử theo policy.
- Acceptance có authority, expiry và trigger rõ.

Nếu một điều kiện không đạt, cần giữ rủi ro ở trạng thái treating và không tuyên bố control đã hoàn tất. Quyết định go-live phải tuân theo risk appetite và readiness gate của tổ chức.

## 14. Ví dụ: vendor data feed không bảo đảm freshness

Một dịch vụ ra quyết định nghiệp vụ dùng dữ liệu từ vendor feed. Vendor có thể tiếp tục trả HTTP 200 trong khi dữ liệu không còn mới.

### 14.1. Risk statement

Do nhóm không kiểm soát quy trình tạo và phát hành dữ liệu của vendor, feed có thể bị stale hoặc thiếu bản ghi mà không phát sinh lỗi transport, dẫn đến dịch vụ đưa ra kết quả dựa trên dữ liệu không còn phù hợp.

### 14.2. Controls

- Kiểm tra timestamp, sequence number và completeness.
- Đặt freshness SLI và alert theo age.
- Đánh dấu dữ liệu stale và chặn các quyết định yêu cầu dữ liệu mới.
- Cache dữ liệu gần nhất chỉ cho các luồng đã được nghiệp vụ phê duyệt.
- Có manual review hoặc nguồn dữ liệu thay thế cho thao tác critical.
- Đối soát khi vendor phát lại dữ liệu.

### 14.3. Residual risk

Ngay cả khi freshness alert hoạt động, vendor có thể phát dữ liệu sai nhưng timestamp mới. Kiểm tra completeness và anomaly giúp giảm rủi ro nhưng không chứng minh mọi nội dung đều đúng. Cần xác định business owner chấp nhận loại dữ liệu nào, mức sai lệch nào và trường hợp nào phải dừng tự động hóa.

## 15. Đưa residual risk vào Operational Readiness Review

ORR cần xem rủi ro theo dịch vụ và journey, không chỉ theo danh sách vendor. Một vendor có thể có nhiều integration với mức criticality khác nhau; một risk có thể ảnh hưởng nhiều service. Cần liên kết risk register với SLI/SLO, alert, runbook, DR và quyết định go-live.

### 15.1. Các câu hỏi ORR

- Dependency critical nào nằm ngoài quyền kiểm soát của nhóm?
- Đã mô tả failure mode theo cause-event-impact chưa?
- Inherent và residual risk được phân biệt rõ không?
- Control nào đã được triển khai và control nào đã được thử?
- Bằng chứng vendor có đúng product, region, thời gian và phạm vi không?
- Có shared failure domain hoặc concentration risk không?
- Fallback có thể xử lý peak load và giữ data consistency không?
- RTO/RPO của integration có phù hợp với mục tiêu dịch vụ không?
- Ai sở hữu risk và ai có quyền chấp nhận?
- Acceptance có rationale, guardrail, expiry và reassessment trigger không?
- Risk vượt appetite hoặc control bắt buộc chưa đạt được xử lý thế nào?
- Exit plan có thể thực hiện và đã được kiểm thử ở mức phù hợp chưa?

### 15.2. Bằng chứng cần xem

| Hạng mục | Evidence | Câu hỏi readiness |
|---|---|---|
| Dependency inventory | Danh sách vendor, integration, owner và criticality | Biết dịch vụ phụ thuộc vào ai và ở đâu không? |
| Dependency map | Sơ đồ chain, subprocessor và failure domain | Có điểm lỗi chung hoặc concentration risk không? |
| Risk statement | Cause-event-impact, scope và assumptions | Rủi ro có cụ thể và gắn với user impact không? |
| Risk assessment | Likelihood, impact, uncertainty và rationale | Rating có căn cứ và nhất quán với policy không? |
| Control evidence | Config, test result, incident history, runbook | Kiểm soát có hoạt động và đã được thử chưa? |
| Vendor assurance | SLA, assurance report, DR summary, support plan | Evidence có đúng scope và còn hiệu lực không? |
| Residual risk | Risk register, owner, rating và limitations | Phần chưa kiểm soát được có được mô tả rõ không? |
| Acceptance | Approver, rationale, date, expiry và guardrails | Đúng thẩm quyền và có giới hạn thời gian không? |
| Fallback/exit | Alternate provider, degraded mode, data export và test | Có thể duy trì hoặc rời dependency trong điều kiện thực tế không? |
| Monitoring | SLI, vendor signals, alert và reassessment trigger | Có phát hiện khi giả định hoặc guardrail không còn đúng không? |
| Action tracking | Owner, due date, status và closure evidence | Khoảng trống còn mở có được quản lý không? |

### 15.3. Checklist readiness

- [ ] Dependency critical và vendor/subprocessor liên quan đã được lập inventory.
- [ ] Mỗi dependency có owner nội bộ và escalation path.
- [ ] Failure mode và impact được mô tả theo cause-event-impact.
- [ ] Inherent risk và residual risk được đánh giá riêng.
- [ ] Likelihood, impact, uncertainty và evidence source được ghi rõ.
- [ ] Kiểm soát hiện có có owner, phạm vi và kết quả test.
- [ ] SLA được phân biệt với RTO/RPO và khả năng khôi phục thực tế.
- [ ] Shared failure domain và concentration risk đã được đánh giá.
- [ ] Fallback/degraded mode có capacity, data semantics và runbook.
- [ ] Risk register có risk ID, owner, action, status và review date.
- [ ] Acceptance có đúng authority, rationale, guardrail và expiry.
- [ ] Trigger mở lại risk assessment được định nghĩa.
- [ ] Exit strategy và data portability được xem xét cho dependency critical.
- [ ] ORR có evidence cho risk vượt appetite hoặc control chưa hoàn tất.
- [ ] Rủi ro còn mở có quyết định go-live rõ ràng theo governance.

Nếu risk vượt appetite, thiếu owner, không có authority acceptance hoặc vi phạm một control bắt buộc, ORR cần ghi rõ blocker và chuyển đến người có thẩm quyền. Không dùng một điểm tổng hợp thấp để che một rủi ro nghiêm trọng về dữ liệu, bảo mật hoặc an toàn.

## 16. Những sai lầm thường gặp

- **Chỉ ghi “phụ thuộc vendor”:** không biết sự kiện và tác động nào cần quản lý. Viết risk statement theo cause-event-impact.
- **Coi SLA là bảo đảm không có outage:** SLA thường quy định ngưỡng và biện pháp thương mại. Vẫn cần fallback, alert và recovery test.
- **Nhầm response time với restoration time:** support phản hồi nhanh không có nghĩa dịch vụ được khôi phục nhanh. Ghi riêng từng mục tiêu.
- **Chỉ dựa vào chứng nhận:** chứng nhận có phạm vi và thời hạn. Kiểm tra product, region, control và ngoại lệ liên quan.
- **Gọi một dependency là redundant vì có hai vendor:** cả hai có thể chung cloud, DNS hoặc identity. Đánh giá failure domain.
- **Ghi kiểm soát chưa test như đã hiệu quả:** cấu hình tồn tại không chứng minh hành vi khi outage. Yêu cầu test evidence.
- **Không có risk owner nội bộ:** vendor không thể chịu trách nhiệm cho quyết định readiness của dịch vụ. Chỉ định owner trong tổ chức.
- **Acceptance vô thời hạn:** giả định và vendor thay đổi nhưng quyết định không được xem lại. Đặt expiry và trigger.
- **Người đề xuất tự chấp nhận vượt thẩm quyền:** làm mất kiểm soát governance. Dùng delegation/risk authority matrix.
- **Không có guardrail:** acceptance không giới hạn được hành vi khi rủi ro xảy ra. Gắn điều kiện đo được và hành động.
- **Fallback chưa đủ capacity:** chuyển sang provider phụ có thể làm outage thứ hai. Test ở tải đại diện và tính quota.
- **Không xem xét data consistency:** retry hoặc chuyển provider có thể tạo giao dịch trùng/sai. Thiết kế idempotency và reconciliation.
- **Không theo dõi subprocessor:** dependency gián tiếp có thể tạo failure domain mới. Ghi uncertainty và yêu cầu vendor assurance.
- **Risk register chỉ được cập nhật trước go-live:** trạng thái vendor và control thay đổi theo thời gian. Review theo chu kỳ và trigger.
- **Đóng risk khi ticket mitigation được tạo:** ticket chưa phải bằng chứng control hoạt động. Chỉ đóng khi có evidence và người xác nhận.
- **Không có exit plan:** dịch vụ bị khóa vào vendor khi giá, sản phẩm hoặc rủi ro thay đổi. Xác định data export, migration và cutover.

Ghi nhận residual risk giúp tổ chức nhìn rõ phần phụ thuộc mà nhóm dịch vụ không thể tự kiểm soát và quyết định có căn cứ về việc tiếp tục, giảm phạm vi, bổ sung kiểm soát hay chấp nhận có thời hạn. Khi risk statement gắn với tác động người dùng, kiểm soát có evidence, owner và authority rõ ràng, cùng guardrail và trigger đánh giá lại, rủi ro vendor trở thành một phần có thể quản lý của vận hành production. ORR có thể dùng risk register, test result và exit/fallback evidence để đưa ra quyết định readiness minh bạch thay vì dựa vào giả định rằng nhà cung cấp sẽ luôn hoạt động như mong đợi.
