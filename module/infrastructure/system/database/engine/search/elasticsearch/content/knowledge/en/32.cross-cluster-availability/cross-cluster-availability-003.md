# Cross-cluster replication, leader và follower

Cross-cluster replication (CCR) cho phép một Elasticsearch cluster sao chép dữ liệu từ index trên cluster khác. Cluster chứa dữ liệu gốc đóng vai trò **leader**; cluster nhận bản sao chứa **follower index**. Follower cập nhật bất đồng bộ theo các thay đổi trên leader và có thể phục vụ truy vấn tìm kiếm tại một vị trí khác, hỗ trợ đọc gần nguồn người dùng hoặc chuẩn bị dữ liệu cho kịch bản disaster recovery.

CCR là cơ chế sao chép một chiều ở cấp index. Nó không tự tạo một hệ thống multi-master, không giải quyết xung đột khi hai cluster cùng ghi và không tự động chuyển ứng dụng sang cluster dự phòng. Muốn dùng CCR cho tính sẵn sàng liên cluster, cần thiết kế kết nối, quyền truy cập, độ trễ sao chép và quy trình promotion follower thành index có thể ghi.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Sẵn sàng và liên cluster**, bài này tập trung vào mô hình leader/follower, thiết lập remote cluster, tạo follower index, theo dõi replication lag và xử lý failover.

## 1. Mô hình leader và follower

Một CCR topology cơ bản có hai cluster:

- **Leader cluster:** tiếp nhận thao tác ghi của ứng dụng và lưu dữ liệu chuẩn trong leader index.
- **Follower cluster:** kết nối đến leader cluster, đọc các operation đã được ghi trên leader và áp dụng chúng vào follower index.
- **Remote cluster alias:** tên kết nối mà follower cluster dùng để tham chiếu leader cluster.
- **Follower index:** index nhận dữ liệu sao chép. Khi đang follow, index này được Elasticsearch quản lý và không nhận thao tác ghi document trực tiếp từ ứng dụng.

Luồng dữ liệu:

~~~mermaid
flowchart LR
    APP[Ứng dụng ghi] --> LI[Leader index]
    LI -->|Operation history và checkpoint| CCR[CCR trên follower cluster]
    CCR --> FI[Follower index]
    QUERY[Ứng dụng đọc tại vùng B] --> FI
    QUERY2[Ứng dụng đọc tại vùng A] --> LI
~~~

Leader tiếp tục nhận ghi trong khi follower đọc các thay đổi mới và cập nhật dần. Vì sao chép bất đồng bộ, follower có thể chậm hơn leader một khoảng thời gian. Khoảng chậm này phụ thuộc tốc độ ghi, mạng, tải CPU/đĩa, số shard và khả năng xử lý của follower cluster.

Một leader index có thể được nhiều follower index trên các cluster khác nhau theo dõi. Mỗi follower index có một leader index nguồn tại một thời điểm. Nếu cần thay đổi hướng replication, phải thực hiện quy trình dừng follow và cấu hình lại có kiểm soát.

### Những gì CCR giải quyết và không giải quyết

CCR sao chép dữ liệu index và operation history cần thiết để follower bắt kịp leader. Mapping update được đồng bộ theo cơ chế CCR; các index settings và tài nguyên cấp cluster cần được kiểm tra và quản lý riêng theo phiên bản.

CCR không tự động sao chép toàn bộ cấu hình của cluster. Những thành phần sau cần có kế hoạch triển khai riêng:

- Index templates và component templates.
- Ingest pipelines và các script phụ thuộc.
- ILM/SLM policies, lifecycle và retention.
- Users, roles, API keys, certificates và security settings.
- Cluster settings, node roles, allocation awareness và repository.
- Cấu hình ứng dụng, alias routing và secrets.

Vì vậy, một follower index có dữ liệu đầy đủ vẫn có thể chưa sẵn sàng phục vụ ứng dụng nếu template, pipeline, quyền truy cập hoặc cấu hình truy vấn phụ thuộc chưa được chuẩn bị.

## 2. Điều kiện trước khi bật CCR

