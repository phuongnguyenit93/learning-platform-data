# Startup probe cho ứng dụng cần thời gian khởi tạo

> **Chương:** Sức khỏe và vòng đời  
> **Bối cảnh:** Kubernetes điều phối Pod theo trạng thái mong muốn, nhưng không tự biết ứng dụng cần bao lâu để nạp cấu hình, khởi tạo JVM, làm nóng cache, xây chỉ mục hay hoàn tất bước chuẩn bị. Nếu dùng `livenessProbe` quá sớm, kubelet có thể liên tục khởi động lại một tiến trình vẫn đang khởi tạo hợp lệ. **`startupProbe`** giải quyết trường hợp đó bằng cách dành một khoảng thời gian có giới hạn để ứng dụng hoàn tất startup, trước khi bật các kiểm tra readiness/liveness thông thường.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mục đích và phản ứng của `startupProbe`, `readinessProbe`, `livenessProbe`.
2. Mô tả thứ tự kiểm tra của kubelet khi có startup probe, bao gồm trạng thái chờ, thành công, thất bại và container restart.
3. Thiết kế endpoint báo **đã hoàn tất khởi tạo**, tránh trả thành công quá sớm và không đánh đồng startup với mọi dependency nghiệp vụ.
4. Chọn `periodSeconds`, `failureThreshold`, `timeoutSeconds` và các tham số khác dựa trên phân bố thời gian khởi động thực tế.
5. Triển khai một Deployment có startup chậm, kiểm tra bằng `kubectl`, và tái hiện hiện tượng restart khi cửa sổ startup không đủ.
6. Phân biệt vấn đề startup với image pull, init container, scheduling, OOM, lỗi ứng dụng và readiness kéo dài.
7. Áp dụng an toàn cho rolling update, nhiều container trong cùng Pod, service traffic, HPA và hoạt động vận hành production.

---

## 1. Vì sao ứng dụng khởi động chậm dễ bị restart nhầm?

Giả sử một Java API có các công việc khi khởi động:

1. JVM khởi chạy và nạp class.
2. Dependency-injection framework tạo bean.
3. Ứng dụng đọc cấu hình và lấy thông tin cần thiết từ hệ thống khác.
4. Connection pool khởi tạo; ứng dụng làm nóng dữ liệu hoặc cache.
5. HTTP server mở cổng và hoàn tất các bước startup cần thiết.
6. Ứng dụng sẵn sàng nhận request.

Một Pod vừa được tạo **không nhất thiết phục vụ HTTP ngay**. Nếu bạn cấu hình liveness kiểm tra cổng HTTP từ thời điểm quá sớm, kết quả có thể là:

```text
0s     Container bắt đầu
5s     Liveness: connection refused
10s    Liveness: connection refused
15s    Liveness: connection refused
        → kubelet kết luận container không sống và restart
0s     Tiến trình mới khởi động lại từ đầu
...
```

Nếu ứng dụng thật sự cần khoảng 40 giây để mở cổng, mỗi lần restart ở mốc ~15 giây khiến nó **không bao giờ chạm tới trạng thái sẵn sàng**. Qua nhiều lần, bạn có thể thấy `CrashLoopBackOff` và số restart tăng dù image, mã và tài nguyên có thể không hỏng.

Đây là sự cố do **lifecycle probe được thiết kế sai**: liveness đang đặt câu hỏi “ứng dụng có khỏe sau khi chạy ổn định không?” vào lúc ứng dụng còn đang hoàn thành giai đoạn khởi động.

### 1.1. Kubernetes chỉ hiểu tín hiệu được cấu hình

Kubelet không tự đoán được ứng dụng đang ở bước “loading”, “warming up” hay “hung”. Nó thực hiện probe mà bạn khai báo và phản ứng theo kết quả.

| Quan sát | Có thể có nhiều ý nghĩa |
| --- | --- |
| Cổng TCP chưa mở | Ứng dụng đang khởi động hợp lệ, bị kẹt, crash hoặc cấu hình sai cổng |
| HTTP 503 | Dịch vụ chưa sẵn sàng, dependency lỗi hoặc chủ động từ chối traffic |
| HTTP 200 | Endpoint probe thành công; **chưa chắc** nghiệp vụ end-to-end đúng |
| Container `Running` | Tiến trình container đang chạy; **không đồng nghĩa** Pod đã `Ready` |
| Pod có IP | Network sandbox được tạo; **không đồng nghĩa** endpoint ứng dụng đã hoạt động |
| Probe timeout | Có thể do CPU quá tải, quá trình startup lâu, network, HTTP handler hoặc timeout quá ngắn |

Muốn kubelet phản ứng đúng, **ứng dụng phải cung cấp tín hiệu đúng ngữ nghĩa** và đội vận hành phải đặt ngưỡng phù hợp với dữ liệu thực tế.

### 1.2. Startup probe là một “cổng bảo vệ” có giới hạn

`startupProbe` không có nhiệm vụ kéo dài vô hạn thời gian chờ. Nó cho phép ứng dụng có thời gian khởi động và **ngăn liveness/readiness được thực thi trước khi startup probe thành công**. Khi startup probe vượt ngưỡng thất bại, kubelet kết thúc container theo cơ chế probe và áp dụng hành vi restart phù hợp với Pod.

**Mục tiêu:** tránh restart nhầm vì khởi động chậm, **không** bỏ qua lỗi startup thật.

---

## 2. Ba loại probe và cách phối hợp

### 2.1. Startup, readiness và liveness khác nhau ở câu hỏi

| Probe | Câu hỏi chính | Khi chưa thành công/thất bại | Tác động |
| --- | --- | --- | --- |
| **`startupProbe`** | “Container đã hoàn tất startup chưa?” | Kubelet tiếp tục thử trong ngưỡng cho phép; sau ngưỡng thất bại sẽ kết thúc/restart container theo policy | Trì hoãn liveness và readiness cho đến khi startup thành công |
| **`readinessProbe`** | “Container có thể nhận công việc mới ngay lúc này không?” | Trạng thái `Ready` của container không đạt | Có thể khiến Pod không được chọn làm endpoint sẵn sàng của Service |
| **`livenessProbe`** | “Container có bị kẹt đến mức cần restart không?” | Sau số lần thất bại cho phép, kubelet restart container | Phục hồi một số tình trạng không còn hoạt động |

Ba probe **không thay thế nhau**:

- **Startup:** chủ yếu xử lý *giai đoạn một lần khi container bắt đầu chạy*.
- **Readiness:** có thể chuyển qua lại giữa thành công và thất bại **trong suốt vòng đời container**.
- **Liveness:** nên chỉ thất bại khi restart container là phản ứng hợp lý.

Kubernetes không kiểm tra logic nghiệp vụ, giao dịch hay chất lượng kết quả nếu endpoint probe của bạn không phản ánh các vấn đề đó.

### 2.2. Trình tự khi có `startupProbe`

```mermaid
flowchart TD
    A["Kubelet khởi động container"] --> B["Thực hiện startupProbe"]
    B --> C{"Startup thành công?"}
    C -->|Chưa, còn lượt thử| D["Chờ chu kỳ tiếp theo"]
    D --> B
    C -->|Thất bại vượt ngưỡng| E["Kết thúc container theo cơ chế probe"]
    E --> F["Restart/backoff theo Pod và kubelet"]
    F --> A
    C -->|Có| G["Ngừng startupProbe cho lần chạy này"]
    G --> H["Bật readinessProbe và livenessProbe nếu đã cấu hình"]
    H --> I{"Readiness đạt?"}
    I -->|Chưa| J["Pod chưa sẵn sàng phục vụ theo điều kiện readiness"]
    I -->|Có| K["Container Ready; Pod xét các điều kiện khác"]
    J --> H
    K --> H
```

Sơ đồ giản lược, các probe sau startup được thực thi theo lịch riêng; không phải liveness và readiness cùng chạy đúng một thời điểm. Container mới sau restart phải vượt qua startup probe **lại từ đầu**.

**Quy tắc quan trọng:** Sau khi startup probe **đã thành công**, kubelet **không dùng startup probe nữa cho lần chạy container đó**. Nếu ứng dụng về sau tạm thời không thể xử lý traffic, readiness/liveness mới là cơ chế phản ứng phù hợp.

