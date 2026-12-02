# Cluster health green, yellow, red và ý nghĩa thực tế

Cluster health là tín hiệu tổng quan giúp quản trị viên biết các shard của Elasticsearch đã được phân bổ đầy đủ hay chưa. Ba trạng thái thường gặp là **green**, **yellow** và **red**. Chúng phản ánh mức độ sẵn sàng của primary shard và replica shard, từ đó cho biết dữ liệu có đang được phục vụ đầy đủ và có còn khả năng chịu lỗi như cấu hình mong muốn hay không.

Không nên chỉ nhìn màu health rồi kết luận toàn bộ hệ thống đang hoạt động tốt hoặc đã hỏng. Green không chứng minh ứng dụng không có lỗi ghi, truy vấn không chậm hay dữ liệu đã được sao lưu. Yellow thường vẫn cho phép đọc và ghi qua primary shard nhưng giảm mức dự phòng. Red có nghĩa ít nhất một primary shard chưa được cấp phát, nên một phần dữ liệu có thể không truy cập được. Cần xem health ở cấp cluster, index và shard, sau đó tìm nguyên nhân allocation cụ thể.

## 1. Ý nghĩa của ba trạng thái

Elasticsearch phân loại health dựa trên trạng thái phân bổ shard:

| Trạng thái | Điều kiện | Ý nghĩa vận hành |
|---|---|---|
| **Green** | Tất cả primary shard và replica shard được phân bổ | Index có đủ shard copy theo cấu hình hiện tại; mức dự phòng shard đang được đáp ứng |
| **Yellow** | Tất cả primary shard được phân bổ, nhưng có ít nhất một replica shard chưa được phân bổ | Dữ liệu primary vẫn có thể được phục vụ; một số shard mất bản sao dự phòng nên khả năng chịu lỗi giảm |
| **Red** | Có ít nhất một primary shard chưa được phân bổ | Một phần dữ liệu của index không có primary shard hoạt động; truy vấn hoặc ghi vào phần dữ liệu đó có thể thất bại |

Ví dụ, một index có 3 primary shard và mỗi primary có 1 replica cần tổng cộng 6 shard copy. Nếu cả 6 shard copy đều active thì index green. Nếu 3 primary đều active nhưng chỉ 2 replica active thì index yellow. Nếu một primary không active, index red ngay cả khi các primary còn lại và replica của chúng vẫn hoạt động.

```mermaid
flowchart TD
    A[Kiểm tra trạng thái shard] --> B{Tất cả primary active?}
    B -->|Không| R[RED: thiếu ít nhất một primary]
    B -->|Có| C{Tất cả replica theo cấu hình active?}
    C -->|Không| Y[YELLOW: thiếu replica]
    C -->|Có| G[GREEN: primary và replica đều active]
```

Health ở cấp cluster là trạng thái tổng hợp từ các index trong cluster và phản ánh trạng thái xấu nhất. Chỉ một index red cũng có thể khiến toàn cluster red, dù phần lớn index khác vẫn green. Vì vậy, cần tìm index và shard cụ thể đang kéo trạng thái tổng thể xuống.

## 2. Green không có nghĩa mọi thứ đều khỏe mạnh

Green cho biết các primary và replica shard của những index được tính trong health hiện đã được phân bổ. Nó không trực tiếp đo:

- Ứng dụng có kết nối được đến endpoint Elasticsearch hay không.
- Request ingest có bị từ chối do mapping, pipeline, xác thực hoặc giới hạn tài nguyên hay không.
- Truy vấn có đáp ứng SLA về latency và throughput hay không.
- Master node có đang chịu tải cao hoặc có cảnh báo JVM, disk, CPU hay network hay không.
- Dữ liệu có bản backup có thể phục hồi hay không.

Ví dụ cluster có thể green nhưng ứng dụng vẫn gặp `429` do write thread pool bị quá tải, truy vấn chậm vì một shard quá lớn, hoặc một API key không đủ quyền. Replica shard không thay thế snapshot: nếu thao tác xóa nhầm được replication sang mọi replica, bản sao cũng bị xóa theo.

