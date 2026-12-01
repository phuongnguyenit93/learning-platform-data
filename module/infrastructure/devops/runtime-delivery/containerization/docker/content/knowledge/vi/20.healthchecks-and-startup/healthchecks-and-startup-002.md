# Thiết kế lệnh HEALTHCHECK theo khả năng phục vụ thực tế

Một container có thể ở trạng thái `running` nhưng ứng dụng bên trong chưa mở cổng, vẫn đang nạp dữ liệu, chưa hoàn tất migration, bị kẹt khi gọi cơ sở dữ liệu hoặc chỉ trả HTTP `503 Service Unavailable`. Vì vậy, **tiến trình PID 1 còn sống không đồng nghĩa ứng dụng đã sẵn sàng phục vụ**.

Docker hỗ trợ chỉ thị `HEALTHCHECK` trong Dockerfile và cấu hình `healthcheck` trong Compose để định kỳ thực thi một phép kiểm tra **từ ngữ cảnh của container**. Kết quả được Docker Engine chuyển thành trạng thái `starting`, `healthy` hoặc `unhealthy`. Một healthcheck hữu ích cần phản ánh khả năng cung cấp chức năng được kỳ vọng, không chỉ kiểm tra một process đang tồn tại hay một cổng TCP có mở.

Đây là một bài trong chương **Sức khỏe và khởi động** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: kết hợp Docker Engine, image/container, mạng, volume, Dockerfile, BuildKit, Compose, quản lý tài nguyên và bảo mật chuỗi cung ứng để thiết kế hành vi khởi động có thể quan sát, triển khai ổn định và xử lý lỗi khi vận hành.

**Ý tưởng quan trọng nhất:** hãy định nghĩa trước “phục vụ được” nghĩa là gì đối với service này, rồi viết phép kiểm tra **nhỏ, nhanh, an toàn, có exit code đúng** để đo điều đó. Không phải mọi service đều có cùng định nghĩa healthy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `running`, `starting`, `healthy`, `unhealthy`, **liveness**, **readiness** và **startup**.
- Viết đúng cú pháp `HEALTHCHECK CMD` theo exec form và `CMD-SHELL` theo shell form.
- Chọn các tham số `--interval`, `--timeout`, `--retries` và `--start-period` phù hợp với thời gian khởi động thực tế.
- Thiết kế endpoint `/healthz` và `/readyz` theo khả năng xử lý request của ứng dụng, không gây tải bất thường hoặc lộ bí mật.
- Tạo Dockerfile có healthcheck **không phụ thuộc vào công cụ không tồn tại** trong image runtime.
- Đọc `docker inspect .State.Health` và log lần kiểm tra gần nhất để chẩn đoán.
- Dùng Compose `healthcheck` và `depends_on: condition: service_healthy` để điều phối phụ thuộc **lúc khởi động**, hiểu giới hạn sau khi startup.
- Tránh nhầm healthcheck với cơ chế auto-restart, load balancing, data migration và bảo đảm chất lượng sản phẩm.

## 1. Tiến trình sống, khả năng phục vụ và trạng thái Docker khác nhau

Giả sử API cần tải cấu hình, kết nối cơ sở dữ liệu và chuẩn bị cache trước khi nhận request. Trong khoảng đó, tiến trình API vẫn đang chạy nhưng trả `503` cho các request nghiệp vụ.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: Bắt đầu PID 1
    state Running {
        [*] --> Starting: Có HEALTHCHECK
        Starting --> Healthy: Probe thành công
        Starting --> Unhealthy: Đủ lần lỗi theo quy tắc
        Healthy --> Unhealthy: Các lần probe liên tiếp thất bại
        Unhealthy --> Healthy: Probe thành công trở lại
    }
    Running --> Exited: PID 1 kết thúc
~~~

Sơ đồ giúp hình dung; trạng thái container `running`/`exited` và health status **là hai chiều quan sát riêng**. Khi container không định nghĩa healthcheck, thông tin `.State.Health` thường không có; điều đó không có nghĩa Docker đã xác nhận ứng dụng healthy.

| Khái niệm | Câu hỏi được trả lời | Điều **không** được bảo đảm |
| --- | --- | --- |
| `running` | PID 1 trong container còn chạy? | Service đã nhận request hoặc xử lý đúng |
| Liveness | Tiến trình/app có bị kẹt không thể tự hồi phục? | Đã đủ điều kiện nhận traffic mới |
| Readiness | Instance **hiện tại** có thể nhận và xử lý lưu lượng phục vụ được không? | Sẽ luôn khỏe về sau |
| Startup | Ứng dụng đã vượt giai đoạn khởi tạo có thể kéo dài chưa? | Dependency bên ngoài không bao giờ gặp lỗi |
| Docker `healthy` | Lệnh HEALTHCHECK gần đây trả thành công theo quy tắc Engine | Mọi endpoint và mọi dependency đều hoạt động |
| Docker `unhealthy` | Đủ lần kiểm tra thất bại theo bộ tham số hiện hành | PID 1 đã thoát hoặc Engine đã restart container |

### 1.1. Liveness, readiness và startup không phải một phép kiểm tra

**Liveness** nên phát hiện tình trạng instance không còn có khả năng tự tiến triển, chẳng hạn event loop hoàn toàn kẹt hoặc không thể đáp ứng request đơn giản. Liveness thất bại trong hệ thống có cơ chế restart phù hợp **có thể** dẫn tới tái tạo tiến trình.

**Readiness** cho biết liệu instance có nên nhận request mới ngay lúc này. Khi database đang bảo trì, ứng dụng có thể vẫn sống, thực hiện cleanup và phục hồi kết nối; tạm **không ready** thường hữu ích hơn tự liên tục restart.

**Startup** cung cấp khoảng ân hạn cho khởi tạo dài. Trong Docker Engine, `--start-period` hỗ trợ tránh cộng những thất bại sớm vào ngưỡng `unhealthy`. Docker chỉ có **một healthcheck container**, không có ba loại probe riêng như mô hình của một số hệ điều phối.

Một endpoint healthcheck chỉ nên kiểm tra những điều gắn trực tiếp với **ý nghĩa mà bạn dùng health status cho**, ví dụ:

- Nếu Compose chờ `service_healthy` rồi mới khởi động client, phép kiểm tra nên nghiêng về **readiness**.
- Nếu hệ thống bên ngoài chỉ muốn báo tiến trình còn phản hồi, một phép kiểm tra nội bộ kiểu **liveness** có thể đủ, nhưng không dùng nó để kết luận instance đã ready.
- Nếu bạn muốn kiểm tra dependency của một chức năng cụ thể, nên dùng **endpoint chuyên biệt** hoặc synthetic transaction có kiểm soát, thay vì nhồi toàn bộ hệ thống vào một healthcheck chu kỳ ngắn.

### 1.2. Running nhưng chưa ready: ví dụ thời gian khởi động

~~~text
T+0s   Docker khởi động container, PID 1 còn sống
T+2s   HTTP server mở cổng nhưng app chưa nạp xong dữ liệu
T+6s   /healthz -> 200; /readyz -> 503
T+9s   Cache/connection pool sẵn sàng
T+10s  /readyz -> 200
T+25s  Dependency thiết yếu không sẵn sàng: /readyz -> 503
T+40s  Phục hồi thành công: /readyz -> 200
~~~

Đây là **timeline minh họa**, không phải những mốc Docker bảo đảm. Một probe chỉ kiểm tra cổng TCP có thể báo thành công từ T+2s dù nghiệp vụ chưa dùng được. Khi thiết kế readiness, cần quan sát trạng thái mà API thực sự sử dụng để nhận request.

## 2. HEALTHCHECK là một lệnh chạy trong container

Dockerfile hỗ trợ dạng:

~~~dockerfile
HEALTHCHECK [OPTIONS] CMD command
~~~

Mỗi lượt probe, Docker Engine thực thi lệnh theo cấu hình bên trong **container đang chạy**. Lệnh kiểm tra có thể gọi HTTP endpoint loopback, thực hiện kiểm tra IPC đơn giản hoặc kiểm tra trạng thái nội bộ qua một chương trình chuyên dụng.

Ví dụ phổ biến với image thực sự có `curl`:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/readyz > /dev/null || exit 1
~~~

Ví dụ này chỉ đúng khi:

1. `curl` **tồn tại** trong runtime image.
2. Server **thực sự lắng nghe** tại `127.0.0.1:8080` từ bên trong container.
3. `/readyz` trả mã HTTP thành công khi instance có thể phục vụ.
4. Shell và cú pháp chuyển hướng `> /dev/null` có mặt nếu dùng shell form.

Nếu dùng `scratch`/distroless không có shell/curl, không thể copy nguyên dòng vào Dockerfile rồi kỳ vọng thành công. Nên dùng executable healthcheck có sẵn hoặc viết **chương trình probe nhẹ** phù hợp với runtime.

