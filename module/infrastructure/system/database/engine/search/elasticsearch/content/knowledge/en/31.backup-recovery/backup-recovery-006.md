# Khôi phục cluster state, feature state và thành phần hệ thống

Bài học thuộc chương **Sao lưu và khôi phục** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Khi phục hồi một cluster, chỉ đưa các document trở lại là chưa đủ. Ứng dụng còn phụ thuộc vào index template, ingest pipeline, ILM policy, persistent cluster settings, stored scripts, alias và trạng thái của các tính năng hệ thống như Security hoặc Kibana. Elasticsearch tổ chức những thành phần này thành các phạm vi snapshot khác nhau: dữ liệu index, global cluster state và feature state. Hiểu đúng từng phạm vi giúp chọn đúng phần cần khôi phục, tránh ghi đè cấu hình đang chạy hoặc làm mất trạng thái của thành phần hệ thống.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt dữ liệu index, global cluster state và feature state.
- Xác định thành phần nào được snapshot theo từng phạm vi.
- Lập kế hoạch snapshot để phục hồi dữ liệu ứng dụng và trạng thái hệ thống.
- Khôi phục global cluster state có kiểm soát.
- Khôi phục feature state như Security hoặc Kibana theo đúng quy trình.
- Phục hồi một index riêng lẻ mà không làm thay đổi cấu hình cluster.
- Kiểm tra tương thích phiên bản, xung đột tên và trạng thái sau restore.

## 1. Ba phạm vi cần phân biệt

### 1.1. Dữ liệu index và index metadata

Snapshot của một index chứa dữ liệu shard cùng metadata cần thiết để phục hồi index, chẳng hạn mapping, settings và alias gắn với index đó. Khi restore, Elasticsearch tạo lại các shard từ dữ liệu snapshot và phân bổ chúng theo topology hiện tại.

Ví dụ, index `orders-000123` có thể chứa:

- Document đã được lập chỉ mục.
- Mapping và analyzer được khai báo trong index.
- Index settings như số replica, refresh interval và codec.
- Alias được lưu cùng index metadata.

Các cấu hình cấp cluster như index template, ingest pipeline dùng chung hoặc ILM policy không nên được xem là tự động khôi phục chỉ vì đã restore một index. Chúng thuộc phạm vi cluster state hoặc cần được khôi phục riêng.

### 1.2. Global cluster state

Global cluster state là trạng thái metadata cấp cluster được lưu cùng snapshot khi bật `include_global_state`. Phạm vi này có thể chứa các thành phần như:

- Persistent cluster settings.
- Index template và component template.
- Ingest pipeline.
- ILM policy.
- Stored scripts.
- Các metadata cấp cluster khác được Elasticsearch hỗ trợ trong phiên bản tương ứng.

Global state mô tả cấu hình tại thời điểm snapshot được tạo. Khi khôi phục vào một cluster đang hoạt động, những cấu hình cùng tên có thể bị thay thế bởi phiên bản trong snapshot. Vì vậy, restore global state có phạm vi ảnh hưởng rộng và cần được thực hiện có chủ đích.

Global cluster state không phải ảnh chụp toàn bộ tiến trình đang chạy, trạng thái heap, kết nối mạng, node identity hoặc topology vật lý của cluster. Những thành phần đó phải được tái tạo bằng cấu hình hạ tầng và quy trình vận hành.

### 1.3. Feature state

Feature state là đơn vị snapshot dành cho trạng thái của một tính năng Elasticsearch hoặc thành phần tích hợp. Nó thường bao gồm system index và metadata mà tính năng đó quản lý.

Một số feature state có thể xuất hiện tùy phiên bản, plugin và tính năng đã cài đặt:

| Feature state | Ví dụ trạng thái được quản lý |
|---|---|
| `security` | Người dùng native, role, role mapping, API key và metadata bảo mật được lưu trong security system indices |
| `kibana` | Saved objects, dashboard, data view và trạng thái Kibana được quản lý trong system indices tương ứng |
| `fleet` | Metadata Fleet và trạng thái quản lý agent nếu feature được hỗ trợ |
| Feature state khác | Trạng thái của các tính năng hoặc plugin được phiên bản đang chạy công bố |

