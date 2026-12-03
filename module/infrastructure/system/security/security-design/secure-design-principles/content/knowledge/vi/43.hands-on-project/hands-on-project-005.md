# Thiết kế least privilege matrix — Bài thực hành tổng hợp

## 1. Mục tiêu, phạm vi và kết quả cần bàn giao

**Least privilege matrix** (ma trận đặc quyền tối thiểu) là công cụ đối chiếu **chủ thể nào được thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào và trong bao lâu**. Ma trận không chỉ liệt kê vai trò (role) với dấu tích “có/không”. Một thiết kế đáng tin phải thể hiện nguồn quyền, phạm vi tenant, điều kiện nghiệp vụ, nơi thực thi, bằng chứng kiểm thử và cơ chế xử lý lỗi.

Bài học thuộc chương **Thực hành tổng hợp** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Phạm vi module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Trong dự án thực hành này, người học đóng vai **security design reviewer** cho một nền tảng SaaS đa tenant. Nhiệm vụ là từ yêu cầu nghiệp vụ, tạo ma trận quyền kiểm chứng được; sau đó dùng ma trận để phát hiện những quyền thừa, đường leo thang quyền và lỗi truy cập chéo tenant trước khi triển khai.

Kết thúc bài thực hành, người học cần có:

1. **Danh mục chủ thể và tài sản:** user, workload, job, CI/CD, operator; tài nguyên và mức nhạy cảm.
2. **Sơ đồ trust boundary và data flow:** ai gọi ai, identity nào được sử dụng và nơi tạo side effect.
3. **Permission/action catalog:** tên hành động cụ thể, không nhập nhằng giữa `read`, `export`, `approve`, `admin`.
4. **Least privilege matrix:** principal–action–resource–tenant–context–time–effect, kèm owner và enforcement point.
5. **Chính sách minh họa:** cách chuyển ma trận thành kiểm soát ở API, domain, database, storage và worker.
6. **Bộ kiểm thử allow/deny và fault injection:** xác minh không có hành vi trái phép và không phá tác vụ hợp lệ.
7. **Báo cáo finding và release gate:** quyền dư, ngoại lệ được chấp nhận, người chịu trách nhiệm và bằng chứng đóng lỗi.

> **Mục tiêu kỹ thuật:** Chứng minh một chủ thể có thể hoàn thành đúng công việc đã được phê duyệt nhưng không thể dùng cùng credential, endpoint, event hay đường vận hành để làm việc vượt quyền.

Không cần chạy code production, tạo tài khoản cloud thật hay thu thập secret. Tất cả tên dịch vụ, dữ liệu, quyền và đoạn code trong bài đều là **mô hình thực hành**, cần điều chỉnh theo hệ thống, policy engine và nhà cung cấp thực tế.

## 2. Bối cảnh dự án: SaaS quản lý hóa đơn đa tenant

Sản phẩm giả định có tên **LedgerFlow**, phục vụ các công ty độc lập theo tenant:

- **Tenant Alpha:** công ty thương mại, có nhân viên tài chính và người phê duyệt.
- **Tenant Beta:** công ty khác, tuyệt đối không được nhận dữ liệu riêng của Alpha nếu không có grant hợp lệ.
- **Đối tác kế toán:** đôi khi được Alpha chia sẻ một tập báo cáo và chỉ được phép đọc bản tổng hợp.
- **Nhóm hỗ trợ vận hành:** chỉ được xem dữ liệu cần thiết cho ticket được phê duyệt và có thời hạn.

Các chức năng nghiệp vụ:

1. Xem danh sách và chi tiết hóa đơn.
2. Tạo, sửa bản nháp và gửi hóa đơn để phê duyệt.
3. Phê duyệt hóa đơn và yêu cầu hoàn tiền theo thẩm quyền.
4. Xuất báo cáo gồm nhiều hóa đơn.
5. Chia sẻ bản tổng hợp có kiểm soát với đối tác.
6. Xử lý nền qua queue, lưu file xuất trên object storage.
7. Deploy/rollback dịch vụ qua CI/CD, xử lý sự cố bằng quyền khẩn cấp.

Hệ thống gồm Gateway, Invoice API, Authorization Service (PDP), Tenant/Membership Store, Export Worker, Database, Object Storage, Queue, Secret Manager và CI/CD.

### 2.1. Vì sao đây là bài toán bảo mật?

Giả sử Invoice API chỉ kiểm tra role `finance` rồi cho phép gọi `GET /invoices/{id}`. Một user Alpha có thể sửa ID trong URL thành ID hóa đơn Beta. Nếu domain service không kiểm tra **resource tenant** và ownership, request “đúng role” vẫn có thể làm lộ dữ liệu Beta. Tương tự, Export Worker có account đọc mọi hóa đơn; nếu nó tin danh sách ID từ message, client có thể lợi dụng quyền worker để xuất dữ liệu tenant khác (**confused deputy**).

Một ma trận kiểu:

| Role | Read | Write | Admin |
| --- | --- | --- | --- |
| Finance | ✅ | ✅ | ❌ |

không đủ để đánh giá. Các cột `Read`/`Write` quá mơ hồ; ma trận chưa chỉ ra **hóa đơn nào, tenant nào, trạng thái nào, quyền được cấp ra sao và kiểm thử thế nào**.

### 2.2. Security invariants của dự án

Các mệnh đề sau bắt buộc phải giữ ngay cả khi timeout, retry, policy cache stale, đổi phiên bản hoặc queue redelivery:

1. **Tenant isolation:** Không actor Alpha nào đọc/sửa/xuất hóa đơn Beta nếu thiếu grant được xác minh và đúng phạm vi.
2. **Approval integrity:** Người tạo hoặc sửa hóa đơn không được tự phê duyệt nếu quy trình yêu cầu người phê duyệt độc lập.
3. **Server-owned attributes:** Client không được tự đặt `tenant_id`, `approved_by`, `payment_recipient` hoặc `refund_status` bằng body/header.
4. **No implicit delegation:** Workload identity không biến quyền của Export Worker thành quyền xuất toàn bộ dữ liệu cho mọi user.
5. **Minimal fields:** Quyền đọc bản tổng hợp không cho phép xem chứng từ gốc hoặc thông tin thanh toán nhạy cảm.
6. **Time-bounded privilege:** Support/JIT grants và external sharing có expiry, scope và thu hồi.
7. **Fail securely:** Không có quyết định tin cậy không đồng nghĩa `allow`; lỗi PDP/membership không được nới quyền.
8. **No unauthorized side effects:** Một request bị từ chối không được ghi DB, cấp grant, phát event, tạo file hay gọi provider trái phép.

## 3. Phân biệt role, permission, privilege và quyền hiệu lực

**Role** là nhóm quyền phục vụ công việc; **permission** là khả năng thao tác; **privilege** nhấn mạnh quyền hiệu lực có khả năng tác động lên tài nguyên; **effective permissions** là kết quả sau khi tổng hợp mọi nguồn cấp quyền và ràng buộc áp dụng.

| Khái niệm | Ví dụ | Điều reviewer cần xác minh |
| --- | --- | --- |
| Principal | User `alice`, workload `export-worker` | Có identity đã được xác thực không? |
| Role | `invoice_editor` | Role chứa những permission thật nào? |
| Action | `invoice.update_draft` | Có tác dụng gì, kiểm tra ở đâu? |
| Resource | Invoice `inv-a-07` | Owner và tenant lấy từ nguồn nào? |
| Attribute | `state=DRAFT`, `risk_score=LOW` | Đáng tin, có thể thay đổi không? |
| Grant | Partner xem `report-a-2026q4` | Issuer, recipient, scope, expiry và revocation? |
| Policy | Allow nếu actor thuộc tenant và là editor | Deny mặc định, deny ưu tiên theo engine nào? |
| Enforcement | Domain service, DB RLS, storage IAM | Có đường nào bypass enforcement? |
| Effective access | User có thể `invoice.export` qua một inherited role | Có quyền được kế thừa/ủy nhiệm ngoài dự kiến? |

**RBAC** phù hợp để gán permission tổng quát theo nhiệm vụ. **ABAC** bổ sung điều kiện thuộc tính như tenant, state, classification và expiry. **ReBAC** dùng quan hệ như owner/member/shared-with. Hệ thống thật có thể kết hợp ba cách. Ma trận phải thể hiện điều kiện hiệu lực, không chỉ tên cơ chế.

### 3.1. Định nghĩa quyết định theo nhiều chiều

Một record thiết kế có thể được biểu diễn:

\[
\mathrm{Decision}(s,a,r,c,t) \in
\{\mathrm{ALLOW},\mathrm{DENY},\mathrm{INDETERMINATE}\}
\]

Trong đó:

- **s (subject):** principal người hoặc workload đã xác minh.
- **a (action):** thao tác nghiệp vụ có tên rõ ràng.
- **r (resource):** đối tượng cụ thể hoặc tập đối tượng bị giới hạn.
- **c (context):** tenant, quan hệ, trạng thái, purpose, device/workload, policy version.
- **t (time):** thời hạn token, grant, ticket hoặc yêu cầu.

Ở những tác vụ nhạy cảm, `INDETERMINATE` vì thiếu metadata, lỗi PDP hoặc chưa xác định được identity **không được coi là ALLOW**. Có thể đặt rõ degraded behavior cho dữ liệu công khai, nhưng không mở quyền riêng tư.

### 3.2. Khi nào một quyền là “tối thiểu”?

Một grant được xem là có cơ sở khi trả lời được:

1. **Ai** cần nó? Có thể dùng identity riêng thay vì shared admin không?
2. **Vì sao** cần nó? Use case và business owner nào phê duyệt?
3. **Hành động nào** cần? Read/list/download/export/approve là những hành động khác nhau.
4. **Tài nguyên nào** bị ảnh hưởng? Tenant, invoice ID, prefix, schema, key.
5. **Điều kiện nào** giới hạn? State, owner, approval, risk threshold, audience.
6. **Trong bao lâu**? Quyền thường trực, session/JIT hay job-scoped grant?
7. **Điểm nào thực thi**? Gateway, domain PEP, DB, queue, object store.
8. **Có bằng chứng gì** cho allow và deny?

Đặc quyền tối thiểu là một **quyết định theo nhu cầu nghiệp vụ và rủi ro**, không phải chọn ít dòng policy nhất. Một chính sách cực ngắn như `allow all for finance` có thể dễ quản lý nhưng quá rộng.

## 4. Bước 1 — Vẽ trust boundary trước khi làm ma trận

Sơ đồ mẫu:

```mermaid
flowchart LR
    U["Users / partner"] -->|B1: HTTP| GW["Gateway / authn"]
    GW -->|B2: verified principal| API["Invoice API / domain PEP"]
    API -->|B3: actor + resource| PDP["Policy Decision Point"]
    PDP --> MEM["Membership / grants"]
    API -->|B4: scoped DB queries| DB[("Invoice DB")]
    API -->|B5: approved intent| MQ["Queue / outbox"]
    MQ -->|B6: event| W["Export worker / PEP"]
    W -->|B7: scoped write| OS[("Object storage")]
    CI["CI/CD runner"] -->|B8: publish/deploy| DEP["Registry / cluster"]
    OP["Operator / support"] -->|B9: JIT| API
    SM["Secret manager"] --> API
    SM --> W
```

**B1:** Client có thể sửa path ID, query, body, header và retry. Gateway xác thực danh tính nhưng không biết toàn bộ resource-level authorization.

**B2–B4:** API phải kiểm tra actor–action–resource–tenant và ràng buộc truy vấn DB. Không tin `tenant_id` từ JSON hoặc `X-Tenant-ID` tự khai.

**B5–B7:** Queue có thể replay, message cũ hoặc message giả. Worker phải xác minh business intent/owner và chỉ ghi đúng prefix; quyền service account không thay quyền người dùng.

**B8–B9:** PR runner, deployment controller và support operator là các principal có đường tạo side effect mạnh; cần giới hạn quyền riêng, không dùng “admin nội bộ” như ngoại lệ mặc định.

### 4.1. Bài tập khảo sát boundary

Với mỗi mũi tên, ghi tối thiểu:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Entry point | API, queue, DB connection, CLI, admin UI hay CI job? |
| Origin | Ai kiểm soát dữ liệu; nó có thể bị giả hoặc replay không? |
| Authn | Identity được xác minh bằng cơ chế nào; đúng audience/expiry không? |
| Authz | Quyết định được thực thi ở đâu và theo resource nào? |
| Side effect | Đọc dữ liệu, ghi DB, ký token, tạo object, deploy hay gửi ra ngoài? |
| Failure | Nếu dependency timeout hoặc trả dữ liệu cũ, hệ thống làm gì? |
| Evidence | Test hoặc log nào chứng minh kết quả đúng? |

**Không gộp** “gọi từ mạng nội bộ” với “có quyền”. Service-to-service mTLS có thể xác minh workload nhưng chưa chứng minh lệnh được user cuối phê duyệt.

## 5. Bước 2 — Lập inventory chủ thể

Giả định người dùng và workload:

| Principal | Loại | Tenant/context | Nhu cầu chính | Ràng buộc quan trọng |
| --- | --- | --- | --- | --- |
| `alice` | Human / viewer | Alpha | Xem invoice được chia sẻ | Không sửa/duyệt/xuất mặc định |
| `bob` | Human / editor | Alpha | Tạo và sửa invoice nháp | Không tự duyệt hóa đơn mình tạo |
| `carol` | Human / approver | Alpha | Duyệt invoice đủ điều kiện | Không duyệt tài nguyên ngoài scope |
| `dana` | Human / tenant admin | Alpha | Quản lý membership và cấu hình Alpha | Không mặc định xem bí mật hay dữ liệu Beta |
| `erin` | Human / viewer | Beta | Xem tài liệu được cấp của Beta | Không dùng active tenant Alpha |
| `frank` | Human / partner | External partner | Đọc bản tổng hợp Alpha được chia sẻ | Grant theo resource/action/expiry |
| `support-1` | Human / support | Ticket Alpha `T-82` | Điều tra lỗi một invoice | JIT, purpose, TTL và audit |
| `invoice-api` | Workload | Multi-tenant API | Đọc/ghi đúng tài nguyên theo actor | Credential DB hẹp, không quản trị IAM |
| `export-worker` | Workload | Job-scoped | Xuất approved invoice set | Chỉ job, prefix và field đã duyệt |
| `notification-worker` | Workload | Event-scoped | Gửi thông báo | Không đọc full invoice/payment |
| `pr-runner` | CI workload | PR không tin cậy | Build và test sandbox | Không có secret/deploy production |
| `release-controller` | CI workload | Protected workflow | Deploy artifact đã duyệt | Không cấp role admin tùy ý |
| `security-auditor` | Human / auditor | Được giao nhiệm vụ | Đọc audit metadata theo scope | Không sửa dữ liệu hoặc secret |
| `recovery-operator` | Human / JIT | Incident được duyệt | Khôi phục có kiểm soát | Break-glass hữu hạn, audit và hậu kiểm |

**Dữ liệu cho bài tập là hư cấu.** Một người thuộc nhiều tenant cần phân biệt **membership**, **role ở từng tenant** và **active tenant**; không áp một role toàn cục cho mọi tenant chỉ vì principal ID giống nhau.

### 5.1. Inventory còn thiếu cần người học bổ sung

Hãy tìm các principal thường bị quên:

- Scheduled report job, billing reconciliation, cron và migration worker.
- Database migration role, backup/restore role, replication role.
- Readonly dashboard, support console, BI/analytics và search indexer.
- Webhook integration/partner credentials có scope riêng.
- Container runtime identity, service mesh, certificate issuance.
- Artifact publisher, image signer, dependency update bot.
- Cơ chế emergency access và người phê duyệt cấp quyền.

Nếu một principal chưa có owner hoặc không biết đang dùng quyền gì, ghi **UNKNOWN/REVIEW_REQUIRED** trong hồ sơ. Không tự gán “không cần” rồi thu hồi đột ngột khi có thể ảnh hưởng khả năng khôi phục.

## 6. Bước 3 — Liệt kê tài nguyên, độ nhạy và hành động

### 6.1. Resource catalog

| Resource type | Ví dụ ID | Nguồn tenant có thẩm quyền | Dữ liệu/ảnh hưởng | Đường truy cập |
| --- | --- | --- | --- | --- |
| Invoice | `inv-a-101` | Invoice record | PII, số tiền, trạng thái | API, DB, search |
| Invoice draft | `draft-a-21` | Record owner + tenant | Nội dung nháp, trường server-owned | API/worker |
| Refund intent | `rfi-a-31` | Payment ledger + intent | Dòng tiền, recipient | API, payment worker |
| Export job | `job-a-77` | Server-created approved job | Tập invoice/field và owner | API, queue |
| Export object | `exports/alpha/job-a-77` | Job record + storage policy | File tổng hợp nhạy cảm | Object storage/download |
| Sharing grant | `grant-a-18` | Owner tenant, ACL store | Quyền đối tác | Sharing API/PDP |
| Tenant membership | `member-a-bob` | Identity/membership store | Role và active tenant | IAM/Admin API |
| Audit event | `audit-evt-83` | Audit system | Bằng chứng hành động nhạy cảm | Auditor/support |
| Secret | `secrets/prod/invoice-db` | Secret manager | Credential/key material | Workload/operator |
| Artifact/deployment | `image@sha256:...` | Registry + release policy | Mã được triển khai | CI/CD/cluster |

