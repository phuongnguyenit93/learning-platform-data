# Kiểm tra encrypted coverage

## 1. Mục tiêu: chứng minh dữ liệu được mã hóa ở đúng nơi

**Encrypted coverage** là mức độ mà **những tài sản và luồng dữ liệu thuộc phạm vi yêu cầu mã hóa thực sự được bảo vệ bằng các cơ chế mã hóa phù hợp**, có cấu hình, quyền khóa và bằng chứng kiểm chứng đủ tin cậy. Mục tiêu không chỉ trả lời “hệ thống đã bật encryption chưa?”, mà còn kiểm tra **dữ liệu nào, bản sao nào, nơi nào, khi nào, ở ranh giới tin cậy nào, bằng khóa và quyền nào**, cùng các trường hợp ngoại lệ chưa được khắc phục.

Một bucket có cờ encryption mặc định nhưng chứa bản export cũ được tạo trước khi bật chính sách, một database bật TDE nhưng ứng dụng ghi nguyên payload vào log, hoặc một API dùng HTTPS nhưng gửi dữ liệu sai đối tác đều là lý do phải xem lại khái niệm **coverage**. Có mã hóa ở một lớp không có nghĩa **toàn bộ đường đi và mọi bản sao** đã được bảo vệ.

Bài **“Kiểm tra encrypted coverage”** thuộc chương **Encryption** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trên toàn bộ vòng đời. Bài này đặt mã hóa trong toàn bộ hệ thống dữ liệu ấy: **nếu không cần tạo bản sao, tốt nhất đừng tạo; nếu cần giữ hoặc truyền, phải chọn kiểm soát thích hợp và chứng minh nó có hiệu lực**.

**Tình huống mở đầu:** một công ty báo cáo “100% dữ liệu khách hàng đã mã hóa” vì cơ sở dữ liệu production được bật encryption at rest. Sau kiểm kê, nhóm Security phát hiện file CSV export trên máy nhân viên, DLQ giữ nguyên message, các prompt AI được ghi vào APM, snapshot cũ không rõ key owner, endpoint nội bộ không bắt buộc TLS và một index vector nằm ở môi trường test. Tuyên bố 100% có thể đúng **trong phạm vi database production**, nhưng **không đúng với toàn bộ dữ liệu khách hàng**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **encryption enabled, encryption applied, encryption verified, coverage và hiệu quả kiểm soát**.
2. Xác định **mẫu số kiểm kê** theo record class, dữ liệu nhạy cảm, môi trường, vùng xử lý, điểm lưu và luồng truyền.
3. Liên kết **classification label, category, purpose, data minimization và encryption requirement** mà không quy thời hạn giữ theo nhãn.
4. Thu thập bằng chứng từ **configuration, inventory, KMS/IAM, storage/object version, network/runtime và bài kiểm thử**.
5. Tính **coverage đủ điều kiện** theo asset, flow, copy và mức độ rủi ro; báo rõ UNKNOWN, EXCEPTION, NOT_APPLICABLE.
6. Đánh giá database, object, backup, cache, queue, log, AI/RAG, file export, client/offline và đối tác.
7. Xây policy-as-code, mã giả scanner, ma trận negative tests, kế hoạch xử lý lỗ hổng và bằng chứng audit.
8. Tránh các tuyên bố sai như “TLS là end-to-end”, “mã hóa at rest đồng nghĩa không thể rò rỉ” hoặc “key rotation tự mã hóa lại mọi bản cũ”.

## 2. Bản chất của coverage: phạm vi, yêu cầu và bằng chứng

Coverage là một **kết luận có phạm vi**, không phải một boolean tổng quát. Cần tách:

| Thuật ngữ | Ý nghĩa | Vì sao chưa đủ? |
| --- | --- | --- |
| **Declared encryption** | Tài liệu/chủ hệ thống tuyên bố dùng mã hóa | Có thể thiếu triển khai, sai tài sản hoặc lỗi cấu hình |
| **Configured encryption** | Nền tảng có cờ/chính sách encryption | Có thể chỉ áp với object mới hoặc một storage tier |
| **Applied encryption** | Tài sản cụ thể thực sự đang được mã hóa | Chưa biết key, quyền decrypt hoặc bản copy |
| **Verified encryption** | Có bằng chứng kiểm tra được thuật toán/đường lưu/đường truyền theo yêu cầu | Có thể vẫn tồn tại đường rò plaintext khác |
| **Protected data flow** | Điểm nguồn, kênh, endpoint, identity và mục đích phù hợp | Bên nhận sau giải mã có thể dùng sai mục đích |
| **Effective confidentiality** | Khả năng truy cập trái phép đã được hạn chế trong threat model | Không tự chứng minh bằng một câu “encrypted=true” |

### 2.1. Coverage không đồng nghĩa effectiveness

Một ổ đĩa được mã hóa có thể chống đọc trực tiếp khi ổ bị đánh cắp nhưng **không chặn ứng dụng đang chạy** trả plaintext cho kẻ gọi API trái phép. Một object có encryption server-side vẫn có thể được tải qua signed URL bị phát tán. Vì vậy báo cáo encrypted coverage phải được trình bày cùng **authorization, key separation, minimization và data lifecycle**.

### 2.2. Đơn vị phân tích

Không nên chỉ đo “bao nhiêu hệ thống bật encryption”. Các đơn vị cần xét:
- **Asset/record class:** loại dữ liệu có mục đích, nhãn, owner và retention.
- **Storage instance/copy:** database, object, file, cache, log, replica, snapshot, index.
- **Flow/edge:** đường truyền cụ thể giữa hai principal/endpoint, protocol, nơi termination.
- **Field/content:** trường nhạy cảm nằm trong record hoặc tài liệu mixed-content.
- **Key domain:** tập asset được bảo vệ bởi khóa/quyền thực tế.
- **Time window:** chính sách và cấu hình có hiệu lực tại thời điểm nào.

Một báo cáo chỉ ghi “80/100 database” có thể bỏ qua 2.000 bucket, 30 queue và export tạm. Mẫu số phải theo **scope được tuyên bố**, kèm giới hạn còn thiếu.

## 3. Data classification xác định yêu cầu, không tự bật encryption

Một taxonomy minh họa gồm PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED. Các tag như **personal_contact, identity_document, financial_record, authentication_secret, health_context, derived_sensitive** bổ sung yêu cầu cho loại dữ liệu cụ thể. Không có chuẩn toàn cầu nói “nhãn nào dùng chính xác bao nhiêu bit hoặc bao nhiêu năm”.

| Label/category | Yêu cầu kiểm tra minh họa | Sai lầm cần tránh |
| --- | --- | --- |
| **PUBLIC đã phát hành** | Tính toàn vẹn, nguồn gốc, bảo vệ bản gốc/draft; encryption theo policy hạ tầng | Cho rằng mọi bản source/draft đều public |
| **INTERNAL** | Mã hóa lưu trữ và kênh phù hợp môi trường, IAM | Chỉ TLS ngoài internet còn internal HTTP |
| **CONFIDENTIAL / personal_contact** | At-rest/in-transit, giới hạn decrypt theo purpose, copy inventory | TDE của DB được coi bảo vệ cả CSV xuất |
| **CONFIDENTIAL / financial_record** | Key/domain, integrity, audit và control cho export/backup | Đọc mọi giao dịch chỉ vì service có key |
| **RESTRICTED / identity_document** | Xác minh key custody, isolation, nơi plaintext, dẫn xuất OCR/preview | Mã hóa ảnh gốc nhưng để transcript ở log |
| **RESTRICTED / authentication_secret** | Secret manager/credential controls, không phát vào log, AI, event không cần | Mã hóa một secret bị hardcode rồi cho mọi workload decrypt |
| **UNKNOWN/REVIEW_REQUIRED** | Bảo vệ tạm theo rule thận trọng, không cấp quyền rộng | Nhãn chưa xác minh được tự coi INTERNAL/PUBLIC |

**Cùng nhãn có thể có yêu cầu khác nhau** theo tenant, purpose, dữ liệu có được chia sẻ ra ngoài, retention và nguy cơ của hệ thống. Một cờ có nhãn CONFIDENTIAL trên file không chứng minh file đã được mã hóa hoặc người nhận có quyền decrypt.

### 3.1. Retention là quyết định độc lập

Một object RESTRICTED dùng tạm và hồ sơ CONFIDENTIAL cần giữ theo nghĩa vụ có thể có retention khác nhau. Encrypted coverage đánh giá **trạng thái bảo vệ trong lúc lưu/truyền**; retention quyết định **có tiếp tục giữ hay không**. Không cho phép giữ dữ liệu vô thời hạn với lý do “đã mã hóa”, cũng không xóa hồ sơ bắt buộc chỉ để làm đẹp mẫu số coverage.

### 3.2. Data minimization giúp giảm phạm vi kiểm tra

Nếu một event chỉ cần trạng thái giao hàng thì không nên đưa số điện thoại vào payload. Loại dữ liệu thừa **giảm bản sao cần mã hóa, quyền giải mã và diện tích rủi ro**. Việc xóa bản sao phải có căn cứ và kiểm chứng; không được **giấu asset còn tồn tại** khỏi inventory để tăng tỷ lệ coverage.

## 4. Kiểm kê nguồn và bản sao trước khi tính tỷ lệ

Một encrypted coverage audit bắt đầu bằng **data map** và asset inventory. Cần liệt kê cả những điểm lưu không thường xuất hiện trong sơ đồ database chính.

| Nhóm | Điểm có thể chứa dữ liệu | Vấn đề cần kiểm tra |
| --- | --- | --- |
| **Dữ liệu nguồn** | Relational DB, NoSQL, file share, object store | Encryption từng resource/table/object/volume, key owner |
| **Bản sao đồng bộ** | Replica, CDC, read model, ETL staging | Phương thức encrypt trên đường truyền và nơi lưu đích |
| **Bản sao bất đồng bộ** | Broker, retry, DLQ, outbox, stream state | Encryption tại broker, consumer, payload/headers/keys |
| **Tăng tốc truy vấn** | Redis, CDN, browser cache, search index | Plaintext sau decrypt, tenant scope, TTL |
| **Quan sát** | HTTP logs, traces, APM, error tracking, session replay | Có thu raw payload/token không, log store và agent |
| **Tài liệu dẫn xuất** | Thumbnail, OCR, transcript, preview, redacted file | Label thực tế và encryption từng bản |
| **AI/RAG** | Prompt, response, embedding, vector index, memory, feedback | Có raw PII, retention, provider và quyền truy xuất |
| **Phân tích** | Warehouse, BI extract, query result cache, notebook | Data movement, export file và key domain |
| **Hậu cần giao tiếp** | Email attachment, downloads, shared links, SFTP | Điểm nhận, khả năng tải plaintext, quyền/expiry |
| **Phục hồi** | Snapshot, backup, archive, tape, cross-region replica | Key versions, vault/region, restore permissions |
| **Thử nghiệm** | Dev/staging, CI artifacts, test fixtures, debug bundles | Production PII bị copy hay synthetic data |
| **Thiết bị cuối** | Mobile/offline, laptop, local SQLite, downloaded PDF | At-rest của thiết bị, quyền, khả năng thu hồi |
| **Bên thứ ba** | SaaS, payment/carrier vendor, AI provider, external analytics | Data fields, nơi xử lý, hợp đồng, evidences và limitations |

### 4.1. Đừng chỉ hỏi owner “có encryption không?”

