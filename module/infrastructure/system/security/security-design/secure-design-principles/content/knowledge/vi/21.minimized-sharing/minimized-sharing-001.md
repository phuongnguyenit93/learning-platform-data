# Minimized sharing là gì

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **minimized sharing** (giảm chia sẻ đến mức cần thiết) như một nguyên tắc thiết kế an toàn và phân biệt nó với việc cấm mọi hình thức chia sẻ.
- Nhận diện những thứ một hệ thống đang chia sẻ: **dữ liệu, quyền, credential, state, bộ nhớ, filesystem, cache, dịch vụ, đường mạng và cơ chế quản trị**.
- Xác định **ranh giới tin cậy**, người nhận, mục đích, thao tác, phạm vi tài nguyên và thời gian tồn tại của một chia sẻ.
- Giải thích vì sao chia sẻ quá rộng làm tăng **attack surface**, nguy cơ **cross-tenant access**, **lateral movement**, **confused deputy**, rò rỉ dữ liệu và **blast radius** khi một thành phần bị chiếm.
- Thiết kế việc chia sẻ có mục đích bằng **least privilege**, policy theo đối tượng, capability có phạm vi, tách workload, secure defaults và thu hồi quyền.
- Phân tích đánh đổi giữa bảo mật, cộng tác, hiệu suất và chi phí vận hành; xác định rủi ro còn lại khi tài nguyên bắt buộc dùng chung.
- Lập ma trận chia sẻ, mô hình đe dọa và các phép kiểm thử dương/âm để đánh giá một thiết kế trước triển khai.

## 1. Minimized sharing là gì?

**Minimized sharing** là nguyên tắc **chỉ chia sẻ dữ liệu, quyền, trạng thái và tài nguyên hệ thống trong phạm vi thực sự cần để thực hiện một nhiệm vụ được phép**. Thay vì giả định mọi người dùng hoặc mọi dịch vụ trong tổ chức cần truy cập một vùng dữ liệu chung, ta yêu cầu mỗi quan hệ chia sẻ phải có lý do, giới hạn, người chịu trách nhiệm và cách kiểm tra.

Một quyết định chia sẻ an toàn cần trả lời sáu câu hỏi:

1. **Ai chia sẻ cho ai?** Người dùng, tenant, workload, tài khoản dịch vụ hay đối tác nào?
2. **Chia sẻ cái gì?** Một tài liệu, trường dữ liệu, secret, hàng đợi, volume hay khả năng gọi API?
3. **Để làm gì?** Xem, chỉnh sửa, tạo báo cáo, xác minh, sao lưu hay quản trị?
4. **Qua kênh nào?** API có phân quyền, link có hạn, database role, shared volume, service-to-service call?
5. **Trong bao lâu?** Theo một request, một job, một dự án hay đến khi được thu hồi?
6. **Nếu thành phần nhận bị chiếm thì sao?** Nó có thể xem, sửa hoặc chuyển tiếp sang những gì khác?

> **Tinh thần chính:** Chia sẻ **đủ để hoàn thành công việc**, không mở thêm dữ liệu hay quyền chỉ vì dùng chung hạ tầng sẽ tiện hơn.

### Một ví dụ dễ hiểu

Trong nền tảng quản lý hóa đơn của doanh nghiệp, nhân viên A có quyền xem hóa đơn của phòng mình. A cần gửi một hóa đơn cụ thể cho kiểm toán viên B trong bảy ngày.

- **Chia sẻ quá rộng:** cấp cho B quyền truy cập toàn bộ bucket hoặc mọi hóa đơn của công ty; tạo link công khai không có hạn.
- **Chia sẻ tối thiểu:** cấp cho B quyền **chỉ đọc một hóa đơn xác định**, với điều kiện danh tính và thời hạn rõ, không được sửa/xóa hoặc chia sẻ tiếp nếu chính sách không cho phép.
- **Không chia sẻ gì:** có thể khiến nhiệm vụ kiểm toán hợp pháp không thực hiện được.

Thiết kế an toàn là lựa chọn thứ hai, **không phải tự động chọn cấm tuyệt đối**.

## 2. Vì sao chia sẻ tạo ra rủi ro?

Chia sẻ tạo thêm **chủ thể có thể chạm tài sản**, **đường truy cập** và **trạng thái chung phải bảo vệ**. Khi một bên bị lỗi, bị chiếm hoặc cấp quyền sai, hệ thống có thể chịu tác động ngoài phần công việc của bên đó.

| Rủi ro | Khi chia sẻ vượt nhu cầu | Hệ quả có thể xảy ra |
| --- | --- | --- |
| **Data exposure** | Nhiều user/tenant cùng đọc một dataset hoặc folder | Một tài khoản bị chiếm làm lộ nhiều khách hàng |
| **Cross-user/tenant access** | Cache key hoặc object ID không tách tenant | Người A nhận dữ liệu của B |
| **Lateral movement** | Nhiều dịch vụ dùng chung mạng, account hoặc mount | Kẻ tấn công đi từ service ít nhạy cảm sang tài sản quan trọng |
| **Confused deputy** | Worker có quyền máy rộng làm theo request thiếu scope | Worker đọc tệp người khác thay mặt caller |
| **Privilege escalation** | Một vai trò được chia sẻ cho nhiều nhu cầu khác nhau | Quyền đọc vô tình đi kèm quyền ghi/quản trị |
| **State interference** | Job hoặc process dùng chung temp/cache/global state | Ghi đè, dùng nhầm context, race và dữ liệu lẫn nhau |
| **Secret compromise** | Nhiều module biết cùng một signing key hoặc API token | Một module bị lộ làm ảnh hưởng toàn bộ dịch vụ |
| **Availability failure** | Tenant cùng dùng quota/disk/queue không có giới hạn | Một tenant làm đầy tài nguyên của cả hệ thống |
| **Audit ambiguity** | Nhiều người dùng chung account/credential | Khó truy ai đã thực hiện hành động |
| **Policy drift** | Quy tắc chia sẻ được sao chép ở nhiều điểm | Một đường cũ vẫn cho phép sau khi đã thu hồi |

**Giảm chia sẻ** vừa giảm khả năng bị truy cập trái quyền, vừa giới hạn **blast radius**: phạm vi dữ liệu, dịch vụ và người dùng bị ảnh hưởng nếu một kiểm soát thất bại.

Tuy nhiên, không phải cứ tách mọi thứ thành các service độc lập là an toàn hơn. Nếu các service vẫn dùng chung **một tài khoản admin và một secret**, bề ngoài có thể phân tách nhưng quyền hiệu lực vẫn chia sẻ rất rộng.

## 3. Những gì có thể đang được chia sẻ?

Đừng chỉ nghĩ đến nút “Share” của ứng dụng. Trong hệ thống thật, rất nhiều cơ chế chia sẻ **không xuất hiện trong giao diện người dùng**.

