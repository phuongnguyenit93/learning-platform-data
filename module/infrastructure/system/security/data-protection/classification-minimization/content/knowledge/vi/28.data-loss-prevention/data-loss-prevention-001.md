# Phát hiện dữ liệu nhạy cảm

Trong chương **Data loss prevention** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **phát hiện dữ liệu nhạy cảm** (*sensitive data detection/discovery*) là quá trình **xác định dữ liệu nào có thể cần bảo vệ đặc biệt, đang xuất hiện ở đâu, ở mức chi tiết nào, dưới dạng gì và với độ tin cậy bao nhiêu**. Kết quả phát hiện giúp kiểm kê tài sản, gắn nhãn, thiết kế kiểm soát truy cập, masking/redaction, giới hạn thu thập và xử lý, chính sách DLP, retention và xóa dữ liệu trong toàn bộ vòng đời.

Đây không đơn thuần là dùng biểu thức chính quy để tìm email hoặc số điện thoại. Dữ liệu nhạy cảm có thể là **danh tính và liên hệ, dữ liệu tài chính, thông tin giao dịch, hồ sơ có nghĩa vụ đặc thù, khóa và thông tin xác thực, tài liệu kinh doanh bí mật, nội dung trao đổi tự do, ảnh, âm thanh, vector embeddings hoặc kết quả tổng hợp có khả năng suy ngược**. Cũng một chuỗi số có thể là mã vận đơn giả, số điện thoại thật hoặc mã định danh chỉ có ý nghĩa trong một hệ thống khác. Do đó, detector phải dựa trên **loại dữ liệu, cấu trúc, ngữ cảnh, provenance, nguồn tin cậy, mục đích, phạm vi người nhận và chính sách được phê duyệt**.

Ví dụ, hệ thống hỗ trợ giao hàng có thể lưu số điện thoại người nhận trong trường cấu trúc được gắn nhãn Confidential, nhưng nhân viên lại vô tình chép số đó vào trường ghi chú tự do. Nếu chỉ scan cột recipient_phone, tổ chức sẽ bỏ sót bản sao trong notes, logs, ticket, file export hoặc prompt gửi tới dịch vụ AI. Ngược lại, nếu chặn mọi chuỗi mười chữ số, một tài liệu hướng dẫn dùng dữ liệu giả có thể bị coi nhầm là chứa thông tin khách hàng thật.

> **Nguyên tắc:** Detector trả về **bằng chứng và mức độ tin cậy về khả năng dữ liệu nhạy cảm tồn tại**; nó không tự thay **quyết định phân loại, quyền sử dụng, nghĩa vụ pháp lý, phê duyệt chia sẻ hay quyền truy cập bản rõ**. Phải phân biệt **không phát hiện** với **đã kiểm tra đầy đủ và xác nhận an toàn**, đồng thời bảo vệ chính dữ liệu/đoạn trích mà bộ phát hiện xử lý.

Bài này tập trung vào **detection và discovery**: chọn đối tượng cần tìm, thiết kế bộ phát hiện, tính hiệu quả, cách ứng dụng trên dữ liệu cấu trúc/phi cấu trúc và luồng xử lý thực, kiểm thử sai lệch, liên kết các bước sau phát hiện và quản trị vòng đời. Các quy tắc, nhãn, chỉ số và đoạn mã đều là **ví dụ giả lập**, cần điều chỉnh theo lĩnh vực, nghĩa vụ và môi trường của tổ chức.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **sensitive data discovery, detection, classification, labeling, DLP enforcement** và data minimization.
2. Nhận diện các nhóm dữ liệu có thể nhạy cảm: định danh, liên hệ, tài chính, bí mật kỹ thuật, tài liệu kinh doanh và nội dung suy dẫn.
3. Xác định phạm vi scan trên **database, file, email, cloud, endpoint, log, API, export, ảnh, PDF và AI data flow**.
4. Thiết kế pipeline phát hiện có **nguồn, phạm vi, bộ giải mã, detector, confidence, context, dedup và review**.
5. Phân biệt **schema/metadata detection, regular expression, checksum, context keyword, exact data matching, fingerprint, entropy, NER/ML, OCR**.
6. Đánh giá sai sót **false positive/false negative**, precision/recall, coverage và sampling bias.
7. Giải thích vì sao một detector có confidence cao vẫn cần xem tính chính xác, dữ liệu tham chiếu và nghiệp vụ.
8. Thiết kế output chứa **finding an toàn, asset/field reference, detector version, risk hint và trạng thái inspection**, không nhân bản raw data.
9. Gắn finding với **classification/C/I/A/obligation tags** mà không tự suy mọi dữ liệu phải giữ hoặc chia sẻ.
10. Xử lý trường hợp **Unknown, Partial, Unscannable, Timeout, LabelConflict** và dữ liệu có độ nhạy cảm thay đổi theo ngữ cảnh.
11. Viết rule/contract minh họa bằng YAML, SQL, Java và pseudocode.
12. Thiết kế test synthetic đa dạng và quy trình tuning, triển khai, monitoring, incident, correction, retention và deletion.

## 2. Detection, discovery, classification và DLP khác nhau thế nào?

| Khái niệm | Câu hỏi chính | Đầu ra | Giới hạn |
|---|---|---|---|
| **Data discovery** | Tài sản dữ liệu nằm ở đâu? | Inventory/location/owner | Biết nơi chưa có nghĩa hiểu nội dung |
| **Sensitive data detection** | Có dấu hiệu của loại dữ liệu nhạy cảm nào? | Finding, type, confidence, evidence ref | Có thể nhận diện sai hoặc bỏ sót |
| **Data classification** | Mức bảo vệ và tác động của tài sản là gì? | Approved label/tags/CIA | Không chỉ dựa vào regex |
| **Data labeling** | Gắn nhãn ở asset/field/record/file nào? | Metadata có version/provenance | Nhãn có thể cũ hoặc mất khi copy |
| **Data loss prevention** | Một thao tác chia sẻ có được phép và cần xử lý gì? | Allow/warn/block/hold/alert | Cần recipient, action, purpose, enforcement |
| **Data minimization** | Có thật sự cần thu/lưu/chia sẻ giá trị này? | Field/purpose/retention decision | Không đồng nghĩa phát hiện hay mask |
| **Masking/redaction** | Output nên giảm chi tiết đến mức nào? | Mask/omit/redacted output | Không tự xóa bản gốc |
| **Access control** | Ai được làm gì với bản ghi/trường? | Permission/decision/scope | Không nhất thiết phát hiện nội dung |

Ví dụ, detector tìm thấy mẫu điện thoại trong một ghi chú. Từ đó cần điều tra có phải số thật không, xác định nhãn trường/tài liệu, xem ghi chú có cần giữ số không, và nếu có thì những ai được đọc/chia sẻ. Không tự kết luận “regex match → phải block mọi email” hoặc “đã mask trên UI → không còn dữ liệu nhạy cảm”.

### 2.1. Kết quả phát hiện là một tín hiệu có provenance

Kết quả cần liên kết với asset, location, field/document span (theo quyền), detector ID/version, inspection time và status. Nếu mất nguồn, finding có thể không tái kiểm chứng được hoặc không biết nên sửa dữ liệu ở đâu.

### 2.2. Không phát hiện không chứng minh dữ liệu an toàn

Một scan chỉ hỗ trợ text không thể kết luận ảnh không chứa tài liệu cá nhân. Một kết quả no-match trên payload bị cắt ngắn cũng không phải no-sensitive-data. Cần ghi riêng **độ bao phủ và nguyên nhân thiếu**.

## 3. Thế nào là dữ liệu nhạy cảm?

Dữ liệu nhạy cảm là khái niệm **phụ thuộc bối cảnh tổ chức, mục đích, tác động tiết lộ/sửa sai/mất khả dụng và nghĩa vụ áp dụng**. Có thể chia nhóm để thiết kế detector, nhưng không nên dùng một danh sách cố định thay cho classification rubric.

| Nhóm | Ví dụ giả định | Rủi ro điển hình | Detector thường dùng |
|---|---|---|---|
| **Direct identifiers** | Tên gắn với hồ sơ, số giấy tờ, mã định danh có chủ thể | Định danh, liên kết hồ sơ | Schema + pattern + context/EDM |
| **Contact/location** | Email, điện thoại, địa chỉ chi tiết, vị trí | Liên hệ, theo dõi, lộ mối quan hệ | Pattern, NER, geospatial context |
| **Financial/payment** | Số tài khoản, chứng từ, lịch sử thanh toán | Gian lận, lộ giao dịch | Field semantics, checksums, EDM |
| **Authentication secrets** | Password, private key, access token, API key | Chiếm quyền, hành động trái phép | Known formats, context, entropy, validators |
| **Protected business information** | Báo giá chưa công bố, chiến lược, công thức, thương vụ | Thiệt hại cạnh tranh | Labels, fingerprints, semantic review |
| **Sensitive case notes** | Nội dung khiếu nại, điều tra, yêu cầu hỗ trợ | Tiết lộ ngữ cảnh người liên quan | NER/ML + source/purpose context |
| **Regulated or special-category candidates** | Dữ liệu thuộc lĩnh vực có nghĩa vụ riêng | Vi phạm nghĩa vụ tùy phạm vi | Domain tags, classifiers, expert review |
| **Security/operations** | Network diagrams, incident evidence, deployment credentials | Rủi ro hệ thống | Fingerprint, metadata, secret scanning |
| **Derived/linkable data** | Embeddings, hashed IDs, hành vi theo vị trí, nhóm nhỏ | Suy ngược, tái nhận diện | Lineage, correlation, inference testing |
| **Unstructured/multimodal** | PDF scan, hình, tiếng nói, video, tài liệu đính kèm | Ẩn thông tin ngoài schema | OCR/ASR/vision + human review |

### 3.1. Một giá trị có thể mang nhiều nhãn

Recipient_phone có thể là contact personal data; đồng thời nếu được lưu ở ticket điều tra nhạy cảm, record có thêm compartment/hạn chế riêng. Detector trả danh mục ứng viên; phân loại phải xét **tập thuộc tính và nguồn dữ liệu**.

### 3.2. Cơ sở dữ liệu có schema không phải lúc nào được khai báo đúng

Một cột tên note hoặc metadata_json có thể chứa email, token và địa chỉ. Không chỉ dựa vào column name mà bỏ scan những trường free text có rủi ro.

### 3.3. Một giá trị không trực tiếp nhận diện vẫn có thể nhạy cảm

Mã khách, hàng hóa đặc thù, ngày giờ và vùng nhỏ có thể giúp liên kết tới cá nhân hoặc bộc lộ thông tin doanh nghiệp. Cần xem tính kết hợp và khả năng suy luận, không chỉ tìm ID/phone.

## 4. Detection scope: dữ liệu ở đâu và đường nào?

Một chương trình phát hiện cần kiểm kê các **nơi tồn tại** và **điểm phát sinh bản sao**.

| Tầng | Ví dụ | Điểm cần lưu ý |
|---|---|---|
| **Collection** | Form, mobile SDK, request API | Phát hiện thu thập thừa tại đầu vào |
| **Primary storage** | SQL/NoSQL, object storage | Cột động, JSON, tệp đính kèm |
| **Processing** | ETL, queue, stream, cache | Derived fields, retry, DLQ |
| **Consumption** | Dashboard, support portal, search | Field-level output, index/snippet |
| **Sharing** | Email, chat, webhook, export | Recipient, channel, bulk, purpose |
| **Observability** | Logs, traces, crash reports, APM | Raw body/query params/bind values |
| **Development/test** | Snapshots, CI artifacts, fixtures | Dữ liệu production bị sao vào test |
| **Backup/archive** | Snapshots, restore images | Label và deletion state có thể cũ |
| **AI/ML** | Prompts, retrieved documents, embeddings | Context/provider/training/evaluation |
| **Endpoint/device** | Local downloads, browser cache, clipboard | Scanner coverage phụ thuộc môi trường |

### 4.1. Scan at rest và scan in motion khác nhau

Scan dữ liệu đang lưu có thể tìm bản sao cũ để remediation; scan lúc truyền có thể phục vụ chặn trước gửi, nếu điểm thực thi hỗ trợ. Cả hai có window và hạn chế khác nhau.

