# Đọc kết quả healthcheck và lịch sử kiểm tra sức khỏe

## 1. Mục tiêu và phạm vi

Container ở trạng thái running chỉ cho biết tiến trình chính vẫn đang chạy. Điều đó chưa chứng minh ứng dụng đã khởi tạo xong, kết nối được database, phục vụ request hoặc xử lý được công việc. Docker cung cấp **healthcheck** để chạy một phép kiểm tra định kỳ bên trong container và ghi nhận trạng thái sức khỏe của workload.

Khi điều tra sự cố, người vận hành cần đọc cả trạng thái hiện tại lẫn lịch sử lần kiểm tra: lần gần nhất chạy lúc nào, mất bao lâu, trả mã thoát nào và xuất thông báo gì. Một trạng thái unhealthy là tín hiệu cần điều tra; nó không tự giải thích nguyên nhân và cũng không đồng nghĩa tiến trình container đã dừng.

Bài học thuộc chương **Quan sát trạng thái, log và dấu vết vận hành** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Healthcheck cung cấp tín hiệu vận hành để nhận biết ứng dụng có đáp ứng điều kiện kiểm tra được định nghĩa hay không.

Sau bài học, người học có thể:

- Phân biệt trạng thái running của container với trạng thái healthy của ứng dụng.
- Đọc State.Health.Status, FailingStreak và Log từ docker inspect.
- Hiểu mã thoát của healthcheck và cách Docker chuyển trạng thái.
- Đọc lịch sử kiểm tra, thời điểm bắt đầu/kết thúc, thời lượng và output.
- Đối chiếu health status với log ứng dụng, restart count và Docker events.
- Đánh giá interval, timeout, retries và start_period.
- Nhận diện healthcheck sai, quá tốn tài nguyên hoặc làm lộ thông tin nhạy cảm.
- Phân biệt healthcheck với restart policy, readiness và liveness của hệ điều phối.

## 2. Healthcheck là gì?

### 2.1. Phép kiểm tra sức khỏe do container khai báo

Healthcheck là một lệnh được Docker chạy định kỳ trong môi trường container. Lệnh trả về mã thoát để Docker xác định lần kiểm tra thành công hay thất bại.

Ví dụ, một web service lắng nghe cổng 8080 có thể khai báo:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD ["curl", "-f", "http://localhost:8080/health"]
~~~

Lệnh gọi endpoint /health từ bên trong container. Nếu endpoint trả HTTP status thành công và curl thoát với mã 0, lần kiểm tra được xem là thành công.

Healthcheck cần kiểm tra một điều kiện có ý nghĩa với ứng dụng. Chỉ kiểm tra process tồn tại hoặc port đang mở có thể bỏ sót lỗi quan trọng, chẳng hạn ứng dụng không kết nối được database hoặc không thể xử lý request.

### 2.2. Ai thực thi healthcheck?

Docker Engine yêu cầu runtime chạy lệnh kiểm tra bên trong container. Lệnh sử dụng filesystem, network namespace, user và các giới hạn tài nguyên của container theo cấu hình runtime.

Vì vậy:

- localhost trong healthcheck là loopback của container, không phải máy host.
- Lệnh cần thiết phải tồn tại trong image hoặc môi trường container.
- Healthcheck chịu ảnh hưởng của CPU, memory, PID và các giới hạn khác.
- Nếu container thiếu shell, không thể giả định dạng CMD-SHELL sẽ hoạt động.
- Lệnh kiểm tra có thể thất bại do chính công cụ probe bị lỗi, ngay cả khi ứng dụng vẫn đang phục vụ.

Với image tối giản hoặc distroless, nên dùng một binary probe có sẵn trong image hoặc thiết kế endpoint kiểm tra phù hợp. Không nên thêm một bộ công cụ lớn chỉ để thực hiện healthcheck nếu có cách nhẹ hơn.

### 2.3. Healthcheck kiểm tra điều gì?

Một phép kiểm tra có thể xác nhận một hoặc nhiều điều kiện:

| Kiểu kiểm tra | Ví dụ | Giới hạn |
|---|---|---|
| Process | Tiến trình chính còn tồn tại | Process sống nhưng có thể treo |
| TCP | Có thể mở kết nối đến cổng ứng dụng | Port mở không chứng minh request xử lý được |
| HTTP | Endpoint nội bộ trả mã thành công | Endpoint có thể chưa kiểm tra dependency quan trọng |
| Dependency | Kết nối được database hoặc broker | Có thể tăng tải nếu chạy quá thường xuyên |
| Business readiness | Ứng dụng đã nạp cấu hình và sẵn sàng nhận việc | Cần thiết kế probe ngắn, ổn định và không gây side effect |