### 2.3. Đọc qua một trục thời gian

Giả sử ứng dụng cần khoảng 40 giây để trả HTTP 200 ở `/startup`, dùng:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 12
```

Diễn giải:

```text
Container started
   |
   | 0–40s: startupProbe chưa thành công, kubelet tiếp tục kiểm tra
   |        readiness/liveness chưa được kích hoạt
   |
   | ~40s: /startup trả thành công
   |        startupProbe kết thúc cho lần chạy này
   v
Readiness/liveness bắt đầu kiểm tra theo lịch
   |
   +-- /ready thành công → container có thể được xem là Ready
   |
   +-- /live thất bại đủ ngưỡng → kubelet restart container
```

`12 × 5 = 60 giây` là **ước lượng thực dụng** cho ngân sách startup, **không phải deadline thời gian thực chính xác đến từng giây**. `initialDelaySeconds`, thời điểm lần kiểm tra đầu, `timeoutSeconds`, scheduling của kubelet và thời gian thực thi probe có thể ảnh hưởng mốc quan sát.

### 2.4. Vì sao chỉ tăng `initialDelaySeconds` cho liveness không luôn là tối ưu?

Bạn có thể thử:

```yaml
livenessProbe:
  httpGet:
    path: /live
    port: 8080
  initialDelaySeconds: 60
```

Cách này trì hoãn **theo đồng hồ** mà không quan sát ứng dụng đã khởi động xong chưa. Nếu ứng dụng khởi động sau 10 giây, liveness vẫn chờ; nếu lần khác cần 90 giây, liveness có thể kiểm tra quá sớm.

Khi có `startupProbe`, bạn định nghĩa một **ngân sách tối đa** và dừng chờ ngay khi tín hiệu startup đạt. Đây là lựa chọn phù hợp hơn cho những ứng dụng có thời gian khởi động biến thiên rõ rệt.

Không dùng nhiều độ trễ `initialDelaySeconds` lớn trên cả startup và liveness mà chưa hiểu kết quả, vì có thể vô tình làm hệ thống phát hiện lỗi quá chậm.

---

## 3. Thiết kế endpoint startup phản ánh đúng trạng thái

### 3.1. Endpoint `/startup` nên trả về điều gì?

Một endpoint startup tốt trả thành công khi ứng dụng đã hoàn tất các bước bắt buộc để chuyển sang giai đoạn vận hành, ví dụ:

- Configuration và dependency injection cần thiết đã hoàn thành.
- Web server và các luồng xử lý trọng yếu đã khởi tạo.
- Các tác vụ khởi tạo bắt buộc **cho tiến trình này** đã kết thúc.
- Ứng dụng có khả năng bắt đầu tham gia kiểm tra readiness/liveness bình thường.

Khi chưa hoàn tất, endpoint nên trả mã **không thành công** hoặc chưa thể kết nối đến cổng (tùy kiến trúc). Sau khi startup thành công, endpoint đó thường không cần được dùng để đo trạng thái liên tục nữa.

**Không nên** trả HTTP 200 chỉ vì socket đã mở nếu phần bắt buộc của startup vẫn đang chạy và tiến trình chưa thể chuyển sang trạng thái vận hành.

### 3.2. Phân biệt startup với readiness trong hệ thống có dependency

Ví dụ dịch vụ `orders` có ba bước:

1. Nạp configuration và dựng HTTP router.
2. Khởi tạo connection pool/các thành phần nền.
3. Kết nối database để phục vụ đơn hàng.

Có nhiều thiết kế hợp lệ:

- `/startup` chỉ thành công khi **các bước khởi tạo bắt buộc không thể bỏ qua** đã hoàn tất.
- `/ready` trả thành công khi API **có thể nhận request mới một cách hợp lý**; có thể tính đến dependency quan trọng tùy kiến trúc.
- `/live` phản ánh tiến trình còn hoạt động và có triển vọng phục hồi mà **không cần restart**.

Nếu database tạm mất kết nối 10 giây, có thể hợp lý để `/ready` chuyển thành thất bại nhưng `/live` vẫn thành công. Khi kết nối hồi phục, Pod trở lại `Ready` **không cần restart**.

Nếu bạn cho `/live` phụ thuộc trực tiếp vào database, một sự cố database có thể làm hàng loạt Pod cùng restart, tăng tải hồi phục và kéo dài outage. **Liveness thường nên là tín hiệu ổn định, tập trung vào trạng thái tiến trình.**

### 3.3. Không biến startup probe thành công cụ che giấu lỗi

Những điều không thể giải quyết chỉ bằng tăng `failureThreshold`:

- `ImagePullBackOff`: container chưa chạy do image không tải được.
- `FailedScheduling`: Pod chưa được gán node.
- Init container lỗi: app container chưa bắt đầu.
- `OOMKilled`: thiếu bộ nhớ trong quá trình startup.
- Cấu hình sai port hoặc path: probe luôn thất bại dù ứng dụng khỏe.
- Deadlock hoặc migration bị kẹt vĩnh viễn.
- Kết nối dependency không thể hồi phục vì credential sai.
- `FailedMount`: Pod chưa mount được volume cần thiết.

Tăng ngân sách startup chỉ có ý nghĩa khi ứng dụng **thật sự cần thêm thời gian** và có bằng chứng sẽ hoàn tất trong giới hạn chấp nhận được.

### 3.4. Chọn giữa HTTP, TCP, exec và gRPC

Kubernetes hỗ trợ các cơ chế kiểm tra khác nhau cho startup probe.

| Kiểu probe | Ví dụ | Khi dùng | Điểm cần lưu ý |
| --- | --- | --- | --- |
| HTTP GET | `httpGet: {path: /startup, port: 8080}` | Ứng dụng có endpoint báo trạng thái | Kiểm tra đúng cổng/path và ý nghĩa HTTP response |
| TCP socket | `tcpSocket: {port: 8080}` | Mở cổng là điều kiện startup đủ ý nghĩa | TCP connect thành công không chứng minh logic ứng dụng đã sẵn sàng |
| Exec | `exec: {command: [...]}` | Có thể đánh giá trạng thái bằng script/binary trong container | Lệnh phải có trong image, timeout hợp lý, tránh tiêu thụ tài nguyên quá nhiều |
| gRPC | `grpc: {port: 50051}` | Ứng dụng hỗ trợ gRPC Health Checking Protocol | Cần gRPC health endpoint, cổng số và khả năng hỗ trợ của cluster |

Ví dụ HTTP:

```yaml
startupProbe:
  httpGet:
    path: /internal/startup
    port: http
  periodSeconds: 5
  failureThreshold: 24
```

Ví dụ TCP:

```yaml
startupProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 5
  failureThreshold: 12
```

Ví dụ exec:

```yaml
startupProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /run/app-started
  periodSeconds: 5
  failureThreshold: 12
```

Ví dụ gRPC:

```yaml
startupProbe:
  grpc:
    port: 50051
    service: startup
  periodSeconds: 5
  failureThreshold: 12
```

Các đoạn trên là **mảnh cấu hình**, không phải manifest Pod độc lập. Đối với gRPC, service name phải phù hợp với cách ứng dụng triển khai gRPC health check; gRPC probe không hỗ trợ named port như HTTP probe. Exec có thể không chạy trên image distroless vì không có `sh`; HTTP/gRPC thường thuận tiện hơn.

**Đặc điểm HTTP:** kubelet xem mã phản hồi 200–399 là thành công theo cơ chế HTTP probe. Do đó đừng vô tình trả redirect 302 tới trang đăng nhập nếu đó không phải tín hiệu startup mong muốn; hãy dùng endpoint nội bộ đơn giản, có ngữ nghĩa rõ ràng và không cần truy cập dữ liệu nhạy cảm.

---

## 4. Tham số startup probe và cách tính ngân sách

Cấu hình mẫu:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: http
  initialDelaySeconds: 0
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
  successThreshold: 1
```

### 4.1. Bảng ý nghĩa

