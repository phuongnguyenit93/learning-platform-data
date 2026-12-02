# Kế hoạch phục hồi khi không thể hạ phiên bản trực tiếp

Elasticsearch không hỗ trợ downgrade một cluster đã bắt đầu nâng cấp. Khi một node đã chạy phiên bản đích, cluster có thể ghi metadata hoặc dữ liệu mà phiên bản cũ không hiểu. Vì vậy, thay binary cũ trở lại trên data path đã được phiên bản mới sử dụng không phải là một phương án rollback được hỗ trợ.

Kế hoạch phục hồi cần chuẩn bị một cluster mới ở phiên bản trước khi nâng cấp, khôi phục snapshot được tạo trước lần nâng cấp đó, rồi bù các thay đổi phát sinh sau snapshot từ nguồn dữ liệu gốc hoặc event log. Nếu không còn snapshot tương thích, phải dựng lại dữ liệu từ nguồn ngoài Elasticsearch hoặc tiếp tục sửa lỗi trên phiên bản mới; không có lệnh downgrade tại chỗ có thể khôi phục an toàn toàn bộ cluster.

## 1. Hiểu giới hạn downgrade

Trong rolling upgrade, cluster có thể tạm thời chứa node ở phiên bản cũ và phiên bản mới. Đây là trạng thái chuyển tiếp được hỗ trợ trong quy trình nâng cấp. Nó không phải chế độ vận hành lâu dài và không cho phép hạ những node đã nâng cấp về phiên bản cũ.

Sau khi quá trình upgrade bắt đầu:

- Không thay binary Elasticsearch mới bằng binary cũ trên node đã nâng cấp.
- Không đưa node cũ trở lại cluster mới để tạo một mixed-version cluster ngoài giai đoạn rolling upgrade.
- Không khởi động phiên bản cũ trên data path đã được phiên bản mới mở và cập nhật.
- Không sao chép thư mục data của node sang một cluster cũ để cố khôi phục.
- Nếu không thể hoàn tất nâng cấp, hãy dựng cluster rỗng ở phiên bản trước upgrade và restore snapshot trước upgrade.

Elastic khuyến nghị tạo snapshot trước khi bắt đầu nâng cấp. Tài liệu upgrade cũng nêu rõ rằng nếu không thể hoàn tất, phải restore snapshot được tạo trước khi upgrade. Snapshot là phương thức backup cluster được hỗ trợ; bản sao filesystem của data directory không phải phương thức backup/restore được hỗ trợ.

## 2. Phân loại tình huống và chọn hướng phục hồi

Trước khi thao tác, xác định cluster đã đi đến đâu và dữ liệu nào đã thay đổi sau recovery point.

| Tình huống | Hướng xử lý |
| --- | --- |
| Chưa nâng cấp node nào | Dừng change, giữ cluster cũ và xử lý nguyên nhân trước khi thử lại |
| Đang rolling upgrade, một số node đã lên phiên bản mới | Nếu có thể, xử lý blocker và hoàn tất upgrade theo đúng quy trình; nếu không thể, dựng cluster cũ mới và restore snapshot trước upgrade |
| Toàn bộ cluster đã nâng cấp nhưng ứng dụng lỗi | Ưu tiên forward-fix nếu lỗi có thể sửa an toàn; nếu phải quay lại, tạo cluster cũ mới và restore snapshot tương thích |
| Có snapshot trước upgrade, cùng phiên bản với cluster rollback | Restore snapshot vào cluster mới ở phiên bản đó; replay dữ liệu phát sinh sau snapshot |
| Chỉ có snapshot tạo sau upgrade | Không restore snapshot đó vào cluster phiên bản cũ; tìm source of truth, event log hoặc export dữ liệu logic |
| Không có snapshot phù hợp nhưng còn nguồn dữ liệu gốc | Dựng cluster cũ mới, tạo mapping/template/pipeline rồi nạp lại dữ liệu từ nguồn |
| Không có snapshot và Elasticsearch là bản duy nhất chứa dữ liệu | Không có đường rollback cluster đầy đủ được hỗ trợ; giữ cluster mới để forward-fix hoặc đánh giá export dữ liệu logic có kiểm thử |

