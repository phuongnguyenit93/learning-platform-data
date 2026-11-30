# Di chuyển môi trường tự quản lý sang dịch vụ quản lý và đánh giá giới hạn

Chuyển Elasticsearch từ hạ tầng tự quản lý sang dịch vụ quản lý giúp giảm công việc cấp phát máy chủ, cài đặt node, vá lỗi hệ điều hành và duy trì nền tảng. Đổi lại, đội ngũ vận hành phải làm việc trong phạm vi cấu hình, tính năng, quota và quy trình mà nhà cung cấp cho phép. Một cluster đang chạy ổn định trên máy chủ riêng vì thế chưa chắc có thể chuyển nguyên trạng sang managed service.

Mục tiêu của migration là giữ được dữ liệu và hành vi nghiệp vụ, đáp ứng yêu cầu hiệu năng và bảo mật, đồng thời hiểu rõ trách nhiệm vận hành sau khi chuyển đổi. Trước khi chọn phương án di chuyển, cần kiểm kê workload, xác nhận giới hạn dịch vụ đích và thử nghiệm các luồng quan trọng trên một môi trường đại diện.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt mô hình Elasticsearch tự quản lý, managed deployment và dịch vụ serverless.
- Đánh giá mức độ phù hợp của dịch vụ đích theo tính năng, giới hạn cấu hình, tài nguyên, mạng, bảo mật và chi phí.
- Thu thập dữ liệu thực tế để sizing môi trường đích.
- Chọn snapshot/restore, cross-cluster replication, remote reindex hoặc pipeline ETL theo yêu cầu migration.
- Lập kế hoạch đồng bộ cuối, cutover, xác minh dữ liệu và rollback.
- Xác định trách nhiệm của nhóm ứng dụng và nhà cung cấp sau khi chuyển đổi.

## 1. Hiểu sự khác nhau giữa self-managed và managed service

Với Elasticsearch tự quản lý, đội ngũ sở hữu hoặc vận hành máy chủ, hệ điều hành, network, storage, tiến trình Elasticsearch, cấu hình node, plugin và lịch nâng cấp. Nhóm có thể kiểm soát sâu topology và nhiều tham số, nhưng phải tự chịu trách nhiệm về tính sẵn sàng, backup, vá lỗi, mở rộng và khôi phục.

Với managed service, nhà cung cấp quản lý một phần hoặc phần lớn lớp hạ tầng. Người dùng thường thao tác qua console, API quản trị và endpoint dịch vụ. Phạm vi quyền kiểm soát tùy mô hình sản phẩm:

| Mô hình | Phần nhà cung cấp thường quản lý | Phần khách hàng vẫn cần quản lý |
| --- | --- | --- |
| Self-managed | Có thể chỉ cung cấp hạ tầng hoặc máy ảo | Hệ điều hành, Elasticsearch, topology, plugin, backup, bảo mật và vận hành toàn bộ stack |
| Managed deployment | Hạ tầng, provisioning, một phần vá lỗi, giám sát nền tảng và một số thao tác vận hành | Kích thước deployment, cấu hình được hỗ trợ, dữ liệu, index, quyền truy cập, workload, backup policy và ứng dụng |
| Serverless managed service | Hạ tầng và phần lớn việc điều phối compute/storage được trừu tượng hóa | Project, dữ liệu, schema, workload, quyền truy cập, giới hạn API/dịch vụ, chi phí và tích hợp |

Tên gọi managed không đồng nghĩa nhà cung cấp chịu trách nhiệm cho mọi thành phần. Cần đọc mô hình trách nhiệm chung để biết ai quản lý Elasticsearch version, lịch bảo trì, backup, restore, mã hóa, network, sự cố và yêu cầu hỗ trợ.

Một managed deployment có thể cho phép chọn phiên bản, vùng triển khai, dung lượng và một số loại node hoặc cấu hình. Dịch vụ serverless thường che giấu node và shard topology, đồng thời áp dụng giới hạn theo project hoặc workload. Các lựa chọn cụ thể khác nhau giữa Elastic Cloud và dịch vụ của từng cloud provider.