| Trường | Ý nghĩa thực tế | Hướng lựa chọn |
| --- | --- | --- |
| `httpGet`/`tcpSocket`/`exec`/`grpc` | Kiểu kiểm tra và điều kiện thành công | Dựa trên cách ứng dụng báo hoàn tất startup |
| `initialDelaySeconds` | Thời gian trì hoãn ban đầu trước khi probe được kích hoạt | Thường có thể để 0 nếu probe đủ nhẹ |
| `periodSeconds` | Chu kỳ kubelet cố gắng thực thi probe | 5–10 giây là khoảng tham khảo, cần đo và chọn |
| `timeoutSeconds` | Thời gian tối đa chờ **một lần probe** trước khi tính thất bại | Phải đủ cho endpoint khi node tải cao; tránh quá ngắn |
| `failureThreshold` | Số lần thất bại liên tiếp được cho phép trước khi kết luận startup thất bại | Dựa trên thời gian startup xấu nhưng hợp lệ |
| `successThreshold` | Số lần thành công liên tiếp cần có | Startup và liveness yêu cầu giá trị 1 |

Không phải mọi cấu hình được áp dụng với cùng semantics trong mọi phiên bản/cơ chế; tra Kubernetes API validation của cluster trước khi sử dụng giá trị đặc biệt.

### 4.2. Công thức ước lượng

Ngân sách startup gần đúng, khi không cấu hình initial delay:

\[
T_{\text{startup}} \approx \text{failureThreshold} \times \text{periodSeconds}
\]

Ví dụ:

```text
periodSeconds     = 5
failureThreshold  = 24

Ngân sách tham khảo ≈ 24 × 5 = 120 giây
```

Nếu `initialDelaySeconds` khác 0, thời điểm bắt đầu thử có thêm yếu tố trì hoãn. `timeoutSeconds`, thời điểm probe đầu tiên và cách kubelet lên lịch cũng ảnh hưởng. **Không lấy công thức này làm đồng hồ deadline cứng** để chứng minh Pod sẽ bị restart đúng tại giây 120.

### 4.3. Dùng số liệu để chọn ngân sách

Giả sử nhóm vận hành đo 200 lượt startup gần đây:

| Chỉ tiêu minh họa | Thời gian |
| --- | ---: |
| P50 | 18 giây |
| P95 | 43 giây |
| P99 | 67 giây |
| Trường hợp hợp lệ chậm nhất | 76 giây |
| Mục tiêu tối đa cho startup hợp lệ | 90 giây |

Một cách chọn ban đầu:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 18
```

`18 × 5 ≈ 90 giây` là cửa sổ tham khảo. Đội vận hành nên đo lại khi thay image, tăng data warm-up, thay node class hoặc điều kiện storage/network. Cũng phải cân nhắc **mức thời gian chấp nhận sự cố**: đặt 30 phút có thể che lấp lỗi khởi tạo cần được phát hiện sớm.

### 4.4. Khoảng chờ hợp lý phụ thuộc ứng dụng

- API Go nhỏ: startup thường ngắn; không nên đặt ngân sách rất lớn không có lý do.
- JVM/Spring Boot với nhiều bean, class loading hoặc JIT warm-up: có thể cần cửa sổ lớn hơn, đặc biệt ở node thiếu CPU.
- Ứng dụng AI tải model từ đĩa/network: startup có thể dài và biến thiên; cần phân tách download, init và warm-up khi có thể.
- Service dựng chỉ mục hoặc đọc dữ liệu lớn: cần đo theo dữ liệu thực tế.
- Job dữ liệu: kiểm tra liệu mô hình Job, init container hoặc cơ chế startup probe phù hợp hơn; **không** dùng startup probe để ép Job hoàn thành lâu chạy.

Không có một bộ tham số chuẩn dùng cho mọi ứng dụng.

### 4.5. `timeoutSeconds` không phải toàn bộ thời gian khởi động

Ví dụ endpoint `/startup` thường trả trong 100 ms nhưng đôi lúc mất 3 giây vì CPU quá tải. Nếu `timeoutSeconds: 1`, kubelet có thể ghi `context deadline exceeded` dù tiến trình đang gần hoàn tất startup. Hãy xem thời gian phản hồi thực tế, probe handler và tải node trước khi tăng `failureThreshold`.

Ngược lại, tăng timeout lên rất cao có thể khiến phát hiện startup kẹt chậm. Nên giữ endpoint nhẹ, không truy vấn database phức tạp hoặc nén dữ liệu lớn trong mỗi lần probe.

---

## 5. Thực hành: Deployment mô phỏng startup chậm

Bài thực hành này dùng một HTTP server Python đơn giản **cố tình ngủ 35 giây trước khi mở cổng**. Mục tiêu là quan sát `startupProbe` bảo vệ ứng dụng khỏi restart quá sớm.

> Thực hiện trên cluster thử nghiệm có quyền tạo Namespace, Deployment và Service. Kiểm tra `kubectl config current-context` trước khi áp dụng. Đây là image và HTTP server dành cho học tập, không phải cấu hình bảo mật/performance production.

### 5.1. Manifest đầy đủ

Lưu thành `startup-probe-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: startup-probe-lab
  labels:
    purpose: pod-health-training
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: slow-api
  namespace: startup-probe-lab
spec:
  replicas: 1
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 240
  selector:
    matchLabels:
      app: slow-api
  template:
    metadata:
      labels:
        app: slow-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import os
              import time
              from http.server import BaseHTTPRequestHandler, HTTPServer

              delay = int(os.environ.get("STARTUP_DELAY_SECONDS", "35"))
              print(f"Simulating startup for {delay} seconds", flush=True)
              time.sleep(delay)
              print("Startup complete; binding port 8080", flush=True)

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path in ("/startup", "/ready", "/live"):
                          self.send_response(200)
                          self.send_header("Content-Type", "text/plain")
                          self.end_headers()
                          self.wfile.write(b"ok\n")
                      else:
                          self.send_response(404)
                          self.end_headers()

              HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: STARTUP_DELAY_SECONDS
              value: "35"
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: slow-api
  namespace: startup-probe-lab
spec:
  type: ClusterIP
  selector:
    app: slow-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Vì sao ví dụ phù hợp với mục tiêu bài học?**

1. Container được runtime khởi động nhưng Python **chưa mở cổng 8080 trong 35 giây đầu**.
2. Startup probe gọi `/startup` mỗi khoảng 5 giây với ngưỡng thất bại 12 lần: cửa sổ ước lượng ~60 giây, lớn hơn thời gian delay 35 giây.
3. Khi startup chưa thành công, liveness và readiness chưa được chạy; tiến trình có đủ thời gian hoàn thành delay.
4. Khi HTTP server bắt đầu lắng nghe, `/startup` trả 200; kubelet chuyển sang theo dõi `/live` và `/ready`.
5. Sau khi readiness đạt, Pod có thể tham gia làm endpoint sẵn sàng của Service.
6. `progressDeadlineSeconds: 240` cho Deployment thêm thời gian để quan sát tiến độ rollout; nó **không thay thế** thời gian/ngưỡng startup probe.

`python:3.12-alpine` là image có tag có thể thay đổi. Trên production nên dùng image được xây và kiểm thử từ nguồn tin cậy, pin theo digest và chạy HTTP server phù hợp môi trường thực. HTTP server đơn giản này cố ý không có authentication, persistence hoặc nhiều worker.

### 5.2. Trước khi áp dụng: kiểm tra context và quyền

```bash
kubectl config current-context
kubectl config get-contexts

kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n startup-probe-lab
kubectl auth can-i create services -n startup-probe-lab
```

Lưu ý namespace mới có thể chưa tồn tại khi chạy `can-i` đối với namespace đó; câu lệnh là phép kiểm tra phân quyền, không tạo tài nguyên. Khi dùng manifest nhiều tài liệu có Namespace và Deployment cùng lúc, server-side dry-run có thể thất bại nếu namespace chưa được lưu thực sự. Nếu cần kiểm tra server, hãy tách bước tạo namespace hoặc dùng namespace thử nghiệm đã có.

### 5.3. Triển khai và quan sát trong 35 giây đầu

```bash
kubectl apply -f startup-probe-demo.yaml
kubectl -n startup-probe-lab get deployment,replicaset,pods,service
kubectl -n startup-probe-lab get pods -w
```

Ở terminal khác:

```bash
kubectl -n startup-probe-lab rollout status deployment/slow-api \
  --timeout=180s
```

Một chuỗi quan sát có thể là:

```text
0s     Pod được gán node; image được tải, container bắt đầu
~5s    Startup probe: connection refused
~10s   Startup probe: connection refused
~20s   Startup probe: connection refused
~35s   Python HTTP server bắt đầu lắng nghe
~40s   Startup probe: success
~40s+  Readiness và liveness bắt đầu; Pod trở thành Ready
```

Các mốc trên chỉ **minh họa**, không phải lịch thăm dò chính xác. Tốc độ pull image, scheduling và kubelet scheduling có thể làm kết quả thực tế khác.

### 5.4. Kiểm tra log và Pod Events

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api -o wide
kubectl -n startup-probe-lab logs deployment/slow-api -c api --timestamps

kubectl -n startup-probe-lab describe deployment slow-api
kubectl -n startup-probe-lab get events --sort-by=.lastTimestamp
```

Lấy tên Pod thật trước khi xem chi tiết:

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api
kubectl -n startup-probe-lab describe pod TEN_POD_THUC_TE
```

Log ứng dụng có hai dòng quan trọng:

```text
Simulating startup for 35 seconds
Startup complete; binding port 8080
```

Events có thể cho thấy những lần startup probe thất bại khi cổng chưa mở. **Một vài probe failures trong cửa sổ được cho phép không tự chứng minh Pod hỏng**, miễn là cuối cùng startup thành công và container không bị restart ngoài ý muốn.

### 5.5. Thử truy cập qua Service

Khi Pod đã Ready:

```bash
kubectl -n startup-probe-lab get service slow-api
kubectl -n startup-probe-lab get endpointslices \
  -l kubernetes.io/service-name=slow-api

kubectl -n startup-probe-lab port-forward service/slow-api 8080:80
```

Trong terminal khác trên cùng máy:

```bash
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/startup
```

Dự kiến HTTP 200 và nội dung `ok` sau startup. `port-forward` là đường debug tạm qua Kubernetes API, **không chứng minh** dịch vụ đã public, có Ingress hay có chứng chỉ TLS hợp lệ. Dừng port-forward bằng `Ctrl+C`.

### 5.6. So sánh trạng thái container trước và sau startup

Một Pod có `startupProbe` cung cấp thông tin `started` trong trạng thái container. Có thể đọc:

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{range .status.containerStatuses[*]}{.name}{" started="}{.started}{" ready="}{.ready}{" restarts="}{.restartCount}{"\n"}{end}{end}'
```

- Khi startup probe chưa thành công, trạng thái `started` của container thường là `false`.
- Sau khi startup probe thành công, `started` chuyển sang `true` cho lần chạy đó.
- `ready` có thể còn `false` cho đến khi readiness probe thành công.
- `restartCount` tăng khi container thực sự restart; một probe failure riêng lẻ **không đồng nghĩa** restart.

Chi tiết hiển thị phụ thuộc phiên bản API/runtime và thời điểm quan sát.

---

## 6. Thí nghiệm có kiểm soát: cửa sổ startup quá ngắn

Sau khi bài thử ở mục 5 chạy thành công, có thể cố tình cấu hình ngưỡng không đủ để quan sát vòng restart.

> Chỉ làm trên namespace lab; việc thay probe tạo rollout Pod mới. Trước khi chỉnh, giữ bản manifest gốc để phục hồi. Không tạo lỗi có chủ đích trên production.

### 6.1. Sửa ngưỡng startup trong manifest

Đổi **duy nhất** phần sau trong `startup-probe-demo.yaml`:

```diff
           startupProbe:
             httpGet:
               path: /startup
               port: http
             periodSeconds: 5
             timeoutSeconds: 2
-            failureThreshold: 12
+            failureThreshold: 3
```

Ứng dụng vẫn cần `STARTUP_DELAY_SECONDS=35`, nhưng cửa sổ tham khảo bây giờ chỉ ~15 giây. Một Pod mới thường sẽ bị kết thúc và khởi động lại trước khi HTTP server kịp bind cổng.

```bash
kubectl apply -f startup-probe-demo.yaml
kubectl -n startup-probe-lab get pods -w
```

Ở terminal khác:

```bash
kubectl -n startup-probe-lab get events --sort-by=.lastTimestamp
kubectl -n startup-probe-lab get pods -l app=slow-api -o wide
```

Khi Pod mới restart, bạn có thể thấy `restartCount` tăng và trạng thái chờ với lý do `CrashLoopBackOff` trong các giai đoạn backoff. **Không phải** mọi lần quan sát đều hiển thị chính xác chuỗi này vì trạng thái thay đổi theo thời gian.

### 6.2. Xác minh nguyên nhân thay vì đoán

```bash
kubectl -n startup-probe-lab get pods -l app=slow-api
kubectl -n startup-probe-lab describe pod TEN_POD_THUC_TE

kubectl -n startup-probe-lab logs TEN_POD_THUC_TE \
  -c api --previous --timestamps
```

Thay `TEN_POD_THUC_TE` bằng tên Pod hiện tại. `--previous` chỉ có dữ liệu khi một phiên container trước đã tồn tại và log còn khả dụng.

Bạn cần đối chiếu:

- Probe đang kiểm tra `/startup:8080` đúng không?
- Event có thông báo liên quan startup probe thất bại không?
- Tiến trình in `Simulating startup for 35 seconds` nhưng **chưa** in `Startup complete` ở lần chạy bị kết thúc không?
- Kubelet đã restart do ngưỡng probe hay container thoát do lỗi khác?
- Nếu có `OOMKilled`, `ImagePullBackOff` hoặc `FailedMount`, **nguyên nhân không đơn giản là startup budget**.

### 6.3. Phục hồi đúng cách

Đưa `failureThreshold` về 12 trong file nguồn rồi apply lại:

```bash
kubectl apply -f startup-probe-demo.yaml
kubectl -n startup-probe-lab rollout status deployment/slow-api \
  --timeout=180s
kubectl -n startup-probe-lab get pods -l app=slow-api
```

Nếu Deployment vẫn đang có Pod cũ Ready, rolling update có thể giữ Pod cũ trong lúc Pod mới bị lỗi; đây là hành vi giúp giảm gián đoạn khi strategy/capacity cho phép. Không nhầm việc **một Pod cũ vẫn chạy** với việc **phiên bản mới đã rollout thành công**.

---

## 7. Startup probe khác `initialDelaySeconds`, init container và readiness như thế nào?

### 7.1. `initialDelaySeconds` trong liveness

Cách tiếp cận chỉ dùng liveness:

```yaml
livenessProbe:
  httpGet:
    path: /live
    port: 8080
  initialDelaySeconds: 60
  periodSeconds: 10
  failureThreshold: 3
```

Liveness phải chờ ít nhất khoảng 60 giây trước khi bắt đầu kiểm tra, ngay cả khi ứng dụng sẵn sàng sớm hơn nhiều.

Cách kết hợp startup + liveness:

```yaml
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 24

livenessProbe:
  httpGet:
    path: /live
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
```

Ở đây liveness được kích hoạt **sau khi startup thành công**, thay vì chỉ dựa vào một khoảng trì hoãn cố định. Độ dài tối đa được giới hạn bởi startup budget để không che dấu startup bị kẹt vô hạn.

### 7.2. Init container: làm việc trước khi app container bắt đầu

Init container thông thường chạy **trước** app containers và phải hoàn thành thành công theo thứ tự cấu hình. Ví dụ:

```yaml
spec:
  initContainers:
    - name: prepare-config
      image: busybox:1.36
      command:
        - sh
        - -c
        - echo configured > /data/configured
      volumeMounts:
        - name: shared
          mountPath: /data
  containers:
    - name: app
      image: example.invalid/app:1.0
      volumeMounts:
        - name: shared
          mountPath: /data
  volumes:
    - name: shared
      emptyDir: {}
