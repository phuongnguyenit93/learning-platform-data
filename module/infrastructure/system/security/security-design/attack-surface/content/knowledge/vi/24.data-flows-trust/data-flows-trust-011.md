# Data transformation: kiểm kê và bảo vệ bề mặt chuyển đổi dữ liệu

**Data transformation** là tập hợp thao tác làm thay đổi biểu diễn, cấu trúc, kiểu, ngữ nghĩa, mức chi tiết hoặc vị trí của dữ liệu khi dữ liệu đi qua ứng dụng, API, dịch vụ tích hợp, hạ tầng cloud và pipeline xử lý. Các thao tác thường gặp gồm parse, deserialize, validate, normalize, map, enrich, join, filter, aggregate, redact, tokenize, encrypt, compress, serialize, encode, decode và chuyển đổi định dạng.

Trong quản lý bề mặt tấn công, **data transformation surface** bao gồm mọi thành phần nhận dữ liệu đầu vào rồi diễn giải hoặc tạo ra một biểu diễn mới: parser, serializer, schema registry, mapping rule, template engine, ETL job, stream processor, API gateway, message broker, data lake, thư viện xử lý file, dịch vụ chuyển đổi tài liệu, bộ giải mã và các tác vụ chạy theo lịch. Một lỗi ở bất kỳ bước nào có thể làm thay đổi ý nghĩa dữ liệu, bỏ qua kiểm soát, làm lộ thông tin, gây lỗi toàn pipeline hoặc biến dữ liệu không đáng tin thành dữ liệu được hệ thống tin cậy.

Bề mặt này liên quan trực tiếp đến nhiều ranh giới tin cậy. Dữ liệu có thể đến từ người dùng, đối tác, thiết bị, webhook, service khác, file tải lên hoặc hệ thống cũ. Sau khi parse hay chuẩn hóa, dữ liệu vẫn giữ nguyên nguồn gốc và mức độ tin cậy ban đầu. Việc chuyển từ JSON sang object, từ CSV sang bảng, từ văn bản sang HTML hoặc từ một schema sang schema khác không tự làm cho dữ liệu trở nên an toàn.

## 1. Data transformation trong bề mặt tấn công

Một hệ thống thường biến đổi dữ liệu nhiều lần trước khi lưu trữ hoặc thực hiện nghiệp vụ. Ví dụ, một request API có thể được giải mã, parse thành object, kiểm tra schema, chuẩn hóa identifier, ánh xạ sang model nội bộ, bổ sung thông tin tenant, ghi vào database, phát event JSON và được một consumer chuyển thành bản ghi phân tích.

Mỗi bước có thể tạo ra một cách diễn giải mới. Nếu các thành phần không thống nhất về encoding, kiểu dữ liệu, quy tắc chuẩn hóa hoặc schema, attacker có thể khai thác sự khác biệt để vượt kiểm tra, truy cập nhầm tài nguyên, chèn nội dung hoặc làm sai kết quả nghiệp vụ.

Các nhóm thao tác phổ biến:

| Nhóm thao tác | Ví dụ | Rủi ro bảo mật cần xem xét |
|---|---|---|
| Parse và deserialize | JSON, XML, YAML, CSV, Protobuf | Parser ambiguity, parser exploit, object construction không an toàn |
| Normalize và canonicalize | Unicode, URL, path, email, hostname | Kiểm tra trên một dạng nhưng xử lý trên dạng khác |
| Validate và coerce | Schema, type casting, enum, date | Bỏ sót giá trị biên, overflow, type confusion |
| Mapping và enrichment | DTO sang domain model, thêm tenant/owner | Gán nhầm trường, mass assignment, sai nguồn dữ liệu |
| Join và aggregate | SQL join, stream aggregation, ETL | Rò rỉ liên tenant, sai phạm vi, mất lineage |
| Encode và serialize | JSON, HTML, XML, CSV, URL | Injection, mất ranh giới dữ liệu và cú pháp |
| Redact và tokenize | Mask PII, token hóa account | Rò rỉ qua field phụ, khả năng liên kết lại |
| Encrypt và sign | Mã hóa payload, ký event | Ký sai biểu diễn, xác minh sai thứ tự, quản lý key yếu |
| Compress và archive | gzip, ZIP, Parquet | Decompression bomb, path traversal khi giải nén |
| Convert file/media | PDF, image, office document, OCR | Parser lỗi, metadata leakage, nội dung ẩn |

Không nên đánh giá transformation chỉ bằng câu hỏi “đầu vào có hợp lệ không”. Cần xác định dữ liệu đến từ đâu, ai kiểm soát nó, thành phần nào diễn giải dữ liệu, bước biến đổi có thể thay đổi điều gì và consumer tiếp theo dùng kết quả cho quyết định nào.

### 1.1. Transformation không phải trust upgrade

Parse thành công chỉ chứng minh parser tạo được một cấu trúc theo quy tắc của nó. Validation thành công chỉ chứng minh dữ liệu đáp ứng các điều kiện đã khai báo. Normalize thành công chỉ tạo một dạng biểu diễn theo thuật toán đã chọn. Những kết quả này không chứng minh người gửi có quyền cung cấp dữ liệu, dữ liệu phản ánh sự thật hoặc dữ liệu được phép dùng cho mọi mục đích.

Ví dụ, một request chứa tenant_id có thể hợp lệ về kiểu UUID nhưng vẫn không được phép chọn tenant đó. Một file CSV có header đúng vẫn có thể chứa dữ liệu của khách hàng khác. Một event được serialize thành JSON đúng cú pháp vẫn có thể mang actor hoặc resource giả mạo.

Giữ riêng các thuộc tính sau trong suốt pipeline:

- **Nguồn gốc:** user, partner, workload, system job hay nguồn đã xác minh.
- **Mức tin cậy:** untrusted, validated, internally generated hoặc verified theo một cơ chế cụ thể.
- **Chủ thể chịu trách nhiệm:** principal hoặc service identity đã tạo/gửi dữ liệu.
- **Phạm vi:** tenant, project, region, environment và purpose được phép sử dụng.
- **Phân loại:** public, internal, confidential, restricted hoặc phân loại nội bộ tương đương.
- **Lịch sử biến đổi:** bước, phiên bản rule, schema và thời điểm đã xử lý.

### 1.2. Phạm vi cần kiểm kê

Inventory phải bao gồm transformation đồng bộ trong request path, transformation bất đồng bộ trong queue/stream, batch/ETL theo lịch và thao tác thủ công qua console hoặc công cụ vận hành. Đừng bỏ qua script migration, data import, export, reporting, backup restore và công cụ hỗ trợ khách hàng.

Một ứng dụng có thể dùng nhiều thư viện cho cùng một định dạng. API gateway parse JSON, service parse lại JSON, ORM ánh xạ sang model, worker serialize event và data warehouse đọc lại event đó. Mỗi parser hoặc serializer có thể có mặc định khác nhau.

## 2. Kiến trúc pipeline và ranh giới tin cậy

Một pipeline điển hình có các bước nhận dữ liệu, kiểm tra transport, parse, validate, normalize, enrich, transform nghiệp vụ, ghi dữ liệu và phát kết quả đến consumer. Cần thể hiện cả đường dữ liệu lỗi, retry, dead-letter và các bản sao được tạo ra.

~~~mermaid
flowchart LR
    A[User, partner, device] --> B[API gateway or file ingress]
    B --> C[Decode and parse]
    C --> D[Schema and semantic validation]
    D --> E[Normalize and canonicalize]
    E --> F[Map and enrich]
    F --> G[Business transformation]
    G --> H[Persist or publish]
    H --> I[Downstream consumer]
    I --> J[Report, search or analytics]
    C --> X[Reject and quarantine]
    D --> X
    F --> Y[Audit and lineage]
    G --> Y
    H --> Y
    K[Transformation config and schema registry] --> C
    K --> D
    K --> E
    K --> F
~~~

Các trust boundary cần xác định:

- Từ client, partner hoặc file upload đến ingress.
- Từ byte stream đến parser và object trong bộ nhớ.
- Từ dữ liệu đã parse đến dữ liệu đã validate.
- Từ giá trị do client gửi đến giá trị được hệ thống bổ sung.
- Từ một schema/version đến schema/version khác.
- Từ service hoặc tenant này sang service hoặc tenant khác.
- Từ transformation engine đến database, object storage, queue và external API.
- Từ dữ liệu gốc đến bản sao đã redact, aggregate hoặc export.
- Từ người cấu hình mapping/rule đến runtime thực thi transformation.
- Từ pipeline chính đến retry, dead-letter, replay và backfill.

