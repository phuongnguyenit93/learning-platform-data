# Lựa chọn HTTP, TCP, exec hoặc gRPC probe theo ứng dụng

## 1. Vì sao ứng dụng đang chạy vẫn có thể không khỏe?

Một container có trạng thái `Running` chỉ cho biết tiến trình chính của nó chưa kết thúc. Điều đó **không bảo đảm ứng dụng đã sẵn sàng phục vụ**: web server có thể còn khởi tạo cache, worker đang kẹt deadlock, kết nối đến dependency bị lỗi hoặc gRPC server chưa đăng ký dịch vụ. Kubernetes cần một tín hiệu để quyết định **khi nào đưa Pod vào luồng nhận traffic** và **khi nào nên khởi động lại container không còn phục hồi được**.

Kubernetes hỗ trợ *probe* (phép kiểm tra sức khỏe) ở cấp **container**. Mỗi probe có hai chiều lựa chọn độc lập:

1. **Mục đích kiểm tra:** `startupProbe`, `readinessProbe` hoặc `livenessProbe`.
2. **Cách kiểm tra:** HTTP GET, TCP socket, thực thi lệnh (`exec`) hoặc gRPC health check.

Vì vậy, câu hỏi **“chọn HTTP, TCP, exec hay gRPC?”** phải được trả lời cùng câu hỏi **“dùng cho startup, readiness hay liveness?”**. Chọn sai không chỉ làm báo trạng thái sai mà còn khiến Deployment rollout bị tắc, Service không có endpoint hoặc container bị restart liên tục.

Bài thuộc chương **Sức khỏe và vòng đời**, trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Việc hiểu probe liên kết trực tiếp với mục tiêu triển khai, cập nhật, giám sát, scheduling, networking và khắc phục sự cố workload trên Kubernetes theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Sau bài học, bạn có thể:

- Phân biệt hệ quả của startup, readiness và liveness đối với container, Pod, Service và Deployment.
- Chọn kiểu kiểm tra phù hợp với ứng dụng HTTP, dịch vụ TCP, container worker hoặc gRPC.
- Cấu hình các ngưỡng kiểm tra hợp lý để giảm sai báo động và tránh vòng lặp restart.
- Thực hành trên một cluster thử nghiệm, quan sát readiness thay đổi mà container không bị restart.
- Chẩn đoán probe thất bại từ Events, Pod status, log, cổng lắng nghe và cấu hình mạng.

## 2. Trước hết chọn mục đích: startup, readiness hay liveness?

### 2.1. `startupProbe` — ứng dụng đã khởi động xong chưa?

`startupProbe` dành cho ứng dụng có thời gian khởi tạo dài hoặc biến động, như nạp mô hình, khôi phục state hay warm-up cache. **Khi đã cấu hình startup probe, Kubernetes chưa chạy liveness và readiness probe cho container đó cho đến khi startup probe thành công.** Nếu startup probe thất bại liên tiếp tới `failureThreshold`, kubelet kết thúc container và khởi động lại theo chính sách restart.

Sau lần thành công đầu tiên, startup probe không tiếp tục chạy trong vòng đời của lần khởi động container đó. Từ thời điểm này, liveness và readiness được đánh giá bình thường. Đừng dùng startup probe để kiểm tra việc ứng dụng còn phục vụ request trong suốt thời gian dài.

### 2.2. `readinessProbe` — container có nên nhận traffic lúc này?

Nếu readiness probe thất bại, container được đánh dấu **không Ready**; Pod có thể trở thành `Ready=False`. Với Service có selector, điều này thường khiến Pod bị loại khỏi tập **endpoint sẵn sàng** để nhận traffic mới qua Service. Kubernetes **không tự restart container chỉ vì readiness thất bại**.

Readiness phù hợp để phản ánh tạm thời việc ứng dụng đang warm-up, quá tải, cần drain hoặc mất khả năng phục vụ request. EndpointSlice có thêm thông tin chi tiết như `ready`, `serving` và `terminating`; luồng traffic thực tế còn phụ thuộc Service, gateway, ingress, topology và chính sách định tuyến.

Nếu Pod có nhiều container, tính Ready của Pod còn phụ thuộc trạng thái của các container liên quan và mọi `readinessGates` đã khai báo. Một container phụ trợ không Ready có thể làm Pod không Ready.

### 2.3. `livenessProbe` — container còn có thể tự phục hồi không?

`livenessProbe` trả lời liệu tiến trình ứng dụng có còn hoạt động đúng ở mức cần thiết để tiếp tục chạy hay đã rơi vào tình trạng cần restart. Khi liveness thất bại liên tiếp đủ ngưỡng, kubelet **kết thúc container** và áp dụng restart theo `restartPolicy`.

Liveness **không nên phụ thuộc cứng vào dịch vụ ngoài** như database, message broker hoặc một API ở mạng khác nếu lỗi của dependency không thể giải quyết bằng restart container. Trong trường hợp dependency chung bị gián đoạn, restart hàng loạt có thể làm tình hình xấu hơn và tạo vòng lặp `CrashLoopBackOff`.

