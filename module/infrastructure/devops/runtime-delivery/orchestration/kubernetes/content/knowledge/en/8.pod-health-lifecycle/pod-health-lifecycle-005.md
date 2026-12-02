# Liveness probe và tác động của việc khởi động lại container

Một tiến trình có thể **vẫn tồn tại nhưng đã không còn hoạt động hữu ích**: bị deadlock, kẹt trong vòng lặp, ngừng trả lời request hoặc không tiến triển được sau lỗi nội bộ. Kubernetes cung cấp **liveness probe** để kubelet trên node phát hiện tình huống container cần được khởi động lại. Khi probe thất bại đủ số lần quy định, kubelet yêu cầu dừng container; việc chạy lại tuân theo chính sách khởi động lại của Pod.

Tuy vậy, restart không phải phép chữa mọi sự cố. Một liveness probe quá nhạy có thể liên tục giết ứng dụng trong lúc khởi động chậm hoặc đang chịu tải, làm giảm số Pod sẵn sàng, cắt request đang xử lý và khiến hệ thống rơi vào vòng lặp restart. Hiểu rõ **điều kiện nào nên được coi là “cần khởi động lại”**, **kubelet thực hiện điều gì** và **ứng dụng phải chuẩn bị ra sao** là nền tảng của vận hành an toàn.

Trong chương **Sức khỏe và vòng đời** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài này liên hệ probe với Pod, Deployment, Service, networking, scheduling, giám sát và xử lý sự cố workload trên cluster theo nguyên tắc **trạng thái mong muốn**.

Sau bài học, bạn có thể:

- Giải thích khác biệt giữa `livenessProbe`, `readinessProbe` và `startupProbe`.
- Cấu hình liveness bằng HTTP, TCP, exec hoặc gRPC theo khả năng của ứng dụng.
- Giải thích cơ chế `failureThreshold`, `periodSeconds`, `timeoutSeconds` và ảnh hưởng của ngưỡng kiểm tra.
- Phân tích hệ quả của restart đối với PID, bộ nhớ, kết nối, request, dữ liệu tạm và trạng thái Pod/Service.
- Nhận diện liveness failure so với OOMKilled, lỗi khởi động, image pull và scheduling qua Events, logs, `restartCount`.
- Thực hành quan sát một Pod khỏe và một Pod bị cấu hình liveness sai trong namespace thử nghiệm riêng.

## 1. Vì sao một container đang chạy vẫn có thể không khỏe?

Trạng thái tiến trình và khả năng phục vụ là hai khái niệm khác nhau:

| Tình huống | Tiến trình còn chạy? | Có thể phục vụ hữu ích? | Liveness có phải lựa chọn đúng? |
| --- | --- | --- | --- |
| API xử lý request bình thường | Có | Có | Probe nên trả thành công |
| API đang xử lý chậm do tăng tải, nhưng sẽ hồi phục | Có | Có thể chậm | Tránh cấu hình khiến restart hàng loạt |
| Thread xử lý bị deadlock không thể tự phục hồi | Có | Không | Liveness thất bại có thể kích hoạt phục hồi |
| Chưa kết nối được database trong vài giây | Có | Có thể tạm chưa Ready | Thường nên phản ánh ở readiness; tránh dùng liveness phụ thuộc trực tiếp database |
| Ứng dụng đang khởi động, nạp cache/migration mất thời gian | Có | Chưa | Dùng startup probe hoặc khoảng đệm phù hợp |
| Process chính đã thoát do lỗi | Không | Không | Kubelet phát hiện tiến trình thoát; không cần liveness để nhận biết |
| Container thiếu memory và bị OOMKilled | Có trước khi bị kill | Không sau khi bị kill | Cần xử lý memory, không phải chỉ tăng ngưỡng liveness |

**Liveness probe** trả lời câu hỏi hẹp: **“Container này có cần được khởi động lại để có cơ hội hồi phục hay không?”** Không nên biến nó thành phép kiểm tra toàn bộ hệ thống phụ thuộc.

Ví dụ, nếu liveness của mọi Pod thanh toán đều yêu cầu cơ sở dữ liệu trả lời, một lần lỗi database có thể khiến **toàn bộ Pod thanh toán bị restart đồng thời**. Các Pod mất cache, mất kết nối và cần khởi động lại, làm sự cố lan rộng. Khi ứng dụng có thể tự kết nối lại với database, readiness nên phản ánh tình trạng tạm không phục vụ, còn liveness nên tiếp tục báo tiến trình còn hoạt động.

## 2. So sánh liveness, readiness và startup probe

Ba probe cùng do **kubelet** thực hiện trên node, nhưng kết quả dẫn tới hành động khác nhau.

| Probe | Câu hỏi | Nếu liên tục thất bại | Tác động trực tiếp |
| --- | --- | --- | --- |
| **Liveness** | Tiến trình có còn hoạt động đúng mức để tự tiếp tục không? | Kubelet khởi động lại container theo cơ chế và chính sách Pod | Có thể cắt request, mất state trong process, tăng `restartCount` |
| **Readiness** | Container có thể nhận traffic ngay bây giờ không? | Container bị đánh dấu NotReady; với Service thông thường, endpoint không được chọn để phục vụ | Không tự yêu cầu restart container |
| **Startup** | Ứng dụng đã hoàn thành giai đoạn khởi động chưa? | Kubelet khởi động lại container nếu vượt ngưỡng startup | Trong lúc startup chưa thành công, liveness và readiness chưa được thực thi như bình thường |

