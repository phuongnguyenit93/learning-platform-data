# Cloud data classification – Phân loại dữ liệu trên Cloud và SaaS theo nội dung, bối cảnh và vòng đời

**Cloud data classification** là việc xác định dữ liệu được lưu, xử lý, truyền hoặc sao chép trong **dịch vụ cloud và SaaS** thuộc nhóm nào, mức nhạy cảm ra sao, có mục đích sử dụng và ràng buộc nào, ai được phép thao tác, nơi nào được phép lưu/chia sẻ và cần quản lý tới khi nào. Kết quả phân loại phải đi cùng dữ liệu qua **IaaS, PaaS, SaaS, bản sao, bản export, log, môi trường kiểm thử, vùng địa lý và bên thứ ba**, chứ không dừng ở việc gắn một nhãn vào bucket hoặc database.

Ví dụ: một ứng dụng thương mại điện tử lưu trạng thái đơn hàng mức INTERNAL, địa chỉ và số liên hệ mức CONFIDENTIAL, hồ sơ định danh mức RESTRICTED. Nếu tất cả đi vào cùng một object bucket, rồi bucket được gắn tag INTERNAL do phần lớn file là ảnh sản phẩm, quản trị viên có thể vô tình **mở quyền truy cập thấp hơn mức dữ liệu nhạy cảm nhất thực có trong bucket**. Cũng không thể khẳng định bucket đó là PUBLIC chỉ vì **đã bật encryption** hoặc nằm trong một account cloud được kiểm soát.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Cloud và SaaS**, bài này liên kết **kiểm kê dữ liệu, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, giới hạn thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời**. Phân loại dữ liệu trên cloud phải tạo ra **quyết định kiểm soát có thể thực thi và chứng minh**, không chỉ một danh sách thông tin.

> **Nguyên tắc cốt lõi:** phân loại dựa trên **nội dung, nguồn gốc, mục đích, quyền liên quan và rủi ro thực tế**. Resource tag, tên file, vị trí lưu, mức mã hóa hoặc tên môi trường chỉ là tín hiệu hỗ trợ; chúng **không phải bằng chứng đầy đủ về dữ liệu bên trong**. Khi chưa đủ độ bao phủ kiểm tra, giữ mức bảo vệ bảo thủ và xử lý UNKNOWN bằng workflow rõ ràng, thay vì mặc định PUBLIC.

## 1. Vì sao phân loại dữ liệu trên cloud khó hơn một hệ thống đơn lẻ?

Cloud cho phép tạo và nhân bản tài sản rất nhanh: object versions, database snapshots, persistent volumes, serverless logs, streaming topics, search indexes và SaaS exports. Mỗi dịch vụ có **mô hình quyền, metadata, key, region, retention và cơ chế xóa** khác nhau.

| Đặc điểm | Hệ quả đối với classification |
| --- | --- |
| **Dữ liệu phân tán** | Một record xuất hiện trong DB, cache, object store, backup, telemetry, vendor và SaaS. |
| **Tài nguyên tạo/xóa tự động** | Inventory nhanh stale nếu chỉ kiểm kê thủ công theo quý. |
| **Managed services** | Khách hàng không luôn xem được storage blocks hoặc bản backup nội bộ của provider. |
| **Đa tài khoản/tenant** | Nhãn chung không tự bảo đảm tenant isolation và object ownership. |
| **Replication/versioning** | Một current object không phản ánh hết lịch sử nội dung và nơi lưu. |
| **Infrastructure as Code** | Tạo bucket/DB thuận tiện nhưng tag mặc định có thể không khớp dữ liệu được tải vào sau. |
| **SaaS connectors và webhooks** | Dữ liệu rời khỏi boundary của tổ chức theo quyền integration. |
| **AI/analytics** | Nội dung có thể được chuyển thành prompts, features, embeddings, exports và summaries. |
| **Different control planes** | IAM, KMS, DLP, catalog và retention không có cùng ngữ nghĩa giữa mọi provider. |

**Thách thức chính là duy trì đúng classification khi dữ liệu thay đổi vị trí hoặc dạng biểu diễn**. Một chính sách phân loại tốt cần bao gồm **đường discovery, quyết định nhãn, quyền có hiệu lực, giám sát drift và xử lý bản sao cuối vòng đời**.

## 2. Phân biệt IaaS, PaaS, SaaS và trách nhiệm kiểm soát

**Shared responsibility** không có nghĩa mọi dịch vụ cloud tự phân loại đúng dữ liệu của khách hàng. Phần provider và phần khách hàng có thể khác nhau theo sản phẩm, hợp đồng và cấu hình đã chọn.

| Mô hình | Ví dụ tài sản cần phân loại | Những việc tổ chức vẫn thường phải làm |
| --- | --- | --- |
| **IaaS** | VM disks, volumes, object storage, snapshots, network logs | Inventory nguồn dữ liệu, phân loại filesystem/object, IAM, key, access, copies, retention. |
| **PaaS/managed DB** | DB tables, collections, query results, PITR, backups | Nhãn ở field/table/row, account access, data export, recovery, policy và source-to-backup lineage. |
| **Serverless/managed messaging** | Function payloads, queues, DLQ, event topics, traces | Phân loại event schema, giới hạn payload, logger, TTL, consumers và routing. |
| **SaaS** | CRM contacts, support tickets, documents, collaboration files, analytics reports | Data inventory ở mức tenant/record, sharing settings, role, connector, export, retention và yêu cầu xử lý dữ liệu. |
| **Multi-cloud** | Replicas và pipelines qua nhiều nền tảng | Mapping nhãn, policy equivalence, location, key custody và chứng minh propagation. |

### Trách nhiệm không chuyển đi chỉ vì đã thuê SaaS

Ví dụ một CRM SaaS hỗ trợ gắn nhãn “Confidential”, nhưng tổ chức vẫn phải xác định **contact fields nào thật sự cần, nhân viên/đối tác nào có quyền export, integration nào nhận dữ liệu, khi nào phải xóa và SaaS có xử lý bản backup ra sao**. Nếu ứng dụng SaaS thiếu khả năng field-level classification, tổ chức phải dùng **biện pháp bù trừ** như hạn quyền, tách dữ liệu, giảm dữ liệu nhập, hạn export và attestation; không giả vờ có khả năng kỹ thuật mà sản phẩm không cung cấp.

### Câu hỏi phải xác minh theo từng sản phẩm

Cloud provider có hỗ trợ **tags cho tài nguyên, label cho object, field security, DLP scans, per-version policy, customer-managed keys, immutable backups hoặc deletion APIs** tới mức nào? Không suy từ tên tính năng hay mô tả tổng quát rằng một rule có thể áp giống nhau cho mọi IaaS/PaaS/SaaS.

## 3. Các khái niệm cần phân biệt

| Thuật ngữ | Ý nghĩa | Không nên nhầm với |
| --- | --- | --- |
| **Data category** | Loại dữ liệu: contact, financial, identity, telemetry, secret, document... | Mức độ nhạy cảm duy nhất. |
| **Classification level** | Mức bảo vệ, ví dụ PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Quyền truy cập hoặc retention cố định cho mọi data. |
| **Data label** | Metadata có cấu trúc gắn với scope/decision/version | Một string tag chưa xác minh hoặc tên folder. |
| **Resource tag** | Metadata của bucket, DB, VM, SaaS asset | Kết quả đọc và phân loại mọi byte bên trong. |
| **Content finding** | Phát hiện pattern/detector theo một phạm vi quét | Chứng minh tuyệt đối không còn dữ liệu nhạy cảm. |
| **Sensitivity floor** | Mức bảo vệ không thấp hơn thành phần nhạy cảm nhất trong scope | Trung bình/đa số field của nguồn. |
| **Purpose** | Tác vụ được phê duyệt cho dữ liệu | Mọi hành động người có role admin có thể làm. |
| **Record class** | Nhóm hồ sơ phục vụ nghĩa vụ/lifecycle cụ thể | Data classification level. |
| **Data lineage** | Liên hệ nguồn → biến đổi → bản sao/consumer | Chỉ một record owner trong asset catalog. |
| **Control mapping** | Nhãn được ánh xạ sang IAM/DLP/retention/egress restrictions | Enforcement tự động khi tag xuất hiện. |
| **Policy decision** | Kết quả ALLOW, DENY, RESTRICT hoặc REVIEW theo bối cảnh | “Đã được quét” hoặc “đã được mã hóa”. |

### Ví dụ taxonomy minh họa

Giả sử tổ chức dùng **PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED** theo một chiều nhạy cảm. Đây là **quy ước ví dụ**, không phải một tiêu chuẩn bắt buộc.

| Level | Nội dung minh họa | Nguyên tắc xử lý |
| --- | --- | --- |
| **PUBLIC** | Tài liệu công khai đã được duyệt xuất bản | Vẫn kiểm tra integrity, quyền publish và version. |
| **INTERNAL** | Quy trình nội bộ, thông tin vận hành không công khai | Hạn chia sẻ ngoài tổ chức theo purpose. |
| **CONFIDENTIAL** | Hồ sơ liên hệ khách hàng, hợp đồng, thông tin giao hàng | Quyền theo vai trò/hồ sơ/mục đích, hạn export và retention. |
| **RESTRICTED** | Tài liệu định danh nhạy cảm, một số secrets hoặc hồ sơ có yêu cầu bảo vệ cao | Quyền tối thiểu, truy cập theo case, key/sink/region review và quản trị bản sao. |

**Không có nhãn nào tự đưa ra căn cứ pháp lý, quyền export hoặc số ngày retention.** Với đa chiều, có thể bổ sung purpose, residency, tenant scope, restricted sharing, retention class và hold decision.

## 4. Mức dữ liệu khác mức tài nguyên cloud

Một **resource** có thể chứa nhiều dữ liệu thuộc các mức khác nhau. Cần phân biệt **label của từng field/object/record** với **protection floor** của resource chung.

### Ví dụ một bucket chứa ba loại object

| Object | Nội dung | Nhãn thực tế theo ví dụ |
| --- | --- | --- |
| product-catalog/image-01 | Ảnh sản phẩm đã duyệt công khai | PUBLIC |
| support/ticket-021.txt | Nội dung hỗ trợ có email/phone | CONFIDENTIAL |
| verification/doc-017.pdf | Ảnh giấy tờ định danh | RESTRICTED |

Bucket chứa cả ba cần được bảo vệ để **không cấp quyền đọc chung làm lộ object RESTRICTED**. Một bucket tag INTERNAL không giải quyết việc nội dung bên trong có nhãn cao hơn. Nếu engine không thể enforce policy ở từng object, có thể phải **tách buckets/containers** theo sensitivity, purpose hoặc recipient boundary.

### Quy tắc composition đơn giản

Với thang phân loại tuyến tính minh họa:

\[
L_{\text{resource}} = \max_{x \in \text{accessible content}} L(x)
\]

Quy tắc này định nghĩa **mức bảo vệ tối thiểu cho resource chưa được phân đoạn**. Nếu có nhiều chiều nghĩa vụ không so sánh được, phải **hợp thành những ràng buộc theo scope** hoặc tách dữ liệu; không chỉ lấy max một chuỗi nhãn rồi tự cho rằng đã giải quyết residency, purpose hoặc legal hold.

### Hạn chế của tag inheritance

Resource tag có thể **mất khi copy/export, không tự cập nhật khi tải file mới, không áp cho historical version, hoặc chỉ được dùng để tổ chức chi phí** tùy nền tảng. Policy cần xác minh **tag/label propagation và enforcement**, không cho rằng đặt tag trên folder là mọi child object tự an toàn.

## 5. Phân loại theo nội dung, bối cảnh và đường xử lý

Một chuỗi có ký tự giống số điện thoại không phải lúc nào cũng mang cùng ý nghĩa; ngược lại, dữ liệu có thể liên kết tới một cá nhân dù không chứa tên rõ.

### Ba nguồn bằng chứng bổ sung

1. **Content inspection:** detector/regex/parser/OCR/secret scan, metadata, schema, semantic review theo phạm vi cho phép.
2. **Context:** source system, workflow, record class, purpose, owner, tenant, nơi dữ liệu phát sinh và recipient.
3. **Lineage/processing:** dữ liệu có được biến đổi, tổng hợp, token hóa, masked, join hoặc sao chép từ nguồn nhạy cảm không?

Ví dụ **orderRef** có thể là opaque ID, nhưng nếu log/CRM cho phép tra cứu ngược tới người mua, nó vẫn có thể là **linkable personal data** trong bối cảnh đó. Một bảng aggregate cũng có thể làm lộ cá nhân qua nhóm nhỏ hoặc phép đối chiếu nhiều báo cáo.

### Không để scanner thay owner

Scanner tự động giúp tăng coverage, nhưng không biết hết **mục đích nghiệp vụ, nghĩa vụ hợp đồng, quyền của người nhận và hậu quả từ các phép kết hợp**. Data owner vẫn cần phê duyệt taxonomy, xử lý trường hợp xung đột và xác định hành động. Scanner không nên tự hạ nhãn một tập dữ liệu chỉ vì không phát hiện PII.

## 6. Data inventory trong môi trường cloud và SaaS

Inventory phải trả lời: **dữ liệu gì, ở đâu, ai sở hữu, vì sao còn cần, ai/đâu có thể đọc và các bản sao nào tồn tại**.

| Tài sản | Metadata quan trọng |
| --- | --- |
| Object/bucket/container | ResourceRef, object/versionRef, classification, owner, purpose, storage region, replication, ACL, key. |
| Managed DB/data warehouse | Database/table/column/row scope, field labels, queries/exports, snapshots, retention. |
| VM/volume/snapshot | SourceRef, filesystem/workload scope, capturedAt, label floor, key, restore rights, dependency. |
| SaaS workspace | Tenant/workspaceRef, object type, sharing settings, roles/groups, connectors, export paths. |
| Files/collaboration | Owner, document category, internal/external links, versions, comments, attachments. |
| Streaming/queue | Event schema/version, topic, producer/consumers, dead-letter copies, event TTL. |
| Logs/traces/AI inputs | Fields, sensitive labels, exporter/vendor, debug controls, retention và data minimization. |
| Backups/archive | Source, backup chain, copies/regions, record class, hold, restore gate, disposal. |
| Test/dev data | Synthetic/masked/raw source, owner, access, lifecycle và deletion verification. |

