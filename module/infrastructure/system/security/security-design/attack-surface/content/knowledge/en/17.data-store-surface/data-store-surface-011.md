# Data import: kiểm kê và bảo vệ bề mặt tiếp nhận dữ liệu

**Data import** là quá trình đưa dữ liệu từ một nguồn bên ngoài hoặc một hệ thống khác vào data store, data platform hoặc ứng dụng. Dữ liệu có thể đi vào qua file upload, API, webhook, queue, event stream, database connector, SFTP, object storage, ETL/ELT pipeline hoặc công cụ quản trị. Sau khi tiếp nhận, hệ thống thường phân tích định dạng, kiểm tra schema, chuẩn hóa, ánh xạ trường, xác thực quyền, loại trùng và ghi dữ liệu vào vùng staging hoặc kho đích.

Trong quản lý bề mặt tấn công, **data import surface** là tập hợp nguồn gửi, endpoint, credential, parser, pipeline, vùng lưu tạm, quy tắc biến đổi và điểm ghi dữ liệu có thể làm thay đổi data store. Bề mặt này bao gồm cả đường nhập tương tác và tác vụ batch/stream chạy tự động. Một import job không có endpoint công khai vẫn có thể bị tác động nếu người dùng không đáng tin có thể ghi vào bucket, publish message, thay file trên SFTP hoặc sửa cấu hình nguồn.

Dữ liệu nhập vào cần được coi là không đáng tin cậy cho đến khi xác minh được nguồn, tính toàn vẹn, cấu trúc và quyền sử dụng. File có chữ ký hợp lệ vẫn có thể chứa dữ liệu sai nghiệp vụ; JSON đúng schema vẫn có thể yêu cầu truy cập đối tượng của tenant khác; một bản ghi hợp lệ về cú pháp vẫn có thể gây sai lệch báo cáo hoặc làm nhiễm bẩn dữ liệu huấn luyện. Vì vậy, cần bảo vệ toàn bộ đường đi từ nguồn đến đích, gắn quyết định nhập với danh tính, tenant, phiên bản schema và bằng chứng kiểm tra.

## 1. Data import trong bề mặt tấn công data store

Data import tạo ra một đường ghi vào hệ thống. Đường này thường có quyền rộng hơn chức năng đọc thông thường vì pipeline có thể tạo bản ghi, cập nhật nhiều hàng, ghi object, kích hoạt trigger hoặc thay đổi trạng thái nghiệp vụ. Nếu kiểm soát không tốt, dữ liệu độc hại hoặc sai lệch có thể đi sâu vào kho chính và lan sang hệ thống downstream.

Một quy trình import có thể thực hiện các hành động sau:

- Tạo hoặc cập nhật khách hàng, người dùng, đơn hàng và hồ sơ.
- Nạp dữ liệu tài chính, bảng giá, danh mục hoặc dữ liệu đối soát.
- Nhập tài liệu, ảnh, log, backup hoặc dữ liệu phân tích.
- Đồng bộ dữ liệu giữa tenant, hệ thống nội bộ và đối tác.
- Cập nhật quyền, cấu hình, mapping hoặc trạng thái tài khoản.
- Phát sinh event downstream, báo cáo, notification hoặc workflow.
- Ghi dữ liệu vào data lake, warehouse, search index hoặc feature store.

Một lỗi import có thể ảnh hưởng đến tính bí mật, toàn vẹn và sẵn sàng. Dữ liệu có thể bị đọc từ nguồn sai, ghi vào tenant sai, ghi đè bản ghi hợp lệ, tạo trùng lặp, làm cạn tài nguyên parser hoặc kích hoạt nghiệp vụ không mong muốn. Cần xác định rõ import nào chỉ thêm dữ liệu, import nào cập nhật dữ liệu hiện có và import nào có thể xóa hoặc thay thế dữ liệu.

### 1.1. Phân biệt nguồn, importer và data store

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Source | File, API, database, partner, event hoặc người gửi | Ai kiểm soát nguồn và nội dung? |
| Ingress endpoint | API, bucket, SFTP, queue hoặc connector | Ai có thể đưa dữ liệu vào? |
| Importer/parser | Đọc, giải mã và phân tích định dạng | Parser xử lý input không tin cậy thế nào? |
| Validation/mapping | Kiểm tra schema, kiểu dữ liệu và quan hệ | Dữ liệu nào được chấp nhận và ánh xạ vào đâu? |
| Staging/quarantine | Giữ dữ liệu trước khi phát hành | Ai có thể đọc, sửa hoặc phê duyệt? |
| Commit/load service | Ghi dữ liệu vào kho đích | Quyền ghi và tính nguyên tử được bảo vệ ra sao? |
| Data store | Database, object store, warehouse, index | Phạm vi tenant, ACL và backup thế nào? |
| Downstream consumer | Báo cáo, API, ML, workflow và hệ thống khác | Dữ liệu sai có thể lan đến đâu? |

Importer là thành phần xử lý dữ liệu, không phải nguồn xác thực độc lập. Không nên tin các trường `created_by`, `tenant_id`, `role`, `owner` hoặc `approved` chỉ vì chúng có trong file. Những giá trị này phải được xác minh bằng danh tính và policy phía server.

## 2. Các kiểu nguồn và đường nhập dữ liệu

Inventory cần bao phủ mọi nguồn thực tế, kể cả nguồn được vận hành bởi hệ thống nội bộ hoặc đối tác. Tệp được chuyển qua một bucket riêng vẫn là đầu vào không tin cậy nếu người gửi có thể kiểm soát nội dung.

| Kiểu nguồn | Ví dụ | Rủi ro cần kiểm kê |
|---|---|---|
| Web/mobile upload | CSV, Excel, PDF, JSON hoặc ảnh | File giả định dạng, payload lớn, quyền upload và tenant mapping |
| REST/GraphQL API | JSON/XML hoặc bulk request | Authentication, schema, mass assignment, quota và object authorization |
| Webhook | Sự kiện từ SaaS/đối tác | Chữ ký, replay, nguồn gửi, duplicate event và schema drift |
| SFTP/FTPS | File batch theo lịch | SSH key, thư mục, file replacement, naming và quyền đối tác |
| Object storage | Bucket notification hoặc file drop | Bucket policy, object version, event spoofing và public access |
| Queue/message broker | Message, topic, stream | Producer identity, poison message, ordering và retry loop |
| Database connector | CDC, bulk load, replication | Credential đọc, quyền schema/table, snapshot và consistency |
| ETL/ELT pipeline | Scheduler, workflow, data integration | Service identity, transform code, dependency và secret |
| Admin/import console | Công cụ vận hành nội bộ | Privileged access, approval, audit và separation of duties |
| Third-party connector | CRM, ERP, payment, document SaaS | OAuth scope, tenant binding, webhook authenticity và vendor changes |

