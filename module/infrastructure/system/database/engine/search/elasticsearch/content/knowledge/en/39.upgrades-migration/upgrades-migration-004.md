# Lựa chọn rolling upgrade hoặc chuyển sang cluster mới

Khi nâng cấp Elasticsearch, nhóm vận hành thường phải chọn giữa **rolling upgrade** trên cluster hiện tại và **migration sang cluster mới**. Rolling upgrade thay phiên từng node trong cùng cluster, giữ nguyên endpoint và phần lớn topology. Migration sang cluster mới dựng một môi trường độc lập ở phiên bản đích, chuyển dữ liệu và traffic sang đó theo chiến lược blue-green.

Không có lựa chọn tốt nhất cho mọi hệ thống. Rolling upgrade thường giảm chi phí hạ tầng và tránh phải sao chép toàn bộ dữ liệu, nhưng bị ràng buộc bởi đường nâng cấp được hỗ trợ, khả năng tương thích giữa các phiên bản và capacity trong lúc cluster hoạt động ở trạng thái hỗn hợp. Cluster mới cần thêm tài nguyên và quy trình đồng bộ dữ liệu, nhưng cho phép kiểm thử độc lập, đổi topology, thay cấu hình lớn và rollback bằng cách chuyển endpoint về môi trường cũ nếu dữ liệu đã được đồng bộ phù hợp.

## 1. Phân biệt hai chiến lược

| Tiêu chí | Rolling upgrade | Migration sang cluster mới |
|---|---|---|
| Hạ tầng | Nâng cấp node trên cluster hiện tại | Dựng cluster đích riêng |
| Endpoint ứng dụng | Thường giữ nguyên | Cần chuyển endpoint, service discovery hoặc cấu hình client |
| Dữ liệu | Giữ tại chỗ, không cần copy toàn bộ | Cần snapshot/restore, reindex, CCR, CDC hoặc ETL |
| Downtime | Thường tránh downtime toàn cluster nếu đường nâng cấp hỗ trợ | Có thể gần như không downtime nếu đồng bộ và cutover tốt |
| Capacity | Cần đủ tài nguyên khi một node dừng và shard di chuyển | Cần capacity cho cả cluster cũ và mới trong thời gian chuyển đổi |
| Thay đổi topology | Hạn chế hơn, thường giữ cluster identity/topology | Có thể đổi node type, shard strategy, tier, network và security design |
| Kiểm thử phiên bản đích | Khó cô lập hoàn toàn khỏi workload đang chạy | Có thể chạy test độc lập trên cluster mới |
| Rollback | Không thể đơn giản hạ phiên bản node; thường cần restore hoặc cluster mới | Có thể quay lại cluster cũ nếu vẫn được giữ và dữ liệu mới được đồng bộ |
| Độ phức tạp chính | Quorum, shard allocation, mixed-version compatibility | Data consistency, dual running, catch-up và cutover |

Rolling upgrade phù hợp khi đường nâng cấp được Elasticsearch hỗ trợ, cluster đang khỏe, topology có đủ dư địa và không cần thay đổi lớn về kiến trúc. Chuyển cluster phù hợp khi cần đổi major version trong điều kiện không thể rolling trực tiếp, thay đổi hạ tầng lớn, chuyển vùng/đám mây, tách tenant hoặc muốn kiểm thử môi trường đích độc lập.

```mermaid
flowchart TD
    A[Đánh giá phiên bản nguồn và đích] --> B{Có đường rolling upgrade được hỗ trợ?}
    B -->|Không| C[Chọn cluster mới hoặc bước nâng cấp trung gian]
    B -->|Có| D{Cluster khỏe và đủ capacity?}
    D -->|Không| C
    D -->|Có| E{Có cần đổi topology, security hoặc data layout lớn?}
    E -->|Có| C
    E -->|Không| F[Rolling upgrade]
    C --> G[Dựng cluster đích]
    G --> H[Chuyển dữ liệu và đồng bộ thay đổi]
    H --> I[Validation và cutover]
    F --> J[Kiểm tra từng node và cluster health]
    I --> K[Quan sát và giữ kế hoạch rollback]
    J --> K
```

## 2. Bắt đầu từ compatibility matrix và upgrade path

