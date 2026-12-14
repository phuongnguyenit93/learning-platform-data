# Healthcheck, vòng đời tiến trình và hành vi khi vượt giới hạn

## 1. Tình huống mở đầu: container “Running” nhưng dịch vụ vẫn lỗi

Một API xử lý yêu cầu thanh toán chạy trong Kubernetes. Dashboard cho thấy phần lớn Pod vẫn ở trạng thái `Running`. Tuy nhiên, khách hàng gặp HTTP 503, hệ thống giám sát ghi nhận độ trễ tăng, một số Pod liên tục bị restart và một số khác bị rút khỏi danh sách endpoints của Service. Người vận hành đề xuất tăng số replicas, nhưng không rõ nguyên nhân:

- Ứng dụng nhận SIGTERM nhưng không dừng nhận request hoặc không hoàn tất giao dịch đang xử lý.
- `readinessProbe` thất bại vì database tạm chậm, trong khi tiến trình HTTP vẫn hoạt động.
- `livenessProbe` timeout khi CPU bị throttling, khiến kubelet restart một ứng dụng lẽ ra có thể hồi phục.
- Container vượt memory limit và bị cgroup OOM kill, không kịp graceful shutdown.
- Node thiếu tài nguyên nên kubelet evict Pod, nhưng nhóm nhầm tình huống này với per-container OOM.
- Một Docker `HEALTHCHECK` báo `unhealthy`, nhưng Docker Engine không tự restart container chỉ vì health status đổi.

Đây không chỉ là bài toán độ sẵn sàng. Cấu hình healthcheck, lifecycle và resource controls còn ảnh hưởng **bảo mật**: vòng restart có thể gây mất khả năng giám sát, thiếu giới hạn có thể gây từ chối dịch vụ, shutdown sai có thể để lại công việc dang dở, và probe quá rộng có thể làm lộ trạng thái nội bộ.

Bài thuộc chương **Cấu hình runtime** trong module **DEVSECOPS_CONTAINER_SECURITY**, kết nối những kiến thức về image hardening, quyền Linux, secrets, Kubernetes Pod policy, runtime monitoring và ứng phó sự cố. Trọng tâm là thiết kế **hành vi đáng dự đoán khi hệ thống khỏe, suy giảm và quá tải**, rồi chứng minh trạng thái bằng evidence, thay vì chỉ nhìn một màu xanh trên dashboard.

> **Nguyên tắc:** Healthcheck là một *tín hiệu có phạm vi*, không phải bằng chứng container an toàn; restart là *biện pháp phục hồi có điều kiện*, không phải cách sửa lỗ hổng; resource limit là *ranh giới tiêu thụ tài nguyên*, không thay thế capacity planning hoặc các lớp kiểm soát bảo mật khác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt process alive, health, readiness, startup, availability và security posture.
2. Thiết kế Docker `HEALTHCHECK` và hiểu trạng thái `starting`/`healthy`/`unhealthy` cùng giới hạn tự phục hồi.
3. Chọn đúng Kubernetes `startupProbe`, `readinessProbe` và `livenessProbe` theo hành vi ứng dụng.
4. Giải thích PID 1, exec/shell form, SIGTERM, SIGKILL, graceful shutdown, zombie reaping và termination grace period.
5. Phân biệt Kubernetes resource **requests** và **limits**, CPU throttling, container OOM, node-pressure eviction, PID exhaustion và ephemeral-storage exhaustion.
6. Chẩn đoán `CrashLoopBackOff`, `OOMKilled`, `Evicted`, probe failures và `ImagePullBackOff` không nhầm nguyên nhân.
7. Thiết kế bảo vệ runtime: non-root, read-only rootfs, drop capabilities, network policies, probe endpoints không lộ secrets.
8. Hoàn thành lab an toàn sử dụng Docker/Python và Kubernetes read-only hoặc dữ liệu mô phỏng, không cố ý gây OOM trên host dùng chung.
9. Lập checklist, chỉ số giám sát và runbook để xác minh remediation sau thay đổi cấu hình.

## 2. Sáu khái niệm thường bị đánh đồng

| Khái niệm | Câu hỏi thực sự | Không tự chứng minh |
|---|---|---|
| **Process running** | PID của tiến trình chính còn tồn tại không? | Ứng dụng xử lý request đúng |
| **Liveness** | Tiến trình có kẹt đến mức cần restart không? | Service sẵn sàng nhận traffic ngay |
| **Readiness** | Instance có nên nhận traffic từ Service không? | Process không có bug/CVE |
| **Startup** | Ứng dụng đã hoàn thành giai đoạn khởi động chưa? | Runtime sẽ ổn định mãi |
| **Health status** | Một phép thử cấu hình cụ thể hiện trả kết quả gì? | Mọi dependency/đường xử lý đều khỏe |
| **Security posture** | Image, quyền, cấu hình, secrets và hành vi có đáp ứng policy không? | Không thể bị tấn công |

Một HTTP endpoint trả 200 có thể chỉ chứng minh ứng dụng đủ khả năng trả lời một request rất đơn giản. Nếu endpoint đó không kiểm tra đường xử lý quan trọng, healthcheck có thể **false positive**. Ngược lại, nếu liveness kiểm tra database phải luôn đạt, một sự cố DB ngắn có thể gây **false negative** và vòng restart hàng loạt.

### 2.1. Health không phải readiness

Một service có thể còn sống nhưng **tạm chưa sẵn sàng** do chưa tải model, chưa warm cache hoặc đang drain kết nối khi shutdown. Trường hợp này thường nên rút khỏi load balancing qua readiness, không lập tức kill/restart tiến trình.

### 2.2. Health không phải security scan

Một image có thư viện chứa CVE, token nằm trong layer hoặc tiến trình chạy root vẫn có thể vượt mọi probe. Healthchecks không thay SBOM/vulnerability scanning, image signature, Pod Security Admission và runtime detections.

### 2.3. Health là phép thử đang chạy, không phải lời hứa

Probe được gọi theo chu kỳ, có timeout, có độ trễ giữa trạng thái thực và trạng thái được quan sát. Một instance có thể vừa pass probe nhưng fail request tiếp theo. Tránh tuyên bố `Ready=true` nghĩa **mọi request sẽ thành công**.

## 3. Xác định hợp đồng health trước khi viết probe

### 3.1. Hợp đồng mẫu cho API

~~~text
/startupz → 200 khi initialization đã xong; 503 khi còn khởi động
/livez    → 200 nếu event loop/worker nội bộ còn phục vụ;
            503 nếu phát hiện tiến trình mắc kẹt không tự hồi phục
/readyz   → 200 nếu instance nên nhận request;
            503 nếu đang drain, chưa warm hoặc phụ thuộc thiết yếu lỗi
~~~

Đây là mô hình ứng dụng minh họa, **không có chuẩn bắt buộc** phải dùng đúng ba đường dẫn đó. Nên ưu tiên probe **nhẹ, nhanh, có timeout, không chứa dữ liệu nhạy cảm và có hành vi rõ khi dependency lỗi**.

### 3.2. Dependency nào nên xuất hiện trong liveness?

Thông thường **không nên** đặt truy vấn database, gọi external payment gateway, kiểm tra DNS ngoài hoặc thực hiện migration vào liveness. Lý do:

1. Sự cố dependency không phải lúc nào được giải quyết bằng restart.
2. Khi nhiều replicas cùng restart, tải tăng lúc khôi phục và làm sự cố kéo dài.
3. Probe có thể tạo thêm traffic tới dependency đã quá tải.
4. Restart có thể cắt request, giao dịch hoặc khiến tiến trình khởi động lại tốn tài nguyên.

Nếu tiến trình thực sự bị deadlock và chỉ restart mới khôi phục, liveness có thể kiểm tra một heartbeat/health state nội bộ được thiết kế cẩn thận. Nhưng **health endpoint luôn trả 200** cũng tạo lỗ hổng quan sát.

### 3.3. Dependency nào nên xuất hiện trong readiness?

Tùy đặc tính dịch vụ:

- Một API bắt buộc phải có kết nối tới queue để nhận request có thể trả Not Ready khi không thể xử lý request mới.
- Một service có thể trả dữ liệu cache trong lúc DB chậm thì readiness không nhất thiết phải fail theo mọi lỗi DB.
- Một API đang shutdown cần dừng nhận traffic mới, dù còn xử lý requests cũ.
- Trong dịch vụ chỉ đọc, database primary bị lỗi nhưng replica còn tốt có thể vẫn Ready theo contract.

Phải cân nhắc **khả năng fail đồng loạt**. Một healthcheck check DB cấp cụm có thể rút toàn bộ replicas khỏi Service đúng lúc hệ thống cần graceful degradation.

### 3.4. Probe endpoint có thể bị abuse

Endpoint quá chi tiết có thể tiết lộ phiên bản package, internal hostnames, secrets hoặc trạng thái authentication. Probe gọi một query nặng nhiều lần có thể gây resource exhaustion. Không trả stack traces, tokens, environment variables hoặc thông tin khách hàng trong health response.

## 4. Docker HEALTHCHECK: chức năng, cú pháp và trạng thái

### 4.1. Ví dụ Dockerfile

~~~dockerfile
# TEMPLATE: kiểm tra tool có trong image.
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001

HEALTHCHECK --interval=15s --timeout=3s \
  --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/livez', timeout=2).read()"]

CMD ["python", "-u", "/app/app.py"]
~~~

Đây là mẫu ứng dụng Python; file `app.py` sẽ được cung cấp ở Lab A. Production cần dùng base image/manifest digest được kiểm tra, không chỉ tag động. Thời gian `interval`/`timeout`/`retries` là lựa chọn minh họa; nên tune theo độ trễ và năng lực runtime của service.

### 4.2. Cách Docker xử lý exit code

Docker healthcheck process chạy trong container theo lịch. Theo quy ước healthcheck:

- Exit code `0`: phép kiểm tra thành công.
- Exit code `1`: phép kiểm tra thất bại.
- Exit code `2`: được dành riêng; không dùng như một trạng thái tùy ý.

Docker có thể hiển thị health state `starting`, `healthy` và `unhealthy`. Giai đoạn `start-period` cho phép ứng dụng khởi động mà một số failures chưa bị tính để đi đến `unhealthy`. Một healthcheck **thành công trong start period** vẫn có ý nghĩa đối với state/counters; không coi `start-period` là khoảng “bỏ qua mọi kết quả” tuyệt đối.

### 4.3. Các tham số

| Tùy chọn | Ý nghĩa | Lưu ý |
|---|---|---|
| `--interval` | Khoảng giữa các healthcheck runs | Tần suất quá dày tốn tài nguyên |
| `--timeout` | Thời gian tối đa cho một lần kiểm tra | Nếu check bị block, có thể fail dù app tạm chậm |
| `--retries` | Số failures liên tiếp để đánh dấu unhealthy | Không tương đương số lần Docker tự restart |
| `--start-period` | Grace window lúc khởi động cho failure accounting | Hữu ích cho app khởi động chậm |
| `--start-interval` | Khoảng check trong start period trên bản Docker hỗ trợ | Kiểm tra Engine/API version trước khi dùng |
| `HEALTHCHECK NONE` | Vô hiệu hóa healthcheck thừa hưởng từ base | Cần lý do và policy review |

Không áp một timeout/interval mặc định cho mọi workload. Một ứng dụng startup 2 phút có nhu cầu khác với HTTP API khởi động vài giây.

### 4.4. `CMD` và `CMD-SHELL`

Ví dụ exec form:

~~~dockerfile
HEALTHCHECK CMD ["python", "-c", "import sys; sys.exit(0)"]
~~~

Ví dụ shell form:

~~~dockerfile
HEALTHCHECK CMD-SHELL test -f /tmp/ready.flag || exit 1
~~~

**Exec form** giúp tránh các trường hợp diễn giải shell không mong muốn, còn shell form phù hợp nếu thực sự cần pipeline/shell operators. Không nối dữ liệu người dùng chưa kiểm tra vào lệnh shell healthcheck. Lệnh `sys.exit(0)` chỉ dùng để minh họa cú pháp, **không phải một healthcheck có ý nghĩa**.

### 4.5. Xem health state và lịch sử

~~~bash
# Chỉ một container lab do bạn sở hữu.
docker inspect --format '{{json .State.Health}}' RUNTIME_LAB_CONTAINER
docker ps --filter "name=RUNTIME_LAB_CONTAINER"
docker events --filter container=RUNTIME_LAB_CONTAINER \
  --filter event=health_status
~~~

`docker events` có thể chạy liên tục cho tới khi dừng quan sát; chỉ dùng trong phiên lab có kiểm soát. Output healthcheck có thể chứa nội dung lệnh hoặc lỗi nên không vô tình đưa secrets vào logs.

## 5. Docker health status không đồng nghĩa restart policy

### 5.1. Container `unhealthy` có bị Docker Engine tự restart không?

**Không phải theo hành vi Docker Engine mặc định chỉ vì health state `unhealthy`.** Health state là tín hiệu riêng với trạng thái tiến trình và restart policy. Docker restart policies như `no`, `on-failure`, `always` hoặc `unless-stopped` chủ yếu quyết định xử lý khi container **exit**, theo ngữ nghĩa/phiên bản cụ thể.

Một container có PID 1 vẫn chạy và healthcheck trả nonzero liên tục có thể hiện `Up ... (unhealthy)` nhưng **không tự bị restart**. Docker Swarm, Compose orchestration, dịch vụ giám sát bên ngoài hoặc custom controllers có thể thêm cơ chế xử lý health riêng — phải xem **đúng lớp quản lý**, không khái quát từ một môi trường sang môi trường khác.

### 5.2. Restart loop không phải khắc phục tận gốc

Nếu tiến trình crash sau vài giây, restart policy có thể làm vòng lặp vô hạn. Kết quả:

- Mất in-flight requests và transient state.
- Tăng CPU/disk/network do liên tục khởi động.
- Làm nhiễu logs và che root cause.
- Có thể tạo DoS nếu dependency vẫn hỏng.

Phải chẩn đoán exit code, signal, memory, config, secrets và startup behavior. Chỉ tăng restart count không tự khắc phục ứng dụng.

### 5.3. Compose `healthcheck` và `depends_on`

Docker Compose hỗ trợ cấu hình `healthcheck` và, trong Compose versions phù hợp, `depends_on` với điều kiện như `service_healthy` để **đợi dependency đạt health condition khi khởi động dịch vụ phụ thuộc**.

~~~yaml
# TEMPLATE minh họa; không phải bảo đảm dependency luôn khỏe.
services:
  api:
    image: registry.example.invalid/training/api@sha256:REPLACE_WITH_DIGEST
    depends_on:
      db:
        condition: service_healthy
  db:
    image: registry.example.invalid/training/db@sha256:REPLACE_WITH_DIGEST
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
~~~

Các image/healthcheck ở ví dụ là **placeholders**, không thể áp trực tiếp. `depends_on` không đảm bảo API luôn khỏe **sau khi đã khởi động** khi database hỏng; application vẫn cần retry, timeout, circuit breaking và graceful degradation.

### 5.4. Docker HEALTHCHECK khác Kubernetes probes