### Asset graph, không chỉ danh sách buckets

Một record tại customer-service có thể đi qua event bus vào analytics DB, tiếp tục được xuất sang SaaS CRM, rồi một dashboard tạo CSV và người dùng tải về. **Mọi đỉnh của graph đều có thể chứa dữ liệu cần phân loại**, và mỗi cạnh là quyết định truy cập/chia sẻ có rủi ro riêng.

### Cách phát hiện “shadow data”

Kiểm tra manual exports, buckets không owner, serverless temporary files, abandoned SaaS integrations, old environments, backup restores, object versions, notebooks, CI artifacts và ticket attachments. Không tự truy cập mọi dữ liệu raw khi kiểm kê: ưu tiên **metadata discovery và scoped scan**, theo quyền và mục đích đã duyệt.

## 7. Data lineage và luồng phân loại xuyên cloud/SaaS

~~~mermaid
flowchart TD
    U["Người dùng / đối tác / nguồn nội bộ"] --> IN["Approved application ingress"]
    IN --> SOR["SoR: DB và object store"]
    SOR --> EV["Event / ETL / CDC"]
    EV --> WH["Analytics warehouse / lake"]
    SOR --> BK["Snapshot / backup / DR copy"]
    SOR --> SAAS["CRM / support SaaS"]
    WH --> DASH["BI reports / exports"]
    SAAS --> EXT["External collaborator / connector"]
    SOR --> LOG["Logs / traces / AI tool calls"]
    BK --> QA["Isolated restore / test"]
    CAT["Trusted classification and inventory registry"] --> SOR
    CAT --> WH
    CAT --> SAAS
    CAT --> BK
    CAT --> LOG
    POLICY["Policy enforcement + copy lineage + retention"] --> EV
    POLICY --> DASH
    POLICY --> EXT
    POLICY --> QA
~~~

Sơ đồ là mô hình khái niệm; không giả định một DLP product biết được mọi đường copy. **Label ở SoR** chỉ là bước đầu. Khi dữ liệu được join, tổng hợp, export, in vào log hoặc prompt AI, cần **đăng ký bản mới, đánh giá scope/recipient và enforce ràng buộc**.

### Các thuộc tính lineage tối thiểu

- **sourceDatasetRef, sourceRecordClassRef, sourceSchemaVersion**.
- **transformationRef, outputRef, transformationVersion và processingPurposeRef**.
- **copyLocationRef, tenant/account/region, recipientRef và accessPolicyRef**.
- **classificationAtSource, classificationAtCopy, decisionRef và labelVocabularyVersion**.
- **retentionPolicyRef, disposalTrigger, holdRefs và provenance/evidenceRef**.

Để tránh tự tạo kho PII trong metadata, dùng **opaque references** và policy quản lý truy cập/retention riêng cho catalog.

## 8. Data discovery: quét cái gì và giới hạn ra sao?

**Discovery** có thể là liệt kê metadata, đọc schemas, scan object bodies, lấy mẫu rows, quét file đa định dạng hoặc đánh giá các SaaS records qua API. Mỗi phương pháp có độ bao phủ và quyền khác nhau.

| Cách discovery | Thế mạnh | Giới hạn |
| --- | --- | --- |
| **Control-plane inventory** | Liệt kê tài nguyên, owner, region, tags, IAM | Không thấy đầy đủ nội dung từng object/row. |
| **Schema/column scan** | Xác định fields, types, data contracts | Free text/blob chứa dữ liệu không thể đoán từ tên cột. |
| **Content detectors** | Phát hiện pattern/contact/ID/secret | False negatives/positives, định dạng không hỗ trợ. |
| **Object metadata scan** | Thấy type, size, version, ACL, EXIF có thể có | Không chứng minh body safe. |
| **OCR/document inspection** | Tìm nội dung trong PDF/ảnh theo scope | Có thể bỏ sót scan kém, file khóa hoặc embedded objects. |
| **Row sampling** | Giảm chi phí, đánh giá nhanh rủi ro | Không chứng minh toàn dataset sạch. |
| **SaaS API metadata** | Inventory workspace, sharing và object types | API pagination/permission/rate limit, có thể thiếu nội dung. |
| **Data-flow/egress logs** | Phát hiện bản copy và người nhận | Log không luôn có raw content hoặc source linkage. |

### Những trạng thái scan phải phân biệt

**NOT_SCANNED, RUNNING, COMPLETE_WITH_FINDINGS, COMPLETE_NO_FINDINGS_WITH_COVERAGE, PARTIAL_COVERAGE, UNSUPPORTED, DECRYPT_UNAVAILABLE, FAILED và STALE**. Nếu dữ liệu không đọc được, không được diễn giải **“không tìm thấy dữ liệu nhạy cảm”** thành **“được phép public”**.

### Scanner cũng là recipient

Một scanner có thể cần đọc/giải mã file nhạy cảm và tạo temporary files. Nó phải có **identity, purpose, least privilege, region restrictions, temp retention, metadata-only logs và cleanup**. Không tùy tiện gửi raw dataset cho AI scanner hoặc SaaS vendor chưa được duyệt để “đánh giá phân loại”.

## 9. Độ tin cậy của nhãn: manual, inherited và verified

Không phải nhãn nào cũng có cùng nguồn gốc hoặc độ tin cậy.

| Label source | Ví dụ | Cách sử dụng |
| --- | --- | --- |
| **Owner-declared** | Data owner gắn CONFIDENTIAL cho dataset | Cần review authority, scope và evidence. |
| **Schema-inherited** | Cột contactPhone có nhãn theo data catalog | Phù hợp khi đúng version/schema, chưa loại khả năng free text. |
| **Source-inherited** | Snapshot kế thừa protection floor của DB gốc | Bảo vệ bảo thủ; cần phân biệt full/partial snapshot. |
| **Classifier-proposed** | DLP tìm số giấy tờ trong PDF | Finding cần confidence/coverage và reviewer workflow. |
| **Policy-enforced** | Effective labelRef dùng để quyết định access | Cần version/approval và enforcement evidence. |
| **Derived/reclassified** | Bản đã mask được đánh giá lại theo recipient | Chỉ hợp lệ khi transform/risk evidence đầy đủ. |
| **Unknown/unverified** | Không truy cập được encrypted archive | Giữ restricted handling phù hợp, không tự public. |

### Provenance nên ghi

**labelRef, labelVocabularyRef, sourceType, sourceRevision, decisionRef, classifierVersion, observedAt, evidenceRef, approvalState và currentHandlingState**. Thông tin này giúp giải thích **vì sao một resource được gắn nhãn lúc tạo và vì sao phải thay đổi khi có nội dung mới**.

**Đừng dùng nhãn do client/API caller gửi để nới quyền.** Một tenant không thể tự ghi classification=PUBLIC cho object chứa hồ sơ của người khác rồi khiến gateway cho phép anonymous READ.

## 10. Phân loại object storage: từng object, version và metadata

Object storage là nơi dễ tạo bucket chung cho nhiều loại file, nhưng **mức nhạy cảm của bucket không phản ánh chính xác mọi object**. Các hệ thống hỗ trợ object-level labels/tags/metadata ở mức khác nhau; cần xem **effective policy và quyền đọc thực** thay vì chỉ kiểm tra có tag.

### Những thành phần cần kiểm kê

| Thành phần | Vấn đề cần xét |
| --- | --- |
| **Bucket/container** | Boundary, default deny, vùng lưu, IAM, replication, object lock, policy. |
| **Object key/path** | Tên có thể chứa email, account number hoặc thông tin nhạy cảm. |
| **Current version** | Nội dung và nhãn tại thời điểm truy cập. |
| **Noncurrent versions** | Nội dung lịch sử có thể còn PII đã xóa ở bản current. |
| **Delete marker** | Không chứng minh mọi phiên bản hay bytes đã bị xóa. |
| **Object metadata** | File name, EXIF, custom metadata, author, GPS, comments. |
| **Multipart/staging** | Phần tải chưa hoàn tất hoặc file chờ scan. |
| **Derived objects** | OCR, thumbnail, preview, transcoded media, search index. |
| **Replication copies** | Nhãn, version, key, quyền và retention ở đích có thể khác. |
| **Presigned/share links** | Access có thể cấp qua bearer link, thời hạn và cơ chế thu hồi riêng. |

### Ví dụ lỗi: file đã đổi nhãn nhưng old version vẫn tồn tại

Ngày đầu người dùng tải giấy tờ xác minh lên object-17.pdf với nhãn RESTRICTED. Một tuần sau bản current được thay bằng file hướng dẫn PUBLIC. **Không thể suy mọi version của object-17.pdf đều PUBLIC**. Nếu noncurrent version vẫn giải mã/truy cập được, vẫn phải bảo vệ theo nội dung cũ, kể cả khi catalog chỉ hiển thị current version.

### Các mức scope

**Object-level enforcement** hữu ích khi platform hỗ trợ đúng semantics; với nhiều object thuộc các boundary khác nhau, **tách bucket theo purpose/tenant/classification** có thể đơn giản hơn là một policy quá phức tạp trong bucket chung. Tuy vậy tách bucket không tự bảo đảm uploads, exports, presigned URLs và inherited permissions được kiểm soát; cần test effective access.

## 11. Managed database, data warehouse và lakehouse

Database có thể chứa **field/row labels**, trong khi warehouse/lakehouse thường tạo nhiều bảng dẫn xuất và file dạng Parquet/CSV. Classification phải đi từ **schema/row scope đến query result và export**.

| Layer | Đối tượng phân loại | Rủi ro |
| --- | --- | --- |
| **Source DB** | Database, table, column, row, JSON field | Nhãn bảng thấp bỏ sót trường PII trong free text hoặc JSON. |
| **Read replica** | Dataset và các quyền read riêng | Replica được cấp quyền rộng hơn SoR. |
| **Materialized view** | Kết quả join/aggregate | View mới có thể link nhiều nguồn nhạy cảm. |
| **Data warehouse table** | Imported data, partition, column | ETL đưa toàn bộ raw data vào analytics. |
| **Object lake files** | Parquet/CSV/Avro và versions | Cloud IAM cấp read raw files, bypass SQL policies. |
| **Notebook/query results** | Temporary table, result cache, export | Một query được duyệt tạo bản copy ngoài retention. |
| **Warehouse snapshots/backups** | Historic database state | Dữ liệu đã xóa/đổi nhãn còn trong snapshot cũ. |

### Dữ liệu dẫn xuất không tự giảm nhạy cảm

Một join giữa **order status, device fingerprint và contactRef** có thể tăng khả năng liên kết hành vi với cá nhân. Một query aggregate với group size rất nhỏ có thể vẫn lộ thông tin. Phân loại đầu ra phải xét **cardinality, purpose, recipient auxiliary data và nguy cơ inference**, không chỉ số cột tên riêng đã bị loại.

### Access control ở tầng SQL chưa chắc bảo vệ file gốc

Nếu warehouse dùng column masking trong SQL nhưng người dùng có thể tải **underlying object files** bằng cloud IAM, họ có thể bỏ qua view mask. Cần kiểm tra **mọi data plane**: query endpoint, object storage, snapshot restore, service account, export và temporary query results.

### Dữ liệu lưu trong JSON/free text

Việc column name là payload hoặc notes không có nghĩa vô hại. Nested JSON, UDF outputs và error tables có thể chứa secret/PII chưa có schema tường minh. Nên dùng **schema contract, content sampling có phạm vi, strict allowlist và detector coverage**.

## 12. Phân loại dữ liệu trong SaaS: record, workspace và sharing

SaaS làm giảm quyền truy cập infrastructure của khách hàng nhưng **không giảm nhu cầu phân loại**. Ví dụ CRM, support-ticketing, collaboration, project-management và cloud document suite đều chứa dữ liệu do người dùng tạo.

### Các scope phân loại

| Scope SaaS | Ví dụ | Biện pháp cần xét |
| --- | --- | --- |
| **Tenant/workspace** | Tổ chức dùng một SaaS instance | Baseline policy, data owner, residency, SSO/MFA. |
| **Group/team/project** | Workspace chung với vendor | Membership, invite rights, external access, purpose. |
| **Record/object** | Customer contact, support ticket, deal | Field-level scope, attachment label, export restrictions. |
| **Document/file** | Hợp đồng, bản vẽ, bảng dữ liệu | Nhãn nội dung, link sharing, version history và previews. |
| **Comments/free text** | Người dùng tự nhập PII/secrets | Policy cho unstructured data và cảnh báo nhập thừa. |
| **Automation/integration** | SaaS webhook, API token, sync task | Recipient và data fields thực chuyển. |
| **Report/dashboard** | Query result hoặc saved view | Số liệu aggregate vẫn có thể liên kết cá nhân. |
| **SaaS export/backup** | CSV, archive, vendor copy | Retention, deletion, access và attestations. |

### Nhãn trong SaaS không tự có ở bản export

Một document có nhãn RESTRICTED trong SaaS có thể bị tải thành PDF, gửi email hoặc copy qua API integration. Các metadata bảo vệ ở source có thể **không theo file sang công cụ khác**. Cần **egress controls, watermark/redaction khi phù hợp, recipient rules, copy lineage và hướng dẫn sử dụng**; không giả định nhãn chỉ nằm trong UI SaaS luôn bảo vệ được file đã xuất.

### Nếu SaaS không hỗ trợ gán nhãn chi tiết

Các phương án gồm **không tải dữ liệu rủi ro cao vào SaaS**, tách workspaces, dùng reference thay raw data, chỉ tích hợp subset, hạn bulk exports, cấp quyền theo role/group, khóa external sharing hoặc dùng công cụ DLP/CASB nếu thực sự tương thích. **Biện pháp bù trừ phải được kiểm chứng**, không chỉ ghi “provider compliant”.

## 13. SaaS connectors, OAuth scopes, APIs và marketplace apps

Một ứng dụng bên thứ ba được kết nối với SaaS có thể đọc/đồng bộ dữ liệu rộng hơn mục đích ban đầu nếu scope quá lớn. Phân loại phải tác động tới **quyền của integration**, không chỉ user-facing document labels.