Trước khi tạo follower index, kiểm tra các điều kiện ở cả hai cluster.

**Phiên bản và subscription.** Xác nhận phiên bản leader và follower nằm trong ma trận tương thích CCR của phiên bản Elasticsearch đang triển khai. CCR là tính năng phụ thuộc subscription/license; cần xác nhận quyền sử dụng ở cả môi trường liên quan trước khi triển khai production.

**Leader index đang hoạt động.** Index nguồn phải tồn tại và ở trạng thái có thể đọc. Xác nhận index không bị đóng, không bị xóa và có shard primary hoạt động bình thường.

**Soft deletes.** CCR dựa vào lịch sử operation được giữ trong Lucene soft deletes để follower có thể đọc thay đổi kể từ checkpoint trước. Các index được tạo trên Elasticsearch hiện đại thường bật soft deletes theo mặc định. Kiểm tra index nguồn:

~~~http
GET orders/_settings?filter_path=*.settings.index.soft_deletes.enabled,*.settings.index.soft_deletes.retention_lease.period
~~~

Nếu index cũ không đáp ứng yêu cầu soft deletes, cần đánh giá khả năng tạo index mới và reindex dữ liệu trước khi dùng CCR. Không tự thay đổi một setting nền tảng trên index đang hoạt động mà chưa xác minh điều kiện và tác động theo phiên bản.

**History retention và retention lease.** Follower dùng retention lease để yêu cầu leader giữ lại operation history cần thiết cho quá trình đồng bộ. Nếu follower bị ngắt kết nối lâu hơn khoảng thời gian lịch sử còn có thể khôi phục, nó có thể không tiếp tục incremental replication theo cách thông thường và cần recovery hoặc khởi tạo lại. Cần đặt thời gian giữ lịch sử phù hợp với thời gian gián đoạn dự kiến và theo dõi lease.

**Mạng và bảo mật.** Follower cluster phải kết nối được tới remote cluster interface của leader. Cấu hình TLS, trust chain, chứng thư hoặc cơ chế xác thực được phiên bản hỗ trợ. Dùng quyền tối thiểu cần thiết cho replication và không chia sẻ tài khoản quản trị cluster cho ứng dụng.

**Tài nguyên.** Dự trù CPU, heap, disk I/O và network cho leader lẫn follower. CCR tạo thêm công việc đọc operation history ở leader và ghi dữ liệu trên follower. Nhiều follower hoặc nhiều index được follow có thể làm tăng đáng kể tải.

## 3. Thiết lập remote cluster từ follower

Remote cluster connection được cấu hình trên cluster đóng vai trò follower, vì follower chủ động kết nối tới leader để lấy thay đổi.

Trước hết, chọn một alias dễ nhận biết, chẳng hạn **leader-prod**. Alias này chỉ là tên tham chiếu trong cấu hình; nó không nhất thiết phải trùng cluster name.

Elasticsearch hỗ trợ các chế độ kết nối remote cluster tùy phiên bản và topology. Với chế độ sniff, follower dùng một hoặc nhiều seed address để khám phá các node có thể phục vụ remote cluster connection. Địa chỉ và port phải trỏ tới remote cluster interface được cấu hình trên leader.

Ví dụ cấu hình seed trong follower cluster:

~~~json
PUT _cluster/settings
{
  "persistent": {
    "cluster": {
      "remote": {
        "leader-prod": {
          "seeds": [
            "leader-remote-1.example.net:9443",
            "leader-remote-2.example.net:9443"
          ],
          "skip_unavailable": false
        }
      }
    }
  }
}
~~~

Các địa chỉ và port ở trên chỉ là ví dụ. Port của remote cluster interface phụ thuộc cấu hình và phiên bản; không mặc định dùng HTTP REST port 9200. Một số triển khai cũ sử dụng transport port, trong khi các phiên bản mới có remote cluster interface riêng.

Trong mạng chỉ cho phép kết nối qua một proxy, có thể dùng proxy mode nếu phiên bản hỗ trợ:

