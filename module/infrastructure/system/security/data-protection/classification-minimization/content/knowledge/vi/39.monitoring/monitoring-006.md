# Public sharing alert — Giám sát và cảnh báo khi dữ liệu bị chia sẻ công khai ngoài phạm vi cho phép

## 1. Public sharing alert là gì?

**Public sharing alert** là khả năng **phát hiện, đánh giá mức độ rủi ro, thông báo và điều phối xử lý** khi một tài sản dữ liệu có thể được truy cập bởi **những người hoặc hệ thống ngoài phạm vi đã được phê duyệt**, đặc biệt qua Internet, liên kết “anyone with the link”, public repository, object storage, dashboard hoặc ứng dụng SaaS. Hệ thống không chỉ kiểm tra một cờ `public=true` mà cần hiểu **quyền truy cập hiệu lực**, nguồn gốc dữ liệu, classification, mục đích chia sẻ, recipient và những bản sao đã được phát tán.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, đây là một năng lực giám sát toàn bộ vòng đời: kiểm kê và gắn nhãn nhạy cảm → xác định người nhận và mục đích → áp masking/giảm dữ liệu → thiết lập quyền chia sẻ → phát hiện sai lệch → thu hồi quyền hoặc giảm phạm vi → điều tra bản sao, retention và xóa. Cảnh báo có chất lượng giúp **ngăn thông tin không cần thiết bị đưa ra công khai**, nhưng không thay thế security controls như least privilege, private-by-default, network boundaries, DLP, encryption hay audit.

Ví dụ: bộ phận hỗ trợ tạo một file CSV để xử lý một ticket, rồi tải lên thư mục chia sẻ để đồng nghiệp kiểm tra. Nếu thư mục có quyền `anyone_with_link: viewer`, file có thể được đọc ngoài tổ chức dù URL không xuất hiện trên trang tìm kiếm. Một hệ thống chỉ tìm email trong file có thể bỏ qua trường hợp bảng order IDs và timestamps vẫn đủ để liên kết khách; một hệ thống chỉ đọc permission của file có thể bỏ qua quyền **kế thừa từ thư mục**.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt `public`, `anyone with link`, `external sharing`, `organization-wide`, `signed URL` và exposure có hiệu lực.
2. Lập inventory data assets, derived copies, sharing surfaces và nhãn phân loại.
3. Mô hình hóa effective audience theo ACL/IAM, inherited permissions, application routes, CDN và SaaS links.
4. Thiết kế detection dựa trên events kết hợp periodic reconciliation để không bỏ sót thay đổi.
5. Định nghĩa severity theo classification, scope, khả năng truy cập và thời gian exposure, không đồng nhất với confirmed breach.
6. Xây alert schema, deduplication, suppression có hạn, assignment và escalation.
7. Thiết kế auto-remediation có guard, tránh làm gián đoạn nội dung thực sự được công bố hợp lệ.
8. Thu thập evidence tối thiểu và phân biệt configuration exposure với actual access/download.
9. Xử lý Git secrets, cloud buckets, public dashboards, document links, API endpoints, logs và bản sao bên thứ ba.
10. Triển khai policy as code, pseudocode, test cases, case study và incident runbook.

### 1.2. Thông điệp chính

- **Publicly accessible** không luôn có nghĩa dữ liệu đã bị người ngoài đọc.
- **Không có access log** không đủ chứng minh không ai đọc, vì logs có thể thiếu hoặc không có quyền truy cập.
- **URL khó đoán** hoặc expiring link không tự tương đương private access.
- **Không được tự động khóa mọi tài nguyên public** khi chúng được công bố hợp lệ theo hợp đồng.
- Một cảnh báo hữu ích phải nói rõ **tài sản nào, dữ liệu gì, quyền nào, ai có thể truy cập, từ khi nào, căn cứ nào và hành động an toàn nào**.

## 2. Các loại chia sẻ công khai và công bố ngoài ý muốn

Mức truy cập công khai là một phổ, không phải boolean đơn lẻ.

| Kiểu chia sẻ | Ví dụ | Mức truy cập/rủi ro |
|---|---|---|
| **Internet public/anonymous** | Bucket object hoặc webpage không yêu cầu đăng nhập | Ai có đường truy cập và mạng phù hợp có thể xem |
| **Anyone with link** | Document link không giới hạn người dùng | URL là khả năng truy cập trong policy của dịch vụ |
| **External invited users** | Chia sẻ file cho email ngoài công ty | Có giới hạn người nhận, nhưng phải review |
| **Entire organization** | `all_employees` có quyền đọc | Không public Internet; vẫn có thể quá scope |
| **Partner domain** | Cấp toàn domain nhà thầu | Có thể gồm nhiều người hơn dự kiến |
| **Authenticated customer portal** | Link có login nhưng lỗi authorization | Rủi ro IDOR/BOLA, cross-tenant access |
| **Time-limited signed URL** | Object download URL expiring | Ai nắm URL khi còn hiệu lực có thể dùng, tùy policy |
| **Public Git repository** | Source và committed fixtures | Cả nội dung hiện tại lẫn commit history/forks |
| **Search-indexed document** | Webpage/drive public bị crawl | Có khả năng tiếp tục tồn tại trong caches |
| **CDN served object** | CDN public route tới object | Bucket private vẫn có thể phục vụ public qua CDN |
| **Public BI/dashboard** | Embedding/guest access | Cả aggregate và drill-down có thể lộ |
| **Public logs/artifacts** | CI artifacts, debug dump, status page | Secrets/PII có thể nằm ngoài dự kiến |
| **Unlisted media/resource** | File URL không đưa vào sitemap | Không có listing không đồng nghĩa hạn chế quyền |

### 2.1. “Anyone with link” thường không đồng nghĩa “chỉ người nhận email”

Một document có permission `anyone_with_link` có thể được chuyển tiếp. Việc chia sẻ URL trong nhóm nội bộ không bảo đảm người dùng ngoài nhóm không biết hoặc không dùng được URL. Cảnh báo cần xem **effective audience của permission**, không chỉ lịch sử gửi link.

### 2.2. External sharing không luôn là public

Chia sẻ cho một auditor ngoài tổ chức được xác thực và có hợp đồng có thể hợp lệ, nhưng không phải public Internet. Ngược lại, tài sản nội bộ được cấp đọc cho toàn tổ chức có thể trái nguyên tắc need-to-know dù không public. Policy nên phân biệt các mức, không gộp mọi thứ vào một severity.

### 2.3. Nội dung thực sự được phép public

Trang tài liệu API công khai, file catalog sản phẩm hoặc thông cáo báo chí có thể phải public. Cần **approval, owner, purpose, classification và version**; không tự mở exception cho mọi file cùng thư mục hoặc mọi file có tên `public`.

## 3. Threat model và những đường lộ dữ liệu

### 3.1. Các actor

- Người dùng nội bộ vô tình nhấn “Share to anyone”.
- Service account/migration script đổi ACL rộng quá mức.
- Developer push test dataset hoặc secret vào public repo.
- Nhà thầu chia sẻ tiếp file cho người nhận ngoài scope.
- API client gọi URL không xác thực hoặc thay tenant ID.
- Người ngoài tìm từ search engine, URL được forward, logs hoặc metadata.
- Attacker lợi dụng leaked signed URL hoặc misconfigured CDN/object storage.
- Connector SaaS tự đồng bộ data vào workspace công khai.
- Admin có quyền đặc biệt bỏ qua workflow phê duyệt.

### 3.2. Các tài sản cần ưu tiên

| Asset | Dữ liệu nhạy cảm thường gặp | Đường công bố |
|---|---|---|
| Customer export | Email, phone, account, order data | CSV/link/bucket |
| Support ticket | Chat text, attachments, identifiers | Public ticket, shared folder |
| Marketing dataset | Contacts, segments, device IDs | Audience link, exported report |
| BI dashboard | Small-group reports, drill-through | Public embed, guest link |
| Test artifact | Screenshot, HAR, XML, heap dump | CI public artifact |
| Source repo | `.env`, secrets, PII fixtures | Git public, forks/history |
| API endpoint | Sensitive JSON, logs, diagnostics | Anonymous route, BOLA |
| Static site/CDN | PDFs, invoices, private images | Public origin and cache |
| Cloud volume snapshot | Database records, credentials | Public/cross-account share |
| Notebook/ML artifact | Prompt, training records, embeddings | Public project/bucket |
| Object storage | Logs, backups, versioned exports | ACL/policy/anonymous link |

### 3.3. Mức độ exposure phải dựa effective access

Một object không có object-level public ACL nhưng bucket policy hoặc CDN route cho đọc vẫn có thể được phục vụ công khai. Một folder SaaS có inherited `anyone` permission làm file con có public access dù file-level panel không thể hiện rõ. Một API có authentication ở gateway nhưng backend được gọi trực tiếp có thể lộ qua alternate route.

### 3.4. Detection không thay authorization

Alert xuất hiện **sau khi có tín hiệu**. Biện pháp phòng ngừa vẫn là private-by-default, restricted IAM, short-lived links, DLP outbound gates, explicit approval và secure APIs. Không chủ động cấu hình public rồi trông chờ monitoring phát hiện.

## 4. Lập data map, labels và public sharing inventory

Để kiểm tra public sharing có ý nghĩa, phải biết **tài sản là gì và nội dung nào được lưu trong đó**.

### 4.1. Asset inventory record

~~~yaml
sharing_asset:
  asset_ref: export-opaque-42
  asset_type: object_storage_csv
  source_asset_ref: catalog/customer-orders
  owner_ref: commerce-data-owner
  environment: production
  tenant_scope_ref: tenant-opaque-A
  classification: confidential
  data_categories:
    - customer_contact
    - order_metadata
  approved_purpose_ref: support_case_resolution
  approved_audience_ref: approved_support_staff
  approved_external_recipients: []
  current_storage_ref: protected-bucket/opaque-object-42
  generated_by_ref: support-export-service
  created_at: 2026-11-30T08:00:00Z
  data_retention_ref: policies/support-export-retention
  sharing_policy_ref: policies/confidential-share
  content_lineage_ref: export-lineage-42
  version_ref: object-version-5
~~~

Đây là YAML minh họa cho data catalog, không phải cấu hình cloud thực thi. Opaque refs cũng có thể được liên kết với người dùng, phải có quyền và retention riêng.

### 4.2. Các field quan trọng cần bổ sung

- Owner chịu trách nhiệm business/data và owner vận hành connector.
- Nhãn phân loại của **source và output**, không chỉ tên thư mục.
- Có chứa direct identifiers, credentials, free-text, small-group hoặc sensitive attributes không.
- Approved audience/purpose/recipient và căn cứ cho public access nếu có.
- Source system, object version, hash/digest của nội dung khi có quyền/nhu cầu.
- Effective permissions hiện tại, inheritance, share links và cross-account grants.
- Last changed time, actor/workload, change event và khoảng thời gian exposure.
- Known copies: CDN/cache, downloads, exports, Git forks, vendor replication.
- Retention và deletion workflow cho từng representation.

### 4.3. Classification của derivative data

Một file đã che email có thể còn account IDs, rare attributes hoặc event timestamps làm lộ người dùng. Không tự gán `public` cho output chỉ vì đã masking. Nếu một report gồm 1 người trong một nhóm thống kê, aggregation chưa chắc đủ giảm rủi ro.

