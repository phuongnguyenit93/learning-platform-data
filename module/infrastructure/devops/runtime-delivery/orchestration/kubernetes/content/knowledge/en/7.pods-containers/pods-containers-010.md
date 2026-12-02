# Thứ tự khởi động, kiểm tra sẵn sàng và kết thúc init container hoặc sidecar

## 1. Vấn đề thực tế và mục tiêu

Một Pod có thể chứa nhiều container cùng phối hợp để phục vụ một ứng dụng: container chính cung cấp HTTP, container chuẩn bị dữ liệu ban đầu, và container phụ thu thập log hoặc cung cấp proxy. Nếu không hiểu đúng thứ tự khởi động và kết thúc, ứng dụng có thể mở cổng khi chưa sẵn sàng, gặp lỗi truy cập dữ liệu chưa được tạo, hoặc mất log khi Pod được xóa.

Kubernetes giải quyết bài toán này thông qua **init container thông thường**, **native sidecar container**, các loại **probe**, cùng vòng đời Pod do **kubelet** điều phối. Các cơ chế đều phục vụ mục tiêu của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: triển khai và vận hành workload theo trạng thái mong muốn, có quan sát và khắc phục sự cố an toàn.

Sau bài học, bạn có thể:

- Giải thích thứ tự chạy của init container thông thường, native sidecar và app container trong một Pod.
- Phân biệt `startupProbe`, `readinessProbe` và `livenessProbe`; giải thích ảnh hưởng của chúng tới container, điều kiện `Ready` của Pod và Service endpoint.
- Hiểu sự khác nhau giữa sidecar khai báo trong `initContainers` với `restartPolicy: Always` và “sidecar kiểu cũ” chỉ là một container thường trong `containers`.
- Quan sát vòng đời bằng `kubectl describe`, `get`, `logs`, `events` và thử điều khiển readiness mà không xóa container.
- Giải thích cách Kubernetes kết thúc **container chính trước native sidecar**, ảnh hưởng của `terminationGracePeriodSeconds` và trường hợp Job cần hoàn thành dù sidecar chạy lâu dài.
- Thiết kế thứ tự phụ thuộc thực tế mà không dựa vào lệnh `sleep` cố định hoặc giả định container nào trong `containers` luôn khởi động trước.

**Phạm vi:** Ví dụ dành cho cluster thử nghiệm có hỗ trợ **native sidecar containers**. Tính năng sidecar kiểu native có mặt ở các phiên bản Kubernetes hiện đại; trên cluster cũ, một số phiên bản hoặc cấu hình feature gate có thể không chấp nhận `restartPolicy: Always` trong `initContainers`. Kiểm tra phiên bản cluster và quy định vận hành trước khi áp dụng.

## 2. Phân biệt các loại container trong Pod

Tất cả container của một Pod dùng chung **Pod network namespace** (thường cùng IP và cổng mạng), có thể trao đổi qua `localhost` và những volume được gắn chung. Chúng vẫn là các tiến trình/container riêng, có image, resource requests/limits, probe, log và trạng thái riêng. Không nên mặc định chúng chia sẻ filesystem hoặc process namespace nếu không cấu hình cơ chế tương ứng.

| Loại | Khai báo ở đâu? | Điều kiện tiếp tục khởi động | Vòng đời và cách sử dụng |
| --- | --- | --- | --- |
| **Init container thông thường** | `spec.initContainers[]`, **không** khai báo `restartPolicy: Always` | Phải **kết thúc thành công** trước khi kubelet khởi động init bước tiếp theo | Chuẩn bị file, kiểm tra điều kiện tiền đề có giới hạn, khởi tạo dữ liệu; không duy trì service chạy mãi |
| **Native sidecar container** | `spec.initContainers[]` với `restartPolicy: Always` trên chính container đó | Kubelet coi sidecar là đã **started** khi tiến trình được khởi chạy và, nếu có `startupProbe`, startup probe thành công | Tiếp tục chạy song song với app container; có thể có startup/readiness/liveness probe; dừng sau các app container lúc Pod kết thúc |
| **App container** | `spec.containers[]` | Chỉ được tạo sau khi giai đoạn init đạt điều kiện; **không có cam kết thứ tự** giữa các app container | Thực thi workload chính; tuân theo `spec.restartPolicy` của Pod và các probe |
| **Sidecar kiểu cũ (app container phụ)** | `spec.containers[]` cùng app chính | Không được kubelet bảo đảm chạy trước hoặc dừng sau app chính | Hữu dụng trong một số kiến trúc; có thể cản Job hoàn thành nếu chạy vô hạn |

`restartPolicy: Always` gắn **riêng trong khai báo native sidecar** là khác với `spec.restartPolicy` ở cấp Pod. Không được sao chép `restartPolicy: Always` vào từng phần tử `spec.containers[]` thông thường: API không cho cấu hình field này ở đó.

**Phân biệt sidecar theo chức năng và sidecar theo cơ chế:** Một container log agent có thể được gọi là “sidecar” về mặt kiến trúc, nhưng cách kubelet quản lý thứ tự của nó phụ thuộc vào vị trí và cấu hình trong manifest. Chỉ khi dùng cơ chế native sidecar mới có bảo đảm khởi động/kết thúc đặc biệt được trình bày ở bài này.

