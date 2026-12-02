# Snapshot khác với sao chép thư mục dữ liệu như thế nào?

## 1. Vì sao cần hiểu đúng cách sao lưu Elasticsearch?

Elasticsearch lưu dữ liệu trên đĩa thông qua Lucene segments, transaction log, shard metadata và metadata ở cấp node/cluster. Các file này được cập nhật liên tục khi document được index, update, delete, refresh, flush, merge hoặc shard được di chuyển.

Vì vậy, sao chép thư mục dữ liệu bằng lệnh copy thông thường không tương đương với việc tạo một bản backup hợp lệ. Nếu sao chép khi node đang chạy, file có thể thay đổi trong lúc copy; các shard và metadata có thể không thuộc cùng một trạng thái nhất quán. Một bản sao có vẻ đầy đủ về mặt file vẫn có thể không khởi động hoặc không phục hồi được.

Elasticsearch cung cấp **Snapshot and Restore API** để tạo bản sao lưu nhất quán theo cơ chế mà engine hiểu. Snapshot có thể được tạo khi cluster vẫn phục vụ indexing và search, lưu vào repository độc lập, dùng cơ chế incremental để tái sử dụng dữ liệu đã snapshot và phục hồi index hoặc cluster theo nhu cầu.

Bài này giải thích sự khác biệt giữa snapshot và sao chép thư mục dữ liệu, cách snapshot hoạt động, cách chuẩn bị repository, tạo và kiểm tra snapshot, restore an toàn và xây dựng quy trình backup/disaster recovery.

Bài thuộc chương **Sao lưu và khôi phục** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao không nên copy trực tiếp `path.data` khi Elasticsearch đang chạy.
2. Phân biệt snapshot repository với thư mục dữ liệu của node.
3. Hiểu snapshot incremental, shard-level và Lucene segments.
4. Chọn filesystem hoặc repository lưu trữ từ xa phù hợp.
5. Đăng ký, xác minh và kiểm tra snapshot repository.
6. Tạo snapshot bằng Snapshot API và kiểm tra trạng thái từng shard.
7. Hiểu phạm vi dữ liệu, cluster state và feature states được backup.
8. Restore index hoặc cluster có kiểm soát.
9. Tránh xung đột tên index, ghi đè global state và restore sai version.
10. Lập lịch, retention, kiểm thử restore và diễn tập disaster recovery.

## 2. Snapshot và copy thư mục dữ liệu là hai cơ chế khác nhau

Snapshot là bản backup được Elasticsearch tạo thông qua Snapshot API và ghi vào một **snapshot repository**. Repository là nơi lưu trữ chuyên dụng, có thể là shared filesystem hoặc dịch vụ object storage được Elasticsearch hỗ trợ.

Thư mục dữ liệu (`path.data`) là nơi node Elasticsearch vận hành. Nó chứa shard data, Lucene index files, translog, node metadata và những file nội bộ khác. Đây là vùng dữ liệu sống của node, không phải thư mục backup để ứng dụng tự copy.

| Tiêu chí | Snapshot and Restore | Copy thư mục `path.data` |
|---|---|---|
| Cách tạo | Snapshot API quản lý | Sao chép file bằng OS/tool lưu trữ |
| Nhất quán | Elasticsearch phối hợp snapshot ở cấp shard | Copy khi node chạy có thể lấy file ở các thời điểm khác nhau |
| Khi cluster đang chạy | Được hỗ trợ | Copy trực tiếp data path không phải quy trình backup được hỗ trợ |
| Incremental | Tái sử dụng segment/blob đã có trong repository | Phụ thuộc công cụ copy; không hiểu metadata snapshot của Elasticsearch |
| Lưu trữ | Repository độc lập với `path.data` | Thường sao chép đúng thư mục node |
| Restore | Restore API vào cluster tương thích | Không có API để import một thư mục copy tùy ý |
| Di chuyển giữa cluster | Có thể restore index/metadata theo điều kiện version và feature | Phụ thuộc node metadata, cấu hình và tính tương thích của toàn bộ data path |
| Retention | Xóa snapshot bằng API, Elasticsearch quản lý file dùng chung | Tự quản lý vòng đời file và nguy cơ xóa nhầm |
| Kiểm tra | Snapshot status, repository verify và restore drill | Khó chứng minh bản copy có thể phục hồi |

**Kết luận vận hành:** Dùng Snapshot and Restore API làm cơ chế backup Elasticsearch. Không xem lệnh copy thư mục `path.data` đang hoạt động là một bản snapshot hợp lệ.

## 3. Vì sao copy path.data khi node đang chạy không an toàn?

Một shard không phải một file đơn lẻ. Nó gồm nhiều Lucene segment, commit metadata, translog và cấu trúc nội bộ được engine quản lý.

Trong lúc copy:

- Một segment có thể được tạo hoặc thay thế do indexing/flush.
- Merge có thể tạo segment mới và xóa segment cũ.
- Translog có thể được rotate hoặc truncate.
- Shard có thể relocate sang node khác.
- Node metadata hoặc cluster state có thể thay đổi.
- File được copy ở đầu quá trình và cuối quá trình có thể phản ánh hai trạng thái khác nhau.

Ví dụ, công cụ copy bắt đầu lấy file segment A, sau đó Elasticsearch merge và xóa segment A, rồi công cụ mới lấy commit metadata tham chiếu segment B. Bản copy có thể chứa tập file không tương ứng với một Lucene commit hợp lệ.

### 3.1. Dừng một node rồi copy có giải quyết được không?

Dừng sạch một node có thể loại bỏ rủi ro file đang thay đổi trên node đó, nhưng việc copy một data path rồi đem sang cluster khác vẫn không phải cơ chế backup/restore Elasticsearch được khuyến nghị:

- Data path gắn với node metadata và phiên bản Elasticsearch.
- Cluster nhiều node có nhiều shard copy và metadata liên quan.
- Copy một node không đồng nghĩa backup toàn bộ cluster.
- Restore phụ thuộc cấu hình, node identity, plugin và tương thích phiên bản.
- Quy trình thủ công khó quản lý retention, incremental và kiểm tra tính phục hồi.

Nếu cần bảo vệ volume hoặc toàn máy ảo, phải dùng giải pháp storage-level phù hợp và tuân theo quy trình application-consistent riêng của nền tảng. Không đánh đồng volume snapshot với việc copy file trong `path.data`.