Không quyết định rollback chỉ dựa trên việc Kibana hoặc một endpoint ứng dụng đang lỗi. Cần xác định lỗi nằm ở Elasticsearch, plugin, client, mapping, saved objects, connector hay cấu hình triển khai. Nếu forward-fix có thể khôi phục dịch vụ mà không gây thêm rủi ro dữ liệu, đây thường là phương án ít mất dữ liệu hơn.

## 3. Snapshot nào có thể dùng để rollback?

Snapshot version và index creation version là hai điều kiện độc lập:

1. **Snapshot version:** không thể restore snapshot vào một phiên bản Elasticsearch cũ hơn phiên bản đã tạo snapshot.
2. **Index compatibility:** từng index/data stream trong snapshot cũng phải tương thích với phiên bản cluster đích.

Ví dụ, snapshot tạo bởi Elasticsearch 9.x không thể restore vào cluster 8.x. Tương tự, index được tạo bởi 9.x không thể restore vào 8.x dù snapshot có chứa index đó. Snapshot trước khi nâng cấp từ 8.19 lên 9.x, nếu được tạo khi source còn chạy 8.19, có thể dùng làm recovery point cho cluster 8.19 tương ứng, miễn là mọi index trong snapshot tương thích với target.

Ma trận compatibility của Elastic thay đổi theo release. Tại tài liệu được đối chiếu cho Elasticsearch 9.5.7, index tạo trong 8.0–8.19 có thể restore vào các cluster 8.3–8.19 hoặc 9.0–9.5.7; index tạo trong 9.0–9.5.7 chỉ restore vào 9.0–9.5.7. Đây là ma trận index, không thay thế quy tắc snapshot version và không bảo đảm ứng dụng Elastic Stack có thể đọc mọi feature data sau restore.

Trước khi chọn snapshot, xác minh:

- Snapshot được tạo trước khi node đầu tiên bắt đầu upgrade.
- Snapshot ở trạng thái `SUCCESS`, không phải partial hoặc thiếu shard quan trọng.
- Snapshot version tương thích với phiên bản cluster phục hồi.
- Các index quan trọng có creation version tương thích với target.
- Snapshot có dữ liệu nghiệp vụ, data streams, aliases và feature states cần thiết.
- Có quyền truy cập repository và có thể đọc snapshot từ cluster phục hồi.
- Dung lượng đích đủ để restore và chạy workload sau khi phục hồi.

Snapshot không biểu diễn toàn cluster tại một thời điểm tuyệt đối duy nhất: mỗi snapshot có thời gian bắt đầu/kết thúc và mỗi shard được chụp tại một thời điểm trong khoảng đó. Nếu cần consistency nghiệp vụ chặt chẽ giữa nhiều index, hãy dừng hoặc drain các writer trong final snapshot, hoặc có event log/checkpoint để bù các thay đổi.

## 4. Snapshot chứa gì và không chứa gì?

Snapshot mặc định có thể chứa cluster state, regular indices, regular data streams, aliases và các feature states được đưa vào snapshot. Cluster state có thể chứa persistent cluster settings, index templates, ingest pipelines, ILM policies và stored scripts.

Snapshot không chứa mọi thứ cần để dựng một deployment hoàn chỉnh. Các mục sau cần được lưu hoặc cấu hình lại theo quy trình hạ tầng:

| Thành phần | Cách xử lý khi phục hồi |
| --- | --- |
| Regular indices/data streams | Restore từ snapshot tương thích hoặc nạp lại từ source |
| Index templates, ingest pipelines, ILM, stored scripts | Restore cluster state nếu phù hợp hoặc áp dụng lại từ cấu hình đã quản lý |
| Kibana saved objects, Fleet, Watcher và feature data | Restore feature states tương ứng; kiểm tra tương thích của đúng phiên bản feature |
| Elasticsearch security system indices | Restore feature state `security` nếu cần; chuẩn bị quyền truy cập tạm thời vì dữ liệu xác thực có thể bị ghi đè |
| Node configuration (`elasticsearch.yml`) | Triển khai lại bằng configuration management/IaC |
| Keystore, secure settings, TLS certificates, file realm | Cài đặt lại từ secret manager/backup an toàn |
| Snapshot repository registration | Đăng ký lại trên cluster mới |
| Transient cluster settings | Thiết lập lại sau restore nếu cần |
| Plugins và custom extensions | Cài đúng bản tương thích với phiên bản target |
| Deployment topology, node roles, disk, JVM và network | Tạo lại từ hạ tầng/IaC; không được coi là nằm trong snapshot |

