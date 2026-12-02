# Shard allocation, relocation và rebalance trong Elasticsearch

Khi một node rời cluster, một node mới được thêm vào hoặc dung lượng giữa các node mất cân bằng, Elasticsearch phải quyết định shard nào được đặt ở đâu. Quá trình chọn node cho shard gọi là **allocation**; di chuyển shard đang hoạt động sang node khác gọi là **relocation**; phân phối lại shard giữa các node để cluster cân bằng hơn gọi là **rebalancing**.

Ba hoạt động này ảnh hưởng trực tiếp tới độ sẵn sàng, dung lượng, tốc độ phục hồi và hiệu năng tìm kiếm. Elasticsearch tự động thực hiện phần lớn công việc, nhưng người vận hành cần hiểu allocation decider, node attributes, tier preference, disk watermark và các API chẩn đoán để giải thích vì sao shard được đặt hoặc bị từ chối ở một node.

Bài học thuộc chương **Quản trị cluster** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào cách Elasticsearch phân bổ shard, khi nào relocation/rebalance xảy ra, cách điều tra unassigned shard và cách thực hiện thay đổi có kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của primary shard và replica shard trong allocation.
2. Phân biệt allocation, relocation, rebalance và recovery.
3. Đọc trạng thái shard và cluster health.
4. Giải thích các allocation decider thường gặp.
5. Dùng Allocation Explain API để tìm nguyên nhân shard unassigned hoặc không di chuyển.
6. Cấu hình allocation filter, awareness và tier preference.
7. Dùng Cluster Reroute API với dry_run và explain.
8. Hiểu các setting điều khiển allocation, rebalance và recovery concurrency.
9. Xử lý node rời cluster, delayed allocation và disk watermark.
10. Xây dựng quy trình vận hành an toàn, có kiểm tra trước và sau thay đổi.

## 2. Shard allocation là gì?

Elasticsearch chia index thành primary shard. Mỗi primary shard có thể có một hoặc nhiều replica shard. Shard là đơn vị dữ liệu và xử lý mà cluster phân phối lên các data node.

**Allocation** là quyết định đặt một shard copy lên node nào. Việc này xảy ra khi:

- Index mới được tạo.
- Số replica thay đổi.
- Node mới gia nhập cluster.
- Node rời cluster hoặc bị mất kết nối.
- Allocation setting hoặc node attribute thay đổi.
- Shard cần được phục hồi sau lỗi.
- ILM hoặc tier preference thay đổi vị trí lưu trữ mong muốn.

Elasticsearch dùng cluster state và các allocation decider để đánh giá node có hợp lệ hay không. Một node có đủ dung lượng vẫn có thể bị từ chối nếu vi phạm awareness, allocation filter, tier preference hoặc quy tắc không đặt hai bản sao của cùng shard trên một node.

### 2.1. Primary và replica

- **Primary shard** nhận thao tác ghi trước và điều phối replication.
- **Replica shard** là bản sao phục vụ khả năng chịu lỗi và có thể phục vụ search.
- Một shard copy chỉ được đặt trên một node.
- Primary và replica của cùng shard không được đặt trên cùng node.

Ví dụ index có 3 primary và 1 replica:

| Thành phần | Số lượng |
|---|---:|
| Primary shard | 3 |
| Replica mỗi primary | 1 |
| Tổng shard copies | 6 |

Cluster cần đủ node hợp lệ để phân phối các bản sao theo điều kiện allocation. Nếu chỉ có một data node, primary có thể được phân bổ nhưng replica không thể đặt cùng node; cluster health thường ở trạng thái yellow.

### 2.2. Cluster health và allocation

| Health | Ý nghĩa liên quan shard |
|---|---|
| Green | Mọi primary và replica shard đều được phân bổ |
| Yellow | Mọi primary được phân bổ, còn ít nhất một replica chưa được phân bổ |
| Red | Có ít nhất một primary shard chưa được phân bổ |

Yellow không nhất thiết có nghĩa dữ liệu chính bị mất, nhưng mức dự phòng giảm. Red có nghĩa một phần dữ liệu/index không sẵn sàng để phục vụ đầy đủ.

Kiểm tra nhanh:

~~~http
GET /_cluster/health
GET /_cat/health?v
GET /_cat/shards?v
~~~

## 3. Allocation, relocation, rebalance và recovery