~~~json
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.leader-prod.mode": "proxy",
    "cluster.remote.leader-prod.proxy_address": "leader-proxy.example.net:9443",
    "cluster.remote.leader-prod.skip_unavailable": false
  }
}
~~~

Chỉ cấu hình một mode phù hợp với topology thực tế. Với sniff mode, các node được khám phá phải có địa chỉ mà follower truy cập được. Với proxy mode, proxy phải chuyển tiếp đúng giao thức remote cluster và port được leader công bố.

Sau khi cập nhật cấu hình, kiểm tra kết nối:

~~~http
GET _remote/info
~~~

Phản hồi cho biết alias, trạng thái kết nối và các thông tin remote cluster mà phiên bản hiện tại cung cấp. Nếu alias không xuất hiện hoặc trạng thái kết nối không ổn định, kiểm tra DNS, firewall, port, TLS certificate, xác thực và log của cả hai cluster.

### Bảo mật kết nối liên cluster

Không mở remote cluster interface ra Internet công cộng nếu không có lớp bảo vệ phù hợp. Ưu tiên private network, firewall allowlist, TLS và xác thực hai phía theo khả năng của phiên bản.

Nếu phiên bản hỗ trợ remote cluster API key, tạo key với quyền cross-cluster replication tối thiểu và cấu hình credential bằng secure settings. Không đặt secret trong persistent cluster settings, file Markdown, shell history hoặc metadata snapshot. Với cơ chế chứng thư, bảo đảm follower tin cậy CA và danh tính của remote endpoint được xác minh đúng.

Phân tách quyền theo vai trò:

- Trên leader: chỉ cấp quyền đọc và quyền remote replication cần thiết cho follower.
- Trên follower: chỉ cấp quyền quản lý CCR và follower index cho operator hoặc automation cần thiết.
- Với ứng dụng đọc: cấp quyền search trên follower index; không cấp quyền quản lý replication.
- Với ứng dụng ghi: ghi vào leader index theo kiến trúc đã chọn; không ghi trực tiếp vào follower index đang follow.

## 4. Tạo follower index

Sau khi remote cluster connection hoạt động, tạo follower index trên follower cluster bằng Follow Index API. Follower index thường được tạo tự động bởi API; tên follower phải chưa tồn tại và không xung đột với index hoặc alias hiện có.

Ví dụ, follower cluster tạo index **orders-replica** theo dõi index **orders** trên remote cluster alias **leader-prod**:

~~~json
PUT orders-replica/_ccr/follow
{
  "remote_cluster": "leader-prod",
  "leader_index": "orders",
  "settings": {
    "index.number_of_replicas": 1
  }
}
~~~

Trong ví dụ:

- **remote_cluster** là alias đã cấu hình trên follower cluster.
- **leader_index** là tên index nguồn trên leader cluster.
- **settings** là settings dành cho follower index khi khởi tạo; hãy chọn replica count phù hợp với topology của follower cluster.

Khi API chấp nhận request, Elasticsearch bắt đầu tạo và đồng bộ follower index. Request khởi tạo thành công không có nghĩa toàn bộ dữ liệu đã được sao chép xong. Cần theo dõi CCR stats và chờ follower bắt kịp checkpoint mong muốn trước khi đưa vào phục vụ.

Follower index đang follow được quản lý bởi CCR và chỉ đọc đối với thao tác ghi document thông thường. Nếu ứng dụng cần ghi dữ liệu, phải thực hiện promotion theo quy trình unfollow trước.

### Tạo follower cho nhiều index

Có thể tạo từng follower index bằng Follow Index API hoặc dùng auto-follow để tự động theo dõi các leader index mới khớp pattern. Auto-follow hữu ích cho log hoặc index được tạo định kỳ theo ngày.

Ví dụ tạo auto-follow pattern:

~~~json
PUT _ccr/auto_follow/logs-from-leader
{
  "remote_cluster": "leader-prod",
  "leader_index_patterns": [
    "logs-app-*",
    "logs-api-*"
  ],
  "follow_index_pattern": "replica-{{leader_index}}"
}
~~~

