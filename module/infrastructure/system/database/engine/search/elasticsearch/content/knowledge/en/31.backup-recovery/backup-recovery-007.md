# Ma trận tương thích snapshot giữa các phiên bản

## 1. Vì sao phải kiểm tra tương thích trước khi restore?

Một snapshot có thể được tạo thành công trên cluster nguồn nhưng không thể khôi phục nguyên trạng lên cluster đích. Nguyên nhân thường nằm ở khác biệt phiên bản giữa snapshot, index được chứa trong snapshot và phiên bản Elasticsearch đích.

Ví dụ, cluster Elasticsearch 7.17 tạo snapshot chứa hai index: `orders-2025` được tạo bởi 7.17 và `audit-legacy` được tạo bởi 6.8. Snapshot version 7.17 có thể tương thích với cluster 8.18, nhưng index 6.8 có thể cần archive functionality. Chỉ nhìn phiên bản snapshot là chưa đủ.

Khi lập kế hoạch restore, cần kiểm tra ba lớp:

1. **Snapshot version**: phiên bản Elasticsearch đã tạo snapshot.
2. **Index creation version**: phiên bản đã tạo từng index nằm trong snapshot.
3. **Feature-state compatibility**: khả năng tương thích của dữ liệu hệ thống như Kibana saved objects, Security, Fleet và các feature state khác.

Bài học thuộc chương **Sao lưu và khôi phục** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Nắm được ma trận tương thích giúp xây dựng kế hoạch phục hồi và di chuyển dữ liệu giữa các phiên bản một cách an toàn.

Sau bài học, bạn có thể đọc ma trận snapshot compatibility, phân biệt snapshot version với index creation version, nhận diện archive indices và searchable snapshots, chọn đường restore hoặc reindex phù hợp, và lập kế hoạch chuyển dữ liệu qua major version.

## 2. Ba lớp tương thích cần phân biệt

| Lớp | Câu hỏi cần trả lời | Nếu không tương thích |
|---|---|---|
| Snapshot version | Cluster đích có thể đọc snapshot do phiên bản nguồn tạo không? | Không thể restore snapshot lên phiên bản Elasticsearch cũ hơn phiên bản đã tạo snapshot. |
| Index creation version | Cluster đích có thể mở index với định dạng nội bộ và mapping của nó không? | Index restore có thể thất bại hoặc chỉ có thể truy cập ở dạng archive/searchable snapshot. |
| Feature-state compatibility | Kibana hoặc feature khác có hiểu dữ liệu hệ thống được restore không? | Elasticsearch có thể restore thành công nhưng ứng dụng có thể không khởi động hoặc không dùng được dữ liệu đó. |

Ba lớp này độc lập với nhau. Snapshot version hợp lệ không bảo đảm tất cả index trong snapshot đều tương thích. Index tương thích ở tầng Elasticsearch cũng không bảo đảm Kibana saved objects hoặc dữ liệu nội bộ của một feature có thể được sử dụng ngay.

Khi phân tích lỗi, hãy xác định lỗi xảy ra ở lớp nào trước khi chọn cách khắc phục.

## 3. Quy tắc tương thích của snapshot version

Quy tắc cơ bản: **không thể restore snapshot vào phiên bản Elasticsearch cũ hơn phiên bản đã tạo snapshot**.

Ví dụ:

| Snapshot được tạo trên | Cluster đích | Kết quả ở lớp snapshot version |
|---|---|---|
| 7.17.0 | 8.19.x | Có thể, nếu các index và feature state cũng tương thích. |
| 8.18.0 | 9.5.7 | Có thể, nếu các index và feature state cũng tương thích. |
| 9.2.0 | 9.5.7 | Có thể, nếu các index và feature state cũng tương thích. |
| 9.5.7 | 9.2.0 | Không thể. |
| 8.19.0 | 8.18.0 | Không thể. |
| 8.18.0 | 8.19.0 | Có thể, nếu các index cũng tương thích. |

Quy tắc này áp dụng cả khi khác patch hoặc minor trong cùng major. Không xem snapshot được tạo ở phiên bản cao hơn như một phương án downgrade.

