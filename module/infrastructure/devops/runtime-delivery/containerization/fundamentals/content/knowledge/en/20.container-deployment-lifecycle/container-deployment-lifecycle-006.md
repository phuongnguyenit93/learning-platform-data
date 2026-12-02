# Vòng đời triển khai và cập nhật ứng dụng an toàn

## Healthcheck độc lập không mặc nhiên thay container hoặc khởi động lại ứng dụng

Healthcheck cho biết ứng dụng bên trong container có đang đáp ứng một phép kiểm tra đã định nghĩa hay không. Với Docker, healthcheck cập nhật trạng thái của container thành **starting**, **healthy** hoặc **unhealthy** và lưu kết quả các lần probe gần nhất. Bản thân cơ chế này không thay thế container, không khởi chạy lại process chính và cũng không tự động restart container chỉ vì trạng thái chuyển sang unhealthy.

Điểm cần phân biệt là **process state** và **health state**. Container có thể vẫn ở trạng thái running vì process chính còn sống, trong khi healthcheck liên tục thất bại và trạng thái là unhealthy. Docker Engine ghi nhận tín hiệu đó để người vận hành, hệ thống giám sát hoặc orchestrator sử dụng. Muốn có hành động phục hồi như restart, recreate, chuyển traffic hoặc rollback, cần cấu hình một cơ chế khác có trách nhiệm thực hiện hành động đó.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu đúng vai trò của healthcheck giúp thiết kế triển khai an toàn: đo được tình trạng ứng dụng, phát hiện lỗi sớm và quyết định phục hồi ở đúng lớp điều khiển.

### 1. Healthcheck đo điều gì?

Healthcheck là một phép kiểm tra định kỳ do container runtime thực hiện theo cấu hình của image hoặc container. Lệnh kiểm tra chạy trong môi trường container và trả về exit code để báo kết quả:

| Exit code | Ý nghĩa |
|---|---|
| 0 | Probe thành công; container được xem là healthy sau khi kiểm tra thành công |
| 1 | Probe thất bại |
| 2 | Giá trị dành riêng; không nên dùng làm kết quả probe thông thường |

Khi container mới khởi động và chưa có đủ kết quả, health state là **starting**. Sau một probe thành công, state chuyển sang **healthy**. Nếu có đủ số lần thất bại liên tiếp theo cấu hình retries, state chuyển thành **unhealthy**. Một probe thành công tiếp theo có thể đưa state trở lại healthy; trạng thái health không phải trạng thái kết thúc cố định.

Healthcheck có thể kiểm tra:

- Ứng dụng có trả lời endpoint nội bộ hay không.
- Một socket cục bộ có nhận kết nối hay không.
- Một tiến trình phụ trợ hoặc worker có đáp ứng yêu cầu kiểm tra đơn giản hay không.
- Một thao tác đọc/ghi tối thiểu trên thành phần ứng dụng có hoạt động hay không.
- Ứng dụng đã hoàn tất khởi tạo và sẵn sàng nhận yêu cầu hay chưa.

Probe nên phản ánh tín hiệu cần quan sát. Kiểm tra một cổng TCP mở chỉ chứng minh có process lắng nghe; nó chưa chắc chứng minh ứng dụng xử lý request thành công hoặc dependency cần thiết đã sẵn sàng.

### 2. Phân biệt process state và health state

Docker theo dõi process chính của container và theo dõi healthcheck như hai thông tin riêng:

| Process/container state | Health state | Diễn giải |
|---|---|---|
| running | starting | Process chính còn chạy; healthcheck chưa đủ dữ liệu hoặc đang trong giai đoạn khởi động |
| running | healthy | Process chính còn chạy và probe gần nhất đạt |
| running | unhealthy | Process chính vẫn còn chạy nhưng probe thất bại đủ số lần |
| exited | healthy/unhealthy/starting cuối cùng | Process chính đã kết thúc; health state cuối có thể vẫn được lưu trong metadata |
| restarting | Health state có thể được khởi tạo lại sau lần start mới | Runtime đang restart process/container theo chính sách vì process đã thoát hoặc có cơ chế điều khiển khác |

Ví dụ, một web server bị deadlock có thể vẫn giữ PID 1 và không thoát. Docker báo container running, nhưng healthcheck gọi endpoint không nhận được phản hồi và sau retries chuyển thành unhealthy. Vì process chính chưa thoát, Docker restart policy không tự kích hoạt chỉ dựa trên health state.

