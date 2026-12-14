# Init container, sidecar và ephemeral container

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Bảo vệ Pod  
> **Bài:** Init container, sidecar và ephemeral container  
> **Phạm vi:** Kubernetes Linux Pods, vòng đời container, ranh giới tin cậy, Pod Security, RBAC, supply chain, kiểm chứng và xử lý sự cố.
>
> **Tình huống mở đầu:** Một Pod có ứng dụng chính được build từ image tối giản, chạy non-root, đã ký và quét lỗ hổng. Tuy nhiên, init container lấy file cấu hình từ Internet rồi chép vào volume dùng chung; sidecar thu log có quyền ghi volume; khi ứng dụng gặp sự cố, kỹ sư dùng `kubectl debug` thêm ephemeral container chứa nhiều công cụ. Cả ba không phải mã ứng dụng chính, nhưng đều có thể thay đổi khả năng bảo mật và phạm vi ảnh hưởng của Pod.

## 1. Mục tiêu học tập, bối cảnh và quy tắc thực hành

Chủ đề nằm trong **DEVSECOPS_CONTAINER_SECURITY**: bảo mật container xuyên suốt build, phân phối và runtime, từ image/SBOM/CVE, registry và secrets đến quyền Linux, Pod policy, giám sát và ứng phó sự cố. Mục tiêu không chỉ là thuộc tên ba loại container, mà phải **hiểu ai chạy khi nào, chạy với quyền gì, dùng dữ liệu nào và có thể làm gì với phần còn lại của Pod**.

Sau bài này, người học có thể:

1. Phân biệt regular init container, regular app-container sidecar, native/restartable sidecar và ephemeral container.
2. Mô tả trạng thái `Pending`, `Initialized`, `ContainersReady`, `Ready`, restart và termination liên quan tới mỗi loại.
3. Giải thích vì sao **regular init phải hoàn tất** nhưng **native sidecar chỉ cần đạt started condition** trước khi init tiếp theo/app tiến hành.
4. Hiểu `initContainers[*].restartPolicy: Always` là cú pháp native sidecar, không đồng nghĩa Pod `restartPolicy: Always`.
5. Biết sidecar dạng app container và native sidecar có cách ảnh hưởng Job completion, probes, thứ tự khởi động/đóng khác nhau.
6. Đọc `status.initContainerStatuses`, `containerStatuses`, `ephemeralContainerStatuses`, `kubectl describe`, Events và logs mà không nhầm nguyên nhân.
7. Giới hạn quyền của từng container qua `securityContext`, capabilities, seccomp, AppArmor/SELinux, non-root, mount và ServiceAccount.
8. Xác định đường rủi ro qua Pod localhost, network namespace, shared volume, Secret mounts và projected token.
9. Hiểu `pods/ephemeralcontainers` là **API subresource bảo mật riêng**, không được xem như `exec` hoặc `patch pods` thông thường.
10. Đánh giá ảnh hưởng của Pod Security Standards/Admission, custom admission webhooks và image verification đối với cả ba loại.
11. Kiểm resource requests/limits và áp lực node do regular init, native sidecar và ephemeral debug.
12. Thiết kế nguyên tắc break-glass, audit, giới hạn thời gian và bằng chứng sau khi debug.
13. Thực hiện tám lab an toàn có bảng expected/actual và negative controls.
14. Xây checklist CI/admission/runtime để tránh “main container an toàn nhưng helper container mở đường tấn công”.

**Quy tắc an toàn:** Mọi lệnh `kubectl` mang tính đọc chỉ dùng trên context/namespace được cấp quyền. Lab thêm Pod/ephemeral container phải chạy trên **cluster thử nghiệm riêng** với owner cho phép; không áp vào production, không mở privileged/container escape, không đọc Secret values hoặc token thật. Các image `registry.example.invalid` và digests trong góc nhọn là placeholders để review, **không chạy trực tiếp**. Nếu không có lab cluster, dùng nhánh tabletop với output giả.

## 2. Bản đồ bốn kiểu container trong một Pod

Trong thực hành hay gọi chung “sidecar”, nhưng Kubernetes có **hai cách mô hình hóa** khác nhau.

| Kiểu | Vị trí khai trong PodSpec | Điều kiện hoạt động | Đặc điểm bảo mật |
|---|---|---|---|
| **Regular init container** | `spec.initContainers[]`, không `restartPolicy: Always` per-container | Chạy tuần tự đến exit 0 trước khi app được khởi động | Có thể chuẩn bị files/secrets/network trước app; thất bại chặn startup |
| **Sidecar như app container (truyền thống)** | `spec.containers[]` | Chạy song song app; chịu Pod-level restart policy | Cùng lifecycle nhóm app; sidecar có thể khiến Job không hoàn tất |
| **Native/restartable sidecar** | `spec.initContainers[]` với `restartPolicy: Always` | Khởi động theo init order rồi tiếp tục chạy cùng app | Startup ordering, probes và shutdown ordering riêng; Job completion có xử lý đặc biệt |
| **Ephemeral container** | `spec.ephemeralContainers[]` qua API subresource | Thêm sau khi Pod đã có để troubleshoot; không auto-restart | Image/tool mới xuất hiện trong Pod sống; quyền API/PSA/audit cực kỳ quan trọng |

```mermaid
flowchart LR
    CREATE["Pod được API chấp nhận"] --> INIT1["Regular init: chuẩn bị, kết thúc 0"]
    INIT1 --> SIDE["Native sidecar: restartPolicy Always, started"]
    SIDE --> INIT2["Regular init tiếp theo, kết thúc 0"]
    INIT2 --> APP["App containers chạy"]
    SIDE -.-> APP
    APP --> RUN["Pod đang vận hành"]
    RUN --> DEBUG["Tùy chọn: ephemeral debug container qua API subresource"]
    RUN --> STOP["Pod termination"]
    STOP --> APPSTOP["Dừng app trước"]
    APPSTOP --> SIDESTOP["Dừng native sidecars theo thứ tự ngược"]
```

Sơ đồ là một **trường hợp có pha trộn** các container types; không phải mọi Pod đều có đủ các loại. Init thứ hai chỉ bắt đầu sau sidecar đạt `started`; sidecar không cần thoát. Một ephemeral container không được thêm bởi scheduler mặc định, mà xuất hiện từ yêu cầu debug được cho phép.

### 2.1. Ba câu hỏi để không nhầm

- **Đang chuẩn bị thứ gì?** Thường là regular init, một việc hoàn thành rồi dừng.
- **Đang hỗ trợ app liên tục?** Là sidecar; native sidecar thích hợp khi cần bảo đảm trình tự/Job termination.
- **Đang quan sát một Pod đã tồn tại?** Thường dùng ephemeral container qua `kubectl debug` nếu không thể `exec` hoặc cần bộ công cụ riêng.

### 2.2. “Container riêng” không tạo NetworkPolicy riêng

Các containers thuộc cùng Pod thông thường **chia sẻ Pod network namespace, IP, localhost và ports**, có thể mount cùng volumes. `127.0.0.1` của sidecar là localhost của Pod, không phải “localhost sidecar riêng”. Các containers thường có filesystem rootfs riêng; việc nhìn PID của nhau tùy `shareProcessNamespace` hoặc `--target` runtime support.

## 3. Vòng đời regular init container

### 3.1. Thứ tự tuần tự và exit code

Regular init containers được kubelet chạy theo thứ tự khai trong `spec.initContainers`. Init 1 phải exit thành công trước khi init 2 chạy; toàn bộ regular init cần hoàn tất trước khi kubelet khởi chạy các app containers.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-order-review
  namespace: security-lab
spec:
  restartPolicy: Always
  initContainers:
    - name: prepare-config
      image: registry.example.invalid/lab/prepare@sha256:<APPROVED_DIGEST>
      command: ["/app/prepare", "--output", "/work/config.json"]
      volumeMounts:
        - name: work
          mountPath: /work
    - name: validate-config
      image: registry.example.invalid/lab/validator@sha256:<APPROVED_DIGEST2>
      command: ["/app/validate", "/work/config.json"]
      volumeMounts:
        - name: work
          mountPath: /work
          readOnly: true
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST3>
      volumeMounts:
        - name: work
          mountPath: /run/app
          readOnly: true
  volumes:
    - name: work
      emptyDir: {}
```

Đây là manifest **thiết kế**, chưa thể chạy nguyên văn. Nó minh họa sự truyền dữ liệu một chiều qua `emptyDir` từ init sang app. Không yêu cầu app image có shell; binary/volumes phải tồn tại và permissions phải phù hợp.

### 3.2. Init làm gì khi app chưa có?

Ứng dụng chính chưa chạy trong giai đoạn init thông thường. Init có thể gọi external endpoints qua Pod network sau khi sandbox network được tạo, đọc file từ ConfigMap/Secret mà init được mount, ghi vào shared volume hoặc kiểm dependency. **Không nên trông chờ gửi RPC đến app container chưa start**, vì service đó chưa chạy.

### 3.3. Khi init thất bại

Kubelet xử lý retry theo Pod restart semantics. Với Pod `restartPolicy: Always`, regular init thất bại thường được retry theo behavior `OnFailure`; nếu Pod `restartPolicy: Never` và init fail, Pod có thể fail thay vì vô hạn restart. Các lỗi image pull, volume mount, permission, lệnh exit nonzero cần phân loại trước khi nói “ứng dụng lỗi”.

### 3.4. Điều gì không hỗ trợ ở regular init?

Theo tài liệu Kubernetes, **regular init** không hỗ trợ `lifecycle` hooks và `livenessProbe`/`readinessProbe`/`startupProbe`; các controls probe này áp cho native sidecar (restartable init) và app containers tùy trường. Đừng copy một full app container spec vào regular init rồi kỳ vọng kubelet dùng mọi fields.

### 3.5. Init completed ≠ dữ liệu đầu vào an toàn

Một init thành công chỉ chứng minh command trả exit 0, **không chứng minh** binary được tải đã ký, tài liệu cấu hình chưa bị sửa hay script không chứa mã độc. Vì init chạy trước app và có quyền ghi shared volumes, lỗi supply chain ở init có thể để lại dữ liệu/mã độc mà app tin cậy.

## 4. Regular init: case bảo mật và giới hạn

### 4.1. Trường hợp hợp lý

- Kiểm định file cấu hình đã cấp sẵn trước khi app chạy.
- Kiểm schema/migrations **chỉ khi có ownership, transactional safety và lock phù hợp**.
- Chuẩn bị certificates/cấu hình qua volume được quản lý.
- Sao chép assets từ **image đã ký/pin digest** vào shared volume theo read-only permission model.
- Kiểm network dependency trong một thời gian có timeout và backoff giới hạn.
- Thiết lập ownership trên một path đã được cấp quyền, tránh root/init quá đặc quyền nếu có cách khác.

### 4.2. Những anti-pattern

- `curl https://unknown.site/install.sh | sh` trong init: source mutable, thiếu checksum/signature, chạy code ngoài release artifact.
- Dùng root init với `CAP_SYS_ADMIN` hoặc privileged/hostPath để đổi owner cho mọi host files.
- Mount Secret vào init chỉ để echo giá trị vào logs.
- Ghi binary `/work/launcher` rồi app chạy trực tiếp file đó không verify provenance.
- Thay image init bằng mutable tag `latest` mà không qua release approval.
- Retry mãi một dependency bên ngoài, gây queue/pod startup storm hoặc vượt API rate limits.
- Đưa Kubernetes admin token vào init “để bootstrap” trong khi chỉ cần một ConfigMap.
- Lưu credentials sinh ra ở init vào `emptyDir` world-readable và không rotate.

### 4.3. Tác động supply chain xuyên pha

```mermaid
flowchart LR
    SOURCE["Init image hoặc remote config source"] --> INIT["Init process"]
    INIT --> VOLUME["Shared writable volume"]
    VOLUME --> APP["Main app read/exec"]
    INIT --> SECRET["Secret / SA token mounted in init"]
    SECRET --> API["Kubernetes / cloud APIs nếu được grant"]
    APP --> RISK["Runtime behavior và tenant data"]
```

Nếu init **ghi file sau đó app thực thi**, quyền ghi của init tương đương quyền can thiệp code path của app. Read-only mount phía app không bảo vệ khỏi writer trước đó. Do đó trust level của init image/signer có thể quan trọng **không kém main image**.

### 4.4. Điều khiển quyền theo container, không suy từ tên

```yaml
# Pod/container fragment cho init least privilege:
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: validate
      image: registry.example.invalid/lab/validator@sha256:<DIGEST>
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là snippet, còn phụ thuộc image không cần root và volumes cho phép UID 10001. Nếu một init thật sự cần đặc quyền, phải chứng minh threat model, tạo exception hẹp có owner/TTL và phương án thiết kế không root; **không cấp privileged cho cả Pod như lối tắt**.

## 5. Vòng đời Pod, init condition và điểm quan sát

### 5.1. Các trường trạng thái

Kubernetes thường cung cấp:

- `.status.phase`: `Pending`, `Running`, `Succeeded`, `Failed` hoặc `Unknown`.
- `.status.conditions[]`: như `Initialized`, `ContainersReady`, `Ready`, `PodScheduled`, tùy features/version.
- `.status.initContainerStatuses[]`: state/lastState/restartCount cho regular init và native sidecars được khai ở `initContainers`.
- `.status.containerStatuses[]`: app containers.
- `.status.ephemeralContainerStatuses[]`: debug containers đã thêm.
- `kubectl describe pod`: Events, waiting reason, container states, mounts và node.

### 5.2. Init `waiting` chưa chắc là app CrashLoop

```text
Name: init-order-review
Status: Pending
Init Containers:
  prepare-config:
    State: Waiting
    Reason: CrashLoopBackOff
    Last State: Terminated
    Exit Code: 1
Containers:
  api:
    State: Waiting
    Reason: PodInitializing
```

Đây là output **giả**. Khi regular init CrashLoop, app chưa được start, nên triage `prepare-config` image/command/permissions trước. Việc sửa app readiness probe không giúp một init không hoàn thành.

### 5.3. Các lệnh đọc đúng scope

```bash
# READ-ONLY trong namespace/cluster đã được phê duyệt.
kubectl config current-context
kubectl -n security-lab get pod init-order-review -o wide
kubectl -n security-lab describe pod init-order-review
kubectl -n security-lab logs pod/init-order-review -c prepare-config
kubectl -n security-lab logs pod/init-order-review -c prepare-config --previous
```

`--previous` chỉ hữu ích khi runtime còn lưu previous container instance. Logs có thể chứa credentials/PII do ứng dụng ghi sai; hạn chế in output vào shared channels hoặc lưu raw logs không được phép.

### 5.4. Restart của init không phải một job idempotent luôn được đảm bảo

Khi Pod bị tái tạo hoặc trong một số điều kiện sandbox/record failure, regular init có thể chạy lại. Thiết kế thao tác DB migrations/remote side effects theo **idempotency, locks, transaction và timeout**. Không dựa vào “init chỉ chạy một lần trong đời doanh nghiệp” để bỏ replay safety.

## 6. Sidecar truyền thống và native sidecar: hai mô hình cần phân biệt

### 6.1. Sidecar dưới `containers[]`

Trước native sidecar, một sidecar thường chỉ là app container thứ hai:

```yaml
spec:
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<DIGEST1>
    - name: log-shipper
      image: registry.example.invalid/lab/log@sha256:<DIGEST2>
```

Ưu điểm: chạy song song, tương thích các phiên bản Kubernetes cũ, probes và securityContext per-container. Hạn chế: không có cơ chế **init ordering/termination** riêng. Với Job, log shipper chạy vô hạn có thể ngăn Job Pod kết thúc theo mong đợi; phải thiết kế tín hiệu stop hoặc dùng native sidecar.

### 6.2. Native sidecar dưới `initContainers[]`

Kubernetes **SidecarContainers stable từ v1.33**, phát hành đầu tiên v1.28 và mặc định bật từ v1.29 trong những môi trường hỗ trợ. Cú pháp:

```yaml
spec:
  initContainers:
    - name: log-shipper
      image: registry.example.invalid/lab/log@sha256:<DIGEST>
      restartPolicy: Always