Với cấu hình này, các leader index mới khớp pattern sẽ được follower cluster tự động theo dõi và tạo follower index theo tên mẫu. Tên follower trong ví dụ được thêm prefix **replica-**.

Xem các auto-follow pattern:

~~~http
GET _ccr/auto_follow
~~~

Xem chi tiết một pattern:

~~~http
GET _ccr/auto_follow/logs-from-leader
~~~

Xóa pattern khi không muốn tự động theo dõi các index mới:

~~~http
DELETE _ccr/auto_follow/logs-from-leader
~~~

Xóa auto-follow pattern không đồng nghĩa xóa những follower index đã được tạo trước đó. Cần quản lý vòng đời các follower index hiện có bằng quy trình riêng.

## 5. Theo dõi trạng thái và replication lag

Sau khi tạo follower index, kiểm tra trạng thái bằng CCR stats:

~~~http
GET orders-replica/_ccr/stats
~~~

Có thể xem thống kê của các follower index trên cluster:

~~~http
GET _ccr/stats
~~~

Thông tin thường dùng để điều tra gồm:

- **leader_global_checkpoint:** checkpoint cao nhất đã được leader xác nhận cho shard.
- **follower_global_checkpoint:** checkpoint đã được follower áp dụng.
- **last_requested_seq_no:** sequence number gần nhất follower yêu cầu từ leader.
- **operations_read / operations_written:** số operation đã đọc hoặc ghi trong khoảng thống kê được API cung cấp.
- **read_exceptions / write_exceptions:** lỗi phát sinh trong quá trình đọc từ leader hoặc ghi vào follower.
- **fatal_exception:** lỗi nghiêm trọng khiến shard follower không thể tiếp tục theo dõi bình thường.
- **time_since_last_read_millis:** thời gian kể từ lần đọc gần nhất, nếu trường này có trong phiên bản đang chạy.

Tên và cấu trúc trường có thể thay đổi theo phiên bản Elasticsearch. Hãy đọc phản hồi đầy đủ của API đang triển khai và thiết lập dashboard dựa trên các trường thực tế.

### Đọc checkpoint đúng cách

Chênh lệch giữa leader global checkpoint và follower global checkpoint giúp ước lượng lượng operation follower còn phải áp dụng. Đây là độ trễ theo sequence number, không phải số giây chậm chính xác. Tốc độ ghi trên leader có thể thay đổi rất lớn, vì vậy cần kết hợp checkpoint lag với thời gian từ lần đọc gần nhất, timestamp của document mới nhất và metric mạng.

Ví dụ minh họa:

| Chỉ số | Leader | Follower |
|---|---:|---:|
| Global checkpoint | 125000 | 124700 |
| Chênh lệch |  | 300 operation |

Trong ví dụ, follower đang cách leader khoảng 300 operation tại shard được đo. Nếu leader ghi 10 operation/giây, lag này có thể được xử lý nhanh; nếu leader đang ghi 10.000 operation/giây, con số 300 có thể rất nhỏ so với tốc độ hiện tại. Luôn theo dõi xu hướng lag qua nhiều lần đo.

### Phân biệt replication lag và search freshness

Follower index có thể nhận operation nhưng ứng dụng chưa nhìn thấy document ngay lập tức do refresh interval và refresh behavior. Do đó:

- Replication lag phản ánh mức follower chưa áp dụng kịp lịch sử ghi từ leader.
- Search freshness phản ánh thời điểm dữ liệu mới trở nên nhìn thấy qua search.
- End-to-end freshness còn phụ thuộc pipeline ingest, thời gian xử lý ở leader và mạng.

Nếu follower checkpoint đã bắt kịp nhưng truy vấn vẫn chưa thấy document mới, kiểm tra refresh và cách ứng dụng đọc. Nếu checkpoint lag tăng liên tục, điều tra kết nối, tốc độ xử lý follower và tải leader.

## 6. Vận hành follower index

CCR có các thao tác điều khiển để tạm dừng, tiếp tục hoặc chấm dứt việc follow.

### Tạm dừng replication

