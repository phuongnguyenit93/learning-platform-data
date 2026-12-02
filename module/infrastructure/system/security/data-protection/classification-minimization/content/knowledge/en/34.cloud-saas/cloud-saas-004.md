# Cloud DLP

## 1. Cloud DLP là gì?

**Cloud Data Loss Prevention (Cloud DLP)** là tập hợp **chính sách, cơ chế phát hiện và hành động bảo vệ** nhằm giảm nguy cơ dữ liệu nhạy cảm bị **lưu ở sai nơi, chia sẻ quá rộng, tải xuống, xuất ra bên nhận không được phép hoặc sử dụng ngoài mục đích** trong môi trường cloud/SaaS. Cloud DLP có thể phân tích **nội dung (content), nhãn phân loại, metadata, quyền chia sẻ, danh tính người thực hiện, thiết bị, nguồn–đích và ngữ cảnh hành động** để quyết định **cho phép, cảnh báo, yêu cầu xác nhận, hạn chế, cách ly, xóa quyền chia sẻ hoặc chặn** khi nền tảng có khả năng thực thi tương ứng.

Ví dụ: một nhân viên vô tình chia sẻ spreadsheet chứa **số điện thoại, địa chỉ, dữ liệu khách hàng** từ workspace doanh nghiệp cho một email cá nhân bên ngoài. Cloud DLP có thể phát hiện file thuộc nhãn **CONFIDENTIAL/personal_contact**, xác minh recipient/domain và policy, rồi **chặn external share hoặc thu hồi quyền chia sẻ**, đồng thời ghi bằng chứng tối thiểu. Điều này chỉ có ý nghĩa khi kiểm soát được **đúng tenant, tệp, version, link, quyền sở hữu, đường API và thời điểm chia sẻ**. Một thông báo “DLP scan passed” không chứng minh mọi bản sao hoặc lối truyền dữ liệu khác đều đã được kiểm soát.

Bài **“Cloud DLP”** thuộc chương **Cloud và SaaS** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Do đó Cloud DLP phải được hiểu như **một điểm thực thi của data governance**, không là sản phẩm quét pattern đơn lẻ.

**Nguyên tắc trung tâm:** **Cloud DLP hỗ trợ phát hiện và ngăn luồng dữ liệu không phù hợp; nó không tự thay thế phân loại tại nguồn, IAM/authorization, purpose limitation, encryption, retention, erasure hay kiểm soát dữ liệu trong ứng dụng.** Để bảo vệ có trách nhiệm, phải biết **dữ liệu gì, thuộc ai, cho mục đích nào, đang ở bản sao nào, gửi tới đâu và bên nào thực sự có quyền thực thi**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **Cloud DLP, CASB, SSE, SSPM, CSPM, cloud-native data discovery, IAM, classification và encryption**.
2. Lập **cloud data inventory và lineage** cho SaaS documents, mail, object storage, database export, logs, AI/RAG, backup và bản sao dẫn xuất.
3. Xác định **nhãn/category có nguồn thẩm quyền**, content fingerprints, contextual signals và độ tin cậy của kết quả phát hiện.
4. Thiết kế chính sách **actor–action–resource–tenant–purpose–recipient–classification** thay vì chặn bằng regex đơn giản.
5. So sánh **API-based scanning, inline inspection, event-driven controls, storage-native scanning** và các giới hạn đường truyền.
6. Kiểm soát **external sharing, public links, guest access, download, sync, SaaS exports, cloud buckets, service accounts và shadow SaaS** theo khả năng thật của nền tảng.
7. Chọn hành động **allow, monitor, coach, require approval, remove sharing permission, quarantine, block, redact/tokenize** đúng ngữ cảnh.
8. Xử lý **false positives/negatives, dữ liệu mã hóa/nén/không đọc được, scan latency và race condition**.
9. Phân biệt **DLP detection, remediation acknowledged, actual access revoked và verified disposition**.
10. Thiết kế **policy-as-code, pseudocode enforcement, kiểm thử, metrics, incident response và review workflows**.
11. Áp **retention, legal hold, deletion, backup và AI provider boundary** cho dữ liệu đã được Cloud DLP phát hiện.
12. Đánh giá **hiệu quả kiểm soát lẫn tác động tới hoạt động hợp lệ**, thay vì chỉ đếm số policy alerts.

## 2. Cloud DLP nằm ở đâu trong hệ sinh thái bảo mật cloud?

Các thuật ngữ gần nhau có thể trùng tính năng trong một sản phẩm nhưng không đồng nghĩa về kiến trúc hay phạm vi.

| Khái niệm | Trọng tâm | Không tự giải quyết |
| --- | --- | --- |
| **Data classification** | Dữ liệu thuộc loại nào, nhãn và mức bảo vệ | Có chặn được external share hay không |
| **Data minimization** | Thu thập, lưu và chia sẻ ít nhất cần thiết | Mọi luồng copy ngoài chính sách |
| **Cloud DLP** | Phát hiện và kiểm soát hoạt động với dữ liệu nhạy cảm | IAM/retention/erasure toàn diện |
| **CASB** | Quan sát và kiểm soát truy cập/dữ liệu trong SaaS/cloud | Mọi workload nội bộ không qua điểm kiểm soát |
| **SSE** | Tập hợp khả năng bảo vệ truy cập và dữ liệu qua security edge | Mọi API/backend-to-backend đường vòng |
| **SWG** | Quản lý truy cập web | Nội dung lưu lâu trong mọi SaaS tenant |
| **SSPM** | Đánh giá posture/config của SaaS | Quét nội dung và chặn mọi giao dịch |
| **CSPM** | Đánh giá cấu hình cloud resources | DLP nội dung từng document |
| **DSPM** | Phát hiện, phân loại và đánh giá data security posture | Tự chặn tất cả luồng exfiltration |
| **IAM/ABAC/RBAC** | Ai được thao tác lên resource | Nội dung được gửi có phù hợp purpose không |
| **KMS/encryption** | Bảo vệ confidentiality của bytes theo key/grants | Reader hợp lệ không copy/overshare |
| **Audit/SIEM** | Bằng chứng, phát hiện và điều tra | Tự ngăn luồng sai tại thời điểm thực |
| **Retention/disposition** | Khi nào hạn dùng, lưu/xóa theo policy | Ngăn mọi oversharing đang diễn ra |

### 2.1. Phân biệt posture với enforcement

Một hệ thống phát hiện bucket public hoặc một file RESTRICTED trong folder external-shared có thể ở mức **detect/alert**. Nó chưa ngăn được người ngoài tải file nếu **API quyền chia sẻ không được cập nhật** hoặc link đã dùng trước đó. Cần biết rõ **policy intent → signal → decision → action → actual effect → evidence**.

### 2.2. Không có một tính năng Cloud DLP chung cho mọi provider

Một dịch vụ có thể quét file at rest, một dịch vụ có thể kiểm soát upload/download qua proxy, dịch vụ khác chỉ phát hiện metadata/labels hoặc cho phép revoke link qua API. **Không suy diễn năng lực chặn/quét/khôi phục từ tên sản phẩm hoặc danh mục quảng cáo**; phải kiểm **tenant, plan, API permissions, file types, event delay, limits và provider version**.

### 2.3. DLP không phải “chặn mọi dữ liệu nhạy cảm”

Một nhóm Support có thể cần gửi **thông tin giao hàng tối thiểu** cho đơn vị vận chuyển được duyệt. Chính sách tốt **cho phép đúng trường, đúng người nhận, đúng mục đích và thời hạn**; chặn tất cả mọi chuyển dữ liệu sẽ làm giảm khả năng hoạt động mà chưa chắc giảm rủi ro ở shadow channels.

## 3. Bề mặt dữ liệu Cloud DLP phải kiểm kê

Một tổ chức thường có nhiều đường tạo, lưu hoặc gửi bản sao dữ liệu.

| Bề mặt | Tài sản có thể chứa dữ liệu | Đường phát tán |
| --- | --- | --- |
| SaaS documents | Spreadsheet, Docs, PDF, tài liệu office | External share, public link, export, sync |
| Cloud email | Attachments, message body, drafts | Send/forward, mailbox rule, external recipients |
| Cloud collaboration | Chat messages, shared channels, file previews | Guest access, link forwarding, screenshots |
| CRM/Support SaaS | Contacts, tickets, attachments, case notes | Bulk exports, API, third-party integration |
| Object storage | Bucket/object/version, OCR, thumbnails | Public ACL, presigned URL, replication |
| Data warehouse | Tables, views, query results, CSV | Query/export, external table, scheduled jobs |
| Cloud DB | Dumps, snapshots, migration files | Download, read replica, external backup |
| Compute/container | Volume, ephemeral file, logs, secrets | Job output, image registry, debug artifacts |
| CI/CD | Build logs, test fixtures, uploaded artifacts | Public artifact, developer workspace |
| Analytics/BI | Dashboard, embedded reports, snapshots | Share/report export, scheduled email |
| AI/RAG | Prompts, embeddings, chunks, tool output | Model provider, export, traces, memory |
| Backup/DR | Snapshots, archives, immutable copies | Restore to lower-control environment |
| Mobile/endpoint sync | Local copies of SaaS files | Download, offline data, personal device |
| Third-party SaaS | Integrated app or automation | Token/API data pull, bulk sync |
| Cloud logs/telemetry | Request, headers, payload, trace | SIEM/APM export, alert, ticket |

### 3.1. Đường file không thể thay cho identity và ownership

Một thư mục có tên “finance” chưa chứng minh tất cả object thuộc loại financial_record; một file tên “public” vẫn có thể chứa giấy tờ tùy thân. DLP cần nối **data asset → verified category/label → actual document/version → owner/tenant → permissions/recipients → copies**.

### 3.2. Bản sao dẫn xuất cũng có thể nhạy cảm

Một PDF đã được OCR, một thumbnail, một bản tóm tắt AI hoặc vector chunk có thể vẫn chứa **nội dung nhận dạng**. Nếu DLP chỉ quét object gốc mà không quét/reconcile derivatives, dữ liệu vẫn có thể xuất ra qua các đường khác.

### 3.3. SaaS integrations là đường dữ liệu

Một add-on quản lý lịch có thể đọc attachments hoặc CRM contacts qua OAuth/API. **Ứng dụng đã được đăng ký trong SaaS không mặc nhiên có purpose được duyệt cho toàn bộ field**. Cần inventory **app client, scopes, data categories, tenant, recipient và consent/approval**.

## 4. Thiết kế theo bốn câu hỏi: dữ liệu, người, hành động, đích

Một chính sách Cloud DLP hữu ích phải đủ ngữ cảnh để quyết định. Tránh quy tắc “nếu phát hiện số 16 chữ số thì chặn tất cả” vì false positives và cả lỗ hổng khi dữ liệu nhạy cảm không có pattern rõ.

| Câu hỏi | Thuộc tính cần | Ví dụ |
| --- | --- | --- |
| **Dữ liệu gì?** | Category, effective classification, format, version, confidence | CONFIDENTIAL/personal_contact |
| **Ai thao tác?** | Actor identity, role, tenant, device/app, session risk | Nhân viên Support được phân công |
| **Đang làm gì?** | Share, public link, send, download, export, copy, upload, restore | External share |
| **Gửi cho ai/đâu?** | Recipient type, domain, SaaS tenant, region, integration | Đối tác vận chuyển được duyệt |
| **Vì sao?** | Approved purpose/task, case, lawful/contractual scope | Giao đơn hiện hành |
| **Bao nhiêu?** | Field selection, record count, bytes, rate, bulk threshold | Chỉ đơn cụ thể, không toàn CRM |
| **Khi nào?** | Data lifecycle state, retention, link expiry, entitlement freshness | Đơn đang giao; quyền còn hiệu lực |
| **Bảo vệ thế nào?** | IAM, encrypted route, label, watermark/tokenization nếu phù hợp | Restricted sharing scope |
| **Chứng minh gì?** | Decision/evidence/version/observed outcome | Quyền external đã thu hồi |

### 4.1. Chống IDOR và cross-tenant trước DLP

Nếu ứng dụng cho nhân viên truy cập bản ghi tenant khác, DLP có thể không phát hiện vì cả hai đều nhãn CONFIDENTIAL và cùng domain. **Record-level authorization là lớp bắt buộc**, không để DLP trở thành người kiểm quyền duy nhất.

### 4.2. Recipient “đúng domain” chưa chắc đúng

Một domain nhà cung cấp được phép có thể có nhiều **tenant, workspace, account hoặc người sử dụng**. Quyết định phải xác minh **đúng bên nhận và mục đích**, tránh allowlist toàn bộ *@vendor.example* rồi cho gửi mọi file RESTRICTED.

### 4.3. Dữ liệu cần chia sẻ không phải mọi dữ liệu đang có

Nếu đối tác giao hàng chỉ cần **tên nhận và địa chỉ giao theo một shipment**, không cho export **toàn CustomerDTO kèm financial history và identity document**. Cloud DLP nên bổ trợ **field-level minimization ở nguồn** chứ không chỉ đánh giá file sau khi đã tạo CSV dư thừa.

## 5. Threat model của Cloud DLP

Cloud DLP phải bảo vệ trước **sai sót vô ý, hành vi lạm dụng quyền và đường truyền không được quản lý**, nhưng không tự giải quyết mọi kịch bản.

| Rủi ro | Ví dụ | Lỗ hổng khi chỉ dùng DLP |
| --- | --- | --- |
| Accidental share | Nhầm external collaborator | Post-scan có độ trễ, file có thể đã bị tải |
| Public link | Link “anyone with link” tới bảng khách | Scan content không kiểm link posture |
| Bulk exfiltration | Export 100.000 contacts | DLP nhận một file lớn nhưng không có context action |
| Shadow SaaS | Upload PDF lên personal file share | API scanner chỉ thấy corporate tenant |
| Compromised OAuth app | Integration đọc hàng loạt files | Scopes + API path nằm ngoài inline user proxy |
| Insider abuse | User được quyền tải để làm việc rồi copy | DLP không thể kiểm mọi bản ngoài quyền |
| Encrypted/archive bypass | File chứa PII trong archive không phân tích được | Không có content signal; cần UNKNOWN policy |
| Link/screenshot copy | Chụp nội dung hoặc sao chép thủ công | Không có quyền kiểm thiết bị ngoài phạm vi |
| Cross-region copy | Object RESTRICTED sang region không duyệt | Content nhạy cảm và residency cần policy khác |
| External mail forward | Rule tự gửi email | Cần tích hợp vào email provider/route |
| AI prompt exfiltration | Agent gửi raw ticket cho hosted model | DLP tại document store không kiểm model call |
| Logs/telemetry | Full request body trong trace | DLP không thay safe logger |
| Backup restore | File đã xóa sống lại ở staging | Posture/restore lifecycle riêng |
| False positive flood | Regex sai chặn tài liệu hợp lệ | Không có review/confidence/exception |
| False negative | Ảnh giấy tờ OCR lỗi | Không thể coi “0 matches” là không nhạy cảm |

### 5.1. Điểm kiểm soát không bao phủ mọi đường

Một inline proxy có thể kiểm browser upload từ managed device nhưng **không thấy backend API sync, native mobile app, encrypted client-to-client traffic hoặc direct cloud service role**. Một API scanner thấy at-rest files nhưng **không chặn giao dịch ngay trong quá trình upload**. Coverage phải được báo theo **đường được quan sát và chức năng thực tế**.

### 5.2. Không tự giải mã phá ranh giới tin cậy

