# Đăng ký và kiểm tra snapshot repository

Snapshot repository là nơi lưu snapshot bên ngoài data path của Elasticsearch. Trước khi tạo hoặc khôi phục snapshot, cluster phải đăng ký repository để biết loại storage, vị trí lưu dữ liệu, credential và cách truy cập. Repository cần hoạt động ổn định trên tất cả node có thể tham gia snapshot/restore.

Bài học thuộc chương **Sao lưu và khôi phục** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích vai trò của snapshot repository và phân biệt repository với snapshot.
2. Chọn repository type phù hợp cho self-managed, cloud storage hoặc nguồn chỉ đọc.
3. Đăng ký shared filesystem repository và cloud repository.
4. Quản lý credential bằng Elasticsearch keystore hoặc identity của hạ tầng.
5. Đăng ký repository ở chế độ read-write hoặc read-only đúng mục đích.
6. Kiểm tra repository trên toàn cluster bằng Verify API.
7. Kiểm tra sâu semantics và hiệu năng bằng Repository Analysis API.
8. Chọn default repository, xử lý lỗi thường gặp và vận hành repository an toàn.

> Ví dụ API theo tài liệu Elasticsearch 8.19/9.x hiện hành. Một số chi tiết repository type, secure setting và deployment workflow thay đổi theo phiên bản hoặc nền tảng; kiểm tra tài liệu đúng phiên bản đang chạy.

## 1. Snapshot repository là gì?

Snapshot là bản sao lưu nhất quán của một hoặc nhiều index, data stream và cluster metadata được tạo bởi Elasticsearch Snapshot and Restore API. Snapshot repository là storage location mà Elasticsearch dùng để lưu các snapshot đó.

Một repository có thể chứa nhiều snapshot. Mỗi snapshot tham chiếu tới dữ liệu shard đã được lưu trong repository; nhiều snapshot có thể chia sẻ các segment/blob giống nhau để tiết kiệm storage. Vì vậy, không nên tự ý xóa file hoặc thư mục bên trong repository.

### 1.1. Repository khác snapshot như thế nào?

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Repository | Cấu hình kết nối tới nơi lưu snapshot | `archive_repo` |
| Snapshot | Một lần chụp dữ liệu tại thời điểm cụ thể | `nightly-2026.11.29` |
| Index trong snapshot | Index được bao gồm trong snapshot | `orders-2026.11` |
| Storage backend | Nơi lưu các blob/metadata | S3 bucket, Azure container, GCS bucket, NFS |
| Repository settings | Cấu hình location, client, base path, read-only, throttling | `bucket`, `location`, `readonly` |

Repository không tự động tạo snapshot. Sau khi đăng ký, cần dùng Snapshot API hoặc Snapshot Lifecycle Management (SLM) để tạo và quản lý snapshot.

### 1.2. Luồng đăng ký và xác minh

```mermaid
flowchart TD
    A["Chọn storage backend"] --> B["Chuẩn bị quyền và network"]
    B --> C["Cấu hình secure settings / path.repo"]
    C --> D["Đăng ký repository"]
    D --> E["Elasticsearch tự verify các node"]
    E --> F{"Verify thành công?"}
    F -->|Không| G["Kiểm tra credential, path, DNS, TLS, permissions"]
    G --> D
    F -->|Có| H["GET repository / _verify"]
    H --> I["Repository Analysis"]
    I --> J["Tạo smoke-test snapshot"]
    J --> K["Kiểm tra snapshot và thử restore"]
```

Verify thành công là điều kiện cần nhưng chưa chứng minh storage đáp ứng đầy đủ semantics khi nhiều node đọc/ghi đồng thời. Repository Analysis và smoke test giúp kiểm tra sâu hơn.

## 2. Chọn repository type

Với self-managed Elasticsearch, các repository type tích hợp phổ biến gồm:

| Type | Backend | Quyền truy cập | Trường hợp phù hợp |
|---|---|---|---|
| `fs` | Shared filesystem như NFS hoặc mount chung | Read-write hoặc read-only | Hạ tầng self-managed có shared storage |
| `s3` | AWS S3 hoặc implementation tương thích đầy đủ | Read-write hoặc read-only | Backup trên object storage |
| `gcs` | Google Cloud Storage | Read-write hoặc read-only | Cluster chạy trên GCP hoặc dùng GCS |
| `azure` | Azure Blob Storage | Read-write hoặc read-only | Cluster chạy trên Azure hoặc dùng Blob Storage |
| `url` | URL `file`, `http`, `https`, `ftp` được cho phép | Luôn read-only | Khôi phục snapshot từ nguồn được công bố qua URL |
| `source` | Repository dạng source-only, ủy quyền tới repository type khác | Theo cấu hình delegated repository | Use case source-only chuyên biệt |
| HDFS | Hadoop Distributed File System qua plugin chính thức | Theo plugin/backend | Hệ thống Hadoop hiện hữu |

Không phải mọi storage tương thích giao thức đều phù hợp. Ví dụ S3-compatible storage phải triển khai đúng các API, error behavior, consistency và concurrent access semantics mà Elasticsearch yêu cầu. Chỉ có thể liệt kê được bucket hoặc upload được một file không chứng minh storage đủ an toàn cho snapshot repository.

