# Probe thất bại, ứng dụng chậm khởi động và vòng lặp khởi động lại trong Kubernetes

Trong Kubernetes, một container có thể **đang chạy nhưng chưa sẵn sàng nhận lưu lượng**, hoặc **bị khởi động lại liên tục dù tiến trình không tự thoát**. Ba cơ chế `startupProbe`, `readinessProbe` và `livenessProbe` giúp kubelet nhận biết các trạng thái đó. Nếu chọn sai loại probe, kiểm tra sai endpoint hoặc đặt ngưỡng thời gian không phù hợp, chính cơ chế tự phục hồi có thể tạo ra sự cố.

Bài này thuộc phần **Chẩn đoán workload** của lộ trình **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trọng tâm là điều tra triệu chứng từ Pod, Deployment, Service đến sự kiện và log, xác định nguyên nhân thực sự, sửa manifest có kiểm soát và kiểm chứng workload quay lại trạng thái mong muốn.

## 1. Kết quả cần đạt

Sau khi học, bạn có thể:

- Phân biệt Pod `Running`, container `Ready`, `CrashLoopBackOff` và nguyên nhân container restart.
- Giải thích chính xác tác dụng của `startupProbe`, `readinessProbe`, `livenessProbe` và cách chúng tương tác.
- Dùng `kubectl describe`, `kubectl logs --previous`, Events, container status và EndpointSlice để truy vết probe thất bại.
- Thiết kế thời gian chờ phù hợp với ứng dụng khởi động chậm; tách health check sống, sẵn sàng và khởi tạo.
- Sửa Deployment, quan sát rollout, đánh giá tác động tới Service và biết khi nào cần rollback.

## 2. Hiểu cơ chế trước khi chẩn đoán

### 2.1. Trạng thái mong muốn khác với trạng thái thực tế

Deployment mô tả trạng thái mong muốn, ví dụ hai replica chạy một phiên bản ứng dụng. Deployment controller tạo hoặc thay thế Pod để tiến tới số replica đó; kubelet trên node chịu trách nhiệm vận hành container và chạy các probe được khai báo.

Các trạng thái dễ bị nhầm:

| Quan sát | Ý nghĩa thực tế |
| --- | --- |
| Pod ở phase `Running` | Pod đã được gắn với node và có container đang chạy, đang khởi động hoặc đang được khởi động lại; **không đảm bảo ứng dụng phục vụ request được**. |
| Cột `READY` là `0/1` | Container chưa được đánh dấu Ready; thường do chưa khởi tạo xong hoặc readiness probe thất bại. |
| Cột `RESTARTS` tăng | Container đã bị khởi động lại; phải kiểm tra `lastState`, lý do thoát, probe và Events để biết nguyên nhân. |
| `CrashLoopBackOff` | Kubelet đang trì hoãn lần khởi động tiếp theo sau nhiều lần container kết thúc hoặc bị restart. Đây là trạng thái chờ/backoff của container, không phải một Pod phase riêng. |
| Deployment `AVAILABLE` thấp | Số Pod đáp ứng điều kiện available chưa đủ; có thể do readiness, thời gian `minReadySeconds` hoặc nguyên nhân khác. |
| Service trả lỗi hoặc không có backend | Cần xem Pod Ready, selector và EndpointSlice; Service không tự làm ứng dụng trở nên khỏe mạnh. |

Một Pod có thể tồn tại trong khi container bên trong restart nhiều lần. Ngược lại, Deployment thay hẳn Pod sẽ tạo Pod mới với tên/UID khác. Vì vậy phải đối chiếu **Pod UID, thời điểm tạo, restart count và rollout**, không kết luận dựa trên một ảnh chụp `kubectl get pods`.

### 2.2. Ba loại probe và hậu quả khi thất bại

| Probe | Câu hỏi cần trả lời | Khi thất bại đủ ngưỡng | Khi nào dùng |
| --- | --- | --- | --- |
| `startupProbe` | Ứng dụng đã hoàn tất giai đoạn khởi động tối thiểu chưa? | Kubelet restart container. Trong lúc chưa thành công, liveness và readiness chưa chạy. | Ứng dụng cold start, tải cache, migrate/khởi tạo kéo dài, thời gian boot biến động. |
| `readinessProbe` | Ứng dụng **ngay lúc này** có thể nhận request hay không? | Container tiếp tục chạy, Pod được đánh dấu NotReady và không được chọn làm endpoint sẵn sàng cho lưu lượng Service thông thường. | Ứng dụng chưa warm up, tạm quá tải hoặc thiếu điều kiện thiết yếu để phục vụ request. |
| `livenessProbe` | Ứng dụng có bị kẹt đến mức phải restart để tự phục hồi không? | Kubelet restart container theo chính sách và thời gian kết thúc áp dụng. | Phát hiện deadlock hoặc trạng thái không thể tự hồi phục của tiến trình. |

