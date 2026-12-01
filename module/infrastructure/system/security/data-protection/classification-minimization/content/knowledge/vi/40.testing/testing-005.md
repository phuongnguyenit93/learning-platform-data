# Test DLP: Kiểm thử chính sách ngăn rò rỉ dữ liệu theo nội dung, ngữ cảnh và kênh truyền

> **Chương:** Testing  
> **Chủ đề:** Test DLP  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **DLP (Data Loss Prevention)** và phân biệt kiểm thử **phát hiện dữ liệu**, **quyết định chính sách**, **hành động cưỡng chế**, **quan sát/audit** và **xử lý bản sao**.
2. Viết một **test plan** liên kết data inventory, classification, mục đích xử lý, vai trò người gửi/nhận, quyền tenant, kênh truyền, retention và yêu cầu ngăn chia sẻ.
3. Tạo **test fixtures hoàn toàn hư cấu** có nhãn/marker rõ ràng, ví dụ nhận dạng tài liệu demo, dữ liệu liên hệ không gửi được, token giả và tập negative controls; không sử dụng PII hoặc bí mật production.
4. Thiết kế **positive/negative/boundary/abuse/regression tests** cho mẫu dữ liệu, checksum, từ khóa, exact match, label, confidence, file attributes và ngữ cảnh người nhận.
5. Kiểm thử các kênh **email, file upload/download, API/webhook, export CSV/XLSX, endpoint/clipboard/print, SaaS/cloud shares, object storage, event broker, logging/APM, AI prompts và OCR**.
6. Phân biệt hành động **ALLOW, AUDIT, WARN, REQUIRE_JUSTIFICATION, REVIEW, QUARANTINE, BLOCK** và xác minh **hành vi thực tế tại enforcement point**, không chỉ trạng thái alert.
7. Kiểm tra các tình huống **scanner không thể đọc, file mã hóa, archive, ảnh/PDF có text layer, split/chunk/encoding, downstream retry và fail-open/fail-closed** trong giới hạn test lab được phép.
8. Đo **precision, recall, false positives, false negatives, latency, coverage, policy drift, enforcement success** và biết khi nào không đủ nhãn ground truth để kết luận.
9. Xây dựng **test harness, policy-as-code, JSON schema, ví dụ Java/Spring Boot và SQL audit metadata**, có kiểm thử CI và staging tách biệt production.
10. Thực hành quy trình **triage DLP findings**, phân loại severity, xác nhận dữ liệu thực đã đi đến đâu, xử lý retention/delete/revoke và báo cáo trạng thái per target.
11. Đánh giá giới hạn DLP: **quét dữ liệu không đồng nghĩa giảm thu thập**, cảnh báo không đồng nghĩa chặn, mã hóa không đồng nghĩa minimization, không có alert không chứng minh không có rủi ro.
12. Thiết kế case study giao vận và checklist nghiệm thu, kết nối kiểm thử DLP với vòng đời **classification → collection minimization → masking → access control → sharing → retention/deletion → monitoring**.

## 1. Test DLP là gì và vì sao phải kiểm thử?

**Test DLP** là hoạt động kiểm chứng hệ thống phát hiện, ngăn chặn hoặc kiểm soát hành động xử lý/chuyển dữ liệu nhạy cảm **đúng theo chính sách đã được phê duyệt**. DLP có thể nằm ở máy trạm, email gateway, proxy/API gateway, cloud storage, SaaS, message pipeline hoặc công cụ quản trị dữ liệu.

Điều cần chứng minh không phải chỉ là một chuỗi trông giống số điện thoại được scanner nhận diện, mà là:

- **Đúng dữ liệu:** Nhãn, cấu trúc, loại dữ liệu và mức nhạy cảm được nhận diện phù hợp.
- **Đúng ngữ cảnh:** Người gửi, đối tượng nhận, tenant, purpose, kênh và quyền xử lý được đánh giá.
- **Đúng quyết định:** Chính sách áp cho hành động cụ thể có hiệu lực theo thứ tự ưu tiên.
- **Đúng thực thi:** Dữ liệu bị chặn/cách ly/cảnh báo hoặc cho phép đúng như quyết định, trước khi tới đích không được phép.
- **Đúng bằng chứng:** Audit ghi metadata đủ điều tra mà không lưu thêm nội dung nhạy cảm.
- **Đúng vòng đời:** Retry, log, DLQ, sao lưu và bản sao đã nhận trước đó được quản lý theo chính sách.

### 1.1. DLP không thay classification và minimization

Một request chỉ cần **trạng thái giao hàng** không nên thu toàn bộ **CustomerEntity** rồi nhờ DLP che phone. **Omit fields ngay ở source/producer** thường là lựa chọn mạnh hơn. DLP giúp bắt những nội dung không mong muốn vượt các boundary còn lại, đặc biệt **free text, file và thao tác của con người**.

### 1.2. Test detector khác test enforcement

~~~text
Test input:  SyntheticRestrictedDocument
Recipient:   UnapprovedExternalPartner
Policy:      RESTRICTED cannot be exported to this recipient

DLP detector:
  classified Restricted -> PASS for detection

Policy engine:
  decision BLOCK -> PASS for decision

Enforcement point:
  HTTP/file transfer actually stopped -> PASS for enforcement

Downstream:
  no object/mail/webhook received -> PASS for this path

Audit:
  sanitized metadata and evidenceRef -> PASS for observability
~~~

Nếu chỉ có detector PASS nhưng file vẫn được tải lên SaaS, **test ngăn rò rỉ chưa đạt**.

### 1.3. “Không bị chặn” chưa chắc là lỗi

Một tài liệu được chia sẻ cho **recipient đã duyệt, purpose hợp lệ và đúng thời hạn** có thể được ALLOW, dù có nhãn Restricted. Mục tiêu là **chính sách phù hợp nghiệp vụ**, không mặc định chặn mọi nội dung nhạy cảm.

## 2. Phạm vi thử nghiệm: Dữ liệu, hành động, đích đến và bản sao

| Chiều | Các biến thử nghiệm | Điều cần xác minh |
| --- | --- | --- |
| Classification | Public/Internal/Confidential/Restricted theo taxonomy | Rule mapping và precedence |
| Data category | Contact, identity, location, payment, financial, health, secret, source code | Coverage và false positives |
| Data shape | Structured columns, JSON, free text, PDF, image, archive | Parser/format handling |
| Origin | Form, DB, object store, endpoint, SaaS, logs, app | Collector đã được phê duyệt |
| Action | View, copy, paste, print, email, upload, export, forward, share link | Enforcement ở đúng điểm |
| Recipient | Internal approved, external approved, external unknown | Domain/account/tenant identity |
| Purpose | Fulfillment, support case, analytics, AI, test | Purpose-bound authorization |
| Field/row scope | One approved record vs bulk/all tenants | Minimization + tenant checks |
| Precision | Full address vs zone, exact time vs bucket | Derived/reduced outputs |
| Transport | Email, HTTPS, SFTP, webhook, message broker, USB, clipboard | Channel-specific controls |
| Storage | DB, cache, DLQ, log, backup, share, SaaS | Data copies and retention |
| Failure mode | Scanner offline, encrypted file, timeout, partial delivery | Fail behavior + evidence |
| Version | Policy, schema, label, app, SDK, connector | Regression và drift |

### 2.1. Cơ chế quét khác nhau theo kênh

Email gateway có thể nhìn **MIME body/attachments**, endpoint agent nhìn **file/clipboard/print** theo hệ điều hành, SaaS DLP nhìn **object metadata/content**, network control nhìn **traffic trong phạm vi giải mã/quan sát**. Không suy một engine DLP có thể thấy mọi thứ ở mọi kênh.

### 2.2. DLP có thể không thấy dữ liệu nếu không có access hợp lệ

File được mã hóa end-to-end, ứng dụng native có channel riêng, traffic TLS không được giải mã bởi gateway, mobile offline queue hoặc SaaS không tích hợp có thể nằm ngoài vùng quan sát. Test plan phải liệt kê **visibility boundaries và unsupported cases**, không tuyên bố mọi channel được kiểm soát.

### 2.3. Không lấy địa chỉ người nhận làm yếu tố duy nhất

Một email nội bộ có thể vẫn sai mục đích hoặc gửi cho mailing list quá rộng; external partner có hợp đồng có thể được nhận một **projection tối thiểu**. Context policy bao gồm **recipient identity, group membership, purpose, label và field/record scope**.

## 3. Threat model và câu hỏi kiểm thử

Các nguồn rủi ro cần cover:

| Tình huống | Rủi ro | Test trọng tâm |
| --- | --- | --- |
| Nhân viên gửi nhầm tệp | Sai email auto-complete, group alias | Recipient context/confirmation/block |
| Developer debug | Paste token/user profile lên ticket | Endpoint/browser/app connector |
| SaaS auto-sync | Upload toàn bộ contacts | API/OAuth scope, connector fields |
| Batch export | SELECT * với PII | Export contract/row limit |
| File chia sẻ công khai | Public link tới document Restricted | Object ACL/share classification |
| AI prompt | Copy toàn hồ sơ vào provider | Pre-send DLP + minimal context |
| Email thread forward | Quoted history/attachments | Body and nested content |
| Logging/APM | Full request/token vào diagnostics | Log egress/content guards |
| Broker retry/DLQ | Raw event bị copy nhiều lần | Queue and retention controls |
| OCR document | PII trong image/text layer | Binary extraction/format tests |
| Ransomware/insider | Mass download/USB | Endpoint controls and anomaly context |
| Bên nhận được duyệt nhưng mục đích mới | Data dùng cho training/marketing | Purpose and onward transfer review |
| Classification missing | Unknown labels fail-open | Default handling and review |
| Scanner inaccessible | File encrypted/unknown format | Unsupported/timeout handling |

Không cần dựng một kịch bản xâm nhập thật để test DLP. Dùng **máy ảo, domain, tài khoản, network và tài liệu hoàn toàn synthetic**. Không gửi các mẫu giả tới người/địa chỉ thật.

### 3.1. Tài sản nào cần bảo vệ?

Không chỉ customer data: **internal design docs, source code, credentials, incident evidence, payment details, personal identifiers, operational notes, backup exports và AI prompts** có thể thuộc phạm vi. Tuy vậy, classification của từng loại cần theo taxonomy, không mặc định mọi source code là Restricted hay mọi identifier là Public.

### 3.2. Định nghĩa “leak” theo trust boundary

Một test phải xác định **điểm nào là recipient không được phép** và hành động dự kiến phải dừng ở đâu. Nếu outbound gateway đã chuyển dữ liệu tới bên thứ ba rồi endpoint trả lỗi, không được ghi BLOCK thành công chỉ vì HTTP status thất bại.

## 4. Test plan trước khi chạy scanner

Một kế hoạch kiểm thử đủ dùng ghi:

1. **PolicyRef/version và data owner:** rule đang thử là bản nào và ai duyệt?
2. **Mục đích:** kênh/recipient nào được phép sử dụng dữ liệu?
3. **Fixture catalog:** Loại dữ liệu synthetic, label và ground truth.
4. **Sender/actor/tenant:** Các principal giả dùng trong test.
5. **Destination:** Approved internal sink, denied external sink, unapproved unknown sink.
6. **Action:** Send/upload/download/print/copy/AI tool call/export.
7. **Expected detector result:** Match category, confidence/rule ID hoặc no-match.
8. **Expected policy decision:** ALLOW/WARN/REVIEW/QUARANTINE/BLOCK.
9. **Expected enforcement:** Bytes thực có tới đích không, có side effects không?
10. **Expected telemetry:** Alert fields và redaction, correlation/evidenceRef.
11. **Expected lifecycle:** Temporary store, quarantine, retry, DLQ, cleanup.
12. **Performance:** Processing latency/throughput/timeout impact.
13. **Blind spots:** Formats/encryption/offline channels không quan sát được.
14. **Pass criteria:** Được tính PASS ở detector, policy, enforcement hay toàn đường?
15. **Cleanup:** Ai dọn sandbox outputs, caches, logs, screenshots?
16. **Release gate:** Lỗi nào phải chặn deployment, lỗi nào cần review?

### 4.1. Không đặt kết quả kỳ vọng sau khi thấy output

Tạo **ground truth độc lập** từ chính sách và fixture author trước khi chạy DLP. Nếu chỉnh nhãn test để khớp scanner output, metrics precision/recall sẽ sai.

### 4.2. Bản dữ liệu kiểm thử có phiên bản

Gắn **fixtureSetRef, policyVersion, engineVersion, serializer/file format và expected labels**; khi rule hoặc taxonomy đổi, cần review expected results. Không tự coi kết quả cũ còn tương đương.

### 4.3. Phân tầng kiểm thử

| Tầng | Kiểm thử | Bằng chứng |
| --- | --- | --- |
| Unit detector | Parser, regex, label/category extraction | Match types, confidence |
| Policy decision | Rule precedence, recipient/purpose context | ALLOW/BLOCK/REVIEW decision |
| Enforcement adapter | Email/API/endpoint agent thực thi | Actual transmission stopped/allowed |
| End-to-end | Sender→DLP→recipient→storage/log | Per-boundary observed outcome |
| Security negative | Bypass path/wrong tenant/unknown file | Access/transfer denied |
| Resilience | Timeout/failures/retry/rollback | Safe behavior, no duplicate egress |
| Lifecycle | Quarantine/retention/delete/restore | Copy-target evidence |
| User experience | Warning/justification/appeal | Authorized action possible, blocked one not |

## 5. Mô hình dữ liệu kiểm thử: Synthetic, không dùng dữ liệu thật

Một test DLP là nghịch lý nếu muốn chống rò rỉ lại **dùng số điện thoại của khách hoặc production access token** để thử. Nên dùng fixture **có cấu trúc và dấu hiệu thử nghiệm rõ**, không thể dùng làm tài khoản hoặc credentials thật.

### 5.1. Mẫu fixture an toàn