Ngược lại, process chính có thể thoát với exit code 1 trong khi lần healthcheck trước đó từng thành công. Khi đó container chuyển sang exited; restart policy có thể khởi động lại container tùy cấu hình. Nguyên nhân restart là process kết thúc, không phải healthcheck trước đó.

### 3. Healthcheck không thay thế container

Một healthcheck thất bại không làm Docker tự tạo container mới. Healthcheck không:

- Xóa container cũ.
- Tạo container mới từ image.
- Thay đổi image hoặc writable layer.
- Tự động chạy lại entrypoint hay process PID 1.
- Tự động đổi cấu hình, mount, network hoặc resource limit.
- Tự động chuyển traffic sang replica khác.

Docker Engine ghi nhận trạng thái unhealthy và phát ra sự kiện health status tương ứng. Một hệ thống giám sát có thể cảnh báo; một controller bên ngoài có thể quyết định restart hoặc recreate; nhưng hành động đó thuộc về controller, không phải phép probe tự thực hiện.

Điều này có chủ ý. Một probe có thể thất bại tạm thời vì dependency chậm, CPU bị throttling hoặc network chập chờn. Nếu mọi lần probe thất bại đều tự động thay container, hệ thống có thể tạo restart loop, làm tăng tải hoặc làm gián đoạn dịch vụ trong lúc lỗi chỉ mang tính ngắn hạn.

### 4. Restart policy xử lý process exit, không xử lý health status

Docker restart policy quy định cách daemon xử lý container khi process chính kết thúc. Các policy thường gặp:

| Policy | Hành vi khái quát |
|---|---|
| no | Không tự restart container khi process kết thúc |
| on-failure | Restart khi process kết thúc với exit code khác 0; có thể giới hạn số lần thử |
| always | Restart khi container dừng, theo quy tắc của daemon và thao tác stop thủ công |
| unless-stopped | Tương tự always, nhưng giữ trạng thái dừng nếu người vận hành chủ động stop container |

Ví dụ:

~~~bash
docker run -d --name api --restart unless-stopped example/api:1.0
~~~

Nếu process chính vẫn chạy nhưng healthcheck báo unhealthy, restart policy không có process exit để xử lý. Container vẫn running và health state vẫn unhealthy.

Có thể kiểm tra restart policy và trạng thái:

~~~bash
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}} Policy={{.HostConfig.RestartPolicy.Name}}' \
  api
~~~

Nếu cần restart khi container unhealthy, phải có controller hoặc automation đọc health status và chủ động gọi hành động phù hợp. Không nên mô tả restart policy như một cơ chế tự động restart theo healthcheck.

### 5. Cấu hình HEALTHCHECK trong Dockerfile

Dockerfile hỗ trợ instruction HEALTHCHECK để khai báo lệnh probe và các tham số:

~~~dockerfile
FROM example/runtime:1.0
WORKDIR /app
COPY server /app/server
COPY healthcheck /app/healthcheck
RUN chmod 0755 /app/server /app/healthcheck

ENTRYPOINT ["/app/server"]
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 CMD ["/app/healthcheck"]
~~~

Ví dụ giả định image chứa executable /app/healthcheck và executable này kiểm tra ứng dụng qua giao diện nội bộ. Lệnh healthcheck phải tồn tại, có quyền chạy và tương thích với kiến trúc/runtime của image. Không dùng ví dụ này nếu binary chưa được đóng gói vào image.

Các tham số chính:

| Tham số | Tác dụng |
|---|---|
| --interval | Khoảng thời gian giữa các lần kiểm tra định kỳ |
| --timeout | Thời gian tối đa cho một lần probe trước khi bị xem là thất bại |
| --start-period | Khoảng ân hạn khởi động để ứng dụng có thời gian khởi tạo |
| --retries | Số lần thất bại liên tiếp trước khi chuyển health state thành unhealthy |
| CMD | Lệnh thực thi probe |
| NONE | Tắt healthcheck kế thừa từ image nền nếu cần |

Ví dụ tắt healthcheck được kế thừa:

~~~dockerfile
HEALTHCHECK NONE
~~~

Chỉ khai báo một HEALTHCHECK có hiệu lực cho image; instruction sau cùng có thể thay thế cấu hình trước đó. Hãy kiểm tra image cuối cùng sau multi-stage build hoặc khi dùng base image đã có healthcheck.