### 2.1. Thứ tự init không đồng nghĩa mọi dịch vụ phụ đã sẵn sàng

Xét khai báo:

```yaml
spec:
  initContainers:
    - name: prepare-config            # init thông thường
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /work/config"]
    - name: telemetry-agent            # native sidecar
      image: busybox:1.36
      restartPolicy: Always
      command: ["sh", "-c", "while true; do sleep 5; done"]
    - name: verify-input               # init thông thường
      image: busybox:1.36
      command: ["sh", "-c", "test -f /work/config"]
  containers:
    - name: application
      image: nginx:stable-alpine
```

Đoạn YAML trên chỉ mang tính **minh họa thứ tự**, thiếu volume `/work` nên **không phải manifest có thể chạy ngay**. Dòng thời gian mong muốn:

```mermaid
flowchart TD
    A["Pod được gán node; kubelet chuẩn bị Pod"] --> B["Init chuẩn bị cấu hình: chạy đến exit 0"]
    B --> C["Native sidecar: bắt đầu chạy"]
    C --> D{"Nếu khai báo startupProbe: đã thành công?"}
    D -->|Chưa| D
    D -->|Rồi hoặc không có probe| E["Init kiểm tra đầu vào: chạy đến exit 0"]
    E --> F["Khởi động các app container"]
    F --> G["Các readinessProbe và điều kiện Pod Ready"]
    G --> H["Pod có thể phục vụ traffic qua Service nếu endpoint sẵn sàng"]
    H --> I["Pod bị yêu cầu kết thúc"]
    I --> J["Dừng app container, chạy preStop và gửi tín hiệu dừng"]
    J --> K["Dừng native sidecar theo thứ tự ngược"]
    K --> L["Pod chấm dứt"]
```

Các bước như tải image, tạo sandbox và cập nhật status có thể bất đồng bộ; sơ đồ là mô hình **thứ tự logic**, không phải timeline có thời gian cố định. Khi sidecar có `startupProbe`, kubelet chờ probe đó thành công để coi sidecar đã khởi động cho mục đích chuyển sang init bước tiếp theo. **Không nhầm điều này với readiness:** sidecar có thể đã started nhưng readiness của nó vẫn chưa đạt.

## 3. Giai đoạn khởi động: init container được thực thi ra sao?

### 3.1. Init container thông thường chạy tuần tự

Kubelet thực thi init container thông thường theo thứ tự xuất hiện trong `spec.initContainers`. Mỗi init thông thường **phải kết thúc thành công (exit code 0)** để chuyển sang bước tiếp theo. Nếu init container còn chạy dài hạn hoặc bị treo chờ điều kiện không đến, app container chưa thể bắt đầu.

Ví dụ phù hợp: tạo file cấu hình hoặc sinh static content vào `emptyDir` dùng chung.

```yaml
initContainers:
  - name: prepare-content
    image: busybox:1.36
    command: ["/bin/sh", "-c"]
    args:
      - 'printf "<h1>ready</h1>\n" > /work/index.html'
    volumeMounts:
      - name: work
        mountPath: /work
```

Khi tiến trình kết thúc 0, kubelet bắt đầu init tiếp theo. File trong `emptyDir` tiếp tục tồn tại suốt vòng đời **Pod đang tồn tại**, ngay cả khi container init đã kết thúc. Nếu Pod bị xóa và được tạo mới, đây sẽ là một `emptyDir` mới; không sử dụng nó như lưu trữ bền vững.

Nếu init thất bại:

- Với Pod thường có `restartPolicy: Always` hoặc `OnFailure`, kubelet có thể chạy lại init theo chính sách retry/backoff; các lần thất bại liên tiếp có thể hiện `CrashLoopBackOff`.
- Nếu Pod có `restartPolicy: Never`, init container thất bại làm Pod bị coi là thất bại, trừ các chi tiết xử lý đặc biệt của controller.
- Thay đổi Pod sandbox, khởi động lại node hoặc các thao tác quản trị có thể khiến init phải thực hiện lại trong một số trường hợp; thiết kế init **idempotent**, không giả định tuyệt đối “chỉ chạy một lần trong mọi sự cố”.

### 3.2. Init container thông thường không có các probe của app

Init thông thường cần **hoàn thành** nên không hỗ trợ các trường `startupProbe`, `readinessProbe` và `livenessProbe` như app container. Các trường này sẽ không là cách hợp lệ để biến một init thông thường thành service sẵn sàng lâu dài.

Nếu cần đợi dịch vụ phụ tiếp nhận lưu lượng và vẫn chạy cùng ứng dụng, dùng native sidecar với startup/readiness probe hoặc kiến trúc tách thành Deployment/Service phù hợp. Không dùng init thông thường với vòng lặp vô hạn vì app container phía sau sẽ không được khởi động.

### 3.3. Native sidecar được khởi động trong luồng init nhưng tiếp tục chạy

Một native sidecar có dạng:

```yaml
initContainers:
  - name: telemetry-agent
    image: busybox:1.36
    restartPolicy: Always
    command: ["/bin/sh", "-c", "touch /work/agent-ready; sleep 3600"]
    volumeMounts:
      - name: work
        mountPath: /work
    startupProbe:
      exec:
        command: ["/bin/sh", "-c", "test -f /work/agent-ready"]
      periodSeconds: 2
      failureThreshold: 15
```