Với mỗi boundary, ghi nhận identity, quyền, data classification, giao thức, parser, schema, validation, encryption, logging, failure behavior và consumer. Một boundary vẫn tồn tại khi hai service nằm cùng VPC hoặc cùng cluster; network location không thay thế xác thực và authorization.

## 3. Kiểm kê transformation surface

Bắt đầu bằng danh sách tất cả luồng dữ liệu và các bước biến đổi trên từng luồng. Một transformation có thể được khai báo trong code, cấu hình, schema registry, SQL, notebook, workflow engine, template, plugin hoặc giao diện quản trị.

| Thành phần | Thông tin cần ghi nhận | Câu hỏi kiểm kê |
|---|---|---|
| Data source | Owner, identity, tenant, origin, classification | Ai tạo hoặc kiểm soát dữ liệu? |
| Entry point | API, webhook, upload, queue, database, batch | Dữ liệu vào hệ thống qua đâu? |
| Parser | Library, version, format, options | Byte được diễn giải theo quy tắc nào? |
| Schema | Name, version, compatibility, owner | Cấu trúc nào được chấp nhận? |
| Validation | Syntax, type, range, business rules | Điều kiện nào được thực thi ở đâu? |
| Normalization | Unicode, case, path, date, number | Giá trị được đưa về dạng nào? |
| Mapping | Source field, target field, defaults | Trường nào được sao chép hoặc thay thế? |
| Enrichment | Lookup source, cache, external call | Dữ liệu bổ sung có đáng tin không? |
| Transformation code | Runtime, package, image, commit | Logic nào thực thi và ai thay đổi? |
| Destination | Database, object store, topic, API | Kết quả được ghi hoặc gửi đến đâu? |
| Identity and access | Service account, role, secret | Transformation có quyền gì? |
| Failure path | Retry, quarantine, DLQ, fallback | Dữ liệu lỗi được xử lý thế nào? |
| Observability | Metrics, logs, trace, audit | Có phát hiện sai lệch hoặc mất dữ liệu không? |
| Lineage | Input reference, rule version, output reference | Có truy vết nguồn và phép biến đổi không? |
| Lifecycle | Owner, review, deprecation, expiry | Rule/schema còn được sử dụng không? |

Nguồn phát hiện gồm API contract, route/controller, serializer, DTO/model mapper, ORM, database view/trigger, migration, event schema, message consumer, ETL workflow, scheduled job, notebook, serverless function, container image, object storage event, cloud data processing service và cấu hình của gateway.

Ghi nhận cả transformation được thực thi tự động lẫn transformation chỉ chạy khi có sự cố hoặc yêu cầu hỗ trợ. Các đường ít được dùng thường thiếu kiểm thử và vẫn có quyền truy cập dữ liệu quan trọng.

### 3.1. Effective transformation

Cấu hình khai báo có thể khác với hành vi runtime do default, override, version drift hoặc thứ tự áp dụng. Cần quan sát effective configuration trên từng instance/job, gồm:

- Parser và serializer thực tế được nạp.
- Schema/version thực tế được consumer sử dụng.
- Thứ tự decode, normalize, validate và map.
- Rule precedence giữa default, environment, tenant và request.
- Feature flag, plugin, custom function và runtime expression.
- Locale, timezone, encoding và runtime option.
- Package/image digest và phiên bản dependency.
- Quyền đọc nguồn, ghi đích và gọi dịch vụ ngoài.

Không dựa vào tên file hoặc tên rule để kết luận hành vi. Kiểm tra cấu hình đã triển khai, đường gọi và dữ liệu đầu ra trong môi trường được phép.

## 4. Nguồn gốc, phân loại và lineage của dữ liệu

Transformation thường tạo ra nhiều bản sao có mức nhạy cảm và quyền truy cập khác nhau. Một trường PII có thể được copy sang event, cache, search index, data lake, dashboard hoặc file export. Nếu chỉ phân loại database nguồn, tổ chức sẽ bỏ sót các bản sao phát sinh trong pipeline.

Mỗi luồng cần định nghĩa:

- Data owner và business purpose.
- Source system, source identity và thời điểm nhận.
- Tenant, region, environment và data residency.
- Classification của từng field hoặc nhóm field.
- Các consumer được phép nhận dữ liệu.
- Field nào được giữ, loại bỏ, mask, tokenize hoặc aggregate.
- Retention và deletion propagation cho từng bản sao.
- Cách liên kết output với input và transformation version.

Lineage nên ghi nhận định danh nguồn, phiên bản schema, phiên bản rule/code, thời điểm xử lý, job/run ID và định danh output. Tránh ghi raw payload nhạy cảm vào metadata lineage; dùng reference có kiểm soát hoặc hash phù hợp khi cần đối chiếu.

### 4.1. Không tin provenance chỉ vì metadata có mặt

Các field như source, tenant, created_by, verified, is_internal hoặc trusted có thể do client gửi. Chỉ đánh dấu provenance đã xác minh khi hệ thống suy ra từ authenticated principal, chữ ký hợp lệ, workload identity hoặc nguồn dữ liệu đã được xác thực.

Nếu cần chuyển tiếp provenance qua message broker, bảo vệ metadata bằng envelope được xác thực hoặc tạo metadata mới ở trusted boundary. Consumer phải biết metadata nào do producer kiểm soát và metadata nào do platform gắn.

### 4.2. Data minimization trong từng bước

Chỉ truyền các field cần cho bước tiếp theo. Mapping toàn bộ object nguồn sang object đích dễ làm xuất hiện trường mới ngoài dự kiến khi schema nguồn được mở rộng. Dùng allowlist field và kiểm tra thay đổi schema để hạn chế việc dữ liệu nhạy cảm tự động lan sang consumer mới.

## 5. Parse và deserialize dữ liệu đầu vào

Parsing chuyển byte hoặc text thành cấu trúc mà chương trình có thể xử lý. Parser là thành phần quan trọng của bề mặt tấn công vì nó tiếp xúc trực tiếp với dữ liệu thường do bên ngoài kiểm soát.

Rủi ro phổ biến:

- Parser hoặc thư viện có lỗ hổng memory corruption, denial of service hoặc code execution.
- Nested structure quá sâu, object quá lớn hoặc số lượng phần tử vượt giới hạn.
- JSON có duplicate key được các parser diễn giải khác nhau.
- XML external entity, entity expansion hoặc truy cập tài nguyên ngoài.
- YAML cho phép tag/object construction không an toàn hoặc alias expansion quá lớn.
- CSV có quoted field, newline, delimiter hoặc encoding bất thường.
- Binary format có length field, offset hoặc nesting không hợp lệ.
- Parser chấp nhận dữ liệu trailing sau object hợp lệ.
- MIME type, file extension và định dạng thực tế không khớp.

Biện pháp kiểm soát:

- Chọn parser được duy trì, cập nhật bản vá và theo dõi advisory.
- Tắt tính năng không cần như external entity, remote schema fetch hoặc arbitrary object construction.
- Giới hạn kích thước byte, độ sâu nesting, số field, số record và thời gian xử lý.
- Đặt timeout và giới hạn CPU/memory cho parser xử lý file hoặc payload phức tạp.
- Từ chối duplicate key hoặc định nghĩa rõ cách xử lý thống nhất.
- Kiểm tra trailing bytes, malformed input và unsupported format.
- Phân biệt parse error với dữ liệu hợp lệ có giá trị rỗng.
- Chạy parser rủi ro cao trong worker/container có quyền tối thiểu.
- Không thực thi macro, script, template hoặc code nhúng từ file không tin cậy.

### 5.1. Kiểm tra file thực tế

Không tin riêng phần mở rộng hoặc Content-Type do client gửi. Kết hợp allowlist loại file, signature/magic bytes, parser thực tế và giới hạn kích thước. Nếu một file được chuyển qua nhiều công cụ, kiểm tra lại định dạng sau mỗi bước chuyển đổi.

Đối với PDF, ảnh, audio/video và tài liệu office, parser có thể xử lý metadata, font, embedded object, attachment hoặc nội dung nén. Giới hạn thời gian và tài nguyên; cô lập worker; cập nhật thư viện; loại bỏ nội dung active nếu nghiệp vụ không cần.

### 5.2. JSON và duplicate key

Một số parser giữ giá trị đầu tiên, parser khác giữ giá trị cuối cùng khi object có key lặp. Nếu gateway kiểm tra một giá trị nhưng service dùng giá trị còn lại, attacker có thể tạo parser differential.

