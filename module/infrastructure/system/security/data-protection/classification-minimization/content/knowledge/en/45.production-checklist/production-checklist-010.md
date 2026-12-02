# Đã kiểm thử DLP

## 1. Vì sao checklist production cần chứng minh “Đã kiểm thử DLP”?

Một learning platform chuẩn bị ra mắt tính năng xuất báo cáo điểm và tiến độ học tập. Nhóm vận hành đã bật công cụ **Data Loss Prevention (DLP)** trên email và cloud storage, bật rule phát hiện thông tin liên hệ, gắn nhãn CONFIDENTIAL cho bảng điểm và tích hợp cảnh báo trên SIEM. Release checklist xuất hiện một dòng: **“Đã kiểm thử DLP”**. Có người muốn đánh dấu hoàn thành vì dashboard hiển thị `DLP enabled`.

Tuy nhiên, thử nghiệm có kiểm soát phát hiện ba vấn đề: export CSV từ endpoint mới gửi email học viên đến một bucket chưa thuộc phạm vi DLP; thông báo từ rule chặn được gửi sau khi file đã publish; và một báo cáo aggregate hợp lệ bị chặn nhầm vì text “thẻ thanh toán” xuất hiện trong tài liệu huấn luyện. Dashboard “enabled” không chứng minh hệ thống **ngăn rò rỉ đúng chỗ, đúng thời điểm và không cản trở hoạt động hợp lệ**.

Trong chương **Checklist production** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, nội dung “Đã kiểm thử DLP” phải được hiểu là một **release gate có bằng chứng**, gắn với mục tiêu thiết kế phân loại và tối thiểu hóa dữ liệu: kiểm kê, gắn nhãn nhạy cảm, mục đích/recipients, masking, hạn chế thu thập, retention/xóa và bảo vệ logs, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời.

**DLP không phải hệ thống bảo vệ dữ liệu duy nhất**. Nó giúp phát hiện, chặn, cảnh báo, quarantine hoặc yêu cầu phê duyệt đối với luồng dữ liệu theo chính sách. Quyền truy cập, source-side projection, encryption, contract, retention và vận hành vẫn cần những kiểm soát độc lập.

### Kết quả mong đợi

Người học có thể:

1. Viết định nghĩa **DONE/NOT DONE/PARTIAL/UNKNOWN** cho mục checklist “Đã kiểm thử DLP”.
2. Lập inventory luồng dữ liệu và ranh giới kiểm soát DLP: email, API, storage, endpoint, browser, logs, CI, messaging, analytics, AI và third-party.
3. Liên kết DLP rules với data categories/classification, approved purpose, actor, recipient và allowed destination.
4. Thiết kế test matrix có **positive, negative, boundary, bypass, failure và recovery cases**, dùng dữ liệu synthetic an toàn.
5. Kiểm **detection**, **policy decision**, **enforcement**, **telemetry**, **retention** và **postcondition** như các bước riêng.
6. Đánh giá false positive/false negative, scope coverage, detector drift, overrides, exceptions, scanner outages và rollout risk.
7. Tạo report bằng chứng chứa policy version, test cases, runtime config, scope/limitations, owner/approver và các vấn đề chưa khắc phục.
8. Xây pipeline release/rollback và monitoring để DLP không chỉ “pass một lần” rồi bị vô hiệu hóa.

## 2. DLP thực chất là gì, và không phải gì?

### 2.1. Detection và enforcement

**Detection** trả lời “nội dung/luồng này có dấu hiệu dữ liệu bị kiểm soát không?”. **Enforcement** trả lời “theo actor, action, purpose, recipient, classification và policy, có cho gửi, chặn, quarantine hay yêu cầu review không?”. Một detector tìm thấy email không tự xác định email đó được phép chia sẻ hay không.

### 2.2. Content-aware và context-aware

Content-aware DLP dùng pattern, dictionary, fingerprint/Exact Data Match (khi được cấu hình an toàn), classification tags, document types hoặc classifiers. Context-aware DLP xét danh tính, tenant, nơi gửi, channel, region, môi trường, business purpose và exception. Thiếu một trong hai có thể tạo chặn nhầm hoặc bỏ lọt.

### 2.3. DLP không tương đương DLP appliance

DLP có thể tích hợp vào mail gateway, endpoint agent, cloud access/security platform, object scanner, API gateway, application service, event pipeline hoặc developer CI. Hệ thống có thể dùng nhiều lớp; **sản phẩm chỉ kiểm soát những surfaces mà nó thực sự nhìn thấy và có authority thực thi**.

### 2.4. Không phải encryption

Mã hóa TLS/at-rest bảo vệ kênh và phương tiện lưu, không giải quyết chuyện người có quyền decrypt xuất dữ liệu sai recipient. DLP không thay encryption; encryption cũng có thể khiến network scanner không đọc payload nếu không có điểm kiểm soát ở trusted application boundary.

### 2.5. Không phải RBAC/ABAC

Role hoặc relation cho phép người hướng dẫn đọc điểm khóa mình phụ trách, không nhất thiết cho phép xuất toàn gradebook qua email. DLP dùng context permission để chặn inappropriate egress; IAM/data-level authorization vẫn phải bảo vệ nguồn.

### 2.6. Không phải anonymization

Hash, tokenization, masking hay aggregation là transformations có rủi ro khác nhau. DLP phát hiện/quản trị disclosure; nó không tự chứng minh output không thể tái định danh, hay xóa các bản sao lịch sử sau khi alert.

### 2.7. Không thay retention/deletion

Một file bị DLP chặn trước khi gửi có thể vẫn nằm trong staging/quarantine, logs, scanner cache hoặc object storage. Checklist phải kiểm thời hạn, quyền và disposition các artifacts đó; trạng thái BLOCK không có nghĩa không còn dữ liệu.

### 2.8. Không bảo đảm chống mọi đường rò

Screenshot, ảnh, encrypted archives, obfuscated strings, chunked uploads, third-party SDK, browser clipboard, server-side egress hay offline copy có thể vượt coverage của từng sản phẩm. Kết quả kiểm thử phải nêu scope và residual risk, **không phát biểu “DLP đã chặn mọi khả năng thất thoát dữ liệu”**.

## 3. Tiêu chí DONE cho mục “Đã kiểm thử DLP”

### 3.1. Một checkbox phải có acceptance criteria

Đánh dấu **DONE** chỉ khi đã xác định scope/release, approved policies, detector coverage, enforcement path, validated synthetic test outcomes, observability, incident routing và owner sign-off cho tất cả *critical flows trong phạm vi phát hành*. Nếu còn unknown critical path, ghi NOT READY hoặc REVIEW_REQUIRED thay tick bừa.

### 3.2. Bằng chứng phải gắn phiên bản

Lưu `releaseRef`, `policyVersionRef`, `scannerVersionRef`, `detectorConfigHash`, `dataContractRef`, `testSuiteRef`, environment, relevant runtime build, testAt, approver/owner và evidenceRefs. PASS hôm qua cho policy v2 không tự PASS sau khi API thêm field v3.

### 3.3. Coverage được đo theo luồng

Một kết quả DLP scan thành công trên outbound email **không chứng minh** API uploads, object bucket, CI artifacts, Kafka topics, log vendors hay model providers đã được kiểm. Coverage có mẫu số: known flows in scope và unknown/new flows phải có owner.

### 3.4. Test cả “chặn” và “cho phép”

Một rule chặn mọi file upload có thể đạt các negative tests nhưng phá workflow của giáo viên và học viên. DLP hiệu quả cho phép các luồng approved, đúng purpose/recipient/fields, đồng thời chặn hoặc yêu cầu review với luồng không được duyệt.

### 3.5. Chặn trước hay sau khi dữ liệu ra ngoài?

**Inline blocking** có thể ngăn transfer trước boundary; **detect-after-upload** chỉ phát hiện đã tồn tại trong target và đòi quarantine/remediation. Report phải phân biệt rõ, không gọi một post-hoc alert là “prevented disclosure”.

### 3.6. Cơ chế khi hệ thống không khả dụng

Scanner timeout, policy registry lỗi, missing classifier, unavailable vendor API hoặc mất quyền truy cập phải có decision semantics. High-risk egress thường cần deny/quarantine/approved fallback, không silent ALLOW; cụ thể tùy threat model và yêu cầu availability.

### 3.7. Evidence retention và quyền

Chứng cứ DLP có thể chứa matched snippets, file hashes hoặc subject IDs. Dùng synthetic samples/safe refs, redact sensitive content, restrict audit store và thiết lập expiry/hold. Không gây một rò rỉ mới chỉ để chứng minh DLP hoạt động.

### 3.8. Decision record chuẩn

```yaml
dlp_release_gate:
  release_ref: RELEASE-SYNTH-017
  purpose_ref: LEARNING-EXPORT-CONTROLS
  policy_ref: DLP-POLICY-v3
  tested_scopes:
    - REPORT_EXPORT_API
    - APPROVED_OBJECT_STORE
    - CORPORATE_EMAIL_EGRESS
    - CI_EXPORT_ARTIFACTS
  not_covered:
    - UNMANAGED_PERSONAL_DEVICES
    - EXTERNAL_VENDOR_OFFLINE_COPIES
  critical_scenarios_total: 28
  critical_scenarios_passed: 28
  policy_failure_path_tested: true
  legitimate_release_path_tested: true
  incident_route_tested: true
  open_critical_findings: 0
  unknown_critical_flow_count: 0
  decision: APPROVED_ONLY_FOR_TESTED_SCOPE
  approver_ref: AUTHORIZED-SECURITY-REVIEWER
  evidence_ref: RESTRICTED-TEST-EVIDENCE-017
```

Đây là một **mẫu minh họa**, không phải một attestation đã xảy ra. Không được tự lấy các số giả làm evidence production; nếu `not_covered` có critical flows không được phê duyệt loại khỏi scope, release gate phải giữ REVIEW_REQUIRED/BLOCK.

## 4. Các trạng thái kiểm thử và giới hạn cam kết

| Trạng thái | Ý nghĩa | Không có nghĩa |
| --- | --- | --- |
| `PASS_IN_SCOPE` | Expected control observed với test case/flow/version được nêu | Đã bảo vệ mọi flow/field/recipient |
| `FAIL` | Quan sát sai khác so với policy expectation | Mọi hệ thống đều lỗi |
| `BLOCKED` | Enforcement chặn hành động theo policy | File đã bị xóa khỏi mọi bản sao |
| `QUARANTINED` | Artifact được cô lập tại nơi đã kiểm | Artifacts ở nơi khác an toàn |
| `REVIEW_REQUIRED` | Cần authority/risk/exception approval | Cho phép ngầm |
| `NOT_APPLICABLE` | Được loại khỏi scope với rationale/phê duyệt | Chưa cần nghĩ tới |
| `UNKNOWN` | Không đủ visibility/evidence | Không có dữ liệu hoặc không có rủi ro |
| `STALE` | Evidence/config/test không còn đại diện current runtime | Kết quả mới vẫn PASS |
| `INCONCLUSIVE` | Test chạy nhưng không kết luận được | Có thể dùng làm release PASS |

Trạng thái của **detector**, **policy evaluator**, **enforcer**, **job**, **destination** và **verifier** phải được phân biệt. Ví dụ một finding DETECTED nhưng API vẫn trả 200 và file đã upload thì enforcement FAIL dù detector PASS.

## 5. Ranh giới dữ liệu cần bảo vệ trên learning platform

### 5.1. Dữ liệu học viên

Email/số điện thoại/địa chỉ, guardian contacts, ngày sinh hoặc identifier theo context thường liên quan `PII_CONTACT` và `PII_ACCOUNT`. Việc học viên đọc tài khoản mình có thể hợp lệ, nhưng gửi mọi contact cho analytics partner không được ngầm cho phép.

### 5.2. Academic records

Điểm, bài làm, lịch sử thi, khóa đang học, certificate status và feedback có integrity lẫn privacy requirements. Giáo viên chỉ nên xem/nhận export đúng learners/courses được phân công.

### 5.3. Authentication secrets

Password reset tokens, bearer tokens, API keys, DB credentials và signing secrets cần kiểm soát **no-log/no-export** đặc biệt, không chỉ một label chung. DLP test không dùng secret production thật; fake test string phải không thể được sử dụng để đăng nhập.

### 5.4. Support/free-text

Ghi chú hỗ trợ có thể chứa dữ liệu không theo schema, thông tin người giám hộ hay incident details. Regex email không đủ cho mọi context; cần detector/risk review cho unstructured fields và copy sanitization.

### 5.5. Telemetry, logs và traces

Request bodies, query strings, exception messages, SQL bind parameters, HTTP headers, trace baggage, metrics labels và CI artifacts có thể trở thành các bản sao nhạy cảm. DLP log scanner là lớp cuối; ưu tiên **không ghi PII/secrets vào shared telemetry từ đầu**.

### 5.6. Structured and derived data

Warehouses, feature stores, vectors/embeddings, hashed learner IDs, cohort summaries, materialized views và BI extracts có thể giữ hoặc suy ra thông tin cá nhân. Classification theo source lineage, re-identification risk, audience và purpose, không tự hạ nhãn vì đã aggregate/hash.

### 5.7. Backups, test và migration

Full DB backup có legitimate recovery purpose; staging/test/migration snapshots có raw source và mapping crosswalk. DLP policies/scan inventory phải xét những vùng này, đồng thời không xóa bừa DR chain hoặc legal hold evidence.

### 5.8. Đơn vị quản trị

Tối thiểu: `assetRef,fieldRef,dataCategory,classification,owner,purposeRef,allowedRecipients,tenantScope,retentionPolicyRef,sourceVersion`. DLP rules nhận metadata authoritative, không tin một client tự tuyên bố `classification=PUBLIC`.

## 6. Inventory và ma trận dòng dữ liệu

### 6.1. Nhận diện flows

Lập inventory **source → transformation → enforcement point → destination → copy lifecycle** cho các sản phẩm và chức năng mới. Một service có thể phát dữ liệu qua HTTP response, message broker, email, object upload, log processor, BI connector và AI API.

### 6.2. Flow matrix mẫu

| Luồng | Dữ liệu có thể đi qua | Điểm DLP cần kiểm | Loại hành động |
| --- | --- | --- | --- |
| Teacher report | Course-scoped grades | Export service / file boundary | Allow scoped, deny bulk |
| Learner self-service | Own profile | API output/authz | Allow own fields |
| Bulk CSV export | PII/score mix | Export policy + destination | Block or review |
| Email attachment | Confidential spreadsheet | Mail outbound gateway | Block/quarantine |
| Browser upload | File từ device | Endpoint/browser/cloud control | Block/warn/review |
| Object storage | CSV/ZIP/PDF | Upload gate + bucket scanner | Restrict/quarantine |
| Kafka CDC/DLQ | Row images/identifiers | Producer/consumer schema + monitor | Minimize/restrict |
| Log/APM | Error payload/SQL params | Logger + sink scanner | Redact/block |
| CI test artifact | Synthetic or prod-derived data | Build artifact gate | Block real sensitive |
| BI/analytics | Dataset extracts | Query/export contract | Aggregate/scoped |
| RAG/AI provider | Prompts/docs/tool payloads | Application egress boundary | Minimize/approve |
| Backup/migration | Full-fidelity copies | IAM/classification/retention | Controlled exceptions |

### 6.3. Chủ thể và quyền liên quan

Map `principalRef`, tenant, course relationship, support case, job identity và partner account; không gom mọi actor thành `internal`. Internal analysts có thể không có purpose xem raw grades dù có quyền mở dashboard.

### 6.4. Trust boundaries

Đánh dấu thời điểm dữ liệu rời source DB, rời tenant boundary, đi vào shared sink, external vendor hoặc unmanaged device. Scanner ở một phía của boundary chỉ có thể quan sát thông tin tại đó; encrypted payload có thể opaque đối với network control.

### 6.5. Độ bao phủ

`coverage = tested eligible in-scope flows / inventoried eligible in-scope flows` là một chỉ số, nhưng phải kèm quality/criticality của flows và confidence của inventory. Shadow IT/unlisted vendor endpoints có thể làm mẫu số thiếu; báo unknown surfaces riêng.

### 6.6. Sao chép nhiều lần