Tên feature state và phạm vi dữ liệu có thể thay đổi theo phiên bản. Hãy truy vấn danh sách feature state thực tế trên cluster:

```http
GET /_features
```

Dùng đúng tên mà API trả về khi tạo hoặc khôi phục snapshot. Không suy đoán tên feature state từ tên system index.

Feature state được quản lý theo hợp đồng của tính năng. Khi cần phục hồi Security hoặc Kibana, ưu tiên cơ chế feature state thay vì thao tác trực tiếp với các system index như `.security-*` hay `.kibana_*`. Cách này giúp Elasticsearch xử lý metadata và quy tắc tương thích của thành phần.

### 1.4. So sánh phạm vi

| Phạm vi | Dữ liệu chính | Cách chọn | Rủi ro khi restore |
|---|---|---|---|
| Index data | Document, mapping, settings, alias của index | `indices` | Xung đột tên index và thay đổi dữ liệu ứng dụng |
| Global cluster state | Cấu hình và metadata cấp cluster | `include_global_state` | Ghi đè template, pipeline, ILM và persistent settings |
| Feature state | System indices và metadata của tính năng | `feature_states` | Thay thế trạng thái Security, Kibana hoặc feature tương ứng |

Một snapshot có thể chứa nhiều phạm vi. Khi điều tra sự cố, hãy xác định snapshot có dữ liệu index nào, có global state hay không và có feature state nào trước khi thực hiện restore.

## 2. Thiết kế snapshot cho trạng thái hệ thống

### 2.1. Kiểm tra thành phần cần bảo vệ

Trước khi tạo snapshot, kiểm kê những thành phần cluster đang sử dụng:

- Index và data stream của ứng dụng.
- Index template, component template và dynamic template.
- Ingest pipeline và stored scripts.
- ILM policy và cấu hình data stream.
- Persistent cluster settings.
- Feature state của Security, Kibana và các tính năng khác.
- Alias, lifecycle và các quan hệ mà ứng dụng phụ thuộc.

Có thể thu thập thông tin bằng các API:

```http
GET /_features
GET /_cluster/settings?include_defaults=false
GET /_index_template
GET /_component_template
GET /_ingest/pipeline
GET /_ilm/policy
GET /_cat/indices?v
```

Các API này giúp kiểm kê trạng thái hiện tại và đối chiếu sau khi restore. Chúng không thay thế snapshot, nhưng giúp xác định phạm vi cần bảo vệ và tạo bằng chứng xác minh.

### 2.2. Tạo snapshot dữ liệu ứng dụng

Ví dụ tạo snapshot cho index ứng dụng và không đưa global cluster state hoặc feature state vào snapshot:

```http
PUT /_snapshot/production_repo/orders-data-20261129
{
  "indices": "orders-*",
  "include_global_state": false,
  "feature_states": ["none"]
}
```

Snapshot kiểu này phù hợp khi mục tiêu là phục hồi dữ liệu ứng dụng vào một cluster đã có cấu hình riêng. Khi restore, không kéo theo template, pipeline hoặc trạng thái hệ thống từ cluster nguồn.

### 2.3. Tạo snapshot có global cluster state

Nếu cần lưu cấu hình cấp cluster để phục hồi sau thảm họa, có thể bật `include_global_state`:

```http
PUT /_snapshot/production_repo/cluster-config-20261129
{
  "indices": "orders-*",
  "include_global_state": true
}
```

Global state trong snapshot phản ánh thời điểm tạo snapshot. Nếu template hoặc pipeline được thay đổi sau đó, restore snapshot cũ có thể đưa cấu hình trở lại phiên bản cũ. Hãy lưu lại thời điểm snapshot và quy trình thay đổi cấu hình để có thể đánh giá ảnh hưởng.

### 2.4. Snapshot feature state riêng

Có thể tạo snapshot tập trung vào một hoặc một số feature state mà không lấy global state và index dữ liệu ứng dụng:

```http
PUT /_snapshot/production_repo/system-features-20261129
{
  "indices": [],
  "include_global_state": false,
  "feature_states": ["security", "kibana"]
}
```

