# Nhân bản, phân bố pod và cập nhật cuốn chiếu

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn triển khai nhiều replica, phân bố pod trên các node hoặc zone và cập nhật Jaeger v2 theo chiến lược cuốn chiếu (rolling update). Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP và vận hành pipeline dựa trên OpenTelemetry Collector. Các thành phần ingest, query và storage có đặc tính tải, trạng thái và yêu cầu sẵn sàng khác nhau. Nhân bản giúp tăng khả năng phục vụ và chịu lỗi ở tầng ứng dụng, nhưng chỉ có tác dụng khi các pod không cùng phụ thuộc vào một node, một zone hoặc một backend duy nhất.

Kubernetes Deployment có thể tạo nhiều replica và thay pod khi cập nhật image hoặc cấu hình. Tuy nhiên, nếu scheduler đặt mọi replica trên cùng node, một sự cố node vẫn có thể làm mất toàn bộ năng lực của thành phần đó. Nếu rolling update loại pod cũ trước khi pod mới sẵn sàng, ingestion có thể bị gián đoạn hoặc query bị giảm năng lực. Cần phối hợp replica count, topology spread, anti-affinity, readiness, PodDisruptionBudget (PDB), graceful shutdown và chiến lược rollout.

## 1. Xác định thành phần nào cần nhân bản

Trước khi tăng replica, hãy phân loại thành phần trong deployment Jaeger v2:

| Thành phần | Đặc tính | Cách triển khai thường cân nhắc |
|---|---|---|
| OTLP receiver / Collector pipeline | Nhận và xử lý span; thường có thể chạy stateless nếu state nằm ngoài process | Nhiều replica sau Service hoặc gateway cân bằng tải |
| Query/API | Nhận yêu cầu tìm kiếm và đọc trace từ storage | Nhiều replica nếu backend và truy vấn chịu được tải |
| UI | Phục vụ giao diện người dùng | Có thể scale ngang sau ingress/service |
| Storage backend | Giữ dữ liệu trace, index và metadata | Dùng kiến trúc HA riêng của backend; không coi việc nhân bản Jaeger pod là nhân bản storage |
| Kafka hoặc queue trung gian nếu có | Giữ message và tiến độ consumer | Quản lý replication, partition và consumer group theo thiết kế broker |

Jaeger v2 dùng pipeline Collector và các extension được build trong distribution. Tên process, component và cách tách workload phụ thuộc cấu hình triển khai. Một số bản cài đặt chạy nhiều chức năng trong cùng workload; một số tách ingest và query thành các workload riêng. Hãy kiểm tra topology thực tế trước khi áp dụng mẫu Deployment.

Nhân bản Collector có thể tăng khả năng nhận và xử lý span nếu các replica dùng cùng cấu hình, cùng backend và không giữ state bắt buộc trong bộ nhớ cục bộ. Query replica có thể tăng số request đọc đồng thời, nhưng không tự tăng năng lực storage. Nếu storage đã bão hòa CPU, IOPS hoặc connection pool, thêm Query pod có thể làm backend quá tải hơn.

Không dùng số replica của Jaeger để suy ra độ bền dữ liệu. Replica Collector không thay thế persistent queue, Kafka replication, storage replication hoặc backup. Mỗi tầng cần mục tiêu sẵn sàng và khôi phục riêng.

## 2. Chọn số replica dựa trên tải và mục tiêu sẵn sàng

Một Deployment chỉ có một replica tạo điểm lỗi đơn ở tầng pod. Tăng lên hai hoặc ba replica có thể cho phép tiếp tục phục vụ khi một pod hoặc node gặp sự cố, nhưng chỉ khi lưu lượng được phân phối và các replica còn lại đủ năng lực.

Khi chọn replica count, xem xét:

- Lưu lượng OTLP trung bình và đỉnh, tính theo request/giây hoặc span/giây.
- CPU và memory của mỗi pod trong giờ cao điểm.
- Kích thước batch, queue, retry và thời gian export.
- Số request query đồng thời và độ trễ p95/p99.
- Thời gian khởi động, nạp cấu hình và readiness.
- Số node/zone thực sự có thể chạy workload.
- Khả năng của storage, Kafka, network và load balancer.

Ví dụ, nếu ba Collector pod mỗi pod xử lý ổn định 4.000 span/giây ở mức tài nguyên mục tiêu, năng lực danh nghĩa là 12.000 span/giây. Nhưng không nên lập kế hoạch sát mức đó: cần headroom cho một pod bị mất, traffic burst, retry và thời gian rollout.

Một phép tính đơn giản cho tình huống mất một replica là: năng lực còn lại bằng số replica còn sống nhân với năng lực đo được của một pod. Năng lực còn lại phải lớn hơn tải đỉnh cần tiếp nhận, có tính đến overhead và giới hạn downstream.

Nếu mục tiêu là chịu được mất một zone, hãy tính số replica còn lại sau khi toàn bộ pod của zone đó không khả dụng. Ba replica nằm ở ba zone khác nhau có thể duy trì hai replica sau sự cố một zone; ba replica cùng zone thì không.

## 3. Phân bố pod trên node và zone

Kubernetes scheduler có thể đặt pod dựa trên tài nguyên và các ràng buộc scheduling. Nếu không khai báo chiến lược phân bố, nhiều replica có thể tập trung trên cùng node hoặc zone do trạng thái cluster tại thời điểm scheduling.

Có hai cơ chế thường dùng:

- **Pod topology spread constraints:** giới hạn mức chênh lệch số pod giữa các topology domain như zone hoặc hostname.
- **Pod anti-affinity:** yêu cầu hoặc ưu tiên pod không nằm cùng node/zone với pod có label tương ứng.

Topology spread phù hợp khi muốn mô tả mức phân bố cân bằng trên nhiều domain. Anti-affinity phù hợp khi cần tránh đặt hai replica cùng một miền lỗi. Có thể kết hợp cả hai, nhưng cần hiểu ràng buộc cứng có thể khiến pod Pending nếu cluster không đủ node hoặc tài nguyên.

Ví dụ topology spread cho workload Collector:

| Trường cấu hình | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| replicas | 3 | Chạy ba pod Collector |
| topologyKey | topology.kubernetes.io/zone | Cân bằng theo zone |
| maxSkew | 1 | Chênh lệch số pod giữa các zone tối đa một |
| whenUnsatisfiable | DoNotSchedule | Không xếp lịch nếu không đáp ứng ràng buộc |
| labelSelector | app=jaeger-collector | Chỉ tính pod cùng workload |

Đây là mô tả cấu hình scheduling, không phải manifest Jaeger v2 hoàn chỉnh. Cần áp dụng vào pod template đúng của deployment. Với cluster chỉ có một zone, ràng buộc zone ở chế độ DoNotSchedule có thể làm pod không được xếp lịch. Chọn whenUnsatisfiable phù hợp với topology thật và mục tiêu sẵn sàng.

Kubernetes chỉ cân bằng theo topology domain có label tương ứng. Kiểm tra node labels và số node đủ điều kiện scheduling trước khi áp dụng.

## 4. Dùng pod anti-affinity khi cần tách replica khỏi cùng node

Pod anti-affinity cho phép yêu cầu pod cùng workload không nằm chung một topology domain. Một quy tắc preferred chỉ tạo ưu tiên cho scheduler; một quy tắc required tạo ràng buộc bắt buộc.

Ví dụ cấu hình preferred anti-affinity theo hostname có các trường chính:

- podAntiAffinity.preferredDuringSchedulingIgnoredDuringExecution
- weight bằng 100
- topologyKey là kubernetes.io/hostname
- labelSelector khớp app=jaeger-collector