### 4.4. Không lấy filename làm nguồn quyết định

`public_report.csv` có thể chứa PII; `invoice_internal.pdf` có thể là tài liệu công bố hợp lệ sau khi redaction. Dựa vào inventory, provenance, content classification, audience policy và evidence, không chỉ regex filename.

## 5. Effective audience: tính quyền thực thay vì kiểm cờ public

Cơ chế chia sẻ khác nhau giữa object storage, SaaS, Git, CDN, API và BI. Hãy định nghĩa **mô hình quyền trừu tượng** để kiểm tra thống nhất nhưng vẫn dùng provider adapters hiểu semantics thực.

### 5.1. Các thành phần cần kiểm

~~~text
effective_access(asset, audience) =
    resource-level permissions
  + inherited folder/container permissions
  + organization/account/project IAM policies
  + explicit share links or tokens
  + network/edge/CDN/API routing capabilities
  + active credentials and user/group memberships
  + provider-specific blocking controls
  + time/scope constraints and exceptions
~~~

Công thức trên là mô hình phân tích, **không phải phép cộng literal**: một explicit deny, public-access block, restricted network path hay policy condition có thể làm quyền không hiệu lực. Phải đánh giá theo **semantics của provider**, không gộp grants cơ học.

### 5.2. Audience taxonomy

| Audience | Ví dụ | Phân loại |
|---|---|---|
| `anonymous_internet` | Không authentication | Public |
| `anyone_with_link` | Link bearer capability | Public-capability |
| `all_authenticated_users` | Toàn nền tảng | Rất rộng |
| `all_employees` | Nội bộ tổ chức | Internal-broad |
| `external_domain` | Toàn domain đối tác | External-broad |
| `named_external_users` | Danh sách cụ thể | External-scoped |
| `approved_project_group` | Nhóm project được duyệt | Restricted |
| `tenant_scoped_roles` | Người dùng đúng tenant/assignment | Restricted nếu kiểm chứng |
| `temporarily_signed_link` | Signed URL TTL | Time-bound capability, không mặc định private |

### 5.3. Tính toán phải biết đường người xem thực sự dùng

Với SaaS document, kiểm link permissions và inheritance. Với object storage, kiểm object/bucket/account policies và các đường proxy/CDN/signed URLs. Với API, phải xét routing/authz thực tế cho anonymous request, nhưng không quét tài nguyên sản xuất bằng truy cập trái phép hoặc phát tán URL nhạy cảm trong quá trình kiểm tra.

### 5.4. Unknown không đồng nghĩa safe

Khi không đọc được permissions vì API rate limit, quyền thiếu hoặc provider downtime, cảnh báo phải có trạng thái `EFFECTIVE_ACCESS_UNKNOWN` và retry/escalation. Không xóa alert vì adapter lỗi trả empty permission list.

## 6. Cloud object storage: bucket policy, ACL, CDN và snapshots

### 6.1. Những lớp quyền khác nhau

Với cloud object storage, public exposure có thể xuất phát từ resource ACL, bucket/container policies, inherited project IAM, signed URLs, public website hosting, gateway proxy hoặc CDN distribution. Một số provider có account-level block public access nhưng cấu hình cụ thể còn phụ thuộc loại resource, chính sách, version và thời gian áp dụng.

### 6.2. Không đồng nhất permission cấu hình với effective anonymous read

Một public grant có thể bị higher-level deny chặn. Ngược lại, bucket private nhưng static website/CDN route phân phối nội dung public có chủ đích. Cần **cả configuration assessment và path-level check được phép**, gắn evidence cho từng đường.

### 6.3. Bản sao, versioning và replication

Nếu object version V3 bị lộ rồi ACL được sửa ở V4, older version, replica hoặc exported archive có thể vẫn có policy khác. Cloud snapshot có thể được share sang account khác, kéo theo khả năng restore dữ liệu. Mỗi version/copy có lifecycle riêng: không nói “đã khắc phục mọi nơi” khi chỉ chỉnh current object.

### 6.4. Không dùng một lệnh CLI áp cho mọi cloud

Cloud providers có IAM/signed URL/public website semantics khác nhau. Mọi thao tác kiểm tra hoặc remediation cần **provider adapter**, target identity, account/project/region, explicit action, expected version/ETag và rollout review; không giả định một API duy nhất sẽ đúng cho AWS, Azure và GCP.

### 6.5. Bảo vệ nguồn trước khi public CDN

Nếu CDN dùng origin private nhưng route public, classification/purpose của nội dung vẫn phải được đánh giá: “storage private” không bảo đảm người ngoài không lấy được nội dung khi CDN cho phép. Alert nên gồm **edge/public URL and origin binding** nếu asset thuộc phạm vi kiểm kê.

## 7. SaaS documents và “anyone with link”

### 7.1. Loại link và sharing policy cần phân biệt

Các sản phẩm collaboration có thể hỗ trợ:
- Specific people authenticated.
- People in group/team.
- Anyone within organization.
- External invited users.
- Anyone with link/viewer/editor.
- Published-to-web/public embed.
- Shared folder inheritance hoặc organization-level policy override.

Tên và semantics chính xác thay đổi theo provider và edition. Một link trong UI “restricted” không tự bảo đảm không có alternate published copy hoặc file dưới shared parent.

### 7.2. Quyền được kế thừa và ownership

File có thể có permission riêng và permission từ parent folder, shared drive, team site hoặc domain. Một user đổi link setting của file có thể không thu hồi quyền từ parent. Alert/detection phải kiểm **effective grants** chứ không chỉ `file.permissions[]`.

### 7.3. Link bearer và access tokens

Anyone-link, signed URL hoặc short token là capability có thể chuyển tiếp. Token có TTL không bảo đảm không bị ai tải trong thời hạn còn hiệu lực. Không lưu raw share URL trong alert channel hoặc logs vì bản thân nó có thể trao quyền truy cập; dùng protected reference hoặc hashed fingerprint có review.

### 7.4. Public document có thể được copy trước khi thu hồi

Khi quyền đã được mở, người khác có thể download/print/copy, hoặc bên thứ ba có thể index/cache. Thu hồi quyền giúp ngăn truy cập mới qua đường đó nhưng không bảo đảm xóa mọi copy. Incident phải đánh giá access/download evidence và recipients theo khả năng thực.

## 8. Public Git repositories, source control và CI artifacts

### 8.1. Một secret được xóa khỏi HEAD vẫn có thể tồn tại

Git giữ history, tags và clones/forks. Nếu một test fixture/credential bị commit vào public repository, việc sửa file ở commit mới không loại bỏ old commits, remote caches hoặc forks. Ưu tiên **thu hồi/rotate credentials**, bảo vệ dữ liệu và xác định nơi phát tán; history rewrite chỉ là một phần remediation và có hệ quả phối hợp.

### 8.2. Public build artifacts và logs

CI test report, screenshots, HAR exports, coverage reports, crash dumps, container layers và release artifacts có thể được công bố với build dù source repo private hoặc ngược lại. Những bản này có thể chứa request headers, customer data, bearer tokens và internal infrastructure details.

### 8.3. Những tín hiệu nên giám sát

| Signal | Ví dụ | Mức đánh giá |
|---|---|---|
| Repo private → public | Visibility change event | Kiểm tất cả history/artifacts theo policy |
| New secret detected in public repo | Synthetic/real token pattern | Ưu tiên credential invalidation nếu có hiệu lực |
| Artifact visibility public | Build report/ZIP | Review contents/classification |
| External collaborator added | New principal/domain | Scope/reason, không luôn public |
| Repo fork/mirror public | Code/data replicate | Copy recipient và khả năng thu hồi |
| Public release asset | DB fixture, debug dump | Confirm publisher purpose |
| CI log exposure | Raw env, HTTP headers | Retention và incident response |

### 8.4. Không tự động xóa cả repository

Repo tài liệu open-source/public SDK có thể được public hợp lệ. Nếu chỉ có một token cần rotate và history remediation, auto-private toàn bộ repo có thể làm gián đoạn dịch vụ/hợp đồng. Chính sách nên phân biệt **prevent future exposure, revoke credential, restrict affected asset, preserve evidence và approval**.


## 9. Public APIs, BI dashboards và các URL không được bảo vệ

### 9.1. API không có authentication không luôn là lỗi

Một API giá sản phẩm công khai có thể đúng mục đích. Nhưng endpoint trả profile khách, invoice PDF, ticket details hoặc raw logs mà không kiểm tra authentication/authorization là nghiêm trọng. Cần kết hợp **route inventory, API schema/data classification, authenticated audience và thực nghiệm được phê duyệt**.

### 9.2. BOLA/IDOR không giống public object ACL

Một API yêu cầu đăng nhập nhưng user tenant A có thể đổi `customer_id` để đọc tenant B không phải “anonymous public” theo nghĩa hẹp, nhưng là **cross-tenant unauthorized sharing**. Monitoring nên có taxonomy riêng để gán owner/severity và không bỏ sót chỉ vì có bearer token.

### 9.3. Public dashboards có thể lộ dữ liệu qua drill-through

Một dashboard hiển thị aggregate sales được chủ ý public nhưng tính năng “download underlying rows” có thể trả transaction-level PII. Cần kiểm cả **effective dataset permissions, guest/embed access, export controls, filters, sharing history và snapshot caches**. Không chỉ kiểm tên dashboard.

### 9.4. URL khó đoán không thay access control

~~~text
https://reports.example.invalid/download/9d1a7b.../invoice.pdf
~~~

Nếu URL cho phép tải invoice không giới hạn đối tượng khi biết link, đó là bearer capability; TTL và unguessability là control khác, không tự tương đương authenticated authorization. Link có thể lộ qua email forward, Referer, browser history, logs và helpdesk tickets.

### 9.5. Public docs vs secrets trong query/path

Swagger/OpenAPI docs có thể công khai endpoints mà không expose data. Nhưng sample request/response, default example tokens hoặc real customer data trong documentation là rủi ro. Scan nội dung và examples theo classification; tránh dùng raw PII trong URLs/route identifiers.

## 10. Detection architecture: events kết hợp periodic reconciliation

Phát hiện public sharing **càng sớm càng tốt** nhưng phải chống bỏ sót khi provider gửi events trễ/mất, webhook bị disabled hoặc quyền thay đổi ở cấp cha.

~~~mermaid
flowchart TD
  A["SaaS / cloud audit events"] --> D["Event collector + normalization"]
  B["Periodic provider inventory"] --> E["Effective permission evaluator"]
  C["Data catalog + classification"] --> F["Policy decision engine"]
  D --> E
  E --> F
  F --> G{"Authorized audience & purpose?"}
  G -->|"Yes"| H["Record compliant decision"]
  G -->|"No / unknown"| I["Risk score + alert dedupe"]
  I --> J["Owner notification + workflow"]
  J --> K["Containment / approved remediation"]
  K --> L["Re-read effective access"]
  L --> M["Evidence and case lifecycle"]
  E --> N["Reconciliation drift detection"]
  N --> F
~~~

### 10.1. Event-driven signals