### 2.1. Chọn backend theo deployment

- **Self-managed:** có thể đăng ký các repository type được hỗ trợ trực tiếp; shared filesystem cần cấu hình `path.repo`.
- **Elastic Cloud Hosted:** deployment thường đã có repository `found-snapshots` được quản lý bởi nền tảng. Có thể đăng ký custom repository nếu use case và loại storage được hỗ trợ.
- **Elastic Cloud Enterprise (ECE):** repository backup tự động được quản lý ở platform level; custom repository có workflow riêng.
- **Elastic Cloud on Kubernetes (ECK):** Elasticsearch dùng các repository type tương ứng self-managed, nhưng ECK không tự động cấu hình toàn bộ repository cho cluster.
- **Read-only restore source:** cân nhắc URL repository hoặc đăng ký repository backend ở chế độ `readonly: true`.

Không tạo repository mới một cách máy móc nếu deployment đã có repository do nền tảng quản lý. Trước tiên đọc danh sách repository và tài liệu deployment.

### 2.2. Một repository chỉ nên có một writer

Nếu nhiều cluster cùng truy cập một bucket/repository, chỉ một cluster được phép ghi. Các cluster còn lại phải đăng ký repository với `readonly: true`.

Không cho nhiều cluster ghi đồng thời vào cùng repository. Việc này có thể làm hỏng repository metadata và khiến snapshot không thể restore. Read-only registration còn giúp cluster không cache nội dung repository theo cách làm các thay đổi từ writer khác bị ẩn.

Nếu repository được dùng chung giữa các cluster, nên duy trì cùng phiên bản Elasticsearch trên các cluster truy cập repository. Repository đã được một phiên bản mới ghi có thể không tương thích với phiên bản cũ hơn.

## 3. Quyền và điều kiện trước khi đăng ký

### 3.1. Cluster privilege

Create or update snapshot repository API yêu cầu cluster privilege `manage`. Người dùng thao tác qua Kibana Snapshot and Restore cần các privilege phù hợp cho chức năng quản lý snapshot/repository, ví dụ `monitor`, `manage_slm`, `cluster:admin/snapshot` và `cluster:admin/repository`; thay đổi default repository cần thêm quyền cập nhật cluster settings.

Global cluster metadata phải cho phép ghi. Nếu cluster đang bị block read-only hoặc metadata write block, việc đăng ký repository sẽ thất bại.

### 3.2. Quyền ở storage backend

Elasticsearch process phải có quyền phù hợp với repository:

- Shared filesystem: quyền đọc, tạo, ghi, rename và list file/directory theo yêu cầu của repository.
- S3: quyền bucket/object phù hợp với thao tác list, read, write, multipart upload và delete do snapshot lifecycle thực hiện.
- GCS/Azure: quyền truy cập container/bucket và object theo loại operation.
- URL repository: node phải truy cập được URL qua network và URL phải nằm trong allowlist nếu dùng HTTP/HTTPS/FTP.

Cấp quyền theo nguyên tắc least privilege. Quyền chỉ đọc phù hợp với cluster restore-only; cluster tạo snapshot cần quyền ghi và xóa blob theo workflow.

### 3.3. Network và TLS

Kiểm tra DNS, routing, firewall, proxy, TLS certificate và endpoint từ các node Elasticsearch liên quan. Với cloud object storage, tất cả node có thể tham gia snapshot/restore phải truy cập được storage endpoint.

Nếu chỉ master node truy cập được bucket nhưng data node không truy cập được, repository verification có thể thất bại. Không vô hiệu hóa TLS verification hoặc mở network rộng chỉ để làm request chạy qua.

### 3.4. Quyền đăng ký khác quyền tạo snapshot

Đăng ký repository thành công không có nghĩa user runtime đã có quyền tạo snapshot. Tách vai trò quản trị repository, tạo snapshot, restore snapshot và theo dõi để ứng dụng hoặc operator chỉ được cấp đúng quyền cần thiết.

## 4. Đăng ký shared filesystem repository

Shared filesystem repository chỉ dành cho self-managed Elasticsearch. Tất cả master-eligible nodes và data nodes phải mount cùng một filesystem tại cùng path; thao tác ghi từ một node phải hiển thị nhất quán trên các node còn lại.

### 4.1. Khai báo path.repo

Trong `elasticsearch.yml` trên tất cả master-eligible nodes và data nodes:

```yaml
path:
  repo:
    - /mnt/es-snapshots
```

Trên Windows có thể dùng path dạng DOS hoặc UNC; cần escape dấu backslash trong YAML:

```yaml
path:
  repo:
    - "E:\\Mount\\Backups"
    - "\\\\BACKUP-SERVER\\Elasticsearch\\Snapshots"
```

`path.repo` là static node setting. Nếu cluster đang chạy, thay đổi này yêu cầu rolling restart các node liên quan. Cấu hình path phải nhất quán trên tất cả node có thể tham gia snapshot/restore; không chỉ cấu hình ở elected master.

