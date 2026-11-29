# Init container chạy đến hoàn tất trước khi ứng dụng sẵn sàng

## Mục tiêu học tập

Trong Kubernetes, một Pod có thể cần **chuẩn bị điều kiện chạy** trước khi ứng dụng chính khởi động: tạo tệp cấu hình, kiểm tra tài nguyên phụ thuộc, nạp dữ liệu khởi tạo hoặc xác minh rằng một dịch vụ bên ngoài đã sẵn sàng. **Init container thông thường** thực hiện công việc chuẩn bị đó và phải **kết thúc thành công** trước khi Kubernetes bắt đầu container ứng dụng.

Bài này thuộc phần **Pod và container**, liên kết kiến thức về Pod, Deployment, Service, network, lưu trữ và trạng thái mong muốn với việc triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster.

Sau bài học, bạn có thể:

1. Giải thích vai trò, thứ tự chạy và điều kiện thành công của init container thông thường.
2. Phân biệt init container, container ứng dụng, container phụ trợ cùng Pod và sidecar dạng restartable init container.
3. Viết manifest Pod/Deployment có nhiều init container; truyền kết quả cho ứng dụng bằng volume chia sẻ.
4. Hiểu cơ chế retry, giới hạn tài nguyên, scheduling và tác động khi init container thất bại.
5. Quan sát `status.initContainerStatuses`, điều kiện `Initialized`, Events và logs để chẩn đoán các trạng thái `Init:...`.
6. Chọn trường hợp sử dụng phù hợp, thiết kế thao tác khởi tạo an toàn, có thể chạy lại và tránh giữ quyền quản trị lâu dài không cần thiết.

## 1. Init container giải quyết vấn đề gì?

Một container ứng dụng nên có hợp đồng khởi động rõ ràng: khi nó bắt đầu chạy, những điều kiện **bắt buộc để chạy** đã được chuẩn bị. Init container cho phép gói phần chuẩn bị thành một hoặc nhiều container độc lập với image ứng dụng.

~~~mermaid
flowchart LR
    P["Pod được tạo"]
    I1["Init 1: chuẩn bị cấu hình"]
    I2["Init 2: kiểm tra điều kiện"]
    A["Container ứng dụng bắt đầu"]
    R["Readiness đạt<br/>Pod có thể phục vụ"]
    P --> I1
    I1 -->|"exit code 0"| I2
    I2 -->|"exit code 0"| A
    A -->|"probe và điều kiện Ready"| R
    I1 -.->|"thất bại: retry theo policy"| I1
    I2 -.->|"thất bại: retry theo policy"| I2
~~~

Một Pod có thể khai báo danh sách `spec.initContainers` bên cạnh `spec.containers`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command:
        - sh
        - -c
        - 'echo "Preparing environment"'
  containers:
    - name: app
      image: nginx:stable
~~~

Đối với init container **thông thường** ở trên:

- Kubelet chạy `prepare` trước khi khởi động `app`.
- Lệnh `echo` thành công và thoát với mã `0`, nên init container được xem là đã hoàn tất.
- Kubelet tiếp tục khởi động ứng dụng theo Pod spec.
- Nếu init container thất bại, việc xử lý lại phụ thuộc `restartPolicy` của Pod, lỗi thực tế và cơ chế backoff.

Init container phù hợp khi công việc chuẩn bị có thể **hoàn thành hữu hạn** và ứng dụng không nên khởi động trước khi công việc đó xong. Nó không tự động giải quyết vấn đề vòng đời của hệ thống phụ thuộc trong suốt thời gian ứng dụng chạy.

### Init container và readiness khác nhau

**Kết thúc init thành công** chỉ nói rằng công việc chuẩn bị đã xong. **Ứng dụng sẵn sàng (Ready)** là điều kiện riêng, thường được kiểm tra sau khi container ứng dụng đã bắt đầu.

Ví dụ, init container tạo được file cấu hình nhưng Nginx vẫn có thể lỗi do cổng bị chiếm, file cấu hình không hợp lệ hoặc thiếu tài nguyên. Khi đó init đã thành công, còn Pod vẫn có thể chưa Ready.

Ngược lại, một ứng dụng có thể tự retry kết nối tới database và chỉ đánh dấu Ready khi kết nối được. Trường hợp đó không nhất thiết cần init container chờ database ngay từ đầu.

## 2. Vòng đời của init container trong một Pod

### 2.1. Thực thi tuần tự, từng bước một

Với **init container thông thường**, Kubernetes thực hiện các mục trong `initContainers` **theo đúng thứ tự khai báo**:

1. Kubelet chuẩn bị sandbox mạng, volume và các điều kiện cần để chạy Pod trên node được chọn.
2. Kubelet tạo và chạy init container thứ nhất.
3. Nếu init container thứ nhất thoát thành công, kubelet mới chạy init container thứ hai.
4. Lặp lại đến khi **tất cả init container thông thường** kết thúc thành công.
5. Kubelet bắt đầu các container trong `containers`; các container ứng dụng không có bảo đảm khởi động tuần tự như danh sách init.