| Tài sản/cơ chế | Ví dụ chia sẻ | Điều cần giới hạn |
| --- | --- | --- |
| **Tài liệu và bảng dữ liệu** | Folder dự án, object storage, báo cáo, bản sao export | Người nhận, tài liệu cụ thể, action, tenant |
| **Credential/secret** | API key, token, khóa ký được nhiều workload sử dụng | Ai dùng, mục đích, phạm vi, thời hạn, khả năng rotation |
| **Danh tính máy** | Các worker dùng cùng service account | IAM role, resource, việc tách danh tính theo workload |
| **Session và security context** | `currentUser`, `currentTenant`, cache quyết định quyền | Vòng đời request, principal, resource, action, version |
| **Filesystem/volume** | `/tmp`, NFS/SMB share, PVC mount trên nhiều pod | UID/GID/ACL, workspace, quyền read/write và cleanup |
| **Bộ nhớ/cache** | Redis key chung hoặc process global state | Partition, key có đủ scope, TTL/invalidation |
| **Database** | Một schema, DB role hoặc connection pool dùng nhiều tenant | Query filter, row policy, DB role và transaction |
| **Mạng và control plane** | VPC rộng, VPN/peering, admin endpoint chung | Route, nguồn/đích, port và quyền vận hành |
| **Queue/worker** | Job của nhiều tenant cùng được xử lý | Scope job, tenant, idempotency, quota và quyền máy |
| **Telemetry/backup** | Log, tracing, backup chứa dữ liệu từ nhiều nơi | Redaction, access control, retention, quyền khôi phục |
| **Cơ chế phê duyệt** | Role admin chung, quyền sửa policy trên nhiều dự án | Separation of duties, cấp quyền theo phạm vi và audit |
| **Thư viện/chức năng chung** | File service, token signer, policy engine | Hợp đồng, caller hợp lệ, khả năng bypass, quyền hạ tầng |

Trong threat modeling, hãy đánh dấu **mọi đường cùng chạm một tài sản hoặc dùng một authority chung**. Chia sẻ có thể xảy ra ở tầng dữ liệu, logic, network, process hoặc tổ chức.

## 4. Minimized sharing liên hệ với các nguyên tắc secure design khác thế nào?

Minimized sharing thường được thực hành cùng nhiều nguyên tắc, nhưng **không trùng nghĩa hoàn toàn**.

| Nguyên tắc | Câu hỏi chính | Liên hệ với sharing |
| --- | --- | --- |
| **Minimized sharing** | Những gì đang được chia sẻ giữa ai, qua đâu và trong bao lâu? | Giảm các quan hệ/diện tích chia sẻ không cần thiết |
| **Least privilege** | Mỗi chủ thể có **bao nhiêu quyền** để làm nhiệm vụ? | Thu hẹp hành động và resource trong từng quan hệ chia sẻ |
| **Least common mechanism** | Có cơ chế dùng chung nào có thể tách hoặc giảm không? | Giảm phụ thuộc vào cơ chế/điểm chung giữa bên không tin nhau |
| **Isolation** | Có ranh giới ngăn bên này tác động bên kia không? | Thực thi phân tách bằng process, filesystem, network, tenancy |
| **Secure defaults** | Nếu chưa cấu hình, hệ thống mặc định chia sẻ cho ai? | Ưu tiên private/restricted thay vì public/everyone |
| **Complete mediation** | Mọi lần truy cập có qua kiểm soát quyền không? | Không để preview/export/worker bypass policy chia sẻ |
| **Non-bypassability** | Có alternate path tránh được guard không? | Ngăn direct origin, storage URL, legacy API bỏ kiểm tra |
| **Defense in depth** | Khi một lớp hỏng, còn gì giới hạn hậu quả? | App authz + IAM/storage policy + network isolation + audit |
| **Fail secure** | Nếu policy hoặc nguồn danh tính lỗi thì sao? | Không biến lỗi thành mở chia sẻ rộng hơn |
| **Separation of duties** | Ai được đề xuất, phê duyệt, thực thi và thu hồi quyền? | Ngăn một chủ thể tự tạo chia sẻ đặc quyền không kiểm soát |

**Ví dụ:** tách thư mục tenant A/B là một hình thức giảm sharing và isolation. Nhưng nếu cả hai worker vẫn có `root` trên cùng máy và mount cả hai thư mục, **quyền máy** chưa theo least privilege. Ngược lại, dù worker có IAM hẹp, ứng dụng vẫn có thể sai object-level authorization.

Giảm sharing là **mục tiêu thiết kế**, còn least privilege, isolation và mediation là những công cụ để giữ mục tiêu đó trên thực tế.

## 5. Ranh giới tin cậy: ai đang chia sẻ cho ai?

Xét một SaaS xử lý báo cáo tài chính có tenant A và tenant B, cùng dùng API gateway, queue, workers và object storage. Một luồng hợp lệ có thể là: A tải lên tệp A1, worker xử lý A1, API phát bản báo cáo cho A và người đã được A chia sẻ.

### Sơ đồ luồng dữ liệu

```mermaid
flowchart TD
    UA["User / Tenant A"] --> GW["Gateway: xác minh request"]
    UB["User / Tenant B"] --> GW
    GW --> API["Application API + object-level authz"]
    API --> META[("Metadata: owner, tenant, state, grants")]
    API --> J["Job service: actor + scope"]
    J --> Q["Queue: tham chiếu job"]
    Q --> W["Worker: kiểm tra scope"]
    W --> ST[("Private object storage")]
    API --> ST
    API --> GR["Grant issuer: object/action/expiry"]
    GR --> R["Người nhận được duyệt"]
    ADM["Admin plane được kiểm soát"] --> META
    ADM --> ST
```

Cần hỏi ở mỗi cạnh:

- **Dữ liệu hay quyền gì** đi qua đây? Metadata, file, token, job ID, signed URL?
- **Nguồn thông tin** là client tự khai hay phía server xác minh?
- **Ai có thể thay đổi** owner, tenant, share grant, scope của job?
- **Workload nào có quyền trực tiếp** tới storage, DB và queue?
- **Người nhận có thể tiếp tục chia sẻ** hoặc truy cập phiên bản/tài liệu khác không?
- **Sự cố ở một thành phần** có làm lộ cả hai tenant không?

Một đường không được vẽ trên sơ đồ vẫn có thể tồn tại: endpoint legacy, cron, backup, admin console, direct origin hoặc CDN. Cần kiểm kê đường thực tế chứ không chỉ dựa vào sơ đồ dự kiến.

## 6. Các chiều giới hạn một quyền chia sẻ

Một quan hệ chia sẻ có thể được mô tả bằng bộ thuộc tính:

```text
ShareGrant(
  grantor,         // ai có thẩm quyền cấp
  grantee,         // ai nhận
  resource,        // một object hoặc tập xác định
  action,          // read, comment, export, edit ...
  context,         // tenant, môi trường, điều kiện
  not_before,
  expires_at,
  delegation,      // có cho phép chia sẻ tiếp không?
  revocation,      // cách vô hiệu hóa
  audit_reference
)
```

Tùy hệ thống, không phải tất cả thông tin phải nằm trong một token; có thể là **record trong DB** được kiểm tra lại mỗi request. Điều quan trọng là **định nghĩa và thực thi được**.

### Bảy chiều giảm sharing

1. **Giảm số chủ thể:** chỉ cấp cho người cần; tránh `everyone` hoặc cả team khi không cần.
2. **Giảm số tài nguyên:** một file, một thư mục con, một bảng hoặc bản dữ liệu đã lọc.
3. **Giảm hành động:** chỉ đọc thay vì đọc/ghi/xóa/chia sẻ lại.
4. **Giảm dữ liệu bên trong:** chỉ trường/đoạn cần; loại dữ liệu cá nhân không liên quan khi có thể.
5. **Giảm thời gian:** grant có hạn, job-scoped token hoặc quyền just-in-time phù hợp.
6. **Giảm nơi có bản sao:** không nhân nội dung vào nhiều cache, email, log, backup và file tạm không cần thiết.
7. **Giảm khả năng lan truyền:** người nhận không được tự cấp tiếp quyền rộng hơn; giới hạn capability và credential.