Các khái niệm liên quan nhưng không đồng nghĩa:

| Hoạt động | Ý nghĩa | Ví dụ |
|---|---|---|
| Allocation | Chọn node cho shard chưa có node | Tạo index mới |
| Relocation | Di chuyển shard đang ở một node sang node khác | Chuyển shard khỏi node sắp bảo trì |
| Rebalancing | Relocation nhằm phân phối shard cân bằng hơn | Node mới tham gia cluster |
| Recovery | Khôi phục shard copy bằng cách lấy dữ liệu từ nguồn phù hợp | Replica được dựng lại từ primary |

Relocation thường bao gồm recovery dữ liệu trên node đích. Trong lúc chuyển, shard có thể hiển thị trạng thái RELOCATING ở node nguồn và INITIALIZING ở node đích. Sau khi quá trình hoàn tất, shard hoạt động trên node đích.

### 3.1. Vòng đời trạng thái shard

Các trạng thái thường gặp:

- UNASSIGNED: shard chưa được đặt lên node.
- INITIALIZING: shard đang khởi tạo hoặc recovery.
- STARTED: shard đã hoạt động.
- RELOCATING: shard đang được chuyển sang node khác.

Sơ đồ khái quát:

~~~mermaid
stateDiagram-v2
    [*] --> UNASSIGNED
    UNASSIGNED --> INITIALIZING: Allocation / recovery
    INITIALIZING --> STARTED: Recovery complete
    STARTED --> RELOCATING: Move / rebalance / node change
    RELOCATING --> STARTED: Target copy becomes active
    STARTED --> UNASSIGNED: Node loss / shard failure
    RELOCATING --> UNASSIGNED: Relocation cancelled or failed
~~~

Sơ đồ mô tả luồng phổ biến; một shard có thể trải qua các chuyển trạng thái khác tùy nguyên nhân lỗi và loại recovery.

### 3.2. Recovery nguồn nào?

Replica thường được tạo lại bằng cách recovery từ primary. Khi primary mất, Elasticsearch có thể promote một replica đang hoạt động thành primary mới. Với các tình huống cần khôi phục từ snapshot hoặc dữ liệu shard cũ, quy trình sẽ khác.

Không nhầm shard recovery với restore snapshot: recovery là cơ chế nội bộ để tạo shard copy hoạt động; restore là thao tác khôi phục index từ snapshot repository.

## 4. Elasticsearch quyết định node đích như thế nào?

Elasticsearch không chỉ chọn node còn trống nhiều nhất. Allocation decider đánh giá các điều kiện và trả lời có thể allocate, không thể allocate hoặc cần chờ.

Các nhóm điều kiện thường gặp:

- **Disk threshold**: node có vượt ngưỡng dung lượng hay không.
- **Filter**: node có thỏa include, require, exclude hay không.
- **Data tier**: node có thuộc tier mà index ưu tiên hay không.
- **Awareness**: shard copy có vi phạm phân tán theo zone/rack hay không.
- **Same shard**: node đã giữ một copy khác của cùng shard hay chưa.
- **Enablement**: allocation/rebalance có đang bị tắt hoặc giới hạn không.
- **Throttling**: node/cluster có đạt giới hạn recovery đồng thời hay không.
- **Shard limits**: node hoặc cluster có chạm giới hạn shard hay không.

Một shard chỉ được đặt lên node khi các điều kiện bắt buộc đều cho phép. Thay đổi một setting không bảo đảm shard di chuyển nếu còn decider khác từ chối.

## 5. Allocation Explain API

Khi shard unassigned hoặc không được chuyển tới node mong muốn, hãy dùng Allocation Explain trước khi thay đổi setting.

### 5.1. Giải thích một shard unassigned

~~~http
GET /_cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
~~~

Request chỉ rõ index, shard number và đó là primary hay replica. Response thường cho biết:

- current_state: trạng thái hiện tại.
- unassigned_info: lý do shard trở thành unassigned.
- can_allocate: quyết định tổng thể.
- allocate_explanation: mô tả quyết định.
- node_allocation_decisions: quyết định trên từng node.
- deciders: các điều kiện cho phép hoặc từ chối.

Tên và cấu trúc một số field có thể thay đổi theo phiên bản Elasticsearch. Hãy đọc response thực tế của cluster.