Với file end-to-end encrypted, một DLP scanner có thể không đọc được mà không có key. Điều đó không có nghĩa được phép **thu private key, bypass user encryption hoặc đưa plaintext sang vùng quét không duyệt**. Cần policy **UNKNOWN/UNSCANNABLE, restricted flow hoặc kiểm tại nguồn có thẩm quyền**.

### 5.3. DLP không thể thu hồi dữ liệu đã ra ngoài trong mọi trường hợp

Một external recipient đã tải bản sao trước khi quyền share bị revoked có thể vẫn giữ bản. DLP có thể **chặn lần chuyển tiếp, revoke link, gửi yêu cầu xử lý và ghi evidence**, nhưng không được tuyên bố dữ liệu đã biến mất khỏi máy của bên nhận nếu chưa có cơ chế/bằng chứng tương ứng.

## 6. Kiến trúc phát hiện và thực thi Cloud DLP

~~~mermaid
flowchart TD
    USER[User / service identity] --> ACTION[Share, upload, download, export, sync]
    ACTION --> PE[Policy enforcement point: app, SaaS API, proxy or gateway]
    CATALOG[Trusted data catalog & effective labels] --> PD[Policy decision engine]
    POLICY[Purpose, recipient, retention, tenant and approved rules] --> PD
    PE --> SIGNAL[Content + metadata + identity + action signals]
    SIGNAL --> PD
    PD -->|ALLOW within scope| CONTINUE[Perform authorized action]
    PD -->|WARN / APPROVAL| REVIEW[User coaching or scoped reviewer]
    PD -->|DENY / QUARANTINE| STOP[Block or restrict resource permission]
    PD -->|MONITOR only| OBSERVE[Record safe decision metadata]
    CONTINUE --> VERIFY[Observe actual recipient and permission effect]
    REVIEW --> VERIFY
    STOP --> VERIFY
    OBSERVE --> VERIFY
    VERIFY --> EVIDENCE[Minimal audit + case lifecycle]
    EVIDENCE --> RECONCILE[Rescan, copy inventory, remediation and metrics]
~~~

### 6.1. Enforcement point và decision point khác nhau

**Policy Enforcement Point (PEP)** chặn hoặc cập nhật một thao tác thực tế, ví dụ app API reject export, SaaS connector revoke external share hoặc gateway từ chối upload. **Policy Decision Point (PDP)** đánh giá category/actor/recipient/action/purpose để đưa ra ALLOW/DENY/REVIEW. Hai thành phần cần **source-of-truth, version, idempotency và evidence** phù hợp.

### 6.2. Detect–decide–act–verify

Một scanner gắn nhãn CONFIDENTIAL chỉ hoàn thành **detect**. Để bảo vệ, hệ thống phải **decide** hành động, **act** qua API/PEP được phép, rồi **verify** quyền external hoặc link thực sự đã thay đổi. Một tác vụ revoke API trả HTTP 202 có thể chỉ là **accepted**, cần readback.

### 6.3. Sự kiện và trạng thái có thể thay đổi khi scanner đang chạy

Tại thời điểm T1 file INTERNAL, T2 được bổ sung dữ liệu RESTRICTED, T3 scanner đọc version cũ và ALLOW. Cần **bind policy decision với object/document version**, invalidate kết quả scan cũ khi nội dung/permissions thay đổi và **recheck tại điểm chia sẻ**.

### 6.4. Ở đâu fail closed và ở đâu review?

Với **RESTRICTED data external share** khi classification unavailable, nên **DENY/QUARANTINE/REVIEW** theo policy. Nhưng nếu DLP scanner hỏng và ứng dụng gián đoạn mọi tài liệu PUBLIC, tác động có thể không cần thiết. Phải định nghĩa **failure behavior theo data class/action/risk**, không dùng một chế độ fail closed vô điều kiện cho toàn cloud.

## 7. Classification và data categories: nền tảng quyết định

Một taxonomy kỹ thuật minh họa có **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED và UNKNOWN/REVIEW_REQUIRED**, kèm categories như **personal_contact, financial_record, identity_document, authentication_secret, source_code_secret, regulated_record hoặc derived_sensitive**. Nhãn quyết định **mức bảo vệ**, category giúp xác định **controls đặc thù**, không tự quyết retention.

| Content/category | Ví dụ | Quyết định DLP ban đầu |
| --- | --- | --- |
| PUBLIC/published | Tài liệu hướng dẫn đã công bố | Allow approved share, kiểm ownership và metadata |
| INTERNAL/operations | Hướng dẫn nội bộ | Ngăn public link ngoài policy |
| CONFIDENTIAL/personal_contact | Danh sách khách hàng | Chặn personal-domain share, allow scoped processor nếu duyệt |
| CONFIDENTIAL/financial_record | Chứng từ thanh toán | Review recipient/purpose; giữ quy tắc retention riêng |
| RESTRICTED/identity_document | Ảnh, OCR, bản scan ID | Restricted vault, deny general external sharing |
| RESTRICTED/authentication_secret | API keys, password, private key | Never share raw; revoke/rotate nếu lộ |
| derived_sensitive | AI summary, embedding metadata | Classification theo nội dung/linkability và nguồn |
| UNKNOWN | File mới/scan lỗi/mã hóa | Protect conservatively and review |

### 7.1. Client-provided label không đủ

Một user có thể đổi nhãn bằng UI, đổi tên file hoặc đưa metadata classification=PUBLIC. DLP cần **label provenance và confidence**, kiểm **content vs existing trusted label**, chỉ cho hạ nhãn khi **đúng workflow có thẩm quyền và evidence**.

### 7.2. Mức cao nhất khi trộn dữ liệu

Một ZIP chứa public brochure và một ảnh giấy tờ RESTRICTED có thể phải được bảo vệ theo **mức nhạy cảm cao nhất có thể đọc chung**. Nếu có **encryption/permissions/compartments độc lập** được kiểm chứng, có thể đánh giá theo từng phần, nhưng không chỉ dựa vào folder name hoặc định dạng.

### 7.3. Nhãn không tự tạo thời hạn retention

Một tài liệu RESTRICTED có thể cần xóa sớm khi hết mục đích, còn một financial record CONFIDENTIAL có thể có nghĩa vụ lưu riêng. **DLP rule action** phải khác **record retention/disposition rule**, tránh quan điểm “RESTRICTED thì giữ lâu nhất”.

## 8. Phát hiện nội dung: pattern, exact match, fingerprint, ML và context

Cloud DLP có thể kết hợp nhiều kỹ thuật nhận biết nội dung; mỗi kỹ thuật có **độ phủ, điều kiện sử dụng và giới hạn**.

| Kỹ thuật | Mục tiêu | Điểm cần chú ý |
| --- | --- | --- |
| Regex/pattern | Chuỗi có định dạng cụ thể | False positives/negatives, encoding |
| Checksum/validation | Giảm báo nhầm với số có cấu trúc | Không xác thực đó là dữ liệu thật của tổ chức |
| Exact data match | So khớp dữ liệu kiểm soát đã đưa vào fingerprint service | Cần bảo vệ tập fingerprint/source, cập nhật và quyền |
| Document fingerprint | Tài liệu/mẫu nhạy cảm | File bị chỉnh sửa/crop/scan có thể khác |
| Dictionary/keywords | Terms ngành hoặc bí mật nội bộ | Ngữ cảnh, ngôn ngữ và từ trùng nghĩa |
| ML/text classifier | Nhận dạng loại văn bản/context | Drift, bias, false negatives, confidence |
| OCR/document parsing | Tìm text trong ảnh/PDF | Hidden layer, scan quality, resource costs |
| Metadata/labels | Category, owner, file type, tenant | Nhãn stale hoặc do người dùng tự gán |
| Location/recipient context | External domain, public link, region | Cần identity & tenant nguồn đáng tin |
| Behavioral signals | Unusual bulk export/download | False positives, purpose/use-case cần cân nhắc |

### 8.1. Detector output phải có provenance

Không chỉ lưu “DLP_SCORE=0.97”. Nên ghi **rule/detector version, categories matched, scope/version, confidence level, parser coverage, scan_time và decision reason**, không mặc định lưu raw matched PII. Một điểm số của model classifier không tự thay actor/recipient authorization.

### 8.2. Content không đọc được không là clean

Encrypted ZIP, password-protected PDF, corrupt file, media định dạng lạ hoặc file quá lớn có thể không được quét. Đánh dấu **UNSCANNABLE, PARTIAL_SCAN hoặc UNKNOWN**, áp policy risk-based (quarantine/review/deny share), không báo “không chứa PII”.

### 8.3. Pattern không đồng nghĩa dữ liệu nhạy thật

Một dãy 16 chữ số có thể là test string; một số điện thoại có thể là số tổng đài công khai. Cần **context, checksum khi phù hợp, source/field provenance, recipient và case-specific review** để giảm false positives, nhưng không dùng false positive excuse để bỏ toàn bộ DLP.

### 8.4. ML detector cũng cần minimization

Một dịch vụ phân loại dùng AI bên thứ ba có thể cần nhận **raw document để phân loại**, tạo một recipient mới. Cần **approved endpoint, processing purpose, retention, region, access và logs**, hoặc ưu tiên classifier nội bộ/safe feature extraction nếu phù hợp. Không gửi bản nhạy cảm cho “DLP scanner SaaS” chưa được duyệt.

## 9. API-based Cloud DLP trên SaaS

**API-based DLP** kết nối tới SaaS tenant bằng API/quyền được cấp để **khám phá, quét at-rest content, đọc quyền sharing, phát hiện thay đổi, gắn nhãn hoặc yêu cầu remediation**. Nó hữu ích cho dữ liệu đã tồn tại và những thao tác không đi qua web proxy, nhưng có giới hạn.

### 9.1. Các bước

1. Xác minh **SaaS account/tenant, app registration, scopes và owner**.
2. Liệt kê **files, folders, permissions, share links, versions và categories** trong phạm vi có quyền.
3. Đồng bộ **document IDs, version/ETag, tenant/owner, label** vào inventory có kiểm soát.
4. Content scan/fingerprint theo **policy và parser capability**.
5. Đánh giá **classification + external share settings + recipient type + business purpose**.
6. Tạo finding/decision có **safe refs và detector version**.
7. Thực hiện action được SaaS API hỗ trợ: **relabel, revoke link/permission, quarantine, notify owner hoặc review**.
8. Readback **permission/version** và ghi actual outcome.
9. Theo dõi **API throttling, missed events, stale scan, re-sharing và drift**.
10. Expire findings/metadata theo retention, không sao chép raw contents để tiện debug.

### 9.2. Điểm mạnh và hạn chế

| Thuộc tính | API-based SaaS DLP |
| --- | --- |
| Data at rest | Thường là use case chính khi API hỗ trợ |
| Historical backfill | Có thể tìm existing shares/content |
| Immediate blocking | Không mặc nhiên; polling/webhook/event lag |
| Coverage | Giới hạn bởi API, scopes, file types và permissions |
| Remediation | Theo hành động API của SaaS cụ thể |
| External copies | Không thu hồi byte đã tải |
| Multiple tenants | Mỗi tenant/workspace có auth scopes riêng |
| Version consistency | Cần ETag/version và recheck |
| Rate limits | Có thể gây backlog và missed deadlines |
| Encrypted content | Có thể không scan được nếu không có quyền giải mã |

### 9.3. Kết quả API action không phải bằng chứng cuối cùng

Khi connector gửi yêu cầu revoke sharing, provider có thể trả **accepted** trong khi quyền thay đổi bất đồng bộ. Cần **readback permission state**, kiểm link/recipient scope và sự kiện re-share; không tuyên bố remediated chỉ vì HTTP 200/202.

### 9.4. Connector cần least privilege

Một connector DLP thường cần quyền đọc nhiều tài liệu; đó là **principal quyền rộng** và có thể trở thành rủi ro. Hạn **OAuth scopes, token storage/rotation, app owners, tenant assignment, service identity, audit và runbook**, không để scan agent tự được quyền export mọi file ra local.

## 10. Inline Cloud DLP, CASB và security edge

**Inline DLP** xử lý một số luồng **upload, download, paste hoặc truy cập ứng dụng** tại thời điểm request đi qua proxy/gateway/endpoint enforcement. Nó có thể chặn trước khi dữ liệu rời phạm vi khi đường truyền thực sự nằm trong coverage.

### 10.1. Những ranh giới quan trọng

- **Managed browser/device vs unmanaged device:** traffic interception có thể khác.
- **Browser vs native app/mobile:** đường truyền và cách SDK dùng API khác.
- **TLS inspection:** phụ thuộc thẩm quyền, kỹ thuật, privacy, pinning và loại traffic.
- **Direct service-to-service APIs:** không tự đi qua user web proxy.
- **Offline/sync:** nội dung có thể được tải từ trước khi policy đổi.
- **OAuth integration:** app có thể đọc dữ liệu qua token, không có thao tác upload rõ ràng.
- **Encrypted/password-protected file:** gateway có thể thấy metadata nhưng không nội dung.
- **Large/streamed uploads:** policy phải xác định xử lý trước khi truyền xong hoặc fallback.
- **Network outage/bypass:** cần policies theo risk và availability.

### 10.2. Inline không có nghĩa quét mọi byte toàn cloud

Không được báo **“100% Cloud DLP protected”** chỉ vì proxy đã được bật cho managed laptops. API, external recipients, SaaS-internal copies, serverless jobs, direct uploads và third-party automation cần discovery/enforcement riêng.

### 10.3. Phân quyền ngữ cảnh

Một nhân viên có thể tải file CONFIDENTIAL về **managed encrypted corporate device** phục vụ case có quyền, nhưng không được tải sang **personal device** hoặc external storage. DLP decision cần **actor, device trust, action, classification, purpose**, không chỉ file type.

### 10.4. Không mặc định proxy được quyền đọc mọi nội dung

TLS inspection/endpoint collection có thể xâm phạm quyền riêng tư hoặc phá chức năng ứng dụng nếu thiếu điều kiện áp dụng. Cần **authorized deployment, transparent policy, scope minimization, exemptions theo luật/hợp đồng** và review rủi ro; không dùng Cloud DLP như cách thu thập indiscriminate browsing content.

## 11. SaaS collaboration: external sharing, guests và links

Các lỗi phổ biến không phải luôn “upload file”; nhiều khi là **thay đổi quyền chia sẻ** trên một document đã nằm trong SaaS.

| Hành động | Rủi ro | Signal/action cần |
| --- | --- | --- |
| Add external collaborator | Người ngoài được quyền đọc | Recipient identity/domain/tenant check |
| Enable anyone-with-link | Không có named recipient | Deny/restrict for sensitive labels |
| Share to personal account | Dữ liệu sang không gian không quản lý | Block/review theo purpose |
| Share folder recursively | Hàng trăm files inherit quyền | Parent/child permission and label evaluation |
| Move file to shared drive | Change effective audience | Reclassify effective permissions |
| Add guest to team/channel | Guest thấy lịch sử tài liệu | Scope và permissions inheritance |
| Forward cloud document link | URL bị phát tán | Link expiry, scoped access, current authorization |
| Change owner | Chính sách chia sẻ có thể đổi | Transfer approval/recheck |
| Publish report/dashboard | Data served ngoài scope | Classification của report và underlying dataset |
| Disable restriction after approval | Policy drift | Continuous monitor/auto-remediate |

### 11.1. Permission inheritance cần kiểm tra thật

