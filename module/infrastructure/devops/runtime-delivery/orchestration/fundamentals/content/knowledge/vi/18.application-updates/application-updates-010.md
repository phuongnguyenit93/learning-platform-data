# Phân định cơ chế điều phối với chiến lược phát hành chuyên sâu

Khi cập nhật ứng dụng trên Kubernetes, Deployment có thể tạo ReplicaSet mới, thay thế Pod cũ và duy trì số replica theo khai báo. Đây là cơ chế điều phối workload. Nhưng việc tạo Pod mới chưa trả lời được câu hỏi quan trọng của một lần phát hành: người dùng nào sẽ nhận phiên bản mới, bao nhiêu lưu lượng được chuyển sang, điều kiện nào cho phép tiếp tục và khi nào cần dừng hoặc quay lui.

Hai nhóm trách nhiệm này có liên quan nhưng khác nhau. **Cơ chế điều phối** duy trì và thay đổi trạng thái workload trong cluster. **Chiến lược phát hành** quyết định cách đưa phiên bản mới đến người dùng, mức độ phơi nhiễm rủi ro, cách đánh giá kết quả và điều kiện promote hoặc rollback. Kubernetes cung cấp một số cơ chế cập nhật cơ bản; các chiến lược chuyên sâu như blue-green, canary và progressive delivery thường cần thêm cấu hình routing, công cụ phân tích hoặc release controller.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu trạng thái mong muốn, scheduling, discovery, vòng đời workload, tự phục hồi và rollout. Bài học này tập trung vào việc phân định cơ chế điều phối với chiến lược phát hành chuyên sâu, từ đó chọn đúng thành phần cho từng trách nhiệm và tránh kỳ vọng một Deployment tự thực hiện mọi bước của quy trình release.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt orchestration của workload với release strategy và traffic management.
- Giải thích cách Deployment, ReplicaSet, Pod readiness và Service phối hợp khi cập nhật ứng dụng.
- So sánh RollingUpdate và Recreate trong Deployment.
- Mô tả cách blue-green, canary và progressive delivery kiểm soát mức độ tiếp xúc phiên bản mới.
- Nhận biết khi nào cần ingress, gateway, service mesh hoặc progressive delivery controller.
- Thiết kế điều kiện quan sát, promote, abort và rollback phù hợp với rủi ro phát hành.
- Xác định giới hạn của rollback khi có thay đổi dữ liệu hoặc dependency.

## 1. Hai lớp trách nhiệm trong một lần cập nhật

Một lần phát hành thường có hai câu hỏi riêng:

1. **Workload được thay đổi và duy trì như thế nào?** Đây là trách nhiệm của Kubernetes orchestration: tạo Pod, đặt Pod lên node, khởi chạy container, kiểm tra readiness, duy trì replica và xử lý vòng đời.
2. **Phiên bản mới được đưa đến người dùng như thế nào?** Đây là trách nhiệm của release strategy: thay thế toàn bộ hay từng phần, chuyển traffic theo tỷ lệ nào, đo metric gì, chờ bao lâu và điều kiện nào để tiếp tục hoặc quay lui.

| Khía cạnh | Cơ chế điều phối workload | Chiến lược phát hành |
|---|---|---|
| Mục tiêu | Đưa workload về trạng thái mong muốn | Giảm rủi ro khi đưa phiên bản mới đến người dùng |
| Đối tượng chính | Deployment, ReplicaSet, Pod, Service, scheduler, kubelet | Stable/canary version, traffic route, release gate, analysis |
| Câu hỏi | Có đủ Pod và Pod có Ready không? | Bao nhiêu người dùng nhận phiên bản mới và kết quả có đạt không? |
| Hành động | Tạo/xóa Pod, scheduling, restart, cập nhật endpoint | Chuyển traffic, pause, promote, abort, rollback |
| Tín hiệu | Replica counts, conditions, Pod status, readiness | Error rate, latency, business metrics, synthetic checks |
| Công cụ thường dùng | Kubernetes controllers và API resources | CI/CD, gateway/mesh, rollout controller, analysis tooling |

