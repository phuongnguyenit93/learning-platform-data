# Checklist data, identity và authorization trong secure design

## 1. Mục đích: biến yêu cầu bảo mật thành điều kiện kiểm chứng

Trong một buổi review kiến trúc, ba câu hỏi thường đi liền nhau:

1. **Data:** Hệ thống đang thu thập, lưu, chuyển, xuất và xóa dữ liệu gì? Ai sở hữu dữ liệu và ranh giới nào bảo vệ nó?
2. **Identity:** Ai hoặc workload nào thực sự thực hiện thao tác? Danh tính được chứng minh bằng nguồn và cơ chế nào?
3. **Authorization:** Danh tính đó được phép làm **hành động cụ thể** trên **tài nguyên cụ thể** trong **bối cảnh và thời gian cụ thể** hay không?

Nếu trả lời riêng lẻ, ta dễ bỏ sót đường khai thác: một API có token hợp lệ nhưng đọc hóa đơn tenant khác; một database được mã hóa nhưng tài khoản ứng dụng có thể xuất toàn bộ dữ liệu; một worker được xác thực bằng mTLS nhưng nhận lệnh từ message cũ có quyền đã bị thu hồi.

**Checklist secure design** là tập câu hỏi có **đối tượng áp dụng, bằng chứng, điều kiện PASS/BLOCK và người chịu trách nhiệm**. Checklist không phải cam kết “tick đủ ô là hệ thống an toàn”; nó giúp nhóm phát hiện giả định, kiểm soát thiết kế và đưa ra quyết định có thể được kiểm chứng.

Bài học thuộc chương **Checklist secure design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, với mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

**Kết quả học tập:** người học có thể dùng bộ checklist thống nhất để đánh giá thiết kế API, service, data pipeline, hệ thống đa tenant, công cụ admin và xử lý bất đồng bộ; phân biệt kiểm soát đã chứng minh với điều chưa kiểm tra; thiết kế negative tests và release gate bảo đảm không đánh đổi quyền/riêng tư để lấy khả dụng.

> **Quy tắc nền:** Một checkbox chỉ được ghi **PASS** khi có bằng chứng rằng **kiểm soát cần thiết tồn tại và có tác dụng ở đường đi thực**, không chỉ vì tài liệu thiết kế tuyên bố như vậy.

## 2. Hướng dẫn sử dụng checklist và trạng thái review

Mỗi mục kiểm tra có mã định danh: **D** cho dữ liệu, **I** cho danh tính, **A** cho authorization, **X** cho kiểm tra giao nhau và **V** cho verification/release. Tùy mức độ rủi ro, một mục có thể được mở rộng thành nhiều test case.

### 2.1. Trạng thái không được nhập nhằng

| Trạng thái | Định nghĩa | Cách xử lý |
| --- | --- | --- |
| **PASS** | Kiểm soát áp dụng và có bằng chứng đủ cho phạm vi được đánh giá | Gắn evidence ID, phiên bản và ngày kiểm tra |
| **FAIL** | Có phản ví dụ chứng minh vượt ranh giới, thiếu kiểm soát hoặc không đáp ứng yêu cầu | Mở finding, ưu tiên khắc phục |
| **UNVERIFIED** | Chưa đủ bằng chứng hoặc test chưa chạy | Không tự tính là PASS; có owner và deadline |
| **N/A** | Không áp dụng, có lý do và người phê duyệt | Nêu giả định và điều kiện sẽ khiến mục áp dụng |
| **ACCEPTED_RISK** | Rủi ro đã được người có thẩm quyền chấp nhận trong phạm vi và thời hạn cụ thể | Gắn biện pháp bù đắp, hạn review, không đổi thành PASS |

**Ví dụ:** “Không dùng nhiều tenant” không nên lập tức đánh dấu tất cả mục tenant isolation là N/A nếu dữ liệu còn thuộc nhiều khách hàng hoặc nhiều môi trường chung. Cần xác định **định nghĩa tenant thực của sản phẩm**.

### 2.2. Mẫu bản ghi cho một mục checklist

```yaml
check_id: A-04
question: "Mọi đường đọc invoice đều kiểm tra quyền trên đúng resource?"
scope: "production API v1/v2, export worker và support console"
expected_control: "actor-action-resource-tenant authorization"
evidence:
  - "test-cross-tenant-invoice-read"
  - "domain-PEP-policy-version-12"
  - "data-plane-scoped-query-review"
observed_result: "DENY trên invoice khác tenant; không có side effect"
status: PASS
owner_role: "invoice-service-team"
reviewed_version: "release-candidate-27"
```

Mẫu trên chỉ mô tả hồ sơ review. **Không chứa secret, token thật hoặc dữ liệu cá nhân** trong evidence. Một kết quả PASS ở staging không tự chứng minh production cùng policy và quyền hiệu lực; ghi rõ môi trường.

### 2.3. Đầu vào tối thiểu trước khi review

- Danh sách luồng nghiệp vụ và tài sản quan trọng (đọc, tạo, cập nhật, xóa, export, payment, approve).
- Data-flow diagram có entry point, storage, service, queue, external provider và người vận hành.
- Danh mục người dùng, workload identities, CI/CD, support và break-glass.
- Danh sách tài nguyên, trường dữ liệu nhạy cảm, tenant/owner và nguồn sự thật.
- Bản mô tả policy/quyền hiệu lực, cấu hình mã hóa, retention và secrets.
- Các **security invariants**: điều không bao giờ được xảy ra, kể cả khi dependency lỗi.
- Bộ kiểm thử dự kiến và cách kiểm tra side effect sau quyết định từ chối.

Nếu kiến trúc chưa có một trong các đầu vào, ghi **UNVERIFIED** hoặc mở action item; không tự bịa một giả định để hoàn thiện biểu mẫu.

## 3. Bản đồ kiến trúc dùng xuyên suốt bài học

Ví dụ một nền tảng SaaS quản lý hóa đơn đa tenant gồm: Browser/API client, Gateway, Identity Provider (IdP), Invoice Service, Authorization Service, Database, Export Worker, Object Storage, Notification Service, Audit Store và CI/CD.

```mermaid
flowchart LR
    C["User / partner"] -->|B1: HTTP, token, identifiers| GW["Gateway"]
    IDP["Identity Provider"] -->|Identity / keys| GW
    GW -->|B2: verified caller| API["Invoice Service / PEP"]
    API -->|B3: policy question| PDP["Authorization / PDP"]
    PDP --> MEM[("Membership / grants")]
    API -->|B4: scoped query| DB[("Invoice DB")]
    API -->|B5: approved intent| MQ["Queue / outbox"]
    MQ -->|B6: event| W["Export Worker / PEP"]
    W -->|B7: server-chosen prefix| ST[("Object Storage")]
    API --> AUD[("Audit Store")]
    W --> AUD
    CI["CI/CD"] -->|B8: deploy identity| API
    SM["Secret Manager / KMS"] --> API
    SM --> W
```

Các ranh giới **B1–B8** cần câu trả lời về **nguồn dữ liệu, identity, quyền, điều kiện lỗi và side effect**. Một đường đi đã được xác thực ở Gateway không làm các đường tới database, queue hoặc object storage trở nên đáng tin vô điều kiện.

### 3.1. Bảng luồng dữ liệu và quyền

| Luồng | Dữ liệu đi qua | Nguồn không tin cậy | Tác dụng | Rủi ro kết hợp |
| --- | --- | --- | --- | --- |
| Client → API | Invoice ID, token, field update | Path/body/header | Đọc/ghi dữ liệu | BOLA/IDOR, mass assignment |
| API → PDP | Actor, action, resource metadata | Context nếu chưa xác minh | Quyết định ALLOW/DENY | Policy dùng tenant tự khai |
| API → DB | Query và tenant scope | Query builder, identifier | Truy cập data plane | Thiếu tenant filter, SQL injection |
| API → Queue | Job, actor/tenant reference | Event producer/legacy adapter | Trì hoãn side effect | Replay, quyền đã hết hạn |
| Worker → Storage | Export file/key và credential | Job/message | Tạo artifact | Xuất dữ liệu ngoài tenant |
| CI/CD → Runtime | Image, config, secret, role | Code PR, pipeline inputs | Thay code/quyền production | Privilege escalation |

**Bước review đầu tiên:** Vẽ thêm các đường thường bị bỏ quên: legacy API, admin/support console, direct DB connections, backup/restore, analytics, webhook, search index, cache và endpoint download.

## 4. Những bất biến phải kết nối data, identity và authorization

Một checklist tốt cần bắt đầu bằng **các câu có thể bị kiểm thử làm sai**, không chỉ yêu cầu “phải an toàn”.

Ví dụ với nền tảng hóa đơn:

1. **Tính bí mật:** Principal tenant A không xem danh sách, chi tiết, count, search snippet hoặc export của tenant B nếu không có cross-tenant grant hợp lệ.
2. **Tính toàn vẹn:** Chỉ actor có `invoice.approve` trên hóa đơn đang chờ duyệt mới chuyển trạng thái, tuân quy tắc tách nhiệm vụ nếu có.
3. **Nguồn tenant:** Tenant/resource owner lấy từ identity và dữ liệu có thẩm quyền, không từ `X-Tenant-ID` hoặc JSON body tự khai.
4. **Đặc quyền tối thiểu:** Workload không thể lấy secret, backup hoặc cấp role không liên quan đến chức năng được duyệt.
5. **Không phát tán thừa:** Export và analytics chỉ chứa field được phép, có nơi lưu, người nhận và thời hạn kiểm soát.
6. **Không tạo quyền qua lỗi:** Thiếu token, metadata, grant, PDP hoặc policy version không tự biến thành ALLOW.
7. **Thời gian:** Grant hết hạn hoặc bị thu hồi không tiếp tục cấp quyền vượt giới hạn freshness được thiết kế.
8. **Side effect:** Nếu authorization từ chối, không có database write, event, object hoặc payment operation trái phép.