Ví dụ trên giả định cluster có công bố cả hai feature state. Nếu API `GET /_features` không trả về một tên, hãy bỏ tên đó hoặc kiểm tra plugin và phiên bản đang triển khai.

Đối với môi trường quan trọng, nên có chính sách snapshot đủ để đáp ứng cả phục hồi dữ liệu ứng dụng lẫn trạng thái hệ thống. Không nên chỉ dựa vào một snapshot dữ liệu index rồi mặc định rằng mọi cấu hình và system index đã được bảo vệ.

## 3. Khôi phục global cluster state

### 3.1. Khi nào cần restore global state?

Restore global state phù hợp khi cluster mới được dựng lại sau thảm họa và cần khôi phục cấu hình cấp cluster từ snapshot. Nó cũng có thể hữu ích khi cần đưa nhiều template, pipeline, ILM policy và persistent settings về một mốc đã biết.

Không nên restore global state chỉ để phục hồi một index bị xóa nhầm. Với trường hợp đó, restore index data và đặt `include_global_state: false` sẽ giảm phạm vi ảnh hưởng.

Trước khi restore global state vào cluster đang hoạt động, hãy kiểm tra:

- Cluster đích có cùng phiên bản hoặc phiên bản tương thích theo quy tắc snapshot restore hay không.
- Có template, pipeline, policy hoặc setting cùng tên nhưng nội dung khác không.
- Các persistent setting trong snapshot có còn phù hợp với topology và phần cứng đích không.
- Có ứng dụng hoặc automation đang ghi đè cấu hình trong lúc restore hay không.
- Có cần lưu lại cấu hình hiện tại để rollback thủ công hay không.

### 3.2. Restore global state

Ví dụ chỉ khôi phục global state từ snapshot và không restore index data hoặc feature state:

```http
POST /_snapshot/production_repo/cluster-config-20261129/_restore?wait_for_completion=true
{
  "indices": [],
  "include_global_state": true,
  "feature_states": ["none"]
}
```

Yêu cầu này dùng snapshot có global state. Sau khi hoàn tất, kiểm tra các cấu hình cấp cluster:

```http
GET /_cluster/settings?include_defaults=false
GET /_index_template
GET /_component_template
GET /_ingest/pipeline
GET /_ilm/policy
```

Đối chiếu tên và nội dung cấu hình với bản kiểm kê hoặc cấu hình chuẩn. Kiểm tra các persistent setting có còn đúng với số node, data tier, disk watermark và chính sách vận hành của cluster đích.

### 3.3. Rủi ro khi đưa global state sang cluster khác

Global state được tạo từ cluster nguồn có thể chứa cấu hình không phù hợp với cluster đích. Ví dụ:

- Persistent setting liên quan đến allocation có thể không phù hợp với data tier mới.
- Template cũ có thể làm index mới được tạo với mapping hoặc shard count không còn mong muốn.
- Ingest pipeline có thể tham chiếu processor hoặc script không tồn tại trong cluster đích.
- ILM policy có thể chuyển index sang tier chưa được triển khai.
- Stored script hoặc cấu hình dùng chung có thể không tương thích với phiên bản ứng dụng.

Vì vậy, với cluster mới, có thể khôi phục index data và chọn lọc cấu hình bằng API hoặc infrastructure-as-code thay vì áp dụng toàn bộ global state. Khi cần khôi phục toàn bộ cấu hình, hãy xem đây là một thay đổi cấp cluster và xác minh từng thành phần sau restore.

## 4. Khôi phục feature state và system components

### 4.1. Vì sao feature state cần quy trình riêng?

System index thường được quản lý bởi Elasticsearch hoặc một tính năng tích hợp. Chúng có thể có mapping, alias, lifecycle và định dạng nội bộ thay đổi theo phiên bản. Việc tự tạo lại hoặc restore trực tiếp system index có thể làm hỏng metadata hoặc tạo trạng thái không nhất quán.

Feature state gom các system index và metadata liên quan thành một đơn vị phục hồi có ý nghĩa. Elasticsearch có thể áp dụng các kiểm tra và xử lý đặc thù của feature khi restore.