Cấu hình này khuyến khích các Collector pod nằm trên node khác nhau. Nếu muốn bắt buộc tách node, có thể dùng requiredDuringSchedulingIgnoredDuringExecution, nhưng khi số node khả dụng nhỏ hơn replica count hoặc tài nguyên không đủ, một số pod sẽ Pending.

Cân nhắc:

- **Preferred anti-affinity:** linh hoạt hơn; pod vẫn có thể chạy cùng node nếu cluster thiếu lựa chọn.
- **Required anti-affinity:** cô lập lỗi mạnh hơn nhưng có thể làm giảm khả năng schedule và rollout.
- **Topology theo hostname:** tránh lỗi node.
- **Topology theo zone:** tránh lỗi zone, nhưng đòi hỏi nhiều zone và cấu hình cloud/provider phù hợp.

Không áp dụng anti-affinity cứng mà không kiểm tra capacity. Trong rolling update, Kubernetes có thể cần chạy pod mới trước khi xóa pod cũ; required anti-affinity cộng với số node ít có thể làm rollout bị kẹt.

## 5. Readiness, liveness và startup probe

Probe quyết định Kubernetes có đưa pod vào Service endpoints, có khởi động lại container hoặc có chờ ứng dụng khởi động đủ lâu hay không.

- **Readiness probe:** pod có sẵn sàng nhận traffic không?
- **Liveness probe:** process có còn hoạt động và cần được restart không?
- **Startup probe:** ứng dụng đã hoàn tất giai đoạn khởi động chưa?

Với Collector/ingest, readiness nên phản ánh khả năng nhận và xử lý request theo thiết kế. Nếu pod chưa nạp được cấu hình hoặc listener chưa mở, không nên đưa vào Service. Với Query, readiness có thể cần kiểm tra thành phần phục vụ truy vấn đã khởi tạo. Tuy nhiên, không nhất thiết đưa mọi dependency storage vào liveness; storage tạm thời mất kết nối không nên khiến Kubernetes restart liên tục tất cả pod.

Chỉ dùng endpoint health thực sự được bật trong Jaeger v2 distribution hoặc health extension đang cấu hình. Không giả định mọi binary đều expose cùng một path hoặc cùng một port.

Readiness và liveness không nhất thiết dùng cùng một điều kiện. Readiness có thể loại pod khỏi Service khi pod không thể phục vụ; liveness chỉ nên phát hiện process bị treo hoặc trạng thái không thể tự phục hồi. Nếu liveness phụ thuộc trực tiếp vào storage, một sự cố storage có thể tạo restart storm, làm giảm năng lực ingest đúng lúc hệ thống cần giữ pod ổn định.

## 6. Service và cân bằng tải giữa các replica

Sau khi có nhiều pod, Service cung cấp endpoint ổn định để ứng dụng hoặc gateway gửi traffic. Với OTLP, client có thể gửi tới Service nội bộ thay vì địa chỉ pod cụ thể. Kubernetes cập nhật EndpointSlice khi readiness thay đổi.

Một số điểm cần xác minh:

- Service selector chỉ chọn đúng workload.
- Pod chưa Ready không nhận traffic từ Service thông thường.
- Port name/targetPort khớp listener thực tế.
- gRPC load balancing và connection reuse có thể làm traffic phân bố không đều giữa các pod.
- Client có retry/backoff phù hợp khi một endpoint bị loại hoặc connection reset.
- NetworkPolicy cho phép đúng nguồn gọi và đích cần thiết.

Kết nối gRPC dài hạn có thể giữ một channel tới một backend trong thời gian dài, nên số request giữa các pod không nhất thiết chia đều. Nếu cần phân phối tải, xem xét hành vi client-side load balancing, proxy/gateway và metrics theo từng pod.

Không gửi traffic trực tiếp tới pod IP được hardcode. Dùng Service DNS hoặc endpoint discovery do Kubernetes quản lý để pod có thể thay thế trong rollout.

## 7. PodDisruptionBudget bảo vệ khi bảo trì node