Ví dụ minh họa payload có trường lặp:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Chọn một chính sách thống nhất, ưu tiên từ chối duplicate key ở ranh giới nhận dữ liệu. Kiểm thử parser của gateway, service và consumer bằng cùng bộ fixture.

### 5.3. XML và YAML

XML cần cấu hình parser an toàn, tắt external entity và external DTD nếu không có nhu cầu rõ ràng; giới hạn entity expansion và schema retrieval. YAML cần dùng safe loader, giới hạn alias/nesting và không cho phép tag khởi tạo object tùy ý. Schema validation không thay thế parser hardening.

## 6. Normalize và canonicalize

Normalization đưa nhiều cách biểu diễn của cùng một giá trị về dạng chuẩn theo một quy tắc cụ thể. Canonicalization chọn biểu diễn duy nhất để so sánh, định danh, ký hoặc kiểm tra quyền.

Các trường thường cần chuẩn hóa gồm:

- Unicode text, case folding và whitespace.
- URL, hostname, path và query parameter.
- Email, phone number và account identifier.
- Timestamp, timezone và locale.
- Currency, decimal và unit of measure.
- MIME type, filename và archive path.
- JSON/XML khi tạo nội dung ký hoặc hash.
- Identifier dùng trong cache key, database key và authorization.

### 6.1. Thứ tự xử lý

Một lỗi thường gặp là kiểm tra một dạng rồi sử dụng một dạng khác. Ví dụ, ứng dụng kiểm tra path trước khi URL decode nhưng filesystem nhận path sau khi decode; hoặc gateway chuẩn hóa một lần trong khi backend decode lần thứ hai.

Định nghĩa pipeline chuẩn cho từng loại dữ liệu. Các bước decode phải có số lần và thứ tự xác định; từ chối encoding lỗi hoặc double encoding ngoài contract. Chỉ normalize một lần tại ranh giới được quy định, sau đó truyền giá trị canonical cùng metadata cần thiết.

~~~mermaid
flowchart TD
    A[Raw input] --> B[Decode once under a defined format]
    B --> C[Reject malformed or ambiguous form]
    C --> D[Canonicalize for the field type]
    D --> E[Validate canonical value]
    E --> F[Authorize using canonical identity]
    F --> G[Use the same canonical value downstream]
~~~

### 6.2. Unicode và ký tự tương tự

Unicode có nhiều cách biểu diễn một ký tự nhìn giống nhau. Normalization form NFC/NFKC, case folding và xử lý ký tự combining mark có thể thay đổi kết quả so sánh. Không áp dụng một quy tắc toàn cục cho mọi field vì có thể làm thay đổi nội dung hợp lệ hoặc ý nghĩa nghiệp vụ.

Với username, domain hoặc identifier, định nghĩa alphabet được phép, normalization form và quy tắc uniqueness. Với nội dung tự do, bảo toàn nội dung theo yêu cầu nghiệp vụ và encode an toàn tại nơi hiển thị. Cân nhắc ký tự confusable trong tên miền, tài khoản và nhãn quản trị.

### 6.3. URL và path

URL có thể chứa percent encoding, separator khác nhau, dot segment, query lặp và hostname Unicode. Path traversal có thể xảy ra khi kiểm tra trước decode, giải mã nhiều lần hoặc ghép path từ nhiều nguồn.

Kiểm soát:

- Dùng parser URL/path chuẩn của nền tảng.
- Xác định rõ quy tắc percent decode và từ chối chuỗi malformed.
- Chuẩn hóa separator và dot segment trước khi kiểm tra containment.
- Kiểm tra đường dẫn canonical nằm trong root được phép sau khi resolve symlink.
- Không dùng chuỗi URL thô làm quyết định authorization.
- Không tự nối hostname, path hoặc query bằng string concatenation.
- Với outbound URL, kiểm tra scheme, hostname, port, DNS resolution và redirect theo policy.

### 6.4. Email, hostname và identifier

Không dùng regex tự viết làm nguồn chân lý cho mọi chuẩn email/hostname. Quy định normalization phù hợp với loại identifier, kiểm tra uniqueness ở dạng canonical và bảo vệ quy trình đổi tên. Tránh tự động lowercase toàn bộ giá trị nếu semantics của hệ thống đích phân biệt chữ hoa/thường.

## 7. Validation cú pháp, kiểu và nghiệp vụ

Validation cần được chia thành nhiều lớp để mỗi lớp có mục đích rõ ràng:

1. **Syntax validation:** dữ liệu có đúng định dạng không?
2. **Structural validation:** field bắt buộc, kiểu, độ sâu và cardinality có đúng không?
3. **Semantic validation:** giá trị có ý nghĩa hợp lệ trong domain không?
4. **Authorization validation:** principal có quyền dùng giá trị hoặc tác động lên resource không?
5. **State validation:** thao tác có hợp lệ với trạng thái hiện tại không?
6. **Destination validation:** dữ liệu có được phép gửi đến consumer hoặc vùng lưu trữ đó không?

Ví dụ, amount có thể là decimal hợp lệ, nằm trong range, nhưng principal không được phép sửa amount của order đã thanh toán. account_id có thể tồn tại nhưng thuộc tenant khác. Không gộp tất cả thành một hàm isValid khiến ranh giới bảo mật khó kiểm tra.

### 7.1. Allowlist và giới hạn

Dùng allowlist cho enum, field, format, destination và operation. Đặt giới hạn tối đa/tối thiểu cho độ dài, số lượng, range, precision, nesting, batch size và thời gian. Giới hạn cần phù hợp với nghiệp vụ và được thực thi trước khi cấp tài nguyên lớn.

Không dựa vào việc loại bỏ một vài ký tự nguy hiểm để làm sạch mọi input. Validation nên từ chối dạng không hợp lệ theo contract; encoding/escaping phải được thực hiện theo context ở nơi sử dụng.

### 7.2. Schema validation không thay thế authorization

Schema có thể xác nhận owner_id là UUID, nhưng không xác nhận người gửi được phép thay đổi owner. Không map trực tiếp toàn bộ request vào entity nhạy cảm. Dùng request DTO với field allowlist, sau đó gán các field được phép thay đổi sau khi kiểm tra quyền và trạng thái.

### 7.3. Validation ở nhiều tầng

Gateway có thể kiểm tra kích thước và định dạng chung; service chịu trách nhiệm kiểm tra business rule và authorization; database enforce constraint và referential integrity. Không xem validation ở gateway là đủ vì request có thể đến từ internal caller, queue, batch import hoặc đường đi khác.

## 8. Type coercion, precision và biểu diễn số

Ép kiểu tự động có thể làm thay đổi dữ liệu. Một giá trị string có thể được chuyển thành number, boolean hoặc date theo quy tắc khác nhau giữa ngôn ngữ, database và serializer.

Rủi ro thường gặp:

- Overflow hoặc underflow khi chuyển integer.
- Truncation khi chuyển decimal sang integer.
- Sai precision khi dùng floating point cho tiền.
- NaN, Infinity hoặc exponent cực lớn vượt kỳ vọng.
- Boolean được diễn giải từ chuỗi không thống nhất.
- Timestamp bị hiểu theo timezone mặc định hoặc locale của máy.
- Số lớn bị mất chính xác khi đi qua JavaScript number hoặc JSON consumer.
- Unit conversion sai do nhầm đơn vị hoặc làm tròn nhiều lần.

Với dữ liệu tài chính, dùng decimal/fixed-point với scale và rounding mode được định nghĩa. Với integer, xác định signedness và range. Với timestamp, dùng định dạng có timezone rõ ràng, chuẩn hóa UTC khi phù hợp và lưu precision cần thiết. Với unit, mang theo đơn vị hoặc schema thể hiện rõ đơn vị đo.

Không chấp nhận giá trị đặc biệt như NaN/Infinity nếu business contract không cho phép. Kiểm tra trước và sau coercion; không để một giá trị vượt range trở thành giá trị hợp lệ do wraparound hoặc truncation.

### 8.1. Ví dụ kiểm tra số tiền

~~~python
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def parse_amount(raw_value):
    if not isinstance(raw_value, str) or len(raw_value) > 32:
        raise ValueError("invalid amount representation")

    try:
        amount = Decimal(raw_value)
    except InvalidOperation:
        raise ValueError("invalid amount")

    if not amount.is_finite():
        raise ValueError("amount must be finite")

    if amount < Decimal("0") or amount > Decimal("1000000"):
        raise ValueError("amount outside allowed range")

    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