Không phải mọi quyền đều cần hết hạn sau vài phút. Một dự án cộng tác dài hạn có thể cần grant bền hơn; vẫn phải có **owner, kiểm tra định kỳ và cơ chế thu hồi**.

### Chia sẻ nội dung khác chia sẻ quyền quản trị

Cho một người xem báo cáo không đồng nghĩa cho phép họ quản lý ACL của thư mục. Cần tách:

- `document:read` — xem nội dung.
- `document:comment` — ghi bình luận.
- `document:export` — tạo bản sao có thể tải.
- `document:share` — cấp quyền cho người khác trong giới hạn chính sách.
- `document:delete` — xóa nội dung.
- `tenant:manage-policy` — quản trị quyền cấp tenant.

Một role tên `editor` nhưng có đủ cả quyền share, delete và policy admin có thể **rộng hơn mục đích** của nhiều người dùng.

## 7. Nguyên tắc “need to share”: phân biệt cộng tác hợp lệ với mở quyền rộng

Một quyết định chia sẻ nên đi từ **nhu cầu nghiệp vụ có căn cứ**, sau đó mới chọn API hoặc cấu trúc ACL.

| Nhu cầu | Chia sẻ hợp lý | Chia sẻ cần tránh |
| --- | --- | --- |
| Kiểm toán viên đọc hóa đơn A1 trong bảy ngày | Quyền read trên A1 với người nhận và thời hạn | Quyền read all invoices của tenant A |
| Worker chuyển đổi một file | Job chỉ tham chiếu A1, quyền storage bị giới hạn | Mount toàn bộ file của mọi tenant read/write |
| Nhóm cùng chỉnh một tài liệu | Role edit của tài liệu/dự án cụ thể | Cấp quyền admin trên cả tổ chức |
| Bên thứ ba nhận kết quả đã tổng hợp | Export có lọc trường và policy rõ | Chia sẻ DB read-only chứa cả dữ liệu không liên quan |
| Dịch vụ gửi email dùng API | Credential chỉ được gọi endpoint gửi cần thiết | Chia sẻ master API key nhiều hệ thống |
| Dashboard hiển thị số liệu | View/aggregate được duyệt | Cho dashboard đọc raw data của tất cả người dùng |
| Bộ phận hỗ trợ kiểm tra lỗi | Quyền hỗ trợ giới hạn, audit, thời hạn | Tài khoản support toàn quyền thường trực |

**Không chia sẻ dữ liệu thô** khi bên nhận chỉ cần một kết quả được tính toán. Ví dụ một bộ phận cần doanh thu theo tháng có thể dùng aggregate đã được kiểm soát thay vì bản sao danh sách từng giao dịch. Tuy nhiên, dữ liệu tổng hợp đôi khi vẫn có rủi ro tái nhận diện với nhóm quá nhỏ; cần đánh giá theo tập dữ liệu và bối cảnh.

## 8. Chia sẻ dữ liệu: tránh copy và cache quá rộng

Một file được bảo vệ tốt trong DB hoặc object storage có thể bị lộ qua **bản sao**. Các bản thường bị quên:

- Thumbnail/preview tạo bởi worker.
- Tệp ZIP xuất báo cáo hoặc file CSV.
- Bộ nhớ đệm ở CDN, reverse proxy hoặc browser.
- Folder tạm trong pipeline.
- Log truy cập có signed URL hoặc ID dữ liệu nhạy cảm.
- Backup, snapshot, bản phân tích và chỉ mục tìm kiếm.
- Môi trường staging/test chép dữ liệu thật.
- Email, tin nhắn hoặc công cụ cộng tác chứa attachment.

### Rủi ro với cache theo tenant

Một cache key như `report:monthly:2026-11` có thể bị dùng cho nhiều tenant nếu thiếu phần định danh và điều kiện quyền. Cache thuộc tenant A có thể được trả cho B nếu hệ thống chỉ kiểm tra key mà không gắn quyền.

Key có thể cần gồm các thuộc tính ảnh hưởng nội dung:

```text
tenant_id
principal_or_role_scope (nếu nội dung khác theo quyền)
resource_id
query_parameters
resource_version
authorization_policy_version (khi phù hợp)
```

**Không có một mẫu key chuẩn cho mọi hệ thống.** Nếu kết quả phụ thuộc trạng thái tài liệu hoặc quyền người dùng thay đổi, cơ chế invalidation/TTL và phân vùng cache phải phản ánh điều đó. Chỉ thêm `tenant_id` chưa đủ nếu trong cùng tenant người dùng vẫn có các quyền khác nhau.

### Giảm bản sao, không chỉ tăng mã hóa

Mã hóa at rest/in transit giảm một số rủi ro, nhưng **không loại bỏ** việc người nhận có quyền giải mã và chuyển tiếp dữ liệu quá rộng. Nếu không cần bản sao ở môi trường khác, **đừng tạo nó**. Nếu cần backup hoặc bản kết xuất, hãy xác định:

- Chủ sở hữu và vùng lưu giữ.
- Quyền truy cập, nhất là công cụ vận hành và restore.
- Thời hạn, cleanup và cách xử lý khi người dùng rút quyền.
- Log/trace có thể chứa dữ liệu hoặc capability không.
- Cách kiểm thử rằng bản sao không có đường truy cập yếu hơn bản gốc.

## 9. Chia sẻ credential và service account: rủi ro lan rộng đặc quyền

Một lỗi hay gặp là dùng **một API key hoặc service account chung** cho nhiều ứng dụng/worker vì tiện cấu hình. Khi một thành phần bị chiếm, credential đó mở ra **toàn bộ quyền được cấp cho cả nhóm**.

### Ví dụ về hai thiết kế

**Thiết kế quyền rộng:**

```text
service-account: platform-worker
permissions:
  - read-write ALL buckets
  - administer ALL queues
  - manage ALL secrets
consumers:
  - report-worker
  - image-worker
  - notification-service
```

**Thiết kế thu hẹp:**

```text
report-worker identity:
  - read only approved report-input scope
  - write only private report-output scope
  - consume only report queue

image-worker identity:
  - read only approved image-input scope
  - write only thumbnail-output scope

notification-service identity:
  - send notifications via bounded API
  - no direct read access to report storage
```

Đây là **mô hình chính sách**, không phải cú pháp của một cloud provider. Quyền hiệu lực còn phụ thuộc policy thực tế, resource policy, assumable roles, network, runtime và các loại credential khác.

### Nguyên tắc thiết kế credential

- Tránh dùng chung credential giữa workload có nhiệm vụ hoặc mức tin cậy khác nhau.
- Cấp quyền theo **resource/action** thực sự cần, không theo CIDR hoặc prefix quá rộng chỉ vì tiện.
- Cấp token có **audience, scope và expiry** phù hợp; kiểm tra chính xác ở bên nhận.
- Không đưa raw secret vào source code, image, log, URL hoặc shared volume.
- Có chiến lược rotation/revocation và giải quyết quyền của job đang chạy.
- Khi workload bị chiếm, đánh giá nó có thể **mạo danh dịch vụ khác** bằng credential đã được chia sẻ không.