### 2.4. So sánh hệ quả

| Cơ chế | Câu hỏi kiểm tra | Khi thất bại đủ ngưỡng | Ví dụ phù hợp |
| --- | --- | --- | --- |
| `startupProbe` | Đã hoàn thành khởi tạo chưa? | Kết thúc container, restart theo chính sách | Ứng dụng Java cần warm-up 60–90 giây |
| `readinessProbe` | Có thể nhận request mới không? | Container không Ready, ảnh hưởng tập endpoint của Service | HTTP API đang đợi nạp cấu hình |
| `livenessProbe` | Có bị treo và cần restart không? | Kết thúc container, restart theo chính sách | Event loop kẹt vĩnh viễn |

```mermaid
flowchart TD
    A["Container bắt đầu chạy"] --> B{"Có startupProbe?"}
    B -->|Có| C{"Startup thành công?"}
    C -->|Chưa, còn lượt| C
    C -->|Thất bại đủ ngưỡng| D["Kubelet kết thúc container; restart theo policy"]
    C -->|Có| E["Cho phép liveness và readiness chạy"]
    B -->|Không| E
    E --> F{"Readiness thành công?"}
    F -->|Không| G["Container không Ready; Service thường không gửi traffic mới"]
    F -->|Có| H["Container Ready; có thể nhận traffic"]
    E --> I{"Liveness thất bại đủ ngưỡng?"}
    I -->|Có| D
    I -->|Không| E
    G --> E
    H --> E
```

Mỗi container có trạng thái probe và số lần restart riêng. `Pod phase: Running` có thể đi cùng `Ready=False`; đây không phải mâu thuẫn.

## 3. Chọn HTTP GET probe khi ứng dụng có endpoint HTTP có ý nghĩa

HTTP probe yêu cầu kubelet gửi một HTTP GET đến **địa chỉ và cổng của Pod** theo cấu hình. Probe thành công khi mã trạng thái HTTP nằm trong khoảng **200–399**; phản hồi `4xx`/`5xx` hoặc không kết nối/timeout được coi là thất bại. Kubernetes kiểm tra **status code**, không dùng body của response để xác định thành công.

Ví dụ một đoạn trong cấu hình container:

```yaml
ports:
  - name: http
    containerPort: 8080
startupProbe:
  httpGet:
    path: /startup
    port: http
  periodSeconds: 5
  failureThreshold: 18
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  failureThreshold: 2
  successThreshold: 2
livenessProbe:
  httpGet:
    path: /live
    port: http
  periodSeconds: 10
  failureThreshold: 3
```

Đây là **đoạn container spec minh họa**; endpoint `/startup`, `/ready`, `/live` chỉ đúng nếu **ứng dụng thật sự triển khai**. Đừng chép các path này vào nginx mặc định hoặc ứng dụng khác khi chúng không tồn tại.

Nên thiết kế endpoint theo mục đích:

- `/startup` chỉ báo thành công sau khi tiến trình hoàn thành khởi tạo thiết yếu.
- `/ready` báo khả năng phục vụ request **hiện tại**; có thể xét trạng thái hàng đợi, warm-up và dependency thật sự bắt buộc để phục vụ.
- `/live` kiểm tra tiến trình còn phản hồi và có thể tự tiếp tục phục vụ; thường phải nhẹ, độc lập với database/Internet để tránh restart dây chuyền.

HTTP probe là lựa chọn đầu tiên nếu ứng dụng đã có HTTP API, vì dễ thể hiện trạng thái **ngữ nghĩa** của dịch vụ thay vì chỉ biết cổng có mở.

### HTTP probe cần lưu ý điều gì?

| Tình huống | Điều cần hiểu |
| --- | --- |
| Ứng dụng bind `127.0.0.1` trong Pod | HTTP probe thông thường nhắm **Pod IP**; nếu không có listener trên interface Pod, probe có thể thất bại dù `curl localhost` trong container thành công |
| HTTP trả `302` hoặc `301` | Mã 3xx có thể được coi thành công; tránh redirect không mong muốn ở health endpoint |
| HTTP trả `503` khi dependency lỗi | Phù hợp với readiness khi không thể phục vụ, nhưng có thể gây restart hàng loạt nếu dùng cho liveness |
| Dùng HTTPS | Đặt `scheme: HTTPS`; kubelet **không kiểm tra chứng chỉ server** của HTTPS probe, nên đừng xem probe như kiểm định TLS |
| Dùng virtual host | Giữ địa chỉ đích là Pod IP; cấu hình header `Host` qua `httpHeaders` nếu ứng dụng cần |
| Health endpoint yêu cầu đăng nhập | Kubelet không tự mang JWT/session người dùng; thiết kế đường kiểm tra riêng ít thông tin, có phạm vi truy cập phù hợp |

Ví dụ HTTP GET với virtual host và cổng số:

```yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
    httpHeaders:
      - name: Host
        value: internal.example.test
  timeoutSeconds: 2
  periodSeconds: 5
```

