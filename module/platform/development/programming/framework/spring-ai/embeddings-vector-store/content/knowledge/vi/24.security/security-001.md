# Quản lý khóa API, tài khoản kho vector và kết nối được mã hóa

Ứng dụng Spring AI thường kết nối với ít nhất hai hệ thống bên ngoài: nhà cung cấp embedding model và vector store. Mỗi kết nối có danh tính, credential, quyền hạn và ranh giới tin cậy riêng. Một API key bị lộ có thể làm phát sinh chi phí hoặc cho phép người khác gọi model; một tài khoản database quá rộng có thể cho phép đọc, sửa hoặc xóa toàn bộ kho tri thức; một kết nối không xác minh chứng thư có thể bị chuyển hướng đến máy chủ giả mạo.

Vì vậy, bảo mật vector application cần được thiết kế xuyên suốt từ lúc lấy secret, xác thực provider, kết nối database, phân quyền truy cập Document đến lúc xoay vòng credential. Spring AI cung cấp abstraction để gọi EmbeddingModel và VectorStore, còn việc quản lý danh tính, secret và TLS vẫn phụ thuộc vào Spring Boot, client SDK và backend cụ thể.

Bài học tập trung vào ba nhóm tài sản: API key của embedding provider, tài khoản dịch vụ của vector store và vật liệu mật mã dùng để bảo vệ kết nối. Mục tiêu là để mỗi thành phần chỉ có quyền cần thiết, credential có vòng đời rõ ràng và dữ liệu không đi qua kết nối không được xác thực.

Sau bài học, bạn có thể:

- Xác định tài sản và ranh giới tin cậy trong pipeline embedding và retrieval.
- Tách API key của model khỏi tài khoản database và quyền quản trị.
- Đưa secret ra khỏi source code và file cấu hình được commit.
- Dùng Spring Boot externalized configuration và configuration tree để nạp secret.
- Tạo database role theo nguyên tắc least privilege.
- Bật TLS và xác minh chứng thư máy chủ cho kết nối vector store.
- Xoay vòng, thu hồi và kiểm toán credential.
- Bảo vệ nội dung, embedding, metadata và log trong hệ thống RAG.
- Kiểm thử các trường hợp credential hết hạn, certificate sai và truy cập vượt quyền.

## 1. Xác định tài sản và ranh giới tin cậy

Một pipeline thường có luồng:

~~~mermaid
flowchart LR
    U[Người dùng hoặc hệ thống gọi API] --> A[Spring Boot application]
    A -->|API key hoặc workload identity| E[Embedding provider]
    A -->|DB account và TLS| V[VectorStore]
    A -->|Workload identity| S[Secret manager]
    O[Operator / migration job] -->|Admin credential riêng| V
~~~

Các ranh giới cần đánh giá:

| Tài sản | Rủi ro khi bị lộ hoặc bị sửa | Biện pháp chính |
|---|---|---|
| Provider API key | Gọi model trái phép, phát sinh chi phí, lộ quota | Secret manager, scope nhỏ, rotation, quota |
| Database username/password hoặc token | Đọc, sửa, xóa dữ liệu vector | Role riêng, quyền tối thiểu, credential ngắn hạn |
| TLS private key và client certificate | Giả mạo client hoặc giải mã/đánh chặn tùy loại khóa | Secret storage, ACL, rotation và thu hồi |
| CA certificate/trust material | Tin nhầm máy chủ nếu trust store bị thay đổi | Quản lý nguồn phát hành và kiểm tra fingerprint |
| Nội dung tài liệu gốc | Lộ dữ liệu cá nhân, bí mật kinh doanh hoặc thông tin nội bộ | Data classification, access control, encryption |
| Embedding và metadata | Rò rỉ ngữ nghĩa, thực thể hoặc quan hệ nhạy cảm | Giới hạn quyền, giảm metadata, bảo vệ at-rest |
| Query và retrieved context | Lộ thông tin qua log, trace hoặc telemetry | Redaction, retention và access policy |
| Native client và admin API | Vượt qua giới hạn của VectorStore abstraction | Tách adapter, service account và audit |