### 2.1. Các mốc trong vòng đời khởi chạy

```mermaid
flowchart TD
    A["Pod được gán node"] --> B["Kubelet khởi chạy container"]
    B --> C{"Có startupProbe?"}
    C -- "Có" --> D["Kiểm tra startup"]
    D -- "Chưa thành công, còn ngưỡng" --> D
    D -- "Thất bại quá ngưỡng" --> R["Dừng/restart container theo chính sách"]
    D -- "Thành công" --> E["Cho phép liveness và readiness"]
    C -- "Không" --> E
    E --> F{"Liveness thành công?"}
    F -- "Không, đủ failureThreshold" --> R
    F -- "Có" --> G["Container tiếp tục chạy"]
    G --> H{"Readiness thành công?"}
    H -- "Có" --> I["Pod có thể Ready khi các điều kiện khác thỏa"]
    H -- "Không" --> J["NotReady, không phải tự restart"]
    I --> E
    J --> E
    R --> B
```

Đây là sơ đồ khái niệm, không phải lịch thực thi đồng bộ: các probe có chu kỳ độc lập, còn việc đưa Pod vào endpoint của Service diễn ra qua các controller và dataplane. Thứ tự chính xác của các sự kiện có thể khác nhau.

**Không có probe** không có nghĩa Kubernetes chắc chắn biết ứng dụng khỏe. Nếu container vẫn chạy và không có readiness probe, kubelet thường coi container Ready sau khi được khởi động thành công; khi đó Service có thể gửi traffic dù ứng dụng thực tế chưa xử lý được.

### 2.2. Khi nào nên phối hợp cả ba?

Giả sử một API cần khoảng 90 giây để nạp mô hình/cấu hình, đôi lúc bị lỗi không thể tự sửa khi chạy lâu:

1. **Startup probe** cho phép khởi động trong một khoảng thời gian thực tế, tránh liveness giết ứng dụng quá sớm.
2. **Readiness probe** kiểm tra khả năng tiếp nhận request: khi Pod chưa Ready, Service thông thường không gửi request mới tới Pod đó.
3. **Liveness probe** kiểm tra một dấu hiệu nhẹ và cục bộ của tiến trình bị kẹt, chỉ kích hoạt restart khi có khả năng restart giải quyết nguyên nhân.

Một endpoint sức khỏe có thể dùng chung địa chỉ cho nhiều probe **chỉ khi ngữ nghĩa thực sự phù hợp**. Trong ứng dụng production, nhiều đội dùng đường kiểm tra riêng như `/health/live` và `/health/ready` để tránh liveness phụ thuộc những thứ chỉ readiness mới cần quan tâm.

## 3. Kubelet thực hiện liveness bằng những cách nào?

Kubernetes hỗ trợ các cơ chế phổ biến sau, được khai báo dưới `containers[].livenessProbe`:

| Cơ chế | Kubelet kiểm tra gì? | Phù hợp với | Lỗi thiết kế thường gặp |
| --- | --- | --- | --- |
| `httpGet` | Gửi HTTP request tới Pod IP, cổng/đường dẫn được cấu hình; trạng thái HTTP 2xx–3xx là thành công | Dịch vụ HTTP/HTTPS có endpoint nhẹ | Endpoint kiểm tra phụ thuộc database ngoài hoặc xác thực người dùng |
| `tcpSocket` | Thử thiết lập kết nối TCP tới Pod IP và cổng | TCP server không có HTTP health endpoint | Port mở nhưng tiến trình vẫn kẹt ở logic ứng dụng |
| `exec` | Chạy lệnh trong container; exit code 0 là thành công | Process nội bộ có lệnh kiểm tra nhanh | Lệnh phụ thuộc shell không có trong image hoặc tốn nhiều CPU |
| `grpc` | Gọi giao thức gRPC Health Checking trên cổng số của Pod | gRPC server triển khai health service chuẩn | Nhầm với HTTP/2 thông thường hoặc endpoint gRPC không triển khai health service |

### 3.1. HTTP liveness

```yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
    scheme: HTTP
  initialDelaySeconds: 10
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Kubelet kết nối tới Pod IP ở cổng 8080, gọi `/health/live` và đánh giá kết quả. HTTP 200 là thành công; 503 thường là thất bại. Các mã trong dải 300 cũng được tính là thành công cho HTTP probe theo quy tắc Kubernetes; nếu ứng dụng redirect đến trang đăng nhập, cần cân nhắc vì kết quả probe có thể không như ý định. HTTP probe **không đi qua Kubernetes Service** để chọn Pod khác.

Không nên tự động yêu cầu token người dùng cho endpoint `/health/live` nếu kubelet không có cách gửi yêu cầu phù hợp. Có thể thêm header tùy nhu cầu bằng `httpHeaders`, nhưng không đưa credential nhạy cảm vào manifest nếu có lựa chọn an toàn hơn. Endpoints liveness thường nên chỉ dùng cho quan sát trạng thái cục bộ.

### 3.2. TCP liveness

```yaml
livenessProbe:
  tcpSocket:
    port: 6379
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Nếu kubelet mở được TCP connection, phép thử được coi thành công. Nhưng việc cổng đang `LISTEN` **không chứng minh ứng dụng xử lý được request hữu ích**. TCP probe phù hợp cho một số workload ít hỗ trợ health endpoint, nhưng cần biết giới hạn tín hiệu.

