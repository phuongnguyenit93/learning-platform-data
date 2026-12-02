# Cross-cluster search và cấu hình remote cluster

Cross-cluster search (CCS) cho phép một cluster Elasticsearch truy vấn dữ liệu đang nằm trên cluster khác mà không phải sao chép toàn bộ index về local. Cluster gửi truy vấn được gọi là **local cluster**; cluster chứa dữ liệu được truy vấn là **remote cluster**. Local cluster mở kết nối đến remote cluster, định danh nó bằng một alias, gửi truy vấn đến các shard phù hợp rồi tổng hợp kết quả để trả về client.

CCS hữu ích khi tổ chức chia dữ liệu theo khu vực, môi trường hoặc nhóm nghiệp vụ nhưng vẫn cần một điểm truy vấn thống nhất. Ví dụ, một cluster analytics có thể tìm log từ cluster production ở nhiều vùng, trong khi dữ liệu vẫn được quản lý tại từng cluster nguồn. Để triển khai an toàn, cần cấu hình remote cluster connection, network transport, TLS, quyền cross-cluster API key, cách xử lý remote cluster không khả dụng và giám sát kết quả tìm kiếm một phần.

## 1. Kiến trúc Cross-cluster search

Trong CCS, client gửi request đến local cluster. Local cluster phân tích tên index có chứa alias remote, gửi phần truy vấn tương ứng đến remote cluster, nhận kết quả và kết hợp với dữ liệu local hoặc các remote cluster khác.

```mermaid
flowchart TD
    C[Search client / Dashboard] --> L[Local Elasticsearch cluster]
    L -->|local index query| LD[Local data shards]
    L -->|remote alias:index query| R1[Remote cluster A]
    L -->|remote alias:index query| R2[Remote cluster B]
    R1 --> A[Remote data shards]
    R2 --> B[Remote data shards]
    LD --> M[Local coordinating node reduce]
    A --> M
    B --> M
    M --> C
```

Local cluster giữ vai trò điều phối và trả response. Document vẫn nằm trên remote cluster; CCS không tạo bản sao index và không thay thế backup hoặc replication. Vì vậy, khi remote cluster mất kết nối, local cluster không thể tự truy vấn dữ liệu đang nằm ở đó.

Các thành phần chính:

| Thành phần | Vai trò |
|---|---|
| Local cluster | Nhận request, xác định remote alias, điều phối truy vấn và tổng hợp kết quả |
| Remote cluster | Lưu index/data stream và thực thi phần truy vấn trên shard của mình |
| Remote cluster alias | Tên logic được dùng trong biểu thức `alias:index-pattern` |
| Remote cluster client node | Node có role `remote_cluster_client`, tham gia duy trì kết nối remote |
| Transport connection | Kênh node-to-node dùng cho remote cluster communication; thường dùng transport port, mặc định `9300` |

Không nhầm transport connection với HTTP endpoint mà ứng dụng dùng để gọi Search API. Client thường gửi HTTP đến local cluster (mặc định port `9200`); local cluster dùng transport protocol để giao tiếp với remote cluster.

## 2. Điều kiện và role cần có

Trước khi cấu hình CCS, xác nhận các điều kiện sau:

- Hai cluster có thể giao tiếp qua transport network và firewall cho phép kết nối cần thiết.
- Cluster name và node identity được cấu hình đúng; remote alias là tên logic duy nhất trong local cluster.
- Local cluster có node mang role `remote_cluster_client` để thiết lập remote connection.
- Transport TLS và cơ chế xác thực giữa hai cluster được cấu hình theo security model của phiên bản Elasticsearch.
- Phiên bản local và remote nằm trong ma trận tương thích Cross-cluster search. Thông thường local cluster phải bằng hoặc mới hơn remote cluster; cần đối chiếu ma trận phiên bản cụ thể trước khi nâng cấp hoặc kết nối cluster khác major.
- User hoặc API key dùng cho CCS chỉ có quyền đọc đúng index/data stream cần truy vấn.

Kiểm tra node roles:

```http
GET _cat/nodes?v&h=name,ip,node.role,master
GET _nodes?filter_path=nodes.*.name,nodes.*.roles
```

Nếu dùng coordinating-only node làm cổng search riêng, node đó cũng cần role `remote_cluster_client` để khởi tạo kết nối remote. Ví dụ cấu hình một coordinating node có remote cluster client role:

```yaml
node.name: es-search-coord-01
node.roles: [ remote_cluster_client ]
```

Node này vẫn thực hiện coordinating role mặc định, nhưng không lưu data shard hoặc giữ master role. Nếu node cần thêm role khác, khai báo các role cần thiết trong cùng danh sách. Trong cluster nhỏ, có thể gán `remote_cluster_client` cho node hiện có thay vì tạo một pool riêng.

Nếu load balancer có thể gửi CCS request đến nhiều coordinating node, hãy bảo đảm mọi node có thể nhận loại request này đều có `remote_cluster_client`, hoặc định tuyến CCS traffic riêng đến một pool đã được cấu hình role đó. Nếu chỉ một số node có role, request đi vào node không có role phù hợp có thể không sử dụng được remote connection như mong đợi.

## 3. Chọn chế độ kết nối: sniff hoặc proxy

Elasticsearch hỗ trợ hai chế độ kết nối remote cluster phổ biến:

| Chế độ | Cách hoạt động | Yêu cầu mạng | Trường hợp phù hợp |
|---|---|---|---|
| `sniff` | Dùng seed node để khám phá các node của remote cluster, sau đó kết nối trực tiếp đến các node phù hợp | Local remote-cluster client node phải truy cập được transport endpoint của các node remote được khám phá | Mạng nội bộ thông suốt giữa các node, ít NAT hoặc firewall phức tạp |
| `proxy` | Gửi kết nối qua một proxy transport chuyên dụng đến remote cluster | Local cluster chỉ cần truy cập proxy endpoint; proxy phải hỗ trợ giao thức remote cluster của Elasticsearch | Mạng phân vùng, NAT, Kubernetes hoặc môi trường không thể mở kết nối trực tiếp đến mọi remote node |

`sniff` là chế độ mặc định trong cấu hình thông thường. `proxy` không phải HTTP reverse proxy thông thường; proxy phải được thiết kế để chuyển tiếp giao thức transport remote cluster của Elasticsearch.

### Sniff mode

Với sniff mode, `seeds` là danh sách địa chỉ transport của một số node remote dùng để bắt đầu khám phá cluster. Sau khi kết nối, local cluster có thể nhận danh sách node phù hợp và mở các kết nối cần thiết. Vì vậy, chỉ mở firewall đến một seed node là chưa đủ nếu các node được khám phá không thể truy cập từ local cluster.

Ví dụ các seed endpoint:

```text
remote-es-01.example.internal:9300
remote-es-02.example.internal:9300
```

Không dùng địa chỉ HTTP `https://...:9200` làm seed. Đây là địa chỉ transport, không phải REST API endpoint.

### Proxy mode

Proxy mode dùng một địa chỉ proxy transport:

```text
ccs-proxy.example.internal:9400
```

Proxy cần chuyển tiếp kết nối đến remote cluster theo giao thức và yêu cầu của Elasticsearch. Hãy kiểm tra phiên bản proxy, khả năng route đến remote nodes, TLS và timeout. Một load balancer HTTP chỉ chuyển tiếp request REST sẽ không đáp ứng yêu cầu này.

## 4. Cấu hình remote cluster bằng Cluster Settings API

Remote cluster có thể được cấu hình động bằng Cluster Settings API. Cách này thuận tiện khi muốn thêm, sửa hoặc gỡ kết nối mà không chỉnh file cấu hình rồi restart node.

Ví dụ thêm remote cluster `logs_eu` bằng sniff mode:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.seeds": [
      "es-eu-remote-01.internal:9300",
      "es-eu-remote-02.internal:9300"
    ],
    "cluster.remote.logs_eu.skip_unavailable": false
  }
}
```

`logs_eu` là alias do local cluster đặt. Alias này sẽ xuất hiện trong tên index khi tìm kiếm, ví dụ `logs_eu:logs-*`. Dùng tên dễ hiểu, ổn định và không trùng alias của remote cluster khác.

Nếu cần khai báo rõ chế độ sniff:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.mode": "sniff",
    "cluster.remote.logs_eu.seeds": [
      "es-eu-remote-01.internal:9300"
    ]
  }
}
```