- File permission changed to `anyone`.
- Public link created/published.
- Bucket policy/ACL changed.
- Public access blocking control disabled or exception added.
- New CDN distribution/route, public website hosting or sharing rule.
- Repository visibility private → public.
- New BI dashboard public embed/guest link.
- Export/report generated into externally accessible folder.
- Sharing to external domain or broad group.
- Policy exception approved/expired/revoked.
- Object version/classification changed while sharing remains active.

### 10.2. Vì sao cần reconciliation ngoài events?

- Provider có thể không phát event cho mọi thay đổi.
- Events có thể đến trễ, trùng, ngoài thứ tự hoặc mất khi connector lỗi.
- Permission kế thừa có thể đổi do **parent folder**, không phải file.
- Asset mới có thể được upload vào **folder đã public sẵn**.
- CDN và website routes có thể không nằm trong API permissions của storage.
- DLP classification có thể thay sau khi file đã được share.
- External vendor hoặc offboarded account có thể không còn event subscription.

Một **periodic effective-access scan** theo inventory giúp phát hiện drift kể cả khi event path không hoạt động. Tần suất theo risk/SLA và hệ thống; không tự dùng một interval chung cho tất cả tài sản.

### 10.3. Thời gian sự kiện và thời gian quan sát

Cần phân biệt `changed_at` (thời điểm provider ghi change), `detected_at` (sensor nhận), `evaluated_at` (policy được áp), `alerted_at` (notification gửi) và `contained_at` (quyền được thu hồi/giảm). Nếu chỉ có thời điểm detection, không thể biết chính xác cửa sổ exposure bắt đầu từ lúc nào.

### 10.4. Pipeline thất bại phải tạo tín hiệu health

Nếu connector không còn quyền đọc files hoặc provider API trả quota, không được “không có alert” = “an toàn”. Dùng coverage/last-success metrics, unknown states, adapter health, queue backlog và escalations.

## 11. Event normalization, identity và provenance

### 11.1. Một mô hình sự kiện chuẩn hóa

~~~json
{
  "event_ref": "share-event-opaque-42",
  "event_type": "sharing.effective_access_changed",
  "provider_ref": "approved-document-provider",
  "provider_event_ref": "provider-event-42",
  "asset_ref": "asset-opaque-42",
  "resource_version": "version-5",
  "environment": "production",
  "tenant_scope_ref": "tenant-opaque-A",
  "actor_ref": "actor-opaque-6",
  "observed_change": {
    "old_audience": "project_team",
    "new_audience": "anyone_with_link",
    "granted_actions": ["read", "download"],
    "inheritance_source_ref": "parent-folder-opaque-2"
  },
  "provider_changed_at": "2026-11-30T07:55:00Z",
  "collected_at": "2026-11-30T07:55:10Z",
  "sensor_ref": "sharing-event-collector-v2",
  "raw_document_link_logged": false
}
~~~

### 11.2. Không tin một sự kiện client tự gửi

Nếu một endpoint nhận event “file made private” từ client hoặc unauthenticated webhook, attacker có thể tạo false-cleared alert. Verify **event origin, webhook signature/authentication, replay protection, provider account, workspace, resource ID, schema version** và event integrity theo provider contract.

### 11.3. Actor attribution không đồng nghĩa kết luận cố ý

Một event mang `actor_ref` có thể đến từ service account, automation hoặc delegated role. Không mặc định người đứng tên actor chủ ý làm lộ dữ liệu; cần change ticket, API audit và owner context. Cảnh báo hướng xử lý vấn đề, không dùng dữ liệu telemetry thiếu chính xác để quy kết cá nhân.

### 11.4. Chống duplication và out-of-order

Events có thể trùng hoặc đến khác thứ tự. Dùng provider event ID, resource version, checkpoint và idempotent processing. Một event `public=true` cũ không được tự mở lại alert đã được xác minh private ở resource version mới nếu không có bằng chứng fresh exposure.

### 11.5. Không ghi raw share URLs và credentials

Một file link có token quyền truy cập có thể là secret. Trong event/log/alert, giữ **asset ref, permission ref hoặc protected link tới console** theo quyền; đừng paste raw link có quyền đọc vào hệ thống ticket phổ biến cho toàn công ty.

## 12. Policy decision: approved sharing hay misconfiguration?

Một change to public không tự là sự cố. Quyết định phải so với **data classification, purpose, owner, recipient, environment, approval và expiration**.

### 12.1. Quy tắc đánh giá minh họa

| Classification | Effective audience | Approval | Kết quả policy |
|---|---|---|---|
| Public-approved | Anonymous | Còn hiệu lực, đúng version | Allow/monitor |
| Internal | Anyone with link | Không | Alert |
| Confidential | External invited users | Không có recipient approval | Alert/review |
| Restricted | Anonymous | Bất kể tên file | Critical review/containment |
| Confidential | Named partner group | Được duyệt theo hợp đồng | Allow trong scope |
| Internal | Entire organization | Purpose không cần rộng | Over-sharing review |
| Confidential | Signed URL thời hạn ngắn | Approved export operation | Allow/monitor token audience |
| Unknown classification | Anonymous | Không có xác minh | Elevated review, không tự cho safe |
| Public-approved | Anonymous | Version bị thay bằng PII mới | Re-review/alert |
| Confidential | Permission inherited from public folder | Không explicit grant tại file | Alert theo effective audience |

### 12.2. Data label phải được kiểm tra khi thay đổi content

Một file từng chứa product catalog, được share công khai hợp lệ, sau đó bị overwrite bằng customer export là exposure dù permission không đổi. Detection phải nghe **content/classification changes** và đối soát permission hiện hữu.

### 12.3. Approval không phải giấy phép không thời hạn

Một public-sharing exception nên có **owner, purpose, recipient, resource/version scope, expiration/review, permitted actions, review ID**. Nếu hết hạn hoặc source classification bị nâng, cần re-evaluate. Không auto-renew exception vì không có người xác nhận.

### 12.4. Deny vs review vs monitor

Một policy `restricted + anonymous` có thể cần high-severity alert và containment nhanh; một `internal + org-wide` có thể là low/medium review. Nhưng quyền auto-remediate phải xét operational consequences, đúng provider semantics và không xóa data. Phân tầng action không phải cách né trách nhiệm: vẫn cần owner và evidence.

## 13. Mô hình severity: tác động, likelihood và confidence

Một severity hữu ích tránh hai cực đoan: mọi change là Critical hoặc mọi public link là Low.

### 13.1. Các yếu tố nên xét

| Yếu tố | Câu hỏi |
|---|---|
| Sensitivity | Có PII, secrets, financial, health, legal, customer data? |
| Audience | Anonymous Internet, anyone-link, external domain hay named users? |
| Permissions | Read, download, write, comment, edit, re-share? |
| Reachability | Effective path có hoạt động không? CDN/API/alternate route? |
| Volume | Một file nhỏ hay hàng triệu rows? |
| Data uniqueness | Stable IDs, rare records, free text và re-identification risk? |
| Duration | Thời điểm bắt đầu, đã tồn tại bao lâu, có freshness gap? |
| Copies | Có known forks, downloads, caches, external exports? |
| Intent/approval | Public sharing có đúng purpose và version? |
| Tenant blast radius | Một tenant hay cross-tenant dataset? |
| Compensating controls | Authentication, expiration, revocation, network restrictions? |
| Evidence confidence | Config event, effective policy, authorized reachability check? |

### 13.2. Ví dụ severity matrix

| Scenario | Severity gợi ý | Vì sao |
|---|---|---|
| Public product catalog đúng contract | No incident / monitor | Có owner/approval |
| Internal onboarding note anyone-link, không PII | Review/Medium tùy policy | Quá scope nhưng tác động thấp hơn |
| Confidential support CSV anyone-link | High | Data cá nhân và khả năng download |
| Restricted database dump anonymous read | Critical | Quy mô/nhạy cảm lớn |
| Real active credential trong public repo | Critical / credential response | Có thể bị lạm dụng |
| BI aggregate public có nhóm 1 người | High review | Re-identification |
| Unknown object classification + anonymous access | Triage elevated | Thiếu evidence, không coi safe |
| External collaborator được approve | No incident / monitor | Recipient hợp lệ nhưng cần hết hạn |
| Public write permission trên bucket test | Security severity theo scope | Integrity/malware risk, có thể không có PII |

### 13.3. Confidence không trộn với severity

Một tín hiệu “public ACL” có confidence cao về cấu hình nhưng confidence thấp về actual reachability khi có higher-level deny. Ngược lại, có thể xác minh anonymous access nhưng chưa biết dữ liệu có PII không. Giữ riêng **severity, confidence và data classification coverage**, tránh tạo score làm mất nuance.

### 13.4. Không tự khẳng định đã bị tải xuống

Không có traffic logs ≠ zero downloads; có traffic logs ≠ dữ liệu chắc chắn bị đọc hoặc exfiltrated. Phân biệt `configured_public`, `effective_reachability_verified`, `third_party_access_observed`, `download_observed`, `content_exfiltration_confirmed` khi bằng chứng cho phép.

## 14. Alert engineering: schema, owner và thông tin hành động

Một cảnh báo chỉ nói “A file is public” khiến người nhận không biết mức độ, cách xác minh hay quyền xử lý.

### 14.1. Alert payload tối thiểu

~~~json
{
  "alert_ref": "public-share-alert-opaque-42",
  "rule_id": "CONFIDENTIAL_PUBLIC_ACCESS",
  "rule_version": "2026-11-30-v1",
  "asset_ref": "asset-opaque-42",
  "asset_type": "document",
  "environment": "production",
  "tenant_scope_ref": "tenant-opaque-A",
  "classification": "confidential",
  "effective_audience": "anyone_with_link",
  "permitted_actions": ["read", "download"],
  "approval_state": "none_found",
  "first_observed_at": "2026-11-30T07:55:10Z",
  "last_verified_at": "2026-11-30T07:55:45Z",
  "severity": "high",
  "confidence": "high_for_configured_sharing",
  "actual_access_state": "unknown",
  "owner_ref": "commerce-support-owner",
  "required_action": "review_and_restrict_unapproved_public_link",
  "case_ref": "CASE-SHARING-42",
  "evidence_protected_ref": "protected/evidence/sharing-42",
  "raw_share_url_in_alert": false,
  "raw_document_content_in_alert": false
}
~~~

### 14.2. Điều kiện actionability

Một alert nên có:
1. **Resource identity** có thể mở trong protected console.
2. Lý do policy match và classification.
3. Effective audience và quyền cụ thể.
4. Owner, environment, tenant scope và change provenance.
5. Thời gian thay đổi/quan sát.
6. Confidence, false-positive caveats và kiểm tra cần thực hiện.
7. Next action/approval requirement, escalation deadline nếu có.
8. Protected evidence reference, không raw data.
9. Deduped case state và follow-up owner.

### 14.3. Không đính kèm file bị lộ vào alert

Một security notification gửi vào chat/email rộng có thể tạo **bản sao PII mới**. Ghi object ref/label và protected console link; chỉ chuyên viên có quyền truy cập nội dung trong review workspace khi thật cần.

## 15. Dedupe, suppression, noise control và alert storm

### 15.1. Dedupe key

Một cùng resource được share ở nhiều cấp (folder/parent/asset), nhiều sensors hoặc nhiều retries có thể sinh 100 alerts cho một vấn đề. Có thể dùng:

~~~text
dedupe_key =
    normalized_asset_ref
  + effective_audience_class
  + violation_rule_id
  + resource_version_or_epoch
  + relevant_permission_source_ref
~~~

Đây là mẫu, không phải công thức duy nhất. Nếu content/label thay đổi, case có thể phải nâng severity dù audience không đổi.

### 15.2. Suppression hợp lệ

- Public catalog đã có approval đúng resource/version/purpose.
- Migration được duyệt có time-bound public distribution.
- Test artifact synthetic chia sẻ trong isolated test context.
- False positive được xác minh vì higher-level deny thực sự ngăn access.

Suppression phải có owner, reason, expiry, scope và revalidation trigger. Không mute toàn rule `public_*` để ngăn alert storm.

### 15.3. Tránh lặp notification nhưng không che vấn đề mới

Khi một link bị thu hồi rồi tái mở, đó là exposure mới, không nên bị dedupe vĩnh viễn. Khi object overwrite từ synthetic sang confidential, cần re-evaluate ngay. Có thể nhóm alerts theo parent/public folder nhưng phải giữ danh sách **những child assets thực sự chịu ảnh hưởng**.

### 15.4. Alert storm từ thay đổi folder

Một shared parent folder đổi quyền có thể ảnh hưởng hàng nghìn files. Hệ thống nên tạo **parent incident** kèm summary và child count đã xác minh, ưu tiên sensitive children, có pagination/reconciliation. Không gửi hàng nghìn email chứa filenames liên kết cá nhân.

## 16. Coverage và chất lượng phát hiện: kiểm soát điểm mù

### 16.1. Coverage dimensions

| Dimension | Câu hỏi |
|---|---|
| Providers | Đã tích hợp những cloud/SaaS/repos/BI quan trọng chưa? |
| Accounts | Có bỏ sót tenant, org unit, old accounts, test environments? |
| Asset types | Files, folders, buckets, snapshots, links, APIs, CDN, artifacts? |
| Visibility mechanisms | ACLs, policies, inherited permissions, published links, embeds? |
| Classification | Có nhãn source/derived, scan content và unknown state? |
| Time | Event latency, scan cadence, missed intervals, backfills? |
| Permissions | Có thể read IAM metadata mà không cần read raw content? |
| Copies | Versions, replicas, exports, vendor links? |
| Policy exceptions | Có expiry và scope review? |
| Remediation | Có thể verify đã giảm effective audience sau action? |

### 16.2. False negatives thường gặp

- Chỉ đọc object ACL mà bỏ qua bucket policy/CDN.
- Chỉ đọc file-level permission, bỏ qua parent folder inheritance.
- Chỉ quét 1 cloud account, bỏ qua region/project khác.
- Chỉ xem sharing events, không scan file upload vào folder đã public.
- Chỉ scan filename/extension, bỏ qua JSON/CSV/embedded secrets.
- Chỉ quét latest object version, bỏ qua versions/replicas.
- Chỉ kiểm web link, bỏ qua BI public embed và API downloads.
- Chỉ phát hiện public grant mới, không xét content thay đổi trên asset đang public.
- SaaS connector bị mất permission và trả empty nhưng UI vẫn báo green.
- Signed URL được chia sẻ qua external logs/tickets mà không được inventory.

### 16.3. False positives thường gặp

- Intended public content có approval/label đầy đủ.
- Grant ở resource level nhưng bị higher-level deny hiệu lực.
- Test synthetic object được public có scope đã duyệt.
- Link từng public nay revoked, event cũ đến trễ.
- “Org-wide” bị sensor nhầm thành anonymous Internet.
- External recipient được duyệt bị nhầm là public.
- Shared drive inheritance được kiểm sai effective permission.

### 16.4. Không tối ưu false positive bằng cách bỏ coverage

Giảm noise bằng classification, effective access, approvals, asset metadata và deduplication. Không bỏ scanning public object buckets hoặc disable webhook chỉ vì nhiều cảnh báo. Một detection engine tốt có **unknown/needs review** khi thiếu dữ liệu, không gán safe cho mọi trường hợp không phân loại được.


## 17. Containment và auto-remediation theo mức rủi ro

### 17.1. “Auto-private mọi thứ” có thể gây sự cố

Một hệ thống public website hosting có thể vận hành website sản phẩm hợp lệ. Nếu detector thấy bucket public rồi tự chuyển private mà không xét edge/CDN, kết quả có thể là outage. Ngược lại, một restricted customer export với anonymous read cần xử lý nhanh để giảm khả năng tiếp tục truy cập.

### 17.2. Bậc xử lý tham khảo

| Risk/context | Hành động có thể phù hợp | Điều kiện |
|---|---|---|
| Approved public catalog | Monitor và kiểm version/label | Có approval scope còn hiệu lực |
| Unknown label, anyone-link | Raise alert, restrict when authorized | Owner, safety/purpose review |
| Confidential document with anyone-link | Thu hồi permission trong phạm vi cụ thể | Có action authorization, không phá shared tenant assets |
| Public credentials trong repo | Revoke/rotate token, restrict affected sources | Xác minh token scope, phối hợp incident |
| Public write on storage | Restrict write permission/contain | Cần kiểm dependency trước |
| Public CDN path to customer object | Deny path/invalidate cache khi được duyệt | Kiểm CDN và origin |
| External sharing hợp lệ nhưng hết hạn | Revoke expired share grant | Approved policy và version |
| Public account-wide policy rộng | Review impact, staged remediation | Không xóa nhầm valid public services |

### 17.3. Phải có target/version guard

Một alert từ object version V2 có thể được xử lý sau khi owner sửa thành V3 đã private. Remediator phải đọc **current effective state**, kiểm asset/account/tenant, policy exception và resource version trước mutation. Không dùng stale alert để sửa một resource đã chuyển owner hoặc phục vụ purpose mới.

### 17.4. Thu hồi quyền khác xóa nội dung

Đối với public-sharing alert, bước containment thường là **hạn chế/revoke access**, không phải xóa tài sản. Xóa file có thể phá evidence, retention hoặc business data hợp lệ. Deletion phải qua workflow scope/hold/retention riêng. Một secret bị lộ cần **rotate/revoke** ngay theo incident policy, kể cả đã gỡ public link.

### 17.5. Verify sau remediation

~~~text
classify and authorize action
  -> resolve exact resource and current effective access
  -> check lock/hold, approved public use, dependencies
  -> make scoped change with expected version if supported
  -> verify new effective audience across relevant paths
  -> review CDN/cache/replica and known downloads
  -> record observed state, exceptions, remaining copies
~~~

Cấu hình ACL mới được API chấp nhận chưa chứng minh CDN caches, signed URLs hoặc các exports đã tải không còn. Báo trạng thái theo từng target/path.

## 18. Incident triage: exposure, access và exfiltration khác nhau

### 18.1. Các mức sự kiện cần tách

| Mức | Tín hiệu | Khẳng định hợp lý |
|---|---|---|
| **Misconfiguration** | Public permission không có approval | Có sai lệch cấu hình/policy |
| **Potential exposure** | Effective audience bao gồm người ngoài | Dữ liệu có khả năng truy cập |
| **Reachability verified** | Controlled check thành công qua authorized probe | Đường truy cập cụ thể có thể đọc |
| **External access observed** | Provider log cho thấy request ngoài scope | Có truy cập được ghi nhận |
| **Download observed** | Log request/bytes semantics đủ | Có hành vi tải theo evidence |
| **Confirmed disclosure/exfiltration** | Evidence nội dung/recipient được xác minh | Dữ liệu đã đến bên nhận ngoài scope |

### 18.2. Không suy actual access từ permission change

Một file được đặt `anyone with link` trong 4 phút có thể chưa ai biết URL, hoặc đã được chuyển cho người khác. Chỉ logs/config không đủ để khẳng định chắc chắn. Báo **risk window** và unknown facts, không nói “no one accessed” khi không có reliable logs.

### 18.3. Không tạo public link để kiểm tra bằng chứng

Nếu chỉ cần kiểm permission metadata, không cần download full customer CSV qua anonymous URL. Reachability testing nên dùng **test asset, minimum HEAD/metadata check** khi đúng provider semantics và có quyền; tránh in dữ liệu vào test logs hoặc tạo thêm copy. Cần phân biệt HEAD 200 có thực sự đồng nghĩa GET content readable hay không.

### 18.4. Incident classification phải tính nội dung và context

Public write permission trên test bucket có rủi ro integrity và malware hosting, nhưng không tự bằng PII exfiltration. Public read trên invoice chứa personal data có privacy impact. Nếu vừa public read vừa ghi, cần đánh giá cả confidentiality, integrity và availability.

### 18.5. Containment và investigation song song

Hạn chế truy cập public mới khi được phép, đồng thời ghi lại metadata về previous grants, timestamps và logs có scope để điều tra. Không trì hoãn containment chỉ để lấy screenshot raw data; không xóa dữ liệu/chứng cứ đang hold trái quy định.

## 19. DLP content signals: phát hiện data nhạy cảm đúng mức

### 19.1. Kết hợp classification catalog với DLP detectors

Một detector có thể dùng labels có sẵn và scan nội dung theo quyền, ví dụ:
- PII contact fields (email/phone/address).
- Government IDs hoặc financial account patterns.
- Secrets/credentials/keys trong source/artifacts.
- Free-text chứa incident/customer discussion.
- Export CSV/Parquet có structured personal records.
- Pseudonymous IDs, behavioral and transaction data có linkability.
- Small-group counts, precise timestamps/geo và rare attributes.

Một regex không phát hiện ID hoặc token không chứng minh dữ liệu an toàn. **Data provenance + purpose + schema/field classification** phải là lớp đầu, content scanning bổ sung để phát hiện drifts.

### 19.2. Least-privilege scanning

Monitoring system chỉ cần **permissions metadata** để xác định audience trong nhiều trường hợp. Nếu cần inspect content để nâng severity, chạy trong restricted analysis workspace với tối thiểu field/sampling, tránh sao nguyên file vào central logs. Scan access và kết quả phải được audit; không chuyển raw PII sang LLM/third-party DLP service ngoài policy.

### 19.3. Encrypted và unscannable content

Một file encrypted/password-protected không phải public-safe; risk tùy ai có key, ciphertext disclosure, key sharing, metadata và nguồn. Khi không scan được, giữ classification theo source hoặc `unknown_high_review`, không mặc định “không tìm thấy PII”.

### 19.4. Data loss qua links và filenames

Dù không mở file, tên file có email/ID, folder path, object key hoặc link query chứa token có thể tự gây disclosure. Sanitized alert cần tránh sao chép path raw nếu nó chứa PII; dùng opaque asset references hoặc protected UI.

### 19.5. Hash/opaque identifiers vẫn linkable

Một report công khai chứa hashed customer IDs nhưng có precise behavior events có thể bị re-identify. Không coi hashing là anonymization tự động; kiểm approved audience, small-group risk, linkability và context.

## 20. Alert routing, ownership và escalation

### 20.1. Không gửi cùng thông tin tới mọi kênh

- Data owner nhận business context, asset ref, deadline và quyết định mục đích.
- Security/SOC nhận severity, effective reachability, incident evidence, blast radius.
- Privacy/records nhận data categories, personal data impact, retention/hold/recipient.
- Platform owner nhận IAM/ACL/CDN route và remediation constraints.
- Vendor management nhận external SaaS/partner context và contract follow-up.