Kubernetes **không mặc định sử dụng Dockerfile HEALTHCHECK** để quyết định readiness/liveness. Hãy viết probes trong **PodSpec** rõ ràng, theo ứng dụng và runtime, thay vì giả định healthcheck đã đóng gói trong image sẽ được Kubernetes áp đúng.

## 6. Kubernetes startup, readiness và liveness probes

### 6.1. So sánh chính xác hành động

| Probe | Đặt câu hỏi | Khi thất bại đủ ngưỡng |
|---|---|---|
| **startupProbe** | Ứng dụng đã khởi động xong chưa? | Kubelet có thể restart container theo probe failure |
| **readinessProbe** | Instance có nên nhận traffic Service không? | Pod/container bị đánh dấu Not Ready; endpoint không được chọn phục vụ traffic thông thường |
| **livenessProbe** | Container có cần được khởi động lại không? | Kubelet restart container theo quy tắc liveness |

Khi có `startupProbe`, Kubernetes trì hoãn chạy `livenessProbe` và `readinessProbe` cho đến khi startup probe thành công. Nó giúp tránh restart ứng dụng chậm khởi động chỉ vì liveness bắt đầu quá sớm.

### 6.2. Mẫu PodSpec

~~~yaml
# TEMPLATE để phân tích; image digest và môi trường đều là placeholders.
apiVersion: v1
kind: Pod
metadata:
  name: probe-example
  namespace: training
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
      ports:
        - name: http
          containerPort: 8000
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
        failureThreshold: 2
        successThreshold: 2
      livenessProbe:
        httpGet:
          path: /livez
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
~~~

Đây là **mẫu học thuật**, không apply khi chưa có image thật và rà soát ứng dụng, Service/Ingress/NetworkPolicy, quota, securityContext và ngân sách resources.

### 6.3. Readiness failure không mặc định restart

Khi `/readyz` trả lỗi đủ ngưỡng, kubelet cập nhật tình trạng Ready và Service endpoints sẽ điều chỉnh theo điều kiện/implementation tương ứng. Container **không bị restart chỉ vì readiness failure**. Đây là điều kiện thích hợp cho trạng thái warming, draining và tạm mất khả năng phục vụ.

Không suy `NotReady` luôn đồng nghĩa Pod bị gỡ khỏi mọi đường mạng; direct Pod IP traffic, external load balancer hoặc custom routing có thể có hành vi riêng. Kiểm tra cả EndpointSlices và load balancer integration.

### 6.4. Liveness failure khởi động lại container

Nếu liveness failure liên tiếp vượt `failureThreshold`, kubelet coi container cần restart. Khi restart, quá trình termination có thể chịu `terminationGracePeriodSeconds` theo cấu hình và implementation. Liveness không dành cho việc phản ứng với mọi lỗi dependency tạm thời.

### 6.5. Startup probe bảo vệ slow startup

Trong mẫu, `periodSeconds=5` và `failureThreshold=24` tạo **ngân sách xấp xỉ 120 giây** trước ngưỡng startup failures, chưa tính timing, scheduling, timeout và initial delay cụ thể. Không gọi đó là deadline chính xác tuyệt đối.

Nếu không có startupProbe, có thể dùng initialDelaySeconds cho liveness/readiness, nhưng startupProbe thường phù hợp hơn khi startup duration dao động. Chọn số liệu dựa vào metrics p95/p99 và điều kiện khởi động thực.

## 7. Các cơ chế probe và chi phí bảo mật

### 7.1. HTTP GET probes

Với Kubernetes HTTP probes, kết quả HTTP trong khoảng **200–399** được coi thành công theo semantics chuẩn; nhiều lỗi kết nối/timeout hoặc status bên ngoài khoảng đó là thất bại. Trạng thái **302 redirect vẫn có thể được tính thành công** trong những điều kiện Kubernetes hỗ trợ, nên không dùng redirect để “chứng minh login được xác thực”.

Health endpoint nên trả status đơn giản và nhanh, thường 200 khi đạt và 503 khi không đạt, không chứa secrets. Kubelet thường kết nối tới **Pod IP** qua port/path đã cấu hình; một HTTP server chỉ bind `127.0.0.1` bên trong container có thể **không truy cập được** qua kubelet HTTP probe. Nếu dùng HTTP probe, ứng dụng phải listen trên interface phù hợp (ví dụ `0.0.0.0` với kiểm soát network/authorization thích hợp).

### 7.2. TCP socket probes

TCP probe kiểm tra khả năng mở kết nối tới port; server có thể chấp nhận TCP nhưng application handler đang lỗi. Do đó đây là một phép thử **nông**: hữu ích khi không có endpoint chuyên dụng nhưng không thay chứng cứ ứng dụng ready.

### 7.3. Exec probes

Exec probe chạy một lệnh trong container; exit code 0 thường là success. Không cần shell nếu dùng mảng command:

~~~yaml
readinessProbe:
  exec:
    command:
      - /app/probe
      - --mode=readiness
  periodSeconds: 10
  timeoutSeconds: 2
~~~

Nếu command thực sự cần shell operators, phải gọi `/bin/sh` rõ ràng; distroless image có thể **không có shell**, nên đừng cài shell bằng mọi giá chỉ để probe. Không nhúng token/password trong probe command, vì có thể lộ qua process arguments, pod specs hoặc diagnostic logs.

### 7.4. gRPC probes

Kubernetes hỗ trợ gRPC health checking theo phiên bản/kỹ thuật tương ứng, thường dùng numeric port và chuẩn gRPC health service. Built-in gRPC probe có giới hạn về host name, named ports, TLS/authentication; không mặc định hoạt động với endpoint gRPC bắt buộc TLS có client auth. Có thể cân nhắc exec probe/chương trình healthcheck riêng nếu phù hợp, nhưng không tắt TLS production chỉ vì probe fail.

### 7.5. Probe frequency có thể trở thành DoS

Một cluster với 500 Pods, mỗi Pod có readiness probe thực hiện truy vấn DB nặng mỗi giây, có thể tự tạo hàng trăm truy vấn mỗi giây vào dependency đang quá tải. Thiết kế probe **O(1) nhẹ**, có cache trạng thái nội bộ hoặc kiểm tra hạn chế, không mở giao dịch dữ liệu nghiệp vụ.

### 7.6. Endpoint bảo mật

- Không đưa raw error messages chứa internal IPs, credentials hoặc dependency topology vào response.
- Không yêu cầu static bearer token nằm trong PodSpec HTTP headers.
- Nếu cần endpoint chỉ phục vụ kubelet, cân nhắc mạng/port/policy phù hợp và khả năng điều khiển truy cập.
- Không mở health endpoint ra public Ingress nếu không cần.
- Giới hạn size và latency output; giữ logs ngắn gọn.
- HTTP probe của kubelet không thay TLS protection cho external production APIs.

## 8. Tính ngưỡng probe và tránh restart do quá tải

### 8.1. Các tham số phổ biến

| Tham số | Tác dụng | Sai lầm thường gặp |
|---|---|---|
| `initialDelaySeconds` | Trì hoãn lần probe ban đầu | Dùng delay cố định quá thấp cho app cold start biến động |
| `periodSeconds` | Chu kỳ probe | Cài 1 giây với endpoint tốn tài nguyên |
| `timeoutSeconds` | Deadline mỗi lần probe | Cài thấp hơn latency thực tế khi CPU bị throttle |
| `failureThreshold` | Số failures liên tiếp để kết luận thất bại | Lẫn với tổng số failures từ lúc Pod chạy |
| `successThreshold` | Số successes liên tiếp để coi healthy lại (readiness có thể >1) | Đặt >1 cho liveness/startup (không hợp lệ theo API constraints) |
| `terminationGracePeriodSeconds` | Khoảng để dừng tiến trình trước forced termination | Nghĩ app chắc chắn dừng sạch dù OOM kill |

### 8.2. Ví dụ sizing readiness

Một API có p99 local health endpoint khoảng 150 ms khi CPU normal, nhưng dưới CPU pressure có thể lên 800 ms. Nếu `timeoutSeconds=1`, `periodSeconds=5`, `failureThreshold=2`, một khoảng nghẽn ngắn có thể rút traffic khỏi instance.

Giải pháp có thể là giảm chi phí probe, tăng CPU requests hoặc điều chỉnh timeout/failure thresholds theo **dữ liệu đo thực**, không phải cứ nhân timeout lên 100 giây. Thời gian probe cần phù hợp với thời gian khách hàng chấp nhận và sức khỏe downstream.

### 8.3. Phân biệt recovery và overload spiral

~~~mermaid
flowchart TD
  LOAD["Traffic tăng hoặc dependency chậm"] --> CPU["CPU throttling / queue length tăng"]
  CPU --> PRB["Probe timeout"]
  PRB --> BAD{"Probe nào thất bại?"}
  BAD -->|"Readiness"| OUT["Rút instance khỏi Service endpoints"]
  BAD -->|"Liveness"| RESTART["Restart + cache cold + mất in-flight"]
  RESTART --> LOAD
  OUT --> FEWER["Ít ready replicas hơn → mỗi replica chịu thêm tải"]
  FEWER --> LOAD
~~~

Vòng lặp này không xảy ra ở mọi deployment, nhưng là cảnh báo: chọn probe semantics sai có thể **khuếch đại sự cố**. Cần load testing, đủ capacity/replicas và giảm latency health endpoints.

### 8.4. Recovery nên có hysteresis

`readinessProbe.successThreshold` lớn hơn 1 (ví dụ 2) có thể giúp ngăn instance flapping ngay khi recover. Nhưng không được dùng để che rủi ro readiness never recovers. Khi fail đồng loạt, điều tra trước khi tăng `failureThreshold` tùy tiện.

## 9. Vòng đời tiến trình trong container

### 9.1. PID 1 có vai trò đặc biệt

Tiến trình đầu tiên trong PID namespace của container thường là PID 1. Nó nhận termination signals từ runtime và có trách nhiệm quản lý các tiến trình con nếu ứng dụng tạo subprocesses. PID 1 trên Linux có một số hành vi xử lý signal/default actions khác với tiến trình thông thường; **không nên phụ thuộc vào signal default** khi thiết kế graceful shutdown.

### 9.2. Exec form vs shell form của ENTRYPOINT/CMD

~~~dockerfile
# Thường nên dùng exec form:
ENTRYPOINT ["python", "-u", "/app/server.py"]
~~~

~~~dockerfile
# Cẩn trọng: shell có thể là PID1, không forward signal như mong đợi:
ENTRYPOINT python -u /app/server.py
~~~

Shell form chạy thông qua shell, dễ tạo process tree nơi signal đến shell thay vì app. Nếu cần shell wrapper, sử dụng `exec` để thay shell bằng chương trình chính:

~~~sh
#!/bin/sh
set -eu
# Làm startup validation nhẹ, không in secrets.
exec python -u /app/server.py
~~~

Wrapper có thể cần `tini`/`--init` hoặc process supervisor phù hợp để reap zombie children, nhưng tránh cài process manager phức tạp nếu một service có thể chạy một PID chính an toàn.

### 9.3. Signal cơ bản

| Signal | Vai trò | Ứng dụng nên làm |
|---|---|---|
| `SIGTERM` | Yêu cầu kết thúc có trật tự | Dừng nhận việc mới, drain in-flight, flush/close resources |
| `SIGINT` | Thường do interactive interrupt | Có thể dùng đường cleanup tương tự SIGTERM |
| `SIGKILL` | Buộc tiến trình kết thúc, không bắt/ignore được | **Không chạy cleanup handler** |
| `SIGCHLD` | Có tiến trình con thay đổi/trở thành zombie | Parent/init phải reap khi cần |
| `SIGQUIT` | Semantics phụ thuộc ứng dụng | Chỉ dùng nếu được runtime/framework hỗ trợ |

Đừng sửa code thành “bắt SIGKILL rồi dọn dẹp”; **không thể bắt signal này**.

### 9.4. Zombie process

Một parent có thể tạo subprocess rồi không gọi `wait`/reap, dẫn tới zombie entries và tiêu hao PID table. Trong image có nhiều subprocesses, dùng init wrapper như Docker `--init` hoặc process manager nhỏ thích hợp, hoặc sửa app tự reap children. Không xem `pids-limit` là giải pháp duy nhất cho zombie leak.

## 10. Docker stop, restart policy và đường kết thúc container

### 10.1. Lúc `docker stop`

Theo hành vi Docker Engine thông dụng, `docker stop` gửi signal dừng (thường SIGTERM hoặc `STOPSIGNAL` đã cấu hình) tới tiến trình chính, rồi đợi timeout/grace trước khi gửi SIGKILL nếu tiến trình chưa thoát. Thời gian mặc định và khả năng cấu hình có thể thay đổi theo platform/version và daemon options.

~~~bash
# Chỉ dùng cho container lab do bạn tạo; không nhắm production.
docker stop --time 10 runtime-health-lab
~~~

Ứng dụng nên chủ động xử lý SIGTERM và kết thúc trong timeout. Không ép dừng một container đang ghi dữ liệu production chỉ để kiểm tra lệnh.

### 10.2. `STOPSIGNAL`

Dockerfile có thể chỉ định:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

Không tùy tiện đổi sang signal mà framework không xử lý. Dockerfile `STOPSIGNAL` không thay Kubernetes readiness/drain hoặc quy trình shutdown ở ứng dụng.

### 10.3. Restart policy trong Docker

| Policy | Khái quát |
|---|---|
| `no` | Không tự restart theo Docker restart policy |
| `on-failure[:N]` | Restart khi tiến trình exit nonzero theo điều kiện/số lần |
| `always` | Nỗ lực restart theo lifecycle rules của daemon |
| `unless-stopped` | Giống always nhưng lưu ý trường hợp đã dừng theo chủ ý |

Khác biệt chi tiết về manual stop, daemon restart và backoff tùy Docker version. **Một container vẫn chạy nhưng healthcheck báo `unhealthy` không tự kích hoạt các policy đó.**

### 10.4. Dừng sạch không có nghĩa mọi giao dịch thành công

Nếu SIGTERM đến lúc có request đang ghi DB, ứng dụng phải xử lý consistency, idempotency và transaction boundaries. Grace period chỉ cho cơ hội hoàn thành; nó không tạo guarantees về exactly-once processing. Dùng queue visibility/ack, idempotency keys hoặc transaction safeguards theo hệ thống nghiệp vụ.

## 11. Kubernetes Pod termination và graceful shutdown

### 11.1. Diễn biến điển hình

Khi Pod được xóa theo cách thông thường (ví dụ rollout của Deployment), Kubernetes thực hiện một giai đoạn kết thúc có kiểm soát, thay vì mặc định kill mọi process ngay lập tức:

~~~mermaid
flowchart TD
  REQ["Pod deletion / rolling update"] --> TERM["Pod có deletionTimestamp / terminating"]
  TERM --> EP["EndpointSlice/Service routing được cập nhật"]
  TERM --> PRE["preStop hook nếu có, khi grace period đang chạy"]
  PRE --> SIG["Kubelet/runtime gửi stop signal cho PID1"]
  SIG --> DRAIN["Application dừng nhận việc mới và drain"]
  DRAIN --> DONE{"Thoát trước deadline?"}
  DONE -->|"Có"| EXIT["Container exits cleanly"]
  DONE -->|"Không"| KILL["Forced termination, thường SIGKILL"]