Nguồn khám phá nên kết hợp:
1. **Inventory/catalog** từ data owner/steward với mục đích/nhãn.
2. **Cloud/infra discovery** ở tất cả account, subscription, region và môi trường trong scope.
3. **IaC/configuration** cho database, bucket, broker, CDN, backup, KMS.
4. **Data flow** từ API/event/SDK, phụ thuộc service, connectors, pipeline.
5. **DLP/scan/sampling có kiểm soát** để phát hiện dữ liệu nhạy cảm trong điểm lưu bỏ sót.
6. **Runtime telemetry** và policy enforcement logs với dữ liệu đã giảm.
7. **Review đối tác** và evidence về bảo vệ bản sao ngoài tổ chức.

Không tùy tiện quét nguyên văn dữ liệu nhạy cảm rồi tập hợp về một scanner không được bảo vệ; công cụ kiểm kê cũng có purpose, permission và retention riêng.

### 4.2. Inventory không hoàn chỉnh phải được báo cáo trung thực

Nếu chưa thể quét một SaaS, archive cũ hoặc thiết bị offline, trạng thái là **UNKNOWN / NOT_ASSESSED** chứ không được tính **ENCRYPTED**. Ghi owner, điểm thiếu, hạn đánh giá, rủi ro và kế hoạch lấy bằng chứng. Thiếu dữ liệu kiểm kê không có nghĩa dữ liệu đó không tồn tại.

## 5. Định nghĩa yêu cầu coverage theo từng asset và luồng

Trước khi đo, phải có **control requirements**. Không thể đánh giá coverage nếu hệ thống không biết tài sản nào **phải** có encryption at rest, transit, application-level hoặc key isolation.

Một control record cần:
- **Control ID/version:** ví dụ REST-ENC, TRANSIT-TLS, RESTRICTED-KEY-ISOLATION, BACKUP-RECOVERY-KEY.
- **Applicability:** asset class, label/category, purpose, environment, trust boundary.
- **Expected configuration:** crypto profile/managed key, endpoint TLS policy, key domain/grants.
- **Evidence requirement:** type, age, source, testing condition.
- **Owner:** người chịu trách nhiệm giải trình tài sản và người thực thi.
- **Severity/SLA:** mức ưu tiên nếu không đạt, có căn cứ từ rủi ro.
- **Approved exception process:** phạm vi, thời hạn, compensating controls và người phê duyệt.

### 5.1. Trạng thái kết luận có ý nghĩa

| Status | Nghĩa |
| --- | --- |
| **VERIFIED_ENCRYPTED** | Đã có bằng chứng phù hợp với rule và scope ở thời điểm kiểm |
| **CONFIGURED_UNVERIFIED** | Cấu hình trông đúng nhưng chưa xác minh instance/data flow cần thiết |
| **NOT_ENCRYPTED** | Bằng chứng cho thấy thiếu cơ chế bắt buộc |
| **MISCONFIGURED** | Có encryption nhưng sai profile, key, scope hoặc điều kiện |
| **UNKNOWN** | Chưa đủ quan sát hoặc evidence hết hiệu lực |
| **NOT_APPLICABLE** | Có lý do chứng minh control không áp dụng cho asset/flow |
| **EXCEPTION_ACTIVE** | Gap chưa giải quyết, được xử lý tạm theo phê duyệt có giới hạn |
| **REMEDIATION_PENDING** | Đã xác định gap và có kế hoạch sửa, chưa đạt |

**EXCEPTION_ACTIVE** không được cộng như VERIFIED. **CONFIGURED_UNVERIFIED** không được tự nâng thành VERIFIED chỉ vì một dashboard hiển thị màu xanh. **NOT_APPLICABLE** phải có rule và owner, không phải lối tắt để bỏ một control khó thực hiện.

### 5.2. Ví dụ rule theo purpose

Tài sản **shipment.contact** thuộc CONFIDENTIAL / personal_contact: at rest ở source store, at rest tại cache chứa raw contact nếu còn cần, in transit tới delivery service, hạn key/decrypt theo tenant, không copy raw vào logs và không gửi BI. Rule có thể yêu cầu **không được tạo cache raw contact**; nếu hệ thống thật sự không tạo cache thì không cần tính nó là “cache encrypted”, nhưng phải có evidence cho việc không tạo.

## 6. Evidence: từ tuyên bố tới kiểm chứng thực tế

Không phải mọi bằng chứng có cùng độ tin cậy.

| Evidence type | Ví dụ | Giá trị và giới hạn |
| --- | --- | --- |
| **Owner attestation** | Owner xác nhận có encrypted storage | Hữu ích nhưng chưa độc lập |
| **Design/IaC review** | Template yêu cầu encryption | Chưa biết drift/runtime hoặc resource đã tạo trước |
| **Control plane inventory** | API trạng thái encryption của bucket/DB/volume | Đáng tin hơn, cần kiểm tra scope/version và permissions |
| **Object/record sampling** | Metadata thực tế của object và các phiên bản | Phát hiện bản cũ; sampling không chứng minh tuyệt đối |
| **KMS/IAM policy evidence** | Grants, key state, key versions, access logs | Không thay application-level authorization |
| **Network config/test** | TLS policy, cert validation, handshake test | Chỉ chứng minh đường/endpoint được test |
| **Runtime negative test** | Reject plaintext endpoint, context mismatch, thiếu permission | Mạnh với kịch bản đã thử, có thể bỏ qua route khác |
| **Backup restore drill** | Restore được bản hợp lệ bằng key/ACL đúng | Quan trọng cho availability và key custody |
| **Independent review/audit** | Đánh giá quyền, data map, deployment | Có scope và thời gian cụ thể, không phải chứng chỉ toàn hệ |
| **Continuous monitoring** | Drift detection, alerts, last-seen test run | Có thể bỏ sót shadow assets |

### 6.1. Evidence freshness

Bằng chứng năm trước có thể không phù hợp khi đã thêm bucket, tenant, provider hoặc key mới. Mỗi evidence nên có **collected_at, validity/freshness rule, source, target ID, environment/region, control version và verification outcome**. Không suy rằng một chứng nhận chung của cloud provider chứng minh toàn bộ **cấu hình của khách hàng và mọi dữ liệu downstream**.

### 6.2. Không để scanner trở thành điểm rò rỉ

Scanner cần quyền đọc **cấu hình và metadata tối thiểu**. Nếu phải đọc nội dung để phát hiện PII, cần workflow riêng: service identity hẹp, xét rủi ro, tránh copy plaintext ra log, hạn sample, deletion và audit. Bằng chứng thường chỉ cần **resource ref, classification, rule ID, observed configuration, verification time và outcome**, không cần copy raw record.

## 7. Threat model giúp xác định coverage sâu bao nhiêu

Encryption coverage phải được gắn với **attacker capability** và ranh giới tin cậy. TDE có thể bảo vệ một bản volume bị lộ nhưng không chặn SQL query qua credential admin. TLS bảo vệ giữa endpoint nhưng không chống endpoint bị chiếm. Client-side encryption có thể bảo vệ khỏi một storage operator nhưng gây phức tạp trong search và key recovery.

| Threat | Điểm kiểm tra coverage |
| --- | --- |
| Snapshot/volume bị copy ngoài quyền | Encryption at rest, key separation và backup IAM |
| Object bị phát public/anonymous | Object authorization, key access và đường GET/caching |
| Service identity bị chiếm | KMS least privilege, per-domain grants, app-level policy |
| Network MITM | TLS peer validation, hostname, version/cipher và trust chain |
| Internal plaintext hop | Service mesh/gateway termination và đường nội bộ tiếp theo |
| Tenant confusion | Key/context binding, per-tenant IAM và record authorization |
| Key mất hoặc bị hủy sai | Dependency map, rotation, backups và restore testing |
| Log ghi raw token/PII | Không log raw, log store encryption/retention |
| AI provider nhận input thừa | Minimization, recipient review, data use/retention |
| Nhãn sai | Verified effective label, conflict review, fail-safe |
| Key material bị lộ | Không log DEK, KMS/HSM custody, incident runbook |
| Dữ liệu bị xóa rồi hồi sinh | Restore ledger và kiểm tra sao lưu/index |

### 7.1. Mã hóa không loại bỏ nhu cầu kiểm tra integrity

Encryption at rest có thể chỉ bảo vệ confidentiality của media; tính toàn vẹn và nguồn gốc phụ thuộc mode, tag, checksum, signature, access control và kiến trúc. Với AEAD, kiểm tra auth tag/AAD là điều kiện quan trọng. Với dữ liệu giao dịch, sự kiện hoặc AI output, **độ chính xác nghiệp vụ** vẫn cần xác minh độc lập.

## 8. Xác định mẫu số: cách tránh “100%” giả

Một tỷ lệ chỉ có nghĩa khi định nghĩa rõ:
1. **Population:** tất cả tài sản/flow nào thuộc kiểm tra?
2. **Control:** encryption at rest, in transit hay một yêu cầu hẹp khác?
3. **Unit:** resource, object version, record class, bytes, path/connection hay copy?
4. **Eligibility:** trường hợp nào thật sự cần control?
5. **Evidence:** trạng thái VERIFIED yêu cầu bằng chứng nào?
6. **Time:** đo tại thời điểm hoặc khoảng nào?
7. **Exclusion:** NOT_APPLICABLE/UNKNOWN/EXCEPTION được báo thế nào?

### 8.1. Công thức coverage cơ bản

Với tập tài sản **R** thực sự thuộc phạm vi một control cụ thể, tỷ lệ verified coverage được tính:

**Verified coverage = số đơn vị đạt VERIFIED_ENCRYPTED / số đơn vị có yêu cầu control trong scope.**

Không tính NOT_APPLICABLE vào mẫu số **chỉ sau khi có căn cứ xác định nó thực sự không thuộc control**. UNKNOWN, NOT_ENCRYPTED, MISCONFIGURED và EXCEPTION_ACTIVE vẫn phải xuất hiện trong báo cáo gap của population yêu cầu control; không được lặng lẽ loại khỏi mẫu số cho đẹp KPI.

### 8.2. Mẫu số theo asset và theo bytes cho kết luận khác nhau

Ví dụ 9.900 object nhỏ được mã hóa và 100 object lớn không mã hóa. **Asset coverage = 9.900/10.000 = 99%** nhưng nếu 100 object lớn chứa 80% raw PII thì **risk exposure rất cao**. Ngược lại, byte coverage có thể bị chi phối bởi video không nhạy cảm và che vấn đề của nhiều file định danh nhỏ. Nên xem đồng thời **asset count, byte exposure, loại dữ liệu và severity**.

### 8.3. Tránh double counting và denominator drift

Một file được copy vào backup, preview và CDN có thể là **bốn đơn vị copy cần quản lý**, nhưng nếu KPI đang đo **logical source assets** thì phải báo riêng độ phủ dẫn xuất. Định nghĩa population theo loại báo cáo, tránh cộng lặp và không loại object do lifecycle vừa xóa nếu việc xóa chưa được xác nhận. Khi thêm một môi trường hoặc provider, mẫu số tăng là dấu hiệu inventory tốt hơn, không tự là chất lượng kém đi.

## 9. Ví dụ tính coverage và cách báo cáo đúng

Giả sử trong một scope cụ thể có 1.000 đơn vị storage/copy **đều thuộc yêu cầu mã hóa at rest**. Kết quả:

| Kết quả | Số đơn vị |
| --- | ---: |
| VERIFIED_ENCRYPTED | 840 |
| CONFIGURED_UNVERIFIED | 60 |
| NOT_ENCRYPTED | 40 |
| MISCONFIGURED | 20 |
| UNKNOWN | 25 |
| EXCEPTION_ACTIVE | 15 |
| **Tổng** | **1.000** |

**Verified coverage = 840 / 1.000 = 84%.** Không báo 90% bằng cách cộng 60 configured chưa kiểm chứng. Không báo 87% bằng cách tự loại 15 exception hoặc 25 unknown khỏi mẫu số. Báo riêng **40 không mã hóa, 20 cấu hình sai, 25 chưa rõ, 15 ngoại lệ**, cùng owner, tác động và hành động tiếp theo.