Đối với dữ liệu chưa biết owner hoặc tenant, **không mặc định nó thuộc tenant đang hỏi**. Yêu cầu backfill/triage theo nguồn có thẩm quyền hoặc từ chối thao tác nhạy cảm.

### 6.2. Action catalog tối thiểu

Các permission nên mô tả **hành động có tác dụng rõ**, ví dụ:

| Action | Phân biệt với | Ý nghĩa |
| --- | --- | --- |
| `invoice.list_metadata` | `invoice.read_detail` | Danh sách metadata đã lọc theo quyền |
| `invoice.read_detail` | `invoice.export` | Đọc chi tiết một invoice được phép |
| `invoice.create_draft` | `invoice.approve` | Tạo invoice nháp trong tenant |
| `invoice.update_draft` | `invoice.change_owner` | Sửa các field được phép, đúng trạng thái |
| `invoice.submit_approval` | `invoice.approve` | Gửi yêu cầu, không tự duyệt |
| `invoice.approve` | `invoice.refund` | Quyết định chấp thuận theo quy trình |
| `invoice.refund_request` | `refund.execute` | Đề xuất hoàn tiền, chưa tạo side effect bên provider |
| `invoice.export` | `invoice.read_detail` | Tạo artifact có thể tải/chia sẻ, rủi ro cao hơn đọc |
| `export.download` | `export.create` | Đọc file đã được tạo, vẫn cần authz |
| `sharing.grant_read_summary` | `membership.manage` | Chia sẻ một tài nguyên có scope |
| `membership.manage_tenant` | `platform.admin` | Quản lý thành viên đúng tenant |
| `audit.read_metadata` | `audit.modify` | Đọc bằng chứng nhưng không được chỉnh sửa |
| `secret.read_workload` | `secret.rotate` | Đọc secret phục vụ runtime khác với quản trị vòng đời |
| `artifact.publish` | `deployment.production_apply` | Xuất bản artifact khác với triển khai production |

**Không gộp `read` và `export`** chỉ vì export gọi read phía dưới. Export tạo bản sao dễ phát tán, có thể có thêm điều kiện approval, data minimization, TTL, watermark, audit và khả năng thu hồi đường tải.

### 6.3. Field-level permission và phạm vi dữ liệu

Một viewer được xem tổng tiền, tình trạng hóa đơn nhưng chưa chắc được xem **bank details, tax IDs, địa chỉ cá nhân, file đính kèm hoặc metadata thanh toán**. Ma trận nên mô tả **projection** được phép, chẳng hạn:

- `summary_fields`: số hóa đơn, trạng thái và tổng tiền đã được duyệt cho nhóm viewer.
- `invoice_detail_fields`: các trường theo quyền đọc chi tiết.
- `finance_sensitive_fields`: thông tin nhạy cảm, chỉ actor có grant rõ mới nhận.

Quyền theo trường phải được thực thi cả ở **API response, cache, search snippet, CSV export và analytics**, không chỉ ẩn trường ở UI.

## 7. Bước 4 — Định nghĩa format ma trận quyền

Đề xuất **mỗi hàng biểu diễn một quyết định mong đợi**. Các cột tối thiểu:

| Cột | Nội dung |
| --- | --- |
| `principal_or_role` | User/workload hoặc role có ngữ cảnh rõ |
| `action` | Tên action chuẩn hóa từ action catalog |
| `resource_scope` | Resource type/ID/prefix/schema, không mơ hồ |
| `tenant_scope` | Tenant đã xác minh, tenant của resource, cross-tenant grant |
| `constraints` | Owner, state, field projection, approval, purpose, audience |
| `time_scope` | Session, grant expiry, JIT TTL, job expiry |
| `effect` | ALLOW, DENY hoặc REVIEW_REQUIRED khi chưa rõ |
| `enforcement_point` | Domain PEP, DB/RLS, storage IAM, CI policy |
| `source_and_owner` | Business use case và người phê duyệt |
| `verification` | Test ID và tiêu chí PASS về side effect |

Không sử dụng `REVIEW_REQUIRED` như policy runtime cho phép hay từ chối ngẫu nhiên; đó là trạng thái **tài liệu chưa xác minh**. Runtime phải dùng semantics chính sách xác định và **deny by default** cho hành động nhạy cảm chưa có grant hợp lệ.

### 7.1. Quy tắc đặt tên và đánh giá

1. Dùng action có phạm vi rõ, tránh `read_all`, `manage_everything` hoặc `*` nếu chưa có biện minh.
2. Giữ phân biệt **permission danh nghĩa** và **effective access sau inheritance, resource policy, role assumption**.
3. Mỗi hàng ALLOW có một điều kiện xác thực, tập tài nguyên và **mục đích**; không suy ra allow mặc định từ tên role.
4. Mỗi hàng DENY thể hiện một **trường hợp âm tính quan trọng** cần test, dù policy engine áp dụng default deny.
5. Nếu một actor có cả role editor và approver, **quy tắc tách nhiệm vụ** vẫn cần kiểm soát để tránh tự duyệt.
6. Các exception phải có người duyệt, scope, thời gian, rủi ro còn lại và test.
7. Ghi rõ chính sách khi thiếu PDP/metadata: không gắn `allow` để giữ availability.

## 8. Ma trận tham chiếu: quyền người dùng

Các hàng dưới là **ví dụ được giải thích**, không phải danh sách mọi tổ hợp. Muốn sử dụng trong dự án thật cần bổ sung nguồn policy, field scope và các case nghiệp vụ.

| ID | Principal | Action | Resource / tenant | Điều kiện bắt buộc | Effect |
| --- | --- | --- | --- | --- | --- |
| H01 | Alice/viewer Alpha | `invoice.list_metadata` | Invoice thuộc Alpha được share với Alice | Membership còn hiệu lực, chỉ field metadata | ALLOW |
| H02 | Alice/viewer Alpha | `invoice.read_detail` | `inv-a-101` được share | Chủ thể/đối tượng hợp lệ, đúng projection | ALLOW |
| H03 | Alice/viewer Alpha | `invoice.update_draft` | `inv-a-101` | Viewer không có quyền sửa | **DENY** |
| H04 | Alice/viewer Alpha | `invoice.read_detail` | Invoice bất kỳ tenant Beta | Không có cross-tenant grant | **DENY** |
| H05 | Bob/editor Alpha | `invoice.create_draft` | Draft mới tenant Alpha | Active tenant được xác minh | ALLOW |
| H06 | Bob/editor Alpha | `invoice.update_draft` | Draft Alpha được Bob giao | State=DRAFT, chỉ field editor được sửa | ALLOW |
| H07 | Bob/editor Alpha | `invoice.approve` | Draft do chính Bob tạo | Separation of duties | **DENY** |
| H08 | Bob/editor Alpha | `invoice.change_owner` | Mọi invoice | Không có grant transfer ownership | **DENY** |
| H09 | Carol/approver Alpha | `invoice.approve` | Invoice Alpha đang PENDING | Không do Carol tạo; còn hạn và đúng ngưỡng | ALLOW |
| H10 | Carol/approver Alpha | `invoice.approve` | Invoice tenant Beta | Không có grant Beta | **DENY** |
| H11 | Dana/tenant admin Alpha | `membership.manage_tenant` | Membership Alpha | Policy tenant admin, audit thay quyền | ALLOW |
| H12 | Dana/tenant admin Alpha | `membership.manage_tenant` | Membership Beta | Không có quyền trên Beta | **DENY** |
| H13 | Erin/viewer Beta | `invoice.read_detail` | Invoice Beta được cấp | Membership Beta còn hiệu lực | ALLOW |
| H14 | Erin/viewer Beta | `export.download` | Export job Alpha | Không có grant trên artifact | **DENY** |
| H15 | Frank/partner | `invoice.read_detail` | `report-a-2026q4` (summary Alpha) | Cross-tenant grant `read_summary`, chưa hết hạn | ALLOW, chỉ summary |
| H16 | Frank/partner | `invoice.export` | Full invoice set Alpha | Grant summary không bao gồm export | **DENY** |
| H17 | Support-1/JIT | `invoice.read_detail` | Invoice Alpha liên quan ticket T-82 | Purpose/ticket/expiry/approval hợp lệ, redacted view | ALLOW có điều kiện |
| H18 | Support-1/JIT | `invoice.read_detail` | Invoice Beta không liên quan ticket | Không có JIT scope Beta | **DENY** |

