# Đánh giá kiến trúc cuối khóa theo bảo mật, độ tin cậy và chi phí

## 1. Mục đích và bối cảnh bài capstone

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng trên **Alibaba Cloud**, từ tài khoản và phân quyền RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Bài thuộc chương **Dự án thực hành tổng hợp**: **“Đánh giá kiến trúc cuối khóa theo bảo mật, độ tin cậy và chi phí”**.

Đây là bài **architecture review** chứ không phải bài “triển khai càng nhiều dịch vụ càng tốt”. Nhóm học viên đóng vai một **Architecture Review Board (ARB)** được giao xem xét hệ thống Java/Spring Boot dự kiến đưa vào production. Nhóm cần xác định kiến trúc đã đủ an toàn và đáng tin cậy với mức chi phí được chấp thuận hay chưa; nếu chưa, phải tạo **danh sách phát hiện (findings), mức rủi ro, biện pháp khắc phục, bằng chứng kiểm thử và kế hoạch triển khai**.

Ba trụ cột không thể được chấm độc lập một cách máy móc:

- Tắt mọi dịch vụ dự phòng có thể làm hóa đơn thấp nhưng không còn đáp ứng **RTO/SLO**.
- Bật nhiều bản sao, DR cross-region và logging chi tiết vô hạn có thể cải thiện một số khả năng nhưng gây **chi phí, vận hành và bề mặt tấn công** không cần thiết.
- Thêm mã hóa, WAF, kiểm soát quyền không bù được một hệ thống **không có backup khôi phục được**; tăng replica cũng không giải quyết việc **xóa nhầm dữ liệu**.
- Một hệ thống rẻ nhưng không có khả năng xác định **ai đã thay IAM, ai chịu trách nhiệm phí** không được xem là thiết kế tối ưu.

**Năng lực sau bài học:**

1. Thu thập yêu cầu nghiệp vụ và **SLO, RTO, RPO, data classification, budget** trước khi chấm kiến trúc.
2. Vẽ mô hình **account, mạng, luồng dữ liệu, trust boundary, dependency và failure domain** của hệ thống Alibaba Cloud.
3. Rà soát **IAM/RAM, network, encryption, secret, log/audit, patching, backup** theo bằng chứng.
4. Đo **availability, latency, recovery, blast radius, alerting** và kiểm chứng giả định HA/DR.
5. Dự toán **TCO theo billing item và kịch bản tải**, phân tích tag/ownership, rightsizing, chi phí resilience và lựa chọn cam kết.
6. Phân loại phát hiện thành **Critical/High/Medium/Low**, chấm điểm có điều kiện chặn, không che lấp rủi ro P0 bằng điểm trung bình.
7. Đề xuất **trade-off** minh bạch và bản kế hoạch khắc phục 30/60/90 ngày có owner, evidence, chi phí và điều kiện nghiệm thu.

**Giới hạn:** mọi account ID, instance ID, cấu hình, thời gian và đơn giá trong bài đều là giả định học tập. Những bài kiểm thử có thể thay đổi tài nguyên hoặc dữ liệu **chỉ thực hiện trên sandbox được phê duyệt**. Nếu không có tài khoản lab, nhóm được làm assessment từ mô hình, hóa đơn tổng hợp đã ẩn danh và kết quả kiểm thử giả lập; phải ghi rõ **NOT_VERIFIED**, không tự nhận đã chạy thật.

## 2. Đầu bài nghiệp vụ: Java Shop trên Alibaba Cloud

### 2.1. Phạm vi kiến trúc giả định

Doanh nghiệp giả định **Java Shop** kinh doanh trực tuyến tại Đông Nam Á, có **web/API Spring Boot**, danh mục, giỏ hàng, đơn hàng, hóa đơn PDF và tác vụ gửi thông báo. Hệ thống chuẩn bị chuyển từ lab lên production. Nhóm có thể chọn biến thể **ECS + ALB + RDS** làm kiến trúc gốc; nếu chọn **ACK**, vẫn phải kiểm chứng thêm Pod/PV/Ingress/cluster autoscaling và quyền container.

**Các thành phần tham chiếu:**

| Thành phần | Dịch vụ Alibaba Cloud có thể dùng | Trách nhiệm |
| --- | --- | --- |
| Account, phân quyền, tổ chức | Resource Directory (nếu đủ điều kiện), RAM, STS/CloudSSO | Cô lập môi trường, quyền và audit actor |
| Mạng | VPC, vSwitch theo zone, Security Group | Không gian IP, trust boundary, ACL cơ bản |
| Lối vào | ALB, HTTPS, WAF khi threat model yêu cầu | Cân bằng tải, TLS, lọc request |
| Compute | ECS + Auto Scaling hoặc ACK | Chạy API/worker, replica, health/readiness |
| Dữ liệu giao dịch | ApsaraDB RDS MySQL, edition/HA phù hợp | Đơn hàng và transaction |
| Object | OSS, có thể CDN cho static public assets | Ảnh sản phẩm, hóa đơn PDF với quyền khác nhau |
| Cache | ApsaraDB for Redis tùy nhu cầu | Tăng tốc read có kiểm soát TTL/staleness |
| Event async | Message Queue hoặc EventBridge theo trường hợp | Email, analytics, retry/DLQ |
| Audit/quan sát | ActionTrail, SLS, CloudMonitor, ARMS | Thay đổi tài nguyên, request, lỗi, latency |
| Khôi phục | RDS native backup/PITR, Cloud Backup theo loại nguồn | Recovery point và diễn tập restore |
| Chi phí | Expenses and Costs, Budgets, Cost Analysis, Tags | Phân bổ và cảnh báo biến động |

**Không phải mọi dòng trong bảng đều bắt buộc mua**. Bài đánh giá cần giải thích tại sao một dịch vụ là **required, optional hoặc deferred** theo business requirements. Ví dụ WAF có thể là biện pháp phù hợp cho public API, nhưng không được tuyên bố “bật WAF là hết lỗ hổng ứng dụng”.

### 2.2. Yêu cầu nghiệp vụ và kỹ thuật

| ID | Yêu cầu giả định | Tiêu chí xác minh |
| --- | --- | --- |
| BR-01 | API đặt hàng không ghi trùng đơn/thanh toán | Idempotency key, transaction log, integration test |
| BR-02 | Khách chỉ xem hóa đơn của mình | Tenant isolation tests, RAM/OSS policy, signed URL |
| BR-03 | Tối thiểu 99,9% availability cho luồng xem đơn trong mỗi tháng 30 ngày | Business SLI được giám sát, có định nghĩa mẫu số |
| BR-04 | p95 latency đọc đơn dưới 500 ms tại tải thiết kế | Load-test report, trace, APM |
| BR-05 | RTO luồng đặt hàng 60 phút; RPO đơn hàng 15 phút | Restore/failover drill thực tế |
| BR-06 | RPO file hóa đơn 4 giờ; RTO truy xuất hóa đơn 4 giờ | Backup/restore hoặc version/replication phù hợp |
| BR-07 | Không lưu secret hoặc thông tin thanh toán thô trong Git/log | Secret scanning, IAM, data retention review |
| BR-08 | Có owner, lịch kiểm soát và cảnh báo chi phí | Budget configuration, cost allocation và runbook |
| BR-09 | Chịu được lỗi một ECS hoặc một zone theo scope được duyệt | Failure-domain diagram và test |
| BR-10 | Chưa bắt buộc chịu mất toàn bộ region | Residual risk/DR gap được chủ hệ thống chấp thuận |

**Đây là mục tiêu do nhóm bài tập giả định**, không phải SLA mặc định của Alibaba Cloud. Không suy từ khả năng “Multi-Zone” của một sản phẩm rằng ứng dụng end-to-end đạt availability/RTO yêu cầu. SLO phải tính **toàn bộ luồng nghiệp vụ** và các phụ thuộc thực.

### 2.3. Stakeholder và quyền chấp thuận rủi ro

| Vai trò | Quyết định chính | Tài liệu cần xem |
| --- | --- | --- |
| Product/Business Owner | RTO/RPO, SLO, tính năng P0 và ngân sách | Business requirements, risk acceptance |
| Security Reviewer | IAM, network, data, vulnerability, audit | Threat model, policy, tests |
| SRE/Platform | HA, autoscale, resilience, backup/restore và alert | Topology, runbooks, drill report |
| DBA/Data Owner | Transaction consistency và dữ liệu khôi phục | Backup plan, PITR, restore validation |
| FinOps/Finance | Cost baseline, budget, discount/commitment, forecast | Bill details, estimate, TCO |
| Architecture Lead | Trade-off, roadmap, phê duyệt release | ADRs, scorecard, blockers |

**Không để chính nhóm tạo tài nguyên tự chấm PASS mọi mục mà không có review.** Nếu nguồn lực ít, ít nhất cần peer-review độc lập và hồ sơ ngoại lệ có người chịu trách nhiệm.

## 3. Vẽ architecture và ranh giới trước khi chấm điểm

### 3.1. Sơ đồ kiến trúc tham chiếu

