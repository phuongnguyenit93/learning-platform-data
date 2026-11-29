# Phân biệt Pod phase, condition và trạng thái từng container

Một Pod hiển thị `Running` có chắc ứng dụng sẵn sàng phục vụ? Vì sao một Pod còn tồn tại nhưng cột `STATUS` của `kubectl get pods` ghi `CrashLoopBackOff`? Nếu Deployment đã tạo đủ ba Pod, tại sao `readyReplicas` có thể chỉ bằng hai? Muốn trả lời, người vận hành phải phân biệt **trạng thái vòng đời của Pod**, **các điều kiện của Pod** và **trạng thái của từng container**.

Bài học thuộc chương **Sức khỏe và vòng đời** của module Kubernetes. Nội dung gắn với nguyên tắc **trạng thái mong muốn**: Deployment/ReplicaSet tạo và điều hòa Pod; scheduler chọn node; kubelet phối hợp container runtime chạy container rồi cập nhật các trường trạng thái qua Kubernetes API; Service và controller khác dựa trên những tín hiệu thích hợp để định tuyến traffic hoặc đánh giá tiến độ workload.

Sau bài học, bạn có thể:

- Đọc đúng năm giá trị phổ biến của `Pod.status.phase` và hiểu giới hạn của chúng.
- Phân tích `Pod.status.conditions[]`, đặc biệt `PodScheduled`, `Initialized`, `ContainersReady` và `Ready`.
- Phân biệt ba trạng thái container `waiting`, `running`, `terminated`, đồng thời sử dụng `lastState`, `ready` và `restartCount`.
- Giải thích vì sao `CrashLoopBackOff`, `ImagePullBackOff`, `Evicted` và `Terminating` không phải Pod phase.
- Hiểu cách startup, readiness, liveness probes và restart policy ảnh hưởng Pod; theo dõi thực tế bằng `kubectl`.
- Khoanh vùng sự cố trong scheduling, runtime, networking, lưu trữ, cấu hình ứng dụng và quá trình dừng Pod.

## 1. Ba lớp tín hiệu khác nhau của một Pod

Kubernetes API không có một trường duy nhất thể hiện mọi khía cạnh “khỏe mạnh”. Những trường quan trọng gồm:

| Lớp | Trường trong API | Câu hỏi trả lời | Điều không thể kết luận chỉ từ trường này |
| --- | --- | --- | --- |
| **Pod phase** | `.status.phase` | Pod đang ở giai đoạn tổng quát nào? | Ứng dụng đã Ready hoặc phục vụ request thành công chưa |
| **Pod condition** | `.status.conditions[]` | Pod đã schedule, init, sẵn sàng chưa? | Mọi dependency bên ngoài đều đang khỏe |
| **Container state** | `.status.containerStatuses[].state` | Mỗi container đang chờ, chạy hay đã kết thúc? | Trạng thái toàn bộ workload nếu không đối chiếu Pod/controller |
| **Container readiness/restart** | `ready`, `started`, `restartCount`, `lastState` | Container vượt startup/readiness chưa, lần trước kết thúc vì sao? | Nguyên nhân gốc nếu chưa có events/log/metrics |
| **Đang xóa Pod** | `metadata.deletionTimestamp`, `finalizers` | Pod đã nhận yêu cầu xóa và đang chờ cleanup? | Container hay storage đã dọn xong |
| **Workload controller** | `Deployment.status.*Replicas`, `Job.status` | Controller đã đạt mục tiêu workload chưa? | Nguyên nhân cụ thể ở từng Pod |

~~~mermaid
flowchart TD
    SPEC["PodSpec: trạng thái mong muốn"] --> CONTROL["Scheduler / kubelet / container runtime"]
    CONTROL --> PHASE["Pod.status.phase"]
    CONTROL --> COND["Pod.status.conditions"]
    CONTROL --> CST["containerStatuses: state / ready / restartCount"]
    PHASE --> K["kubectl get / describe / JSON"]
    COND --> K
    CST --> K
    COND --> SVC["EndpointSlice / Service"]
    COND --> DEP["Controller: readyReplicas / availableReplicas"]
~~~

Thông tin trong API được cập nhật bất đồng bộ. Một số trường có thể phản ánh trạng thái từ các thời điểm hơi khác nhau, đặc biệt khi Pod mới khởi tạo, đang restart hoặc đang bị xóa.

## 2. Pod phase: năm giá trị tổng quát

`Pod.status.phase` là một trường API có phạm vi ý nghĩa hẹp:

| Phase | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Pending** | Pod đã được hệ thống chấp nhận, nhưng việc tạo và chuẩn bị một hoặc nhiều container chưa hoàn tất; có thể đang chờ scheduling, volume, image hoặc sandbox | Thiếu capacity, đang pull image, PVC chưa bind |
| **Running** | Pod đã được gán cho node; các container cần thiết đã được tạo và ít nhất một container đang chạy, đang bắt đầu hoặc trong quá trình restart | Web server đang chạy hoặc container đang chờ restart |
| **Succeeded** | Tất cả container đã kết thúc thành công và không tiếp tục được restart | Một Pod của Job hoàn thành |
| **Failed** | Tất cả container đã chấm dứt và ít nhất một container thất bại; Pod không tiếp tục chạy | Job Pod thất bại, Pod bị eviction với phase terminal |
| **Unknown** | Control plane không xác định được trạng thái Pod, thường liên quan mất kết nối với node | Kubelet không thể báo status bình thường |

