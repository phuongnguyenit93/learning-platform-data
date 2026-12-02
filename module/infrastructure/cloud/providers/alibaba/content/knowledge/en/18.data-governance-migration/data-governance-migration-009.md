# Quản lý dữ liệu thử nghiệm và che dữ liệu nhạy cảm trên Alibaba Cloud

## 1. Bối cảnh, mục tiêu và nguyên tắc an toàn

Trong chương **Quản trị và di chuyển dữ liệu** của module **CLOUD_PROVIDERS_ALIBABA**, hệ thống có thể chạy Spring Boot trên ECS/ACK, lưu dữ liệu nghiệp vụ ở ApsaraDB RDS/PolarDB, tài liệu ở OSS, dữ liệu phân tích ở MaxCompute/Hologres và đồng bộ qua DataWorks/DTS. Các nhóm phát triển, kiểm thử và phân tích cần **dữ liệu đủ thực tế** để phát hiện lỗi, nhưng không nên nhận bản sao production chứa thông tin cá nhân, tài chính hoặc bí mật.

Chủ đề **“Quản lý dữ liệu thử nghiệm và che dữ liệu nhạy cảm”** trả lời ba câu hỏi:

1. Tạo dữ liệu **dev/test/staging** như thế nào để vừa kiểm thử đúng, vừa giảm rủi ro lộ dữ liệu?
2. Khi buộc phải sử dụng đặc điểm của dữ liệu production, **che dữ liệu ở đâu, bằng cách nào và chứng minh đã che đúng ra sao**?
3. Trên Alibaba Cloud, **DMS, DataWorks Data Security Guard và Data Security Center (DSC)** đóng vai trò khác nhau thế nào trong chuỗi kiểm soát?

**Mục tiêu học tập:** Sau bài này, người học có thể:
- Phân loại dữ liệu và lập data inventory cho môi trường test.
- Phân biệt synthetic data, masked subset, anonymization, pseudonymization, encryption, redaction và tokenization.
- Chọn **static masking** cho bộ dữ liệu test có thể xuất bản và **dynamic masking** cho các đường xem/truy vấn được kiểm soát.
- Dùng DMS Test Data Generation với điều kiện hỗ trợ đúng; nhận biết các giới hạn một bảng/một task, số dòng và approval.
- Thiết kế pipeline static masking bằng DSC hoặc DataWorks, có vùng xử lý bảo vệ, validation gate và destination riêng.
- Giữ khóa ngoại, tính duy nhất, định dạng, phân bố, NULL và nghiệp vụ đúng sau khử nhạy cảm.
- Ngăn người dùng/sandbox gửi email, SMS, thông báo hoặc thanh toán thật.
- Quản lý bí mật, vai trò RAM, kết nối VPC, OSS bucket policies, retention, audit và cleanup.
- Viết test assertions cho tính an toàn và tính hữu dụng của dữ liệu.
- Lập runbook khi phát hiện PII trong bản sao test và xử lý sự cố.

**Giới hạn:** Đây là tài liệu kỹ thuật, không xác nhận một quy trình đã đáp ứng mọi luật tại Việt Nam hoặc thị trường khác. Tính hợp pháp của mục đích xử lý, chuyển vùng, thời gian lưu và cơ sở pháp lý cần được đội pháp chế/bảo mật xem xét theo quy định áp dụng. Các tên bảng, tài khoản, dữ liệu và địa chỉ trong ví dụ đều **giả lập**.

## 2. Vì sao copy thẳng database production sang test là nguy hiểm?

Một bản copy production có thể chứa:
- Họ tên, email, số điện thoại, địa chỉ giao hàng, định danh cá nhân.
- Chi tiết thanh toán, token/identifier từ PSP, số tài khoản, hóa đơn.
- Dữ liệu về hành vi, vị trí, lịch sử đơn, sức khỏe hoặc nhân sự.
- Session, API keys, OAuth refresh tokens, OTP/reset tokens, webhooks secrets.
- URL ảnh/chứng từ OSS, file đính kèm, log ứng dụng chứa dữ liệu nhạy cảm.
- Dữ liệu tenant khách hàng khác nhau và các quan hệ có thể truy ngược danh tính.

**Rủi ro không chỉ là tester nhìn thấy một trường email.** Snapshot có thể:
1. Bị tải xuống laptop hoặc đẩy lên bucket OSS public.
2. Đi vào log SQL, terminal history, CI artifacts, Slack/ticket.
3. Truyền tới dịch vụ bên thứ ba từ staging vì webhook/API URL chưa thay.
4. Tồn tại vô thời hạn ở backup, snapshot, bản export và temporary files.
5. Có thể bị **tái định danh** khi kết hợp tuổi, postcode, ngày giao hàng và lịch sử mua sắm.
6. Chứa những secrets production cho phép truy cập tài nguyên thật.

DMS 2026 cũng mô tả production clone là cách chuẩn bị test data **không an toàn, có rủi ro riêng tư**, và cung cấp tính năng sinh test data để giảm nhu cầu copy kiểu này.

### 2.1. Ba câu hỏi quyết định có cần dữ liệu thật hay không

- **Mục đích kiểm thử nào không thể được tái hiện bằng synthetic data?** Ví dụ skew phân phối, các mã lỗi lịch sử, edge-case đặc biệt.
- **Bắt buộc lấy những cột/dòng nào?** Không lấy toàn bộ bảng chỉ vì tiện.
- **Sau khi lấy, có thể chứng minh mọi trường nhạy cảm đã được xử lý và không còn khả năng truy lại cá nhân ở mức rủi ro chấp nhận được hay không?**

Nếu không trả lời được, ưu tiên **synthetic-only** và tạo tập biên bằng test fixtures có kiểm soát.

## 3. Chu trình quản lý dữ liệu thử nghiệm

Test-data management (TDM) là một quy trình liên tục, không phải một nút Export:

~~~mermaid
flowchart TD
    NEED["Yêu cầu test: use case, SLO, dữ liệu cần"] --> CLASS["Inventory và phân loại nhạy cảm"]
    CLASS --> DECIDE{"Synthetic đủ dùng?"}
    DECIDE -->|Có| SYN["Sinh dữ liệu giả, không lấy từ production"]
    DECIDE -->|Không| APPROVE["Duyệt mục đích, scope, thời hạn và owner"]
    APPROVE --> PROTECTED["Trích subset tại vùng xử lý được bảo vệ"]
    PROTECTED --> MASK["Static mask / tokenize / generalize + drop secrets"]
    SYN --> CHECK["Schema/relationship/privacy/quality gates"]
    MASK --> CHECK
    CHECK --> PASS{"PASS toàn bộ gates?"}
    PASS -->|Không| QUAR["Cách ly và hủy bản không đạt"]
    PASS -->|Có| PUBLISH["Cấp phát bản test có TTL, quyền tối thiểu"]
    PUBLISH --> USE["Dev / QA / performance tests cô lập"]
    USE --> CLEAN["Hết hạn, thu hồi quyền, xóa và audit"]
~~~

Các điểm kiểm soát quan trọng:
- **Không có đường tắt** từ production snapshot trực tiếp sang tài khoản/laptop dev.
- Bước masking có thể tiếp xúc dữ liệu gốc nên phải chạy trong **vùng đặc quyền hạn chế**.
- Không publish dataset trước khi có **privacy gate** và **quality gate**.
- Không chỉ xóa bảng test; phải kiểm tra **snapshots, OSS exports, logs, caches và CI artifacts**.
- Mỗi tập dữ liệu nên có owner, version, mục đích, nguồn, thời gian tạo và thời điểm hết hạn.

### 3.1. Các môi trường và độ tin cậy

| Môi trường | Dữ liệu phù hợp | Quyền | Giới hạn |
| --- | --- | --- | --- |
| **Local/dev** | 100% synthetic hoặc fixtures đã chứng minh an toàn | Developer theo project | Không truy cập raw production |
| **CI/unit tests** | Synthetic deterministic nhỏ | Automation identity | Không gửi kết nối/notification thật |
| **Integration/staging** | Synthetic thực tế hoặc static-masked subset được duyệt | QA/service accounts | Private VPC, TTL, kiểm tra outbound |
| **Performance** | Dataset giả có cardinality/skew/size tương đương | Performance team | Rate limits, chống tác động production |
| **Incident investigation** | Dữ liệu tối thiểu, truy cập đặc biệt được duyệt | On-call có kiểm soát | Audit, hạn sử dụng ngắn, không export tùy ý |
| **Production** | Dữ liệu thật theo mục đích hợp lệ | Accounts phục vụ business | Không dùng làm sandbox để thử destructive tests |

Một clone đã che tốt vẫn có thể rủi ro nếu chứa mô hình hành vi nhạy cảm hoặc liên kết định danh; môi trường nhận vẫn cần bảo mật.

## 4. Phân loại dữ liệu: field nào phải xử lý?

Không thể che mọi cột chỉ dựa trên tên field. Một cột **note** có thể chứa số điện thoại viết tự do; một JSON payload có thể chứa cả định danh và bí mật. Cần kết hợp:
- **Metadata/schema scanning:** tên cột, data types, labels.
- **Content inspection/sampling:** phát hiện email/phone/ID patterns.
- **Business context:** tổ hợp order_id, merchant_id, timestamp có khả năng liên kết danh tính.
- **Security review:** đánh giá dữ liệu đặc thù ngành và nguồn bên ngoài.

### 4.1. Ma trận phân loại minh họa

| Lớp logic | Ví dụ | Mặc định khi đưa vào test |
| --- | --- | --- |
| Công khai | Tên danh mục hàng công khai | Có thể giữ nếu không kèm metadata nội bộ |
| Nội bộ | ID SKU, trạng thái đơn, cấu hình không bí mật | Có thể giữ/sinh lại tùy mục đích |
| Cá nhân | Họ tên, email, phone, địa chỉ | Synthetic hoặc mask/tokenize |
| Nhạy cảm cao | ID document, thông tin tài chính, dữ liệu y tế | Không trích nếu không cần; ưu tiên synthetic |
| Bí mật truy cập | Password hash, API keys, refresh tokens, OTP | **Loại bỏ/đổi bằng giá trị giả không sử dụng được** |
| Dữ liệu kết hợp nhạy cảm | Birth date + locality + occupation + order history | Generalize/suppress/risk review cả tổ hợp |
| Tài liệu phi cấu trúc | Ảnh ID, file hợp đồng, ghi chú support | Xóa/thay synthetic; nếu cần thì redaction ảnh/text có kiểm chứng |

Đây là các **lớp tự đề xuất cho bài học**, không phải tên level cố định của Alibaba Cloud.

### 4.2. Khác biệt giữa các hệ thống phân loại Alibaba Cloud

- **DMS:** trường nhạy cảm thường được phân thành **Low, Medium, High**, gắn quyền query/export/change và chính sách hiển thị.
- **DataWorks Data Security Guard:** có template phân loại nhiều level/category, có thể cấu hình cấp riêng theo nhu cầu.
- **DSC:** phân loại/tìm dữ liệu nhạy cảm trên cloud assets được ủy quyền, có templates và grade để đánh giá rủi ro.

**Không giả định level “High” trong DMS tự đồng bộ với cấp L8/L9 của DataWorks.** Nếu dùng nhiều sản phẩm, cần một **catalog chính sách trung tâm** và bảng mapping cấp nhạy cảm, đồng thời ghi rõ phạm vi bảo vệ của từng công cụ.

### 4.3. Dữ liệu nhạy cảm nằm cả ngoài DB

- **OSS:** CSV/XLSX exports, ảnh giấy tờ, invoices, attachments, JSON archives.
- **Log Service (SLS):** request/response headers, trace baggage và debug logs.
- **Message streams:** Kafka/MNS/EventBridge event payloads và DLQ.
- **CI/CD artifacts:** dataset dump, test report screenshots, HAR files.
- **Data warehouse:** MaxCompute/Hologres bảng staging, materialized copies.
- **Local systems:** notebooks, dev machines, support tickets.

Một inventory chỉ liệt kê ApsaraDB RDS và bỏ qua OSS/logs không đủ để khẳng định bộ dữ liệu test an toàn.

## 5. Các khái niệm masking cần phân biệt