~~~mermaid
flowchart TB
  U["Khách hàng Internet"]
  EDGE["WAF (nếu dùng) + ALB HTTPS"]
  subgraph ACC["Workload account / region A"]
    subgraph VPC["VPC private network"]
      subgraph AZ1["Zone A"]
        WEB1["ECS Spring Boot API 1"]
      end
      subgraph AZ2["Zone B"]
        WEB2["ECS Spring Boot API 2"]
      end
      RDS[("RDS MySQL HA<br/>kiểm tra edition và zone placement")]
      WORKER["Async worker / consumer"]
      CACHE[("Redis tùy chọn")]
    end
    OSS[("OSS Private invoices<br/>+ public static prefix/bucket riêng")]
    MQ["Queue/EventBridge"]
  end
  subgraph GOV["Governance / shared services"]
    RAM["RAM roles + STS"]
    OBS["SLS / ARMS / CloudMonitor"]
    AUDIT["ActionTrail / Config"]
    COST["Budget / tags / Cost Analysis"]
    BACKUP["Backup + restore points"]
  end
  U --> EDGE
  EDGE --> WEB1
  EDGE --> WEB2
  WEB1 --> RDS
  WEB2 --> RDS
  WEB1 -.-> CACHE
  WEB2 -.-> CACHE
  WEB1 --> OSS
  WEB2 --> OSS
  WEB1 --> MQ --> WORKER
  RAM -.-> WEB1
  RAM -.-> WEB2
  WEB1 -.-> OBS
  RDS -.-> BACKUP
  OSS -.-> BACKUP
  ACC -.-> AUDIT
  ACC -.-> COST
~~~

**Giải thích:** đây là **logical architecture**. Nó không chứng minh ALB, RDS, Redis, OSS hoặc queue đã thực sự chạy HA. Reviewer phải mở **cấu hình deployment/edition, zone, SLA và kết quả test** để kiểm chứng. Ví dụ RDS cần kiểm tra edition hỗ trợ HA/primary-standby và cụ thể vùng đặt primary/standby; không mặc định mọi RDS một endpoint đều là multi-zone.

### 3.2. Ba loại sơ đồ phải có trong bài nộp

1. **Deployment diagram:** account, region, availability zone, VPC/vSwitch, ECS/ACK/RDS/OSS, ALB, đường ingress/egress.
2. **Data flow / trust boundary:** TLS ở đâu, dữ liệu PII/đơn hàng/hóa đơn đi qua đâu, principal nào đọc/ghi, nơi giải mã, đường audit.
3. **Dependency/failure-domain diagram:** thành phần nào là single point of failure, quãng đường mất một node/zone/region, backup source và phương án restore.

Một sơ đồ chỉ có logo dịch vụ và các mũi tên “thành công” **chưa đủ**. Phải thể hiện **direction of access, private/public boundary, các phụ thuộc bắt buộc và quyền**.

### 3.3. Inventory và scope

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| Account ID / resource group | `ACCOUNT_ID_REDACTED` / `shop-prod` | Tránh chấm nhầm account |
| Region, AZ | `ap-southeast-1`, AZ A/B tương ứng | Đo failure domains |
| Resource ID, type, edition | ECS ID, ALB server group, RDS HA | Kiểm tra cấu hình thật |
| Owner / service | `team-checkout` | Có người sửa finding |
| Data classification | Public, Internal, Confidential | Chọn encryption, access, retention |
| Dependency | RDS, OSS, external payment | Đánh giá impact khi bị lỗi |
| Billing method và tags | PAYG/Subscription, `cost-center` | Gắn chi phí |
| Logging / backup status | Job ID, retention, trail, restore date | Bằng chứng recoverability |

Không đưa AccessKey, secret, thông tin thẻ, email hoặc danh sách khách hàng thật vào inventory được chia sẻ.

## 4. Khung đánh giá: bằng chứng, phát hiện và ngưỡng chặn

### 4.1. Không chấm theo cảm nhận

Mỗi yêu cầu cần được ghi theo chuỗi:

~~~text
Requirement -> Architecture Control -> Evidence -> Test Result
            -> Finding/Residual Risk -> Owner -> Due Date -> Re-test
~~~

Ví dụ:

~~~yaml
# Định dạng ghi nhận của nhóm học tập, KHÔNG phải schema Alibaba Cloud.
findingId: SEC-004
requirementId: BR-02
component: oss-invoices
control: "Private access + tenant-scoped download"
expected: "Tenant A không đọc được hóa đơn Tenant B"
observed: "Policy private; chưa chạy negative tenant test"
evidence:
  - "oss-bucket-policy-review-2026-12-01.md"
status: NOT_VERIFIED
severity: HIGH
owner: security-and-backend
dueDate: "2026-12-05"
decision: "Chưa chấp thuận public production"
~~~

**Status hợp lệ:** `PASS` (có bằng chứng đạt), `FAIL` (bằng chứng sai), `NOT_VERIFIED` (thiếu/chưa được phép kiểm tra), `NOT_APPLICABLE` (không áp dụng và có lý do), `ACCEPTED_RISK` (rủi ro đã được người có thẩm quyền chấp nhận). Không chuyển `NOT_VERIFIED` thành `PASS` chỉ vì “console nhìn ổn”.

### 4.2. Đánh mức rủi ro trước khi tính điểm

| Mức | Ví dụ | Quy tắc xử lý |
| --- | --- | --- |
| **Critical / P0** | Root AccessKey lộ, hóa đơn PII public, SQL/transaction sai tạo thanh toán kép | **No-Go production** cho đến khi khắc phục/loại bỏ; không bù bằng điểm cao |
| **High / P1** | Không có backup phục hồi được cho DB cốt lõi, một ECS duy nhất trái BR-09 | Khắc phục trước release hoặc có quy trình ngoại lệ rất chặt |
| **Medium / P2** | Thiếu alert p95, tag chưa đầy đủ, quyền thừa giới hạn | Có deadline, owner, compensating control |
| **Low / P3** | Thiếu sơ đồ cập nhật, mô tả runbook chưa chi tiết | Đưa vào backlog với thời hạn |

Critical/High/Medium/Low là **quy ước nội bộ bài tập**. Không giả định một checklist của Alibaba Cloud tự phân cấp rủi ro nghiệp vụ. Rủi ro cần xét **Impact, Likelihood, Exposure, Detectability**, phạm vi tài sản và quy định dữ liệu.

### 4.3. Ma trận định lượng bổ trợ

~~~text
Impact I:     1..5   (từ ít ảnh hưởng đến nghiêm trọng)
Likelihood L: 1..5   (từ khó xảy ra đến thường xuyên)
RiskScore = I × L   (1..25, chỉ để ưu tiên review)

1..4   Low
5..9   Medium
10..16 High
17..25 Critical
~~~

Ngưỡng **minh họa**, không thay thế đánh giá định tính: một lỗi lộ bí mật có khả năng thấp nhưng hậu quả quá lớn vẫn có thể là P0. Sau remediation, ghi **residual risk** và bằng chứng re-test. Không dùng phép nhân đơn giản để hợp thức hóa quyết định phát hành có lỗ hổng nghiêm trọng.

## 5. Trụ cột bảo mật: tài khoản, RAM và quyền thực thi

### 5.1. Các câu hỏi bắt buộc

- **Account boundary:** production, sandbox, audit có cô lập không? Management account có chạy business workload hay đang dùng hằng ngày?
- **Human identity:** admin có MFA, sử dụng CloudSSO/federation/RAM role phù hợp, không chia sẻ root AccessKey không?
- **Machine identity:** ECS dùng instance RAM role, ACK dùng workload identity phù hợp, pipeline ngoài cloud dùng STS/OIDC khi hỗ trợ hay đang để AK trong Git?
- **Least privilege:** developer có khả năng `ram:AttachPolicy`, `oss:DeleteObject`, `ecs:RunInstances` trên tài khoản không thuộc scope không?
- **Role trust:** ai được assume role? Có trust cross-account quá rộng hoặc không giới hạn principal được ủy quyền không?
- **Break-glass:** tài khoản/role khẩn cấp có owner, MFA, time-bound và audit không?

Theo [RAM best practices](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control), nên tránh dùng account owner cho thao tác thường ngày, không hardcode AccessKey, áp dụng least privilege và giám sát usage. **Deny by default**, **explicit Deny ưu tiên hơn Allow**; nhưng một principal có quyền tự gắn policy có thể mở đường leo thang quyền, nên phải review **cả trust và permission escalation paths**.

### 5.2. Bằng chứng cần thu

| Kiểm soát | Bằng chứng hợp lệ | Kết luận chưa đủ |
| --- | --- | --- |
| Root AK không được dùng | RAM security/governance report, owner xác nhận, audit | “Chưa thấy trong Git” |
| MFA người quản trị | Policy/login assurance đã kiểm tra | “Đã tạo RAM user” |
| Role trust chặt | JSON trust policy + ai đã assume trong audit | Chỉ có tên role |
| Least privilege | Permission JSON + positive/negative test, scope resource | Tên nhóm `ReadOnly` |
| Cross-account isolation | STS caller identity + access assignment + deny test | Các account nằm trong cùng Resource Directory |
| Secret rotation | Nơi lưu secret, policy/cadence, test rotate không gián đoạn | Secret đã mã hóa một lần |

