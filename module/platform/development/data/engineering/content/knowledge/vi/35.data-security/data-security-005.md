# Mã hóa khi truyền, khi lưu và quản lý khóa

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **mã hóa khi truyền (encryption in transit)** và **mã hóa khi lưu (encryption at rest)** bảo vệ những ranh giới nào trong kiến trúc kho dữ liệu và lakehouse.
2. Lựa chọn TLS, mTLS, cơ chế mã hóa tại object storage, ổ đĩa, database và vùng lưu tạm của Spark theo luồng dữ liệu thực tế.
3. Trình bày **envelope encryption**, phân biệt khóa mã hóa dữ liệu (**DEK**) với khóa bảo vệ DEK (**KEK**), vai trò của KMS/HSM và nguyên tắc phân quyền sử dụng khóa.
4. Thiết kế quản lý vòng đời khóa: tạo, cấp quyền, sử dụng, giám sát, xoay vòng, thay thế, vô hiệu hóa, khôi phục và hủy khóa.
5. Xây dựng các phép kiểm tra, cảnh báo và quy trình ứng phó khi mã hóa hoặc hệ thống khóa gặp lỗi trong pipeline Spark, dbt và DataOps.

Trong **Data Engineering**, dữ liệu di chuyển từ hệ thống nguồn qua CDC, API, message broker, Spark, kho dữ liệu/lakehouse và cuối cùng đến công cụ phân tích. Một cấu hình bảo mật tốt phải xét **cả các điểm truyền dữ liệu, nơi dữ liệu được lưu và quyền truy cập vào khóa giải mã**. Mã hóa giúp giảm tác động khi mất thiết bị, đọc trộm đường truyền hoặc bị lộ bản sao lưu; nó không thay thế xác thực, phân quyền, kiểm soát dữ liệu nhạy cảm, audit hay giám sát.

## 1. Mô hình đe dọa: cần bảo vệ điều gì?

Giả sử hệ thống xử lý đơn hàng có dòng dữ liệu:

~~~mermaid
flowchart LR
    S["Ứng dụng / CDC"] -->|TLS| K["Message broker"]
    K -->|TLS| P["Spark streaming / batch"]
    P -->|TLS| B["Bronze: sự kiện gốc"]
    B -->|TLS và quyền đọc| T["Spark / dbt transformations"]
    T -->|TLS| V["Silver / Gold tables"]
    V -->|TLS| C["BI / Consumer"]
    KM["KMS / Key policy / Audit"] -.-> B
    KM -.-> V
    KM -.-> P
~~~

Ở ví dụ này:

- **Bronze** chứa sự kiện đơn hàng thô có thể có thông tin định danh khách hàng và cần được phân loại nhạy cảm.
- **Silver** chuẩn hóa mã định danh, trạng thái, kiểu dữ liệu và kiểm tra chất lượng.
- **Gold** tổng hợp số đơn/doanh thu theo ngày; chỉ được giảm mức phân loại nếu đánh giá rủi ro tái nhận dạng và chính sách cho phép.
- Spark/dbt/orchestrator tạo ra nhiều **bản sao trung gian**: file staging, shuffle, spill, checkpoint, log, artifact và bản xuất dữ liệu.

| Tình huống | Biện pháp mã hóa chính | Giới hạn cần biết |
| --- | --- | --- |
| Kẻ tấn công nghe lén traffic trên mạng | TLS giữa từng cặp đầu cuối tin cậy | Bản rõ vẫn tồn tại tại đầu cuối hoặc chặng sau điểm kết thúc TLS |
| Ổ đĩa hoặc bản backup bị sao chép trái phép | Mã hóa ổ đĩa/object/backup bằng khóa phù hợp | Ứng dụng đã được cấp quyền vẫn có thể đọc bản rõ |
| Lộ file object đã mã hóa nhưng không có khóa | Encryption at rest, quản lý và cô lập khóa | Sai quyền KMS hoặc plaintext cache có thể làm giảm tác dụng |
| Service account có quyền đọc quá rộng | IAM/RBAC/ABAC, policy hàng/cột và kiểm toán | **Chỉ mã hóa không giải quyết** truy cập hợp lệ nhưng bị lạm dụng |
| Dữ liệu nhạy cảm xuất hiện trong log hoặc data preview | Masking, giảm thu thập, quyền truy cập và mã hóa nơi lưu log | Không giải quyết bằng cách bật TLS cho luồng chính |
| Worker Spark đang chạy bị xâm nhập | Cách ly runtime, quyền tối thiểu, patching, giới hạn secret | Dữ liệu và khóa có thể hiện diện trong bộ nhớ tiến trình |

**Ba tính chất cần phân biệt:** mã hóa tạo **tính bí mật**; TLS và các thuật toán mã hóa xác thực như AES-GCM còn bảo vệ **tính toàn vẹn/xác thực của thông điệp trong phạm vi giao thức**; danh tính người được quyền đọc dữ liệu vẫn phải do **authentication/authorization** quyết định. Không dùng mã hóa để thay thế chính sách cấp quyền.

## 2. Mã hóa khi truyền: bảo vệ từng chặng kết nối

### 2.1. TLS hoạt động ở mức nào?

TLS (Transport Layer Security) tạo kênh bảo vệ giữa client và server, giúp chống nghe lén hoặc sửa nội dung dữ liệu trên chặng kết nối được bảo vệ. Client phải xác thực **chứng chỉ của server**, bao gồm chuỗi tin cậy, tên máy chủ (SAN/hostname), thời hạn và các kiểm tra chính sách chứng chỉ liên quan. Khi cả hai phía xuất trình và xác thực chứng chỉ, đó là **mutual TLS (mTLS)**.