### 2.1. File import

File import thường có nhiều bước: nhận file, lưu tạm, xác định định dạng, giải nén, parse, validate, transform và load. Mỗi bước có thể dùng thư viện khác nhau và có giới hạn tài nguyên riêng. File có thể chứa archive lồng, macro, công thức, XML entity, dữ liệu nhị phân hoặc metadata nhạy cảm.

### 2.2. API và bulk import

API có thể nhận một bản ghi hoặc một batch lớn. Cần xác định giới hạn số bản ghi, kích thước body, độ sâu JSON, số trường, thời gian xử lý và cách phân trang. Một endpoint bulk có thể tạo tải lớn hơn nhiều so với API CRUD thông thường và cần quota riêng.

### 2.3. Stream, queue và event import

Event có thể đến nhiều lần, sai thứ tự hoặc bị gửi lại sau timeout. Cần ghi nhận producer, event ID, partition/offset, schema version và thời điểm phát sinh. Không giả định một message chỉ được xử lý đúng một lần trừ khi nền tảng và thiết kế đảm bảo điều đó; phần lớn hệ thống cần idempotency ở tầng nghiệp vụ.

### 2.4. Database-to-database import

Connector hoặc bulk loader có thể truy cập trực tiếp bảng, view hoặc replication stream. Tách credential đọc nguồn và credential ghi đích; giới hạn schema/table; xác định snapshot consistency, transaction boundary và quyền thực hiện DDL. Không dùng tài khoản database admin chung cho cả extract và load nếu chỉ cần quyền cụ thể.

## 3. Bản đồ luồng dữ liệu và trust boundary

Một pipeline điển hình đưa dữ liệu vào vùng quarantine/staging, xác minh nguồn và định dạng, kiểm tra schema/chính sách, transform rồi commit vào kho đích. Cần thể hiện các bước có quyền đọc/ghi, các nơi dữ liệu được lưu và những dịch vụ có thể kích hoạt pipeline.

```mermaid
flowchart LR
    A[User / partner / source system] --> B[Ingress: API, SFTP, bucket, queue]
    B --> C[Source authentication và authorization]
    C --> D[Quarantine / immutable staging]
    D --> E[Type, size, checksum và malware checks]
    E --> F[Parser và schema validation]
    F --> G[Business validation / tenant mapping]
    G --> H[Transform và deduplication]
    H --> I[Approval / policy decision]
    I --> J[Transactional load / data store]
    J --> K[Downstream consumers]
    D --> L[Audit, lineage và quarantine review]
    E --> L
    F --> L
    J --> L
```

Các trust boundary quan trọng:

- Từ người gửi hoặc hệ thống nguồn đến ingress endpoint.
- Từ ingress đến vùng staging/quarantine.
- Từ raw data sang parser và transform worker.
- Từ dữ liệu đã validate sang dữ liệu được phê duyệt.
- Từ importer sang database/object store/warehouse.
- Từ kho chính sang downstream consumer và data sharing.
- Từ control plane của pipeline sang runtime identity/secret.

Một pipeline có thể sử dụng nhiều service account. Mỗi identity cần quyền tối thiểu cho một bước; không cấp một credential có quyền đọc mọi nguồn, ghi mọi đích và phê duyệt mọi batch. Tách quyền upload, parse, approve, commit và rollback giúp giảm tác động nếu một thành phần bị xâm phạm.

## 4. Kiểm kê data import surface

Mỗi nguồn và pipeline nên có bản ghi riêng, đặc biệt khi có policy hoặc principal khác nhau. Với mỗi import job, cần liên kết source, endpoint, parser, staging, destination và downstream consumer.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Import ID, pipeline, environment, region | Quy trình nào đang nạp dữ liệu? |
| Source | Tổ chức, hệ thống, bucket, database, topic, file path | Dữ liệu đến từ đâu? |
| Principal | User, service account, partner identity, producer | Ai được gửi và kích hoạt import? |
| Ingress | URL, bucket, SFTP endpoint, queue, connector | Điểm vào cụ thể nào được dùng? |
| Format | CSV, XLSX, JSON, XML, Parquet, Avro, binary | Parser nào xử lý dữ liệu? |
| Schema | Schema ID/version, mapping và compatibility | Cấu trúc nào được chấp nhận? |
| Data class | PII, financial, confidential, public | Dữ liệu có mức nhạy cảm nào? |
| Tenant | Tenant mapping, owner, source namespace | Dữ liệu thuộc tổ chức nào? |
| Staging | Bucket/table, encryption, retention, ACL | Dữ liệu chưa duyệt nằm ở đâu? |
| Transform | Code/version, dependency, lookup/reference data | Dữ liệu bị thay đổi theo quy tắc nào? |
| Destination | Database/schema/table, bucket, index, warehouse | Dữ liệu được ghi vào đâu? |
| Privilege | Read/write/DDL/delete/approval scope | Importer có thể tác động những gì? |
| Integrity | Checksum, signature, row count, sequence | Làm sao phát hiện thay đổi hoặc thiếu dữ liệu? |
| Abuse control | Size, rate, batch, concurrency, timeout | Có thể bị lạm dụng để cạn tài nguyên không? |
| Recovery | Transaction, checkpoint, rollback, replay | Có thể khôi phục khi import lỗi không? |
| Observability | Audit, lineage, metrics, alert | Có thể truy vết batch và record không? |
| Ownership | Owner, approver, vendor, review date | Ai chịu trách nhiệm? |

Nếu chưa xác minh được owner, tenant mapping, source authenticity hoặc destination, ghi `unknown`/`pending-validation` và giao người phụ trách xác minh. Không suy luận độ tin cậy từ tên file, hostname, bucket name hoặc địa chỉ IP đơn lẻ.

### 4.1. Nguồn phát hiện inventory

Kết hợp asset registry, API catalog, data catalog, ETL orchestration, cloud storage policy, queue/topic configuration, database grants, SFTP accounts, CI/CD pipeline, secret manager và audit logs. Đối chiếu cấu hình khai báo với runtime job và các lịch chạy thực tế.

Không chỉ kiểm tra pipeline đang hoạt động tại thời điểm audit. Scheduled job có thể chạy theo tháng/quý; một import thủ công có thể chỉ xuất hiện khi có yêu cầu hỗ trợ; queue trigger có thể kích hoạt theo sự kiện hiếm. Tìm cả scheduler, dormant integration và quyền còn tồn tại sau khi connector bị ngừng.