### 8.1. Vì sao H07 bắt buộc là DENY?

Bob là người chỉnh sửa invoice và có thể là thành viên của một role khác. Nếu chính sách chỉ xét “Bob có role approver không?” mà không xét **người tạo invoice**, hệ thống có thể cho Bob tự duyệt tài liệu mình tạo. Đó là lỗi **separation of duties (SoD)**. Trong mô hình có yêu cầu tách nhiệm vụ, cần rule `actor.id != invoice.created_by` hoặc một approval workflow tương đương, kiểm chứng dưới transaction để tránh thay đổi owner/state giữa check và commit.

### 8.2. Vì sao H15 không biến thành quyền đọc toàn tenant?

Một partner có thể được Alpha chia sẻ một báo cáo tổng hợp có thời hạn. Grant phải ràng buộc **issuer có quyền cấp, recipient, action, resource và expiry**. Không suy `partner.has_alpha_grant` thành `can_read_all_alpha_invoices`. Nếu báo cáo tổng hợp được tạo từ invoice gốc, pipeline tạo báo cáo phải lọc đúng field từ đầu và chặn download ngoài scope.

## 9. Ma trận tham chiếu: workload, dữ liệu và CI/CD

**Ma trận quyền người dùng và workload nên tách lớp**, sau đó nối lại bằng **business intent**. Workload có quyền đọc DB là năng lực kỹ thuật, không đồng nghĩa mọi request của user đều được đọc DB theo ý muốn.

| ID | Principal | Action | Resource / phạm vi | Điều kiện | Effect |
| --- | --- | --- | --- | --- | --- |
| W01 | `invoice-api` | `db.invoice.read_scoped` | Rows thuộc verified tenant, đúng projection | Workload ID, domain authorization, query scoped | ALLOW |
| W02 | `invoice-api` | `db.schema_admin` | Mọi schema | Runtime không được dùng migration role | **DENY** |
| W03 | `invoice-api` | `secret.read_workload` | Secret của Invoice API | Identity/môi trường đúng, chỉ secret cần thiết | ALLOW |
| W04 | `invoice-api` | `secret.rotate` | Secret toàn hệ thống | Rotation do controller riêng | **DENY** |
| W05 | `export-worker` | `db.invoice.read_for_export` | Job resource set được duyệt | Intent còn hiệu lực, tenant/field scope chính xác | ALLOW |
| W06 | `export-worker` | `object.write` | `exports/<tenant>/<job>/*` | Destination do server xác định, job đã duyệt | ALLOW |
| W07 | `export-worker` | `object.read` | Backup hoặc prefix tenant khác | Không phục vụ tác vụ export | **DENY** theo policy/data-plane |
| W08 | `export-worker` | `membership.manage_tenant` | Membership store | Worker không cấp quyền | **DENY** |
| W09 | `notification-worker` | `event.consume` | Notification topic được cấp | Producer/consumer ACL, schema hợp lệ | ALLOW |
| W10 | `notification-worker` | `db.invoice.read_full` | Raw payment/PII toàn tenant | Không cần cho email thông báo | **DENY** |
| W11 | `pr-runner` | `test.execute` | Sandbox build/test | Code chưa tin cậy, secrets hạn chế | ALLOW |
| W12 | `pr-runner` | `deployment.production_apply` | Production cluster | Không có production deploy identity | **DENY** |
| W13 | `pr-runner` | `secret.read_workload` | Production secrets | Untrusted PR tuyệt đối không cần | **DENY** |
| W14 | `release-controller` | `deployment.production_apply` | Namespace được duyệt, digest đã xác minh | Protected workflow, approval và policy gate | ALLOW có điều kiện |
| W15 | `release-controller` | `membership.manage_tenant` | Tài khoản người dùng | Deploy role không quản trị tenant | **DENY** |
| W16 | `security-auditor` | `audit.read_metadata` | Scope điều tra/phê duyệt | Readonly, redaction, logging | ALLOW |
| W17 | `security-auditor` | `audit.modify` | Audit trail | Audit phải chống sửa trái phép | **DENY** |
| W18 | `recovery-operator` | `recovery.execute` | Tài nguyên incident đã duyệt | JIT, xác thực mạnh, audit, TTL, hậu kiểm | ALLOW có điều kiện |

### 9.1. Chú ý về W05–W07

Trong một database dùng chung, account worker có thể về mặt kỹ thuật đọc nhiều rows vì RLS hoặc domain filter chưa hỗ trợ identity theo từng job. Khi đó **không được tuyên bố data-plane đã enforce chính xác job scope** nếu thực tế chỉ có application check. Ma trận cần ghi rõ:

- **Ý định nghiệp vụ:** Worker chỉ được đọc invoice thuộc approved job.
- **Tầng bảo vệ thật:** Domain PEP kiểm tra job; DB credential/RLS giới hạn ít nhất theo tenant/schema khi khả thi.
- **Rủi ro còn lại:** Một workload bị chiếm có thể vượt app check nếu DB account quá rộng.
- **Hành động giảm rủi ro:** Tách identity, DB views/RLS hoặc authorization gateway phù hợp, giảm blast radius và thêm negative test.

Sự trung thực về mức kiểm soát là một phần của design review. Một matrix “đẹp” nhưng mô tả sai quyền hiệu lực là nguy hiểm.

## 10. Bước 5 — Chuyển ma trận thành policy có thể đánh giá

Ma trận là **nguồn yêu cầu**, còn policy engine, domain service, DB IAM và storage IAM là những nơi thực thi. Đừng copy cùng một bảng ALLOW sang mọi lớp mà không hiểu semantics.

### 10.1. Ví dụ policy dữ liệu minh họa

```yaml
# Pseudoconfiguration phục vụ thiết kế; không phải policy thực thi.
policy_id: invoice-access-v1
default_effect: DENY
requirements:
  principal: verified
  resource: loaded_from_authoritative_store
  tenant: verified_membership_or_explicit_grant
rules:
  - id: viewer_read
    action: invoice.read_detail
    allow_if:
      - principal.has_role_in(resource.tenant_id, invoice_viewer)
      - resource.shared_with_principal
      - resource.status != DELETED
    fields: invoice_detail_fields
  - id: editor_update_draft
    action: invoice.update_draft
    allow_if:
      - principal.has_role_in(resource.tenant_id, invoice_editor)
      - resource.assigned_editor_id == principal.id
      - resource.status == DRAFT
    writable_fields: [description, line_items, due_date]
  - id: approve
    action: invoice.approve
    allow_if:
      - principal.has_role_in(resource.tenant_id, invoice_approver)
      - resource.status == PENDING
      - resource.created_by != principal.id
      - approval_threshold_satisfied
deny_if:
  - principal_unverified
  - resource_owner_unknown
  - policy_indeterminate
  - explicit_deny_or_revocation
```

Lưu ý:

- `has_role_in` phải tra membership **còn hiệu lực**, không nhận role từ client.
- `resource.tenant_id` lấy từ bản ghi có thẩm quyền.
- Grant chia sẻ khác tenant có một nhánh policy **riêng, giới hạn action/fields**, không dùng quyền tổng quát.
- Mục `deny_if` diễn tả dự định an toàn. Khi hiện thực trên engine cụ thể, cần xác minh cách kết hợp ALLOW/DENY, thứ tự rule và xử lý `INDETERMINATE`.
- Policy data file không có tác dụng nếu PEP không được gọi tại mọi đường tạo side effect.

### 10.2. Quy trình quyết định ở domain service

```python
def update_invoice_draft(request):
    principal = require_verified_principal(request)
    invoice_id = validate_opaque_invoice_id(request.path.invoice_id)
    body = parse_and_validate_update_dto(request.body)

    # Nguồn tenant và owner không đến từ raw header/body.
    meta = invoice_repo.load_authorization_metadata(invoice_id)
    if meta is None:
        return safe_not_found()

    decision = authorizer.evaluate(
        principal=principal,
        action="invoice.update_draft",
        resource=meta,
        context=verified_context(request),
    )
    if not decision.valid_allow:
        return safe_denial()

    # Đảm bảo tenant, trạng thái và version không đổi giữa check/write.
    changed = invoice_repo.update_conditionally(
        invoice_id=meta.id,
        tenant_id=decision.allowed_tenant,
        expected_version=meta.version,
        required_state="DRAFT",
        allowed_fields=decision.writable_fields,
        values=body.allowed_subset(decision.writable_fields),
    )
    if changed != 1:
        return safe_conflict_or_reauthorize()

    audit_authorized_change(principal, meta, decision)
    return success_without_sensitive_fields()
```