Do đó, health cần được xem cùng với node stats, indexing/search stats, thread pool, log, alert và kiểm tra nghiệp vụ. Green là điều kiện tốt về phân bổ shard, không phải chứng nhận toàn bộ dịch vụ không có vấn đề.

## 3. Yellow: primary hoạt động nhưng thiếu replica

Yellow thường là trạng thái suy giảm dự phòng. Primary shard vẫn active nên phần lớn thao tác đọc và ghi trên index có thể tiếp tục. Tuy nhiên, nếu node đang giữ primary gặp sự cố trước khi replica được khôi phục, shard đó có thể mất khả năng phục vụ cho đến khi có bản sao phù hợp được promote hoặc phục hồi.

### Các nguyên nhân thường gặp

**Không đủ data node.** Một primary và replica của cùng shard không được đặt trên cùng node. Nếu index có một replica nhưng cluster chỉ có một data node đủ điều kiện, replica không thể được phân bổ. Với một replica, mỗi shard cần ít nhất hai node data đủ điều kiện; với hai replica, cần ít nhất ba node đủ điều kiện, tùy các ràng buộc allocation.

**Node vừa rời cluster hoặc đang khởi động lại.** Replica có thể đang chờ node quay lại hoặc đang được cấp phát sang node khác. Nếu có delayed allocation, Elasticsearch có thể chờ một khoảng thời gian trước khi tạo replica mới để tránh sao chép dữ liệu không cần thiết khi node cũ sắp trở lại.

**Allocation bị giới hạn.** Index hoặc cluster có thể có `require`, `include`, `exclude`, awareness attribute hoặc filter khiến replica không có node hợp lệ để đặt.

**Thiếu dung lượng hoặc vượt disk watermark.** Node có thể bị từ chối nhận shard mới khi disk watermark không đáp ứng điều kiện. Kiểm tra dung lượng filesystem và các quyết định allocation liên quan.

**Allocation đang bị tắt hoặc bị giới hạn.** Setting `cluster.routing.allocation.enable` có thể đang là `none`, `primaries` hoặc `new_primaries` do một thao tác bảo trì trước đó. Cấu hình này có thể khiến replica chưa được cấp phát.

### Ví dụ: cluster một data node có replica

Một cluster thử nghiệm chỉ có một data node, nhưng index được tạo với một replica:

```http
PUT products
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1
  }
}
```

Primary shard có thể được đặt trên node duy nhất, nhưng replica không thể cùng nằm trên node đó. Index sẽ yellow. Trong môi trường development dùng một node, có thể đặt replica về 0 để health green:

```http
PUT products/_settings
{
  "number_of_replicas": 0
}
```

Đây là điều chỉnh phù hợp cho môi trường thử nghiệm một node. Với production, không nên giảm replica chỉ để đổi màu health; cần bổ sung node data đủ điều kiện hoặc sửa nguyên nhân allocation để khôi phục khả năng dự phòng.

## 4. Red: thiếu primary shard hoạt động

Red là trạng thái nghiêm trọng hơn yellow. Ít nhất một primary shard chưa được cấp phát, nên dữ liệu thuộc shard đó không có bản primary hoạt động để phục vụ. Các shard khác vẫn có thể hoạt động bình thường, vì vậy red không đồng nghĩa toàn bộ dữ liệu trong cluster đều mất.

Một số nguyên nhân thường gặp:

- Node chứa primary shard bị mất, đồng thời không còn replica có thể promote.
- Replica còn lại cũng không khả dụng hoặc chưa hoàn tất recovery.
- Shard không thể được cấp phát do disk watermark, allocation filter, awareness hoặc allocation bị tắt.
- Shard recovery thất bại do lỗi filesystem, corruption, lỗi phần cứng hoặc sự cố trong quá trình khôi phục.
- Cluster không đủ node hoặc tài nguyên để khôi phục shard theo cấu hình hiện tại.

Khi primary node bị mất nhưng replica còn active, Elasticsearch thường có thể promote replica thành primary. Nếu không có shard copy hợp lệ nào có thể trở thành primary, shard sẽ unassigned và index có thể red.

### Ảnh hưởng đến truy vấn và ghi