### 9.1. Có nên dùng điểm trọng số rủi ro?

Có thể tính tỷ lệ có trọng số, ví dụ đơn vị chứa RESTRICTED hoặc nhiều cá nhân có trọng số cao hơn. Nhưng trọng số phải được **phê duyệt, minh bạch, duy trì nhất quán và không thay thế số lượng gap**. Ví dụ 1 asset RESTRICTED chưa mã hóa không thể “chấp nhận” chỉ vì 999 asset INTERNAL đã pass. Luôn hiển thị **critical exceptions và raw counts** bên cạnh điểm tổng.

### 9.2. Coverage tích hợp nhiều loại control

Không cộng ba tỷ lệ at-rest 95%, transit 90%, key-scope 85% rồi tuyên bố “270%” hay “90% toàn diện”. Cần xác định bộ control bắt buộc trên **cùng tài sản/flow**, kiểm tra **tất cả đã đạt** hoặc báo nhiều chiều riêng. Ví dụ một record đạt storage encryption và TLS nhưng key grant cho BI decrypt RESTRICTED vẫn là **gap key-authorization**.

## 10. Kiểm tra encryption at rest cho database

Cần phân biệt các lớp **disk/volume encryption, transparent database encryption (TDE), application/field encryption và backup encryption**.

| Kiểm soát | Cần xác minh | Giới hạn |
| --- | --- | --- |
| **Volume encryption** | Volume/replica/snapshot thực tế, key/domain và state | Query qua DB vẫn có thể nhận plaintext |
| **TDE** | Engine/database hiện hành, datafiles, temp space và bản snapshot | DB operator/application vẫn có thể truy xuất dữ liệu |
| **Column/application encryption** | Field thực sự encrypted trước storage, envelope/algorithm | Có thể ảnh hưởng search/index; nơi decrypt vẫn là rủi ro |
| **Encrypted replication** | At-rest tại replica, transit giữa primary/replica | Key/cert và quyền ở vùng đích có thể khác |
| **Encrypted exports/dumps** | File SQL/CSV/backup dump, nơi lưu và người nhận | TDE của nguồn không tự bảo vệ file export |
| **Encrypted temporary data** | Temp tables, spill, swap, query cache, scratch disk | Dễ bị bỏ qua ở ETL/batch |
| **Database logs** | WAL/binlog, audit, query logs và storage | Query chứa PII dù bảng encrypted |

### 10.1. Checklist xác minh resource

- Đọc **trạng thái encryption từ control plane/engine thực tế**, không chỉ IaC.
- Kiểm tra **từng instance, replica, shard, read replica, snapshot, môi trường và vùng**.
- Kiểm tra key ref, owner, KMS policy và **service identity có quyền decrypt**.
- Xác định **resource tạo trước khi bật default encryption** có cần migration hoặc xác minh riêng.
- Xem export/CDC/log/backup có còn giữ plaintext.
- Kiểm tra dữ liệu có đủ quyền **row/field/tenant** ở tầng ứng dụng.
- Đảm bảo key phiên bản cũ vẫn đọc được bản hợp lệ trong thời gian cần, không hủy sai.

### 10.2. Ví dụ lỗ hổng thường gặp

Một DB đã bật TDE nhưng đội BI dùng query job xuất **toàn bảng khách hàng** ra file không mã hóa tại thư mục tạm. DB control có thể PASS, nhưng **derived-export control FAIL** và use case phân tích có thể còn lỗi minimization/purpose. Cần sửa data flow, không đổi dashboard trạng thái TDE để che lỗ hổng.

## 11. Object storage, file, preview và phiên bản

Object storage thường có cơ chế mã hóa mặc định, key managed/service managed/customer managed và metadata cho từng object. Kiểm tra coverage cần xét **actual objects và versions**, không chỉ cấu hình của bucket.

| Điểm kiểm tra | Câu hỏi |
| --- | --- |
| **Default bucket encryption** | Áp cho object mới theo cấu hình hiện hành? |
| **Existing objects** | Object tạo trước khi đổi policy có được bao phủ không? |
| **Noncurrent versions** | Phiên bản cũ có encryption/key khác hay raw content không? |
| **Replicas/cross-region** | Mã hóa tại đích, key region và quyền restore thế nào? |
| **Multipart/upload staging** | Tệp tạm và điểm nhận có cơ chế an toàn phù hợp? |
| **Preview/thumbnail/OCR** | Các bản dẫn xuất được phân loại và mã hóa riêng chưa? |
| **Presigned URL/CDN** | Dữ liệu có thể bị tải/cached bởi người ngoài scope không? |
| **Object metadata** | File name, tag, key alias, EXIF có chứa PII ngoài ciphertext không? |
| **Archive/lifecycle** | Bản chuyển tier có key/retention phù hợp? |
| **Delete marker** | Có còn object versions, bản sao hoặc backup hợp lệ? |

### 11.1. Default encryption không đồng nghĩa historical re-encryption

Không khẳng định mọi object cũ được mã hóa theo key policy mới chỉ vì bật một setting ở bucket. Semantics cụ thể thay đổi theo nền tảng; cần dùng **API thực tế và evidence theo object/version**, hoặc một quy trình migration được duyệt. Nếu object bị nâng nhãn RESTRICTED nhưng vẫn under KEK rộng, phải đánh giá rewrap/re-encryption cùng quyền cũ.

### 11.2. Nội dung file không chỉ là phần hiển thị

PDF có thể chứa text layer, attachment, metadata và lịch sử; DOCX có comment/track changes; XLSX có hidden sheets; ảnh có EXIF/GPS. Một file “redacted” nhưng vẫn chứa plaintext trong layer ẩn **vẫn cần control tương ứng**. Kiểm tra encryption coverage không thay **content scanning và redaction verification**.

## 12. Message broker, event, queue, retry và DLQ

Một queue có thể bật encryption at rest ở broker nhưng vẫn chứa **message body, headers, routing key, trace metadata** nhạy cảm. Với nhiều consumer, quyền decrypt của broker không thay **consumer authorization** hoặc giới hạn data flow.

Cần kiểm tra:
1. Broker/topic/queue/stream at-rest encryption theo resource, vùng và cấu hình.
2. TLS hoặc kênh có bảo vệ thích hợp giữa producer–broker–consumer.
3. Quyền publish/subscribe và **service identity của mỗi consumer**.
4. Payload tối thiểu theo purpose; không serialize toàn bộ CustomerEntity.
5. DLQ/retry/outbox/state store có cùng cơ chế bảo vệ và **retention riêng**.
6. Replay có thể phát dữ liệu cũ cho consumer không còn quyền; phải revalidate khi cần.
7. Broker export/debug UI, admin API, monitoring và log có thể hiện plaintext.
8. Stream compaction/tombstone không đồng nghĩa mọi bản vật lý biến mất ngay.
9. Consumer lưu bản copy ở storage khác phải có control và evidence riêng.
10. Đối tượng test/dev không được tự nhận raw production messages.

### 12.1. Nếu không cần raw field, không nên mã hóa nó để phát rộng

Giả sử hệ thống giao nhận chỉ cần biết **đơn chuyển trạng thái DELIVERED**. Một event mang số điện thoại, địa chỉ và lịch sử mua được mã hóa at rest trên broker vẫn vi phạm ý định **minimization** nếu consumer nhận rồi giải mã. Đổi event contract sang **shipment_ref + status + version** là giải pháp tốt hơn chỉ bổ sung key.

## 13. Cache, CDN, search, vector index và query results

Cache là điểm thường bị bỏ qua vì nhóm sản phẩm xem nó là “tạm”. Nhưng **tạm** không có nghĩa được miễn phân loại, encryption, quyền và TTL.

| Thành phần | Phân tích cần thực hiện |
| --- | --- |
| **Redis/Memcached cache** | At-rest thực tế, TLS client connection, memory eviction, snapshot, quyền đọc |
| **CDN edge cache** | Nội dung nào được cache, nơi đặt edge, TTL, token/link và purge |
| **Browser cache/service worker** | Plaintext local, private/no-store headers, offline retention |
| **Search index** | Full text và snippet có PII, encryption, ACL và derived label |
| **Vector database** | Embedding, chunk metadata, index replication, tenant isolation |
| **BI query cache** | Query result có raw record/group nhỏ, nơi lưu và TTL |
| **Distributed session store** | Token/session secret, encryption, cookie security, revocation |
| **Machine learning feature store** | Feature có thể liên kết cá nhân, purpose và lifecycle |

### 13.1. Encryption at rest không chặn cache leak giữa tenant

Cache trả response được giải mã cho user B từ kết quả cache của user A vẫn là lỗi **authorization/cache key** dù storage volume được mã hóa. Với tài sản nhạy cảm, cache key và policy phải xét **principal, tenant, action, label/purpose/version**, hoặc không cho shared cache khi khó kiểm soát.

### 13.2. Search và vector index là tài sản dẫn xuất

Document gốc RESTRICTED được mã hóa tốt nhưng các chunk plaintext và metadata đi vào search index INTERNAL: coverage theo nguồn PASS nhưng **derived copy FAIL**. Khi nguồn được xóa hoặc hạ/nâng nhãn, phải **đồng bộ nhãn, quyền, key domain và retention** ở index; không gọi vector là “vô danh” chỉ vì không đọc trực tiếp như chữ.

## 14. Log, trace, APM và dữ liệu quan sát

Một hệ thống có thể bảo vệ DB, object và broker nhưng tạo bản sao plaintext trong **stack trace, HTTP request logs, query logs, APM spans, session replay, debug dump và log của SDK**. Vì vậy kiểm tra coverage **không chỉ hỏi “log store được mã hóa chưa?” mà còn hỏi “log có cần chứa dữ liệu đó không?”**

| Nguồn log | Rủi ro | Kiểm soát ưu tiên |
| --- | --- | --- |
| Access log | URL/query có token hoặc PII | Log route pattern, ID an toàn, redaction |
| Exception | Raw request/response hoặc entity serialize | Bỏ raw body, reason code/trace ref |
| DB query log | Query chứa giá trị hoặc join nhạy cảm | Cấu hình log, quyền hẹp, tham số hóa |
| APM/tracing | Headers, baggage, model prompt, tool output | Attribute allowlist, scrub at source |
| Session replay | Biểu mẫu thông tin cá nhân/giấy tờ | Tắt capture vùng nhạy cảm; hỏi có cần replay? |
| AI observability | Raw prompts, responses, embedding references | Metrics về outcome/latency, exception có hạn |
| KMS audit | Key alias, encryption context, actor | Opaque refs, không key material/PII |
| Deletion/migration job | Old/new field values hoặc raw DEK | Metadata-only evidence |
| Error tracking SaaS | Payload xuất khỏi tổ chức | Recipient/purpose review và data minimization |

### 14.1. Cách chứng minh log không chứa dữ liệu thừa

Dùng **negative tests** tạo fixture nhạy cảm trong môi trường được phép, cố tình kích hoạt lỗi và kiểm tra log/APM/DLQ bằng pattern phù hợp. Không copy production secret hay raw PII vào bộ kiểm thử. Mọi log store có dữ liệu thuộc scope vẫn cần kiểm tra encryption at rest/transit, quyền và retention dù đã giảm payload.

### 14.2. Audit của scanner cũng cần data minimization

Một log “bucket X không được mã hóa” có thể tiết lộ thông tin về cấu trúc bảo mật; log “tên người, địa chỉ, tài liệu định danh có chứa PII” có thể còn nhạy cảm hơn. Chỉ lưu **safe resource ref, rule, severity, evidence timestamp, owner, status**, hạn người xem và retention cho evidence.