Lúc này `startupProbe` là tín hiệu phù hợp để bảo đảm agent đã làm xong phần khởi tạo tối thiểu. Sau khi startup probe thành công, kubelet có thể chuyển sang init tiếp theo hoặc các app container, **trong khi agent vẫn tiếp tục chạy**.

Không nên chỉ kiểm tra tiến trình có tồn tại rồi coi rằng agent đã kết nối xong với hệ thống quan sát: nếu cần một điều kiện nghiệp vụ thật, startup probe phải phản ánh được điều kiện đó. Ví dụ đánh dấu file sau khi agent nạp cấu hình hoặc kiểm tra chính endpoint nội bộ của agent.

Khi sidecar lỗi sau khi đã started, kubelet có thể khởi động lại nó độc lập; Pod có thể trở thành `NotReady` nếu readiness probe của sidecar không đạt. Sự cố sidecar không đồng nghĩa kubelet tự động chạy lại toàn bộ chuỗi init và app từ đầu.

## 4. Startup, readiness và liveness probes kiểm tra những gì?

Probe là các phép kiểm tra do kubelet thực hiện đối với từng container phù hợp. Chúng phục vụ **ba quyết định khác nhau**:

| Probe | Câu hỏi | Khi thất bại vượt ngưỡng | Dùng khi nào? |
| --- | --- | --- | --- |
| `startupProbe` | Container đã khởi động đủ để bắt đầu kiểm tra sức khỏe thường xuyên chưa? | Kubelet có thể kết thúc container và xử lý restart theo chính sách | Quá trình khởi động chậm, nạp cache, khởi tạo proxy/agent |
| `readinessProbe` | Container **ngay lúc này** có thể nhận công việc/traffic không? | Đánh dấu container **không Ready**, Pod có thể mất Ready và bị loại khỏi tập endpoint sẵn sàng; **không restart chỉ vì readiness thất bại** | Tránh gửi traffic vào service chưa sẵn sàng, phụ thuộc tạm thời lỗi |
| `livenessProbe` | Tiến trình còn khỏe để tiếp tục chạy không? | Kubelet có thể kết thúc và restart container theo `restartPolicy` phù hợp | Deadlock, tiến trình không còn phục hồi được nếu để chạy tiếp |

Nếu có `startupProbe`, kubelet **chưa chạy** readiness/liveness probe của container đó cho đến khi startup probe thành công. Nhờ vậy có thể cho phép một khoảng khởi động dài mà không khiến liveness probe giết container quá sớm.

Probe có thể kiểm tra **HTTP GET**, **TCP socket**, **gRPC** (nếu container và phiên bản cluster hỗ trợ) hoặc **exec command** trong container. Chọn cách kiểm tra phù hợp với điều kiện thực tế, không chỉ kiểm tra “cổng đang mở” khi ứng dụng còn chưa thể phục vụ request.

### 4.1. Ví dụ cấu hình probe cho app container

```yaml
containers:
  - name: nginx
    image: nginx:stable-alpine
    ports:
      - name: http
        containerPort: 80
    startupProbe:
      httpGet:
        path: /
        port: http
      periodSeconds: 2
      failureThreshold: 15
    readinessProbe:
      httpGet:
        path: /
        port: http
      periodSeconds: 3
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /
        port: http
      periodSeconds: 10
      failureThreshold: 3
```

Đây là probe **minh họa** vì Nginx demo phục vụ trang `/`. Với ứng dụng thật, thiết kế endpoint riêng `/readyz` và `/healthz` nếu cần. Đừng biến liveness probe thành kiểm tra mọi dependency từ xa: một database chập chờn có thể khiến toàn bộ Pod liên tục restart, làm sự cố nghiêm trọng hơn.

### 4.2. Chọn ngân sách khởi động và ngưỡng sai

Các tham số thường dùng:

- `initialDelaySeconds`: thời gian chờ trước lần probe đầu (có tương tác với `startupProbe`).
- `periodSeconds`: khoảng giữa các lần thử.
- `timeoutSeconds`: thời gian tối đa của một lần probe.
- `failureThreshold`: số lần thất bại liên tiếp trước khi coi probe thất bại.
- `successThreshold`: số lần thành công liên tiếp để trở lại Ready ở readiness probe; với liveness/startup, yêu cầu là 1.

Ví dụ `startupProbe.periodSeconds: 2` và `failureThreshold: 15` thường cho ngân sách kiểm tra khởi động **xấp xỉ 30 giây**, chưa kể chi tiết scheduling/timeout. Tuning phải dựa trên thời gian khởi động quan sát được, tải thực tế và yêu cầu SLO, không dùng cùng một con số cho mọi dịch vụ.

### 4.3. Sidecar readiness có thể ảnh hưởng Pod Ready

Nếu native sidecar có `readinessProbe`, trạng thái Ready của sidecar được tính vào readiness tổng thể của Pod. Pod có thể có **app chính Ready nhưng Pod chưa Ready** vì sidecar không sẵn sàng.

Điều này phù hợp với sidecar thiết yếu cho việc nhận traffic như proxy bắt buộc; nhưng với agent telemetry không bắt buộc cho việc đáp ứng request, cần cân nhắc có nên bắt Pod mất readiness chỉ vì pipeline logging gặp lỗi. Đó là một **quyết định thiết kế kiến trúc** chứ không chỉ lựa chọn syntax YAML.