Trước khi chọn phương án, xác định chính xác:

- Phiên bản Elasticsearch hiện tại trên từng node.
- Phiên bản đích và các phiên bản trung gian bắt buộc.
- Loại nâng cấp: patch, minor hay major.
- Phiên bản Kibana, Java runtime, Java API Client, Logstash, Beats, ingest plugin và plugin bên thứ ba.
- Các tính năng đã deprecated hoặc removed trong phiên bản đích.
- Snapshot version và khả năng restore sang phiên bản đích.
- Điều kiện mixed-version cluster trong giai đoạn rolling.

Đường nâng cấp phụ thuộc phiên bản cụ thể. Không suy luận rằng có thể nhảy trực tiếp từ bất kỳ phiên bản cũ nào sang bản mới nhất. Với major upgrade, có thể phải nâng cấp qua minor cuối của major hiện tại hoặc qua một major trung gian theo ma trận hỗ trợ. Kiểm tra tài liệu upgrade của đúng phiên bản nguồn/đích trước khi lập runbook.

Các nguyên tắc cần giữ:

1. Không hạ cấp node hoặc cluster bằng cách cài lại phiên bản cũ trên data path đã được phiên bản mới ghi dữ liệu.
2. Không để cluster chạy mixed version lâu hơn cửa sổ nâng cấp được hỗ trợ.
3. Không nâng cấp plugin nếu plugin chưa có bản tương thích với Elasticsearch đích.
4. Không giả định REST API, mapping behavior, query semantics hoặc default setting giữ nguyên qua major version.
5. Không dùng snapshot của phiên bản mới để restore vào phiên bản cũ hơn.

Nếu upgrade path yêu cầu một bước trung gian, hãy coi mỗi bước là một release riêng: backup, kiểm tra, nâng cấp, validation rồi mới tiến tiếp.

## 3. Đánh giá cluster trước khi nâng cấp

Một rolling upgrade chỉ an toàn khi cluster có đủ khả năng chịu việc từng node rời khỏi cluster. Trước khi bắt đầu, kiểm tra cluster health, node roles, shard allocation và tài nguyên.

```http
GET _cluster/health
GET _cat/nodes?v&h=name,ip,node.role,master,version,heap.percent,ram.percent,cpu,load_1m
GET _cat/shards?v
GET _cat/allocation?v
GET _cluster/settings?include_defaults=true
```

Các điều kiện thường cần đạt:

- Cluster ở trạng thái green trước khi nâng cấp, trừ khi runbook có ngoại lệ được đánh giá rõ.
- Không có primary shard unassigned hoặc shard failure chưa được xử lý.
- Disk còn đủ dung lượng cho relocation, merge và recovery.
- Không có node đang restart, rolling operation khác hoặc shard relocation bất thường.
- Master-eligible nodes đủ quorum khi một node dừng.
- Data node còn lại đủ CPU, heap, disk và network để nhận tải trong lúc một node offline.
- Replica và allocation awareness được cấu hình phù hợp với topology.
- Snapshot gần nhất đã hoàn tất và có thể truy cập từ repository.

Cluster yellow kéo dài không nên được coi là trạng thái bình thường để bắt đầu upgrade. Nếu replica chưa được gán vì thiếu node hoặc allocation filter, cần hiểu nguyên nhân và giải quyết trước.

## 4. Chuẩn bị chung cho cả hai phương án

Một đợt nâng cấp nên có kế hoạch ứng dụng, dữ liệu, bảo mật và vận hành cùng lúc.

### Backup và khả năng khôi phục

Tạo snapshot bằng repository đã kiểm thử. Kiểm tra snapshot hoàn tất, index được đưa vào snapshot, feature state cần thiết được chọn và quy trình restore đã được thử ở môi trường tương đương.

```http
PUT _snapshot/production-repo/pre-upgrade-2026-11-29?wait_for_completion=true
{
  "indices": "*,-.ds-logs-temp-*",
  "include_global_state": true
}
```

Ví dụ trên chỉ minh họa cách tạo snapshot; pattern index, global state và feature states cần được chọn theo chính sách. Không tự động đưa mọi system index hoặc global state vào một lần restore trên cluster đang có dữ liệu mà chưa hiểu tác động.