Điểm mấu chốt: **readiness thất bại không tự làm tăng restart count**. Nếu vừa có readiness failure vừa có restart, cần tìm thêm liveness/startup failure, tiến trình tự thoát, OOM hoặc sự kiện khác.

Khi có `startupProbe`, liveness và readiness bị trì hoãn cho tới khi startup thành công. Startup probe chỉ có nhiệm vụ đi qua giai đoạn khởi tạo **mỗi lần container bắt đầu chạy**; sau khi đạt, readiness và liveness tiếp tục hoạt động độc lập. Startup thành công **không đồng nghĩa** Pod đã Ready.

```mermaid
flowchart TD
    A[Container bắt đầu chạy] --> B{Có startupProbe?}
    B -->|Có| C{Startup đạt?}
    C -->|Chưa| D{Đủ lần thất bại?}
    D -->|Chưa| C
    D -->|Có| R[Restart container]
    C -->|Đạt| E[Chạy readiness và liveness]
    B -->|Không| E
    E --> F{Readiness đạt?}
    F -->|Không| G[Pod NotReady]
    F -->|Có| H[Pod có thể Ready]
    E --> I{Liveness lỗi đủ ngưỡng?}
    I -->|Có| R
    R --> A
```

### 2.3. Probe kiểm tra bằng cách nào?

Kubernetes hỗ trợ các phương thức thường gặp:

- `httpGet`: kubelet gọi HTTP tới **địa chỉ IP của Pod** và cổng được chỉ định; mã HTTP từ `200` đến dưới `400` được xem là thành công. Cần kiểm tra đúng `path`, `port`, `scheme`, Host/header khi ứng dụng có virtual host hoặc TLS.
- `tcpSocket`: thành công nếu mở được kết nối TCP tới cổng. Nó chỉ xác nhận có listener, **không** chứng minh API xử lý request đúng.
- `exec`: chạy lệnh trong container; mã thoát `0` là thành công. Lệnh phải tồn tại trong image, chạy nhanh và không tạo tải đáng kể.
- `grpc`: sử dụng gRPC Health Checking Protocol, cần ứng dụng triển khai health service; trường `port` của gRPC probe dùng số cổng, không dùng tên cổng.

HTTP/TCP probe của kubelet không đi qua `ClusterIP` của Service. Một lần gọi `curl localhost` thành công bên trong container chưa đủ để chứng minh kubelet gọi được `PodIP:port`, đặc biệt khi tiến trình chỉ bind `127.0.0.1`.

### 2.4. Các tham số thời gian phải hiểu đúng

| Tham số | Ý nghĩa | Mặc định thường gặp |
| --- | --- | --- |
| `initialDelaySeconds` | Chờ một khoảng sau khi container bắt đầu trước khi probe tương ứng chạy. | `0` |
| `periodSeconds` | Chu kỳ dự kiến giữa các lần probe. | `10` giây |
| `timeoutSeconds` | Thời gian tối đa cho một lần probe trước khi tính thất bại. | `1` giây |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi áp dụng hành động của probe. | `3` |
| `successThreshold` | Số lần thành công liên tiếp cần để chuyển sang thành công sau khi thất bại. | `1`; liveness và startup phải là `1` |

Với `startupProbe.periodSeconds: 5` và `failureThreshold: 24`, ngân sách startup **xấp xỉ 120 giây** (24 × 5), không phải cam kết chính xác 120 giây. Thời điểm bắt đầu, thời gian thực thi probe, timeout và lịch chạy của kubelet có thể làm mốc thực tế thay đổi. Chọn ngưỡng dựa trên số đo cold start trong điều kiện tải, không chỉ dựa trên một lần chạy ở máy phát triển.

Giảm `periodSeconds` để phát hiện nhanh hơn cũng tăng số lần health check. Tăng `timeoutSeconds` quá rộng có thể che giấu ứng dụng thực sự kẹt; đặt quá thấp có thể tạo lỗi giả khi CPU bị throttling hoặc node tải cao.

## 3. Nhận diện triệu chứng và khoanh vùng ban đầu

### 3.1. Bộ lệnh chẩn đoán theo thứ tự

