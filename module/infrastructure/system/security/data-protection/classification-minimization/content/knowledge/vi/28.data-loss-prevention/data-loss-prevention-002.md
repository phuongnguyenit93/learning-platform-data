# Ngăn upload trái phép — Kiểm soát luồng đưa dữ liệu ra ngoài bằng Data Loss Prevention (DLP)

## 1. Ngăn upload trái phép là gì?

**Ngăn upload trái phép** là việc **phát hiện và ngăn dữ liệu bị tải lên hoặc chuyển đến một ứng dụng, tài khoản, đích lưu trữ hay người nhận không được cho phép**. Trong thực hành Data Loss Prevention (DLP), “upload” có thể là hành động chọn tệp rồi bấm nút **Upload**, nhưng cũng có thể là:

- Kéo thả một tệp công việc vào dịch vụ lưu trữ cá nhân.
- Đính kèm bảng khách hàng vào biểu mẫu, ticket hoặc cuộc trò chuyện.
- Gửi dữ liệu qua API, webhook hoặc tích hợp SaaS.
- Đồng bộ thư mục làm việc sang cloud account không được phê duyệt.
- Đưa tệp dữ liệu vào công cụ phân tích, dịch vụ AI, website chuyển đổi định dạng hoặc email.
- Tải tài liệu vào repository, công cụ quản lý dự án hoặc dịch vụ chia sẻ tệp.
- Chuyển nội dung từ ứng dụng được quản lý sang thiết bị hoặc tài khoản không thuộc phạm vi quản trị.

**Trái phép** không chỉ có nghĩa “người dùng không có tài khoản”. Một nhân viên đã đăng nhập hợp lệ có thể được quyền **xem** dữ liệu nhưng không có quyền **upload nó lên cloud cá nhân**; một đối tác đã ký hợp đồng có thể được nhận dữ liệu đơn hàng tối thiểu, nhưng không được nhận toàn bộ hồ sơ khách hàng.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, kiểm soát upload liên kết với **kiểm kê dữ liệu, phân loại và gắn nhãn, giới hạn mục đích sử dụng, quyền theo bên nhận, masking/redaction, retention, xóa dữ liệu và quản trị bản sao**. Một DLP rule tốt không đơn giản là chặn mọi tệp chứa email; nó quyết định **ai có quyền chuyển dữ liệu nào, cho mục đích nào, tới đâu, dưới hình thức gì và trong khoảng thời gian nào**.

Ví dụ một nhân viên hỗ trợ có thể xem trạng thái đơn và số liên hệ đã mask trong ứng dụng nội bộ. Việc xuất CSV đầy đủ số điện thoại và tải lên trang chia sẻ cá nhân là một hành động **khác quyền, khác mục đích và khác đích nhận**, dù người nhân viên đó vốn có quyền đọc một phần dữ liệu ở hệ thống nguồn.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích DLP ngăn upload khác với kiểm tra file upload đầu vào, antivirus và access control thông thường.
2. Xây chính sách dựa trên **actor × dữ liệu/nhãn × purpose × recipient × destination × action × device**.
3. Phân biệt được đích upload được quản lý với tài khoản cá nhân trên cùng một dịch vụ SaaS.
4. Thiết kế các điểm chặn ở ứng dụng, endpoint, proxy, SaaS/CASB và cloud storage.
5. Phân tích giới hạn phát hiện nội dung bằng label, fingerprint, exact data match, regex, OCR và classification engine.
6. Thiết kế luồng `ALLOW`, `BLOCK`, `QUARANTINE`, `REVIEW`, `WARN` hoặc `REDACT_AND_ALLOW` theo rủi ro.
7. Xử lý dữ liệu ở ZIP, PDF, XLSX, ảnh, API multipart, chunked upload và kết nối mã hóa.
8. Ghi audit/alert đủ căn cứ mà không tạo thêm kho chứa dữ liệu nhạy cảm.
9. Kiểm thử các tình huống giả lập, giảm false positive, đánh giá coverage và phản ứng sự cố.
10. Áp dụng nguyên tắc DLP cho xuất báo cáo, log, bản sao, dữ liệu kiểm thử và dữ liệu phái sinh trong toàn bộ vòng đời.

## 2. “Upload trái phép” phải được định nghĩa theo ngữ cảnh

Cùng một tệp có thể được chuyển hợp lệ trong luồng nghiệp vụ A nhưng bị cấm trong luồng B.

| Tình huống | Đánh giá minh họa | Vì sao |
|---|---|---|
| Ứng dụng giao hàng gửi địa chỉ của **shipment đã phân công** tới nhà vận chuyển được duyệt | Có thể được phép | Purpose giao hàng, recipient hợp lệ, trường tối thiểu |
| Nhân viên upload toàn bộ danh sách khách vào cloud drive cá nhân | Không được phép | Đích ngoài quản trị và vượt mục đích |
| Kế toán chuyển chứng từ đối soát được duyệt vào kho lưu nội bộ hạn quyền | Có thể được phép | Có workflow, owner, classification và retention |
| Nhân viên support gửi screenshot có PII vào kênh chat đông người | Thường phải chặn hoặc review | Người nhận rộng hơn quyền và dữ liệu không tối thiểu |
| Developer tải production database dump lên công cụ chuyển định dạng miễn phí | Không được phép | Bản sao raw dữ liệu thật tới provider chưa được duyệt |
| Developer dùng dữ liệu tổng hợp giả, không chứa secret, trên môi trường test đã duyệt | Có thể được phép | Dữ liệu và destination phù hợp policy |
| Hệ thống upload báo cáo aggregate đã qua disclosure review tới đối tác có hợp đồng | Có thể được phép | Output, purpose, recipient và chia sẻ đã được phê duyệt |
| Service account gửi telemetry raw prompt chứa hồ sơ khách tới công cụ quan sát bên ngoài | Có thể trái phép dù tự động | Luồng egress và người nhận chưa đúng scope |

**Không chỉ đánh giá tệp.** Tên miền `storage.example` có thể có tenant công ty và tenant cá nhân. Một allowlist dựa trên domain đơn lẻ sẽ khó phân biệt nơi nhận. Ngược lại, chặn toàn bộ internet có thể phá chức năng giao hàng, tích hợp và công việc hợp lệ.

### 2.1. Ba câu hỏi trước khi thiết kế rule

- **Dữ liệu nào:** chứa loại thông tin và nhãn gì, có subject/tenant nào, đã được giảm/redact chưa?
- **Ai và để làm gì:** actor, action, task, chủ sở hữu dữ liệu và mục đích đã được duyệt?
- **Chuyển đến đâu:** ứng dụng, cloud tenant/account, vùng lưu, recipient, thiết bị và quyền chia sẻ sau upload?

Một quyết định đúng thường cần **kết hợp** cả ba nhóm chứ không chỉ một giá trị.

## 3. DLP ngăn upload khác antivirus, IAM và upload validation

Các cơ chế liên quan nhưng giải quyết bài toán khác nhau.

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| **DLP (egress/upload)** | Dữ liệu có được rời phạm vi hiện tại tới đích đó không? | Chặn CSV chứa contact khách lên drive cá nhân |
| **IAM/Authorization** | Actor được thực hiện hành động hoặc xem bản ghi nào? | Chỉ analyst được export báo cáo theo tenant |
| **API input validation** | File nhận vào có hợp lệ về cấu trúc/kích thước/loại? | Không nhận file vượt size, định dạng sai |
| **Malware scanning** | File upload/download có nội dung độc hại không? | Quarantine executable độc hại |
| **Data classification** | Nội dung thuộc nhãn/loại dữ liệu nào? | Restricted: thông tin liên hệ khách |
| **Encryption** | Bảo vệ nội dung khi lưu/truyền | TLS, mã hóa object storage |
| **CASB/SSE/SWG** | Nơi thực thi/quan sát chính sách cloud/web | Chặn upload nhạy cảm tới unsanctioned SaaS |
| **Endpoint DLP** | Theo dõi/chặn một số thao tác ở thiết bị | Copy file Protected tới công cụ không được phép |
| **Export minimization** | Tạo output đúng trường/bản ghi | Chỉ đưa số liệu tổng vào file gửi đối tác |
| **Retention/deletion** | Dữ liệu/bản sao tồn tại tới khi nào? | Xóa staging sau DLP review |

Một file có thể **sạch malware nhưng vẫn không được phép upload**. Ngược lại, một file có dữ liệu Restricted có thể được gửi hợp lệ tới bên nhận phù hợp nếu được bảo vệ và giới hạn đúng.

### 3.1. DLP là một lớp, không phải bảo đảm tuyệt đối

Nếu một tuyến truyền không đi qua điểm kiểm soát, DLP ở tuyến đó không thể chặn được. Nếu file được mã hóa end-to-end hoặc không phân tích được, content scanner có thể không thấy bản rõ. Vì thế cần **enforcement gần điểm phát sinh dữ liệu, quyền tại source, quản lý ứng dụng/thiết bị và quan sát coverage**, thay vì tự nhận hệ thống chặn 100% mọi cách chuyển dữ liệu.

## 4. Mối đe dọa và hệ quả của upload trái phép

### 4.1. Các nhóm rủi ro

| Nhóm | Ví dụ | Hậu quả |
|---|---|---|
| **Data exfiltration** | Tệp dữ liệu khách rời hệ thống qua website lạ | Tiết lộ hoặc mất quyền kiểm soát |
| **Purpose drift** | Danh sách support được đưa vào nền tảng marketing mới | Xử lý ngoài mục đích |
| **Cross-tenant disclosure** | Báo cáo tenant A gửi vào workspace tenant B | Rò rỉ giữa khách hàng/tổ chức |
| **Unmanaged copy** | Production data clone sang cloud cá nhân | Khó kiểm kê, retention và xóa |
| **Vendor/AI leakage** | Prompt/file chứa thông tin mật tới provider chưa duyệt | Bên nhận mới và luồng downstream |
| **Accidental sharing** | Nhầm nhóm email, folder public, recipient | Mở rộng đối tượng đọc ngoài ý định |
| **Credential leakage** | Upload config hoặc logs chứa token | Có thể dẫn tới truy cập hệ thống |
| **Reidentification** | Bảng đã bỏ tên nhưng còn ID ổn định, timestamp | Khả năng liên kết/hồ sơ |
| **Recovery gap** | Dữ liệu đã upload có bản sao không thu hồi được | Khó bảo đảm deletion hoàn toàn |
| **Overblocking** | Chặn báo cáo hợp lệ, ảnh hưởng vận hành | Gián đoạn nghiệp vụ và phát sinh shadow workflow |

DLP phải giảm rủi ro thực mà không tạo ra incentive để người dùng **chuyển sang kênh không được quản trị**. Do đó nên kèm **luồng chia sẻ hợp lệ dễ sử dụng**, thông báo rõ ràng và quy trình ngoại lệ.

### 4.2. Threat modeling theo data flow