Không đặt token/bí mật trong `httpHeaders` của manifest chỉ để vượt kiểm tra xác thực. Endpoint health nên trả kết quả nhỏ, ổn định, không tiết lộ trạng thái nội bộ nhạy cảm. Một số proxy/sidecar có thể chặn hoặc chuyển hướng traffic; cần phân biệt lỗi ở ứng dụng và lỗi do proxy.

## 4. Chọn TCP socket probe khi mục tiêu chỉ là kiểm tra cổng đang nhận kết nối

TCP probe thử **thiết lập một kết nối TCP** đến cổng đích trong Pod. Khi handshake kết nối thành công, probe được coi là thành công; nó **không tự gửi yêu cầu giao thức ứng dụng** và không chứng minh một lệnh SQL, HTTP request hay giao dịch message có thể chạy đúng.

```yaml
readinessProbe:
  tcpSocket:
    port: 6379
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
```

Phù hợp với dịch vụ chỉ có TCP listener hoặc khi cần tín hiệu rất đơn giản rằng cổng đã mở. Ví dụ trên là **cấu hình minh họa** cho ứng dụng thật lắng nghe cổng `6379`; không có Redis server nào được tạo tự động chỉ vì khai báo probe.

**Giới hạn:** một tiến trình có thể chấp nhận kết nối TCP nhưng đã treo logic xử lý, chờ dữ liệu không hồi đáp hoặc trả lỗi ứng dụng. Khi đó TCP probe vẫn báo thành công. Nếu cần kiểm tra khả năng xử lý request, ưu tiên HTTP/gRPC health check chính chủ hoặc `exec` nhẹ và phù hợp.

Một lưu ý mạng quan trọng: TCP probe của kubelet không chạy từ bên trong container; đừng dùng `host: localhost` để cố kiểm tra loopback của Pod. Giữ đích thông thường là Pod IP, bảo đảm ứng dụng bind đúng interface và chính sách mạng cho phép kiểm tra.

## 5. Chọn exec probe khi tín hiệu sức khỏe nằm trong container

`exec` probe yêu cầu kubelet chạy **một chương trình bên trong container**. **Exit code `0` là thành công; khác `0` là thất bại.** Kubernetes không đánh giá nội dung stdout/stderr làm tiêu chí thành công.

Ví dụ ứng dụng worker ghi một file marker sau khi nhận đủ cấu hình:

```yaml
readinessProbe:
  exec:
    command:
      - /bin/sh
      - -c
      - test -f /tmp/worker-ready
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

Phù hợp khi:

- Ứng dụng **không có HTTP/gRPC health endpoint** và không thể thêm ngay.
- Có lệnh nội bộ nhẹ, chính xác về readiness, chẳng hạn kiểm tra socket Unix, một file marker hoặc trạng thái tiến trình con.
- Cần kiểm tra logic không thể biểu diễn bằng “cổng mở” đơn thuần.

Đổi lại, mỗi lượt probe sinh thêm tiến trình và tốn CPU/memory. Image dạng `distroless` hoặc `scratch` có thể **không có `/bin/sh`**, `test` hoặc công cụ khác. Với image như vậy, dùng binary health checker được đóng gói sẵn hoặc probe qua HTTP/gRPC/TCP. Các thành phần trong `command` được truyền thành argv; **không có shell tự động** nếu không chỉ định `/bin/sh -c`.

Không dùng exec probe để thực hiện truy vấn nặng, sửa dữ liệu, tải package hoặc gọi API ngoài mỗi vài giây. Lệnh kiểm tra phải **idempotent, chạy nhanh và ít side effect**. Khả năng chạy exec probe là chức năng của kubelet; không đồng nghĩa người dùng nào cũng được `kubectl exec` vào Pod.

## 6. Chọn gRPC probe khi ứng dụng triển khai gRPC Health Checking Protocol

Với ứng dụng gRPC, Kubernetes có thể thực hiện health check gRPC trực tiếp tới Pod theo **giao thức chuẩn `grpc.health.v1.Health`**, thường sử dụng phương thức `Check`. Ứng dụng phải thực sự cài đặt dịch vụ health và trả trạng thái `SERVING` để probe thành công. Việc gRPC server có cổng mở **không tự đồng nghĩa** health check sẽ trả thành công.

Ví dụ đoạn container spec cho ứng dụng gRPC lắng nghe cổng `50051`:

```yaml
ports:
  - name: grpc
    containerPort: 50051
startupProbe:
  grpc:
    port: 50051
    service: app-startup
  periodSeconds: 5
  failureThreshold: 18
readinessProbe:
  grpc:
    port: 50051
    service: app-readiness
  periodSeconds: 5
  failureThreshold: 2
livenessProbe:
  grpc:
    port: 50051
    service: app-liveness
  periodSeconds: 10
  failureThreshold: 3
