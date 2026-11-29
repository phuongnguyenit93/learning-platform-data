# Theo dõi mã thoát, nguyên nhân kết thúc và tiến trình giữ vai trò PID 1

## Mục tiêu bài học

Một Pod có thể báo `CrashLoopBackOff` dù trước đó đã chạy được vài giây; một container có thể kết thúc với mã `137`; hoặc một Deployment mất quá lâu để cập nhật vì ứng dụng không phản hồi `SIGTERM` khi được yêu cầu dừng. Những hiện tượng này có điểm chung: **Kubernetes quản lý vòng đời container nhưng không tự hiểu nguyên nhân nghiệp vụ khiến tiến trình chính dừng hoặc phản ứng chậm**. Muốn xử lý đúng, người vận hành phải đọc được trạng thái kết thúc và hiểu tiến trình nào đang giữ vai trò **PID 1** trong container.

Sau bài này, bạn có thể:

- Phân biệt **Pod phase**, trạng thái container, cột `STATUS` của `kubectl`, `restartCount` và sự kiện liên quan đến restart.
- Đọc `state.terminated`, `lastState.terminated`, `exitCode`, `reason`, `signal`, `startedAt`, `finishedAt` và `message`.
- Giải thích các mã thoát thường gặp như `0`, `1`, `2`, `126`, `127`, `137`, `139` và `143`, đồng thời tránh suy diễn sai chỉ từ một con số.
- Mô tả cách Linux/container runtime truyền tín hiệu dừng; vai trò của `SIGTERM`, `SIGKILL` và tiến trình **PID 1**.
- Viết `ENTRYPOINT`/`CMD` hoặc `command`/`args` đúng cách, dùng `exec` khi phù hợp và hiểu nhu cầu thu gom tiến trình con (*reaping*).
- Giải thích `terminationGracePeriodSeconds`, `preStop`, readiness, liveness, `restartPolicy` và cơ chế backoff.
- Phân biệt ứng dụng tự lỗi, bị OOM, liveness làm restart, eviction ở cấp Node và Pod bị controller thay thế.
- Thực hành tạo các Pod kết thúc thành công, kết thúc lỗi, crash lặp lại và nhận tín hiệu TERM; phân tích bằng `kubectl`.
- Đề xuất quy trình chẩn đoán an toàn trước khi restart, scale, rollback hay thay đổi giới hạn tài nguyên.

**Phạm vi:** Bài thuộc chương *Sức khỏe và vòng đời* của module Kubernetes. Nội dung tập trung vào tiến trình Linux trong container và cơ chế kubelet/container runtime, đồng thời liên hệ đến Deployment, Service, networking, scheduling, RBAC, resource limits, autoscaling và triển khai theo trạng thái mong muốn. Ví dụ về tín hiệu/PID 1 áp dụng cho **Linux containers**; Windows containers có mô hình tiến trình và kết thúc khác.

## 1. Bắt đầu từ một sự cố: container đã kết thúc vì điều gì?

Giả sử có Deployment `payments-api` yêu cầu ba replica. Sau khi cập nhật image, kỹ sư thấy:

```text
NAME                            READY   STATUS             RESTARTS   AGE
payments-api-7c9db7f5b7-bk2sz   0/1     CrashLoopBackOff   5          9m
payments-api-7c9db7f5b7-f8ncq   0/1     CrashLoopBackOff   4          9m
payments-api-7c9db7f5b7-zlmnp   0/1     CrashLoopBackOff   5          9m
```

Câu hỏi chưa thể trả lời chỉ từ dòng này:

- Tiến trình ứng dụng tự thoát hay kubelet đã yêu cầu dừng?
- Nếu có mã `137`, đó có phải lỗi thiếu RAM hay do một tín hiệu `SIGKILL` khác?
- Lần chạy trước kết thúc ra sao, và log của lần chạy đó còn xem được không?
- Container có bị liveness probe giết, bị OOM, hay sai lệnh khởi động?
- Process chính trong container có nhận tín hiệu dừng không?
- Controller có tạo **Pod mới** hay kubelet chỉ **restart container trong cùng Pod**?

Một câu lệnh đầu tiên:

```bash
# Thay namespace/pod bằng đối tượng thật trên cluster đã xác minh.
kubectl -n payments get pod payments-api-7c9db7f5b7-bk2sz -o yaml
```

Mục tiêu là xem `status.containerStatuses` và `Events` thay vì coi mọi `CrashLoopBackOff` đều là lỗi Kubernetes.

## 2. Bốn tầng trạng thái cần phân biệt

Kubernetes dùng nhiều lớp trạng thái vì **Pod là đơn vị điều phối** còn **container là nơi tiến trình chạy**.

| Lớp quan sát | Ví dụ | Cho biết điều gì? |
|---|---|---|
| **Pod phase**: `status.phase` | `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown` | Trạng thái tổng quát của Pod theo API |
| **Container state** | `waiting`, `running`, `terminated` | Tình trạng của từng container cụ thể |
| **Lần chạy trước**: `lastState` | `terminated.exitCode: 1` | Nguyên nhân/kết quả lần container trước được ghi nhận |
| **Hiển thị `kubectl get pods`** | `CrashLoopBackOff`, `Completed`, `Error`, `ContainerCreating` | Diễn giải thuận tiện để quan sát, **không luôn là Pod phase** |

**`CrashLoopBackOff` không phải một Pod phase.** Đây là thông tin thường xuất hiện ở trạng thái chờ khởi động lại một container. Cột `STATUS` của `kubectl get pods` có thể hiển thị lý do ở mức container thay vì nội dung chính xác của `status.phase`.

### 2.1. Pod phase

| Phase | Diễn giải cơ bản |
|---|---|
| `Pending` | Pod đã được Kubernetes chấp nhận nhưng một hoặc nhiều container chưa được tạo/chạy đầy đủ; có thể đang chờ scheduler, image, volume hoặc runtime |
| `Running` | Pod được gán Node; các container đã được tạo và ít nhất một container đang chạy hoặc đang khởi động/khởi động lại |
| `Succeeded` | Các container trong Pod đã kết thúc thành công và không được khởi động lại |
| `Failed` | Các container đã kết thúc và có lỗi hoặc Pod thất bại theo điều kiện tương ứng |
| `Unknown` | Không xác định được trạng thái Pod, ví dụ do không thể lấy thông tin từ Node |

Một Pod có container đang lặp lại lỗi với `restartPolicy: Always` vẫn có thể mang `phase: Running`. Một Pod Job hoàn thành có thể hiển thị cột `STATUS=Completed` nhưng `phase=Succeeded`.

### 2.2. Trạng thái của container

Trong `status.containerStatuses[]`, một container có một trạng thái hiện tại:

```yaml
status:
  containerStatuses:
    - name: api
      ready: false
      restartCount: 3
      state:
        waiting:
          reason: CrashLoopBackOff
          message: back-off restarting failed container
      lastState:
        terminated:
          exitCode: 1
          reason: Error
          startedAt: "2026-01-01T10:00:00Z"
          finishedAt: "2026-01-01T10:00:02Z"
```

Đây là **trích đoạn status minh họa**, không phải manifest áp dụng được. Các trường thường gặp:

- `state.waiting`: container chưa chạy, có thể kèm `reason` và `message`.
- `state.running.startedAt`: container đang chạy và thời điểm bắt đầu.
- `state.terminated`: container đã kết thúc, kèm thông tin kết quả.
- `lastState`: trạng thái trước đó của container, thường là lần kết thúc trước khi kubelet restart.
- `restartCount`: số lần restart container đã được Kubernetes ghi nhận, không phải số Pod mới được tạo.
- `ready`: container đang được đánh giá sẵn sàng hay không theo cơ chế readiness tương ứng.

**Không có nghĩa `lastState` lưu đầy đủ lịch sử mọi lần crash.** Nó không phải cơ sở dữ liệu log. Khi container đã restart nhiều lần, hãy kết hợp với nhật ký, Events và hệ thống observability để tìm diễn biến.

### 2.3. Mã thoát nằm ở state hay lastState?

Với Pod có `restartPolicy: Never`, khi container đã kết thúc bạn thường đọc:

```text
status.containerStatuses[0].state.terminated.exitCode
```

Với Pod có `restartPolicy: Always` và container đang chờ hoặc đã khởi động lại, lần kết thúc vừa qua thường nằm ở:

```text
status.containerStatuses[0].lastState.terminated.exitCode
```

Không giả định một trong hai vị trí luôn tồn tại. Khi container còn đang chạy lần đầu, có thể chưa có `terminated` hay `lastState.terminated`.