Chọn phép kiểm tra dựa trên câu hỏi vận hành cần trả lời. Một endpoint health/live có thể chỉ xác nhận tiến trình còn hoạt động; endpoint health/ready có thể xác nhận ứng dụng sẵn sàng nhận traffic. Docker chỉ ghi nhận kết quả của lệnh đã cấu hình, không tự hiểu ý nghĩa nghiệp vụ của endpoint.

## 3. Ba trạng thái health

Docker sử dụng ba trạng thái sức khỏe chính:

- **starting:** container đang trong giai đoạn khởi động và chưa có đủ kết quả để được đánh dấu healthy. Docker tiếp tục chạy healthcheck theo lịch.
- **healthy:** lần kiểm tra gần nhất thành công. Container vẫn phải tiếp tục được kiểm tra định kỳ.
- **unhealthy:** có đủ số lần kiểm tra thất bại liên tiếp theo cấu hình retries. Container có thể vẫn ở trạng thái running.

### 3.1. starting

Sau khi container bắt đầu chạy, health status thường là starting cho đến khi có lần kiểm tra thành công hoặc số lần thất bại được tính đạt ngưỡng. Trong start_period, các lần thất bại trước lần probe thành công đầu tiên không làm tăng bộ đếm thất bại dùng để chuyển sang unhealthy. Giai đoạn khởi động cho phép ứng dụng có thời gian thực hiện migration, nạp dữ liệu hoặc khởi tạo dependency.

start_period định nghĩa khoảng thời gian khởi động mà các lần thất bại được xử lý đặc biệt. Nếu một lần kiểm tra thành công trong giai đoạn này, Docker xem container đã vượt qua giai đoạn khởi động; các lần thất bại tiếp theo sẽ được tính vào FailingStreak, kể cả khi thời gian start_period chưa kết thúc.

### 3.2. healthy

Khi một lần kiểm tra trả mã 0, trạng thái chuyển sang healthy. Bộ đếm thất bại liên tiếp được đặt lại. Những lần kiểm tra sau vẫn tiếp tục chạy; healthy không phải trạng thái vĩnh viễn.

Nếu lần kiểm tra tiếp theo thất bại, Docker tăng FailingStreak. Container vẫn healthy cho đến khi đạt số lần thất bại liên tiếp được cấu hình.

### 3.3. unhealthy

Khi số lần thất bại liên tiếp đạt retries, Docker chuyển trạng thái sang unhealthy. Đây là tín hiệu cho biết lệnh kiểm tra đã không đạt điều kiện trong số lần thử liên tiếp được cho phép.

Unhealthy không có nghĩa container đã dừng. Có thể quan sát tình huống:

- Container state là running.
- Health status là unhealthy.
- PID chính vẫn tồn tại.
- Ứng dụng vẫn ghi log hoặc giữ kết nối nhưng không đáp ứng probe.

Một lần kiểm tra thành công sau đó có thể đưa health status trở lại healthy. Vì vậy cần đọc lịch sử để hiểu sự cố là kéo dài, thoáng qua hay đã phục hồi.

### 3.4. Luồng chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Healthy: Probe thành công
    Starting --> Unhealthy: Đủ số lần thất bại
    Healthy --> Healthy: Probe tiếp tục thành công
    Healthy --> Unhealthy: Đủ số lần thất bại liên tiếp
    Unhealthy --> Healthy: Probe thành công trở lại
~~~

Health status mô tả kết quả probe. Trạng thái vòng đời container như created, running, exited hoặc dead là một nhóm thông tin khác trong State.

## 4. Mã thoát của healthcheck

Docker diễn giải mã thoát của lệnh healthcheck như sau:

| Exit code | Ý nghĩa |
|---:|---|
| 0 | Lần kiểm tra thành công |
| 1 | Lần kiểm tra thất bại |
| 2 | Được dành riêng, không nên dùng |

Nếu lệnh vượt quá timeout, Docker xem lần kiểm tra là thất bại. Lệnh cũng có thể thất bại vì không tìm thấy executable, thiếu quyền, không phân giải được hostname, kết nối bị từ chối hoặc endpoint trả kết quả không đạt yêu cầu.

Ví dụ kiểm tra HTTP:

~~~bash
curl -f --max-time 2 http://localhost:8080/health
~~~