~~~

Sơ đồ mô tả luồng logic; **việc endpoint cập nhật và hook/signal có thể diễn ra đồng thời/không tuyệt đối theo thứ tự**. Một số endpoint/client vẫn gửi request trong thời gian propagation; không thể chỉ dựa vào status Terminating để bảo đảm traffic đã dừng.

### 11.2. `terminationGracePeriodSeconds`

PodSpec có trường:

~~~yaml
spec:
  terminationGracePeriodSeconds: 30
~~~

Giá trị 30 giây là mặc định phổ biến khi không override. Kubelet bắt đầu đếm grace period khi xử lý termination; **thời gian của preStop hook cũng tính vào ngân sách**, không phải 30 giây dành riêng cho app sau khi hook chạy. Với một số hành vi/phiên bản, kubelet có thể gia hạn nhỏ khi preStop còn chạy, nhưng không thiết kế shutdown phụ thuộc vào gia hạn đó.

### 11.3. `preStop` dùng khi nào?

Ví dụ mẫu:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
      lifecycle:
        preStop:
          exec:
            command: ["/app/prepare-shutdown"]
~~~

`preStop` có thể báo ứng dụng chuyển `readiness=false` hoặc kích hoạt drain. Nhưng:

- Không mặc định có `/bin/sh` hoặc `curl` trong distroless image.
- Hook có thể không thực hiện như mong đợi nếu container đã chết hoặc node mất.
- Nếu hook bị block, nó ăn hết termination budget.
- Không gửi credentials qua command arguments hoặc logs.
- Không dùng `sleep 30` như giải pháp vạn năng; delay chỉ hữu ích nếu được tính dựa trên traffic propagation và có giới hạn.

### 11.4. Probe và termination có quan hệ nhưng không thay nhau

Khi SIGTERM đến, app nên dừng nhận việc mới. Kubernetes cập nhật endpoint state khi Pod terminating, nhưng **connection đang tồn tại** có thể còn request in flight. Readiness false không tự chấm dứt long-lived HTTP/2, WebSocket hoặc queue consumers. App cần hỗ trợ drain phù hợp với protocol.

### 11.5. Restart process không phải lúc nào có graceful period

Memory OOM kill do cgroup, node crash, power loss hay forced termination có thể làm process chết **không nhận SIGTERM kịp**, không chạy cleanup handler. Vì vậy ứng dụng phải có cơ chế recovery/replay/idempotency và data durability, không giả định mọi shutdown đều sạch.

## 12. Thiết kế shutdown an toàn cho HTTP, worker và queue consumers

### 12.1. HTTP API

Một luồng shutdown mẫu:

1. Nhận SIGTERM, đặt cờ `draining=true`.
2. Ngừng nhận các đơn vị công việc mới (hoặc HTTP server ngừng accept connections mới theo framework).
3. Để requests đang chạy kết thúc trong budget rõ ràng.
4. Flush logs/metrics buffered và đóng DB connections/caches.
5. Hoàn tất trong thời gian nhỏ hơn grace period, để lại khoảng dự phòng.
6. Exit với trạng thái phù hợp; không che lỗi nghiêm trọng bằng exit 0 một cách máy móc.

Nếu có external load balancer, cần tính propagation và connection draining của hệ thống đó. Không đảm bảo chỉ đổi readiness là đủ cho mọi network path.

### 12.2. Queue worker

Worker xử lý thông điệp cần:

- Dừng polling/lấy jobs mới khi đang drain.
- Chỉ ACK sau khi công việc thành công theo semantics của queue.
- Nếu không hoàn thành, để retry/redelivery theo cơ chế queue; tránh mất message.
- Dùng idempotency hoặc deduplication để xử lý trường hợp message bị xử lý lại.
- Không giữ SIGTERM handler chạy vô hạn để hoàn tất một job không có deadline.

### 12.3. CronJob/Job

Job có lifecycle và restart policy khác Deployment:

- Pod chạy Job thường dùng `restartPolicy: Never` hoặc `OnFailure` theo quy định Kubernetes Job.
- Job có thể có `activeDeadlineSeconds`, `backoffLimit` và giới hạn thời gian/chạy lại.
- CronJob có `concurrencyPolicy` và deadline lịch riêng.

Đừng dùng liveness probe để reset một batch job hợp lệ chỉ vì xử lý lâu. Tốt hơn là có progress/timeout ở layer job controller và dữ liệu application.

### 12.4. Shutdown dưới gián đoạn bảo mật

Nếu workload bị nghi compromise, incident response có thể yêu cầu cô lập và bảo toàn evidence trước khi rollout. Tuy nhiên nếu rủi ro exfiltration đang hoạt động, có thể cần cắt kết nối nhanh. Quyết định phải cân bằng bằng chứng, quyền hạn, liên tục dịch vụ và khả năng bảo toàn dữ liệu. Không để healthcheck tự động xóa forensic evidence.

## 13. Resource requests và limits: mục đích khác nhau

### 13.1. Requests dùng để đặt chỗ/điều phối

Kubernetes `resources.requests` biểu thị lượng tài nguyên mà scheduler dựa vào để đặt Pod lên node (cùng các admission/quota và cơ chế khác). Nó không phải hard cap của CPU/memory runtime; Pod có thể sử dụng nhiều hơn request nếu tài nguyên sẵn.

### 13.2. Limits dùng để kiểm soát tiêu thụ

`resources.limits` đặt ngưỡng được runtime/kernel thực thi theo loại tài nguyên:

- **CPU limit** thường áp dụng quota/throttling thay vì giết process mỗi khi dùng CPU nhiều.
- **Memory limit** có thể dẫn đến cgroup OOM kill nếu mức sử dụng/cơ chế bộ nhớ vượt ranh giới.
- **Ephemeral storage limit** có thể dẫn tới eviction khi vượt tiêu chí quản lý storage.
- **PID limits** thường được kiểm soát ở runtime/node cấp riêng, có thể làm process spawn fail.

Hành vi cụ thể thay đổi theo cgroup v1/v2, kernel, runtime, Kubernetes version và tính năng cluster. Không diễn giải mọi limit như `SIGKILL`.

### 13.3. Ví dụ requests/limits

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
    ephemeral-storage: 64Mi
  limits:
    cpu: 500m
    memory: 256Mi
    ephemeral-storage: 256Mi
~~~

Đây là ngân sách lab, **không phải sizing production**. Resource dimensions phải được đo và hiệu chỉnh theo CPU/memory/ephemeral-storage peaks, latency SLO, scheduling pressure và node capacity.

### 13.4. Đơn vị và chính sách mặc định

- `100m` CPU tương đương 0,1 CPU.
- `500m` CPU tương đương 0,5 CPU.
- `64Mi` memory bằng 64 × 2^20 bytes.
- `100M` memory là đơn vị thập phân khác `100Mi`.
- `0.5` CPU và `500m` CPU biểu thị cùng lượng CPU.

Một số namespaces dùng `LimitRange` hoặc `ResourceQuota`, có thể áp defaults hoặc từ chối Pod thiếu requests/limits. Vì thế phải kiểm tra **PodSpec hiệu lực**, không chỉ template source.

## 14. CPU throttling: ứng dụng chậm chứ không nhất thiết chết

### 14.1. CPU quota và throttling

Khi CPU usage vượt `cpu.limit` trong một cgroup, CFS bandwidth control hoặc cơ chế scheduler tương ứng có thể **throttle** (hạn chế runnable time) process. Tiến trình còn sống, nhưng requests có thể chậm, hàng đợi tăng và probes có thể timeout.

Ví dụ:

~~~text
CPU request = 100m
CPU limit   = 200m
Peak need   = 700m trong đợt traffic
Observed    = CPU throttling, latency p99 tăng
Possible    = readiness/liveness timeouts nếu timeout quá thấp
~~~

Thí dụ mô tả xu hướng, **không cho một tỷ lệ throttling cố định** vì còn phụ thuộc quota period, node load, threading và cgroup implementation.

### 14.2. CPU throttling khác OOM kill

| Tín hiệu | CPU throttling | Memory OOM |
|---|---|---|
| Process còn sống? | Thường có | Có thể bị kill |
| Kernel action | Chậm/giới hạn CPU chạy | Memory reclaim/OOM killer, kill một hoặc nhiều processes |
| Exit code | Không nhất thiết có | Có thể thấy 137 khi SIGKILL, nhưng không duy nhất |
| Observability | Throttled periods/time, CPU demand, latency | Working set/RSS, cgroup OOM events, `OOMKilled` |
| Hướng xử lý | Profile CPU, tối ưu, điều chỉnh limit/request, scale | Kiểm tra leak/spikes, điều chỉnh memory, workload design |

### 14.3. Cgroup CPU metrics

Trong môi trường phù hợp, cgroup v2 có thể cung cấp `cpu.stat` chứa `nr_throttled` và `throttled_usec`; cgroup v1 có thể dùng `cpu.stat` với các field khác. Không giả định một fixed path có ở mọi container, runtime hoặc node.

Các metrics Prometheus thường theo dõi throttling qua các chỉ số do container runtime/cAdvisor/exporter cung cấp, nếu môi trường có cấu hình thu thập phù hợp. Cần biết semantics và counters reset khi container restart.

### 14.4. HPA không tự sửa liveness sai

Horizontal Pod Autoscaler có thể dựa vào CPU utilization hoặc custom metrics để điều chỉnh replicas. Nhưng HPA phụ thuộc CPU requests và availability/quality của metrics, có độ trễ và giới hạn capacity. Một ứng dụng liên tục restart do liveness timeout có thể làm auto-scaling khó ổn định.

Trước khi tăng replica vô hạn, kiểm tra CPU throttling, request queueing, cold start, dependencies và probe costs.

## 15. Memory limits, OOMKilled và kubelet eviction

### 15.1. Container OOM kill

Khi tiến trình/cgroup vượt ngưỡng memory mà hệ thống không thể reclaim đủ, kernel có thể OOM kill process. Kubernetes thường hiển thị `lastState.terminated.reason: OOMKilled` khi container được ghi nhận chết do cgroup OOM, có thể kèm `exitCode: 137`.

**Exit code 137 một mình không phải bằng chứng chắc chắn của OOM**: SIGKILL từ lệnh/operator/timeouts khác cũng có thể tạo exit status tương tự. Cần kết hợp `reason`, cgroup/kernel events, timestamp và workload resource metrics.

### 15.2. OOM kill không phải graceful shutdown

Kernel OOM killer có thể kill process mà không gửi SIGTERM trước. App không có thời gian xả log/buffer hoặc release application locks qua handler. Vì vậy:

- Tránh lưu state quan trọng chỉ trong RAM.
- Thiết kế job retry/idempotency.
- Dùng durable queues/databases khi cần.
- Có memory profiling, đo spikes và load testing.
- Không dựa vào `preStop` để cứu một process đã bị OOM kill.

### 15.3. Node pressure eviction khác container OOM

Khi node chịu memory/ephemeral-storage/PID pressure, kubelet có thể **evict Pods** theo ngưỡng và chính sách node. Pod có thể hiện `status.reason: Evicted` và event giải thích pressure. Điều đó không tự đồng nghĩa container vượt `memory.limit` của chính nó.

Tách ba câu hỏi:

1. Container có vượt cgroup memory limit không?
2. Node có đang thiếu bộ nhớ/đĩa/PIDs không?
3. Kubelet/runtime đã kill/restart container hay evict toàn Pod?

Khi nhìn `Evicted`, kiểm tra node conditions, eviction events, requests/QoS và usage; không chỉ tăng memory limit của một container mà bỏ qua capacity của node.

### 15.4. QoS classes

Kubernetes thường phân loại Pod vào `Guaranteed`, `Burstable` hoặc `BestEffort` theo requests/limits và tài nguyên tương ứng. QoS là một tín hiệu trong cơ chế OOM/eviction priority, **không tạo miễn nhiễm tuyệt đối** khỏi OOM hoặc eviction.

Một Pod có requests/limits CPU và memory bằng nhau ở mọi container có thể đạt Guaranteed (nếu đáp ứng các điều kiện liên quan). Một Pod không đặt requests/limits thường là BestEffort; đừng cố gắng đạt QoS label bằng cách đặt limits bất hợp lý, vì có thể làm CPU throttling/OOM nhiều hơn.

### 15.5. Memory metrics có bẫy

`kubectl top pods` phụ thuộc Metrics Server/metrics pipeline và hiển thị snapshot; đó không phải biểu đồ peak RSS mọi thời điểm. `working_set`, RSS, page cache, anonymous memory và OOM accounting có semantics khác. Cần xem trend/histogram và cgroup events cùng application logs.

Không chụp một snapshot thấp rồi kết luận process không có memory spike vài giây trước đó.

## 16. PIDs, file descriptors và ephemeral storage

### 16.1. PID exhaustion

Container spawn quá nhiều processes/threads có thể đạt giới hạn PID/cgroup, khiến `fork`/`clone` thất bại. Điều này có thể do bug, zombie leak, worker pool không giới hạn hoặc hành vi tấn công.

Các lớp kiểm soát:

- Docker `--pids-limit` trên container khi phù hợp.
- Kubernetes/node PID limit/quota theo hỗ trợ của runtime/kubelet.
- Application concurrency limits, bounded pools và child reaping.
- Monitoring `pids.current`/`pids.max` trong cgroup phù hợp.

Không đề xuất chạy fork bomb để thử giới hạn trên máy chung. Thay bằng test với fixture/safe concurrency giới hạn nhỏ.

### 16.2. File descriptor limits

Số connections/files mở có thể vượt `RLIMIT_NOFILE` hoặc giới hạn runtime, gây lỗi `Too many open files`. Đây là một loại resource exhaustion khác với memory OOM.

Chẩn đoán: process fd count, open file limits, connection pools, leaked sockets và logs. Không đặt `ulimit -n unlimited` vô điều kiện trong production; cần sizing, quota và policy.

### 16.3. Ephemeral storage

Image writable layer, logs, local `emptyDir` (trên node filesystem), temporary files và caches có thể tiêu thụ local ephemeral storage. Kubernetes có cơ chế requests/limits/eviction cho ephemeral storage, phụ thuộc node layout và monitoring được hỗ trợ. Nếu container ghi dữ liệu vô hạn ra writable layer, có thể bị eviction hoặc lỗi filesystem, không nhất thiết báo OOMKilled.

Đối với `emptyDir.medium: Memory`, dữ liệu dùng tmpfs được tính vào memory accounting và có thể làm tăng rủi ro memory pressure/OOM. Cần phân biệt memory-backed emptyDir với disk-backed emptyDir.

### 16.4. Read-only root filesystem

`readOnlyRootFilesystem: true` giảm khả năng sửa root filesystem trong runtime, nhưng ứng dụng vẫn có thể cần write path tạm (ví dụ `/tmp`) qua volume riêng được giới hạn. Đừng bỏ security control chỉ vì app ban đầu fail ghi file; xác định đúng writable paths, set ownership và giới hạn size nếu có hỗ trợ.

### 16.5. Disk full vs unhealthy