Trong các ví dụ, thay `NS` bằng namespace, `POD` bằng tên Pod, `APP` bằng tên container, `DEPLOY` bằng Deployment và `SVC` bằng Service thực tế. Bắt đầu với thao tác đọc, ghi nhận thời điểm điều tra để đối chiếu log:

```bash
kubectl get deployment,pod -n NS -o wide
kubectl get pod POD -n NS -o yaml
kubectl describe pod POD -n NS
kubectl get events -n NS --sort-by=.metadata.creationTimestamp
```

Trong `kubectl describe pod`, đối chiếu các mục:

- `Containers / State`: đang `Running`, `Waiting` hay `Terminated`?
- `Last State / Reason / Exit Code / Finished At`: lần container trước kết thúc vì gì và lúc nào?
- `Restart Count`: giá trị có tăng giữa các lần quan sát không?
- `Liveness / Readiness / Startup`: endpoint, cổng và ngưỡng hiện **đang được áp dụng** có giống kỳ vọng không?
- `Conditions` và `Events`: `Ready=False`, `ContainersReady=False`, `Unhealthy`, `Killing`, `BackOff`, `OOMKilled` hay lỗi mount/image?

Tiếp theo, đọc log của **lần chạy hiện tại và lần chạy ngay trước đó**:

```bash
kubectl logs POD -n NS -c APP --timestamps --tail=200
kubectl logs POD -n NS -c APP --previous --timestamps --tail=200
```

`--previous` đặc biệt hữu ích với container restart nhanh, nhưng sẽ báo lỗi nếu không còn instance trước đó để đọc. Events cũng có thời hạn lưu giữ và có thể đã biến mất; nếu không thấy Event không có nghĩa sự cố chưa từng xảy ra.

Để quan sát thay đổi:

```bash
kubectl get pod -n NS -w
kubectl rollout status deployment/DEPLOY -n NS --timeout=180s
kubectl get endpointslice -n NS -l kubernetes.io/service-name=SVC
```

`kubectl rollout status` phản ánh tiến độ rollout, không thay thế kiểm tra tỷ lệ lỗi ứng dụng. Nếu dùng `kubectl top pod -n NS --containers`, cluster phải có nguồn Metrics API, thường là Metrics Server.

### 3.2. Bảng suy luận nhanh

| Triệu chứng quan sát | Nghi vấn ưu tiên | Bằng chứng nên tìm |
| --- | --- | --- |
| `Running 0/1`, `RESTARTS 0` | Readiness chưa đạt hoặc chưa khởi tạo xong | `Readiness probe failed`, response code, `Pod Ready=False`, endpoint condition. |
| `RESTARTS` tăng kèm `Liveness probe failed` | Liveness quá nhạy, sai endpoint hoặc ứng dụng treo thật | Event `Unhealthy`/`Killing`, latency health endpoint, log trước restart. |
| `RESTARTS` tăng ngay lúc boot, `Startup probe failed` | Startup vượt ngân sách hoặc probe startup sai | Thời gian từ `Started` tới lỗi, listen port, route và startup duration. |
| `CrashLoopBackOff`, `Last State: Error` | Tiến trình tự thoát, thiếu cấu hình, lỗi entrypoint, hoặc bị kubelet kill | Exit code, log `--previous`, Events; **chưa đủ cơ sở quy cho probe**. |
| `Last State: OOMKilled` | Dùng quá giới hạn bộ nhớ | Limit, memory usage, heap, log và thời điểm OOM. |
| `ImagePullBackOff` / `ErrImagePull` | Không tải được image | Image name/tag, registry, credential và Events; probe chưa chạy. |
| `readiness` pass nhưng Service vẫn không đến được Pod | Selector/`targetPort`/EndpointSlice/networking sai | Labels, Service spec, EndpointSlice, đường đi request. |
| Pod bị thay tên liên tục trong rollout | Deployment/ReplicaSet đang tạo Pod mới | `kubectl describe deployment`, ReplicaSet, lịch sử rollout, thay vì chỉ nhìn restart count của một Pod. |

## 4. Chẩn đoán thông điệp probe thường gặp

### 4.1. `connection refused`

Ví dụ Event:

```text
Readiness probe failed: Get "http://10.2.1.8:8080/readyz":
dial tcp 10.2.1.8:8080: connect: connection refused
```

Kết nối đến cổng không được chấp nhận tại thời điểm probe. Các khả năng thường gặp:

1. Ứng dụng chưa kịp mở listener; kiểm tra log và mốc thời gian khởi động.
2. Probe trỏ sai cổng, tên cổng hoặc cấu hình `containerPort` không khớp cổng ứng dụng thực sự listen.
3. Ứng dụng chỉ bind `127.0.0.1`; kubelet gọi đến Pod IP nên không kết nối được. Ứng dụng thường cần bind `0.0.0.0` cho cổng phục vụ.
4. Container đã thoát trước khi listener sẵn sàng; nguyên nhân gốc nằm trong log/exit code.

Đừng vội tăng `failureThreshold` trước khi xác nhận cổng và địa chỉ listen.

### 4.2. `HTTP probe failed with statuscode: 404/401/503`

- `404`: sai `path`, base path, virtual host hoặc ứng dụng chưa đăng ký route.
- `401/403`: endpoint probe yêu cầu authentication/authorization không phù hợp. Tạo health route nội bộ đáp ứng không cần token nhạy cảm.
- `503`: ứng dụng chủ động báo chưa sẵn sàng, có thể là hành vi **đúng** của readiness; đối chiếu lý do trong log/metrics.
- `500`: lỗi handler hoặc dependency; xác định health check đang kiểm tra điều gì.

Không nên dùng cùng một endpoint kiểm tra database, cache, queue cho cả readiness và liveness: một database chung gặp sự cố có thể làm **toàn bộ replica bị restart đồng loạt**, khiến thời gian phục hồi kéo dài. Liveness nên phản ánh tiến trình có cần restart để hồi phục hay không; readiness có thể phụ thuộc vào điều kiện tối thiểu để phục vụ request.

### 4.3. `context deadline exceeded` hoặc timeout

Probe không có phản hồi đủ nhanh. Kiểm tra handler có thao tác đắt tiền không, event loop/thread pool có nghẽn không, CPU có bị throttling, GC có kéo dài, node có quá tải, cổng/TLS có hoạt động đúng và `timeoutSeconds` có đủ cho health check bình thường không.

Không kết luận đơn giản là “mạng chậm”. Một ứng dụng có thể xử lý request thực tế tốt nhưng health handler lại chờ truy vấn dependency; cũng có thể health handler nhẹ nhưng toàn bộ ứng dụng đang kiệt tài nguyên.

### 4.4. `CrashLoopBackOff` không đồng nghĩa probe sai

Luồng điều tra một lần restart:

1. Xem `Last State: Terminated`, `Reason`, `Exit Code` và `Finished At`.
2. So thời gian đó với Event `Unhealthy`/`Killing`; nếu có probe failure ngay trước `Killing`, probe nhiều khả năng đã kích hoạt restart.
3. Nếu `OOMKilled`, tập trung vào bộ nhớ, limit và hoạt động của ứng dụng.
4. Nếu `Error` hoặc exit code khác `0` mà không có Event probe, đọc `--previous` để tìm exception, cấu hình thiếu, lỗi kết nối dependency, permission hoặc command/entrypoint.
5. Nếu Pod mới đang thay Pod cũ, kiểm tra rollout và lịch sử Deployment/ReplicaSet; đó là luồng điều phối khác với restart container trong cùng Pod.

Exit code `137` thường liên quan `SIGKILL` nhưng **không đủ để kết luận OOM** nếu thiếu `Reason: OOMKilled` và bằng chứng bổ sung. Restart tự động còn chịu ảnh hưởng của `restartPolicy` của Pod; với Pod do Deployment quản lý, chính sách áp dụng là `Always`.

## 5. Quy trình điều tra end-to-end

### Bước 1: Xác nhận triệu chứng và phạm vi ảnh hưởng

Ghi nhận tên workload, namespace, replica mong muốn/sẵn sàng, thời điểm triển khai bản mới, Pod nào bị lỗi, traffic/HTTP 5xx có tăng không. So sánh Pod lỗi với Pod khỏe cùng Deployment. Nếu chỉ một node có sự cố, kiểm tra thêm scheduling, tài nguyên và trạng thái node.

### Bước 2: Tách “không Ready” khỏi “bị restart”

- `READY` giảm nhưng `RESTARTS` giữ nguyên: bắt đầu từ readiness, điều kiện ứng dụng và EndpointSlice.
- `RESTARTS` tăng: xem `lastState`, Event probe, OOM và log `--previous`.
- Không tạo Pod/không pull được image: xử lý lỗi scheduling, image, secret, volume trước khi xem probe.

### Bước 3: Đối chiếu manifest với hành vi của ứng dụng

