# Chọn kích thước lô và thứ tự thay thế theo phạm vi ảnh hưởng

Rolling Deployment thay thế các Pod của phiên bản cũ bằng Pod phiên bản mới theo từng đợt. Cách chia đợt quyết định tốc độ phát hành, lượng tài nguyên cần thêm và số instance có thể đồng thời không sẵn sàng. Nếu thay quá nhiều Pod cùng lúc, một lỗi nhỏ có thể ảnh hưởng phần lớn người dùng; nếu thay quá ít, rollout kéo dài và có thể không kịp cửa sổ phát hành.

Vì vậy, người vận hành cần chọn **kích thước lô (batch size)** và **thứ tự thay thế** dựa trên phạm vi ảnh hưởng: số replica, vùng sẵn sàng, node, shard, nhóm tenant, luồng nghiệp vụ và mức độ quan trọng của dịch vụ. Trong Kubernetes, `maxSurge` và `maxUnavailable` đặt giới hạn cho rollout của Deployment. Chúng kiểm soát số Pod được tạo thêm và số Pod có thể không sẵn sàng; chúng không phải một danh sách thứ tự thay Pod cố định.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích quan hệ giữa batch size, `maxSurge`, `maxUnavailable`, capacity và mức độ sẵn sàng.
2. Tính giới hạn Pod bổ sung và số Pod tối thiểu cần sẵn sàng cho một rollout.
3. Chọn kích thước lô phù hợp với tải, độ quan trọng và khả năng quan sát của dịch vụ.
4. Thiết kế thứ tự phát hành theo nhóm nhỏ, fault domain, zone hoặc nhóm người dùng.
5. Cấu hình và theo dõi Rolling Update trên Kubernetes, pause, resume và rollback khi tiêu chí không đạt.
6. Nhận diện giới hạn của Deployment controller khi cần kiểm soát thứ tự thay thế chính xác.

## 1. Batch size và phạm vi ảnh hưởng

### 1.1. Batch size là gì?

Batch size là số instance được đưa vào một đợt thay thế hoặc số instance được phép thay đổi đồng thời theo kế hoạch rollout. Với một dịch vụ có 12 replica, thay từng Pod một là cách tiến chậm và giới hạn phạm vi ảnh hưởng; cho phép nhiều Pod mới cùng khởi động có thể rút ngắn thời gian phát hành nhưng đòi hỏi thêm capacity và làm tăng số thay đổi đang diễn ra cùng lúc.

Khi một Pod mới được tạo, nó có thể chưa sẵn sàng ngay. Trong lúc image được tải, ứng dụng khởi động và readiness probe chưa đạt, Pod mới chưa thể phục vụ traffic qua Service. Do đó, số Pod đã tạo không đồng nghĩa số Pod sẵn sàng. Một batch chỉ nên được xem là hoàn tất khi các Pod của đợt đó đạt điều kiện Ready/Available và các tín hiệu vận hành nằm trong ngưỡng đã chọn.

### 1.2. Phạm vi ảnh hưởng không chỉ là phần trăm replica

Một rollout có thể ảnh hưởng theo nhiều chiều:

| Phạm vi | Ví dụ | Câu hỏi cần đánh giá |
| --- | --- | --- |
| Replica | Thay 1 trong 10 Pod hay 5 trong 10 Pod | Còn đủ năng lực phục vụ tải đỉnh không? |
| Node/rack | Nhiều Pod mới cùng được lập lịch trên một node hoặc rack | Mất node/rack đó có làm dịch vụ mất quá nhiều replica không? |
| Availability zone | Các Pod trong cùng một zone cùng bị thay hoặc không sẵn sàng | Dịch vụ còn chịu được sự cố zone không? |
| Shard/cell | Thay nhóm worker phục vụ một shard hoặc một cell | Một lỗi có giới hạn trong một nhóm dữ liệu không? |
| Tenant/khách hàng | Phiên bản mới phục vụ một nhóm tenant trước | Có thể xác định và cô lập khách hàng bị ảnh hưởng không? |
| Luồng nghiệp vụ | Bắt đầu từ API đọc, sau đó đến API ghi hoặc xử lý thanh toán | Có thể kiểm tra an toàn trước khi mở rộng sang luồng quan trọng hơn không? |

Một batch chỉ chiếm 10% replica vẫn có thể gây ảnh hưởng lớn nếu tất cả Pod đó nằm trong cùng một zone hoặc phục vụ cùng một nhóm khách hàng quan trọng. Hãy đánh giá cả **số lượng** và **vị trí/phạm vi chức năng** của instance được thay thế.

### 1.3. Quan hệ giữa batch size và rủi ro