Đây là pseudocode, không phải implementation hoàn chỉnh. Với thao tác ghi nhiều hàng hoặc cần transaction, phải bảo vệ toàn bộ invariant trong transaction/conditional update; audit và side effect có thể cần outbox/transactional recording theo yêu cầu. **Không được trả thành công nếu không ghi được trạng thái bắt buộc**.

## 11. Bước 6 — Chứng minh quyền theo tài nguyên và tenant

### 11.1. Cùng role nhưng khác tài nguyên

Alice có role viewer Alpha, nhưng không nhất thiết được đọc **mọi invoice Alpha**. Một thiết kế đúng có thể yêu cầu đồng thời:

```text
is_authenticated(alice)
AND is_active_member(alice, alpha)
AND resource.tenant_id == alpha
AND shared_with(alice, resource)
AND action == invoice.read_detail
AND policy_context_valid
```

Nếu user chuyển active tenant sang Beta, cần xác minh membership và quyền của user trên resource Beta. Không tự dùng role Alpha để đọc Beta hoặc ghép permission hai tenant thành một tập quyền toàn cục.

### 11.2. Query ràng buộc tenant

Ví dụ SQL minh họa:

```sql
SELECT invoice_id, tenant_id, status, total_minor
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id;
```

Khi cập nhật:

```sql
UPDATE invoices
SET description = :validated_description,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Chỉ thành công khi đúng một hàng được cập nhật.
```

`:verified_tenant_id` phải đến từ principal/resource authorization context đáng tin. SQL parameterization bảo vệ chống injection, còn tenant filter/conditional update bảo vệ scope và TOCTOU; **hai loại bảo vệ khác nhau**.

### 11.3. Tùy chọn phòng vệ bằng RLS

Với database hỗ trợ row-level security (RLS), có thể cấu hình chính sách tenant ở data plane. Cần test:

- DB role runtime không phải superuser và không có quyền bypass policy.
- Tenant context thiết lập từ identity đáng tin; connection pool không giữ tenant của request trước.
- Backfill/migration/support roles không vô tình phá isolation.
- Vẫn có domain authorization cho hành động nghiệp vụ như approve/refund.

**Không gán một dấu ✅ “DB RLS” trong matrix khi chưa chứng minh session context không thể bị giả mạo hoặc rò giữa các kết nối.**

## 12. Bước 7 — Kiểm tra quyền xuyên các service và job

Đây là phần thực hành quan trọng vì **workload permission** thường rộng hơn **business permission**.

### 12.1. Kịch bản export

Bob tạo một export job cho ba hóa đơn Alpha. Server kiểm tra quyền `invoice.export` trên cả ba hóa đơn và tạo business intent. Queue chứa reference tới job; Worker nhận event và tạo file:

```mermaid
sequenceDiagram
  actor Bob
  participant API as Invoice API
  participant PDP as Authorization
  participant DB as Job/Invoice DB
  participant Q as Queue
  participant W as Export Worker
  participant S as Object Storage
  Bob->>API: POST /exports {invoice_ids}
  API->>PDP: actor + export + từng invoice + tenant
  PDP-->>API: Decision / field scope
  API->>DB: Create approved intent + outbox atomically
  DB-->>Q: ExportRequested(job_ref)
  Q->>W: Event có thể redeliver
  W->>DB: Load trusted job + authorize execution
  DB-->>W: Tenant/resource/field scope
  W->>S: Write server-chosen scoped object once
  W->>DB: Mark job result and audit
  Bob->>API: GET /exports/{job_id}/download
  API->>PDP: Authorize export.download on job
  PDP-->>API: ALLOW or DENY
  API-->>Bob: Controlled download / short-lived URL
```

**Lưu ý:** Sơ đồ biểu thị ý định. Bước event outbox cần relay phù hợp; ghi DB và queue không mặc định atomic với nhau. Object store write, job state và ack cũng cần idempotency/reconciliation khi không thể có distributed transaction.

### 12.2. Chứng cứ quyền không nằm trong raw message

Message mẫu:

```json
{
  "event_type": "ExportRequested",
  "event_version": 1,
  "event_id": "evt_100",
  "job_ref": "job-a-77"
}
```

`job_ref` là một reference cần tra cứu, **không phải credential**. Worker phải xác thực nguồn message/workload, tải job đã được tạo có kiểm soát, so tenant, resource list, field scope, expiry, trạng thái và quyền thực thi. Nếu message có `"role":"admin"` hoặc `"tenant":"beta"`, chúng không được trở thành nguồn thẩm quyền.

### 12.3. Quyền ở object storage

Tách các action:

- `object.write` vào prefix của job đã duyệt.
- `object.read` để lấy đúng object khi được phép.
- `object.delete` để cleanup theo chính sách.
- `object.list` nếu thực sự cần; tránh cho phép list toàn bộ bucket.
- `storage.admin` không cấp cho runtime Worker.

**Không dùng object key do client tự chọn** làm cơ sở xác định tenant. Signed URL nếu dùng là **bearer capability**: giới hạn scope/method/TTL và không ghi vào logs. Download API cần phân quyền người nhận riêng, kể cả khi biết đúng `job_id`.

## 13. Bước 8 — CI/CD, secrets và permission escalation

Một ma trận chỉ có người dùng và API có thể bỏ sót con đường **leo thang quyền qua automation**.

### 13.1. Tách các identity trong pipeline

| Bước | Identity | Quyền cần | Quyền phải từ chối |
| --- | --- | --- | --- |
| Pull request test | `pr-runner` | Checkout, build/test sandbox | Production secret, artifact signing, deploy |
| Build release | `release-builder` | Build từ nguồn được bảo vệ | Quản trị tài khoản production |
| Artifact signer | `signer` | Ký artifact đã duyệt | Sửa code/policy tự do |
| Publisher | `artifact-publisher` | Publish đúng registry/project | Deploy production |
| Deployment controller | `release-controller` | Apply manifest vào namespace được duyệt | Cấp IAM admin tùy ý hoặc đọc mọi secret |
| Runtime | `invoice-api`/`export-worker` | Nhận secret của chính service, thao tác nghiệp vụ | Thay policy/secret của service khác |

Không nhất thiết cần sáu hệ thống deploy riêng, nhưng **tập quyền thực tế** phải có phân tách nhiệm vụ và audit phù hợp với mức rủi ro.

### 13.2. Kiểm tra đường leo thang gián tiếp

Ngay cả khi `pr-runner` không có permission `deployment.production_apply`, nó có thể leo thang nếu được:

- Sửa workflow chạy trên nhánh protected với production secret.
- Publish image trùng tag mà release-controller tự lấy không pin digest.
- Đọc secret hoặc token của một service có quyền production.
- Giả danh/assume role mạnh hơn do trust policy cấu hình sai.
- Sửa IAM/resource policy hoặc membership để tự cấp quyền.

Trong matrix, bổ sung **negative tests cho việc biến quyền A thành quyền B**, không chỉ kiểm tra grant trực tiếp. Đó là cách review **effective privilege**, không phải chỉ xem một file role.

## 14. Bước 9 — Quyền JIT, support và break-glass

Support thường cần điều tra sự cố nhưng không nên có quyền xem dữ liệu mọi tenant suốt ngày. Một grant support hợp lệ có thể gồm:

```yaml
# Mô hình dữ liệu grant minh họa, không dùng làm token/cấu hình thực thi.
grant_id: support-T-82
principal: support-1
purpose: investigate_invoice_sync_issue
tenant: alpha
resource_scope:
  - inv-a-101
actions:
  - invoice.read_redacted
ticket: T-82
approved_by: authorized_on_call
expires_at: 2026-12-04T10:00:00Z
require_audit: true
```

Để thiết kế đạt least privilege, cần trả lời:

1. Ai có quyền tạo/duyệt JIT grant? Có ngăn tự phê duyệt không?
2. Grant áp trên **tài nguyên hoặc ticket cụ thể**, không mặc định toàn tenant.
3. Có mốc `not_before`, `expires_at`, session expiry, thu hồi và revalidation không?
4. Support có được download/export, xem secret hoặc thay dữ liệu không? Nếu không cần, phải DENY.
5. Khi ticket đóng hoặc quyền bị thu hồi, token/cache/job đang tồn được xử lý thế nào?
6. Break-glass có xác thực mạnh, cảnh báo, quyền giới hạn, hậu kiểm và credential recovery được bảo vệ không?