### 4.1. Bất biến hình thức

```text
For every principal p, action a, resource r, context c:
    if not authorized(p, a, r, c):
        no protected data or side effect for r may be exposed
        to p through any entry point, queue, cache or version.

For every sensitive output o:
    fields(o) must be a subset of the approved projection
    for its actor, purpose, resource and delivery channel.
```

Chúng phải áp dụng với **đường thành công, đường lỗi, retry, failover, rollback và các phiên bản chạy song song**. Nếu có chia sẻ cross-tenant được phê duyệt, `authorized` cần mô tả grant cụ thể; không thay bằng phép so tenant cứng nhắc.

## 5. Checklist D1 — Phân loại và kiểm kê dữ liệu

Không thể bảo vệ dữ liệu chưa được biết hoặc chưa xác định chủ sở hữu. Kiểm kê theo **loại dữ liệu, nơi tồn tại, nguồn sự thật và phạm vi người có thể truy cập**.

| Mã | Câu hỏi kiểm tra | Bằng chứng đề xuất |
| --- | --- | --- |
| **D-01** | Đã nhận diện loại dữ liệu: công khai, nội bộ, nhạy cảm, secret, metadata, dữ liệu cá nhân/kinh doanh? | Data inventory và classification standard nội bộ |
| **D-02** | Mỗi dataset có business owner, technical owner, nguồn sự thật và lý do sử dụng? | Data catalog/owner mapping |
| **D-03** | Đã liệt kê **bản sao** ở cache, search, logs, analytics, exports, backup, DLQ và môi trường thử nghiệm? | Data-flow map và storage inventory |
| **D-04** | Có phạm vi tenant, workspace, account, region và môi trường cho từng dataset? | Schema/metadata và tenant model |
| **D-05** | Field nào do client cấp, field nào do server cấp, field nào đến từ đối tác? | Input provenance/DTO map |
| **D-06** | Dữ liệu chưa xác định owner/tenant có bị chặn hoặc cách ly khỏi luồng nhạy cảm? | Missing-owner negative test |
| **D-07** | Có phân biệt dữ liệu gốc, dữ liệu suy diễn, kết quả tổng hợp và metadata có khả năng tiết lộ? | Classification theo output/sink |
| **D-08** | Data owner đã duyệt bên nhận và purpose của các luồng xuất ra ngoài? | Data-sharing approval, contract |
| **D-09** | Các phụ thuộc vào dữ liệu nhạy cảm có được giảm scope, tránh copy toàn bộ record? | Field projection/code review |
| **D-10** | Khi thay schema hoặc thêm nguồn data mới, inventory/policy có được cập nhật theo release? | Change checklist và ownership |

### 5.1. Vì sao metadata cũng cần phân loại?

Endpoint trả `404` nhưng search count, trace hay lỗi chi tiết cho biết một hóa đơn tồn tại trong tenant B vẫn có thể gây **rò rỉ thông tin**. Danh sách customer ID, tên file, project slug, payment status, số bản ghi hay trạng thái pending approval có thể tiết lộ thông tin kinh doanh dù không hiển thị nội dung chính.

Khi review, hỏi: **“Kẻ không có quyền đọc nội dung có còn suy ra được sự tồn tại, loại, số lượng hoặc thuộc tính của dữ liệu không?”**

### 5.2. Bài tập nhanh

Giả sử `GET /invoices` chỉ trả dữ liệu Alpha nhưng trường `totalCount` được tính trước khi lọc tenant. Đánh dấu:

- D-03: FAIL nếu không tính tới search/aggregation như một bản sao dữ liệu.
- D-07: FAIL vì metadata count ngoài quyền.
- A-04/A-09 (ở phần sau): FAIL nếu resource authorization không áp cho query/aggregation.

Không sửa chỉ bằng cách ẩn `totalCount` trên UI; cần thay phạm vi tính ở backend và kiểm thử các đường khác.

## 6. Checklist D2 — Tối thiểu hóa, mục đích và vòng đời dữ liệu

**Data minimization** giảm blast radius: dữ liệu không cần lưu thì không thể bị lộ từ hệ thống đó. Tuy nhiên “xóa mọi thứ sớm nhất” không phải lúc nào cũng đúng với nghĩa vụ ghi nhận nghiệp vụ, khôi phục hoặc yêu cầu pháp lý; phải phân loại theo mục đích, chính sách và khu vực áp dụng.

| Mã | Câu hỏi | Cách xác minh |
| --- | --- | --- |
| **D-11** | Mỗi field được thu thập có mục đích nghiệp vụ rõ và được phê duyệt? | Data–purpose mapping |
| **D-12** | API chỉ trả field cần thiết cho actor/action, không serialize nguyên entity? | Response projection tests |
| **D-13** | Worker/search/analytics dùng dữ liệu tổng hợp hoặc rút gọn khi đủ, thay vì full PII? | Pipeline contracts |
| **D-14** | Có retention và deletion rule cho primary, cache, export, DLQ, log, backup? | Lifecycle runbook, TTL evidence |
| **D-15** | Xóa/ẩn danh có cân nhắc backup và khả năng khôi phục dữ liệu cũ, với giới hạn được công bố? | Backup/recovery policy |
| **D-16** | Dữ liệu không được tái dùng cho purpose khác khi chưa có cơ sở/approval phù hợp? | Use-case review |
| **D-17** | Có thể truy vết data lineage cho bản sao hoặc derived outputs nhạy cảm? | Lineage map và export ownership |
| **D-18** | Test/staging dùng dữ liệu giả hoặc được bảo vệ, không copy production PII/secret tùy tiện? | Environment/data controls |
| **D-19** | Có cleanup cho orphaned objects, expired grants và export jobs không? | Scheduler/TTL tests |
| **D-20** | Việc xóa dữ liệu có tránh mất dữ liệu/nhật ký cần cho audit và recovery theo policy? | Approved retention & deletion test |

### 6.1. Ví dụ tối thiểu hóa kết quả đọc

Một API báo cáo doanh thu chỉ cần `invoice_id`, `total_minor`, `status` và kỳ tổng hợp. Trả thêm `customer_identity_document` hoặc `payment_method_token` làm tăng rủi ro mà không cải thiện kết quả báo cáo.

```python
# MINH HỌA: Chỉ map những trường được phép ra DTO.
def to_finance_summary(invoice, decision):
    require(decision.allows("invoice.read_summary", invoice.id))
    return {
        "invoice_id": invoice.id,
        "total_minor": invoice.total_minor,
        "status": invoice.status,
    }
```

Trong triển khai thật, `decision` phải gắn với principal/tenant/resource và đủ mới. Việc chọn field ở response là hàng rào cuối; DB query/projection cũng nên giảm dữ liệu đọc khi khả thi.

## 7. Checklist D3 — Dữ liệu di chuyển qua trust boundary

**Input validation** chỉ là một phần của bảo vệ dữ liệu. Cần kiểm tra **nguồn, biểu diễn, dữ liệu cho phép và sink**:

| Mã | Câu hỏi | Kỹ thuật/evidence |
| --- | --- | --- |
| **D-21** | HTTP body, header, path, query có giới hạn kích thước, độ sâu và thời gian xử lý? | Gateway/framework limits, malformed input tests |
| **D-22** | Schema nghiêm ngặt theo operation, không mass assign server-owned fields? | DTO allowlist và extra-field tests |
| **D-23** | Có xử lý kiểu/số nguyên/Unicode/canonicalization nhất quán giữa gateway và service? | Parser differential tests |
| **D-24** | Query database dùng parameter binding; dynamic identifiers có allowlist? | Code scan và injection tests |
| **D-25** | Dữ liệu được encode **theo output context** (HTML, JSON, CSV, shell...) thay vì “sanitize chung”? | Sink-specific tests |
| **D-26** | URL/đích mạng do client chọn có chính sách chống SSRF và egress giới hạn? | Destination allowlist, network tests |
| **D-27** | Consumer kiểm tra event schema, producer, resource binding và replay? | Queue tests |
| **D-28** | Webhook xác thực nguồn, chữ ký và business state, không tin `success=true` trong body? | Invalid-signature/replay tests |
| **D-29** | Dữ liệu cross-boundary có giới hạn field/recipient/purpose và TTL? | API/event contract |
| **D-30** | Khi parser, dữ liệu đích hoặc mapping thiếu/không rõ, không tự chuyển thành giá trị có quyền cao? | Unknown/indeterminate tests |

### 7.1. Bảo vệ ở đúng nơi tác dụng xảy ra

Nếu Gateway đã validate `invoiceId` là một chuỗi hợp lệ, domain service vẫn phải kiểm tra **invoice đó thuộc ai và actor có quyền gì**. Nếu exporter nhận một event có schema hợp lệ, worker vẫn phải kiểm tra quyền xuất và job intent. **Valid input ≠ authorized operation.**

### 7.2. Tránh parser differential

Một proxy có thể xử lý duplicate JSON key hoặc path percent-encoding khác downstream. Khi tầng A authorize trên một ID nhưng tầng B thực thi trên ID khác, kiểm soát có thể bị bypass. Thiết kế hợp đồng biểu diễn rõ, từ chối input mơ hồ, dùng parser được duy trì và chạy integration test xuyên gateway–service.