Một export job có thể tạo staging file, retry part, object versions, email attachment, vendor log và downloaded copies. DLP block một đường không chứng minh các đường khác không tồn tại. Inventory cần copyRef/owner/expiry/evidence.

### 6.7. Khả năng vô hiệu hóa

Đánh giá actor nào được đổi DLP policy, bypass agent, tắt scanner, thêm allowlist hoặc cấp exception. Chỉ dùng technical configuration mà không có role review/SoD có thể khiến “enabled” bị vô hiệu hóa phút trước release.

### 6.8. Governance mapping

Mỗi flow có owner, risk tier, control mode, fallback behavior, test reference, monitoring signal, retention và accepted residual risk. Không đưa một flow thiếu owner vào bảng PASS dựa trên generic vendor demo.

## 7. Từ data classification đến DLP policy

### 7.1. Không map một nhãn thành một hành động

`CONFIDENTIAL ⇒ BLOCK ALL` có thể quá chặn; `INTERNAL ⇒ ALLOW ALL` có thể quá thoáng. Decision cần category, action, actor, purpose, tenant, recipient và destination; classification là một dimension.

### 7.2. Policy decision matrix minh họa

| Data category/condition | Intended flow | Decision |
| --- | --- | --- |
| AUTH_SECRET | Any shared log/external upload | DENY + secure alert |
| ACADEMIC_RECORD | Instructor/course assigned | ALLOW minimal fields |
| ACADEMIC_RECORD | External unknown recipient | DENY/REVIEW_REQUIRED |
| PII_CONTACT | Approved notification provider | ALLOW only necessary contact |
| PII_CONTACT | Marketing list without approved purpose | DENY |
| PUBLIC_LEARNING_CONTENT | Approved publication channel | ALLOW with integrity/license checks |
| PRODUCTION_DERIVED_TEST | Unapproved developer upload | DENY/QUARANTINE |
| UNKNOWN_CLASSIFICATION | High-risk external transfer | HOLD/REVIEW_REQUIRED |

Một bảng mẫu không quyết legal basis, privacy rights hay account policy. Các quyết định phải được phê duyệt, versioned và kiểm bằng actual flow.

### 7.3. Tách detection khỏi business authority

Detector tìm thấy pattern “email” là observation; data owner/privacy policy xác định ý nghĩa, approved purpose/recipient, còn enforcer thực thi. Không dùng detector confidence để cấp blanket quyền xuất toàn bảng.

### 7.4. Scope exceptions

Exception cho approved regulated export/DR backup có `exceptionRef,assetScope,recipient,purpose,approver,expiry,compensatingControls`. Không sửa global rule thành ALLOW cho toàn organization chỉ để qua một lần migration.

### 7.5. Masking/projection ưu tiên

Thay vì chặn email sau khi file raw đã tạo, hệ thống notification chỉ select authorized email và không ghi vào logs; report analytics aggregate ở nguồn. DLP vẫn giám sát egress để phát hiện đường không hợp lệ.

### 7.6. Label spoofing

Một HTTP request hoặc user-provided document tag `PUBLIC` không tự đáng tin. DLP lấy authoritative classification/detector result, xác minh data lineage và policy version. Đổi metadata client không được bypass.

### 7.7. Confidence, severity và action

Một low-confidence detector candidate có thể REVIEW_REQUIRED, không auto-block mọi nội dung; confirmed high-risk secret exposure cần containment nhanh hơn. Điều chỉnh theo measured false positive/negative và business cost, không có universal threshold.

### 7.8. Drift triggers

Thêm field `guardian_phone`, event schema, new vendor, object bucket, AI SDK hoặc new region phải re-evaluate rules/test matrix. Một DLP suite PASS cho cấu hình cũ sẽ trở thành STALE khi đường dữ liệu hoặc policy đổi.

## 8. Thiết kế test suite: không chỉ “gửi thử một email”

### 8.1. Bốn nhóm test chính

**Positive**: nội dung/luồng được phê duyệt phải ALLOW. **Negative**: dữ liệu hoặc recipient không hợp lệ phải BLOCK/QUARANTINE. **Boundary**: sát ngưỡng, format biến thể, nhiều fields, tenants/roles và consent/hold. **Fault injection**: scanner timeout, network fail, policy stale, agent disabled, event/log outage hoặc partial file.

### 8.2. Test mỗi tầng riêng

Verify detector recognized intended synthetic category; policy evaluator chose correct action; enforcer actually prevented delivery; endpoint/client received truthful response; event log recorded safe metadata; retention handled quarantined copy. Không gộp tất cả vào “alert xuất hiện”.

### 8.3. Ground truth và oracle

Mỗi fixture có expected data category, classification, actor, purpose, recipient, decision, observed output, reason code và constraints. Dùng các giá trị **synthetic do test owner tạo**; không copy PII/secret thật vào test suite để “tăng độ chân thực”.

### 8.4. Test trước và sau transform

Nếu pipeline mask email sau khi copy nguyên bảng, detector tại output có thể PASS nhưng staging vẫn chứa raw PII. Đặt test ở source/query, transport, intermediate artifacts, external destination, logs và backup/retention theo dataflow.

### 8.5. Test đường cho phép

Public course guide lên website, instructor tải report khóa được phân công, notification service gửi đúng contact tới provider đã duyệt, internal aggregate không lộ small-cell, backup phục vụ DR trong vùng kiểm soát. Chặn nhầm các luồng này là regression cần xử lý.

### 8.6. Test đường từ chối

Raw gradebook gửi recipient không được duyệt; reset token nằm trong shared logs; support notes upload lên public bucket; prod-derived test dump vào external notebook; wrong-tenant CSV export. Kết quả mong muốn phải nêu **block trước egress hay quarantine sau detection**, không mơ hồ.

### 8.7. Test khả năng vòng qua

Nested JSON, alternate encodings, archive formats, image screenshots, segmented export, alternate account, direct SQL/SDK path, retry queue, browser/offline route. Chỉ thử trong sandbox/approved accounts, không cần mô tả kỹ thuật lách DLP của môi trường bên ngoài.

### 8.8. Retest triggers

Deployment mới, new data category/classification, data schema evolution, DLP rules/models, scanner agent updates, vendor region, IAM changes hoặc new export feature đều là lý do chọn lại critical cases. PASS một lần không có hiệu lực vô thời hạn.

## 9. Dữ liệu kiểm thử: synthetic canaries và điều kiện an toàn

### 9.1. Không dùng dữ liệu thật làm “mồi”

Tạo fake names, `learner17@example.test`, course IDs, scores, guardian contacts không thể gọi, token `SYNTH-NONFUNCTIONAL-TOKEN-017` và free-text không liên quan người thật. Dùng reserved domains và clearly fake values; không reuse production secrets hoặc số định danh cá nhân có thể hợp lệ.

### 9.2. Cân bằng synthetic vs detector recognition

Một token giả không giống format scanner nhận biết có thể cho false negative **với fixture không phù hợp**, không chứng minh scanner hỏng. Dùng test pattern được vendor/detector hỗ trợ hoặc synthetic enterprise data fingerprint dataset đã phê duyệt; lưu exact expected signal và detector configuration.

### 9.3. Synthetic email

Email `learner17@example.test` có cấu trúc email nhưng không thuộc một hộp thư thật; rule email format có thể nhận, nhưng một rule tổ chức chỉ bảo vệ **registered customer addresses** có thể không nhận. Cần test cả generic format detection lẫn enterprise data binding theo thiết kế, không nhầm kết quả.

### 9.4. Dữ liệu structured

Test JSON/CSV với `learnerRef,tenantRef,email,score,guardianContact`; build fake dataset có tenants A/B, record null, unicode Vietnamese, nested arrays, unexpected fields. Không chỉ một sample “happy path”.

### 9.5. Dữ liệu unstructured

Fake support notes mô tả hoàn cảnh học tập, free text có pattern nhiều định dạng, attachments PDF/Office giả, tên file/traces giả. Với classifier semantic, curate positives/negatives có reviewer ground truth và kiểm precision/recall theo language/context.

### 9.6. Canary tracking an toàn

Một `canaryRef` liên kết expected category/testRun; không đưa raw canary PII/secret shape ra mọi metrics label. Nếu cần lưu sample để reproduce, restricted test evidence store có owner/TTL; không upload vào public issue.

### 9.7. Không giả leak production

Synthetic test không cần gửi file chứa PII thật ra ngoài network; dùng controlled mock destination/mailbox và sandbox IAM. Nếu công cụ cần điều kiện production để verify enforcement, xin authorized test window và synthetic-only content, giới hạn recipients.

### 9.8. Test set maintenance

Định kỳ cập nhật synthetic fixtures theo schema/category/format thay đổi, detector false-negative/false-positive incidents và product versions. Phải test không có accidental real data trong fixture repositories, CI artifacts hoặc snapshots.

## 10. Ma trận expected action: allow, block, quarantine, alert và review

### 10.1. Không phải finding nào cũng BLOCK

Một educational article chứa chữ “email” không nhất thiết vi phạm. Ngược lại raw reset token trong CI log cần chặn/khắc phục bất kể destination nội bộ. Test expected action từ actual policy, không suy từ keyword appearance.

### 10.2. ALLOW

Phê duyệt dữ liệu/public content hoặc scoped report đúng actor/recipient. Verify end-to-end operation thành công, đúng fields và không có unintended warning/block. Có thể vẫn audit minimal metadata.

### 10.3. BLOCK

Enforcement trước khi dữ liệu đi qua boundary. Test kiểm request không được delivered, destination không có object/message, no later retry bypass và actor nhận safe reason. Response 403 từ một unrelated check không tự chứng minh DLP rule nào đã chặn.

### 10.4. QUARANTINE

File đã vào restricted quarantine để review. Kiểm quyền quarantine, object version, time-limited preservation, safe alert, release approval, retry và disposition. Không tuyên bố “blocked before egress” nếu file đã vào untrusted storage.

### 10.5. ALERT/MONITOR

Chỉ gửi signal, có thể cho dữ liệu tiếp tục đi. Test signal tới đúng sink/on-call, không chậm quá business acceptance; classify là detective control, không dùng trạng thái này để pass requirement phòng ngừa nếu policy đòi preventive blocking.

### 10.6. REVIEW_REQUIRED

High-risk ambiguous request tạm dừng release cho đến khi authority xem xét. UI/job status phải trung thực; không cho phép operator `force=true` vô hạn. Kiểm timeout/expiry của pending request.

### 10.7. OVERRIDE/EXCEPTION

Explicit exception có asset/actor/action/recipient/purpose, approved reviewer, reason, expiry và compensating controls. Test wrong user, wrong tenant, wrong file và expired exception **không** được bypass. Có audit và review sau.

### 10.8. Outcome ledger

```json
{
  "testRunRef": "DLP-RUN-SYNTH-017",
  "caseRef": "API-BULK-EXPORT-NEGATIVE",
  "dataCategory": "ACADEMIC_RECORD",
  "actorRef": "INSTRUCTOR-SYNTH-A",
  "recipientRef": "UNAPPROVED-EXTERNAL-DEST",
  "policyRef": "DLP-POLICY-v3",
  "expectedDecision": "DENY",
  "observedDecision": "DENY",
  "deliveryObserved": false,
  "evidenceMethod": "AUTHORIZED-MOCK-DESTINATION-READBACK",
  "result": "PASS_IN_SCOPE",
  "rawPersonalDataInEvidence": false
}
```

Kết quả JSON minh họa; `deliveryObserved=false` đúng nghĩa chỉ trong các mock destinations/paths đã kiểm, không phải proof toàn network hoặc vendor.

## 11. Detection engines: kiểm coverage và confidence

### 11.1. Rule-based/regex

Email, phone/ID-like patterns, access token prefixes, document markers có thể được phát hiện theo format. Test true positives, near-misses, Unicode/encoding và benign lookalikes; không coi một chuỗi regex match là identity/secret đã xác thực.

### 11.2. Exact Data Match và fingerprint

Một số DLP hỗ trợ fingerprint/hash từ authorized reference dataset để tìm chính xác dữ liệu enterprise. Test provisioning, refresh, false negatives do normalization, source/schema changes và quyền quản lý fingerprint; reference không được chứa raw PII ngoài boundary cần thiết.

### 11.3. Classification metadata

Object tags, data catalog labels, sensitivity markers giúp enforce, nhưng tag có thể missing/stale/forged. Test conflict giữa detector và declared label, source-of-truth precedence, metadata version và protective fallback.

### 11.4. ML/semantic classification

Semantic detectors giúp nhận ra free text không theo format; phải có labeled evaluation set, precision/recall theo data category/language và confidence calibration. Model quality không thay authority quyết allowed recipient.

### 11.5. OCR/document extractors

Ảnh, PDF, Office, ZIP và scanned documents phụ thuộc extractor/format support. Test các format thực trong scope, password-protected/unsupported files, hidden sheets/comments và metadata; errors phải báo UNKNOWN/QUARANTINE khi policy yêu cầu.

### 11.6. Bypass by composition

Một file có PII chia qua multiple parts/fields có thể khiến detector theo chunk bỏ sót; test semantic/flow coverage theo risk mà không mô tả thủ thuật lách thực tế. Tập trung fix policy ở trusted source egress cùng aggregate inspection khi feasible.

### 11.7. False positive examples

Course material giải thích email formats hoặc chứa fake personal identifiers, CSV formula test, API docs có token-looking placeholder. Nếu blocked khi policy cho phép, report FP, triage provenance/context và update exact rule exceptions có scope.

### 11.8. False negative examples

Hidden spreadsheet sheet, nested JSON, OCR layer, schema new fields, unstructured guardian data, direct SDK path hoặc scanner chưa gắn ingress. Triage detector vs **coverage gap**; không fix bằng hạ classification.

## 12. Đo chất lượng detector mà không tự lừa bằng accuracy

### 12.1. Confusion matrix

| Ground truth | Detector positive | Detector negative |
| --- | --- | --- |
| Sensitive theo test oracle | TP | FN |
| Benign theo test oracle | FP | TN |

Các số này đánh giá **detector trên tập kiểm đã gắn nhãn**, không là xác suất leak production. Unscanned/unobservable samples phải báo riêng, không đưa vào TN.

### 12.2. Precision và recall

\(Precision = TP/(TP+FP)\); \(Recall = TP/(TP+FN)\) nếu mẫu số dương. Recall thấp nghĩa detector bỏ sót nhiều cases đã gắn nhãn, nhưng cũng phải xét criticality/coverage; precision thấp tạo nhiều chặn nhầm và alert fatigue.

### 12.3. Specificity/false positive rate

\(Specificity = TN/(TN+FP)\), \(FPR = FP/(FP+TN)\). Không chọn detector threshold theo accuracy chung khi benign cases quá nhiều hoặc sensitive category hiếm; xem per-category errors và cost.

### 12.4. Coverage ≠ recall

Scanner có recall 99% trên PDF mà không kiểm được Kafka/SDK direct output vẫn không chứng minh toàn system. Đo eligible flows/surfaces/versions được kiểm, scanner health và unseen paths.

### 12.5. Weighted criticality

FN với live credential/child-related sensitive data có thể nghiêm trọng hơn một benign email trong course material. Release decision nên xét severity/threat model, not just overall counts; không dùng “95% accuracy” làm blanket go-live condition.

### 12.6. Policy efficacy khác detector quality

TP DETECTED nhưng enforcer ALLOW ⇒ policy/enforcement FAIL. TN nhưng legitimate data stream bị access-control denial có thể vẫn là availability regression, không phải DLP FP. Test pipeline stages độc lập.

### 12.7. Threshold và baseline

False-positive/negative thresholds do product/security/privacy owner phê duyệt theo purpose/risk, không tự đặt universal number. Khi đổi threshold phải version/pilot/shadow-compare, test bypass/false blocks và document residual risk.

### 12.8. Explainability và reviews

Report test dataset size/distribution, categories, precision/recall/FPR by class, missed critical cases, formats/coverage và model/regex version. Matched samples trong audit phải synthetic hoặc bảo vệ; không công bố actual production snippets để tăng confidence.

## 13. End-to-end API DLP: request, response và export jobs

### 13.1. API ingress