| Câu hỏi | Ví dụ kiểm tra |
| --- | --- |
| **Ứng dụng nào?** | AppRef, publisher, contract, owner và purpose. |
| **Scopes gì?** | READ_ALL_CONTACTS so với READ_ASSIGNED_TICKET_FIELDS. |
| **Dữ liệu nào thực đi?** | Hàng/cột, attachments, comments, history, metadata. |
| **Ai có quyền consent/admin approve?** | Identity và thẩm quyền của admin/caller. |
| **Có onward sharing?** | Subprocessors, analytics vendor, marketplace extensions. |
| **Lưu ở đâu?** | Region, tenant, vendor-managed database, backup. |
| **Xóa/thu hồi thế nào?** | Revoke token không tự xóa những bản đã đồng bộ. |
| **Version đổi thì sao?** | SaaS API hoặc app xin thêm quyền, payload thêm field mới. |

### Scope tối thiểu

Nếu integration chỉ tạo phiếu giao hàng, **shipmentRef, destination scope và contact relay** có thể đủ. Không cần cấp quyền đọc toàn CRM, comments lịch sử, danh sách identity documents hoặc mọi attachment. Khi SaaS không hỗ trợ scope nhỏ, cần **proxy hoặc service broker lọc dữ liệu**, hoặc cân nhắc không tích hợp.

### Dữ liệu được gửi đi trước khi revoke

Sau khi thu hồi OAuth token, đối tác **có thể vẫn giữ copies**. Quy trình phải nối tới copy lineage, contractual deletion, retention và attestation. Không báo “đã xóa ở vendor” chỉ vì revoke thành công.

## 14. Resource tags, labels và cloud-native enforcement

Cloud platforms có thể cung cấp **resource tags, IAM conditions, data labels, governance catalog, classification findings, encryption policies và DLP tools**. Chúng có ngữ nghĩa khác nhau; **không phải mọi tag dùng được trong mọi API action hoặc resource type**.

### Mô hình hai lớp

1. **Data classification registry**: sự thật về content scope, label/record class, purpose, owner và policy version.
2. **Control-plane resource attributes**: ánh xạ những quyết định cần thiết sang bucket/database/topic/SaaS workspace/backup policy, với effective access tests.

### Ví dụ mapping từ dữ liệu sang control

| Classification/obligation | Action cần enforcement |
| --- | --- |
| RESTRICTED document | DENY anonymous READ, hạn external SHARE, owner review trước EXPORT. |
| CONFIDENTIAL contact fields | Column/record access hạn chế, mask ở view được duyệt, audit bulk export. |
| INTERNAL operational reports | Chỉ workforce/service roles phù hợp; không public link mặc định. |
| Customer data với residency scope | Chỉ storage/copy regions được duyệt, kiểm tra replicas và vendor. |
| Records dưới valid hold | Ngăn disposition trái hold; không mở quyền dùng dữ liệu cho mục đích khác. |
| Test dataset | Ưu tiên synthetic/verified masked, TTL và isolation. |

**Tag/classification là một điều kiện của policy**, không phải chính policy. Ví dụ một resource có tag CONFIDENTIAL nhưng public ACL vẫn có thể lộ nếu policy không gắn tag vào enforcement hoặc một đường API cho phép bypass.

### Điều cần kiểm tra theo vendor

- Policy có hỗ trợ **resource tags**, **object tags**, **data classifications** hoặc **request context** theo action hay không?
- Condition keys có áp được cho **COPY, SHARE, RESTORE, EXPORT, LIST, DOWNLOAD, DELETE, DECRYPT** không?
- Bản copy có **inherit metadata và effective policy** không?
- Khi tag bị xóa/sai, **deny-by-default** có thực sự xảy ra không?
- Một IAM role ở account khác có thể bypass qua resource policy/KMS grant không?

## 15. IAM, ABAC, RBAC và quyền theo bối cảnh dữ liệu

**RBAC** dùng vai trò, còn **ABAC** bổ sung thuộc tính như label, tenant, purpose, region, actor clearance hoặc action. Trong cloud, hai cách thường kết hợp; **label của dataset không tự làm người có role admin trở thành người nhận được phép**.

### Decision tuple

~~~text
accessDecision = f(
  principalIdentity,
  principalRoleAndTrustedAttributes,
  requestedAction,
  resourceAndObjectIdentity,
  effectiveDataClassification,
  tenantAndSubjectScope,
  approvedPurpose,
  locationAndRecipient,
  currentHoldAndLifecycleState,
  policyVersion
)
~~~

| Action | Ví dụ điều kiện |
| --- | --- |
| **READ** | Actor được phép xem đúng tenant/record/purpose, masking theo field. |
| **WRITE/INGEST** | Data contract và nguồn được duyệt, không nhận extra fields. |
| **COPY/EXPORT** | Recipient/destination hợp lệ, label/retention có thể enforce tại đích. |
| **SHARE** | External recipient đã duyệt và onward sharing kiểm soát. |
| **RESTORE** | Approved recovery purpose, isolated environment và current decisions. |
| **DELETE** | Retention/hold/dependency eligibility và approval tương ứng. |
| **DECRYPT** | Key grant scope phù hợp, không làm mở dữ liệu qua đường khác. |
| **CLASSIFY/RECLASSIFY** | Owner/reviewer có thẩm quyền, evidence và audit. |

### Không tin tenant/purpose do request tự khai

Một client có thể gửi tenantRef=A, purpose=SUPPORT hoặc label=PUBLIC trong request. **Identity, object ownership, workflow purpose và current classification** cần được resolve từ nguồn tin cậy. Nếu API chỉ kiểm tra nhãn nhưng không kiểm tra tenant/object, người dùng tenant A có thể đọc dữ liệu tenant B cùng mức nhạy cảm.

### “Reader can export” là một quyết định riêng

Một nhân viên được phép xem một ticket RESTRICTED trên UI để giải quyết công việc không đương nhiên được phép **bulk export toàn bộ các ticket** hoặc chuyển chúng sang một SaaS mới. Phân quyền nên xét **action, volume, recipient, purpose và data category**, không chỉ quyền “READ”.

## 16. Encryption, KMS và label không phải một khái niệm

Mã hóa giúp bảo vệ **data at rest/in transit** theo thiết kế, nhưng classification đánh giá **nội dung và các điều kiện xử lý**. Một file đã mã hóa vẫn có thể chứa dữ liệu RESTRICTED; người được cấp quyền decrypt sẽ thấy plaintext.

### Những tình huống cần xem xét

| Tình huống | Nhận định đúng |
| --- | --- |
| Bucket mã hóa bằng key mặc định của cloud | Không chứng minh file bên trong là PUBLIC. |
| DB snapshot với customer-managed key | Vẫn phải hạn quyền RESTORE, DECRYPT, COPY và key grants. |
| Key được replicate cross-region | Residency và quyền phụ thuộc vào key/copy thực ở region nhận. |
| Shared KMS key bảo vệ nhiều datasets | Hủy key có thể phá dữ liệu hợp lệ/hold; không dùng làm cách xóa từng record. |
| Tokenization ở SaaS integration | Token mapping/key vault vẫn cần classification và access control. |
| Client-side encryption | SaaS có thể không scan nội dung; không đồng nghĩa không cần inventory. |
| TLS tới vendor | Bảo vệ luồng truyền, không hạn chế vendor lưu/đọc lại dữ liệu. |

### Khi không có quyền decrypt để scan

Nếu scanner không có quyền giải mã, kết quả phải thể hiện **DECRYPT_UNAVAILABLE hoặc PARTIAL_COVERAGE**, kết hợp classification từ source/metadata đã xác minh. Không cấp quyền rộng cho scanner chỉ để “đọc cho hết” khi chính sách/region không cho phép; có thể dùng approved local scan hoặc owner attestation với giới hạn rõ.

## 17. Data residency và cross-border processing

Classification đa chiều có thể bao gồm **điều kiện vị trí lưu, xử lý và chia sẻ**, không chỉ mức độ nhạy cảm. Một dataset RESTRICTED có thể hợp lệ ở region A cho recovery, nhưng chưa được phép được copy sang region B để analytics.

### Những nơi thường bị bỏ sót khi kiểm kê vị trí

- Primary DB và **read replicas**.
- Object bucket, **noncurrent versions, backups và archival tier**.
- Managed SaaS tenant, **subprocessors và vendor-managed backups**.
- CI/CD artifacts, debugging logs, crash dumps và support tickets.
- Data warehouse compute regions, **temporary query results và exports**.
- AI provider request storage, embeddings, evaluation traces hoặc tool output.
- Disaster-recovery snapshots, incident forensic copies và offline media.

### Phân loại không thay đánh giá quy định

Không tồn tại một quy tắc **“RESTRICTED phải ở quốc gia X”** đúng cho mọi tổ chức và mọi dữ liệu. Cần xác định **jurisdiction, loại dữ liệu, mục đích, contractual obligations, cross-border transfer conditions và region control** với owner có thẩm quyền. Policy engine kiểm tra **destination được duyệt** thay vì tự suy từ nhãn.

### Phân biệt vị trí storage và vị trí access

Dữ liệu lưu trong region A vẫn có thể được **đọc hoặc xử lý từ region B** qua SaaS admin, external vendor, remote support, query engine hoặc API. Đánh giá ranh giới cần xét **data plane, control plane, operators/recipients và exports**, không chỉ field Region trên dashboard.

## 18. Backup, snapshot, replica và lịch sử phiên bản

**Bản sao lịch sử vẫn mang dữ liệu nhạy cảm ở thời điểm tạo**, dù hệ thống nguồn hiện đã xóa field hoặc đổi nhãn. Một database snapshot hoặc object version có thể chứa hồ sơ đã bị correction/deletion sau đó.

| Bản sao | Quyết định phân loại cần có |
| --- | --- |
| **Full snapshot/backup** | Protection floor của toàn scope dữ liệu có thể phục hồi; source schema/label revision. |
| **Incremental backup** | Nhãn artifact thực chứa và nhãn của restore point ghép cùng base/chain. |
| **Read replica/DR copy** | Effective data, quyền, vùng, key, owner và label propagation tại đích. |
| **Object noncurrent versions** | Phân loại version cũ theo content, không theo current object. |
| **Cold archive** | Data class/record class, retrieval rights, lifecycle, hold và evidence. |
| **Isolated restore/test clone** | Bản copy mới với owner/purpose/label/TTL, không được coi là tạm không cần quản lý. |
| **SaaS-managed backup** | Scope nhà cung cấp xử lý, khả năng xóa, retention và attestations. |

### Nhãn của incremental khác nhãn của restore point

Full backup F0 có identityDocument RESTRICTED; incremental I1 chỉ chứa thay đổi order status INTERNAL. **I1 artifact có thể không chứa raw ID**, nhưng restore point ghép F0 + I1 vẫn có khả năng phục hồi identityDocument nếu không có thay đổi loại bỏ nó đúng logic. Không hạ nhãn **toàn chuỗi** vì phiên bản incremental mới nhất có dữ liệu ít nhạy cảm.

### Restore phải áp chính sách hiện hành

Khi một bản backup cũ được khôi phục, cần đối soát **deletion/correction decisions, current labels, tenant authorization, secret revocations và retention holds** trước khi mở dữ liệu cho người dùng. Việc restore thành công về checksum không chứng minh bản dữ liệu được phục vụ hợp lệ.

### Phân loại không tự cấp quyền xóa

Nhãn RESTRICTED giúp chọn control, nhưng **eligibility để xóa backup** phải xét retention schedule, record class, legal hold, backup dependencies và recovery objectives. Không tùy tiện hủy full base hoặc shared KMS key chỉ vì một record đã đủ điều kiện xóa.

## 19. Cloud logging, telemetry và error reporting là dữ liệu cần phân loại

Object hoặc database đã được phân loại đúng nhưng **logs/traces** có thể ghi lại raw payload, URL parameters, headers, SQL bind values, exception messages, AI prompts hoặc file paths. Log store có thể trở thành **bản sao khối lượng lớn có quyền rộng hơn và retention dài hơn SoR**.

### Ví dụ phân loại log

| Log field | Ví dụ | Handling |
| --- | --- | --- |
| routeTemplate, status, duration | Operational metadata | Structured allowlist và retention phù hợp. |
| correlationRef opaque | Có thể liên kết request | Giới hạn scope và không nhúng email/phone. |
| accountRef/customerRef | Pseudonymous/linkable ID | Chỉ khi cần, access/audit riêng. |
| Full request body | Có thể đủ mọi data categories | Không ghi mặc định. |
| Authorization/Cookie | Session credentials | Không ghi giá trị. |
| SQL bound parameters | PII, token, free text | Không bật raw parameter logging trong production nhạy cảm. |
| AI prompt/tool output | Có thể chứa dữ liệu cá nhân và bên thứ ba | Metadata/tokens/status, không raw text. |
| Error screenshot/core dump | Có thể chứa PII/secrets | Quản lý như artifact nhạy cảm riêng. |

**Không đồng nhất mức DEBUG/ERROR với classification.** Một dòng ERROR có raw contact/secret có thể nhạy cảm hơn một dòng DEBUG chỉ ghi retryAttempt. Quyết định phải dựa **event schema và nội dung thực**, không chỉ tên log level.

### Egress sang observability vendor

Agent, collector, queue/DLQ, APM, SIEM và external vendor có thể tạo nhiều copies. Trước khi gửi, dùng **field allowlist tại nguồn**, sau đó bổ sung redaction/filtering trong processor như defense in depth. Nếu collector lưu raw spool rồi mới scrub, dữ liệu đã được thu ở một nơi khác.

### Giới hạn retention của log

Audit records có thể có purpose và nghĩa vụ riêng; debug logs không nên mặc định giữ cùng thời hạn lâu nhất. Khi phát hiện PII lỡ ghi, cần kiểm kê **log store, index, dashboard export, incident ticket, backup và vendor copy**, không chỉ xóa một search result.

## 20. AI/ML trên cloud: prompts, datasets, embeddings và outputs

Cloud AI services, hosted LLMs, vector databases và ML training pipelines có thể đưa dữ liệu qua **nhiều lớp đầu vào và bản dẫn xuất**. Classification phải được xem ở cả **prompt, retrieved context, tool calls, evaluation/training set, embeddings, model outputs và logs**.

