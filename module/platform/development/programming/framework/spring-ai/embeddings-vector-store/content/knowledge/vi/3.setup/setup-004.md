# Cấu hình kết nối, thông tin xác thực và các môi trường chạy

Một ứng dụng Spring AI dùng EmbeddingModel và VectorStore thường phụ thuộc vào ít nhất hai hệ thống bên ngoài: dịch vụ tạo embedding và nơi lưu trữ vector. Khi dùng PostgreSQL với pgvector, ứng dụng còn cần một kết nối cơ sở dữ liệu, extension vector, schema và quyền truy cập phù hợp.

Thiết lập đúng nghĩa là quản lý được toàn bộ thông tin kết nối, thông tin xác thực và khác biệt giữa local, development, staging và production. Bài học này trình bày cách tổ chức cấu hình Spring Boot để ứng dụng có thể chạy ở nhiều môi trường, bảo vệ bí mật và phát hiện lỗi tích hợp sớm.

## 1. Các thành phần cần cấu hình

Một ứng dụng tìm kiếm ngữ nghĩa thường có các thành phần sau:

~~~mermaid
flowchart LR
    A["Ứng dụng Spring Boot"] --> B["EmbeddingModel"]
    B --> C["Dịch vụ embedding"]
    A --> D["VectorStore"]
    D --> E["PostgreSQL + pgvector"]
    A --> F["Cấu hình theo môi trường"]
    F --> G["URL, database user, password"]
    F --> H["API key, model, embedding dimensions"]
    F --> I["Schema, index, metric"]
~~~

Các giá trị cấu hình thuộc ba nhóm:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Kết nối | JDBC URL, hostname, port, TLS, timeout | Xác định cách ứng dụng tiếp cận dịch vụ |
| Xác thực | Database username/password, API key, token | Chứng minh ứng dụng được phép sử dụng dịch vụ |
| Hành vi | Tên model, số chiều embedding, metric, schema, index | Đảm bảo dữ liệu và cách truy xuất tương thích |

Cần tách cấu hình theo từng dịch vụ. API key của nhà cung cấp embedding không phải thông tin đăng nhập PostgreSQL. Tài khoản database cũng không nên được dùng chung với tài khoản quản trị cơ sở dữ liệu.

## 2. Khai báo dependency và auto-configuration

Spring AI cung cấp các starter để tích hợp model và vector store. Ví dụ dưới đây dùng OpenAI làm nhà cung cấp embedding và PostgreSQL/pgvector làm nơi lưu vector. Hãy chọn cùng một dòng phiên bản Spring AI tương thích với Spring Boot của dự án và quản lý phiên bản bằng BOM.

Ví dụ phần dependency trong Maven:

~~~xml
<properties>
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Trong ví dụ, giá trị phiên bản là chỗ giữ chỗ cần thay bằng phiên bản Spring AI tương thích mà dự án đã chọn. Tên starter có thể thay đổi giữa các dòng phiên bản; hãy dùng tên artifact và hướng dẫn cấu hình tương ứng với BOM đang sử dụng. Không trộn starter cũ và mới hoặc tự đặt các phiên bản Spring AI khác nhau cho từng module.

Khi starter và các thuộc tính được khai báo hợp lệ, Spring Boot có thể tự tạo bean EmbeddingModel và VectorStore thông qua auto-configuration. Cách này giảm lượng cấu hình Java thủ công. Nếu tự khai báo bean thay thế, cần kiểm tra điều kiện auto-configuration để tránh có hai bean cùng vai trò hoặc vô tình bỏ qua cấu hình của starter.

## 3. Cấu hình kết nối PostgreSQL và pgvector

Ứng dụng cần biết địa chỉ PostgreSQL, database, tài khoản và các tùy chọn kết nối. Với Spring Boot, cấu hình datasource thường nằm dưới **spring.datasource**.

Ví dụ **application.yml**:

~~~yaml
spring:
  datasource:
    url: "${DB_URL:jdbc:postgresql://localhost:5432/knowledge}"
    username: "${DB_USERNAME:knowledge_app}"
    password: "${DB_PASSWORD}"

  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: ${EMBEDDING_DIMENSIONS:1536}
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        schema-name: public
        table-name: vector_store
~~~