Có thể kiểm tra:

```bash
kubectl get pod lifecycle-web -n pod-lifecycle-lab
kubectl describe pod lifecycle-web -n pod-lifecycle-lab
kubectl get pod lifecycle-web -n pod-lifecycle-lab -o yaml
```

Tập trung vào `status.conditions` (đặc biệt `Initialized`, `ContainersReady`, `Ready`), `containerStatuses` và `initContainerStatuses`. Với native sidecar, trạng thái của nó nằm trong nhóm **initContainerStatuses** vì được khai báo trong `initContainers`, dù vẫn đang chạy.

## 5. Khi Pod kết thúc: thứ tự và thời gian ân hạn

### 5.1. Init thông thường không đợi đến lúc Pod bị xóa

Init container thông thường đã kết thúc trước khi app container chạy. Vì vậy chúng **không có** phiên kết thúc đồng thời với app khi Pod bị xóa. Tất cả tài nguyên init tạo trong volume dùng chung vẫn có thể được ứng dụng sử dụng cho đến khi vòng đời Pod kết thúc.

### 5.2. Native sidecar dừng sau app container

Khi Pod bị yêu cầu kết thúc, kubelet tổ chức việc dừng app container rồi mới dừng **native sidecar**. Nếu có nhiều native sidecar, chúng được yêu cầu dừng theo **thứ tự ngược lại** so với thứ tự khai báo trong `initContainers`. Điều này giúp proxy/log agent duy trì hoạt động trong khi app chính hoàn tất xử lý và phát sinh log cuối cùng.

```mermaid
sequenceDiagram
    participant API as API server
    participant K as kubelet
    participant APP as App container
    participant S2 as Sidecar khai báo sau
    participant S1 as Sidecar khai báo trước
    API->>K: Pod có deletionTimestamp
    K->>APP: preStop (nếu có), sau đó tín hiệu dừng
    APP-->>K: Container kết thúc
    K->>S2: Yêu cầu dừng
    S2-->>K: Sidecar kết thúc
    K->>S1: Yêu cầu dừng
    S1-->>K: Sidecar kết thúc
    K-->>API: Pod kết thúc
```

Đây là **thứ tự kết thúc theo thiết kế** trong tình huống bình thường. Không có cam kết vô hạn nếu ứng dụng không chịu dừng:

- `spec.terminationGracePeriodSeconds` đặt **ngân sách thời gian** cho quá trình chấm dứt Pod, bao gồm preStop.
- Kubelet có thể chạy `preStop` cho container trước khi gửi tín hiệu dừng; hook chạy chậm ăn vào thời gian ân hạn.
- Khi hết thời gian ân hạn, container còn sống có thể bị cưỡng bức dừng, kể cả sidecar; do đó không được xem thứ tự dừng là bảo đảm chống mất dữ liệu tuyệt đối.
- Việc Pod biến mất khỏi danh sách, EndpointSlice chuyển trạng thái, và việc các node ngừng gửi traffic xảy ra bất đồng bộ. Ứng dụng cần hỗ trợ **graceful shutdown**, xử lý tín hiệu dừng và ngừng nhận request mới theo cách phù hợp.

**Không đặt `sleep 60` vào preStop như giải pháp mặc định**. Hãy biết cần drain bao lâu, xác minh rollout/Service thực tế và cấu hình thời gian dựa trên đo đạc.

### 5.3. Sidecar kiểu cũ và Job

Nếu một Job có container chính chạy ngắn hạn nhưng “sidecar” được khai báo như **app container** trong `containers[]` và chạy vòng lặp vô hạn, Pod có thể không đạt `Succeeded` vì container còn chạy.

Với **native sidecar** trong `initContainers[]` có `restartPolicy: Always`, Kubernetes quản lý vòng đời riêng và **Job có thể hoàn tất khi các app container kết thúc thành công**; native sidecar không giữ Job chạy mãi. Đây là một lý do quan trọng để chọn native sidecar cho agent phụ trợ của Job.

## 6. Thực hành hoàn chỉnh: init thường + native sidecar + Nginx

Bài thực hành sử dụng Pod chạy nginx cùng một native sidecar viết log định kỳ. Một init container thông thường tạo `index.html` trong `emptyDir`; native sidecar đánh dấu trạng thái started/ready bằng file; Nginx chỉ được khởi động sau khi giai đoạn init phù hợp hoàn tất.

**Yêu cầu:** Có `kubectl`, cluster học tập hỗ trợ native sidecar, quyền tạo Namespace/Pod/Service và truy cập registry image. Ví dụ giả định context `kind-lab-k8s`; nếu cluster lab của bạn dùng tên khác, hãy **thay toàn bộ** chỗ chứa tên context trước khi chạy. Không thực hành thao tác xóa hoặc sửa readiness này trên production.