Dùng protected ticket/case refs, không attach raw content hoặc share token vào chat channel công khai.

### 20.2. Assignment dựa trên asset owner hiện hành

Một file được chuyển team hoặc workspace có thể có metadata owner cũ. Trước khi assign, resolve owner từ catalog/current provider state. Nếu không rõ, route tới designated steward/triage group và yêu cầu xác minh; không tự gán cho actor cuối sửa file rồi quy trách nhiệm.

### 20.3. Alert SLA và thời hạn

Mốc phản hồi phụ thuộc sensitivity, effective audience, approved policy và operational risk. Không hardcode một luật “mọi file public xử lý trong X phút” khi không có organizational SLA. Hệ thống nên lưu `due_at` từ risk policy và có escalations khi owner không phản hồi hoặc containment chưa verified.

### 20.4. Mô hình escalation

~~~text
High-risk sharing detected
  -> on-call security triage
  -> verify current audience and classification
  -> approved scoped containment if needed
  -> owner + privacy review for potential disclosure
  -> technical reconciliation across copies/paths
  -> case closure with evidence and remaining exceptions
~~~

### 20.5. Vai trò giao tiếp khác vai trò remediation

Một owner sản phẩm được phép xem alert không tự có quyền sửa cloud bucket policy cross-account hoặc xóa Git repository. Remediation phải chạy bằng scoped identity và action authorization phù hợp.

## 21. Evidence và audit không làm lộ dữ liệu lần hai

### 21.1. Evidence nên chứa gì

| Trường | Mục đích |
|---|---|
| `alert_ref`, `case_ref` | Correlation/incident |
| `asset_ref`, `resource_version` | Đúng mục tiêu |
| `provider/account/tenant_ref` | Scope và owner |
| `classification_ref` | Sensitivity theo policy version |
| `effective_audience_before/after` | Thay đổi quyền |
| `detected_at`, `changed_at`, `contained_at` | Timeline |
| `permission_source_ref` | Direct/inherited/CDN/link path |
| `policy_rule/version` | Lý do vi phạm |
| `approved_action_ref` | Authority cho remediation |
| `provider_operation_ref` | API response/trạng thái |
| `verification_method` | Re-read/authorized probe/provider record |
| `known_copy_states` | Downloads, caches, forks, replicas |
| `actual_access_evidence_state` | Observed/not observable/unknown |
| `evidence_protected_ref` | Kho evidence riêng |

### 21.2. Những thứ không nên đưa vào alert

- Raw signed links/anyone-links có bearer token.
- Full CSV export hoặc invoice PDF.
- Active API tokens, cookies, private keys và credentials.
- Customer names/emails/ticket messages trong chat notifications.
- Full HTTP request/response dump, HAR và SQL query results.
- Screenshot chứa nội dung không được phép.
- Chi tiết data của tenant khác chỉ để nêu một case.

### 21.3. Audit event JSON minh họa

~~~json
{
  "event_type": "sharing.public_access_violation",
  "event_ref": "evt-sharing-42",
  "case_ref": "case-sharing-42",
  "asset_ref": "asset-opaque-42",
  "resource_version": "v5",
  "environment": "production",
  "tenant_scope_ref": "tenant-opaque-A",
  "classification": "confidential",
  "rule_ref": "confidential-no-anonymous-access",
  "rule_version": "v3",
  "effective_audience": "anyone_with_link",
  "permission_source": "inherited_parent_link",
  "change_detected_at": "2026-11-30T08:05:00Z",
  "decision": "unauthorized_public_sharing",
  "remediation": "revoke_public_link_request",
  "remediation_status": "pending_verification",
  "actual_external_access": "unknown",
  "evidence_ref": "protected/evidence/42",
  "raw_document_content_logged": false,
  "raw_sharing_link_logged": false
}
~~~

### 21.4. Không biến SIEM thành kho dữ liệu cá nhân thô

Provider audit logs có thể chứa IP, principal, URL hoặc filenames nhạy cảm. Chỉ ingest fields cần cho detection và investigation, hạn quyền truy cập, retention theo purpose, masking an toàn và điều kiện legal hold. SIEM copy retention cần được tính trong data inventory.

### 21.5. Evidence integrity

Dùng protected storage, checksum/signature/audit provenance theo policy. Một digest của file vẫn có thể là linkable metadata, không tự anonymous. Đảm bảo khi evidence thay đổi do bổ sung thông tin, timeline/corrections được ghi rõ thay vì ghi đè lịch sử.

## 22. Retention, deletion và bản sao sau khi thu hồi quyền

### 22.1. Đóng public link không xóa mọi copy

Một file có thể được tải xuống, nằm trong CDN edge cache, search engine preview, browser cache, vendor backups hoặc screenshots. Cần case state riêng cho **active permission fixed**, **known copies assessed**, **retention/deletion pending**.

### 22.2. Các lớp bản sao

~~~mermaid
flowchart TD
  A["Source sensitive asset"] --> B["Public share/link"]
  B --> C["Anonymous viewer/download"]
  B --> D["CDN/search cache"]
  B --> E["External recipient/copy"]
  A --> F["Current object version"]
  F --> G["Noncurrent versions / replicas"]
  E --> H["Vendor backup/export"]
  C --> I["Browser device copy"]
~~~

### 22.3. Thu hồi quyền với source có legal hold

Không tự xóa file gốc hoặc logs cần giữ cho investigation/records. Có thể **restrict access** và giữ dưới hold với owner, review date. Ngược lại, giữ file public lâu hơn vì “đang điều tra” không đúng nếu có thể thu hồi public permission mà vẫn bảo vệ evidence.

### 22.4. Restore và re-sharing

Một backup restore hoặc cloud IaC deployment có thể đưa về public ACL/policy cũ; một scheduled report có thể xuất lại CSV vào shared folder. Cần **restore/change gates** và detection sau deployment/restore. Không coi issue resolved nếu config mang tính lặp lại chưa sửa.

### 22.5. Retention của alert/evidence

Alerts chứa actor refs, tenant refs và log traces có thể là dữ liệu liên quan cá nhân. Áp TTL/review, access controls và deletion obligations phù hợp; không lưu mãi mọi raw access evidence vì “security quan trọng”. Phân biệt legal hold với retention mặc định.

## 23. Automation policy as code: phát hiện, ưu tiên và containment

~~~yaml
public_sharing_monitoring_policy:
  id: public-sharing-alert-v3
  version: 2026-11-30-v1
  owner: platform-security-and-data-governance

  scope:
    providers:
      - approved-object-storage
      - approved-document-collaboration
      - approved-source-control
      - approved-ci-artifact-storage
      - approved-bi-platform
      - approved-api-gateway
    environments: [production, staging, managed-development]
    include_historical_integrations: true

  data_context:
    classification_registry_ref: catalog/data-assets
    purpose_and_recipient_policy_ref: governance/approved-sharing
    classify_derivatives_and_exports: required
    unknown_classification: elevated_review
    no_raw_content_in_alert_payload: true

  detection:
    events:
      - sharing_permission_changed
      - public_link_created_or_updated
      - bucket_or_container_access_changed
      - repository_visibility_changed
      - public_embed_or_report_enabled
      - external_sharing_grant_created
      - asset_content_or_label_changed
      - owner_or_parent_permission_changed
    periodic_reconciliation: required
    inspect_inherited_permissions: true
    inspect_effective_access_not_only_acl: true
    include_cdn_and_public_routing: where_in_scope
    resource_version_guard: required
    provider_scan_failure: status_unknown_and_alert_health

  policy_rules:
    - rule_id: restricted_no_anonymous
      classification: restricted
      forbidden_audiences: [anonymous_internet, anyone_with_link]
      severity: critical_review
      auto_restrict: only_if_preapproved_and_safe
    - rule_id: confidential_no_unapproved_external
      classification: confidential
      forbidden_audiences: [anonymous_internet, anyone_with_link]
      external_sharing_requires: approved_recipient_scope
      severity: high
    - rule_id: internal_broad_access_review
      classification: internal
      forbidden_audiences: [anonymous_internet]
      org_wide_access_requires: purpose_review
      severity: medium_review

  exceptions:
    required:
      - asset_or_version_scope
      - owner
      - purpose
      - approved_audience
      - expiry_or_review_date
      - approver_ref
    no_global_unbounded_suppression: true
    recheck_on_classification_or_permission_change: true

  alert:
    include: [asset_ref, provider_ref, classification, effective_audience,
              owner_ref, rule_ref, first_observed_at, confidence,
              remediation_ref, evidence_protected_ref]
    exclude: [raw_asset_payload, raw_signed_link, raw_credentials]
    dedupe_by: [asset_ref, resource_version, effective_audience, rule_ref]
    case_state_per_target: true

  remediation:
    no_unconditional_delete: true
    validate_current_permissions_and_version: true
    verify_action_authority_and_business_dependencies: true
    prefer_scoped_restrict_or_revoke: true
    preserve_required_security_evidence: true
    verify_effective_access_after_action: true
    known_downloads_or_caches: separate_followup

  operations:
    event_and_scan_coverage_monitoring: true
    connector_health_and_last_success: required
    retention_ref: policies/sharing-alert-evidence
    incident_runbook_ref: runbooks/public-data-exposure
    false_positive_review_ref: governance/sharing-exceptions
~~~

Policy là **DSL minh họa**, không phải cấu hình có thể import trực tiếp vào AWS/SaaS/GitHub/BI. Mỗi adapter phải map rules tới semantics của provider và có tests. Cụm `auto_restrict: only_if_preapproved_and_safe` là yêu cầu thiết kế, không thay runtime authorization.

### 23.1. Rule precedence

- Không có approval không tự được coi là public hợp lệ.
- Hard deny trên restricted personal data có ưu tiên cao hơn exception chung.
- Resource version/classification thay đổi yêu cầu re-evaluate.
- Missing metadata/scan failure → `unknown/review`, không `allow`.
- Public catalog có approval hợp lệ không bị remediator phá.
- Auto-remediation chỉ ở những actions được ủy quyền và có safe rollback/verification plan.

### 23.2. Ngăn tạo thêm dữ liệu trong chính monitoring

A monitoring engine không cần tải full dataset để lập alert “object confidential now public”. Nếu content inspection thật sự cần, chỉ đọc/scanning trong restricted environment, ghi classification signal thay raw samples. Không gửi content tới third-party AI scanner ngoài recipient contract.

## 24. Pseudocode detector và reconciliation loop

### 24.1. Một vòng kiểm tra asset