Đây là cấu hình minh họa cho model **text-embedding-3-small** với vector 1536 chiều. Khi thay model hoặc cấu hình số chiều đầu ra, phải đặt **EMBEDDING_DIMENSIONS** theo đúng số chiều embedding thực tế. Vector truy vấn và vector tài liệu trong cùng một collection phải có số chiều tương thích.

Ý nghĩa các thuộc tính:

- **spring.datasource.url**: JDBC URL để kết nối PostgreSQL.
- **spring.datasource.username** và **spring.datasource.password**: tài khoản ứng dụng.
- **initialize-schema**: điều khiển việc khởi tạo schema của pgvector theo khả năng của phiên bản starter. Trong ví dụ production, đặt **false** để schema được quản lý bằng quy trình migration có kiểm soát.
- **dimensions**: số phần tử của mỗi vector.
- **distance-type**: metric dùng khi so sánh vector, ví dụ **COSINE_DISTANCE**.
- **index-type**: kiểu chỉ mục vector, ví dụ **HNSW**.
- **schema-name** và **table-name**: vị trí lưu dữ liệu vector.

Tên và giá trị thuộc tính có thể thay đổi theo phiên bản Spring AI. Cần đối chiếu với tài liệu của đúng starter đang dùng và xác minh cấu hình thực tế khi khởi động ứng dụng. Không sao chép nguyên một cấu hình từ phiên bản khác mà không kiểm tra.

### Chuẩn bị PostgreSQL

PostgreSQL phải có extension pgvector tương thích với phiên bản server. Trong môi trường do đội ngũ quản trị kiểm soát, extension thường được cài đặt ở cấp server trước, sau đó được bật trong database bằng lệnh:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

Tài khoản ứng dụng cần quyền kết nối database và quyền đọc/ghi trên schema, bảng, sequence hoặc đối tượng mà ứng dụng sử dụng. Nếu migration tạo extension, hãy xác nhận tài khoản migration có đủ quyền; tài khoản chạy ứng dụng thường nên có ít quyền hơn.

Nếu dùng HNSW hoặc IVFFlat, operator class của index phải phù hợp với metric truy vấn. Chọn metric trong cấu hình VectorStore và cách tạo index như một quyết định thống nhất.

### TLS và giới hạn kết nối

Khi PostgreSQL nằm ngoài máy local, cần dùng kết nối được mã hóa theo chính sách của môi trường. Với PostgreSQL JDBC, tham số TLS có thể được khai báo trong JDBC URL, ví dụ **sslmode=require**; trong production, cần xác minh cả chứng thư và hostname theo cấu hình TLS mà hạ tầng yêu cầu.

Cũng cần xem xét connection pool, giới hạn kết nối của database và timeout. Nếu nhiều instance ứng dụng cùng mở pool lớn, tổng số connection có thể vượt giới hạn PostgreSQL. Hãy cấu hình pool dựa trên số instance, mức tải và giới hạn của database.

## 4. Cấu hình dịch vụ tạo embedding

EmbeddingModel gọi nhà cung cấp để chuyển văn bản thành vector. Ngoài API key, ứng dụng cần chọn model và có thể cần cấu hình endpoint, timeout hoặc các tùy chọn riêng của nhà cung cấp.

Ví dụ cấu hình OpenAI trong **application.yml**:

~~~yaml
spring:
  ai:
    openai:
      api-key: "${OPENAI_API_KEY}"
      embedding:
        options:
          model: "${OPENAI_EMBEDDING_MODEL:text-embedding-3-small}"
~~~

**OPENAI_API_KEY** được cung cấp từ môi trường chạy. Không ghi API key thật vào YAML, source code hoặc file cấu hình được commit. Tên model là một lựa chọn vận hành; cần xác nhận model đó được tài khoản sử dụng hỗ trợ và cấu hình số chiều tương ứng với VectorStore.

Nếu chuyển sang nhà cung cấp embedding khác, cần thay starter, các thuộc tính kết nối và thông tin xác thực theo adapter tương ứng. Cần giữ thống nhất model tạo vector tài liệu và model tạo vector truy vấn. Vector sinh bởi các model khác nhau không mặc nhiên nằm trong cùng không gian biểu diễn, dù chúng có cùng số chiều.

### Những thông tin cần giữ đồng bộ