### 3.2. Không thao tác trực tiếp bên trong snapshot repository

Repository có manifest và blob được Elasticsearch quản lý. Nhiều snapshot có thể cùng tham chiếu segment/blob dùng chung. Xóa file bằng OS, đổi tên hoặc chỉnh sửa nội dung repository có thể làm hỏng nhiều snapshot cùng lúc.

Chỉ tạo, đọc, xóa snapshot và quản lý repository qua Elasticsearch API hoặc công cụ được tài liệu hóa. Không dùng `rm`, `del`, `robocopy` hay đồng bộ file thủ công bên trong repository đang được cluster sử dụng.

## 4. Snapshot hoạt động ở cấp shard và Lucene segment

Elasticsearch phân chia index thành primary shard và replica shard. Snapshot lưu dữ liệu shard vào repository cùng metadata cần thiết để phục hồi.

Một snapshot không phải bản sao đầy đủ độc lập của toàn bộ file mỗi lần chạy. Snapshot đầu tiên phải lưu các segment cần thiết. Snapshot sau có thể tái sử dụng segment đã tồn tại trong repository và chỉ upload dữ liệu mới hoặc thay đổi.

```text
Index đang hoạt động
       |
       v
Elasticsearch chọn shard state/commit
       |
       v
Đối chiếu segment với repository
       |
       +---- Segment đã có ------> Tái sử dụng reference
       |
       +---- Segment mới --------> Upload blob
       |
       v
Ghi snapshot metadata/manifest
       |
       v
Snapshot hoàn tất
```

### 4.1. Vì sao snapshot incremental tiết kiệm dung lượng?

Lucene segments có tính bất biến sau khi được tạo. Khi document mới được index, Elasticsearch thường tạo segment mới; merge có thể tạo segment thay thế. Repository có thể dùng lại segment không đổi từ snapshot trước.

Ví dụ:

| Lần snapshot | Segment cần lưu | Kết quả |
|---|---|---|
| `daily-001` | A, B, C | Upload A, B, C |
| `daily-002` | A, B, D | Tái sử dụng A, B; upload D |
| `daily-003` | B, D, E | Tái sử dụng B, D; upload E |

Đây là mô hình minh họa. Snapshot không có nghĩa là chỉ upload các document mới. Segment merge hoặc thay đổi mapping/data có thể làm nhiều segment mới được tạo và cần upload lại.

### 4.2. Xóa snapshot không đồng nghĩa xóa toàn bộ segment của snapshot đó

Một segment có thể được nhiều snapshot tham chiếu. Khi xóa một snapshot bằng API, Elasticsearch chỉ dọn các blob không còn được snapshot khác tham chiếu. Do đó:

- Dung lượng được giải phóng có thể ít hơn kích thước snapshot hiển thị.
- Không được tự xóa blob để tiết kiệm dung lượng.
- Không suy luận rằng snapshot cũ là bản full riêng biệt có thể copy độc lập.

### 4.3. Snapshot có làm dừng indexing không?

Snapshot API được thiết kế để backup cluster đang hoạt động. Indexing và search có thể tiếp tục trong quá trình snapshot. Elasticsearch quản lý shard snapshot và Lucene commit để lưu dữ liệu hợp lệ.

Tuy nhiên, snapshot vẫn tiêu thụ IO, network, CPU và băng thông repository. Snapshot quá nhiều hoặc chạy đồng thời trên cluster bận có thể ảnh hưởng workload. Hãy lên lịch, giới hạn concurrency và theo dõi snapshot duration/resource usage.

### 4.4. Tính nhất quán ở cấp shard và ứng dụng

Snapshot được phối hợp ở cấp shard. Không nên xem snapshot nhiều index là transaction phân tán đồng thời tại một thời điểm duy nhất cho mọi nghiệp vụ liên quan.

Nếu ứng dụng có invariant cần đồng bộ giữa nhiều index, ví dụ đơn hàng và ledger phải phản ánh cùng một business checkpoint, hãy phối hợp backup với application-level quiesce/checkpoint hoặc quy trình replay event. Đảm bảo có thể phục hồi về một trạng thái nghiệp vụ nhất quán.

## 5. Snapshot repository là gì?

Snapshot repository là đích lưu trữ do Elasticsearch quản lý. Repository tách biệt với `path.data`, giúp snapshot tồn tại ngay cả khi node hoặc volume dữ liệu gốc bị hỏng.

Các loại repository phổ biến:

| Repository | Nơi lưu | Khi dùng |
|---|---|---|
| `fs` | Shared filesystem | Lab, on-premises hoặc môi trường có shared storage phù hợp |
| `s3` | Amazon S3 | Object storage trên AWS |
| `azure` | Azure Blob Storage | Hạ tầng Azure |
| `gcs` | Google Cloud Storage | Hạ tầng Google Cloud |
| `hdfs` | Hadoop Distributed File System | Môi trường Hadoop được hỗ trợ |
| `source` | Elasticsearch Serverless source repository | Các use case được nền tảng hỗ trợ |

Một số repository type yêu cầu plugin hoặc cấu hình cloud credentials riêng. Kiểm tra tài liệu và version của cluster trước khi chọn loại repository.

### 5.1. Nguyên tắc chọn repository

- Repository phải nằm ngoài vùng lỗi mà nó cần bảo vệ.
- Dùng storage bền vững và có quyền truy cập được kiểm soát.
- Tách backup khỏi node/volume chứa `path.data`.
- Đánh giá network bandwidth, latency, throughput và chi phí storage.
- Có retention phù hợp với RPO/RTO và yêu cầu pháp lý.
- Có kế hoạch truy cập repository khi cluster chính bị mất hoàn toàn.

Lưu snapshot trên cùng ổ đĩa duy nhất với `path.data` không bảo vệ được trước lỗi ổ đĩa hoặc mất máy chủ. Shared filesystem có thể dùng cho lab hoặc on-premises nếu được mount và cấu hình đúng, nhưng vẫn cần cân nhắc failure domain.

## 6. Đăng ký filesystem repository

Filesystem repository (`fs`) cần một đường dẫn được phép dùng làm repository. Với Elasticsearch self-managed, đường dẫn này phải được khai báo trong `path.repo` trên các node phù hợp và thường cần restart node để nhận cấu hình.

Ví dụ `elasticsearch.yml` trên mọi node:

```yaml
path.repo:
  - /mnt/elasticsearch-backups
```

Thư mục phải được mount tới cùng vị trí trên tất cả node có thể tham gia snapshot/restore và user chạy Elasticsearch phải có quyền đọc/ghi phù hợp.

Sau khi cập nhật cấu hình và restart theo rolling procedure phù hợp, đăng ký repository:

```http
PUT _snapshot/es_fs_backup
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups",
    "compress": true
  }
}
```

### 6.1. Xác minh repository

Gọi Verify Repository API:

```http
POST _snapshot/es_fs_backup/_verify
```

Elasticsearch kiểm tra các node có thể truy cập repository. Nếu verify thất bại, kiểm tra:

- `path.repo` đã khai báo trên các node liên quan chưa.
- Mount path có giống nhau trên mọi node không.
- Filesystem có thật sự là shared filesystem không.
- User Elasticsearch có quyền đọc/ghi không.
- SELinux, container volume mount hoặc network filesystem có chặn truy cập không.

### 6.2. Repository không phải thư mục để tự quản lý file

Không tạo repository bằng cách chỉ `mkdir` một folder rồi copy data vào đó. Elasticsearch cần khởi tạo metadata và cấu trúc repository qua API.

Sau khi repository đã được đăng ký và chứa snapshot, không đổi tên, sửa, di chuyển hoặc xóa file bên trong bằng OS. Nếu cần di chuyển repository, làm theo quy trình migration repository được hỗ trợ và bảo đảm cluster không ghi đồng thời vào hai vị trí không đồng bộ.

### 6.3. Nhiều cluster cùng truy cập repository

Một repository không nên được nhiều cluster cùng lúc ghi snapshot. Hai cluster cùng ghi có thể làm hỏng repository metadata.

Nếu cần một cluster khác đọc snapshot, đăng ký repository ở cluster đó với chế độ read-only:

```http
PUT _snapshot/es_fs_backup_readonly
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups",
    "readonly": true
  }
}
```

Chỉ một cluster sở hữu quyền ghi repository tại một thời điểm. Thiết kế quyền và quy trình failover rõ ràng trước khi chuyển quyền ghi.

## 7. Tạo snapshot bằng Snapshot API

Sau khi repository được đăng ký và verify thành công, có thể tạo snapshot.

Ví dụ backup các index nghiệp vụ:

```http
PUT _snapshot/es_fs_backup/orders-daily-2026.11.29?wait_for_completion=true
{
  "indices": "orders-*,customers-*,products",
  "ignore_unavailable": false,
  "include_global_state": true,
  "metadata": {
    "purpose": "daily-backup",
    "environment": "production",
    "created_by": "backup-runbook"
  }
}
```

Ý nghĩa:

- `indices`: danh sách index hoặc data stream cần backup; có thể dùng wildcard.
- `ignore_unavailable`: quyết định cách xử lý index được chỉ định nhưng không tồn tại/không khả dụng theo API.
- `include_global_state`: có đưa global cluster state vào snapshot hay không.
- `metadata`: thông tin do người vận hành gắn để tìm kiếm và audit.
- `wait_for_completion=true`: chờ snapshot kết thúc rồi mới trả response; nếu bỏ tham số này, request có thể trả sớm khi snapshot bắt đầu.

Với snapshot production lớn, thường để request chạy bất đồng bộ và theo dõi status thay vì giữ một HTTP request mở trong thời gian dài.

### 7.1. Snapshot toàn bộ index và data stream

Để snapshot tất cả index/data stream mà user có quyền và API cho phép:

```http
PUT _snapshot/es_fs_backup/cluster-daily-2026.11.29
{
  "indices": "*",
  "include_global_state": true
}
```

Wildcard có thể bao gồm các index ẩn tùy cách chỉ định và quyền. Với system data, feature states và data stream, hãy kiểm tra rõ phạm vi snapshot và hướng dẫn của phiên bản Elasticsearch. Không cho rằng `indices: "*"` tự động thay thế toàn bộ quy trình backup feature states.

### 7.2. Snapshot chỉ một phần dữ liệu

Có thể chỉ backup index quan trọng hoặc một nhóm dữ liệu:

```http
PUT _snapshot/es_fs_backup/orders-only-2026.11.29
{
  "indices": "orders-*",
  "include_global_state": false
}
```

Snapshot này hữu ích khi cần restore một nhóm index độc lập. Khi restore sang cluster mới, các dependency như index template, ingest pipeline, analyzer synonym, ILM policy và component template có thể cần được triển khai riêng.

### 7.3. Không dùng ignore_unavailable để che lỗi

Nếu index bắt buộc phải có nhưng bị thiếu, đặt `ignore_unavailable: false` để request thể hiện lỗi. Chỉ dùng `true` khi wildcard hoặc danh sách index có thể chứa tên không tồn tại theo thiết kế.

Sau snapshot, kiểm tra danh sách index thực sự được lưu thay vì giả định pattern đã chọn đúng.

## 8. Theo dõi snapshot và xác nhận thành công

Kiểm tra snapshot đã tạo:

```http
GET _snapshot/es_fs_backup/orders-daily-2026.11.29
```

Kiểm tra trạng thái shard:

```http
GET _snapshot/es_fs_backup/orders-daily-2026.11.29/_status
```

Response có thể cung cấp:

- `state`: trạng thái snapshot, ví dụ `SUCCESS`, `PARTIAL` hoặc `FAILED`.
- `shards.total`: tổng shard được snapshot.
- `shards.successful`: shard đã snapshot thành công.
- `shards.failed`: shard thất bại.
- `failures`: chi tiết lỗi nếu có.
- Danh sách index và shard status.

### 8.1. SUCCESS, PARTIAL và FAILED

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `SUCCESS` | Snapshot hoàn thành theo phạm vi yêu cầu | Lưu metadata, kiểm tra index/feature states |
| `PARTIAL` | Có shard hoặc phần dữ liệu không được snapshot đầy đủ | Điều tra failures; không coi là backup hoàn chỉnh |
| `FAILED` | Snapshot thất bại | Sửa repository/cluster/index issue và tạo snapshot mới |

Không chỉ kiểm tra HTTP response của lệnh tạo snapshot. Một snapshot `PARTIAL` vẫn có thể tồn tại trong repository nhưng thiếu shard data. Với backup phục vụ DR, chỉ đánh dấu thành công khi trạng thái và phạm vi dữ liệu đáp ứng tiêu chí của runbook.