Nếu đích đến là một sản phẩm tương thích Elasticsearch do nhà cung cấp khác vận hành, cần xác định chính xác distribution và phiên bản. Ví dụ, một dịch vụ dựa trên OpenSearch không phải lúc nào cũng tương thích hoàn toàn với Elasticsearch; API, plugin, security model, query, snapshot và client cần được kiểm chứng riêng.

## 2. Xác định yêu cầu trước khi chọn dịch vụ

Bắt đầu từ yêu cầu của hệ thống thay vì chọn dịch vụ chỉ theo giá hoặc mức độ tiện lợi. Ghi rõ các mục sau:

- Dữ liệu: dung lượng hiện tại, tốc độ tăng trưởng, thời gian lưu giữ, số lượng index/data stream và tỷ lệ dữ liệu nóng/lạnh.
- Workload ghi: events mỗi giây, kích thước document, bulk size, số luồng ghi, ingest pipeline và yêu cầu độ trễ.
- Workload đọc: truy vấn mỗi giây, concurrency, aggregation, sort, phân trang, vector search và thời gian phản hồi mục tiêu.
- Khả năng sẵn sàng: số vùng lỗi, yêu cầu chịu lỗi, cửa sổ bảo trì và thời gian gián đoạn có thể chấp nhận.
- Khôi phục: Recovery Point Objective (RPO), Recovery Time Objective (RTO), tần suất snapshot và thời gian restore.
- Bảo mật: vị trí dữ liệu, mã hóa, private networking, SSO, RBAC, audit log, quản lý secret và yêu cầu tuân thủ.
- Tích hợp: ứng dụng, client library, Kibana, Logstash, Beats, Elastic Agent, Kafka, SIEM và hệ thống quan sát.
- Ngân sách: compute, storage, snapshot, network egress, support plan, môi trường phi production và chi phí vận hành.

Tách yêu cầu bắt buộc khỏi yêu cầu mong muốn. Ví dụ, private connectivity và một plugin tự phát triển có thể là điều kiện bắt buộc; dashboard tùy chỉnh có thể được thay thế bằng giải pháp khác. Việc phân loại này giúp loại sớm dịch vụ không phù hợp.

## 3. Kiểm kê cluster nguồn

Trước migration, lưu lại phiên bản và trạng thái cluster, cấu hình, plugin, index, data stream và workload. Các API sau hỗ trợ thu thập thông tin ban đầu:

```http
GET /
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices?v&s=store.size:desc
GET /_cat/shards?v
GET /_cluster/stats
GET /_nodes/stats
GET /_nodes/plugins
GET /_index_template
GET /_component_template
GET /_data_stream
GET /_ilm/policy
GET /_ingest/pipeline
```

Một số API hoặc trường phản hồi có thể thay đổi theo phiên bản và quyền truy cập. Hãy dùng API được phiên bản nguồn hỗ trợ và lưu kết quả cùng thời điểm thu thập.

Ngoài số liệu từ API, cần quan sát trong khoảng thời gian đại diện cho chu kỳ tải cao và thấp. Thu thập dung lượng lưu trữ, tốc độ tăng trưởng, indexing rate, search rate, latency, CPU, heap, garbage collection, disk I/O, network traffic, số shard, kích thước shard và thời gian chạy tác vụ định kỳ.

Lập inventory theo từng thành phần:

| Thành phần | Thông tin cần ghi nhận | Lý do |
| --- | --- | --- |
| Cluster và node | Version, topology, node role, vùng lỗi, tài nguyên | Xác định upgrade path và cách bố trí trên đích |
| Index và data stream | Mapping, settings, template, shard, replica, lifecycle | Chuẩn bị index tương ứng và kiểm tra giới hạn |
| Plugin | Tên, version, chức năng, phụ thuộc | Xác minh có trên dịch vụ đích hoặc cần thay thế |
| Ingest | Pipeline, processor, enrich, script | Kiểm tra processor và quyền cấu hình được hỗ trợ |
| Query | Query DSL, aggregation, script, vector search | Kiểm thử tương thích và hiệu năng |
| Security | User, role, API key, TLS, SSO, audit | Lập kế hoạch tái tạo danh tính và quyền |
| Kibana | Saved objects, spaces, alert, connector, dashboard | Chuẩn bị chuyển cấu hình giao diện và vận hành |
| Backup | Repository, snapshot policy, retention, restore test | Chọn phương án chuyển dữ liệu và phục hồi |