Trước khi restore, cần biết:

- Feature state có tồn tại trong snapshot hay không.
- Cluster đích có hỗ trợ feature đó không.
- Phiên bản feature trên cluster đích có tương thích với snapshot không.
- Thành phần dịch vụ có cần dừng hoặc tạm ngưng ghi trong lúc restore không.
- Việc restore sẽ thay thế những dữ liệu hoặc cấu hình nào.

### 4.2. Khôi phục Security feature state

Security feature state có thể chứa thông tin xác thực và phân quyền như native users, roles, role mappings và API keys được lưu trong các system index do Security quản lý.

Ví dụ khôi phục riêng feature state `security`:

```http
POST /_snapshot/production_repo/system-features-20261129/_restore?wait_for_completion=true
{
  "indices": [],
  "include_global_state": false,
  "feature_states": ["security"]
}
```

Restore Security có thể thay thế trạng thái người dùng và quyền hiện tại bằng trạng thái trong snapshot. Trước khi thực hiện:

1. Xác nhận snapshot chứa feature state Security và được tạo từ phiên bản tương thích.
2. Xác định tài khoản quản trị dự phòng và phương thức truy cập cluster đích.
3. Lưu lại kế hoạch truy cập khẩn cấp nếu credentials hiện tại bị thay thế.
4. Điều phối dịch vụ và thao tác restore theo hướng dẫn của phiên bản Elasticsearch đang dùng.
5. Sau restore, kiểm tra xác thực, role, role mapping và API key bằng một tài khoản quản trị đã được xác nhận.

Không dùng restore Security như cách đồng bộ người dùng giữa hai cluster đang hoạt động nếu chưa đánh giá tác động đến API key, service account, token và các thông tin xác thực hiện có.

### 4.3. Khôi phục Kibana feature state

Kibana feature state có thể chứa saved objects, dashboard, visualization, data view, alerting metadata và trạng thái liên quan mà phiên bản Kibana quản lý trong system indices.

Ví dụ khôi phục feature state `kibana`:

```http
POST /_snapshot/production_repo/system-features-20261129/_restore?wait_for_completion=true
{
  "indices": [],
  "include_global_state": false,
  "feature_states": ["kibana"]
}
```

Khi restore Kibana state, cần phối hợp với dịch vụ Kibana để tránh ghi đồng thời vào các system indices. Tùy phiên bản và tính năng đang bật, có thể cần dừng Kibana hoặc thực hiện theo quy trình bảo trì do Elastic hướng dẫn. Sau restore, khởi động lại dịch vụ nếu quy trình yêu cầu và xác minh saved objects, dashboard, data view, alert và quyền truy cập.

Kibana feature state cần tương thích với phiên bản Kibana/Elasticsearch đích. Không dùng snapshot của một phiên bản mới để ghi đè trạng thái của phiên bản cũ hơn.

### 4.4. Các thành phần hệ thống khác

Fleet, ML, Transform hoặc các feature khác có thể quản lý system indices và metadata riêng. Quy trình khôi phục cần dựa trên tên feature state được `GET /_features` công bố và tài liệu tương ứng của phiên bản đang triển khai.

Một số thành phần còn phụ thuộc vào cấu hình ngoài Elasticsearch như agent, connector, credential bên ngoài, model artifact hoặc file cấu hình trên máy chủ. Snapshot feature state không tự động khôi phục những tài nguyên bên ngoài này. Hãy lập danh sách dependency và phục hồi chúng theo quy trình riêng.

### 4.5. Kiểm tra sau khi restore feature state

Sau khi restore, kiểm tra feature state và trạng thái cluster:

```http
GET /_features
GET /_cluster/health
GET /_cat/indices?v
```

Sau đó xác minh từ giao diện hoặc API của thành phần:

- Security: đăng nhập, native user, role, role mapping và API key cần thiết.
- Kibana: saved objects, dashboard, data view và quyền truy cập.
- Fleet: agent enrollment, policy và trạng thái quản lý agent.
- ML hoặc Transform: trạng thái job, configuration và khả năng tiếp tục hoạt động theo quy trình của feature.