## 3. Đọc mã thoát: exit code là gì?

Trong mô hình tiến trình Unix/Linux, một chương trình có thể kết thúc bằng cách:

1. Trả về mã kết quả từ `main` hoặc gọi `exit(n)`.
2. Bị kết thúc bởi tín hiệu (*signal*).
3. Gặp lỗi khiến nó tự kết thúc hoặc bị hệ thống cưỡng bức dừng.

Container runtime và kubelet ghi nhận mã thoát cùng một số thông tin trạng thái. **Exit code chỉ là tín hiệu; muốn biết nguyên nhân phải xem ngữ cảnh.**

### 3.1. Các mã thường gặp

| Exit code | Cách hiểu thường gặp | Những câu hỏi nên hỏi tiếp |
|---:|---|---|
| `0` | Tiến trình kết thúc thành công theo quy ước của ứng dụng | Pod là Job chạy xong hay dịch vụ cần chạy liên tục mà lại tự thoát? |
| `1` | Lỗi chung do ứng dụng hoặc shell trả về | Log có exception, biến môi trường thiếu, lỗi kết nối không? |
| `2` | Thường là cách ứng dụng/shell báo lỗi sử dụng lệnh hoặc tham số | `command`/`args`, cú pháp, entrypoint có sai không? |
| `126` | Shell tìm thấy lệnh nhưng không thực thi được trong trường hợp điển hình | Quyền execute, format binary, architecture, interpreter? |
| `127` | Shell không tìm thấy lệnh trong trường hợp điển hình | Sai đường dẫn, thiếu binary, `PATH` sai? |
| `128 + N` | Quy ước shell phổ biến khi tiến trình bị signal số N | Signal nào? Vì sao signal được gửi? |
| `137` | Thường được liên hệ với `128 + 9` = SIGKILL | OOM kill, quá hạn grace period hay người/vận hành gửi SIGKILL? |
| `139` | Thường được liên hệ với `128 + 11` = SIGSEGV | Lỗi truy cập bộ nhớ trong native code? |
| `143` | Thường được liên hệ với `128 + 15` = SIGTERM | Có rollout, delete, scale-down, probe failure hoặc dừng có chủ đích? |

**Quan trọng:** các mã như `126`/`127` và công thức `128 + signal` là **quy ước hay gặp ở shell/runtime Linux**, không phải một hợp đồng bắt buộc cho mọi chương trình. Ứng dụng cũng có thể **tự gọi `exit(137)`**. Không suy ra “137 chắc chắn OOM” hoặc “143 chắc chắn kubelet dừng Pod”.

### 3.2. Exit 0 vẫn có thể là vấn đề

Đối với batch Job có tác vụ hữu hạn, `exitCode: 0` thường là kết quả mong muốn. Nhưng với HTTP server trong Deployment, một tiến trình chủ động `exit 0` sau năm giây có thể là lỗi thiết kế/lệnh khởi động: service cần tiếp tục chạy để nhận request.

Nếu Pod thuộc Deployment có `restartPolicy: Always`, kubelet sẽ tìm cách restart container khi tiến trình kết thúc **kể cả với exit code 0**. Vì vậy việc nhìn thấy mã 0 trong `lastState` không chứng minh Deployment đang ổn định.

### 3.3. `reason` và `message` giúp bổ sung ngữ cảnh

Trong thông tin container terminated, các trường có thể bao gồm:

```yaml
state:
  terminated:
    containerID: containerd://...
    exitCode: 137
    reason: OOMKilled
    message: ""
    startedAt: "2026-01-01T11:00:00Z"
    finishedAt: "2026-01-01T11:03:04Z"
```

Khi `reason: OOMKilled`, runtime/kubelet đang báo container bị kết thúc vì sự kiện liên quan OOM; đây là bằng chứng trực tiếp hơn một con số `137` đứng riêng. Tuy nhiên, vẫn cần kiểm tra resource limits, đồ thị memory, Node status và log ứng dụng.

Những `reason` khác có thể gặp gồm `Completed` hoặc `Error`. Không nên lập trình tự ý giả định chỉ có ba chuỗi này: lý do phụ thuộc tình huống và cách runtime/kubelet báo cáo.

### 3.4. `signal`, `startedAt` và `finishedAt`

Trường `signal` có thể chỉ ra số hiệu tín hiệu kết thúc nếu runtime báo cáo; nó không nhất thiết hiện diện hoặc khác 0 trong mọi container status. `startedAt` và `finishedAt` cho biết khoảng thời gian của **lần chạy tương ứng**.

Ví dụ một container chạy trong 2 giây rồi exit 1, được restart sau khoảng backoff tăng dần. Độ dài chạy 2 giây và khoảng chờ giữa các lần restart là **hai thông tin khác nhau**: thời gian chạy không bao gồm mọi khoảng chờ được kubelet áp dụng.

## 4. Đường đi của quá trình kết thúc container

Khi Pod cần kết thúc, Kubernetes có nhiều lớp điều khiển:

```mermaid
sequenceDiagram
    participant O as Operator / Controller
    participant A as Kubernetes API
    participant K as kubelet trên Node
    participant R as Container runtime
    participant P as PID 1 / tiến trình chính
    O->>A: Yêu cầu xóa Pod / thay thế
    A-->>K: Pod có yêu cầu kết thúc
    K->>K: Bắt đầu grace period
    K->>P: Chạy preStop nếu được khai báo
    K->>R: Yêu cầu dừng container
    R->>P: Gửi tín hiệu dừng (thường SIGTERM)
    alt Tiến trình kết thúc kịp
        P-->>R: Exit code / trạng thái
    else Không thoát trước hạn
        K->>R: Buộc dừng khi hết grace
        R->>P: SIGKILL (Linux)
    end
    R-->>K: Trạng thái kết thúc
    K-->>A: Cập nhật trạng thái khi có thể
```

Sơ đồ giản lược quy trình. Các thay đổi EndpointSlice/Service, việc kết thúc nhiều container, sidecar, Node không đáp ứng và một số trường hợp force delete có thể tạo trình tự thực tế khác. **Không phải mọi lần container kết thúc đều do Pod bị xóa**; process cũng có thể crash, bị liveness restart hoặc OOM.

### 4.1. Thế nào là graceful shutdown?

Một server có graceful shutdown thường:

1. Nhận tín hiệu dừng, phổ biến là `SIGTERM` trên Linux.
2. Ngừng nhận công việc/request mới hoặc đánh dấu không sẵn sàng theo thiết kế.
3. Cho các request đang xử lý hoặc giao dịch quan trọng hoàn tất trong phạm vi giới hạn thời gian.
4. Đóng listener, kết nối, worker và giải phóng tài nguyên.
5. Thoát trước khi hết thời gian ân hạn.

Điều này hữu ích khi Deployment rollout, scale down, drain Node có kiểm soát hoặc Pod bị thay thế. Nhưng graceful shutdown **không được bảo đảm** nếu Node mất điện, kernel crash hoặc runtime bị lỗi nghiêm trọng.

### 4.2. `terminationGracePeriodSeconds`

Trong PodSpec:

```yaml
spec:
  terminationGracePeriodSeconds: 30
```

Nếu không khai báo, Kubernetes thông thường dùng thời gian ân hạn mặc định **30 giây**. Khi tiến hành kết thúc Pod, kubelet cố để ứng dụng dừng trong khoảng đó trước khi phải cưỡng bức dừng container.

**Không nên hiểu “30 giây sau SIGTERM rồi mới bắt đầu đếm”.** Grace period bắt đầu khi quá trình kết thúc Pod được khởi động; nếu có lifecycle `preStop`, thời gian hook thường **được tính trong** khoảng ân hạn đó. Hook chạy quá lâu có thể làm ứng dụng không còn đủ thời gian tự dừng.

### 4.3. Lifecycle hook `preStop`

Một ví dụ:

```yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: api
      image: example.invalid/orders-api:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "echo 'preStop invoked'; sleep 3"]
```

Image `example.invalid` chỉ là placeholder. Trong tình huống dừng có ân hạn, kubelet thực thi hook `preStop` (nếu được khai báo và áp dụng) rồi yêu cầu runtime dừng container. **Không dùng preStop để che lỗi ứng dụng bỏ qua SIGTERM.** Hook cần ngắn, có thể chạy lại an toàn theo chính sách và không tiêu hết thời gian dừng.

Không nên dùng `sleep` cố định như phương án duy nhất để bảo đảm không mất request. Cần phối hợp readiness, thời gian hội tụ endpoint, drain connection và logic graceful shutdown thực tế.