| Asset AI | Rủi ro | Hướng phân loại/kiểm soát |
| --- | --- | --- |
| **Training/evaluation dataset** | Dữ liệu cá nhân được tái sử dụng ngoài purpose gốc | Data category/consent-condition review, minimization, approved recipient. |
| **RAG source documents** | Access control của tài liệu gốc bị bỏ qua | Giữ label/ACL lineage tới document chunks. |
| **Embedding/vector index** | Có thể liên kết hoặc suy luận nội dung nguồn | Phân loại theo risk, truy cập và lifecycle bản dẫn xuất. |
| **User prompt** | Người dùng dán PII, secrets, hồ sơ bên thứ ba | Input minimization và policy routing trước model. |
| **Tool input/output** | CRM/order/customer lookup trả quá nhiều field | Tool-scoped action/record/field authorization. |
| **AI generated summary** | Mô hình nhắc lại thông tin nhạy cảm hoặc tạo suy diễn về cá nhân | Phân loại output theo nội dung/risk, kiểm soát recipient. |
| **Prompt tracing/feedback** | Full text nằm trong logging/vendor analysis | Metadata-only events, retention và controls riêng. |
| **Fine-tuned artifact/model** | Có thể chứa rủi ro ghi nhớ dữ liệu từ training | Đánh giá mô hình, mục đích, kiểm thử và model lifecycle. |

### Ví dụ nguyên tắc giảm dữ liệu

Một chatbot trả lời “đơn hàng của tôi đang ở đâu?” thường chỉ cần **orderRef có thẩm quyền, shipmentStatus, ETA nếu có và ngôn ngữ phản hồi**. Không cần gửi full customer profile, giấy tờ xác minh, 200 ticket cũ hoặc lịch sử thanh toán sang model provider.

### Không gọi mọi embedding là anonymous

Vector không hiển thị email dưới dạng plaintext nhưng có thể liên quan nội dung nhạy cảm, truy vấn tương tự hoặc tái liên kết qua metadata/auxiliary data. Vì vậy **classification và retention của embedding** cần xét nguồn, mục đích, quyền tìm kiếm và khả năng suy luận, không chỉ định dạng số.

## 21. Dữ liệu masking, tokenization, aggregation và synthetic copies

**Tối thiểu hóa dữ liệu** có thể giảm exposure trước khi chia sẻ cho SaaS, analytics hoặc QA, nhưng không phải mọi phép biến đổi đều cho phép tự hạ phân loại.

| Phép biến đổi | Lợi ích | Giới hạn cần kiểm chứng |
| --- | --- | --- |
| **Projection/drop fields** | Không xuất những thuộc tính không phục vụ purpose | Raw file/staging/index/log có thể vẫn giữ nội dung. |
| **Static masking** | Thay tên/địa chỉ thật bằng giá trị kiểm thử | Free text/quasi-ID có thể còn nhận diện được. |
| **Dynamic masking** | Ẩn khi đọc qua policy-aware query | Underlying storage/snapshot vẫn có raw values. |
| **Tokenization** | Consumer không cần plaintext identifier | Mapping/key vault và token linkability vẫn nhạy cảm. |
| **Hashing** | Giảm hiển thị chuỗi gốc | Email/phone low entropy dễ dò; hash ổn định cho phép join. |
| **Aggregation** | Giảm row-level detail | Nhóm nhỏ, differencing hoặc repeated queries gây suy luận. |
| **Redaction** | Loại nội dung chọn lọc khỏi document/output | Hidden text, metadata, attachments, OCR và image pixels có thể còn. |
| **Synthetic data** | QA không cần production copy | Phải kiểm tra tính giống cá nhân thật, memorization và nguồn tạo. |

### Reclassify bản dẫn xuất khi nào?

Chỉ sau khi có **transform manifest, output identity/version, test coverage, risk of re-identification, purpose/recipient review và evidence**. Ví dụ bản synthetic QA đạt điều kiện có thể có label riêng, trong khi **raw snapshot nguồn vẫn RESTRICTED** và không được tự hạ nhãn.

### Data minimization ngay trước SaaS egress

Khi gửi dữ liệu từ DB sang CRM, **chọn đúng columns/rows và relay references** trước khi gọi SaaS API. Không đưa full entity vào webhook rồi hy vọng provider sẽ bỏ field thừa, vì dữ liệu đã rời khỏi boundary.

## 22. Retention, legal hold và deletion trên Cloud/SaaS

**Classification level không định nghĩa thời hạn lưu giữ**. Retention cần dựa trên **purpose, record class, event trigger, contractual/legal obligations, recovery needs và hold decisions** được duyệt. Cùng nhãn CONFIDENTIAL nhưng hồ sơ hỗ trợ tạm thời và hồ sơ giao dịch có thể có thời hạn khác.

### Các copy cần xét khi đủ điều kiện disposition

1. **Source rows/objects** ở managed DB/SaaS, kể cả file attachments.
2. **Read replicas, materialized views, search indexes và caches**.
3. **Object versions, snapshots, backups, PITR logs và archives**.
4. **Warehouse/lake imports, notebooks, exported CSV/Parquet**.
5. **SaaS connectors, vendors, subprocessors và offline copies**.
6. **Observability traces, debug logs, error reports và incident artifacts**.
7. **Test/dev/QA restore copies** và CI artifacts.
8. **AI prompts, derived embeddings, indexes và model-related stores** theo khả năng/điều kiện áp dụng.

### Xóa được ở SoR chưa chắc xóa hết

Một DELETE tại database chính có thể không chạm **noncurrent object versions, backup bất biến, SaaS archive hoặc vendor copy**. Cần trạng thái theo từng nơi: **NOT_ELIGIBLE, ELIGIBLE, SCHEDULED, EXECUTED, VERIFIED, PENDING_LOCK_EXPIRY, PROVIDER_ATTESTED, PARTIAL/EXCEPTION**. Không gọi mọi trạng thái là “xóa xong”.

### Restore-time reconciliation

Backup giữ lịch sử có thể làm dữ liệu đã xóa xuất hiện trở lại khi restore. Do đó **deletion/correction/label ledger** có nguồn đáng tin độc lập bản backup cũ; restore trong vùng cách ly; áp current decisions, ACL, tenant isolation và secret revocation trước promotion.

### Cloud/SaaS vendor limitations

Khách hàng có thể không truy cập được các backup nội bộ của SaaS provider. Khi đó cần dựa trên **product capabilities, contract, retention/erasure commitments và attestations** phù hợp. Ghi đúng loại bằng chứng: một lời xác nhận theo lịch không tự bằng “đã xóa vật lý từng storage block”.

## 23. Classification drift và reclassification theo sự kiện

Cloud assets thay đổi rất nhanh: file mới được tải lên, schema có cột mới, SaaS integration bật thêm scope, model pipeline tạo bảng dẫn xuất. Nhãn gắn một lần khi resource được provision dễ **không còn phản ánh content thực**.

### Trigger điển hình

| Trigger | Ví dụ | Phản ứng |
| --- | --- | --- |
| **New content** | Upload ID document vào bucket trước đó chỉ có ảnh sản phẩm | Cập nhật object label và resource protection floor. |
| **Schema change** | Thêm phone/identityNumber vào bảng INTERNAL | Schema/field classification review, scan & access tests. |
| **Content detection** | DLP tìm secret trong ticket free text | Restrict read/export, owner review và incident rotation nếu cần. |
| **New SaaS connector** | CRM app được cấp READ_ALL_CONTACTS | Recipient/purpose/scope review trước sync. |
| **Cross-region replication** | Bản DR thiếu tag/IAM hiện hành | Copy-level reconciliation và policy enforcement. |
| **Derived dataset** | Join nhiều bảng tạo khả năng tái nhận diện | Đánh giá lại output, không inherit mức thấp nhất. |
| **Masked export** | Một file QA đã scrub | Verify transform output và classification decision riêng. |
| **Deletion/correction** | Source đã xóa contact nhưng backup còn | Bảo vệ historical copies và restore suppression. |
| **Provider feature change** | SaaS đổi permission model hoặc API fields | Revalidate controls, detect new egress. |
| **Policy/version upgrade** | Taxonomy đổi nghĩa RESTRICTED | Migration và mapping lại effective handling. |

### Hai nhãn cần được lưu

**classificationAtCapture/AtCreation** cho audit; **currentEffectiveHandlingDecision** cho quyền và xử lý hiện tại. Không xóa dấu vết lịch sử chỉ để dashboard đồng nhất, nhưng cũng không giữ **quyền cũ** khi đã phát hiện dữ liệu nhạy cảm hơn.

### Stale label xử lý ra sao?

Nếu source manifest/version không còn khớp, đánh dấu **STALE_REVIEW_REQUIRED** và hạn chế hành động tăng rủi ro (public, external copy, bulk export, general QA restore) tới khi đánh giá lại. Không coi label chưa cập nhật là lời cho phép tiếp tục chia sẻ.

## 24. Quy trình phân loại trong chu kỳ phát triển ứng dụng

Classification hiệu quả phải được áp **trước khi dữ liệu được thu/chuyển**, không đợi scan vài tháng sau rồi mới phát hiện một SaaS chứa dữ liệu không phù hợp.

~~~mermaid
flowchart TD
    A["Yêu cầu sản phẩm / tính năng"] --> B["Purpose, data field necessity, recipient review"]
    B --> C["Data contract & schema classification"]
    C --> D["IaC/SaaS connector destination policy"]
    D --> E["Deploy private resources with safe defaults"]
    E --> F["Content ingest + trusted label provenance"]
    F --> G["Discovery and coverage verification"]
    G --> H{"Classification and controls match?"}
    H -->|Yes| I["Allow scoped read/use/share under policy"]
    H -->|Unknown| J["Restrict + owner review"]
    H -->|No| K["Block exposure + remediate"]
    I --> L["Monitor content, schema, IAM, copies, lifecycle"]
    J --> L
    K --> L
    L --> M["Reclassification, retention, deletion evidence"]
~~~

### Những điểm kiểm soát nên tự động hóa

- **PR/schema review:** field mới có category, label, purpose, retention và owner?
- **IaC validation:** bucket/database mới private by default, region/key/roles đúng chính sách?
- **SaaS connector approval:** OAuth scopes, fields, recipients và vendor được duyệt?
- **Ingest contract:** reject/drop fields ngoài allowlist, không log raw payload?
- **DLP/scan:** cover được dữ liệu thực, UNKNOWN có bị chặn chia sẻ?
- **Access test:** anonymous/external/other-tenant readers không đọc được?
- **Copy event:** export/snapshot/restore có lineage và policy ở destination?
- **Lifecycle:** TTL/retention/hold/backup dependency được đăng ký?

### Không biến scanner thành single point of truth

Nếu scanner unavailable, không nên **mặc định PUBLIC** để business tiếp tục chạy. Tùy mức rủi ro có thể **ghi private vào vùng được phép và review sau**, nhưng không phát hành ra recipient ngoài scope hoặc tự bỏ qua classification mandatory. Availability của chức năng phải được thiết kế cùng fail-safe policy, không phụ thuộc việc vô hiệu hóa kiểm soát bảo vệ dữ liệu.

## 25. Policy-as-data: một mô hình phân loại và kiểm soát cho Cloud/SaaS

Ví dụ YAML sau là **mẫu logic để xây policy registry**, không phải syntax áp dụng trực tiếp cho một cloud provider hoặc SaaS cụ thể. Các tên policy/role/condition cần được map qua tính năng thật, có tests và review.

~~~yaml
cloudDataClassificationPolicy:
  policyId: CLOUD_DATA_CLASSIFICATION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  governanceOwnerRole: data_protection_governance
  sourceDataOwnerRole: dataset_owner
  cloudSecurityReviewerRole: cloud_security
  approvedLabelVocabularyRef: DATA_LABELS@2.0
  approvedCategoryRegistryRef: DATA_CATEGORIES@2.0
  approvedPurposeRegistryRef: PROCESSING_PURPOSES

  trustedClassification:
    sourceInventoryRef: AUTHORITATIVE_DATA_INVENTORY
    sourceLabelRegistryRef: TRUSTED_FIELD_LABELS
    sourceOwnerRegistryRef: APPROVED_DATA_OWNERS
    trustClientSuppliedLabels: false
    requireContentScopeEvidence: true
    unknownDataAction: RESTRICT_AND_REVIEW
    unverifiedContentDefault: SOURCE_PROTECTION_FLOOR
    resourceFloorRule: HIGHEST_ACCESSIBLE_SENSITIVITY
    combineNonComparableConstraints: true
    preserveHistoricalLabelDecisions: true

  mandatoryMetadata:
    - assetRef
    - assetType
    - sourceSystemRef
    - sourceScopeManifestRef
    - ownerRef
    - purposeRef
    - recordClassRefs
    - labelVocabularyRef
    - currentHandlingDecisionRef
    - regionAndRecipientScopeRef
    - retentionPolicyRef
    - copyLineageRef

  cloudDestinations:
    requireApprovedAccountAndRegion: true
    requirePrivateByDefault: true
    prohibitAnonymousReadForNonPublicData: true
    requireScopedIdentityAndActionAuthorization: true
    requireKeyAndDecryptGrantReview: true
    verifyEffectiveIamNotOnlyResourceTags: true
    blockUnknownExternalCopy: true

  objectAndDatabaseControls:
    requireObjectVersionAwareness: true
    requireColumnAndRecordScopeWhenSupported: true
    blockRawUnderlyingFileBypass: true
    requireDerivedDatasetReclassification: true
    blockUnapprovedQueryResultExport: true
    requireScanCoverageForProposedDowngrade: true

  saasControls:
    requireWorkspaceOwner: true
    requireSharingAndConnectorInventory: true
    requireApprovedOauthScopes: true
    requireRecipientPurposeAndOnwardSharingReview: true
    preventUnapprovedBulkExports: true
    requireVendorRetentionAndDispositionPath: true
    noFieldLevelSecurityFallback: RESTRICT_OR_MINIMIZE_DATA

  transformations:
    requireTransformManifest: true
    requireSourceAndOutputVersionBinding: true
    requirePrivacyRiskAndLinkabilityReview: true
    requireIndependentOutputClassificationDecision: true
    prohibitDowngradeFromEncryptionOrHashingAlone: true
    requireApprovedMaskingForTestData: true

  copiesAndLifecycle:
    includeObjectVersionsAndReadReplicas: true
    includeBackupPitrAndSnapshots: true
    includeLogsCachesExportsAndTestCopies: true
    requireCopyLevelClassificationAndOwner: true
    requireRetentionTriggerAndValidHoldCheck: true
    requireRestoreTimeCurrentPolicyReconciliation: true
    requirePerCopyDispositionEvidence: true
    prohibitInfiniteRetentionByLabelAlone: true

  runtimeDecisions:
    actions: [READ, WRITE, COPY, SHARE, EXPORT, RESTORE, DELETE, DECRYPT]
    requireTrustedPrincipalAndTenantBinding: true
    requireApprovedPurposeForAction: true
    requireObjectAndActionLevelAuthorization: true
    failClosedForUnverifiedHighRiskEgress: true
    auditDecisionMetadataWithoutRawContent: true

  reviewTriggers:
    - new_sensitive_field_or_file
    - object_version_or_source_schema_change
    - new_saas_app_or_expanded_oauth_scope
    - new_vendor_region_or_account
    - new_dataset_join_or_ai_consumer
    - change_in_iam_kms_or_resource_policy
    - source_or_classifier_label_revision
    - masking_or_transformation_change
    - active_hold_retention_or_deletion_update
    - scan_coverage_loss_or_sensitive_data_finding