Truy vấn vào index red có thể vẫn trả về kết quả từ các shard đang hoạt động. Theo cấu hình mặc định, search có thể trả về kết quả một phần khi một số shard không khả dụng; response có thể có `timed_out` hoặc `_shards.failed` lớn hơn 0. Ứng dụng cần kiểm tra `_shards` và cân nhắc `allow_partial_search_results=false` nếu nghiệp vụ yêu cầu không chấp nhận kết quả thiếu shard.

Ví dụ yêu cầu search chỉ thành công khi tất cả shard cần thiết đều trả lời:

```http
GET products/_search?allow_partial_search_results=false
{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
```

Nếu một primary shard không hoạt động, request ghi cần route đến shard đó có thể thất bại. Những shard khác vẫn có thể tiếp tục xử lý. Cần kiểm tra lỗi cụ thể của request, không suy luận từ health tổng thể rằng mọi API đều thất bại.

## 5. Đọc cluster health bằng API

API `_cluster/health` là điểm bắt đầu để xem trạng thái tổng quan:

```http
GET _cluster/health?pretty
```

Response thường có các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `cluster_name` | Tên cluster |
| `status` | `green`, `yellow` hoặc `red` |
| `number_of_nodes` | Tổng số node tham gia cluster |
| `number_of_data_nodes` | Số node có data role |
| `active_primary_shards` | Số primary shard đang active |
| `active_shards` | Tổng số primary và replica shard đang active |
| `relocating_shards` | Số shard đang di chuyển giữa các node |
| `initializing_shards` | Số shard đang khởi tạo hoặc recovery |
| `unassigned_shards` | Số shard chưa được phân bổ |
| `delayed_unassigned_shards` | Số shard unassigned đang trong thời gian delayed allocation |
| `number_of_pending_tasks` | Số tác vụ cluster state đang chờ xử lý |
| `task_max_waiting_in_queue_millis` | Thời gian chờ lớn nhất của tác vụ trong hàng đợi |
| `active_shards_percent_as_number` | Tỷ lệ shard active theo cấu hình |
| `timed_out` | Cho biết request health có hết thời gian chờ hay không |

Đọc health ở các cấp khác nhau:

```http
# Health toàn cluster
GET _cluster/health

# Health theo từng index
GET _cluster/health?level=indices

# Health chi tiết đến từng shard
GET _cluster/health?level=shards

# Health của một index cụ thể
GET _cluster/health/products?pretty
```

Health API hỗ trợ chờ một điều kiện đạt được. Ví dụ đợi cluster green và không còn shard relocating:

```http
GET _cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=2m
```

Nếu hết thời gian chờ, response có `timed_out: true`; điều đó không tự thay đổi trạng thái cluster. Hãy xem các trường health hiện tại để biết điều kiện nào chưa đạt.

## 6. Tìm index và shard gây ra trạng thái xấu

Health toàn cluster chỉ cho biết mức tổng hợp. Dùng CAT APIs để tìm index và shard cụ thể:

```http
# Liệt kê index có health red
GET _cat/indices?v&health=red

# Liệt kê index có health yellow
GET _cat/indices?v&health=yellow

# Xem trạng thái từng shard
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason
```

Trong kết quả `_cat/shards`:

- `p` là primary shard; `r` là replica shard.
- `STARTED` cho biết shard đang hoạt động.
- `UNASSIGNED` cho biết shard chưa được cấp phát.
- `INITIALIZING` cho biết shard đang khởi tạo hoặc recovery.
- `RELOCATING` cho biết shard đang di chuyển.

Nếu thấy replica `UNASSIGNED` trong khi mọi primary đều `STARTED`, nguyên nhân thường dẫn đến yellow. Nếu có primary `UNASSIGNED`, index tương ứng sẽ red. Kiểm tra `unassigned.reason` để biết shard bị unassigned do node rời đi, index tạo mới, allocation thất bại hay nguyên nhân khác.

## 7. Dùng Allocation Explain để tìm nguyên nhân

Allocation Explain API giải thích vì sao một shard chưa được cấp phát hoặc vì sao Elasticsearch không chọn một node cụ thể. Đây là công cụ quan trọng trước khi thay đổi setting allocation hoặc dùng lệnh reroute.

Ví dụ kiểm tra một replica shard đang unassigned:

```http
POST _cluster/allocation/explain?include_yes_decisions=true&include_disk_info=true
{
  "index": "products",
  "shard": 0,
  "primary": false
}
```

Nếu cần kiểm tra primary shard:

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 2,
  "primary": true
}
```

Response cung cấp trạng thái shard, `unassigned_info`, các node được xem xét và quyết định của allocation decider. Một số quyết định thường gặp:

| Quyết định | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `YES` | Node đáp ứng điều kiện allocation đang xét | Có thể là node ứng viên phù hợp |
| `NO` | Node không thể nhận shard do một điều kiện cụ thể | Đọc `decider` và `explanation`, sửa nguyên nhân nếu hợp lý |
| `THROTTLE` | Allocation tạm thời bị giới hạn hoặc throttled | Chờ recovery hoặc điều chỉnh tải/giới hạn sau khi đánh giá |

Các decider có thể chỉ ra disk threshold, allocation filtering, awareness, shard limit, cùng-node restriction hoặc allocation đang bị disable. Không nên thay đổi nhiều setting cùng lúc; sửa đúng nguyên nhân rồi quan sát allocation tiếp tục.

## 8. Quy trình xử lý Yellow

Khi cluster yellow, mục tiêu là khôi phục replica để trở lại mức dự phòng mong muốn:

1. Xem health theo index để xác định index yellow.
2. Dùng `_cat/shards` tìm replica `UNASSIGNED` và đọc `unassigned.reason`.
3. Chạy Allocation Explain với `primary: false` cho một shard đại diện.
4. Kiểm tra số data node, role, disk watermark, allocation filters, awareness và setting allocation enable.
5. Sửa nguyên nhân: khôi phục node, bổ sung data node, giải phóng dung lượng hoặc điều chỉnh filter/awareness phù hợp với topology.
6. Theo dõi shard initializing/relocating cho đến khi replica được phân bổ và health đạt green.

Kiểm tra allocation setting:

```http
GET _cluster/settings?include_defaults=true&flat_settings=true
```

Nếu một thao tác bảo trì trước đó đã đặt allocation về `none`, sau khi kết thúc bảo trì có thể khôi phục về `all`:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Chỉ thực hiện khi đã xác nhận đây là nguyên nhân và không còn quy trình bảo trì cần giữ allocation disabled. Không đặt allocation về `all` một cách máy móc nếu cluster đang có chính sách phân bổ khác cần được duy trì.

Với môi trường một node dành cho học tập, có thể đặt `number_of_replicas: 0`. Với production, hãy khôi phục replica theo yêu cầu chịu lỗi và đặt node ở các fault domain phù hợp.

## 9. Quy trình xử lý Red

Red cần được ưu tiên vì có primary shard chưa hoạt động. Mục tiêu đầu tiên là xác định có bản replica hợp lệ để promote hoặc có thể khôi phục node chứa primary hay không.

1. **Xác định phạm vi:** xem health theo index, tìm primary `UNASSIGNED` và xác định dữ liệu/ứng dụng bị ảnh hưởng.
2. **Kiểm tra node:** xác nhận node chứa shard có bị dừng, mất mạng, lỗi disk hoặc bị loại khỏi cluster hay không.
3. **Kiểm tra replica:** nếu replica còn active, Elasticsearch có thể promote nó thành primary. Theo dõi recovery và health.
4. **Chạy Allocation Explain:** xác định lý do primary chưa được cấp phát và các node có thể nhận shard.
5. **Khôi phục nguyên nhân:** sửa kết nối, dung lượng, allocation filter, node role hoặc lỗi phần cứng; sau đó để Elasticsearch cấp phát/recover shard.
6. **Kiểm tra dữ liệu:** khi primary active, xác minh document count, truy vấn nghiệp vụ và các luồng ingest bị ảnh hưởng trong khoảng thời gian sự cố.

Nếu không còn shard copy hợp lệ và không thể khôi phục node hoặc storage gốc, cần đánh giá snapshot hoặc phương án disaster recovery. Không vội dùng `allocate_empty_primary` hay `allocate_stale_primary` để làm health chuyển green. Các lệnh này có thể chấp nhận mất dữ liệu; chỉ dùng khi đã đánh giá bản shard có thể phục hồi, chấp nhận rủi ro và tuân theo quy trình recovery có kiểm soát.

`allocate_stale_primary` có thể đưa một bản shard cũ thành primary và bỏ qua các operation mới hơn không có trên bản đó. `allocate_empty_primary` tạo primary rỗng, đồng nghĩa dữ liệu shard cũ bị mất. Cả hai yêu cầu xác nhận chấp nhận mất dữ liệu trong API reroute. Đây không phải thao tác sửa chữa thông thường.

## 10. Theo dõi health liên tục và đặt cảnh báo

Không nên chỉ kiểm tra health khi người dùng báo lỗi. Hãy giám sát định kỳ và cảnh báo theo mức độ ảnh hưởng:

- **Cảnh báo yellow:** cluster hoặc index duy trì yellow quá thời gian dự kiến; replica unassigned; số node data giảm; shard recovery kéo dài.
- **Cảnh báo red:** bất kỳ index quan trọng nào chuyển red hoặc cluster health red. Đây là cảnh báo cần ưu tiên xử lý.
- **Cảnh báo xu hướng:** `unassigned_shards`, `initializing_shards`, `relocating_shards`, pending tasks hoặc disk usage tăng bất thường.
- **Cảnh báo ứng dụng:** search có `_shards.failed > 0`, request timeout, write rejection, lỗi bulk item hoặc latency vượt SLA dù health vẫn green.

Có thể dùng Health API trong script monitoring hoặc tích hợp cảnh báo của Elastic Stack. Khi đặt điều kiện, nên theo dõi cả health cấp cluster lẫn index quan trọng để tránh một index ít quan trọng che khuất tình trạng của dịch vụ cốt lõi hoặc ngược lại.

## 11. Những hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| Yellow nghĩa là dữ liệu đã mất | Primary vẫn active; vấn đề là thiếu replica và giảm khả năng chịu lỗi |
| Red nghĩa là toàn bộ cluster không thể truy cập | Chỉ những shard thiếu primary không thể phục vụ đầy đủ; shard khác có thể vẫn hoạt động |
| Green đảm bảo ứng dụng không lỗi | Health chỉ phản ánh phân bổ shard, không đo đầy đủ API, latency, ingest hoặc bảo mật |
| Thêm bất kỳ node nào cũng sửa được yellow | Cần data node đủ điều kiện và phù hợp allocation filter/awareness |
| Giảm replica về 0 là cách chữa yellow production | Chỉ thay đổi yêu cầu dự phòng; không khôi phục bản sao an toàn |
| Có thể reroute primary rỗng để hết red | Có thể làm mất dữ liệu shard; cần quy trình disaster recovery |
| Chỉ cần xem health cấp cluster | Phải drill down đến index, shard và allocation decider |

## 12. Checklist khi cluster đổi trạng thái

- [ ] Ghi nhận health, thời điểm bắt đầu và index bị ảnh hưởng.
- [ ] Kiểm tra `number_of_nodes`, `number_of_data_nodes`, active primary, active shard và unassigned shard.
- [ ] Xem health ở cấp index và CAT shards để xác định primary hay replica đang unassigned.
- [ ] Chạy Allocation Explain trước khi đổi allocation setting hoặc reroute.
- [ ] Kiểm tra node, disk watermark, network, allocation filter, awareness và allocation enable.
- [ ] Ưu tiên khôi phục shard copy hợp lệ; không tạo primary rỗng nếu chưa chấp nhận mất dữ liệu.
- [ ] Sau khi health phục hồi, xác minh dữ liệu, truy vấn, ingest và replica theo yêu cầu nghiệp vụ.
- [ ] Ghi nhận nguyên nhân gốc và cập nhật alert/runbook để phát hiện sớm lần sau.

Green, yellow và red là tín hiệu về khả năng phân bổ shard và mức dự phòng của Elasticsearch. Hãy dùng health để nhận biết mức độ ảnh hưởng, CAT APIs để xác định shard và Allocation Explain để tìm lý do cụ thể. Cách xử lý đúng là khôi phục điều kiện allocation và shard copy hợp lệ, sau đó xác minh dữ liệu cùng hành vi ứng dụng thay vì chỉ tìm cách làm màu health chuyển về green.
