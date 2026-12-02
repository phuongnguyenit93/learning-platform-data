# Bảo vệ repository, quyền truy cập và xử lý snapshot thất bại

Snapshot là bản sao lưu được Elasticsearch tạo từ một cluster đang chạy và lưu vào một **snapshot repository** nằm ngoài cluster. Repository thường chứa dữ liệu nghiệp vụ, metadata index, cluster state và có thể cả feature state của Security, Kibana, Fleet hoặc các thành phần khác. Vì vậy, bảo vệ repository là bảo vệ cả tính sẵn sàng lẫn tính bí mật và toàn vẹn của hệ thống.

Một repository an toàn cần có quyền truy cập tối thiểu, credential được lưu đúng chỗ, đường truyền được bảo vệ, chính sách lưu trữ phù hợp và quy tắc chỉ một cluster được ghi. Khi snapshot thất bại, cần xác định lỗi xảy ra ở repository, node, shard, quyền truy cập hay chính sách SLM trước khi thử lại. Bài học này trình bày cách đăng ký và bảo vệ repository, phân quyền snapshot, theo dõi lỗi, khôi phục dữ liệu và kiểm chứng bản sao lưu.

## 1. Snapshot repository lưu những gì?

Snapshot repository là vùng lưu trữ ngoài cluster, chẳng hạn AWS S3, Google Cloud Storage, Azure Blob Storage hoặc shared filesystem. Elasticsearch quản lý metadata và các blob trong repository theo định dạng riêng. Snapshot không phải một thư mục chứa bản sao file data directory của node.

Khi tạo snapshot, Elasticsearch sao chép các Lucene segment cần thiết. Segment bất biến nên snapshot tiếp theo có thể tái sử dụng những segment đã có và chỉ ghi phần dữ liệu mới. Cơ chế này giúp snapshot có tính incremental và giảm dung lượng truyền/lưu trữ. Mỗi snapshot vẫn có thể được xem như một đơn vị logic độc lập. Khi xóa một snapshot qua API, Elasticsearch chỉ loại bỏ dữ liệu không còn được snapshot khác tham chiếu.

Snapshot có thể bao gồm cluster state, regular indices, data streams và feature states nếu cấu hình yêu cầu. Chỉ index đang mở mới được đưa vào snapshot; index đã đóng sẽ bị bỏ qua. Feature state chứa dữ liệu hệ thống phục vụ tính năng, ví dụ cấu hình Security, Kibana hoặc Fleet. Đây là lý do repository có thể chứa thông tin nhạy cảm ngay cả khi dữ liệu ứng dụng đã được mã hóa ở tầng khác.

Snapshot không thay thế việc sao lưu cấu hình node. Các file như `elasticsearch.yml`, `elasticsearch.keystore`, TLS private key, file cấu hình realm và các file trong `$ES_PATH_CONF` cần được bảo vệ và sao lưu riêng theo từng node. Những file này có thể chứa credential hoặc private key nên bản sao phải được mã hóa và giới hạn quyền truy cập.

```mermaid
flowchart TD
    C[Elasticsearch cluster] --> S[Snapshot operation]
    S --> M[Snapshot metadata]
    S --> L[Lucene segments]
    S --> F[Feature states nếu được chọn]
    M --> R[Snapshot repository ngoài cluster]
    L --> R
    F --> R
    N[Node config, keystore, TLS keys] --> B[Backup cấu hình riêng]
```

Chỉ snapshot qua API hoặc SLM mới là phương pháp backup và restore được Elasticsearch hỗ trợ. Sao chép trực tiếp data directory của node, kể cả khi đã tắt node hoặc dùng filesystem snapshot, không tạo ra một bản backup cluster nhất quán và không phải phương pháp phục hồi được hỗ trợ.

## 2. Xác định phạm vi và mức độ nhạy cảm của repository

Trước khi tạo repository, cần xác định dữ liệu nào được bảo vệ, ai có quyền đọc/ghi và repository sẽ được dùng cho cluster nào.