| Thuật ngữ | Bản chất | Có thể khôi phục dữ liệu gốc? | Dùng cho |
| --- | --- | --- | --- |
| **Redaction** | Che/xóa một phần hoặc toàn giá trị | Không từ kết quả riêng lẻ; còn dấu vết nếu giữ prefix/suffix | UI/display |
| **Substitution** | Thay giá trị bằng từ điển/synthetic | Tùy có mapping không | Test names/addresses |
| **Pseudonymization** | Thay định danh bằng token có thể liên kết | Có thể nếu còn mapping/key; rủi ro liên kết vẫn có | Joins, consistency |
| **Tokenization** | Tách định danh ra vault/mapping bảo vệ, thay bằng token | Thường có thể qua vault có quyền | Dữ liệu cần map nhất quán |
| **Hashing/HMAC** | Ánh xạ sang digest (keyed nếu HMAC) | Digest không giải mã, nhưng có thể bị đoán/bruteforce nếu entropy thấp | Deterministic equality matching |
| **Encryption** | Mã hóa bằng khóa | Có, nếu có khóa | Lưu/truyền dữ liệu cần giải mã |
| **Generalization** | Giảm độ chi tiết, ví dụ tuổi theo nhóm | Không tái tạo trực tiếp, nhưng còn re-identification risk | Analytics/test phân bố |
| **Shuffling** | Hoán đổi giá trị giữa bản ghi | Có thể còn phân bố và leak liên kết | Một số thống kê |
| **Synthetic generation** | Sinh giá trị giả, không lấy record thật | Không liên quan bản gốc nếu độc lập thật sự | Dev/test an toàn hơn |
| **Anonymization** | Xử lý để cá nhân không còn nhận dạng theo tiêu chí đánh giá | Không thể khẳng định chỉ vì che một cột | Chia sẻ/analytics rủi ro thấp hơn |

### 5.1. Masking không mặc nhiên là anonymization

Một bản dữ liệu có email thay bằng dấu sao nhưng vẫn giữ postcode, nghề nghiệp, ngày sinh, lịch sử mua hiếm có thể bị tái định danh. **Pseudonymized data thường vẫn phải được bảo vệ như dữ liệu cá nhân**, vì vẫn có khả năng liên kết hoặc tái nhận dạng theo ngữ cảnh.

### 5.2. Encryption không thay static masking

Nếu clone test chứa ciphertext production và developer vẫn có KMS decryption permission, họ có thể giải mã dữ liệu thật. Một bản sao phù hợp test cần **giá trị mới không dẫn về cá nhân thật** hoặc một vùng token vault tách biệt theo phê duyệt, không chỉ encrypt toàn disk.

### 5.3. Hash không salt hoặc hash một email dễ đoán

Email, phone, ID có không gian giá trị đoán được. SHA-256(email) không đảm bảo anonymity: kẻ tấn công có thể hash các email khả dĩ để so khớp. Với equality matching có thể dùng **HMAC khóa bí mật** quản lý riêng bằng KMS/vault, nhưng token determinism vẫn lộ tương quan và tần suất, và cần đánh giá nguy cơ re-identification.

### 5.4. Che ở UI không đủ cho staging database

Dynamic masking tại trang query có thể làm developer thấy **a***@example** nhưng table nguồn vẫn chứa email thật. Nếu developer/app kết nối DB trực tiếp bằng driver không đi qua masking layer thì **policy hiển thị của công cụ UI có thể không áp dụng**.

Muốn có **bản sao test có thể sử dụng bởi nhiều ứng dụng**, cần **static sanitization vào destination riêng**, rồi xác minh dataset đó không còn các trường nhạy cảm có thể lộ.

## 6. Static masking và dynamic masking trên Alibaba Cloud

### 6.1. So sánh kỹ thuật

| Tiêu chí | Static masking | Dynamic masking |
| --- | --- | --- |
| Thời điểm | Trước khi publish/sao chép sang target | Khi query/display/API xử lý |
| Dữ liệu đích | Giá trị đã được biến đổi và lưu mới | Dữ liệu gốc có thể vẫn còn nguyên |
| Bảo vệ khi dev DB access trực tiếp | Có thể, nếu chỉ được cấp quyền vào bản đã mask | **Không mặc định** |
| Phù hợp | Tạo staging/test data, chia sẻ subset | SQLConsole, BI, data preview, API response |
| Giữ FK/joins | Cần thuật toán determinism/mapping | Dữ liệu gốc không đổi nên joins trong nguồn thường giữ |
| Rollback | Chạy lại từ source được bảo vệ/staging | Thay policy hiển thị |
| Rủi ro | Bỏ sót cột/dữ liệu nhúng, quên dọn bản trung gian | Bypass endpoint/allowlist/privilege |
| Công cụ | DSC static task, DataWorks Data Integration, pipeline riêng | DMS masking, DataWorks query/engine layer, DSC API |

### 6.2. DSC static masking

Theo tài liệu **Data Security Center (DSC), cập nhật 20/06/2026**:
- Có thể tạo task dùng nguồn RDS, PolarDB/PolarDB-X, OceanBase, MaxCompute, AnalyticDB MySQL, tự quản trị trên ECS và các file cấu trúc CSV/TXT/XLS/XLSX ở OSS/local theo giới hạn.
- Cấu hình **data source, masking rules, destination và lịch chạy**.
- Output đã mask được lưu vào bảng/file đích; **source không bị sửa** theo FAQ sản phẩm.
- Dynamic masking của DSC khác: **API ExecDatamask** nhận JSON dữ liệu và ruleList; không nên nhầm với việc tự động chặn mọi driver query vào RDS.

**Chú ý:** Loại source, định dạng output OSS và region có những giới hạn khác nhau ở tài liệu 2026. Đừng lấy một ví dụ được hỗ trợ trên RDS làm bảo đảm mọi instance MongoDB, Redis, Hologres hoặc OceanBase Marketplace đều dùng static task như nhau.

### 6.3. DataWorks Data Security Guard

Theo tài liệu 2026, DataWorks có:
- Phát hiện, phân loại sensitive fields.
- **Dynamic masking** ở Data Studio/Data Map, Data Analysis, MaxCompute/Hologres engine layer theo scenario.
- **Static masking** trong **Data Integration**, ghi kết quả đã mask sang đích.
- Allowlist để cấp quyền xem nguyên văn trong các trường hợp phù hợp.
- Risk detection, audit và watermarking/data tracing.

Đối với **DataWorks Data Security Guard masking management**, tài liệu 23/06/2026 yêu cầu **Professional Edition trở lên** ở tính năng mô tả và phải bật lựa chọn masking query results tại workspace cho các scenario trang hiển thị; engine-level MaxCompute có điều kiện khác. Các gói/cơ chế bảo mật mới tháng 10/2026 có thể nêu hỗ trợ khác theo edition/region. **Xác minh đúng phiên bản tính năng, edition, region và compute engine; không suy ra mọi môi trường DataWorks được masking toàn bộ.**

### 6.4. DMS field sensitivity và masking

**Data Management (DMS)**:
- Quản lý Low/Medium/High field levels.
- Phân quyền **Query, Export, Change**.
- Có thể hiển thị ciphertext hoặc masked value trong DMS SQLConsole khi không có quyền plaintext.
- Có approval, owner, expiry và revoke cho quyền nhạy cảm.

**Giới hạn:** Theo DMS docs 28/03/2026, field sensitivity controls áp dụng cho DB kết nối **qua DMS hoặc DMS proxy**, không tự bảo vệ ứng dụng third-party truy cập trực tiếp database. Do đó **DMS masking không phải là giải pháp duy nhất để biến production clone thành dataset an toàn**.

## 7. DMS Test Data Generation: cách tạo dữ liệu giả có kiểm soát

Tài liệu DMS **20/06/2026** mô tả:
- Dùng **Database Development → Environment Construction → Test Data Generation** trong DMS 5.0.
- Chọn database/table, thuật toán cho từng cột, số bản ghi và conflict handling.
- Tạo ticket, xét duyệt trước khi sinh và ghi vào database đích.
- Các nhóm thuật toán gồm **random, custom, enumeration**.
- Tạo **một bảng tại một thời điểm**.
- Một task tối đa **1 triệu rows**; DMS có throttle để hạn chế quá tải.
- Hỗ trợ một danh sách DB engine xác định (MySQL, SQL Server, PostgreSQL, MariaDB và một số các dịch vụ tương thích/edition); **không suy rằng MongoDB hoặc mọi NoSQL engine đều nằm trong danh sách**.

### 7.1. Ba thuật toán

| Thuật toán DMS | Ví dụ | Dùng khi |
| --- | --- | --- |
| **Random** | Số trong khoảng, chuỗi độ dài xác định, thời điểm ngẫu nhiên | Cần nhiều giá trị/độ đa dạng |
| **Custom** | Tên giả, khu vực giả, thuộc tính mô phỏng | Test định dạng/semantic fixtures |
| **Enumeration** | CREATED/PAID/SHIPPED/CANCELED | Cần trạng thái theo danh sách hợp lệ |

**Lưu ý:** “Random” có thể tạo phân phối đều và bỏ qua skew; load test cần phân phối có chủ đích, không chỉ sinh 1 triệu records rồi coi là đại diện production.

### 7.2. Quy trình tạo dữ liệu synthetic bằng DMS

1. Tạo **sandbox database** và bảng đích, không chọn production.
2. Cấp tài khoản DMS theo quyền tối thiểu và kiểm tra approval workflow.
3. Mở **Database Development → Environment Construction → Test Data Generation**.
4. Chọn bảng, cột và thuật toán theo test requirements.
5. Đặt số rows không vượt giới hạn task; xem conflict policy.
6. Với cột PK, chọn unique/sequential algorithm phù hợp.
7. Với status, dùng enumeration giá trị domain hợp lệ.
8. Gửi ticket và để DBA/approver được giao duyệt.
9. Sau khi chạy, kiểm tra constraints, data distribution, query patterns.
10. Ghi dataset ID/version và TTL; dọn staging khi xong.

### 7.3. Một bảng mỗi lần tạo: phải tự xử lý quan hệ

DMS có thể sinh customers, orders, order_items ở **các task khác nhau**. Điều này không tự giữ khóa ngoại, trạng thái chuyển tiếp hoặc business total. Cần orchestrate:
- Sinh customers trước.
- Sinh orders với FK tham chiếu customers thật trong sandbox.
- Sinh order_items theo orders.
- Sinh payments/mock state transitions.
- Chạy FK/invariant checks trước khi publish.

### 7.4. Conflict handling có thể phá dữ liệu cũ

DMS có lựa chọn **Skip** hoặc **Replace** khi gặp PK/unique conflict. Nếu chọn Replace trên bảng không phải sandbox riêng, có thể ghi đè dữ liệu sẵn có. **Chỉ chạy trên target riêng có thể xóa/tạo lại và được duyệt**, không dùng ticket sinh test data vào production.

## 8. Chọn chiến lược tạo dữ liệu

### 8.1. Quy trình quyết định

~~~mermaid
flowchart TD
    A["Cần dữ liệu để test"] --> B{"Chỉ cần logic/schema/edge cases?"}
    B -->|Có| C["Synthetic fixtures / DMS generation"]
    B -->|Không| D{"Cần phân phối/correlation gần production?"}
    D -->|Có| E["Synthetic statistical model trước"]
    D -->|Không| C
    E --> F{"Synthetic đủ để phát hiện lỗi?"}
    F -->|Có| C
    F -->|Không| G["Duyệt controlled masked subset"]
    G --> H["DSC/DataWorks static mask trong trusted zone"]
    H --> I["Privacy + quality validation"]
    I --> J{"Pass?"}
    J -->|Có| K["Publish non-prod dataset TTL"]
    J -->|Không| L["Quarantine/reject, không publish"]
    C --> K
~~~

### 8.2. Ma trận lựa chọn

| Mục đích | Giải pháp nên thử trước | Khi cần nâng cấp |
| --- | --- | --- |
| Unit tests, CI | Synthetic deterministic nhỏ | Thêm edge-case fixtures |
| API contract/integration | Synthetic liên kết FK, payload patterns | Masked subset nếu gặp lỗi dữ liệu thực khó tái hiện |
| UX demo | Fake names/emails/addresses rõ là giả | Không nên dùng sản phẩm ghi danh tính thật |
| Performance throughput | Synthetic có đúng skew, size, indexes | Masked subset đã duyệt nếu phân phối khó mô phỏng |
| Security/privacy regression | Fixtures gồm ví dụ định dạng và pattern nhạy cảm **giả** | Chạy DLP scan trên dataset trước publish |
| Data science accuracy | Synthetic/generative model được đánh giá disclosure risk | Dataset aggregate/de-identified có phê duyệt và review |
| Reproduce production defect | Tái tạo **tối thiểu một hoặc vài hồ sơ giả** từ mô tả lỗi | Masked subset có owner/expiry nếu cần |

Một “synthetic model” học từ dữ liệu thật có thể **ghi nhớ/nhả lại bản ghi nhạy cảm**; cần đánh giá membership/privacy leakage, không coi mọi dữ liệu do generative model sinh là không nhạy cảm.

## 9. Dataset contract: yêu cầu nào phải được bảo toàn?

Trước khi masking hoặc sinh data, viết một **dataset contract**:

| Thuộc tính | Ví dụ yêu cầu test |
| --- | --- |
| Schema | Giữ tên bảng, types, NULLability, indexes/FK |
| Cardinality | 20.000 customers, 150.000 orders, 300.000 order_items |
| Uniqueness | Mỗi customer_id duy nhất, mỗi external_order_id không trùng |
| Relationships | orders.customer_id FK hợp lệ, items.order_id tồn tại |
| Business invariants | sum(line_amount) = order_amount theo cách tính đã định |
| Status transitions | CREATED → PAID → SHIPPED; CANCELED không được SHIPPED |
| Time distribution | Peak 12–14h, có events đến muộn và ngày lễ giả lập |
| Skew | 5% customers tạo 50% orders, merchant VIP có tải cao |
| NULL distribution | 8% shipping_note null, 12% optional phone null |
| Locales | UTF-8, Unicode tiếng Việt, timezone ICT và UTC |
| Sensitive data | Email/phone/ID/secret không được xuất hiện nguyên gốc |
| Privacy risk | Ngăn singleton/rare combinations và PII in free text |
| Retention | 7 ngày sau test hoặc theo chính sách đã duyệt |
| Approval | Dataset owner, security approver, audit reference |