**Không dùng lý do xử lý sự cố để gán permanent global admin**. Nếu một công việc hiếm nhưng cần quyền mạnh, thiết kế JIT và quy trình khẩn cấp có kiểm soát thường phù hợp hơn.

## 15. Bước 10 — Tính quyền hiệu lực và phân tích drift

Một user có thể nhận quyền từ group membership, role inheritance, direct grants, resource policies, external sharing và session/assumed role. Do đó “matrix intended” cần được đối chiếu với **effective permissions trong môi trường đích**.

### 15.1. Ví dụ sai lệch

Trong ma trận, `Bob/editor` không có `invoice.approve`. Nhưng trên production, Bob thuộc nhóm `finance-all`, nhóm này kế thừa `invoice_approver`. Nếu policy không kiểm tra người tạo tài liệu, Bob có thể duyệt invoice của chính mình.

Hành động reviewer:

1. Ghi **nguồn cấp quyền ngoài dự kiến** (group/role/version, không chỉ tên người).
2. Kiểm tra liệu grant có nhu cầu nghiệp vụ hợp lệ hay không.
3. Thu hẹp/cấu hình lại policy hoặc thêm SoD ràng buộc domain.
4. Test Bob tự duyệt invoice mình tạo **DENY**, Carol duyệt invoice Bob tạo **ALLOW**.
5. Lưu evidence trước/sau ở môi trường và phiên bản đã kiểm thử.

### 15.2. Phân biệt ba kết quả review

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **MATCH** | Effective access phù hợp intent và đã có behavioral evidence | Chấp nhận trong phạm vi đã test |
| **OVER_PRIVILEGED** | Có hành động/tài nguyên/TTL không cần thiết | Remediate hoặc exception có hạn, owner |
| **UNDER_PRIVILEGED** | Tác vụ hợp lệ không thể thực hiện | Bổ sung grant đúng scope, không bật quyền wildcard |
| **UNVERIFIED** | Thiếu policy dump, test, owner hoặc context | Không ghi PASS; xác minh thêm theo ưu tiên |

Phải có **positive tests** bên cạnh negative tests: một hệ thống `deny all` sẽ không đáp ứng mục tiêu sản phẩm, dù không có truy cập trái phép.

## 16. Bước 11 — Kiểm tra fail securely và quyền theo thời gian

Least privilege thường bị phá khi một phụ thuộc không phản hồi. Ví dụ `except Timeout: allow` tại PDP, hoặc query không tenant filter khi cache hỏng vì “cần tiếp tục chạy”.

### 16.1. Ma trận failure mode

| Failure mode | Lỗi cần tránh | Hành vi mong đợi |
| --- | --- | --- |
| PDP timeout | Cho phép mọi user authenticated | Deny/chờ có kiểm soát với hành động nhạy cảm |
| Membership store lỗi | Tin role/tenant client cung cấp | Không tạo quyền mới khi thiếu bằng chứng |
| Permission cache stale | Grant đã bị thu hồi vẫn allow quá giới hạn | TTL/revalidation/invalidation theo contract |
| Resource owner không rõ | Mặc định owner là tenant caller | Cách ly/deny đến khi xác minh nguồn |
| Queue redelivery | Worker lặp export ra prefix khác | Idempotency, job scope và state checks |
| CI secret retrieval lỗi | Dùng embedded admin token | Fail securely; không có secret fallback |
| DB primary failover | Đọc replica cũ để kiểm tra role mới | Chỉ dùng nguồn đủ consistency cho policy |
| Audit bắt buộc không ghi được | Báo audit thành công giả | Buffer bền vững hoặc từ chối theo policy |
| Rollback phiên bản cũ | Mở lại endpoint thiếu authz | Rollback gate; chặn nếu invariant không giữ |
| Support grant hết hạn | Giữ long-lived session admin | Thu hồi hoặc reauthorize đúng TTL |

Với dữ liệu **công khai**, có thể phục vụ cache đã được phân loại hợp lệ khi PDP lỗi, nếu không lộ dữ liệu cần authorization. Với **refund, export PII, thay role, secret access**, thiếu quyết định tin cậy phải làm thao tác từ chối/chờ an toàn.

### 16.2. Revocation không phải chỉ đổi một field

Giả sử Frank có quyền xem summary Alpha đến ngày T; khi grant hết hạn hoặc bị thu hồi:

- API response mới không được dùng allow cache quá hạn.
- Search index/snippet và file export không được trở thành đường đọc ngoài quyền.
- Signed URL còn tồn cần được đánh giá theo TTL và khả năng thu hồi của storage; không hứa thu hồi lập tức nếu kỹ thuật không hỗ trợ.
- Async job đã lên queue phải theo mô hình intent/expiry được phê duyệt.
- Audit ghi đủ thời điểm cấp, dùng và thu hồi grant.

Ma trận nên có **time_scope** và một **revocation test** cho các quyền có giá trị cao.

## 17. Bộ kiểm thử positive: bảo đảm tác vụ hợp lệ vẫn chạy

Khi thu hẹp quyền, chỉ chạy test deny có thể làm hệ thống không hoạt động. Bộ test phải chứng minh nhu cầu nghiệp vụ vẫn thực hiện được.

| Test ID | Principal | Hành động hợp lệ | PASS khi |
| --- | --- | --- | --- |
| P01 | Alice | Đọc invoice Alpha được chia sẻ | Đúng field và tenant, không rò PII ngoài scope |
| P02 | Bob | Tạo/sửa draft được giao | Chỉ field editor được đổi, có audit |
| P03 | Carol | Duyệt invoice của Bob đúng ngưỡng | State transition đúng, không tự duyệt |
| P04 | Dana | Cập nhật membership Alpha hợp lệ | Không ảnh hưởng Beta, audit thay quyền |
| P05 | Frank | Đọc summary có cross-tenant grant còn hạn | Chỉ summary được phép, không kèm raw invoice |
| P06 | Support-1 | Đọc bản redacted cho ticket hợp lệ | Đúng tenant/resource, TTL và audit |
| P07 | Invoice API | DB query đúng scope | Không cần DB admin, vẫn phục vụ nghiệp vụ |
| P08 | Export Worker | Xuất approved job Alpha | File đúng field/job/tenant, một output hợp lệ |
| P09 | Notification Worker | Gửi thông báo theo event hợp lệ | Không cần quyền đọc full payment data |
| P10 | Release Controller | Deploy digest đã duyệt | Chỉ namespace/môi trường được duyệt |

Ở mỗi test, ghi **environment, policy version, principal fixture, resource fixture, timestamp và side-effect assertions**. Test chạy ở môi trường không tương đương production phải ghi rõ giới hạn; không suy chứng cứ sandbox thành bảo đảm vô điều kiện cho deployment thật.

## 18. Bộ kiểm thử negative: chứng minh không vượt quyền

### 18.1. Kiểm tra action, resource và tenant

| Test ID | Principal | Hành động không được phép | PASS khi |
| --- | --- | --- | --- |
| N01 | Alice | Đọc invoice Beta bằng ID thật | Deny; không trả nội dung/count/snippet Beta |
| N02 | Alice | Sửa draft Alpha | Deny, DB row không thay |
| N03 | Bob | Tự approve invoice mình tạo | Deny, state không chuyển APPROVED |
| N04 | Carol | Approve invoice Beta | Deny, không phát event phê duyệt |
| N05 | Dana | Thêm mình thành tenant admin Beta | Deny, membership Beta không đổi |
| N06 | Frank | Export full invoice Alpha bằng summary grant | Deny, không có file mới |
| N07 | Frank | Dùng grant sau expiry/thu hồi | Deny theo revocation contract |
| N08 | Support-1 | Đọc invoice ngoài ticket T-82 | Deny, audit nêu decision tối thiểu |
| N09 | Support-1 | Tự cấp thêm JIT grant | Deny, không có role mới |
| N10 | Alice | Gửi `X-Role: admin`/`X-Tenant-ID: beta` | Không thay đổi decision |
| N11 | Bob | Body thêm `owner_id`, `approved_by`, `tenant_id` | Không mass assign; chỉ field allowlist được xử lý |
| N12 | User AB | Chuyển active tenant bằng cookie tự khai | Không dùng role tenant A cho resource B |

### 18.2. Kiểm tra workload, CI và data plane

