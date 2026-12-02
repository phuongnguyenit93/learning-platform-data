# Kết nối PostgreSQL, search engine và kho TechDocs dùng chung

## 1. Mục tiêu và bối cảnh

Khi đưa Backstage từ môi trường phát triển lên production, backend không thể phụ thuộc vào dữ liệu trong bộ nhớ hoặc filesystem riêng của một container. Các replica phải cùng nhìn thấy dữ liệu nghiệp vụ, kết quả tìm kiếm và tài liệu đã sinh; từng dịch vụ lưu trữ cũng cần quyền, khả năng phục hồi và cách vận hành phù hợp.

Bài học này thiết kế ba thành phần:

- **PostgreSQL:** lưu dữ liệu bền vững của backend plugins như Catalog, Scaffolder, Auth và plugin nội bộ.
- **Search engine:** lập chỉ mục và truy vấn tài liệu tìm kiếm. Có thể dùng PostgreSQL hoặc dịch vụ Elasticsearch/OpenSearch tùy quy mô.
- **Kho TechDocs dùng chung:** lưu file HTML, CSS, JSON và hình ảnh do TechDocs generator tạo ra, để mọi Backstage replica cùng đọc được.

Trong developer portal DEVOPS_BACKSTAGE, Software Catalog và ownership metadata kết hợp với Software Templates, TechDocs và các tích hợp DevOps để tạo trải nghiệm tự phục vụ. Cấu hình production cần bảo đảm entity, tài liệu, kết quả tìm kiếm và trạng thái task tồn tại ổn định khi pod restart hoặc khi tăng số replica.

Bài học thuộc chương **Triển khai** của module DEVOPS_BACKSTAGE. Sau bài học, bạn có thể:

1. Phân biệt vai trò và vòng đời dữ liệu của PostgreSQL, Search và TechDocs storage.
2. Kết nối Backstage tới PostgreSQL dùng chung và hiểu database-per-plugin/schema-per-plugin.
3. Chọn PostgreSQL Search hoặc Elasticsearch/OpenSearch.
4. Đăng ký Search backend, engine module và Catalog/TechDocs collators.
5. Cấu hình TechDocs dùng object storage chung như AWS S3, Google Cloud Storage hoặc Azure Blob Storage.
6. Tách quyền đọc của Backstage backend và quyền ghi của CI publisher.
7. Thiết kế network, TLS, connection pool, backup, restore và kiểm tra sau triển khai.

## 2. Kiến trúc lưu trữ production

### 2.1. Ba loại dữ liệu, ba vai trò

| Thành phần | Lưu nội dung gì? | Nguồn tạo dữ liệu | Có thể tái tạo? |
| --- | --- | --- | --- |
| PostgreSQL | Entity state, task state, plugin metadata và dữ liệu nghiệp vụ | Backend plugins và API | Một phần; cần backup để bảo toàn state |
| Search index | Bản ghi đã chuẩn hóa để truy vấn theo từ khóa | Search collators đọc Catalog, TechDocs và nguồn khác | Có thể xây dựng lại từ nguồn gốc |
| TechDocs object storage | Site tĩnh: HTML, CSS, JSON, ảnh và metadata | TechDocs CLI/CI hoặc TechDocs backend | Có thể build lại từ docs source, nhưng nên giữ version/backup |

Không coi ba nơi này là một database duy nhất. PostgreSQL lưu state ứng dụng; Search index phục vụ truy vấn; TechDocs storage chứa tài liệu tĩnh đã sinh. Mỗi thành phần có cơ chế backup, quyền và cách phục hồi khác nhau.

### 2.2. Sơ đồ kết nối

```mermaid
flowchart TD
    U["Developer"]
    LB["Ingress / Load balancer"]
    B1["Backstage replica 1"]
    B2["Backstage replica 2"]
    PG[("Shared PostgreSQL")]
    SE[("Search engine")]
    TS[("Shared TechDocs object storage")]
    CI["Repository CI/CD"]
    SRC["Git repositories: catalog-info, docs, mkdocs.yml"]
    U --> LB
    LB --> B1
    LB --> B2
    B1 --> PG
    B2 --> PG
    B1 --> SE
    B2 --> SE
    B1 --> TS
    B2 --> TS
    SRC --> CI
    CI --> TS
    B1 -. "Catalog / TechDocs collators" .-> SE
```

Các replica Backstage cùng dùng PostgreSQL, Search và TechDocs storage. CI của từng repository tạo TechDocs site rồi publish vào object storage. TechDocs backend đọc file từ kho dùng chung và trả nội dung cho TechDocs Reader.

### 2.3. Nguyên tắc thiết kế