**Ví dụ là mục tiêu thiết kế**, không phải ngưỡng mặc định của Alibaba Cloud hay luật bắt buộc. Quan trọng là có thể kiểm chứng bằng truy vấn và test, thay vì “đã mask rồi chắc an toàn”.

## 10. Giữ tính toàn vẹn quan hệ qua nhiều bảng

Một dữ liệu customer xuất hiện ở:
- customers.id / email.
- orders.customer_id.
- shipping_addresses.customer_id.
- customer_support.customer_id.
- analytics.customer_id.

Nếu mỗi bảng dùng random replacement khác nhau, JOIN và FK sẽ hỏng.

### 10.1. Nguyên tắc deterministic mapping

Một phép biến đổi có thể dùng:

\[
Token = \operatorname{HMAC}_{K}(namespace\mathbin{\|}value)
\]

Với cùng khóa K, namespace và value đã chuẩn hóa, token ổn định; nhưng **K phải được quản lý tách khỏi dataset**. HMAC không tự biến dữ liệu thành anonymous nếu có khả năng link hoặc mapping/token vault.

### 10.2. Không nên thay PK số trực tiếp bằng hash chuỗi

Nếu database cần customer_id BIGINT:
- HMAC digest dạng hex không khớp kiểu BIGINT.
- Cắt digest thành vài chữ số có nguy cơ collision.
- Mã hóa các số giữ format bằng FPE có giới hạn và không tự bảo đảm uniqueness.
- Nếu ID có semantics business khác, transform có thể phá FK.

Một phương án dễ kiểm soát hơn là **bảng ánh xạ tạm trong vùng bảo vệ**:

| Source customer_id (chỉ trong vùng tin cậy) | Synthetic customer_id |
| --- | --- |
| 101 | 900001 |
| 102 | 900002 |
| 103 | 900003 |

Đây là dữ liệu giả minh họa. Gán unique surrogate IDs một lần, rồi dùng cùng mapping cho **mọi bảng con**; chỉ publish synthetic_customer_id, **không publish mapping gốc**. Mapping cần TTL, access audit và hủy có thể xác minh sau khi dùng.

### 10.3. Quy trình chuyển quan hệ

~~~mermaid
flowchart LR
    SRC["Protected source customer/order/items"] --> MAP["Trusted mapping workspace"]
    MAP --> C["Masked customer with synthetic customer_id"]
    MAP --> O["Masked order with synthetic customer_id"]
    MAP --> I["Masked item with synthetic order_id"]
    C --> FK["FK & uniqueness validation"]
    O --> FK
    I --> FK
    FK --> Q{"Privacy + referential PASS?"}
    Q -->|Có| DST["Publish staging database"]
    Q -->|Không| HOLD["Quarantine and fix transformation"]
~~~

### 10.4. Deterministic masking có thể lộ thống kê

Nếu cùng email luôn thành cùng token, người phân tích có thể suy ra một người có 50.000 đơn dù không biết tên; kết hợp với public information vẫn có rủi ro. Cần cân bằng:
- Giữ linkability **trong đúng phạm vi cần test**, không qua nhiều dataset khác nhau.
- Dùng namespace/key khác nhau theo dự án khi không cần JOIN xuyên dự án.
- Generalize hoặc suppress các nhóm đặc biệt nhạy cảm.
- Tách mapping vault, quản lý quyền/rotation và retention.
- Đánh giá de-identification ở **mức bảng liên kết**, không chỉ một trường.

## 11. Chọn thuật toán theo kiểu dữ liệu

| Field | Điều cần giữ | Biện pháp minh họa | Tránh |
| --- | --- | --- | --- |
| customer_id (PK/FK) | Uniqueness + relationships | Surrogate mapping trong trusted zone | Random độc lập mỗi bảng |
| name | Unicode, độ dài, NULL | Synthetic names từ danh sách giả | Giữ tên thật có sẵn |
| email | Unique, format, test deliverability | **user0001@example.invalid** | Email thật hoặc domain gửi mail được |
| phone | NULLability, format theo trường hợp test | Token không thể gọi, hoặc số test được cấp bởi môi trường thử | Số điện thoại thật hay số có thể gọi bất kỳ |
| national_id | Length/checksum validation | Synthetic theo quy tắc test, không thuộc cá nhân | Copy giá trị thật, che 1 ký tự |
| address | Region/country/timezone nếu cần | Synthetic/generalized địa chỉ | Giữ số nhà + tọa độ chính xác |
| birthday | Age distribution | Age band / shift theo người | Giữ ngày sinh thật cùng postcode |
| order_amount | Sum/percentiles | Sinh theo phân phối, giữ arithmetic invariants | Random mỗi line gây lệch totals |
| payment token | Không sử dụng được | Replace với sandbox token theo PSP | Cấu hình token production |
| password hash | Test login flow | Reset toàn bộ sang hash test-user credentials | Copy hash production |
| API key/OTP/refresh token | Không thể gọi production | NULL/placeholder/revoked test token | Kể cả encrypted secret thật |
| free_text | Hỗ trợ UI/search không lộ PII | Synthetic text, scanner sau transform | Chỉ regex email, bỏ ID ẩn |
| OSS invoice/image | File type/size nếu test | Synthetic document/object | URL OSS thật hoặc ảnh chứng từ thật |
| event metadata | Order, status, timestamp | Retain statistical patterns phù hợp | Lộ user agent/IP/location định danh |

### 11.1. Dữ liệu format-preserving có thể vẫn nhạy cảm

Giữ 4 số cuối thẻ hoặc 3 chữ số đầu phone có thể vô tình làm dữ liệu liên kết lại được. **FPE/format-preserving transforms** bảo toàn shape nhưng không đảm bảo dataset đã anonymous; phải đánh giá domain, key vault, lookup patterns và kiểm soát quyền.

### 11.2. Tự động gửi thông báo là rủi ro vận hành

Staging dù dùng fake email vẫn có thể gọi SES/DirectMail, SMS, push, webhook hoặc payment provider thật. Cần:
- **Disable outbound egress** hoặc route mọi thông báo đến mail sink/mock server.
- Thay SMTP/SMS/payment credentials bằng sandbox credentials.
- Tắt scheduler/worker tự động trừ khi được bật có chủ đích.
- Chặn domain/phone không phải test allowlist.
- Kiểm tra cả **dead-letter replay**, retry và webhook destinations.

Masking dữ liệu **không thay thế việc cách ly tác động ngoài hệ thống**.

## 12. Bảo toàn thống kê khi thử hiệu năng

Synthetic data quá đơn giản khiến performance benchmark lạc quan:
- Không có hot merchant.
- Mọi order có một item.
- Không có NULL/Unicode/long text.
- Không có dữ liệu cũ/partition skew.
- Mọi index vừa cache RAM.
- Không có conflict/deadlock hoặc late messages.

### 12.1. Các thuộc tính nên mô phỏng

- **Distribution:** số đơn/khách, amount, thời gian, trạng thái.
- **Correlations:** khách VIP đặt nhiều hơn, đơn nhiều items có total cao hơn.
- **Skew:** 1–10% keys nhận phần lớn reads/writes, theo mô hình thật.
- **Cardinality:** số distinct user/product/merchant IDs.
- **Temporal:** spike vào giờ sale, end-of-month batch, event đến muộn.
- **Shape:** JSON nested, độ dài text, số line items.
- **Index/cache:** tỷ lệ hot vs cold data, fragmentation, bloat.
- **Errors:** constraint violations, optimistic locking conflicts và repeated events.

### 12.2. Đừng so trực tiếp một triệu rows synthetic với một triệu rows production

Kích thước rows, index size, key distributions, access patterns có thể khác. Một benchmark hợp lệ cần ghi:
- Number of rows và bytes.
- Unique key cardinality.
- FK distributions.
- Query mix, read/write ratio.
- Instance specs/region/network.
- p50/p95/p99 và errors.
- Storage/index footprint.
- Concurrency và time window.

### 12.3. Bài toán mẫu

Giả sử 100.000 orders:
- 5% customers tạo 45% orders.
- 2% orders có trên 10 line items.
- 8% notes NULL.

Nếu bộ sinh test tạo đều mỗi customer một order và mỗi order hai items, nó **không tái hiện** hotspot và join explosion. Cần thêm nhóm VIP, distribution có đuôi dài và fixture riêng cho đơn rất lớn.

## 13. Kiến trúc Alibaba Cloud cho môi trường test an toàn

~~~mermaid
flowchart TD
    subgraph PROD["Account/VPC production - restricted"]
      DB["RDS / PolarDB / OceanBase"]
      OBJ["OSS raw invoices/exports"]
    end
    DB --> AUTH["Approved secure extraction"]
    OBJ --> AUTH
    AUTH --> MASK["DSC/DataWorks static masking trong trusted processing zone"]
    MASK --> GATE["Privacy + integrity + side-effect gates"]
    GATE -->|PASS| DST["Non-prod account/VPC: test RDS/OSS"]
    GATE -->|FAIL| QUAR["Quarantine và xóa bản nháp"]
    SYN["DMS synthetic data generation"] --> DST
    DST --> APP["ACK/ECS staging apps"]
    APP --> MOCK["Mock payment/email/SMS destinations"]
    AUDIT["RAM/KMS/Cloud Config/SLS audit"] -.-> AUTH
    AUDIT -.-> MASK
    AUDIT -.-> DST
~~~

**Mô hình trên là kiến trúc đề xuất**, không phải một workflow tự động có sẵn chỉ bằng cách bật Data Security Center.

### 13.1. Vùng xử lý đặc quyền

Trusted processing zone phải:
- Dùng RAM roles/service principals tối thiểu, tách quyền read nguồn và write đích.
- Dùng VPC/private network và encryption in transit.
- Không có broad public network egress.
- Chạy transformation trên compute/pipeline được kiểm soát.
- Cấm debug logs in giá trị gốc.
- Có encryption at rest và quyền KMS cần thiết.
- Hủy temp files/staging copies sau validation.
- Ghi audit metadata về job, không ghi plaintext PII.

### 13.2. Destination không được cùng bảng production

Static task nên ghi sang **destination database/table/bucket riêng**; không overwrite source. Khi dùng DSC, tài liệu nêu **source giữ nguyên**, destination là tài nguyên do bạn chỉ định; account dùng kết nối đích cần quyền write phù hợp.

Tách bằng account/VPC, least privilege và định danh environment rõ ràng giúp hạn chế chuyện một operator chọn nhầm production trong task generation.

### 13.3. Namespace/tenant isolation

Nếu ứng dụng SaaS có nhiều merchants:
- Test dataset phải giữ merchant-scoped access controls.
- Không để tenant A truy vấn được tenant B chỉ vì ID đã bị pseudonymized.
- Cross-tenant assertions cần được thử.
- Dataset owner/approver cần biết những tenants nào được mô phỏng.
- Privacy test không chỉ kiểm email; còn kiểm object metadata, search index và cached data.

## 14. Rủi ro tái định danh và dữ liệu kết hợp

**Re-identification** là tìm ra một người dù trực tiếp name/email đã bị thay. Các “quasi-identifiers”:
- Birth year hoặc age band.
- Thành phố nhỏ, vùng dân cư hiếm.
- Ngày đặt hàng hoặc địa điểm giao hiếm.
- Nghề nghiệp hoặc bệnh lý đặc trưng.
- Lịch sử hàng hóa và thời gian sự kiện.

### 14.1. Ví dụ liên kết dữ liệu

Dataset test hiển thị:

| Anonymous customer | Age | District | Purchase date | Product |
| --- | --- | --- | --- | --- |
| T-001 | 46 | Quận giả A | 2026-10-11 | Sản phẩm phổ biến |
| T-002 | 97 | Xã giả B | 2026-10-12 | Sản phẩm rất hiếm |

Mặc dù tên đã bị bỏ, hàng thứ hai có thể dễ được suy đoán khi kết hợp thông tin bên ngoài. Số liệu/địa danh là **giả lập**. Đừng cho rằng “đã xóa email nên không thể biết là ai”.

### 14.2. K-anonymity là gợi ý đánh giá, không chứng nhận

Khái niệm **k-anonymity** nói rằng mỗi nhóm có tổ hợp quasi-identifiers giống nhau cần có ít nhất k records trong dữ liệu được công bố. Tuy nhiên, k-anonymity không bảo vệ khỏi tất cả attribute disclosure, linking, differencing hoặc side-information attacks.

Một kiểm tra mô hình:

\[
k_{\min}=\min_{g\in Groups}\operatorname{count}(g)
\]