## 15. Backup, snapshot, archive và restore encryption

Backup thường chứa cả **bản raw, version cũ, credentials, dữ liệu đã bị xóa ở production**, và có thể ở vùng khác. Encryption của production **không tự bảo đảm encryption của mọi backup**.

Kiểm tra:
- Backup resource, snapshot chain, replica/region, lịch giữ và owner.
- Encryption at rest thực tế của từng tập backup, key/version và quyền truy cập.
- Đường truyền backup/replication, nơi temporary restore và staging.
- Bản export của backup/DB dump nếu được tải về máy quản trị.
- Restore role có cần key và có được cấp scope phù hợp không?
- KMS key versions có tồn tại trong suốt thời gian phải phục hồi bản hợp lệ không?
- Key cũ bị disable/destroy có gây mất khả năng restore?
- Sau restore, **current ACL, label, correction, deletion/retention ledger** được áp lại chưa?
- Khi tài sản hết thời hạn, backup hết hạn và key dependencies được xử lý ra sao?
- Một storage vault mã hóa có bảo vệ cả **index/metadata/snapshot catalog** tương ứng không?

### 15.1. Restore drill là bằng chứng coverage khác với config

Một snapshot có trạng thái encrypted không chứng minh **đội DR thực sự giải mã, kiểm tra integrity và khôi phục đúng phạm vi** bằng những identity được ủy quyền. Restore drill cần kiểm tra hai phía: **bản phải giữ khôi phục được** và **dữ liệu đã xóa/thu hồi không bị phát trở lại**.

### 15.2. Không nhầm key destruction với xóa mọi bản sao

Crypto-erasure có thể khả thi khi đã xác minh **phụ thuộc khóa và mọi bản copy/plaintext**, nhưng xóa key một domain chung có thể làm mất dữ liệu hợp lệ khác. Disable key, xóa alias, revoke grant hoặc xóa một wrapped DEK **không tự chứng minh mọi ciphertext và key backup đã không thể giải mã**. Việc disposition phải theo policy và bằng chứng, không nhằm làm đẹp encrypted coverage.

## 16. Encryption in transit: vẽ từng đoạn, không chỉ một URL HTTPS

Một URL bên ngoài dùng HTTPS không bảo đảm **mọi hop phía sau load balancer** được bảo vệ. Phải kiểm tra **client → edge → ingress → application → DB/broker/storage → partner**, bao gồm hệ thống đồng bộ, health/admin, batch, metrics và backup.

~~~mermaid
flowchart LR
    U[User client] -->|TLS?| EDGE[CDN/Edge]
    EDGE -->|TLS hoặc hop nội bộ?| LB[Load balancer/Ingress]
    LB -->|TLS/mTLS?| API[Application]
    API -->|TLS?| DB[(Database)]
    API -->|TLS?| MQ[(Broker)]
    API -->|TLS?| STORE[(Object storage)]
    API -->|TLS + recipient review?| THIRD[Partner/AI provider]
    API -->|Telemetry transport?| APM[APM/Logs]
    DB -->|Replication encryption?| DR[(DR Replica)]
~~~

### 16.1. Những thuộc tính cần kiểm tra theo đường truyền

| Thuộc tính | Mục đích |
| --- | --- |
| Source/destination identity | Biết hai đầu thật và vùng tin cậy |
| Protocol/version/cipher | Kiểm tra cấu hình còn được duyệt |
| Certificate chain/hostname validation | Tránh kênh bị giả mạo endpoint |
| Authentication mode | Phân biệt TLS server auth, mutual TLS và token auth |
| TLS termination point | Xác định đoạn nào còn plaintext sau proxy |
| Fallback/downgrade | Chặn tự chuyển HTTP hoặc cipher yếu khi TLS thất bại |
| Endpoint redirects | Redirect không làm rò token/PII qua insecure URL |
| Admin/debug endpoints | Không còn cổng plaintext “chỉ dùng nội bộ” |
| Retry/queue path | Kênh khi lỗi vẫn phải được bảo vệ |
| Measurement evidence | Config, handshake test, thời điểm và endpoint thực |

**mTLS** có thể xác thực cả hai dịch vụ ở lớp vận chuyển nhưng **không thay authorization theo user, ticket, tenant hoặc purpose**. TLS tới AI provider không chứng minh provider có policy retention/training phù hợp.

### 16.2. Vì sao “encrypt on wire” có thể bị kết luận sai?

Một reverse proxy nhận TLS rồi gửi HTTP plaintext tới backend trên network mà chính sách yêu cầu mã hóa: external scan PASS, end-to-end flow FAIL. Một client tắt certificate verification: transport có mã hóa nhưng dễ bị impersonation; rule xác thực peer FAIL. Một service có fallback HTTP khi lỗi TLS: cần test điều kiện lỗi, không chỉ đường thành công.

## 17. Đường kết nối bên thứ ba và SaaS

Data đi tới đối tác giao nhận, payment processor, analytics, AI API hoặc SaaS support cần **cả encryption transport, recipient scope và chính sách sử dụng**.

Một biên bản đánh giá nên có:
1. Định danh chính xác **dịch vụ/đầu nhận, loại dữ liệu, vùng xử lý và purpose**.
2. Phạm vi trường hoặc file thực sự gửi, tránh toàn bộ object.
3. TLS/mTLS/channel hiện hành, certificate verification và upload/API behavior.
4. **Storage encryption controls** do bên nhận mô tả hoặc cung cấp bằng chứng phù hợp, nêu rõ giới hạn xác minh trực tiếp.
5. Quyền nhân viên/provider, subcontractors, logging/retention, đào tạo AI nếu liên quan.
6. Download/export và những nơi tạm giữ dữ liệu bên nhận.
7. Khả năng xóa/correct/stop processing, backup và evidence theo thỏa thuận.
8. Ai có quyền tái xuất dữ liệu hoặc chuyển sang recipient khác.
9. Policy version/contract effective date và review triggers.
10. Trạng thái **VERIFIED hoặc THIRD_PARTY_ATTESTED/UNKNOWN** phân biệt rõ chất lượng evidence.

**Attestation của bên nhận không tương đương kiểm chứng runtime của từng object.** Nếu không có quan sát trực tiếp, phải ghi cấp bằng chứng và rủi ro còn lại, không tự nói “100% verified”.

## 18. Mã hóa ứng dụng, field-level và envelope encryption

Storage-level encryption có thể đủ cho một threat model nhưng không đủ khi cần giảm khả năng đọc nội dung của **operator, service chung, tenant khác hoặc môi trường downstream**. Application-side/field-level encryption có thể phù hợp nếu nơi giải mã và key policy được thiết kế đúng.

### 18.1. Các lớp cần đánh giá

| Lớp | Evidence |
| --- | --- |
| **DEK/key generation** | API KMS hoặc thư viện CSPRNG được duyệt, phạm vi key |
| **KEK/key custody** | Managed KMS/HSM/secret manager, key owner và grants |
| **Authenticated encryption** | Profile AES-GCM/AEAD hoặc cơ chế được duyệt, nonce/tag verification |
| **Envelope metadata** | Wrapped DEK, key version, nonce/tag, context, object scope |
| **Encryption context/AAD** | Ràng buộc ngữ cảnh từ nguồn đáng tin, không chứa raw PII |
| **Access before decrypt** | User–resource–purpose/tenant/field checks |
| **Plaintext lifecycle** | Memory, decrypted cache, logs, exception, downstream |
| **Rotation/rekey** | Đối chiếu key versions với object versions; migration verification |
| **Error behavior** | Sai key/context/tag phải fail an toàn; không fallback plaintext |
| **Backup dependency** | Key cũ còn cần cho bản hợp lệ và DR không? |

### 18.2. AES-GCM và nonce

Với những cơ chế như AES-GCM, **không được tái sử dụng nonce với cùng key** theo điều kiện của thuật toán; implementation cần thư viện/thiết kế được kiểm chứng. Việc “đã dùng AES” không đủ chứng minh an toàn nếu nonce, tag, mode hoặc random source sai. Mục tiêu coverage nên phân biệt **profile-compliant encryption** với **encrypted nhưng sai cấu hình kỹ thuật**.

### 18.3. Key policy không hiểu toàn bộ ngữ cảnh ứng dụng

KMS có thể cho workload quyền unwrap trên một key nhưng không tự biết support agent có được phân công ticket không. Do đó kiểm tra encrypted coverage **và key least-privilege** phải đi cùng kiểm tra **authorization tại ứng dụng**, nhất là nơi nhiều tenant chung một key domain.

## 19. Client, thiết bị và file export offline

Encrypted coverage không dừng tại server. Khi dữ liệu được tải xuống, các bản sao có thể xuất hiện trong **local SQLite, cache browser, service worker, thư mục Downloads, email attachment, ổ đĩa thiết bị hoặc file chia sẻ ngoài tổ chức**. Một thiết bị có full-disk encryption có thể bảo vệ khi tắt/khóa, nhưng không tự ngăn ứng dụng đang hoạt động tiết lộ dữ liệu.

| Điểm nhận | Bằng chứng cần xem | Rủi ro còn lại |
| --- | --- | --- |
| Mobile app | Secure local storage, key management, offline TTL, kiểm thử sync | Dữ liệu bị chụp hoặc sao lưu sang app khác |
| Desktop app | OS-protected credential store, local data encryption | User/process có quyền vẫn đọc plaintext |
| Browser | Cache policies, cookie, local/session storage, logout | Browser extension, shared device, screenshot |
| CSV/PDF export | File protection khi cần, recipient, access và retention | Người nhận có thể sao chép sau decrypt |
| Email/SFTP transfer | Encryption mỗi hop và nơi nhận, xác thực recipient | Mailbox hoặc file server giữ bản riêng |
| Vendor copy | Agreement/attestation, data use, deletion mechanism | Không trực tiếp kiểm soát mọi bản sao |
| USB/removable media | Device encryption, ownership và recovery procedure | Mất thiết bị, key recovery không kiểm soát |

### 19.1. Không có bằng chứng thì không nhận VERIFIED

Không thể kết luận thiết bị của mọi nhân viên hoặc đối tác đều mã hóa chỉ vì có chính sách văn bản. Có thể giới hạn tính năng download, chỉ cho bản redacted, dùng remote preview hoặc managed device; tuy nhiên **không hứa thu hồi được byte đã giao**. Phần không thể kiểm chứng phải có trạng thái, owner và giới hạn báo cáo rõ ràng.

## 20. AI, RAG, OCR và dữ liệu dẫn xuất

Hệ thống AI có thể tạo nhiều bản copy mới: ảnh OCR, transcript, chunk text, embeddings, vector index, prompt, response, tool output, feedback, conversation memory, cache và train/evaluation dataset. **Source database đã mã hóa** không chứng minh những tài sản này có encryption coverage.

~~~mermaid
flowchart TD
    SOURCE[Asset nguồn có verified label] --> SELECT[Authorize và chọn fields cần thiết]
    SELECT --> EXTRACT[OCR, chunks, features]
    EXTRACT --> INDEX[(Index hoặc vector store)]
    INDEX --> RETRIEVE[Retrieval theo ACL trước model]
    RETRIEVE --> PROMPT[Prompt/context tối thiểu]
    PROMPT --> MODEL[AI provider hoặc model service]
    MODEL --> OUTPUT[Output policy theo principal]
    OUTPUT --> CACHE[(Summary/cache)]
    PROMPT --> TRACE[(Traces nếu policy cho phép)]
    SOURCE --> LINEAGE[Lineage & retention/delete events]
    LINEAGE --> INDEX
    LINEAGE --> CACHE
    LINEAGE --> TRACE
    MODEL --> PROVIDER[Provider retention/data use review]