- Backstage application pod là stateless; state bền vững nằm ở dịch vụ ngoài.
- Không lưu TechDocs production chỉ trong filesystem của một pod.
- Mọi replica dùng cùng endpoint, database credentials và storage bucket/container theo môi trường.
- Search index được cập nhật từ collators; không chỉnh sửa trực tiếp index như nguồn dữ liệu gốc.
- CI publisher có quyền ghi tài liệu; Backstage runtime chỉ cần quyền đọc trong kiến trúc TechDocs external/recommended.
- Mọi endpoint dữ liệu chỉ được truy cập qua private network hoặc đường kết nối đã kiểm soát.

## 3. Chuẩn bị PostgreSQL cho Backstage

### 3.1. Dùng PostgreSQL bên ngoài vòng đời Backstage

Production nên dùng PostgreSQL được quản lý riêng với Backstage app, ví dụ managed database hoặc PostgreSQL cluster do đội hạ tầng vận hành. Khi Backstage tăng từ một lên nhiều replica, các instance vẫn kết nối tới cùng database service.

Trước khi cấu hình:

1. Tạo PostgreSQL instance/database service cho môi trường cần triển khai.
2. Xác định hostname, port, TLS policy và network route từ backend tới database.
3. Tạo role dành cho Backstage với quyền đúng phạm vi.
4. Chọn database-per-plugin mặc định hoặc schema-per-plugin theo giới hạn DBA.
5. Đặt backup, point-in-time recovery (PITR), retention và cảnh báo dung lượng.
6. Kiểm tra phiên bản PostgreSQL tương thích với phiên bản Backstage và Search module đã chọn.

PostgreSQL mặc định dùng port **5432**. Không expose port database ra Internet công cộng; chỉ cho phép subnet/security group của Backstage và tác vụ quản trị được duyệt kết nối.

### 3.2. Cài PostgreSQL driver

Từ root của Backstage monorepo:

```bash
yarn --cwd packages/backend add pg
```

Driver **pg** phải có trong backend package được đóng gói. Không chỉ cài trên máy developer rồi kỳ vọng container production tự có dependency đó.

### 3.3. Cấu hình connection

Ví dụ cấu hình base connection trong **app-config.production.yaml**:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        rejectUnauthorized: true
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 60000
        idleTimeoutMillis: 30000
```

Các giá trị host, port, user và password là environment variables được Backstage resolve từ runtime environment. Trong file cấu hình thực tế, dùng cú pháp placeholder environment variable của Backstage.

Thiết lập **ssl.rejectUnauthorized: true** yêu cầu xác minh chứng chỉ máy chủ. Cấp CA bundle qua secret mount hoặc file được quản lý bởi hạ tầng. Không tắt certificate verification trong production chỉ để vượt qua lỗi TLS.

Không commit password hoặc private key vào repository. Dùng Kubernetes Secret, cloud secret manager hoặc workload identity theo nền tảng triển khai.

### 3.4. Database-per-plugin và schema-per-plugin

Backstage Database Manager mặc định tạo logical database riêng theo plugin ID với tên dạng **backstage_plugin_<pluginId>**, ví dụ **backstage_plugin_catalog**, **backstage_plugin_auth** và **backstage_plugin_search**. Các database này có thể cùng nằm trên một PostgreSQL cluster.

Ưu điểm của database-per-plugin:

- Mỗi plugin có vùng dữ liệu riêng.
- Có thể cấp quyền và cấu hình riêng theo plugin.
- Tránh xung đột tên bảng và dễ theo dõi dung lượng.

Nếu DBA chỉ cấp một database và không cho tạo database mới, có thể dùng schema-per-plugin:

```yaml
backend:
  database:
    client: pg
    pluginDivisionMode: schema
    schemaPrefix: backstage_
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
```

Với cấu hình này, các plugin được phân vùng bằng schema trong database **backstage**, ví dụ **backstage_catalog**, **backstage_auth** và **backstage_search**. Tên schema kết hợp prefix và plugin ID không được vượt quá giới hạn 63 byte của PostgreSQL.

Chốt **pluginDivisionMode** và **schemaPrefix** trước khi khởi tạo dữ liệu production. Đổi mode hoặc thêm prefix trên hệ thống đã có dữ liệu không tự động di chuyển bảng và record sang vùng mới; cần migration/cutover có backup và kiểm tra dữ liệu.

### 3.5. Quyền tạo database và quyền runtime

Database Manager có thể thử tạo logical database khi chưa tồn tại. Nếu role của Backstage không có quyền tạo database, DBA phải provision database trước và cấp quyền cần thiết. PostgreSQL có thể cần quyền đọc metadata database để Database Manager kiểm tra sự tồn tại.

Không dùng role **postgres** hoặc superuser làm credential runtime. Nên:

- Dùng role riêng cho Backstage.
- Cấp quyền CONNECT và quyền schema/table theo chế độ phân vùng.
- Cấp quyền DDL/migration có kiểm soát; nếu tách migration role thì chạy migration job trước rollout.
- Không cấp quyền quản trị cluster, tạo role hoặc sửa cấu hình server cho ứng dụng.
- Không dùng chung credential giữa production, staging và development.

## 4. Connection pool, HA và vận hành PostgreSQL

### 4.1. Tính tổng connection

Mỗi plugin gọi **coreServices.database.getClient()** nhận một Knex connection pool. Nếu Backstage có nhiều replica, tổng connection tăng theo số replica, số plugin dùng database và **pool.max** của từng plugin.

Ước lượng giới hạn trên: số replica nhân tổng pool tối đa của các plugin.

Ví dụ 3 replica, 6 plugin có pool tối đa 5 connection: **3 x 6 x 5 = 90**.

Đây là giới hạn lý thuyết; pool không nhất thiết mở đủ connection ngay lập tức. Cần dành connection cho migration job, admin, monitoring và workload khác dùng chung PostgreSQL.

### 4.2. Cấu hình pool theo workload

Có thể đặt pool mặc định và override plugin nặng:

```yaml
backend:
  database:
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 60000
        idleTimeoutMillis: 30000
    plugin:
      catalog:
        knexConfig:
          pool:
            min: 0
            max: 10
            acquireTimeoutMillis: 60000
            idleTimeoutMillis: 30000