### 4.4. `Terminating` không phải Pod phase

Khi bạn thấy:

```text
NAME          READY   STATUS        RESTARTS
orders-api    0/1     Terminating   0
```

`Terminating` là cách trình bày tình huống Pod đang bị xóa, thường liên quan đến `metadata.deletionTimestamp`. Nó **không** phải một giá trị `status.phase` độc lập. Khi điều tra Pod “kẹt Terminating”, cần xem finalizers, kubelet/Node, volume unmount, mạng và các nguyên nhân liên quan thay vì chỉ xem Pod phase.

## 5. PID 1 trong container: tại sao đặc biệt quan trọng?

Trong một container Linux, tiến trình đầu tiên trong **PID namespace** thường có PID 1. Tiến trình này là **init process** của namespace đó và có hành vi đặc biệt liên quan đến xử lý tín hiệu và thu gom tiến trình con đã kết thúc.

Một container thường được xem là còn sống khi **tiến trình chính của container** vẫn sống. Nếu tiến trình đó thoát, runtime ghi nhận container đã kết thúc ngay cả khi code ứng dụng từng tạo các process phụ.

### 5.1. PID 1 không nhất thiết là ứng dụng của bạn

Xét hai cách khởi động container:

```text
Cách A — ứng dụng làm PID 1:

PID 1  java -jar /app/orders-api.jar

Cách B — shell làm PID 1:

PID 1  /bin/sh -c "java -jar /app/orders-api.jar"
  └── PID 7  java -jar /app/orders-api.jar
```

Trong cách A, runtime có thể gửi SIGTERM trực tiếp tới ứng dụng. Trong cách B, tín hiệu gửi tới **shell** là PID 1; shell có chuyển tiếp tín hiệu tới Java hay không phụ thuộc câu lệnh, shell, trap và cách process được khởi chạy.

Một số shell có tối ưu thay process khi chạy lệnh cuối, vì vậy **đừng suy diễn PID chỉ từ chuỗi lệnh**. Hãy kiểm tra process tree thực tế trong container nếu cần chắc chắn.

### 5.2. Vấn đề thứ nhất: nhận và chuyển tiếp tín hiệu

Linux xử lý một số tín hiệu mặc định đối với PID 1 khác các process thông thường. Nếu PID 1 không thiết lập handler phù hợp cho tín hiệu có hành động mặc định, việc gửi tín hiệu đó **có thể không tạo hiệu ứng mong muốn**. Thêm nữa, một shell wrapper không tự bảo đảm chuyển tiếp SIGTERM cho child process.

Hệ quả:

- Kubelet/runtime yêu cầu dừng container.
- Shell PID 1 không chuyển tín hiệu đúng cho ứng dụng.
- Ứng dụng không biết mình cần ngừng nhận request.
- Grace period hết; runtime dùng SIGKILL để cưỡng bức dừng.
- Log hoặc trạng thái kết thúc có thể cho thấy `137`, nhưng cần xem Events và hoàn cảnh để hiểu vì sao.

**Không có nghĩa mọi shell PID 1 đều hỏng.** Nếu shell có handler và forward/wait đúng, nó vẫn có thể đáp ứng được; song cách đơn giản cho một ứng dụng một tiến trình là để executable chính làm PID 1.

### 5.3. Vấn đề thứ hai: thu gom tiến trình con (reaping)

Trong Unix/Linux, khi child process kết thúc, parent cần gọi một thao tác `wait` phù hợp để thu nhận trạng thái kết thúc. Nếu không, child có thể trở thành **zombie** (tiến trình đã kết thúc nhưng vẫn còn entry trong process table cho đến khi được thu gom).

Trong một PID namespace, PID 1 có vai trò đặc biệt khi nhận trách nhiệm của các orphaned child processes. Một ứng dụng không được viết để làm init process có thể không thu gom những process do nó hoặc các thư viện tạo ra.

Ví dụ một worker liên tục spawn các command con rồi quên `wait`; về lâu dài có thể khiến số zombie tăng. Tác động phụ thuộc mô hình process và runtime, nhưng đây là lý do nhiều image dùng một **init nhỏ** chuyên trách chuyển tiếp tín hiệu và reaping.

### 5.4. Giải pháp phổ biến

| Cách chạy | Phù hợp khi nào? | Điểm cần kiểm tra |
|---|---|---|
| Executable ứng dụng trực tiếp làm PID 1 | Một tiến trình chính, có xử lý SIGTERM và quản lý child tốt | App có signal handler/graceful shutdown đúng không? |
| Shell script với `exec` cuối cùng | Cần bước chuẩn bị ngắn trước khi chạy app | Script có thật sự dùng `exec` và không bỏ lại child không? |
| Shell supervisor có trap/forward/wait | Cần điều phối process con một cách có chủ đích | Có forwarding, reaping và chính sách thoát đúng? |
| Init tối giản như `tini`/`dumb-init` | App không tự giải quyết PID 1/reaping đầy đủ | Binary đáng tin cậy, cấu hình tín hiệu và đóng gói image đúng |

Kubernetes **không tự bật Docker `--init` cho mọi Pod**. Nếu cần init process trong container, bạn thường phải thiết kế image hoặc command phù hợp; đừng giả định runtime sẽ tự thêm `tini`.

## 6. Dockerfile: exec form khác shell form

Khi xây image, hình thức `ENTRYPOINT`/`CMD` ảnh hưởng đến tiến trình chính và tín hiệu dừng.

### 6.1. Exec form được khuyến nghị cho một tiến trình

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Ví dụ này chỉ minh họa, giả định `app.jar` tồn tại trong build context và image đáp ứng yêu cầu bảo mật/vận hành. **Exec form** dùng mảng JSON, không yêu cầu một shell `/bin/sh -c` chỉ để chạy ứng dụng.

Khi Java là process chính, runtime có thể gửi signal tới Java trực tiếp. Framework/app vẫn cần cơ chế shutdown phù hợp để đóng request và thread pool; chọn exec form **không tự tạo graceful shutdown** nếu ứng dụng xử lý sai.

### 6.2. Shell form tiềm ẩn rủi ro

```dockerfile
# Cần thận trọng: shell form có thể tạo shell wrapper.
ENTRYPOINT java -jar /app/app.jar
```

Hình thức này thường tương đương chạy qua shell theo cấu hình image/runtime. PID 1 có thể là shell, khiến việc chuyển tiếp SIGTERM và reap child cần được xác minh.

### 6.3. Entry point script: dùng exec

Nếu cần chuẩn bị môi trường trước khi chạy ứng dụng:

```sh
#!/bin/sh
set -eu

echo "Preparing runtime settings"
# Thực hiện cấu hình khởi động ngắn, kiểm tra biến cần thiết...

exec java -jar /app/app.jar
```

Và Dockerfile có thể dùng:

```dockerfile
COPY start.sh /usr/local/bin/start.sh
RUN chmod +x /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

Lệnh `exec` thay thế process shell bằng Java trong cùng PID, vì vậy Java trở thành tiến trình chính nhận tín hiệu dừng. **Đừng đặt một vòng lặp hoặc `sleep` vô hạn trước `exec`**, nếu không ứng dụng sẽ chẳng bao giờ được chạy.

### 6.4. Khi buộc phải quản lý nhiều process

Một ví dụ shell đơn giản để minh họa forward TERM:

```sh
#!/bin/sh
set -eu

child_pid=""
on_term() {
  echo "TERM received, stopping child"
  if [ -n "$child_pid" ]; then
    kill -TERM "$child_pid" 2>/dev/null || true
    wait "$child_pid" 2>/dev/null || true
  fi
  exit 0
}

trap on_term TERM INT

/app/server &
child_pid=$!
wait "$child_pid"
```

Đây là **mẫu giải thích ý tưởng**, không phải supervisor production hoàn chỉnh. Nếu ứng dụng spawn nhiều process/cháu process, có thể cần quản lý process group, tái khởi động, timeout, các signal khác và reaping phức tạp. Với use case đó, dùng supervisor hoặc init đã được kiểm chứng, hoặc tách ứng dụng thành container/Pod phù hợp sẽ dễ vận hành hơn.

## 7. Kubernetes command/args và PID 1

Trong PodSpec, `command` tương ứng với cách override executable/entrypoint của image, còn `args` cung cấp tham số theo cách Kubernetes định nghĩa:

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
    command: ["java"]
    args: ["-jar", "/app/orders-api.jar"]
```

Đây là trích PodSpec; image registry chỉ minh họa. Không phải lệnh shell; `java` là executable được runtime khởi chạy trực tiếp theo cấu hình.