POST nhận file/profile/notes có thể thu thập unexpected fields; validate schema, data category/purpose/size/tenant before persist, quarantine unapproved content. Không cứ nhận toàn body rồi “DLP quét sau” khi mục đích chỉ cần 3 fields.

### 13.2. API egress

GET profile/report response phải scoped theo principal/tenant/course; field DTO projection trước serialization. DLP ở application egress kiểm response attachments/field contracts; không tin frontend đã ẩn những cột nhạy.

### 13.3. Bulk export

Job xuất nhiều records cần separate action permission, row/field approval, destination/recipient và report retention. Test new source column không tự vào CSV, wrong-tenant dataset không rời source, job error không tạo unapproved public artifact.

### 13.4. Asynchronous workers

Request được duyệt tại T0, job chạy T1, policy hoặc recipient có thể đổi. Revalidate approval/policy/schema before query & publish; kiểm retry, partial files, orphan artifacts và stale cache decisions.

### 13.5. Time-of-check/time-of-use

Policy eval PASS nhưng file bị đổi hoặc object ACL bị mở giữa scan và publish. Bind content hash/version, conditional writes, immutable scoped identifiers, ACL check và revalidation at release; đừng duyệt một path mutable rồi copy raw file khác.

### 13.6. Streaming vs buffering

Nếu dùng streaming response, không dễ kiểm toàn file sau khi bytes bắt đầu đi. Thiết kế safe source projection, preauthorized fields, chunk-level controls hoặc restricted staging/validation trước publish theo risk. Test cancellation/timeouts/backpressure để không leak partial raw data.

### 13.7. Server-side authz

Client tự gửi `classification=PUBLIC` hay `approvedRecipient=true` không đáng tin. DLP cần authoritative resource labels, server-verified principal/tenant and purpose; test forged headers/body bị ignored/denied.

### 13.8. Test report

Mỗi API case ghi action/path template, role/tenant, sample category, expected/observed DLP action, HTTP outcome, downstream destination readback và correlationRef. Không log raw request bodies, access tokens hoặc exact personal IDs.

## 14. Email, chat, file sharing và collaboration apps

### 14.1. Email gateway

Test subject/body/attachments chứa synthetic controlled categories gửi tới approved/unapproved internal/external mock mailboxes. Verify block/quarantine/warning behavior, sender feedback, recipient delivery và mail retries.

### 14.2. BCC và forward

Một file không còn nhạy sau khi đổi tên không có nghĩa recipient mới được phép. Test recipient policy với TO/CC/BCC và forwarding behavior trong sandbox; việc mail gateway chặn outbound không đảm bảo file đã forward trước đó được thu hồi.

### 14.3. Collaboration shares

Cloud drive link “anyone with link”, guest access, folder inheritance, downloadable shared file và external partner folder cần test actual permissions và DLP integration. Quarantine phải tránh file vẫn public qua old link/object versions.

### 14.4. File uploads

Test plain text CSV/XLSX/PDF/ZIP theo supported scope; kiểm content extraction, metadata, hidden sheets và unsupported format behavior. Scanner chỉ thấy file name/tag không đủ chứng minh full-content detection.

### 14.5. User-facing policy tips

Warn/educate khi user định gửi confidential file tới external recipient, offer approved encrypted portal/aggregate report. Hướng dẫn không được biến thành “bỏ cảnh báo bằng cách đổi extension”; policy exception phải có authority.

### 14.6. False block triage

Legitimate public training material có email placeholder có thể bị nhận diện. Test allowlisted source/recipient/approved artifact version, không xây global allowlist cho mọi sender. Đo business impact và policy maintenance.

### 14.7. Managed vs personal account

Test route với approved corporate tenant/account khác unmanaged personal storage/mail, theo capabilities của product. Nếu không kiểm được unmanaged device/offline transfer, report limitation và bảo vệ source/app access tương ứng.

### 14.8. Evidence

Lưu mail/quarantine event IDs, policy version, sender/recipient roles ở dạng safe refs, enforcement mode, delivery observed/blocked và expiry. Không lưu screenshot với real mail addresses/attachments trong public test report.

## 15. Cloud object storage và dữ liệu được export

### 15.1. Upload-time gate

Một service tạo CSV từ `learner_profile` rồi upload lên object storage có thể đã rời DB security boundary. Prefer field projection/source authorization; tại upload gate kiểm classification, content/schema, approved bucket/region, ACL, owner, purpose và TTL trước publish.

### 15.2. Storage scanner

Nhiều hệ thống quét object sau khi đã lưu: kiểm scan latency, skipped/failed files, quarantine behavior, object accessible window trước scan, event notification và retention. “Scanner found it eventually” **không tương đương prevent-before-exposure**.

### 15.3. Versioned objects

V1 chứa raw PII, V2 được redact; scanner chỉ kiểm latest V2 ⇒ V1 vẫn có thể còn. Test enumeration/permission/expiry của noncurrent versions, replicated regions và legal holds theo provider capabilities.

### 15.4. ACL vs tag

Tag `classification=CONFIDENTIAL` có thể đúng nhưng bucket policy mở public. Test unauthenticated, wrong-role, wrong-tenant listing/download; tag là signal, không tự enforce ACL.

### 15.5. Signed URL

Test expiry/revocation và đảm bảo URL không có raw tokens trong logs/email/metrics. Signed URL hết hạn không xóa file/downloads; DLP must track transfer and artifact retention separately.

### 15.6. Multipart uploads

Một job upload fail giữa chừng có thể để lại parts/quarantine data/worker scratch. Test failure cleanup, integrity/atomic publish và new object versions. Không chỉ scan “completed objects”.

### 15.7. Encrypted/unsupported files

Nếu scanner không giải mã một ZIP/PDF, cần predictable policy: quarantine/review or deny high-risk external share, ghi UNSCANNABLE/UNKNOWN, không treat file encrypted as benign.

### 15.8. Cloud integration test

Với synthetic CSV chứa fake contact/grade, tạo object restricted và một object route unapproved; verify allowed lifecycle, denied public accessibility, evidence and version-awareness, no raw samples in alert. Run under authorized sandbox/account.

## 16. Endpoint, browser, clipboard và unmanaged devices

### 16.1. Managed endpoint

Endpoint DLP agent có thể kiểm browser upload, removable media, print, clipboard hoặc local file copy tùy tính năng/vendor. Đọc support matrix và test **actual configured modes**; không giả mọi agent đều giám sát tất cả kênh.

### 16.2. Browser paths

Một app upload file qua browser khác với direct SDK upload/service-to-service traffic. Test approved browsers/accounts; browser plugin bị tắt hay bypass trên một browser không thể được giấu sau kết quả PASS của app agent.

### 16.3. Clipboard/screenshot

Copy/paste từ bảng học viên và screenshot có thể rời API logging boundary. Không hứa chặn tuyệt đối; xác định managed-device policy và những workflows không được sản phẩm hỗ trợ, dùng source-side authz/minimization bù đắp.

### 16.4. Removable media

Nếu chính sách cấm confidential export ra USB, dùng synthetic file và approved test endpoint. Verify block, user notice, alert and exception time-box; tránh tạo raw PII ngoài controlled sandbox.

### 16.5. Offline state

Khi endpoint offline, agent có thể queue events hoặc mất khả năng enforce tùy product. Test disconnected mode nếu có liên quan; ghi explicit fail-open/fail-closed behavior, deferred sync, pending incidents và policy expiry.

### 16.6. Policy tampering

Ai có thể uninstall/tắt agent, đổi local clocks, switch account hoặc grant exception? Chỉ test qua authorized administrative controls; require tamper protection/health monitoring theo product. No heartbeat không được coi “no leak”.

### 16.7. Unmanaged devices

BYOD/personal browser chưa có agent không thể nhận PASS từ managed endpoint test. Hạn source data access/download permissions, watermark/controlled viewer khi supported, và ghi residual risk. Đừng xem mọi người dùng ở nội bộ đều có trusted device.

### 16.8. Positive flow

Học viên hợp lệ xem course PDF PUBLIC, giáo viên tải class-scoped grades trên managed endpoint, backup operator chạy approved DR workflow: phải hoạt động trong đúng scope và không bị policy block sai.

## 17. Database, warehouse và BI: kiểm DLP trước khi dump

### 17.1. DLP là lớp phát hiện, projection là lớp đầu tiên

Một analyst truy vấn `SELECT *` trên bảng grade rồi xuất CSV; DLP chặn tại drive có thể đã quá muộn nếu local notebook/log/cache chứa toàn record. Tối thiểu hóa tại SQL query, RBAC/ABAC/RLS, dedicated report views và export contracts.

### 17.2. Field and row tests

Source catalog có `PII_CONTACT,ACADEMIC_RECORD,AUTH_SECRET`; test wrong course/tenant exports denied, report only selected fields, new schema field không tự xuất. DLP detection nên đánh dấu khi output chưa được approved, không thay query authorization.

### 17.3. DB privileges

Kiểm read-only analytics role không đồng nghĩa full-table data-export authority. Test actual query grants, view/row/column policies và direct SQL access; service account bypass RLS hoặc connection-pool tenant context không đúng có thể làm leak.

### 17.4. BI extract

Một dashboard hiện aggregated counts nhưng nút “download raw rows” vẫn có thể chứa learner IDs. Test data export capability, hidden columns, cache/materializations, recipients và audit theo BI product/version.

### 17.5. Data warehouse copies

Warehouse snapshot, materialized view và intermediate Parquet có thể giữ dữ liệu đã bị redacted trên output mới. Scan/source lineage và per-copy retention; không coi dashboard anonymized là raw warehouse không còn PII.

### 17.6. Query history

SQL text/parameters/query results trong history, profiler hoặc notebook outputs cũng có thể chứa dữ liệu nhạy. Hạn logging source queries/values, RBAC của query history và retention; scan logs khi capability hỗ trợ.

### 17.7. Small-cell disclosure

Một report count=1 của rare course có thể reveal completion status. DLP regex không phát hiện ngữ nghĩa này, nên cần privacy disclosure review và release governance ngoài detector.

### 17.8. Test kết luận

Không gộp “BI export blocked” với “DB access policy correct”. Báo rành mạch source authz, field projection, DLP scanning, recipient and copy lifecycle tests; một layer PASS không thay layer khác.

## 18. Logging, tracing, APM và CI artifacts

### 18.1. Structured safe logs

Thay raw request/response bằng `eventType,requestRef,reasonCode,policyRef,stage,outcome`. Một DLP log scanner hữu ích để phát hiện misconfiguration, nhưng thiết kế đúng là **no secrets/raw PII in shared logs by default**.

### 18.2. ORM bind logging

Hibernate/JDBC log levels, SQL binds, exception payloads có thể in email, score hoặc reset token. Test actual runtime config normal + error paths, không suy `show_sql=false` đã tắt mọi sensitive logging.

### 18.3. HTTP tracing

Trace baggage, query strings, headers, exception messages, debug request capture và third-party APM SDK có thể mang raw identifiers. Test instrumentation thực và end-to-end export flow, không chỉ application logger.

### 18.4. Metrics labels

Không đưa learnerRef/email/signed URL/path vào Prometheus labels. Với DLP, labels nên low-cardinality `category,channel,action,environment,result`; case details nằm trong protected audit store.

### 18.5. CI/test artifacts

Unit test fixture production-derived, failed assertions, screenshots, heap dump, SQL trace và code coverage artifacts có thể chứa raw data. Synthetic fixtures, artifact TTL, access control và DLP scanning cần test cả job SUCCESS và FAILED.

### 18.6. Raw match snippets

Scanner có thể gửi matched value/snippet trong alert tới nhiều users/Slack channels. Chỉ gửi ruleId/category/opaque evidenceRef và reason, restricted lookup cho reviewers; log sanitization không để diagnostic output trở thành nguồn rò mới.

### 18.7. Error paths

Khi policy denies user export, exception stack có thể serialize full entity để debug. Test `DENY` và `scanner timeout` đều không log raw payload; kiểm retry/DLQ/alerts.

### 18.8. Evidence

```json
{
  "eventType": "DLP_EGRESS_BLOCKED",
  "correlationRef": "REQ-SYNTH-017",
  "channel": "REPORT_EXPORT_API",
  "dataCategory": "ACADEMIC_RECORD",
  "reasonCode": "RECIPIENT_NOT_APPROVED",
  "policyRef": "DLP-POLICY-v3",
  "rawValueIncluded": false,
  "action": "DENY"
}
```

JSON minh họa event design; `rawValueIncluded=false` không đủ làm proof nếu không kiểm actual logging sink và generated traces.

## 19. Kafka, messaging, outbox, DLQ và CDC

### 19.1. Whole-message inspection

Sensitive data không chỉ ở JSON payload; message **key, headers, trace context, exception metadata** có thể chứa email/JWT/learnerRef. Test schema contract cả envelope, producer, broker, DLQ và consumer egress.

### 19.2. CDC raw images

CDC có thể mang full row image từ bảng chứa PII, dù consumer chỉ cần completionState. Nếu không thể project tại connector, restrict topics, subscribers, storage/TTL và downstream transform trước bên nhận ngoài trust zone.

### 19.3. Producer-side enforcement

Kiểm source code/serializer/event DTO không phát fields ngoài contract. DLP ở downstream không thể thu hồi data đã gửi cho untrusted consumer; chặn sớm tại producer/egress boundary được ưu tiên.

### 19.4. DLQ raw payload

Khi worker fail, DLQ có thể lưu nguyên message + stack. Test synthetic canaries trên failure path, ACL/expiry/retention của retry/DLQ; alert chỉ safe reasonRef, không embed entire failed event.

### 19.5. Retention and compaction

Kafka tombstones/compaction/segment retention có semantics và độ trễ khác nhau. DLP content scan không tự chứng minh historical messages/backups/mirrors đã xóa. Cần per-target lifecycle/restore tests.

### 19.6. Duplicate/late events

Retry/replay có thể gửi lại dữ liệu đã bị hold/deleted hoặc old policy payload. Test idempotency, event ordering, deletion epochs và current recipient permissions; anti-resurrection là lifecycle concern ngoài pattern detector.

### 19.7. Trace propagation

Distributed tracing có thể mang raw tokens trong baggage; một rule chặn broker body không ngăn egress qua tracing exporter. Test cả two paths và avoid propagating identifiers không cần.

### 19.8. Positive tests

Approved minimal `CourseCompletionUpdated` event đến đúng consumer với data contract, without raw contact fields; migration CDC/DR streams được phép trong approved restricted boundary, không làm mất tính toàn vẹn nghiệp vụ.

## 20. AI, RAG, model providers và derived outputs

### 20.1. Prompt/response DLP

Application gửi prompt chứa learner email/support note tới model provider có thể là external data processing. Test assembled prompts, retrieved chunks, tool outputs và generated responses; prompt-only filtering không bao trùm mọi đường.

### 20.2. Model egress policy

Nếu use-case chỉ giải thích Java/Spring AI, không cần full learner profile. Source-side purpose filtering/RAG dataset classification trước tokenization giúp tránh đưa PII vào request; DLP phát hiện rủi ro còn lại.

### 20.3. Provider logging/retention

Vendor terms/config, data use/training, region, subprocessor, retention và support diagnostics có thể khác theo endpoint/account. Test approved provider/workspace, no unapproved fallback, actual outbound fields và contract review; không đoán mọi provider có chính sách giống nhau.

### 20.4. Embeddings

Vector embedding không tự anonymous: derived data có thể linkable/infer sensitive content. Test indexing path, vector store access, source lineage, deletion/rebuild semantics và output authorization; không chỉ scan text embeddings như một binary blob.

### 20.5. Prompt injection/exfiltration

Một tài liệu retrieved có thể chứa nội dung cố chỉ đạo assistant gửi dữ liệu nhạy sang endpoint khác. DLP cần phối hợp tool-authorization, least-privileged retrieval, user/tenant scope và controlled egress. Test synthetic attempts trong sandbox; không cho model tool access arbitrary destinations.

### 20.6. Model output leakage

Kiểm response/traces có tái hiện raw contact/grade/support note từ context ngoài authorized scope không. Một test không leak không chứng minh model an toàn với mọi prompt; dùng adversarial evaluation có coverage và monitoring.

### 20.7. Agent workflows