### 8.2. Theo dõi snapshot đang chạy

Có thể xem trạng thái snapshot đang thực thi:

```http
GET _snapshot/_status
```

Theo dõi thời gian, shard đang hoàn tất, shard thất bại và tải IO/network. Nếu snapshot kéo dài bất thường, kiểm tra dung lượng repository, network throughput, shard size, node pressure và snapshot concurrency.

### 8.3. Snapshot không thay thế kiểm tra restore

`SUCCESS` xác nhận thao tác snapshot hoàn tất theo engine, nhưng chưa chứng minh quy trình khôi phục của tổ chức hoạt động. Chỉ restore thử mới kiểm tra được quyền truy cập repository, version compatibility, mapping/plugin dependency và khả năng ứng dụng đọc dữ liệu sau phục hồi.

## 9. Snapshot chứa những gì?

Snapshot có thể chứa index data, index metadata và cluster/feature metadata tùy tùy chọn. Cần phân biệt dữ liệu index với global state và cấu hình bên ngoài cluster.

### 9.1. Index data và metadata

Thông thường snapshot của index chứa:

- Lucene data của các shard.
- Mapping và index settings liên quan.
- Alias và metadata index cần thiết để restore.
- Metadata về index/data stream theo snapshot format.

Replica không phải một bản backup riêng. Snapshot lưu dữ liệu shard cần thiết để phục hồi index; khi restore, Elasticsearch có thể tạo replica theo setting và khả năng cluster đích.

### 9.2. Global cluster state

Khi `include_global_state: true`, snapshot có thể chứa global state, bao gồm các cấu hình/metadata cấp cluster được hỗ trợ như persistent cluster settings, index templates, component templates, ingest pipelines, ILM policies và stored scripts.

Không phải mọi cấu hình của một deployment đều nằm trong global state. Đặc biệt, các thiết lập node-local và hạ tầng ngoài Elasticsearch cần được backup riêng.

### 9.3. Feature states và system data

Elasticsearch có các feature state để backup dữ liệu hệ thống của một số tính năng, ví dụ security hoặc Kibana tùy phiên bản và feature được cài đặt. Dùng `feature_states` để chọn phạm vi cần thiết và đọc tài liệu version tương ứng.

Ví dụ chỉ định feature state:

```http
PUT _snapshot/es_fs_backup/platform-features-2026.11.29
{
  "indices": "orders-*",
  "include_global_state": true,
  "feature_states": ["security", "kibana"]
}
```

Tên feature state, điều kiện license và hành vi restore có thể thay đổi theo phiên bản. Không đoán tên feature state; kiểm tra API/docs của cluster. Nếu không muốn backup feature state nào, cấu hình danh sách rỗng theo semantics của API version đang dùng.

### 9.4. Những thứ cần backup riêng

Snapshot không phải bản sao toàn bộ máy chủ hoặc deployment. Lập danh mục backup riêng cho:

- `elasticsearch.yml`, `jvm.options` và cấu hình node-local.
- Keystore, TLS certificates, private keys và credential bên ngoài.
- Plugin binaries và custom plugin.
- Cấu hình load balancer, DNS, firewall, network và storage.
- Source code, deployment manifest, container image và automation scripts.
- Secret/credential của repository và hệ thống xác thực bên ngoài.
- Cấu hình ứng dụng, schema migration và dependency ngoài Elasticsearch.

Không đưa secret thô vào file backup hoặc metadata snapshot. Dùng secret manager và quy trình bảo vệ phù hợp.

## 10. Restore snapshot: quy trình tổng quát

Restore là thao tác ghi dữ liệu vào cluster đích. Trước khi chạy, xác định rõ:

1. Restore vào cluster mới hay cluster đang phục vụ?
2. Cần index nào, data stream nào và feature state nào?
3. Có restore global state không?
4. Tên index có bị trùng không?
5. Cluster đích có version, plugin, analyzer và node capacity phù hợp không?
6. Ứng dụng có thể chấp nhận dữ liệu tại thời điểm snapshot không?

### 10.1. Đăng ký repository ở cluster đích

Cluster đích phải truy cập được cùng repository và đăng ký repository tương ứng. Với cluster DR chỉ đọc snapshot:

```http
PUT _snapshot/es_fs_backup_dr
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups",
    "readonly": true
  }
}
```

Đảm bảo mọi node liên quan có thể truy cập shared filesystem và repository không bị cluster khác ghi đồng thời.

### 10.2. Liệt kê snapshot và kiểm tra nội dung

```http
GET _snapshot/es_fs_backup_dr/_all
```

Kiểm tra snapshot name, trạng thái, thời điểm, index list và version. Chọn đúng snapshot đáp ứng RPO và phạm vi phục hồi.

### 10.3. Restore một index

Ví dụ restore index orders vào tên khác để kiểm tra:

```http
POST _snapshot/es_fs_backup_dr/orders-daily-2026.11.29/_restore
{
  "indices": "orders-000123",
  "include_global_state": false,
  "rename_pattern": "orders-(.*)",
  "rename_replacement": "restore-orders-$1",
  "index_settings": {
    "index.number_of_replicas": 0
  }
}
```

`rename_pattern` và `rename_replacement` giúp restore sang tên khác để kiểm tra hoặc tránh ghi đè index đang tồn tại. Setting override chỉ nên dùng khi hiểu tác động; ví dụ giảm replica cho cluster test nhỏ không có nghĩa phù hợp production.

### 10.4. Index trùng tên

Elasticsearch không restore một index vào tên đang tồn tại. Các lựa chọn:

- Restore với tên mới bằng rename.
- Đóng hoặc xóa index đích sau khi đã xác nhận backup và có kế hoạch rollback.
- Restore vào cluster mới rồi chuyển traffic sau khi kiểm tra.

Không xóa index production chỉ để làm cho restore request chạy được. Trước khi thay thế index, xác định alias, data stream, write traffic, retention và khả năng rollback.

## 11. Restore global state và feature states

Restore index data và restore global state là hai quyết định khác nhau.

### 11.1. Restore index mà không ghi đè global state

Với restore một vài index vào cluster đang có dữ liệu:

```http
POST _snapshot/es_fs_backup_dr/orders-daily-2026.11.29/_restore
{
  "indices": "orders-000123",
  "include_global_state": false
}
```