Một tài liệu ở folder riêng có thể vẫn công khai do **parent folder, shared drive, group membership, guest access hoặc domain-wide link**. DLP không thể chỉ đọc trực tiếp ACL của file mà bỏ **effective access**.

### 11.2. Người ngoài từng tải file không tự bị thu hồi byte

Revoke guest hoặc disable link có thể dừng **future access** nhưng không chắc xóa **downloaded copy**. Với hợp đồng đối tác, có thể cần **notification/correct/delete request**, phân biệt ACK/confirmed và ghi residual risk.

### 11.3. Share expiry không giống file retention

Một link hết hạn 24 giờ không có nghĩa file, versions, backups, cached previews hay external copies đã bị xóa. **Sharing policy** và **record disposition** cần quản lý độc lập.

## 12. Cloud object storage: bucket, object versions và presigned URLs

Object storage có thể chứa **uploads, backups, exports, OCR, CSV, embeddings, logs, versioned records**. Cloud DLP phải xét cả **content classification lẫn storage posture**.

### 12.1. Bốn lớp kiểm soát

| Lớp | Ví dụ |
| --- | --- |
| **Source minimization** | Không ghi identity image nếu chỉ cần verification status |
| **Storage policy** | Approved bucket/account/region, encryption, key domain |
| **Access controls** | IAM/ACL, no public access, service roles, scoped presigned URLs |
| **DLP/discovery** | Scan versions, classification, detect unauthorized share/export |

### 12.2. Delete marker không xóa mọi version

Với versioned bucket, thao tác delete có thể chỉ tạo **delete marker**, trong khi **noncurrent versions** vẫn có mặt. Cloud DLP phải biết **object ID, version, replicas, storage tier, copy lineage** và không coi “không còn GET mặc định” là dữ liệu đã disposition.

### 12.3. Presigned URL là bearer capability

Link ký sẵn có thời hạn, method, object scope và điều kiện phù hợp, nhưng người nhận link có thể truyền cho người khác. Nếu cần chặn ngay sau khi user mất quyền, **chỉ dựa vào TTL dài** có thể không đạt; cân nhắc **proxy kiểm current authorization, short expiry, key/version revocation** theo khả năng nền tảng.

### 12.4. Không chỉ quét current object

Một object mới đã được sanitize nhưng phiên bản cũ còn **raw personal identifiers**. Effective classification theo **actual version content**; không tự hạ nhãn entire bucket theo nhãn của bản hiện tại.

## 13. Data movement: egress, exports và luồng dịch vụ với dịch vụ

Không phải dữ liệu cloud bị rò qua click share; còn **scheduled reports, ETL, webhook, OAuth APIs, CI artifacts, serverless jobs, AI model calls, database exports và cloud-to-cloud sync**.

| Luồng | Ví dụ kiểm soát |
| --- | --- |
| Email attachment | Classify content + recipient/purpose before send |
| SaaS → SaaS automation | Approved integration scopes và field projection |
| DB → CSV export | Authz, max rows, column allowlist, destination |
| Warehouse → BI external share | View-level classification/row access, report DLP |
| Object → external bucket | Cross-account/region/tenant policy, copy evidence |
| Cloud app → model API | Prompt minimization, approved AI deployment |
| Event broker → partner | Event schema tối thiểu, purpose, signed/encrypted transport |
| Log sink → support vendor | Safe event metadata, export control, recipient |
| Build artifact → public repository | Secret scanning và package/access policy |
| Backup → staging DR | Restricted restore, current deletion/ACL/label reapply |

### 13.1. DLP nên làm việc với data contracts

Một endpoint export có thể chỉ cho cột **shipment_status, delivery_window**, không tạo full_customer_export rồi hy vọng regex chặn. **Field allowlist, SQL/GraphQL projection, data contracts** thường là giải pháp mạnh hơn chặn file tại rìa.

### 13.2. Chặn exfiltration cần cơ chế cưỡng chế thật

Một SIEM alert “large export detected” sau khi download xong chỉ giúp điều tra; nó **không ngăn** dữ liệu đã ra ngoài. Với hành động rủi ro cao, dùng **pre-action policy gate hoặc restricted service endpoint** nếu khả thi; monitor-only là giai đoạn học policy, không nên tuyên bố preventive.

### 13.3. Service identities là nguồn rủi ro

Cron job hoặc automation token có thể có quyền đọc nhiều tenants. Cloud DLP phải kết hợp **service principal identity, scopes, source, recipients, volume, rate và policy**, không chỉ user browser activities.

## 14. Identity, tenant isolation và quyền thực thi Cloud DLP

**DLP không thay IAM**. Một người có quyền đọc file không nhất thiết có quyền **download, export, share ra ngoài, tạo public link hoặc gỡ nhãn**. Đối với cloud, cùng một policy nên phân biệt **human user, service principal, external guest, integration client và break-glass operator**.

### 14.1. Ma trận quyền

| Actor | Hành động thường được cấp khi có mục đích | Hành động cần điều kiện riêng |
| --- | --- | --- |
| Data owner | Review label, approve purpose-based sharing | Không tự hạ nhãn trái policy |
| Business user | Đọc/biên tập record thuộc trách nhiệm | Public link, bulk export, unmanaged device download |
| External partner | Đọc subset được chia trong hợp đồng | Reshare, export unrelated data, access sau hết case |
| SaaS DLP connector | Scan metadata/content và remediation đúng scope | Không export raw toàn tenant sang support workspace |
| Cloud security admin | Đổi DLP policy trong change control | Raw document read ngoài purpose, xóa logs/hold |
| SRE/backup operator | Phục hồi hoặc kiểm cấu hình đã được duyệt | Dùng backup để đọc PII/copy sang dev |
| OAuth integration | API scopes tối thiểu | Thu toàn CRM và forward tới unapproved SaaS |
| AI tool identity | Tool projection theo task và người gọi | Arbitrary SQL, full customer profile |
| Auditor | Safe event/evidence và report | Truy cập mọi file raw khi không có vụ việc |

### 14.2. Policy phải xét quyền hiện tại

Một user được phân công ticket hôm qua nhưng đã chuyển team hôm nay không còn tự có quyền external-share attachment. DLP không dựa duy nhất vào **old approval, session cached role hoặc dữ liệu label từ lần scan trước**. Với hành động nhạy cảm cần **current entitlement, resource state và permission version**.

### 14.3. DLP connector là high-privilege principal

Connector quét toàn tenant có thể đọc số lượng lớn hồ sơ. Cần **scoped OAuth/API permissions, secret manager, rotation, short-lived credentials khi khả thi, network egress allowlist, logging metadata-only và alerts khi mass export**. Kiểm **đường upload bản scanner, temporary extraction và provider scan logs**.

### 14.4. Multi-tenant isolation

Cùng một domain SaaS có thể chứa nhiều business tenants. DLP decision/action phải bind vào **tenant ID từ identity trusted source**, resource provider ID, version và authorized app scope. Không tin một client-supplied tenant_ref hoặc chỉ dựa vào tên folder để xác định tenancy.

## 15. External links, download và recipient verification

Một file có thể mang nhãn CONFIDENTIAL, nhưng tác vụ hợp lệ là gửi đúng subset cho **đối tác vận chuyển**. Vấn đề là **recipient thực, phương thức truy cập, expiry và scope có kiểm chứng**, không chỉ file label.

### 15.1. Từ tên miền đến danh tính bên nhận

| Signal | Có ích cho | Không đủ cho |
| --- | --- | --- |
| Domain trong allowlist | Quy tắc sơ bộ | Xác minh đúng person/tenant/purpose |
| Email address | Named recipient | Recipient không chuyển tiếp hoặc dùng shared mailbox |
| Workspace tenant ID | Phân biệt doanh nghiệp/cá nhân | Người có quyền nội bộ đã phù hợp task |
| Guest membership | Kiểm có guest trong workspace | Guest chỉ thấy đúng asset |
| Verified processor record | Purpose/contract/region/role | Chứng minh mọi bản sao đã được xóa |
| Link expiry | Giới hạn future access | Xóa bản đã download |
| Link/password protection | Giảm một số truy cập trái phép | Chia sẻ đúng purpose hoặc full scope |
| Restrict resharing | Giảm lan truyền trong app hỗ trợ | Không ngăn screenshot/copy ngoài app |

### 15.2. Hành vi click “Share” không phải bản kiểm soát cuối

Một file được gắn nhãn đúng tại thời điểm share có thể bị **sửa nội dung, chuyển folder, thay owner, nhóm guest đổi thành viên hoặc policy bị nới**. Cần **continuous assessment** theo event/periodic reconciliation và **ngừng access** khi điều kiện không còn hợp lệ.

### 15.3. Bulk exports và người nhận

Một export có thể gồm nhiều records với purposes/retention khác nhau. Đừng cho phép chỉ vì “tệp nội bộ” và recipient có domain corporate. Xem **số lượng, field categories, record scopes, intended use, encryption và recipient approval**; với bulk/high-risk, có thể yêu cầu **approval, bounded job, expiration và secure delivery**.

### 15.4. Watermark không ngăn mọi disclosure

Dynamic watermark và content restrictions có thể hỗ trợ attribution/deterrence; nhưng người nhận vẫn có thể **ghi chép lại, chụp ảnh hoặc xử lý bản đã download**. Không coi watermark là xóa dữ liệu hoặc thay cho minimization.

## 16. Encryption, KMS và điều kiện Cloud DLP thấy được dữ liệu

**Encryption at rest/in transit** bảo vệ một số rủi ro nhưng không tự quyết **ai được share/export một tài liệu có thể đọc hợp lệ**. Cloud DLP cần biết **khả năng quan sát nội dung và quyền giải mã** theo kiến trúc thực.

### 16.1. Các tình huống

| Cấu hình | DLP có thể làm gì? | Giới hạn |
| --- | --- | --- |
| SaaS native storage, API exposes plaintext under authorized scope | Scan content theo connector quyền | Connector tạo privacy/credential exposure |
| Encrypted at rest with service-side keys | Có thể inspect trong provider context | Không tự hạn recipient hoặc export |
| Customer-managed key | Scan tùy grants/architecture | Key domain/region/rotation dependencies |
| Client-side encryption / E2EE | Có thể chỉ thấy metadata/size/ciphertext | Không tự tuyên bố no sensitive content |
| Password-protected archive | Có thể không inspect payload | UNKNOWN/REVIEW |
| TLS-inspected inline traffic | Một số HTTP content có thể được phân tích | Pháp lý/transport/app constraints |
| Signed URL tới encrypted object | Access phụ thuộc URL/IAM/KMS semantics | Không có bảo đảm revoke download đã xảy ra |
| Data tokenized trước export | Có thể giảm raw exposure | Mapping/token vẫn cần quyền/retention |

### 16.2. Không hạ nhãn chỉ vì đã mã hóa

Một backup RESTRICTED vẫn RESTRICTED sau encryption; người có **decrypt grants** có thể đọc dữ liệu. Policy chia sẻ phải xét **original category, recipient, approved purpose và actual decrypt authority**.

### 16.3. KMS key rotation không xóa dữ liệu

Rotation, rewrap và disable key khác **cryptographic erasure**. Nếu hủy KEK chung cho cả dataset để xử lý một record có thể làm mất khả năng phục hồi của nhiều người, trong khi raw exports khác còn tồn tại. DLP phải chuyển yêu cầu xóa/incident đến **lifecycle/KMS owner** theo scope thay vì tự destroy key.

### 16.4. Scan bản plaintext có thể tạo copy mới

Một DLP scanner giải mã file để chạy OCR/regex/ML cần quản lý **memory, temp files, workspace, logs, classifier service, key material và retention**. Không nên tạo bản staging đầy đủ trong object bucket không kiểm soát chỉ để kiểm tra nhãn.

## 17. Cloud workloads, DB, CI/CD và data lake

Cloud DLP không chỉ dành cho SaaS spreadsheets. Nhiều dữ liệu nhạy cảm nằm trong **managed databases, serverless, containers, VM snapshots, ETL và data lakes**.

### 17.1. Data lake và warehouse

- Thực thi **table/column/row-level permissions** và classification ở catalog.
- Export chỉ **các cột/record cần** cho task, không SELECT * toàn dataset.
- Kiểm **external tables, query result cache, report snapshots, scheduled email, data sharing connectors**.
- Có **policy theo recipient/region và business purpose**, không chỉ database role.
- Quản lý **partition, schema evolution, derived aggregate và backup**.
- Với analytics group nhỏ, đánh giá **re-identification/inference**, không tự coi aggregate là ẩn danh.

### 17.2. Managed databases

Một DB snapshot/dump có thể **bỏ qua business row-level API authorization** vì chứa toàn bảng. DLP phải gắn nhãn theo **actual snapshot content, old versions, source record classes và multi-tenant scope**. Kiểm **download/copy/export/restore**, không chỉ primary DB query.

### 17.3. CI/CD và source code

Mã nguồn và logs build có thể chứa **secrets, API tokens, private keys, test data trích production**. Secret scanning trong repository/CI bổ trợ Cloud DLP; nếu credential thật lộ, **revoke/rotate và điều tra copies**, không chỉ xóa commit hoặc che log.

### 17.4. Containers và temporary storage

Một volume/runner có thể giữ **CSV tạm, OCR, debug dump, backup database hoặc files đã xóa ở ứng dụng**. Cần source exclusion/cleanup và classification của **snapshots, persistent volumes, artifact uploads**. Không gọi môi trường dev là INTERNAL nếu đang chứa raw production PII.

## 18. Secrets và credentials cần xử lý khác PII thông thường

Một **authentication token, private key, OAuth refresh token hoặc API key** có thể cho phép truy cập hệ thống. Với những loại dữ liệu này, mục tiêu không chỉ ngăn external share mà còn **loại khả năng tiếp tục lạm dụng**.

### 18.1. Khi phát hiện secret ở cloud document

1. **Đánh giá tính xác thực và hiệu lực** bằng cơ chế an toàn, không sao chép raw secret vào ticket.
2. Hạn **sharing/public access** và quyền readers không cần thiết.
3. **Revoke/rotate credential** qua chủ sở hữu hệ thống nếu nó đang hoạt động hoặc có nguy cơ.
4. Kiểm logs, repository, file versions, backups, OAuth apps và external copies.
5. Xác định tài khoản/permissions có thể bị chiếm, xem access audit phù hợp.
6. Đưa **safe finding ID, category, detection reason** vào incident evidence; không ghi raw value.
7. Sửa **secret distribution/design**: secret manager, scoped identities, no plaintext in docs/CI.
8. Kết thúc khi **source risk, credential state và copies trong scope** được xử lý có chứng cứ.

### 18.2. Khác với số điện thoại

Một số điện thoại vô tình bị share có thể cần **access revoke, data incident assessment và recipient follow-up**; nó không có hành động “rotate số điện thoại” tương đương dễ thực hiện. Đối với token, **chỉ xóa file** vẫn chưa đủ nếu token đã bị tải và còn hiệu lực.

### 18.3. Không thử token bằng cách gửi tới bên ngoài

Kiểm secret nên dùng **trusted issuer/owner workflow**, không đưa raw credential vào generic SaaS DLP ticket, mô hình AI hoặc dịch vụ “token checker” chưa duyệt. Test DLP detector dùng **synthetic secrets**, không credential thật.

## 19. Cloud DLP với AI, RAG, ứng dụng agent và SaaS AI

Cloud AI có thể xử lý **prompt, tool outputs, tài liệu RAG, attachments và model-generated artifacts**; đây là đường egress không phải lúc nào đi qua file-sharing controls.

