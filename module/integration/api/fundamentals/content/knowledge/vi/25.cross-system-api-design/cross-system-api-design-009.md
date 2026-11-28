# Quyền sở hữu hợp đồng và phối hợp thay đổi giữa các nhóm

> **Chương:** Thiết kế API tại ranh giới nhiều hệ thống  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một nền tảng đào tạo cung cấp API cấp chứng chỉ cho hệ thống quản lý học tập (LMS), cổng học viên và một đối tác đối soát. Đội Certificate đề nghị đổi `certificateId` thành `id`, thay mô hình cấp chứng chỉ đồng bộ bằng tác vụ bất đồng bộ, và bổ sung trạng thái `REVOKED`. Đội Gateway triển khai thay đổi định tuyến, đội Identity điều chỉnh scope, trong khi đối tác LMS vẫn sử dụng SDK cũ. Sau đợt deploy, mỗi nhóm đều thấy phần việc của mình đã xong nhưng người học không lấy được chứng chỉ.

Câu hỏi cốt lõi không chỉ là “Ai đã sửa endpoint?” mà là:

- **Ai chịu trách nhiệm cuối cùng cho hợp đồng mà consumer sử dụng?**
- **Ai có thẩm quyền quyết định ý nghĩa dữ liệu và hành vi nghiệp vụ?**
- **Nhóm nào phải được tham vấn hoặc thông báo trước khi thay đổi?**
- **Ai xác nhận không có breaking change, ai cho phép rollout và ai xử lý sự cố xuyên hệ thống?**
- **Khi provider và consumer có lịch phát hành khác nhau, họ phối hợp migration thế nào?**

API là **hợp đồng giao tiếp lâu dài giữa các hệ thống**, không phải quyền sở hữu riêng của một file OpenAPI hay một gateway route. Thiết kế ranh giới API cần một mô hình **quyền quyết định, trách nhiệm vận hành, bằng chứng tương thích và cơ chế trao đổi thay đổi**.

Bài học thuộc `INTEGRATION_API_FUNDAMENTALS`: xây nền tảng thiết kế API như hợp đồng giao tiếp từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng, khả năng tương thích và nhu cầu tích hợp. Nội dung tập trung vào **quyền sở hữu và phối hợp**; các ví dụ security, retries, caching hay event được dùng để làm rõ trách nhiệm giao diện chứ không thay thế chuyên đề riêng.

**Quy ước:** tên miền `example.test`, đơn vị, nhân vật vai trò, ID, thời hạn và payload đều là ví dụ giả định. Không suy rằng tổ chức cụ thể nào đang sử dụng mô hình này.

Sau bài học, bạn có thể:

1. Phân biệt **API contract owner**, **domain/data owner**, **provider runtime owner**, **consumer owner**, **platform/gateway owner** và **security/on-call authority**.
2. Đề xuất **một đầu mối chịu trách nhiệm cuối cùng (DRI)** cho mỗi hợp đồng/phiên bản và bảng RACI cho những quyết định liên nhóm.
3. Thiết kế **contract inventory** gắn endpoint, version, source of truth, consumers, chủ sở hữu, SLO, chính sách data/privacy và vòng đời.
4. Xây quy trình **RFC/ADR → impact analysis → contract review → tests → rollout → communication → retirement**.
5. Đánh giá request/response compatibility, semantic changes, security, idempotency, async, errors và dữ liệu xuyên hệ thống.
6. Phân biệt **hợp đồng công bố** với implementation, OpenAPI, SDK, gateway và cấu trúc database nội bộ.
7. Sắp xếp **consumer-driven testing**, release gates, migration và deprecation khi provider và consumer nâng cấp không đồng thời.
8. Quy định ownership cho incident, request ID/trace, version telemetry, rate limit và các lỗi xuyên dịch vụ.
9. Viết một bản ghi quyết định/đề xuất thay đổi có thể kiểm chứng và bộ tiêu chí Given–When–Then.

## 1. “Quyền sở hữu hợp đồng” là gì?

Trong một hệ sinh thái tích hợp, **contract owner** là người/nhóm có trách nhiệm cuối cùng bảo đảm giao diện công bố duy trì đúng cam kết trong suốt vòng đời:

- Định nghĩa URI, method, headers, request/response schema, HTTP status và error contract;
- Làm rõ ngữ nghĩa dữ liệu, side effects, thời điểm hoàn tất và quyền truy cập;
- Quyết định chiến lược versioning/compatibility trong khuôn khổ quản trị;
- Duy trì OpenAPI/reference docs, examples, SDK guidance và changelog;
- Tổ chức review các thay đổi ảnh hưởng consumer, ghi quyết định và kế hoạch migration;
- Phối hợp vận hành, SLO, support và deprecation/sunset.

**Contract owner không nhất thiết tự viết mọi dòng code**. Một đội gateway có thể triển khai route, một đội domain sở hữu dữ liệu và một đội SDK bảo trì thư viện client. Contract owner chịu trách nhiệm **đảm bảo mọi phần thực thi khớp một hợp đồng đã thống nhất**, không tự động sở hữu tất cả các đội.

### 1.1. Ownership khác “được phép sửa file”

Một developer có quyền sửa `openapi.yaml` trong repository không có nghĩa có quyền tự ý xóa field công khai. Một team vận hành gateway có quyền sửa routing không có nghĩa có quyền đổi mặc định API version cho đối tác. Cần phân biệt:
- **Technical edit access**: ai có thể sửa code/spec/config?
- **Decision authority**: ai có quyền phê duyệt thay đổi contract?
- **Accountability**: ai chịu trách nhiệm nếu consumer hợp lệ bị phá?
- **Consultation**: ai cần cung cấp bằng chứng/đồng thuận chuyên môn?
- **Operational execution**: ai triển khai, giám sát, khắc phục khi thay đổi thất bại?

Không gộp năm điều này vào chữ “owner” mơ hồ.

## 2. Bốn ranh giới có thể có bốn chủ sở hữu

Giả sử một API trả thông tin chứng chỉ:

```http
GET /v1/certificates/cert_demo_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cert-demo-repr-12"
X-Request-Id: req_demo_8245

{
  "certificateId": "cert_demo_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

Một đường đi có thể là:

```mermaid
flowchart LR
    LMS[Đối tác LMS / Consumer] --> GW[Gateway / Edge]
    GW --> API[Certificate API / Contract Adapter]
    API --> DOMAIN[Certificate Domain Service]
    DOMAIN --> DB[(Certificate System of Record)]
    API --> AUTH[Identity / Authorization Policy]
    API --> OBS[Observability / Support]