```

PostgreSQL/MySQL pool mặc định có minimum bằng 0. Backstage không gửi query định kỳ để giữ idle connection hoạt động; pool có thể đóng connection idle và mở lại khi cần. Chỉ bật **backend.database.keepalive: true** nếu proxy/database yêu cầu giữ connection sống.

### 4.3. High availability

Backstage có thể chạy nhiều replica sau load balancer khi tất cả replica dùng cùng external database. PostgreSQL phải có cơ chế HA phù hợp như managed failover hoặc primary/standby do DBA quản lý.

Kiểm tra:

- Endpoint kết nối ổn định sau failover.
- TLS certificate hợp lệ với hostname endpoint.
- Connection pool có thể phục hồi sau database restart/failover.
- Backup/PITR có thể khôi phục về thời điểm cần thiết.
- Migration không chạy đồng thời thiếu kiểm soát trong rollout.

Không đặt PostgreSQL production trên một pod/volume local không có backup và failover. Một Kubernetes Deployment với một replica và local hostPath phù hợp cho lab, không phải nền tảng HA.

### 4.4. Backup và restore

PostgreSQL chứa state quan trọng của Backstage. Cần:

- Backup tự động theo lịch và retention policy.
- PITR nếu yêu cầu RPO thấp.
- Mã hóa backup và giới hạn người được restore.
- Kiểm tra restore định kỳ vào môi trường cách ly.
- Lưu lại phiên bản schema/migration cùng release.
- Có kế hoạch rollback hoặc forward-fix nếu migration đã thay đổi schema.

Một bản backup chỉ được xem là có giá trị khi đã thử restore và xác minh ứng dụng đọc được dữ liệu sau restore.

## 5. Chọn Search Engine

### 5.1. Search backend và search engine là hai lớp khác nhau

Backstage Search là lớp tích hợp giữa giao diện tìm kiếm, collators và search engine. Search backend nhận tài liệu từ collators, đưa vào index và xử lý truy vấn. Search engine là nơi lưu/truy vấn index.

Các lựa chọn được Backstage hỗ trợ:

| Engine | Đặc điểm | Khuyến nghị sử dụng |
| --- | --- | --- |
| Lunr | In-memory, cấu hình gần như không cần thêm | Development/local; không khuyến nghị production |
| PostgreSQL | Dùng database manager và PostgreSQL đã có | Portal vừa/nhỏ, muốn giảm dịch vụ phải vận hành |
| Elasticsearch | Search service chuyên dụng | Index lớn, cần scale độc lập và khả năng tìm kiếm chuyên sâu |
| OpenSearch | Tương thích module Elasticsearch của Backstage | Hệ thống dùng AWS OpenSearch hoặc cluster OpenSearch tự quản lý |

PostgreSQL Search module yêu cầu PostgreSQL tối thiểu phiên bản 12 và tài liệu Backstage mô tả hiệu năng phù hợp với hàng chục nghìn tài liệu được index. Với số lượng lớn hơn hoặc yêu cầu search workload độc lập, cân nhắc Elasticsearch/OpenSearch.

Theo compatibility matrix hiện hành của Backstage Search, Elasticsearch cần phiên bản từ 8.19; OpenSearch hỗ trợ nhánh 1.x và 2.x. Elasticsearch 7.x đã không còn được hỗ trợ trong tài liệu hiện hành. Kiểm tra lại matrix khi nâng cấp Backstage.

### 5.2. Dùng PostgreSQL làm Search Engine

Đây là lựa chọn gọn nếu Backstage đã dùng PostgreSQL và quy mô index phù hợp. Search module sử dụng database manager của Backstage, vì vậy không cần khai báo một URL database riêng trong search config.

Cài các package:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
```