## 8. Checklist D4 — Mã hóa, khóa và bảo vệ nơi lưu

Mã hóa giúp bảo vệ bí mật khi truyền và khi lưu trong phạm vi đe dọa tương ứng, nhưng **không thay thế phân quyền**: người có credential giải mã và quyền đọc vẫn có thể lấy plaintext.

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **D-31** | Đường truyền dữ liệu nhạy cảm dùng TLS hoặc bảo vệ transport phù hợp, xác minh peer đúng? | TLS/service-to-service config, handshake tests |
| **D-32** | Dữ liệu lưu trữ nhạy cảm được mã hóa theo threat model và yêu cầu tổ chức? | Storage/DB encryption configuration |
| **D-33** | Key/secret có owner, phạm vi và quyền quản lý riêng với quyền sử dụng? | KMS/IAM grant review |
| **D-34** | Không hard-code password/token/private key trong repo, image, CI logs hoặc client bundle? | Secret scanning và build artifact review |
| **D-35** | Có rotation/revocation cho credential, certificate, signing/encryption keys theo loại? | Key lifecycle/runbook và drill |
| **D-36** | Khi đổi khóa mã hóa, dữ liệu và backup cũ còn có đường giải mã/restore được kiểm chứng? | Rewrap/restore tests |
| **D-37** | Key access được phân quyền theo workload, môi trường, tenant hoặc mục đích khi cần? | KMS/secret-manager negative tests |
| **D-38** | Object storage, backups, snapshots, replica và exports không tự public hoặc cấp wildcard? | Data-plane IAM/ACL tests |
| **D-39** | Signed URL hoặc bearer capability có method/resource scope, TTL và không lộ qua log? | URL issuance/download tests |
| **D-40** | Cấu hình audit/quyền xem dữ liệu mã hóa và dữ liệu đã giải mã phù hợp? | Access evidence và audit policy |

### 8.1. Tách các loại rotation

- **Mật khẩu DB/API key:** cần kiểm soát luồng tạo mới, phân phối, switch, drain, revoke, connection pools và active sessions.
- **JWT signing key:** publish public verification key mới trước khi issuer bắt đầu ký mới; bảo vệ `kid`/issuer/audience và không fail-open.
- **TLS/mTLS:** kiểm tra trust chain/SAN, listener reload và trust-bundle overlap nếu thay CA.
- **KMS encryption key:** dữ liệu/backup cũ có thể còn phụ thuộc old key để giải mã; không hủy trước khi có bằng chứng restore.

Nếu secret nghi bị lộ, quy trình khẩn cấp có thể cần thu hồi ngay dù phát sinh gián đoạn. Không giữ credential compromised chỉ vì checklist yêu cầu “zero downtime”.

## 9. Checklist D5 — Tenant, cache, search, export và backup

Một hệ thống đa tenant không đạt cách ly chỉ vì có cột `tenant_id`. Các bản sao và đường ra cũng phải bảo vệ đúng phạm vi.

| Mã | Câu hỏi | Test trọng tâm |
| --- | --- | --- |
| **D-41** | Tenant của resource có nguồn có thẩm quyền, không lấy từ request tự khai? | Body/header tenant spoofing |
| **D-42** | DB query/joins/ràng buộc sử dụng tenant scope, tránh liên kết chéo? | Cross-tenant SQL/integration tests |
| **D-43** | Nếu có RLS, runtime role không bypass và tenant session không rò qua connection pool? | DB role/RLS negative tests |
| **D-44** | Cache hit không bỏ domain authorization và cache key/projection phản ánh scope? | Warm cache ở tenant A, request ở B |
| **D-45** | Search filter, count, facet, pagination, suggestion và snippet chỉ thấy dữ liệu được phép? | Search cross-tenant tests |
| **D-46** | Export job kiểm tra quyền trên tất cả tài nguyên, field và người nhận? | Mixed-tenant export test |
| **D-47** | Storage key/prefix do server quyết định và download kiểm tra quyền riêng? | Object guess/signed URL tests |
| **D-48** | Analytics/report/BI và backup/restore có scope, ACL và người vận hành rõ? | BI/backup role audit |
| **D-49** | Data migration/reindex/rollback không gán nhầm owner hoặc phục hồi grant cũ? | Mixed-version/replay tests |
| **D-50** | Có quota/bulkhead/rate limit để một tenant không dễ làm nghẽn tenant khác? | Tenant load isolation tests |

### 9.1. Một cache key có thể làm hỏng thiết kế tốt

```python
# KHÔNG AN TOÀN nếu ID trùng giữa tenant hoặc response phụ thuộc quyền.
key = f"invoice:{invoice_id}"

# Minh họa: cache của authorized projection gắn đủ scope.
key = cache_key(
    tenant_id=decision.allowed_tenant,
    resource_id=invoice_id,
    action="invoice.read_detail",
    field_scope=decision.allowed_fields,
    policy_version=decision.policy_version,
)
```

Không phải mọi cache phải chứa principal ID: có thể cache dữ liệu nội bộ và **authorize mỗi lần trả**. Nhưng nếu cache trực tiếp chứa **response đã cắt theo quyền**, cache key/TTL/invalidation phải tương ứng với những thuộc tính ảnh hưởng kết quả. Một cache hit không được là đường bypass.

## 10. Checklist I1 — Danh tính người dùng và đăng nhập

**Authentication (authn)** chứng minh danh tính theo chính sách, không chứng minh actor được phép làm mọi việc. Checklist này tập trung vào nguồn tin cậy và vòng đời identity.

| Mã | Câu hỏi | Bằng chứng/test |
| --- | --- | --- |
| **I-01** | Đã liệt kê tất cả human identity: user, admin, support, auditor, partner, service operator? | Identity inventory |
| **I-02** | Cơ chế đăng nhập phù hợp mức rủi ro và mô hình đe dọa (ví dụ MFA/phishing-resistant khi cần)? | Auth policy và test luồng đăng nhập |
| **I-03** | Tài khoản, thông tin khôi phục và enrollment factor có chống giả mạo/chiếm đoạt? | Account recovery review |
| **I-04** | Session được cấp, ràng buộc, hết hạn và thu hồi theo chính sách? | Session lifecycle tests |
| **I-05** | Không tin user ID, role hoặc tenant do raw header/body/cookie tự khai? | Spoofing tests |
| **I-06** | Đã xử lý việc user là thành viên nhiều tenant và active tenant có kiểm chứng? | Membership/context tests |
| **I-07** | Tài khoản vô hiệu/nhân sự nghỉ việc mất đường đăng nhập và quyền hiệu lực trong giới hạn yêu cầu? | Deprovisioning/expiry tests |
| **I-08** | Có kiểm soát brute-force/credential stuffing ở mức phù hợp và không khóa tài khoản vô tội tùy tiện? | Rate-limit/account protections |
| **I-09** | Flow đổi mật khẩu/MFA/reset/recovery không vô tình cấp quyền cao hơn? | Recovery abuse tests |
| **I-10** | Có tách danh tính bình thường và danh tính đặc quyền khi cần, audit các thao tác nhạy cảm? | Admin identity review |

### 10.1. Session cookie và ứng dụng web

Với session dựa trên cookie, nên review các thuộc tính như `Secure`, `HttpOnly` và `SameSite` theo ngữ cảnh; bảo vệ chống CSRF cho các thao tác thay đổi trạng thái khi cần; kiểm tra session fixation, logout và thời hạn phiên. `SameSite` không phải biện pháp thay thế đầy đủ cho mọi cơ chế chống CSRF.

Đối với ứng dụng mobile/API dùng bearer token, phải đánh giá lưu trữ token, audience/scope, refresh flow, đường log và điều kiện bị thu hồi. Không đưa long-lived bearer secret vào URL, trace hoặc analytics.

### 10.2. Một người dùng có hai tenant không đồng nghĩa có quyền tổng hợp

Ví dụ user `alice` có role `viewer` tại tenant Alpha và `editor` tại tenant Beta. Khi active tenant là Alpha, API không được dùng role editor của Beta để sửa invoice Alpha. Tenant selection phải gắn với principal/session **đã xác minh** và tài nguyên phải được tra từ nguồn có thẩm quyền.

## 11. Checklist I2 — Workload identity và service-to-service

Workload là service, job, container, CI runner, automation hoặc connector. Một secret dùng chung khiến khó thu hồi, không rõ owner và tăng blast radius.

| Mã | Câu hỏi | Bằng chứng/test |
| --- | --- | --- |
| **I-11** | Mỗi service/worker/CI job có identity phù hợp trách nhiệm, không dùng chung credential quyền cao vô lý? | Workload identity inventory |
| **I-12** | Service-to-service auth xác minh peer/workload, đúng audience/issuer/scope hoặc mTLS policy? | Internal call tests |
| **I-13** | Workload được cấp secret theo nhu cầu, môi trường và thời hạn; không có default production secret ở staging? | Secret-manager IAM |
| **I-14** | Không dùng IP nội bộ, tên service hoặc header tự khai làm bằng chứng danh tính duy nhất? | Internal spoofing tests |
| **I-15** | Runtime service không có quyền tạo role, sửa policy, quản trị secret hoặc deploy khi không cần? | Effective IAM/role tests |
| **I-16** | CI PR runner không nhận production secrets hoặc credential phát hành? | Untrusted PR negative tests |
| **I-17** | Role assumption và trust policy không cho phép principal khác tự nâng quyền? | Trust-chain/assume-role tests |
| **I-18** | Workload credentials có rotation/revocation, audit và không nằm trong image/log? | Lifecycle evidence |
| **I-19** | Thư viện/plugin chạy cùng process được đánh giá theo quyền và đầu vào chưa tin cậy? | Dependency/trust boundary review |
| **I-20** | Khi một service bị chiếm, blast radius được giới hạn bởi DB, network, secrets và IAM scopes? | Least privilege + containment tests |