### 5.2. Giải thích shard đang hoạt động

Có thể gọi API với index, shard và primary để xem quyết định allocation cho shard đã được phân bổ. Điều này hữu ích khi muốn biết vì sao Elasticsearch không chọn một node cụ thể hoặc vì sao shard chưa rebalance.

~~~http
GET /_cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": true,
  "current_node": "es-data-01"
}
~~~

Không phải mọi response đều có cùng nội dung; với shard đang hoạt động, phần giải thích sẽ tập trung vào allocation/rebalance decision và node candidates.

### 5.3. Đọc decider

Ví dụ response rút gọn có thể cho biết node bị từ chối bởi disk_threshold hoặc filter. Hãy đọc từng decider:

- YES: điều kiện này cho phép.
- NO: điều kiện này từ chối.
- THROTTLE: điều kiện hiện tại yêu cầu chờ.

Một node có nhiều YES nhưng chỉ một NO bắt buộc vẫn không phải node hợp lệ. Một THROTTLE thường có nghĩa hoạt động có thể tiếp tục sau khi tài nguyên/concurrency cho phép.

## 6. Allocation filter theo node attributes

Node có thể khai báo attributes để mô tả zone, rack, storage class hoặc nhóm workload.

Ví dụ cấu hình node:

~~~yaml
node.attr.zone: zone-a
node.attr.storage_class: fast
~~~

Node khác:

~~~yaml
node.attr.zone: zone-b
node.attr.storage_class: capacity
~~~

Index có thể dùng filter để giới hạn node:

~~~http
PUT /orders-2026.11/_settings
{
  "index.routing.allocation.require.storage_class": "fast"
}
~~~

Các nhóm filter:

| Setting | Ý nghĩa |
|---|---|
| index.routing.allocation.require.<attr> | Chỉ node có attribute khớp mới được chọn |
| index.routing.allocation.include.<attr> | Node có giá trị khớp có thể được chọn |
| index.routing.allocation.exclude.<attr> | Loại node có giá trị khớp |

Ví dụ loại một node cụ thể:

~~~http
PUT /orders-2026.11/_settings
{
  "index.routing.allocation.exclude._name": "es-data-03"
}
~~~

Sau khi áp dụng filter, shard có thể relocation để thỏa điều kiện mới. Nếu filter không còn node nào phù hợp, shard có thể unassigned. Luôn chạy Allocation Explain sau khi thay đổi.

### 6.1. Xóa filter

Có thể đặt giá trị filter thành null để xóa điều kiện tương ứng:

~~~http
PUT /orders-2026.11/_settings
{
  "index.routing.allocation.require.storage_class": null,
  "index.routing.allocation.exclude._name": null
}
~~~

Chỉ xóa các filter do chính quy trình của bạn quản lý. Một filter khác có thể đang phục vụ ràng buộc topology hoặc compliance.

## 7. Allocation awareness và forced awareness

Awareness giúp Elasticsearch phân tán shard copies giữa các failure domain như availability zone hoặc rack. Mục tiêu là tránh primary và replica cùng phụ thuộc vào một vùng hạ tầng.

### 7.1. Bật awareness theo zone

Node khai báo:

~~~yaml
node.attr.zone: zone-a
~~~

Node thuộc zone khác:

~~~yaml
node.attr.zone: zone-b
~~~

Cluster setting:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
~~~

Elasticsearch dùng giá trị zone để phân phối shard copies. Khi có đủ zone và node, primary/replica được đặt tách biệt theo awareness.

### 7.2. Forced awareness

Forced awareness khai báo các giá trị topology dự kiến:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
~~~

Nếu một zone bị mất, forced awareness có thể giữ replica ở trạng thái unassigned thay vì đặt thêm shard copies vào zone còn lại. Điều này giữ nguyên mục tiêu chịu lỗi theo zone nhưng làm cluster yellow cho đến khi zone quay lại hoặc cấu hình được thay đổi.

Hãy lựa chọn giữa khả năng tiếp tục phục vụ với nhiều bản sao trong một zone và yêu cầu không đặt các bản sao cùng failure domain. Đây là quyết định availability và resilience, không chỉ là tối ưu cân bằng.

## 8. Data tier và tier preference trong allocation