### 6.1. Xác minh môi trường và tạo namespace riêng

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace pod-lifecycle-lab
```

Nếu namespace `pod-lifecycle-lab` đã tồn tại, kiểm tra chủ sở hữu và nội dung trước khi dùng lại. Đừng coi lỗi `AlreadyExists` là lý do ghi đè một namespace người khác đang sử dụng.

### 6.2. Lưu manifest dưới tên `pod-lifecycle-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lifecycle-web
  namespace: pod-lifecycle-lab
  labels:
    app: lifecycle-web
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 45
  volumes:
    - name: work
      emptyDir: {}
  initContainers:
    - name: prepare-content
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "creating homepage"
          printf '<h1>lifecycle lab ready</h1>\n' > /work/index.html
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
    - name: observer
      image: busybox:1.36
      restartPolicy: Always
      command: ["/bin/sh", "-c"]
      args:
        - |
          touch /work/agent-ready
          trap 'echo "observer stopping"; exit 0' TERM INT
          while true; do
            echo "observer heartbeat"
            sleep 5
          done
      volumeMounts:
        - name: work
          mountPath: /work
      startupProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /work/agent-ready"]
        periodSeconds: 2
        failureThreshold: 15
      readinessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /work/agent-ready"]
        periodSeconds: 3
        failureThreshold: 2
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      volumeMounts:
        - name: work
          mountPath: /usr/share/nginx/html
          readOnly: true
      startupProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 2
        failureThreshold: 15
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 3
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 10
        failureThreshold: 3
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: lifecycle-web
  namespace: pod-lifecycle-lab
spec:
  type: ClusterIP
  selector:
    app: lifecycle-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Cấu hình trên cố ý dùng **Pod đơn lẻ** để quan sát vòng đời rõ ràng. Với dịch vụ thực tế cần tự phục hồi và rolling update, thường đặt Pod template trong Deployment thay vì quản lý Pod trần.

**Tại sao thứ tự này có ý nghĩa?**

1. `prepare-content` viết trang mặc định và kết thúc 0.
2. `observer` khởi động, tạo `/work/agent-ready` và vượt `startupProbe`.
3. Kubelet khởi động `nginx`; Nginx phục vụ trang được init tạo.
4. `readinessProbe` của **cả nginx và observer** cùng góp phần xác định Pod có Ready không.
5. Khi Pod kết thúc, Nginx được yêu cầu dừng trước, observer dừng sau.

### 6.3. Validate và áp dụng trên cluster lab

Namespace phải tồn tại trước khi server-side dry-run manifest có Pod/Service namespaced:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f pod-lifecycle-lab.yaml
kubectl --context=kind-lab-k8s apply -f pod-lifecycle-lab.yaml
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  wait --for=condition=Ready pod/lifecycle-web --timeout=180s
```

Các lệnh sử dụng dấu `\` để xuống dòng theo cú pháp Bash; với PowerShell, viết một dòng hoặc dùng cách xuống dòng tương ứng. Nếu server-side dry-run bị từ chối vì version/feature không hỗ trợ native sidecar, **đừng tự đổi observer sang app container rồi giả định vòng đời vẫn như cũ**. Xác minh phiên bản cluster/feature gate hoặc chọn môi trường lab hỗ trợ.

Sau khi tạo, kiểm tra:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pods -o wide
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab describe pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web -o yaml
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get endpointslices \
  -l kubernetes.io/service-name=lifecycle-web
```

Kỳ vọng Pod chuyển sang `Running` và điều kiện `Ready=True`, container init `prepare-content` có trạng thái `Terminated` với exit code 0, trong khi `observer` vẫn ở trạng thái `Running`. EndpointSlice của Service có endpoint sẵn sàng khi Pod Ready; quá trình đồng bộ endpoint có thể có độ trễ ngắn.

### 6.4. Xem log riêng từng container

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c prepare-content
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c observer --tail=20
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c nginx --tail=20
```

Log của `prepare-content` cho thấy init chạy và kết thúc; observer tiếp tục in heartbeat, còn nginx ghi log HTTP nếu có request. Không suy ra thứ tự từ timestamp của các luồng log khi đồng hồ/hệ thống thu thập có độ trễ khác nhau; dùng cả status, event và timeline của kubelet để đối chiếu.

Nếu một container được khởi động lại và log phiên trước còn được lưu, dùng `kubectl logs pod/lifecycle-web -c observer --previous` để lấy phiên trước. `--previous` có thể báo không có dữ liệu nếu container chưa restart hoặc log trước đã mất.

## 7. Thử nghiệm readiness của sidecar mà không restart app

Bài này cố tình dùng file `/work/agent-ready` để mô phỏng khả năng sẵn sàng của sidecar. Khi xóa file, **tiến trình observer vẫn chạy** nhưng readiness probe không còn đạt. Đây là cách phân biệt readiness failure với liveness failure.

### 7.1. Gây lỗi readiness trong namespace lab

Trước tiên quan sát trạng thái hiện tại:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get endpointslices \
  -l kubernetes.io/service-name=lifecycle-web
```

Chỉ trong cluster lab đã xác nhận, xóa **marker test** bên trong observer:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  exec pod/lifecycle-web -c observer -- rm -f /work/agent-ready
```

Đợi ít nhất vài chu kỳ readiness rồi xem:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab describe pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get endpointslices \
  -l kubernetes.io/service-name=lifecycle-web -o yaml
```

Hiện tượng mong đợi:

- `observer` vẫn có thể **Running**; readiness probe exec trả mã khác 0 vì file không tồn tại.
- Pod có thể chuyển `Ready=False` / `ContainersReady=False` trong khi nginx vẫn đang chạy.
- EndpointSlice phản ánh endpoint **không sẵn sàng** (ví dụ điều kiện `ready: false`), vì thế đường đi Service thông thường không gửi traffic mới vào Pod đó; sự lan truyền thay đổi không tức thời.
- Không có lý do để nginx hay observer restart **chỉ vì** readiness probe thất bại; kiểm tra `restartCount` để phân biệt với sự cố khác.