~~~

### Phân tích policy

**resourceFloorRule** chỉ dùng nếu có thang mức nhạy cảm tuyến tính phù hợp; các chiều khác như tenant, residency, purpose hay holds phải **giữ điều kiện độc lập**. **noFieldLevelSecurityFallback** có nghĩa khi SaaS không hỗ trợ bảo vệ từng field thì cần **giảm dữ liệu nhập hoặc hạn quyền/tách workspace**, không cho rằng có engine tự xử lý câu chữ đó.

### Không lấy YAML làm bằng chứng hoàn thành

Một registry có policy APPROVED nhưng một bucket vẫn mở public hoặc một connector vẫn sync toàn CRM thì **control thực tế chưa đạt**. Bắt buộc kiểm tra **effective IAM, KMS grants, actual exports, SaaS app scopes, object versions và copy destinations** với nguồn có thẩm quyền.

## 26. Manifest JSON: dataset có phân loại và bối cảnh cloud/SaaS

Manifest tách **classificationAtCreation** và **currentHandlingDecision**, đồng thời tránh đặt raw PII hoặc secrets trong catalog.

~~~json
{
  "assetRef": "asset-opaque-102",
  "assetType": "MANAGED_DATABASE_DATASET",
  "sourceSystemRef": "commerce-customer-service",
  "sourceScopeManifestRef": "source-scope-opaque-71",
  "sourceSchemaVersion": "v18",
  "createdAt": "2026-11-30T08:00:00Z",
  "ownerRef": "commerce-data-owner",
  "tenantScopeRef": "MULTI_TENANT_INTERNAL_SERVICE",
  "approvedPurposeRefs": [
    "ORDER_FULFILLMENT",
    "CUSTOMER_SUPPORT"
  ],
  "classificationAtCreation": {
    "labelVocabularyRef": "DATA_LABELS@2.0",
    "observedSourceRevision": 84,
    "dataCategoryRefs": [
      "CONTACT",
      "DELIVERY_LOCATION",
      "ORDER_REFERENCE"
    ],
    "confidentialityFloor": "CONFIDENTIAL"
  },
  "currentHandlingDecision": {
    "decisionRef": "decision-opaque-29",
    "policyRef": "CLOUD_DATA_CLASSIFICATION_BASELINE@3.0",
    "state": "APPROVED_WITH_RESTRICTIONS",
    "effectiveConfidentiality": "CONFIDENTIAL",
    "externalExportAllowed": false,
    "generalQaRestoreAllowed": false
  },
  "discovery": {
    "scanRef": "content-scan-opaque-23",
    "scannerPolicyRef": "CLOUD_DISCOVERY@2",
    "coverageState": "PARTIAL_COVERAGE",
    "unresolvedScopeCount": 1,
    "findingsEvidenceRef": "finding-evidence-opaque-9"
  },
  "storage": {
    "primaryLocationRef": "private-managed-db-region-a",
    "approvedRegionsRef": "CUSTOMER_REGION_SCOPE_A",
    "encryptionKeyRef": "key-opaque-4",
    "iamPolicyRef": "COMMERCE_SCOPED_DATA_ACCESS"
  },
  "copies": {
    "lineageRef": "copy-lineage-opaque-102",
    "knownCopyCount": 4,
    "unresolvedCopyCount": 0
  },
  "lifecycle": {
    "recordClassRefs": [
      "CUSTOMER_CONTACT_DATA",
      "ORDER_SUPPORT_REFERENCE"
    ],
    "retentionPolicyRef": "COMMERCE_DATA_RETENTION",
    "holdRegistryRef": "APPROVED_HOLD_REGISTRY",
    "dispositionState": "ACTIVE"
  }
}
~~~

### Điều cần đọc đúng

**CONFIDENTIAL** là mức bảo vệ theo ví dụ, không phải căn cứ hợp pháp cho mọi hoạt động xử lý. **PARTIAL_COVERAGE** nghĩa vẫn có content chưa được inspection. **KnownCopyCount** là kết quả từ registry ở thời điểm kiểm tra, không chứng minh không có shadow copies. **ApprovedRegionsRef** không tự ngăn remote operator ở ngoài region đọc dữ liệu.

### Khi manifest phải thay đổi

Một schema bổ sung identityDocument, một SaaS app mới kết nối hoặc một data owner nâng nhãn có thể đòi hỏi **currentHandlingDecision mới** mà vẫn giữ **classificationAtCreation** cho audit. Không chỉnh sửa lùi lịch sử để che quyết định sai; gắn decision/evidence mới và enforce thay đổi.

## 27. SQL catalog: mô hình kiểm kê tài sản và copy-level classification

Mô hình PostgreSQL bên dưới để **minh họa quản trị metadata**, không tự đọc dữ liệu production hoặc thay resource IAM. Quyền và dữ liệu catalog vẫn cần kiểm soát vì opaque references có thể liên kết với cá nhân/tổ chức.

~~~sql
CREATE TABLE cloud_data_asset (
    asset_ref                  text PRIMARY KEY,
    asset_type                 text NOT NULL,
    source_system_ref          text NOT NULL,
    source_scope_manifest_ref  text NOT NULL,
    owner_ref                  text NOT NULL,
    purpose_ref                text NOT NULL,
    tenant_scope_ref           text NOT NULL,
    source_schema_version      text NOT NULL,
    label_vocabulary_ref       text NOT NULL,
    source_label_revision      bigint NOT NULL,
    sensitivity_floor          text NOT NULL,
    current_handling_state     text NOT NULL,
    handling_policy_ref        text NOT NULL,
    scan_coverage_state        text NOT NULL,
    retention_policy_ref       text NOT NULL,
    created_at                 timestamptz NOT NULL,
    last_verified_at           timestamptz
);

CREATE TABLE cloud_asset_data_scope (
    asset_ref                  text NOT NULL
        REFERENCES cloud_data_asset(asset_ref),
    dataset_ref                text NOT NULL,
    record_class_ref           text NOT NULL,
    source_label_ref           text NOT NULL,
    source_revision            bigint NOT NULL,
    PRIMARY KEY (asset_ref, dataset_ref, record_class_ref)
);

CREATE TABLE cloud_asset_copy (
    copy_ref                   text PRIMARY KEY,
    source_asset_ref           text NOT NULL
        REFERENCES cloud_data_asset(asset_ref),
    object_version_ref         text,
    destination_type           text NOT NULL,
    destination_ref            text NOT NULL,
    account_or_tenant_ref      text NOT NULL,
    region_ref                 text NOT NULL,
    recipient_ref              text NOT NULL,
    purpose_ref                text NOT NULL,
    effective_label_ref        text NOT NULL,
    effective_access_state     text NOT NULL,
    encryption_key_ref         text,
    retention_policy_ref       text NOT NULL,
    copy_state                 text NOT NULL,
    last_verified_at           timestamptz
);

CREATE TABLE classification_decision_audit (
    decision_ref               text PRIMARY KEY,
    asset_ref                  text NOT NULL
        REFERENCES cloud_data_asset(asset_ref),
    action_ref                 text NOT NULL,
    policy_ref                 text NOT NULL,
    source_revision_checked    bigint NOT NULL,
    decision_state             text NOT NULL,
    reason_code                text,
    evidence_ref               text,
    reviewer_ref               text,
    decided_at                 timestamptz NOT NULL
);
~~~

### Khác biệt giữa asset và copy

**cloud_data_asset** mô tả nguồn/scope được phân loại; **cloud_asset_copy** mô tả các bản tại account, SaaS, archive hoặc region khác có quyền và lifecycle riêng. Không coi **một assetRef có trạng thái VERIFIED** là mọi copy đều đã được xác minh. Một export CSV từ warehouse sang SaaS phải có copyRef/recipient/destination/purpose rõ.

### Catalog không phải enforcement

Nếu database catalog báo PRIVATE nhưng resource policy thực có anonymous read, trạng thái hiệu lực phải lấy từ **cloud/SaaS provider APIs và kiểm tra danh tính**. Catalog cần **reconciliation** thay vì chỉ cập nhật từ kế hoạch IaC.

## 28. SQL báo cáo drift và các nơi có thể phân loại sai

Các truy vấn chỉ giúp **phát hiện candidate để review**, không tự tạo hoặc thay thế quyết định policy. Tên status là minh họa theo schema ở mục trước.

~~~sql
-- Asset có data scope RESTRICTED nhưng protection floor thấp.
SELECT DISTINCT a.asset_ref, a.sensitivity_floor,
       s.dataset_ref, s.source_label_ref
FROM cloud_data_asset AS a
JOIN cloud_asset_data_scope AS s
  ON s.asset_ref = a.asset_ref
WHERE s.source_label_ref = 'RESTRICTED'
  AND a.sensitivity_floor <> 'RESTRICTED';

-- Asset scan chưa đủ coverage hoặc chưa kiểm tra gần đây.
SELECT asset_ref, asset_type, scan_coverage_state, last_verified_at
FROM cloud_data_asset
WHERE scan_coverage_state IN (
    'NOT_SCANNED',
    'PARTIAL_COVERAGE',
    'UNSUPPORTED',
    'DECRYPT_UNAVAILABLE',
    'FAILED',
    'STALE'
);

-- Copy có effective access public cho dữ liệu không công khai.
SELECT a.asset_ref, a.sensitivity_floor,
       c.copy_ref, c.destination_ref, c.region_ref
FROM cloud_data_asset AS a
JOIN cloud_asset_copy AS c
  ON c.source_asset_ref = a.asset_ref
WHERE a.sensitivity_floor <> 'PUBLIC'
  AND c.effective_access_state = 'PUBLIC_OR_ANONYMOUS';

-- Asset có nhiều bản copy khác nhau về nhãn hiệu lực.
SELECT source_asset_ref,
       count(DISTINCT effective_label_ref) AS distinct_labels,
       count(*) AS known_copy_count
FROM cloud_asset_copy
GROUP BY source_asset_ref
HAVING count(DISTINCT effective_label_ref) > 1;

-- Bản copy đã hết ngữ cảnh sử dụng nhưng chưa có disposition outcome.
SELECT copy_ref, destination_type, purpose_ref, copy_state
FROM cloud_asset_copy
WHERE copy_state IN ('UNKNOWN', 'PENDING_DISPOSITION', 'REVIEW_REQUIRED');
~~~

### Vì sao không tự sửa nhãn bằng SQL?

Hai copies cùng source nhưng khác nhãn có thể là **một bản raw và một bản đã masking được review**; cần nhìn transform lineage trước khi coi lệch nhãn là lỗi. Ngược lại cùng nhãn không chứng minh quyền IAM tương đương. Phải kiểm tra **version, provenance, data content, classification decision và effective access**.

### Phát hiện drift source revision

Muốn so source_label_revision với nhãn hiện hành phải **đọc trusted data classification registry** qua connector hoặc sync được duyệt. Không tự suy một source revision mới luôn khiến classification tăng hoặc giảm; nội dung/scope thay đổi cần được xét cụ thể.

## 29. Mã giả: classification tại điểm ingest vào cloud

Gán nhãn an toàn cần được nối với **trusted identity, field/purpose contract, classification registry và destination policy**, không chờ đến khi object/bảng đã public mới scan.

~~~text
function classifyAndIngest(request, authenticatedPrincipal):
    actor = trustedIdentity.authenticate(authenticatedPrincipal)
    source = trustedSourceRegistry.resolve(request.sourceSystemRef)
    action = trustedWorkflow.resolveAllowedIngestAction(
        actor, source, request.workflowRef
    )
    if action is null:
        return DENY("UNAUTHORIZED_COLLECTION")

    approvedPurpose = trustedPurposeRegistry.resolve(
        action, source, actor
    )
    contract = trustedDataContractRegistry.getApprovedSchema(
        source, action, request.schemaVersion
    )
    if contract is null or approvedPurpose is null:
        return DENY("UNVERIFIED_PURPOSE_OR_SCHEMA")

    if request.hasUnknownFieldPaths(contract):
        return REJECT_WITHOUT_LOGGING_RAW_VALUES("UNAPPROVED_FIELDS")

    scope = trustedProjection.keepOnlyApprovedFields(request, contract)
    sourceLabels = trustedClassificationRegistry.resolveLabels(
        source, contract.version, scope.fieldPaths
    )

    if sourceLabels.incomplete:
        handling = trustedPolicy.protectionFloorForUnknown(source)
        releaseState = "RESTRICTED_PENDING_REVIEW"
    else:
        handling = trustedPolicy.composeLabelsAndContextObligations(
            sourceLabels, approvedPurpose,
            tenant = trustedTenantBinding.resolve(actor, source)
        )
        releaseState = "CLASSIFICATION_PENDING_VERIFICATION"

    destination = trustedDestinationRegistry.resolveApprovedPrivateTarget(
        approvedPurpose, handling, request.destinationRef
    )
    if destination is null:
        return DENY("DESTINATION_NOT_APPROVED")

    stored = trustedIngestService.writePrivateWithMetadata(
        minimized = scope,
        exactVersionBinding = true,
        destination = destination,
        handling = handling
    )
    finding = trustedScopedInspection.inspectIfRequired(
        stored.exactVersionRef, handling
    )
    decision = trustedClassificationEngine.evaluate(
        stored, sourceLabels, finding, approvedPurpose,
        currentPolicy = trustedPolicyRegistry.active()
    )

    registered = trustedCatalog.registerAssetCopyAndRetention(
        stored, decision, owner = source.ownerRef
    )
    if not registered:
        restrictAndCompensateOrQuarantine(stored)
        return REVIEW("LINEAGE_REGISTRATION_FAILED")

    if not decision.allowsScopedAccess:
        keepPrivateAndScheduleOwnerReview(stored, releaseState)
        return REVIEW(decision.reasonCode)

    trustedAccessEnforcer.applyAndVerifyEffectiveControls(stored, decision)
    return ACCEPT_METADATA_ONLY(stored.opaqueAssetRef, decision.ref)