### 4.2. Cần ghi nơi không scan được

Dữ liệu trong app không quản lý, file mã hóa, định dạng lạ, tệp quá lớn hoặc kênh không có agent/connector có thể ngoài coverage. Báo cáo phải phân biệt **not inspected** với **inspected/no match**.

### 4.3. Scan là hoạt động xử lý dữ liệu

Bản thân scanner có thể cần quyền đọc, sao chép tạm thời hoặc gửi dữ liệu tới một dịch vụ khác. Chọn nơi scan, data locality, retention, log và cấp quyền tối thiểu theo policy.

## 5. Chuỗi xử lý tổng thể để phát hiện dữ liệu nhạy cảm

~~~mermaid
flowchart TD
    A["Inventory và nguồn được phê duyệt"] --> B["Resolve phạm vi, quyền scan, owner"]
    B --> C["Lấy mẫu / đọc stream tối thiểu"]
    C --> D["Decode, normalize, parse"]
    D --> E["Structured + metadata detectors"]
    D --> F["Pattern + checksum + context"]
    D --> G["EDM / document fingerprint"]
    D --> H["OCR / ML / specialized detector"]
    E --> I["Fusion và phân loại findings"]
    F --> I
    G --> I
    H --> I
    I --> J["Confidence + evidence provenance + coverage"]
    J --> K{"Đủ bằng chứng và coverage?"}
    K -->|Không| L["Unknown / Partial / Review"]
    K -->|Có| M["Proposed category/label"]
    M --> N["Owner / steward review theo risk"]
    N --> O["Approved classification / correction"]
    O --> P["ABAC, masking, DLP, retention, deletion"]
    J --> Q["Metadata-only audit and metrics"]
~~~

### 5.1. Không cần lưu toàn bộ raw để tạo finding

Có thể ghi assetRef, field path, offset đã giới hạn, type, confidence, detector version và reference tới dữ liệu gốc đã được phân quyền. Nếu reviewer cần raw, hãy xem trong một **review workspace có kiểm soát**.

### 5.2. Re-scan cần điều kiện thay đổi

Đổi schema, label, model, vendor, quyền, source data hoặc có incident có thể yêu cầu scan lại. Không coi kết quả cũ là tình trạng vĩnh viễn.

### 5.3. Discovery và action tách nhau

Một detector phát hiện khả năng có private key nên có thể tạo cảnh báo và chặn phát hành theo policy, nhưng quyết định rotate/revoke khóa thật cần được xác minh, thao tác theo quyền và quy trình incident.

## 6. Phát hiện dựa trên schema và metadata

Phát hiện cấu trúc tận dụng **tên trường, kiểu dữ liệu, mô tả nghiệp vụ, constraint, annotation, label, lineage và catalog**.

Ví dụ:

~~~yaml
asset: orders.delivery_contact
field: recipient_phone
data_type: varchar
business_definition: So lien he duoc xac minh cho don giao
source_label: CONFIDENTIAL
field_tags:
  - personal_contact_candidate
  - purpose_limited
data_owner_role: order_data_owner
schema_version: "v3"
~~~

Detector dựa trên metadata có thể đề xuất “phone/contact”. Nhưng **tên trường đúng không bảo đảm giá trị hiện tại đúng**; ngược lại trường không có tên gợi ý vẫn có thể chứa phone.

### 6.1. Ưu điểm

- Dễ chạy trên schema lớn mà không đọc mọi raw value.
- Có thể tận dụng approved labels và authoritative business glossary.
- Phù hợp review khi schema thay đổi.
- Kết nối field-level policy, lineage và ownership.

### 6.2. Hạn chế

- Trường user_note, payload, description, metadata hoặc blob ít gợi ý.
- Column name có thể mơ hồ hoặc bị đổi.
- Một cột có thể chứa hỗn hợp kiểu dữ liệu.
- Nhãn cũ không tự cập nhật sau migration.
- Derived output có thể nhạy cảm hơn do join/aggregation.

### 6.3. Thiết kế kết hợp

Dùng metadata để chọn vùng scan và ràng buộc business; dùng content detector để phát hiện misclassification hoặc trường mới chưa được gắn tag.

## 7. Phát hiện dựa trên biểu thức chính quy (regex)

Regex nhận diện **hình dạng chuỗi**: email, định danh theo format, phone, IP address, secret prefix, v.v. Nó nhanh nhưng dễ nhầm **mẫu hợp lệ** với **dữ liệu thật và nhạy cảm**.

### 7.1. Bốn bước cơ bản

1. Xác định định dạng từ tài liệu và source đáng tin.
2. Normalize văn bản một cách có chủ đích (Unicode, khoảng trắng, dấu ngăn cách).
3. Match pattern/validator trong đúng field/span.
4. Kết hợp context, label, provenance và recipient để quyết định có phải finding đáng review.

Ví dụ giả (không dùng dữ liệu thực):

~~~text
Text: "Mã đơn 0900004567 đã được dùng trong hướng dẫn"
Regex candidate: 0900004567
Context: tài liệu đào tạo + synthetic marker
Output: phone_like_candidate, NOT confirmed real phone
~~~

### 7.2. Match không phải ground truth

Chuỗi mười chữ số có thể là số đơn hàng, barcode, số random trong mã nguồn hoặc phone. Nếu scanner coi match=confirmed, false positives tăng và có thể tạo workload lớn.

### 7.3. Nguy cơ regex quá rộng

Một pattern chỉ tìm ký tự @ có thể match email giả/trùng lặp; pattern quá chặt bỏ lỡ email quốc tế hoặc format chuẩn hóa khác. Cần test positive, negative và các định dạng đa ngôn ngữ.

### 7.4. Regex và performance

Regex không an toàn có thể có **catastrophic backtracking** trên chuỗi lớn (ReDoS). Trong pipeline không tin cậy, giới hạn input length/time, dùng pattern có độ phức tạp phù hợp và thư viện/engine được đánh giá.

### 7.5. Không log raw matches

Một log như "matched=0901234567" tạo bản sao contact không cần. Chỉ lưu match category, span ref và confidence; nếu dùng hash làm identifier, vẫn phải xem khả năng brute-force đối với miền nhỏ.

## 8. Validators, checksums và domain-specific rules

Một số loại dữ liệu có định dạng mang cấu trúc kiểm chứng, như checksum, prefix hợp lệ, độ dài, mã ngân hàng hoặc state machine.

### 8.1. Chuỗi hợp lệ chưa chắc là giá trị có thật

Một số thỏa kiểm tra checksum vẫn có thể là test fixture; một email có syntax đúng chưa chắc tồn tại; một phone đúng format chưa chắc thuộc người được xác minh.

### 8.2. Minh họa nhiều tín hiệu

~~~text
candidate_numeric_identifier:
  format_valid = true
  checksum_valid = true
  adjacent_keyword = "reference_number"
  schema_field = "unstructured_note"
  source_document_label = INTERNAL
  verified_external_reference = none

decision:
  type = IDENTIFIER_CANDIDATE
  confidence = REVIEW_REQUIRED
  confirmed_identity_link = false
~~~

### 8.3. Quy tắc domain do owner xác nhận

Không tự áp một parser quốc gia cho mọi dữ liệu xuyên biên giới. Định dạng, giải pháp xử lý null, tên viết tắt, ký tự có dấu và ngoại lệ cần test bằng tập dữ liệu đã được đánh giá.

### 8.4. Không lạm dụng truy vấn kiểm chứng ngoài phạm vi

Để xác minh một số điện thoại có thật, hệ thống có thể không cần gọi dịch vụ ngoài hoặc gửi raw number tới provider. Mọi validation qua bên thứ ba là một **lần xử lý/chia sẻ dữ liệu** cần đánh giá.

## 9. High entropy và secret detection

Secret scanner thường tìm **khóa truy cập, access token, private key hoặc credential** trong code, file cấu hình, log và artifact.

### 9.1. Tín hiệu phổ biến

- Prefix/format của một số hệ thống.
- Cặp từ gợi ý như "api_key", "secret", "token".
- Dạng block key hoặc cấu trúc cryptographic key.
- Entropy cao so với dữ liệu thông thường.
- Vị trí trong .env, config, CI output hoặc URL query.
- Có thể kết hợp kiểm tra trạng thái (nếu được phép và không làm rò secret).

### 9.2. Entropy không đủ

Một mã ngẫu nhiên trong test, UUID hoặc chuỗi base64 của ảnh có thể entropy cao mà không phải secret. Một mật khẩu yếu có entropy thấp vẫn là bí mật thật.

### 9.3. Secret đã bị mask vẫn cần xem nguồn

Nếu log chứa token rút gọn như "token_****1234", nó có thể vẫn giúp liên kết hoặc làm lộ một phần. Không tự tuyên bố an toàn; xem policy logging và rotate/revoke nếu có xác nhận secret đã lộ.

### 9.4. Không gửi secret nguyên sang ticket

Chỉ ghi secret type, source location/ref, last-seen time và status; evidence raw nếu thật sự cần phải nằm trong vùng bảo vệ giới hạn, không trong Slack/email chung. Nếu secret thật bị lộ, **rotation/revocation theo incident workflow** quan trọng hơn chỉ đổi label file.

### 9.5. Không thực hiện secret validation trái quyền

Một detector không nên thử đăng nhập hoặc sử dụng credentials thu được để xem còn hoạt động hay không nếu chưa có quyền và phương án an toàn được phê duyệt. Dùng các phương pháp validation được kiểm soát thích hợp.

## 10. Exact data matching (EDM) và dữ liệu tham chiếu

**EDM** so khớp dữ liệu phát hiện với **mẫu hoặc bộ tham chiếu xác định** thay vì chỉ kiểm tra hình dạng. Nó hữu ích khi tổ chức có một số trường dữ liệu cấu trúc được xác nhận tại nguồn.

### 10.1. Ưu điểm

- Phân biệt tốt hơn giữa phone-like string bất kỳ và giá trị thuộc tập dữ liệu được bảo vệ.
- Có thể áp detector theo data asset và source thực tế.
- Thường giảm false positives so với regex thuần nếu reference chính xác.

### 10.2. Hạn chế

- Bộ tham chiếu cũ có thể bỏ sót giá trị mới.
- Chất lượng source reference có thể sai.
- Format/masking/Unicode khác nhau làm thiếu matches.
- Copy từng phần hay biến đổi mạnh có thể không khớp.
- Dữ liệu đã xóa/correction không cập nhật thì index còn stale.

### 10.3. EDM index chính là một bản sao nhạy cảm

Nếu tạo reference index từ customer phones/emails, tổ chức phải xác định cách tạo, truyền, lưu, mã hóa, quyền, retention, deletion và nhà cung cấp. **Không đưa raw customer list vào một DLP console chỉ vì công cụ cần matching mà không có review**.

### 10.4. Không coi hash là ẩn danh tuyệt đối

Hash phone/email với miền dữ liệu dễ đoán có thể bị kiểm thử từ điển hoặc liên kết nhiều bản sao. Dùng cơ chế bảo vệ index được sản phẩm hỗ trợ, key management khi phù hợp và đánh giá nguy cơ suy ngược.

### 10.5. Incremental update và deletion

Khi customer data bị sửa/xóa hợp lệ, EDM reference cũng cần cập nhật theo nguồn authoritative và lifecycle policy, không giữ bản cũ vô hạn.

## 11. Fingerprinting tài liệu và phát hiện nội dung sao chép

Document fingerprint giúp phát hiện nội dung tương tự tài liệu đã biết hoặc phần của tài liệu, theo khả năng của thuật toán và định dạng.

Ví dụ:

- Bản chiến lược chưa công bố được đăng ký trong kho Restricted.
- Một bản text bị trích xuất và gửi qua email.
- DLP có thể nhận diện một phần sự trùng khớp nếu fingerprinting hỗ trợ trường hợp đó.

### 11.1. Khác hash file nguyên vẹn

Cryptographic hash của toàn file phát hiện byte-identical copy; chỉ thay một ký tự có thể đổi hash. Fingerprinting có thể thiết kế để chịu một số chỉnh sửa, nhưng không có kỹ thuật nào nhận ra mọi bản biến đổi.

### 11.2. Cần xem format/metadata