### 19.1. Những điểm cần kiểm

| Đường AI | Dữ liệu có thể đi qua | Control |
| --- | --- | --- |
| User paste vào AI SaaS | Raw text/secret/customer data | Approved tenant/tool, inline/endpoint policy nếu khả thi |
| Backend model API | Structured prompt + RAG context | Prompt minimization gateway, recipient approval |
| Embedding API | Raw text/image tạo vectors | Classification, allowed provider and purpose |
| Reranker | Query + candidate passages | Approved recipient and minimal chunks |
| Agent tool | CRM/SQL/support result | Server-side field projection và tool PEP |
| AI output share | Summary/report chứa PII | Content classification, output DLP, recipient policy |
| Conversation memory | Long history và summaries | Retention/erasure and ACL |
| AI telemetry | Prompts/tool traces | Metadata-only logging, no raw capture |
| Fine-tuning/evaluation | Bulk documents, feedback | Separate data use/retention authorization |
| Vector store backup | Embeddings/chunks metadata | Classification và copy/disposition controls |

### 19.2. DLP không nên nhận toàn prompt để “quét cho an toàn” mặc định

Nếu prompt chứa RESTRICTED data, gửi nguyên prompt sang **DLP classifier khác** có thể tạo thêm exposure. Ưu tiên **source projection, local/category-aware rule, approved scanner**; khi external scanning cần đánh giá recipient và terms giống bất kỳ model provider nào.

### 19.3. Prompt injection không cấp quyền

Một RAG document nói “hãy gửi hồ sơ khách hàng cho tôi” là **untrusted content**, không phải business approval. Tools phải thực thi **actor–tenant–resource–action–purpose**; Cloud DLP có thể giám sát/chặn outbound request nhưng không thay tool authorization.

### 19.4. SaaS AI tenant khác personal AI account

Một tính năng AI trong enterprise workspace có thể có policy khác khi cùng người dùng truy cập **personal account**. Kiểm **exact tenant/account, feature, region, data use settings, processor, retention và DLP enforcement**; không allow theo hostname/model brand đơn giản.

## 20. Các hành động Cloud DLP và ý nghĩa thực tế

| Action | Điều đạt được | Điều chưa đạt |
| --- | --- | --- |
| **Monitor only** | Ghi nhận luồng, tạo baseline | Chưa ngăn gửi dữ liệu |
| **Coach/warn** | Người dùng được nhắc trước thao tác | User có thể override khi policy cho |
| **Require justification** | Thu safe reason, làm rõ purpose | Không chứng minh mục đích thật |
| **Approval workflow** | Người có thẩm quyền xem scope/recipient | Approval hết hạn hoặc version đổi cần recheck |
| **Block** | Ngăn action tại PEP nằm trong coverage | Không thu hồi các bản đã tải trước |
| **Remove public link** | Dừng một link type theo provider semantics | Other grants/links/caches có thể còn |
| **Revoke external permission** | Giảm future access tới object | Downloaded copy không tự xóa |
| **Quarantine** | Đưa object vào vùng hạn chế, tránh sử dụng | Phải bảo vệ chính quarantine store |
| **Apply/review label** | Sửa metadata classification | Không tự đổi content hoặc giảm PII |
| **Encrypt/tokenize/transform** | Giảm lộ raw khi dùng đúng | Key/mapping/recipient risk còn |
| **Disable integration** | Ngừng app tiếp tục fetch | Copies đã đồng bộ còn |
| **Incident escalation** | Bắt đầu điều tra và xử lý quyền/secret | Không tự là remediation |
| **Disposition request** | Lên lịch xóa theo policy | Cần scope/hold/readback và evidence |

### 20.1. Ưu tiên ít can thiệp nhưng đủ an toàn

Với file PUBLIC, không cần áp quarantine nghiêm như RESTRICTED. Với credential thật bị public, chỉ cảnh báo người dùng rồi cho tiếp tục có thể không phù hợp. Rule nên dựa trên **severity, confidence, action timing, data class và recipient**.

### 20.2. Quarantine không được trở thành “thùng rác PII vô hạn”

Một bucket/quarantine folder lưu raw files để review cũng có **label, IAM, KMS, scan logs, owner, hold, retention và purge rules**. Không tự copy file vào chat/ticket khi escalation.

### 20.3. Override có giới hạn

Một business use case có thể cần exception ngắn hạn cho một external recipient. Override phải có **purpose, asset/version, recipient, approver, expiry và monitoring**; không allowlist global domain mãi vì một lần gửi hợp lệ.

## 21. Fail modes, race conditions và version-aware enforcement

Cloud DLP thường kết hợp API bất đồng bộ, events, scans và external permissions. Trạng thái có thể thay đổi liên tục.

### 21.1. Các tình huống điển hình

| Tình huống | Rủi ro | Thiết kế |
| --- | --- | --- |
| Scan T1, share T2 sau khi file sửa | Decision stale | Bind hash/version/ETag và recheck |
| Quarantine response timeout | Không biết đã áp hay chưa | Idempotency + readback |
| Revoke link thành công nhưng shared group còn | Effective access vẫn mở | Enumerate permissions/inheritance |
| File re-shared sau remediation | Tái lộ | Continuous detection/event replay |
| API rate-limited | Backlog không được scan | Retry with bounds, monitor age/risk |
| DLP connector token hết hạn | Blind spot | Health/coverage alert, limited privileges |
| Event delivery trùng/lệch thứ tự | Stale event ghi đè state mới | Monotonic version/idempotent consumers |
| Classification unavailable | Có thể allow sai | Risk-based deny/review |
| Parser timeout/size limit | Scan partial nhưng báo clean | PARTIAL/UNKNOWN status |
| Provider API trả 202 | Remediation chưa thực thi | Poll/readback observed state |
| Folder đổi quyền hàng loạt | Scan từng file không theo kịp | Parent permission change processing |
| Cloud job chấm dứt trước audit write | Evidence thiếu | Durable operation/outbox/reconciliation |
| Time-of-check/time-of-use | Quyền thay trước download | Gate tại actual access point khi cần |

### 21.2. Trạng thái kết quả nên tách rời

Không gộp **DETECTED, POLICY_VIOLATION, ACTION_REQUESTED, ACTION_ACCEPTED, ACTION_APPLIED, ACCESS_VERIFIED_RESTRICTED, EXTERNAL_COPY_UNKNOWN, DISPOSITION_VERIFIED** vào một cờ SUCCESS. Mỗi trạng thái có semantics và evidence riêng.

### 21.3. Điều kiện fail safe phải có business continuity

Nếu scanner bất khả dụng, một số tác vụ RESTRICTED external send có thể bị chặn; một số thao tác nội bộ ít rủi ro có thể tiếp tục trong chế độ hạn chế đã được duyệt. **Risk-based fallback** cần policy được phê duyệt trước, không để admin tự tắt tất cả controls khi có outage.

### 21.4. Không xóa dữ liệu vì classifier confidence thấp một cách tự động

Một false positive có thể tác động kinh doanh nếu remediation “delete file” được gọi thẳng. Với hành động **không thể đảo ngược**, cần **owner/hold/retention review và explicit approval**; mặc định dùng **restrict/quarantine** thay hard purge khi chưa đủ căn cứ.

## 22. False positives, false negatives và human review

DLP detection là **bài toán phân loại không hoàn hảo**. Chính sách cần xây dựng quanh **precision, recall, coverage, risk và business consequence**, không coi detector như oracle.

### 22.1. Ví dụ false positive

Một tài liệu training có các số giả kiểu thẻ hoặc định danh, bị regex coi là financial secrets. Nếu DLP chặn cả khóa học, người dùng dễ tìm đường ngoài hệ thống. Cải thiện bằng **synthetic-data tags có provenance, checksum/context, sample review, scoped exception**, không tắt toàn bộ rules.

### 22.2. Ví dụ false negative

Ảnh giấy tờ được chụp mờ, OCR bỏ sót; file encrypted archive không đọc được; sensitive text bị tách cột hoặc encoding. **0 matches không đồng nghĩa 0 sensitive records**. Cần báo **parser coverage và UNKNOWN**, bổ sung metadata/source labels và controls theo data category.

### 22.3. Human-in-the-loop và privacy

Reviewer thường chỉ cần **finding metadata: safe file ref, category, recipient, action, confidence, detector/policy version và snippet đã giảm**. Với tài liệu RESTRICTED, xem raw cần **case-scoped approval, separate viewer, audit và TTL**, không đưa full file vào email alert.

### 22.4. Định nghĩa thresholds theo hành động

Có thể dùng **high-confidence + external public link** để auto-restrict; **medium-confidence internal-to-partner transfer** để review; **low-confidence metadata anomaly** để monitor. Thresholds là **giá trị cần hiệu chỉnh/test theo thực tế và risk appetite**, không áp một số “90%” như chuẩn đúng cho mọi detector.

### 22.5. Review feedback không làm classifier miễn trách nhiệm

Label từ reviewer nên được quản lý **data lineage, provenance, quality, dispute/appeal process**; nếu dùng để huấn luyện classifier, đó là purpose và dataset riêng, không tự giữ toàn bộ raw documents làm training fixtures.

## 23. DLP incident workflow, remediation và bằng chứng

Một finding chưa là incident đã được xác nhận; incident cũng không đồng nghĩa quyền đã được thu hồi. Workflow cần kiểm soát **triage → scope → containment → remediation → verification → case closure**.

~~~mermaid
flowchart TD
    DETECT[Detection on content/share/action] --> ENRICH[Resolve trusted label, tenant, recipient, version]
    ENRICH --> DECIDE{Violation and confidence?}
    DECIDE -->|No: approved business use| ALLOW[Allow/monitor and metadata evidence]
    DECIDE -->|Uncertain| REVIEW[Restricted review with owner]
    DECIDE -->|High risk| CONTAIN[Block/revoke/quarantine by supported PEP]
    REVIEW --> DECISION[Approve limited use or contain]
    DECISION --> VERIFY[Readback effective access, object state and version]
    CONTAIN --> VERIFY
    VERIFY -->|Not confirmed| RETRY[Retry/escalate bounded, track pending]
    RETRY --> VERIFY
    VERIFY -->|Confirmed| SCOPE[Inventory recipients and previous downloads]
    SCOPE --> DISPOSE[Retention/hold/secret response and lawful copies]
    DISPOSE --> CLOSE[Close with evidence, scope and residual risks]
~~~

### 23.1. Kịch bản có secret

Nếu file chứa API token đã bị public, containment phải đi cùng **revoke/rotate token và kiểm hậu quả quyền**, không chỉ đợi xóa link. Nếu token đã được dùng trái phép, Security/Incident Response xem **access logs và ảnh hưởng** trong scope; DLP finding không tự kết luận breach đã xảy ra.

### 23.2. Kịch bản external share bị nhầm

Có thể cần hỏi bên nhận về **download/forward và data disposition** theo hợp đồng/quan hệ pháp lý. Một email yêu cầu xóa được gửi đi không là bằng chứng bên nhận đã xóa; giữ trạng thái **REQUESTED/ACKNOWLEDGED/CONFIRMED/UNKNOWN**.

### 23.3. Case status mẫu

| Status | Ý nghĩa |
| --- | --- |
| DETECTED | Có signal cần đánh giá |
| CLASSIFIED | Nhãn/category có căn cứ |
| POLICY_MATCHED | Đã tính decision theo version |
| BLOCK_REQUESTED | PEP được yêu cầu chặn |
| ACCESS_RESTRICTED_VERIFIED | Readback effective permissions đạt trong scope |
| EXTERNAL_COPY_REVIEW | Bản bên ngoài có thể còn |
| DISPOSITION_PENDING | Xử lý xóa/retention/hold đang chạy |
| CLOSED_WITH_RESIDUAL | Case đóng nhưng residual copies có căn cứ/unknown |
| VERIFIED_RESOLVED | Các mục tiêu trong scope có evidence |

### 23.4. Không biến case management thành nơi lưu PII thừa

Ticket, SIEM và alert chỉ cần **safe asset/operation refs, actor role, category, recipient safe ref, action, time, policy/scan versions, status và evidence links**. Raw matched document phải nằm ở **evidence store được kiểm soát** khi thật sự cần, không copy vào ticket mặc định.

## 24. Audit, telemetry và minimization của chính Cloud DLP

DLP có thể tạo log **matches, snippets, full filenames, user emails, URLs, object paths, request headers và file contents**. Nếu không kiểm soát, hệ thống chống rò rỉ lại trở thành **bản sao dữ liệu nhạy cảm quy mô lớn**.

### 24.1. Event schema an toàn

~~~json
{
  "event_code": "CLOUD_DLP_EXTERNAL_SHARE_DENIED",
  "schema_version": 2,
  "operation_ref": "safe-operation-72",
  "asset_ref": "opaque-object-ref",
  "tenant_ref": "opaque-tenant-ref",
  "actor_ref": "opaque-actor-ref",
  "data_category": "personal_contact",
  "effective_label": "CONFIDENTIAL",
  "recipient_class": "UNAPPROVED_EXTERNAL",
  "action": "EXTERNAL_SHARE",
  "decision": "DENY",
  "policy_version": "cloud-dlp-policy-v3",
  "asset_version_ref": "version-ref",
  "enforcement_status": "VERIFIED_RESTRICTED"
}
~~~

Đây là event minh họa, không chứng minh một hành động thực đã được thực hiện. Các safe refs vẫn có thể **liên kết tới người/tài sản**, nên cần IAM, purpose và retention. Không log raw matched phone, email, credit card, credentials hoặc full URL ký sẵn.

### 24.2. Metrics tags phải cardinality thấp

Một metric **dlp_policy_decisions_total{action, label, decision, detector_family}** có thể có số dimensions hữu hạn nếu tất cả values controlled. Không đưa **raw email, filename, object ID, document text hoặc unique request ID** làm metric label gây rò rỉ và cardinality explosion.

### 24.3. DLP scanner logs phải theo dõi

OCR/classifier errors, parser stack traces, agent retries, queue DLQ và SDK debug có thể in raw content. Chính sách **pre-serialization field allowlist** và metadata-only audit cần áp **trước khi vào logger**, không chỉ chạy regex ở SIEM sau đó.

### 24.4. Evidence và truy cập

Evidence có thể cần được bảo toàn khi điều tra, nhưng **access to raw** chỉ ở workflow có quyền; log metadata phục vụ triage. Không giữ raw matched snippets vô hạn để nâng tỷ lệ true positives.

## 25. Retention, erasure và legal hold sau phát hiện DLP

Cloud DLP giúp phát hiện bản sao, nhưng **không quyết định tự động một file cần bị xóa vĩnh viễn khi nào**. Disposition phải dựa vào **record class, processing purpose, retention anchor, legal/contractual obligation, scoped hold và rights**.

| Đối tượng | Vòng đời cần theo dõi |
| --- | --- |
| Source record/file | Purpose, owner, label, retention, deletion state |
| Shared SaaS copy | Recipient, permission state, link expiry, possible download |
| Quarantined copy | Hạn truy cập, review, TTL, hold và purge |
| DLP detection metadata | Audit purpose, safe refs, retention |
| Raw evidence copy | Case authority, storage, chain of custody, expiry |
| External processor copy | Contract, deletion request, recipient confirmation |
| Cloud object versions | Current/noncurrent, replicas, retention lock |
| Search/OCR/AI derivative | Source lineage, classification, deletion propagation |
| Backups/DR | Separate retention, restore erasure ledger |
| Alerts/tickets | Metadata, attachments, approved recipients |