### 2.1. Exec form, shell form và CMD-SHELL của Compose

Hai dạng thường dùng:

~~~dockerfile
# Exec form: chạy trực tiếp executable, không cần shell.
HEALTHCHECK CMD ["python", "/app/healthcheck.py"]
~~~

~~~dockerfile
# Shell form Dockerfile: cần /bin/sh hoặc shell phù hợp trong image Linux.
HEALTHCHECK CMD curl -fsS http://127.0.0.1:8080/readyz >/dev/null || exit 1
~~~

Còn trong **Docker Compose**, biểu diễn phép kiểm tra qua `test:` với `CMD-SHELL`:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/readyz >/dev/null || exit 1"]
~~~

| Lựa chọn | Thường phù hợp khi | Cạm bẫy |
| --- | --- | --- |
| `CMD ["program", "arg"]` | Có sẵn executable kiểm tra; muốn hạn chế phụ thuộc shell | Không dùng được shell operators như `|`, `&&`, `>` |
| Dockerfile `HEALTHCHECK CMD command` | Muốn kết hợp lệnh, redirect, kiểm tra exit code | Image phải có shell; quoting/pipe dễ làm sai kết quả |
| Compose `test: ["CMD-SHELL", "..."]` | Cấu hình healthcheck dạng shell ở Compose | Khác cú pháp Dockerfile; cần shell phù hợp |

**Tránh pipeline che lỗi:** một câu lệnh như `curl URL | grep "ok"` có thể mang exit code của `grep` dù `curl` thất bại, tùy shell và cách xử lý lỗi. Nếu phải xử lý pipe, kiểm soát exit status rõ ràng, hoặc ưu tiên executable probe có logic xác nhận HTTP code/body.

### 2.2. Exit code có ý nghĩa gì?

| Exit code | Ý nghĩa HEALTHCHECK |
| --- | --- |
| `0` | Probe thành công, container được coi healthy theo state machine |
| `1` | Probe thất bại, Engine cộng vào logic failure/retries |
| `2` | Giá trị được dành riêng; **không dùng** cho phép kiểm tra ứng dụng |

Nếu script in `OK` ra stdout nhưng thoát với code `1`, Docker vẫn coi lượt kiểm tra là **failed**. Ngược lại, nếu script in lỗi nhưng thoát `0` do shell trả exit code của lệnh cuối, Docker vẫn ghi nhận lượt probe thành công. Vì vậy **exit code là hợp đồng chính**, output chỉ hỗ trợ debug.

Một số lỗi thiết kế dễ gặp:

~~~sh
# KHÔNG NÊN: chỉ in "unready", nhưng lệnh echo có thể kết thúc với exit 0.
if ! curl -fsS http://127.0.0.1:8080/readyz; then
  echo "unready"
fi
~~~

Sửa theo hướng trả non-zero:

~~~sh
curl -fsS http://127.0.0.1:8080/readyz >/dev/null || exit 1
~~~

Tuy nhiên, kiểm tra `curl -f` chủ yếu dựa trên HTTP status (đặc biệt lỗi 4xx/5xx); nó không kiểm tra nội dung nghiệp vụ hoặc mọi trường hợp redirect. Với readiness quan trọng, dùng endpoint đặc tả rõ mã trạng thái và một probe xác minh đủ tín hiệu cần thiết.

## 3. Chọn interval, timeout, retries và start-period

Ví dụ:

~~~dockerfile
HEALTHCHECK --interval=10s --timeout=2s --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

| Tùy chọn | Vai trò | Lưu ý thiết kế |
| --- | --- | --- |
| `--interval=10s` | Khoảng cách lập lịch giữa các lượt kiểm tra theo cơ chế Docker | Quá ngắn dễ làm tăng tải/log; quá dài phát hiện chậm |
| `--timeout=2s` | Giới hạn thời gian tối đa cho **một lượt probe** | Nếu probe bị treo/hết hạn, được tính là lỗi |
| `--retries=3` | Số lượt lỗi liên tiếp cần đạt để chuyển sang `unhealthy` | Không phải số lần Docker tự chạy lại lệnh trong cùng probe |
| `--start-period=30s` | Khoảng ân hạn cho lỗi trong giai đoạn startup | Không giữ status `starting` mãi nếu probe đã thành công |

**Nguyên tắc định thời gian:** probe phải **nhanh và rẻ hơn đáng kể** so với `timeout`, đồng thời đủ thời gian thực hiện trong điều kiện máy đang chịu tải hợp lệ. Nếu endpoint thường mất hơn 2 giây khi hệ thống khỏe, `timeout=2s` sẽ gây false negative.

Các giá trị trên chỉ **minh họa**, không phải cấu hình chuẩn cho mọi service. API phản hồi trong vài mili giây và hệ thống batch phải xử lý artifact 10 GB có nhu cầu hoàn toàn khác nhau.

### 3.1. Hiểu chính xác start-period

`--start-period` cho phép các lần **probe thất bại** trong thời gian startup không làm tăng bộ đếm lỗi theo cách thông thường. Nhưng **nếu probe đã thành công trong start-period**, Docker có thể coi container đã bắt đầu phục vụ; các lỗi kế tiếp sẽ được đếm ngay cả khi vẫn còn trong khoảng thời gian đó.

Ví dụ:

~~~text
T+0s   Start container -> status starting
T+5s   Probe fails -> startup grace, chưa tăng ngưỡng unhealthy
T+10s  Probe succeeds -> status healthy (startup được coi đã thành công)
T+15s  Probe fails -> bắt đầu đếm lỗi liên tiếp
T+20s  Probe fails -> tiếp tục đếm
T+25s  Probe fails -> có thể chuyển unhealthy nếu retries=3
~~~

Lịch chính xác phụ thuộc `interval`, thời gian chạy probe, thời điểm container start và Engine, không nên coi sơ đồ là cron cố định từng giây.

**Sai lầm:** đặt `start-period=60s` rồi tin rằng container chắc chắn không thể `unhealthy` trước T+60s. Một probe thành công sớm có thể kết thúc logic ân hạn sớm hơn.

### 3.2. Thêm start-interval khi phiên bản hỗ trợ

Một số phiên bản Dockerfile frontend/Engine mới hỗ trợ `--start-interval` để điều chỉnh nhịp kiểm tra **trong start-period**, tách khỏi `--interval` khi hoạt động bình thường. Đây là tùy chọn có yêu cầu phiên bản; nếu môi trường báo không hỗ trợ, kiểm tra Docker/BuildKit/Dockerfile frontend đang chạy thay vì thêm tùy tiện.

Ví dụ cho môi trường **đã xác minh hỗ trợ**:

~~~dockerfile
# syntax=docker/dockerfile:1
HEALTHCHECK --interval=30s --start-period=40s --start-interval=5s \
  --timeout=3s --retries=3 CMD ["python", "/app/healthcheck.py"]
~~~

Không bắt buộc dùng `--start-interval` để có healthcheck đúng. Nếu không cần xử lý khác biệt startup/steady state, bốn tham số cơ bản thường đủ.

### 3.3. Không suy diễn thời gian unhealthy bằng một phép nhân cứng

“Ba retries nhân 10 giây luôn bằng chính xác 30 giây” là cách hiểu thiếu chính xác. Lịch probe chịu ảnh hưởng của thời gian thực thi mỗi lượt, khoảng startup, phiên bản và việc healthy thành công trước đó. Dùng `docker inspect .State.Health.Log`, `FailingStreak` và timestamp để đo thực tế.

### 3.4. Một healthcheck tệ cũng có thể gây sự cố

Nếu healthcheck chạy SQL scan lớn mỗi 2 giây, dùng `curl` không timeout hoặc phải spawn JVM mới trong mỗi lần kiểm tra, phép kiểm tra có thể:

- Làm tăng CPU/RAM/I/O và gây latency cho nghiệp vụ thật.
- Gây cạn connection pool khi service đã quá tải.
- Tạo nhiều log warning, khiến phát hiện sự cố khác khó hơn.
- Đánh dấu healthy/unhealthy dao động do chính probe gây tải.
- Gặp timeout giả khi container bị CPU throttling dù ứng dụng vẫn có thể phục vụ.

Thiết kế mặc định nên là **O(1) hoặc gần như hằng số**, không làm side effect nghiệp vụ, không thực hiện migration, không tạo record, không tải file lớn và không gọi hàng loạt dịch vụ ngoài mỗi vài giây.

## 4. Thiết kế phép kiểm tra theo khả năng phục vụ thực tế

Một healthcheck đáng tin cậy phải trả lời đúng câu hỏi: **instance này có thể phục vụ loại request mà hệ thống cần giao cho nó ngay lúc này không?** Cần làm rõ:

1. Ai sẽ **dùng** health status — người vận hành, Compose startup gating, dashboard hay một bộ điều phối bên ngoài?
2. Service thực sự cần **điều kiện tối thiểu nào** để phục vụ nghiệp vụ?
3. Nếu điều kiện tạm thời không đạt, instance nên bị **rút traffic** hay thực sự cần **restart**?
4. Mỗi lượt probe được phép tiêu thụ bao nhiêu CPU, I/O, connection và thời gian?
5. Những thông tin gì được phép xuất hiện trong log/response mà không làm lộ dữ liệu?

### 4.1. Ví dụ định nghĩa healthy theo loại dịch vụ

| Service | Kiểm tra quá nông | Kiểm tra phù hợp hơn | Điều cần tránh |
| --- | --- | --- | --- |
| HTTP API | Chỉ `ps` tìm PID | HTTP `/readyz` xác nhận router, config và thành phần thiết yếu đã sẵn sàng | Gọi các nghiệp vụ ghi dữ liệu trong mỗi probe |
| Reverse proxy | Process Nginx còn sống | Loopback request vào listener và route cục bộ đại diện | Phải gọi hàng chục upstream trên mỗi probe |
| Database | Kiểm tra port TCP mở | Cơ chế readiness/auth được nhà cung cấp hỗ trợ, cân nhắc chế độ primary/replica | Tạo/xóa bảng hoặc query nặng |
| Message broker | Chỉ có PID | API quản trị/health signal cho thấy node chấp nhận tác vụ phù hợp | Publish message thật vào queue production mỗi vài giây |
| Worker queue | Có tiến trình worker | Worker main loop còn tiến triển, có kết nối queue thiết yếu và không stuck | Restart khi queue tạm trống hoặc khi một job chạy lâu hợp lệ |
| Scheduled/batch job | Chưa thoát | Thường cần **exit code/job result**, không phải cứ HTTP healthcheck | Ép job ngắn thành daemon chỉ để có status healthy |
| Static web server | Process tồn tại | HTTP GET vào tài nguyên nội bộ nhỏ, trả status mong đợi | Gọi CDN ngoài để đánh giá sức khỏe server cục bộ |

**Không có một phép kiểm tra phổ quát:** đọc được `/healthz` chưa chắc thực hiện được giao dịch khách hàng; query database thành công cũng chưa chứng minh mọi API endpoint hoạt động. Thiết kế dựa trên **hợp đồng vận hành** của từng service.

### 4.2. Liveness có thể nông; readiness cần đúng dependency

Một HTTP API có thể định nghĩa:

~~~text
GET /healthz
  200 OK       event loop và HTTP handler còn phản hồi

GET /readyz
  200 OK       khởi tạo xong, có thể nhận request
  503          chưa hoàn tất startup hoặc dependency thiết yếu mất
~~~

Tuy nhiên, readiness **không nên** phụ thuộc mù quáng vào mọi dịch vụ bên ngoài. Nếu API có tính năng đọc cache cục bộ vẫn phục vụ được dù analytics service ngừng, đánh dấu toàn bộ API không ready vì analytics là làm quá mức và có thể gây cascade. Cần phân loại dependency:

- **Thiết yếu:** không có nó, các request mà instance nhận sẽ thất bại; cân nhắc phản ánh vào readiness.
- **Không thiết yếu:** có thể degraded nhưng vẫn có chức năng chính; nên báo qua metric riêng.
- **Dùng chung toàn hệ thống:** nếu tất cả replicas đều đánh dấu không ready khi một dependency toàn cục lỗi, có thể rút **toàn bộ** traffic và làm tình hình tệ hơn. Thiết kế khả năng degraded, cache/fallback và chính sách LB phù hợp.

### 4.3. Đừng dùng probe có side effect

Healthcheck **không phải test transaction tổng hợp đầy đủ**. Một phép GET vào `/readyz` thường phù hợp hơn gửi POST tạo đơn hàng, gửi mail hoặc thanh toán. Nếu cần kiểm tra end-to-end bằng một giao dịch giả, hãy chạy ở cơ chế monitoring riêng có sandbox/test account và cleanup được kiểm soát.

Tương tự, không đặt SQL migration, thao tác khóa bảng, chạy `npm install`, tải artifact, backup database hoặc thao tác xóa file vào `HEALTHCHECK`. Lệnh probe cần an toàn để chạy nhiều lần, có thể bị gọi đồng thời với những request nghiệp vụ và không phá trạng thái ứng dụng.

### 4.4. Kiểm tra qua 127.0.0.1 có ưu điểm gì?

Với một container HTTP service, gọi `http://127.0.0.1:PORT/readyz` từ lệnh HEALTHCHECK:

- Không cần publish host port, không cần dùng DNS tên service hoặc mạng bên ngoài.
- Thử listener và handler **bên trong chính container**.
- Có thể tách lỗi app không lắng nghe khỏi lỗi publish/NAT của host.

Nhưng đây **chỉ xác minh nội bộ**. Container có thể healthy qua `127.0.0.1` dù:

- Ứng dụng chỉ bind loopback nên **container khác không vào được** qua bridge.
- `docker run -p`/Compose `ports` sai, firewall chặn client ngoài.
- Reverse proxy route sai host/header/TLS, auth không hoạt động hoặc LB không thấy endpoint.

Vì vậy healthcheck nội bộ cần được bổ sung bằng **smoke test từ client thật hoặc network phù hợp** trong CI/CD và monitoring, không dùng làm bằng chứng duy nhất của khả năng truy cập bên ngoài.

### 4.5. Không để health endpoint làm lộ trạng thái nội bộ

Endpoint sức khỏe nên trả response ngắn, rõ mã trạng thái, ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ready
~~~

Khi chưa ready:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain

not ready
~~~

Không trả database password, DSN có credential, access token, environment variables, internal topology, stack trace hoặc danh sách IP của hệ thống qua một endpoint có thể bị truy cập công khai. Đừng dùng secret trong URL probe, vì lệnh healthcheck và output có thể xuất hiện trong Docker image config/inspect hoặc log.

Nếu health endpoint chỉ nên dùng nội bộ, có thể giới hạn listener, reverse proxy route hoặc quyền truy cập mạng; tránh lấy cớ “endpoint chỉ có health” để mở riêng một host port rộng ra Internet.

## 5. Điều gì xảy ra khi Docker đánh dấu unhealthy?

Một điểm thường bị hiểu sai: `HEALTHCHECK` **không tự restart container** khi status chuyển sang `unhealthy`.

~~~mermaid
flowchart TD
    A["PID 1 vẫn chạy"] --> B["Docker probe thất bại đủ retries"]
    B --> C["Health status = unhealthy"]
    C --> D["docker ps / inspect / events hiển thị trạng thái"]
    C -.-> E["Không tự biến thành container exit"]
    C -.-> F["Không tự kích hoạt restart policy do unhealthy"]
    G["PID 1 tự thoát / bị kill"] --> H["Container exited"]
    H --> I["Restart policy có thể được áp dụng theo cấu hình"]
~~~

`--restart=always`, `--restart=unless-stopped` hay restart policy Compose thường hoạt động dựa trên **vòng đời container/process**, không phải đơn thuần vì `Health.Status=unhealthy`. Một bộ giám sát/điều phối ngoài có thể phản ứng với health status theo chính sách riêng, nhưng không được **ngầm giả định** Docker Engine đang thực hiện hành động đó.

| Hiện tượng | Docker Engine thông thường | Hành động vận hành |
| --- | --- | --- |
| Container `running (healthy)` | PID 1 chạy và probe gần đây thành công | Tiếp tục quan sát chức năng |
| Container `running (unhealthy)` | PID 1 vẫn chạy, probe thất bại theo ngưỡng | Đọc health log, app log, dependency/resource |
| Container `exited` | PID 1 đã kết thúc | Điều tra exit code, signal, OOM và restart policy |
| Service chờ phụ thuộc healthy trong Compose | Compose có thể chờ trước khi start service phụ thuộc | Không đồng nghĩa Compose liên tục rút traffic hay restart khi dependency unhealthy về sau |

Nếu thấy một container restart cùng lúc với unhealthy, phải kiểm tra **ai** thực sự restart: ứng dụng tự thoát, OOM kill, operator, hệ thống giám sát, daemon policy hoặc orchestration ngoài Docker.

## 6. Lab tự chứa: HTTP API có startup và readiness thật

Lab dùng Python standard library để tránh cài thêm `curl` chỉ cho healthcheck. Endpoint `/readyz` sẽ trả `503` trong vài giây đầu khi ứng dụng đang khởi tạo và trả `200` khi sẵn sàng. Ta còn có một cờ thử nghiệm để **tạm chuyển về unready mà không kết thúc PID 1**, từ đó quan sát Docker health status.