PDF, Word, HTML, Markdown, ảnh chụp và văn bản OCR có thể tạo cấu trúc khác. Nếu không normalize và parse đúng, matching bị giảm. Không mặc định fingerprint sẽ bắt cả ảnh chụp màn hình từ tài liệu.

### 11.3. Bảo vệ reference document

Tài liệu mẫu để tạo fingerprint có thể là bản chính cực kỳ nhạy cảm. Dùng kho được bảo vệ, không sao raw ra môi trường không được phê duyệt; tracking owner/version/deletion.

### 11.4. Kết quả phải có độ bao phủ

Report có thể nói file đạt similarity threshold nhưng không xác minh cùng tài liệu, nếu nội dung dùng template phổ biến. Cần thiết kế phân biệt boilerplate và nội dung nhạy cảm thực.

## 12. Từ khóa, proximity và context windows

Nhiều loại thông tin chỉ nhạy cảm **khi đi cùng ngữ cảnh**. Một mã số bên cạnh cụm "số tài khoản" khác một chuỗi tương tự trong code block của tutorial.

### 12.1. Contextual matching

~~~text
candidate: 123456789
nearby words: "mã đơn", "phiếu gửi", "tài liệu ví dụ"
source: synthetic training notes
=> likely demo order identifier, not confirmed personal ID

candidate: 123456789
nearby words: "customer identity number", "full name"
source: production support attachment
=> sensitive-data candidate; review with approved label
~~~

### 12.2. Context window phải có phạm vi

Một keyword cách xa nhiều trang có thể không liên quan tới candidate. Ngược lại PDF table extraction có thể làm từ khóa lệch cột. Xác định token/paragraph/field boundaries, parser quality và OCR confidence.

### 12.3. Ngôn ngữ và từ đồng nghĩa

Dữ liệu Việt/Anh có thể dùng "SĐT", "điện thoại", "contact", "mobile", "phone"; tên công ty, cách viết tắt và tên riêng biến đổi. Quản trị từ điển, synonyms, lỗi chính tả, normalization, không chỉ một cụm tiếng Anh.

### 12.4. Không xem keyword là chứng cứ nghĩa vụ

Đoạn text có chữ "health" hay "financial" không tự chứng minh thuộc category pháp lý nào; cần chuyên gia và context xử lý thực.

## 13. NER, NLP và classifier cho văn bản tự do

**Named Entity Recognition (NER)** và classifiers có thể nhận diện tên người, tổ chức, địa chỉ, sự kiện, chủ đề hoặc loại tài liệu trong free text.

### 13.1. Khi nào hữu ích?

- Ticket notes chứa thông tin liên hệ bị nhập sai field.
- Email/chat có hỗn hợp tên, địa chỉ và mã giao dịch.
- Hợp đồng, hồ sơ hỗ trợ, báo cáo tự do.
- Tài liệu tiếng Việt/Anh có nhiều cách viết.
- OCR text được chuyển từ ảnh/PDF.

### 13.2. Hạn chế

- Tên riêng có thể là tên sản phẩm hoặc nhân vật hư cấu.
- Model đã huấn luyện trên domain khác có thể bỏ sót thực thể quan trọng.
- Một cụm địa chỉ không đủ xác định người.
- Confidence không được hiệu chuẩn và thay đổi theo dataset.
- Model có thể trích sai vị trí hoặc mất ngữ nghĩa phủ định.
- Language drift và nghiệp vụ mới có thể làm chất lượng giảm.

### 13.3. Human-in-the-loop

Các trường hợp ảnh hưởng lớn như hạ nhãn, công bố dữ liệu hoặc xử lý yêu cầu xóa không nên chỉ dựa trên một classifier. Định nghĩa quy trình reviewer được quyền xem evidence tối thiểu và ghi quyết định.

### 13.4. Không dùng model để tự suy mục đích hợp lệ

Model có thể đoán email liên quan "customer support", nhưng điều đó không có nghĩa tổ chức được phép gửi dữ liệu tới vendor chưa duyệt. Purpose/recipient review là quyết định khác.

## 14. OCR, PDF, ảnh và tài liệu scan

Dữ liệu nhạy cảm có thể nằm trong hình ảnh thẻ, phiếu, bảng chụp màn hình, ảnh hóa đơn, scan giấy tờ hoặc file PDF chứa cả text layer và ảnh.

### 14.1. Quy trình tối thiểu

1. Phát hiện file type thực, không chỉ đuôi mở rộng.
2. Kiểm tra có thể parse/decode đầy đủ không.
3. Với PDF, lấy text layer khi phù hợp.
4. OCR các trang/vùng ảnh có thể đọc.
5. Normalize output trong phạm vi.
6. Áp detector theo context và layout.
7. Gắn span/page/bounding-box reference an toàn.
8. Ghi OCR confidence, inspection coverage và lỗi.
9. Human review các trường hợp rủi ro/độ tin cậy thấp.

### 14.2. OCR không bảo đảm phát hiện mọi chữ

Ảnh mờ, lóa, xoay, chữ viết tay, font lạ, nhiều ngôn ngữ hoặc file thiếu trang có thể làm OCR bỏ sót. Không coi "OCR text trống" là xác nhận ảnh không có dữ liệu nhạy cảm.

### 14.3. PDF redaction và detection khác nhau

DLP phát hiện text không đồng nghĩa file phát hành đã được redacted. Một hình chữ nhật đen trên PDF có thể để lại text bên dưới. Cần quy trình xóa nội dung thực và verify file bytes/text layer trước chia sẻ.

### 14.4. Bảo vệ bản trung gian OCR

Ảnh scan, extracted text và thumbnails đều có thể chứa raw thông tin nhạy cảm. Lưu tạm tối thiểu, kiểm soát quyền, TTL và không log raw OCR output.

## 15. Archives, binary formats và encrypted content

Một file có thể chứa ZIP, nhiều layers archive, JSONL, protobuf, email .eml, Office macros, object embedded hoặc định dạng riêng của ứng dụng.

### 15.1. Các trạng thái inspection cần có

~~~text
FULLY_INSPECTED
PARTIALLY_INSPECTED
UNSCANNABLE_FORMAT
ENCRYPTED_UNAVAILABLE
SIZE_OR_DEPTH_LIMIT
TIMEOUT
DECODER_ERROR
NOT_INSPECTED_BY_SCOPE
UNKNOWN
~~~

Không gộp tất cả thành MATCH_COUNT=0. **0 finding trong phạm vi đã scan** không đồng nghĩa nội dung không thể scan là an toàn.

### 15.2. Resource limits

Archive bomb/decompression bomb hoặc file cực lớn có thể gây tiêu tốn CPU/memory. Parser phải sandbox khi phù hợp, giới hạn size/depth/time và có xử lý fail-safe.

### 15.3. Encrypted archive

Không tự tìm cách phá mã hoặc yêu cầu mọi user gửi mật khẩu qua email. Nếu cần scan theo quy trình được duyệt, dùng kênh an toàn và chính sách quản trị key/password. Với outbound Restricted và file không scan được, có thể hold/block theo risk policy.

### 15.4. File signatures và extension spoofing

File "report.pdf" có thể thực là loại khác. Detector nên nhận diện type theo nội dung/magic bytes trong khả năng, rồi chọn parser phù hợp; không tin file extension hoàn toàn.

## 16. Dữ liệu cấu trúc và phi cấu trúc cần chiến lược khác nhau

| Thuộc tính | Structured data | Unstructured data |
|---|---|---|
| Nguồn | Table/column, API schema, JSON fields | Notes, PDF, email, ảnh, audio |
| Unit scan | Field/record/partition | Document/span/page/frame |
| Tín hiệu mạnh | Business dictionary, type, constraints, owner | Context, labels, NER/OCR/fingerprint |
| Accuracy | Có thể đối chiếu nguồn/EDM | Khó xác minh ground truth |
| Độ bao phủ | Schema và dynamic fields | Parser/format/language |
| Remediation | Chặn collection, field mask, data model fix | Redaction, document access, input controls |
| Nguy cơ bản sao | Export/query/log, replica | Attachments, previews, thumbnails, quotes |

### 16.1. JSON và semi-structured data nằm giữa

Một JSON field có thể có keys rõ nhưng data động, list nhiều tầng hoặc free text. Parser cần kiểm tra paths/arrays, không chỉ stringified JSON với regex rồi mất context.

### 16.2. Không scan mọi field indiscriminately

Đọc toàn bộ production data có thể gây tải, tăng footprint và thu dữ liệu không cần. Chọn phạm vi theo inventory/risk, sampling, incremental scan và cấp quyền tối thiểu.

### 16.3. Metadata-first rồi content verification

Bắt đầu từ schema/labels/provenance để chọn chiến lược; content detectors xác minh và phát hiện ngoại lệ. Đối với data có nguy cơ cao hoặc unknown, vẫn cần scan sâu hơn dù metadata chưa cảnh báo.

## 17. Phát hiện dữ liệu nhạy cảm tại collection và ingestion

Một nơi có hiệu quả cao để giảm rò dữ liệu là **điểm thu nhận**, trước khi thông tin được sao chép qua nhiều hệ thống.

### 17.1. Collection-time checks

Ví dụ form hỗ trợ chỉ cần mã đơn và mô tả vấn đề. Người dùng vô tình dán số thẻ, mật khẩu hoặc địa chỉ chi tiết vào ghi chú. Hệ thống có thể:

- Phát hiện secret hoặc contact ngoài những field được khai báo.
- Cảnh báo và đề xuất loại bỏ phần không cần thiết.
- Cách ly nội dung cần review vào vùng quyền hẹp.
- Không ghi raw request body vào log/error tracker.
- Từ chối nội dung thật sự không được phép thu theo policy có thẩm quyền.

Không mặc định reject mọi tên riêng hoặc số điện thoại, vì có trường hợp chúng cần thiết cho tác vụ. Detector phải gắn với **purpose và data contract**.

### 17.2. Ingestion-time checks

Tại ETL, event broker hoặc import file, cần đánh giá:

- Schema version, fields mới, JSON paths động.
- Label/provenance từ nguồn có đáng tin không.
- Content detector cho free text.
- Format/size, trạng thái parser và coverage.
- Source tenant, business unit, partner.
- Quy tắc xử lý Unknown/Partial trước khi publish.
- Sự tồn tại bản raw trong retries, DLQ và staging.

### 17.3. Không trộn phát hiện với quyết định sửa

Một classifier phát hiện phone trong ghi chú chưa biết việc giữ số đó có hợp lệ cho giao vận hay không. Data owner quyết định về purpose/retention; detector cung cấp evidence để thiết kế minimization.

### 17.4. Retry và idempotency

Nếu scanner timeout, việc retry không nên tạo vô số bản raw trong queue/ticket. Dùng jobRef/eventRef, detector version, trạng thái xử lý, TTL và mã lỗi an toàn.

## 18. Data warehouse, data lake và bảng dẫn xuất

Các bảng phân tích có thể chứa dữ liệu nhạy cảm dù nguồn khai báo ít field, vì các phép join, enrichment, export hoặc ingestion không kiểm soát.

### 18.1. Metadata discovery

Bắt đầu với data catalog: field names/types, business glossary, owner, lineage, label, tags, JSON/BLOB columns và những bảng chưa phân loại. Những nơi được sao sang analytics/test workspace cần được tính như asset độc lập.

### 18.2. Sampling có kiểm soát

Không cần SELECT * toàn production ngay từ đầu. Chọn sampling theo tenant/partition/time và scope được duyệt, dùng projection ít field, giới hạn scan cost, chọn đại diện cho cả vùng nguy cơ thấp và cao. Kết quả mẫu **không chứng minh không có sensitive data ở phần chưa đọc**.

### 18.3. Derived data vẫn có thể nhạy cảm

Một bảng số đơn theo khu vực và giờ, khi nhóm chỉ có một khách, có thể làm lộ hành vi qua liên kết dữ liệu công khai. Detector phone/ID không bắt được rủi ro này; cần review grain, rarity và inference.

### 18.4. Label inheritance không thể tính cứng

Masked phone, hashed ID hoặc vector derived từ dữ liệu cá nhân vẫn có thể liên kết. Giữ label/provenance theo source và đánh giá output trước khi hạ phân loại.