**Kiểm tra negative phải an toàn.** Ưu tiên permission analyzer, sandbox hoặc DryRun nếu API **thực sự hỗ trợ**. Không thử xóa production RDS hoặc audit trail để chứng minh quyền bị từ chối.

### 5.3. Ví dụ một finding về quyền rộng

~~~yaml
findingId: SEC-001
observation: "Deployer role gắn AdministratorAccess"
impact: "Kẻ có session này có thể thay tài nguyên, RAM và dữ liệu"
recommendation:
  - "Tách deploy role theo ECS/ACK/OSS/RDS workflow cần thiết"
  - "Giới hạn Resource/Condition theo hỗ trợ API"
  - "Tách IAM admin khỏi app deployer"
  - "Thử access-denied cho thao tác ngoài scope"
acceptance:
  - "Policy review approved"
  - "Positive deploy test PASS"
  - "Negative privilege-escalation test PASS"
priority: CRITICAL
~~~

Không thay bằng một policy `Action:"*"`, `Resource:"*"` rồi giải thích “chỉ nhân viên tin cậy sử dụng”. Cloud access là ranh giới kỹ thuật, không dựa vào lòng tin.

## 6. Trụ cột bảo mật: mạng, public exposure và ứng dụng

### 6.1. Kiểm tra đường truy cập thật

Một VPC là **ranh giới mạng**, không phải bằng chứng mọi thành phần đều private. Reviewer phải kiểm tra route tables, vSwitch, EIP, NAT, Security Group, ACL, ALB listeners và RDS/Redis endpoints.

| Điểm vào/ra | Cấu hình mong đợi | Evidence / Test |
| --- | --- | --- |
| Internet → ALB | HTTPS/TLS theo policy, chỉ listener hợp lệ | ALB listener, certificate, redirect test |
| Internet → ECS | Không có SSH/RDP mở `0.0.0.0/0` thường trực; admin đi qua bastion/approved path | SG rules, EIP exposure, port scan trong lab |
| ECS → RDS | Private endpoint/VPC connectivity, DB user scope, TLS khi cần | Network topology, connection test |
| ECS → Redis | Private endpoint, auth, network allowlist | Redis configuration, access test |
| API → OSS hóa đơn | Private bucket, server-side principal, signed URL ngắn hạn nếu dùng | Bucket policy, tenant A/B negative test |
| Egress → Internet | Chỉ route/host cần thiết, quan sát NAT/egress | Route/NAT policy và network logs |
| Service-to-service | Timeout, auth, truyền dữ liệu đúng class | Trace, contract, token validation |

**Không đánh đồng** CIDR `0.0.0.0/0` với một cấu hình an toàn chỉ vì Security Group có tên `private-sg`. Kiểm tra thực tế instance có EIP, public IP hay expose gián tiếp thông qua ALB/API Gateway.

### 6.2. Threat model rút gọn

| Tài sản | Đối thủ/đường tấn công | Kiểm soát ưu tiên | Cách xác minh |
| --- | --- | --- | --- |
| Đơn hàng RDS | Credential bị lộ / SQL injection | RAM/DB least privilege, prepared statements, private network | Code review, DB grant check, injection test trong staging |
| Hóa đơn OSS | IDOR / bucket public | Tenant authz, private bucket, signed URL TTL | Cross-tenant negative test, OSS ACL |
| API Spring Boot | Request flood / dependency exhaustion | Rate limit/WAF theo nhu cầu, timeout/bulkhead | Load test có điều kiện dừng |
| Deployer identity | AccessKey trong CI logs | STS/role, secret store, audit | Secret scan, session log |
| Container image/ECS | OS/package vulnerability | Patch baseline, image scanning, minimal packages | Security Center/ACR scan + patch evidence |
| Audit logs | Operator xóa hoặc sửa dấu vết | Phân quyền tách biệt, long-term delivery | ActionTrail/SLS/OSS retention + access test |

Ứng dụng vẫn phải kiểm tra **authorization theo tenant và đối tượng**, dù RAM/bucket policy đã giới hạn resource. WAF **không thay thế input validation**, audit và secure coding.

### 6.3. Xác thực fail-closed cho luồng quan trọng

Nếu identity service hoặc nguồn dữ liệu quyền gặp sự cố, không tự chuyển sang `ALLOW_ALL` để giữ HTTP 200. Nếu payment provider timeout, không coi thanh toán thành công; dùng idempotency và reconciliation. Đây là **giao điểm security–reliability**: graceful degradation chỉ được bật ở tính năng phụ như recommendation, không bỏ kiểm tra tiền, tenant hoặc transaction.

## 7. Trụ cột bảo mật: dữ liệu, mã hóa, secret và vòng đời

### 7.1. Lập bảng dữ liệu theo độ nhạy

| Dữ liệu | Mức minh họa | Nơi lưu | Yêu cầu |
| --- | --- | --- | --- |
| Catalog public | Public | OSS/CDN hoặc RDS | Cache có version; không chứa secret |
| Hóa đơn PDF | Confidential | OSS private | Tenant authorization, TLS, encryption, backup, retention |
| Đơn hàng và địa chỉ | Confidential / PII | RDS | DB user quyền tối thiểu, encryption, backup/PITR, audit |
| Secret kết nối DB | Secret | Secret manager/KMS theo thiết kế | Không vào Git, log, container image; rotation |
| Access logs | Internal, có thể chứa PII | SLS | Mask/tokenization, role scope, retention |
| Tài liệu CI/IaC | Internal | Repo/tài liệu quản trị | Review, no secret, immutable artifacts khi cần |

Data classification do data owner quyết định; nhãn trong bảng không tự thay thế quy định pháp lý và quy tắc lưu giữ của tổ chức.

### 7.2. Mã hóa đúng lớp

- **In transit:** người dùng → ALB qua HTTPS; service-to-service/DB cần TLS theo threat model và hỗ trợ.
- **At rest:** OSS SSE-OSS/SSE-KMS, RDS/cloud disk encryption theo edition và yêu cầu. Kiểm tra key policy/rotation/lifecycle; encryption có thể phụ thuộc version và khu vực.
- **Keys:** KMS key bị disable hoặc xóa có thể khiến dữ liệu backup/ciphertext không phục hồi được; reviewer phải thấy **quyền decrypt của restore role**.
- **Secrets:** dùng hệ quản lý bí mật và temporary credentials phù hợp; không để `DB_PASSWORD` trong log, manifest public hoặc Terraform state không được bảo vệ.
- **Access and lifecycle:** object versioning/retention/OSS lifecycle và RDS backup retention cần thống nhất với data owner.

**Lỗi đánh giá phổ biến:** báo “Encryption: PASS” chỉ vì bật SSE ở OSS nhưng role có `oss:GetObject` quá rộng, signed URL không giới hạn tenant, hoặc KMS key đã bị disable. **Mã hóa không thay thế authorization**.

## 8. Trụ cột bảo mật: log, detection và compliance

### 8.1. ActionTrail, Cloud Config, Security Center khác nhiệm vụ

| Dịch vụ / công cụ | Câu hỏi trả lời | Điều không thể mặc định kết luận |
| --- | --- | --- |
| **ActionTrail** | Ai gọi API quản trị nào, lúc nào, trên resource nào? | Không mặc định log tất cả **data events**; mặc định management events tra cứu 90 ngày |
| **Cloud Config** | Resource configuration có phù hợp rule/compliance pack đã chọn? | Không chứng minh ứng dụng không có business logic vulnerability |
| **Security Center** | Có dấu hiệu lỗ hổng/vấn đề an toàn host/container theo edition? | Bật agent không có nghĩa mọi CVE đã vá |
| **SLS** | Ứng dụng/network/security log chứa gì và truy vấn thế nào? | Chưa chắc thu đủ log nếu ingestion/masking/retention sai |
| **CloudMonitor/ARMS** | Metric/trace/alert về tình trạng và lỗi? | HTTP 200 không tự chứng minh giao dịch đúng |

Theo [ActionTrail overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail), management events mặc định được giữ **90 ngày**, còn **data events không thu thập mặc định**; cần trail về OSS/SLS và chọn loại event để giữ dài hơn. Theo [Cloud Config compliance packages](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview), rule đánh giá cấu hình có thể phát hiện SG mở rộng, encryption không bật và quyền OSS rủi ro, nhưng chỉ phản ánh **quy tắc được kích hoạt và thời điểm đánh giá**.

### 8.2. Bằng chứng cần nghiệm thu

1. Một ActionTrail event quản trị thật được tra theo timestamp, actor, action, resource ID và request ID.
2. Có log delivery/retention dài hạn nếu yêu cầu vượt 90 ngày; auditor có quyền đọc nhưng không xóa.
3. Có ít nhất một Cloud Config compliance evaluation cho resource áp dụng, ghi cả **non-compliant** và **not evaluated**.
4. Security Center/ACR vulnerability scan có danh sách findings và owners, patch plan phù hợp.
5. SLS/ARMS trace có request ID và không log plaintext token/PII không cần thiết.
6. Có người nhận alert và runbook; thử notification bằng cơ chế an toàn được phép, không tạo security incident thật để thử.