Nên **ưu tiên TLS 1.3** khi hệ thống hai đầu hỗ trợ. Nếu cần tương thích TLS 1.2, dùng bộ mật mã hiện đại và cấu hình theo baseline bảo mật của tổ chức; loại bỏ phiên bản giao thức cũ và cipher yếu. Không tắt kiểm tra chứng chỉ với lý do môi trường nội bộ hoặc tự ký; nếu dùng PKI nội bộ, client cần tin tưởng đúng CA nội bộ.

~~~mermaid
sequenceDiagram
    participant A as Client / Spark job
    participant S as Server / Broker
    A->>S: TLS handshake + tên máy chủ mục tiêu
    S-->>A: Certificate chain + tham số thiết lập khóa
    A->>A: Xác minh CA, hostname, thời hạn, policy
    opt mTLS
      A->>S: Chứng chỉ client
      S->>S: Xác thực client, ánh xạ sang identity
    end
    A-->>S: Kênh TLS được thiết lập
    A->>S: Dữ liệu ứng dụng qua TLS
    S->>S: Kiểm tra quyền ứng dụng/API/data
~~~

**mTLS xác thực service/client; không tự động cấp quyền SELECT cho bảng dữ liệu.** Ví dụ dịch vụ ingest có chứng chỉ hợp lệ vẫn cần được phép ghi topic tương ứng. Chứng chỉ cũng có vòng đời: phát hành, gia hạn, thu hồi, lưu private key an toàn và cảnh báo trước khi hết hạn.

### 2.2. Điểm kết thúc TLS và nguy cơ chặng còn lại

Một đường truyền “đang dùng HTTPS” chưa bảo đảm mọi chặng đều mã hóa:

~~~text
Producer --TLS--> Load balancer --???--> Ingestion API --TLS--> Broker
~~~

Nếu load balancer kết thúc TLS rồi gửi HTTP bản rõ tới Ingestion API, chặng `--???-->` vẫn có nguy cơ bị nghe lén. Phải **lập sơ đồ từng chặng**, xác định nơi giải mã/kết thúc TLS, và cấu hình tái mã hóa TLS tới backend hoặc sử dụng giải pháp bảo vệ mạng đã được thẩm định. Network segmentation giúp giảm bề mặt tấn công nhưng không đồng nghĩa dữ liệu trên đường truyền đã được mã hóa.

Các giao tiếp cần kiểm tra trong hệ thống Data Engineering:

| Chặng | Ví dụ | Yêu cầu kỹ thuật |
| --- | --- | --- |
| Nguồn → API/CDC connector | HTTPS, JDBC/TLS, gRPC/TLS | TLS, xác minh danh tính server, quản lý secret/credential |
| Producer/consumer → broker | Kafka over TLS, có thể kết hợp SASL hoặc mTLS | Bảo vệ cả producer, consumer và broker; ACL riêng cho topic |
| Spark/executor ↔ object storage | Gọi API lưu trữ qua HTTPS | Không chấp nhận endpoint HTTP cho dữ liệu nhạy cảm |
| Driver ↔ executor, shuffle, Spark UI | RPC, network shuffle, UI/API | Kiểm tra cơ chế mã hóa thực sự được hỗ trợ ở từng kênh |
| dbt/orchestrator → warehouse | Driver SQL/JDBC dùng TLS | Xác minh chứng chỉ, phân quyền tài khoản chạy job |
| Warehouse → BI/analytics | HTTPS hoặc driver mã hóa | TLS và quyền truy cập dữ liệu theo vai trò |
| KMS/Secrets Manager ↔ client | API qua TLS | Xác thực workload, giới hạn quyền gọi API |

Với Kafka, `SASL_SSL` thường chỉ **SASL authentication qua kết nối TLS**; quyền trên topic còn phải kiểm tra tại broker. `SSL` có thể chỉ TLS hoặc kết hợp client certificate tùy cấu hình broker. Nếu ứng dụng dùng truststore riêng, phải bảo đảm nó được cập nhật cùng chu kỳ đổi CA/chứng chỉ; không nhúng private key và mật khẩu vào repository.

### 2.3. Cấu hình khai báo minh họa

Ví dụ YAML dưới đây mô tả **yêu cầu bảo mật**, không phải cấu hình sẵn của Kafka, Spark hay một công cụ cloud cụ thể:

~~~yaml
transportPolicy:
  dataClass: confidential
  allowed:
    - tls_1_3
    - tls_1_2_approved_ciphers
  prefer: tls_1_3
  serverCertificateValidation:
    validateTrustChain: true
    validateHostname: true
    allowInsecureSkipVerify: false
  serviceToService:
    authenticateWorkload: true
    useMtlsWhereRequired: true
  plaintextExceptions: []
  certificateRenewal:
    automate: true
    alertBeforeExpiryDays: 14
~~~

**Quy tắc ưu tiên:** nếu không xác thực được server hoặc không đàm phán được TLS theo chính sách, kết nối tới dữ liệu nhạy cảm phải thất bại có kiểm soát (**fail closed**), ghi nhận lỗi và báo vận hành. Không tự chuyển sang HTTP/plaintext để giữ pipeline chạy.

## 3. Mã hóa khi lưu: phải kiểm kê mọi bản sao dữ liệu

Encryption at rest bảo vệ dữ liệu đang nằm trong phương tiện lưu trữ: object storage, volume, database, snapshot, backup, ổ tạm, log và các bản xuất. Với lakehouse, bảng thường là tập file định dạng Parquet/ORC cộng với metadata giao dịch; chỉ mã hóa data file nhưng bỏ qua **transaction log, checkpoint, schema hoặc bản backup** có thể để lộ thông tin đáng kể.

### 3.1. Các lớp mã hóa