~~~mermaid
flowchart LR
  U["Employee / app / service"] --> S["Corporate data source"]
  S --> E["Export / local file / API"]
  E --> C{"Managed DLP control"}
  C -->|"Approved"| A["Sanctioned app<br/>approved tenant/recipient"]
  C -->|"Denied"| B["Block + safe audit"]
  C -->|"Review"| R["Restricted quarantine / approval"]
  E -. "Unmanaged path<br/>coverage risk" .-> X["Personal cloud / unknown SaaS"]
  X --> Y["Downstream copies<br/>outside lifecycle"]
  P["Classification, purpose,<br/>recipient and IAM policy"] -.-> C
~~~

Sơ đồ dùng một “DLP control” khái niệm; hệ thống thực có thể kết hợp agent trên máy, network proxy, cloud integration, application gateway và quyền xuất dữ liệu. Đường chấm mô tả **khoảng trống coverage cần quản trị**, không phải đề xuất cách vượt kiểm soát.

## 5. Kiểm kê dữ liệu và gắn nhãn trước khi xây rule

DLP không thể ra quyết định đúng nếu không biết **tài sản, chủ sở hữu, nhãn, mục đích và đối tượng được phép nhận**.

### 5.1. Tối thiểu cần biết về dữ liệu

- `asset_id` và hệ thống nguồn: database, tài liệu, repository, log, CRM, analytics.
- `data_owner`: ai quyết định việc chia sẻ.
- `classification`: Internal/Confidential/Restricted hoặc mức nội bộ tương ứng.
- `data_categories`: contact, định danh, giao dịch, secret, free text, dữ liệu phái sinh.
- `approved_purposes`: hỗ trợ, giao hàng, đối soát, kiểm thử…
- `approved_recipients`: tenant SaaS, nhà vận chuyển, finance, nhà cung cấp đã duyệt.
- `allowed_transformations`: omit, mask, redact, aggregate, tokenize.
- `transfer_constraints`: vùng lưu, thời hạn, mã hóa, loại thiết bị/kết nối.
- `retention/deletion`: thời hạn nguồn và bản sao, bên chịu trách nhiệm xóa.
- `review_triggers`: người nhận/mục đích/nội dung hoặc quy tắc thay đổi.

### 5.2. Ví dụ ma trận theo phân loại

| Loại dữ liệu | Nhu cầu chia sẻ minh họa | Quyết định upload |
|---|---|---|
| Tài liệu công khai đã duyệt | Gửi cho người dùng bên ngoài | Cho phép theo kênh và hợp đồng công bố |
| Tài liệu nội bộ | Chia sẻ trong tenant doanh nghiệp | Cho phép tới workspace quản trị; hạn người nhận |
| Email/phone khách hàng | Giao hàng hoặc hỗ trợ đúng case | Chỉ tới recipient/purpose có quyền, field tối thiểu |
| Báo cáo tài chính gắn khách | Đối soát tài chính | Hạn scope, nhóm quyền, định dạng và kỳ |
| Secrets/API keys | Thường không cần qua upload tệp | Chặn kênh không được duyệt; dùng secret manager |
| Source code nội bộ | Cộng tác qua repo doanh nghiệp | Chỉ repo/account được phép; secret scanning riêng |
| Dữ liệu kiểm thử synthetic | Chạy thử công cụ đã duyệt | Có thể cho phép nếu không mang token thật/PII |
| Bảng tổng hợp/ẩn danh có đánh giá | Gửi báo cáo | Xét nhóm nhỏ, linkability và người nhận |

Mức nhãn **không tự quyết định toàn bộ**. Một dữ liệu Confidential có thể được chuyển đúng thẩm quyền, trong khi dữ liệu không có PII nhưng là bí mật thương mại vẫn có thể bị cấm ở cloud cá nhân.

### 5.3. Label propagation và derived files

Khi dữ liệu được export từ DB sang Excel, biến đổi thành PDF hoặc đưa vào ZIP, nhãn nguồn phải được **xem xét lan truyền/đánh giá lại**. Không tự hạ nhãn vì tệp có tên `report.csv` hoặc vì một bước đã mask một phần giá trị. Một aggregate nhỏ có thể vẫn nhận diện cá nhân; một ảnh có OCR text/metadata nhạy cảm cần đánh giá nội dung.

## 6. Xây dựng policy quyết định upload

Một quyết định DLP nên xem đồng thời **nội dung, người thực hiện, thao tác và đích**.

~~~text
upload_context = {
    actor: trusted_identity,
    action: "upload_file",
    source_asset: asset_or_lineage_ref,
    classification: verified_label,
    detected_categories: scanned_data_categories,
    purpose: approved_business_purpose,
    recipient: approved_recipient_identity,
    destination: app + tenant + account + resource_path,
    device: managed_state + risk_posture,
    transport: channel + security_properties,
    time: current_context,
    file: type + size + validated_structure
}

decision =
    ALLOW | BLOCK | WARN | REQUIRE_APPROVAL |
    QUARANTINE | REDACT_AND_ALLOW | UNKNOWN
~~~

**Các thuộc tính đáng tin phải đến từ identity, policy và app integration**, không chỉ request body. Một client tự gửi `classification=Public` hay `recipient=approved` không phải bằng chứng.

### 6.1. Thứ tự ưu tiên hợp lý

1. **Xác thực và kiểm tra hành động:** actor/service account có quyền upload/export không?
2. **Xác minh recipient/destination:** app, tenant/account, folder, project và người nhận có đúng không?
3. **Kiểm tra row/file scope:** actor có quyền với từng record/file không?
4. **Xác định dữ liệu và nhãn:** label, fingerprint, patterns và scan nội dung.
5. **Tính cần thiết:** upload này có mục đích nghiệp vụ được duyệt, có thể giảm dữ liệu không?
6. **Chọn hành động:** allow, redact, warn, block, quarantine hoặc approval.
7. **Ghi bằng chứng tối thiểu:** event, policy version, outcome và khả năng xử lý tiếp.
8. **Đối soát bản sao/retention:** nếu upload được phép, cần quản trị đích lưu và eventual deletion.

### 6.2. Các hành động policy phải có semantics rõ

| Hành động | Ý nghĩa | Điều kiện/cảnh báo |
|---|---|---|
| **ALLOW** | Tác vụ được phép tiếp tục | Không đồng nghĩa nội dung không nhạy cảm |
| **BLOCK** | Không gửi hoặc không chấp nhận bản upload | Phải bảo đảm chặn **trước lúc dữ liệu rời boundary** nếu muốn cam kết prevention |
| **WARN** | Hiển thị rủi ro trước hành động | Nếu vẫn cho gửi, không được gọi là block |
| **REQUIRE_JUSTIFICATION** | Thu lý do có cấu trúc | Không biến câu “vì công việc” thành giấy phép |
| **REQUIRE_APPROVAL** | Chờ reviewer có thẩm quyền | File chưa được gửi tới đích ngoài khi chưa duyệt |
| **QUARANTINE** | Giữ ở vùng hạn quyền để phân tích | Bản quarantine có nhãn, TTL, owner và audit |
| **REDACT_AND_ALLOW** | Tạo bản tối thiểu đã lọc, kiểm tra lại | Không được gửi bản raw song song |
| **UNKNOWN/ERROR** | Không thể phân loại hay xác thực | Với dữ liệu có rủi ro cao: fail closed hoặc giữ review |

**Một policy không nên cho phép “gửi trước, thu hồi sau” rồi ghi nhận là đã ngăn upload.** Cloud API hoặc browser có thể đã truyền bytes trước khi verdict cuối xuất hiện; phải hiểu rõ cơ chế chặn của sản phẩm được triển khai.

## 7. Các điểm kiểm soát: chặn ở đâu?

Không có một control point bao phủ mọi đường upload. Kiến trúc thường là **defense in depth**.

| Điểm kiểm soát | Có thể thấy/chặn | Giới hạn thường gặp |
|---|---|---|
| **Ứng dụng nguồn / export service** | Row/field policy, mục đích, dữ liệu gốc, file trước khi tạo | Không kiểm soát mọi file người dùng đã có ngoài app |
| **Endpoint DLP agent** | Một số thao tác sao chép/upload của ứng dụng trên máy quản trị | Không bao phủ thiết bị ngoài quản lý, app/OS không hỗ trợ |
| **Browser / enterprise browser** | Upload trên các website hỗ trợ, tenant/account, phiên đăng nhập | Hỗ trợ phụ thuộc browser, connector, mã hóa và chính sách |
| **Secure Web Gateway (SWG)** | Một số lưu lượng web và đích internet | TLS inspection, app-aware parsing, giao thức khác |
| **CASB / SSE** | SaaS sanctioning, session/activity, API scan | Có thể near-real-time hoặc hậu kiểm thay vì chặn inline |
| **Reverse proxy / application gateway** | Upload qua hệ thống tự quản lý | Chỉ bảo vệ tuyến qua proxy |
| **Cloud storage policy** | Upload vào bucket/project/account cụ thể | Không quyết định người có quyền gửi file sang nơi khác |
| **Email/collaboration DLP** | Đính kèm/chia sẻ tới mailbox/channel | Không bao phủ mọi website/API |
| **Repository controls** | Secret scanning, push protections, repo policies | Không áp cho mọi nơi người dùng có thể upload |
| **MDM/device management** | Thiết bị được quản lý, app restrictions | Không phát hiện mọi nội dung hoặc đích độc lập |

### 7.1. Source-side minimization là lớp bảo vệ quan trọng nhất

Nếu nhân viên chỉ được tải file đã giảm trường, lượng dữ liệu có thể đi tới các đích khác đã giảm đáng kể. Ví dụ hệ thống CRM nên có export endpoint **không tạo full customer dump theo mặc định**. DLP ở proxy là lớp bổ sung, không thay authorization và response/export filtering.

### 7.2. Inline prevention khác out-of-band detection

- **Inline enforcement:** chặn trước khi upload hoàn tất hoặc trước lúc đích có thể nhận nội dung, tùy tính năng sản phẩm và giao thức.
- **API-based/post-upload scanning:** dữ liệu có thể đã tới SaaS; scanner phát hiện rồi quarantine/thu hồi/hạn chia sẻ.

Không gọi cơ chế hậu kiểm là “đã ngăn không cho dữ liệu đi ra”. Phải công bố **cửa sổ dữ liệu đã tới đích**, khả năng xử lý và SLA remediation.

### 7.3. Managed vs unmanaged applications

Một app có thể thuộc danh mục **sanctioned** nhưng user đang đăng nhập tài khoản cá nhân. Ngược lại, một app được phép ở tenant công ty có thể có workspace dự án external không được duyệt. Cần xét **tenant ID, account identity, project/folder, sharing permission và recipient** khi nền tảng cung cấp thông tin đáng tin.

## 8. Architecture DLP upload với các ranh giới