Tùy chọn -f làm curl trả mã lỗi khi server phản hồi HTTP error; --max-time giới hạn thời gian chạy lệnh. Cần đặt timeout của chính công cụ probe nhỏ hơn hoặc phù hợp với timeout tổng thể của healthcheck.

Một script probe nên kết thúc với mã 0 khi điều kiện đạt và mã 1 khi điều kiện không đạt. Không nên trả mã 2 để biểu diễn trạng thái tùy chỉnh.

## 5. Đọc kết quả bằng docker ps

### 5.1. Quan sát nhanh trạng thái

Chạy:

~~~bash
docker ps
~~~

Cột STATUS có thể hiển thị dạng:

~~~text
Up 4 minutes (healthy)
Up 2 minutes (health: starting)
Up 8 minutes (unhealthy)
~~~

Các chuỗi này giúp phát hiện nhanh container unhealthy hoặc vẫn đang starting. docker ps mặc định chỉ hiển thị container đang chạy; dùng -a để xem cả container đã dừng:

~~~bash
docker ps -a
~~~

### 5.2. Lọc container theo trạng thái

Có thể lọc container unhealthy:

~~~bash
docker ps --filter health=unhealthy
~~~

Hoặc lọc container healthy:

~~~bash
docker ps --filter health=healthy
~~~

Lọc theo health giúp tạo danh sách cần điều tra. Container không có healthcheck có thể không xuất hiện trong các nhóm trạng thái này vì không có health status để lọc.

### 5.3. Dùng format để xem nhiều trường

~~~bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Image}}"
~~~

Lệnh này hiển thị tên, trạng thái và image. Khi cần lịch sử chi tiết, docker ps không đủ; hãy dùng docker inspect.

## 6. Đọc cấu trúc State.Health bằng docker inspect

### 6.1. Xem toàn bộ trạng thái

~~~bash
docker inspect api
~~~

Trong JSON của container, chú ý các trường:

- State.Status: trạng thái vòng đời như running hoặc exited.
- State.Running: tiến trình container có đang chạy hay không.
- State.ExitCode: mã thoát của tiến trình container nếu đã kết thúc.
- State.Restarting: container có đang trong chu kỳ restart hay không.
- State.Health: đối tượng chứa trạng thái và lịch sử healthcheck nếu image/container có khai báo healthcheck.

State.Health khác với Config.Healthcheck. Config.Healthcheck mô tả phép kiểm tra được cấu hình; State.Health mô tả kết quả thực thi khi container chạy.

### 6.2. Chỉ đọc health status

~~~bash
docker inspect --format '{{.State.Health.Status}}' api
~~~

Kết quả thường là starting, healthy hoặc unhealthy. Nếu container không có healthcheck, đối tượng State.Health có thể không tồn tại hoặc có giá trị null; khi đó không thể suy ra container healthy chỉ từ việc lệnh inspect không hiển thị status.

### 6.3. Đọc FailingStreak

~~~bash
docker inspect --format '{{.State.Health.FailingStreak}}' api
~~~

FailingStreak là số lần healthcheck thất bại liên tiếp hiện tại. Một lần kiểm tra thành công sẽ reset bộ đếm này. Khi container đang ở trạng thái unhealthy nhưng lần kiểm tra gần nhất thành công, trạng thái có thể đã chuyển lại healthy và bộ đếm về 0.

Không nên chỉ nhìn FailingStreak mà bỏ qua lịch sử. Giá trị 0 không chứng minh trước đó chưa có sự cố; các lần thất bại cũ vẫn có thể còn trong log gần nhất.

### 6.4. Đọc cấu hình healthcheck

~~~bash
docker inspect --format '{{json .Config.Healthcheck}}' api
~~~

Cấu hình có thể chứa:

- Test: lệnh hoặc loại lệnh probe.
- Interval: khoảng cách giữa các lần kiểm tra.
- Timeout: thời gian tối đa cho một lần kiểm tra.
- Retries: số lần thất bại liên tiếp trước khi chuyển unhealthy.
- StartPeriod: khoảng khởi động.
- StartInterval: khoảng kiểm tra trong giai đoạn khởi động nếu phiên bản hỗ trợ.

Tên và giá trị được lưu theo dạng nanosecond trong JSON inspect. Khi đọc, cần đổi về đơn vị thời gian phù hợp. Cấu hình hiệu lực có thể được kế thừa từ image hoặc ghi đè khi tạo container.

## 7. Đọc lịch sử kiểm tra trong State.Health.Log

### 7.1. Cấu trúc một bản ghi

Mỗi mục trong State.Health.Log thường chứa:

| Trường | Ý nghĩa |
|---|---|
| Start | Thời điểm bắt đầu lần kiểm tra |
| End | Thời điểm kết thúc lần kiểm tra |
| ExitCode | Mã thoát của lệnh probe |
| Output | Output stdout/stderr mà Docker lưu cho lần kiểm tra |

Lịch sử cho biết không chỉ lần gần nhất mà còn một số kết quả trước đó. Docker giữ lịch sử có giới hạn; thông thường chỉ lưu một số ít kết quả gần nhất và giới hạn kích thước output. Không nên coi health log là kho log dài hạn.

### 7.2. In toàn bộ đối tượng Health

~~~bash
docker inspect --format '{{json .State.Health}}' api
~~~

Ví dụ kết quả rút gọn:

~~~json
{
  "Status": "unhealthy",
  "FailingStreak": 3,
  "Log": [
    {
      "Start": "2026-12-01T08:10:00Z",
      "End": "2026-12-01T08:10:00Z",
      "ExitCode": 1,
      "Output": "HTTP probe returned 503"
    },
    {
      "Start": "2026-12-01T08:10:30Z",
      "End": "2026-12-01T08:10:30Z",
      "ExitCode": 1,
      "Output": "HTTP probe returned 503"
    },
    {
      "Start": "2026-12-01T08:11:00Z",
      "End": "2026-12-01T08:11:00Z",
      "ExitCode": 1,
      "Output": "HTTP probe returned 503"
    }
  ]
}
~~~

Ví dụ minh họa cho thấy ba lần probe liên tiếp đều trả 1 và output là HTTP 503. Thời gian và số lần trong ví dụ không đại diện cho một container thực tế.

### 7.3. In lịch sử thành từng dòng dễ đọc

Có thể dùng Go template:

~~~bash
docker inspect --format '{{range .State.Health.Log}}{{printf "%s | %s | exit=%d | %s\n" .Start .End .ExitCode .Output}}{{end}}' api
~~~

Kết quả có dạng:

~~~text
2026-12-01T08:10:00Z | 2026-12-01T08:10:00Z | exit=1 | HTTP probe returned 503
2026-12-01T08:10:30Z | 2026-12-01T08:10:30Z | exit=1 | HTTP probe returned 503
2026-12-01T08:11:00Z | 2026-12-01T08:11:00Z | exit=1 | HTTP probe returned 503
~~~

Nếu template không có dữ liệu, hãy kiểm tra container có healthcheck hay chưa và State.Health.Log có bản ghi nào không.

### 7.4. Tính thời lượng lần kiểm tra

Thời lượng một lần probe có thể ước lượng bằng End trừ Start. Nếu thời lượng gần bằng Timeout, probe có thể đang chờ kết nối hoặc phản hồi chậm. Nếu Start và End gần nhau nhưng exit code là 1, lệnh có thể thất bại nhanh vì connection refused, DNS error hoặc điều kiện kiểm tra không đạt.

Khi so sánh timestamp, chú ý timezone và định dạng UTC. Không dùng thời điểm kết thúc của healthcheck thay cho thời điểm ứng dụng bắt đầu lỗi; chúng là hai mốc khác nhau.

### 7.5. Output bị giới hạn

Docker giới hạn dung lượng output lưu cho mỗi lần healthcheck và chỉ giữ một số kết quả gần nhất. Vì vậy:

- Không in toàn bộ cấu hình hoặc environment vào output.
- Không giả định lịch sử còn đủ để điều tra sự cố từ nhiều giờ hoặc nhiều ngày trước.
- Gửi metric và log dài hạn đến hệ thống observability riêng.
- Dùng output ngắn, có mã lỗi và thông tin chẩn đoán không nhạy cảm.

## 8. Đọc lịch sử để tìm nguyên nhân

### 8.1. Phân tích mã thoát và output

Ví dụ:

| Exit code | Output | Hướng điều tra |
|---:|---|---|
| 0 | OK | Probe thành công |
| 1 | Connection refused | Ứng dụng chưa listen, restart hoặc sai port |
| 1 | Connection timed out | Network, quá tải hoặc ứng dụng không phản hồi |
| 1 | HTTP 503 | Ứng dụng từ chối phục vụ hoặc dependency chưa sẵn sàng |
| 1 | Could not resolve host | DNS/service discovery hoặc hostname sai |
| 1 | command not found | Image thiếu công cụ probe |
| 1 | permission denied | User chạy healthcheck không có quyền cần thiết |
| 1 | context deadline exceeded | Probe hoặc dependency vượt thời gian chờ |