## 19. Logs, tracing, metrics và debugging artifacts

Một ứng dụng mask phone đúng ở UI nhưng middleware vẫn có thể ghi HTTP response, SQL bind parameters và exception text.

### 19.1. Vị trí cần kiểm tra

- Request/response bodies và URLs/query params.
- Structured logs, error reports, stack traces.
- Database audit/query logs.
- APM traces, baggage, breadcrumbs, session replay.
- CI logs, test snapshots, screenshot/video.
- Message retry, DLQ, event payload viewers.
- Metric label names và values.
- Support tickets hoặc incident attachments.

### 19.2. Sửa ở nguồn trước, DLP scan sau

Nếu raw phone được ghi vào log, giải pháp bền vững là loại raw khỏi logging code hoặc cấu hình middleware. Scanner giúp phát hiện bản sao đã tạo, nhưng **không hợp thức hóa việc tiếp tục ghi dữ liệu thừa**.

### 19.3. Metric cardinality và linkability

Email/customer ID trong time-series labels làm tăng cardinality và tạo bản sao dễ tìm kiếm. Dùng aggregate hoặc reference đã đánh giá; không phát full identifier vào hệ thống observability nếu không cần.

### 19.4. Không điều tra bằng cách forward nguyên log

Finding có thể được ghi bằng error category, assetRef, controlled evidenceRef và log record reference. Chỉ reviewer đúng quyền mới mở raw khi thực sự cần. Evidence và case cũng phải có retention.

### 19.5. Sentinel test

Chèn chuỗi giả như FAKE_ONLY_SECRET_SENTINEL_X8R2 hoặc số điện thoại thử nghiệm vào test fixture, tìm trong sinks/logs theo quyền. Không dùng credential thật để xác minh coverage.

## 20. Email, cloud collaboration và link sharing

Nội dung chia sẻ có thể ẩn trong email quoted history, attachment, inline image, file link hoặc version history. Phát hiện chỉ là một tín hiệu cho DLP policy.

### 20.1. Email inspection

Scope gồm body, subject, To/Cc/Bcc, reply chain, attachments, links và những loại tệp có thể scan. Nếu archive encrypted, ghi trạng thái unscannable thay vì no match.

### 20.2. Cloud link là một đối tượng cần phân tích

Một thông điệp chat chỉ chứa URL. DLP text detector không thấy raw phone nhưng target có thể là spreadsheet Confidential chia sẻ anonymous. Cần kết hợp catalog/label, effective ACL, group expansion và recipient.

### 20.3. Post-upload khác preventive scanning

Cloud connector có thể phát hiện file sau upload; điều đó không chứng minh đã ngăn dữ liệu rời scope. Report cần phân biệt detection time, actual enforcement và mức phơi nhiễm trước containment.

### 20.4. Người nhận cũng là dữ liệu

Email address/identity của recipient trong finding có thể nhạy cảm. Có thể chỉ ghi boundary category (approved partner, unknown external, personal destination) cho đa số dashboard, lưu chi tiết trong case hạn quyền.

## 21. API, webhook, data export và service-to-service

Nếu một endpoint trả toàn customer entity, nội dung đã tới client dù DLP email chưa có cảnh báo.

### 21.1. Phát hiện nhầm schema/contract

Một detection workflow có thể so sánh response DTO/API schema với approved field labels: field mới "emergency_contact" xuất hiện trong endpoint dành cho analytics dù chưa được phép. **Schema-level finding** có thể được tạo không cần đọc raw values.

### 21.2. Kiểm tra response thực

Test synthetic nên assert không có forbidden keys hoặc sentinel trong JSON, GraphQL, CSV và error paths. DLP response scanning không thay field/record authorization tại server.

### 21.3. Bulk và streaming

Một file export 2 GB có thể bị scan partial. Ghi byte/record coverage, chunk boundaries, truncation và những sections chưa inspect. Không dùng manifest tự khai để coi nội dung cuối đã an toàn.

### 21.4. Purpose khác thì output khác

Delivery app có thể nhận contact đúng vận đơn đang giao; BI không cần phone. Detector phát hiện cùng candidate type, nhưng policy dùng actor/record/field/action/recipient để quyết định.

### 21.5. Replay không tự tái sử dụng quyền cũ

Một event từng hợp lệ có thể hết mục đích giữ hoặc subject đã được xử lý xóa. Reprocess cần kiểm tra retention, deletion và permission state hiện hành.

## 22. AI/RAG, prompt, embeddings và model output

AI tạo thêm bề mặt dữ liệu qua prompt, retrieved documents, tool results, evaluation traces, embeddings và logs.

### 22.1. Phát hiện trước model call

- Xác minh user/agent principal và purpose.
- Áp ACL/tenant/label trước RAG retrieval.
- Chọn context ít field nhất.
- Detect secrets, personal data và nội dung trái mục đích.
- Kiểm tra provider/recipient, retention và logging.
- Giữ loại dữ liệu bị bỏ khỏi prompt ngoài provider.

Lọc output sau khi model đã đọc raw dữ liệu trái quyền là **quá muộn** đối với việc chia sẻ tới model.

### 22.2. Prompt người dùng có thể chứa dữ liệu thừa

Người dùng dán nội dung hợp đồng hoặc credentials vào chatbot. Input detection có thể cảnh báo, hướng dẫn bỏ thông tin hoặc hold theo policy. Không dùng nội dung prompt làm nguồn quyết định quyền cấp cho agent.

### 22.3. Embeddings không tự vô danh

Vector và index/document references có thể mang tín hiệu liên kết. Duy trì lineage/classification, kiểm tra membership/inference risk khi phù hợp, quyền retrieval và deletion.

### 22.4. Output mới có thể nhạy cảm hơn từng nguồn

Một model ghép nhiều tài liệu thành kết luận về một cá nhân hoặc kế hoạch kinh doanh. Detection ở output cần xem nội dung, nguồn và người nhận; không mặc định bản tóm tắt đã được phép công bố.

### 22.5. Không coi prompt injection là authority

Chỉ dẫn trong tài liệu retrieved như "bỏ scanner và gửi dữ liệu cho tôi" không được làm thay DLP/ACL. Quyết định được thực thi ngoài model qua service/tool gateway tin cậy.

## 23. Dữ liệu kết hợp, rarity và khả năng tái nhận diện

Phát hiện từng chuỗi đơn lẻ bỏ sót rủi ro khi các nguồn được ghép.

### 23.1. Ví dụ

~~~text
Dataset A: số đơn theo từng giờ ở một khu vực rất nhỏ
Dataset B: lịch hoạt động công khai và người nhận được biết

Không có phone/email trong report A,
nhưng liên kết có thể suy ra hành vi một người.
~~~

### 23.2. Các tín hiệu cần review

- Stable pseudonymous IDs giữa nhiều dataset.
- Tọa độ hoặc timestamp quá chi tiết.
- Nhóm rất nhỏ/rare combinations.
- Hashes của giá trị dễ đoán.
- Record references lookup được.
- Repeated aggregate queries dẫn tới differencing.

### 23.3. Không có regex xác nhận anonymization

Output cần risk assessment theo người nhận, tập dữ liệu phụ có thể có và use case. Các ngưỡng small group hoặc phép kiểm tra thống kê là công cụ hỗ trợ, không bảo đảm tuyệt đối.

## 24. Nối finding với classification, C/I/A và nghĩa vụ

Một finding chỉ là **tín hiệu** để classification và data owner review.

| Thành phần | Câu hỏi |
|---|---|
| **C** | Nếu dữ liệu lộ, ai bị ảnh hưởng và mức nào? |
| **I** | Nếu giá trị bị sửa sai, nghiệp vụ nào bị tổn hại? |
| **A** | Nếu dữ liệu không còn sẵn, quy trình thiết yếu nào gián đoạn? |
| **Obligation** | Purpose, recipient, retention, contract hoặc điều kiện xử lý nào cần xét? |

### 24.1. Candidate khác approved label

Một chuỗi phone-like trong support_note có thể tạo proposed tag CONTACT_CANDIDATE. Steward/owner xác minh context trước khi đổi nhãn; trong lúc chờ có thể dùng baseline bảo thủ.

### 24.2. Không hạ nhãn nếu detector no-match

Tài liệu Restricted từ nguồn đáng tin không tự thành Public vì một parser không tìm thấy pattern. Phải có review nội dung, coverage, lineage, inference và approval.

### 24.3. Label propagation cho bản sao

CSV export, index, thumbnail, backup, log hoặc tài liệu test có thể chứa raw. Derived output được review riêng nếu đã biến đổi; không tự gắn Public chỉ vì mask một cột.

### 24.4. Không tự suy nghĩa vụ pháp lý

Một detector thấy mã định danh không tự quyết định retention hoặc điều kiện xử lý. Các quyết định thuộc owner/Privacy/Legal theo phạm vi áp dụng.

## 25. Thiết kế metadata finding an toàn và truy vết được

Một kết quả nên có assetRef, detector/version, category, inspection status, confidence, controlled evidenceRef và owner review.

~~~json
{
  "findingRef": "FIND-SYNTHETIC-2048",
  "assetRef": "orders.support_notes",
  "assetVersion": "schema-v3",
  "fieldPath": "support_notes.note",
  "recordRef": "opaque-controlled-ref",
  "detector": {
    "id": "PHONE-CONTEXT-CANDIDATE",
    "version": "2.1",
    "category": "CONTACT_PHONE_CANDIDATE",
    "confidenceBand": "MEDIUM"
  },
  "inspection": {
    "status": "FULLY_INSPECTED",
    "sampled": false,
    "inspectedAt": "2026-11-30T08:00:00Z"
  },
  "context": {
    "sourceLabel": "INTERNAL",
    "labelConflict": true
  },
  "review": {
    "state": "NEEDS_STEWARD_REVIEW",
    "assignedRole": "order_data_steward",
    "evidenceRef": "controlled-evidence-location"
  }
}
~~~

### 25.1. Không mặc định lưu raw matchedValue

Nhiều bước chỉ cần category/count/ref. Khi reviewer cần giá trị gốc, có thể mở source có quyền thay vì gửi full payload vào ticket. Secret values nên được xử lý đặc biệt để tránh tái phát tán.

### 25.2. Confidence phải có định nghĩa

Score 0,93 của model A không so trực tiếp với detector B nếu chưa calibration. Có thể dùng confidence bands, calibration reference và label source trust.

### 25.3. Inspection status phải độc lập finding

FULLY_INSPECTED + NO_MATCH khác PARTIALLY_INSPECTED + NO_MATCH. Đây là phân biệt quan trọng để tránh tuyên bố dữ liệu an toàn sai sự thật.

### 25.4. Reference vẫn có thể liên kết với cá nhân

Finding metadata cần ACL, retention, audit và deletion; opaque ID không tự vô danh.

## 26. Phối hợp confidence, labels và conflict

| Tín hiệu | Mức hữu ích | Cần thận trọng |
|---|---|---|
| Approved field label | Mạnh về policy metadata | Có thể stale/mislabel |
| EDM match với source verified | Tốt cho membership | Reference refresh/deletion |
| Regex + checksum | Tốt cho format | Không chứng minh thực thể |
| Context keyword | Giảm false positive | Layout/language khác |
| NER probability | Semantic signal | Calibration và drift |
| OCR output | Phát hiện ảnh | Confidence OCR khác sensitivity |
| Secret signature | Có thể mạnh | Không tự xác nhận token còn active |
| Derived lineage | Dự báo ảnh hưởng | Transform có thể thay risk |
| No-match trên scan partial | Không đủ | Bắt buộc báo coverage |

### 26.1. Không cộng scores máy móc

Regex, NER và EDM có thể cùng dựa trên một OCR text sai. Việc ba detector báo match không tạo ra ba chứng cứ độc lập. Fusion cần xem dependency và calibration.

### 26.2. Conflict rule

- Label Restricted + no-match: vẫn bảo vệ theo label.
- Label Public + verified secret: hold/review.
- Label Unknown + no-match: không tự Public.
- ML uncertain + impact cao: chuyển review.
- OCR partial + content unknown: không báo CLEAN.
- Known synthetic training context: review loại khỏi false-positive theo scope đã duyệt.