**Không có Pod phase chính thức tên `ContainerCreating`, `ErrImagePull`, `ImagePullBackOff`, `CrashLoopBackOff`, `Evicted` hay `Terminating`.** Chúng là các lý do chi tiết của container/Pod hoặc chuỗi hiển thị do `kubectl` tổng hợp.

### Running không đồng nghĩa Ready

Ví dụ Nginx đang chạy process, nhưng readinessProbe gọi một URL luôn trả HTTP 404:

~~~text
Pod.status.phase         Running
Container state          running
Container ready          false
Pod ContainersReady      False
Pod Ready                False
kubectl READY column     0/1
~~~

Process vẫn đang chạy trên node, nhưng Pod chưa đủ điều kiện nhận traffic theo cơ chế readiness thông thường. Cần sửa probe/ứng dụng hoặc dependency, không nhất thiết sửa scheduler hay runtime.

### Pending có thể xảy ra trước hoặc sau scheduling

Pod ở phase `Pending` có thể chưa được gán node vì thiếu CPU/memory, taint/toleration, affinity hoặc volume topology; nhưng cũng có thể đã có `spec.nodeName` và đang chờ kubelet tải image, tạo sandbox hoặc gắn volume. Đừng suy luận từ `Pending` rằng scheduler luôn là thành phần lỗi.

### Succeeded và Failed là trạng thái terminal

Pod thuộc Job với `restartPolicy: Never` kết thúc `exitCode=0` thường đạt `Succeeded`: đó là **kết quả đúng** cho batch processing. `Failed` có thể xuất hiện khi container thoát lỗi hoặc Pod bị eviction. Cần đọc thêm `status.reason`, `status.message`, `containerStatuses` và Job conditions để phân tích.

### Unknown không chứng minh ứng dụng đã chết

`Unknown` thường nói rằng control plane không lấy được thông tin đáng tin cậy từ node. Ứng dụng có thể vẫn chạy trong một khoảng thời gian dù API không cập nhật trạng thái. Kiểm tra node conditions, kubelet và đường liên lạc tới control plane.

## 3. Pod conditions: những câu hỏi chi tiết hơn phase

`.status.conditions[]` là danh sách các mục gồm `type`, `status` và có thể có `reason`, `message`, `lastTransitionTime`:

~~~yaml
# Ví dụ rút gọn Pod.status, KHÔNG phải manifest apply
status:
  phase: Running
  conditions:
    - type: PodScheduled
      status: "True"
    - type: Initialized
      status: "True"
    - type: ContainersReady
      status: "False"
      reason: ContainersNotReady
      message: "containers with unready status: [web]"
    - type: Ready
      status: "False"
      reason: ContainersNotReady
~~~

Giá trị `status` của mỗi condition là chuỗi `"True"`, `"False"` hoặc `"Unknown"`. `Unknown` của một **condition** không đồng nghĩa Pod phase `Unknown`. `lastTransitionTime` cho biết thời điểm condition đổi trạng thái; `reason` và `message` giải thích thêm khi được cung cấp.

| Condition | Khi True thường biểu thị | Điều cần nhớ |
| --- | --- | --- |
| **PodScheduled** | Scheduler đã gán Pod vào node | Không chứng minh image hoặc container đã chạy |
| **Initialized** | Các yêu cầu init container thông thường đã hoàn tất | Với Pod không có init container, có thể True từ sớm; cần xét thứ tự chuẩn bị sandbox |
| **PodReadyToStartContainers** | Sandbox/network của Pod sẵn sàng để bắt đầu các container | Có thể vắng mặt tùy phiên bản và tính năng được bật |
| **ContainersReady** | Các container thông thường của Pod đều Ready | Không tính các custom readiness gates vào kết quả này |
| **Ready** | Các container thông thường Ready **và** mọi readiness gate bổ sung đã thỏa | Tín hiệu quan trọng cho EndpointSlice/Service |
| **DisruptionTarget** | Pod là mục tiêu của một kiểu disruption nhất định | Không tự đồng nghĩa Pod đã chấm dứt |

Các condition được báo có thể khác nhau giữa phiên bản Kubernetes, feature gate và trạng thái Pod. **Không viết script giả định điều kiện có thứ tự cố định trong mảng.** Hãy lọc theo `type`.

### ContainersReady=True nhưng Ready=False có thể xảy ra

Kubernetes cho phép khai báo **custom readiness gates** để một controller có thể bổ sung điều kiện trước khi Pod được coi là sẵn sàng:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-gated
spec:
  readinessGates:
    - conditionType: "example.com/DependencyReady"
  containers:
    - name: nginx
      image: nginx:stable-alpine
      readinessProbe:
        httpGet:
          path: /
          port: 80
~~~

Khi container pass readiness nhưng `example.com/DependencyReady` chưa được controller liên quan cập nhật thành True trong `Pod.status.conditions`, kết quả có thể là:

~~~text
ContainersReady = True
Ready           = False
~~~

Khai báo gate **không tự sinh controller** để kiểm tra dependency. Cần một thành phần có quyền cập nhật `Pod.status` qua API status subresource; thêm label hoặc annotation không tự biến gate thành True.

Đọc toàn bộ condition:

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
~~~

Nếu một condition vắng mặt, đường dẫn JSONPath có thể trả trống. Khi cần đối chiếu, xem danh sách thực tế bằng `-o yaml` thay vì dự đoán vị trí như `conditions[1]`.

## 4. Trạng thái từng container: waiting, running, terminated

Container thông thường có trạng thái ở `.status.containerStatuses[]`. Một container có **một trong ba** biến thể của `state`:

| Container state | Trường liên quan | Ý nghĩa | Tình huống điển hình |
| --- | --- | --- | --- |
| **waiting** | `reason`, `message` | Chưa chạy hoặc đang chờ được chạy/restart | `ContainerCreating`, `ImagePullBackOff`, `CrashLoopBackOff` |
| **running** | `startedAt` | Process container đang chạy | Web server còn chạy nhưng chưa chắc Ready |
| **terminated** | `exitCode`, `reason`, `signal`, `startedAt`, `finishedAt`, `message` | Lần chạy container đã kết thúc | `Completed`, `Error`, `OOMKilled` |

Ví dụ một container đang chờ restart:

~~~yaml
# Trích Pod.status minh họa
status:
  phase: Running
  containerStatuses:
    - name: api
      ready: false
      restartCount: 3
      state:
        waiting:
          reason: CrashLoopBackOff
          message: "back-off restarting failed container"
      lastState:
        terminated:
          exitCode: 1
          reason: Error
          startedAt: "2026-01-15T09:01:00Z"
          finishedAt: "2026-01-15T09:01:01Z"
~~~

### state, lastState và restartCount khác nhau

- `state`: container hiện đang đợi, đang chạy hoặc đã kết thúc.
- `lastState`: trạng thái của **lần chạy trước đó**, khi còn được runtime/kubelet ghi nhận; thường hữu ích sau restart.
- `restartCount`: số lần restart container được kubelet/runtime báo; có thể không phản ánh toàn bộ lịch sử dài khi runtime mất trạng thái hoặc dữ liệu reset.
- `ready`: điều kiện sẵn sàng của **container**.
- `started`: cho biết container đã được coi là started theo logic kubelet, đặc biệt có liên quan `startupProbe`.

`started=true, ready=false` thường có nghĩa container đã vượt giai đoạn startup nhưng chưa thỏa readiness. `ready=true` của một container cũng không chứng minh `Pod Ready=True` khi Pod còn container khác hoặc có custom readiness gates chưa đạt.

### status của init container và ephemeral container

Pod còn có thể chứa:

- `.status.initContainerStatuses[]` cho init containers; một số init container cấu hình restartable sidecar nằm trong nhóm này.
- `.status.ephemeralContainerStatuses[]` cho ephemeral containers được thêm bằng cơ chế debug khi phiên bản hỗ trợ.

Các mảng này có thể không tồn tại nếu Pod không có container tương ứng. Nếu app container chưa được khởi chạy, hãy xem init container và Pod sandbox trước khi điều tra app readiness.

### Exit code không tự đủ để kết luận nguyên nhân

~~~text
exitCode 0    -> process kết thúc thành công theo quy ước
exitCode 1    -> lỗi chung, cần đọc log và reason
exitCode 137  -> thường liên quan SIGKILL (128 + 9)
exitCode 143  -> thường liên quan SIGTERM (128 + 15)
reason OOMKilled -> tín hiệu rõ ràng hơn về OOM kill
~~~

Không coi mọi `exitCode=137` là lỗi out-of-memory hoặc mọi `143` là lỗi ứng dụng. Process có thể bị signal khi shutdown, preStop, liveness restart hay node gặp vấn đề. Đối chiếu `state/lastState.terminated.reason`, Events, log và memory metrics.

## 5. Cột STATUS của kubectl không phải Pod phase

`kubectl get pods` là cách hiển thị tổng hợp cho người đọc. Cột `STATUS` có thể ưu tiên reason của container hoặc trạng thái xóa Pod thay vì in nguyên văn `.status.phase`.

| Chuỗi thấy ở `kubectl STATUS` | Nguồn phổ biến | Cách diễn giải |
| --- | --- | --- |
| `ContainerCreating` | `state.waiting.reason` | Runtime/kubelet đang chuẩn bị sandbox, network, image hoặc volume |
| `ErrImagePull` | `state.waiting.reason` | Kéo image thất bại; tìm thông báo registry/auth/network |
| `ImagePullBackOff` | `state.waiting.reason` | Pull đã thất bại và kubelet đang chờ retry |
| `CrashLoopBackOff` | `state.waiting.reason` | Container thoát rồi được restart nhiều lần, kubelet áp dụng backoff |
| `CreateContainerConfigError` | `state.waiting.reason` | Cấu hình khởi tạo container lỗi, ví dụ tham chiếu Secret/ConfigMap |
| `RunContainerError` | `state.waiting.reason` | Runtime không khởi động được container |
| `Completed` | `state.terminated.reason` | Container đã kết thúc thành công, thường bình thường trong Job |
| `OOMKilled` | `state.terminated.reason` hoặc `lastState` | Process/container bị kill vì OOM; cần đối chiếu memory |
| `Evicted` | `Pod.status.reason` | Kubelet đã evict Pod theo điều kiện tài nguyên/hoàn cảnh node |
| `Terminating` | `metadata.deletionTimestamp` và cách hiển thị của client | Yêu cầu xóa đã có nhưng cleanup chưa hoàn tất |
| `Unknown` | Pod phase hoặc trạng thái không xác định khác | Kiểm tra node/kubelet/control plane |

**CrashLoopBackOff không phải Pod phase.** Pod có thể `status.phase=Running`, `container state.waiting.reason=CrashLoopBackOff` và `lastState.terminated.exitCode=1`. Những trường này cùng đúng vì chúng mô tả những cấp độ khác nhau.

### Phân biệt ImagePullBackOff và CrashLoopBackOff