~~~text
function evaluatePublicSharing(assetRef, trigger):
    asset = inventory.resolve(assetRef)
    if asset.missing:
        openCoverageGap(assetRef, "ASSET_NOT_IN_CATALOG")
        return

    providerState = adapter(asset.provider).readPermissionsAndRoutes(
        resource=asset.resourceRef,
        expectedAccount=asset.accountRef,
        expectedEnvironment=asset.environment
    )

    if providerState.unknownOrIncomplete:
        markEffectiveAudienceUnknown(asset, providerState.reason)
        scheduleReconciliation(assetRef)
        return

    classification = classificationRegistry.resolve(
        source=asset.sourceRef,
        contentVersion=providerState.version,
        derivedCopyRef=asset.derivedCopyRef
    )

    if classification.unknown:
        openClassificationReview(assetRef)

    audience = effectiveAccessEvaluator.evaluate(
        providerState.directGrants,
        providerState.inheritedGrants,
        providerState.accountPolicies,
        providerState.publicRoutes,
        providerState.blockingControls,
        providerState.expiryConstraints
    )

    decision = sharingPolicy.decide(
        asset=asset,
        classification=classification,
        effectiveAudience=audience,
        approvedExceptions=approvalRegistry.activeFor(asset, providerState.version)
    )

    saveMinimalAssessment(assetRef, providerState.version, decision)

    if decision.violationOrUncertain:
        caseRef = alerts.upsertByDedupeKey(
            assetRef, providerState.version, audience, decision.ruleId
        )
        routeToOwner(caseRef, decision.ownerRef, decision.severity)
        if decision.preapprovedSafeContainment:
            remediationQueue.enqueueWithVersionGuard(caseRef, providerState.version)
~~~

Pseudocode dùng abstractions, không phải thư viện có sẵn. Trên hệ thật cần auth/ACL tới provider, pagination, eventual consistency, policy validation, retries, event idempotency và metrics.

### 24.2. Event path và scan path dùng chung engine

Một event `folder_public` kích hoạt re-evaluation cho các child assets chịu ảnh hưởng. Periodic scan cũng gọi `evaluatePublicSharing` để phát hiện event bị mất. Tránh hai engines ra hai kết luận severity khác nhau vì dùng policy versions khác nhau.

### 24.3. Reconciliation không chỉ xóa alert vì asset biến mất

Một asset bị xóa khỏi public view có thể đã được move hoặc copied; API 404 cũng có thể do missing permission hoặc wrong workspace. Reconcile resource identity, action log, copies và provider semantics trước khi đánh dấu resolved.

### 24.4. Không mù quáng thử truy cập anonymous bằng download

Việc kiểm tra thực địa có thể giúp xác nhận reachability, nhưng cần có thẩm quyền, scope và không tạo thêm exposure/data copy. Với dữ liệu nhạy cảm, ưu tiên effective permission evaluation hoặc dùng synthetic canary asset/test URL có hành vi tương tự; ghi confidence rõ khi không thể verify actual access.


## 25. SLO, chỉ số vận hành và giới hạn của metrics

Một hệ thống alert không hiệu quả nếu dashboard có nhiều cảnh báo nhưng không chứng minh được **bao phủ đúng tài sản, phát hiện đủ nhanh, giảm public access và tránh báo cáo sai**.

### 25.1. Các chỉ số cần tách riêng

| Metric | Định nghĩa cần rõ | Không được suy |
|---|---|---|
| `eligible_assets` | Số assets nằm trong scope monitoring | Không phải mọi tài sản của tổ chức |
| `inventory_coverage` | Tài sản có metadata và provider binding | Không phải đã scan mọi copies |
| `effective_access_coverage` | Assets được đánh giá quyền hiệu lực | Không tự chứng minh API reachability |
| `classification_coverage` | Assets có nhãn đã review | Unknown không phải public |
| `event_ingestion_lag` | Thời gian event tới collector | Không đồng nghĩa detection lag toàn hệ |
| `last_successful_scan_age` | Độ cũ kết quả provider scan | Không đo access đã xảy ra |
| `time_to_detect` | Từ mốc change/evidence tới alert | Có thể không biết event timestamp |
| `time_to_triage` | Từ alert tới owner review | Không phải time to contain |
| `time_to_contain` | Từ detection tới quyền bị hạn chế đã xác minh | Không chứng minh copies đã xóa |
| `verification_completion_rate` | Cases có evidence cho action | Không phải all-bytes erased |
| `alert_precision` | Tỷ lệ alerts có vi phạm thật trong mẫu đã review | Không đo recall |
| `false_negative_findings` | Vụ bỏ sót được tìm từ kiểm thử/incident | Không biết mọi trường hợp bỏ sót |
| `unauthorized_external_shares` | Số public/external grants ngoài policy | Không phải confirmed downloads |
| `pending_copy_followups` | Caches/exports/replicas chưa đối soát | Không phải lỗi remediation bản active |
| `expired_exceptions` | Exceptions đến hạn review | Không tự là breach |
| `sensor_health` | Adapter errors, gaps, throttling | Không phải asset private |

### 25.2. Mẫu số phải thống nhất

Đừng tính “99,9% compliance” khi chỉ scan 100 assets đã đăng ký nhưng 10.000 assets chưa inventory. Nên công bố **in-scope asset count, scanned/evaluable count, unknown count và excluded provider types**. Đừng dùng raw customer IDs/URLs làm metric labels khiến cardinality cao và logs rò dữ liệu.

### 25.3. Precision và recall trade-off

Tối ưu để ít alert có thể làm bỏ sót confidential assets. Tối ưu phát hiện mọi link có thể tạo alert storm. Dùng synthetic controlled exposures, historical cases đã được phép và sampling review để đánh giá detection. Các metrics không thể chứng minh tuyệt đối “không bao giờ lộ”.

### 25.4. Phân biệt prevent, detect và respond

- **Prevention:** tỷ lệ public grants bị chặn trước khi effective.
- **Detection:** tỷ lệ synthetic exposures được phát hiện trong test scope.
- **Containment:** thời gian quyền bị giảm/thu hồi, có recheck.
- **Impact investigation:** truy cập/bản sao thật được đánh giá.
- **Governance:** exceptions/owners/retention và policy drift.

Một prevention gate có thể chặn public link nhưng vẫn tạo alert audit; đây không phải hai breaches.

## 26. Ma trận kiểm thử Public sharing alert

### 26.1. Kiểm thử effective audience, approval và classification

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Intended public catalog | Asset labeled public, approval/version active | Không incident, monitor |
| Confidential anyone-link | Support export mở link | High alert |
| Restricted anonymous object | DB dump có effective anonymous read | Critical triage |
| Internal org-wide | Whole organization read | Review theo purpose, không nhầm anonymous |
| External named recipient | Approved partner | Scoped exception |
| External domain grant | Permission cấp cả domain không duyệt | Broad external alert |
| Unknown classification | Object anonymous, catalog thiếu | Elevated review |
| Classification escalated | Public asset đổi từ public → confidential | Re-evaluate and alert |
| Content changed | File catalog bị overwrite thành PII | Alert dù permission không đổi |
| Exception expired | Public link vẫn effective | Re-evaluate/alert |
| Exception wrong version | Approved V1, object V2 | Không áp approval cũ |
| Approval wrong tenant | Tenant B dùng exception của A | Deny/alert |
| Approval wrong action | Cho viewer nhưng share editor | Alert |
| Inherited folder permission | File-level không public | Effective access alert |
| Public parent newly created child | File upload mới vào folder anyone-link | Alert nếu nhạy cảm |
| Global public block effective | ACL có grant nhưng deny hoạt động | Classification đúng; không false confirmed reachability |
| Public CDN path | Storage private, edge public | Alert theo audience/purpose |
| Signed URL within TTL | URL cho download nếu biết | Tính risk theo token/recipient/expiry |
| Expired signed URL | Token không còn khả năng dùng | Không tiếp tục coi current effective access như cũ |
| Unlisted public URL | Không search-indexed | Vẫn detect access risk |
| Private file with public cached copy | Source permissions private, CDN còn | Pending copy/remediation |
| File renamed | `secret.csv` → `public.csv` | Classification không thay chỉ từ tên |
| Rare aggregate | Dashboard 1-record group | Privacy review |
| Stable hashed identifiers | Anonymous report linkable | Không gọi anonymous |

### 26.2. Kiểm thử event pipeline và scans

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Permission event valid | Signed/verified provider event | Ingest and evaluate |
| Forged webhook | Sai chữ ký/nguồn | Reject |
| Wrong workspace | Event từ account khác | Reject/mapping review |
| Duplicate event | Provider gửi lại | Idempotent alert |
| Out-of-order | Old public event sau private change | Resource version guard |
| Event missed | Collector tắt trong 30 phút | Periodic scan phát hiện |
| API quota | Provider trả rate limit | Backoff + coverage health |
| Provider outage | Permission API không trả | Unknown not safe |
| Partial pagination | Asset list nhiều trang | Không bỏ sót |
| Permission denied | Adapter thiếu quyền audit | Coverage gap alert |
| Parent ACL change | Child asset không có event | Cascade/reconcile effective access |
| New provider account | Chưa register | Discovery/onboarding trigger |
| Historical account | Đã offboard vẫn có assets | Inventory follow-up |
| Deleted asset event | Object 404 | Không coi deletion mọi copies đã xác minh |
| Resource version race | Permissions đổi trong khi scan | Re-evaluate/current state |
| Content DLP scanner failure | Không scan được encrypted object | Unknown classification review |
| Stale classification cache | Label cũ trên version mới | Refresh policy decision |
| Scan-only synthetic exposure | Tạo public test file trong isolated env | Alert arrives per service objective |

### 26.3. Kiểm thử alert, routing và suppression

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Missing owner | Asset không có owner | Route triage steward |
| Dedup same issue | 10 events cho một link | Một active case, đủ event evidence |
| Reopened permission | Private rồi public lại | New/reopened incident |
| Public folder 1.000 files | Parent share changes | Group case + sensitive children |
| False-positive approval | Known public doc approved | Suppress only within scope |
| Unbounded exception | Rule disabled forever | Governance test fail |
| Exception expired | Đã hết hạn | Alert/review |
| Severity classification | Restricted vs internal | Priority khác nhau |
| Low-confidence reachability | Metadata có grant + deny | Không claim confirmed public |
| No access logs | Unknown actual access | Không claim zero downloads |
| Raw token in alert payload | Signed URL in notification | Test fail, redact |
| Cross-tenant alert access | Tenant A xem case B | Deny |
| Actor changed to service | Event actor service account | Không quy kết cá nhân |
| Action link exposed | Protected console link không auth | Test fail |

### 26.4. Kiểm thử auto-remediation và copies

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Scoped revoke | Confidential anyone-link, approved action | Permission removed |
| Wrong account/resource | Alert target mismatch | Deny |
| Stale alert | Object changed owner/version | No blind mutation |
| Business public site | Public approval active | Không auto-private |
| Active legal hold | Sensitive evidence cần giữ | Restrict access, không xóa content |
| Read-only responder | Identity thiếu mutate rights | Escalate, no admin bypass |
| Provider delete returns 202 | Async workflow | Not verified yet |
| Permission revoke success | Provider ACK | Re-read effective access |
| Inherited permission remains | File ACL revoked, parent public | Incident still open |
| CDN cache remains | Origin private, old edge copy | Copy-specific follow-up |
| Git secret | Secret đã public qua history | Rotate and assess forks/history |
| Versioned object | Latest private, older version public | Review all scoped versions |
| External downloaded CSV | Link revoked | Không claim recipient copy deleted |
| IaC redeploy | Public ACL quay trở lại | Alert again + root-cause fix |
| Backup restore | Old public config restored | Restore gate and scan |
| Monitoring policy outage | Engine không load rules | Fail safely/coverage alert |
| Partial remediation | Public read revoked, public write còn | Explicit partial |
| Tenant shared bucket | Auto-private cả bucket gây outage | Granular action/review |
| Repeated remediation | Duplicate queue message | Idempotent per target/version |
| Incident evidence | Auto-delete before hold review | Prohibited |
| Alert closed with unknown copies | Case claimed all clear | Fail unless closure semantics scoped |