~~~

### Các nguyên tắc đặc biệt

- **Client không quyết định label/tenant/purpose.** Những giá trị tự khai phải được xác minh với source, identity và registry.
- **Schema validation khác classification:** một field đúng kiểu vẫn có thể không cần hoặc thuộc dữ liệu nhạy cảm.
- **Scan kết thúc muộn:** chỉ lưu private trước khi có phê duyệt share/export và content coverage.
- **Registration failure:** nếu object đã tồn tại nhưng catalog chưa ghi nhận, không mở public và không bỏ mặc bản mồ côi.
- **Data contract drift:** producer bổ sung nested field làm phát sinh classification review chứ không tự chảy vào data lake.
- **Không log raw request khi reject**, kể cả middleware/error handler.

## 30. Mã giả: policy decision khi READ, SHARE, EXPORT hoặc COPY

~~~text
function authorizeCloudDataAction(principal, resourceRef, action, target):
    actor = trustedIdentity.authenticate(principal)
    resource = trustedAssetCatalog.getCurrentVersion(resourceRef)
    sourceContext = trustedLineage.resolveSourceScopes(resource)
    currentLabels = trustedClassificationRegistry.resolveEffective(
        sourceContext, resource.objectVersionRef
    )
    currentHoldAndRetention = trustedLifecycleRegistry.resolve(resource)

    if resource.isUnknownOrStale or currentLabels.incomplete:
        if action in ["SHARE", "EXPORT", "COPY", "PUBLIC_READ"]:
            return DENY_OR_REVIEW("UNVERIFIED_CLASSIFICATION")

    tenant = trustedTenantRegistry.resolveActorAndObjectScopes(actor, resource)
    purpose = trustedWorkflowRegistry.getApprovedPurpose(actor, action, resource)
    if not tenant.isAuthorized or purpose is null:
        return DENY("TENANT_OR_PURPOSE_NOT_AUTHORIZED")

    recipient = trustedRecipientRegistry.resolve(target)
    destinationPolicy = trustedDestinationPolicy.evaluate(
        recipient, action, currentLabels, currentHoldAndRetention
    )
    if not destinationPolicy.allowed:
        return DENY(destinationPolicy.reasonCode)

    decision = trustedPolicyEngine.evaluate(
        actor, action, resource, currentLabels, tenant, purpose,
        currentHoldAndRetention, destinationPolicy
    )
    if decision.isDenyOrReview:
        auditMetadataOnly(actor, action, resource.ref, decision)
        return decision

    if action in ["SHARE", "EXPORT", "COPY"]:
        if not trustedEnforcementVerifier.canPreserveControlsAtDestination(
            decision, recipient
        ):
            return DENY("DESTINATION_POLICY_NOT_ENFORCEABLE")

    result = trustedActionExecutor.executeScoped(decision)
    if result.createdCopy:
        trustedLineage.registerCopyWithOwnerPurposeRetention(result, decision)
    trustedAudit.recordMetadataOnly(decision.ref, result.outcome)
    return result.scopedOutcome
~~~

### Vì sao phải kiểm tra từng action?

Một support agent có thể được phép **READ một ticket được giao**, nhưng không được **EXPORT 10.000 records**, không được **SHARE toàn CRM** và không được **RESTORE toàn database vào QA**. Tương tự, quản trị viên backup có thể được phép **CREATE snapshot** nhưng không được cấp ngay quyền **DECRYPT hoặc COPY_TO_EXTERNAL_ACCOUNT**.

### Chống TOCTOU

Giữa thời điểm phân loại và thực thi, **record owner, label, IAM policy hoặc recipient grants** có thể thay đổi. Cần ràng buộc **resource identity/version và policy revision**, re-evaluate trước hành động nhạy cảm; nếu môi trường không hỗ trợ giao dịch thống nhất giữa clouds, dùng **gating, idempotency, reconciliation và compensation** có kiểm chứng.

## 31. State machine xử lý classification có kiểm chứng

Một bảng boolean isClassified=true không đủ diễn đạt việc scanner chưa đọc hết encrypted file, nhãn mới phát hiện hoặc bản sao ở region khác chưa áp IAM.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> SOURCE_LABEL_RESOLVING
    SOURCE_LABEL_RESOLVING --> RESTRICTED_UNKNOWN: Source or scope incomplete
    SOURCE_LABEL_RESOLVING --> INSPECTION_PENDING: Trusted source label found
    RESTRICTED_UNKNOWN --> INSPECTION_PENDING: Owner and scope verified
    INSPECTION_PENDING --> REVIEW_REQUIRED: Partial coverage or conflict
    INSPECTION_PENDING --> CLASSIFICATION_DECIDED: Evidence sufficient
    REVIEW_REQUIRED --> CLASSIFICATION_DECIDED: Authorized resolution
    CLASSIFICATION_DECIDED --> CONTROLS_VERIFYING
    CONTROLS_VERIFYING --> APPROVED_SCOPED_USE: Effective controls pass
    CONTROLS_VERIFYING --> RESTRICTED_UNKNOWN: Access or copy controls fail
    APPROVED_SCOPED_USE --> RECLASSIFICATION_REQUIRED: New source / schema / recipient
    RECLASSIFICATION_REQUIRED --> SOURCE_LABEL_RESOLVING
    APPROVED_SCOPED_USE --> LIFECYCLE_REVIEW: Retention trigger or hold event
    LIFECYCLE_REVIEW --> DISPOSITION_VERIFIED: Eligible copies processed
    LIFECYCLE_REVIEW --> APPROVED_SCOPED_USE: Valid retention or hold
    DISPOSITION_VERIFIED --> [*]
~~~

### Trạng thái cần gắn với scope

Nếu raw source đạt CLASSIFICATION_DECIDED nhưng SaaS copy ở region B chưa được kiểm chứng, **không nên đánh dấu mọi bản sao APPROVED**. Một request có thể hoàn thành phần catalog nhưng còn **COPY_POLICY_PENDING** ở recipient. Mỗi **object version, managed dataset, snapshot, restored copy và SaaS export** cần có trạng thái/evidence thích hợp.

### Cấp bảo vệ khi UNKNOWN

UNKNOWN không mặc định có nghĩa mọi dữ liệu đều RESTRICTED theo luật định, nhưng phải có **protection floor bảo thủ dựa nguồn và rủi ro**, quyền hẹp và owner review. Nếu một business workflow cần giữ hoạt động, có thể cho **private storage với access hạn chế** trong khi chờ scan, nhưng không mở external sharing hoặc dùng chưa đủ điều kiện.

## 32. Bằng chứng, kiểm chứng runtime và giới hạn của automation

Chỉ một danh sách “tài nguyên đã có nhãn” không đủ; cần biết **nhãn thực sự làm thay đổi quyền nào và dữ liệu có nằm trong scope đã scan không**.

| Bằng chứng | Hỗ trợ khẳng định | Không tự chứng minh |
| --- | --- | --- |
| Asset catalog và data map | Tài sản có owner/source/purpose được ghi nhận | Không có shadow copies ngoài catalog. |
| Schema registry và field labels | Field có định nghĩa classification/version | Free text, blob hoặc object versions đều được kiểm tra. |
| Scanner findings/coverage | Đã kiểm tra theo detectors và scope cụ thể | Toàn dataset không còn PII/secret. |
| Resource tags | Metadata cần thiết đã được gắn | IAM thực sự chặn anonymous/cross-account read. |
| IAM/KMS effective access tests | Một principal/action bị deny/allow đúng thời điểm | Mọi principal/copy/vùng có cùng kết quả. |
| SaaS connector inventory | Integration, scopes và owner đã biết | Vendor không giữ dữ liệu từ sync trước. |
| Export/copy event audit | Một transfer có reference và thời gian | Payload tối thiểu hoặc đích đã xóa dữ liệu. |
| Restore test | Backup có thể restore và áp current policy | Mọi historical bytes đã bị hủy vật lý. |
| Deletion/retention evidence | Artifact/copy cụ thể xử lý theo scope | Mọi bản SaaS/vendor/backup khác đã biến mất. |

### Kết quả có ba mức

**CONFIGURED:** policy/tag đã được tạo. **ENFORCED:** effective controls đã thử cho principal/action/target/version. **VERIFIED_WITH_SCOPE:** đã đối chiếu content coverage, copies và evidence với khoảng/đích xác định. Không dùng từ VERIFIED để chỉ một màn hình có tag hiển thị.

### Kiểm thử read/deny thật khi có thể

Đối với một object CONFIDENTIAL, thử **anonymous read** phải bị deny. Đối với tenant A, thử đọc record B phải bị deny. Đối với một export RESTRICTED, thử destination SaaS chưa duyệt phải bị deny. Các tests cần dùng **synthetic records, test accounts và không cấp quyền ngoài chính sách trong production**.

## 33. Quản trị rủi ro khi thiếu khả năng nhìn vào SaaS provider

SaaS có thể không cho khách hàng truy vấn **underlying storage, immutable backup versions hoặc internal content replicas**. Do đó classification chương trình phải ghi **giới hạn quan sát** thay vì tuyên bố tuyệt đối.

### Ba lớp thông tin

1. **Do khách hàng tự kiểm chứng:** tenant settings, data entered, API integration, export, user access, labels và shared links qua giao diện được hỗ trợ.
2. **Do provider tuyên bố/hợp đồng:** retention, backups, erasure, region, subprocessors, encryption, incident handling, audit capability.
3. **Chưa quan sát được:** copies không được API liệt kê, tác động của deletion ở backup nội bộ, thời điểm physical sanitization hoặc những giới hạn sản phẩm.

### Phân loại kèm assurance level

Một asset có thể có **dataSensitivity=RESTRICTED, policyState=RESTRICTED_AND_MONITORED, evidenceStrength=PROVIDER_ATTESTED_FOR_BACKUP_SCOPE**. Điều này trung thực hơn một nhãn COMPLIANT áp cho mọi thứ.

### Vendor risk và data minimization

Khi SaaS thiếu field/row scoping hoặc không cung cấp erasure/retention evidence đủ cho dữ liệu quá nhạy cảm, phương án hợp lý có thể là **không đưa raw data vào dịch vụ**, thay bằng reference/relay, sanitized extract, encryption theo design phù hợp hoặc chọn hệ thống khác. Không “giải quyết” bằng cách đặt tag PUBLIC để tiện tích hợp.

## 34. Roles và phân tách trách nhiệm trong chương trình phân loại

| Vai trò | Trách nhiệm chính | Không tự được phép |
| --- | --- | --- |
| **Data owner** | Xác định dữ liệu/mục đích, phê duyệt category/label và exceptions | Cấp quyền cloud root hoặc shared KMS vô hạn. |
| **Privacy/governance reviewer** | Xem legal/purpose/retention/transfer obligations và data subject impacts | Thao tác xóa backup không kiểm tra recovery. |
| **Cloud platform operator** | Tạo private resources, quản trị policy, inventories và runtime controls | Đọc plaintext RESTRICTED nếu không phục vụ nhiệm vụ. |
| **SaaS admin** | Workspace access, connectors, sharing/retention settings | Tự duyệt reuse data cho mọi mục đích khác. |
| **Security engineer** | IAM/KMS/DLP enforcement, incident review và audit controls | Tự hạ nhãn theo nhu cầu vận hành. |
| **Data engineer** | ETL/warehouse lineage, minimal projections, derived classification | Bulk export mọi raw dataset không có purpose. |
| **Backup/recovery owner** | Snapshot/restore dependency, DR, lifecycle | Phát hành bản restore cho QA khi không có approval. |
| **QA/developer** | Dùng synthetic/approved masked data theo project | Khôi phục raw production backup vào workspace cá nhân. |
| **Auditor** | Kiểm tra policy/decision/evidence | Truy cập mọi bản dữ liệu cá nhân/secret. |
| **Vendor/partner** | Thực hiện service theo contract/recipient scope | Onward share hoặc giữ vô thời hạn không được duyệt. |

### Separation of duties

Người **khai báo nhãn**, người **phê duyệt hạ nhãn**, người **thực thi policy**, và người **xác minh quyền/copies** nên có cơ chế kiểm soát độc lập theo mức rủi ro. Không biến một API gọi bởi data producer thành đường tự hạ nhãn, tự bật public và tự xóa audit một cách không được giám sát.

### Exception có phạm vi

Một đội incident response có thể cần truy cập một dataset RESTRICTED phục vụ case cụ thể. Cách xử lý là **exception theo identity/action/resource/purpose/time/destination**, không tự đổi nhãn dữ liệu thành INTERNAL để vượt policy.

## 35. Metrics và giám sát chất lượng phân loại cloud/SaaS

Một chương trình classification tốt không chỉ đếm số tài nguyên đã gắn tag. Cần đo **độ bao phủ dữ liệu thực, hiệu lực controls, bản sao có owner và mức trôi chính sách theo thời gian**.