Với proxy mode:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.archive.mode": "proxy",
    "cluster.remote.archive.proxy_address": "ccs-proxy.internal:9400",
    "cluster.remote.archive.skip_unavailable": true
  }
}
```

Không cấu hình `seeds` và `proxy_address` như hai nguồn kết nối đồng thời cho cùng alias. Chọn một mode phù hợp với topology mạng và giữ các setting nhất quán.

### Persistent và transient settings

`persistent` settings được lưu trong cluster state và còn hiệu lực sau khi cluster restart. `transient` settings chỉ tồn tại tạm thời và có thể bị mất khi cluster restart hoặc khi bị thay thế bởi thay đổi cấu hình khác. Với cấu hình remote cluster production, thường nên dùng `persistent` để tránh mất kết nối sau restart.

Xem setting hiện tại:

```http
GET _cluster/settings?include_defaults=true&flat_settings=true
```

Gỡ một remote cluster khỏi cấu hình bằng cách đặt các setting tương ứng về `null`:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.seeds": null,
    "cluster.remote.logs_eu.mode": null,
    "cluster.remote.logs_eu.skip_unavailable": null
  }
}
```

Nếu alias đang dùng proxy mode, gỡ `cluster.remote.<alias>.proxy_address` thay cho `seeds`. Trước khi xóa cấu hình, xác nhận không còn dashboard, query template hoặc ứng dụng phụ thuộc alias đó.

## 5. Bảo mật remote connection bằng cross-cluster API key

Khi security được bật, remote cluster phải xác thực local cluster trước khi cho phép truy vấn. Với mô hình cross-cluster API key được hỗ trợ ở các phiên bản Elasticsearch hiện đại, API key được tạo trên **remote cluster** và lưu dưới dạng secure setting ở local cluster.

### Bước 1: Tạo API key trên remote cluster

Trên remote cluster, tạo cross-cluster API key với quyền search giới hạn vào index cần chia sẻ:

```http
POST _security/cross_cluster/api_key
{
  "name": "ccs-from-analytics",
  "access": {
    "search": [
      {
        "names": ["logs-*", "metrics-*"]
      }
    ]
  }
}
```

Response trả về thông tin API key, bao gồm giá trị `encoded`. Đây là credential mà local cluster dùng cho remote connection. Hãy lưu giá trị đó ngay vào secret manager hoặc quy trình triển khai bảo mật; không ghi vào Git, ticket hay log.

Quyền trong API key phải giới hạn theo index pattern và hành động cần thiết. Không dùng credential của superuser hoặc API key có quyền rộng cho CCS chỉ đọc.

### Bước 2: Lưu credential trong local Elasticsearch keystore

Trên các node local có role `remote_cluster_client`, thêm secure setting theo alias:

```bash
bin/elasticsearch-keystore add cluster.remote.logs_eu.credentials
```

Khi CLI yêu cầu, nhập giá trị `encoded` nhận từ remote cluster. Secure setting này là dữ liệu riêng của từng node; không giả định Elasticsearch tự đồng bộ file keystore sang các node khác. Hãy dùng automation để phân phối credential tới tất cả node có thể thiết lập remote connection.

Sau khi cập nhật keystore, reload secure settings nếu phiên bản và setting hỗ trợ:

```http
POST _nodes/reload_secure_settings
```

Nếu keystore được bảo vệ bằng password, cung cấp password theo cơ chế an toàn của môi trường. Kiểm tra response của từng node để xác nhận reload thành công.

### Bước 3: Xác minh TLS và quyền truy cập

Transport connection cần được bảo vệ bằng TLS và xác thực theo security configuration của hai cluster. Cấu hình trust CA đúng, certificate SAN khớp với hostname/IP được dùng trong kết nối và đồng bộ thời hạn certificate. Không tắt certificate verification để xử lý lỗi handshake.

Cross-cluster API key giới hạn quyền truy cập dữ liệu; TLS bảo vệ kênh truyền và xác thực endpoint. Hai lớp này bổ sung cho nhau, không thay thế nhau.

Nếu đang dùng mô hình certificate-based remote cluster security của phiên bản cũ, hãy theo đúng tài liệu phiên bản đó và kế hoạch nâng cấp sang mô hình cross-cluster API key khi phù hợp. Không trộn cấu hình của hai mô hình nếu chưa xác định rõ security mode đang được cluster sử dụng.

## 6. Kiểm tra remote cluster connection