~~~

Đây là ví dụ minh họa. Range, currency, scale và rounding mode phải được xác định theo nghiệp vụ; không dùng kiểm tra kiểu dữ liệu thay cho quyền thay đổi giao dịch.

## 9. Mapping, projection và mass assignment

Mapping chuyển field từ cấu trúc nguồn sang cấu trúc đích. Projection chọn một tập field; enrichment bổ sung thông tin từ nguồn khác. Các bước này thường làm phát sinh rủi ro khi mapping tự động hoặc dùng cấu hình rộng.

Các lỗi thường gặp:

- Copy mọi field từ request vào entity nội bộ.
- Mapping field cùng tên nhưng khác ý nghĩa hoặc trust level.
- Ghi đè owner, tenant, role, status, price hoặc approval_state.
- Dùng default value làm mất phân biệt giữa “không gửi” và “gửi giá trị rỗng”.
- Field mới trong schema nguồn tự động xuất hiện trong schema đích.
- Enrichment lấy dữ liệu từ nguồn chưa xác thực hoặc cache sai tenant.
- Join theo identifier không duy nhất hoặc không kiểm tra tenant.
- Mapping lỗi nhưng fallback sang giá trị mặc định có quyền cao hơn.

Kiểm soát:

- Dùng explicit mapping và allowlist field.
- Tách input DTO, domain model và persistence model.
- Tạo field quản trị từ authenticated context hoặc trusted source.
- Phân biệt absent, null, empty và default.
- Xác định precedence giữa client, server và nguồn enrichment.
- Enforce tenant/owner relationship trong truy vấn và tại database khi phù hợp.
- Review mapping khi schema nguồn hoặc đích thay đổi.
- Kiểm thử trường nhạy cảm không thể bị client ghi đè.

### 9.1. Ví dụ mapping an toàn

~~~python
def create_profile(request, authenticated_user):
    profile = {
        "display_name": validate_display_name(request.get("display_name")),
        "timezone": validate_timezone(request.get("timezone")),
        "owner_id": authenticated_user.subject_id,
        "tenant_id": authenticated_user.tenant_id,
        "role": "member",
        "status": "pending",
    }
    return profile
~~~

Ví dụ chỉ đưa các trường được phép từ request vào model và lấy owner/tenant từ principal đã xác thực. Luồng cập nhật cần kiểm tra quyền, field mutable và trạng thái hiện tại trước khi ghi.

### 9.2. Enrichment và lookup

Enrichment có thể gọi directory, billing service, CRM, metadata API hoặc database khác. Kiểm tra identity của nguồn, tenant scope, freshness, cache key và fallback. Không dùng kết quả cache của tenant A cho tenant B chỉ vì key thiếu tenant dimension.

Nếu enrichment gọi URL hoặc endpoint dựa trên dữ liệu đầu vào, áp dụng kiểm soát outbound request và SSRF. Không cho mapping rule tùy ý truy cập metadata endpoint, file system hoặc secret store.

## 10. Join, aggregation và phân vùng tenant

Join kết hợp dữ liệu từ nhiều nguồn. Sai join condition có thể làm lộ dữ liệu, gán nhầm chủ sở hữu hoặc làm sai báo cáo. Aggregation có thể tiết lộ thông tin cá nhân qua nhóm nhỏ hoặc truy vấn lặp.

Cần xác minh:

- Join key có uniqueness và semantics rõ.
- Tenant, region và classification được giữ trong join condition.
- Authorization được thực thi ở nguồn và consumer.
- Không tin tenant ID do record không tin cậy cung cấp.
- Null/missing key không làm join thành cross product ngoài ý muốn.
- Aggregation có giới hạn group size và chống suy luận khi cần.
- Cache, materialized view và index có partition đúng.
- Quyền export phản ánh classification của toàn bộ dữ liệu hợp nhất.

Ví dụ SQL minh họa việc ràng buộc tenant ở cả hai phía:

~~~sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

Giá trị authorized_tenant_id phải được lấy từ principal hoặc context đã xác minh. Không dùng giá trị tenant do client tự gửi làm nguồn authorization. Với dữ liệu lớn, kiểm tra cả query plan, row-level security và quyền truy cập trực tiếp vào view/table.

## 11. Serialize, encode và output context

Serialization chuyển object thành byte hoặc text để lưu trữ, truyền qua network hoặc gửi cho consumer. Encoding chuyển dữ liệu sang biểu diễn phù hợp với một context. Lỗi phổ biến là dùng một dạng escaping cho mọi nơi.

| Context đầu ra | Kiểm soát cần dùng |
|---|---|
| HTML text | HTML text encoding |
| HTML attribute | Attribute encoding và quote phù hợp |
| JavaScript | Serialize thành literal an toàn, tránh nối chuỗi |
| URL component | URL component encoding |
| SQL value | Parameterized query |
| Shell argument | Tránh shell; dùng API argument an toàn |
| CSV | Escape quote/delimiter và xử lý formula injection |
| JSON | Serializer chuẩn, schema và giới hạn field |
| XML | Serializer chuẩn, kiểm soát entity và namespace |
| Log | Structured logging, field allowlist, redaction |

Không serialize bằng cách ghép chuỗi thủ công khi có serializer chuẩn. Không dùng HTML escaping để bảo vệ SQL hoặc shell. Output encoding phải dựa trên nơi dữ liệu sẽ được diễn giải.

### 11.1. CSV và spreadsheet formula injection

CSV export có thể được mở bằng spreadsheet. Cell bắt đầu bằng ký tự như =, +, - hoặc @ có thể bị diễn giải thành công thức tùy phần mềm. Khi xuất dữ liệu không tin cậy, áp dụng chính sách an toàn cho spreadsheet export, escape đúng theo định dạng và kiểm tra lại file bằng công cụ consumer thực tế.

Không làm biến đổi dữ liệu gốc âm thầm. Nếu cần tạo phiên bản an toàn cho spreadsheet, ghi nhận đó là một export transformation riêng và mô tả cách xử lý trong contract.

### 11.2. Content type và response negotiation

Không để client điều khiển serializer hoặc template không giới hạn thông qua Accept, query parameter hay header tùy ý. Allowlist định dạng được hỗ trợ; kiểm tra quyền export; giới hạn kích thước; và áp dụng policy bảo vệ dữ liệu cho từng format.

## 12. Injection do transformation sai context

Một giá trị an toàn ở nguồn có thể trở thành cú pháp có ý nghĩa khi được đưa vào context khác. Ví dụ, text được nối vào HTML, SQL, shell command, LDAP filter, XPath, template hoặc log message.

Nguyên tắc:

- Giữ dữ liệu và cú pháp tách biệt.
- Dùng parameterized API cho SQL và truy vấn tương tự.
- Dùng serializer/template engine có auto-escaping phù hợp.
- Không cho user input trở thành tên class, module, expression hoặc function.
- Không tạo shell command từ string có dữ liệu không tin cậy.
- Validate tên cột, sort key và identifier bằng allowlist vì parameter binding không thay thế được cho mọi identifier.
- Kiểm tra dữ liệu sau transformation trước khi gửi đến consumer có khả năng thực thi.

Template engine, expression language và mapping DSL có thể trở thành môi trường thực thi code. Tắt reflection, arbitrary function call, file/network access và dynamic import nếu không cần. Nếu phải hỗ trợ rule tùy chỉnh, chạy trong sandbox có giới hạn tài nguyên, quyền và thời gian.

## 13. Redaction, masking và tokenization

Transformation thường được dùng để giảm dữ liệu nhạy cảm trước khi chia sẻ hoặc phân tích. Những thao tác này có semantics khác nhau:

- **Masking:** che một phần hiển thị, ví dụ chỉ giữ bốn ký tự cuối.
- **Redaction:** loại bỏ hoặc thay thế dữ liệu nhạy cảm.
- **Pseudonymization:** thay identifier bằng giá trị giả có thể liên kết lại bằng thông tin bổ sung.
- **Tokenization:** thay giá trị bằng token và lưu mapping trong hệ thống được kiểm soát.
- **Hashing:** tạo digest một chiều theo thuật toán; không tự động làm dữ liệu vô danh.
- **Aggregation:** gộp nhiều record thành số liệu hoặc nhóm.

Rủi ro:

- Chỉ che UI nhưng raw value vẫn có trong API, export hoặc log.
- Redaction chạy sau khi raw data đã được ghi vào queue hoặc temporary file.
- Field nhạy cảm được copy sang field alias hoặc nested object chưa được xử lý.
- Token có thể được liên kết lại qua mapping store bị lộ.
- Hash không salt của email hoặc số điện thoại dễ bị dò từ từ điển.
- Aggregate group quá nhỏ cho phép suy luận cá nhân.
- Backup, cache và dead-letter giữ bản chưa redacted.
- Policy redaction thay đổi nhưng consumer cũ vẫn nhận dữ liệu raw.

Kiểm soát:

- Phân loại field trước transformation.
- Áp dụng data minimization ở nguồn và redaction trước điểm chia sẻ.
- Dùng schema-aware policy thay vì chỉ dựa vào regex.
- Kiểm tra nested object, array, exception, metadata và attachment.
- Bảo vệ token mapping, salt và key riêng biệt.
- Giới hạn quyền re-identification.
- Xác định bản sao nào cần xóa khi sửa hoặc xóa dữ liệu nguồn.
- Dùng canary value giả để kiểm tra rò rỉ end-to-end.

### 13.1. Hash không đồng nghĩa anonymization

Hash ổn định của giá trị ít entropy vẫn có thể bị dò. Nếu cần correlation có kiểm soát, cân nhắc keyed HMAC hoặc tokenization với key được quản lý riêng. Xác định ai có thể thực hiện liên kết lại, key rotation ảnh hưởng ra sao và output có thể kết hợp với dữ liệu công khai nào.

### 13.2. Thứ tự redaction

Nếu dữ liệu được serialize hoặc copy sang nhiều sink trước khi redact, một nhánh có thể giữ raw value. Xác định điểm redaction duy nhất được enforce trước các nhánh phân phối; kiểm tra cả queue, retry, local spool, archive và error path.

## 14. Encryption, signing và canonical representation

Encryption bảo vệ confidentiality; signing/MAC bảo vệ integrity và authenticity theo key. Transformation trước hoặc sau các thao tác này có thể làm thay đổi byte, thứ tự field, encoding hoặc semantics.

Cần định nghĩa rõ:

- Dữ liệu nào được mã hóa và ở boundary nào.
- Encryption algorithm, mode, nonce/IV và key source.
- Key ownership, rotation, revocation và access policy.
- Signing format và canonicalization algorithm.
- Thành phần nào xác minh chữ ký và trước/sau bước decode nào.
- Metadata nào nằm trong authenticated envelope.
- Replay protection, timestamp, sequence và event identity.
- Cách xử lý khi signature invalid hoặc key unavailable.

Không xác minh chữ ký trên một biểu diễn rồi thực hiện authorization trên biểu diễn khác mà không có quy tắc canonicalization được chuẩn hóa. Với JSON/XML signature, dùng canonicalization chuẩn phù hợp với protocol và thư viện đáng tin cậy. Không tự sắp xếp field hoặc serialize lại theo quy tắc không được hai phía thống nhất.

### 14.1. Encrypt-then-transform

Nếu ciphertext bị parse, normalize hoặc chuyển đổi định dạng như text trước khi decrypt, dữ liệu có thể hỏng hoặc phát sinh cách diễn giải không mong muốn. Thường cần xác thực envelope, kiểm tra metadata và giải mã theo protocol đã định nghĩa trước khi xử lý nội dung. Chỉ thực hiện transformation sau khi xác minh tính toàn vẹn phù hợp.

### 14.2. Không để metadata vượt qua bảo vệ

Encryption payload nhưng để tenant, owner, routing key hoặc classification không được xác thực có thể cho phép thay đổi cách xử lý. Dùng authenticated additional data hoặc chữ ký bao phủ metadata quan trọng khi protocol hỗ trợ.

## 15. Compression, archive và giới hạn tài nguyên

Compression và archive giúp giảm dung lượng nhưng có thể tạo ra chênh lệch lớn giữa kích thước nén và kích thước giải nén. ZIP/TAR còn có đường dẫn, symlink, nested archive và metadata.

Rủi ro:

- Decompression bomb tiêu tốn CPU, memory hoặc disk.
- Archive path traversal ghi file ra ngoài thư mục đích.
- Symlink trong archive trỏ đến vị trí nhạy cảm.
- Nested archive làm vượt giới hạn kiểm tra.
- File giải nén ghi đè file đã có.
- Metadata hoặc tên file chứa ký tự điều khiển.
- Compression side channel trong giao thức trộn secret với input attacker kiểm soát.

Kiểm soát:

- Giới hạn compressed size, uncompressed size, expansion ratio và số entry.
- Giới hạn nesting, thời gian và tài nguyên giải nén.
- Resolve canonical path và xác nhận nằm trong destination root.
- Từ chối absolute path, traversal, symlink hoặc hardlink ngoài policy.
- Không ghi đè file hiện hữu nếu chưa có quy trình an toàn.
- Dùng thư viện archive được cập nhật.
- Quét và parse trong worker cô lập.
- Không đưa secret và attacker-controlled content vào cùng compression context khi có nguy cơ side channel.

## 16. ETL, batch và data warehouse

ETL/ELT thường đọc dữ liệu từ nhiều nguồn, biến đổi theo rule và ghi sang data warehouse hoặc lake. Đây là bề mặt lớn vì job có thể chạy với quyền đọc rộng, xử lý khối lượng lớn và tạo bản sao lâu dài.

Inventory cần ghi nhận:

- Source connector, identity, scope và quyền đọc.
- Job definition, code/image, package và owner.
- Transformation SQL, notebook, UDF, stored procedure và dependency.
- Secret/credential được dùng để truy cập nguồn và đích.
- Staging bucket, temporary table, checkpoint và output.
- Partition, tenant key, region và classification.
- Schedule, trigger, retry, backfill và replay.
- Data quality rule, reconciliation và lineage.
- Retention, deletion và quyền truy cập warehouse.

Kiểm soát:

- Tách service identity theo job và data domain.
- Giới hạn source/destination và egress.
- Dùng staging area riêng, encryption và lifecycle rõ.
- Không dùng quyền admin warehouse cho mọi job.
- Parameterize truy vấn và giới hạn dynamic SQL.
- Kiểm tra tenant isolation ở cả staging, intermediate table và output.
- Version hóa job, schema và transformation code.
- Review thay đổi UDF, notebook và package.
- Kiểm tra record count, checksum hoặc reconciliation khi cần.
- Audit truy cập dữ liệu và thay đổi pipeline.
- Có cơ chế quarantine record lỗi thay vì âm thầm loại bỏ.

### 16.1. Batch import và export

Batch file thường có header, encoding, delimiter và schema do bên gửi khai báo. Kiểm tra manifest, checksum hoặc chữ ký nếu protocol yêu cầu; xác minh sender identity; giới hạn số record và kích thước; validate từng record; và ghi nhận tổng số record nhận, chấp nhận, từ chối, ghi thành công.

Export cần áp dụng quyền theo từng dataset và field, không mặc định người có quyền xem dashboard được phép tải toàn bộ raw data. Link tải cần có expiry, scope và audit.

### 16.2. Backfill và replay

Backfill có thể chạy lại logic cũ trên dữ liệu mới hoặc logic mới trên dữ liệu cũ. Kiểm tra schema compatibility, side effect, idempotency và quyền truy cập. Không replay message từ dead-letter queue bằng principal quá rộng hoặc đích không được xác minh.

## 17. Stream processing và message transformation

Stream processor thường parse event, enrich, filter, aggregate, route và publish sang topic khác. Một event có thể được xử lý nhiều lần do retry hoặc consumer rebalance.

Kiểm soát:

- Xác thực producer và topic ACL.
- Ràng buộc tenant, event type và schema version.
- Dùng bounded buffer, timeout và backpressure.
- Đặt giới hạn event size, key size và batch size.
- Thiết kế idempotency và duplicate handling.
- Quản lý ordering, sequence và late-arriving event.
- Không tin routing key hoặc tenant field do producer tùy ý đặt.
- Bảo vệ schema registry và quyền publish schema.
- Audit rule change, topic change và consumer group access.
- Giới hạn retry; dùng dead-letter có quyền và retention riêng.

### 17.1. Schema evolution

Schema mới có thể thêm field, đổi type, đổi meaning hoặc làm field cũ optional. Một consumer cũ có thể bỏ qua field mới, diễn giải sai default hoặc deserialize khác. Định nghĩa backward/forward compatibility, version policy và migration window; kiểm tra producer/consumer matrix trước rollout.

Không để consumer tự suy luận semantics từ field name. Ghi rõ đơn vị, enum, nullability, timestamp precision và default behavior trong schema contract.