Ứng dụng có thể vẫn trả `/livez` 200 khi không ghi được logs hoặc job outputs, hoặc health endpoint có thể fail nếu policy xem ghi storage là yếu tố bắt buộc. Quyết định này thuộc **health contract**: đừng đơn giản thêm phép ghi file vào liveness mỗi 5 giây, vì nó có thể tăng I/O và khiến process restart khi node disk pressure mà restart không giải quyết được.

## 17. Hành vi khi vượt giới hạn: bảng tổng hợp

| Giới hạn/sự kiện | Hành vi điển hình | Dấu hiệu cần kiểm tra | Hướng xử lý |
|---|---|---|---|
| CPU quota exceeded | Throttle; process thường còn sống | CPU throttling counters, latency, timeouts | Profile, tune CPU request/limit, scale |
| Memory cgroup OOM | Một hoặc nhiều processes có thể bị kill | `OOMKilled`, cgroup memory.events, restart timestamps | Profile memory, fix leak/spike, re-size |
| Node memory pressure | Kubelet có thể evict Pod | Node conditions, `Evicted`, events | Node capacity, QoS/requests, distribute workloads |
| Ephemeral-storage pressure/limit | Write failure/Pod eviction | `DiskPressure`, storage events, logs growth | Bound logs/caches, use suitable volumes |
| PID cgroup limit | Fork/clone fails | `pids.current` vs `pids.max`, errors | Bounded concurrency, reap children |
| File-descriptor limit | Open/socket fails | `EMFILE` errors, fd usage/ulimit | Fix leaks, size limits/pools |
| Read-only rootfs | Writes to rootfs fail | `EROFS`, permission errors | Correct ephemeral volumes/paths |
| Readiness probe failures | Instance Not Ready | Pod conditions, probe events, EndpointSlices | Diagnose dependencies/capacity |
| Liveness probe failures | Kubelet restart container | Probe events/restart count, previous logs | Fix health semantics/performance |
| Startup probe failures | Kubelet restart container before startup completes | Startup probe events and timing | Tune startup budget, fix init |
| Docker healthcheck unhealthy | Health status changes; PID may still run | `docker inspect .State.Health` | Diagnose app/check; not automatic Docker restart |
| Termination grace expiry | Forced process termination | Events, shutdown logs, exit status | Shorten drain/fix SIGTERM handler |
| Registry image pull failure | Container may never start | `ErrImagePull`/`ImagePullBackOff` | Registry TLS/auth/digest; not probes |

Các dòng mô tả **hành vi phổ biến, không phải điều kiện tuyệt đối**. Tác động phụ thuộc phiên bản runtime, cgroup, kubelet, Pod/controller và cấu hình node; phải kiểm tra evidence trước khi áp remediation.

## 18. Chẩn đoán `CrashLoopBackOff`, `OOMKilled` và `Evicted`

### 18.1. `CrashLoopBackOff` là trạng thái chờ, không phải root cause

Khi container liên tục exit/restart, kubelet có thể áp dụng backoff và hiển thị `CrashLoopBackOff`. Nguyên nhân có thể là:

- App crash do exception/config không hợp lệ.
- Missing/mis-scoped Secret/ConfigMap.
- Liveness/startup probe fail.
- OOM kill.
- File permissions/read-only filesystem.
- Dependency không truy cập được và app chủ động exit.
- Sai ENTRYPOINT/architecture/binary dependencies.

Không sửa bằng cách xóa rồi tạo lại Pod mà không xem logs/events.

### 18.2. Các lệnh đọc an toàn

~~~bash
# Chỉ trên namespace và resource được cấp quyền.
kubectl -n training get pods -o wide
kubectl -n training describe pod POD_NAME
kubectl -n training logs POD_NAME -c CONTAINER_NAME --tail=100
kubectl -n training logs POD_NAME -c CONTAINER_NAME \
  --previous --tail=100
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`POD_NAME`, `CONTAINER_NAME` là placeholders. `--previous` hữu ích sau restart nếu container trước còn có logs được runtime giữ; không bảo đảm logs có sẵn sau mọi sự kiện/retention. **Redact tokens/PII** trước khi chia sẻ output.

### 18.3. Đọc terminated state bằng JSONPath

~~~bash
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}'
~~~

Đây là trường của container status, không phải luôn có giá trị khi chưa từng terminate. Nếu thiếu `lastState.terminated`, phải xem current `state`, events, logs và node conditions.

### 18.4. Phân biệt lỗi probe với resource kill

~~~text
RestartCount tăng + Liveness probe failed events
    → có thể do liveness threshold, xem app latency/cpu/dependency.

LastState Reason=OOMKilled
    → xem memory cgroup/usage, không gán lỗi cho liveness ngay.

Pod Reason=Evicted + Node DiskPressure
    → xem node ephemeral-storage/logs, không nhầm container OOM.

Pod Pending/ImagePullBackOff
    → image chưa chạy; healthcheck của app chưa phải nguyên nhân.
~~~

### 18.5. Một event không kể hết câu chuyện

Một application bị CPU throttle có thể làm liveness fail, restart làm cache cold, rồi memory spike/OOM trong startup. Cần **timeline** có timestamps cho CPU/memory, probe events, app logs, node conditions và rollout changes. Không bắt buộc chỉ chọn một nguyên nhân.

## 19. Ví dụ Kubernetes PodSpec tương đối chặt chẽ

### 19.1. Template bảo mật + availability

~~~yaml
# TEMPLATE — thay image digest, paths và budgets bằng giá trị đã verify.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-runtime-example
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-runtime-example
  template:
    metadata:
      labels:
        app: api-runtime-example
    spec:
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8000
          env:
            - name: APP_BIND
              value: "0.0.0.0"
          securityContext:
            runAsUser: 10001
            runAsGroup: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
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
            successThreshold: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
~~~

**Lưu ý an toàn và chính xác:**

- Image reference chỉ là placeholder; **không apply** trước khi có digest thật.
- `emptyDir.medium: Memory` được tính vào memory usage của workload; `sizeLimit` cần hỗ trợ và kiểm tra hiệu lực theo runtime/Kubernetes.
- Readiness HTTP probe qua Pod IP yêu cầu ứng dụng lắng nghe interface phù hợp; `APP_BIND=0.0.0.0` không đồng nghĩa expose public Internet nếu network/Service chưa cho phép.
- `replicas: 2` không đảm bảo high availability nếu cùng node/zone; cần topology spread, PDB và rollout strategy theo yêu cầu.
- Cấu hình không thay SBOM/CVE/secret scan, image signing/provenance hoặc NetworkPolicy/ServiceAccount/PSA.
- `readOnlyRootFilesystem` không xóa quyền đọc dữ liệu bị đóng gói trong image; app vẫn cần secret management đúng.

### 19.2. PodDisruptionBudget không giải quyết mọi outage

PDB giúp giới hạn một số voluntary disruptions đi qua eviction API theo các điều kiện được hỗ trợ. Nó **không ngăn** container OOM kill, node crash, liveness restart hay mọi trường hợp forced rollout. Không dùng PDB để che liveness sai hoặc resource sizing thiếu.

### 19.3. Rollout và traffic draining

Deployment rolling update cần readiness thực sự phản ánh khả năng nhận request, termination grace đủ cho in-flight work và capacity dự phòng. Một Pod Ready quá sớm có thể nhận traffic trước warmup; một Pod terminating mà app không drain có thể làm requests lỗi khi rollout.

## 20. Docker runtime limits và Kubernetes limits không phải cùng API

### 20.1. Docker run mẫu an toàn cho lab

~~~bash
# Chỉ dùng image lab tin cậy, không dùng privileged/mount Docker socket.
docker run --detach \
  --name runtime-health-lab \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 256m \
  --cpus 0.5 \
  local/runtime-health:lab
~~~

Lệnh trên sẽ chạy được sau khi hoàn thành Lab A và có image `local/runtime-health:lab`. `--network none` cho phép healthcheck truy cập **loopback trong container** nhưng ngăn external network; không dùng cấu hình này cho API cần external dependencies.

### 20.2. Ý nghĩa của flags

| Flag | Tác dụng | Điều không nên suy |
|---|---|---|
| `--memory 256m` | Memory cgroup budget theo Docker semantics | App không bao giờ OOM |
| `--cpus 0.5` | CPU quota tương đương 0,5 CPU | Container sẽ bị kill nếu dùng nhiều CPU |
| `--pids-limit 64` | Hạn số PIDs/tasks trong cgroup | Không cần xử lý zombie leak |
| `--read-only` | Read-only root filesystem | Không có writable tmpfs/volumes |
| `--tmpfs /tmp...` | Writable tmpfs cho file tạm | Tự miễn memory accounting/khỏi leak |
| `--cap-drop ALL` | Bỏ Linux capabilities khỏi container | Không còn rủi ro kernel/runtime |
| `--security-opt no-new-privileges` | Không cho process/children tăng quyền qua exec phù hợp | Thay cho seccomp/LSM mọi nơi |
| `--network none` | Không có network ngoài namespace | Không cần app-level security |

Các flags và giới hạn phụ thuộc host cgroup support, Docker Engine version và platform. Tránh dùng `--privileged` để làm một lab probe đơn giản chạy được.

### 20.3. Quan sát thay vì cố gây OOM

~~~bash
docker stats --no-stream runtime-health-lab
docker inspect runtime-health-lab \
  --format 'State={{.State.Status}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'
~~~

`docker stats` là snapshot, không đủ một mình tìm peak memory. Bài **không yêu cầu cố ý gây OOM**, fork bomb, tiêu thụ disk hoặc bão CPU trên host dùng chung.

## 21. Lab A — Xây một ứng dụng health endpoint có vòng đời rõ ràng

### 21.1. Mục tiêu và điều kiện

Người học tạo HTTP server Python **chỉ cho lab**, trả ba endpoints `/startupz`, `/readyz` và `/livez`. Ứng dụng xử lý SIGTERM để dừng có kiểm soát. Lab:

- Không truy cập Internet từ ứng dụng.
- Không dùng secrets, tài khoản hoặc dữ liệu khách hàng.
- Không cần container `--privileged` hoặc mount Docker socket.
- Chỉ dùng loopback trên Docker `--network none`; không publish port lên mạng ngoài.
- Dùng base image Python được tổ chức chấp thuận, trên host Docker/BuildKit có quyền hợp lệ.
- Không tạo CPU stress/oom hoặc fork bomb.

Nếu máy không có Docker, bạn vẫn có thể phân tích mã và Dockerfile; không báo rằng đã thực thi thành công nếu chưa chạy.

### 21.2. Tạo thư mục lab

~~~bash
umask 077
RUNTIME_LAB="$(mktemp -d)"
chmod 700 "$RUNTIME_LAB"
printf 'RUNTIME_LAB=%s\n' "$RUNTIME_LAB"
~~~

Giữ biến này trong **cùng shell** suốt các lab. Không chạy cleanup nếu biến rỗng, bị thay hoặc thư mục có dữ liệu ngoài phạm vi lab.

### 21.3. Ứng dụng Python standard library

~~~bash
cat > "$RUNTIME_LAB/app.py" <<'PY'
import os
import signal
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

STARTED_AT = time.monotonic()
STOPPING = False
BIND = os.environ.get("APP_BIND", "127.0.0.1")
PORT = 8000


def handle_stop(signum, frame):
    global STOPPING
    STOPPING = True
    # Không log environment hoặc credentials.
    print(f"SHUTDOWN_SIGNAL={signum}", flush=True)


class ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Các cờ chỉ phục vụ fake failure injection trong lab.
        # Không tạo các endpoint này cho production mà không auth/policy.
        startup_done = time.monotonic() - STARTED_AT >= 3
        if self.path == "/startupz":
            good = startup_done
        elif self.path == "/livez":
            good = not os.path.exists("/tmp/lab-unhealthy")
        elif self.path == "/readyz":
            good = (
                startup_done
                and not STOPPING
                and not os.path.exists("/tmp/lab-notready")
            )
        else:
            self.send_error(404)
            return

        body = b"ok\n" if good else b"not-ready\n"
        self.send_response(200 if good else 503)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Tránh ghi request URL/query token vào logs healthcheck.
        pass


signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

httpd = HTTPServer((BIND, PORT), ProbeHandler)
httpd.timeout = 0.25
print(f"STARTED_ON={BIND}:{PORT}", flush=True)

try:
    # Không gọi httpd.shutdown() từ signal handler trong cùng thread:
    # điều đó có thể deadlock với serve_forever().
    while not STOPPING:
        httpd.handle_request()
finally:
    httpd.server_close()
    print("SHUTDOWN_COMPLETE", flush=True)
PY
~~~

**Giải thích:** `/startupz` chỉ success sau khoảng 3 giây; `/livez` có thể bị đánh dấu lỗi bằng file marker `/tmp/lab-unhealthy`; `/readyz` có thể tạm Not Ready bằng file `/tmp/lab-notready`. Đó là **cơ chế inject trạng thái giả** để học probes, không phải mẫu heartbeat production. Vì ứng dụng chạy một HTTPServer đơn luồng, không dùng nó làm benchmark throughput.

### 21.4. Dockerfile

~~~bash
cat > "$RUNTIME_LAB/Dockerfile" <<'DOCKERFILE'
FROM python:3.13-slim
WORKDIR /app
COPY --chmod=0444 app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1
ENV APP_BIND=127.0.0.1
USER 10001:10001

HEALTHCHECK --interval=5s --timeout=3s \
  --start-period=5s --retries=2 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/livez',timeout=2).read()"]

STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/app.py"]
DOCKERFILE

cat > "$RUNTIME_LAB/.dockerignore" <<'IGNORE'
.git
.env
**/.env
*.key
*.pem
*.log
*.json
IGNORE
~~~

`COPY --chmod` đòi BuildKit/Dockerfile frontend có hỗ trợ; nếu không, có thể copy file bằng cách phù hợp trên BuildKit được quản lý. Không sử dụng `chmod 777` cho toàn image để vượt permission errors.

### 21.5. Build

~~~bash
docker build \
  --progress=plain \
  -t local/runtime-health:lab \
  "$RUNTIME_LAB"

docker image inspect local/runtime-health:lab \
  --format 'ImageID={{.Id}} User={{json .Config.User}}'
~~~

Tag/local image ID là **object nội bộ Docker**, không tự là OCI registry manifest digest. Base tag `python:3.13-slim` ở đây chỉ để học; production cần pin approved base digest và scan image theo vulnerability DB hiện hành.

### 21.6. Tiêu chí đạt

Mã có ba endpoints tách biệt, chạy non-root, không in secrets, xử lý SIGTERM và có HEALTHCHECK dùng **loopback**. Người học giải thích được tại sao Docker image HEALTHCHECK chỉ test `/livez` chứ không tự áp dụng Kubernetes readiness.

## 22. Lab B — Docker HEALTHCHECK: healthy → unhealthy nhưng không tự restart

### 22.1. Chạy image lab an toàn

~~~bash
docker run --detach \
  --name runtime-health-lab \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 256m \
  --cpus 0.5 \
  local/runtime-health:lab
~~~

Nếu container name đã tồn tại và không thuộc bài lab, **không xóa/ghi đè**. Dùng môi trường cô lập và chọn một tên khác theo hướng dẫn người quản lý lab.