```

Ví dụ này chỉ mô tả cấu trúc; `example.invalid` là image giả. Init container thích hợp cho **tác vụ chuẩn bị có thể kết thúc**. Startup probe dành cho **app container đang chạy nhưng chưa hoàn tất startup**.

Cần phân biệt:

- Khi Pod còn ở bước init, app container chưa bắt đầu; startup probe trên app chưa thể hoạt động.
- Nếu init liên tục thất bại, sửa init container/điều kiện khởi tạo; tăng `failureThreshold` của app startup probe không giúp.
- Init có thể chạy lại khi Pod mới được tạo; không nên đặt migration dữ liệu không idempotent trong init của mọi replica.
- Một số mô hình **native sidecar** dùng restartable init container có lifecycle riêng; cần xem khả năng cluster và ngữ nghĩa của container tương ứng.

### 7.3. Readiness có thể thất bại về sau mà không cần restart

Giả sử container đã startup thành công. Sau 10 phút, database mất kết nối 20 giây:

```text
Startup:  Đã thành công một lần
Readiness: Có thể False → True khi dependency phục hồi
Liveness: Vẫn True nếu process không bị kẹt
Container: Không cần restart chỉ vì DB mất kết nối tạm thời
```

Đây là lý do không dùng startup probe thay readiness. Startup probe không tiếp tục kiểm tra trong suốt vòng đời container sau khi đã thành công.

### 7.4. Startup không phải cơ chế bảo đảm thứ tự giữa nhiều dịch vụ

Nếu `orders` cần `payments` và `database`, startup probe của `orders` không tự đảm bảo hai dịch vụ khác được schedule hay mở cổng trước. Ứng dụng cần:

- Retry/backoff, timeout, connection pooling và circuit breaker phù hợp.
- Readiness phản ánh khả năng phục vụ khi dependency quan trọng có vấn đề.
- Cách vận hành queue/dữ liệu tránh lỗi trùng và lỗi transaction.
- Hợp đồng HA và autoscaling riêng cho từng dịch vụ.

Không nên dùng “đợi database luôn 5 phút rồi mới khởi động” như quy tắc chung; cách kiểm soát phụ thuộc vào việc ứng dụng **có thể** hoạt động suy giảm hoặc khôi phục kết nối khi dependency xuất hiện muộn hay không.

---

## 8. Trường hợp JVM, Spring Boot và ứng dụng warm-up lâu

### 8.1. Bối cảnh JVM

Một Java service có thể tăng thời gian startup do:

- Classpath lớn, nhiều dependency và cấu hình framework.
- Hibernate/JPA metadata, connection pool và kiểm tra schema.
- Nạp certificate/keys hoặc cấu hình bảo mật.
- Cache warm-up, đọc dữ liệu ban đầu, tạo index cục bộ.
- Hạn mức CPU thấp dẫn đến class loading và khởi tạo lâu hơn.
- Node lạnh, network hoặc storage có latency cao.

Cần đo startup theo môi trường gần production, không chỉ laptop. Requests/limits quá thấp có thể khiến khởi tạo chậm bất thường; tăng startup budget mà không xem CPU throttling sẽ chỉ làm vấn đề ít lộ hơn.

### 8.2. Gợi ý phân tách endpoint khi dùng Spring Boot Actuator

Spring Boot Actuator có hỗ trợ health groups cho liveness và readiness khi được bật/cấu hình phù hợp. Các đường dẫn thường gặp là:

```text
/actuator/health/liveness
/actuator/health/readiness
```

Đây **không phải lời hứa** rằng mọi ứng dụng Spring Boot đều có sẵn endpoint đúng đường dẫn đó: còn phụ thuộc version, dependency, cấu hình management port/context path và health probes.

Đối với startup, bạn có thể:

- Viết endpoint riêng `/internal/startup` chỉ chuyển sang thành công sau những bước bắt buộc.
- Dùng một tín hiệu health đủ đáng tin nếu framework hỗ trợ và được cấu hình đúng.
- Không tự giả định `/actuator/health/startup` là endpoint mặc định có trên mọi bản Spring Boot.

Ví dụ phần probe của Deployment:

```yaml
ports:
  - name: management
    containerPort: 8081

startupProbe:
  httpGet:
    path: /internal/startup
    port: management
  periodSeconds: 5
  timeoutSeconds: 3
  failureThreshold: 36

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: management
  periodSeconds: 5
  timeoutSeconds: 3
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: management
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

Đây là **mảnh Pod container spec**, không phải manifest đầy đủ. Cổng management 8081 chỉ hợp lệ nếu ứng dụng thật sự lắng nghe tại đó. Nếu management server độc lập có thể vẫn khỏe khi main HTTP server bị treo, hãy thiết kế readiness kiểm tra đường phục vụ phù hợp, tránh “probe xanh nhưng ứng dụng đỏ”.

### 8.3. Khi nào không nên đợi mọi dữ liệu warm-up xong mới startup?

Không phải mọi bước warm-up đều bắt buộc:

- **Bắt buộc:** không thể nhận bất kỳ request nào khi chưa có cấu hình khóa hoặc index chính.
- **Có thể phục vụ suy giảm:** cache đang lạnh nhưng API vẫn trả đúng từ database với latency cao hơn.
- **Có thể chạy nền:** tải dữ liệu tùy chọn, xây secondary cache, kết nối đến dịch vụ không thiết yếu.

Startup probe nên báo thành công khi **đã hoàn tất phần khởi tạo cần thiết**. Readiness và metrics quyết định khi nào nhận traffic đủ chất lượng. Nếu bắt startup chờ mọi tác vụ nền không quan trọng, bạn có thể kéo dài rollout hoặc mất khả năng thay thế Pod nhanh khi node lỗi.

### 8.4. Tránh migration lặp lại theo mỗi replica

Một deployment 5 replica nghĩa là 5 Pod có thể khởi động song song. Nếu mỗi Pod tự chạy database migration không có lock/idempotency rồi chờ trong startup, hệ thống có thể:

- Tranh lock schema.
- Gây deadlock hoặc timeout.
- Khởi động chậm bất thường.
- Cùng restart khi startup budget hết.
- Tác động đến phiên bản cũ vẫn đang phục vụ trong rolling update.

Nên cân nhắc migration bằng Job hoặc bước release riêng có điều kiện concurrency và schema compatibility rõ ràng. Startup probe không phải công cụ điều phối migration một lần trên toàn cluster.

---

## 9. Rolling update, Service và ngân sách khả dụng

### 9.1. Startup probe ảnh hưởng gì tới rollout?

Khi Deployment đổi image, Kubernetes thường tạo Pod mới theo strategy đã cấu hình. Pod mới có thể:

1. Được tạo theo Pod template mới.
2. Chờ scheduler đặt node và runtime tải image.
3. Chạy init containers nếu có.
4. Chạy app container.
5. Vượt qua startup probe.
6. Vượt qua readiness probe và các điều kiện readiness khác.
7. Được tính vào các replica `Ready`/`Available` theo quy tắc controller.

**Deployment rollout thành công không chỉ dựa vào HTTP startup.** `startupProbe` thành công mới mở khóa các probe bình thường; app vẫn có thể thất bại readiness do phụ thuộc hoặc lỗi nghiệp vụ.

### 9.2. Ba ngân sách thời gian khác nhau

| Cơ chế | Tính thời gian của việc gì? | Hệ quả khi hết |
| --- | --- | --- |
| `startupProbe` budget | Thời gian app container cần để startup thành công | Kubelet kết thúc/restart container khi đủ failures |
| `progressDeadlineSeconds` của Deployment | Giới hạn thời gian mà Deployment chờ nhận biết tiến độ rollout theo controller | Có thể đặt condition `Progressing=False`, reason `ProgressDeadlineExceeded`; **không tự rollback** |
| `terminationGracePeriodSeconds` của Pod | Thời gian cho graceful termination khi Pod/container cần kết thúc | Sau grace period, tiến trình có thể bị cưỡng bức kết thúc |

Các ngân sách trên **không thay thế nhau**. `progressDeadlineSeconds` lớn không ngăn kubelet restart container do startup failure. Ngược lại, startup budget lớn không ngăn Deployment báo rollout không tiến triển khi deadline không phù hợp.

### 9.3. `maxUnavailable`, `maxSurge` và Pod cũ

Để giảm gián đoạn:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Đoạn này cho phép tạo thêm Pod mới trong giới hạn surge và yêu cầu giữ số Pod khả dụng theo chiến lược, **khi capacity và điều kiện cho phép**. Nếu Pod mới mất vài phút để startup, Pod cũ có thể phải được giữ lại lâu hơn. Nhưng nếu cluster không đủ tài nguyên cho surge, rollout có thể chậm hoặc chờ capacity.

Trên hệ thống có yêu cầu HA:

- Đo thời gian startup P95/P99 sau khi node lạnh và image chưa được cache.
- Cân nhắc `minReadySeconds` nếu muốn Pod duy trì trạng thái Ready một khoảng trước khi được tính Available.
- Bảo đảm resource requests/limits có cơ sở.
- Xem PodDisruptionBudget như một phần kiểm soát gián đoạn chủ động, **không** là đảm bảo tránh mọi downtime.
- Đo SLI/SLO sau rollout, không chỉ dựa vào `kubectl rollout status`.

### 9.4. Service không biết endpoint có hợp lý về nghiệp vụ hay không

Service thường chọn Pod dựa trên labels/EndpointSlice và readiness. Khi startup chưa xong, container chưa được xem là sẵn sàng phục vụ nên Pod chưa nên nhận traffic qua cơ chế Service thông thường.

Nhưng:

- Một probe `/ready` trả 200 sai ngữ nghĩa vẫn có thể đưa Pod chưa đủ năng lực vào traffic.
- Các cách truy cập trực tiếp Pod IP, port-forward hoặc chính sách endpoint đặc thù không nhất thiết có hành vi giống Service bình thường.
- Một số thiết lập `publishNotReadyAddresses` hoặc controller chuyên dụng có thể làm thay đổi semantics.
- Load balancer/Ingress có thêm health check và độ trễ cập nhật riêng.

Do đó cần test đường request thật: Client → Ingress/Gateway/Service → Pod → dependency.

---

## 10. Startup probe trong Pod nhiều container

Một Pod có thể có app, proxy và agent hỗ trợ. **Probe được khai báo ở cấp container**, không có một `startupProbe` chung cho toàn bộ Pod.

Ví dụ:

```yaml
spec:
  containers:
    - name: app
      image: example.invalid/app:1.0
      startupProbe:
        httpGet:
          path: /startup
          port: 8080
        periodSeconds: 5
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
        periodSeconds: 5
    - name: proxy
      image: example.invalid/proxy:1.0
      readinessProbe:
        tcpSocket:
          port: 15000
        periodSeconds: 5
```

Đây là **đoạn minh họa cấu trúc**, image `example.invalid` không dùng để chạy. Một số điểm quan trọng:

1. Startup probe của `app` chỉ điều khiển thời điểm liveness/readiness của **container `app`** được kích hoạt.
2. Readiness của `proxy` có vòng riêng; nó không tự đợi startup probe của `app` nếu không thiết kế phối hợp.
3. Pod được xem xét Ready từ **trạng thái các container và các điều kiện readiness liên quan**; một container chưa ready có thể khiến Pod không Ready.
4. Hai container trong cùng Pod thường chia sẻ Pod IP/network namespace; tránh cấu hình cả hai cùng bind địa chỉ/cổng.
5. Nếu cần thứ tự startup chặt hơn, cân nhắc init container hoặc native sidecar/restartable init container theo khả năng cluster, cùng retry/readiness.

### 10.1. Probe “đúng container, đúng port”

Các HTTP/TCP probes được kubelet thực thi hướng tới địa chỉ Pod/port tương ứng theo cấu hình, không phải yêu cầu tự động đi qua Service. Trong Pod nhiều container, **cùng network namespace** làm việc “port này thuộc container nào” trở thành quy ước của ứng dụng. Chỉ tên `containerPort` không buộc tiến trình tương ứng đang lắng nghe thật.

Ví dụ proxy phục vụ request người dùng trên port 15000 và app lắng nghe 8080. Nếu startup probe của app kiểm tra 15000 rồi proxy sẵn sàng trước, kubelet có thể kết luận **app đã startup** dù app còn đang khởi tạo. Hãy chọn endpoint và cổng mang tín hiệu thật của container cần kiểm tra.

### 10.2. Init container và sidecar

- **Init container thông thường:** phải hoàn tất trước app. Startup probe app không thể kiểm tra trong khi init chưa xong.
- **Sidecar thông thường trong `containers[]`:** có vòng đời app container và probe riêng.
- **Restartable init/native sidecar:** có quy tắc startup, readiness, shutdown riêng; cần kiểm tra API/schema cluster cụ thể.
- **Ephemeral container:** dành cho debug, không thay thế startup probe của workload production.

Trong Job, tránh helper chạy vô hạn kiểu app container thường nếu nó có thể ngăn Job hoàn thành; đó là bài toán lifecycle khác với startup probe.

---

## 11. Troubleshooting khi startup probe liên tục thất bại

### 11.1. Quy trình khoanh vùng theo bằng chứng

Khi Pod không Ready hoặc container restart:

1. **Pod đã được gán node chưa?** Nếu `Pending` với `FailedScheduling`, kiểm tra capacity, taints/tolerations, affinity hoặc volume, không chỉnh probe vội.
2. **Image đã được tải chưa?** `ErrImagePull`/`ImagePullBackOff` thuộc image/registry/credential và network node.
3. **Init đã hoàn thành chưa?** `Init:CrashLoopBackOff` cần xem init logs/Events.
4. **Container đã chạy và đang bị probe thất bại?** Đọc Pod Events, probe path/port/type/timeout và app logs.
5. **Có `OOMKilled`, lỗi exit code hoặc panic không?** Kiểm tra memory requests/limits, resource usage, config và stack trace.
6. **Ứng dụng thật sự đang khởi động chậm hay bị kẹt?** Đối chiếu timestamps trong logs, progress markers và dependency.
7. **Sau startup, readiness có đạt không?** Nếu startup success nhưng Pod chưa Ready, tập trung readiness và dependency.
8. **Đang xảy ra trong rollout?** Đọc Deployment conditions, số replica Available và `progressDeadlineSeconds`.

### 11.2. Bộ lệnh quan sát

```bash
kubectl -n startup-probe-lab get deployment,pods -o wide
kubectl -n startup-probe-lab describe deployment slow-api
kubectl -n startup-probe-lab get events --sort-by=.lastTimestamp

# Chọn tên Pod thực tế:
kubectl -n startup-probe-lab get pods -l app=slow-api
kubectl -n startup-probe-lab describe pod TEN_POD_THUC_TE

# Log container hiện tại và trước đó (nếu có)
kubectl -n startup-probe-lab logs TEN_POD_THUC_TE \
  -c api --timestamps --tail=100

kubectl -n startup-probe-lab logs TEN_POD_THUC_TE \
  -c api --previous --timestamps --tail=100
```

Nếu có Metrics Server và quyền phù hợp:

```bash
kubectl top pods -n startup-probe-lab
kubectl top nodes
```

`kubectl top` **không luôn có sẵn**; nó phụ thuộc Metrics API. Với ứng dụng Java nên bổ sung metrics GC, heap, CPU throttling, thời gian startup, số lần khởi động lại và trạng thái connection pool từ công cụ quan sát của hệ thống.

### 11.3. Bảng triệu chứng → nguyên nhân cần kiểm tra

| Triệu chứng | Nghi vấn đầu tiên | Việc nên làm |
| --- | --- | --- |
| `Startup probe failed: connection refused` | HTTP server chưa mở, sai cổng/bind address, ứng dụng crash | Đối chiếu timestamps startup, port và lệnh chạy |
| `Startup probe failed: HTTP probe failed with statuscode: 503` | Endpoint chưa cho phép startup hoặc dependency chưa đáp ứng | Xem logic endpoint và bước đang chờ |
| Probe timeout | Handler quá chậm, CPU throttling, node quá tải hoặc network | Đo độ trễ, kiểm tra `timeoutSeconds`, resources |
| `CrashLoopBackOff` sau nhiều startup failures | Cửa sổ startup thiếu hoặc ứng dụng kẹt thật | `describe pod`, `logs --previous`, so thời gian startup |
| `OOMKilled` | Tiến trình vượt giới hạn memory hoặc node pressure | Xem resource limits/usage/heap, không chỉ tăng probe threshold |
| `ErrImagePull`/`ImagePullBackOff` | Không tải được image | Kiểm tra registry, image ref, Secret và node network |
| `Init:CrashLoopBackOff` | Init script/container lỗi | Đọc init logs và Events, không sửa startup probe của app |
| Startup đã pass nhưng Pod chưa Ready | Readiness probe/Pod conditions/dependency | `containerStatuses`, readiness và Service endpoints |
| Pod Ready nhưng request người dùng lỗi | Probe thiếu ngữ nghĩa, Service/Ingress/app/dependency | Test đường request thật, logs/traces/SLI |
| Rollout `ProgressDeadlineExceeded` | Deployment không tiến triển đủ nhanh | Đối chiếu capacity, startup, readiness, `progressDeadlineSeconds` |
| Pod mới không bao giờ schedule | Thiếu node, taint/affinity/quota | Xem `FailedScheduling`, không quy cho startup probe |
| Startup P99 tăng đột ngột sau release | Image, config, warm-up, CPU, I/O, dependency | So diff release, runtime metrics, profiling startup |