Với key nhóm (age_band, region), nếu nhóm nhỏ nhất chỉ có một record, cần generalize/suppress trước khi chia sẻ. **Không chọn k=5 hay 10 như một “chuẩn pháp lý” áp dụng mọi tình huống**; đánh giá rủi ro phụ thuộc ngữ cảnh, mục đích và khả năng công khai.

### 14.3. Differential privacy không phải “bật thêm hash”

Nếu xuất thống kê tổng hợp, **differential privacy** là một cách giới hạn ảnh hưởng của một cá nhân trong kết quả công bố bằng cơ chế nhiễu và privacy budget phù hợp. Nhưng:
- Không thể áp một con số epsilon bừa bãi cho tất cả queries.
- Nhiều lần xuất thống kê sẽ tiêu hao privacy budget.
- Không biến một dataset nguyên bản thành an toàn chỉ bằng noise trên một cột.
- Cần đội ngũ có chuyên môn để thiết kế và xác minh.

Đối với dev/test thông thường, **synthetic fixtures + static masking + kiểm soát truy cập + xóa đúng hạn** thường là lựa chọn dễ vận hành hơn việc triển khai một hệ thống DP phức tạp.

## 15. Pipeline chia sẻ dữ liệu thử nghiệm: quản trị từng bước

### 15.1. Yêu cầu đề xuất

Một yêu cầu test data nên nêu:
- Owner, project, environment, ticket/change request.
- Mục đích: integration/performance/incident reproduction.
- Scope: bảng, cột, partition, date range, số dòng.
- Nguồn: RDS/OSS/MaxCompute và region.
- Các field sensitivity tags.
- Masking algorithm/version và key policy.
- Destination VPC/account/bucket/database.
- Role được phép truy cập, thời gian hết hạn, xóa/logging.
- Các test gates phải đạt trước khi cấp cho nhóm QA.

### 15.2. Chuỗi kiểm soát

1. **Phân loại** dữ liệu và duyệt nhu cầu trích thật.
2. **Giảm dữ liệu**: chọn subset/cột tối thiểu ngay từ source.
3. **Vùng tin cậy**: trích/transform trong môi trường được bảo vệ.
4. **Static mask** tất cả PII, secrets, semi-structured/free-text/attachments theo quy tắc.
5. **Giữ quan hệ**: PK/FK/unique, domain constraints, business totals.
6. **Quét lại** bằng detection rules và custom privacy tests.
7. **Review re-identification risk**, đặc biệt đối với records hiếm.
8. **Chặn side effects**: không để dev instance gửi email/tokens/payment production.
9. **Publish** chỉ sau tất cả gates PASS, ghi dataset version/hash của artifact sanitized.
10. **Lease TTL và cleanup** bằng job định kỳ, thu hồi quyền, ghi audit.
11. **Cập nhật schema/rules** khi source thêm field mới.
12. **Lập incident response** nếu phát hiện bất kỳ bản sao chứa dữ liệu gốc.

### 15.3. Không ghi PII vào audit manifest

Một manifest có thể lưu:
- Dataset ID, source table IDs, masking rule IDs, record counts.
- Approval/ticket number, run time, output location, schema fingerprint.
- Result của privacy scan, FK check và quality check.
- Expiry date, cleanup status và responsible team.

**Không lưu giá trị email/phone, mapping source↔target hoặc bí mật HMAC trong manifest**. Tránh log query parameters/raw failed records chứa PII.

## 16. Thực hành dữ liệu synthetic: schema, khóa ngoại và test invariants

Ví dụ này sử dụng **RDS MySQL 8 sandbox**. Nó **không lấy dữ liệu từ production**, không chứa email hay số điện thoại có thể liên lạc thật và không yêu cầu thông tin định danh cá nhân.

### 16.1. Tạo schema trong database sandbox

~~~sql
-- CHỈ chạy trên một database testlab đã tách riêng.
-- Không chạy CREATE/DROP/DELETE trên production.
CREATE TABLE qa_customers (
    customer_id BIGINT NOT NULL PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(40),
    region_code VARCHAR(20) NOT NULL,
    created_at DATETIME NOT NULL
);

CREATE TABLE qa_orders (
    order_id BIGINT NOT NULL PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    amount_minor BIGINT NOT NULL,
    created_at DATETIME NOT NULL,
    CONSTRAINT fk_qa_orders_customer
        FOREIGN KEY (customer_id) REFERENCES qa_customers(customer_id)
);

CREATE TABLE qa_order_items (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INT NOT NULL,
    unit_price_minor BIGINT NOT NULL,
    PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_qa_item_order
        FOREIGN KEY (order_id) REFERENCES qa_orders(order_id)
);
~~~

Schema nhằm minh họa **quan hệ**. Một thiết kế production có thể có validation cho status, CHECK constraints, bảng payment, multi-currency và thông tin thuế khác. Dùng BIGINT ở đơn vị tiền nhỏ nhất thay vì FLOAT để kiểm tra arithmetic invariants.

### 16.2. Sinh dữ liệu hoàn toàn giả

~~~sql
INSERT INTO qa_customers
    (customer_id, display_name, email, phone, region_code, created_at)
VALUES
    (900001, 'Khach Hang Thu Nghiem A',
     'test0001@example.invalid', 'TEST-PHONE-0001', 'TEST-REGION-A',
     '2026-11-01 08:00:00'),
    (900002, 'Khach Hang Thu Nghiem B',
     'test0002@example.invalid', NULL, 'TEST-REGION-B',
     '2026-11-01 09:00:00');

INSERT INTO qa_orders
    (order_id, customer_id, status, amount_minor, created_at)
VALUES
    (700001, 900001, 'PAID', 250000, '2026-11-02 10:00:00'),
    (700002, 900002, 'CREATED', 120000, '2026-11-02 11:00:00');

INSERT INTO qa_order_items
    (order_id, line_no, sku, quantity, unit_price_minor)
VALUES
    (700001, 1, 'TEST-SKU-A', 2, 100000),
    (700001, 2, 'TEST-SKU-B', 1,  50000),
    (700002, 1, 'TEST-SKU-C', 1, 120000);
~~~

**example.invalid** là domain không dành cho gửi email thật. Phone có tiền tố **TEST-PHONE** không thể dùng như số gọi thật. Trong bài test **định dạng số điện thoại cụ thể**, dùng các dải/test numbers do hệ thống/nhà cung cấp test cấp hoặc validation mocks, không tự sinh số có thể thuộc người thật.

### 16.3. Kiểm tra toàn vẹn quan hệ

~~~sql
-- Orphan orders: kỳ vọng 0.
SELECT COUNT(*) AS orphan_orders
FROM qa_orders o
LEFT JOIN qa_customers c ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;

-- Orphan order items: kỳ vọng 0.
SELECT COUNT(*) AS orphan_items
FROM qa_order_items i
LEFT JOIN qa_orders o ON o.order_id = i.order_id
WHERE o.order_id IS NULL;

-- Số tiền của order phải bằng tổng giá dòng.
SELECT o.order_id, o.amount_minor,
       SUM(i.quantity * i.unit_price_minor) AS calculated_minor
FROM qa_orders o
JOIN qa_order_items i ON i.order_id = o.order_id
GROUP BY o.order_id, o.amount_minor
HAVING o.amount_minor <> SUM(i.quantity * i.unit_price_minor);
~~~

Kỳ vọng truy vấn cuối không trả row. Nếu có nhiều currencies, discounts hoặc refunds, business invariant cần điều chỉnh, không máy móc so bằng cách này.

### 16.4. Kiểm tra domain giả và NULL

~~~sql
-- Một kiểm tra đơn giản cho bộ dữ liệu demo, không phải PII scanner.
SELECT COUNT(*) AS unexpected_email_domain
FROM qa_customers
WHERE email NOT LIKE '%@example.invalid';

SELECT COUNT(*) AS unexpected_phone
FROM qa_customers
WHERE phone IS NOT NULL AND phone NOT LIKE 'TEST-PHONE-%';

SELECT status, COUNT(*) AS order_count
FROM qa_orders
GROUP BY status;
~~~

Kiểm tra bằng regex/domain chỉ xác nhận **fixture convention**, không chứng minh dataset không có PII trong tên, ghi chú, JSON hoặc tệp đính kèm. Cần dùng classifier và privacy scan riêng cho dữ liệu xuất từ production.

## 17. Pseudonymization ổn định và bí mật khóa

Đôi khi một entity ID cần được đổi ổn định giữa nhiều bảng để phục vụ JOIN. Có hai nhóm cách:

1. **Surrogate mapping table**: cấp số fake duy nhất cho mỗi source ID trong vùng bảo vệ rồi thay đồng bộ ở bảng con.
2. **Deterministic keyed token**: ví dụ HMAC-SHA256 với namespace và khóa bí mật khi output type/length cho phép.

### 17.1. Ví dụ Python chỉ để giải thích thuật toán

~~~python
# PSEUDOCODE MINH HỌA Ý TƯỞNG, KHÔNG CHẠY TRONG BÀI NÀY.
# Không log input, output mapping hoặc secret thật.
import hmac
import hashlib
import os

def pseudonymize(source_id: str, namespace: str) -> str:
    key = os.environ["MASKING_HMAC_SECRET"].encode("utf-8")
    normalized = source_id.strip()
    payload = (namespace + ":" + normalized).encode("utf-8")
    digest = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return "p_" + digest  # HMAC không phải anonymization.

# Ví dụ output trên các giá trị nguồn giả:
# pseudonymize("test-customer-1", "customer")
~~~

**Cảnh báo triển khai:** Ví dụ nhận key qua env cho dễ đọc; production nên dùng **KMS/Secrets Manager và cơ chế cấp quyền tạm**, không đưa key vào test dataset/log. HMAC không giải mã, nhưng người có key và tập input đoán được có thể tạo lại tokens, và deterministic tokens còn lộ linkability. Cần định nghĩa canonicalization rõ ràng (Unicode, case, khoảng trắng), tách namespace, rotation và chính sách retention.

### 17.2. Khi nào không dùng HMAC token trực tiếp?

- Source PK cần BIGINT, token trả string.
- Khuôn dạng email/phone/ID phải hợp lệ ở domain rules.
- Key space ngắn, truncate digest gây collision.
- Cần giữ order/range sorting; HMAC phá quan hệ thứ tự.
- Cần date-shifting giữ khoảng cách và business periods.
- Cần ràng buộc unique ở nhiều tables theo tên khác nhau.

Trong những trường hợp này, tạo **mapping vault giới hạn quyền** hoặc synthetic values theo generator có ràng buộc và collision checks.

### 17.3. Dùng cùng mapping cho bảng con

Nếu customers.id 101 → 900001:
- orders.customer_id=101 cũng → 900001.
- addresses.customer_id=101 cũng → 900001.
- support_tickets.customer_id=101 cũng → 900001.

Không publish mapping nguồn↔đích. Sau khi tất cả bản đích đạt kiểm tra FK/uniqueness, hủy mapping theo policy, lưu lại **chỉ kết quả đánh giá**.

### 17.4. Mã hóa định dạng và khả năng khôi phục

FPE hoặc token vault có thể giữ định dạng hoặc cho phép tra ngược. Nếu QA chỉ cần test import CSV/regex, **giá trị giả độc lập** thường an toàn hơn phương án có khả năng hồi phục định danh gốc. Chỉ chọn reversible tokenization khi có lý do nghiệp vụ rõ và quyền unmask tách biệt.

## 18. Thực hành DSC static masking: tạo bản sao đã xử lý

DSC là một công cụ phù hợp cho pipeline **static masking** nếu source, destination, region và định dạng được sản phẩm hỗ trợ.

### 18.1. Prerequisites

- Có quyền/ủy quyền để DSC quét/tác động trên nguồn đã phê duyệt.
- Source RDS hoặc structured file sandbox được hỗ trợ.
- Target table/bucket **riêng**, đã có quyền ghi cho DSC service connection.
- Định nghĩa sensitive fields và masking algorithm.
- Có owner/approver và audit record.
- Xác minh DSC feature/region/SKU/billing trước khi tạo tài nguyên.

Theo tài liệu **DSC 20/06/2026**, static masking task có input, masking rules, output và trigger schedule. Các định dạng OSS có khác biệt giữa vai trò source/destination; kiểm tra bảng hỗ trợ thực tế trước khi lập task.

### 18.2. Các bước cấu hình theo tài liệu

1. Vào DSC Console, chọn đúng region và data asset.
2. Ủy quyền nguồn database hoặc OSS cần bảo vệ.
3. Tạo **static masking task**.
4. Chọn source dataset ở phạm vi đã duyệt (bảng, partitions hoặc files).
5. Chọn columns, detection rules và masking algorithms.
6. Với customer_id/order_id, dùng transforms **giữ linkability theo rule/test requirement**; không chọn random mỗi bảng.
7. Chọn destination **khác source** trong staging/test zone.
8. Kiểm tra destination write permission; không cấp quyền DDL/DROP trên toàn account.
9. Test task với dữ liệu giả trước, xem preview/validation mà không log plaintext.
10. Chọn run manual/schedule theo yêu cầu; đặt owner và expiration.
11. Sau task PASS, chạy **privacy scan và FK/business validation độc lập**.
12. Publish dataset được kiểm duyệt, sau đó cleanup temp/intermediate outputs.