| Loại dữ liệu | Ví dụ | Yêu cầu bảo vệ |
|---|---|---|
| Dữ liệu nghiệp vụ | Customer, order, payment, event, log | Giới hạn truy cập theo nhóm vận hành và ứng dụng; mã hóa khi truyền và lưu |
| Cluster state | Persistent settings, index templates, ingest pipelines, ILM policies, stored scripts | Chỉ cho phép người có trách nhiệm backup/restore quản lý |
| Security feature state | System indices chứa user, role, API key metadata và cấu hình Security | Repository riêng hoặc chính sách truy cập chặt; bảo vệ cả tính toàn vẹn |
| Kibana/Fleet/feature state | Saved objects, Fleet settings, integrations, alerting configuration | Bảo vệ theo mức nhạy cảm của cấu hình và dữ liệu tích hợp |
| Cấu hình node ngoài snapshot | Keystore, certificate, private key, realm files | Backup riêng, mã hóa và kiểm soát quyền ở cấp hệ điều hành/secret manager |

Đặc biệt, snapshot chứa Security feature state có thể chứa tên người dùng, password hash và dữ liệu nhạy cảm khác. Password hash không tự động cho phép đăng nhập, nhưng người có khả năng sửa repository có thể thay đổi snapshot để cài đặt cấu hình truy cập trái phép. Vì vậy, quyền ghi vào repository cũng nhạy cảm như quyền quản trị Security.

Một mô hình hữu ích là tách repository dữ liệu thông thường và repository cluster-state/security. Policy cho cluster state có thể chạy ít thường xuyên hơn, có retention riêng và chỉ một nhóm quản trị được phép đọc hoặc ghi. Khi cần khôi phục, người vận hành có thể khôi phục đúng feature state thay vì phục hồi toàn bộ cluster.

## 3. Nguyên tắc bảo vệ repository

### 3.1. Chỉ một cluster được ghi vào một repository

Nếu nhiều cluster cần đọc cùng repository, chỉ một cluster được đăng ký repository với quyền ghi. Những cluster còn lại phải đăng ký với `readonly: true`. Hai cluster cùng ghi vào một repository có thể làm hỏng metadata hoặc nội dung repository.

Ví dụ, cluster production tạo snapshot và cluster DR chỉ đọc để kiểm tra hoặc restore:

```http
PUT _snapshot/company_backup
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backup",
    "base_path": "production/search",
    "readonly": true
  }
}
```

Đoạn trên dành cho cluster DR. Trên cluster production là writer, đăng ký cùng bucket/prefix với `readonly` bỏ qua hoặc đặt `false`. Tên bucket và `base_path` chỉ là ví dụ. Hãy bảo đảm hai cluster dùng đúng cùng một repository identity và chỉ một bên có quyền ghi.

`readonly: true` là cơ chế bảo vệ ở phía Elasticsearch. Nên bổ sung IAM hoặc bucket policy để credential của cluster DR chỉ có quyền đọc object. Khi đó một lỗi cấu hình ở Elasticsearch cũng khó biến cluster DR thành writer.

### 3.2. Không sửa nội dung repository bằng công cụ bên ngoài

Không tự xóa, đổi tên, di chuyển hoặc ghi đè file/blob trong repository bằng shell, SDK lưu trữ, giao diện bucket hay công cụ đồng bộ file. Không chạy lifecycle rule hoặc tác vụ dọn rác của nhà cung cấp theo cách xóa object mà Elasticsearch còn tham chiếu.

Chỉ dùng Snapshot API, SLM hoặc chức năng quản lý snapshot được hỗ trợ để tạo và xóa snapshot. Nếu cần xóa toàn bộ repository, trước tiên unregister repository khỏi cluster và xác nhận không còn cluster nào sử dụng nó; sau đó mới thực hiện quy trình xóa storage theo kiểm soát thay đổi.

### 3.3. Bảo vệ tính bí mật, toàn vẹn và sẵn sàng

- **Bí mật:** mã hóa dữ liệu khi truyền bằng TLS và khi lưu bằng encryption at rest của storage; giới hạn quyền đọc object.
- **Toàn vẹn:** giới hạn quyền ghi/xóa, bật versioning hoặc cơ chế immutability phù hợp với nhà cung cấp, giám sát thay đổi policy và credential.
- **Sẵn sàng:** dùng storage có độ bền và tính nhất quán phù hợp, có capacity đủ, network ổn định và kế hoạch phục hồi khi storage/region gặp sự cố.
- **Tách biệt:** lưu backup ở account, project hoặc security boundary khác với cluster production khi mô hình vận hành cho phép.
- **Khả năng kiểm chứng:** ghi log thao tác, kiểm tra repository, chạy snapshot thử và restore định kỳ.