### 17.2. Idempotency và duplicate

Retry có thể khiến một event được xử lý nhiều lần. Nếu transformation tạo payment, entitlement hoặc account state, duplicate có thể gây tác động nghiệp vụ. Dùng idempotency key có nguồn tin cậy, lưu trạng thái xử lý và xác định transaction boundary. Không dùng payload hash đơn thuần làm idempotency key nếu payload có thể thay đổi giữa lần gửi hoặc collision có ý nghĩa nghiệp vụ.

## 18. API gateway và service-to-service transformation

Gateway thường decode, validate, rewrite header, map path, transform body và chuyển tiếp request. Sai khác giữa gateway và backend có thể tạo request smuggling, authorization bypass hoặc validation bypass.

Kiểm tra:

- Content-Length và Transfer-Encoding parsing.
- Duplicate header và header case normalization.
- Path rewrite, percent decoding và query parameter lặp.
- JSON duplicate key, content type và charset.
- Header do proxy gắn so với header client có thể giả mạo.
- Request/response body transformation và giới hạn streaming.
- Redirect, retry và outbound destination.
- Identity propagation và tenant context.
- Authorization trước/sau rewrite.
- Error mapping và response filtering.

Gateway cần xóa hoặc ghi đè header trust-sensitive do client gửi, sau đó gắn metadata từ authenticated context. Backend phải xác thực gateway identity và không tin mọi request chỉ vì đi qua mạng nội bộ.

### 18.1. Request smuggling và parser differential

Nếu proxy và backend không thống nhất cách diễn giải framing, header hoặc body length, hai thành phần có thể nhìn thấy hai request khác nhau. Dùng cấu hình parser nhất quán, từ chối framing mơ hồ, cập nhật proxy/backend và kiểm thử ở ranh giới thực tế. Không chỉ kiểm thử handler ứng dụng khi lỗi nằm ở chuỗi proxy.

### 18.2. Header và context propagation

Không forward tùy tiện header như X-User, X-Tenant, X-Role, Forwarded hoặc header nội bộ khác. Xác định proxy tin cậy, xóa header từ client và tạo lại giá trị từ identity đã xác minh. Giới hạn độ dài và số lượng header để tránh resource exhaustion.

## 19. Authorization sau transformation

Transformation có thể thay đổi resource identifier, owner, tenant, role, path hoặc trạng thái. Authorization phải được áp dụng trên resource và semantics cuối cùng mà thao tác sẽ sử dụng.

Ví dụ, hệ thống kiểm tra quyền trên chuỗi path thô, sau đó normalize và resolve symlink thành một file khác. Hoặc kiểm tra tenant_id trước khi enrichment thay tenant theo lookup. Trong cả hai trường hợp, quyết định quyền không còn gắn với resource cuối cùng.

Nguyên tắc:

- Xác định canonical resource identity trước khi quyết định quyền.
- Kiểm tra quyền trên object đích sau mapping/enrichment.
- Không cho client gán owner, tenant, role hoặc approval state.
- Re-check authorization khi transformation đổi resource hoặc destination.
- Enforce tenant boundary trong query và storage layer.
- Bảo vệ cache key khỏi thiếu tenant hoặc classification.
- Ghi audit actor, resource trước/sau, transformation version và outcome.
- Không coi chữ ký hoặc checksum là bằng chứng authorization.

Nếu transformation có thể đổi destination, cần kiểm tra quyền gửi dữ liệu đến destination mới và data residency tương ứng. Nếu transformation làm dữ liệu nhạy cảm hơn hoặc kết hợp nhiều nguồn, áp classification cao nhất phù hợp với output.

## 20. Transformation config, rule engine và supply chain

Mapping, schema, template, UDF và transformation package có thể được triển khai như cấu hình hoặc code. Người có quyền sửa rule có thể tác động lên dữ liệu của nhiều tenant hoặc nhiều hệ thống.

Rủi ro:

- Rule có thể gọi file, network, environment variable hoặc secret.
- Template có thể thực thi expression ngoài dự kiến.
- Package dependency bị thay thế hoặc chứa mã độc.
- Schema registry cho phép producer độc hại đăng ký schema gây lỗi consumer.
- Rule được sửa trực tiếp trong production mà không review.
- Dynamic config thay đổi thứ tự xử lý hoặc tắt validation.
- Một bản build khác nhau giữa worker khiến kết quả không nhất quán.

Kiểm soát:

- Version hóa transformation code, config, schema và package.
- Review và phê duyệt thay đổi theo mức ảnh hưởng dữ liệu.
- Pin dependency và image digest; xác minh provenance/signature.
- Giới hạn quyền read/write/network của runtime.
- Sandbox UDF, template và rule tùy chỉnh.
- Không nhúng secret trong rule hoặc notebook.
- Tách quyền author, approve, deploy và execute.
- Có rollback, immutable revision và audit before/after.
- Test bằng dữ liệu tổng hợp trước khi chạy production.
- Theo dõi drift giữa instance/job và source of truth.

### 20.1. Quyền quản trị rule

Một rule có thể đọc nhiều nguồn và ghi nhiều đích. Quyền sửa rule nên được đánh giá như quyền thay đổi code có thể tác động đến dữ liệu. Ghi nhận người tạo, reviewer, ticket, version, thời điểm triển khai và job đã áp dụng version đó.

### 20.2. Secret và credential

Dùng secret manager hoặc workload identity; giới hạn scope theo job; rotate và revoke khi nghi ngờ lộ. Không để debug output, exception, notebook output hoặc artifact chứa credential. Kiểm tra temporary file, environment dump và cache khi job kết thúc.

## 21. Error handling, quarantine và fallback

Transformation lỗi có thể dẫn đến mất dữ liệu, xử lý sai hoặc mở quyền ngoài dự kiến. Error path cần được thiết kế như một phần của pipeline chính.

Phân loại lỗi:

- Parse error hoặc format không hỗ trợ.
- Schema/type mismatch.
- Business validation failure.
- Authorization failure.
- Dependency/lookup unavailable.
- Destination unavailable hoặc timeout.
- Partial write hoặc transaction conflict.
- Transformation rule exception.
- Data quality anomaly.

Kiểm soát:

- Từ chối dữ liệu không hợp lệ với error code ổn định.
- Quarantine record lỗi cùng metadata tối thiểu và quyền truy cập hạn chế.
- Không ghi raw payload nhạy cảm vào log lỗi.
- Không fallback sang rule ít kiểm tra hơn khi dependency lỗi.
- Không tự chuyển tenant, owner hoặc destination sang giá trị mặc định có quyền cao.
- Retry có giới hạn, backoff và idempotency.
- Tách transient error khỏi permanent data error.
- Có dead-letter retention, access control và quy trình replay.
- Bảo đảm partial processing có thể phát hiện và reconcile.
- Cảnh báo khi tỷ lệ reject, drop hoặc retry tăng bất thường.

Fallback phải bảo toàn security invariant. Nếu không thể xác minh identity, schema hoặc destination, dừng thao tác nhạy cảm và đưa record vào trạng thái cần xử lý. Không âm thầm bỏ qua validation để giữ pipeline chạy.

## 22. Observability và audit cho transformation

Cần quan sát cả trạng thái kỹ thuật lẫn chất lượng và tính toàn vẹn của dữ liệu. Metrics hữu ích gồm:

- Số record nhận, parse thành công, reject, quarantine và publish.
- Tỷ lệ lỗi theo schema/version, source và transformation rule.
- Input/output bytes, expansion ratio và thời gian xử lý.
- Retry, duplicate, timeout, backlog và dead-letter count.
- Record count hoặc reconciliation mismatch giữa các bước.
- Transformation version và schema version đang chạy.
- Thay đổi destination, permission, rule và secret reference.
- Dữ liệu nhạy cảm bị phát hiện trong output test hoặc kiểm tra policy.

Log nên ghi job/run ID, event ID, source reference, rule version, schema version, outcome và reason code. Tránh ghi raw payload hoặc toàn bộ field nhạy cảm. Correlation ID cần có giới hạn kích thước và không được dùng thay identity.

Audit cho transformation quản trị nên ghi actor, action, object, before/after hoặc revision reference, approval, timestamp và outcome. Lưu audit ở nơi người có quyền sửa pipeline không thể tự xóa dấu vết của mình.

### 22.1. Data quality và security signal