### 18.3. Bảo đảm source không bị thay

Tài liệu DSC FAQ 09/2026 cho biết static masking **đọc nguồn và ghi giá trị đã che sang đích**, không chỉnh dữ liệu gốc. Tuy nhiên sai sót operator vẫn có thể phát sinh khi chọn sai target hoặc quyền. Kiểm tra destination name, account, schema và environment **trước khi chạy**, không chỉ tin nhãn “static”.

### 18.4. Test negative trước khi chia sẻ

- Trường email nguồn giả xuất hiện ở target? → **FAIL**.
- Tất cả email target không có domain test? → FAIL theo contract.
- Bảng order thiếu customers FK? → FAIL.
- Mapping source→target bị đặt ở OSS public hoặc log? → FAIL.
- Tester truy cập được source VPC/DB bằng tài khoản test? → FAIL.
- Target còn production payment tokens/credentials? → FAIL.
- Một file export tạm chưa xóa sau publish? → FAIL.

Chỉ pass khi cả **privacy** lẫn **functional correctness** đạt.

## 19. Thực hành DataWorks Data Security Guard

Trong DataWorks, masking cần **scene/rule** cụ thể, không phải công tắc toàn dịch vụ.

### 19.1. Các bước từ tài liệu 2026

1. Mở **DataWorks → Data Governance → Security Center** của region phù hợp.
2. Truy cập **Data Security → Sensitive Data Management / Data Security Guard** theo UI được bật trên tenant.
3. **Rule Setting → Data classification grading** để thiết lập categories/levels.
4. Đặt **Sensitive Data Detection rules**, chạy detection và kiểm tra false positives/negatives.
5. **Rule Setting → Data Masking Management**.
6. Tạo **masking scenario**, chọn dynamic hoặc Data Integration static theo nhu cầu.
7. Tạo masking rule cho field type/classification.
8. Kiểm tra **allowlist/exemptions**; không cấp plaintext rộng.
9. Chuyển rule trạng thái **Active** (tài liệu nêu rule mới tạo mặc định chưa kích hoạt).
10. Test user không đặc quyền, user đặc quyền và ứng dụng không đi qua DataWorks.
11. Kiểm tra kết quả audit/risk monitoring, lưu rule version/owner.
12. Với **static Data Integration**: kiểm tra target dataset đã xử lý, không chỉ trang preview.

### 19.2. Hạn chế về engine và gói

Tài liệu 06/2026 về masking rule nêu phạm vi nhạy cảm/masking trong DataWorks Data Security Guard áp dụng các compute engines **EMR, MaxCompute, Hologres** theo scenario, và một số tính năng cần **DataWorks Professional Edition trở lên**. Một bộ tính năng bảo mật mới ở 10/2026 có điều kiện edition và region riêng. Vì vậy:
- Không tự giả định rule ở DataWorks sẽ che JDBC SELECT vào RDS do ứng dụng Spring Boot gọi trực tiếp.
- Không mặc định một rule engine-layer có tác động y hệt page display rule.
- Kiểm tra edition, region, workspace, scenario và engine trước khi triển khai.
- Với data test RDS/OSS, xem **DSC static** hoặc pipeline sanitization được ủy quyền phù hợp.

### 19.3. Tại sao allowlist phải hạn chế?

Allowlist có thể cho người được phép xem dữ liệu chưa che. Nếu thêm toàn bộ nhóm development vào allowlist thì rule gần như vô dụng trong mục tiêu test-data isolation. Dùng:
- Người duyệt được định danh.
- Thời hạn ngắn.
- Ticket justification.
- Audit theo user và asset.
- Thu hồi khi hết nhu cầu.

## 20. Thực hành DMS sensitive field management

DMS có hai việc khác nhau:
- **Test Data Generation** tạo giá trị giả vào database sandbox.
- **Sensitive field management** kiểm soát query/export/change và masking với database kết nối DMS.

### 20.1. Quy trình quản lý quyền

1. Đăng nhập DMS 5.0 có role DBA/admin/security admin.
2. Kích hoạt sensitive data protection cho instance được hỗ trợ.
3. Vào **Sensitive Data Assets / Sensitive Data List / Field Control** theo UI của phiên bản.
4. Phân loại field (Low/Medium/High).
5. Gán masking policy cho nhóm field.
6. Cấp **Query, Export hoặc Change** khi thực sự cần.
7. Xem xét lựa chọn user nhận **masked** hay **plaintext**.
8. Giới hạn expiry theo khoảng cần thiết; ghi ticket/approver.
9. Dùng user thường query qua DMS SQLConsole để kiểm tra masking.
10. Dùng user đặc quyền truy vấn theo quy trình kiểm soát, không export dữ liệu gốc ra non-prod.
11. Thu hồi quyền và kiểm tra export audit sau khi xong.

### 20.2. DMS không bảo vệ đường kết nối bypass

Theo DMS docs **28/03/2026**, field sensitivity/masking gắn với database **được quản lý qua DMS hoặc DMS proxy**. Một tài khoản JDBC trực tiếp vào RDS có quyền SELECT có thể đọc giá trị nguyên bản mà không đi qua UI/proxy rule. Cần DB least privilege, private network, masking static ở dataset non-prod và không cấp production credentials cho developer.

### 20.3. Permission kiểm soát lâu dài

Khi cấp quyền truy vấn field nhạy cảm cho incident investigator, hãy:
- Chỉ cấp đúng table/columns.
- Hạn chế đến vài giờ/ngày theo nhu cầu và khả năng UI.
- Không tự cấp Export nếu chỉ cần Query.
- Tránh grant cho wildcard roles.
- Có reviewer khác phê duyệt.
- Đối chiếu AccessTrail/SLS/DMS audit sau phiên.

## 21. OSS, file phi cấu trúc và dữ liệu trong logs

Một database đã mask email vẫn có thể lộ qua:
- **invoice PDF** đính kèm order.
- **Ảnh chứng minh thư** đặt ở OSS.
- **support chats** chứa địa chỉ, số tài khoản.
- **CSV export** nằm trong bucket pipeline.
- **application logs** chứa request/response JSON.
- **search index** lưu cache customer profile.
- **dead-letter queue** chứa event payload thật.

### 21.1. Với OSS structured exports

DSC static masking mô tả hỗ trợ các structured files như TXT/CSV/XLSX/XLS theo input scope; output format và target phải theo bảng hỗ trợ của phiên bản. Một pipeline tốt:
1. Inventory bucket/prefix và classification.
2. Scan sensitive fields trong file, bao gồm header/schema.
3. Mask file trong trusted zone.
4. Ghi sang bucket/prefix **test-sanitized** khác.
5. Đặt bucket **Block Public Access** hoặc chính sách tương đương được hỗ trợ, RAM policy tối thiểu.
6. Sử dụng encryption at rest/TLS và lifecycle TTL.
7. Re-scan output, kiểm tra file count, row count và schema.
8. Xóa temp/source export khỏi vùng test; giữ only approved outputs.

### 21.2. PDF, ảnh và văn bản tự do

Ảnh/scan chứng từ không thể được coi là an toàn chỉ nhờ che cột filename. Nếu thực sự cần dùng file:
- Ưu tiên tạo **synthetic PDF/image** với dữ liệu giả.
- Khi cần bản đã che, dùng công cụ **redaction vĩnh viễn** thay vì chỉ vẽ rectangle có thể bị bỏ lớp.
- Với PDF, phải kiểm tra cả **embedded text, metadata, thumbnails, form fields và layers**.
- Với ảnh, phải chú ý OCR-readable contents, EXIF location metadata.
- Re-render/re-scan sau biến đổi và kiểm tra thủ công sample theo approval.
- Không lưu nguyên bản raw trong CI artifact hoặc temporary public URL.

Tài liệu DSC có tính năng **image desensitization** theo asset/region, nhưng **không nhầm** với static masking structured CSV hoặc cho rằng mọi định dạng PDF/ảnh đều được hỗ trợ trong cùng task.

### 21.3. Logs và observability

- Không log raw request bodies của endpoints chứa PII.
- Mask trước khi gửi SLS/log sink khi thật sự phải ghi.
- Không ghi HMAC keys/mapping vault vào SQL logs.
- Không capture HAR/stacktrace chứa Authorization/Cookie/OTP.
- Kiểm tra log retention và quyền download.
- Test payloads phải dùng dữ liệu giả ngay từ đầu; logging mask không phải bảo hiểm cuối duy nhất.

## 22. RAM, KMS, VPC và bảo mật tầng lưu trữ

### 22.1. Tách principal theo vai trò

| Principal | Quyền tối thiểu theo nhiệm vụ | Không cần mặc định |
| --- | --- | --- |
| Data owner | Duyệt nguồn, loại dataset, mục đích | Tự cấp admin mọi service |
| Masking service role | Read subset nguồn, write sanitized destination | Query toàn prod và xóa mọi DB |
| DMS test generator | Tạo records trên sandbox table đã chỉ định | Write production tables |
| QA user | Read sanitized tables, run tests | Read nguyên bản PII hoặc KMS key |
| Security reviewer | Xem scan/audit result, approve exceptions | Đọc raw data để “xem cho chắc” |
| Cleanup automation role | Xóa dataset theo đúng prefix/DB/tag/TTL | Delete wildcard buckets và snapshots khác |
| Incident responder | Quyền break-glass có audit và expiry | Secret production vĩnh viễn |

### 22.2. Bảo vệ masking key

Nếu dùng deterministic HMAC/tokenization:
- Giữ key tại KMS/Secrets Manager hoặc vault tương đương.
- Chỉ pipeline trusted có quyền dùng key, không cấp QA.
- Dùng identity tạm (RAM role/STS) khi service hỗ trợ.
- Xác định key version, namespace và rotation.
- Coi mapping/vault là **dữ liệu nhạy cảm cần bảo vệ**.
- Không share một key cho mọi tenant/project nếu không có lý do cần linkability.

### 22.3. VPC và egress

- Chạy extraction/masking qua private VPC endpoints khi khả dụng.
- Hạn chế Security Group/CIDR, không mở RDS production cho staging accounts.
- Cấu hình DNS, TLS và network routes có chủ đích.
- Cấm hoặc allowlist external egress từ staging để ngăn notification/callback thật.
- Không tải dump về laptop để xử lý rồi upload lại nếu có thể chạy tại trusted zone.
- Kiểm tra cross-region data movement và approval, nhất là datasets có yêu cầu lưu trữ địa phương.

### 22.4. Cơ chế bảo vệ nhiều lớp

Data masking chỉ là một lớp. Cần:
- Encryption at rest/in transit.
- Data classification và minimal datasets.
- Access isolation và segmentation.
- Monitoring/export approval.
- Retention/cleanup và incident response.
- Automated tests và human security review.

Không có một công tắc “masking enabled” nào thay thế toàn bộ các lớp này.

## 23. Tự động kiểm tra privacy trong CI/CD

Một dataset pipeline nên **fail closed**: phát hiện PII chưa xử lý hoặc lỗi mapping thì **không publish**.

### 23.1. Các gate

| Gate | Kiểm tra | Điều kiện pass |
| --- | --- | --- |
| Schema | Types, nullable, columns | Khớp contract |
| Referential integrity | FK, many-to-one joins | 0 orphan theo rule |
| Uniqueness | PK và email/test identifiers | Không có duplicates ngoài thiết kế |
| Secret scan | API keys, passwords, tokens, cert/private keys | 0 unapproved secrets |
| Sensitive scan | Email/phone/ID patterns, free text, JSON | Không có giá trị gốc, exception được duyệt |
| Re-identification review | Quasi-ID rare groups, joins cross-dataset | Rủi ro trong ngưỡng đã duyệt |
| Distribution | Cardinality, percentiles, skew | Đủ tương đồng để test |
| Side effects | Outbound routes và endpoints | Mock/sandbox-only |
| Access control | QA role có thấy raw source không? | Không |
| Retention | TTL/owner/prefix/job | Có và khả năng cleanup được kiểm tra |

### 23.2. Pseudocode gate

~~~text
function publish_test_dataset(candidate, contract):
    require_approved_request(contract.ticket)
    require_source_scope_matches(contract)
    require_schema_validation(candidate)
    require_privacy_scanner(candidate).passed
    require_no_sensitive_secrets(candidate)
    require_fk_and_unique_checks(candidate).passed
    require_business_invariants(candidate).passed
    require_reidentification_risk_review(candidate).passed
    require_outbound_safety_checks(contract.environment)
    require_expiry_and_cleanup_owner(contract)
    publish_atomically_or_keep_quarantined(candidate)
    audit_metadata_only()
~~~

**Pseudocode thiết kế**, không phải API Alibaba Cloud có sẵn. Khi gate fail, không copy candidate sang test bằng tay vì “chỉ một lần”.

### 23.3. Phân biệt DLP scan và test kết quả