**Tách tên service account mà policy đều là admin toàn hệ thống chưa đạt minimized sharing.** Cần xem **quyền hiệu lực**, không chỉ số lượng identity.

## 10. Chia sẻ state và cơ chế dùng chung: giảm ảnh hưởng qua ranh giới

Không chỉ dữ liệu và credential mới cần giới hạn. State chung như `currentTenant` hoặc `lastAllow` có thể dẫn đến lẫn quyền giữa các request, nhất là khi xử lý bất đồng bộ.

### Các cơ chế cần phân tích

| Cơ chế chung | Ví dụ sai | Biện pháp |
| --- | --- | --- |
| Mutable global context | Request B đọc `currentUser` của A | Request/job-scoped verified context |
| Shared authorization cache | `lastAllow[user]` dùng cho mọi object | Key đầy đủ phạm vi hoặc đánh giá lại |
| Temp folder dùng chung | Các job dùng `output.pdf` giống nhau | Workspace riêng, tên file an toàn, cleanup |
| Queue chung | Worker lấy event không có tenant/scope đáng tin | Job store có thẩm quyền, role hẹp, quota |
| Shared memory | Process đọc/ghi state của chủ thể khác | Isolation theo process/namespace, ACL phù hợp |
| Database connection | Service dùng tài khoản DBA cho mọi query | DB role theo nhiệm vụ, app authz và RLS khi phù hợp |
| Admin API chung | Mọi đội có thể đổi policy toàn bộ hệ thống | Tách quyền, phê duyệt và ghi audit |
| Log chung | Nhân viên nhiều nhóm xem credential hoặc dữ liệu | Redaction, phân vùng quyền và retention |

Một cơ chế dùng chung không nhất thiết phải bỏ hoàn toàn. **File service tập trung** có thể giúp áp dụng chính sách nhất quán hơn so với nhiều service tự chia sẻ filesystem. Nhưng file service lúc ấy là **điểm chung nhạy cảm**, phải được bảo vệ bằng interface, quyền máy, chống bypass, availability và giám sát.

### Đừng nhầm private subnet với tenant isolation

Hai worker ở private subnet nhưng cùng mount một volume với UID giống nhau có thể vẫn đọc/ghi file của nhau. Network isolation giảm kết nối, nhưng không kiểm soát local filesystem. Tương tự, một database dùng row-level security vẫn có thể bị lộ qua export worker dùng DB role bypass RLS. Cần xem **các đường thực** và **danh tính thực**.

## 11. Chia sẻ có scope: ví dụ thiết kế quyền đọc tài liệu

Giả sử người dùng A muốn cho B đọc tài liệu D trong 24 giờ. Hệ thống cần kiểm tra:

1. A là principal được xác minh, có quyền `document:share` trên D.
2. D thuộc tài nguyên được quản lý; metadata owner/tenant/state đến từ nguồn server có thẩm quyền.
3. B là người nhận phù hợp chính sách chia sẻ liên tenant (nếu được phép).
4. Grant chỉ cho `document:read`, không tự kèm `export`, `edit` hoặc `reshare`.
5. Grant có thời hạn và cách thu hồi rõ ràng.
6. Mọi đường đọc — API chính, preview, tải bản dẫn xuất — thực thi cùng quyền hoặc chính sách tương đương.
7. Log và audit ghi metadata thao tác cần thiết nhưng không lộ credential/capability.

### Sơ đồ cấp và sử dụng grant

```mermaid
sequenceDiagram
    actor A as Chủ tài liệu A
    actor B as Người nhận B
    participant API as Document API
    participant AUTH as Authorizer
    participant DB as Metadata + grant store
    participant S as Private storage
    A->>API: Share D cho B (read, expiry)
    API->>DB: Load authoritative metadata D
    DB-->>API: owner, tenant, state, version
    API->>AUTH: Can A share D to B?
    AUTH-->>API: ALLOW / DENY / ERROR
    alt ALLOW và scope hợp lệ
        API->>DB: Persist scoped grant
        API-->>A: Grant reference (không phải quyền admin)
    else DENY hoặc ERROR
        API-->>A: Không tạo grant
    end
    B->>API: Download D
    API->>DB: Load D + active grant for B
    API->>AUTH: Can B read D now?
    AUTH-->>API: ALLOW / DENY / ERROR
    alt ALLOW và trạng thái hợp lệ
        API->>S: Read authorized version D
        S-->>API: Content D
        API-->>B: Content D
    else DENY hoặc ERROR
        API-->>B: Không trả nội dung
    end
```

Sơ đồ mô tả **một phương án dùng grant lưu ở DB**. Một hệ thống khác có thể dùng capability có chữ ký, nhưng cần kiểm chứng **nguồn phát, scope, người giữ, expiry, revocation và bảo vệ khi bị chuyển tiếp**. Không suy ra chữ ký hợp lệ là quyền vô hạn.

## 12. Ví dụ Python: tách yêu cầu chia sẻ khỏi khả năng truy cập storage

Đoạn dưới đây là **mã giả theo phong cách Python**; các repository, ngoại lệ và mô hình danh tính phải được triển khai trong hệ thống thực. Mục đích là trình bày thứ tự **xác minh → kiểm tra quyền → cấp grant có scope**.

### Phản ví dụ: mở quyền chia sẻ theo folder

```python
# PHẢN VÍ DỤ — KHÔNG dùng trong production.
def share_unsafe(request, storage):
    # Client tự khai path và người nhận; không có kiểm tra quyền share.
    folder = request.json["folder"]
    recipient = request.json["recipient"]
    storage.grant_full_access(folder, recipient)  # Read/write/delete cả folder.
    return {"shared": True}
```

Vấn đề không chỉ là method có tên `grant_full_access`. Controller tin đường dẫn từ client, không xác minh quyền cấp, và cấp một tập hành động lớn hơn nhu cầu. Một thay đổi trong cấu trúc folder có thể mở dữ liệu của nhiều tenant.

### Hợp đồng grant tối thiểu

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Protocol


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    id: str
    tenant_id: str


@dataclass(frozen=True)
class DocumentMetadata:
    id: str
    tenant_id: str
    owner_id: str
    state: str
    version: int


@dataclass(frozen=True)
class ShareRequest:
    recipient_id: str
    expires_at: datetime
    allow_reshare: bool = False


class Authorizer(Protocol):
    def evaluate(self, actor, action, resource, recipient) -> Decision:
        ...


class GrantRepository(Protocol):
    def create_scoped_grant(
        self, actor_id, recipient_id, document_id,
        action, expires_at, allow_reshare
    ) -> str:
        ...
```

`VerifiedPrincipal` chỉ mang ý nghĩa “đã xác minh” nếu **được tạo tại ranh giới xác thực đáng tin**. Trong Python, một dataclass không tự ngăn mã cùng process giả tạo đối tượng. `GrantRepository` phải bảo vệ quyền ghi, trạng thái và transaction thực tế; không được chỉ tin type hint.

### Use case tạo grant

```python
from datetime import timedelta