Một thay đổi nhỏ có thể làm số lượng record output tăng hoặc giảm đột ngột. Đặt baseline và cảnh báo cho volume drift, null rate, unique key count, distribution shift, field mới, field biến mất và tenant distribution. Data quality signal không tự chứng minh có tấn công, nhưng giúp phát hiện lỗi mapping, schema drift hoặc truy cập dữ liệu bất thường.

### 22.2. Không log dữ liệu để debug quá mức

Dùng synthetic fixture, masked sample hoặc reference đến record có kiểm soát. Nếu cần xem raw record cho incident, yêu cầu quyền có thời hạn, scope và audit. Xóa bản sao tạm sau khi hoàn thành theo retention policy.

## 23. Kiểm thử transformation có phạm vi

Kiểm thử cần xác định source, principal, tenant, format, parser, schema, rule, destination và consumer thuộc phạm vi. Ưu tiên môi trường test, dữ liệu giả, destination cô lập và tài khoản thử nghiệm.

Các bước xác minh:

1. Đối chiếu inventory với parser, schema, mapping, rule và version thực tế.
2. Kiểm tra kích thước, nesting, số record và timeout ở input boundary.
3. Thử malformed input, duplicate key, encoding lỗi và trailing data.
4. Kiểm tra normalization với Unicode, percent encoding, case và path edge case.
5. Thử overflow, underflow, NaN, Infinity, precision và timezone.
6. Xác minh field allowlist và thử mass assignment vào owner, tenant, role, status.
7. Kiểm tra join condition, tenant partition và cache key.
8. Kiểm tra output encoding trong HTML, JSON, CSV, SQL và log context.
9. Dùng canary data để xác minh redaction/tokenization end-to-end.
10. Kiểm tra signature, canonicalization, replay và metadata integrity.
11. Mô phỏng archive expansion, nested archive và path traversal trong sandbox.
12. Kiểm tra retry, duplicate, idempotency, partial write và dead-letter.
13. Xác minh schema evolution với producer/consumer version đang hỗ trợ.
14. Kiểm tra quyền của service account, job, rule editor và destination.
15. Xác minh audit và lineage có thể nối input, rule version và output.
16. So sánh record count/checksum/reconciliation giữa các bước.
17. Kiểm tra rollback và replay không tạo side effect ngoài dự kiến.
18. Xác nhận log/error output không chứa secret hoặc raw PII.

Không gửi payload độc hại đến hệ thống production ngoài phạm vi được phép. Dùng fixture có kiểm soát và worker cô lập cho parser/file test. Kiểm thử phải đo cả output lẫn side effect, không chỉ status code.

### 23.1. Property-based và fuzz testing

Property-based testing kiểm tra các thuộc tính phải luôn đúng với nhiều input khác nhau, ví dụ normalization phải idempotent, parse-serialize phải bảo toàn semantics theo contract hoặc output không được vượt giới hạn. Fuzz testing giúp tìm crash, hang và parser differential với dữ liệu bất thường.

Giới hạn CPU, memory và thời gian của fuzz target. Lưu seed và input tái hiện lỗi; phân loại lỗi theo parser, transformation rule và consumer.

### 23.2. Differential testing

Khi nhiều thành phần parse cùng một format, chạy cùng fixture qua gateway, service, worker và consumer. So sánh cấu trúc và semantics. Nếu kết quả khác nhau, thống nhất parser option hoặc từ chối dạng dữ liệu mơ hồ trước khi nó đi qua nhiều trust boundary.

### 23.3. Metamorphic testing

Metamorphic testing kiểm tra quan hệ giữa input và output khi không dễ xác định output chính xác cho mọi trường hợp. Ví dụ, áp dụng normalization hai lần phải cho kết quả như một lần; thay đổi thứ tự field JSON không được thay đổi semantics; hoặc retry cùng event phải không tạo side effect thứ hai khi contract yêu cầu idempotency.

## 24. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Request có duplicate JSON key | Gateway và backend chọn giá trị khác nhau | Validation bypass hoặc thay đổi role/tenant |
| URL/path được decode nhiều lần | Authorization kiểm tra trước canonicalization | Path traversal hoặc truy cập resource ngoài scope |
| Import file có nested archive | Không giới hạn expansion và nesting | Resource exhaustion hoặc ghi file ngoài thư mục |
| Client gửi owner/tenant field | Mass assignment và mapping toàn object | Chiếm quyền sở hữu hoặc truy cập liên tenant |
| Schema producer thay đổi | Consumer cũ diễn giải field/type khác | Sai nghiệp vụ, bỏ qua policy hoặc crash |
| CSV export chứa formula | Không xử lý spreadsheet context | Formula injection khi người dùng mở file |
| ETL join thiếu tenant key | Quyền query rộng và partition sai | Rò rỉ dữ liệu giữa tenant |
| Rule engine nhận expression tùy ý | Có file/network/secret access | Code execution hoặc data exfiltration |
| Redaction chỉ áp dụng cho UI | Queue/archive vẫn giữ raw value | Rò rỉ PII qua bản sao |
| Hash identifier không key | Giá trị dễ đoán | Re-identification bằng dictionary |
| Signature kiểm tra sai canonical form | Hai bên chuẩn hóa khác nhau | Giả mạo hoặc từ chối nhầm event |
| Retry không idempotent | Consumer tạo side effect lặp | Double charge hoặc cấp quyền trùng |
| Enrichment dùng cache thiếu tenant | Cache key không có tenant scope | Trả dữ liệu của tenant khác |
| Parser XML/YAML không an toàn | External entity hoặc object construction | SSRF, đọc file hoặc code execution |
| Transformation fallback bỏ validation | Dependency lỗi kích hoạt chế độ permissive | Dữ liệu sai hoặc quyền vượt scope |

## 25. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Parser không giới hạn tài nguyên | Denial of service | Giới hạn bytes, depth, count, CPU và timeout |
| Parser/serializer có version lỗi thời | Exploit parser hoặc sai semantics | Patch, pin version và kiểm tra advisory |
| Gateway/backend parse khác nhau | Validation hoặc authorization bypass | Từ chối input mơ hồ, thống nhất parser |
| Normalize sau authorization | Dùng resource khác với resource đã kiểm tra | Canonicalize trước quyết định quyền |
| Mapping tự động toàn object | Mass assignment | Explicit allowlist và DTO riêng |
| Join thiếu tenant boundary | Cross-tenant disclosure | Enforce tenant key ở query/storage |
| Rule engine có quyền rộng | RCE, SSRF hoặc exfiltration | Sandbox và least privilege |
| Redaction sau khi phân phối | Raw PII tồn tại ở bản sao | Redact trước fan-out và rà soát mọi sink |
| Không có schema versioning | Consumer hiểu sai dữ liệu | Contract/version compatibility |
| Retry không idempotent | Side effect trùng lặp | Idempotency key và transaction design |
| Không có lineage/audit | Không điều tra được thay đổi | Ghi rule version, actor và run reference |
| Export không kiểm soát | Rò rỉ dữ liệu quy mô lớn | Scope, approval, expiry và audit |

Ưu tiên cao với đường biến đổi có thể thay đổi identity, tenant, owner, permission, destination hoặc dữ liệu nhạy cảm. Parser có thể thực thi code, rule engine có quyền truy cập rộng, join liên tenant và redaction sai cũng cần xử lý sớm.

## 26. Ví dụ policy cho transformation pipeline

Ví dụ YAML sau mô tả baseline cho một pipeline nhận event từ partner, chuẩn hóa và chuyển tiếp đến hệ thống nội bộ. Đây là cấu trúc minh họa; schema thực tế phải được định nghĩa theo nền tảng triển khai.

~~~yaml
transformation_policy:
  pipeline: partner-order-events
  owner_team: integration-platform
  environment: production

  source:
    type: authenticated-webhook
    allowed_partners:
      - partner-a
    max_payload_bytes: 1048576
    accepted_content_types:
      - application/json

  parser:
    format: json
    reject_duplicate_keys: true
    reject_trailing_data: true
    max_depth: 32
    max_fields: 200
    timeout_ms: 500

  schema:
    name: partner-order-event
    version: 3
    unknown_fields: reject
    compatibility: explicit

  normalization:
    decode_policy: once
    text_form: NFC
    timestamp_timezone: UTC
    reject_malformed_encoding: true

  validation:
    required_fields:
      - event_id
      - order_reference
      - event_type
    max_string_length: 2048
    reject_non_finite_numbers: true
    business_rules: versioned

  mapping:
    mode: explicit_allowlist
    client_controls:
      - order_reference
      - event_type
    server_controls:
      - tenant_id
      - received_at
      - source_identity
    prohibit_mass_assignment: true

  privacy:
    raw_credentials: prohibited
    redact_personal_fields_before_publish: true
    token_mapping_access: restricted

  destination:
    topic: internal-order-events
    allowlist_only: true
    tenant_partition_required: true
    transport: tls

  execution:
    service_identity: partner-event-transformer
    network_egress: approved-destinations-only
    max_runtime_seconds: 10
    idempotency_required: true

  failure:
    invalid_record: quarantine
    retry_transient_only: true
    max_attempts: 5
    dead_letter_access: restricted

  audit:
    record_actor_and_rule_version: true
    record_schema_version: true
    record_input_output_reference: true
    raw_payload_logging: prohibited