Nếu cần rollback sau một lần nâng cấp thất bại, hãy restore snapshot được tạo trước khi bắt đầu nâng cấp vào cluster chạy phiên bản cũ. Không nâng cấp cluster lên phiên bản mới rồi cố restore snapshot mới hơn vào cluster cũ.

## 4. Index creation version ảnh hưởng đến điều gì?

Mỗi index lưu metadata về phiên bản đã tạo nó. Metadata này phản ánh định dạng index và các giả định mà Elasticsearch dùng khi đọc segment, mapping và metadata.

Một index được tạo từ lâu có thể vẫn tồn tại trong cluster đã nâng cấp nhiều lần. Phiên bản cluster hiện tại không làm thay đổi creation version của index.

Ví dụ:

```text
Cluster hiện tại: Elasticsearch 8.19
  orders-2026       created version: 8.19
  orders-2024       created version: 7.17
  audit-archive     created version: 6.8
```

Khi tạo snapshot ở 8.19, snapshot version là 8.19 nhưng từng index vẫn giữ creation version riêng. Vì vậy, một snapshot có thể chứa cả index hiện đại và index legacy.

Trước khi nâng cấp major hoặc di chuyển snapshot sang cluster khác, hãy lập inventory index creation version. Không suy ra creation version từ tên index, ngày tạo hoặc phiên bản cluster hiện tại.

## 5. Ma trận tương thích index khi restore

Bảng dưới đây là ma trận chính thức trong tài liệu Elastic hiện hành tại thời điểm biên soạn, với các dải phiên bản đích đến Elasticsearch 9.5.7. Cột là phiên bản cluster đích; hàng là phiên bản đã tạo index.

| Index được tạo trong | Đích 9.0.0–9.5.7 | Đích 8.3–8.19 | Đích 8.0–8.2 | Đích 7.2–7.17 | Đích 7.0–7.1 | Đích 6.8 |
|---|---:|---:|---:|---:|---:|---:|
| 5.0–5.6 | ✓¹ | ✓¹ | ✗ | ✗ | ✗ | ✓ |
| 6.0–6.7 | ✓¹ | ✓¹ | ✗ | ✓ | ✓ | ✓ |
| 6.8 | ✓¹ | ✓¹ | ✗ | ✓ | ✗ | ✓ |
| 7.0–7.1 | ✓¹ ² | ✓ | ✓ | ✓ | ✓ | ✗ |
| 7.2–7.17 | ✓¹ ² | ✓ | ✓ | ✓ | ✗ | ✗ |
| 8.0–8.19 | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| 9.0.0–9.5.7 | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |

Chú thích:

- **✓**: có thể restore theo cơ chế index thông thường.
- **✓¹**: được hỗ trợ bằng **archive indices**; index legacy có dạng chỉ đọc.
- **✓¹ ²**: được hỗ trợ bằng archive indices hoặc **searchable snapshots**.
- **✗**: không tương thích với cluster đích trong ma trận này.

Ma trận thay đổi khi Elastic phát hành phiên bản mới. Trước khi thực hiện production restore, hãy đối chiếu lại tài liệu Snapshot compatibility đúng phiên bản đích đang chạy.

## 6. Cách đọc ma trận: ví dụ thực tế

**Ví dụ A — Index 8.18 restore vào 9.5.7**

Hàng `8.0–8.19`, cột `9.0.0–9.5.7` là ✓. Index có thể được restore như index thông thường nếu snapshot version và các điều kiện restore khác hợp lệ.

**Ví dụ B — Index 6.8 restore vào 8.18**

Hàng `6.8`, cột `8.3–8.19` là ✓¹. Cần archive functionality. Nếu cố restore như index thông thường, thao tác có thể thất bại.

**Ví dụ C — Index 7.17 restore vào 9.5.7**

Hàng `7.2–7.17`, cột `9.0.0–9.5.7` là ✓¹ ². Có thể dùng archive index hoặc searchable snapshot. Đây không đồng nghĩa index được mở như một regular writable index.

**Ví dụ D — Index 8.18 restore về 8.15**

Không có đường restore ngược phiên bản. Index được tạo bởi 8.18 không thể restore vào cluster 8.15, dù cùng major.

## 7. Snapshot 7.17 có thể tương thích nhưng index 6.8 vẫn bị từ chối

Đây là tình huống dễ gây nhầm nhất.