Tạo thư mục:

~~~text
healthcheck-lab/
├── Dockerfile
├── app.py
├── healthcheck.py
└── .dockerignore
~~~

Không cần package manager hay mạng internet bên trong container để chạy probe. Docker vẫn có thể cần mạng để tải image `python:3.13-alpine` khi build lần đầu.

### 6.1. Viết app.py: tách healthz và readyz

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import time


STARTED_AT = time.monotonic()
STARTUP_SECONDS = 8.0
NOT_READY_FLAG = Path("/tmp/health-lab-unready")


def is_ready() -> bool:
    started = (time.monotonic() - STARTED_AT) >= STARTUP_SECONDS
    return started and not NOT_READY_FLAG.exists()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, content = 200, b"alive\n"
        elif self.path == "/readyz":
            status = 200 if is_ready() else 503
            content = b"ready\n" if status == 200 else b"not ready\n"
        elif self.path == "/hello":
            status = 200 if is_ready() else 503
            content = b"hello\n" if status == 200 else b"warming up\n"
        else:
            status, content = 404, b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    print("HTTP server starting on 0.0.0.0:8080", flush=True)
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.serve_forever()
~~~

Trong mô phỏng:

1. Tiến trình lắng nghe `0.0.0.0:8080` ngay sau khi khởi động.
2. `/healthz` trả 200 khi HTTP handler vẫn chạy.
3. `/readyz` trả 503 trong **khoảng 8 giây đầu** hoặc khi có file cờ `/tmp/health-lab-unready`.
4. `/hello` mô phỏng request nghiệp vụ: chỉ trả 200 khi `is_ready()` đúng.

Đây là **điều kiện khởi động được mô phỏng bằng đồng hồ**, không phải mô hình production. Với ứng dụng thật, `is_ready()` phải đo trạng thái thực (khởi tạo, connection pool cần thiết, khả năng xử lý request), không đơn giản `sleep 8` rồi kết luận khỏe.

### 6.2. Viết healthcheck.py: kiểm tra response và exit code

~~~python
import sys
import urllib.error
import urllib.request


URL = "http://127.0.0.1:8080/readyz"


def main() -> int:
    try:
        with urllib.request.urlopen(URL, timeout=1.0) as response:
            content = response.read(64)
            if response.status == 200 and content == b"ready\n":
                return 0
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        # Chỉ ghi loại lỗi. Không ghi token, cấu hình hay dữ liệu nhạy cảm.
        print("readiness failed:", type(error).__name__, file=sys.stderr)
        return 1

    print("readiness failed: unexpected response", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
~~~

**Đọc kỹ:**

- Dùng `urllib.request` thuộc Python stdlib, không phụ thuộc `curl`.
- Timeout request nội bộ 1 giây **nhỏ hơn** timeout Engine 2 giây, để probe có cơ hội tự trả lỗi rõ ràng.
- Kiểm tra cả HTTP status `200` và body đúng `ready\\n` theo hợp đồng lab.
- Trả exit code `0` khi healthy, `1` nếu HTTP 503, TCP refused, timeout hoặc response không hợp lệ.
- Không đưa credential vào URL. Output giới hạn vào **loại lỗi**, tránh tiết lộ thông tin nội bộ.

Trong `urllib.request.urlopen`, HTTP 503 thường tạo `HTTPError` (là một dạng `URLError`), và nhánh `except` trả code 1. Một số lỗi ngoại lệ khác trong chương trình thực tế cần được xử lý theo contract; nếu probe crash, Engine cũng sẽ ghi nhận failure, nhưng nên thiết kế lỗi có output ngắn và chẩn đoán được.

### 6.3. Dockerfile: HEALTHCHECK dùng đúng runtime

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

WORKDIR /app
COPY app.py healthcheck.py ./

# Port container do HTTP server bind, không tự publish lên host.
EXPOSE 8080

# Không cần cài curl hay một shell mới để chạy probe.
HEALTHCHECK --interval=5s --timeout=2s --start-period=15s --retries=3 \
    CMD ["python", "/app/healthcheck.py"]

# App và probe không cần root để bind port 8080 hay đọc cờ trong /tmp.
USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
~~~

Cả app và healthcheck dùng interpreter Python từ image runtime. `USER 10001:10001` là numeric UID/GID, không đòi hỏi tên người dùng trong `/etc/passwd` cho ví dụ này. Script Python và thư mục `/app` cần có quyền đọc từ user đó; với `COPY` của ví dụ, file thường được tạo với quyền đọc phù hợp.

Lệnh `HEALTHCHECK` không được thực thi trong quá trình `docker build`; nó được lưu trong metadata image và được Engine thực thi khi **container chạy**. Vì thế một bản build Dockerfile thành công không chứng minh endpoint healthy.

Tạo `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
dist/
build/
*.log
~~~

Không gửi secret, log hay file tạm vào build context. Trong dự án thực, các tệp cần cho build/test phải được giữ lại có chủ đích; `COPY` chọn lọc giúp giảm nguy cơ đưa nhầm nội dung vào image.

### 6.4. Build, chạy và xem trạng thái khởi động

Đứng trong thư mục `healthcheck-lab`:

~~~bash
docker build -t health-lab:1 .
docker image inspect --format '{{json .Config.Healthcheck}}' health-lab:1
docker run -d --name health-lab -p 127.0.0.1:18098:8080 health-lab:1
docker ps --filter name=health-lab
~~~

Nếu cổng host `18098` đã được một dịch vụ khác dùng, chọn một cổng cao khác còn trống và thay nó nhất quán trong các lệnh truy cập. Image đã build chỉ chứa **container port 8080**; ánh xạ host port là cấu hình của lần chạy.

Ngay sau `docker run`, `docker ps` có thể hiển thị `(health: starting)`. Qua các lượt probe, khi `/readyz` trả 200, trạng thái chuyển thành `healthy`. Thời gian thực tế phụ thuộc tốc độ khởi động, lịch probe và hệ thống. Không kỳ vọng chính xác T+8s đã xuất hiện healthy, vì Engine chưa chắc đã chạy probe tại đúng thời điểm đó.

Từ host:

~~~bash
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:18098/healthz
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:18098/readyz
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:18098/hello
~~~

Nếu gọi ngay lúc startup, có thể thấy `/healthz` trả 200 còn `/readyz` và `/hello` trả 503. Sau khi khởi tạo mô phỏng hoàn tất, `/readyz` và `/hello` trả 200. Điều này chứng minh **cổng TCP mở và HTTP handler sống chưa đủ để kết luận app ready**.

Trên Windows PowerShell 5.1, `curl` có thể là alias cho `Invoke-WebRequest`; dùng `curl.exe` để thực hiện cú pháp curl chuẩn. Các lệnh host chỉ áp dụng nếu Docker Engine/Backend publish loopback host theo môi trường đang điều khiển; với remote Docker context, `localhost` của laptop không phải localhost của remote host.

### 6.5. Đọc Health.Status, FailingStreak và các lượt probe

~~~bash
docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' health-lab
docker inspect --format '{{json .State.Health}}' health-lab
docker ps --filter name=health-lab --format "table {{.Names}}\t{{.Status}}"
~~~

Khi có `HEALTHCHECK` và container đã được Engine thực thi probe, cấu trúc `.State.Health` thường chứa:

~~~json
{
  "Status": "healthy",
  "FailingStreak": 0,
  "Log": [
    {
      "Start": "2026-01-01T00:00:00Z",
      "End": "2026-01-01T00:00:00Z",
      "ExitCode": 0,
      "Output": ""
    }
  ]
}
~~~

Đây là **minh họa cấu trúc**, không phải một kết quả thực tế đã chạy; timestamp, số lượng log entries và output phụ thuộc container. Docker giữ một số bản ghi kết quả healthcheck gần đây, không phải một hệ thống lưu trữ log lịch sử dài hạn. Không đưa dữ liệu bí mật ra `Output`.

Đọc riêng các trường thường dùng:

~~~bash
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' health-lab
docker inspect --format '{{if .State.Health}}{{.State.Health.FailingStreak}}{{end}}' health-lab
docker inspect --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' health-lab
docker logs --tail 30 health-lab
~~~

`docker logs` thường ghi stdout/stderr của **tiến trình ứng dụng chính** và các process có output gắn vào logging driver theo cách chạy, trong khi output của lệnh healthcheck được Engine lưu trong **Health.Log**. Vì thế `docker logs` và `docker inspect .State.Health.Log` cung cấp **hai loại bằng chứng bổ sung**, không thể thay thế nhau hoàn toàn.

### 6.6. Cố ý làm readiness thất bại nhưng giữ app running

Chỉ thực hiện với **container lab**:

~~~bash
docker exec health-lab sh -c 'touch /tmp/health-lab-unready'
docker exec health-lab python /app/healthcheck.py
docker inspect --format '{{json .State.Health}}' health-lab
~~~

Lệnh `python /app/healthcheck.py` lúc này dự kiến trả exit code `1`. Đây là **lượt kiểm tra thủ công**, không làm Docker Engine tự thay đổi FailingStreak theo cách một lượt probe được Engine lập lịch. Để quan sát trạng thái chính thức chuyển từ `healthy` sang `unhealthy`, cần để Engine chạy các lượt probe định kỳ và đạt ngưỡng `--retries=3`.

Trong khi đó:

~~~bash
docker ps --filter name=health-lab
curl -i http://127.0.0.1:18098/healthz
curl -i http://127.0.0.1:18098/readyz
~~~

Điều mong đợi:

- Container **vẫn Running** vì PID 1 không tự thoát.
- `/healthz` có thể vẫn trả 200 — app main loop hoạt động.
- `/readyz` trả 503, Engine dần ghi nhận các lượt probe lỗi và sau đủ ngưỡng có thể hiển thị `(unhealthy)`.
- Docker Engine **không tự restart container chỉ vì unhealthy**.

Nếu bật chế độ auto-restart hoặc có hệ điều phối riêng, hãy xem log và event để biết container thực sự có bị restart do nguyên nhân khác hay không; không suy từ health status đơn lẻ.

### 6.7. Phục hồi mà không recreate

~~~bash
docker exec health-lab sh -c 'rm -f /tmp/health-lab-unready'
docker exec health-lab python /app/healthcheck.py
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' health-lab
~~~

Một probe thủ công trả `0` chứng minh endpoint đã ready trở lại tại thời điểm kiểm tra. Status do Engine quản lý có thể vẫn `unhealthy` cho tới khi **lượt probe theo lịch của Engine** thành công; sau đó container có thể chuyển sang `healthy` mà không cần restart.

Đây là một tính chất quan trọng: transient dependency failure không nhất thiết cần khởi động lại process. Nên để ứng dụng có retry/backoff và khả năng phục hồi khi hợp lý.

### 6.8. Dọn đúng đối tượng thực hành

~~~bash
docker stop health-lab
docker rm health-lab
~~~

Lệnh trên không xóa image `health-lab:1`; nếu không còn cần, xóa **đúng tag image của lab** khi không có container tham chiếu:

~~~bash
docker image rm health-lab:1
~~~

Không chạy `docker system prune -a --volumes` để dọn một bài thực hành: nó có thể ảnh hưởng image, build cache và volumes của những dự án khác.

## 7. Docker Compose healthcheck và depends_on

Compose có thể khai báo healthcheck ở cấp service, ghi đè hoặc bổ sung hành vi từ image, đồng thời dùng `depends_on` để yêu cầu **phụ thuộc đạt healthy trong quá trình khởi động**.

### 7.1. Ví dụ Compose dùng lại Dockerfile của lab

Tạo `compose.yaml` ngay trong thư mục `healthcheck-lab`:

~~~yaml
services:
  api:
    build: .
    image: health-lab:compose
    ports:
      - "127.0.0.1:18098:8080"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      start_period: 15s
      retries: 3

  client:
    image: alpine:3.21
    command: ["sh", "-c", "wget -qO- http://api:8080/hello; sleep 120"]
    depends_on:
      api:
        condition: service_healthy
~~~

Giải thích:

- Compose build service `api` từ Dockerfile có healthcheck; block `healthcheck:` trong Compose **ghi đè cấu hình healthcheck tương ứng** của service theo Compose.
- `client` chờ API đạt `healthy` trước khi Compose khởi động service đó theo điều kiện `service_healthy`.
- Từ `client`, URL `http://api:8080/hello` dùng tên service và **container port 8080** trên default network của Compose, không cần dùng host port `18098`.
- `command` của client chỉ chạy một HTTP request rồi `sleep` để container có thể quan sát thêm; đó không phải ứng dụng production.

Chạy:

~~~bash
docker compose -p health-lab-compose config
docker compose -p health-lab-compose up -d --build
docker compose -p health-lab-compose ps
docker compose -p health-lab-compose logs --tail 50 api
docker compose -p health-lab-compose logs --tail 50 client
~~~

**Chú ý:** nếu bạn vừa làm Lab 6 và container `health-lab` vẫn đang publish port `18098`, Compose cũng sẽ cố publish cùng host port, dẫn tới **port conflict**. Hãy dừng/xóa container Lab 6 theo phần 6.8 trước khi chạy Compose, hoặc đổi host port của riêng Compose.

Khi API trở thành healthy, client có thể chạy và log ra `hello`. Nếu client bị lỗi sau khi bắt đầu, Compose không tự bảo đảm retry kết nối hoặc duy trì trạng thái ready của API trong tương lai. Đối với ứng dụng thật, client cần cơ chế retry/backoff, timeout, xử lý reconnect và kiểm tra dependency thích hợp.

### 7.2. depends_on: service_healthy không thay thế điều phối traffic lâu dài

Điều kiện `service_healthy` chủ yếu giúp **điều phối startup theo quan hệ phụ thuộc**. Nó không có nghĩa rằng:

- Docker Compose sẽ liên tục kiểm tra rồi **tự dừng client** khi API về sau unhealthy.
- Mọi request từ client sau khi start sẽ thành công.
- Khi API unhealthy, Compose tự tạo container API mới.
- Nếu một dependency toàn cục lỗi, các services khác chắc chắn sẽ được phục hồi bằng cách restart tất cả.

Đối với hạ tầng cần load balancing, rolling updates, service routing và automated recovery, phải thiết kế các thành phần điều phối và giám sát tương ứng. Docker Compose là công cụ mô tả/khởi tạo ứng dụng, không tự cung cấp đầy đủ mọi chính sách readiness/liveness của các platform orchestration khác.

### 7.3. CMD-SHELL trong Compose và lỗi quoting

Compose hỗ trợ:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "python /app/healthcheck.py"]
  interval: 10s
  timeout: 3s
  retries: 3