Từ Elasticsearch 8.0, feature states là cách được hỗ trợ để backup/restore system indices và system data streams. Không restore system index trực tiếp như một regular index. Nếu cần Kibana, security, Fleet hoặc Watcher state, xác định feature states liên quan và restore theo đúng phiên bản feature.

## 5. Chuẩn bị trước khi có sự cố

Kế hoạch rollback chỉ có giá trị khi các phụ thuộc đã được kiểm tra trước.

### 5.1. Duy trì recovery point

- Cấu hình Snapshot Lifecycle Management (SLM) hoặc lịch snapshot phù hợp với RPO.
- Lưu snapshot ở repository ngoài cluster và có chính sách retention rõ ràng.
- Đưa cả cluster state và feature states cần thiết vào recovery plan.
- Theo dõi snapshot failures, shard failures, repository capacity và tuổi snapshot thành công gần nhất.
- Kiểm thử restore định kỳ trên cluster riêng, không chỉ kiểm tra snapshot có tên trong danh sách.
- Lưu thông tin phiên bản Elasticsearch, Kibana, plugins và cấu hình ứng dụng cùng change record.

Snapshot không backup node configuration files, security configuration files hoặc repository registration. Giữ các cấu hình này trong IaC/secret manager để có thể dựng cluster mới mà không phải suy đoán.

### 5.2. Giữ nguồn dữ liệu có thể replay

Nếu Elasticsearch là read model, giữ source of truth bên ngoài Elasticsearch. Nếu dữ liệu được phát qua Kafka/CDC, giữ event log đủ lâu để replay sau snapshot. Mỗi event nên có event ID, aggregate ID, sequence/version và schema version để consumer có thể xử lý idempotent.

Không dựa vào việc cluster mới có thể đọc ngược dữ liệu từ cluster phiên bản mới bằng Reindex API khi rollback qua major version. Reindex-from-remote không hỗ trợ forward compatibility giữa các major version, ví dụ không thể reindex từ cluster 7.x vào cluster 6.x. Với dữ liệu từ cluster mới hơn, phương án an toàn hơn là đọc từ source of truth hoặc export dữ liệu logic qua ứng dụng/format trung gian đã kiểm thử rồi ingest vào cluster cũ.

### 5.3. Ghi nhận thông tin cần thiết

Lưu lại:

- Phiên bản Elasticsearch/Kibana trước và sau upgrade.
- Snapshot repository, snapshot name, thời điểm, trạng thái và feature states.
- Index/data stream quan trọng, index creation version, alias và template.
- Plugin, custom analyzer, ingest pipeline, ILM policy, transform và ML jobs.
- Endpoint, DNS/load balancer, TLS, authentication và client compatibility.
- Source checkpoint, broker offset, event watermark và cách replay.
- RPO, RTO, owner phê duyệt và thứ tự cutover.

## 6. Quy trình rollback chuẩn: dựng cluster cũ mới và restore snapshot

Đây là quy trình khuyến nghị khi có snapshot được tạo trước upgrade và snapshot tương thích với phiên bản cần khôi phục.

### Bước 1: Tuyên bố incident và giữ nguyên bằng chứng

Chỉ định incident commander và người phụ trách Elasticsearch. Ghi nhận version, cluster UUID, health, node list, lỗi ứng dụng, log, thời điểm upgrade và các thao tác đã thực hiện. Không xóa data path hoặc snapshot repository của cluster mới trong lúc điều tra.

### Bước 2: Ngăn dữ liệu tiếp tục phân kỳ

Tạm dừng hoặc chuyển hướng ingest theo kế hoạch. Nếu nguồn dữ liệu gốc vẫn hoạt động, giữ lại event/CDC sau snapshot để replay. Ghi watermark cuối cùng đã được xử lý. Nếu không có nguồn replay, xác định rõ khoảng dữ liệu sẽ mất trước khi chấp thuận rollback.