- Batch nhỏ giới hạn số instance bị tác động khi bản mới lỗi, dễ quan sát nguyên nhân và dễ dừng sớm. Đổi lại, rollout có thể lâu hơn và cần nhiều lần đánh giá.
- Batch lớn rút ngắn thời gian phát hành, giảm số vòng chờ, nhưng tăng số người dùng hoặc luồng nghiệp vụ có thể chịu lỗi trước khi phát hiện.
- Batch quá nhỏ không tự động an toàn nếu health check sai, metrics không tách phiên bản hoặc lỗi chỉ xuất hiện khi tải lớn.
- Batch lớn chỉ hợp lý khi kiểm thử tốt, capacity đủ, phiên bản tương thích và có khả năng quan sát đủ nhanh.

```mermaid
flowchart TD
    A[Đánh giá dịch vụ và tải] --> B[Xác định mức rủi ro và fault domain]
    B --> C[Chọn maxSurge / maxUnavailable]
    C --> D[Thay batch đầu tiên]
    D --> E[Chờ Pod mới Available]
    E --> F[Kiểm tra metrics và nghiệp vụ]
    F --> G{Đạt tiêu chí?}
    G -- Có --> H[Tăng batch / tiếp tục rollout]
    H --> E
    G -- Không --> I[Pause, rollback hoặc forward-fix]
    I --> J[Điều tra và xác minh phục hồi]
```

## 2. Hai tham số chính trong Kubernetes Deployment

Kubernetes Deployment mặc định sử dụng chiến lược `RollingUpdate` nếu không khai báo chiến lược khác. Hai tham số quan trọng là:

- **`maxSurge`:** số Pod được phép vượt quá số replica mong muốn trong quá trình rollout. Nó tạo headroom để Pod mới khởi động trước khi Pod cũ bị giảm.
- **`maxUnavailable`:** số Pod được phép không sẵn sàng dưới mức replica mong muốn trong quá trình rollout. Nó cho phép giải phóng capacity hoặc tăng tốc thay thế bằng cách chấp nhận tạm thời ít Pod sẵn sàng hơn.

Hai tham số có thể là số nguyên hoặc phần trăm. Khi dùng phần trăm, Kubernetes làm tròn `maxSurge` lên và `maxUnavailable` xuống. Giá trị mặc định của RollingUpdate là 25% cho mỗi tham số nếu không khai báo. Không được đặt cả hai cùng bằng 0.

### 2.1. Công thức giới hạn

Gọi:

- (N): số replica mong muốn (`spec.replicas`).
- (S): giới hạn Pod surge sau khi quy đổi phần trăm và làm tròn.
- (U): giới hạn Pod unavailable sau khi quy đổi phần trăm và làm tròn.

Trong rollout:

\[
\text{Pod tối đa theo surge} \approx N + S
\]

\[
\text{Số Pod Available tối thiểu mục tiêu} = N - U
\]

Đây là giới hạn điều khiển rollout của Deployment. Pod đang Terminating có thể vẫn tồn tại trong một khoảng thời gian, vì vậy số Pod quan sát được trong cluster đôi lúc cao hơn (N+S). Ngoài ra, sự cố độc lập như node chết, process crash hoặc dependency lỗi vẫn có thể làm số Pod Available thấp hơn mục tiêu.

Ví dụ với 10 replica:

| Cấu hình | `maxSurge` | `maxUnavailable` | Giới hạn surge | Available tối thiểu mục tiêu |
| --- | ---: | ---: | ---: | ---: |
| Thay rất thận trọng | 1 | 0 | 11 Pod tổng | 10 |
| Cân bằng | 2 | 1 | 12 Pod tổng | 9 |
| Theo phần trăm | 20% | 10% | 12 Pod tổng | 9 |
| Mặc định 25% | 25% | 25% | 13 Pod tổng | 8 |

Với 10 replica, `maxSurge: 20%` tương đương 2 Pod vì 20% của 10 là 2; `maxUnavailable: 10%` tương đương 1 Pod. Nếu chỉ có 1 replica, 25% surge được làm tròn lên thành 1, trong khi 25% unavailable được làm tròn xuống thành 0.

### 2.2. Cách hai tham số phối hợp

| `maxSurge` | `maxUnavailable` | Hành vi và đánh đổi |
| --- | --- | --- |
| Lớn hơn 0 | 0 | Ưu tiên giữ đủ số Pod Available theo mong muốn; cần capacity cho Pod mới trước khi giảm Pod cũ |
| 0 | Lớn hơn 0 | Không tạo Pod vượt số replica mong muốn; phải giảm Pod cũ để giải phóng chỗ, chấp nhận giảm năng lực sẵn sàng tạm thời |
| Lớn hơn 0 | Lớn hơn 0 | Có thể vừa tạo Pod mới vừa giảm Pod cũ trong giới hạn; rollout thường linh hoạt và nhanh hơn, đổi lại phạm vi ảnh hưởng tăng |
| 0 | 0 | Không hợp lệ vì controller không có cách tiến hành thay thế |

`maxSurge: 1` và `maxUnavailable: 0` thường là điểm bắt đầu thận trọng cho dịch vụ nhiều replica có capacity đủ. Cấu hình này cho phép tạo Pod mới trước, chờ Pod mới Available rồi mới thu hồi Pod cũ theo tiến trình. Nó không bảo đảm zero downtime nếu ứng dụng, node, load balancer hoặc dependency có lỗi.