Hai lớp phối hợp với nhau. Một chiến lược canary có thể yêu cầu một nhóm Pod phiên bản mới; Kubernetes vẫn chịu trách nhiệm chạy và duy trì nhóm Pod đó. Ngược lại, Deployment có thể hoàn tất RollingUpdate nhưng release vẫn chưa thành công nếu lỗi nghiệp vụ tăng hoặc người dùng không thể hoàn tất giao dịch.

## 2. Kubernetes orchestration quản lý điều gì?

Kubernetes vận hành theo mô hình khai báo. Người vận hành mô tả trạng thái mong muốn trong resource; các controller quan sát trạng thái thực tế và điều chỉnh để hai trạng thái tiến gần nhau.

Với Deployment, các thành phần chính gồm:

- **Deployment controller:** quản lý rollout và các ReplicaSet tương ứng với Pod template.
- **ReplicaSet controller:** duy trì số lượng Pod theo replica mong muốn.
- **Scheduler:** chọn node phù hợp cho Pod chưa được gán node.
- **Kubelet và container runtime:** chuẩn bị Pod, mount volume và chạy container trên node.
- **Probe:** xác định ứng dụng đã khởi động, sẵn sàng nhận traffic hoặc cần restart hay chưa.
- **Service và EndpointSlice:** cung cấp địa chỉ ổn định và danh sách endpoint cho lưu lượng nội bộ.

Khi Pod template của Deployment thay đổi, Deployment controller tạo ReplicaSet mới và điều chỉnh số Pod giữa ReplicaSet cũ với mới theo update strategy. Readiness là tín hiệu quan trọng để xác định Pod mới có thể tham gia phục vụ.

Orchestration chịu trách nhiệm thực hiện thay đổi trạng thái và duy trì workload. Nó không tự hiểu một giao dịch nghiệp vụ có đúng hay không, cũng không tự quyết định 5% hay 50% người dùng nên nhận phiên bản mới.

## 3. Cơ chế cập nhật có sẵn của Deployment

Deployment hỗ trợ hai kiểu update strategy chính:

| Strategy | Cách hoạt động | Đặc điểm |
|---|---|---|
| RollingUpdate | Tạo Pod mới và giảm dần Pod cũ theo giới hạn surge/unavailable | Có thể duy trì một phần năng lực phục vụ trong lúc cập nhật |
| Recreate | Xóa Pod cũ trước, sau đó tạo Pod mới | Có khoảng gián đoạn; phù hợp khi hai phiên bản không thể chạy đồng thời |

### RollingUpdate

RollingUpdate là strategy mặc định của Deployment. Hai tham số quan trọng:

- **maxSurge:** số Pod vượt quá replica mong muốn có thể tồn tại trong quá trình cập nhật.
- **maxUnavailable:** số Pod tối đa có thể không Available trong quá trình cập nhật.

Ví dụ Deployment có bốn replica, maxSurge bằng 1 và maxUnavailable bằng 1. Controller có thể tạo thêm một Pod mới, chờ Pod đạt điều kiện Available rồi giảm một Pod cũ. Quá trình tiếp tục cho đến khi toàn bộ replica dùng Pod template mới.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
        version: v2
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
~~~

minReadySeconds yêu cầu Pod duy trì trạng thái Ready trong khoảng thời gian chỉ định trước khi được tính là Available. Nó giúp tránh coi một Pod vừa Ready thoáng qua là đã ổn định. progressDeadlineSeconds đặt thời hạn để Deployment báo rollout không tiến triển; nó không tự động rollback phiên bản.

Với tỷ lệ phần trăm, Kubernetes làm tròn maxSurge lên và maxUnavailable xuống. Ví dụ, ở Deployment một replica với mặc định 25%, maxSurge có thể thành một Pod còn maxUnavailable thành zero. Điều này cho phép tạo Pod mới trước khi xóa Pod cũ.

RollingUpdate điều khiển số Pod cũ/mới trong quá trình thay thế. Nó không phải traffic canary theo tỷ lệ người dùng. Khi Pod mới Ready và được Service đưa vào endpoint, traffic được phân phối theo cơ chế Service/dataplane; Deployment không có trường cấu hình để gửi chính xác 5% request đến phiên bản mới.