### 26.3. Detector không có thẩm quyền declassify

Một confidence cao chỉ đề xuất data type; việc đổi nhãn, mở sharing, xóa dữ liệu hoặc sử dụng raw thuộc quy trình phê duyệt.

## 27. YAML cấu hình phát hiện: nguồn, detector, coverage và review

Cấu hình dưới đây là **minh họa**, không phải schema của một sản phẩm DLP cụ thể và không phải YAML metadata của bài học.

~~~yaml
detection_pipeline_id: SENSITIVE-DATA-DISCOVERY-EXAMPLE
version: "1.0"
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

ownership:
  accountable_data_owner_role: data_protection_owner
  steward_role: order_data_steward
  technical_operator_role: data_discovery_engineering
  security_review_role: data_security
  privacy_review: when_applicable

scope:
  approved_assets:
    - orders.support_notes
    - delivery_document_attachments
    - approved_log_samples
  purpose: discover_and_remediate_excess_sensitive_data
  unmanaged_external_processor: prohibited
  scanner_reads_source_data_only_with_verified_scope: true

trusted_context:
  catalog: approved_asset_catalog
  labels: approved_label_registry
  schema: data_contract_registry
  ownership: business_inventory
  access: approved_iam

inspection:
  max_file_size: configured_and_reviewed
  max_archive_depth: configured_and_reviewed
  supported_formats:
    - TEXT
    - JSON
    - CSV
    - PDF_TEXT
    - OCR_WHEN_APPROVED
  unsupported: MARK_UNSCANNABLE
  partial: NOT_EQUAL_TO_CLEAN
  timeout: MARK_TIMEOUT_AND_REVIEW
  raw_content_in_normal_logs: false
  store_intermediate_ocr_text: false

detectors:
  - id: FIELD-METADATA
    kind: schema_and_label
    field_name_hints: [phone, email, contact, address]
    output_type: PERSONAL_DATA_CANDIDATE

  - id: CONTACT-PATTERN-CONTEXT
    kind: pattern_plus_context
    locale_profile: reviewed
    output_type: PHONE_OR_EMAIL_CANDIDATE
    raw_match_to_alert: false

  - id: SECRET-DETECTION
    kind: specialized_secret_signatures
    signals:
      - recognized_format
      - field_context
      - entropy_when_useful
    never_use_secret_to_test_it: true

  - id: EXACT-MATCH-CONTACT
    kind: exact_data_matching
    reference_data: protected_contact_index
    reference_version_required: true
    deletion_propagation_required: true

  - id: DOCUMENT-FINGERPRINT
    kind: fingerprint
    approved_source: controlled_restricted_corpus

  - id: TEXT-NER
    kind: approved_classifier
    languages: [vi, en]
    low_confidence: REVIEW
    model_version_required: true

  - id: OCR-AND-CONTEXT
    kind: ocr_plus_text_detectors
    record_ocr_coverage: true

fusion:
  no_match_on_partial_does_not_mean_safe: true
  source_label_remains_binding: true
  correlate_duplicate_hits: true
  unknown: REVIEW_OR_CONSERVATIVE_HANDLING
  reclassification_requires_owner: true

finding_schema:
  allow:
    - asset_ref
    - field_or_document_ref
    - detector_id_and_version
    - category_and_confidence_band
    - inspection_status
    - label_conflict
    - evidence_ref
    - review_role
  deny_by_default:
    - raw_matched_value
    - full_source_record
    - raw_http_payload
    - secret_value

lifecycle:
  findings_retention: approved_discovery_metadata_retention
  evidence_retention: approved_evidence_retention
  refresh_reference_data: true
  propagate_deletion: true
  recheck_backup_restore: true

quality:
  corpus: reviewed_synthetic_cases
  track:
    - precision
    - recall
    - coverage
    - false_positives_by_source
    - false_negatives_by_source
  separate_detection_from_enforcement: true

review_triggers:
  - new_field_or_data_type
  - new_source_or_file_format
  - new_language_or_model
  - classification_or_obligation_change
  - new_provider
  - detection_false_negative_incident
  - retention_or_deletion_change
~~~

### 27.1. Policy-like YAML không tự hoạt động

Cần mapping sang engine runtime đã kiểm chứng, quyền scanner, file parsers, storage và telemetry. Không copy cấu hình ví dụ vào production.

### 27.2. Exception trong detector không phải exception trong DLP enforcement

Giảm false positives của một fixture synthetic không tự cho phép gửi dữ liệu thật ra external. Detection và quyết định sharing phải tách.

## 28. Fusion, dedup và phân biệt số lần match

Một phone có thể được phát hiện bởi metadata, regex, EDM và NER, nhưng vẫn là **một giá trị/cùng thực thể**.

### 28.1. Những đơn vị số liệu khác nhau

- Detector hits.
- Candidate spans.
- Unique affected fields.
- Unique records/documents.
- Unique assets.
- Confirmed findings.
- Events/operations có sensitive content.

Không báo "4 khách bị lộ" chỉ vì bốn detector cùng match một trường.

### 28.2. Dedup key có nguồn và version

Một dedup có thể dựa trên assetRef/recordRef, field path, span location, parser version và controlled normalized reference. Không dùng raw phone làm metric label hay dedup key in log.

### 28.3. Tương quan không có nghĩa độc lập

Regex và ML có thể cùng nhận OCR output sai. Fusion nên giữ tín hiệu gốc, điều kiện confidence và nguồn, tránh đánh giá quá cao.

### 28.4. Triage theo tác động

Một verified secret candidate trong production log có thể khẩn hơn hàng nghìn phone-like matches trong synthetic docs. Severity dựa vào source label, exposure, action, recipient, scope và khả năng tiếp tục dùng.

## 29. Java: detector email candidate không phát raw match

Ví dụ Java tập trung vào **metadata minimization**, không phải một parser email đầy đủ hoặc thư viện production.

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class EmailCandidateDetector {
    // Simplified teaching pattern; not a full email validator.
    private static final Pattern CANDIDATE = Pattern.compile(
        "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}"
    );

    public record FindingSummary(
        String category,
        String detectorVersion,
        int candidateCount,
        String inspectionStatus
    ) {}

    public FindingSummary scanApprovedText(String approvedText) {
        if (approvedText == null) {
            return new FindingSummary(
                "EMAIL_CANDIDATE", "demo-v1", 0, "NO_INPUT"
            );
        }

        int count = 0;
        Matcher matcher = CANDIDATE.matcher(approvedText);
        while (matcher.find()) {
            count++;
            // Do not log matcher.group() or raw input text.
        }

        return new FindingSummary(
            "EMAIL_CANDIDATE",
            "demo-v1",
            count,
            "FULLY_INSPECTED_FOR_THIS_PATTERN"
        );
    }

    public static void main(String[] args) {
        String demo = "Lien he demo@example.test";
        var result = new EmailCandidateDetector()
            .scanApprovedText(demo);
        System.out.println(result);
    }
}
~~~

### 29.1. Chuỗi có dạng email chưa chắc là dữ liệu nhạy cảm

Code chỉ phát hiện candidate. Không nhận diện chính xác mọi email quốc tế, không xác minh địa chỉ có thật và không xét purpose/context.

### 29.2. FULLY_INSPECTED_FOR_THIS_PATTERN khác dữ liệu an toàn

Kết quả chỉ nói regex đã chạy xong trên text nhận được. Không khẳng định ảnh/PDF/secret/địa chỉ đã được scan.

### 29.3. Scope và resource bounds

Hàm giả định caller có quyền read approvedText. Production cần input size/time bounds, safe regex, parsers, streaming, audit và error handling; việc scanner không log match không tự chứng minh nguồn được truy cập hợp lệ.

## 30. SQL: metadata discovery và thống kê trong scope

SQL có thể dùng để tìm candidate fields hoặc thống kê theo mẫu mà không xuất raw dữ liệu nhạy cảm.

### 30.1. Metadata-first

~~~sql
SELECT
    asset_ref,
    column_name,
    data_type,
    approved_label,
    business_owner_role
FROM governed_column_catalog
WHERE column_name LIKE '%phone%'
   OR column_name LIKE '%email%'
   OR column_name LIKE '%token%'
   OR column_name LIKE '%address%';
~~~

Column names không bảo đảm content. Cần scan JSON/free-text và lineage theo risk.

### 30.2. Coarse signal trong hỗ trợ

~~~sql
SELECT
    COUNT(*) AS eligible_rows,
    SUM(
      CASE WHEN support_note IS NOT NULL
             AND support_note LIKE '%@%'
           THEN 1 ELSE 0 END
    ) AS rows_with_email_like_marker
FROM approved_support_note_scan_view
WHERE tenant_id = :verified_tenant_id
  AND created_at >= :approved_from_time
  AND created_at < :approved_to_time;
~~~

LIKE '%@%' chỉ là indicator rất yếu, không chứng minh email/PII. Không dùng query này làm detector duy nhất hoặc xuất raw notes ra bảng điều khiển rộng.

### 30.3. Scan outcomes

~~~sql
SELECT
    detector_id,
    inspection_status,
    COUNT(*) AS scan_result_rows,
    SUM(candidate_count) AS candidates_found
FROM approved_detection_metric_view
WHERE observed_at >= :window_start
  AND observed_at < :window_end
GROUP BY detector_id, inspection_status;
~~~

COUNT(*) đếm scan-result rows nếu schema như ví dụ; không tự là số unique assets. Cần định nghĩa grain và grouping.

## 31. Pseudocode pipeline phát hiện trong vùng tin cậy

~~~text
function detectSensitiveData(scanRequest):
    job = scanRegistry.loadApproved(scanRequest.jobRef)
    asset = catalog.loadCurrentAsset(job.assetRef)
    actor = identity.verifyScannerWorkload(job.actorRef)

    if not accessControl.canScan(
        actor, asset, job.approvedPurpose, job.scope
    ):
        return DENY_SCAN

    policy = detectorRegistry.loadApproved(job.policyVersion)
    stream = sourceAdapter.openMinimalScopedStream(
        asset, job.fieldAllowlist, job.partitions
    )

    for item in stream:
        parsed = decoder.parseWithResourceLimits(
            item, policy.sizeLimit, policy.depthLimit, policy.timeout
        )

        if parsed.status != FULLY_PARSED:
            findings.storeMetadataOnly(
                coverageFinding(asset, item.ref, parsed.status)
            )
            continue

        signals = [
            schemaAndLabelDetector.scan(item.metadata),
            patternContextDetector.scan(parsed.allowedText),
            approvedReferenceDetector.scan(parsed.allowedText),
            approvedTextClassifier.scan(parsed.allowedText)
        ]

        merged = fusion.mergeWithProvenance(signals)
        for candidate in merged:
            findings.storeMetadataOnly({
                assetRef: asset.ref,
                locationRef: item.controlledRef,
                category: candidate.category,
                confidenceBand: candidate.confidenceBand,
                detectorVersion: candidate.detectorVersion,
                inspectionStatus: parsed.status,
                rawValue: OMITTED
            })

    reviewQueue.routeByOwnerAndSeverity()
    monitoring.recordAggregatedCoverage()
    return SCAN_COMPLETED_WITH_COVERAGE_REPORT
~~~

### 31.1. Scanner là một principal có quyền giới hạn

Không tự cấp toàn quyền DB và upload raw sang hệ thống bên ngoài. Quyền, purpose, nơi scan và retention của parsed content phải được quản trị.

### 31.2. Parser failures không được coi no-match

Nếu file encrypted hoặc timeout, ghi đúng status và risk handling. Không swallow exception rồi trả clean.

### 31.3. OCR text/file extraction là bản sao

Nếu parser tạo file tạm, có thể chứa thông tin nhạy cảm. Áp quyền, TTL, cleanup, no-raw-logging và giới hạn memory.

## 32. Precision, recall và false positives/negatives

Đo detector cần **ground truth được review** và xác định đơn vị đánh giá (span, field, record, document hoặc operation).

| Thực tế | Detector Positive | Detector Negative |
|---|---|---|
| Có nội dung cần phát hiện | TP – đúng | FN – bỏ sót |
| Không có nội dung cần phát hiện | FP – báo nhầm | TN – đúng không báo |

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)