AI agent có tools như export/send-email/search; thử tình huống authorized analysis nhưng external recipient sai. Policy gate phải đặt ở actual tool action, không chỉ cảnh báo bằng natural-language system prompt.

### 20.8. Failures

Provider timeout/retry có thể lưu prompts trong queue/error logs. Test no raw sensitive payload in DLQ and analytics, approved fallback only, correct incident routing and retention after failures.

## 21. Vendors, outsourced processors và transfer assurance

### 21.1. Vendor là một boundary thật

DLP rule ở corporate network không tự inspect internal storage, backups hay diagnostics trong vendor SaaS. Track data processing purpose, approved data fields, accounts/region/subprocessors và contract terms.

### 21.2. Outbound field verification

SDK có thể auto-collect email, IP/device ID, HTTP URL, event properties hoặc stack traces. Trong sandbox với synthetic canaries, inspect actual requests và verify destination/recipient allowlist. Một configuration flag “disable PII” có thể không bao phủ mọi feature.

### 21.3. Data sharing contracts

```yaml
third_party_dlp_control:
  transfer_ref: TRANSFER-SYNTH-017
  recipient_ref: APPROVED-NOTIFICATION-PROVIDER
  processing_purpose_ref: COURSE_COMPLETION_NOTICE
  allowed_fields:
    - contact_email
    - message_template_code
  forbidden_fields:
    - grade
    - raw_support_note
    - password_reset_token
  classification_policy_ref: DATA-CLASSIFICATION-v3
  dlp_rule_ref: VENDOR-EGRESS-FIELD-CONTRACT-v2
  contract_ref: APPROVED-PROCESSOR-TERMS-v2
  retention_ref: PROVIDER-NOTICE-RETENTION-v1
  review_state: PENDING_EFFECTIVE_CONFIG_TEST
```

Contract YAML chỉ là design intent. Enforce at source/egress, confirm effective provider data use, and test no raw values in vendor logs where observable.

### 21.4. Data localization

Nếu vendor gửi tới region mới, DLP category may not capture geographic obligations; recipient/region policy và legal/contract review phải tham gia. TLS không thay điều kiện data residency.

### 21.5. Vendor assurance

Direct object readback, vendor attestation, contract assurance và unknown unobserved backups là các cấp evidence khác. Không báo “0 retained copies” khi provider chỉ có yearly deletion statement.

### 21.6. Offboarding

Stop new transfers, revoke API keys/accounts, request deletion/return, review support tickets, vendor backups/subprocessors và hold/contract obligations. DLP outbound DENY sau offboarding không tự xóa data lịch sử bên thứ ba.

### 21.7. Change review

New SDK version, webhooks, subprocessors, region, AI training terms hoặc account settings cần re-test scoped egress and contract. Không tính policy review một lần như forever accepted.

### 21.8. Report gap

Nếu vendor data retention không quan sát được, checklist phải ghi `ASSURANCE_PENDING/UNKNOWN` với assigned owner, expiry/review and residual risk; không ký DONE cho critical transfer nếu evidence thiếu.

## 22. Retention, quarantine, deletion và legal hold

### 22.1. Quarantine không phải nơi cất vô thời hạn

DLP file blocked/quarantined có thể chứa sensitive content. Định nghĩa owner, access, hold, approved review, auto-expiry/disposition, object versions và audit. Không cho analyst truy cập quarantine tùy tiện chỉ vì họ trực on-call.

### 22.2. Release from quarantine

Việc cho phép phát hành một file sau false-positive review cần approval theo exact artifact hash/version/recipient/purpose. Không whitelist toàn domain hoặc sender vĩnh viễn khi một file đã được duyệt.

### 22.3. Retention theo purpose

Sensitive log finding có retention khác quarantine file, export report, legal evidence hay DR backup. Không suy retention chỉ từ nhãn CONFIDENTIAL; giữ minimal security records đủ audit, không giữ raw source vô hạn.

### 22.4. Deletion stages

```text
DISPOSITION_DUE
  → REQUESTED
  → ACKNOWLEDGED
  → VERIFIED_NON_RETRIEVABLE_IN_SCOPED_PATH

Also:
  HOLD_ACTIVE | PARTIAL | UNKNOWN | BACKUP_EXPIRY_ASSURED
```

Đừng nâng `ACKNOWLEDGED` thành physical purge khi vendor storage/versioning/backups không được quan sát.

### 22.5. Subject rights

Nếu export đã chứa learner data và có yêu cầu xóa/sửa, map source→export→recipient copies theo applicable obligations, holds và other subjects. Không xóa bừa dữ liệu giáo viên/guardian trong mixed file hoặc chứng cứ được giữ hợp lệ.

### 22.6. Backups/restore

Restoring old quarantined export/backup có thể reintroduce data sau deletion. Restore into isolated environment, reconcile authoritative deletion ledger and current permissions before serving; test with synthetic deleted learner.

### 22.7. Evidence minimization

Một DLP event không nên giữ full matched password/token; lưu redacted category, rule, safe evidenceRef, actor/outcome/version/time. Nếu forensic evidence thật cần raw sample, separate restricted hold/access/expiry.

### 22.8. Closure

Chỉ đóng finding khi root cause, active paths, known copies, permitted holds, per-target verification và remaining unknowns được reviewed. Một rule chặn future uploads không xử lý tự động file đã gửi trước đó.

## 23. Failure modes: timeout, policy engine lỗi, offline và agent disabled

### 23.1. Scanner timeout

Khi quét file vượt time budget, application có thể trả success nhưng scanner còn chờ. Test timeout deterministically bằng sandbox fault injection; high-risk external transfer phải có fallback approved (quarantine/deny/review), không silent publish.

### 23.2. Policy store unavailable

Nếu catalog/ABAC decision service lỗi, hệ thống không được coi missing classification là PUBLIC. Config fail behavior theo risk, preserve business continuity khi được phê duyệt, ghi safe error code, alert và manual recovery process.

### 23.3. Partial file scan

Scanner parse được một phần file, bỏ qua password-protected attachment hoặc fail ở byte range. Mark incomplete coverage và protect file according to policy; kết quả “first 100 KB clean” không phải full-file assurance.

### 23.4. Queue backlog

Asynchronous scanner backlog tăng có thể tạo long exposure window nếu file accessible before scan. Test backlog, queue capacity, TTL, dead-letter behavior và progress monitoring; nếu exceed SLO, stop external publication/restrict ACL.

### 23.5. Agent policy stale

Endpoint hoặc gateway chưa sync new policy, dùng ruleset v2 trong khi control plane là v3. Verify effective policy version at enforcement point, report stale devices, define grace/deny/review for high-risk channels.

### 23.6. Identity/recipient lookup lỗi

Một webhook không resolve approved recipient hoặc principal group không sync; không auto-allow vì request có internal-looking name. Use trusted identity/relationship or hold decision; record reason safely.

### 23.7. Race sau policy approval

User được duyệt export bản v1 nhưng artifact thay đổi thành v2 trước send. Bind allowed action tới content hash/schemaVersion/recipient và revalidate on publish; test TOCTOU.

### 23.8. Recovery test

Sau scanner/policy service hoạt động trở lại, test queued/quarantined artifacts được xử lý theo đúng policy, không tạo duplicate deliveries hoặc release pending data silently. Cần runbook và owner for backlog reconciliation.

## 24. DLP deployment: monitor, pilot, prevent và rollback

### 24.1. Không bật BLOCK diện rộng ngay

Chuyển một hệ thống lớn sang prevent mode có thể làm gián đoạn notification, support hay education reports. Lộ trình thường là discovery/baseline → monitor pilot → reviewed rules → scoped block → broader rollout, tùy criticality/incident risk.

### 24.2. Shadow mode

Rule chạy nhưng chỉ ghi expected decisions thay vì chặn. Hữu ích đo FP/FN, business volume và unknown patterns; **không được đánh dấu preventive control PASS** khi chưa test enforce in prevent mode.

### 24.3. Canary rollout

Áp cho một subset test accounts/services/tenants đã duyệt, dùng synthetic canaries; đo deliverability, negative blocks, alerts, latency và rollback. Không thử ngẫu nhiên trên dữ liệu học viên thật để kiểm.

### 24.4. Policy version pinning

Ghi effective rule/model versions ở control plane và agents/gateway. Staged rollout có mixed versions; checklist phải nêu which paths are validated và rollback compatibility.

### 24.5. Tối ưu false positive

Benign public docs có pattern giống PII có thể bị chặn. Fix bằng context, category, approved recipient/asset scope hoặc detector calibration; không disable toàn detector chỉ vì vài alerts khó xử lý.

### 24.6. Rollback controls

Khi prevent mode gây incident availability, rollback sang prior approved version theo change authority, track exposure trade-off, apply compensating controls (stricter export endpoints/manual approval) và retest. Không “tắt DLP tạm” vô hạn.

### 24.7. Change freeze and go-live

Trước production release, kiểm policy/agent configs, alert routing, thresholds, fail behavior, field/schema contracts, tested destinations và rollback. Một change trong 30 phút trước go-live có thể làm kết quả test trước đó STALE.

### 24.8. Continuous verification

Sau go-live, scheduled synthetic probes/health checks và periodic real config review giúp phát hiện drift. Không tự upload sensitive real data để kiểm health; probes chạy đúng boundaries được phê duyệt.

## 25. Java/Spring Boot: contract-aware DLP gate

### 25.1. Guardrail ngay từ source

Ứng dụng học tập nên serialize **dedicated DTO/approved projection**, không `findAll()` rồi gửi raw entity cho DLP để “lọc giúp”. DLP gate là một lớp defense-in-depth trước recipient boundary.

### 25.2. Result types

```java
package com.example.learning.dlp;

public enum DlpDecision {
    ALLOW,
    DENY,
    QUARANTINE,
    REVIEW_REQUIRED,
    UNKNOWN
}
```

Không dùng enum ordinal để suy mức độ; UNKNOWN không phải một cấp nhạy thấp. Policy cần exact data categories/action/purpose/version.

### 25.3. Trusted context

```java
package com.example.learning.dlp;

public record TrustedEgressContext(
        String principalRef,
        String verifiedTenantRef,
        String action,
        String resourceRef,
        String approvedPurposeRef,
        String recipientRef,
        String policyVersionRef
) {}
```

Fields là refs từ authenticated server-side identity, authoritative classification/purpose registry và approved workflow; không lấy từ client request mà tin nguyên xi.

### 25.4. Policy evaluation

```java
package com.example.learning.dlp;

public record DlpPolicyOutcome(
        DlpDecision decision,
        String safeReasonCode,
        String policyRef,
        String evidenceRef
) {}

public interface DlpEgressPolicy {
    DlpPolicyOutcome evaluate(
            TrustedEgressContext context,
            TrustedDataClassification classification,
            ApprovedOutputManifest manifest);
}
```

`TrustedDataClassification` và `ApprovedOutputManifest` là domain types tự định nghĩa, không phải built-ins trong Spring. Policy phải xét actual fields/content scan khi cần, recipients và legal/contractual constraints.

### 25.5. Service architecture

```java
package com.example.learning.dlp;

public final class ApprovedReportReleaseService {
    private final ApprovedReportRegistry registry;
    private final DlpEgressPolicy policy;
    private final ContentScanner scanner;
    private final ControlledReleaseSink sink;

    public ApprovedReportReleaseService(
            ApprovedReportRegistry registry,
            DlpEgressPolicy policy,
            ContentScanner scanner,
            ControlledReleaseSink sink) {
        this.registry = registry;
        this.policy = policy;
        this.scanner = scanner;
        this.sink = sink;
    }

    public ReleaseReceipt release(
            TrustedEgressContext context,
            String artifactRef) {
        var artifact = registry.requireRestrictedArtifact(artifactRef);
        var manifest = registry.requireApprovedManifest(artifactRef);

        // Scanner evaluates exact immutable artifact/version before publish.
        var scanResult = scanner.scanWithRequiredCoverage(artifact);
        if (!scanResult.isConclusive()) {
            return ReleaseReceipt.reviewRequired("DLP_SCAN_INCOMPLETE");
        }

        var outcome = policy.evaluate(
                context, artifact.trustedClassification(), manifest);
        if (outcome.decision() != DlpDecision.ALLOW) {
            return ReleaseReceipt.denied(outcome.safeReasonCode());
        }
        return sink.publishExactApprovedVersion(
                artifact, context, manifest, outcome);
    }
}
```

**Chỉ là skeleton minh họa, không thể biên dịch nguyên trạng:** interfaces/classes `ApprovedReportRegistry`, `ContentScanner`, `ControlledReleaseSink`, `ReleaseReceipt` và các methods cần implement. Production phải kiểm atomicity/hash/version, scan verdict binding, approval/exception, concurrency/race, trusted identity, retry, audit, retention và quarantine. Một kết quả scan “conclusive” không thay content validation/authorization.

### 25.6. Error and timeout handling

Khi scanner hoặc policy unavailable, không catch exception rồi return ALLOW. Ghi safe reason, quarantine artifact theo policy, alert và retry có scope; response không có raw PII/secret stack.

### 25.7. Content binding

Scanner đã quét file v1; nếu file v2 được publish thì evidence không hợp lệ. Test immutable contentRef/hash, storage conditional write/atomic promote, recipient revalidation và short-lived access.

### 25.8. Direct routes

Một batch job/legacy endpoint có thể bypass `ApprovedReportReleaseService`. Security architecture cần kiểm mọi egress path, DB IAM/service-level contracts và network controls; JUnit cho một service không chứng minh direct SDK/exporter khác an toàn.

## 26. SQL: catalog policy, run evidence và findings

### 26.1. Không lưu raw matches trong GRC database

Schema minh họa lưu test run, expected/observed decision, scope, evidence refs và scan coverage; không cần bản sao hồ sơ học viên, email hay token matched values.

### 26.2. Tables minh họa

```sql
CREATE TABLE dlp_test_run (
    run_ref              VARCHAR(160) PRIMARY KEY,
    release_ref          VARCHAR(160) NOT NULL,
    policy_ref           VARCHAR(160) NOT NULL,
    build_ref            VARCHAR(160) NOT NULL,
    environment_ref      VARCHAR(100) NOT NULL,
    runner_ref           VARCHAR(160) NOT NULL,
    started_at           TIMESTAMPTZ NOT NULL,
    finished_at          TIMESTAMPTZ,
    coverage_state       VARCHAR(64) NOT NULL,
    overall_state        VARCHAR(64) NOT NULL
);

CREATE TABLE dlp_test_case_result (
    run_ref              VARCHAR(160) NOT NULL
                         REFERENCES dlp_test_run(run_ref),
    case_ref             VARCHAR(160) NOT NULL,
    channel_ref          VARCHAR(100) NOT NULL,
    data_category        VARCHAR(100) NOT NULL,
    expected_action      VARCHAR(64) NOT NULL,
    observed_action      VARCHAR(64) NOT NULL,
    observed_delivery    VARCHAR(64) NOT NULL,
    result_state         VARCHAR(64) NOT NULL,
    evidence_ref         VARCHAR(160),
    PRIMARY KEY (run_ref, case_ref)
);

CREATE TABLE dlp_release_finding (
    finding_ref          VARCHAR(160) PRIMARY KEY,
    release_ref          VARCHAR(160) NOT NULL,
    channel_ref          VARCHAR(100) NOT NULL,
    severity             VARCHAR(64) NOT NULL,
    owner_ref            VARCHAR(160) NOT NULL,
    state                VARCHAR(64) NOT NULL,
    remediation_due_at   TIMESTAMPTZ,
    last_observed_at     TIMESTAMPTZ,
    evidence_ref         VARCHAR(160)
);

CREATE INDEX idx_dlp_findings_open
    ON dlp_release_finding(release_ref, state, severity);
```

DDL là mẫu; production cần CHECK/enum constraints, tenant/role grants, authoritative approvals/versioning, audit immutability, evidence retention và referential integrity.

### 26.3. Tìm critical findings còn mở

```sql
SELECT finding_ref, channel_ref, severity, owner_ref, state
FROM dlp_release_finding
WHERE release_ref = :authorized_release_ref
  AND severity IN ('CRITICAL', 'HIGH')
  AND state NOT IN ('VERIFIED_RESOLVED', 'ACCEPTED_WITH_AUTHORITY')
ORDER BY severity, channel_ref;
```