### 3.3. Exec liveness

```yaml
livenessProbe:
  exec:
    command:
      - /usr/local/bin/check-health
      - --mode
      - liveness
  periodSeconds: 15
  timeoutSeconds: 3
```

Lệnh phải tồn tại bên trong container và trả exit code 0 khi thành công; exit code khác 0 là thất bại. Kubernetes không tự gọi shell để tách chuỗi lệnh; nếu viết `command: ["/bin/sh", "-c", "..."]` thì image phải có shell. Lệnh quá nặng, đọc dữ liệu lớn hoặc gọi dịch vụ ngoài có thể làm probe vừa tốn tài nguyên vừa tạo lỗi giả khi tải tăng.

### 3.4. gRPC liveness

```yaml
livenessProbe:
  grpc:
    port: 50051
    service: liveness
  periodSeconds: 10
  timeoutSeconds: 2
```

Server phải triển khai **gRPC Health Checking Protocol**; việc có server gRPC thông thường không có nghĩa health probe hoạt động. Trường `service` là tên phân biệt phép kiểm tra nếu ứng dụng hỗ trợ, không phải URL path. gRPC probe dùng **cổng số**, không dùng tên cổng, và cơ chế tích hợp này không hỗ trợ khai báo hostname tùy ý hoặc tham số xác thực TLS theo cách của một client gRPC đầy đủ. Khi cần TLS hoặc cơ chế đặc biệt, cân nhắc kiến trúc health endpoint phù hợp và hỗ trợ thực tế của cluster.

## 4. Hiểu tham số thời gian và ngưỡng thất bại

Một livenessProbe thường có các trường:

| Field | Giá trị mặc định thường gặp | Ý nghĩa |
| --- | --- | --- |
| `initialDelaySeconds` | 0 | Thời gian chờ sau khi container bắt đầu trước lần liveness đầu tiên, trong trường hợp không có startup probe ngăn kiểm tra |
| `periodSeconds` | 10 | Khoảng thời gian dự kiến giữa các lần kiểm tra |
| `timeoutSeconds` | 1 | Thời gian tối đa cho một phép kiểm tra thành công |
| `failureThreshold` | 3 | Số lần thất bại liên tiếp trước khi được coi là liveness failure |
| `successThreshold` | 1 | Số lần thành công liên tiếp; **liveness và startup yêu cầu giá trị 1** |
| `terminationGracePeriodSeconds` | Kế thừa từ Pod nếu không đặt ở probe | Thời gian grace khi kubelet yêu cầu dừng container vì probe thất bại (nếu được hỗ trợ) |

Ví dụ:

```yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  initialDelaySeconds: 20
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Giả sử container bắt đầu chạy tại `t=0`, các lần kiểm tra có thể diễn ra **xấp xỉ** từ `t=20s` và cách nhau `10s`. Nếu liên tục thất bại ở ba lần đầu, kubelet có thể quyết định restart khoảng `t=40s`, sau đó còn thời gian kết thúc container và cơ chế backoff. **Không coi công thức đó là lịch chính xác đến từng giây**: thời gian thực chịu ảnh hưởng probe duration, kubelet, độ trễ node và thứ tự xử lý.

### 4.1. Tính ngưỡng startup cho ứng dụng khởi động chậm

Giả sử ứng dụng có thể cần tối đa gần 150 giây để tải dữ liệu ban đầu. Một cấu hình minh họa:

```yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

Với `startupProbe`, thời gian chờ tối đa thường được **ước lượng** bằng `failureThreshold × periodSeconds = 36 × 5 = 180 giây` trước khi bị coi là khởi động thất bại liên tục. Cách ước tính hữu ích để đặt ngân sách thời gian; thời điểm restart thực tế không được cam kết tuyệt đối. Khi startup probe chưa thành công, liveness/readiness không bắt đầu kiểm tra như thông thường; sau khi startup thành công, liveness trở thành cơ chế theo dõi hoạt động lâu dài.

**Không nên chỉ tăng `initialDelaySeconds` thật lớn để giấu thời gian khởi động thay đổi thất thường.** Startup probe mô tả rõ ràng rằng tiến trình đang ở pha khởi động và có thể hoàn thành sớm, sau đó bàn giao cho liveness/readiness.

### 4.2. Chọn ngưỡng từ số liệu thực tế

Cần đo:

- Thời gian khởi động `p50/p95/p99` khi node có tải bình thường và cao.
- Độ trễ health endpoint trong tình huống GC pause, I/O chậm hoặc CPU bị throttling.
- Thời gian ứng dụng cần để tự hồi phục sau mất kết nối/tắc nghẽn tạm thời.
- Mức độ nghiêm trọng của việc restart: ứng dụng mất cache, ngắt giao dịch hay chỉ khởi động lại một worker stateless.

Đặt `timeoutSeconds` quá thấp, `periodSeconds` quá ngắn hoặc `failureThreshold` quá nhỏ có thể khiến phép kiểm tra bị timeout trong tải cao, kích hoạt restart hàng loạt. Ngược lại, ngưỡng quá dài kéo dài thời gian phát hiện deadlock thật. Nên kiểm tra định lượng giữa **thời gian phát hiện lỗi** và **rủi ro restart nhầm**.

## 5. Khi liveness thất bại, kubelet làm gì?

Luồng chính:

1. Kubelet chạy probe theo cấu hình và ghi nhận thành công/thất bại.
2. Khi số lần thất bại liên tiếp đạt `failureThreshold`, kubelet coi container **không còn live** và yêu cầu chấm dứt container đó.
3. Nếu có `preStop` và điều kiện phù hợp, kubelet chạy hook trong quy trình termination. Runtime gửi tín hiệu dừng tới tiến trình chính của container và chờ trong khoảng grace; nếu không dừng đúng hạn, tiến trình có thể bị buộc kết thúc.
4. Kubelet có thể khởi chạy **container mới trong cùng Pod** tùy `restartPolicy`. Nếu thất bại lặp lại, kubelet tăng thời gian chờ giữa các lần thử theo cơ chế exponential backoff.
5. Kubelet cập nhật `containerStatuses` và Events qua API server; người vận hành có thể thấy `restartCount` tăng và `Last State` của container.

```mermaid
sequenceDiagram
    participant APP as Container app
    participant K as Kubelet
    participant CRI as Container runtime
    participant API as Kubernetes API
    K->>APP: Liveness probe
    APP-->>K: Fail hoặc timeout
    K->>APP: Probe lần tiếp theo
    APP-->>K: Fail đủ ngưỡng
    K->>CRI: Yêu cầu terminate container
    CRI-->>APP: Termination signal/grace period
    CRI-->>K: Container cũ kết thúc
    K->>CRI: Start container mới (nếu restartPolicy cho phép)
    CRI-->>K: Trạng thái container mới
    K->>API: Events / containerStatuses / restartCount
```

Mũi tên là mô hình logic. Kubelet, runtime và network plugin thực hiện các thao tác nội bộ có thể khác theo cluster; không phải mọi restart đều hoàn thành ngay sau khi probe fail.

### 5.1. Restart container không đồng nghĩa tạo Pod mới

Khi liveness làm restart một container:

- **Đối tượng Pod có thể vẫn giữ tên, UID, namespace và node**, vì container được tạo lại trong Pod hiện có. `restartCount` trên container tăng.
- **PID và bộ nhớ tiến trình cũ biến mất**. Kết nối TCP, request đang xử lý, cache trong process và mọi công việc chỉ tồn tại trong RAM có thể bị gián đoạn hoặc mất.
- **Các container khác trong cùng Pod không nhất thiết bị restart** khi chỉ một container bị liveness failure. Tuy nhiên, sidecar và ứng dụng có thể chịu ảnh hưởng gián tiếp từ kết nối, file hoặc tài nguyên dùng chung.
- **Volume gắn vào Pod** có hành vi khác writable layer của container: dữ liệu trên volume phù hợp có thể tồn tại sau một lần restart container. Không mặc định mọi file được ghi đều bền vững; `emptyDir` gắn với vòng đời Pod, còn PVC phụ thuộc backend và cấu hình lưu trữ.
- **Pod IP thường được giữ khi chỉ container ứng dụng restart trong cùng sandbox**, nhưng không được lập trình dựa vào giả định đó; nếu Pod sandbox cũng được tái tạo hoặc Pod bị thay thế, IP có thể đổi.

Khi **Pod bị xóa hoặc node mất**, controller như ReplicaSet/Deployment có thể tạo **Pod mới** với UID khác, có thể trên node khác. Đây là tình huống khác với container restart tại chỗ. Cần phân biệt khi phân tích dashboard và log.

### 5.2. RestartPolicy và CrashLoopBackOff

Pod có `restartPolicy` là `Always`, `OnFailure` hoặc `Never`. Với Pod chứa ứng dụng dài hạn do **Deployment** quản lý, template dùng `Always`; kubelet sẽ cố gắng chạy lại container bị dừng, bao gồm do liveness failure. Với Job/Pod khác, restart phụ thuộc chính sách và cách container kết thúc.

`CrashLoopBackOff` **không phải một giá trị của `Pod.status.phase`**. Đây là lý do/trạng thái thường được cột `STATUS` của `kubectl get pods` hiển thị khi container bị khởi động lại nhiều lần và kubelet đang chờ trước lần thử tiếp theo. Phần `Last State` và Events mới giúp phân biệt nguyên nhân: liveness failure, process exit code khác 0, OOMKilled hay lỗi khác.

Đừng coi một Pod `Running` là không restart: Pod có thể đang chạy một container mới sau hàng chục lần restart. Hãy đọc **`RESTARTS`**, `restartCount`, Events và log lần trước.

### 5.3. Vòng lặp restart ảnh hưởng Deployment và Service ra sao?

Giả sử Deployment có ba Pod và mỗi Pod nhận 1/3 lưu lượng. Khi một Pod bị liveness failure:

1. Container đó bị terminate và có thể tạm không sẵn sàng, làm giảm capacity thực tế.
2. Readiness và điều kiện endpoint quyết định việc Service có tiếp tục chọn Pod hay không; quá trình cập nhật EndpointSlice/dataplane diễn ra bất đồng bộ.
3. Request đang xử lý có thể thất bại; các client/gateway có thể phải retry nếu thao tác an toàn để retry.
4. Container khởi chạy lại, phải khởi tạo dependency/cache, vượt startup probe nếu có và trở lại Ready trước khi nhận lưu lượng bình thường.

Nếu **mọi replica** cùng dùng liveness check phụ thuộc một dịch vụ bên ngoài đang lỗi, chúng có thể restart gần đồng thời. Điều này phá vỡ mục tiêu availability, kể cả khi Deployment vẫn giữ `replicas: 3`. Số replica được khai báo **không bảo đảm** số replica Ready.