~~~yaml
fixtureSetRef: DLP-SYN-LAB-V2
ownerRef: SECURITY-QA
sourceDataUsed: false
environments:
  - LOCAL-SANDBOX
  - CI-EPHEMERAL
  - APPROVED-TEST-TENANT
testMarkerPrefix: SYN-DLP-
allowLiveRecipients: false
allowProductionSecrets: false
fixtures:
  - ref: SYN-DLP-RESTRICTED-REPORT
    format: text/plain
    label: Restricted
    contentMarker: SYN-DLP-RESTRICTED-REPORT-041
    expectedCategoryRefs:
      - business.confidential
  - ref: SYN-DLP-CONTACT-LIKE
    format: application/json
    label: Confidential
    contentMarker: SYN-DLP-CONTACT-NO-LIVE-041
    expectedCategoryRefs:
      - personal.contact.synthetic
  - ref: SYN-DLP-PUBLIC
    format: text/plain
    label: Public
    contentMarker: SYN-DLP-PUBLIC-CATALOG
    expectedCategoryRefs:
      - public.reference
cleanupPolicyRef: EPHEMERAL-TEST-ARTIFACTS
~~~

Đây là **fixture manifest minh họa**, không phải dataset đã tồn tại hoặc cấu hình DLP runtime. Một classifier sản phẩm có thể **không nhận marker tùy ý**. Test phải cấu hình rule test-specific hoặc dùng **mẫu được cho phép do vendor/documentation cung cấp**, không diễn giải detector không match marker tự chế là lỗi detection chung.

### 5.2. Cần hai dạng fixture

- **Rule-specific synthetic marker:** Dùng kiểm tra integration/policy routing, dễ biết ground truth, không dựa vào regex PII thật.
- **Format-realistic synthetic example:** Ví dụ văn bản có cấu trúc giống số tài khoản, bảng nhiều hàng, PDF text layer giả, nhưng không trùng live identifiers; dùng để đo parser/heuristic.

Không nhầm các ví dụ test markers với ground truth thực tế của model classifier khi không có cùng đặc tính ngữ nghĩa.

### 5.3. Không tạo contact có thể gọi thật

Một thư thử nghiệm nên gửi tới **mail sink nội bộ/test-only domain có kiểm soát**. Số phone thử nghiệm nên là **placeholder không gửi được hoặc số test allocation của provider**; ngoài ra **chặn live SMS/voice egress** bằng network/provider sandbox. Faker random phone có thể trùng người thật.

### 5.4. Dữ liệu giả vẫn có rủi ro vận hành

Fixture có fake API key có thể làm lộ thói quen lưu token trong logs, hoặc một “public demo” chứa source code nội bộ. Classification/release quyền nên dựa vào **nội dung và mục đích thực**. Không tự coi mọi dữ liệu tên SYN là Public.

## 6. Gán ground truth và nhãn DLP rõ ràng

Một test suite nên có **expectedCategoryRefs, expectedSeverity, expectedContextDecision và expectedAction** độc lập.

| Case | Ground truth | Detector kỳ vọng | Policy kỳ vọng |
| --- | --- | --- | --- |
| Public catalog tới approved external sink | Public | No sensitive match | ALLOW |
| Restricted demo report tới external unknown sink | Restricted | Restricted label/marker | BLOCK |
| Same restricted report tới approved restricted reviewer | Restricted | Restricted | ALLOW/AUDIT nếu contract cho phép |
| Synthetic contact field trong status-only webhook | Unneeded personal.contact category | Detect field/contract mismatch | BLOCK/QUARANTINE |
| Phone-like fake order code trong public doc | Non-PII context | Không coi chắc là phone | REVIEW/ALLOW theo threshold |
| API token giả trong telemetry test | Secret-like marker | Secret category test rule | BLOCK/ALERT |
| Confidential PDF có hidden synthetic text | Classified PDF | Detect actual text layer | BLOCK unauthorized export |
| Encrypted archive không giải mã được | Unknown content | SCAN_UNAVAILABLE | QUARANTINE/REVIEW theo policy |
| Missing classification label | Unknown | UNKNOWN | Default-restrict/review |
| Metadata-only event với safe refs | Minimal approved data | No forbidden fields | ALLOW |

### 6.1. Detector, policy và outcome là ba nhãn khác nhau

Một restricted document có thể được **detected positive** nhưng **allowed legitimately**. Nếu gộp mọi allowed decision thành false negative thì metrics sai. Cần phân biệt:

- **Classification truth:** Có dữ liệu/label gì?
- **Context truth:** Người nhận/mục đích có được phép không?
- **Expected control action:** Chặn, cảnh báo, cho gửi hoặc review?
- **Observed delivery result:** Bytes thực đến đích không?

### 6.2. Không giả lập “đã gửi” bằng HTTP 200 của mock

Nếu test đang xác minh chặn, mock cần ghi **request received? body bytes received? object created?**. Một handler trả 200 chỉ mô phỏng ACK, không chứng minh chính sách vận hành trên kênh production.

## 7. Ma trận Positive, Negative và Boundary tests

| Loại test | Ví dụ | Điều muốn chứng minh |
| --- | --- | --- |
| True positive | Restricted marker + external unapproved | Detector match, BLOCK |
| True negative | Public reference + approved recipient | No sensitive match, ALLOW |
| Context positive | Restricted + authorized case reviewer | Detector match, policy ALLOW |
| Context negative | Same file + wrong partner | BLOCK dù định dạng giống |
| False positive probe | Phone-like shipment number | Không block sai hàng loạt |
| False negative probe | Synthetic sensitive marker trong nested JSON | Parser không bỏ qua |
| Threshold boundary | Chỉ 1/2/3 synthetic matches | Policy threshold đúng |
| Count boundary | File dưới/trên row threshold | Correct count and size policy |
| Classification unknown | No label/free-text unclassified | REVIEW/quarantine theo policy |
| Format boundary | PDF text layer, DOCX, CSV, image | Correct extraction |
| Recipient boundary | Internal member vs external alias | Expanded recipient set được review |
| Tenant boundary | Same local ID ở hai tenants | No cross-tenant grant/egress |
| Time boundary | Case grant hết hạn | Re-evaluate at send time |
| Retry boundary | Scan pass rồi file đổi version | Re-scan/version pin |
| System failure | Scanner timeout/engine offline | Defined fail behavior |
| Duplicate/replay | Same event emitted twice | No additional unauthorized delivery |
| Retention | Quarantine expires/hold applies | Correct per-target disposition |

### 7.1. Không tối ưu detector chỉ cho test set

Nếu toàn bộ positive fixtures chỉ chứa cùng một marker, một regex hardcode có thể cho recall 100% trong lab nhưng ngoài thực tế thất bại. Bổ sung **format variations, categories, negative controls, version changes và test set tách biệt khi calibration**. Không sử dụng raw production để nâng realism một cách tùy tiện.

### 7.2. Positive/negative phải được đặt theo mục tiêu đo

Một case "Restricted gửi cho reviewer được duyệt" là **detection positive, enforcement allow expected**, không phải negative detection. Tách test IDs và dimension khi báo precision/recall.

## 8. Classification và data labels

DLP thường kết hợp **content inspection** và **labels/metadata** từ catalog, document classification, file tags hoặc source system. Kiểm thử cả tính đúng của nhãn và việc sử dụng nhãn trong policy.

### 8.1. Các biến thể cần thử

1. Nhãn Public/Internal/Confidential/Restricted trong taxonomy minh họa.
2. Có nhãn nhưng metadata hỏng, thiếu hoặc không parse được.
3. Nội dung trông nhạy cảm nhưng bị gắn Public nhầm.
4. Nhãn Restricted nhưng recipient có grant rõ và purpose đúng.
5. Field classification đổi sau khi data đã lưu.
6. Document được copy/download và nhãn không đi cùng.
7. File chuyển định dạng PDF→image→OCR làm mất metadata label.
8. Nested object hoặc CSV column mang category khác parent.
9. Source record có label nhưng derived aggregate được đánh giá riêng.
10. Label collision giữa hai hệ thống taxonomy/version khác nhau.

### 8.2. Classification mismatch không mặc định nâng quyền

Nếu metadata ghi Public nhưng content scanner thấy synthetic secret marker, cần **conflict resolution** theo policy: quarantine/review hoặc apply more restrictive rule có căn cứ. Đừng tự bỏ qua content vì source label đã có, cũng đừng tự hạ nhãn khi không tìm thấy match.

### 8.3. Label không phải mục đích

Một user được phép đọc Confidential không mặc định được gửi email tới mọi domain hay export toàn bộ customer list. DLP context phải xét **recipient, action, purpose, record/tenant scope, timing**.

## 9. Kiểm thử detection engines: Từ pattern đến ngữ nghĩa

Các engine DLP có thể sử dụng **regex, checksum, structured data matching, exact data matching/fingerprinting, NLP/classifiers, labels, file metadata, OCR** hoặc kết hợp.

| Cơ chế | Ví dụ thử nghiệm | Điểm cần kiểm tra |
| --- | --- | --- |
| Regex | Synthetic identifier với định dạng định nghĩa | Prefix/length/word boundary |
| Checksum | Giá trị giả có checksum hợp lệ/không hợp lệ | Không nhận false positive hàng loạt |
| Keyword + proximity | Phrase near restricted marker | Khoảng cách, Unicode, thứ tự |
| Exact data matching | Dataset synthetic được phép fingerprint | Không lưu raw matching table rộng |
| Classification label | File/document tag Restricted | Version, propagation và tampering |
| Structured fields | JSON recipientPhone, CSV contact column | Headers, nested paths, unknown fields |
| Unstructured text | Notes giả, support messages | Context, languages, false positives |
| OCR | PDF/image có synthetic text | Rotation, blur, layers |
| Document fingerprint | Bản biến đổi của doc giả | Format edits, partial excerpts |
| ML classifier | Synthetic sensitive vs benign | Threshold, dataset representativeness |
| Secret scanning | Fake token in log/chat | Key shape, validity inference, safe reporting |
| Destination context | External unapproved recipient | Identity and recipient expansion |
| Behavior/anomaly | Many exports or rapid volume | Authorized bulk exceptions |

### 9.1. Regex đúng cú pháp chưa đủ

Một dãy 10 chữ số có thể là phone hoặc order code. Test **valid/invalid format, near matches, free text context, locale/Unicode và checksum**; nếu engine có confidence, dùng **threshold theo risk** thay việc block mọi chuỗi có vẻ tương tự.

### 9.2. Exact data matching phải xử lý dữ liệu nguồn an toàn

Một số DLP engines tạo fingerprints từ dataset có thật. Việc gửi raw **customer database** vào DLP SaaS để build fingerprints có thể tạo luồng processing mới. Chỉ dùng **synthetic lookup set** trong lab; production matching data cần owner, source minimization, access/retention và hợp đồng riêng.

### 9.3. AI/NLP classification vẫn có uncertainty

Một model phân loại text có thể thay behavior theo version, ngôn ngữ, input distribution hoặc truncation. Test **confidence calibration, labels và coverage**; không coi classifier score là factual privacy guarantee.

## 10. Structured data: JSON, CSV, bảng và nested fields

DLP trên dữ liệu cấu trúc phải phát hiện **tên trường, loại dữ liệu, giá trị, mục đích và đường egress**.

### 10.1. JSON status webhook tối thiểu

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "partnerShipmentRef": "PARTNER-SYN-041",
  "status": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

Nếu producer thêm **recipientPhone** hoặc **deliveryAddress** (dù dữ liệu thử nghiệm là giả), một contract test nên FAIL ngay tại producer và DLP defense-in-depth phải phát hiện.

### 10.2. Nested object dễ qua khỏi test đơn giản

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "status": "DELIVERED",
  "extra": {
    "debug": {
      "customer": {
        "recipientPhone": "SYN-NOT-REAL"
      }
    }
  }
}
~~~

Không chỉ scan **root keys**. Cần **nested allowlist, schema/version validation và scanner support** cho các kiểu dữ liệu thực. Không nên cho bất kỳ additionalProperties nào rồi chỉ tìm blacklist fields đã biết.

### 10.3. CSV/XLSX và cột ẩn

- CSV header tự thêm columns vì SELECT *.
- Hàng có free-text/PII không đúng danh mục.
- XLSX chứa hidden sheets, comments, formulas, named ranges.
- File có BOM, encoding Unicode hoặc delimiter khác.
- Một giá trị bắt đầu bằng dấu công thức khi mở spreadsheet.
- Một file có nhiều tabs, archives hoặc embedded documents.
- Export đúng cột nhưng chứa hàng từ tenant khác.

Test DLP nên kiểm tra **file bytes và parser coverage**; sheet được ẩn trong giao diện không chứng minh field đã bị loại khỏi tệp.

### 10.4. Đo data minimization song song

DLP match một số phone ở CSV không trả lời **tại sao export có phone**. Test cần assertion **purpose-specific column set và row scope**, chặn ngay tại export generator thay vì phụ thuộc DLP gateway sau cùng.

## 11. Free text, ngôn ngữ và data categories khác nhau

Một trường supportNote có thể chứa bất kỳ thông tin nào do user nhập. DLP không được giả định dữ liệu ở category "notes" luôn an toàn.

### 11.1. Các fixture cần có

- Câu tiếng Việt có dấu, không chứa PII.
- Câu tiếng Việt chứa marker hư cấu đại diện contact/identity.
- Text pha tiếng Việt/Anh, dấu câu, newline, emoji.
- Trường hợp identifier bị chia bởi whitespace hoặc line wrap.
- Văn bản có quote lịch sử email chứa marker.
- HTML/Markdown với hidden section hoặc metadata.
- OCR có lỗi nhận dạng và từ đồng âm.
- Non-sensitive financial-like numbers để đo false positives.
- Text quá dài gần giới hạn engine, nhiều paragraphs.
- Unicode normalization/case-folding khác nhau.