```

Các chuỗi `app-startup`, `app-readiness` và `app-liveness` chỉ là ví dụ. Bạn phải cấu hình gRPC health server của ứng dụng nhận **đúng tên service** tương ứng và trả `SERVING` khi thích hợp. Nếu không chỉ định `service`, client gửi tên service rỗng; ứng dụng phải xử lý trường hợp đó đúng theo giao thức health.

Khác với HTTP/TCP probe, trường `grpc.port` **phải là số cổng**, không dùng tên cổng như `port: grpc`. Built-in gRPC probe **không hỗ trợ cài đặt TLS hoặc thông tin xác thực riêng** và không dùng hostname tùy ý để kết nối như một gRPC client tổng quát. Vì vậy, cần thiết kế health listener cho đường kiểm tra đáng tin cậy trên Pod IP và đúng cơ chế mạng của môi trường. Xem xét phiên bản Kubernetes đang chạy vì cluster cũ có thể không hỗ trợ tính năng như tài liệu hiện hành.

**Phân biệt rõ:** gRPC health probe kiểm tra tín hiệu sức khỏe do server cung cấp, không nhất thiết gọi nghiệp vụ thật. Nếu ứng dụng chỉ mở gRPC TCP listener nhưng không triển khai chuẩn health, hãy cân nhắc triển khai chuẩn đó hoặc dùng TCP/exec có ý nghĩa phù hợp.

## 7. Ma trận lựa chọn phương thức probe

| Đặc điểm ứng dụng / yêu cầu | Phương thức nên ưu tiên | Lý do và giới hạn |
| --- | --- | --- |
| REST API/web app có endpoint `/health` | **HTTP GET** | Phản ánh trạng thái ứng dụng, dễ tách `live`/`ready` |
| HTTPS app có health endpoint | **HTTP GET + `scheme: HTTPS`** | Dùng đúng giao thức; lưu ý kubelet không xác minh chứng chỉ TLS |
| Dịch vụ gRPC triển khai `grpc.health.v1.Health` | **gRPC** | Nhận tín hiệu `SERVING` theo giao thức chuẩn; yêu cầu cổng số và listener phù hợp |
| Dịch vụ chỉ có cổng TCP, chưa có health API | **TCP socket** | Xác minh có listener, nhưng không xác nhận logic nghiệp vụ |
| Batch worker/consumer không mở cổng | **exec** nếu có lệnh nhẹ, tin cậy | Kiểm tra trạng thái nội bộ; tránh chạy lệnh tốn tài nguyên |
| Image tối giản, không có shell | **HTTP/TCP/gRPC** hoặc binary check có sẵn | `exec` dựa vào `sh` có thể thất bại |
| Ứng dụng khởi động chậm | **startup probe** bằng phương thức sẵn có | Cho phép thời gian khởi tạo mà không bị liveness giết sớm |
| Ứng dụng tạm thời không phục vụ do warm-up/drain | **readiness probe** với điều kiện tương ứng | Ngừng nhận traffic mới mà không restart |
| Tiến trình bị deadlock, chỉ restart mới phục hồi | **liveness probe** với tín hiệu độc lập | Restart nếu thật sự kẹt; tránh phụ thuộc ngoài gây restart hàng loạt |

Một thứ tự quyết định thực tế:

```mermaid
flowchart TD
    A["Chọn mục đích: startup / readiness / liveness"] --> B{"Ứng dụng có health endpoint HTTP?"}
    B -->|Có| C["HTTP GET"]
    B -->|Không| D{"Có gRPC Health protocol?"}
    D -->|Có| E["gRPC"]
    D -->|Không| F{"Có lệnh kiểm tra nội bộ nhẹ, an toàn?"}
    F -->|Có| G["exec"]
    F -->|Không| H{"Cổng TCP mở có đủ ý nghĩa?"}
    H -->|Có| I["TCP"]
    H -->|Không| J["Thiết kế tín hiệu sức khỏe phù hợp trước"]