Dùng Pause Follow API khi cần bảo trì hoặc chuẩn bị thay đổi có kiểm soát:

~~~http
POST orders-replica/_ccr/pause_follow
~~~

Pause follow ngăn follower tiếp tục lấy operation mới trong lúc tạm dừng. Follower vẫn giữ dữ liệu đã nhận và có thể tiếp tục phục vụ truy vấn theo chính sách của ứng dụng. Trong thời gian pause, lag sẽ tăng nếu leader tiếp tục ghi.

### Tiếp tục replication

Sau khi xử lý xong nguyên nhân tạm dừng, tiếp tục:

~~~http
POST orders-replica/_ccr/resume_follow
~~~

Sau khi resume, kiểm tra CCR stats để xác nhận follower tiếp tục đọc operation và lag giảm dần. Nếu lịch sử cần thiết không còn trên leader hoặc có fatal exception, resume có thể không đủ; cần điều tra nguyên nhân và đánh giá recovery.

### Chấm dứt follow để chuyển thành index độc lập

Khi muốn follower trở thành index độc lập có thể ghi, cần hoàn thành quy trình unfollow. Trước tiên pause replication, sau đó đóng follower index và gọi Unfollow API:

~~~http
POST orders-replica/_ccr/pause_follow
~~~

~~~http
POST orders-replica/_close
~~~

~~~http
POST orders-replica/_ccr/unfollow
~~~

Unfollow chuyển follower index thành index thông thường và chấm dứt quan hệ replication. Thao tác này cần được thực hiện theo đúng thứ tự và điều kiện của phiên bản Elasticsearch. Sau đó kiểm tra trạng thái index và mở lại nếu quy trình phiên bản yêu cầu trước khi ứng dụng bắt đầu ghi.

Không ghi document vào follower index khi nó vẫn đang follow. Không gọi unfollow khi chưa pause và close theo yêu cầu API. Đây là thay đổi kiến trúc có ảnh hưởng đến khả năng tiếp tục replication, vì vậy cần có kế hoạch promotion, traffic switch và đường lui.

## 7. Promotion follower khi leader gặp sự cố

CCR có thể cung cấp bản dữ liệu ở cluster khác, nhưng không tự động quyết định cluster nào được phép nhận ghi. Promotion follower là một quy trình vận hành và cần tránh split brain.

Một kịch bản disaster recovery có thể gồm:

1. **Xác nhận sự cố leader:** xác định leader thực sự không thể phục vụ và phân biệt sự cố mạng tạm thời với mất cluster.
2. **Fencing leader:** bảo đảm leader cũ không tiếp tục nhận ghi từ ứng dụng trong lúc promotion. Có thể cần chặn traffic, thu hồi route hoặc dùng cơ chế điều phối hạ tầng.
3. **Đánh giá replication lag:** kiểm tra checkpoint cuối cùng của follower và xác định mức dữ liệu có thể mất so với leader.
4. **Pause follow:** tạm dừng quan hệ replication để cố định trạng thái follower.
5. **Close và unfollow:** chuyển follower index thành index độc lập theo quy trình CCR.
6. **Kiểm tra index:** xác nhận index mở, mapping, số document, alias, quyền truy cập và truy vấn cần thiết.
7. **Chuyển traffic:** cập nhật alias, service discovery hoặc cấu hình ứng dụng để đọc/ghi tại cluster được promotion.
8. **Theo dõi sau chuyển đổi:** giám sát lỗi ghi, search latency, cluster health và dung lượng.
9. **Lập kế hoạch tái lập replication:** khi leader cũ phục hồi, không cho hai phía cùng nhận ghi. Chọn một nguồn dữ liệu chuẩn rồi thiết kế hướng replication mới hoặc đồng bộ lại bằng quy trình có kiểm soát.

Điểm quan trọng là bước fencing. Nếu leader cũ và follower đã promotion cùng nhận ghi, hai bản dữ liệu sẽ phân kỳ. CCR không tự hợp nhất các thay đổi hoặc giải quyết conflict giữa hai cluster.