Đọc giá trị probe **trong Pod hiện tại** vì Deployment đã sửa có thể chưa rollout tới mọi Pod. Kiểm tra đồng thời:

- Endpoint thực tế là `/livez`, `/readyz` hay `/health`? Trả mã HTTP nào trong từng trạng thái?
- Ứng dụng listen ở cổng nào và bind địa chỉ nào? `httpGet.port` có trỏ đúng tên/số cổng?
- Boot bình thường và boot tệ nhất mất bao lâu? Có bước tải dữ liệu, migrate schema, kết nối dependency hay warm up?
- Readiness có thể chuyển từ pass sang fail và trở lại không? Liveness có đang phụ thuộc vào hạ tầng bên ngoài không?

Nếu image có shell/công cụ HTTP, có thể tự kiểm tra trong container:

```bash
kubectl exec -n NS POD -c APP -- sh -c 'wget -S -O - http://127.0.0.1:8080/livez'
```

Lệnh này chỉ dùng được khi image có `sh` và `wget`; distroless image thường không có. Nếu cần, dùng debug/ephemeral container theo quyền và chính sách cluster để kiểm tra từ **Pod network namespace**, sau đó so kết quả với probe tới Pod IP. Tránh biến image production thành image có đầy đủ công cụ chỉ để chẩn đoán.

### Bước 4: Kiểm tra đường đi qua Service khi readiness lỗi

```bash
kubectl get service SVC -n NS -o yaml
kubectl get pod -n NS --show-labels
kubectl get endpointslice -n NS -l kubernetes.io/service-name=SVC -o yaml
```

Service dùng `selector` chọn các Pod tương ứng; `targetPort` phải khớp cổng ứng dụng. EndpointSlice lưu trạng thái endpoint, trong đó `conditions.ready` thể hiện endpoint có sẵn sàng để Service định tuyến thông thường hay không. Pod NotReady có thể vẫn xuất hiện trong EndpointSlice nhưng bị đánh dấu không sẵn sàng. Đừng khẳng định “mất endpoint” chỉ vì Service không chuyển traffic đến Pod.

Đối với NetworkPolicy/CNI và node-to-Pod traffic, hành vi có thể khác nhau theo môi trường. Kiểm tra bằng bằng chứng thực tế trước khi kết luận chính sách mạng chặn probe. Một kết nối thành công qua `kubectl port-forward` cũng không tự chứng minh đường kubelet → Pod IP hoạt động.

### Bước 5: Sửa nguyên nhân, rollout có kiểm soát

Ưu tiên sửa endpoint, bind port, exception lúc boot, thiếu cấu hình hoặc resource starvation trước. Nếu vấn đề đúng là ứng dụng khởi động lâu, thêm `startupProbe` với ngân sách đủ; nếu readiness báo sai trong giai đoạn warm up, sửa cách ứng dụng công bố trạng thái sẵn sàng. Điều chỉnh timeout/threshold dựa trên số đo, sau đó triển khai theo quy trình của môi trường.

Với rollout gặp lỗi và ảnh hưởng người dùng, có thể xem xét:

```bash
kubectl describe deployment DEPLOY -n NS
kubectl rollout history deployment/DEPLOY -n NS
kubectl rollout undo deployment/DEPLOY -n NS
```

Chỉ dùng `rollout undo` khi đã xác định revision cần khôi phục và đánh giá tác động; rollback giúp phục hồi phiên bản trước, không tự chữa cấu hình/hạ tầng gây lỗi ở cả hai phiên bản.

### Bước 6: Chứng minh đã phục hồi

Sau thay đổi, cần đồng thời quan sát:

- Pod chuyển sang Ready, số replica available đạt mức mong muốn và rollout hoàn tất.
- Restart count **ngừng tăng** trong một khoảng quan sát đủ dài; không chỉ thấy một lần `Running`.
- Không còn Event probe failure mới, không còn lỗi boot tương ứng trong log.
- EndpointSlice có endpoint ready và Service phục vụ request thực tế.
- Độ trễ khởi động, độ trễ health endpoint, CPU/memory và tỷ lệ lỗi ứng dụng ở ngưỡng chấp nhận được.

## 6. Ví dụ Deployment: tách startup, readiness và liveness

Giả sử `inventory-api` cần tới 90 giây để khởi tạo cache. Ứng dụng đã triển khai ba route có ngữ nghĩa rõ ràng:

- `GET /startupz` trả `200` khi khởi tạo cơ bản xong, và trả mã không thành công trước đó.
- `GET /readyz` trả `200` khi API sẵn sàng nhận request; có thể trả `503` khi tạm thời mất khả năng phục vụ.
- `GET /livez` trả `200` khi tiến trình vẫn vận hành và không mắc lỗi không thể tự hồi phục.

Manifest minh họa (image `registry.example.com/team/inventory-api:1.0.0` là **placeholder**; phải thay bằng image của ứng dụng thực sự có các route trên):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/inventory-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
spec:
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Diễn giải các quyết định:**

1. Ngân sách `startupProbe` khoảng 120 giây, lớn hơn thời gian cold start 90 giây kèm khoảng đệm. Trong khoảng đó readiness/liveness chưa can thiệp.
2. Khi startup thành công, readiness mới quyết định Pod có nhận traffic không. `successThreshold: 2` yêu cầu có hai lần thành công liên tiếp sau tình trạng không sẵn sàng, giảm dao động khi ứng dụng vừa hồi phục.
3. Liveness kiểm tra route nhẹ, không gọi mọi dependency của ứng dụng. Ba lần thất bại liên tiếp với chu kỳ 10 giây sẽ dẫn tới restart; thời điểm cụ thể phụ thuộc lịch probe và timeout.
4. Cổng probe dùng tên `http`, phải khớp `containerPort` đã đặt tên. Service `targetPort: http` cũng dùng tên đó, giảm lỗi lệch số cổng.
5. `requests` và `limits` chỉ là giá trị ví dụ; phải hiệu chỉnh bằng quan sát CPU/memory thực tế. CPU throttling hoặc OOM cũng có thể khiến probe thất bại.

Ví dụ thao tác trong namespace đã tồn tại:

```bash
kubectl apply -n demo -f inventory-api.yaml
kubectl rollout status -n demo deployment/inventory-api --timeout=180s
kubectl get pod -n demo -l app=inventory-api -w
kubectl get endpointslice -n demo -l kubernetes.io/service-name=inventory-api
```

Lưu manifest trên vào `inventory-api.yaml` và thay image, endpoint, resource, namespace theo môi trường trước khi chạy. Với image placeholder nguyên trạng, Pod sẽ không pull được và bài thử **không thể chạy thành công**.

## 7. Bốn tình huống thực tế

### Tình huống A: Ứng dụng khởi động 75 giây, nhưng liveness kill sau khoảng 30 giây

**Dấu hiệu:** `RESTARTS` tăng, log luôn dừng ở bước “loading model/cache”, Event có liveness failure rồi `Killing`. Ứng dụng chưa bao giờ kịp mở route liveness.

**Nguyên nhân:** Liveness bắt đầu quá sớm, coi quá trình boot hợp lệ như lỗi cần restart. Vòng lặp restart khiến thời gian khởi động hiệu dụng không bao giờ đủ.

**Cách xử lý:** Thêm startup probe dùng route phản ánh lúc khởi tạo xong; đặt `failureThreshold × periodSeconds` đủ cho cold start chậm nhất cộng biên độ; giữ liveness để phát hiện lỗi *sau* khi boot. Nếu startup vẫn vượt ngân sách, kiểm tra tại sao ứng dụng lâu hơn dự kiến thay vì tăng ngưỡng vô hạn.

**Kiểm chứng:** Thời gian tới startup thành công nằm trong ngân sách; readiness chuyển Ready; restart không tăng khi cold start bình thường.

### Tình huống B: Readiness 503, Pod vẫn chạy và không restart

**Dấu hiệu:** `Running 0/1`, `RESTARTS 0`, Event readiness trả `503`, Service thiếu backend ready.

**Nguyên nhân có thể:** Ứng dụng chưa warm up, hết connection pool hoặc dependency bắt buộc tạm thời không dùng được. Đây có thể là readiness hoạt động đúng, ngăn traffic đến Pod chưa phục vụ được.

**Cách xử lý:** Đọc lý do 503 trong log/metrics, khôi phục dependency hoặc sửa logic readiness. Giữ liveness độc lập với lỗi dependency có thể tự phục hồi. Nếu tất cả replica cùng NotReady vì một dependency chung, đánh giá khả năng degrade gracefully thay vì tự động restart hàng loạt.

**Kiểm chứng:** Readiness ổn định, endpoint ready quay lại, request qua Service thành công.

### Tình huống C: Timeout chập chờn dưới tải cao

**Dấu hiệu:** Event `context deadline exceeded` xuất hiện trong giờ cao điểm; một số Pod mất Ready, liveness đôi lúc kích hoạt restart. Có thể đi kèm CPU throttling, GC pause hoặc node quá tải.