Đây thường là lựa chọn an toàn hơn khi mục tiêu là phục hồi index cụ thể. Global templates, ILM policies, ingest pipelines và cluster settings hiện tại vẫn được giữ theo trạng thái cluster đích; nếu index phụ thuộc chúng, cần xác minh tương thích.

### 11.2. Restore global state

Khi cần phục hồi cluster metadata cùng snapshot, có thể bật `include_global_state`:

```http
POST _snapshot/es_fs_backup_dr/cluster-daily-2026.11.29/_restore
{
  "indices": "*",
  "include_global_state": true
}
```

Thao tác này có thể khôi phục metadata cấp cluster từ snapshot và ảnh hưởng cấu hình hiện tại. Không dùng trên cluster production đang hoạt động nếu chưa đánh giá xung đột template, persistent settings, ingest pipeline, ILM policy và các đối tượng cùng tên.

Với disaster recovery toàn cluster, thường restore vào cluster đích được chuẩn bị riêng, kiểm tra trước khi chuyển traffic.

### 11.3. Restore feature states

Feature states chứa dữ liệu hệ thống của các tính năng Elasticsearch/Kibana được hỗ trợ. Khi cần khôi phục chúng, chọn đúng feature state theo version và tài liệu chính thức. Không restore feature state một cách mù quáng vào cluster đang có dữ liệu hệ thống mới hơn hoặc khác môi trường.

Đặc biệt, security feature state có thể chứa users, roles, API keys hoặc security metadata tùy version. Restore nhầm có thể làm thay đổi quyền truy cập và gây mất khả năng đăng nhập bằng credential hiện tại. Hãy có tài khoản break-glass và kế hoạch rollback trước khi thao tác.

## 12. Tương thích phiên bản và dependency khi restore

Snapshot gắn với version Elasticsearch tạo ra nó. Quy tắc quan trọng:

- Không restore snapshot từ phiên bản mới hơn vào cluster phiên bản cũ hơn.
- Restore giữa các version phải tuân theo ma trận tương thích của Elastic.
- Với nâng cấp major version, kiểm tra đường nâng cấp và snapshot compatibility trước khi thực hiện.
- Cluster đích cần plugin/custom analyzer tương thích nếu index hoặc pipeline phụ thuộc chúng.
- Cần đủ disk, shard capacity và tier phù hợp để phục hồi.

### 12.1. Vì sao không nên coi snapshot là file portable tùy ý?

Snapshot repository có format và metadata được Elasticsearch quản lý. Không giải nén blob rồi tự ghép thành Lucene index. Dùng Restore API để engine kiểm tra và phục hồi dữ liệu.

### 12.2. Dependency của index

Một index có thể restore thành công nhưng ứng dụng vẫn lỗi nếu thiếu:

- Analyzer hoặc plugin tùy chỉnh.
- Synonym set hoặc file cấu hình ngoài.
- Ingest pipeline được gọi khi tiếp tục ghi.
- Index template, component template và ILM policy.
- Alias, data stream và write target được ứng dụng sử dụng.
- Runtime field, stored script hoặc cấu hình search liên quan.

Lập manifest dependency cùng backup runbook và kiểm tra chúng trong restore drill.

## 13. Kiểm tra sau restore

Restore API có thể trả `accepted` khi thao tác bắt đầu bất đồng bộ. Không coi response đó là bằng chứng dữ liệu đã sẵn sàng.

### 13.1. Theo dõi recovery

```http
GET _cat/recovery/orders-restore-*?v
GET _cluster/health/orders-restore-*?level=shards
GET _cat/shards/orders-restore-*?v
```

Kiểm tra:

- Restore task đã hoàn tất.
- Primary shard đã active.
- Replica có thể còn unassigned nếu cluster test không có đủ node hoặc đã override replica count.
- Không có shard failure hoặc allocation issue chưa xử lý.

### 13.2. Xác minh dữ liệu

So sánh dữ liệu sau restore với tiêu chí của hệ thống:

```http
GET orders-restore-*/_count
GET orders-restore-*/_mapping
GET orders-restore-*/_settings
```

Có thể kiểm tra:

- Số document theo index hoặc tenant.
- Mapping và analyzer.
- Alias và index settings.
- Một số document đại diện theo ID.
- Aggregation hoặc query nghiệp vụ quan trọng.
- Timestamp mới nhất và checkpoint nguồn.

Count có thể khác với số document logic của ứng dụng nếu có soft delete, routing hoặc thay đổi dữ liệu sau thời điểm snapshot. So sánh bằng tiêu chí được định nghĩa trước.

### 13.3. Kiểm tra ứng dụng

Trước khi chuyển traffic:

1. Chạy smoke test search và indexing trên index restore.
2. Kiểm tra alias/write alias trỏ đúng đích.
3. Xác minh ingest pipeline và template.
4. Kiểm tra authentication, authorization và TLS.
5. Đo latency và error rate.
6. Xác nhận consumer/producer có thể tiếp tục từ checkpoint phù hợp.

Chỉ chuyển traffic sau khi dữ liệu và dependency được xác minh.

## 14. Xóa snapshot và retention

Xóa snapshot bằng Snapshot Delete API:

```http
DELETE _snapshot/es_fs_backup/orders-daily-2026.11.01
```

Elasticsearch quản lý blob được chia sẻ giữa các snapshot. Không tự xóa file repository để thực hiện retention.

### 14.1. Snapshot Lifecycle Management (SLM)

SLM giúp lập lịch snapshot và retention policy. Ví dụ policy snapshot mỗi ngày:

```http
PUT _slm/policy/daily-orders-backup
{
  "schedule": "0 30 1 * * ?",
  "name": "<orders-snapshot-{now/d}>",
  "repository": "es_fs_backup",
  "config": {
    "indices": ["orders-*", "customers-*", "products"],
    "include_global_state": true
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 45
  }
}
```

Ý nghĩa:

- `schedule`: lịch chạy theo cron.
- `name`: tên snapshot được tạo theo ngày.
- `repository`: repository đích.
- `config`: phạm vi index và global state.
- `expire_after`: thời gian tối đa giữ snapshot.
- `min_count`: số snapshot tối thiểu giữ lại nếu policy retention áp dụng.
- `max_count`: giới hạn số snapshot cần giữ.