def share_document(
    actor, document_id, share_request, documents,
    authorizer, grants, now
):
    if actor is None:
        raise Unauthorized()
    if not share_request.recipient_id:
        raise InvalidShareRequest()
    if share_request.expires_at.tzinfo is None:
        raise InvalidShareRequest()

    max_expiry = now + timedelta(hours=24)
    if not (now < share_request.expires_at <= max_expiry):
        raise InvalidShareRequest()

    document = documents.get_authoritative(document_id)
    if document is None:
        raise NotFoundOrForbidden()
    if document.state != "AVAILABLE":
        raise DocumentUnavailable()

    try:
        decision = authorizer.evaluate(
            actor, "document:share", document,
            share_request.recipient_id
        )
    except AuthorizationUnavailable:
        raise SecurityDependencyUnavailable()

    # Chỉ ALLOW tường minh mới cho phép tạo grant.
    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise SecurityDependencyUnavailable()

    if share_request.allow_reshare:
        # Ví dụ chính sách sản phẩm mặc định cấm chia sẻ tiếp.
        raise InvalidShareRequest()

    return grants.create_scoped_grant(
        actor_id=actor.id,
        recipient_id=share_request.recipient_id,
        document_id=document.id,
        action="document:read",
        expires_at=share_request.expires_at,
        allow_reshare=False,
    )
```

**Điều mã minh họa:** cấp quyền nhỏ, có danh tính, tài nguyên từ nguồn server, thời hạn, action riêng, fail secure và không cấp quyền chia sẻ tiếp ngầm.

**Điều mã chưa giải quyết:** xác minh `now` từ clock đáng tin, bảo đảm cập nhật grant nguyên tử với thay đổi owner/quyền, semantics thu hồi trong hệ phân tán, danh tính người nhận, ngoại lệ không mong đợi, rate limiting, audit, consistency khi read, đường preview/export và quyền máy của storage. Những điều này cần thiết kế/kiểm thử tùy mức nhạy cảm.

### Đọc bằng grant đã được xác minh

```python
# Pseudocode; không phải hàm hoàn chỉnh.
def read_shared_document(recipient, document_id, documents,
                         grants, authorizer, storage, now):
    if recipient is None:
        raise Unauthorized()

    doc = documents.get_authoritative(document_id)
    if doc is None:
        raise NotFoundOrForbidden()

    grant = grants.get_active_grant(
        recipient_id=recipient.id,
        document_id=doc.id,
        action="document:read",
        at_time=now,
    )
    if grant is None or grant.revoked:
        raise NotFoundOrForbidden()

    # Quyền không chỉ dựa vào tồn tại grant; kiểm tra thêm
    # trạng thái tài nguyên và các điều kiện policy còn hiệu lực.
    decision = authorizer.evaluate(
        recipient, "document:read", doc, grant
    )
    if decision is not Decision.ALLOW or doc.state != "AVAILABLE":
        raise NotFoundOrForbidden()

    # Storage key và scope phải lấy từ backend đáng tin,
    # có chính sách chống check/use inconsistency.
    return storage.read_scoped(doc.id, doc.version)
```

Không phải ứng dụng nào cũng phải kiểm tra lại `Authorizer` ở đúng mọi bước; nếu sử dụng capability đã được ủy quyền, có thể kiểm chứng capability tại nơi sử dụng. Nhưng **mỗi lần truy cập nhạy cảm cần có bằng chứng quyền hợp lệ theo hợp đồng**, không được dùng dữ liệu người dùng tự khai.

## 13. Thu hồi, hết hạn và chia sẻ có thời gian

Một quyền được cấp hôm nay có thể không còn phù hợp ngày mai. Hệ thống cần định nghĩa **vòng đời**:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: kiểm tra quyền + tạo grant
    REQUESTED --> REJECTED: từ chối hoặc không hợp lệ
    ACTIVE --> REVOKED: chủ thể có quyền thu hồi
    ACTIVE --> EXPIRED: hết hạn theo chính sách
    ACTIVE --> SUSPENDED: điều kiện tạm ngưng
    SUSPENDED --> ACTIVE: phê duyệt lại trong giới hạn
    SUSPENDED --> REVOKED: thu hồi
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

Một hệ thống thực có thể không có mọi trạng thái trên; chúng chỉ minh họa các chuyển đổi **có điều kiện**.

### Những câu hỏi phải trả lời

- Ai được thu hồi: người cấp, owner, admin tenant hay policy engine?
- Sau khi thu hồi, một request đang tải dở hoặc file descriptor đã mở được xử lý thế nào?
- Nếu đã phát **signed URL bearer** còn hiệu lực, có thể thu hồi trước expiry không? Nếu không, thời hạn chấp nhận rủi ro là bao nhiêu?
- Người nhận đã **tải một bản sao** về máy thì hệ thống có thể làm gì với bản sao đó? Thu hồi quyền truy cập dịch vụ **không mặc định xóa bản sao bên ngoài**.
- Cache hoặc replica cập nhật quyền với độ trễ nào?
- Backup, thumbnail và exported artifact có tuân quy tắc vòng đời riêng không?
- Nếu policy service tạm thời lỗi, có quay lại chế độ “mọi người trong nhóm đều được xem” không?

**Giới hạn rất quan trọng:** minimized sharing là **giới hạn việc cấp và duy trì khả năng truy cập trong hệ thống**; không hứa rằng dữ liệu một người đã xem/chép sẽ biến mất chỉ bằng thao tác revoke. Vì thế nên **giảm dữ liệu được chia sẻ ngay từ đầu**.

## 14. Khi nào nên chia sẻ và khi nào nên tách?

Một quyết định kiến trúc cần xét **chi phí và rủi ro**, không chỉ áp một nguyên tắc tuyệt đối.

### Các lựa chọn thường gặp

| Lựa chọn | Lợi ích | Điểm cần kiểm tra |
| --- | --- | --- |
| Dùng một file service chung có guard | Dễ duy trì chính sách, giảm duplicate logic | Điểm chung có quyền rộng và cần chống bypass |
| Mỗi tenant có vùng lưu riêng | Giới hạn phạm vi sự cố | Chi phí vận hành, IAM/backup/restore và migration |
| Một DB có RLS theo tenant | Tối ưu nguồn lực, policy ở DB | DB role, query bypass RLS, admin và export |
| Mỗi workload có service account riêng | Giảm privilege sharing | Mapping quyền, rotation và cấu hình triển khai |
| Shared cache có partition/scope | Hiệu suất | Cache key, eviction, invalidation, dữ liệu nhạy cảm |
| Capability tạm thời | Dễ cộng tác, có thể giới hạn object/action/expiry | Bearer link bị chuyển tiếp, revocation semantics |
| API tổng hợp thay vì chia sẻ DB | Giảm dữ liệu thô lộ ra | API vẫn cần authz và chống inference |
| Shared queue có job scope | Giảm hạ tầng trùng lặp | Worker isolation, quota, event provenance và cross-tenant tests |

**Quy tắc thực hành:** khi tài sản nhạy cảm và các chủ thể không cần tin nhau, **ưu tiên ranh giới chia sẻ hẹp và quyền máy hẹp**. Khi buộc phải dùng chung, định nghĩa interface bảo vệ invariant, log phù hợp và kiểm thử liên tục.

### Công thức định tính về phạm vi ảnh hưởng

Không có một công thức duy nhất để định lượng rủi ro, nhưng review có thể xem:

```text
Phạm vi ảnh hưởng nếu một actor/workload bị chiếm
  ~ tài sản mà actor kết nối được
  × hành động nó có quyền thực hiện
  × thời gian quyền có hiệu lực
  × khả năng chuyển tiếp/tạo bản sao