~~~

Khai báo policy không tự chứng minh runtime enforce. Cần kiểm tra parser option, mapping implementation, service identity, topic ACL, tenant partition, redaction point, retry behavior và quyền đọc quarantine thực tế.

## 27. Ví dụ event sau transformation

Ví dụ JSON dưới đây minh họa event đã được chuẩn hóa và gắn metadata từ trusted ingress. Các identifier là dữ liệu giả.

~~~json
{
  "event_id": "evt-example-7f2a",
  "schema_version": 3,
  "event_type": "order.status_changed",
  "source": {
    "partner_ref": "partner-a",
    "identity_verified": true
  },
  "context": {
    "tenant_ref": "tenant-example-18",
    "received_at": "2026-11-28T10:15:30Z",
    "transformation_version": "order-event-map-12"
  },
  "data": {
    "order_reference": "order-example-42",
    "status": "confirmed",
    "amount": "125.50",
    "currency": "USD"
  },
  "privacy": {
    "raw_payload_retained": false,
    "personal_fields_redacted": true
  }
}
~~~

Trong hệ thống thực tế, identity_verified, tenant_ref, received_at và transformation_version phải được tạo hoặc xác minh bởi thành phần tin cậy. Không cho partner tự đặt các metadata này trong payload rồi consumer coi là bằng chứng.

## 28. Ví dụ pipeline có kiểm soát

Pseudocode sau minh họa thứ tự xử lý ở một ingress. Chi tiết triển khai phải phù hợp với protocol, framework và business rule thực tế.

~~~python
def handle_partner_event(raw_body, authenticated_partner):
    enforce_size_limit(raw_body, max_bytes=1_048_576)

    parsed = parse_json_rejecting_duplicate_keys(raw_body)
    validate_schema(parsed, schema_name="partner-order-event", version=3)

    normalized = normalize_event_once(parsed)
    validate_semantics(normalized)

    tenant = resolve_partner_tenant(authenticated_partner)
    authorize_partner_event(authenticated_partner, tenant, normalized)

    domain_event = map_explicit_fields(
        normalized,
        trusted_partner=authenticated_partner,
        trusted_tenant=tenant,
    )

    enriched = enrich_from_authorized_sources(domain_event, tenant)
    output = redact_fields_for_destination(enriched)

    publish_idempotently(
        output,
        destination=approved_topic_for(tenant),
        idempotency_key=output["event_id"],
    )

    record_transformation_audit(
        partner=authenticated_partner.subject_id,
        tenant=tenant.id,
        schema_version=3,
        rule_version="order-event-map-12",
        event_id=output["event_id"],
    )
~~~

Các hàm trong ví dụ đại diện cho những kiểm soát độc lập. Không gom mọi logic vào một helper không rõ semantics. authenticated_partner phải đến từ xác thực transport/token/signature đã thành công; tenant phải được resolve từ quan hệ đã được quản lý; destination phải được chọn từ registry được phê duyệt.

## 29. Vòng đời và quản lý thay đổi

Transformation thay đổi khi source thêm field, schema nâng version, business rule cập nhật, consumer mới được thêm hoặc destination được chuyển. Một thay đổi có thể tác động đến nhiều bản sao và consumer mà người sửa rule không nhìn thấy.

Vòng đời tham khảo:

1. **Đăng ký:** ghi source, destination, owner, purpose và data classification.
2. **Thiết kế:** mô tả schema, trust boundary, mapping và canonicalization.
3. **Đánh giá:** xác định threat, quyền runtime, dữ liệu nhạy cảm và side effect.
4. **Phê duyệt:** review code, rule, schema, dependency và destination.
5. **Kiểm thử:** dùng fixture, fuzz, differential test và test tenant.
6. **Triển khai:** phát hành version bất biến và rollout có kiểm soát.
7. **Xác minh:** đối chiếu effective config, output, lineage và record count.
8. **Giám sát:** theo dõi error rate, drift, duplicate, drop và data quality.
9. **Rà soát:** kiểm tra quyền, dependency, consumer và retention định kỳ.
10. **Ngừng sử dụng:** thu hồi identity/secret, dừng job và xử lý bản sao theo policy.

Các thay đổi cần kích hoạt review gồm đổi parser, serializer, normalization, schema, field mapping, join key, redaction, encryption, destination, service account, retry, UDF, package hoặc data retention. Ngoại lệ cần owner, lý do, phạm vi, thời hạn và kiểm soát bù.

## 30. Checklist kiểm kê data transformation

- [ ] Đã liệt kê source, entry point, parser, schema, transformation và destination của từng luồng.
- [ ] Đã xác định owner, principal, tenant, region, purpose và classification.
- [ ] Đã kiểm kê parser/serializer, version và cấu hình runtime thực tế.
- [ ] Đã giới hạn payload size, nesting, record count, runtime và tài nguyên.
- [ ] Parser từ chối input malformed, duplicate key hoặc dạng mơ hồ theo policy.
- [ ] XML/YAML và parser file đã tắt tính năng nguy hiểm không cần thiết.
- [ ] Decode, normalization và canonicalization có thứ tự và số lần rõ ràng.
- [ ] Authorization dùng canonical resource identity sau transformation.
- [ ] Type coercion, numeric range, precision, timezone và unit được định nghĩa.
- [ ] Schema validation tách biệt với semantic validation và authorization.
- [ ] Mapping dùng allowlist; field owner, tenant, role và status được bảo vệ.
- [ ] Enrichment, join, cache và aggregate giữ tenant boundary.
- [ ] Output encoding phù hợp với HTML, SQL, shell, URL, CSV, JSON và log context.
- [ ] Rule/template/UDF không có quyền file, network hoặc secret vượt nhu cầu.
- [ ] Redaction xảy ra trước fan-out; mọi queue, retry, archive và export được kiểm tra.
- [ ] Tokenization, hashing và pseudonymization có kiểm soát re-identification.
- [ ] Encryption/signature dùng canonicalization và authenticated metadata rõ ràng.
- [ ] Archive/compression có giới hạn expansion, nesting và path traversal.
- [ ] ETL/stream job có identity riêng, versioning, lineage và tenant isolation.
- [ ] Retry, replay, duplicate và partial write có idempotency/reconciliation.
- [ ] Error path có quarantine, dead-letter, retention và access policy.
- [ ] Transformation config, schema và dependency có version, review và audit.
- [ ] Observability ghi được rule version, schema version, run ID và outcome.
- [ ] Log/error không chứa raw secret hoặc payload nhạy cảm ngoài policy.
- [ ] Có test malformed input, parser differential, fuzz, property và regression.
- [ ] Có thể truy vết input reference, transformation version và output reference.
- [ ] Rollback/backfill/replay không tạo side effect ngoài dự kiến.
- [ ] Offboarding thu hồi credential, dừng job và xử lý bản sao theo retention.

## Kết luận

Data transformation là bề mặt tấn công trải dài từ parser đầu vào đến mapping, normalization, enrichment, serialization, ETL, stream processing và consumer cuối. Mỗi bước có thể thay đổi biểu diễn hoặc ngữ nghĩa dữ liệu, tạo bản sao mới và tác động đến quyết định authorization. Cần kiểm kê đầy đủ source, parser, schema, rule, identity, destination và failure path; duy trì provenance và lineage; giới hạn tài nguyên; chuẩn hóa trước khi so sánh hoặc cấp quyền; dùng mapping allowlist; bảo vệ tenant boundary; encode theo output context; redact trước khi phân phối; và kiểm soát rule/dependency như code. Khi effective transformation, output và quyền truy cập được xác minh xuyên suốt, tổ chức có thể duy trì tính toàn vẹn của dữ liệu và giảm nguy cơ injection, disclosure, privilege bypass, resource exhaustion hoặc sai lệch nghiệp vụ.