### 2.3. Phân biệt batch size với số Pod mới được tạo

`maxSurge` và `maxUnavailable` là **giới hạn đồng thời** mà controller dùng để điều chỉnh ReplicaSet cũ và mới. Chúng không khai báo một lịch cố định kiểu “tạo đúng 2 Pod, chờ 5 phút, rồi tạo 2 Pod tiếp theo”. Deployment controller tự tiến triển dựa trên trạng thái Available và các giới hạn này.

Nếu cần mỗi đợt phải dừng lại chờ người phê duyệt, đánh giá nghiệp vụ hoặc thay đổi routing theo nhóm tenant/zone, cần bổ sung cơ chế điều phối quy trình. Có thể pause rollout, dùng nhiều Deployment theo từng nhóm, hoặc sử dụng controller progressive delivery. Không nên diễn giải `maxSurge: 2` thành cam kết rằng mọi lần thay thế đều diễn ra thành batch cố định đúng 2 Pod.

## 3. Chọn kích thước lô bằng capacity và rủi ro

### 3.1. Bắt đầu từ năng lực phục vụ tối thiểu

Giả sử dịch vụ có 10 Pod, mỗi Pod đang xử lý trung bình 100 request/giây ở tải đỉnh. Nếu cho phép 2 Pod unavailable, 8 Pod còn lại phải hấp thụ tải. Tải trung bình mỗi Pod sẽ tăng từ 100 lên:

\[
100 \times \frac{10}{10-2} = 125\ \text{request/giây}
\]

Tức tăng 25% so với mức trung bình ban đầu. Nếu mỗi Pod đã gần giới hạn CPU hoặc connection pool, `maxUnavailable: 2` có thể gây quá tải dù controller vẫn thực hiện đúng cấu hình.

Một cách ước lượng nhanh hệ số tăng tải là:

\[
\text{Hệ số tải trên Pod còn lại} = \frac{N}{N-U}
\]

Hệ số này chỉ là ước lượng khi traffic phân phối đều. Cần kiểm tra thêm request không đồng đều, session affinity, shard nóng, cache hit rate, kết nối persistent và tải nền. Với dịch vụ quan trọng, hãy dùng tải đỉnh đã đo và giữ headroom thay vì dùng mức trung bình.

### 3.2. Tính capacity cho surge

Khi `maxSurge` lớn hơn 0, scheduler cần cấp tài nguyên cho Pod mới trước khi Pod cũ được thu hồi. Với `N=10`, `maxSurge=2`, cluster cần có khả năng cấp phát thêm tối đa 2 Pod cùng lúc. Nếu mỗi Pod yêu cầu 1 CPU và 2 GiB memory, rollout có thể cần thêm khoảng 2 CPU và 4 GiB memory ở nơi scheduler có thể sử dụng.

Đừng chỉ cộng tổng capacity toàn cluster. Pod mới phải được lập lịch trên node thỏa mãn resource request, node selector, taint/toleration, affinity, topology spread và quota. Cluster có thể còn tổng CPU nhưng vẫn không có node phù hợp để chạy Pod surge. Khi đó Pod ở trạng thái Pending và rollout bị chậm.

### 3.3. Ma trận chọn batch

| Điều kiện dịch vụ | Cách chọn ban đầu | Lý do |
| --- | --- | --- |
| Nhiều replica, stateless, metrics tốt, capacity dư | Surge vừa phải, unavailable thấp | Tận dụng tài nguyên mà vẫn giới hạn số Pod bị ảnh hưởng |
| Dịch vụ thanh toán hoặc xác thực quan trọng | `maxUnavailable: 0`, surge nhỏ và có điểm đánh giá | Giữ năng lực phục vụ, giới hạn thay đổi đồng thời |
| Pod gần giới hạn CPU/memory, cluster thiếu capacity | Surge nhỏ; unavailable chỉ tăng sau khi chứng minh còn đủ headroom | Tránh Pending hoặc quá tải các Pod còn lại |
| Dependency có giới hạn connection hoặc throughput | Batch nhỏ, có khoảng quan sát và theo dõi dependency | Tránh tạo nhiều connection mới cùng lúc |
| Lỗi chỉ xuất hiện dưới tải lớn | Batch nhỏ ban đầu, tăng dần sau khi đủ traffic quan sát | Phát hiện regression trước khi thay phần lớn fleet |
| Hệ thống có nhiều zone hoặc shard độc lập | Chia theo fault domain rồi mới tăng phạm vi | Tránh gom rủi ro vào cùng một nhóm hạ tầng/dữ liệu |

Không có một giá trị `maxSurge` hoặc `maxUnavailable` tối ưu cho mọi dịch vụ. Hãy ghi rõ giả định về tải, capacity, readiness và mức rủi ro để người duyệt hiểu vì sao chọn batch đó.