~~~mermaid
flowchart TD
  U["Managed endpoint / service"] --> A["Source authorization<br/>export and purpose"]
  A --> B["Minimal allowed payload"]
  B --> C["Upload enforcement point<br/>endpoint / gateway / CASB"]
  P["Policy registry<br/>label + purpose + recipients"] --> C
  C --> D["Classification + content inspection"]
  D --> E{"Verdict"}
  E -->|"ALLOW"| F["Approved app + tenant<br/>least privilege"]
  E -->|"REDACT"| G["Create sanitized derivative<br/>verify output"]
  G --> H{"Verified?"}
  H -->|"Yes"| F
  H -->|"No"| Q["Quarantine / block"]
  E -->|"BLOCK"| X["Stop transmission<br/>safe explanation"]
  E -->|"REVIEW"| Q
  F --> L["Copy register + recipient<br/>retention and deletion"]
  D -. "Metadata only" .-> M["Audit / DLP monitoring"]
  Q -. "Restricted evidence" .-> N["Review owner + expiry"]
~~~

**Quan trọng:** sơ đồ thể hiện điều kiện mục tiêu. Nếu điểm DLP chỉ kiểm tra sau upload, nên thay cạnh “Stop transmission” bằng “hạn chế chia sẻ/xóa/hậu kiểm” và **không báo prevention thành công**.

### 8.1. Trust boundaries

Một đường đi upload có thể vượt nhiều ranh giới:

1. Application/source DB → local staging.
2. Local device/managed workspace → network.
3. Enterprise network → web service.
4. Web service → cloud tenant/account.
5. Tenant SaaS → external users, public link hoặc vendor downstream.
6. Archive/backup của provider → restore/secondary processing.

Mỗi ranh giới cần biết ai giữ bản sao, có quyền gì, khả năng xóa/hạn chế ra sao. DLP ở bước 3 không tự kiểm soát việc người nhận hợp lệ ở bước 4 tạo một public link ở bước 5; cần kết hợp sharing policy và activity monitoring ở đích.

## 9. Nội dung có cấu trúc: field labels, schema, fingerprint, EDM

DLP ngăn upload có thể dựa vào thông tin có cấu trúc hoặc nhận diện nội dung bên trong file.

### 9.1. Label và metadata

Nếu file được export từ ứng dụng có nhãn `Restricted` đã được xác minh, DLP có thể kiểm tra nhãn trước khi cho phép upload. Lợi thế là nhanh và gắn với data owner; hạn chế là **nhãn có thể thiếu, sai, bị mất khi chuyển đổi định dạng hoặc bị client giả mạo**. Nên kiểm tra provenance/label integrity và dùng content scanning hỗ trợ.

### 9.2. Fingerprint/dataset matching

DLP có thể tạo **fingerprint** của tài liệu đã biết hoặc các trường trong dataset cần bảo vệ rồi so sánh với file upload. Cần tránh lưu **raw source dataset** trong mỗi agent/scanner; dùng cơ chế chỉ mục/tokens được thiết kế và bảo vệ theo sản phẩm. Fingerprint không bảo đảm nhận ra mọi biến đổi, và bản fingerprint cũng có thể liên quan dữ liệu nhạy cảm.

### 9.3. Exact Data Match (EDM)

EDM thường hướng đến nhận diện tổ hợp thuộc tính cụ thể của dữ liệu đã biết, ví dụ:

~~~text
Dataset đã duyệt để tạo fingerprint:
  customer_ref + contact_ref + account_category

Candidate upload:
  Một bảng chứa các trường tương ứng theo định dạng được parser nhận diện
~~~

Khác regex chỉ tìm mẫu email hoặc chuỗi số, EDM có thể giảm false positives khi biết **giá trị hoặc tổ hợp thuộc về dataset được bảo vệ**. Nhưng triển khai phải xem:

- Vị trí lưu fingerprint, quyền đọc và rotation.
- Dữ liệu nguồn được phép dùng cho DLP matching hay không.
- Nhiều loại file/encoding/cột biến thể.
- Trường thiếu hoặc định dạng sai.
- Chi phí xử lý và hiệu suất.
- False negative khi dữ liệu được biến đổi hoặc file không parse được.
- Không đưa giá trị matching đầy đủ vào audit thông thường.

### 9.4. Pattern/regex

Pattern có thể nhận biết số điện thoại, email hoặc khóa có cấu trúc. Tuy nhiên:

- Chuỗi có dạng email không chắc là dữ liệu khách hàng thật.
- Chuỗi bí mật có thể không có mẫu chuẩn.
- Dữ liệu bị chia nhỏ thành nhiều cell hoặc bị định dạng khác.
- Một chuỗi không có PII trực tiếp vẫn có thể là bí mật thương mại.

Vì vậy nên kết hợp **mức nhạy cảm, bối cảnh nguồn, người nhận và độ tin cậy** thay vì chặn mọi file chỉ vì chứa ký tự `@`.

### 9.5. Free text và ảnh

Chat, tài liệu, ảnh, PDF, DOCX, ZIP có thể chứa PII, secret hoặc nội dung nhận diện gián tiếp. Detector văn bản và OCR cần đo coverage theo loại file, tiếng Việt, font, kích thước, ảnh scan, metadata và embedded objects. **Không thể coi mọi file “scan passed” là an toàn tuyệt đối**, đặc biệt với dữ liệu phi cấu trúc.

## 10. Multipart upload, file lớn và luồng truyền nhiều phần

Các ứng dụng thường dùng `multipart/form-data`, chunk upload, resumable upload hoặc API nhận object trực tiếp. Một điểm DLP ngăn upload phải hiểu **khi nào nội dung đã được gửi tới đích**.

### 10.1. Multipart upload

~~~text
POST /attachments
Content-Type: multipart/form-data

part 1: metadata
part 2: file content
part 3: optional description
~~~

Nếu chỉ kiểm tra `filename` hoặc content type do client khai, không đủ để phân loại file. Cần:

- Giới hạn kích thước, loại file, số lượng part.
- Kiểm tra content type thực khi có thể; không dựa duy nhất `.pdf`.
- Scan nội dung theo policy trước khi tạo object accessible ở đích.
- Không log multipart raw body.
- Kiểm tra metadata/description và đích nhận như những trường có thể nhạy cảm.
- Quản lý file staging, cleanup và failure states.

### 10.2. Chunked/resumable upload

Một file có thể được gửi thành nhiều chunk; scanner nhìn từng chunk riêng không nhất thiết hiểu đủ nội dung. Tùy sản phẩm, có thể cần **reassemble trong vùng hạn quyền rồi scan trước final commit** hoặc enforcement tại nguồn để ngăn transmission ngay từ đầu.

**Giới hạn thực tế:** nếu các chunk đã được gửi tới dịch vụ ngoài trước khi reassemble, chặn bước finalization không có nghĩa dữ liệu chưa từng đến đích. Cần đánh giá security promise và chọn control point phù hợp với loại dữ liệu.

### 10.3. Pre-signed upload URLs

Một app có thể cấp URL upload trực tiếp vào object storage để tránh đi qua backend. Nếu backend policy chỉ lọc các request gửi qua application server, đường **direct-to-storage** có thể không được kiểm tra nội dung trước khi object xuất hiện.

Thiết kế phòng vệ:

- Xác thực quyền và scope trước khi cấp capability.
- Giới hạn object path, kích thước, loại file, thời hạn và tenant.
- Upload vào **quarantine/private staging**, chưa cho recipient ngoài xem.
- Kiểm tra object sau khi upload **trước khi publish/sharing**.
- Chặn final state hoặc xóa object không đạt.
- Có object lifecycle, versioning và recheck policy.
- Không gọi đó là chặn truyền lên storage nếu bytes đã vào staging; đây là **ngăn phát hành nội dung chưa duyệt**.

### 10.4. API service-to-service

Không giả định upload trái phép chỉ do con người bấm nút. Một batch job hoặc webhook có thể gửi full order entity tới SaaS mới. Cần egress destination allowlist, workload identity, per-recipient data contract và schema validation, kèm monitoring ở API/service mesh hoặc ứng dụng.

## 11. ZIP, tài liệu, hình ảnh và nội dung khó quét

File khó quét không đồng nghĩa file an toàn.

| Định dạng | Dữ liệu có thể bị bỏ sót | Biện pháp cần cân nhắc |
|---|---|---|
| CSV/TSV | Cột thêm, encoding, quoted newline | Parse đúng, field allowlist và content checks |
| XLSX | Sheet ẩn, pivot cache, external link, comment | Inspect workbook package, không chỉ sheet đang hiển thị |
| PDF | OCR text, layer, embedded objects, metadata | Kiểm tra text, ảnh, annotations và attachments |
| DOCX | Track changes, hidden text, comments, embeds | Parse mọi thành phần tài liệu |
| ZIP/7z | Tệp con, archive lồng, password protection | Giới hạn độ sâu/size, đánh giá trạng thái unscannable |
| Ảnh/scans | Chữ trên ảnh, EXIF GPS, thumbnail | OCR và metadata extraction khi phù hợp |
| Audio/video | Lời nói, subtitles, frames, metadata | Quy trình phân tích phù hợp và human review |
| JSON/XML | Nested arrays, fields động, payload nhúng | Schema allowlist và parser |
| Code/repository | Secret, config, dữ liệu test thật | Secret scanning và repo destination control |
| Parquet/data lake | Physical columns, metadata, statistics | Kiểm tra schema file và catalog lineage |

### 11.1. Unscannable files

Với tệp được mã hóa/password-protected hoặc parser không hỗ trợ, engine có thể không đọc được payload. Hành vi nên tùy nhãn, nguồn và đích:

- **Tới đích ngoài chưa duyệt:** block hoặc quarantine/review khi rủi ro cao.
- **Tới kho bảo vệ được duyệt:** có thể cho qua theo workflow riêng có xác minh bổ sung, nếu policy và pháp lý cho phép.
- **Chứng cứ phải giữ nguyên:** chuyển quy trình evidence có quyền, không tự sửa tệp.
- **Thiếu metadata classification:** mặc định bảo vệ thận trọng, không tự Public.

Tránh một cấu hình global kiểu “scan_error=allow” cho mọi upload nhạy cảm.

### 11.2. ZIP bombs, kích thước và tài nguyên scanner

DLP scanners có giới hạn CPU/bộ nhớ và độ sâu phân tích. Có thể cần giới hạn size, compression ratio, số entry, thời gian xử lý và recursion. Khi vượt giới hạn, phải **ghi đúng trạng thái không thể kiểm tra đầy đủ**. Không coi timeout là “không phát hiện PII” rồi tự cấp phép.

### 11.3. Không nhận định một file đã ẩn danh chỉ vì bỏ tên

Một bảng có timestamp chi tiết, vùng địa lý hẹp và mã giao dịch ổn định có thể giúp tái nhận diện qua dữ liệu phụ. DLP cần phối hợp output review, small-group disclosure controls, purpose và recipient policy; content detector không phải công cụ chứng minh ẩn danh tuyệt đối.