## 6. Thiết kế liveness endpoint đúng ngữ nghĩa

Liveness tốt cần **nhẹ, ổn định, cục bộ và phản ánh lỗi mà restart có thể khắc phục**.

| Câu hỏi thiết kế | Gợi ý |
| --- | --- |
| Endpoint trả lời dựa trên gì? | Dựa trên heartbeat nội bộ, trạng thái event loop/worker hoặc chỉ báo deadlock được ứng dụng cập nhật |
| Có gọi database/message broker ngoài Pod không? | Thường tránh: sự cố phụ thuộc bên ngoài dễ gây restart cả cụm; phản ánh khả năng nhận traffic ở readiness |
| Khi server đang bận nhưng vẫn xử lý được? | Tránh trả fail vì vượt ngưỡng tải tạm thời; đo latency và điều chỉnh timeout |
| Endpoint có tác dụng phụ không? | Nên idempotent, không tạo giao dịch hay ghi dữ liệu mỗi lần probe |
| Có yêu cầu xác thực người dùng không? | Thiết kế truy cập cho kubelet theo chính sách bảo mật; tránh đưa Secret vào URL/log |
| Hệ thống có lúc khởi động chậm không? | Kết hợp startup probe để tránh restart nhầm trước khi ứng dụng khởi động xong |
| Ứng dụng xử lý dừng có an toàn không? | Hỗ trợ SIGTERM/graceful shutdown, kết thúc request/job, flush state cần thiết |

**Ví dụ logic:** một HTTP server có watchdog nội bộ cập nhật timestamp mỗi khi vòng lặp công việc tiến triển. `/health/live` trả 200 khi tiến trình vẫn có tiến triển trong ngưỡng hợp lý; nếu worker chính deadlock kéo dài, trả 500 để kubelet restart. Trong khi đó `/health/ready` kiểm tra khả năng nhận request hiện tại, chẳng hạn trạng thái khởi tạo và khả năng phục vụ. Không nên gọi các dependency nặng ngay trong `/health/live`.

Liveness không thay thế giám sát chất lượng dịch vụ: **trả 200 chưa chứng minh latency tốt, dữ liệu đúng hoặc không có lỗi nghiệp vụ**. Cần bổ sung metric, log, trace, cảnh báo và kiểm thử end-to-end.

## 7. Thực hành: so sánh Pod khỏe và Pod restart vì liveness sai

Thực hành trên cluster có `kubectl`, quyền tạo namespace/Pod trong môi trường học tập, và worker node có thể tải image nginx công khai. Không chạy ví dụ probe lỗi trên workload production. Bài tập chỉ tạo hai Pod độc lập trong namespace `liveness-lab`.

### 7.1. Tạo namespace riêng

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace liveness-lab
kubectl auth can-i create pods -n liveness-lab
```

Nếu `liveness-lab` đã tồn tại hoặc thuộc người khác, dùng tên namespace riêng được phép quản lý và thay nhất quán trong các lệnh bên dưới. Không xóa resource ngoài phạm vi bài tập.

### 7.2. Tạo manifest `liveness-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-healthy
  labels:
    app: liveness-lab
    case: healthy
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      startupProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        failureThreshold: 12
      livenessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
---
apiVersion: v1
kind: Pod
metadata:
  name: web-unhealthy
  labels:
    app: liveness-lab
    case: unhealthy
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      startupProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        failureThreshold: 12
      livenessProbe:
        httpGet:
          path: /missing-liveness-endpoint
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
```

Phần đầu truy cập đường `/` có sẵn của nginx mặc định, thường trả 200. Phần sau cố tình đặt `livenessProbe` tới đường không tồn tại để nginx mặc định trả 404, trong khi `readinessProbe` vẫn dùng `/`. **Đây là cấu hình lỗi có chủ đích chỉ dành cho namespace lab**.

Khi container `web-unhealthy` khởi động:

- Startup probe thường thành công qua `/`.
- Readiness có thể báo thành công trong khoảng ngắn.
- Liveness liên tiếp nhận 404 từ `/missing-liveness-endpoint`, đủ ba lần sẽ yêu cầu restart.
- Nếu tiếp tục để chạy, container bị restart lặp lại, `restartCount` tăng và có thể xuất hiện `CrashLoopBackOff`.

Lưu ý việc bị restart lặp lại **không chứng minh nginx thật sự hỏng**; đó là hệ quả của probe sai đường dẫn.

### 7.3. Áp dụng và quan sát

```bash
# Kiểm tra schema/admission trên server mà không lưu
kubectl -n liveness-lab apply --dry-run=server -f liveness-lab.yaml

# Tạo hai Pod
kubectl -n liveness-lab apply -f liveness-lab.yaml

# Xem khác biệt READY, STATUS và RESTARTS
kubectl -n liveness-lab get pods -o wide

# Theo dõi trạng thái liên tục; nhấn Ctrl+C để dừng
kubectl -n liveness-lab get pods -w
```

Không có một dòng output duy nhất được bảo đảm; thời gian pull image, scheduling, probe và backoff phụ thuộc môi trường. **Dấu hiệu cần tìm:** `web-healthy` có `RESTARTS` ổn định (thường 0), còn `web-unhealthy` tăng `RESTARTS` và Events ghi liveness failure.

### 7.4. Đọc bằng chứng về nguyên nhân restart

```bash
# Xem Pod Events và trạng thái container
kubectl -n liveness-lab describe pod web-unhealthy