## 4. Chọn thứ tự thay thế theo phạm vi ảnh hưởng

### 4.1. Từ nhóm nhỏ có thể quan sát đến toàn bộ hệ thống

Một trình tự an toàn thường đi từ phạm vi nhỏ và dễ kiểm soát đến phạm vi lớn hơn:

1. **Nhóm đại diện nhỏ:** thay một hoặc vài instance có thể đại diện cho cấu hình, node pool và đường đi dữ liệu thực tế.
2. **Một fault domain:** mở rộng sang một nhóm độc lập như một shard, cell hoặc zone nếu thiết kế cho phép và có capacity dự phòng ở nơi khác.
3. **Các nhóm tiếp theo:** chỉ tiếp tục khi metrics, logs, traces và kiểm tra nghiệp vụ của nhóm trước đạt tiêu chí.
4. **Phạm vi còn lại:** hoàn tất rollout, sau đó tiếp tục giám sát trong khoảng thời gian đã định.

Mỗi bước cần điều kiện tiếp tục và điều kiện dừng. Nếu lỗi xuất hiện, phải biết batch nào, zone nào, shard nào và phiên bản nào đang nhận traffic để giới hạn ảnh hưởng.

### 4.2. Thứ tự theo availability zone

Giả sử một dịch vụ có 12 Pod phân bố trên 3 availability zone, mỗi zone có 4 Pod. Nếu cùng lúc thay nhiều Pod trong một zone, sự cố hoặc lỗi cấu hình tại zone đó có thể khiến năng lực còn lại giảm mạnh.

Thiết kế có thể gồm:

- Giữ phân bố Pod cân bằng giữa các zone bằng `topologySpreadConstraints` hoặc pod anti-affinity.
- Bảo đảm mỗi zone có đủ capacity để tạo Pod mới và có thể duy trì tải khi một zone gặp sự cố.
- Theo dõi số Pod Available theo zone, không chỉ tổng số Pod toàn cluster.
- Nếu bắt buộc rollout lần lượt theo zone, tách workload thành các Deployment theo zone hoặc dùng bộ điều khiển có khả năng điều phối từng nhóm.

**Giới hạn quan trọng:** Deployment controller không bảo đảm thứ tự “zone A trước, zone B sau, zone C cuối”. `topologySpreadConstraints` giúp scheduler phân bố Pod, nhưng không phải bộ điều khiển thứ tự rollout theo zone. Nếu cần thứ tự đó, phải thiết kế ranh giới workload hoặc orchestration rõ ràng.

### 4.3. Thứ tự theo shard, cell hoặc tenant

Với hệ thống phân vùng, batch nên được thiết kế theo đơn vị có thể cô lập:

- Chọn shard ít tải hoặc cell có khả năng phục hồi tốt làm nhóm đầu tiên.
- Xác minh schema, message, cache và luồng giao dịch của nhóm đó.
- Mở rộng sang nhóm khác, giữ một nhóm chưa cập nhật làm vùng đối chiếu nếu kiến trúc cho phép.
- Tránh thay đồng thời các shard phụ thuộc cùng database, queue hoặc downstream có giới hạn năng lực.

Deployment tiêu chuẩn không hiểu khái niệm tenant hoặc shard nghiệp vụ. Nếu một binary phục vụ tất cả tenant, thay Pod theo batch không tự đảm bảo chỉ một nhóm tenant nhận phiên bản mới. Cần routing theo tenant, nhiều workload riêng hoặc feature flag phù hợp.

### 4.4. Thứ tự theo mức quan trọng của luồng nghiệp vụ

Nếu release gồm nhiều service phụ thuộc nhau, hãy xác định thứ tự theo tương thích hợp đồng và khả năng phục hồi. Ví dụ, triển khai thành phần đọc có thể tương thích ngược trước, sau đó triển khai thành phần ghi, rồi mới bật hành vi mới bằng feature flag. Với thay đổi API, cần duy trì tương thích với client và service downstream cũ trong giai đoạn chuyển tiếp.

Không có quy tắc chung rằng luôn phải triển khai service A trước B. Thứ tự phải xuất phát từ dependency graph, hợp đồng dữ liệu, khả năng rollback và cách hệ thống xử lý khi chỉ một phần đã cập nhật.

## 5. Cấu hình Rolling Update trên Kubernetes

### 5.1. Ví dụ Deployment 12 replica

Manifest sau minh họa một API có 12 replica, cho phép tạo thêm tối đa 2 Pod và chấp nhận tối đa 1 Pod unavailable trong rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 12
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 8
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Với cấu hình này, giới hạn rollout theo mong muốn là tối đa 14 Pod (12 + 2 surge) và tối thiểu mục tiêu 11 Pod Available (12 - 1 unavailable). `minReadySeconds: 15` yêu cầu Pod giữ trạng thái Ready liên tục trong 15 giây trước khi được tính là Available. Nó giúp tránh promote quá sớm khi Pod vừa báo Ready nhưng nhanh chóng lỗi; nó không thay thế việc theo dõi metrics nghiệp vụ.