PodDisruptionBudget (PDB) giới hạn số pod có thể bị gián đoạn đồng thời do voluntary disruption, chẳng hạn drain node hoặc một số thao tác bảo trì có kiểm soát. PDB không ngăn lỗi node bất ngờ, kernel crash hoặc zone outage.

Ví dụ PDB cho Collector ba replica:

| Trường | Giá trị minh họa |
|---|---|
| apiVersion | policy/v1 |
| kind | PodDisruptionBudget |
| metadata.name | jaeger-collector |
| spec.minAvailable | 2 |
| selector | app=jaeger-collector |

Với ba replica và minAvailable bằng hai, Kubernetes sẽ hạn chế các voluntary disruption làm số pod sẵn sàng giảm dưới hai. Điều này giúp node drain có thể phải chờ nếu không còn đủ pod thay thế.

PDB cần phối hợp với:

- Replica count và readiness.
- Node capacity để schedule pod thay thế.
- Topology spread và anti-affinity.
- Quy trình nâng cấp cluster và drain node.
- Thời gian startup của Jaeger v2.

PDB không phải cơ chế điều khiển rolling update của Deployment theo cùng cách với maxUnavailable. Deployment rollout có chiến lược riêng; PDB chủ yếu áp dụng cho eviction do voluntary disruption. Hãy cấu hình cả hai theo mục tiêu sẵn sàng thay vì cho rằng PDB một mình bảo vệ mọi lần rollout.

## 8. Rolling update với maxSurge và maxUnavailable

Deployment hỗ trợ rolling update bằng cách tạo ReplicaSet mới và thay dần pod cũ. Hai tham số quan trọng:

- **maxSurge:** số pod vượt quá replica count mong muốn có thể được tạo trong lúc cập nhật.
- **maxUnavailable:** số pod tối đa có thể không sẵn sàng trong quá trình rollout.

Ví dụ chiến lược cho ba replica:

| Tham số | Giá trị |
|---|---:|
| replicas | 3 |
| strategy.type | RollingUpdate |
| maxSurge | 1 |
| maxUnavailable | 0 |

Kubernetes có thể tạo thêm một pod mới trước khi loại pod cũ; không chủ động giảm số pod Ready dưới ba theo giới hạn rollout. Tuy nhiên, điều này chỉ hoạt động nếu cluster có tài nguyên và topology đủ để schedule pod mới.

Nếu maxSurge bằng không và maxUnavailable lớn hơn không, Kubernetes có thể xóa pod cũ trước để tạo chỗ cho pod mới. Điều này tiết kiệm tài nguyên nhưng làm giảm capacity trong rollout. Với ingest telemetry, giảm capacity có thể tạo queue backlog hoặc tăng retry.

Một rolling update an toàn cần:

1. Image mới được pin theo version hoặc digest.
2. Config và Secret tương thích với binary mới.
3. Pod mới khởi động và vượt qua startup/readiness probe.
4. Service chỉ gửi traffic tới pod Ready.
5. Pod cũ ngừng nhận request mới và có thời gian hoàn tất request đang xử lý.
6. Exporter/queue được flush hoặc lưu bền vững theo cấu hình.
7. Rollout theo dõi lỗi, latency, dropped spans và storage writes.

Không chỉ nhìn trạng thái Deployment là Available. Hãy xác minh telemetry thực sự tiếp tục đi qua pod mới và trace mới có thể truy vấn.

## 9. Graceful shutdown để hạn chế mất span

Khi rolling update thay pod, Kubernetes gửi tín hiệu kết thúc tới container và sau thời gian grace period sẽ buộc dừng process. Nếu Collector đang giữ batch hoặc exporter queue trong bộ nhớ, dừng đột ngột có thể làm mất dữ liệu chưa gửi.

Cần cấu hình và kiểm tra:

- terminationGracePeriodSeconds đủ dài cho shutdown thực tế.
- Ứng dụng xử lý SIGTERM và ngừng nhận request mới.
- Pipeline flush dữ liệu đang chờ nếu component hỗ trợ.
- Exporter retry và timeout không vượt quá thời gian shutdown.
- Persistent queue hoặc Kafka được dùng khi cần bảo vệ backlog qua restart.
- preStop hook chỉ thực hiện thao tác đã kiểm chứng và không giữ pod quá lâu.

Ví dụ chính sách thời gian dừng:

| Trường | Giá trị minh họa |
|---|---|
| terminationGracePeriodSeconds | 60 |
| preStop action | Chờ ngắn để drain traffic nếu quy trình hỗ trợ |
| Shutdown handler | Ngừng nhận request mới, flush pipeline và kết thúc có kiểm soát |

Thời gian chờ trong preStop không tự flush span và không thay thế graceful shutdown của ứng dụng. Cần xác minh entrypoint, signal handling và shutdown behavior của image đang dùng. Không thêm preStop sleep dài tùy tiện vì nó tiêu thụ thời gian grace period và có thể làm rollout chậm hơn.

Đối với gRPC, cần cho client và server thời gian kết thúc request đang chạy. Readiness có thể được chuyển sang false trước khi process dừng để Service ngừng gửi kết nối mới; cách thực hiện phụ thuộc endpoint và lifecycle của workload.

## 10. Cập nhật cấu hình mà không tạo pod dùng cấu hình lẫn lộn

ConfigMap hoặc Secret thay đổi không phải lúc nào cũng tự khởi động lại pod hoặc làm ứng dụng nạp cấu hình mới. Nếu Jaeger v2 chỉ đọc cấu hình lúc khởi động, pod đang chạy có thể tiếp tục dùng bản cũ trong khi pod mới dùng bản mới.

Để rollout có kiểm soát:

- Version hóa ConfigMap/Secret hoặc dùng checksum annotation trong pod template.
- Thay đổi image và cấu hình theo một release có thể truy vết.
- Đảm bảo mọi replica dùng cùng schema và backend compatibility.
- Không thay đổi endpoint storage theo cách chỉ một phần pod có thể truy cập.
- Theo dõi log startup để biết pod nạp đúng config.
- Giữ lại revision trước để rollback.

Checksum annotation thường được Helm template tính từ nội dung cấu hình. Nếu checksum không đổi hoặc không được render trong pod template, cập nhật ConfigMap có thể không tạo ReplicaSet mới. Không điền một chuỗi cố định rồi kỳ vọng Kubernetes tự phát hiện nội dung ConfigMap thay đổi.

Khi đổi cấu hình pipeline, hãy đánh giá khả năng tương thích dữ liệu giữa phiên bản cũ và mới. Nếu mapping hoặc schema storage thay đổi, rollout từng pod có thể khiến hai phiên bản cùng ghi theo hai định dạng khác nhau. Cần có kế hoạch migration tương thích hoặc chuyển đổi theo giai đoạn.

## 11. Canary và kiểm soát rủi ro khi nâng cấp

Với thay đổi lớn về Jaeger v2, Collector component, storage exporter hoặc schema, rolling update thông thường có thể chưa đủ để phát hiện lỗi sớm. Canary cho phép đưa một phần nhỏ traffic hoặc một nhóm service qua phiên bản mới trước khi mở rộng.

Một quy trình canary:

1. Dựng workload mới với image/config mới và nhãn riêng.
2. Kiểm tra health, readiness, resource usage và kết nối storage.
3. Gửi trace thử nghiệm qua OTLP tới canary.
4. Xác nhận trace có đủ span, attributes, events và status trong Query.
5. Chuyển một phần traffic được kiểm soát tới canary.
6. So sánh accepted/refused spans, exporter failures, queue, latency và dropped spans với baseline.
7. Mở rộng traffic nếu các chỉ số ổn định.
8. Quay lại phiên bản cũ nếu lỗi hoặc dữ liệu mất vượt ngưỡng.