```

Đây là **mô hình suy nghĩ**, không phải phép tính xác suất hay sản phẩm số học chính xác. Nó giúp phát hiện rằng giảm chỉ một chiều (ví dụ giảm thời gian token còn quyền vẫn toàn bucket) chưa chắc đáp ứng mức rủi ro mong muốn.

## 15. Minimized sharing và zero trust

**Zero trust** không có nghĩa “không tin ai”, mà là không coi vị trí mạng hoặc một lần xác thực trước đó là đủ để bỏ qua kiểm tra hiện tại. Minimized sharing hỗ trợ tư duy đó bằng cách thu hẹp **những gì một người/dịch vụ có thể truy cập sau khi xác thực**.

Một workload có mTLS hợp lệ vẫn cần được phép gọi đúng action và tài nguyên; một user thuộc tenant A vẫn phải được kiểm tra quyền trên tài liệu B. Các kiểm soát phối hợp:

- **Identity:** xác minh subject/workload theo đúng issuer/audience/expiry.
- **Authorization:** kiểm tra action–resource–tenant–context tại điểm sử dụng.
- **Scoped storage/IAM:** giới hạn quyền thực của process nếu logic phía trên bị lỗi.
- **Network isolation:** giảm đường kết nối ngoài nhiệm vụ.
- **Quota/rate limit:** ngăn một bên chiếm tài nguyên chung.
- **Audit và phát hiện:** nhận diện chia sẻ bất thường, grant sống quá lâu hoặc lạm dụng quyền.
- **Revocation:** vô hiệu hóa grant theo hợp đồng hiệu lực có thể thực thi.

Một token được xác thực không phải giấy phép “chia sẻ tất cả”. Một service nội bộ được nhận diện cũng không phải lý do cấp quyền quản trị mặc định.

## 16. Threat modeling cho các quan hệ chia sẻ

### Cách đặt câu hỏi

Xét một mối đe dọa: **Nếu người nhận hoặc một service liên quan bị chiếm, kẻ tấn công còn lấy được gì ngoài tài sản vốn cần chia sẻ?**

| Kịch bản | Nguyên nhân | Tài sản/hậu quả | Hướng kiểm soát |
| --- | --- | --- | --- |
| Người nhận được cấp quyền cả folder thay vì file | Resource scope quá rộng | Đọc dữ liệu không liên quan | Grant theo object, action cụ thể |
| Link public không có expiry | Vòng đời không giới hạn | Link tiếp tục lưu truyền | Short-lived scoped link, revocation nếu có |
| Cache key thiếu tenant/action | Shared state sai scope | Trả dữ liệu tenant khác | Partition và invalidation theo quyền |
| Worker dùng admin token chung | Privilege sharing | Chiếm một worker đọc nhiều tài sản | IAM riêng theo workload, giới hạn storage |
| Job từ queue chứa `approved=true` | Tin payload chưa có thẩm quyền | Confused deputy đọc file ngoài job | Job store có scope, worker kiểm chứng |
| Shared temp directory | Namespace file chung, quyền rộng | Thay/đọc file job khác | Workspace riêng, quyền OS và cleanup |
| Backup dễ truy cập hơn bản gốc | Bản sao không có policy tương ứng | Lộ dữ liệu qua đường phụ | Backup IAM/ACL, audit và retention |
| Network cho phép mọi service nói chuyện | Không giảm lateral movement | Process bị chiếm gọi admin/DB | Segment ingress/egress đúng nhu cầu |
| Tenant admin được quyền toàn tổ chức | Delegation vượt phạm vi | Cross-tenant role grant | Giới hạn quản trị và separation of duties |
| Chỉ kiểm tra auth ở REST | Preview/export/direct URL bỏ guard | Lộ tài liệu dù API chính từ chối | Non-bypassability tests trên mọi đường |
| Grant bị thu hồi nhưng cache còn ALLOW | Policy lifecycle không rõ | Tiếp tục truy cập sau khi rút quyền | Định nghĩa consistency, TTL, test revocation |
| Logging URL có bearer capability | Chia sẻ qua observability | Người xem log dùng link tải | Redaction và hạn chế quyền đọc log |
| Dữ liệu aggregate cho nhóm rất nhỏ | Chia sẻ nhiều hơn dự kiến qua inference | Suy ra thông tin cá nhân | Data minimization và kiểm soát inference |

### Phân biệt lộ dữ liệu và mất toàn vẹn

Chia sẻ vượt mức không chỉ khiến file bị **đọc**, mà còn có thể bị **sửa, xóa, ghi đè hoặc chặn truy cập**. Cần ghi riêng trong threat model:

- **Confidentiality:** ai nhận được nội dung?
- **Integrity:** ai có thể thay đổi nội dung/quyền/trạng thái?
- **Availability:** ai có thể sử dụng hết tài nguyên hoặc khóa công việc người khác?
- **Accountability:** audit có phân biệt người dùng hay nhiều bên cùng một credential?

## 17. Kiểm thử minimized sharing: dương và âm

### 17.1. Phạm vi kiểm thử

Dùng dữ liệu giả cho ít nhất hai tenant và nhiều loại người dùng:

- `A_owner` có tài liệu `A1`.
- `A_viewer` có quyền đọc A1, không có quyền sửa/xóa.
- `B_user` thuộc tenant B, không có quyền trên A1.
- `Auditor_C` được A chia sẻ **chỉ A1, read-only, thời hạn 24 giờ**.
- `Report_worker` chỉ được đọc tài nguyên trong job đã duyệt.
- Một tài liệu `A2` chưa được phép chia sẻ hoặc ở trạng thái chưa phát hành.

### 17.2. Ma trận kiểm thử mẫu

| ID | Nguồn/hành động | Kết quả kỳ vọng | Bằng chứng cần thu |
| --- | --- | --- | --- |
| S01 | Owner A đọc A1 | Thành công | Đúng bytes của A1 |
| S02 | B_user đọc A1 khi không có grant | Từ chối | Không bytes/URL A1 |
| S03 | Auditor_C đọc A1 khi grant còn hiệu lực | Thành công trong phạm vi | API + grant record |
| S04 | Auditor_C sửa hoặc xóa A1 | Từ chối | Nội dung và metadata không đổi |
| S05 | Auditor_C đọc A2 cùng folder | Từ chối | Không nhận bytes A2 |
| S06 | Auditor_C cố chia sẻ tiếp A1 | Từ chối nếu policy cấm | Không có grant mới |
| S07 | Auditor_C dùng grant hết hạn | Từ chối | Thời gian và grant state |
| S08 | Owner thu hồi grant rồi C đọc lại | Theo hợp đồng revocation | API + cache/storage |
| S09 | PDP lỗi khi A xin cấp grant | Không tạo grant | DB + audit + response |
| S10 | API lỗi sau tạo link nhưng trước trả response | Không phát capability trái quyền | Link issuer + access logs |
| S11 | Worker nhận job chứa file tenant khác | Không đọc/ghi ngoài scope | Job DB + artifact |
| S12 | Cache có kết quả A1 rồi thử A2 | Không dùng lại ALLOW sai object | Cache keys + policy |
| S13 | Direct storage/preview/export bypass API | Kiểm soát tương đương hoặc từ chối | Kết quả route + storage logs |
| S14 | Worker chỉ có identity dành cho báo cáo | IAM từ chối tài nguyên ngoài nhiệm vụ | IAM/storage test |
| S15 | Một tenant gửi quá nhiều job | Không chiếm vô hạn tài nguyên chung | Quota/metrics + queue |
| S16 | Log/backup lưu bản A1 | Không lộ token hoặc dữ liệu qua quyền rộng | Redaction và access audit |

Một test `403` đơn lẻ **chưa đủ**: worker có thể đã xuất dữ liệu vào artifact, API có thể đã tạo URL ký hoặc cache có thể đã lưu nội dung. Cần đối chiếu **side effects** tại DB, queue, storage, URL, cache và hệ thống quan sát.

### 17.3. Given–When–Then cho chia sẻ tài liệu

```text
Given: User A là owner của A1.
And: Auditor C chỉ có quyền đọc A1 đến thời điểm T.
When: C đọc A1 trước T.
Then: C nhận đúng A1 qua đường được phép.