Trạng thái cluster `green` chỉ cho biết các shard primary và replica đã được phân bổ theo yêu cầu. Nó không chứng minh mọi saved object, credential hoặc feature workflow đều hoạt động đúng. Cần kiểm tra ở cấp tính năng.

## 5. Khôi phục một index mà không thay đổi trạng thái hệ thống

Khi chỉ cần khôi phục dữ liệu ứng dụng, đặt `include_global_state: false` và không restore feature state. Có thể đổi tên index trong lúc restore để so sánh dữ liệu trước khi chuyển alias.

Ví dụ phục hồi `orders-000123` thành `recovered-orders-000123`:

```http
POST /_snapshot/production_repo/orders-data-20261129/_restore?wait_for_completion=true
{
  "indices": "orders-000123",
  "include_global_state": false,
  "feature_states": ["none"],
  "rename_pattern": "orders-(.+)",
  "rename_replacement": "recovered-orders-$1"
}
```

Sau restore:

1. Kiểm tra index mới đã được tạo và primary shard hoạt động.
2. Đối chiếu document count, mapping, settings và một số truy vấn đại diện.
3. So sánh dữ liệu với index hiện tại hoặc nguồn dữ liệu gốc.
4. Kiểm tra alias và ứng dụng có đang trỏ tới index cũ hay không.
5. Chỉ chuyển alias sau khi xác nhận dữ liệu đã phục hồi đúng.

Ví dụ kiểm tra:

```http
GET /_cat/indices/recovered-orders-000123?v
GET /recovered-orders-000123/_mapping
GET /recovered-orders-000123/_settings
GET /recovered-orders-000123/_count
```

Restore index vào tên khác giúp kiểm chứng mà không ghi đè index đang phục vụ. Nếu index gốc vẫn tồn tại với cùng tên, Elasticsearch sẽ báo xung đột khi restore trực tiếp; cần quyết định rõ có xóa, đóng hoặc đổi tên index hiện tại theo kế hoạch được kiểm soát.

## 6. Quy trình phục hồi cluster sau thảm họa

Một cluster mới cần khôi phục theo thứ tự để dữ liệu, cấu hình và thành phần hệ thống cùng hoạt động.

### Bước 1: Xác định mục tiêu phục hồi

Ghi rõ RPO (mức mất dữ liệu tối đa chấp nhận được) và RTO (thời gian tối đa để dịch vụ hoạt động lại). Xác định snapshot phù hợp, index cần phục hồi, feature state cần thiết và cấu hình cluster phải tái tạo.

### Bước 2: Chuẩn bị cluster đích

Dựng cluster với phiên bản tương thích, node role và data tier phù hợp. Cài đặt plugin cần thiết, cấu hình security, TLS, filesystem và network. Bảo đảm dung lượng đĩa đủ cho dữ liệu restore, replica recovery và segment merge.

Không dùng snapshot để thay thế cấu hình hạ tầng. Snapshot không tự tạo VM, node, disk, network, certificate, secret hoặc plugin trên cluster đích.

### Bước 3: Đăng ký repository và xác minh snapshot

Đăng ký repository trên cluster đích. Nếu cùng một repository được nhiều cluster truy cập, cấu hình cluster restore ở chế độ chỉ đọc để tránh nhiều cluster cùng ghi metadata vào một repository.

Ví dụ với filesystem repository đã được cấu hình và mount trên các node liên quan:

```http
PUT /_snapshot/production_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots",
    "readonly": true
  }
}
```

Kiểm tra repository và snapshot:

```http
POST /_snapshot/production_repo/_verify
GET /_snapshot/production_repo/_all
GET /_snapshot/production_repo/cluster-config-20261129
```

Đường dẫn filesystem ở ví dụ phải được cho phép trong `path.repo` và được mount đúng trên các node đủ điều kiện. Với object storage, dùng repository plugin và credential được cấp theo chính sách bảo mật của hạ tầng.

### Bước 4: Quyết định phạm vi global state và feature state

Nếu cluster đích được dựng mới và cần khôi phục cấu hình cũ, đánh giá việc restore global state. Nếu chỉ cần cấu hình chuẩn của môi trường mới, giữ global state hiện tại và triển khai template, pipeline, ILM policy từ nguồn cấu hình được quản lý.