Giả sử cluster Elasticsearch 7.17 chứa:

- `orders-v7`, tạo bởi 7.17.
- `audit-v6`, tạo bởi 6.8.

Cluster 7.17 tạo snapshot `pre-upgrade-717`. Snapshot version 7.17 nhỏ hơn 8.18 nên không vi phạm quy tắc snapshot version.

Tuy nhiên:

- `orders-v7`: hàng 7.2–7.17, cột 8.3–8.19 là ✓, có thể restore như index thông thường.
- `audit-v6`: hàng 6.8, cột 8.3–8.19 là ✓¹, cần archive functionality.

Nếu restore toàn bộ snapshot mà không xử lý index legacy, một index không tương thích có thể làm request restore thất bại. Hãy kiểm kê từng index và tách nhóm restore.

## 8. Archive indices trên Elasticsearch 8 và 9

Archive indices cho phép truy cập dữ liệu cũ trong các trường hợp index creation version không còn được hỗ trợ như regular index.

Đặc điểm chính:

- Dữ liệu được truy cập ở chế độ **read-only**.
- Dùng cho compliance, audit, điều tra hoặc tra cứu lịch sử ít thường xuyên.
- Không hỗ trợ Get API và các write APIs.
- Có thể chạy Search API và Field Capabilities API.
- Query và aggregation chỉ hoạt động trên các field type được hỗ trợ.
- Có thể dùng `_source` để reindex dữ liệu sang một regular index mới.

Trong Elasticsearch 9, archive functionality có thể import các index cũ tạo bởi Elasticsearch 5, 6 hoặc 7. Mapping cũ được chuyển đổi ở mức tốt nhất có thể; nếu không thể tự động import, mapping gốc có thể được lưu trong `_meta` để người vận hành xem và điều chỉnh.

Archive index không phù hợp làm index giao dịch hiện hành. Nếu ứng dụng cần update, delete, Get API hoặc các field/query capabilities đầy đủ, hãy reindex sang regular index.

## 9. Field capabilities của archive indices

Archive indices không bảo đảm toàn bộ mapping cũ có hành vi giống regular index mới. Các field type được tài liệu Elastic liệt kê cho khả năng query thông thường bao gồm:

- Numeric types.
- `boolean`, `ip`, `geo_point`.
- `date` với định dạng hoạt động tương thích.
- `keyword` với normalizer tương thích.
- `text` với giới hạn về scoring; các query trả constant score 1.0.
- Multi-fields, field aliases và object fields.
- Một số metadata fields cơ bản.
- Runtime fields và `_source`.

Mapping cũ được import gần nhất có thể. Nếu mapping không được hỗ trợ hoặc tự động chuyển đổi thất bại, Elasticsearch có thể tạo archive index mà không áp dụng mapping cũ, đồng thời lưu mapping gốc trong `_meta`.

Khi điều tra dữ liệu legacy, kiểm tra mapping và field capabilities thực tế trước khi dựa vào analyzer, normalizer, scoring hoặc aggregation.

## 10. Searchable snapshots cho index legacy

Searchable snapshots cho phép mount dữ liệu từ snapshot repository thành index chỉ đọc có thể tìm kiếm.

Trong ma trận hiện hành, index tạo bởi Elasticsearch 7.x có thể được truy cập trên Elasticsearch 9.x qua searchable snapshots. Đây là một lựa chọn khi cần truy vấn dữ liệu legacy mà không chuyển toàn bộ dữ liệu thành regular index.

Các điểm cần nhớ:

- Searchable snapshots yêu cầu Enterprise license.
- Index được mount ở chế độ read-only.
- Repository chứa snapshot gốc phải được đăng ký và truy cập được.
- Không xóa snapshot gốc khi vẫn còn index đang mount dựa trên snapshot đó.
- Có thể dùng fully mounted hoặc partially mounted tùy mục tiêu lưu trữ và hiệu năng.
- Searchable snapshots không thay thế quy trình backup; snapshot repository vẫn là bản dữ liệu đầy đủ.

Nếu cần sửa document hoặc dùng index như dữ liệu hiện hành, hãy rehydrate searchable snapshot thành regular index hoặc reindex sang index mới.

## 11. Reindex để chuyển dữ liệu legacy thành regular index