Không gắn nhãn `COMPLIANT` cho mọi resource chỉ vì một compliance pack báo 100% trên số **resource nó kiểm tra**; tài nguyên nằm ngoài phạm vi rule vẫn phải inventory.

## 9. Trụ cột độ tin cậy: failure domain và HA

### 9.1. Kiểm tra từng tầng

| Tầng | Điều cần chứng minh | Bằng chứng |
| --- | --- | --- |
| Ingress | ALB có backend khỏe ở đủ zone theo thiết kế | Listener, server group, health checks |
| Compute | Không có single ECS khi yêu cầu chịu lỗi node; ASG thay được instance | Zone distribution, min/max, instance health |
| Application | Stateless web tier hoặc session được quản lý ngoài node | Restart/replace test, session continuity |
| Database | RDS edition/HA/zone tương thích RTO, backup/PITR được bật | RDS configuration và restore/failover evidence |
| Cache | Redis lỗi không làm hỏng đơn hàng, tránh cache stampede | Timeout, fallback và DB load test |
| Object | OSS access/permission và storage class phù hợp | Bucket config, recovery point, API test |
| Queue | Consumer idempotent, retry/DLQ và backlog được xử lý | Queue metrics, replay test |
| Network | VPC/vSwitch, route/NAT/egress có failure-domain phù hợp | Network diagram và failover plan |

Alibaba Cloud phân tách **availability zones** trong một region; đặt ECS khác zone giảm rủi ro một zone lỗi, nhưng không tự bảo vệ **region-wide outage**. RDS, OSS, Redis và ALB có cơ chế HA/replication khác nhau theo edition/vùng; phải xác minh sản phẩm cụ thể.

Theo [ECS multi-zone availability architecture](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-data-backup-mechanism-and-high-availability-architecture), ALB với nhiều ECS và RDS HA có thể giảm single points of failure; việc chịu mất region cần kiến trúc DR riêng.

### 9.2. Điều gì xảy ra khi một thành phần lỗi?

~~~mermaid
flowchart TD
  START["Một ECS trong Zone A ngừng phục vụ"]
  H{"ALB phát hiện unhealthy?"}
  B["Request được chuyển sang ECS Zone B"]
  CAP{"Zone B còn capacity đáp ứng SLO?"}
  GOOD["Người dùng vẫn đặt hàng / đọc đơn đúng"]
  BAD["Load shedding hoặc 503 có kiểm soát"]
  R["ASG thay node / on-call điều tra"]
  START --> H
  H -->|"Có"| B --> CAP
  H -->|"Không/health check sai"| BAD
  CAP -->|"Có"| GOOD
  CAP -->|"Không"| BAD
  GOOD --> R
  BAD --> R
~~~

**Không chỉ xem topology là đủ.** Phải đo lần ALB đánh dấu unhealthy, khả năng tiếp nhận tải ở zone B, thời gian ASG thêm node và request bị lỗi trong quá trình chuyển. **ALB có thể có hành vi fail-open khi tất cả backend unhealthy**, do đó health check không thay thế admission control và timeout của ứng dụng.

### 9.3. Phân biệt scale out và HA

Auto Scaling tăng/giảm số ECS theo quy tắc và quota, không bảo đảm kịp mọi spike. Nếu tất cả replica nằm ở một zone hoặc cùng phụ thuộc một RDS single point of failure, tăng số instance chỉ cải thiện một phần. Một hệ thống có thể **mở rộng** tốt nhưng **không chịu sự cố zone**.

## 10. Trụ cột độ tin cậy: SLI, SLO, error budget và alert

### 10.1. Đo nghiệp vụ, không chỉ HTTP status

**SLI** là phép đo, **SLO** là mức mục tiêu của phép đo, **SLA** là cam kết có điều khoản pháp lý/kinh doanh. Ví dụ với **BR-03**, định nghĩa:

~~~text
eligible_request = request xem đơn hàng hợp lệ, đã xác thực
good_request = được trả đúng đơn và đúng quyền trong deadline

SLI_availability =
    số good_request / số eligible_request

SLO_availability = 99.9% mỗi tháng 30 ngày
ErrorBudget = 1 - 0.999 = 0.1% eligible requests
~~~

Nếu hệ thống luôn có traffic và lấy cách diễn giải liên tục theo thời gian, **99,9% của tháng 30 ngày** tương đương khoảng **43,2 phút ngoài mục tiêu**, còn **99,95%** tương đương **21,6 phút**. Nhưng khi đánh giá availability **theo request**, error budget tính từ **mẫu số request hợp lệ**; không tự quy đổi sang phút nếu phân phối tải không đều.

### 10.2. SLO mẫu

| Luồng | SLI | SLO giả định | Bằng chứng |
| --- | --- | --- | --- |
| GET order | Correct/authorized responses | 99,9%/30 ngày | ARMS + business logs, negative tenant tests |
| GET order latency | p95 response time | Dưới 500 ms ở tải thiết kế | Load test/canary traces |
| POST checkout | Commit đúng và không duplicate | 99,95% kết quả xác định đúng | Transaction + idempotency tests |
| Invoice download | Authorized read được file đúng | 99,9% theo business windows | OSS/API checks |
| Async email | Email delivered or correctly queued | Theo SLA sản phẩm | Queue lag/DLQ + worker status |

**Không đo “availability = 200 / total”** nếu API vẫn trả HTTP 200 với đơn hàng sai, dữ liệu stale vượt hợp đồng hoặc cho tenant A xem hóa đơn tenant B. Phải có **business correctness checks**.

### 10.3. Alert có người xử lý

| Alert | Ngưỡng minh họa | Người nhận |
| --- | --- | --- |
| Checkout 5xx / transaction error | Vượt error budget burn rate | SRE + app owner |
| p95 order latency | Trên 500 ms nhiều cửa sổ đủ mẫu | App owner |
| ALB healthy backends | Dưới mức tối thiểu theo zone | Platform on-call |
| RDS connection/replication | Vượt ngưỡng theo edition | DBA |
| OSS 403/404 tăng | Tăng theo tenant/canary | App + security |
| Backup recovery point quá cũ | RPO evidence vượt mục tiêu | DBA/storage |
| Budget forecast vượt | Kênh FinOps (không phải real-time hard stop) | Owner + finance |

[CloudMonitor alert rules](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule) hỗ trợ cấu hình ngưỡng metric; **tên metric, chu kỳ và cách đánh giá thực tế** phải kiểm tra trong console. Tỷ lệ lỗi ứng dụng thường cần custom telemetry/ARMS, không mặc định có trong mọi metric ECS.

## 11. Trụ cột độ tin cậy: giới hạn lỗi và giảm cấp

### 11.1. Các cơ chế cần reviewer hỏi

- **Timeout và deadline:** mỗi call tới RDS, Redis, external payment và recommendation có deadline, không chờ vô hạn.
- **Retry:** dùng backoff+jitter, có tổng deadline và không retry bừa transaction chưa rõ kết quả.
- **Circuit breaker:** chỉ cắt dependency lỗi khi không ảnh hưởng tính đúng đắn; recommendation có thể bỏ, payment không thể giả thành công.
- **Bulkhead:** pool cho tác vụ optional/worker không chiếm hết thread/connection phục vụ checkout.
- **Load shedding:** 429/503 đúng trường hợp khi quá tải; không nhận yêu cầu 202 nếu chưa lưu công việc bền vững.
- **Queue và DLQ:** event quan trọng có outbox/idempotency/reconciliation; queue backlog có owner và alarm.
- **Cache:** stale được dùng cho catalog theo TTL; không dùng stale giá/tồn kho/quyền để xác nhận giao dịch.

### 11.2. Kịch bản kiểm thử bảo vệ core

~~~text
Scenario: recommendation service lỗi 100% trong 5 phút (staging)
Expected:
  - Request xem đơn vẫn đúng tenant và đúng dữ liệu.
  - Không gọi recommendation vô hạn sau khi circuit open.
  - Core p95 và success SLI đạt mục tiêu được duyệt.
  - Log/trace có fallback reason nhưng không chứa secret.
  - Khi downstream phục hồi, traffic mở dần, không spike.

No-Go:
  - Checkout tạo kết quả thanh toán giả.
  - API trả dữ liệu của tenant khác.
  - RDS bị cache stampede làm tất cả request lỗi.
~~~

Một bài test circuit breaker thành công không thay thế thử lỗi **RDS/zone/backup restore**. Mỗi ranh giới failure cần kiểm tra riêng theo mức rủi ro.

## 12. Trụ cột độ tin cậy: backup, RPO/RTO và diễn tập phục hồi

### 12.1. Availability khác recoverability

Multi-zone ALB/ECS giúp xử lý một số lỗi hạ tầng; nó **không khôi phục được dữ liệu bị xóa nhầm, ransomware hoặc bug ghi sai**. Vì vậy phải phân biệt:

- **HA / failover:** tiếp tục phục vụ khi một instance/zone bị lỗi.
- **Backup / versioning / PITR:** khôi phục dữ liệu ở một thời điểm phù hợp.
- **DR cross-region:** có phương án chịu sự cố region theo target; cần kiểm tra replication lag và môi trường đích.
- **Restore drill:** bằng chứng bản sao thực sự dùng được, đo thời gian tới khi **nghiệp vụ** hoạt động lại.

### 12.2. Bảng recovery plan

| Thành phần | RPO mục tiêu | RTO mục tiêu | Nguồn khôi phục | Điều cần chứng minh |
| --- | --- | --- | --- | --- |
| RDS MySQL orders | 15 phút | 60 phút | RDS backup/PITR theo edition và config | Recovery point và transaction consistency |
| OSS hóa đơn | 4 giờ | 4 giờ | Cloud Backup OSS / versioning theo yêu cầu | SHA-256/metadata/tenant access |
| ECS stateless | Có thể tái dựng | Theo RTO dịch vụ | Image/IaC + configuration/secret | Tạo ECS mới và kết nối RDS |
| Queue events | Theo business semantics | Theo backlog SLA | Durable queue/outbox/DLQ | Không mất/nhân đôi business events |
| KMS/secret | Theo governance | Đủ cho restore | Key lifecycle + secret manager | Restore role giải mã được |

**RPO “15 phút” không đồng nghĩa chỉ cần lịch backup 15 phút**: job duration, failed runs, log retention và replication lag làm recovery point thật có thể cũ hơn. **RTO** gồm detection, decision, provisioning, restore, validation và traffic switch.

### 12.3. Drill ở môi trường cô lập

1. Chọn sự cố giả định và mốc `T0`; ghi recovery point timestamp/source version.
2. Khôi phục **vào môi trường cô lập**, không ghi đè production trong buổi đánh giá.
3. Xác minh account/region, IAM role, KMS key, network, quota và storage.
4. Chạy DB schema/row validation, checksum object, tenant isolation và canary order flow.
5. Đo **actual data loss window** và **time-to-service**.
6. Ghi `PASS/FAIL/NOT_VERIFIED`, owner, fix và ngày re-test.