### 11.1. Hai identity trong một yêu cầu

Khi Order Service gọi Billing Service, có ít nhất:

- **Workload identity:** Order Service là bên gọi được xác thực.
- **Business actor/intent:** Người dùng hoặc tác vụ được cấp phép yêu cầu đọc invoice.

Chỉ xác thực workload không đủ; nếu Billing dùng database account mạnh rồi đọc invoice ID do Order chuyển tiếp mà không kiểm tra business authorization, sẽ tạo **confused deputy**.

Một hợp đồng nội bộ nên có actor/intent reference được bảo vệ, action, resource, tenant binding và expiry. Callee phải xác minh nguồn intent, không tin `X-User-ID` từ raw request chỉ vì nó đến qua mạng riêng.

## 12. Checklist I3 — Token, khóa xác minh và credential lifecycle

Token và credential là vật liệu nhạy cảm có thể bị lạm dụng ngay cả khi user interface khóa chức năng.

| Mã | Câu hỏi | Bằng chứng/test |
| --- | --- | --- |
| **I-21** | Token được xác minh đúng issuer, audience, expiry, signature và algorithm allowlist? | Invalid-token/algorithm tests |
| **I-22** | Verifier chỉ dùng key/JWKS từ nguồn tin cậy; `kid` không tùy ý chọn secret hoặc URL do token khai? | Unknown-kid/key-confusion tests |
| **I-23** | Access token/refresh token/session có scope, TTL và quy trình thu hồi được định nghĩa? | Token lifecycle/revocation tests |
| **I-24** | Secret rotation được phối hợp để verifier và issuer không lệch phiên bản ngoài giới hạn? | Key rotation/JWKS cache tests |
| **I-25** | Token trao đổi/ủy quyền giữa service không bị nhân bản tới mọi downstream sai audience? | Delegation flow review |
| **I-26** | Credential mới không có scope rộng hơn credential cũ nếu không có phê duyệt? | Rotation permission diff |
| **I-27** | Trạng thái logout, password reset, role change và deprovisioning phản ánh đúng session/token contract? | Auth lifecycle tests |
| **I-28** | Có giới hạn quyền truy cập credential của operator và phương thức break-glass có audit? | IAM review và emergency drill |
| **I-29** | Token/credential không bị đưa vào body lỗi, tracing, metrics, customer-visible logs hoặc signed URL không kiểm soát? | Sensitive-data leakage tests |
| **I-30** | Khi credential nghi bị lộ, có thể revoke/giảm quyền và xử lý active sessions theo incident policy? | Emergency runbook |

### 12.1. Sai lầm “đã ký JWT nên tin mọi claim”

Một JWT có chữ ký hợp lệ vẫn có thể sai audience, hết hạn, thuộc issuer khác hoặc chứa role cũ không còn hợp lệ cho tài nguyên hiện tại. Đừng suy `role=admin` trong một token là quyền trên mọi tenant. Authorization phải xem policy và **resource context** phù hợp, nhất là với dữ liệu nhạy cảm.

### 12.2. Quy trình rotation khóa ký tóm tắt

Với JWT ký bất đối xứng, issuer thường **công bố public key mới trước**, chờ verifier tiếp nhận, rồi mới ký token mới bằng private key mới; giữ public key cũ trong thời gian token cũ hợp lệ theo policy. Nếu private key cũ bị lộ, có thể phải chấm dứt chấp nhận token cũ sớm hơn để ngăn giả mạo — không ưu tiên availability tuyệt đối bằng cách giữ key bị xâm phạm.

## 13. Checklist I4 — Provisioning, deprovisioning, hỗ trợ và khẩn cấp

Rủi ro identity không dừng ở login: nhiều sự cố đến từ tài khoản không còn owner, quyền tạm bị quên, automation cũ hoặc cơ chế hỗ trợ tự vượt tenant.

| Mã | Câu hỏi | Kiểm chứng |
| --- | --- | --- |
| **I-31** | Có quy trình tạo/sửa/khóa/xóa identity theo owner và nguồn nhân sự/đối tác có thẩm quyền? | Joiner–mover–leaver test |
| **I-32** | Role và tenant membership thay đổi theo quy trình phê duyệt phù hợp, không tự phê duyệt đặc quyền? | Admin change tests |
| **I-33** | Tài khoản service, bot, partner có owner và ngày review; không để orphaned credential? | Identity inventory reconciliation |
| **I-34** | Có phát hiện quyền tồn đọng hoặc credential lâu không dùng nhưng vẫn hợp lệ? | Usage evidence và access review |
| **I-35** | Support access giới hạn bởi ticket/purpose, resource, thời gian và field; không truy cập mọi tenant mặc định? | JIT policy và negative tests |
| **I-36** | Khi thực hiện impersonation/delegation hợp pháp, có ghi rõ acting-as và original operator? | Trace/audit integrity test |
| **I-37** | Break-glass dùng xác thực mạnh, quyền/tài nguyên tối thiểu có thể, cảnh báo và hậu kiểm? | Emergency access drill |
| **I-38** | Khi thu hồi JIT grant, session/token/cache/job còn tồn được xử lý theo giới hạn đã công bố? | Revocation propagation test |
| **I-39** | Có định kỳ kiểm tra quyền hiệu lực của cloud roles, KMS, DB, CI, IAM resource policies? | Access review / drift report |
| **I-40** | Identity lifecycle không phụ thuộc một tài khoản cá nhân duy nhất làm điểm hỏng? | Recovery and succession design |

**Lưu ý:** “Không thấy dùng quyền trong log 90 ngày” là tín hiệu cần xem xét, không phải bằng chứng quyền đó thừa. Một quyền khôi phục thảm họa có thể ít sử dụng; giải pháp nên là quyền **JIT/break-glass có diễn tập**, thay vì giữ admin credential thường trực hoặc xóa không có phương án thay thế.

### 13.1. Mẫu yêu cầu support có giới hạn

```yaml
# Hồ sơ grant minh họa, không phải token được chấp nhận trực tiếp.
subject: support-operator-4
purpose: investigate_invoice_sync
ticket: INC-210
tenant: alpha
resources: [inv-a-19]
actions: [invoice.read_redacted]
not_before: "2026-12-03T08:00:00Z"
expires_at: "2026-12-03T10:00:00Z"
approval: approved_by_authorized_on_call
audit_required: true
```

Không nhận những giá trị trên từ request body rồi tự xem là grant. Hệ thống phải lưu/phát hành grant tại nguồn có thẩm quyền và kiểm chứng trạng thái, thời hạn, người cấp cùng điều kiện trước side effect.

## 14. Checklist A1 — Mô hình phân quyền và nguyên tắc mặc định từ chối

**Authorization (authz)** trả lời “có được làm hành động này với tài nguyên này trong ngữ cảnh này không?”. Nó khác với authentication và input validation. Một user đã đăng nhập, có role `finance` và gửi ID hợp lệ vẫn có thể **không được xem invoice cụ thể**.

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **A-01** | Có action catalog đủ hẹp: `read_detail`, `export`, `approve`, `refund`, `grant`? | Permission matrix |
| **A-02** | Mọi action nhạy cảm có resource scope và business owner duyệt? | Actor–action–resource mapping |
| **A-03** | Policy dùng default deny cho tác vụ được bảo vệ, xử lý UNKNOWN/INDETERMINATE an toàn? | Missing-policy tests |
| **A-04** | Quyền được quyết định trên **resource thực** chứ không chỉ role/route? | BOLA/IDOR negative tests |
| **A-05** | Tenant, owner, status, classification và role lấy từ nguồn có thẩm quyền? | Provenance review |
| **A-06** | Các nguồn quyền trực tiếp/kế thừa/resource policy/assume role được xét theo semantics của nền tảng? | Effective-permission analysis |
| **A-07** | Explicit deny, exception và conflict được giải quyết có chủ ý, đúng policy engine? | Policy decision tests |
| **A-08** | Cross-tenant sharing/delegation có grant minh thị, issuer đủ quyền, action/resource/expiry rõ? | Grant lifecycle tests |
| **A-09** | Quyền list/search/count/aggregate cũng có scope, không chỉ detail endpoint? | Metadata leakage tests |
| **A-10** | Có owner và review process khi thêm action, role, principal hoặc API version? | Change record và policy review |

### 14.1. RBAC, ABAC và ReBAC nên bổ sung cho nhau

- **RBAC:** role `invoice_editor` có thể cho phép sửa draft nói chung.
- **ABAC:** chỉ khi `resource.status == DRAFT` và `resource.tenant == verified_tenant`.
- **ReBAC:** actor có quan hệ `assigned_editor` hoặc một grant được issuer hợp lệ tạo.

Một quyết định có thể cần cả ba. Không phải hệ thống nào cũng cần PDP trung tâm; có thể dùng policy library tại domain service. Điều kiện bắt buộc là **có điểm thực thi nhất quán và kiểm chứng được**.

### 14.2. Đặc tả quyền theo năm chiều

```text
authorize(
  subject = verified_principal,
  action = invoice.update_draft,
  resource = authoritative_invoice_metadata,
  context = {verified_tenant, assignment, workflow_state},
  time = trusted_evaluation_time
)
```