### 6. CMD và CMD-SHELL

Trong Docker Compose, healthcheck có thể khai báo lệnh theo dạng exec hoặc shell:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

CMD chạy executable và argument trực tiếp. Dạng này phù hợp với binary probe có sẵn trong image, không cần shell.

Nếu cần shell expression, có thể dùng CMD-SHELL:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1"]
~~~

CMD-SHELL yêu cầu shell tương ứng có trong image. Không dùng shell form trên image distroless nếu image không có shell. Cũng không giả định wget/curl có sẵn; hãy kiểm tra package hoặc dùng healthcheck binary do ứng dụng cung cấp.

Trong Dockerfile, cú pháp HEALTHCHECK CMD có thể dùng shell form hoặc JSON exec form. Chọn dạng phù hợp với nội dung probe và khả năng của image.

### 7. Ý nghĩa của interval, timeout, retries và start_period

Các tham số phải được chọn theo thời gian khởi động và đặc tính đáp ứng của ứng dụng:

- **interval:** nếu quá ngắn, probe tạo thêm tải và có thể báo động vì dao động nhỏ; nếu quá dài, phát hiện sự cố chậm.
- **timeout:** nên đủ cho probe bình thường nhưng không dài tới mức một lần kiểm tra treo giữ tài nguyên quá lâu.
- **retries:** cần đủ để lọc lỗi thoáng qua; retries quá thấp dễ tạo unhealthy giả, quá cao làm chậm phát hiện.
- **start_period:** dành cho ứng dụng cần thời gian nạp cấu hình, warm cache, mở kết nối hoặc chạy migration trước khi sẵn sàng.

Ví dụ, một API cần khoảng 15 giây để khởi tạo có thể dùng start_period 30 giây, interval 10 giây, timeout 2 giây và retries 3. Đây chỉ là điểm bắt đầu; cần đo thời gian startup và độ trễ thực tế trên môi trường có tải.

Trong start_period, các lần thất bại ban đầu không bị tính vào số lần retries. Khi probe đã thành công trong giai đoạn này, các lần thất bại sau đó được tính theo quy tắc thông thường. Start period không phải thời gian chờ cố định trước khi healthcheck bắt đầu; probe vẫn có thể chạy trong giai đoạn đó.

### 8. Thiết kế probe phản ánh đúng loại health

Không có một healthcheck phù hợp cho mọi mục đích. Nên xác định rõ probe cần đo:

| Loại kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Liveness/process responsiveness | Ứng dụng có còn phản hồi nội bộ hay bị deadlock? | Endpoint nhẹ kiểm tra event loop hoặc worker chính |
| Readiness | Ứng dụng đã sẵn sàng nhận traffic chưa? | Kiểm tra startup hoàn tất, cấu hình cần thiết đã nạp |
| Dependency health | Thành phần phụ thuộc có thể truy cập không? | Kiểm tra kết nối tới database hoặc queue |
| Deep health | Một luồng chức năng quan trọng có hoạt động không? | Thao tác kiểm tra giới hạn trên dependency và xử lý kết quả |

Docker HEALTHCHECK chỉ ghi nhận một kết quả health của container; nó không cung cấp đầy đủ semantics readiness/liveness như Kubernetes. Nếu dùng một probe phụ thuộc database cho mọi mục đích, database chậm có thể làm tất cả container API chuyển unhealthy cùng lúc, dù process API vẫn hoạt động và có thể phục vụ một số request.

Với probe dùng để quyết định process còn sống hay không, nên ưu tiên kiểm tra cục bộ, nhanh và ít phụ thuộc. Với readiness, có thể kiểm tra khả năng nhận traffic và dependency bắt buộc. Không trộn mọi dependency tùy chọn vào một probe nếu điều đó làm ứng dụng bị đánh dấu unhealthy khi vẫn có thể phục vụ phần lớn chức năng.

### 9. Probe nên nhẹ, có giới hạn và không gây side effect

Healthcheck thường chạy lặp lại trong suốt vòng đời container. Vì vậy, lệnh probe nên:

- Kết thúc nhanh và có timeout rõ ràng.
- Tiêu thụ CPU, memory và I/O thấp.
- Không ghi dữ liệu nghiệp vụ hoặc thay đổi trạng thái hệ thống.
- Không tạo tài nguyên không được dọn dẹp như record, file hoặc queue message.
- Không chạy migration, repair hoặc thao tác khôi phục trong mỗi lần probe.
- Không in token, password, connection string hoặc response nhạy cảm.
- Trả exit code rõ ràng và ghi thông tin chẩn đoán ngắn gọn.

Docker lưu output của các lần healthcheck gần nhất trong health log và giới hạn kích thước output được lưu cho mỗi lần kiểm tra. Hãy giữ output ngắn, có tính chẩn đoán và không chứa secret.

Nếu probe gọi một endpoint HTTP, endpoint nên được thiết kế cho mục đích health. Tránh gọi endpoint nghiệp vụ có side effect hoặc endpoint mất nhiều thời gian. Nếu probe chạy câu SQL, ưu tiên truy vấn read-only nhỏ và giới hạn thời gian.

### 10. Healthcheck và dependency startup trong Docker Compose

Compose có thể dùng health status để điều phối thứ tự khởi động service phụ thuộc:

~~~yaml
services:
  database:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy
~~~

Trong ví dụ, Compose chờ database đạt trạng thái healthy trước khi khởi động api theo điều kiện dependency đã khai báo. Điều này giúp tránh khởi động API quá sớm khi database chưa sẵn sàng.

Điều kiện service_healthy chủ yếu phục vụ điều phối startup. Nếu database chuyển unhealthy sau khi cả hai service đã chạy, Compose không mặc nhiên restart API, recreate database hoặc tự chuyển traffic. Cần có monitoring và cơ chế phục hồi riêng cho sự cố phát sinh trong thời gian chạy.

Lệnh:

~~~bash
docker compose up --wait
~~~

có thể chờ service đạt trạng thái running/healthy theo cấu hình và phiên bản Compose hỗ trợ. Việc chờ kết quả health không biến healthcheck thành bộ điều khiển tự restart container.

### 11. Quan sát health state bằng Docker

Xem trạng thái tổng quan:

~~~bash
docker ps
docker ps --filter health=unhealthy
~~~

Một container đang chạy nhưng unhealthy có thể hiển thị trạng thái dạng Up ... (unhealthy). Kiểm tra chi tiết:

~~~bash
docker inspect --format \
  'Status={{.State.Status}} Running={{.State.Running}} Health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  api
~~~

Đọc lịch sử probe:

~~~bash
docker inspect --format \
  '{{if .State.Health}}{{range .State.Health.Log}}{{printf "Start=%s End=%s Exit=%d Output=%s\n" .Start .End .ExitCode .Output}}{{end}}{{end}}' \
  api
~~~

Health log giúp biết probe thất bại vì timeout, executable không tồn tại, HTTP status không đạt hay lỗi kết nối. Nếu container không có healthcheck, State.Health có thể không tồn tại; cần xử lý trường hợp đó trong template/script.

Theo dõi event:

~~~bash
docker events --filter container=api --filter event=health_status
~~~

Event có thể cho biết thời điểm health status thay đổi. Nó không phải lịch sử vô hạn; event stream cần được thu thập và lưu ở hệ thống giám sát nếu cần điều tra dài hạn.

### 12. Healthcheck unhealthy nhưng container vẫn running

Đây là tình huống thường gây nhầm lẫn:

1. PID 1 vẫn chạy.
2. Docker Engine vẫn ghi nhận container state là running.
3. Healthcheck không đạt đủ số lần liên tiếp.
4. Health state chuyển thành unhealthy.
5. Docker phát event health status và hiển thị trạng thái unhealthy.
6. Không có restart chỉ vì health status thay đổi.

Ví dụ kiểm tra:

~~~bash
docker inspect --format \
  'Running={{.State.Running}} Exit={{.State.ExitCode}} Health={{.State.Health.Status}} RestartCount={{.RestartCount}}' \
  api
~~~

Kết quả có thể là Running=true, Health=unhealthy, RestartCount không đổi. Đây không phải mâu thuẫn; process state và health state là hai tín hiệu độc lập.

Khi gặp tình huống này, đọc health log, app log, resource metrics và dependency. Xác định ứng dụng đang deadlock, dependency chậm, probe sai, hay endpoint health không còn phù hợp. Không restart ngay mà chưa hiểu phạm vi lỗi, đặc biệt nếu container đang giữ dữ liệu hoặc có tác vụ đang chạy.