~~~mermaid
flowchart TD
    P["Kubelet cần chạy container"] --> I{"Image có thể dùng?"}
    I -->|"Không"| IP["ErrImagePull / ImagePullBackOff"]
    I -->|"Có"| RUN["Container được tạo và process chạy"]
    RUN --> EXIT{"Process tiếp tục chạy?"}
    EXIT -->|"Thoát và cần restart"| CL["Backoff / CrashLoopBackOff"]
    EXIT -->|"Có"| RD{"Readiness đạt?"}
    RD -->|"Có"| OK["Container Ready"]
    RD -->|"Không"| NR["Running, ready=false"]
~~~

`ImagePullBackOff` xảy ra trước khi chạy process của image chưa tải được; `CrashLoopBackOff` xảy ra sau khi container đã có cơ hội chạy nhưng liên tục thoát/restart. Cách điều tra vì thế khác nhau: registry và image trong trường hợp đầu; entrypoint, logs, config, dependency, probes hoặc OOM trong trường hợp sau.

## 6. Startup, readiness và liveness probes

Kubelet dùng probes để đánh giá container theo các câu hỏi khác nhau:

| Probe | Câu hỏi | Tác động khi thất bại liên tiếp |
| --- | --- | --- |
| **readinessProbe** | Container có nhận traffic **ngay lúc này** được không? | `ready=false`; Pod có thể `Ready=False`; endpoint thường không được coi là sẵn sàng |
| **livenessProbe** | Có cần restart container để phục hồi? | Kubelet có thể restart container khi vượt failure threshold |
| **startupProbe** | Ứng dụng đã hoàn tất startup chưa? | Có thể restart khi startup thất bại quá ngưỡng; readiness/liveness được trì hoãn đến khi startup probe thành công |