Theo [Alibaba Cloud Well-Architected disaster recovery](https://www.alibabacloud.com/help/en/well-architected/disaster-tolerance/), lựa chọn backup-and-restore, warm standby hay active-active phải dựa trên **criticality và RPO/RTO**, không mặc định cross-region active-active là lựa chọn tốt nhất cho mọi workload.

## 13. Trụ cột chi phí: hiểu hóa đơn trước khi đề xuất tối ưu

### 13.1. Những billing items hay bị bỏ quên

| Nhóm | Sản phẩm | Lưu ý tính phí |
| --- | --- | --- |
| Compute | ECS, ECI/ACK nodes | Instance type, giờ chạy, Subscription/PAYG/Spot, image và disk |
| Database | RDS MySQL | Edition, instance size, storage, backup capacity/traffic theo plan |
| Ingress/network | ALB, EIP, NAT, Internet traffic | Instance/LCU/capacity unit, băng thông, egress và zone |
| Storage | OSS, cloud disk, snapshots, backup vault | GiB-month, request count, tier, retrieval, replication |
| Security | WAF, KMS, Security Center | Edition, requests/key/scan theo bảng giá |
| Observability | SLS, ARMS, CloudMonitor add-ons | Ingestion, index, storage, retention, traces |
| DR | Cross-region backup/replication và standby | Storage vùng đích, transfer, capacity ở dự phòng |
| Operations | Migration, restore drill, support | Nhân lực, runbook, test, event chi phí phát sinh |

Theo [Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/), chi phí có thể được lọc theo product, region, billing item, account, tag và thời gian. Dữ liệu **có độ trễ từ hóa đơn** và không phải đồng hồ chi phí tức thời; phải kiểm tra **Bill Details** và thời điểm dữ liệu trước khi kết luận đã giảm tiền.

### 13.2. Mô hình tháng giả định để so sánh

Giả định một tháng 30 ngày **720 giờ**, hệ thống dùng hai ECS chạy liên tục ở hai zone, RDS HA, ALB, NAT có hoạt động, 100 GiB OSS, 250 GB egress, SLS, backup và KMS. Đơn giá đều **do bài tập giả định**, không phải báo giá Alibaba Cloud; chưa gồm thuế, coupon, discount, currency exchange hay phí theo mức vượt giới hạn.

| Billing item | Công thức giả định | USD/tháng |
| --- | --- | ---: |
| 2 ECS compute | 2 × 720 × 0,12 USD/giờ | **172,80** |
| RDS HA instance | 720 × 0,25 USD/giờ | **180,00** |
| ALB (đơn giản hóa) | 720 × 0,08 USD/giờ | **57,60** |
| NAT Gateway (đơn giản hóa) | 720 × 0,06 USD/giờ | **43,20** |
| OSS storage | 100 × 0,025 USD/GiB-tháng | **2,50** |
| Internet egress | 250 × 0,08 USD/GB | **20,00** |
| SLS & monitoring | Fixed estimate | **18,00** |
| Backup/snapshots | Fixed estimate | **12,00** |
| KMS/secrets | Fixed estimate | **5,00** |
| **Tổng giả định** | | **511,10 USD** |

~~~text
Base estimate        = 172.80 + 180 + 57.60 + 43.20 +
                       2.50 + 20 + 18 + 12 + 5
                     = 511.10 USD/month

Contingency 20%      = 511.10 × 0.20 = 102.22 USD
Planning envelope    = 511.10 + 102.22 = 613.32 USD/month
~~~

Đây là **mô hình kiểm tra khả năng lập ngân sách**. ALB, NAT, RDS và nhiều dịch vụ khác có cấu phần tính phí chi tiết hơn; không thể nhân một giá/giờ giả định để dùng làm dự toán thực khi mua. Với triển khai thực tế, phải lấy **giá theo đúng region/edition/spec và traffic forecast**, tách fixed/variable, xem mức phí tối thiểu và item không đủ điều kiện giảm giá.

### 13.3. Phân tích nhạy cảm tải

Giữ các khoản cố định minh họa ở **318,30 USD** và cho chi phí ECS compute + egress biến thiên theo tỷ lệ:

| Kịch bản | Hệ số phần biến đổi | Công thức | Tổng USD/tháng |
| --- | ---: | --- | ---: |
| Giảm tải | 0,70 | 318,30 + (172,80+20)×0,70 | **453,26** |
| Nhu cầu chuẩn | 1,00 | 318,30 + (172,80+20)×1,00 | **511,10** |
| Tăng tải/peak kéo dài | 1,50 | 318,30 + (172,80+20)×1,50 | **607,50** |

**Giới hạn mô hình:** thành phần cố định có thể thay đổi nếu RDS/ALB tăng size hoặc sử dụng vượt quota; tiền không tăng tuyến tính với mỗi request trong mọi dịch vụ. Kịch bản 0,70 cũng **không bảo đảm đủ năng lực HA** nếu giảm số replica tối thiểu. Do đó, cần phối hợp FinOps với SRE khi giảm tài nguyên.

### 13.4. Ai chịu chi phí?

Mỗi resource cần tối thiểu các tag:

~~~yaml
# Đề xuất governance, không phải định dạng import chính thức.
environment: production
application: java-shop
service: checkout
owner: team-checkout
cost-center: commerce
managed-by: terraform
data-class: confidential
~~~

Tag để quản trị/chargeback phải được **bật thành cost allocation tag** và kiểm tra support theo billing item. [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) chỉ bắt đầu tác dụng với **bills tạo sau khi bật**, không phân bổ lại hóa đơn đã chốt theo tag mới. Chi phí chia sẻ như ALB/NAT/SLS có thể cần **cost center/financial unit rules** để tránh bị coi là “unowned”.

## 14. Trụ cột chi phí: cost optimization nhưng giữ SLO

### 14.1. Ma trận đề xuất theo tác động

| Ý tưởng tối ưu | Lợi ích | Nguy cơ | Quyết định đánh giá |
| --- | --- | --- | --- |
| Rightsize ECS dựa trên CPU/RAM/p95 | Giảm chi phí compute | CPU/memory spike và sự cố zone | Chỉ sau benchmark và canary |
| Auto Scaling cho web stateless | Trả theo tải | Scale-in làm mất session nếu app không stateless | Kiểm tra health, drain, min replicas |
| Savings Plan cho baseline ổn định | Giảm unit cost eligible usage | Commitment không dùng vẫn phải trả | Mô phỏng theo giờ và roadmap instance family |
| Spot cho batch có checkpoint | Rẻ cho tác vụ gián đoạn được | Có thể bị thu hồi | Không dùng làm capacity duy nhất của checkout |
| OSS lifecycle/IA/archive | Giảm storage cost | Retrieval delay/cost có thể vi phạm RTO | Phân loại hot/cold theo data owner |
| Giảm SLS retention | Giảm phí log | Không đủ forensic/compliance | Chỉ điều chỉnh sau retention review |
| Bỏ NAT bằng kiến trúc private service access phù hợp | Có thể giảm phí gateway/egress | Reachability, feature constraints | Thiết kế route/endpoint và test |
| Tắt một AZ để tiết kiệm | Giảm chi phí ngắn hạn | Vi phạm yêu cầu chịu zone failure | **No-Go** nếu BR-09 còn hiệu lực |

Không dùng **phí thấp nhất** làm thước đo duy nhất; hãy tính **chi phí trên mỗi giao dịch hợp lệ, chi phí giảm rủi ro downtime và chi phí phục hồi**. Savings Plan là cam kết giảm giá, **không tự reserve capacity**; khi có peak vẫn cần quota/Auto Scaling và có thể có phần PAYG vượt cam kết.

### 14.2. Budget và anomaly detection

Đề xuất:

- **Cost Budget** theo tháng cho workload/account, ngưỡng **50% / 80% / 100%** hoặc theo lịch sử thực.
- Alert tới owner/Finance/on-call, có runbook phân tích tăng ECS instance-hours, egress, logs, snapshots, backup replication.
- **Cost Analysis/Bill Details** theo account, product, region, billing item, instance và cost-center.
- **Anomaly Detection** hoặc rule giám sát theo tính năng phù hợp; không coi budget alert là hard cap.
- Quota, IaC review, tag policy, TTL cho môi trường test, Auto Scaling max size để hạn chế rủi ro phát sinh.

Budget notification và Cost Analysis có **độ trễ dữ liệu**; nếu ai đó tạo hàng loạt ECS trong vài phút, đợi email 100% budget **không** ngăn phí tăng. Reviewer cần xác nhận có guardrail kỹ thuật/operational và người xử lý.

## 15. Trade-off ba trụ cột: chọn phương án có thể bảo vệ

### 15.1. Ba thiết kế cần so

| Phương án | Bảo mật | Độ tin cậy | Chi phí | Khi nào phù hợp |
| --- | --- | --- | --- | --- |
| **A — Lab/POC tối giản**: 1 ECS + single-zone DB, không DR | Có thể bảo vệ IAM/network ở mức cơ bản | Single points of failure, không đáp ứng BR-09 | Thấp nhất | Chỉ non-production có chấp thuận rủi ro |
| **B — Production baseline**: ALB + 2 ECS khác zone + RDS HA + OSS private + backup | Có IAM, TLS, audit, secret hygiene | Chịu lỗi node/zone theo test, còn residual region risk | Trung bình | Phù hợp BR-03/BR-09 nếu drill đạt |
| **C — DR cross-region**: B + standby/replication khác region | Tăng yêu cầu key/IAM/cross-region data governance | Bổ sung phương án region failure; RTO/RPO phụ thuộc replication/drill | Cao hơn, vận hành phức tạp | Khi business yêu cầu chịu lỗi toàn region |

**Đề xuất cho Java Shop giả định:** chọn **B** làm mục tiêu release vì BR-09 yêu cầu chịu lỗi một zone và BR-10 chưa yêu cầu chịu lỗi region. B không tự PASS: RDS HA edition, capacity failover, restore drill, tenant security và cost estimate vẫn phải được chứng minh. C là phương án **nâng cấp có điều kiện**, không mặc định mua vì “nhiều dịch vụ hơn là tốt hơn”.

### 15.2. Decision Record (ADR) mẫu

~~~markdown
# ADR-007 — Multi-zone baseline cho Java Shop

Status: PROPOSED
Context:
  - BR-03 availability >= 99.9% theo business SLI
  - BR-05 RTO 60 phút / RPO 15 phút
  - BR-09 chịu lỗi một ECS/zone
  - BR-10 chưa yêu cầu mất toàn region

Options:
  A: Single ECS + single-zone database
  B: 2 ECS khác zone + ALB + RDS HA + restore plan
  C: B + cross-region standby

Decision: Chọn B nếu kiểm thử failover/restore và security đạt.
Trade-offs:
  - Chi phí cao hơn A nhưng giảm single point of failure.
  - Chưa có region-wide DR; chấp nhận có thời hạn.
  - C cần thêm KMS/network/replication/drill và chi phí.
Evidence needed:
  - Tenant isolation PASS
  - Failure of one ECS/zone test PASS
  - RDS backup restore drill PASS
  - 30-day cost estimate approved
Owner: architecture-lead
Approvers: security, SRE, product-owner, finance
~~~

Đây là ví dụ **tài liệu ADR** được đưa trong code fence, không phải yêu cầu tạo thêm tệp ngoài bài học. Reviewer phải thay bằng dữ liệu thực trước khi chấp thuận production.

## 16. Scorecard tổng hợp có điều kiện chặn

### 16.1. Thang điểm 100

| Trụ cột | Hạng mục | Điểm tối đa |
| --- | --- | ---: |
| **Security** | Identity/RAM/trust và least privilege | 10 |
| | Network boundary, TLS, tenant authz | 7 |
| | Data encryption, key/secret lifecycle | 8 |
| | ActionTrail/Cloud Config và audit retention | 5 |
| | Vulnerability, image/OS patch, secure pipeline | 5 |
| **Security tổng** | | **35** |
| **Reliability** | SLI/SLO và load evidence | 7 |
| | Multi-zone/failure domains/capacity | 8 |
| | Backup/restore/DR & RTO/RPO evidence | 9 |
| | Timeout/retry/bulkhead/queue correctness | 6 |
| | Monitoring/alerts/on-call/runbook | 5 |
| **Reliability tổng** | | **35** |
| **Cost** | Inventory, bill granularity, tags/owner | 6 |
| | Rightsizing/elasticity/commitment assessment | 6 |
| | TCO forecast và best/base/worst scenarios | 5 |
| | Budget, anomaly response, lifecycle | 3 |
| **Cost tổng** | | **20** |
| **Evidence & governance** | Links, timestamp, test results, ADR, owners | **10** |
| **Tổng** | | **100** |

Chấm từng mục dựa trên **bằng chứng đã kiểm tra**, không phải số tính năng đã được nêu tên trong sơ đồ. Mục `NOT_VERIFIED` **không lấy điểm tối đa**. Nếu một hạng mục chỉ được chứng minh một phần, ghi điểm tương ứng và lý do; reviewer có thể điều chỉnh rubric trước khi bắt đầu bài nhưng không đổi sau để tối ưu kết quả một nhóm.

### 16.2. Gate cho phép phát hành

**Score ≥ 80 không tự động được Go-Live.** Trước production phải thỏa tất cả điều kiện:

1. Không còn **Critical/P0** unresolved; High/P1 chỉ được xử lý theo chính sách phê duyệt rủi ro đã định.
2. Tenant authz/isolation, credential hygiene và quyền quản trị đã được kiểm tra.
3. Business SLO/khả năng chịu lỗi theo yêu cầu có **evidence** hoặc có quyết định giảm scope đã được business owner duyệt.
4. Recovery point và restore drill với RPO/RTO bắt buộc đạt hoặc rõ trạng thái **No-Go**.
5. Có estimate/owner/budget, kiểm soát phát sinh chi phí và rollback plan.
6. Báo cáo **ai ký phê duyệt, khi nào, trên kiến trúc/phiên bản nào**.

Một nhóm đạt 95/100 nhưng OSS hóa đơn đang **public-read** vẫn phải **No-Go**. Không dùng điểm trung bình để che sự cố dữ liệu nhạy cảm.

### 16.3. Ví dụ kết quả tổng hợp

| Trụ cột | Điểm giả định | Vấn đề lớn nhất |
| --- | ---: | --- |
| Security | 27/35 | Deployer role rộng, tenant negative test chưa đủ |
| Reliability | 23/35 | Chưa có restore drill RDS và test failover zone |
| Cost | 15/20 | Chưa phân bổ chi phí NAT/SLS và forecast load peak |
| Evidence | 7/10 | Một số mục chưa có timestamp/source |
| **Tổng** | **72/100** | **NO-GO** đến khi xử lý blockers |

Đây là **kết quả giả định để minh họa cách nhận định**, không phải số đo thật. Reviewer phải công bố **findings, owner, due dates và cổng re-test**, không chỉ ghi “72 điểm — cần cải thiện”.

## 17. Risk register và remediation backlog

### 17.1. Mẫu phát hiện có thể hành động

| ID | Mô tả | Mức | Điều phải làm | Owner | Evidence nghiệm thu |
| --- | --- | --- | --- | --- | --- |
| SEC-001 | Role deployer có quyền RAM quá rộng | Critical | Thay policy theo workflow, sửa trust, negative test | Security | JSON policy + test |
| SEC-002 | Chưa chứng minh tenant A không đọc invoice B | Critical | Fix object authz, test cross-tenant | Backend/Security | Integration test + logs |
| REL-001 | RDS backup mới có, chưa restore thử | High | Restore sang môi trường riêng, xác minh transaction | DBA | Job ID, RPO/RTO measured |
| REL-002 | Chưa chứng minh một zone còn đủ capacity | High | Load/failover test, xem ALB/ASG/RDS | SRE | SLI, timestamps |
| COST-001 | Shared NAT và SLS chưa phân bổ owner | Medium | Cost center rules/tag review | FinOps | Allocation report |
| COST-002 | Budget chưa có người nhận xử lý | Medium | Alert recipients + on-call runbook | FinOps | Budget screenshot/record |
| GOV-001 | Tài liệu diagram lệch với resource thực | Medium | Đồng bộ IaC/inventory và peer review | Architect | Diagram version + diff |

**Severity trong bảng là minh họa** cho Java Shop theo business requirements; cùng một phát hiện ở workload test có thể khác mức. Đối với production data exposure, luôn theo quy trình incident/security ngay nếu phát hiện đang khai thác, không chỉ ghi backlog.

### 17.2. Phân loại quick win và structural change

- **Quick wins:** gỡ quyền thừa, bật MFA, sửa Security Group public, bổ sung budget recipients, tag ownership, cấu hình backup alert.
- **Medium changes:** tách audit role và deploy role, chỉnh ALB health check, tăng số replica, triển khai log delivery và retention, tạo restore runbook.
- **Structural changes:** chuyển từ single-zone sang multi-zone, data migration, tách account, DR cross-region, hệ thống IaC/governance toàn diện.

Không sắp xếp chỉ theo độ dễ sửa. **Critical exposure** phải ưu tiên hơn tiết kiệm chi phí nhỏ; change lớn cần kế hoạch rollback và kiểm thử đủ sâu.

## 18. Kế hoạch cải thiện 30/60/90 ngày

| Giai đoạn | Mục tiêu | Công việc | Cổng nghiệm thu |
| --- | --- | --- | --- |
| **0–30 ngày** | Đóng Critical blockers | RAM least privilege, MFA, tenant isolation, RDS backup/restore PoC, inventory/tags | Security reviewer + DBA ký |
| **31–60 ngày** | Đạt SLO và observability | Multi-zone failover test, load test, alerts, ActionTrail trail, RDS/OSS drill | SRE xác nhận SLI/RTO/RPO |
| **61–90 ngày** | Tối ưu chi phí và quản trị | Rightsizing, Savings Plan review nếu baseline ổn định, cost center allocation, cost anomaly runbook | FinOps + business ký chi phí/rủi ro |

Lịch 30/60/90 là **khung quản trị ví dụ**. Nếu đang có P0/Critical, việc khắc phục phải xảy ra trước production; **không được đợi 30 ngày** trong khi dữ liệu khách hàng đã public. Owner, due date và dependency cần được điều chỉnh theo mức ảnh hưởng.

### 18.1. Mỗi remediation phải có test lại

~~~text
Finding ID: REL-001
Before: Backup configured; no restore evidence.
Action: Restore RDS to isolated target and run validation.
Success criteria:
  - Recovery point documented and within RPO target.
  - DB schema and business transactions verified.
  - End-to-end application flow restored within RTO.
  - KMS/roles/network validated.
Owner: DBA + SRE
Review: Security + Architecture Board
Status: OPEN until evidence PASS
~~~

Một change ticket đã `CLOSED` không chứng minh control đã đạt; reviewer cần kết quả sau thay đổi và bằng chứng đo lại.

## 19. Kế hoạch thực hành có cổng Go/No-Go

### Gate 0 — Xác nhận phạm vi và an toàn

- Chỉ dùng tài khoản được ủy quyền; xác nhận account ID, region, resource owner và resource group.
- Được phép **read-only audit** các resource production hay chỉ dùng **sandbox/diagram**? Ghi rõ.
- Xác định phiên bản architecture, ngày review, mốc SLO/RTO/RPO và budget.
- Không dùng tài khoản chủ/root AccessKey để “cho tiện”; không copy secrets vào bài nộp.
- Ghi phạm vi **không được thao tác**: resource thật có khách hàng, xóa account, failover production, tắt backup/audit.

### Gate 1 — Thu thập dữ liệu

1. Lập bảng tài nguyên theo account/region/zone/edition.
2. Vẽ deployment/data flow/failure-domain diagrams.
3. Thu RAM policy/trust, VPC/SG, OSS bucket policy, RDS config, secret/KMS policy ở mức đã ẩn thông tin nhạy cảm.
4. Thu ActionTrail/Cloud Config evaluations, monitoring/ARMS metrics và log theo khoảng thời gian đại diện.
5. Thu cost breakdown theo billing item, tags, existing discounts và budget rules.
6. Ghi **data freshness**: mỗi evidence có timestamp, source, người thu và giới hạn.

### Gate 2 — Đánh giá tĩnh

Đánh tất cả controls thành PASS/FAIL/NOT_VERIFIED/NOT_APPLICABLE kèm severity. Review các **trust boundaries** và dependencies trước. **Không chấm theo tên dịch vụ**: "có RDS" chưa chứng minh HA; "có ActionTrail" chưa chứng minh log retention dài hạn.

### Gate 3 — Kiểm thử động có kiểm soát

Trong sandbox/staging được phê duyệt, thực hiện:

- Positive/negative RAM permission tests.
- Cross-tenant authorization test cho invoice.
- Load test theo mục tiêu SLI/SLO với stop conditions.
- Thử mất một **instance giả định/staging** và quan sát ALB/ASG.
- Recommendation dependency failure bằng test double/proxy.
- Restore dữ liệu từ recovery point sang môi trường cô lập.
- Budget/alert configuration review; **không tiêu thật tới ngưỡng** để thử email.

Nếu không được phép chạy dynamic tests, ghi `NOT_VERIFIED` và mô tả **bằng chứng cần có trước production**. Không bịa test results.

### Gate 4 — Trade-off và quyết định

So phương án A/B/C, ước tính base/best/worst-case, nêu 3 lợi ích và 3 rủi ro quan trọng của lựa chọn. Ký ADR, risk acceptance (nếu có), remediation backlog và kế hoạch 30/60/90.

### Gate 5 — Re-test và nghiệm thu

Chỉ chuyển finding sang **PASS** khi đã có chứng cứ. Kiểm tra:

1. Không còn Critical unresolved.
2. Security boundaries và business correctness tests đạt.
3. SLO/failover/restore drill đạt hoặc có quyết định giảm scope chính thức.
4. Cost report đã xét phí không đủ điều kiện, cost tags và budget.
5. ADR, runbook, owner và rollback/tái kiểm tra rõ ràng.

## 20. Bộ kiểm thử mẫu để người học thực hiện

| ID | Test | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| T01 | STS identity và permission review | Đúng account/role, không root AK | Caller identity, JSON policy |
| T02 | Deployer bị chặn hành động IAM ngoài scope | Deny | Policy evaluation hoặc sandbox dry-run |
| T03 | Tenant A gọi invoice của tenant B | 403 hoặc kết quả từ chối theo contract | Integration log không lộ PII |
| T04 | OSS invoice bucket anonymous read | Deny | Bucket policy/object ACL và negative test |
| T05 | API pod/ECS bị lỗi trong staging | Traffic chuyển sang replica còn khỏe | ALB healthy target và SLI |
| T06 | Downstream recommendation trả 5xx | Core vẫn đúng, fallback ghi metric | Trace/fallback ratio |
| T07 | RDS restore vào môi trường cô lập | RPO/RTO/data match | Recovery point ID, timestamp, checks |
| T08 | Xác minh alert của ứng dụng | On-call nhận và biết runbook | CloudMonitor/ARMS alert config |
| T09 | Cloud Config + ActionTrail evaluation | Có ít nhất một record/event thật | Rule result/trail event |
| T10 | Tag cost allocation / unowned spend | Owner và exceptions rõ | Cost Analysis/Bill Details |
| T11 | Budget và forecast | Scope/threshold/recipient chính xác | Budget record, latency note |
| T12 | Tổng kết review | Điểm, blockers, ADR, owners, re-test | Architecture assessment pack |

**Tất cả số liệu và kết quả trong bài là mẫu**, không phải lời khẳng định các bài kiểm thử T01–T12 đã được chạy trên cloud.

### 20.1. Điều kiện dừng thử nghiệm động

Không tiếp tục load/failure test nếu: SLO cốt lõi của môi trường dùng chung bắt đầu vi phạm, RDS/queue có nguy cơ mất dữ liệu, billing vượt mức cho phép, traffic chạm production ngoài phạm vi hoặc chưa có owner can thiệp. **Không thử chaos trên production** chỉ vì muốn đủ điểm rubric.

## 21. Bộ artifact đánh giá cần nộp

| Tài liệu đầu ra minh họa | Nội dung |
| --- | --- |
| `architecture-overview.md` | Phạm vi, giả định, deployment và failure domain diagram |
| `data-flow-threat-model.md` | Trust boundaries, assets, tenant security, threats và controls |
| `security-review.md` | RAM/STS, network, OSS/RDS/KMS, audit, vulnerability với evidence |
| `reliability-review.md` | SLI/SLO, failover, timeout/retry, backup/DR drill |
| `cost-review.md` | Inventory, bill categories, base/best/worst, rightsizing, budget |
| `architecture-scorecard.md` | Rubric 100 điểm và giải thích theo findings |
| `risk-register.yml` | Finding IDs, priority, residual risk, owner, due date |
| `architecture-decision-record.md` | So A/B/C, quyết định và trade-offs |
| `test-evidence.md` | T01–T12, timestamp, resource scope, PASS/FAIL/NOT_VERIFIED |
| `remediation-roadmap.md` | Kế hoạch hành động, dependencies và re-test |
| `operations-runbook.md` | Alert, on-call, recovery và rollback |
| `architecture-review-summary.md` | One-page executive recommendation Go/Conditional/No-Go |

**Đây là tên sản phẩm học tập minh họa**, không phải yêu cầu tạo file khác trong thư mục module khi viết bài Markdown hiện tại.

### 21.1. Mẫu executive summary

~~~markdown
# Architecture Review — Java Shop / 2026-12

Review scope: workload account, region A, staging evidence
Evidence freshness: YYYY-MM-DD, time zone + source
Security score: 27 / 35
Reliability score: 23 / 35
Cost score: 15 / 20
Evidence score: 7 / 10
Total: 72 / 100

Decision: NO-GO
Critical blockers:
  - SEC-001: deploy role quá rộng
  - SEC-002: invoice cross-tenant authz chưa có bằng chứng
High findings:
  - REL-001: RDS restore drill chưa đạt
  - REL-002: zone failure chưa có test evidence
Financial baseline: 511.10 USD/month (giá giả định)
Planning envelope: 613.32 USD/month (bao gồm buffer 20%)
Next review: YYYY-MM-DD
Approvers: Security / SRE / Business / Finance
~~~

Số liệu và tên trong bản mẫu **là giả định**. Một báo cáo thật phải cung cấp **link tới evidence** và trạng thái phát hiện cuối cùng tại thời điểm phê duyệt.

## 22. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Chấm “có dịch vụ” thay cho “kiểm soát đã chạy đúng” | HA/audit/backup tưởng có nhưng thực tế không đủ | Test + evidence theo requirement |
| Chỉ vẽ kiến trúc logical, bỏ account/trust boundary | Bỏ lộ quyền cross-account/tenant | Data flow và RAM role trust review |
| Kết luận mã hóa đồng nghĩa bảo mật | OSS private/tenant rights hoặc KMS sai | Kiểm tra authorization + key lifecycle |
| Dùng HTTP 200 làm business SLI | 200 chứa giao dịch sai vẫn tính thành công | Business correctness metrics |
| Gắn 2 ECS cùng một zone rồi nhận “multi-zone” | Zone outage làm cả hai mất | Xác minh AZ placement và failover test |
| Có backup nhưng chưa restore lần nào | RTO/RPO không được chứng minh | Drill cô lập và đo recovery |
| Chỉ dùng CPU trung bình để rightsizing | Thiếu capacity peak/zone failover | p95/p99 + load test + min replicas |
| Mua Savings Plan theo peak một ngày | Cam kết bỏ phí cả năm | Hourly baseline và roadmap |
| Tin budget alert sẽ ngăn chi tiêu | Chi phí có thể vượt trước email | Quota/TTL/cost controls và on-call |
| Cost Analysis có tag nhưng không bật cost allocation tags | Không phân bổ được hóa đơn | Bật tag và kiểm tra thời điểm dữ liệu |
| Chỉ xem ActionTrail trong console | Dữ liệu cũ hơn 90 ngày có thể hết | Trail to SLS/OSS và retention |
| Coi `NOT_VERIFIED` là `PASS` | Release thiếu bằng chứng | Giữ status đúng và bắt buộc re-test |
| Dùng 95/100 che P0 đang mở | Rủi ro dữ liệu/tiền không được xử lý | No-Go gates độc lập với điểm số |
| Thử phá hệ thống thật để có ảnh minh họa | Gây outage, mất dữ liệu hoặc phí | Sandbox/staging, test doubles, phê duyệt |
| Roadmap chỉ có “nên cải thiện” | Không ai sửa, không biết khi nào xong | Owner, due date, acceptance test |

## 23. Câu hỏi tự kiểm tra và thảo luận hội đồng

1. Vì sao không thể đánh giá security, reliability và cost bằng ba điểm số độc lập rồi lấy trung bình?
2. Trong ba phương án A/B/C, vì sao phương án B hợp lý hơn cho yêu cầu chịu lỗi một zone nhưng chưa cần mất toàn region?
3. Nếu role deployer dùng `AdministratorAccess` nhưng ECS vẫn chạy ổn và bill thấp, quyết định release có thay đổi không?
4. Sự khác biệt giữa **management events** và **data events** trong ActionTrail là gì?
5. Tại sao **Cloud Config compliant** chưa chứng minh Spring Boot không có lỗ hổng IDOR?
6. Vì sao 99,9% availability theo request không tương đương chính xác 43,2 phút khi traffic không đều?
7. Hai ECS khác zone nhưng cùng một database single-zone có thể coi end-to-end multi-zone HA chưa?
8. RPO 15 phút và backup mỗi 15 phút khác nhau ở chỗ nào?
9. Có thể báo `RTO=PASS` chỉ vì restore job báo thành công không? Những mốc thời gian nào cần tính?
10. Nếu Redis bị lỗi, tại sao fallback về RDS không có giới hạn có thể làm reliability tệ hơn?
11. Tại sao giữ log dài hạn là vấn đề vừa bảo mật vừa chi phí? Ai phê duyệt retention?
12. Tại sao “2 ECS × giá/giờ” chưa đủ mô tả tổng TCO của một ứng dụng?
13. Quy tắc nào giúp chọn Savings Plan trên phần baseline thay vì mua cam kết theo mức peak?
14. Một hệ thống đạt 92/100 nhưng chưa có test tenant isolation hóa đơn có thể Go-Live không?
15. Nếu thiếu quyền truy cập production để kiểm thử, viết kết luận và roadmap thế nào cho trung thực?
16. Phân biệt **accepted risk** với **not verified**. Ai có quyền ký chấp nhận residual risk?
17. Biện pháp nào chứng minh việc đổi instance type/resize disk không làm hỏng dữ liệu?
18. Một thay đổi giảm chi phí khiến RTO vượt mục tiêu: hội đồng nên yêu cầu bằng chứng và quyết định gì?

## 24. Tài liệu Alibaba Cloud tham khảo

Các tài liệu chính thức sau hỗ trợ thẩm định mô hình **bảo mật, HA/DR, quan sát và FinOps**. Tên menu/edition/region và giá có thể thay đổi; luôn kiểm tra lại khi đánh giá một account thật:

1. [RAM — Best practices for identity and access management](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control) — human/machine identities, least privilege và AccessKey.
2. [RAM — How RAM evaluates policies](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process) — deny-by-default, explicit deny.
3. [RAM — Authorization scopes](https://www.alibabacloud.com/help/en/ram/policy-models) — account/resource-group scope.
4. [ECS — Security and compliance best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/safety-governance-guidelines/) — OS, IAM, network, security audit.
5. [Cloud Config — Compliance packages overview](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview) — tài nguyên và rules có thể kiểm tra.
6. [Cloud Config — Create a compliance package](https://www.alibabacloud.com/help/en/cloud-config/latest/create-a-compliance-package) — resource results và đánh giá compliance.
7. [ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — management/data events và retention.
8. [ActionTrail — Trail overview](https://www.alibabacloud.com/help/en/actiontrail/user-guide/trail-overview) — lưu sự kiện lâu dài trong OSS/SLS.
9. [ECS — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones) — AZ isolation và failure domain.
10. [ECS — Backup and high availability architecture](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-data-backup-mechanism-and-high-availability-architecture) — multi-zone HA, ASG, ALB, RDS.
11. [Well-Architected Framework — Disaster recovery](https://www.alibabacloud.com/help/en/well-architected/disaster-tolerance/) — RTO/RPO, standby và recovery strategies.
12. [CloudMonitor — Create an alert rule](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule) — metrics, notification, alert.
13. [ECS — Monitoring and logging](https://www.alibabacloud.com/help/en/ecs/user-guide/monitoring-and-logging) — CloudMonitor, SLS, ActionTrail và disk metrics.
14. [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — báo cáo cost, filters, forecast và độ trễ dữ liệu.
15. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — tag không hồi tố.
16. [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — cost budget, alerts, estimate-to-actual.
17. [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown) — allocated cost và giới hạn version.
18. [Expenses and Costs — Financial units](https://www.alibabacloud.com/help/en/user-center/cost-center-1) — phân bổ shared costs.
19. [ECS — High-availability deployment](https://www.alibabacloud.com/help/en/ecs/user-guide/deploy-a-high-availability-architecture) — ví dụ nhiều instance.

**Kết luận:** một kiến trúc Alibaba Cloud chỉ nên được hội đồng chấp thuận khi có thể nối được **yêu cầu nghiệp vụ → topology và trust boundary → biện pháp bảo mật → SLI/SLO và failure-domain tests → backup/restore evidence → TCO/budget → risk register và ADR → re-test**. Điểm số giúp nhìn toàn cảnh, nhưng **bằng chứng và điều kiện No-Go** mới bảo vệ dữ liệu khách hàng, tính liên tục của giao dịch và chi phí dài hạn.