### Recreate

Với Recreate, controller xóa các Pod thuộc phiên bản cũ trước khi tạo Pod mới. Cách này tạo khoảng downtime nhưng tránh chạy đồng thời hai phiên bản. Nó có thể phù hợp khi hai phiên bản không tương thích với nhau do khóa tài nguyên, định dạng file hoặc giao thức nội bộ.

Recreate không phải blue-green. Blue-green duy trì hai môi trường riêng để có thể kiểm tra và chuyển traffic giữa chúng; Recreate thay thế workload theo trình tự xóa rồi tạo.

## 4. Readiness, Service và EndpointSlice trong quá trình cập nhật

Readiness probe cho biết container có đủ điều kiện nhận traffic hay không. Khi container chưa Ready, Pod thông thường không được xem là endpoint sẵn sàng cho Service. EndpointSlice phản ánh địa chỉ và trạng thái endpoint mà dataplane sử dụng.

Luồng cập nhật cơ bản:

~~~mermaid
flowchart TD
    A[Cap nhat Pod template] --> B[Deployment tao ReplicaSet moi]
    B --> C[ReplicaSet tao Pod moi]
    C --> D[Scheduler chon node]
    D --> E[Kubelet khoi chay container]
    E --> F[Readiness probe]
    F -->|Chua Ready| G[Pod chua du dieu kien phuc vu]
    G --> F
    F -->|Ready| H[EndpointSlice cap nhat endpoint]
    H --> I[Service dataplane co the gui request den Pod]
    I --> J[Deployment tiep tuc thay Pod cu theo strategy]
~~~

Readiness chỉ xác nhận điều kiện do ứng dụng định nghĩa. Một endpoint readiness quá nông có thể trả thành công dù giao dịch thực tế vẫn lỗi. Ngược lại, nếu readiness phụ thuộc mọi dịch vụ bên ngoài, sự cố dependency có thể làm tất cả Pod bị loại khỏi Service. Cần thiết kế readiness theo khả năng phục vụ và kết hợp metric/monitoring ở tầng ứng dụng.

Service selector cũng cần được thiết kế cẩn thận. Nếu Service chọn tất cả Pod có nhãn app: catalog, các Pod thuộc nhiều phiên bản cùng mang nhãn đó có thể cùng trở thành endpoint. Đây là cách phổ biến để rolling update chuyển dần endpoint; nó không tạo tỷ lệ traffic chính xác giữa phiên bản.

## 5. Chiến lược phát hành quyết định mức độ phơi nhiễm

Release strategy định nghĩa cách phiên bản mới được đưa vào môi trường thật. Một số chiến lược phổ biến:

- **Rolling update:** thay thế dần Pod cũ bằng Pod mới theo giới hạn của Deployment.
- **Blue-green:** chạy hai môi trường hoặc hai nhóm workload riêng, kiểm tra nhóm mới rồi chuyển traffic.
- **Canary:** đưa một phần nhỏ traffic đến phiên bản mới, quan sát và tăng dần nếu kết quả đạt.
- **Progressive delivery:** tự động hóa việc tăng mức phơi nhiễm theo các bước, kết hợp metric analysis, pause, approval, promote hoặc abort.

Các chiến lược này có thể sử dụng Deployment, Service và Pod ở bên dưới. Khác biệt nằm ở cách điều khiển traffic và quyết định phát hành.

## 6. Blue-green: duy trì hai môi trường và chuyển điểm vào

Blue-green giữ hai nhóm workload:

- **Blue:** phiên bản hiện đang phục vụ người dùng.
- **Green:** phiên bản mới được triển khai song song để kiểm tra.

Sau khi Green vượt qua kiểm tra, hệ thống chuyển điểm vào traffic từ Blue sang Green. Nếu phát hiện lỗi, có thể chuyển traffic trở lại Blue trong khi Blue vẫn còn chạy.