Embedding là dữ liệu dẫn xuất từ nội dung. Không nên xem vector là dữ liệu đã ẩn danh hoặc không nhạy cảm. Vector và metadata vẫn có thể tiết lộ chủ đề, thực thể, quan hệ hoặc thông tin về tài liệu gốc.

### 1.1. Tách ba loại danh tính

Một hệ thống tối thiểu nên phân biệt:

1. **Danh tính gọi model**: API key hoặc workload identity được phép gọi embedding provider.
2. **Danh tính runtime của vector store**: tài khoản ứng dụng dùng để tìm kiếm hoặc ghi Document.
3. **Danh tính quản trị**: tài khoản migration hoặc operator được phép tạo index, schema, user và policy.

Không dùng một credential quản trị cho cả ba mục đích. Khi API key model bị lộ, kẻ tấn công không nên tự động có quyền truy cập database. Khi tài khoản runtime bị lộ, nó không nên có quyền tạo user, cấp quyền hoặc xóa database.

### 1.2. Xác định dữ liệu nào được gửi ra ngoài

Trước khi gọi EmbeddingModel, xác định loại nội dung được phép gửi đến provider:

- Tài liệu công khai có thể được xử lý theo chính sách thông thường.
- Tài liệu nội bộ cần được phân loại và giới hạn theo hợp đồng, vùng dữ liệu và chính sách tổ chức.
- Dữ liệu cá nhân, bí mật xác thực, access token và private key không nên được đưa vào embedding request nếu không có yêu cầu hợp lệ và biện pháp bảo vệ cụ thể.
- Metadata cũng phải được xem xét; tên khách hàng, email, mã hợp đồng hoặc nhãn phân loại có thể nhạy cảm dù phần content đã được làm sạch.

Nên có bước redaction hoặc minimization trước khi tạo Document và embedding. Không dựa vào việc vector không đọc được như văn bản để bỏ qua kiểm soát dữ liệu.

## 2. Quản lý API key của EmbeddingModel

Spring AI dùng các property theo từng provider. Ví dụ với OpenAI, property chung là spring.ai.openai.api-key; cấu hình embedding có thể dùng spring.ai.openai.embedding.api-key để override key chung. Nếu ứng dụng dùng nhiều provider, mỗi provider có credential và endpoint riêng.

Không đặt giá trị thật của API key trong application.yml, application.properties, source code, Dockerfile hoặc file được commit. File cấu hình chỉ nên chứa tên property hoặc placeholder.

### 2.1. Dùng biến môi trường cho môi trường triển khai

Ví dụ application.yml:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

Ứng dụng nhận OPENAI_API_KEY từ môi trường do platform cấp. Giá trị secret được thiết lập trong secret store của runtime hoặc pipeline triển khai. Không in giá trị biến môi trường trong log để debug.

Đối với môi trường local, dùng cơ chế secret riêng của máy phát triển hoặc secret manager. Không đưa file local chứa key vào Git; thêm file đó vào ignore rule và kiểm tra trước khi commit.

### 2.2. Nạp secret bằng Spring Boot configuration tree

Spring Boot hỗ trợ prefix configtree để đọc file secret được mount thành cây thư mục. Ví dụ:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
~~~

Platform có thể mount các file:

~~~text
/run/secrets/
  spring.ai.openai.api-key
  spring.datasource.username
  spring.datasource.password
~~~

Tên file trở thành property key; nội dung file là giá trị. Cách này phù hợp với Kubernetes Secret volume, Docker secrets hoặc môi trường có cơ chế mount secret tương tự. Quyền đọc thư mục và file phải giới hạn cho process cần dùng.

Nếu dùng configtree cho một secret, không cần khai báo thêm placeholder cho chính property đó. Hãy chọn một nguồn cấu hình rõ ràng để tránh vô tình ghi đè bằng giá trị cũ.

### 2.3. Dùng secret manager

Với môi trường production, ưu tiên dịch vụ quản lý secret chuyên dụng hoặc cơ chế workload identity của cloud platform. Secret manager cần hỗ trợ:

- Phân quyền đọc theo từng secret hoặc secret version.
- Audit ai hoặc workload nào đã đọc secret.
- Rotation, expiration và revocation.
- Phân tách môi trường development, staging và production.
- Lấy secret khi runtime khởi động hoặc theo cơ chế refresh được hỗ trợ.
- Quản lý metadata như owner, purpose, consumer và ngày cần rotation.