```

Đây là **restart policy của riêng init container**. Kubelet bắt đầu sidecar trong chuỗi init, nhưng nó tiếp tục chạy suốt thời gian app hoạt động, thay vì cần exit 0. Không nhầm `spec.restartPolicy` của Pod với field này.

### 6.3. Native sidecar có thể có probes

Khác regular init, native sidecar có thể dùng `startupProbe`, `livenessProbe` và `readinessProbe`. `startupProbe` có thể dùng làm gate cho init tiếp theo. `readinessProbe` của native sidecar được tính vào Pod readiness; một logging sidecar bị NotReady có thể khiến app bị rút khỏi Service endpoints dù app process còn tốt, nên phải thiết kế theo mức độ phụ thuộc thực.

### 6.4. Feature availability và version

Không đặt native sidecar spec lên một cluster quá cũ rồi suy API server nhận/đúng semantics. Kiểm server version và feature compatibility trước rollout. Với cluster hiện đại, xem tài liệu phiên bản đúng, vì docs “latest” có thể mô tả hành vi không có ở cluster của bạn.

### 6.5. Đổi image native sidecar không tương đương Pod rollout

Kubernetes docs phân biệt việc đổi image của sidecar có thể trigger restart container thay vì restart toàn Pod trong update paths được hỗ trợ; với Deployment spec template change, controller còn có thể tạo Pod mới theo reconciliation/rollout semantics. **Không dựa vào câu “đổi image sidecar không restart Pod” để suy Deployment sẽ không rollout**; xác minh đúng loại object/update action.

## 7. Native sidecar: trình tự khởi động, readiness và shutdown

### 7.1. `started` không mặc định đồng nghĩa “ready cho nghiệp vụ”

Kubelet đánh dấu native sidecar `started=true` khi process chạy và không khai `startupProbe`, hoặc sau khi `startupProbe` thành công. Lúc đó init tiếp theo có thể chạy. Một sidecar TCP proxy có process sống nhưng TLS cert chưa load hoặc listener chưa sẵn thì `started` vẫn có thể chưa đủ.

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant S as Native sidecar
    participant I as Next regular init
    participant A as App
    K->>S: Start restartable init
    S-->>K: startupProbe OK / started true
    K->>I: Start next regular init
    I-->>K: Exit 0
    K->>A: Start app
    Note over S,A: Sidecar continues alongside app
    A-->>K: App terminated or Pod deletion
    K->>A: Complete app shutdown
    K->>S: Stop sidecar later
```

Cần hiểu startupProbe đảm bảo **một điều kiện kỹ thuật cụ thể**, không bảo đảm mọi dependency sidecar vô điều kiện hoạt động. Native sidecar có thể crash/restart sau startup, độc lập với app; app cần xử lý reconnect.

### 7.2. Thứ tự shutdown

Khi Pod termination, kubelet trì hoãn dừng native sidecars đến khi app containers dừng. Sau đó sidecars được shutdown **theo thứ tự ngược** trong Pod spec. Điều này phù hợp log-forwarder/service proxy có nhiệm vụ phục vụ app cho tới cuối, nhưng nếu app tiêu hết grace period thì sidecar có thể bị `SIGTERM`/`SIGKILL` mà không đủ thời gian flush.

### 7.3. Bất biến cần kiểm

- Sidecar có `startupProbe` phản ánh dependency cần thật, không chỉ process tồn tại.
- App readiness thể hiện trạng thái khả dụng theo business requirement.
- Termination grace period đủ cho app rồi sidecar flush (trong giới hạn hệ thống).
- Logs có timestamps và buffer/at-least-once semantics nếu cần.
- Không lưu Secret trong sidecar crash dumps/flush queue.
- Sidecar restart không làm app assume network service hoàn toàn không đứt.

## 8. Job có native sidecar: tránh bị giữ mãi ở Running

### 8.1. Vấn đề với sidecar truyền thống

```text
Job Pod:
  main batch process exits 0 at T1
  log-shipper under containers[] continues running forever

Result:
  Job completion may be delayed because a regular app container remains running.
```

Nếu sidecar được khai như **regular app container**, Pod không tự biết log shipper chỉ là trợ thủ cần stop sau main. Có thể phải thiết kế shutdown signaling, process management hoặc thay sang native sidecar ở cluster tương thích.

### 8.2. Native sidecar xử lý khác

Với `initContainers[*].restartPolicy: Always`, Kubernetes cho phép Job hoàn tất khi **main container hoàn thành thành công**, mặc dù sidecar còn chạy ở pha shutdown. Kubelet dừng native sidecar theo lifecycle, nên logging/proxy không giữ Job vô hạn chỉ vì cần chạy suốt pha tính toán.

### 8.3. Manifest Job minh họa

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sidecar-job-review
  namespace: security-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      initContainers:
        - name: ship-logs
          image: registry.example.invalid/lab/log-shipper@sha256:<APPROVED_DIGEST1>
          restartPolicy: Always
          volumeMounts:
            - name: logs
              mountPath: /var/log/app
              readOnly: true
      containers:
        - name: worker
          image: registry.example.invalid/lab/worker@sha256:<APPROVED_DIGEST2>
          volumeMounts:
            - name: logs
              mountPath: /var/log/app
      volumes:
        - name: logs
          emptyDir: {}
```

Manifest chưa chạy được do placeholders và thiếu các trường hardening/commands cụ thể. Cần kiểm log-shipper có thể start dù lúc đầu chưa có log file; nếu nó exit hoặc bị crash liên tục, vẫn phải triage native sidecar startup/probes.

### 8.4. Kết thúc Job khác an toàn dữ liệu

Job `Complete` không tự chứng minh log đã được gửi đầy đủ, transactions đã commit hoặc metrics đã flush. Cần ack/buffering, deadline và retry phù hợp. Đừng kéo dài grace period vô hạn chỉ vì log shipper có nguy cơ mất một số records; xác định SLO/retention.

## 9. CPU/memory requests: init và sidecar không tính như nhau

### 9.1. Vì sao scheduler cần tính chính xác?

Regular init chạy tuần tự, còn native sidecar đã được khởi động trước đó **tiếp tục dùng tài nguyên** trong khi regular init kế tiếp hoặc app chạy. Kube-scheduler phải biết mức tài nguyên tối đa cần ở **các pha** để chọn node, ResourceQuota và Pod cgroups chính xác. Nếu chỉ lấy `max(init requests)` hoặc chỉ cộng app requests mà bỏ sidecar, có thể sai khi kết hợp các pha.

### 9.2. Công thức khái niệm

Theo tài liệu Kubernetes *Effective Pod requests and limits*, với từng resource (CPU hoặc memory):

- **Pha init:** xét lần lượt từng regular init và **tổng các native sidecars đã khởi động trước nó**. Tìm lượng cần lớn nhất của các pha.
- **Pha chạy app:** tổng requests của **app containers + tất cả native sidecars** đang chạy.
- **Pod effective request:** mức lớn hơn của hai pha, cộng Pod overhead nếu runtime class định nghĩa và phần Pod-level resource features áp dụng theo version.

Viết mô hình đơn giản (không thay việc tính bởi Kubernetes):

\[
R_{\text{Pod}} \approx \max\left(R_{\text{init,max concurrent}},\;\sum R_{\text{app}}+\sum R_{\text{native sidecars}}\right)+R_{\text{overhead}}
\]

Các resource limits, Pod-level resource definitions, status QOS và kubelet enforcement có chi tiết riêng theo Kubernetes minor version; dùng formula như khung tư duy, không tự viết scheduler.

### 9.3. Ví dụ tính CPU

```text
Thứ tự:
  init-a (regular): 500m CPU
  sidecar-log (restartPolicy Always): 100m CPU
  init-b (regular): 750m CPU
  app-api: 400m CPU
  app-metrics: 100m CPU

Peak during initialization:
  init-a -> 500m
  sidecar-log + init-b -> 100m + 750m = 850m

App phase:
  sidecar-log + app-api + app-metrics -> 100m + 400m + 100m = 600m

Effective CPU request (ignoring Pod overhead):
  max(850m, 600m) = 850m
```

Nếu `sidecar-log` chuyển lên **trước init-a**, pha init-a cần 600m; peak tổng có thể không đổi trong ví dụ này nhưng các orders khác sẽ đổi effective requests. Sizing cần dùng **container specs thật** và đúng version.

### 9.4. Ephemeral containers không có `resources` declarations

Kubernetes không cho cấu hình resource requests/limits trực tiếp trên ephemeral containers như app containers, vì Pod allocation không được thay đổi khi thêm debug container theo cơ chế này. Vì vậy chúng **không có scheduling reservation riêng** và có thể làm tăng tiêu thụ tài nguyên thực của Pod/node trong phiên debug. Điều này không có nghĩa debug process không chịu bất kỳ cgroup/node constraint nào; effective cgroup behavior tùy runtime/kernel và Pod QoS. **Tuyệt đối không coi debug image tự “free CPU/memory”**.

### 9.5. Lệnh quan sát

```bash
# READ-ONLY; object có thể không tồn tại trong cluster của bạn.
kubectl -n security-lab get pod sidecar-job-review -o jsonpath='{.spec.initContainers[*].resources}'
kubectl -n security-lab get pod sidecar-job-review -o jsonpath='{.spec.containers[*].resources}'
kubectl -n security-lab describe pod sidecar-job-review
```

`kubectl top pod --containers` cần Metrics Server và có thể chưa thể hiện đầy đủ ephemeral/native sidecar theo version/collector. Không dựa vào một số đo để bỏ resource requests.

## 10. Sidecar security: mạng chung, volume chung và danh tính Pod

### 10.1. Sidecar là thành phần trong trust boundary của Pod

```mermaid
flowchart TD
    APP["App process / business data"] --> LOOP["Pod localhost/network namespace"]
    SIDE["Sidecar process"] --> LOOP
    APP --> VOL["Shared emptyDir/PVC nếu mounted"]
    SIDE --> VOL
    POD["Pod ServiceAccount identity"] --> APP
    POD --> SIDE
    SIDE --> OUT["External log/proxy/telemetry endpoint"]
    APP --> OUT
```

Sơ đồ mô tả **đường tiềm năng**, không khẳng định tất cả Pods mount token vào mọi containers hay share mọi volumes. Cần kiểm `volumeMounts`, `serviceAccountName`, `automountServiceAccountToken` và effective permissions.

### 10.2. Những đường rủi ro thường gặp

1. **Loopback API:** App chỉ bind `127.0.0.1:8080` để “không công khai”, nhưng sidecar cùng Pod vẫn gọi được.
2. **Shared log path:** Sidecar đọc/sửa file log/metadata chứa credentials, app đọc dữ liệu có thể bị tamper.
3. **Envoy/mesh proxy:** Sidecar có thể thấy/định tuyến traffic tùy TLS termination và proxy config; trust root rất lớn.
4. **Projected ServiceAccount token:** Khi token được tự mount, sidecar có thể có Kubernetes API identity chung của Pod; giới hạn RBAC.
5. **Volume mount khác nhau:** App chỉ có readOnly mount không ngăn sidecar khác thay nguồn.
6. **Node privileges:** Privileged logging agent/hostPath có thể biến RCE sidecar thành node-level incident.
7. **Resource starvation:** Sidecar dùng CPU/memory/FD/disk làm app mất availability.
8. **Image trust mismatch:** Main image đã ký nhưng sidecar đến từ registry khác với mutable tag.

### 10.3. Không thể đặt NetworkPolicy giữa siblings cùng Pod

NetworkPolicy thường chọn Pod endpoints, không phân tách các containers chia sẻ Pod network namespace. Nếu sidecar không đáng tin, **đừng đặt nó cùng Pod** chỉ rồi tin NetworkPolicy sẽ chặn localhost; cân nhắc service riêng, node agent đã kiểm soát hoặc isolation theo cơ chế tương ứng.

### 10.4. Giới hạn mount per-container

```yaml
# Chỉ là snippet phần volumes + mounts:
volumes:
  - name: logs
    emptyDir: {}
containers:
  - name: app
    volumeMounts:
      - name: logs
        mountPath: /var/log/app
  - name: log-viewer
    volumeMounts:
      - name: logs
        mountPath: /var/log/app
        readOnly: true
```

Nếu sidecar chỉ cần **đọc log**, mount readOnly và tránh mount toàn rootfs. Tuy nhiên file trong shared volume vẫn có thể bị app sửa trong khi sidecar đọc; muốn chống tampering phải có integrity/remote append-only collection design và controls riêng.

### 10.5. Sidecar injection trong mesh/observability

Mutating admission webhooks có thể tự inject sidecar vào Pod ở cluster thật. Đây là một **đường thay đổi PodSpec có đặc quyền** cần được audit:

- Ai sở hữu webhook/CA bundle/match rules?
- Sidecar image digest và signer được xác minh chưa?
- Có tăng host mounts/capabilities/ServiceAccount token exposure không?
- Inject vào jobs/critical namespaces có thay startup/readiness không?
- Có policy opt-in/opt-out được quản trị và rollback không?
- Admission fail-open/fail-closed có rủi ro security/availability gì?

## 11. Ephemeral container: công cụ quan sát, không phải workload bình thường

### 11.1. Khi nào có ích?

Ephemeral containers giải quyết tình huống:

- Image production dạng **distroless/scratch** không có shell, `ps`, `ss` hoặc `tcpdump`.
- App container crash nhanh, `kubectl exec` không vào được.
- Cần quan sát một Pod đang chạy mà không rebuild/restart app image.
- Cần bổ sung công cụ chẩn đoán tạm thời mà không thay declared workload template.

**Tính năng ephemeral containers stable từ Kubernetes v1.25**; phải xét cluster version/runtime support và quyền admission.

### 11.2. Không nên dùng cho application features

Ephemeral container **không có lifecycle guarantees/resources declarations như app containers**, không được auto-restart và không có probes/ports được khai theo kiểu app container. Không dùng để chạy log collector thường trực, secret renewer, sidecar proxy hoặc service thật.

### 11.3. Sau khi thêm, không thể chỉnh/xóa individual entry tùy ý

Ephemeral container được thêm vào Pod's `spec.ephemeralContainers` qua subresource. Một ephemeral container đã thêm không được sửa hoặc xóa khỏi Pod như edit danh sách thông thường; khi debug kết thúc, **container có thể exit nhưng record của nó vẫn thuộc Pod** cho đến khi Pod bị thay thế/xóa theo lifecycle. Đừng tự dùng `kubectl patch pod` để gỡ entry không còn dùng.

### 11.4. Static Pods là ngoại lệ

Kubernetes không hỗ trợ thêm ephemeral containers vào static Pods theo cơ chế này. Nếu đang xử lý control-plane static Pod, không tạo debug Pod có host namespaces làm đường vòng nếu không có authorization/IR process riêng.

### 11.5. Một Pod sống có thể thay đổi trust surface

```mermaid
flowchart LR
    BEFORE["Running app Pod: approved images"] --> REQUEST["User calls pods/ephemeralcontainers"]
    REQUEST --> AUTH["RBAC + PSA/admission checks"]
    AUTH --> DEBUG["New debug image and process in existing Pod"]
    DEBUG --> PODNET["Pod localhost / network"]
    DEBUG --> PID["Optional target process namespace"]
    DEBUG --> MOUNTS["Explicit debug mounts / credential exposure"]
    DEBUG --> NODE["CPU/memory pressure and audit evidence"]
```

Một debug image có nhiều utilities hơn distroless app làm tăng attack surface, dù không thay main image. Người có quyền debug một Pod nhạy cảm có thể có **đường quan sát dữ liệu nhạy cảm** theo permissions/namespace sharing, nên phải quản lý tương đương quyền truy cập sản xuất nhạy cảm.

## 12. Những field không tương thích với ephemeral container

### 12.1. Vì sao bị giới hạn?

Kubernetes thêm ephemeral vào **Pod đã được schedule**. Resource allocations, Service endpoints, container probes và lifecycle công việc chính không được thiết kế để dynamic add giống app containers. Vì vậy API chỉ cho tập field phù hợp debugging.

### 12.2. Bảng kiểm

| Field/hành vi | Ephemeral container? | Ý nghĩa |
|---|---|---|
| `image`, `command`/`args` | Có theo API spec | Chọn debug artifact và thao tác |
| `targetContainerName` | Có theo support runtime | Cố gắng vào process namespace container đích |
| `securityContext` | Có nhưng chịu policy/field constraints | Không tự quyền admin |
| `env` | Hỗ trợ trong các trường được phép | Không chứa/ghi raw secrets tùy tiện |
| `volumeMounts` | Có điều kiện theo API/sandbox | Chỉ nên mount data cần chẩn đoán, không host mounts |
| `ports` | **Không cho** | Không dùng ephemeral làm application service endpoint |
| `resources` | **Không cho** trong ephemeral specs | Không sửa reservation Pod bằng debug process |
| `livenessProbe`/`readinessProbe`/`startupProbe` | **Không cho** | Debug không tham gia normal readiness như app |
| `lifecycle` | Không dùng như app lifecycle | Không chạy debug collector lâu dài |
| Auto-restart | **Không** | Container kết thúc thì không tự được khởi lại |
| Direct edit `pod.spec.ephemeralContainers` | **Không** | Dùng `pods/ephemeralcontainers` API subresource |
| Static Pod | Không hỗ trợ | Cần troubleshooting workflow khác |

Dựa theo Kubernetes *Ephemeral Containers* và API reference, **không tự sáng tạo fields** hoặc dùng app Pod YAML nguyên văn làm ephemeral patch. Chú ý một số field được phép có thêm validation constraints tùy version; kiểm API validation thực.

### 12.3. Không có port declarations ≠ không thể tạo network socket

Ephemeral container chia sẻ Pod network namespace và có thể mở client connections hoặc listener từ process (theo runtime privileges/network). `ports` bị cấm chỉ có nghĩa không khai containerPort metadata; nó không là firewall chặn process bind cổng mới. Không cho debug image mang reverse shell/service không được phép.

### 12.4. Debug tool không phải scanner toàn cluster

`kubectl debug` không mặc nhiên cấp NetworkPolicy bypass, host root hoặc quyền đọc Secrets ngoài mounts. Nhưng một process trong Pod có thể gửi traffic theo Pod routing/identity có sẵn. Thực hành chỉ quan sát process metadata và dummy endpoints trong scope, không quét IP/port ngoài quyền.

## 13. `kubectl debug`: ba chế độ rất khác nhau

### 13.1. Thêm ephemeral vào Pod

```bash
# LAB-ONLY: yêu cầu quyền pods/ephemeralcontainers; KHÔNG chạy production.
kubectl -n security-lab debug -it pod/demo-app \
  --image=registry.example.invalid/lab/debug@sha256:<DEBUG_DIGEST> \
  --target=app \
  --profile=restricted \
  -- /bin/sh