### 4.2. Đăng ký repository

Sau khi filesystem đã được mount và các node đã restart với `path.repo`, đăng ký repository:

```http
PUT _snapshot/fs_archive
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/production",
    "compress": true
  }
}
```

Nếu `location` là relative path, Elasticsearch resolve nó dựa trên phần tử đầu tiên trong `path.repo`. Ví dụ:

```http
PUT _snapshot/fs_archive
{
  "type": "fs",
  "settings": {
    "location": "production"
  }
}
```

Ví dụ Windows:

```http
PUT _snapshot/fs_archive
{
  "type": "fs",
  "settings": {
    "location": "E:\\Mount\\Backups\\production"
  }
}
```

Đường dẫn `location` phải nằm trong một path đã khai báo ở `path.repo`. Không dùng local disk riêng của một node làm shared repository nếu các node khác không truy cập được.

### 4.3. Kiểm tra quyền filesystem

Elasticsearch chạy dưới user hệ điều hành riêng. User này phải có quyền đọc/ghi repository path. Với NFS, kiểm tra numeric UID/GID giữa các node; hai user cùng tên `elasticsearch` nhưng khác UID/GID có thể không có quyền như mong đợi.

Kiểm tra khả năng tạo, rename, list và đọc file từ đúng security context mà Elasticsearch sử dụng. Nếu Verify hoặc Analysis API báo permission denied, xử lý ở filesystem/NFS mount và OS permissions trước khi thử lại.

## 5. Đăng ký AWS S3 repository

S3 repository dùng `type: s3`. Cấu hình bucket là bắt buộc; client credential được cấu hình riêng qua secure settings hoặc identity của hạ tầng.

### 5.1. Ưu tiên workload identity

Trong AWS, ưu tiên IAM role gắn với EC2 instance, ECS task hoặc Kubernetes service account/workload identity khi deployment hỗ trợ. Cách này dùng temporary credentials và tránh phải lưu static access key lâu dài.

Nếu phải dùng access key, lưu trong Elasticsearch keystore. Không đưa secret vào request JSON, `elasticsearch.yml`, Git hoặc file cấu hình công khai.

### 5.2. Cài đặt secure settings

Trên mỗi node cần truy cập S3, thêm credential vào Elasticsearch keystore:

```bash
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key
```

Nếu dùng temporary session credential, cấu hình thêm `s3.client.default.session_token`. Keystore là nơi lưu secure settings; không copy secret ra log hoặc shell command argument.

Nếu cần chỉ định region cụ thể, đây là S3 client setting trong `elasticsearch.yml`, không phải repository setting:

```yaml
s3.client.default.region: ap-southeast-1
```

Secure settings của S3 client có thể reload. Sau khi cập nhật keystore trên mọi node cần truy cập repository, gọi API:

```http
POST _nodes/reload_secure_settings
```

Nếu keystore được bảo vệ bằng password, gửi `secure_settings_password` trong request body. Kiểm tra response có `failed: 0`. Nếu setting thay đổi không hỗ trợ reload ở phiên bản đang chạy, thực hiện restart theo kế hoạch.

### 5.3. Đăng ký S3 repository

```http
PUT _snapshot/s3_archive
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-snapshots",
    "client": "default",
    "base_path": "production/search-cluster"
  }
}
```

`client` trỏ tới S3 client đã cấu hình. `base_path` giúp phân tách dữ liệu repository trong cùng bucket; không đặt hai repository trùng location/base path rồi coi chúng là hai repository độc lập.

Region phải khớp bucket. Endpoint, proxy và các setting S3 client khác nên được cấu hình theo tài liệu S3 repository settings. Không tự thêm endpoint tùy chỉnh nếu chưa xác minh implementation tương thích.

IAM policy cần cấp các quyền bucket/object tối thiểu cho các thao tác mà snapshot repository thực hiện, thường gồm list bucket, lấy bucket location, list multipart uploads, đọc/ghi/xóa object, abort multipart upload và list multipart upload parts. Thu hẹp resource ARN vào bucket và prefix được dành riêng cho repository.

### 5.4. Cảnh báo về storage class và lifecycle

Không chuyển object snapshot sang storage class không được hỗ trợ như Glacier/Deep Archive và không đặt lifecycle rule tự động expire object trong repository. Việc xóa hoặc chuyển object mà Elasticsearch cần có thể làm snapshot mất khả năng restore. Chỉ dùng lifecycle rule đã được tài liệu Elasticsearch và storage provider xác nhận tương thích.

## 6. Đăng ký Google Cloud Storage và Azure Blob Storage

### 6.1. Google Cloud Storage

GCS repository sử dụng `type: gcs` và bucket:

```http
PUT _snapshot/gcs_archive
{
  "type": "gcs",
  "settings": {
    "bucket": "company-es-snapshots",
    "base_path": "production/search-cluster",
    "client": "default"
  }
}
```

Cấu hình authentication theo GCS client settings và cơ chế service account/identity của môi trường. Không nhúng service account JSON hoặc private key trực tiếp vào request body.