```

- **Đội Certificate Domain** quyết định ý nghĩa `ISSUED`, `REVOKED`, thời gian cấp, chính sách thu hồi và nguồn dữ liệu có thẩm quyền.
- **Đội Certificate API** chịu trách nhiệm hợp đồng công khai v1/v2 và mapping sang domain model.
- **Đội Identity** định nghĩa/thi hành chuẩn xác thực và quy tắc cấp quyền liên quan; kiểm quyền trên certificate vẫn phải được thực thi tại ranh giới dữ liệu.
- **Đội Platform/Gateway** sở hữu cơ chế TLS, route, header forwarding, giới hạn truy cập chung, cấu hình proxy và độ tin cậy lớp edge theo trách nhiệm được giao.
- **Đội LMS** sở hữu client workflow, cách giữ token, xử lý 200/202/errors, nâng SDK và kiểm thử integration.
- **SRE/on-call** sở hữu phần runbook, giám sát và xử lý sự cố theo phân công vận hành.

**Một resource nghiệp vụ có thể có nhiều hệ thống sử dụng, nhưng ý nghĩa của dữ liệu không nên thay đổi tùy nhóm đang đọc.** Khi có khác biệt cần thiết, diễn đạt nó thành hợp đồng phiên bản hoặc representation riêng, không tạo các định nghĩa ngầm mâu thuẫn.

## 3. Tách data ownership khỏi API contract ownership

| Câu hỏi | Đơn vị thường quyết định | Ví dụ Certificate API |
| --- | --- | --- |
| Khi nào chứng chỉ có trạng thái ISSUED? | **Domain owner** | Sau khi đủ điều kiện và bản ghi cấp đã commit. |
| Có thể thu hồi chứng chỉ? Quy tắc nào? | **Domain/product authority** | Khi có quyết định thu hồi hợp lệ. |
| Endpoint biểu diễn trạng thái ra JSON thế nào? | **API contract owner**, tham vấn domain. | `status: ISSUED | REVOKED`, field semantics. |
| Khi nào GET trả 200/404/403? | **Contract owner** cùng security/domain. | Có resource, quyền, policy che tồn tại. |
| Quota được tính theo client/tenant nào? | **API product/platform policy owner**. | Quota calls/tháng và RPS. |
| Gateway route v1 và v2 đến đâu? | **Gateway owner**, theo quyết định contract. | `/v1/*`, `/v2/*`. |
| Client nào còn dùng v1? | **Registry/operations owner** cùng consumer owners. | Last seen và migration status. |
| Ai được đọc chứng chỉ? | **Security/data policy owner** và resource authorization implementation. | Object/tenant permissions. |
| Ai sửa app LMS khi response thay đổi? | **Consumer owner**. | SDK và workflow của đối tác. |

**Nguồn sự thật của dữ liệu** (system of record) và **nguồn sự thật của hợp đồng công bố** (published contract artifact) khác nhau. Chúng phải nhất quán nhưng không phải một tệp hay một nhóm.

### 3.1. Một lỗi thường gặp: “database có field mới nên API đổi theo”

Giả sử database đổi `issued_time` thành `issued_at_utc`. Nếu API v1 đã hứa `issuedAt` dạng ISO 8601, việc đổi tên cột **không cho phép** tự đổi public field hoặc kiểu response. Contract adapter có thể tiếp tục trả representation v1 dù storage thay đổi. Phải đánh giá cả khả năng đọc dữ liệu cũ khi rollback.

### 3.2. “Bên gọi sở hữu việc dùng API” không có nghĩa tự quyết contract

Đối tác LMS có thể đề nghị thêm field `learnerEmail`, nhưng việc tiết lộ PII này phải được domain/data/privacy authority đánh giá. Consumer không có quyền yêu cầu server bỏ kiểm quyền chỉ vì tích hợp khó hơn. Ngược lại, provider không nên đổi field mà không xét consumer hợp lệ đang phụ thuộc.

## 4. Chọn ranh giới sở hữu cho một API product

Một API có thể được chia theo:
- **Bounded context/domain**: Certificate, Enrollment, Payment;
- **Public product/capability**: Certificates API dành cho LMS/đối tác;
- **Consumer audience**: nội bộ, partner B2B, public developer;
- **Phiên bản**: v1/v2 hỗ trợ song song;
- **Kênh giao tiếp**: REST, events/webhooks, batch exports;
- **Region/tenant policy**: data residency và quyền cấp phép.

Đề xuất hợp lý là có **một accountable contract owner cho mỗi bề mặt hợp đồng công bố** và thể hiện sự phụ thuộc với các team liên quan. Nếu có hai API khác nhau cung cấp cùng dữ liệu, cần một **semantic authority** thống nhất để tránh định nghĩa `ISSUED` khác nhau.

### 4.1. Không chia ownership theo URL prefix một cách máy móc

Gateway có thể route `/certificates/*` tới một đội, nhưng operation `POST /certificates/{id}/refund` (nếu tồn tại) thuộc quyết định nghiệp vụ khác. Ownership nên dựa trên **capability và contract**, có khả năng chuyển/escalate, không chỉ trên pathname.

### 4.2. Shared library không phải shared accountability

Một nhóm tạo thư viện HTTP/error chung chỉ sở hữu **framework và conventions**. Đội phát hành API vẫn phải xác nhận error code, side effect và quyền cho operation của mình. Không dùng câu “thư viện chung sinh lỗi nên không phải team tôi” khi consumer bị ảnh hưởng.

## 5. RACI giúp phân việc nhưng không thay quyết định thực tế

RACI:
- **R — Responsible:** trực tiếp thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng về quyết định/kết quả; thường nên có **một A cho mỗi quyết định cụ thể**.
- **C — Consulted:** phải được tham vấn trước khi quyết định.
- **I — Informed:** được thông tin đúng thời điểm.

Một bảng **đề xuất** cho API chứng chỉ:

| Quyết định/công việc | API Owner | Domain Owner | LMS Owner | Gateway/Platform | Security/Privacy | SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Định nghĩa public schema/HTTP contract | **A/R** | C | C | C | C | I |
| Quyết định semantics `ISSUED/REVOKED` | R | **A** | C | I | C | I |
| Quy tắc object/tenant permissions | R | C | I | C | **A** | I |
| Cấu hình edge routing/version headers | C | I | I | **A/R** | C | C |
| Consumer SDK và migration trong LMS | C | I | **A/R** | I | C | I |
| Compatibility release gate và contract docs | **A/R** | C | C | C | C | C |
| Vận hành hệ thống edge | C | I | I | **A/R** | C | C |
| Rollout API public, go/no-go | **A** | C | C | R | C | R |
| Xử lý incident theo service đang lỗi | C | C | I | C | C | **A/R** |

Bảng mẫu không phải cấu trúc tổ chức bắt buộc. Với một policy an ninh, Security có thể có quyền **chặn release** dù API owner là người chịu trách nhiệm phát hành; quyền chặn này phải được thể hiện trong governance. Khi incident thuộc riêng gateway hoặc một domain, A của việc khắc phục cụ thể có thể khác so với dòng quản trị release tổng thể.

### 5.1. Dấu hiệu RACI vô dụng

- Mỗi quyết định có ba người A và không ai chốt.
- “Tất cả nhóm đều C” nhưng không có thời hạn review.
- Người cần phê duyệt chỉ được đưa vào cuối ngày deploy.
- Team phụ thuộc không có quyền báo incompatibility.
- Không có escalation khi C và A bất đồng.
- Bảng đã cũ khi on-call, repo hoặc tổ chức thay đổi.

**Có RACI nhưng không có lịch review, evidence và escalation thì vẫn thiếu cơ chế phối hợp.**

## 6. DRI và các điểm phê duyệt cần được công bố

**Directly Responsible Individual (DRI)** là đầu mối trực tiếp theo dõi một outcome, đẩy các bên đến quyết định, xử lý blockers và chịu trách nhiệm đưa ra trạng thái chính xác. Có thể là một người hoặc vai trò/nhóm với cơ chế thay ca rõ ràng.

Với `Certificate API v1/v2`:
- Contract DRI: owner của bề mặt API, duy trì spec/compatibility policy.
- Migration DRI: người theo dõi consumer cohort, deadline, SDK và communication.
- Runtime/on-call DRI: người phản ứng khi API lỗi hoặc sai contract.
- Domain policy authority: quyết định ý nghĩa nghiệp vụ và dữ liệu.
- Security/privacy approver: phê duyệt các thay đổi về scope, PII, tenant isolation.

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ. Quan trọng là **không có trách nhiệm nào bị bỏ trống và người nhận escalation được biết trước**.

### 6.1. Owner đổi người không được làm hợp đồng “mồ côi”

Owner registry cần:
- Tên team/role có thể duy trì, không chỉ cá nhân;
- Người trực hiện tại hoặc escalation path;
- Repo/spec/version hiện hành;
- Consumer list và thời hạn hỗ trợ;
- On-call rota/runbook;
- Người nhận nhiệm vụ khi team tái tổ chức;
- Lịch rà soát ownership.

Không để endpoint production không có owner vì nhân sự chuyển nhóm.

## 7. Contract inventory là bản đồ hệ sinh thái tích hợp

Mỗi hợp đồng nên có một record có thể truy vấn, ví dụ:

```yaml
# Metadata giả định; không chứa credential thật.
api_contract:
  id: learning-certificates-public
  name: Certificates API
  audience: external-partners
  domain: certificate
  accountable_owner: api-certificate-team
  domain_authority: certificate-domain-team
  security_authority: platform-security
  operational_owner: api-sre
  current_versions:
    - version: v1
      lifecycle: deprecated
      spec_ref: registry/certificates-v1-released
    - version: v2
      lifecycle: supported
      spec_ref: registry/certificates-v2-released
  integration_modes:
    - rest
    - webhook
  business_success_signal: certificate-status-terminal
  compatibility_policy: major-version-for-breaking-changes
  documented_slo: per-contract
  escalation_route: incident-runbook
  consumer_registry: authorized-client-inventory
```

Không nhất thiết mọi trường đều là YAML file: registry/service catalog có thể phù hợp hơn. Quan trọng là **đường dẫn đến bằng chứng và trách nhiệm rõ**, không một bảng đẹp nhưng không ai cập nhật.

### 7.1. Contract inventory không được chứa secrets

Client registration ID, app owner hoặc tenant scope có thể được ghi theo quyền, nhưng **không lưu client secret, access token, private key, raw Authorization header hay PII người học** trong catalog. Nếu có liên kết tới kho bí mật, áp ACL và audit, không sao chép secret ra bảng chung.

### 7.2. Gắn consumer registry với tính năng thực dùng

Một API có thể có 40 consumer đăng ký, 15 consumer dùng operation cấp chứng chỉ và 10 consumer chỉ GET catalog. Khi đề nghị thay `POST /certificate-requests`, cần biết **consumer nào dùng operation đó**, không chỉ tổng client registration.

## 8. “Source of truth” của hợp đồng được chọn ra sao?

Một quy trình bền vững xác định rõ:
1. Nơi lưu **contract đang được đề xuất** (OpenAPI/AsyncAPI/contract documentation nếu dùng).
2. Bản **đã phát hành có version và hash**, được consumer tham chiếu.
3. Cách đồng bộ spec với runtime implementation.
4. Đường tạo SDK/client và examples.
5. Cách xác minh contract drift.
6. Người có quyền review/approve.
7. Chính sách cập nhật docs/changelog khi release.
8. Nơi consumer tìm được đúng hợp đồng cho môi trường và version của họ.

### 8.1. Code-first hay design-first đều cần vòng kiểm

- **Design-first:** cập nhật spec và review trước khi viết code, sau đó test runtime khớp spec.
- **Code-first:** phát sinh spec từ code có thể giảm drift ở mặt cấu trúc, nhưng không tự giải thích semantics/compatibility/consumer impact.

**Không có tooling nào thay được trách nhiệm giải thích ý nghĩa nghiệp vụ và duy trì backward compatibility.**

### 8.2. Contract không chỉ là OpenAPI

OpenAPI thường mô tả tốt path, method, parameters, schemas và security schemes, nhưng hợp đồng còn bao gồm:
- Ngữ nghĩa field, đơn vị đo, timezone, tính bất biến;
- Trạng thái nghiệp vụ và mốc hoàn tất;
- Lịch retry/idempotency, consistency, read-after-write;
- Thứ tự event/webhook, delivery semantics;
- Quota, rate limits, timeout/SLO;
- Deprecation/sunset và kênh hỗ trợ.

Nếu thông tin chưa thể biểu diễn rõ trong schema, cần tài liệu hướng dẫn và tests đi kèm.

## 9. Bản baseline phải là hợp đồng đã phát hành

Một lỗi governance là so file OpenAPI mới với nhánh `main`, trong khi production đang chạy bản khác. Baseline cần là **contract version đang được hỗ trợ**, được pin bằng release/hash.

Ví dụ một change request nên ghi:
- `contract: Certificates API v1`;
- `baseline: registry/certificates-v1@release-1.18.0`;
- `candidate: build/feature-cert-async-2`;
- `API version selector: URL /v1`;
- `target environment: sandbox/staging/production`;
- `affected operations: GET certificate; POST certificate request`;
- `consumer cohorts: LMS partner, mobile client, audit export`.

Không sửa baseline để né breaking findings. Nếu production runtime đã drift khỏi spec, phải ghi lại và xử lý drift trước khi tuyên bố an toàn.

## 10. Ai có quyền yêu cầu thay đổi, ai có quyền phát hành?

**Bất kỳ consumer được hỗ trợ** có thể gửi feature request hoặc incompatibility report qua kênh được công bố. Domain authority, platform/security hoặc SRE cũng có thể yêu cầu thay đổi vì dữ liệu, hạ tầng hoặc an toàn.

Nhưng trình tự quyết định thường là:
- **Proposer** mô tả nhu cầu và bằng chứng.
- **Contract DRI** chủ trì impact analysis, tham vấn các bên.
- **Domain authority** chốt semantics nguồn dữ liệu.
- **Security/privacy** chốt ràng buộc bảo vệ và quyền chặn theo policy.
- **Consumer representatives** xác nhận tác động/khả năng nâng cấp.
- **Gateway/SRE** đánh giá rollout, tính sẵn sàng và rollback.
- **Release accountable owner** đưa ra go/no-go sau các gates bắt buộc.

**Không đồng nghĩa mọi consumer có quyền phủ quyết vô thời hạn**. Governance phải định nghĩa thời hạn hỗ trợ, quy trình ngoại lệ và chính sách sửa lỗi bảo mật khẩn cấp.

## 11. Một thay đổi API bắt đầu bằng problem statement

Đừng mở RFC bằng “đổi `certificateId` thành `id` cho sạch” nếu chưa nêu vấn đề:
- Khách hàng cần khả năng mới gì?
- Workflow hiện tại không đáp ứng tại đâu?
- Có thể giải quyết **tương thích trong version hiện tại** không?
- Có yêu cầu pháp lý/security không?
- Có cách cải thiện representation nhưng giữ alias cũ không?
- Consumer nào thực sự bị ảnh hưởng?
- Có đo lường/mức chấp nhận thành công không?

Ví dụ problem statement tốt:

> Đối tác cần phân biệt chứng chỉ đang soạn, đã phát hành và đã thu hồi để không hiển thị chứng chỉ không còn hiệu lực. Trường `issued` boolean ở v1 không mô tả đủ trạng thái. Đề xuất công bố `status` ở v2, giữ v1 trong khoảng hỗ trợ đã cam kết; xác minh những hành trình cấp và tra cứu chứng chỉ của consumer hiện hữu.

### 11.1. Không biến một thay đổi storage thành public API breaking change

Nếu mục tiêu chỉ là nâng database hay chia service, không có lý do mặc định ép consumer đổi request/response. Contract adapter có thể giữ surface ổn định.

## 12. Bản đề xuất thay đổi (RFC) cần đủ để nhóm khác quyết định

Mẫu tối thiểu:

```yaml
# Ví dụ nội dung RFC; chưa phải quyết định phê duyệt.
change_request:
  id: RFC-CERT-042
  contract: learning-certificates-public
  owner: api-certificate-team
  motivation: support-revoked-status
  baseline: certificates-v1-released
  candidate_contract: certificates-v2-proposal
  affected:
    operations:
      - GET /certificates/{certificateId}
      - POST /certificate-requests
    representations:
      - Certificate
      - CertificateRequestOperation
    security_scopes:
      - certificates:read
      - certificates:issue
  consumers:
    - lms-partner-cohort
    - portal-client-cohort
    - audit-export-cohort
  compatibility:
    request: requires-review
    response: breaking-for-v1
    behavior: async-lifecycle-review
  migration:
    strategy: parallel-v1-v2
    verification: consumer-contract-tests-and-business-reconciliation
  dependencies:
    - certificate-domain
    - gateway-platform
    - identity-security
    - api-sre
  approvals:
    contract_owner: pending
    domain_authority: pending
    security: pending
    operations: pending
  fallback: preserve-v1-routes-and-business-semantics
```

**Đây là dữ liệu giả lập**, các giá trị `pending` là nhắc rằng **chưa được phê duyệt**. Không coi RFC được merge là release đã an toàn nếu còn open findings.

### 12.1. Những câu hỏi RFC cần trả lời

- Version hiện tại có cam kết support tới khi nào?
- Request từng hợp lệ có còn hợp lệ?
- Response cũ có giữ field, type, nullability và semantics?
- Có ảnh hưởng SDK, integration tests, webhook hoặc batch export?
- Các scope/tenant permissions có đổi?
- Có thay đổi 201 ↔ 202, lỗi, idempotency hay consistency?
- SLO/quotas/rate limits/caching có đổi?
- Kế hoạch cho client offline/ít hoạt động?
- Có contract tests, canary, rollback và owner ký xác nhận?

## 13. ADR lưu quyết định, không chỉ lưu tranh luận

**Architecture Decision Record (ADR)** ghi:
- **Bối cảnh** và lựa chọn đã cân nhắc;
- **Quyết định** và người có thẩm quyền;
- **Lý do** cùng trade-offs;
- **Hậu quả** về compatibility, vận hành, security;
- **Các giả định cần xác minh**;
- **Ngày/phiên bản**, trạng thái đề xuất/accepted/superseded;
- **Kế hoạch migration** và trigger xem xét lại.

RFC là tài liệu đề xuất/đánh giá thay đổi; ADR là bản ghi quyết định thiết kế đã được chấp thuận theo governance. Một tổ chức có thể gộp hai hình thức nhưng phải rõ **ai quyết định điều gì**.

### 13.1. ADR ví dụ

```markdown
# ADR-017 — Version major trong URL cho Certificates API

Status: Accepted for v2 design; rollout separately gated.
Owners: Certificate API Team.
Consulted: LMS, Gateway, Security, SRE.

Decision:
- Giữ /v1/certificates/{id} trong thời hạn hỗ trợ.
- Công bố /v2/certificates/{id} cho representation có status REVOKED.
- Chỉ thay đổi contract v1 qua các thay đổi đã chứng minh tương thích.

Consequences:
- Gateway phải phục vụ song song hai route family.
- API adapters duy trì schema v1/v2 trên cùng canonical certificate.
- SDK/documentation phải có ví dụ theo version.
- Usage telemetry phải phân biệt v1 và v2.

Open items:
- Xác minh mapping REVOKED tới client v1.
- Kiểm 202 operation và dedup qua hai version.
- Phê duyệt security/privacy trước rollout.
```

Một ADR **được chấp nhận** không làm các contract tests chạy thành công; nó xác định quyết định thiết kế để các bước thực thi, kiểm thử và phát hành tuân theo.

## 14. Quy trình thay đổi hợp đồng xuyên nhóm có các cổng quyết định

Một luồng thay đổi hợp đồng nên tách rõ **đề xuất, quyết định thiết kế, triển khai, kiểm thử và phát hành**.

```mermaid
flowchart TD
    A[Consumer / Domain / Platform đề xuất thay đổi] --> B[Contract DRI tiếp nhận và gán RFC]
    B --> C[Pin baseline và tìm consumer bị ảnh hưởng]
    C --> D[Đánh giá schema, behavior, auth, ops, data]
    D --> E{Thay đổi tương thích?}
    E -->|Có| F[Review OpenAPI / domain / security]
    E -->|Breaking hoặc Unknown| G[Thiết kế v2 / adapter / migration]
    G --> F
    F --> H[ADR / Approval có trách nhiệm]
    H --> I[Implement + provider & consumer contracts]
    I --> J[Gateway, E2E, security, reliability checks]
    J --> K{Release gates đạt?}
    K -->|Không| R[Chặn release, sửa/điều tra]
    R --> I
    K -->|Có| L[Canary theo nhóm consumer]
    L --> M[Theo dõi KPI, rollback nếu vượt ngưỡng]
    M --> N[Thông báo release và cập nhật registry]
    N --> O[Đối soát migration và sunset theo policy]
```

Các mốc cần có người chịu trách nhiệm:
- **Intake:** Contract DRI xác nhận phạm vi, priority, expected outcome.
- **Impact analysis:** Domain/API/consumer/platform/security đánh giá rủi ro theo chức năng.
- **Decision:** Owner ghi rõ compatible hay breaking, chọn version/migration.
- **Implementation:** Đội thực thi tạo code, OpenAPI, tests và docs.
- **Release approval:** Không có blocking finding chưa giải quyết, release window và contingency sẵn.
- **Post-release:** Monitor, đối soát business outcome, cập nhật consumer inventory và lịch nghỉ version cũ.

### 14.1. “Đã review” phải có dấu vết

Một thread chat “mọi người thấy ổn” chưa đủ khi thay đổi ảnh hưởng nhiều đối tác. Ghi:
- Phiên bản RFC/ADR được duyệt;
- Những người/nhóm đã phản hồi;
- Các câu hỏi và quyết định còn mở;
- Những test/evidence được viện dẫn;
- Ngày dự kiến release và support window;
- Ai chịu trách nhiệm bước kế tiếp.

Không yêu cầu mọi quyết định nhỏ phải họp dài: thay đổi additive có chính sách rõ có thể được **pre-approved bằng rules và automated checks**, trong khi breaking/security/privacy changes cần review cụ thể.

## 15. Phân tích tương thích theo cả hai chiều giao tiếp

Với endpoint hiện có, câu hỏi đầu tiên là **consumer cũ có tiếp tục hoạt động mà không đổi code/config không?**

- **Request-side:** input cũ từng hợp lệ có còn được provider chấp nhận và thực hiện đúng ngữ nghĩa?
- **Response-side:** client cũ có còn parse, kiểm status và xử lý trường hợp hợp lệ được trả?
- **Behavior-side:** side effects, trạng thái nghiệp vụ, defaults, retries, polling và consistency có giữ như đã cam kết?
- **Security-side:** chính sách quyền và cô lập dữ liệu vẫn đúng, không tạo đường bypass qua version cũ?
- **Operational-side:** quotas, latency/availability promises, support/error contract có thay đổi khiến client ngừng hoạt động?

### 15.1. Ma trận đánh giá nhanh

| Thay đổi | Rủi ro | Ai phải tham gia |
| --- | --- | --- |
| Thêm endpoint mới độc lập | Thường tương thích với client cũ. | API owner, domain, security theo policy. |
| Thêm response field optional | Thường ổn với tolerant clients; strict parser có thể fail. | Provider + SDK/consumer owners. |
| Bỏ field response bắt buộc | **Breaking** cho consumer phụ thuộc field. | API owner, affected consumers. |
| Thêm enum response `REVOKED` | **Có thể breaking** với exhaustive switch. | Domain semantics + consumer tests. |
| Tăng required request fields | **Breaking** với request cũ bỏ field. | Provider + consumer owners. |
| Siết validation/đổi defaults | Có thể breaking mà schema không cho thấy hết. | Domain + consumer. |
| Đổi `201` thành `202` | Thường breaking về mốc hoàn tất. | API + consumer + job/ops owners. |
| Đổi `403`/`404` visibility | Có thể ảnh hưởng bảo mật và retry. | Security/privacy + API + consumers. |
| Thay `Accept`/`Content-Type` | Content negotiation có thể fail `406`/`415`. | API + gateway + SDK owners. |
| Đổi quota hay timeout | Operational compatibility risk. | API product + SRE/platform + consumers. |
| Thay resource ID hoặc URI | Links, storage mapping và client config ảnh hưởng. | Domain + API + consumers. |
| Sửa lỗ hổng tenant isolation | Có thể làm client lạm quyền cũ nhận `403`; vẫn phải sửa. | Security authority và owners chịu tác động. |

### 15.2. Không dùng “JSON vẫn hợp lệ” như bằng chứng tương thích

Ví dụ v1 trả:

```json
{
  "certificateId": "cert_demo_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

V2 trả:

```json
{
  "id": "cert_demo_8245",
  "status": "REVOKED",
  "issuedAt": 1795766400000
}
```

Dù cả hai đều là JSON hợp lệ, các thay đổi tên field, enum và kiểu timestamp có thể phá SDK cũ. Đổi đơn vị đo từ giây sang mili-giây **mà vẫn giữ integer** còn nguy hiểm vì client parse được nhưng hiểu sai.

### 15.3. Phân loại findings

Nên dùng:
- **Compatible:** có bằng chứng thỏa cam kết hiện tại.
- **Potentially breaking:** phụ thuộc parser/consumer/behavior, cần test hoặc thỏa thuận.
- **Breaking:** vi phạm hợp đồng đang được hỗ trợ.
- **Unknown:** chưa đủ dữ liệu, **không được tự xem là compatible**.

Severity và compatibility là hai khái niệm khác nhau: breaking với ít consumer vẫn là breaking; mức độ ảnh hưởng chỉ hỗ trợ quyết định migration/phê duyệt.

## 16. Đồ thị phụ thuộc giúp tìm đúng các nhóm cần tham vấn

Một public operation có thể đi qua nhiều hệ thống:

```mermaid
flowchart LR
    LMS[LMS Consumer] --> API[Public Certificate API]
    MOBILE[Mobile Consumer] --> API
    API --> AUTH[Identity & Authorization]
    API --> CERT[Certificate Domain]
    CERT --> ENROLL[Enrollment Data]
    CERT --> SIGN[Signing Provider]
    CERT --> BUS[Outbox / Event Bus]
    BUS --> SEARCH[Search Projection]
    BUS --> WEBHOOK[Webhook Delivery]
    API --> GW[Gateway & Quota]
    API --> SRE[Traces / Alerts / SLO]
```

Nếu thay **trạng thái chứng chỉ**, cần xem:
- Contract GET v1/v2 và SDK;
- Danh sách tìm kiếm eventual; 
- Webhook `certificate.revoked` hoặc `certificate.issued`;
- Hệ thống xác minh chữ ký;
- Tính đúng đắn của Enrollment dữ liệu nguồn;
- Thời điểm read-after-write và cách đối soát;
- Auth cho từng tenant;
- Thời gian xử lý, retries và idempotency.

### 16.1. Dependency map cần cả runtime lẫn contract edges

Đồ thị service call có thể chỉ thấy Certificate API gọi Identity và Database. Nó có thể **không thấy đối tác batch** chỉ chạy mỗi quý hoặc SDK offline. Vì vậy kết hợp:
- Service catalog/dependency graph;
- API client registration inventory;
- Resolved API version usage;
- Đăng ký webhooks và event consumers;
- Documentation/SDK users;
- Business process owner xác nhận.

**Không nhìn thấy traffic vài ngày không có nghĩa đã hết phụ thuộc**.

## 17. Phân quyền phê duyệt thay đổi nghiệp vụ khác thay đổi kỹ thuật

Một thay đổi như “cho phép certificate REVOKED” có ít nhất ba tầng:
1. **Domain authority:** Khi nào được thu hồi và có thể khôi phục không?
2. **Public contract owner:** Khách hàng thấy trạng thái mới, error/transition nào?
3. **Consumer owners:** UI/SDK/đối soát sẽ xử lý revoked ra sao?

Tương tự, đổi sang queue để cải thiện hiệu năng không tự cho phép đổi `201 Created` sang `202 Accepted` trong cùng contract. **Thời điểm nghiệp vụ hoàn tất là một phần của hợp đồng**, dù implementation nằm trong một nhóm khác.

### 17.1. Ai chịu trách nhiệm khi nhóm bất đồng?

Ví dụ:
- Domain muốn đánh dấu chứng chỉ `REVOKED` ngay.
- LMS muốn giữ boolean `issued=true` như cũ.
- Security yêu cầu không hiển thị chứng chỉ đã bị thu hồi như còn hợp lệ.
- API owner cần chọn contract an toàn.

Một quyết định có căn cứ có thể là:
- Giữ v1 trong phạm vi ngữ nghĩa vẫn an toàn, hoặc trả hành vi đã công bố cho trạng thái không thể biểu diễn;
- Tạo v2 với enum rõ ràng;
- Cập nhật SDK/migration guidance;
- Không ép `REVOKED` thành `issued=true` nếu dẫn tới hiển thị chứng chỉ mất hiệu lực.

Khi an toàn/nghĩa vụ pháp lý mâu thuẫn với backwards compatibility, **không kéo dài hành vi không an toàn**. Cần quy trình thay đổi khẩn và kế hoạch hỗ trợ người dùng hợp lệ.

## 18. OpenAPI mô tả surface, nhưng ai duyệt semantics?

Một ví dụ OpenAPI 3.1 rút gọn cho v2:

```yaml
openapi: 3.1.0
info:
  title: Learning Certificates API
  version: 2.0.0
servers:
  - url: https://sandbox.api.example.test
paths:
  /v2/certificates/{certificateId}:
    get:
      operationId: getCertificateV2
      summary: Đọc chứng chỉ theo contract v2
      security:
        - OAuth2:
            - certificates:read
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Certificate representation v2
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/CertificateV2"
        "401":
          description: Chưa xác thực hợp lệ
        "403":
          description: Không đủ quyền
        "404":
          description: Không tìm thấy hoặc không thể tiết lộ resource
components:
  securitySchemes:
    OAuth2:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://sandbox.auth.example.test/oauth2/token
          scopes:
            certificates:read: Đọc chứng chỉ trong phạm vi được cấp
  schemas:
    CertificateV2:
      type: object
      required:
        - id
        - status
      properties:
        id:
          type: string
        status:
          type: string
          enum:
            - DRAFT
            - ISSUED
            - REVOKED
        issuedAt:
          type:
            - string
            - "null"
          format: date-time
        revocationReason:
          type:
            - string
            - "null"
          description: Phải tuân chính sách dữ liệu và quyền khi trả.
```

Đây là **spec minh họa**, không đầy đủ một API production. Cần quyết định thêm:
- `revocationReason` có được cho đối tác xem không? Có thể là PII/nội bộ.
- `issuedAt` null khi nào?
- `REVOKED` có thể được truy vấn bằng quyền cũ không?
- GET có read-after-write guarantee hay eventual?
- Status 403/404 có làm lộ việc chứng chỉ tồn tại không?
- Error code/request ID, caching/ETag và SLO là gì?

**OpenAPI có thể ràng buộc schema nhưng không tự quyết những câu hỏi domain/security**. Review phải có người sở hữu semantics và privacy.

### 18.1. `info.version` không tự tạo API version

`info.version: 2.0.0` là version của tài liệu; lựa chọn API major có thể nằm trong URL `/v2`, header hoặc media type theo chiến lược đã công bố. API owner phải bảo đảm SDK, gateway và docs **giải thích thống nhất** cách chọn version.

## 19. Contract tests: ai viết, ai chạy, ai sửa khi thất bại?

Một chương trình kiểm thử nhiều đội có thể chia:

| Loại kiểm thử | Owner chính | Bằng chứng |
| --- | --- | --- |
| **OpenAPI validation/lint** | API owner/tooling platform | Spec có cấu trúc đúng và theo conventions. |
| **Static compatibility diff** | API owner / CI platform | Khác biệt so với deployed baseline. |
| **Provider contract tests** | API provider | Runtime trả đúng schema/status/headers/behavior. |
| **Consumer-driven contracts (CDC)** | Consumer xuất kỳ vọng, provider xác minh | Những interaction đã đăng ký vẫn thỏa. |
| **SDK compatibility tests** | SDK/consumer owners | Client cũ parse/call đúng. |
| **Security/tenant isolation** | API + security, runtime owners | Không có đường bypass/PII leak. |
| **Gateway/E2E integration** | API, platform, SRE, consumers | Routing/auth/cache/queue cùng hoạt động. |
| **Canary telemetry** | SRE + API owner + client owners | Không tăng lỗi hoặc sai business outcome. |

### 19.1. Provider tests không thay consumer tests

Provider có thể validate body theo schema v2 và pass. Nhưng một SDK v1 vẫn đọc `certificateId` hoặc có `switch` chỉ xử lý DRAFT/ISSUED. CDC của consumer giúp phát hiện **những giả định đang được sử dụng**.

### 19.2. CDC không đại diện tất cả consumer

Những đối tác không xuất bản contract, client offline hay batch hiếm gọi có thể không được CDC bao phủ. Contract DRI cần ghi **coverage gap** và kết hợp version telemetry, SDK inventory, owner outreach. “CDC pass” là bằng chứng giới hạn theo test đã khai báo, **không phải bảo đảm mọi client tồn tại đều an toàn**.

### 19.3. Một consumer expectation

```gherkin
Feature: LMS đọc chứng chỉ theo v1
  Scenario: Certificate issued giữ field đã công bố
    Given có certificate ISSUED thuộc tenant đã cấp quyền
    And LMS sử dụng contract /v1
    When LMS GET /v1/certificates/{certificateId}
    Then server trả 200
    And body.certificateId là string không rỗng
    And body.status là ISSUED
    And body.issuedAt là ISO 8601 string
```

Khi team Certificate muốn bỏ `certificateId` trong v1, test này sẽ báo xung đột. API owner có trách nhiệm quyết định **giữ field v1, chuyển sang v2 hoặc đưa ra migration có chấp thuận**, không buộc consumer âm thầm thay parser.

## 20. CI release gate là hợp đồng phối hợp kỹ thuật

Một pipeline nên đánh giá các cổng độc lập:

```mermaid
flowchart LR
    CODE[Candidate Change] --> SPEC[Validate OpenAPI + Diff]
    SPEC --> PROVIDER[Provider Contract Tests]
    PROVIDER --> CDC[Consumer Contracts / SDK]
    CDC --> E2E[E2E Gateway & Auth & Data]
    E2E --> OPS[SLO, Retry, Async, Security Tests]
    OPS --> GATE{Go / No-Go}
    GATE -->|PASS| CANARY[Canary và giám sát]
    GATE -->|FAIL / UNKNOWN| BLOCK[Block, review, sửa lỗi]
```

Nếu provider test PASS nhưng consumer test FAIL, **không được công bố “contract compatibility PASS”**. Nếu cache test phát hiện cross-tenant data leak, cũng không thể cho qua chỉ vì diff không có breaking field.

### 20.1. Pseudocode policy minh họa

```yaml
# Mô hình cổng kiểm tra, KHÔNG phải pipeline đã được cấu hình.
contract_release_gate:
  baseline: pinned-published-contract
  candidate: pull-request-build
  required:
    - openapi_validation
    - backward_compatibility_review
    - provider_contract_tests
    - supported_consumer_contract_tests
    - security_and_tenant_isolation_tests
    - operational_semantics_tests
  blockers:
    - unapproved_breaking_change
    - unresolved_unknown_compatibility
    - security_or_privacy_regression
    - critical_consumer_failure
    - missing_release_or_rollback_owner
  waiver:
    requires_owner_and_expiry: true
    scope_to_operation_and_change: true
    cannot_waive_data_exposure: true
```

Đây chỉ là mô hình governance. CI thực cần được cấu hình với công cụ, quyền, môi trường test, secret handling và quy trình phê duyệt theo tổ chức.

### 20.2. Bằng chứng phải tái lập được

Một release review tối thiểu lưu:
- Baseline/candidate IDs và hash;
- Version của diff tool/rules;
- Kết quả provider/consumer tests;
- Affected client versions và môi trường;
- Business scenario/fixture;
- Security test outcomes;
- Open findings và approved exceptions;
- Người chịu trách nhiệm go/no-go;
- Rollback/contingency và mốc giám sát.

Không đánh tráo "tool xanh" với "consumer đồng ý" nếu chưa kiểm các hợp đồng họ thực sự sử dụng.

## 21. Provider và consumer không thể lúc nào cũng deploy đồng thời

Bên cung cấp thường deploy hàng ngày. Mobile app có thể mất nhiều tuần để người dùng nâng cấp, đối tác B2B có change-freeze, batch chạy mỗi quý. Do vậy, một API công khai cần **chiến lược chịu lệch phiên bản**.

```mermaid
sequenceDiagram
    autonumber
    participant P as Provider API
    participant C as Consumer LMS
    participant G as Governance / Registry
    P->>G: Công bố đề xuất v2, change impact, timeline
    G-->>C: Thông báo + migration guide + sandbox
    C->>P: Chạy contract test trên v2 sandbox
    P-->>C: Evidence + sửa issues
    C->>G: Xác nhận readiness / blocker
    P->>P: Ra mắt v2 song song v1
    C->>P: Canary workflows trên v2
    C->>G: Business completion verified
    G-->>P: Cập nhật cohort migration
    P->>P: Đánh giá sunset v1 theo chính sách
```

### 21.1. Đừng buộc nâng client cùng ngày nếu không bắt buộc

Một chiến lược là:
- **Provider hỗ trợ v1 + v2 song song** trong policy window;
- Consumer chủ động chọn v2 và test;
- API owner đo usage theo resolved version và business completion;
- Có exception khi client chưa migrate;
- Sau khi phù hợp điều kiện và được phê duyệt, mới sunset v1.

Đây là phương án phổ biến cho hệ sinh thái nhiều consumer, nhưng không có nghĩa **mọi API phải hỗ trợ v1 mãi**. Security urgency, chi phí và hợp đồng hỗ trợ quyết định thời hạn thực tế.

## 22. Expand–migrate–contract cho dữ liệu và API

Để tránh deploy lệch nhịp làm hỏng consumer, có thể triển khai:

1. **Expand storage/runtime:** thêm khả năng đọc/ghi dữ liệu mới, vẫn hiểu state cũ.
2. **Tạo compatibility adapter:** duy trì representation v1 và thêm representation v2.
3. **Backfill/migrate data:** xử lý dữ liệu cũ có idempotency và audit.
4. **Release v2:** chỉ chuyển những consumer đã opt-in và pass tests.
5. **Monitor:** error rates, p95/p99, business success, failed operations, data correctness.
6. **Retire v1:** sau deprecation/sunset có bằng chứng, loại phần tương thích cũ được phép.

### 22.1. Rollback code không rollback side effects

Nếu v2 đã cấp chứng chỉ, gửi webhook hoặc ghi trạng thái `REVOKED` mới, revert binary không tự hoàn tác các giao dịch. Phải có chiến lược **forward/backward-compatible storage**, outbox và reconciliation; không nhân đôi nghiệp vụ chỉ vì deploy lại v1.

### 22.2. Shared database không nên là hợp đồng ngầm

Khi LMS truy cập thẳng database Certificate, mọi migration schema có thể phá client mà không qua API review. Nên ưu tiên **hợp đồng API/event được công bố** thay cho phụ thuộc trực tiếp vào bảng nội bộ, trừ khi tổ chức chủ động quản trị một data contract được version/test riêng.

## 23. Đổi từ synchronous sang asynchronous phải có owner hành trình

Một thay đổi từ:

```http
POST /v1/certificates HTTP/1.1
Content-Type: application/json

{"completionAttemptId":"cmp_demo_8245"}
```

```http
HTTP/1.1 201 Created
Location: /v1/certificates/cert_demo_8245
```

sang:

```http
POST /v2/certificate-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: request-demo-8245

{"completionAttemptId":"cmp_demo_8245"}
```

```http
HTTP/1.1 202 Accepted
Location: /v2/certificate-requests/op_demo_8245
Content-Type: application/json

{
  "operationId": "op_demo_8245",
  "processingStatus": "PENDING"
}
```

thay đổi **mốc thành công** và yêu cầu client biết theo dõi operation. Ai phụ trách?
- **API contract owner:** status 202, response, status endpoint và error semantics.
- **Certificate domain owner:** thế nào là issued/failed/revoked, business state transitions.
- **Queue/worker owner:** durable admission, processing, retry/dead-letter và recovery.
- **Consumer owner:** polling/webhook, deadline, terminal statuses, UX và reconciliation.
- **SRE:** SLO admission-to-completion, backlog/oldest age, alerts, incident runbook.

**202 chỉ nói request được tiếp nhận**, không nói chứng chỉ đã cấp. Nếu có cam kết durable admission, system phải thực thi trước khi xác nhận 202 theo contract. Một API contract có thể ghi rõ retention/status windows, failure modes và rights trên operation resource.

### 23.1. Idempotency là trách nhiệm xuyên hệ thống

Nếu request timeout và client retry:
- Client tái dùng key cho **cùng ý định** theo TTL/scope.
- API/gateway/worker không tạo hai side effects cho một intent.
- Domain owner xác định business uniqueness và ranh giới một nghiệp vụ.
- Data store có constraint hoặc ledger/reconciliation phù hợp.
- Owner of quota xác định retries có tính phí/usage thế nào.

Không tự suy rằng hai URL version khác nhau tương ứng **hai chứng chỉ**. Cần canonical identity và idempotency policy được công bố.

## 24. Event và webhook cũng có contract owner

Các hệ thống có thể dùng REST để khởi phát, event để phát tán, webhook để thông báo.

```mermaid
flowchart LR
    API[Certificate API] --> DOMAIN[Certificate Domain]
    DOMAIN --> OUTBOX[Transactional Outbox]
    OUTBOX --> BUS[Event Bus]
    BUS --> PROJECTION[Search Projection]
    BUS --> DELIVERY[Webhook Delivery]
    DELIVERY --> LMS[LMS Webhook Receiver]
```

**Các hợp đồng độc lập:**
- REST `POST` và `GET`.
- Event `certificate.issued.v1` với event ID, timestamp, schema.
- Webhook callback request và quy tắc xác thực chữ ký/retry.
- Projection/search query với consistency expectations.

### 24.1. Bảng trách nhiệm webhook

| Điểm | Owner chính | Bằng chứng |
| --- | --- | --- |
| Event semantics `certificate.issued` | Domain authority + event contract owner | Trigger và meaning nhất quán. |
| Payload schema, version, ID | Event/API owner | Schema registry/contract tests. |
| Signing key lifecycle và signature verification guidance | Security + webhook provider | Test signing/rotation. |
| Delivery policy, retries, dead-letter | Webhook delivery owner/SRE | Delivery logs, retry policy. |
| Receiver ACK, dedup, async processing | Consumer webhook owner | Event ID dedup tests. |
| Tenant isolation và privacy | Security/data authority + provider | Cross-tenant negative tests. |
| Replay/recovery/reconciliation | Provider + consumer owners theo contract | Backfill/replay runbook. |

**Không thay event field hoặc đổi delivery semantics chỉ vì REST OpenAPI vẫn pass.** Consumer webhook có thể bị ảnh hưởng dù không gửi một GET nào.

### 24.2. Không giả định exactly-once delivery

Nhiều thiết kế delivery có thể gửi lặp; consumer cần dedup theo event ID và idempotent processing. Hợp đồng phải nêu thực tế delivery (at-most-once, at-least-once, ordering guarantees nếu có) và trách nhiệm của hai phía.

## 25. Security/privacy review không thể là checkbox cuối

Các thay đổi sau phải được đánh giá xuyên nhóm:
- API mới trả `learnerEmail` hoặc `revocationReason` chứa PII;
- Đổi scope `certificates:read` thành rộng hơn;
- Gateway dùng một header tenant do client tự khai;
- V1 adapter bị bỏ qua object-level authorization;
- Shared cache không phân tách tenant hoặc identity;
- Webhook gửi dữ liệu nhạy cảm không xác thực người nhận;
- Log ghi raw Authorization/token/payload;
- Callback URL tùy ý làm phát sinh SSRF;
- Client yêu cầu tắt TLS certificate validation để vượt lỗi kết nối.

### 25.1. Nguyên tắc review

1. **Dữ liệu nào được trả và cho ai?** Domain/data/privacy authority quyết định classification và cơ sở truy cập.
2. **Identity được xác minh ở đâu?** Token issuer, audience, scope và client registration phải được kiểm theo policy.
3. **Object-level authorization ở đâu?** Không chỉ gateway route; resource server phải kiểm tenant/resource.
4. **Cache/logs có leak không?** Đúng key/ACL/retention/redaction.
5. **Version cũ còn lỗ hổng?** V1 cũng phải đáp ứng mức bảo vệ cần thiết.
6. **Lộ credential thì sao?** Rotation/revocation/audit và incident response.

**Hỗ trợ backward compatibility không biện minh cho việc giữ một lỗ hổng nghiêm trọng.** Có thể cần emergency breaking change với thông báo và phương án giảm ảnh hưởng, nhưng phải ghi rõ thẩm quyền và lý do.

## 26. Thông báo thay đổi phải nhắm đúng consumer và đúng thời điểm

Một thông báo hiệu quả cần:
- **What:** endpoint/field/behavior nào đổi?
- **Why:** nhu cầu nghiệp vụ, security hoặc reliability?
- **Who:** client/SDK/tenant cohort nào bị ảnh hưởng?
- **When:** môi trường thử nghiệm, rollout, deprecation và sunset dates.
- **How:** code migration, OpenAPI diff, SDK version, sample requests.
- **Proof:** contract tests và checklist xác nhận thành công.
- **Support:** owner, contact, request ID/error code, runbook.
- **Rollback/exception:** cách xử lý nếu đối tác chưa sẵn sàng.

### 26.1. Tránh thông báo chung chung

Không đủ:

> “API nâng cấp v2, vui lòng cập nhật sớm.”

Tốt hơn:

> “Đối với `GET /v2/certificates/{id}`, field `certificateId` được thay bằng `id`, trạng thái có thêm `REVOKED`. Request `POST /v2/certificate-requests` trả `202` cùng operation ID thay cho giao dịch đồng bộ v1. V1 vẫn hoạt động trong thời hạn hỗ trợ công bố. Hãy cập nhật SDK, chạy contract tests trong sandbox và xác nhận ít nhất một workflow từ tạo operation đến terminal success.”

Không đưa deadline giả định làm cam kết chính thức. Mốc phải được API owner phê duyệt, xét những client batch/quý/offline và chính sách hỗ trợ.

### 26.2. Chỉ header Deprecation/Sunset là chưa đủ

Một client chỉ gọi cuối tháng có thể bỏ lỡ header trong nhiều tuần; mobile offline thậm chí không phát request. Cần **consumer registry và owner outreach**, changelog, developer portal, SDK warning và dashboard usage phù hợp. Header vòng đời phải tuân cú pháp chuẩn đang áp dụng và không tự thay thế hợp đồng hỗ trợ.

## 27. Deprecation và sunset là một dự án phối hợp, không phải thao tác xóa route

**Deprecation** thông báo một hợp đồng/phiên bản sẽ ngừng được khuyến nghị sử dụng và dự kiến có lộ trình chấm dứt hỗ trợ. **Sunset** là thời điểm phiên bản không còn được phục vụ theo chính sách công bố. Chúng không đồng nghĩa “xóa ngay sau khi thêm v2”.

Một kế hoạch cần:
1. Công bố v2 và migration guide có ví dụ chạy được với sandbox được phép.
2. Liệt kê consumer đã đăng ký, SDK, operation và business workflows đang dùng v1.
3. Theo dõi **resolved API version** cùng business success, không chỉ version được khai trên request.
4. Gắn consumer owner, expected activity/cadence và criticality.
5. Thông báo theo kênh phù hợp và lấy xác nhận chuyển đổi khi cần.
6. Chạy song song, hỗ trợ test/canary và xử lý những incompatibility phát hiện.
7. Đánh giá ngoại lệ: client offline, batch tháng/quý, DR, hợp đồng hỗ trợ đặc thù.
8. Quyết định go/no-go dựa trên bằng chứng; lập rollback/contingency.
9. Sunset có giám sát, tiếp tục theo dõi attempts tới version cũ sau khi ngừng.
10. Thu hồi credential/permission và xóa adapter cũ theo chính sách sau khi không còn phụ thuộc được hỗ trợ.

### 27.1. “Không có traffic” không chứng minh hết consumer

Một client gọi API chỉ ngày cuối tháng có thể biến mất khỏi dashboard bảy ngày. Một client DR có thể không phát request suốt nhiều tháng. Một app mobile cũ có thể offline. Do đó:
- **Usage telemetry** cho biết ai đã được quan sát trong cửa sổ;
- **Contract/registration inventory** cho biết ai còn có thể gọi;
- **Business owner** cho biết có nghĩa vụ tiếp tục hỗ trợ không;
- **Migration verification** xác nhận consumer đã chạy workflow quan trọng ở v2.

Không biến unknown thành retired vì không thấy RPS.

### 27.2. Ai chốt sunset?

Một mô hình phê duyệt:
- **API product/contract owner** chịu trách nhiệm quyết định theo policy;
- **Migration DRI** chứng minh consumer cohorts đã được xử lý;
- **Domain owner** xác minh không mất nghiệp vụ/dữ liệu;
- **Security/privacy authority** xác minh policy hiện hành;
- **SRE/platform** xác minh runbook và khả năng quan sát;
- **Consumer owners** xác nhận readiness hoặc có exception được phê duyệt.

Không có nghĩa tất cả bên có quyền phủ quyết vô hạn; cần định nghĩa **mốc hỗ trợ, ngoại lệ, escalation và mức rủi ro có thể chấp nhận**.

## 28. SLO và quota: ai chịu cam kết ở ranh giới tích hợp?

Một consumer quan tâm **end-to-end outcome**; mỗi đội service có thể chỉ đo phần của mình. Ví dụ một POST cấp chứng chỉ đi qua:
- Gateway 20 ms;
- API 60 ms;
- Queue admission 30 ms;
- Worker mất 20 giây để phát hành;
- Webhook delivery mất thêm 2 giây.

Một dashboard chỉ đo **HTTP 202 latency 110 ms** không chứng minh hệ thống đã cấp chứng chỉ nhanh.

### 28.1. Bản đồ SLO/SLI theo cam kết

| Cam kết | Chỉ số cần đo | Owner vận hành/phê duyệt |
| --- | --- | --- |
| Request GET hợp lệ được phản hồi | Eligible success rate, latency p95/p99. | API + SRE theo contract. |
| POST nhận job bền vững | Admission success/latency, accepted operation có thể truy vấn. | API + queue owner. |
| Từ accepted tới terminal success/failure | End-to-end completion latency và terminal outcome. | Domain/worker + API contract owner. |
| Webhook delivery | Delivery attempt/ack, retry age, dead-letter. | Webhook platform + consumer receiver. |
| Data freshness của search | Commit-to-visible lag và projection backlog. | Search/projection owner + API owner. |
| API quota/rate limit | Allowed/denied/used/remaining/reset. | API product + platform quota owner. |
| Availability của hệ thống nhiều service | User journey goodput theo use case. | Cross-system service owner/incident commander. |

SLO là cam kết đo lường theo **định nghĩa eligibility và cửa sổ**, không chỉ một số “99,9%” trong dashboard. Các đội phải thống nhất **mốc bắt đầu/kết thúc** và phân biệt `202` với business success.

### 28.2. Ai quyết định quota thay đổi?

- API product owner cân nhắc quyền lợi/khả năng tích hợp.
- Platform SRE bảo đảm shared capacity và fairness.
- Consumer owner cung cấp workload dự kiến/batch spikes.
- Security theo dõi lạm dụng/abuse controls.
- Release owner phê duyệt policy nếu ảnh hưởng hợp đồng.

Giảm rate limit từ 100 RPS xuống 10 RPS có thể là **operational breaking change** dù schema y nguyên. Cần impact analysis, thông báo và kế hoạch client throttling.

## 29. Truy vết sự cố xuyên hệ thống bằng ID và ownership map

Một request có thể đi qua nhiều hop:

```mermaid
sequenceDiagram
    autonumber
    participant C as LMS
    participant G as Gateway
    participant A as Certificate API
    participant S as Domain Service
    participant Q as Queue / Worker
    C->>G: POST + trace context + idempotency key
    G->>A: route, auth, quota decision
    A->>S: kiểm quyền / thực hiện nghiệp vụ
    S->>Q: ghi operation + outbox theo contract
    Q-->>S: durable admission confirmation
    S-->>A: operationId
    A-->>C: 202 + operationId + requestId
    Note over Q,C: Worker có thể hoàn thành sau nhiều giây/phút
```

Để hỗ trợ:
- **Request ID** gắn một HTTP attempt; có thể thay giữa các retries.
- **Trace ID/span ID** giúp nối đường thực thi trong cùng trace context; async continuation có thể cần links hoặc mapping riêng.
- **Operation ID** gắn một tác vụ lâu dài, có thể qua nhiều HTTP attempts.
- **Idempotency key** gắn cùng business intent trong scope/TTL.
- **Business resource ID** gắn certificate được cấp, không phải credential.
- **Event ID** gắn một event delivery/dedup.
- **Client/integration ID** đã xác minh giúp gắn owner và tenant.

Không dùng một loại ID thay tất cả; không coi biết operation ID là có quyền xem job.

### 29.1. Nguồn log nào phục vụ việc gì?

| Loại sự cố | Dữ liệu nên kiểm | Team khởi đầu |
| --- | --- | --- |
| 401 token sai audience | Auth result, issuer/audience metadata an toàn, request ID. | Identity/API owner. |
| 403 object access | Resource policy decision, tenant/role được xác minh. | API/domain/security. |
| 429 quota | Quota policy, window, allowed/rejected, reset. | Gateway/quota owner. |
| 502/504 gateway | Route, upstream health, request trace. | Platform/SRE + API service. |
| 202 nhưng job biến mất | Durable admission, queue/job ledger, operation ID. | API/worker/SRE. |
| GET mới không thấy dữ liệu | Primary commit, replica/index lag, cache keys. | Domain/search/API. |
| Webhook chưa đến | Event ID, delivery attempt, retry backlog. | Webhook platform + receiver owner. |
| v1 response sai schema | Resolved version, adapter, OpenAPI diff, SDK test. | Contract owner. |

Một consumer-facing support contact nên được công bố để **điều phối đúng nhóm nội bộ**. Không buộc đối tác biết sơ đồ service nội bộ mới nhận được hỗ trợ.

## 30. Incident xuyên nhóm: lập quyền chỉ huy và handoff rõ

Khi API lỗi đi qua nhiều dịch vụ, các đội không nên độc lập kết luận “phía tôi 200 nên không phải lỗi tôi”. Một incident process có thể có:
1. **Incident commander** điều phối trạng thái, mức độ nghiêm trọng, điều kiện quyết định.
2. **Technical leads** cho gateway, API, domain, identity, queue/search/webhook.
3. **Communications owner** thông báo consumer bằng một nguồn sự thật.
4. **Security lead** khi có data exposure/credential issue.
5. **Business owner** xác định tác động chứng chỉ/đối soát và đối tượng ảnh hưởng.
6. **Scribe/timeline** ghi release, flags, config, symptoms, mitigation và recovery.
7. **Resolution criteria** gồm end-to-end business outcome, không chỉ hạ tầng “xanh”.
8. **Post-incident review** với action items có owner/deadline.

### 30.1. Thực hành phân công khi incident

Giả sử LMS báo “POST nhận 202 nhưng không có chứng chỉ”:
- Gateway owner kiểm request route/auth/quota và response;
- API owner kiểm operation persisted/Location/status endpoint;
- Worker/domain owner kiểm queue admission, backlog, terminal status, side effects;
- Search owner kiểm projection visibility khi job đã SUCCEEDED;
- Consumer owner kiểm polling/webhook và deadline;
- Incident commander kết hợp evidence, không để ticket bị chuyển vòng.

Nếu business operation đã thành công mà search index chậm, **không gửi lại POST bằng key mới** để tạo thêm chứng chỉ. Cần đối soát và giải thích eventual consistency.

### 30.2. Postmortem phải sửa lỗi hệ thống phối hợp

Không chỉ hỏi “ai viết code lỗi?”. Hãy hỏi:
- Contract review có thiếu consumer owner không?
- Provider tests không phủ 202→terminal?
- Gateway retry thay header?
- Có thiếu một owner cho queue admission?
- Release gates bị bypass vì “chỉ đổi implementation”?
- Documentation thiếu expected consistency?
- Incident support không có request/operation ID?
- SLO không đo end-to-end outcome?

Kết quả là **biện pháp và owner**, không phải đổ lỗi cá nhân.

## 31. Cross-system data contract và chống rò rỉ mô hình nội bộ

Một hệ thống domain có thể dùng nhiều bảng hoặc event:
- `certificate_record`;
- `certificate_status_history`;
- `completion_attempt`;
- `revocation_event`.

Public API không nên lộ schema database như hợp đồng ổn định. Khi một đội đổi thiết kế lưu trữ:
- Domain owner đảm bảo business state và data migration.
- API owner duy trì canonical response semantics theo version.
- Data platform có thể sở hữu projection/reporting riêng.
- Consumer owner không tự phụ thuộc trực tiếp một bảng nội bộ.

### 31.1. Một canonical ID qua nhiều API versions

```text
Business resource:
  certificate = cert_demo_8245

Contract v1:
  /v1/certificates/cert_demo_8245
  { "certificateId": "cert_demo_8245" }

Contract v2:
  /v2/certificates/cert_demo_8245
  { "id": "cert_demo_8245" }
```

Hai URI biểu diễn **cùng certificate logic**, không nhất thiết tạo hai bản ghi. Nếu đổi ID sang UUID mới, cần mapping/redirect/link policy và đánh giá mọi consumer sử dụng ID làm khóa đối soát.

### 31.2. Không ép một canonical model nội bộ lên tất cả consumer

Một schema “chung cho mọi service” có thể khiến thay đổi của Enrollment buộc Certificate và LMS nâng đồng thời. Có thể tốt hơn khi:
- Domain sở hữu canonical state trong bounded context của mình;
- API adapters/anti-corruption layer chuyển đổi representation;
- Event schema và public API được version riêng;
- Chỉ chia sẻ những khái niệm và semantics thật sự chung.

Mục tiêu là **tự chủ triển khai** có kiểm soát, không phải không bao giờ dùng shared schemas.

## 32. Phối hợp với dịch vụ bên thứ ba ngoài quyền quản lý

Một public API có thể phụ thuộc signature provider, cloud storage hoặc dịch vụ gửi email. Đối tác thứ ba không chịu lệnh trực tiếp từ API owner, nên cần:
- Contract và SLO nhà cung cấp;
- Giới hạn/rate/quota và error mapping;
- Circuit breaker, retries và timeout budgets;
- Version/API changes từ vendor;
- Fallback hoặc degraded mode được công bố;
- Data privacy/retention và legal constraints;
- Incident escalation đến vendor;
- Cách phân biệt provider outage với lỗi client.

**Đừng đẩy thẳng HTTP 5xx hoặc payload lỗi nội bộ của vendor ra public API mà không có error contract**, nếu điều đó làm lộ thông tin hoặc khiến consumer phụ thuộc vendor schema không ổn định.

### 32.1. Vendor đổi behavior không xóa trách nhiệm provider

Nếu provider ký một hợp đồng `POST /certificate-requests` có status và retry semantics riêng, việc signing vendor đổi API không tự cho phép Certificate API breaking. API owner phải đánh giá adapter, circuit breaker, queue recovery và communication. Có thể cần thay đổi hợp đồng, nhưng phải qua governance thay vì coi đó là “lỗi bên thứ ba”.

## 33. Ma trận kiểm thử thay đổi xuyên ranh giới

| Kịch bản | Provider API | Domain/Storage | Gateway/Identity | Consumer/SDK | Ops/Evidence |
| --- | --- | --- | --- | --- | --- |
| GET v1 issued | Schema/status v1 | State ISSUED đúng | Auth/route chính xác | Parse v1 thành công | Request ID/trace. |
| GET v2 revoked | Enum/field v2 | Revocation semantics | Tenant permission | Fallback/UI phù hợp | Business logs được redact. |
| POST v2 async | 202 + operation URL | Durable acceptance | Idempotency header forwarded | Polling/webhook terminal | Accepted vs completed metrics. |
| Retry POST timeout | Same-intent behavior | Unique business side effects | Timeout/route | Dùng lại key trong TTL | Operation ledger. |
| Wrong tenant | 403/404 policy | Không lấy dữ liệu trái quyền | Validated identity | Không dò ID | Security negative tests. |
| Cache between versions | Correct `Vary`/path semantics | Representation mới/cũ | Cache-key partition | Đúng parser | No cross-version/tenant leak. |
| Token expiry | 401 challenge | Không side effect | Issuer/audience checks | Token refresh đúng flow | Error metrics. |
| Rate-limit burst | 429 + guidance | Không commit sai | Throttle đúng policy | Backoff/jitter | Quota audit. |
| Worker restart after 202 | Operation remains accessible | Durable job state | Route/read auth | Không retry vô hạn | Recovery test. |
| Search index lag | Freshness contract | Data committed | Cache consistency | Không coi 404 tạm là post fail | Commit-to-visible SLI. |
| Webhook duplicate | Event ID/signature contract | Một certificate intent | HTTPS/signing policy | Dedup/ACK | Delivery attempts vs events. |
| Rollback v2 | V1 still works | Old code đọc dữ liệu mới | Gateway rollback | Version pin | No data loss or duplicate effects. |

**Một dòng test được coi đạt khi hành trình xuyên các ranh giới đạt expected outcome**, không phải mỗi nhóm riêng lẻ kiểm một unit và suy ra E2E pass.

## 34. Một quyết định không rõ quyền sở hữu thường tạo rủi ro nào?

| Dấu hiệu | Hệ quả | Cơ chế giảm rủi ro |
| --- | --- | --- |
| “API của gateway” nhưng không có product owner | Không ai chăm semantics/migration. | DRI cho public contract. |
| Domain tự đổi JSON theo cột database | Breaking field/type bất ngờ. | Contract adapter và baseline tests. |
| Consumer không được tham vấn | SDK cũ fail sau deploy. | Consumer registry + CDC + review window. |
| API team tự thêm PII field | Data exposure. | Security/privacy approval trước release. |
| Team queue đổi semantics 202 | Accepted jobs biến mất. | End-to-end durability contract. |
| Platform giảm quota không báo đối tác | Batch chạy lỗi 429. | Quota governance và notice. |
| V1/v2 có hai owner không phối hợp | Divergent authorization/error behavior. | Một API product owner và version lifecycle. |
| Không có on-call cho job/webhook | Incident bị chuyển vòng. | Owner map + incident commander. |
| RFC được duyệt nhưng không có rollout gate | Deploy vẫn phá consumer. | CI gates + canary + business metrics. |
| Không có owner cho batch quý | Sunset sai. | Expected-cadence inventory và outreach. |
| Changelog chỉ ghi “bug fixes” | Consumer không nhận ra đổi semantics. | Change classification và migration notes. |
| “Mỗi team tự test phần mình” | Rơi lỗi ở ranh giới. | Shared E2E scenarios với owner rõ. |

## 35. Case study: ba đội cùng thay đổi Certificate API

**Bối cảnh giả định:** Nền tảng đào tạo có Certificate Domain Team, Public API Team, Identity/Security Team, Gateway Team và SRE. Consumer gồm LMS đối tác chạy batch cuối tháng, portal nội bộ và app mobile đã phát hành. V1 đang công bố:

```http
GET /v1/certificates/cert_demo_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "certificateId": "cert_demo_8245",
  "issued": true,
  "issuedTime": "27/11/2026 15:00"
}
```

**Ba đề xuất cùng thời điểm:**
1. **Domain Team:** bổ sung trạng thái `DRAFT`, `ISSUED`, `REVOKED`, chuyển timestamp sang ISO 8601 có offset.
2. **Platform Team:** dùng worker queue vì cấp chứng chỉ mất thời gian và gây quá tải, có ý định đổi `POST` đồng bộ thành `202 Accepted`.
3. **Security Team:** siết tenant isolation cho API và bảo vệ trường `revocationReason` nhạy cảm.

Nếu từng nhóm tự triển khai, có thể gặp:
- DTO domain mới làm response v1 đổi `issued` thành `status` ngoài ý muốn.
- API trả 202 nhưng client v1 vẫn nghĩ chứng chỉ đã phát hành.
- Queue ACK job chưa lưu bền, worker restart làm mất operation.
- Mobile không xử lý `REVOKED` và hiển thị chứng chỉ không còn hiệu lực.
- LMS batch cuối tháng chưa được tham vấn, lần chạy sau bị lỗi.
- V1 adapter bỏ kiểm tenant khi v2 đã được vá.
- Gateway cache chung giữa tenants hoặc versions.
- Mỗi đội tự báo “deploy pass”, không ai kiểm **end-to-end issuance completed**.

### 35.1. Contract DRI tách thành những quyết định có owner

| Mã | Quyết định | Accountable | Tham vấn bắt buộc |
| --- | --- | --- | --- |
| D-01 | Meaning/transitions của REVOKED | Domain Owner | API, Security, LMS |
| D-02 | Schema, status/error và compatibility v1/v2 | API Contract Owner | Domain, SDK owners, Security |
| D-03 | Async operation semantics, durability | API Owner (public contract); Worker Owner (durability) | SRE, LMS |
| D-04 | Object/tenant permissions | Security Policy Authority | API, Domain |
| D-05 | SDK và batch LMS migration | LMS Consumer Owner | API, Domain |
| D-06 | Gateway route, cache key, limits | Gateway Owner | API, SRE, Security |
| D-07 | Canary và incident runbook | API Release Owner | SRE, Consumers, Security |
| D-08 | Sunset v1 | API Product Owner | Migration DRI, Consumer Owners, SRE |

Một hàng có thể có **những quyết định con** với A riêng; chẳng hạn public response semantics thuộc API owner, còn worker durability implementation thuộc worker owner. Không đẩy tất cả trách nhiệm sang “hệ thống chung”.

### 35.2. Phương án được chọn có thể là

- Giữ v1 trong support window; không đổi response/behavior đã cam kết một cách ngầm.
- Phát hành `/v2/certificates/{id}` với `status` và timestamp có timezone rõ.
- Phát hành `POST /v2/certificate-requests` trả `202` cùng `operationId` và status endpoint.
- Cùng một canonical certificate ID trong v1/v2; không nhân bản nghiệp vụ chỉ vì khác URL.
- Domain Owner xác định cách ánh xạ REVOKED sang v1 nếu **an toàn và đúng nghĩa**, nếu không cần chính sách lỗi/migration rõ ràng.
- Security policy áp nhất quán mọi API version; không giữ lỗ hổng v1 vì lý do tương thích.
- Job phải đạt điều kiện durable admission đã cam kết trước khi server khẳng định accepted.
- Client dùng idempotency key theo scope/TTL được công bố; retries không tạo thêm chứng chỉ.
- Gateway route/cache theo version, kiểm auth và tenant; dữ liệu riêng tư không cache chung sai phạm vi.
- SDK tests, provider/consumer contracts và business workflow tests chạy trước canary.

### 35.3. Gate NO-GO

Không phát hành nếu:
1. V1 mất `certificateId`/`issued` hoặc đổi ngữ nghĩa ngoài hợp đồng.
2. Tenant A đọc được certificate tenant B.
3. POST 202 không có operation có thể truy xuất hoặc mất job khi worker restart.
4. Retry cùng business intent tạo side effect trùng.
5. SDK v1/critical CDC fail mà chưa có migration được phê duyệt.
6. Không có owner cho incident, migration hoặc rollback.
7. Rollback có thể làm mất dữ liệu mới mà chưa có phương án.
8. Version telemetry không đủ để xác minh nhóm consumer quan trọng.
9. V2 canary cho thấy tăng lỗi nghiệp vụ dù HTTP 2xx đẹp.

**Design approval không đồng nghĩa production release approval.** Một RFC/ADR được chấp thuận vẫn có thể phải dừng nếu test/security/operations gates thất bại.

### 35.4. Phiếu quyết định minh họa

```yaml
decision:
  subject: Certificates API v2 rollout
  status: DESIGN_ACCEPTED_RELEASE_PENDING
  accountable_contract_owner: api-certificate-team
  domain_authority: certificate-domain-team
  security_authority: platform-security
  affected_cohorts:
    - lms-monthly-batch
    - mobile-legacy
    - portal-current
  required_evidence:
    - v1-provider-contract-pass
    - v1-consumer-contract-pass
    - v2-openapi-and-sdk-examples-approved
    - tenant-isolation-e2e-pass
    - durable-202-restart-recovery-pass
    - idempotent-retry-pass
    - webhook-event-contract-pass
    - canary-runbook-and-telemetry-ready
  release_gate: NOT_YET_RUN
  sunset_v1_approved: false
  notes:
    - Synthetic example. No real deployment is authorized.
```

## 36. Bài thực hành: điều phối một yêu cầu thay đổi nhiều đội

**Đề bài:** Bạn là contract DRI cho Certificate API. Provider muốn có v2 trong một quý. Đối tác LMS có batch cuối tháng, mobile app có client ngoại tuyến và worker queue có lúc backlog lớn.

### 36.1. Bài tập theo nhóm

1. Vẽ dependency map từ LMS/mobile qua gateway, API, Identity, Domain, Database, Queue và Webhook.
2. Gán contract owner, domain authority, API runtime owner, consumer owner, SRE và security approver.
3. Viết RACI với **một A cho từng quyết định cụ thể** và escalation path.
4. Tạo contract registry gồm baseline, versions, spec, consumers, owners, SLO và lifecycle.
5. Soạn problem statement về REVOKED; không bắt đầu bằng việc đổi field theo ý thích.
6. Lập RFC so sánh giữ v1, thêm field tương thích, adapter, và công bố v2.
7. Đánh giá breaking changes ở request/response/behavior/security/operational dimensions.
8. Nêu tác động nếu đổi 201→202, enum, timestamp, defaults, quota hoặc caching.
9. Xác định data source-of-truth và mapping cùng canonical certificate ID.
10. Viết provider contract tests cho v1 và v2, gồm negative cases.
11. Viết CDC từ LMS cũ cho `certificateId`, `issued` và HTTP status.
12. Định nghĩa event/webhook contract có eventId, version, signature và dedup.
13. Vẽ flow POST→durable job→GET status→terminal business result.
14. Thiết kế retry/idempotency và đối soát khi POST timeout.
15. Tạo test tenant A/B kiểm auth, cache và event delivery.
16. Đặt SLI cho HTTP admission và async business completion riêng.
17. Thiết kế release gate gồm OpenAPI diff, provider/CDC/SDK/E2E/security tests.
18. Xây migration guide cho LMS batch và mobile client offline.
19. Lập canary/rollback plan, nêu cách xử lý business state đã ghi sau rollback.
20. Lập incident runbook nếu LMS nhận 202 nhưng một giờ chưa có certificate.
21. Xác định điều kiện sunset v1 dựa vào consumer inventory và business evidence.
22. Viết ADR có quyết định, alternatives, trade-offs, owner và assumptions.

### 36.2. Đầu ra cần nộp

| Deliverable | Accountable owner | Bằng chứng có thể kiểm |
| --- | --- | --- |
| Contract/consumer inventory | API Contract Owner | Version, baseline, owner, expected cadence. |
| RFC + impact matrix | Contract DRI | Reviewers, changes, alternatives, decisions. |
| ADR | Decision Authority | Decision, rationale, consequences, open items. |
| OpenAPI v1/v2 | API Team | Schema validate, spec diff, examples. |
| Provider/CDC tests | API + Consumer Owners | Test results theo baseline. |
| Security assessment | Security + API/Domain | Object/tenant negative tests. |
| Release and incident runbook | SRE + API Owner | Canary, rollback, correlation, SLO. |
| Migration communications | Migration DRI + SDK Owners | Guide, timelines, affected cohorts. |
| Sunset readiness report | API Product Owner | Resolved versions và business success. |

### 36.3. Câu hỏi quyết định cuối

“Có bằng chứng **đối tác batch cuối tháng đã hoàn tất workflow v2** với quyền đúng, không tạo duplicate side effects, qua một chu kỳ đại diện hay có ngoại lệ được phê duyệt không?”

Không chấp nhận “đã gửi email”, “client ping v2 một lần” hoặc “mọi service đều xanh” là bằng chứng đủ để đánh dấu migration hoàn thành.

## 37. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Public contract có accountable owner

```gherkin
Given một public API đang được nhiều consumer sử dụng
When đội tạo contract registry
Then contract có một accountable owner và DRI theo policy
And có kênh escalation khi owner không sẵn sàng
```

### AC-02 — Data semantics và API schema có chủ sở hữu riêng

```gherkin
Given Certificate Domain sở hữu trạng thái ISSUED/REVOKED
When API team đề xuất response representation mới
Then Domain Owner tham vấn/duyệt ngữ nghĩa nghiệp vụ
And API Contract Owner chịu trách nhiệm schema và compatibility
```

### AC-03 — Gateway không đổi API version ngoài quyết định

```gherkin
Given gateway có khả năng route v1/v2
When platform muốn sửa default version hoặc header forwarding
Then thay đổi được kiểm theo published API contract
And không tự chuyển consumer cũ sang schema khác
```

### AC-04 — RACI có trách nhiệm cuối cho quyết định

```gherkin
Given có nhiều team tham gia một RFC
When lập RACI cho schema, security, SDK, rollout và sunset
Then mỗi quyết định có accountable authority cụ thể
And consulted/informed participants và escalation path rõ ràng
```

### AC-05 — Owner đổi nhân sự không làm contract mồ côi

```gherkin
Given người phụ trách hiện tại chuyển công tác
When cập nhật service/contract registry
Then có owner kế nhiệm và on-call route còn hiệu lực
And consumer vẫn có kênh hỗ trợ đã công bố
```

### AC-06 — Baseline là hợp đồng đã phát hành

```gherkin
Given v1 được hỗ trợ ở production
When candidate thay đổi OpenAPI hoặc response behavior
Then compatibility checks so với v1 published baseline được pin
And không dùng branch main chưa deploy làm baseline duy nhất
```

### AC-07 — Change request ghi nhu cầu và ảnh hưởng

```gherkin
Given LMS đề nghị trạng thái REVOKED
When Contract DRI tiếp nhận yêu cầu
Then RFC ghi business need, alternatives, affected consumers và risks
And không bắt đầu bằng sửa DTO public không có review
```

### AC-08 — ADR phân biệt thiết kế và release

```gherkin
Given review chọn giữ v1 và tạo v2
When ADR được accepted
Then ADR ghi lý do, trade-offs và owner quyết định
And release vẫn phải đạt security, compatibility và operational gates
```

### AC-09 — Request cũ hợp lệ còn hoạt động

```gherkin
Given v1 POST cho phép bỏ templateId
When provider thêm v2 với request validation mới
Then v1 vẫn chấp nhận request cũ hợp lệ theo contract
And không ép client v1 thêm required field không báo trước
```

### AC-10 — V1 giữ required response field

```gherkin
Given SDK v1 đọc certificateId như string
When provider triển khai response v2 có field id
Then response v1 tiếp tục có certificateId đúng contract
And v2 được mô tả riêng với migration examples
```

### AC-11 — Enum output mới có consumer test

```gherkin
Given mobile v1 chỉ xử lý DRAFT và ISSUED
When business thêm REVOKED
Then consumer test phát hiện nhánh status chưa được xử lý
And provider không cho rằng mở rộng enum luôn backward-compatible
```

### AC-12 — POST 202 không đồng nghĩa nghiệp vụ đã xong

```gherkin
Given v2 nhận một yêu cầu cấp chứng chỉ bất đồng bộ
When API trả 202 cùng operationId
Then consumer biết request được accepted theo contract
And không báo chứng chỉ đã ISSUED trước terminal success
```

### AC-13 — Accepted operation đáp ứng cam kết durability

```gherkin
Given POST trả 202 với operation O
When worker hoặc API process restart
Then O còn được truy vấn/khôi phục theo operation contract
And accepted job không mất chỉ vì queue volatile
```

### AC-14 — Idempotency bảo vệ một business intent

```gherkin
Given caller POST với idempotency key K và mất response
When caller retry cùng intent trong scope/TTL được hỗ trợ
Then API đối soát hoặc trả kết quả tương ứng với intent ban đầu
And không tạo chứng chỉ trùng do HTTP retry
```

### AC-15 — Resource ID ổn định xuyên version

```gherkin
Given canonical certificate là cert_demo_8245
When client GET qua v1 và v2
Then hai representation nói về cùng logical certificate
And hệ thống không sinh hai bản ghi chỉ vì khác URL
```

### AC-16 — Mọi version vẫn kiểm quyền tenant

```gherkin
Given caller tenant A không được phép đọc tenant B
When caller thử GET cùng resource qua v1/v2
Then mọi API adapter bảo vệ tenant/object permissions
And không có phiên bản cũ cho phép vượt quyền
```

### AC-17 — Thêm PII field phải review privacy

```gherkin
Given v2 đề xuất trả revocationReason có dữ liệu nhạy cảm
When OpenAPI review diễn ra
Then security/privacy và domain authority duyệt data visibility
And không tự công bố trường chỉ vì JSON Schema valid
```

### AC-18 — Cache được phân tách an toàn

```gherkin
Given response phụ thuộc API version và caller/tenant scope
When gateway hoặc application cache dữ liệu
Then policy phân biệt selected representation và authorization context
And không trả response sai version hoặc tenant
```

### AC-19 — Provider test và CDC bổ sung nhau

```gherkin
Given provider test cho v2 đã pass
When release vẫn hỗ trợ SDK v1
Then provider và consumer tests cho v1 đều được chạy
And không suy mọi consumer tương thích chỉ từ provider v2 pass
```

### AC-20 — Coverage gap của consumer test phải hiển thị

```gherkin
Given một partner offline không xuất bản CDC
When report compatibility được tạo
Then ghi rõ consumer chưa được kiểm thử và risk owner
And CDC pass không được diễn giải là kiểm hết mọi client
```

### AC-21 — Security regression chặn release

```gherkin
Given schema diff và unit tests đều xanh
When E2E kiểm thử phát hiện cross-tenant data exposure
Then release bị chặn theo security policy
And không dùng performance gain để bù cho data leak
```

### AC-22 — Breaking change không được phát hành im lặng

```gherkin
Given candidate xóa required response field v1
When compatibility gate phát hiện regression
Then yêu cầu khôi phục v1 hoặc migration/exception được phê duyệt
And không mặc định cho release vì build thành công
```

### AC-23 — Unknown không tự trở thành compatible

```gherkin
Given một behavior mới chưa có consumer/business evidence
When review kết luận unknown risk
Then có test, review hoặc exception theo policy
And không tự coi unknown là PASS
```

### AC-24 — API cũ không sunset theo cửa sổ ngắn

```gherkin
Given LMS có batch tháng và mobile có offline users
When đánh giá bỏ v1 sau một tuần không thấy requests
Then registry/expected cadence/owner được kiểm tra
And không coi số liệu một tuần là đủ bằng chứng retired
```

### AC-25 — Migration phải có kết quả nghiệp vụ

```gherkin
Given LMS đã gửi một GET thử qua v2
When cập nhật migration registry
Then chỉ đánh dấu workflow migrated nếu có bằng chứng theo tiêu chí công bố
And một smoke GET không chứng minh async issuance đã hoàn tất
```

### AC-26 — Webhook owner và dedup contract rõ ràng

```gherkin
Given provider gửi certificate.issued event có eventId
When network retry dẫn tới cùng event được gửi lặp
Then receiver xử lý dedup và ack theo hợp đồng
And producer/delivery/receiver owners đều được xác định
```

### AC-27 — Event change được kiểm riêng REST schema

```gherkin
Given REST GET vẫn trả đúng representation
When event certificate.issued bị đổi field hoặc version
Then webhook/event contract tests kiểm consumer đang dùng
And không miễn review chỉ vì REST OpenAPI không đổi
```

### AC-28 — SLO bao gồm terminal business outcome

```gherkin
Given POST 202 có admission latency tốt
When đo end-to-end issuance SLO
Then tính completion latency và terminal outcome riêng
And không coi HTTP 202 nhanh nghĩa chứng chỉ được cấp đúng hạn
```

### AC-29 — Incident đa service có điều phối chung

```gherkin
Given LMS báo job PENDING quá deadline
When incident được mở
Then incident commander phân công API, queue, domain và consumer owners
And một communications owner cập nhật đối tác theo bằng chứng
```

### AC-30 — Correlation IDs đúng vai trò

```gherkin
Given một workflow có requestId, operationId, eventId và idempotency key
When điều tra timeout hoặc duplicate delivery
Then phân biệt attempt, job, event và business intent
And không dùng operationId như chứng cứ authorization
```

### AC-31 — Rollback xem xét trạng thái dữ liệu mới

```gherkin
Given v2 đã ghi business state REVOKED
When release plan chuẩn bị rollback
Then kiểm khả năng old code đọc new data và contingency
And không giả định revert binary tự undo state hoặc side effects
```

### AC-32 — Quota thay đổi là rủi ro compatibility

```gherkin
Given đối tác được cấp rate limit trong contract
When platform đề xuất giảm quota hoặc concurrency
Then API/product owner đánh giá tác động lên batch và client retries
And thông báo/migration được thực hiện theo policy
```

### AC-33 — Thông báo thay đổi có nội dung hành động

```gherkin
Given v1 sắp deprecated/sunset
When owner thông báo cho affected consumers
Then thông báo nêu API fields/behavior, timeline, sandbox, SDK và support
And không chỉ gửi câu 'hãy nâng cấp sớm'
```

### AC-34 — Exception được giới hạn và có hạn

```gherkin
Given một đối tác chưa thể migrate kịp
When migration DRI đề nghị hỗ trợ v1 ngoại lệ
Then exception ghi consumer, operation, owner, expiry và mitigation
And không miễn security controls hoặc chấp nhận data exposure
```

### AC-35 — Quyết định phải truy vết và tái lập

```gherkin
Given một candidate v2 đã review và chuẩn bị release
When auditor kiểm trạng thái
Then có baseline, RFC/ADR, approvals, diff, tests, rollout và runbook
And thấy rõ design-approved hay production-release-approved
```

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Rủi ro | Cách hiểu đúng |
| --- | --- | --- |
| “Ai code endpoint là người tự quyết contract.” | Đổi schema không tham vấn domain/consumer. | Một DRI phối hợp quyền quyết định từng nhóm. |
| “Gateway sở hữu API vì URL nằm ở gateway.” | Bỏ trống business semantics. | Gateway sở hữu edge, contract owner sở hữu giao diện công bố. |
| “Domain đổi database field là API đổi theo.” | Public contract gãy. | Adapter ổn định representation theo version. |
| “Mọi người cùng A mới công bằng.” | Không có quyết định cuối. | Một A cho mỗi quyết định, nhiều C/R tùy cần. |
| “Có quyền merge OpenAPI là được release.” | Không có compatibility gate. | Design authority khác release approval. |
| “OpenAPI mô tả hết hợp đồng.” | Quên side effects, timing và data rights. | Schema + semantics docs + SLO + tests. |
| “Provider v2 test xanh đủ cho v1.” | SDK cũ hỏng. | Tests cho mọi version được hỗ trợ. |
| “Thêm output enum luôn tương thích.” | Exhaustive switch crash. | CDC/SDK và unknown-state handling. |
| “201 sang 202 chỉ là performance optimization.” | Accepted bị nhầm completed. | New async contract và status resource. |
| “202 bảo đảm job bền vững tự động.” | Worker restart làm mất job. | Durable admission theo cam kết. |
| “Hai URI version là hai tài nguyên nghiệp vụ.” | Duplicate certificate. | Canonical identity và adapters. |
| “Client có quyền phủ quyết vô thời hạn.” | Hệ thống không thể tiến hóa. | Support policy, risk review, escalation. |
| “Cần giữ lỗ hổng để tương thích.” | Data breach. | Security priority, controlled migration. |
| “Rollback code hoàn tác business state.” | Mất dữ liệu/side effects. | Expand–migrate–contract, contingency. |
| “Webhook chỉ là implementation detail.” | Event consumer gãy. | Event contract owner, schema và dedup. |
| “Không có GET nghĩa không còn consumer.” | Webhook-only/batch/DR bị bỏ quên. | Registry, expected cadence, business evidence. |
| “Quota chỉ là hạ tầng, đổi thoải mái.” | 429 làm batch fail. | Operational compatibility review. |
| “SRE 200 nghĩa business operation hoàn tất.” | 202 job vẫn pending. | Terminal success metrics. |
| “Mỗi đội test phần mình đủ rồi.” | Lỗi nằm ở ranh giới. | Shared E2E journeys với owners rõ. |
| “Deprecation header đủ thông báo.” | Offline/batch bỏ lỡ. | Owner outreach, docs, portal và SDK. |
| “ADR accepted nghĩa có thể deploy.” | Design review lẫn release gate. | Separate sign-offs và evidence. |
| “Một GET v2 là migration done.” | Critical POST vẫn v1. | Verify toàn bộ workflow. |
| “Có thể gửi token vào ticket cho nhanh.” | Lộ credential. | Redaction và correlation ID. |

## 39. Checklist trước khi chấp thuận thay đổi hợp đồng liên nhóm

- [ ] Có **contract owner, DRI, domain authority, platform owner, consumer owner và on-call** rõ ràng.
- [ ] RACI gán A/R/C/I cho những quyết định cần thiết; không có trách nhiệm bị bỏ trống.
- [ ] Có kế hoạch thay owner/escalation khi team tái tổ chức.
- [ ] Contract registry ghi versions, published spec, environment, SLO, support và consumers.
- [ ] Không lưu raw token, secrets hoặc PII trong registry/RFC/ADR/telemetry.
- [ ] Có problem statement và business requirement thật, không chỉ đổi tên field vì thẩm mỹ.
- [ ] RFC ghi alternatives, affected endpoints, stakeholders, risks và migration timeline.
- [ ] Có baseline published/deployed được pin đúng version.
- [ ] Đã phân tích **request, response, behavior, security, operational compatibility**.
- [ ] Đã kiểm field required/optional, nullability, enum, data type, timezone, units, defaults.
- [ ] Đã đánh giá HTTP status, error codes, headers, content negotiation, links, caching.
- [ ] Đã đánh giá idempotency, timeout, retries, 201/202, operation status, events/webhooks.
- [ ] Domain authority xác nhận state transitions và data source-of-truth.
- [ ] Security/privacy authority xác nhận tenant/object permissions và data classification.
- [ ] Không có đường bypass qua API version cũ hoặc shared cache sai identity.
- [ ] OpenAPI/schema docs, examples, SDK hướng dẫn cùng đúng contract version.
- [ ] ADR ghi quyết định, rationale, trade-offs, open questions và owner chốt.
- [ ] Consumer owners/SDK owners đã có kênh review, thời hạn và escalation.
- [ ] Có provider contract tests và compatibility diff với published baseline.
- [ ] Có CDC/SDK compatibility tests cho consumer quan trọng; coverage gaps được ghi.
- [ ] Có E2E và negative tests cho auth, wrong tenant, cache, rate limit, 5xx/timeout.
- [ ] Có test durable job admission và terminal result nếu dùng async 202.
- [ ] Có test idempotent retry và không tạo duplicate business side effects.
- [ ] Có test event/webhook schema, signature, duplicate delivery và receiver handling.
- [ ] Release gate chặn breaking chưa phê duyệt, security regression và unknown risks.
- [ ] Waivers/exception có operation, impacted consumers, owner, expiry, mitigation.
- [ ] Có phương án expand–migrate–contract cho storage/event schema, deploy lệch nhịp.
- [ ] Có v1/v2 routing, data adapters, rollback/contingency cho dữ liệu đã commit.
- [ ] Có migration guide, sandbox và test fixtures cho affected consumers.
- [ ] Có inventory client offline, batch theo tháng/quý và DR-only.
- [ ] Có chính sách deprecation/sunset và nhiều kênh thông báo được phê duyệt.
- [ ] Có tiêu chí **business workflow migrated**, không chỉ một request v2.
- [ ] Có rollout/canary, quotas, SLO/error budget và stop/rollback criteria.
- [ ] Có request ID, trace ID, operation ID, event ID và cách liên kết an toàn.
- [ ] Có incident commander, communications owner và on-call runbook xuyên service.
- [ ] Có consumer-facing support contact không buộc đối tác hiểu nội bộ hệ thống.
- [ ] Có kế hoạch đối soát third-party dependencies và vendor error mapping.
- [ ] Có version telemetry, p95/p99, error ratio, 429, job completion và quota.
- [ ] Có biên bản go/no-go, release evidence và người chịu trách nhiệm cuối.
- [ ] Chưa nhầm kỹ thuật WRITE PASS với Content QA chuyên môn hoặc publish.

**Ghi nhớ:** Ở ranh giới nhiều hệ thống, **API contract cần một đầu mối chịu trách nhiệm cuối cùng nhưng không thể được thay đổi tùy tiện bởi một nhóm đơn lẻ**. Domain quyết định sự thật nghiệp vụ; API owner chịu trách nhiệm schema, HTTP, version và tính tương thích; gateway, security, SRE và consumer sở hữu phần thực thi được phân công. Cơ chế phối hợp hiệu quả gồm **contract inventory, DRI/RACI, RFC/ADR, published baseline, provider–consumer tests, release gate, migration, truyền thông và incident ownership**. Mục tiêu là giúp các nhóm tiến hóa độc lập **mà không phá consumer còn được hỗ trợ, không đánh đổi bảo mật, dữ liệu, độ tin cậy và khả năng tương thích**.