Không đưa mật khẩu, API key hoặc private key vào inventory. Chỉ ghi loại credential, nơi quản lý và cách cấp mới an toàn.

## 4. Đánh giá giới hạn của dịch vụ đích

Đây là bước quyết định migration có khả thi hay không. Đối chiếu từng yêu cầu của cluster nguồn với tài liệu dịch vụ đích, giới hạn theo gói dịch vụ, vùng triển khai và phiên bản. Không dùng một con số quota tìm thấy trên blog hoặc tài liệu của gói khác để lập sizing.

### Giới hạn về tính năng và quyền điều khiển

Kiểm tra các khả năng sau:

- Plugin: dịch vụ có cài plugin cần thiết không, phiên bản nào được hỗ trợ, có cho phép plugin tùy chỉnh không?
- Cấu hình: có thể đặt node setting, cluster setting, index setting và dynamic setting nào? Setting nào bị khóa hoặc chỉ nhà cung cấp thay đổi?
- Node và filesystem: có quyền truy cập shell, file system, custom dictionary, keystore, JVM option hoặc thư mục plugin không?
- Node role và topology: có thể tách workload ingest, coordinating, master hoặc data tier theo cách hệ thống yêu cầu không?
- API và tính năng: có hỗ trợ API, query, aggregation, script, transform, ILM, data stream, vector search, machine learning và cross-cluster capability đang sử dụng không?
- Snapshot: hỗ trợ repository nào, chính sách snapshot ra sao, có thể restore snapshot từ nguồn không và có giới hạn kích thước hoặc thời gian không?
- Kibana và tích hợp: có hỗ trợ các tính năng, connector, alerting và saved object mà hệ thống đang dùng không?

Một plugin không có trên dịch vụ đích có thể buộc phải thay đổi analyzer, ingest pipeline hoặc ứng dụng. Nếu workload phụ thuộc custom analyzer hoặc native library, hãy tạo thử nghiệm sớm để tránh phát hiện incompatibility sau khi đã chuyển phần lớn dữ liệu.

### Giới hạn tài nguyên và quota

Đọc giới hạn về compute, storage, số project/deployment, số node hoặc đơn vị capacity, dung lượng tối đa, số shard, kích thước request, bulk payload, concurrency, throughput, tốc độ autoscaling, retention và snapshot. Dịch vụ serverless có thể biểu diễn giới hạn theo data volume, workload, ingest/search capacity hoặc mức tiêu thụ thay vì node và shard mà người dùng tự quản lý.

Phân biệt ba loại giới hạn:

- Giới hạn cứng: không thể vượt qua trong gói hoặc kiến trúc hiện tại; cần đổi thiết kế hoặc dịch vụ.
- Giới hạn cấu hình: có thể tăng qua console, API quản trị hoặc yêu cầu nhà cung cấp, đôi khi cần thêm chi phí.
- Khuyến nghị vận hành: không phải quota bắt buộc nhưng vượt ngưỡng có thể gây suy giảm hiệu năng hoặc tăng rủi ro.

Ghi lại giá trị, đơn vị, phạm vi áp dụng, cách tăng quota và nguồn tài liệu cho mỗi giới hạn. Nếu không tìm thấy thông tin công khai, cần hỏi nhà cung cấp hoặc kiểm chứng bằng thử nghiệm được hỗ trợ; không tự điền giá trị ước đoán.

### Giới hạn về mạng và bảo mật

Xác nhận dịch vụ đích đáp ứng kết nối từ ứng dụng và từ cluster nguồn trong giai đoạn migration:

- Public endpoint, IP allowlist, private endpoint, VPC/VNet peering hoặc private link.
- TLS version, CA certificate, hostname verification và cách xoay vòng certificate.
- Authentication, API key, SSO, role-based access control và quyền quản trị.
- Audit log, mã hóa at-rest, key management và yêu cầu data residency.
- Kết nối outbound cần thiết cho snapshot repository, remote reindex, CCR hoặc tích hợp bên ngoài.
- Giới hạn kết nối, timeout, rate limit, request size và chính sách chống lạm dụng.