Bảng gợi ý **ưu tiên điều tra**, không kết luận chắc chắn. Một HTTP 503 có thể là tình trạng startup hợp lệ hoặc do ứng dụng lỗi kéo dài; cần bằng chứng từ logs/metrics.

### 11.4. Tại sao `CrashLoopBackOff` không phải một Pod phase?

Kubernetes có Pod phase như `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown`; `CrashLoopBackOff` thường xuất hiện là **lý do container đang chờ** được hiển thị qua lệnh `kubectl get pods`. Vì vậy đọc cả:

```bash
kubectl -n startup-probe-lab get pod TEN_POD_THUC_TE -o yaml
```

và tìm:

```text
status.containerStatuses[].state
status.containerStatuses[].lastState
status.containerStatuses[].restartCount
status.containerStatuses[].started
status.containerStatuses[].ready
```

Không nhầm `phase=Running` với `Ready=True`, cũng không nhầm số lần probe fail với số lần container restart.

---

## 12. Tình huống thực tế và cách thiết kế

### 12.1. Spring Boot mất 80 giây ở node lạnh

**Bối cảnh:** Lần chạy trên laptop 15 giây, nhưng production startup P99 ~80 giây sau khi đổi node/image.

- Đặt startup budget dựa trên phân bố production, chẳng hạn ~120 giây và theo dõi lại.
- Đo CPU throttling, heap, GC, class loading và thời gian khởi tạo bean.
- Dùng HTTP endpoint startup có ý nghĩa; không chỉ kiểm tra TCP mở nếu Spring context còn chưa sẵn sàng.
- Đặt readiness cho trạng thái phục vụ request; liveness không phụ thuộc database outage ngắn.
- Đánh giá Deployment rollout deadline và availability budget theo số replicas.

**Không nên:** cấu hình liveness 3 lần × 5 giây rồi restart ứng dụng 80 giây một cách lặp lại.

### 12.2. AI inference service cần tải model 3 phút

**Bối cảnh:** Container chạy rồi tải model từ object storage, kiểm tra checksum, đưa model vào bộ nhớ, mới bắt đầu phục vụ.

- Nếu công việc tải model là phần startup bắt buộc của cùng process, startup probe có thể có ngân sách dài phù hợp.
- Cần đo thời gian tải, cỡ model, băng thông, RAM/GPU và lỗi credentials.
- Cân nhắc init container hoặc volume cache để tách bước fetch model khi có lợi.
- Readiness chỉ pass khi model đã sẵn sàng phục vụ inference.
- Liveness phải phân biệt model đang tải với process deadlock; startup probe bảo vệ giai đoạn trước khi hoàn tất.

**Không nên:** cứ tăng startup budget nếu lỗi thực sự là `OOMKilled` do model vượt giới hạn bộ nhớ.

### 12.3. API phụ thuộc database chập chờn

**Bối cảnh:** API đã khởi chạy nhưng database tạm mất kết nối sau đó.

- Startup probe nên thành công khi trạng thái khởi tạo bắt buộc đã hoàn tất.
- Readiness có thể chuyển `False` nếu API không thể phục vụ hợp lý.
- Liveness nên tiếp tục thành công nếu API có thể retry và hồi phục khi database trở lại.
- Quan sát business errors, circuit breaker và connection retries.

**Không nên:** restart toàn bộ replicas vì liveness endpoint gọi query vào database đang outage; hành vi đó thường gây restart storm.

### 12.4. Startup probe thành công nhưng app chưa thật sự sẵn sàng

**Bối cảnh:** `/startup` trả 200 ngay khi HTTP server bind, nhưng background index còn xây 2 phút; `/ready` cũng trả 200 quá sớm.

Hậu quả: Pod được đưa vào Service endpoint và bắt đầu nhận request gây lỗi. Đây không phải bug của Kubernetes; endpoint được định nghĩa chưa đúng.

Cách sửa:

- Xác định index là bước startup **bắt buộc** hay chỉ ảnh hưởng một phần chức năng.
- Nếu bắt buộc: trì hoãn startup success cho tới khi nó hoàn tất, hoặc thiết kế readiness còn `False` trong lúc chưa sẵn sàng.
- Nếu chỉ ảnh hưởng một số route: cân nhắc phục vụ suy giảm, điều hướng và metrics phù hợp.
- Kiểm thử request thật trong lúc rollout trên node lạnh.

### 12.5. Deployment có 10 replica, mỗi Pod startup 2 phút

**Bối cảnh:** Rollout image mới, mỗi replica cần warm-up dài; cluster có ít capacity.

- Với `maxSurge` quá cao, nhiều Pod mới cùng warm-up có thể tranh CPU/I/O và làm startup kéo dài hơn.
- Với `maxUnavailable` quá cao, số Pod cũ phục vụ traffic có thể giảm trước khi Pod mới Ready.
- Xác định resource requests, surge, quota, PodDisruptionBudget và node autoscaling.
- Dùng `progressDeadlineSeconds` phù hợp và theo dõi rollout thực tế.
- Đo startup latency trên các đợt concurrent startup, không chỉ một Pod đơn lẻ.

**Không nên:** chỉ tăng `failureThreshold` rồi bỏ qua vấn đề capacity hoặc đồng thời làm database/cache quá tải.

---

## 13. Vận hành an toàn và kiểm thử trước production

### 13.1. Checklist triển khai startup probe

| Hạng mục | Điều cần xác nhận |
| --- | --- |
| **Endpoint** | `/startup` chỉ pass sau các bước khởi tạo bắt buộc, không trả 200 sai |
| **Tham số** | Budget đủ cho P99 startup hợp lệ, vẫn giới hạn thời gian kẹt |
| **Timeout** | Endpoint nhẹ và `timeoutSeconds` chịu được biến động hợp lý |
| **Readiness** | Phản ánh năng lực nhận traffic sau startup và khi dependency thay đổi |
| **Liveness** | Chỉ restart với tình trạng có lý do phục hồi nhờ restart |
| **Resources** | CPU/memory requests/limits phù hợp lúc startup, không OOM/throttling quá mức |
| **Init containers** | Việc setup hoàn thành đúng trước app; không chạy migration trùng |
| **Multi-container** | Probes đúng container/port; Pod readiness phản ánh toàn bộ đường phục vụ |
| **Rolling update** | Capacity, `maxSurge`, `maxUnavailable`, `progressDeadlineSeconds` phù hợp |
| **Observability** | Có log mốc startup, duration metric, Events, restart count và alert |
| **Failure testing** | Thử startup chậm, endpoint luôn 503, sai port, OOM, dependency tạm lỗi |
| **Security** | Health endpoint không lộ secret, thông tin nội bộ nhạy cảm hoặc hành động quản trị |

### 13.2. Không gắn hành động có side effect vào mỗi lần probe

Probe được gọi lặp lại. Endpoint `/startup` **không nên**:

- Chạy database migration mỗi lần được gọi.
- Gửi email, ghi đơn hàng hoặc cập nhật transaction.
- Thực hiện đăng nhập qua API bên ngoài không cần thiết.
- Tạo tài nguyên cloud hoặc tự sửa cấu hình.
- Tải dữ liệu khổng lồ vào bộ nhớ trên mỗi lần kiểm tra.

Probe tốt là phép kiểm tra **nhanh, đủ nhẹ, ít side effect, có ngữ nghĩa rõ ràng**.

### 13.3. Dùng số liệu thay cho một ngưỡng “kinh nghiệm”

Thu thập `startup_duration_seconds` (hoặc metric tương đương) theo:

- Phiên bản image.
- Node class/CPU architecture.
- Cold start và warm start.
- Kích thước dữ liệu/model/cache.
- Mức đồng thời khi rollout.
- Tình trạng dependency và I/O.

Nếu P99 startup tăng đột biến, điều tra nguyên nhân thay vì tự động tăng threshold mãi. Một startup chậm bất thường có thể là tín hiệu bug hoặc chi phí vận hành không còn chấp nhận được.

### 13.4. Tác động của HPA và autoscaling node

HPA thay đổi **số Pod**, không làm một container bên trong Pod khởi động nhanh hơn. Khi tải tăng mạnh, nhiều Pod mới cùng startup lâu có thể làm capacity phục vụ chưa tăng ngay. Cần:

- Giữ một lượng replicas sẵn sàng đủ cho tải bình thường.
- Theo dõi thời gian HPA tạo Pod đến lúc Pod `Ready`.
- Cân nhắc tải lên backend khi nhiều Pod cùng warm-up.
- Kiểm tra node autoscaling/quota nếu Pod mới `Pending`.
- Không tính số replica `desired` là capacity đã sẵn sàng.

Startup probe giúp Pod mới không bị restart nhầm, nhưng **không thay thế capacity planning**.

---

## 14. Dọn tài nguyên bài thực hành

Sau khi kết thúc, xác nhận đúng context và namespace chỉ chứa dữ liệu thử nghiệm:

```bash
kubectl config current-context
kubectl -n startup-probe-lab get all
kubectl -n startup-probe-lab get persistentvolumeclaims
```

Nếu namespace chỉ dành cho lab và không có dữ liệu cần giữ:

```bash
kubectl delete namespace startup-probe-lab
```

Lệnh này xóa các tài nguyên namespaced bên trong theo cơ chế Kubernetes; `kubectl get all` **không liệt kê hết mọi loại tài nguyên**. Không sử dụng trên namespace chung, staging/production hoặc nơi có PVC/Secret quan trọng.

---

## 15. Câu hỏi tự đánh giá

**1. Vì sao Java API cần 60 giây startup có thể rơi vào `CrashLoopBackOff` dù image không lỗi?**

Vì liveness probe được phép kết thúc container trước khi API hoàn thành startup. Startup probe có budget hợp lý giúp trì hoãn liveness/readiness trong giai đoạn đó.

**2. Khi `startupProbe` thành công, nó có tiếp tục chạy để kiểm tra ứng dụng định kỳ không?**

Không trong lần chạy container đó. Liveness và readiness đảm nhiệm giai đoạn vận hành; sau một lần restart, startup probe được áp dụng lại.

**3. Startup probe thất bại hai lần trong ngưỡng 12 có nghĩa container đã restart chưa?**

Không. Kubelet tiếp tục thử; cần vượt ngưỡng thất bại theo cấu hình mới dẫn tới phản ứng kết thúc/restart. Hãy xem Events và `restartCount`.

**4. `periodSeconds: 5`, `failureThreshold: 18` có nghĩa chính xác Pod bị kill ở giây 90 không?**

Không. Khoảng 90 giây là ước lượng; initial delay, probe duration, kubelet scheduling và các chi tiết khác ảnh hưởng thời điểm thực.

**5. Tại sao startup probe không sửa được `ImagePullBackOff`?**

Container chưa chạy nên kubelet chưa có tiến trình để probe. Cần sửa image reference, registry, quyền kéo image hoặc mạng node.

**6. Vì sao không nên dùng liveness gọi truy vấn database cho mọi replica?**

Database lỗi tạm có thể khiến tất cả container bị restart liên tục, làm mất capacity và tạo thêm tải. Readiness và application retry thường phù hợp hơn nếu tiến trình có thể hồi phục.

**7. App startup thành công nhưng Pod `Ready=False`. Nên điều tra gì?**

Readiness endpoint, thời điểm probe, điều kiện Pod, container khác, dependency và readiness gates; không mặc định startup probe đang lỗi.

**8. Khi rollout Pod khởi động lâu, `progressDeadlineSeconds` có thay được `startupProbe` không?**

Không. Deployment progress deadline báo tiến độ của rollout; startup probe chi phối việc kubelet đánh giá startup của container.

**9. Trong một Pod có app và proxy, startup probe của app có trì hoãn readiness probe của proxy không?**

Không trực tiếp. Probe là cấu hình cấp container; trạng thái Ready của toàn Pod phụ thuộc trạng thái container và điều kiện liên quan.

**10. HTTP GET `/startup` trả 302 redirect sang trang đăng nhập, kubelet coi như thế nào?**

HTTP probe xem nhiều mã 2xx–3xx là thành công theo quy tắc; có thể bị hiểu sai ngữ nghĩa. Nên thiết kế endpoint health nội bộ trả mã rõ ràng, không redirect tùy ý.

**11. Nếu container bị `OOMKilled` trong lúc warm-up, việc tăng `failureThreshold` có giải quyết đúng nguyên nhân không?**

Không. Phải xem memory limit, heap, peak usage, node pressure và tối ưu startup.

**12. Có nên chạy database migration trong handler `/startup` không?**

Không. Probe được gọi lặp lại; migration cần điều phối riêng, idempotency và concurrency control, đặc biệt với Deployment nhiều replica.

**13. Vì sao Service có thể không có endpoint sẵn sàng trong khi Pod đã `Running`?**

Pod phase `Running` không bảo đảm container đã startup/ready, và Service/EndpointSlice còn phụ thuộc selectors và readiness.

**14. Khi nào TCP startup probe không đủ tốt?**

Khi ứng dụng mở socket sớm nhưng vẫn chưa hoàn tất khởi tạo cần thiết. Dùng HTTP/gRPC/exec với tín hiệu có ngữ nghĩa hơn.

**15. Cần theo dõi những chỉ tiêu nào để chọn startup budget khi triển khai production?**

P50/P95/P99 startup, cold start, node class, CPU throttling, I/O latency, số restart do startup, thời gian từ Pod creation đến Ready, và ảnh hưởng tới rollout/SLO.

---

## 16. Tóm tắt để vận dụng

| Câu hỏi | Cơ chế/cách xử lý phù hợp |
| --- | --- |
| Ứng dụng đang khởi tạo hợp lệ nhưng HTTP port chưa mở | `startupProbe` với budget dựa trên dữ liệu |
| Container đã khởi động, tạm thời không thể nhận traffic | `readinessProbe` |
| Tiến trình bị deadlock và restart có thể phục hồi | `livenessProbe` với tín hiệu đáng tin |
| Phải chạy bước chuẩn bị kết thúc trước app | Init container hoặc Job phù hợp |
| Container chưa tải image/Pod chưa được schedule | Image pull, scheduler, node, RBAC/storage/network; **không** sửa startup probe |
| App chậm bất thường vì CPU/memory | Sizing, profiling, requests/limits, capacity |
| Rollout lâu vì nhiều Pod warm-up | Strategy, capacity, startup budget và `progressDeadlineSeconds` |
| Startup đã qua nhưng request vẫn 500 | Readiness semantics, app logs/traces, dependency và business tests |
| Một Pod có nhiều container | Probe từng container, tổng hợp Pod readiness |
| Sau startup muốn liên tục kiểm tra sức khỏe | Readiness/liveness, không dùng startup probe |

**Kết luận:** Startup probe là cơ chế bảo vệ **giai đoạn khởi tạo** của container khỏi bị liveness kết luận hỏng quá sớm. Nó hữu ích khi thời gian startup dài hoặc biến thiên, nhưng chỉ hiệu quả khi endpoint có ý nghĩa và ngân sách được đo bằng dữ liệu. Sau startup, readiness quyết định khả năng nhận công việc và liveness xử lý tình trạng cần restart. Thiết kế ba probe nhất quán với tài nguyên, rollout và dependency giúp Kubernetes duy trì trạng thái mong muốn **mà không tạo vòng restart sai**, đồng thời vẫn phát hiện được startup bị kẹt thực sự.

### Tài liệu tham khảo

- [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Vai trò và tương tác của các probe.
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — Manifest và tham số probe.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container states, restarts, conditions.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling update và progress deadline.
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — Các bước chuẩn bị trước app.
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — Sidecar và vòng đời multi-container Pod.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU, memory requests và limits.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service backend, EndpointSlice và readiness.