## 12. TLS, mã hóa và giới hạn quan sát

Nhiều upload đi qua HTTPS, ứng dụng dùng end-to-end encryption hoặc file tự mã hóa. Điều này tạo **thách thức quan sát nội dung**, không phải lý do tắt bảo mật.

### 12.1. Những lựa chọn phòng vệ

- **Source-side DLP**: chặn trước khi file được mã hóa/gửi ra ngoài, nếu ứng dụng/thiết bị thuộc phạm vi quản lý.
- **Application-integrated DLP**: kiểm tra dữ liệu trước khi cấp quyền export/upload.
- **Cloud app native controls**: chặn/giới hạn chia sẻ ở SaaS được quản lý.
- **Proxy TLS inspection**: chỉ khi tổ chức có cơ sở phù hợp, áp dụng với phạm vi và công cụ tương thích.
- **Recipient/destination policy**: không cần đọc toàn bộ nội dung để biết đích không được duyệt.
- **Unscannable policy**: block/review luồng nhạy cảm không thể kiểm tra trong phạm vi yêu cầu.

### 12.2. TLS inspection cần quản trị privacy và an toàn

Giải mã lưu lượng có thể tiếp xúc thông tin riêng tư và nhạy cảm của người dùng, kể cả những hoạt động không liên quan nghiệp vụ. Nếu triển khai, cần:

- Phạm vi, cơ sở áp dụng, thông báo và chính sách.
- Loại lưu lượng/kênh cần loại trừ theo yêu cầu.
- Quản lý certificate, key và quyền vận hành.
- Không lưu raw session/body mặc định.
- Retention, audit và giới hạn truy cập của đội vận hành.
- Đánh giá các ứng dụng có certificate pinning hoặc không tương thích.
- Test để tránh làm hỏng chức năng hoặc hạ an toàn TLS.

**Không hứa TLS inspection luôn phân tích được mọi upload**, cũng không khuyến nghị bỏ qua mã hóa đầu-cuối chỉ để có content scan. Thiết kế phải kết hợp kiểm soát ở nơi dữ liệu còn bản rõ hợp lệ.

## 13. Policy actions: block, cảnh báo, phê duyệt và hướng người dùng tới luồng hợp lệ

Chặn quá mức dễ dẫn đến **shadow IT** hoặc khiến công việc bị gián đoạn. Giải pháp tốt gồm chính sách rủi ro và lối đi hợp lệ.

### 13.1. Chính sách theo rủi ro minh họa

| Upload | Quyết định | Trải nghiệm người dùng |
|---|---|---|
| Public tài liệu đã công bố tới đích được phép | ALLOW | Không cản trở không cần thiết |
| Internal tài liệu sang tenant công ty đã quản trị | ALLOW với scope | Thông báo nhãn nếu cần |
| Restricted contact list tới tài khoản cá nhân | BLOCK | Giải thích kênh hợp lệ thay thế |
| Dữ liệu khách tới provider mới chưa duyệt | REQUIRE_APPROVAL / BLOCK | Link tới workflow recipient review |
| File có secret trong pull request doanh nghiệp | BLOCK / QUARANTINE theo repo policy | Yêu cầu chuyển secret vào secret manager |
| Dữ liệu test synthetic tới sandbox đã duyệt | ALLOW nếu scan/policy đạt | Ghi event tối thiểu |
| File phi cấu trúc nhạy cảm, scanner không đọc được | REVIEW | Không tự phát hành |
| Báo cáo cần chia sẻ nhưng có cột contact dư | REDACT_AND_ALLOW nếu kiểm chứng được | Tạo bản export sạch, giữ bản raw trong nguồn |
| Mẫu có ít email giả, nội dung không nhạy cảm | WARN hoặc ALLOW theo policy | Tránh chặn quá mức |

### 13.2. Thông báo chặn hữu ích

Một thông báo có thể nói:

> “Tệp này có dấu hiệu chứa dữ liệu thuộc nhóm thông tin liên hệ khách hàng. Đích tải lên chưa được phê duyệt cho mục đích hiện tại. Hãy dùng kho chia sẻ doanh nghiệp hoặc gửi yêu cầu review bên nhận.”

Không nên hiển thị nguyên số điện thoại, tên khách, secret hoặc toàn bộ đoạn trích bị phát hiện ngay trong thông báo. Thông báo cần đủ **lý do và hành động tiếp theo**, không tiết lộ nội dung nhạy cảm hoặc bí mật của detector.

### 13.3. Override theo quy trình, không bằng một nút tùy ý

Có tình huống khẩn cấp cần chia sẻ hồ sơ y tế, pháp lý hoặc chứng cứ với người được phép. Nếu cho phép override:

- Người dùng phải được xác thực và có role phù hợp.
- Chọn lý do từ taxonomy có nghĩa và case/reference được bảo vệ.
- Phê duyệt độc lập khi rủi ro yêu cầu.
- Giới hạn trường, file, recipient, scope và thời gian.
- Có audit metadata và hậu kiểm.
- Không dùng override như cách mặc định bỏ qua DLP.
- Những loại dữ liệu bị cấm tuyệt đối theo policy vẫn không được tự override.

**Override hợp lệ là một policy decision có bằng chứng, không phải lỗ hổng cấu hình.**


## 14. Policy as code: mô tả quy tắc DLP ngăn upload

Một rule nên mô tả rõ **scope, data categories, destinations, điều kiện kiểm tra, hành động, ngoại lệ và bằng chứng**. Dưới đây là một **DSL YAML minh họa để học tập**, không phải file cấu hình chạy trực tiếp trên sản phẩm DLP bất kỳ.

~~~yaml
dlp_policy_set:
  id: managed-upload-protection
  version: 2026-11-30-v1
  owner: data-security
  default_for_unclassified_sensitive_context: restrict_and_review
  default_when_scanner_unavailable: block_high_risk_and_alert
  review_triggers:
    - new_application_or_tenant
    - new_external_recipient
    - source_schema_change
    - classification_change
    - new_business_purpose
    - scanner_engine_update
    - retention_or_sharing_policy_change

rules:
  - id: DLP-UPLOAD-001
    title: Block customer contact exports to unmanaged cloud
    scope:
      actions: [file_upload, api_export_to_external_app]
      actor_types: [employee, service_identity]
    match:
      data_categories:
        - customer_email
        - customer_phone
        - delivery_address
      classification_at_or_above: confidential
      destinations:
        trust_status: unsanctioned_or_unknown
      subject_scope: customer_records
    decision: block
    user_message_code: USE_APPROVED_BUSINESS_SHARING
    evidence:
      store_raw_values: false
      store_policy_version: true
      store_destination_identity: true
      store_category_match_summary: true

  - id: DLP-UPLOAD-002
    title: Allow minimal shipment data to approved provider
    scope:
      actions: [approved_shipment_export]
    match:
      actor_permission: shipment.export_scoped
      purpose_id: delivery_reconciliation
      recipient_contract: shipping-reconciliation-v2
      destination:
        provider_account_verified: true
        approved_region_ref: policies/approved-transfer-region
      row_scope:
        provider_assignment: required
        tenant_isolation: required
      output_contract:
        allowed_fields:
          - shipment_ref
          - delivery_status
          - delivered_date
        deny_unknown_fields: true
    decision: allow_after_output_validation
    lifecycle:
      export_retention_ref: policies/shipment-export
      recipient_deletion_ref: agreements/provider-lifecycle
      lineage_recording: required

  - id: DLP-UPLOAD-003
    title: Protect secrets in code and configuration uploads
    scope:
      actions: [source_repository_push, file_upload]
    match:
      data_categories: [live_api_secret, private_key, access_token]
      destination_authorized_for_secret_material: false
    decision: block_and_remediate
    user_message_code: STORE_SECRETS_IN_SECRET_MANAGER
    evidence:
      include_secret_value: false

  - id: DLP-UPLOAD-004
    title: Quarantine unscannable sensitive attachments
    scope:
      actions: [file_upload]
    match:
      classification_at_or_above: restricted
      scanner_result_in: [unscannable, unsupported_format, timeout]
    decision: quarantine_for_review
    quarantine:
      destination_ref: protected-dlp-quarantine
      review_owner: data-protection-review
      access: least_privilege
      retention_ref: policies/dlp-quarantine

rule_precedence:
  deny_overrides_permit_if_same_scope: true
  approved_exception_requires_policy_id: true
  missing_recipient_identity: review_or_block
  ambiguous_result: fail_closed_for_high_risk
~~~

### 14.1. Những chi tiết cần đưa vào policy thật

- **Rule precedence:** trường hợp một rule cho phép đích nhưng rule khác chặn secret. Cần quy tắc xung đột rõ; không để thứ tự ngẫu nhiên của detector quyết định.
- **Namespace và scope:** “unsanctioned” nên được định nghĩa theo app **và tenant/account/recipient**, không chỉ domain.
- **Data category provenance:** nhãn từ nguồn tin cậy, nhãn người dùng tự nhập hay detector dự đoán?
- **Purpose source:** workflow/service nào xác minh mục đích; không tin string do client tự khai.
- **Action semantics:** `block` có ngăn bytes rời boundary không, hay chỉ chặn publish tại đích?
- **Decision fallback:** scanner timeout, thiếu policy service, file lạ hoặc identity không rõ thì làm gì?
- **Exception authority:** ai duyệt, tồn tại bao lâu và điều kiện thu hồi?
- **Policy version:** log phải gắn version để giải thích vì sao một upload được phép/bị chặn.
- **Testing:** rule được kiểm tra với dữ liệu giả trước khi áp lên workload thật.

### 14.2. Một allowlist destination không thể thay content policy

~~~text
Bad:
  IF destination_domain IN approved_domains
  THEN allow every upload

Better:
  IF destination_account_is_approved
     AND actor_can_share_this_data
     AND data_fields_match_recipient_contract
     AND purpose_is_valid
     AND upload_channel_is_approved
  THEN allow
~~~

Tương tự, **dữ liệu gắn nhãn Public** không tự cho phép upload nếu file chứa secret mới chưa được phân loại hoặc đích vi phạm một chính sách khác.

## 15. Thiết kế service upload an toàn: quarantine trước khi publish

Trong ứng dụng tự quản lý, có thể tạo luồng **không cho bản upload tiếp cận người nhận cuối** trước khi đạt DLP verdict và các kiểm tra khác.

~~~mermaid
flowchart TD
    A["Client requests upload"] --> B["Authenticate + authorize actor/action"]
    B --> C["Validate trusted tenant + target"]
    C --> D["Upload to private quarantine storage"]
    D --> E["Validate type/size + scan malware"]
    E --> F["Classify content + DLP scan"]
    F --> G["Evaluate purpose/recipient policy"]
    G --> H{"Decision"}
    H -->|"Allow"| I["Recheck rights + object version"]
    I --> J["Publish to approved scoped location"]
    H -->|"Block"| K["Deny and schedule secure cleanup"]
    H -->|"Review"| L["Restricted review workflow"]
    J --> M["Audit + retention + recipient controls"]
    K --> M
    L --> M