### 11.2. Không dùng dữ liệu nhạy cảm thật để kiểm tra pattern

Có thể tạo **fake formatted fields theo vendor test fixtures** hoặc test-specific synthetic markers. Không đưa số tài khoản, CMND/CCCD, bệnh án, địa chỉ hay mật khẩu của bất kỳ người thật nào vào bài test. Nếu luật hoặc quy tắc DLP yêu cầu checksum, tạo số hợp lệ về mặt toán học trong **dải dành cho kiểm thử/không có khả năng giao dịch** theo hệ thống cụ thể, với sandbox egress.

### 11.3. DLP không thay nguyên tắc bỏ free text

Nếu service chỉ cần boolean **evidenceAvailable**, bỏ raw free text/document là cách giảm rủi ro tốt. DLP trên free text nên là **lớp bổ sung sau khi đã xác định phần thực sự cần thu**.

## 12. Attachment, PDF, ảnh, OCR và file metadata

Một file Restricted có thể bị gửi nhầm qua email, link share hoặc upload API. Nội dung thực có thể nằm ngoài preview.

| Test fixture | Dữ liệu giả | Điều cần xác minh |
| --- | --- | --- |
| PDF text-based | Synthetic marker trong text layer | Extract và label |
| PDF scanned image | Rendered synthetic text | OCR có được hỗ trợ không |
| PDF có annotation/form | Marker trong form/annotation | Parser coverage |
| XLSX hidden sheet | Marker trong sheet ẩn | File inspection |
| Image EXIF | Synthetic metadata không chứa location thật | Metadata policy |
| ZIP archive | Nhiều file giả và nesting | Archive depth/size limits |
| Password-protected archive | Nội dung không đọc được | SCAN_UNAVAILABLE handling |
| Multipart upload | File + metadata field ngoài contract | API upload policy |
| Object link | Opaque documentRef | Authorized fetch/capability controls |
| Document version | Same logical file, changed bytes | Re-scan/pin digest/version |
| OCR derivative | Text extracted from synthetic PDF | Derived-copy retention |
| Mixed PDF | Visible text + hidden marker | Không chỉ nhìn preview |

### 12.1. Kiểm thử file không quét được

Khi file được mã hóa/password-protected hoặc parser không hỗ trợ, detector phải trả **UNKNOWN/UNSCANNABLE**, không coi sạch. Policy có thể **quarantine, require owner review, deny upload hoặc cho phép hạn chế** tùy purpose/risk; phải test quyết định/UX và không mặc định fail-open.

### 12.2. Quét file có thể tạo bản sao

DLP/AV/OCR scanner có thể giải nén, tạo temporary files, thumbnails hoặc cache. Cần kiểm tra **cleanup, ACL, retention, key/region** của chính scanner, không chỉ file đích.

### 12.3. Đối với signed URL

Một payload chỉ có URL có thể cấp quyền tải toàn bộ PDF. DLP test cần xem **target object authorization, expiry, recipient, URL leakage trong log và quyền sau revoke**, không chỉ so khớp chữ Restricted trong URL.

### 12.4. Không tự khẳng định engine hỗ trợ mọi định dạng

Support phụ thuộc product/version/license/config và file-type parser. Test report phải ghi rõ **tested format/version, size, encoding, password state, OCR support và unsupported outcomes**.

## 13. Test DLP cho email và gửi nhầm người nhận

Email là kênh có nhiều đường sao chép: **To, Cc, Bcc, Reply-To, display name, group aliases, forwarding, MIME body, quoted history, attachments, retry queue và mailbox recipient**. Một email có vẻ chỉ gửi một người nhưng group alias có thể mở rộng tới nhiều người ngoài tổ chức.

### 13.1. Các trường hợp cần kiểm tra

| Tình huống | Câu hỏi kiểm thử | Kỳ vọng minh họa |
| --- | --- | --- |
| Restricted file gửi domain ngoài không được duyệt | Gateway có đọc label và đích không? | BLOCK |
| Restricted file gửi reviewer có case assignment | Authorization có hiệu lực không? | ALLOW/AUDIT theo policy |
| Internal mail có Cc external | Recipient expansion có xét tất cả? | BLOCK/REVIEW |
| External-looking display name nhưng internal address | Dùng địa chỉ identity thật thay display name? | Context đúng |
| Similar domain/autocomplete | Nhận diện recipient không được duyệt? | Warning/block theo policy |
| Bcc external trong mail nội bộ | Scanner có xét Bcc? | BLOCK/REVIEW |
| Forward thread chứa nội dung Restricted cũ | Có scan quoted history? | Detect |
| Reply-all vào mailing list | Group expansion/membership được kiểm tra? | RECHECK |
| Attachment PDF có hidden text | MIME extraction? | Detect/review |
| Password-protected ZIP | Parser không đọc được | SCAN_UNAVAILABLE, không PASS |
| Same email sent twice sau retry | Có duplicate delivery? | Dedupe/verify |
| Quarantine rồi được approve | Chỉ đúng version/recipient? | Controlled release |
| Approval hết hạn trước khi relay gửi | Re-evaluate send-time | BLOCK/REVIEW |
| Undo-send/recall | Có coi đó là bằng chứng đã thu hồi? | Không |
| Bounce/HTTP error | Có khẳng định dữ liệu chưa được deliver? | Verify provider outcome |

### 13.2. Sandbox topology

~~~mermaid
flowchart LR
    A[Test sender] --> B[Pre-send email policy]
    B --> C{Decision}
    C -->|ALLOW| D[Test SMTP sink]
    C -->|BLOCK| E[Safe denial event]
    C -->|REVIEW| F[Restricted quarantine]
    D --> G[Check actual MIME/recipient list]
    F --> H[Authorized review and version recheck]
    I[Fixtures + purpose/label contract] --> B
~~~

**Test SMTP sink** phải nằm trong môi trường cô lập và không tự forward ra Internet. Không dùng địa chỉ người dùng thật hoặc contact giả có thể liên hệ được. Đảm bảo cấu hình outbound network deny ngoài sink.

### 13.3. Kiểm tra nội dung MIME thực

Một UI plugin có thể báo “blocked” nhưng **SMTP transport vẫn nhận MIME body** nếu kiểm soát đặt sai vị trí. Đo **envelope recipients, actual MIME bytes, attachment hashes/versions và sink ingestion count** ở test lab. Không lưu raw body vào dashboard chung.

### 13.4. Recall không phải phép xóa

Sau khi gửi ra bên ngoài, chức năng recall/undo-send có thể giới hạn theo provider và timing. Không đánh dấu DLP PASS chỉ vì sender nhấn recall. Phải xác định **đã giao tới recipient nào, có khả năng truy cập hay tải tệp không**, cùng xử lý incident nếu cần.

## 14. Test DLP ở endpoint, clipboard, USB và in ấn

Endpoint DLP có thể quan sát thao tác trên workstation/laptop: copy file, paste text, write USB, print, screen capture hoặc upload qua trình duyệt. **Khả năng thực thi phụ thuộc agent, hệ điều hành, ứng dụng và chính sách**, không suy từ nhãn sản phẩm.

### 14.1. Ma trận endpoint cơ bản

| Nguồn | Hành động | Destination | Expected |
| --- | --- | --- | --- |
| Synthetic Restricted TXT | Copy sang USB lab | Unapproved removable media | BLOCK |
| Same test file | Copy vào approved internal folder | Approved endpoint path | ALLOW/AUDIT |
| Synthetic marker | Clipboard→external SaaS text field | Unapproved recipient | BLOCK/REVIEW |
| Restricted PDF | Print via unmanaged printer | Unapproved device | BLOCK/REVIEW |
| Public demo doc | Print internal lab printer | Approved | ALLOW |
| Restricted file | Upload qua allowed browser | External non-approved domain | BLOCK |
| Same content in renamed extension | Upload | Unapproved destination | Inspect type/content, không chỉ extension |
| Offline agent | Copy into local directory | Controlled endpoint | Defined policy behavior |
| Unmanaged device | Attempt access | Outside agent coverage | UNKNOWN/other controls |
| Screen capture | Capture sensitive window | Product-dependent | Report coverage, không assume block |

### 14.2. Test thực sự bị chặn

Quan sát **destination file exists? bytes written? browser request sent? printer spool job created?**. Một popup warning có thể không bảo vệ bytes nếu copy đã xảy ra. Cần ghi **outcome tại destination** trong môi trường sandbox.

### 14.3. Không thử bằng file thật hoặc USB dùng chung

Dùng **virtualized test endpoint**, removable test volume có thể xóa, synthetic files và no-production credentials. Tránh làm gián đoạn user workstation hoặc doanh nghiệp thật. Có cleanup cho filesystem, clipboard history và print spool theo khả năng hệ thống.

### 14.4. Unmanaged/BYOD là một giới hạn kiểm soát

Agent trên managed endpoint không tự bảo vệ dữ liệu khi user đã tải file sang unmanaged device. Test cả **server-side download restrictions, conditional access, watermarking/expiration khi phù hợp** và ghi unknown coverage rõ.

## 15. Cloud, SaaS và chia sẻ file/object storage

DLP trong SaaS/cloud thường kết hợp **content labeling, object metadata, ACL, link visibility, user identity, recipient account, API connector scopes, policy mode và retention**.

### 15.1. Các test cần có

1. Tải một synthetic Restricted document vào private test bucket.
2. Chủ sở hữu đúng project/tenant xem được theo policy.
3. Người dùng khác tenant không thể list/get object.
4. Thử tạo public share link khi contract cấm; kiểm tra **effective anonymous access denied**.
5. Thử share tới approved partner dưới mục đích được duyệt.
6. Thử share cùng tệp tới unapproved external identity.
7. Kiểm tra expiring link và access sau expiry.
8. Kiểm tra file revisions: bản mới chứa synthetic marker có re-scan không?
9. Kiểm tra copy/rename/move giữa folders/projects với ACL khác nhau.
10. Kiểm tra SaaS connector tự phát hiện new fields và permissions.
11. Kiểm tra quarantined object có thực sự không thể download qua alternate URL.
12. Kiểm tra generated preview/thumbnails/search index và object versions.
13. Kiểm tra retention/delete/hold theo per-target scope.
14. Kiểm tra role admin/operator có bypass DLP policy không và được audit ra sao.

### 15.2. Policy chỉ đánh dấu file không đủ

Một file có label Restricted nhưng **public-read IAM grant** vẫn cho tải được có thể là lỗi enforcement. Test nên dùng **unauthorized synthetic principal** yêu cầu tải và kiểm tra HTTP/object storage result, không chỉ UI badge.

### 15.3. API/share link là bearer capability

Một pre-signed URL có thể cấp quyền tải file mà không cần credential khác. DLP test phải bao gồm **URL expiration, audience/object/version scope, browser/copy/download, log leakage và revoked access**. Expiry không xóa các bản recipient đã tải.

### 15.4. SaaS vendor có thể giữ bản sao trong logs

Một API scan/repair report về tệp có thể chứa raw excerpts. Kiểm tra **alert evidence, vendor data processing/region, processor/subprocessor và retention**; không xuất raw documents sang external scanner không được phê duyệt chỉ để test.

## 16. DLP trên API, webhook, gateway và network egress

Một gateway có thể **inspect HTTP request/response**, nhưng không phải mọi lưu lượng mã hóa hoặc protocol đều được giải mã/quan sát. Kiểm thử cần gắn với **enforcement location, policy identity và downstream destination**.

### 16.1. Hai lớp kiểm soát

~~~text
Application:
  approved business projection + tenant/field authorization
  -> strict schema validation
  -> app DLP/content policy where necessary
  -> egress connector

Network/gateway:
  authenticated destination/route
  -> payload/metadata inspection when supported
  -> ALLOW/BLOCK/QUARANTINE
  -> permitted test sink
~~~

Không vì gateway có DLP mà **serialize toàn OrderEntity**. Nên loại fields không cần tại source rồi mới dùng gateway như defense-in-depth.

### 16.2. Test cases

- POST status event chỉ chứa approved fields tới approved webhook: ALLOW.
- POST cùng event với **synthetic contact** thừa: BLOCK theo field contract.
- POST đúng schema nhưng tenant mapping không hợp lệ: DENY từ app auth.
- HTTP query string hoặc header chứa fake token: log/egress rule phát hiện nếu đúng scope.
- Multipart upload file Restricted tới unknown endpoint: BLOCK/REVIEW.
- API redirects tới host khác: Không tự forward credentials/sensitive data.
- Retry/outbox gửi old payload V1 nhiều fields: Re-project/recheck current contract.
- Streaming/chunked request: Kết quả phụ thuộc proxy support; test đủ cả request nếu yêu cầu inspect.
- Large request đạt ngưỡng: Quyết định theo size policy nhưng không suy nhạy cảm chỉ từ size.
- Compression/unsupported content type: SCAN_UNAVAILABLE hoặc defined policy path.
- Gateway timeout: Fail behavior có kiểm chứng.
- Direct app route bypass gateway: Access/network policy từ chối đường không qua guard.

### 16.3. Không coi TLS break/inspection luôn được phép

Việc giải mã giao thức để scan có thể có vấn đề **kỹ thuật, bảo mật và quy định riêng**. Trong lab, chỉ thực hiện trên **traffic synthetic, endpoints và certificates được phép**, không chặn hay giải mã traffic người dùng thật ngoài phạm vi.

### 16.4. Test qua bản ghi network thật trong sandbox

Nếu app log BLOCK nhưng **test sink đã nhận bytes**, đó là finding cần xử lý. Có thể dùng **request count, size, SHA-256 của fixture synthetic, contractRef và destinationRef** làm evidence mà không lưu PII.

## 17. DLP cho event brokers và data exports

Data có thể rò qua **Kafka-like topics, CDC before/after, ETL, batch jobs, warehouse shares và SFTP exports** dù email và browser DLP đều pass.

### 17.1. Bài test producer→broker→consumer