Đường truyền phải cho phép luồng dữ liệu migration theo cả chiều cần thiết. Với remote reindex hoặc CCR, kiểm tra DNS, firewall, TLS, authentication và allowlist của dịch vụ đích. Thử kết nối từ đúng môi trường chạy migration thay vì chỉ kiểm tra từ máy phát triển.

### Giới hạn về vận hành và hỗ trợ

Làm rõ ai chịu trách nhiệm nâng cấp version, vá bảo mật, bảo trì, theo dõi cluster health, điều chỉnh capacity, backup, restore, xử lý sự cố và hỗ trợ ngoài giờ. Kiểm tra maintenance window, SLA, support response, khả năng xuất log, metric và audit event.

Một số thao tác cần quyền quản trị hạ tầng trên self-managed có thể trở thành yêu cầu hỗ trợ nhà cung cấp. Đưa thời gian chờ và quy trình escalation vào runbook để tránh phụ thuộc vào thao tác không thể tự thực hiện khi có sự cố.

## 5. Sizing và dự báo chi phí

Không sizing môi trường đích chỉ dựa trên tổng dung lượng index hiện tại. Dung lượng lưu trữ, số replica, retention, tốc độ ghi, độ phức tạp truy vấn và yêu cầu phục hồi đều ảnh hưởng đến tài nguyên cần thiết.

### Ước lượng dung lượng

Tính dung lượng primary data theo dữ liệu thực tế sau khi mapping và ingest, sau đó cộng phần replica, overhead, tăng trưởng và khoảng trống cần thiết cho merge, recovery hoặc reindex. Công thức lập kế hoạch đơn giản:

`D_plan = D_primary × (1 + R) × (1 + G) + D_overhead`

Trong đó:

- `D_primary` là dung lượng primary shard hiện tại hoặc dự kiến sau khi tối ưu.
- `R` là tỷ lệ replica cần duy trì.
- `G` là phần tăng trưởng dự kiến trong thời hạn lập kế hoạch.
- `D_overhead` là phần dự phòng cho hoạt động vận hành, merge, restore hoặc migration.

Công thức chỉ là ước lượng khởi đầu. Với dịch vụ serverless hoặc dịch vụ tính phí theo dữ liệu/compute, cách tính billable storage có thể khác dung lượng disk của cluster tự quản lý. Dùng calculator và định nghĩa billing chính thức của nhà cung cấp.

Nếu phải giữ cluster nguồn hoạt động trong thời gian migration, tính cả dung lượng tạm thời ở hai môi trường và chi phí network egress. Reindex có thể làm tăng dữ liệu đích do thay đổi mapping, replica hoặc chiến lược shard.

### Ước lượng compute và workload

Dùng metric theo giờ và theo ngày để xác định tải cao điểm. Tách indexing và search để biết workload nào tiêu thụ CPU, heap, I/O và network nhiều nhất. Kiểm thử các truy vấn tốn tài nguyên, aggregation lớn, vector search, ingest pipeline và batch job trên môi trường đích.

Không suy ra capacity chỉ từ số core hoặc heap của cluster nguồn. Managed service có thể dùng phần cứng, cache, tiering và cơ chế autoscaling khác. Kết quả benchmark với dữ liệu và truy vấn đại diện là căn cứ tốt hơn.

### Ước lượng tổng chi phí

Tổng chi phí nên bao gồm:

- Compute hoặc capacity cho search, ingest và tác vụ nền.
- Storage của dữ liệu, replica, snapshot và bản sao dự phòng.
- Network egress, liên vùng, liên vùng địa lý và kết nối private.
- Support plan, tính năng bảo mật, observability và add-on.
- Môi trường development, staging, disaster recovery và thời gian chạy song song.
- Chi phí vận hành còn lại như sửa ứng dụng, migration, kiểm thử và đào tạo.

So sánh theo cùng một chu kỳ thời gian và cùng yêu cầu SLO. Một dịch vụ có đơn giá thấp nhưng cần capacity lớn hơn, snapshot đắt hơn hoặc phí egress cao hơn có thể làm tổng chi phí tăng.

## 6. Chọn phương án di chuyển dữ liệu