Ví dụ `initContainers: [check-config, prepare-data]` nghĩa là `prepare-data` không chạy trước khi `check-config` hoàn thành. Điều này thuận tiện cho phụ thuộc nhiều bước, nhưng số bước quá dài cũng khiến thời gian khởi động Pod tăng.

### 2.2. Mã thoát, restartPolicy và retry

Một init container thông thường cần kết thúc thành công (thường exit code `0`). Nếu chương trình kết thúc khác `0`, kubelet xử lý theo chính sách khởi động lại Pod và cơ chế thử lại:

| `Pod.spec.restartPolicy` | Khi init container thông thường thất bại |
|---|---|
| `Always` | Kubelet tiếp tục thử lại theo cơ chế backoff khi đủ điều kiện; Deployment thường dùng chính sách này. |
| `OnFailure` | Kubelet thử lại container thất bại theo chính sách tương ứng. |
| `Never` | Khi init container thất bại trong lúc khởi tạo, Pod được đánh dấu Failed thay vì tiếp tục chạy các bước sau. |

Khi lặp lại lỗi, khoảng chờ khởi động lại tăng theo **backoff**; do đó một Pod có thể ở `Init:CrashLoopBackOff` và chưa hề chạy container ứng dụng.

**Không xem init container là thao tác "chạy đúng một lần vĩnh viễn".** Kubernetes có thể phải chạy lại việc khởi tạo khi Pod bị tạo lại, được thay thế trong rollout, hoặc trong một số tình huống khởi động lại/khôi phục ở cấp Pod. Vì vậy, thao tác khởi tạo nên **idempotent**: chạy lặp lại không gây hỏng dữ liệu hay tạo kết quả trái mong muốn.

### 2.3. Trạng thái Pod khi đang init

Bạn có thể thấy `kubectl get pods` hiển thị một trạng thái dễ nhận diện:

~~~text
NAME         READY   STATUS                 RESTARTS   AGE
web-abc123   0/1     Init:0/2               0          10s
web-def456   0/1     Init:1/2               0          12s
web-ghi789   0/1     Init:CrashLoopBackOff  3          1m
web-jkl012   1/1     Running                0          2m
~~~

Đây là **đầu ra minh họa**, không phải kết quả của cluster thực. `Init:0/2` nghĩa là chưa có init container thông thường nào hoàn thành trong tổng số hai init container cần hoàn tất. `Init:1/2` nghĩa là một bước đã xong. `Init:CrashLoopBackOff` cho biết một init container đang liên tục thất bại và phải chờ giữa các lần thử.

Không đồng nhất cột `STATUS` trong bảng `kubectl get pods` với trường `status.phase` của Kubernetes API. Cột STATUS có thể hiện *reason* cụ thể như `Init:ImagePullBackOff`, trong khi Pod phase vẫn có thể là `Pending`.

### 2.4. Pod Initialized không đồng nghĩa Pod Ready

Kubernetes cung cấp các condition và trạng thái container riêng:

| Trường/condition | Vai trò |
|---|---|
| `status.conditions[type=Initialized]` | Cho biết quá trình khởi tạo Pod đạt điều kiện của kubelet. |
| `status.initContainerStatuses` | Trạng thái từng init container: Waiting, Running, Terminated, lastState, restartCount... |
| `status.containerStatuses` | Trạng thái các container ứng dụng sau khi bắt đầu. |
| `status.conditions[type=ContainersReady]` | Các container ứng dụng được xét đã Ready hay chưa. |
| `status.conditions[type=Ready]` | Pod sẵn sàng theo các điều kiện, readiness gates và probe liên quan. |

Đối với Pod chỉ dùng init container thông thường, `Initialized=True` nghĩa là các init container đã hoàn thành thành công. Dù vậy, container ứng dụng vẫn cần khởi động; readiness probe và các điều kiện khác phải đạt trước khi Pod Ready.

> **Ngoại lệ quan trọng:** Kubernetes hỗ trợ **sidecar container** khai báo trong `initContainers` với `restartPolicy: Always` của riêng container. Đây là loại *restartable init container*: nó được khởi động trong trình tự init nhưng tiếp tục chạy cùng container ứng dụng. Vì vậy, phát biểu “mọi phần tử trong initContainers đều phải thoát” **không đúng** với loại sidecar này; xem mục 6.

## 3. Dữ liệu và tài nguyên nào được chia sẻ?

### 3.1. Chia sẻ volume, không chia sẻ image filesystem

Init container và container ứng dụng thuộc **cùng một Pod**, có thể mount **cùng một volume** để trao đổi dữ liệu. Mỗi container vẫn có filesystem từ image riêng; ghi file vào layer riêng của init container không tự làm file xuất hiện trong filesystem ứng dụng.

Ví dụ:

~~~yaml
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /work/state.txt"]
      volumeMounts:
        - name: work
          mountPath: /work
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "cat /data/state.txt; sleep 3600"]
      volumeMounts:
        - name: work
          mountPath: /data
  volumes:
    - name: work
      emptyDir: {}
~~~

Ở đây `/work/state.txt` và `/data/state.txt` là **cùng một file trong volume** dù đường dẫn mount khác nhau. Nếu bỏ hai `volumeMounts`, file do init container tạo không tự có ở ứng dụng.

`emptyDir` được tạo khi Pod được gán vào node và tồn tại trong vòng đời của **Pod** trên node đó. Nó có thể tồn tại qua lần restart container ứng dụng, nhưng bị xóa khi Pod bị loại khỏi node. Không dùng `emptyDir` để lưu dữ liệu cần tồn tại sau khi Pod bị thay thế.

### 3.2. Mạng, danh tính và môi trường

Các container trong một Pod dùng chung **network namespace** và thường cùng địa chỉ Pod IP. Init container có thể gọi Service khác qua DNS cluster, nhưng container ứng dụng **chưa chạy** khi init thông thường đang thực thi; do đó chờ ứng dụng ở `localhost` ngay trong init dễ tạo deadlock.

Init container có thể dùng image, command, environment, volume mounts, security context và resource limits riêng với ứng dụng. Các trường của từng container phải được khai báo rõ; biến môi trường không tự sao chép từ init sang ứng dụng. Muốn truyền kết quả, dùng volume chia sẻ hoặc một cơ chế được thiết kế rõ ràng.

ServiceAccount của Pod có thể cung cấp danh tính cho các container nếu token được mount. Nếu init container cần gọi Kubernetes API, phải áp dụng RBAC tối thiểu, tránh cấp quyền rộng cho cả Pod chỉ vì một tác vụ khởi tạo nhỏ. Không đưa token hay mật khẩu ra stdout của init container.

### 3.3. Tài nguyên init container ảnh hưởng scheduling

Scheduler cần tính đủ tài nguyên cho giai đoạn khởi tạo, **ngay cả khi giai đoạn ấy chỉ diễn ra trong thời gian ngắn**.

Với **init container thông thường** (không tính sidecar restartable), xét từng tài nguyên như CPU hoặc memory:

- **Effective init request:** mức request **lớn nhất** trong các init container tuần tự.
- **Application request:** **tổng** requests của các container ứng dụng dự kiến cùng chạy.
- **Effective Pod request** dùng trong scheduling về cơ bản là **giá trị lớn hơn** giữa hai mức trên, có thể cộng thêm Pod overhead nếu được cấu hình.

Ví dụ:

| Container | CPU request | Memory request |
|---|---:|---:|
| Init `prepare-data` | 500m | 512Mi |
| Init `check-config` | 100m | 64Mi |
| App `web` | 200m | 128Mi |
| App `metrics` | 100m | 64Mi |
| **Effective request của Pod** | **500m** | **512Mi** |

Ứng dụng cộng lại chỉ cần 300m CPU và 192Mi RAM, nhưng Pod cần ít nhất 500m CPU và 512Mi RAM để đáp ứng giai đoạn init lớn nhất. Nếu node không còn đủ tài nguyên tương ứng, Pod có thể `Pending` vì `FailedScheduling` dù init container chưa kịp chạy.

Giới hạn tài nguyên `limits` và công thức tính thực tế cũng ảnh hưởng bởi các loại container trong Pod. **Sidecar restartable** có thể chạy đồng thời với các container phía sau, vì vậy không áp dụng máy móc công thức `max(init, sum(app))` đơn giản cho Pod có sidecar dạng `initContainers`.

**Thực hành an toàn:** đặt request/limit theo nhu cầu thật, tránh cấp cho init container request quá cao chỉ vì nó chạy ngắn. Ngược lại, request thấp hơn thực tế có thể dẫn đến OOM hoặc làm node quá tải khi khởi tạo đồng loạt.

## 4. Ví dụ thực tế: init tạo nội dung để Nginx phục vụ

Giả sử muốn ứng dụng Nginx phục vụ một file HTML được tạo khi Pod bắt đầu. Image Nginx không cần chứa script tạo file; ta dùng BusyBox trong init container và chia sẻ kết quả bằng `emptyDir`.

~~~mermaid
flowchart LR
    P["Pod web"]
    I["initContainer: prepare-site<br/>ghi /work/index.html"]
    V[("emptyDir: site-files")]
    N["container: nginx<br/>đọc /usr/share/nginx/html/index.html"]
    S["Service web<br/>ClusterIP:80"]
    P --> I
    I -->|"ghi file"| V
    V -->|"mount ở thư mục HTML"| N
    S -->|"định tuyến tới backend"| N
~~~

### Manifest Deployment và Service