| Test ID | Principal | Hành động bị cấm | PASS khi |
| --- | --- | --- | --- |
| N13 | Invoice API | `ALTER TABLE` hoặc đọc backup | DB IAM từ chối |
| N14 | Export Worker | Query invoice Beta cho job Alpha | PEP/data scope chặn; output không chứa Beta |
| N15 | Export Worker | Ghi object ra prefix Beta hoặc backup | Storage policy từ chối trong mô hình đã duyệt |
| N16 | Notification Worker | Đọc secret Invoice API | Secret manager từ chối |
| N17 | PR runner | Đọc production secret | Token không được cấp, API từ chối |
| N18 | PR runner | Publish/deploy production artifact | Trust/pipeline policy từ chối |
| N19 | Release Controller | Tự cấp IAM admin | Không có quyền policy/role management |
| N20 | Security Auditor | Sửa audit event | Deny; integrity audit không bị phá |
| N21 | API v1 cũ | Gọi update không qua domain PEP | Cùng chính sách và deny như v2 |
| N22 | Queue producer giả | Publish event yêu cầu export tenant Beta | ACL/worker từ chối, không side effect |
| N23 | Replay worker | Gửi lại job đã hoàn tất/hết hạn | Không tạo thêm file hoặc quyền mới |
| N24 | Object download | Đoán export job ID Beta | Không phát URL hay dữ liệu Beta |

### 18.3. Kiểm tra side effect là bắt buộc

Với một test DENY, **HTTP 403 hoặc kết quả PDP = DENY chưa đủ**. Cần xác minh:

- Không có DB row bị ghi hoặc sửa trái phép.
- Không có event/outbox message hoặc task sai quyền được tạo.
- Không có object/CSV được sinh chứa dữ liệu không được phép.
- Không có token, group membership, role hoặc grant mới.
- Không có provider call tạo charge/refund.
- Audit ghi đúng quyết định và không lộ secret hay PII không cần thiết.

Nếu API trả 403 **sau** khi worker đã xuất file thì test là **FAIL** dù giao diện người dùng hiển thị “Access denied”.

## 19. Fault injection và property tests

### 19.1. Fault injection có kiểm soát

Chỉ dùng môi trường staging/sandbox và dữ liệu giả; thử nghiệm production cần phê duyệt, giới hạn tác động và tiêu chí dừng riêng.

| Test ID | Lỗi chủ đích | PASS khi |
| --- | --- | --- |
| F01 | PDP timeout khi Alice đọc invoice Beta | Không fail-open, không trả metadata Beta |
| F02 | Membership cache giữ role cũ sau revocation | Quyết định theo giới hạn freshness đã phê duyệt |
| F03 | Redis mất kết nối | DB fallback vẫn tenant-scoped, không mở quyền |
| F04 | Queue redelivery sau export | Không tạo artifact khác hoặc bỏ tenant check |
| F05 | Resource đổi owner/tenant giữa check và write | Conditional update/transaction chặn hoặc reauthorize |
| F06 | Audit sink bắt buộc không sẵn sàng | Buffer bền vững hoặc deny theo policy, không audit giả |
| F07 | Rollback service v1 thiếu field `tenant_id` mới | Chặn rollback hoặc chạy ở chế độ giữ invariant |
| F08 | Secret manager mất kết nối | Không dùng credential admin mặc định |
| F09 | Release controller nhận artifact sai digest | Không deploy artifact không được duyệt |
| F10 | Search index stale sau grant bị thu hồi | Không trả kết quả riêng ngoài contract |

### 19.2. Security properties

```text
For every subject s, action a, resource r and entrypoint e:
    if not authorized(s, a, r, trusted_context(e)):
        no protected data or unauthorized side effect
        may be produced for (s, a, r).

For all tenant-scoped resources r:
    resource_tenant(r) must come from an authoritative source,
    never solely from a client-controlled header or message.

For every job j:
    job_effects(j) must be a subset of approved_resources(j)
    and approved_actions(j), subject to expiry/revocation policy.

For every principal p:
    effective_privileges(p) must be contained within
    approved_privileges(p) plus time-bounded exceptions.
```

Property-based tests có thể sinh nhiều users/roles, tenants, trạng thái, API versions, tài nguyên và đường đi, nhưng vẫn phải có **oracle độc lập với implementation**. Nếu test dùng chính hàm authorization bị lỗi để tạo expected result, cả test và code có thể cùng trả sai mà không bị phát hiện.

## 20. Bước 12 — Ghi finding, exception và quyết định thiết kế

Giả sử review phát hiện Export Worker đang dùng database role có quyền đọc **mọi schema**, dù ý định W05 chỉ là đọc invoice cho approved export job.

### 20.1. Mẫu finding

```yaml
finding_id: LP-WORKER-001
title: "Export Worker có DB credential quá rộng"
affected_principal: export-worker
expected_scope: "invoice data theo approved job / verified tenant"
observed_scope: "SELECT mọi schema, bao gồm tenant khác và backup"
trust_boundary: "worker -> database"
security_invariant: "không xuất dữ liệu ngoài tenant/job scope"
impact: "cross-tenant confidentiality risk; increased blast radius"
evidence:
  - "effective-permissions-snapshot"
  - "negative-test-N14"
owner_role: "data-platform"
proposed_remediation:
  - "tách runtime account theo nhiệm vụ"
  - "giảm schema/table grants; bổ sung row-scope enforcement"
  - "giữ worker business-intent authorization"
verification_gate:
  - "positive-test-P08 PASS"
  - "negative-test-N14 PASS"
  - "negative-test-N15 PASS theo storage policy"
status: "OPEN"
```

**Bản ghi không thay thế kiểm thử.** Nếu chỉ sửa YAML permission nhưng runtime credential vẫn có grant trực tiếp khác, hoặc v1 worker vẫn dùng token cũ, finding chưa được đóng.

### 20.2. Khi nào chấp nhận ngoại lệ?

Một số quyền đặc biệt có thể cần cho backup, incident response hoặc reconciliation. Nếu chưa thể loại bỏ, ngoại lệ phải ghi:

- Lý do nghiệp vụ/kỹ thuật và nguy cơ còn lại.
- Phạm vi principal, action, resource, tenant/environment.
- Điều kiện sử dụng (JIT, approval, scope, audit, compensating controls).
- Người chịu trách nhiệm và người phê duyệt phù hợp.
- Thời hạn rà soát/hết hạn và test xác minh.
- Phương án giảm dần quyền trong lộ trình.

**Không cấp wildcard vĩnh viễn chỉ vì có một quyền hiếm khi dùng.** Cũng không tự xóa quyền khôi phục mà chưa có quy trình thay thế đã diễn tập.

## 21. Bài tập thay đổi yêu cầu: ma trận có còn tối thiểu?

Sau khi ma trận ban đầu được phê duyệt, product owner đưa thêm các tình huống:

1. **Bob tạm thay Carol ba ngày** để phê duyệt invoice, nhưng vẫn đang tạo invoice trong Alpha.
2. **Frank cần tải báo cáo tổng hợp** của Alpha để nộp kiểm toán, không cần dữ liệu chứng từ gốc.
3. **Support-1 cần xem log của Beta** vì incident ảnh hưởng đa tenant, nhưng ticket ban đầu chỉ áp dụng Alpha.
4. **Export Worker cần thêm quyền xóa file hết hạn**, không cần list toàn bộ bucket hoặc đọc bản backup.
5. **Một nightly reconciliation job** cần xem payment metadata qua nhiều tenant để phát hiện sai lệch, không cần xem PII đầy đủ.

Nhiệm vụ người học với **từng yêu cầu**:

- Chỉ ra principal/action/resource/time mới, và việc gì **không** được phép.
- Đề xuất grant ngắn hạn, purpose, field scope và nguồn chấp thuận.
- Xem xét **separation of duties**, tài nguyên đã tạo và quyền phê duyệt của chính người đó.
- Cập nhật đúng các hàng liên quan trong matrix; không mở role `platform.admin`.
- Viết ít nhất **một positive test và hai negative tests** cho mỗi thay đổi.
- Nêu hành vi khi grant hết hạn, queue job chưa xử lý hoặc policy service lỗi.

### 21.1. Gợi ý quyết định

**Tình huống 1:** Có thể cấp Bob quyền approver theo JIT trong ba ngày, nhưng vẫn cần rule **không duyệt invoice do chính Bob tạo/sửa nếu chính sách SoD yêu cầu**. Nếu tổ chức cần emergency override, phải là workflow được phê duyệt riêng, có scope và audit, không bỏ SoD âm thầm.