~~~

Khối trên là **biến thể thay thế** cho block `healthcheck:` của `api`, không thêm hai block `healthcheck` vào cùng service. Dùng `CMD-SHELL` khi bạn chủ động cần shell; với Python script đã có sẵn, `["CMD","python","/app/healthcheck.py"]` thường đơn giản, ít lỗi quoting hơn.

Ví dụ về healthcheck sai:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://localhost:8080/readyz | grep ready"]
~~~

Ngoài việc `curl` và `grep` có thể không được cài, pipeline còn có thể trả exit code không phản ánh chính xác lỗi của curl. Chỉ nên dùng khi đã bảo đảm shell, tool availability và logic exit status rõ ràng.

### 7.4. Override hoặc tắt healthcheck cần có lý do

Dockerfile có thể vô hiệu hóa healthcheck kế thừa từ base bằng:

~~~dockerfile
HEALTHCHECK NONE
~~~

Compose có thể có cấu hình vô hiệu healthcheck theo khả năng phiên bản:

~~~yaml
healthcheck:
  disable: true
~~~

Docker CLI cũng hỗ trợ các tùy chọn để override/disable healthcheck khi chạy container, tùy phiên bản và cấu hình. Chỉ dùng để chẩn đoán tạm hoặc khi chính sách ứng dụng thật sự không phù hợp với probe kế thừa; **không tắt healthcheck để che lỗi startup/readiness production**.

### 7.5. Dọn Compose lab

~~~bash
docker compose -p health-lab-compose down
~~~

Không dùng `down -v` khi chỉ dọn network và container, nhất là nếu file Compose thật có named volumes dữ liệu bền. Lab này không định nghĩa volume dữ liệu nhưng nguyên tắc vẫn quan trọng trong vận hành.

## 8. Những mẫu healthcheck phổ biến và giới hạn của chúng

### 8.1. HTTP API với curl

Nếu runtime image **đã có curl**:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD curl -fsS --max-time 2 http://127.0.0.1:8080/readyz >/dev/null || exit 1
~~~

Ở đây `--max-time 2` của curl ngắn hơn `--timeout=3s` của Docker; điều này giúp curl tự thoát với mã lỗi trước khi Engine phải chấm dứt lượt probe do timeout. Việc thêm `--max-time` không thay thế hoàn toàn timeout của Engine nếu chương trình gặp lỗi khác hoặc shell bị treo.

**Không thêm curl chỉ vì đã thấy mẫu này.** Với runtime image tối giản, có thể dùng binary check nội bộ, Python/Node interpreter đã sẵn có hoặc một endpoint được kiểm tra từ bên ngoài thay vì tăng kích thước, bề mặt tấn công và công việc vá gói runtime.

### 8.2. PostgreSQL với pg_isready