Nếu cần shell để nội suy biến hoặc kết hợp lệnh:

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
    command: ["/bin/sh", "-c"]
    args:
      - |
        echo "Starting API"
        exec java -jar /app/orders-api.jar
```

Ở đây `exec` đóng vai trò **thay shell thành Java** sau khi in log. Nếu image là *distroless* hoặc không chứa `/bin/sh`, cách này không hoạt động; cần gọi binary trực tiếp hoặc đóng gói entrypoint phù hợp.

### 7.1. Đừng nhầm container command với kubectl exec

- `containers[].command/args`: được áp dụng **khi container được tạo**, ảnh hưởng process chính và PID 1.
- `kubectl exec pod -- sh`: tạo **một process phụ bên trong container đang chạy** để debug; nó không đổi process PID 1.

Ví dụ, bạn mở shell bằng `kubectl exec` rồi chạy `exit 1`: shell debug kết thúc, nhưng tiến trình ứng dụng vẫn có thể tiếp tục chạy. **Exit code của lệnh `kubectl exec` không mặc định là exit code của container chính.**

## 8. RestartPolicy, backoff và hành vi của controller

Khi process chính kết thúc, kubelet quyết định có khởi động lại container theo `spec.restartPolicy` và ngữ cảnh health/lifecycle.

| restartPolicy | Hành vi cơ bản với container ứng dụng kết thúc | Tình huống phù hợp |
|---|---|---|
| `Always` | Thử restart dù exit code là 0 hay khác 0 | Pod phục vụ dài hạn, Deployment (bắt buộc với container ứng dụng của Deployment) |
| `OnFailure` | Thử restart nếu container kết thúc thất bại | Job hoặc Pod chạy công việc muốn thử lại khi lỗi |
| `Never` | Không tự restart container đã kết thúc | Job/Pod thử nghiệm cần giữ kết quả exit |

Nếu không khai báo, Pod thường mặc định `Always`. Các quy tắc riêng cho **init containers**, sidecar kiểu mới hoặc tính năng container-level restart khi được hỗ trợ cần xem theo phiên bản; bảng trên giải thích hành vi chính của các container ứng dụng thông thường.

### 8.1. CrashLoopBackOff là điều gì?

Nếu container lỗi liên tiếp và restartPolicy cho phép thử lại, kubelet dùng cơ chế **backoff** để tránh restart vô hạn với tần suất quá cao. Cột `STATUS` có thể hiển thị `CrashLoopBackOff` và `restartCount` tăng theo các lần container mới được chạy.

```text
Pod UID = abc... (không đổi)
  container #1: chạy 2s -> exit 1
  chờ backoff
  container #2: chạy 2s -> exit 1
  chờ backoff dài hơn
  container #3: ...
```

**Không dựa vào một công thức thời gian backoff cứng**: phiên bản, cấu hình và feature gate có thể thay đổi khoảng chờ. Không phải cứ log ghi “crash sau 2 giây” thì cứ đúng 2 giây container sẽ restart.

### 8.2. Restart container không phải tạo Pod mới

| Tình huống | Thành phần chủ đạo | Điều thay đổi |
|---|---|---|
| Process trong container exit 1, restartPolicy=Always | Kubelet + runtime | **Container instance** được restart trong **cùng Pod UID** |
| Liveness probe thất bại đủ ngưỡng | Kubelet + runtime | Container có thể bị kết thúc và restart trong cùng Pod |
| Xóa một Pod thuộc Deployment | ReplicaSet controller + scheduler + kubelet | Tạo **Pod mới** để đáp ứng replicas; UID mới |
| Đổi Pod template của Deployment | Deployment controller + ReplicaSet | Rollout Pod mới theo chiến lược |
| Một Pod độc lập với restartPolicy=Never kết thúc | Kubelet ghi status | Pod chuyển sang trạng thái kết thúc; không có controller tự tạo thay thế |

Từ `restartCount=5`, không thể suy ra có năm Pod mới. Cần xem `metadata.uid`, `ownerReferences` và danh sách Pod của workload.

### 8.3. Job khác Deployment

Job dùng kết quả kết thúc của Pod để đánh giá công việc đã hoàn tất hay thất bại và có thể tạo Pod mới tùy `backoffLimit`, chính sách retry và cấu hình. Deployment muốn duy trì dịch vụ chạy lâu dài; nó không coi `exit 0` của HTTP server là “Job đã xong”.

Khi chẩn đoán, cần biết Pod thuộc `Deployment`, `Job`, `StatefulSet`, `DaemonSet` hay không có controller; quyết định restart/replace khác nhau.

## 9. Liveness, readiness, startup: ảnh hưởng đến exit code ra sao?

Probe được kubelet sử dụng để kiểm tra tình trạng container. **Không phải probe nào thất bại cũng khiến container bị dừng.**

| Probe | Mục đích | Hậu quả khi thất bại đủ điều kiện |
|---|---|---|
| **readinessProbe** | Xác định container có sẵn sàng phục vụ request mới không | Container/Pod được đánh dấu chưa Ready; thông thường không restart chỉ vì readiness fail |
| **livenessProbe** | Xác định có cần restart container bị kẹt không | Kubelet kết thúc container và khởi động lại theo cơ chế restart |
| **startupProbe** | Dành thời gian cho ứng dụng khởi động trước khi dùng liveness/readiness | Nếu tiếp tục thất bại vượt ngưỡng, container có thể bị kết thúc/restart |

Khi liveness thất bại, bạn có thể thấy Events như `Unhealthy` và `Killing`, dù log ứng dụng không có exception. Container có thể báo mã kết thúc liên quan SIGTERM/SIGKILL theo cách runtime/kubelet xử lý việc dừng. **Vì thế exit 143 không tự chứng minh ứng dụng đang rollout hoặc được delete có chủ đích.**

### 9.1. Thí dụ cấu hình probe

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
    startupProbe:
      httpGet:
        path: /started
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
```

Các endpoint trên chỉ có tác dụng nếu ứng dụng thật sự triển khai chúng. Nếu database tạm thời mất kết nối nhưng HTTP server vẫn khỏe, thường cần cân nhắc readiness thay vì để liveness gây restart hàng loạt. Kiểm tra `timeoutSeconds`, `initialDelaySeconds`, `periodSeconds` và `failureThreshold` theo đặc tính tải, không áp dụng một bộ ngưỡng cho mọi workload.

### 9.2. Container exit và probe failure khác nhau

Hai Pod có `restartCount=3` có thể do:

- Ứng dụng tự `exit(1)` sau khi phát hiện lỗi cấu hình.
- Ứng dụng không kết thúc, nhưng liveness probe liên tục thất bại khiến kubelet dừng/restart.

Để phân biệt, xem **Events**, `lastState.terminated`, log lần trước, trạng thái probe và thay đổi gần đây. Chỉ xem `restartCount` sẽ bỏ lỡ nguyên nhân.

## 10. OOMKilled, eviction và tín hiệu 137: không đánh đồng

Khi container có giới hạn memory, kernel và runtime áp dụng các cơ chế quản lý bộ nhớ. Một container vượt giới hạn và bị OOM kill có thể được báo:

```yaml
lastState:
  terminated:
    reason: OOMKilled
    exitCode: 137
```

Nhưng có ít nhất ba tình huống cần phân biệt:

| Tình huống | Tín hiệu/bằng chứng | Phản ứng phù hợp |
|---|---|---|
| **Container OOMKilled** | `reason: OOMKilled`, metric memory gần limit, container restart | Điều tra memory leak/spike, cache/heap, limit và requests |
| **Container bị SIGKILL vì không dừng kịp** | Bối cảnh Pod deletion/restart, grace period hết, có thể exit 137 | Kiểm tra PID 1, signal handling, preStop, thời gian dừng và log |
| **Node-pressure eviction** | Pod có thể báo `Evicted`, Node `MemoryPressure`/`DiskPressure`, Events tương ứng | Điều tra sức khỏe Node, tài nguyên, requests, priority và capacity |

**Node-pressure eviction không đồng nghĩa với container OOMKilled.** Khi kubelet cần bảo vệ Node trước áp lực tài nguyên, nó có thể eviction cả Pod; controller có thể tạo Pod mới ở nơi khác nếu đủ điều kiện. Trong khi đó, OOM kill một container có thể dẫn tới restart **trong cùng Pod** nếu chính sách cho phép.

### 10.1. Tại sao tăng memory limit chưa chắc đúng?