Elasticsearch có các data tier tiêu chuẩn như hot, warm, cold, frozen và content. Node tham gia tier bằng roles tương ứng, ví dụ data_hot, data_warm hoặc data_content.

Index setting:

**index.routing.allocation.include._tier_preference**

Ví dụ:

~~~http
PUT /logs-000123/_settings
{
  "index.routing.allocation.include._tier_preference": "data_warm,data_hot"
}
~~~

Shard ưu tiên warm tier và có thể fallback về hot theo danh sách. Tuy nhiên tier preference không vượt qua disk threshold, awareness hoặc allocation filters khác.

Với index do ILM quản lý, ILM có thể tự cập nhật tier preference theo phase. Tránh sửa thủ công setting này nếu lifecycle policy đang là nguồn điều khiển chính.

## 9. Relocation thủ công bằng Cluster Reroute API

Cluster Reroute API cho phép yêu cầu di chuyển hoặc điều chỉnh allocation của shard. Đây là công cụ vận hành có tác động trực tiếp; cần kiểm tra bằng dry_run và explain trước khi áp dụng.

### 9.1. Xem trước một lần move

Ví dụ muốn chuyển shard 0 của index orders từ node es-data-01 sang node es-data-02:

~~~http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "move": {
        "index": "orders",
        "shard": 0,
        "from_node": "es-data-01",
        "to_node": "es-data-02"
      }
    }
  ]
}
~~~

dry_run=true yêu cầu Elasticsearch mô phỏng thay đổi và trả kết quả giải thích mà không áp dụng routing change. Đọc response để xác nhận node đích được chấp nhận.

### 9.2. Thực hiện relocation

Sau khi kiểm tra dry run và xác nhận node đích hợp lệ, gửi cùng command mà không có dry_run=true:

~~~http
POST /_cluster/reroute?explain=true
{
  "commands": [
    {
      "move": {
        "index": "orders",
        "shard": 0,
        "from_node": "es-data-01",
        "to_node": "es-data-02"
      }
    }
  ]
}
~~~

Elasticsearch bắt đầu relocation nếu command hợp lệ và allocation decider cho phép. Lệnh được chấp nhận không có nghĩa relocation đã hoàn tất; theo dõi shard state và recovery cho tới khi shard STARTED ở node đích.

### 9.3. Hủy relocation của replica

Nếu replica shard đang relocation và cần hủy quá trình, có thể dùng cancel command cho shard trên node nguồn. Ví dụ đặt allow_primary=false để xác nhận command không hủy primary:

~~~http
POST /_cluster/reroute
{
  "commands": [
    {
      "cancel": {
        "index": "orders",
        "shard": 0,
        "node": "es-data-01",
        "allow_primary": false
      }
    }
  ]
}
~~~

Hãy xác nhận shard đang ở trạng thái relocation và node được chỉ định đúng. Không hủy recovery chỉ vì trạng thái INITIALIZING xuất hiện trong thời gian ngắn.

### 9.4. Manual reroute không thay thế allocation policy

Manual reroute hữu ích cho thao tác có chủ đích, nhưng nếu allocation filter hoặc tier preference vẫn yêu cầu vị trí cũ, shard có thể bị di chuyển lại hoặc command bị từ chối. Hãy sửa nguyên nhân ở policy/setting trước khi thực hiện move dài hạn.

## 10. Allocate replica và các lệnh recovery đặc biệt

Cluster Reroute API có các command phục vụ tình huống shard unassigned. Chỉ sử dụng khi hiểu rõ dữ liệu nguồn và rủi ro.

### 10.1. Allocate replica

Nếu replica unassigned và cần chỉ định node đích:

~~~http
POST /_cluster/reroute?dry_run=true&explain=true
{
  "commands": [
    {
      "allocate_replica": {
        "index": "orders",
        "shard": 0,
        "node": "es-data-02"
      }
    }
  ]
}
~~~

Lệnh chỉ thành công nếu node thỏa các allocation decider và có thể tạo replica từ primary hợp lệ. Trong vận hành thường ngày, để Elasticsearch tự allocation thường an toàn và đơn giản hơn.

### 10.2. Stale primary và empty primary

Các command allocate_stale_primary và allocate_empty_primary có thể làm mất dữ liệu nếu chọn sai nguồn hoặc chấp nhận tạo primary rỗng. Chúng thường chỉ xuất hiện trong quy trình khôi phục sự cố đặc biệt khi không còn primary/replica phù hợp.