~~~

### 20.1. Kiểm tra ở từng vị trí

1. **OCR/file processing:** ảnh và transcript lưu ở đâu, file tạm có mã hóa không, label nào áp dụng?
2. **Chunk/embedding:** storage encryption, access control, tenant isolation, encryption key domain và lineage.
3. **Prompt/tool output:** dữ liệu đã được phép sử dụng và tối thiểu hóa trước khi gửi? Có raw log/debug?
4. **Model endpoint:** TLS/peer validation; người nhận, nơi xử lý và điều kiện data use/retention.
5. **Memory/feedback/eval:** có được tạo cho mục đích riêng và có rule retention không?
6. **Output summary:** có thể chứa PII hoặc suy luận nhạy cảm, không mặc nhiên PUBLIC.
7. **Deletion/correction:** dữ liệu nguồn đổi thì index, cache, kết quả và provider xử lý thế nào?
8. **Agent tool:** service identity và user delegation có giới hạn decrypt/record/field không?

**TLS tới provider chỉ bảo vệ dữ liệu trong quá trình truyền** trên chặng đó, không có nghĩa provider không thể xem plaintext hoặc lưu lại request. Nếu không cần gửi hồ sơ, hãy gửi **một kết quả đã được tính hoặc những trường thật sự cần**, thay vì sao chép rồi chỉ mã hóa bản sao.

## 21. Key-management coverage: encryption có thực sự bị giới hạn quyền giải mã?

Một object có trạng thái encrypted nhưng một service account chung có quyền decrypt mọi tenant vẫn có **blast radius lớn**. Vì thế nên có control riêng cho **KMS/HSM key policy, grants, workload identity, key domain và application authorization**.

| Kiểm tra | Nội dung |
| --- | --- |
| Key reference | Object/version được bảo vệ bởi key hoặc envelope nào |
| Key custody | Ai quản lý key, ở vùng hoặc hệ thống nào |
| Encrypt/decrypt principal | Service nào được quyền, có rộng hơn use case không |
| Separation of duties | Key admin có tự cấp decrypt cho mình được không |
| Tenant/domain boundary | Một principal có decrypt dữ liệu domain khác được không |
| Encryption context/AAD | Giá trị từ nguồn tin cậy, không chứa raw PII/token |
| Key versions | Object/backup còn cần key cũ và từ thời điểm nào |
| Rotation/re-encryption | Có kiểm chứng những bản thực sự chuyển domain không |
| Recovery | Restore bằng key version đúng, không mở quyền rộng |
| Audit | Operation, grant changes, deny và anomaly có metadata phù hợp |

### 21.1. KMS grant không thay quyền đối tượng

KMS có thể biết workload được unwrap một key, nhưng không tự xác minh Support agent đang được phân công ticket nào. Vì thế một bài kiểm tra key policy phải gồm cả **KMS permission** và **object/tenant/purpose authorization tại ứng dụng**. Không cấp PASS cho khả năng giải mã của người dùng chỉ dựa vào grant của service.

### 21.2. Rotation không đồng nghĩa tất cả ciphertext đã thay

- **Rotation:** tạo key material/version mới theo cơ chế được chọn.
- **Rewrap:** bao gói lại cùng DEK dưới một KEK khác, không nhất thiết mã hóa lại payload.
- **Re-encryption/rekey:** mã hóa lại payload với key/domain mới theo kế hoạch.
- **Revoke grant/disable:** chặn một số hoạt động theo semantics của nền tảng, không làm biến mất plaintext đã cấp.
- **Destroy key:** có thể làm mất khả năng giải mã một tập dữ liệu, cần dependency review.

Một key mới hiện ACTIVE không có nghĩa bản object, backup hoặc encrypted dump cũ không còn cần **legacy key**. Đừng hủy key sớm gây mất hồ sơ phải giữ; cũng đừng giữ key cũ vô hạn không owner.

### 21.3. Crypto-erasure có giới hạn

Hủy DEK hoặc key material có thể hỗ trợ disposition nếu key **độc lập đủ hẹp** và đã kiểm soát các bản copy key/plaintext. Nó không xóa log plaintext, file đã download, AI prompt do provider giữ, hoặc ảnh nằm trong backup ngoài scope. Kiểm chứng xóa phải dựa trên **data map, key dependencies và bằng chứng**, không chỉ trạng thái một API hủy key.

## 22. Cryptographic correctness: kiểm tra hơn một cờ trạng thái

Trong các luồng application-level encryption cần kiểm tra **crypto profile và hành vi mã hóa**:

- Library/profile được duyệt, không tự viết primitive hoặc mode.
- Với AEAD như AES-GCM, **nonce/IV không được tái sử dụng với cùng key** theo yêu cầu của mode.
- Auth tag được verify; ciphertext/tag bị sửa phải làm decrypt thất bại.
- AAD/encryption context ràng buộc đối tượng/ngữ cảnh từ **trusted metadata**, không từ giá trị client có thể giả.
- Key sinh từ nguồn ngẫu nhiên an toàn; không hardcode hoặc suy từ email, timestamp, mật khẩu đơn giản.
- Không ghi key material, DEK plaintext hoặc decrypted payload vào log/exception.
- Ciphertext metadata đủ để decrypt đúng phiên bản theo policy.
- Với TLS, kiểm tra peer, certificate chain, hostname, protocol/cipher và fallback được phép.
- Không coi encoding Base64, hash hoặc tokenization là encrypted data at rest.
- Application authorization và accuracy của nội dung vẫn là các kiểm soát độc lập.

### 22.1. Tamper test và scope

Với test fixtures tổng hợp, thử sửa ciphertext, tag hoặc context. Kỳ vọng: **không trả plaintext** nếu xác thực thất bại. Kiểm tra security control tại các call-site thật (API, batch, tool, restore), không chỉ một unit test của library crypto.

### 22.2. Không tự đặt mức thuật toán từ nhãn

Thang nhãn không tự định nghĩa “RESTRICTED phải dùng bao nhiêu bit”. Profile cụ thể và tiêu chuẩn áp dụng phải do người có thẩm quyền duyệt theo hệ thống, thuật toán và phiên bản triển khai. Thường khác biệt theo nhãn sẽ thể hiện ở **isolation, key custody, decryption grants, nơi plaintext được phép xuất hiện và kiểm chứng**.

## 23. Kiến trúc đánh giá coverage tự động

Một workflow đáng tin nên có trình tự **discover → normalize → match required controls → gather evidence → evaluate → report → remediate → verify**.

~~~mermaid
flowchart TD
    CATALOG[Inventory owner label category purpose] --> NORMAL[Normalize asset/flow/copy IDs]
    DISCOVERY[Cloud resource discovery] --> NORMAL
    LINEAGE[Lineage và bản dẫn xuất] --> NORMAL
    NORMAL --> REQUIRE[Match policy controls/version]
    POLICY[Approved encryption requirements] --> REQUIRE
    REQUIRE --> EVIDENCE[Thu metadata, config, runtime tests]
    STORAGE[Storage object/version checks] --> EVIDENCE
    NETWORK[TLS/peer validation tests] --> EVIDENCE
    KMS[KMS grants và key versions] --> EVIDENCE
    BACKUP[Restore drill evidence] --> EVIDENCE
    EVIDENCE --> STATUS{Đủ và đạt yêu cầu?}
    STATUS -->|Có| PASS[VERIFIED_ENCRYPTED]
    STATUS -->|Không/thiếu| GAP[FAIL/UNKNOWN/EXCEPTION]
    GAP --> OWNER[Owner severity remediation]
    OWNER --> RETEST[Recheck runtime và copies]
    RETEST --> STATUS
    PASS --> DASH[Dashboard scope numerator denominator]
    GAP --> DASH
    DASH --> AUDIT[Audit metadata với retention]
~~~

### 23.1. Collector nên dùng quyền metadata-only khi có thể

Một scanner không cần phải có quyền decrypt mọi production dataset để kiểm tra **bucket encryption state, database configuration, TLS hoặc grants**. Nếu phải đọc nội dung để phân loại, sử dụng luồng **được phép, scope hẹp, log tối thiểu, deletion của sample**. Tránh tạo một data lake mới chứa raw PII chỉ để xây báo cáo kiểm toán.

### 23.2. Đừng bỏ qua thời điểm

Bằng chứng IaC chỉ nói về **desired state**; runtime có thể drift. Một scanner lúc deployment chỉ kiểm tra **một thời điểm**; resource có thể thay sau đó. Kết hợp **PR review, provisioning checks, periodic scan, event-driven recheck khi label/key/provider thay và post-remediation verification**.

### 23.3. Chính dữ liệu kiểm toán cũng cần bảo vệ

Tên bucket, key alias, thất bại encryption và sơ đồ kết nối có thể tiết lộ thông tin nhạy cảm về hạ tầng. Dashboard cần IAM/need-to-know, audit việc truy cập và retention riêng; không phát token hoặc raw encryption context trong kết quả.

## 24. Policy-as-code: yêu cầu encrypted coverage

Mẫu YAML **minh họa nội bộ** dưới đây không phải cú pháp chính thức của một nhà cung cấp cloud/KMS. Các giá trị approved/reviewed là reference giả định; phải có phê duyệt thật và adapter runtime phù hợp.

~~~yaml
policy_id: classification-encryption-coverage-v2
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
version: 2
state: APPROVED_POLICY
owner: security-control-owner
inventory_ref: trusted-data-inventory
label_registry_ref: verified-classification-registry
purpose_registry_ref: approved-processing-purpose-registry
crypto_profile_ref: reviewed-organization-crypto-profile
effective_at: "2026-11-30T00:00:00Z"

scope:
  environments:
    - production
    - disaster-recovery
    - approved-processing
  include:
    - databases_and_replicas
    - objects_versions_and_derived_files
    - queues_dlq_and_streams
    - caches_search_and_vector_index
    - logs_tracing_and_apm
    - network_hops_and_partner_flows
    - ai_prompts_tools_and_outputs
    - exports_and_offline_copies
    - backups_snapshots_and_archives
  unknown_resource_state: UNKNOWN
  unknown_classification: REVIEW_REQUIRED

controls:
  - id: REST-ENC
    required_labels:
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    applies_to: stored_assets_and_copies
    evidence_methods:
      - actual_resource_encryption_status
      - actual_object_or_version_sampling
      - key_reference_review
    require_runtime_verification: true

  - id: TRANSIT-ENC
    required_labels:
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    applies_to: every_required_network_hop
    evidence_methods:
      - endpoint_transport_configuration
      - certificate_and_peer_validation_test
      - sampled_runtime_handshake

  - id: RESTRICTED-KEY-SCOPE
    required_labels:
      - RESTRICTED
    applies_to: restricted_key_domains
    evidence_methods:
      - actual_kms_grants
      - approved_domain_mapping
      - negative_cross_domain_decrypt_test

  - id: SENSITIVE-LOG-MINIMIZATION
    required_categories:
      - personal_contact
      - identity_document
      - authentication_secret
      - financial_record
    applies_to: log_and_telemetry_flows
    expected: NO_RAW_SENSITIVE_PAYLOAD
    evidence_methods:
      - synthetic_negative_log_scan
      - scrub_config_validation

  - id: BACKUP-RECOVERY-KEY
    required_labels:
      - CONFIDENTIAL
      - RESTRICTED
    applies_to: backup_and_dr
    evidence_methods:
      - backup_encryption_metadata
      - key_version_dependency_review
      - authorized_restore_drill