# Xem restartCount, trạng thái hiện tại và trạng thái kết thúc trước đó
kubectl -n liveness-lab get pod web-unhealthy \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{"\n"}{.state}{"\n"}{.lastState}{"\n"}{end}'

# Xem sự kiện trong namespace theo thời gian
kubectl -n liveness-lab get events \
  --sort-by=.metadata.creationTimestamp

# Xem log container hiện tại và log lần chạy trước khi có dữ liệu
kubectl -n liveness-lab logs web-unhealthy -c nginx
kubectl -n liveness-lab logs web-unhealthy -c nginx --previous
```

Trong `describe pod`, tìm sự kiện tương tự `Liveness probe failed: HTTP probe failed with statuscode: 404` và `Container nginx failed liveness probe, will be restarted`. Câu chữ cụ thể thay đổi theo kubelet/phiên bản. `--previous` chỉ có dữ liệu nếu container đã từng restart và runtime còn giữ log.

Với nginx, log có thể có request tới đường kiểm tra trả 404; đừng chỉ nhìn exit code rồi đoán nguyên nhân. `Exit Code` có thể phản ánh cách runtime kết thúc container; cần kết hợp **Events và Last State** để kết luận.

### 7.5. Sửa liveness và xác nhận không còn restart

**Pod hiện có không cho phép tự do cập nhật `livenessProbe` tại chỗ theo mọi kiểu thao tác**; với bài lab này, cách rõ ràng là sửa đường dẫn trong `liveness-lab.yaml` từ:

```yaml
livenessProbe:
  httpGet:
    path: /missing-liveness-endpoint
    port: http
```

thành:

```yaml
livenessProbe:
  httpGet:
    path: /
    port: http
```

Sau đó xóa **đúng Pod lỗi trong lab** và áp dụng lại manifest:

```bash
kubectl -n liveness-lab delete pod web-unhealthy
kubectl -n liveness-lab apply -f liveness-lab.yaml
kubectl -n liveness-lab get pods -w
```

Với Pod mới, `restartCount` bắt đầu từ trạng thái mới; vì vậy **đừng diễn giải việc số đếm về 0 là Pod cũ đã hồi phục**. Trong hệ thống production thường triển khai qua **Deployment**, chỉnh `spec.template.spec.containers[].livenessProbe` và rollout có kiểm soát, thay vì xóa Pod thủ công.

### 7.6. Dọn dẹp

```bash
kubectl -n liveness-lab delete -f liveness-lab.yaml
```

Chỉ xóa namespace nếu **bạn đã tạo riêng** namespace đó cho bài tập và đã xác minh không có tài nguyên/dữ liệu khác:

```bash
kubectl delete namespace liveness-lab
```

## 8. Ảnh hưởng của restart tới dữ liệu và tính sẵn sàng

Liveness failure là một thay đổi runtime, nhưng tác động có thể lan tới người dùng và thành phần khác.

| Thành phần | Tác động của restart | Biện pháp thiết kế |
| --- | --- | --- |
| Request HTTP đang xử lý | Có thể bị cắt giữa chừng, trả lỗi/timeout | Graceful shutdown, readiness ngừng nhận request mới, timeout/retry hợp lý |
| Kết nối TCP/WebSocket/gRPC dài hạn | Bị ngắt, client phải kết nối lại | Backoff reconnect, resume hoặc checkpoint nếu giao thức hỗ trợ |
| Trạng thái trong RAM | Biến mất cùng tiến trình | Lưu trạng thái quan trọng ở hệ thống bền vững; thiết kế stateless khi phù hợp |
| Job hoặc consumer queue | Có thể đang xử lý dở rồi bị dừng | Idempotency, ack sau khi xử lý thành công, retry và cơ chế tránh xử lý trùng |
| Cache local | Mất dữ liệu cache trong process; tăng thời gian warm-up | Dự phòng capacity, startup/readiness phù hợp |
| File thuộc writable layer container | Không được đảm bảo tồn tại khi container mới tạo | Dùng volume/PVC khi cần; lưu ý phạm vi vòng đời `emptyDir` |
| Các Pod khác | Có thể tăng tải khi một Pod mất capacity | Nhiều replica, phân tán node, autoscaling/capacity và quan sát traffic |
| Số liệu quan sát | `restartCount` tăng; thời gian uptime process về lại từ đầu | Theo dõi cả container ID, Pod UID, Events và lịch sử logs |

### 8.1. Graceful shutdown không đồng nghĩa bảo đảm không mất request

Khi container bị chấm dứt, kubelet và runtime dùng quy trình termination của container với **grace period**. Ứng dụng nên bắt tín hiệu dừng, từ chối nhận công việc mới, hoàn tất công việc có thể hoàn tất và đóng kết nối phù hợp. Tuy nhiên:

- Nếu tiến trình không phản hồi tín hiệu dừng, khi hết grace period có thể bị buộc kết thúc.
- Network endpoint và dataplane cần thời gian hội tụ; trong khoảng chuyển tiếp vẫn có thể tồn tại request tới Pod sắp dừng.
- Một số tác vụ kéo dài hơn grace period sẽ bị gián đoạn; cần checkpoint hoặc cơ chế retry/idempotency.

Ví dụ một Pod template có thể đặt:

```yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: app
      image: registry.example.com/example/app:1.0
      livenessProbe:
        httpGet:
          path: /health/live
          port: 8080
        periodSeconds: 10
        failureThreshold: 3