```

Trên hệ thống hỗ trợ, lệnh sẽ thêm ephemeral container **vào Pod demo-app đang tồn tại**, attach terminal vào container mới. Image debug phải có `/bin/sh` và digest thật. Nếu profile `restricted` không phù hợp UID/capabilities của image hoặc cluster, container có thể không start; không đổi thành `sysadmin` để vượt policy.

### 13.2. Copy Pod để debug

`kubectl debug ... --copy-to=<name>` tạo **Pod copy** theo options, không phải cùng Pod đang sống. Đường này cần quyền **create pods** và admission kiểm Pod mới; copy có thể thay configuration phục vụ isolation/reproduction. Đừng nhầm copy Pod với ephemeral; copy có thể tạo workloads mới, kéo images, traffic và Secrets theo specs.

```bash
# CHỈ ĐỌC CÚ PHÁP, không tạo workload:
kubectl debug --help
```

Các options `--copy-to`/`--set-image`/`--share-processes` phải được review theo cluster/client version.

### 13.3. Debug node

`kubectl debug node/<node>` có thể tạo debug Pod dùng **host namespaces/filesystem access** theo documentation, là thao tác nhạy cảm ở mức node. **Không thực hiện bài này trên production hoặc cluster không được cấp phép**. RBAC/PSA/admission phải phân biệt node debugging khỏi Pod ephemeral debugging; không xem đây là “một phiên shell bình thường”.

### 13.4. Profile `restricted`, `baseline` và `sysadmin`

`kubectl debug --profile` giúp chọn một số securityContext phù hợp kịch bản:

- `restricted`: dùng khi namespace/Pod yêu cầu PSS Restricted, kết hợp image và UID phù hợp.
- `baseline`: tuân theo Baseline, **không đồng nghĩa Restricted**.
- `general`: profile chung, cần review.
- `legacy`: tương thích hành vi cũ, không phải bảo mật mặc định; Kubernetes docs dự kiến dần deprecate.
- `netadmin`/`sysadmin`: có thể cấp capabilities/privileges cao; không chọn để “chữa” RBAC/PSA denials.

Profile hỗ trợ phụ thuộc phiên bản `kubectl`. **Không coi một profile label là chứng minh toàn bộ effective securityContext**; inspect actual ephemeral spec và enforce policies.

## 14. `--target`, PID namespace và giới hạn quan sát process

### 14.1. `--target=app` muốn đạt điều gì?

Khi thêm ephemeral container, `--target` yêu cầu dùng namespace process phù hợp để có thể nhìn processes của container app, nhất là khi Pod không bật `shareProcessNamespace`. Tính năng này phụ thuộc container runtime hỗ trợ; nếu không, debug process có thể vẫn vào namespace riêng và `ps` không thấy app.

### 14.2. Không nhầm thấy PID với được phép đọc mọi process

Một debug container có process visibility vẫn chịu Linux UID/GID, capabilities, ptrace permission, LSM và `proc` mount protections. Có thể liệt kê PIDs nhưng không đọc memory/env file descriptors tùy quyền. **Không dùng `cat /proc/<pid>/environ` để đọc real credentials** trong lab.

### 14.3. Ba kiểu PID quan sát

| Cấu hình | PID view | Giới hạn |
|---|---|---|
| Pod mặc định, không shared process | Thường mỗi container PID namespace riêng | Ephemeral cần runtime `--target` nếu muốn nhìn app |
| `shareProcessNamespace: true` | Containers cùng Pod thấy chung Pod process namespace | Không tự được quyền ptrace/process credentials |
| `hostPID: true` | Host PID namespace | Rủi ro node-level; PSS Baseline/Restricted không cho |

### 14.4. Bài tập đọc trạng thái không chạm secrets

```bash
# LAB-ONLY: từ ephemeral container đã được phê duyệt.
id
ps -eo pid,ppid,user,comm
grep -E '^(Name|Pid|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/attr/current
```

Các lệnh có thể thiếu trong debug image, kernel/LSM khác nhau hoặc không có quyền. `/proc/self` là process thực hiện lệnh, **không tự là app PID 1**. Ghi công cụ và PID scope; không dùng output này để khẳng định sidecar đã được harden.

### 14.5. Trường hợp app đã crash

Nếu app process không còn chạy, không có PID đích để attach; ephemeral vẫn có thể hữu ích để xem mounts/log artifacts/Pod network nếu được cấp, nhưng `--target` không thể hồi sinh process. Dùng `kubectl logs --previous` và status/event trước, tránh tạo debug container khi evidence đã đủ.

## 15. RBAC: `pods/ephemeralcontainers` là quyền nhạy cảm độc lập

### 15.1. Phân biệt các API operations

| Action | Kubernetes API resource/subresource | Tác động |
|---|---|---|
| Xem Pod metadata | `get/list pods` | Không trực tiếp chèn process |
| `kubectl exec` | `pods/exec` | Thực thi process trong container sẵn có |
| `kubectl attach` | `pods/attach` | Tương tác process đã chạy |
| `kubectl port-forward` | `pods/portforward` | Tạo đường mạng qua API tới Pod |
| Thêm ephemeral | `pods/ephemeralcontainers` | **Chèn container/image/process mới** vào Pod đang tồn tại |
| Debug bằng copied Pod | `create pods` | Tạo workload mới với PodSpec khác |
| Debug node | Pod creation + host privileges tùy cách | Rủi ro node-level |

Việc được `get pods` hoặc `patch pods` **không tự cấp quyền** thêm ephemeral container. Kubernetes tài liệu quy định quyền cho `pods/ephemeralcontainers` cần explicit, và không nằm mặc định trong các ClusterRoles `admin`/`edit` user-facing.

### 15.2. Mẫu Role dành riêng cho lab

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ephemeral-debugger-lab
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["patch", "update"]
```

Đây là **mẫu policy để review**, không hướng dẫn cấp quyền debug production. Role chưa có RoleBinding, vì vậy **không tự cấp quyền cho ai**. Thực tế có thể hạn chế further qua resourceNames, Namespace restrictions, admission policy, workflow approval, token TTL và audit (xem semantics RBAC cụ thể). Đừng cấp `create pods` hoặc `pods/exec` nếu nhu cầu chỉ là thêm ephemeral.

### 15.3. Kiểm self permissions mà không impersonate

```bash
# READ-ONLY: kiểm principal hiện tại.
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i patch pods/ephemeralcontainers
kubectl -n security-lab auth can-i update pods/ephemeralcontainers
kubectl -n security-lab auth can-i create pods/exec
kubectl -n security-lab auth can-i create pods
```

Với `kubectl auth can-i --as=<other-user>`, API yêu cầu quyền impersonate thích hợp. Không mượn SA token hoặc mở admin privileges để “xác minh” quyền user khác.

### 15.4. Tại sao quyền debug là quyền dữ liệu nhạy cảm?

Ephemeral có thể chạy cùng Pod localhost/network và có thể tiếp cận process metadata/mounts/dữ liệu tùy cấu hình. Trên Pod thanh toán, một debugger có thể thấy request metadata hoặc thông tin process nhạy cảm. Authorization nên gắn **người, Pod, mục đích, thời hạn, approval và audit**; không mặc định toàn bộ developers có ephemeral access tới production.

## 16. Pod Security Admission: kiểm **mọi** container, kể cả ephemeral

### 16.1. PSS/PSA không chỉ xem main container

Pod Security Standards `Baseline` và `Restricted` áp constraints cho các arrays `containers`, `initContainers` và `ephemeralContainers` ở những trường tương ứng, ví dụ `privileged`, `allowPrivilegeEscalation`, capabilities, seccomp, non-root, host namespaces/mounts. Một debug image không được phép tự bypass policy vì “chỉ dùng tạm”.

### 16.2. Ví dụ namespace enforce Restricted

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Đây là **design example**, không apply lên Namespace production đang chạy workload. PSA `enforce` từ chối những requests vi phạm; `warn` chỉ cảnh báo và `audit` thêm audit annotation, không block. Pin `*-version` cho policy behavior nếu cần theo cluster version.

### 16.3. Negative-test matrix

| Ephemeral debug config | Expected với Restricted Linux |
|---|---|
| `privileged: true` | Reject |
| `allowPrivilegeEscalation: true` | Reject |
| `capabilities.add: [SYS_ADMIN]` | Reject |
| Không drop `ALL` capabilities | Reject nếu không đáp ứng other exemptions |
| `seccompProfile.type: Unconfined` | Reject |
| `runAsUser: 0` | Reject |
| `runAsNonRoot: false` hoặc không xác định phù hợp | Reject |
| `hostPID: true` muốn bật cho cả Pod | Không hợp lệ update ordinary running Pod; hostPID cũng vi phạm |
| Phù hợp restricted fields + image supports UID | Có thể được admission cho phép, còn phụ thuộc các policies khác |

Lưu ý: `runAsNonRoot` và `seccompProfile` có thể kế thừa Pod-level phù hợp; đừng tự phát biểu rằng **mỗi** ephemeral phải lặp field ngay trong object nếu Pod-level đáp ứng. Không để external debug profile override sang unconfined khi Pod đang Restricted.

### 16.4. Custom policies có thể có blind spot

Kubernetes docs cảnh báo **một số admission webhooks/policies không xét `ephemeralContainers` hoặc subresource**. Do đó:

- PSA kiểm PSS trên ephemeral additions.
- Custom signature/securityContext/admission webhooks cần match `pods/ephemeralcontainers` theo operation và xử lý array `spec.ephemeralContainers`.
- Policies chỉ xem `spec.containers` có thể bỏ qua **init/native sidecars** và **ephemeral**.
- Runtime verification kiểm image digest và effective profile ở Pod đang chạy, không chỉ template trong Git.

### 16.5. PSA không thay registry enforcement

Một ephemeral image dùng tag mutable hoặc nguồn registry chưa được duyệt vẫn là supply-chain risk. PSS Restricted chủ yếu kiểm Pod security fields, **không tự verify image signature/SBOM/signer**. Hãy có admission policy riêng cho all container types và registry allowlist.

## 17. Policy-as-code và break-glass cho debug ở production

### 17.1. Mô hình các tầng kiểm soát

```mermaid
flowchart TD
    DEV["Release pipeline / operator"] --> ARTIFACT["Signed pinned images incl init/sidecars/debug"]
    ARTIFACT --> RBAC["Least-privilege API RBAC"]
    RBAC --> ADMIT["Pod Security Admission + custom policy"]
    ADMIT --> KUBE["Kubelet/runtime enforce seccomp/LSM/caps"]
    KUBE --> AUDIT["Runtime logs, API audit, metadata and drift"]
    AUDIT --> FIX["Incident response / rollback and review"]
```

Nếu CI kiểm chỉ main image nhưng webhook inject sidecar ở cluster, admission/runtime phải xác minh image được inject nữa. Nếu webhook chỉ chặn `CREATE pods` mà bỏ `UPDATE pods/ephemeralcontainers`, debug container có thể là đường bypass policy tùy admission setup.

### 17.2. Câu hỏi bắt buộc với reviewer

- **Ai** có quyền tạo ephemeral container? RBAC `patch/update pods/ephemeralcontainers` ở namespace nào?
- **Khi nào** được phép? Chỉ theo incident ticket/on-call window hay mọi lúc?
- **Image nào** được phép? Pinned digest, verified signer, SBOM/VEX và approved registry.
- **Profile nào**? Restricted phù hợp Pod/cluster, không `sysadmin` mặc định.
- **Dữ liệu nào** có thể lộ? Mounts, pod network, process output, SA token và debug logs.
- **Ai xem audit?** Caller identity, Pod UID, image digest, time, reason.
- **Khi kết thúc**? Stop session/container, bảo đảm Pod được thay thế theo remediation plan nếu cần, không xóa production Pods bừa.
- **Cơ chế rollback**? Có image/profile version được duyệt và phương án khôi phục Pod/Job/Deployment.

### 17.3. Không cấp ClusterRoleBinding rộng như workaround

Một developer báo thiếu `pods/ephemeralcontainers` ở production không phải lý do cấp `cluster-admin` hoặc mở `pods/*` trên mọi namespaces. Thay vào đó, phê duyệt tạm thời quyền hẹp qua workflow có TTL, audit và revoke sau phiên, hoặc để đội vận hành có quyền thực hiện debug và chia sẻ **sanitized findings**.

### 17.4. Audit log và bảo vệ nội dung

API audit có thể cho biết người yêu cầu, resource/subresource, verb, response và thời gian; capture request body có thể chứa env vars, paths, image references và dữ liệu nhạy cảm. Dùng audit policy/retention/access control thích hợp, không phát tán raw `kubectl debug` session transcript chứa credentials.

## 18. Secrets và ServiceAccount token xuyên cả ba loại container

### 18.1. Cấp đúng container cần dữ liệu