Kiểm tra cú pháp cron, date math và giới hạn retention theo phiên bản cluster. SLM không thay thế kiểm tra snapshot result; cần alert khi snapshot thất bại hoặc retention không chạy.

### 14.2. Kiểm tra SLM

```http
GET _slm/status
GET _slm/policy
GET _slm/stats
```

Để chủ động chạy policy một lần:

```http
POST _slm/policy/daily-orders-backup/_execute
```

Đây là thao tác thực thi snapshot ngay; chỉ gọi khi muốn kiểm thử hoặc chạy thủ công, không dùng trong monitoring định kỳ.

### 14.3. Retention phải phù hợp RPO/RTO

Không đặt retention chỉ theo dung lượng. Xác định:

- Thời gian cần giữ để đáp ứng compliance/audit.
- Số điểm phục hồi cần thiết trước khi lỗi được phát hiện.
- Tốc độ thay đổi dữ liệu và dung lượng snapshot incremental.
- Thời gian cần để điều tra và quyết định rollback.
- Khả năng restore snapshot cũ theo version.

Nếu dữ liệu bị xóa nhầm và lỗi chỉ được phát hiện sau 45 ngày, retention 30 ngày sẽ không đủ để phục hồi.

## 15. Thiết kế backup theo RPO và RTO

Backup cần gắn với mục tiêu phục hồi:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa chấp nhận được, đo bằng thời gian từ điểm dữ liệu cuối cùng có thể phục hồi đến thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để đưa dịch vụ trở lại hoạt động.

Ví dụ:

| Workload | RPO mục tiêu | RTO mục tiêu | Chiến lược gợi ý |
|---|---:|---:|---|
| Catalog sản phẩm | 24 giờ | 4 giờ | Snapshot hằng ngày, test restore định kỳ |
| Đơn hàng | 15 phút | 1 giờ | Snapshot thường xuyên hơn kết hợp event log/CDC |
| Log phân tích | 24 giờ | 8 giờ | Snapshot theo ngày, retention theo yêu cầu phân tích |

Đây là ví dụ mục tiêu, không phải cam kết hiệu năng. RPO/RTO thực tế phụ thuộc kích thước dữ liệu, repository throughput, shard count, node capacity và quy trình chuyển traffic.

### 15.1. Snapshot không tự tạo zero data loss

Snapshot là điểm phục hồi tại một thời điểm. Các thay đổi sau thời điểm snapshot có thể không nằm trong bản backup đó.

Nếu yêu cầu RPO thấp hơn chu kỳ snapshot, kết hợp:

- Event log hoặc message broker có retention.
- Change Data Capture (CDC) từ hệ thống nguồn.
- Replication hoặc cơ chế DR phù hợp.
- Quy trình replay event sau khi restore.

Replica shard chỉ giúp availability khi node/shard copy gặp lỗi. Replica không phải backup độc lập vì thao tác delete hoặc update sai có thể được phản ánh trên cả primary và replica.

### 15.2. Quy tắc 3-2-1 và failure domain

Một thiết kế backup có thể áp dụng nguyên tắc:

- Có nhiều bản dữ liệu ở các vị trí lưu trữ độc lập.
- Dùng ít nhất hai loại failure domain/storage khác nhau khi phù hợp.
- Có một bản ở vị trí khác vùng hoặc khác tài khoản bảo vệ trước sự cố diện rộng.

Snapshot repository nằm cùng máy hoặc cùng ổ đĩa duy nhất với cluster không bảo vệ được trước mất máy/ổ đĩa đó. Cân nhắc object storage, cross-region copy hoặc backup account riêng theo khả năng nền tảng.

### 15.3. Bảo vệ repository

- Giới hạn quyền ghi repository cho cluster backup được chỉ định.
- Dùng IAM/role tối thiểu cho object storage.
- Tách credential khỏi file cấu hình hoặc source code.
- Bật encryption at rest và TLS theo yêu cầu.
- Dùng bucket policy, versioning hoặc object lock khi nền tảng và quy trình hỗ trợ.
- Giám sát dung lượng, request failure, latency và quyền truy cập.
- Kiểm tra khả năng truy cập repository từ môi trường DR.

Không bật immutability/object lock mà chưa hiểu tương tác với snapshot deletion và retention. Cấu hình retention phải tương thích với chính sách bảo vệ object của storage.

## 16. Snapshot Lifecycle Management và lịch backup

Một policy SLM cần được kiểm tra như một thành phần production:

1. Repository tồn tại và verify thành công.
2. Snapshot scope đúng index/data stream và feature state.
3. Schedule chạy đúng timezone và lịch mong muốn.
4. Snapshot name không bị trùng.
5. Retention giữ đủ số recovery point.
6. Policy có quyền thực hiện snapshot và retention.
7. Alert phát hiện lần snapshot gần nhất quá cũ hoặc thất bại.

### 16.1. Xem snapshot gần nhất

```http
GET _snapshot/es_fs_backup/_all
```

Từ response, kiểm tra:

- Thời điểm snapshot gần nhất.
- Snapshot có `SUCCESS` không.
- Index list có đủ phạm vi không.
- Shard failure có bằng 0 không.
- Version snapshot có phù hợp kế hoạch restore không.

### 16.2. SLM stats và history

SLM stats cung cấp thông tin lần chạy, lần thành công/thất bại và retention. Dùng chúng để tạo alert:

- Không có snapshot thành công trong cửa sổ kỳ vọng.
- Snapshot gần nhất quá cũ so với RPO.
- Tỷ lệ snapshot failure tăng.
- Retention execution thất bại.
- Repository tăng dung lượng bất thường.

Đừng chỉ alert khi request snapshot trả lỗi. Một lịch SLM có thể không chạy vì policy bị dừng, cluster đang ở trạng thái không phù hợp hoặc scheduler không thực hiện như dự kiến.

## 17. Runbook disaster recovery

Khi cluster chính mất khả năng phục vụ, mục tiêu là xác định điểm phục hồi phù hợp, đưa cluster đích lên, restore dữ liệu và chuyển traffic sau khi xác minh.

```text
Sự cố cluster chính
        |
        v
Đánh giá phạm vi và RPO/RTO
        |
        v
Chọn repository và snapshot hợp lệ
        |
        v
Chuẩn bị cluster đích tương thích
        |
        v
Đăng ký repository read-only
        |
        v
Restore index/feature state cần thiết
        |
        v
Theo dõi shard recovery
        |
        v
Kiểm tra dữ liệu và dependency
        |
        v
Replay event nếu cần
        |
        v
Chuyển traffic có kiểm soát
        |
        v
Theo dõi và ghi nhận incident
```