Không có một phương pháp phù hợp cho mọi cluster. Quyết định phụ thuộc vào phiên bản nguồn/đích, dung lượng, downtime cho phép, network, loại dữ liệu và tính năng được dịch vụ đích hỗ trợ.

| Phương án | Phù hợp khi | Điểm cần kiểm tra |
| --- | --- | --- |
| Snapshot và restore | Cần chuyển lượng dữ liệu lớn, giữ cấu trúc index và có thể dành cửa sổ đồng bộ | Tương thích phiên bản, repository được hỗ trợ, feature state, quyền truy cập và khả năng restore |
| Cross-cluster replication (CCR) | Cần đồng bộ liên tục và giảm downtime khi cutover | Tính năng/licensing, phiên bản, remote cluster, network, follower index và giới hạn dịch vụ đích |
| Remote reindex | Cần chọn lọc index hoặc chuyển đổi document trong lúc đọc từ cluster nguồn | Kết nối remote, allowlist, tốc độ, mapping/index settings phải chuẩn bị riêng |
| Logstash hoặc ETL/API | Cần biến đổi, lọc, chuẩn hóa hoặc chuyển từ nhiều nguồn | Checkpoint, retry, idempotency, thứ tự, throughput và xử lý lỗi |
| Export/import theo ứng dụng | Dữ liệu có quy tắc nghiệp vụ đặc thù hoặc cần kiểm soát theo từng bản ghi | Tốc độ, tính đầy đủ, mapping, document ID và khả năng chạy lại |

### Snapshot và restore

Snapshot thường là lựa chọn tốt khi cần chuyển lượng dữ liệu lớn và giữ lại cấu trúc index. Tuy nhiên, snapshot không phải file dump có thể sao chép tùy ý. Nguồn và đích phải hỗ trợ định dạng snapshot, repository và đường nâng cấp tương ứng.

Với dịch vụ managed, không giả định dịch vụ đích truy cập được thư mục local hoặc repository nội bộ của cluster nguồn. Có thể cần repository object storage được cả hai phía hỗ trợ, credential riêng và chính sách mạng phù hợp. Xác nhận chính xác loại repository, quyền truy cập và quy trình đăng ký repository theo tài liệu dịch vụ.

Lập kế hoạch riêng cho index data, data stream, template, feature state và cluster state. Chỉ restore global state khi đã hiểu tác động của nó lên cấu hình đích. Không mặc định snapshot sẽ chuyển mọi user, role, API key, secret, cấu hình tích hợp và saved object theo cách mong muốn. Các đối tượng bảo mật và cấu hình dịch vụ có thể cần tạo lại bằng API quản trị hoặc công cụ migration riêng.

### Cross-cluster replication

CCR có thể duy trì follower index ở cluster đích từ leader index ở cluster nguồn. Nó hữu ích khi cần giảm thời gian dừng ghi, nhưng chỉ dùng được khi phiên bản, license, topology và dịch vụ đích hỗ trợ. Kiểm tra yêu cầu kết nối remote, quyền, giới hạn follower, mapping, index setting và các loại index được hỗ trợ.

CCR đồng bộ dữ liệu index; nó không tự chuyển toàn bộ cluster configuration, template, pipeline, user, role, dashboard hoặc ứng dụng. Các thành phần đó vẫn cần migration riêng. Khi đến thời điểm cutover, dừng hoặc kiểm soát ghi vào leader, đợi follower bắt kịp, xác minh và chuyển ứng dụng sang đích theo quy trình đã thử.

### Remote reindex và ETL

Remote reindex phù hợp khi cần đọc document từ cluster nguồn và ghi vào index đích đã chuẩn bị. Hãy tạo mapping, setting, analyzer và template ở đích trước khi chạy. Reindex không tự sao chép toàn bộ cấu hình index nguồn.