reporting:
  pass_state: VERIFIED_ENCRYPTED
  other_states:
    - CONFIGURED_UNVERIFIED
    - NOT_ENCRYPTED
    - MISCONFIGURED
    - UNKNOWN
    - NOT_APPLICABLE
    - EXCEPTION_ACTIVE
    - REMEDIATION_PENDING
  exceptions_count_as_pass: false
  unknown_count_as_pass: false
  configured_count_as_pass: false
  not_applicable_requires_approved_reason: true
  evidence_freshness_rule_ref: approved-evidence-window

scanner:
  identity_scope: read_only_control_metadata
  production_plaintext_dump: prohibited
  synthetic_crypto_tests: approved_test_environment

exceptions:
  require:
    - scoped_asset_flow_and_control
    - risk_owner_and_approval
    - compensating_controls
    - remediation_plan
    - review_and_expiry_date

evidence:
  allowed_fields:
    - safe_asset_or_flow_ref
    - control_id_and_version
    - label_version
    - observed_status
    - key_domain_safe_ref
    - collector_ref_and_time
    - verification_method
  prohibited:
    - plaintext_dek
    - raw_customer_data
    - access_token
    - raw_ai_prompt

review_triggers:
  - changed_label_category_or_purpose
  - new_resource_copy_provider_or_region
  - new_tls_endpoint_or_kms_grant
  - new_ai_or_export_pipeline
  - backup_restore_or_retention_change
  - expired_evidence_or_security_incident
~~~

### 24.1. Policy registry khác cấu hình cloud runtime

Mỗi cloud service có cách hiểu **encrypted=true** khác nhau, ví dụ default cho object mới, encryption của cluster/volume, hoặc encryption của một snapshot. Một collector phải ánh xạ **semantics đúng API/phiên bản và resource ID**, không kết luận theo tên thuộc tính. Policy chỉ định **điều phải kiểm**, adapter và runtime test mới tạo evidence.

### 24.2. Unknown classification không tự là encrypted PASS

Một asset chưa xác minh label có thể được đặt **protection tạm nghiêm** nhưng trạng thái classification vẫn REVIEW_REQUIRED; kiểm tra encryption là một trục khác. Cần tách **label validity** và **encryption evidence**, không bù trừ hai khoảng thiếu bằng một nhãn chung.

## 25. Evidence record: kết luận có giới hạn cụ thể

Ví dụ JSON minh họa cho một lần kiểm tra:

~~~json
{
  "assessment_ref": "enc-assessment-204",
  "asset_safe_ref": "shipment-contact-store/partition-204",
  "asset_class": "shipment.delivery_contact",
  "environment": "production",
  "label": "CONFIDENTIAL",
  "label_version": "v14",
  "control_id": "REST-ENC",
  "control_version": 2,
  "required": true,
  "observed": {
    "encryption_state": "enabled",
    "resource_version": "resource-v42",
    "key_domain_ref": "delivery-contact-key-domain",
    "copy_kind": "source-partition"
  },
  "evidence": {
    "method": "actual-resource-metadata-and-key-review",
    "collected_at": "2026-11-30T07:00:00Z",
    "collector_ref": "approved-control-scanner"
  },
  "result": "VERIFIED_ENCRYPTED",
  "limitations": [
    "does_not_cover_partner_export",
    "does_not_prove_application_object_authorization"
  ]
}
~~~

Bằng chứng này **chỉ nói về một partition source**, không về backup, AI, log hoặc export. Nếu key grants cho một principal ngoài scope vẫn rộng, control REST-ENC có thể PASS còn **KEY-SCOPE** FAIL. Không cho scanner sao chép địa chỉ hoặc số liên hệ để điền report.

### 25.1. Độ mới của evidence và kết quả bên thứ ba

Evidence nên có thời điểm thu, nguồn, resource/config version, cách kiểm chứng và thời hạn được phép dùng lại. Với provider mà chỉ có attestation, ghi **THIRD_PARTY_ATTESTED** hoặc chú giải cấp chứng cứ rõ; không giả làm runtime verified.

## 26. Pseudocode tính coverage theo từng control

Đoạn Python-like pseudocode sau **không chạy hoặc truy cập production**; nó minh họa cách suy kết luận từ registry và metadata theo quyền được cấp.

~~~python
PASS = "VERIFIED_ENCRYPTED"
GAP_STATES = {
    "CONFIGURED_UNVERIFIED",
    "NOT_ENCRYPTED",
    "MISCONFIGURED",
    "UNKNOWN",
    "EXCEPTION_ACTIVE",
    "REMEDIATION_PENDING",
}

def evaluate_coverage(snapshot_id, services):
    inventory = services.inventory.snapshot(snapshot_id)
    policy = services.policy.active_encryption_requirements(snapshot_id)
    findings = []

    for asset in inventory.assets_and_copies:
        label = services.catalog.verified_effective_label(asset)

        for control in policy.controls:
            required = services.policy.is_required(
                control, asset=asset, label=label,
                purpose=asset.registered_purpose
            )
            if required == "NOT_APPLICABLE_WITH_REASON":
                findings.append(services.result.not_applicable(
                    asset, control, reason_ref=control.exclusion_ref
                ))
                continue
            if label is None or required != "REQUIRED":
                findings.append(services.result.unknown(
                    asset, control, reason="scope_or_label_unverified"
                ))
                continue

            evidence = services.collector.metadata_only(
                control=control, asset=asset,
                methods=control.approved_evidence_methods
            )
            if not services.evidence.fresh_and_target_matching(
                evidence, asset, control, snapshot_id
            ):
                status = "UNKNOWN"
            elif services.rules.meets_requirement(
                asset, control, evidence
            ):
                status = PASS
            elif services.rules.detected_unencrypted(evidence):
                status = "NOT_ENCRYPTED"
            else:
                status = "MISCONFIGURED"

            if status != PASS and services.exceptions.active_for(
                asset, control, snapshot_id
            ):
                status = "EXCEPTION_ACTIVE"  # Không phải PASS.

            findings.append(services.result.record_safe_metadata(
                asset_ref=asset.safe_ref,
                control_id=control.id,
                policy_version=policy.version,
                status=status,
                evidence_ref=evidence.safe_ref_if_any,
            ))

    return services.reporting.by_control_and_scope(
        findings,
        pass_state=PASS,
        gap_states=GAP_STATES,
        keep_unknown_in_required_denominator=True,
    )
~~~

### 26.1. Giới hạn của mã giả

- Nếu label UNKNOWN nhưng rule tạm yêu cầu encryption, phải áp **chính sách bảo vệ tạm phù hợp** chứ không bỏ tài sản khỏi denominator.
- **NOT_APPLICABLE** không thể được kết luận chỉ vì collector không trả dữ liệu.
- Network flow cần đánh giá theo **từng hop**; một asset có thể có nhiều control bắt buộc.
- Evidence stale, collector lỗi, quyền API thiếu → **UNKNOWN**, không tự NOT_ENCRYPTED hoặc PASS.
- Event thay key/grant/label làm evidence cũ hết hợp lệ khi policy yêu cầu.
- Thông tin **exception** cần lưu trạng thái gap, không ghi đè báo cáo thành hoàn tất.
- Dedup phải theo **đơn vị đánh giá, target version, snapshot, control**, tránh đếm cùng copy hai lần.
- Evidence storage và các API báo cáo cũng phải được phân quyền.

## 27. Truy vấn tổng hợp có mẫu số minh bạch

Giả sử assessment database đã loại N/A có căn cứ, có **một hàng cho một asset-or-flow × required control × snapshot**:

~~~sql
-- SQL minh họa, không phải schema production.
SELECT control_id,
       environment,
       COUNT(*) AS required_units,
       SUM(CASE WHEN status = 'VERIFIED_ENCRYPTED'
                THEN 1 ELSE 0 END) AS verified_units,
       SUM(CASE WHEN status = 'UNKNOWN'
                THEN 1 ELSE 0 END) AS unknown_units,
       SUM(CASE WHEN status = 'EXCEPTION_ACTIVE'
                THEN 1 ELSE 0 END) AS exception_units,
       SUM(CASE WHEN status IN ('NOT_ENCRYPTED', 'MISCONFIGURED')
                THEN 1 ELSE 0 END) AS failed_units
FROM encryption_assessments
WHERE snapshot_id = 'approved-snapshot'
  AND control_required = TRUE
GROUP BY control_id, environment;
~~~

Không dùng query khi assessment chứa nhiều phiên bản kết quả cho cùng một asset/control/snapshot mà chưa deduplicate; nó có thể đếm lặp. Báo cáo cần nêu **control, phương pháp, phạm vi, thời điểm, numerator/denominator, gaps, evidence freshness và limitations**.

### 27.1. Vì sao không gộp mọi loại encryption thành một KPI?

At-rest coverage 95% và TLS coverage 90% không có nghĩa “tổng encryption 92,5%” nếu mẫu số là các đơn vị khác nhau. Có thể định nghĩa **composite compliance** khi đã liệt kê control nào bắt buộc cho mỗi asset và mọi control phải PASS; vẫn nên trình bày từng chiều để thấy nơi xử lý.

## 28. CI/CD, runtime drift và vòng lặp cải tiến

| Giai đoạn | Việc kiểm tra | Kết quả cần |
| --- | --- | --- |
| **Design review** | Data map, labels, key boundaries và control applicability | Requirements có owner |
| **Schema/API change** | New fields, data category, export/AI path | Cập nhật inventory và policy |
| **PR/IaC** | Encryption config, key grants, TLS, storage policies | Chặn những cấu hình trái control |
| **Provision** | Resource thật đúng encryption default và key domain? | Runtime evidence |
| **Deploy** | TLS handshake, service identity, failure behavior | Không phát dữ liệu nhạy cảm trái policy |
| **Periodic scan** | Resources/versions/replicas/drift | Findings có mức ưu tiên |
| **Event-driven** | Label, grant, provider hoặc vùng thay | Reassessment |
| **Restore drill** | Key versions, backups, ACL/label/deletion | Bằng chứng khả năng phục hồi an toàn |
| **Decommission** | Xóa tài sản/copies/key theo retention | Xác minh disposition phù hợp |

### 28.1. Actual state khác desired state

IaC có thể khai encryption nhưng resource cũ chưa áp; runtime có encryption nhưng template thiếu default cho lần deploy tiếp theo. Kiểm tra **cả desired state và actual state**, có thể dùng evidence cũ trong freshness window được duyệt nhưng không kéo dài vô hạn.

### 28.2. Scanner outage không được làm xanh dashboard

Khi API/KMS/evidence collector lỗi, hiển thị **UNKNOWN hoặc evidence stale theo chính sách** và cảnh báo owner. Không tự chuyển sang PASS vì “lần trước vẫn tốt”. Cũng không khẳng định resource NOT_ENCRYPTED chỉ vì permission của scanner thiếu; phân biệt lỗi collector với lỗi control.

## 29. Khắc phục findings: giảm bản sao trước, mã hóa đúng nơi

Khi phát hiện gap:
1. Xác định đúng **asset/copy/hop, tenant, label/category, owner và thời điểm**.
2. Đánh giá **phơi lộ thực tế** và điều kiện truy cập, xem có dấu hiệu incident không.
3. Ngăn tạo thêm bản sao plaintext hoặc mở rộng quyền khi có thể.
4. Đánh giá **data minimization**: có thể xóa field thừa hoặc dừng export thay vì mã hóa bản copy không cần?
5. Chọn khắc phục: config encryption, migrate object/version cũ, TLS/mTLS, key domain, hạn logging, đổi event contract.
6. Lập **migration plan** có batch/idempotency, version, recovery và kiểm tra key dependencies.
7. Thực hiện change review và kiểm soát triển khai.
8. Đọc lại runtime config, kiểm tra **asset thực, replica, derived copy và negative paths**.
9. Ghi evidence closure, người xác minh và trạng thái còn PENDING bên nhận.
10. Duy trì drift detection để gap không tái xuất hiện.