```

Không phải ứng dụng nào cũng cần cả ba mục đích probe. Một worker chạy đến lúc hoàn thành không nên bị coi là “lỗi liveness” chỉ vì không có listener HTTP; `Job` còn có vòng đời hoàn thành riêng và `restartPolicy` của Pod.

## 8. Điều chỉnh thời gian và ngưỡng để tránh kết luận sai

Các tham số thời gian ảnh hưởng mạnh tới tốc độ phát hiện lỗi và số lần kiểm tra. Những giá trị phổ biến mặc định khi không đặt là `initialDelaySeconds: 0`, `periodSeconds: 10`, `timeoutSeconds: 1`, `failureThreshold: 3` và `successThreshold: 1`; các thuộc tính hỗ trợ cụ thể phụ thuộc loại probe.

| Trường | Ý nghĩa | Gợi ý thiết kế |
| --- | --- | --- |
| `initialDelaySeconds` | Thời gian đợi sau khi container bắt đầu, trước lượt probe đầu | Có thể dùng cho delay đơn giản; với startup biến động thường nên dùng startup probe |
| `periodSeconds` | Khoảng cách kiểm tra dự kiến, tính bằng giây | Không đặt quá nhỏ nếu endpoint tốn tài nguyên |
| `timeoutSeconds` | Thời gian tối đa cho mỗi lượt kiểm tra | Đủ cho mạng/CPU thực tế; mặc định 1 giây dễ quá ngắn |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi xem probe thất bại | Tăng nếu có dao động ngắn, tránh restart do nhiễu |
| `successThreshold` | Số lần thành công liên tiếp để phục hồi sau thất bại | Với readiness có thể lớn hơn 1; với startup/liveness phải là 1 |
| `terminationGracePeriodSeconds` | Grace period khi kubelet kết thúc container; có thể cấu hình phù hợp ở mức Pod hoặc trên liveness/startup theo khả năng phiên bản | Cho ứng dụng thời gian dọn request, nhưng không thay thế readiness/drain |

**Ví dụ tính ngân sách startup:** nếu `startupProbe.periodSeconds: 5` và `failureThreshold: 24`, có khoảng **120 giây** cho các lượt kiểm tra trước khi đạt ngưỡng thất bại; con số thực tế còn phụ thuộc thời điểm probe, timeout và hành vi kubelet. Không xem phép nhân này như cam kết thời gian chính xác.

**Ví dụ phát hiện lỗi liveness:** với `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3`, ba lượt liên tiếp thất bại mới khiến kubelet xử lý restart. Nếu vấn đề xảy ra ngay sau lượt vừa thành công, thời gian phát hiện sẽ khác trường hợp xảy ra ngay trước lượt kế tiếp.

Một số lưu ý tinh chỉnh:

1. Dùng **startup probe** cho ứng dụng cần khởi tạo lâu; đừng tăng `initialDelaySeconds` của liveness vô hạn để che lỗi khởi động.
2. Readiness nên phản ánh **khả năng phục vụ request mới**, tránh trả thất bại vì một dependency không liên quan tới request hiện tại.
3. Liveness phải **ổn định và rẻ**. Không nên chạy kiểm tra tích hợp sâu qua nhiều dịch vụ bên ngoài trong mỗi lượt.
4. Kubelet có thể chạy readiness probe thường xuyên hơn `periodSeconds` khi container chưa Ready, để phát hiện sớm khi bắt đầu sẵn sàng.
5. Nếu sửa threshold quá nhạy, có thể gây `flapping`: endpoint liên tục thêm/bớt Pod; nếu quá lỏng, lỗi kéo dài mới được phát hiện.
6. Probe chỉ kiểm tra **một góc** sức khỏe. SLO, metrics, tracing, logs và synthetic request ngoài cluster vẫn quan trọng.

## 9. Lab thực hành: HTTP startup/readiness/liveness và exec readiness

Lab này chạy trên cluster **kind, minikube hoặc cluster thử nghiệm riêng**, không cần tích hợp cloud và không thay đổi ứng dụng production. Một Deployment nginx minh họa HTTP probe; một Pod BusyBox riêng minh họa readiness bằng `exec`. Để lựa chọn TCP/gRPC, bài cung cấp đoạn cấu hình có thể áp dụng khi **ứng dụng đích hỗ trợ**.

### 9.1. Xác minh context và quyền

Thay `LAB_CONTEXT` trong tất cả ví dụ bằng context thực tế sau khi kiểm tra:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace probe-lab
```

Lệnh cuối dùng để kiểm tra tên `probe-lab` đã tồn tại hay chưa; `NotFound` là bình thường khi chưa tạo. Nếu tên đã được người khác sử dụng, chọn tên namespace riêng và cập nhật nhất quán manifest/lệnh **trước khi tiếp tục**. Bạn cần quyền tạo namespace, Deployment, Service, Pod, đọc Events/log và `exec` trong phạm vi lab.

### 9.2. Tạo workload và health probe HTTP