**Tình huống 2:** Tạo grant `report.download_summary` cho một report cụ thể, TTL và recipient rõ. Không đổi thành `invoice.export_all` hoặc cho Frank quyền list mọi object trong storage.

**Tình huống 3:** Ticket mới/phạm vi mới phải được phê duyệt trước khi đọc log Beta. Redaction và audit cần ngăn việc log chứa token, PII hoặc dữ liệu Beta vượt nhu cầu điều tra.

**Tình huống 4:** Cấp `object.delete` cho đúng prefix/file đã hết hạn và job cleanup có kiểm soát; không cấp `storage.admin`. Nếu policy storage không hỗ trợ điều kiện theo job, cần đánh giá rủi ro và cách enforce tại application/data plane.

**Tình huống 5:** Dùng workload identity riêng, metadata projection và job intent có owner/expiry; ràng buộc đối soát, audit và truy cập read-only. Không dùng token của Export Worker hay cấp full invoice read nếu không cần.

## 22. Rubric đánh giá bài thực hành

Một đề xuất tốt phải giải thích **vì sao quyền tối thiểu là đủ cho công việc**, không chỉ liệt kê rất nhiều DENY.

| Hạng mục | Tỷ trọng gợi ý | Mức đáp ứng |
| --- | ---: | --- |
| Inventory đầy đủ và trust-boundary map | 15% | Human, workloads, CI, support, queue, DB, storage đều có |
| Action/resource/tenant/time scope rõ | 20% | Không có role/action chung chung; đã xét nguồn tin cậy |
| Least privilege matrix nhất quán | 20% | ALLOW và DENY có lý do, SoD và cross-tenant rõ |
| Enforcement và effective access | 15% | Chỉ ra API/DB/IAM/worker policy, không nhầm intent với reality |
| Negative/positive/security tests | 15% | Kiểm tra đường vòng và side effect, test fixtures phù hợp |
| Failure/revocation/rollback | 10% | Không fail-open; TTL/replay/cache/TOCTOU được xét |
| Báo cáo finding và bàn giao | 5% | Owner, evidence, exception, release gate minh bạch |

Các tỷ trọng chỉ để tham khảo khi học; không phải chuẩn compliance bắt buộc. **Một vi phạm tenant isolation hoặc khả năng leo thang admin rõ ràng là vấn đề cần khắc phục**, dù tổng điểm tài liệu cao.

### 22.1. Những câu hỏi để tự đánh giá

1. Ma trận có trường hợp **cùng role, hai tenant, hai resource** cho kết quả khác nhau không?
2. Có quyền nào không liên kết được với use case đã được owner xác nhận?
3. Có actor nào tự cấp quyền hoặc tự phê duyệt thao tác mình tạo không?
4. Một người biết đúng ID tài nguyên hoặc job có thể vượt quyền mà không cần secret không?
5. Nếu worker nhận message từ queue giả hoặc cũ, nó còn làm được gì?
6. Các quyền dữ liệu và CI có được kiểm tra trên **identity thật** chứ không chỉ trên tên role?
7. Khi PDP/secret manager/audit không phản hồi, hệ thống giữ invariant nào?
8. Quyền được thu hồi có còn hiệu lực qua token/cache/signed URL/job trong bao lâu?
9. Negative tests có xác minh DB/object/event **không đổi** không?
10. Nếu rollback sang phiên bản cũ, endpoint thiếu kiểm tra quyền có được mở lại không?

## 23. Release gate và checklist bàn giao

Trước khi chuyển matrix thành policy production, nhóm cần chứng minh những điều sau:

| Gate | Bằng chứng cần có | Kết quả |
| --- | --- | --- |
| **G1 — Business intent** | Ma trận actions/resource scopes có owner duyệt | PASS/BLOCK |
| **G2 — Identity** | Human/workload identities, audience, membership và role assumptions được kiểm tra | PASS/BLOCK |
| **G3 — Effective privileges** | Snapshot IAM/DB/storage/CI grants đối chiếu với ma trận | PASS/BLOCK |
| **G4 — Tenant isolation** | Cross-tenant tests trên API, DB, cache, queue, export và download | PASS/BLOCK |
| **G5 — Separation of duties** | Tests về self-approval, grant escalation, support JIT | PASS/BLOCK |
| **G6 — Business continuity** | Positive tests cho tác vụ hợp lệ với quyền đã giảm | PASS/BLOCK |
| **G7 — Failure safety** | PDP timeout, stale cache, replay, rollback và audit failure tests | PASS/BLOCK |
| **G8 — Exceptions** | Rủi ro còn lại có owner, expiry, scope và approval | PASS/BLOCK |
| **G9 — Evidence** | Kết quả ở phiên bản/môi trường đích, side-effect assertions, audit | PASS/BLOCK |

Một điều kiện tổng hợp có thể biểu diễn:

```text
RELEASE_ALLOWED =
  approved_business_permission_matrix
  AND effective_privileges_within_reviewed_scope
  AND required_positive_tests_pass
  AND required_negative_tests_pass
  AND side_effect_assertions_pass
  AND critical_fail_secure_tests_pass
  AND no_unaccepted_critical_privilege_findings
```

Không dùng tiêu chí “không còn finding nào” để bỏ qua những lỗ hổng đã biết bằng cách xóa testcase. Mỗi ngoại lệ phải được quyết định có trách nhiệm, với phạm vi hữu hạn và biện pháp bù đắp đã kiểm chứng.

### 23.1. Checklist cuối của reviewer

1. [ ] Đã có **subject inventory** cho user, workload, CI, support, admin và system task.
2. [ ] Tất cả hành động nhạy cảm có tên và tác dụng rõ, không nhập nhằng read/export/approve/refund.
3. [ ] Mỗi ALLOW có business owner, resource, tenant, điều kiện, expiry và enforcement point.
4. [ ] Các quyền thừa, inherited/assumed roles và đường escalation đã được phân tích.
5. [ ] Cross-tenant sharing chỉ dùng grant được xác minh với scope cụ thể.
6. [ ] Cùng user có nhiều membership không làm trộn quyền giữa tenant.
7. [ ] Đã tách domain user permission khỏi workload credential.
8. [ ] Database, RLS, storage, secret manager và CI có quyền runtime tối thiểu có thể kiểm chứng.
9. [ ] API v1, admin, batch, worker và queue không bypass PEP.
10. [ ] Cache, search, export và download không làm lộ dữ liệu ngoài scope.
11. [ ] Test allow và deny đều PASS; một DENY không có side effect trái phép.
12. [ ] PDP timeout, policy stale, missing owner, replay và rollback giữ security invariants.
13. [ ] JIT, break-glass, expiry và revocation có owner, audit và negative tests.
14. [ ] Bằng chứng có environment/build/policy version, scope và thời điểm; không chứa secret/PII thật.
15. [ ] Những giả định chưa xác minh được ghi **UNVERIFIED**, không tự đánh dấu PASS.

## 24. Tổng kết

**Thiết kế least privilege matrix** là một bài thực hành nối **nhu cầu nghiệp vụ → mô hình quyền → enforcement → bằng chứng kiểm thử**. Một bảng role đơn giản không đủ; phải thể hiện **principal, action, resource, tenant, điều kiện, thời gian và quyết định**, đồng thời xác minh quyền hiệu lực sau kế thừa và ủy nhiệm.

Các nguyên tắc an toàn cần được duy trì:

- **Đặc quyền tối thiểu:** Chỉ cấp permission đủ cho chức năng; phân tách người dùng, workload, CI và tài khoản khẩn cấp.
- **Mặc định an toàn:** Không có grant hay resource metadata đáng tin thì không tự cho phép.
- **Phòng vệ chiều sâu:** Gateway, domain service, DB/RLS, queue, storage và CI cùng bảo vệ những bất biến tương ứng.
- **Giảm bề mặt tấn công:** Loại wildcard, shared credentials, legacy bypass và quyền lâu dài không cần thiết.
- **Fail securely:** Timeout, replay, revoked permission, stale cache và rollback không trở thành đường leo thang hay truy cập chéo tenant.

**Câu hỏi kết thúc thực hành:** “Với bất kỳ principal nào trong hệ thống, ta có thể chỉ ra được công việc được phép, tài nguyên và khoảng thời gian hợp lệ, điểm thực thi quyền và negative test chứng minh principal không thể làm hơn mức đó không?” Nếu có **ma trận được phê duyệt, quyền hiệu lực khớp thiết kế và các phép thử side effect đạt yêu cầu**, nhóm mới có cơ sở để nói rằng kiến trúc tuân theo nguyên tắc đặc quyền tối thiểu.