### 29.1. Ưu tiên theo tác động

Ví dụ gap thường quan trọng gồm: RESTRICTED object plaintext, TDE PASS nhưng dump chứa PII trên public share, KMS decrypt privilege rộng nhiều tenant, TLS bỏ validate peer, APM lưu raw secret, backup không mã hóa hoặc RAG gửi ngoài quyền. Mức ưu tiên/phải báo cáo pháp lý phụ thuộc rủi ro và quy định áp dụng, không có một số giờ xử lý chung cho mọi case.

### 29.2. Encryption không hợp pháp hóa retention

Một raw file không còn mục đích được phép giữ có thể cần **disposition**, không phải bật encryption rồi giữ tiếp. Hồ sơ còn nghĩa vụ giữ phải được bảo vệ thích hợp và không bị xóa nhầm chỉ để tăng tỷ lệ coverage.

## 30. Exceptions, compensating controls và nghĩa vụ

Exception là **gap có chủ sở hữu, phạm vi và thời hạn**, không phải encrypted PASS.

| Thuộc tính exception | Câu hỏi |
| --- | --- |
| Asset/flow/control ID | Chính xác đối tượng nào? |
| Label/category/purpose | Dữ liệu và tác động nào? |
| Reason/risk | Vì sao chưa đáp ứng control? |
| Risk owner/approver | Ai có thẩm quyền quyết định? |
| Compensating controls | Ví dụ network segmentation, giảm dữ liệu, hạn truy cập |
| Expiry/review | Khi nào phải xét lại? |
| Remediation plan | Ai khắc phục, khi nào kiểm chứng? |
| Evidence/status | Có bằng chứng về kiểm soát bù trừ và sự tồn tại gap? |
| Review triggers | Khi nhãn tăng, provider đổi hoặc có incident? |

Một mạng plaintext được tách vùng có thể được xem xét như **biện pháp bù trừ cho một giai đoạn** theo policy, nhưng **TRANSIT-ENC** vẫn không được ghi VERIFIED nếu yêu cầu của nó là TLS. Không một approval nội bộ nào tự thay thế nghĩa vụ bắt buộc theo pháp luật.

## 31. Xử lý sự cố encryption và key exposure

Nếu phát hiện dữ liệu nhạy cảm không được mã hóa hoặc key bị nghi lộ:

1. Giới hạn **truy cập và việc tạo copy mới**, không xóa chứng cứ tùy tiện.
2. Kiểm kê **tất cả tài sản liên quan, nơi plaintext xuất hiện và time window**.
3. Phân biệt phát hiện **lỗ hổng cấu hình** với bằng chứng **đã truy cập/lộ thông tin**.
4. Xem key operations, IAM, access logs, exports, AI/provider và backup với quyền thích hợp.
5. Nếu key compromise, đánh giá ciphertext cũ, cached DEK, grants, rewrap/re-encryption và plaintext copies.
6. Không chỉ tạo key version mới rồi tuyên bố đã khắc phục compromise.
7. Phối hợp Security/Privacy/Legal/Records về chứng cứ và nghĩa vụ thông báo nếu áp dụng.
8. Khắc phục root cause ở policy, IaC, code, transport và data flow.
9. Kiểm tra lại runtime và downstream, ghi rõ phần chưa xác minh.
10. Cập nhật data map, control mapping và bài test regression.

**Không có log phát hiện truy cập không đồng nghĩa chứng minh không ai đã đọc dữ liệu.** Mức phơi lộ phải được đánh giá theo khả năng quan sát thực tế và threat model.

## 32. Negative tests end-to-end

| Test | Kỳ vọng |
| --- | --- |
| New bucket không được đăng ký catalog | Discovery phát hiện hoặc báo inventory gap |
| Object version cũ trước khi bật default encryption | Không đánh dấu verified khi thiếu evidence |
| Database TDE nhưng CSV export plaintext | DB PASS, export control FAIL |
| Replica/snapshot không có key đúng | Gap hoặc DR test FAIL |
| DLQ raw message trên file server chưa mã hóa | Phát hiện copy mới và control lỗi |
| Broker TLS nhưng một consumer HTTP | Transit theo hop FAIL |
| Client tắt certificate hostname validation | TLS peer validation FAIL |
| Edge HTTPS nhưng internal hop HTTP trái rule | Không báo end-to-end PASS |
| Client tự khai label=PUBLIC | Trusted catalog thắng, không bỏ control |
| Service sai tenant unwrap key | DENY và audit metadata |
| KMS grant wildcard mở rộng ngoài purpose | Key-scope MISCONFIGURED |
| AEAD ciphertext/tag bị sửa | Decrypt FAIL không trả plaintext |
| Nonce reuse trong crypto test fixture | Bị phát hiện theo profile review |
| KMS lỗi và ứng dụng fallback plaintext | Test FAIL, cần fail-safe |
| DEK/plaintext xuất hiện trong exception | Log scan phát hiện |
| Redis cache trả raw data user A cho B | Test authorization/cache FAIL |
| RAG chunk ngoài tenant vào model context | Chặn trước provider |
| Vector index không có encryption evidence | UNKNOWN, không coi anonymous |
| OCR preview không encrypted dù file gốc PASS | Derived copy FAIL |
| Raw prompt trong APM | Negative logging test FAIL |
| AI provider mới chưa có assessment | UNKNOWN/REVIEW, không PASS |
| Mobile offline cache plaintext trái policy | Device copy gap |
| Partner chỉ gửi attestation chung | Phân biệt attested và runtime verified |
| KMS key rotate nhưng objects cũ chưa migrate | Migration chưa VERIFIED |
| Destroy key khi backup còn phụ thuộc | Dependency review chặn |
| Restore làm hồi sinh bản xóa/nhãn cũ | Reapply deletion/ACL/label |
| Scanner lỗi permission | UNKNOWN, không gán NOT_ENCRYPTED giả |
| Evidence hết freshness window | Stale/UNKNOWN, báo owner |
| Exception quá hạn | Cảnh báo và vẫn tính gap |
| Policy đổi nhưng object cũ chưa kiểm | Re-evaluate population/version |
| KPI loại UNKNOWN khỏi denominator | Test kiểm tra công thức FAIL |
| Test data copy raw production chưa duyệt | Chặn/cách ly, synthetic mặc định |
| Scanner ghi raw PII vào report | Privacy test FAIL |

### 32.1. Positive tests

Cần xác nhận luồng hợp lệ vẫn hoạt động: encrypt và decrypt đúng data, đúng tenant/record; key rotation/migration không phá bản cần giữ; restore thành công trong thẩm quyền; user hợp lệ tải bản đúng; KMS outage được xử lý có giới hạn mà không mở quyền; độ trễ và khả dụng chấp nhận được theo nhu cầu nghiệp vụ. Một hệ thống DENY mọi thứ không phải triển khai tốt chỉ vì không có lộ dữ liệu trong bài test.

## 33. Metrics và dashboard có thể kiểm toán

| Chỉ số | Mẫu số/phạm vi | Lưu ý |
| --- | --- | --- |
| **At-rest verified coverage** | Required storage/copy units | Kết quả theo environment/region |
| **Transit verified coverage** | Required network hops | Không chỉ một edge URL |
| **Key-grant conformance** | Key domains/grants cần review | KMS và app authz là hai lớp |
| **Derived-copy coverage** | Search/log/cache/export copies | Inventory shadow assets còn có thể thiếu |
| **Backup-key recovery coverage** | Restore drills theo dataset/period | Backup encrypted không có nghĩa restore được |
| **Evidence freshness** | Required controls có evidence còn hiệu lực | Evidence cũ không được giả PASS |
| **Sensitive plaintext footprint** | Asset/bytes ngoài encryption policy | Đọc cùng label/category |
| **Unknown backlog** | Findings chưa đủ evidence | Đo cả thời gian chờ/owner |
| **Exception aging** | Exceptions theo scope và expiry | Không tính là encrypted |
| **Encryption drift** | Actual vs approved configuration | Bao gồm grants/region/provider |
| **Migration completeness** | Verified copies / copies cần chuyển | Rotate key không đủ |
| **Plaintext log incidents** | Số trường hợp phát hiện trên scope được scan | False negatives có thể tồn tại |
| **Authorized task completion** | Nhiệm vụ hợp lệ của người dùng | Đừng khóa hệ thống để làm đẹp KPI |

### 33.1. Ví dụ kết luận không nên rút gọn

Trong 1.000 asset, 995 verified là **99,5%**. Nhưng nếu 5 asset chưa đạt chứa **ảnh giấy tờ RESTRICTED hoặc credential**, đây có thể là rủi ro nghiêm trọng. Báo cáo cần kèm **severity và nơi lộ**, không chỉ tỷ lệ.

### 33.2. Đừng dùng KPI để khuyến khích thu thêm dữ liệu

Không tạo copy mới chỉ để “kiểm chứng” hoặc ép mọi dataset sang một key domain dễ scan. Kiểm soát tốt nhất với dữ liệu không cần thiết có thể là **không thu và không giữ**.

## 34. Governance và triggers đánh giá lại

| Vai trò | Trách nhiệm |
| --- | --- |
| Business/Data owner | Mục đích, loại asset, tác động khi thiếu encryption |
| Data steward | Inventory, verified labels/category và lineage |
| Security/Crypto architect | Threat model và control requirements |
| KMS/HSM owner | Key policy, grants, key lifecycle, recovery |
| Application/API team | Field minimization, authorization và điểm decrypt |
| Cloud/Infrastructure | Runtime encryption của DB/object/volume/backup |
| Network/Platform | TLS, certificate và service-to-service hops |
| Data/AI team | Warehouse, RAG, index, AI inference và derived copies |
| SRE/Operations | Drift detection, incident, backup/restore drill |
| Privacy/Legal/Records | Điều kiện xử lý, retention, hold và yêu cầu pháp lý |
| Partner/processor owner | Bằng chứng từ SaaS/vendor và lifecycle bên nhận |
| Control assessor | Phạm vi/method/evidence, phản hồi sai số kiểm toán |

Rà soát khi thêm trường có PII, tăng/hạ nhãn, thêm provider/region/tenant, tạo export, thay KMS grants, TLS termination, storage tier, log SDK, AI tool, backup/restore hoặc khi evidence hết hiệu lực.

### 34.1. Kiểm toán thực tế cần scope và thời điểm

Một bản ghi trạng thái WRITTEN cho bài học không chứng minh môi trường sản xuất đạt kiểm soát. Kiểm tra thực tế cần **phạm vi, dữ liệu nguồn, runtime evidence, policy version, limitations và người phê duyệt**, không diễn giải bài học thành chứng chỉ hoặc khẳng định tuân thủ.

## 35. Case study: hệ thống “100% encrypted” nhưng vẫn giữ plaintext

**Bối cảnh:** một nền tảng giao hàng có OrderService, ShipmentService, Support, Broker, Object Storage, OCR, Data Warehouse, AI/RAG, APM và Backup. DBA báo 100% encrypted vì database chính bật TDE; Data owner phát hiện:

- Ảnh gốc RESTRICTED đã mã hóa nhưng thumbnail/OCR nằm ở một bucket chưa kiểm tra.
- DLQ chứa full CustomerEntity, sao ra file server không có evidence encryption.
- APM ghi raw prompt và tool output có số điện thoại khách hàng.
- Kết nối edge HTTPS nhưng internal proxy → worker dùng HTTP trái control.
- Một service identity BI có KMS decrypt grant cho cả evidence RESTRICTED.
- CSV export ở share chung, có link hết hạn nhưng file vẫn còn.
- Staging chứa bản production để tái hiện lỗi, chưa có retention.
- Backup snapshot cũ có key version chưa được thử restore.
- AI provider có attest chung, chưa xét retention/chế độ xử lý đúng tính năng.
- Vendor giao hàng nhận nhiều trường hơn mục đích liên hệ.