### Ước lượng RPO và RTO

- **RPO** phụ thuộc thời điểm operation cuối cùng đã được follower áp dụng trước khi leader gặp sự cố. Checkpoint lag và timestamp dữ liệu giúp ước lượng phần dữ liệu có thể mất.
- **RTO** phụ thuộc thời gian phát hiện sự cố, fencing, pause/unfollow, xác minh index, chuyển traffic và kiểm tra ứng dụng.

Hãy diễn tập failover định kỳ trong môi trường kiểm thử. Một follower index có trạng thái healthy chưa chứng minh quy trình promotion và chuyển traffic có thể hoàn thành trong RTO yêu cầu.

## 8. Các lỗi CCR thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Remote alias không kết nối | DNS, firewall, port hoặc TLS sai | Remote info, log node, certificate và remote interface |
| Follow API bị từ chối | Thiếu quyền, sai alias hoặc leader index không khả dụng | Security privileges, tên index và cluster health |
| Follower không bắt kịp | Mạng chậm, leader ghi nhanh hoặc follower thiếu tài nguyên | CCR stats, CPU, disk I/O và network |
| Lag tăng liên tục | Throughput follower thấp hơn tốc độ ghi leader | So sánh operation rate, shard distribution và node capacity |
| Có fatal exception | Lỗi không thể retry theo trạng thái hiện tại | Đọc exception chi tiết và log hai cluster |
| Resume không tiếp tục | Operation history không còn hoặc lỗi cấu hình vẫn tồn tại | Retention lease, soft deletes và CCR stats |
| Ứng dụng không thấy dữ liệu mới | Refresh delay hoặc replication lag | Checkpoint, refresh và timestamp document |
| Không ghi được vào follower | Index vẫn đang follow | Pause, close, unfollow theo quy trình promotion |

Một số nguyên nhân cụ thể:

- Leader index không bật soft deletes hoặc history retention không đủ cho thời gian gián đoạn.
- Remote cluster connection bị mất do certificate hết hạn hoặc thay đổi mạng.
- Follower cluster hết dung lượng, shard unassigned hoặc node quá tải.
- Leader index bị xóa, đóng hoặc thay đổi ngoài quy trình.
- Follower index bị ứng dụng cố ghi trực tiếp.
- Subscription hoặc quyền cross-cluster replication không còn hợp lệ.
- Phiên bản hai cluster không nằm trong ma trận tương thích.

Khi điều tra, thu thập CCR stats, cluster health, remote info và log của node liên quan. Không xóa follower index hoặc tạo lại follow một cách vội vàng trước khi xác định dữ liệu nào đã được sao chép và liệu operation history còn đủ để tiếp tục.

## 9. Thiết kế topology và capacity

CCR làm tăng tải trên cả leader và follower. Cần tính capacity cho các thành phần sau:

**Leader cluster:**

- Disk read để cung cấp operation history và phục vụ search hiện tại.
- CPU và heap cho replication request, indexing và search.
- Network outbound đến các follower.
- Retention lease và lượng lịch sử cần giữ trong thời gian follower gián đoạn.

**Follower cluster:**

- Network inbound từ leader.
- CPU, heap, disk write và merge để áp dụng operation.
- Dung lượng cho follower primary và replica.
- Search workload của ứng dụng đọc tại vùng follower.
- Headroom cho recovery và backlog khi follower bắt kịp.

Một leader có nhiều follower có thể tạo tải đọc và network đáng kể. Hãy đo throughput, lag và tài nguyên khi tăng số follower thay vì suy ra năng lực chỉ từ một thử nghiệm nhỏ.

### Phân vùng theo workload

Không nhất thiết phải replicate mọi index. Chọn index theo yêu cầu:

- Dữ liệu cần đọc gần người dùng ở vùng địa lý khác.
- Dữ liệu cần có bản sao ở cluster DR.
- Index cần tách tải search khỏi cluster ghi.
- Dữ liệu cần phục vụ báo cáo hoặc analytics ở môi trường riêng.