**Nguyên nhân có thể:** Health endpoint tranh tài nguyên với request nặng; `timeoutSeconds: 1` quá thấp với điều kiện vận hành; hoặc chính ứng dụng rơi vào trạng thái nghẽn.

**Cách xử lý:** Đo latency của health endpoint, kiểm tra request/limit CPU, memory, GC, thread pool, tài nguyên node và dependency. Làm health handler nhẹ, chỉnh timeout/threshold dựa trên phân bố độ trễ; không dùng tăng timeout làm cách che sự cố hiệu năng.

**Kiểm chứng:** Probe không còn flapping dưới tải đại diện, request thực tế vẫn đạt latency/SLO, restart ổn định.

### Tình huống D: `CrashLoopBackOff` vì OOM chứ không phải probe

**Dấu hiệu:** `Last State: Terminated`, `Reason: OOMKilled`, restart tăng; Event probe có thể không xuất hiện.

**Nguyên nhân:** Tiến trình vượt giới hạn bộ nhớ hoặc chịu áp lực bộ nhớ dẫn tới bị kill. Tăng `initialDelaySeconds` không giải quyết nguyên nhân.

**Cách xử lý:** Kiểm tra memory limit/request, đồ thị bộ nhớ, memory leak, heap/caching và đỉnh tải. Điều chỉnh bộ nhớ hoặc code sau khi có bằng chứng, rồi theo dõi trong nhiều chu kỳ tải.

**Kiểm chứng:** Không còn `OOMKilled`, bộ nhớ ổn định và readiness/liveness duy trì tốt.

## 8. Nguyên tắc thiết kế health check để tránh sự cố tái diễn

### 8.1. Mỗi endpoint nên có hợp đồng rõ

| Endpoint | Nên kiểm tra | Nên tránh |
| --- | --- | --- |
| `/livez` | Tiến trình còn khả năng hoạt động và có thể tự phục hồi không; handler nhanh, ổn định. | Truy vấn DB/queue/HTTP bên ngoài chỉ để xác nhận chúng đang online. |
| `/readyz` | Có đủ điều kiện để phục vụ loại request được định tuyến vào Pod; khả năng tiếp nhận traffic tại thời điểm hiện tại. | Chờ mọi hệ thống phụ không thiết yếu; công việc chậm/đắt tiền mỗi lần probe. |
| `/startupz` | Khởi tạo cấu hình, listener, cache/model hoặc thành phần bắt buộc đã hoàn tất chưa. | Tiếp tục trả `200` từ quá sớm khi giai đoạn khởi tạo thiết yếu chưa kết thúc. |

Không buộc phải tạo ba đường dẫn khác nhau trong mọi ứng dụng, nhưng **ngữ nghĩa ba loại probe phải được bảo toàn**. Đôi khi `startupProbe` và `livenessProbe` dùng chung một endpoint là hợp lý nếu endpoint đó chỉ thành công khi tiến trình thực sự khởi tạo xong.

### 8.2. Chọn ngưỡng theo số liệu, không theo cảm giác

Đo ít nhất thời gian startup ở cold start, khi node chịu tải và khi có lượng cache/dữ liệu lớn; thời gian đáp ứng health endpoint trong giờ cao điểm; thời gian tự hồi phục khỏi lỗi tạm thời; tần suất restart và readiness transition. Từ đó:

- Startup: cho đủ thời gian để hoàn thành khởi tạo hợp lệ nhưng vẫn phát hiện boot bị kẹt.
- Readiness: loại Pod khỏi traffic đủ nhanh khi không thể phục vụ, đồng thời tránh chuyển trạng thái liên tục khi có dao động nhỏ.
- Liveness: chỉ restart khi có bằng chứng tiến trình khó tự phục hồi; ngưỡng đủ khoan dung với GC pause/throttling bình thường.

`initialDelaySeconds` có ích cho giai đoạn khởi tạo ngắn và ổn định. Với cold start dài hoặc khó dự đoán, `startupProbe` thể hiện chính xác hơn thời điểm chuyển từ “đang khởi tạo” sang “được phép chạy liveness/readiness”.

### 8.3. Vận hành an toàn khi thay đổi probe