## 5. Xác thực nguồn và quyền gửi dữ liệu

Nguồn import phải được xác thực theo loại kết nối. Địa chỉ IP hoặc tên file không đủ để chứng minh ai gửi. Một tài khoản nội bộ cũng có thể bị chiếm; một đối tác hợp lệ có thể gửi dữ liệu sai hoặc bị xâm phạm.

Các cơ chế cần xem xét:

- API: OAuth/OIDC, mTLS hoặc workload identity; kiểm tra issuer, audience, expiry và scope.
- Webhook: chữ ký HMAC/asymmetric, timestamp, event ID và chống replay.
- SFTP: SSH key riêng cho đối tác, giới hạn thư mục và quyền file; quản lý rotation/revocation.
- Object storage: bucket policy, principal, object version, event source và encryption.
- Queue/event bus: producer identity, topic policy, schema registry và quyền publish.
- Database connector: credential riêng, TLS, read-only source grant và quyền ghi đích tách biệt.
- Admin console: SSO, MFA, RBAC, approval và audit.

### 5.1. Không tin metadata do nguồn tự khai báo

Các trường như `tenant_id`, `source_system`, `uploaded_by`, `approved_by`, `is_trusted` hoặc `data_classification` có thể xuất hiện trong payload. Không dùng chúng làm bằng chứng duy nhất. Server phải xác định tenant và principal từ credential đã xác minh, sau đó đối chiếu metadata với hợp đồng nguồn và policy.

Nếu đối tác được phép gửi dữ liệu cho nhiều tenant, mapping giữa partner identity và tenant phải được quản lý ở server-side registry. Không để caller tự chọn tenant tùy ý bằng cách sửa một field trong CSV/JSON.

### 5.2. Integrity và provenance của nguồn

Khi cần bảo đảm file không bị thay đổi trên đường truyền, dùng TLS và checksum/hash được tính hoặc xác minh qua kênh đáng tin cậy. Với nguồn yêu cầu xác thực mạnh, có thể dùng chữ ký số hoặc manifest ký chứa file hash, batch ID, schema version, thời gian và sender identity.

Hash chỉ chứng minh nội dung khớp với giá trị hash đã biết; nếu hash và file đến cùng một kênh không xác thực, kẻ gửi vẫn có thể thay cả hai. Chữ ký cần được xác minh bằng khóa công khai đáng tin, có quy trình rotation/revocation và kiểm tra đúng mục đích ký.

## 6. File type validation và parser boundary

Không chọn parser chỉ dựa vào tên file hoặc phần mở rộng. Client hoặc đối tác có thể đổi extension/MIME; một file có thể chứa nội dung khác với định dạng khai báo. Dùng allowlist định dạng theo mục đích nghiệp vụ và kết hợp nhiều tín hiệu nhận dạng.

Các bước kiểm tra:

- Extension allowlist theo chức năng.
- MIME type như một tín hiệu, không phải bằng chứng duy nhất.
- Magic bytes/file signature với định dạng có chữ ký nhận dạng; với định dạng văn bản như CSV, kết hợp encoding, cấu trúc và schema vì CSV không có magic signature duy nhất đáng tin cậy.
- Structural parsing bằng thư viện phù hợp và được cập nhật.
- Kiểm tra kích thước, số trang, số sheet, số row/column và độ sâu lồng.
- Kiểm tra archive, embedded object, external link, macro hoặc active content theo chính sách.
- Từ chối định dạng mơ hồ, parser error hoặc loại không hỗ trợ.

### 6.1. Parser là thành phần xử lý dữ liệu không tin cậy

CSV, Excel, XML, JSON, YAML, PDF, Parquet, Avro và archive đều có parser riêng với độ phức tạp khác nhau. Lỗi parser có thể dẫn đến crash, resource exhaustion, out-of-bounds, deserialization issue hoặc thực thi hành vi không mong muốn tùy thư viện và cách tích hợp.

Chạy parser trong worker cô lập với quyền tối thiểu, filesystem tạm riêng, egress hạn chế và CPU/RAM/timeout giới hạn. Không chạy parser bằng tài khoản có quyền quản trị database hoặc cloud account. Cập nhật thư viện và theo dõi CVE của parser, decompressor, converter và native dependency.

### 6.2. CSV và spreadsheet

CSV có vẻ đơn giản nhưng có các rủi ro về encoding, delimiter, quote, newline, type inference và formula. CSV là định dạng văn bản, không có magic bytes cố định để nhận dạng chắc chắn; cần dùng hợp đồng nguồn, encoding, cấu trúc dòng/cột và schema để xác minh. Giá trị như `00123` có thể bị chuyển thành số và mất số 0 đầu; ngày tháng có thể bị diễn giải khác theo locale; chuỗi dài có thể bị cắt; delimiter trong quoted field có thể làm lệch cột.

Khi nhập CSV:

- Quy định encoding, delimiter, quote, escape và newline.
- Định nghĩa schema cột, kiểu dữ liệu và quy tắc null rõ ràng.
- Tránh tự suy luận kiểu dữ liệu từ vài dòng đầu nếu dữ liệu có thể không đồng nhất.
- Giới hạn số cột, dòng, độ dài field và kích thước tổng.
- Xử lý duplicate header, header trùng, cột lạ và cột bắt buộc bị thiếu.
- Giữ nguyên giá trị thô khi cần audit; lưu normalized value tách biệt.
- Kiểm tra các field định danh, mã bưu chính, số tài khoản và mã có số 0 đầu.

**CSV formula injection** chủ yếu xảy ra khi dữ liệu được xuất hoặc mở trong spreadsheet có thể diễn giải giá trị bắt đầu bằng ký tự như `=`, `+`, `-` hoặc `@` thành công thức. Khi import, không nên tùy tiện xóa ký tự để làm thay đổi dữ liệu gốc; cần lưu raw value và áp dụng encoding/escaping phù hợp khi xuất lại sang CSV/XLSX hoặc hiển thị trong spreadsheet. Nếu pipeline import trực tiếp chuyển nội dung vào một workbook hoặc công cụ tính toán, phải coi đó là một điểm thực thi công thức và áp dụng policy riêng.

### 6.3. Excel và định dạng Office