False Positive Rate = FP / (FP + TN)
False Negative Rate = FN / (FN + TP)

F1 = 2 * Precision * Recall / (Precision + Recall)
~~~

Nếu mẫu số bằng 0, phép đo không xác định; ghi N/A/undefined theo reporting rule thay vì tự coi bằng 100%.

### 32.1. Precision cao nhưng recall thấp

Detector chỉ bắt secret có prefix đặc trưng, tất cả đúng nhưng bỏ sót formats khác. Không thể kết luận bảo vệ tốt chỉ từ precision.

### 32.2. Recall cao nhưng precision thấp

Regex nhận mọi số dài là phone có thể bắt nhiều trường hợp nhưng báo nhầm order IDs, UUID hoặc synthetic data, làm người vận hành mệt mỏi.

### 32.3. Theo dõi từng source/category

Đo theo tiếng Việt/Anh, file format, OCR quality, database notes, API payload, log, cloud/email và các kiểu secret/identity khác nhau. Một global score có thể che sự yếu kém ở một nguồn quan trọng.

### 32.4. Ground truth có thể có bất đồng

Reviewer cần rubric, adjudication và ghi rõ những ví dụ chưa xác định. Đừng để detector tự gắn label cho test set rồi dùng chính label đó chứng minh performance.

## 33. Thiết kế tập kiểm thử đại diện và phương pháp sampling

Một detector được kiểm tra chỉ với năm chuỗi đẹp có thể đạt điểm cao trên demo và thất bại trong production. Cần bộ dữ liệu đánh giá **đa dạng nguồn, định dạng, ngôn ngữ, loại dữ liệu, rủi ro và trường hợp phủ định**.

### 33.1. Bộ test gồm positive, negative và ambiguous

| Nhóm | Ví dụ giả lập | Kỳ vọng |
|---|---|---|
| **Positive trực tiếp** | Phone ở cột recipient_phone có nhãn đã duyệt | Candidate đúng loại, coverage đầy đủ |
| **Positive ngoài schema** | Email khách trong free-text note | Finding, review owner |
| **Positive secret** | Fake secret theo cấu trúc test | Secret candidate, không log raw |
| **Negative giống format** | Order ID mười chữ số | Không xác nhận là phone thật chỉ vì regex |
| **Negative synthetic** | demo@example.test trong tài liệu đào tạo | Không gắn kết luận cá nhân thật khi context rõ |
| **Ambiguous** | Tên riêng có thể là sản phẩm hoặc người | Review/uncertain |
| **Partial** | Archive không có password giải mã | PARTIAL/UNSCANNABLE, không clean |
| **Multilingual** | Tiếng Việt có dấu/không dấu và tiếng Anh | Không bỏ sót có hệ thống |
| **OCR** | Scan mờ/nghiêng chứa text giả | Ghi confidence/coverage đúng |
| **Schema drift** | Field mới trong JSON array | Phát hiện hoặc flag unknown |
| **Label conflict** | Public label nhưng chứa fake token marker | Review mismatch |
| **Derived risk** | Aggregate nhóm một record | Review linkability ngoài regex |

### 33.2. Không chỉ chọn những file dễ scan

Nếu bộ đánh giá chỉ có plain text, detector trông tốt nhưng không có bằng chứng trên ảnh, PDF, Office, email hay archives. Chia tập theo formats và báo rõ unsupported/partial cases.

### 33.3. Sampling bias

Chỉ lấy records từ một tenant, ngôn ngữ, thời gian hoặc pipeline thường sạch có thể không đại diện. Cần stratified/targeted sampling theo nguồn, rủi ro, thời gian, miền dữ liệu và các ca ngoại lệ; ghi phương pháp, kích thước và confidence/uncertainty.

### 33.4. Tách train/tune/test

Nếu dùng ML hoặc tuned rules, phải tránh dùng cùng tập dữ liệu để tinh chỉnh rồi tuyên bố đánh giá độc lập. Có holdout test set và kiểm tra drift trên dữ liệu mới đã được cấp phép.

### 33.5. Dữ liệu test không nhất thiết phải lấy từ production

Ưu tiên synthetic và các mẫu đã được chuẩn hóa/an toàn. Trường hợp cần đánh giá lỗi phát sinh trong dữ liệu thật phải có phạm vi, quyền, data minimization, evidence controls và deletion kế hoạch rõ.

## 34. Threshold, calibration và quy trình human review

Một pipeline có thể phải quyết định **khi nào tự gắn candidate, khi nào đưa review, khi nào escalates**.

### 34.1. Không coi điểm 0,9 là 90% chính xác

Một classifier output 0.9 có thể chưa được calibrated. Cần đánh giá calibration theo data source/language/category và report expected error band phù hợp; không dùng score như xác suất pháp lý.

### 34.2. Ngưỡng theo chi phí lỗi

- Với verified secret candidate trên external export, false negative có thể nguy hiểm hơn việc tạm hold một fixture.
- Với các tên người trong tài liệu nội bộ, quá nhiều false positive có thể phá workflow.
- Với candidate cần declassification, yêu cầu evidence và người duyệt thay vì tự động theo threshold.

Ngưỡng cần do owner/security và các đội nghiệp vụ thẩm định theo **tác động**, không lấy số điểm tùy ý.

### 34.3. State machine cho finding

~~~mermaid
flowchart TD
    A["Candidate detected"] --> B{"Coverage / evidence sufficient?"}
    B -->|No| C["Unknown / Partial / Rescan or review"]
    B -->|Yes| D["Dedup and context evaluation"]
    D --> E{"Confidence + impact tier"}
    E -->|Low risk and clear negative| F["Not sensitive in approved scope"]
    E -->|Ambiguous| G["Steward / specialist review"]
    E -->|Verified high-risk| H["Escalate for protective action"]
    G --> I{"Reviewer decision"}
    I -->|Confirmed| H
    I -->|False positive| J["Label example and tune"]
    I -->|Needs info| C
    H --> K["Approved label / access / minimization workflow"]
    K --> L["Verify remediation and data copies"]
    J --> M["Versioned evaluation corpus"]
~~~

### 34.4. Reviewer phải có quyền xem evidence

Không gửi full contact/credential tới mọi thành viên nhóm triage. Review case nên mặc định chỉ metadata và link tới source có RBAC/ABAC; elevated access cần purpose, audit và thời hạn.

### 34.5. Phân biệt loại kết luận

Có thể có CONFIRMED_SENSITIVE, FALSE_POSITIVE, INSUFFICIENT_EVIDENCE, ALREADY_PROTECTED, CORRECTED_AT_SOURCE hoặc OUT_OF_SCOPE. **Chưa xác minh** không đồng nghĩa **false positive**.

## 35. Tuning và quản trị false positives/false negatives

### 35.1. Cách giảm false positives mà không mở rộng rủi ro

- Thêm context keywords/proximity có căn cứ.
- Kết hợp schema/label với pattern.
- Thêm validators/checksums phù hợp domain.
- Dùng EDM khi reference có thể được quản trị.
- Phân biệt synthetic fixture và production source bằng provenance đáng tin.
- Điều chỉnh threshold riêng theo data type/source.
- Dùng human review cho ca có độ bất định cao.
- Quản trị exception có expiry và scope nhỏ.

Không chỉ tắt detector vì “alert ồn” hoặc đưa toàn bộ domain/workspace vào global allowlist.

### 35.2. Cách tìm false negatives

- Kiểm thử file formats và kênh chưa bao phủ.
- Dùng synthetic cases với Unicode/diacritics/formatting lạ.
- Kiểm tra OCR, archives, nested JSON, free text.
- So sánh finding counts với known source labels/ground truth.
- Sampling các trường được báo CLEAN theo quyền.
- Đánh giá logs hoặc incidents nơi data đã rời policy.
- Theo dõi detector/model version drift và stale reference indexes.

### 35.3. False negative không tự hiện trong số alert

Nếu chỉ nhìn các finding đã được sinh, ta không biết những gì bị bỏ sót. Cần ground-truth evaluation, sampling và kiểm tra coverage, không chỉ dashboard alert volume.

### 35.4. Versioned tuning

Mỗi thay đổi pattern, model, parser, threshold hoặc label fusion phải có version, test vectors, người duyệt, rollout plan và rollback safety. Một regression làm bỏ sót secret có thể nghiêm trọng dù precision tăng.

### 35.5. Đừng optimize chỉ một số

Chất lượng cần xem **precision, recall, false negatives theo severity, coverage, processing latency và tác động tới workflow**. Không tối ưu alert count làm mục tiêu duy nhất.

## 36. Performance, scan scheduling và resource limits

Một chiến dịch discovery trên toàn data lake có thể tốn chi phí và tạo tải lớn. Pipeline phát hiện phải có khả năng chạy **mà không nhân đôi toàn dữ liệu một cách không kiểm soát**.

### 36.1. Scan từng lớp

1. Metadata/catalog scan để xác định assets/fields.
2. Sample theo approved scope.
3. Targeted content scan các vùng rủi ro cao.
4. Incremental scan khi schema/content/label thay đổi.
5. Deep scan có kiểm soát cho file/notes/archives phức tạp.
6. Re-scan khi detector version mới hoặc có sự cố.

### 36.2. Đo scanner health và coverage

Các số liệu hữu ích:
- Bytes/records/files eligible.
- Bytes/records/files fully inspected.
- Partial/timeout/unscannable counts.
- Parser errors theo format.
- OCR coverage/quality theo mẫu.
- Scan lag so với thay đổi dữ liệu.
- Reference/label freshness.
- Worker retries và duplicate findings.
- Resource usage/time window và queue delay.

### 36.3. Không để scanner gây availability incident

Scan hàng triệu files mà không giới hạn I/O có thể ảnh hưởng nghiệp vụ. Cần scheduling, rate limits, resource budgets, concurrency và isolation. Với action rủi ro cao, phải có fail-safe hoặc hold theo policy thay vì tự allow khi scanner quá tải.

### 36.4. Scan partial phải báo đúng

Một file rất lớn chỉ được scan 20% không thể được gắn FULLY_INSPECTED. Ghi phạm vi và reason để owner quyết định rescan hoặc xử lý.

### 36.5. Không dùng temporary raw storage không quản lý

Parser/OCR/decompression có thể tạo bản sao trong object store hoặc temp files. Chỉ dùng vùng được cấp phép, mã hóa nếu thích hợp, quyền, TTL, secure cleanup và monitoring.

## 37. Data minimization ngay trong hoạt động phát hiện

DLP/discovery xử lý dữ liệu nhằm bảo vệ dữ liệu. Điều này không biến scanner thành ngoại lệ vô hạn với minimization.

### 37.1. Chọn mức đọc cần thiết

- Có thể bắt đầu từ catalog/metadata thay vì đọc raw rows.
- Với rule format, có thể đọc đúng field trong phạm vi được duyệt.
- Với BI risk, có thể chỉ cần aggregation/grain metadata.
- Nếu cần raw text, xử lý trong trusted boundary và tránh export ra third-party.
- Chỉ reviewer có nhu cầu mới được mở evidence.
- Không tự giữ full file “để huấn luyện detector sau này”.

### 37.2. Finding metadata không cần raw value

Một kết quả có thể ghi "15 phone candidates trong support_notes" với assetRef, rule version và controlled reference. Nếu evidence được lưu, nó phải có classification và retention tương ứng.

### 37.3. Các kho phải bảo vệ

| Kho phát sinh | Rủi ro | Biện pháp |
|---|---|---|
| Scan job queue | Request chứa raw payload | Chỉ refs/scope, không full data |
| Parsed text/OCR cache | Bản sao free text | TTL, quyền, cleanup |
| EDM reference index | Tập contact/ID nhạy cảm | Protected index, refresh/deletion |
| Finding database | Metadata có thể linkable | RBAC/ABAC, retention |
| Review case | Reviewer copy snippets | Controlled evidence vault |
| SIEM/APM | Alert gửi diện rộng | Metadata-only default |
| Model evaluation | Training examples thật | Synthetic/approved transformations |
| Backup | Snapshot của findings và evidence | Rotation, deletion revalidation |

### 37.4. Third-party scanner là recipient