### 7.2. Khôi phục điều kiện Ready

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  exec pod/lifecycle-web -c observer -- touch /work/agent-ready
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  wait --for=condition=Ready pod/lifecycle-web --timeout=90s
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web
```

Khi marker được khôi phục và readiness probe thành công theo chu kỳ, Pod có thể trở lại Ready mà không cần tạo Pod mới. Trong thực tế, marker phải đại diện một điều kiện thực, chẳng hạn sidecar proxy đã nạp cấu hình và mở luồng nhận request, chứ không đơn thuần là file do một người tạo.

**Một lỗi thiết kế phổ biến:** Dùng `livenessProbe` để kiểm tra một dependency bên ngoài có thể làm cả hệ thống liên tục restart trong lúc dependency chỉ mất kết nối tạm thời. Readiness thường phù hợp hơn cho khả năng nhận traffic; liveness nên trả lời container hiện có cần khởi động lại để tự phục hồi không.

## 8. Thực hành kết thúc và Job có native sidecar

### 8.1. Quan sát termination của Pod chạy lâu dài

Nếu dùng Pod `lifecycle-web`, có thể mở terminal A để theo dõi:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pods --watch
```

Trong terminal B, sau khi đã ghi nhận trạng thái thử nghiệm và chắc chắn đây là Pod lab:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab delete pod lifecycle-web
```

Ứng dụng nginx có `preStop` ngủ 5 giây để minh họa thời gian drain; kubelet sau đó dừng nginx và dừng observer. Nếu Pod biến mất nhanh, `kubectl logs` không còn truy cập được dữ liệu đã bị xóa; để chứng minh **thứ tự dừng thực tế**, cần quan sát sự kiện, kubelet logs hoặc hệ thống tập trung log có timestamp đáng tin cậy. `get pods --watch` một mình không chứng minh thứ tự từng container dừng.

Việc xóa Pod trần không khiến Deployment tự tạo lại vì không có controller quản lý Pod này. Service tồn tại nhưng không có endpoint sẵn sàng cho đến khi Pod được tạo lại hoặc thay đổi cấu hình.

### 8.2. Job hoàn thành dù native sidecar chạy vô hạn

Tạo tệp `native-sidecar-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: native-sidecar-job
  namespace: pod-lifecycle-lab
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      initContainers:
        - name: audit-agent
          image: busybox:1.36
          restartPolicy: Always
          command: ["/bin/sh", "-c"]
          args:
            - |
              trap 'echo "audit-agent stopping"; exit 0' TERM INT
              echo "audit-agent started"
              while true; do
                sleep 2
              done
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "report-success"
              sleep 2
              exit 0
```

Lưu ý `restartPolicy: Never` ở Pod là để công việc chính không tự chạy lại trong cùng Pod khi thất bại; nó **không** đổi cơ chế `restartPolicy: Always` của native sidecar đã khai báo riêng.

Nếu vẫn ở cluster lab và namespace đã tạo ở phần 6:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f native-sidecar-job.yaml
kubectl --context=kind-lab-k8s apply -f native-sidecar-job.yaml
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  wait --for=condition=complete job/native-sidecar-job --timeout=180s
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get jobs,pods
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  job/native-sidecar-job -c report
```

Kết quả mong đợi: Job có điều kiện `Complete` sau khi container `report` kết thúc thành công, mặc dù `audit-agent` dùng vòng lặp dài hạn. Kubernetes sẽ xử lý dừng native sidecar phù hợp khi công việc hoàn tất. Nếu ví dụ trên dùng sidecar kiểu cũ trong `containers[]`, tiến trình phụ chạy vô hạn có thể khiến Pod/Job không hoàn thành.

### 8.3. Dọn dẹp

Trong cluster lab, nếu namespace `pod-lifecycle-lab` được tạo chỉ cho bài này và không có tài nguyên cần giữ:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace pod-lifecycle-lab
kubectl --context=kind-lab-k8s delete namespace pod-lifecycle-lab
```

Việc xóa namespace sẽ xóa **tất cả** tài nguyên namespaced bên trong. Nếu namespace đã được dùng cho công việc khác, hãy xác minh rồi chỉ xóa những object của bài lab.

## 9. Xử lý sự cố theo vòng đời container

Trước khi chỉnh sửa workload, thu thập bằng chứng ở đúng namespace/context:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web -o wide
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab describe pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c prepare-content
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c observer --tail=30
```