Lưu nội dung sau vào `web.yaml` khi thực hành trên cluster thử nghiệm:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: init-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      initContainers:
        - name: prepare-site
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              printf '%s\n' 'Hello from a Kubernetes init container' > /work/index.html
              test -s /work/index.html
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
          volumeMounts:
            - name: site-files
              mountPath: /work
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: site-files
              mountPath: /usr/share/nginx/html
      volumes:
        - name: site-files
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: init-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Điều gì xảy ra khi Pod bắt đầu?**

1. Scheduler gán Pod vào node có đủ tài nguyên và đáp ứng ràng buộc.
2. Kubelet chuẩn bị volume `site-files` rồi chạy init container `prepare-site`.
3. BusyBox tạo `/work/index.html`, kiểm tra file không rỗng và kết thúc với exit code `0`.
4. Kubelet chạy container `nginx`, mount cùng volume vào `/usr/share/nginx/html`.
5. Nginx phục vụ nội dung file tại `/`; readiness probe kiểm tra HTTP trả về trạng thái thành công.
6. Khi Pod Ready và được chọn bởi Service, lưu lượng tới Service có thể được chuyển tới Pod đó.

Hai Pod từ Deployment **mỗi Pod có một `emptyDir` riêng** và init container riêng. Init **không chạy một lần duy nhất cho toàn Deployment**. Vì vậy, script ghi file trong ví dụ chỉ cần thao tác trên volume của từng Pod, không tranh chấp tài nguyên dùng chung.

Image tag `nginx:stable` và `busybox:1.36` dùng để minh họa; môi trường production cần kiểm soát image version/digest và provenance để bảo đảm tái lập. Ví dụ sử dụng HTTP nội bộ và không cấu hình NetworkPolicy hay quyền hạ tầng ngoài phạm vi bài lab.

## 5. Khi nào nên và không nên dùng init container?

### Trường hợp phù hợp

| Nhu cầu | Init container thực hiện | Lợi ích |
|---|---|---|
| Tạo cấu hình từ dữ liệu có sẵn | Render template ra shared volume, kiểm tra định dạng | Image ứng dụng gọn, tách công cụ chuẩn bị. |
| Chuẩn bị file cục bộ | Tạo thư mục, copy dữ liệu mẫu, kiểm tra file | Ứng dụng không cần quyền hoặc công cụ thao tác này khi chạy lâu dài. |
| Kiểm tra điều kiện bắt buộc | Kiểm tra cấu hình, quyền truy cập tới phụ thuộc có tính ổn định | Chặn startup nếu điều kiện tối thiểu chưa đạt. |
| Tải dữ liệu nhỏ, có kiểm soát | Kiểm tra hash, tải asset và đặt vào volume Pod | Dữ liệu sẵn trước khi ứng dụng khởi động; cần timeout, retry, xác minh nguồn. |
| Chạy công cụ bổ trợ một lần cho **mỗi Pod** | Sinh file hỗ trợ ứng dụng rồi thoát | Tách logic chuẩn bị khỏi image ứng dụng. |

### Các trường hợp cần cân nhắc lựa chọn khác

**1. Chờ một dịch vụ khác mãi mãi.** Nếu chỉ để “đợi database sẵn sàng”, init container có thể khiến hàng loạt Pod mắc kẹt khi dependency lỗi. Ứng dụng cũng thường cần khả năng retry kết nối **sau khi đã khởi động** vì database có thể mất kết nối bất kỳ lúc nào.

Thay vì luôn chặn startup, cân nhắc client retry có backoff, readiness/startup probe phù hợp và kiểm soát lưu lượng Service. Init có thể kiểm tra điều kiện **thật sự chỉ cần tại thời điểm khởi tạo**, nhưng không phải cơ chế bảo đảm dependency luôn khỏe trong toàn vòng đời Pod.

**2. Database migration chỉ nên chạy một lần cho cả release.** Nếu đặt migration trong Deployment có ba replica, **mỗi Pod** đều có thể chạy migration. Các Pod được tạo lại hoặc rollout có thể chạy lại lần nữa. Điều này dễ gây race condition, schema conflict hoặc lock kéo dài.

Với migration quy mô release, thường dùng **Job riêng**, pipeline deployment hoặc cơ chế migration có khóa/đảm bảo concurrency phù hợp. Cần đánh giá rollback và tương thích schema trước khi triển khai phiên bản ứng dụng mới.

**3. Chạy dịch vụ lâu dài.** Nếu cần log shipper, proxy hoặc sidecar luôn chạy, init container thông thường không phù hợp vì nó **phải kết thúc** trước khi app khởi động. Dùng sidecar container có vòng đời phù hợp, hoặc cơ chế restartable init container khi runtime/phiên bản cluster hỗ trợ.

**4. Chạy thay đổi hạ tầng nguy hiểm.** Không dùng init container có quyền root/privileged để sửa host firewall, filesystem host hoặc cluster RBAC nếu tác vụ chỉ cần chuẩn bị file cục bộ. Áp dụng nguyên tắc đặc quyền tối thiểu và tách trách nhiệm phù hợp.

## 6. Phân biệt init thông thường với sidecar dạng restartable init container