### 22.2. Quan sát trạng thái ban đầu

~~~bash
docker ps --filter name=runtime-health-lab
docker inspect --format '{{json .State.Health}}' \
  runtime-health-lab
docker logs runtime-health-lab
~~~

Ngay khi start, status có thể là `starting`, sau vài lần check thành `healthy`. Không cam kết đúng số giây vì Docker scheduler/host load có thể thay đổi.

### 22.3. Inject lỗi healthcheck không phá process

~~~bash
# Chỉ file marker của container lab non-root.
docker exec runtime-health-lab \
  sh -c 'touch /tmp/lab-unhealthy'

# Quan sát sau ít nhất vài lần interval:
docker inspect --format '{{.State.Status}} {{json .State.Health}}' \
  runtime-health-lab
docker ps --filter name=runtime-health-lab
~~~

Ứng dụng vẫn chạy HTTP server nhưng `/livez` trả 503, dẫn tới healthcheck failures và cuối cùng `unhealthy` nếu đạt ngưỡng. **Docker Engine không tự restart chỉ vì unhealthy** trong ví dụ không có external health controller. Quan sát thêm `.RestartCount`:

~~~bash
docker inspect --format 'RestartCount={{.RestartCount}}' \
  runtime-health-lab
~~~

Không thay thành `docker run --restart always` rồi suy restart vì unhealthy; restart policy xử lý exit behavior riêng.

### 22.4. Khôi phục health

~~~bash
docker exec runtime-health-lab \
  sh -c 'rm -f /tmp/lab-unhealthy'

docker inspect --format '{{json .State.Health}}' \
  runtime-health-lab
~~~

Sau một lần probe thành công, trạng thái có thể quay lại `healthy`. Nếu kết quả vẫn unhealthy, kiểm tra output healthcheck, application logs và việc file marker thật sự đã được gỡ.

### 22.5. Câu hỏi

1. Process sống và health unhealthy có thể cùng đúng không?
2. Vì sao health status không bằng Docker restart policy?
3. Nếu healthcheck thực hiện database query nặng mỗi 5 giây, hệ quả gì?
4. Nếu image là distroless không có `sh`/`curl`, nên thiết kế healthcheck thế nào?
5. `--network none` có làm HTTP loopback trong container ngừng hoạt động không?

## 23. Lab C — PID 1, SIGTERM và graceful shutdown

### 23.1. Mục tiêu

Xác minh Docker stop gửi termination signal và app phản hồi **trong thời gian giới hạn**. Không dùng SIGKILL hoặc `docker kill` trong lab mặc định, không dừng container người khác.

### 23.2. Quan sát tiến trình

~~~bash
# Khi runtime-health-lab còn running:
docker top runtime-health-lab
docker inspect --format '{{json .Config.Cmd}}' \
  runtime-health-lab
~~~

Dockerfile dùng exec form `CMD ["python", "-u", "/app/app.py"]`. Vì vậy Python process chính có cơ hội nhận signal trực tiếp; nếu shell wrapper không dùng `exec` thì behavior có thể khác.

### 23.3. Dừng có grace period

~~~bash
docker stop --time 10 runtime-health-lab
docker logs runtime-health-lab
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' \
  runtime-health-lab
~~~

**Kết quả kỳ vọng:** logs có `SHUTDOWN_SIGNAL=15` và `SHUTDOWN_COMPLETE`; tiến trình thoát trước deadline. Kết quả trên từng hệ có thể khác nếu Docker daemon/cgroup đang lỗi hoặc host quá tải; không tự bịa PASS nếu không có log.

### 23.4. Kiểm tra code thật sự graceful hay không

Code lab dùng:

~~~python
def handle_stop(signum, frame):
    global STOPPING
    STOPPING = True
~~~

Main loop với HTTPServer timeout nhỏ tự thoát, đóng socket. Nó **không xử lý business transactions**, nên không thể đại diện cho database commit, queue ACK hay WebSocket draining thực tế. Trong production cần test SIGTERM khi có in-flight traffic và bảo đảm ứng dụng dừng nhận việc mới.

### 23.5. Bài tập đổi một giả định

Giả sử app có một job cần 45 giây để hoàn tất nhưng termination grace chỉ 10 giây. Bạn chọn:

- Giới hạn thời gian hoàn tất job.
- Chuyển job sang durable queue và cho phép retry/idempotency.
- Đặt grace period hợp lý dựa trên SLO và rollout strategy.
- Không dùng SIGKILL như cơ chế đóng giao dịch.

Không tăng grace thành vô hạn hoặc chuyển toàn bộ responsibility cho kubelet.

## 24. Lab D — Readiness fail nhưng liveness vẫn pass

### 24.1. Mục tiêu

Thực hành tách ý nghĩa readiness/liveness với **ứng dụng lab vẫn sống**. Chỉ tác động file marker trong container lab.

### 24.2. Khởi động lại sau Lab C

~~~bash
docker start runtime-health-lab
~~~

Nếu bạn đã xóa container hoặc không có quyền, sử dụng lại lệnh `docker run` của Lab B trên máy riêng được phép. Không khởi động lại container production chỉ vì tên giống.

### 24.3. Đọc HTTP status từ trong namespace của container

Python `urllib.request.urlopen` có thể raise `HTTPError` nếu server trả 503. Dùng `http.client` để in **mã HTTP 200/503** một cách rõ ràng mà không biến việc nhận 503 thành traceback không cần thiết:

~~~bash
docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/readyz');print('ready=',c.getresponse().status);c.close()"

docker exec runtime-health-lab \
  sh -c 'touch /tmp/lab-notready'

docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/readyz');print('ready=',c.getresponse().status);c.close()"

docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/livez');print('live=',c.getresponse().status);c.close()"
~~~

**Kỳ vọng:** `/readyz` chuyển 200 → 503, trong khi `/livez` vẫn 200 và Docker health status dùng /livez vẫn healthy. Đó là **mô phỏng readiness**, không chứng minh Kubernetes sẽ đọc kết quả: Kubernetes PodSpec phải có `readinessProbe` riêng và ứng dụng phải bind interface phù hợp.

### 24.4. Khôi phục và xác minh

~~~bash
docker exec runtime-health-lab \
  sh -c 'rm -f /tmp/lab-notready'

docker exec runtime-health-lab python -c \
  "import http.client;c=http.client.HTTPConnection('127.0.0.1',8000,timeout=2);c.request('GET','/readyz');print('ready=',c.getresponse().status);c.close()"
~~~

Nếu chạy ngay khi startup chưa qua 3 giây, readiness cũng có thể 503; cần hiểu kết quả theo startup contract thay vì coi đây là lỗi lab.

### 24.5. Kết luận

**Readiness** là quyết định nhận traffic, **liveness** là quyết định restart. Một process có thể hợp lý khi Not Ready nhưng vẫn cần sống để tự phục hồi. Không cố thiết kế một health endpoint “chung cho mọi trường hợp” nếu nó làm liveness reset một service có thể tự recover.

## 25. Lab E — Chẩn đoán Kubernetes probe và lifecycle bằng quyền đọc

### 25.1. Mục tiêu

Quan sát Pod thật **nếu được cấp quyền hợp lệ**, hoặc phân tích output giả nếu không có cluster lab. Không tạo Pod có `privileged`, không gây CPU/memory stress và không xóa Pod để xem restart.

### 25.2. Xác minh trạng thái và cấu hình

~~~bash
# Chỉ namespace và workload đã được quản trị viên cấp quyền đọc.
kubectl -n training get deployment api-runtime-example -o yaml
kubectl -n training get pods -l app=api-runtime-example -o wide
kubectl -n training describe pod POD_NAME
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`POD_NAME` phải được thay bằng Pod lab thật. Nếu resource chưa tồn tại, không tự tạo trong production để “có dữ liệu nộp”.

### 25.3. Đọc status theo container

~~~bash
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" started="}{.started}{" restarts="}{.restartCount}{" lastReason="}{.lastState.terminated.reason}{" lastExit="}{.lastState.terminated.exitCode}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" ready="}{.ready}{" lastReason="}{.lastState.terminated.reason}{"\n"}{end}'
~~~

Không suy `ready=false` tự có nghĩa liveness fail. Cần đọc `status.conditions`, probe configuration, events, container state và deployment readiness criteria.

### 25.4. Xem logs hiện tại/trước restart

~~~bash
kubectl -n training logs POD_NAME -c api --tail=100
kubectl -n training logs POD_NAME -c api --previous --tail=100
~~~

`--previous` có thể không có dữ liệu nếu container chưa restart hoặc logs đã bị rotate/garbage collected. Không xem lỗi “previous terminated container not found” là app thất bại.

### 25.5. Đọc metrics nếu có Metrics Server

~~~bash
kubectl -n training top pod POD_NAME --containers
~~~

`kubectl top` có thể fail vì thiếu Metrics Server hoặc RBAC; không thay đổi cluster configuration chỉ để lab pass. Snapshot CPU/memory phải được kết hợp với historical metrics nếu cần kết luận throttling hoặc peak OOM.

### 25.6. Kiểm tra kubelet events và EndpointSlices

~~~bash
kubectl -n training get endpointslices \
  -l kubernetes.io/service-name=api-runtime-example -o yaml
~~~

Trong EndpointSlices, conditions như `ready`, `serving` và `terminating` giúp xem trạng thái routing với những ngữ nghĩa khác nhau; hành vi cụ thể tùy Kubernetes version và data plane. Một Service thật phải tồn tại, label phải khớp; ví dụ này có thể trả empty nếu chưa triển khai Service.

### 25.7. Phiếu phân tích

| Câu hỏi | Bằng chứng cần ghi |
|---|---|
| Pod chưa Ready vì startup hay readiness? | Probe events, `started`/`ready`, time since started |
| Container bị restart vì liveness hay crash? | Events, previous logs, lastState/exit code |
| Có OOM không? | `OOMKilled`, memory usage/cgroup metrics, event timestamp |
| Có node pressure không? | Node conditions, `Evicted` reason, storage/memory metrics |
| Traffic còn tới terminating Pod không? | EndpointSlices, LB logs, application drain logs |
| Pod chạy đúng image được duyệt không? | ImageID, digest/platform mapping và release evidence |

**Đạt lab** khi phân biệt được signal của mỗi lớp và ghi rõ dữ liệu thiếu, không đoán root cause từ một dòng `CrashLoopBackOff`.

## 26. Lab F — Phân loại OOM, CPU throttle và eviction bằng fixture an toàn

### 26.1. Mục tiêu

Làm việc với dữ liệu giả bằng Python standard library, **không cần Docker/Kubernetes hoặc gây thiếu tài nguyên thật**. Phân biệt trạng thái chắc chắn với tín hiệu cần điều tra.

### 26.2. Mẫu dữ liệu

~~~python
# LAB DATA: không phải phản hồi được lấy từ cluster thật.
cases = [
    {
        "name": "worker-memory",
        "pod_reason": "",
        "terminated_reason": "OOMKilled",
        "exit_code": 137,
        "liveness_failed": False,
        "cpu_throttled": False,
    },
    {
        "name": "storage-pressure",
        "pod_reason": "Evicted",
        "terminated_reason": "",
        "exit_code": None,
        "liveness_failed": False,
        "cpu_throttled": False,
    },
    {
        "name": "cpu-saturated",
        "pod_reason": "",
        "terminated_reason": "",
        "exit_code": None,
        "liveness_failed": False,
        "cpu_throttled": True,
    },
    {
        "name": "liveness-loop",
        "pod_reason": "",
        "terminated_reason": "Error",
        "exit_code": 137,
        "liveness_failed": True,
        "cpu_throttled": True,
    },
    {
        "name": "unknown-sigkill",
        "pod_reason": "",
        "terminated_reason": "",
        "exit_code": 137,
        "liveness_failed": False,
        "cpu_throttled": False,
    },
]


def classify(case):
    if case["pod_reason"] == "Evicted":
        return "POD_EVICTED_INSPECT_NODE_EVENTS"
    if case["terminated_reason"] == "OOMKilled":
        return "CONTAINER_OOM_REVIEW_MEMORY"
    if case["liveness_failed"]:
        return "LIVENESS_FAILURE_REVIEW_PROBE_AND_RESOURCES"
    if case["cpu_throttled"]:
        return "CPU_THROTTLING_INVESTIGATE_LATENCY"
    if case["exit_code"] == 137:
        return "SIGKILL_POSSIBLE_CAUSE_UNKNOWN"
    return "INSUFFICIENT_EVIDENCE"


outcomes = {case["name"]: classify(case) for case in cases}
print(outcomes)
assert outcomes["worker-memory"] == "CONTAINER_OOM_REVIEW_MEMORY"
assert outcomes["storage-pressure"] == "POD_EVICTED_INSPECT_NODE_EVENTS"
assert outcomes["cpu-saturated"] == "CPU_THROTTLING_INVESTIGATE_LATENCY"
assert outcomes["liveness-loop"] == "LIVENESS_FAILURE_REVIEW_PROBE_AND_RESOURCES"
assert outcomes["unknown-sigkill"] == "SIGKILL_POSSIBLE_CAUSE_UNKNOWN"
~~~

### 26.3. Câu hỏi

1. Vì sao `exit_code=137` chưa đủ khẳng định OOM?
2. Node DiskPressure tạo `Evicted` có nhất thiết do `memory.limit` không?
3. CPU throttling có bắt buộc làm process exit không?
4. Liveness fail và throttling cùng xuất hiện: cần timeline nào để đánh giá nhân quả?
5. Nếu container chết trước khi kịp ghi log, cần dữ liệu từ đâu?

### 26.4. Giới hạn của mô hình

Script chỉ **phân loại những fixture giản lược**; hệ thống production cần kết hợp:

- Kubernetes Pod/container status và events.
- Node conditions và kubelet/runtime events.
- Cgroup v1/v2 counters, CPU throttling, memory events.
- Logs với timestamps được đồng bộ.
- Application latency, queue length, retries, cold start.
- Image/deployment changes và kiểm soát vận hành.

Đừng tạo một script production quyết định restart/evict chỉ từ một enum như trên.

## 27. Lab G — Kiểm thử policy health/probes/resources bằng dữ liệu mô phỏng

### 27.1. Mục tiêu

Viết kiểm tra đơn giản cho **fixture Pod configuration**, giúp nhận ra vì sao liveness và readiness phải khác nhau, giới hạn hợp lý và đặc quyền cần bị chặn. Đây **không phải Kubernetes admission webhook hay policy engine thật**.

### 27.2. Fixture và policy

~~~python
# PSEUDO-ADMISSION LAB: boolean đều do fixture khai,
# không phải kết quả được Kubernetes/OPA xác minh.
records = [
    {
        "name": "unsafe-privileged",
        "has_startup": True,
        "has_readiness": True,
        "has_liveness": True,
        "privileged": True,
        "allow_priv_escalation": True,
        "run_as_non_root": False,
        "cpu_request_m": 100,
        "cpu_limit_m": 500,
        "mem_request_mib": 64,
        "mem_limit_mib": 256,
        "grace_seconds": 30,
    },
    {
        "name": "no-resource-budgets",
        "has_startup": True,
        "has_readiness": True,
        "has_liveness": True,
        "privileged": False,
        "allow_priv_escalation": False,
        "run_as_non_root": True,
        "cpu_request_m": 0,
        "cpu_limit_m": 0,
        "mem_request_mib": 0,
        "mem_limit_mib": 0,
        "grace_seconds": 30,
    },
    {
        "name": "health-and-security-baseline",
        "has_startup": True,
        "has_readiness": True,
        "has_liveness": True,
        "privileged": False,
        "allow_priv_escalation": False,
        "run_as_non_root": True,
        "cpu_request_m": 100,
        "cpu_limit_m": 500,
        "mem_request_mib": 64,
        "mem_limit_mib": 256,
        "grace_seconds": 40,
    },
]