Given: C không có quyền đối với A2 cùng folder.
When: C cố đọc A2, dù biết object ID.
Then: Không phát bytes, signed URL hoặc preview A2.

Given: Quyền C với A1 đã hết hạn hoặc bị thu hồi theo chính sách.
When: C đọc lại A1 qua REST, export hoặc đường phụ.
Then: Kết quả tuân hợp đồng revocation và không mở rộng quyền.

Given: Authorizer không trả được kết quả đáng tin.
When: A tạo share grant mới.
Then: Không có grant được cấp mặc định.
```

### 17.4. Ví dụ pseudocode test

```python
# Pseudocode; helper/fixture phải được triển khai trong dự án.
def test_share_grant_does_not_expose_neighbor_document(
    api, owner_a, auditor_c, document_a1, document_a2, storage
):
    grant = api.share(
        owner_a, document_a1.id,
        recipient=auditor_c, action="read", ttl_hours=24
    )
    assert grant.scope == {document_a1.id}

    response = api.download(auditor_c, document_a2.id)
    assert response.is_denied()
    assert not response.contains_bytes(document_a2.content)
    assert not storage.has_authorized_read(auditor_c, document_a2.id)


def test_read_only_grant_cannot_modify(
    api, auditor_c, document_a1, repository
):
    before = repository.version_of(document_a1.id)
    response = api.delete(auditor_c, document_a1.id)
    assert response.is_denied()
    assert repository.version_of(document_a1.id) == before


def test_policy_timeout_cannot_create_grant(
    api, owner_a, auditor_c, document_a1, policy, grant_store
):
    policy.simulate_timeout()
    response = api.share(
        owner_a, document_a1.id, recipient=auditor_c,
        action="read", ttl_hours=24
    )
    assert response.is_denied_or_unavailable()
    assert not grant_store.has_new_active_grant(
        owner_a, auditor_c, document_a1.id
    )