Output là dữ liệu do lệnh probe tạo ra, không phải kết luận nguyên nhân từ Docker. Một thông báo Connection refused có thể do ứng dụng chưa khởi động, bind nhầm interface hoặc service vừa restart; cần đối chiếu log và trạng thái tiến trình.

### 8.2. So sánh chuỗi thời gian

Đọc các bản ghi theo thứ tự thời gian để nhận diện:

- Tất cả lần kiểm tra đều thất bại: sự cố có thể kéo dài hoặc cấu hình probe sai.
- Thất bại rồi thành công: có thể là startup chậm hoặc gián đoạn ngắn.
- Thời lượng tăng dần: ứng dụng hoặc dependency có thể đang quá tải.
- Exit code thay đổi: nhiều nguyên nhân khác nhau có thể xuất hiện trong cùng khoảng thời gian.
- Output giống nhau lặp lại: có thể là lỗi cấu hình cố định hoặc dependency chưa phục hồi.

Một lần thất bại đơn lẻ không đủ để kết luận service đã hỏng. Cần xem retries, FailingStreak, trạng thái hiện tại và lịch sử gần nhất.

### 8.3. Đối chiếu với log ứng dụng

~~~bash
docker logs --since=10m --timestamps api
~~~

Tìm log tại khoảng thời gian giữa Start và End của probe thất bại. Ví dụ, nếu healthcheck báo 503 lúc 08:10, kiểm tra log ứng dụng và dependency quanh thời điểm đó để xem có migration, lỗi pool, timeout hoặc restart hay không.

docker logs lấy log stdout/stderr của container theo logging driver và cấu hình. Nếu ứng dụng chỉ ghi vào file bên trong container hoặc logging driver không hỗ trợ truy vấn theo cách mong muốn, cần dùng hệ thống log tương ứng.

### 8.4. Đối chiếu restart count và trạng thái process

~~~bash
docker inspect --format '{{.State.Status}} {{.State.Restarting}} {{.RestartCount}} {{.State.ExitCode}}' api
~~~

Nếu container vẫn running, RestartCount không tăng và health status unhealthy, ứng dụng có thể đang sống nhưng không đáp ứng probe. Nếu container liên tục exited/restarted, cần xem exit code, restart policy và log khởi động.

## 9. Theo dõi sự kiện health_status bằng Docker events

Docker Engine phát sự kiện khi health status thay đổi. Có thể theo dõi sự kiện của container:

~~~bash
docker events --filter type=container --filter container=api
~~~

Trong luồng sự kiện, tìm các event có action liên quan đến health_status, chẳng hạn trạng thái healthy hoặc unhealthy. Events hữu ích để xác định thời điểm trạng thái chuyển đổi mà không phải liên tục gọi inspect.

Có thể giới hạn thời gian truy vấn:

~~~bash
docker events --since=10m --until=1m --filter type=container --filter container=api
~~~

Cú pháp thời gian được Docker CLI diễn giải theo dạng duration hoặc timestamp được hỗ trợ. Nếu cần lưu dấu vết dài hạn, hãy thu thập Docker events bằng agent hoặc hệ thống giám sát; event stream không phải kho lịch sử vô hạn và có thể bị mất khi client không theo dõi.

## 10. Cấu hình healthcheck trong Dockerfile và Compose

### 10.1. HEALTHCHECK trong Dockerfile

Ví dụ:

~~~dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=30s \
  --timeout=3s \
  --start-period=15s \
  --retries=3 \
  CMD ["wget", "-q", "--spider", "http://127.0.0.1/"]
~~~

Docker lưu cấu hình healthcheck trong image config. Container được tạo từ image sẽ sử dụng cấu hình này nếu không có cấu hình runtime ghi đè.

Có thể tắt healthcheck kế thừa từ image bằng chỉ thị HEALTHCHECK NONE trong Dockerfile. Chỉ tắt khi đã xác định phép kiểm tra cũ không phù hợp và có phương án giám sát khác.

### 10.2. HEALTHCHECK CMD và shell

Dạng exec form:

~~~dockerfile
HEALTHCHECK CMD ["wget", "-q", "--spider", "http://127.0.0.1/"]
~~~

Dạng shell form:

~~~dockerfile
HEALTHCHECK CMD wget -q --spider http://127.0.0.1/ || exit 1
~~~

Exec form gọi chương trình trực tiếp, không cần shell để diễn giải toán tử. Shell form dùng shell mặc định của image, phù hợp khi cần pipeline hoặc điều kiện shell nhưng phụ thuộc shell có tồn tại.

### 10.3. Ghi đè trong Docker Compose