Khi archive index hoặc searchable snapshot chỉ cung cấp quyền đọc, có thể tạo index mới trên phiên bản đích và nạp lại document.

Quy trình tổng quát:

1. Restore hoặc mount index legacy trên một cluster có khả năng đọc nó.
2. Xác nhận `_source` được bật và dữ liệu cần thiết có thể đọc.
3. Tạo regular index mới trên cluster đích với mapping/settings đã thiết kế lại.
4. Dùng Reindex from remote hoặc pipeline di chuyển dữ liệu để đọc document từ cluster nguồn và ghi vào index đích.
5. So sánh document count, mẫu dữ liệu, mapping, aggregation và kết quả query.
6. Chuyển alias hoặc ứng dụng sang index mới sau khi xác minh.
7. Giữ snapshot nguồn theo chính sách retention.

Ví dụ tạo index đích trước khi reindex:

```http
PUT /orders-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

Reindex from remote cần `_source` ở index nguồn. Nó có thể mất nhiều thời gian hơn snapshot restore; hãy chạy thử với một tập con để ước lượng thời gian, băng thông và tải cluster.

## 12. Snapshot compatibility không phải upgrade compatibility

Restore snapshot và upgrade cluster là hai quy trình khác nhau.

- **Restore compatibility** trả lời liệu dữ liệu từ snapshot có thể được đưa vào cluster đích hay không.
- **Upgrade path** xác định phiên bản nguồn được phép nâng cấp trực tiếp lên phiên bản đích và các bước chuẩn bị bắt buộc.

Ví dụ, ma trận cho thấy index tạo bởi 8.x có thể restore vào Elasticsearch 9.x. Điều đó không có nghĩa mọi cluster 8.x đều được phép nâng cấp trực tiếp lên mọi bản 9.x.

Theo hướng dẫn nâng cấp hiện hành:

- Nâng cấp major từ 8.x lên 9.1 hoặc mới hơn yêu cầu cluster nguồn ở 8.19.x.
- Với mục tiêu 9.0.x, 8.18.x là đường tương thích được hỗ trợ.
- Trước khi nâng cấp, xử lý index được tạo trước 8.0.0 theo yêu cầu Upgrade Assistant; các index cũ phải được reindex, xóa hoặc archive trước khi nâng cấp lên 9.x.

Không dùng restore snapshot như một cách bỏ qua quy trình nâng cấp hoặc các bước migration bắt buộc.

## 13. Kibana và feature-state compatibility

Elasticsearch có thể chấp nhận một snapshot nhưng Kibana vẫn từ chối khởi động sau khi restore. Kibana áp dụng quy tắc tương thích riêng cho saved objects và system indices.

Ví dụ:

- Snapshot được tạo trên cluster Elasticsearch/Kibana 8.1.
- Restore sang Elasticsearch 9.2 có thể thành công ở tầng Elasticsearch.
- Kibana 9.x có thể không chạy migration nếu `.kibana` và `.kibana_task_manager` được ghi lần cuối bởi phiên bản cũ hơn 8.18.

Để chuyển Kibana state từ 8.x sang 9.x, dùng cluster trung gian:

1. Restore snapshot vào cluster chạy Kibana 8.19.x. Nếu đích là 9.0.x, tài liệu hướng dẫn có thể dùng 8.18.x.
2. Khởi động Kibana và chờ saved object migrations hoàn tất.
3. Tạo snapshot mới từ cluster trung gian đã migrate.
4. Restore snapshot mới sang cluster 9.x.
5. Khởi động Kibana 9.x và chờ migration tiếp theo hoàn tất.

Nếu chỉ cần dữ liệu nghiệp vụ và chấp nhận cấu hình Kibana mới, có thể restore mà không restore feature state `kibana`.

## 14. Feature states và system indices từ Elasticsearch 8.0

Từ Elasticsearch 8.0, system indices và system data streams chỉ được backup/restore thông qua feature states tương ứng. Không restore chúng như regular index.

Feature state chứa dữ liệu và cấu hình mà một Elastic feature sử dụng, ví dụ:

- Security.
- Kibana.
- Fleet.
- Watcher.
- Các feature khác tùy phiên bản.

Liệt kê feature states:

```http
GET /_features
```

Khi restore, dùng tham số `feature_states` để chọn feature cần khôi phục. Ví dụ khái quát:

```http
POST /_snapshot/backup_repo/pre_upgrade/_restore
{
  "include_global_state": false,
  "feature_states": [
    "kibana"
  ]
}
```

Chỉ khôi phục feature state khi có kế hoạch rõ ràng. Security feature state có thể chứa dữ liệu xác thực và phân quyền; Kibana feature state chứa saved objects và dữ liệu quản trị. Restore nhầm vào cluster đang hoạt động có thể ghi đè hoặc làm thay đổi trạng thái ứng dụng.

## 15. Global state có ảnh hưởng đến cluster đích

Snapshot mặc định có thể chứa cluster state gồm persistent cluster settings, index templates, ingest pipelines, ILM policies, stored scripts và feature states (đối với snapshot tạo từ 7.12.0 trở đi).

Khi restore vào cluster có sẵn, tham số `include_global_state` cần được chọn có chủ đích:

- `false`: không thay cluster global state bằng state từ snapshot; đây là mặc định của Restore API.
- `true`: restore global state và các feature states theo quy tắc API; có thể thay thế persistent settings, composable templates, ingest pipelines và ILM policies hiện có.

Ví dụ restore một index nghiệp vụ mà không thay cấu hình cluster:

```http
POST /_snapshot/backup_repo/nightly_2026_11_29/_restore
{
  "indices": "orders-2026",
  "include_global_state": false
}
```

Snapshot không chứa transient cluster settings, registered snapshot repositories, node configuration files hoặc security configuration files. Hãy lưu các cấu hình ngoài snapshot theo quy trình quản lý hạ tầng.

## 16. Kiểm tra snapshot và repository trước restore

Trước tiên, xác nhận repository đã được đăng ký và truy cập được. Restore chỉ chạy trên cluster đang hoạt động và đã bầu được master; global metadata của cluster phải cho phép ghi, không có cluster block ngăn thay đổi metadata. Snapshot chỉ backup các index đang mở; index đã đóng tại thời điểm snapshot sẽ không có dữ liệu trong snapshot để restore.

Cluster đích cũng cần đủ dung lượng cho index/data stream được khôi phục. Nếu restore data stream, chuẩn bị matching index template như mục 19. Khi chuyển repository từ cluster nguồn sang cluster đích, dùng chế độ read-only nếu cluster nguồn vẫn có quyền ghi repository.

```http
GET /_snapshot
```

Liệt kê snapshot:

```http
GET /_snapshot/backup_repo/_all?verbose=false
```

Đọc metadata của một snapshot cụ thể:

```http
GET /_snapshot/backup_repo/pre_upgrade_2026_11_29
```

Kiểm tra các thông tin:

- `version`: phiên bản Elasticsearch tạo snapshot.
- `state`: trạng thái snapshot.
- `indices`: danh sách index trong snapshot.
- `feature_states`: các feature state có trong snapshot.
- `start_time` và `end_time`: khoảng thời gian snapshot được thực hiện.
- Shard counts và failure details.

Nếu cluster nguồn vẫn ghi vào repository, đăng ký repository ở cluster đích dưới dạng read-only. Không để hai cluster cùng ghi vào một repository tại cùng thời điểm; thao tác ngoài Elasticsearch có thể làm hỏng repository.

## 17. Kiểm kê index creation version

Nếu còn truy cập được cluster nguồn, lấy creation version của từng index trước khi snapshot hoặc trước khi nâng cấp:

```http
GET /orders-*/_settings?filter_path=*.settings.index.version.created
```

Kết quả chứa version ID nội bộ trong `index.version.created`. Lưu inventory này cùng snapshot metadata và kế hoạch restore.

Nếu chỉ còn repository snapshot, metadata snapshot cho biết danh sách index và snapshot version nhưng không nên giả định snapshot version là creation version của từng index. Có thể cần restore vào cluster trung gian tương thích để kiểm tra index settings hoặc đọc metadata index.

Tạo bảng inventory:

| Index | Creation version | Loại dữ liệu | Cách phục hồi dự kiến |
|---|---|---|---|
| `orders-2026` | 8.x | Nghiệp vụ hiện hành | Regular restore |
| `orders-2024` | 7.17 | Lịch sử thường tra cứu | Archive hoặc searchable snapshot; reindex nếu cần ghi |
| `audit-legacy` | 6.8 | Audit dài hạn | Archive; reindex nếu cần regular index |

Đây là ví dụ minh họa. Hãy lấy creation version thực tế từ từng index.

## 18. Restore một index và đổi tên để tránh xung đột

Khi cluster đích đã có index cùng tên, restore có thể thất bại. Không restore đè lên một index đang mở.

Một cách an toàn để kiểm tra dữ liệu lịch sử là restore với tên mới:

```http
POST /_snapshot/backup_repo/nightly_2026_11_29/_restore
{
  "indices": "orders-2026",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "recovered-$1"
}
```

Sau đó kiểm tra:

```http
GET /_cat/indices/recovered-*?v
GET /recovered-orders-2026/_count
```

Rename restore hữu ích khi so sánh dữ liệu trước/sau một thay đổi hoặc khôi phục một phần mà không xóa dữ liệu hiện tại.

Nếu muốn restore vào tên index đang tồn tại, index đích phải được đóng và có cùng số primary shards với index trong snapshot. Restore tự mở index sau khi hoàn tất. Hãy dừng indexing hoặc điều phối ghi để tránh ứng dụng tạo lại index trong lúc restore.

## 19. Điều kiện riêng khi restore data stream

Khi restore data stream, snapshot cũng chứa các backing indices của stream.

Trước restore, cluster đích phải có index template phù hợp với data stream và có `data_stream` enabled. Kiểm tra template:

```http
GET /_index_template/*?filter_path=index_templates.name,index_templates.index_template.index_patterns,index_templates.index_template.data_stream
```

Nếu không có template khớp, data stream có thể được restore nhưng không thể rollover hoặc tạo backing index mới đúng cách.

Có thể restore một backing index riêng lẻ, nhưng thao tác này không tự thêm index đó vào data stream đang tồn tại. Việc thêm backing index thủ công cần dùng Modify Data Streams API và phải kiểm tra kỹ thứ tự, generation và write index.

## 20. Searchable snapshot và repository gốc

Khi restore snapshot chứa searchable snapshot index, index được khôi phục dưới dạng searchable snapshot và vẫn tham chiếu đến snapshot gốc.

Trước khi restore:

- Đăng ký repository chứa snapshot gốc.
- Xác nhận snapshot gốc vẫn tồn tại.
- Bảo đảm repository có thể truy cập từ cluster đích.
- Không xóa snapshot hoặc unregister repository khi còn index mounted phụ thuộc vào nó.
- Xác nhận license và node/data tier hỗ trợ searchable snapshots.

Snapshot backup của một searchable snapshot index chủ yếu lưu metadata trỏ đến snapshot gốc, không sao chép toàn bộ data của index mounted. Nếu snapshot gốc không còn, restore searchable snapshot có thể thất bại hoặc dữ liệu không thể phục hồi.

## 21. Chọn chiến lược theo mục tiêu khôi phục

| Mục tiêu | Cách tiếp cận |
|---|---|
| Khôi phục regular index cùng phiên bản hoặc lên phiên bản mới tương thích | Restore trực tiếp index. |
| Khôi phục index legacy chỉ để tra cứu | Dùng archive index nếu ma trận cho phép. |
| Tra cứu dữ liệu 7.x trên Elasticsearch 9.x với dữ liệu đặt trong repository | Dùng searchable snapshot nếu license và deployment hỗ trợ. |
| Cần update/write hoặc full API support cho dữ liệu legacy | Restore/mount trên phiên bản trung gian rồi reindex sang regular index mới. |
| Di chuyển Kibana saved objects qua major version | Dùng cluster trung gian để Kibana chạy migration rồi snapshot lại. |
| Rollback sau upgrade thất bại | Dùng snapshot trước upgrade và khởi động cluster ở phiên bản trước upgrade. |
| Khôi phục toàn bộ cluster sau thảm họa | Chọn global state và feature states theo kế hoạch DR; kiểm tra cấu hình node/repository riêng. |

Không chọn archive hoặc searchable snapshot chỉ vì ma trận có dấu ✓. Hãy dựa trên cách ứng dụng sẽ đọc và sử dụng dữ liệu sau restore.

## 22. Lỗi thường gặp và cách xử lý

| Lỗi hoặc hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Snapshot mới hơn cluster đích | Vi phạm snapshot version compatibility. | Dùng cluster đích cùng phiên bản hoặc mới hơn snapshot source. |
| Một index làm restore thất bại | Index creation version không tương thích. | Đối chiếu hàng/cột ma trận; dùng archive, searchable snapshot hoặc reindex. |
| Snapshot 7.17 có index 6.8 không restore vào 8.18 | Snapshot version hợp lệ nhưng index 6.8 cần archive functionality. | Tách index legacy và dùng archive hoặc chuyển qua cluster trung gian. |
| Index 8.18 không restore vào 8.15 | Không hỗ trợ restore index về phiên bản cũ hơn. | Dùng snapshot/index phù hợp với phiên bản đích; không downgrade bằng restore. |
| Kibana không khởi động sau restore | Saved objects/system indices quá cũ so với Kibana đích. | Restore vào phiên bản Kibana trung gian và hoàn tất migration trước khi snapshot lại. |
| Restore system index bị từ chối | Từ Elasticsearch 8.0, system indices chỉ restore qua feature states. | Chọn feature state tương ứng, không restore như regular index. |
| Data stream không rollover sau restore | Thiếu matching data stream index template. | Restore hoặc tạo template có `data_stream` enabled. |
| Index đích đã tồn tại và đang mở | Restore không ghi đè open index hiện hữu. | Restore với rename; hoặc xử lý index đích theo kế hoạch rồi restore. |
| Searchable snapshot không mount được | Repository gốc không được đăng ký hoặc snapshot gốc không còn. | Đăng ký đúng repository, xác minh snapshot và quyền truy cập. |
| Restore global state làm thay đổi cấu hình hiện tại | `include_global_state: true` thay thế một số cluster settings/templates/pipelines/policies. | Dùng `false` khi chỉ phục hồi dữ liệu; restore global state trong DR có kiểm soát. |
| Reindex từ xa thiếu document | `_source` không được bật hoặc source query không đọc đủ dữ liệu. | Kiểm tra `_source`, query filter, số lượng và kết quả đối soát. |

## 23. Quy trình ra quyết định trước khi restore

Thực hiện theo thứ tự sau:

1. Xác định phiên bản cluster đã tạo snapshot.
2. Xác định phiên bản cluster đích.
3. Nếu đích cũ hơn snapshot, dừng kế hoạch restore và chọn target tương thích.
4. Liệt kê toàn bộ index và feature states trong snapshot.
5. Thu thập creation version của từng index nếu có thể.
6. Đối chiếu từng index với ma trận tương thích.
7. Chia index thành regular restore, archive, searchable snapshot và reindex.
8. Xác định có cần restore feature states hay global state không.
9. Kiểm tra repository, license, quyền, dung lượng và data stream templates.
10. Thử restore trên staging, kiểm tra dữ liệu và ứng dụng.
11. Thực hiện production restore theo thứ tự và kế hoạch rollback đã phê duyệt.
12. Đối soát document count, mapping, alias, template, feature state và kết quả truy vấn.

Lưu lại phiên bản nguồn/đích, snapshot name, repository, danh sách index, creation version, phương thức restore và kết quả kiểm tra. Đây là bằng chứng quan trọng khi diễn tập DR và audit.

## 24. Bài tập thực hành

**Bài 1 — Snapshot version.** Snapshot tạo bởi Elasticsearch 9.2 có thể restore vào cluster 9.1 không?

*Đáp án:* Không. Không thể restore snapshot vào phiên bản Elasticsearch cũ hơn phiên bản tạo snapshot.

**Bài 2 — Index creation version.** Snapshot tạo trên 7.17 có chứa index 6.8. Restore vào 8.18 có tự động thành công cho cả hai index không?

*Đáp án:* Không. Snapshot version có thể tương thích, nhưng index 6.8 cần archive functionality trên 8.18.

**Bài 3 — Ma trận.** Index tạo bởi 8.18 restore vào 9.5.7 theo dạng nào?

*Đáp án:* Regular index restore, nếu snapshot version và các điều kiện khác tương thích.

**Bài 4 — Archive.** Index 6.8 restore vào 9.5.7 có thể được dùng như regular writable index không?

*Đáp án:* Không theo ma trận. Đường hỗ trợ là archive index, chỉ đọc; nếu cần ghi, hãy reindex sang regular index mới.

**Bài 5 — Searchable snapshot.** Index 7.17 có thể truy cập trên Elasticsearch 9.5.7 qua lựa chọn nào?

*Đáp án:* Archive index hoặc searchable snapshot. Searchable snapshots yêu cầu Enterprise license và repository gốc còn khả dụng.

**Bài 6 — Downgrade.** Có thể restore index tạo bởi 8.18 vào cluster 8.15 không?

*Đáp án:* Không. Index không thể restore về phiên bản Elasticsearch cũ hơn.

**Bài 7 — Upgrade path.** Ma trận cho thấy index 8.x có thể restore vào 9.x. Điều này có nghĩa cluster 8.10 được nâng cấp trực tiếp lên 9.5 không?

*Đáp án:* Không. Restore compatibility và supported upgrade path là hai quy tắc khác nhau; nâng cấp lên 9.1+ yêu cầu nguồn 8.19.x theo hướng dẫn hiện hành.

**Bài 8 — Kibana.** Vì sao restore snapshot 8.1 vào Elasticsearch 9.2 có thể thành công nhưng Kibana 9.2 không khởi động?

*Đáp án:* Kibana có quy tắc saved-object migration riêng. Cần restore vào cluster Kibana trung gian tương thích, chạy migration, snapshot lại rồi restore sang 9.x.

**Bài 9 — System indices.** Từ Elasticsearch 8.0, khôi phục system indices bằng cách đưa tên `.kibana` vào `indices` có đúng không?

*Đáp án:* Không. System indices và system data streams phải được khôi phục thông qua feature states.

**Bài 10 — Data stream.** Điều kiện quan trọng nào cần có trước khi restore data stream sang cluster mới?

*Đáp án:* Matching index template có `data_stream` enabled để stream có thể rollover và tạo backing indices.

**Bài 11 — Reindex.** Điều kiện quan trọng ở source khi dùng reindex-from-remote là gì?

*Đáp án:* `_source` phải được bật và dữ liệu cần thiết phải đọc được từ cluster nguồn.

**Bài 12 — Global state.** Khi chỉ muốn restore index nghiệp vụ vào cluster đang hoạt động, nên chọn `include_global_state` thế nào?

*Đáp án:* Thường dùng `false` để không thay cluster settings, templates, pipelines và lifecycle policies hiện có.

## 25. Tài liệu tham khảo

- [Elastic — Snapshot compatibility](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore#snapshot-compatibility): snapshot version rule, index compatibility matrix, archive/searchable snapshots và Kibana compatibility.
- [Elastic — Reading indices from older Elasticsearch versions](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster/reading-indices-from-older-elasticsearch-versions): archive indices, field types, read-only APIs và cách chuyển index legacy.
- [Elastic — Searchable snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots): license, mount options, repository dependency và phục hồi searchable snapshot.
- [Elastic — Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot): restore index/data stream, feature states, rename và global state.
- [Elastic — Restore snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore): request parameters, `include_global_state`, `feature_states`, `indices` và rename options.
- [Elastic — Prepare to upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade): upgrade path 8.x lên 9.x và yêu cầu xử lý index cũ.
- [Elastic — Upgrade Assistant issues](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-upgrade-assistant): index compatibility blockers trước major upgrade.
- [Elastic — Restore from snapshot troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/restore-from-snapshot): quy trình khôi phục index/data stream bị thiếu hoặc hỏng.
- [Elastic — Reindex from remote](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices): chuyển document giữa các cluster và yêu cầu `_source`.

**Ghi nhớ:** Snapshot version chỉ cho biết cluster đích có đọc được snapshot container hay không. Mỗi index còn phải được kiểm tra theo creation version; một snapshot tương thích vẫn có thể chứa index cần archive hoặc searchable snapshot. Feature states như Kibana có quy tắc riêng. Hãy dùng ma trận đúng phiên bản, kiểm kê từng index, phân biệt restore với upgrade path và thử phục hồi trên staging trước khi thao tác production.