Không xóa hoặc ghi đè cluster mới trước khi đã xác nhận recovery point và quyết định phục hồi. Giữ cluster mới ở trạng thái có thể điều tra hoặc export dữ liệu nếu cần.

### Bước 3: Xác minh snapshot

Kiểm tra repository và danh sách snapshot:

```http
GET _snapshot
GET _snapshot/rollback_repo/pre_upgrade_2026-11-29?verbose=true
```

`rollback_repo` và snapshot name ở đây là ví dụ. Xác nhận version, state, start/end time, indices, data streams, feature states và shard failures. Nếu snapshot được tạo với `partial: true`, kiểm tra shard bị thiếu; không coi snapshot partial là recovery point đầy đủ cho dữ liệu đó.

### Bước 4: Dựng cluster rỗng ở phiên bản trước upgrade

Tạo cluster mới bằng đúng phiên bản Elasticsearch đã tạo snapshot trước upgrade, hoặc một phiên bản đích khác chỉ khi tài liệu compatibility xác nhận snapshot và mọi index đều tương thích. Với rollback, dùng đúng patch version trước upgrade thường dễ kiểm soát nhất.

Khôi phục topology, node roles, capacity, network, TLS, keystore và plugin tương thích từ IaC. Cluster đích cần đủ dung lượng để restore và xử lý workload; topology không bắt buộc phải giống hệt cluster cũ nhưng phải đáp ứng yêu cầu vận hành.

Không dùng lại data path của cluster đã nâng cấp. Không khởi động binary cũ trên thư mục dữ liệu của cluster mới.

### Bước 5: Đăng ký snapshot repository trên cluster mới

Repository registration không nằm trong snapshot. Đăng ký lại repository bằng cấu hình tương ứng với storage provider. Nếu cluster nguồn vẫn có quyền ghi repository, đăng ký repository ở cluster phục hồi với `readonly: true` để tránh hai cluster cùng ghi vào một repository.

Ví dụ với filesystem repository trên self-managed cluster:

```http
PUT _snapshot/rollback_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots",
    "readonly": true
  }
}
```

Đường dẫn phải được cấu hình trong `path.repo` và mount nhất quán trên các node cần thiết. Với S3, GCS, Azure hoặc repository do nền tảng Cloud quản lý, dùng cấu hình và credential theo deployment type; không sao chép ví dụ filesystem vào môi trường Cloud.

Với Elastic Cloud Hosted, repository `found-snapshots` mặc định chỉ restore sang deployment khác trong cùng organization và region; di chuyển khác region/organization cần custom repository theo hướng dẫn của nền tảng. ECK yêu cầu cấu hình snapshot repository riêng. Cloud Hosted, ECE, ECK và Serverless có workflow quản lý deployment khác self-managed; dùng thao tác của nền tảng thay vì tự áp dụng quy trình dừng node/copy cấu hình của máy chủ tự quản lý.

### Bước 6: Chọn phạm vi restore

Có hai cách chính:

**Restore dữ liệu nghiệp vụ có chọn lọc:** phù hợp khi cluster mới đã có cấu hình được dựng từ IaC hoặc chỉ cần khôi phục một số index/data stream.

```http
POST _snapshot/rollback_repo/pre_upgrade_2026-11-29/_restore?wait_for_completion=true
{
  "indices": "orders-*,products-*,customers-*",
  "include_global_state": false,
  "include_aliases": true
}
```

**Restore toàn cluster:** chỉ dùng khi chủ đích phục hồi cả cluster state và feature states trên một cluster mới, rỗng, có phiên bản tương thích. Snapshot phải được tạo với cluster state và feature states cần thiết.

```http
POST _snapshot/rollback_repo/pre_upgrade_2026-11-29/_restore?wait_for_completion=true
{
  "indices": "*",
  "include_global_state": true
}
```

Không dùng `include_global_state: true` một cách tùy tiện trên cluster đang chứa cấu hình cần giữ. Restore global state sẽ thay thế persistent settings, non-legacy index templates, ingest pipelines và ILM policies của cluster đích bằng cấu hình trong snapshot; legacy templates được merge theo tên. Restore feature state cũng có thể đóng và ghi đè các system indices liên quan.