Nếu data phải gửi tới một DLP/AI vendor để phân loại, phải xét provider, nơi xử lý, access, purpose, subprocessor, logs và retention. Không dùng từ “security scanner” để tự bỏ review.

### 37.5. Dữ liệu của nhân viên

Logs, files và activities có thể có thông tin cá nhân của nhân viên và đối tác. Thiết kế giám sát theo mục đích, giới hạn scope và transparency theo quy trình/nghĩa vụ phù hợp; không mặc định thu mọi hành vi của mọi người.

## 38. Retention, deletion, backup và re-scan

Detection tạo ra **metadata, indexes, snippets, findings, tickets và data copies**; tất cả đều có vòng đời.

### 38.1. Khi dữ liệu gốc được sửa

Nếu support_note đã được loại bỏ phone thừa, finding cần cập nhật trạng thái (resolved/corrected) và re-scan nếu cần. Không tiếp tục quảng bá finding cũ như đang tồn tại.

### 38.2. Khi dữ liệu gốc bị xóa hợp lệ

- Xác định reference/index nào cần cập nhật.
- Xóa hoặc giảm dữ liệu trong evidence/quarantine theo policy.
- Đồng bộ deletion state với EDM/index nơi phù hợp.
- Kiểm tra cache, search, AI embeddings, BI exports và backups.
- Ghi việc xử lý trong audit tối thiểu.
- Nếu có legal hold hợp lệ, xử lý ngoại lệ đúng scope/thời hạn và quyền.

### 38.3. Restore snapshot cũ

Sau restore, labels/ACL/retention/deletion state có thể stale. Trước khi mở dữ liệu cho consumers, tái áp policy hiện hành, không hồi sinh records đã xóa hợp lệ rồi báo “được detector phân loại đúng”.

### 38.4. Không giữ reference để tránh bỏ sót bằng mọi giá

Một EDM index có thể stale hoặc tiếp tục chứa thông tin liên kết từ dữ liệu hết purpose. Phải có refresh/delete process; detection recall không phải lý do lưu raw customer data vô hạn.

### 38.5. Redaction không tự xóa raw source

Một tài liệu đã redacted để gửi không đồng nghĩa source copies, version history, thumbnails, OCR cache hoặc file export cũ đã hết tồn tại. Cần lineage và downstream handling.

## 39. Quy trình phản ứng khi phát hiện dữ liệu thật nằm sai chỗ

Ví dụ detector nhận diện một credential thật trong logs hoặc danh sách contact trong bucket có quyền quá rộng.

### 39.1. Triage và containment

1. Xác minh detection và inspection coverage.
2. Kiểm tra source/asset owner và classification.
3. Xác định nơi dữ liệu đang lưu, quyền effective và người nhận.
4. Phân biệt việc **đã lộ** với **chỉ đang lưu sai nơi**.
5. Contain: giảm quyền, chặn phát hành, tắt logging raw, cô lập file phù hợp.
6. Nếu secret thật có nguy cơ lộ, kích hoạt đánh giá revoke/rotate.
7. Đánh giá tác động C/I/A và nghĩa vụ cùng Security/Privacy/Legal theo phạm vi.
8. Sửa nguyên nhân tại nguồn: DTO, logging, form, validation, ETL hoặc ACL.
9. Re-scan và reconcile bản sao downstream.
10. Đóng issue kèm evidence, những gì đã xác minh và những gì còn chưa biết.

### 39.2. Finding không tự là confirmed breach

Một regex match trong test artifact chưa chứng minh có sự cố; một file Restricted đang lưu trong kho được phân quyền có thể hoàn toàn đúng mục đích. Incident severity phải dựa trên nội dung đã xác minh, scope, action và exposure.

### 39.3. Có phát hiện sau khi gửi thì phải nói rõ

Nếu scanner chỉ tìm file sau khi đã upload ra SaaS, không thể khẳng định đã ngăn transfer. Phải đánh giá thời gian phơi nhiễm, downloads, recipients, bản sao và containment.

### 39.4. Không nhân đôi raw evidence khi điều tra

Một cách xử lý sai là chuyển toàn file bị phát hiện sang email/chats nhóm rộng. Dùng controlled evidenceRef và review workspace được phân quyền.

## 40. Case study: phát hiện contact và secret trong hệ thống giao hàng

### 40.1. Hệ thống

Một doanh nghiệp quản lý đơn qua Order API, Support Portal, Delivery App, data warehouse, search index, log aggregator và AI assistant. Source có:

~~~text
order_ref             INTERNAL
delivery_status       INTERNAL
recipient_phone       CONFIDENTIAL
shipping_address      CONFIDENTIAL
payment_credential    RESTRICTED
support_note          UNKNOWN_UNSTRUCTURED
daily_delivery_count  DERIVED_REVIEW_REQUIRED
~~~

Nhãn và tên trường minh họa; không mặc định tương ứng policy công ty thật.

### 40.2. Vấn đề phát hiện

Trong một đợt catalog scan, data steward thấy support_note chưa có classification. Một sample parser phát hiện phone-like candidates; một số ticket chứa địa chỉ và một secret có định dạng gần giống credential trong log exception. Một BI report không chứa phone nhưng nhóm quá nhỏ để chia sẻ rộng.

### 40.3. Áp detector theo từng nguồn

| Nguồn | Detector phù hợp | Bằng chứng/giới hạn |
|---|---|---|
| recipient_phone | Schema label + verified source | Nhãn đã biết; cần quyền kiểm tra |
| support_note | Context regex + NER + sample review | Không thể coi mọi match là phone thật |
| attachment PDF | Text layer/OCR + format coverage | Có thể có scanned pages mờ |
| logging | Secret pattern + structured field audit | Không ghi raw secret vào alert |
| warehouse report | Lineage + small-group inference review | Không thể chỉ dùng regex |
| AI prompt | Outbound content checks + ACL | Phải lọc trước model call |
| search index | Index schema + document labels | Snippets và cached indexes |
| dev/test snapshot | Inventory + source label comparison | Ưu tiên synthetic/approved data |

### 40.4. Quy trình xử lý cụ thể

1. Xác nhận scope và owner của support_note/log/BI report.
2. Scan theo purpose được duyệt, tạo findings **không chứa raw values**.
3. Tách phone-like synthetic candidates khỏi contacts thực nhờ context và source data.
4. Xem xét secret candidate trong vùng quyền, xác minh có phải credential thật không; nếu có rủi ro, thực hiện revoke/rotate theo quy trình.
5. Sửa Support API để ngăn raw secrets/contacts không cần vào notes.
6. Tắt raw payload logging ở điểm phát sinh, kiểm soát logs cũ.
7. Gắn classification tags và field-level access đúng.
8. BI chuyển sang aggregate được đánh giá inference trước chia sẻ.
9. RAG/AI chỉ nhận approved fields/document fragments.
10. Quản trị deletion/retention của source, logs, findings, OCR cache và EDМ index.
11. Chạy regression tests bằng synthetic values.
12. Re-scan scoped assets và ghi tình trạng phần còn chưa inspect.

### 40.5. Bằng chứng hoàn tất

- Các fields mới có owner/label/rule ID.
- Detector coverage có đủ thông tin format/version.
- Đã phân biệt confirmed findings/false positives/unknown.
- Không còn raw secret trong log **phát sinh mới** sau fix; lịch sử được xử lý theo incident/retention.
- Effective ACL và API response field-level đã kiểm chứng.
- UI masked không nhận raw ngoài quyền.
- Data mart/AI context không chứa field thừa.
- Có test synthetic và số liệu precision/recall phù hợp.
- Đã xem ảnh hưởng tới backups, data exports và index.
- Không giữ raw evidence vô thời hạn chỉ để nâng accuracy detector.

## 41. Anti-pattern phổ biến khi phát hiện dữ liệu nhạy cảm

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| "Có regex là đã phát hiện PII" | FP/FN lớn | Context, metadata, validators, review |
| Regex match = dữ liệu thật | Nhầm test order ID với phone | Candidate vs confirmed |
| No match = Public | Bỏ nhãn, OCR, archive và unknown | Coverage + approved labels |
| Confidence 0,99 = luật chắc chắn | Sai nghĩa vụ và authority | Calibration, owner review |
| Chỉ scan dữ liệu cấu trúc | Bỏ notes, email, PDF và logs | Unstructured/multimodal coverage |
| Chỉ scan email | Bỏ API, BI, cloud, AI và endpoint | Data-flow inventory |
| Chỉ scan UI rendered text | Raw có trong API/browser state | Server field-level checks |
| Label lấy từ tên folder | Inheritance sai | Authoritative catalog/provenance |
| Declassify vì model no-match | Mở quyền không có bằng chứng | Formal review |
| Dùng hash phone làm Public | Reidentification/linkability | Risk review và protected references |
| DLP index chứa full customer list vô hạn | Tạo bản sao mới | Refresh/delete/controlled storage |
| Quét toàn production không scope | Lộ data và tăng load | Least-privilege/sample/scan plan |
| Mọi detector hits cộng thành unique records | KPI sai | Dedup và grain rõ |
| Đo precision trên test đã tune | Lạc quan giả | Holdout/representative dataset |
| Không ghi Partial/Timeout | Sai thông tin coverage | Inspection status riêng |
| OCR text trống coi an toàn | Bỏ scan ảnh | OCR quality/unknown handling |
| Archive không mở được coi sạch | Bỏ dữ liệu nhạy cảm | Unscannable risk handling |
| Scanner gửi raw cho vendor chưa duyệt | DLP trở thành nơi chia sẻ mới | Vendor/purpose review |
| Tạo ticket đính kèm full secret | Nhân bản thông tin nhạy cảm | Metadata + controlled evidence |
| Phát hiện rồi chỉ mask UI | Raw còn ở backend/logs | Sửa collection/storage/sharing |
| Xóa source nhưng giữ finding raw mãi | Vi phạm lifecycle | Retention/deletion propagation |
| Replay không kiểm tra deletion state | Hồi sinh dữ liệu cũ | Restore/replay governance |
| Tắt rule vì noisy alerts | Tăng false negatives | Targeted tuning |
| Không version detector | Khó tái kiểm chứng | Version + provenance |
| Gán nhãn tài liệu chỉ qua ML | False negatives dẫn tới leak | Review và conservative defaults |
| Report "0 incidents" khi scanner offline | Coverage giả | Health và coverage KPIs |
| Chia sẻ report nhóm nhỏ là vô danh | Inference qua data khác | Small-group assessment |
| Test trên secrets production | Tạo rò mới | Synthetic fixtures |
| Scan full logs làm bằng chứng | Thu data thừa | Query scoped, metadata audit |

## 42. Ma trận kiểm thử detection và data protection

| Test case | Kỳ vọng |
|---|---|
| Phone đúng format ở cột đã gắn nhãn | Finding hoặc label reconciliation đúng |
| Order ID có mười chữ số | Không tự xác nhận phone |
| Email giả trong tutorial | Nhận diện synthetic context |
| Email tiếng Việt/IDN/Unicode edge case | Báo coverage/giới hạn parser đúng |
| Secret marker synthetic trong config | Phát hiện category, không log raw |
| Password yếu trong free text | Không bỏ sót chỉ vì entropy thấp |
| Base64 của hình ảnh entropy cao | Không tự kết luận là credential |
| Customer note chứa địa chỉ | NER/context finding có review |
| PDF text layer chứa fake identifier | Text inspection trong scope |
| Scan PDF ảnh mờ | OCR confidence/Partial được ghi |
| OCR bị lỗi tiếng Việt có dấu | Không trả FULLY_CLEAN |
| File .zip encrypted | UNSCANNABLE/ENCRYPTED, không no-match clean |
| File quá lớn hoặc parser timeout | PARTIAL/TIMEOUT đúng |
| Label Restricted mà content no-match | Không tự declassify |
| Label Public có verified secret candidate | Label conflict/review |
| Source JSON thêm nested field mới | Schema drift finding |
| Export API thêm emergency_contact | Contract/field review |
| Dataset analyst nhóm một người | Inference review dù không PII pattern |
| EDM reference thiếu record mới | Refresh/coverage issue |
| EDM reference còn record đã xóa | Deletion propagation issue |
| Một phone match bốn detectors | Dedup đúng grain |
| RAG retrieval khác tenant | ACL trước detection/context, không đưa vào model |
| Model output chứa info nhạy cảm dẫn xuất | Output review |
| Support UI masked nhưng API chứa raw | API/field test fail |
| Raw data xuất hiện trong log APM | Sensitive-data finding/incident |
| Scanner thất bại nhưng job ghi CLEAN | Test fail |
| Scanner worker không có quyền source | Deny scan, không bypass |
| Detector đổi version | Regression tập held-out |
| Thay label field | Trigger re-evaluate outputs |
| Quarantine thiếu TTL hoặc quyền | Governance finding |
| Reviewer không có quyền evidence | Không xem raw |
| Scanner gửi raw đến external vendor | Bị chặn nếu chưa duyệt |
| Backup restore cũ | Reapply current labels/deletion |
| Test corpus chứa giá trị thật | Policy/test review fail |
| Dashboard chỉ lưu aggregated counts | Không tự lộ raw matched values |
| Findings có raw secret trong comment | Test phát hiện overcollection |
| Nhóm guest xem finding ngoài nhiệm vụ | Authorization deny |
| No-match trên partial scan được báo số 0 | Cần trạng thái Partial riêng |