### 5.2. Phân bố Pod giữa các zone

Nếu muốn scheduler cố gắng giữ Pod cân bằng giữa các zone, có thể bổ sung:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: catalog-api
```

`maxSkew: 1` giới hạn độ lệch số Pod giữa các topology domain phù hợp với selector trong điều kiện scheduler đánh giá. `DoNotSchedule` có thể khiến Pod Pending nếu không thể thỏa điều kiện phân bố. Cần bảo đảm node ở các zone có đủ capacity và label topology chính xác. Cấu hình này giúp phân bố, không buộc controller cập nhật từng zone theo thứ tự.

### 5.3. Theo dõi rollout

Sau khi manifest đã được review và phê duyệt, cập nhật image bằng digest hoặc tag bất biến theo quy trình của tổ chức:

```bash
kubectl -n production set image deployment/catalog-api api=registry.example.com/catalog-api:3.2.0
kubectl -n production rollout status deployment/catalog-api --timeout=600s
```

Quan sát Pod và ReplicaSet:

```bash
kubectl -n production get deployment catalog-api
kubectl -n production get rs -l app=catalog-api
kubectl -n production get pods -l app=catalog-api -o wide -w
kubectl -n production describe deployment catalog-api
```

Kiểm tra số Pod Ready, Pending, Terminating, restart, phân bố node/zone, events và logs. `rollout status` báo tiến độ theo Deployment; cần bổ sung smoke test, metrics và KPI nghiệp vụ để đánh giá chất lượng bản phát hành.

### 5.4. Pause, resume và rollback

Nếu cần dừng để đánh giá batch hiện tại:

```bash
kubectl -n production rollout pause deployment/catalog-api
```

Sau khi kiểm tra và đủ điều kiện tiếp tục:

```bash
kubectl -n production rollout resume deployment/catalog-api
```

Nếu phiên bản mới có regression và revision cũ còn phù hợp với dữ liệu hiện tại:

```bash
kubectl -n production rollout history deployment/catalog-api
kubectl -n production rollout undo deployment/catalog-api
kubectl -n production rollout status deployment/catalog-api --timeout=600s
```

Pause dừng tiến trình rollout của Deployment để chờ quyết định; nó không tự hoàn tác các Pod đã thay và không dừng request đang xử lý. Rollback thay Pod template về revision trước, nhưng không hoàn tác database migration, message đã gửi hoặc side effect. Trước khi rollback, phải xác minh phiên bản cũ tương thích với dữ liệu hiện tại.

## 6. Health check và tiêu chí chuyển sang batch tiếp theo

### 6.1. Kiểm tra readiness trước khi giảm Pod cũ

Readiness probe cho biết Pod có thể nhận traffic qua Service hay chưa. Nếu readiness quá nông, Pod có thể được tính Available trong khi API quan trọng vẫn lỗi. Nếu readiness kiểm tra mọi dependency bên ngoài một cách quá chặt, sự cố tạm thời của một dependency có thể làm tất cả Pod NotReady.

Thiết kế probe nên phản ánh khả năng phục vụ request và xử lý dependency theo đúng kiến trúc. Với ứng dụng khởi động chậm, dùng startup probe để tránh liveness kiểm tra quá sớm. Với request dài, streaming hoặc kết nối persistent, cần graceful shutdown và connection draining để thay Pod không làm mất kết nối ngoài dự kiến.

### 6.2. Tín hiệu cần quan sát

| Tín hiệu | Theo dõi điều gì? | Điều kiện dừng ví dụ |
| --- | --- | --- |
| Available/Ready replicas | Số Pod mới thực sự sẵn sàng | Không tăng được số Available trong thời gian dự kiến |
| HTTP 5xx và timeout | Lỗi theo phiên bản, zone hoặc nhóm traffic | Tăng vượt baseline/ngưỡng release đã duyệt |
| p95/p99 latency | Độ trễ và tail latency | Regression vượt ngưỡng SLO hoặc kế hoạch |
| CPU, memory, throttling | Mức sử dụng và giới hạn tài nguyên | Pod cũ còn lại bị quá tải sau khi giảm replica |
| Restart/OOM/Pending | Khởi động, crash và khả năng lập lịch | Pod mới không ổn định hoặc không có node phù hợp |
| Database/queue | Connection, lag, backlog, error | Downstream bị quá tải hoặc dữ liệu không đồng bộ |
| KPI nghiệp vụ | Tỷ lệ đăng nhập, tạo đơn, thanh toán, xử lý thành công | Tác động vượt giới hạn nghiệp vụ đã thống nhất |

Không chuyển sang batch tiếp theo chỉ vì Pod đã Ready. Hãy chờ đủ lượng request và thời gian quan sát để phát hiện lỗi trễ, đồng thời xác định cách xử lý khi traffic thấp hoặc telemetry thiếu.

### 6.3. Định nghĩa gate cho từng batch

Một gate có thể bao gồm:

1. Tất cả Pod mới trong batch đạt Available trong thời gian cho phép.
2. Tỷ lệ lỗi và latency không vượt ngưỡng so với baseline.
3. Tài nguyên trên Pod còn lại và dependency vẫn có headroom.
4. Smoke test luồng nghiệp vụ quan trọng đạt.
5. Không có cảnh báo nghiêm trọng, migration lỗi hoặc backlog tăng bất thường.
6. Có đủ dữ liệu để kết luận; nếu thiếu dữ liệu thì giữ nguyên trạng thái và điều tra.

Gate có thể được thực hiện thủ công bởi người trực, tự động bởi pipeline hoặc bởi progressive delivery controller. Với release rủi ro cao, cần ghi lại kết quả từng gate và người/điều kiện cho phép tiến sang batch tiếp theo.

## 7. Giới hạn của Deployment, PDB và workload stateful

### 7.1. PodDisruptionBudget không thay thế `maxUnavailable`

PodDisruptionBudget (PDB) giới hạn gián đoạn tự nguyện thông qua cơ chế eviction, ví dụ khi drain node. PDB không phải tham số điều khiển RollingUpdate của Deployment và không thay thế `maxUnavailable` trong quá trình Deployment tự thay Pod template. Vì vậy cần cấu hình rollout strategy trực tiếp trên Deployment; đồng thời cấu hình PDB phù hợp cho các hoạt động eviction khác.

PDB cũng không bảo đảm phân bố theo zone hoặc giữ đủ capacity nếu node/zone gặp sự cố ngoài dự kiến. Hãy đánh giá riêng replica, topology, resource requests và fault tolerance.

### 7.2. Deployment không cam kết thứ tự thay Pod theo zone

Deployment controller quản lý số lượng ReplicaSet và trạng thái Pod theo các giới hạn rollout. Scheduler quyết định Pod mới được đặt ở đâu dựa trên tài nguyên và ràng buộc scheduling. `maxSurge`, `maxUnavailable`, pod affinity và topology spread không tạo ra một lịch tuần tự theo zone có thể dự đoán tuyệt đối.

Nếu yêu cầu vận hành là “thay toàn bộ Pod zone A, quan sát, sau đó mới thay zone B”, hãy dùng Deployment riêng cho mỗi zone hoặc một controller phát hành hỗ trợ nhóm rollout. Khi tách Deployment, cần quản lý selector, Service và traffic routing để tránh vô tình đưa cả nhóm chưa được duyệt vào phục vụ.

### 7.3. StatefulSet có quy tắc khác

Workload có danh tính ổn định, volume riêng hoặc thứ tự replica có thể phù hợp với StatefulSet hơn Deployment. StatefulSet RollingUpdate có hành vi cập nhật theo ordinal và hỗ trợ `partition` để giới hạn ordinal được cập nhật. Cơ chế này khác với `maxSurge`/`maxUnavailable` của Deployment; không sao chép giả định batch của Deployment sang StatefulSet. Với database hoặc hệ thống quorum, phải hiểu rõ quy tắc thành viên, replication và khả năng chịu lỗi trước khi thay node.

## 8. Ví dụ lựa chọn batch theo từng kịch bản

### Kịch bản A — API stateless, 20 replica

Dịch vụ có 20 Pod, traffic phân phối tương đối đều, cluster còn capacity cho 4 Pod surge, metrics theo phiên bản đầy đủ. Đội muốn phát hành trong thời gian ngắn nhưng giữ ít nhất 19 Pod Available.

**Đề xuất:** bắt đầu với `maxSurge: 4`, `maxUnavailable: 1`. Giới hạn tổng Pod theo surge là 24 và mục tiêu Available tối thiểu là 19. Quan sát batch đầu tiên và metrics trước khi tiếp tục. Nếu có regression, pause rollout khi phạm vi còn nhỏ. Xác minh mỗi zone có capacity thực tế cho Pod surge.

### Kịch bản B — Dịch vụ thanh toán, 8 replica

Dịch vụ có 8 Pod, lỗi ảnh hưởng giao dịch tài chính, không được chủ động giảm số Pod Available. Cluster chỉ còn capacity cho một Pod mới.

**Đề xuất:** `maxSurge: 1`, `maxUnavailable: 0`, readiness phản ánh khả năng xử lý giao dịch và có smoke test/metrics theo phiên bản. Chờ Pod mới Available và kiểm tra KPI trước khi controller tiếp tục. Nếu migration không tương thích ngược, cần giải quyết trước rollout vì rollback workload có thể không an toàn.

### Kịch bản C — Dịch vụ đa zone, 12 replica

Có 3 zone, mỗi zone thường giữ 4 Pod. Một đợt thay đổi mạng gần đây gây lỗi cục bộ theo zone.

**Đề xuất:** đặt topology spread để duy trì phân bố, theo dõi Available theo zone và kiểm tra capacity từng zone. Nếu cần thứ tự rollout từng zone, chia workload theo zone hoặc dùng controller phù hợp; không cho rằng Deployment tiêu chuẩn tự chọn zone theo trình tự mong muốn. Đảm bảo mỗi nhóm còn chịu được tải khi một zone mất.

### Kịch bản D — Worker xử lý queue có downstream giới hạn

Worker có 30 replica nhưng database chỉ chịu được tối đa 5 lần kết nối mới mỗi giây. Khi Pod mới khởi động, mỗi Pod tạo pool 20 connection.

**Đề xuất:** batch phải xét tốc độ khởi tạo connection chứ không chỉ số Pod. Tăng surge quá nhanh có thể làm database quá tải. Giảm batch, giới hạn pool, dùng startup gate hoặc cơ chế ramp-up phù hợp; theo dõi connection count, queue lag và error. Xác minh worker mới không xử lý trùng message trong lúc Pod cũ graceful shutdown.

### Kịch bản E — Lỗi chỉ xuất hiện khi nhiều Pod mới cùng hoạt động

Một phiên bản mới làm tăng CPU 15% khi tải đồng thời cao. Thử nghiệm với một Pod đơn lẻ không phát hiện vấn đề.

**Đề xuất:** bắt đầu bằng batch nhỏ, theo dõi CPU/throttling và latency khi số Pod mới tăng. Không promote chỉ dựa trên smoke test nhẹ. Giữ đủ capacity cho Pod cũ nếu cần dừng rollout; điều chỉnh batch sau khi có dữ liệu tải thực tế.

## 9. Quy trình thực hành chọn batch

Trước mỗi release, ghi lại các quyết định sau:

1. **Số replica và tải đỉnh:** bao nhiêu Pod đang phục vụ, mỗi Pod còn bao nhiêu headroom?
2. **Mức unavailable chấp nhận được:** hệ thống có thể mất năng lực phục vụ bao nhiêu Pod mà vẫn đáp ứng SLO?
3. **Capacity surge:** cluster có thể đặt thêm bao nhiêu Pod ở đúng node/zone cần thiết?
4. **Fault domain:** batch có gom các Pod cùng zone, shard hoặc tenant không?
5. **Thứ tự rollout:** nhóm nào đại diện, nhóm nào có thể chịu tác động, điều kiện chuyển sang nhóm tiếp theo là gì?
6. **Quan sát:** metrics nào được tách theo phiên bản và thời gian quan sát tối thiểu bao lâu?
7. **Dừng và rollback:** ai quyết định pause, tiêu chí nào kích hoạt rollback, dữ liệu có tương thích với revision cũ không?

Ví dụ bảng kế hoạch:

| Giai đoạn | Phạm vi | Giới hạn rollout | Gate trước bước tiếp |
| --- | --- | --- | --- |
| 1 | Một nhóm Pod đại diện | Surge nhỏ, unavailable bằng 0 | Readiness, smoke test, 5xx và latency đạt |
| 2 | Một fault domain/zone hoặc shard | Giới hạn số Pod thay trong nhóm | Metrics theo zone/shard và downstream ổn định |
| 3 | Các nhóm tiếp theo | Tăng batch nếu capacity và metrics cho phép | Không có regression và đủ dữ liệu quan sát |
| 4 | Toàn bộ fleet | Hoàn tất rollout | Đủ replica Available, nghiệp vụ đạt, hồ sơ release hoàn chỉnh |

Các con số cụ thể phải lấy từ capacity, SLO và mức rủi ro của dịch vụ. Bảng này là mẫu lập kế hoạch; Deployment tiêu chuẩn không tự thực hiện các giai đoạn theo fault domain như mô tả nếu chưa có cách phân nhóm hoặc orchestration tương ứng.

## 10. Checklist trước, trong và sau rollout

### Trước rollout

- [ ] Xác định số replica, tải đỉnh, capacity mỗi Pod và headroom của dependency.
- [ ] Chọn `maxSurge` và `maxUnavailable` bằng số nguyên hoặc phần trăm đã tính toán.
- [ ] Xác nhận tổng capacity theo node/zone, quota, affinity và topology spread.
- [ ] Xác định fault domain, shard, tenant hoặc luồng nghiệp vụ cần rollout theo thứ tự.
- [ ] Readiness/startup/liveness probe và graceful shutdown đã được kiểm thử.
- [ ] Metrics theo phiên bản, alert, smoke test và gate cho từng batch sẵn sàng.
- [ ] Kế hoạch rollback và tương thích dữ liệu đã được xác minh.

### Trong rollout

- [ ] Theo dõi Available, Ready, Pending, Terminating và restart.
- [ ] Theo dõi phân bố Pod theo node/zone và mức tải của Pod còn lại.
- [ ] Quan sát 5xx, timeout, p95/p99, CPU, memory, connection, queue lag và KPI nghiệp vụ.
- [ ] Chỉ tiếp tục khi gate của batch hiện tại đạt và có đủ dữ liệu.
- [ ] Pause hoặc rollback khi vượt ngưỡng; ghi lại thời điểm và phạm vi ảnh hưởng.

### Sau rollout

- [ ] Deployment hoàn tất và đủ số replica Available.
- [ ] Không còn Pod mới Pending, crash loop hoặc endpoint không khỏe ngoài dự kiến.
- [ ] Metrics toàn fleet và theo từng fault domain ổn định.
- [ ] Smoke test và KPI nghiệp vụ đạt.
- [ ] Lưu cấu hình batch, thời gian rollout, digest, kết quả gate và quyết định phát hành.

## 11. Bài tập thực hành

### Bài tập 1 — Tính giới hạn rollout

Deployment có 10 replica, cấu hình `maxSurge: 20%` và `maxUnavailable: 10%`. Hãy tính số Pod surge tối đa và số Pod Available tối thiểu mục tiêu. Nếu cluster chỉ còn capacity cho một Pod, cấu hình này có phù hợp không?

**Gợi ý:** 20% của 10 là 2; 10% của 10 là 1. Controller có thể cần capacity cho hai Pod surge. Nếu chỉ còn chỗ cho một Pod, hãy điều chỉnh surge hoặc bổ sung capacity và kiểm tra lại thời gian rollout.

### Bài tập 2 — Đánh giá headroom

Một dịch vụ có 12 Pod, mỗi Pod xử lý trung bình 80 request/giây ở giờ cao điểm. Bạn chọn `maxUnavailable: 2`. Ước lượng tải trung bình trên mỗi Pod còn lại nếu traffic không đổi và phân phối đều. Có nên triển khai nếu mỗi Pod chỉ còn 10% CPU headroom?

**Gợi ý:** 12 Pod còn 10 Pod; tải trung bình tăng theo hệ số 12/10 = 1,2, tức khoảng 96 request/giây/Pod. Cần kiểm tra CPU, latency và phân phối traffic thực tế; 10% headroom có thể không đủ.

### Bài tập 3 — Chọn thứ tự theo zone

Một Deployment có 15 replica trên 3 zone. Chính sách yêu cầu không thay Pod ở zone thứ hai trước khi zone đầu tiên được xác minh ổn định. Có thể chỉ dùng `topologySpreadConstraints` để bảo đảm thứ tự này không? Hãy đề xuất cách triển khai.

**Gợi ý:** topology spread điều khiển phân bố scheduling, không quy định thứ tự rollout. Tách Deployment theo zone hoặc dùng progressive delivery controller có nhóm rollout và gate rõ ràng; kiểm soát Service/routing để chỉ nhóm đã được duyệt nhận traffic.

### Bài tập 4 — Quyết định pause

Trong rollout 20 replica, batch đầu tiên tạo hai Pod mới. Cả hai Ready nhưng p95 latency tăng 35%, số connection tới database gần ngưỡng giới hạn. Có nên để controller tiếp tục thay các Pod còn lại không?

**Gợi ý:** không tiếp tục chỉ dựa trên Ready. Pause rollout, kiểm tra latency và connection theo phiên bản, xác định nguyên nhân và so sánh với ngưỡng đã duyệt. Nếu regression liên quan bản mới, rollback khi dữ liệu tương thích; nếu chưa đủ dữ liệu, giữ trạng thái và điều tra.

### Bài tập 5 — Deployment hay nhiều Deployment?

Một dịch vụ cần thay toàn bộ Pod ở zone A, chờ 10 phút, rồi mới thay zone B và C. Hãy giải thích vì sao một Deployment RollingUpdate tiêu chuẩn chưa đủ để cam kết trình tự này.

**Gợi ý:** Deployment điều khiển replica và giới hạn surge/unavailable, scheduler phân bố Pod theo ràng buộc. Nó không có thuộc tính thứ tự theo zone. Có thể tách workload thành Deployment riêng cho từng zone và điều phối promote theo gate.

## Ghi nhớ

- `maxSurge` giới hạn Pod được tạo vượt replica mong muốn; `maxUnavailable` giới hạn Pod không sẵn sàng trong rollout.
- Batch size phải dựa trên tải đỉnh, headroom, capacity, mức rủi ro và khả năng quan sát.
- Batch nhỏ giúp giới hạn phạm vi ảnh hưởng; batch lớn rút ngắn thời gian nhưng tăng số người dùng/luồng có thể chịu lỗi.
- Chọn thứ tự theo fault domain, zone, shard, tenant hoặc luồng nghiệp vụ; đánh giá cả số lượng và vị trí của Pod được thay.
- Deployment controller không bảo đảm thứ tự rollout theo zone; topology spread chỉ giúp phân bố Pod.
- PDB không thay thế `maxUnavailable` của Deployment RollingUpdate; StatefulSet có cơ chế cập nhật khác.
- Chỉ chuyển sang batch tiếp theo khi Pod Available, metrics, dependency và KPI nghiệp vụ đạt tiêu chí đã định.
- Rollback workload không tự hoàn tác dữ liệu; phải kiểm tra tương thích schema và side effect trước khi quay revision.