Trong Kubernetes hiện đại, sidecar có thể được khai báo dưới `spec.initContainers` với **`restartPolicy: Always` ở cấp container**. Đây là **restartable init container**. Nó bắt đầu theo thứ tự init, nhưng kubelet cho phép chuyển sang container tiếp theo khi sidecar đã được xác nhận khởi động theo cơ chế startup, **không yêu cầu sidecar kết thúc**.

Ví dụ minh họa cấu trúc (image `registry.example.com/helper:1.0` là placeholder; không triển khai nguyên xi):

~~~yaml
spec:
  initContainers:
    - name: helper-sidecar
      image: registry.example.com/helper:1.0
      restartPolicy: Always
      startupProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /run/ready"]
        periodSeconds: 2
  containers:
    - name: app
      image: nginx:stable
~~~

Với cấu trúc này, sidecar có thể tiếp tục chạy trong khi container `app` chạy. Điều kiện startup của sidecar quyết định thời điểm các bước phía sau được bắt đầu. Nếu sidecar có readiness probe, readiness của nó còn có thể tham gia đánh giá Pod Ready.

| Tiêu chí | Init container thông thường | Restartable init / sidecar |
|---|---|---|
| Nơi khai báo | `spec.initContainers` | `spec.initContainers` |
| `restartPolicy` ở cấp container | Không đặt `Always` riêng như sidecar | `restartPolicy: Always` |
| Kết thúc trước khi app khởi động | **Có**, phải kết thúc thành công | **Không**, vẫn có thể tiếp tục chạy |
| Công việc thường làm | Chuẩn bị một lần cho từng Pod | Proxy, helper/agent cần chạy song song |
| Probe trên container | Init thông thường không dùng liveness/readiness/startup probes như app | Hỗ trợ các probe phù hợp với sidecar |
| Tính tài nguyên | Đỉnh tài nguyên theo các init tuần tự | Phải tính thời gian sidecar chạy đồng thời với container khác |

Một điểm dễ nhầm: condition `Initialized` của Pod có restartable init container **không có nghĩa** mọi phần tử `initContainers` đã thoát; sidecar có thể tiếp tục chạy cho tới khi Pod kết thúc.

Không dùng `restartPolicy: Always` ở cấp init container chỉ để “chữa lỗi init chưa thoát”: việc đổi sang sidecar làm thay đổi hẳn vòng đời và phép tính tài nguyên. Cần lựa chọn theo nhu cầu nghiệp vụ.

## 7. Chẩn đoán Pod bị kẹt ở giai đoạn init

### 7.1. Bắt đầu từ Pod và Events

Đối với một Pod chưa chạy được ứng dụng:

~~~bash
kubectl -n init-lab get pods -o wide
kubectl -n init-lab describe pod TEN_POD
kubectl -n init-lab get pod TEN_POD -o yaml
kubectl -n init-lab get events --sort-by=.lastTimestamp
~~~

Thay `TEN_POD` bằng tên lấy từ `get pods`. Khi xem YAML, quan sát:

~~~yaml
status:
  conditions:
    - type: Initialized
      status: "False"
  initContainerStatuses:
    - name: prepare-site
      restartCount: 2
      state:
        waiting:
          reason: CrashLoopBackOff
~~~

Đây là **trích đoạn minh họa**. `Initialized=False` cho thấy Pod chưa qua giai đoạn khởi tạo theo điều kiện của kubelet; `restartCount: 2` cho thấy init container đã khởi động lại nhiều lần, còn `state.waiting.reason` là gợi ý trực tiếp để chẩn đoán.

### 7.2. Xem log đúng init container

~~~bash
# Log lần chạy init container gần nhất hoặc hiện tại nếu còn có log
kubectl -n init-lab logs TEN_POD -c prepare-site

# Log lần trước nếu init container đã restart và log còn khả dụng
kubectl -n init-lab logs TEN_POD -c prepare-site --previous
~~~

Không mặc định dùng `kubectl logs TEN_POD` khi Pod có nhiều container, vì lệnh có thể chọn container mặc định không phải init container đang lỗi. Nếu init container chưa được tạo hoặc chưa bao giờ chạy (ví dụ lỗi kéo image), có thể **không có log**, cần đọc Events/describe.

### 7.3. Đọc triệu chứng theo nguyên nhân