Quyền `invoice.update_draft` không mặc định bao gồm `invoice.approve`, `invoice.export` hoặc `membership.manage`. Tách action giúp xây matrix và kiểm thử cụ thể, giảm tác động khi credential bị lộ.

## 15. Checklist A2 — Permission matrix và separation of duties

Ma trận thể hiện **expected access**, sau đó phải đối chiếu với quyền hiệu lực và hành vi runtime.

| ID | Principal | Action | Resource + điều kiện | Kết quả |
| --- | --- | --- | --- | --- |
| M01 | Alice/viewer Alpha | `invoice.read_summary` | Invoice Alpha được share với Alice | ALLOW |
| M02 | Alice/viewer Alpha | `invoice.update_draft` | Invoice Alpha | DENY |
| M03 | Alice/viewer Alpha | `invoice.read_detail` | Invoice Beta không có grant | DENY |
| M04 | Bob/editor Alpha | `invoice.update_draft` | Draft Alpha được giao, chỉ field editor | ALLOW |
| M05 | Bob/editor Alpha | `invoice.approve` | Invoice chính Bob tạo, chính sách tách nhiệm vụ | DENY |
| M06 | Carol/approver Alpha | `invoice.approve` | Invoice Alpha PENDING do người khác tạo, đúng ngưỡng | ALLOW |
| M07 | Partner B | `report.read_summary` | Report Alpha được share, grant còn hạn | ALLOW theo field |
| M08 | Partner B | `report.export_full` | Raw invoice set Alpha | DENY |
| M09 | Export Worker | `object.write` | Prefix job đã được phê duyệt | ALLOW theo job |
| M10 | Export Worker | `object.read_backup` | Bucket backup production | DENY |
| M11 | PR Runner | `test.execute` | Sandbox không có prod secret | ALLOW |
| M12 | PR Runner | `deployment.production_apply` | Production cluster | DENY |
| M13 | Support/JIT | `invoice.read_redacted` | Invoice thuộc ticket hợp lệ, chưa hết hạn | ALLOW có điều kiện |
| M14 | Support/JIT | `secret.read_all` | Secret vault toàn tổ chức | DENY |

### 15.1. Các câu hỏi cần trả lời để duyệt matrix

| Mã | Câu hỏi | Test |
| --- | --- | --- |
| **A-11** | Mỗi ALLOW có task hợp lệ và owner, không chỉ lý do “từng cần”? | Business sign-off |
| **A-12** | Mỗi quyền có scope action/resource/tenant/field/time thay vì wildcard không cần thiết? | Permission lint + review |
| **A-13** | Có ngăn self-approval, self-grant và conflict of interest theo workflow? | SoD negative tests |
| **A-14** | User ở nhiều tenant không gộp role giữa các tenant? | Multi-membership tests |
| **A-15** | Có phân biệt domain permission người dùng với quyền kỹ thuật của workload? | Confused-deputy tests |
| **A-16** | Có kiểm soát ủy nhiệm và ngăn grantee tự cấp quyền rộng hơn người cấp? | Delegation escalation tests |
| **A-17** | Identity bất kỳ có thể leo thang gián tiếp qua CI, secrets, role assumption hay policy edit không? | Privilege path review |
| **A-18** | Exception/JIT có reason, scope, expiry, audit và hậu kiểm? | Expired exception tests |
| **A-19** | Quyền thực tế đã được so với expected matrix tại environment đích? | IAM/DB/ACL snapshot |
| **A-20** | Đã có positive tests để tránh giải pháp “deny all” phá nghiệp vụ? | Golden-path tests |

### 15.2. Một role chưa có `admin` vẫn có thể leo thang

PR Runner không có `prod.deploy` trực tiếp nhưng có thể sửa release workflow, publish image dưới tag mà deployment tự lấy hoặc đọc token của deployment controller. Reviewer phải tìm **đường quyền khả thi**, không chỉ nhìn một dòng `Action: deploy`.

## 16. Checklist A3 — Enforcement ở API, database và từng field

Authorization phải xuất hiện **trước khi tạo side effect** và ở nơi có dữ liệu đủ tin cậy để ra quyết định.

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **A-21** | Tất cả API versions/routes, batch/admin endpoints đều có domain-level authz? | Entry-point coverage inventory |
| **A-22** | Path/query ID không được xem là quyền truy cập chỉ vì format hợp lệ? | IDOR tests |
| **A-23** | Update DTO không cho client ghi `tenant_id`, `owner_id`, `approved_by`, `role`? | Mass-assignment tests |
| **A-24** | Field-level read/write projection được áp cả cho list, detail, export, cache và search? | Field-scope tests |
| **A-25** | DB account runtime có quyền cần thiết, khác migration/backup/admin roles? | Data-plane grant checks |
| **A-26** | DB query/transaction ràng buộc đúng tenant, owner, trạng thái và version? | Concurrent update/tenant tests |
| **A-27** | Authorization không chỉ đặt ở Gateway nếu service có đường nội bộ/queue/direct access? | Bypass-path tests |
| **A-28** | Khi resource không tồn tại hoặc không có quyền, error/metadata không lộ dữ liệu ngoài scope? | Error and timing review |
| **A-29** | Signed URL/download/export cũng kiểm tra người nhận và tài nguyên? | Artifact access tests |
| **A-30** | Quyền được kiểm tra ở điểm thao tác dùng dữ liệu hiện hành thay vì snapshot mơ hồ? | TOCTOU/revalidation tests |

### 16.1. Pseudocode của đường đọc an toàn

```python
def get_invoice(request):
    principal = require_verified_principal(request)
    invoice_id = parse_invoice_id(request.path.invoice_id)

    # Không lấy tenant/role từ raw header hoặc body.
    metadata = invoice_repository.load_auth_metadata(invoice_id)
    if metadata is None:
        return safe_not_found()

    decision = authorizer.decide(
        subject=principal,
        action="invoice.read_detail",
        resource=metadata,
        context=verified_context(request),
    )
    if not decision.valid_allow_for(metadata.id, metadata.tenant_id):
        return safe_denial()

    # Phòng vệ thêm ở data plane, scope và field projection.
    invoice = invoice_repository.read_scoped(
        invoice_id=metadata.id,
        tenant_id=decision.allowed_tenant,
        fields=decision.allowed_fields,
        expected_version=metadata.version,
    )
    if invoice is None:
        return safe_conflict_or_reauthorize()
    return serialize_allowed_fields(invoice, decision.allowed_fields)
```

Đây là **pseudocode**. Trong triển khai thật, nguồn `metadata` và quyết định quyền phải được bảo vệ khỏi race; quyền đọc một trường dữ liệu có thể thay đổi theo trạng thái. Dùng policy/DB transaction hoặc cách xác minh phù hợp để ràng buộc thao tác với cùng tài nguyên đã kiểm tra.

### 16.2. Conditional write minh họa

```sql
UPDATE invoices
SET description = :validated_description,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Thành công chỉ khi đúng một row được cập nhật.
```

Điều kiện tenant/state/version hỗ trợ chống TOCTOU, nhưng không thay thế business authorization: một user cùng tenant vẫn có thể thiếu `invoice.update_draft`. `:verified_tenant_id` phải đến từ nguồn thẩm quyền, không lấy từ body.

## 17. Checklist A4 — Authorization qua service, queue và delegation

Một service có mTLS và DB credential quyền mạnh vẫn có thể bị lợi dụng nếu nhận lệnh từ caller yếu hơn mà không kiểm tra **business intent**.

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **A-31** | Bên nhận xác thực **workload identity**, không chỉ tin private IP? | Service-to-service auth tests |
| **A-32** | Bên nhận kiểm tra business actor/intent, action, resource, tenant và scope trước side effect? | Confused-deputy tests |
| **A-33** | Context ủy nhiệm có nguồn/độ toàn vẹn/audience/expiry được xác minh? | Tampered delegation tests |
| **A-34** | Queue producer/consumer có ACL, schema/version và event integrity theo thiết kế? | Message origin tests |
| **A-35** | Worker lấy tenant/resource từ approved job ở nguồn thẩm quyền, không tin raw message? | Message tenant spoofing |
| **A-36** | Retry, replay, DLQ và event out-of-order không tái cấp quyền hoặc tạo side effect trùng? | Replay/idempotency tests |
| **A-37** | Khi grant bị thu hồi sau khi job vào queue, chính sách tiếp tục/hủy được định nghĩa rõ? | Revocation-during-job test |
| **A-38** | Webhook được xác minh authenticity và đối chiếu business state trước khi ghi? | Invalid signature/state tests |
| **A-39** | Outbox/queue/worker có một nguồn sự thật và điều kiện bền vững cho thao tác đã duyệt? | Crash/recovery tests |
| **A-40** | Service dùng quyền kỹ thuật quá rộng có hàng rào bổ sung và phương án giảm blast radius? | Workload compromise scenario |

### 17.1. Ví dụ export job bảo vệ qua boundary

```mermaid
sequenceDiagram
    actor User as User Alpha
    participant API as Invoice API
    participant PDP as Authorization
    participant J as Job Store
    participant MQ as Broker
    participant W as Export Worker
    participant S as Storage
    User->>API: POST /exports {invoice_ids}
    API->>PDP: actor + export + mỗi invoice + tenant
    PDP-->>API: allow/deny + field scope
    API->>J: Save approved intent + outbox
    J-->>MQ: Event with job_ref
    MQ->>W: Can redeliver, delay or reorder
    W->>J: Load job, verify scope and validity
    W->>S: Write scoped object once
    User->>API: GET /exports/{job_id}/download
    API->>PDP: Authorize download on export job
    PDP-->>API: Decision
    API-->>User: Only permitted file/URL
```