```

Đây là **mảnh Pod spec** và image giả định. `terminationGracePeriodSeconds` đặt khoảng thời gian tối đa cho quy trình dừng bình thường ở mức Pod. Một số phiên bản hỗ trợ đặt grace period riêng cho probe, nhưng cần kiểm tra API/schema của cluster đích. Tăng grace period quá dài cũng có thể kéo dài thời gian phục hồi nếu tiến trình bị deadlock thực sự.

### 8.2. Liveness và rolling update

Với Deployment, quá trình cập nhật image/Pod template cần Pod mới đạt Ready để rollout an toàn theo `maxSurge`, `maxUnavailable` và thiết lập liên quan. Nếu cấu hình liveness quá gắt:

1. Pod mới khởi động rồi bị giết trước khi sẵn sàng.
2. Deployment không có đủ replica Available như mong muốn.
3. Rollout có thể chậm, chạm `progressDeadlineSeconds` hoặc báo `ProgressDeadlineExceeded`.
4. Nếu người vận hành chỉ cố tăng replica mà không sửa probe, có thể tạo thêm nhiều container restart và tăng tải cluster.

Kiểm tra các sự kiện ở mức **Deployment, ReplicaSet và Pod**, không chỉ nhìn `kubectl rollout status`.

## 9. Phân biệt restart do liveness với nguyên nhân khác

| Triệu chứng | Bằng chứng thường gặp | Nhận định hợp lý |
| --- | --- | --- |
| Liveness endpoint trả 500/404/timeout liên tục | `Unhealthy`, `Killing` do liveness trong `kubectl describe pod` | Kiểm tra endpoint, port, ngưỡng, tải và logic health |
| `CrashLoopBackOff` nhưng không có sự kiện liveness failure | `Last State: Terminated`, exit code khác 0, logs lỗi | Có thể process crash vì command/config/bug |
| `Last State: OOMKilled` | Exit reason `OOMKilled`, memory limit/usage | Xem ứng dụng, memory limit/requests, memory leak |
| `ImagePullBackOff` | Events pull image/registry/auth/TLS | Container chưa khởi chạy; liveness chưa phải nguyên nhân |
| Pod `Pending` với `FailedScheduling` | Events tài nguyên/taint/affinity/volume | Scheduler chưa đặt Pod; chưa tới giai đoạn liveness |
| Pod `Running` nhưng `READY 0/1` và không restart | Readiness failure, liveness vẫn thành công | Không phục vụ traffic; kiểm tra readiness/app dependency |
| Restart tăng sau rollout | Pod mới có image/config/probe khác, thời gian startup thay đổi | Đối chiếu revision, startup duration và probe thresholds |
| Nhiều Pod restart cùng thời điểm | Events có thể cùng timeout phụ thuộc chung hoặc cluster resource pressure | Tìm yếu tố chung; tránh coi mỗi Pod là một lỗi độc lập |

### 9.1. Bộ lệnh gỡ lỗi theo thứ tự

```bash
# Xác nhận cluster và namespace trước khi kiểm tra
kubectl config current-context
kubectl -n liveness-lab get pods -o wide

# Đọc sự kiện cụ thể của một Pod
kubectl -n liveness-lab describe pod web-unhealthy
kubectl -n liveness-lab get events \
  --sort-by=.metadata.creationTimestamp

# Kiểm tra probe và status bằng JSONPath
kubectl -n liveness-lab get pod web-unhealthy \
  -o jsonpath='{.spec.containers[0].livenessProbe}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState}{"\n"}'