Regex phát hiện email có thể bỏ sót PII trong:
- Tên viết tắt, nickname.
- Free text mô tả đơn hàng.
- Base64/JSON blob.
- Hình ảnh/chứng từ.
- User-defined fields thêm sau schema migration.

Kết hợp detector của DSC/DataWorks với **custom rules, data owner review và negative tests**. Scanner tự động không đủ để khẳng định mọi dữ liệu đã an toàn.

### 23.4. Chống schema drift

Nếu source thêm cột **emergency_contact_phone**, pipeline chỉ mask các cột cũ sẽ lộ dữ liệu. Một cách fail-closed:
1. So schema fingerprint với contract.
2. Nếu có **cột mới**, không tự publish.
3. Tự động classification/detection cột mới.
4. Data owner chọn transform.
5. Cập nhật test fixtures và policies.
6. Re-run privacy gate rồi mới xuất dataset.

Đặc biệt với JSON flexible columns, cần schema/path scanning, không chỉ so tên cột cấp một.

## 24. Làm mới dataset theo lịch và CDC

Một bản test cố định nhanh lỗi thời khi ứng dụng thêm field, index hoặc state transition.

### 24.1. Các mô hình refresh

| Cách | Phù hợp | Rủi ro/chi phí |
| --- | --- | --- |
| Recreate synthetic theo CI | Unit/integration tests | Cần generator theo schema |
| Nightly synthetic snapshot | Staging ổn định | Storage và cleanup của nhiều versions |
| Approved periodic static-masked subset | Bắt lỗi phân phối/edge cases | Cần re-mask mỗi lần, data movement |
| Incremental masked CDC | Khi cần test data gần source | Phức tạp ở updates/deletes/key mapping, nguy cơ bypass |
| On-demand incident fixture | Tái hiện lỗi cụ thể | Approval, tránh sao chép nhiều hơn cần |

### 24.2. CDC masking không được quên DELETE

Nếu source xóa customer vì chính sách retention, hệ thống sync phải xét:
- Tombstone/delete event.
- Xóa customer trong target hoặc chính sách giữ test synthetic riêng.
- Dọn mapping/vault nếu không còn cần.
- Giữ FK integrity của orders theo test contract.
- Không tự tạo lại dữ liệu đã xóa từ snapshot cũ.

Không thể chỉ mask INSERT và UPDATE rồi bỏ DELETE/consent changes.

### 24.3. Tính lặp lại và seed

Synthetic generator có thể dùng deterministic seed để chạy lại bug scenario:
- Lưu generator version + seed + schema version.
- Không dùng secret HMAC/KMS làm generator seed public.
- Thay seed khi muốn dataset diversity.
- Kiểm tra reproducibility của FK mapping và status transitions.
- Ghi release ID/test suite ID thay vì PII.

### 24.4. Phân biệt freshness và privacy

Một dataset mới hơn không mặc nhiên an toàn hơn. Mỗi refresh cần **re-run privacy gate**. Một static mask thành công hôm qua không chứng minh các field mới được thêm hôm nay đã được che.

## 25. Vòng đời, TTL và xóa dữ liệu an toàn

Test-data lifecycle cần gắn **mốc kết thúc** ngay khi tạo.

### 25.1. Ví dụ chính sách retention

| Dataset | TTL minh họa | Điều kiện xóa |
| --- | --- | --- |
| Unit test fixtures | Theo CI job | Sau pipeline hoàn tất |
| Integration test DB | 7 ngày | Sau sprint/test run |
| Performance sandbox | 3 ngày | Khi load test được chấp thuận kết thúc |
| Incident masked fixture | 24 giờ | Sau điều tra/ticket đóng |
| Shared demo environment | 30 ngày | Sau demo/review |
| Audit metadata | Theo policy audit riêng | Không chứa raw PII |

Các TTL này là **ví dụ**, không phải luật hoặc default của Alibaba Cloud; lựa chọn thực tế phải theo mục đích và nghĩa vụ lưu trữ.

### 25.2. Xóa không chỉ database table

Phải kiểm tra:
- RDS/PolarDB snapshots và automated backups liên quan.
- OSS buckets, object versions, multipart uploads, inventory và lifecycle.
- Hologres/MaxCompute staging tables, materialized copies.
- SLS logs và trace exports.
- Kafka/MNS/DLQ/replay buffers.
- CI artifacts/download links.
- Developer local copies nếu cho phép (nên hạn chế ngay từ đầu).
- Token vault/mapping files ở trusted zone.

Không hứa xóa tức thì khỏi **immutable backups hoặc regulatory archives** nếu retention policy còn giữ bản đó. Cần ghi rõ lịch backup expiry/cryptographic erasure khi được hỗ trợ, hạn chế truy cập và minh chứng thực tế.

### 25.3. Cleanup automation

Một cleanup workflow nên:
1. Tìm resource theo **dataset_id và environment tag cụ thể**.
2. Xác minh approved owner/expiry và không còn test run dùng.
3. Thu hồi quyền truy cập và signed URLs.
4. Xóa dataset theo exact target list.
5. Đảm bảo không xóa resource ngoài phạm vi.
6. Đối chiếu kết quả từ API/Console và theo dõi eventual deletion.
7. Ghi audit event chứa metadata, không chứa content.
8. Escalate nếu resource còn tồn tại sau lịch.

**Không dùng wildcard delete trên toàn bucket/database** để dọn một dataset. Khi destination là shared storage, phải có prefix-per-dataset và policy rõ ràng.

## 26. Phạm vi hỗ trợ, region, phiên bản và chi phí

Các tính năng bảo mật là **dịch vụ có phạm vi hỗ trợ**, không phải quyền mặc định với mọi loại database hay mọi region.

### 26.1. Không đồng nhất DMS, DataWorks và DSC

| Sản phẩm | Điểm mạnh khi làm test data | Giới hạn cần xác minh |
| --- | --- | --- |
| **DMS Test Data Generation** | Sinh records vào bảng test qua ticket/algorithms | Danh sách DB engine, một table/task, tối đa 1 triệu dòng |
| **DMS Sensitive Data** | Field-level query/export/change permissions và masked display | Chính sách áp dụng qua DMS/DMS proxy, không bao phủ JDBC bypass |
| **DataWorks Data Security Guard** | Classification, dynamic display/engine masking, static Data Integration, risk audit | Edition, region, scenario, engine; rule phải Active |
| **Data Security Center (DSC)** | Asset discovery, static masking thành dataset mới, ExecDatamask API, risk monitoring | Asset types, source/destination formats, region, licenses, access rights |
| **RAM/KMS/OSS/VPC/SLS** | Isolation, key management, storage, network, audit | Không tự động biến production records thành synthetic |

### 26.2. Chú ý OceanBase Cloud Marketplace

Tài liệu **DSC Supported regions** cập nhật **13/10/2026** nêu riêng rằng kết nối dữ liệu cho OceanBase trong DSC chỉ hỗ trợ **cloud database OceanBase instances mua qua cổng chính thức Alibaba Cloud cũ**, và **chưa hỗ trợ các instance OceanBase Cloud mua qua Marketplace** ở phạm vi được mô tả. Trong bài thực hành **không được hứa DSC static masking trực tiếp trên mọi OceanBase Cloud Marketplace instance**. Cần xác minh sản phẩm/provider; nếu không hỗ trợ, chọn synthetic generator hoặc pipeline được ủy quyền theo cách khác.

### 26.3. Không dùng một tài liệu của dịch vụ thay cho matrix hỗ trợ

- **DSC:** asset type + region + module/feature + authorization.
- **DataWorks:** edition + region + Data Security Guard version + masking scene + compute engine.
- **DMS:** engine support + sensitive-data protection feature + DMS proxy path + privileges.
- **OSS:** nguồn/đích + file format + encryption/access policy.
- **RDS/PolarDB:** engine version, instance permissions và migration route.

Tài liệu Alibaba Cloud 2026 có thể được cập nhật sau khi bài học hoàn thành. Trước triển khai thật, kiểm tra **hướng dẫn mới nhất** trên Console/tài liệu của region, account, instance version và hợp đồng dịch vụ.

### 26.4. Chi phí test-data management

Tổng chi phí không chỉ là một task masking:

\[
Cost_{\text{TDM}} \approx C_{\text{scan}}+C_{\text{mask}}+
C_{\text{compute}}+C_{\text{storage}}+C_{\text{transfer}}+
C_{\text{backup}}+C_{\text{audit}}
\]

Công thức minh họa **nhóm chi phí**; không phải bảng giá hoặc hàm billing thật. Cần cộng:
- DMS/DataWorks/DSC editions và feature billing nếu áp dụng.
- Database/compute trong trusted zone và target non-prod.
- OSS data scanned/egress/retention, encryption requests.
- SLS/log audit storage, snapshots/backup.
- DataWorks Data Integration runs, Flink/DTS nếu dùng đồng bộ.
- Chi phí network cross-region và double-run source/target.
- Công sức tạo synthetic generator, duy trì rules và review.

**Tối ưu đầu tiên:** Giảm bản sao, dùng synthetic-only khi đủ, chỉ trích subset thật sự cần, và gắn TTL.

## 27. Các phép đo chất lượng và mức rủi ro

Một lần static masking thành công trên Console là **bước xử lý**, chưa phải kết luận về an toàn.

### 27.1. Chỉ số privacy

| Chỉ số | Công thức/ý nghĩa | Diễn giải |
| --- | --- | --- |
| Sensitive field coverage | Fields được rule bao phủ / fields đã được phân loại cần xử lý | Thiếu 1 cột vẫn có thể lộ dữ liệu |
| Scanner findings | Số phát hiện PII/secrets không được duyệt | Phải review false positives/negatives |
| Raw-value leakage | Số matching values gốc trong target theo đối chiếu an toàn | Mong muốn 0 theo scope |
| Mapping exposure | Có mapping/key ra khỏi trusted zone? | Bất kỳ có là FAIL |
| Quasi-identifier risk | Nhóm hiếm và khả năng liên kết sau masking | Cần ngưỡng theo bối cảnh |
| Role bypass risk | Đường nào đi vòng masking policy? | Test DMS vs direct DB path |
| Outbound side-effect risk | Có credentials/endpoint thực? | Test non-prod phải bị chặn |

**Không đưa raw values vào báo cáo gate.** Đối chiếu matching values có thể chạy ngay trong trusted zone, chỉ xuất count/boolean và các case ID đã tổng hợp.

### 27.2. Chỉ số hữu dụng

| Chỉ số | Mục tiêu |
| --- | --- |
| PK uniqueness | Không trùng key ngoài nghiệp vụ |
| Orphan rate | Bằng 0 cho FK bắt buộc |
| Business invariant error | Bằng 0 hoặc theo rule đã duyệt |
| NULL ratio | Đúng gần contract |
| Cardinality/skew | Đủ tái hiện query/performance |
| Time distribution | Giữ peak/off-peak và event-late fixtures |
| Unicode/JSON edge coverage | Đủ tình huống kiểm thử |
| Reproducibility | Cùng generator version/seed ra cùng fixtures |
| Data freshness | Dataset phù hợp schema/release hiện tại |
| Cleanup success | 100% assets đã hết hạn được xử lý theo policy |

### 27.3. Phân biệt precision và recall của scanner

Một detector có thể:
- **False positive:** chuỗi giả trông giống số thẻ dù không phải.
- **False negative:** dữ liệu nhạy cảm viết trong note/ảnh hoặc có định dạng lạ.

Đừng tăng false positives vô hạn bằng cách chặn mọi chuỗi số; đó có thể khiến QA bỏ qua cảnh báo. Phải dùng mẫu test giả đa dạng, đánh giá detector, nhận phản hồi data owner, và ghi exception có hạn sử dụng.

### 27.4. Công thức coverage

Giả sử phát hiện 120 field có phân loại nhạy cảm, rule coverage được xác minh trên 114 field:

\[
Coverage = \frac{114}{120}\times100\%=95\%
\]

**95% không đủ để tự công bố dataset an toàn.** Sáu fields bỏ sót có thể là password, ID hoặc token cực kỳ nhạy cảm. Privacy gate cần dựa trên **tính bắt buộc theo độ nhạy**, không chỉ một điểm trung bình.

## 28. Mô hình quyền phê duyệt và chứng cứ kiểm toán

### 28.1. Segregation of duties

Một quy trình đáng tin cậy nên có ít nhất:
- **Requester:** nêu mục đích, constraints và thời hạn.
- **Data owner:** duyệt dataset/scope.
- **Security/privacy reviewer:** duyệt masking policy và exceptions.
- **Operator/pipeline identity:** thực thi các steps được phép.
- **QA consumer:** chỉ được xem sanitized outputs.
- **Auditor:** xem metadata hoạt động, không cần đọc toàn bộ raw data.

Ở nhóm nhỏ, vai trò có thể kiêm nhiệm, nhưng quyền self-approve/unmask/export nên được hạn chế hoặc theo risk policy.

### 28.2. Release manifest