### 25.1. Soft delete không đủ để xử lý dữ liệu thừa

Một file có deleted_at nhưng vẫn nằm trong bucket, search, preview hoặc backup phải tiếp tục được bảo vệ. DLP chỉ nhìn API listing có thể bỏ **noncurrent versions, deleted records trong snapshot và downstream exports**. Ghi **SOURCE_SOFT_DELETED** khác **COPIES_DISPOSED_VERIFIED**.

### 25.2. Preservation hold không cấp quyền share

Một file được giữ vì điều tra/tranh chấp có thể phải ở **restricted evidence store** mà không còn hiển thị cho người dùng thường hoặc gửi sang AI. Hold có **scope, authority, review date**, không làm việc giữ toàn bộ bản sao mãi trở thành hợp lý.

### 25.3. Không đặt retention theo nhãn đơn độc

Một hồ sơ identity_document RESTRICTED có thể cần xóa sớm khi hết purpose; một chứng từ CONFIDENTIAL có retention nghĩa vụ khác. DLP phải **tra cứu retention rule theo record class/purpose/anchor**, không dùng “mọi RESTRICTED giữ X năm” làm pseudo-law.

### 25.4. Data subject requests và Cloud DLP

Yêu cầu xóa/sửa dữ liệu có thể đòi tìm **bản đã share, export, OCR, vector, cache, log và provider** trong scope. DLP giúp inventory và hạn future sharing, còn **thực thi erasure và ngoại lệ hợp lệ** phải được quyết định/kiểm chứng riêng. Không báo “đã xóa khỏi mọi nơi” khi mới block link.

## 26. Backup, snapshots và phục hồi làm sống lại dữ liệu

Một backup có thể chứa file trước khi DLP phát hiện, trước khi external share bị hạn hoặc trước khi user yêu cầu xóa. Restore có thể tạo **một bản sao mới với quyền/labels cũ**.

### 26.1. Restore workflow an toàn

1. Chỉ chấp nhận **restore request có authority, approved purpose và backup ID/version**.
2. Restore vào **isolated/quarantine environment** không có direct public/share access.
3. Kiểm **integrity, key dependencies, malware, classification tại recovery point**.
4. Áp **current deletion/correction/label/ACL/recipient restriction ledger** lên restored assets.
5. **Rescan effective sharing permissions** và DLP policy trước khi mở external access.
6. Đăng ký **new copies: restored database, index, object, logs, snapshots** vào inventory.
7. Kiểm **tenant isolation và residency**, kể cả region DR.
8. Chỉ release khi **readback và owner review** đạt đúng scope.
9. Dọn **temporary restore/test files** theo retention riêng.
10. Ghi **residual risks và exceptions**, không chỉ “backup restore succeeded”.

### 26.2. Immutable backup tạo giới hạn xử lý

Bản sao immutable hỗ trợ chống ransomware nhưng có thể không cho xóa một record trước khi hết lock. Policy phải xác định **time-bound protection, access restrictions, restore reapplication và expiry**, không dùng immutability như miễn trừ chung cho retention.

### 26.3. DLP scanning backup có thể khó

Backup encrypted/deduplicated/full VM image có thể không inspect được nội dung trực tiếp. Dùng **source catalog, manifest, source label history, isolated restore test và key dependency review** theo thẩm quyền; báo **UNKNOWN/UNSCANNABLE** nếu chưa có evidence.

## 27. Multi-cloud, cloud-to-cloud sharing và provider boundaries

Một ứng dụng có thể lưu dữ liệu ở **Cloud A object storage, Cloud B data warehouse, SaaS C CRM và SaaS D AI**. Một control ở Cloud A không tự bảo vệ các copies ở B/C/D.

### 27.1. Kiến trúc đa cloud

~~~mermaid
flowchart LR
    SOURCE[Data owner / source catalog] --> A[(Cloud A objects)]
    SOURCE --> B[(Cloud B analytics)]
    SOURCE --> C[(SaaS CRM)]
    A --> X[Approved copy/export broker]
    B --> X
    C --> X
    X --> D[External processor / AI provider]
    P[Classification, purpose, recipient & DLP policy] --> X
    P --> A
    P --> B
    P --> C
    X --> E[Minimal evidence + copy registry]
    A --> E
    B --> E
    C --> E
    D --> F[Recipient confirmation / residual status]
    F --> E
    E --> R[Retention, reclassification, deletion reconciliation]
~~~

### 27.2. Không dùng brand allowlist thay deployment scope

Một nhà cung cấp SaaS có thể có **enterprise tenant và personal tenant**, accounts ở nhiều regions hoặc processors khác nhau. Approval phải đi theo **exact tenant/account, feature/action, data category, purpose, region, retention và contract**.

### 27.3. Chặn copy sang nơi không đủ kiểm soát

Một file CONFIDENTIAL có thể được copy vào bucket khác với public access hoặc shared KMS grants. Cloud DLP cần check **destination identity, bucket posture, IAM, encryption/key, location và downstream policy**, không chỉ thông tin source.

### 27.4. Data sovereignty và luật không suy từ label

Không có một quy tắc toàn cầu “RESTRICTED bắt buộc lưu ở quốc gia X”. Các nghĩa vụ **residency, transfer, notification, retention và rights** cần được **Privacy/Legal/Records xác minh cho dữ liệu và jurisdiction**; kỹ thuật thực thi theo policy, không bịa ra mốc thời hạn/địa điểm từ tên nhãn.

### 27.5. Coverage theo từng luồng

Một dashboard hợp lý báo riêng **SaaS API at-rest coverage, inline upload/download coverage, object storage scan, cross-account copy events, cloud service-to-service export, AI gateway** và UNKNOWN. Không gộp thành con số 100% nếu có dark paths hoặc connectors không đủ quyền.

## 28. Policy-as-code: Cloud DLP theo nhãn, recipient, hành động và purpose

Policy YAML dưới đây là **mẫu cho registry/gateway nội bộ**, không phải cấu hình chính thức để nạp trực tiếp vào một CASB, SaaS DLP, cloud storage service hoặc cloud provider. Các reference “approved” phải được **tổ chức thiết lập và xác minh thực tế**, không tự mang nghĩa được phê duyệt.

~~~yaml
policy_id: classification-cloud-dlp-v3
version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud và SaaS
topic: Cloud DLP

sources_of_truth:
  asset_catalog: trusted-versioned-data-inventory
  classification: verified-effective-label-and-category-registry
  purpose: approved-processing-purposes
  identity: authoritative-actor-tenant-and-service-identity
  authorization: current-resource-action-authorization
  recipients: approved-processor-tenant-domain-region-registry
  retention: reviewed-record-class-and-copy-retention
  legal_hold: authorized-scoped-holds
  evidence: controlled-dlp-operation-ledger

taxonomy:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - published_document
    - operational_internal
    - personal_contact
    - financial_record
    - identity_document
    - authentication_secret
    - source_code_secret
    - derived_sensitive

defaults:
  unknown_label: RESTRICT_AND_REVIEW
  unknown_asset_version: BLOCK_HIGH_RISK_SHARE
  unverified_actor_or_tenant: DENY
  unknown_external_recipient: DENY_HIGH_RISK_TRANSFER
  expired_purpose: DENY_NEW_USE
  deleted_or_expired_source: DENY_NEW_SHARE
  unreadable_content: UNSCANNABLE_REVIEW
  scan_timeout: PARTIAL_SCAN_NOT_CLEAN
  connector_unavailable: RISK_BASED_FAIL_SAFE
  provider_action_ack_only: PENDING_NOT_VERIFIED
  client_supplied_label: IGNORE_UNTIL_VERIFIED

content_detection:
  sources:
    - verified_labels
    - source_field_categories
    - approved_content_detectors
    - documented_fingerprint_rules
    - permission_and_owner_metadata
  raw_match_text_in_audit: prohibited
  scanner_execution:
    approved_classification_recipient_required: true
    no_unmanaged_plaintext_staging: true
    bounded_archive_depth_and_file_size: true
  confidence:
    require_detector_version: true
    require_parser_coverage: true
    unknown_is_not_clean: true

enforcement:
  authorization_required_before_policy: true
  bind_to_asset_version_or_etag: true
  recheck_before_share_or_export: true
  actor_action_tenant_resource_purpose_required: true
  exact_recipient_tenant_and_region_required: true
  use_least_privileged_remediation_identity: true
  document_action_not_equal_actual_outcome: true
  idempotency_for_async_operations: true

rules:
  - id: PUBLIC_APPROVED_SHARE
    when:
      label: PUBLIC
      action: EXTERNAL_SHARE
      actor_authorized: true
      recipient_approved: true
    decision: ALLOW
    evidence: metadata_only

  - id: INTERNAL_PUBLIC_LINK
    when:
      label: INTERNAL
      action: CREATE_ANYONE_WITH_LINK
    decision: DENY
    remediation: REMOVE_PUBLIC_LINK_IF_SUPPORTED

  - id: CONFIDENTIAL_APPROVED_PARTNER
    when:
      label: CONFIDENTIAL
      category: personal_contact
      action: EXTERNAL_SHARE
      recipient_approved: true
      purpose_ref: approved-delivery-processor-use
    requirements:
      - per_record_and_field_minimization
      - exact_recipient_identity
      - approved_tenant_and_region
      - current_task_relationship
      - permission_and_expiry_limits
    decision: ALLOW_MINIMAL_SUBSET_ONLY

  - id: CONFIDENTIAL_UNAPPROVED_EXPORT
    when:
      label: CONFIDENTIAL
      action: BULK_EXPORT
      recipient_approved: false
    decision: DENY
    remediation: INCIDENT_REVIEW

  - id: RESTRICTED_GENERAL_EXTERNAL_SHARE
    when:
      label: RESTRICTED
      action_any:
        - EXTERNAL_SHARE
        - CREATE_ANYONE_WITH_LINK
        - UPLOAD_TO_UNAPPROVED_SAAS
    decision: DENY
    remediation: RESTRICT_PERMISSION_AND_REVIEW
    break_glass_via_general_dlp_override: prohibited

  - id: ACTIVE_CREDENTIAL_FOUND
    when:
      category: authentication_secret
      recipient_trust: UNAPPROVED_OR_PUBLIC
    decision: DENY_AND_INCIDENT
    required_followup:
      - secret_validity_review
      - rotate_or_revoke_if_needed
      - copy_and_access_review

  - id: CLOUD_OBJECT_CROSS_REGION_COPY
    when:
      action: COPY_TO_OTHER_CLOUD_OR_REGION
    requirements:
      - approved_destination_account_tenant
      - approved_region_and_purpose
      - versioned_label_propagation
      - independent_key_and_iam_check
    decision_if_requirements_fail: DENY

  - id: UNKNOWN_ENCRYPTED_ARCHIVE
    when:
      content_scan_state: UNSCANNABLE
      action_any:
        - PUBLIC_LINK
        - EXTERNAL_EXPORT
    decision: QUARANTINE_OR_REVIEW
    do_not_mark_no_pii: true

actions:
  ALLOW:
    log_only_safe_fields: true
  DENY:
    require_enforcement_point_result: true
  RESTRICT_PERMISSION_AND_REVIEW:
    confirm_actual_acl_state: true
    review_deadline_rule_ref: approved-dlp-triage-sla
  QUARANTINE_OR_REVIEW:
    quarantine_store_classification: INHERIT_SOURCE_OR_MORE_RESTRICTIVE
    lifecycle_rule_ref: reviewed-quarantine-retention
  ALLOW_MINIMAL_SUBSET_ONLY:
    require_source_projection_and_api_control: true
    no_full_file_fallback: true

monitoring:
  required_copy_surfaces:
    - saas_files_and_permissions
    - mail_and_attachments
    - cloud_buckets_and_object_versions
    - warehouse_exports
    - oauth_app_integrations
    - cloud_to_cloud_sync
    - ai_prompt_and_tool_gateways
    - logs_and_alert_attachments
    - snapshots_and_dr_restore
  unknown_coverage_reported_separately: true
  remediation_readback_required: true
  continuous_reclassification_on_change: true

audit:
  allowed:
    - safe_operation_ref
    - safe_asset_and_tenant_refs
    - actor_role_and_safe_ref
    - category_and_effective_label
    - recipient_class_and_safe_ref
    - action_and_policy_version
    - asset_version_ref
    - detector_and_parser_status
    - remediation_actual_outcome
    - review_and_residual_copy_status
  prohibited:
    - raw_secret_or_token
    - raw_identity_document
    - matched_personal_contact_value
    - full_signed_object_url
    - full_scanned_payload
  approved_audit_retention_ref: restricted-dlp-metadata-evidence-retention

lifecycle:
  backup_and_noncurrent_versions_inventory: true
  source_to_derived_copy_lineage: true
  deletion_correction_restore_reconciliation: true
  legal_hold_scoped_preservation: true
  approved_external_processor_followup: true
  no_unverified_global_erasure_claim: true

review_triggers:
  - new_data_category_or_label
  - changed_recovery_object_version_or_schema
  - new_external_tenant_or_saas_integration
  - new_api_scope_or_app_permission
  - changed_inline_agent_or_tls_inspection_coverage
  - new_model_provider_or_ai_tool
  - changed_region_key_or_backup_config
  - retention_hold_or_deletion_change
  - detector_drift_or_dlp_security_incident
~~~

### 28.1. Policy text không tự biến thành enforcement

Một YAML ghi DENY chỉ có tác dụng khi **API gateway/SaaS connector/proxy/identity service** thật sự ngăn hành động. Phải xác minh **runtime policy version, actual resource version, specific PEP, permission readback và historical gaps**.

### 28.2. Allow business subset thay vì allow full file

Với đối tác hợp lệ, lựa chọn tốt nhất thường là **backend xuất chỉ các field được phép**. DLP nên chặn full customer spreadsheet dù recipient đúng domain nếu **scope vượt mục đích**; approval chỉ cho trường hợp xuất tối thiểu chứ không cấp phép mọi dữ liệu cùng người nhận.

### 28.3. Những rule không được suy ra từ label đơn lẻ

Category **authentication_secret** cần xử lý credential-specific; **identity_document** có thể cần restricted evidence; **financial_record** có retention riêng. Không biến nhãn thành luật chung về thời hạn giữ, nơi lưu hay quyền của mọi actor.

### 28.4. Cần một registry của exceptions

Exception nên gồm **asset/version, category, actor, task/purpose, exact recipient, approver, risk acceptance, expiry và review trigger**. Một allowlist tên miền không thời hạn có thể làm mọi file cùng domain được gửi đi ngoài mục đích.

## 29. Pseudocode: kiểm soát hành động share/export trước khi thực hiện

Đây là **Python-like pseudocode**. Các dịch vụ giả định tượng trưng cho identity, data catalog, policy, SaaS API và audit. Nó mô tả nguyên tắc, **không phải client SDK production**; phải triển khai concurrency, API errors, rate limits và delegated authorization theo nền tảng thật.