### 17.1. Các bước thực hiện

1. **Tuyên bố incident:** xác định cluster, region, index và ứng dụng bị ảnh hưởng.
2. **Chọn recovery point:** tìm snapshot mới nhất có trạng thái `SUCCESS`, đúng phạm vi và đáp ứng RPO.
3. **Chuẩn bị cluster DR:** dùng version tương thích, cài plugin cần thiết, cấu hình node roles, disk, network và security.
4. **Kết nối repository:** đăng ký read-only và verify quyền truy cập.
5. **Restore:** restore index/data stream/feature state theo kế hoạch; tránh ghi đè global state ngoài dự kiến.
6. **Xác minh:** kiểm tra shard, document, mapping, alias, template và application smoke test.
7. **Bù dữ liệu:** replay event/CDC từ checkpoint nếu RPO yêu cầu.
8. **Chuyển traffic:** cập nhật endpoint, DNS hoặc load balancer theo change plan.
9. **Theo dõi:** kiểm tra latency, error rate, indexing backlog và cluster health.
10. **Đóng incident:** ghi recovery point, thời gian restore, dữ liệu thiếu và bài học.

### 17.2. Không để hai cluster cùng ghi vào một repository

Khi chuyển từ cluster chính sang DR, quản lý quyền ghi repository như một bước failover có kiểm soát. Nếu cluster cũ vẫn còn hoạt động, bảo đảm nó không tiếp tục ghi snapshot khi cluster DR được chuyển sang writer. Một repository không được đồng thời có nhiều cluster ghi.

### 17.3. Failback về cluster chính

Failback cũng là một migration, không chỉ đổi DNS về cluster cũ:

- Xác định dữ liệu mới phát sinh trên DR.
- Đồng bộ hoặc replay dữ liệu về cluster chính theo chiến lược đã chọn.
- Xác nhận version, mapping, alias và policy tương thích.
- Chọn cửa sổ cutover và kiểm soát write traffic.
- Giữ lại snapshot/backup của DR trước khi thay đổi.
- Chuyển traffic và quan sát sau cutover.

Không khởi động lại cluster cũ rồi cho hai cluster cùng nhận write nếu chưa có cơ chế đồng bộ và conflict resolution.

## 18. Restore drill: chứng minh backup có thể dùng được

Một backup chỉ có giá trị khi tổ chức đã thử restore thành công. Restore drill cần chạy định kỳ trong môi trường cách ly.

### 18.1. Kịch bản kiểm thử

1. Chọn snapshot từ lịch backup production.
2. Tạo cluster test hoặc namespace cô lập có version tương thích.
3. Đăng ký repository read-only.
4. Restore một index quan trọng với tên mới.
5. Kiểm tra shard recovery và cluster health.
6. So sánh count, mapping, settings, alias và một tập document đại diện.
7. Chạy query nghiệp vụ, aggregation và smoke test ứng dụng.
8. Đo thời gian từ lúc bắt đầu restore đến khi sẵn sàng phục vụ.
9. Ghi lại lỗi, thời gian và dung lượng thực tế.
10. Xóa tài nguyên test theo quy trình và giữ báo cáo drill.

### 18.2. Đo RPO và RTO thực tế

- RPO thực tế: khoảng thời gian giữa thời điểm sự cố giả lập và recovery point được chọn, cộng với dữ liệu có thể replay.
- RTO thực tế: thời gian chuẩn bị cluster, restore, recovery shard, validation và cutover.

So sánh số đo với mục tiêu. Nếu restore 2 TB mất 6 giờ nhưng RTO cam kết là 1 giờ, cần thay đổi kiến trúc, capacity, repository throughput hoặc quy trình vận hành.

### 18.3. Kiểm tra các failure mode khác nhau

Không chỉ test restore một index. Hãy kiểm tra:

- Mất một index hoặc xóa nhầm document hàng loạt.
- Mất một node hoặc một availability zone.
- Mất toàn bộ cluster/region.
- Repository credential hết hạn hoặc storage tạm thời không truy cập được.
- Snapshot partial hoặc thiếu feature state.
- Restore sang cluster version mới hơn.
- Security feature state cần phục hồi.

Không diễn tập phá hủy trên production. Dùng cluster test và snapshot đại diện; bảo vệ repository backup gốc khỏi các thao tác cleanup của môi trường test.

## 19. Bảo mật và quản lý quyền backup

Snapshot repository có thể chứa dữ liệu nghiệp vụ, thông tin cá nhân, security metadata và nội dung index. Bảo vệ repository như dữ liệu production.

- Dùng quyền tối thiểu cho tài khoản Elasticsearch và cloud storage.
- Tách role tạo snapshot, đọc snapshot và xóa snapshot nếu mô hình vận hành cho phép.
- Hạn chế ai có thể restore global state hoặc security feature state.
- Bảo vệ repository credential trong secure keystore/secret manager.
- Bật TLS khi truyền dữ liệu và encryption at rest.
- Audit thao tác tạo, restore, xóa và thay đổi repository.
- Dùng storage policy chống xóa nhầm hoặc ransomware khi phù hợp.
- Kiểm tra quyền của cluster DR trước ngày xảy ra sự cố.

Không đưa access key, password, token hoặc private key vào snapshot metadata, shell history, script chia sẻ hay ticket incident.