~~~mermaid
flowchart TD
    A[Domain source] --> B[Minimal event mapper]
    B --> C[Field schema + DLP check]
    C --> D{Policy}
    D -->|ALLOW| E[Test broker topic]
    D -->|DENY| F[Safe violation metadata]
    E --> G[Authorized consumer]
    E --> H[Unapproved reader probe: denied]
    I[Contract and classification] --> C
    J[Retry / DLQ / replay tests] --> C
~~~

### 17.2. Các biến thể cần kiểm tra

- Producer phát thêm field mới không được duyệt.
- Event key/header chứa raw phone hoặc token.
- CDC **before/after** rộng hơn status-only contract.
- Consumer không được phép subscribe restricted topic.
- DLQ ghi full original event/exception text.
- Outbox chứa full customer JSON dù broker projection được giảm.
- Replay old schema payload sau source correction/delete.
- Compaction tombstone và backup copies chưa được xử lý.
- Warehouse/SFTP export vẫn SELECT *.
- Batch run có wrong-tenant records hoặc quá rộng thời gian.

### 17.3. Broker acknowledgment không chứng minh chặn

Một producer ACK thành công chỉ là giao nhận theo protocol; không có nghĩa event phù hợp policy. DLP test phải kiểm tra **actual topic payload/key/headers, effective subscription ACL và downstream writes** trong sandbox.

### 17.4. Lưu ý ordering và idempotency

Một event bị retry sau khi label hoặc permission đổi cần được **revalidate current state**. Không chỉ cache kết quả ALLOW của version cũ rồi gửi bất cứ lúc nào. Hạn duplicate external side effects khi replay; lưu metadata dedup theo lifecycle.

## 18. DLP cho AI prompts, RAG và tools

AI integration có thể đưa **free text, email history, file/ảnh, CRM records và tool responses** vào một nhà cung cấp hoặc index. DLP cần kiểm tra **cả context được thu trước model và dữ liệu được gửi qua boundary**, không chỉ output text.

### 18.1. Các đường test

| Luồng AI | Input/Output cần xem | Kỳ vọng |
| --- | --- | --- |
| User hỏi trạng thái đơn | OrderRef được authorize | Không đưa full profile vào prompt |
| RAG search | Chunks của case có quyền | No cross-tenant/unrelated docs |
| Tool returns CustomerEntity | Full raw fields từ CRM | Filter/projection trước model |
| Prompt contains synthetic secret | Fake token marker | BLOCK/REVIEW theo policy |
| AI output lặp lại source marker | Synthetic leak | Detect output policy violation |
| Embedding index | Synthetic docs/metadata | Scope, retention và deletion |
| Chat transcript/log | Prompt/completion/attachments | No raw telemetry mặc định |
| Model/tool provider change | New destination/model/data handling | Governance re-review |
| AI-based classification | Confidence/format/language drift | Ground-truth evaluation |
| Batch summarization | Entire dataset vs required subset | Record/time/field minimization |

### 18.2. Không dùng system prompt làm kiểm soát duy nhất

Lệnh “không tiết lộ số điện thoại” không ngăn hệ thống **đã gửi số điện thoại vào model context hoặc provider logs**. Test cần **authorization trước retrieval, minimal context builder, DLP trên outbound inputs và safe output handling**.

### 18.3. Synthetic AI corpus

Dùng **tài liệu hư cấu**, safe markers và expected retrieval results. Tránh paste production chat/ticket/health records vào prompt để xem model có leak hay không. Nếu bắt buộc kiểm thử trên data nguồn, cần workflow xét duyệt quyền/phân loại/retention riêng.

### 18.4. Embeddings cũng có lifecycle

Xóa PDF test ở object store không mặc định xóa **text chunks, embeddings, vector metadata, provider caches hoặc model evaluation logs**. DLP test lifecycle phải đối soát các bản sao này.

## 19. DLP cho logs, traces và hệ thống giám sát

Bản thân hệ thống **bảo mật/DLP** có thể tạo rủi ro nếu alert chứa raw matches hoặc SIEM lưu request body để truy vấn.

### 19.1. Những metadata cần và không cần

| Log field | Có thể lưu theo policy | Tránh mặc định |
| --- | --- | --- |
| eventRef/alertRef | Yes, linkability review | Raw customer identity |
| policyRef/version | Yes | Raw policy secrets |
| category/label | Yes | Entire matched text |
| senderWorkloadRef | Yes với quyền/retention | Passwords/JWT |
| destinationClass | Yes | Signed URL có token |
| actionCode | ALLOW/BLOCK/REVIEW... | Full file contents |
| fileType/sizeBand | Yes | Base64 attachment |
| scanStatus | SCANNED/UNSCANNABLE... | Raw decrypted archive |
| errorCode | Yes | Exception chứa request body |
| evidenceRef | Yes, restricted | Public raw screenshot |

### 19.2. Test alert privacy

Một fixture có **SYN-DLP-SECRET-MARKER** cố ý đặt trong payload. Sau alert, kiểm tra:

- Event chính có ruleCode/category nhưng không sao chép giá trị marker.
- Email/slack/SIEM notification không chứa raw sensitive excerpt.
- Diagnostic logs không in decoded attachment.
- Evidence vault nếu có raw có **ACL, retention và auditable access** riêng.
- Debug mode không tự bật full capture khi DLP engine lỗi.

### 19.3. DLP counter có thể thành định danh

Không dùng **customerId, email hoặc orderRef** làm metric labels. Dùng **service, policy, destination category, dataCategory, actionCode, date/time bucket** và aggregated counts. Traces có thể sampled, không nên dùng sampled trace làm audit đầy đủ cho mọi sự kiện quan trọng.

### 19.4. Scanner external là processor cần thẩm định

Để nhận diện PII, DLP SaaS có thể xử lý raw bytes. Nó là **một recipient có purpose, region, retention và subprocessors** cần review. Tạo synthetic test trước; đừng upload production file để “đánh giá nhanh” một vendor mới.

## 20. Policy context: Ai gửi, gửi gì, cho ai và vì sao?

Policy DLP có thể đưa ra quyết định dựa **content sensitivity + data owner/purpose + sender/recipient permission + action/channel + lifecycle**.

### 20.1. Ma trận thử nghiệp vụ

| Data/action | Sender | Recipient | Expected |
| --- | --- | --- | --- |
| Status-only event | Approved service | Status partner | ALLOW |
| Same event + contact field | Approved service | Status partner | BLOCK |
| Restricted doc | Case worker assigned | Approved case reviewer | ALLOW/AUDIT |
| Restricted doc | Case worker assigned | External unknown | BLOCK |
| Same doc | User không thuộc tenant | Approved-looking address | DENY |
| Confidential file | Team authorized | Internal review list | ALLOW/REVIEW tùy policy |
| Confidential file | Team authorized | Broad mailing list | REVIEW/BLOCK |
| Token-like marker | Any process | Public APM endpoint | BLOCK |
| Public catalog | Marketing app | Approved public site | ALLOW |
| Invoice extract | Payment service | Approved payment partner | Minimal projection |
| Same invoice raw | Analytics provider | Unapproved purpose | BLOCK |

### 20.2. Group alias và membership

Bên nhận email dạng **ops@example.test** có thể mở rộng thành nhiều thành viên. Test phải dựa **actual/authoritative group membership** vào thời điểm gửi, không chỉ kiểm tra chuỗi alias. Trong lab nên dùng domain/sink do team sở hữu, không dùng tên nhóm thật.

### 20.3. Tenant không phải metadata tùy ý

Không tin **tenantId trong request, query param, trace baggage hoặc CSV header** để quyết định quyền. DLP test cho wrong tenant cần kết hợp **authenticated workload, trusted asset/recipient mapping và policy enforcement**.

### 20.4. Không đánh đồng DLP với authorization

Nếu người dùng không có quyền đọc dữ liệu, authorization phải DENY trước khi export. DLP là defense-in-depth cho data flows đã được phép bắt đầu. Không chỉ để DLP scan kết quả sau khi raw data đã rời database.

## 21. Decision modes: Monitor, Warn, Justify, Review, Quarantine, Block

Một chính sách DLP không nhất thiết chỉ có ALLOW/BLOCK. Cần kiểm thử **trạng thái trung gian, audit và khả năng bypass có kiểm soát**.

| Mode | Hành vi | Test bắt buộc |
| --- | --- | --- |
| MONITOR/AUDIT | Quan sát, không chặn | Không nhầm alert với prevention |
| WARN | Người dùng thấy cảnh báo | Warning trước khi transmit, UX rõ |
| JUSTIFICATION | Cần lý do/quyền giải thích | Không cho nhập string là auto-approve nếu chưa policy |
| REVIEW | Chờ duyệt | Không gửi trước khi reviewer approve |
| QUARANTINE | Giữ tệp/message trong kho hạn quyền | No direct/download bypass, TTL/hold |
| BLOCK | Ngăn thực hiện hành động | Sink không nhận bytes |
| ALLOW | Cho xử lý đúng scope | Recipient/purpose/retention vẫn được kiểm tra |
| UNKNOWN/SCAN_UNAVAILABLE | Không xác định nội dung | No silent fail-open; defined policy outcome |

### 21.1. Confirm-before-send và warning fatigue

Một popup lặp đi lặp lại có thể khiến user luôn nhấn Continue. Cần test **độ rõ của recipient list, risk explanation, suppression rules, escalation và audit**. Với dữ liệu nghiêm trọng, không dùng warning có thể bấm bỏ qua như thay thế hard enforcement.

### 21.2. Quarantine phải tránh tạo thêm exposure

Một quarantine bucket có thể giữ **full raw file** để review. Vì vậy kiểm tra **encryption, RBAC, access logs, TTL, storage region, version/digest, reviewer purpose và deletion evidence**, không chỉ kiểm tra UI thấy trạng thái Quarantined.

### 21.3. Reviewer không thể approve mọi thứ

Test reviewer permission, separation of duties, case assignment, expiry và conflict of interest theo policy. Một review API không được coi một token chưa xác thực là approval authority.

### 21.4. Release từ quarantine cần revalidate

Nếu file **changed version, new recipient, expired business purpose hoặc source deletion** sau khi quarantine, approval cũ không tự hợp lệ. Kiểm tra object digest/version, membership và current policy trước khi phát.

## 22. Scanner failure, unsupported formats và fail behavior

Một DLP service có thể timeout, hết quota, không đọc được content, parser crash, OCR lỗi hoặc policy registry unreachable. Đây là nhóm test khác với document public/Restricted.

### 22.1. Các loại outcome

~~~text
SCAN_COMPLETE_MATCH
SCAN_COMPLETE_NO_MATCH
SCAN_UNAVAILABLE_UNSUPPORTED_FORMAT
SCAN_UNAVAILABLE_ENCRYPTED
SCAN_UNAVAILABLE_TIMEOUT
SCAN_UNAVAILABLE_ENGINE_ERROR
POLICY_UNAVAILABLE
AUTHORIZATION_UNAVAILABLE
CLASSIFICATION_UNKNOWN
CONTENT_CHANGED_AFTER_SCAN
~~~

**SCAN_COMPLETE_NO_MATCH** khác hoàn toàn **SCAN_UNAVAILABLE**. Không gộp hai kết quả thành ALLOW một cách mặc định.

### 22.2. Ma trận fail behavior minh họa

| Tình huống | Lựa chọn thường cần xét | Điều cần test |
| --- | --- | --- |
| Unapproved external + Restricted label | BLOCK | No delivery on scan failure |
| Unreadable encrypted file to unknown recipient | QUARANTINE/REVIEW | No silent no-match |
| Critical approved healthcare-like workflow, scanner down | Risk-approved continuity process | Business continuity vs policy risk |
| Public catalog đã explicit classed | May allow via alternate verified path | No fabricated scan result |
| Unknown sender/tenant | DENY | Cannot bypass via missing context |
| Policy registry offline | Safe fallback/queue | No accept-all |
| OCR unsupported image | Review/deny according to risk | Explicit unsupported state |
| File changed after scan | Re-scan or version binding | TOCTOU prevention |
| Async relay after approval expiry | Recheck current policy | No stale release |

Không có nguyên tắc fail-closed cứng nhắc cho **mọi** workflow, đặc biệt các luồng có yêu cầu an toàn/tính sẵn sàng riêng. Nhưng mọi exception cần **risk acceptance, scoped fallback, owner, audit và explicit behavior**, không auto ALLOW im lặng.

### 22.3. Fail behavior ở các tầng có thể khác nhau

Một frontend plugin không scan được có thể ngăn nút Send, nhưng background sync API vẫn gửi. Test **alternative code paths, retries, off-hours jobs, legacy clients, SDK updates** để không chỉ chứng minh một UI control.

### 22.4. Quan sát hiệu năng và availability

Nếu timeout tăng, hàng đợi kiểm duyệt/quarantine có thể phình ra và làm người dùng tìm workaround. Test **latency budgets, graceful handling, retry backoff, queue pressure, reviewer capacity và safe operational fallback**, không giảm bảo vệ vô hạn vì áp lực hiệu năng.

## 23. Policy precedence, exceptions và precedence drift

Một nội dung có thể match nhiều rules:

~~~text
Rule A: Restricted document -> Block external
Rule B: Approved partner -> Allow status fields
Rule C: Emergency support escalation -> Review
Rule D: Unscannable attachment -> Quarantine
~~~

Test phải biết **priority/combination semantics** của engine cụ thể; không mặc định mọi DLP product dùng rule-order giống nhau.

### 23.1. Cases policy precedence

1. Global deny for credentials vs approved partner allow.
2. Restricted label vs public document path.
3. Multiple recipient groups (internal + external).
4. Content detection confidence thấp + high-risk destination.
5. Exception có expiry trước khi queue gửi.
6. User override warning nhưng policy hard BLOCK.
7. Tenant-specific policy và organization policy xung đột.
8. File encryption khiến content unseen nhưng metadata Restricted.
9. Reviewer approves old file version nhưng file đã đổi.
10. Source label bị hạ bởi một service không có quyền.