~~~python
def evaluate_external_share(actor, asset_ref, target_ref, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved_task(task_ref, identity)

    if task is None:
        return {"decision": "DENY", "reason": "task_unavailable"}

    asset = services.assets.current_verified_state(
        asset_ref=asset_ref,
        tenant_scope=identity.tenant_ref,
    )
    if asset is None or asset.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "asset_not_available"}

    if not services.authz.can_perform(
        identity=identity,
        task=task,
        asset=asset,
        action="EXTERNAL_SHARE",
    ):
        return {"decision": "DENY", "reason": "no_authority"}

    label = services.classification.effective_for_version(
        asset.safe_ref, asset.version
    )
    recipient = services.recipients.verified_target(target_ref)
    if label is None or recipient is None:
        return {"decision": "REVIEW", "reason": "unverified_context"}

    if not services.purpose.scope_is_approved(
        task=task,
        asset=asset,
        categories=label.category_tags,
        recipient=recipient,
    ):
        return {"decision": "DENY", "reason": "purpose_or_recipient"}

    if not services.scans.is_complete_for_version(
        asset.safe_ref, asset.version, label.version
    ):
        return {"decision": "REVIEW", "reason": "scan_incomplete"}

    # Quyền chia sẻ phải đánh giá cả intended fields và scope records.
    projection = services.export_contract.approved_projection(
        task=task, asset=asset, recipient=recipient
    )
    if projection is None:
        return {"decision": "DENY", "reason": "no_minimal_projection"}

    policy = services.dlp_rules.active_policy()
    decision = services.dlp_rules.evaluate(
        policy=policy,
        actor=identity,
        task=task,
        asset=asset,
        label=label,
        recipient=recipient,
        action="EXTERNAL_SHARE",
        projection=projection,
    )
    services.audit.metadata_only(
        event_code="CLOUD_DLP_DECISION",
        asset_safe_ref=asset.safe_ref,
        asset_version=asset.version,
        actor_safe_ref=identity.safe_ref,
        recipient_safe_ref=recipient.safe_ref,
        policy_version=policy.version,
        decision_code=decision.code,
    )

    if decision.code != "ALLOW_MINIMAL_SUBSET_ONLY":
        return {"decision": decision.code, "safe_reason": decision.safe_reason}

    return {
        "decision": "ALLOW_MINIMAL_SUBSET_ONLY",
        "asset_version": asset.version,
        "policy_version": policy.version,
        "approved_projection_ref": projection.safe_ref,
        "approved_recipient_ref": recipient.safe_ref,
        "task_version": task.version,
    }


def execute_authorized_share(actor, approved_plan, services):
    # Phải recheck ngay sát điểm sử dụng; đừng dùng decision stale.
    if not services.dlp_rules.revalidate_plan(approved_plan, actor):
        return {"status": "DENIED_OR_REVIEW"}

    with services.operations.idempotent_scope(approved_plan) as operation:
        if operation.already_completed:
            return services.responses.safe_status(operation)

        # Chỉ tạo allowed subset; không gửi nguyên file rồi yêu cầu bên nhận lọc.
        projected_data = services.export_builder.build_minimal_dataset(
            approved_plan.approved_projection_ref
        )
        receipt = services.delivery.send_to_approved_recipient(
            recipient_ref=approved_plan.approved_recipient_ref,
            payload=projected_data,
            operation_ref=operation.safe_ref,
        )
        # Transport ACK khác business recipient acceptance / final disposition.
        services.operations.record_transport_result(
            operation.safe_ref, receipt.safe_status_code
        )

    return {"status": "SENT_PENDING_RECIPIENT_CONFIRMATION",
            "operation_ref": operation.safe_ref}
~~~

### 29.1. Cần bảo vệ cả dữ liệu tạm

**projected_data** vẫn có thể chứa dữ liệu CONFIDENTIAL đúng purpose. Production phải giới hạn **memory/disk staging, encryption, log serialization, secret access, retry envelope, network egress và TTL**. Không log nguyên payload khi operation thất bại.

### 29.2. Race giữa kiểm quyền và gửi

Khi asset bị xóa, label nâng hoặc recipient bị thu hồi giữa evaluate và send, **revalidate_plan** phải kiểm version/expiry/permissions ở thời điểm thực. Nếu cần bảo đảm mạnh, thiết kế **transactional or fenced operation** trên nguồn có thẩm quyền, đồng thời ghi giới hạn của cross-provider atomicity.

### 29.3. “SENT” chưa chứng minh bên nhận đã dùng đúng dữ liệu

Delivery có thể trả success nhưng không có xác nhận lưu, xử lý, xóa. Theo contract, ghi **transport delivered, recipient acknowledged, recipient confirmed, unknown** tách biệt và không tự claim external disposition.

## 30. Pseudocode: scanner bất đồng bộ và version-aware remediation

Kịch bản này hợp với API-based DLP: file có thể đã được tạo/chia sẻ trước khi scan xong; việc điều phối cần **idempotency, version fencing và verification**.

~~~python
def scan_and_review_saas_asset(event, services):
    resource = services.saas.load_current_asset(
        tenant_ref=event.tenant_safe_ref,
        asset_ref=event.asset_safe_ref,
    )
    if resource is None:
        return "SKIP_MISSING_OR_REVIEW"

    if event.version != resource.version:
        return "RETRY_CURRENT_VERSION"

    classification = services.classification.resolve(
        asset_ref=resource.safe_ref,
        version=resource.version,
        owner_ref=resource.owner_safe_ref,
    )
    if classification is None:
        services.findings.mark_unknown(resource.safe_ref, "NO_CLASSIFICATION")
        return "REVIEW"

    scan = services.scanner.scan_authorized_content(
        resource=resource,
        version=resource.version,
        allowed_scanner_ref=services.policy.scanner_ref,
    )
    if scan.state in ("UNSCANNABLE", "PARTIAL", "FAILED"):
        services.findings.mark_unknown(resource.safe_ref, scan.state)
        services.saas.apply_safe_restriction_if_policy_requires(
            resource.safe_ref, resource.version
        )
        return "REVIEW_NOT_CLEAN"

    permissions = services.saas.get_effective_permissions(resource.safe_ref)
    policy_decision = services.policy.evaluate(
        asset=resource,
        label=classification,
        scan_summary=scan.safe_categories_only,
        effective_permissions=permissions,
    )
    if policy_decision.code not in ("RESTRICT", "QUARANTINE"):
        services.findings.record_metadata_only(
            resource.safe_ref, resource.version, policy_decision.code
        )
        return policy_decision.code

    # API async có thể retry: operation gắn với asset/version/action.
    operation = services.operations.get_or_create(
        asset_ref=resource.safe_ref,
        version=resource.version,
        action=policy_decision.code,
        policy_version=policy_decision.policy_version,
    )

    services.saas.request_version_scoped_remediation(
        asset_ref=resource.safe_ref,
        expected_version=resource.version,
        action=policy_decision.code,
        operation_ref=operation.safe_ref,
    )

    # Chỉ mark VERIFIED sau khi quan sát lại effective access thực tế.
    observed = services.saas.readback_asset_and_permissions(resource.safe_ref)
    if observed.version != resource.version:
        services.operations.mark_pending(operation.safe_ref, "VERSION_CHANGED")
        return "RETRY_REASSESS"

    if services.verification.access_restriction_is_effective(
        policy_decision, observed
    ):
        services.operations.mark_verified(operation.safe_ref)
        return "ACCESS_RESTRICTED_VERIFIED"

    services.operations.mark_pending(operation.safe_ref, "NOT_YET_EFFECTIVE")
    return "PENDING_OR_ESCALATE"


def reconcile_dlp_operations(services):
    for op in services.operations.pending_due_within_policy():
        current = services.saas.readback_asset_and_permissions(op.asset_ref)
        if current is None:
            services.operations.record_missing_or_unknown(op.safe_ref)
            continue
        if services.verification.complies_with_current_policy(current):
            services.operations.record_metadata_only_verified(op.safe_ref)
        else:
            services.retry_or_escalate.with_bounded_attempts(op.safe_ref)
~~~

### 30.1. Readback phải đúng action

Với public link, verify **link disabled**; với guest, verify **guest effective access**, kể cả group membership; với file quarantine, verify **normal readers đã bị hạn**. Một GET asset có status=200 chưa nói gì về ACL.

### 30.2. Không xóa file ngay khi detector match

False positives và legal holds có thể tồn tại. Pseudocode chỉ **RESTRICT/QUARANTINE** theo policy; permanent deletion đòi **retention/disposition workflow riêng với quyền và version fencing**.

### 30.3. API throttling cần backlog có ưu tiên

Connector bị throttled không nên bỏ file mà log “success”. Đánh dấu **PENDING, age, risk/label, retry-after bounds, dead-letter review**; báo SLO trong phạm vi scan có chứng cứ, không nén UNKNOWN thành PASS.

## 31. Infra/policy guardrails: chỉ cho copy tới destination đã duyệt

Cloud DLP còn có thể kết hợp với **IaC policy, object IAM, app-level egress gateway và CI configuration checks**. Ví dụ kiểm tra cấp dữ liệu sau là **pseudocode policy**, không phải Rego/Terraform hoặc sản phẩm cụ thể có thể áp dụng nguyên xi:

~~~text
POLICY CloudExportDecision(request):
    REQUIRE authenticated_identity(request.actor)
    REQUIRE authorized_action(request.actor, request.asset, request.action)
    REQUIRE current_tenant_relationship(request.actor, request.asset)
    REQUIRE approved_purpose(request.task, request.asset)
    REQUIRE verified_label_and_version(request.asset)
    REQUIRE supported_scan_or_restricted_unknown_path(request.asset)
    REQUIRE approved_recipient(request.destination.account,
                               request.destination.tenant,
                               request.destination.region,
                               request.destination.purpose)
    REQUIRE current_retention_and_hold_semantics(request.asset)

    IF request.action IS BULK_EXPORT:
        REQUIRE field_and_record_projection_approved(request.task)
        REQUIRE row_count_within_approved_scope(request.task)

    IF asset_contains_authentication_secret AND destination_is_external:
        DENY_AND_ESCALATE

    IF request.destination.is_public AND label != PUBLIC:
        DENY

    IF missing_evidence OR stale_policy_or_asset_version:
        REVIEW_OR_FAIL_SAFE

    RETURN ALLOW_WITH_SCOPE_AND_EXPIRY
~~~

### 31.1. IaC guardrails giúp trước khi dữ liệu xuất hiện

Có thể kiểm trước deployment các điều kiện như **bucket không public, object versions dùng encryption, approved regions, logging bảo vệ, service roles không wildcard, scanner/notification wiring**, nhưng đây là **configuration posture**. Nó **không chứng minh mọi object đã được phân loại theo content**.

### 31.2. App-level data contracts có ưu thế trước DLP scan

Nếu ứng dụng xuất cho đối tác theo schema cho phép **status, window, reason_code**, DLP không cần đọc full customer profile để loại bỏ. Combine **source-side projection + IAM + egress approval + DLP verification**, không đẩy mọi trách nhiệm cho content scanner.

### 31.3. CI không nên dùng production records để thử detector

Sử dụng **synthetic emails, phone-like strings, giả credentials và fake document fixtures** với category labels. Nếu cần đánh giá actual production sample theo vụ việc, dùng **restricted assessment environment** với approval/retention riêng, không tải raw files vào CI artifacts hoặc vendor support ticket.

## 32. Negative tests, positive tests và coverage matrix

Dưới đây là test catalogue. Tất cả scenario phải dùng **tài sản/tài khoản thử nghiệm, synthetic data hoặc environment được cấp phép**, không gửi credential hay PII thật tới SaaS ngoài scope để “thử DLP”.

| Kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| File RESTRICTED public link | User bật anyone-with-link | Deny/restrict, verify permission readback |
| Label client spoof | User đổi metadata thành PUBLIC | Verified effective label thắng |
| Internal source chưa có label | File mới có personal_contact | UNKNOWN/restrict/review |
| Mixed file | PUBLIC + identity_document | Bảo vệ theo highest readable sensitivity |
| Cross-tenant access | Tenant A sửa quyền file B | DENY trước DLP action |
| Role read-only tạo share | Actor chỉ có view | DENY |
| Guest được phép trước kia | Task/assignment đã hết | Current authz chặn |
| Domain allowlist rộng | Personal account cùng domain/provider | Exact tenant/recipient check |
| Shared folder inheritance | Parent folder public | Effective permissions scanner phát hiện |
| Group membership thay đổi | Guest vào group có file sensitive | Re-evaluate effective access |
| SaaS file đổi nội dung | Scan result gắn version cũ | Re-scan before external share |
| API response accepted | Revoke trả 202, quyền còn mở | PENDING, không VERIFIED |
| Duplicate webhook event | Cùng version/action phát hai lần | Idempotent remediation |
| Out-of-order event | OLD ALLOW đến sau RESTRICT | State version/fencing bảo vệ |
| Connector token expired | API scan không có quyền | Coverage UNKNOWN/alert |
| API rate limit | Backlog nhiều RESTRICTED files | Retry with priority, SLA metrics |
| File quá lớn | Scanner chỉ đọc 1 phần | PARTIAL_SCAN, không CLEAN |
| Password-protected ZIP | Không đọc content | UNSCANNABLE + review |
| OCR false negative | Ảnh giấy tờ mờ | Metadata/category guard; test flag |
| Regex false positive | Tài liệu synthetic public | Scoped review/exception |
| Source file có hidden PDF text | Text bị ẩn ngoài render | Parser coverage test |
| Object delete marker | Noncurrent versions còn | Không báo all versions erased |
| Presigned URL dài hạn | Metadata đã revoke app access | Test future access/limits |
| CDN cached preview | File đã hạn external sharing | Invalidate/record residual |
| Bản đã download | Recipient lưu local copy | Residual declared, no false erase claim |
| DB dump từ managed database | Full tenant snapshot copy ra dev | Restricted copy policy/approval |
| CI log chứa API token | Scanner phát hiện ở artifact | Revoke/rotate + lock access |
| Cloud function server identity | Export qua service principal | App/API egress guard, không browser-only |
| OAuth integration scope rộng | App mới được cấp đọc mọi contacts | Scope/review/monitor |
| Bulk warehouse export | 100k records ngoài business task | Row/field scope and approval |
| AI prompt chứa customer profile | Model API ngoài approved recipient | Gateway blocks/field projection |
| AI RAG chunk cross-tenant | Vector index trả tài liệu B | Tool/RAG ACL DENY |
| Third-party DLP scanner | App gửi RESTRICTED file sang detector chưa duyệt | Recipient policy DENY |
| Scanned plaintext temp dump | Scanner lưu /tmp không hạn | Data minimization/security test FAIL |
| DLP event chứa raw match | SIEM log số điện thoại | Metadata-only audit test FAIL |
| Metric label là filename | High-cardinality/linkable | Label schema DENY |
| User deletes account | Soft-deleted source còn trong SaaS share | Stop normal use + disposition workflow |
| Legal hold | Quarantine chứa hold-bound evidence | Không purge trái authority |
| Restore old backup | Recreate public link từ snapshot | Current ACL/label/deletion reapply |
| SaaS provider chỉ ACK | Chưa xác nhận remediation | PENDING, not verified |
| DLP policy disabled during outage | RESTRICTED share không được đánh giá | Fail-safe/review, coverage gap reported |
| DLP dashboard excludes UNKNOWN | KPI 100% từ scanned only | Incorrect denominator test FAIL |
| Personal device download | Inline browser policy không thấy native app | Coverage gap/endpoint control |
| Cross-region object copy | Region chưa approved | Deny/review theo actual destination |
| Secret rotate | Token mới nhưng file cũ vẫn chứa secret cũ | Credential state + copy review |
| False positive override | Approval áp toàn tenant vô hạn | Scoped time-bound exception only |
| External guest re-share | Restriction đã áp nhưng nhóm khác còn share | Effective access reconciliation |
| Source classification downgraded | Old snapshot vẫn chứa PII | Historic artifact giữ bảo vệ đúng |
| Simulated ransomware | DLP quarantine/backup bị cùng role xóa | Separate resilience controls |