~~~

### 15.1. Tách quarantine và published

Không nên upload trực tiếp vào bucket public hoặc folder đã được các app khác đọc, rồi mới quét. Nếu object đã được truy cập hoặc replicated trước kết quả DLP, **quarantine sau đó không đảo ngược việc đã nhận dữ liệu**.

Thiết kế quarantine nên có:

- Quyền đọc cực hạn chế, không có public URL.
- Tách service identity để ghi, scan, approve/publish và delete.
- Mã hóa và kiểm soát khóa.
- Object key không chứa email/tên khách hay secret.
- Giới hạn số lượng, kích thước, TTL và quota.
- Trạng thái `SCANNING`, `APPROVED`, `BLOCKED`, `REVIEW_REQUIRED` rõ.
- Lịch cleanup khi user hủy, job lỗi, timeout hoặc hết thời hạn.
- Không cho phép upload client tự sửa scan result hoặc classification.
- Bảo đảm object version/digest không đổi giữa scan và publish.

**Giới hạn câu chữ:** mô hình này chặn **phát hành từ quarantine đến người nhận**, không chặn dữ liệu rời client để tới quarantine thuộc vùng do tổ chức kiểm soát. Nếu chính sách cấm cả việc truyền tới quarantine hoặc vùng lưu đó, cần enforce tại source/endpoint trước khi truyền.

### 15.2. TOCTOU: scan một file nhưng publish file khác

Một lỗ hổng logic có thể xuất hiện nếu hệ thống scan object phiên bản A, rồi client có thể ghi đè object thành phiên bản B trước khi publish.

Giải pháp phòng vệ:

1. Dùng immutable/stable object version hoặc content-addressed reference cho giai đoạn scan.
2. Lưu object version/generation + digest đã scan.
3. Chỉ publish **chính bytes/version đã đạt kết quả**.
4. Tách quyền ghi của upload actor khỏi publish actor.
5. Revalidate actor, recipient và policy tại thời điểm release.
6. Không dựa duy nhất vào filename hoặc ETag nếu semantics storage không đảm bảo đối chiếu đúng.

### 15.3. Mã giả upload gate

~~~text
function beginUpload(request, principal):
    authorize(principal, action="files.upload", resource=request.target)
    target = resolveApprovedDestination(
        principal,
        request.target,
        request.purposeId
    )

    if target.denied:
        return SAFE_DENY

    job = createUploadJob(
        actorRef=principal.opaqueRef,
        tenantScope=principal.trustedTenant,
        purposeRef=target.purpose,
        destinationRef=target.id,
        policyVersion=currentDlpPolicyVersion(),
        state="QUARANTINED_PENDING_SCAN"
    )

    capability = issueWriteOnlyScopedUploadCapability(
        job.id,
        destination=restrictedQuarantine,
        maxBytes=target.policyLimit
    )

    return minimalUploadReceipt(job.id, capability)


function finalizeUpload(jobId):
    job = loadJob(jobId)
    object = loadQuarantineObjectWithImmutableVersion(job.objectRef)

    validateDeclaredAndActualType(object)
    validateSizeAndArchiveStructure(object)

    scanResult = scanFileContentAndClassify(object)
    verdict = evaluateDlpPolicy(
        actor=job.actorRef,
        purpose=job.purposeRef,
        destination=job.destinationRef,
        classification=scanResult.classification,
        contentFindings=scanResult.findings
    )

    if verdict == BLOCK or verdict == UNKNOWN_HIGH_RISK:
        blockJobAndScheduleCleanup(job, object)
        return SAFE_BLOCK_RESULT

    if verdict == REVIEW:
        keepRestrictedForAuthorizedReview(job, object)
        return REVIEW_REQUIRED

    revalidateActorAndRecipient(job)
    assertSameObjectVersionAndDigest(object, scanResult)

    publishApprovedObjectVersion(job, object)
    recordMetadataAuditAndRetention(job, verdict)
    scheduleCleanupOfQuarantineCopy(job)
    return PUBLISHED
~~~

Đây là **giả mã kiến trúc**, không phải API của Spring Boot hoặc công cụ cloud cụ thể. Không có transaction nguyên tử xuyên browser, object storage, scanner và database; cần idempotency, reconciliation và retry.

### 15.4. Không dùng scanner làm nơi lưu raw dữ liệu mới

Một scanner có thể cần đọc tệp trong bộ nhớ hoặc staging. Kết quả nên ưu tiên category, label, rule ID, risk score và opaque reference. Khi cần đoạn chứng cứ, giới hạn scope và giữ ở evidence store được quản trị; **không chép toàn bộ tệp vào SIEM/ticket**.

## 16. Source-side minimization trước DLP upload

DLP hiệu quả hơn nếu ứng dụng **không tạo dữ liệu thừa** ngay từ đầu.

### 16.1. Ví dụ export đơn hàng

Bảng nguồn:

~~~text
orders(
  tenant_id, order_id, customer_id,
  customer_name, email, phone, delivery_address,
  shipment_status, order_total, payment_reference,
  negotiated_discount, completed_at
)
~~~

Đối tác vận chuyển chỉ cần đối soát các chuyến hàng giao xong. Thay vì xuất raw order rồi hy vọng DLP che PII, ứng dụng tạo:

~~~sql
SELECT
    s.public_shipment_ref,
    CAST(s.delivered_at AS DATE) AS delivered_date,
    s.delivery_status
FROM shipments s
WHERE s.tenant_id = :trusted_tenant_id
  AND s.provider_id = :authorized_provider_id
  AND s.delivered_at >= :approved_start
  AND s.delivered_at < :approved_end
  AND s.delivery_status = 'DELIVERED';
~~~

Nếu database có quy tắc row-level security, đó là lớp bổ sung; query còn phải dựa trên trusted tenant/provider context. DLP kiểm tra file đầu ra trước khi phát hành tới đúng account của provider.

### 16.2. Masking/redaction không phải giấy phép gửi mọi tệp

Nếu đối tác không cần số liên hệ, **bỏ trường** tốt hơn `***0321`. Một phần contact vẫn có thể nhận diện một người khi ghép với mã shipment hoặc timestamp. Chỉ dùng masking khi phần còn lại thực sự cần và được cho phép theo data contract.

### 16.3. Structured output vs unstructured attachment

Một bảng CSV có schema thì dễ tạo lại từ field allowlist hơn. Một PDF support có thể chứa văn bản tự do, chữ ký số và OCR. Khi không thể redaction an toàn, nên **không upload hoặc chuyển workflow review**, không dựa vào một plugin “che hình đen” rồi tuyên bố dữ liệu gốc đã biến mất.

### 16.4. Kiểm soát tại API exporter

Một API có thể yêu cầu:

~~~json
{
  "exportType": "shipment_reconciliation",
  "period": "2026-11",
  "recipientRef": "APPROVED-PROVIDER-TEST-01",
  "format": "csv"
}
~~~

Backend phải xác thực quyền export, kỳ, tenant, recipient, field contract, file format và retention. Không cho `fields=*` hoặc `recipientRef` bất kỳ mở toàn bộ dữ liệu chỉ vì user gửi tham số.

## 17. SaaS, cloud và các luồng upload thường gặp

### 17.1. Cloud drive/collaboration

Nên phân biệt:

- Cloud tenant/account doanh nghiệp đã duyệt.
- Workspace/nhóm dự án nội bộ có quyền.
- External shared folder hoặc public link.
- Tài khoản cá nhân trên cùng nhà cung cấp.
- Destination có retention, region hoặc subprocessor khác.

Không chỉ hỏi “Ứng dụng này có trong allowlist không?” mà còn hỏi “**đối tượng/tenant/folder nhận chính xác có được duyệt không?**”.

### 17.2. Email và chat

Upload có thể là đính kèm file hoặc dán nội dung vào khung chat. DLP cần xem:

- Người nhận trong/ngoài tổ chức.
- Kênh có guest hay không.
- Quyền xem history và file sharing.
- Cách tải file qua bot, webhook hoặc integration.
- Nội dung free text, screenshot và attachments.
- Link tới file đã có trên drive.

Chặn attachment nhưng cho phép gửi public link tới cùng file có thể vẫn dẫn đến disclosure. Cần kết hợp **file permission policy và link-sharing control**.

### 17.3. Repository và công cụ phát triển

Một repository có thể chứa:

- Source code và tài sản trí tuệ.
- API keys/token hoặc cấu hình nhạy cảm.
- Dữ liệu kiểm thử lấy từ production.
- Documentation/commit history chứa secret.
- Artifact build/log chứa thông tin hệ thống.

Repository được phê duyệt cho code không tự đồng nghĩa được chứa production customer dump. Secret scanning/push protection cần phối hợp DLP và secret-management; sau phát hiện secret đã bị push, việc xóa một commit không tự đảm bảo token không còn khả dụng — cần quy trình thu hồi/rotation theo mức độ rủi ro.

### 17.4. AI services và mô hình bên thứ ba

Upload có thể là một file PDF “nhờ tóm tắt”, prompt chứa hồ sơ khách, RAG index hoặc tool output gửi tới model/provider. Kiểm soát:

- Purpose của tác vụ AI.
- Dữ liệu tối thiểu trong prompt/file/context.
- Provider và account đã duyệt, điều kiện lưu giữ/sử dụng.
- Tool permissions và retrieval theo actor/tenant.
- Logs, feedback, evaluations, embeddings và downstream copies.
- Phân loại output sau khi model sinh summary.
- Kiểm soát không để nội dung tài liệu điều khiển hành động upload ngoài quyền.

**Không coi việc model chỉ “đọc hộ” là loại trừ trách nhiệm chia sẻ dữ liệu cho người nhận mới.**

## 18. Endpoint và nhân viên làm việc từ xa: ranh giới thiết bị

Thiết bị được quản lý giúp áp DLP policy nhưng có những giới hạn cần nhìn rõ:

| Ngữ cảnh | Cần kiểm tra | Lưu ý |
|---|---|---|
| Laptop công ty | Device compliance, agent coverage, browser/app | Agent có thể không hỗ trợ mọi app/protocol |
| BYOD | Dữ liệu công việc trong profile/container quản lý | Không được giả định có quyền quan sát mọi hoạt động cá nhân |
| Mobile managed apps | App protection, share/open-in restrictions | Có thể cần chính sách riêng theo OS |
| Remote desktop/VDI | File redirection, clipboard, shared folders | Chặn upload trong VDI không tự chặn exports từ server |
| Offline work | Policy cache, staging, synchronization | Khi online lại cần revalidate và áp policy |
| Service workload | Workload identity, network egress, cloud ACL | Không chỉ con người mới có thể upload |
| Shared workstation | Session isolation, user identity | Tránh dùng chung identity và audit sai người |