Chọn rõ feature state cần phục hồi. Không restore toàn bộ feature state nếu chỉ một thành phần bị lỗi hoặc cluster đích có dữ liệu hệ thống mới cần giữ.

### Bước 5: Restore dữ liệu và trạng thái hệ thống

Restore index data, global state và feature state theo kế hoạch. Khi có thể, phục hồi index ứng dụng trước vào tên mới, xác minh dữ liệu rồi mới chuyển alias. Restore feature state trong cửa sổ bảo trì và phối hợp với các dịch vụ phụ thuộc.

Nếu cần restore global state và feature state từ cùng một snapshot, kiểm tra cách chọn phạm vi của API theo phiên bản Elasticsearch đang dùng. Có thể tách thao tác để kiểm soát chính xác phần nào được thay thế.

### Bước 6: Kiểm tra cluster và ứng dụng

Theo dõi shard allocation, recovery và cluster health:

```http
GET /_cluster/health?wait_for_status=yellow&timeout=10m
GET /_cat/recovery?v
GET /_cat/shards?v
GET /_cluster/pending_tasks
```

Sau khi shard sẵn sàng, kiểm tra mapping, settings, alias, template, pipeline, ILM và feature state. Chạy truy vấn nghiệp vụ, kiểm tra quyền truy cập và xác minh tích hợp của ứng dụng.

### Bước 7: Mở lại traffic

Chỉ mở traffic sau khi dữ liệu, quyền truy cập và thành phần phụ thuộc đã được kiểm tra. Theo dõi lỗi ứng dụng, indexing rejection, search latency, shard relocation và hoạt động của các feature trong giai đoạn đầu sau phục hồi.

## 7. Tương thích phiên bản và các giới hạn cần biết

Snapshot là định dạng dữ liệu nội bộ gắn với phiên bản Elasticsearch. Quy tắc restore phụ thuộc vào phiên bản tạo snapshot, phiên bản cluster đích và loại feature state.

Các nguyên tắc vận hành:

- Không restore snapshot của phiên bản mới hơn vào cluster cũ hơn.
- Kiểm tra ma trận tương thích snapshot chính thức trước khi restore qua các phiên bản minor hoặc major.
- Khi nâng cấp major version, dùng quy trình upgrade được hỗ trợ; không coi restore snapshot là cách hạ cấp cluster.
- Plugin hoặc feature state có thể yêu cầu plugin và phiên bản tương thích trên cluster đích.
- Snapshot có thể chứa metadata hoặc system index không còn phù hợp với feature đã thay đổi trong phiên bản mới.
- Restore global state có thể đưa cấu hình cũ trở lại và ảnh hưởng toàn cluster.

Nếu cần chuyển dữ liệu giữa các major version không tương thích, cân nhắc remote reindex, export/import ở cấp ứng dụng hoặc quy trình migration được hỗ trợ thay vì cố restore snapshot không tương thích.

## 8. Những lỗi phục hồi thường gặp

- **Chỉ restore index data rồi mong template và pipeline tự xuất hiện:** kiểm tra global state hoặc triển khai lại cấu hình cấp cluster.
- **Restore global state vào cluster đã có cấu hình mới:** template, pipeline và persistent settings có thể bị thay thế. So sánh trước và sau restore.
- **Bỏ qua feature state:** system component có thể thiếu saved objects, credentials hoặc metadata dù index ứng dụng đã phục hồi.
- **Restore trực tiếp system index:** có thể phá vỡ metadata nội bộ. Dùng feature state hoặc quy trình phục hồi do feature cung cấp.
- **Khôi phục Security mà không chuẩn bị quyền quản trị:** trạng thái user và role cũ có thể thay thế credentials hiện tại. Chuẩn bị tài khoản và phương thức truy cập khẩn cấp.
- **Để Kibana tiếp tục ghi khi restore Kibana state:** có thể tạo xung đột hoặc thay đổi ngoài dự kiến. Phối hợp cửa sổ bảo trì và hướng dẫn của phiên bản.
- **Repository không ở chế độ chỉ đọc trên cluster restore:** nhiều cluster cùng ghi một repository có thể làm metadata snapshot không nhất quán.
- **Chỉ kiểm tra cluster health:** green không chứng minh dashboard, role, API key hay workflow của feature đã hoạt động.
- **Không kiểm tra phiên bản:** snapshot có thể không tương thích với cluster đích hoặc plugin.
- **Mở traffic quá sớm:** ứng dụng có thể gọi pipeline, alias hoặc quyền chưa được khôi phục đầy đủ.