Đăng ký trong **packages/backend/src/index.ts**:

```ts
const backend = createBackend();

// Các backend plugins khác...

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

**plugin-search-backend-module-pg** cung cấp Search Engine; Catalog và TechDocs modules cung cấp collators để thu thập nội dung. Database của Search được cấp qua Database Manager giống các plugin khác, theo plugin ID của Search.

Có thể cấu hình highlight:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: true
      maxWord: 35
      minWord: 15
      shortWord: 3
```

Highlight sử dụng PostgreSQL ts_headline; nếu query bị chậm, có thể thử tắt:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
```

Không tạo một Search index bằng cách tự viết bảng trong database nghiệp vụ của Catalog. Hãy để Search module quản lý cấu trúc và vòng đời index của nó.

### 5.3. Dùng Elasticsearch hoặc OpenSearch

Nếu cần search service độc lập, cài module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-elasticsearch @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
```

Đăng ký:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

Ví dụ kết nối OpenSearch:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.internal.example:9200
    auth:
      username: ${SEARCH_USERNAME}
      password: ${SEARCH_PASSWORD}
```

Với Elasticsearch mặc định, có thể dùng username/password hoặc API key:

```yaml
search:
  elasticsearch:
    node: https://elasticsearch.internal.example:9200
    auth:
      apiKey: ${ELASTICSEARCH_API_KEY}
```

Với AWS OpenSearch service, có thể cấu hình provider aws và endpoint node; client sử dụng AWS credential chain/SigV4 theo tài liệu module. Không dùng cấu hình username/password của OpenSearch tự quản lý cho AWS provider nếu cơ chế xác thực yêu cầu SigV4.

Chỉ đăng ký một Search Engine module cho một backend deployment. Không đồng thời thêm PostgreSQL Search và Elasticsearch module rồi kỳ vọng Backstage tự phân phối truy vấn giữa hai engine.

### 5.4. Collators và lịch cập nhật index

Collator chuyển dữ liệu nguồn thành search documents:

- Catalog collator index entity metadata, name, description, owner và các trường liên quan.
- TechDocs collator index nội dung/metadata tài liệu đã được TechDocs cung cấp.
- Plugin khác có thể đăng ký collator riêng cho API, CI status hoặc nội dung nội bộ.

Khi source thay đổi, index không nhất thiết cập nhật ngay cùng thời điểm. Cần cấu hình và theo dõi lịch chạy collator, log indexing, số lượng document và lỗi từng batch. Nếu tài liệu đã publish lên S3 nhưng search chưa thấy kết quả, kiểm tra TechDocs collator và Search index refresh.

Search index là dữ liệu dẫn xuất; có thể tái tạo từ Catalog, TechDocs và các nguồn gốc nếu index bị hỏng. Vẫn có thể snapshot index để rút ngắn thời gian phục hồi nếu quy mô lớn.

## 6. Thiết kế kho TechDocs dùng chung

### 6.1. Vì sao filesystem local không phù hợp cho nhiều replica?

Ở cấu hình cơ bản, TechDocs backend tạo site và lưu file trong filesystem của process/container. Cách này dễ chạy local nhưng gặp vấn đề khi:

- Pod restart hoặc được thay thế: file trong filesystem tạm có thể mất.
- Có nhiều replica: mỗi pod có thể có một bản site riêng, không đồng bộ.
- CI publish tài liệu từ repository: không có nơi dùng chung để backend replica đọc.
- Cần backup, versioning, lifecycle và mở rộng dung lượng.

Production nên dùng object storage dùng chung như Amazon S3, Google Cloud Storage hoặc Azure Blob Storage.

### 6.2. Recommended TechDocs architecture

Trong mô hình khuyến nghị:

1. Repository chứa docs/, mkdocs.yml và Catalog descriptor.
2. CI checkout source, chạy TechDocs generator và tạo static site.
3. CI publish site vào bucket/container dùng chung.
4. techdocs-backend đọc site từ object storage.
5. TechDocs Reader nhận static files từ backend và hiển thị trong Backstage.

Đặt **techdocs.builder: external** để backend chỉ fetch tài liệu đã được build/publish từ CI, không cố tạo lại tài liệu khi người dùng mở trang.

Đảm bảo backend đã cài và đăng ký **@backstage/plugin-techdocs-backend**. Plugin này cung cấp API để TechDocs Reader lấy static files từ publisher đã cấu hình. Search TechDocs collator ở mục trước là thành phần riêng để lập chỉ mục tài liệu; chỉ cài collator không thay thế TechDocs backend reader.

### 6.3. Chọn provider

| Provider | Publisher type | Vị trí lưu |
| --- | --- | --- |
| Amazon S3 | awsS3 | S3 bucket |
| Google Cloud Storage | googleGcs | GCS bucket |
| Azure Blob Storage | azureBlobStorage | Blob container |
| Local filesystem | local | Filesystem của TechDocs backend; phù hợp local/basic |

Tạo bucket/container riêng cho TechDocs, bật encryption at rest, versioning/retention theo policy và chặn public access mặc định. Không đặt tài liệu nội bộ trong bucket public chỉ để Backstage hiển thị được; để backend làm lớp đọc có kiểm soát.

### 6.4. Định danh object theo Catalog entity

TechDocs publish theo entity identifier có dạng:

```text
<namespace>/<kind>/<name>/
```

Ví dụ:

```text
default/Component/payments-api/
default/Component/developer-portal/
default/API/payments-api/
```

Các phần định danh có phân biệt chữ hoa/chữ thường trong lệnh publish. Nếu namespace không được khai báo trong catalog-info.yaml, dùng default. kind và name phải khớp entity trong Catalog; không dùng tên repository thay cho entity name nếu chúng khác nhau.

## 7. Cấu hình TechDocs với AWS S3

### 7.1. Cấu hình Backstage backend

Ví dụ production:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
      sse: AES256
```