XLSX có thể chứa nhiều sheet, formula, external link, embedded object, hidden row/column, defined name và metadata. Macro thường nằm trong XLSM hoặc các định dạng hỗ trợ macro. Nếu chỉ cần dữ liệu bảng, ưu tiên trích xuất giá trị từ sheet/column được phép; không thực thi macro, external connection hoặc công thức do nguồn cung cấp.

Xác định rõ sheet được phép, header row, vùng dữ liệu, công thức có được chấp nhận không và cách xử lý hidden content. Kiểm tra số sheet, kích thước cell, merged cell và external reference để tránh parser abuse hoặc dữ liệu bị bỏ sót.

### 6.4. XML và XXE

XML parser cần được cấu hình tắt external entity và DTD nếu nghiệp vụ không cần. Nếu bật external entity, tài liệu có thể khiến parser đọc tài nguyên local hoặc gọi URL nội bộ tùy thư viện/cấu hình, tạo nguy cơ XXE và SSRF. Không bật tính năng external resolution mặc định; dùng schema đã được quản lý và không tải schema từ URL do người gửi cung cấp.

### 6.5. JSON, YAML và deserialization

JSON cần giới hạn kích thước, nesting depth, số phần tử và độ dài string. Tránh tự động map toàn bộ payload vào object/entity nhạy cảm; dùng schema và DTO allowlist.

YAML parser có thể hỗ trợ tag hoặc cơ chế object construction phức tạp. Dùng safe loading mode, từ chối tag không cần thiết và không deserialize object tùy ý từ nguồn không tin cậy. Với format binary hoặc schema-based serialization như Avro/Protobuf, kiểm tra schema ID/version và giới hạn payload trước khi decode.

### 6.6. Archive và decompression bomb

ZIP/TAR và các định dạng nén có thể chứa nhiều entry, archive lồng hoặc tỷ lệ nén rất cao. Đặt giới hạn:

- Kích thước file đầu vào và tổng kích thước sau giải nén.
- Số entry, độ sâu archive lồng và kích thước mỗi entry.
- Tỷ lệ nén, CPU time, memory và timeout.
- Tên file, path traversal, symlink và hardlink.
- File type của từng entry sau giải nén.

Không giải nén vào path do archive quyết định. Chuẩn hóa đường dẫn và xác minh mọi entry vẫn nằm trong thư mục staging được cấp riêng. Không follow symlink ra ngoài vùng cho phép. Mỗi file trích xuất cần được xử lý như một input mới và quét theo policy.

## 7. Schema validation và data contract

Schema xác định cấu trúc dữ liệu được chấp nhận. Data contract mở rộng schema bằng quy tắc về semantics, owner, chất lượng, privacy, compatibility và SLA. Một schema hợp lệ không đảm bảo dữ liệu đúng nghiệp vụ, nhưng giúp phát hiện field lạ, thiếu field, sai kiểu hoặc version không tương thích trước khi ghi vào kho.

Các kiểm tra nên có:

- Required/optional field và nullability.
- Kiểu dữ liệu, độ dài, precision/scale và enum.
- Format của ID, timestamp, currency, locale và timezone.
- Ràng buộc unique, foreign key hoặc reference tồn tại.
- Range, threshold và business invariant.
- Số lượng bản ghi, tỷ lệ null, duplicate và outlier.
- Schema ID/version, compatibility rule và thời điểm hiệu lực.
- Quy tắc unknown field: reject, quarantine hoặc ignore có kiểm soát.

### 7.1. Schema evolution

Nguồn có thể thêm, đổi tên hoặc xóa field. Pipeline cần quy định backward/forward compatibility và cách xử lý version cũ. Không tự động chấp nhận mọi field mới nếu chúng có thể ánh xạ vào trường nhạy cảm hoặc thay đổi logic downstream.

Với schema registry, xác minh producer chỉ publish schema được phê duyệt và consumer dùng đúng version. Ghi schema version vào batch metadata để có thể tái lập và điều tra khi transform thay đổi.

### 7.2. Type coercion và dữ liệu sai lệch

Chuyển chuỗi sang số/ngày giờ có thể gây mất precision hoặc diễn giải sai. Cần quy định locale, timezone, decimal separator, rounding và overflow. Với dữ liệu tài chính, không dùng floating-point cho phép tính tiền nếu nghiệp vụ yêu cầu decimal chính xác. Từ chối hoặc quarantine giá trị vượt giới hạn thay vì âm thầm cắt hoặc thay bằng mặc định.

### 7.3. Data quality không thay thế security validation

Một record có thể đạt completeness, uniqueness và format nhưng vẫn chứa dữ liệu do attacker kiểm soát. Data quality đo mức phù hợp với quy tắc dữ liệu; security validation xác định nguồn, quyền, ranh giới tenant, khả năng gây tác động và cách xử lý input. Hai nhóm cần phối hợp.

## 8. Tenant isolation và authorization dữ liệu

Với hệ thống multi-tenant, import là một đường ghi dữ liệu có nguy cơ ghi nhầm tenant hoặc cho phép một tenant tác động dữ liệu tenant khác. Tenant mapping phải dựa trên principal đã xác thực hoặc hợp đồng nguồn được quản lý ở server.

Nguyên tắc:

- Không tin `tenant_id` do file/API tự khai báo nếu chưa đối chiếu với source identity.
- Xác định tenant ở ingress và truyền context đã xác minh xuyên suốt pipeline.
- Kiểm tra quyền ghi trên từng destination/table/bucket/index.
- Áp dụng row-level security hoặc partitioning theo tenant khi phù hợp.
- Tách staging prefix/table theo tenant và job; tránh vùng staging dùng chung không có ACL.
- Ngăn import batch chứa record của nhiều tenant trừ khi có thiết kế và quyền cross-tenant được phê duyệt.
- Kiểm tra foreign key/reference để không gắn record sang object của tenant khác.
- Log tenant identifier đã xác minh nhưng không đưa PII không cần thiết vào log.

### 8.1. Object-level authorization khi upsert

Một import có thể cập nhật bản ghi dựa trên external ID hoặc natural key. Không để nguồn tự chọn primary key nội bộ hoặc thay owner/tenant bằng field trong file. Mapping external ID sang internal ID phải được thực hiện qua bảng mapping có kiểm soát và xác minh quyền cập nhật.

Với bulk update, tính toán trước tập record bị ảnh hưởng, số lượng insert/update/delete và tenant scope. Nếu số lượng vượt ngưỡng dự kiến hoặc xuất hiện tenant không hợp lệ, dừng batch để review.

## 9. Transform, mapping và injection risk

Import pipeline thường biến đổi dữ liệu trước khi ghi. Transform code có thể tạo lỗ hổng nếu ghép input vào query, command, path hoặc expression.