~~~mermaid
flowchart TD
    U[Client traffic] --> R{Service / Gateway route}
    R -->|Truoc khi switch| B[Blue: version v1]
    R -.->|Chua nhan traffic| G[Green: version v2]
    G --> T[Smoke test va validation]
    T --> P{Dat dieu kien?}
    P -->|Co| S[Chuyen route sang Green]
    P -->|Khong| X[Giu Blue, sua hoac huy Green]
    S --> G
~~~

Có thể triển khai hai Deployment và hai Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-stable
  namespace: shop
spec:
  selector:
    app: catalog
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-preview
  namespace: shop
spec:
  selector:
    app: catalog
    track: preview
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Deployment Blue gắn nhãn track: stable; Deployment Green gắn nhãn track: preview. Gateway hoặc Ingress có thể trỏ đến Service stable trước, sau đó đổi backend sang preview khi được phê duyệt.

Nếu chuyển bằng cách thay selector của một Service duy nhất, cần bảo đảm selector chỉ khớp đúng một nhóm Pod tại mỗi thời điểm. Việc thay selector cập nhật endpoint theo cơ chế bất đồng bộ; không nên giả định tất cả dataplane chuyển cùng một thời điểm tức thì.

### Ưu điểm và giới hạn

- Có thể kiểm tra phiên bản mới trong môi trường gần production trước khi chuyển traffic.
- Rollback traffic tương đối nhanh nếu Blue vẫn còn nguyên và dữ liệu tương thích.
- Cần capacity để chạy song song hai môi trường, có thể gần gấp đôi tài nguyên ứng dụng.
- Cần xử lý session, cache, background workers và scheduled jobs để tránh hai phiên bản cùng thực hiện side effect.
- Chuyển traffic không tự rollback schema database hoặc dữ liệu đã ghi bởi Green.

## 7. Canary: tăng traffic theo từng bước

Canary bắt đầu bằng một phần nhỏ lưu lượng đến phiên bản mới. Nếu metric và phép thử đạt ngưỡng, hệ thống tăng tỷ lệ traffic; nếu không, dừng hoặc chuyển traffic về phiên bản ổn định.

Ví dụ các bước:

| Giai đoạn | Traffic đến canary | Điều kiện tiếp tục |
|---|---:|---|
| Bắt đầu | 5% | Pod Ready, smoke test thành công |
| Mở rộng lần 1 | 10% | Error rate và latency trong ngưỡng |
| Mở rộng lần 2 | 25% | Không có regression trong metric nghiệp vụ |
| Mở rộng lần 3 | 50% | Dependency và capacity ổn định |
| Hoàn tất | 100% | Đạt SLO trong cửa sổ quan sát |

Tỷ lệ chỉ là ví dụ. Bước tăng, thời gian quan sát và ngưỡng lỗi phải dựa trên lưu lượng, độ nhạy của metric và mức độ rủi ro của thay đổi.

Canary cần một thành phần có khả năng điều khiển traffic theo trọng số hoặc điều kiện tương đương, chẳng hạn ingress controller hỗ trợ weighted routing, gateway hoặc service mesh. Một progressive delivery controller có thể phối hợp việc tạo workload, cập nhật route, chạy analysis và chờ quyết định.

Chỉ tăng số replica canary rồi cho tất cả Pod dùng chung một Service không bảo đảm tỷ lệ request chính xác. Service phân phối kết nối đến endpoint; tỷ lệ request thực tế có thể lệch do connection reuse, session affinity, tải không đều và cách dataplane cân bằng. Muốn kiểm soát phần trăm traffic, cần traffic manager có weighted routing hoặc cơ chế phân chia đã được kiểm chứng.

### Canary không chỉ là kiểm tra Pod Ready

Trước mỗi lần tăng traffic, nên kiểm tra:

- Error rate và latency p95/p99 của canary so với stable.
- Tỷ lệ request thành công theo endpoint và nhóm người dùng.
- CPU, memory, throttling và restart.
- Database connection, query latency và transaction error.
- Queue lag, retry và side effect.
- Metric nghiệp vụ như tỷ lệ hoàn tất checkout hoặc tỷ lệ thanh toán thành công.

Nếu canary có ít request, metric có thể chưa đủ mẫu để kết luận. Cần chọn cửa sổ phân tích và số lượng request tối thiểu phù hợp.