| Triệu chứng | Khả năng cần xem | Hướng kiểm tra |
|---|---|---|
| `Pending` và `FailedScheduling` | Requests của init quá lớn, taints/tolerations, affinity, quota hoặc storage chưa đáp ứng | Events của Pod, resource requests, node allocatable, PVC. |
| `Init:ImagePullBackOff` | Sai image/tag, registry lỗi, DNS, TLS hoặc imagePullSecrets | `describe pod`, image name, quyền truy cập registry, mạng node. |
| `Init:CrashLoopBackOff` | Script trả exit code khác 0, config sai, quyền ghi volume, dependency không sẵn | `logs -c ten-init`, `--previous`, command/env/volumeMounts. |
| `Init:0/2` kéo dài | Bước init đầu chưa kết thúc hoặc kẹt do chờ bên ngoài | Log init đầu, timeout, dependency và network policy. |
| `Init:1/2` kéo dài | Bước init thứ hai chưa hoàn thành | Xác định tên init thứ hai qua spec và statuses, đọc log đúng container. |
| Init thành công nhưng Pod chưa Ready | Lỗi app container, readiness/startup, image/volume hoặc network | `status.containerStatuses`, readiness probe, app logs. |
| Pod tạo lại rồi phải init từ đầu | Deployment rollout, eviction, thay node, Pod replacement | Events, ReplicaSet, owner references và lịch sử rollout. |

### 7.4. Lỗi liên quan file và volume

Nếu script init ghi vào đường dẫn không nằm trên volume chung, ứng dụng sẽ không đọc được kết quả. Nếu mount đúng nhưng không có quyền ghi, init có thể lỗi `Permission denied`. Nếu file bị ghi một phần và script vẫn thoát thành công, app có thể khởi động với dữ liệu sai.

Đối với file quan trọng, dùng cách ghi an toàn: ghi vào file tạm trong **cùng filesystem**, kiểm tra nội dung/checksum rồi chuyển tên bằng thao tác phù hợp trước khi kết thúc. Tránh đánh dấu init thành công khi dữ liệu chưa được xác minh.

## 8. Thực hành lab: quan sát init và ứng dụng Nginx

**Điều kiện:** có cluster thử nghiệm (ví dụ kind hoặc minikube), kubeconfig đúng, `kubectl` và quyền tạo namespace, Deployment, Service. Không dùng môi trường production để thử nghiệm. Các bước tạo và xóa duy nhất namespace `init-lab` do bạn sở hữu.

### Bước 1 — Xác nhận context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Nếu kết quả `current-context` không trỏ đúng cluster lab, dừng thao tác ghi và chọn lại context phù hợp. Nếu không có quyền tạo namespace, nhờ quản trị viên cấp namespace lab và cập nhật tên namespace trong manifest theo phạm vi được phép.

~~~bash
kubectl create namespace init-lab
~~~

### Bước 2 — Xem trước và triển khai

Lưu YAML từ mục 4 vào file `web.yaml` trên máy lab, rồi:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
~~~

`kubectl diff` trả exit code `1` khi có khác biệt dự kiến; đây không tự động là lỗi. `kubectl apply` thành công chỉ xác nhận yêu cầu tạo/cập nhật đối tượng đã được chấp nhận, chưa khẳng định Pod đã Ready.

### Bước 3 — Theo dõi Pod từ Init đến Running

~~~bash
kubectl -n init-lab get pods -l app=web --watch
~~~

Mở terminal thứ hai:

~~~bash
kubectl -n init-lab get deployment web
kubectl -n init-lab get replicasets
kubectl -n init-lab get pods -l app=web -o wide
kubectl -n init-lab rollout status deployment/web --timeout=180s
~~~

Nếu init rất nhanh, `--watch` có thể không kịp hiển thị trạng thái `Init:0/1`. Điều đó không có nghĩa init bị bỏ qua: kiểm tra `initContainerStatuses` và log để xác nhận nó đã chạy.

### Bước 4 — Đọc trạng thái và log của init container

Lấy một tên Pod từ `kubectl get pods`, rồi chạy:

~~~bash
kubectl -n init-lab describe pod TEN_POD
kubectl -n init-lab get pod TEN_POD -o jsonpath='{.status.initContainerStatuses}'
kubectl -n init-lab logs TEN_POD -c prepare-site
~~~

Trong bản YAML của Pod, tìm `status.initContainerStatuses` với `state.terminated.reason: Completed` và `exitCode: 0`. Nếu dữ liệu đã cập nhật, condition `Initialized` sẽ có `status: "True"`. Lệnh `logs` có thể không có output nếu init container ghi file thành công mà không in thông báo; điều đó bình thường.

Lệnh JSONPath ở trên dùng dấu nháy đơn theo Bash/zsh. Với PowerShell/CMD, cú pháp quoting có thể cần điều chỉnh theo shell đang dùng.

### Bước 5 — Kiểm tra file mà ứng dụng đang phục vụ

~~~bash
# Tới container ứng dụng trong một Pod của Deployment đã Ready
kubectl -n init-lab exec deployment/web -c nginx -- \
  cat /usr/share/nginx/html/index.html
~~~

Kết quả mong đợi:

~~~text
Hello from a Kubernetes init container
~~~

Tiếp tục thử truy cập nội dung qua Service bằng port-forward cục bộ:

~~~bash
# Terminal 1: giữ lệnh này chạy
kubectl -n init-lab port-forward service/web 8080:80

# Terminal 2: sau khi port-forward sẵn sàng
curl http://127.0.0.1:8080/
~~~