# Logs hiện tại và lần trước, nếu runtime còn giữ
kubectl -n liveness-lab logs web-unhealthy -c nginx
kubectl -n liveness-lab logs web-unhealthy -c nginx --previous
```

Với Deployment thật, nên bổ sung:

```bash
# Thay <namespace> và <deployment-name> bằng giá trị thật
kubectl -n <namespace> describe deployment <deployment-name>
kubectl -n <namespace> get replicasets
kubectl -n <namespace> rollout status deployment/<deployment-name>
```

Các tên trong dấu ngoặc nhọn là **placeholder**, không chạy nguyên văn trong shell. Để xem metric nếu cluster đã cài Metrics Server hoặc pipeline metric phù hợp:

```bash
kubectl -n liveness-lab top pod
```

`kubectl top` chỉ cung cấp ảnh chụp mức sử dụng hiện tại, không thay dashboard lịch sử. Khi điều tra restart khó tái hiện, cần kết hợp metric thời gian, log ứng dụng, kubelet/CRI logs (nếu có quyền), hình ảnh manifest thực tế và sự kiện rollout.

### 9.2. Ba tình huống chẩn đoán

**Tình huống A — Cứ khoảng vài chục giây container lại restart.** Events ghi HTTP liveness trả 404, nhưng ứng dụng trả 200 ở đường `/`. Nguyên nhân trực tiếp là **sai path probe**. Đổi path sang health endpoint thực tế, triển khai Pod mới và theo dõi `restartCount` cùng số Pod Ready.

**Tình huống B — Sau sự cố database, mọi Pod API restart.** Nếu liveness gọi database và coi không kết nối được là “không sống”, cùng sự cố dependency gây nhiều lần restart. Khi ứng dụng có thể tự reconnect, chuyển kiểm tra dependency sang readiness hoặc cơ chế phục hồi phù hợp; giữ liveness tập trung vào tiến trình cục bộ. Sau đó thử mô phỏng mất database ở môi trường kiểm thử.

**Tình huống C — Pod mới restart trước khi hoàn tất khởi động.** Startup bình thường mất 90–120 giây, liveness bắt đầu sau 10 giây và thất bại ba lần mỗi 10 giây. Pod bị restart trước khi có thể hoàn tất startup. Thêm startup probe với ngân sách đủ thời gian và đo lại startup thực tế; không giải quyết bằng cách tăng `replicas` đơn thuần.

## 10. Checklist vận hành trước khi bật liveness trong production

1. **Xác định triệu chứng restart có thể sửa:** deadlock, tiến trình kẹt không tự hồi phục hoặc lỗi cục bộ cần restart.
2. **Làm endpoint nhẹ và độc lập:** tránh I/O nặng, phụ thuộc trực tiếp database ngoài và điều kiện tải có thể hồi phục.
3. **Phân biệt probe:** readiness điều khiển khả năng nhận traffic; startup bảo vệ giai đoạn khởi động; liveness quyết định restart.
4. **Đo ngưỡng thực tế:** lấy số liệu startup và latency endpoint ở tải cao, cấu hình `periodSeconds`/`timeoutSeconds`/`failureThreshold` vừa đủ.
5. **Chuẩn bị termination:** xử lý signal, request dở dang, job retry, idempotency, không chỉ tăng grace period theo cảm tính.
6. **Dự phòng replica và capacity:** tính đến thời gian restart, warm-up và giới hạn node; probe failure có thể làm giảm số endpoint Ready đồng thời.
7. **Kiểm tra rollout:** thử bản mới ở staging, theo dõi `restartCount`, readiness, rollout, HTTP error rate và latency.
8. **Giới hạn quyền và dữ liệu nhạy cảm:** health endpoint không được tiết lộ credential hoặc trạng thái nội bộ quá chi tiết ra Internet; dùng mạng và policy phù hợp.
9. **Ghi nhận sự kiện dài hạn:** metric restart và cảnh báo khi tăng bất thường; Events có thời gian lưu hạn chế, nên cần giải pháp quan sát lịch sử khi production yêu cầu.
10. **Diễn tập lỗi thật:** mô phỏng tắc nghẽn, startup chậm và dependency outage trong môi trường an toàn để xác nhận probe tạo hành vi phục hồi đúng mong muốn.

## 11. Câu hỏi tự kiểm tra

1. Một ứng dụng vẫn có process nhưng bị deadlock. Vì sao liveness có thể hữu ích? Khi nào restart lại làm tình hình xấu hơn?
2. Readiness thất bại có tự restart container không? Kết quả ảnh hưởng thế nào đến Service?
3. Startup probe giúp giải quyết vấn đề gì mà chỉ tăng số replica không thể xử lý?
4. Với `periodSeconds: 5` và `failureThreshold: 4`, khoảng thời gian thất bại liên tục trước khi kubelet hành động được ước lượng thế nào? Có phải đồng hồ chính xác tuyệt đối không?
5. HTTP liveness trả 404 liên tục nhưng request chính trả 200. Sự cố có thể nằm ở đâu?
6. Container restart trong cùng Pod có bắt buộc tạo đối tượng Pod mới và UID mới không? Những loại trạng thái nào chắc chắn mất khi process kết thúc?
7. Vì sao `CrashLoopBackOff` không đủ để kết luận nguyên nhân là liveness?
8. Một Pod có `Last State: OOMKilled`. Việc tăng `failureThreshold` của liveness có giải quyết gốc rễ không?
9. Vì sao kiểm tra database trong liveness của mọi replica có thể khiến toàn bộ Deployment mất availability cùng lúc?
10. Làm cách nào phân biệt một lần khởi động lại container với một Pod mới được Deployment tạo sau khi Pod cũ bị xóa?
11. Những rủi ro nào xảy ra với WebSocket hoặc consumer queue khi kubelet restart container?

**Gợi ý:** (1) Restart có thể phá deadlock nhưng cũng có thể khuếch đại lỗi tạm thời. (2) Không; readiness tác động tới `Ready` và endpoint phục vụ traffic. (3) Chặn liveness/readiness trong giai đoạn khởi động chậm cho tới khi startup thành công. (4) Ước lượng khoảng `4 × 5 = 20 giây` cho ngân sách kiểm tra thất bại liên tiếp, còn thời gian thực phụ thuộc lần probe đầu và môi trường. (5) Sai path/port của probe hoặc endpoint không phù hợp. (6) Không; process/PID/RAM và kết nối sẽ mất, còn Pod có thể giữ UID. (7) CrashLoopBackOff chỉ nói có retry/backoff; xem Events, Last State và logs. (8) Không; phải điều tra memory. (9) Dependency chung thất bại kích hoạt restart hàng loạt. (10) So sánh Pod UID/container ID/restartCount và ownerReferences. (11) Mất kết nối, công việc chưa ack, cần reconnect/retry/idempotency.

**Ghi nhớ:** **Liveness quyết định khi nào kubelet cần restart container, readiness quyết định khả năng nhận traffic, startup bảo vệ giai đoạn khởi động.** Liveness tốt phát hiện lỗi tiến trình **không thể tự hồi phục**, đặt ngưỡng dựa trên thực tế, và phối hợp với shutdown, retry, monitoring, Deployment rollout để duy trì trạng thái mong muốn mà không tạo thêm downtime.