## 8. Progressive delivery: tự động hóa quyết định promote hoặc abort

Progressive delivery mở rộng canary/blue-green bằng cách kết hợp các bước phát hành với phân tích metric và quyết định có kiểm soát. Một pipeline hoặc rollout controller có thể:

1. Tạo workload phiên bản mới.
2. Chờ Pod Ready và chạy smoke test.
3. Chuyển một tỷ lệ traffic nhỏ.
4. Thu thập metric trong cửa sổ phân tích.
5. So sánh với ngưỡng hoặc baseline.
6. Tự động tiếp tục, tạm dừng chờ approval hoặc abort.
7. Tăng dần traffic đến 100% nếu các bước đều đạt.

Các công cụ như Argo Rollouts hoặc Flagger có thể bổ sung các cơ chế canary/blue-green và tích hợp với traffic routing, metric provider. Chúng là các thành phần bổ sung cho Kubernetes; không phải chức năng traffic percentage mặc định của Deployment controller.

### Tách quyết định khỏi thao tác

Một thiết kế release tốt phân định rõ:

- Rollout controller chịu trách nhiệm trạng thái phiên bản và tiến độ.
- Gateway/service mesh/Ingress chịu trách nhiệm định tuyến traffic.
- Metrics/analysis provider cung cấp bằng chứng về chất lượng.
- Pipeline hoặc approval workflow quyết định cho phép tiếp tục hay yêu cầu dừng.
- Kubernetes vẫn quản lý Pod, scheduling, readiness và tự phục hồi.

Phân tách này giúp từng lớp có trách nhiệm rõ ràng và có thể quan sát riêng khi phát hành thất bại.

## 9. Rollback: quay lại phiên bản trước trong phạm vi nào?

Với Deployment, có thể xem lịch sử rollout và quay lại revision trước:

~~~bash
kubectl rollout history deployment/catalog -n shop
kubectl rollout history deployment/catalog --revision=3 -n shop
kubectl rollout undo deployment/catalog -n shop
kubectl rollout status deployment/catalog -n shop
~~~

Rollback Deployment khôi phục Pod template từ revision trước. Controller sau đó tạo hoặc điều chỉnh ReplicaSet để đưa workload về cấu hình đó. Lịch sử revision phụ thuộc revisionHistoryLimit; nếu revision cũ đã bị dọn, không thể dùng lệnh undo để quay về revision đó.

Rollback workload không tự động đảo ngược mọi thay đổi đi kèm:

- Database schema migration có thể không tương thích với binary cũ.
- Dữ liệu đã ghi theo format mới không tự chuyển lại.
- Message trong queue có thể đã được phát hành theo schema mới.
- ConfigMap, Secret, IAM policy, network rule hoặc resource bên ngoài có thể đã thay đổi riêng.
- Background job hoặc scheduled task có thể đã tạo side effect.

Vì vậy, cần thiết kế backward/forward compatibility. Một mẫu phổ biến là expand-and-contract cho database:

1. Thêm schema hoặc field mới mà phiên bản cũ vẫn đọc được.
2. Phát hành ứng dụng có thể đọc/ghi theo cách tương thích.
3. Chuyển dần traffic và xác minh dữ liệu.
4. Chỉ loại bỏ schema cũ sau khi không còn phiên bản cũ hoặc client cũ sử dụng.

Trong blue-green/canary, rollback thường bắt đầu bằng chuyển traffic về stable. Sau đó mới quyết định có cần scale down phiên bản lỗi hay giữ lại để điều tra. Không xóa ngay mọi bằng chứng nếu cần phân tích nguyên nhân.

## 10. Chọn cơ chế phù hợp với mục tiêu phát hành