Compose cho phép khai báo healthcheck ở cấp service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 30s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

Dùng CMD-SHELL nếu cần shell:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://localhost:8080/health || exit 1"]
  interval: 30s
  timeout: 3s
  retries: 3
  start_period: 20s
~~~

Lệnh CMD truyền các đối số trực tiếp. CMD-SHELL chạy thông qua shell mặc định của container, thường là /bin/sh trên Linux. Hãy kiểm tra shell và binary thực sự có trong image.

### 10.4. Các tham số thời gian

| Tham số | Vai trò | Câu hỏi khi cấu hình |
|---|---|---|
| interval | Khoảng cách giữa các lần kiểm tra | Cần phát hiện sự cố nhanh đến mức nào? |
| timeout | Thời gian tối đa cho một lần probe | Probe bình thường cần bao lâu? |
| retries | Số lần thất bại liên tiếp trước unhealthy | Cần chịu được bao nhiêu lỗi thoáng qua? |
| start_period | Giai đoạn khởi động được ưu tiên | Ứng dụng cần bao lâu để sẵn sàng lần đầu? |
| start_interval | Khoảng kiểm tra trong giai đoạn start nếu phiên bản hỗ trợ | Có cần kiểm tra startup thường xuyên hơn không? |

Giá trị mặc định phổ biến của Docker là interval 30 giây, timeout 30 giây, retries 3 và start_period 0. Cần kiểm tra tài liệu phiên bản Engine/Compose thực tế, đặc biệt với start_interval vì hỗ trợ phụ thuộc phiên bản.

### 10.5. Tính tổng thời gian trước khi unhealthy

Giả sử:

- interval là 30 giây.
- timeout là 3 giây.
- retries là 3.
- start_period là 20 giây.

Sau khi ứng dụng đã vượt giai đoạn khởi động, ba lần thất bại liên tiếp sẽ làm trạng thái chuyển unhealthy. Thời điểm chuyển chính xác phụ thuộc lịch chạy probe và thời gian từng lần kiểm tra; không nên cộng đơn giản các tham số rồi coi đó là deadline tuyệt đối.

Khi thiết kế, hãy cân bằng giữa tốc độ phát hiện và khả năng chịu lỗi thoáng qua. Interval quá ngắn làm tăng số process probe và tải lên ứng dụng; retries quá thấp có thể tạo unhealthy giả khi có một đợt latency ngắn.

## 11. Healthcheck và depends_on trong Docker Compose

### 11.1. Chờ dependency healthy lúc khởi động

Compose có thể chờ một service đạt healthy trước khi khởi chạy service phụ thuộc:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    image: registry.example.com/team/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

service_healthy yêu cầu dependency đạt healthcheck trước khi Compose khởi chạy service phụ thuộc. Nó giải quyết thứ tự và readiness ban đầu trong quá trình docker compose up.

### 11.2. Không phải giám sát liên tục giữa các service

Sau khi API đã khởi chạy, nếu database chuyển sang unhealthy, Compose không tự chạy lại quy trình depends_on để dừng hoặc khởi động lại API. Ứng dụng vẫn cần retry kết nối và phục hồi dependency trong suốt vòng đời.

Healthcheck của database cũng không chứng minh mọi thao tác database đều thành công. Ví dụ pg_isready kiểm tra server chấp nhận kết nối, không thay thế kiểm tra credential, schema, quyền và migration của ứng dụng.

### 11.3. Healthcheck không tự restart container

Docker ghi nhận trạng thái unhealthy nhưng không tự động restart container chỉ vì healthcheck thất bại. Restart policy xử lý trường hợp tiến trình container kết thúc theo quy tắc đã cấu hình; nó không phải bộ điều khiển restart dựa trên health status.

Nếu ứng dụng vẫn running nhưng unhealthy, cần điều tra và dùng cơ chế phục hồi phù hợp. Không nên thêm một vòng lặp restart tự động thiếu giới hạn vì có thể che giấu lỗi cấu hình hoặc gây crash loop.

## 12. Phân biệt healthcheck, readiness và liveness

Các nền tảng điều phối có thể định nghĩa nhiều loại probe:

| Khái niệm | Mục tiêu | Khi thất bại |
|---|---|---|
| Docker healthcheck | Ghi nhận kết quả một phép kiểm tra của container | Container chuyển unhealthy sau đủ lần thất bại |
| Readiness probe | Xác định Pod có nên nhận traffic hay công việc mới không | Pod thường bị loại khỏi endpoint phục vụ |
| Liveness probe | Xác định container có cần được khởi động lại vì không còn hoạt động đúng không | Kubelet có thể restart container sau ngưỡng thất bại |
| Startup probe | Cho ứng dụng thời gian khởi động trước khi áp dụng probe khác | Kubelet trì hoãn kiểm tra readiness/liveness theo cấu hình |