Nếu dùng service account JSON file trên self-managed cluster, lưu file bằng `add-file` vào keystore, ví dụ `gcs.client.default.credentials_file`; không dùng biến `GOOGLE_APPLICATION_CREDENTIALS` để trỏ file local vì cách discovery đó không được hỗ trợ đầy đủ trong Elasticsearch.

Ví dụ thêm file credential vào keystore trên từng node:

```bash
bin/elasticsearch-keystore add-file gcs.client.default.credentials_file /secure/path/service-account.json
```

### 6.2. Azure Blob Storage

Azure repository sử dụng `type: azure` và container:

```http
PUT _snapshot/azure_archive
{
  "type": "azure",
  "settings": {
    "container": "elasticsearch-snapshots",
    "base_path": "production/search-cluster",
    "client": "default"
  }
}
```

Cấu hình storage account và credential bằng secure settings theo Azure repository documentation. Kiểm tra container tồn tại, quyền blob read/write/list/delete phù hợp và endpoint có thể truy cập từ các node.

Với self-managed cluster, client mặc định cần secure setting `azure.client.default.account`; nếu dùng shared key hoặc SAS token, thêm `azure.client.default.key` hoặc `azure.client.default.sas_token` vào keystore. Có thể dùng Managed Identity hoặc Workload Identity nếu môi trường được hỗ trợ.

Ví dụ tạo client mặc định bằng keystore:

```bash
bin/elasticsearch-keystore add azure.client.default.account
bin/elasticsearch-keystore add azure.client.default.key
```

### 6.3. Không trộn credential giữa các client

Có thể cấu hình nhiều named clients nếu một cluster cần truy cập nhiều bucket/account. Đặt tên client rõ ràng và chỉ repository tương ứng dùng client đó. Ví dụ `s3.client.archive_eu.*` hoặc `gcs.client.analytics.*`; secure setting tương ứng phải có trên các node cần thực thi repository operation.

## 7. Read-only URL và source-only repository

### 7.1. Read-only URL repository

URL repository cho cluster quyền đọc snapshot được công bố qua URL. Các protocol hỗ trợ gồm `file`, `http`, `https`, `ftp` và `jar`; repository type này luôn read-only.

Ví dụ nguồn HTTP:

```http
PUT _snapshot/remote_archive
{
  "type": "url",
  "settings": {
    "url": "https://backup.example.net/elasticsearch/snapshots"
  }
}
```

Với URL dùng HTTP, HTTPS hoặc FTP, cấu hình allowlist `repositories.url.allowed_urls` trên các node theo yêu cầu phiên bản. Với URL dùng `file:`, đường dẫn phải là shared filesystem có thể truy cập từ tất cả master/data nodes và được khai báo trong `path.repo`.

URL repository không thể tạo snapshot, không thể làm default repository và chỉ phù hợp để restore hoặc đọc snapshot từ nguồn được công bố.

### 7.2. Source-only repository

Source-only repository lưu snapshot chỉ chứa `_source` cùng metadata cần thiết, ủy quyền phần lưu trữ cho một repository backend đã đăng ký. Cách này có thể giảm đáng kể dung lượng, nhưng snapshot không chứa các cấu trúc index/doc values cần để search ngay.

Điều kiện quan trọng:

- Index phải bật `_source` và không áp dụng source filtering.
- Index dùng synthetic source không thể restore từ source-only snapshot.
- Index restore từ source-only snapshot ở trạng thái read-only và chỉ hỗ trợ `match_all`/scroll cùng `_get` để phục vụ reindex.
- Mapping gốc có trong metadata; cần reindex dữ liệu sang index/data stream mới để query như bình thường.

Ví dụ source-only repository ủy quyền dữ liệu cho shared filesystem location đã được khai báo trong `path.repo`:

```http
PUT _snapshot/source_archive
{
  "type": "source",
  "settings": {
    "delegate_type": "fs",
    "location": "/mnt/es-snapshots/source-only"
  }
}
```

Đây là lựa chọn chuyên biệt cho archive hoặc migration khi chấp nhận reindex sau restore. Không dùng source-only snapshot như bản restore trực tiếp để phục vụ truy vấn production.

## 8. Đăng ký và cập nhật repository bằng API

### 8.1. Create or update repository API

API chính:

```http
PUT _snapshot/<repository_name>
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/production"
  }
}
```

Có thể dùng `POST` thay `PUT`. API yêu cầu cluster privilege `manage` và cluster global metadata phải writable.

Khi đăng ký, `verify` mặc định là `true`; Elasticsearch tự kiểm tra repository trên tất cả master và data nodes. Có thể bỏ qua bước tự động bằng query parameter `?verify=false`, nhưng chỉ dùng trong tình huống chẩn đoán có chủ đích. Nếu bỏ qua, phải chạy Verify API thủ công sau đó.

### 8.2. Liệt kê và đọc repository

Liệt kê repository đã đăng ký:

```http
GET _snapshot
```

Đọc cấu hình repository cụ thể:

```http
GET _snapshot/fs_archive
```

Liệt kê tất cả repository:

```http
GET _snapshot/_all
```