Kiểm tra snapshot:

```http
GET _snapshot/production-repo/pre-upgrade-2026-11-29
GET _snapshot/production-repo/_all
```

Snapshot không phải rollback tức thời. Restore có thể cần thời gian đáng kể và một số cấu hình cluster không nằm trong index snapshot. Nếu yêu cầu RTO ngắn, cần thử restore trước hoặc chuẩn bị cluster standby.

### Deprecation và breaking changes

Trước major upgrade:

- Bật và thu thập deprecation logs trong thời gian đủ dài để bao phủ workload thực tế.
- Chạy Upgrade Assistant nếu phiên bản Kibana/Elasticsearch cung cấp.
- Kiểm tra deprecated settings, APIs, query types, mapping types và scripting behavior.
- Kiểm tra index compatibility và các index cần reindex.
- Chạy truy vấn representative trên môi trường thử nghiệm phiên bản đích.

Không chỉ kiểm tra startup thành công. Ứng dụng có thể khởi động nhưng truy vấn, ingest pipeline, security role hoặc dashboard vẫn bị thay đổi hành vi.

### Plugin và client

Lập danh sách plugin theo từng node role và xác nhận phiên bản tương thích. Plugin thường phải được cài đúng phiên bản Elasticsearch trên node; node có plugin thiếu hoặc sai version có thể không khởi động.

Kiểm tra client:

- Java API Client và low-level REST client.
- Spring Data Elasticsearch và Spring Boot BOM.
- Logstash output/input plugin, Beats/Agent và connector.
- Proxy, load balancer, TLS trust store, certificate và API key.
- Công cụ backup, monitoring, alerting và deployment automation.

Kiểm thử client với phiên bản đích trước khi nâng cấp production. Đọc release notes để phát hiện API bị đổi, request parameter bị bỏ hoặc default behavior khác.

## 5. Rolling upgrade: cách hoạt động và điều kiện

Rolling upgrade thay thế từng node trong cluster bằng phiên bản mới trong khi các node còn lại tiếp tục phục vụ. Trong giai đoạn chuyển tiếp, cluster có thể chứa node phiên bản cũ và mới nếu cặp phiên bản đó được hỗ trợ.

Các điều kiện quan trọng:

- Upgrade path cho phép rolling upgrade trực tiếp giữa hai phiên bản.
- Cluster health và shard allocation đủ ổn định.
- Không dừng đồng thời nhiều node đến mức mất master quorum hoặc mất bản sao dữ liệu.
- Các node còn lại có đủ capacity để phục vụ request và phục hồi shard.
- Mọi node có plugin tương thích trước khi khởi động lại.
- Node đã nâng cấp có thể tham gia cluster và giao tiếp với node phiên bản còn lại trong thời gian mixed-version.

Rolling upgrade không có nghĩa là không có ảnh hưởng. Khi một node dừng, shard có thể tạm thời unassigned, replica có thể được phục hồi, request có thể tăng latency và capacity giảm. Cần thực hiện theo một node mỗi lần và chờ cluster ổn định trước khi tiếp tục.

## 6. Runbook rolling upgrade

### Bước 1: Ghi nhận trạng thái ban đầu

Lưu cluster health, node list, shard allocation, cluster settings, plugin list và snapshot ID. Ghi lại các chỉ số baseline như search/indexing latency, throughput, rejected request và JVM heap.

```http
GET _cluster/health
GET _cat/nodes?v
GET _cat/shards?v
GET _nodes/plugins
GET _cluster/settings?include_defaults=true
```

### Bước 2: Giảm rủi ro shard relocation khi dừng node

Trong một số runbook rolling upgrade, có thể tạm đặt allocation về `primaries` để tránh Elasticsearch di chuyển replica không cần thiết trong lúc node dừng:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

Đây là cấu hình tạm thời. Nó không thay thế việc bảo đảm primary shard còn bản sao an toàn và không được để quên sau upgrade. Thực hiện đúng quy trình của phiên bản đích và topology; một số môi trường có thể cần giữ allocation mặc định hoặc điều chỉnh riêng.

### Bước 3: Dừng và nâng cấp một node

Với node được chọn:

1. Thực hiện graceful shutdown theo cơ chế service manager/container orchestrator.
2. Xác nhận node đã rời cluster.
3. Cài phiên bản Elasticsearch đích và plugin tương ứng theo đúng quy trình của nền tảng.
4. Giữ data path và cấu hình node theo hướng dẫn upgrade; không xóa data directory.
5. Khởi động node.
6. Kiểm tra log startup, plugin load, TLS, discovery và node join.

Thứ tự nâng cấp theo node role phải theo tài liệu phiên bản đang dùng. Dù thứ tự nào, tuyệt đối không dừng số master-eligible nodes vượt khả năng duy trì quorum và không dừng nhiều data nodes cùng lúc nếu làm mất shard availability.

### Bước 4: Chờ node tham gia và shard ổn định

```http
GET _cat/nodes?v
GET _cluster/health?wait_for_status=green&timeout=10m
GET _cat/shards?v
```

Xác nhận node chạy đúng version, các shard cần thiết đã active, không có allocation failure mới và request latency trở về mức chấp nhận được. Nếu cluster không phục hồi, dừng rollout và điều tra; không tiếp tục nâng cấp node kế tiếp.

### Bước 5: Khôi phục allocation

Sau khi node trở lại và đã kiểm tra trạng thái, khôi phục allocation nếu đã tạm tắt:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Chờ relocation/recovery hoàn tất và cluster trở về trạng thái mục tiêu trước khi chuyển sang node tiếp theo. Nếu trước đó setting có giá trị persistent khác `all`, hãy khôi phục đúng giá trị cũ thay vì ghi đè tùy tiện.

### Bước 6: Lặp lại cho các node còn lại

Tiếp tục từng node, tuân thủ thứ tự role được hỗ trợ. Sau mỗi node:

- Xác nhận phiên bản và node role.
- Kiểm tra master stability và cluster health.
- Kiểm tra shard allocation/recovery.
- Theo dõi error rate, latency và thread pool rejection.
- Dừng rollout nếu có dấu hiệu cluster suy giảm.

### Bước 7: Kiểm tra sau rolling upgrade

Khi mọi node đã chạy phiên bản đích:

```http
GET _cat/nodes?v&h=name,version,node.role,master
GET _cluster/health
GET _cat/shards?v
GET _nodes/plugins
```

Chạy smoke test search/index/bulk, kiểm tra ingest pipeline, security authentication/authorization, snapshot job, monitoring và ứng dụng. Xác nhận không còn node phiên bản cũ, plugin version đồng bộ và cluster đã trở lại capacity mong muốn.

## 7. Khi nào rolling upgrade không phù hợp?

Chọn cluster mới nếu có một hoặc nhiều điều kiện:

- Upgrade path không hỗ trợ rolling trực tiếp.
- Cần thay đổi lớn về shard count, node role, data tier, storage hoặc network topology.
- Muốn chuyển sang phần cứng, cloud provider, region hoặc security boundary khác.
- Cluster hiện tại không đủ capacity để mất node trong lúc nâng cấp.
- Cần kiểm thử tải và query trên phiên bản mới mà không ảnh hưởng production.
- Cần thay đổi mapping/analyzer diện rộng và muốn reindex có kiểm soát.
- Muốn có môi trường cũ để rollback trong thời gian quan sát.

Cluster mới đòi hỏi quản lý hai môi trường đồng thời. Cần chuẩn bị DNS, TLS certificate, API key, firewall, remote cluster connectivity, snapshot repository, index template, ILM, ingest pipeline và client configuration trước khi chuyển dữ liệu.

## 8. Migration sang cluster mới: mô hình blue-green

Blue-green migration duy trì cluster cũ (blue) và cluster mới (green) trong cùng một khoảng thời gian. Dữ liệu được chuyển sang green, các thay đổi mới tiếp tục được đồng bộ, rồi ứng dụng chuyển traffic sang green.

```mermaid
flowchart TD
    APP[Application] --> BLUE[Blue cluster - current]
    BLUE -->|snapshot / reindex / CCR / CDC| GREEN[Green cluster - target]
    SOURCE[Source of truth / CDC] --> GREEN
    GREEN --> TEST[Validation, load test, security test]
    TEST --> BARRIER[Catch up to cutover watermark]
    BARRIER --> SWITCH[Switch application endpoint]
    SWITCH --> APP2[Application on green]
    BLUE -.->|retained for rollback window| ROLLBACK[Rollback target]
```