Spring Cloud Vault và các integration của cloud provider có thể đưa secret vào Spring Environment. Dù dùng công cụ nào, quyền truy cập secret phải được cấp cho workload identity, không cấp rộng cho mọi developer hoặc mọi service.

### 2.4. Không nhầm externalized configuration với secret encryption

Spring Boot hỗ trợ externalized configuration, nhưng bản thân Spring Boot không tự mã hóa mọi giá trị property được lưu trong file. Đưa password ra file ngoài JAR không tự động làm file đó an toàn. Cần bảo vệ nguồn cấu hình bằng filesystem ACL, secret manager, volume encryption và quyền truy cập của runtime.

Tránh các cách truyền secret dễ bị lộ:

- Ghi API key trực tiếp trong YAML hoặc Java constant.
- Đặt secret trong command-line argument có thể xuất hiện trong process list.
- Đưa secret vào Docker build argument hoặc image layer.
- In toàn bộ Environment, request header hoặc connection URL vào log.
- Gửi secret qua ticket, chat hoặc email không được phê duyệt.
- Lưu key trong test fixture, screenshot hoặc CI artifact.

## 3. Scope và vòng đời của API key

API key nên được tạo riêng theo ứng dụng, môi trường và mục đích. Ví dụ, key dùng cho embedding production không nên được dùng trong notebook thử nghiệm hoặc job batch không liên quan.

Khi provider hỗ trợ, giới hạn:

- Project, organization hoặc resource được phép sử dụng.
- Model hoặc API operation cần thiết.
- IP, network hoặc workload được phép gọi.
- Quota và spending limit.
- Thời hạn hiệu lực.
- Người hoặc nhóm chịu trách nhiệm.

Không phải provider nào cũng hỗ trợ mọi loại giới hạn. Hãy áp dụng các control mà provider thực sự cung cấp và bổ sung egress policy, rate limit và quota ở tầng ứng dụng.

### 3.1. Vòng đời secret

~~~mermaid
flowchart TD
    A[Tạo credential có scope nhỏ] --> B[Lưu vào secret manager]
    B --> C[Workload nhận credential]
    C --> D[Theo dõi sử dụng và expiry]
    D --> E{Đến hạn hoặc có dấu hiệu lộ?}
    E -->|Chưa| D
    E -->|Có| F[Tạo credential mới]
    F --> G[Cập nhật secret và rollout]
    G --> H[Xác minh kết nối mới]
    H --> I[Thu hồi credential cũ]
    I --> J[Audit và đóng vòng đời]
~~~

Vòng đời gồm tạo, cấp phát, sử dụng, xoay vòng, thu hồi và hết hạn. Secret không còn được sử dụng phải bị thu hồi, không chỉ xóa khỏi file cấu hình.

### 3.2. Quy trình xoay vòng API key

Khi provider cho phép nhiều key hoạt động đồng thời, có thể xoay vòng không gián đoạn:

1. Tạo key mới với scope và quota tương đương hoặc nhỏ hơn.
2. Ghi key mới vào secret manager dưới một version mới.
3. Rollout application để các instance nhận key mới.
4. Kiểm tra request embedding thành công và xác nhận provider ghi nhận key mới.
5. Theo dõi lỗi xác thực, quota và latency trong khoảng chuyển tiếp.
6. Thu hồi key cũ.
7. Kiểm tra log audit và xác nhận không còn workload dùng key cũ.

Nếu provider không cho phép hai key hoạt động song song, lập kế hoạch chuyển đổi có kiểm soát và khả năng rollback. Không xóa key cũ trước khi xác nhận các instance đã dùng key mới.

### 3.3. Xử lý khi key bị lộ

Khi phát hiện key trong Git, log, ticket hoặc máy phát triển:

1. Thu hồi hoặc vô hiệu hóa key ở provider càng sớm càng tốt.
2. Tạo key thay thế và cấp scope tối thiểu.
3. Cập nhật secret manager, rollout và kiểm tra request.
4. Tìm nơi key cũ từng xuất hiện: commit, build log, CI artifact, shell history, trace và bản backup.
5. Xóa hoặc hạn chế truy cập bản sao theo quy trình incident response; việc xóa lịch sử Git phải được cân nhắc vì làm thay đổi commit và ảnh hưởng người dùng khác.
6. Kiểm tra usage, IP, model, thời điểm và chi phí bất thường.
7. Ghi lại nguyên nhân, phạm vi ảnh hưởng và biện pháp phòng ngừa.