Nếu bật Object Lock/WORM hoặc retention lock ở tầng storage, phải thiết kế thời gian lưu và SLM retention tương thích. SLM có thể yêu cầu xóa snapshot nhưng storage không cho phép xóa object trước khi lock hết hạn. Đây là xung đột vận hành cần thử trước, không nên bật immutable policy mà chưa xác minh quy trình xóa và phục hồi.

## 4. Credential và secure settings

Không ghi access key, secret key, session token, service account private key hoặc password vào request đăng ký repository, file YAML của ứng dụng, Git hay tài liệu hướng dẫn. Repository settings có thể được đọc qua API; chỉ các thiết lập không nhạy cảm mới nên nằm trong request body.

Với self-managed Elasticsearch, credential của repository plugin được lưu trong Elasticsearch keystore trên từng node. Với AWS S3, ví dụ thêm access key và secret key:

```shell
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key
```

Session token có thể được thêm khi dùng temporary credentials:

```shell
bin/elasticsearch-keystore add s3.client.default.session_token
```

Trong production, ưu tiên IAM instance profile, container role hoặc workload identity khi môi trường hỗ trợ. Cách này giảm việc phân phối static key và hỗ trợ xoay vòng credential tự động. Nếu bắt buộc dùng key tĩnh, tạo identity riêng cho snapshot, chỉ cấp quyền trên bucket/prefix cần thiết và lên lịch rotation.

Các secure settings của repository plugin cần có trên mọi node có thể tham gia snapshot hoặc restore. Với S3, credential settings là reloadable; sau khi cập nhật keystore trên từng node, có thể dùng Nodes reload secure settings API để áp dụng cho các thao tác snapshot tiếp theo. API yêu cầu mật khẩu keystore nếu keystore được bảo vệ:

```http
POST _nodes/reload_secure_settings
{
  "secure_settings_password": "<keystore-password>"
}
```

Không đưa mật khẩu thực vào log hoặc shell history. Các thao tác đang chạy có thể tiếp tục dùng giá trị cũ; chỉ các snapshot operation bắt đầu sau khi reload hoàn tất mới dùng credential mới.

Với GCS, Azure hoặc plugin repository khác, cách lưu credential phụ thuộc plugin và loại deployment. Luôn đọc tài liệu repository plugin đúng phiên bản; áp dụng cùng nguyên tắc là credential phải nằm trong secure setting hoặc identity do môi trường quản lý.

## 5. Đăng ký và kiểm tra repository

### 5.1. Shared filesystem repository

Với repository kiểu `fs`, `path.repo` phải được cấu hình trên tất cả master-eligible và data node liên quan. Đường dẫn phải trỏ đến cùng shared filesystem và có quyền đọc/ghi phù hợp trên từng node. Không dùng local disk riêng của một node làm repository cho cluster phân tán.

Ví dụ cấu hình node:

```yaml
path.repo:
  - /mnt/elasticsearch-backups
```

Sau khi cập nhật setting tĩnh này, cần restart node theo quy trình triển khai. Đăng ký repository:

```http
PUT _snapshot/fs_backup
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups/production",
    "compress": true
  }
}
```

Thư mục `location` phải nằm trong một đường dẫn được cho phép bởi `path.repo`. Kiểm tra mount, UID/GID, quyền directory và khả năng truy cập từ tất cả node có thể thực hiện snapshot/restore.

### 5.2. Object storage repository

Ví dụ đăng ký S3 sau khi credential đã được cung cấp qua keystore hoặc IAM role:

```http
PUT _snapshot/s3_backup
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backup",
    "base_path": "production/elasticsearch",
    "region": "ap-southeast-1",
    "server_side_encryption": true
  }
}
```

Không đưa `access_key` hoặc `secret_key` vào JSON. `server_side_encryption` yêu cầu S3 mã hóa object phía server theo cấu hình repository; nếu tổ chức dùng KMS hoặc customer-managed key, cần cấu hình key policy và quyền IAM tương ứng theo tài liệu AWS/Elastic.