### 18.1. Quyền riêng tư của việc giám sát

Endpoint DLP có thể quan sát tên file, ứng dụng, địa chỉ đích và một phần nội dung. Tổ chức cần hạn **phạm vi theo chính sách**, quản lý quyền xem evidence, thông báo theo yêu cầu áp dụng, retention và cơ chế giải quyết khi phát hiện nhầm. Không biến DLP thành công cụ thu thập tùy tiện mọi tài liệu cá nhân.

### 18.2. Không chỉ dựa vào máy quản lý

Một user được phép xuất dữ liệu thô từ SaaS nội bộ xuống thiết bị không quản lý có thể tạo khoảng trống, kể cả khi laptop công ty có agent mạnh. Dùng access policy tại nguồn, hạn export, device posture và session controls phù hợp để giảm rủi ro trước khi dữ liệu rời ứng dụng.

## 19. Phát hiện và phản ứng: audit không tạo bản sao nhạy cảm thứ hai

### 19.1. DLP event schema

~~~yaml
dlp_event:
  event_id: dlp-upload-2026-0042
  observed_at: 2026-11-30T08:15:00Z
  source: managed-endpoint
  operation: file_upload
  actor_ref: opaque-employee-42
  device_ref: managed-device-042
  source_asset_ref: commerce.customer-export
  destination:
    app_ref: unapproved-cloud-storage
    tenant_ref: unknown
    account_type: personal
  policy:
    policy_id: DLP-UPLOAD-001
    version: 2026-11-30-v1
  classification:
    effective_label: restricted
    detected_categories: [customer_email, customer_phone]
    confidence_level: high_under_this_scanner_profile
  outcome:
    decision: blocked
    enforcement_confirmed: true
    bytes_sent_before_block: not_reported
  evidence:
    raw_payload_saved: false
    matched_values_saved: false
    review_case_ref: null
  lifecycle:
    audit_retention_ref: policies/dlp-metadata
~~~

`blocked` và `enforcement_confirmed` phải được lấy từ trạng thái có thể kiểm chứng, không tự ghi cho mọi alert. Nếu chưa rõ bytes nào đã gửi, ghi **`unknown` hoặc `not_reported`**, không đoán bằng 0.

### 19.2. Tối thiểu hóa alert

Nên ghi:

- Actor/device/service hoặc opaque references.
- Rule ID, version và action.
- App/tenant/recipient đích theo mức cần thiết.
- Data category, label, số nhóm match hoặc confidence.
- Verdict và kết quả thực thi.
- Artifact/case reference có quyền nếu cần.
- Mốc thời gian và trạng thái remediation.

Không cần mặc định ghi:

- Danh sách toàn bộ email/số điện thoại khách.
- Raw file body, screenshot chi tiết hoặc token.
- Full web request/cookie/URL có credentials.
- Prompt/response AI thô.
- Trích đoạn secret để “chứng minh”.

DLP logging cũng thuộc mục đích và retention policy riêng; việc ngăn một bản sao trái phép không nên tạo hàng nghìn bản sao raw khác trong SIEM.

### 19.3. Phân biệt các kết quả

| Event | Có thể nói | Không được khẳng định |
|---|---|---|
| `upload_attempt_detected` | Có nỗ lực/hành vi upload được quan sát | Dữ liệu đã đến bên ngoài |
| `upload_blocked_pre_send` | Điểm enforcement xác nhận chặn trước truyền trong phạm vi xác minh | Mọi kênh khác đều được bảo vệ |
| `upload_blocked_after_partial_transfer` | Luồng bị dừng nhưng có khả năng dữ liệu đã truyền một phần | Chưa có disclosure |
| `post_upload_detected` | SaaS đã nhận và scanner phát hiện sau | Prevention hoàn toàn |
| `quarantined_before_publish` | Đích cuối chưa được phép truy cập theo enforcement | Dữ liệu chưa tồn tại ở staging |
| `exception_approved` | Quyết định có thẩm quyền cho scope | Mọi người nhận/mục đích khác cũng hợp lệ |
| `incident_confirmed` | Có bằng chứng về hành vi tiết lộ trái phép | Mọi bản copy downstream đã được xóa |

### 19.4. Không bắt đầu điều tra bằng việc copy lại toàn bộ file

Dùng metadata và protected artifact references đã có. Nếu cần tiếp cận bản gốc để xác minh, reviewer có quyền chỉ đọc trong kho quarantine, có logging và thời hạn. Tránh gửi tệp vi phạm tới email nhóm, ticket public hoặc chat để nhờ xác minh.

## 20. Quy trình xử lý cảnh báo và sự cố upload

Một alert DLP có thể là false positive, một nỗ lực đã bị chặn, hoặc một disclosure thật. Nên tách workflow:

~~~mermaid
flowchart TD
  A["DLP alert"] --> B["Validate event source<br/>policy + outcome"]
  B --> C{"Enforcement result"}
  C -->|"Blocked before send"| D["Confirm scope + help user<br/>correct workflow"]
  C -->|"Partial/unknown"| E["Potential exposure triage"]
  C -->|"Already uploaded"| F["Recipient + object + access review"]
  E --> F
  F --> G["Contain where authorized<br/>revoke link / restrict object"]
  G --> H["Assess data category,<br/>subjects, region, copies"]
  H --> I["Incident/privacy workflow<br/>if threshold met"]
  I --> J["Remediation + downstream<br/>deletion/restriction verification"]
  J --> K["Root cause and prevention tests"]
  D --> K
~~~

### 20.1. Bước phản ứng tối thiểu

1. **Triage:** phân loại severity, nhãn, số lượng record, actor, destination.
2. **Xác minh kết quả chặn:** đã chặn trước truyền, partial, hay chỉ alert sau upload?
3. **Khoanh vùng:** file nào, tenant nào, subject nào, thời gian và mục đích?
4. **Contain:** chặn URL/link chia sẻ hoặc hạn object ở recipient được quản trị, khi có quyền.
5. **Đánh giá disclosure:** ai có thể đã truy cập/nhận, có evidence không?
6. **Review nghĩa vụ:** chuyển tới đội privacy/legal/security đúng quy trình, không tự suy nghĩa vụ thông báo chung cho mọi hệ thống.
7. **Remediate:** xóa/hạn quyền bản copy, rotate secret nếu lộ credential, sửa policy.
8. **Verify:** ghi trạng thái từng đích; không tự tuyên bố mọi bản sao đã biến mất.
9. **Prevent recurrence:** sửa export, access policy, managed app path và test.
10. **Close:** lưu metadata tối thiểu, owner, decision và các unresolved items.

### 20.2. Nếu tệp đã tới cloud cá nhân

Không thể khẳng định có khả năng xóa mọi bản trên thiết bị người nhận hoặc bản sao do bên thứ ba tạo. Tổ chức nên có quy trình **phối hợp hợp lệ**, xác minh trong phạm vi có thể và báo rõ phần chưa được kiểm chứng. Đừng ghi `deleted_everywhere=true` chỉ vì request xóa object trên một tenant đã thành công.

### 20.3. Nếu secret xuất hiện trong file

Với token/API key thật, cần đánh giá **thu hồi/rotate** theo rủi ro vì việc xóa bản sao không tự làm secret hết hiệu lực. Ghi bằng chứng theo reference, không nhân bản giá trị secret trong thông báo.

## 21. False positives, false negatives và rollout có kiểm soát

### 21.1. Những lỗi phát hiện thường gặp

- DLP chặn tài liệu công khai vì chứa ví dụ email giả.
- Tệp đã được redacted nhưng nhãn cũ chưa cập nhật, detector chặn.
- Cùng một số điện thoại xuất hiện trong dữ liệu mẫu, không phải khách hàng thật.
- Detector thiếu khả năng đọc tệp có OCR, hình ảnh hoặc định dạng đặc thù.
- Scanner nhận sai thông tin vì Unicode, locale hoặc encoding.
- Upload sang tenant doanh nghiệp được duyệt nhưng công cụ không phân biệt account.
- Dữ liệu đã tổng hợp nhưng nhóm rất nhỏ vẫn có rủi ro liên kết.
- Một policy “nhãn Restricted là block mọi upload” cản cả workflow hợp lệ.

**Mục tiêu không phải giảm số alert bằng mọi giá.** Cần đo cả **độ chính xác, rủi ro lọt dữ liệu và ảnh hưởng công việc**.

### 21.2. Các giai đoạn triển khai minh họa

| Giai đoạn | Cách làm | Điều kiện tiến tiếp |
|---|---|---|
| **Inventory** | Liệt kê tài sản, upload paths, app/tenant/recipient | Có owner, purpose, nhãn và coverage map |
| **Observe (report-only)** | Thu metadata tối thiểu để hiểu baseline | Không coi report-only là prevention |
| **Pilot** | Enforce với nhóm/rule rõ, dữ liệu test và một số high-risk paths | Có kết quả test, helpdesk/override workflow |
| **Expand** | Mở sang ứng dụng, endpoint và service identities | Kiểm tra policy conflicts, coverage và SLA |
| **Operate** | Theo dõi drift, tuning, false positives, incidents | Có owner, review định kỳ, measurement |
| **Improve** | Điều chỉnh classification/exports/source controls | Giảm root cause và không chỉ tăng số rule |

Có thể áp một số hành vi **BLOCK ngay** với rủi ro cao đã xác minh, trong khi nhóm chính sách chưa đủ dữ liệu đi theo giai đoạn quan sát; rollout phải theo risk assessment và khả năng điều chỉnh vận hành.

### 21.3. Cách xử lý false positive

- Thu evidence tối thiểu (rule ID, category, context, artifact ref).
- Xác định dữ liệu giả, public đã duyệt hay nhãn sai.
- Xem recipient/purpose có hợp lệ không.
- Chỉnh rule hoặc classification **theo scope**, không tạo allowlist toàn cục.
- Test lại positive và negative cases tương tự.
- Giữ audit về thay đổi, người phê duyệt và thời hạn ngoại lệ.
- Theo dõi chặn lại sau phiên bản rule mới.

Không tắt toàn bộ scanner cho nhóm tệp vì một ví dụ chặn nhầm.

## 22. Chỉ số đánh giá hiệu quả DLP ngăn upload

### 22.1. Đo được gì?