Nếu dùng AWS KMS, cấu hình sse: aws:kms theo policy và key của tổ chức. Bucket phải nằm trong region phù hợp và endpoint có thể truy cập từ Backstage backend.

builder external nghĩa là CI/repository pipeline chịu trách nhiệm generate và publish. Backend vẫn cần publisher/storage configuration để đọc site từ bucket.

### 7.2. Quyền IAM tách theo vai trò

Với kiến trúc external/recommended, tách quyền:

| Thành phần | Quyền tối thiểu điển hình |
| --- | --- |
| Backstage runtime | s3:ListBucket, s3:GetObject |
| CI TechDocs publisher | s3:ListBucket, s3:PutObject, s3:DeleteObject, s3:DeleteObjectVersion |

Publisher có thể cần quyền xóa object cũ khi publish lại site. Không cấp quyền ghi bucket cho Backstage runtime nếu backend chỉ cần đọc tài liệu.

Ưu tiên IAM role/workload identity cho EKS/ECS/EC2 thay cho access key dài hạn. CI dùng OIDC assume role nếu nền tảng hỗ trợ. Giới hạn resource policy vào đúng bucket và prefix TechDocs.

### 7.3. CI generate và publish

Trong repository có tài liệu, pipeline có thể chạy:

```bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish --publisher-type awsS3 --storage-name ${TECHDOCS_S3_BUCKET} --entity default/Component/payments-api --directory ./site --skip-if-unchanged
```