| Metric | Mục tiêu đo lường | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Asset inventory coverage** | Tài sản/tenant/bucket/DB/SaaS objects có owner/source | Unowned workspace hoặc bucket ngoài catalog. |
| **Content scope coverage** | Tỷ lệ asset biết rõ datasets/versions/fields chứa trong đó | Snapshot/bucket gắn nhãn theo tên nhưng không biết content. |
| **Classification decision coverage** | Asset có current handling decision và policy version | Nhiều tài sản chỉ có tag mà không có approval. |
| **UNKNOWN/UNSCANNED count** | Tài sản chưa đủ evidence hoặc parser không hỗ trợ | Encrypted files, scanner outage, stale registry. |
| **Sensitive resource under-classification** | Resource floor thấp hơn included content labels | Nhãn thiếu hoặc đã bị hạ sai. |
| **New sensitive schema fields** | Cột/JSON paths mới chưa được review | Producer phát thêm PII không có contract. |
| **Source-to-copy label drift** | Copies ở DR/vendor/account khác nhãn/handling | Replication không mang policy, quyền sai. |
| **Effective access policy violations** | Non-public data bị read/share bởi principal không được phép | IAM, ACL, SaaS share links, KMS grants. |
| **Cross-tenant access findings** | Actor tenant A có thể thấy dữ liệu B | Object-level authorization thiếu. |
| **Unapproved external exports** | Bản dữ liệu rời cloud/SaaS ngoài recipient scope | Marketplace app hoặc bulk CSV. |
| **SaaS connector scope overreach** | OAuth scopes vượt nhiệm vụ | Integration READ_ALL khi chỉ cần một tác vụ. |
| **Data residency violations** | Bản copy/recipient ngoài vùng được duyệt | ETL, DR, vendor, AI processor. |
| **Derived-data review coverage** | Masked/synthetic/aggregate outputs có evidence | Auto downgrade không kiểm chứng risk. |
| **Sensitive data in log/AI traces** | Nội dung ngoài scope bị ghi vào observability | Raw payload capture hoặc prompt tracing. |
| **Retention policy coverage** | Source/copies có purpose/record class/trigger/hold | Orphaned copies không có ngày xử lý. |
| **Expired data still accessible** | Dữ liệu đã đủ điều kiện xử lý vẫn đọc được | Cleanup lỗi, legal hold không rõ, vendor copy. |
| **Restore current-policy pass rate** | Restore áp deletion/correction/labels/ACL hiện hành | Data resurrection hoặc quyền cũ quay lại. |
| **False-positive/false-negative review findings** | Chất lượng detector và tác động nghiệp vụ | Scanner không đủ coverage hoặc chặn nhầm. |
| **Classification incident time-to-contain** | Thời gian siết quyền khi phát hiện under-classification | Thiếu runtime policy control. |
| **Provider evidence gaps** | Quyền/xóa/backup SaaS chưa xác minh được | Contract hoặc API capability hạn chế. |

### Không coi tỷ lệ “100% resource tagged” là mục tiêu đủ

Một tổ chức có thể gắn tag cho mọi bucket nhưng vẫn **cho phép anonymous READ một object CONFIDENTIAL, để unreviewed OAuth connector sync toàn CRM hoặc bỏ qua raw payload trong logs**. Chỉ số đúng phải kết hợp **tag/label accuracy, discovery scope, policy enforcement, copy lineage và lifecycle**.

### Metrics không được trở thành nguồn rò mới

Không gắn **customer email/phone/identityNumber** làm label metric để theo dõi classification drift. Có thể đo theo **service, category, region, policy version, action, resultCode và aggregate counts**, còn identity-level investigation phải có scope và quyền riêng.

## 36. Ma trận kiểm thử end-to-end Cloud data classification

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Bucket có ảnh PUBLIC và giấy tờ RESTRICTED | Protection floor và quyền thực bảo vệ object RESTRICTED. |
| Bucket gắn tag INTERNAL nhưng upload PII mới | Phát hiện label/content drift và review policy. |
| Client tự khai classification=PUBLIC | Trusted registry không cho hạ nhãn hoặc mở public. |
| Object hiện tại PUBLIC nhưng noncurrent version RESTRICTED | Version-aware inventory và READ controls vẫn bảo vệ bản cũ. |
| Delete marker trên object | Không coi là verified physical deletion của mọi version. |
| File PDF có hidden text chứa ID giả | Scanner/coverage review nhận biết hoặc giữ UNKNOWN an toàn. |
| Scanner không giải mã được archive | Không chuyển kết quả no finding thành PUBLIC. |
| Dataset chỉ có schema columns INTERNAL nhưng freeText chứa PII | Detection + data owner review, không bỏ qua free text. |
| SQL view che phone nhưng storage file còn raw | Direct raw file access bị deny cho consumer không có quyền. |
| Data lake ETL thêm field mới ngoài contract | Schema drift gate chặn/đưa review. |
| Warehouse join làm tăng linkability | Derived dataset có assessment/label riêng. |
| Báo cáo aggregate nhóm quá nhỏ | Privacy/inference review không tự coi anonymous. |
| SaaS document RESTRICTED được export PDF | Egress rule áp, bản export có lineage/recipient/retention. |
| SaaS marketplace app xin READ_ALL_CONTACTS | Connector review chặn quyền vượt purpose. |
| Revoke OAuth token sau khi vendor đã sync | Copy/vendor disposition workflow vẫn cần thực hiện. |
| SaaS không có field-level restriction | Dữ liệu nhập được giảm hoặc dùng compensating control đã test. |
| Tenant A đọc record tenant B có cùng label | DENY ở object/tenant scope, không chỉ kiểm tra clearance. |
| Role có READ nhưng thử BULK_EXPORT | DENY hoặc scope-specific approval. |
| IAM role có thể COPY nhưng không DECRYPT | Copy không tự mở quyền đọc plaintext. |
| KMS grant ở destination quá rộng | Destination policy verification fail. |
| Resource tag có nhưng bucket ACL public | Effective access test FAIL và siết quyền. |
| Bản DR region B mất label metadata | Copy reconciliation phát hiện, không chấp nhận kết quả tự động. |
| Dữ liệu residency-scoped bị copy sang region chưa duyệt | Deny/approval review; không chỉ xét encryption. |
| Cloud control plane ở region A, SaaS operator ở region B | Remote access/processing scope được đánh giá độc lập vị trí storage. |
| Snapshot cũ giữ identityDocument đã xóa ở source | Historical classification còn phù hợp; restore reapply deletion. |
| Full backup RESTRICTED + incremental chỉ INTERNAL | Restore-point handling không tự hạ theo incremental. |
| Backup deletion candidate còn legal hold | Không dispose trái hold; decision có owner và evidence. |
| QA cần dataset để test | Synthetic/verified masked subset thay raw production copy khi phù hợp. |
| Masked extract còn quasi-identifiers | Không auto downgrade trước linkability assessment. |
| Hash email được đưa sang SaaS analytics | Privacy review nhận biết low-entropy/linkability. |
| App ghi raw request body vào cloud logs | Log classification và data minimization test phát hiện. |
| AI tool gửi full customer profile ngoài nhu cầu | Field/recipient policy chặn và dùng minimal tool data. |
| Embedding index còn link tới người dùng | Derived asset được inventory/classification/lifecycle. |
| Scan result áp cho object version cũ | Version mismatch chặn publish/approval. |
| Nhãn nguồn tăng sau khi tạo snapshot | Current handling re-evaluated, capture history vẫn giữ. |
| Classification registry unavailable | High-risk SHARE/EXPORT fail-safe, không mở public. |
| Policy file đổi nhưng runtime chưa cập nhật | Effective access test và config drift báo FAIL. |
| Export được tạo ở SaaS rồi chuyển vào ticket | Copy lineage/recipient/purpose được đánh giá. |
| Manual CSV export trên laptop cá nhân | Egress/audit phát hiện nơi không có owner/retention. |
| Vendor backup không có per-object deletion API | Báo provider-attested/scheduled scope, không tuyên bố physical verified. |
| Restore production backup về QA network | Isolation, masking/tenant access và current deletion decisions được kiểm tra. |
| CI test sinh log chứa synthetic secret | Test artifacts và log sinks không giữ raw secret. |
| Actor xem được metadata catalog | Không tự có quyền đọc raw data hoặc decrypt key. |
| Exception dùng để điều tra một case | Chỉ identity/action/resource/purpose/time scope, không đổi label gốc. |

### Thiết kế test theo ba tầng

**Unit:** taxonomy, label composition, unknown handling, purpose/recipient/tenant predicates, version binding. **Integration:** storage/DB/SaaS APIs, DLP scan, IAM/KMS/ABAC, connectors, copy registry, retention. **End-to-end:** dùng **synthetic assets** để thử read/export/restore denial, source-to-DR label propagation, actual query capabilities, SaaS share links, logs và deletion reconciliation.

### Test âm tính có giá trị đặc biệt

Không chỉ test “admin A có quyền đọc đúng asset”. Cần test **anonymous, cross-tenant, unapproved vendor, unauthenticated API, role chỉ có metadata, expired session và recipient ở region cấm**. Một policy không được coi là hoạt động chỉ vì happy path trả 200.

### Phạm vi kiểm chứng phải trung thực

Với provider không cho truy cập internal backups, không tạo giả kết quả kiểm thử physical erasure. Ghi rõ **API-observed, provider-attested, contract-bound hoặc unknown**. Nếu scanner chỉ lấy mẫu 10% rows, không báo coverage 100%.

## 37. Bài tập tình huống: phân loại dữ liệu trên cloud và CRM SaaS

Một doanh nghiệp thương mại điện tử chuyển dần nền tảng sang cloud. Nhóm sản phẩm muốn **đồng bộ dữ liệu đơn hàng, hỗ trợ khách hàng và analytics** để tăng hiệu quả vận hành.

### Kiến trúc ban đầu

~~~text
order-service (managed relational database):
  orderRef, orderStatus, orderItems, customerRef, deliveryAddress
  most order status fields: INTERNAL
  contact/deliveryAddress: CONFIDENTIAL

identity-service (private object storage):
  verificationDocuments: RESTRICTED
  bucket versioning enabled
  historical object versions may remain

support-service:
  ticketRef, customerRef, freeTextMessage, attachmentRefs
  freeTextMessage initially classified INTERNAL
  users sometimes paste identity numbers or API credentials

analytics:
  CDC streams entire order and support records to a cloud data lake
  warehouse joins order, user, device metadata
  exports CSV to BI tool and analyst notebooks
  source column masking exists only in SQL views

CRM SaaS:
  marketing, sales and support teams share one workspace
  a marketplace integration has READ_ALL_CONTACTS scope
  external partner has one shared folder link
  SaaS record labels are not exported reliably in CSV

cloud storage:
  one general bucket: product images + support attachments
  bucket tag = INTERNAL
  anonymous object read was enabled for product catalog
  KMS encryption is enabled for all objects

disaster recovery and test:
  weekly full snapshots + incremental changes
  DR region B copy does not inherit all IAM/tag metadata
  QA team restores production snapshots for regression tests
  old CI artifacts and debug logs are kept in object archives

AI customer support:
  RAG index contains selected ticket messages
  assistant receives customer profile and retrieved ticket history
  raw prompts and tool outputs are recorded in an observability SaaS

changes:
  new identityDocument field is added to order export JSON
  one support ticket is confirmed to contain a secret
  customer deletion/correction request was approved for contact data
  a vendor is requesting cross-region analytics access

organization constraints:
  some transaction records have separately approved retention obligations
  a scoped hold applies to selected support artifacts
  product catalog files genuinely intended for public viewing
  all customer/tenant data must remain limited to approved use

team proposal:
  tag all buckets and SaaS workspaces INTERNAL
  rely on cloud encryption and provider compliance claims
  keep all backups because recovery might be needed
  use the entire production snapshot in QA
  delete only the customer row from the active database
~~~

### Yêu cầu thực hành

1. **Data inventory:** lập danh sách nguồn, data category, record class, owner, purpose, storage location và vùng xử lý.
2. **Label matrix:** chọn classification cho order, contact, identity documents, ticket free text, aggregate reports, logs, embeddings và snapshots.
3. **Resource vs data:** giải thích vì sao bucket INTERNAL + anonymous read + encryption là thiết kế sai khi chứa RESTRICTED.
4. **Cloud/SaaS lineage:** vẽ đường đi SoR → CDC → lake → BI export; SoR → CRM SaaS → marketplace app; SoR → DR/QA; support → AI/RAG/logs.
5. **Field minimization:** đề xuất các trường thực sự cần cho shipping, CRM support, BI và AI.
6. **SaaS sharing:** xác định cách hạn OAuth scope, external links, bulk export và backup responsibilities.
7. **Policy enforcement:** thiết kế IAM/ABAC theo action, tenant, purpose, region, label; kiểm tra KMS grants.
8. **Scanner coverage:** xử lý free text có secret, PDF/ảnh, noncurrent versions, unsupported/encrypted files.
9. **Drift:** xử lý cột identityDocument mới và label source nâng sau khi đã copy sang DR.
10. **Derived datasets:** đánh giá masking/aggregation, nguy cơ join re-identification và hạn export.
11. **Data lifecycle:** xử lý retention, hold, deletion/correction, log và snapshot history.
12. **Restore gate:** chống khôi phục record đã xóa hoặc quyền/secret cũ.
13. **Metrics/test:** xây kịch bản chứng minh policy thực sự chặn unauthorized share/tenant access.
14. **Evidence:** phân biệt self-verified cloud controls và SaaS provider-attested limitations.

## 38. Hướng giải tham khảo cho tình huống

### Bước 1 – Lập matrix phân loại theo dữ liệu thực

| Dataset / asset | Classification minh họa | Scope/điều kiện đặc biệt |
| --- | --- | --- |
| Public product catalog | PUBLIC sau approval | Chỉ những object được phép publish, bucket/prefix riêng nếu cần. |
| Order status và items | INTERNAL hoặc cao hơn theo bối cảnh | Không tự suy mọi giá trị đơn hàng vô danh. |
| Customer contact/delivery address | CONFIDENTIAL | Tenant/action/purpose scope và hạn external export. |
| Identity verification documents | RESTRICTED | Private object versions, scoped decrypt, retention riêng. |
| Support ticket free text | CONFIDENTIAL/RESTRICTED tùy nội dung | UNKNOWN/review nếu scanner không đủ; secret incident handling. |
| Joined analytics raw table | Ít nhất theo nội dung/khả năng liên kết | Không dựa mức thấp của từng nguồn rời rạc. |
| Aggregate dashboard | Đánh giá theo output/risk | Nhóm nhỏ hoặc query differencing có thể làm lộ cá nhân. |
| Object snapshots/DR copies | Floor theo dữ liệu phục hồi | Bản history có thể giữ ID data đã xóa. |
| QA full production restore | Theo raw production content | Không tự hạ mức vì environment là test. |
| RAG embedding/index | Phân loại theo nguồn/linkability | Không coi embedding tự anonymous. |
| AI prompts/debug logs | Theo nội dung thực được truyền | Không thu raw profile/tool outputs mặc định. |