| Lớp | Ví dụ cơ chế | Bảo vệ chủ yếu | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Ổ đĩa/volume | Full-disk hoặc volume encryption | Bị mất hoặc tháo ổ đĩa, snapshot volume | Volume chứa shuffle, spill, checkpoint và log |
| Object storage | Server-side encryption bằng khóa dịch vụ hoặc customer-managed key | Bản sao object lưu trên hạ tầng | Bucket/container, object mới, bản cũ, replication, backup |
| Database/warehouse | Transparent data encryption (TDE) hay cơ chế tương đương | File database, log/backup theo phạm vi engine | Dữ liệu tạm, snapshot, external stage và cơ chế quản lý khóa |
| File/application-level | Mã hóa trước khi upload bằng thư viện đã thẩm định | Bảo vệ bản rõ khỏi một số thành phần lưu trữ trung gian | Quản lý DEK, format, checksum/tag, truy vấn/khôi phục |
| Mức trường/cột | Encryption, tokenization hoặc masking theo use case | Thu hẹp khả năng lộ dữ liệu nhạy cảm nhất | JOIN/search, kiểm soát ánh xạ token, rò rỉ qua mẫu dữ liệu |

**Object storage server-side encryption** thường tự giải mã khi một principal được ủy quyền tải object. Do đó nó hữu ích chống lộ bản sao lưu trữ, nhưng không ngăn được kẻ tấn công sở hữu token của một tài khoản đã được cấp quyền đọc cả object và sử dụng khóa tương ứng. Mã hóa ở nơi lưu trữ phải đi cùng IAM, tách nhiệm vụ, private network và audit.

### 3.2. Kiểm kê bản sao trong pipeline Spark/dbt

| Thành phần | Dữ liệu có thể lưu | Biện pháp |
| --- | --- | --- |
| Bronze / Silver / Gold | File dữ liệu, metadata table format, transaction log | Bật/enforce encryption theo chính sách tại storage; kiểm tra tất cả prefix/bucket |
| Spark worker | Shuffle spill, cached disk blocks, local temp, file tải tạm | Volume được mã hóa, tính năng I/O encryption phù hợp phiên bản Spark, TTL và xóa vùng tạm |
| Spark Streaming | Checkpoint, state store, offset, source/sink metadata | Checkpoint ở storage được mã hóa, ACL và chính sách retention |
| dbt / SQL engine | Staging table, temp table, query result cache, artifact/log | Cấu hình mã hóa của warehouse, output path và kho artifact |
| Orchestrator | Workflow logs, cấu hình, biến, kết quả và thông báo lỗi | Secret manager, redaction, storage encryption, quyền đọc log tối thiểu |
| Recovery/replication | Snapshot, backup, bản sao liên vùng, object version cũ | Key availability tại nơi restore, replication được mã hóa, policy xóa |
| Analytics/export | CSV, BI extracts, notebook outputs | Kiểm soát xuất dữ liệu, mã hóa đích, phân quyền, thời hạn lưu |

**Spark shuffle encryption không phải mã hóa toàn bộ lakehouse.** Từng tính năng như bảo vệ kết nối RPC, mã hóa shuffle trên mạng, mã hóa dữ liệu spill trên đĩa và TLS của Spark UI có cấu hình/phạm vi riêng tùy bản phân phối và phiên bản. Cần kiểm tra bằng tài liệu của bản đang triển khai cùng phép thử thực tế; không suy diễn rằng bật một cờ `encryption.enabled` sẽ che phủ mọi luồng.

### 3.3. Dữ liệu nhạy cảm ở mức cột

Ví dụ Bronze chứa `customer_email`, Silver chứa mã khách hàng được token hóa, Gold chỉ giữ số đơn mỗi ngày. Có thể chọn:

- **Masking:** hiển thị một phần hoặc bỏ nội dung với người không đủ quyền; masking khi truy vấn không nhất thiết tạo ciphertext trong file.
- **Tokenization:** thay định danh bằng token và bảo vệ kho ánh xạ. Token ổn định có thể hỗ trợ JOIN nhưng cũng làm lộ quan hệ giữa các bản ghi nếu không giới hạn quyền.
- **Mã hóa trường với AEAD:** bảo vệ nội dung riêng của trường; chế độ ngẫu nhiên hóa thường tạo ciphertext khác nhau cho cùng giá trị, nên không dùng trực tiếp để JOIN theo bằng nhau.

Các biện pháp này không tự biến dữ liệu thành “vô danh”. Mức phân loại của bảng Gold phải xét khả năng truy ngược danh tính từ nhóm nhỏ hoặc kết hợp với dữ liệu khác.

## 4. Envelope encryption: mô hình khóa quan trọng nhất

Mã hóa trực tiếp mọi file lớn bằng một khóa gốc dài hạn làm tăng phạm vi lộ khóa và gây khó khăn cho quản trị. **Envelope encryption** tách hai loại khóa:

- **DEK (Data Encryption Key):** khóa đối xứng mã hóa một object, file, nhóm record hoặc đơn vị dữ liệu tùy thiết kế.
- **KEK (Key Encryption Key):** khóa dùng để **bọc (wrap)/giải bọc (unwrap)** DEK, thường quản lý và kiểm soát quyền qua KMS; KEK có thể được bảo vệ bằng HSM.

~~~mermaid
flowchart TB
    K["KEK trong KMS / HSM"] -->|"GenerateDataKey / Wrap"| W["DEK đã bọc (wrapped DEK)"]
    D["DEK bản rõ trong bộ nhớ tạm"] -->|"AEAD encrypt"| C["Ciphertext của file / object"]
    W --> O["Lưu bên cạnh ciphertext + metadata"]
    C --> O
    K -.->|"Quyền unwrap theo policy"| R["Consumer được phép"]
    O --> R
    R -->|"Đọc wrapped DEK và gọi KMS"| K
    R -->|"Giải mã sau khi được cấp DEK"| P["Plaintext chỉ trong ngữ cảnh xử lý được phép"]
~~~

Trong dịch vụ lưu trữ được quản lý, thao tác tạo/giải bọc DEK có thể được thực hiện bên trong dịch vụ, không nhất thiết đưa DEK về tiến trình ứng dụng. Luồng trên nhằm giải thích nguyên lý, không bắt buộc tự xây crypto ở lớp ứng dụng.