Không dùng các lệnh này để sửa trạng thái red một cách nhanh chóng. Trước tiên cần kiểm tra snapshot, bản shard còn lại, node data path và phương án khôi phục. Tham số accept_data_loss là xác nhận rủi ro mất dữ liệu, không phải một bước kiểm tra kỹ thuật.

## 11. Rebalancing tự động

Sau khi allocation hợp lệ, Elasticsearch có thể rebalance shard để phân phối tải giữa các node. Rebalance không chỉ dựa trên số shard; thuật toán cân bằng xem xét nhiều yếu tố như index, shard count, node và các điều kiện allocation.

Các tình huống thường kích hoạt rebalance:

- Thêm node data mới.
- Xóa hoặc tắt node.
- Thay đổi replica count.
- Thay đổi allocation filter/tier preference.
- Shard allocation sau recovery làm phân bố mất cân bằng.

### 11.1. Rebalance không nhất thiết làm số shard mỗi node bằng nhau tuyệt đối

Shard có kích thước khác nhau và index có replica khác nhau. Hai node cùng giữ 10 shard có thể có dung lượng và tải rất khác. Elasticsearch tối ưu theo thuật toán và các setting hiện hành, không bảo đảm mọi node có cùng số shard hoặc cùng byte dữ liệu.

Nếu workload có shard nóng bất thường, cần xem indexing/search load, shard size và query distribution. Chỉ đếm shard không đủ để kết luận cluster cân bằng.

### 11.2. Node mới tham gia

Khi thêm node, Elasticsearch có thể chuyển shard tới node mới để cải thiện phân bố. Quá trình cần network và disk I/O, nên có thể kéo dài tùy kích thước shard và recovery throughput.

Không cần tự move tất cả shard bằng tay ngay sau khi thêm node. Trước tiên kiểm tra allocation/rebalance tự động và chỉ can thiệp nếu có lý do vận hành cụ thể.

## 12. Các setting điều khiển allocation và rebalance

Một số cluster setting thường dùng:

| Setting | Vai trò |
|---|---|
| cluster.routing.allocation.enable | Bật/tắt allocation theo loại shard |
| cluster.routing.rebalance.enable | Bật/tắt rebalance |
| cluster.routing.allocation.allow_rebalance | Điều kiện cluster được phép rebalance |
| cluster.routing.allocation.cluster_concurrent_rebalance | Giới hạn số rebalance đồng thời ở cấp cluster |
| cluster.routing.allocation.node_concurrent_incoming_recoveries | Giới hạn recovery đi vào node |
| cluster.routing.allocation.node_concurrent_outgoing_recoveries | Giới hạn recovery đi ra node |
| cluster.routing.allocation.node_concurrent_recoveries | Giới hạn recovery đồng thời trên node theo setting tương ứng |
| cluster.routing.allocation.disk.threshold_enabled | Bật/tắt disk allocation decider |

Tên setting, default và phạm vi áp dụng có thể thay đổi theo phiên bản. Hãy kiểm tra cluster settings và tài liệu của phiên bản đang chạy trước khi điều chỉnh.

### 12.1. Allocation enable

Các giá trị thường gặp của cluster.routing.allocation.enable:

- all: cho phép allocation mọi shard.
- primaries: chỉ cho phép primary allocation.
- new_primaries: chỉ cho phép primary shard mới được tạo.
- none: tắt allocation.

Ví dụ:

~~~http
PUT /_cluster/settings
{
  "transient": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
~~~

Đây là setting có ảnh hưởng lớn. Không để none hoặc primaries kéo dài ngoài maintenance window vì replica có thể không được phục hồi và cluster mất khả năng tự cân bằng.

### 12.2. Rebalance enable

~~~http
PUT /_cluster/settings
{
  "transient": {
    "cluster.routing.rebalance.enable": "all"
  }
}
~~~

Các giá trị cho phép giới hạn rebalance theo tất cả shard, primary hoặc replica, hoặc tắt rebalance. Chỉ thay đổi khi có mục tiêu rõ ràng; allocation và recovery vẫn có thể bị điều khiển bởi các setting khác.

### 12.3. Allow rebalance

cluster.routing.allocation.allow_rebalance xác định khi nào cluster đủ điều kiện để bắt đầu rebalance, chẳng hạn luôn cho phép hoặc chờ primary/all shard active. Setting này giúp tránh rebalance khi cluster vẫn đang phục hồi.

### 12.4. Recovery concurrency

Tăng số recovery đồng thời có thể rút ngắn thời gian di chuyển trong một số workload nhưng cũng tăng áp lực lên disk, network và CPU. Giảm concurrency có thể làm relocation chậm hơn nhưng giữ tài nguyên cho ingest/search.

Hãy đo recovery throughput, search latency và node resource trước khi thay đổi. Không tăng mọi giới hạn cùng lúc.

## 13. Disk threshold và watermark

Disk threshold decider ngăn allocation tới node gần đầy hoặc đã vượt ngưỡng dung lượng. Elasticsearch có các mức watermark như low, high và flood stage; từng mức có tác động khác nhau tới allocation và index write.

Khái quát:

- Low watermark: hạn chế đưa shard mới vào node có disk usage cao.
- High watermark: có thể kích hoạt relocation shard ra khỏi node.
- Flood-stage watermark: có thể áp dụng read-only block cho index có shard trên node vượt ngưỡng nhằm bảo vệ node khỏi hết disk.

Các giá trị mặc định và cách tính phụ thuộc phiên bản/cấu hình, bao gồm phần trăm dung lượng hoặc ngưỡng byte. Không giả định một con số cụ thể nếu chưa đọc cluster settings.

Kiểm tra:

~~~http
GET /_cat/allocation?v
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Nếu node vượt watermark:

1. Xác định index/shard chiếm dung lượng.
2. Kiểm tra node trong cùng tier có đủ headroom không.
3. Xem allocation explain và disk decider.
4. Mở rộng storage/node hoặc điều chỉnh retention.
5. Chỉ gỡ read-only block sau khi disk usage đã về mức an toàn và nguyên nhân được xử lý.

Không hạ watermark để che tình trạng hết dung lượng. Nếu disk đầy, relocation có thể cần thêm dung lượng tạm thời và network.

## 14. Delayed allocation khi node rời cluster

Khi một node rời cluster, replica shard trên node đó có thể trở thành unassigned. Elasticsearch có thể trì hoãn việc tạo lại replica trong một khoảng thời gian để node có cơ hội quay lại.

Điều này tránh recovery lớn không cần thiết nếu node chỉ mất kết nối tạm thời. Nếu node quay lại trong thời gian delay, shard có thể được dùng lại thay vì phải copy lại từ primary.

Index setting:

~~~http
PUT /logs-000123/_settings
{
  "index.unassigned.node_left.delayed_timeout": "5m"
}
~~~

Setting áp dụng cho trường hợp shard unassigned do node rời cluster. Thời gian chờ quá dài làm giảm thời gian replica được tái tạo; quá ngắn có thể gây recovery không cần thiết khi node chập chờn.

Delayed allocation không trì hoãn mọi loại unassigned shard. Hãy đọc unassigned_info.reason và Allocation Explain để xác định có áp dụng hay không.

## 15. Quy trình xử lý node rời cluster

Khi node mất kết nối:

1. Kiểm tra cluster health và node list.
2. Xác định node mất hẳn hay chỉ tạm thời.
3. Kiểm tra shard trên node bị ảnh hưởng.
4. Đọc unassigned reason và delayed allocation status.
5. Xác nhận các primary/replica còn lại có bản dữ liệu hợp lệ.
6. Chờ node quay lại nếu đây là sự cố mạng ngắn và delay phù hợp.
7. Nếu node không thể quay lại, để Elasticsearch recovery shard từ bản sao hợp lệ.
8. Theo dõi recovery và disk/network trên node nguồn/đích.
9. Xác nhận cluster health trở lại trạng thái mong muốn.

Không xóa data path của node mất kết nối hoặc ép allocate empty primary khi chưa xác định tình trạng dữ liệu và snapshot. Node có thể còn bản shard mới nhất.

## 16. Theo dõi relocation và recovery

Các API hữu ích:

~~~http
GET /_cat/recovery?v
GET /_cat/shards?v
GET /_cat/nodes?v
GET /_cluster/health
~~~

cat recovery giúp xem recovery đang chạy, nguồn/đích và tiến độ. cat shards cho biết shard đang ở node nào và trạng thái hiện tại.

Có thể xem chi tiết recovery của index:

~~~http
GET /orders/_recovery?human=true&detailed=true
~~~

Theo dõi:

- Stage recovery.
- Bytes/files đã phục hồi và còn lại.
- Thời gian recovery.
- Node nguồn/đích.
- Disk I/O, network và search/index latency trong thời gian chuyển.

Relocation đã được chấp nhận không có nghĩa shard đã sẵn sàng trên node mới. Chỉ xác nhận hoàn tất khi shard state và node placement phản ánh trạng thái mới.

## 17. Quy trình bảo trì node

Khi cần bảo trì một data node, có thể loại node khỏi allocation để shard được chuyển đi trước khi dừng node.

Ví dụ loại node khỏi allocation bằng cluster reroute exclusion:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": "es-data-03"
  }
}
~~~