Xóa chuỗi key khỏi file hiện tại không làm key cũ mất hiệu lực. Chỉ provider mới có thể thu hồi credential ở phía họ.

## 4. Tách tài khoản vector store theo nhiệm vụ

Tài khoản kết nối database phải phản ánh đúng công việc của từng service.

| Danh tính | Quyền nên có | Quyền nên tránh |
|---|---|---|
| Retrieval runtime | SELECT hoặc quyền search cần thiết | CREATE ROLE, DROP, ALTER schema, quản trị index |
| Ingestion runtime | INSERT, UPDATE, DELETE trên bảng/collection được chỉ định | SUPERUSER, quyền quản trị database |
| Migration job | Tạo schema, extension, table và index trong phạm vi database | Dùng chung credential với API runtime |
| Operator | Quản lý user, backup, index hoặc cluster theo nhiệm vụ | Dùng credential này trong ứng dụng |
| Read-only analyst | Truy vấn dữ liệu đã được phê duyệt | Ghi hoặc xóa dữ liệu |

Có thể gộp retrieval và ingestion nếu ứng dụng nhỏ và có lý do vận hành rõ ràng, nhưng vẫn nên tách quyền quản trị schema và cluster khỏi runtime.

### 4.1. Ví dụ least privilege với PostgreSQL/PGvector

Giả sử vector table nằm trong schema rag. Tài khoản retrieval chỉ cần đọc:

~~~sql
CREATE ROLE vector_reader LOGIN;
GRANT CONNECT ON DATABASE knowledge TO vector_reader;
GRANT USAGE ON SCHEMA rag TO vector_reader;
GRANT SELECT ON TABLE rag.vector_store TO vector_reader;
~~~

Tài khoản ingestion có thể cần quyền ghi:

~~~sql
CREATE ROLE vector_ingest LOGIN;
GRANT CONNECT ON DATABASE knowledge TO vector_ingest;
GRANT USAGE ON SCHEMA rag TO vector_ingest;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE rag.vector_store TO vector_ingest;
~~~

Credential được cấp riêng qua secret manager hoặc cơ chế xác thực database. Không đặt password trong script migration hoặc commit.

Role runtime không nên là superuser, database owner hoặc role có quyền CREATE trên mọi schema. Nếu bảng dùng sequence hoặc function riêng, chỉ cấp quyền đúng object đó.

### 4.2. Tách schema migration khỏi ứng dụng runtime

PGvector integration có thể khởi tạo extension, table và index khi bật initialize-schema. Trong production, nên để migration job hoặc DBA tạo extension/schema/table/index bằng tài khoản quản trị có kiểm soát. Ứng dụng runtime dùng initialize-schema=false và chỉ nhận quyền đọc/ghi trên object đã tồn tại.

Việc tách này giảm rủi ro khi một lỗ hổng ở API runtime bị lợi dụng để thay đổi schema hoặc cài extension. Nó cũng giúp schema change có review, audit và rollback rõ ràng.

### 4.3. Redis ACL

Redis có thể dùng ACL user thay vì chia sẻ một password mặc định cho tất cả workload. Tạo user riêng cho ứng dụng và giới hạn:

- Key pattern mà user được phép truy cập.
- Command cần cho search, đọc và ghi.
- Nhóm command quản trị không cần thiết.
- Kết nối theo môi trường và service.

Không cấp command quản trị như CONFIG, FLUSHALL hoặc thao tác user/ACL cho tài khoản retrieval. Danh sách command cần thiết phụ thuộc Redis version, Redis Search và kiểu dữ liệu Hash/JSON được sử dụng; hãy kiểm tra lệnh thực tế của integration trước khi áp ACL.

Redis AUTH không mã hóa password trên đường truyền. Phải bật TLS và xác minh peer; chỉ bật password mà không có TLS vẫn để credential có nguy cơ bị nghe lén trên mạng.

## 5. Cấu hình kết nối PGvector an toàn

