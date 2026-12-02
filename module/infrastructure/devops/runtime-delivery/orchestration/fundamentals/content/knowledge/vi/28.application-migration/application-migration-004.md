# Thiết lập nhu cầu tài nguyên từ số liệu và thử nghiệm

Khi chuyển một ứng dụng lên Kubernetes, nhóm triển khai phải xác định mỗi Pod cần bao nhiêu CPU, bộ nhớ và dung lượng lưu trữ tạm thời. Nếu khai báo quá thấp, ứng dụng có thể bị thiếu tài nguyên, bị throttling, OOMKilled hoặc bị eviction. Nếu khai báo quá cao, scheduler khó xếp Pod lên node, cụm phải mở rộng sớm và chi phí vận hành tăng.

Cách sizing đáng tin cậy bắt đầu từ dữ liệu của workload thật, sau đó kiểm chứng bằng thử nghiệm tải trên cấu hình gần với môi trường đích. Các con số cuối cùng cần phản ánh cả hành vi của ứng dụng sau migration, các container phụ trợ và mức tải mà dịch vụ phải phục vụ.

## 1. Hiểu đúng request và limit

Kubernetes dùng hai giá trị chính cho mỗi loại tài nguyên:

- **Request** là lượng tài nguyên mà Pod khai báo cần. Scheduler dùng request để quyết định Pod có thể được đặt lên node hay không. Khi CPU bị tranh chấp, request cũng ảnh hưởng đến trọng số chia sẻ CPU.
- **Limit** là mức tối đa mà container được phép sử dụng đối với tài nguyên có giới hạn tương ứng. Cách thực thi khác nhau giữa CPU và bộ nhớ.

| Tài nguyên | Request có ý nghĩa gì? | Limit có ý nghĩa gì? |
|---|---|---|
| CPU | Là cơ sở để scheduler tính khả năng chứa Pod và để hệ thống phân chia CPU khi tranh chấp | Container có thể bị throttling khi chạm giới hạn |
| Memory | Giúp scheduler tính chỗ đặt Pod và góp phần xác định mức ưu tiên khi node thiếu bộ nhớ | Vượt giới hạn có thể khiến tiến trình trong container bị OOMKilled |
| Ephemeral storage | Khai báo nhu cầu lưu trữ tạm trên node để scheduler tính chỗ | Vượt giới hạn có thể khiến Pod bị eviction |

CPU được biểu diễn theo số lõi hoặc millicore: 1 CPU tương đương 1000m, vì vậy 250m tương đương một phần tư lõi. Bộ nhớ thường dùng Mi và Gi; 1Gi bằng 1024Mi. Cần phân biệt đơn vị nhị phân Mi/Gi với MB/GB khi đối chiếu số liệu từ hệ thống giám sát.

Request không phải là cam kết container luôn được cấp riêng một lõi CPU hoặc một vùng RAM vật lý. Với CPU, request ảnh hưởng đến lập lịch và chia sẻ khi tranh chấp; container vẫn có thể dùng nhiều hơn request nếu node còn tài nguyên và không bị giới hạn. Với memory, request cũng không phải mức trần: container có thể dùng nhiều hơn request, nhưng khi node chịu áp lực bộ nhớ, Pod có mức sử dụng cao so với request có thể dễ bị xem xét eviction hơn.

CPU limit được thực thi bằng throttling. Một limit quá thấp có thể làm tăng độ trễ dù node vẫn còn CPU nhàn rỗi. Memory limit được thực thi theo cách khác: khi container vượt giới hạn, kernel có thể kết thúc tiến trình để bảo vệ node. Vì vậy không nên áp dụng cùng một cách suy luận cho CPU và memory.

## 2. Thu thập dữ liệu đại diện cho workload

Trước khi chọn con số, cần mô tả workload mà ứng dụng phải xử lý. Ghi nhận ít nhất:

- Lưu lượng bình thường, giờ cao điểm, đỉnh đột biến và tốc độ tăng tải.
- Số request mỗi giây, độ đồng thời, kích thước request/response và tỷ lệ tác vụ đọc/ghi.
- Các tác vụ nền, lịch batch, cron job, xử lý hàng đợi và thời gian chạy dài.
- Yêu cầu về độ trễ, tỷ lệ lỗi, thời gian khởi động và thời gian phục hồi.
- Số replica dự kiến, giới hạn mở rộng và mức dự phòng khi một Pod hoặc node gặp sự cố.

Đo ở cấp container và Pod. Một Pod có thể gồm ứng dụng chính, service mesh proxy, logging agent hoặc sidecar khác; chỉ đo container ứng dụng sẽ bỏ sót phần tài nguyên mà Pod thực sự cần. Cũng cần tính đến init container, tiến trình khởi động, cache, garbage collection, tải dữ liệu ban đầu và các volume tạm.