Nếu restore `security` feature state, dữ liệu xác thực hiện tại có thể bị ghi đè. Chuẩn bị quyền truy cập khẩn cấp, chẳng hạn temporary file-realm user có quyền cần thiết trên self-managed/ECK, hoặc bảo đảm có API Console trên Elastic Cloud Hosted/ECE, trước khi thực hiện.

### Bước 7: Khôi phục cấu hình ngoài snapshot

Đối chiếu những gì snapshot không chứa và áp dụng lại:

- `elasticsearch.yml`, node roles, discovery, network và path.
- Keystore, secure settings, TLS certificates và file realm.
- Plugin và extension đúng phiên bản.
- Repository registration và credential.
- Cấu hình monitoring, alert destination, proxy và load balancer.
- Client/application secrets và endpoint của cluster mới.

Nếu chỉ restore user indices với `include_global_state: false`, cần tạo lại index templates, component templates, ingest pipelines, ILM policies, stored scripts và aliases cần thiết từ cấu hình đã quản lý.

### Bước 8: Theo dõi quá trình restore

Restore sử dụng shard recovery. Trong khi primary shards đang được phục hồi, cluster có thể ở trạng thái yellow; sau khi replica được phân bổ, cluster thường chuyển green nếu topology đáp ứng.

```http
GET _cluster/health
GET _cat/recovery?v&active_only=true
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cluster/pending_tasks
```

Nếu shard không được phân bổ, dùng Allocation Explain để tìm nguyên nhân. Không mở traffic chỉ vì API restore đã trả response; cần xác nhận primary shards, mapping, alias và dữ liệu quan trọng đã sẵn sàng.

## 7. Bù dữ liệu phát sinh sau snapshot

Snapshot trước upgrade là recovery point. Các thay đổi được ghi sau thời điểm snapshot không tự xuất hiện trong cluster phục hồi.

### 7.1. Nếu có source of truth bên ngoài

Tạo lại read model từ database/service sở hữu dữ liệu. Có thể dùng Logstash, application client, CDC pipeline hoặc batch export. Đây thường là phương án phù hợp nhất khi snapshot sau upgrade không tương thích với cluster cũ.

Quy trình:

1. Xác định watermark hoặc transaction/log position tại thời điểm snapshot.
2. Nạp trạng thái hiện tại từ source of truth vào index phục hồi.
3. Replay các event sau watermark theo thứ tự phù hợp.
4. Dùng event ID và source version để chống duplicate/stale write.
5. Đối soát document count, version, aggregate và dữ liệu nghiệp vụ.

Nếu source of truth phản ánh trạng thái hiện tại đầy đủ, có thể backfill trạng thái mới nhất rồi replay event theo version để bảo đảm các cập nhật không bị ghi lùi. Nếu cần giữ lịch sử event, phải replay từ event log thay vì chỉ lấy trạng thái hiện tại.

### 7.2. Nếu chỉ còn cluster phiên bản mới

Không restore snapshot tạo trên phiên bản mới vào cluster cũ. Không giả định Reindex API từ cluster mới sang cluster cũ sẽ hoạt động khi đi ngược major version.

Nếu dữ liệu logic trong cluster mới là bản duy nhất còn lại, có thể đánh giá một quy trình export/import ở tầng ứng dụng:

- Đọc `_source` qua Search/Scroll/PIT hoặc công cụ export tương thích.
- Chuyển đổi field/mapping/analyzer không được phiên bản cũ hỗ trợ.
- Tạo index và mapping mới trên cluster cũ.
- Nạp dữ liệu bằng Bulk API có retry và kiểm tra từng item.
- Đối chiếu document count, checksum/sample và query nghiệp vụ.

Đây là một dự án data migration có kiểm thử, không phải snapshot rollback. Nó không tự khôi phục cluster state, feature states, Kibana saved objects, security configuration, ingest pipeline, ILM hay các metadata nội bộ. Nếu không thể export/import an toàn, giữ cluster mới và forward-fix là lựa chọn thực tế hơn.

### 7.3. Nếu không có event log và source of truth

Mọi thay đổi sau snapshot có thể bị mất khi quay về snapshot đó. Hãy lượng hóa khoảng dữ liệu, xác định nghiệp vụ nào bị ảnh hưởng và xin quyết định theo quy trình incident của tổ chức trước cutover. Không tuyên bố rollback thành công nếu chưa đối soát phần dữ liệu có thể mất.