Rủi ro thường gặp:

- SQL/NoSQL injection khi ghép giá trị hoặc tên cột vào query động.
- Command injection trong script gọi CLI hoặc công cụ chuyển đổi.
- Path traversal khi dùng tên file/object key làm đường dẫn.
- Template/expression injection khi dữ liệu được đánh giá như biểu thức.
- Mass assignment khi map mọi field vào model/database entity.
- SSRF khi import từ URL hoặc fetch external resource trong payload.
- Unsafe deserialization khi dựng object từ dữ liệu không tin cậy.
- Data poisoning khi dữ liệu đầu vào làm sai báo cáo, scoring, recommendation hoặc ML feature.

Biện pháp:

- Dùng parameterized query cho giá trị; tên bảng/cột/order direction phải lấy từ allowlist tĩnh.
- Không ghép input vào shell command; dùng API/thư viện và argument list có cấu trúc.
- Chuẩn hóa path, dùng object ID do server tạo và kiểm tra containment trong staging directory.
- Chỉ map field được phép; tách field hệ thống như owner, tenant, status và approval khỏi payload.
- Với URL import, allowlist scheme/host, chặn loopback/link-local/private range không cần thiết, kiểm tra DNS và redirect để giảm SSRF.
- Tắt external entity và unsafe object deserialization.
- Xác định provenance, quality threshold và review cho dữ liệu ảnh hưởng quyết định tự động.

### 9.1. URL-based import và SSRF

Một số sản phẩm cho phép người dùng nhập URL để hệ thống tải file hoặc dữ liệu. Đây là điểm SSRF nếu importer có thể truy cập metadata service, admin console, database proxy hoặc private API. Kiểm tra URL sau parse chuẩn, chỉ cho phép scheme/host cần thiết, resolve DNS và xác minh địa chỉ IP trước khi kết nối, kiểm tra lại sau redirect và giới hạn outbound network. Không cho người dùng cung cấp URL tùy ý nếu có thể dùng upload trực tiếp hoặc connector đã đăng ký.

### 9.2. Data poisoning

Dữ liệu nhập có thể hợp lệ về cú pháp nhưng được thiết kế để làm sai báo cáo, phân loại, rule engine hoặc mô hình ML. Theo dõi nguồn gốc, phân phối giá trị, outlier, tỷ lệ thay đổi và chất lượng theo nguồn/tenant. Với dữ liệu ảnh hưởng quyết định tài chính, fraud hoặc quyền truy cập, có thể yêu cầu phê duyệt, đối soát hoặc kiểm tra độc lập trước khi dùng.

## 10. Staging, quarantine và phê duyệt trước khi commit

Không nên ghi trực tiếp dữ liệu chưa xác minh vào bảng hoặc object được ứng dụng production sử dụng. Vùng staging/quarantine cho phép kiểm tra, đối chiếu và phê duyệt trước khi dữ liệu trở thành nguồn chính thức.

Một số trạng thái thường dùng:

- **Received:** đã nhận dữ liệu và gắn batch ID.
- **Quarantined:** giữ riêng, chưa được parser/consumer production truy cập.
- **Validated:** đã qua kiểm tra kỹ thuật/schema.
- **Reviewed:** đã qua kiểm tra nghiệp vụ hoặc phê duyệt cần thiết.
- **Committed:** đã ghi vào đích theo transaction hoặc commit protocol.
- **Rejected:** bị từ chối do nguồn, schema, quyền hoặc policy.
- **Failed/partial:** không hoàn thành; cần rollback hoặc reconciliation.
- **Revoked:** dữ liệu đã nhập nhưng cần vô hiệu hóa/thu hồi do phát hiện sau đó.

### 10.1. Tách raw, staging và curated data

Giữ raw data bất biến khi có nhu cầu audit/replay, staging data để validate/transform và curated/production data cho consumer. Phân quyền đọc/ghi khác nhau cho từng zone. Không cho người dùng cuối truy cập raw zone nếu không cần; không để importer có quyền sửa audit metadata của batch.

Raw data có thể chứa dữ liệu nhạy cảm hoặc mã độc, nên vẫn cần encryption, retention, access control và parser isolation. “Raw” không có nghĩa là được phép lưu vô thời hạn.

### 10.2. Approval và separation of duties

Với import có tác động lớn, tách người gửi khỏi người phê duyệt hoặc tách service identity thực hiện load khỏi identity xác nhận nghiệp vụ. Preview cần cho thấy nguồn, schema version, số record, insert/update/delete, lỗi, tenant và tác động dự kiến. Người phê duyệt không nên phải tải file thô để kiểm tra thủ công nếu có thể cung cấp báo cáo an toàn.

## 11. Transaction, idempotency và data integrity

Import có thể chạy lại do timeout, retry, job restart hoặc người vận hành bấm lại. Nếu không có idempotency, một batch có thể tạo bản ghi trùng, gửi thông báo lặp hoặc ghi nhận giao dịch nhiều lần.

Kiểm soát cần xem xét:

- Batch ID ổn định và source event/file ID.
- Idempotency key cho request/batch hoặc record theo nghiệp vụ.
- Unique constraint và upsert logic có điều kiện.
- Transaction hoặc commit protocol phù hợp với kích thước batch.
- Checkpoint/offset cho stream và xử lý resume.
- Row count, checksum, aggregate totals và reconciliation.
- Ghi nhận trạng thái theo từng record hoặc partition.
- Rollback, compensating action hoặc restore từ snapshot khi cần.

### 11.1. Atomicity và partial import

Nếu một batch có 100.000 record và 20 record lỗi, hệ thống cần quy định rõ import toàn bộ thất bại hay chấp nhận một phần. Không để hành vi partial commit xảy ra ngẫu nhiên do lỗi giữa chừng. Ghi rõ số record nhận, hợp lệ, bị loại, insert, update và commit; cung cấp cơ chế retry chỉ cho phần chưa commit.

Với dữ liệu phân tán qua nhiều store, transaction ACID có thể không khả thi. Dùng staging, manifest, commit marker, outbox/inbox hoặc workflow saga phù hợp; bảo đảm consumer chỉ đọc batch đã commit theo quy tắc.

### 11.2. Duplicate, ordering và replay

Event stream có thể gửi lại message hoặc đảo thứ tự. Dùng event ID, sequence/version và idempotency để nhận diện duplicate. Với cập nhật theo thời gian, áp dụng quy tắc last-write-wins chỉ khi nghiệp vụ cho phép và có nguồn thời gian đáng tin. Không dùng timestamp do client tự gửi làm thứ tự duy nhất.