### 26.5. Synthetic test fixture

~~~yaml
public_sharing_test_fixture:
  environment: isolated-security-test
  provider_ref: fake-object-and-collaboration-provider
  policy_ref: public-sharing-alert-v3

  assets:
    - asset_ref: ASSET-TEST-CONFIDENTIAL-A
      tenant_ref: TENANT-TEST-A
      classification: confidential
      source_marker: SYNTHETIC_CONTACT_DATA
      permission: anyone_with_link
      approval_ref: none
    - asset_ref: ASSET-TEST-CATALOG
      classification: public
      permission: anonymous_read
      approval_ref: valid-public-catalog-v1
    - asset_ref: ASSET-TEST-CHILD
      classification: restricted
      direct_permission: restricted
      inherited_permission: anonymous_read
      parent_ref: PARENT-TEST-PUBLIC
    - asset_ref: ASSET-TEST-EDGE
      classification: confidential
      origin_permission: private
      cdn_route: public
    - asset_ref: ASSET-TEST-UNKNOWN
      classification: unknown
      permission_api: unavailable

  expected:
    confidential_a: high_alert
    catalog: no_incident
    inherited_child: critical_review
    edge: high_alert
    unknown: coverage_review
    raw_synthetic_marker_in_alert: false
    raw_public_link_in_log: false
    actual_external_access_claim_without_evidence: false
    remediation_does_not_delete_source_data: true
~~~

Dùng synthetic content/credential vô hiệu trong **test account do tổ chức kiểm soát**, không cố “thử public exposure” với customer production để chứng minh detector.

## 27. Cloud/SaaS-specific verification checklist

### 27.1. Object storage

- Resolve account/project, region, bucket/container, object/version.
- Kiểm resource ACL, bucket policies, inherited IAM và blocking controls.
- Xác định static hosting, edge/CDN, proxy routes và signed links trong scope.
- Review object copies, replicas, lifecycle và exported downloads.
- Re-read effective audience sau remediation.
- Không tuyên bố physical deletion từ permission revoke.

### 27.2. Collaboration SaaS

- Kiểm file, parent folder/shared drive/site permissions.
- Phân biệt named users, external domains, org-wide, anyone-link và published.
- Verify share link tokens/expiration hoặc audience semantics nhưng không log raw link.
- Xem user/group memberships, access inheritance và external guests.
- Review downloaded copies, sync clients và delegated sharing nếu có bằng chứng.
- Report provider permissions API access gaps.

### 27.3. Source control/CI

- Repo visibility, branches, tags, commit history, forks và mirrors.
- Secrets/test fixtures trong commits, artifacts, release attachments và CI logs.
- Revoke/rotate real credentials, không chỉ xóa commit HEAD.
- Review repository purpose/owner để không auto-private public SDK.
- Kiểm CI provider artifacts và downstream package/container registries.

### 27.4. API/BI

- Authn/authz, tenant isolation, anonymous routes, public embeds/guest access.
- Data projection, drill-through, exports, query parameters và cache controls.
- Phân biệt purpose-approved public aggregate với row-level PII exposure.
- Test bằng synthetic resource và authorized probe; không khai thác tài nguyên thật.
- Revalidate CDN/API gateway and direct-backend paths theo trust model.

### 27.5. Monitoring-as-a-vendor

Nếu dùng DLP/CSPM/CASB/SaaS scanning provider, chính **provider monitoring** có thể nhận metadata, filenames, content samples hoặc copies. Đánh giá DPA, data minimization, retention, subprocessors, region và quyền truy cập evidence. Không vì giám sát bảo mật mà tự gửi dữ liệu bí mật tới một recipient chưa được phê duyệt.


## 28. Case study: phát hiện public sharing trong nền tảng thương mại đa tenant

### 28.1. Bối cảnh

Một nền tảng thương mại có tenant A/B, ứng dụng khách hàng, support SaaS, BI, object storage, Git repositories, CI/CD, CDN và external delivery partners. Chính sách chung: customer data thuộc `confidential/restricted` không được công bố cho anonymous Internet; chia sẻ ngoài với partner phải có approval, scope và retention.

~~~mermaid
flowchart TD
  A["Customer and order sources"] --> B["Support CSV exports"]
  A --> C["BI dashboards"]
  A --> D["Invoice PDFs / object store"]
  B --> E["Collaboration SaaS folder"]
  C --> F["Public embed/guest link"]
  D --> G["CDN / signed links"]
  H["Developer repository"] --> I["CI artifacts / logs"]
  E --> J["External recipient copies"]
  G --> K["Browser / cache copies"]
  L["Monitoring events"] --> M["Effective-access evaluator"]
  N["Data catalog + approved audiences"] --> M
  E --> L
  F --> L
  G --> L
  I --> L
  M --> O["Risk & case management"]
~~~

### 28.2. Mười hai tình huống

**A — Anyone-link ở folder cha:** File `customer_support_export.csv` có direct permission chỉ support team nhưng parent folder đã bật anyone-with-link để chia sẻ tài liệu onboarding.

**B — Upload file mới vào folder công khai:** Một tuần sau, developer upload CSV nhạy cảm mới. Không có event “permission changed” tại file mới.

**C — Bucket private, CDN public:** Invoice objects bị hạn chế ở storage nhưng CDN route không kiểm request authorization với cùng semantics.

**D — Signed URL bị copy vào ticket:** URL tải báo cáo cá nhân có thời hạn; nhân viên dán vào ticket hệ thống ngoài tổ chức để nhờ hỗ trợ.

**E — Public dashboard drill-through:** BI report tổng hợp bán hàng được approve public, nhưng nút download underlying rows mở transaction-level customer IDs.

**F — Source code repo chuyển public:** Repository vốn private chứa fixture cũ lấy từ production và một credential có hiệu lực trong Git history.

**G — Không có access logs:** Detector thấy confidential object public trong một khoảng thời gian, nhưng provider không có đủ logs để xác nhận ai đọc.

**H — False positive về higher-level deny:** Bucket ACL có public grant nhưng provider account policy chặn anonymous access hiệu lực; detector nhìn ACL đơn lẻ gán “confirmed public leak”.

**I — Owner hợp lệ công bố catalog:** Marketing public product catalog đúng purpose/approval, nhưng automated remediator chuẩn bị private toàn parent bucket.

**J — Tenant crossing:** Service account tenant A có quyền tạo shared link cho asset chứa A+B records do export query thiếu tenant filter.

**K — AI/DLP scanner nhận bản copy:** Monitoring integration tự upload full CSV nhạy cảm tới third-party scanner để tìm email.

**L — Restore regression:** Sau khi containment, một IaC rollback đưa public bucket policy cũ trở lại; child files tiếp tục được phục vụ.

### 28.3. Nhiệm vụ thực hành

1. Xác định tài sản, source label, purpose và approved audience cho A–L.
2. Lập bảng direct vs inherited vs CDN/public API effective access.
3. Với A/B, thiết kế phát hiện khi parent permission thay và khi upload child mới.
4. Với C, giải thích vì sao origin private không tự làm CDN path private.
5. Với D, phân biệt tokenized link exposure với external access/download đã quan sát.
6. Với E, đề xuất kiểm tra output classification và drill-through/export controls.
7. Với F, thiết kế incident plan cho secret rotation, Git history và forks.
8. Với G, viết wording báo cáo trung thực khi actual access unknown.
9. Với H, phân biệt configured public grant và effective reachability.
10. Với I, xây exception/version guard cho valid public catalog.
11. Với J, đề xuất tenant/row scope checks ở export service và alert.
12. Với K, chọn giải pháp tối thiểu hóa content cho scanner.
13. Với L, thiết kế periodic reconciliation và infrastructure policy gate.
14. Xây alert JSON gồm owner, classification, audience, evidence ref và status.
15. Viết policy YAML cho restricted/confidential/public assets.
16. Đề xuất kịch bản auto-remediation không làm mất business data.
17. Thiết kế ít nhất 25 positive/negative tests.
18. Nêu những gì còn tồn tại sau khi đã thu hồi public permission.
19. Định nghĩa `first_observed_at` và `contained_at`, phân biệt real exposure window.
20. Soạn báo cáo ngắn cho privacy/security mà không tự nói đã có exfiltration.

### 28.4. Hướng giải tham khảo

| Case | Tín hiệu và mức hiểu | Hành động ưu tiên |
|---|---|---|
| A | Inherited anyone-link ngoài purpose | Re-evaluate child, revoke scoped grant |
| B | New content on existing public parent | Upload/classification event + scan |
| C | CDN public despite private origin | Edge authorization containment |
| D | Capability URL đã ra ngoài | Revoke/expire link, assess recipients/access |
| E | Public aggregate nhưng raw drill-through | Restrict underlying export, review report |
| F | Secrets và fixture trong history | Rotate secrets, review public copies |
| G | Exposure possible, access unknown | No zero-download claim |
| H | Grant blocked by effective deny | Downgrade reachability claim, still review config |
| I | Intended public asset | Keep approved sharing; prevent unsafe auto-private |
| J | Mixed-tenant data export | Contain, verify actual scope and access |
| K | Monitoring created new external copy | Stop DLP upload, recipient governance |
| L | IaC policy reverted | Fix source configuration + re-detect |

### 28.5. Báo cáo minh họa cho một case

~~~yaml
public_sharing_case_summary:
  case_ref: CASE-PUBLIC-SHARING-42
  asset_ref: ASSET-SUPPORT-EXPORT-A
  source_ref: customer-support-data
  tenant_scope_ref: TENANT-TEST-A
  classification: confidential
  affected_surface: collaboration_file
  effective_audience_before: anyone_with_link
  permission_source: inherited_parent_folder
  detection_method:
    - provider_permission_event
    - effective_access_reconciliation
  evidence:
    public_access_configured: true
    controlled_reachability_verified: not_performed_for_sensitive_data
    external_download_observed: unknown
    permission_change_time: provider_reported
  remediation:
    approved_action: revoke_parent_anyone_link
    provider_action: acknowledged
    effective_audience_after: approved_support_group
    verification_state: passed_for_current_permissions
  copies:
    known_downloads: unknown
    vendor_cache: review_required
    backups: governed_by_storage_retention
  state: active_access_contained_copy_review_pending
  owner_ref: data-protection-and-platform-team
  evidence_protected_ref: protected/evidence/42
  no_raw_export_in_case: true
~~~

Kết luận này **không** có nghĩa mọi bản sao đã biến mất, cũng không khẳng định bên thứ ba đã download nếu không có evidence.

## 29. Runbook ứng phó Public sharing alert

### 29.1. Bước 1 — Triage nhanh và xác minh tín hiệu

Xác minh resource/account/tenant, current classification, owner, audience và permission source. Tách config event, effective permission và actual access. Khi provider adapter bị lỗi, không tự đóng alert; tạo coverage gap và retry/escalation.

### 29.2. Bước 2 — Containment theo thẩm quyền