Lưu nội dung dưới đây thành `probe-demo.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: probe-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: probe-web
  namespace: probe-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: probe-web
  template:
    metadata:
      labels:
        app: probe-web
    spec:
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
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: probe-web
  namespace: probe-lab
spec:
  type: ClusterIP
  selector:
    app: probe-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: probe-exec
  namespace: probe-lab
spec:
  restartPolicy: Always
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
      args:
        - |
          touch /tmp/ready
          sleep 36000
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - test -f /tmp/ready
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 1
        successThreshold: 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Hai điểm cần kiểm tra: nginx mặc định phục vụ trang `/` trên cổng 80, nên HTTP probe của lab có endpoint thực tế để nhận mã `200`; BusyBox tạo file `/tmp/ready` rồi ngủ, nên `test -f` báo thành công. `probe-exec` không có liveness probe; do đó xóa file readiness **không khiến container bị restart**.

Chạy:

```bash
kubectl --context LAB_CONTEXT apply -f probe-demo.yaml
kubectl --context LAB_CONTEXT -n probe-lab rollout status deployment/probe-web
kubectl --context LAB_CONTEXT -n probe-lab wait --for=condition=Ready pod/probe-exec --timeout=120s
kubectl --context LAB_CONTEXT -n probe-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n probe-lab get endpointslices -l kubernetes.io/service-name=probe-web
```

Kỳ vọng: Deployment có một replica Ready, Pod `probe-exec` Ready, Service `probe-web` có một endpoint tới Pod nginx. Khi mới tạo, startup probe có thể chưa thành công ngay; thông qua `rollout status` và `describe` sẽ thấy quá trình trở thành Ready.

### 9.3. Quan sát readiness, số lần restart và Events

```bash
kubectl --context LAB_CONTEXT -n probe-lab get pods -o wide
kubectl --context LAB_CONTEXT -n probe-lab describe pod probe-exec
kubectl --context LAB_CONTEXT -n probe-lab get pod probe-exec -o jsonpath='{.status.containerStatuses[0].ready}{" restartCount="}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl --context LAB_CONTEXT -n probe-lab get events --sort-by=.metadata.creationTimestamp
```

Trường `ready` của container phản ánh readiness hiện tại; `restartCount` dùng để phân biệt **không Ready** và **container đã restart**. Các lệnh JSONPath trên giả định `probe-exec` chỉ có một container, đúng với manifest lab.

Để chứng minh readiness thất bại **không tự restart** container, trong cluster lab xóa marker:

```bash
kubectl --context LAB_CONTEXT -n probe-lab exec pod/probe-exec -c worker -- rm /tmp/ready
kubectl --context LAB_CONTEXT -n probe-lab get pod probe-exec -w
```

Quan sát trong terminal `-w` cho đến khi trạng thái hiển thị `0/1` Ready; nhấn `Ctrl+C` để dừng **lệnh theo dõi**. Pod có thể tiếp tục `Running`, và `restartCount` không tăng chỉ vì readiness probe thất bại.

Khôi phục marker:

```bash
kubectl --context LAB_CONTEXT -n probe-lab exec pod/probe-exec -c worker -- touch /tmp/ready
kubectl --context LAB_CONTEXT -n probe-lab wait --for=condition=Ready pod/probe-exec --timeout=60s
kubectl --context LAB_CONTEXT -n probe-lab get pod probe-exec -o wide
```

Kỳ vọng: Pod trở lại Ready khi file tồn tại. Bài thử cố tình thay file tạm trong container lab; **không dùng cách chỉnh sửa thủ công trạng thái container làm biện pháp vận hành production**.

### 9.4. Truy cập HTTP qua Service

Ở terminal thứ nhất:

```bash
kubectl --context LAB_CONTEXT -n probe-lab port-forward service/probe-web 8080:80 --address 127.0.0.1
```

Ở terminal thứ hai, mở `http://127.0.0.1:8080` bằng trình duyệt hoặc chạy:

```bash
curl http://127.0.0.1:8080/
```

Trong PowerShell, `curl` có thể là alias của lệnh khác tùy phiên bản; cũng có thể dùng `Invoke-WebRequest http://127.0.0.1:8080/`. Kỳ vọng nhận trang HTML chào nginx. Dừng phiên port-forward bằng `Ctrl+C`.

Lệnh `port-forward` chỉ mở đường hầm cục bộ tạm thời. **Readiness của Service** ảnh hưởng việc định tuyến thông thường qua endpoint, còn port-forward là cơ chế phục vụ kiểm tra; đừng dựa vào port-forward để chứng minh lưu lượng production đang đi đúng.

### 9.5. Thử thay HTTP bằng TCP probe: hiểu giới hạn

Nếu cần quan sát TCP thay vì HTTP, trong `probe-demo.yaml` sửa riêng `readinessProbe` của container `nginx` thành:

```yaml
readinessProbe:
  tcpSocket:
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

Giữ nguyên các phần khác rồi `kubectl apply -f probe-demo.yaml`. Cách này tạo thay đổi Pod template của Deployment nên Kubernetes thực hiện rollout và có thể tạo **Pod mới**; hãy quan sát:

```bash
kubectl --context LAB_CONTEXT apply -f probe-demo.yaml
kubectl --context LAB_CONTEXT -n probe-lab rollout status deployment/probe-web
kubectl --context LAB_CONTEXT -n probe-lab get pods -o wide
```

Thử nghiệm này cho thấy TCP probe chỉ kiểm tra nginx còn mở cổng 80. Nó **không phát hiện** nếu nginx trả mã HTTP lỗi nhưng vẫn chấp nhận kết nối. Khi mục tiêu là khả năng phục vụ HTTP, probe HTTP với endpoint có ý nghĩa vẫn chính xác hơn.

### 9.6. gRPC probe: áp dụng khi có ứng dụng thật hỗ trợ

Lab nginx không có gRPC Health service, nên **không thay `readinessProbe` của nginx bằng gRPC**: kết quả sẽ là thất bại do sai giao thức. Để thực hành gRPC, cần triển khai một ứng dụng gRPC có listener Pod IP ở cổng số (ví dụ `50051`) và hỗ trợ `grpc.health.v1.Health/Check`, sau đó gắn đoạn `grpc` ở mục 6 vào Pod template của ứng dụng đó.

Kiểm tra server có trả `SERVING` cho service name được khai báo; dùng log, Events và `describe pod` để thấy sự khác nhau giữa `SERVICE_UNKNOWN`, `NOT_SERVING`, timeout và không thể kết nối. Không nên nhầm health RPC với lệnh gRPC nghiệp vụ hoặc với thử cổng TCP.

### 9.7. Dọn môi trường

Sau khi hoàn tất và **chắc chắn namespace `probe-lab` chỉ chứa tài nguyên của bài này**:

```bash
kubectl --context LAB_CONTEXT delete namespace probe-lab --wait=false
kubectl --context LAB_CONTEXT get namespace probe-lab
```

Namespace có thể tạm ở `Terminating` trước khi biến mất. Nếu còn resource/finalizer, đọc `describe namespace` và các đối tượng còn lại trước khi can thiệp. Không xóa toàn cluster nếu còn bài lab khác.

## 10. Khi probe thất bại: runbook chẩn đoán

Một thông điệp `Unhealthy` từ Events chỉ nói probe thất bại; cần xác minh đúng **nguyên nhân ở ứng dụng, listener, mạng hay cấu hình**.

### Bước 1 — Xác định container và loại probe đang thất bại

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n probe-lab get pods -o wide
kubectl --context LAB_CONTEXT -n probe-lab describe pod TEN_POD
kubectl --context LAB_CONTEXT -n probe-lab get pod TEN_POD -o yaml
kubectl --context LAB_CONTEXT -n probe-lab get events --sort-by=.metadata.creationTimestamp
```

`TEN_POD` là placeholder phải thay bằng tên Pod thật. Trong `describe`/Events, chú ý `Readiness probe failed`, `Liveness probe failed`, `Startup probe failed` và lỗi như `connection refused`, `context deadline exceeded`, mã HTTP hoặc command exit code. `get pod -o yaml` cho biết cấu hình và `containerStatuses`, không chỉ cột `STATUS`.

### Bước 2 — So khớp probe với tiến trình thật

| Triệu chứng | Khả năng thường gặp | Cách xử lý |
| --- | --- | --- |
| HTTP probe trả `404` | Path health không tồn tại | Sửa `path` cho đúng endpoint được ứng dụng triển khai |
| HTTP probe trả `503` | App chủ động báo chưa sẵn sàng hoặc dependency bắt buộc lỗi | Xem log/metrics và mục đích readiness/liveness trước khi thay threshold |
| HTTP probe trả `301/302` nhưng Ready | 3xx được coi là thành công | Dùng endpoint trả mã rõ ràng, tránh redirect che lỗi |
| `connection refused` | App chưa lắng nghe, sai cổng, chỉ bind `127.0.0.1` | Xem port, bind address và thời điểm khởi động |
| `timeout` khi node/Pod quá tải | Timeout quá nhỏ, CPU bị throttling, handler bị kẹt hoặc network chậm | Đo latency thực tế, kiểm tra resources, tăng timeout có cơ sở |
| TCP báo khỏe nhưng người dùng gặp HTTP 500 | Cổng vẫn chấp nhận kết nối nhưng logic ứng dụng lỗi | Chuyển sang HTTP/gRPC health endpoint có ý nghĩa |
| `exec` trả `exit code 127` hoặc lỗi thiếu binary | Image không có shell/checker | Sửa argv cho đúng binary hoặc dùng kiểu probe khác |
| `exec` thường xuyên chậm | Script làm I/O, subprocess nặng hoặc treo | Đơn giản hóa health command, xem timeout và CPU |
| gRPC báo `unimplemented`/`SERVICE_UNKNOWN` | Server không hỗ trợ chuẩn Health hoặc service name sai | Triển khai Health/Check, kiểm tra `service` và số cổng |
| Pod không Ready nhưng không restart | Readiness thất bại | Điều tra điều kiện phục vụ; đây có thể là hoạt động đúng |
| Container restart liên tục, `CrashLoopBackOff` | Liveness/startup thất bại hoặc tiến trình tự thoát/OOM | Xem `lastState`, `restartCount`, `logs --previous` và Events |
| Readiness từ Service không có endpoint | Pod không Ready hoặc selector không khớp | `get pods --show-labels`, `get endpointslices` và Service selector |

Lệnh kiểm tra nguồn log và trạng thái (chỉ khi bạn có quyền trong namespace tương ứng):

```bash
kubectl --context LAB_CONTEXT -n probe-lab logs pod/TEN_POD -c TEN_CONTAINER --tail=100
kubectl --context LAB_CONTEXT -n probe-lab logs pod/TEN_POD -c TEN_CONTAINER --previous --tail=100
kubectl --context LAB_CONTEXT -n probe-lab get endpointslices
kubectl --context LAB_CONTEXT -n probe-lab get deployment probe-web -o yaml
```

`TEN_CONTAINER` là tên container thực. `--previous` chỉ hoạt động khi có phiên container trước trong **cùng Pod** và log vẫn còn. Nếu không có lần restart trước, lệnh có thể trả lỗi; đó không chứng minh probe tốt/xấu.