### 11.3. Checksum và reconciliation

Hash giúp xác định file/batch có thay đổi giữa các bước; row count và aggregate totals giúp phát hiện thiếu hoặc nhân đôi dữ liệu. Với dữ liệu tài chính, so sánh tổng tiền, số lượng giao dịch và đối soát theo nguồn trước khi phát hành. Bằng chứng cần gắn với batch ID, schema version, transform version và destination commit.

## 12. Giới hạn tài nguyên và chống import abuse

Import endpoint thường xử lý dữ liệu lớn và parser phức tạp. Không giới hạn có thể gây cạn CPU, RAM, disk, database connection, queue hoặc chi phí cloud.

Đặt giới hạn phù hợp cho:

- Kích thước request/file và tổng kích thước sau giải nén.
- Số file, row, column, field, sheet, page và archive entry.
- Độ sâu JSON/XML/YAML và độ dài string.
- Batch size, message size, partition count và concurrent job.
- Timeout, retry count, backoff và dead-letter threshold.
- Tốc độ theo user, tenant, partner và source system.
- Database connection, write throughput, transaction size và lock duration.
- Staging quota, temporary storage và retention.
- Chi phí compute, storage, egress và downstream processing.

Rate limit chỉ ở API Gateway có thể không đủ nếu queue hoặc bucket có nhiều producer. Cần quota ở ingress, broker, importer, tenant và destination. Khi vượt ngưỡng, từ chối hoặc giữ job ở trạng thái pending thay vì tiếp tục tiêu thụ tài nguyên không kiểm soát.

## 13. Data privacy, encryption và retention

Import thường đưa dữ liệu cá nhân, tài chính hoặc bí mật kinh doanh vào nhiều vùng lưu tạm. Cần phân loại dữ liệu trước khi nhập và bảo đảm mọi bản sao tuân thủ chính sách bảo vệ tương ứng.

Nguyên tắc:

- Dùng TLS cho truyền tải và encryption at rest cho staging, raw, backup và destination.
- Quản lý key/KMS theo data class, tenant và môi trường khi cần.
- Không ghi toàn bộ payload, token, password hoặc PII vào log.
- Redact hoặc tokenize dữ liệu nhạy cảm trong error report và preview.
- Giới hạn quyền truy cập raw/staging và audit truy cập.
- Xác định retention cho file gốc, temporary copy, failed batch và quarantine.
- Xóa dữ liệu tạm và bản sao khi hết mục đích lưu giữ; giữ legal hold theo quy trình riêng.
- Xem xét data residency, cross-border transfer và vendor processor khi nhập từ đối tác.

Nếu cần lưu file gốc để chứng minh nguồn, bảo vệ tính toàn vẹn và quyền truy cập; không lưu bản gốc cùng một bucket công khai hoặc thư mục tạm dùng chung.

## 14. Error handling, quarantine và vận hành an toàn

Thông báo lỗi cho người gửi nên đủ để sửa dữ liệu nhưng không tiết lộ SQL, stack trace, đường dẫn nội bộ, schema bí mật hoặc dữ liệu của tenant khác. Báo cáo lỗi chi tiết nên có quyền truy cập giới hạn.

Phân loại lỗi:

| Loại lỗi | Hành động gợi ý |
|---|---|
| Authentication/authorization failure | Từ chối; ghi principal và policy result đã chuẩn hóa |
| File type/format không hỗ trợ | Quarantine hoặc reject; không thử parser khác tùy tiện |
| Schema validation failure | Báo lỗi theo row/field đã redacted; không commit batch nếu policy yêu cầu atomic |
| Business rule violation | Đưa review hoặc reject theo mức tác động |
| Malware/parser suspicion | Cách ly, hạn chế truy cập và chuyển quy trình xử lý sự cố |
| Resource limit exceeded | Dừng xử lý an toàn, giải phóng tài nguyên và ghi ngưỡng bị vượt |
| Destination unavailable | Giữ staging, retry có giới hạn và tránh duplicate |
| Partial commit/unknown state | Đối soát trạng thái trước retry hoặc rollback |

Không tự động replay mọi batch lỗi. Trước khi replay, xác định phần nào đã commit, idempotency có hiệu lực không và downstream side effect nào đã xảy ra.

## 15. Logging, audit, lineage và monitoring

Audit cần trả lời được: ai gửi dữ liệu, từ nguồn nào, batch nào, schema/transform version nào được dùng, dữ liệu đi qua những bước nào và bản ghi nào đã được commit. Không cần lưu raw payload trong log để đạt mục tiêu truy vết.

Thông tin nên ghi nhận:

- Import ID, batch ID, source identity và tenant đã xác minh.
- File/object ID, hash, size, format và source version.
- Schema ID/version, parser/transform version và code artifact.
- Thời điểm nhận, bắt đầu, kết thúc, retry và actor phê duyệt.
- Số record received/validated/rejected/inserted/updated/deleted.
- Validation error category, quarantine reason và policy decision.
- Destination ID/table/partition/object version và commit marker.
- Checksum, aggregate reconciliation và trạng thái rollback/replay.
- Downstream consumer hoặc event được phát sau commit.

Không ghi password, private key, access token, raw PII hoặc toàn bộ nội dung file vào log. Dùng structured log, correlation ID, redaction, access control, retention và đồng bộ thời gian. Bảo vệ audit khỏi bị importer hoặc tài khoản ghi dữ liệu sửa/xóa.

Chỉ số/cảnh báo hữu ích:

- Tỷ lệ batch bị reject/quarantine theo source và tenant.
- Số lượng schema drift, unknown field và validation failure.
- Kích thước, row count và thời gian xử lý vượt baseline.
- Import job chạy ngoài lịch hoặc từ principal mới.
- Tỷ lệ duplicate, partial commit, replay và retry loop.
- Queue backlog, staging storage, parser CPU/RAM và database write latency.
- Thay đổi destination, mapping, execution role hoặc secret reference.
- Dữ liệu đi vào tenant/destination không nằm trong hợp đồng.
- Số import exception quá hạn và batch chưa được review.

## 16. Kiểm thử data import có phạm vi

Kiểm thử cần xác định nguồn, tenant, pipeline, môi trường, định dạng, destination và loại thao tác được phép. Dùng dữ liệu giả lập hoặc fixture được phê duyệt; tránh import dữ liệu cá nhân thật hoặc batch có thể kích hoạt nghiệp vụ production.

Các bước xác minh phù hợp:

1. Đối chiếu inventory với API, bucket, SFTP, queue, scheduler và connector thực tế.
2. Kiểm tra authentication/authorization với principal được phép và không được phép.
3. Xác minh tenant mapping không thể bị thay bằng field do nguồn tự khai báo.
4. Kiểm tra extension/MIME/signature và parser selection bằng fixture định dạng hợp lệ/mơ hồ.
5. Kiểm tra schema, type coercion, null, duplicate header, unknown field và schema version.
6. Dùng test fixture vô hại để xác minh XML external entity bị tắt và YAML safe loading được dùng.
7. Kiểm tra giới hạn archive, nesting, row/column, payload, timeout và concurrency trong môi trường thử nghiệm.
8. Xác minh SQL/command/path mapping dùng allowlist hoặc parameterization.
9. Kiểm tra URL import không truy cập được destination ngoài allowlist hoặc metadata/private endpoint.
10. Kiểm tra duplicate event, replay, out-of-order và retry bằng event fixture.
11. Mô phỏng destination failure để xác minh partial commit, rollback và reconciliation.
12. Xác minh staging/quarantine không được consumer production đọc trước approval.
13. Kiểm tra audit, lineage, log redaction và alert.
14. Xác minh retention/cleanup và khả năng revoke/rollback batch đã nhập.

Không gửi payload khai thác, archive bomb hoặc dữ liệu độc hại thật vào production. Dùng bộ test an toàn, giới hạn thấp và môi trường cách ly để kiểm tra parser/resource controls. Không thử import vào database, bucket hoặc tenant ngoài phạm vi được phê duyệt.

## 17. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Import endpoint không xác thực nguồn | Người ngoài có thể đưa dữ liệu vào kho | Bổ sung identity, source policy và authorization |
| Tin `tenant_id` trong payload | Ghi chéo tenant hoặc truy cập sai dữ liệu | Tenant binding từ principal/source registry và kiểm tra server-side |
| Ghi trực tiếp vào production trước validation | Dữ liệu độc hại/sai lệch lan đến consumer | Staging, quarantine và commit sau policy decision |
| Parser chọn theo extension/MIME client gửi | Sai parser hoặc diễn giải khác nhau | Allowlist, magic bytes và structural parsing |
| XML external entity hoặc unsafe deserialization | Đọc tài nguyên nội bộ hoặc thực thi hành vi không mong muốn | Tắt external entity, safe parser và schema allowlist |
| Archive không giới hạn | Resource exhaustion hoặc path traversal | Giới hạn entry, depth, expanded size và path containment |
| SQL/command/path ghép từ input | Injection hoặc ghi sai vị trí | Parameterization, allowlist và object ID server-generated |
| URL import cho phép destination tùy ý | SSRF đến metadata/admin/private API | Host allowlist, DNS/redirect validation và egress policy |
| Batch không idempotent | Duplicate record hoặc side effect lặp | Batch ID, idempotency key, unique constraint và reconciliation |
| Partial commit không được quản lý | Dữ liệu không nhất quán, retry gây duplicate | Transaction/commit marker và trạng thái từng partition/record |
| Importer có quyền database admin | Một lỗi pipeline ảnh hưởng toàn bộ data store | Tách read/write identity và least privilege |
| Raw/staging bucket dùng quyền rộng | Dữ liệu nhạy cảm hoặc file chưa kiểm tra bị lộ | ACL riêng, encryption, retention và audit |
| Không có lineage/audit | Không thể xác định nguồn hoặc rollback | Batch metadata, hash, schema/transform version và destination trace |
| Không giới hạn quota/concurrency | Cạn tài nguyên hoặc tăng chi phí | Rate limit, quota, timeout và backpressure |

Ưu tiên cao với import có quyền update/delete, dữ liệu nhạy cảm, nguồn bên ngoài, parser phức tạp, cross-tenant mapping hoặc downstream side effect. Import read-only vào sandbox vẫn cần kiểm soát nếu parser chạy trên dữ liệu không tin cậy hoặc có thể truy cập mạng nội bộ.

## 18. Ví dụ inventory cho một pipeline import

Ví dụ dưới đây mô tả đối tác gửi CSV vào object storage, pipeline kiểm tra và nạp vào bảng staging trước khi phê duyệt. Các giá trị chỉ minh họa cấu trúc hồ sơ.

```yaml
data_import:
  id: IMPORT-PARTNER-CSV-001
  service: partner-data-ingestion
  source:
    type: partner-sftp-to-object-storage
    partner_id: partner-042
    identity: dedicated-sftp-key
    tenant_binding: server-side-partner-registry
  ingress:
    bucket: partner-drop-zone
    prefix: partner-042/incoming/
    public_access: disabled
    object_versioning: enabled
  file_policy:
    allowed_formats:
      - csv
    max_size: policy-defined
    encoding: UTF-8
    schema_id: partner-record-v3
    archive_files: rejected
  staging:
    location: isolated-staging-zone
    encryption: enabled
    consumer_access: importer-and-reviewer-only
    retention: policy-defined
  validation:
    signature_or_manifest: required
    checksum: server-verified
    schema: strict
    tenant_mapping: enforced
    duplicate_detection: enabled
    business_rules: required
  transform:
    artifact_version: approved-importer-release
    parameterized_database_writes: required
    external_network_access: disabled
  destination:
    type: relational-database
    schema: partner_staging
    write_identity: import-writer-limited
    production_commit: approval-required
  integrity:
    batch_id: required
    idempotency: required
    row_count_reconciliation: required
    rollback_or_compensation: documented
  abuse_controls:
    rate_limit: per-partner
    max_rows: policy-defined
    concurrency: bounded
    timeout: bounded
  observability:
    audit: enabled
    lineage: enabled
    raw_payload_logging: prohibited
  ownership:
    owner_team: data-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
```

Khi xác minh, cần kiểm tra SFTP key chỉ ghi đúng thư mục đối tác, bucket không public, event chỉ kích hoạt importer cho prefix được phép, object version/hash gắn với batch, staging không bị consumer production đọc và writer chỉ có quyền trên schema staging. Quyền commit vào production phải đi qua policy/approval riêng.

## 19. Ví dụ xử lý batch an toàn theo từng bước

Pseudocode dưới đây minh họa ranh giới giữa tiếp nhận, validate và commit. Các hàm xác thực, parser, transaction và policy phải được triển khai bằng thư viện cùng dịch vụ được tổ chức phê duyệt.