### 5.3. Verify và repository analysis

Khi đăng ký repository, Elasticsearch tự động xác minh repository trên các master và data node. Có thể chạy lại kiểm tra sau khi thay credential, network, storage policy hoặc sau khi khôi phục dịch vụ:

```http
POST _snapshot/s3_backup/_verify
```

Response thành công liệt kê các node đã tham gia verify. Nếu thất bại, kiểm tra node nào không truy cập được repository và đối chiếu log của node đó.

Với storage tương thích S3 hoặc filesystem do bên thứ ba cung cấp, Repository Analysis API có thể kiểm tra sâu hơn các đặc tính ghi, đọc, liệt kê và đồng thời. Nếu analysis không hoàn tất hoặc cho thấy hiệu năng/tính nhất quán không phù hợp, không nên dùng storage đó làm repository production cho đến khi nhà cung cấp khắc phục.

Không bỏ qua verify trong môi trường production chỉ để đăng ký repository thành công. `verify=false` chỉ phù hợp cho tình huống có lý do cụ thể và có bước xác minh thay thế trước khi sử dụng.

## 6. Quyền truy cập snapshot và repository

Phân quyền nên tách người quản lý repository, người tạo snapshot, người theo dõi và người restore. Không cấp `superuser` cho job backup chỉ để tránh lỗi permission.

Một số cluster privilege quan trọng:

| Privilege | Phạm vi |
|---|---|
| `create_snapshot` | Tạo snapshot trong repository đã đăng ký; cũng có thể liệt kê và xem chi tiết repository/snapshot |
| `monitor_snapshot` | Chỉ đọc danh sách và chi tiết repository/snapshot |
| `manage_slm` | Tạo, sửa, chạy và dừng SLM policy |
| `read_slm` | Đọc SLM policy, trạng thái và lịch sử liên quan |
| `cluster:admin/snapshot/*` | Các thao tác snapshot rộng hơn như tạo và xóa snapshot; có thể tác động đến index mà user không có quyền truy cập trực tiếp |
| `cluster:admin/repository/*` | Quản lý đăng ký repository |
| `monitor` | Các thao tác giám sát cluster cần thiết cho một số workflow và Kibana UI |
| `manage` | Quyền quản trị cluster rộng, bao gồm thao tác snapshot và cập nhật cluster settings; không nên cấp mặc định cho tài khoản backup |

Các thao tác cụ thể và privilege cần thiết có thể thay đổi theo phiên bản/API. Đối chiếu Security privileges và Snapshot API reference đúng phiên bản trước khi cấp quyền. Kibana Snapshot and Restore UI còn yêu cầu một số cluster/index privileges bổ sung, ví dụ quyền monitor trên các index liên quan và quyền đọc SLM history.

Ví dụ role dành cho người quản lý SLM policy và snapshot trong môi trường cần quản lý đầy đủ các thao tác snapshot:

```http
POST _security/role/snapshot-operator
{
  "cluster": [
    "manage_slm",
    "cluster:admin/snapshot/*",
    "cluster:admin/repository/*"
  ],
  "indices": [
    {
      "names": [ ".slm-history-*" ],
      "privileges": [ "all" ]
    }
  ]
}
```

Đây là role quản trị snapshot, không phải role read-only. Với người chỉ xem trạng thái, ưu tiên `monitor_snapshot`, `read_slm` và quyền đọc SLM history phù hợp. Với job tạo snapshot, cấp privilege tạo snapshot và quyền đọc metadata cần thiết; không tự động cấp quyền xóa repository hoặc thay đổi retention nếu job không cần.

Ví dụ role chỉ đọc thông tin repository, snapshot và SLM history:

```http
POST _security/role/snapshot-auditor
{
  "cluster": [ "monitor_snapshot", "read_slm" ],
  "indices": [
    {
      "names": [ ".slm-history-*" ],
      "privileges": [ "read" ]
    }
  ]
}
```

Role này phục vụ kiểm tra và báo cáo. Nếu cần thao tác trên Kibana Snapshot and Restore UI, đối chiếu thêm các privilege mà UI yêu cầu ở đúng phiên bản; quyền API tối thiểu và quyền dùng UI không phải lúc nào cũng giống nhau.