Kiểm tra type, settings và `readonly` để xác nhận cluster đang dùng đúng backend. Không dựa vào tên repository để suy ra storage location; tên chỉ là identifier do quản trị viên đặt.

### 8.3. Cập nhật repository

Có thể gọi lại `PUT _snapshot/<repository_name>` để cập nhật settings. Trước khi thay đổi location, bucket, container hoặc base path, hãy xác nhận repository đó có snapshot đang được sử dụng hay không.

Không tái sử dụng tên repository cũ để trỏ sang một storage location khác nếu chưa có migration plan. Một cấu hình mới nhưng cùng tên có thể khiến cluster không còn truy cập được snapshot cũ. Khi cần di chuyển dữ liệu, đăng ký repository đích riêng, sao chép theo quy trình snapshot/restore được hỗ trợ và kiểm tra restore trước khi ngừng repository nguồn.

## 9. Verify repository

Verify API kiểm tra các misconfiguration thường gặp, đặc biệt là khả năng kết nối và truy cập repository trên các node liên quan.

Verify API và Repository Analysis API đều yêu cầu cluster privilege `manage`.

### 9.1. Chạy Verify API

```http
POST _snapshot/fs_archive/_verify
```

Nếu thành công, response trả về danh sách node đã tham gia verification. Đối chiếu node ID/name để chắc chắn các master/data nodes liên quan đều có thể truy cập repository.

Nếu thất bại, response thường chỉ ra node hoặc thao tác gặp lỗi. Kiểm tra log Elasticsearch trên node được nêu cùng filesystem permissions, DNS, TLS, proxy, credential và network route.

### 9.2. Verify tự động khi đăng ký

Khi gọi Create or update repository API với mặc định, Elasticsearch đã thực hiện verification. Vì vậy, một response đăng ký thành công là tín hiệu rằng bước verify ban đầu đã qua.

Vẫn nên gọi Verify API sau khi:

- Thay đổi mount, credential hoặc network.
- Thêm node mới vào cluster.
- Thay đổi role hoặc data tier.
- Thay đổi IAM role/service account hoặc quyền storage.
- Khôi phục repository từ bản backup độc lập.
- Điều tra lỗi snapshot/restore hoặc repository access.

### 9.3. Verify không phải bài kiểm tra toàn diện

Verify API kiểm tra repository có sẵn và hoạt động trên các node. Nó không mô phỏng đầy đủ mọi tình huống ghi/đọc đồng thời, atomicity, overwrite, multipart upload hoặc tải production.

Để đánh giá storage compatibility và hiệu năng, dùng Repository Analysis API ở phần tiếp theo. Sau đó tạo một snapshot nhỏ và thử restore trên môi trường kiểm thử để xác nhận toàn bộ luồng.

## 10. Repository Analysis API

Repository Analysis thực hiện chuỗi thao tác read/write trên repository để phát hiện hành vi không đúng và đo đặc tính hiệu năng. API hữu ích với NFS, object storage hoặc S3-compatible storage của nhà cung cấp thứ ba.

### 10.1. Chạy bài phân tích nhỏ đầu tiên

Bắt đầu bằng cấu hình nhỏ:

```http
POST _snapshot/s3_archive/_analyze?blob_count=10&max_blob_size=1mb&timeout=120s
```

API ghi các blob thử nghiệm, đọc lại từ nhiều node, kiểm tra một số thao tác đồng thời và xóa dữ liệu thử nghiệm. Response có summary và có thể có timing detail nếu bật `detailed=true`.

Đừng bắt đầu bằng bài test nhiều terabyte trên production. Repository Analysis tiêu thụ network bandwidth, storage I/O, request quota và dung lượng repository. Chọn thời điểm phù hợp, theo dõi tải và đặt timeout đủ dài.

### 10.2. Đánh giá storage gần production

Nếu bài test nhỏ thành công, tăng dần tải trên cluster nhiều node có kích thước gần production. Tài liệu API hiện hành gợi ý với realistic analysis nên tăng dần tới ít nhất:

- `blob_count` khoảng 2.000.
- `max_blob_size` khoảng 2 GB.
- `max_total_data_size` khoảng 1 TB.
- `register_operation_count` khoảng 100.
- Timeout đủ lớn, có thể từ một giờ trở lên.

Đây là quy mô kiểm tra tham chiếu, không phải lệnh mặc định cần chạy ở mọi môi trường. Lên kế hoạch với storage owner để tránh ảnh hưởng workload khác; có thể giới hạn bandwidth qua repository settings và `indices.recovery.max_bytes_per_sec`.

### 10.3. Những semantics API đang kiểm tra

Repository phải bảo đảm:

- Blob đã ghi phải đọc được ngay theo read-after-write guarantees cần thiết.
- Read đồng thời với write không được trả dữ liệu một phần.
- Overwrite không được trả nội dung trộn giữa blob cũ và mới.
- Write bị hủy trước khi hoàn tất không được xuất hiện như blob hoàn chỉnh.
- Compare-and-exchange trên linearizable register phải có hành vi đúng khi nhiều node tranh chấp.
- Dữ liệu đã ghi phải bền vững và không bị silent corruption.