def lab_policy_pass(pod):
    if not all(
        [pod["has_startup"], pod["has_readiness"], pod["has_liveness"]]
    ):
        return False
    if pod["privileged"] or pod["allow_priv_escalation"]:
        return False
    if not pod["run_as_non_root"]:
        return False
    if not (0 < pod["cpu_request_m"] <= pod["cpu_limit_m"]):
        return False
    if not (0 < pod["mem_request_mib"] <= pod["mem_limit_mib"]):
        return False
    if not (5 <= pod["grace_seconds"] <= 120):
        return False
    return True


results = {pod["name"]: lab_policy_pass(pod) for pod in records}
print(results)
assert results == {
    "unsafe-privileged": False,
    "no-resource-budgets": False,
    "health-and-security-baseline": True,
}
~~~

### 27.3. Không áp policy lab mù quáng

Các ngưỡng 5–120 giây và yêu cầu cả ba probes chỉ là **một baseline giả định**. Không phải mọi container đều là long-running HTTP service:

- Kubernetes Jobs/batch workers có thể không cần readiness/liveness HTTP.
- Sidecar, init containers và probe types có lifecycle khác.
- Một app cần 15 phút graceful drain có thể cần một workflow đặc biệt, không nên bị policy 120 giây cứng nhắc chặn mà không risk review.
- Liveness có thể không phù hợp khi ứng dụng đã có cơ chế supervised recovery khác.
- Memory/CPU sizing phải theo measurements và QoS needs.

Một policy production cần phân loại workload types, cho phép ngoại lệ có owner/expiry và kiểm tra **effective PodSpec**, không nhận labels tự khai `healthcheck_passed=true` như bằng chứng.

### 27.4. Bài tập mở rộng

Thêm fixture:

1. App có liveness nhưng readiness không có, có lý do chính đáng hay không?
2. App có `terminationGracePeriodSeconds=1` nhưng 30s in-flight requests.
3. Pod với 2 containers, một container thiếu resource limits.
4. Job chạy một lần và exit 0 hợp lệ, không có liveness.
5. Pod có limits lớn hơn node capacity hoặc requests không thể schedule.

Hãy giải thích policy theo **workload type**, không chỉ đếm các fields.

## 28. Lab H — Tabletop: CPU throttling → probe failure → restart storm

### 28.1. Kịch bản giả

Một API có bốn replicas. Sau khi tăng traffic, metrics ghi:

~~~text
14:00:00 Traffic tăng 2×
14:00:20 CPU throttling tăng mạnh ở tất cả replicas
14:00:30 HTTP request latency p99 tăng
14:00:40 liveness /livez timeout liên tiếp
14:00:50 Kubelet restart 2 containers
14:01:10 Cold startup cache load → CPU/memory spike
14:01:20 Readiness của replicas còn lại cũng fail
14:02:00 Service còn rất ít ready endpoints
~~~

**Đây là timeline giả, không phải số đo môi trường thật.**

### 28.2. Nhiệm vụ của từng vai

| Vai | Câu hỏi trọng tâm |
|---|---|
| App owner | `/livez` có thực sự đo deadlock hay chỉ delay do CPU pressure? |
| SRE | CPU request/limit so với observed demand và node capacity thế nào? |
| Platform | Pod probes, rollout/cold-start behavior và node conditions có gì bất thường? |
| Security | Việc bỏ limits/probes có mở DoS hoặc làm mất runtime visibility không? |
| Incident lead | Có nên giới hạn traffic, scale theo capacity hay rollback không? |
| Release owner | Cần test nào trước khi deploy lại config mới? |

### 28.3. Các phương án cần đánh giá

- **Tăng `failureThreshold` liveness:** có thể giảm restart do transient timeouts, nhưng phải bảo đảm vẫn phát hiện deadlock thật.
- **Giảm chi phí health endpoint:** thường là bước đáng ưu tiên nếu hiện check quá nặng.
- **Tăng CPU limit/request:** có thể giảm throttling, nhưng cần node capacity/quota/chi phí và đo performance.
- **Thêm replicas/HPA:** giúp phân tải trong điều kiện đủ nodes; không khắc phục mọi root cause.
- **Dùng `startupProbe`:** giảm restart trong cold startup, nhưng không tự sửa CPU starvation sau startup.
- **Chỉnh readiness:** có thể rút replicas thực sự không phục vụ traffic, nhưng tránh cascade toàn bộ Service.
- **Bỏ liveness hoàn toàn:** có thể chấp nhận với một số workload có supervision khác, nhưng không phải phản xạ sửa tạm vô điều kiện.

### 28.4. Phân biệt hotfix và remediation

Một thao tác incident có thể tạm thời tăng replica và giảm traffic để phục hồi availability. Kết thúc sự cố cần:

1. Phân tích CPU throttling, memory và probe timing.
2. Review health contracts với App team.
3. Test dưới tải bằng workload lab/được cấp quyền, không trên production.
4. Thay đổi resources/probes/auto-scaling/rollout theo PR.
5. Deploy canary, so sánh restart rate, readiness flapping, p99 latency.
6. Theo dõi một chu kỳ traffic đại diện và ghi evidence.

### 28.5. Câu hỏi an ninh

Một liveness probe dễ bị kích hoạt fail bởi input bên ngoài có thể giúp attacker gây **restart-based DoS**. Nếu ứng dụng nhận request có thể làm cạn CPU/memory, resource limits giảm blast radius nhưng vẫn có thể làm một Pod bị giết. Cần rate limiting, input constraints, auth, network isolation và runtime monitoring bên cạnh probes.

## 29. An toàn runtime: probes/limits không thay các lớp bảo vệ

### 29.1. Quyền Linux và cgroup

Resource controls giảm khả năng một workload tiêu thụ quá mức trên node, nhưng **không tự chặn privilege escalation**. Một container `privileged=true` có thể có khả năng vượt nhiều ranh giới mà non-root/capabilities/seccomp/LSM giúp hạn chế. Vì vậy:

- Dùng non-root với UID/GID rõ ràng.
- `allowPrivilegeEscalation=false` nếu workload tương thích.
- Drop capabilities không cần; tránh `CAP_SYS_ADMIN`/host namespaces.
- Seccomp `RuntimeDefault` và AppArmor/SELinux theo platform.
- Không mount host Docker socket hoặc hostPath nhạy cảm.
- Bảo vệ ServiceAccount/RBAC và secrets.

### 29.2. Các probes cũng thuộc attack surface

Một endpoint `/healthz?verbose=1` có thể trả database URLs hoặc tokens. Một exec probe có shell command lấy giá trị environment tùy ý có thể biến thành command injection. Một probe kết nối ra public service mà bỏ TLS verify có thể trở thành đường lộ credentials.

An toàn hơn:

- Endpoint trả mã 200/503 và body ngắn không nhạy cảm.
- Không in raw exception/stack trace trong response.
- Không chứa bearer tokens ở URLs hoặc command args.
- Không dùng shell interpolation trên input không tin cậy.
- Giới hạn timeout, concurrency và load của mỗi probe.
- Chặn truy cập health endpoint qua public Ingress nếu không cần.

### 29.3. Readiness và thỏa hiệp availability/security

Khi phát hiện nghi compromise, có thể đặt Pod Not Ready và cô lập traffic, nhưng **Not Ready không khóa trực tiếp mọi kết nối**. NetworkPolicies, service mesh, quarantine labels, node isolation hoặc incident runbook cần thực thi theo quyền phù hợp. Cần bảo toàn evidence khi có thể và không tự động kill hết workloads chỉ vì một alert thiếu căn cứ.

### 29.4. Resource limits không phải kiểm soát rate limiting

CPU/memory/pids limits áp ở host/container layer. Chúng không biết request nào đến từ attacker hay user hợp lệ, và không thay:

- API authentication và authorization.
- Rate limiting/quotas theo client.
- Connection/request timeouts.
- Payload size/decompression limits.
- Queue backpressure và bounded concurrency.
- Autoscaling/capacity planning.

Giới hạn quá thấp có thể **tạo DoS từ chính hệ thống**. Đặt limit là quyết định thực nghiệm theo threat model và production telemetry.

## 30. CI/CD và admission policy cho health, lifecycle và tài nguyên

### 30.1. Pipeline kiểm tra trước khi deploy

~~~mermaid
flowchart TD
  SRC["Reviewed application + Dockerfile"] --> BLD["Build image from pinned trusted inputs"]
  BLD --> DIG["Capture image digest and platform"]
  DIG --> SCAN["SBOM, CVE, secrets and image config checks"]
  DIG --> TEST["Health/startup/SIGTERM tests in isolated lab"]
  TEST --> LOAD["Resource sizing + load/recovery tests"]
  SCAN --> G{"Required gates pass?"}
  LOAD --> G
  G -->|"Không"| FIX["Fix config/code, rebuild and re-test"]
  FIX --> BLD
  G -->|"Có"| SIGN["Authorized signature/provenance verification"]
  SIGN --> DEP["Promote exact digest + admission policies"]
  DEP --> CAN["Canary rollout, readiness and graceful drain"]
  CAN --> MON["Metrics, limits, restarts and Pod imageIDs"]
~~~

### 30.2. Những kiểm thử CI nên tách

| Nhóm kiểm thử | Câu hỏi | Không dùng để thay |
|---|---|---|
| Dockerfile lint | Có exec form, non-root, healthcheck hữu ích? | Runtime behavior test |
| Unit health contract | /startupz, /readyz, /livez đúng ngữ nghĩa? | End-to-end recovery |
| Graceful SIGTERM test | Dừng trong budget, không mất in-flight state? | Resilience khi bị SIGKILL/OOM |
| Resource/load test | CPU/memory/fd/pids peaks có trong budget? | Production capacity monitoring |
| Security config | Seccomp, capabilities, hostPath, readOnlyRootfs? | SBOM/CVE/secrets scan |
| Deploy canary | Readiness, restart, latency và error rate? | Security controls lâu dài |
| Runtime imageID check | Digest đã được approve thực sự đang chạy? | Application functional testing |

### 30.3. Policy giả theo workload type

~~~yaml
# CHỈ LÀ MÔ HÌNH YÊU CẦU; không phải schema CI/K8s có thể apply.
runtime_configuration_policy:
  workload_types:
    long_running_api:
      require_readiness_probe: true
      require_liveness_or_documented_supervision: true
      require_startup_budget_for_slow_boot: true
      require_graceful_sigterm_test: true
    queue_worker:
      require_bounded_concurrency: true
      require_shutdown_ack_recovery_test: true
      probe_strategy: workload_specific
    batch_job:
      require_job_deadline_or_timeout_policy: true
      require_idempotent_retry_strategy: true
      probe_strategy: workload_specific
  resources:
    require_requests: true
    require_appropriate_limits: true
    verify_memory_and_cpu_under_load: true
    record_pid_and_ephemeral_storage_risks: true
  security:
    require_non_root_when_supported: true
    prohibit_unapproved_privileged: true
    require_least_capabilities: true
    forbid_secret_data_in_health_response: true
  release:
    deploy_approved_digest: true
    require_canary_health_observation: true
    monitor_restart_and_oom_events: true
    record_effective_pod_configuration: true
~~~

Các điều kiện cần chuyển thành policy/lint/test trong công cụ đang dùng, ví dụ CI integration với policy engine, Pod Security Admission và custom admission checks. Một file YAML có tên “policy” **không tự chặn bất kỳ deployment nào**.

### 30.4. Phân loại ứng dụng trước khi bắt buộc probes

Không có chính sách “mọi container đều phải có HTTP liveness probe” phù hợp với tất cả trường hợp:

- Một Job chạy 30 phút và kết thúc thành công không giống HTTP server 24/7.
- Một init container phải hoàn thành rồi exit 0, không cần chờ traffic.
- Một sidecar có signal/termination semantics riêng.
- Một TCP proxy có thể cần readiness theo downstream route.
- Một gRPC service có thể dùng gRPC health check với giới hạn triển khai riêng.

Gate nên xem **loại workload, SLA, security profile và khả năng phục hồi**, không chỉ có đủ ba field probe hay không.

### 30.5. Admission policy có giới hạn thời điểm

Kubernetes admission chủ yếu kiểm soát request tạo/sửa đối tượng, không phải bộ máy tự quét lại mọi Pod đang chạy khi vulnerability DB, kubelet config hoặc node pressure đổi. Cần **runtime reconciliation** và giám sát cho drift. Không suy “YAML source tuân thủ” nghĩa live Pod không bị patch/mutate bởi webhook hoặc defaults.

## 31. Observability: health phải liên kết với resource và lifecycle

### 31.1. Mọi signal cần timestamp và đối tượng

Một incident record tốt có:

~~~text
Cluster / namespace / workload / Pod UID:
Container name and imageID:
Node and cgroup/runtime version:
Event timestamp + timezone:
Probe type, failure reason and count:
Container restart count, lastState, exit code:
CPU requested / limited / throttling metrics:
Memory request / limit / peak / OOM events:
Node MemoryPressure / DiskPressure / PIDPressure:
Ephemeral-storage and PIDs usage:
Application p95/p99 latency and error rate:
In-flight work / queue depth / dependency health:
Recent code, config, secret, image or node rollout:
~~~

Không chỉ lưu Pod name: Pod có thể bị thay bằng UID mới. Container restarts làm counters reset; cần ghi identity của container instance và thời điểm tương ứng.

### 31.2. Dashboard hữu ích

| Chỉ số | Khi nào có ý nghĩa | Giới hạn |
|---|---|---|
| Ready replicas / desired replicas | Sức phục vụ Service | Có thể vẫn fail business requests |
| Readiness/liveness/startup probe failures | Probe/contract instability | Phải hiểu probe nào và interval |
| Container restarts / interval | Crash/restart loop | Không xác định root cause |
| CPU throttled time/rate | CPU quota cản process runnable | Metrics cần cgroup/source semantics |
| CPU utilization vs request/limit | Scheduling/capacity | HPA có độ trễ và filter |
| Memory working set/RSS/peak | Memory pressure | Snapshot có thể bỏ lỡ peak |
| cgroup OOM event count | Memory limit-related incidents | Tùy cgroup/cAdvisor exporter |
| Pod evictions by reason | Node pressure và stability | Không đồng nghĩa OOM của container |
| Container PIDs/fds | Leak hoặc concurrency spikes | Không thay profiling root cause |
| Ephemeral usage/disk pressure | Disk/cache/log growth | File layout/metrics phụ thuộc node |
| Startup latency p95/p99 | Tuning startup budget | Trải nghiệm cold start khác warm start |
| Graceful shutdown duration | Tuning termination budget | Không bắt được forced SIGKILL trước hook |
| Error rate/latency | User-facing SLO | Cần correlation với probes/resources |