### 6.1. Snapshot privilege không thay thế quyền trên storage

Elasticsearch role chỉ kiểm soát thao tác thông qua API. Node vẫn cần quyền ở tầng lưu trữ: IAM policy, bucket policy, filesystem ACL, network access và KMS key policy. Ngược lại, một IAM role có quyền đọc/ghi bucket không có nghĩa user Elasticsearch được phép gọi Snapshot API.

Hãy kiểm tra cả hai lớp:

- User hoặc API key trong Elasticsearch có được phép tạo, đọc, xóa snapshot hoặc quản lý repository không?
- Identity mà Elasticsearch node sử dụng có quyền đọc/ghi object hoặc filesystem đúng phạm vi không?

Không dùng chung một credential có quyền quản trị bucket cho mọi ứng dụng. Tách identity của snapshot writer, restore reader, storage auditor và người quản lý cloud account khi có thể.

## 7. Tự động hóa bằng Snapshot Lifecycle Management

Snapshot Lifecycle Management (SLM) tự động tạo snapshot theo lịch và xóa snapshot cũ theo retention. SLM là lựa chọn phù hợp cho backup định kỳ vì policy được lưu trong cluster và có thể giám sát bằng API.

Ví dụ policy tạo snapshot hàng ngày, lưu 30 ngày, giữ ít nhất 5 và tối đa 50 snapshot:

```http
PUT _slm/policy/nightly-backup
{
  "schedule": "0 30 1 * * ?",
  "name": "<nightly-snap-{now/d}>",
  "repository": "s3_backup",
  "config": {
    "indices": "*",
    "include_global_state": true
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 5,
    "max_count": 50
  }
}
```

Đây là ví dụ cho toàn bộ index và cluster state. Trong production, chọn phạm vi theo RPO, dữ liệu, feature state và yêu cầu bảo mật. Nếu snapshot chứa Security feature state, hãy cân nhắc repository riêng có quyền truy cập chặt hơn.

SLM retention chạy như một tác vụ cluster-level riêng, không nhất thiết chạy đúng thời điểm tạo snapshot. Thời gian retention dựa trên đồng hồ hệ thống, vì vậy đồng hồ các node phải được đồng bộ. Quy tắc retention của một policy chỉ áp dụng cho snapshot do policy đó tạo; snapshot thủ công hoặc policy khác không tự động bị xóa theo cùng quy tắc.

Kiểm tra trạng thái SLM:

```http
GET _slm/status
GET _slm/stats
GET _slm/policy/nightly-backup
```

Có thể chạy policy ngay để kiểm thử:

```http
POST _slm/policy/nightly-backup/_execute
```

Một lần execute thành công chỉ chứng minh SLM đã khởi chạy snapshot process; cần kiểm tra snapshot hoàn tất và không có shard thất bại.

## 8. Theo dõi snapshot và nhận diện thất bại

### 8.1. Theo dõi snapshot đang chạy

Tạo snapshot thủ công:

```http
PUT _snapshot/s3_backup/pre_upgrade_2026_11_29?wait_for_completion=false
{
  "indices": "*",
  "include_global_state": true
}
```

Theo dõi snapshot đang chạy:

```http
GET _snapshot/s3_backup/_current
GET _snapshot/_status
```

Xem danh sách snapshot và chi tiết một snapshot:

```http
GET _snapshot/s3_backup/*?verbose=false
GET _snapshot/s3_backup/pre_upgrade_2026_11_29
```

Trong response, kiểm tra `state`, `start_time`, `end_time`, `duration_in_millis`, số shard `total`, `successful`, `failed` và mảng `failures`. Một snapshot ở trạng thái `PARTIAL` hoặc có `failed > 0` không phải bản backup đầy đủ cho tất cả shard được yêu cầu.

### 8.2. Theo dõi lịch sử SLM

```http
GET _slm/stats
GET _slm/policy/nightly-backup
GET .slm-history-*/_search
```

SLM stats cho biết số lần policy chạy, snapshot thành công/thất bại và tình trạng retention. Policy history giúp xác định lần chạy gần nhất, lần thành công gần nhất và thông tin lỗi. Không chỉ dựa vào việc lịch SLM còn tồn tại; phải xác minh snapshot mới nhất thực sự hoàn tất.