### 13. Khi nào cần restart, recreate hoặc thay thế container?

Health state cung cấp bằng chứng để quyết định, còn hành động phục hồi phụ thuộc nguyên nhân:

| Tình huống | Hành động có thể phù hợp |
|---|---|
| Probe lỗi do endpoint health sai hoặc thiếu công cụ | Sửa probe/image và triển khai cấu hình mới |
| Dependency tạm thời gián đoạn nhưng app tự phục hồi | Theo dõi, retry ở tầng ứng dụng; không nhất thiết restart |
| Process chính đã thoát | Restart policy hoặc orchestrator có thể khởi động lại container |
| Process còn sống nhưng bị deadlock không tự phục hồi | Controller có thể restart sau khi xác minh và áp dụng giới hạn retry |
| Image hoặc cấu hình mới cần áp dụng | Recreate container từ image/config mới theo quy trình rollout |
| Một replica unhealthy trong nhóm nhiều replica | Đánh dấu không sẵn sàng, thay replica hoặc rollout theo chính sách điều phối |

**Restart** thường giữ nguyên container object và chạy lại process theo cơ chế runtime. **Recreate** tạo container object mới, thường từ image và cấu hình đã chọn, nên có thể thay đổi ID, writable layer và trạng thái runtime. **Replace/rollout** là hành động của orchestrator hoặc deployment system để thay instance theo chính sách.

Healthcheck không tự quyết định hành động nào trong các hành động trên. Cần có chính sách rõ ràng để tránh restart một container chỉ vì một dependency ngoài container đang gặp sự cố.

### 14. Orchestrator có thể dùng health signal theo cách riêng

Các nền tảng điều phối có thể có controller riêng, với semantics khác Docker Engine:

| Nền tảng/cơ chế | Tác dụng của probe/health |
|---|---|
| Docker Engine HEALTHCHECK | Cập nhật health state của container; không tự restart chỉ vì unhealthy |
| Docker Compose depends_on service_healthy | Dùng health status để điều kiện hóa startup của service phụ thuộc |
| Kubernetes readiness probe | Đánh dấu Pod không sẵn sàng nhận traffic; không restart container chỉ vì readiness fail |
| Kubernetes liveness probe | Nếu thất bại đủ ngưỡng, kubelet restart container theo Pod policy |
| Kubernetes startup probe | Cho phép ứng dụng khởi động lâu; nếu thất bại quá ngưỡng, kubelet restart container |
| External controller/monitor | Có thể restart, recreate, scale hoặc chuyển traffic nếu được cấu hình rõ |

Trong Kubernetes, readiness và liveness là hai mục tiêu khác nhau. Readiness thất bại thường loại Pod khỏi endpoint phục vụ traffic, còn liveness thất bại có thể dẫn tới restart container. Pod object thường vẫn tồn tại; kubelet khởi động lại container bên trong Pod theo chính sách. Không đồng nhất Kubernetes liveness probe với Docker HEALTHCHECK.

Nếu dùng Docker Swarm hoặc nền tảng khác, cần đọc semantics của controller/version đang vận hành. Không suy ra hành vi restart từ tên trường healthcheck của Dockerfile.

### 15. Thiết kế healthcheck cho ứng dụng Java

Một ứng dụng Java có thể cung cấp endpoint health nội bộ, ví dụ /actuator/health nếu dùng Spring Boot Actuator và endpoint được cấu hình phù hợp. Probe nên kiểm tra endpoint dành cho health thay vì endpoint nghiệp vụ có side effect.

Ví dụ Compose khi image có curl:

~~~yaml
services:
  java-api:
    image: example/java-api:1.0
    healthcheck:
      test: ["CMD", "curl", "--fail", "--silent", "--show-error", "http://127.0.0.1:8080/actuator/health"]
      interval: 30s
      timeout: 3s
      retries: 3
      start_period: 40s
~~~

Chỉ dùng cấu hình này khi curl được đóng gói trong image và endpoint thực sự được bật, bind vào địa chỉ có thể truy cập từ trong container, đồng thời không yêu cầu authentication ngoài khả năng probe. Với image tối giản, có thể dùng một healthcheck binary nhỏ hoặc cơ chế probe được ứng dụng cung cấp; không nhất thiết phải cài curl vào production image.

