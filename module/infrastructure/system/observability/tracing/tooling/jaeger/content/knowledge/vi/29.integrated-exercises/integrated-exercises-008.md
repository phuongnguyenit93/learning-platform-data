# Chuyển kho trong bộ nhớ sang backend bền vững và kiểm tra sau khởi động lại

## Mục tiêu

Jaeger v2 có thể dùng memory storage để thử nghiệm nhanh. Backend này giữ trace trong bộ nhớ của process và có giới hạn dung lượng; khi process khởi động lại, Pod bị thay thế hoặc instance bị OOM, dữ liệu đang giữ trong memory không còn. Đây là hành vi phù hợp cho lab ngắn, nhưng không đáp ứng yêu cầu lưu trace qua restart.

Bài thực hành này chuyển cấu hình Jaeger v2 từ memory storage sang một backend bền vững như Elasticsearch hoặc OpenSearch, sau đó xác minh trace vẫn truy vấn được sau khi restart Jaeger. Phần backend cần có cơ chế lưu trữ bền vững riêng: cluster managed hoặc các node có persistent volume, replica và backup. Chỉ đổi cấu hình Jaeger sang endpoint Elasticsearch/OpenSearch không tự làm dữ liệu bền vững nếu chính storage cluster đang dùng ephemeral disk.

Một điểm cần thống nhất trước khi làm: trace đã nằm trong memory storage không tự được sao chép sang backend mới chỉ vì thay tên backend trong YAML. Hãy xác định thời điểm cutover và chính sách với dữ liệu cũ. Nếu cần giữ lịch sử đang ở memory, phải có một quy trình export/re-ingest được hỗ trợ và kiểm chứng riêng; nếu không, xem cutover là mốc bắt đầu lưu bền vững.

Sau bài học, bạn có thể:

- Giải thích vì sao memory storage mất dữ liệu khi process restart.
- Chuẩn bị Elasticsearch/OpenSearch làm trace storage bền vững.
- Cấu hình Jaeger v2 storage extension, exporter và Query extension cùng trỏ tới một backend.
- Thực hiện cutover có kiểm soát, tránh ghi nhầm hoặc đọc nhầm backend.
- Gửi trace canary và xác minh bằng Trace ID trước/sau restart.
- Phân biệt persistence, replication, refresh visibility và backup/restore.
- Kiểm tra Kubernetes volume, storage health, index lifecycle và lỗi write.
- Ghi nhận giới hạn của bài test để không nhầm restart test với kiểm thử disaster recovery.

## Phân biệt memory storage và persistent storage

| Thuộc tính | Memory storage | Elasticsearch/OpenSearch |
|---|---|---|
| Vị trí dữ liệu | Bộ nhớ của Jaeger process | Index/shard trên storage cluster |
| Sau khi restart Jaeger | Trace trong memory mất | Trace đã ghi vào backend thường vẫn còn |
| Giới hạn chính | RAM và capacity của process | Disk, shard/replica, cluster capacity và retention |
| Tìm kiếm | Dữ liệu có sẵn trong instance | Phụ thuộc index, mapping, refresh và Query backend |
| Mở rộng | Giới hạn theo memory/process và topology | Có thể mở rộng cluster theo shard/node, nhưng cần sizing |
| Durability | Không bền vững qua restart | Phụ thuộc write acknowledgement, replica, disk và backup |
| Mục đích phù hợp | Demo, local development, test ngắn | Môi trường cần lưu trace qua restart và vận hành dài hạn |

Memory storage hữu ích để xác minh pipeline OTLP và Query mà không cần triển khai backend ngoài. Tuy nhiên, nó không phải cache có khả năng phục hồi. Tăng `max_traces` chỉ tăng số trace có thể giữ trong memory; không biến dữ liệu thành persistent.

Persistent backend cũng không đồng nghĩa dữ liệu được bảo vệ tuyệt đối. Một cluster một node dùng ephemeral disk vẫn có thể mất dữ liệu khi node bị thay thế. Replica bảo vệ trước một số lỗi node/shard, còn snapshot/backup giúp khôi phục sau lỗi lớn hoặc thao tác xóa nhầm. Cần đánh giá cả ba lớp: persistent disk, replication và backup.