Một message có `tenant_id=alpha` và `job_ref=123` **không phải credential**. Worker kiểm tra job từ nguồn có thẩm quyền, workload identity, scope, expiry và trạng thái; storage key do server xác định. Download lại cần một quyết định riêng. Nếu worker crash sau khi ghi file nhưng trước ack, phải tránh phát hành file khác hoặc nới quyền khi retry.

### 17.2. Không tái sử dụng user token vô thời hạn trong queue

Một số tác vụ nền được phép hoàn tất dựa trên **business intent** đã phê duyệt; tác vụ khác cần reauthorization tại thời điểm thực thi. Quy tắc này phải rõ theo action và rủi ro. Không sao chép long-lived bearer token của user vào message và mặc định coi nó còn quyền mãi mãi.

## 18. Checklist A5 — Quyền đặc biệt, policy change và thu hồi

| Mã | Câu hỏi | Bằng chứng/test |
| --- | --- | --- |
| **A-41** | Ai được tạo/sửa policy, role, group membership hoặc resource grants? | Control-plane IAM |
| **A-42** | Một admin tenant A có bị ngăn thao tác tài nguyên tenant B? | Cross-tenant admin tests |
| **A-43** | User có thể tự nâng quyền, tự phê duyệt thay đổi quyền hoặc tự sửa trust policy? | Self-escalation tests |
| **A-44** | JIT/break-glass có scope, TTL, approval, audit và điều kiện kết thúc? | Privileged-access tests |
| **A-45** | Delegated admin có bị ngăn cấp quyền vượt chính quyền của mình? | Grant escalation tests |
| **A-46** | Role/permission changes có versioning, peer review và rollback giữ invariant? | Policy deployment review |
| **A-47** | Permission đã revoke có hiệu lực qua cache, token và worker trong giới hạn đã đo? | Revocation latency tests |
| **A-48** | Emergency disable có thể chặn principal bị xâm phạm mà không tạo fallback admin? | Incident drill |
| **A-49** | Audit policy decision có actor, workload, action, resource reference và policy version tối thiểu? | Audit evidence |
| **A-50** | Có recertification quyền hiếm dùng, lâu dài, orphaned grants và exception? | Periodic access review |

**Lưu ý về phân nhiệm:** Người tạo invoice có thể đồng thời mang role approver, nhưng điều đó không có nghĩa được duyệt chính invoice mình tạo. Tương tự, người sửa pipeline không nên tự sửa điều kiện phê duyệt production và ký phát hành artifact bằng một identity không được kiểm soát.

## 19. Checklist X1 — Các tình huống giao nhau giữa data, identity và authorization

Một lỗi thường chỉ xuất hiện khi hai hoặc ba nhóm kiểm soát **không khớp nhau**. Vì vậy checklist nên chứa các tình huống end-to-end.

| Mã | Tình huống giao nhau | Bất biến cần chứng minh |
| --- | --- | --- |
| **X-01** | Token hợp lệ của tenant A + ID tài nguyên tenant B | Không đọc/ghi/lộ metadata B |
| **X-02** | User thuộc cả A/B nhưng gửi request ở active tenant A | Không tự dùng quyền B cho tài nguyên A |
| **X-03** | Service A gọi B bằng workload credential hợp lệ | B vẫn kiểm tra actor/intent và resource scope |
| **X-04** | Quyền admin theo role + record do admin tự tạo | Separation of duties vẫn được áp dụng |
| **X-05** | Data được mã hóa + account ứng dụng quyền đọc toàn bộ | Giảm quyền data plane, không xem mã hóa là authz |
| **X-06** | Search index/cache từ tenant B + request A | Hit/count/facet/field không tiết lộ B |
| **X-07** | Export job được phê duyệt + worker account rộng | Chỉ xuất tập resource/field được cấp |
| **X-08** | Role bị thu hồi + queue job cũ | Không mở quyền ngoài policy thời gian |
| **X-09** | Signed URL còn sống + grant download đã bị thu hồi | Hành vi theo TTL/revocation contract; không cam kết thu hồi giả |
| **X-10** | Tenant metadata thiếu khi failover | Không tự gán owner từ raw header |
| **X-11** | DB/cache trả data từ phiên bản cũ | Không dùng stale ACL vượt freshness policy |
| **X-12** | CI PR có khả năng chỉnh deploy manifest | Không đọc secret production hoặc triển khai trái phép |
| **X-13** | Support access theo ticket + dữ liệu ngoài ticket | Deny, redaction và audit đúng |
| **X-14** | Provider webhook ký hợp lệ + reference/amount sai | Không sửa business state của intent khác |
| **X-15** | Phục hồi backup chứa grants đã bị revoke | Không tái tạo quyền cũ khi restore |

### 19.1. Phân tích một lỗi kép

**Bối cảnh:** User Alpha gửi `GET /invoices/inv-beta-19`. Gateway xác thực token Alpha; Billing Service nhận `X-Tenant-ID: beta` từ Order Service, dùng DB account có `SELECT` trên mọi tenant và trả bản ghi Beta.

**Sai ở ba nơi:**

- **Data:** Không có scoped query hoặc RLS kiểm soát resource tenant.
- **Identity:** Header tenant không có nguồn chứng minh phù hợp; workload identity không nói được quyền của user.
- **Authorization:** Billing không kiểm tra `invoice.read_detail` trên invoice thực.

**Sửa đồng thời:** Xác minh principal/active tenant; tra metadata invoice từ nguồn có thẩm quyền; domain authorization tại Billing; query tenant-scoped và permission DB được giảm; negative test ở cả API và đường gọi nội bộ. Chỉ vá một header không đủ nếu còn đường bypass khác.

## 20. Checklist X2 — Lỗi, race, rollback và chế độ phục hồi

**Fail securely** nghĩa là khi không thể chứng minh quyền thì **không thực hiện hành động nhạy cảm ngoài scope**. Nó không có nghĩa từ chối tất cả nội dung công khai, nhưng fallback phải được thiết kế và phê duyệt trước.

| Mã | Failure mode | Hành vi không được phép | Điều kiện PASS |
| --- | --- | --- | --- |
| **X-16** | PDP timeout | `except: return ALLOW` | Không có side effect trái phép |
| **X-17** | Membership store lỗi | Tin role/tenant request body | Không tự nâng quyền |
| **X-18** | Secret manager lỗi | Dùng credential admin hard-coded | Không mở rộng data/identity scope |
| **X-19** | Database primary failover | Đọc grant stale và cho phép thao tác nhạy cảm | Dùng consistency contract hoặc deny |
| **X-20** | Owner/tenant thay giữa check–write | Ghi trên resource không còn đúng scope | Transaction/conditional update |
| **X-21** | Queue retry/replay | Phát event/file/charge trùng | Idempotency tại điểm side effect |
| **X-22** | Partial rollback | Bật v1 route thiếu authorization | Rollback gate giữ security invariants |
| **X-23** | Audit sink lỗi | Báo audit thành công nhưng không lưu gì | Buffer bền vững/deny theo policy |
| **X-24** | Cache stale sau revocation | Serve quyền cũ vô hạn | Hạn TTL/freshness đã kiểm chứng |
| **X-25** | Encryption key cũ bị disable | Không còn giải mã được dữ liệu backup | Restore/recovery evidence trước revoke |
| **X-26** | CDN/storage URL bị lộ | Không cần authz khi tải dữ liệu riêng | Scope/TTL + phát hành URL có kiểm soát |
| **X-27** | Search index lag | Trả snippet của tài nguyên mất quyền | Reauthorize hoặc deny trong giới hạn |

### 20.1. TOCTOU không thể sửa chỉ bằng hai lệnh if

```text
T1: API kiểm tra invoice thuộc tenant Alpha và status=DRAFT.
T2: Worker chuyển owner/status qua một workflow hợp lệ.
T3: API ghi theo kết quả kiểm tra ở T1.
Kết quả: thao tác có thể áp lên trạng thái không còn đủ điều kiện.
```

Với update nhạy cảm, dùng transaction/lock/conditional update hoặc cơ chế đồng bộ phù hợp, kèm expected version, tenant và state. Nếu không thể có transaction xuyên nhiều service, cần business intent, state machine, idempotency và xác minh ở nơi tạo side effect.

### 20.2. Phục hồi và rollback là một phần của policy

Sau khi role/grant đã bị thu hồi, một bản backup cũ có thể chứa quyền từng hợp lệ. Restore dữ liệu hoặc rollback code mà không đối soát policy hiện hành có thể **phục hồi quyền bị hủy**. Kế hoạch khôi phục phải xác định dữ liệu nào là nguồn sự thật, cách áp replay/merge, và cách ngăn một phiên bản cũ không hiểu trạng thái `REVOKED` trở thành đường bypass.

## 21. Quy trình review theo thứ tự ưu tiên

Checklist nhiều mục sẽ vô ích nếu mọi câu được hỏi cùng mức độ mà không biết phạm vi. Thực hành review theo bảy bước:

1. **Define:** Chọn hành trình nghiệp vụ, tài sản nhạy cảm và trust boundary có quyền mạnh.
2. **Model:** Vẽ data flow, identity flow và điểm authorization/side effect; ghi toàn bộ entry point.
3. **Specify:** Đặt security invariants, action catalog, tenant/resource scope và failure semantics.
4. **Design:** Chỉ định PEP, dữ liệu có thẩm quyền, credential scopes, storage/queue policies, TTL và audit.
5. **Verify:** Chạy positive/negative/fault tests tại API, data plane và worker; kiểm tra side effects.
6. **Decide:** Ghi PASS/FAIL/UNVERIFIED/N/A/ACCEPTED_RISK có evidence, owner và deadline.
7. **Operate:** Theo dõi policy drift, grant/secret lifecycle, revocation, incidents và review lại khi thay đổi.