| Thông tin | Khi thay đổi cần kiểm tra |
|---|---|
| Nhà cung cấp embedding | API key, endpoint, quyền truy cập và giới hạn sử dụng |
| Tên/phiên bản model | Khả năng tương thích của vector cũ và vector mới |
| Số chiều đầu ra | Cấu hình cột vector và thuộc tính dimensions |
| Tiền xử lý văn bản | Quy trình chunking, chuẩn hóa và tạo lại embedding |
| Metric | Cấu hình truy vấn và operator class của index |

Nếu đổi model hoặc số chiều, hãy lập kế hoạch tạo lại embedding và chuyển dữ liệu có kiểm soát. Không ghi vector từ model mới vào cùng collection với vector cũ chỉ vì database vẫn chấp nhận kiểu dữ liệu.

## 5. Quản lý thông tin xác thực an toàn

Thông tin xác thực cần được cấp, lưu, truyền và luân chuyển theo cách phù hợp với từng môi trường.

**Không commit bí mật vào Git.** Không đưa API key, database password, access token hoặc private key vào **application.yml**, source code, Dockerfile, file mẫu chứa giá trị thật hay lịch sử commit. Nếu một bí mật đã bị commit, xóa khỏi file hiện tại chưa đủ: cần thu hồi hoặc rotate bí mật đó và xử lý lịch sử theo quy trình của tổ chức.

**Dùng biến môi trường hoặc secret manager.** Spring Boot hỗ trợ externalized configuration, cho phép lấy giá trị từ biến môi trường, tham số dòng lệnh, file cấu hình bên ngoài hoặc nguồn cấu hình do nền tảng cung cấp. Ví dụ:

~~~text
DB_URL=jdbc:postgresql://db.internal:5432/knowledge
DB_USERNAME=knowledge_app
DB_PASSWORD=<secret>
OPENAI_API_KEY=<secret>
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
~~~

Các chuỗi **<secret>** chỉ là chỗ giữ chỗ để minh họa, không phải giá trị hợp lệ. Tạo biến trong môi trường chạy hoặc secret store theo đúng cơ chế triển khai. Spring Boot không tự động nạp mọi file **.env**; cần một công cụ hoặc cấu hình riêng nếu muốn dùng định dạng đó.

**Phân quyền tối thiểu.** Tài khoản ứng dụng chỉ nên có quyền cần cho chức năng runtime. Tách tài khoản migration/schema administration khỏi tài khoản đọc ghi thông thường khi kiến trúc yêu cầu. API key nên có phạm vi quyền và hạn mức phù hợp với ứng dụng.

**Rotate và kiểm soát truy cập.** Có quy trình thay API key, database password và token mà không phải sửa source code. Hạn chế ai có thể xem secret trong CI/CD, log, dashboard và công cụ vận hành. Không ghi giá trị secret vào log khi báo lỗi kết nối.

## 6. Tổ chức cấu hình theo môi trường

Một dự án thường có local, development, staging và production. Mỗi môi trường có endpoint, tài khoản, secret, giới hạn tài nguyên và chính sách dữ liệu riêng.

Có thể tổ chức cấu hình như sau:

~~~text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
~~~

**application.yml** chứa cấu hình chung và các placeholder. File profile chứa những giá trị không nhạy cảm cần ghi đè. Bí mật vẫn được truyền qua môi trường hoặc secret manager.

Ví dụ **application-local.yml**:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge_local
    username: knowledge_local
  ai:
    vectorstore:
      pgvector:
        schema-name: public
        table-name: vector_store_local
~~~

Profile local trong ví dụ vẫn cần biến **DB_PASSWORD** trong môi trường chạy. Nếu kiểm thử gọi nhà cung cấp embedding thật, tiến trình cũng cần **OPENAI_API_KEY**; nếu dùng mock hoặc model local thì cấu hình provider phải tương ứng với adapter đó.

Kích hoạt profile bằng biến môi trường:

~~~text
SPRING_PROFILES_ACTIVE=local
~~~

Với production, nền tảng triển khai đặt profile **prod** và cung cấp secret, endpoint qua cơ chế được quản lý. Không bật profile **local** trong production và không để giá trị mặc định trỏ tới database thật khi biến môi trường bị thiếu.

### Khác biệt nên có giữa các môi trường