### Bước 3 — Đánh giá ảnh hưởng vận hành rồi sửa trạng thái mong muốn

Khi readiness thất bại, traffic mới có thể không được gửi tới Pod qua Service; khi liveness thất bại, kubelet có thể restart container và ảnh hưởng tính sẵn sàng; khi startup thất bại, ứng dụng có thể chưa hoàn thành khởi tạo trước khi bị kết thúc. Hãy xác định nhóm tác động trước khi sửa.

Sửa manifest/Helm/GitOps ở **nguồn trạng thái mong muốn**, review và rollout theo quy trình, rồi quan sát `rollout status`, Pod conditions, Events, metrics, lưu lượng và tỉ lệ lỗi. Một lệnh `kubectl edit` vội trên workload do GitOps quản lý có thể bị ghi đè ở vòng reconcile tiếp theo.

Không nên “chữa” `CrashLoopBackOff` bằng cách gỡ tất cả probe hoặc tăng timeout vô hạn. Nếu endpoint chưa tồn tại, cần sửa thiết kế health check; nếu CPU nghẽn, cần xem requests/limits, tài nguyên node và hành vi ứng dụng; nếu dependency chung bị lỗi, cần tránh dùng lỗi đó làm lý do restart hàng loạt.

## 11. Tình huống tự kiểm tra

1. **API HTTP còn trả 200 ở `/live` nhưng phải tạm ngừng nhận request mới.** Dùng readiness để trả thất bại trong thời gian drain; liveness vẫn thành công, tránh restart vô ích.
2. **Ứng dụng JVM cần 75 giây warm-up, liveness sau 10 giây thường gây restart.** Dùng startup probe với ngân sách đủ dài; liveness/readiness chỉ bắt đầu sau startup thành công.
3. **Dịch vụ TCP chấp nhận kết nối nhưng mỗi yêu cầu nghiệp vụ đều timeout.** TCP probe quá nông; thêm HTTP/gRPC health endpoint có ý nghĩa hoặc exec check nhẹ phù hợp.
4. **Một gRPC server có Health/Check nhưng manifest dùng `port: grpc`.** Sai vì gRPC probe yêu cầu **cổng số**; dùng `port: 50051` và service name khớp server.
5. **Container BusyBox không mở cổng, sẵn sàng khi có file marker.** Exec readiness với `test -f` là lựa chọn phù hợp; không cần tạo web server chỉ để phục vụ probe.
6. **Readiness thất bại nhưng `restartCount` không đổi.** Đây là hành vi đúng: readiness ảnh hưởng Ready/endpoints, không trực tiếp restart container.
7. **Liveness kiểm tra database; database mất kết nối khiến mọi Pod restart.** Cần tách dependency tạm thời vào readiness nếu thực sự cần và giữ liveness độc lập với dependency ngoài.
8. **Web server chỉ bind `127.0.0.1:8080`; `curl localhost` trong Pod thành công nhưng HTTP probe từ kubelet thất bại.** Xác minh listener trên Pod IP; cấu hình bind trên interface phù hợp hoặc thiết kế cách kiểm tra khác.
9. **HTTP health endpoint trả redirect 302 khi ứng dụng chưa sẵn sàng.** 302 nằm trong dải được tính thành công; cần endpoint trả 503 hoặc trạng thái phù hợp khi chưa Ready.
10. **Image distroless không có `/bin/sh` mà exec probe gọi `sh -c`.** Probe không chạy được. Dùng chương trình health checker có sẵn hoặc HTTP/TCP/gRPC phù hợp.

### Ghi nhớ

- **Chọn mục đích trước phương thức:** startup để chờ khởi tạo; readiness để điều khiển nhận traffic; liveness để khởi động lại container thật sự bị kẹt.
- **HTTP** cho health endpoint có ý nghĩa; **gRPC** cho server triển khai chuẩn Health/Check; **TCP** cho tín hiệu cổng đang mở; **exec** cho kiểm tra nội bộ nhẹ và tin cậy.
- Probe **không phải phép kiểm tra đầy đủ mọi dependency**; dùng log, metrics, traces và quan sát SLO để đánh giá hệ thống.
- Cấu hình `periodSeconds`, `timeoutSeconds`, `failureThreshold` và `successThreshold` theo số đo thực; dùng startup probe khi thời gian khởi động dài và biến động.
- Khi chẩn đoán, kiểm tra **Events, container status, địa chỉ bind, path/port, EndpointSlice và log** trước khi chỉnh thresholds.
- Duy trì **trạng thái mong muốn** qua manifest/controller và chạy lab trên context, namespace riêng với quyền phù hợp.

Một probe hữu ích phải phản ánh **một quyết định Kubernetes có thể hành động đúng**: cho Pod nhận traffic, chờ khởi động hay restart khi thật sự cần. Thiết kế tín hiệu sức khỏe theo quyết định đó giúp các Deployment ổn định hơn trong cập nhật, mở rộng và xử lý sự cố.