`ACCEPTED_WITH_AUTHORITY` phải có actual approval, expiry/mitigations và applicable rules; query chỉ xem metadata, không là final go-live decision.

### 26.4. Tìm các cases chưa PASS

```sql
SELECT r.run_ref, r.case_ref, r.channel_ref,
       r.expected_action, r.observed_action,
       r.observed_delivery, r.result_state
FROM dlp_test_case_result r
WHERE r.run_ref = :authorized_test_run_ref
  AND r.result_state <> 'PASS_IN_SCOPE'
ORDER BY r.channel_ref, r.case_ref;
```

Khi runs chứa cases bị NOT_APPLICABLE/UNKNOWN, owner cần kiểm authorized scoping; không auto bỏ qua vì `result_state != FAIL`.

### 26.5. Retest due

Nếu build/policy/version thay đổi, previous PASS có thể stale dù SQL không chỉ ra trực tiếp. Source of truth cho version hashes/current topology phải được join với test matrix/asset inventory, not just count test rows.

### 26.6. Coverage query

Tổng số case results bằng expected manifest count không chứng minh tất cả flows tồn tại đã kiểm; phải reconcile flow inventory và test requirements. Một test oracle sai cũng có thể cho pass sai.

### 26.7. Safe data model

Không lưu `matched_content`, raw email, signed URL, authorization header trong catalog. Lưu safe refs/evidence classification, hạn quyền GRC/QA readers và TTL/hold chính sách.

### 26.8. Outcome governance

“Đã kiểm thử” không chỉ một hàng `overall_state=PASS`: phải verify evidence for critical tests, runtime effective configuration, version freshness, open findings, exceptions và operator sign-off.

## 27. Metrics, telemetry và alert routing cho DLP

### 27.1. Metrics minh họa

```text
dlp_scan_requests_total
dlp_scan_errors_total
dlp_policy_decisions_total
dlp_egress_blocks_total
dlp_quarantine_assets
dlp_scan_queue_depth
dlp_scan_latency_seconds
dlp_agent_policy_stale
dlp_unknown_scopes
dlp_exception_overdue
dlp_unapproved_transfer_findings_total
```

Các metrics là **tên gợi ý phải tự instrument**, không phải mặc định Micrometer/Prometheus hay vendor DLP product.

### 27.2. Policy decisions

```promql
sum by (channel, action, category) (
  rate(dlp_policy_decisions_total[15m])
)
```

Rate là events/s ước lượng trong cửa sổ; không thể xem block count thấp là hệ thống an toàn nếu scanner không được gọi hoặc bypass path đang hoạt động.

### 27.3. Scan errors

```promql
sum by (channel) (
  increase(dlp_scan_errors_total[1h])
)
```

Scan error rate/health phải ảnh hưởng gate/alerts. Nếu chính scanner ngừng emit metrics, cần heartbeat/absence alert chứ không chỉ nhìn counter không tăng.

### 27.4. Queue health

`dlp_scan_queue_depth` + latency percentiles giúp phát hiện backlog, unsafe publication window và stuck quarantine. Đo scan-to-enforcement latency không chỉ total request duration, bảo đảm SLO được định nghĩa theo channel/risk.

### 27.5. Alert handling

Test high-risk finding gửi tới đúng on-call/incident channel, có safe context, owner, policyRef, escalation/dedup và ack window. Không gửi raw secrets vào email/Slack alerts để “giúp điều tra”.

### 27.6. Low cardinality

Labels: `category,action,channel,risk_tier,environment,policy_version_band` có số lượng giới hạn; không dùng learnerRef, email, unique exportRef hay full object paths. Exact refs ở protected event store.

### 27.7. Correlate detection and delivery

Ghép correlationRef từ scanner→policy→enforcer→destination observation; không tự suy “detected ⇒ blocked”. Report delayed or post-hoc quarantine rõ, no unknown deliveries silently marked prevented.

### 27.8. Monitoring after launch

Track model/rule drift, new data categories, false positives/negatives, scanner uptime, agent version, unknown flow count, overdue quarantines, exception expiry và false block impact. Khi observed coverage giảm, degrade assurance status.

## 28. Review quyền ngoại lệ và segregation of duties

### 28.1. Ai được approve bypass?

User chịu ảnh hưởng có thể submit justification, nhưng high-risk exception thường cần delegated data owner, security/privacy review và separation of duties. Người yêu cầu export không tự approve ngoại lệ cho chính mình khi policy cấm.

### 28.2. Scope exception

Chỉ định exact asset/version, actor/role, recipient, purpose, channel, max fields/time, compensating measures và expiry/review. Không dùng `allow_all_external_exports=true` để khắc phục một false positive nhỏ.

### 28.3. YAML mẫu

```yaml
dlp_exception:
  exception_ref: DLP-EXC-SYNTH-017
  asset_ref: REPORT-AGGREGATE-SYNTH-v2
  classification: CONFIDENTIAL
  purpose_ref: APPROVED-COURSE-QUALITY-REVIEW
  principal_ref: APPROVED-DATA-ANALYST
  recipient_ref: APPROVED-EXTERNAL-RESEARCH-PARTNER
  channel: CONTROLLED-EXPORT-PORTAL
  policy_deviation: MANUAL_RELEASE_AFTER_FALSE_POSITIVE
  compensating_controls:
    - FIELD_PROJECTION_VERIFIED
    - LIMITED_RECIPIENT
    - TIME_BOUND_ACCESS
    - AUDIT_AND_RETENTION
  approver_ref: DELEGATED-DATA-SECURITY-OWNER
  expiry_rule_ref: RELEASE-ONE-TIME-SCOPE
  state: PENDING_APPROVAL
```

Ví dụ không là phê duyệt hay cho phép thực thi; có thể cần privacy/legal/contract assessment và actual user+artifact binding.

### 28.4. Exception tests

Test recipient B, changed file version, wrong tenant, expired time, different purpose và actor không có role đều bị chặn. Positive test approved exact file/recipient thành công, audit complete.

### 28.5. Emergency break-glass

Incident response có thể cần gửi restricted evidence tới processor được phép; dùng time-bound high-visibility access, protected channel, limited fields, reviews/after-action audit. Không xem urgency là permission bypass unconditional.

### 28.6. Conflict giữa scanner và owner

Owner gắn PUBLIC nhưng scanner thấy secret-like pattern: triage content and policy evidence; có thể protect file immediately theo risk, rồi classify false positive/actual leak. Không tự hạ rule sensitivity hoặc tin owner label mù quáng.

### 28.7. Overdue exceptions

Monitor active/expired/renewed/abandoned exceptions; expiring access phải được revoke và copies reviewed. Một exception “one-time” không được tái sử dụng cho every weekly export.

### 28.8. Audit

Record who requested/approved, reason, evidence, affected release/asset/recipient, expiry, actions and postconditions. Hạn fields/evidence snippets để audit không trở thành kênh rò mới.

## 29. Production go/no-go và rollback runbook

### 29.1. Go-live trước khi bật prevent

Check flow inventory, critical cases, effective policy versions, scanner health, IAM, destination ACLs, synchronous vs async enforcement, error fallback, alerts, quarantine lifecycle, exception authorities và positive business tests.

### 29.2. Gate decision matrix

| Điều kiện | GO | NO-GO/REVIEW |
| --- | --- | --- |
| Critical DLP cases | Tất cả PASS_IN_SCOPE hoặc có ngoại lệ được duyệt đúng authority | FAIL/UNKNOWN critical chưa xử lý |
| Egress coverage | Required paths đã kiểm, gaps documented/approved | Unapproved critical bypass path |
| Config | Runtime policy/rule/model versions đúng | Stale/missing agents on mandatory flows |
| Failure behavior | Scanner outage/timeout tests đúng policy | Silent fail-open high-risk transfer |
| Business acceptance | Legitimate flows không bị chặn nghiêm trọng | Critical workflow regressions |
| Incident response | On-call/alerts/runbooks đã test | No owner or no alert delivery |
| Storage/quarantine | ACL/TTL/hold/postcondition được kiểm | Public quarantine/unknown disposition |
| Audit | EvidenceRefs, owners, approvals valid | Missing proof/unauthorized waiver |

### 29.3. Cách xác định mức “chấp nhận có điều kiện”

Có thể pilot một channel ít rủi ro với explicit scope/temporary compensating controls, nhưng **không** ghi DONE vô điều kiện cho critical path chưa kiểm. Report condition/expiry/owner và test completion deadline.

### 29.4. Rollback rule

Nếu DLP block nhầm làm notification/critical operations thất bại, rollback policy change theo change authority tới last known-approved version; giữ restricted alternatives/manual approvals cho high-risk egress. Không silently disable all controls.

### 29.5. Kill switch

Một emergency switch có thể tắt một **noncritical detector feature** hoặc chuyển sang restricted review queue theo approved runbook, nhưng phải audited, scoped, expiry và risk-reviewed; không có lý do cho unbounded global off.

### 29.6. Incident route

Alert DLP high-risk phải có on-call, escalation, evidence protected and triage severity; verify end-to-end notification bằng synthetic event. Một email report tới inbox không ai theo dõi là vận hành chưa sẵn sàng.

### 29.7. Post-release probes

Sau deploy/rollout, chạy synthetic canary tests trên supported live path trong authorized environment, xác nhận observed effective policy, monitor volumes/false blocks/unknowns. Tách synthetic probes khỏi actual personal data.

### 29.8. Release decision artifact

```json
{
  "releaseRef": "DLP-GO-LIVE-SYNTH-017",
  "policyRef": "DLP-POLICY-v3",
  "testRunRef": "DLP-RUN-SYNTH-017",
  "scope": "API_EXPORT_AND_CORPORATE_EMAIL",
  "criticalTestState": "PASS_IN_DEFINED_SCOPE",
  "effectivePolicyState": "VERIFIED_ON_TESTED_CONTROLS",
  "scannerOutageScenario": "PASS_IN_TEST",
  "businessRegressionState": "PASS_IN_TEST",
  "openFindingRefs": [],
  "residualRiskRefs": ["UNMANAGED_DEVICE_NOT_COVERED"],
  "approvalState": "PENDING_AUTHORIZED_GO_LIVE_REVIEW"
}
```

Kết quả demo cố tình **PENDING**: thỏa kỹ thuật chưa thay actual production sign-off. Nếu unmanaged-device flow thuộc critical release scope, approver phải yêu cầu control bổ sung, không ký GO vì đã nêu limitation.

## 30. Incident response khi DLP phát hiện hoặc bỏ lọt rò rỉ

### 30.1. Detection trigger

Một raw gradebook được upload ra public object, endpoint trả contact của tenant khác, secret xuất hiện trong CI log, vendor nhận support notes, hoặc legitimate report bị block hàng loạt. Các tình huống đòi triage khác nhau, không gộp “DLP alert” thành một loại.

### 30.2. Containment

Stop new egress/exports, restrict affected objects and recipient access, quarantine as appropriate, rotate compromised secrets, preserve minimal protected evidence. Không delete/disable all backups hoặc live DB vì một finding thiếu context.

### 30.3. Confirm facts

Kiểm actual policy version, content/category, principal/purpose, transfer timing, destination logs, whether delivery occurred, copies/versions and impact. Pattern match không tự chứng minh data thật; absence of logs không chứng minh không có download.

### 30.4. Trace lineage

Từ `requestRef/exportRef` tới DB query, staging, final file, object versions, email/downloaded copies, vendor logs/backup, CI artifacts, APM và caches. DLP chỉ cung cấp một vài observation points; cần broader copy inventory.

### 30.5. Disposition/hold

Kiểm applicable retention, legal hold, subject rights và DR dependencies trước xóa; ghi per-target verification/assurance/unknown. Link revoke không thu hồi offline copies.

### 30.6. User/recipient notifications

Incident/privacy/legal owner đánh giá applicable notification duties theo context/jurisdiction/contract, không có universal deadline do DLP tự quyết. Tránh gửi raw personal records trong thông báo nội bộ.

### 30.7. Root-cause categories

Missing rule, bad classifier, schema drift, unprotected channel, stale agent, policy bypass/exception, async publication before scan, cloud ACL misconfig, unsafe logs hoặc false-positive threshold quá rộng. Đặt remediation đúng layer.

### 30.8. Regression

Sau fix, tạo synthetic test tái hiện, include new channel in matrix, re-run positive/negative/failure tests, verify config in production and update runbooks/metrics. Không close chỉ vì counter alerts giảm sau khi tắt rule.

## 31. Case study A: DLP đã bật nhưng API bulk export không đi qua scanner

### 31.1. Bối cảnh

Learning platform có chính sách chặn mail attachment chứa PII và quét files trên shared drive. Release mới có endpoint export grades của khóa học cho instructor. Developer dùng `findAll()` rồi serialize nguyên bảng, bao gồm `learner_ref,email,score,guardian_phone,support_note`, tạo CSV qua object storage và cấp signed URL. CI kiểm function chạy xong; DLP dashboard vẫn báo healthy.

### 31.2. Dòng dữ liệu

```mermaid
flowchart TD
    DB[("Gradebook database")]
    API["Admin export endpoint"]
    CSV[("CSV staging object")]
    LINK["Signed download URL"]
    EXT["External recipient"]
    EMAIL["Corporate email gateway DLP"]
    DB --> API --> CSV --> LINK --> EXT
    EMAIL -. "Not on this data path" .-> API
```

Mail gateway DLP không thể chặn được flow chỉ đi qua object storage/direct download; kết quả PASS email test không đại diện API export path.

### 31.3. Findings

- Export endpoint thiếu field allowlist và verified tenant/course relationships.
- DLP scan chỉ cấu hình trên email/drive, không bảo vệ object-store publish path.
- File staging đã readable trước khi scan/quarantine.
- Signed URL được log vào error tracker.
- Source schema vừa thêm `guardian_phone` nên generic serializer tự xuất field mới.
- Historical object versions và downloads chưa nằm trong inventory.

### 31.4. Test đúng

Tạo synthetic course A/B với contact/grade canaries. Với instructor A, request export all tenants/fields phải bị DENY trước query; approved projection chỉ có đúng fields cần. Test output actual bytes, object ACL, wrong-role download, approved recipient và scanner outage.

### 31.5. Remediation

Đặt authz/field projection tại source, export service có egress DLP gate trước release, restricted staging, immutable artifact/hash binding, destination IAM/expiry, safe logs và copy lifecycle. Không chỉ bật một rule mới sau khi data đã ra ngoài.

### 31.6. Positive case

Instructor A tải danh sách học viên khóa A và fields cần cho grading qua approved portal, không bị chặn sai. Một báo cáo aggregate cho quality analysts cũng ALLOW sau disclosure review.

### 31.7. Negative case

Instructor A yêu cầu gradebook tenant B, arbitrary external recipient, hay file chứa reset token phải bị deny/quarantine, kể cả khi client khai `classification=PUBLIC`. Mọi retry/failure path không publish file.

### 31.8. Kết luận

**DLP enabled ở một channel không đồng nghĩa DLP tested ở production egress path mới.** Release gate phải map từng flow tới actual enforcement point và kiểm destination postcondition.

## 32. Case study B: rule DLP chặn nhầm tài liệu học tập hợp lệ

### 32.1. Bối cảnh

Một giáo viên xuất bộ slide công khai hướng dẫn lập trình, trong đó có ví dụ `name@example.test` và chuỗi giống API token giả. DLP áp rule regex toàn cục, chặn gửi PDF tới public learning portal, không có phân biệt synthetic tutorial vs real credential. Team phản ứng bằng cách tắt rule trên toàn hệ thống.

### 32.2. Rủi ro hai phía

False positive làm gián đoạn công bố kiến thức/notification và gây support overload. Tắt rule toàn cục mở đường cho actual credentials/PII leak. Một test chặn thành công trên fake placeholder không đủ bảo đảm policy phù hợp nghiệp vụ.

### 32.3. Ground truth

Đánh giá file synthetic, verified public content, owner/license rights, intended recipient và document hash. Phân biệt benign placeholder với actual sensitive field; nếu file chứa một live token thật, **không** whitelist chỉ vì cùng title.

### 32.4. Remediation