### 8.3. Phân biệt các loại lỗi

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra đầu tiên |
|---|---|---|
| `repository_missing_exception` | Repository chưa đăng ký trên cluster hoặc tên sai | `GET _snapshot` và kiểm tra tên repository |
| `repository_verification_exception` | Node không truy cập được storage hoặc không ghi/đọc được | `_verify`, node logs, mount, IAM, DNS và network |
| `access_denied` / HTTP 403 từ storage | IAM, bucket policy, filesystem ACL hoặc KMS policy thiếu quyền | Xác minh identity thực tế của node và quyền theo bucket/prefix |
| Credential expired/invalid | Access key, token hoặc service account credential hết hạn/sai | Kiểm tra secure settings, identity provider và thời điểm rotation |
| Timeout, socket hoặc DNS error | Network, endpoint, proxy, TLS hoặc DNS không ổn định | Kiểm tra kết nối từ từng node và storage endpoint |
| `snapshot_in_progress_exception` | Quá nhiều thao tác snapshot/restore đồng thời hoặc trùng tên | Kiểm tra `_current`, tên snapshot và concurrency limit |
| Shard failure trong `failures` | Shard unavailable, index block, node rời cluster hoặc lỗi đọc shard | Kiểm tra cluster health, shard allocation, index block và node logs |
| `not all shards available` hoặc snapshot partial | Một số shard không thể snapshot tại thời điểm chạy | Xác định shard/index thất bại và chạy lại sau khi phục hồi |
| Storage quota/capacity error | Hết dung lượng, quota, multipart upload hoặc object limit | Kiểm tra capacity, quota và storage provider metrics |
| Repository analysis không đạt | Storage không đáp ứng semantics hoặc consistency mà Elasticsearch yêu cầu | Chạy Repository Analysis API và làm việc với nhà cung cấp |

## 9. Xử lý snapshot thất bại theo trình tự

Khi snapshot không hoàn tất, giữ nguyên repository và thu thập bằng chứng trước khi thay đổi.

1. **Ghi lại snapshot và policy.** Lưu tên repository, snapshot, SLM policy, thời gian bắt đầu, response lỗi và cluster version.
2. **Xác định phạm vi.** Kiểm tra snapshot thất bại toàn bộ hay chỉ một số shard; đọc `state`, `failures`, `shards.failed` và tên index/shard liên quan.
3. **Kiểm tra repository.** Chạy `_verify`, xem repository settings không chứa credential, kiểm tra bucket/prefix, endpoint, quota, network, TLS và quyền storage.
4. **Kiểm tra node và shard.** Xem cluster health, `_cat/shards`, allocation explain, node logs, disk watermark, index block và node rời cluster.
5. **Kiểm tra SLM.** Xem `_slm/stats`, policy history, thời gian đồng hồ, retention và snapshot đang chạy.
6. **Khắc phục nguyên nhân.** Sửa IAM/ACL, credential, network, dung lượng, filesystem mount, shard allocation hoặc điều kiện index bị block.
7. **Verify lại repository.** Sau khi sửa, chạy `_snapshot/<repo>/_verify`. Với storage không chuẩn, chạy Repository Analysis API trước khi tiếp tục.
8. **Tạo snapshot mới với tên duy nhất.** Không ghi đè tên snapshot cũ. Theo dõi đến trạng thái cuối cùng và xác nhận `failed: 0` nếu yêu cầu backup đầy đủ.
9. **Kiểm tra SLM history và cảnh báo.** Đảm bảo lần chạy mới được ghi nhận thành công và retention không xóa nhầm bản backup cần giữ.

Không xóa object trong bucket, sửa file metadata hoặc unregister/reregister repository liên tục để “thử cho hết lỗi”. Những thao tác đó có thể làm mất dấu nguyên nhân hoặc khiến repository không thể đọc được. Nếu nghi ngờ repository đã bị can thiệp hoặc hỏng, dừng mọi writer, bảo toàn storage và log, sau đó làm theo quy trình phục hồi repository được hỗ trợ.

## 10. Khôi phục dữ liệu an toàn

Restore là thao tác có thể ghi đè dữ liệu hiện có. Trước khi chạy, xác định cluster đích, phiên bản tương thích, index cần phục hồi, capacity và người phê duyệt nghiệp vụ.