## 20. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Repository registration thất bại | Sai type, path hoặc plugin | Kiểm tra repository type và cấu hình plugin |
| Filesystem repository verify thất bại | `path.repo` chưa có trên node hoặc mount/permission sai | Kiểm tra config, mount path và quyền user Elasticsearch |
| Snapshot báo `PARTIAL` | Có shard không snapshot được | Đọc `failures`, kiểm tra primary shard và tạo snapshot mới sau khi sửa |
| Snapshot chạy rất lâu | Repository/network chậm, shard lớn hoặc cluster bận | Kiểm tra IO, throughput, concurrency và resource pressure |
| Không tìm thấy snapshot ở cluster DR | Repository path/credential khác hoặc cluster không truy cập cùng storage | Đăng ký đúng repository, kiểm tra quyền và location |
| Restore báo index đã tồn tại | Tên index đích bị trùng | Restore với rename hoặc xử lý index đích theo change plan |
| Restore global state gây xung đột | Snapshot có metadata khác cluster hiện tại | Restore vào cluster cô lập hoặc tắt global state khi chỉ cần index |
| Restore thất bại vì version | Cluster đích cũ hơn hoặc đường version không hỗ trợ | Chọn cluster version tương thích, không downgrade snapshot |
| Index restore nhưng ứng dụng lỗi | Thiếu plugin, analyzer, pipeline, alias hoặc template | Triển khai dependency và chạy smoke test |
| Replica unassigned sau restore | Cluster đích thiếu node hoặc replica setting quá cao | Kiểm tra allocation và capacity; điều chỉnh theo mục tiêu |
| Repository đầy | Retention không chạy hoặc snapshot tăng nhanh | Kiểm tra SLM, dung lượng và chính sách retention; không xóa blob thủ công |
| Snapshot deletion không giải phóng nhiều dung lượng | Blob còn được snapshot khác tham chiếu | Đây là hành vi incremental/shared blob; kiểm tra retention tổng thể |
| Restore security state làm đổi credential | Feature state security được restore | Dùng break-glass account và quy trình security recovery |
| Copy path.data không khởi động được | File/metadata không nhất quán hoặc node/version mismatch | Dùng Snapshot and Restore API và DR procedure |

## 21. Checklist backup và restore

**Repository**

- Repository nằm ngoài failure domain của cluster?
- Tất cả node cần thiết truy cập được repository?
- Repository verify thành công?
- Chỉ một cluster có quyền ghi repository tại một thời điểm?
- Credential được lưu an toàn và có thể truy cập trong DR?

**Snapshot**

- Snapshot scope đúng index/data stream/feature state?
- Global state có được bật/tắt theo mục tiêu?
- Snapshot có trạng thái `SUCCESS` và không có shard failure?
- Snapshot metadata có environment, purpose và backup run ID?
- Có alert khi snapshot quá cũ hoặc thất bại?

**Restore**

- Cluster đích có version tương thích?
- Plugin, analyzer, template, pipeline và alias đã sẵn sàng?
- Có kiểm soát index name conflict?
- Global state và feature states có được restore có chủ đích?
- Shard recovery và application smoke test đã PASS?

**Disaster recovery**

- RPO/RTO đã được xác định và đo thực tế?
- Có repository ở failure domain khác?
- Có event replay/CDC nếu snapshot interval không đáp ứng RPO?
- Restore drill được thực hiện định kỳ?
- Runbook, người chịu trách nhiệm và quyền truy cập đã được kiểm tra?

## 22. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — So sánh snapshot với copy data path

Vẽ sơ đồ `path.data` của một node và snapshot repository. Giải thích những file nào thay đổi trong lúc indexing/merge và vì sao copy trực tiếp có thể tạo một bản không nhất quán. Trình bày khác biệt giữa shared filesystem repository và data path.

### Bài tập 2 — Tạo filesystem repository

1. Cấu hình `path.repo` trên cluster lab.
2. Restart node theo quy trình phù hợp.
3. Đăng ký `fs` repository.
4. Gọi Verify Repository API.
5. Ghi lại lỗi nếu một node không truy cập được mount path.

### Bài tập 3 — Snapshot và đọc status

Tạo index có dữ liệu mẫu, tạo snapshot với `wait_for_completion=true`, sau đó đọc snapshot metadata và shard status. Thử một trường hợp index không tồn tại để so sánh `ignore_unavailable`.

### Bài tập 4 — Restore với rename

Restore một index sang tên mới. Kiểm tra count, mapping, settings và query. Thử restore vào tên đang tồn tại để quan sát conflict, sau đó dùng rename.

### Bài tập 5 — SLM retention

Tạo policy snapshot hằng ngày với retention. Kiểm tra policy, stats và lần thực thi. Thiết lập cảnh báo khi không có snapshot thành công trong cửa sổ RPO.

### Bài tập 6 — Restore drill

Dùng repository read-only trên cluster test, restore index quan trọng, chạy smoke test và đo thời gian. Tính RPO/RTO thực tế rồi so sánh với mục tiêu.

### Câu hỏi

1. Vì sao copy `path.data` khi Elasticsearch đang chạy không an toàn?
2. Snapshot repository khác `path.data` ở đâu?
3. Snapshot incremental tái sử dụng segment như thế nào?
4. Vì sao không được xóa blob trong repository bằng OS?
5. Snapshot có dừng indexing/search không?
6. Snapshot shard-level có đồng nghĩa transaction nhất quán trên mọi index không?
7. Khi nào cần `include_global_state`?
8. Feature states khác global state như thế nào?
9. Vì sao snapshot `PARTIAL` không nên được coi là backup hoàn chỉnh?
10. Vì sao restore cần version tương thích?
11. Vì sao không restore global state tùy tiện vào cluster production đang hoạt động?
12. Replica shard có thay thế snapshot không?
13. RPO và RTO được đo như thế nào?
14. Vì sao restore drill cần chạy định kỳ?

## 23. Tài liệu tham khảo chính thức

- [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore): tổng quan snapshot repository và restore.
- [Register a snapshot repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/register-snapshot-repository): đăng ký repository.
- [Create a snapshot](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create): tạo snapshot bằng API.
- [Get snapshot information](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-get): đọc metadata snapshot.
- [Snapshot status API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-status): kiểm tra shard status.
- [Restore a snapshot](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore): restore index và cluster state.
- [Snapshot Lifecycle Management](https://www.elastic.co/docs/manage-data/lifecycle/snapshot-restore): lập lịch snapshot và retention.
- [Snapshot repository cleanup](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-cleanup-repository): kiểm tra/dọn repository bằng API được hỗ trợ.
- [Snapshot and restore troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/snapshot-restore): xử lý repository, snapshot và restore failures.

**Ghi nhớ:** Snapshot là cơ chế backup được Elasticsearch quản lý, lưu vào repository độc lập và hỗ trợ incremental theo shard/segment. Copy trực tiếp `path.data` khi node đang chạy không bảo đảm nhất quán và không thay thế Snapshot API. Hãy xác minh repository, kiểm tra trạng thái từng shard, quản lý global state/feature states có chủ đích, restore trên cluster tương thích và diễn tập phục hồi định kỳ để chứng minh RPO/RTO.