Theo dõi cat shards, cat recovery và Allocation Explain cho tới khi shard cần di chuyển đã rời node. Sau đó thực hiện maintenance theo quy trình hạ tầng.

Khi node trở lại và sẵn sàng nhận shard, xóa exclusion:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.exclude._name": null
  }
}
~~~

Nếu node attribute hoặc index-level filter khác vẫn loại node, xóa cluster exclusion không đủ để shard quay lại. Kiểm tra mọi allocation constraint trước khi kết luận.

## 18. Kiểm tra cấu hình và chẩn đoán tổng thể

Một vòng kiểm tra vận hành có thể dùng:

~~~http
GET /_cluster/health
GET /_cat/nodes?v&h=name,node.role,heap.percent,disk.used_percent
GET /_cat/allocation?v
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Khi có shard bất thường:

1. Xác định index, shard number và primary/replica.
2. Xem trạng thái shard và unassigned reason.
3. Gọi Allocation Explain.
4. Đối chiếu node roles, attributes và tier preference.
5. Kiểm tra disk watermark và shard limits.
6. Kiểm tra awareness/filter và allocation enable.
7. Chọn thay đổi nhỏ nhất để xử lý nguyên nhân.
8. Dry run reroute nếu cần move thủ công.
9. Theo dõi recovery và health sau thay đổi.

## 19. Tích hợp Java API Client và Spring Data Elasticsearch

Ứng dụng nghiệp vụ thường không nên tự điều phối shard. Allocation, relocation và rebalance là trách nhiệm của Elasticsearch cluster và công cụ vận hành. Ứng dụng nên ghi/search qua index, alias hoặc data stream; cluster quản lý shard placement dựa trên policy.

Java API Client có thể đọc cluster health để phục vụ health check hoặc dashboard vận hành:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.cluster.HealthResponse;
import java.io.IOException;

public class ClusterHealthService {
    private final ElasticsearchClient client;

    public ClusterHealthService(ElasticsearchClient client) {
        this.client = client;
    }

    public HealthResponse health() throws IOException {
        return client.cluster().health();
    }
}
~~~

Để gọi Allocation Explain hoặc Cluster Reroute API, dùng API tương ứng trong Java API Client của phiên bản đang sử dụng hoặc gửi REST request qua transport phù hợp. Không tự dựng request reroute từ dữ liệu client chưa được xác minh.

Với Spring Data Elasticsearch, repository và ElasticsearchOperations phục vụ CRUD/search; cluster administration thường được tách sang service vận hành có quyền riêng. Không cấp quyền reroute hoặc thay đổi cluster settings cho tài khoản ứng dụng chỉ để thực hiện thao tác tìm kiếm/ghi dữ liệu thông thường.

## 20. Nguyên tắc vận hành an toàn

- Chẩn đoán bằng Allocation Explain trước khi đổi setting.
- Dùng dry_run=true cho Cluster Reroute khi có thể.
- Thực hiện từng thay đổi nhỏ và ghi lại lý do.
- Không tắt allocation/rebalance kéo dài.
- Không giảm replica nếu chưa đánh giá mức chịu lỗi.
- Không dùng allocate_stale_primary/allocate_empty_primary như cách sửa nhanh.
- Theo dõi disk watermark, recovery và cluster health sau thay đổi.
- Phối hợp tier preference với ILM, không sửa thủ công mâu thuẫn.
- Dùng quyền quản trị riêng cho thao tác cluster.
- Lưu lại cấu hình trước/sau để có thể rollback.