Docker healthcheck không tự động tương đương với cả readiness và liveness. Trong Kubernetes, cấu hình readinessProbe, livenessProbe và startupProbe có semantics riêng; không nên dùng một endpoint duy nhất cho mọi mục tiêu nếu các điều kiện khác nhau.

Ví dụ, một ứng dụng có thể không kết nối được database trong vài giây nhưng process vẫn khỏe. Readiness có thể trả false để ngừng nhận traffic; liveness vẫn có thể trả true để tránh restart ứng dụng không cần thiết.

## 13. Những lỗi thiết kế healthcheck thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Container unhealthy ngay sau startup | start_period quá ngắn hoặc probe chưa phù hợp | Đo startup thực tế và điều chỉnh start_period |
| Probe luôn thất bại vì command not found | Image tối giản không có curl/wget/shell | Dùng binary probe có sẵn hoặc thêm công cụ tối thiểu |
| Container healthy dù API không xử lý được request | Probe chỉ kiểm tra process hoặc port | Kiểm tra endpoint phản ánh readiness cần thiết |
| Unhealthy giả khi tải cao | timeout quá thấp hoặc probe cạnh tranh tài nguyên | Đặt timeout hợp lý và giảm chi phí probe |
| Dependency bị tăng tải | Healthcheck gọi truy vấn nặng hoặc chạy quá thường xuyên | Dùng phép kiểm tra nhẹ, có cache hoặc endpoint chuyên dụng |
| Healthcheck lộ secret | Output hoặc command chứa credential | Không in secret; dùng cơ chế secret và output an toàn |
| Container unhealthy nhưng vẫn running | Healthcheck chỉ cập nhật trạng thái | Đọc log, events và xử lý theo chính sách vận hành |
| Restart count không tăng dù unhealthy | Nhầm health status với restart policy | Phân biệt tiến trình thoát với probe thất bại |
| Không có lịch sử khi inspect | Container không có healthcheck hoặc chưa chạy probe | Kiểm tra Config.Healthcheck và State.Health |
| Log probe quá chung chung | Script chỉ trả mã lỗi, không ghi lý do an toàn | Trả thông báo ngắn, có mã lỗi và không chứa dữ liệu nhạy cảm |

## 14. Quy trình điều tra container unhealthy

Khi một container chuyển unhealthy, có thể làm theo thứ tự:

1. **Xác định container và trạng thái vòng đời.** Dùng docker ps -a để xem running, exited hoặc restarting.
2. **Đọc health status.** Dùng docker inspect để xem State.Health.Status và FailingStreak.
3. **Đọc lịch sử probe.** Xem Start, End, ExitCode và Output của các lần gần nhất.
4. **Đọc cấu hình probe.** Kiểm tra Config.Healthcheck, interval, timeout, retries và start_period.
5. **Đối chiếu log ứng dụng.** Tìm lỗi ở cùng khoảng thời gian với các lần probe thất bại.
6. **Kiểm tra dependency.** Xác nhận DNS, network, database, broker và các dịch vụ bắt buộc.
7. **Kiểm tra tài nguyên.** Xem CPU, memory, PID, file descriptor và tình trạng host.
8. **Kiểm tra Docker events.** Xác định thời điểm chuyển healthy/unhealthy, die hoặc restart.
9. **Thử chạy phép kiểm tra trong container.** Chỉ làm khi container còn đủ tài nguyên và command probe an toàn.
10. **Xác định cách phục hồi.** Sửa cấu hình, khôi phục dependency hoặc triển khai bản sửa; không chỉ restart để xóa triệu chứng.

Các lệnh tổng hợp:

~~~bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.Health.Status}} {{.State.Health.FailingStreak}}' api
docker inspect --format '{{json .State.Health.Log}}' api
docker inspect --format '{{json .Config.Healthcheck}}' api
docker logs --since=10m --timestamps api
docker stats --no-stream api
docker events --since=10m --filter type=container --filter container=api
~~~

Nếu container không có healthcheck, các trường health có thể không tồn tại. Khi đó hãy đọc Config.Healthcheck và State trước khi truy vấn field con.

## 15. Bài thực hành: đọc health status và lịch sử

Bài thực hành dùng một web server có endpoint kiểm tra. Cần có Docker Engine và image lab tương thích.