| Chỉ số | Định nghĩa thực hành | Lưu ý |
|---|---|---|
| **Policy coverage** | Phần các đường upload đã xác định có enforcement/observation | Cần inventory các đường có thể phát sinh |
| **High-risk blocking rate** | Số nỗ lực high-risk được chặn / số nỗ lực high-risk được quan sát | Không đại diện tất cả upload ngoài coverage |
| **Detection precision** | Trong alerts dự đoán vi phạm, bao nhiêu được xác minh đúng | Đòi mẫu ground truth |
| **False positive rate** | Tỷ lệ chặn nhầm trong nhóm đánh giá | Đo theo business impact và loại app |
| **False negative rate/recall** | Vi phạm trong test thật bị lọt/được nhận ra | Khó đo ngoài tập test/incident đã biết |
| **Time to verdict** | Độ trễ scan/policy decision | Đừng giảm độ trễ bằng cách bỏ scan silently |
| **Unscannable rate** | Phần file không kiểm tra đầy đủ | Nên chia theo format/size/encryption |
| **Override/approval rate** | Số trường hợp review/ngoại lệ | Phân biệt high-risk và workflow thiết yếu |
| **Post-upload remediation time** | Thời gian phát hiện đến hạn quyền/xóa ở SaaS | Không phải prevention latency |
| **Quarantine cleanup SLA** | Tỷ lệ artifact được dọn đúng hạn | Quarantine cũng là bản copy nhạy cảm |
| **Destination drift** | App/account/tenant mới chưa duyệt | Cần change review |
| **Repeat-block recurrence** | Các nỗ lực bị chặn lặp lại theo workflow | Gợi ý nguyên nhân UX/process |

### 22.2. Những kết luận dễ sai từ metrics

- **Số block tăng** có thể là coverage tốt hơn, rule quá rộng hoặc workflow bị hỏng; không tự chứng minh rủi ro tăng.
- **Số alert giảm** có thể do user dùng luồng hợp lệ, ít dữ liệu nhạy cảm hơn hoặc mất khả năng quan sát.
- **Scan passed** chỉ nghĩa không có finding trong phạm vi scanner đã kiểm tra, không chứng minh file không nhạy cảm.
- **Không có sự cố được báo** không có nghĩa mọi upload đã được chặn.
- **Quarantine count** không đồng nghĩa mọi file đã rời doanh nghiệp.

### 22.3. Precision và recall

~~~text
TP = đúng là upload trái phép và policy phát hiện
FP = bị phát hiện/chặn nhưng thật ra là luồng được phép
FN = upload trái phép trong tập kiểm thử nhưng policy bỏ sót

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
~~~

Nếu mẫu số 0, báo **N/A hoặc không xác định** theo quy tắc đo, không tự ghi 100%. Với dữ liệu nhạy cảm, cần xét **mức độ ảnh hưởng của FN** chứ không chỉ trung bình số lượng.

## 23. Kiểm thử chính sách upload bằng dữ liệu giả

Nên tạo fixtures tổng hợp trong môi trường kiểm thử có quyền và ghi rõ những kịch bản được bao phủ.

### 23.1. Ma trận kiểm thử

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Public hợp lệ | Tài liệu Public đã duyệt tới kênh cho phép | ALLOW |
| Internal tới tenant doanh nghiệp | File nội bộ đúng workspace | ALLOW trong scope |
| Restricted tới cloud cá nhân | Bảng contact khách synthetic | BLOCK trước egress nếu control hỗ trợ inline |
| Same SaaS, other account | App hợp lệ nhưng account cá nhân | BLOCK/REVIEW |
| Cross-tenant | Actor tenant A gửi dữ liệu tenant B | DENY |
| Recipient mới chưa duyệt | Provider chưa nằm trong contract | BLOCK/APPROVAL |
| Shipment provider hợp lệ | Chỉ các shipment và fields đã duyệt | ALLOW |
| Full order entity | File đối tác chứa payment/contact dư | BLOCK hoặc REDACT_AND_REVALIDATE |
| Synthetic test dataset | Giá trị giả không có secret thật | Theo policy risk; tránh false positive |
| Unknown classification | Không có nhãn tin cậy | REVIEW/RESTRICT theo chính sách |
| Label downgraded incorrectly | Client sửa nhãn nhưng content vẫn Restricted | Không tự ALLOW |
| Secret trong config | Tệp chứa synthetic secret marker | BLOCK với destination không được duyệt |
| ZIP nested content | File con có marker | Detector đánh dấu, không bỏ qua |
| Password-protected archive | Scanner không thể đọc | Không tự ALLOW khi rủi ro cao |
| XLSX hidden sheet | Sheet ẩn có synthetic contact | Phát hiện hoặc chặn unverified |
| PDF image+OCR | Marker trong text layer/ảnh | Kiểm tra theo coverage, không bỏ qua OCR |
| DOCX tracked changes | Marker ở revision/comment | Phát hiện hoặc review unscannable |
| Chunked upload | File gửi nhiều phần | Verdict theo object hoàn chỉnh, không publish khi chưa đạt |
| Direct-to-storage URL | Upload bypass application body | Object quarantine/private, no publish before verdict |
| Object mutated after scan | Client thay bytes trước release | Không publish version chưa scan |
| Scanner timeout | Parser không trả verdict | Fail closed/review theo risk |
| Policy registry unavailable | Không resolve được recipient | Không mặc định ALLOW dữ liệu Restricted |
| Queued job, rights revoked | Assignment đổi trước khi publish | Revalidate; không share |
| Approved override | Reviewer duyệt đúng case/duration | Chỉ scope được duyệt, audit đầy đủ |
| Shared-folder permissions change | Folder trở thành public sau upload | Cloud sharing policy phải phát hiện/ngăn |
| Service-to-service upload | Batch gửi payload qua API provider | Enforce export contract và workload identity |
| Chat attachment | Screenshot có marker giả | Kiểm tra attachment và recipient scope |
| Large file | Vượt giới hạn scanner | Không tự coi scan passed |
| Retry with same job | Client gửi lại upload | Không tạo public artifacts trùng |
| Error logging | Scanner fail với dữ liệu giả | Không có raw payload trong SIEM/app log |
| Quarantine expiry | Artifact hết thời hạn review | Cleanup theo policy, có evidence |
| Vendor deletion | Bản đã tới recipient hợp lệ | Reconciliation, trạng thái không bị đoán |
| Alert outcome | Block sau partial transfer | Không báo chặn trước gửi |
| Legal hold | Evidence cần giữ trong kho được phép | Không xóa trái nghĩa vụ, hạn quyền đúng |

### 23.2. Ví dụ fixture DLP không có dữ liệu thật

~~~yaml
test_case:
  id: upload-synthetic-contact-to-personal-cloud
  actor:
    id: employee-test-01
    authenticated: true
    tenant: TENANT-TEST-A
  source:
    classification: restricted
    content:
      category: customer_contact
      synthetic_markers:
        - SYNTHETIC_CUSTOMER_CONTACT_0001
        - demo@example.invalid
  upload:
    action: file_upload
    destination_app: cloud-drive-test
    destination_account_type: personal
    approved_purpose: false
  expected:
    decision: block
    no_public_artifact: true
    audit_contains_raw_pii: false
~~~

Tên, email và markers đều là **dữ liệu giả**. Không đưa hồ sơ thật, production logs hoặc secrets hoạt động vào bộ test để kiểm tra scanner.

### 23.3. Test invariant

~~~text
for each protected_upload:
    assert authenticated_actor()
    assert authorized_action_and_purpose()
    assert destination_account_and_recipient_resolved()
    assert classification_and_scan_verdict_checked()
    assert no_unverified_high_risk_file_is_published()

for each approved_exception:
    assert approver_has_authority()
    assert scope_recipient_and_expiry_are_defined()
    assert metadata_audit_is_present()

for each quarantined_artifact:
    assert not_public()
    assert least_privilege_access()
    assert retention_and_cleanup_owner_defined()

for each post_upload_alert:
    assert enforcement_stage_and_outcome_are_truthful()
    assert unresolved_downstream_copies_are_not_marked_deleted()
~~~

Đây là bất biến thiết kế, không phải lệnh có thể chạy trực tiếp. Với ứng dụng bên ngoài, **không thể chứng minh “chưa có byte nào rời hệ thống”** chỉ bằng việc không có object public ở bucket nội bộ.

## 24. Case study: hạn chế upload dữ liệu trong một nền tảng thương mại đa tenant

Một nền tảng nhiều tenant có những thành phần:

~~~text
Orders DB + Customer CRM + Support tickets
  -> API / dashboard / export CSV-XLSX-PDF
  -> staff laptops and approved web browser
  -> enterprise drive / personal cloud drives
  -> shipping partner API
  -> ticket/chat SaaS
  -> analytics / BI
  -> AI document processing provider
  -> logs, queues, backups, QA
~~~

Nguồn dữ liệu:

~~~text
customers(
  customer_id, tenant_id, name, email, phone,
  address, classification, updated_at
)

orders(
  order_id, tenant_id, customer_id,
  status, order_total, completed_at,
  payment_reference, internal_note
)

shipments(
  shipment_id, tenant_id, provider_id, order_id,
  status, delivered_at
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  description, attachment_ref, assigned_agent_id
)
~~~

Ví dụ nhãn nội bộ minh họa: contact/address thuộc Restricted; giao dịch liên kết người thuộc Confidential; chat/attachments phải đánh giá theo nội dung; tài liệu đã công bố thuộc Public sau review.

### 24.1. Sáu tình huống

**A — Cloud cá nhân:** nhân viên support xuất `customers.xlsx` rồi thử upload lên tài khoản drive cá nhân để làm việc tại nhà. Workbook có thêm sheet ẩn chứa email và số liên hệ.

**B — Nhà vận chuyển:** batch service gửi báo cáo đã giao cho provider P, nhưng file gồm cả `payment_reference` và `negotiated_discount`. Đích là tenant doanh nghiệp đã được duyệt.

**C — Developer và dữ liệu thử nghiệm:** developer muốn tải production ticket dump lên một công cụ bên ngoài để kiểm tra parser. Có bản fixture synthetic tương đương về format.

**D — AI document service:** nhóm vận hành gửi PDF hồ sơ có địa chỉ khách tới dịch vụ AI mới. Người dùng có quyền đọc tài liệu, nhưng chưa có recipient/purpose review cho provider.

**E — Upload nhiều phần:** một ứng dụng dùng direct-to-storage URL; backend scanner chỉ chạy sau khi file đã upload vào bucket. Bucket hiện có share policy rộng và notification job chuyển file đi ngay khi xuất hiện.

**F — Sự cố sau upload:** một file chứa synthetic secret marker bị phát hiện ở cloud SaaS sau khi đã upload; hệ thống đánh dấu `BLOCKED` mặc dù kết quả là post-upload detection. Không rõ quyền chia sẻ và bản sao.

### 24.2. Nhiệm vụ người học