| Số liệu | Dùng để quyết định |
|---|---|
| CPU usage theo thời gian và các percentile p50/p90/p95/p99 | Request CPU và khả năng xử lý tải bền vững |
| CPU throttling | Kiểm tra limit CPU có đang làm chậm ứng dụng |
| Memory working set, RSS và mức dùng theo thời gian | Request memory, memory limit và xu hướng tăng bộ nhớ |
| OOMKilled, restart và eviction | Phát hiện cấu hình bộ nhớ hoặc dung lượng tạm chưa phù hợp |
| Ephemeral storage, log và dữ liệu trong emptyDir | Request/limit lưu trữ tạm |
| Throughput, độ trễ p95/p99, error rate | Xác định mức tải mà một replica có thể phục vụ mà vẫn đạt SLO |

Có thể dùng Metrics Server và lệnh kubectl top để xem mức dùng hiện tại. Đây là ảnh chụp ngắn hạn, không thay thế dữ liệu lịch sử. Với sizing, nên lưu chuỗi thời gian bằng hệ thống giám sát như Prometheus hoặc nền tảng metrics của cluster để quan sát cả giờ cao điểm, chu kỳ batch và các đợt tăng tải. Đối chiếu số liệu hạ tầng với telemetry của ứng dụng để biết tài nguyên tăng do lưu lượng, truy vấn chậm, cache miss hay một thay đổi trong code.

Dữ liệu phải được thu thập trong khoảng thời gian đại diện cho chu kỳ vận hành. Một lần chạy thử ngắn có thể bỏ qua memory leak, tác vụ định kỳ, cache warm-up hoặc tải cuối ngày. Nếu chưa có dữ liệu production, hãy dùng staging với dữ liệu và cấu hình gần thực tế, sau đó kiểm chứng lại khi rollout theo từng giai đoạn.

## 3. Quy trình xác định request và limit

### Bước 1: Lập baseline

Đo ứng dụng ở môi trường hiện tại và ghi lại tải đầu vào cùng các chỉ số tài nguyên. Nếu đang chuyển từ VM sang container, hãy tách phần dùng của ứng dụng khỏi agent hệ điều hành hoặc tiến trình không đi cùng container. Sau đó xác định những thành phần mới xuất hiện khi chạy trên Kubernetes, chẳng hạn sidecar proxy, agent bảo mật hoặc exporter.

Không lấy tổng CPU/RAM của một máy ảo rồi chia đều cho số replica một cách máy móc. VM có thể chạy nhiều dịch vụ, có phần tài nguyên dự phòng riêng, hoặc có cấu hình cache khác với container. Cần quy đổi theo tải mà từng instance thực sự xử lý.

### Bước 2: Chạy thử ở tải mục tiêu

Dùng kịch bản thể hiện các trạng thái quan trọng:

1. Tải ổn định ở mức bình thường.
2. Tải cao điểm trong thời gian đủ dài để quan sát bộ nhớ và độ trễ.
3. Tăng tải nhanh hoặc burst để kiểm tra khả năng hấp thụ đột biến.
4. Tải kéo dài để phát hiện memory leak, queue tăng dần hoặc suy giảm hiệu năng.
5. Khởi động lạnh, rollout và scale-out để đo chi phí khởi tạo.
6. Mất một Pod hoặc node để xác nhận các replica còn lại có thể duy trì SLO.

Giữ cố định phiên bản ứng dụng, dữ liệu thử nghiệm, giới hạn kết nối và cấu hình node giữa các lần so sánh. Khi thay đổi một yếu tố, ghi lại thay đổi đó để tránh gán nhầm nguyên nhân.

### Bước 3: Chọn CPU request

Dùng mức CPU tiêu thụ ở tải mục tiêu làm cơ sở. Một cách khởi đầu là lấy p95 CPU usage trên mỗi Pod ở tải đại diện rồi nhân với hệ số dự phòng. Hệ số 1,15–1,30 có thể dùng làm ví dụ ban đầu, nhưng phải điều chỉnh theo độ biến động của tải, SLO và kết quả thử nghiệm.

Công thức tham khảo:

**CPU request = p95 CPU usage ở tải mục tiêu × hệ số dự phòng**

Không lấy p50 làm chuẩn duy nhất vì nó có thể thấp hơn đáng kể nhu cầu trong giờ cao điểm. Cũng không nhất thiết lấy một đỉnh tức thời làm request nếu đỉnh đó rất ngắn và không ảnh hưởng đến SLO. Cần kiểm tra phân phối tải và xác nhận Pod vẫn đáp ứng độ trễ khi CPU bị tranh chấp.

CPU limit là lựa chọn cần cân nhắc riêng. Nếu đặt quá sát request, container có thể bị throttling trong các đợt burst. Có thể để CPU limit không khai báo nếu chính sách vận hành cho phép và cluster được quản lý bằng request cùng cơ chế capacity phù hợp. Nếu đặt limit, hãy thử tải và theo dõi throttling cũng như độ trễ trước khi chốt.