### 31.3. SLO cần đo từ phía người dùng

Một service có 100% healthy probes vẫn có thể trả lỗi 5xx do logic nghiệp vụ. Các SLO nên bao gồm **request success/latency**, không chỉ `Ready Pod count`.

Ví dụ:

~~~text
User-facing availability (example) =
  successful eligible requests
  ----------------------------
  total eligible requests
~~~

Định nghĩa eligible requests, business error semantics và windows theo service owner; không có một ngưỡng SLO chung cho toàn module.

### 31.4. Một số cảnh báo có hành động

- `Ready replicas` giảm dưới mức chịu tải đã tính.
- `RestartCount` tăng nhanh cùng liveness failures.
- `OOMKilled` xuất hiện ở một hoặc nhiều container theo thời gian.
- Node `DiskPressure`/`MemoryPressure` cùng Pod evictions.
- CPU throttling kéo dài kèm latency p99 tăng.
- Graceful shutdown vượt termination budget.
- Startup probe failures tăng sau rollout một image digest mới.
- Health endpoint bị truy cập bất thường hoặc trả thông tin nhạy cảm.

Tránh cấu hình alerts chỉ dựa trên một spike duy nhất; quan sát time windows, severity và noise suppression theo vận hành thực.

### 31.5. Logs và privacy

Health endpoints không nên ghi request/query string chứa secret. Logs Pod khi lỗi có thể chứa environment variables hoặc auth stack traces, nên cần redaction, RBAC và retention policy. Không upload logs từ production lên dịch vụ public hoặc nộp raw kubeconfig/ServiceAccount token trong bài học.

## 32. Runbook xử lý sự cố workload không healthy

### 32.1. Phân loại trước khi thay đổi

~~~mermaid
flowchart TD
  A["Alert: Pod không Ready / restart"] --> B{"Container đã start chưa?"}
  B -->|"Chưa"| C["Image pull, scheduling, secret/config failures"]
  B -->|"Rồi"| D{"Container chết/restart?"}
  D -->|"Có"| E{"Last reason / events?"}
  E -->|"OOMKilled"| M["Memory cgroup / leaks / spikes"]
  E -->|"Liveness/Startup fail"| P["Probe semantics / CPU / init"]
  E -->|"Khác"| X["App logs, exit code, signal / config"]
  D -->|"Không"| R{"Readiness fail?"}
  R -->|"Có"| RD["Dependency/warming/draining/traffic routing"]
  R -->|"Không"| U["User errors → application/network/business telemetry"]
  C --> J["Verify after remediation"]
  M --> J
  P --> J
  X --> J
  RD --> J
  U --> J
~~~

### 32.2. Những câu hỏi đầu tiên

1. Pod `Pending`/`ImagePullBackOff` hay container đã chạy?
2. Probe nào fail? Startup, readiness hay liveness?
3. Application log của lần container trước nói gì?
4. Có `OOMKilled`, `Evicted`, node pressure hoặc exit signal?
5. CPU throttling/memory/ephemeral/PID usage thay đổi ra sao?
6. Có deploy/config/secret/CA/node upgrade gần thời điểm lỗi không?
7. Endpoint health có thật sự đo khả năng xử lý nghiệp vụ không?
8. Có signs of attack/abuse hoặc traffic spike không?

### 32.3. Hành động tạm và hậu kiểm

| Sự cố | Hành động giảm ảnh hưởng có thể xem xét | Kiểm chứng sau đó |
|---|---|---|
| Liveness restart storm | Điều tiết traffic, điều chỉnh probe theo bằng chứng | Restart rate giảm, p99/availability phục hồi |
| Memory OOM | Hạn tải, tăng memory budget hợp lý, profile leak | Không còn OOM, memory peak nằm trong SLO |
| Node DiskPressure | Ngăn log/cache tăng, chuyển workloads, thêm capacity | Node condition phục hồi, ít evictions |
| Readiness dependency cascade | Thêm fallback/circuit breaker, capacity dự phòng | Ready endpoints và business success ổn định |
| Bad SIGTERM handler | Sửa app/process tree, test graceful shutdown | Drain đúng budget, không mất job |
| PIDs/fd leak | Giới hạn concurrency, sửa leak, quan sát pool | pids/fds plateau, không sinh lỗi EMFILE/EAGAIN |
| Image/secret config lỗi | Sửa admission/config/secret permissions | Container start và probe behavior đúng |

Hành động phải qua quyền và runbook. Không tự xóa Pods hàng loạt khi chưa biết nguyên nhân, không bật `privileged` để sửa permission, không vô hiệu seccomp/LSM để khắc phục probe fail.

### 32.4. Khi nghi DoS hoặc compromise

Một traffic spike bất thường có thể khiến CPU throttle và liveness fail. Cần phối hợp Application Security/IR và SRE:

- Bảo toàn logs, request patterns và runtime telemetry.
- Rate-limit/chặn nguồn tấn công theo evidence và chính sách.
- Cô lập workloads bị nghi compromise khi cần, nhưng cân nhắc giao dịch đang chạy.
- Kiểm tra secrets, ServiceAccount và network egress.
- Không công khai image/stack traces hoặc raw tokens.
- Rebuild/deploy image mới nếu root cause là CVE/config/image compromise; verify digest và policy.

### 32.5. Đóng incident bằng bằng chứng

Một incident chỉ nên đóng khi:

- Root cause/hypothesis có evidence đủ chắc.
- Sửa code/config/resource/probes theo PR được review.
- Có tests trước/sau và canary rollout.
- Metrics chứng minh giảm lỗi/restart/oom và đáp ứng SLO.
- Actual Pod imageIDs/config được xác minh.
- Có owner và hành động phòng ngừa, không chỉ “restarted Pod”.

## 33. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “Container Running nghĩa service healthy.” | Process có thể còn sống nhưng không xử lý request. |
| “Docker HEALTHCHECK unhealthy sẽ tự restart.” | Docker Engine không mặc định restart chỉ do health state. |
| “Docker HEALTHCHECK được Kubernetes dùng làm liveness.” | Kubernetes định nghĩa probes qua PodSpec riêng. |
| “Readiness fail sẽ restart container.” | Readiness chủ yếu ảnh hưởng khả năng nhận traffic. |
| “Liveness fail chỉ rút khỏi Service.” | Liveness có thể kích hoạt restart. |
| “StartupProbe và initialDelaySeconds luôn tương đương.” | StartupProbe chủ động kiểm tra startup và trì hoãn liveness/readiness. |
| “Một /health endpoint đủ mọi mục tiêu.” | Readiness, liveness và startup có failure semantics khác. |
| “HTTP 302 nghĩa probe fail.” | Kubernetes HTTP probe có thể coi 200–399 là success. |
| “TCP probe pass nghĩa business API xử lý đúng.” | TCP chỉ xác nhận mở kết nối; có thể false positive. |
| “Probe nên truy vấn DB 10 lần/giây.” | Có thể gây load/cascading failures. |
| “Liveness nên fail mỗi khi external API chậm.” | Restart thường không sửa downstream outage. |
| “Một Pod NotReady không còn traffic nào đến.” | Direct connections và LB propagation có thể tiếp tục một thời gian. |
| “Ứng dụng nhận SIGKILL và chạy cleanup.” | SIGKILL không thể bắt. |
| “Shell form ENTRYPOINT luôn forward SIGTERM.” | Shell PID1 có thể không chuyển signal đúng. |
| “Tăng terminationGracePeriodSeconds bảo đảm graceful.” | App cần handler/drain và forced failures vẫn có thể xảy ra. |
| “preStop có thêm một grace period riêng.” | Hook dùng trong budget termination. |
| “CPU limit vượt thì container bị OOMKilled.” | CPU thường bị throttle; memory OOM là cơ chế khác. |
| “Exit code 137 luôn nghĩa memory OOM.” | Có thể là các nguyên nhân SIGKILL khác. |
| “Evicted nghĩa container vượt memory limit.” | Có thể là node pressure hoặc ephemeral-storage pressure. |
| “Requests là hard cap.” | Requests chủ yếu phục vụ scheduling/QoS, limits là constraints. |
| “Memory working set snapshot thấp tức không có spike.” | Metrics một thời điểm có thể bỏ lỡ peak. |
| “Guaranteed QoS nghĩa Pod không thể chết vì OOM.” | Không có miễn nhiễm tuyệt đối. |
| “emptyDir Memory không tính vào RAM.” | tmpfs sử dụng memory và có thể góp vào OOM. |
| “Read-only rootfs nghĩa app không thể ghi gì.” | Volumes/tmpfs có thể cung cấp writable paths. |
| “PIDs limit thay cho việc reap zombie processes.” | Limit chỉ ngăn tăng vô hạn, không sửa leak. |
| “CrashLoopBackOff là root cause.” | Là trạng thái/backoff; cần logs/events/exit reason. |
| “HPA tự sửa được mọi probe failure.” | HPA có lag và phụ thuộc metrics/capacity. |
| “Health endpoint 200 nghĩa image không có CVE.” | Health và security scans hoàn toàn khác. |
| “Deployment YAML đúng nghĩa live Pod đúng.” | Defaults/mutations/old replicas và imageIDs cần kiểm tra. |
| “Cứ delete Pod để chữa bệnh.” | Có thể che root cause, mất state và tạo downtime. |

## 34. Bài tập tình huống có đáp án

### Tình huống 1 — Process còn sống, Docker báo unhealthy

Container chính vẫn trả request vào một số endpoint, Docker inspect `State.Health.Status=unhealthy`.

**Hướng xử lý:** kiểm tra healthcheck command, logs/output và contract; không mặc định Docker sẽ restart hay tự chữa. Xác định có external orchestrator nào đọc health state không.

### Tình huống 2 — App khởi động chậm bị liveness restart

Service mất 90 giây để warm model, nhưng liveness bắt đầu sau 10 giây và fail liên tiếp.

**Hướng xử lý:** tách startupProbe với budget dựa vào startup p99, kiểm tra lý do warmup; liveness chỉ nên bắt đầu sau khi startup thành công. Không chỉ kéo liveness timeout lên vô hạn.

### Tình huống 3 — Database lỗi và mọi Pod bị restart

Liveness của mọi replica thực hiện SQL query, DB chậm, tất cả replicas restart.

**Hướng xử lý:** chuyển external dependency check sang readiness nếu phù hợp với contract; liveness đo khả năng phục hồi process, thêm graceful degradation và circuit breaker.

### Tình huống 4 — Readiness false nhưng process không restart

App đang drain và trả `/readyz=503`, `/livez=200`.

**Hướng xử lý:** đây có thể là hành vi đúng. Xem EndpointSlices/Service và in-flight connections, không dùng liveness để kill quá sớm.

### Tình huống 5 — CPU bị throttle, liveness timeout

Container có CPU limit thấp, p99 latency tăng và restart count tăng.

**Hướng xử lý:** correlation CPU throttling + probe failures; giảm chi phí health, profile/tune budgets, cân nhắc scale và canary. Không chỉ tăng retries mà bỏ qua saturation.

### Tình huống 6 — OOMKilled, exit 137

Container status có `lastState.terminated.reason=OOMKilled` sau traffic peak.

**Hướng xử lý:** memory profiling và cgroup events, requests/limits, leaks, payload/queue controls, kiểm thử; không giả định SIGTERM handler đã chạy.

### Tình huống 7 — Exit 137 nhưng không có OOMKilled

Container bị force kill sau termination timeout, status chỉ còn exit 137.

**Hướng xử lý:** xem deletion event, SIGTERM logs, grace-period expiry và operator actions. Không dựa vào exit code 137 để khẳng định OOM.

### Tình huống 8 — Pod Evicted, node DiskPressure

Pod log spam ra writable layer, node thiếu local storage, Pod bị evict.

**Hướng xử lý:** xem node conditions/storage usage, bounded log retention, ephemeral limits và capacities; tăng `memory.limit` đơn thuần không sửa disk pressure.

### Tình huống 9 — EmptyDir memory-backed vượt dự kiến

App ghi file lớn vào `emptyDir.medium: Memory`, memory usage tăng nhanh.

**Hướng xử lý:** xác minh tmpfs size/accounting, giới hạn file tạm, chuyển dữ liệu lâu dài sang storage đúng loại; không coi tmpfs là disk độc lập với RAM.

### Tình huống 10 — Fork/exec failures

Worker pool spawn children vô hạn, xuất hiện `Resource temporarily unavailable`.

**Hướng xử lý:** kiểm tra PID limits/cgroup, threads/processes, zombie leak; sửa bounded pool/reaping, không tắt PIDs limits.

### Tình huống 11 — Shell wrapper không forward SIGTERM

Container chạy `sh -c "python app.py"`, Docker stop không cho app dọn connection trước khi kill.

**Hướng xử lý:** dùng exec-form ENTRYPOINT hoặc wrapper `exec`, test SIGTERM, cân nhắc init wrapper khi có subprocesses.

### Tình huống 12 — Shutdown chậm vì preStop sleep

Pod có grace 30 giây, preStop sleep 30 giây, ứng dụng cần 15 giây để drain.

**Hướng xử lý:** không đủ budget. Thiết kế lại preStop/drain, ứng dụng, external LB propagation và grace theo measurements.

### Tình huống 13 — Health endpoint lộ internal info

`/healthz` trả JSON có database URI và thông tin worker secrets.

**Hướng xử lý:** giảm response chỉ còn trạng thái cần thiết, bảo vệ route/telemetry, rotate credentials nếu bị lộ; probes không phải debug API công khai.

### Tình huống 14 — ImagePullBackOff nhưng team sửa liveness

Pod chưa có container đang chạy do registry x509 error.

**Hướng xử lý:** chẩn đoán registry TLS/CA trên node runtime, imagePullSecrets/auth nếu cần; liveness chưa được thực thi vì image chưa pull thành công.

### Tình huống 15 — Job hợp lệ bị restart vô cớ

Job chạy 10 phút rồi exit 0, nhưng template dùng liveness cho một HTTP endpoint không tồn tại.

**Hướng xử lý:** phân loại workload batch; dùng Job deadline/backoff/idempotent processing thay vì ép HTTP liveness không phù hợp.

### Tình huống 16 — OOM sau rollout dù requests/limits không đổi

Image mới nạp nhiều dữ liệu/cache trong startup hơn trước.

**Hướng xử lý:** so release digest/source/heap profile/startup metrics, benchmark trước/sau, cân nhắc memory budget và gradual rollout, không gán lỗi hoàn toàn cho node.

### Tình huống 17 — Ứng dụng “Ready” nhưng khách hàng nhận 500

Probe chỉ kiểm tra listener; business endpoint mắc lỗi logic.

**Hướng xử lý:** mở rộng application error/availability monitoring, integration tests, cân nhắc readiness contract có ý nghĩa nhưng không biến liveness thành end-to-end load test.

### Tình huống 18 — Container chạy được sau khi bật privileged

Ứng dụng gặp permission error khi ghi `/tmp` dưới readOnlyRootFilesystem; người vận hành đề xuất `privileged=true`.