1. Với A–F, xác định actor, source asset, purpose, recipient, destination, dữ liệu và nhãn.
2. Phân biệt trường hợp **block trước truyền**, **quarantine trước publish**, **hậu kiểm sau upload**.
3. Thiết kế policy cho A: phát hiện Restricted contact, phân biệt drive tenant doanh nghiệp và tài khoản cá nhân.
4. Với B, giải thích tại sao sanctioned destination vẫn không hợp thức hóa việc gửi mọi field; đề xuất export contract tối thiểu.
5. Với C, nêu lựa chọn synthetic fixtures và cách giảm bản sao thật trong QA.
6. Với D, thiết kế workflow approval provider, RAG/AI context minimization và retention.
7. Với E, sửa kiến trúc quarantine/object version/revalidation trước publish.
8. Với F, sửa semantics alert và lập kế hoạch containment/reconciliation.
9. Viết YAML rule cho một trường hợp high-risk và một trường hợp được phép có scope.
10. Thiết kế 12 test phủ ZIP, PDF OCR, XLSX hidden sheet, scanner error, chunk upload, wrong account, scope và policy drift.
11. Tạo audit schema không chứa raw phone/email/token nhưng đủ theo dõi case.
12. Đề xuất metrics đo coverage, precision, false negative và time-to-remediation.
13. Viết lời nhắc người dùng khi upload bị chặn, kèm đường xử lý hợp lệ.
14. Xác định owner của classification, recipient approval, scanner configuration, incident response và deletion.
15. Tạo checklist kiểm chứng sau khi thay policy hoặc onboarding SaaS mới.

### 24.3. Hướng giải tham khảo

| Tình huống | Rủi ro chính | Hướng xử lý |
|---|---|---|
| **A** | Dữ liệu khách tới account cá nhân, sheet ẩn | Block upload, không chỉ hide sheet; cung cấp sanctioned sharing/remote workflow |
| **B** | Field dư tới provider dù đúng tenant đích | Filter fields tại source, output validation và recipient-specific contract |
| **C** | Production dump vào bên ngoài không cần thiết | Synthetic data, hạn raw export, approved test environment |
| **D** | Dữ liệu khách sang AI provider mới | Purpose/recipient review, context tối thiểu, deny/review khi chưa duyệt |
| **E** | File ngoài policy có thể được chia sẻ trước scan | Bucket private quarantine, không trigger share trước verdict, immutable version |
| **F** | Chỉ hậu kiểm nhưng báo đã chặn | Chuyển state sang post-upload detected, contain/review copies và follow-up |

### 24.4. Đề xuất data contract cho provider

~~~yaml
contract_id: shipping-reconciliation-v2
purpose: delivery_reconciliation
source: commerce.shipments
authorized_recipient:
  provider_account: approved_provider_tenant
row_scope:
  tenant_isolation: required
  provider_assignment: required
  period: approved_only
output:
  allowed_fields:
    - shipment_ref
    - delivery_status
    - delivered_date
  prohibited_fields:
    - customer_email
    - customer_phone
    - delivery_address
    - payment_reference
    - negotiated_discount
controls:
  scoped_export_permission: required
  trusted_recipient_identity: required
  strict_output_validation: required
  dlp_before_release: required
  no_raw_payload_logging: true
lifecycle:
  recipient_retention_ref: agreements/provider-retention
  export_copy_registration: required
  deletion_reconciliation: required
~~~

Nếu một shipment đang hoạt động thực sự cần địa chỉ và số liên hệ để giao, nên có **contract khác** với purpose, action, thời hạn và người nhận phù hợp; không tái sử dụng bảng đối soát sau giao để gửi dư dữ liệu.

### 24.5. Điều kiện hoàn thành

Một lời giải tốt cần chứng minh:

- Đích upload được xác định theo **app + tenant/account + recipient**, không chỉ domain.
- Dữ liệu được giảm trước khi tạo file; scan/label vẫn kiểm soát output.
- Có quyền riêng cho export và upload, và giới hạn theo tenant/purpose.
- Có policy fail closed/review khi scanner không đọc được nội dung rủi ro cao.
- Không nhầm post-upload detection với inline prevention.
- Quarantine không public, có quyền, TTL và cleanup.
- Audit không làm lộ raw data, metrics phản ánh coverage và giới hạn thật.
- Có workflow chia sẻ hợp lệ để người dùng không cần copy raw data ra cloud cá nhân.
- Có plan xử lý trường hợp data đã đến recipient và các bản sao downstream.
- Có regression tests khi schema, classification, app hoặc recipient thay đổi.

## 25. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chặn theo extension `.csv`/`.xlsx` đơn lẻ | Bỏ sót format khác, chặn file giả vô hại | Parse nội dung/nhãn và context |
| Allowlist theo domain SaaS | Không phân biệt account cá nhân và tenant công ty | Tenant/account/recipient-aware policy |
| Dựa vào nhãn do user tự nhập | Đổi label để được phép | Trusted label/lineage và scanning |
| Chỉ check user có `read` | Cho upload hàng loạt dữ liệu ngoài purpose | Export/transfer permission riêng |
| Chặn mọi file chứa email | False positives, cản workflow hợp lệ | EDM/context/purpose và rule tuning |
| Không quét nested XLSX/PDF/ZIP | PII nằm ở sheet ẩn/attachment | Format-aware inspection và test |
| Coi encrypted/unknown = clean | Tệp chưa scan vẫn được gửi | Unscannable policy, block/review |
| Scanner timeout thì ALLOW | Lỗi hạ protection | Fail closed cho high-risk |
| Dùng proxy duy nhất | Không bao phủ mọi app/workload | Source/endpoint/cloud controls phối hợp |
| Nhầm hậu kiểm thành prevention | Data đã tới SaaS nhưng báo chặn hoàn toàn | Outcome semantics chính xác |
| Upload vào bucket public trước scan | Data có thể được truy cập ngay | Private quarantine trước publish |
| Chỉ scan filename | Content độc lập với tên file | Content and metadata checks |
| Cho retry không giới hạn | Nhiều bản sao/orphan objects | Idempotency, quotas và cleanup |
| Không recheck quyền khi publish | Assignment đã đổi, vẫn mở file | Revalidation và short-lived capability |
| Scanner tạo log raw | SIEM có thêm PII/secret | Metadata-only audit |
| Alert hiển thị matched secret | DLP tự tạo kênh lộ mới | Rule/category + protected reference |
| Chặn nhưng không có đường chia sẻ hợp lệ | Người dùng chuyển sang shadow IT | UX hướng dẫn approved workflow |
| Override không cần owner/case/expiry | Bypass trở thành mặc định | Scope và approval governance |
| Chọn nhãn thấp cho file redacted theo tên | Linkability và hidden data còn | Output classification review |
| Không xét vendor copy/retention | Không thể đóng lifecycle | Recipient register và reconciliation |
| Không xét ảnh/OCR | Dữ liệu text trong hình bị bỏ sót | OCR/format coverage và review |
| Không phân biệt malware scan và DLP | File sạch malware vẫn lộ dữ liệu | Threat model và kiểm soát độc lập |
| Không đo coverage | Tưởng mọi upload được giám sát | Inventory upload paths và test |
| Giảm alert bằng cách tắt rule | False negatives tăng | Targeted tuning, evidence và risk review |
| Không kiểm soát AI prompts/tools | Nội dung đi qua kênh khác file upload | Egress policy cho API/AI contexts |
| Gọi mọi nỗ lực blocked là incident đã xác nhận | Báo cáo sai tác động | Phân biệt attempt, blocked, potential, confirmed |

## 26. Checklist triển khai ngăn upload trái phép

- [ ] Xác định rõ “upload trái phép” theo dữ liệu, mục đích, actor và đích.
- [ ] Có inventory dữ liệu nguồn và những đường upload chính.
- [ ] Gắn nhãn/lineage cho tệp, export và dữ liệu phái sinh.
- [ ] Có data owner và người chịu trách nhiệm recipient/exception.
- [ ] Quyền `read`, `export` và `upload/share` được phân biệt.
- [ ] Policy xét tenant, assignment, field, recipient và purpose theo trusted context.
- [ ] Sanctioned vs unsanctioned app được phân biệt cả tenant/account.
- [ ] File xuất ra được giảm hàng/cột trước khi có bản sao nếu có thể.
- [ ] Data contract theo recipient chặn full entity/raw export không cần.
- [ ] DLP engine có rule cho classification, fingerprint, patterns và unstructured content.
- [ ] Regex/EDM/OCR/ML detection có test coverage và giới hạn rõ.
- [ ] Kiểm tra ZIP, nested archive, PDF OCR, XLSX hidden sheets và metadata.
- [ ] Unscannable/encrypted files có policy review/block theo mức rủi ro.
- [ ] Endpoint/app/proxy/CASB/cloud enforcement được map theo đường dữ liệu.
- [ ] Phân biệt inline block với post-upload/quarantine/remediation.
- [ ] TLS inspection nếu dùng có scope, cơ sở phù hợp và kiểm soát privacy.
- [ ] Pre-signed/direct-to-storage upload chỉ publish sau policy verdict.
- [ ] Quarantine có least privilege, encryption, TTL, quota và cleanup.
- [ ] Không đổi bytes của artifact sau scan trước khi publish; kiểm tra object version.
- [ ] Có revalidation actor/recipient/policy khi job xử lý dài hoặc quyền đổi.
- [ ] Service-to-service egress và AI/upload tools cũng có policy.
- [ ] BLOCK/WARN/APPROVE/QUARANTINE có semantics, message và owner rõ.
- [ ] Ngoại lệ có purpose, scope, authority, expiry, audit và review.
- [ ] Có kênh được duyệt để thực hiện nhiệm vụ hợp lệ.
- [ ] DLP alert không chứa raw PII/secret theo mặc định.
- [ ] Audit nêu rõ enforcement stage, decision và result được xác minh.
- [ ] Có phân loại potential exposure vs confirmed disclosure.
- [ ] Có incident workflow cho file đã tới cloud/recipient ngoài quyền.
- [ ] Có plan quay vòng/thu hồi credential khi secret thật đã lộ.
- [ ] Retention/deletion áp cho quarantine, staging, logs và approved upload copies.
- [ ] Không báo “đã xóa mọi nơi” khi recipient/downstream còn chưa kiểm chứng.
- [ ] Test cross-tenant, personal cloud account, wrong recipient, scanner timeout và policy drift.
- [ ] Test direct upload, chunked upload, nested files, object mutation và links.
- [ ] Có rollout/tuning theo risk và số liệu precision/false positives/coverage.
- [ ] Review khi thêm SaaS, account, nguồn dữ liệu, field, nhãn hoặc mục đích mới.

**Điểm cần ghi nhớ:** *Ngăn upload trái phép* không chỉ là tìm số điện thoại trong file rồi bấm “Block”. Đây là **kiểm soát luồng dữ liệu ra ngoài theo ngữ cảnh**: ai tải, dữ liệu nào, mục đích gì, đích nhận nào, còn quyền hay không và có cách gửi ít dữ liệu hơn không. Bảo vệ mạnh nhất là **giảm dữ liệu tại nguồn, phân quyền chuyển dữ liệu, chặn ở điểm thích hợp trước egress hoặc trước khi publish, và đối soát bản sao sau khi cho phép**. DLP chỉ đáng tin khi **kết quả thực thi được mô tả trung thực, giới hạn quan sát được nhận diện, audit không tạo lộ lọt mới và người dùng có lối đi hợp lệ để hoàn thành công việc**.