Repository Analysis kiểm tra một tập hành vi hữu hạn; thành công không chứng minh tuyệt đối durability hoặc khả năng chống silent corruption trong mọi sự cố. Storage backend vẫn cần durability, redundancy, integrity monitoring và SLA riêng.

### 10.4. Xử lý kết quả lỗi

Nếu API phát hiện hành vi bất thường, không dùng repository đó cho production snapshot cho tới khi nguyên nhân được khắc phục. Kiểm tra `issues_detected`, thao tác lỗi, node thực hiện và log.

Nếu test bị hủy hoặc thất bại, API có thể để lại dữ liệu thử nghiệm. Kiểm tra đường dẫn blob còn sót được nêu trong response/log và làm theo hướng dẫn cleanup. Không xóa file ngẫu nhiên bên trong repository; chỉ xử lý đúng path được chỉ ra bởi API sau khi xác nhận an toàn.

## 11. Chọn default snapshot repository

Từ Stack 9.5+, có thể đặt default repository bằng cluster setting `repositories.default_repository`. Tính năng hiện hành sử dụng setting này cho Data stream lifecycle (DLM) khi tạo searchable snapshot chuyển dữ liệu sang frozen tier.

Đăng ký repository trước, sau đó đặt default:

```http
PUT _cluster/settings
{
  "persistent": {
    "repositories.default_repository": "s3_archive"
  }
}
```

Đọc lại setting:

```http
GET _cluster/settings?include_defaults=true&filter_path=*.repositories.default_repository
```

Các ràng buộc:

- Repository phải được đăng ký trước khi đặt làm default.
- Repository read-only không thể làm default.
- URL repository không thể làm default.
- Không thể xóa repository đang là default; cần chuyển default sang repository khác hoặc bỏ setting trước.
- Nếu chưa cấu hình default repository, DLM không thể thực hiện chuyển searchable snapshot dựa trên setting này.

SLM policy tạo snapshot thông thường vẫn chỉ rõ repository trong policy; đừng giả định `repositories.default_repository` thay thế mọi repository name trong các snapshot workflow.

## 12. Smoke test: xác nhận ghi và đọc snapshot

Verify và Repository Analysis kiểm tra repository ở tầng storage. Một smoke test snapshot xác nhận Elasticsearch có thể tạo snapshot thực tế và đọc metadata snapshot.

### 12.1. Tạo index lab

```http
PUT repository-check
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "message": {
        "type": "keyword"
      }
    }
  }
}

PUT repository-check/_doc/1
{
  "message": "snapshot repository smoke test"
}

POST repository-check/_refresh
```

### 12.2. Tạo snapshot thử nghiệm

```http
PUT _snapshot/s3_archive/repository-check-2026.11.29?wait_for_completion=true
{
  "indices": "repository-check",
  "include_global_state": false
}
```

Kiểm tra trạng thái snapshot:

```http
GET _snapshot/s3_archive/repository-check-2026.11.29
```

Xác nhận snapshot `SUCCESS`, index được bao gồm, số shard thành công và không có shard failed. Nếu snapshot API thành công nhưng một số shard failed, không coi smoke test là PASS.

### 12.3. Thử restore trên index khác

Trong môi trường lab, có thể restore snapshot với tên mới:

```http
POST _snapshot/s3_archive/repository-check-2026.11.29/_restore
{
  "indices": "repository-check",
  "rename_pattern": "(.+)",
  "rename_replacement": "repository-check-restored",
  "include_global_state": false
}
```

Chờ recovery, sau đó query document:

```http
GET repository-check-restored/_search
{
  "query": {
    "term": {
      "message": "snapshot repository smoke test"
    }
  }
}
```

Một repository chỉ nên được đưa vào production sau khi đã kiểm chứng cả create và restore trong môi trường phù hợp. Smoke test không thay thế restore drill định kỳ trên tập dữ liệu và dung lượng thực tế.

## 13. Security, read-only và chia sẻ repository

### 13.1. Read-only registration

Cluster restore-only đăng ký repository với `readonly: true`:

```http
PUT _snapshot/central_archive
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-snapshots",
    "base_path": "production/search-cluster",
    "readonly": true
  }
}
```

Chỉ một cluster có quyền ghi vào repository. Tất cả cluster còn lại truy cập read-only. Nếu repository được dùng chung, nên đồng bộ phiên bản Elasticsearch giữa các cluster.

### 13.2. Bảo vệ credential

- Ưu tiên IAM role, workload identity hoặc service account với temporary credential.
- Nếu cần static secret, lưu trong Elasticsearch keystore.
- Không đưa key vào request body, shell script, Git, ticket hoặc log.
- Cấp quyền bucket/container tối thiểu cho thao tác snapshot/restore.
- Xoay vòng credential theo quy trình của cloud provider và reload/restart theo yêu cầu Elasticsearch.
- Dùng TLS và private endpoint khi hạ tầng hỗ trợ.

### 13.3. Ai được phép quản lý repository?

Tách privilege quản lý repository (`manage`) khỏi quyền tạo snapshot và restore trong vận hành thường ngày. Không cấp cluster-wide manage cho ứng dụng chỉ cần đọc dữ liệu hoặc khởi chạy backup theo policy.