Thay probe là thay hành vi tự động của kubelet và có thể ảnh hưởng tính sẵn sàng của toàn Deployment. Trước khi rollout, kiểm tra manifest và endpoint với phiên bản ứng dụng tương ứng; theo dõi `maxUnavailable`, `maxSurge` và `progressDeadlineSeconds` của Deployment theo mức chịu lỗi dịch vụ. Deployment bị vượt `progressDeadlineSeconds` sẽ báo không tiến triển, **không mặc định tự rollback**.

Không để health endpoint làm lộ thông tin nội bộ; hạn chế trả stack trace, secret hoặc thông tin dependency chi tiết ra response. Dùng log/metrics có kiểm soát để phục vụ điều tra. Nếu bật xác thực hoặc TLS đặc biệt cho endpoint, bảo đảm loại probe được chọn thực sự hỗ trợ cách truy cập đó.

## 9. Bài thực hành tự kiểm tra

**Bối cảnh:** Deployment có 3 replica. Sau bản phát hành mới, `kubectl get pods` ghi nhận hai Pod `Running 0/1` không restart và một Pod `CrashLoopBackOff` với `RESTARTS 6`. Readiness dùng `/readyz`, liveness dùng `/health`, không có startup probe. Ứng dụng mất 65–85 giây để khởi tạo sau deploy.

Hãy thực hiện theo thứ tự:

1. Dùng `describe pod` và `logs --previous` cho Pod có restart; tìm Event `Killing`, trạng thái `lastState` và log trước khi kết thúc. Không khẳng định nguyên nhân khi chưa có bằng chứng.
2. Với hai Pod `Running 0/1`, xem `readinessProbe` trả mã gì, container đã mở listener chưa và EndpointSlice đánh dấu chúng như thế nào.
3. Nếu log và Events xác nhận liveness kill khi boot chưa xong, đề xuất startup probe có ngân sách lớn hơn 85 giây kèm biên độ, đồng thời chọn endpoint thật sự phản ánh giai đoạn khởi tạo.
4. Nếu `/readyz` trả `503` vì dependency, xác định dependency có bắt buộc cho request hiện tại không; không chuyển nó vào liveness một cách máy móc.
5. Sau rollout bản sửa, chứng minh 3 Pod Ready, endpoint ready đầy đủ, restart không tăng và request thực tế thành công.

**Câu hỏi tự đánh giá:**

- Vì sao chỉ tăng `failureThreshold` của readiness không giải quyết `CrashLoopBackOff`?
- Khi nào `startupProbe` thành công nhưng Pod vẫn NotReady?
- Vì sao `curl localhost:8080` thành công mà kubelet HTTP probe vẫn `connection refused`?
- Nếu tất cả replica cùng fail readiness do database ngừng hoạt động, điều gì xảy ra với lưu lượng qua Service?
- Bằng chứng nào phân biệt liveness restart, tiến trình tự thoát và `OOMKilled`?

**Đáp án định hướng:** Readiness không restart container; startup có thể hoàn tất trong khi điều kiện phục vụ request chưa đạt; kubelet gọi Pod IP thay vì loopback; Service sẽ không có backend ready thông thường khi mọi Pod NotReady; nguyên nhân restart phải dựa vào `lastState`, Events và log của lần chạy trước.

## 10. Checklist xử lý sự cố tại hiện trường

- [ ] Xác định namespace, Deployment, Pod/container, thời điểm và phạm vi ảnh hưởng.
- [ ] Phân biệt `Running/Ready`, `CrashLoopBackOff`, Pod bị thay mới và container restart.
- [ ] Ghi lại `describe`, Events, `lastState`, `restartCount`, log hiện tại và `--previous`.
- [ ] Đối chiếu `startupProbe`, `readinessProbe`, `livenessProbe` với endpoint/cổng thực tế.
- [ ] Kiểm tra cold start, latency health endpoint, CPU/memory, OOM và dependency.
- [ ] Khi Service không có traffic, kiểm tra selector, `targetPort` và `EndpointSlice.conditions.ready`.
- [ ] Sửa nguyên nhân gốc; chọn ngân sách startup và threshold từ số liệu vận hành.
- [ ] Rollout/rollback có kiểm soát; xác nhận replica Ready, restart ổn định, endpoint ready và request thành công.

**Ghi nhớ:** Kubernetes duy trì trạng thái mong muốn bằng controller và kubelet, nhưng quyết định “sống”, “sẵn sàng” và “đã khởi động” phụ thuộc vào hợp đồng health check do ứng dụng cung cấp. Chẩn đoán đúng là kết hợp tín hiệu từ **probe + container lifecycle + log + Events + Service networking + tài nguyên**, rồi xác nhận bằng hành vi workload sau thay đổi.