```python
def import_batch(source_context, object_ref):
    principal = verify_source_identity(source_context)
    if principal is None:
        raise ImportRejected("source_not_authenticated")

    tenant = resolve_tenant_from_trusted_registry(principal)
    if tenant is None:
        raise ImportRejected("source_not_mapped")

    raw_object = read_immutable_object_version(object_ref)
    batch_id = create_batch_id(principal, raw_object.version)
    digest = calculate_server_side_digest(raw_object.bytes)

    enforce_file_size_limit(raw_object.size)
    file_type = identify_file_type(raw_object.bytes)
    require_allowed_type(file_type, allowed_types={"text/csv"})

    staged = store_in_quarantine(
        batch_id=batch_id,
        tenant=tenant,
        digest=digest,
        object_version=raw_object.version,
    )

    rows = parse_csv_with_strict_limits(staged)
    validated = validate_schema_and_business_rules(rows)
    enforce_tenant_scope(validated, tenant)
    deduplicated = apply_idempotency_and_deduplication(validated, batch_id)

    decision = evaluate_import_policy(
        principal=principal,
        tenant=tenant,
        batch_id=batch_id,
        row_count=len(deduplicated),
    )
    if not decision.allowed:
        quarantine_batch(batch_id, decision.reason)
        raise ImportRejected("policy_denied")

    with destination_transaction() as tx:
        write_to_limited_staging_table(tx, tenant, batch_id, deduplicated)
        record_batch_commit(tx, batch_id, digest, len(deduplicated))

    emit_audit_event(batch_id, principal.id, tenant, digest)
    return batch_id
```

Ví dụ này là cấu trúc minh họa, không phải mã chạy trực tiếp. Trong triển khai thực tế, cần xử lý transaction timeout, partial commit, cleanup, replay, schema version, privacy và lỗi downstream. Không đưa raw file hoặc secret vào exception/log; batch ID và digest phải được gắn với object version bất biến.

## 20. Vòng đời và quản lý thay đổi

Import pipeline thay đổi khi thêm nguồn, đổi schema, nâng parser, thay mapping, chuyển bucket/database hoặc cấp quyền cho đối tác. Một thay đổi nhỏ ở field mapping có thể làm sai dữ liệu hàng loạt; một quyền mới trên bucket có thể mở thêm đường import.

Một vòng đời tham khảo:

1. **Đăng ký nguồn:** ghi owner, principal, mục đích, tenant và data class.
2. **Thiết kế ingress:** chọn API/SFTP/bucket/queue và xác thực nguồn.
3. **Định nghĩa contract:** file type, schema, version, validation và compatibility.
4. **Thiết kế pipeline:** staging, parser isolation, transform, IAM và destination.
5. **Đánh giá:** privacy, threat model, tenant boundary, resource limits và downstream effects.
6. **Phê duyệt:** xác nhận quyền ghi, delete/upsert, approval và rollback.
7. **Triển khai:** version hóa code, schema, mapping, policy và artifact.
8. **Vận hành:** theo dõi batch, lineage, quality, anomaly, error và cost.
9. **Rà soát:** kiểm tra source principal, secret, schema, destination grant và ngoại lệ.
10. **Ngừng nguồn:** thu hồi credential, xóa trigger/route, xử lý staging và retention theo policy.

Các thay đổi cần kích hoạt rà soát gồm thêm partner/tenant, endpoint mới, schema field nhạy cảm, thay đổi quyền database/bucket, parser/dependency mới, transform code, URL destination, retention, data residency và downstream consumer mới. Mỗi ngoại lệ cần owner, lý do, scope, thời hạn, kiểm soát bù và audit.

## 21. Checklist kiểm kê data import

- [ ] Đã liệt kê mọi nguồn import: file, API, webhook, SFTP, bucket, queue, database, ETL và admin tool.
- [ ] Mỗi pipeline có owner, source identity, endpoint, tenant, destination và consumer.
- [ ] Nguồn gửi được xác thực; IP, filename và payload metadata không được dùng làm bằng chứng duy nhất.
- [ ] File/object có ID/version/hash và provenance phù hợp.
- [ ] File type được kiểm tra bằng allowlist, signature và structural parser.
- [ ] Parser chạy với quyền tối thiểu, isolation và giới hạn tài nguyên.
- [ ] CSV/XLSX, XML, JSON/YAML, binary và archive có policy định dạng riêng.
- [ ] XML external entity và unsafe deserialization bị tắt khi không cần.
- [ ] Archive có giới hạn entry, depth, expanded size, timeout và path traversal.
- [ ] Schema/version, type coercion, null, unknown field và business rules được xác định.
- [ ] Tenant binding được xác minh server-side; không tin tenant ID trong payload.
- [ ] Mapping và transform dùng parameterized query, allowlist và object ID server-generated.
- [ ] URL import có SSRF protection và egress allowlist.
- [ ] Raw/staging/curated zone được tách quyền và encryption.
- [ ] Dữ liệu chưa validate không được consumer production đọc.
- [ ] Importer có quyền tối thiểu; read, write, delete, DDL và approve được tách khi phù hợp.
- [ ] Batch ID, idempotency, transaction/commit marker và reconciliation được triển khai.
- [ ] Retry, replay, duplicate và partial commit có hành vi được xác định.
- [ ] Size, row, batch, concurrency, rate, timeout và cost có quota.
- [ ] Log/audit/lineage không làm lộ secret hoặc PII không cần thiết.
- [ ] Retention, cleanup, rollback và incident/quarantine process có owner.
- [ ] Kiểm thử dùng nguồn, tenant, destination và dữ liệu trong phạm vi được phê duyệt.
- [ ] Thay đổi schema, source, parser, role và destination được version hóa và rà soát.

## Kết luận

Data import là một đường ghi quan trọng vào data store và data platform. Bề mặt tấn công bao gồm nguồn gửi, endpoint, trigger, parser, schema, transform, staging, quyền ghi và downstream consumer. Xác thực nguồn, tenant binding server-side, file/schema validation, parser isolation, giới hạn tài nguyên, parameterized transform và quyền tối thiểu giúp ngăn dữ liệu không tin cậy vượt qua trust boundary. Batch ID, idempotency, transaction/commit marker, checksum, reconciliation và lineage bảo vệ tính toàn vẹn cũng như khả năng điều tra. Khi raw, staging và production được tách biệt, dữ liệu chỉ được commit sau policy decision và mọi thay đổi pipeline có owner cùng bằng chứng, tổ chức có thể giảm nguy cơ import trở thành đường ghi trái phép, data poisoning hoặc làm hỏng dữ liệu trên diện rộng.