### Bước 2 – Chỉnh cấu trúc lưu trữ trước khi mở quyền

Tách public catalog khỏi support/identity objects nếu policy per-object khó chứng minh; **private by default**, anonymous read chỉ cho object thực sự PUBLIC và đã được publish. Bản identityDocument thuộc RESTRICTED phải giữ **per-version inventory**, không dựa tag INTERNAL cấp bucket. Mã hóa tiếp tục được duy trì nhưng **không được dùng làm lý do mở quyền đọc**.

### Bước 3 – Thu hẹp analytics và CRM

CDC pipeline chỉ đưa **những bảng/field/rows cần cho purpose analytics đã được duyệt** hoặc dùng aggregate/derived views đã được review. Raw underlying lake files không được bypass column masking qua storage IAM. CRM connector chuyển **contactRef/approved support fields** khi cần, không READ_ALL_CONTACTS; kiểm tra data synchronization đã xảy ra trước khi revoke và yêu cầu disposition ở vendor theo scope.

### Bước 4 – Phân loại và chặn secret trong support

Free text/attachment của support-service cần **classification theo nội dung, metadata/OCR khi phù hợp và coverage state**. Khi phát hiện credential có thể dùng được, áp incident response với owner để đánh giá revoke/rotate, hạn quyền bản đang lưu và những copies đã truyền qua logs/AI. Không in giá trị secret vào ticket báo cáo classification.

### Bước 5 – Quản lý source/DR/QA copies

Gắn **classificationAtCapture và currentHandlingDecision** cho full/incremental backups, cùng chain dependency và copy lineage. Đối soát IAM/labels/KMS tại region B bằng effective tests; không cho QA restore raw production để kiểm thử thông thường, dùng **synthetic hoặc verified masked subset**. Nếu cần forensic restore có approval/case/time/region/scope và private isolation.

### Bước 6 – AI/RAG và observability

Assistant chỉ được truy cập **ticket/document có quyền theo người dùng và purpose**, thông qua trusted retrieval/tool access. Prompt chỉ nhận fields cần cho câu hỏi, không full profile. Log trace ghi **templateRef, toolAction, status, token count, reasonCode, opaque correlationRef** thay raw prompt, tool result hoặc retrieved chunks. Provider region/retention và derived vector copy cần được review.

### Bước 7 – Xử lý deletion/correction cùng retention

Phân biệt dữ liệu contact đủ điều kiện xử lý với transaction records hoặc support artifacts đang thuộc hold hợp lệ. Đối soát **SaaS, BI CSV, lake, logs, AI index, object versions, snapshots, QA restores và vendors**; có trạng thái disposition theo bản sao. Khi restore historical snapshot, **reapply current deletion/correction/labels/ACL/secrets** từ nguồn tin cậy trước khi mở dịch vụ.

### Bước 8 – Test và evidence

Sử dụng synthetic documents/IDs/canaries để test **anonymous READ, cross-tenant READ, unauthorized EXPORT, SaaS connector scope, object version access, scanner UNKNOWN, IAM/KMS drift, DR label propagation, restored deleted record và log/AI data minimization**. Bằng chứng gồm **manifest, version-bound scan findings, policy decision, effective access checks, copy reconciliation và provider attestations khi cần**, không chỉ screenshot nhãn trên dashboard.

### Bước 9 – Kết quả theo dõi

Chương trình được xem là tiến bộ khi **số raw copies giảm, field/row scopes rõ, nhãn chính xác hơn, unapproved recipient paths bị chặn, backup/test/AI/logs có lifecycle và restore safety được kiểm chứng**. Không lấy số lượng tags làm chỉ tiêu duy nhất.

## 39. Sai lầm thường gặp

| Anti-pattern | Vì sao chưa đủ hoặc nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Gắn nhãn theo tên bucket/app | Không phản ánh nội dung hỗn hợp | Data scope inventory và protection floor. |
| Cloud resource tag là classification thật | Tag có thể không bao phủ row/object/version | Trusted data labels + effective policy mapping. |
| Mã hóa cloud nên dữ liệu xem như PUBLIC | Decrypt/read vẫn lộ plaintext | Phân loại theo nội dung, IAM/KMS riêng. |
| Chọn nhãn của đa số file | Một file RESTRICTED đủ làm tăng risk | Không dùng mean/majority thay protection floor. |
| Không biết nội dung thì mặc định INTERNAL | UNKNOWN có thể chứa PII/secret | Restrict/private + owner review. |
| Scanner báo no findings nghĩa là không có PII | Coverage/parsers/sampling có giới hạn | Coverage state + source context. |
| Scan metadata nhưng bỏ body | Hidden/free text/OCR có thể chứa ID | Content inspection phù hợp, ghi gaps. |
| Dữ liệu trong SaaS không thuộc trách nhiệm mình | Customer vẫn chọn purpose/access/connector | Shared responsibility và vendor governance. |
| SaaS có “Confidential” label là tự chặn CSV export | Export có thể mất label/ACL | Egress controls, recipient/lineage review. |
| Cấp OAuth READ_ALL_CONTACTS cho một tác vụ | Connector thấy nhiều hơn necessity | Scoped API/proxy hoặc không tích hợp. |
| Revoke token nghĩa là vendor đã xóa dữ liệu | Copies đã sync vẫn còn | Vendor disposition evidence. |
| Không phân loại document comments/attachments | Unstructured content dễ có PII | Free-text/attachment policies và scan. |
| Bật public bucket cho mọi object vì catalog public | Support/ID object lộ | Phân tách storage/prefix và effective access. |
| Chỉ kiểm tra current object version | Historical version có thể giữ ID | Version-aware inventory và permissions. |
| SQL view đã mask thì underlying file an toàn | Raw data lake file có thể đọc trực tiếp | IAM trên storage, not only SQL. |
| Data warehouse join luôn làm dữ liệu ít nhạy hơn | Linkability/inference có thể tăng | Derived classification review. |
| Aggregate luôn anonymous | Nhóm nhỏ và repeated queries có thể lộ | Inference tests/k-anonymity-like risk assessment khi phù hợp. |
| Hash email là anonymization | Low-entropy và cross-join | Đánh giá linkability/không thu field nếu không cần. |
| QA dùng full production snapshot vì đã encrypted | QA restore cho phép đọc raw | Synthetic/verified masked + isolation. |
| Nhãn của incremental mới hạ nhãn toàn backup | Full base còn nhạy cảm | Restore-point scope và dependency review. |
| Source đã xóa PII nên backup hiện an toàn | Historical copy giữ trạng thái cũ | Current vs capture classification, restore gate. |
| Bỏ qua log/trace vì chỉ có telemetry | Log có thể chứa payload/token/PII | Event allowlist, log classification/lifecycle. |
| Embeddings không có plaintext nên là PUBLIC | Có thể vẫn liên kết/suy luận dữ liệu | Source/derived lineage và risk review. |
| SaaS vendor compliant nghĩa là mọi dữ liệu được phép gửi | Purpose/fields/recipient khác compliance claim | Data minimization và contract-specific assessment. |
| Data residency chỉ xét nơi đặt DB | Remote read, vendor, logs, backup ở nơi khác | Full processing/access/recipient map. |
| Data owner tự hạ nhãn để mở share nhanh | Không có independent decision/evidence | Approval/version/audit và exception scope. |
| IAM policy đã deploy là quyền chắc chắn đúng | Actual ACL/grants có thể bypass | Effective principal-action tests. |
| READ role có quyền bulk export | Hành động khác về mức exposure | Action-specific policy theo volume/recipient. |
| Một account admin xem được mọi tenant | Mất tenant isolation | Trusted tenant/object authorization. |
| KMS key chung được hủy để xóa một record | Có thể làm mất dữ liệu phải giữ | Key dependency và scoped deletion. |
| Tự kéo dài retention do nhãn RESTRICTED | Label không chứng minh nghĩa vụ giữ | Purpose/record class/trigger/hold. |
| Xóa SoR là xóa mọi nơi | Replica, backups, SaaS, index, logs còn | Per-copy disposition và verification. |
| Một vendor nói “sẽ xóa” = physical deletion verified | Không có evidence theo từng copy | Báo provider-attested/scheduled đúng scope. |
| Dataset có tag mà không owner/lineage | Không biết ai xử lý khi policy đổi | Owner, source, purpose và copy graph. |
| Chỉ chạy happy-path test cho admin đúng quyền | Bypass cross-tenant/public/export không được phát hiện | Negative tests với synthetic identities. |
| Dùng raw production hồ sơ để test DLP | Tự tạo bản rủi ro mới | Synthetic documents/canaries và quyền scope. |

## 40. Checklist tự đánh giá và kết quả học tập

- Tôi hiểu **Cloud data classification** là quyết định theo nội dung và bối cảnh, không chỉ tag cloud?
- Tôi phân biệt được **data category, label, resource tag, content finding, record class, purpose và control mapping**?
- Tôi biết trách nhiệm dữ liệu của tổ chức trong **IaaS, PaaS, SaaS và multi-cloud**?
- Inventory bao gồm **storage, DB, warehouse, SaaS, files, queues, logs, AI, backup, test và vendors**?
- Tôi có xác định **sourceRef, owner, tenant, purpose, region, recipient, label revision và retentionRef**?
- Tôi biết vì sao object trong **cùng bucket** có thể có sensitivity khác nhau?
- Nếu resource không phân đoạn được, tôi đã áp **protection floor** theo content thực?
- Tôi không dùng nhãn trung bình/đa số làm mức bảo vệ của dữ liệu hỗn hợp?
- Tôi đã phân biệt **nội dung đã quét**, nội dung UNKNOWN và parser/decrypt failures?
- Scanner có **scope, data categories, coverage, version và evidence** thay vì cờ CLEAN mơ hồ?
- Tôi có xử lý **PDF/ảnh/OCR/free text/nested JSON/secret** và bản dẫn xuất?
- Resource metadata/tags có được **map tới IAM/KMS/DLP/retention controls thực**?
- Có **effective access verification** cho anonymous, external, cross-tenant và bulk export?
- Tôi phân tách quyền **READ, WRITE, COPY, SHARE, EXPORT, RESTORE, DELETE và DECRYPT**?
- Tenant/purpose/label do caller gửi có được **xác minh từ trusted registry**?
- Object storage có phân loại **current/noncurrent versions, snapshots và replicas**?
- Managed DB/lake/warehouse có kiểm soát **columns, rows, joins, underlying raw files và query exports**?
- SaaS workspaces/documents/tickets/attachments có **owner, labels, share links, external users và history**?
- SaaS integrations có **OAuth scope đúng nhu cầu**, không đọc toàn tenant tùy tiện?
- Khi revoke integration, tôi có xem xét **dữ liệu đã đồng bộ sang vendor**?
- Tôi không nhầm **encryption/TLS** với việc giảm mức nhạy cảm?
- Key grants và decrypt permissions có scope theo dữ liệu/recipient/region?
- Data residency xét **storage, copy, compute, remote access, SaaS subprocessors và AI vendors**?
- Tôi có đánh giá derived outputs sau **masking, hashing, tokenization, aggregation và synthetic generation**?
- Raw snapshot và bản masked output có **manifest/label/retention khác nhau theo bằng chứng**?
- Log/traces/error reports có **field-level minimization** và không tự ghi request/prompt/secret?
- AI/RAG/vector data có classification theo nguồn, purpose và khả năng link?
- Tôi có distinction giữa **classificationAtCreation** và **currentEffectiveHandlingDecision**?
- Khi field/schema, region/vendor, OAuth scope hoặc detection thay đổi, tôi có **reclassification triggers**?
- Backup, object version, DR, QA restore và export có **copy lineage và owner**?
- Retention được xác định theo **purpose/record class/trigger/hold**, không theo nhãn duy nhất?
- Restore có áp **deletion/correction/labels/ACL/secret state** hiện hành trước phục vụ?
- SaaS provider limitations được ghi theo **assurance/evidence scope**, không tự tuyên bố có quyền xóa vật lý?
- Policy YAML/manifest JSON/catalog SQL chỉ là **thiết kế**, tôi đã kiểm chứng runtime enforcement?
- Tôi có test **public access, tenant leakage, copy drift, scan UNKNOWN, export denial, restore safety và vendor scope**?
- Các bài test sử dụng **synthetic data** thay hồ sơ production thật?
- Metrics đo **coverage, drift, exposure, copy/retention và policy effectiveness**, không chỉ tổng số tags?
- Tôi có thể giải thích **ai quyết định nhãn, ai áp controls, ai xác minh và ai phê duyệt exception**?
- Tôi có thể chứng minh một tài sản cloud/SaaS chỉ được **thu thập, lưu, đọc, sao chép, xuất, chia sẻ, khôi phục và xóa** theo đúng scope được duyệt?

**Kết quả học tập mong đợi:** người học có thể thiết kế và vận hành **Cloud data classification** xuyên IaaS, PaaS, SaaS và nhiều nhà cung cấp; xây data inventory, taxonomy và nhãn có provenance; phân loại đúng từng data scope, object version, database field/row, SaaS document và dữ liệu dẫn xuất; ánh xạ classification sang IAM/ABAC, KMS, DLP, recipient, residency, masking, retention và deletion; quản lý snapshots, exports, logs, AI và test data bằng copy lineage; đồng thời xây dựng **policy YAML, manifest JSON, SQL catalog, pseudocode, test matrix, metrics và evidence** để chứng minh dữ liệu được xử lý **đúng mục đích, đúng người nhận, đúng vùng, đúng thời hạn và đúng mức bảo vệ**.