Ghi lại owner, purpose, storage account, bucket/container, region, retention, writer cluster và các read-only consumers trong inventory vận hành.

## 14. Theo dõi, cleanup và integrity

### 14.1. Kiểm tra danh sách snapshot

Sau khi repository hoạt động, xem snapshot trong repository:

```http
GET _snapshot/s3_archive/_all
```

Theo dõi snapshot success/failure, duration, shard failures và storage growth. Repository có thể tăng dung lượng dù snapshot incremental, do index mới hoặc segment mới được tạo theo thời gian.

### 14.2. Cleanup dữ liệu không còn được tham chiếu

Snapshot deletion API tự quản lý việc tham chiếu blob dùng chung. Không xóa object hoặc file trực tiếp từ bucket/NFS.

Có thể gọi Cleanup Repository API để xóa blob không còn được snapshot nào tham chiếu:

```http
POST _snapshot/s3_archive/_cleanup
```

Cleanup thường không cần chạy thường xuyên nếu snapshot deletion đã diễn ra bình thường. Đọc kết quả `deleted_bytes` và `deleted_blobs`; chỉ dùng API cleanup, không dùng script xóa file trong repository.

### 14.3. Verify repository integrity

Verify API và Repository Analysis là hai phép kiểm tra khác nhau. Từ Elasticsearch 8.16, có API kiểm tra integrity repository toàn diện hơn:

```http
POST _snapshot/s3_archive/_verify_integrity
```

API này được ghi nhận là experimental và có thể thay đổi theo phiên bản. Nếu nghi ngờ repository hỏng, trước khi chạy:

1. Dừng mọi hoạt động ghi vào repository.
2. Đăng ký repository read-only hoặc đảm bảo không có writer nào hoạt động.
3. Không tạo/xóa snapshot trong lúc integrity verification chạy.
4. Chạy API, đọc anomalies và xử lý theo runbook của storage backend.

Không chạy integrity verification đồng thời với snapshot create/delete vì nội dung repository thay đổi trong lúc kiểm tra có thể làm kết quả sai hoặc bỏ sót lỗi.


## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `repository_verification_exception` | Node không truy cập được repository | Đọc node lỗi, kiểm tra network, mount, DNS và endpoint |
| `path is not accessible` | `path.repo` chưa khai báo hoặc path sai | Kiểm tra static setting trên mọi master/data node và restart cần thiết |
| `AccessDenied` từ S3 | IAM policy thiếu quyền hoặc credential sai | Kiểm tra role, bucket policy, access key và secure settings |
| GCS/Azure authentication failure | Service account/credential không được node đọc | Kiểm tra client settings, keystore, identity và quyền bucket/container |
| Verify thành công nhưng snapshot thất bại | Verify chỉ kiểm tra truy cập cơ bản; write semantics hoặc quota/storage policy có vấn đề | Chạy Repository Analysis, smoke snapshot và đọc shard failure |
| Repository Analysis thất bại | Storage không hỗ trợ đầy đủ consistency/concurrency hoặc đang gián đoạn | Dừng rollout production, làm việc với storage provider và chạy lại test |
| URL repository bị từ chối | URL HTTP/HTTPS/FTP chưa được allowlist | Cấu hình `repositories.url.allowed_urls` và kiểm tra URL từ node |
| Nhiều cluster cùng ghi repository | Writer conflict, có nguy cơ hỏng metadata | Chỉ giữ một writer, đăng ký các cluster khác `readonly: true` |
| Repository không thể làm default | Repository read-only hoặc URL type | Dùng writable repository type được hỗ trợ |
| Repository update làm mất snapshot cũ | Thay location/bucket/base path dưới cùng tên | Khôi phục cấu hình nguồn hoặc đăng ký repository đúng location; không chỉnh file thủ công |
| Snapshot có shard failed | Shard unavailable hoặc lỗi đọc/ghi storage | Đọc snapshot details, cluster health, logs và thử lại sau khi xử lý nguyên nhân |

### 15.1. Checklist trước production

- [ ] Repository type được hỗ trợ bởi phiên bản và deployment.
- [ ] Tất cả master/data nodes truy cập được backend.
- [ ] Credential được quản lý bằng secure settings hoặc workload identity.
- [ ] Chỉ một cluster có quyền ghi vào repository.
- [ ] Repository được verify tự động hoặc đã chạy `_verify` thủ công.
- [ ] Repository Analysis đã được chạy ở mức tải phù hợp với rủi ro.
- [ ] Smoke snapshot và restore thành công.
- [ ] Region, network throughput, quota và storage lifecycle được xác nhận.
- [ ] Default repository được đặt đúng nếu DLM cần dùng.
- [ ] Có monitoring, owner, retention và runbook khắc phục lỗi.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Snapshot repository là gì?  
*Đáp án:* Storage location bên ngoài data path của Elasticsearch, dùng để lưu snapshot.

**Câu 2.** Repository khác snapshot như thế nào?  
*Đáp án:* Repository là cấu hình/backend lưu trữ; snapshot là bản chụp dữ liệu được lưu bên trong repository.