Spring AI PGVector dùng JDBC và Spring Boot DataSource. Credential phải được nạp từ secret source, còn URL cần bật TLS và xác minh server certificate.

Ví dụ application.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://pgvector.internal.example:5432/knowledge?sslmode=verify-full&sslrootcert=/run/secrets/postgres-ca.crt
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        schema-name: rag
        table-name: vector_store
~~~

Trong ví dụ này:

- sslmode=verify-full yêu cầu TLS, xác minh certificate chain và hostname của máy chủ.
- sslrootcert trỏ đến CA certificate được tin cậy.
- Username/password được cấp từ secret source.
- initialize-schema=false để runtime không tự tạo schema.

Hostname trong JDBC URL phải khớp với tên được cấp trong certificate. Không đổi sang IP tùy tiện nếu certificate không có SAN phù hợp.

### 5.1. Phân biệt mã hóa với xác thực máy chủ

TLS có nhiều mức:

| Cấu hình | Mã hóa | Xác minh CA | Xác minh hostname |
|---|---:|---:|---:|
| Không TLS | Không | Không | Không |
| TLS nhưng bỏ qua certificate validation | Có | Không | Không |
| verify-ca | Có | Có | Không |
| verify-full | Có | Có | Có |

Với pgJDBC, verify-full là lựa chọn phù hợp cho môi trường nhạy cảm vì kiểm tra cả CA và hostname. sslmode=require chỉ bảo đảm kết nối TLS được sử dụng; nếu không có CA validation phù hợp, nó không tương đương verify-full.

### 5.2. Client certificate và mutual TLS

Trong môi trường cần xác thực hai chiều, database có thể yêu cầu client certificate. Khi đó:

- Server certificate được kiểm tra bởi trust material của client.
- Client certificate được server kiểm tra theo CA được tin cậy.
- Private key của client phải được bảo vệ như một secret có giá trị cao.
- Cần có quy trình cấp, gia hạn và thu hồi certificate.

Mutual TLS không thay thế database authorization. Sau khi xác thực kết nối, PostgreSQL vẫn cần kiểm tra database role và quyền trên schema/table.

## 6. TLS cho các vector store khác

Không có một property TLS chung áp dụng cho mọi integration. Mỗi backend có client library, cơ chế trust store và tên property riêng.

| Backend | Cần cấu hình và xác minh |
|---|---|
| Redis | TLS trên client connection, peer verification, ACL user và CA trust |
| Elasticsearch/OpenSearch | HTTPS, CA trust, hostname verification, service account hoặc API key |
| MongoDB Atlas | TLS theo cấu hình driver, certificate validation và database user |
| Couchbase | TLS cho cluster connection, CA certificate và RBAC user |
| Neo4j | Bolt TLS/encryption, trust strategy và database user |
| Cassandra | Client-to-node TLS, truststore, tùy chọn client certificate và CQL role |
| Pinecone/Weaviate Cloud | HTTPS endpoint, API key và quyền theo index/tenant nếu provider hỗ trợ |
| Azure AI Search | HTTPS, API key hoặc Microsoft Entra identity và role phù hợp |
| Amazon Bedrock | HTTPS/TLS và AWS IAM credentials hoặc API key được giới hạn |

Không tắt certificate validation để khắc phục lỗi kết nối. Hãy kiểm tra CA chain, hostname, thời hạn certificate, đồng hồ hệ thống và cấu hình trust store.

### 6.1. Spring Boot SSL bundles

Spring Boot hỗ trợ SSL bundle dùng JKS, PKCS12 hoặc PEM để quản lý trust material và key material có tên. Bundle có thể được tham chiếu bởi các integration tương thích hoặc lấy ra dưới dạng SSLContext để cấu hình client.

Ví dụ trust bundle PEM:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        vector-store:
          truststore:
            certificate: file:/run/secrets/vector-store-ca.crt
~~~

Bundle trên chỉ định nghĩa trust material. Nó không tự động bật TLS cho mọi VectorStore hoặc mọi SDK. Phải kiểm tra integration/client cụ thể có hỗ trợ SSL bundle hoặc nhận SSLContext hay không, rồi cấu hình đúng cách.