## 21. Bài tập thực hành

### Bài 1 — Quan sát allocation

Tạo index có 2 primary và 1 replica trong cluster lab nhiều data node. Dùng cat shards để xem primary/replica nằm ở đâu.

**Kết quả mong đợi:** hiểu cách Elasticsearch phân phối shard copies.

### Bài 2 — Allocation Explain

Trong lab, tạo allocation filter không khớp node nào rồi gọi Allocation Explain.

**Kết quả mong đợi:** xác định decider từ chối và lý do shard unassigned.

### Bài 3 — Relocation dry run

Chọn một shard và node đích hợp lệ. Gửi Cluster Reroute với dry_run=true&explain=true, đọc response rồi mới thực hiện move trong lab.

**Kết quả mong đợi:** phân biệt mô phỏng với thay đổi thực tế.

### Bài 4 — Awareness

Cấu hình node attributes cho hai zone, bật awareness và quan sát primary/replica placement.

**Kết quả mong đợi:** hiểu phân bố shard copies theo failure domain.

### Bài 5 — Rebalance sau khi thêm node

Thêm một data node vào cluster lab, theo dõi cat recovery và shard distribution.

**Kết quả mong đợi:** quan sát rebalance tự động.

### Bài 6 — Disk threshold

Trong môi trường thử nghiệm có thể kiểm soát dung lượng, quan sát allocation decision khi node gần watermark. Không làm đầy disk production.

**Kết quả mong đợi:** hiểu disk decider ảnh hưởng allocation/relocation.

### Bài 7 — Delayed allocation

Mô phỏng node rời cluster, đặt delayed timeout trên index và quan sát unassigned replica. Khôi phục node hoặc chờ hết thời gian trong lab.

**Kết quả mong đợi:** hiểu vì sao Elasticsearch trì hoãn recovery replica.

### Bài 8 — Bảo trì node

Đặt cluster allocation exclusion cho một node, theo dõi shard rời node, sau đó xóa exclusion.

**Kết quả mong đợi:** thực hiện drain node có kiểm soát.

## 22. Câu hỏi tự kiểm tra

1. Shard allocation là gì?
2. Primary và replica shard khác nhau thế nào?
3. Allocation, relocation và rebalance khác nhau ở điểm nào?
4. Shard có những trạng thái phổ biến nào?
5. Cluster health yellow và red biểu thị điều gì?
6. Allocation decider dùng để quyết định điều gì?
7. Allocation Explain API trả lời câu hỏi vận hành nào?
8. YES, NO và THROTTLE khác nhau thế nào?
9. Allocation filter require có thể khiến shard unassigned ra sao?
10. Awareness giúp bảo vệ trước loại sự cố nào?
11. Forced awareness phản ứng thế nào khi một zone mất?
12. Tier preference ảnh hưởng allocation như thế nào?
13. Cluster Reroute dry_run có thay đổi routing thực tế không?
14. Move command cần xác định những thông tin nào?
15. Vì sao không nên dùng allocate_empty_primary tùy tiện?
16. Rebalance có bảo đảm mỗi node có số shard bằng nhau không?
17. Disk watermark ảnh hưởng allocation ra sao?
18. Delayed allocation giúp tránh chi phí nào?
19. Nên theo dõi API nào khi relocation đang chạy?
20. Vì sao ứng dụng nghiệp vụ không nên tự điều phối shard?

## 23. Ghi nhớ

Allocation chọn node cho shard; relocation di chuyển shard đang hoạt động; rebalance phân phối lại shard để cải thiện cân bằng. Elasticsearch dùng allocation decider để xét disk, filter, tier, awareness, shard limits và recovery concurrency. Khi shard unassigned hoặc không di chuyển, hãy bắt đầu bằng Allocation Explain và đối chiếu node roles, tier preference, allocation filters, disk watermark và cluster settings.

Dùng Cluster Reroute cho thay đổi có chủ đích, kiểm tra bằng dry_run và explain trước khi thực hiện. Theo dõi shard state, recovery và cluster health sau mỗi thay đổi. Giữ allocation/rebalance hoạt động bình thường, tránh ép primary rỗng hoặc stale primary nếu chưa có quy trình khôi phục và chấp nhận rõ ràng rủi ro mất dữ liệu.