Đối với Spring Boot, cần phân biệt liveness và readiness group nếu đã cấu hình Actuator probe. Không nên đưa mọi dependency tùy chọn vào liveness endpoint vì database chập chờn có thể khiến mọi instance bị xem là không còn sống. Readiness có thể phản ánh khả năng nhận traffic; liveness nên phản ánh tình trạng ứng dụng có thể tự tiếp tục xử lý hay không.

### 16. Các nguyên nhân làm healthcheck thất bại giả

| Nguyên nhân | Biểu hiện | Cách xử lý |
|---|---|---|
| Probe gọi sai port/path | Connection refused hoặc 404 | Đối chiếu port nội bộ, context path và endpoint |
| Công cụ probe không có trong image | Exit 127 hoặc executable not found | Dùng binary có sẵn hoặc đóng gói probe cần thiết |
| Timeout quá ngắn | Probe thất bại khi hệ thống tải cao | Đo latency và đặt timeout có headroom |
| Start period quá ngắn | Ứng dụng bị đánh dấu unhealthy trong startup | Đo thời gian khởi tạo và tăng grace period hợp lý |
| Endpoint cần auth nhưng probe không gửi credential | HTTP 401/403 | Tạo endpoint health nội bộ phù hợp; tránh hard-code secret |
| Probe phụ thuộc dịch vụ ngoài | Nhiều container unhealthy cùng lúc khi dependency lỗi | Tách liveness khỏi dependency/readiness |
| Probe quá nặng | Probe tự làm tăng CPU/I/O và tạo lỗi dây chuyền | Giảm chi phí, tần suất và độ sâu kiểm tra |
| DNS/network trong container chưa sẵn sàng | Lỗi resolve hoặc connect | Kiểm tra namespace, service name và thời điểm startup |
| Script probe có CRLF/quyền sai | exec format error hoặc permission denied | Kiểm tra shebang, line ending và executable mode |

Khi nhiều container chuyển unhealthy cùng lúc, hãy kiểm tra dependency chung, host resource pressure và network trước khi restart hàng loạt. Sự kiện đồng thời thường gợi ý nguyên nhân chung hơn là nhiều process độc lập cùng hỏng.

### 17. Xây dựng controller phục hồi có kiểm soát

Nếu yêu cầu vận hành là restart khi container unhealthy, cần một thành phần điều khiển rõ ràng:

1. Thu thập health status hoặc event.
2. Xác nhận trạng thái kéo dài đủ lâu, không chỉ một lần thất bại.
3. Kiểm tra container còn running hay process đã exit.
4. Đối chiếu lỗi với log, dependency và host metrics.
5. Áp dụng giới hạn số lần restart, backoff và cooldown.
6. Chỉ restart/recreate nếu policy cho phép và có thể chịu gián đoạn.
7. Ghi lại hành động, lý do, container ID và kết quả.
8. Phát cảnh báo hoặc dừng rollout nếu phục hồi thất bại.

Controller không nên restart tất cả replica cùng lúc. Với dịch vụ nhiều replica, cần kiểm tra capacity còn lại và thực hiện từng instance theo chiến lược rolling. Nếu dependency chung đang lỗi, restart hàng loạt có thể làm tải tăng đột biến và khiến tình hình tệ hơn.

Một controller cũng cần xử lý container bị xóa/recreate, ID thay đổi, event bị mất và daemon reconnect. Không nên chỉ theo dõi tên container cố định rồi gửi restart mù quáng.

### 18. Healthcheck và deployment lifecycle

Trong vòng đời triển khai, health signal có thể được dùng ở nhiều thời điểm:

- **Sau khi tạo container:** xác nhận cấu hình healthcheck được gắn vào container mới.
- **Trong startup:** dùng start period hoặc dependency condition để tránh đánh giá quá sớm.
- **Sau khi nhận traffic:** theo dõi health trend, lỗi probe và application metrics.
- **Trong rollout:** chờ replica mới đạt readiness/healthy theo cơ chế điều phối trước khi giảm replica cũ.
- **Khi rollback:** xác định health failure thuộc image mới, cấu hình, dependency hay host.
- **Khi scale:** bảo đảm healthcheck không gây tải lớn khi số replica tăng.

Docker HEALTHCHECK một mình không triển khai chiến lược rolling update hoặc rollback. Deployment controller phải quản lý số replica, thời gian chờ, ngưỡng lỗi, traffic routing và hành động thay thế. Healthcheck chỉ cung cấp một tín hiệu để controller đánh giá.