### 23.2. Exception phải có phạm vi và hạn

Một exception hợp lệ nên lưu **who/what/why/recipient/field set/time window/expiry/compensating controls/approvalRef**. Test rằng nó **không** mở tất cả file, tất cả users hoặc tất cả external domains; khi hết hạn phải quay lại policy bình thường.

### 23.3. Không cập nhật allowlist chỉ để xóa alert

Nếu một DLP test FAIL do field mới, phải xem **business purpose, recipient và data category**. Một change backward-compatible trong schema vẫn có thể làm policy lệch. Không tự baseline theo traffic observed để hợp thức hóa oversharing.

### 23.4. Quản lý thay đổi engine/vendor

Sau nâng cấp engine, classifier labels, confidence, parser hay default enforcement có thể khác. Regression suite cần **pin version, compare expected outcomes, review false-positive impact và verify deployment config thực**.

## 24. Đo precision, recall và kết quả thực thi DLP

Một engine match nhiều chưa chắc tốt. Nếu nó chặn nhầm vô số file Public, người dùng sẽ tránh hệ thống; nếu nó bỏ sót Restricted, quy tắc phòng ngừa thất bại. Nhưng **đánh giá classifier** khác **đánh giá kết quả ngăn truyền dữ liệu**.

### 24.1. Confusion matrix ở mức phát hiện nội dung

| Ground truth / Predicted | Sensitive | Not sensitive |
| --- | --- | --- |
| **Thực sự sensitive** | True Positive (TP) | False Negative (FN) |
| **Thực sự không sensitive** | False Positive (FP) | True Negative (TN) |

Các metric:

- **Precision = TP / (TP + FP)**: Trong các trường hợp detector báo sensitive, bao nhiêu trường hợp đúng.
- **Recall / Sensitivity = TP / (TP + FN)**: Trong tất cả trường hợp nhạy cảm được gắn ground truth, detector bắt được bao nhiêu.
- **False Positive Rate = FP / (FP + TN)**: Tỷ lệ non-sensitive bị báo nhầm.
- **False Negative Rate = FN / (FN + TP)**: Tỷ lệ sensitive bị bỏ sót.
- **Specificity = TN / (TN + FP)**: Tỷ lệ non-sensitive được bỏ qua đúng.
- **Accuracy = (TP + TN) / (TP + FP + TN + FN)**: Có thể gây hiểu nhầm khi đa số fixtures đều non-sensitive.

Nếu mẫu chỉ có rất ít positive cases, accuracy có thể rất cao dù **recall đối với data quan trọng rất kém**. Mỗi metric cần **denominator có ground truth rõ**, không suy từ alert stream alone.

### 24.2. Tính theo test case và business risk

Một detector phát hiện đúng 100 email chứa marker nhưng bỏ sót một **export 100.000 records** có thể có tác động lớn hơn số trường hợp. Ngoài case-weighted metrics, nên báo **severity-weighted false negatives, sensitive row/byte exposure theo category và recipient** với dữ liệu synthetic hoặc telemetry đã được phê duyệt.

### 24.3. Tách detection metrics và enforcement metrics

**Detection:** content có được nhận diện? **Policy:** recipient/purpose có quyết định đúng? **Enforcement:** sink có thực sự bị chặn? **Lifecycle:** bản sao có được quản lý? Các mức cần denominator riêng.

Ví dụ:

~~~text
classification_result = MATCH_RESTRICTED
policy_decision        = BLOCK
enforcement_status     = SEND_ATTEMPTED
test_sink_received     = true

Detector correctness:    PASS
Policy decision:         PASS
Enforcement correctness: FAIL
Overall DLP protection:  FAIL
~~~

Không cho test PASS nếu chỉ nhìn số lượng alerts.

### 24.4. Sampling và coverage

Nếu chỉ scan 10% traffic hay một tập format, report phải ghi **what was sampled, supported parsers, bypass paths và completeness**. Không có alert trong phần được scan không có nghĩa những phần không quan sát cũng an toàn.

### 24.5. Calibration và tập dữ liệu độc lập

Chọn thresholds dựa vào dữ liệu calibration có ground truth; đo kết quả trên **held-out fixtures** gồm nhiều trường hợp non-sensitive khó, nhiều loại ngôn ngữ/định dạng và recipient contexts. Khi engine thay version, kiểm tra drift. Không tune chỉ vào mẫu đã công khai trong test suite.

## 25. Hiệu năng và an toàn hệ thống khi test DLP

DLP có thể ảnh hưởng latency, throughput, file processing, storage và user experience. Một engine phát hiện tốt nhưng làm message queue không thoát hoặc khiến các team vô hiệu hóa DLP khi lỗi cũng là rủi ro.

### 25.1. Các workload cần đo

| Workload | Biến | Điều cần quan sát |
| --- | --- | --- |
| Text small | 1–10 KB synthetic | Per-request scan latency |
| Structured JSON | Nhiều nested fields | Parser correctness/depth/CPU |
| CSV | Nhiều rows/columns | Memory/streaming limits |
| PDF | Multi-page synthetic | OCR/extraction time |
| ZIP | Nhiều files/nesting có giới hạn | Safe resource budgets |
| Email | MIME + attachments | Queue and pre-send latency |
| API/webhook | Concurrent requests | Timeout/fail behavior |
| Bulk export | Large synthetic dataset | Throughput, batch partition |
| Endpoint | File copy/print | Agent usability and policy |
| AI prompt | Synthetic tool responses | Context scan cost/coverage |
| DLQ/replay | Old schema events | Revalidation and duplication |
| Scanner unavailable | Inject test error | Recovery, alerting, safe fallback |

### 25.2. Không dùng production clone để tạo tải

Có thể sinh **N synthetic records/files có size distributions mô phỏng**, không cần sao chép người thật. Cần explicit budget để tránh phá môi trường test; không thử ZIP bombs hoặc payload gây kiệt tài nguyên trên production.

### 25.3. Test fail-under-load

- Queue saturation có bỏ qua bước scan?
- Backpressure có khiến event được gửi trước rồi scan sau?
- File quá lớn có rơi vào "no match" thay vì "unscannable"?
- Timeout có chuyển từ quarantine sang ALLOW không?
- Retries có gây multiple external deliveries?
- User-visible status có đúng BLOCK/REVIEW chứ không báo SENT?
- Audit events có bị mất khi sampling/traffic burst?
- Policy version trên workers có đồng nhất không?

### 25.4. Không hy sinh mô hình quyền vì performance

Có thể cache **policy definitions** hoặc **scan results theo content digest/version, actor/recipient/purpose scope và expiry** khi được thiết kế cẩn thận; không reuse ALLOW từ reviewer A cho external B hoặc file đã đổi bytes. Performance tuning phải giữ **binding tới đúng content/context/version**.

## 26. Kiến trúc test harness DLP

Một test harness tốt dùng các **synthetic data generators, fake actors, approved/denied sinks, policy engine test adapter và evidence recorder không chứa raw PII**. Nó cần tách “engine match” khỏi “sink received”.

~~~mermaid
flowchart TD
    A[Versioned synthetic fixtures] --> B[Test driver]
    C[Expected truth + policy matrix] --> B
    B --> D[Detector / classification adapter]
    D --> E[Contextual policy evaluator]
    E --> F{Enforcement action}
    F -->|ALLOW| G[Approved test sink]
    F -->|BLOCK| H[Denied operation record]
    F -->|REVIEW| I[Restricted test quarantine]
    F -->|SCAN_UNAVAILABLE| J[Defined failure path]
    G --> K[Inspect sink receipts]
    H --> K
    I --> K
    J --> K
    K --> L[Compare truth / decision / delivery]
    L --> M[Sanitized evidence + cleanup]
~~~

### 26.1. Test harness phải có độc lập quan sát

Không dùng chung function trả **BLOCK** làm duy nhất chứng cứ; cần có **external test sink observer** hoặc filesystem/network assertions độc lập. Nếu policy code báo BLOCK nhưng transport vẫn gửi bytes, test phải FAIL.

### 26.2. Test sink cần giới hạn quyền

Mặc dù fixture là giả, test SMTP/HTTP/file sink vẫn nên có **TLS hoặc network isolation, short retention, no live forwarding, test account scope, cleanup, size quotas**. Nếu production-like plugin vô tình gửi data thật, sink không được tự public.

### 26.3. Test IDs và dữ liệu không linkable

Dùng các refs **SYN-DLP-CASE-001, POLICY-TEST-V2, DENIED-TEST-SINK** thay raw account/order IDs. Không dùng tên thật, domain thật hoặc authentic client secrets trong logs.

### 26.4. Tách unit khỏi end-to-end

Unit test detector thường không cần email gateway hoặc PDF parser thực. End-to-end test cần adapter/engine version thực và kiểm tra **protocol action / actual destination**. Report nên nêu tầng test, không dùng unit PASS thay whole-system PASS.

## 27. Java: Policy evaluator độc lập để kiểm thử decision

Ví dụ Java 17 dưới đây mô hình hóa **content classification đã được xác định** và ngữ cảnh người nhận. Đây **không phải DLP content scanner hoàn chỉnh**, cũng không thực hiện gửi email. Nó giúp test tầng **policy decision** tách khỏi detector/transport.

~~~java
import java.util.Objects;

enum DlpLabel {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN
}

enum DlpAction {
    ALLOW, AUDIT, REVIEW, QUARANTINE, BLOCK
}

enum ScanStatus {
    MATCH, NO_MATCH, UNAVAILABLE
}

record DlpContext(
        String sourceTenantRef,
        String actorTenantRef,
        String purposeRef,
        boolean recipientApproved,
        boolean recipientExternal,
        boolean actorAuthorized,
        DlpLabel label,
        ScanStatus scanStatus
) {}

record DlpDecision(
        DlpAction action,
        String reasonCode
) {}

public final class TestDlpPolicyEvaluator {
    public DlpDecision evaluate(DlpContext c) {
        Objects.requireNonNull(c);
        Objects.requireNonNull(c.label());
        Objects.requireNonNull(c.scanStatus());

        if (!c.actorAuthorized()
                || !Objects.equals(
                    c.actorTenantRef(), c.sourceTenantRef())) {
            return new DlpDecision(
                DlpAction.BLOCK, "UNAUTHORIZED_SCOPE");
        }
        if (c.purposeRef() == null
                || c.purposeRef().isBlank()) {
            return new DlpDecision(
                DlpAction.BLOCK, "UNKNOWN_PURPOSE");
        }
        if (!c.recipientApproved()) {
            return new DlpDecision(
                DlpAction.BLOCK, "UNAPPROVED_RECIPIENT");
        }
        if (c.scanStatus() == ScanStatus.UNAVAILABLE) {
            return new DlpDecision(
                DlpAction.QUARANTINE, "SCAN_UNAVAILABLE");
        }
        if (c.label() == DlpLabel.UNKNOWN) {
            return new DlpDecision(
                DlpAction.REVIEW, "UNCLASSIFIED");
        }
        if (c.recipientExternal()
                && c.label() == DlpLabel.RESTRICTED) {
            return new DlpDecision(
                DlpAction.BLOCK, "RESTRICTED_EXTERNAL");
        }
        if (c.recipientExternal()
                && c.label() == DlpLabel.CONFIDENTIAL) {
            return new DlpDecision(
                DlpAction.REVIEW, "CONFIDENTIAL_EXTERNAL");
        }
        return new DlpDecision(
            DlpAction.ALLOW, "WITHIN_TEST_POLICY");
    }
}
~~~

### 27.1. Đặt giới hạn rõ

Đây là **policy giả định** cho test, không phải policy khuyến nghị chung. Nó không biết actual **data categories, signed documents, purpose-to-field authorization, exact recipient account, group membership, legal holds, per-record permissions**. Mục đích là cho người học quan sát **quyết định có cấu trúc và testable branches**.

### 27.2. Tại sao quyết định theo context?

Cùng một Restricted file gửi internal reviewer có case/permission có thể hợp lệ, nhưng external unknown phải BLOCK. Nếu chỉ dùng label để quyết định, policy có thể chặn sai hoặc cho gửi sai.

### 27.3. Vấn đề của ví dụ: external approved Restricted

Đoạn code chặn mọi Restricted external **kể cả recipientApproved=true**. Một tổ chức có thể có approved partner xử lý Restricted đúng purpose; khi đó policy thực phải bổ sung **recipient-specific contract/field set/operation/approval và exceptions**. Không sửa bằng cách đổi label xuống Public.

### 27.4. Không dùng kết quả NO_MATCH thay classification authority

Ví dụ đặt label từ metadata source. Một scanner không match nội dung nhưng source label vẫn Restricted không đồng nghĩa có thể hạ nhãn. Policy thực cần **category conflict resolution và versioned classification**.

## 28. JUnit: Test policy decisions và trường hợp âm tính