## Kiến trúc trước và sau cutover

### Trước: memory storage

```mermaid
flowchart LR
    A[OTel SDK] -->|OTLP| B[Jaeger v2]
    B --> C[Memory storage trong process]
    C --> D[Jaeger Query / UI]
    B -. restart .-> E[Dữ liệu memory bị mất]
```

Collector pipeline và Query extension dùng cùng storage backend trong cấu hình Jaeger. Khi process kết thúc, vùng nhớ chứa trace bị giải phóng; lần khởi động tiếp theo tạo storage rỗng.

### Sau: persistent backend

```mermaid
flowchart LR
    A[OTel SDK] -->|OTLP| B[Jaeger v2 Collector]
    B -->|storage exporter| C[(Elasticsearch / OpenSearch)]
    C --> D[Jaeger Query]
    E[Jaeger restart] --> B
    E --> D
    D --> C
```

Sau cutover, Collector ghi trace vào backend ngoài process và Query đọc từ cùng backend. Restart Jaeger không xóa index trong storage cluster. Nếu storage cluster cũng restart, dữ liệu chỉ còn khi node data nằm trên persistent volume hoặc managed storage có durability phù hợp.

## Chuẩn bị môi trường thực hành

Thực hiện trong lab hoặc staging có thể kiểm soát. Không dùng một Elasticsearch/OpenSearch cluster production chưa được cấp quyền hoặc chưa có capacity plan.

Các thành phần cần có:

1. Jaeger v2 chạy với OTLP receiver và Query API/UI.
2. Elasticsearch hoặc OpenSearch endpoint mà Jaeger có thể truy cập qua network.
3. Storage index/mapping và quyền ghi/đọc phù hợp.
4. TLS/authentication cho môi trường không phải local lab.
5. Một client OTel có thể gửi trace canary với Trace ID đã biết.
6. Quyền xem Jaeger logs, storage logs và Kubernetes Pod/volume events.

Ghi lại cấu hình hiện tại trước khi đổi:

- Jaeger image/version và config path.
- Storage backend hiện tại là memory.
- OTLP endpoint/port và Query endpoint/port.
- Service name của trace canary.
- `max_traces` memory storage nếu đang khai báo.
- Các processor, exporter, extension và receiver đang dùng.
- Deployment replicas, resource requests/limits và restart policy.

Không thay cả receiver, sampling, processor và storage trong cùng một bước. Giữ nguyên đường ingest và thay riêng storage để nếu có lỗi có thể khoanh vùng được nguyên nhân.

## Cấu hình memory storage làm baseline

Một cấu hình Jaeger v2 tối giản dùng memory storage có dạng khái niệm sau:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: primary_store

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

Đây là ví dụ cấu trúc cho Jaeger v2; ghép vào config thực tế và giữ các receiver, processor, extension khác đang cần. `primary_store` là tên backend do người triển khai đặt. Cả exporter ghi trace và Query extension phải tham chiếu cùng tên backend.

Gửi một trace có nhiều span, lưu Trace ID và kiểm tra trace xuất hiện trong Jaeger. Sau đó restart Jaeger và thử tìm lại cùng Trace ID. Với memory storage, kết quả mong đợi là trace không còn. Đây là baseline chứng minh hành vi ephemeral trước khi chuyển đổi.

## Chuẩn bị Elasticsearch hoặc OpenSearch

### Chọn backend và topology

Elasticsearch và OpenSearch là các lựa chọn phổ biến cho Jaeger storage. Có thể dùng cluster managed hoặc tự vận hành trên Kubernetes. Trước khi kết nối, xác nhận:

- Jaeger v2 có component backend tương ứng trong binary/image đang chạy.
- Endpoint, DNS, port và TLS certificate có thể truy cập từ Jaeger Pod.
- User/service account có quyền tạo/ghi index theo chính sách, và Query có quyền đọc.
- Disk capacity đủ cho ingest rate, retention và index overhead.
- Shard/replica topology phù hợp với throughput và availability.
- Snapshot/backup policy có lịch và nơi lưu độc lập với cluster chính.
- Index lifecycle/retention phù hợp với thời gian cần điều tra.

Không đặt username/password trực tiếp trong ConfigMap hoặc Git. Dùng Kubernetes Secret hoặc secret manager, giới hạn RBAC và bật TLS xác thực server. Nếu storage dùng managed service, lấy endpoint/CA/credential từ quy trình cấp phát chính thức.

### Kubernetes: persistent volume cho storage cluster

Nếu tự triển khai Elasticsearch/OpenSearch trong Kubernetes, data nodes cần volume có lifecycle phù hợp. Ví dụ minh họa phần PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: search-data
  namespace: observability
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 100Gi
```

PVC này chỉ minh họa yêu cầu volume. Cần gắn claim vào StatefulSet data node theo chart/operator đang dùng. Không dùng `emptyDir` cho dữ liệu index cần sống qua Pod replacement. Xác nhận StorageClass, reclaim policy, zone placement, snapshot support và quyền truy cập volume.

Một PVC đơn lẻ không tạo high availability. Với production, cần thiết kế node count, shard replicas, anti-affinity/zone awareness và snapshot lifecycle theo yêu cầu RPO/RTO. Managed storage có thể đảm nhiệm một phần các lớp này nhưng cần xác minh hợp đồng durability của nhà cung cấp.

## Cấu hình Jaeger v2 dùng Elasticsearch

Khi chuyển sang Elasticsearch, khai báo backend trong `jaeger_storage`, tham chiếu backend từ `jaeger_query.storage` và `jaeger_storage_exporter`:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch.observability.svc:9200
  jaeger_query:
    storage:
      traces: primary_store

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

Đây là config mẫu cho lab không bật auth/TLS. Trong môi trường thật, thêm các tùy chọn TLS, authentication, index prefix, timeout, bulk/queue và các thiết lập backend theo schema của Jaeger version đang dùng. Không copy endpoint HTTP plaintext vào production.

### Cấu hình OpenSearch

Nếu dùng OpenSearch, thay backend type và cấu hình endpoint tương ứng:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        opensearch:
          server_urls:
            - http://opensearch.observability.svc:9200
  jaeger_query:
    storage:
      traces: primary_store

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

Không khai báo đồng thời hai backend rồi giả định dữ liệu tự replicate. Chọn một backend primary rõ ràng cho exporter và Query. Nếu kiến trúc cần chuyển đổi hoặc dual-write, thiết kế routing/fan-out riêng, xác định cách xử lý duplicate Trace ID và kiểm thử consistency.

### Các nguyên tắc cấu hình quan trọng

- `backends.primary_store` định nghĩa storage backend.
- `jaeger_storage_exporter.trace_storage` chọn backend dùng để ghi.
- `jaeger_query.storage.traces` chọn backend dùng để đọc trace.
- Tên backend phải khớp tuyệt đối ở cả exporter và Query.
- Không để Collector ghi vào Elasticsearch nhưng Query vẫn đọc memory.
- Không để Query trỏ sang index prefix/cluster khác với exporter.
- Giữ OTLP receiver và các processor không liên quan như trước cutover.

Nếu cấu hình Query và exporter lệch nhau, ingest có thể thành công nhưng UI vẫn rỗng. Đây là lỗi cấu hình thường bị nhầm với mất dữ liệu.

## Kiểm tra backend trước cutover

Trước khi chuyển traffic, kiểm tra storage cluster độc lập:

1. DNS resolve từ namespace Jaeger.
2. TCP connection tới port backend.
3. TLS certificate và hostname validation.
4. Authentication và quyền đọc/ghi.
5. Cluster health và node capacity.
6. Index template/mapping được Jaeger version hỗ trợ.
7. Write test và Search test bằng tài khoản được cấp.
8. Disk watermark, shard allocation và replica status.

Với Elasticsearch/OpenSearch, `green` thường cho biết primary và replica shards được phân bổ; `yellow` có thể nghĩa là primary đã được phân bổ nhưng một số replica chưa được đặt. Không coi `yellow` luôn là lỗi ghi dữ liệu, nhưng cần hiểu vì sao replica chưa allocation trước khi đưa vào production. `red` cho biết ít nhất một primary shard chưa được phân bổ và có thể ảnh hưởng dữ liệu/query.

Không tạo index thủ công với mapping khác Jaeger rồi trỏ exporter vào đó nếu chưa đối chiếu schema. Dùng cơ chế index template/mapping của Jaeger hoặc quy trình quản lý index được tài liệu hóa cho phiên bản đang chạy.

## Quy trình cutover có kiểm soát

### Giai đoạn 1: xác nhận baseline

1. Gửi trace canary qua OTLP vào Jaeger memory mode.
2. Lưu Trace ID, service name, span count, status và timestamp.
3. Query lại trace để xác nhận baseline hoạt động.
4. Restart Jaeger trong lab và xác nhận trace memory biến mất.
5. Ghi lại thời gian restart và kết quả.

### Giai đoạn 2: chuẩn bị persistent backend

1. Provision Elasticsearch/OpenSearch cluster.
2. Cấu hình disk/PVC, replica, snapshot và retention.
3. Tạo credential với quyền tối thiểu cần thiết.
4. Cấp TLS CA/certificate và xác minh kết nối.
5. Kiểm tra cluster health, index template và write/search path.

### Giai đoạn 3: thay storage config

1. Sao lưu config hiện tại và ghi lại image/version.
2. Thay memory backend bằng Elasticsearch hoặc OpenSearch backend.
3. Đặt `jaeger_storage_exporter.trace_storage` và `jaeger_query.storage.traces` cùng trỏ tới backend mới.
4. Giữ nguyên OTLP receiver, processor, sampling và Service endpoints.
5. Cập nhật Secret/volume mount cho auth/TLS nếu cần.
6. Kiểm tra config được mount đúng vào Pod mới.

### Giai đoạn 4: gửi canary và xác minh

1. Khởi động một Jaeger instance hoặc rollout trong staging.
2. Kiểm tra startup logs, storage connection và exporter initialization.
3. Gửi trace canary có Trace ID được biết trước.
4. Chờ write/refresh visibility theo backend và cấu hình.
5. Query trực tiếp theo Trace ID.
6. Xác minh span count, parent-child, service name, attributes và status.
7. Gửi thêm trace thành công, trace lỗi và trace qua nhiều service.

### Giai đoạn 5: chuyển traffic

Chỉ chuyển traffic production sau khi canary và storage checks đạt. Với deployment nhiều replica, rollout có kiểm soát và xác nhận mỗi Pod dùng cùng config/secret. Theo dõi exporter failures, storage write latency, index rejection, Query latency, disk usage và OTLP error rate.

Trace đã nằm trong memory backend trước cutover không tự xuất hiện trong persistent backend. Nếu cần giữ dữ liệu đó, không terminate instance cũ trước khi xác định phương án export/re-ingest khả thi. Nếu không có quy trình được hỗ trợ, thông báo rõ mốc bắt đầu lưu bền vững và retention của dữ liệu cũ.

## Kiểm tra sau khi restart Jaeger

Đây là phần xác nhận trọng tâm của bài thực hành. Mục đích là chứng minh trace đã được ghi vào backend ngoài process và Query sau restart vẫn đọc được cùng dữ liệu.

### Tạo trace canary có thể nhận diện

Gửi một request test với:

- `service.name` ổn định, ví dụ `jaeger-persistence-lab`.
- Operation rõ ràng, ví dụ `persistence.check`.
- Một attribute marker không chứa secret, ví dụ `test.run_id=storage-cutover-01`.
- Một root span và ít nhất hai child spans.
- Trace ID được ghi lại ở phía client/test harness.

Không dùng dữ liệu production nhạy cảm làm canary. Lưu Trace ID và thời điểm gửi ở UTC.

### Xác minh trước restart

1. Gọi Trace ID lookup từ Jaeger Query.
2. Xác nhận trace có đủ số span mong đợi.
3. Kiểm tra root/child relationship và duration.
4. Kiểm tra marker attribute và service name.
5. Xác nhận không có exporter/storage errors trong logs.

Nếu backend là Elasticsearch/OpenSearch, document có thể chưa searchable ngay sau write ACK do refresh interval. Đợi thời gian visibility bình thường trước khi đánh giá; không ép refresh liên tục trong production. Ghi lại thời gian từ OTLP send tới Search visibility.

### Restart Jaeger Collector/Query

Trong lab, restart Pod Jaeger sau khi canary đã được xác nhận trong storage:

```bash
kubectl rollout restart deployment/jaeger -n observability
kubectl rollout status deployment/jaeger -n observability
kubectl get pods -n observability -l app=jaeger
```

Tên Deployment, namespace và label chỉ là ví dụ; thay theo manifest thực tế. Nếu Collector và Query là các Deployment riêng, restart từng vai trò theo kế hoạch và xác minh Service endpoints sau mỗi bước. Không restart storage cluster cùng lúc trong bài test này; cần tách phạm vi để biết lớp nào gây lỗi.

Sau khi Pod mới Ready:

1. Gọi lại cùng Query endpoint.
2. Truy vấn đúng Trace ID canary cũ.
3. Xác nhận span count và attributes không đổi.
4. Gửi một trace mới để xác nhận ingest sau restart.
5. So sánh thời gian Query và exporter metrics trước/sau restart.

Nếu trace cũ còn truy vấn được và trace mới cũng được ghi, persistent backend đã vượt qua restart test ở cấp Jaeger process. Điều này chưa chứng minh storage node failure hoặc disaster recovery đã được kiểm thử.

### Restart storage node riêng biệt

Trong staging, có thể kiểm tra restart một data node theo quy trình vận hành của Elasticsearch/OpenSearch. Trước khi làm:

- Xác nhận replica allocation và cluster health.
- Xác nhận snapshot gần nhất và khả năng restore.
- Kiểm tra PodDisruptionBudget/maintenance policy của storage operator.
- Chỉ restart một node theo thứ tự được backend hỗ trợ.
- Theo dõi shard relocation, write rejections và Query availability.

Sau restart, kiểm tra lại canary Trace ID và cluster health. Không restart đồng thời toàn bộ data nodes để “chứng minh persistence”; đó là một bài disaster recovery riêng cần kế hoạch và môi trường phù hợp.

## Persistence, replication và backup không giống nhau

| Lớp bảo vệ | Bảo vệ trước | Không bảo vệ đầy đủ trước |
|---|---|---|
| Persistent volume | Pod/process restart và node replacement theo khả năng của storage platform | Xóa nhầm index, corruption, mất toàn bộ zone/region |
| Replica shards/nodes | Một số lỗi node/shard và tăng khả năng đọc | Xóa nhầm được replicate, lỗi logic, mất cả cluster |
| Snapshot/backup | Khôi phục dữ liệu sau xóa nhầm hoặc sự cố lớn trong phạm vi snapshot | Dữ liệu mới hơn snapshot; backup chưa thử restore |
| Cross-zone/region replication | Một số lỗi zone/region theo topology | Misconfiguration hoặc thao tác phá hủy được replicate |

Một bài test restart Jaeger chỉ xác nhận process không còn là nơi duy nhất giữ dữ liệu. Để chứng minh backup, cần thực hiện restore vào cluster/namespace cô lập và xác minh trace canary có thể query. Để chứng minh HA, cần test node failure/failover theo quy trình riêng.

## Kiểm tra retention và dung lượng

Persistent storage sẽ tiếp tục tăng dung lượng nếu không có retention. Ước lượng ban đầu:

```text
required_disk ≈ daily_ingested_bytes × retention_days × index_overhead × replica_factor
```

Đây là mô hình thô; cần tính compression, shard/segment overhead, translog, merge headroom, snapshot staging và tăng trưởng traffic. Dùng dữ liệu đo được từ cluster thay vì suy ra chỉ từ số span.

Kiểm tra:

- Retention phù hợp với thời gian điều tra incident.
- ILM/ISM policy không xóa index quá sớm.
- Index rollover và aliases được quản lý nhất quán.
- Disk watermarks và shard allocation có cảnh báo.
- Snapshot có lịch, retention riêng và repository nằm ngoài failure domain của cluster.
- Có quy trình restore được diễn tập.

Nếu retention ngắn hơn thời gian cần điều tra, trace có thể tồn tại sau restart nhưng biến mất vài ngày sau đó. Persistence không có nghĩa lưu vô thời hạn.

## Kubernetes: kiểm tra cấu hình và trạng thái Pod

Khi triển khai Jaeger trên Kubernetes, kiểm tra các lớp sau:

| Lớp | Cần xác minh |
|---|---|
| ConfigMap/Secret | Config Jaeger mới được mount; credential/TLS secret đúng version |
| Deployment | Image/version, args, replicas và rollout status |
| Service | Query/OTLP port trỏ đúng Pod và port name |
| NetworkPolicy | Jaeger Pod được phép kết nối tới storage endpoint |
| DNS | Service name của Elasticsearch/OpenSearch resolve đúng |
| PVC/storage | Storage nodes dùng PVC, claim Bound và volume không bị thay bằng emptyDir |
| Resources | Jaeger có CPU/memory đủ để encode/export; storage node có capacity |
| Probes | Readiness chỉ báo Ready khi component khởi tạo phù hợp; không liveness phụ thuộc storage outage một cách gây restart loop |

Một số lệnh kiểm tra:

```bash
kubectl get deploy,pods,svc -n observability
kubectl describe pod <jaeger-pod> -n observability
kubectl logs deploy/jaeger -n observability --tail=200
kubectl get pvc -n observability
kubectl get events -n observability --sort-by=.lastTimestamp
```

Nếu dùng operator/Helm chart, kiểm tra rendered manifests và CR status. Không sửa Pod trực tiếp vì thay đổi sẽ mất ở lần reconcile/rollout tiếp theo; cập nhật nguồn cấu hình có thẩm quyền theo quy trình cluster.

## Chẩn đoán sự cố sau cutover

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Jaeger khởi động nhưng trace không ghi | Exporter trỏ sai backend hoặc storage auth/network lỗi | Kiểm tra config, DNS, TLS, credentials và exporter logs |
| Trace mới không thấy nhưng trace cũ còn | Receiver/pipeline/exporter mới lỗi | Gửi canary mới, kiểm tra OTLP receiver và storage write metrics |
| Trace mất sau restart | Query/exporter vẫn dùng memory hoặc backend data path ephemeral | Xác nhận cả exporter và Query cùng trỏ persistent backend; kiểm tra PVC/disk |
| Ingest thành công nhưng Query rỗng | Query extension trỏ backend/index khác exporter | So sánh `trace_storage` và `storage.traces` backend name |
| Trace xuất hiện chậm | Index refresh, async write buffer hoặc Ingester lag | Đo write-to-search visibility, kiểm tra bulk queue và refresh |
| Storage trả 401/403 | Credential thiếu/sai quyền hoặc secret mount cũ | Kiểm tra auth, secret version và role permissions |
| TLS handshake lỗi | CA/hostname/SNI hoặc protocol mismatch | Kiểm tra certificate chain, endpoint DNS và TLS config |
| Index write bị reject | Mapping conflict, disk watermark hoặc bulk request quá lớn | Xem per-item errors, disk health và span payload |
| Cluster `yellow` | Replica shard chưa allocation | Kiểm tra node count, allocation rules và replica settings |
| Cluster `red` | Primary shard không allocation | Ưu tiên khôi phục shard/data theo runbook backend |
| Pod Jaeger restart loop khi storage outage | Liveness probe phụ thuộc backend hoặc startup config lỗi | Tách process liveness khỏi dependency health; kiểm tra events |
| Dữ liệu mất sau node replacement | Storage dùng ephemeral volume hoặc PVC reclaim/lifecycle sai | Kiểm tra StatefulSet/PVC, PV reclaim policy và snapshot |
| Trace cũ không còn sau vài ngày | Retention/ILM/ISM đã xóa index | Kiểm tra retention và archive/snapshot policy |
| Canary trace thiếu span | Sampling, exporter failure hoặc request chưa hoàn tất | Kiểm tra sampling, span count và client export status |

### Quy trình khoanh vùng

1. Xác nhận Pod Jaeger đang dùng đúng config version và image.
2. Kiểm tra exporter backend name và Query backend name có khớp.
3. Kiểm tra storage DNS, TLS, auth và cluster health.
4. Gửi trace canary mới và lưu Trace ID.
5. Kiểm tra exporter/storage write logs và metrics.
6. Chờ search visibility theo backend, rồi Query bằng Trace ID.
7. Restart Jaeger process trong lab/staging và Query lại trace cũ.
8. Nếu trace mất, kiểm tra memory backend, ephemeral disk, PVC và index lifecycle.
9. Nếu trace tồn tại sau restart, thực hiện restore test riêng để xác minh backup.

## Thực hành tổng hợp

### Bài 1: chứng minh memory storage là ephemeral

1. Khởi động Jaeger v2 với memory backend.
2. Gửi một trace gồm root và hai child spans.
3. Ghi Trace ID và kiểm tra trên Query UI/API.
4. Restart Jaeger process/Pod.
5. Query lại Trace ID cũ và ghi nhận dữ liệu không còn.
6. Gửi trace mới để xác nhận receiver hoạt động sau restart.

### Bài 2: provision persistent backend

1. Tạo Elasticsearch/OpenSearch lab cluster.
2. Dùng persistent volume cho data node nếu chạy trong Kubernetes.
3. Cấu hình network, TLS và credential.
4. Xác nhận cluster health và index permissions.
5. Kiểm tra snapshot repository hoặc backup service đã được cấu hình.

### Bài 3: cutover Jaeger v2

1. Sao lưu config memory hiện tại.
2. Khai báo `jaeger_storage` backend mới.
3. Chuyển `jaeger_storage_exporter.trace_storage` sang backend mới.
4. Chuyển `jaeger_query.storage.traces` sang cùng backend.
5. Giữ nguyên OTLP receiver và pipeline khác.
6. Rollout Jaeger và kiểm tra logs/probes.

### Bài 4: kiểm tra trace sau restart

1. Gửi trace canary có marker attribute và lưu Trace ID.
2. Query trước restart, kiểm tra đủ span và quan hệ.
3. Restart Jaeger Collector/Query Pod.
4. Chờ Pod Ready và storage Search visibility.
5. Query lại Trace ID cũ, đối chiếu span count/attributes.
6. Gửi trace mới để xác nhận ingest tiếp tục.
7. Ghi kết quả và thời gian visibility.

### Bài 5: kiểm tra storage durability

1. Trong staging, xác nhận PVC và shard replica state.
2. Restart một storage node theo runbook backend.
3. Theo dõi cluster health và shard relocation.
4. Query lại canary trace.
5. Thực hiện snapshot restore vào môi trường cô lập.
6. Query trace sau restore và ghi RPO/RTO quan sát được.

Không restart toàn bộ storage cluster hoặc xóa index production để làm bài tập. Dùng dữ liệu test và môi trường được phép.

## Tiêu chí hoàn thành bài thực hành

| Tiêu chí | Kết quả cần đạt |
|---|---|
| Baseline memory | Trace được tìm thấy trước restart và mất sau restart như dự kiến |
| Backend bền vững | Elasticsearch/OpenSearch cluster healthy, có disk/PVC hoặc managed durability |
| Cấu hình Jaeger | Exporter và Query cùng trỏ backend mới |
| Ingest | OTLP canary được tiếp nhận, storage write không lỗi |
| Query trước restart | Trace ID lookup trả đủ span mong đợi |
| Query sau restart | Cùng Trace ID vẫn trả dữ liệu sau Jaeger restart |
| Trace integrity | Span count, service, operation, parent-child và marker attribute khớp |
| Storage lifecycle | Retention, rollover, replica và snapshot policy được xác định |
| Backup recovery | Nếu thuộc phạm vi bài, restore snapshot vào môi trường cô lập thành công |
| Handoff | Ghi rõ cấu hình, Trace ID canary, thời gian kiểm tra và giới hạn đã biết |

Một bài test chỉ restart Jaeger process đạt tiêu chí persistence qua process restart; chưa đạt tiêu chí backup recovery nếu chưa restore snapshot. Ghi rõ phạm vi đã kiểm tra.

## Checklist production

- [ ] Memory storage chỉ dùng cho lab/test hoặc workload chấp nhận mất dữ liệu khi restart.
- [ ] Persistent backend được provision và sizing theo ingest rate/retention.
- [ ] Storage data nodes dùng persistent volume hoặc managed storage có durability được xác minh.
- [ ] Có replica/shard allocation phù hợp với availability target.
- [ ] Có snapshot/backup repository độc lập và lịch retention.
- [ ] Đã thử restore snapshot trong môi trường cô lập.
- [ ] Jaeger storage exporter và Query extension tham chiếu cùng backend.
- [ ] OTLP receiver, pipeline và endpoint được giữ ổn định trong cutover.
- [ ] Credential được lưu trong Secret/secret manager, không hardcode vào ConfigMap/Git.
- [ ] TLS và network policy bảo vệ kết nối Jaeger-storage.
- [ ] Index template/mapping và rollover/retention phù hợp Jaeger version.
- [ ] Có cảnh báo storage cluster health, disk watermark, shard allocation và bulk rejections.
- [ ] Có cảnh báo Jaeger exporter errors, queue và Query failures.
- [ ] Trace canary được query trước/sau restart với Trace ID đã lưu.
- [ ] Đã xác nhận dữ liệu memory cũ không tự chuyển sang persistent backend.
- [ ] Có cutover timestamp và chính sách cho trace lịch sử.
- [ ] Đã phân biệt process restart test, storage node failure test và backup restore test.
- [ ] Runbook ghi rõ endpoint, backend, retention, snapshot và quy trình rollback.

## Nguyên tắc ghi nhớ

Memory storage của Jaeger v2 giữ trace trong process và mất dữ liệu khi process restart. Muốn trace tồn tại sau restart, cần chuyển cả exporter ghi và Query đọc sang cùng một persistent backend như Elasticsearch/OpenSearch, đồng thời bảo đảm chính backend dùng persistent disk/managed durability, replica và backup. Dữ liệu đã nằm trong memory không tự được copy khi đổi config; phải xác định cutover và cách xử lý lịch sử. Xác minh bằng Trace ID canary trước/sau restart, kiểm tra span integrity và tách riêng kiểm thử process restart, storage failover cùng backup restore.

## Tài liệu tham khảo

- [Jaeger v2 Storage](https://www.jaegertracing.io/docs/2.23/storage/) — các backend storage, cấu hình và đặc điểm lưu trữ.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — `jaeger_storage`, `jaeger_query`, exporter và service pipelines.
- [Jaeger v2 Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) — cấu hình Elasticsearch, write mode, index lifecycle và retention.
- [Jaeger v2 OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) — cấu hình OpenSearch backend.
- [Kubernetes Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC lifecycle và storage classes.
- [Kubernetes StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — quản lý workload có state và persistent identity/storage.
- [OpenSearch Snapshot and Restore](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/index/) — snapshot repository và quy trình restore.
- [Elasticsearch Snapshot and Restore](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html) — backup, snapshot lifecycle và phục hồi index.