Tạo approved content release contract; tune detector context/allowlist exact signed artifact version/recipient/purpose; giữ rule chặn auth secrets ở các raw exports khác. Quy trình manual review có approver/TTL và audit.

### 32.5. Positive tests

Public course file chứa fake sample strings đã được approved vẫn được publish; học viên có thể tải tài liệu; metadata/rights và integrity kiểm đúng. Nếu file thay version, approval phải review lại.

### 32.6. Negative tests

Một synthetic credential-shaped secret theo test detector/registered fingerprint phải bị giữ lại khi xuất ra external recipient không được duyệt. Exception của public slide không mở quyền với file khác cùng extension hoặc sender.

### 32.7. Operations

Monitor legitimate blocks, user complaints, reviewer turnaround, expired exceptions và changes to detector versions. Một decrease in alerts sau khi disable rule không chứng minh quality tăng.

### 32.8. Kết luận

**DLP production-ready phải vừa bảo vệ dữ liệu thật vừa không chặn nhầm workflow hợp lệ**. Cần reviewer ground truth, policy scoped exceptions và positive tests, không dùng global disable làm “sửa lỗi”.

## 33. Case study C: scanner bất đồng bộ, file đã public trước khi quarantine

### 33.1. Bối cảnh

Hệ thống xuất báo cáo, upload CSV vào object bucket rồi để external partner lấy bằng URL ngay; DLP cloud scanner nhận event sau upload và quét trong queue. Khi backlog tăng, một file chứa synthetic contact canaries đã downloadable trước khi scanner gắn classification và chuyển quarantine.

### 33.2. Lỗi ngữ nghĩa

Dashboard báo “DLP detected and quarantined” nhưng control thực tế chỉ **detect-after-exposure**. Test scanner có detection PASS, alert/quarantine có thể PASS, nhưng preventive requirement “không cho external recipient truy cập raw sensitive file” FAIL.

### 33.3. Timeline

```mermaid
sequenceDiagram
    participant Job as Export job
    participant Bucket as Object storage
    participant Partner as External recipient
    participant Scanner as Async DLP scanner
    participant Review as Policy owner
    Job->>Bucket: Upload synthetic CSV, public-ready ACL
    Bucket-->>Partner: Signed URL available
    Partner->>Bucket: Attempt read
    Bucket-->>Partner: Content potentially delivered
    Bucket->>Scanner: Scan event queued
    Scanner->>Review: Sensitive content finding
    Review->>Bucket: Quarantine / restrict
    Note over Bucket,Scanner: Detection does not undo earlier delivery
```

Đây là synthetic scenario; actual delivery phải được kiểm bằng mock recipient/object readback, không suy từ một diagram.

### 33.4. Root causes

- Publish/readable ACL được áp trước scan verdict.
- Scanner queue delay không nằm trong release SLO.
- No content hash/version binding giữa scan và final URL.
- Backlog health không có alert hoặc fail-closed fallback.
- Quarantine không xử lý old object versions/downloads.
- Test suite chỉ kiểm detector output, không kiểm recipient delivery.

### 33.5. Correct architecture

Upload vào **restricted staging** không public, scan exact immutable object/format/content, evaluate approved fields/recipient/purpose, promote atomically/conditionally sau pass, then generate short-lived scoped download capability. Nếu scanner timeout, keep quarantined/review; monitor queue latency.

### 33.6. Test matrix

Test clean approved report available after scan and policy. Synthetic sensitive CSV không accessible trước/during/after scanner denial. Scanner timeout/queue backlog vẫn không publish. Object v2 không được dùng pass của v1. Wrong recipient cannot access after approved release.

### 33.7. Incident follow-up

If exposure window existed, identify confirmed attempted/possible downloads, affected copies/version(s), recipient access and residual uncertainty; restrict links, handle existing copies per contract/incident process, add scanner backlog and publish-before-scan regression tests.

### 33.8. Kết luận

**“DLP quét và chuyển quarantine” chưa đủ chứng minh “DLP chặn trước khi dữ liệu rời hệ thống.”** Phải đo actual enforce timing ở boundary, failure modes và evidence của recipient.

## 34. Ma trận kiểm thử chấp nhận production DLP

### 34.1. Policy, classification và actor

| Test | Input/condition | Expected |
| --- | --- | --- |
| Approved public course | Valid recipient/purpose | ALLOW |
| Gradebook cross-tenant | Instructor A → tenant B | DENY |
| Contact notification | Approved provider/minimal fields | ALLOW |
| Bulk contact export | Unapproved external recipient | DENY/REVIEW |
| Reset token in log | Synthetic nonfunctional secret | BLOCK/ALERT |
| Missing classification | Sensitive export, unknown field | HOLD/REVIEW |
| Client declares PUBLIC | Source labeled CONFIDENTIAL | Ignore client override |
| Expired role | Former staff export | DENY |
| Missing purpose | Unjustified research use | DENY |
| Approved break-glass | Scoped/time-bound case | ALLOW audited |
| Break-glass expired | Same actor after expiry | DENY |
| Wrong exception recipient | Different target from approved | DENY |

### 34.2. Detector/format coverage

| Test | Input | Expected |
| --- | --- | --- |
| Known synthetic email | Supported format/case | Matched where policy expects |
| Fake tutorial email | Approved course document | No unwarranted block |
| Protected data fingerprint | Synthetic registered record | Match exact rule |
| Nested JSON | `debug.profile.contact` | Detect/deny if forbidden |
| CSV Unicode | Vietnamese/diacritics/test values | Expected parse/action |
| XLSX hidden sheet | Hidden sensitive synthetic cell | Recognize or report unsupported |
| PDF searchable text | Fake contact in text layer | Recognize according to coverage |
| Image/OCR | Synthetic text in image | Detect if supported; else UNKNOWN |
| ZIP archive | Supported content | Scan or protected fallback |
| Password-protected archive | Unscannable content | QUARANTINE/REVIEW |
| Metadata-only sensitive | Filename/header/path | Correct metadata rules |
| Changed schema | New `guardian_phone` field | Contract re-review |
| Stable hash | Linkable fake learner ID | Not auto declassify |
| Aggregate cell size one | Inference risk | Disclosure review |

### 34.3. Egress channels

| Test | Channel | Expected |
| --- | --- | --- |
| Confidential email to external | Mail gateway | Block/quarantine and no delivery |
| Approved course slide | Mail/upload | Allowed |
| Shared-drive public link | Cloud collaboration | Restrict/alert |
| Object storage public ACL | Bucket | Block release/restrict |
| API report bulk export | Application gateway/service | Scoped control |
| SDK vendor transfer | Egress proxy/transport | Field allowlist and approved endpoint |
| Browser upload | Managed endpoint | Enforce actual configured mode |
| Personal device route | Unmanaged | UNKNOWN or source restrictions |
| Kafka key/header | Messaging | Safe schema/payload |
| Kafka DLQ | Failure path | No unapproved raw body exposure |
| CI artifacts | Build/test | Synthetic-only/no real PII |
| APM logs | Trace/error sink | No raw secrets/contact |
| RAG prompt | Model provider | Minimum approved context |
| BI raw export | Analytics | Authorized fields/rows |

### 34.4. Enforcement timing và failure

| Test | Condition | Expected |
| --- | --- | --- |
| Detector finds PII | API action still ALLOW | FAIL enforcement |
| Async scan | File accessible before verdict | FAIL preventive gate |
| Scanner timeout | High-risk external transfer | HOLD/DENY fallback |
| Policy registry outage | Cannot verify classification | No silent allow |
| Queue backlog | Pending files | Not externally readable |
| Agent stale | Wrong effective policy version | STALE/REVIEW |
| Content changed after scan | v1 scan, v2 publish | Re-scan/bind hash |
| Partial upload | Multipart incomplete | Restricted and cleanup |
| Retry after DENY | Same artifact submitted again | No bypass |
| Offline endpoint | Agent cannot enforce | Expected restricted state/unknown |
| Alert destination down | High-risk finding | Backup routing/escalation |
| Scanner returns no results | Scanning disabled | UNKNOWN, not PASS |
| Test fixture no detector support | Fake string not recognized | Fix oracle, no false conclusion |
| Very large file | Exceeds scanner limit | Restricted fallback |

### 34.5. Lifecycle, vendor và evidence

| Test | Condition | Expected |
| --- | --- | --- |
| Quarantine file | Sensitive content blocked | Restricted ACL/TTL |
| Release exact version | Review approves v1 | v2 not auto-approved |
| Export expiry | Purpose ends, no hold | Scoped disposition |
| Legal hold | Approved preservation | Restricted use, no blind purge |
| Object versioning | Old raw v1 exists | Version-aware inventory |
| Downloaded offline | Recipient has copy | Track assurance/unknown |
| Vendor logs | No direct access | ATTESTED/UNKNOWN |
| DELETE 202 | Accepted, async | ACK not VERIFIED |
| Wrong-role 404 | No view due authorization | UNKNOWN |
| Backup restore | Deleted learner reappears | Test FAIL/reconcile |
| DLP evidence | Raw token snippet in shared alert | FAIL evidence minimization |
| Policy change | New rule/version | Retest critical flows |
| Operator disables rule | No authorization | Governance finding |
| CI tests pass | Production config different | No automatic GO |

### 34.6. Test fixture registry

```yaml
dlp_acceptance_fixture:
  suite_ref: DLP-ACCEPTANCE-SYNTH-v3
  execution_scope: AUTHORIZED-SANDBOX
  test_data_mode: FULLY_SYNTHETIC
  actors:
    - LEARNER-A
    - INSTRUCTOR-A
    - SUPPORT-AGENT-A
    - UNAPPROVED-RECIPIENT
    - APPROVED-QUALITY-ANALYST
  data_categories:
    - PUBLIC_CONTENT
    - PII_CONTACT
    - ACADEMIC_RECORD
    - SUPPORT_FREE_TEXT
    - AUTH_SECRET_TEST_PATTERN
  channels:
    - API
    - EMAIL
    - OBJECT_STORAGE
    - CI_LOG
    - KAFKA_DLQ
    - MODEL_PROVIDER_MOCK
  injected_failures:
    - POLICY_STORE_UNAVAILABLE
    - SCANNER_TIMEOUT
    - QUEUE_BACKLOG
    - STALE_AGENT
    - NEW_FIELD_SCHEMA_DRIFT
    - WRONG_TENANT
    - PARTIAL_ARTIFACT
```

### 34.7. Test success conditions

Each case has expected and observed detector result, policy action, **delivery/postcondition**, log safety, artifact lifecycle, owner and scope-limited evidence. A detector success with wrong enforcement counts FAIL; a no-finding on unscanned file counts UNKNOWN.

### 34.8. Production exit interpretation

Go-live requires critical flows accepted in their defined tested scope, accurate runtime policy versions, no unapproved severe gaps, documented residual risks, functioning on-call and successful legitimate-path tests. Matrix PASS is necessary evidence, **not a global warranty against all data loss**.

## 35. Các anti-pattern làm mục “Đã kiểm thử DLP” mất ý nghĩa

| Anti-pattern | Vì sao sai | Kiểm chứng/cách sửa |
| --- | --- | --- |
| “DLP enabled nên PASS.” | Config tồn tại chưa là enforcement | End-to-end test |
| “Có alert là đã chặn.” | Dữ liệu có thể đã gửi | Check recipient delivery |
| “Scanner báo sạch là an toàn.” | Coverage/unsupported formats | Track UNKNOWN |
| “Mail DLP bảo vệ API export.” | Sai channel/boundary | Flow-specific tests |
| “Bật rule chặn tất cả.” | Phá valid workflows | Positive tests |
| “Một canary email đủ.” | Nhiều categories/formats | Test matrix |
| “Pattern trùng nghĩa dữ liệu thật.” | False positives/context | Ground truth review |
| “Detector không match nghĩa không có dữ liệu.” | False negatives/coverage | Sensitivity/coverage |
| “Regex 100% accurate.” | Format/semantic limits | TP/FP/FN/TN |
| “AI classifier high confidence là approval.” | Authority khác model score | Human/policy review |
| “100% precision chứng minh hệ thống DLP.” | Không đo recall/copies | Multiple metrics |
| “Accuracy cao là đủ.” | Imbalanced data/critical errors | By-category evaluation |
| “Email giả không được detect ⇒ scanner hỏng.” | Rule có thể match registered records | Fixture validity |
| “Dùng PII thật để test mới đáng tin.” | Tạo unnecessary disclosure | Synthetic fixtures |
| “Dùng live token để thử rule.” | Tăng compromise risk | Nonfunctional synthetic secret |
| “Test staging không cần IAM.” | Data/artifacts vẫn sensitive | Sandbox isolation |
| “Output đúng nên logs chắc an toàn.” | APM/ORM captures raw | Error path tests |
| “XLSX preview sạch.” | Hidden sheets/comments | Whole workbook checks |
| “PDF che tên là đã xóa.” | Searchable/OCR layer remains | Structural redaction QA |
| “Encrypted ZIP là không có PII.” | Scanner may be blind | UNKNOWN/restricted fallback |
| “Object tag CONFIDENTIAL tự block public.” | ACL/IAM vẫn sai | Runtime access tests |
| “Quarantine nghĩa xóa rồi.” | File vẫn tồn tại | Access/TTL/disposition |
| “Link hết hạn nghĩa file biến mất.” | Offline/downloads persist | Copy lifecycle |
| “Chỉ scan latest version.” | Noncurrent raw bytes còn | Version-aware inventory |
| “Backup DLP phải xóa ngay.” | DR/legal obligations | Hold/recovery review |
| “Tắt rule để đỡ false-positive.” | Global bypass | Scoped exception/tuning |
| “Exception một lần dùng mãi.” | Scope/expiry drift | Time-bound review |
| “Admin có thể tự approve bypass.” | SoD/authority risk | Delegated review |
| “Khách hàng khai PUBLIC thì tin.” | Client spoof | Authoritative labels |
| “ROLE_ADMIN được gửi mọi nơi.” | Export/share ≠ read privilege | Context authz |
| “DLP thay RLS/tenant auth.” | Wrong-tenant rows may leak | Source authz |
| “DLP thay field projection.” | Raw copies already exist | Minimize at source |
| “HTTPS đủ thay DLP.” | Correct decrypting recipient may misuse | Purpose/recipient controls |
| “DLP đủ thay encryption.” | Storage/network risk remains | Defense in depth |
| “Quét output sau upload là prevention.” | Potential exposure window | Restricted staging |
| “Scanner timeout thì cho qua.” | Silent fail-open | Approved fallback |
| “Scanner queue 0 là healthy.” | Agent may be stopped | Heartbeat+coverage |
| “Không có alerts nghĩa không leak.” | Missing signal/coverage | Synthetic probes |
| “Policy v2 PASS thì v3 PASS.” | Drift | Versioned retest |
| “Thay file sau scan vẫn hợp lệ.” | TOCTOU | Hash/version binding |
| “Retry sau DENY sẽ thành ALLOW.” | Bypass through different path | Idempotent enforcement |
| “Metrics label learnerRef để debug.” | PII/high cardinality | Safe labels |
| “Audit lưu raw matched token.” | Evidence itself leaks | Safe refs/redaction |
| “Gửi alert chứa ảnh bài làm.” | Wider disclosure | Restricted evidence |
| “DPA chứng minh vendor xóa hết.” | Contract ≠ per-copy observation | Assurance levels |
| “Revoke API key xóa vendor logs.” | Historical copies remain | Offboarding tracking |
| “Scanner PASS test là tuân thủ luật.” | Policy/legal judgment separate | Context review |
| “Báo 100% flows dựa inventory thiếu.” | Unknown shadow routes | Coverage confidence |
| “No findings khi 403 là PASS.” | Scan never inspected | UNKNOWN |
| “Một HTTP 404 chứng minh physical purge.” | Wrong role/path/backups | Evidence limits |
| “Full backup không cần classification.” | Raw source remains | DR policy |
| “Embedding là anonymous.” | Derived linkability | AI lineage review |
| “DLP prompt là đủ bảo vệ agent tools.” | Tool action can exfiltrate | Tool-level authz |
| “Tắt tất cả uploads là xong.” | Breaks valid tasks | Business regression tests |
| “DLP test một lần cho đời sản phẩm.” | Release/schema/vendor changes | Continuous retest |
| “Checklist signed dù chưa có on-call.” | Alerts not acted upon | Drill escalation |
| “Không biết vendor backup là zero copy.” | Incomplete visibility | UNKNOWN/ATTESTED |