Nếu ứng dụng có memory leak, tăng limit chỉ kéo dài thời gian tới lần OOM tiếp theo. Nếu tăng limit khiến Pod không còn phù hợp capacity Node, scheduler có thể không tìm được chỗ đặt Pod mới. Cần xem heap/native memory, cache, workload concurrency, Pod requests/limits, metric thực tế và Node pressure.

### 10.2. Exit 143 có đáng báo động?

`143` thường gắn với `SIGTERM`. Trong rolling update hoặc scale-down, một container có thể kết thúc bằng SIGTERM **hoàn toàn bình thường**. Khi tiến trình có handler và chủ động thoát với `exit 0`, status cũng có thể là 0 dù nó vừa nhận TERM.

Ngược lại, nếu container bị TERM do liveness liên tục fail, đó là dấu hiệu cần điều tra. Cần kết hợp **ai yêu cầu dừng, tại sao và Pod có đạt readiness/rollout hay không**.

## 11. Các lệnh chẩn đoán cần biết

### 11.1. Kiểm tra Pod và container status

```bash
# Thay đúng namespace/pod đã xác minh; lệnh này không thay đổi cluster.
kubectl -n <namespace> get pod <pod-name> -o wide
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> get pod <pod-name> -o yaml
```

Trong tài liệu, các chuỗi `<namespace>` và `<pod-name>` là **placeholder**, cần thay bằng tên thật trước khi chạy.

Một lệnh JSONPath xem restart và lần kết thúc trước:

```bash
kubectl -n <namespace> get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state.waiting.reason}{"\t"}{.lastState.terminated.reason}{"\t"}{.lastState.terminated.exitCode}{"\n"}{end}'
```

Giải thích từng cột:

1. Tên container.
2. Số lần restart đã ghi nhận.
3. Lý do container đang chờ (nếu có).
4. Lý do lần kết thúc trước (nếu có).
5. Exit code lần trước (nếu có).

Nếu không có `lastState.terminated`, một số ô sẽ rỗng. Đó **không** phải bằng chứng kubelet chưa từng hoạt động; có thể container chưa restart hoặc status lịch sử không còn được lưu ở vị trí đó.

### 11.2. Xem trạng thái container đã kết thúc

Đối với Pod không restart:

```bash
kubectl -n <namespace> get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.state.terminated.reason}{"\t"}{.state.terminated.exitCode}{"\t"}{.state.terminated.message}{"\n"}{end}'
```

Nếu container đang `Running` hoặc `Waiting`, các trường `state.terminated` chưa có. Bạn có thể dùng `kubectl get pod -o json`/`-o yaml` để xem cấu trúc thật thay vì cố suy từ giá trị rỗng.

### 11.3. Log hiện tại và log lần trước

```bash
kubectl -n <namespace> logs <pod-name> -c <container-name> --tail=100

# Khi container đã restart và log lần trước còn có thể lấy:
kubectl -n <namespace> logs <pod-name> -c <container-name> \
  --previous --tail=100
```

`--previous` giúp tìm exception xảy ra ngay trước crash, đặc biệt khi log hiện tại chỉ có dòng “Starting...” của lần restart mới. Tuy nhiên, log trước có thể không tồn tại hoặc đã bị rotation/garbage collection; phải có log tập trung nếu cần lịch sử lâu dài.

Với container trong Pod `restartPolicy: Never` đã kết thúc, thử `kubectl logs` thông thường trước: đó có thể là lần chạy duy nhất, không có “previous container”.

### 11.4. Events, probe và Node

```bash
kubectl -n <namespace> get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n <namespace> describe pod <pod-name>

# Lấy Node từ cột NODE của get pods -o wide rồi xem
kubectl describe node <node-name>
```

Trong Events tìm thông tin như `BackOff`, `Unhealthy`, `Killing`, `OOMKilling` (tùy nguồn và môi trường), `FailedMount` hoặc `FailedScheduling`. Events có thể bị loại bỏ theo thời gian, nên thiếu Event **không chứng minh** sự kiện đó chưa từng xảy ra.

### 11.5. Kiểm tra process chính khi container đang chạy

Nếu image có shell/công cụ `ps`:

```bash
kubectl -n <namespace> exec <pod-name> -c <container-name> -- ps

# Trong Linux container có /proc:
kubectl -n <namespace> exec <pod-name> -c <container-name> \
  -- cat /proc/1/status
```

Quan sát tên process, `Pid: 1` và các thông tin liên quan. Container kiểu distroless có thể không chứa shell, `ps` hoặc `cat`. Khi đó có thể dùng ephemeral debug container hay công cụ Node-level nếu được cấp quyền và theo quy trình; **không tự sửa image production chỉ để thêm shell**.

`kubectl exec` yêu cầu quyền tương ứng và container đang chạy. Không thể dùng exec vào một container đã chết để đọc PID 1 của lần chạy trước; khi đó status/log là nguồn chính.

## 12. Thực hành: bốn kiểu kết thúc container và một probe thất bại

Lab này minh họa:

1. Container **exit 0** với `restartPolicy: Never`.
2. Container **exit 42** với `restartPolicy: Never` và ghi termination message.
3. Container **exit 7 lặp lại** với `restartPolicy: Always`.
4. **PID 1 shell** nhận SIGTERM, chạy handler và thoát có chủ đích.
5. Container vẫn đang chạy nhưng **liveness probe thất bại**, làm kubelet chủ động restart.

Đây là những sự cố có chủ đích, chỉ dùng trên **cluster lab**. Không cố tạo OOM thật để học mã 137: việc gây áp lực memory không cần thiết và có thể ảnh hưởng workload khác.

### 12.1. Chuẩn bị cluster và context

Cần `kubectl`, cluster lab có quyền tạo Namespace/Pod và Node truy cập được image `busybox:1.36`. Ví dụ dùng `kind` tạo cluster tên `pid1-lab`. Nếu dùng lab đã có, thay toàn bộ context tương ứng và **không xóa cluster dùng chung**.

```bash
# Kiểm tra client và cluster lab đã tồn tại
kubectl version --client
kind version
kind get clusters

# Chỉ tạo nếu chưa có cluster tên pid1-lab do người khác dùng
kind create cluster --name pid1-lab

# Xác minh chính xác cluster đích
kubectl --context kind-pid1-lab cluster-info
kubectl --context kind-pid1-lab get nodes -o wide
```

Trước khi tạo namespace:

```bash
kubectl --context kind-pid1-lab get namespace process-lab
```

Nếu nhận `NotFound` và cluster thật sự là lab của bạn:

```bash
kubectl --context kind-pid1-lab create namespace process-lab
```

Nếu namespace đã tồn tại và chứa tài nguyên người khác, dừng lại, chọn tên namespace riêng và sửa manifest/lệnh tương ứng. Không gộp thao tác tạo Namespace và server-side dry-run Pod mới vào một lần nếu Namespace chưa tồn tại.

### 12.2. Manifest `pid1-lab.yaml`

Lưu file sau ở máy quản trị:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: success-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: success
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[success-demo] completed normally"
          exit 0
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: failure-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: failure
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[failure-demo] simulated bad configuration" >&2
          printf 'app_error=missing_required_setting\n' > /dev/termination-log
          exit 42
      terminationMessagePath: /dev/termination-log
      terminationMessagePolicy: File
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: crash-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: crash-loop
spec:
  restartPolicy: Always
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[crash-demo] process started"
          sleep 3
          echo "[crash-demo] exiting with code 7"
          exit 7
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: pid1-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: pid1-signal
spec:
  restartPolicy: Never
  terminationGracePeriodSeconds: 20
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          trap 'echo "[pid1-demo] TERM received"; exit 0' TERM
          echo "[pid1-demo] shell is running as PID 1"
          while true; do
            sleep 2 &
            wait $!
          done
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: liveness-demo
  namespace: process-lab
  labels:
    app: exit-learning
    case: liveness
spec:
  restartPolicy: Always
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "[liveness-demo] started; process stays alive"
          exec sleep 3600
      livenessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /tmp/healthy"]
        initialDelaySeconds: 5
        periodSeconds: 5
        failureThreshold: 2
        timeoutSeconds: 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

**Tại sao giữ riêng từng Pod?** Chúng không do Deployment quản lý, nên dễ thấy kết quả `Succeeded`/`Failed` cho `restartPolicy: Never`. Với `crash-demo` và `liveness-demo`, restart xảy ra **trong cùng Pod**. Nhãn `app=exit-learning` giúp liệt kê tất cả tài nguyên lab.

Vì `pid1-demo` là shell có `trap`, nó phục vụ minh họa nhận TERM. Còn `liveness-demo` chạy `sleep` bằng `exec`, có nghĩa process chính là `sleep` sau khi shell được thay thế.