**Hướng xử lý:** xác định writable path và ownership, dùng bounded `emptyDir`/tmpfs theo policy, giữ non-root/drop capabilities; không dùng privileged để chữa lỗi file permissions.

### Tình huống 19 — Các node trả kết quả khác nhau

Pod chạy ở node A ổn, node B OOM/slow, dù cùng image digest.

**Hướng xử lý:** so node capacity/kernel/cgroup/runtime, NUMA/architecture, QoS, pressure và workload placement; không kết luận image signature đảm bảo tài nguyên/behavior giống nhau.

### Tình huống 20 — Alert nghi attacker gây restart storm

Một client gửi payload rất lớn khiến app CPU/memory spikes và probe timeouts.

**Hướng xử lý:** kích hoạt AppSec/SRE triage, xác minh traffic, rate/payload limits, input validation, container isolation và resource budgets; dùng incident runbook nếu có dấu hiệu khai thác.

## 35. Checklist triển khai healthcheck, lifecycle và limits

### A. Health contract và Docker image

- [ ] Phân biệt rõ `/startupz`, `/readyz`, `/livez` hoặc cơ chế tương đương.
- [ ] Healthcheck endpoint nhẹ, có timeout, không gọi dependency nặng tùy tiện.
- [ ] Health response không chứa tokens, stack traces, internal URIs hoặc dữ liệu khách hàng.
- [ ] Docker `HEALTHCHECK` sử dụng executable có sẵn trong image; distroless không bị buộc cài shell nếu không cần.
- [ ] Healthcheck exit codes đúng semantics, không luôn `exit 0`.
- [ ] `interval`/`timeout`/`retries`/`start-period` được chọn bằng measurements.
- [ ] Hiểu rằng Docker unhealthy không tự restart trong Engine mặc định.
- [ ] ENTRYPOINT/CMD dùng exec form hoặc wrapper forward signal đúng.
- [ ] Dockerfile không đưa secrets vào ENV/ARG/history/layers.
- [ ] Image được scan, ký/xác minh provenance và pin digest khi phát hành.

### B. Kubernetes probes

- [ ] Workload đã được phân loại API, worker, batch hoặc sidecar trước khi chọn probe.
- [ ] `startupProbe` có startup budget đủ và kiểm tra startup thực sự.
- [ ] `readinessProbe` phản ánh instance có nên nhận traffic, không phải mọi dependency đều phải healthy.
- [ ] `livenessProbe` phát hiện trạng thái cần restart, không chỉ transient dependency failures.
- [ ] `timeoutSeconds`/`periodSeconds`/`failureThreshold` phù hợp với latency/CPU pressure.
- [ ] `successThreshold` được dùng đúng ràng buộc API.
- [ ] HTTP probe kết nối được qua Pod IP/interface thích hợp và không public hóa endpoint không cần thiết.
- [ ] HTTP/TCP/exec/gRPC probe phù hợp image/runtime, không bỏ TLS verify để phục vụ probe.
- [ ] Probe không ghi credentials vào command args, HTTP URL hoặc events.
- [ ] Có tests cho startup chậm, readiness flapping, liveness timeout và recovery.

### C. Vòng đời PID 1 và shutdown

- [ ] Tiến trình chính nhận SIGTERM trực tiếp hoặc được forward đúng.
- [ ] Nếu dùng shell wrapper, có `exec` hoặc xử lý/reap children được review.
- [ ] Không phụ thuộc vào bắt SIGKILL hay cleanup sau OOM kill.
- [ ] SIGTERM handler idempotent, có thể dừng nhận việc mới và drain.
- [ ] Grace period có khoảng dự phòng so với thời gian drain đo được.
- [ ] `preStop` thực hiện công việc bounded, nằm trong grace budget.
- [ ] In-flight requests có semantics an toàn khi bị cắt giữa chừng.
- [ ] Queue jobs có ACK/retry/idempotency và deadline rõ.
- [ ] Rollout test với traffic thực tế có kiểm soát, không chỉ app idle.
- [ ] EndpointSlices/load balancer routing và old Pods được giám sát trong termination.

### D. CPU/memory/PIDs/storage

- [ ] Requests/limits được đặt dựa trên số đo và workload type.
- [ ] Biết phân biệt CPU throttling với memory OOM.
- [ ] Có CPU throttling metrics và latency correlation.
- [ ] Có memory peak/cgroup OOM metrics và backoff/restart events.
- [ ] Có kế hoạch xử lý node memory/disk pressure và Pod evictions.
- [ ] Không dùng exit code 137 đơn lẻ để kết luận OOM.
- [ ] PIDs/fds được giám sát và bounded, child processes được reap.
- [ ] Caches/logs/local files được giới hạn; không để ephemeral-storage tăng vô hạn.
- [ ] Memory-backed emptyDir được tính trong memory budget và sizeLimit.
- [ ] Read-only rootfs có writable tmp paths theo nhu cầu, không bật privileged để chữa permission.
- [ ] HPA, resource quota, QoS, node capacity và distribution được cân nhắc cùng nhau.

### E. Security, deployment và evidence

- [ ] Image chạy non-root, `allowPrivilegeEscalation=false` nếu tương thích.
- [ ] Drop capabilities không cần, áp seccomp/LSM và không mount host socket.
- [ ] ServiceAccount/RBAC/network policy/secrets được giới hạn theo chức năng.
- [ ] Probe endpoints không bị lộ qua public Ingress ngoài ý muốn.
- [ ] CI có tests cho probes, graceful shutdown, resource pressure và image configuration.
- [ ] Admission kiểm tra Pod security/limits và artifact trust theo policy thực tế.
- [ ] Rollout dùng đúng image digest đã quét/phê duyệt.
- [ ] Runtime actual Pod imageIDs, app/init/sidecar và PodSpec hiệu lực được kiểm tra.
- [ ] Có incident runbook cho OOM/eviction/restart storm/DoS/compromise.
- [ ] Logs và diagnostic artifacts được redacted và phân quyền.
- [ ] Có owner/metrics/canary/rollback và quy trình ngoại lệ có hạn nếu cần.

## 36. Rubric đánh giá bài thực hành

| Tiêu chí | Bằng chứng đạt | Chưa đạt khi |
|---|---|---|
| Health semantics | Phân biệt startup, readiness, liveness và Docker health | Coi một endpoint luôn trả 200 là đủ |
| Docker behavior | Giải thích unhealthy không tự restart | Nhầm `unhealthy` với container exit |
| Probe timing | Giải thích period/timeout/threshold/startup budget | Chọn số tuỳ tiện, không đo |
| Dependency handling | Tránh external calls nặng trong liveness | Restart mọi replica khi DB chậm |
| Signal handling | PID 1 nhận SIGTERM, exit có logs/timeout | Shell wrapper nuốt signal hoặc chờ SIGKILL |
| Graceful shutdown | Có stop-intake, drain, bounded cleanup, idempotency | Chỉ sleep và hy vọng requests xong |
| Resource semantics | Phân biệt requests/limits và CPU throttling | Gọi mọi limit hit là OOMKilled |
| Memory OOM | Có memory/lastState/cgroup evidence | Chỉ dựa exit 137 |
| Node eviction | Kiểm tra node conditions/storage pressure | Xem `Evicted` như app crash thông thường |
| PIDs/fds/storage | Nêu ranh giới, nguyên nhân leak, monitoring | Tắt giới hạn thay sửa leak |
| Runtime hardening | Non-root, read-only, drop capabilities, seccomp | Bật privileged khi app fail write |
| Labs A–D | Dùng Docker lab safe flags và health markers | Cố tạo OOM/fork bomb hoặc thao tác production |
| Labs E–H | Dùng Kubernetes read-only/fixtures và bảng timeline | Báo đã thử cluster thật khi chỉ phân tích ví dụ |
| Evidence | Báo PASS/FAIL/UNKNOWN có timestamps, scope | Giấu lỗi scan/probe và bịa output |
| Remediation | Có tests/canary/verify imageID sau sửa | Chỉ delete Pod/restart process |

### 36.1. Mẫu báo cáo nộp bài

~~~text
Student / lab environment:
Docker/BuildKit versions (nếu chạy):
Kubernetes/CRI version (nếu có cluster lab):

Health contract:
  startup condition:
  readiness condition:
  liveness condition:

Docker test:
  healthy at:
  unhealthy at:
  main process still running?:
  restart count:

Lifecycle test:
  PID1 command:
  stop signal observed:
  shutdown duration:
  cleanup confirmed:

Resource assessment:
  CPU request/limit/throttling evidence:
  Memory request/limit/OOM evidence:
  Node pressure/eviction evidence:
  PIDs/fd/storage risks:

Kubernetes evidence or fixture:
  Pod status and probe failure cause:
  actual imageID/platform:
  readiness vs liveness result:
  events/logs redacted:

Risk and remediation:
  root cause hypothesis:
  security implications:
  proposed fix and rollback:
  post-change verification:
  unknowns and coverage limits:
~~~

Không cần nộp Kubernetes tokens, raw production logs, client credentials hoặc private keys. Nếu phần nào chưa thực thi do thiếu môi trường, ghi **NOT_EXECUTED** kèm cách kiểm chứng đề xuất, không tự điền PASS.

### 36.2. Dọn môi trường lab đúng phạm vi

Sau khi hoàn tất các lab cần Docker, chỉ dừng/xóa container do bài học tạo:

~~~bash
# Kiểm tra đúng container lab trước khi dọn:
docker ps -a --filter name=runtime-health-lab

# Chỉ khi đây chính là container được tạo ở Lab B.
docker rm -f runtime-health-lab

# Chỉ xóa image do lab tạo.
docker image rm local/runtime-health:lab
~~~

Nếu container chưa tồn tại, Docker có thể trả lỗi; đó không phải lý do dùng `docker rm -f $(docker ps -aq)` hoặc `docker system prune` trên host chung.

Kiểm tra thư mục trước khi xóa:

~~~bash
printf 'RUNTIME_LAB=%s\n' "$RUNTIME_LAB"
ls -la "$RUNTIME_LAB"

# Chỉ nếu RUNTIME_LAB là directory mktemp riêng đúng bài học:
rm -f -- "$RUNTIME_LAB/app.py"
rm -f -- "$RUNTIME_LAB/Dockerfile"
rm -f -- "$RUNTIME_LAB/.dockerignore"
rmdir -- "$RUNTIME_LAB"
~~~

Không dùng wildcard recursive delete trên đường dẫn chưa được xác minh. Nếu thư mục chứa file ngoài lab hoặc biến bị mất, **ngừng cleanup** và kiểm tra thủ công.

## 37. Tài liệu tham khảo kỹ thuật

Cú pháp và behavior có thể khác nhau theo phiên bản Docker Engine, container runtime, Kubernetes và Linux kernel. Trước khi áp trên production, tra cứu **documentation phù hợp với phiên bản triển khai**, hỗ trợ của OS/cgroup v1/v2, quy định bảo mật và chính sách nội bộ:

1. [Dockerfile reference — HEALTHCHECK, ENTRYPOINT, STOPSIGNAL](https://docs.docker.com/reference/dockerfile/) — image health commands, process start và stop semantics.
2. [Docker container run reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--memory`, `--cpus`, `--pids-limit`, security options và runtime health.
3. [Docker container stop reference](https://docs.docker.com/reference/cli/docker/container/stop/) — termination signal và stop timeout.
4. [Docker — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/) — restart policies.
5. [Docker container stats reference](https://docs.docker.com/reference/cli/docker/container/stats/) — quan sát resource usage.
6. [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` và health conditions.
7. [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — các loại probe và semantics.
8. [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — HTTP/TCP/exec/gRPC và thresholds.
9. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — trạng thái Pod, container lifecycle và termination.
10. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, CPU/memory/ephemeral storage.
11. [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — QoS và liên hệ eviction/OOM.
12. [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — MemoryPressure/DiskPressure/PIDPressure, pod eviction behavior.
13. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rolling updates và availability.
14. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — hoàn tất, retry/backoff và active deadlines.
15. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — ready/serving/terminating conditions.
16. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted/Privileged.
17. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, privilege escalation, seccomp.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — cô lập mạng và giới hạn giao tiếp.
19. [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — `cpu.stat`, `memory.events`, `pids.max` và semantics cgroup.
20. [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) — signal delivery và handling.
21. [Linux pid_namespaces(7)](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html) — PID namespace và vai trò PID 1.
22. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — container hardening.
23. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — controls cho Pod/runtime.
24. [OpenTelemetry Observability](https://opentelemetry.io/docs/) — traces/metrics/logs phục vụ correlation nếu được hệ thống triển khai.

## 38. Tổng kết: healthcheck đúng, tiến trình dừng đúng và giới hạn có thể quan sát

Trong bảo mật container, không thể xem “Running”, “Healthy” hay “Ready” như một dấu chứng nhận an toàn. Những tín hiệu này phục vụ các quyết định vận hành khác nhau; nếu nhầm lẫn, chính probe và restart policy có thể làm outage hoặc tạo cơ hội denial-of-service.

Tám điểm cốt lõi cần nhớ:

1. **Định nghĩa hợp đồng sức khỏe trước:** `startup` đo hoàn thành khởi động; `readiness` quyết định nhận traffic; `liveness` quyết định khi nào nên restart.
2. **Đừng nhầm Docker và Kubernetes:** Dockerfile `HEALTHCHECK` cung cấp health status, không mặc định Docker Engine restart khi unhealthy; Kubernetes có probes và actions riêng trong PodSpec.
3. **Thiết kế PID 1 và signals đúng:** exec-form ENTRYPOINT, SIGTERM handler, child reaping và graceful shutdown có giới hạn thời gian; SIGKILL/OOM không chạy cleanup.
4. **Hiểu requests và limits:** requests phục vụ scheduling, CPU limit có thể throttle, memory limit có thể dẫn tới OOM, node pressure có thể evict Pod.
5. **Nhìn đúng nguyên nhân khi restart:** `CrashLoopBackOff` không phải root cause; exit 137 không tự khẳng định OOM; `Evicted` không tự bằng memory-limit breach.
6. **Bảo vệ cả tài nguyên lẫn quyền:** non-root, seccomp/LSM, drop capabilities, read-only rootfs, secrets/RBAC và network policy vẫn cần thiết.
7. **Thử bằng chứng, không đoán:** logs, events, container lastState, cgroup metrics, startup/shutdown timings, EndpointSlices, imageID và canary telemetry phải khớp cùng thời gian.
8. **Tạo cơ chế phục hồi có kiểm soát:** timeout/retry/idempotency, bounded queues, incident runbooks, rollout/rollback và SLO theo người dùng, không chỉ màu xanh của healthcheck.

Trong **DEVSECOPS_CONTAINER_SECURITY**, mục tiêu của bài không phải thuộc lòng ba đường dẫn `/livez`, `/readyz`, `/startupz`, mà là có thể trả lời được bằng chứng: **“Khi ứng dụng khởi động chậm, mất dependency, bị CPU throttle, vượt memory limit hoặc nhận SIGTERM, container sẽ làm gì, Kubernetes sẽ phản ứng ra sao, mức độ gián đoạn có chấp nhận được không và những kiểm soát nào ngăn sự cố đó trở thành rủi ro bảo mật?”**