Tính năng reload SSL bundle cũng phụ thuộc consumer. Không giả định thay file certificate sẽ tự động cập nhật connection pool hoặc mọi client hiện có. Nếu client không hỗ trợ reload, cần quy trình tái tạo client/pool an toàn.

### 6.2. TLS và mạng riêng

TLS bảo vệ dữ liệu trên đường truyền nhưng không thay thế network control. Nên:

- Đặt vector database trong private subnet hoặc private endpoint khi nền tảng hỗ trợ.
- Chỉ cho phép application subnet kết nối đến database port cần thiết.
- Giới hạn egress từ application đến embedding provider và secret manager.
- Không expose Redis, PostgreSQL hoặc vector database trực tiếp ra Internet nếu không cần.
- Tách management endpoint khỏi data endpoint.
- Dùng DNS nội bộ ổn định để certificate hostname validation hoạt động.

## 7. Bảo vệ nội dung, embedding và metadata

Khóa API và TLS chỉ bảo vệ danh tính và kết nối. Dữ liệu trong vector store vẫn cần phân loại và phân quyền.

### 7.1. Không đưa secret vào Document

Trước khi gọi EmbeddingModel, phát hiện và loại bỏ hoặc mask:

- API key, bearer token, session cookie.
- Database password và connection string.
- Private key, certificate private material.
- Mật khẩu người dùng hoặc câu trả lời khôi phục.
- Dữ liệu cá nhân không cần thiết cho mục đích truy xuất.

Không đưa secret vào metadata để thuận tiện filter. Metadata thường được trả cùng Document và có thể được log hoặc gửi đến LLM context.

### 7.2. Authorization phải được áp dụng ở server

Metadata filter như tenant_id hoặc department_id hữu ích để giới hạn retrieval, nhưng filter do client tự truyền không phải ranh giới bảo mật. Backend service phải lấy tenant và quyền từ authenticated principal hoặc policy engine, sau đó tự tạo filter.

Không cho người dùng gửi raw filter expression hoặc native query DSL. Nếu ứng dụng dùng native client để truy vấn, adapter phải áp dụng cùng authorization policy như đường VectorStore thông thường.

Với dữ liệu có yêu cầu cô lập cao, cân nhắc database/schema/index/namespace riêng hoặc role riêng thay vì chỉ dựa vào metadata filter. Cần kiểm thử cả trường hợp truy vấn sai tenant, thiếu metadata và tài liệu không có tenant tag.

### 7.3. Mã hóa dữ liệu lưu trữ

Mã hóa at-rest thường được cung cấp bởi database, storage volume hoặc cloud KMS. Kiểm tra:

- Data files và volume snapshot có được mã hóa không.
- Backup và replica có dùng cùng chính sách mã hóa không.
- KMS key có quyền truy cập và quy trình rotation riêng không.
- Log, export và temporary file có chứa content hoặc embedding không.
- Bản sao dữ liệu ở môi trường test có được bảo vệ tương đương không.

Mã hóa at-rest không ngăn người có quyền truy vấn hợp lệ đọc dữ liệu. Vẫn cần database role, tenant authorization, audit và retention policy.

## 8. Logging, tracing và quản lý lỗi

Không log API key, Authorization header, password, full JDBC URL có credential hoặc private key. Cần đặc biệt cẩn thận với debug log của HTTP client, JDBC driver, Redis client và exception chứa request details.

Log vận hành nên ưu tiên:

- Provider/backend và tên model/index.
- Request ID hoặc correlation ID.
- Thời gian, latency, retry count và mã lỗi.
- Identity/role đã được giả danh hóa.
- Kết quả authorization và lý do bị từ chối.
- Secret version ID hoặc credential reference, không phải secret value.

Nếu cần log query hoặc retrieved content để debug, áp dụng redaction, sampling, quyền truy cập riêng và retention ngắn. Không bật logging toàn bộ request body ở production nếu body có thể chứa tài liệu nội bộ.

Spring Boot Actuator và endpoint chẩn đoán cũng cần được bảo vệ. Không expose endpoint có thể hiển thị Environment, configuration properties, heap dump hoặc request data ra mạng công khai.

## 9. Quy trình rotation cho database credential và certificate

### 9.1. Xoay vòng database password

Nếu database hỗ trợ nhiều login role, dùng chuyển đổi theo hai danh tính:

1. Tạo role mới với quyền tối thiểu giống role cũ.
2. Đưa credential mới vào secret manager.
3. Rollout application hoặc tái tạo connection pool để mở kết nối bằng role mới.
4. Kiểm tra health, truy vấn đọc và ingestion ghi.
5. Theo dõi số connection còn dùng role cũ.
6. Thu hồi role cũ sau khi connection cũ đã đóng.
7. Ghi nhận thời điểm, người thực hiện và kết quả.

Đổi password của cùng một role có thể ảnh hưởng lần tạo connection mới trong khi connection pool hiện hữu vẫn giữ session cũ. Hãy kiểm tra semantics của database và pool; rotation phải bao gồm cả việc làm mới connection.

### 9.2. Gia hạn TLS certificate

Quy trình thay certificate:

1. Phát hành certificate mới với SAN/hostname đúng.
2. Cập nhật trust store nếu CA thay đổi.
3. Cài certificate mới lên server hoặc client theo kế hoạch.
4. Kiểm thử handshake và hostname verification trong môi trường staging.
5. Rollout client/server theo chiến lược tương thích.
6. Xác nhận các kết nối mới dùng certificate mới.
7. Thu hồi hoặc loại bỏ certificate cũ khi không còn phụ thuộc.

Nếu CA cũ và mới cần cùng tồn tại trong giai đoạn chuyển tiếp, trust store có thể tạm thời chứa cả hai. Sau khi toàn bộ workload đã chuyển, xóa CA cũ theo change record.

## 10. Ví dụ cấu hình tổng hợp cho ứng dụng Spring AI

Ví dụ sau minh họa cấu hình không chứa giá trị secret trực tiếp:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"

  datasource:
    url: jdbc:postgresql://pgvector.internal.example:5432/knowledge?sslmode=verify-full&sslrootcert=/run/secrets/postgres-ca.crt
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
    vectorstore:
      pgvector:
        initialize-schema: false
        schema-name: rag
        table-name: vector_store
~~~

Có thể dùng environment variables hoặc configtree cho từng property; tránh duy trì hai nguồn có thể ghi đè lẫn nhau. CA certificate không phải secret theo nghĩa credential, nhưng phải bảo vệ tính toàn vẹn vì thay CA có thể làm client tin một máy chủ giả.

Trong production:

- OPENAI_API_KEY chỉ có quyền gọi model cần thiết.
- VECTOR_DB_USERNAME và VECTOR_DB_PASSWORD thuộc role runtime, không phải role migration.
- PostgreSQL yêu cầu TLS và xác minh hostname.
- CA certificate được cung cấp qua nguồn tin cậy.
- Schema được tạo bởi migration job có quyền riêng.
- Egress và database ingress bị giới hạn ở network layer.
- Log không chứa key, password hoặc document content nhạy cảm.

## 11. Checklist kiểm thử bảo mật

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Khởi động khi thiếu API key | Fail fast hoặc báo lỗi cấu hình rõ ràng; không dùng key mặc định không an toàn |
| API key hết hạn hoặc bị thu hồi | Request bị từ chối; lỗi được xử lý mà không log key |
| Key của staging được dùng ở production | Bị ngăn bởi scope, policy hoặc quota phù hợp |
| Runtime DB user thử CREATE ROLE hoặc DROP TABLE | Bị từ chối |
| Retrieval user thử INSERT/DELETE | Bị từ chối |
| Kết nối PostgreSQL với certificate sai CA | TLS handshake thất bại |
| Kết nối PostgreSQL với hostname không khớp | verify-full từ chối kết nối |
| Redis không bật TLS trong môi trường yêu cầu TLS | Kết nối bị policy hoặc network control chặn |
| Truy vấn chéo tenant | Không trả Document ngoài phạm vi quyền |
| Native client bỏ qua metadata filter | Adapter vẫn áp dụng authorization bắt buộc |
| Rotation API key | Instance mới dùng key mới trước khi key cũ bị thu hồi |
| Rotation DB password | Connection pool được làm mới và role cũ không còn session |
| Debug log hoặc Actuator | Không lộ secret, header hoặc nội dung nhạy cảm |
| Backup và snapshot | Được mã hóa và giới hạn quyền truy cập |