### 12.3. Dry-run rồi áp dụng

```bash
# Namespace process-lab đã tồn tại
kubectl --context kind-pid1-lab -n process-lab \
  apply --dry-run=server -f pid1-lab.yaml -o yaml

# Diff có thể trả exit code 1 khi có thay đổi
kubectl --context kind-pid1-lab -n process-lab \
  diff -f pid1-lab.yaml

# Chỉ khi đã xác minh đích và manifest
kubectl --context kind-pid1-lab -n process-lab \
  apply -f pid1-lab.yaml

kubectl --context kind-pid1-lab -n process-lab \
  get pods -l app=exit-learning -o wide
```

Vì lab cố tình có Pod chết và probe fail, không dùng `kubectl wait --for=condition=Ready` cho **tất cả** Pod như một tiêu chí thành công. Mỗi Pod có kết quả mong muốn khác nhau.

### 12.4. Quan sát Pod kết thúc thành công

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod success-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs success-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod success-demo \
  -o jsonpath='{.status.phase}{"\n"}{.status.containerStatuses[0].state.terminated.reason}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Kỳ vọng: Pod phase `Succeeded`; container kết thúc thành công, exit code `0`. Cột `STATUS` có thể hiển thị `Completed`. Không có lý do để kubelet restart khi `restartPolicy: Never`.

### 12.5. Quan sát Pod kết thúc lỗi và termination message

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod failure-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs failure-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod failure-demo \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}{.status.containerStatuses[0].state.terminated.message}{"\n"}'

kubectl --context kind-pid1-lab -n process-lab \
  describe pod failure-demo
```

Kỳ vọng: Pod `Failed` và exit code `42`. Trường `message` có thể chứa `app_error=missing_required_setting` lấy từ `/dev/termination-log`. Mã `42` là **mã ứng dụng tự chọn trong bài lab**, không phải mã lỗi Kubernetes có ý nghĩa cố định.

**Termination message** giúp chẩn đoán nhanh trong Pod status, nhưng có giới hạn kích thước và không thay thế hệ thống log. Policy `File` đọc nội dung tệp kết thúc; `FallbackToLogsOnError` là lựa chọn khác khi muốn dự phòng một phần log trong điều kiện tương ứng. Không ghi secret vào termination message.

### 12.6. Quan sát CrashLoopBackOff và lastState

Trong terminal thứ nhất:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod crash-demo -w
```

Trong terminal thứ hai:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  describe pod crash-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs crash-demo --tail=50

# Chỉ có khi container đã restart ít nhất một lần
kubectl --context kind-pid1-lab -n process-lab \
  logs crash-demo --previous --tail=50

kubectl --context kind-pid1-lab -n process-lab \
  get pod crash-demo \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.phase}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState.terminated.exitCode}{"\n"}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}'
```

Kỳ vọng sau vài lần thử lại:

- `restartCount` tăng vì **container được khởi động lại**.
- `lastState.terminated.exitCode` có thể là `7`.
- `state.waiting.reason` có thể là `CrashLoopBackOff` khi kubelet áp dụng backoff.
- `metadata.uid` giữ nguyên trong quá trình restart của cùng Pod.
- Container mới có ID mới; log lần trước có thể xem bằng `--previous` nếu vẫn còn.

Dừng `-w` bằng `Ctrl+C`; đừng để terminal watch chạy liên tục không cần thiết.

### 12.7. Quan sát PID 1 và tín hiệu TERM

Đầu tiên đọc process:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  get pod pid1-demo -o wide

kubectl --context kind-pid1-lab -n process-lab \
  exec pid1-demo -- ps

kubectl --context kind-pid1-lab -n process-lab \
  exec pid1-demo -- cat /proc/1/status

kubectl --context kind-pid1-lab -n process-lab \
  logs pid1-demo
```

Kiểm tra `Pid: 1` của process shell. Với manifest này, shell cài `trap` cho TERM và dùng `wait` trên tiến trình `sleep`.

Để kiểm tra handler **mà không xóa Pod**, từ chính cluster lab gửi TERM tới PID 1:

```bash
# Chỉ làm với Pod pid1-demo thuộc lab; lệnh cố ý làm tiến trình chính kết thúc.
kubectl --context kind-pid1-lab -n process-lab \
  exec pid1-demo -- sh -c 'kill -TERM 1'

kubectl --context kind-pid1-lab -n process-lab \
  get pod pid1-demo

kubectl --context kind-pid1-lab -n process-lab \
  logs pid1-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod pid1-demo \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Kỳ vọng: log ghi `[pid1-demo] TERM received`, shell chạy handler và thoát 0, Pod chuyển sang `Succeeded` vì `restartPolicy: Never`. Lệnh `exec` có thể bị gián đoạn khi process chính vừa thoát; khi đó đọc lại Pod status và log.

**Giới hạn của thí nghiệm:** đây là tín hiệu được bạn **gửi thủ công từ process trong container**, không phải bản sao hoàn chỉnh chuỗi `kubectl delete → preStop → kubelet/runtime → grace period`. Nó xác nhận **handler của PID 1 có xử lý TERM**, còn kiểm thử graceful shutdown khi Pod bị delete cần kiểm tra thêm đường request, readiness và thời hạn trong môi trường thử nghiệm thích hợp.

### 12.8. Quan sát liveness restart một tiến trình không tự lỗi

`liveness-demo` chạy `sleep 3600` và không tự `exit 1`. Nhưng probe cố ý dùng:

```sh
test -f /tmp/healthy
```

Vì file `/tmp/healthy` không được tạo, liveness probe liên tục thất bại. Quan sát:

```bash
kubectl --context kind-pid1-lab -n process-lab \
  describe pod liveness-demo

kubectl --context kind-pid1-lab -n process-lab \
  get pod liveness-demo \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}{.status.containerStatuses[0].lastState.terminated.exitCode}{"\n"}'

kubectl --context kind-pid1-lab -n process-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Tìm Events `Unhealthy` và `Killing`. Khi liveness đạt ngưỡng thất bại, kubelet yêu cầu dừng và restart container. Mã thoát có thể phản ánh tín hiệu dừng của runtime; **không suy ra nguyên nhân chỉ từ mã 143 hoặc 137**. Đối chiếu với probe, Events và PodSpec sẽ cho bằng chứng mạnh hơn.

### 12.9. So sánh kết quả của năm Pod

| Pod | restartPolicy | Cơ chế dừng | Kết quả mong đợi |
|---|---|---|---|
| `success-demo` | `Never` | Process tự `exit 0` | Phase `Succeeded`, không restart |
| `failure-demo` | `Never` | Process tự `exit 42` | Phase `Failed`, có termination message |
| `crash-demo` | `Always` | Process tự `exit 7` lặp lại | `restartCount` tăng, có thể `CrashLoopBackOff` |
| `pid1-demo` | `Never` | PID 1 nhận TERM do bạn gửi, handler `exit 0` | Phase `Succeeded` sau khi gửi TERM |
| `liveness-demo` | `Always` | Kubelet dừng container vì probe thất bại | `Unhealthy`/`Killing` và restart |

Khi viết báo cáo học tập, đừng ghi “Kubernetes tự sửa lỗi ứng dụng” cho `crash-demo`. Kubelet chỉ tiếp tục cố duy trì container theo PodSpec; lỗi mà script cố tình tạo vẫn tồn tại.

### 12.10. Dọn dẹp an toàn

Chỉ chạy khi cluster `pid1-lab` và namespace `process-lab` được tạo **riêng** cho bài thực hành:

```bash
kubectl --context kind-pid1-lab cluster-info
kubectl --context kind-pid1-lab -n process-lab \
  get pods -l app=exit-learning

# Xóa đúng các Pod lab bằng file manifest bạn đã tạo
kubectl --context kind-pid1-lab -n process-lab \
  delete -f pid1-lab.yaml

# Chỉ xóa Namespace nếu không có tài nguyên người khác
kubectl --context kind-pid1-lab \
  delete namespace process-lab

# Chỉ xóa cluster local nếu không còn dữ liệu/workload cần giữ
kind delete cluster --name pid1-lab
```

`kubectl delete -f` xóa các đối tượng được mô tả trong file. Nếu file đã bị sửa từ khi apply, cần xem lại trước khi delete. `kind delete cluster` xóa **toàn bộ cluster local** có tên tương ứng, không chỉ namespace lab.

## 13. Phương pháp chẩn đoán theo bằng chứng

Khi Pod có vấn đề, hãy phân loại **trước khi thay đổi**:

```mermaid
flowchart TD
    A["Pod có bất thường"] --> B{"Container đã từng chạy chưa?"}
    B -->|Chưa| C["Xem Pending, Events, image,<br/>volume, runtime, scheduling"]
    B -->|Rồi| D{"Container đang chạy hay đã kết thúc?"}
    D -->|Đang chạy nhưng NotReady| E["Readiness/startup,<br/>cổng và lỗi ứng dụng"]
    D -->|Đã kết thúc/restart| F["state / lastState.terminated<br/>exitCode, reason, restartCount"]
    F --> G{"OOMKilled?"}
    G -->|Có| H["Memory limit, usage,<br/>heap và Node conditions"]
    G -->|Không| I{"Có Unhealthy/Killing<br/>do probe?"}
    I -->|Có| J["Liveness/startup, PID 1,<br/>graceful shutdown"]
    I -->|Không| K["logs --previous,<br/>command/args, PID 1, deps"]
    H --> L["Sửa nguồn cấu hình/app<br/>và xác minh rollout"]
    J --> L
    K --> L
    E --> L
    C --> L
```

### 13.1. Bảng đối chiếu triệu chứng

| Triệu chứng | Bằng chứng cần xem | Hướng suy luận |
|---|---|---|
| Container kết thúc ngay với `127` | Log, command/args, image filesystem | Sai lệnh/đường dẫn hoặc thiếu executable khi chạy qua shell |
| Container kết thúc với `126` | Log, executable mode, binary format | Không thể thực thi lệnh tìm được |
| `lastState.exitCode=1` và restart tăng | Log lần trước, environment, config, dependencies | Lỗi logic ứng dụng/khởi động có thể xảy ra |
| Exit 0 lặp lại trong Deployment | RestartPolicy, entrypoint, log | Process chính kết thúc “thành công” nhưng service đáng lẽ phải chạy liên tục |
| Exit 137, reason `OOMKilled` | Resources, metric memory, Node pressure | Có bằng chứng OOM; xem leak/spike/limit |
| Exit 137 nhưng không có `OOMKilled` | Pod deletion, hook, grace, runtime Events | Không kết luận OOM chỉ từ 137 |
| Exit 143 đúng lúc rollout | Deployment history, deletionTimestamp, app log | Có thể là shutdown hợp lệ theo SIGTERM |
| Exit 143 cùng `Unhealthy` | Liveness/startup probe, Events | Kubelet có thể đã dừng container vì probe |
| Pod `Running` nhưng `READY 0/1` | Readiness, conditions, service endpoints | Không phải cứ NotReady là process đã kết thúc |
| Pod `Evicted` | Node MemoryPressure/DiskPressure, Events | Node-pressure eviction khác container crash |
| Pod `Terminating` rất lâu | preStop, PID 1, kubelet/Node, finalizers, storage | Có thể kẹt shutdown hoặc xóa tài nguyên |
| Process chính chạy nhưng nhiều zombie | Process tree, PID 1, child handling | Có thể thiếu reaping / supervisor |
| Pod mới thay thế có tên/UID khác | OwnerReferences/ReplicaSet/Deployment | Controller tạo Pod mới, không phải restart container của cùng Pod |

### 13.2. Khi nào cần sửa liveness?

Đừng lập tức tăng `failureThreshold` mỗi khi có restart. Đặt câu hỏi:

- Probe có kiểm tra chính xác trạng thái “không thể tự phục hồi” không?
- Endpoint có phụ thuộc dịch vụ ngoài như database, khiến sự cố nhất thời kích hoạt restart hàng loạt không?
- `startupProbe` đã đủ bao phủ thời gian khởi động hợp lệ chưa?
- CPU throttling hoặc áp lực tài nguyên làm probe timeout dù tiến trình vẫn hoạt động không?
- Có cần tách readiness khỏi liveness để ngừng nhận request mà vẫn để app xử lý phục hồi không?

Mục tiêu là đo đúng tình trạng và giảm gián đoạn; tăng timeout không giải quyết lỗi nghiệp vụ.

### 13.3. Khi nào cần sửa PID 1?

Nếu ứng dụng chỉ bị `SIGKILL` sau khi hết grace period hoặc request bị cắt giữa chừng khi rollout:

1. Xem image `ENTRYPOINT`/`CMD` và PodSpec `command`/`args`.
2. Xác nhận process PID 1 thực tế bằng `/proc/1/status` hoặc công cụ process.
3. Kiểm tra handler SIGTERM của ứng dụng, framework shutdown và thời gian chờ request.
4. Nếu có shell wrapper, dùng `exec` hoặc triển khai forwarding/reaping đúng.
5. Nếu có `preStop`, kiểm tra hook có giữ mất phần lớn grace period không.
6. Chạy kiểm thử rollout/scale-down có tải trên staging; quan sát request in-flight và log trước khi áp dụng production.

Tránh giải pháp “chỉ tăng terminationGracePeriodSeconds lên vài phút”: nó có thể khiến rollout/drain chậm hơn mà không sửa được handler.

## 14. Liên hệ với Service, scheduling, autoscaling và bảo mật

### 14.1. Service và readiness

Pod bị xóa hoặc chuẩn bị dừng cần được ngăn nhận request mới theo cơ chế phù hợp. Kubernetes/EndpointSlice và các thành phần chuyển tiếp thường dùng trạng thái readiness/terminating để điều chỉnh backend, nhưng thay đổi này **bất đồng bộ**. Kết nối hiện có, client keep-alive và proxy vẫn cần được ứng dụng xử lý.

PID 1 nhận TERM và thoát đúng không bảo đảm zero downtime nếu:

- Chỉ có một replica đang phục vụ.
- Readiness hoặc endpoint hội tụ chậm.
- Ứng dụng bỏ dở request khi đóng kết nối.
- Traffic vẫn được gửi tới Pod đang dừng qua một thành phần ngoài chưa cập nhật.

Kết hợp nhiều replica, rollout strategy, readiness, PodDisruptionBudget phù hợp và graceful shutdown thay vì chỉ dựa vào exit code.

### 14.2. Scheduling và Node failures

Scheduler chọn Node cho Pod; kubelet ở Node đó vận hành container. Nếu **Node mất điện**, không có tiến trình nào nhận SIGTERM; kỳ vọng graceful shutdown là không thực tế. Controller có thể tạo Pod thay thế theo cơ chế Node lifecycle và workload, nhưng data/session không tự chuyển theo.

Một Pod ở Node bị MemoryPressure có thể bị eviction; việc tạo Pod mới ở Node khác còn phụ thuộc capacity, affinity, taint, requests và volume. Không thể sửa lỗi Node thiếu tài nguyên chỉ bằng việc restart container.

### 14.3. HPA và số lần restart

HPA điều chỉnh số replica theo metric cấu hình, **không phải công cụ chuyên sửa CrashLoopBackOff**. Nếu tăng replicas khi tất cả Pod cùng lỗi cấu hình, bạn có thể chỉ tạo thêm các container crash. Với restart liên tục, cần sửa nguyên nhân gốc trước khi tăng tải hay mở rộng số replica.

### 14.4. RBAC và quan sát

Các lệnh `kubectl get/describe/logs/exec` cần các quyền khác nhau. `kubectl logs` thường cần quyền đọc `pods/log`; `kubectl exec` có thể tạo phiên thực thi trong container và cần quyền riêng. Vì vậy:

- Ưu tiên đọc status, Events và log trước khi exec.
- Không cấp quyền `pods/exec` rộng rãi chỉ để giải quyết một lỗi.
- Không ghi token/password vào log hoặc termination message.
- Khi cần debug image distroless, tuân thủ runbook và giới hạn quyền.
- Không chạy `kill -9 1`, `kubectl delete --force --grace-period=0` hoặc restart kubelet trên production chỉ để xem mã thoát; những thao tác đó có thể phá request và gây mất dữ liệu.

### 14.5. Log có thể mất cùng container

Khi Pod bị xóa, log cục bộ trên Node có thể bị thu hồi; `--previous` chỉ giúp đọc lần container trước khi dữ liệu còn được giữ lại. Với workload quan trọng, cần một đường thu thập log/metric/tracing tập trung phù hợp để điều tra sau khi Pod được thay thế.

## 15. Tình huống tổng hợp: rollout API bị treo và xuất hiện 137

Giả sử Deployment `checkout-api` có bốn replica. Sau khi phát hành:

- Pod cũ có `deletionTimestamp`, chờ kết thúc lâu.
- Một Pod cũ báo `exitCode: 137`, `reason: Error`.
- Pod mới chạy nhưng readiness chưa đạt.
- Người vận hành lo rằng cluster thiếu RAM.