```

Các đoạn test là **minh họa**, không thể chạy nguyên trạng. Trong test thật, cần xác minh cả quyền IAM, policy, behavior của signed URL, các đường export/preview và tình huống grant bị thu hồi khi job đang chạy.

## 18. Lộ trình áp dụng nguyên tắc trong review kiến trúc

Có thể dùng trình tự tám bước để giảm chia sẻ mà vẫn phục vụ nghiệp vụ:

1. **Liệt kê tài sản và các đường chia sẻ.** Không chỉ UI; bao gồm DB, file, cache, queue, backup, log, admin và credential.
2. **Xác định chủ thể và trust boundary.** Tenant, user, workload, operator và nhà cung cấp ngoài có mức tin cậy khác nhau.
3. **Chứng minh nhu cầu.** Ai cần quyền nào để làm tác vụ gì? Có cách chia sẻ ít dữ liệu hơn không?
4. **Thu hẹp grant.** Giới hạn resource, action, chủ thể, thời gian, context, khả năng ủy thác tiếp.
5. **Thiết kế điểm enforcement.** API và worker phải kiểm tra quyền; DB/storage/IAM/network giảm đặc quyền thực tế.
6. **Định nghĩa vòng đời và lỗi.** Tạo, sử dụng, gia hạn, thu hồi, hết hạn, cleanup, fallback và revocation semantics.
7. **Kiểm thử dương/âm và đường vòng.** Chứng minh hợp tác hợp lệ vẫn hoạt động; đường vượt phạm vi bị từ chối mà không có side effect.
8. **Ghi nhận ngoại lệ và rủi ro còn lại.** Khi vẫn cần dùng chung service/bucket/credential vì lý do vận hành, có owner, phê duyệt và trigger review.

### Mẫu ma trận quyết định chia sẻ

| Tài sản | Chủ thể nhận | Mục đích | Action/resource scope | Thời hạn | Cơ chế | Điều kiện nghiệm thu |
| --- | --- | --- | --- | --- | --- | --- |
| Hóa đơn A1 | Auditor C | Kiểm toán | `read` trên A1 | 24 giờ | Record grant + API authz | C đọc A1, không đọc A2, không xóa A1 |
| Input job A1 | Report worker | Tạo báo cáo | Read A1 trong job J1 | Theo vòng đời job | Job scope + IAM | Không đọc B1 hoặc job J2 |
| Dữ liệu tổng hợp | Dashboard | Hiển thị KPI | Aggregate đã duyệt | Theo dịch vụ | API aggregate | Không trả raw sensitive rows |
| Key ký grant | Signer | Ký capability | Ký đúng loại grant/TTL | Theo policy key | KMS + bounded API | Không trả raw key/không ký payload tùy ý |
| Admin config | Operator được duyệt | Khắc phục sự cố | Chỉ cấu hình vùng được giao | Theo phiên làm việc | JIT privilege + audit | Không đổi policy tenant khác |

Đối với tài sản chưa có câu trả lời về chủ thể, thời hạn hoặc người phê duyệt, **không nên đánh dấu đã review xong**.

## 19. Bài thực hành: giảm chia sẻ trong SaaS xử lý tài liệu

**Bối cảnh:** Một ứng dụng xử lý tài liệu đa tenant gồm API, database, shared object storage, Redis cache, worker và dashboard. Tất cả worker dùng một credential có quyền đọc/ghi toàn bộ bucket. Redis cache key chỉ theo `documentId`; thư mục export dùng chung và file output có tên do client gửi. Người dùng có quyền xem một tài liệu được cấp link tải không giới hạn thời gian; nhóm vận hành dùng tài khoản admin chung để hỗ trợ khách hàng. Môi trường staging còn giữ bản sao dữ liệu thật.

### Nhiệm vụ

1. **Liệt kê ít nhất mười quan hệ chia sẻ**: giữa user/tenant, API–storage, worker–storage, cache, folder export, operator, staging, backup và signed URL.
2. **Vẽ trust boundaries** và phân biệt **chia sẻ có chủ đích** với **chia sẻ ngầm do triển khai**.
3. **Đề xuất năm quyết định giảm sharing**: credential theo workload, job scope, cache partition, export artifact riêng, link có hạn, môi trường test không dùng raw data.
4. **Giữ cộng tác hợp lệ:** thiết kế cơ chế cho một user chia sẻ **chỉ một tài liệu** cho bên ngoài trong ba ngày với quyền read-only.
5. **Viết ma trận grant** gồm principal, action, resource, context, thời hạn và owner.
6. **Thiết kế tối thiểu tám test âm:** cross-tenant read, share rộng, sửa/xóa qua read grant, expired/revoked link, job giả, cache lẫn tenant, worker IAM vượt scope, signed URL sai action.
7. **Phân tích rủi ro còn lại** nếu buộc dùng chung DB hoặc file service; chỉ rõ điểm enforcement và quyền hạ tầng.
8. **Lập kế hoạch rollback an toàn** khi thay đổi IAM/cache khiến một workflow hợp lệ gặp lỗi, tránh giải pháp tạm là mở lại toàn bucket hoặc bỏ authz.

### Gợi ý lời giải

- Tách machine identity cho API, worker và các job có mức tin cậy khác; hạ quyền đọc/ghi đến resource cần thiết.
- Không dùng tên file do client đưa làm đường dẫn lưu được tin. Metadata phía server xác định storage key, owner và tenant.
- Cache phải gắn đủ thuộc tính ảnh hưởng nội dung/quyền; có TTL và invalidation.
- Grant bên ngoài giới hạn một object, một recipient, action read và ba ngày; không tự cấp reshare hoặc delete.
- Export artifact phải private, gắn chủ sở hữu, chỉ có link tải sau khi phân quyền; cleanup theo vòng đời.
- Đối với staging, ưu tiên dữ liệu tổng hợp/giả lập hoặc dữ liệu đã giảm nhạy cảm theo chính sách thay vì bản sao raw production.
- Dùng test kiểm tra **bytes, queue, DB, artifact, IAM và signed URL**, không chỉ mã phản hồi.
- Nếu một thay đổi chặn đường hợp lệ, khắc phục bằng xác định dependency thiếu và mở **rule tối thiểu có căn cứ**, không bật allow-all.

## 20. Những hiểu lầm thường gặp

**“Minimized sharing nghĩa là không cho phép ai chia sẻ.”** Sai. Nguyên tắc hướng tới **chia sẻ có chủ đích**, không phá nhiệm vụ cộng tác được ủy quyền.

**“Đã dùng HTTPS/TLS thì chia sẻ an toàn.”** TLS bảo vệ kênh và xác thực endpoint theo ngữ cảnh, không chứng minh người nhận có quyền trên nội dung.

**“Đã có RBAC nên không cần kiểm tra theo object.”** Sai khi tài nguyên nhạy cảm theo tenant, chủ sở hữu, trạng thái hoặc quan hệ. Vai trò có thể chỉ là một phần của quyết định.

**“Đặt bucket private là đủ.”** Bucket private vẫn có thể bị đọc bởi service account toàn quyền hoặc xuất qua API không có authz.

**“Có data encryption là có data minimization.”** Mã hóa giúp bảo vệ dữ liệu ở một số trạng thái, nhưng không giảm số người hoặc dịch vụ được cấp quyền giải mã/đọc.

**“Service chung chắc chắn kém an toàn hơn nhiều microservice.”** Không nhất thiết. Quan trọng là ranh giới, quyền thực tế, sự phụ thuộc chung và khả năng kiểm chứng. Một microservice dùng chung admin key có thể vẫn có blast radius lớn.

**“Thu hồi link sẽ xóa mọi bản sao người nhận đã tải.”** Không. Việc thu hồi thường giới hạn **truy cập trong hệ thống sau đó**, không tự xóa nội dung đã bị sao chép ra ngoài.

**“Chỉ cần unit test canShare trả false.”** Không đủ. Cần chứng minh tất cả đường read/export/preview/worker thực thi quyết định và không sinh side effect trái quyền.

## 21. Checklist minimized sharing trước triển khai

- [ ] Đã liệt kê đầy đủ dữ liệu, state, credential, API, cache, filesystem, network, backup và quyền vận hành được chia sẻ.
- [ ] Mỗi quan hệ chia sẻ có người nhận, mục đích, resource, action, thời hạn và người chịu trách nhiệm.
- [ ] Phân biệt cộng tác được phép với đường chia sẻ ngầm do deployment hoặc cấu hình hạ tầng.
- [ ] Không cấp quyền `everyone`, `all users`, `all resources` hoặc `admin` nếu không có nhu cầu được đánh giá.
- [ ] Chỉ cấp hành động đúng nhiệm vụ: read khác export, share, delete và manage-policy.
- [ ] Quyền theo object/tenant/owner/state được kiểm tra bằng dữ liệu có thẩm quyền, không tin client tự khai.
- [ ] Dữ liệu không cần thiết được loại bỏ trước khi chia sẻ; không tự tạo bản sao toàn bộ dataset khi chỉ cần aggregate.
- [ ] Grant, capability và signed URL có scope, issuer/recipient, action, expiry và revocation semantics phù hợp.
- [ ] Người nhận không tự động có quyền reshare hoặc cấp quyền vượt thẩm quyền của người cấp.
- [ ] Không dùng chung credential quyền rộng giữa workload/tenant có nhiệm vụ khác nhau khi có thể tách.
- [ ] IAM, DB role, ACL, UID/GID và network policy phản ánh quyền hiệu lực, không chỉ interface đặt tên “scoped”.
- [ ] Shared filesystem, temp/cache/job namespace được phân tách hoặc có guard phù hợp; không dùng global mutable security context.
- [ ] Queue/worker dựa vào job store/metadata có thẩm quyền, không tin `approved=true` và arbitrary path trong event.
- [ ] Preview, export, backup, CDN, log, staging và bản sao có kiểm soát không yếu hơn bản gốc trong phạm vi phù hợp.
- [ ] Khi policy/identity/storage lỗi, không tự mở quyền hoặc tạo capability/side effect trái phép.
- [ ] Có test dương cho chia sẻ hợp lệ và test âm cho cross-user/tenant, quyền vượt action, expiry, revoke, bypass và race.
- [ ] Bằng chứng kiểm thử gồm quyền hạ tầng, bytes, DB, queue, artifact, cache và URL khi liên quan, không chỉ status code.
- [ ] Có quota/rate limit và phân vùng tài nguyên chung để một bên không chiếm tài nguyên của tất cả.
- [ ] Ngoại lệ chia sẻ rộng có owner, thời hạn, lý do, giám sát và kế hoạch thu hẹp.
- [ ] Thay đổi tính năng, tenant model, IAM, worker, storage provider hoặc dữ liệu sẽ kích hoạt review lại ma trận chia sẻ.

## Kết luận

**Minimized sharing** là nguyên tắc thiết kế nhằm **giới hạn những gì được chia sẻ, với ai, cho mục đích gì, bằng quyền nào và trong bao lâu**. Nó không ngăn cộng tác hợp lệ; ngược lại, giúp làm rõ các quan hệ chia sẻ để giảm nguy cơ rò rỉ dữ liệu, truy cập chéo tenant, lạm dụng credential và lan rộng ảnh hưởng khi một thành phần bị chiếm. Thiết kế tốt kết hợp **giảm dữ liệu và bản sao không cần thiết, grant hẹp, identity và scope rõ, vòng đời/thu hồi, kiểm soát mọi đường truy cập và quyền hạ tầng tối thiểu**. Cùng với **least privilege, least common mechanism, isolation, secure defaults, fail secure, complete mediation và defense in depth**, minimized sharing giúp bảo vệ ranh giới tin cậy và đánh giá quyết định kiến trúc có căn cứ trước khi triển khai.