## 8. Phục hồi Kibana và Elastic feature states

Elasticsearch có thể restore một index cũ nhưng Kibana hoặc feature tương ứng vẫn không khởi động được. Elasticsearch compatibility không bảo đảm mọi ứng dụng Elastic Stack chấp nhận dữ liệu nội bộ từ phiên bản cũ.

Với rollback về đúng phiên bản trước upgrade, ưu tiên restore Kibana/feature state từ snapshot ngay trước upgrade. Nếu snapshot được tạo từ một phiên bản rất cũ và mục tiêu là đi lên phiên bản mới hơn, phải đi theo quy trình intermediate upgrade và saved object migration được Elastic hướng dẫn; không dùng quy trình migrate forward đó làm rollback.

Kiểm tra feature states có trong snapshot:

```http
GET _features
GET _snapshot/rollback_repo/pre_upgrade_2026-11-29?verbose=true
```

Khi cần restore riêng một feature state, dùng `feature_states` và loại trừ regular indices nếu không muốn restore chúng:

```http
POST _snapshot/rollback_repo/pre_upgrade_2026-11-29/_restore
{
  "indices": "-*",
  "include_global_state": false,
  "feature_states": ["kibana", "security"]
}
```

Danh sách feature state ở trên chỉ là ví dụ. Kiểm tra snapshot metadata và phụ thuộc của từng feature trước khi chọn; một UI như Fleet có thể cần nhiều feature states liên quan. Restore `security` sẽ ghi đè system indices dùng cho authentication nên phải chuẩn bị quyền truy cập trước.

## 9. Cutover về cluster phục hồi

Chỉ chuyển traffic khi cluster phục hồi đã qua kiểm tra dữ liệu và ứng dụng.

### 9.1. Kiểm tra kỹ thuật

- Cluster health và primary shards đạt trạng thái mong đợi.
- Các index/data stream quan trọng tồn tại và có mapping đúng.
- Alias read/write trỏ đến đúng index.
- Ingest pipeline, templates, ILM và stored scripts đã có.
- Security roles, API keys/service accounts và TLS hoạt động.
- Kibana và feature states khởi động được ở phiên bản tương thích.
- Snapshot repository và lịch backup đã được cấu hình lại.

### 9.2. Kiểm tra nghiệp vụ

- Thực hiện smoke test search, index, update và delete trên dữ liệu kiểm thử.
- Đối chiếu một tập ID quan trọng giữa source of truth và Elasticsearch.
- Kiểm tra tổng số đơn hàng, trạng thái, doanh thu hoặc aggregate nghiệp vụ.
- Xác nhận event watermark/CDC lag và DLQ.
- Chạy truy vấn đại diện cho ứng dụng và kiểm tra latency/error rate.

### 9.3. Chuyển traffic

Thay đổi endpoint qua DNS, load balancer, service discovery hoặc cấu hình ứng dụng. Thực hiện theo từng nhóm client nếu có thể. Giữ cluster mới ở trạng thái read-only hoặc cô lập trong thời gian quan sát để tránh hai cluster tiếp tục nhận các luồng ghi không đồng bộ.

Sau cutover, theo dõi lỗi kết nối, 401/403, 429, 5xx, search latency, indexing failures và freshness. Chỉ cho phép ghi chính thức vào cluster phục hồi khi đường ingest đã trỏ nhất quán và không còn writer gửi vào cluster cũ ngoài kế hoạch.

## 10. Rollback chính lần phục hồi

Cluster phục hồi cũng có thể gặp lỗi. Trước khi cutover, giữ cluster mới và snapshot gốc để có đường điều tra. Nếu cluster phục hồi đã nhận ghi mới, không chuyển ngược endpoint một cách mù quáng; cần xác định nơi chứa các thay đổi sau cutover và đồng bộ chúng trước.

Một số biện pháp:

- Giữ cluster mới đã nâng cấp ở trạng thái cô lập và không xóa data.
- Chụp snapshot cluster phục hồi sau khi đã xác minh ổn định.
- Giữ event log/CDC tiếp tục chạy hoặc ghi nhận watermark rõ ràng.
- Thực hiện cutover từng bước và có thời gian quan sát.
- Ghi lại endpoint cũ/mới, thời điểm đổi và người thực hiện.
- Chỉ xóa cluster cũ hoặc snapshot cũ sau khi hết thời gian rollback được phê duyệt.

## 11. RPO và RTO cho kế hoạch phục hồi

RPO và RTO cần được tính từ workload thật và diễn tập, không lấy mặc định từ thời gian snapshot.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất. Nếu chỉ restore snapshot trước upgrade, RPO tối thiểu phải tính từ thời điểm dữ liệu trong snapshot đến thời điểm sự cố/cutover; snapshot có start/end time và các shard không cùng một thời điểm tuyệt đối.
- **RTO (Recovery Time Objective):** thời gian từ khi tuyên bố sự cố đến khi dịch vụ được xác nhận hoạt động trên cluster phục hồi. Bao gồm provision cluster, repository access, restore, feature-state recovery, replay, validation và cutover.

Ví dụ: snapshot gần nhất hoàn tất lúc 01:00, sự cố được phát hiện lúc 03:30. Nếu không có event replay, dữ liệu phát sinh trong khoảng này có thể mất. Nếu source event log còn giữ và consumer replay được, RPO có thể thấp hơn nhưng RTO sẽ tăng theo thời gian backfill và đối soát.

Đo riêng các khoảng thời gian provision, restore, replay, validation và cutover trong diễn tập. Dùng số đo p95 hoặc thời gian tệ nhất phù hợp để cam kết RTO, không chỉ dùng một lần thử thành công nhanh nhất.

## 12. Ví dụ kế hoạch theo timeline

| Thời điểm | Hành động | Bằng chứng cần lưu |
| --- | --- | --- |
| T-1 ngày | Xác nhận snapshot pre-upgrade, repository, feature states và nguồn replay | Snapshot metadata, version, index list, event retention |
| T0 | Bắt đầu upgrade và ghi change ID | Cluster version, node upgrade status, logs |
| T+N | Phát hiện lỗi không thể forward-fix ngay | Incident ID, symptom, impact, evidence |
| T+N+10m | Dừng hoặc drain ingest theo quyết định incident | Source watermark, broker offset, writer status |
| T+N+20m | Dựng cluster phiên bản cũ mới | Deployment ID, node roles, config version |
| T+N+30m | Đăng ký repository read-only và xác minh snapshot | Repository response, snapshot state |
| T+N+40m | Restore indices/feature states cần thiết | Restore response, recovery status |
| T+N+60m | Replay event/backfill và reconciliation | Event watermark, DLQ, mismatch report |
| T+N+90m | Smoke test và chuyển traffic | Test results, endpoint change, approver |
| Sau cutover | Quan sát, chụp snapshot mới và đóng incident | SLO, snapshot ID, post-incident actions |

Các mốc chỉ là ví dụ lập kế hoạch. Thời gian thực tế phụ thuộc dung lượng dữ liệu, tốc độ repository/network, số shard, topology và khả năng replay.

## 13. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thay binary cũ trên data path mới | Corruption hoặc cluster không khởi động; không được hỗ trợ | Dựng cluster cũ mới và restore snapshot pre-upgrade |
| Restore snapshot 9.x vào cluster 8.x | Snapshot version không tương thích | Chọn snapshot tạo trước upgrade hoặc dựng lại từ source |
| Chỉ kiểm tra snapshot state mà không kiểm tra index compatibility | Một số index vẫn fail restore | Kiểm tra creation version của từng index/data stream |
| Dùng snapshot partial như recovery point đầy đủ | Thiếu shard/document | Kiểm tra shard failures và chụp lại snapshot đầy đủ khi có thể |
| Restore `include_global_state: true` vào cluster đang dùng | Ghi đè persistent settings, templates, pipelines, ILM và feature states | Dùng cluster mới rỗng hoặc restore có chọn lọc |
| Bỏ qua feature states | Mất Kibana, security, Fleet hoặc feature configuration | Xác định feature states cần thiết và restore đúng cách |
| Không chuẩn bị quyền trước khi restore security state | Có thể mất quyền đăng nhập | Chuẩn bị temporary access/console trước restore |
| Chỉ restore snapshot mà không replay thay đổi mới | Mất dữ liệu sau snapshot | Replay từ source of truth/event log và reconciliation |
| Reindex remote từ major mới về major cũ | Không được hỗ trợ do forward compatibility | Export logical data hoặc đọc từ source bên ngoài |
| Copy node data directory để backup | Không có restore path được hỗ trợ | Dùng snapshot repository |
| Cutover trước khi validation xong | Lỗi dữ liệu/ứng dụng lan sang người dùng | Có gate kỹ thuật và nghiệp vụ trước cutover |