Alias chỉ tồn tại trong phạm vi một cluster. Alias `products-read` trên blue không tự chuyển sang green. Khi chuyển cluster, ứng dụng phải đổi endpoint hoặc service discovery/load balancer; trong green cluster vẫn cần tạo alias riêng với cùng tên logic nếu ứng dụng sử dụng alias.

## 9. Chọn phương thức chuyển dữ liệu

| Phương thức | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Snapshot/restore | Muốn chuyển index nhanh và phiên bản snapshot tương thích với cluster đích | Kiểm tra version compatibility, feature states, global state và restore conflict |
| Remote reindex | Cần chuyển document giữa hai cluster và có thể biến đổi dữ liệu | Tạo mapping/settings đích trước; cần catch-up thay đổi mới |
| Cross-cluster replication (CCR) | Cần follower gần realtime trong khi blue vẫn tiếp tục ghi | Cần license/feature support và version compatibility; phải xử lý follow/unfollow và cutover |
| CDC/outbox + bulk writer | Cần kiểm soát event, transform và consistency | Cần durable log, ordering, checkpoint, retry và tombstone |
| Logstash/ETL | Cần pipeline chuyển đổi, enrich hoặc đọc nhiều nguồn | Theo dõi throughput, DLQ và tính lặp an toàn |

Có thể kết hợp snapshot để nạp dữ liệu ban đầu với CDC/CCR để đồng bộ thay đổi sau snapshot. Phương án nên được chọn theo RPO/RTO, dung lượng, tốc độ ghi, khả năng tương thích phiên bản và yêu cầu biến đổi dữ liệu.

### Snapshot và restore

Snapshot là cách hiệu quả để chuyển dữ liệu khi phiên bản nguồn/đích và snapshot format tương thích. Restore không phải công cụ downgrade. Thông thường snapshot được tạo ở phiên bản mới không thể restore về phiên bản cũ; kiểm tra ma trận snapshot compatibility của đúng phiên bản trước khi dùng.

Ví dụ restore một index đã chọn:

```http
POST _snapshot/migration-repo/pre-migration-2026-11-29/_restore
{
  "indices": "products-v1,orders-v1",
  "include_global_state": false,
  "rename_pattern": "(.+)-v1",
  "rename_replacement": "$1-v2"
}
```

Restore có thể xung đột nếu index cùng tên đã tồn tại hoặc index đang mở. Tạo đích sạch hoặc đổi tên phù hợp. `include_global_state: false` giúp tránh ghi đè global configuration trên cluster đã được cấu hình độc lập; feature state cần thiết phải được xem xét riêng theo phiên bản và ứng dụng.

Không giả định snapshot tự chuyển mọi cluster setting, user/role, API key, plugin, keystore, TLS certificate, remote cluster setting hoặc deployment configuration. Chuẩn bị lại các thành phần này theo quy trình bảo mật của cluster mới.

### Remote reindex

Remote reindex cho phép cluster đích đọc document từ cluster nguồn. Tạo index đích và mapping trước, sau đó gọi `_reindex` trên cluster đích:

```http
POST _reindex?wait_for_completion=false
{
  "source": {
    "remote": {
      "host": "https://blue-es.example.internal:9200",
      "username": "migration-reader",
      "password": "${MIGRATION_SECRET}"
    },
    "index": "products-v1",
    "size": 1000
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Placeholder credential chỉ minh họa; không ghi secret vào file, shell history hoặc tài liệu. Dùng secret injection và TLS CA verification. Cấu hình remote reindex allowlist và các giới hạn network theo phiên bản Elasticsearch đang dùng.

Remote reindex chỉ chuyển document theo query; nó không tự chuyển settings, mapping, template, ILM, alias hoặc mọi thay đổi phát sinh sau khi source scan bắt đầu. Sau backfill cần CDC/outbox, CCR hoặc một lần catch-up để đảm bảo destination không bị stale.

### Cross-cluster replication

CCR duy trì follower index trên cluster đích bằng cách theo dõi leader index ở cluster nguồn. Nó phù hợp khi cần đồng bộ gần realtime trong khi cluster cũ vẫn phục vụ ghi.

Trước khi chọn CCR:

- Kiểm tra license và feature availability ở phiên bản triển khai.
- Kiểm tra version compatibility giữa leader/follower theo tài liệu.
- Cấu hình remote cluster connection, TLS và quyền replication tối thiểu.
- Kiểm tra follower lag, shard count và capacity.
- Xác định trình tự pause/unfollow/promote hoặc chuyển follower thành index ghi theo API được hỗ trợ.

CCR sao chép index data theo cơ chế replication; nó không tự thay thế việc triển khai cluster settings, templates, ILM, security configuration, ingest pipeline hoặc client endpoint. Sau cutover, cần có kế hoạch cho write ownership để tránh hai cluster cùng nhận write không có đồng bộ.

### CDC hoặc outbox

CDC/outbox phù hợp khi cần transform dữ liệu, đồng bộ cả delete hoặc kiểm soát event rõ ràng. Cần một watermark nhất quán, durable event log, document ID ổn định, source version, checkpoint và xử lý duplicate. Nếu backfill và CDC chạy song song, dùng buffer/replay hoặc version guard đã kiểm thử để bản snapshot cũ không ghi đè event mới.

## 10. Những thành phần cần chuyển ngoài document

Một cluster mới có thể chứa dữ liệu đúng nhưng ứng dụng vẫn lỗi nếu thiếu cấu hình vận hành. Hãy lập inventory riêng:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Index configuration | Mapping, settings, aliases, templates, component templates | Triển khai từ schema artifact/migration |
| Lifecycle | ILM policy, data stream, rollover alias | Tạo và kiểm thử trước khi ingest |
| Ingest | Ingest pipeline, enrich policy, synonym set | Export/triển khai lại và kiểm tra processor dependency |
| Security | Users, roles, role mappings, API keys, service tokens | Tạo lại qua quy trình bảo mật; không copy secret tùy tiện |
| TLS/network | CA, node certificate, HTTP certificate, firewall, DNS | Cấp certificate cho endpoint mới và kiểm tra SAN/trust chain |
| Cluster settings | Allocation, remote cluster, monitoring, license | So sánh và áp dụng setting tương thích với topology mới |
| Kibana | Saved objects, spaces, data views, dashboards, alert rules | Dùng feature state hoặc export/import phù hợp phiên bản |
| Client/application | Endpoint, credentials, retry, timeout, connection pool | Cập nhật config và kiểm thử trước cutover |
| Observability | Dashboards, alerting, exporters, snapshot monitoring | Kết nối cluster mới vào monitoring trước production |

Không copy nguyên file cấu hình cũ sang cluster mới mà không review. Cluster mới có thể dùng node role, path, discovery, security và setting khác; một số setting không còn tồn tại hoặc đã đổi ý nghĩa.

## 11. Thiết kế cutover và consistency

Trước cutover, phải xác định cluster nào là write authority. Không để hai cluster nhận write độc lập nếu không có cơ chế đồng bộ hai chiều và conflict resolution đã được thiết kế.

Một quy trình cutover thường gồm:

1. Hoàn thành initial snapshot/reindex/CCR vào green.
2. Bắt đầu đồng bộ các thay đổi phát sinh từ blue hoặc source of truth.
3. Chạy validation document count, key sampling, mapping, query và security.
4. Đo lag và xử lý hết lỗi/DLQ.
5. Tạo cutover watermark T1; nếu cần consistency nghiêm ngặt, tạm dừng write ngắn hạn và chờ consumer áp dụng đến T1.
6. Cập nhật endpoint của ứng dụng, secret/config và service discovery sang green.
7. Chạy smoke test đọc/ghi và theo dõi error rate/latency.
8. Chỉ chuyển write authority sau khi xác nhận mọi writer dùng endpoint mới.
9. Giữ blue ở chế độ read-only hoặc không nhận write trong rollback window.

Nếu database ngoài Elasticsearch vẫn là source of truth, cách cutover thường là đổi read endpoint sang green trong khi CDC tiếp tục cập nhật green. Nếu ứng dụng ghi trực tiếp vào Elasticsearch, cần dừng/điều phối writer và chuyển write endpoint đồng bộ; không chỉ thay DNS rồi giả định mọi connection pool đã được làm mới.

## 12. Kiểm thử cluster đích trước khi chuyển traffic

Không chỉ kiểm tra cluster health. Nên chạy bộ kiểm thử đại diện cho ứng dụng:

- Authentication bằng credential của service account thật.
- Authorization cho các index, alias và API cần thiết.
- Search query quan trọng, filter, sort, aggregation, highlighting và pagination.
- Index/update/delete/bulk với document mẫu.
- Ingest pipeline và enrichment.
- Data stream, rollover, ILM và retention.
- Snapshot repository và restore test.
- Client compatibility, timeout, retry và connection pool.
- Throughput/latency dưới tải gần production.
- Failover node, replica allocation và zone awareness.

Kiểm tra dữ liệu:

```http
GET products-v2/_count
GET products-v2/_mapping
GET _cluster/health
GET _cat/shards?v
```

Count bằng nhau không đủ chứng minh dữ liệu đúng. Nên so sánh ID, source version, field quan trọng, checksum theo partition và các query nghiệp vụ. Với reindex có transform, baseline phải áp dụng cùng quy tắc biến đổi.

## 13. Rollback: rolling upgrade và cluster migration khác nhau

### Rollback sau rolling upgrade

Rolling upgrade không có nút “downgrade” an toàn. Sau khi node mới đã ghi dữ liệu theo format/version mới, không cài phiên bản cũ lên cùng data path để quay lại. Nếu cần quay về phiên bản cũ, thường phải tạo cluster tương thích từ snapshot cũ hoặc khôi phục vào môi trường khác, sau đó đồng bộ lại write phát sinh theo một kế hoạch riêng.

Vì vậy, snapshot trước upgrade và restore rehearsal rất quan trọng. Nếu upgrade path có bước trung gian, không bỏ qua snapshot và validation giữa các bước.

### Rollback sau cluster migration

Rollback có thể là chuyển endpoint ứng dụng về blue, nhưng chỉ an toàn khi blue vẫn có trạng thái dữ liệu đủ mới. Nếu green đã nhận write sau cutover mà blue không được đồng bộ, chuyển endpoint ngược có thể làm mất các thay đổi mới hoặc hiển thị dữ liệu cũ.

Các lựa chọn:

- Giữ blue read-only và đồng bộ song song trong rollback window.
- Lưu mọi write sau cutover trong CDC/outbox để replay về blue nếu cần.
- Chỉ cho phép một write authority và có runbook chuyển authority có kiểm soát.
- Xác định rõ RPO chấp nhận được nếu không thể đồng bộ ngược.

Không xóa blue, snapshot cũ hoặc migration log cho đến khi rollback window kết thúc và chủ sở hữu dữ liệu chấp thuận cleanup.

## 14. Rủi ro thường gặp

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Bỏ qua upgrade path | Node không khởi động hoặc cluster không tương thích | Kiểm tra version matrix và intermediate upgrade |
| Rolling khi cluster yellow/red | Mất khả năng chịu lỗi hoặc shard không phục hồi | Xử lý allocation trước khi bắt đầu |
| Dừng nhiều master-eligible nodes | Mất quorum và cluster instability | Nâng cấp từng node, giữ quorum |
| Plugin không tương thích | Node startup failure | Pin và kiểm thử plugin theo target version |
| Không có snapshot đã thử restore | Không có đường khôi phục đáng tin cậy | Snapshot và rehearsal trước production |
| Reindex không catch-up write mới | Green cluster stale | CDC/CCR/buffer replay và watermark |
| Chỉ copy document | Thiếu template, ILM, pipeline, security và alias | Inventory cấu hình ngoài document |
| Restore global state không kiểm soát | Ghi đè cấu hình cluster đích | Chọn global state/feature state có chủ đích |
| Chuyển endpoint nhưng client giữ connection cũ | Một số request tiếp tục đi đến blue | Drain/restart/reload client và kiểm tra endpoint thực tế |
| Rollback endpoint khi blue stale | Mất write mới hoặc đọc dữ liệu cũ | Đồng bộ blue hoặc replay event trước rollback |
| Tăng tải green ngay sau cutover | Cluster mới quá tải do cache lạnh hoặc sizing sai | Warm-up và ramp traffic theo từng bước |

## 15. Ví dụ kế hoạch quyết định

| Tình huống | Phương án ưu tiên để đánh giá | Điều kiện quyết định |
|---|---|---|
| Patch/minor upgrade, cluster khỏe, không đổi topology | Rolling upgrade | Upgrade path hỗ trợ và đủ capacity |
| Major upgrade có đường rolling được hỗ trợ, cluster ổn định | Rolling upgrade có thể phù hợp | Đã xử lý deprecation, plugin và client compatibility |
| Upgrade path không cho phép rolling trực tiếp | Cluster mới hoặc bước nâng cấp trung gian | Chọn theo snapshot/reindex compatibility và downtime |
| Chuyển sang cloud/region khác | Cluster mới | Network, snapshot/CDC throughput và endpoint cutover |
| Đổi shard count hoặc data tier lớn | Cluster mới | Reindex/restore phù hợp và validation capacity |
| Cluster hiện tại không đủ dư địa mất node | Cluster mới | Có đủ capacity chạy blue và green song song |
| Cần rollback nhanh sau cutover | Blue-green | Blue được giữ lại và write được đồng bộ/replay |

## 16. Checklist production

**Trước khi chọn phương án**

- [ ] Ghi nhận version nguồn, version đích và upgrade path được hỗ trợ.
- [ ] Kiểm tra compatibility của plugin, Kibana, client và integration.
- [ ] Xác định RPO/RTO, downtime ghi, capacity và rollback requirement.
- [ ] Kiểm tra cluster health, master quorum, shard allocation và disk.
- [ ] Có snapshot hoàn tất và restore rehearsal.
- [ ] Đã thu thập deprecation logs và xử lý breaking changes.

**Nếu rolling upgrade**

- [ ] Có runbook cho từng node role và thứ tự nâng cấp theo tài liệu phiên bản.
- [ ] Chỉ dừng từng node và giữ master quorum.
- [ ] Có capacity cho relocation/recovery và workload còn lại.
- [ ] Plugin được cài đúng version trước khi node khởi động.
- [ ] Kiểm tra node version, cluster health và shard state sau từng node.
- [ ] Khôi phục allocation settings đúng giá trị ban đầu.
- [ ] Không có node cũ hoặc lỗi chưa xử lý sau rollout.

**Nếu chuyển cluster mới**

- [ ] Green cluster có settings, mapping, templates, ILM, pipelines và security.
- [ ] Phương thức snapshot/reindex/CCR/CDC tương thích với version và license.
- [ ] Initial data và delta changes được đồng bộ đến watermark cutover.
- [ ] Update/delete, duplicate và ordering được xử lý.
- [ ] Đã kiểm tra query, ingest, security, snapshot và performance trên green.
- [ ] Endpoint, certificate, API key và client pool đã sẵn sàng.
- [ ] Write authority được xác định rõ; không có hai writer độc lập.
- [ ] Blue được giữ lại và có cách đồng bộ/replay cho rollback.

**Sau cutover**

- [ ] Smoke test đọc/ghi thành công qua endpoint mới.
- [ ] Theo dõi latency, error rate, rejection, shard health và CDC lag.
- [ ] Xác nhận mọi ứng dụng/worker đã chuyển endpoint.
- [ ] Giữ snapshot, blue cluster và log migration đến hết rollback window.
- [ ] Cleanup chỉ sau khi có xác nhận của chủ sở hữu dữ liệu.

Rolling upgrade phù hợp khi cluster khỏe và phiên bản cho phép nâng cấp từng node trong cùng cluster. Cluster mới phù hợp khi cần thay đổi topology, cô lập kiểm thử hoặc cần đường rollback blue-green rõ ràng. Quyết định phải dựa trên compatibility matrix, RPO/RTO, capacity, cách đồng bộ write và khả năng khôi phục; không nên chọn chỉ dựa trên việc phương án nào có ít bước triển khai hơn.