Sau khi cấu hình, dùng API remote info để xem trạng thái kết nối:

```http
GET _remote/info
```

Response cung cấp thông tin theo từng alias, thường gồm:

| Trường | Ý nghĩa |
|---|---|
| `connected` | Local cluster đã thiết lập được kết nối remote hay chưa |
| `mode` | Chế độ `sniff` hoặc `proxy` |
| `seeds` | Danh sách seed node nếu dùng sniff mode |
| `proxy_address` | Địa chỉ proxy nếu dùng proxy mode |
| `num_nodes_connected` | Số remote node đang kết nối |
| `skip_unavailable` | Cách xử lý khi remote cluster không khả dụng |

Các trường cụ thể có thể khác theo phiên bản và mode. Nếu `connected` là `false`, kiểm tra network, transport TLS, remote cluster availability, API key và node role trước khi chạy truy vấn nghiệp vụ.

Kiểm tra thêm cluster settings và node roles:

```http
GET _cluster/settings?include_defaults=true&flat_settings=true
GET _cat/nodes?v&h=name,ip,node.role,master
```

Kết nối `connected: true` chỉ chứng minh remote connection đang hoạt động tại thời điểm kiểm tra. Nó không chứng minh mọi index đã được cấp quyền, mapping tương thích hoặc truy vấn sẽ trả về đủ dữ liệu.

## 7. Truy vấn dữ liệu từ remote cluster

Sau khi remote alias được cấu hình, dùng cú pháp `cluster_alias:index_pattern` trong Search API.

Ví dụ tìm log trên remote cluster `logs_eu`:

```http
GET logs_eu:logs-*/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "now-24h"
      }
    }
  },
  "sort": [
    { "@timestamp": "desc" }
  ],
  "size": 20
}
```

Có thể truy vấn local index và remote index trong cùng request:

```http
GET orders-local,logs_eu:logs-*,logs_us:logs-*/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "environment": "production" } },
        { "range": { "@timestamp": { "gte": "now-1d" } } }
      ]
    }
  }
}
```

Có thể tìm trên tất cả remote cluster đã cấu hình bằng wildcard alias khi phù hợp:

```http
GET *:logs-*/_search
{
  "query": {
    "match": {
      "message": "connection timeout"
    }
  }
}
```

Wildcard remote alias có thể mở rộng phạm vi truy vấn đến nhiều cluster. Hãy giới hạn index pattern và quyền API key để tránh truy vấn ngoài dự kiến hoặc tạo tải lớn trên nhiều cluster cùng lúc.

### Minimize round trips

Search API có tham số `ccs_minimize_roundtrips` để điều chỉnh cách local cluster trao đổi với remote cluster:

```http
GET logs_eu:logs-*/_search?ccs_minimize_roundtrips=true
{
  "query": {
    "match_all": {}
  }
}
```

Khi bật, remote cluster có thể thực hiện thêm phần xử lý/fetch ở phía remote để giảm số lượt trao đổi mạng. Khi tắt, local cluster thực hiện quy trình nhiều giai đoạn hơn. Mặc định và trade-off cụ thể phụ thuộc phiên bản; hãy benchmark với query thực tế, số shard, kích thước kết quả và latency giữa các vùng.

## 8. Xử lý remote cluster không khả dụng

Setting `cluster.remote.<alias>.skip_unavailable` xác định local cluster xử lý ra sao khi remote cluster không thể truy cập:

| Giá trị | Hành vi | Khi phù hợp |
|---|---|---|
| `false` | Search request thất bại nếu remote cluster cần thiết không khả dụng | Dữ liệu remote là bắt buộc, không chấp nhận kết quả thiếu |
| `true` | Bỏ qua remote cluster không khả dụng và tiếp tục trả kết quả từ các nguồn còn truy cập được | Dashboard tổng hợp nhiều vùng, chấp nhận kết quả một phần |

Giá trị mặc định thông thường là `false`. Cấu hình cần phản ánh yêu cầu nghiệp vụ, không chỉ mục tiêu giữ request thành công.