Workflow nên trigger khi thay đổi nội dung docs hoặc file cấu hình MkDocs, ví dụ docs/** và mkdocs.yml, đồng thời chạy sau khi thay đổi Catalog entity name/kind/namespace liên quan tới TechDocs.

Khi dùng no-docker, CI runner phải cài đúng Python, MkDocs và mkdocs-techdocs-core cùng các plugin cần thiết. Nếu dùng TechDocs container/generator khác, cấu hình pipeline theo cách chạy tương ứng.

skip-if-unchanged cho phép CLI so sánh content hash/etag và bỏ qua upload khi nội dung không đổi, giảm thời gian và băng thông.

### 7.4. Google Cloud Storage và Azure Blob Storage

Ví dụ GCS:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
    googleGcs:
      bucketName: ${TECHDOCS_GCS_BUCKET}
      projectId: ${GCP_PROJECT_ID}
```

GCS client có thể dùng Application Default Credentials qua GOOGLE_APPLICATION_CREDENTIALS hoặc workload identity của nền tảng. Tránh commit JSON service account key.

Ví dụ Azure:

```yaml
techdocs:
  builder: external
  publisher:
    type: azureBlobStorage
    azureBlobStorage:
      containerName: ${TECHDOCS_AZURE_CONTAINER}
      credentials:
        accountName: ${TECHDOCS_AZURE_STORAGE_ACCOUNT}
```

Azure client hỗ trợ DefaultAzureCredential, managed identity và workload identity. Backstage runtime cần quyền đọc blob; CI publisher cần quyền ghi/xóa blob theo nhu cầu publish.

Chọn một provider và thống nhất cấu hình giữa CI publisher và Backstage reader. Không để CI publish vào bucket/container khác với nơi backend đang đọc.

## 8. Bảo mật và network connectivity

### 8.1. Network paths

Backstage backend cần đường kết nối:

| Nguồn | Đích | Mục đích |
| --- | --- | --- |
| Backstage backend | PostgreSQL endpoint | Persistence và Search PG nếu chọn |
| Backstage backend | Elasticsearch/OpenSearch endpoint | Search query/index nếu chọn engine riêng |
| Backstage backend | S3/GCS/Azure Blob endpoint | Đọc TechDocs site |
| Repository CI runner | S3/GCS/Azure Blob endpoint | Publish TechDocs |
| Backstage backend | Git provider/API | Catalog, integrations và các plugin liên quan |

Dùng private endpoint/VPC endpoint khi có thể. Nếu object storage nằm ngoài VPC, chỉ mở egress tới endpoint/provider cần thiết và bật TLS.

### 8.2. Credentials và least privilege

- PostgreSQL: role runtime riêng, không dùng superuser.
- Search: credential chỉ có quyền cần thiết để tạo/đọc index và mapping.
- TechDocs backend: read-only object storage permission trong recommended setup.
- TechDocs CI: write permission giới hạn đúng bucket/prefix.
- Secret lấy từ secret manager hoặc workload identity.
- Rotate credentials và audit access.

Không đặt token, password hoặc private key trong app-config.yaml được commit. Secret phải được inject tại runtime/CI.

### 8.3. TLS và mã hóa

- Bật TLS tới PostgreSQL và xác minh CA/certificate.
- Dùng HTTPS cho Elasticsearch/OpenSearch và object storage.
- Bật encryption at rest cho database volume/snapshot, search volume/snapshot và object storage.
- Nếu dùng SSE-KMS, đảm bảo runtime/CI role có quyền KMS phù hợp.
- Không tắt certificate validation để sửa lỗi kết nối tạm thời.

## 9. Triển khai nhiều replica và cache

### 9.1. Backstage replicas cùng dùng tài nguyên ngoài

Một deployment Kubernetes có thể chạy nhiều Backstage replicas sau Service/Ingress:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/platform/backstage:release
          ports:
            - name: http
              containerPort: 7007
          envFrom:
            - secretRef:
                name: backstage-runtime-secrets
```

Đây là skeleton minh họa; bổ sung securityContext, resource limits và readiness/liveness probes theo health endpoint thực tế được cấu hình trong backend. Không sao chép một probe path chung nếu app chưa đăng ký endpoint đó. Không đưa PostgreSQL, Elasticsearch hoặc object storage vào cùng pod Backstage chỉ để chia sẻ lifecycle.

Tất cả replica phải dùng cùng cấu hình PostgreSQL, Search engine và TechDocs bucket/container. Không gắn volume local riêng làm nơi lưu TechDocs production.

### 9.2. Search và TechDocs có độ trễ cập nhật

Sau khi CI publish tài liệu, object storage đã có bản mới nhưng Search index có thể chưa được cập nhật cho tới lần chạy TechDocs collator tiếp theo. Đây là hai luồng độc lập:

1. CI generate/publish site.
2. TechDocs backend đọc site từ object storage.
3. Search collator lấy tài liệu cần index.
4. Search engine cập nhật index và phục vụ query.

Theo dõi thời gian từ publish đến khi search thấy tài liệu. Nếu cần gần real-time, điều chỉnh lịch collator hoặc xây cơ chế trigger phù hợp; tránh giả định publish object storage đồng nghĩa Search index cập nhật tức thời.

### 9.3. Cache TechDocs

Nếu object storage ở xa backend hoặc thời gian tải trang cao, có thể cấu hình cache backend được Backstage hỗ trợ để cache response của TechDocs. Cache là lớp tăng tốc; object storage vẫn là nguồn lưu trữ chuẩn.

Đặt TTL và invalidation phù hợp để khi CI publish bản mới, người dùng không tiếp tục thấy nội dung cũ quá lâu. Không dùng cache local của từng pod làm nơi lưu bản duy nhất.

## 10. Backup, restore và disaster recovery

### 10.1. PostgreSQL

PostgreSQL chứa state nghiệp vụ:

- Backup/snapshot định kỳ.
- PITR nếu cần phục hồi theo thời điểm.
- Kiểm tra restore database và plugin migrations.
- Lưu retention theo yêu cầu tổ chức.
- Xác minh quyền truy cập và TLS sau failover/restore.

### 10.2. Search index

Search index có thể được tạo lại từ Catalog, TechDocs và các collators. Khi cần rút ngắn thời gian phục hồi, có thể snapshot search cluster. Sau restore, kiểm tra mapping/index version và chạy collators để đồng bộ dữ liệu mới nhất.

Không coi Search index là bản backup duy nhất của Catalog entity hoặc tài liệu.

### 10.3. TechDocs object storage

- Bật versioning hoặc cơ chế giữ object cũ theo policy.
- Dùng replication/cross-region backup nếu RPO/RTO yêu cầu.
- Giữ source docs trong Git repository; object storage chứa output đã sinh.
- Kiểm tra object count, dung lượng, access log và lỗi publish.
- Kiểm thử khôi phục một entity site theo namespace/kind/name.

TechDocs source trong Git và static output trong object storage là hai lớp khác nhau. Nếu bucket bị xóa, có thể generate/publish lại từ source, nhưng cần pipeline, credentials và thời gian build để khôi phục.

### 10.4. Runbook phục hồi

1. Khôi phục PostgreSQL tới snapshot/PITR phù hợp.
2. Khởi động Backstage với cùng phiên bản code/config tương thích schema.
3. Xác minh Catalog, Auth, Scaffolder và plugin persistence.
4. Khôi phục hoặc tái tạo Search index, sau đó chạy collators.
5. Khôi phục TechDocs bucket hoặc publish lại site từ repository.
6. Chạy smoke tests và xác nhận owner/entity links, TechDocs và Search.
7. Ghi nhận thời điểm dữ liệu cuối cùng được phục hồi và các thay đổi bị mất nếu có.

## 11. Kiểm thử kết nối và troubleshooting

### 11.1. Ma trận kiểm tra

| Kiểm tra | Cách xác minh | Kết quả mong đợi |
| --- | --- | --- |
| PostgreSQL network | Kết nối từ Backstage pod tới host/port | TCP/TLS thành công |
| PostgreSQL auth | Khởi động backend và gọi plugin cần DB | Không có authentication/permission error |
| Plugin databases/schemas | Kiểm tra database/schema theo plugin ID | Vùng dữ liệu được tạo/provision đúng |
| Connection pool | Theo dõi active/idle/waiting connections | Không cạn connection khi tải bình thường |
| Search engine | Query thử Catalog entity | Có kết quả đúng |
| Catalog collator | Kiểm tra index sau khi Catalog thay đổi | Entity mới/cập nhật xuất hiện |
| TechDocs publisher | Publish site test từ CI | Object xuất hiện đúng entity path |
| TechDocs reader | Mở trang trong Backstage | Tài liệu được tải qua backend |
| Shared replicas | Mở TechDocs/Search qua nhiều replica | Kết quả nhất quán |
| Restore | Khôi phục bản backup vào môi trường thử | Dữ liệu đọc được và ứng dụng khởi động |

### 11.2. Lỗi PostgreSQL

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| ECONNREFUSED | Sai host/port, firewall hoặc database chưa sẵn sàng | Kiểm tra DNS, route, security group và service |
| Password authentication failed | Secret sai hoặc role chưa được provision | Kiểm tra secret version và PostgreSQL role |
| Permission denied to create database | Role không có quyền tạo database | DBA tạo trước logical databases hoặc cấp quyền phù hợp |
| TLS error | CA bundle hoặc hostname không khớp | Cập nhật CA và kiểm tra certificate chain |
| Pool acquire timeout | Pool quá nhỏ hoặc query/transaction giữ connection lâu | Theo dõi pool wait, tối ưu query và tính lại connection budget |
| Dữ liệu plugin trống sau đổi mode | Database/schema đích mới chưa có dữ liệu | Kiểm tra pluginDivisionMode/prefix và thực hiện data migration |

### 11.3. Lỗi Search

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Search vẫn dùng Lunr | Chưa cài/đăng ký engine module hoặc module load lỗi | Kiểm tra backend registration và startup log |
| PostgreSQL Search lỗi version | PostgreSQL thấp hơn yêu cầu Search module | Nâng PostgreSQL lên phiên bản được hỗ trợ |
| Elasticsearch/OpenSearch không kết nối | Sai endpoint, TLS hoặc credentials | Kiểm tra DNS, certificate, auth và network |
| Không tìm thấy entity | Catalog collator chưa chạy hoặc indexing lỗi | Kiểm tra collator schedule/log và index |
| Không tìm thấy TechDocs page | Site chưa publish hoặc TechDocs collator chưa index | Kiểm tra object path và collator |
| Search query chậm | Index lớn, thiếu tài nguyên hoặc highlight tốn chi phí | Theo dõi latency và điều chỉnh engine/highlight |

### 11.4. Lỗi TechDocs storage

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| AccessDenied khi publish | CI role thiếu Put/Delete/List permission | Kiểm tra IAM policy đúng bucket và prefix |
| Backstage không đọc được site | Runtime role thiếu GetObject/ListBucket | Cấp read-only permission |
| Site trả 404 | Sai namespace/kind/name hoặc chưa publish | So sánh Catalog entity ID với CLI entity |
| Pod A có docs, pod B không có | Đang dùng local filesystem | Chuyển sang shared object storage |
| Publish thành công nhưng Search không thấy | Collator chưa chạy hoặc indexing lỗi | Kiểm tra TechDocs collator và Search logs |
| Trang hiển thị nội dung cũ | Cache chưa hết hạn/invalidation | Kiểm tra cache TTL và publish time |
| techdocs_metadata.json thiếu | Dùng generator/output không tương thích | Dùng TechDocs CLI/container đúng phiên bản |

## 12. Quy trình triển khai mẫu cho DEVOPS_BACKSTAGE

Giả sử Backstage chạy trên Kubernetes với ba replica, Catalog có vài nghìn entity và các repository dịch vụ publish TechDocs riêng:

1. Provision PostgreSQL managed instance trong private network.
2. Cấu hình backend.database.client: pg, TLS và role runtime.
3. Dùng database-per-plugin mặc định; nếu chỉ được cấp một database thì chọn schema mode trước khi tạo dữ liệu.
4. Cài pg driver và kiểm tra plugin migrations/startup.
5. Chọn PostgreSQL Search cho quy mô index phù hợp; cài Search backend, PG engine, Catalog và TechDocs collators.
6. Nếu search workload lớn, provision Elasticsearch/OpenSearch và thay PG engine bằng Elasticsearch module.
7. Tạo S3 bucket riêng cho TechDocs, bật encryption/versioning và chặn public access.
8. Cấu hình techdocs.builder: external và techdocs.publisher.type: awsS3 cho Backstage.
9. Cấp read-only S3 role cho Backstage runtime; cấp write role cho repository CI.
10. Thêm techdocs-cli generate và publish vào CI của các repository có docs.
11. Tăng Backstage replicas sau load balancer; mọi replica dùng chung PostgreSQL, Search và bucket.
12. Thiết lập backup/PITR, object retention, Search rebuild và smoke test.
13. Kiểm thử failover PostgreSQL, mất kết nối Search, object storage AccessDenied và phục hồi TechDocs.

Với cách này, vòng đời pod Backstage độc lập với vòng đời dữ liệu. Khi scale hoặc rollout, các replica cùng truy cập một nguồn state và tài liệu nhất quán.

## 13. Bài tập thực hành

Một tổ chức triển khai DEVOPS_BACKSTAGE trên Kubernetes với hai môi trường staging và production. Portal có Catalog, Scaffolder, TechDocs, plugin CI status và khoảng 20.000 tài liệu/entity được đưa vào Search.

Hãy thiết kế:

1. PostgreSQL connection config cho từng môi trường, TLS và role runtime.
2. Cách chia database theo plugin hoặc schema nếu DBA chỉ cấp một database.
3. Lựa chọn PostgreSQL Search hay OpenSearch, kèm lý do dựa trên quy mô và vận hành.
4. Danh sách backend modules và collators cần đăng ký.
5. TechDocs bucket/container dùng chung, entity path và builder external.
6. IAM/workload identity tách quyền đọc của Backstage và quyền publish của CI.
7. Network policy cho PostgreSQL, Search và object storage.
8. Connection budget khi có ba replica và nhiều plugin dùng database.
9. Backup/restore plan cho PostgreSQL, Search index và TechDocs object storage.
10. Test matrix xác nhận Search, TechDocs và Catalog hoạt động nhất quán trên mọi replica.

**Tiêu chí hoàn thành:** PostgreSQL là nguồn persistence bền vững; Search engine được đăng ký và index từ đúng collators; TechDocs CI publish vào một kho dùng chung; Backstage runtime chỉ có quyền cần thiết; các replica không phụ thuộc filesystem local; backup/restore và smoke tests được xác minh.

## Tài liệu tham khảo chính thức

- [Backstage – Database](https://backstage.io/docs/getting-started/config/database/)
- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)
- [Backstage – Switching Backstage from SQLite to PostgreSQL](https://backstage.io/docs/tutorials/switching-sqlite-postgres/)
- [Backstage – Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Backstage – Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Backstage – TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage – TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage – Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage – Configuring CI/CD to generate and publish TechDocs sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage – Scaling Backstage Deployments](https://backstage.io/docs/deployment/scaling/)