Các lệnh ví dụ áp dụng **trước khi xóa Pod**. Nếu đã thực hiện bước 8.1, cần tạo lại Pod hoặc dùng tên workload hiện đang tồn tại thay cho `lifecycle-web`.

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và hướng xử lý |
| --- | --- | --- |
| Pod hiển thị `Init:...` quá lâu | Init thường chưa exit 0, image pull chậm hoặc sidecar chưa vượt startupProbe | `describe pod`, `logs -c prepare-content` hoặc `-c observer`; kiểm tra Events |
| Init thường `CrashLoopBackOff` | Init script trả mã lỗi, không idempotent, thiếu file/volume/quyền | Xem exit code, container logs, `--previous` nếu có; sửa init script và backoff |
| Sidecar đang Running nhưng app chưa tạo | Sidecar chưa được coi là `started` hoặc init thường phía sau chưa hoàn thành | Xem `initContainerStatuses`, startup probe và logs các init tiếp theo |
| `startupProbe` thất bại liên tục | Ứng dụng/sidecar chưa khởi động xong hoặc endpoint marker sai | Xem `describe pod`, exit code probe, đường dẫn, timeout và ngân sách khởi động |
| `livenessProbe` làm container restart liên tục | Probe quá nhạy, kiểm tra dependency hoặc ứng dụng deadlock | Đọc Events, restart count, logs; điều chỉnh ngưỡng hoặc logic health |
| Pod Running nhưng `Ready=False` | Readiness của main/sidecar không đạt; ReadinessGate tùy cấu hình | Xem conditions và từng container `ready`, kiểm tra probe và EndpointSlice |
| App Ready nhưng Service không tới backend | Service selector không khớp Pod label; endpoint chưa Ready hoặc network policy | `get svc -o yaml`, `get pods --show-labels`, `get endpointslices` |
| `kubectl logs` báo container không tồn tại | Nhầm tên container, Pod bị thay thế hoặc đã xóa | `kubectl get pod -o yaml` và tên trong `spec.initContainers` / `spec.containers` |
| Apply báo field `restartPolicy` không hợp lệ | Sai vị trí YAML hoặc cluster không hỗ trợ native sidecar | Kiểm tra nó nằm ở `initContainers[]`, version/feature của cluster, kết quả dry-run |
| Job không đạt `Complete` dù main đã xong | Sidecar kiểu cũ trong `containers[]` vẫn chạy hoặc main báo lỗi | `describe job/pod`, tìm container còn Running; thiết kế native sidecar đúng ngữ nghĩa |
| Pod bị dừng cứng trước khi log kịp gửi | Hết grace period hoặc sidecar không xử lý tín hiệu | Xem termination budget, preStop, logs/hạ tầng; chỉnh graceful shutdown |
| Container bị `OOMKilled` | Memory limit quá thấp hoặc memory tăng không kiểm soát | Xem `lastState.terminated.reason`, requests/limits và memory metrics nếu có |

### 9.1. Những câu hỏi chẩn đoán đúng thứ tự

1. **Pod đã được scheduler gán node chưa?** Nếu chưa, đọc `FailedScheduling` và resource requests/taints.
2. **Init thông thường nào chưa kết thúc 0?** Đọc `initContainerStatuses`, exit code và logs.
3. **Native sidecar đã started chưa?** Xem startup probe, trạng thái running, sự kiện timeout.
4. **App container đã được tạo/chạy chưa?** Kiểm tra image pull, mount volume, container logs.
5. **Pod chưa Ready do container nào?** Phân biệt readiness của main/sidecar, điều kiện phụ và EndpointSlice.
6. **Vì sao container restart?** Xác định liveness/startup probe, lỗi tiến trình hay OOM; readiness thất bại tự nó không restart.
7. **Lỗi xảy ra ở shutdown?** Kiểm tra preStop, SIGTERM, thời gian ân hạn, thứ tự dừng sidecar và lưu trữ log.

Đừng kết luận mọi Pod `Init:...` đều do “init container hỏng”; đó có thể là image pull, CNI, startup probe của native sidecar hoặc tài nguyên node.

## 10. Thiết kế lifecycle an toàn cho workload thực tế

### 10.1. Tách việc “chạy trước một lần” và “phải sống cùng ứng dụng”

Một init thường phù hợp cho việc hữu hạn như tạo file từ ConfigMap, chuẩn bị chứng chỉ ngắn hạn hoặc kiểm tra dữ liệu đầu vào. Native sidecar phù hợp cho việc phụ trợ **liên tục** như proxy, chuyển tiếp log, đồng bộ cấu hình hoặc đại diện truy cập hạ tầng. Nếu thành phần có vòng đời độc lập, cần scale riêng hoặc dùng chung cho nhiều ứng dụng, cân nhắc Deployment/DaemonSet và Service riêng.

**Không dựa vào `sleep 10` để bảo đảm thứ tự phụ thuộc.** Một dịch vụ có thể khởi động trong 1 giây hoặc 90 giây tùy tải. Dùng startup probe/condition có ý nghĩa, và thiết kế ứng dụng chịu được dependency tạm thời mất kết nối thay vì chỉ kiểm tra một lần lúc init.

### 10.2. Quyền hạn và tài nguyên của sidecar

Sidecar chia sẻ Pod network và có thể truy cập volume chung đã được mount, nên cần giới hạn quyền giống app container:

- Khai báo `resources.requests` và `limits` phù hợp để scheduler/QoS tính cả tài nguyên sidecar. Native sidecar sử dụng tài nguyên trong suốt vòng đời Pod; không coi nó là công việc init ngắn hạn chỉ cần đo ở lúc bắt đầu.
- Chỉ mount đúng volume cần dùng; cân nhắc `readOnly` và `securityContext` để giảm khả năng đọc/sửa dữ liệu nhạy cảm.
- Dùng ServiceAccount tối thiểu nếu cần Kubernetes API; không tự động trao token/quyền cluster-admin cho sidecar “vì chỉ là công cụ hỗ trợ”.
- Đảm bảo sidecar nhận và xử lý tín hiệu dừng, flush log hoặc đóng kết nối trong thời gian cho phép.
- Với proxy/agent thiết yếu cho phục vụ request, cấu hình readiness phản ánh chính xác tình trạng đó. Với telemetry không thiết yếu, đánh giá tác động của việc bắt Pod NotReady khi agent gặp lỗi.