Ví dụ bật skip cho remote cluster không bắt buộc:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.skip_unavailable": true
  }
}
```

Khi dùng `skip_unavailable: true`, client phải nhận biết kết quả có thể thiếu dữ liệu. Search response có phần `_clusters` mô tả tổng số cluster, cluster thành công, bị bỏ qua, thất bại hoặc trả kết quả một phần. Ứng dụng nên kiểm tra các trường này cùng `timed_out` và `_shards.failed` trước khi hiển thị kết quả như dữ liệu đầy đủ.

Ví dụ cấu trúc phần `_clusters` có thể có dạng:

```json
{
  "_clusters": {
    "total": 3,
    "successful": 2,
    "skipped": 1,
    "failed": 0
  }
}
```

Đây là response minh họa. Tên trường và số liệu thực tế phụ thuộc tình huống truy vấn và phiên bản. Nếu nghiệp vụ cần dữ liệu đầy đủ từ tất cả vùng, không được bỏ qua cảnh báo `skipped`.

## 9. Mapping, field capability và kết quả tổng hợp

CCS có thể truy vấn nhiều index từ nhiều cluster trong cùng một request. Nếu cùng một field có mapping khác nhau giữa các cluster, truy vấn hoặc aggregation có thể trả kết quả không đồng nhất hoặc thất bại.

Ví dụ `@timestamp` nên có cùng kiểu `date` hoặc `date_nanos` theo thiết kế; `status` nên có cùng kiểu `keyword`; field số dùng cho aggregation cần thống nhất kiểu dữ liệu. Nếu một cluster khai báo `customer_id` là `keyword`, cluster khác lại là `long`, truy vấn term hoặc aggregation trên field đó có thể gây lỗi hoặc cho kết quả khó diễn giải.

Kiểm tra field capabilities trên các index local/remote:

```http
GET logs_eu:logs-*,logs_us:logs-*/_field_caps?fields=@timestamp,status,customer_id
```

Field capabilities API cho biết kiểu field và khả năng search/aggregate trên các index được chọn. Hãy dùng kết quả này để phát hiện mapping conflict trước khi xây dashboard hoặc query template dùng chung.

Một số nguyên tắc:

- Chuẩn hóa mapping template và ingest pipeline giữa các cluster.
- Giữ kiểu dữ liệu, analyzer, normalizer và tên field thống nhất.
- Dùng field `keyword` cho filter/terms aggregation và field số cho phép tính số học.
- Kiểm tra timezone, precision timestamp và cách chuẩn hóa dữ liệu trước khi so sánh kết quả liên vùng.
- Tránh giả định cùng tên field luôn có cùng ngữ nghĩa trên mọi cluster.

## 10. CCS khác gì Cross-cluster replication?

CCS và Cross-cluster replication (CCR) đều liên quan đến nhiều cluster nhưng phục vụ mục tiêu khác nhau:

| Tiêu chí | Cross-cluster search (CCS) | Cross-cluster replication (CCR) |
|---|---|---|
| Mục đích | Truy vấn dữ liệu tại cluster nguồn | Sao chép dữ liệu từ leader index sang follower index |
| Vị trí dữ liệu | Dữ liệu vẫn ở remote cluster | Có bản sao dữ liệu trên cluster follower |
| Cách sử dụng | Search request với `alias:index` | Đọc từ follower index sau khi replication |
| Phụ thuộc kết nối | Cần remote cluster connection khi truy vấn | Cần replication connection để đồng bộ dữ liệu |
| Tình huống phù hợp | Search liên vùng, dashboard tổng hợp | Đọc gần local, disaster recovery hoặc phân phối dữ liệu |

Nếu dashboard cần truy vấn trực tiếp dữ liệu mới nhất tại nhiều vùng và chấp nhận phụ thuộc network, CCS phù hợp. Nếu ứng dụng cần đọc dữ liệu tại local ngay cả khi remote cluster tạm thời mất kết nối, CCR có thể phù hợp hơn vì dữ liệu đã được sao chép trước đó. CCR có độ trễ replication và yêu cầu vận hành riêng; nó không phải cache tức thời.

## 11. Giám sát và xử lý sự cố CCS

Khi truy vấn remote thất bại hoặc chậm, điều tra theo các lớp:

1. **Remote connection:** gọi `GET _remote/info`, xác nhận alias `connected`, mode và số node kết nối.
2. **Node role:** kiểm tra local node có role `remote_cluster_client` và node đó có thể truy cập remote endpoint.
3. **Network:** kiểm tra DNS, route, firewall, NAT, transport port và proxy nếu dùng proxy mode.
4. **TLS:** xác nhận CA trust, certificate validity, SAN/hostname và transport TLS configuration ở cả hai cluster.
5. **Authentication/authorization:** kiểm tra cross-cluster API key, thời hạn và quyền search trên index pattern; xác minh keystore trên mọi node liên quan.
6. **Index và mapping:** xác nhận index/data stream tồn tại, đang mở và field capabilities tương thích.
7. **Remote workload:** kiểm tra shard availability, search thread pool, CPU, heap và search latency trên remote cluster.
8. **Partial response:** kiểm tra `_clusters`, `timed_out`, `_shards.failed` và `skip_unavailable` để xác định dữ liệu nào đã bị bỏ qua.

Các API hỗ trợ chẩn đoán:

```http
GET _remote/info
GET _cluster/settings?include_defaults=true&flat_settings=true
GET _cat/nodes?v&h=name,ip,node.role,master
GET _cluster/health?pretty
GET logs_eu:logs-*/_field_caps?fields=@timestamp,status
```

Nếu `connected` là false, xử lý connection trước khi điều tra query DSL. Nếu connection hoạt động nhưng search báo lỗi authorization, kiểm tra API key và index privileges. Nếu request trả kết quả một phần, không chỉ nhìn số hit; cần xác định remote cluster hoặc shard nào không trả lời.

### Lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Remote alias không xuất hiện trong `_remote/info` | Cấu hình cluster setting chưa được lưu hoặc sai alias | Kiểm tra persistent settings và tên alias |
| `connected: false` | Transport network, TLS, API key hoặc node role có vấn đề | Kiểm tra từng lớp connection và reload secure settings |
| Sniff mode kết nối seed được nhưng sau đó lỗi | Không truy cập được các remote node được khám phá | Mở network path đến các transport endpoint remote hoặc chuyển sang proxy mode phù hợp |
| Proxy mode timeout | Proxy không hỗ trợ transport protocol hoặc route sai | Kiểm tra proxy transport, backend và timeout |
| Search trả `security_exception` | API key thiếu quyền hoặc credential chưa được nạp | Kiểm tra cross-cluster API key và keystore trên các remote client node |
| Search trả thiếu cluster | `skip_unavailable` bật và một remote cluster bị bỏ qua | Kiểm tra `_clusters`, remote info và quyết định nghiệp vụ về partial results |
| Field/aggregation conflict | Mapping khác nhau giữa các cluster | Kiểm tra `_field_caps`, chuẩn hóa mapping và dữ liệu |
| Query chậm dù kết nối ổn định | Remote shard chậm, query fan-out rộng hoặc network latency cao | Giới hạn index pattern, tối ưu query và đo latency từng cluster |

## 12. Checklist triển khai production

- [ ] Xác định local cluster, remote cluster, alias và index pattern được chia sẻ.
- [ ] Xác nhận phiên bản Elasticsearch nằm trong ma trận CCS compatibility.
- [ ] Cấp role `remote_cluster_client` cho các node cần duy trì remote connection.
- [ ] Chọn sniff hoặc proxy mode theo topology và firewall.
- [ ] Mở transport network đúng phạm vi; không dùng HTTP port thay cho transport.
- [ ] Cấu hình TLS, CA trust và certificate hostname validation.
- [ ] Tạo cross-cluster API key trên remote cluster với quyền search tối thiểu.
- [ ] Phân phối secure setting `cluster.remote.<alias>.credentials` đến các node liên quan.
- [ ] Cấu hình `skip_unavailable` theo yêu cầu về dữ liệu đầy đủ hay partial results.
- [ ] Xác minh `_remote/info` và thử search một index đại diện.
- [ ] Kiểm tra `_clusters`, `_shards.failed`, `timed_out` và field capabilities.
- [ ] Theo dõi connection, network latency, remote search load và API key rotation.
- [ ] Có runbook xử lý remote outage và kế hoạch thay credential/certificate.

Cross-cluster search tạo một lớp truy vấn thống nhất trên nhiều cluster, trong khi dữ liệu vẫn được quản lý tại nơi phát sinh. Kết nối remote ổn định, transport TLS, quyền API key tối thiểu, mapping nhất quán và cách xử lý partial result rõ ràng là các điều kiện để CCS hoạt động đáng tin cậy trong production.