**Câu 3.** Vì sao shared filesystem cần `path.repo` trên mọi master/data node?  
*Đáp án:* Mọi node có thể tham gia snapshot/restore phải truy cập cùng filesystem path.

**Câu 4.** Vì sao chỉ một cluster được ghi vào repository dùng chung?  
*Đáp án:* Nhiều writer đồng thời có thể làm hỏng repository contents/metadata.

**Câu 5.** Làm thế nào để đăng ký S3 credential an toàn?  
*Đáp án:* Ưu tiên workload identity/IAM role; nếu dùng static key thì lưu trong Elasticsearch keystore.

**Câu 6.** URL repository có thể tạo snapshot không?  
*Đáp án:* Không. URL repository luôn read-only.

**Câu 7.** Verify repository API kiểm tra điều gì?  
*Đáp án:* Kiểm tra các misconfiguration thường gặp và khả năng truy cập repository từ các node liên quan.

**Câu 8.** Repository Analysis API khác Verify API thế nào?  
*Đáp án:* Analysis thực hiện read/write và thao tác đồng thời để kiểm tra semantics và hiệu năng sâu hơn.

**Câu 9.** Vì sao Repository Analysis cần được chạy thận trọng?  
*Đáp án:* Nó ghi/đọc lượng dữ liệu đáng kể, tiêu thụ network, storage I/O và quota.

**Câu 10.** `repositories.default_repository` dùng để làm gì?  
*Đáp án:* Chỉ định repository mặc định; trong Stack hiện hành, DLM dùng setting này khi chuyển data stream sang frozen searchable snapshot.

**Câu 11.** Source-only snapshot có thể query như snapshot thường ngay sau restore không?  
*Đáp án:* Không. Cần reindex dữ liệu sang index/data stream mới để có cấu trúc tìm kiếm đầy đủ.

**Câu 12.** Vì sao không được xóa file trực tiếp trong bucket repository?  
*Đáp án:* Snapshot có thể chia sẻ blob; Elasticsearch phải quản lý tham chiếu và cleanup để không làm hỏng snapshot khác.

**Câu 13.** Khi nghi repository integrity bị hỏng, cần làm gì trước khi verify integrity?  
*Đáp án:* Dừng mọi hoạt động ghi và bảo đảm repository không thay đổi trong lúc kiểm tra.

**Câu 14.** Verify API thành công có thay thế restore drill không?  
*Đáp án:* Không. Cần smoke snapshot/restore và restore drill định kỳ để kiểm tra toàn bộ luồng phục hồi.

## 17. Tài liệu tham khảo chính thức

1. [Manage snapshot repositories — repository types và deployment differences](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/manage-snapshot-repositories).
2. [Self-managed snapshot repositories — đăng ký, verify, cleanup và backup repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/self-managed).
3. [Create or update a snapshot repository API — repository settings và verify behavior](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-create-repository).
4. [Verify a snapshot repository API — kiểm tra node access](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-verify-repository).
5. [Analyze a snapshot repository API — consistency, concurrency và performance](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze).
6. [Shared filesystem repository — `path.repo`, mount và permission](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/shared-file-system-repository).
7. [S3 repository — bucket, client settings và credentials](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/s3-repository).
8. [Read-only URL repository — URL allowlist và read-only behavior](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/read-only-url-repository).
9. [Source-only repository — delegated storage và source-only restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/source-only-repository).
10. [Snapshot and restore settings — `repositories.default_repository`](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/snapshot-restore-settings).
11. [Verify repository integrity API — kiểm tra anomalies trong repository](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-verify-integrity).
12. [S3 repository settings — client region, endpoint, credentials và bucket permissions](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/s3-repository-settings).
13. [Google Cloud Storage repository — service account và bucket setup](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/google-cloud-storage-repository).
14. [Azure repository — client authentication và container setup](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/azure-repository).
15. [Secure settings — keystore và reloadable credentials](https://www.elastic.co/docs/deploy-manage/security/secure-settings).
16. [Reload secure settings API — áp dụng keystore changes trên các node](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-reload-secure-settings).

Đối chiếu tài liệu theo phiên bản Elasticsearch và deployment. Đặc biệt kiểm tra secure settings, S3-compatible storage, repository analysis và default repository trước khi áp dụng production.

## 18. Dọn dữ liệu lab

Nếu đã tạo smoke-test snapshot và index lab, trước tiên xóa snapshot qua Snapshot API:

```http
DELETE _snapshot/s3_archive/repository-check-2026.11.29
```

Sau đó xóa index lab:

```http
DELETE /repository-check
DELETE /repository-check-restored
```

Chỉ xóa repository khi không còn snapshot cần giữ, SLM/restore workflow không còn tham chiếu và repository không phải default repository. Trước khi xóa default repository, chuyển default sang repository khác hoặc đặt `repositories.default_repository` về chuỗi rỗng để bỏ cấu hình.

```http
DELETE _snapshot/s3_archive
```

Không xóa object hoặc file trực tiếp trong storage backend. Chỉ chạy các lệnh dọn dẹp trên repository và index lab do bạn tạo.