### 10.3. Kết nối với Deployment, Service và trạng thái mong muốn

Trong production, một Deployment quản lý số replica Pod và rolling update theo `spec`. Mỗi Pod mới trải qua chuỗi init và probe riêng; Deployment chỉ coi replica `Available` theo điều kiện readiness và thời gian tối thiểu nếu cấu hình.

- `kubectl apply` thành công chỉ nói rằng API đã chấp nhận manifest.
- `kubectl rollout status deployment/<ten>` kiểm tra tiến trình rollout, nhưng vẫn cần xác minh alert, traffic và ứng dụng thật.
- Service thông thường gửi traffic tới endpoint được coi là sẵn sàng; các thay đổi readiness được lan truyền bất đồng bộ.
- Với autoscaling, HPA có thể thay replica, mỗi Pod mới lại phải qua init; init quá chậm hoặc probe sai ảnh hưởng hiệu suất scale.
- Với storage, init thường có thể tạo dữ liệu trong `emptyDir`, còn dữ liệu cần tồn tại vượt Pod phải chọn cơ chế lưu trữ khác (PVC/PV) phù hợp.

Quy trình tốt là **khai báo cấu hình mong muốn → quan sát từng điều kiện lifecycle → so khớp với kỳ vọng vận hành → điều chỉnh probe và phụ thuộc từ dữ liệu đo được**.

## 11. Bài tập tự kiểm tra

### Bài 1 — Đọc thứ tự khởi động

Một Pod có thứ tự:

1. `init-A` thông thường chạy 3 giây và kết thúc 0.
2. `sidecar-B` có `restartPolicy: Always`, startup probe chỉ thành công sau 20 giây.
3. `init-C` thông thường chạy 2 giây rồi kết thúc 0.
4. Hai app container `web` và `worker` nằm trong `spec.containers`.

Hãy trả lời: `init-C` có thể bắt đầu khi sidecar B vừa sinh tiến trình nhưng startup probe chưa đạt không? App container nào chắc chắn chạy trước? Sidecar B còn sống sau khi app bắt đầu không?

**Gợi ý:** Kubelet bảo đảm thứ tự trong giai đoạn init; hai app container không có cam kết thứ tự khởi động lẫn nhau.

### Bài 2 — Readiness và liveness

Pod có container `web` và native sidecar `proxy`. `web` readiness đạt, `proxy` readiness thất bại liên tiếp nhưng liveness vẫn đạt. Pod có thể mang điều kiện Ready nào? Proxy có bị restart tự động chỉ vì readiness thất bại không? Service phải xử lý endpoint thế nào?

### Bài 3 — Vòng đời Job

Vì sao một container trong `containers[]` chạy `while true` có thể khiến Job không Complete, trong khi native sidecar trong `initContainers[]` với `restartPolicy: Always` không cản việc hoàn thành? Hãy giải thích bằng điều kiện kết thúc của các app container.

### Bài 4 — Kết thúc có kiểm soát

Ứng dụng cần 15 giây để hoàn tất request đang xử lý, sidecar log cần thêm 5 giây để flush. Với `terminationGracePeriodSeconds: 10`, điều gì có thể xảy ra? Bạn cần thu thập chỉ số/log nào để chọn ngân sách termination thích hợp?

### Bài 5 — Thiết kế probe

Một dịch vụ khởi động trong 45–70 giây và thỉnh thoảng mất kết nối database trong 10 giây. Hãy đề xuất ý nghĩa của startup/readiness/liveness, ngưỡng đo thử, và giải thích vì sao dùng liveness để kiểm tra database trực tiếp là lựa chọn dễ gây restart dây chuyền.

## 12. Ghi nhớ

- **Init thông thường phải kết thúc thành công**, và được chạy tuần tự; dùng cho công việc hữu hạn, có khả năng chạy lại an toàn.
- **Native sidecar nằm trong `initContainers` với `restartPolicy: Always`**: khởi động trong giai đoạn init, tiếp tục chạy cùng app, có thể dùng startup/readiness/liveness probe.
- **Sidecar đã started khác với sidecar Ready.** Startup probe quyết định mốc chuyển tiếp khi khởi tạo; readiness quyết định khả năng phục vụ và ảnh hưởng Pod/Service.
- **Readiness failure không tự restart container; liveness/startup failure có thể dẫn đến restart.** Quan sát sự kiện và nguyên nhân trước khi chỉnh probe.
- **App container dừng trước native sidecar; các native sidecar dừng theo thứ tự ngược.** Đây là cơ chế có giới hạn bởi termination grace period.
- **Job có thể hoàn thành cùng native sidecar chạy lâu dài**; sidecar kiểu cũ ở `containers` có thể cản completion.
- Bất kỳ thay đổi nào ở Pod lifecycle phải được kiểm chứng từ trạng thái mong muốn, Pod conditions, logs, EndpointSlice và quan sát vận hành thực tế.

### Tài liệu tham khảo

- [Kubernetes — Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/)
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
- [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