Secret thường được tham chiếu qua `secret` volume, `env.valueFrom.secretKeyRef` hoặc external secret store integration. Nó **không tự được mount vào mọi container** chỉ vì cùng Pod, ngoại trừ một số credentials như projected ServiceAccount token theo chính sách automount cần xem riêng. Cần review `volumeMounts`/**env** ở từng regular init, native sidecar và app, cùng các debug ephemeral mounts được thêm sau.

### 18.2. Secret trong init không an toàn chỉ vì init đã exit

```text
Init sees Secret X -> writes X to /work/config.txt -> exits 0.
App mounts /work.
Sidecar later mounts /work for logs.

Result:
  Even if Secret X volume itself was init-only,
  the copy of X left in /work can remain readable
  by app and sidecar, depending on filesystem permissions.
```

Một Secret bị “chuyển hóa” sang file trong shared volume không còn được bảo vệ chỉ bằng lifecycle của Secret mount. Thiết kế không sao chép bí mật khi không cần; nếu phải tạo file, dùng permissions/ownership hẹp, rotation và secure cleanup phù hợp.

### 18.3. Projected ServiceAccount token

Pod dùng `serviceAccountName`; token tự động được project theo cấu hình cluster/Pod/ServiceAccount. Trên nhiều hệ thống, cả containers trong Pod có thể thấy token mount mặc định nếu không chặn. Sidecar hoặc ephemeral container mới được thêm phải được xem là **actor có thể dùng API identity của Pod** nếu token/mount hoặc đường khác cho phép.

```yaml
# Pod-level snippet:
spec:
  serviceAccountName: api-runtime
  automountServiceAccountToken: false
```

Khi app không gọi Kubernetes API, tắt automount. Nếu app bắt buộc gọi API, tạo ServiceAccount chuyên biệt với RBAC tối thiểu, token audience/expiry phù hợp và kiểm projected token distribution thực tế. `automountServiceAccountToken: false` **không xóa các RBAC grants**, chỉ tránh cơ chế tự mount token tương ứng.

### 18.4. Ephemeral debug và dữ liệu nhạy cảm

Không giả định ephemeral container có thể tự động mount tất cả Secrets của app; việc thấy dữ liệu tùy spec/mount/process namespace, runtime và permissions. Nhưng debug vẫn là trust escalation về **con người và image** vì process cùng Pod có thể gửi requests tới localhost và quan sát process/volumes được cho phép. Tuyệt đối không đưa token vào `kubectl logs` hoặc gửi raw `env` tới support ticket.

### 18.5. Mẫu quyết định

| Nhu cầu | Phương án ưu tiên |
|---|---|
| Init cần verify configuration integrity | ConfigMap/immutable artifact + signature/checksum, không cần Secret |
| Init cần một-time migration credential | External short-lived identity + least privilege, rotation/approval |
| Sidecar chỉ gửi logs | Không mount API token; read-only log path |
| Sidecar proxy cần cert | Chỉ mounted cert/key cần thiết, kiểm TLS ownership và renewal |
| Ephemeral debug muốn xem health | `ps`/`ss`/sanitized logs, không đọc raw credentials |
| Operator cần API audit | Request metadata/audit policy, không dump Kubernetes Secrets |

## 19. Shared volumes, mount permissions và đường tampering

### 19.1. Init và app dùng cùng `emptyDir`

`emptyDir` tồn tại theo lifetime Pod; regular init có thể ghi files, app sau đó đọc. Lớp mount rootfs container riêng không bảo đảm files trong volume giữ integrity. Nếu init image bị compromised, attacker có thể đặt binary/config hoặc symlink mà app xử lý.

### 19.2. App mount readOnly không giải quyết producer trust

```yaml
volumes:
  - name: work
    emptyDir: {}
initContainers:
  - name: prepare
    volumeMounts:
      - name: work
        mountPath: /output
containers:
  - name: app
    volumeMounts:
      - name: work
        mountPath: /work
        readOnly: true
```

Mẫu rút gọn không chạy trực tiếp vì thiếu image fields. Hãy hỏi:

- Init ghi gì? JSON config, CA bundle, executable hay plugin?
- Dữ liệu có checksum/signature verified trước khi dùng?
- File mode/UID ownership, `fsGroup` và SELinux labels thế nào?
- Các writers khác có cùng mount không?
- App có chạy file từ writable volume như code không?
- Khi Pod bị recreate, dữ liệu tái sinh từ nguồn nào?

### 19.3. Symlink/race risk

Nếu một process có quyền ghi shared filesystem và process khác dùng đường dẫn đó cho thao tác nhạy cảm, cần cân nhắc symlink/hardlink attacks, TOCTOU, permissions và mount flags. Không dùng một shared writable directory làm nơi chứa executable/config trust root cho multiple tenants khác quyền mà không có integrity design.

### 19.4. PVC và hostPath khác `emptyDir`

PVC có lifecycle/storage backend ngoài Pod. Một init có thể làm migration thay dữ liệu lâu dài và sidecar có thể tiếp cận PV theo mounts. HostPath chứa path từ worker node, rủi ro **vượt Pod boundary**; PSS Restricted không cho hostPath. Dù image đã ký, hostPath rộng có thể làm giảm giá trị container isolation.

### 19.5. Secrets và filesystems encryption

Secret chỉ base64-encoded trong Kubernetes API, không phải encryption. Cần at-rest encryption/secret store policy, token/secret rotation, file permissions, node trust và logs sanitization. Một init sau khi dùng Secret không có nghĩa Secret đã biến mất khỏi node storage/caches/backups.

## 20. Supply-chain controls áp lên **mọi** container image

### 20.1. Inventory không được bỏ các array

Một tool chỉ đọc `.spec.containers[*].image` sẽ bỏ qua:

- `.spec.initContainers[*].image` gồm cả native sidecars.
- `.spec.ephemeralContainers[*].image` thêm sau rollout.
- Sidecar được **mutating webhook inject** ở admission.
- Image trong Job/CronJob Pod template hay workload variants.
- Artifacts mà init runtime tải về sau khi image start.

### 20.2. Pin digest và verify signer

```yaml
# Ví dụ digest placeholder; thay bằng digest thật đã được ký và verify.
initContainers:
  - name: config-verify
    image: registry.example.invalid/security/verify@sha256:<PINNED_INIT_DIGEST>
  - name: envoy-sidecar
    restartPolicy: Always
    image: registry.example.invalid/mesh/proxy@sha256:<PINNED_SIDECAR_DIGEST>
containers:
  - name: api
    image: registry.example.invalid/app/api@sha256:<PINNED_APP_DIGEST>
```

Khi thêm ephemeral, dùng image debug approved digest đã qua chữ ký/SBOM/policy; không `busybox:latest` tùy tiện trong production. Signature xác minh **đúng chủ thể ký và digest**, không đảm bảo image không có CVEs hoặc debug tool không nguy hiểm.

### 20.3. SBOM/VEX/CVE theo từng image

- Init image có package managers và network fetch tools dễ bị quên trong scan vì chỉ chạy vài giây.
- Sidecar logging/mesh thường **sống suốt Pod** và giữ network credentials.
- Debug image đa dụng có shell, `curl`/`tcpdump`/compilers, tăng tools attack surface.
- Multi-arch image có index digest và child manifest digests khác; kiểm platform thật.
- SBOM/VEX statuses cần thời gian/version/scope và remediation decision, không suppression vô điều kiện.
- Registry trust/transport/TLS/RBAC và pull credentials phải được tách theo service account/imagePullSecrets.

### 20.4. Admission và runtime drift

CI signed-image gate chỉ chạy khi pipeline tạo manifest ban đầu **không đủ** nếu sidecar được inject sau hoặc ephemeral được thêm bởi user. Đặt image verification ở admission phù hợp với cả CREATE Pod và UPDATE `pods/ephemeralcontainers`, và có kiểm thực trạng Pod/runtime sau đó.

### 20.5. Vì sao “debug đã xong” vẫn cần provenance?

Ephemeral entry và runtime audit có thể tồn tại đến khi Pod kết thúc. Nếu cần forensic, phải ghi image digest/debug session identity cùng thời điểm; image tag mutable làm khó chứng minh binary debug nào đã chạy trong sự cố.

## 21. Mẫu Pod tổng hợp: regular init, native sidecar và app

### 21.1. Mục tiêu

Thiết kế một Pod cho API đơn giản:

- Regular init chuẩn bị một file cấu hình **không chứa Secret**.
- Native sidecar chạy một tiến trình telemetry/logging và có startup gate.
- App dùng non-root UID, read-only rootfs và chỉ mount shared config read-only.
- Pod ServiceAccount token không automount.
- Mọi images pin digest và kiểm independent.
- No privileged, hostPath, hostPID/hostNetwork hoặc hostIPC.
- Dùng ResourceQuota/limits phù hợp và NetworkPolicy riêng.

### 21.2. Manifest minh họa

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: guarded-api-review
  namespace: security-lab
  labels:
    app: guarded-api
spec:
  serviceAccountName: guarded-api
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 40
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 32Mi
  initContainers:
    - name: prepare-config
      image: registry.example.invalid/lab/prepare@sha256:<INIT_DIGEST>
      command: ["/app/prepare", "--out=/work/app.json"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 300m
          memory: 128Mi

    - name: telemetry-sidecar
      image: registry.example.invalid/lab/telemetry@sha256:<SIDECAR_DIGEST>
      restartPolicy: Always
      command: ["/app/telemetry", "--health=:9090"]
      startupProbe:
        tcpSocket:
          port: 9090
        periodSeconds: 2
        failureThreshold: 15
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi

  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APP_DIGEST>
      command: ["/app/server", "--config=/etc/app/app.json"]
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: work
          mountPath: /etc/app
          readOnly: true
      readinessProbe:
        httpGet:
          path: /ready
          port: http
        periodSeconds: 5
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 200m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
```

**Đây là mẫu đọc/review, không phải ready-to-run production Pod.** Image digests là placeholders, các binaries `/app/prepare`/`/app/telemetry`/`/app/server` chưa tồn tại, cần bảo đảm app/sidecar có permissions tới volumes, health endpoints hợp lệ, namespace/ServiceAccount thực và policy hỗ trợ native sidecar. Nếu telemetry cần token/external endpoints/CA, phải thiết kế riêng, không tự mount secrets.

### 21.3. Điều nên thấy nếu triển khai bản đã chuẩn hóa vào cluster lab

1. `prepare-config` chạy trước, exit 0, ghi `/work/app.json`.
2. `telemetry-sidecar` khởi động, `startupProbe` TCP/9090 thành công.
3. `api` bắt đầu, đọc `/etc/app/app.json` read-only.
4. `telemetry-sidecar` còn chạy, `status.initContainerStatuses` ghi trạng thái Running.
5. `api` readiness quyết định phần app sẵn sàng; sidecar không có `readinessProbe` trong mẫu, nên không có separate readiness condition của nó.
6. Pod `securityContext` + container overrides phải đáp ứng PSA Restricted theo Kubernetes version.
7. Pod termination app dừng trước native sidecar theo lifecycle thiết kế.

### 21.4. Những điểm cải tiến cần review

- Tính `fsGroup` có thật sự cần không; có thể làm thay quyền volume.
- Binary `prepare` có thể ghi file dưới UID 10001 không.
- Sidecar `startupProbe` TCP connected có đủ để chứng minh telemetry hoạt động không.
- Admin/telemetry port 9090 có authentication và có được route ra Service/Ingress ngoài ý định không.
- App config có data integrity/checksum/signature không.
- `emptyDir.sizeLimit` có bị vượt dẫn tới eviction hay lỗi không.
- Có cần `readinessProbe` của sidecar hay nó vô tình làm app unavailable khi collector down.
- Spec/PSA/runtimeClass restrictions với ephemeral debug sau này.
- Resource max init+sidecar/app đã được tính đúng chưa.

## 22. Các anti-pattern ảnh hưởng toàn Pod

### 22.1. Main image đạt chuẩn nhưng helper image mở quyền

```yaml
# ANTI-PATTERN, KHÔNG TRIỂN KHAI:
initContainers:
  - name: bootstrap-everything
    image: registry.example.invalid/lab/unknown@sha256:<DIGEST>
    securityContext:
      privileged: true
    volumeMounts:
      - name: host-root
        mountPath: /host
volumes:
  - name: host-root
    hostPath:
      path: /
```

Một init chạy rồi exit không loại bỏ dấu vết node access trong lúc nó tồn tại. Nếu init privileged/hostPath, rủi ro node compromise đã xuất hiện **trước khi app chính start**. PSS Baseline/Restricted chặn nhiều trường hợp này.

### 22.2. Sidecar đặt cùng Pod nhưng trust level khác

```text
Main app:
  non-root + signed image + seccomp RuntimeDefault

Injected telemetry sidecar:
  root + hostPath + broad SA API token permissions

Result:
  Main app hardening does not neutralize sidecar privilege.
```

Cần kiểm per-container securityContexts, admission injection và actual runtime; việc main app không có quyền không làm sidecar tự mất quyền.

### 22.3. Debug profile sysadmin để chữa PermissionDenied

Nếu debug command trả `Forbidden`, đó có thể là RBAC không được cấp, PSA Restricted từ chối hoặc custom admission policy; **không dùng `--profile=sysadmin`** làm cách tránh kiểm soát. Escalation phải có incident approval, giới hạn scope và thời gian, audit.

### 22.4. Token/log leakage

Nếu init/sidecar/ephemeral in `env`, `kubectl get secret -o yaml` hoặc raw command arguments chứa keys, logs có thể được nhiều operators, log aggregators hoặc third-party support xem. Không dùng secrets thật cho labs; production phải sanitize logs và rotate credentials khi có nghi ngờ leakage.

### 22.5. Host network/port metadata không phải firewall

Sidecar và ephemeral cùng Pod network namespace có thể gọi app trên localhost hoặc mở socket mới; `containerPort` metadata không tự hạn chế port nào được bind. NetworkPolicy kiểm Pod endpoint, không tạo firewall giữa siblings. Dùng application-level auth và tách Pod nếu trust boundary khác.

## 23. Chẩn đoán regular init thất bại

### 23.1. Trình tự ưu tiên

1. Kiểm context và Namespace của Pod (tránh nhầm production).
2. `kubectl describe pod` và `initContainerStatuses`: Waiting reason?
3. Events `FailedMount`/`ErrImagePull`/`ImagePullBackOff`/`CreateContainerConfigError`/`CrashLoopBackOff`.
4. Xác nhận image digest/signer/registry network/pull Secret.
5. Kiểm `command`/`args`, file paths, UID/GID, volume mode, seccomp/LSM denials.
6. Đọc logs của **đúng init container**, xem `--previous` khi applicable.
7. Nếu init gọi dependency, kiểm timeout/DNS/egress NetworkPolicy và retry budget.
8. Tái hiện bằng dummy input trong lab sau approval, không chỉnh host firewall/PSA trực tiếp.
9. Sửa image/permissions/data preconditions, rollout versioned Pod spec.
10. Có positive init exit 0 và negative test khi source invalid bị chặn như mong đợi.

### 23.2. Triệu chứng và kết luận sơ bộ

| Symptom | Nguồn cần kiểm | Không nên làm |
|---|---|---|
| `Init:ImagePullBackOff` | Registry credentials/network/digest | Dùng registry anonymous untrusted |
| `Init:CrashLoopBackOff` | Process exit, config, permissions | Cho root/privileged ngay |
| `FailedMount` | Secret/ConfigMap/PVC refs, CSI | Mount hostPath thay thế |
| `Permission denied` | UID/GID/fsGroup/LSM/rootfs readOnly | `chmod 777` hoặc tắt SELinux |
| Init timeout external API | DNS/egress/dependency health | Mở egress Internet toàn cluster |
| App `PodInitializing` | Init chưa đạt điều kiện | Sửa readiness app vô căn cứ |
| Init success nhưng app config sai | Integrity/content/volume writes | Bỏ kiểm manifest/signature |

### 23.3. Sự cố migration/data consistency

Một DB migration init có thể chạy lại sau recreation; tuyệt đối không giả là exactly-once action. Phân biệt “Pod init failed” với “migration đã commit một nửa”; dùng idempotent schema migration, lock/transaction phù hợp và DB privileges tối thiểu, không chạy `DROP`/`ALTER` thủ công trên production để debug nếu chưa có change plan.

## 24. Chẩn đoán native sidecar startup/readiness và shutdown

### 24.1. Sidecar trong `initContainerStatuses`

Native sidecar được khai dưới `initContainers`, nên trạng thái thường xuất hiện trong `status.initContainerStatuses`, **không chỉ trong `containerStatuses`**. Những hệ thống monitoring chỉ query `.spec.containers` hoặc `.status.containerStatuses` có thể bỏ sót proxy/logging sidecar và alerts.

### 24.2. Khi startupProbe không đạt

Kubelet có thể chưa chạy regular init kế tiếp/app vì sidecar chưa đạt `started`. Kiểm image, port, `startupProbe` command/cert/config, DNS dependency và logs; không tắt probe toàn Pod theo phản xạ. Phân biệt “process started” với “functional ready”.

### 24.3. Khi readinessProbe của sidecar fail

Nếu sidecar có readinessProbe, Pod `Ready` có thể false, dẫn đến Service không chọn endpoint theo normal readiness logic. Một log shipper không sẵn sàng có nên làm API unavailable không? Quyết định theo business requirements và telemetry obligations, không copy readinessProbe mặc định cho mọi loại sidecar.

### 24.4. Khi sidecar restart độc lập

Sidecar `restartPolicy: Always` có thể restart khi process crash; app tiếp tục sống. Ứng dụng phải xử lý proxy reconnect/retry, DNS/TLS sessions và log queue. Monitoring ghi restart count/image digest, không gọi crash log-shipper mặc định là app crash.

### 24.5. Pod bị termination nhưng sidecar không flush kịp

Kiểm `terminationGracePeriodSeconds`, termination hooks, app shutdown time, sidecar reverse ordering và sink/backpressure; không kéo dài vô hạn. Đầu ra log delivery SLO có thể cần durability/ack, không chỉ lifecycle order.

## 25. Chẩn đoán ephemeral debug bị từ chối hoặc không thấy process

### 25.1. Bốn lớp kiểm

```mermaid
flowchart TD
    REQ["kubectl debug request"] --> RBAC{"Authorized pods/ephemeralcontainers?"}
    RBAC -->|"No"| DENY1["RBAC Forbidden: request scoped approval"]
    RBAC -->|"Yes"| PSA{"PSA + custom admission allow?"}
    PSA -->|"No"| DENY2["Review fields, image policy, profile"]
    PSA -->|"Yes"| KUBE{"Kubelet/runtime supports image/target?"}
    KUBE -->|"No"| DENY3["Image pull/runtime/PID target issues"]
    KUBE -->|"Yes"| PROC{"Debug process usable and authorized?"}
    PROC -->|"No"| LIMIT["UID, mounts, tool availability, process visibility"]
    PROC -->|"Yes"| EVID["Sanitized metadata, close session, audit"]
```

### 25.2. `Forbidden` không tự có nghĩa PSA

Nếu API trả `Forbidden: cannot update resource pods/ephemeralcontainers`, đó là RBAC/authz denial; nếu PSA chặn privileged/profile fields, error có thể chỉ rõ violates PodSecurity rules. Custom webhooks/image policy có message khác. Không suy nguyên nhân từ một từ `Forbidden` mà không đọc response/event hợp lệ.

### 25.3. Debug container added nhưng `ps` không thấy app

`--target` cần runtime hỗ trợ; Pod có thể không share PID namespace, app đã crash hoặc user/process permissions không cho xem. Xác minh runtime/node version, `shareProcessNamespace` spec, app status, debug container status; đừng chuyển sang hostPID/privileged để thấy PID production.

### 25.4. Debug image kéo được nhưng command fail

Image có thể không có `/bin/sh` (distroless debug image), kiến trúc không đúng node, filesystem readOnly, runAsNonRoot UID không có quyền hoặc `seccompProfile` chặn syscall tool. Dùng debug image/hardening được chuẩn bị trước, không thay sang mutable unknown public image để tiện.

### 25.5. Debug process chết không đồng nghĩa hết risk

Record ephemeral vẫn có trên Pod, audit session cần lưu; nếu Pod còn sống, lần debug sau thêm container entry khác. Thực hiện cleanup/Pod replacement theo change policy, không xóa/patch `ephemeralContainers` thủ công; review residual credentials/logs/volume writes do debug để lại.

## 26. Evidence: Pod spec, status, logs và sự khác nhau giữa chúng

### 26.1. Chỉ đọc các field cần thiết

```bash
# READ-ONLY: output không nên chứa Secret values; PodSpec có thể chứa env literals.
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" | "}{.restartPolicy}{" | "}{.image}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .spec.containers[*]}{.name}{" | "}{.image}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}{" | "}{.image}{"\n"}{end}'
```

`jsonpath` syntax phụ thuộc kubectl, escape text newline được minh họa. Không in `-o yaml` Pod từ production ra shared logs nếu metadata/env literal có secrets.

### 26.2. Status arrays

```bash
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" | "}{.state}{" | restart="}{.restartCount}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" | restart="}{.restartCount}{"\n"}{end}'

kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{range .status.ephemeralContainerStatuses[*]}{.name}{" | "}{.state}{"\n"}{end}'
```

`.state` object có thể hiển thị JSON-like output hoặc <no value> tùy fmt; khi cần chính xác, dùng JSONPath child `.state.running.startedAt`/`.state.terminated.exitCode`/`.state.waiting.reason` hoặc `kubectl describe`. Chỉ status API không chứng minh syscall profile đã enforce trong kernel.

### 26.3. Lấy logs đúng container

```bash
# READ-ONLY; logs có thể nhạy cảm, không gửi nguyên văn ra ngoài.
kubectl -n security-lab logs pod/guarded-api-review -c prepare-config
kubectl -n security-lab logs pod/guarded-api-review -c telemetry-sidecar
kubectl -n security-lab logs pod/guarded-api-review -c api
```

Khi ephemeral container có tên `debugger-xyz` trong Pod, có thể lấy log bằng `-c debugger-xyz` nếu còn, nhưng log không thay evidence interactive session commands; API audit và process metadata cần được kết hợp.

### 26.4. Events là hint, không phải nguyên nhân cuối cùng

Events có thể bị rate-limited, TTL/retention thay đổi, messages không đầy đủ; cần kiểm app logs, admission errors, runtime/cgroup/kernel logs (theo quyền) và network traces chỉ trên lab. Không gán lỗi `CrashLoopBackOff` là “Kubernetes bug” khi `exitCode=1` do app config.

## 27. Quan sát native sidecar injection và drift

### 27.1. CI template khác Pod sống

Git/Helm/Kustomize có thể khai Pod chỉ một app container, nhưng admission webhook inject mesh sidecar hoặc init helper. **Observed PodSpec** ở API sau admission có thể khác source YAML. So sánh cả template, admission mutation, Pod live spec và image digests.

### 27.2. Drift cần cảnh báo

- Image native sidecar đổi tag/digest ngoài release.
- Sidecar thêm capability `NET_ADMIN` hoặc mount Secret mới.
- Runtime proxy chuyển từ non-root sang root.
- Sidecar `startupProbe` bỏ đi, app bắt đầu trước proxy thật sẵn.
- Egress destinations của log shipper thay đổi.
- Debug ephemeral xuất hiện trên Pod production mà không incident ticket.
- ServiceAccount token automount bật trở lại do chart default.
- MutatingWebhookConfiguration match thêm namespace nhạy cảm.
- Pod ResourceQuota/scheduler effective request thay do sidecar mới.

### 27.3. Evidence gắn với rollout

```text
Release ID:
Cluster + Kubernetes version:
Namespace / Deployment / Pod UID:
Main image digest:
Regular init image digest(s):
Native sidecar image digest(s):
Injected sidecar source + webhook:
Ephemeral image digest(s) + operator identity:
PSS/PSA mode + version:
SA identity/RBAC:
CNI/NetworkPolicy and mounts:
Resource requests/limits, Pod node:
Positive/negative tests and timestamp:
Exceptions, owner, TTL:
```

### 27.4. Chính sách nên xử lý drift bằng cơ chế có rollback

Admission deny có thể ngăn image chưa ký khi rollout, nhưng remediation sidecar version không nên tự restart mass Pods production khi chưa có SLO/canary. Dùng inventory, risk prioritization, policy staged enforce, alerts và approved rollout plan.

## 28. Multi-tenancy: helper container có thể vượt phạm vi một app

### 28.1. Cùng Pod có thể khác mức tin cậy

App do team A viết, sidecar do vendor B cung cấp, init image do platform C quản lý. Một image bị compromise **trong Pod** có thể dùng chung network/certain volumes/ServiceAccount identity; không có NetworkPolicy per-container để bảo vệ app khỏi helper cùng Pod. Tách Pod hoặc node pool khi trục trust khác biệt lớn.

### 28.2. Privileged sidecar và node kernel

Container chạy privileged/hostPath/hostPID có thể làm tăng blast radius từ Pod tới node; node có thể chạy workloads thuộc Kubernetes Namespaces khác. Vì vậy một Pod có main image least-privilege nhưng helper privileged **không thể coi là isolated theo main image**.

### 28.3. Ephemeral production debugging là cross-team data access

Một Site Reliability Engineer có quyền ephemeral debug vào namespace payments có thể vào Pod với dữ liệu tài chính/process traces, dù họ không có `get secrets` trực tiếp. Phải coi debug RBAC là data-sensitive privilege, bao gồm approval, least privilege, audit and sanitized outputs.

### 28.4. Những giới hạn khác

- NetworkPolicy không tự chặn localhost siblings.
- Pod Security Admission kiểm fields nhưng không thay application auth, TLS hoặc secret manager policy.
- ResourceQuota không bảo đảm debug process không gây node pressure.
- Image signature không tự chứng minh init không tải code khác lúc runtime.
- Secret volume namespaced không bảo vệ trước node compromise.
- Sandbox runtime giảm một số kernel risks nhưng không xóa SA RBAC/volume sharing.

## 29. Quy tắc thiết kế: chọn loại container nào cho nhu cầu nào?

| Nhu cầu | Nên dùng | Tránh |
|---|---|---|
| Validate schema cấu hình trước startup | Regular init với image đã verify | Chạy validation trong privileged init |
| Chuẩn bị static assets rồi dừng | Regular init + shared readonly-at-consumer volume | Dynamic curl install không checksum |
| Proxy luôn sẵn trước app | Native sidecar với startupProbe | Regular init blocking mãi |
| Forward logs suốt app lifetime | Native sidecar hoặc platform logging agent | App sidecar giữ Job không Complete |
| Service phụ chạy cùng app, không cần startup/exit order | App-container sidecar (nếu cùng trust level) | Gộp untrusted vendor vào Pod tùy tiện |
| Job dùng log shipper tới khi main exit | Native sidecar (cluster compatible) | Container sidecar vô hạn không có stop logic |
| Debug distroless Pod đang sống | Approved ephemeral với restricted profile | Rebuild production app image có bash/curl |
| Debug cần process PID visibility | Ephemeral `--target` nếu runtime hỗ trợ | `hostPID` privileged làm đường vòng |
| Debug làm việc lâu dài, resource quotas rõ | Pod riêng trong lab/copy theo approval | Ephemeral thành permanent collector |
| Đọc host node state phục vụ IR | Approved node-level tooling dưới on-call | Developer tự `kubectl debug node` |

### 29.1. Ranh giới bảo mật đáng hỏi trước khi quyết định

- Trợ thủ cần **chạy trước** hay **song song**?
- Có thật sự cần cùng Pod/localhost không?
- Có cần ghi chung volume hay chỉ cần Service API?
- Có cần ServiceAccount token/cert/Secret không?
- Image nào chịu trách nhiệm provenance và CVE remediation?
- Khi trợ thủ crash, app nên block, restart hay degrade gracefully?
- Khi app dừng, trợ thủ cần flush bao lâu?
- Ai có thể sửa policy và audit change?
- Có cách tách trợ thủ thành hệ thống managed với trust boundary rõ hơn không?

## 30. CI/CD và admission gate bảo vệ cả ba loại

### 30.1. Kiểm tại pull request

1. Parse tất cả `spec.initContainers`, `spec.containers`, Pod templates và debug policy; phân loại `initContainers[].restartPolicy`.
2. Kiểm container images pinned digest, approved registries/signers, SBOM, vulnerability budget.
3. Kiểm per-container `securityContext`: non-root, drop ALL, no privilege escalation, seccomp.
4. Kiểm hostPath, hostNetwork, hostPID/hostIPC, volumeMounts, Secret refs và SA automount.
5. Kiểm regular init không chứa probes/lifecycle bất hợp lệ, native sidecar startup probes hợp lý.
6. Tính effective Pod requests/limits theo **các pha**, kể overhead/version.
7. Kiểm Job + infinite regular sidecar anti-pattern.
8. Kiểm egress NetworkPolicy và approved external services cho init/sidecar.
9. Review webhook injection/SA RBAC và release owner.
10. Lint PSS with policy version phù hợp, positive/negative test.

### 30.2. Kiểm tại admission

- Verify artifacts/registry/signature cho app + init + native sidecar, kể injected sidecars.
- Apply PSA Restricted/Baseline và custom policies theo Namespace.
- Match update của `pods/ephemeralcontainers` để kiểm debug image, `securityContext`, allowed namespace và actor.
- Reject unauthorized host privileges/Secret mounts, root debug profiles, tag mutation.
- Không cho user tự bỏ security labels/policy annotations hoặc tự cấp ClusterRoleBinding.
- Audit denials, tương thích deployment rollout và high availability.

### 30.3. Kiểm runtime

- So sánh Pod live images/digests với desired release.
- Quan sát `initContainerStatuses`/`containerStatuses`/`ephemeralContainerStatuses`.
- Xác thực sidecar startup/readiness/termination với chức năng app.
- Kiểm actual seccomp/LSM/caps/UID, volumes và token mounts khi có quyền.
- Theo dõi resource spikes từ ephemeral debug/sidecars, disk log growth.
- Monitor API audit cho `pods/ephemeralcontainers`, `pods/exec`, `pods/portforward`.
- Incident response khi debug image/policy unauthorized hoặc init artifact tampering.

### 30.4. Chặn thay đổi rộng ngoài ý định

Không tự áp deny-all cho mọi Namespace khi chưa có staged rollout/audit/warn, vì hiện tại có thể tồn tại trusted system Pods cần host capabilities. Dùng exemptions rất hạn chế, owner/change approval, canary trên môi trường staging rồi mới enforce các policies rộng.

## 31. Lab 1 — Phân loại container và đọc đúng trạng thái Pod

### 31.1. Mục tiêu

Chứng minh có thể nhận diện bốn container roles bằng PodSpec/status mà **không tạo Pod, không exec, không đọc Secret**. Dành cho người học chỉ có quyền `get pods` trên namespace lab hoặc dùng output mô phỏng.

### 31.2. Đề bài

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inspect-roles
  namespace: security-lab
spec:
  initContainers:
    - name: fetch-static
      image: registry.example.invalid/lab/fetch@sha256:<D1>
    - name: proxy
      image: registry.example.invalid/lab/proxy@sha256:<D2>
      restartPolicy: Always
    - name: verify
      image: registry.example.invalid/lab/check@sha256:<D3>
  containers:
    - name: web
      image: registry.example.invalid/lab/web@sha256:<D4>
    - name: metrics-legacy
      image: registry.example.invalid/lab/metrics@sha256:<D5>
```

Một incident responder sau đó được cấp quyền thêm:

```yaml
# Dữ liệu trạng thái giả, KHÔNG patch Pod bằng cách edit field này:
ephemeralContainers:
  - name: debugger-xyz
    image: registry.example.invalid/lab/debug@sha256:<D6>
    targetContainerName: web
```

### 31.3. Nhiệm vụ

1. Phân loại `fetch-static`, `proxy`, `verify`, `web`, `metrics-legacy` và `debugger-xyz`.
2. Xác định nơi tìm `proxy` status.
3. Đặt thứ tự expected startup `fetch-static` → `proxy started` → `verify exit 0` → `web/metrics-legacy`.
4. Giải thích tại sao `metrics-legacy` có thể làm Job không hoàn tất dù `web` exit 0.
5. Giải thích tại sao `debugger-xyz` không được tạo bằng việc sửa `spec.containers`.
6. Xác định vì sao tổng cộng **sáu image digests** đều cần supply-chain review.

### 31.4. Lệnh read-only nếu Pod lab đã tồn tại

```bash
kubectl config current-context
kubectl -n security-lab get pod inspect-roles -o wide
kubectl -n security-lab get pod inspect-roles \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" "}{.restartPolicy}{"\n"}{end}'
kubectl -n security-lab get pod inspect-roles \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{end}'
kubectl -n security-lab get pod inspect-roles \
  -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}{"\n"}{end}'
```

Lệnh không tạo resource. Trường `.restartPolicy` trống với regular init theo ví dụ là bình thường; không suy nó là native sidecar.

### 31.5. Đáp án

| Container | Role | Status array |
|---|---|---|
| `fetch-static` | Regular init | `initContainerStatuses` |
| `proxy` | Native sidecar | `initContainerStatuses` |
| `verify` | Regular init | `initContainerStatuses` |
| `web` | App | `containerStatuses` |
| `metrics-legacy` | Sidecar kiểu app | `containerStatuses` |
| `debugger-xyz` | Ephemeral | `ephemeralContainerStatuses` |

### 31.6. Tiêu chí đạt

- Đúng cả sáu roles/status arrays và các trạng thái sequencing.
- Không nhầm native sidecar với app container chỉ vì process còn sống.
- Nêu đúng ít nhất ba dữ liệu an toàn cần ghi: Pod UID, image digests, restart counts, Node, timestamps.
- Nếu cluster trả Forbidden khi `get pod`, report quyền hiện tại và dùng tabletop; không xin quyền rộng.

## 32. Lab 2 — Regular init chuẩn bị dữ liệu không bí mật rồi dừng

### 32.1. Mục tiêu và cách triển khai

Đọc thiết kế regular init viết file JSON vào `emptyDir`, app mount readOnly để sử dụng. Lab có thể làm hoàn toàn trên giấy; tùy chọn chạy trên **cluster sandbox** với Namespace `security-lab`, images đã pin digest thật và quyền tạo Pod được cấp. Không dùng production Secrets hoặc DB migrations thật.

### 32.2. Manifest thiết kế

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-config-lab
  namespace: security-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: config
      emptyDir:
        sizeLimit: 8Mi
  initContainers:
    - name: write-dummy-config
      image: registry.example.invalid/lab/shell@sha256:<APPROVED_DIGEST>
      command:
        - sh
        - -c
        - 'printf "%s\n" "{\"mode\":\"lab\",\"secret\":false}" > /config/app.json'
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: config
          mountPath: /config
  containers:
    - name: verify-config
      image: registry.example.invalid/lab/shell@sha256:<APPROVED_DIGEST>
      command:
        - sh
        - -c
        - 'test -r /config/app.json && grep -q "mode" /config/app.json'
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: config
          mountPath: /config
          readOnly: true
```

**Không chạy nguyên văn**: digest giả, image shell có thể không tồn tại hoặc không phù hợp UID/PSA. `sh`/`grep` cần được xác nhận trong image lab. `printf` dùng dữ liệu giả, không lấy Secret. Khối manifest minh họa field/security semantics, không là production workload.

### 32.3. Positive/negative tests

| Test | Expected |
|---|---|
| Init có quyền ghi volume và binary tồn tại | Exit 0; app bắt đầu |
| App đọc `/config/app.json` | Thành công nếu file đúng quyền |
| App ghi lại file qua readOnly mount | Deny/EROFS, tùy app action |
| Init command exit 1 | App không start, Pod thất bại theo restartPolicy Never |
| Bỏ volumeMount init | Init không ghi được path đúng; fail |
| Init tạo config nhưng sai schema | App validation phải fail, không tự “PASS vì exit 0” |
| Init image digest chưa approved | CI/admission phải deny theo chính sách riêng |
| Init thêm `privileged: true` | PSA Restricted phải reject |

### 32.4. Report

```text
Cluster/version and namespace (or tabletop):
Init image digest + signer:
App image digest + signer:
Init exit code / status:
App startup status:
Mount modes and UID/GID:
Dummy config contents (non-secret only):
Positive test:
Negative test:
Observed policy denial (if any):
Cleanup/rollback action if lab created Pod:
```

### 32.5. Tiêu chí đạt

Chứng minh có một **dòng dữ liệu một chiều** từ regular init → shared volume → app, và nhận diện được những điều init exit 0 không chứng minh (provenance, integrity, permissions). Không dùng `chmod 777` hoặc privileged để giải quyết lỗi permission.

## 33. Lab 3 — Native sidecar startupProbe và app readiness

### 33.1. Bài toán

Một API phụ thuộc proxy TCP/15001 phải sẵn trước khi app bắt đầu. Logging sidecar cũng cần theo sát app đến khi app dừng. Team chọn native sidecar thay regular app container.

### 33.2. Snippet để phân tích

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: native-sidecar-lab
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: proxy
      image: registry.example.invalid/lab/proxy@sha256:<APPROVED_DIGEST>
      restartPolicy: Always
      startupProbe:
        tcpSocket:
          port: 15001
        periodSeconds: 2
        failureThreshold: 20
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST2>
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Còn thiếu image digest thật, app/sidecar binary config, `runAsUser`/`runAsGroup` theo image, resource requests, volume mounts, network policy và testcase environment. **Không apply nguyên văn.**

### 33.3. Nhiệm vụ

1. `proxy` có ở `spec.initContainers` nhưng exit không kết thúc ngay? Vì `restartPolicy: Always`.
2. App bắt đầu khi nào? Sau `proxy` đạt `started` qua successful startupProbe và các regular init khác nếu có.
3. Nếu TCP listener mở nhưng proxy chưa load upstream rules, startupProbe đã bảo đảm business readiness chưa? **Chưa**.
4. Nếu proxy bị crash sau khi app bắt đầu, app có tự restart không? Không nhất thiết; xử lý retry/reconnect và readiness phù hợp.
5. Nếu thêm `readinessProbe` cho proxy và nó FAIL, Pod Ready bị ảnh hưởng thế nào? Có thể false, tùy desired dependency.
6. Khi Pod dừng, ai được dừng trước? App trước, native sidecar sau theo documented ordering.
7. Nếu sidecar `SIGKILL` vì hết grace period, exit code khác 0 có mặc nhiên security incident không? Không.
8. Nếu copy `startupProbe` sang regular init không `restartPolicy: Always`, spec có hợp lệ không? Không theo regular init probe constraints.

### 33.4. Bảng kiểm

| Trạng thái | Expected |
|---|---|
| Proxy image pull fail | App chưa start |
| Proxy running nhưng startupProbe fail | Init gate chưa qua |
| StartupProbe PASS | Cho phép init tiếp theo/app startup |
| API readiness fail | Pod có thể chưa Ready dù app process sống |
| Proxy readiness fail (nếu có) | Pod readiness có thể fail |
| Proxy crash sau app start | Sidecar restart theo native lifecycle |
| Pod deletion | Graceful app stop, sau đó sidecar reverse order |
| Proxy dùng unauthorized image | Admission gate phải deny |

### 33.5. Tiêu chí đạt

Người học phân biệt rõ **startup gating / readiness / liveness / termination** với container role, ghi được ba negative cases và không đòi privileged hoặc Unconfined để làm sidecar start.

## 34. Lab 4 — Job với sidecar: vì sao batch task không Complete?

### 34.1. Tình huống

Một Job thực hiện batch task trong 20 giây, đã exit 0. Tuy nhiên một logging process trong Pod chạy vòng lặp mãi.

Hai thiết kế:

**Thiết kế A — app-container sidecar:**

```yaml
# Trích đoạn:
spec:
  restartPolicy: Never
  containers:
    - name: batch
      image: registry.example.invalid/lab/batch@sha256:<D1>
    - name: log-tailer
      image: registry.example.invalid/lab/log@sha256:<D2>
      command: ["/app/tail-forever"]
```

**Thiết kế B — native sidecar:**

```yaml
# Trích đoạn:
spec:
  restartPolicy: Never
  initContainers:
    - name: log-tailer
      restartPolicy: Always
      image: registry.example.invalid/lab/log@sha256:<D2>
      command: ["/app/tail-forever"]
  containers:
    - name: batch
      image: registry.example.invalid/lab/batch@sha256:<D1>
```

Cả hai snippets thiếu Pod metadata/Job wrapper và digests thật, chỉ để comparison.

### 34.2. Bảng dự đoán

| Quan sát | Thiết kế A | Thiết kế B |
|---|---|---|
| Log tailer vẫn chạy sau main exit 0 | Có | Có thể còn trong shutdown |
| Pod Job Complete phụ thuộc tailer exit? | Có thể bị giữ vì app container chưa hoàn tất | Native sidecar không chặn Job completion |
| Startup ordering được đảm bảo như init? | Không | Có theo native sidecar |
| Logs có thể mất nếu sidecar bị SIGKILL? | Có | Có |
| Sidecar có probes? | Có như app | Có native sidecar |
| Mọi image cần signed/scan? | Có | Có |
| Resource requests tính cùng app phase? | Có | Có; native còn ảnh hưởng init-phase peak |

### 34.3. Câu hỏi điều tra

1. Job status `active: 1` lâu bất thường nhưng batch process đã exited 0. Cần xem container nào còn chạy?
2. Đổi regular sidecar sang native có sửa tất cả log delivery issues không? Không, vẫn có buffer/ack/flush.
3. Nếu job được tạo trên cluster trước hỗ trợ SidecarContainers, thiết kế B có được hỗ trợ không? Phải kiểm version/feature.
4. Nếu native sidecar image pull lỗi, batch có chạy không? Không vì sidecar chưa đạt started.
5. Pod `restartPolicy: Never` có ngăn native sidecar restart không? Native sidecar có own `restartPolicy: Always`, semantics khác.
6. Cần thu statuses từ array nào cho native sidecar? `initContainerStatuses`.
7. Thời gian termination grace period ảnh hưởng gì? Tính tới sidecar flush.
8. Có nên tăng `activeDeadlineSeconds` vô hạn để giải quyết? Không.

### 34.4. Report mẫu

```text
Job template type A/B:
Cluster version and SidecarContainers support:
Batch exit code:
Log tailer actual state:
Job condition Complete:
Pod condition/phase:
Termination grace period:
Risk of lost logs:
Positive and negative tests:
Decision and rollback:
```

### 34.5. Tiêu chí đạt

Giải thích đúng vì sao Job thường không hoàn thành với sidecar kiểu app, cách native sidecar giải quyết **lifecycle**, và những rủi ro log integrity vẫn còn. Không tạo Job/đẩy image vào production chỉ để kiểm thử.

## 35. Lab 5 — Tính tài nguyên Pod với regular init và native sidecar

### 35.1. Mục tiêu

Không dựa vào trực giác “init đã xong nên không tính memory” khi native sidecar tiếp tục chạy. Dùng bảng resource requests và công thức effective Pod requests; lab **không tạo workload**.

### 35.2. Giả định các containers

Thứ tự `initContainers[]` và resources:

```text
1. migrate (regular init):
     CPU=500m, Memory=512Mi
     Must exit 0.

2. proxy (native sidecar):
     CPU=100m, Memory=128Mi
     restartPolicy=Always.

3. verify (regular init):
     CPU=300m, Memory=256Mi
     Runs while proxy remains running.

spec.containers:
  api:     CPU=400m, Memory=384Mi
  metrics: CPU=100m, Memory=128Mi
```

Không có Pod overhead hay Pod-level resource spec trong giả định.

### 35.3. Hãy tự tính trước khi xem đáp án

| Pha | CPU cần đồng thời | Memory cần đồng thời |
|---|---:|---:|
| migrate | ? | ? |
| proxy + verify | ? | ? |
| app phase proxy + api + metrics | ? | ? |
| Effective Pod request | ? | ? |

### 35.4. Đáp án

| Pha | CPU | Memory |
|---|---:|---:|
| migrate | 500m | 512Mi |
| proxy + verify | 100m + 300m = 400m | 128Mi + 256Mi = 384Mi |
| app phase | 100m + 400m + 100m = 600m | 128Mi + 384Mi + 128Mi = 640Mi |
| Effective Pod request | max(500,400,600)=**600m** | max(512,384,640)=**640Mi** |

Đây là resource **request** theo simplified Kubernetes effective phase model, không tự là runtime limit hay usage. Scheduler/quota/overhead và Pod-level resources phải được đánh giá theo Kubernetes version đang chạy.

### 35.5. Negative variations

1. Nếu proxy request CPU từ 100m lên 500m, app phase CPU thành **1000m** và peak init proxy+verify **800m**; effective là 1000m, không thể bỏ proxy.
2. Nếu migrate Memory thành 2048Mi, effective memory là 2048Mi dù app phase chỉ 640Mi.
3. Nếu chuyển proxy lên đầu `initContainers[]`, migrate chạy đồng thời proxy, peak initialization thay đổi.
4. Nếu thêm ephemeral debug process, có được `resources.requests.memory` trong ephemeral spec để scheduler re-place Pod không? **Không** theo supported fields.
5. Nếu Pod resources limit thấp nhưng debug dùng nhiều memory, có thể bị OOM/node pressure không? **Có**, phụ thuộc cgroup/runtime, không phải miễn phí.

### 35.6. Bằng chứng khi có cluster lab được cấp quyền

```bash
# READ-ONLY
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{.spec.initContainers[*].resources}{"\n"}'
kubectl -n security-lab get pod guarded-api-review \
  -o jsonpath='{.spec.containers[*].resources}{"\n"}'
kubectl -n security-lab describe pod guarded-api-review
```

**Tiêu chí đạt:** tính đúng hai pha, phân biệt requests/limits/usage và nêu ít nhất một rủi ro scheduling từ sidecar.

## 36. Lab 6 — RBAC: ai được thêm ephemeral container?

### 36.1. Bối cảnh

Namespace `security-lab` có các vai trò giả:

- `developer`: xem Pod, Deployment logs nhưng **không** thêm ephemeral.
- `release-bot`: tạo và cập nhật Deployment theo namespace, **không** ephemeral debugging.
- `approved-debugger`: quyền hẹp tới `pods/ephemeralcontainers` trong security-lab, chỉ theo ticket.
- `cluster-admin`: có nhiều quyền, không nên là cách vận hành debug thông thường.

### 36.2. So sánh các requests

| Request | Resource | Developer expected | Approved debugger expected |
|---|---|---|---|
| `get pods` | `pods` | ALLOW | ALLOW |
| `get pods/log` | `pods/log` | Có thể ALLOW | Tùy Role |
| `patch pods` | `pods` | Không đủ để thêm ephemeral | Không đủ theo API |
| `patch pods/ephemeralcontainers` | `pods/ephemeralcontainers` | DENY | ALLOW |
| `update pods/ephemeralcontainers` | `pods/ephemeralcontainers` | DENY | ALLOW |
| `create pods` | `pods` | Theo project policy | Không cần cho ephemeral |
| `create pods/exec` | `pods/exec` | Theo project policy | Không tự được grant |
| `create pods/portforward` | `pods/portforward` | Theo project policy | Không tự được grant |
| `patch clusterrolebindings` | Cluster-scoped RBAC | DENY | DENY |

Expected chỉ đúng khi roles/bindings **không có grants khác**. Kubernetes RBAC rules là union: một ClusterRoleBinding khác có thể làm kết quả thay đổi.

### 36.3. Role review fragment

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: approved-debugger
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/ephemeralcontainers"]
    verbs: ["patch", "update"]
```

Chỉ có Role object chưa tự cấp quyền; cần RoleBinding explicit subject, ownership và time-bound authorization. Không tự tạo ClusterRoleBinding toàn cluster để phục vụ một incident.

### 36.4. Kiểm quyền hiện tại (read-only)

```bash
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i patch pods/ephemeralcontainers
kubectl -n security-lab auth can-i update pods/ephemeralcontainers
kubectl -n security-lab auth can-i create pods
kubectl -n security-lab auth can-i create pods/exec
```

Các queries kiểm **người đang đăng nhập**, không phải roles giả. Nếu cần kiểm ServiceAccount khác, phải có impersonation quyền hợp pháp hoặc admin export sanitized RBAC matrix; không mượn token người khác.

### 36.5. Negative test an toàn

Một người không có permission có thể **chỉ hỏi `auth can-i`**, ghi expected DENY. Không cần thực sự gọi `kubectl debug` vào production để chứng minh thiếu quyền; một attempted request cũng có thể ghi audit/ảnh hưởng process nếu RBAC misconfigured.

### 36.6. Báo cáo

```text
Cluster/context/namespace:
Current principal:
Intended roles/bindings:
Allowed API verbs:
Denied API verbs:
Need for ephemeral debugging:
Allowed debug image/profiles:
Approval/ticket and expiry:
Audit evidence and owner:
```

**Tiêu chí đạt:** nêu đúng `pods/ephemeralcontainers` là subresource riêng, không nhầm `get pods`/`pods/exec`/`patch pods`, và không chủ động tạo privileged debug access.

## 37. Lab 7 — PSA Restricted và admission có thực kiểm ephemeral không?

### 37.1. Mục tiêu

Đánh giá chính sách admission khi một user có quyền RBAC phù hợp nhưng đề xuất thêm debug image chưa được duyệt hoặc `securityContext` trái PSS. Lab **tabletop là mặc định**, không chèn process vào production Pod.

### 37.2. Namespace giả định

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Cluster giả định: Kubernetes có PSS/PSA hỗ trợ; chủ thể đã được cấp `update pods/ephemeralcontainers` hẹp; namespace không exempt. Một custom image admission webhook kiểm `spec.containers` và `spec.initContainers` nhưng **quên `spec.ephemeralContainers`**.

### 37.3. Danh sách cấu hình debug phải phân loại

| Trường hợp | PSA Restricted expected | Custom image policy expected nếu chỉ xem hai arrays |
|---|---|---|
| Non-root, drop ALL, seccomp RuntimeDefault, signed debug image | Có thể PASS | Bỏ qua nếu webhook không xét ephemeral |
| `privileged: true` | DENY | Không thể dựa webhook để bảo vệ |
| `allowPrivilegeEscalation: true` | DENY | Không biết nếu không xét field |
| `capabilities.add: [SYS_ADMIN]` | DENY | Không đủ nếu webhook kiểm image only |
| `seccompProfile: Unconfined` | DENY | Không bảo đảm |
| `runAsUser: 0` | DENY | Không bảo đảm |
| Image debug từ unauthorized registry, otherwise Restricted | PSS có thể PASS | **Policy bypass** nếu custom webhook quên ephemeral |
| `ports: [{containerPort: 9999}]` | API validation reject | Admission phụ không cần bắt thay API |
| `resources: {requests: {cpu: "1"}}` | API validation reject | Không hỗ trợ ephemeral request field |
| Ephemeral added qua `kubectl edit` | Không được theo API update semantics | Phải dùng subresource |
| `kubectl debug --profile=sysadmin` | Thường fail PSS Restricted | Không dùng làm bypass |

### 37.4. Hai layers độc lập

- **PSA/PSS**: kiểm constraints bảo mật Pod, **bao gồm ephemeral** theo fields tương ứng.
- **Custom policy/registry verification**: phải match `pods/ephemeralcontainers`/update và kiểm **image provenance** của ephemeral, ngoài app/init/native sidecars.

Một debug container có `runAsNonRoot` và `RuntimeDefault` vẫn có thể là image không trust, có shell/network clients và tiếp cận data nhạy cảm theo Pod trust boundary. PSS hợp lệ **không đủ** để nói debug safe.

### 37.5. Viết rule logic bằng pseudocode, không áp production

```text
ON Pod CREATE:
    CHECK spec.containers[*].image
    CHECK spec.initContainers[*].image
    CHECK every applicable container securityContext

ON pods/ephemeralcontainers UPDATE:
    CHECK newly proposed spec.ephemeralContainers[*].image
    REQUIRE approved digest and signer
    REQUIRE permitted profile/securityContext
    REQUIRE namespace + actor + ticket ownership

IN BOTH:
    DO NOT allow privileged/hostPath/unconfined exceptions by default
    record denial without leaking tokens
```

Một admission webhook thực có thể nhận cả full object/current state, cần phân biệt old vs new list, subresource match rules, failures/retries và dry-run. Pseudocode không thay kiểm engine-specific schema.

### 37.6. Câu hỏi

1. `warn: restricted` có từ chối requests không? Không.
2. `enforce: restricted` có từ chối ephemeral privileged không? Có nếu không exempt và policy áp.
3. PSA có xác minh image Cosign signature không? Không.
4. Admission webhook không match subresource có thể bỏ lọt gì? Debug image/profiles.
5. Vì sao một image signed vẫn cần RBAC? Signature không quyết định ai được inject process.
6. `kubectl debug --profile=restricted` có là bằng chứng kernel enforcing không? Chưa, cần effective state.
7. Một user có `pods/ephemeralcontainers` nhưng không `pods/exec` có thể thêm debug process không? Có theo quyền subresource.
8. Nếu custom webhook fail-open, rủi ro gì? Image policy có thể không được thực thi khi webhook lỗi.

**Tiêu chí đạt:** phân biệt API field validation, RBAC, PSA, custom provenance admission và runtime kernel enforcement; không sử dụng một lớp thay cho tất cả.

## 38. Lab 8 — Incident tabletop: ephemeral debug image mở đường tới dữ liệu nhạy cảm

### 38.1. Bối cảnh

Một Pod `payments-api` sản xuất được triển khai từ main image đã ký với:

```text
Main app:
  non-root UID 10001
  read-only rootfs
  seccomp RuntimeDefault
  ServiceAccount payments-runtime (get one ConfigMap only)
  app listener 127.0.0.1:8080 for admin health

Regular init:
  validates configuration and exits 0

Native sidecar:
  log forwarder, read-only access to shared log volume
  no need for Kubernetes API

Ephemeral:
  should only be used during approved incidents
```

Trong một ca sự cố:

```text
09:00 Pod deployment healthy.
09:15 Alert: application returns 500s.
09:20 Operator opens ticket INC-123.
09:25 A user with broad pods/ephemeralcontainers rights attempts debug.
09:26 Custom webhook checks spec.containers only.
09:27 Debug image with mutable tag is added to the running Pod.
09:30 Debug tool accesses localhost health and process metadata.
09:35 An audit event reveals unexpected cluster external egress.
09:40 Security team starts incident triage.
```

Đây là **tình huống giả**, không thực hiện xâm nhập, egress scanning hoặc Secret extraction.

### 38.2. Sơ đồ phân nhánh điều tra

```mermaid
flowchart TD
    ALERT["Unauthorized ephemeral debug seen"] --> ACTOR["Identify API user/RBAC/ticket"]
    ACTOR --> IMAGE["Resolve debug image digest + signer"]
    IMAGE --> POD["Inspect Pod network/mounts/SA rights"]
    POD --> LOGS["Audit/debug session + egress metadata"]
    LOGS --> IMPACT{"Any evidence of Secret/data exposure?"}
    IMPACT -->|"Confirmed"| IR["Contain, scope credentials, notify and rotate as needed"]
    IMPACT -->|"Unknown"| INVEST["Preserve evidence and investigate"]
    IMPACT -->|"No"| FIX["Fix policy and authorize future debug paths"]
    IR --> FIX
    INVEST --> FIX
    FIX --> TEST["RBAC, PSA, admission, image and network tests"]
    TEST --> MON["Monitor reoccurrence and close with owner"]
```

### 38.3. Hướng điều tra theo layers

1. **API:** `user`, `verb`, `resource: pods`, `subresource: ephemeralcontainers`, timestamp, request result.
2. **RBAC:** Ai cấp `patch/update pods/ephemeralcontainers`, phạm vi namespace/expiry?
3. **Admission:** Custom webhook có match UPDATE subresource không, failurePolicy/availability ra sao?
4. **Image trust:** Digest thực, signer, SBOM, vulnerabilities, mutable tag resolution, registry.
5. **Pod process:** Ephemeral `targetContainerName`, process namespace visibility, effective UID/caps/seccomp/LSM.
6. **Shared assets:** Pod localhost endpoints, mounted volumes, projected credentials, external network paths.
7. **Business impact:** Đã có evidence đọc Secret/payment data chưa? Hay chỉ có metadata?
8. **CNI/runtime:** NetworkPolicy, egress destinations, node/cloud audit.
9. **Containment:** Ngừng session/Pod replace theo IR approval, tránh xóa logs/snapshots trước khi capture.
10. **Remediation:** Cấp RBAC hẹp, update webhook, yêu cầu pinned signed debug images, Restricted profile.
11. **Recovery:** Test allow approved debug trên sandbox và deny unknown image/privileged.
12. **Closure:** Ghi root cause/unknowns, owner, TTL, monitoring.

### 38.4. Ma trận expected

| Finding | Ý nghĩa | Phản ứng đúng |
|---|---|---|
| Unknown debug image đã được chạy | Provenance gap confirmed | Điều tra image/behavior và chặn lại |
| Ephemeral entry không nằm trong Git | Có thể bình thường vì runtime debug | Audit ai thêm, lý do |
| `get secrets=no` với debug user | Chỉ một phần của access review | Kiểm Pod localhost/volumes/token |
| Debugger thấy app PID | Process visibility khả dụng | Không suy đã đọc memory/credentials |
| External egress flow | Có route/network event | Điều tra authorized vs exfil |
| PSA Restricted PASS | Fields đạt PSS | Không chứng minh image signer đúng |
| Webhook quên subresource | Admission coverage gap | Sửa match rules & tests |
| Main app image signed | Artifact trust của app | Không chứng minh debug image trusted |
| Node có app và debugger | Cùng Pod/node | Không mặc nhiên node compromise |
| Debug container đã exit | Phiên process kết thúc | Audit, possible volume changes và record vẫn cần |

### 38.5. Báo cáo nộp bài

```text
Incident ID / UTC timeline:
Cluster/context/namespace:
Affected Pod UID and node:
Main/init/native sidecar image digests:
Ephemeral image actual digest + registry + signer:
Debug operator identity and RoleBinding:
Admission chain + PSA mode/exemptions:
Debug profile and securityContext:
Process namespace target:
Mounted volumes, token exposure risk:
Network/localhost/egress observations:
Evidence confirmed / suspected / unknown:
Containment and evidence preservation:
Credential rotation decision:
Updated policy/RBAC and regression tests:
Remaining gaps + owner + follow-up date:
```

### 38.6. Tiêu chí đạt

Không coi một phiên debug là benign chỉ vì “để xử lý sự cố”; không coi nó là exfiltration đã xác nhận nếu thiếu evidence. Kết luận được hỗ trợ bởi audit, image digest, permission, network và runtime evidence; có fix ngăn chèn debug image trái phép mà không bắt đội vận hành tắt Pod Security/LSM.

## 39. Checklist đánh giá init, sidecar và ephemeral trước production

### 39.1. Định danh và inventory

- [ ] Đã xác định cluster context, Kubernetes server version, namespace và owner của Pod.
- [ ] Đã phân loại mọi container thành regular init, native sidecar, app-container sidecar, app hoặc ephemeral.
- [ ] Đã inventory **đầy đủ** `spec.containers`, `spec.initContainers` và `spec.ephemeralContainers`.
- [ ] Đã kiểm injected sidecars từ mutating admission, không chỉ Helm/Git manifest.
- [ ] Đã ghi image index/child manifest digest, signer/provenance, SBOM/CVEs của **từng image**.
- [ ] Không có image tag mutable, registry không được duyệt hoặc tools debug trái nguồn.
- [ ] Không có init command tải và thực thi binary chưa verify từ Internet lúc runtime.
- [ ] Đã xác định các native sidecar dùng `restartPolicy: Always` theo cluster version hỗ trợ.
- [ ] Đã định danh tài nguyên/credentials/volumes mà mỗi container thấy.
- [ ] Đã ghi initial release, runtime mutations/debug sessions và owner/time.

### 39.2. Regular init

- [ ] Regular init chỉ làm việc hữu hạn rồi exit 0.
- [ ] Lệnh init có timeout, retry/backoff và idempotency khi có side effects.
- [ ] Không làm network calls tới nguồn không tin hoặc thiếu TLS/checksum/signature.
- [ ] Regular init không khai probes/lifecycle fields không hỗ trợ.
- [ ] Không có privileged, hostPath hoặc quyền node rộng chỉ để chuẩn bị file.
- [ ] UID/GID/capabilities/seccomp/LSM của regular init được harden riêng.
- [ ] Writable shared volume có owner/mode và path mục tiêu chính xác.
- [ ] File init tạo được validate integrity trước khi app đọc/chạy.
- [ ] Không sao chép raw Secret vào shared world-readable volume.
- [ ] Read-only mount phía app không bị nhầm là nguồn data không thể sửa.
- [ ] Init image/command/release được pin, không thay ngoài CI review.
- [ ] Kiểm `Init:CrashLoopBackOff`/`FailedMount`/`ErrImagePull` bằng evidence, không mở quyền ngay.
- [ ] Có positive init success test và negative invalid-input test.
- [ ] Nếu init thực hiện schema migration, có lock/transaction/rollback và DB permissions hẹp.

### 39.3. Native sidecar và sidecar kiểu app

- [ ] Đã phân biệt sidecar ở `spec.containers` và `spec.initContainers`.
- [ ] Native sidecar có `restartPolicy: Always` đúng vị trí/syntax.
- [ ] Cluster/server/kubelet support native SidecarContainers version được kiểm.
- [ ] Native sidecar có `startupProbe` phản ánh dependency cần có, khi startup ordering thực sự cần.
- [ ] Không coi `started=true` là luôn business-ready.
- [ ] Nếu `readinessProbe` sidecar được khai, tác động tới Pod Ready/Service endpoint đã được xét.
- [ ] Khi sidecar crash/restart, main app xử lý reconnect và degrade gracefully.
- [ ] Khi Job kết thúc, native sidecar không giữ Job Completion ngoài ý định.
- [ ] Sidecar app-container chạy lâu có stop signaling nếu dùng trong Job.
- [ ] Thứ tự shutdown app trước, native sidecar sau được test với grace period hợp lý.
- [ ] Logging buffer/flush/ack bảo vệ log delivery, không chỉ dựa vào order.
- [ ] Mọi sidecar có resource requests/limits hợp lý, kể CPU/memory hiệu lực qua init/app phases.
- [ ] Sidecar không có Pod SA token/Secret mounts nếu không cần.
- [ ] Sidecar chỉ có read-only log volume khi chức năng chỉ đọc; không ghi app executable paths.
- [ ] Sidecar localhost admin interfaces cần auth/disabled, vì sibling có thể gọi.
- [ ] Không cố dùng NetworkPolicy để chặn sidecar và app trong cùng Pod.
- [ ] Sidecar image CVEs/signer được review riêng, kể trường hợp webhook inject.

### 39.4. Ephemeral và quy trình debug

- [ ] Chỉ cấp `pods/ephemeralcontainers` cho on-call/approved responders theo Namespace.
- [ ] Không coi `get pods`/`patch pods`/`pods/exec` tương đương quyền add ephemeral.
- [ ] Đã xác nhận user/ticket/purpose/time window của debug session.
- [ ] Image debug pin digest và verified provenance, không dùng mutable `latest`.
- [ ] Dùng `--profile=restricted` khi cần và khi image/Pod hỗ trợ; không mặc định `sysadmin`.
- [ ] PSA PSS checks áp lên `ephemeralContainers` theo cluster version.
- [ ] Custom admission webhook match `pods/ephemeralcontainers` UPDATE và kiểm image/securityContext.
- [ ] Không cấu hình invalid ephemeral fields: `ports`, `resources`, probes/lifecycle.
- [ ] Không xem ephemeral container là application service hoặc long-running collector.
- [ ] `--target` dùng khi runtime hỗ trợ, không suy “ps trống” đồng nghĩa app không chạy.
- [ ] Không bật hostPID/privileged để xem processes production nếu chưa có emergency approval.
- [ ] Không đọc raw `/proc/<pid>/environ`, Secrets hay kubeconfig thật khi làm lab.
- [ ] Không dùng `kubectl debug node` trên production như tiện ích thông thường.
- [ ] Có audit của update subresource, caller, image digest, Pod UID và time.
- [ ] Sau debug, đánh giá residual files/volume changes/token/network, cleanup theo IR change policy.
- [ ] Không giả có thể xóa/sửa ephemeral entry qua `kubectl edit` sau khi thêm.
- [ ] Không tự replace/delete production Pod khi còn cần forensic evidence.
- [ ] Đánh giá CPU/memory pressure do ephemeral process không có resources declarations riêng.

### 39.5. Cơ chế cô lập và secrets

- [ ] Main/regular init/native sidecar/ephemeral đều có review per-container `securityContext`.
- [ ] Non-root/`allowPrivilegeEscalation:false`/drop ALL/seccomp/LSM được áp trên nơi cần.
- [ ] Không có `privileged: true` hoặc hostPath/runtimesocket trừ approved platform workload.
- [ ] Pod `serviceAccountName` và RBAC được giới hạn đúng chức năng.
- [ ] `automountServiceAccountToken:false` khi Pod không cần Kubernetes API.
- [ ] Token/Secret mounts theo container được kiểm, không suy toàn Pod có cùng filesystem.
- [ ] NetworkPolicy/CNI áp lên Pod endpoints; application auth giữa siblings nếu cần.
- [ ] Sidecar/ephemeral không được route tới admin TCP port theo logic “chỉ localhost là kín”.
- [ ] Volumes/PVC/CSI mount modes, ownership, labels, fsGroup được đánh giá.
- [ ] Có storage encryption/rotation/retention policies cho credentials nhạy cảm.
- [ ] Có provenance/allowlist cho runtime native plugins init tải hoặc app nạp.
- [ ] Không in credentials/process env vào logs/CI/support tickets.

### 39.6. CI, admission và runtime proof

- [ ] CI lint cả ba arrays container specs và các Pod templates khác.
- [ ] Admission verify image digest/signature/registry cho cả injected sidecars và ephemeral.
- [ ] Có positive/negative tests cho denied privileged/unknown debug image.
- [ ] Có policy staged `warn`/`audit`/`enforce` và version được pin/hiểu rõ.
- [ ] RBAC Role/RoleBinding/ClusterRoleBinding không cấp wildcard debug toàn cluster.
- [ ] Không để tenant thay security labels hoặc webhook match rules.
- [ ] API audit lưu subresource UPDATE và identity, không lộ raw secrets.
- [ ] Monitoring xem `initContainerStatuses`, `containerStatuses`, `ephemeralContainerStatuses`.
- [ ] Tính effective Pod requests/limits theo pha init/native sidecar/app, có Pod overhead.
- [ ] Runtime kiểm process effective UID/caps/seccomp/LSM, không chỉ YAML.
- [ ] Quan sát sidecar restartCount/startupProbe/readiness và Job completion condition.
- [ ] Mọi test có source/target, expected/actual, UTC time và owner.
- [ ] Có canary/rollback nếu thay policy ảnh hưởng system workloads.
- [ ] Incident runbook xử lý unauthorized debug image, Secret leakage và node lateral movement.
- [ ] Exceptions có scope nhỏ, TTL, approval, audit và kế hoạch đóng.
- [ ] Không tuyên bố an toàn chỉ vì main image đã được ký và `Ready=true`.

## 40. Những ngộ nhận phổ biến cần sửa

| Nhận định sai | Thực tế |
|---|---|
| “Init container luôn chạy song song app.” | Regular init hoàn tất trước app; native sidecar là ngoại lệ restartable. |
| “Mọi `initContainers[]` đều phải exit 0 trước app.” | Native sidecar `restartPolicy: Always` cần started, không cần exit 0. |
| “`restartPolicy: Always` ở Pod làm mọi init thành sidecar.” | Native sidecar dùng field per-init-container. |
| “Sidecar chỉ có thể nằm trong `spec.containers`.” | Native sidecar ở `spec.initContainers` với restartPolicy Always. |
| “`initContainers` có startupProbe nghĩa regular init hợp lệ.” | Regular init không hỗ trợ probes; native sidecar có thể. |
| “Một init exit 0 chứng minh binary của nó trusted.” | Exit code chỉ là runtime result, không phải supply-chain proof. |
| “Init chạy vài giây nên không thể gây node compromise.” | Init privileged/hostPath có thể nguy hiểm ngay khi chạy. |
| “Init xong thì Secret nó đã đọc không còn rủi ro.” | Data có thể được copy vào shared volume/log. |
| “Init chạy đúng một lần trong đời ứng dụng.” | Pod recreation/retry có thể chạy lại; cần idempotency. |
| “Regular init có thể gọi app đang chạy qua localhost.” | Main app chưa start trong regular init phase. |
| “Init đợi external database mãi là cách chuẩn.” | Cần timeout/backoff và dependency management. |
| “Một init image dùng `latest` không cần scan vì không ở runtime lâu.” | Init vẫn có thể ghi executable/data và gọi APIs. |
| “ReadOnly mount trong app làm dữ liệu init tạo bất biến.” | Writer khác có thể thay nguồn. |
| “Mọi containers cùng Pod có rootfs chung.” | Rootfs riêng; chỉ share volumes đã mount. |
| “Sidecar có localhost riêng.” | Các containers cùng Pod chia sẻ network namespace. |
| “`127.0.0.1` app không thể bị sidecar gọi.” | Sidecar có thể gọi Pod loopback app port. |
| “Có NetworkPolicy thì chặn được sidecar cùng Pod.” | Standard policy áp Pod endpoint, không chia siblings. |
| “Sidecar log chỉ cần readOnlyRootFilesystem.” | Còn mount quyền, API token, egress, image provenance. |
| “Sidecar đã ký bảo đảm log không bị sửa.” | Signature không bảo đảm runtime buffer/volume tamper-proof. |
| “Native sidecar `started` luôn đồng nghĩa business-ready.” | Chỉ đủ điều kiện started/startupProbe, không mọi dependency. |
| “Native sidecar `readinessProbe` không ảnh hưởng Pod Ready.” | Nếu được khai, có thể ảnh hưởng readiness Pod. |
| “Native sidecar crash luôn restart app.” | Sidecar có thể restart độc lập; app cần reconnect. |
| “Native sidecar exit nonzero khi shutdown luôn là incident.” | Termination ordering/grace period có thể tạo exit nonzero. |
| “Job hoàn tất ngay khi main exit dù có regular sidecar vô hạn.” | Regular app-container sidecar có thể giữ Pod/Job còn hoạt động. |
| “Native sidecar luôn giữ Job chưa Complete.” | Native sidecar không ngăn Job completion khi main hoàn thành. |
| “Kubernetes mọi phiên bản đều hỗ trợ native sidecar.” | Cần version support, stable v1.33. |
| “Lệnh đổi sidecar image không bao giờ rollout Pod.” | Tùy update path/Deployment reconciliation, cần verify. |
| “Resource requests = tổng app containers thôi.” | Native sidecars chạy cùng app và ảnh hưởng init-phase peak. |
| “Một init request lớn chỉ tính trong lúc chạy.” | Scheduler Pod effective requests vẫn xét init peak. |
| “Ephemeral container có requests/limits như app.” | Ephemeral `resources` không được cấu hình theo API. |
| “Ephemeral không có request nên không dùng CPU/memory.” | Nó có runtime usage, có thể gây pressure. |
| “Ephemeral debug container là app sidecar mới.” | Nó phục vụ chẩn đoán, không auto-restart/probes/resources. |
| “Ephemeral thêm trực tiếp bằng `kubectl edit pod`.” | Dùng `pods/ephemeralcontainers` API subresource. |
| “Sau khi thêm có thể xóa ephemeral entry tùy ý.” | Không sửa/xóa entry theo ordinary Pod update semantics. |
| “Ephemeral có thể khai containerPort để public service.” | `ports` không hợp lệ, nhưng process vẫn có thể mở socket. |
| “Ephemeral có readinessProbe bình thường.” | Không hỗ trợ probes như app container. |
| “Static Pod luôn thêm ephemeral được.” | Không được hỗ trợ theo Kubernetes docs. |
| “`kubectl debug` luôn chỉ thêm ephemeral.” | Cũng có copy-Pod và node-debug modes. |
| “`kubectl debug node` tương đương debug một Pod app.” | Có thể tạo host-level privileged Pod, rủi ro khác. |
| “`--target` luôn cho thấy process của app.” | Phụ thuộc runtime/process state/permissions. |
| “Thấy PID nghĩa có quyền xem memory/env của mọi process.” | Còn UID/caps/ptrace/LSM restrictions. |
| “`/proc/self` luôn là PID 1 của app.” | Là process đang đọc file, có thể là debug shell. |
| “`get pods` cho phép tạo ephemeral container.” | Cần explicit subresource access. |
| “`patch pods` đương nhiên cho phép patch ephemeral containers.” | Subresource được authorization riêng. |
| “`pods/exec` và `pods/ephemeralcontainers` cùng quyền.” | Là hai subresources/actions riêng. |
| “ClusterRole `edit` mặc định có quyền ephemeral debug.” | Tài liệu nêu subresource không nằm trong `admin`/`edit` mặc định. |
| “Quyền debug không nhạy cảm nếu user không `get secrets`.” | Debug process có thể tiếp cận localhost/volumes/Pod identity. |
| “`--profile=sysadmin` là giải pháp đúng khi debug bị deny.” | Đó là privileged escalation, phải có approval. |
| “`--profile=restricted` là bằng chứng mọi thứ an toàn.” | Cần inspect image, mounts, runtime effective state. |
| “PSA chỉ kiểm `spec.containers`.” | PSS checks có bao gồm init và ephemeral theo applicable fields. |
| “PSA Restricted verify Cosign signatures.” | PSA kiểm Pod security fields, image trust cần policy riêng. |
| “Webhook chỉ check CREATE Pods là đủ.” | Ephemeral UPDATE subresource cần match/verify riêng. |
| “Webhook nhìn main app image là đủ.” | Sidecar injected/init/debug images cần cùng trust policy. |
| “Sidecar injection không phải supply-chain event.” | Nó có thể thêm executable và network/Secret privileges vào Pod. |
| “Ephemeral container exit là record tự biến mất.” | Record thường còn trong Pod spec/status theo lifetime. |
| “Chỉ ghi `kubectl logs` là đủ forensic.” | Cần API audit/identity/image digest/network/effective state. |
| “Signed main image chứng minh toàn Pod ít đặc quyền.” | Mọi helper/debug container có policy và quyền riêng. |
| “`Ready=true` chứng minh không còn risk.” | Readiness không thay CVE/admission/runtime security audit. |
| “Để sửa lỗi phải tắt PSA/NetworkPolicy trước.” | Triage theo nguyên nhân, dùng exception hẹp và staged fixes. |

## 41. Câu hỏi ôn tập và đáp án ngắn

### 41.1. Vòng đời và container roles

1. **Regular init khác app container ở đâu?** Regular init chạy tuần tự, phải hoàn tất trước khi app start.
2. **Có thể có nhiều regular init trong Pod không?** Có, theo thứ tự `initContainers[]`.
3. **Một regular init exit 1 thì app khởi động ngay không?** Không, init phải thành công hoặc Pod fail theo restart semantics.
4. **Khi `restartPolicy: Always` ở Pod, mọi init biến native sidecar không?** Không.
5. **Native sidecar khai ở đâu?** `initContainers[]` với per-container `restartPolicy: Always`.
6. **Native SidecarContainers stable từ phiên bản nào?** Kubernetes v1.33.
7. **Native sidecar từng có từ phiên bản nào?** Feature bắt đầu v1.28, mặc định bật từ v1.29 trong các bản hỗ trợ.
8. **Điều kiện để kubelet chạy init tiếp sau native sidecar?** Sidecar đạt `started=true`.
9. **Sidecar `started` mặc định nghĩa TCP proxy đã hoàn toàn ready?** Không.
10. **StartupProbe của native sidecar ảnh hưởng gì?** Có thể làm gate cho `started` và init tiếp theo.
11. **Regular init có hỗ trợ startupProbe không?** Không.
12. **Native sidecar có thể có readinessProbe không?** Có.
13. **Sidecar readiness fail có thể làm Pod không Ready không?** Có nếu sidecar khai probe tương ứng.
14. **Native sidecar có restart độc lập app không?** Có, theo documented lifecycle.
15. **Native sidecar dừng trước app khi Pod termination không?** Thường dừng sau app.
16. **Khi có nhiều native sidecars, thứ tự shutdown thế nào?** Theo thứ tự ngược trong Pod spec sau app.
17. **Regular app-container sidecar có tự bảo đảm Job completion khi main exit 0 không?** Không.
18. **Native sidecar có chặn Job completion sau main exit 0 không?** Không theo native sidecar Job semantics.
19. **Job Complete chứng minh log được flush đủ không?** Không.
20. **Đổi Deployment Pod template image sidecar có thể rollout Pods không?** Có, phải xét controller reconciliation.

### 41.2. Tài nguyên và security controls

21. **Regular init và native sidecar có cùng cách cộng resources không?** Không; init chạy tuần tự, native sidecar đồng thời.
22. **Effective Pod CPU request cần xét pha nào?** Peak trong init và tổng app+native sidecars, thêm overhead/version semantics.
23. **Native sidecar có thể làm Pod không schedule được không?** Có vì tăng effective requests.
24. **Ephemeral có cấu hình `resources.requests` như app không?** Không theo ephemeral API.
25. **Ephemeral có thể tiêu CPU/memory thực không?** Có, có thể gây Pod/node pressure.
26. **Ba loại container cùng Pod có mạng riêng nhau không?** Không, chia sẻ Pod network namespace.
27. **Sidecar gọi app chỉ bind `127.0.0.1` được không?** Có nếu app listening trong same Pod namespace.
28. **NetworkPolicy có tách sidecar khỏi app cùng Pod không?** Không ở mức Standard Pod endpoint.
29. **Rootfs giữa app và sidecar luôn chung không?** Không, mỗi container có rootfs riêng.
30. **Init có thể để lại file trong shared `emptyDir` cho app không?** Có.
31. **Read-only mount ở app có bảo vệ khỏi writer khác không?** Không bảo vệ dữ liệu source khỏi writer khác.
32. **App rootfs read-only có làm shared volume read-only không?** Không.
33. **Secret tự được mount vào tất cả containers không?** Không; cần kiểm mount/env và token projection riêng.
34. **`automountServiceAccountToken:false` xóa RBAC grants không?** Không.
35. **Init chạy trước app có thể là vector supply-chain attack không?** Có, nhất là khi ghi executable/config.
36. **Privileged regular init an toàn vì chỉ chạy vài giây không?** Không; node privileges có thể bị lạm dụng ngay.
37. **`seccompProfile: RuntimeDefault` là loại kiểm soát nào?** Syscall filtering của runtime, không phải registry signature.
38. **PSA Restricted thường yêu cầu gì ở Linux containers?** Non-root, no privilege escalation, drop ALL capabilities, seccomp phù hợp và cấm privileged/host namespaces theo version.
39. **PSS Restricted có tự verify SBOM/VEX không?** Không.
40. **Khi sidecar bị inject sau CI, image trust cần kiểm đâu?** Admission và live Pod runtime, ngoài CI.

### 41.3. Debug, RBAC, admission và incident response

41. **Ephemeral container dùng chủ yếu làm gì?** Chẩn đoán Pod đã chạy khi `exec` không phù hợp.
42. **Ephemeral tự restart khi process exit không?** Không.
43. **Có thể thêm ephemeral qua `kubectl edit pod` không?** Không, dùng subresource.
44. **API subresource để thêm ephemeral tên gì?** `pods/ephemeralcontainers`.
45. **Chỉ được `get pods` có thêm ephemeral được không?** Không.
46. **Chỉ được `patch pods` có thêm ephemeral không?** Không tự có quyền subresource riêng.
47. **`pods/exec` và `pods/ephemeralcontainers` có đồng nhất không?** Không.
48. **Ephemeral có thể khai `ports`, probes, `resources` không?** Không theo API constraints.
49. **Không khai ports có làm ephemeral không thể mở socket không?** Không; đó là metadata restriction.
50. **`kubectl debug --target` có luôn làm thấy app PIDs không?** Không, phụ thuộc runtime support/process namespace/state.
51. **Thấy PID app có đồng nghĩa đọc được memory/env của app không?** Không, chịu Linux permissions/LSM.
52. **`kubectl debug --copy-to` có cùng Pod ID với bản gốc không?** Không, tạo Pod copy.
53. **`kubectl debug node` có thể có host filesystem/namespace access không?** Có, nên là high-risk operation.
54. **Ephemeral container được sửa/xóa individual entry sau khi thêm không?** Không qua ordinary Pod spec mutation.
55. **PSS/PSA có kiểm ephemeral containers không?** Có theo applicable security fields.
56. **PSA `warn` có chặn violations không?** Không, chỉ warning.
57. **Custom admission chỉ match `CREATE pods` có thể bỏ lọt gì?** `UPDATE pods/ephemeralcontainers` nếu không match/check.
58. **Một debug image signed có được phép truy cập mọi Secrets không?** Không, quyền mount/SA/RBAC và business authorization riêng.
59. **Vì sao phải ghi image digest và actor khi debug?** Để xác định binary chạy, ai thêm, time, evidence và accountability.
60. **Nguyên tắc lớn nhất của bài?** Mọi helper/debug container là **một process và artifact trong trust boundary của Pod**, cần kiểm lifecycle, quyền, dữ liệu, provenance và enforcement độc lập với main image.

## 42. Tài liệu tham khảo, sơ đồ tổng hợp và kết luận

### 42.1. Kubernetes: container types và lifecycle

Những liên kết sau là tài liệu chính thức cần đối chiếu theo **Kubernetes server/client version thực tế**. Đặc biệt native sidecar stable từ **v1.33**, ephemeral containers stable từ **v1.25**, custom debug profile support có thay đổi theo phiên bản.

- [Kubernetes — Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — regular init order, retry, differences with sidecars, unsupported probes.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — native sidecar `restartPolicy: Always`, started state, probes, Job completion, termination ordering.
- [Kubernetes — Adopting Sidecar Containers](https://kubernetes.io/docs/tutorials/configuration/pod-sidecar-containers/) — migrations từ regular app sidecar.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — subresource, allowed/unsupported fields và access control.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod lifecycle/shared namespace/volumes.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — phases, conditions, restart and probes.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) — hooks/termination for supported container types.
- [Kubernetes — Effective Pod requests and limits](https://kubernetes.io/docs/concepts/resource-management/effective-pod-requests-limits/) — tính tài nguyên theo init/native sidecar/app phases và overhead.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, cgroups và scheduling.

### 42.2. Kubernetes: debug và bảo mật API

- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — ephemeral debug, `--target`, debug profiles và permissions.
- [Kubernetes — kubectl debug Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_debug/) — ephemeral vs copied Pod vs node debugging.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding/ClusterRoleBinding và API subresources.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege và quyền nhạy cảm.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Linux Restricted/Baseline constraints với app/init/ephemeral fields.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Namespace labels, `enforce/audit/warn` và exemptions.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhook match policy/subresources/failure modes.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit actor, resource/subresource/operation và retention.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod identity và projected tokens.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — secret mounts, RBAC và node exposure.

### 42.3. Container supply chain, runtime và mạng

- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, AppArmor/SELinux, filesystem.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod endpoint policy, CNI support và limitations.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — shared `emptyDir`, projected/Secret volumes, mount behavior.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Linux namespaces/seccomp/capabilities runtime config.
- [Sigstore — Cosign Verify](https://docs.sigstore.dev/cosign/verifying/verify/) — signed artifacts theo digest/signer.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — application/container runtime threat models và defense in depth.

**Nguyên tắc đọc tài liệu:** Trang “latest” có thể mô tả features mới hơn cluster được dùng. Khi lập policy, lưu Kubernetes server minor version, kubelet/container runtime, CNI/CSI, admission configuration và phiên bản `kubectl`. Mọi snippet trong bài có placeholders và phải được review trước khi thực thi.

### 42.4. Sơ đồ tư duy cuối bài

```mermaid
flowchart TD
    BUILD["Build: signed images, SBOM, CVE/VEX"] --> POD["PodSpec: all container arrays"]
    POD --> INIT["Regular init: exit 0 before app"]
    POD --> SIDE["Native sidecar: initContainers + restartPolicy Always"]
    POD --> APP["App and app-style sidecars: containers array"]
    POD --> DEBUG["Ephemeral: pods/ephemeralcontainers subresource"]
    INIT --> VOL["Shared volume / app trust"]
    SIDE --> NET["Pod localhost, shared volumes, SA scope"]
    APP --> NET
    DEBUG --> NET
    VOL --> GATE["RBAC + PSA + custom admission"]
    NET --> GATE
    GATE --> KERNEL["Kernel/runtime: UID, caps, seccomp, LSM"]
    KERNEL --> OBS["Status, audit, logs, resources, drift"]
    OBS --> IR["Incident response: verify, contain, restore"]
```

Các đường trong sơ đồ chỉ biểu thị dữ liệu/kiểm soát cần xét, **không** có nghĩa ephemeral container có thể tự thêm nếu RBAC/admission deny hoặc luôn thấy toàn bộ mounts/processes.

### 42.5. Sáu nguyên tắc cần nhớ

**Một — Vòng đời khác nhau tạo ra rủi ro khác nhau.** Regular init chuẩn bị rồi kết thúc; native sidecar khởi đầu theo init order nhưng chạy cùng app; app-container sidecar cũng chạy cùng app nhưng không có ordering/Job completion đặc thù; ephemeral phục vụ debug Pod đang sống và không được dùng làm long-running application dependency.

**Hai — Đừng nhầm native sidecar với regular init.** `initContainers[*].restartPolicy: Always` thay đổi semantics: không phải exit 0 mới tới app. Probes, `started`, readiness, termination reverse order và Job completion đều cần kiểm theo version/feature thực.

**Ba — “Helper” không đồng nghĩa quyền thấp.** Một init privileged, sidecar có hostPath hoặc ephemeral debug image chưa duyệt có thể trở thành actor rủi ro hơn main app. Cần review per-container securityContext, volumes, Pod localhost, ServiceAccount/token và supply-chain provenance.

**Bốn — Debug là thay đổi trust boundary ngay tại runtime.** `pods/ephemeralcontainers` là quyền API riêng. Một process mới có thể đọc metadata hoặc gửi traffic từ Pod; kiểm `RBAC → PSA → custom image admission → runtime effective state → audit`, không cho `sysadmin` mặc định.

**Năm — Không chỉ kiểm Pod spec ban đầu.** Mutating webhook có thể inject sidecar; operator có thể thêm ephemeral sau rollout. CI, admission và live inventory đều phải kiểm cả `containers`, `initContainers` và `ephemeralContainers`.

**Sáu — Chứng minh bảo mật qua phép đo phù hợp.** Init exit 0 không chứng minh file chính xác; sidecar `started` không tự chứng minh proxy ready; Job Complete không tự chứng minh logs đã flush; `kubectl debug` thành công không chứng minh image được ký; PSS PASS không chứng minh mọi dữ liệu an toàn. Luôn có **positive test, negative test, correct identity và evidence**.

### 42.6. Kết luận

**Init container, sidecar và ephemeral container là ba cơ chế giải quyết ba nhu cầu vận hành khác nhau — chuẩn bị, hỗ trợ liên tục và chẩn đoán tạm thời — nhưng cả ba đều thực thi mã và tác động tới phạm vi tin cậy của Pod.** Bảo vệ ứng dụng chính bằng image ký, seccomp và non-root là cần thiết, nhưng chưa đủ nếu một init tùy tiện tải script, một sidecar chia sẻ Secret không cần thiết, hoặc người vận hành có thể chèn debug image trái phép.

Trong **DEVSECOPS_CONTAINER_SECURITY**, quy trình an toàn là: **xác định lifecycle và dependency → inventory từng image/đường dữ liệu → thiết kế least-privilege cho mọi container → kiểm RBAC/PSA/admission và registry provenance → kiểm runtime thực tế theo đúng array/trạng thái → thực hành ALLOW/DENY có kiểm soát → audit và xử lý sự cố theo blast radius**.

**Câu chốt:** *Đừng chỉ hỏi “container chính có an toàn không?”; hãy hỏi “Mọi process có thể xuất hiện trong Pod, trước, trong hoặc sau khi app chạy, đều được phép làm gì — và bằng chứng nào chứng minh giới hạn đó?”.*