### 4.1. Luồng mã hóa một object

1. Workload xác thực bằng **workload identity** và được policy cho phép sử dụng KEK đúng môi trường, domain và mục đích.
2. Dịch vụ mã hóa hoặc ứng dụng gọi KMS để có DEK mới (hoặc tương đương), đồng thời có bản DEK đã bọc bởi KEK.
3. Dùng thư viện mã hóa đã được thẩm định để mã hóa plaintext bằng DEK, tạo ciphertext và authentication tag. Với AES-GCM, **nonce phải duy nhất cho mỗi lần mã hóa với cùng khóa**; việc dùng lại nonce có thể phá bảo mật.
4. Lưu ciphertext, wrapped DEK và metadata cần thiết (ví dụ key identifier, phiên bản, thuật toán, nonce, tag và encryption context). Không ghi DEK bản rõ vào object, log hoặc file cấu hình.
5. Hạn chế thời gian DEK tồn tại trong bộ nhớ; để SDK/dịch vụ chuyên dụng xử lý xóa vùng nhớ nếu nền tảng hỗ trợ.

Khi đọc, hệ thống nhận dạng principal, đánh giá quyền đọc object và quyền sử dụng KMS, lấy wrapped DEK, gọi KMS unwrap, rồi giải mã với đúng metadata/context. Nếu thiếu key, thay đổi context không tương thích hoặc authentication tag không hợp lệ, **không trả bản rõ**.

**AES-256-GCM** là ví dụ về thuật toán mã hóa có xác thực phổ biến; nên dùng dịch vụ mã hóa lưu trữ/SDK tin cậy và cơ chế nonce được thư viện quản lý. Không tự tạo giao thức mã hóa, tự ghép AES-CBC với checksum, dùng ECB hoặc tái sử dụng nonce.

### 4.2. Encryption context / Additional Authenticated Data

Một số KMS và thuật toán AEAD cho phép ràng buộc ciphertext với **encryption context/AAD** như:

~~~yaml
encryptionContext:
  environment: prod
  dataDomain: commerce
  datasetClass: bronze-orders
  objectPurpose: data-file
~~~

Context giúp policy và phép giải mã kiểm tra ciphertext được dùng trong đúng ngữ cảnh, nhưng **bản thân context thường không được mã hóa** và có thể xuất hiện trong audit log. Không đưa tên khách hàng, email, token hay dữ liệu nhạy cảm vào context. Quy tắc tạo context phải ổn định và có version để dữ liệu cũ vẫn được giải mã đúng sau đổi tên dataset.

### 4.3. Lựa chọn phạm vi khóa

| Phạm vi | Điểm mạnh | Nhược điểm / đánh đổi |
| --- | --- | --- |
| Một khóa cho toàn tổ chức | Ít tài nguyên cần quản lý | Blast radius lớn, khó tách quyền và vòng đời |
| Tách theo prod / staging / dev | Giảm nguy cơ dùng nhầm khóa giữa môi trường | Cần quản trị và restore theo môi trường |
| Tách theo domain, độ nhạy cảm hoặc dataset | Dễ gắn IAM và chính sách vòng đời | Nhiều key, grant, audit, quota và chi phí hơn |
| Một DEK cho mỗi object/partition | Giới hạn phạm vi lộ khóa dữ liệu | Có chi phí tạo khóa/metadata; cần SDK/dịch vụ tối ưu |

Một khởi điểm hợp lý cho lakehouse là **cô lập khóa theo môi trường và miền dữ liệu nhạy cảm**, kết hợp DEK ngắn hạn theo đơn vị dữ liệu do dịch vụ quản lý. Độ chi tiết thực tế phải dựa trên threat model, quy mô, giới hạn KMS và khả năng khôi phục; không mặc định “mỗi file một KEK” là tốt nhất.

## 5. KMS, HSM, secret manager và phân quyền

Ba hệ thống có vai trò khác nhau:

| Thành phần | Nhiệm vụ chính | Ví dụ sử dụng |
| --- | --- | --- |
| **KMS** | Quản lý key identifier, policy, thao tác mã hóa/giải mã hoặc wrap/unwrap, audit | KEK cho object storage, database, job |
| **HSM** | Thiết bị/phân vùng chuyên dụng bảo vệ vật liệu khóa và thực thi thao tác mật mã | Nền tảng bảo vệ một số khóa KMS hoặc yêu cầu kiểm soát cao |
| **Secrets Manager** | Lưu/luân chuyển mật khẩu, API token, credential, chứng chỉ và secret ứng dụng | Credential kết nối CDC, database, broker |

**KMS không thay thế Secrets Manager** và ngược lại: mật khẩu database không nên được coi là DEK; DEK/KEK không nên được xuất ra cấu hình YAML như một password. Trường hợp chứng chỉ mTLS, private key cần nằm trong kho secret hoặc thiết bị bảo vệ khóa phù hợp và có cơ chế cấp phát/gia hạn riêng.

### 5.1. Tách vai trò điều khiển và sử dụng khóa

| Identity | Quyền điển hình | Không nên có |
| --- | --- | --- |
| **Key administrator** | Tạo khóa, đặt rotation/policy, xem cấu hình, quản lý vòng đời theo quy trình | Mặc định không cần đọc bảng dữ liệu hay giải mã dữ liệu |
| **Ingestion writer** | Mã hóa/ghi vào Bronze và dùng KMS theo scope cần thiết | Không được tùy ý đọc mọi dataset hoặc giải mã toàn miền |
| **Transformation service** | Đọc input đã được cấp quyền, dùng KMS/decrypt trong phạm vi input và encrypt output | Không có quyền quản trị/xóa khóa |
| **Analytics reader** | SELECT bảng/column được cấp quyền, giải mã qua engine nếu cần | Không được gọi API KMS trực tiếp nếu engine đã làm thay |
| **Security auditor** | Đọc audit log, metadata chính sách và cảnh báo | Không được tự cấp quyền decrypt hay xuất dữ liệu |