### 35.1. Đánh giá theo scope

| Asset/flow | Kết luận sơ bộ | Việc cần |
| --- | --- | --- |
| Database nguồn | Configured TDE, có thể verify per instance | Check replica, temp/dump, key |
| Object gốc | Một số version có encryption metadata | Kiểm tra các version và derived |
| OCR/thumbnail | UNKNOWN đến khi có evidence | Discovery và kiểm tra object |
| DLQ/export | Gap copy/minimization, crypto chưa xác minh | Containment, schema, TTL, encryption |
| APM/AI | Raw data handling không phù hợp | Ngừng logging thừa, xử lý tồn lưu |
| HTTP hop | TRANSIT-ENC FAIL theo policy giả định | Chuyển TLS và verify runtime |
| KMS BI grant | KEY-SCOPE MISCONFIGURED | Grant separation, test cross-domain |
| Backup | Recovery UNKNOWN | Key inventory và restore drill |
| Vendor/SaaS | Third-party evidence cần đánh giá | Contract, scope và attest |
| Staging | Shadow sensitive copy chưa duyệt | Xử lý hoặc dùng synthetic |

**Không đủ dữ liệu để tính một phần trăm duy nhất.** Có thể xác nhận TDE ở database và đồng thời phải báo các gap khác. Ngoài encryption, đây còn là những vấn đề **authorization, purpose, retention và data minimization**.

### 35.2. Kế hoạch cải thiện

1. Tìm mọi source/copy/network hop và xác định owner.
2. Xác minh effective classification và category tags.
3. Ngăn các bản raw bị phát sai, xử lý data leak khi cần.
4. Giảm payload của DLQ, AI và vendor; không tạo bản copy không cần.
5. Khắc phục encryption tại object derivatives, export, backup và transit hop.
6. Hạn key grants theo purpose/tenant, kiểm tra application authorization.
7. Thử restore các key versions cũ và áp current deletion/ACL/label.
8. Thu evidence runtime theo đúng resources và policy versions.
9. Báo UNKNOWN/EXCEPTION rõ; chỉ đóng finding sau retest.
10. Theo dõi drift khi thêm provider, queue, region hoặc AI tool.

**Kết luận đúng:** “Database đã được kiểm tra có TDE theo phạm vi xác định; những bản sao, luồng truyền và key grants còn cần đánh giá/khắc phục riêng.” Không dùng “toàn bộ dữ liệu an toàn” khi chưa có evidence.

## 36. Bài tập thực hành có đáp án định hướng

### 36.1. Đề bài

Một doanh nghiệp có:
- **A:** PostgreSQL production bật storage encryption, có replica và DB dump định kỳ.
- **B:** ảnh giấy tờ RESTRICTED trong object store, có object versions và thumbnails.
- **C:** message broker dùng TLS nhưng DLQ được export sang file server.
- **D:** Support AI gọi provider qua HTTPS, có vector index và prompt log.
- **E:** mobile app lưu cache local SQLite cho offline.
- **F:** backup snapshot cũ trong khi KMS key đã rotate.
- **G:** đối tác vận chuyển chỉ cần trạng thái đơn nhưng đang nhận full CustomerEntity.

Mỗi nhóm tự khai **encrypted=true**; chưa có runtime evidence hoặc key grants review.

Hãy:
1. Vẽ data map và liệt kê từng copy, network hop, key domain.
2. Gán label/category/purpose phù hợp cho từng asset.
3. Xác định **required controls** và evidence tối thiểu.
4. Lập coverage matrix và mẫu số cho at-rest, transit, key-scope, derived copies.
5. Nêu ít nhất 12 negative tests, gồm object version cũ, DLQ, AI, TLS, backup, mobile.
6. Thiết kế cách scan mà **không dump production PII**.
7. Giải thích vì sao rotation không đồng nghĩa backup cũ đã re-encrypt.
8. Đề xuất xử lý G bằng minimization thay vì chỉ mã hóa bản profile.
9. Viết exception workflow cho một hệ thống legacy không hỗ trợ TLS được duyệt tạm.
10. Đặt điều kiện đóng finding có evidence và người chịu trách nhiệm.

### 36.2. Đáp án định hướng

**A–B:** Kiểm tra instance/replica/dump; object/version/thumbnail và grants riêng, không dựa default bucket encryption. **C:** broker và transport phải được kiểm tra độc lập với bản DLQ export. **D:** AI provider HTTPS không thay encryption/logging/retention của vector, prompt, cache; cần RAG ACL trước model. **E:** local storage và device key/TTL, logout/offline scope; không có evidence thì UNKNOWN. **F:** backup cũ có thể cần legacy key; restore drill trước hủy. **G:** gửi shipment_ref và trạng thái được duyệt thay vì full profile.

**Phương pháp:** read-only metadata discovery, IaC/runtime diff, key-grant inventory, handshake tests, synthetic tamper/log tests, restore kiểm soát và provider evidence theo scope. Exception giữ EXCEPTION_ACTIVE, có approver, risk, owner, review/expiry, compensating controls và remediation; không tính như PASS.

**KPI:** verified numerators/required denominators theo control, UNKNOWN, exception aging, critical gaps, evidence freshness, plaintext-copy footprint, grants drift, migration backlog và authorized task completion. Closure chỉ khi **runtime test PASS ở đúng resource/version** và downstream cần thiết đã được xác minh.

## 37. Những sai lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Database có TDE là toàn hệ encrypted.” | Dump/log/CSV/index còn bản riêng | Data map theo copy |
| “Bật default encryption áp cho mọi object cũ.” | Cần xem semantics và versions | Runtime object evidence |
| “HTTPS public URL là đủ mọi hop.” | Có thể plaintext sau proxy | Test từng hop |
| “TLS không cần validate hostname.” | Nguy cơ giả endpoint | Peer validation |
| “KMS ALLOW nghĩa là user có quyền.” | KMS không hiểu record/purpose | Backend authorization |
| “AES mạnh nghĩa implementation an toàn.” | Mode/nonce/tag/key có thể sai | Crypto profile và tamper tests |
| “Rotate key là re-encrypt tất cả.” | Ciphertext cũ có thể còn key cũ | Version/dependency scan |
| “Hủy key là mọi plaintext biến mất.” | Cache/export/provider còn data | Deletion lineage |
| “Không tìm thấy asset nghĩa là không tồn tại.” | Inventory thiếu | UNKNOWN/discovery |
| “UNKNOWN và exception không tính vào mẫu số.” | Làm tăng tỷ lệ giả | Báo đầy đủ gaps |
| “Provider có chứng nhận thì mọi copy PASS.” | Scope/config/data flow khác | Review theo use case |
| “Log được mã hóa thì giữ raw PII thoải mái.” | Purpose/minimization/retention vẫn áp | Metadata-only log |
| “Embedding tự là anonymous.” | Vector/meta có thể nhạy cảm | Classify derived data |
| “Mã hóa export tạo quyền chia sẻ.” | Encryption không thay authorization | Recipient/field scope |
| “Backup encrypted là restore được.” | Key/version/ACL có thể không đúng | Restore drill |
| “Nhiều scanner quyền admin tăng coverage.” | Tạo điểm rò tập trung | Read-only metadata |
| “Pass một lần là xong.” | Config/resource/provider đổi | Continuous evidence |
| “Coverage cao đồng nghĩa ít rủi ro.” | Một RESTRICTED gap có thể rất lớn | Severity và critical findings |

## 38. Checklist triển khai kiểm tra encrypted coverage

- [ ] Có inventory nguồn, bản sao, lưu trữ và network hops, theo environment/region/tenant.
- [ ] Mỗi asset có owner, verified label/category, purpose và lineage.
- [ ] Đã xét các điểm thu thập, DB, object, replica, queue, DLQ, cache, logs, search, AI, export, backup, test.
- [ ] Control requirements theo nhãn/category/purpose được phê duyệt và version hóa.
- [ ] Mỗi control có applicability, scope, expected evidence và owner.
- [ ] Mẫu số được định nghĩa rõ theo resource, flow, copy hoặc field, không đếm lặp.
- [ ] Trạng thái VERIFIED, CONFIGURED, UNKNOWN, FAIL, N/A, EXCEPTION phân biệt rõ.
- [ ] UNKNOWN và exception không được tính như encrypted PASS.
- [ ] N/A cần lý do có căn cứ, không dùng để loại gap khó.
- [ ] Evidence gắn timestamp, resource version, policy version và freshness.
- [ ] Có kiểm tra runtime object versions, không chỉ default bucket setting.
- [ ] Database TDE không bị coi là bao phủ dumps, log, replica và ETL.
- [ ] File gốc, thumbnail, OCR, preview và embedded content được kiểm tra theo lineage.
- [ ] Broker và DLQ có encryption, TLS, quyền consumer và retention riêng.
- [ ] Cache/CDN/mobile/offline có protection, TTL và không rò plaintext qua scope.
- [ ] Search/vector/AI prompt/memory/feedback có classification, encryption và ACL phù hợp.
- [ ] AI provider được đánh giá theo thực tế data use, recipient, retention và khả năng xóa.
- [ ] Log/APM không thu raw PII/secret ngoài purpose; test cả đường lỗi.
- [ ] TLS được đánh giá từng hop, peer validation và fallback.
- [ ] KMS grants và key domain tương ứng tenant/compartment, không wildcard quá quyền.
- [ ] Application PEP kiểm tra subject/action/resource/purpose trước decrypt và delivery.
- [ ] Encryption context/AAD không lấy từ client chưa xác minh hoặc chứa raw PII.
- [ ] AEAD, nonce, tag và crypto profile được kiểm tra theo implementation khi áp dụng.
- [ ] Phân biệt rotation, rewrap, re-encryption, disable, revoke và destroy.
- [ ] Legacy key dependencies/backup được review trước retirement.
- [ ] Backup encryption có key recovery và restore drill; áp current ACL/label/deletion.
- [ ] Scanner ưu tiên quyền đọc metadata, không sao chép production plaintext vô cớ.
- [ ] Có CI/CD gates, runtime drift monitoring và event-driven recheck.
- [ ] Findings có owner, severity, remediation, thời hạn và post-fix evidence.
- [ ] Exceptions có phạm vi, risk approver, control bù trừ, expiry và review.
- [ ] Negative tests bao phủ cross-tenant, KMS outage, log, object version, TLS, AI và restore.
- [ ] Positive tests chứng minh luồng hợp lệ hoạt động với độ trễ phù hợp.
- [ ] Dashboard trình bày numerator/denominator, UNKNOWN, exceptions, labels/severity.
- [ ] Không báo cáo “100% encrypted” nếu còn scope chưa kiểm kê hoặc evidence không đủ.
- [ ] Data minimization và retention được dùng để giảm bản sao thay vì chỉ mã hóa dữ liệu thừa.

**Ghi nhớ:** **Kiểm tra encrypted coverage không phải đếm các nút “Encryption: enabled”.** Đó là quy trình **kiểm kê dữ liệu và mọi bản sao, xác định yêu cầu theo nhãn/category/purpose, kiểm tra từng nơi lưu và từng hop, đánh giá quyền khóa, lấy bằng chứng thực tế và công bố đúng mẫu số**. Database mã hóa vẫn có thể sinh plaintext trong log, DLQ, file export, AI prompt, cache hoặc thiết bị nhận. Chỉ kết luận **VERIFIED_ENCRYPTED trong phạm vi đã xác minh**, báo UNKNOWN/EXCEPTION trung thực và kết hợp encryption với **least privilege, minimization, retention, deletion và backup/restore**.