### Bước 4: Chọn memory request và limit

Bộ nhớ thường khó co giãn an toàn hơn CPU vì vượt memory limit có thể dẫn đến OOMKilled. Hãy theo dõi working set và RSS trong các tình huống tải mục tiêu, cache warm-up, garbage collection, xử lý dữ liệu lớn và khởi động.

Có thể dùng p95 working set làm điểm bắt đầu cho memory request, cộng thêm khoảng dự phòng phản ánh độ biến động. Memory limit cần đủ cao để chứa mức dùng hợp lệ ở các tình huống đỉnh đã thử nghiệm, cộng phần dự phòng cho khởi động, cache và hoạt động runtime. Không dùng một hệ số cố định cho mọi ứng dụng; dịch vụ JVM, ứng dụng native, worker xử lý ảnh và workload có cache sẽ có hành vi bộ nhớ khác nhau.

Nếu memory request và limit bằng nhau cho tất cả container, Pod có thể đạt QoS class Guaranteed khi các điều kiện CPU và memory tương ứng cũng được đáp ứng. Nếu request thấp hơn limit, Pod thường thuộc Burstable. Pod không khai báo request/limit CPU và memory thuộc BestEffort. QoS ảnh hưởng đến hành vi khi node thiếu tài nguyên, nên cần hiểu hệ quả trước khi thay đổi các giá trị.

### Bước 5: Tính ephemeral storage

Đo dung lượng ghi vào container writable layer, log và các volume emptyDir trên node. Đặt request và limit phù hợp nếu workload ghi file tạm, tải artifact, giải nén dữ liệu hoặc tạo log lớn. Với emptyDir, có thể đặt sizeLimit để ngăn một tác vụ chiếm hết dung lượng node. Dung lượng persistent volume cần được sizing riêng theo dữ liệu cần lưu lâu dài; không gộp nó vào ephemeral storage.

### Bước 6: Tính số replica và ngân sách cluster

Từ load test, xác định throughput bền vững mà một Pod có thể phục vụ trong khi vẫn đạt SLO. Ước tính số Pod cần cho tải đỉnh:

**Số replica cần thiết = làm tròn lên (throughput đỉnh / throughput bền vững mỗi Pod)**

Sau đó cộng dự phòng cho tình huống mất Pod hoặc node, thời gian scale-out và rollout. Không nên thiết kế để toàn bộ capacity chỉ vừa đủ cho tải đỉnh khi tất cả replica đều khỏe mạnh.

Ngân sách tài nguyên của workload được tính từ tổng request của các Pod có thể chạy đồng thời. Khi tính capacity node, dùng allocatable thay vì tổng capacity, đồng thời dành chỗ cho hệ điều hành, kubelet, DaemonSet, ingress, monitoring và các workload khác. Tính cả số Pod tăng tạm thời trong rolling update do maxSurge và số replica tối đa của HPA. Scheduler đặt Pod dựa trên request; vì thế tổng limit lớn hơn allocatable không tự động có nghĩa Pod không thể được lập lịch, nhưng mức overcommit cao làm tăng rủi ro tranh chấp và OOM khi tải tăng đồng thời.

## 4. Ví dụ sizing cho một API

Giả sử load test với lưu lượng mục tiêu cho kết quả trên mỗi Pod như sau:

| Chỉ số | Kết quả đo |
|---|---:|
| CPU p50 | 280m |
| CPU p95 | 420m |
| CPU p99 | 610m |
| Memory working set p95 | 620Mi |
| Memory working set đỉnh hợp lệ | 820Mi |
| Throughput bền vững trong SLO | 100 request/giây |

Nhóm chọn hệ số dự phòng CPU 1,25 và memory request 1,20 để bắt đầu vòng thử nghiệm tiếp theo:

- CPU request: 420m × 1,25 = 525m; làm tròn cấu hình lên 600m.
- Memory request: 620Mi × 1,20 = 744Mi; chọn 768Mi.
- Memory limit: đỉnh hợp lệ 820Mi cộng dự phòng khoảng 20% xấp xỉ 984Mi; chọn 1Gi rồi kiểm tra lại với tải kéo dài.
- Nếu tải đỉnh là 240 request/giây, cần ít nhất 3 Pod theo throughput đo được. Nếu muốn vẫn phục vụ đủ tải khi mất một Pod, đặt tối thiểu 4 Pod khỏe mạnh trong kịch bản này.

Đây là cấu hình khởi đầu dựa trên số liệu giả định, không phải giá trị mặc định cho mọi API. Nếu lần thử tiếp theo cho thấy memory tăng liên tục, CPU throttling cao hoặc độ trễ vượt SLO, cần điều chỉnh và chạy lại kịch bản.