~~~yaml
# MANIFEST QUẢN TRỊ NỘI BỘ, KHÔNG PHẢI YAML API CHÍNH THỨC CỦA ALIBABA CLOUD.
dataset_id: "testdata-order-api-2026-11-29"
environment: "staging"
source:
  asset_group: "approved-orders-subset"
  classification: "contains-personal-and-financial-fields"
  region: "approved-source-region"
masking:
  policy_version: "2026-11-masking-v3"
  secrets_strategy: "drop-and-replace"
  fk_mapping: "trusted-zone-only"
destination:
  resource_tag: "test-data"
  prefix: "staging/testdata-order-api-2026-11-29/"
quality_gates:
  schema: PASS
  sensitive_scanner: PASS
  foreign_keys: PASS
  business_invariants: PASS
  egress_controls: PASS
approval:
  ticket: "DATA-TEST-EXAMPLE"
  owner_role: "data-owner"
lifecycle:
  expires_on: "2026-12-06"
  cleanup_required: true
~~~

Các trường là **ví dụ quy ước nội bộ**. Không ghi key, customer ID gốc, email thật, password hoặc mapping vault trong manifest.

### 28.3. Audit nên trả lời được câu hỏi nào?

- Ai yêu cầu bộ test data?
- Ai duyệt sử dụng dữ liệu production?
- Source và field types nào đã được trích?
- Policy masking version nào đã chạy?
- Công việc kết thúc lúc nào, gặp lỗi gì?
- Output đã được privacy/quality reviewer duyệt chưa?
- Ai được cấp quyền truy cập dataset?
- Có export/download nào không?
- Khi nào dataset hết hạn, cleanup đã xác minh chưa?

Dùng DMS tickets, DataWorks audit/risk events và các công cụ quản lý cloud như ActionTrail/SLS trong phạm vi tính năng được triển khai. **Lưu thông tin truy vết hoạt động**, không ghi dữ liệu bí mật vào log audit.

## 29. Xử lý sự cố khi tìm thấy PII ở staging

### 29.1. Tình huống

Một QA engineer phát hiện field **shipping_note** trong staging có email/số điện thoại thật. Dataset được tạo từ một snapshot cũ; masking rule chỉ xử lý bảng customers.email, không xử lý free text.

**Không tiếp tục chia sẻ file CSV hoặc chụp screenshot có dữ liệu đó để gửi qua chat công khai.**

### 29.2. Runbook

1. **Contain:** tạm dừng truy cập dataset/bucket và jobs export; chặn tiếp xúc rộng hơn.
2. **Preserve evidence safely:** ghi dataset ID, timestamp, schema/field, query/job ID, người xử lý; hạn chế raw sample.
3. **Determine scope:** tìm thêm xuất hiện trong DB, OSS exports, backups, caches, logs, search index, CI artifacts và các bản sao đã tải.
4. **Revoke:** thu hồi URLs/credentials/permissions nếu đang cấp quá rộng.
5. **Classify incident:** báo đội security/privacy và owner; xác định đối tượng truy cập, thời gian, phạm vi ảnh hưởng.
6. **Remediate:** sửa rule, làm sạch lại source-derived dataset trong trusted zone; phát hành bản mới sau gates.
7. **Purge:** xóa bản lỗi và copies theo chính sách, xét immutable backups/retention riêng.
8. **Notify/escalate:** đội pháp chế/bảo mật quyết định nghĩa vụ thông báo theo quy định và hợp đồng áp dụng.
9. **Prevent recurrence:** thêm negative test cho free text/JSON, review schema drift và detection rules.
10. **Verify:** kiểm tra tất cả output paths, xem audit và bằng chứng cleanup.

### 29.3. Đừng nghĩ “xóa hàng dữ liệu” là đủ

Nếu staging đã bị export ra OSS và một log service giữ query result, xóa database row **không xóa bản đã lộ**. Mọi output/bản trung gian cần được đưa vào incident scope. Với immutable backups, có thể phải chờ retention và quản lý access, không tuyên bố đã xóa toàn bộ khi chưa thể xác minh.

### 29.4. Post-incident metrics

- Thời gian phát hiện → khóa truy cập.
- Số bản sao/output paths đã được kiểm kê.
- Số principal có thể đã truy cập.
- Tỷ lệ cleanup được xác minh.
- Số field mới được thêm detection rules.
- Tests/controls mới và bằng chứng khắc phục.

Không công bố số “affected persons = 0” nếu chưa có bằng chứng đầy đủ.

## 30. Bài thực hành A: DMS sinh dữ liệu test không lấy từ production

**Môi trường:** Một RDS MySQL/PostgreSQL hoặc engine nằm trong danh sách DMS Test Data Generation được hỗ trợ, database sandbox tách biệt, quyền DMS phù hợp. Nếu không có tài khoản cloud, thực hiện với fixtures SQL tại mục 16 và ghi rõ chưa chạy DMS.

### 30.1. Mục tiêu

- Dùng DMS tạo customers, orders và items **giả**.
- Giữ uniqueness/FK và status hợp lệ.
- Kiểm tra dataset không chứa PII/token thật.
- Ghi dataset manifest có TTL.

### 30.2. Quy trình

1. Xác minh **RDS instance và database là sandbox**.
2. Tạo test tables theo schema mục 16 nếu được phép.
3. Mở DMS **Database Development → Environment Construction → Test Data Generation**.
4. Sinh customers trước, dùng sequential unique IDs và fake names.
5. Dùng domain **example.invalid** hoặc synthetic email rule được phê duyệt.
6. Tạo orders gắn customers theo mappings từ sandbox.
7. Tạo items gắn đúng order_id, có số lượng/đơn giá hợp lệ.
8. Dùng enumeration cho status và time range giả.
9. Kiểm tra ticket approval và **conflict handling** trước khi chạy.
10. Chạy validation SQL orphan/amount ở mục 16.
11. Kiểm tra database user QA không có permission production.
12. Đặt expiry, cleanup và ghi kết quả.

**Giới hạn cần nhớ:** DMS sinh một bảng mỗi task và tối đa 1 triệu rows/task theo tài liệu 2026. DMS không tự đảm bảo tất cả FK/business invariants khi chạy nhiều table tasks; cần test và orchestration riêng.

### 30.3. Phiếu kết quả

| Kiểm tra | Kết quả thực tế | Pass? |
| --- | --- | --- |
| Rows customers/orders/items | ... | ... |
| Orphan orders/items | ... | ... |
| Unique email/key violations | ... | ... |
| Amount invariant violations | ... | ... |
| Contacts đều là fake/non-routable | ... | ... |
| QA có đường tới prod? | ... | ... |
| Dataset TTL/cleanup owner | ... | ... |

Không điền các số liệu như đã đo nếu chỉ mô phỏng bằng tài liệu.

## 31. Bài thực hành B: DSC static mask trên dữ liệu giả

**Mục đích:** Thực hành cơ chế **static masking từ nguồn sang đích** và chứng minh source không bị thay, dù toàn bộ dữ liệu ban đầu cũng là fake.

### 31.1. Chuẩn bị

- Source **sandbox table** có fake email, phone, notes.
- Destination sandbox table/bucket riêng.
- DSC được bật với asset/region/format hỗ trợ.
- Quyền tối thiểu để tạo và chạy static masking task.
- Rule cho name/email/phone/free_text theo khả năng.
- Privacy scan/test tool được phép.

### 31.2. Quy trình

1. Tạo vài chục rows giả nhưng **giống định dạng nhạy cảm** để test detector.
2. Cấu hình data asset authorization trong DSC.
3. Tạo static masking task, chọn source table.
4. Chọn cột và thuật toán:
   - Email → substitution/test domain.
   - Phone → không giữ giá trị có thể gọi.
   - Name → synthetic replacement.
   - Notes → suppress hoặc custom safe replacement.
5. Chỉ định **destination khác source**.
6. Test run, quan sát log metadata.
7. Kiểm tra source rows vẫn không đổi.
8. Kiểm tra destination không có thông tin source đã bị đánh dấu cần che.
9. Chạy FK/unique/domain checks.
10. Thử role QA chỉ đọc destination, không đọc source.
11. Ghi job ID/policy version và cleanup target.

### 31.3. Negative tests

- Cố tình bỏ field notes ra khỏi masking rule trong dữ liệu **giả**, scanner phải báo fail.
- Cho một free-text fake pattern bất thường, kiểm tra detector false negative.
- Thử đặt destination source table, workflow phải bị review/từ chối theo tổ chức.
- Thử một QA role truy cập raw source, kiểm tra access denied.
- Cố gắng export masked dataset vào bucket có public exposure, policy phải ngăn.

Không nhập dữ liệu cá nhân thật để “thử detector” khi một tập dữ liệu giả có thể kiểm chứng cùng rule.

## 32. Bài thực hành C: dynamic masking và kiểm tra đường bypass

**Mục đích:** Thấy rõ khác biệt **query-time masking** và **static sanitized dataset**.

### 32.1. Với DMS

1. Tạo customer table chỉ có fake PII-like values trong sandbox.
2. Bật sensitive-data protection cho instance được hỗ trợ.
3. Classify email và phone ở mức Medium/High phù hợp.
4. Cấu hình DMS masking policy.
5. Tạo user QA chỉ có quyền xem masked output qua DMS SQLConsole.
6. Query qua DMS, ghi nhận output đã bị che.
7. Chạy query qua đường **JDBC trực tiếp** bằng một DB user test có quyền phù hợp, để minh họa dữ liệu gốc vẫn nằm trong bảng.
8. Không diễn giải kết quả DMS là bảo vệ cả đường trực tiếp; sửa bằng DB privilege và static dataset nếu cần.
9. Thu hồi quyền cấp tạm, kiểm tra audit.

**Chỉ dùng fake values.** Không tìm cách dùng direct JDBC vào production để vượt cơ chế masking.

### 32.2. Với DataWorks Data Security Guard

1. Tạo MaxCompute/Hologres sandbox dataset được hỗ trợ.
2. Configure classification/detection rules.
3. Chọn **dynamic display/engine masking** scenario.
4. Tạo rule và chuyển **Active**.
5. Với page display scenarios, bật workspace masking setting nếu được yêu cầu.
6. Kiểm tra người dùng có/không có allowlist.
7. Chuyển sang Data Integration static scenario và đối chiếu **destination đã được biến đổi**.
8. Ghi rõ tính năng nào chỉ áp dụng ở UI, engine hay output table.

Nếu workspace edition/region không hỗ trợ, mô tả design/review mà **không giả vờ đã chạy Cloud**.

## 33. Case study: nền tảng thương mại điện tử dùng Alibaba Cloud

### 33.1. Hiện trạng giả định

Một nền tảng bán hàng:
- Spring Boot trên ACK.
- RDS lưu customers/orders/payments.
- OSS lưu hóa đơn và hình ảnh sản phẩm.
- MaxCompute/Hologres chứa báo cáo.
- DataWorks làm ETL.
- QA cần chạy migration test, coupon logic và performance tests trên 100.000 orders.
- Team muốn có dataset mới mỗi tuần, nhưng không được đưa PII vào non-prod.

### 33.2. Kiến trúc đề xuất

~~~mermaid
flowchart TD
    PROD["RDS/OSS production: restricted"] --> SCAN["DSC / classification + scoped extract"]
    SCAN --> SAN["Trusted static masking + FK mapping"]
    SAN --> VERIFY["PII scan, FK/unique, business invariants"]
    VERIFY -->|PASS| TEST["Separate staging account/VPC"]
    VERIFY -->|FAIL| STOP["Quarantine, review rule"]
    SYN["DMS synthetic top-up + edge fixtures"] --> TEST
    TEST --> ACK["Spring Boot ACK QA env"]
    ACK --> FAKE["Mock SMS/Email/Payment adapters"]
    TEST --> REPORT["Test MaxCompute/Hologres marts if needed"]
    AUD["RAM/KMS/SLS audit and TTL cleanup"] -.-> SCAN
    AUD -.-> TEST
~~~

### 33.3. Thiết kế test dataset

- **Customers:** synthetic IDs và fake contacts; bỏ password/token.
- **Orders:** giữ phân phối quantity/amount/status nhưng dùng synthetic FK.
- **Payments:** mô phỏng trạng thái/currency/amount, không copy gateway tokens/card data.
- **Addresses:** fake region group, không giữ số nhà/định danh chính xác.
- **OSS:** thay invoice file và ảnh chứa thông tin người thật bằng synthetic.
- **Event stream:** đổi webhook destinations, chặn egress external.
- **Analytics:** chỉ nạp dataset đã mask lên test MaxCompute/Hologres; không trộn với real data.
- **Performance:** thêm synthetic hot merchant và late events để tái hiện skew.

### 33.4. Acceptance criteria

| Điều kiện | Thử nghiệm |
| --- | --- |
| Không lộ PII trong staging | Scanner + manual review sample + records đặc biệt |
| Không dùng credentials thật | Secrets scan và app config review |
| Không gửi message/payment thật | Network egress + mocks test |
| Không thiếu FK | Orphan SQL = 0 |
| Số tiền đúng | Aggregates/business invariants |
| Có edge cases | Unicode, NULL, long notes, duplicates, skew |
| Developer không truy cập prod | IAM/DB role/network negative test |
| Dataset có TTL | Expiry metadata và cleanup dry-run |
| Có thể refresh an toàn | Schema drift test và re-run gates |
| Audit đầy đủ | Ticket, policy version, task result, cleanup |