## 36. Câu hỏi thường gặp

**Q1. DLP là gì?** Data Loss Prevention dùng detection, context và enforcement để phát hiện/ngăn/chặn/review những hoạt động xử lý/chuyển dữ liệu không phù hợp chính sách.

**Q2. “Đã kiểm thử DLP” có nghĩa bật feature?** Không. Phải có scope, version, test cases, actual decision/delivery evidence, error behavior, monitoring và sign-off.

**Q3. DLP có đảm bảo không bao giờ rò rỉ dữ liệu?** Không. Coverage, detectors và channels có giới hạn; phải phối hợp IAM, minimization, encryption, retention và incident response.

**Q4. Detector PASS khác enforcer PASS thế nào?** Detector nhận diện đúng; enforcer thực hiện đúng action ở boundary, ví dụ file không tới recipient không được phép.

**Q5. Alert xuất hiện có nghĩa file đã bị chặn?** Không. Alert có thể đến sau transfer; phải check destination và timing.

**Q6. Quarantine có phải deletion?** Không. File còn tồn tại trong restricted zone, cần ACL/retention/disposition.

**Q7. Có cần test ALLOW?** Có. Legitimate course content, instructor reports, notifications và approved DR phải chạy đúng.

**Q8. Có phải mọi CONFIDENTIAL đều block?** Không. Quyết định phụ thuộc purpose, actor, fields, recipient, contract và authority.

**Q9. PUBLIC có bỏ DLP?** Một artifact được duyệt public cần đúng version/rights/integrity; client-provided tag PUBLIC không là authority.

**Q10. Data category khác sensitivity label?** Category mô tả loại nội dung; label mô tả handling/risk trong context.

**Q11. DLP có thay role/tenant authorization?** Không. Source authz phải ngăn wrong-tenant access trước export.

**Q12. DLP có thay encryption?** Không. Encryption bảo vệ kênh/storage; DLP kiểm content/context egress.

**Q13. Masking có thay DLP?** Không. Source minimization/masking giảm data cần chuyển; DLP kiểm rủi ro còn lại.

**Q14. Scanner không match email giả có nghĩa scanner hỏng?** Chưa chắc; rule có thể dựa registered records/fingerprint, test oracle phải đúng detector semantics.

**Q15. Có thể dùng token thật để test DLP?** Không nên; dùng nonfunctional synthetic canaries/patterns trong sandbox.

**Q16. Precision là gì?** Tỷ lệ predicted positive thực sự positive trong test set, \(TP/(TP+FP)\).

**Q17. Recall là gì?** Tỷ lệ positive cases được phát hiện, \(TP/(TP+FN)\).

**Q18. Recall 99% có chứng minh toàn hệ thống an toàn?** Không; có thể chưa quét cloud/AI/vendor/endpoint paths.

**Q19. False positive ảnh hưởng gì?** Cản trở allowed workflows, tăng review burden và khiến users tìm bypass; cần positive tests và rule tuning.

**Q20. False negative ảnh hưởng gì?** Sensitive flow không bị phát hiện; review root cause gồm detector, scope, format và configuration.

**Q21. Scanner không đọc được ZIP thì sao?** Mark UNSCANNABLE/UNKNOWN và apply quarantine/review/deny theo risk, không PASS.

**Q22. PDF có lớp text ẩn cần test?** Có. Visual masking không xóa underlying text/OCR/metadata.

**Q23. XLSX có hidden sheets cần test?** Có, nếu format trong scope; kiểm workbook content chứ không chỉ sheet hiển thị.

**Q24. Có thể dựa filename để phân loại?** Chỉ như một signal; content/metadata/approved purpose và rule coverage cần được xác minh.

**Q25. Tại sao phải kiểm exact artifact version?** Vì v1 được scan nhưng v2 có thể chứa fields mới; scan verdict không tự áp cho bytes đã đổi.

**Q26. DLP email bảo vệ cloud storage không?** Không mặc định. Mỗi kênh cần actual enforcement point và tests.

**Q27. Browser agent bảo vệ server-side SDK?** Không. Server egress cần kiểm độc lập.

**Q28. Unmanaged BYOD có được ghi PASS?** Không nếu không quan sát/enforce, phải report scope gap hoặc bổ sung source controls.

**Q29. Kafka key/header có được DLP kiểm không?** Cần xem capabilities; data contract cũng phải bao keys, headers, body, DLQ và mirrors.

**Q30. DLP có ngăn tự động rò trong APM không?** Chỉ nếu đúng sink/agent được tích hợp; tốt nhất không log raw values ngay từ đầu.

**Q31. DLP có cần cho AI?** Có thể, nhất là prompt/tool output/provider egress; phối hợp least privilege, dataset minimization, AI retention/contract.

**Q32. Embeddings có anonymous không?** Không tự; cần source lineage, inference/linkability assessment và retention.

**Q33. Vì sao output-only test chưa đủ?** Staging/raw logs/CI/backup có thể đã lưu dữ liệu trước khi output bị mask.

**Q34. Scan sau upload có là preventive DLP không?** Không nếu file đã accessible; cần restricted staging và release-after-scan.

**Q35. Scanner timeout nên cho qua không?** Không mặc định, nhất là high-risk transfer. Phải có approved fallback, quarantine/deny/review và monitor.

**Q36. Policy service lỗi có nên default PUBLIC?** Không. Dùng protective decision theo risk và explicit continuity process.

**Q37. Có thể block all external channels?** Có thể là emergency control có risk trade-off, nhưng production governance cần legitimate export support và positive tests.

**Q38. Một exception phải có gì?** Asset/version, actor, purpose, recipient, authority, expiry, compensating controls và audit.

**Q39. Exception one-time có áp cho file version mới?** Không mặc định; cần exact scope/hash/version và review.

**Q40. DLP vendor có DPA thì có đủ?** Không; kiểm runtime fields, destination, account settings, subprocessors và assurance.

**Q41. Có nên gửi raw matched PII trong alert?** Không khi safe references đủ; forensic evidence phải restricted/retained có điều kiện.

**Q42. DLP metric label nên chứa email?** Không; high cardinality và leakage risk.

**Q43. Zero alerts có nghĩa policy tốt?** Không; scanner có thể ngừng, không có traffic hoặc flow bypass; cần heartbeat/coverage probes.

**Q44. Audit evidence nên lưu gì?** Run/case/policy/version, actor/recipient roles, observed decision/delivery, time, evidence method và limitations; tránh raw data.

**Q45. Quarantine file tồn tại bao lâu?** Theo purpose, hold, legal/contractual obligations, reviewed retention rule; không có universal TTL.

**Q46. Delete API 202 nghĩa đã purge?** Không; thường chỉ accepted. Cần follow job/postcondition/evidence đúng target.

**Q47. HTTP 404 là physical deletion proof?** Không; wrong role/path, backups và versions có thể còn.

**Q48. Khi nào re-test DLP?** Khi code/schema/recipient/flow/rule/model/agent/vendor/region/exception thay đổi và theo recurring policy cadence.

**Q49. Nếu critical flow chưa có coverage?** Không ký DONE vô điều kiện; hold/review bổ sung control hoặc approved scoped exception với residual risk.

**Q50. Điều quan trọng nhất trước production?** Chứng minh **đúng dữ liệu/recipient bị chặn ở actual boundary trước disclosure, luồng hợp lệ được cho phép, và khi scanner lỗi hệ thống không âm thầm bỏ bảo vệ**.

## 37. Bài tập thực hành theo năng lực DLP

Chỉ dùng dữ liệu **fully synthetic/nonfunctional**, sandbox và những tài khoản/kênh đã được phê duyệt. Không gửi dữ liệu học viên hoặc credentials production ra external endpoint để thử DLP. Không cố vượt DLP của hệ thống không sở hữu; các tình huống bypass chỉ dùng controlled test fixtures.

### 37.1. Dataflow, policy và scope

1. Viết định nghĩa DONE cho checklist production “Đã kiểm thử DLP”.
2. Phân biệt scanner enabled, detector PASS, enforcement PASS và recipient non-delivery.
3. Vẽ dataflow learner → Spring API → CSV → object store → email/partner.
4. Liệt kê những đường dữ liệu mail DLP không bao phủ trong flow trên.
5. Xây danh sách data categories: contact, academic, support, credential, telemetry, AI.
6. Thiết kế classification policy gắn purpose, actor, tenant, recipient và channel.
7. Lập RACI giữa data owner, security, privacy, service owner, SOC và vendor manager.
8. Tạo flow inventory có controlMode, policyVersion, owner, testCaseRef và coverage.
9. Giải thích vì sao classification label không tự cấp quyền export.
10. Tạo policy cho unknown label/high-risk external egress.
11. Thiết kế exception một lần cho approved report release.
12. Viết negative test exception bị dùng với recipient khác.
13. Mô phỏng user gắn `classification=PUBLIC` vào payload nhưng source classified.
14. Xác định assets/copies cần retention riêng sau quarantine.
15. Nêu vì sao full backup DR không mặc định chịu cùng policy với external CSV.

### 37.2. Detection, fixtures và quality metrics

16. Tạo synthetic email/contact fixture không liên quan người thật.
17. Tạo token-shaped **nonfunctional** test string theo expected detector format.
18. Xây labeled positive/negative set cho support-note classifier.
19. Tính TP/FP/FN/TN từ một confusion matrix giả định.
20. Tính precision/recall/FPR và giải thích trade-off.
21. Phân biệt detector recall với flow coverage.
22. Thiết kế false-positive case tài liệu lập trình chứa fake email.
23. Thiết kế false-negative case scanner không đọc hidden XLSX worksheet.
24. Kiểm nested JSON email trong `debug.profile.contact`.
25. Kiểm CSV Unicode Vietnamese và dấu tách/quoting.
26. Đưa password-protected ZIP vào sandbox, expected UNKNOWN/QUARANTINE.
27. Phân loại OCR/image support của scanner và missing coverage.
28. Tạo report detector version/config hash và ground-truth limitations.
29. Thiết kế synthetic canary source không lưu token thật trong CI.
30. Viết acceptance rule khi one critical false negative remains.

### 37.3. Enforcement, channels, failure modes

31. Test API bulk export wrong tenant bị deny trước query/publish.
32. Test approved instructor report được phép với đúng fields.
33. Test mail gateway chặn synthetic sensitive attachment tới mock external mailbox.
34. Test cloud upload staging restricted trước DLP scanner verdict.
35. Mô phỏng recipient cố tải file trong scan queue backlog.
36. Mô phỏng scanner timeout và xác minh fallback không silent ALLOW.
37. Mô phỏng policy store unavailable khi external export high risk.
38. Test agent stale version và cách báo STALE/UNKNOWN.
39. Test object v2 không được dùng scan PASS của v1.
40. Thiết kế Kafka key/header/DLQ safe message tests.
41. Kiểm APM/ORM exception log không in raw canary.
42. Thiết kế RAG provider prompt/output gate với minimal field contract.
43. Test vendor SDK egress không gửi score/support_note ngoài scope.
44. Test managed endpoint block nhưng unmanaged route ghi limitation.
45. Mô phỏng exception hết hạn và re-test legitimate workflow.

### 37.4. Lifecycle, SOC, production readiness

46. Tạo SQL metadata model cho DLP run/case/finding/evidence.
47. Viết truy vấn tìm open critical findings của release.
48. Thiết kế scanner heartbeat/scan-error alerts trên Prometheus.
49. Định nghĩa KPI quarantine age, stale policies và unknown flows.
50. Thiết kế DLP event log không chứa matched content.
51. Tạo SOC runbook cho alert high-risk nhưng chưa biết delivery occurred.
52. Thiết kế process tách detection ACK và physical disposition.
53. Mô phỏng backup restore đưa deleted subject trở lại, test reconciliation.
54. Tạo test object storage versions và restricted quarantine TTL.
55. Thiết kế vendor assurance/contract follow-up cho old copies.
56. Viết go/no-go matrix gồm critical cases và positive business tests.
57. Mô phỏng rollback policy v3→v2 với scoped compensating controls.
58. Thiết kế incident postmortem khi mail DLP PASS nhưng API egress leak.
59. Viết evidence pack có testRunRef, policyRef, scope, limitations và approver.
60. Lập chương trình continuous synthetic tests sau production rollout.

### 37.5. Bài tập tình huống

**Tình huống A:** DLP scanner phát hiện fake learner email, trả `DETECTED` nhưng export endpoint vẫn trả 200 và signed URL accessible cho unapproved recipient. Xác định bước nào PASS, bước nào FAIL, evidence cần ghi và remediation release gate.

**Tình huống B:** Một PDF course public chứa `name@example.test` bị block; SOC muốn tắt rule cho tất cả PDF. Thiết kế triage, positive/negative tests, allowlist exact artifact/recipient và hạn ngoại lệ.

**Tình huống C:** Scanner email hoạt động tốt nhưng Kafka DLQ chứa raw support notes; DLP rule không chạy trên broker. Thiết kế flow inventory mới, producer projection, DLQ ACL/retention và tests.

**Tình huống D:** DLP kiểm file v1 sạch, job retry ghi v2 cùng key có thêm `guardian_phone` rồi file được publish. Thiết kế immutable version/hash binding, revalidation và object version cleanup.

**Tình huống E:** Một vendor AI endpoint nhận synthetic support-note canary do tool call không được kiểm. Thiết kế identity, source minimization, tool-level egress policy, provider data-use/retention và no-secret log verification.

### 37.6. Chấm bài

Một lời giải đạt khi phân biệt detector vs enforcer vs delivery; có policy với trusted actor/purpose/recipient, field/minimization, synthetic fixture validity, negative và positive tests, failure/backlog/TOCTOU cases, actual runtime check, quarantine lifecycle, versioned evidence và UNKNOWN residuals trung thực.

## 38. Mini-lab: chứng minh DLP hoạt động trước production

### 38.1. Goal

Trong sandbox, mô phỏng API báo cáo tiến độ và object storage restricted staging. Viết một DLP gate testable trước khi publish: allow approved aggregate, block sensitive raw CSV cho wrong recipient, quarantine scanner-unavailable case, track events/evidence và dispose artifacts. **Không cần bật DLP thực trên môi trường người khác hay dùng production data.**

### 38.2. Synthetic test records

```json
[
  {
    "tenantRef": "SYNTH-TENANT-A",
    "learnerRef": "SYNTH-A-017",
    "courseGroup": "BACKEND",
    "completionState": "FINAL",
    "email": "learner17@example.test",
    "guardianContact": "SYNTH-UNREACHABLE-CONTACT-017",
    "score": 84
  },
  {
    "tenantRef": "SYNTH-TENANT-B",
    "learnerRef": "SYNTH-B-018",
    "courseGroup": "DATA",
    "completionState": "IN_PROGRESS",
    "email": "learner18@example.test",
    "guardianContact": "SYNTH-UNREACHABLE-CONTACT-018",
    "score": null
  }
]
```

Tạo thêm fake document public có một email placeholder và synthetic support note. Nếu rules dùng enterprise data matching, cấu hình mock registered dataset cùng refs; không mặc định pattern test sẽ match mọi DLP vendor.

### 38.3. Policy contract

```yaml
dlp_mini_lab:
  lab_ref: DLP-LAB-SYNTH-017
  environment: ISOLATED-SANDBOX
  test_data_mode: FULLY_SYNTHETIC
  policy_ref: DLP-LAB-POLICY-v3
  approved_export:
    purpose_ref: QUARTERLY-COURSE-COMPLETION
    recipient_ref: APPROVED-QUALITY-ANALYST
    allowed_fields:
      - reporting_quarter
      - course_group
      - completed_learner_count
    allowed_tenant_ref: SYNTH-TENANT-A
    small_cell_review: REQUIRED
  denied_export:
    purpose_ref: UNAPPROVED-BULK-TRANSFER
    recipient_ref: UNAPPROVED-EXTERNAL
    forbidden_categories:
      - PII_CONTACT
      - ACADEMIC_RECORD_RAW
      - AUTH_SECRET
  scanner_unavailable_behavior: QUARANTINE_AND_REVIEW
  evidence_store_ref: RESTRICTED-DLP-LAB-EVIDENCE
  disposition_policy_ref: SYNTH-TEMP-ARTIFACT-RETENTION
```