Không replicate system index hoặc dữ liệu nội bộ của Elasticsearch theo cách tùy tiện. Dùng cơ chế backup/restore feature state hoặc triển khai cấu hình phù hợp với từng tính năng.

## 10. Ví dụ triển khai end-to-end

Giả sử hệ thống có hai cluster:

- **cluster-a:** nhận ghi đơn hàng và chứa index orders.
- **cluster-b:** phục vụ truy vấn ở vùng khác và dự phòng khi cluster-a gặp sự cố.
- **leader-prod:** remote cluster alias được cấu hình trên cluster-b.
- **orders-replica:** follower index trên cluster-b.

Quy trình thực hiện:

**Bước 1 — Xác minh leader index trên cluster-a**

~~~http
GET _cluster/health/orders
~~~

~~~http
GET orders/_settings?filter_path=*.settings.index.soft_deletes.enabled,*.settings.index.soft_deletes.retention_lease.period
~~~

**Bước 2 — Cấu hình remote cluster trên cluster-b**

~~~json
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.leader-prod.seeds": [
      "leader-remote.example.net:9443"
    ],
    "cluster.remote.leader-prod.skip_unavailable": false
  }
}
~~~

**Bước 3 — Xác minh kết nối trên cluster-b**

~~~http
GET _remote/info
~~~

**Bước 4 — Tạo follower index trên cluster-b**

~~~json
PUT orders-replica/_ccr/follow
{
  "remote_cluster": "leader-prod",
  "leader_index": "orders",
  "settings": {
    "index.number_of_replicas": 1
  }
}
~~~

**Bước 5 — Theo dõi replication**

~~~http
GET orders-replica/_ccr/stats
~~~

**Bước 6 — Kiểm tra dữ liệu đọc trên follower**

~~~json
GET orders-replica/_search
{
  "size": 10,
  "sort": [
    {
      "createdAt": "desc"
    }
  ],
  "query": {
    "term": {
      "status": "PAID"
    }
  }
}
~~~

Sau khi follower bắt kịp, ứng dụng đọc có thể được cấu hình truy vấn trên cluster-b. Ứng dụng ghi tiếp tục ghi vào leader cluster-a. Khi failover, phải thực hiện fencing và promotion theo quy trình đã kiểm thử trước khi chuyển luồng ghi sang cluster-b.

## 11. Checklist vận hành CCR

- [ ] Phiên bản và subscription hỗ trợ CCR đã được xác nhận.
- [ ] Leader index đáp ứng điều kiện soft deletes và retention lease.
- [ ] Remote cluster alias được cấu hình trên follower cluster.
- [ ] Mạng, remote cluster interface, TLS và xác thực đã được kiểm tra.
- [ ] Quyền replication và quyền quản lý follower tuân theo least privilege.
- [ ] Follower index được tạo bằng Follow Index API.
- [ ] Ứng dụng không ghi trực tiếp vào follower index đang follow.
- [ ] CCR stats được thu thập và có cảnh báo cho lag, exception, fatal exception.
- [ ] Replication lag được đánh giá cùng tốc độ ghi và search freshness.
- [ ] Dung lượng và throughput được kiểm tra ở cả leader lẫn follower.
- [ ] Index templates, pipelines, lifecycle và security configuration có kế hoạch đồng bộ riêng.
- [ ] Auto-follow pattern được giới hạn theo đúng naming convention.
- [ ] Quy trình pause, close và unfollow đã được thử nghiệm.
- [ ] Kịch bản fencing, promotion và traffic switch đã được diễn tập.
- [ ] Có kế hoạch tái lập replication sau khi leader cũ phục hồi.

CCR giúp đưa dữ liệu đến cluster khác và giảm thời gian chuẩn bị khi cần chuyển dịch vụ. Hiệu quả phụ thuộc vào kết nối ổn định, operation history được giữ đủ lâu, follower có capacity để bắt kịp và quy trình promotion được diễn tập. Hãy xem leader là nguồn ghi chuẩn trong vận hành bình thường, theo dõi lag liên tục và chỉ chuyển quyền ghi sau khi đã cô lập nguồn cũ.