Canary có thể dùng Service riêng, gateway routing hoặc cơ chế phân phối traffic của mesh/ingress. Không chia traffic bằng cách tạo hai Service selector trùng nhau rồi giả định tỷ lệ luôn chính xác; cần biết cách client hoặc proxy chọn endpoint.

Nếu hai phiên bản ghi cùng storage, kiểm tra tương thích schema và semantics trước khi chạy song song. Canary không an toàn nếu phiên bản mới thực hiện migration phá vỡ khả năng đọc của phiên bản cũ.

## 12. Autoscaling và giới hạn của scale ngang

HorizontalPodAutoscaler (HPA) có thể tăng hoặc giảm replica dựa trên CPU, memory hoặc custom/external metrics. Với Collector, CPU có thể tăng khi traffic tăng, nhưng CPU không phản ánh mọi dạng nghẽn. Queue size, exporter failures, receiver throughput hoặc downstream latency có thể là tín hiệu hữu ích hơn nếu metrics được cung cấp và adapter autoscaling hỗ trợ.

Khi thiết kế HPA:

- Đặt minReplicas đủ để đáp ứng mục tiêu sẵn sàng.
- Đặt maxReplicas theo node capacity và giới hạn storage.
- Chọn metric có quan hệ với tải hoặc backlog.
- Dùng stabilization window để tránh scale lên xuống liên tục.
- Cấu hình scale-up/down behavior phù hợp với thời gian startup.
- Bảo đảm PodDisruptionBudget và topology constraints không xung đột với số replica.

Scale Collector có thể tăng số connection và bulk writer đồng thời tới storage. Nếu backend đã quá tải, HPA tăng pod sẽ làm lỗi 429 và retry tăng. Scale Query có thể tăng query concurrency và làm storage chịu nhiều scan hơn. Hãy theo dõi downstream trước khi nâng maxReplicas.

HPA cũng không thay thế queue. Khi storage tạm thời mất kết nối, tăng Collector replica không tự bảo vệ span nếu queue chỉ nằm trong RAM và không có backpressure/persistence phù hợp.

## 13. Quy trình cập nhật cuốn chiếu có kiểm chứng

Trước khi rollout:

1. Ghi lại image digest, cấu hình, replica count và revision hiện tại.
2. Xác nhận storage, Kafka hoặc queue còn khỏe và có capacity.
3. Kiểm tra topology, node capacity, PDB và resource requests/limits.
4. Xác nhận readiness/liveness/startup probes dùng endpoint thật.
5. Xác nhận shutdown timeout, queue flush và termination grace period.
6. Kiểm tra cấu hình mới và compatibility với storage/schema.
7. Chọn maxSurge/maxUnavailable phù hợp với capacity.

Trong rollout:

1. Theo dõi số pod Ready và pod Pending.
2. Xác nhận pod mới nạp đúng image/config.
3. Theo dõi Service endpoints và traffic distribution.
4. Kiểm tra OTLP accepted/refused, exporter failures và queue backlog.
5. Theo dõi storage write latency, errors và query latency.
6. Dừng rollout nếu dropped spans, errors hoặc latency vượt ngưỡng.

Sau rollout:

1. Xác nhận ReplicaSet mới đạt số replica mong muốn.
2. Gửi trace thử nghiệm qua OTLP.
3. Tìm trace bằng Query API/UI và kiểm tra đầy đủ span.
4. So sánh RED, queue, resource usage và backend load với baseline.
5. Xác nhận pod cũ đã dừng sạch và không còn backlog chưa được bàn giao.
6. Ghi lại kết quả và giữ revision trước trong cửa sổ rollback.