**Hai cổng kiểm soát độc lập:** được phép `SELECT` hoặc `GET object` và được phép dùng **khóa tương ứng**. Quyền đọc dữ liệu nhưng thiếu quyền giải mã sẽ gây lỗi (có thể là lỗi cấu hình); quyền `kms:Decrypt` đơn lẻ cũng không có nghĩa được đọc mọi object. Chính sách thực tế có thể cho phép storage service gọi KMS **thay mặt** principal, do đó phải kiểm tra cách identity, grant và key policy kết hợp trên nền tảng đang dùng.

Tránh quyền wildcard trên toàn bộ khóa, tránh gộp administrator và data reader, tránh chia sẻ KEK production với dev/test. Nên gắn key policy/grant với **workload identity**, nhóm quản lý, tài nguyên nguồn, môi trường và điều kiện ngữ cảnh ở mức nền tảng hỗ trợ; xem xét nguyên tắc **separation of duties** và quy trình thay đổi có phê duyệt.

### 5.2. Ví dụ chính sách ở mức ý tưởng

~~~yaml
# Mẫu ý tưởng, không phải IAM policy của một cloud vendor.
keyPolicy:
  keyRef: kms/prod/commerce/bronze
  keyAdministrators:
    - role: security-key-admin
      actions: [manage_metadata, rotate, disable_with_approval]
  grants:
    - principal: workload:bronze-ingestor-prod
      actions: [encrypt, generate_data_key]
      context:
        environment: prod
        dataDomain: commerce
    - principal: workload:spark-silver-prod
      actions: [decrypt, generate_data_key, encrypt]
      context:
        environment: prod
        dataDomain: commerce
  audit:
    enabled: true
  deletion:
    approvalRequired: true
    recoveryWindowRequired: true
~~~

Ở môi trường thật, cần kết hợp **data access policy**, **KMS key policy**, service grant và network controls; tệp khai báo trên không thực thi quyền nào cho đến khi được chuyển thành policy hợp lệ của nền tảng.

## 6. Quản lý vòng đời khóa

~~~mermaid
flowchart LR
    C["Tạo / nhập khóa"] --> A["Kích hoạt + gán policy"]
    A --> U["Sử dụng + audit"]
    U --> R["Xoay vòng / thay KEK"]
    R --> U
    U --> D["Vô hiệu hóa có kiểm soát"]
    D --> X["Thu hồi / hủy sau retention"]
    D --> A
~~~

### 6.1. Tạo và phân phối khóa

- Tạo khóa bằng KMS/HSM hoặc trình tạo số ngẫu nhiên an toàn của nền tảng; không tự sinh từ mật khẩu, timestamp hoặc mã nguồn.
- Định danh key bằng ID/bản phát hành quản lý được; **alias** có thể thay đổi trỏ tới khóa khác, nên không được là thông tin duy nhất để giải mã dữ liệu cũ.
- Không lưu key material trong Git, image container, environment dump hoặc notebook. Nếu dùng khóa do khách hàng tự nhập (BYOK), phải có thủ tục import và backup phù hợp; mất bản khóa nguồn có thể làm phục hồi khó hoặc không thể.
- Lưu metadata để truy ra object/partition nào sử dụng key nào, nhưng giữ access control cho chính metadata này.

### 6.2. Xoay vòng không đồng nghĩa mã hóa lại dữ liệu cũ

Phân biệt ba hành động:

| Hành động | Điều xảy ra | Tác động dữ liệu đã lưu |
| --- | --- | --- |
| **Rotate KEK version** | Dữ liệu mới dùng phiên bản khóa mới theo cơ chế KMS | Object cũ thường vẫn cần phiên bản khóa cũ để giải mã |
| **Rewrap DEK** | Giải bọc DEK và bọc lại bằng KEK mới theo quy trình được kiểm soát | Có thể không cần mã hóa lại toàn bộ file, nhưng phải cập nhật wrapped DEK/metadata an toàn |
| **Re-encrypt data** | Giải mã nội dung rồi mã hóa lại bằng DEK/thuật toán/key khác | Có thể tốn I/O lớn, cần kiểm soát snapshot, tính toàn vẹn và rollback |

Nhiều dịch vụ lưu trữ có cơ chế tự động rotation nhưng **không tự mã hóa lại tất cả object lịch sử**. Muốn thu hẹp rủi ro do một khóa bị lộ, cần đánh giá mức độ lộ, khả năng rewrap/re-encrypt, bản sao backup và khả năng còn dữ liệu bị đánh cắp trước đó. Chỉ bật rotation không xóa bỏ rủi ro của ciphertext đã bị sao chép và khóa cũ bị lộ.

### 6.3. Vô hiệu hóa, xóa khóa và khôi phục

Vô hiệu hóa key dùng để mã hóa bảng đang phục vụ có thể khiến **toàn bộ truy vấn, job Spark, phục hồi backup hoặc đọc checkpoint thất bại**. Trước khi vô hiệu hóa/xóa, cần:

1. Liệt kê data object, snapshot, backup, bản sao liên vùng và tất cả service đang phụ thuộc key.
2. Kiểm tra có khóa/phiên bản khác giải mã được dữ liệu cần giữ hay chưa; thực hành khôi phục ở môi trường cô lập có kiểm soát.
3. Phối hợp owner, security và vận hành, tuân theo retention/legal hold và giai đoạn phục hồi có thể hoàn tác theo dịch vụ.
4. Theo dõi lỗi decrypt và dừng quyết định hủy nếu còn consumer hợp lệ phụ thuộc.
5. Chỉ hoàn tất hủy khóa khi chính sách dữ liệu cho phép và không còn dữ liệu cần truy cập được bảo vệ duy nhất bởi khóa đó.