Ví dụ Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api:1.0 # Thay bằng image đã publish của ứng dụng
          resources:
            requests:
              cpu: "600m"
              memory: "768Mi"
              ephemeral-storage: "1Gi"
            limits:
              memory: "1Gi"
              ephemeral-storage: "2Gi"
```

Ví dụ HPA dựa trên CPU:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 4
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

HPA tính CPU utilization theo tỷ lệ giữa mức dùng và CPU request. Vì vậy request ảnh hưởng trực tiếp đến ngưỡng scale: request quá cao có thể làm utilization thấp hơn thực tế cảm nhận của dịch vụ; request quá thấp có thể khiến HPA scale quá sớm. Cần khai báo CPU request cho các container liên quan trong Pod hoặc cân nhắc metric ContainerResource nếu muốn theo dõi riêng container ứng dụng. HPA cũng cần metrics pipeline hoạt động và giới hạn maxReplicas phải phù hợp với capacity cluster.

## 5. Kiểm chứng sau khi triển khai

Sau khi áp dụng cấu hình, kiểm tra trạng thái thực tế của Pod và node:

```bash
kubectl top pods -n production --containers
kubectl describe pod <pod-name> -n production
kubectl get hpa -n production
kubectl describe node <node-name>
kubectl get events -n production --sort-by=.lastTimestamp
```

Kết hợp kết quả này với dashboard lịch sử. Một lần chạy kubectl top chỉ cho biết mức dùng tại thời điểm quan sát; hãy xem chuỗi thời gian trong toàn bộ đợt thử nghiệm để tìm peak, xu hướng và tương quan với latency.

| Dấu hiệu | Cách diễn giải và hướng xử lý |
|---|---|
| CPU throttling tăng, latency tăng theo | Kiểm tra CPU limit, request và mức CPU cần cho tải thực tế |
| CPU thấp nhưng Pod Pending | Kiểm tra tổng request, allocatable, taint/toleration, affinity và giới hạn Pod trên node |
| OOMKilled hoặc restart do bộ nhớ | Kiểm tra memory limit, working set, heap, cache và mức tăng bộ nhớ theo thời gian |
| Pod bị eviction do ephemeral storage | Kiểm tra log, writable layer, emptyDir và dung lượng node |
| HPA không scale như dự kiến | Kiểm tra metrics, CPU request, target utilization, min/max replicas và sự kiện HPA |
| Rollout làm Pod Pending hoặc tải cũ bị ảnh hưởng | Tính lại capacity cho maxSurge, readiness và số replica còn khả dụng |
| Node thường xuyên MemoryPressure hoặc DiskPressure | Kiểm tra tổng request/limit, workload khác và phần tài nguyên dành cho hệ thống |

Chỉ coi sizing đạt yêu cầu khi dịch vụ duy trì SLO ở tải mục tiêu và kịch bản đỉnh, không có OOMKilled hoặc eviction ngoài dự kiến, CPU throttling nằm trong ngưỡng chấp nhận, Pod được scheduler đặt ổn định và HPA scale đúng khi tải thay đổi. Sau rollout, tiếp tục quan sát production theo từng giai đoạn; số liệu production sẽ giúp hiệu chỉnh các giả định từ staging.

## 6. Những sai lầm thường gặp

- Sao chép request/limit từ một ứng dụng khác dù runtime, mô hình tải và hành vi bộ nhớ khác nhau.
- Chọn request theo mức trung bình, khiến cấu hình thiếu hụt trong giờ cao điểm.
- Đặt CPU limit quá thấp rồi quy lỗi độ trễ cho mạng hoặc database mà không kiểm tra throttling.
- Đặt memory limit sát mức dùng bình thường, bỏ qua startup, cache, GC hoặc xử lý dữ liệu lớn.
- Chỉ đo container ứng dụng và quên sidecar, init container, log cùng dung lượng tạm.
- Dùng số liệu của một lần benchmark ngắn để đại diện cho chu kỳ tải dài.
- Tính tổng tài nguyên theo số replica hiện tại mà quên HPA maxReplicas, rolling update và dự phòng khi node lỗi.
- Thay request rồi không đánh giá lại HPA, vì thay đổi request cũng làm thay đổi cách tính CPU utilization.

Sizing là một vòng lặp đo, ước lượng, thử nghiệm và hiệu chỉnh. Mỗi thay đổi về phiên bản ứng dụng, runtime, sidecar, mô hình traffic, dữ liệu hoặc cấu hình node đều có thể làm thay đổi nhu cầu tài nguyên. Vì vậy hãy lưu lại số liệu, kịch bản thử nghiệm và lý do chọn từng request/limit để lần migration hoặc lần nâng tải tiếp theo có thể so sánh và điều chỉnh có căn cứ.