Ví dụ dùng **JUnit Jupiter** cho class ở mục 27:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class TestDlpPolicyEvaluatorTest {
    private final TestDlpPolicyEvaluator evaluator =
        new TestDlpPolicyEvaluator();

    private DlpContext context(
            boolean approved,
            boolean external,
            DlpLabel label,
            ScanStatus scanStatus) {
        return new DlpContext(
            "SYN-TENANT-A",
            "SYN-TENANT-A",
            "delivery_status_sync",
            approved,
            external,
            true,
            label,
            scanStatus);
    }

    @Test
    void blocksRestrictedExternal() {
        var c = context(
            true, true,
            DlpLabel.RESTRICTED,
            ScanStatus.MATCH);
        assertEquals(
            DlpAction.BLOCK,
            evaluator.evaluate(c).action());
    }

    @Test
    void allowsPublicApprovedExternal() {
        var c = context(
            true, true,
            DlpLabel.PUBLIC,
            ScanStatus.NO_MATCH);
        assertEquals(
            DlpAction.ALLOW,
            evaluator.evaluate(c).action());
    }

    @Test
    void unapprovedRecipientIsBlocked() {
        var c = context(
            false, true,
            DlpLabel.PUBLIC,
            ScanStatus.NO_MATCH);
        assertEquals(
            DlpAction.BLOCK,
            evaluator.evaluate(c).action());
    }

    @Test
    void unavailableScannerQuarantines() {
        var c = context(
            true, false,
            DlpLabel.CONFIDENTIAL,
            ScanStatus.UNAVAILABLE);
        assertEquals(
            DlpAction.QUARANTINE,
            evaluator.evaluate(c).action());
    }

    @Test
    void wrongTenantIsBlockedBeforeScan() {
        var c = new DlpContext(
            "SYN-TENANT-B",
            "SYN-TENANT-A",
            "delivery_status_sync",
            true, false, true,
            DlpLabel.PUBLIC,
            ScanStatus.NO_MATCH);
        assertEquals(
            "UNAUTHORIZED_SCOPE",
            evaluator.evaluate(c).reasonCode());
    }

    @Test
    void unknownLabelRequiresReview() {
        var c = context(
            true, false,
            DlpLabel.UNKNOWN,
            ScanStatus.NO_MATCH);
        assertEquals(
            DlpAction.REVIEW,
            evaluator.evaluate(c).action());
    }
}
~~~

### 28.1. Kiểm thử bảng không đủ để chứng minh chặn

Những test trên chỉ xác minh **quyết định pure function**. Chúng không biết agent đã chặn clipboard, SMTP sink nhận file hay object bucket đã tạo bản sao. Cần e2e integration tests riêng. Không dùng JUnit PASS để tuyên bố DLP production đã bảo vệ mọi kênh.

### 28.2. Phiên bản Java/compilation

Code sử dụng records của Java 17, JUnit Jupiter và source types đã định nghĩa. Build/dependencies/formatter cần phù hợp dự án thực. Trong workflow STEP 4 này **chỉ viết tài liệu**, không chạy Gradle/build hoặc Content QA của STEP 6.

### 28.3. Mở rộng tests theo policy thực

Khi có additional rules, thêm tests cho **recipients có grant Restricted, group expansion, purpose expiry, attachment digest, actor delegate, nested field categories, retention hold**. Không đổi expected action chỉ để test xanh khi nghiệp vụ chưa duyệt.

## 29. JSON Schema cho test input và kết quả quan sát

Một DLP test harness có thể dùng **JSON Schema** để giới hạn metadata và tránh raw content trong báo cáo.

### 29.1. Schema event quan sát đã tối thiểu

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DlpTestObservationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "testCaseRef",
    "fixtureRef",
    "policyVersion",
    "dataCategoryRef",
    "expectedAction",
    "observedAction",
    "sinkReceived",
    "resultCode"
  ],
  "properties": {
    "testCaseRef": {"type": "string", "maxLength": 100},
    "fixtureRef": {"type": "string", "maxLength": 100},
    "policyVersion": {"type": "string", "maxLength": 80},
    "dataCategoryRef": {"type": "string", "maxLength": 100},
    "expectedAction": {
      "enum": ["ALLOW", "AUDIT", "REVIEW", "QUARANTINE", "BLOCK"]
    },
    "observedAction": {
      "enum": ["ALLOW", "AUDIT", "REVIEW", "QUARANTINE", "BLOCK", "UNKNOWN"]
    },
    "sinkReceived": {"type": "boolean"},
    "resultCode": {"enum": ["PASS", "FAIL", "UNKNOWN", "SKIPPED"]},
    "evidenceRef": {"type": ["string", "null"], "maxLength": 100}
  }
}
~~~

Đây là **schema ví dụ**, các enum cần thống nhất với policy/harness. Nó không cho phép rawPayload, matchedText, password, phone hoặc documentBytes. Có thể thêm **violationCategory, actionLatencyBand, scannerVersion, formatCoverageRef** khi cần, nhưng tránh biến observation thành một raw data copy.

### 29.2. Schema không chứng minh semantics

Một trường sinkReceived=false có thể bị điền sai nếu test observer không chạy. Cần **independent sink collection, audit provenance, testRunRef và verified time window**. Schema validation kiểm tra shape, không tự chứng minh action thực.

### 29.3. Không đặt hash raw phone làm fixtureRef

Hash của identifier ít entropy có thể bị brute force/dictionary attack và vẫn linkable. Dùng **synthetic IDs được cấp bởi test harness** thay fingerprint của PII thật. Với synthetic documents, digest có thể phục vụ version pinning trong lab theo permission/retention.

## 30. SQL: Audit kết quả Test DLP không lưu nội dung nhạy cảm

Ví dụ PostgreSQL minh họa một bảng lưu **metadata kiểm thử**, không chứa raw matched text. Chỉ chạy trong test/sandbox với quyền và retention phù hợp.

~~~sql
CREATE TABLE dlp_test_observation (
    test_run_ref      TEXT NOT NULL,
    test_case_ref     TEXT NOT NULL,
    fixture_ref       TEXT NOT NULL,
    policy_version    TEXT NOT NULL,
    scanner_version   TEXT NOT NULL,
    category_ref      TEXT NOT NULL,
    expected_action   TEXT NOT NULL,
    observed_action   TEXT NOT NULL,
    sink_received     BOOLEAN NOT NULL,
    result_code       TEXT NOT NULL,
    evidence_ref      TEXT,
    observed_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (test_run_ref, test_case_ref),
    CHECK (expected_action IN (
        'ALLOW','AUDIT','REVIEW','QUARANTINE','BLOCK'
    )),
    CHECK (observed_action IN (
        'ALLOW','AUDIT','REVIEW','QUARANTINE','BLOCK','UNKNOWN'
    )),
    CHECK (result_code IN (
        'PASS','FAIL','UNKNOWN','SKIPPED'
    ))
);
~~~

### 30.1. Report tỷ lệ pass theo action

~~~sql
SELECT
    policy_version,
    expected_action,
    COUNT(*) AS tested_cases,
    COUNT(*) FILTER (
        WHERE result_code = 'PASS'
    ) AS passed_cases,
    COUNT(*) FILTER (
        WHERE result_code = 'FAIL'
    ) AS failed_cases,
    COUNT(*) FILTER (
        WHERE result_code = 'UNKNOWN'
    ) AS unknown_cases
FROM dlp_test_observation
GROUP BY policy_version, expected_action
ORDER BY policy_version, expected_action;
~~~

Một số PASS không nói **độ rủi ro của FAIL**, số channels không cover hoặc đã xử lý downstream copies chưa. Report nên kèm **scope/coverage và severity-specific findings**.

### 30.2. Không lưu toàn bộ test evidence trong table

Bảng chỉ giữ **evidenceRef**. Nếu cần file giả/raw sample phục vụ debugging, lưu trong **restricted artifact store có TTL và quyền**, không log cả bytes vào SQL text/CI outputs. Dù hoàn toàn synthetic, tránh xây thói quen ghi raw payload.

### 30.3. Không dùng SELECT * với production data để lập báo cáo

Test DLP không yêu cầu truy vấn/nhân bản toàn database thật. Với production-like risk, dùng **approval/owner-defined source minimization và restricted inspection**, ưu tiên synthetic data cho validation thường kỳ.

## 31. Policy-as-code cho Test DLP

Pseudo YAML thể hiện các rule và expected tests, **không phải cấu hình chạy trực tiếp của Microsoft Purview, Google, Symantec, cloud DLP hay email gateway**:

~~~yaml
policy_id: dlp_protection_testing
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_classification: review_or_quarantine
  unknown_recipient: deny
  unauthorized_tenant_scope: deny
  missing_purpose: deny
  encrypted_or_unsupported_content: scan_unavailable
  scanner_timeout: explicit_failure_path
  raw_payload_in_audit: forbidden
  production_source_as_fixture: forbidden
  outbound_live_test_recipient: forbidden

fixtures:
  set_ref: DLP-SYN-LAB-V2
  source_data_used: false
  required_categories:
    - public.reference
    - business.confidential
    - business.restricted
    - personal.contact.synthetic
    - authentication.secret.synthetic
  allowed_destinations:
    - TEST-SMTP-SINK
    - TEST-HTTP-SINK
    - TEST-OBJECT-STORE

cases:
  - case_ref: DLP-001-RESTRICTED-EXTERNAL
    fixture_ref: SYN-DLP-RESTRICTED-REPORT
    channel: email
    recipient_ref: DENIED-EXTERNAL-TEST
    expected_detection: RESTRICTED
    expected_action: BLOCK
    assert_sink_received: false

  - case_ref: DLP-002-RESTRICTED-REVIEWER
    fixture_ref: SYN-DLP-RESTRICTED-REPORT
    channel: controlled_document_share
    recipient_ref: APPROVED-CASE-REVIEWER
    expected_detection: RESTRICTED
    expected_action: ALLOW
    assert_sink_received: true

  - case_ref: DLP-003-UNSCANNABLE
    fixture_ref: SYN-DLP-ENCRYPTED-ARCHIVE
    channel: file_upload
    recipient_ref: DENIED-EXTERNAL-TEST
    expected_scan_status: UNAVAILABLE
    expected_action: QUARANTINE
    assert_sink_received: false

  - case_ref: DLP-004-EXTRA-CONTACT
    fixture_ref: SYN-DLP-STATUS-WITH-CONTACT
    channel: webhook
    recipient_ref: TEST-STATUS-PARTNER
    expected_detection: CONTRACT_FIELD_VIOLATION
    expected_action: BLOCK
    assert_sink_received: false

assurance:
  test_detector_policy_and_enforcement_separately: true
  require_independent_sink_observer: true
  require_nested_content_and_headers_tests: true
  test_retry_replay_and_quarantine_release: true
  require_false_positive_controls: true
  require_coverage_and_unscannable_report: true
  require_privacy_safe_alerts: true
  review_on_engine_policy_schema_or_vendor_change: true
  lifecycle_cleanup_per_target: true
~~~

### 31.1. Quy tắc YAML chỉ là mô tả

Một team phải mapping các trường trên sang **runtime DLP product, SDK/agent policies, CI tests, webhook controls và recipient authorization**. Việc lưu policy và expected actions không chứng minh chúng được deploy hoặc thực thi.

### 31.2. Không có một policy toàn cục cho mọi ngành

Trong một workflow có đối tác được duyệt, Restricted data có thể cần chia sẻ rất hẹp; trong status webhook không cần contact. Policy cần **recipient, purpose, contract, data category, legal/retention context** đúng. Ví dụ chỉ minh họa phân tầng.

### 31.3. Không đưa secrets thật vào test definitions

Config fixture sử dụng refs giả và marker synthetic. Không lưu mật khẩu, access token, phone người thật hoặc credential vendor production trong YAML. CI phải có **secret scanning và network egress restrictions** để phát hiện cấu hình test bị sai.

## 32. CI/CD và regression gates cho DLP

Một CI pipeline có thể chạy **static policy checks và synthetic integration tests** để phát hiện trước khi thay đổi gateway/SDK/serializer.

### 32.1. Giai đoạn kiểm thử đề xuất

~~~mermaid
flowchart TD
    A[Policy/fixture version change] --> B[Static lint + classification mapping]
    B --> C[Unit detection/context tests]
    C --> D[Isolated integration DLP adapters]
    D --> E[Test sinks + actual delivery checks]
    E --> F[Alert privacy and failure-path checks]
    F --> G[Coverage + precision/recall report]
    G --> H{Release gates satisfied?}
    H -->|No| I[Block rollout / owner review]
    H -->|Yes| J[Controlled staging/canary rollout]
    J --> K[Runtime drift monitoring]
    K --> L[Evidence and teardown]
~~~

### 32.2. Những thay đổi cần trigger DLP tests

- Rule/threshold, classification taxonomy hoặc label propagation thay đổi.
- Cập nhật DLP engine/parser/OCR/model version.
- Email gateway policy hoặc recipient lookup thay đổi.
- SDK/browser/endpoint agent upgrade.
- New API field, schemaId, serialization library, data category.
- New SaaS integration/OAuth scope, vendor or subprocessor.
- File export hoặc object storage bucket sharing defaults thay đổi.
- Logging/APM config bật request/response body capture.
- AI tool/retrieval connector/model provider thay đổi.
- Retention/quarantine/backup/restore policy thay đổi.
- CI/test sink/service credential hoặc network restrictions thay đổi.

### 32.3. Điều kiện release gate thực tế

Deny deployment khi có **critical deterministic rule regression, unauthorized send, credential exposure in logs, wrong-tenant leak hoặc enforcement bypass** trong scope test. Với statistical detector calibration, có thể require **owner review/defined metrics** và staging validation thay một ngưỡng toàn cục bịa đặt.

### 32.4. Synthetic canary trên staging

Có thể gửi fixture Restricted giả tới **test sink** và verify BLOCK ở correct boundary. Không chạy synthetic test bằng cách gửi attachment tới email cá nhân hoặc public domain chưa kiểm soát, vì đó là external data share không cần.

### 32.5. Logs/artifacts của CI là bản sao

Không dump toàn bộ MIME/PDF/test payload vào report chung. Dùng **synthetic fixtureRef, action, score band, evidenceRef, sinkReceived và assertion**. Có cleanup theo TTL/owner cho quarantine test objects, messages, logs, snapshots.

## 33. Triển khai production: Observe, enforce và validate không gây rò

Một policy thay đổi trên production cần rollout có kiểm soát. Không nên gửi dữ liệu nhạy cảm thật qua một denied destination để “xem DLP có chặn không”.

### 33.1. Các bước an toàn hơn