- Thu hồi public link hoặc external grant ngoài policy nếu được phép.
- Với object storage/CDN, xử lý đúng edge/origin path và copies liên quan.
- Với public repo secret, revoke/rotate credential theo incident policy.
- Với shared folder, cân nhắc impact tới legitimate public content.
- Không tự xóa source data, DR snapshot hoặc evidence đang hold.
- Không dùng root/superuser rộng chỉ để “sửa nhanh” nếu có scoped remediation identity.

### 29.3. Bước 3 — Ước lượng phạm vi và tác động

Dùng source labels, data categories, estimated record counts, tenant scopes, sharing duration và logs có giá trị. Nếu không xác định được exposure start, báo mốc **earliest known/first observed** và khoảng uncertainty. Không tự khẳng định exfiltration khi chỉ có grant.

### 29.4. Bước 4 — Đối soát bản sao và bên nhận

Xem known downloads, repo forks, CDN caches, signed links, vendor exports, object versions/replicas và backups. Những bản chưa thể xác minh phải có owner và status pending. Không kéo toàn bộ raw dataset vào case management.

### 29.5. Bước 5 — Root-cause và regression

- Tại sao asset không được classify trước share?
- Vì sao parent folder vốn public hoặc IAM grant quá rộng?
- Có missing approval, expired exception hay content overwrite?
- Gateway/API có authorization gap không?
- Đã có event bị mất hoặc scan coverage gap?
- IaC/restore có tự mở lại public access?
- Detection có nhầm effective deny thành confirmed reachability?
- Auto-remediation có gây outage hay xóa nhầm data?
- Cần sửa permission templates, deployment gates, DLP, CI artifact policy hay user education?

### 29.6. Bước 6 — Kết thúc case trung thực

~~~text
signal detected
  -> verify resource, ownership, classification, effective access
  -> contain unauthorized audience under approved authority
  -> verify current access on each relevant path
  -> assess observed access and known copies
  -> document residual uncertainties/retention exceptions
  -> fix root cause and add regression tests
  -> close active-exposure phase, track remaining copy tasks
~~~

Một incident có thể chuyển `ACCESS_CONTAINED` nhưng vẫn `COPY_RECONCILIATION_PENDING`. Báo cáo timeline, data types, verified audience change và unresolved uncertainties, không chỉ “fixed”.

### 29.7. Điều phối incident theo mức rủi ro

Không áp cùng escalation cho product catalog đã phê duyệt và restricted database dump public. Nhưng với data nhạy cảm/credential có khả năng người ngoài đọc, phải có luồng containment khẩn cấp theo policy thực, cùng security/privacy/legal stakeholders khi thích hợp.

## 30. Sai lầm phổ biến khi giám sát chia sẻ công khai

| Sai lầm | Tác động | Cách khắc phục |
|---|---|---|
| Public = một boolean | Không phân biệt anyone-link/external/org-wide | Effective audience taxonomy |
| Xem file-level ACL là đủ | Bỏ qua inherited grants | Parent/group permission graph |
| Bucket private = dữ liệu không public | CDN/website route vẫn phục vụ | Edge/origin checks |
| Xem grant là confirmed download | Overclaim incident | Tách exposure/access evidence |
| Không có logs = chưa ai đọc | Kết luận thiếu cơ sở | Unknown access status |
| URL khó đoán = private | Link được forward/log | Capability/recipient review |
| Signed URL hết hạn = chưa lộ | Có thể đã tải trước | Time window/copy assessment |
| Tất cả external sharing đều trái phép | False positives/breaks business | Approved recipient contract |
| Tất cả public đều sự cố | Alert storm | Purpose/approval/version |
| Tắt rules vì nhiều false positives | Blind spots | Better labeling/dedupe/suppression |
| Suppress toàn rule mãi mãi | Không phát hiện thay đổi mới | Scoped expiring exceptions |
| Không quét asset mới trong public folder | Missing inherited exposure | Content event + reconciliation |
| Chỉ dựa vào cloud audit events | Event loss/gap | Periodic scans |
| Connector lỗi trả empty = private | Silent false negative | Unknown/health alerts |
| DLP regex không thấy PII = safe | Bỏ pseudonymous/hidden data | Provenance and classification |
| Dùng file name để suy mức nhạy cảm | Classification sai | Source/content lineage |
| Hash IDs là anonymous | Re-identification risk | Linkability analysis |
| Scan bằng cách tải full file vào SIEM | Giám sát tạo bản sao mới | Metadata-first, scoped scanning |
| Alert chứa signed URL | Gây thêm exposure | Protected resource reference |
| Alert có screenshot raw data | Phát tán PII trong ticket | Minimal evidence |
| Auto-delete file bị lộ | Phá data/evidence | Contain access, separate deletion |
| Auto-private whole bucket | Outage public catalog | Dependency/approval guards |
| Chỉ test latest version | Old versions/replicas còn | Version-aware inventory |
| Gỡ public ACL nhưng parent còn public | False remediation | Verify effective audience |
| Không kiểm CDN cache | Old data vẫn được phục vụ | Cache follow-up |
| Git chỉ xóa file ở HEAD | History/forks còn | Rotation and copy assessment |
| Không reset credentials | Token còn hợp lệ sau revoke link | Rotate/revoke secret |
| Lấy actor event làm người gây lỗi | Sai quy trách nhiệm | Audit provenance/context |
| Một case đóng = tất cả copies hết | False closure | Per-target states |
| Không review retention của evidence | SIEM giữ PII vô hạn | Scoped evidence lifecycle |
| Không test IaC rollback | Public ACL tái mở | Change/restore gates |
| Chỉ đo số alerts | Không biết coverage/timeliness | SLO và denominator rõ |
| Không test tenant isolation | Cross-tenant case and remediation | Tenant-scoped positive/negative tests |
| Coi all-authenticated là public Internet | Misclassification | Audience semantics |
| Dùng HEAD success là full exposure proof | Protocol/path mismatch | Accurate verification method |

## 31. Checklist triển khai Public sharing alert

### 31.1. Inventory và policy

- [ ] Có asset catalog gồm source, derived copies và recipients.
- [ ] Mỗi asset có classification, purpose, owner, tenant/environment.
- [ ] Mỗi permission/share mechanism có effective audience rõ.
- [ ] Phân biệt anonymous, anyone-link, org-wide, external-domain, named recipient.
- [ ] Có approval/exception theo asset/version/purpose/action và ngày review.
- [ ] Có scope cho object versions, replicas, parent folders và public routes.
- [ ] Không dựa filename hoặc `public=true` duy nhất để phân loại.
- [ ] Có review PII, credentials, free-text, stable IDs và small-group reports.
- [ ] Không gọi pseudonymized/hashed data là anonymous nếu chưa đánh giá.

### 31.2. Detection và sức khỏe hệ thống

- [ ] Thu thập provider events về permission/public link/repo visibility.
- [ ] Verify webhook/provider identities và chống replay.
- [ ] Có periodic reconciliation và version-aware evaluation.
- [ ] Quét effective access thay vì chỉ file-level ACL.
- [ ] Bao phủ parent permissions, CDN/static website, public embeds và APIs.
- [ ] Kiểm các thay đổi content/classification của asset đang public.
- [ ] Scan child mới đưa vào parent folder đã public.
- [ ] Duy trì coverage cho cloud accounts, regions, SaaS workspaces và historical integrations.
- [ ] Sensor outage/API throttling trả unknown/coverage alert.
- [ ] Data scanner có quyền tối thiểu và không lưu raw content ngoài scope.
- [ ] Synthetic exposures được dùng để test detection latency và false negatives.
- [ ] Có dedup, suppression có hạn và group parent incidents.
- [ ] Alert schema không chứa raw signed links, tokens hoặc customer records.

### 31.3. Triage và containment

- [ ] Alert có owner, policy rule, asset ref, effective audience, confidence và next action.
- [ ] Severity dựa classification, scope, reachability, approval và blast radius.
- [ ] Không suy actual access/exfiltration từ public grant duy nhất.
- [ ] Có kỹ thuật phân biệt allowed public catalog với unauthorized sharing.
- [ ] Tài khoản remediation least privilege, target/version guard.
- [ ] Auto-remediation được phê duyệt và không phá hệ public hợp lệ.
- [ ] Ưu tiên revoke/restrict permission trước; deletion là workflow riêng.
- [ ] Secrets exposed được rotate/revoke theo incident policy.
- [ ] Sau khi sửa, verify effective access trên các đường liên quan.
- [ ] Không đóng case khi inherited grants/CDN routes vẫn public.
- [ ] Known downloads, caches, forks và vendor copies được đánh giá.
- [ ] Không xóa evidence hoặc data đang hold trái thẩm quyền.
- [ ] Có escalation/owner cho unknown/pending copy tasks.

### 31.4. QA, audit và lifecycle

- [ ] Test anonymous/anyone-link/external/org-wide theo provider semantics.
- [ ] Test bucket ACL blocked by higher-level deny.
- [ ] Test private origin + public CDN distribution.
- [ ] Test parent folder inheritance và new child upload.
- [ ] Test repository public flip, Git history và CI artifact exposure.
- [ ] Test BI public embed, drill-through và underlying data exports.
- [ ] Test spoofed events, duplicates, out-of-order và stale versions.
- [ ] Test wrong tenant/account/region ở sensor và remediator.
- [ ] Test classification escalation/content overwrite khi permission không đổi.
- [ ] Test pending API mutation và re-read effective access.
- [ ] Test IaC deployment, restore và scheduled export tái tạo public permission.
- [ ] Evidence metadata-only, protected access, tamper checks và retention.
- [ ] Metrics có coverage denominator, unknown count, detection/containment lag.
- [ ] Reports phân biệt configured exposure, reachability, observed access/download.
- [ ] Có change-review khi provider API, DLP rules, sharing policy hoặc data label đổi.
- [ ] Có runbook, privacy/security communication và case closure semantics rõ.

## 32. Tổng kết: cảnh báo tốt phải gắn với quyền truy cập thực và dữ liệu cần bảo vệ

**Public sharing alert** giúp nhận diện khi dữ liệu bị công bố cho một audience rộng hơn nhu cầu hoặc thẩm quyền. Để hoạt động đúng, hệ thống cần **data inventory và classification**, **đánh giá effective access qua nhiều lớp**, **signals thời gian thực kết hợp reconciliation**, **severity theo rủi ro** và **containment có kiểm soát**.

~~~text
Data inventory + classification + purpose
  -> approved audience and sharing exception
  -> cloud/SaaS/repo/API events + periodic reconciliation
  -> effective access and content-risk evaluation
  -> scoped alert with owner, confidence, minimal evidence
  -> authorized containment and post-action verification
  -> access/copy/retention assessment
  -> root-cause correction, regression tests and truthful report
~~~

**Điểm cần ghi nhớ:** **Cấu hình mở quyền không tự chứng minh đã có người đọc**, và **thu hồi quyền không xóa mọi bản sao đã phát tán**. Ngược lại, việc tài sản “không có trong kết quả quét” cũng không tự chứng minh an toàn nếu connector, catalog hoặc classification thiếu bao phủ. Thiết kế đáng tin là thiết kế biết **đã xác minh điều gì, còn chưa biết điều gì, ai chịu trách nhiệm cho phần còn lại**, bảo vệ đúng dữ liệu nhạy cảm và không phá những nội dung được phép công bố.