| Mục tiêu | Cơ chế phù hợp | Thành phần bổ sung có thể cần |
|---|---|---|
| Thay Pod dần, giữ năng lực phục vụ | Deployment RollingUpdate | Readiness probe, capacity headroom |
| Không chạy đồng thời hai phiên bản | Deployment Recreate | Kế hoạch downtime |
| Kiểm tra phiên bản mới trước khi chuyển toàn bộ traffic | Blue-green | Hai nhóm workload, route switch, smoke tests |
| Cho một phần nhỏ người dùng thử phiên bản mới | Canary | Weighted routing, metric analysis |
| Tăng traffic theo nhiều bước và tự động dừng khi lỗi | Progressive delivery | Rollout controller, metrics provider, traffic manager |
| Khôi phục Pod template về revision trước | Deployment rollback | Tương thích dữ liệu/config và quy trình rollback dependency |

Không phải mọi dịch vụ đều cần canary hoặc blue-green. RollingUpdate thường đủ cho ứng dụng stateless, có readiness tốt, backward compatibility và rủi ro thay đổi thấp. Chiến lược chuyên sâu phù hợp hơn khi tác động của lỗi lớn, cần kiểm tra trên một nhóm người dùng nhỏ hoặc cần quyết định dựa trên metric trong lúc traffic đang chạy.

## 11. Ví dụ quy trình phát hành có kiểm soát

Giả sử dịch vụ Catalog đang chạy phiên bản v1 và cần phát hành v2. Quy trình có thể gồm:

1. **Build và kiểm thử artifact:** tạo image bất biến, lưu digest và kiểm tra bảo mật.
2. **Kiểm tra tương thích:** xác nhận schema, API và message format có thể cùng tồn tại trong giai đoạn chuyển đổi.
3. **Triển khai workload mới:** tạo Pod v2 theo Deployment hoặc rollout controller.
4. **Kiểm tra orchestration:** Pod được schedule, container khởi động, startup/readiness đạt và không có lỗi volume/network.
5. **Kiểm tra nội bộ:** chạy smoke test qua Service preview hoặc endpoint kiểm thử.
6. **Mở traffic có giới hạn:** chuyển 5% request đến v2 nếu dùng canary, hoặc giữ traffic ở v1 nếu đang kiểm tra blue-green.
7. **Phân tích:** so sánh error rate, latency, saturation và metric nghiệp vụ giữa v1 với v2.
8. **Quyết định:** tăng tỷ lệ traffic, tạm dừng chờ người phê duyệt hoặc abort.
9. **Hoàn tất:** chuyển toàn bộ traffic sang v2, xác nhận SLO và giữ khả năng rollback theo thời hạn đã định.
10. **Dọn phiên bản cũ:** chỉ scale down v1 sau khi xác nhận session, job và side effect đã được xử lý.

Quy trình này sử dụng orchestration để chạy các phiên bản, còn release strategy kiểm soát thứ tự phơi nhiễm và quyết định dựa trên bằng chứng.

## 12. Chẩn đoán khi rollout hoặc release không tiến triển

| Biểu hiện | Lớp cần kiểm tra | Nguyên nhân có thể |
|---|---|---|
| Deployment rollout đứng | Orchestration | Pod mới Pending, ImagePullBackOff, probe fail, thiếu capacity |
| Pod mới Ready nhưng không nhận traffic | Routing/discovery | Service selector, EndpointSlice, ingress/gateway route |
| Traffic canary không đúng tỷ lệ | Traffic management | Weighted route chưa áp dụng, session affinity hoặc connection reuse |
| Blue-green switch nhưng người dùng vẫn thấy v1 | Routing/cache | Gateway chưa cập nhật, DNS/cache, nhiều route entry |
| Metric canary không đủ mẫu | Analysis | Traffic quá ít, cửa sổ quá ngắn hoặc metric pipeline trễ |
| Canary có lỗi nhưng vẫn promote | Release gate | Ngưỡng sai, metric không đại diện hoặc quyết định tự động thiếu guardrail |
| Rollback thành công nhưng ứng dụng vẫn lỗi | Data/dependency | Schema migration, config, message hoặc side effect không tương thích |
| Pod cũ vẫn chạy sau rollout | Orchestration/rollout | Rollout chưa hoàn tất, replica cũ còn cần thiết hoặc controller bị chặn |

Các lệnh kiểm tra orchestration:

~~~bash
kubectl get deployment catalog -n shop
kubectl rollout status deployment/catalog -n shop
kubectl rollout history deployment/catalog -n shop
kubectl get replicasets -n shop -l app=catalog
kubectl get pods -n shop -l app=catalog -o wide
kubectl describe pod <pod-name> -n shop
kubectl get endpointslice -n shop -l kubernetes.io/service-name=catalog
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

Các lệnh trên không thay thế việc kiểm tra weighted route, gateway, service mesh hoặc phân tích metric. Hãy kiểm tra đúng lớp chịu trách nhiệm thay vì chỉ xem trạng thái Deployment.

## 13. Những lỗi thiết kế thường gặp

**Coi RollingUpdate là Canary.** RollingUpdate thay Pod theo giới hạn surge/unavailable; nó không điều khiển tỷ lệ request đến phiên bản mới. Muốn canary cần routing hoặc cơ chế traffic split.

**Dùng chung Service selector cho hai phiên bản rồi kỳ vọng tỷ lệ chính xác.** Service có thể đưa cả hai nhóm Pod vào endpoint nhưng không đảm bảo phần trăm request theo ý muốn. Dùng weighted routing nếu cần tỷ lệ kiểm soát.

**Cho rằng Recreate là Blue-green.** Recreate xóa Pod cũ trước khi tạo Pod mới; blue-green giữ hai nhóm môi trường để kiểm tra và chuyển traffic.

**Chỉ kiểm tra Pod Ready trước khi promote.** Readiness không chứng minh metric nghiệp vụ, dependency và trải nghiệm người dùng đạt yêu cầu. Cần analysis và synthetic checks.

**Rollback chỉ bằng lệnh undo.** Lệnh rollback Deployment không đảo schema, dữ liệu, queue, credential hoặc thay đổi hệ thống bên ngoài. Phải có kế hoạch tương thích và phục hồi dữ liệu.

**Dọn phiên bản cũ quá sớm.** Xóa stable ngay sau khi switch có thể làm mất đường rollback hoặc làm gián đoạn session/job còn tồn tại.

**Để hai phiên bản cùng chạy background worker không kiểm soát.** Có thể tạo duplicate processing hoặc side effect hai lần. Cần leader election, queue ownership hoặc cơ chế phân chia công việc rõ ràng.

**Không tính capacity cho surge/blue-green.** Pod mới có thể Pending nếu cluster không đủ tài nguyên để chạy đồng thời với phiên bản cũ. Cần dự trù headroom.

## 14. Nguyên tắc vận hành

- **Tách trách nhiệm:** Kubernetes orchestration quản lý workload; release strategy quản lý cách phiên bản tiếp cận người dùng.
- **Chọn update strategy phù hợp:** RollingUpdate cho thay thế dần; Recreate khi không thể chạy song song.
- **Dùng readiness đúng nghĩa:** chỉ đưa Pod vào endpoint khi có thể phục vụ theo hợp đồng ứng dụng.
- **Dùng traffic manager cho canary:** không suy ra tỷ lệ request từ số replica nếu chưa kiểm chứng dataplane.
- **Giữ đường rollback:** duy trì phiên bản stable và kiểm soát thời điểm dọn tài nguyên cũ.
- **Đặt release gate bằng metric:** so sánh error rate, latency, saturation và kết quả nghiệp vụ trước khi promote.
- **Thiết kế tương thích dữ liệu:** schema, message và API cần hỗ trợ giai đoạn hai phiên bản cùng tồn tại.
- **Tính capacity khi phát hành:** dự trù maxSurge, blue-green và tài nguyên cho node mới.
- **Kiểm tra từng lớp:** Pod/ReplicaSet, Service/EndpointSlice, gateway/mesh, dependency và metric.

Cơ chế điều phối bảo đảm workload được tạo, cập nhật và duy trì theo trạng thái mong muốn. Chiến lược phát hành quyết định phiên bản mới được phơi nhiễm ra sao, traffic được chuyển khi nào và bằng chứng nào cho phép tiếp tục. Phân định rõ hai lớp giúp chọn đúng công cụ: Deployment cho vòng đời Pod, Service cho discovery, traffic manager cho routing có trọng số và release controller cho quy trình canary hoặc blue-green có kiểm soát.