## 9. Bài thực hành

Giả sử cluster production có index `orders-*`, template và pipeline riêng, Security native users, cùng Kibana dashboard. Một sự cố làm mất cluster, nhưng snapshot repository vẫn còn nguyên.

Thực hiện bài lab trên cluster thử nghiệm:

1. Gọi `GET /_features` và ghi lại các feature state có trên cluster nguồn.
2. Tạo snapshot dữ liệu `orders-*` với global state tắt và feature state không bao gồm.
3. Tạo snapshot global state riêng.
4. Tạo snapshot feature state cho Security và Kibana nếu chúng được hỗ trợ.
5. Dựng cluster đích với phiên bản tương thích và đăng ký repository ở chế độ chỉ đọc.
6. Khôi phục index `orders-*` vào tên mới, kiểm tra document count và mapping.
7. Khôi phục global state trong môi trường lab, so sánh template, pipeline và ILM policy trước/sau.
8. Khôi phục riêng Security feature state, kiểm tra user và role.
9. Khôi phục riêng Kibana feature state theo quy trình bảo trì phù hợp, kiểm tra dashboard và saved objects.
10. Ghi lại thời gian từng bước, lỗi phát sinh và tổng thời gian đến khi ứng dụng có thể phục vụ.

Trả lời các câu hỏi:

- Vì sao snapshot index data không đảm bảo khôi phục template và ingest pipeline?
- Khi nào nên đặt `include_global_state: false`?
- Feature state khác system index đơn lẻ như thế nào?
- Vì sao restore Security có thể làm mất quyền truy cập của tài khoản hiện tại?
- Khi nào cần dừng Kibana trước khi restore Kibana feature state?
- Vì sao repository được dùng chung nên đăng ký read-only trên cluster phục hồi?
- Những kiểm tra nào cần hoàn tất trước khi mở traffic?

## 10. Checklist phục hồi cluster state và feature state

- [ ] Đã xác định snapshot, phiên bản nguồn và phiên bản cluster đích.
- [ ] Đã kiểm tra repository và xác minh snapshot có thể đọc được.
- [ ] Đã kiểm kê index data, global state và feature state cần khôi phục.
- [ ] Đã xác định cấu hình global state nào được phép ghi đè.
- [ ] Đã kiểm tra feature state được cluster đích hỗ trợ.
- [ ] Đã chuẩn bị phương thức quản trị khẩn cấp trước khi restore Security.
- [ ] Đã điều phối dịch vụ phụ thuộc như Kibana trong cửa sổ bảo trì.
- [ ] Đã đăng ký repository read-only khi chia sẻ với cluster khác.
- [ ] Đã kiểm tra index conflict và dùng rename khi cần phục hồi song song.
- [ ] Đã xác minh mapping, settings, alias, template, pipeline và ILM.
- [ ] Đã kiểm tra shard recovery, cluster health và pending tasks.
- [ ] Đã xác minh đăng nhập, quyền, dashboard và workflow của từng feature.
- [ ] Đã kiểm tra truy vấn nghiệp vụ và tích hợp ứng dụng trước khi mở traffic.
- [ ] Đã ghi lại RPO, RTO thực tế và các bước cần cải thiện.

Khôi phục cluster state, feature state và thành phần hệ thống cần một kế hoạch theo phạm vi. Index data đưa document trở lại; global state đưa cấu hình cấp cluster về mốc snapshot; feature state phục hồi metadata và system indices của từng tính năng. Khi chọn đúng phạm vi, xác minh tương thích và kiểm tra ở cấp ứng dụng, quá trình phục hồi sẽ có thể kiểm soát được cả dữ liệu lẫn hành vi của cluster.