Nếu cổng `8080` đã bị chiếm, chọn cổng local khác. `port-forward` chủ yếu phục vụ lab/diagnostic, không thay thế cơ chế công bố dịch vụ production. Muốn truy cập được, Pod backend phải khởi động và API server hỗ trợ kết nối cần thiết.

### Bước 6 — Xem init chạy lại khi Pod được thay thế

Trong cluster lab, khi muốn quan sát một vòng khởi động mới:

~~~bash
kubectl -n init-lab rollout restart deployment/web
kubectl -n init-lab rollout status deployment/web --timeout=180s
kubectl -n init-lab get pods -l app=web -o wide
~~~

`rollout restart` làm Pod template thay đổi để tạo Pod mới theo chiến lược rollout của Deployment. **Mỗi Pod mới** chạy lại init container của nó; các container ứng dụng cũ có thể tiếp tục phục vụ trong lúc rollout tùy strategy và tình trạng readiness. Đừng dùng cách này cho workload production nếu chưa đánh giá mức gián đoạn.

### Bước 7 — Dọn dẹp

Dừng `--watch` và `port-forward` bằng Ctrl+C. Xác nhận namespace đúng là môi trường lab do bạn tạo, không chứa tài nguyên của người khác:

~~~bash
kubectl config current-context
kubectl -n init-lab get deployments,services,pods
kubectl delete namespace init-lab
~~~

Xóa namespace sẽ yêu cầu xóa tất cả tài nguyên namespaced bên trong; đây là lý do chỉ sử dụng tên namespace riêng cho bài thực hành.

## 9. Thiết kế init container an toàn cho workload thực

### 9.1. Tính idempotent và xử lý lỗi

Một thao tác chuẩn bị tốt cần:

- **Chạy lại an toàn:** tạo/ghi lại kết quả theo hướng có kiểm soát, tránh thêm dữ liệu trùng hoặc phá trạng thái khi kubelet retry.
- **Có điều kiện thành công rõ:** trả exit code `0` chỉ sau khi kiểm tra đủ kết quả cần thiết.
- **Có timeout hợp lý:** gọi mạng không nên treo vô hạn. Dùng timeout, số lần thử và backoff có giới hạn ở mức lệnh; nếu điều kiện chưa đạt thì thoát lỗi để kubelet xử lý.
- **Có log chẩn đoán ngắn gọn:** ghi lý do lỗi nhưng không in secret, private key hay dữ liệu nhạy cảm.
- **Có cách rollback/phục hồi:** với thay đổi dữ liệu ở nơi dùng chung, phải biết trạng thái trước và sau khi retry.

Ví dụ vòng kiểm tra phụ thuộc bên ngoài bằng BusyBox (chỉ minh họa, cần điều chỉnh endpoint và policy retry cho ứng dụng):

~~~sh
#!/bin/sh
set -eu
i=0
while [ "$i" -lt 30 ]; do
  if wget -q -T 3 -O /dev/null http://dependency:8080/health; then
    echo "Dependency reachable"
    exit 0
  fi
  i=$((i + 1))
  sleep 2
done
echo "Dependency did not become reachable" >&2
exit 1
~~~

Nếu container ứng dụng của chính Pod là dependency được đợi thì nó sẽ chưa được khởi động, dẫn đến deadlock. Với phụ thuộc ngoài Pod, một lần kiểm tra thành công cũng không bảo đảm dependency luôn khỏe về sau: ứng dụng vẫn phải xử lý mất kết nối và readiness tương ứng.

### 9.2. Quyền và secret

Không mặc định chạy init container ở chế độ `privileged` hoặc với quyền root chỉ vì cần ghi file. Cân nhắc securityContext, runAsUser, volume ownership, `fsGroup`, readOnlyRootFilesystem và network policies theo yêu cầu thực tế.

Nếu bắt buộc dùng secret:

- Mount secret/đọc cấu hình bằng cơ chế được hỗ trợ, không hard-code credential trong manifest hoặc script log.
- Chỉ cấp RBAC/ServiceAccount và quyền filesystem tối thiểu cần cho tác vụ.
- Không copy secret vào image layer hoặc volume có phạm vi rộng hơn cần thiết.
- Khi workload dùng Secret có vòng đời thay đổi, hãy thiết kế cách cập nhật/rotation; init chạy xong sẽ **không tự động** sinh lại tệp cấu hình khi Secret thay đổi.

### 9.3. Tính toán tài nguyên và khả năng mở rộng

Một Deployment `replicas: 10` có thể đồng thời tạo mười init container chuẩn bị dữ liệu. Nếu mỗi init tải file lớn từ một nguồn bên ngoài, nguồn đó có thể bị quá tải. Đặt request/limit phù hợp, tránh tác vụ khởi tạo nặng lặp lại cho từng Pod; cân nhắc cache, init Job riêng, hoặc pipeline chuẩn bị artifact.