## 14. Checklist diễn tập phục hồi

- [ ] Có snapshot được tạo trước upgrade và snapshot state là `SUCCESS`.
- [ ] Đã xác minh snapshot version tương thích với cluster rollback.
- [ ] Đã kiểm tra creation version của các index/data streams quan trọng.
- [ ] Snapshot chứa cluster state và feature states cần thiết.
- [ ] Repository có thể được mount/đăng ký từ cluster mới ở chế độ read-only.
- [ ] IaC có thể dựng cluster rỗng ở phiên bản cũ cùng cấu hình node cần thiết.
- [ ] Node config, keystore, TLS, file realm và plugins có bản lưu riêng.
- [ ] Có danh sách aliases, templates, pipelines, ILM, transforms và scripts.
- [ ] Có quy trình restore security/Kibana feature states và temporary access.
- [ ] Source of truth hoặc event log có thể replay dữ liệu sau snapshot.
- [ ] Consumer có idempotency/version guard và xử lý duplicate event.
- [ ] Có đối soát dữ liệu và smoke test trước cutover.
- [ ] Đã đo RPO/RTO trong ít nhất một lần diễn tập.
- [ ] Có owner, người phê duyệt, incident commander và kế hoạch truyền thông.
- [ ] Cluster mới đã nâng cấp được giữ lại cho đến khi recovery được xác nhận.

## 15. Checklist khi incident đang diễn ra

- [ ] Ghi nhận phiên bản hiện tại và trạng thái từng node.
- [ ] Xác định upgrade đã bắt đầu và có node nào đã chạy phiên bản đích.
- [ ] Không thử downgrade binary hoặc tái sử dụng data path mới.
- [ ] Chọn snapshot tạo trước upgrade và xác minh compatibility.
- [ ] Xác định phần dữ liệu phát sinh sau snapshot có thể replay hay không.
- [ ] Dựng cluster cũ mới, đăng ký repository và restore theo phạm vi đã chọn.
- [ ] Khôi phục feature states, security và cấu hình ngoài snapshot.
- [ ] Theo dõi shard recovery và xử lý unassigned shards.
- [ ] Replay dữ liệu, đối soát và chạy smoke test.
- [ ] Chuyển traffic có kiểm soát và quan sát SLO.
- [ ] Lưu bằng chứng, snapshot mới và action items sau incident.

## Tài liệu tham khảo

- [Elastic Docs: Prepare to upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade)
- [Elastic Docs: Upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster/elasticsearch)
- [Elastic Docs: Snapshot and restore in Elasticsearch](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic Docs: Snapshot version and index compatibility](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore#snapshot-compatibility)
- [Elastic Docs: Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elastic Docs: Restore a snapshot to a different cluster](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot#restore-to-a-different-cluster)
- [Elastic Docs: Migrate your Elasticsearch data](https://www.elastic.co/docs/manage-data/migrate)
- [Elastic Docs: Migrate system indices](https://www.elastic.co/docs/manage-data/migrate/migrate-internal-indices)
- [Elastic Docs: Reindex from remote](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices#reindex-from-remote)
- [Elastic Docs: Troubleshoot upgrades](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-upgrades)

Khi không thể hạ phiên bản trực tiếp, phục hồi phải dựa trên một cluster mới tương thích và một recovery point đã xác minh. Snapshot trước upgrade khôi phục trạng thái đã lưu; source of truth hoặc event log bù các thay đổi sau snapshot. Chỉ chuyển traffic khi cả dữ liệu, feature states, cấu hình và hành vi ứng dụng đều đã được kiểm chứng.