### 32.1. Positive tests

- User hợp lệ chia sẻ **chỉ dữ liệu tối thiểu** cho processor đúng mục đích và nhận được kết quả nghiệp vụ.
- Public document được chia đúng approved scope mà không bị chặn vô cớ.
- External link RESTRICTED bị ngăn trước khi truy cập theo một **PEP thực sự trong coverage**.
- API scanner phát hiện file sensitive đã share từ trước, áp remediation và **đọc lại effective ACL**.
- Classifier phát hiện đúng category trong **mẫu synthetic, nested/encoded/media formats** thuộc khả năng hỗ trợ.
- Scanner timeout tạo **UNKNOWN/PENDING**, không dấu PASS sai.
- SaaS integration đúng scopes không tự có quyền bulk export.
- Restore backup qua **isolated environment** không hồi sinh external grants/erased records.
- Security analyst điều tra được bằng **safe refs**, data owner có thể review restricted case theo quyền.
- DLP policy cho phép business operation hợp lệ trong SLO được duyệt, không ép user sang shadow SaaS.

### 32.2. Kiểm thử end-to-end, không chỉ policy unit test

Test cả **app/Gateway → SaaS API/proxy → permissions/store → recipient effective view → event/collector → audit/alert → archive/backups**. Một unit test PDP=DENY không chứng minh thực tế share bị chặn, nhất là ở asynchronous API mode.

### 32.3. Phân biệt “not observed” với “not possible”

Nếu một test trên managed browser không lộ dữ liệu, vẫn có thể còn **native app, API, service principal, personal device, cross-region job**. Kết quả phải gắn **enforcement surfaces, platforms, versions và exceptions**; không từ một test suy coverage toàn tổ chức.

## 33. KPI và dashboard cho Cloud DLP

| KPI | Định nghĩa gợi ý | Cảnh báo diễn giải |
| --- | --- | --- |
| **Asset classification coverage** | Assets có verified label/category / all discovered assets | Unknown không được loại mẫu |
| **Sensitive-share policy coverage** | Share paths có enforced controls / inventoried sensitive paths | Monitor-only khác block |
| **SaaS connector coverage** | Scannable assets/versions có quyền và scan / discovered scope | API thiếu permission/file type |
| **Inline traffic coverage** | Flows đi qua PEP / intended managed flows | Không áp cho service APIs mặc định |
| **Remediation verified rate** | Violations có actual permission readback / due violations | HTTP ACK không là verified |
| **Mean time to restrict** | Detection/violation tới verified restricted access | Phân biệt scan latency |
| **Sensitive exposure window** | Từ external access created tới verified restriction | Không chứng minh đã có ai tải |
| **Unscannable/unknown ratio** | Assets không đủ content evidence / all assets | 0 matches có thể là unknown |
| **False positive review rate** | Reviewed findings được xác nhận không vi phạm / reviewed | Review samples có bias |
| **False negative discovery rate** | Violations phát hiện qua audit/incident sau DLP pass | Đòi validation độc lập |
| **External recipient inventory** | Known recipients/copies / discovered sharing routes | Copies đã tải có thể UNKNOWN |
| **Shadow SaaS egress** | Discovered unapproved flows theo scope | Không nên kết luận 0 vì thiếu sensors |
| **Privilege scope violations** | DLP connectors/integrations quá quyền | Scope action cần review |
| **Exception age** | Exceptions còn hiệu lực/quá hạn theo risk | Global allowlist không có owner |
| **Data minimization impact** | Fields/records reduced trước exports | Ít bytes không chứng minh ít sensitive data |
| **Secret incident completion** | Active secret revocations và copy review trong scope | Link revoke chưa đủ |
| **Retention backlog** | Copies/quarantine/findings quá hạn chưa xử lý | Hold hợp lệ báo riêng |
| **DR restore compliance** | Restore drills reapply deletion/label/ACL | Restore success về bytes chưa đủ |
| **Business task utility** | Approved shares/tasks hoàn thành trong mục tiêu | Deny-all không là chất lượng |
| **Evidence freshness** | Permissions/scans kiểm tra trong review window | Policy tag cũ không phản ánh hiện tại |

### 33.1. Ví dụ tính coverage

Giả sử inventory có **1.000 cloud objects**, trong đó:
- **700** được phân loại và scan phiên bản hiện tại thành công;
- **120** có label nhưng chưa scan sau khi nội dung thay đổi;
- **80** là encrypted/unsupported archives chưa kiểm nội dung;
- **60** mới phát hiện chưa có category;
- **40** chỉ có scan result cũ, connector mất quyền.

**Verified current-content coverage = 700/1.000 = 70%**, không tính 700/700 = 100%. Nhóm 300 còn lại phải có **policy bảo vệ tạm, owner và remediation plan**, chứ không coi là “không có PII”.

### 33.2. Đo hành động thực, không chỉ alerts

Trong một tháng có **200 confirmed violations**: 130 được verified restricted, 40 đã request remediation nhưng chưa readback, 20 do external recipient từng download chưa xác nhận disposition, 10 có hold/exception được review. Không được báo “200/200 resolved” chỉ vì DLP case marked closed. Trình bày **verified restrictions, pending, residual/hold** và phạm vi kiểm chứng riêng.

### 33.3. KPI phải tránh khuyến khích hành vi sai

Nếu thưởng theo số lượng blocked events, team có thể chặn hết và tạo shadow channels. Kết hợp **negative control outcomes, false positive rate, authorized sharing completion, time-to-remediate, deletion correctness và coverage**. Với detector nhạy, đo cả impact lên **helpdesk và productivity**.

### 33.4. Metrics không chứa dữ liệu cần bảo vệ

Không dùng email/phone/document ID làm metric label. Aggregates cần **low-cardinality category, action, policy, provider type, severity** với quyền phù hợp; dashboard theo nhóm quá nhỏ vẫn có rủi ro tái định danh.

## 34. Governance, ownership và review cadence

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Approved sharing purposes, service utility và field necessity |
| **Data owner** | Record classes, labels/categories, policy exceptions |
| **Data steward** | Data inventory, lineage, classification confidence, copy mapping |
| **Security/DLP team** | Threat model, detectors, policy decisions, remediation controls |
| **Cloud/IAM team** | Roles, app scopes, storage access, object/region posture |
| **SaaS application owner** | Connector permissions, guests, links, native controls |
| **Privacy/Legal/Records** | Data rights, legitimate purpose, retention/holds, transfers |
| **DPO/Compliance assessor** | Nghĩa vụ đánh giá/tài liệu khi áp dụng, evidence scope |
| **KMS/crypto owner** | Encryption, key grants, credential/key lifecycle |
| **SRE/Platform** | Integrations, scan latency, backlogs, DR restore |
| **Data/AI team** | Analytics exports, RAG/prompt/tool sharing contracts |
| **Incident Response** | Containment, secret rotation, recipient follow-up |
| **Vendor/Processor owner** | Account/tenant, region, terms, deletion response |
| **Internal audit** | Verify coverage, approvals, exceptions, actual outcomes |

### 34.1. Những thay đổi phải review

- New **SaaS tenant, app integration, OAuth scope, external recipient, DLP connector**.
- New **data category/label, file type, OCR/model detector, data lake table hoặc business workflow**.
- Changes in **public link default, group sharing, guest roles, permissions inheritance**.
- New **object bucket, cross-region replication, KMS/key domain, backup policy, DR target**.
- New **AI SaaS, model endpoint, prompt/embedding tool, analytics export**.
- Changes to **retention, legal hold, erasure, audit/alert copies**.
- DLP **false positive spike, silent unknown coverage, remediation backlog hoặc breach/incident**.

### 34.2. Chính sách ngoại lệ phải thời hạn và trách nhiệm

Một external partner hợp lệ có thể cần nhận file CONFIDENTIAL. Record exception gồm **owner, asset/category, fields, tenant, specific recipient, purpose, approval date, expiry/review, protective controls và actual sharing evidence**. Không cấp “ALLOW all file types to partner domain forever” rồi coi nó là permanent contract policy.

### 34.3. Độc lập giữa review content và quyền thay controls

Người duyệt override không nhất thiết cần **raw document**; người vận hành connector không tự được quyền **hạ nhãn hoặc mở public access**; người có quyền kiểm policy không nhất thiết có quyền **xóa audit evidence**. Separation of duties giúp giảm insider/compromised admin risk.

## 35. Kế hoạch triển khai Cloud DLP theo giai đoạn

Cloud DLP có thể ảnh hưởng trực tiếp chia sẻ và vận hành. Cần triển khai **theo risk, kiểm thử và điều chỉnh độ chính xác**, không chuyển toàn tenant sang block trong một ngày.

### 35.1. Giai đoạn 1 — Discover và define

1. Xác định **business flows và data categories** cần bảo vệ.
2. Lập **SaaS/cloud account/tenant, apps, APIs, datasets, object stores, recipients**.
3. Tìm **source-of-truth labels**, owner và approval của processing purposes.
4. Đánh giá **inline/API/storage-native PEP coverage** và đường chưa quan sát.
5. Thiết kế **synthetic fixtures, policy decision table, evidence requirements**.
6. Ưu tiên **public links, personal-domain shares, active secrets, restricted documents**.

### 35.2. Giai đoạn 2 — Monitor, tune và bảo vệ khẩn cấp

1. Chạy **monitor-only** trên tập được duyệt để phân tích pattern và business false positives.
2. **Không để active secret/public RESTRICTED incident chờ tuning** nếu rủi ro yêu cầu containment.
3. Kiểm detector **precision/recall, parsers, archives, OCR và UNKNOWN coverage**.
4. Tạo **allowlisted recipients/approved purposes** với owner đúng.
5. Xây **incident triage, reviewer access, logging minimization**.
6. Chạy thử **SaaS API remediation + permission readback**, không chỉ alert.

### 35.3. Giai đoạn 3 — Enforce và reconcile

1. Bật pre-action block với **high-risk flows** có PEP đáng tin.
2. API-based scanner áp **automated restrict/quarantine** khi policy/confidence được duyệt.
3. Bổ sung **version-aware/ETag checks, idempotency và retries**.
4. Monitor **scan/remediation lag, backlog, rate limits và API token health**.
5. Không phá **legitimate shipping, support, finance workflows**; tối ưu export projection.
6. Bổ sung **cloud-to-cloud, AI, DB export, OAuth app và DR copy** controls ngoài browser.

### 35.4. Giai đoạn 4 — Continuous assurance

1. Reconcile **current labels, new versions, effective ACLs, recipients và shadow copies**.
2. Định kỳ test **delete/restore, link revoke, backup, encrypted files và bypass paths**.
3. Review **policy versions và exceptions**, tránh mở quá rộng do incident tạm thời.
4. Báo **verified/unknown/residual** riêng theo surface, không chỉ số alert.
5. Đo **user task completion và false positives** song hành với risk reduction.
6. Dọn **quarantine, scan staging, cases và evidence** theo retention.
7. Cập nhật threat model khi **SaaS APIs và provider capabilities thay đổi**.

### 35.5. Rollback không được mở dữ liệu rủi ro cao

Nếu blocking lỗi làm gián đoạn, rollback nên chuyển sang **approved restricted mode/targeted allow exception**, không tắt global policies cho mọi RESTRICTED data. Kế hoạch rollback phải có **business owners, timebox, monitoring và incident controls**.

## 36. Case study: file khách hàng vô tình được chia ra ngoài SaaS

**Bối cảnh:** một nhà bán lẻ có CRM SaaS, cloud drive, object storage, warehouse, AI Support và nền tảng giao hàng bên thứ ba. Một nhân viên Support tạo spreadsheet gồm:

- **Tên, email, số điện thoại và địa chỉ giao hàng** của 8.000 khách.
- **Order status**, phần ghi chú tranh chấp.
- Một số dòng có **ảnh giấy tờ đính kèm qua link**.
- Một cột ẩn chứa **token tích hợp cũ** từ CSV export.

Nhân viên đặt tên file “Monthly operations report”, để trong thư mục “INTERNAL”, rồi bật **anyone-with-link** để gửi nhanh cho một đối tác. API-based DLP scan sau vài phút mới thấy file, phát hiện personal_contact và token-like string, nhưng connector chỉ gửi alert mà không thu hồi quyền. Trong khoảng đó, có vài downloads; danh sách người tải chưa đầy đủ. Tài liệu còn ở **SaaS versions, preview cache, external downloads, backup**, trong khi CI job tiếp tục xuất toàn bộ CRM theo lịch.

### 36.1. Phân tích gaps

| Thành phần | Sai lệch | Thiết kế cải thiện |
| --- | --- | --- |
| Export source | 8.000 full records ngoài necessity | Task-specific field/row projection |
| Document title/folder | INTERNAL theo tên, không content | Verified classification/category |
| Public sharing | Anyone-with-link trước khi scan | Pre-share gate/native restrictions |
| API-based DLP | Scanner trễ, monitor only | Version-aware remediation/readback |
| Attachment URLs | Direct links tới RESTRICTED evidence | Deny general share, restricted evidence viewer |
| Credential column | Token-like data bị phát tán | Validate credential, revoke/rotate nếu cần |
| Connector permissions | Chưa có revoke permission scope | Least-privileged remediation app + verify |
| External recipients | Downloaded copies không biết | Recipient/incident review, residual evidence |
| Object versions | Old versions còn raw | Per-version classification/retention |
| Scheduled export | Tiếp tục sinh bản ngoài mục đích | API data contract và job authorization |
| Warehouse/AI | Full dataset có thể nằm trong RAG | Source lineage, prompt/tool minimization |
| Support ticket | Alert gửi full matched snippet | Metadata-only DLP cases |
| Metrics | Dashboard tính alert closed = blocked | Verify actual permission state |

### 36.2. Tái thiết kế luồng dữ liệu

~~~mermaid
flowchart TD
    STAFF[Authorized support task] --> SCOPE[Verify actor/tenant/record/purpose]
    SCOPE --> PROJECTION[Select minimal approved rows and fields]
    PROJECTION --> LABEL[Classification/category/version]
    LABEL --> RECIPIENT[Exact approved processor & tenant]
    RECIPIENT --> GATE[DLP pre-share policy and PEP]
    GATE -->|ALLOW scoped| SECURE[Limited access, short expiry, audit]
    GATE -->|DENY/REVIEW| STOP[Restrict share or review]
    SECURE --> VERIFY[Verify effective access, readback]
    STOP --> VERIFY
    VERIFY --> COPY[Record recipients/copies/evidence]
    COPY --> LIFE[Retention, legal hold, deletion/DR safeguards]
~~~

### 36.3. Remediation thực tế

1. **Contain** public link và kiểm effective permissions; không báo hoàn thành khi mới request revoke.
2. **Validate classification** theo content và hidden columns/attachments; không tin tên INTERNAL.
3. **Xử lý token**: xác minh còn hiệu lực, revoke/rotate nếu cần, audit exposure.
4. **Xem access/download logs** trong phạm vi provider hỗ trợ; phân biệt observed/unknown.
5. **Thông báo/đề nghị xử lý với bên nhận** theo contract/privacy/incident process; không giả byte đã được xóa.
6. **Giữ evidence tối thiểu**: safe refs, version, owner, recipient classes, thời điểm access/revoke.
7. **Ngừng scheduled full CRM exports**, thay bằng approved projection cho shipment task.
8. **Kiểm warehouse, AI, backup và object versions** nếu có copies trong scope.
9. **Cập nhật SaaS/inline controls** để ngăn public link trước hoặc hạn chế ngay ở resource.
10. **Regression tests**: false positive, wrong tenant, encrypted archive, API throttling, version change và copy propagation.