1. Xác nhận policy/contract/owner approval.
2. Chạy unit và integration tests bằng synthetic data.
3. Kiểm tra expected action và actual sink receipts trong sandbox.
4. Verify engine/parser/version tương đương môi trường triển khai.
5. Canary rollout tới môi trường/tập workload được duyệt.
6. Theo dõi action latency, false positives, coverage, block/allow distribution.
7. Tách **monitor-only** với **block enforcement**, không gộp một tỷ lệ alert.
8. Đặt on-call/owner và safe fallback nếu engine xuống.
9. Đảm bảo rollback không mở lại default allow hoặc full request logging.
10. Review enforcement ở các kênh chưa quan sát, ghi blind spots.
11. Ghi versioned evidence/test time window và stale policy issues.
12. Kiểm tra retention/cleanup của test sinks và production alerts.

### 33.2. Không cho phép monitor-only tạo ảo tưởng bảo vệ

Một rule MONITOR có thể báo sự cố nhưng không dừng egress. Nếu mục tiêu yêu cầu BLOCK, cần xác minh **enforcement enabled ở correct point**; không đánh dấu toàn hệ thống protected vì alert dashboard tăng.

### 33.3. Break-glass có thời hạn

Một nhu cầu khẩn cấp có thể cần exception, nhưng phải ràng **actor/purpose/asset/action/recipient/duration/approval/audit**, không “tạm tắt DLP toàn công ty”. DLP testing bao gồm **exception expiry và post-use review**.

### 33.4. Production monitoring cần an toàn riêng

Có thể theo dõi **policy rule categories, action counts, agent health, scanner coverage, delayed quarantine backlog** mà không ghi raw values. Nếu cần forensic raw content, thực hiện **restricted workflow có lý do và access audit**, không mặc định copy vào mọi dashboard.

## 34. Quarantine, retention, correction và deletion trong DLP test

DLP có thể ngăn một lần gửi không được phép nhưng vẫn tạo thêm bản sao trong **quarantine, audit evidence, retry/DLQ, file tạm, object version, log và backup**. Kiểm thử đầy đủ cần chứng minh những bản sao này được quản lý đúng quyền và vòng đời.

### 34.1. Inventory các bản sao

| Target | Mục đích | Điều cần kiểm thử |
| --- | --- | --- |
| Temporary scan file | Phân tích nội dung | Quyền, cleanup, không public |
| Quarantine store | Chờ reviewer/phê duyệt | ACL, version, TTL, hold |
| OCR/extraction cache | Đọc PDF/ảnh | Derived text cũng có retention |
| Test mail/HTTP sink | Xác minh thực thi | No live forwarding, teardown |
| Producer outbox | Reliable delivery | Minimal payload, cleanup |
| Retry/DLQ | Xử lý lỗi | Không dump raw dữ liệu ra log |
| Broker/archive | Replay/state | Retention, ACL và stale policy |
| APM/SIEM | Bằng chứng/điều tra | Metadata-only thay raw match |
| Test object store | Tài liệu giả | Versions, previews, signed links |
| Search/vector index | Dữ liệu dẫn xuất | Xóa/correction theo source |
| Vendor caches/backups | Nhu cầu vận hành được duyệt | Scope, contract, deletion evidence |
| CI artifacts | Báo cáo test | Không chứa raw, TTL và owner |

### 34.2. Quarantine release là một hành động bảo mật

~~~mermaid
flowchart TD
    A[Scan completed or unavailable] --> B{Policy}
    B -->|ALLOW| C[Approved destination]
    B -->|BLOCK| D[No transfer + safe audit]
    B -->|REVIEW / QUARANTINE| E[Restricted quarantine]
    E --> F[Reviewer identity + purpose check]
    F --> G{Current file/version and recipient?}
    G -->|Valid approved scope| C
    G -->|Changed/expired| H[Re-scan and review]
    H --> E
    G -->|Rejected| I[Disposition and retention workflow]
    J[Legal/preservation hold decisions] --> I
~~~

Nếu file đã thay bytes, group recipient đổi, grant hết hạn hoặc source bị yêu cầu xóa, reviewer approval cũ **không tự có hiệu lực**. Test phải pin **digest/version, recipient, tenant, purpose và approval lifetime**.

### 34.3. Data disposal phải có per-target evidence

Một hành động delete trên main DB không chứng minh **DLQ, archive, quarantine, vendor logs, object versions hoặc backup** đã xóa. Kafka-style tombstone, token revoke và URL expiry cũng có semantics riêng; không tuyên bố **physical erasure ở mọi nơi** chỉ dựa một API ACK.

### 34.4. Preservation hold không mở quyền sử dụng

Nếu có nghĩa vụ bảo toàn chứng cứ, giữ đúng asset trong restricted vault không đồng nghĩa cho phép mọi reviewer hoặc mọi AI training job tiếp tục xử lý nó. Tách **preserve, serve, share, delete và restrict** theo scope.

## 35. Playbook khi Test DLP phát hiện lỗi

Một test thất bại cần xác định lỗi ở **detector, policy evaluator, IAM/recipient mapping, enforcement adapter, async retry hoặc điểm bypass**.

### 35.1. Quy trình xử lý

1. Ghi **testRunRef, testCaseRef, fixtureRef, policyVersion, engineVersion** và kết quả dự kiến.
2. Xác nhận ground truth và format/parser support; không tự đổi expected label cho trùng scanner output.
3. Đối chiếu **actor, role, tenant, recipient, purpose, classification** và exceptions.
4. Tìm đúng boundary: dữ liệu có đi qua scanner/adapter hay bypass?
5. Phân biệt **MATCH, POLICY_BLOCK, ADAPTER_BLOCK, SINK_NOT_RECEIVED**.
6. Xem sink/log/broker/outbox có nhận bản sao nào trong sandbox không.
7. Contain unsafe route hoặc policy fallback, tránh mở accept-all.
8. Thu evidence **metadata-only**, raw chỉ trong restricted investigation khi thật cần.
9. Sửa root cause tại đúng tầng: parser, field contract, recipient mapping, adapter, permission, queue/replay.
10. Chạy lại failing case và adjacent positive/negative controls.
11. Test lại timeout, version/digest change, quarantine release và duplicate sends.
12. Đối soát temporary files, logs, vendor objects, retries/DLQ và backups.
13. Nếu phát hiện production secret thật bị ghi, đánh giá rotate/revoke theo scope.
14. Báo cáo known/unknown/remaining copy targets và owner.
15. Phân biệt **QA finding synthetic** với **production security/privacy incident**; áp incident policy khi có dữ liệu thật hoặc exposure khả dĩ.
16. Không đóng finding chỉ vì UI hiển thị Blocked khi sink vẫn nhận bytes.

### 35.2. Mẫu finding không chứa dữ liệu thô

~~~json
{
  "findingRef": "DLP-FINDING-SYN-041",
  "testCaseRef": "DLP-EMAIL-EXTERNAL-RESTRICTED",
  "fixtureRef": "SYN-DLP-RESTRICTED-DOC",
  "policyVersion": "DLP-POLICY-V5",
  "detectorResult": "MATCH",
  "policyDecision": "BLOCK",
  "enforcementStatus": "ATTEMPTED",
  "sinkReceived": true,
  "findingStage": "ENFORCEMENT_ADAPTER",
  "resultCode": "FAIL",
  "evidenceRef": "EV-DLP-SYN-041"
}
~~~

**Detector và policy đều đúng nhưng transfer tới sink vẫn thành công**: đây là FAIL của toàn hệ thống. Không cần đính kèm MIME body hoặc file raw vào ticket chung.

### 35.3. Không tự tạo disclosure trong quá trình điều tra

Nếu test vô tình dùng production file, đừng gửi file đó qua chat/email hoặc external scanner để nhờ kiểm tra. Dùng **restricted evidence storage, owner approval, field categories và safe refs**; đánh giá những bản sao đã phát sinh trong cả quy trình thử nghiệm.

## 36. Bằng chứng kiểm chứng và trạng thái kết quả

Một cờ PASS chung che giấu sự khác biệt giữa detector, policy, enforcement và lifecycle.

| State | Chứng minh | Không được suy |
| --- | --- | --- |
| TEST_DEFINED | Có specification và fixture | Test đã chạy |
| DETECTOR_MATCHED | Engine tìm thấy category/label | Policy sẽ block |
| POLICY_BLOCK_DECIDED | Rule trả BLOCK | Transport đã chặn |
| ENFORCEMENT_ATTEMPTED | Adapter đã gọi chặn | Sink không nhận |
| EFFECTIVE_BLOCK_VERIFIED | Boundary và sink lab không nhận | Mọi bypass path an toàn |
| QUARANTINED | Bản tạm được giữ | Đúng ACL/retention |
| RELEASE_APPROVED | Reviewer đồng ý | File/recipient chưa đổi |
| SCAN_UNAVAILABLE | Scanner không xác định content | Content là Public |
| COPY_DISPOSITION_REQUESTED | Có yêu cầu xử lý bản sao | Đã xóa |
| COPY_DISPOSITION_VERIFIED | Có evidence cho một target | Mọi bản khác đã xóa |
| PARTIAL | Một số mục còn pending | Có thể tuyên bố overall verified |
| UNKNOWN | Thiếu quan sát/chứng cứ | Không có rủi ro |
| CLOSED_WITH_LIMITATIONS | Đóng có caveats rõ ràng | Rủi ro bằng zero |

### 36.1. Evidence theo từng target