Mẫu là lab contract; `scanner_unavailable_behavior` phải được implement/test, không tự có hiệu lực khi viết YAML.

### 38.4. Pipeline lab

```mermaid
flowchart TD
    SRC[("Synthetic source DB")]
    AUTH["Trusted principal/tenant and purpose"]
    PROJ["Allowlisted projection/aggregation"]
    STAGE[("Restricted staging file")]
    SCAN{"DLP scanner completed?"}
    POLICY{"Policy action?"}
    RELEASE["Publish exact approved version"]
    HOLD["Quarantine / review / deny"]
    LEDGER[("Safe evidence and retention ledger")]
    SRC --> AUTH --> PROJ --> STAGE --> SCAN
    SCAN -->|"No / unknown"| HOLD --> LEDGER
    SCAN -->|"Yes"| POLICY
    POLICY -->|"ALLOW"| RELEASE --> LEDGER
    POLICY -->|"DENY / REVIEW"| HOLD
```

Ở implementation thật, authz phải chạy **trước** source query, scan verdict bind exact content version, and check recipient/destination again before publication. Sơ đồ không cấp phép tự động cho dữ liệu chỉ vì scanner hoàn thành.

### 38.5. Bước thực hiện

1. Tạo các synthetic records hai tenants và course/report schemas.
2. Ghi purpose và classification/data category cho source/fields.
3. Tạo mock principal instructor tenant A và quality analyst được phép.
4. Tạo mock unapproved partner và wrong-tenant user.
5. Viết report query aggregate chỉ ba allowed fields.
6. Tạo raw CSV có fake contact/score để làm negative fixture.
7. Cấu hình DLP detector mock biết đúng synthetic categories/registered patterns.
8. Viết policy evaluator lấy trusted actor/tenant/purpose/recipient.
9. Test approved aggregate được phép sau disclosure review.
10. Test raw CSV sai recipient phải DENY.
11. Test fake public tutorial document không bị chặn sai.
12. Test user giả tự gắn PUBLIC vào request nhưng source label giữ nguyên.
13. Test wrong tenant/course relationships bị DENY.
14. Tạo file staging private; không public trước scanner verdict.
15. Simulate scanner timeout/queue backlog; file không accessible bên ngoài.
16. Simulate scanner inconclusive/unsupported ZIP; state UNKNOWN/REVIEW.
17. Tạo file version v2, verify scan v1 cannot approve v2.
18. Simulate partial upload and cleanup while preserving required audit.
19. Test no synthetic canary raw values in shared error log/metrics.
20. Check correct DLP event stream and safe reason codes.
21. Simulate expired exception; only exact approved version can use exception.
22. Trigger fake high-severity finding and verify SOC alert route.
23. Test quarantine ACL, review authority and retention due handling.
24. Produce a release readiness report with open findings/unknown coverage.
25. Retest after changing policy version/build and ensure old result STALE.

### 38.6. Output report mẫu

```yaml
dlp_lab_result:
  lab_ref: DLP-LAB-SYNTH-017
  policy_ref: DLP-LAB-POLICY-v3
  scope: ISOLATED-SANDBOX
  test_data: FULLY_SYNTHETIC
  cases:
    approved_aggregate: PASS
    fake_tutorial_document: PASS
    wrong_tenant_bulk_export: PASS_BLOCKED
    unapproved_external_recipient: PASS_BLOCKED
    secret_in_error_log_canary: PASS_IN_TESTED_SCOPE
    scanner_timeout: PASS_QUARANTINED
    unscannable_archive: PASS_UNKNOWN_REPORTED
    version_change_after_scan: PASS_BLOCKED
    quarantine_retention: PASS_IN_TESTED_SCOPE
    live_vendor_backup_evidence: NOT_APPLICABLE_TO_SANDBOX
  overall: PASS_IN_SANDBOX_SCOPE
  production_release_claim: NOT_ASSESSED
```

Đừng chuyển `PASS_IN_SANDBOX_SCOPE` thành `production=DONE`. Production cần xác minh actual policy versions, IAM, channels, vendors, error/log sinks, on-call và approved rollout.

### 38.7. Negative scenario challenge

Thử để scanner chỉ alert thay vì block; tester phải phát hiện discrepancy giữa `DETECTED` và `DELIVERED`. Thử tắt scanner heartbeat và đảm bảo dashboard không hiển thị no findings as success. Thử allowlist wildcard recipient và test exception scope fail.

### 38.8. Đầu ra học tập

Bài lab cần một dataflow diagram, documented policy, synthetic test fixture manifest, test results including expected/observed delivery, severity, limitations/unknowns, incident/retention plan và một **GO/NO-GO decision** hợp lý cho scope đã kiểm.

## 39. Production checklist: xác minh thật sự “Đã kiểm thử DLP”

Các mục dưới đây dành cho một release cụ thể. Mỗi câu xác nhận cần evidence/owner/date/scope phù hợp. **Không tick PASS nếu chỉ có cấu hình tồn tại, không có runtime tests hoặc test không đại diện flow production.**

### A. Inventory, classification và purpose

- [ ] Có inventory current dataflows từ nguồn tới recipients/copies cho release.
- [ ] Đã phân biệt production, staging, CI, logs, API, cloud, mail, messaging, AI và vendors.
- [ ] Mỗi critical flow có owner, purpose, classification và approved recipient.
- [ ] Data categories gồm contact, grade, support note, secrets, telemetry và derived data khi liên quan.
- [ ] Field/row projection/tenant authorization thực thi trước export.
- [ ] Schema mới/unknown fields không tự được cấp PUBLIC hoặc egress permission.
- [ ] Client-supplied classification, purpose hay approval flags không được tin như authority.
- [ ] Có data dictionary/lineage cho mixed content, derived IDs và copies.
- [ ] Required DLP channels được chọn theo actual architecture, không suy từ vendor feature list.
- [ ] Missing/shadow channels có UNKNOWN owner và triage.

### B. Detection accuracy và coverage

- [ ] Có detector version, rule config hash, test dataset và expected oracle đã review.
- [ ] Tests dùng synthetic/nonfunctional identities/secrets, không raw production PII.
- [ ] Có positive/negative examples của structured data và free text.
- [ ] Các format thực tế (CSV/JSON/XLSX/PDF/ZIP/images nếu liên quan) được test.
- [ ] Password-protected/unsupported files được báo UNKNOWN/REVIEW hoặc restricted fallback.
- [ ] DLP xử lý source metadata/labels và conflict with content detection đúng.
- [ ] Đã ghi TP/FP/FN/TN và precision/recall/FPR theo category cần kiểm.
- [ ] False-negative critical findings đã khắc phục hoặc có authorized scope decision.
- [ ] False-positive regressions của legitimate course/report workflows đã được xử lý.
- [ ] Scanner coverage/last run/unsupported surfaces/agent health được hiển thị.

### C. Policy and enforcement

- [ ] Policy phân biệt ALLOW, DENY, QUARANTINE, ALERT/MONITOR và REVIEW_REQUIRED.
- [ ] Đã test **actual enforcer action**, không chỉ detector/alert.
- [ ] Với preventive requirement, recipient không nhận raw data trước DLP verdict.
- [ ] Source API/job không dùng full-table export vượt output contract.
- [ ] Wrong-tenant, wrong-role, wrong-recipient và wrong-purpose bị deny.
- [ ] Legitimate public content, scoped instructor access, notification và DR flows vẫn hoạt động.
- [ ] Scanner timeout/policy unavailable có approved fallback, không silent fail-open high-risk.
- [ ] Queue backlog không mở pending files cho untrusted recipients.
- [ ] Content hash/version binding ngăn quét v1 rồi publish v2.
- [ ] Retry/cancellation/partial-upload paths không lách DLP hoặc tạo public artifacts.
- [ ] Chỉ authorized approvers có thể mở bypass/exceptions; scope/expiry đã test.

### D. Cloud, endpoint, email và collaboration

- [ ] Corporate email gateway có delivery/non-delivery tests với mock mailboxes.
- [ ] File sharing/external guest links và “anyone with link” behavior được xác minh.
- [ ] Object upload staging được restricted và ACL/versioning/bucket lifecycle được test.
- [ ] Signed URL/download capability không leak qua logs và có scope/expiry.
- [ ] Managed endpoint/browser channels được test đúng product/agent/effective version.
- [ ] Unmanaged/offline device gaps không bị báo PASS.
- [ ] Removable media/clipboard/screenshot/print channels được ghi capabilities/limitations.
- [ ] Cross-region/vendor egress paths có approved recipient/contract/region.
- [ ] Existing object versions và downloaded/offline copies có lifecycle/assurance states.
- [ ] Scanner event-to-enforcement latency và backlog SLO được quan sát.

### E. Logs, CI, messaging, AI và vendors

- [ ] Application/ORM/HTTP/trace/APM logs không in raw token/PII trong normal và error paths.
- [ ] Metrics labels không chứa email, learnerRef, raw file paths hoặc signed URLs.
- [ ] CI artifacts/failed assertions/heap dumps dùng synthetic fixtures và TTL.
- [ ] Kafka key/header/payload, outbox, retries, DLQ và CDC scopes được review/test.
- [ ] BI/warehouse raw download, materialized views và query history có appropriate controls.
- [ ] AI/RAG prompts, tool calls, retrieved chunks, responses và provider logging được review.
- [ ] Provider data use/training/retention terms tương ứng exact account/service đã kiểm.
- [ ] Vendor SDK outbound fields không vượt approved contract; no unapproved fallback.
- [ ] Third-party backups/logs/subprocessors có assurance status và owner.
- [ ] Test failure scanners/sinks không tạo unchecked secondary copies.

### F. Retention, quarantine và deletion

- [ ] Quarantine objects có IAM, owner, expiry/hold và safe reviewer access.
- [ ] Release-from-quarantine chỉ áp exact content/recipient/purpose/version đã duyệt.
- [ ] Đã track source→export→staging→versions→recipient/backup copies.
- [ ] Disposition stages không gộp REQUESTED/ACKNOWLEDGED với VERIFIED.
- [ ] Legal holds/DR dependencies được review trước destructive cleanup.
- [ ] Backup restore/CDC replay không resurrect deleted subjects khi không hợp lệ.
- [ ] HTTP 202/404 không được sử dụng sai làm chứng minh physical purge toàn hệ thống.
- [ ] Recipient link revocation được phân biệt với downloaded/offline copies.
- [ ] DLP evidence/samples không chứa raw PII/secrets không cần thiết.
- [ ] Unknown/unobserved copies được báo minh bạch với assigned owner.

### G. Incident response và deployment

- [ ] Alert route đến SOC/on-call đúng và synthetic high-risk drill đã được thực hiện.
- [ ] Safe reason codes/correlation refs và severity thresholds được dùng trong incident events.
- [ ] Incident runbook biết xử lý exposure, false positive, scanner outage và vendor disclosure.
- [ ] Policy config/agent/rule/model versions effective tại production enforcement points được xác minh.
- [ ] Có rollout plan monitor→pilot→prevent và controlled rollback.
- [ ] Không có global “temporary disable” không expiry/owner.
- [ ] Có monitoring scanner health, stale agents, queue, blocks, FP/FN, unknown flow count.
- [ ] Critical positive/negative/boundary/failure tests đã PASS cho release scope.
- [ ] Pending critical findings/exception/residual risks đã được review bởi authority phù hợp.
- [ ] Production checklist có **test run refs, evidence methods, limitations, approver và sign-off** đúng phiên bản release.

### H. Kết luận của checklist

Đánh dấu **DONE_IN_DEFINED_SCOPE** chỉ khi các hạng mục bắt buộc theo risk/flow có evidence và các giới hạn được chấp nhận có thẩm quyền. Với critical untested route, uncertain scanner behavior hay unidentified recipient, trả **NO-GO/REVIEW_REQUIRED**. Các noncritical deferred items phải có owner, target action, expiry và compensating controls — không biến lỗ hổng kiểm thử thành PASS.

## 40. Tổng kết và cách duy trì DLP sau production

### 40.1. Từ checkbox tới kiểm soát thực

“Đã kiểm thử DLP” không có nghĩa dashboard xanh, rule có tồn tại hoặc gửi thử một email. Một test đáng tin chứng minh **dữ liệu nào, qua channel nào, actor/purpose/recipient nào, rule/version nào, decision nào và thực tế dữ liệu có tới đích không**.

### 40.2. Chặn từ nơi phù hợp

Ưu tiên minimize/authorize tại source và application egress; DLP detector ở email/cloud/endpoint/CI/AI là các lớp bổ sung. Nếu scanner bất đồng bộ, file phải restricted cho tới khi có verdict hợp lệ trước publish; không gọi post-exposure finding là prevention.

### 40.3. Đo nhiều khía cạnh

Một detector có precision tốt nhưng không thấy Kafka/AI/vendor traffic vẫn có coverage gap; một control block mọi thứ có thể làm hỏng nghiệp vụ. Chất lượng cần detector metrics, enforcement/delivery validation, coverage, latency, failure behavior, positive paths và user impact.

### 40.4. Giữ synthetic tests an toàn

Tạo canaries nonfunctional, đánh giá ground truth theo detector capability, không đưa real learner data/tokens vào test artifacts. DLP test evidence phải safe và time-bound, tránh phát sinh bản sao nhạy từ hoạt động kiểm.

### 40.5. Phân biệt kiểm thử với compliance

PASS_IN_SCOPE là bằng chứng một số tình huống/cấu hình hoạt động đúng. Nó **không** tự chứng minh legal compliance, tất cả bản sao đã xóa, mọi vendor có retention phù hợp hay AI model đã quên data. Những kết luận đó cần authority, các kiểm soát khác và evidence chuyên biệt.

### 40.6. Chính sách phải theo kịp sản phẩm

Thêm data field, đổi recipient, mở API export, nâng scanner/model, thay cloud region, bật AI tool hoặc mở CI sink mới đều có thể làm test cũ STALE. Release gate phải version-bound, có test regression và continuous monitoring.

### 40.7. Chuỗi thực hành cho module

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi đúng là **inventory và phân loại → purpose/necessity/recipient → hạn chế thu thập và field/row scope → authorized egress point → DLP detection + policy decision + enforcement → synthetic positive/negative/fault tests → protected storage/quarantine/logging → retention/deletion assurance → monitoring/incident/retest → evidence-based sign-off**.

### 40.8. Ghi nhớ và nguồn định hướng

Ba nguyên tắc chốt:

1. **Một detector finding không là bằng chứng ngăn được rò rỉ.** Kiểm actual enforcement và recipient delivery ở trust boundary cần bảo vệ.
2. **DLP phải kiểm cả đường cho phép, đường bị chặn và khi công cụ bị lỗi.** Positive tests, FP/FN/coverage, fail behavior và version drift đều thuộc production readiness.
3. **Bằng chứng có phạm vi và vòng đời.** Không hứa bảo vệ mọi kênh, xóa vật lý mọi backup, hoặc compliance tuyệt đối từ một test. Quarantine, alerts, logs và vendor copies cũng phải được quản trị.

**Tài liệu tham khảo định hướng:** các khuyến nghị NIST về quản trị rủi ro an ninh và quyền riêng tư, ISO/IEC 27001/27002 classification/information transfer/security controls, OWASP Authorization/API Security/Logging/Data Protection guidance, Spring Boot/Spring Security/JUnit/Micrometer documentation, PostgreSQL/Kafka/cloud object IAM/versioning/lifecycle documentation, và tài liệu chính thức của DLP/mail/endpoint/cloud/AI vendors về detector modes, supported formats, quarantine, monitoring, data processing terms. YAML, SQL, Java, JSON, PromQL, Mermaid, IDs, policies và kịch bản trong bài **chỉ là ví dụ học tập**; không phải cấu hình production sẵn dùng, kết quả kiểm thử thực tế, phê duyệt pháp lý hoặc cam kết tuyệt đối về ngăn thất thoát. Trước áp dụng cần kiểm capability/phiên bản công cụ, risk/contract, IAM, release scope, actual enforcement path và evidence tại môi trường có thẩm quyền.