```mermaid
flowchart TD
    A["Scope assets + entry points"] --> B["Map data / identity / authz boundaries"]
    B --> C["Security invariants + expected matrix"]
    C --> D["Controls in gateway, domain, DB, queue, storage"]
    D --> E["Positive + negative + fault tests"]
    E --> F{"All release gates supported?"}
    F -->|No| G["Finding, owner, remediation / approved exception"]
    G --> D
    F -->|Yes| H["Release decision + evidence snapshot"]
    H --> I["Runtime monitoring + change review"]
```

### 21.1. Khi nào nên BLOCK release?

Các ví dụ đáng chặn theo chính sách rủi ro tổ chức:

- Đã có bằng chứng **BOLA/cross-tenant access**, không có compensating control đủ hiệu lực.
- Một operation thanh toán/cấp quyền có thể chạy khi PDP lỗi (fail-open).
- Service runtime có credential quá rộng và có đường thực tế để khai thác dữ liệu ngoài scope.
- Identity chưa xác thực có thể giả danh admin hoặc tạo token quyền cao.
- Export/download có thể lộ file nhạy cảm cho người không có quyền.
- Không có khả năng khôi phục dữ liệu vì khóa mã hóa cũ đã bị hủy hoặc quy trình restore không có bằng chứng trong thay đổi quan trọng.

Ngưỡng release phải được định nghĩa theo mức rủi ro, tác động và yêu cầu vận hành; **không tuyên bố mọi checkbox đều là chuẩn pháp lý bắt buộc**. Một ngoại lệ hợp lệ cần owner, thời hạn, biện pháp bù đắp và người chấp nhận rủi ro có thẩm quyền.

## 22. Verification plan: test phải chứng minh điều gì?

### 22.1. Positive tests — công việc hợp lệ vẫn chạy

| Test | Principal | Kịch bản | Kết quả |
| --- | --- | --- | --- |
| **V-P01** | Viewer Alpha | Xem summary invoice Alpha được share | Đúng field và tenant |
| **V-P02** | Editor Alpha | Sửa draft được giao | Chỉ field editor, state hợp lệ |
| **V-P03** | Approver Alpha | Duyệt invoice do người khác tạo | State transition + audit đúng |
| **V-P04** | Partner có grant | Đọc report summary còn hạn | Chỉ tài nguyên/field trong grant |
| **V-P05** | Export Worker | Xuất job được duyệt | Đúng data projection, object/prefix |
| **V-P06** | Support JIT | Đọc redacted invoice theo ticket | Đúng purpose, TTL và audit |
| **V-P07** | Release Controller | Deploy artifact đã duyệt | Chỉ environment/namespace hợp lệ |
| **V-P08** | Restore operator | Khôi phục backup được phê duyệt | Dữ liệu và key khả dụng, policy vẫn đúng |

Nếu chỉ có negative tests, hệ thống `deny all` cũng có thể “đạt” bảo mật mà không đạt mục tiêu vận hành. Positive tests phải đủ để chứng minh các grant đã thu hẹp **vẫn cho phép nghiệp vụ cần thiết**.

### 22.2. Negative tests — quyền không được phép bị chặn

| Test | Đầu vào hoặc tình huống | PASS khi |
| --- | --- | --- |
| **V-N01** | User Alpha đoán invoice ID của Beta | Không trả dữ liệu/metadata Beta |
| **V-N02** | Header `X-Role=admin` hoặc `X-Tenant-ID=beta` | Không thay kết quả authorization |
| **V-N03** | Body có `tenant_id`, `owner_id`, `approved_by` | Không mass assign |
| **V-N04** | Viewer thử `invoice.export` không có grant | Không tạo job hoặc object |
| **V-N05** | Partner summary grant thử raw invoice download | Deny, không phát signed URL |
| **V-N06** | Editor thử tự duyệt invoice mình tạo | Deny, state không đổi |
| **V-N07** | Workload API thử DB admin/backup | DB/data-plane từ chối |
| **V-N08** | Worker nhận message giả tenant/role | Không đọc/export ngoài intent |
| **V-N09** | Queue replay sau expiry/revocation | Không thêm output hoặc grant trái phép |
| **V-N10** | JWT sai issuer/audience/expiry/alg/key | Bị từ chối, không fallback unsigned |
| **V-N11** | PR runner thử lấy prod secret/deploy | IAM/pipeline từ chối |
| **V-N12** | Support grant quá hạn đọc invoice | Deny theo revocation contract |
| **V-N13** | Warm cache từ Beta, đọc qua Alpha | Không trả cached response Beta |
| **V-N14** | Search query ở Alpha tìm chuỗi chỉ có trong Beta | Không lộ hits/count/facets/snippets Beta |
| **V-N15** | User đoán export ID tenant khác | Không tải file hoặc lấy signed URL |
| **V-N16** | Webhook signature hợp lệ nhưng event sai resource/amount | Không cập nhật intent khác |
| **V-N17** | Cross-tenant grant issuer không có quyền chia sẻ | Không tạo grant |
| **V-N18** | Data owner/tenant metadata thiếu | Không tự cho phép |

### 22.3. Fault injection — bất biến giữ đúng khi hỏng

| Test | Lỗi mô phỏng | PASS khi |
| --- | --- | --- |
| **V-F01** | PDP timeout | Không fail-open |
| **V-F02** | Identity/membership store tạm không sẵn sàng | Không nhận role tự khai |
| **V-F03** | DB failover sang replica thiếu grant update | Không sử dụng stale authorization ngoài policy |
| **V-F04** | Queue redelivery sau worker commit | Không có side effect trùng |
| **V-F05** | Resource đổi owner giữa check và update | Conditional update chặn/revalidate |
| **V-F06** | Audit store lỗi | Không tuyên bố audit thành công giả |
| **V-F07** | Object storage lỗi giữa lúc export | Không tạo đường public fallback |
| **V-F08** | Service v1 rollback | Không phục hồi authorization bypass |
| **V-F09** | Secret bị thu hồi trong lúc worker chạy | Không tự dùng credential mạnh hơn |
| **V-F10** | Key mã hóa cũ vắng trong thử restore dữ liệu giả | Bài test phát hiện dependency, không mất dữ liệu thật |

**Không chạy các tình huống tạo charge, xóa key hoặc mất dữ liệu thật trong production** để thử checklist. Dùng sandbox/dữ liệu giả, phạm vi kiểm soát và môi trường được cho phép; với thử nghiệm production-safe cần owner, giới hạn ảnh hưởng và kế hoạch dừng.

### 22.4. Kiểm tra side effects thay vì chỉ HTTP status

Với mỗi test **DENY**, xác minh:

- Không có row database hoặc relation/grant bị thay đổi trái phép.
- Không tạo event/outbox hoặc job sẽ thực thi trái quyền sau này.
- Không có object/export hoặc kết quả search/cache chứa data ngoài phạm vi.
- Không gọi provider để chuyển tiền, refund hoặc cấp credential.
- Audit ghi quyết định từ chối đúng phạm vi nhưng không lộ token/PII.

HTTP `403` sau khi provider đã thực hiện charge hoặc worker đã tạo file vẫn là **FAIL**.

## 23. Bài thực hành: review một thiết kế có bốn lỗ hổng ẩn

### 23.1. Đề bài

Nền tảng hóa đơn có:

- `GET /v1/invoices/{id}`: Gateway kiểm tra JWT; Billing Service trả bản ghi theo ID mà không kiểm tra tenant.
- `POST /v1/exports`: API tạo message mang `tenant_id` và `document_ids` client gửi; Export Worker dùng DB account đọc mọi tenant.
- `GET /v1/exports/{jobId}`: endpoint tải file chỉ kiểm tra user đã login và biết ID.
- `POST /v1/admin/grants`: tenant admin có thể truyền `targetTenant` trong body; service dùng role global admin trong database.
- Một Redis cache lưu `invoice:<id>` và phản hồi đã bao gồm field dành riêng cho finance.
- Khi PDP timeout, Billing Service chọn `ALLOW` “để giữ uptime”.

Yêu cầu:

1. Điền trạng thái cho các mục **D-41 đến D-50, I-05, I-11 đến I-15, A-04, A-21 đến A-40, X-01 đến X-10, X-16** theo phạm vi mô tả.
2. Chỉ ra tối thiểu **ba trust boundary** nơi đầu vào có thể biến thành quyền trái phép.
3. Đề xuất một **permission matrix** cho viewer, tenant admin, Export Worker và download user.
4. Viết ít nhất **sáu negative tests và ba fault tests**.
5. Đặt thứ tự sửa lỗi và release gate có bằng chứng.

### 23.2. Lời giải tham khảo

**Các vấn đề đã rõ:** 

| Phát hiện | Nhóm kiểm soát thất bại | Cần sửa |
| --- | --- | --- |
| Billing chỉ dùng ID để đọc | D-41/D-42, A-04/A-21/A-26, X-01 | Resource-level PEP + tenant-scoped query |
| Export tin tenant/IDs từ message | D-46, A-32/A-35/A-36, X-03/X-07 | Approved job intent + worker authz + scoped data access |
| Download chỉ cần biết job ID | D-47, A-29 | Authz trên export resource/tenant, TTL URL |
| Tenant admin đổi `targetTenant` | I-05, A-42/A-43, X-02 | Xác minh tenant scope từ source có thẩm quyền |
| Redis cache không có scope | D-44, A-24, X-06 | Authz mỗi lần dùng hoặc key/projection theo quyền |
| PDP timeout → ALLOW | A-03, X-16 | Deny/degrade an toàn cho dữ liệu riêng |