## 14. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod mới Pending | Required anti-affinity hoặc topology spread không thỏa; thiếu CPU/RAM/node | Xem scheduling events, node labels và resource requests |
| Tất cả replica nằm cùng node | Chưa có spread/anti-affinity hoặc topology labels thiếu | Kiểm tra node topology và pod constraints |
| Rollout đứng ở bước chờ Ready | Probe sai path/port, config lỗi, storage init chậm | Xem events, logs và probe endpoint |
| OTLP tăng lỗi khi rollout | Capacity giảm, Service endpoints thay đổi, shutdown gấp | Kiểm tra maxUnavailable, readiness và graceful termination |
| Trace bị mất khi pod bị thay | Queue chỉ ở RAM hoặc shutdown không flush | Kiểm tra queue persistence, exporter shutdown và dropped spans |
| PDB chặn node drain | minAvailable quá cao hoặc không đủ replica Ready | Kiểm tra PDB status và capacity thay thế |
| Storage quá tải sau khi scale | Nhiều Collector replica tạo thêm write concurrency | Kiểm tra 429, connection pool, queue và backend capacity |
| Query p95 tăng khi tăng Query replica | Backend bị tăng concurrency hoặc scan | Kiểm tra storage CPU/IOPS, query limits và cache |
| Config mới chỉ áp dụng một phần pod | ConfigMap không kích hoạt rollout hoặc checksum không đổi | Kiểm tra pod template, mounted config và revision |
| Rollout xong nhưng trace thiếu span | Partial write failure, sampling, processor/filter hoặc export drop | Đối chiếu receiver, exporter, storage item errors và Query |

Khi điều tra, phân biệt lỗi scheduling với lỗi ứng dụng. Pod Pending do topology constraint không thể được sửa bằng cách tăng timeout readiness. Ngược lại, pod Ready nhưng exporter không ghi được storage cần được xử lý ở pipeline và backend, không phải bằng anti-affinity.

## 15. Checklist nhân bản và cập nhật cuốn chiếu

- [ ] Đã xác định workload Jaeger v2 nào cần nhân bản và workload nào giữ state.
- [ ] Replica count dựa trên tải đo được và mục tiêu chịu lỗi.
- [ ] Collector và Query replica có resource requests/limits phù hợp.
- [ ] Pod được phân bố theo node/zone bằng topology spread hoặc anti-affinity.
- [ ] Các topology labels tồn tại và đủ domain để schedule.
- [ ] Ràng buộc required không làm pod mới Pending khi rollout.
- [ ] Service selector và targetPort khớp listener thực tế.
- [ ] Readiness, liveness và startup probes dùng health endpoint đã xác minh.
- [ ] Liveness không tạo restart storm khi storage tạm thời mất kết nối.
- [ ] PDB phù hợp replica count và quy trình node drain.
- [ ] maxSurge/maxUnavailable giữ đủ capacity trong rollout.
- [ ] Graceful shutdown có thời gian drain và flush phù hợp.
- [ ] Queue persistence được hiểu rõ; không coi replica Collector là bảo đảm durability.
- [ ] ConfigMap/Secret change kích hoạt rollout có kiểm soát.
- [ ] Canary được dùng khi thay đổi lớn hoặc rủi ro tương thích cao.
- [ ] HPA không scale vượt capacity của storage/Kafka.
- [ ] Sau rollout đã kiểm tra OTLP ingest và truy vấn lại trace qua Jaeger.
- [ ] Có revision trước, runbook rollback và ngưỡng dừng rollout.

Nhân bản pod chỉ tăng khả năng phục vụ khi replica được phân bố qua các miền lỗi và downstream còn đủ năng lực. Rolling update chỉ an toàn khi pod mới vượt readiness trước khi pod cũ rời traffic, đồng thời pod cũ có thời gian hoàn tất hoặc bàn giao dữ liệu đang chờ. Kết hợp topology spread, anti-affinity, PDB, probes, graceful shutdown và rollout metrics giúp Jaeger v2 duy trì ingest/query ổn định hơn trong lúc node được bảo trì hoặc phiên bản được nâng cấp.