Kiểm thử cả happy path và failure path. Một kết nối thành công không chứng minh TLS đã xác minh certificate; cần kiểm thử với CA hoặc hostname không hợp lệ để bảo đảm client thực sự từ chối.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Commit API key vào application.yml | Key tồn tại trong Git history và bản build | Dùng secret manager, thu hồi key đã lộ |
| Chỉ đổi key trong file nhưng không revoke key cũ | Credential cũ vẫn dùng được | Thu hồi ở provider và kiểm tra usage |
| Dùng một key cho mọi môi trường | Khó khoanh vùng sự cố và chi phí | Tách key theo app, environment và purpose |
| Dùng database admin account trong runtime | Một lỗi ứng dụng có thể gây ảnh hưởng toàn database | Tách runtime và migration roles |
| Chỉ bật TLS nhưng bỏ kiểm tra certificate | Có thể mã hóa tới máy chủ giả | Xác minh CA và hostname |
| Dùng Redis AUTH không có TLS | Password có thể bị nghe lén trên mạng | Bật TLS, peer verification và ACL |
| Để ứng dụng tự tạo schema bằng quyền admin | Tăng blast radius khi runtime bị xâm nhập | Migration job riêng, initialize-schema=false |
| Tin tenant filter do frontend gửi | Người dùng có thể sửa filter để đọc tenant khác | Tạo filter từ authenticated server context |
| Xem embedding là dữ liệu vô hại | Rò rỉ thông tin suy ra từ vector/metadata | Phân loại và bảo vệ embedding như dữ liệu dẫn xuất |
| Log toàn bộ request để debug | Secret và tài liệu nhạy cảm lọt vào log | Redaction và log metadata tối thiểu |
| Xoay password nhưng không làm mới connection pool | Instance tiếp tục giữ session cũ hoặc lỗi khi reconnect | Kế hoạch rollout và pool lifecycle |
| Thay CA mà không kiểm tra client reload | Kết nối mới có thể thất bại hoặc dùng trust cũ | Kiểm tra hỗ trợ reload và tái tạo client khi cần |

## Ghi nhớ

- Bảo vệ API key, database account, TLS private key, certificate, nội dung, embedding và metadata như các tài sản riêng.
- Tách danh tính gọi model, runtime vector store và migration/operator.
- Dùng secret manager, workload identity hoặc Spring Boot configtree để cấp secret; không commit secret.
- API key phải có scope nhỏ, owner, expiry, quota và quy trình rotation/revocation.
- Runtime database role chỉ có quyền cần cho thao tác thực tế; schema migration dùng danh tính riêng.
- TLS cần xác minh CA và hostname. Với PostgreSQL, pgJDBC verify-full kiểm tra cả certificate chain và hostname.
- Redis AUTH không mã hóa credential; cần TLS và ACL.
- Spring Boot SSL bundles quản lý trust/key material nhưng từng client phải hỗ trợ bundle đó.
- Metadata filter do server tạo; không xem filter do client gửi là ranh giới authorization.
- Embedding và metadata vẫn có thể nhạy cảm; bảo vệ at-rest, backup, log và quyền truy cập.
- Kiểm thử cả certificate sai, key bị thu hồi, role vượt quyền và rotation connection pool.

## Tài liệu tham khảo

- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html): property API key, embedding-specific key và cấu hình provider.
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): cấu hình PGVectorStore và schema initialization.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment variables, configtree và secret volume.
- [Spring Boot – SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, JKS/PEM trust material và SSLContext.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): least privilege, lifecycle, rotation, revocation và TLS.
- [Redis Security](https://redis.io/docs/latest/management/security/): ACL, authentication và TLS.
- [pgJDBC – Using SSL](https://jdbc.postgresql.org/documentation/ssl/): sslmode, verify-ca và verify-full.
- [PostgreSQL – SSL Support](https://www.postgresql.org/docs/current/libpq-ssl.html): xác minh CA, hostname và client certificate.
- [Amazon Bedrock – API Keys](https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys-reference.html): loại API key, thời hạn và giới hạn API.
- [Amazon Bedrock – Data Encryption](https://docs.aws.amazon.com/bedrock/latest/userguide/data-encryption.html): mã hóa dữ liệu khi truyền và khi lưu.