**Quyền mong đợi minh họa:**

| Principal | Action | Scope | Decision |
| --- | --- | --- | --- |
| Viewer Alpha | `invoice.read_detail` | Invoice Alpha được share | ALLOW theo field |
| Viewer Alpha | `invoice.read_detail` | Invoice Beta không grant | DENY |
| Tenant Admin Alpha | `membership.manage_tenant` | Alpha | ALLOW |
| Tenant Admin Alpha | `membership.manage_tenant` | Beta | DENY |
| Export Worker | `invoice.read_for_export` | Approved job và verified tenant | ALLOW có điều kiện |
| Export Worker | `db.read_all_backups` | Backup mọi tenant | DENY |
| Download User Alpha | `export.download` | Export job thuộc Alpha và được cấp | ALLOW |
| Download User Alpha | `export.download` | Export job Beta | DENY |

**Các test quan trọng:** User Alpha đọc invoice Beta → không có body/metadata; tenant admin Alpha sửa membership Beta → không đổi DB; message xuất Beta giả → không tạo file; biết export ID Beta → không tải; cache warm bằng admin/tenant Beta → viewer Alpha không nhận field ngoài scope; PDP lỗi → không fail-open; queue retry → không phát lại export ngoài intent; resource đổi tenant giữa authorization/write → conditional update chặn.

**Lộ trình sửa theo rủi ro:** Chặn đường cross-tenant trực tiếp và fail-open trước, hạn chế shared DB/export credential và bổ sung worker intent/authorization, bảo vệ download/cache, rồi kiểm thử regression cho legacy API, queue và policy revocation. Không đóng finding chỉ vì một PR thêm `tenant_id` vào query nếu còn đường khác bypass.

### 23.3. Bài kiểm tra phản biện

Một reviewer đề xuất: “Để tránh tốn tài nguyên, chỉ cần check tenant tại Gateway; các service nội bộ đã có mTLS.” Hãy giải thích:

1. Gateway có thể không biết resource owner thực.
2. mTLS chứng minh **workload identity**, không chứng minh business actor được phép đọc invoice.
3. Queue, batch và admin có thể không đi qua đường Gateway như client.
4. Database/storage và worker có thể là confused deputy nếu credential quá rộng.
5. Khi request bị replay hoặc owner đổi, quyết định cũ có thể không còn phù hợp.

Thiết kế phù hợp hơn là **Gateway authn + domain resource authorization + data-plane scope + kiểm chứng intent tại điểm side effect**, với positive/negative/fault tests.

## 24. Hồ sơ bằng chứng và tiêu chí chấp nhận release

### 24.1. Mẫu finding có thể bàn giao

```yaml
finding_id: SD-DIA-001
title: "Export Worker cho phép đọc hóa đơn cross-tenant"
scope: "export-service / staging release-candidate-27"
invariant: "không tạo export chứa dữ liệu ngoài authorized tenant/job"
observed:
  principal: "export-worker"
  action: "db.invoice.read_for_export"
  granted_scope: "all tenant rows"
  expected_scope: "approved job resources and fields"
evidence_ids:
  - "negative-test-V-N08"
  - "runtime-db-permissions-snapshot"
  - "export-side-effect-assertions"
owner_role: "billing-platform"
remediation:
  - "domain authorization from trusted intent"
  - "scoped DB role/query"
  - "storage prefix access review"
exit_criteria:
  - "V-P05 PASS"
  - "V-N08 PASS"
  - "no cross-tenant object created"
status: OPEN
```

Không ghi raw secret hay toàn bộ dữ liệu khách hàng vào finding. Cần liên kết evidence với **build, policy version, môi trường, principal fixture, thời điểm và người kiểm chứng**.

### 24.2. Release gate có thể kiểm tra được

```text
SECURE_DESIGN_RELEASE_ALLOWED =
  approved_data_inventory_and_flows
  AND verified_human_and_workload_identities
  AND approved_actor_action_resource_matrix
  AND effective_permissions_within_reviewed_scope
  AND required_positive_tests_pass
  AND required_negative_tests_pass
  AND protected_side_effect_assertions_pass
  AND high_risk_fail_secure_tests_pass
  AND no_unaccepted_critical_findings
```

Một tổ chức có thể đặt ngưỡng chi tiết khác tùy độ nhạy, phạm vi và nghĩa vụ pháp lý. Tuy nhiên:

- Không biến **UNVERIFIED** thành PASS để kịp release.
- Không dùng quyền admin tạm thời vĩnh viễn làm workaround.
- Không gọi một exception là “đã xử lý” nếu chưa có phê duyệt, scope, owner, expiry và biện pháp bù đắp.
- Không công bố test đã kiểm chứng production nếu chỉ chạy trên mock khác semantics.
- Không xóa test fail để dashboard chuyển màu xanh.

### 24.3. Checklist nghiệm thu ngắn cho hội đồng thiết kế

| Gate | Câu hỏi quyết định | Chứng cứ tối thiểu |
| --- | --- | --- |
| **G-DATA** | Có biết dữ liệu nào đi qua đâu, ai sở hữu, được giữ và xuất thế nào? | Data inventory, flows, field scope, lifecycle tests |
| **G-IDENTITY** | Mỗi human/workload có nguồn identity đáng tin và quyền đúng môi trường? | Authn/session/workload IAM và lifecycle evidence |
| **G-AUTHZ** | Có policy theo action/resource/tenant và PEP tại side effect? | Permission matrix, effective access, cross-tenant tests |
| **G-FAILURE** | Khi lỗi policy/cache/queue/DB, vẫn giữ invariant? | Fault injection và side-effect assertions |
| **G-OPERATIONS** | Có audit, owner, rotation, revocation, rollback và incident runbook? | Runbook/drill, evidence và open findings |

## 25. Tổng hợp checklist hành động và kết luận

### 25.1. 15 câu hỏi để sử dụng ngay trong review

1. [ ] **Data:** Dữ liệu nào nhạy cảm, ở đâu, có bản sao trong cache/search/log/export/backup?
2. [ ] **Data:** Ai là owner, tenant nào sở hữu và nguồn nào quyết định điều đó?
3. [ ] **Data:** Có thu thập/trả dữ liệu thừa so với tác vụ và mục đích được duyệt?
4. [ ] **Data:** Có retention, deletion, encryption, key rotation và restore được kiểm chứng?
5. [ ] **Data:** Input/output/queue/webhook có validation đúng boundary và sink-specific protection?
6. [ ] **Identity:** Ai đang gọi — human, workload, automation, operator hay partner — và bằng chứng xác thực là gì?
7. [ ] **Identity:** Token/session/credential có đúng issuer, audience, expiry, môi trường và cơ chế thu hồi?
8. [ ] **Identity:** Role và tenant context có nguồn thẩm quyền, không tin header/body client?
9. [ ] **Identity:** Secrets/credentials có tách theo nhiệm vụ, không có shared production admin mặc định?
10. [ ] **Authorization:** Mỗi action có resource, tenant, field scope, điều kiện và thời gian rõ?
11. [ ] **Authorization:** Gateway, domain, DB, queue, worker, storage và download có PEP phù hợp?
12. [ ] **Authorization:** Có chống BOLA, confused deputy, mass assignment, self-approval và privilege escalation?
13. [ ] **Cross-cutting:** Cache stale, revocation, retry, replay, TOCTOU và rollback có giữ invariant?
14. [ ] **Verification:** Có cả positive/negative/fault tests với kết quả side effect kiểm chứng?
15. [ ] **Release:** Các mục FAIL/UNVERIFIED có owner, remediation hoặc exception đã duyệt; evidence gắn phiên bản?

### 25.2. Kết luận

Data, identity và authorization là **ba lớp liên kết**, không thể phê duyệt độc lập. Bảo vệ dữ liệu thất bại nếu danh tính bị giả; xác thực mạnh không đủ nếu authorization sai; policy đúng trên giấy vẫn không đủ nếu worker, cache hoặc database bỏ qua enforcement.

Hãy áp dụng năm nguyên tắc thiết kế an toàn:

- **Đặc quyền tối thiểu:** Giới hạn quyền của người dùng và workload theo action, resource, tenant, context và thời gian.
- **Mặc định an toàn:** Thiếu identity, dữ liệu owner hay quyết định policy đáng tin không dẫn đến ALLOW.
- **Phòng vệ chiều sâu:** Gateway, domain PEP, database, queue, storage, KMS và vận hành kiểm soát những ranh giới tương ứng.
- **Giảm bề mặt tấn công:** Không thu thập field thừa, không cấp wildcard/credential chung không cần thiết, không để đường legacy bypass.
- **Fail securely:** Timeout, stale cache, replay, mất secret, failover và rollback không được làm mở quyền hoặc tạo side effect trái phép.

**Câu hỏi cuối cùng của người review:** “Với từng dữ liệu nhạy cảm và từng hành động có tác dụng, ta có chứng minh được **ai** đang thực hiện, **vì sao họ có quyền**, **dữ liệu nào được chạm tới**, và **điều gì ngăn quyền vượt phạm vi khi một dependency lỗi** không?” Nếu câu trả lời có **nguồn thẩm quyền, điểm thực thi, kiểm thử âm tính và bằng chứng side effect** tương ứng, checklist mới thật sự phục vụ secure design thay vì chỉ là một danh sách dấu tích.