Hãy phân tích theo từng tầng:

**Bước 1 — Xác minh thay đổi.** Xem rollout của Deployment, thời điểm bắt đầu thay Pod và cấu hình `terminationGracePeriodSeconds`/`preStop`. Nếu exit 137 trùng thời điểm chấm dứt Pod, **chưa thể kết luận OOM**.

**Bước 2 — Kiểm tra memory.** Xem `lastState.terminated.reason`, memory limit/usage, Node `MemoryPressure` và Events. Nếu không có chứng cứ OOM, chuyển hướng sang cơ chế kết thúc.

**Bước 3 — Kiểm tra PID 1.** Xác minh image mới/cũ dùng shell form hay exec form. Nếu shell PID 1 không forward SIGTERM cho JVM, ứng dụng có thể không dừng kịp; runtime buộc kill khi grace hết.

**Bước 4 — Kiểm tra preStop và traffic drain.** Hook có giữ hết phần lớn thời gian ân hạn không? Ứng dụng có ngừng nhận request, đóng kết nối và xử lý in-flight request không? Service endpoint có hội tụ như mong muốn không?

**Bước 5 — Kiểm tra Pod mới.** Readiness mới lỗi vì phụ thuộc database, route HTTP hoặc cấu hình startup? Đừng sửa PID 1 của Pod cũ để che một lỗi readiness của Pod mới.

**Bước 6 — Sửa có kiểm soát.** Với shell wrapper, sửa Dockerfile/entrypoint để dùng `exec` hoặc forwarding phù hợp, kiểm thử graceful shutdown; với app lỗi readiness, sửa probe/ứng dụng riêng. Triển khai theo canary/staging và theo dõi kết quả trước production.

Thông điệp: **exit code là manh mối, không phải phán quyết cuối cùng**. Cần biết ai gửi tín hiệu, tiến trình PID 1 phản ứng ra sao và controller đang làm gì.

## 16. Tự kiểm tra và bài tập suy luận

### 16.1. Câu hỏi trọng tâm

1. `Pod.status.phase` khác gì với cột `STATUS` do `kubectl get pods` hiển thị? Vì sao `CrashLoopBackOff` không phải Pod phase?
2. Khi một container đã restart, vì sao exit code vừa rồi thường nằm trong `lastState.terminated` thay vì `state.terminated`?
3. `restartCount=5` có nghĩa đã có năm Pod mới không? Cần nhìn thêm UID/ownerReferences nào?
4. Vì sao mã `137` **không** đủ để kết luận container bị OOM?
5. Mã `143` thường liên hệ tín hiệu nào? Khi nào đây là một dấu hiệu shutdown bình thường?
6. Exit 0 có nhất thiết tốt với Deployment HTTP server chạy lâu dài không?
7. Vì sao một shell ở PID 1 có thể làm ứng dụng không nhận SIGTERM?
8. Vai trò thu gom zombie của PID 1 khác gì với việc nhận SIGTERM?
9. Dùng `exec java -jar app.jar` trong shell script thay đổi process tree như thế nào?
10. `terminationGracePeriodSeconds` bắt đầu trước hay sau `preStop`? Vì sao một hook chậm có thể khiến app bị cưỡng bức dừng?
11. Readiness probe thất bại có tự restart container không? Liveness và startup khác gì?
12. OOMKilled và Node-pressure eviction khác nhau như thế nào?
13. Vì sao `kubectl exec ... -- exit 1` không chứng minh process chính đã exit 1?
14. Một container đã chết có thể dùng `kubectl exec` để xem PID 1 của lần chạy trước không? Nguồn bằng chứng phù hợp hơn là gì?
15. Những trường nào trong `containerStatuses` giúp bạn xác định nguyên nhân kết thúc và thời điểm xảy ra?

### 16.2. Bài tập phân tích exit code

| Dữ liệu quan sát | Kết luận có căn cứ | Việc kiểm tra tiếp |
|---|---|---|
| `state.terminated.exitCode=0`, Pod `Succeeded`, restartPolicy=Never | Process đã kết thúc thành công theo quy ước | Đây có phải Job có mục tiêu hữu hạn không? |
| `lastState.terminated.exitCode=7`, restart tăng | Process đã kết thúc với mã 7 ở một lần chạy trước | Log trước, mã lỗi ứng dụng, command/args |
| `exitCode=137, reason=OOMKilled` | Runtime/kubelet báo OOM kill | Memory usage/limit, heap/native memory, Node pressure |
| `exitCode=137, reason=Error`, Pod đang delete | Không thể kết luận OOM từ code đơn lẻ | Grace period, PID 1, preStop, Events |
| `exitCode=143` đúng lúc scale-down | Có thể là SIGTERM trong shutdown có chủ đích | Controller activity, app shutdown log |
| `restartCount` tăng, Events có `Unhealthy` | Probe có thể kích hoạt restart | Liveness/startup config, timeout, dependency |
| `Pod=Evicted`, Node có DiskPressure | Cấp Node gặp áp lực; khác app exit thông thường | Node storage, eviction events, quota và capacity |
| `Pod Running, READY 0/1`, restartCount=0 | Container có thể vẫn sống nhưng chưa sẵn sàng | Readiness, Service endpoints, app health |

### 16.3. Bài tập thiết kế Dockerfile

Bạn nhận được:

```dockerfile
FROM eclipse-temurin:21-jre
COPY app.jar /app/app.jar
ENTRYPOINT java -jar /app/app.jar
```

Hãy viết lại `ENTRYPOINT` dưới dạng exec form và giải thích:

- Process nào sẽ là PID 1 theo thiết kế?
- Điều gì xảy ra khi container runtime yêu cầu dừng?
- Ứng dụng Java vẫn cần những gì để dừng có ân hạn?
- Nếu cần script chuẩn bị cấu hình, dùng `exec` ở vị trí nào?

**Gợi ý:** `ENTRYPOINT ["java", "-jar", "/app/app.jar"]`, nhưng cần thêm signal/graceful shutdown của ứng dụng và kiểm thử khi rollout.

### 16.4. Bài tập mở rộng lab

Trong cluster lab đã tạo, hãy:

1. Ghi lại `metadata.uid` của `crash-demo` và quan sát sau khi `restartCount` tăng. UID có thay đổi không?
2. So sánh `state.terminated.exitCode` của `failure-demo` với `lastState.terminated.exitCode` của `crash-demo`.
3. Giải thích vì sao `liveness-demo` bị restart dù process `sleep` không tự thoát.
4. Đọc `/proc/1/status` trong `pid1-demo` trước khi gửi TERM.
5. Gửi TERM vào PID 1 của `pid1-demo`, đọc log và đối chiếu code0 sau handler. Nếu handler tự gọi `exit 0`, nó có bắt buộc phải trả 143 không?
6. Giải thích vì sao bài lab **không** cố tình gây OOM hoặc force-delete Pod bằng `--grace-period=0` trên cluster dùng chung.

## 17. Tổng kết

Khi container trong Kubernetes kết thúc, **đọc đúng trường và đúng tầng** là bước đầu tiên: Pod phase không giống cột `STATUS`, trạng thái `state.terminated` khác `lastState.terminated`, và `restartCount` là thông tin restart container chứ không phải số Pod mới. `exitCode`, `reason`, `message`, `startedAt`, `finishedAt`, Events và log cần được ghép lại để tái dựng nguyên nhân.

Đối với Linux containers, **PID 1** có vai trò quan trọng: process chính cần nhận/xử lý tín hiệu kết thúc và thu gom child processes phù hợp. Exec form trong Dockerfile hoặc `exec` từ entrypoint script thường giúp runtime gửi SIGTERM đúng process; khi cần supervisor, phải quan tâm đến forwarding, reaping và timeout. Kubernetes cố dừng container theo grace period rồi có thể cưỡng bức dừng nếu tiến trình không phản hồi.

Cuối cùng, **137 không tự đồng nghĩa OOM, 143 không tự đồng nghĩa lỗi, exit 0 không tự đồng nghĩa dịch vụ khỏe**. Hãy xem `OOMKilled`, probe Events, PID 1, trạng thái Node, nguyên nhân rollout và hành vi ứng dụng trước khi quyết định restart, sửa cấu hình tài nguyên hoặc rollback. Hiểu đúng mã thoát và vòng đời tiến trình giúp vận hành Pod/Deployment/Service an toàn, có bằng chứng và phù hợp nguyên tắc trạng thái mong muốn.