### 19. Bài thực hành: quan sát unhealthy mà không tự restart

Tạo một service thử nghiệm có healthcheck luôn thất bại nhưng process chính vẫn chạy:

~~~bash
docker run -d --name health-lab \
  --health-cmd='exit 1' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  alpine:3.20 sleep 600
~~~

Sau vài chu kỳ, xem trạng thái:

~~~bash
docker ps --filter name=health-lab
docker inspect --format \
  'Running={{.State.Running}} Health={{.State.Health.Status}} RestartCount={{.RestartCount}}' \
  health-lab
~~~

Có thể thấy container vẫn running, health chuyển unhealthy và restart count không tăng chỉ vì healthcheck thất bại. Xem lịch sử probe:

~~~bash
docker inspect --format \
  '{{range .State.Health.Log}}{{printf "Exit=%d Output=%s\n" .ExitCode .Output}}{{end}}' \
  health-lab
~~~

Kết thúc lab:

~~~bash
docker rm -f health-lab
~~~

Bài lab minh họa sự độc lập giữa health state và process state. Chỉ chạy trên môi trường thực hành, không dùng container thử nghiệm này trong production.

### 20. Những hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| Healthcheck thất bại thì Docker tự restart container | Docker Engine chỉ cập nhật health state; restart policy phản ứng với process exit |
| Container unhealthy nghĩa là process đã chết | Process chính có thể vẫn chạy bình thường ở cấp runtime |
| Container running nghĩa ứng dụng khỏe | Process có thể còn sống nhưng deadlock hoặc không phục vụ request |
| Restart policy always xử lý unhealthy | Restart policy không tự hành động khi process vẫn chạy |
| Compose service_healthy theo dõi dependency liên tục | Điều kiện này chủ yếu điều phối startup; không tự phục hồi service đã chạy |
| Readiness và liveness là cùng một loại probe | Readiness điều khiển khả năng nhận traffic; liveness có thể kích hoạt restart trong Kubernetes |
| Healthcheck có thể thay cho monitoring | Probe chỉ là một tín hiệu; cần metrics, logs, traces và alerting để hiểu nguyên nhân |
| Probe càng sâu càng tốt | Probe nặng hoặc phụ thuộc quá nhiều dịch vụ có thể tạo false positive và tải bổ sung |

### 21. Checklist thiết kế và vận hành healthcheck

- [ ] Xác định rõ probe đo liveness, readiness hay dependency health.
- [ ] Dùng command/executable thực sự có trong image.
- [ ] Kiểm tra endpoint hoặc thao tác probe không có side effect.
- [ ] Đặt interval, timeout, retries và start_period dựa trên số đo thực tế.
- [ ] Giữ probe nhẹ, nhanh và có giới hạn.
- [ ] Không in secret hoặc dữ liệu nhạy cảm vào health output.
- [ ] Kiểm tra health state riêng với process state và exit code.
- [ ] Dùng inspect để đọc State.Health và lịch sử probe.
- [ ] Không kỳ vọng Docker restart policy tự xử lý trạng thái unhealthy.
- [ ] Nếu cần remediation, xác định controller, retry limit, backoff và cooldown.
- [ ] Không restart hàng loạt replica khi dependency chung đang lỗi.
- [ ] Dùng Compose service_healthy cho startup dependency khi phù hợp.
- [ ] Phân biệt Docker HEALTHCHECK với Kubernetes readiness/liveness/startup probe.
- [ ] Đưa health trend vào monitoring và deployment gate.
- [ ] Thử nghiệm tình huống probe fail, process exit và dependency outage riêng biệt.

Healthcheck là cơ chế quan sát sức khỏe ứng dụng bên trong container. Nó cập nhật health state và cung cấp bằng chứng cho monitoring hoặc controller, nhưng không tự thay container hay restart process chính khi probe thất bại. Docker restart policy xử lý trường hợp process kết thúc; Compose có thể dùng service_healthy để điều phối startup; Kubernetes và các orchestrator khác có semantics probe riêng. Khi tách bạch các lớp này và thiết kế controller phục hồi có giới hạn, hệ thống tránh được restart loop, giảm gián đoạn và dùng health signal đúng mục đích trong vòng đời triển khai.