### 33.5. Nếu phát hiện lỗi từ một record đặc biệt

Thay vì gửi screenshot chứa email/địa chỉ thật vào issue:
1. Ghi lại **cấu trúc lỗi** (ví dụ Unicode combining marks, độ dài field, null).
2. Tạo **synthetic fixture nhỏ nhất** tái hiện bug.
3. Gắn test case ID, không gắn personal identifier.
4. Sửa code, thêm unit/integration regression.
5. Chỉ dùng masked subset có approval nếu fixture không đủ.

## 34. Troubleshooting và các ngộ nhận

### 34.1. Bảng xử lý lỗi

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| DMS Test Data Generation không thấy database | Engine không hỗ trợ hoặc thiếu permission | Kiểm tra danh sách DB types và roles |
| Task tạo >1 triệu rows bị từ chối | Giới hạn mỗi task | Chia task trên target sandbox và plan FK |
| DMS generated orders bị FK lỗi | Customer ID không được tham chiếu đúng | Sinh parent trước, mapping và validation |
| DMS hiển thị masked nhưng JDBC thấy raw | DMS only qua proxy/UI scope | Restrict DB user, static mask dataset |
| DataWorks rule không tác dụng | Chưa Active, sai scene, thiếu workspace setting | Review edition/engine, activate rule |
| DSC task không tìm source | Region/asset authorization/format không hỗ trợ | Xem supported assets và quyền |
| DSC static task source/target trùng | Destination chọn sai | Dừng task, review, không overwrite |
| Dataset test lộ PII qua notes | Detection chỉ xét structured columns | Scan free text, suppress và re-run |
| Email giả vẫn gửi mail | Fake domain có thể route hoặc mail adapter là production | Dùng example.invalid + mock mail + egress block |
| Payment test tạo charge thật | Dùng PSP credentials/endpoint production | Revoke, đổi sandbox credentials, incident response |
| Join giữa orders/customers hỏng | Mapping FK không nhất quán | Deterministic mapping/surrogate IDs |
| Unique violation sau masking | Nhiều values thành một token | Collision checks, namespace, unique generator |
| Performance test nhanh quá mức | Dataset phân phối đều, không đủ size/skew | Dùng synthetic statistical model |
| Dataset mới xuất hiện raw field | Schema drift và fail-open pipeline | Fail closed, classify new column |
| Xóa table nhưng data vẫn còn | OSS exports/snapshots/logs | Asset inventory và retention cleanup |
| HMAC token vẫn link được | Pseudonymization còn linkability | Scope key/namespace, generalize, risk review |
| Mất chính sách sau chuyển region | Feature support khác nhau | Check support matrix, không tự chuyển dữ liệu |
| Non-prod cost tăng | Bản clone hết hạn không dọn | TTL cleanup, billing alerts |

### 34.2. Những ngộ nhận nguy hiểm

| Ngộ nhận | Sự thật |
| --- | --- |
| “Che email là dữ liệu đã anonymous” | Quasi-identifiers và liên kết vẫn có thể nhận diện |
| “SHA256(email) chắc chắn không thể đoán ra email” | Email/phone có domain nhỏ, dễ dictionary attack |
| “Có KMS encryption thì developer không thể biết dữ liệu gốc” | Nếu developer có decrypt permission, vẫn đọc được |
| “DMS masked SQLConsole bảo vệ mọi JDBC app” | DMS policy không tự bao trùm third-party direct DB |
| “DataWorks rule tạo là chạy” | Rule có thể mặc định Inactive và thiếu setting |
| “DSC static mask cập nhật trực tiếp source” | Theo DSC docs, ghi output đã mask tới destination |
| “Random mask mỗi bảng là đủ” | Có thể phá FK và unique constraints |
| “Synthetic data do AI tạo luôn không có PII” | Generative model có thể ghi nhớ/reproduce |
| “Ẩn hình bằng rectangle trong PDF là xóa text” | Text/layers/metadata có thể còn |
| “Staging không có Internet thì không có dữ liệu nhạy cảm” | DB dumps/logs, quyền nội bộ vẫn gây rủi ro |
| “Xóa bảng là xóa hết dữ liệu” | Backups, object versions và exports có thể tồn tại |
| “Có 95% fields masked thì đã đạt an toàn” | Một field chưa mask có thể lộ bí mật nghiêm trọng |
| “Test data chỉ tạo một lần” | Schema drift, refresh và retention cần quản lý liên tục |
| “Một policy chung cho mọi quốc gia và dịch vụ” | Phải xét jurisdiction, asset/edition/region support |

## 35. Checklist đưa vào vận hành

- [ ] Có data owner, test purpose và source scope rõ.
- [ ] Ưu tiên synthetic-only trước khi xin production subset.
- [ ] Có phân loại dữ liệu cho RDS/OSS/warehouse/logs/attachments.
- [ ] Quản lý DMS/DataWorks/DSC theo đúng scope, edition và region.
- [ ] Không hứa DMS display masking bảo vệ JDBC direct access.
- [ ] Chỉ tạo static-masked dataset trong trusted zone được bảo vệ.
- [ ] Destination tách production bằng account/VPC/bucket/DB thích hợp.
- [ ] Có masking rule cho PII trực tiếp, quasi-ID, free text và JSON.
- [ ] Không copy password hash, keys, refresh tokens, OTP, payment secrets.
- [ ] Có synthetic names, non-routable contacts và test-only PSP identities.
- [ ] Bảo toàn PK/FK/uniqueness/business invariants.
- [ ] Có deterministic mapping theo phạm vi đúng, không publish mapping vault.
- [ ] HMAC/KMS secrets được quản lý riêng và không nằm trong test dataset.
- [ ] Có scanner và negative tests, manual review theo rủi ro.
- [ ] Có schema drift gate; unknown column phải được phân loại trước publish.
- [ ] Có tests về rare groups/re-identification/linkability.
- [ ] Test dataset giữ skew/cardinality/NULL/time distributions cần thiết.
- [ ] CI/logging không xuất nguyên raw values và secrets.
- [ ] Non-prod không gửi email/SMS/payment/webhooks thật.
- [ ] Có approval, ticket, run ID, masking policy version và QA result.
- [ ] QA/dev được cấp đúng quyền sanitized destination, không production source.
- [ ] Có TTL, cleanup owner và kiểm tra snapshots/OSS exports/CI artifacts.
- [ ] Có theo dõi cost và resource tags theo dataset.
- [ ] Có incident runbook khi tìm thấy unmasked PII.
- [ ] Định kỳ review lại policies, permissions, source schema và compliance requirements.

## 36. Câu hỏi ôn tập

1. Vì sao static masking phù hợp tạo bản sao test hơn dynamic display masking?
2. DMS Test Data Generation có giới hạn số bảng mỗi task và số dòng như thế nào?
3. Khi source customer_id xuất hiện ở năm bảng, làm cách nào để giữ FK mà không publish mapping gốc?
4. Vì sao hash email không đồng nghĩa dữ liệu đã anonymous?
5. Hãy nêu một tình huống rủi ro từ hai quasi-identifiers dù đã xóa họ tên.
6. Làm thế nào để bảo đảm staging không gửi email/SMS và charge thật?
7. Vì sao một dashboard DataWorks thấy masked value nhưng JDBC app có thể thấy raw?
8. Một field JSON mới xuất hiện sau migration có nên được publish khi chưa có classification rule?
9. Khi dataset bị phát hiện có PII, cần tìm các bản sao ngoài database ở đâu?
10. Những metric nào chứng minh dataset vừa an toàn vừa đủ thực tế để performance test?
11. DSC khác DataWorks static masking và DMS field masking ra sao?
12. Vì sao phải kiểm tra hỗ trợ theo region, edition, engine và Marketplace channel?
13. Một test dataset mới mỗi đêm có cần chạy lại privacy gate hay chỉ kiểm tra lần đầu?
14. Khi nào một masked subset vẫn có nguy cơ bị tái định danh?
15. Vì sao kiểm tra cleanup phải bao gồm snapshots/OSS object versions và audit?

## 37. Tài liệu tham khảo chính thức và ghi chú phiên bản

Các nguồn chính thức dưới đây được đối chiếu với mốc cập nhật trong năm **2026**; khi triển khai cần kiểm tra lại tài liệu/Console của tài khoản, region, edition và engine version.

1. [DMS — Test data generation](https://www.alibabacloud.com/help/en/dms/generate-test-data) — thuật toán Random/Custom/Enumeration, ticket approval, một table/task và tối đa 1 triệu rows/task.
2. [DMS — Field sensitivity level](https://www.alibabacloud.com/help/en/dms/product-overview/field-security-level) — Low/Medium/High và giới hạn bảo vệ qua DMS/DMS proxy.
3. [DMS — Manage sensitive data](https://www.alibabacloud.com/help/en/dms/manage-sensitive-data) — cấp quyền Query/Export/Change, plaintext/masked, expiry và revoke.
4. [DataWorks — Data Security Guard overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-security-guard/) — phân loại, masking, watermark, risk monitoring, audit.
5. [DataWorks — Getting started with Data Security Guard](https://www.alibabacloud.com/help/en/dataworks/user-guide/getting-started-with-data-security-guard) — workflow detection/masking/risk.
6. [DataWorks — Sensitive data classification](https://www.alibabacloud.com/help/en/dataworks/user-guide/mange-data-sensitivity-levels) — categories/levels và custom templates.
7. [DataWorks — Sensitive data detection rules](https://www.alibabacloud.com/help/en/dataworks/user-guide/identify-sensitive-data) — custom sensitive field types, rules và detection tasks.
8. [DataWorks — Configure a data masking rule](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-a-data-masking-rule/) — masking scenarios, edition limit, allowlist, kích hoạt Active.
9. [DataWorks — Masking scenarios](https://www.alibabacloud.com/help/en/dataworks/user-guide/overview-of-data-desensitization-capability) — dynamic page/engine masking và static Data Integration masking.
10. [DataWorks — Risk identification](https://www.alibabacloud.com/help/en/dataworks/user-guide/risk-identification-rule-management) — risk rules cho access/export/operation.
11. [DataWorks — Data classification and grading](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-classification-grading) — data assets/labels/levels và governance.
12. [DSC — What is Data Security Center?](https://www.alibabacloud.com/help/en/dsc/data-security-center/product-overview/what-is-data-security-center) — inventory, classification, audit, risk detection, image masking.
13. [DSC — Configure and execute data masking](https://www.alibabacloud.com/help/en/dsc/data-security-center/user-guide/data-de-identification) — static/dynamic masking, nguồn/đích và algorithms.
14. [DSC — Does static data masking modify raw data?](https://www.alibabacloud.com/help/en/dsc/data-security-center/support/data-de-identification-1) — static output không sửa source và hỗ trợ định dạng theo sản phẩm.
15. [DSC — Classify and grade sensitive data](https://www.alibabacloud.com/help/en/dsc/data-security-center/getting-started/quick-start) — quét tài sản có phân quyền.
16. [DSC — Supported regions](https://www.alibabacloud.com/help/en/dsc/data-security-center/product-overview/supported-regions) — giới hạn region/feature, bao gồm OceanBase Cloud Marketplace chưa hỗ trợ trong DSC asset scope mô tả.
17. [DataWorks — New data security getting started](https://www.alibabacloud.com/help/en/dataworks/user-guide/new-user-guidance) — giới hạn edition, region và feature set mới năm 2026.

**Lưu ý:** Dynamic masking của **DSC ExecDatamask** là API thao tác trên JSON data theo rules; không đồng nhất với **DMS SQLConsole masking** hoặc **DataWorks engine-level masking**. Phạm vi DataWorks Data Security Guard có thể khác theo feature version/edition; các static masking destinations của DSC có giới hạn source/format. Nếu dịch vụ hoặc vùng chưa hỗ trợ, không thử bypass bằng cách cấp quyền public cho tài sản chứa dữ liệu thật.

**Kết luận:** Quản lý dữ liệu thử nghiệm an toàn trên Alibaba Cloud bắt đầu bằng **giảm dữ liệu thật**, ưu tiên **synthetic test data**, và chỉ lấy **masked subset** khi có mục đích, phê duyệt và vùng xử lý được bảo vệ. **DMS** giúp sinh dữ liệu giả và quản lý quyền trường nhạy cảm qua luồng DMS; **DataWorks Data Security Guard** cung cấp detection/masking theo scenario; **DSC** có static masking để tạo dataset đích và dynamic API riêng. Nhưng công cụ không tự giải quyết **FK integrity, re-identification risk, secrets, outbound side effects, schema drift, backups và cleanup**. Một dataset chỉ sẵn sàng cho dev/test khi **privacy gate, quality gate, access gate và lifecycle gate** cùng đạt, có audit và khả năng thu hồi/xóa đúng hạn.