Ví dụ request minh họa cho một remote reindex; endpoint, xác thực và cấu hình kết nối phải điều chỉnh theo phiên bản và chính sách của dịch vụ:

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "remote": {
      "host": "https://source.example:9200",
      "username": "migration_reader",
      "password": "<secret-managed-outside-request>"
    },
    "index": "orders-v1",
    "size": 500
  },
  "dest": {
    "index": "orders-v2",
    "op_type": "index"
  }
}
```

Không lưu credential thật trong script, shell history hoặc tài liệu. Cấp quyền chỉ đọc trên nguồn và quyền ghi đúng index trên đích. Điều chỉnh batch size, slicing và throttling sau khi đo tải. Theo dõi task, lỗi từng document, retry và số lượng đã xử lý; không xem HTTP request được chấp nhận là bằng chứng toàn bộ migration đã thành công.

Với ETL hoặc Logstash, thiết kế checkpoint và xử lý chạy lại. Nếu job bị gián đoạn, cần biết điểm tiếp tục và cách tránh ghi trùng hoặc bỏ sót document. Dùng document ID ổn định khi nghiệp vụ yêu cầu cập nhật cùng một bản ghi.

## 7. Chuẩn bị môi trường đích

Trước khi nạp dữ liệu, tạo một deployment hoặc project thử nghiệm gần với cấu hình production. Hoàn thành các việc sau:

1. Chọn region và network topology phù hợp yêu cầu latency, data residency và kết nối ứng dụng.
2. Chọn version và xác nhận tương thích với snapshot, client, plugin và công cụ migration.
3. Thiết lập identity, role, API key, TLS và private connectivity.
4. Tạo index template, component template, mapping, analyzer và ingest pipeline được hỗ trợ.
5. Cấu hình data tier, retention, lifecycle và snapshot policy theo khả năng dịch vụ.
6. Thiết lập monitoring, alerting, log export và ngưỡng cảnh báo chi phí/capacity.
7. Kiểm tra endpoint từ ứng dụng, pipeline và máy chạy migration.

Tạo riêng credential cho ứng dụng và migration. Credential migration chỉ nên tồn tại trong thời gian cần thiết, có quyền tối thiểu và được thu hồi sau cutover.

Nếu dịch vụ đích giới hạn một setting hoặc plugin cần thiết, giải quyết bằng thiết kế thay thế trước khi nhập dữ liệu. Không chờ tới lúc ứng dụng chạy trên đích mới phát hiện không thể tái tạo analyzer hoặc pipeline.

## 8. Thực hiện migration theo từng giai đoạn

Một kế hoạch an toàn nên chia thành các giai đoạn có tiêu chí hoàn tất rõ ràng.

### Giai đoạn A: Thử nghiệm và đo kiểm

Chọn tập dữ liệu đại diện gồm index lớn, index có mapping phức tạp, data stream, pipeline và các truy vấn quan trọng. Chạy thử toàn bộ phương án migration, đo thời gian truyền, tốc độ indexing, thời gian restore, dung lượng sau chuyển và chi phí phát sinh.

Kiểm tra kết quả search theo truy vấn nghiệp vụ chuẩn. Đo p50, p95 và p99 latency, throughput, lỗi, CPU/capacity và thời gian xử lý ingest. Tối ưu sizing và batch size dựa trên số liệu.

### Giai đoạn B: Đồng bộ ban đầu

Chụp snapshot hoặc bắt đầu replication/reindex theo phương án đã chọn. Nếu ứng dụng vẫn ghi vào nguồn, cần có cơ chế đồng bộ thay đổi phát sinh trong lúc chuyển dữ liệu. Ghi lại thời điểm bắt đầu, phạm vi index, checkpoint, số document và lỗi.

Không để job migration chạy không giới hạn trên production. Thiết lập throttling để bảo vệ cluster nguồn và theo dõi tác động lên workload hiện tại.

### Giai đoạn C: Đồng bộ cuối và cutover

Trước cutover, thông báo cửa sổ thay đổi và xác nhận các nhóm phụ thuộc đã sẵn sàng. Một trình tự phổ biến:

1. Tạm dừng luồng ghi hoặc đưa ứng dụng vào chế độ read-only theo thiết kế.
2. Chạy lần đồng bộ cuối hoặc đợi replication bắt kịp.
3. Xác minh document count, mẫu dữ liệu, mapping, template, data stream và các truy vấn quan trọng.
4. Chuyển endpoint, secret hoặc cấu hình client sang dịch vụ đích.
5. Chạy smoke test cho đọc, ghi, bulk, search, aggregation và pipeline.
6. Theo dõi error rate, latency, indexing backlog, capacity và chi phí sau chuyển đổi.

Nếu dùng alias để chuyển hướng index trong cùng cluster, có thể thực hiện thao tác alias atomically. Khi chuyển giữa hai cluster, alias không tự chuyển endpoint của ứng dụng; cần cập nhật cấu hình kết nối hoặc tầng proxy/service discovery.

Tránh dual-write tùy tiện. Nếu phải ghi đồng thời vào hai cluster, thiết kế idempotency, retry, xử lý thứ tự và đối soát để tránh dữ liệu lệch. Một khoảng thời gian ghi kép mà không có cơ chế reconciliation có thể tạo ra hai tập dữ liệu khác nhau.

### Giai đoạn D: Ổn định và kết thúc

Giữ cluster nguồn ở trạng thái có thể khôi phục trong khoảng thời gian rollback đã thống nhất, đồng thời chặn các thao tác làm mất khả năng đối soát. Khi hệ thống đích đạt tiêu chí ổn định, thu hồi credential migration, cập nhật runbook, backup policy, dashboard, cảnh báo và tài liệu vận hành. Chỉ dừng nguồn sau khi chủ hệ thống xác nhận dữ liệu và quy trình khôi phục đã được nghiệm thu.

## 9. Xác minh tính đầy đủ và tính đúng đắn của dữ liệu

So sánh document count là cần thiết nhưng chưa đủ. Hai index có cùng số document vẫn có thể khác nội dung, mapping hoặc hành vi truy vấn.

Dùng nhiều lớp kiểm tra:

- Phạm vi: tất cả index, data stream, backing index và alias cần thiết đã có mặt.
- Số lượng: so sánh document count theo index, theo tenant hoặc theo khoảng thời gian.
- Nội dung: lấy mẫu document theo ID, kiểm tra field, timestamp, nested object và giá trị quan trọng.
- Cấu trúc: so sánh mapping, analyzer, template, pipeline, lifecycle và setting được hỗ trợ.
- Truy vấn: chạy bộ query chuẩn, so sánh kết quả, sort, aggregation, scoring và phân trang.
- Tính nhất quán: kiểm tra document mới/cập nhật/xóa trong giai đoạn đồng bộ cuối.
- Vận hành: xác nhận snapshot, restore, alert, monitoring và quyền truy cập.

Với dữ liệu lớn, có thể đối soát theo partition hoặc khoảng thời gian và tạo checksum từ các trường nghiệp vụ ổn định. Xác định rõ cách xử lý document bị thay đổi trong lúc kiểm tra để tránh kết luận sai do hai lần đọc diễn ra ở thời điểm khác nhau.

Kiểm tra riêng các luồng đặc thù như nested field, routing, parent-child, vector field, ingest pipeline, data stream rollover và lifecycle. Không phải mọi thuộc tính của index nguồn đều tự xuất hiện trên index đích khi dùng reindex.

## 10. Rollback và khôi phục

Rollback phải được thiết kế trước cutover. Xác định điều kiện kích hoạt, người có quyền quyết định, thời gian tối đa và cách xử lý các ghi phát sinh sau khi chuyển sang đích.

Nếu đích đã nhận ghi mới, quay lại nguồn có thể làm mất dữ liệu. Cần một trong các chiến lược đã được kiểm thử: giữ ghi kép có đối soát, replay thay đổi từ log/event source, đồng bộ ngược nếu được hỗ trợ, hoặc chấp nhận cửa sổ read-only trong thời gian phục hồi. Không giả định có thể đảo chiều CCR hoặc restore snapshot để lấy lại các ghi mới mà không có kế hoạch riêng.

Snapshot và restore là một phần của kế hoạch phục hồi nhưng không thay thế runbook rollback. Kiểm tra thực tế thời gian restore, quyền truy cập repository, phiên bản tương thích và khả năng khôi phục cấu hình bảo mật/tích hợp.

## 11. Những giới hạn thường bị bỏ sót

**Plugin và custom analyzer.** Một plugin hoạt động trên self-managed có thể không được dịch vụ managed cho phép. Kiểm tra analyzer, tokenizer, token filter và native extension phụ thuộc plugin.

**Cấu hình cấp node.** Các tham số JVM, filesystem, bootstrap hoặc network có thể bị khóa. Xác định liệu cấu hình có thể thay thế bằng API, cấu hình deployment hay cần thay đổi kiến trúc.

**Shard và topology.** Dịch vụ serverless có thể không cho kiểm soát shard hoặc node theo cách cũ. Thiết kế index và workload theo mô hình capacity mà dịch vụ cung cấp.

**Snapshot và restore.** Không phải repository hoặc định dạng snapshot nào cũng được dịch vụ đích hỗ trợ. Thử restore một snapshot đại diện trước khi chọn đây là phương án chính.

**Bảo mật và danh tính.** User, role, API key, SSO, audit và secret có thể được quản lý qua control plane riêng. Lập kế hoạch tái tạo quyền và xoay credential.

**Kibana và hệ sinh thái.** Dashboard, alert, connector, saved object và integration có thể cần xuất/nhập hoặc cấu hình lại riêng.

**Network egress và quota.** Di chuyển dữ liệu liên vùng có thể bị giới hạn throughput hoặc phát sinh chi phí lớn. Xác nhận đường truyền, quota và phí trước khi chạy migration quy mô lớn.

**Autoscaling và chi phí.** Autoscaling không loại bỏ mọi giới hạn. Workload tăng đột ngột có thể bị giới hạn hoặc làm bill tăng nhanh; cần đặt ngưỡng cảnh báo và thử tải.

## 12. Checklist đánh giá và cutover

- [ ] Đã xác định chính xác loại dịch vụ, distribution, version, region và gói dịch vụ đích.
- [ ] Đã phân loại yêu cầu bắt buộc và mong muốn của hệ thống.
- [ ] Đã kiểm kê index, data stream, mapping, template, pipeline, plugin, query và tích hợp.
- [ ] Đã đo workload qua chu kỳ tải đại diện và có số liệu tăng trưởng.
- [ ] Đã đối chiếu giới hạn tính năng, cấu hình, quota, network, security và support.
- [ ] Đã xác nhận phương án thay thế cho plugin hoặc setting không được hỗ trợ.
- [ ] Đã sizing và ước lượng chi phí gồm storage, compute, snapshot, egress và môi trường chạy song song.
- [ ] Đã thử migration trên dữ liệu đại diện và đo thời gian, throughput, lỗi, dung lượng.
- [ ] Đã xác minh document, mapping, query, pipeline, security và quyền truy cập trên đích.
- [ ] Đã có kế hoạch đồng bộ cuối, cutover, rollback và người chịu trách nhiệm.
- [ ] Đã kiểm thử snapshot/restore và cập nhật runbook, dashboard, alert.
- [ ] Đã thu hồi credential migration và xác nhận cluster nguồn có thể ngừng theo quyết định của chủ hệ thống.

## 13. Tài liệu tham khảo

Giới hạn và tính năng của managed service thay đổi theo sản phẩm, region, phiên bản và gói dịch vụ. Luôn mở tài liệu khớp với dịch vụ đích và kiểm tra các trang về quota/limits, compatibility, networking, snapshots và billing tại thời điểm lập kế hoạch.

- [Elastic Cloud documentation](https://www.elastic.co/guide/en/cloud/current/index.html)
- [Elastic Cloud Hosted documentation](https://www.elastic.co/guide/en/cloud/current/ec-overview.html)
- [Elastic Cloud Serverless documentation](https://www.elastic.co/guide/en/serverless/current/index.html)
- [Elasticsearch snapshot and restore](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html)
- [Elasticsearch reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html)
- [Cross-cluster replication](https://www.elastic.co/guide/en/elasticsearch/reference/current/xpack-ccr.html)

Một migration thành công cần chứng minh ba điều: dịch vụ đích đáp ứng giới hạn và yêu cầu của workload, dữ liệu cùng hành vi nghiệp vụ đã được xác minh, và nhóm vận hành hiểu rõ trách nhiệm mới. Hãy dùng inventory, thử nghiệm đại diện và kế hoạch cutover có thể diễn tập để đưa ra quyết định dựa trên bằng chứng.