### Bước 1: tạo container có healthcheck

~~~bash
docker run -d \
  --name health-lab \
  --health-cmd='wget -q --spider http://127.0.0.1/ || exit 1' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  --health-start-period=5s \
  nginx:alpine
~~~

Image nginx:alpine có wget trong nhiều bản phân phối Alpine; nếu image được dùng không có công cụ này, thay probe bằng công cụ hiện diện trong image.

### Bước 2: xem trạng thái

~~~bash
docker ps --filter name=health-lab
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' health-lab
~~~

Chờ một vài chu kỳ kiểm tra. Container có thể bắt đầu ở starting rồi chuyển healthy sau khi web server sẵn sàng.

### Bước 3: đọc lịch sử

~~~bash
docker inspect --format '{{json .State.Health.Log}}' health-lab
~~~

Quan sát thời gian, exit code và output của các lần probe. Một kết quả thành công có exit code 0.

### Bước 4: tạo tình huống probe thất bại

Trong môi trường lab, có thể dùng một container thử nghiệm với endpoint không tồn tại để quan sát mã thoát khác 0. Healthcheck của container đã tạo không thể được thay đổi tùy ý bằng cách sửa lệnh docker run cũ; hãy tạo container lab thứ hai với probe sai để so sánh.

~~~bash
docker run -d \
  --name health-lab-fail \
  --health-cmd='wget -q --spider http://127.0.0.1:9999/ || exit 1' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  nginx:alpine
~~~

Sau đủ số lần thất bại, xem trạng thái và lịch sử:

~~~bash
docker inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}}' health-lab-fail
docker inspect --format '{{json .State.Health.Log}}' health-lab-fail
~~~

Kết quả dự kiến là unhealthy, với các lần kiểm tra có exit code khác 0. Thời điểm chuyển trạng thái phụ thuộc lịch chạy probe.

### Bước 5: dọn dẹp

~~~bash
docker rm -f health-lab health-lab-fail
~~~

Xác nhận container lab đã được xóa. Không thực hiện thao tác này với container ứng dụng đang phục vụ production.

## 16. Checklist vận hành healthcheck

Trước khi đưa healthcheck vào workload, hãy xác nhận:

- Probe kiểm tra điều kiện có ý nghĩa với ứng dụng.
- Đã phân biệt running và healthy.
- Lệnh probe tồn tại trong image và chạy bằng quyền phù hợp.
- CMD hoặc CMD-SHELL được chọn đúng theo yêu cầu shell.
- interval, timeout, retries và start_period phù hợp với startup và tải thực tế.
- Probe nhẹ, có timeout và không gây side effect.
- Output không chứa password, token, cookie hoặc dữ liệu nhạy cảm.
- Đã biết cách đọc State.Health.Status, FailingStreak và Log.
- Đã biết giới hạn lưu lịch sử của Docker và có hệ thống log/metric dài hạn.
- Healthcheck được đối chiếu với log ứng dụng, Docker events và restart count.
- Không giả định unhealthy sẽ tự restart container.
- depends_on: service_healthy chỉ được dùng cho readiness lúc khởi động.
- Đã kiểm thử cả probe thành công, thất bại, timeout và phục hồi.
- Với Kubernetes, readiness/liveness/startup probe được thiết kế theo mục tiêu riêng.

## 17. Kết luận

Healthcheck là phép kiểm tra định kỳ mà Docker chạy bên trong container để ghi nhận trạng thái starting, healthy hoặc unhealthy. docker ps cung cấp góc nhìn nhanh; docker inspect cho phép đọc State.Health.Status, FailingStreak và lịch sử Log với thời điểm bắt đầu/kết thúc, mã thoát và output.

Khi điều tra, hãy đọc lịch sử probe cùng cấu hình Config.Healthcheck, log ứng dụng, Docker events, restart count và mức sử dụng tài nguyên. Exit code 0 biểu thị thành công, 1 biểu thị thất bại; timeout cũng được tính là thất bại. Lịch sử healthcheck có giới hạn nên cần chuyển log và metric quan trọng đến hệ thống observability dài hạn.

Healthcheck chỉ báo kết quả của phép kiểm tra đã cấu hình. Trạng thái unhealthy không tự dừng hoặc restart container; restart policy phản ứng với vòng đời tiến trình theo quy tắc riêng. Kết hợp probe nhẹ và đúng mục tiêu, thời gian kiểm tra hợp lý, log an toàn và quy trình điều tra có hệ thống sẽ giúp người vận hành phát hiện sớm và hiểu rõ tình trạng ứng dụng container.