| Thành phần | Local | Development/Staging | Production |
|---|---|---|---|
| PostgreSQL | Container hoặc máy phát triển | Database dùng chung riêng cho môi trường | Database được quản lý, backup và giám sát |
| Credentials | Bí mật giả lập hoặc tài khoản local | Secret theo từng môi trường | Secret manager, quyền tối thiểu, rotate |
| Embedding API | Key phát triển, hạn mức thấp | Key riêng cho môi trường kiểm thử | Key vận hành riêng, giới hạn chi phí |
| Schema | Có thể khởi tạo tự động | Migration có kiểm soát | Migration có phê duyệt và kế hoạch rollback |
| Logging | Có thể chi tiết hơn | Có correlation ID và che secret | Giới hạn dữ liệu nhạy cảm, cảnh báo vận hành |
| Dữ liệu | Dữ liệu mẫu | Dữ liệu kiểm thử được phép sử dụng | Dữ liệu theo chính sách bảo mật và lưu giữ |

Mỗi môi trường cần dùng database và credentials riêng. Tránh để ứng dụng development ghi vào vector store production. Nếu cần kiểm thử với dữ liệu gần thực tế, hãy dùng dữ liệu đã được phê duyệt và cơ chế ẩn danh phù hợp.

### Thứ tự ưu tiên cấu hình

Spring Boot hỗ trợ nhiều nguồn cấu hình và có quy tắc ưu tiên. Biến môi trường và tham số dòng lệnh thường được dùng để ghi đè cấu hình đóng gói trong ứng dụng. Nhờ vậy, cùng một artifact có thể chạy ở nhiều môi trường với các giá trị kết nối khác nhau.

Tuy nhiên, không nên dựa vào việc “có thể ghi đè” để bỏ qua kiểm soát. Hãy xác định nguồn nào sở hữu từng giá trị, tránh đặt cùng một thuộc tính ở nhiều nơi với giá trị mâu thuẫn, và kiểm tra profile đang hoạt động khi ứng dụng khởi động.

## 7. Truyền cấu hình vào Docker và Kubernetes

Trong Docker Compose, có thể truyền các biến môi trường vào container. Ví dụ rút gọn:

~~~yaml
services:
  app:
    image: example/semantic-search:latest
    environment:
      SPRING_PROFILES_ACTIVE: local
      DB_URL: jdbc:postgresql://postgres:5432/knowledge
      DB_USERNAME: knowledge_app
      DB_PASSWORD: "${DB_PASSWORD}"
      OPENAI_API_KEY: "${OPENAI_API_KEY}"
      OPENAI_EMBEDDING_MODEL: text-embedding-3-small
    depends_on:
      - postgres
~~~

Ví dụ trên minh họa cách truyền biến; nó không tự tạo secret store. Giá trị password và API key phải được cung cấp từ môi trường chạy an toàn. Không commit file Compose đã điền secret thật. Trong hệ thống cần quản lý bí mật, ưu tiên Docker secrets hoặc cơ chế secret injection của nền tảng.

Với Kubernetes, tạo Secret bằng quy trình quản trị được tổ chức chấp thuận, sau đó tham chiếu Secret trong Pod:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: semantic-search
spec:
  selector:
    matchLabels:
      app: semantic-search
  template:
    metadata:
      labels:
        app: semantic-search
    spec:
      containers:
        - name: app
          image: example/semantic-search:latest
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: DB_URL
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: db-url
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: db-username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: db-password
            - name: OPENAI_API_KEY
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: openai-api-key
~~~

Manifest chỉ tham chiếu tên Secret và key. Nội dung Secret cần được tạo và bảo vệ riêng, không lưu giá trị nhạy cảm trực tiếp trong manifest được commit. Giới hạn quyền đọc Secret theo namespace và service account; bật mã hóa dữ liệu Secret ở nơi lưu trữ nếu nền tảng hỗ trợ và chính sách yêu cầu.

## 8. Kiểm tra ứng dụng sau khi cấu hình

Khởi động thành công chưa chứng minh toàn bộ pipeline embedding và truy xuất hoạt động. Nên kiểm tra lần lượt từng ranh giới tích hợp:

1. **Kiểm tra cấu hình đã nạp:** xác nhận profile đang chạy, endpoint và tên model đúng. Khi log cấu hình, phải che API key, password và token.
2. **Kiểm tra kết nối database:** ứng dụng có thể mở kết nối tới đúng host, port và database. Xác nhận TLS nếu môi trường yêu cầu.
3. **Kiểm tra pgvector:** extension tồn tại, schema và bảng vector đã được tạo, tài khoản có quyền cần thiết.
4. **Kiểm tra embedding:** gửi một văn bản kiểm thử qua EmbeddingModel, xác nhận có vector khác rỗng và số chiều đúng với cấu hình lưu trữ.
5. **Kiểm tra ghi và truy vấn:** thêm một Document kiểm thử vào VectorStore, sau đó tìm kiếm bằng câu hỏi gần nghĩa và xác nhận có kết quả phù hợp.
6. **Kiểm tra metadata/filter:** thử một bộ lọc đại diện và xác nhận dữ liệu của tenant hoặc phạm vi khác không bị trả về.
7. **Kiểm tra lỗi và khả năng phục hồi:** thử tình huống API key sai, database không sẵn sàng hoặc timeout trong môi trường kiểm thử; xác nhận log đủ chẩn đoán nhưng không lộ secret.

Có thể dùng một lệnh kiểm tra sức khỏe hoặc smoke test riêng cho môi trường triển khai. Không nên tự động ghi tài liệu rác vào vector store production mỗi lần ứng dụng khởi động. Nếu cần kiểm tra ghi/đọc, hãy dùng collection kiểm thử hoặc dữ liệu có thể dọn dẹp an toàn.

## 9. Xử lý các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Ứng dụng báo thiếu API key | Biến môi trường chưa được truyền hoặc tên biến sai | Kiểm tra cấu hình container, CI/CD và tên placeholder |
| HTTP 401/403 từ embedding provider | Key sai, hết hạn hoặc thiếu quyền | Kiểm tra secret, quyền và trạng thái tài khoản; rotate nếu cần |
| Không phân giải được hostname database | Sai host, DNS hoặc network policy | Kiểm tra DNS từ chính container/pod của ứng dụng |
| Connection refused hoặc timeout | Sai port, database chưa sẵn sàng, firewall hoặc pool quá tải | Kiểm tra trạng thái database, đường mạng và giới hạn kết nối |
| PostgreSQL báo thiếu kiểu vector | Extension pgvector chưa được cài hoặc bật trong database | Xác minh extension và quyền tạo extension |
| Lỗi dimension mismatch | Model đầu ra và cột vector khác số chiều | So sánh số chiều thực tế, cấu hình dimensions và schema |
| Truy vấn trả kết quả kém | Model tài liệu và truy vấn không tương thích, metric hoặc dữ liệu chưa đúng | Kiểm tra model, pipeline embedding, metric, chunking và dữ liệu |
| Không dùng được index mong muốn | Operator class không phù hợp metric hoặc truy vấn | Kiểm tra loại index và toán tử truy vấn |
| Local chạy được nhưng production lỗi | Thiếu secret, profile sai hoặc khác biệt network/TLS/quyền | So sánh cấu hình đã nạp và kiểm tra từng phụ thuộc từ production runtime |

Khi chẩn đoán, ghi lại mã lỗi, tên dịch vụ, thời điểm, correlation ID và profile đang chạy. Không ghi nguyên JDBC URL nếu URL chứa thông tin xác thực, không log request header chứa API key và không dump toàn bộ biến môi trường của container.

## 10. Checklist trước khi đưa lên môi trường thật

- [ ] Dependency Spring AI và Spring Boot tương thích, được quản lý phiên bản nhất quán.
- [ ] Ứng dụng dùng đúng EmbeddingModel và endpoint của môi trường.
- [ ] JDBC URL, TLS, database và pool đã được kiểm tra.
- [ ] Extension pgvector, schema, bảng, dimensions, metric và index tương thích.
- [ ] API key và database password được cấp từ secret store hoặc nguồn cấu hình an toàn.
- [ ] Tài khoản runtime có quyền tối thiểu; quyền migration được quản lý riêng khi cần.
- [ ] Profile production được kích hoạt đúng và không chứa giá trị local.
- [ ] Không có secret trong Git, image, log hoặc manifest triển khai.
- [ ] Smoke test xác nhận embedding, ghi vector, truy vấn và metadata filter hoạt động.
- [ ] Có giám sát lỗi provider, lỗi database, latency, connection pool và chi phí embedding.

Cấu hình tốt giúp cùng một ứng dụng Spring AI chạy ổn định trên nhiều môi trường, trong khi endpoint, credentials và chính sách dữ liệu được kiểm soát riêng. Khi thay model embedding, database hoặc metric, hãy xem đó là thay đổi tương thích dữ liệu: kiểm tra dimensions, index, collection và kế hoạch tạo lại vector trước khi triển khai.