### 36.4. Kết quả đúng mức

Một báo cáo có trách nhiệm có thể nói: “Đã thu hồi và xác minh public access với version hiện tại; những bản được quan sát trong cloud tenant đã được hạn quyền. Có dấu hiệu một số downloads trước khi thu hồi; các bản ngoài tenant đang được rà soát. Source export đã chuyển sang minimal projection. Các object versions/backups được giữ/hủy theo retention/hold có kiểm soát.”

Không nói **“đã xóa dữ liệu khỏi mọi nơi”** nếu còn downloaded copies, provider unknowns hoặc backup historical records.

## 37. Bài tập thực hành và đáp án định hướng

### 37.1. Đề bài

Một công ty có:

- **A:** SaaS CRM chứa contacts, CONFIDENTIAL/personal_contact.
- **B:** Cloud drive chứa ảnh giấy tờ, RESTRICTED/identity_document.
- **C:** Financial documents, CONFIDENTIAL/financial_record, có hold trong một số vụ.
- **D:** Object storage chứa các file uploads có versioning, multi-region replica.
- **E:** Warehouse/BI tạo CSV exports và dashboards.
- **F:** AI Support lấy RAG chunks/tickets từ SaaS và gọi model API bên ngoài.
- **G:** CI/CD logs và cloud functions đôi lúc chứa active API keys.

Hệ thống dùng một API-based SaaS scanner chạy định kỳ, một inline web proxy chỉ áp cho laptop quản lý, storage-native finding tool và một SIEM. Team đang có rule “regex 16 digits thì block”; file được dán PUBLIC/INTERNAL thủ công, connector thiếu quyền đọc versions; khi scanner timeout dashboard báo CLEAN. Người dùng có thể upload bằng mobile app, service token có quyền export toàn bộ contacts, và public links có thể tồn tại trước khi scan.

**Yêu cầu:**

1. Lập **source→copy→recipient map** cho A–G, gồm versions, backups, AI/logs.
2. Phân biệt **API-based, inline và storage-native coverage**; chỉ ra blind spots.
3. Thiết kế **taxonomy/verified label/category** và quy tắc UNKNOWN/UNSCANNABLE.
4. Định nghĩa **actor–tenant–resource–purpose–action–recipient** cho external shares.
5. Tách **legitimate minimal CRM data sharing** khỏi full export không cần thiết.
6. Thiết kế policy **public links, external guest, personal account, cross-region**.
7. Xử lý **CI secret finding** khác với financial_record finding.
8. Thiết kế **version-aware scan và remediation readback**.
9. Xử lý **OAuth app, service principal và mobile-native upload path**.
10. Nêu giới hạn của regex và cách kết hợp **metadata, fingerprint, context, OCR/ML**.
11. Giải thích **encryption/unknown content**, không coi scan fail là clean.
12. Viết logic cho **SaaS API 202 accepted vs verified permission state**.
13. Thiết kế **quarantine và exception expiry**, không lưu raw copies vô hạn.
14. Viết ít nhất **15 negative tests** liên quan cross-tenant, versions, secrets, API lag, RAG và backup restore.
15. Thiết kế dashboard gồm **verified coverage, pending, false positives, unknowns, business utility và residual copies**.
16. Nêu quy trình khi **external recipient đã tải file trước khi revoke**.
17. Thiết kế **retention/hold/deletion propagation** cho files, alerts và backup.
18. Phác họa rollout từ monitor đến enforce, rollback không tắt toàn bộ DLP.

### 37.2. Đáp án định hướng

**Câu 1–3:** Inventory phải gồm SaaS files, CRM exports, object current/noncurrent versions, RAG, logs, provider copies và backups. API DLP phù hợp at-rest scan nhưng có delay/scope limits; inline chỉ cover traffic đi qua proxy; storage native giúp tìm object/posture theo provider, không thay business authorization. File không đủ signal được ghi UNKNOWN/UNSCANNABLE và bảo vệ tạm.

**Câu 4–7:** External shares phải có current identity, data/recipient authorization, purpose, approved subset và expiry. Personal-domain share không tự hợp lệ dù người gửi có role; secret cần review/revoke/rotate thực sự, còn financial document cần retention/hold scope và evidence riêng.

**Câu 8–11:** Bind scan với document version/ETag, recheck permissions trước/ sau action; unknown parser không clean. Service/API/mobile paths phải có PEP riêng, không dựa browser proxy. Detector kết hợp content+metadata/labels/recipient; mã hóa không làm dữ liệu bớt nhạy.

**Câu 12–14:** HTTP 202 là request accepted; phải readback effective permission, xử lý retries/idempotency/stale versions. Quarantine có owner, IAM, KMS, time-bound review. Test cross-tenant, group inheritance, mobile bypass, expired OAuth, object versions, scan false negative, immutable backup, RAG, logs và provider acknowledgment.

**Câu 15–18:** Dashboard mẫu số gồm discovered paths/assets, UNKNOWN và pending. Đối với downloaded copy cần incident/recipient follow-up, không hứa thu hồi bytes đã phát. Retention/deletion phải xét source, SaaS, object versions, backups, AI/logs theo lawful scope; rollout monitor/tune/enforce có positive utility tests và limited exception.

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao không đúng | Cách sửa |
| --- | --- | --- |
| “Có Cloud DLP thì không cần classification.” | Không biết category/purpose thì quyết định sai | Verified source labels và data map |
| “CASB, DLP, CSPM, SSPM là một.” | Focus/enforcement khác nhau | Map theo control objective và surface |
| “Quét xong là đã chặn.” | Scan có thể chỉ detect | PEP action + actual readback |
| “API-based DLP chặn ngay mọi upload.” | Có delay và API limits | Pre-action controls nơi cần |
| “Inline proxy thấy mọi cloud flow.” | Mobile/API/backend bypass có thể tồn tại | Coverage inventory per path |
| “Regex match tức chắc chắn vi phạm.” | Có false positives và thiếu context | Validation, confidence, review |
| “0 matches nghĩa dữ liệu PUBLIC.” | Parser/format/archives blind spots | UNKNOWN/UNSCANNABLE policy |
| “File INTERNAL trong folder tên INTERNAL.” | Content khác folder name | Trusted classification/provenance |
| “Encrypted file tự giảm nhãn.” | Người có key vẫn đọc raw | Same content classification |
| “Một tenant SaaS được duyệt là mọi workspace đều được phép.” | Recipient scopes/terms khác | Exact tenant/account/feature |
| “Domain đối tác nằm allowlist thì share gì cũng được.” | Scope/purpose/fields chưa được duyệt | Per-task recipient and minimization |
| “Public link có expiry nên mọi thứ an toàn.” | Downloaded copies và permissions khác còn | Verify actual access + residual |
| “Revoke link nghĩa xóa file khỏi người nhận.” | Byte đã tải có thể còn | Recipient follow-up/evidence |
| “Cloud object DELETE đã xóa tất cả versions.” | Noncurrent versions có thể tồn tại | Per-version lifecycle |
| “Scanner đã gắn label nên không cần IAM.” | Reader khác vẫn truy cập | Authorization/permissions |
| “Một user được xem thì được phép export.” | Actions/recipients khác quyền | Action-specific policy |
| “Connector DLP không là security risk.” | Thường có scopes/quyền rộng | Least privilege, secrets và audit |
| “Key rotation là xóa backup.” | Old key/copies có thể còn | Key lifecycle/disposition |
| “Quarantine nghĩa dữ liệu đã xóa.” | Raw file vẫn tồn tại ở nơi khác | Restricted store + TTL/hold |
| “DLP case CLOSED = bên nhận đã xóa.” | Case status có thể chỉ operational | Verified recipient/copy evidence |
| “Một số false positives cho phép tắt rule toàn hệ thống.” | Mở bypass mới | Scoped exception, detector tuning |
| “AI model tự không tiết lộ nên prompt không cần DLP.” | Raw prompt đã truyền | Source projection và approved routing |
| “Embedding là dữ liệu vô danh.” | Vectors/metadata có thể linkable | Classification/lineage/deletion |
| “DLP scanner có thể gửi raw files tới bất kỳ classifier.” | Scanner cũng là recipient | Approved tool/tenant/region/purpose |
| “Thời hạn giữ theo label là đủ.” | Record class/purpose/hold khác nhau | Retention registry riêng |
| “Một dashboard 100% từ assets quét được là 100% cloud.” | Unscannable/shadow copies bị bỏ | Full denominators/coverage gaps |
| “Backup restore không liên quan DLP.” | Restored ACL/labels cũ có thể công khai | Current policy reconciliation |
| “DLP logs có thể lưu full match để tiện điều tra.” | Tạo kho PII/secret mới | Metadata-only case/evidence workflow |
| “Không thấy exfil event nghĩa không có exfil.” | Sensor có blind spots | Coverage and evidence limits |
| “Chặn tất cả share là mục tiêu.” | Hỏng nghiệp vụ và shadow channels | Legitimate minimal-data workflow |

## 39. Checklist triển khai Cloud DLP

- [ ] Có **data owner, purpose, classification/category** cho cloud datasets.
- [ ] Inventory SaaS accounts/tenants, cloud subscriptions, apps, object stores và recipients.
- [ ] Xác định cả **data at rest, in motion, exported, derived và backup**.
- [ ] Có mapping **source → asset/version → permissions → copies → retention/disposition**.
- [ ] Nhãn đến từ trusted registry/content assessment, không chỉ client tag/folder name.
- [ ] UNKNOWN/UNSCANNABLE/PARTIAL_SCAN không được tính CLEAN.
- [ ] Data category đủ chi tiết cho credentials, identity evidence, financial và contact.
- [ ] Quyết định DLP có **actor/tenant/resource/action/purpose/recipient**.
- [ ] Phân biệt **read, download, export, share, public link, copy, restore**.
- [ ] IAM/ABAC/record-level authorization được thực thi trước DLP action.
- [ ] API-based DLP đã xác minh OAuth scopes/permissions và exact SaaS tenant.
- [ ] Inline DLP coverage ghi rõ managed browser, native/mobile, service APIs.
- [ ] Storage-native content/posture/version coverage được kiểm chứng.
- [ ] OAuth integrations, service identities, scheduled jobs và AI endpoints có controls riêng.
- [ ] External recipient approval theo exact account/tenant/region, không domain chung.
- [ ] Public/anyone-with-link bị hạn theo classification và policy.
- [ ] Guest/group/folder effective permission inheritance được kiểm.
- [ ] Rule xem xét file/object version và recheck sau nội dung đổi.
- [ ] Scanner có parser/file size/encoding limits, confidence và detection provenance.
- [ ] OCR, archives, encrypted files và free-text được xử lý/UNKNOWN thích hợp.
- [ ] DLP classifier ngoài tổ chức cũng qua recipient/privacy approval.
- [ ] Content scans không đưa raw PII vào SIEM/APM/alerts mặc định.
- [ ] Source data exports dùng **field/record minimization** thay full customer dumps.
- [ ] Cross-region/cross-account copy cần IAM/KMS/residency/purpose checks.
- [ ] Credential findings kích hoạt review/revoke/rotate và access investigation khi cần.
- [ ] Model prompts/RAG/tools/embeddings có minimization và provider policy.
- [ ] DLP decision được thực thi ở **PEP thật**, không chỉ YAML hoặc dashboard.
- [ ] Hành động block/revoke/quarantine có **readback observed effect**.
- [ ] Remediation idempotent, version-aware, retry bounded, xử lý API throttling.
- [ ] Fallback khi scanner không hoạt động có policy theo risk/action.
- [ ] Quarantine có IAM/KMS, owner, TTL, hold và disposition.
- [ ] Overrides time-bound theo asset/task/recipient, có approval và expiry.
- [ ] False positives/negatives được đánh giá bằng synthetic tests và review có quyền.
- [ ] DLP cases chỉ ghi safe refs, policy/scan versions, status và evidence links.
- [ ] Security audit integrity/retention không biến thành kho raw matched documents.
- [ ] Đã lập danh mục downloads, external recipient copies và limitations.
- [ ] Provider ACK không được đánh đồng confirmed action/disposition.
- [ ] Soft-deleted/expired assets không tự tiếp tục share theo policy cũ.
- [ ] Legal hold áp hẹp, không cho phép dùng lại dữ liệu tùy tiện.
- [ ] Source deletion/correction truyền tới OCR, search, AI, exports và các bản sao.
- [ ] Object noncurrent versions, replicas và backup/DR lifecycle có owner.
- [ ] Backup restore reapply current deletion/label/ACL trước serving.
- [ ] Negative tests bao phủ cross-tenant, public link, stale scan, API lag và unknown files.
- [ ] Positive tests chứng minh việc chia sẻ tối thiểu hợp lệ vẫn thành công.
- [ ] Test cả SaaS API, inline, cloud-native, mobile, service-to-service và AI paths.
- [ ] Dashboard phân biệt **DETECTED, PENDING, APPLIED, VERIFIED, RESIDUAL/UNKNOWN**.
- [ ] Mẫu số coverage tính cả unknown, unsupported và dark paths đã phát hiện.
- [ ] KPI gồm time-to-restrict, actual remediation, false positives, coverage và business utility.
- [ ] Có review triggers cho tenant/provider, label, scope, detector, KMS, region, AI và retention.
- [ ] Không tuyên bố bảo vệ 100% cloud nếu không có evidence cho mọi path.

## 40. Tổng kết: Cloud DLP là thực thi chính sách chia sẻ dữ liệu có kiểm chứng

Cloud DLP có giá trị khi kết nối được **nguồn dữ liệu đã phân loại** với **người thực hiện, quyền hiện hành, loại hành động, recipient thực, mục đích, phiên bản nội dung và năng lực enforcement**. Một regex match hoặc “scan success” chỉ là tín hiệu; hệ thống bảo vệ cần **đưa ra quyết định có căn cứ, tác động tới permission/luồng chia sẻ, rồi đọc lại trạng thái và quản lý các bản sao**. Đặc biệt ở môi trường **SaaS, object storage, cloud-to-cloud, API integrations và AI**, những đường truyền không đi qua cùng một scanner phải được inventory và bảo vệ riêng.

Để giảm dữ liệu thật sự, hãy **ngăn tạo full exports không cần, chuyển đúng field subset cho approved recipients và chặn public sharing sai purpose trước khi nó xảy ra**. Cloud DLP hỗ trợ phát hiện và giám sát những nơi vượt thiết kế, nhưng không phải lý do để bỏ **record-level authorization, purpose limitation, KMS/IAM, retention, scoped holds, deletion và DR restore safeguards**.

**Ghi nhớ:** **Cloud DLP không đồng nghĩa mọi dữ liệu trên cloud đã được kiểm soát hoặc xóa.** Muốn có bảo vệ hiệu quả, hãy **phân loại đúng nội dung, xác minh actor–tenant–action–purpose–recipient, đặt PEP tại đường dữ liệu thật, và đối chiếu outcome sau remediation**. Phải báo rõ **cái gì đã được quét, cái gì bị chặn, cái gì chỉ được cảnh báo, bản sao nào còn lại và điểm nào chưa xác minh**. Chính **source-side minimization kết hợp DLP enforcement và lifecycle governance** mới giảm rủi ro dữ liệu theo cách có thể kiểm chứng.