### 10.1. Kiểm tra snapshot và tương thích

```http
GET _snapshot/s3_backup/pre_upgrade_2026_11_29
```

Kiểm tra index/data stream, shard thành công, feature states và phiên bản. Snapshot và cluster đích phải tương thích. Cluster đích cần repository đã đăng ký và truy cập được. Nếu cluster nguồn vẫn ghi vào repository, cluster đích phải đăng ký repository read-only.

### 10.2. Restore index với tên khác để kiểm chứng

Khi chưa muốn ghi đè index production, đổi tên index được restore:

```http
POST _snapshot/s3_backup/pre_upgrade_2026_11_29/_restore
{
  "indices": "orders-2026.11",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restore-check-$1"
}
```

Sau khi restore, kiểm tra index, document count, mapping, settings, alias và một số truy vấn nghiệp vụ. Nếu là data stream, xác minh backing indices và index template tương ứng. Không thể restore đè một index đang mở có cùng tên; cần đóng/xóa index cũ hoặc dùng rename. Chỉ thực hiện xóa sau khi đã xác nhận phạm vi và có phương án quay lui.

### 10.3. Cẩn trọng với Security feature state

Snapshot có thể chứa feature state `security`. Từ Elasticsearch 8.0, system indices và system data streams chỉ được khôi phục thông qua feature state tương ứng. Khôi phục feature state `security` sẽ ghi đè system indices dùng cho authentication. Trước khi thực hiện, bảo đảm có cách đăng nhập quản trị dự phòng. Với self-managed hoặc ECK, có thể cần tạo temporary file-realm user với quyền phù hợp theo hướng dẫn file-based access recovery. Với Elastic Cloud Hosted/ECE, xác minh quyền truy cập API Console hoặc cơ chế quản trị dự phòng được dịch vụ hỗ trợ.

Ví dụ khôi phục riêng feature state `security`:

```http
POST _snapshot/s3_backup/pre_upgrade_2026_11_29/_restore
{
  "feature_states": [ "security" ],
  "include_global_state": false,
  "indices": "-*"
}
```

Không chạy ví dụ này nếu chưa xác định chính xác hậu quả. Feature state có thể bao gồm user, role, API key metadata và cấu hình Security cũ; sau restore, quyền truy cập và danh tính hiện tại có thể thay đổi. Phục hồi toàn bộ cluster state và feature states chỉ nên dùng cho kịch bản thảm họa đã được diễn tập.

## 11. Repository cleanup và retention

Elasticsearch có thể giữ lại blob không còn được snapshot nào tham chiếu sau các lần tạo snapshot thất bại hoặc xóa snapshot. Có thể dùng Cleanup Repository API sau khi đã xác nhận repository hoạt động bình thường:

```http
POST _snapshot/s3_backup/_cleanup
```

Cleanup yêu cầu Elasticsearch kiểm kê nội dung repository và xóa blob không còn được tham chiếu. Đây là thao tác quản lý storage được hỗ trợ; không thay bằng script tự xóa object.

Để xóa snapshot, dùng API:

```http
DELETE _snapshot/s3_backup/old_snapshot_2026_10_01
```

Xóa snapshot đang chạy sẽ hủy thao tác snapshot đó. Snapshot khác vẫn giữ những blob mà chúng còn tham chiếu. Với SLM, đặt `expire_after`, `min_count` và `max_count` theo RPO, chi phí storage và yêu cầu lưu trữ pháp lý. Theo dõi dung lượng bucket và số snapshot để phát hiện retention không chạy hoặc không thể xóa do storage lock.

Không unregister repository chỉ để xóa một snapshot. Không xóa trực tiếp object trong repository khi cluster vẫn đăng ký repository đó. Khi cần hủy toàn bộ repository, unregister trên tất cả cluster đang sử dụng và làm theo quy trình hủy storage có kiểm soát.

## 12. Diễn tập backup và restore

Một snapshot thành công chưa chứng minh rằng tổ chức có thể phục hồi trong thời gian yêu cầu. Cần diễn tập restore định kỳ trên cluster cô lập hoặc môi trường staging.

Kịch bản diễn tập nên bao gồm:

1. Tạo snapshot bằng SLM hoặc API, xác nhận `state: SUCCESS`, `shards.failed: 0` và metadata đúng phạm vi.
2. Đăng ký repository trên cluster đích ở chế độ read-only nếu cluster nguồn vẫn có quyền ghi.
3. Restore một index mẫu với prefix khác để tránh xung đột.
4. Kiểm tra document count, mapping, settings, alias, data stream, template và truy vấn nghiệp vụ.
5. Thử phục hồi feature state cần thiết trong môi trường cô lập, kiểm tra quyền quản trị và xác nhận không bị khóa truy cập.
6. Đo thời gian từ lúc bắt đầu restore đến lúc dữ liệu sẵn sàng phục vụ; so sánh với RTO.
7. Xác nhận điểm dữ liệu mới nhất trong snapshot so với thời điểm sự cố; so sánh với RPO.
8. Ghi lại lỗi, thời gian, người thực hiện và hành động cần cải thiện.

### 12.1. RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất, thường quyết định tần suất snapshot và khả năng replay dữ liệu từ nguồn khác.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ, phụ thuộc dung lượng snapshot, băng thông storage/network, số shard, số node và quy trình kiểm chứng.

Ví dụ, nếu RPO mục tiêu là 1 giờ, snapshot mỗi ngày không đáp ứng mục tiêu đó. Nếu RTO là 2 giờ, phải đo restore thực tế với dung lượng và topology gần production; không thể suy ra RTO chỉ từ tốc độ upload snapshot.

## 13. Checklist bảo vệ repository

**Repository và storage**

- [ ] Repository nằm ngoài cluster và được đăng ký bằng API được hỗ trợ.
- [ ] Chỉ một cluster có quyền ghi; các cluster còn lại dùng `readonly: true`.
- [ ] Repository verify thành công trên các node liên quan.
- [ ] Storage có consistency, durability, capacity và network phù hợp.
- [ ] Không có tác vụ bên ngoài sửa/xóa blob trong repository.
- [ ] Encryption at rest, TLS và storage access policy được cấu hình.
- [ ] Retention/immutability tương thích với quy trình xóa snapshot.

**Credential và quyền**

- [ ] Credential nằm trong secure settings hoặc workload identity.
- [ ] Không ghi secret vào repository JSON, Git, log hoặc tài liệu.
- [ ] Storage identity có quyền tối thiểu trên bucket/prefix.
- [ ] Elasticsearch user/API key có đúng cluster/index privileges.
- [ ] Quyền đọc/ghi Security feature state được giới hạn và audit.
- [ ] Credential có lịch rotation và có kiểm tra sau rotation.

**Snapshot và phục hồi**

- [ ] SLM policy có schedule và retention phù hợp RPO.
- [ ] Có cảnh báo khi policy thất bại hoặc snapshot có shard failed.
- [ ] Snapshot mới nhất có trạng thái thành công và đúng phạm vi.
- [ ] Node configuration, keystore và TLS private key được backup riêng.
- [ ] Có restore drill định kỳ và kết quả đo RTO/RPO.
- [ ] Có tài khoản quản trị dự phòng trước khi restore Security feature state.

## 14. Kết luận

Snapshot repository chứa dữ liệu và có thể chứa cả cấu hình bảo mật của Elastic Stack, nên phải được bảo vệ như một tài sản production. Giới hạn quyền đọc/ghi, chỉ cho một cluster ghi, lưu credential trong secure settings, mã hóa storage và không can thiệp trực tiếp vào blob là những nguyên tắc cốt lõi.

Khi snapshot thất bại, hãy kiểm tra trạng thái, shard failures, repository verification, quyền storage, node logs và SLM history trước khi retry. Khi restore, xác minh tương thích, phạm vi dữ liệu, quyền quản trị và khả năng truy cập sau khi khôi phục. Backup chỉ thực sự đáng tin khi restore đã được diễn tập và đáp ứng RPO/RTO.

## Tài liệu tham khảo chính thức

- [Snapshot and restore in Elasticsearch](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Create, monitor and delete snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots)
- [Manage snapshot repositories in self-managed deployments](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/self-managed)
- [Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elasticsearch privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges)
- [S3 repository settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/s3-repository-settings)
- [S3 repository for Elasticsearch snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/s3-repository)