**Crypto erasure** là làm dữ liệu đã mã hóa trở nên không thể giải mã bằng cách hủy khóa duy nhất cần thiết. Khẳng định này chỉ đúng nếu không tồn tại plaintext, DEK/KEK sao lưu, bản sao dữ liệu khác hoặc đường giải mã thay thế; vì vậy không thể dùng như lời đảm bảo xóa dữ liệu khi chưa kiểm kê đầy đủ.

### 6.4. Độ sẵn sàng và khôi phục thảm họa

KMS/HSM là phụ thuộc vận hành quan trọng. Thiết kế phải xét độ trễ và quota gọi API, nguy cơ throttling, mất kết nối KMS, sai quyền sau deploy, phục hồi chéo vùng và chính sách lưu khóa trong vùng dữ liệu. Không ghi DEK bản rõ ra đĩa để “dự phòng khi KMS hỏng”.

Nếu cần cache DEK trong bộ nhớ, chỉ dùng cơ chế được SDK/dịch vụ hỗ trợ với thời hạn và giới hạn phù hợp; audit và mô hình rủi ro phải xét DEK đang được cache. Khi KMS không sẵn sàng và không có cách giải mã an toàn được phê duyệt, pipeline phải **dừng phát hành/dừng xử lý dữ liệu nhạy cảm theo thiết kế**, giữ bản mã và đưa ra cảnh báo.

## 7. Ví dụ xuyên suốt: lakehouse xử lý đơn hàng

**Giả định:** doanh nghiệp có ba nhóm bảng:

| Tầng | Dataset | Phân loại | Biện pháp chính |
| --- | --- | --- | --- |
| Bronze | `bronze.order_events` gồm email và event gốc | Confidential | Broker TLS, object encryption với key `commerce-bronze-prod`, giới hạn connector và Spark đọc |
| Silver | `silver.orders` có `customer_token`, thông tin đơn đã chuẩn hóa | Confidential | Object encryption với key `commerce-silver-prod`, tokenization, column-level access |
| Gold | `gold.daily_sales` tổng hợp theo ngày/cửa hàng | Internal sau đánh giá phân loại | Object encryption với key `commerce-analytics-prod`, quyền query theo role |

Tên dataset và key trên chỉ là **giả định đào tạo**, không mô tả hệ thống có thật.

**Bước 1 — Thu thập.** CDC connector xác thực với broker qua TLS, broker xác thực principal và topic ACL; dữ liệu từ broker đến Spark cũng qua kênh được cấu hình mã hóa. Secret cho client/certificate được lấy từ kho bí mật thay vì lưu trong Git.

**Bước 2 — Ghi Bronze.** Spark/ingestion service ghi object qua HTTPS vào bucket buộc bật encryption với khóa đúng môi trường. Nếu policy từ chối object không mã hóa hoặc không dùng đúng key, ghi phải thất bại và job báo lỗi; không tự tạo bucket “tạm” thiếu bảo vệ.

**Bước 3 — Biến đổi.** Spark đọc Bronze bằng workload identity được cấp quyền. Ổ tạm, checkpoint và spill được bảo vệ theo cấu hình cluster; pipeline token hóa email/id theo quy tắc đã phê duyệt, ghi Silver bằng key và quyền riêng. Log chỉ ghi batch ID, số dòng xử lý và mã lỗi, không ghi dữ liệu định danh.

**Bước 4 — Mô hình hóa Gold.** dbt/SQL engine chỉ có quyền đọc đúng Silver dataset, ghi bảng Gold đã tổng hợp, áp dụng kiểm thử chất lượng. Warehouse/SQL session dùng TLS; key của bảng Gold có thể khác key Bronze, tùy phân tách miền và chính sách.

**Bước 5 — Truy vấn và vận hành.** BI được phép SELECT bảng Gold qua engine. Việc storage/engine giải mã object bằng KMS không cấp cho BI khả năng tự đọc Bronze. Audit nối được yêu cầu truy vấn với identity, tập dữ liệu, thao tác key liên quan, quyết định policy và thời điểm.

### 7.1. Khi một thao tác giải mã thất bại

Giả sử Spark job Silver báo lỗi truy cập KMS sau khi key policy được cập nhật. Các bước phân tích:

1. Xác định lỗi cụ thể là **không có quyền đọc object**, **không có quyền sử dụng key**, **sai encryption context**, key bị disable hay KMS unavailable. Những lỗi này cần xử lý khác nhau.
2. Truy ra key ID, object ID và workload identity qua log đã che thông tin nhạy cảm, kiểm tra thay đổi policy gần nhất và audit KMS.
3. Không cấp tạm quyền giải mã toàn bộ key để “cho chạy”; sửa grant theo đúng principal, dataset và hành động cần thiết.
4. Replay batch idempotent sau khi đã kiểm tra quyền; xác minh Silver không ghi thiếu/nhân đôi dữ liệu và quality gates vẫn đạt.
5. Nếu không thể phục hồi kịp, công bố trạng thái **stale/failed**, báo owner và consumer thay vì tạo bảng Gold thiếu dữ liệu nhưng hiển thị thành công.

## 8. Thiết kế kiểm soát bằng chính sách khai báo

DataOps nên biến các yêu cầu mã hóa thành tiêu chí kiểm tra tự động trong CI/CD và cổng triển khai.

~~~yaml
# Mô tả chính sách kiểm tra mẫu; không phải file cấu hình của cloud vendor.
assetPolicy:
  asset: lakehouse.prod.bronze.order_events
  classification: confidential
  transit:
    tlsRequiredOnEveryExternalHop: true
    verifyPeerIdentity: true
    noPlaintextFallback: true
  atRest:
    allDataObjectsEncrypted: true
    requiredKeyRef: kms/prod/commerce/bronze
    include:
      - data_files
      - transaction_logs
      - checkpoints
      - backups
      - staging_and_spill
  keys:
    authorizedWriters:
      - workload:bronze-ingestor-prod
    authorizedReaders:
      - workload:spark-silver-prod
    auditRequired: true
    rotationProcedureDocumented: true
  onViolation: block_deployment_or_publication