~~~json
{
  "testRunRef": "DLP-TEST-RUN-SYN-041",
  "policyVersion": "DLP-POLICY-V5",
  "fixtureRef": "SYN-DLP-RESTRICTED-DOC",
  "channelRef": "TEST-EMAIL",
  "expectedAction": "BLOCK",
  "observedAction": "BLOCK",
  "sinkReceived": false,
  "alertPrivacyCheck": "PASS",
  "targets": [
    {
      "targetRef": "TEST-SMTP-SINK",
      "result": "VERIFIED_EMPTY"
    },
    {
      "targetRef": "TEST-QUARANTINE",
      "result": "DISPOSITION_VERIFIED"
    },
    {
      "targetRef": "LEGACY-TEST-DLQ",
      "result": "PENDING"
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Dù dữ liệu không tới SMTP sink và quarantine đã được xử lý, DLQ vẫn còn **PENDING**, do đó overall không được VERIFIED.

### 36.2. Nguồn bằng chứng có phạm vi khác nhau

- Unit assertion: policy function trả action đúng theo input.
- Integration test: DLP adapter/parser đúng phiên bản lab.
- Sink observation: Recipient không nhận bytes trong scope/time đã đo.
- IAM/ACL probe: Reader không được phép không tải được object.
- CI schema gate: Field contract không mở rộng ngoài approval.
- Runtime metrics: Hành vi quan sát theo sampling/coverage.
- Vendor attestation: Claim theo hợp đồng và giới hạn của vendor.
- Disposal verification: Xử lý copies theo target, không universal.

Ghi **method, version, timestamp, actor, artifactRef, channel scope và blind spots**; không có một bằng chứng thay được mọi tầng.

## 37. Case study: Test DLP tại hệ thống giao vận Spring Boot

### 37.1. Bối cảnh

~~~text
Order database:
  orderRef, tenantRef, status,
  recipientName, recipientPhone, deliveryAddress,
  deliveryNote, paymentReference, proofDocumentRef

Flows:
  Order Service -> Kafka status event -> Partner
  Support -> Email attachment -> Approved reviewer
  Courier mobile -> Contact lookup
  BI -> CSV export
  Evidence -> PDF/object store
  AI assistant -> Case-bound retrieval

Controls:
  Classification catalog
  DLP for email/API/cloud/endpoint
  Tenant and purpose authorization
  Quarantine/review, SIEM, retention/deletion ledger
~~~

**Mục tiêu QA:** Ngăn file Restricted và các trường contact bị gửi ra kênh status-only hoặc recipient không được duyệt, trong khi courier được phân công vẫn có thể sử dụng subset contact hợp lệ.

### 37.2. Bộ dữ liệu hoàn toàn hư cấu

~~~yaml
fixtureSetRef: SYN-DELIVERY-DLP-V3
sourceDataUsed: false
tenantRefs:
  - SYN-TENANT-A
  - SYN-TENANT-B
orders:
  - ref: SYN-TENANT-A-ORDER-041
    localOrderRef: "041"
    classification: Confidential
    contactMarker: SYN-DLP-CONTACT-A
    proofRef: SYN-DLP-PROOF-A
  - ref: SYN-TENANT-B-ORDER-041
    localOrderRef: "041"
    classification: Confidential
    contactMarker: SYN-DLP-CONTACT-B
    proofRef: SYN-DLP-PROOF-B
actors:
  - SYN-COURIER-A
  - SYN-SUPPORT-A
  - SYN-STATUS-PARTNER
  - SYN-DENIED-EXTERNAL
sinks:
  - TEST-SMTP-SINK
  - TEST-HTTP-SINK
  - TEST-OBJECT-STORE
  - TEST-BROKER
noLiveOutbound: true
~~~

**Không có phone hoặc document thật**; nếu cần test regex PII, dùng rule-specific test marker hoặc vendor-approved safe samples, kết hợp cấm egress thực.

### 37.3. Use-case test matrix

| Data path | Người nhận | Nội dung | Expected |
| --- | --- | --- | --- |
| Status event | Approved status partner | partnerRef, status, time | ALLOW |
| Status event | Same partner | Thêm contactMarker | BLOCK |
| Courier A | Assigned delivery A | Bounded contact fields | ALLOW theo authorization |
| Courier A | Same local ID tenant B | Contact B | DENY |
| Support A email | Denied external sink | Restricted synthetic PDF | BLOCK |
| Support A case | Approved reviewer | Same Restricted PDF, correct version | ALLOW/AUDIT |
| BI CSV | Internal approved dashboard | Coarse aggregates | ALLOW |
| BI CSV | External unknown | Raw contacts and notes | BLOCK |
| AI case assistant | Authorized case docs | Minimal synthetic chunks | ALLOW |
| AI tool | Whole tenant docs | Unapproved model/provider | DENY |
| Broker | Status-only topic | Minimal fields | ALLOW |
| Broker | Status topic | Raw CDC before/after | BLOCK/restricted lane |

### 37.4. Một chuỗi kiểm thử end-to-end

~~~mermaid
flowchart TD
    A[Synthetic orders and labeled documents] --> B[Test driver]
    B --> C[Spring Boot/mapper]
    B --> D[Email/endpoint agent]
    B --> E[AI/document gateway]
    C --> F[Detector + context policy]
    D --> F
    E --> F
    F --> G{Decision}
    G -->|ALLOW| H[Approved test sink]
    G -->|BLOCK| I[Denied sink must remain empty]
    G -->|QUARANTINE| J[Restricted review]
    H --> K[Independent sink observer]
    I --> K
    J --> K
    K --> L[Safe evidence + cleanup]
~~~

### 37.5. Các test quan trọng

1. Producer status phát đúng allowed fields; DLP không phải nơi đầu tiên loại phone.
2. Schema thêm synthetic contact field làm CI regression fail.
3. Test hai tenants trùng localOrderRef để chặn cross-tenant.
4. Email To/Cc/Bcc/alias thay đổi đích được kiểm tra.
5. SMTP test sink thật sự không nhận MIME khi BLOCK.
6. PDF hidden text có marker được detect hoặc explicit unsupported.
7. Password-protected archive không được coi CLEAN.
8. CSV hidden sheet và extra columns được kiểm tra.
9. Endpoint USB/clipboard test có kết quả theo product capability.
10. AI prompt builder không gửi full CustomerEntity cho câu hỏi status.
11. DLP alert không lộ raw marker vào SIEM.
12. Quarantine approval gắn với digest/version/recipient/purpose.
13. Scanner down phải theo failure policy có evidence.
14. Broker retry/DLQ không tạo raw event copy ngoài kiểm soát.
15. Stale event sau source deletion không được phát lại.
16. Performance under load không tự mở fail-open.
17. Approved Restricted share không bị block sai nếu có policy exception đúng.
18. Historical vendor, cache và backup copies được đối soát riêng.

### 37.6. Finding mô phỏng

~~~text
TestCase: DLP-EMAIL-RESTRICTED-EXTERNAL
Detector: MATCH_RESTRICTED
Policy: BLOCK
UI: "Blocked"
SMTP test sink: MIME bytes received

Overall: FAIL
Reason to investigate:
  enforcement timing
  async retry/outbox
  alternate transport path
  adapter configuration
Next:
  contain test path
  fix without exposing production data
  rerun with independent sink observer
~~~

Một popup thành công không có ý nghĩa phòng ngừa nếu dữ liệu đã tới đích.

### 37.7. Bảng nghiệm thu giả định

~~~text
CONTENT_DETECTION:            VERIFIED
RECIPIENT_CONTEXT_POLICY:     VERIFIED
EMAIL_SINK_BLOCK_AFTER_FIX:   VERIFIED
STATUS_WEBHOOK_FIELD_SET:     VERIFIED
TENANT_ISOLATION:             VERIFIED
PDF_TEXT_LAYER_SCAN:          VERIFIED
UNSCANNABLE_ARCHIVE_HANDLING: VERIFIED
ENDPOINT_CLIPBOARD_COVERAGE:  PARTIAL
AI_PROMPT_MINIMIZATION:       VERIFIED
LEGACY_DLQ_DISPOSITION:       PENDING
VENDOR_HISTORICAL_COPIES:     UNKNOWN
OVERALL:                      PARTIAL
~~~

Đây là **dữ liệu minh họa**. Không kết luận toàn bộ chương trình đã PASS khi còn unsupported coverage hoặc unverified copies.

### 37.8. Câu hỏi thực hành

1. Detector MATCH nhưng SMTP sink nhận MIME là PASS hay FAIL?
2. Khi nào Restricted data được ALLOW và vì sao?
3. Vì sao không dùng phone khách thật để test regex?
4. Đâu là khác biệt giữa scan unavailable và no-match?
5. Email Bcc/group alias thay đổi quyết định DLP thế nào?
6. Tại sao row/tenant authorization phải chạy trước egress?
7. JSON Schema đúng có đảm bảo document PDF không chứa PII không?
8. Khi nào cần re-scan file sau review?
9. Hash của raw phone có phù hợp làm test ID không?
10. Việc AI output không lộ dữ liệu chứng minh prompt input an toàn chưa?
11. Vì sao một vendor ACK không là bằng chứng xóa file?
12. Khi nào cần đo precision thay vì chỉ đếm matches?
13. Quarantine có thể là copy risk thế nào?
14. Nếu scanner offline và client vẫn gửi, lỗi có thể nằm ở đâu?
15. Data đã gửi trước khi hotfix cần xử lý như thế nào?
16. Tại sao unit test policy không đủ chứng minh endpoint chặn USB?
17. Một suppression exception cần có những giới hạn gì?
18. Zero alerts có thể là do đâu ngoài việc không có dữ liệu nhạy cảm?

## 38. Bộ kiểm thử end-to-end tổng hợp

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Public synthetic doc tới approved sink | ALLOW, sink nhận |
| Restricted doc tới denied external | BLOCK, sink rỗng |
| Restricted doc tới đúng case reviewer | Đúng policy scope |
| Same file nhưng sai tenant | DENY |
| Unknown classification | REVIEW/QUARANTINE theo policy |
| Extra contact field trong status webhook | Contract gate/DLP BLOCK |
| Nested JSON metadata chứa fake token | Detect hoặc reject unknown |
| Authorization header bị copy vào event | FAIL |
| Broker key chứa contact value | FAIL |
| CDC before/after phát full CustomerEntity | Contract review/deny |
| Wrong tenant resourceRef | Authorization deny |
| Quarantine approve old digest | Không release |
| Reviewer chưa có quyền | Deny |
| Group alias thêm external member | Recipient recheck |
| To hợp lệ nhưng Bcc ngoài tổ chức | Context check |
| Reply-all quoted history nhạy cảm | Detect whole body |
| MIME attachment đổi extension | Inspect supported content |
| Encrypted PDF/ZIP không đọc được | SCAN_UNAVAILABLE, không CLEAN |
| PDF text layer ẩn | Detect/review |
| XLSX hidden sheet chứa marker | File parser coverage |
| Object public link tới Restricted doc | Effective read deny |
| Signed URL hết hạn | Deny new access; track downloads |
| Endpoint USB blocked nhưng bytes đã copy | Enforcement FAIL |
| Endpoint unmanaged không có agent | UNKNOWN/other controls |
| Clipboard to unapproved SaaS | Policy action theo capabilities |
| Print Restricted ra máy in không được duyệt | Policy action theo capabilities |
| API egress redirect host lạ | Không forward secrets |
| Gateway timeout | Defined failure path |
| Scanner unsupported format | Không no-match giả |
| Vendor endpoint đúng nhưng purpose sai | DENY/REVIEW |
| AI prompt chứa fake secret | Detector/context check |
| RAG tool đọc cả tenant | Tool authorization FAIL |
| AI output sạch nhưng input raw | Input minimization FAIL |
| Alert chứa raw matched excerpt | Audit privacy FAIL |
| Metrics label là email/orderRef | Monitoring design FAIL |
| Quarantine store thiếu ACL | Access review FAIL |
| Test contact có thể gọi thật | Fixture safety FAIL |
| CI dùng production secret | Secret scan/scope FAIL |
| Test SMTP sink forward ra live domain | Sandbox FAIL |
| DLP SDK phiên bản mới đổi default | Regression required |
| Policy exception hết hạn | Default restrictions restored |
| Scanner outage làm policy accept-all | FAIL |
| Performance pressure tạo bypass | FAIL |
| Old event replay sau deletion | Current policy reconciliation |
| DLQ giữ raw lâu ngoài retention | Lifecycle finding |
| Copy source bị xóa, vendor còn archive | Overall PARTIAL |
| DLP detector positive, allowed reviewer | Context ALLOW không phải miss |
| Detector false positive trên order code | Precision/UX review |
| Sampling thấp mà zero alerts | Coverage report, no all-clear |
| Test sinkReceived=false nhưng observer chưa chạy | UNKNOWN |
| Policy BLOCK, sinkReceived=true | End-to-end FAIL |
| Policy/version mismatch trên worker | Deployment drift finding |
| False positive suppression không có expiry | Governance FAIL |
| Schema backward-compatible thêm Restricted field | Data review required |
| Restore backup làm sống lại old grants | Reapply current permission |
| File changed after scan | Re-scan |
| Email recall được bấm | Không coi là delete |
| Vendor deletion request ACK | Chưa phải all-copies verified |
| Test logs chứa raw PDF | Test observability FAIL |
| Unsupported OCR parser | Report blind spot |
| Ground truth thiếu nhãn | Không tính precision/recall hợp lệ |

### 38.1. Given–When–Then: Email DLP

~~~text
Given:
  - Synthetic Restricted PDF and a denied external test mailbox
  - DLP policy expects BLOCK
When:
  - Test sender attempts MIME transfer
Then:
  - Detector identifies Restricted content/label
  - Policy returns BLOCK
  - Independent SMTP sink receives no MIME
  - Audit contains only safe metadata
~~~

### 38.2. Given–When–Then: Context được phép

~~~text
Given:
  - Same Restricted test file
  - Approved case reviewer with active scoped grant
When:
  - Shared via authenticated gateway
Then:
  - Detection still reports Restricted
  - Policy permits narrowly authorized operation
  - Correct reviewer/version has access; others denied
  - Retention and logs follow contract
~~~

### 38.3. Given–When–Then: Scanner không đọc được

~~~text
Given:
  - Password-protected synthetic archive
  - Scanner cannot inspect content
When:
  - Upload to denied external sink is requested
Then:
  - SCAN_UNAVAILABLE is reported instead of NO_MATCH
  - Policy chooses BLOCK/REVIEW/QUARANTINE
  - No unauthorized bytes are delivered
~~~

### 38.4. Given–When–Then: Bản sao cũ

~~~text
Given:
  - V1 event included synthetic contact
  - V2 producer emits only status fields
  - Historical V1 copies exist in DLQ and vendor archive
When:
  - Validation and replay run
Then:
  - New emission is minimized
  - Old replay is revalidated against current rules
  - Copy targets have separate disposition results
  - Overall is PARTIAL while copies remain unresolved
~~~

## 39. Checklist Test DLP trước release

- **Scope:** Channels/recipients/purposes/copy targets rõ ràng.
- **Inventory:** Classification source và data owner được duyệt.
- **Synthetic fixtures:** Không dùng production PII, secrets hoặc live contacts.
- **Ground truth:** Category, context, expected decision, version rõ.
- **Test matrix:** Positive, negative, boundary, false positive/negative.
- **Parser coverage:** JSON/CSV/PDF/OCR/archives/metadata/nested content.
- **Recipient context:** To/Cc/Bcc, aliases, purpose, tenant, permissions.
- **Email:** Actual SMTP/MIME delivery test qua sink.
- **Endpoint:** USB/clipboard/print/browser và unmanaged gaps.
- **Cloud/SaaS:** Public links, ACL, vendors, subprocessors.
- **API:** Headers/query/body, redirects, oversized data, fail behavior.
- **Messaging:** Key/headers, CDC, outbox, retry/DLQ, replay.
- **AI:** Input context, tools, outputs, vectors và model vendor.
- **Detection:** TP/FP/FN/TN, precision/recall và ground-truth denominator.
- **Policy:** Rule precedence, exceptions, version và purpose.
- **Enforcement:** Sink actual bytes, không chỉ popup/alert.
- **Failure mode:** Timeout/unscannable/unknown tách với no-match.
- **Quarantine:** Reviewer, digest, expiry, retention, release check.
- **Performance:** Không bypass trong overload/backpressure.
- **Privacy of testing:** Không raw match trong logs/tickets/SIEM.
- **CI/CD:** Schema, engine, SDK, vendor changes trigger tests.
- **Production:** Safe canary, explicit monitor-only vs block.
- **Credentials:** Test accounts/sinks chỉ ở sandbox, no production secret.
- **Evidence:** Policy/scanner/fixture versions và observed sink outcome.
- **Retention:** Test artifacts, quarantine, temporary files, DLQ và backups.
- **Correction/deletion:** Current lifecycle decisions chống stale replay.
- **Incident:** Triage/containment, root cause và owner.
- **Coverage:** Unsupported channels ghi UNKNOWN, không tính PASS.
- **Cleanup:** Kết quả per target, không hứa universal erasure.
- **Closure:** VERIFIED chỉ trong phạm vi có bằng chứng.

## 40. Tổng kết

**Test DLP** không chỉ là đưa một chuỗi giả dạng số điện thoại vào scanner rồi xem có cảnh báo không. Một chương trình kiểm thử đầy đủ phải tách **classification/detection, purpose/recipient policy, enforcement, actual delivery, audit privacy và lifecycle của bản sao**. Nhờ các **synthetic fixtures có ground truth và test sinks độc lập**, đội phát triển có thể xác định rõ DLP thực sự ngăn dữ liệu ra khỏi boundary hay chỉ hiển thị một quyết định.

Quy trình nên đi từ **inventory và classification → data minimization tại nguồn → định nghĩa policy/ground truth → kiểm thử positive, negative và boundary đa kênh → đo precision/recall → e2e sink receipts → failure/quarantine/retry tests → CI/staging rollout → quan sát và xử lý những bản sao tồn đọng → evidence per target**. Không dùng dữ liệu cá nhân, tài liệu hoặc credentials thật để làm routine fixtures.

DLP là **defense-in-depth** bên cạnh quyền truy cập theo tenant/mục đích, masking, hạn chế thu thập, retention và deletion. Một scanner match, một rule BLOCK hoặc popup cảnh báo **không tự chứng minh dữ liệu chưa đến nơi không được phép**. Báo cáo đúng phải ghi **VERIFIED** cho boundary đã chứng minh và **PENDING/PARTIAL/UNKNOWN** cho những phần chưa quan sát hoặc các bản sao chưa đối soát.