Các cách probe thường dùng gồm HTTP GET, TCP socket, lệnh `exec` và gRPC probe khi phiên bản hỗ trợ. Các tham số `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `successThreshold`, `failureThreshold` cần lựa chọn theo ứng dụng.

Ví dụ manifest Pod dùng cả ba probe:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-probes
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
      ports:
        - containerPort: 80
      startupProbe:
        httpGet:
          path: /
          port: 80
        periodSeconds: 5
        failureThreshold: 12
      readinessProbe:
        httpGet:
          path: /
          port: 80
        periodSeconds: 5
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /
          port: 80
        periodSeconds: 10
        failureThreshold: 3
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
~~~

`startupProbe` với chu kỳ 5 giây và ngưỡng thất bại 12 tạo khoảng kiểm tra startup xấp xỉ 60 giây theo cấu hình, nhưng thời gian thực còn phụ thuộc quá trình khởi tạo container và thời gian thực thi probe. Khi startup chưa thành công, readiness/liveness không chạy bình thường. Sau đó, **readiness thất bại không tự restart** container; **liveness thất bại** có thể kích hoạt restart.

Đừng đưa những dependency bên ngoài dễ lỗi tạm thời vào liveness một cách thiếu cân nhắc: một hệ thống database chập chờn có thể khiến toàn bộ ứng dụng bị restart hàng loạt. Readiness nên phản ánh khả năng phục vụ request; liveness nên phản ánh tình trạng có thể cần restart để hồi phục.

## 7. restartPolicy: container restart hay controller tạo Pod mới?

`restartPolicy` thông thường được khai báo ở **cấp Pod**:

| restartPolicy | Khi container exit 0 | Khi exit khác 0 | Workload thường gặp |
| --- | --- | --- | --- |
| **Always** | Restart | Restart | Deployment/ReplicaSet, ứng dụng lâu dài |
| **OnFailure** | Không restart vì exit thành công | Restart khi thất bại | Một số Job |
| **Never** | Không restart | Không restart | Job tạo Pod mới khi cần retry |

Pod mặc định dùng `Always`; Job Pod cần `OnFailure` hoặc `Never`. Một số phiên bản/tính năng hỗ trợ cơ chế container restart riêng cho init sidecar hoặc chính sách ở cấp container; khi sử dụng những tính năng đó cần kiểm tra schema/feature gate thực tế.

**Restart container**: kubelet khởi chạy lại container **trong cùng Pod UID**, `restartCount` tăng và `lastState` có thể ghi lần chạy trước.  
**Thay Pod**: controller như ReplicaSet tạo **Pod mới với UID khác** khi Pod cũ bị xóa hoặc không còn phù hợp với desired state. Pod mới không tự mang theo `restartCount` của Pod cũ.

`CrashLoopBackOff` là cơ chế backoff khi process bị restart lặp lại, thường theo nhịp lùi tăng dần. Thời gian cụ thể có thể thay đổi theo phiên bản/config kubelet; đừng dựa vào một số giây cố định cho mọi cluster.

### Init container và thứ tự khởi động

Init container thông thường được thực thi trước app container. Nếu init thất bại, cần kiểm tra `initContainerStatuses`; app chưa hẳn đã bắt đầu. Một số cluster hỗ trợ **restartable sidecar container** được khai báo trong `initContainers` với `restartPolicy: Always`, vì vậy không thể giả định mọi init container đều chỉ chạy một lần rồi thoát.

## 8. Vòng đời Pod và xóa Pod an toàn

~~~mermaid
flowchart TD
    CREATE["Tạo Pod qua API"] --> SCHED{"Scheduler chọn node?"}
    SCHED -->|"Chưa"| PEND["Pending / PodScheduled=False"]
    SCHED -->|"Đã chọn"| K["Kubelet tạo sandbox, chuẩn bị volume và image"]
    K --> INIT["Init containers nếu có"]
    INIT --> APP["App containers chạy"]
    APP --> RD{"Readiness đạt?"}
    RD -->|"Có"| READY["Running và Ready=True"]
    RD -->|"Không"| UNREADY["Running nhưng Ready=False"]
    APP --> EXIT{"Container kết thúc?"}
    EXIT -->|"Có restart"| RETRY["Restart / backoff trong cùng Pod"]
    RETRY --> APP
    EXIT -->|"Không restart"| TERMINAL["Succeeded hoặc Failed"]
    READY --> DELETE["Pod được yêu cầu xóa"]
    UNREADY --> DELETE
    DELETE --> GRACE["deletionTimestamp + graceful termination"]
    GRACE --> GONE["Pod bị xóa khỏi API khi cleanup xong"]
~~~

Sơ đồ thể hiện luồng phổ biến; Pod có thể bị xóa trước scheduling, bị eviction hoặc mất liên lạc với node nên không phải luôn đi qua mọi bước. Các tín hiệu terminal và deletion còn phụ thuộc phiên bản và điều kiện hạ tầng.

### Terminating không phải phase

Khi gọi:

~~~bash
kubectl -n <NAMESPACE> delete pod <POD_NAME>
~~~

API thường ghi `metadata.deletionTimestamp`. Trong khi chờ dừng container/cleanup, `kubectl` có thể hiển thị `Terminating`. Kubelet cố gắng graceful termination theo `terminationGracePeriodSeconds` (mặc định thường 30 giây đối với Pod thông thường), `preStop` hook và tín hiệu dừng ứng dụng.

Khi Pod đang kết thúc, EndpointSlice có các condition như `ready`, `serving`, `terminating` ở phiên bản hỗ trợ để phản ánh việc dừng traffic theo cơ chế tương ứng. Lệnh DELETE được chấp nhận **không chứng minh Pod đã ngừng nhận mọi kết nối hoặc volume đã detach ngay**.

Lệnh ép xóa `--force --grace-period=0` có thể bỏ qua quá trình chờ thông thường và gây rủi ro với tác vụ stateful hoặc volume. Chỉ sử dụng theo runbook sau khi đánh giá hậu quả.

### Bảng phân biệt hành động

| Sự kiện | Pod UID | Container restartCount | Quan sát cần thiết |
| --- | --- | --- | --- |
| Process crash, kubelet restart container | Giữ nguyên | Có thể tăng | `lastState`, log `--previous` |
| Readiness probe thất bại, process còn chạy | Giữ nguyên | Có thể không đổi | Probe, `Ready=False`, EndpointSlice |
| Xóa Pod do ReplicaSet quản lý | Pod mới có UID mới | Bộ đếm của container mới tách biệt | OwnerReferences, Pod mới |
| Rolling update đổi Deployment template | Pod mới có UID mới | Không tự mang lịch sử Pod cũ | ReplicaSet cũ/mới, rollout status |
| Job Pod hoàn thành | UID giữ đến khi bị dọn | Có thể bằng 0 | `Succeeded`, Job `Complete` |

## 9. Đọc đúng trường bằng kubectl

### 9.1. Context, namespace, node và Events

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pods -o wide
kubectl get nodes
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Trong `kubectl get pods`:

- `READY` dạng `0/1` hoặc `1/2` là số **container thông thường** Ready trên tổng số container thông thường. Nó không phản ánh custom readiness gates như Pod `Ready` condition.
- `STATUS` là chuỗi tổng hợp, **có thể khác `.status.phase`**.
- `RESTARTS` cho biết restart count tổng hợp; để tìm nguyên nhân cần đọc status từng container.
- `NODE` (trong `-o wide`) giúp phân biệt chưa schedule với đã schedule nhưng runtime hoặc volume chưa đáp ứng.

### 9.2. Đọc Pod phase thật

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.phase}{"\n"}'

kubectl -n <NAMESPACE> get pods --field-selector=status.phase=Pending -o wide

kubectl -n <NAMESPACE> get pods \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName'
~~~

Lưu ý `--field-selector=status.phase=CrashLoopBackOff` không hợp lệ về mặt giá trị phase: `CrashLoopBackOff` không phải Pod phase. Để điều tra container reason, lấy `containerStatuses` từ JSON/YAML.

### 9.3. Đọc conditions theo type

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{"  "}{.reason}{"\n"}{end}'

kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
~~~

### 9.4. Đọc container statuses

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[*].ready,WAITING_REASON:.status.containerStatuses[*].state.waiting.reason,RESTARTS:.status.containerStatuses[*].restartCount'

kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.ready}{"\t"}{.restartCount}{"\t"}{.state.waiting.reason}{"\n"}{end}'
~~~

Với Pod nhiều container, cột dùng `[*]` có thể gộp nhiều giá trị; khi cần giải thích chính xác phải giữ tên container tương ứng. Xem đầy đủ `-o yaml` để đọc `state`, `lastState`, `initContainerStatuses` và `ephemeralContainerStatuses`.

### 9.5. Logs hiện tại và lần chạy trước

~~~bash
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME>
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous
~~~

`--previous` chỉ hữu ích khi có container instance trước đó và runtime còn dữ liệu log. Nếu Pod bị `ImagePullBackOff` trước khi container được tạo, log ứng dụng có thể chưa tồn tại; Events và kubelet/runtime logs có ích hơn.

Các mẫu lệnh nhiều dòng dùng ký tự nối dòng của Bash/Unix. Với Windows PowerShell, nhập một dòng hoặc dùng cú pháp nối dòng phù hợp; cú pháp escape khi truyền JSONPath chứa dấu nháy kép cũng có thể khác.

## 10. Bài thực hành: Running–Ready, Running–Unready, CrashLoop và Succeeded

Lab tạo bốn trường hợp với cùng cluster để so sánh trực tiếp ba lớp trạng thái. Yêu cầu: cluster thử nghiệm có `kubectl`, quyền tạo namespace/Deployment/Pod/Service/Job và node có thể pull Nginx/BusyBox hoặc mirror tương ứng.

### 10.1. Tạo namespace và manifest

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace health-lab
~~~

Lưu manifest sau thành `pod-health-lab.yaml` trên máy quản trị:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-ready
  namespace: health-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-ready
  template:
    metadata:
      labels:
        app: web-ready
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-ready
  namespace: health-lab
spec:
  selector:
    app: web-ready
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: web-unready
  namespace: health-lab
  labels:
    app: web-unready
spec:
  restartPolicy: Always
  containers:
    - name: nginx
      image: nginx:stable-alpine
      readinessProbe:
        httpGet:
          path: /deliberately-missing
          port: 80
        periodSeconds: 5
        failureThreshold: 2
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: crash-loop-demo
  namespace: health-lab
  labels:
    app: crash-loop-demo
spec:
  restartPolicy: Always
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'Intentional error'; exit 23"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
---
apiVersion: batch/v1
kind: Job
metadata:
  name: finish-once
  namespace: health-lab
spec:
  backoffLimit: 0
  template:
    metadata:
      labels:
        app: finish-once
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["sh", "-c", "echo 'job completed'; exit 0"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
~~~

Lệnh triển khai và chờ workload ổn định:

~~~bash
kubectl apply -f pod-health-lab.yaml
kubectl -n health-lab rollout status deployment/web-ready --timeout=180s
kubectl -n health-lab wait --for=condition=complete job/finish-once --timeout=180s
kubectl -n health-lab get pods -o wide
~~~

Timeout có thể do cluster thiếu capacity, registry không pull được hoặc lỗi hạ tầng, không nhất thiết do kịch bản lab. `web-unready` và `crash-loop-demo` được **cố ý** tạo lỗi readiness/restart; không chờ chúng thành Ready.

### 10.2. Trường hợp A — Pod Running và Ready

~~~bash
kubectl -n health-lab get pods -l app=web-ready
kubectl -n health-lab get deployment web-ready
kubectl -n health-lab get endpointslices -l kubernetes.io/service-name=web-ready
~~~

Kỳ vọng: Pod thuộc Deployment có phase Running, `ContainersReady=True`, `Ready=True` sau khi Nginx chạy và readinessProbe `/` thành công. Deployment có `readyReplicas=1` khi controller quan sát được. EndpointSlice của Service sẽ phản ánh endpoint sẵn sàng theo logic thông thường.

### 10.3. Trường hợp B — Pod Running nhưng Ready=False

~~~bash
kubectl -n health-lab get pod web-unready -o wide
kubectl -n health-lab describe pod web-unready
kubectl -n health-lab get pod web-unready \
  -o jsonpath='{.status.phase}{"\n"}{range .status.conditions[*]}{.type}{"="}{.status}{"\n"}{end}'
~~~

Khi Nginx chạy bình thường, probe gọi `/deliberately-missing` thường nhận HTTP 404:

~~~text
Pod phase           Running
Container state     running
Container ready     false
ContainersReady     False
Ready               False
kubectl READY       0/1
~~~

Container vẫn chạy vì bài này không cấu hình liveness probe thất bại. Kết quả chứng minh **readiness thất bại không tự restart container**.

### 10.4. Trường hợp C — CrashLoopBackOff và lastState

~~~bash
kubectl -n health-lab get pod crash-loop-demo -o wide
kubectl -n health-lab describe pod crash-loop-demo
kubectl -n health-lab get pod crash-loop-demo -o yaml
kubectl -n health-lab logs crash-loop-demo -c worker --previous
~~~

Process cố ý thoát `exitCode=23`, trong khi `restartPolicy=Always` yêu cầu kubelet restart. Sau một số lần thử, bạn thường thấy `state.waiting.reason=CrashLoopBackOff`, `lastState.terminated.exitCode=23`, `restartCount` tăng dần và Pod `Ready=False`. Đúng thời điểm process vừa khởi chạy, `state` có thể tạm là `running`; không nhất thiết thấy backoff ngay sau lần thoát đầu tiên.

### 10.5. Trường hợp D — Job hoàn tất

~~~bash
kubectl -n health-lab get job finish-once
kubectl -n health-lab get pods -l app=finish-once
kubectl -n health-lab logs job/finish-once
kubectl -n health-lab get pod -l app=finish-once \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,EXIT:.status.containerStatuses[*].state.terminated.exitCode'
~~~

Kỳ vọng Pod của Job có phase `Succeeded`, container `terminated.exitCode=0` và Job đạt condition `Complete`. Đây là **thành công của batch workload**, không phải ứng dụng phải luôn Ready để phục vụ traffic.

### 10.6. So sánh bốn trạng thái

~~~bash
kubectl -n health-lab get pods \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[*].ready,WAITING:.status.containerStatuses[*].state.waiting.reason,RESTARTS:.status.containerStatuses[*].restartCount'
~~~

| Trường hợp | Phase dự kiến | Container/condition nổi bật | Ý nghĩa |
| --- | --- | --- | --- |
| Pod của `web-ready` | Running | ready=true, Pod Ready=True | Web server sẵn sàng |
| `web-unready` | Running | state=running, ready=false | Probe không đạt dù process còn sống |
| `crash-loop-demo` | Thường Running | waiting=CrashLoopBackOff, restart tăng | Process thoát rồi được restart |
| Pod của Job `finish-once` | Succeeded | state=terminated, exitCode=0 | Batch Job hoàn thành |

Đây là **kết quả mong đợi khi image, scheduler, runtime và network ổn định**. Nếu thấy phase khác hoặc lỗi image, hãy đọc Pod Events thay vì cố ép kết quả theo bảng.

### 10.7. Dọn namespace lab

~~~bash
kubectl delete namespace health-lab
~~~

Chỉ chạy khi xác nhận namespace này dùng riêng cho lab và không chứa dữ liệu cần giữ. Lệnh xóa toàn bộ tài nguyên namespaced bên trong.

## 11. Từ Pod readiness đến Service và Deployment

### 11.1. Service sử dụng readiness như thế nào?

Service có selector tìm Pod theo labels; EndpointSlice controller kết hợp thông tin các Pod phù hợp cùng trạng thái endpoint/readiness. Trong trường hợp thông thường, Pod chưa Ready không được coi là endpoint ready để nhận traffic mới. Tuy vậy, `publishNotReadyAddresses`, terminating endpoints, cấu hình dataplane và thời gian đồng bộ có thể làm hành vi khác đi; kiểm tra EndpointSlice và đường mạng thực tế khi điều tra.

**Label trùng selector không có nghĩa Pod đã Ready**, và `Ready=True` cũng chỉ phản ánh những probe/gate đã thiết kế chứ không bảo đảm mọi request ứng dụng sẽ thành công.

### 11.2. Controller có thể đã tạo đủ Pod nhưng vẫn thiếu Ready

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,REPLICAS:.status.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
~~~

| Trường Deployment | Ý nghĩa |
| --- | --- |
| `spec.replicas` | Số replica mong muốn |
| `status.replicas` | Replica được Deployment báo cáo theo trạng thái quan sát |
| `status.updatedReplicas` | Replica thuộc Pod template hiện tại |
| `status.readyReplicas` | Replica có Pod Ready |
| `status.availableReplicas` | Replica đủ điều kiện Available, có xét `minReadySeconds` nếu cấu hình |

Ví dụ `replicas=3`, `readyReplicas=2`, `availableReplicas=2` có thể tồn tại dù cả ba Pod đã ở phase Running. Một Pod còn lại có readiness probe thất bại hoặc custom readiness gate chưa đạt. Cần xem thêm Deployment `status.conditions`, `observedGeneration` và `kubectl rollout status` để biết controller đã quan sát spec mới và rollout đã tiến triển tới đâu.

### 11.3. PDB, HPA và Pod Ready

PodDisruptionBudget thường dùng trạng thái khỏe/sẵn sàng của Pod theo semantics tương ứng để xác định số voluntary eviction được phép. Nó không chặn mọi xóa Pod hoặc sự cố node. HPA sử dụng metrics và các quy tắc scale riêng, trong một số tình huống cần xét readiness/metric availability khi mới khởi động; **không thể suy thuật toán HPA chỉ từ Pod phase**.

## 12. Chẩn đoán theo đúng lớp và đúng nguyên nhân

Khi có báo động Pod unhealthy, nên đi theo chuỗi:

1. **Context/namespace:** xác nhận đúng cluster, namespace và Pod UID đang điều tra.
2. **Phase/deletion:** đọc `status.phase` và `metadata.deletionTimestamp`, tránh nhầm Terminating với phase.
3. **Conditions:** đọc `PodScheduled`, `Initialized`, `ContainersReady`, `Ready` cùng reason/message.
4. **Container statuses:** xem `state`, `lastState`, `ready`, `restartCount`, và `initContainerStatuses` nếu app chưa chạy.
5. **Events/log/metrics:** phân biệt scheduling, registry, CNI/CSI, probes, application, memory và node.
6. **Owner/controller:** kiểm tra Deployment/ReplicaSet/StatefulSet/DaemonSet/Job để hiểu desired state và rollout.
7. **Sửa đúng lớp:** cấu hình/capacity của scheduler, image/registry, readiness, application code, memory limit, node hoặc deletion/CSI tùy bằng chứng.

| Triệu chứng | Tín hiệu cần xem | Hướng điều tra |
| --- | --- | --- |
| Pending + PodScheduled=False | Unschedulable reason, node/taint/requests/PVC | Scheduling và capacity |
| Pending + PodScheduled=True | Node name, waiting reason, events | Runtime, image, CNI/CSI, volume |
| Running + Ready=False | Readiness probe, container ready, readiness gates | App, port, URL, dependency |
| ImagePullBackOff | waiting.reason/message, Events | Registry, auth, network node, image reference |
| CrashLoopBackOff | lastState.terminated, restartCount, logs --previous | Entrypoint, config, probes, OOM, app |
| OOMKilled | terminated reason, memory limit/metrics, node pressure | Memory và nguyên nhân kill |
| Succeeded | Job owner, exitCode=0, Job condition Complete | Bình thường với batch |
| Unknown / node NotReady | Node conditions, kubelet, đường liên lạc | Hạ tầng node/control plane |
| Terminating lâu | deletionTimestamp, finalizers, grace period, volume | Cleanup, kubelet, CSI, finalizer |
| Deployment đủ Pod nhưng thiếu Ready | readyReplicas, Pod conditions/probes | Từng Pod chưa sẵn sàng |

### Hai tình huống dễ nhầm

**Đủ ba Pod nhưng chỉ hai Ready:** ReplicaSet controller có thể đã hoàn thành nhiệm vụ duy trì số Pod; tăng replica chưa chắc sửa readiness probe hoặc dependency. Phải tìm Pod `Ready=False` và đọc condition, container status, Events.

**Pod mới có restartCount=0 nên tưởng lỗi đã biến mất:** ReplicaSet vừa tạo Pod có UID mới; bộ đếm restart của container mới bắt đầu riêng. Lịch sử lỗi ở Pod cũ có thể đã mất khỏi API, vì vậy cần logs tập trung, metrics và audit/Events nếu muốn điều tra dài hạn.

## 13. Nguyên tắc vận hành an toàn

- Thiết kế **readiness** để phản ánh khả năng nhận request; **liveness** cho tình huống restart thực sự giúp phục hồi; **startup** cho ứng dụng khởi động chậm.
- Không cấu hình liveness quá nhạy với dependency bên ngoài: một outage tạm thời có thể gây restart đồng loạt.
- Không chỉ dùng cột `STATUS` để kết luận; đối chiếu phase, conditions, containerStatuses, Events và metrics.
- Với workload do controller quản lý, sửa **Pod template và rollout policy** từ owner cấp trên; xóa Pod lẻ có thể chỉ làm controller tạo lại Pod cùng lỗi.
- Giữ log tập trung và metrics phù hợp để điều tra khi Pod cũ đã bị thay thế/xóa.
- Tránh `--force --grace-period=0` để giải quyết Terminating trên workload dùng volume khi chưa đánh giá cleanup và nguy cơ mất dữ liệu.
- Thực hiện chẩn đoán với quyền RBAC tối thiểu; quyền đọc Pod/events/logs khác quyền sửa/xóa toàn cluster.
- Sau sửa lỗi, xác nhận controller hội tụ: Deployment rollout/Available, Job Complete, Service endpoints và tín hiệu ứng dụng.

## 14. Tự kiểm tra

**1. Pod phase Running nhưng `kubectl` hiển thị CrashLoopBackOff có mâu thuẫn không?**  
Không. Running là phase tổng quát của Pod; CrashLoopBackOff là reason ở lớp container waiting, được client ưu tiên hiển thị.

**2. Có thể có ContainersReady=True nhưng Ready=False không?**  
Có, nếu custom readiness gate chưa thỏa.

**3. Readiness probe thất bại có restart container?**  
Không trực tiếp. Liveness/startup probe mới có thể kích hoạt restart theo ngưỡng.

**4. Pod Pending có chắc chưa được gán node?**  
Không. Pod có thể đã được gán node nhưng đang chờ image, sandbox, networking hoặc volume.

**5. Exit code 137 có luôn có nghĩa OOMKilled?**  
Không. Cần reason, Events, memory metrics và thông tin tín hiệu kết thúc.

**6. Job Pod Succeeded nhưng Ready=False có phải lỗi?**  
Không nhất thiết; batch Job thành công theo exit code/Job Complete, không cần phục vụ traffic liên tục.

**7. Field selector `status.phase=CrashLoopBackOff` có đúng không?**  
Không. CrashLoopBackOff không phải phase; đọc containerStatuses hoặc dùng công cụ xử lý JSON.

**8. Vì sao Pod vẫn Terminating sau DELETE?**  
Graceful termination, finalizers hoặc cleanup chưa xong. Terminating là cách hiển thị theo deletionTimestamp.

**9. RestartCount tăng có nghĩa controller đã tạo Pod mới?**  
Không. Kubelet có thể restart container trong cùng Pod UID.

**10. Deployment có 3 replicas nhưng 2 readyReplicas thì xem gì?**  
Tìm Pod Ready=False, đọc probes, conditions, container statuses, events/logs và rollout.

## 15. Bảng ghi nhớ và tài liệu tham khảo

| Câu hỏi | Trường/lệnh |
| --- | --- |
| Phase hiện tại? | `.status.phase` |
| Pod đã schedule? | `PodScheduled` condition và `spec.nodeName` |
| Pod đã sẵn sàng? | `Ready` condition |
| Các container sẵn sàng? | `.status.containerStatuses[].ready`, `ContainersReady` |
| Mỗi container đang chờ/chạy/kết thúc? | `.status.containerStatuses[].state` |
| Vì sao lần chạy trước kết thúc? | `.status.containerStatuses[].lastState.terminated` |
| Container restart bao nhiêu lần? | `.status.containerStatuses[].restartCount` |
| Init container có vấn đề? | `.status.initContainerStatuses[]` |
| Pod đang xóa? | `.metadata.deletionTimestamp` và `finalizers` |
| Có Events nào? | `kubectl describe pod <NAME>`, `kubectl get events` |
| Deployment hội tụ? | `kubectl rollout status`, `readyReplicas`, `availableReplicas` |

Tài liệu chính thức để kiểm chứng theo phiên bản cluster:

- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — phase, conditions, container states và termination.
- [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — mục đích và hệ quả của các probes.
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — cú pháp manifest và ngưỡng probe.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Ready/Available replicas và rollout.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job completion và terminal Pod.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoints và readiness/termination conditions.

**Điều cần ghi nhớ:** đọc **Pod phase** để biết giai đoạn vòng đời, **Pod conditions** để biết scheduling/khởi tạo/readiness, và **containerStatuses** để biết process đang waiting, running hay terminated cùng nguyên nhân/restart. Kết hợp ba lớp này với probe, controller, Service, Events và log để xác định đúng lỗi, vận hành workload Kubernetes an toàn và dựa trên bằng chứng.