~~~

Một hợp đồng như trên chỉ có tác dụng nếu được **kiểm tra tại vị trí thực thi**: policy của storage, cấu hình broker, quyền workload, cấu hình cluster, security tests của query engine và trạng thái KMS. Cấu hình trong repository không đủ để chứng minh hệ thống đã thực thi.

### 8.1. Phân loại mức nghiêm trọng

| Kiểm tra | Khi vi phạm | Xử lý gợi ý |
| --- | --- | --- |
| Truyền dữ liệu Confidential qua HTTP/plaintext | Nguy cơ lộ bản rõ trên chặng mạng | **Block** endpoint/pipeline; sửa TLS và xác minh |
| Server certificate không xác minh được | Có nguy cơ kết nối sai đầu cuối | **Block** và cảnh báo; kiểm tra CA, SAN, chain, expiry |
| Object mới không được mã hóa hoặc dùng sai KMS key | Vi phạm policy lưu trữ | **Block write/publication** và điều tra dữ liệu đã ghi |
| Workload có quyền decrypt toàn bộ các domain | Vượt phạm vi quyền tối thiểu | Chặn deploy policy mới; thu hẹp quyền, đánh giá lịch sử |
| Key sắp hết hiệu lực hoặc chứng chỉ sắp hết hạn | Sắp có lỗi availability | Cảnh báo sớm, gia hạn/rotation có thử nghiệm |
| KMS API throttling hoặc permission denied | Job không thể mã hóa/giải mã theo thiết kế | Retry có giới hạn nếu phù hợp, cảnh báo và dừng an toàn |
| Backup không thể restore do thiếu key | Rủi ro mất dữ liệu/không thể khôi phục | Xem là lỗi DR nghiêm trọng; duy trì khóa và khắc phục backup |

## 9. Giám sát, audit và kiểm thử

### 9.1. Chỉ số cần theo dõi

| Nhóm | Chỉ số/vết kiểm tra | Câu hỏi vận hành |
| --- | --- | --- |
| TLS | Phiên bản đang dùng, tỷ lệ bắt tay lỗi, chứng chỉ sắp hết hạn | Có endpoint dùng giao thức yếu, sai CA hay hết hạn không? |
| At rest | Tỷ lệ object được mã hóa đúng key, số bucket/volume thiếu mã hóa | Có bản sao dữ liệu vượt ngoài policy không? |
| KMS | Số lần encrypt/decrypt, permission denied, throttling, latency | Key nào bị lạm dụng hoặc gây lỗi xử lý? |
| Phân quyền | Grant/policy drift, thay đổi admin, role có quyền decrypt rộng | Có đường tắt vượt quyền tối thiểu không? |
| Vòng đời | Tuổi khóa, rotation due, key disabled, phụ thuộc backup | Có nguy cơ xóa nhầm key còn dùng không? |
| DataOps | Job thất bại do crypto, độ trễ xử lý, trạng thái publish | Bảo mật có làm pipeline hỏng âm thầm không? |

Các ngưỡng cảnh báo phải phù hợp tốc độ xử lý, SLA và rủi ro của tổ chức. Ví dụ **minh họa**: cảnh báo chứng chỉ trước khi hết hạn 14 ngày; chặn phát hành ngay nếu không chứng minh được mã hóa at rest theo chính sách của dữ liệu Confidential. Không xem các ngưỡng này là mặc định của mọi nền tảng.

### 9.2. Bộ phép thử tối thiểu

| Tình huống | Kết quả cần đạt |
| --- | --- |
| Client kết nối bằng TLS hợp lệ | Kênh được thiết lập và có identity hợp lệ; policy dữ liệu vẫn được áp dụng |
| Client bỏ xác minh server cert hoặc dùng cert sai hostname | Kết nối bị từ chối; không có đường fallback plaintext |
| Object/backup mới được lưu không đúng key | Storage/pipeline từ chối hoặc phát hiện, đưa về trạng thái vi phạm trước publish |
| Dev workload cố đọc Bronze production | Bị từ chối dù biết tên bucket/đường dẫn và key alias |
| Job Silver thiếu `Decrypt` trên đúng key | Job không lấy được plaintext; log ghi mã lỗi, không ghi dữ liệu nhạy cảm |
| Spark executor ghi spill/checkpoint | Vùng lưu tạm nằm trong phạm vi mã hóa và ACL đã kiểm chứng |
| Key được rotate | Dữ liệu mới dùng version/key đúng chính sách và dữ liệu cũ vẫn restore/decrypt được |
| Key cũ bị disable thử trong môi trường cô lập | Hệ thống cho thấy dependency nào lỗi; quy trình khôi phục/rollback có hiệu lực |
| KMS không sẵn sàng hoặc throttling | Retry theo thiết kế, không vô hiệu bảo mật để tiếp tục; không tạo kết quả thiếu mà báo thành công |
| Backup restore tại vùng dự phòng | Dữ liệu giải mã được dưới danh tính và key policy đã chuẩn bị, bản khôi phục có kiểm tra chất lượng |

Khi kiểm thử packet capture, log mạng hoặc tracing, phải tránh ghi bản rõ/credential của dữ liệu thật vào công cụ quan sát. Nên dùng dữ liệu mẫu không nhạy cảm trong môi trường kiểm thử và bằng chứng cấu hình/thỏa thuận giao thức.

### 9.3. Audit liên kết xuyên tầng

Để điều tra một lần đọc dữ liệu, kết hợp **principal/workload identity**, request/job ID, dataset/object, thời điểm, kết quả xác thực, quyết định policy và sự kiện KMS liên quan. Không giả định một lời gọi `Decrypt` luôn tương ứng một truy vấn: các dịch vụ có cache, xử lý batch hoặc gọi KMS thay mặt nhiều thao tác. Hệ thống audit cần diễn giải đúng cách provider phát sinh sự kiện, đồng thời giới hạn quyền truy cập audit log và giữ thời hạn theo chính sách.