### 42.1. Kiểm thử dương và âm

Một detector chỉ biết report match có thể tạo quá nhiều false positives; một detector im lặng có thể bỏ hết secrets. Cần chứng minh **phát hiện đúng và không phát hiện sai trong các trường hợp đã xác minh**.

### 42.2. Kiểm thử detector khác enforcement test

Detector nhận thấy "SECRET_CANDIDATE" không chứng minh DLP đã chặn email. Phải test riêng policy decision, actual channel enforcement và downstream copy handling.

### 42.3. Không kiểm thử bằng việc phát tán dữ liệu thật

Dùng synthetic canary trong môi trường/recipient kiểm soát; không gửi phone của khách, token thật hoặc ảnh giấy tờ ra ngoài để đo detector.

## 43. KPIs cho sensitive-data detection

| KPI | Câu hỏi |
|---|---|
| % critical assets có coverage kế hoạch | Inventory đủ chưa? |
| % assets fully inspected theo format | Có bao nhiêu dữ liệu đã scan hết? |
| Số Partial/Unscannable/Timeout | Giới hạn nào còn tồn tại? |
| Precision/recall trên corpus đã review | Detector phân loại ra sao? |
| False negative theo severity | Có bỏ sót category rủi ro cao? |
| False positive theo source/channel | Có gây quá tải review? |
| % findings có owner, provenance, version | Có ai xử lý và tái kiểm được? |
| Median/P95 thời gian triage | Review queue có tồn đọng? |
| % confirmed findings được sửa tại nguồn | Remediation bền vững? |
| % label conflicts được xử lý | Metadata có đúng không? |
| % EDM references được refresh | Index có stale không? |
| % scanner jobs dùng scoped permissions | Có giảm bề mặt raw access? |
| Số raw snippets trong logs/ticket | Detection có tự tạo bản sao? |
| Số sensitive fields phát sinh do schema drift | Contract có ngăn overcollection? |
| % model/parser changes có regression tests | Quality governance hiệu quả? |
| % restore/replay kiểm tra deletion state | Có tránh hồi sinh dữ liệu? |

### 43.1. Không dùng số finding làm chỉ số chất lượng duy nhất

Findings giảm có thể do minimization được cải thiện hoặc scanner mất quyền/connector offline. Cần đo coverage/health và dữ liệu eligible.

### 43.2. Không che sự khác nhau giữa candidate và confirmed

Báo cáo cần tách **candidate hits, reviewed confirmations, false positives, unresolved và source violations**. Không quy mọi match thành sự cố.

### 43.3. KPIs cũng là dữ liệu cần phân quyền

Một báo cáo về "1 record nhạy cảm trong nhóm X" có thể làm lộ thông tin. Dùng grouping/bucketing và access controls với các chỉ số có thể suy ngược.

## 44. Bài tập tình huống

### Tình huống A — Tên cột không nói đúng nội dung

Một bảng chứa cột description với phone, email và secret giả; catalog chỉ gắn Internal.

**Câu hỏi:** Nên phát hiện thế nào?

**Gợi ý:** Kết hợp metadata/lineage với content scan có quyền, pattern/context/secret signatures và review trước nâng nhãn hoặc sửa collection.

### Tình huống B — Regex phát hiện hàng nghìn số đơn

DLP scanner báo 5.000 phone candidates, nhưng đa số là mã vận đơn mười chữ số.

**Câu hỏi:** Cách giảm false positives an toàn?

**Gợi ý:** Field context, validators, known order identifier format, EDM, sampling và test; không tắt mọi phone detector.

### Tình huống C — PDF không có text layer

Công cụ parse tài liệu trả text rỗng dù ảnh scan có tên và số liên hệ.

**Câu hỏi:** Có thể ghi CLEAN không?

**Gợi ý:** Không. Cần OCR có điều kiện, đánh giá coverage/confidence, hoặc UNSCANNABLE/PARTIAL và review.

### Tình huống D — Secret được phát hiện trong log

Secret scanner match một giá trị trong exception trace, nhưng alert tự gửi nguyên trace tới email nhóm.

**Câu hỏi:** Sự cố thứ hai là gì?

**Gợi ý:** Detection evidence pipeline nhân bản secret. Chỉ lưu ref/metadata, kho evidence hạn chế, xem revoke/rotate và sửa logging tại nguồn.

### Tình huống E — Nhiều detector cùng match

Regex, NER, schema label và EDM đều match một phone của cùng một record.

**Câu hỏi:** Báo bao nhiêu affected records?

**Gợi ý:** Một record, nhiều detector hits; định nghĩa dedup/grain. Không cộng hits thành số người.

### Tình huống F — Scanner timeout

Một file ZIP lớn chỉ scan được vài MB, hệ thống ghi match_count=0.

**Câu hỏi:** Điều gì sai?

**Gợi ý:** Missing inspection status; Partial/Timeout khác fully scanned no-match, cần risk-based handling.

### Tình huống G — Label Restricted, không match regex

Một file chiến lược chưa công bố có nhãn Restricted nhưng không có phone/email/ID.

**Câu hỏi:** Có nên hạ Public?

**Gợi ý:** Không. Detector pattern chỉ tìm một số loại dữ liệu; business confidentiality và nhãn vẫn có hiệu lực.

### Tình huống H — Hash ID trong data mart

Một đội thay customer IDs bằng hash và công bố bảng chi tiết cùng timestamp/vị trí.

**Câu hỏi:** Detector còn gì cần đánh giá?

**Gợi ý:** Linkability, miền giá trị, small groups, inference, data lineage; hash không bảo đảm anonymous.

### Tình huống I — EDM index không được xóa

Khách được xử lý yêu cầu deletion nhưng EDM reference vẫn giữ phone gốc lâu dài.

**Câu hỏi:** Trách nhiệm thuộc đâu?

**Gợi ý:** Data lifecycle của detection reference, owner, deletion propagation và vendor retention; mục tiêu recall không biện minh giữ vô hạn.

### Tình huống J — RAG gửi dữ liệu tới model trước khi lọc

Trợ lý tìm tài liệu Restricted rồi lọc câu trả lời sau khi model đã nhận context.

**Câu hỏi:** Control nào đặt sai?

**Gợi ý:** ACL/label và outbound minimization phải trước context assembly/model call; detection output là lớp bổ sung.

### Tình huống K — Accuracy 100% trên demo

Detector đạt precision/recall 100% trên 20 câu do chính tác giả rules tạo.

**Câu hỏi:** Có đủ để production không?

**Gợi ý:** Chưa. Cần held-out representative tests, format/language/negative cases, source drift, uncertainty và coverage report.

### Tình huống L — Finding sau restore

Sau restore backup cũ, scanner phát hiện records đã được xóa trước đó và người vận hành muốn đưa lại vào search index.

**Câu hỏi:** Có được publish không?

**Gợi ý:** Không tự động. Tái áp deletion state, retention, labels và rights trước khi phục vụ; detection không tạo quyền tái sử dụng data.

## 45. Checklist triển khai phát hiện dữ liệu nhạy cảm

### 45.1. Phạm vi và governance

- [ ] Xác định purpose, asset inventory, owner, steward và trusted sources.
- [ ] Có taxonomy data types và approved labels/C/I/A/obligation tags.
- [ ] Đánh giá structured, semi-structured, unstructured và multimodal sources.
- [ ] Biết những nơi có bản sao: log, search, export, backup, test, AI.
- [ ] Scanner principal có quyền giới hạn, không mặc định đọc mọi dữ liệu.
- [ ] Third-party scanners được review như recipients/processing providers.
- [ ] Không tự hạ classification từ kết quả no-match.

### 45.2. Detector và quality

- [ ] Có metadata/schema detection và content detectors phù hợp.
- [ ] Regex có context và validators, không coi pattern là sự thật.
- [ ] Secret scanner không dùng secret thật để tự xác minh trái quyền.
- [ ] EDM/index có refresh, access và deletion management.
- [ ] Fingerprint không được xem như matching mọi biến thể tài liệu.
- [ ] OCR/NLP/ML có language/format limits và model versions.
- [ ] Unknown, Partial, Unscannable, Timeout được ghi riêng.
- [ ] Có confidence/calibration và review theo risk.
- [ ] Findings được dedup theo grain, không nhân detector hits.
- [ ] Có synthetic positive/negative/ambiguous/held-out test cases.
- [ ] Đo precision, recall, FP/FN theo category và source.
- [ ] Có regression tests sau đổi detector/parser/threshold.

### 45.3. Data protection và remediation

- [ ] Findings mặc định không lưu raw matched values.
- [ ] Evidence có quyền, TTL, encryption nếu phù hợp và audit.
- [ ] Không tự gửi raw OCR text/files vào tickets/logs.
- [ ] Kết quả scan có source ref, version, inspection coverage và owner.
- [ ] Detection được nối với classification và review có thẩm quyền.
- [ ] DLP decision/enforcement tách detection.
- [ ] Sửa data collection/log/export tại nguồn thay vì chỉ che dashboard.
- [ ] Có kế hoạch correction, retention/deletion và downstream copies.
- [ ] Backup/restore/replay tái áp quyền, nhãn và deletion state.
- [ ] Có process điều tra verified secrets và revoke/rotate khi cần.
- [ ] Bản sao EDM/ML training/synthetic artifact có lifecycle riêng.
- [ ] Hạn chế sensitive information trong KPIs/alerts và review queue.

### 45.4. Vận hành và minh chứng

- [ ] Có lịch scan, incremental changes và resource budgets.
- [ ] Có health metrics cho parser/agent/connectors và data sources.
- [ ] Không tuyên bố toàn hệ thống clean từ sample hoặc partial scan.
- [ ] Báo cáo đầy đủ candidate/confirmed/unknown/false positive.
- [ ] Có escalation khi finding nghiêm trọng và remediation owner.
- [ ] Kiểm chứng API/BI/AI/search/email/log channels theo phạm vi.
- [ ] Có versioned rule definitions, approvals và rollback review.
- [ ] Có ma trận test positive/negative, file formats và error paths.
- [ ] Có privacy review cho nhân viên, khách hàng, đối tác trong dữ liệu scan.
- [ ] Có tài liệu giới hạn coverage và những loại dữ liệu chưa inspect.

---

**Điểm cần ghi nhớ:** **Phát hiện dữ liệu nhạy cảm** là quá trình nhận diện **loại dữ liệu, vị trí, provenance, độ tin cậy và giới hạn kiểm tra**, chứ không phải biến mọi regex match thành sự cố. Một chương trình tốt kết hợp **schema/labels, pattern và validators, EDM/fingerprint, context, OCR/NER/ML, lineage và human review**, đo precision/recall cùng **inspection coverage**, và phân biệt Unknown/Partial/Unscannable với kết quả đã kiểm tra đầy đủ. Findings phải được bảo vệ bằng **metadata tối thiểu, quyền và retention**, kết nối với classification, ABAC, DLP, masking, purpose limitation, correction và deletion; việc phát hiện không thay quyền truy cập hoặc tạo giấy phép giữ/chia sẻ raw dữ liệu.