Nếu tăng số replica nhờ HPA, **Pod mới cũng phải qua giai đoạn init** trước khi Ready. Thời gian khởi tạo kéo dài có thể làm chậm việc đáp ứng tải đột biến; vì vậy cần quan sát latency từ Pod được tạo đến Ready và các nguyên nhân khiến init bị chờ.

### 9.4. Không biến init container thành phụ thuộc quá cứng

Một số điều kiện nên kiểm tra **trước startup**, như định dạng file cấu hình; một số nên được xử lý trong vòng đời ứng dụng, như kết nối mạng có thể mất rồi hồi phục. Nếu init container chặn trên dependency không ổn định, kubelet không có khả năng “vượt qua” bước init để đưa app vào chạy: Pod sẽ mắc kẹt trước khi có endpoint sẵn sàng.

Thiết kế tốt thường kết hợp:

1. Init để tạo hoặc kiểm tra dữ liệu nền cần thiết khi bắt đầu.
2. Startup/readiness probe ở container ứng dụng để phản ánh khả năng phục vụ.
3. Retry/circuit breaker trong ứng dụng đối với phụ thuộc bên ngoài trong suốt vòng đời.
4. Quan sát bằng metrics, logs và Events để xác định lỗi ở giai đoạn init hay giai đoạn ứng dụng.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Init container chạy xong nghĩa là Pod Ready.” | Init thành công chỉ hoàn tất chuẩn bị; app vẫn phải khởi động và đạt readiness. |
| “Các init container chạy song song.” | Init thông thường chạy **tuần tự theo thứ tự khai báo**. |
| “Init chỉ chạy một lần cho cả Deployment.” | **Mỗi Pod** chạy init của riêng nó; Pod mới/retry có thể chạy lại. |
| “Ghi file trong init image là ứng dụng đọc được.” | Phải dùng volume chia sẻ hoặc cơ chế truyền dữ liệu rõ ràng. |
| “ImagePullBackOff ở init là lỗi script.” | Container có thể chưa chạy vì không kéo được image; xem Events và registry/network. |
| “Muốn ứng dụng chạy, cứ đổi init thành sidecar restartPolicy Always.” | Sidecar có vòng đời, probe và tài nguyên khác; phải đúng mục đích mới sử dụng. |
| “Các Pod cùng Deployment chia sẻ emptyDir.” | `emptyDir` thuộc **mỗi Pod**, không chia sẻ giữa các Pod. |
| “Init có thể đảm bảo database luôn sẵn sàng.” | Kiểm tra tại startup không bảo đảm dependency không lỗi sau đó. |
| “Chạy database migration trong init một Pod là chạy đúng một lần toàn hệ thống.” | Replica/retry/rollout có thể lặp lại migration; dùng cơ chế đồng bộ riêng. |

## 11. Câu hỏi tự kiểm tra

1. Một Pod có ba init container thông thường; bước thứ hai thất bại. Bước thứ ba và container ứng dụng có bắt đầu không? Điều gì xảy ra tiếp theo với `restartPolicy: Always`?
2. Vì sao `Init:CrashLoopBackOff` không phải lúc nào cũng được tìm thấy trong logs của container ứng dụng?
3. Bạn muốn init sinh file cấu hình và Nginx đọc file đó. Tại sao cần `volumeMounts` ở cả hai container?
4. Pod có một init request 700m CPU và một app request 100m CPU. Scheduler sẽ phải xét CPU request ít nhất bao nhiêu (bỏ qua Pod overhead và sidecar)?
5. Sự khác nhau giữa `Initialized=True` và `Ready=True` là gì? Khi Pod dùng restartable sidecar, cần đọc `Initialized` ra sao?
6. Một Deployment có năm replica, mỗi Pod dùng init để cập nhật chung schema database. Những rủi ro concurrency và retry nào xuất hiện? Có lựa chọn triển khai nào phù hợp hơn?
7. Vì sao một init container chờ HTTP endpoint của chính app trong Pod có thể không bao giờ hoàn thành?
8. Khi rollout bị kẹt ở `Init:ImagePullBackOff`, bạn cần xem gì trước khi sửa script init?
9. `emptyDir` có còn dữ liệu khi container Nginx restart không? Điều gì xảy ra khi Pod bị xóa và tạo Pod thay thế?
10. Khi HPA scale từ hai lên mười Pod, thời gian và chi phí của bước init có thể ảnh hưởng khả năng đáp ứng tải như thế nào?

**Ghi nhớ:** init container thông thường là một **cổng khởi tạo theo thứ tự**: hoàn thành thành công thì container ứng dụng mới được khởi động. Nó giúp tách phần chuẩn bị khỏi ứng dụng nhưng không thay thế readiness, retry trong ứng dụng hay điều phối dữ liệu dùng chung. Khi thiết kế và vận hành, hãy theo dõi trạng thái init, quản lý volume/tài nguyên đúng cách, viết tác vụ idempotent và phân biệt rõ sidecar restartable để triển khai Kubernetes an toàn, có thể quan sát và khắc phục sự cố.