## 10. Lỗi thiết kế thường gặp

1. **“Có VPN nên không cần TLS”:** VPN chỉ bảo vệ phạm vi được thiết lập và không thay yêu cầu xác thực đầu cuối của từng service.
2. **“Bật encryption của bucket là đủ”:** còn checkpoint, spill, snapshot, transaction log, cache và xuất dữ liệu sang nơi khác.
3. **“SSE-KMS ngăn mọi truy cập trái phép”:** chủ thể có quyền trên cả data và key có thể nhận bản rõ; IAM và chính sách phân quyền vẫn bắt buộc.
4. **“Bật mTLS nghĩa là đã có authorization”:** chứng chỉ xác thực danh tính service; quyền topic/table/API là lớp riêng.
5. **“Rotate key làm dữ liệu cũ an toàn ngay”:** dữ liệu cũ còn phụ thuộc key version cũ; nếu khóa lộ phải đánh giá việc rewrap/re-encrypt và bản sao đã bị mất.
6. **“Xóa key đồng nghĩa xóa sạch mọi dữ liệu”:** plaintext, cache, DEK sao lưu hoặc bản copy dùng key khác vẫn có thể tồn tại.
7. **“Log lỗi để debug thì ghi ciphertext, key, token vào cũng được”:** bí mật và payload nhạy cảm có thể bị lộ qua log, artifact hoặc telemetry.
8. **“KMS outage thì chuyển sang lưu plaintext tạm”:** tạo lỗ hổng nghiêm trọng; thay bằng dừng an toàn, hàng đợi và quy trình replay.

## 11. Bài tập thiết kế và tự đối chiếu

### Đề bài

Đội Data Engineering chạy pipeline **CDC → Kafka → Spark → lakehouse Bronze/Silver → dbt → Gold → BI**. Bronze chứa `customer_email`, Silver chứa `customer_token`; Gold tổng hợp số đơn theo ngày. Dữ liệu Bronze và Silver là **Confidential**. Các job chạy ở production và dev, cần backup có thể khôi phục. Trong bản thiết kế ban đầu:

- Kafka producer dùng TLS nhưng Spark consumer kết nối broker bằng plaintext.
- Bucket Bronze mã hóa bằng KMS, còn Spark checkpoint nằm trên volume chưa xác minh mã hóa.
- Một service account dùng chung cho dev và prod có quyền `Decrypt` mọi key của organization.
- Nhóm dự kiến đổi key Bronze vào đầu tháng sau và xóa key cũ ngay, dù còn backup 90 ngày.

Hãy trả lời:

1. Chỉ ra **bốn vấn đề** về bảo mật hoặc tính sẵn sàng và nêu ranh giới bị ảnh hưởng.
2. Thiết kế mã hóa khi truyền cho từng chặng Kafka → Spark, Spark → storage, dbt → warehouse và warehouse → BI. Phân biệt TLS/mTLS với quyền đọc topic/bảng.
3. Đề xuất phạm vi key cho Bronze, Silver, Gold và cách tách quyền của ingestion, Spark transformation, BI, security administrator.
4. Mô tả các bước an toàn khi rotate KEK Bronze mà vẫn đọc được object cũ và khôi phục được backup 90 ngày.
5. Đề xuất ít nhất năm phép kiểm tra trong CI/CD hoặc chạy định kỳ; quy định điều kiện nào phải **chặn phát hành**.

### Gợi ý tự đối chiếu

- **Vấn đề:** chặng Kafka → Spark không có TLS; checkpoint chưa được bảo vệ; service account có quyền decrypt quá rộng và không tách môi trường; xóa key cũ có thể khiến object/backup cũ không thể phục hồi.
- **Truyền dữ liệu:** dùng TLS có xác minh cert ở mọi chặng; mTLS nếu cần xác thực workload, hoặc cơ chế identity được phê duyệt. Kafka ACL, warehouse roles, storage IAM và BI authorization vẫn được cấu hình riêng.
- **Key:** ít nhất tách production/dev, phân chia key theo miền dữ liệu nhạy cảm và luồng sử dụng. Ingestion chỉ cần quyền ghi/encrypt tương ứng; Spark được decrypt input và encrypt output đúng phạm vi; BI chỉ truy vấn Gold đã cho phép; security admin quản lý vòng đời mà không mặc định được đọc dữ liệu.
- **Rotation:** kiểm kê object, snapshot và backup; chuẩn bị key mới/policy/grant, thử giải mã dữ liệu cũ; đổi mặc định mã hóa dữ liệu mới; rewrap hoặc re-encrypt khi có yêu cầu; xác nhận restore thành công trước khi vô hiệu hóa hay hủy key cũ theo retention.
- **Kiểm thử:** kiểm tra TLS/cert từng chặng, chính sách encryption của object và checkpoint, IAM/KMS least privilege, test dev không đọc production, cảnh báo bất thường KMS, kiểm tra backup restore và rehearsal rotation. Thiếu TLS bắt buộc, sai key của dữ liệu Confidential hoặc không xác minh được mã hóa tại điểm công bố là lỗi **block**.

**Điểm cần nhớ:** bảo mật dữ liệu trong lakehouse là một chuỗi ranh giới liên tục. **TLS** bảo vệ chặng truyền; **encryption at rest** bảo vệ các bản lưu; **KMS và quản trị khóa** kiểm soát năng lực giải mã; **IAM, kiểm thử, giám sát và DataOps** bảo đảm những cấu hình đó thực sự được áp dụng xuyên suốt vòng đời dữ liệu. Một chặng plaintext, một bản checkpoint chưa mã hóa hoặc một quyền decrypt quá rộng đều có thể làm giảm hiệu quả của những lớp còn lại.