Image PostgreSQL phù hợp có thể cung cấp `pg_isready`, một tiện ích kiểm tra **server có sẵn sàng chấp nhận connection** theo ngữ nghĩa PostgreSQL. Ví dụ Compose dành cho service database **đã được cấu hình**:

~~~yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: "SET_VIA_SECURE_CONFIGURATION"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 30s
~~~

Đây là **đoạn minh họa cú pháp**, không phải cấu hình production: mật khẩu placeholder phải được **thay bằng cơ chế secret phù hợp**; không đưa mật khẩu thật vào file Compose version-controlled. Cú pháp `$${POSTGRES_USER}` trong Compose dùng để giữ ký hiệu `$` cho shell trong container tự mở rộng biến môi trường, thay vì Compose thay giá trị từ host trước.

`pg_isready` không phải kiểm thử giao dịch SQL của ứng dụng, không xác minh mọi role/schema/migration hay quyền đọc/ghi. Nếu ứng dụng yêu cầu một bước migration riêng để nhận request, readiness của ứng dụng vẫn phải phản ánh khả năng phục vụ thực tế.

Đối với database production, theo dõi thêm replication lag, disk pressure, backup, locking và khả năng truy vấn theo từng vai trò. Đừng bắt healthcheck ghi vào bảng khách hàng hoặc thực hiện truy vấn nặng.

### 8.3. Node.js: dùng interpreter đang có thay vì thêm curl

Nếu image đã chạy Node.js và ứng dụng có endpoint readiness, có thể tạo một chương trình probe bằng Node chuẩn. Ví dụ **một file riêng** `healthcheck.mjs`:

~~~javascript
const controller = new AbortController();
const deadline = setTimeout(() => controller.abort(), 1500);

try {
  const response = await fetch("http://127.0.0.1:3000/readyz", {
    signal: controller.signal
  });
  if (!response.ok) process.exitCode = 1;
} catch {
  process.exitCode = 1;
} finally {
  clearTimeout(deadline);
}
~~~

Khi Dockerfile đã copy file probe:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD ["node", "/app/healthcheck.mjs"]
~~~

Ví dụ giả định Node runtime hỗ trợ `fetch` và `AbortController` phù hợp; ứng dụng đã có `/readyz` tại container port `3000`. Không chạy nguyên mẫu trong một image thiếu Node hoặc không có endpoint này. Dùng file riêng có thể dễ kiểm thử hơn chuỗi `node -e` dài và nhiều lớp escaping.

**Quan trọng:** nếu một ứng dụng Node đang bị CPU starvation, việc spawn thêm một process Node cho probe cũng tiêu thụ tài nguyên. Phải đo overhead thực tế trước khi chọn khoảng probe rất ngắn.

### 8.4. Go static/scratch: có thể dùng một binary probe

Image `scratch` không có `sh`, `curl` hoặc `wget`. Một ứng dụng Go có thể:

- Expose HTTP `/readyz`; dùng một **binary probe riêng** được build trong stage builder và `COPY --from` sang runtime.
- Hoặc hỗ trợ subcommand `/server healthcheck` để cùng executable thực hiện request loopback ngắn, trả exit code `0`/`1`.
- Hoặc để hệ thống điều phối/monitor kiểm tra endpoint từ ngoài container, nếu cơ chế đó phù hợp với môi trường và không cần Docker HEALTHCHECK nội bộ.

Ví dụ **chỉ mô tả command** của ứng dụng đã hỗ trợ subcommand:

~~~dockerfile
FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD ["/server", "healthcheck"]
ENTRYPOINT ["/server"]
~~~

Đoạn này **không phải Dockerfile độc lập**: stage `build` và logic subcommand `healthcheck` cần được cung cấp. Không giả định một binary web server bất kỳ sẽ hiểu lệnh `healthcheck`. Vì healthcheck spawn một process mới, subcommand phải biết kết nối tới PID 1, chứ không chỉ in `ok` vô điều kiện rồi trả 0.

### 8.5. Đối với worker/batch: HTTP không phải lúc nào cũng hợp lý

Một worker nhận jobs từ queue có thể không phục vụ HTTP. Có thể thiết kế heartbeat nội bộ hoặc file timestamp được cập nhật **bởi vòng xử lý thực tế**, rồi probe kiểm tra tính mới của heartbeat. Cần phân biệt:

- Worker không có job: **có thể vẫn healthy**, vì queue trống là trạng thái bình thường.
- Worker đang chạy job hợp lệ mất 20 phút: **không nhất thiết unhealthy** chỉ vì không cập nhật dấu hiệu hoàn thành job.
- Worker event loop bị deadlock: heartbeat không còn tiến triển và có thể đáng báo unhealthy.
- Queue tạm mất: worker còn sống, có khả năng retry; tùy hợp đồng readiness mà có thể chưa ready để xử lý công việc mới.

Heartbeat có thể cần đồng hồ monotonic, thời gian cập nhật phù hợp và quy trình xóa/reset khi process restart. **Đừng chỉ kiểm tra file tồn tại**: một heartbeat stale từ phiên process trước có thể khiến một worker chết logic vẫn bị báo healthy.

Nếu chương trình là một **job chạy xong rồi thoát**, dùng exit code, job status và logging của scheduler thường phù hợp hơn việc biến job thành daemon chỉ để dùng `HEALTHCHECK`.

## 9. Những sai lầm phổ biến

| Sai lầm | Vì sao gây hại | Cách sửa |
| --- | --- | --- |
| Dùng `pgrep` tìm PID mà không kiểm tra khả năng phục vụ | Process tồn tại nhưng không trả request | Kiểm tra API/worker heartbeat thực chất |
| Kiểm tra cổng TCP nhưng app chưa ready | Socket mở trước khi init dependency xong | Dùng readiness endpoint phản ánh trạng thái cần thiết |
| Probe một URL ngoài Internet mỗi 5 giây | Network ngoài lỗi làm tất cả replicas unhealthy | Kiểm tra local readiness; monitor third-party riêng |
| Dùng `curl` trong `scratch` | Executable không tồn tại, mọi probe thất bại | Dùng executable có sẵn/probe binary riêng |
| Dùng `CMD-SHELL` nhưng image thiếu shell | Docker không chạy được shell expression | Dùng exec form |
| Health script in `failure` nhưng exit 0 | Engine ghi healthy sai | Đảm bảo return code đúng theo contract |
| Endpoint báo 200 cho cả trường hợp không ready | False positive | Trả 503 hoặc code khác không thành công khi unready |
| Health endpoint tạo dữ liệu hoặc query nặng | Probe gây side effect/overload | Thiết kế nhẹ, idempotent |
| `--timeout` quá ngắn | Lỗi giả khi tài nguyên căng nhẹ | Đo độ trễ hợp lệ của probe, chọn headroom |
| `--start-period` quá dài | Startup lỗi thật bị che lâu | Dựa trên khởi động thực tế, có upper bound |
| `--retries=1` với dependency chập chờn | Flapping, cảnh báo liên tục | Hysteresis bằng retries/interval và ứng dụng retry |
| Cho rằng `unhealthy` tự restart | Không có recovery như mong đợi | Thiết kế monitoring/recovery/orchestration riêng |
| Cho rằng Compose `depends_on` giữ readiness mãi | Sau startup dependency vẫn có thể lỗi | Client tự retry, observability và traffic management |
| Log token/cookie trong Health.Log | Secret bị lộ qua inspect/API | Không dùng secret trong command/URL/output |
| Healthcheck chỉ gọi localhost dù app chỉ bind loopback | Container healthy nhưng bên ngoài không kết nối được | Smoke test từ network/client thật |
| Thay đổi image mà không kiểm tra inherited healthcheck | Probe cũ gọi port/path sai | Inspect Config.Healthcheck và override có chủ đích |
| Dùng readiness như liveness để restart trên dependency outage | Có thể làm toàn bộ fleet restart lặp lại | Tách mục tiêu probe và chính sách hành động |

### 9.1. Không thể chỉ nhìn docker ps để giải thích nguyên nhân

Ví dụ:

~~~text
health-lab   Up 2 minutes (unhealthy)
~~~

Thông tin này không chỉ ra **tại sao** probe lỗi. Các bước tiếp theo:

~~~bash
docker inspect --format '{{json .State.Health}}' health-lab
docker logs --timestamps --tail 100 health-lab
docker inspect --format '{{json .Config.Healthcheck}}' health-lab
~~~

Nếu `ExitCode=127` trong một số trường hợp, có thể executable/shell lệnh probe không tồn tại; nếu probe HTTP báo refused, xem listener và port; nếu HTTP 503, xem readiness state. Phải đọc **log và cấu hình cụ thể** thay vì đoán từ con số.

### 9.2. Flapping: healthy ↔ unhealthy liên tục

Một service dao động giữa healthy và unhealthy có thể do:

1. Probe quá nhạy: `timeout` ngắn hơn độ trễ bình thường.
2. Dependency chập chờn nhưng ứng dụng vẫn phục vụ được nhiều chức năng.
3. CPU throttling, memory pressure hoặc GC pause khiến probe trễ.
4. Request healthcheck tranh chấp connection pool với tải nghiệp vụ.
5. Một lần probe thành công sớm trong start-period, rồi những lần sau thất bại.
6. Reverse proxy hoặc DNS/path probe trỏ tới endpoint không ổn định.

Chẩn đoán bằng timestamp của `Health.Log`, response time và log ứng dụng; xem thêm `docker stats`, OOM, giới hạn CPU/RAM và telemetry. **Không sửa bằng cách đặt timeout vô hạn**; thay vào đó điều chỉnh phù hợp sau khi đã xác định loại lỗi và chi phí false positive/false negative.

## 10. Quy trình chẩn đoán khi healthcheck không đạt

~~~mermaid
flowchart TD
    A["docker ps: unhealthy"] --> B["docker inspect: .Config.Healthcheck + .State.Health"]
    B --> C{"Lệnh có thực thi được?"}
    C -->|Không| D["Thiếu executable/shell, sai path/permission/quoting"]
    C -->|Có| E{"Probe kết nối được tới ứng dụng?"}
    E -->|Không| F["Sai port, bind address, chưa listen, process crash"]
    E -->|Có| G{"Response đáp ứng contract?"}
    G -->|Không| H["503/not ready, body sai, dependency, auth/TLS"]
    G -->|Có| I["Xem timeout, latency, resource contention"]
    D --> J["Sửa Dockerfile/probe"]
    F --> J
    H --> K["Sửa điều kiện readiness hoặc lỗi ứng dụng"]
    I --> L["Đo, điều chỉnh thời gian/ngưỡng"]
~~~

### 10.1. Kiểm tra lệnh probe có trong container hay không

Đọc `Config.Healthcheck` của image/container, rồi kiểm tra:

- Exec form có sử dụng **đường dẫn và tên executable đúng** không?
- Image runtime có interpreter như `python`/`node` không?
- Shell form có `/bin/sh` hoặc shell tương ứng không?
- Script có quyền đọc/execute và line endings phù hợp không?
- `WORKDIR`/`USER` có làm đường dẫn hoặc quyền file thay đổi không?
- Có **biến môi trường** nào bị expansion sai giữa Dockerfile và Compose không?

Một healthcheck thực thi không được thường lỗi từ **probe**, chưa chắc application bị lỗi. Nhưng không tắt healthcheck ngay; sửa script/command để quan sát đúng.

### 10.2. Phân biệt lỗi mạng với lỗi readiness

Nếu probe gọi `127.0.0.1:8080`:

| Kết quả | Lớp vấn đề cần xem |
| --- | --- |
| `Connection refused` | App chưa listen, sai port hoặc bind interface |
| Timeout TCP connect | Network namespace/proxy/routing bất thường, tài nguyên |
| HTTP `404` | Path `/readyz` chưa được triển khai hoặc reverse proxy route sai |
| HTTP `503` | Endpoint hoạt động nhưng ứng dụng công bố **chưa ready** |
| HTTP `200` nhưng body khác contract | Probe/app mismatch, contract thay đổi |
| TLS certificate error | URL HTTPS/SNI/CA trust không phù hợp |
| Program exit 0 dù HTTP fail | Exit status bug trong probe |
| Probe bị kill do timeout | Command treo, latency cao hoặc tài nguyên thiếu |

Với **endpoint loopback**, không cần publish port ra host để healthcheck hoạt động. Nếu muốn test host networking, dùng phép thử **bổ sung** từ host/client. Đừng bỏ `127.0.0.1` trong command và thay bằng host public domain khi chưa có lý do, vì dễ thêm proxy/network dependency không cần thiết.

### 10.3. Quan sát tài nguyên và giới hạn container

~~~bash
docker stats --no-stream
docker inspect --format '{{.State.Status}} {{.State.OOMKilled}} {{.State.ExitCode}}' health-lab
docker inspect --format '{{json .State.Health.Log}}' health-lab
~~~

Nếu container bị OOM killed và thoát, đó là lỗi vòng đời PID 1; nếu `running` nhưng probe timeout vì CPU contention, đó là lỗi thời gian/thực thi probe. Hai trường hợp đều có thể đi cùng resource pressure nhưng cách khắc phục khác nhau.

Đo **thời gian thực tế** của endpoint và xem logs/metrics trước khi tăng memory/CPU hoặc nới deadline. Với database, kiểm tra disk I/O và connection saturation; với JVM/Node, xem GC/event loop; với Python, xem thread/process pool và các dependency đang chờ.

### 10.4. Kiểm tra lịch thay đổi cấu hình

Nếu sau một bản image mới cả fleet trở thành unhealthy, xem:

- Dockerfile hoặc base image có thay đổi **HEALTHCHECK kế thừa** không?
- Endpoint có đổi từ `/health` sang `/readyz` hoặc đổi port?
- Runtime image đã bỏ `curl`/`sh` mà probe vẫn gọi?
- Image đổi sang non-root khiến script không đọc được file/path?
- Timeout/retries/start-period có giảm quá mạnh?
- Healthcheck đang được Compose override bởi một cấu hình cũ?
- Dependency migration chưa hoàn tất khiến startup vượt thời gian thiết kế?

Đây là lý do kiểm thử **image cuối** trước khi publish, không chỉ chạy unit tests ở builder stage.

## 11. Kiểm thử và triển khai healthcheck qua CI/CD

Một phép kiểm tra chỉ hữu ích nếu **đã được thử nghiệm với tình huống thành công lẫn thất bại**. Ví dụ:

~~~mermaid
flowchart TD
    A["Build runtime image"] --> B["Run container"]
    B --> C["Probe starting: chưa ready"]
    C --> D["Probe healthy sau init"]
    D --> E["Giả lập dependency/unready"]
    E --> F["Probe unhealthy nhưng PID còn running"]
    F --> G["Khôi phục dependency"]
    G --> H["Probe healthy trở lại"]
    H --> I["Smoke test từ client/network thật"]
~~~

Đối với bài lab Python, các bước này có thể quan sát qua `/healthz`, `/readyz` và `/tmp/health-lab-unready`. Trong pipeline production, **không** tạo/xóa file cờ theo cách tùy tiện; thay bằng fixture/test environment kiểm soát được để giả lập backend unavailable hoặc read-only.

### 11.1. Kiểm tra ba kịch bản tối thiểu

| Kịch bản | Kỳ vọng | Vì sao quan trọng |
| --- | --- | --- |
| Startup chưa hoàn tất | `starting`/HTTP 503, sau đó healthy | Tránh đưa traffic vào instance chưa ready |
| Thành phần thiết yếu hỏng tạm thời | Unhealthy sau ngưỡng lỗi nhưng PID 1 có thể vẫn sống | Không nhầm dependency outage với process exit |
| Dependency phục hồi | Healthy trở lại sau probe thành công | Chứng minh app có khả năng tự phục hồi |

Thêm các phép thử: cổng sai, URL sai, executable bị thiếu, CPU bị giới hạn, nhiều replicas và network segmentation. Kiểm tra rằng health endpoint không tiết lộ secrets qua response hoặc `Health.Log`.

### 11.2. Tránh kiểm tra quá rộng gây cascading failures

Giả sử 20 replicas cùng gọi database trong mỗi probe:

~~~text
Mỗi replica: 1 probe mỗi 2 giây
20 replicas: 10 probes/giây, chưa kể business traffic
~~~

Nếu các probe phải mở kết nối mới, thực hiện query nặng và timeout sau 5 giây, khi database chậm chúng có thể chiếm tài nguyên bổ sung. Một dependency chung có thể làm **tất cả replicas** unhealthy cùng lúc, khiến load balancer không còn endpoint ready.

Thiết kế thay thế:

- Kiểm tra trạng thái connection pool **đã có**, không mở nhiều kết nối mới nếu không cần.
- Cache kết quả dependency check trong một khoảng hợp lý, tách probe nhanh khỏi kiểm tra sâu định kỳ.
- Cho phép degraded mode khi chức năng cốt lõi vẫn phục vụ được.
- Đo chi phí probe theo fleet, đặc biệt khi scale nhiều replicas.
- Thiết kế hành vi khi **không còn instance nào ready** để không tạo một vòng restart/cascade không kiểm soát.

### 11.3. Readiness không phải điều kiện duy nhất để publish image

Một image báo healthy vẫn có thể:

- Mang dependency có lỗ hổng, secret bị bake vào layer hoặc cấu hình TLS yếu.
- Thiếu quyền truy cập ở endpoint nghiệp vụ vì healthcheck không cần auth.
- Gặp lỗi trên kiến trúc khác (`amd64` so với `arm64`) dù build multi-platform thành công.
- Thất bại khi traffic đi qua reverse proxy/Compose network/firewall thay vì loopback.
- Làm hỏng dữ liệu khi migration, dù `/readyz` báo 200.

Vì vậy healthcheck kết hợp với unit/integration tests, security scanning, kiểm tra build artifact, thử TLS/authentication, đo tài nguyên và rollout/rollback theo chính sách. Đây là **tín hiệu vận hành**, không phải chứng nhận chất lượng hay bảo mật toàn diện.

### 11.4. Thay đổi healthcheck và khả năng tương thích

Khi thay Dockerfile:

1. Xác nhận runtime vẫn có executable/shell cần cho probe.
2. Xác nhận path/port của endpoint không đổi ngoài ý muốn.
3. So sánh `Config.Healthcheck` của image cũ/mới qua `docker image inspect`.
4. Chạy smoke test và giả lập unready trên **image cuối**, kể cả non-root runtime.
5. Với Compose, chạy `docker compose config` để xem healthcheck và `depends_on` thực tế sau khi merge/interpolate.
6. Giữ log/metrics đủ để biết một deploy chuyển healthy muộn hay health flapping.
7. Chỉ mở traffic khi tiêu chí readiness và các phép kiểm tra bảo mật phù hợp đều đạt.

Không tự đổi service port hoặc publish thêm cổng trên host chỉ để một healthcheck trong container gọi được localhost.

## 12. Câu hỏi thực hành và tiêu chí hoàn thành

### Bài A — Thiết kế endpoint có ý nghĩa

Một API xử lý đơn hàng phải nạp schema và kết nối cơ sở dữ liệu trước khi nhận request, nhưng vẫn có thể trả HTTP `200` ở `/healthz` trong suốt startup.

1. Định nghĩa cụ thể khi nào `/readyz` trả 200, khi nào trả 503.
2. Giải thích vì sao chỉ mở port `8080` chưa đủ chứng minh ứng dụng nhận đơn được.
3. Với analytics service không thiết yếu, có nên làm `/readyz` thất bại khi analytics ngừng không? Nêu điều kiện.
4. Mô tả cách tránh gọi truy vấn nặng mỗi 5 giây.
5. Nêu hai loại thông tin nhạy cảm không được trả ra health endpoint.

### Bài B — Thử HEALTHCHECK theo đúng exit code

1. Tạo ba file `app.py`, `healthcheck.py` và `Dockerfile` như phần 6.
2. Build `health-lab:1` và chạy container publish vào `127.0.0.1:18098` trên host.
3. Gọi `/healthz` và `/readyz` trong giai đoạn đầu; ghi nhận điểm khác nhau.
4. Dùng `docker inspect` để đọc `Health.Status`, `FailingStreak` và các probe logs.
5. Tạo file `/tmp/health-lab-unready`; xác nhận process vẫn chạy trong khi `/readyz` trả 503.
6. Xóa file cờ; xác nhận instance có thể trở lại healthy mà không recreate container.

**Câu hỏi:** việc tự chạy `docker exec health-lab python /app/healthcheck.py` có lập tức cập nhật FailingStreak của Docker Engine không? Vì sao?

### Bài C — Sửa một Dockerfile sai

Cho Dockerfile:

~~~dockerfile
FROM python:3.13-alpine
COPY app.py /app.py
HEALTHCHECK --interval=1s --timeout=100ms --retries=1 CMD curl http://127.0.0.1:8080/
CMD ["python", "/app.py"]
~~~

Hãy tìm ít nhất năm nguy cơ: image có chắc có `curl` không, endpoint `/` có đo readiness hay chỉ trả HTML, timeout 100ms quá ngắn không, interval 1s có gây tải không, và một lần lỗi có nên chuyển ngay unhealthy không? Đề xuất một cấu hình có probe script trả exit code rõ ràng và `start-period` hợp lý.

### Bài D — Compose phụ thuộc service_healthy

1. Chạy ví dụ Compose `api`/`client` của phần 7 sau khi dọn container standalone đang dùng host port.
2. Quan sát thứ tự và log startup; xác nhận client gọi `http://api:8080/hello` bằng **service name** và container port.
3. Giải thích tại sao `depends_on: condition: service_healthy` không buộc Compose tự restart client nếu API về sau unhealthy.
4. Mô tả chiến lược retry/backoff cho client và cách tránh restart storm.
5. Phân biệt logic chọn service ready với restart policy khi PID 1 thực sự exited.

### Bài E — Chẩn đoán ba sự cố

| Tình huống | Phân tích cần trình bày |
| --- | --- |
| Container `running (unhealthy)`, probe báo `curl: not found` | Vì sao lỗi nằm ở executable probe chứ chưa đủ kết luận app chết? |
| `/healthz` trả 200 nhưng `/readyz` trả 503, database đang bảo trì | Có nên restart ngay PID 1? Liveness và readiness khác nhau thế nào? |
| Container healthy ở localhost nhưng client trên bridge báo `Connection refused` | Có thể app chỉ bind `127.0.0.1` trong container? Cần thử từ đúng network nào? |

Với mỗi ca, nêu lệnh `docker inspect`/`docker logs` và một phép thử network/HTTP thích hợp. Tránh sửa bằng cách vô hiệu healthcheck hoặc mở rộng port ra Internet.

### Bài F — Bảo mật và khả năng mở rộng

Giả sử 100 replicas cùng kiểm tra database bằng query lớn sau mỗi 2 giây. Đề xuất cách:

- Giảm tải probe và chi phí kết nối.
- Phân biệt dependency thiết yếu và không thiết yếu.
- Tránh việc một outage toàn cục làm rút toàn bộ endpoints sẵn sàng.
- Ngăn output healthcheck chứa token/DSN/password.
- Đo ảnh hưởng CPU/RAM và kiểm tra readiness qua đúng đường truy cập ở môi trường triển khai.

### Tiêu chí hoàn thành

Bạn đạt yêu cầu khi giải thích được `running` khác `healthy`, thiết kế một readiness endpoint phản ánh chức năng thực tế, viết `HEALTHCHECK` trả đúng exit code với tham số phù hợp, đọc được `Health.Log`, tái hiện và phục hồi trạng thái unhealthy, hiểu giới hạn của `depends_on`/restart policy và không biến healthcheck thành thao tác nặng hoặc nguồn lộ dữ liệu.

## 13. Checklist review HEALTHCHECK trước khi phát hành

| Câu hỏi | Câu trả lời cần có trước khi dùng |
| --- | --- |
| Healthy nghĩa là gì? | Hợp đồng readiness/liveness rõ, gắn với mục đích sử dụng |
| Probe chạy ở đâu? | Bên trong container hay monitor ngoài; đúng network/port |
| Probe dùng executable nào? | Có thực sự tồn tại ở **runtime image** không? |
| Probe có side effect? | Không gây tác vụ nghiệp vụ, thay đổi dữ liệu hoặc làm tăng tải lớn |
| Exit code có đúng? | 0 thành công, 1 thất bại; không ngầm nuốt lỗi |
| Timeout hợp lý? | Probe kết thúc nhanh cả khi thất bại, có giới hạn rõ |
| Startup có ân hạn? | `start-period` phù hợp và hiểu success có thể kết thúc grace |
| Retries có hysteresis? | Tránh flapping nhưng không che lỗi quá lâu |
| Có leak secret không? | Không trong command, URL, HTTP body, stdout/stderr |
| PID 1 thoát hay chỉ unhealthy? | Recovery/restart action được thiết kế riêng |
| Compose dùng service_healthy? | Chỉ startup gating, client vẫn cần retry |
| Có thử unhealthy → healthy? | Có phép test mô phỏng lỗi/khôi phục |
| Có đo tải không? | CPU, memory, connection pool, log volume dưới tải |
| Có test network thật không? | Có smoke test ngoài loopback khi cần publish |

**Kết luận:** HEALTHCHECK không phải “lệnh ping cho có”. Nó là một **hợp đồng vận hành có thể thực thi**: định nghĩa ứng dụng có thể phục vụ gì, kiểm tra vừa đủ với chi phí thấp, phản ánh bằng exit code và cung cấp bằng chứng khi không đạt. Khi kết hợp đúng với Dockerfile, BuildKit, Docker Engine, Compose, tài nguyên và quan sát hệ thống, healthcheck giúp giảm lỗi khởi động và hỗ trợ rollout — nhưng không thay thế thiết kế retry, bảo mật, backup hay quản lý vòng đời container.

### Tài liệu tham khảo

- [Dockerfile reference: HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [Docker: Container healthchecks](https://docs.docker.com/engine/containers/run/#healthchecks)
- [Docker Compose file: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Compose file: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose: Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)




