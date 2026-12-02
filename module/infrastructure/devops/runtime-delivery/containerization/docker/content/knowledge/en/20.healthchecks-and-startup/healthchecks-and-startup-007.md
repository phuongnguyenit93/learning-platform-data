# Tránh kiểm tra sức khỏe gây tải hoặc làm thay đổi dữ liệu

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

- Phân biệt **container còn chạy**, **tiến trình còn sống (liveness)**, **dịch vụ sẵn sàng nhận traffic (readiness)** và **giai đoạn khởi động (startup)**.
- Hiểu các trạng thái `starting`, `healthy` và `unhealthy` của Docker HEALTHCHECK; xác định điều kiện Docker ghi nhận mỗi trạng thái và không suy luận quá mức từ đó.
- Viết probe **nhẹ, có giới hạn thời gian, ít phụ thuộc, không thay đổi dữ liệu nghiệp vụ**; tránh truy vấn lớn, thao tác ghi và khởi tạo kết nối tốn kém mỗi vài giây.
- Dùng Dockerfile `HEALTHCHECK` với `--interval`, `--timeout`, `--start-period`, `--retries` và một lệnh kiểm tra thực sự có sẵn trong image.
- Đọc cấu hình, kết quả và lịch sử check bằng `docker inspect`, `docker ps`, log và request thực tế; phân biệt probe thành công với ứng dụng hoạt động hoàn chỉnh.
- Tính sơ bộ chi phí của probe theo **số replica, tần suất, độ trễ và tải lên dependency**; đặt ngưỡng phù hợp với SLO, khởi động chậm và lưu lượng thực.
- Cấu hình healthcheck trong Docker Compose và hiểu đúng `depends_on: condition: service_healthy`, restart policy và giới hạn của chúng.
- Thực hành với một HTTP server Python đơn giản: health endpoint không thay đổi bộ đếm hành động, readiness chuyển trạng thái sau startup, và container được quan sát cả khi healthy lẫn unhealthy.
- Chẩn đoán lỗi false positive/false negative, timeout, thiếu công cụ probe, DNS/localhost và những hệ quả bảo mật của endpoint kiểm tra sức khỏe.

## 1. Vì sao một healthcheck có thể gây hại?

Healthcheck được thiết kế để **quan sát** tình trạng dịch vụ. Nhưng nếu triển khai thiếu cẩn thận, một yêu cầu “kiểm tra sức khỏe” có thể trở thành một workload thực sự.

Ví dụ:

~~~text
Mỗi 5 giây:
  1. HTTP GET /health
  2. Kết nối database mới
  3. SELECT COUNT(*) FROM orders
  4. Ghi lại health_check_at vào bảng status
  5. Gửi request sang ba microservice khác
~~~

Nếu có nhiều container và mỗi container lặp lại thao tác này, database và các dependency sẽ phải phục vụ một lượng request đáng kể **dù người dùng thật không gửi traffic**.

Nguy hiểm hơn, nếu endpoint health vô tình **tạo đơn hàng thử**, **nhận message từ queue** hoặc **chạy migration**, một probe định kỳ có thể thay đổi dữ liệu theo cách không ai chủ động yêu cầu.

**Nguyên tắc xuyên suốt:** Healthcheck tốt chỉ thu thập **đủ tín hiệu để đưa ra quyết định cần thiết**, với chi phí và side effect được giới hạn. Nó không phải bài kiểm thử end-to-end toàn bộ nghiệp vụ chạy vài lần mỗi phút.

~~~mermaid
flowchart TD
    A["Docker Engine chạy healthcheck theo lịch"] --> B["Lệnh probe bên trong container"]
    B --> C{"Kiểm tra nhẹ, bounded?"}
    C -->|"Có"| D["Đọc trạng thái local / endpoint nhẹ"]
    D --> E["Exit 0 hoặc 1"]
    C -->|"Không"| F["Query lớn / ghi DB / gọi hàng loạt dependency"]
    F --> G["Tăng tải, timeout và có thể làm hệ thống suy yếu"]
    G --> H["Probe bị lỗi -> thêm báo động hoặc restart bởi orchestrator"]
    H -. "Có thể tạo vòng phản hồi xấu" .-> F
~~~

## 2. “Running” chưa chắc “healthy”, “healthy” chưa chắc “ready”

Docker có nhiều lớp thông tin khác nhau:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Container running** | Tiến trình chính/PID 1 còn chạy không? | `docker ps` báo `Up`. |
| **Liveness** | Tiến trình có còn phản hồi và có khả năng tiếp tục làm việc không? | `GET /health/live` phản hồi nhanh. |
| **Readiness** | Dịch vụ hiện có thể nhận một loại request thật không? | `GET /health/ready` trả OK sau initialization. |
| **Startup** | Ứng dụng đã vượt qua giai đoạn khởi động chưa? | Nạp config, mở listener, chuẩn bị schema/cache thiết yếu. |
| **Functional correctness** | Một luồng nghiệp vụ thực sự trả kết quả đúng không? | Integration/E2E test, kiểm tra giao dịch giả lập ở môi trường riêng. |

Các câu trả lời không hoàn toàn đồng nhất. Ví dụ:

- Một API đang **running** và liveness OK nhưng **chưa ready** vì còn load cấu hình.
- Một API có thể trả `GET /health/live` thành công nhưng endpoint chính lỗi do database.
- Một API đã ready cho request chỉ đọc nhưng chưa đủ điều kiện nhận giao dịch cần thao tác ghi.
- Một service hoàn toàn healthy theo probe đơn giản vẫn có thể chứa bug nghiệp vụ.

### Docker HEALTHCHECK chỉ cung cấp một trạng thái health

Docker Engine/Dockerfile cung cấp **một healthcheck hiệu lực cho container**, không tự có ba trường liveness/readiness/startup độc lập như trong một số orchestrator. Bạn phải **chọn tín hiệu phù hợp với mục đích** sử dụng health status.

Nếu Compose dùng `service_healthy` để đợi dependency sẵn sàng trước khi khởi động service khác, probe có thể nhắm tới readiness tối thiểu. Nếu một orchestrator dùng kết quả để quyết định restart, một probe phụ thuộc quá nhiều dependency có thể tạo restart cascade. Hãy thiết kế **hành động phía điều phối** cùng với loại probe; không thể chọn endpoint chỉ theo tên `/health`.

## 3. Các trạng thái HEALTHCHECK của Docker

Với image/container có healthcheck, Docker có thể báo:

| Trạng thái | Diễn giải |
| --- | --- |
| `starting` | Chưa xác nhận đủ kết quả để coi container healthy hoặc unhealthy; thường ở giai đoạn bắt đầu chạy. |
| `healthy` | Lệnh kiểm tra gần đây trả thành công theo chính sách probe. |
| `unhealthy` | Đã đạt số lần thất bại liên tiếp được cấu hình sau khi xét cơ chế startup grace. |

Nếu container **không có healthcheck**, không nên kỳ vọng có trường `State.Health.Status` tương ứng; trạng thái `Up` vẫn chỉ biểu thị container/process.

### Exit code của probe

- **`0`**: kiểm tra thành công.
- **`1`**: kiểm tra thất bại.
- **`2`**: được Dockerfile reference **dành riêng/reserved**, không nên dùng như mã kết quả tùy ý.

Với script probe riêng, nên dùng `sys.exit(0)` cho thành công và `sys.exit(1)` cho thất bại. Bắt lỗi mạng/timeout một cách rõ ràng và không để stack trace dài chứa thông tin nhạy cảm trong health logs.

### Không có “unhealthy = tự restart” mặc định

**Docker Engine độc lập không tự restart container chỉ vì health status chuyển sang `unhealthy`.** Restart policy kiểu `--restart unless-stopped` hoặc `always` chủ yếu xử lý việc **tiến trình container dừng**, không phải mọi lần healthcheck thất bại.

Swarm, Kubernetes hoặc controller/monitor khác có thể quan sát và thực hiện hành động theo quy tắc riêng. Đừng thiết kế chữa lỗi bằng “healthcheck lỗi sẽ tự thay container” nếu chưa xác minh thành phần điều phối nào thực sự làm việc đó.

## 4. Ngữ nghĩa của `interval`, `timeout`, `retries` và `start-period`

Ví dụ Dockerfile:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

| Tham số | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `interval` | Khoảng giữa các lần chạy check theo cơ chế lập lịch Docker. | Quá ngắn khiến lượng check tăng mạnh khi scale. |
| `timeout` | Thời gian tối đa Docker cho phép một lần check thực thi. | Không đặt đủ để xử lý scheduling delay hoặc quá dài khiến báo lỗi trễ. |
| `retries` | Số lần thất bại liên tiếp cần đạt để báo unhealthy. | Đặt 1 trong hệ thống có chập chờn làm false alarm tăng. |
| `start-period` | Thời gian grace cho các lần check thất bại trong giai đoạn khởi động. | Hiểu sai là Docker **không chạy** check trong thời gian này. |
| `start-interval` | Ở các Engine/Dockerfile frontend hỗ trợ, điều chỉnh khoảng giữa các lần check trong giai đoạn startup. | Dùng trên phiên bản không hỗ trợ hoặc chạy startup checks quá dày. |

**Chú ý về `start-period`:**

1. Docker **vẫn có thể chạy healthcheck** trong start period.
2. Các lần thất bại trong grace period chưa được cộng vào chuỗi thất bại làm container unhealthy.
3. Nếu một check **thành công trong start period**, container được coi đã sẵn sàng/healthy; **các thất bại tiếp theo có thể được tính**.
4. Khi hết start period, Docker dùng `retries` và kết quả thực tế để xác định unhealthy.

Điều này phù hợp với ứng dụng khởi động chậm nhưng không đồng nghĩa nên đặt grace period thật dài để che lỗi startup vĩnh viễn.

### Ước lượng độ trễ phát hiện lỗi

Nếu `interval=15s` và `retries=3`, một sự cố ổn định có thể cần nhiều chu kỳ mới chuyển sang unhealthy. Thời điểm thực tế còn phụ thuộc vị trí sự cố trong lịch kiểm tra, thời gian probe, timeout và startup grace.

Vì vậy không dùng công thức đơn giản `interval × retries` như cam kết chính xác đến giây; hãy coi đó là **ước lượng độ lớn** rồi kiểm tra bằng thử nghiệm trên Docker Engine thật.

## 5. Phải định nghĩa “healthy” trước khi viết lệnh

Một hợp đồng healthcheck tối thiểu nên trả lời:

1. **Đối tượng kiểm tra:** process, HTTP listener, worker loop, hay khả năng nhận request ở một mức cụ thể?
2. **Phạm vi dependency:** chỉ nội bộ hay một số dependency thiết yếu?
3. **Giới hạn thời gian:** một lần check cho phép tiêu thụ tối đa bao lâu?
4. **Tính bất biến:** endpoint có thay đổi dữ liệu nghiệp vụ, session, queue hoặc resource bên ngoài không?
5. **Ý nghĩa lỗi:** một lần timeout nên báo fail, retry ở lớp nào, báo động cho ai?
6. **Người tiêu thụ kết quả:** operator, Compose startup gating, load balancer, hay một orchestrator khác?

### Chọn liveness và readiness theo ý định

| Tín hiệu | Thích hợp kiểm tra | Tránh kiểm tra |
| --- | --- | --- |
| **Liveness** | Process/event loop còn xử lý được request, một số internal invariants quan trọng. | Mọi dịch vụ upstream, kết nối DB mới, request nghiệp vụ toàn hệ thống. |
| **Readiness** | Ứng dụng đã init xong và hiện có thể nhận loại traffic quan trọng. | E2E workflow ghi dữ liệu hay query quét toàn bảng mỗi vài giây. |
| **Startup** | Giai đoạn warmup, migration/init được điều khiển bên ngoài probe. | Thực hiện migration/seed **bên trong probe**. |
| **Synthetic transaction** | Luồng nghiệp vụ được thử riêng, có test isolation/cleanup và tần suất phù hợp. | Chạy như Docker HEALTHCHECK tần suất cao với dữ liệu production. |

### Không phải mọi phụ thuộc đều cần trong readiness

Ví dụ một API có thể vẫn phục vụ ảnh/static content khi analytics service tạm ngưng. Nếu readiness trả `503` chỉ vì analytics không trả lời, API bị loại khỏi traffic dù còn phục vụ được phần lớn request.

Hãy phân loại **dependency thiết yếu** và **dependency có thể giảm cấp (degradable)**. Với dependency thiết yếu, nên có cơ chế cache trạng thái ngắn hạn, timeout hữu hạn và phản hồi theo nhu cầu nhận traffic; không nhất thiết tạo **kết nối mới** tới mọi dependency trong mỗi probe.

## 6. Healthcheck không được làm thay đổi dữ liệu nghiệp vụ

Một lỗi thiết kế nguy hiểm là dùng endpoint nghiệp vụ làm “đường kiểm tra nhanh”:

~~~text
GET /api/orders/create-demo
GET /jobs/consume-one
GET /admin/rebuild-cache
GET /maintenance/migrate
POST /payments/test-charge
~~~

Tên `GET` không bảo đảm **triển khai thực tế** là read-only. Một middleware có thể cập nhật session, last-seen, refresh token, counter nghiệp vụ hoặc lock record ngay cả khi URL nhìn có vẻ vô hại.

**Tách health endpoint khỏi đường ghi.** Ví dụ:

~~~text
GET /health/live     -> kiểm tra local process, không ghi DB
GET /health/ready    -> kiểm tra trạng thái init + các tín hiệu cần thiết đã có
POST /orders         -> thay đổi dữ liệu nghiệp vụ, KHÔNG được gọi từ healthcheck
~~~

### Side effect nào cần tránh?

| Loại tác động | Ví dụ rủi ro | Quy tắc tốt hơn |
| --- | --- | --- |
| **Ghi dữ liệu nghiệp vụ** | Tạo bản ghi thử hoặc cập nhật `last_checked` trong DB. | Không dùng health endpoint cho CRUD hay transaction thật. |
| **Đụng queue** | `BRPOP`/receive một message rồi ack hoặc xóa khỏi queue. | Quan sát chỉ số backlog/connection bằng công cụ phù hợp, không consume. |
| **Gây lock** | `SELECT ... FOR UPDATE` hoặc transaction giữ lock. | Dùng trạng thái cục bộ hoặc truy vấn tối thiểu không lock khi thật sự cần. |
| **Chạy migration** | Probe gọi `migrate up` trong khi nhiều replica khởi động. | Chạy migration thành bước deploy được quản lý riêng. |
| **Warm cache** | Mỗi lần probe kích hoạt build lại cache lớn. | Warmup độc lập; readiness chỉ đọc cờ hoàn tất. |
| **Gọi dịch vụ có phí** | Kiểm tra bằng thanh toán/email/SMS thật. | Dùng monitoring cô lập, mock hoặc sandbox ngoài healthcheck. |
| **Tạo dữ liệu rác** | Tạo temp file/db row rồi “xóa lại”. | Không write ở health endpoint; rollback không luôn xóa sạch side effect. |

**Ngoại lệ có giải thích:** Đếm request trong metrics hoặc ghi một access log nhỏ là tác động vận hành thường gặp, nhưng vẫn cần hạn chế khối lượng. “Không thay đổi dữ liệu” ở đây trước hết là **không tạo tác động lên trạng thái nghiệp vụ hay dependency**, và hạn chế tối đa các ghi không cần thiết do probe.

## 7. Probe nhẹ: càng ít phụ thuộc càng tốt

Một healthcheck tốt thường:

- Chạy **nhanh**, ưu tiên thao tác local như một HTTP request tới listener cùng container.
- Có **timeout hữu hạn** cả ở lớp Docker lẫn HTTP client.
- Đọc **ít dữ liệu**, không tải JSON response lớn, không scan toàn bộ bảng dữ liệu.
- Không tạo kết nối DB mới hoặc tải dependency nặng cho mỗi lần check nếu có tín hiệu rẻ hơn.
- Không mở browser process, không import framework lớn hoặc khởi động runtime phụ không cần thiết.
- Chạy được bằng **binary/công cụ thực sự có trong image**.
- Không yêu cầu root hoặc quyền ghi vào filesystem chỉ để kiểm tra.
- Có tiêu chí pass/fail rõ ràng; không suy luận chỉ dựa trên TCP connection mở được.

### “TCP port open” là tín hiệu rất nông

Nếu TCP port 8080 đang listen, chưa chắc HTTP server xử lý được request đúng, database sẵn sàng hoặc response hợp lệ.

Ngược lại, gọi một workflow đầy đủ để chứng minh mọi dependency đều hoạt động có thể quá đắt cho check chạy mỗi vài giây. Cần chọn **mức kiểm tra tương ứng mục đích**.

### Dùng dữ liệu trạng thái đã có

Ứng dụng thường biết:

- Quá trình khởi tạo đã hoàn tất chưa?
- Có đang chủ động shutdown/drain không?
- Event loop có bị kẹt quá ngưỡng không?
- Một dependency bắt buộc đang bị circuit breaker mở hay không?

Health endpoint có thể **đọc trạng thái nội bộ đã được cập nhật bởi vận hành bình thường**, thay vì tái thực hiện tất cả bước kiểm chứng ngay trong handler của healthcheck. Tuy nhiên trạng thái cache phải có giới hạn độ cũ và fail-safe phù hợp; cache vô hạn có thể trả false healthy.

## 8. Mô hình chi phí khi triển khai nhiều replica

Nếu có:

- `R` replica.
- Mỗi replica được kiểm tra trung bình mỗi `I` giây.
- Mỗi lần check gọi `D` dependency bên ngoài.

Thì tốc độ check trung bình gần đúng là:

\[
\text{Healthchecks/s} \approx \frac{R}{I}
\qquad
\text{Dependency requests/s} \approx \frac{R \times D}{I}
\]

**Ví dụ giả định:** 120 replica, mỗi 10 giây một healthcheck:

- Gần **12 healthchecks mỗi giây** trên toàn cụm.
- Nếu mỗi check gọi ba dependency, gần **36 dependency requests/giây**.
- Nếu scale lên 1.000 replica, interval 5 giây và ba dependency, gần **600 dependency requests/giây**.

Các con số là trung bình, không tính retry, timeout hoặc sự đồng bộ khi nhiều replica khởi động cùng lúc. Trong thực tế có thể có **burst** nếu nhiều container bắt đầu gần đồng thời.

### Vấn đề “thundering herd”

Nếu nhiều container cùng chạy query nặng vào database trong một khoảng thời gian ngắn, healthchecks có thể:

1. Làm database chậm.
2. Khiến chính các check khác timeout.
3. Biến hàng loạt container thành unhealthy.
4. Kích hoạt hệ thống điều phối bên ngoài loại khỏi traffic hoặc restart.
5. Tạo một đợt warmup/reconnect khác, tiếp tục gây áp lực.

Tránh vòng lặp này bằng cách dùng endpoint nhẹ, giảm dependency fan-out, chọn interval/retries hợp lý, kiểm soát concurrent startup và tối ưu chính sách điều phối. Dockerfile `HEALTHCHECK` không có một tùy chọn jitter phổ quát cho mọi môi trường; nếu cần tránh đồng bộ, thiết kế ở lớp ứng dụng/giám sát/điều phối phù hợp.

## 9. Timeout, retry và budget theo thời gian

Ví dụ:

~~~dockerfile
HEALTHCHECK --interval=20s --timeout=3s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

Một probe lý tưởng kết thúc nhanh hơn đáng kể so với `timeout=3s`. Bản thân HTTP client trong script cũng nên có timeout **nhỏ hơn** deadline của Docker để dọn tài nguyên và trả exit code rõ ràng.

### Không retry vô hạn trong một lần probe

Thiết kế không tốt:

~~~text
Healthcheck:
  while true:
    thử gọi database
    nếu lỗi: sleep 1 giây rồi thử tiếp
~~~

Khi database lỗi, hàng trăm tiến trình probe có thể tồn tại lâu và tạo tải retry. Docker đã có `interval` và `retries` để quan sát nhiều lần theo thời gian; trong một lần probe nên **fail nhanh, có giới hạn**.

### Chọn khoảng kiểm tra theo SLO

| Trường hợp | Ưu tiên | Tránh |
| --- | --- | --- |
| Service stateless cần phát hiện lỗi sớm | Endpoint local nhanh, interval vừa đủ, retries để lọc glitch. | Query E2E nặng mỗi 1 giây. |
| Database khởi động chậm | Grace/startup period hợp lý, readiness phản ánh đã sẵn sàng. | Coi mọi lỗi trong 10 giây đầu là service chết vĩnh viễn. |
| Worker batch xử lý job dài | Probe quan sát heartbeat/progress được quản lý nội bộ. | Coi “chưa hoàn tất job” là unhealthy. |
| Service nhiều dependency | Chọn dependency thiết yếu, timeout nhỏ và tín hiệu cached/bounded. | Gọi tất cả dependency theo chuỗi khi mỗi lần check. |

Không có bộ tham số `interval/retries/timeout` tối ưu chung. Cần đánh đổi **chi phí kiểm tra**, **tốc độ phát hiện** và **tần suất false alarm**.

## 10. Health endpoint HTTP nên trả gì?

Một hợp đồng tối thiểu:

~~~text
GET /health/live
  200 OK      process HTTP còn xử lý được
  503         process/service nội bộ không thể làm việc ở mức yêu cầu

GET /health/ready
  200 OK      sẵn sàng nhận traffic được định nghĩa
  503         đang khởi động/drain/thiếu dependency thiết yếu
~~~

Đây là quy ước thiết kế ứng dụng, **không phải Docker bắt buộc dùng đúng đường dẫn hay mã HTTP này**. Docker chỉ thực thi một lệnh rồi xét exit code; lệnh cần chuyển kết quả HTTP thành exit code phù hợp.

### Trả response nhỏ và ít thông tin

Ví dụ body:

~~~text
ready
~~~

Tránh trả:

- Connection string, username/password hoặc access token.
- Stack trace và thông tin môi trường nội bộ chi tiết.
- Danh sách đầy đủ node/replica/cấu trúc database.
- Nội dung bảng dữ liệu hay metrics nhạy cảm với người không có quyền.

Nếu endpoint được truy cập từ network bên ngoài, phải có network policy và authentication/authorization thích hợp. Probe chạy local qua `127.0.0.1` bên trong container thường không cần public port, nhưng nó **vẫn có thể bị các process trong cùng namespace truy cập**.

## 11. Probe chạy trong container, không phải từ máy developer

Lệnh HEALTHCHECK trong Dockerfile được Docker thực thi **ở môi trường container**, nên:

- `http://127.0.0.1:8080/health/ready` là loopback **của container đó**.
- Không cần `-p 8080:8080` nếu probe chỉ gọi server trong cùng container.
- Việc probe nội bộ thành công không bảo đảm port host được publish đúng hoặc client bên ngoài truy cập được.
- Nếu cần kiểm tra DNS/TLS/firewall từ máy khách thật, dùng monitoring từ **điểm mạng bên ngoài** thích hợp.

### Server chỉ listen loopback thì sao?

Server bind `127.0.0.1` có thể trả lời healthcheck local thành công nhưng client từ container khác hoặc host port forwarding không vào được. Đây là **false confidence** nếu bạn dùng health status để kết luận hệ thống đã phục vụ traffic.

Hãy kiểm tra **hai lớp riêng**: health nội bộ và kết nối từ consumer thật. Nếu cần service nhận traffic qua Docker network, listener thường phải bind interface phù hợp, ví dụ `0.0.0.0` cho IPv4, với network/firewall policy giới hạn phạm vi.

## 12. Dockerfile HEALTHCHECK: exec form và shell form

Ví dụ exec form:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=2s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
~~~

Điểm tốt:

- Không phụ thuộc cú pháp shell pipeline/phép nội suy shell.
- Exit code do chính script phát ra.
- Dễ kiểm tra script trong quá trình phát triển bằng `docker exec` hoặc chạy image.

Ví dụ shell form:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=2s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/health/ready || exit 1
~~~

Shell form phụ thuộc shell và `wget` có trong image, đồng thời hành vi `--spider`/status code khác nhau giữa các implementation. Dạng trên **chỉ minh họa khi image thật có wget hỗ trợ flags ấy**.

### Không cài công cụ chỉ vì một healthcheck quá nặng

Không nên thêm browser hoặc một runtime lớn vào image runtime tối giản chỉ để kiểm tra một HTTP endpoint. Nếu ứng dụng đã có một CLI kiểm tra nhẹ hoặc binary statically linked, có thể dùng nó. Với image `scratch` hoặc distroless, đừng giả định có `/bin/sh`, `curl`, `wget` hoặc Python.

Có thể dùng **multi-stage build** để copy một probe binary nhỏ vào runtime image nếu cần, rồi đo thời gian khởi chạy và mức tiêu thụ tài nguyên của binary đó.

### HEALTHCHECK kế thừa từ base image

Một image có thể đã có HEALTHCHECK. Dockerfile phía sau có thể định nghĩa HEALTHCHECK mới; nếu thật sự muốn bỏ healthcheck được kế thừa, Dockerfile hỗ trợ:

~~~dockerfile
HEALTHCHECK NONE
~~~

Chỉ vô hiệu hóa sau khi hiểu cơ chế quan sát thay thế; không dùng `HEALTHCHECK NONE` để che tình trạng ứng dụng đang lỗi.

## 13. Log của probe cũng có chi phí và rủi ro

Docker lưu thông tin kết quả healthcheck, gồm exit code và một phần output của lệnh. Có thể quan sát bằng:

~~~bash
docker inspect --format '{{json .State.Health}}' TEN_CONTAINER
docker inspect --format '{{json .State.Health.Log}}' TEN_CONTAINER
~~~

Thay `TEN_CONTAINER` bằng container thật đã có HEALTHCHECK. `.State.Health` có thể chưa hiện ra nếu image không định nghĩa healthcheck.

**Không in secrets trong output probe.** Ngay cả khi script chỉ ghi thông tin để debug, health history có thể được người có quyền inspect container xem được. Hãy chỉ ghi lý do lỗi ngắn gọn như `timeout`, `status=503`, không in response body từ dependency nhạy cảm.

Health endpoint được gọi định kỳ có thể sinh rất nhiều access logs. Để giảm tải:

- Có thể **giảm/sampling** log của các đường `/health/*` nếu chính sách audit cho phép.
- Duy trì metrics tổng hợp cho tỷ lệ check thất bại/thời gian probe thay vì ghi toàn bộ body mỗi lần.
- Không bỏ hết observability nếu hệ thống cần bằng chứng để xử lý sự cố.

Không dùng request counter trên database cho mỗi lần healthcheck chỉ để biết “đã kiểm tra bao nhiêu lần”.

## 14. Docker Compose: healthcheck và phụ thuộc lúc khởi động

Ví dụ cấu hình:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: health007-demo:1.0
    ports:
      - "127.0.0.1:18087:8080"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 15s

  observer:
    image: alpine:3.21
    command: ["sh", "-c", "echo 'api was healthy at start'; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
~~~

**Đây là ví dụ lab**, không phải stack production; `observer` chỉ chứng minh thứ tự khởi động và không gửi request nghiệp vụ.

### `depends_on: condition: service_healthy` thực hiện điều gì?

Trong phiên bản Compose hỗ trợ cú pháp này, Compose **đợi dependency báo healthy trước khi tạo/khởi động dependent service** theo quy trình điều phối. Nó **không**:

- Tự biến Docker Engine thành load balancer có readiness routing.
- Bảo đảm dependency sẽ healthy mãi sau khi khởi động.
- Tự restart toàn bộ downstream service mỗi khi dependency chuyển unhealthy.
- Thay thế retry/backoff ở phía ứng dụng khi database/network bị gián đoạn sau đó.

Khi `api` bị unhealthy **sau** khi `observer` đã chạy, `depends_on` không có nghĩa Compose sẽ liên tục dừng/restart `observer` vì trạng thái ấy.

### Restart policy là một trục khác

~~~yaml
services:
  api:
    image: health007-demo:1.0
    restart: unless-stopped
~~~

`restart` là chính sách liên quan **vòng đời container/process**. Nó không tự bảo đảm container unhealthy sẽ restart. Các controller hạ tầng khác có thể có policy riêng; luôn kiểm tra semantics của môi trường thực sự triển khai.

## 15. Lab tự chứa: health endpoint không sửa dữ liệu demo

Bài lab sử dụng Python standard library và một HTTP server nhỏ. Nó phân biệt:

- `GET /health/live`: trả kết quả nhanh và không thay đổi dữ liệu nghiệp vụ.
- `GET /health/ready`: trả `503` trong vài giây khởi động, sau đó `200`.
- `GET /demo/count`: đọc số hành động demo đã thực hiện.
- `POST /demo/action`: **cố ý thay đổi** bộ đếm để chứng minh chỉ thao tác nghiệp vụ mới được quyền đổi state; HEALTHCHECK **không bao giờ gọi POST**.

**Điều kiện:** Docker Engine Linux containers trên máy lab được phép; có thể pull `python:3.12-alpine`, host port `18087/tcp` trống, không chạy trên context production. Lab không có database, không ghi file dữ liệu, không gọi upstream. Bộ đếm demo **chỉ nằm trong RAM** của process và mất khi container bị xóa.

### Cấu trúc thư mục

~~~text
health007-lab/
├── Dockerfile
├── server.py
├── healthcheck.py
└── .dockerignore
~~~

Các lệnh có dấu `\` nối dòng trong bài dành cho Bash/Zsh. Trong PowerShell, viết cùng lệnh Docker trên một dòng hoặc dùng cú pháp nối dòng tương ứng của PowerShell, không chép nguyên dấu `\`.

## 16. File `server.py`: tách health và nghiệp vụ

~~~python
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


STARTED = time.monotonic()
READY_AFTER = float(os.getenv("READY_AFTER_SECONDS", "8"))
FORCE_NOT_READY = os.getenv("FORCE_NOT_READY", "0") == "1"

ACTION_COUNT = 0
ACTION_LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health/live":
            # Chỉ quan sát khả năng HTTP handler còn phản hồi.
            return self.reply(200, "alive\n")

        if path == "/health/ready":
            # Không tạo đơn hàng, không ghi DB, không gọi dependency.
            initialized = time.monotonic() - STARTED >= READY_AFTER
            if initialized and not FORCE_NOT_READY:
                return self.reply(200, "ready\n")
            return self.reply(503, "not-ready\n")

        if path == "/demo/count":
            with ACTION_LOCK:
                value = ACTION_COUNT
            return self.reply(200, f"actions={value}\n")

        return self.reply(404, "not-found\n")

    def do_POST(self):
        global ACTION_COUNT
        if urlsplit(self.path).path != "/demo/action":
            return self.reply(404, "not-found\n")
        # Chỉ endpoint nghiệp vụ demo này mới làm thay đổi state.
        with ACTION_LOCK:
            ACTION_COUNT += 1
            value = ACTION_COUNT
        return self.reply(200, f"actions={value}\n")

    def log_message(self, format_string, *args):
        # Giảm access log lặp lại từ health endpoint trong bài lab.
        if urlsplit(self.path).path.startswith("/health/"):
            return
        super().log_message(format_string, *args)


print("server listening on 0.0.0.0:8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

### Vì sao ví dụ này phù hợp để học?

1. Hai health endpoint là **GET** với các phép đọc nhỏ, không gọi `do_POST`.
2. Readiness chỉ đọc thời gian monotonic và một cấu hình môi trường để mô phỏng startup, không “khởi tạo lại” ứng dụng trong mỗi request.
3. Bộ đếm `ACTION_COUNT` chỉ thay đổi trong `POST /demo/action`; `GET /demo/count` cho phép kiểm tra giá trị.
4. `log_message` hạn chế log định kỳ của health endpoint, nhưng không cản log request thông thường.
5. Server listen `0.0.0.0:8080` **bên trong container**; port được giới hạn ở host loopback trong lab.

**Giới hạn của mô hình:** Một HTTP server chỉ phản hồi local không đại diện cho toàn bộ dependency hay bảo đảm tính đúng đắn của ứng dụng. Code không có authentication cho đường demo POST, vì vậy **không được triển khai công khai**; đây chỉ là thí nghiệm local về side effect và readiness.

## 17. File `healthcheck.py`: timeout và giới hạn response

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


URL = "http://127.0.0.1:8080/health/ready"

try:
    # Timeout nhỏ hơn --timeout của Docker.
    with urlopen(URL, timeout=1.0) as response:
        body = response.read(16)
        ok = response.status == 200 and body == b"ready\n"
except (URLError, TimeoutError, OSError) as error:
    # Không in URL chứa token, dữ liệu nghiệp vụ hoặc response body.
    print(f"not-ready: {type(error).__name__}", flush=True)
    sys.exit(1)

sys.exit(0 if ok else 1)
~~~

**Điểm thiết kế:**

- Gọi loopback của **chính container**; không cần DNS hay published host port.
- Không retry trong script; Docker sẽ lặp lại check theo interval/retries.
- Đọc tối đa 16 byte từ một response rất nhỏ; không download payload lớn.
- Chỉ trả exit `0` khi nhận đúng `200` và body dự kiến.
- Khi `503`/connection refused/timeout, trả exit `1`; output chỉ là loại lỗi, không rò rỉ response body.

Python interpreter được khởi động cho mỗi lần healthcheck vẫn có overhead. Với workload cực lớn và rất nhiều replica, hãy đo overhead này; có thể thay bằng probe binary nhỏ hoặc API kiểm tra được tối ưu hơn. Đây là lựa chọn đơn giản, dễ đọc cho bài lab chứ không phải khẳng định Python là giải pháp nhẹ nhất.

## 18. Dockerfile: kiểm tra readiness sau giai đoạn startup

Nội dung `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY server.py healthcheck.py ./
USER 10001:10001

EXPOSE 8080/tcp

HEALTHCHECK --interval=5s --timeout=2s --start-period=15s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

CMD ["python", "-u", "server.py"]
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

### Đọc cấu hình lab

| Thành phần | Ý nghĩa |
| --- | --- |
| `USER 10001:10001` | Process không chạy root, không cần quyền đặc biệt để listen port 8080. |
| `EXPOSE 8080/tcp` | Metadata mô tả listener; không tự publish. |
| `interval=5s` | Tần suất ngắn để quan sát trạng thái trong lab; production phải sizing lại. |
| `timeout=2s` | Docker không để một probe treo vô hạn. |
| `start-period=15s` | Grace cho startup 8 giây giả định của demo. |
| `retries=3` | Cần nhiều lần thất bại liên tiếp sau khi xét grace mới unhealthy. |
| `CMD ["python", ...]` | Không phụ thuộc shell có `curl` hay `wget`. |

Server Python không ghi file hệ thống nên có thể chạy non-root trong ví dụ này. Không thay thời gian thật của ứng dụng bằng một số `start-period` ngẫu nhiên; cần quan sát và điều chỉnh cho workflow deployment thực.

## 19. Lab: build và quan sát `starting → healthy`

### Bước 1 — Kiểm tra Engine và tài nguyên đang tồn tại

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker ps -a --filter name=health007-app
docker image ls health007-demo
~~~

Chỉ dùng Docker Engine lab. Nếu tên image/container `health007-app` đã thuộc công việc khác, chọn một bộ tên riêng cho toàn bộ lab; không xóa tài nguyên không thuộc bài.

### Bước 2 — Build

Trong thư mục `health007-lab`:

~~~bash
docker build -t health007-demo:1.0 .

# Kiểm tra HEALTHCHECK đã được đưa vào image configuration.
docker image inspect \
  --format '{{json .Config.Healthcheck}}' health007-demo:1.0
~~~

### Bước 3 — Chạy server

~~~bash
docker run -d --name health007-app \
  --publish 127.0.0.1:18087:8080 \
  health007-demo:1.0
~~~

### Bước 4 — Theo dõi health status

~~~bash
docker ps --filter name=health007-app

docker inspect --format '{{json .State.Health}}' health007-app

docker inspect --format '{{.State.Health.Status}}' health007-app
~~~

Khi mới khởi động, status có thể là `starting`. Sau khoảng startup của ứng dụng và lần check thành công, trạng thái chuyển thành `healthy`. Thời điểm chính xác tùy lịch Docker, tốc độ startup và môi trường.

**Quan sát đủ thời gian:** Đừng kết luận “healthcheck sai” nếu vừa `docker run -d` một giây đã thấy `starting`; Docker cần thời gian cho probe đầu tiên và startup của ứng dụng.

### Bước 5 — Đối chiếu request HTTP

Trên host local (Linux/macOS có curl):

~~~bash
curl -i http://127.0.0.1:18087/health/live
curl -i http://127.0.0.1:18087/health/ready
curl -s http://127.0.0.1:18087/demo/count
~~~

Trong Windows PowerShell, dùng `curl.exe` khi cần thay cho alias `curl`.

Kết quả ví dụ:

~~~text
GET /health/live  -> 200 alive
GET /health/ready -> 503 not-ready (lúc khởi động)
GET /health/ready -> 200 ready     (sau khi startup xong)
GET /demo/count   -> actions=0
~~~

Status readiness chỉ đổi dựa vào thời gian/biến môi trường, không có thao tác tạo dữ liệu nghiệp vụ.

## 20. Lab: chứng minh healthcheck không thay đổi dữ liệu

Sau khi container đã chạy qua vài lần probe:

~~~bash
curl -s http://127.0.0.1:18087/demo/count
docker inspect --format '{{.State.Health.Status}}' health007-app
curl -s http://127.0.0.1:18087/demo/count
~~~

Cả hai lần đọc bộ đếm đều nên là:

~~~text
actions=0
~~~

**Lý do:** `GET /health/ready` và `GET /health/live` không thực hiện action hay cập nhật bộ đếm. Số lượng lần check tăng không làm `ACTION_COUNT` tăng.

### Một thay đổi có chủ đích để đối chiếu

Chỉ trong lab local, thực hiện **một POST nghiệp vụ demo**:

~~~bash
curl -s -X POST http://127.0.0.1:18087/demo/action
curl -s http://127.0.0.1:18087/demo/count
~~~

Kết quả:

~~~text
actions=1
~~~

Chạy thêm nhiều lần đọc health status hoặc chờ Docker HEALTHCHECK định kỳ: `actions=1` vẫn không tự tăng. Giá trị này chỉ thay đổi nếu một client chủ động gửi `POST /demo/action`.

**Quan trọng:** POST trong bước này là **thao tác kiểm thử có chủ đích** vào bộ đếm RAM của lab, không phải hành vi của healthcheck. Không áp dụng POST tương đương tới dữ liệu production để “kiểm tra nhanh”.

## 21. Lab: mô phỏng readiness thất bại mà không sửa DB

Để hiểu `unhealthy`, ta tạo container **mới** với biến môi trường khiến readiness luôn trả `503`. Không sửa file hay database và không ảnh hưởng container lab trước đó.

### Bước 1 — Kiểm tra tên chưa được sử dụng

~~~bash
docker ps -a --filter name=health007-not-ready
~~~

Nếu tên đã được sử dụng ngoài lab, đổi tên trước khi tiếp tục.

### Bước 2 — Tạo container mô phỏng

~~~bash
docker run -d --name health007-not-ready \
  --env FORCE_NOT_READY=1 \
  --health-interval=5s \
  --health-timeout=2s \
  --health-start-period=5s \
  --health-retries=2 \
  health007-demo:1.0
~~~

Không cần publish host port: Docker healthcheck gọi loopback **bên trong container**. Container vẫn chạy HTTP server; chỉ endpoint readiness trả `503` liên tục.

### Bước 3 — Theo dõi sau nhiều chu kỳ

~~~bash
docker ps --filter name=health007-not-ready
docker inspect --format '{{json .State.Health}}' health007-not-ready
docker inspect --format '{{.State.Running}}' health007-not-ready
~~~

Sau khi có đủ số lần check thất bại và qua grace period, trạng thái có thể thành `unhealthy`, trong khi `State.Running` vẫn là `true`. Đây là minh họa quan trọng cho **sự khác biệt giữa health status và trạng thái tiến trình**.

### Bước 4 — Xem lịch sử thất bại

~~~bash
docker inspect --format '{{json .State.Health.Log}}' health007-not-ready
docker logs --tail 30 health007-not-ready
~~~

Health history có thể ghi các lần `exit=1` hoặc thông báo ngắn về lỗi HTTP 503. Log server được giữ ít hơn ở đường health để giảm spam, nên lịch sử health của Docker là nguồn tham khảo hữu ích.

### Bước 5 — Dọn chính container lab

~~~bash
docker stop health007-not-ready health007-app
docker rm health007-not-ready health007-app
~~~

Chỉ xóa những container thực sự do bạn đã tạo; nếu làm một phần lab thì sửa danh sách cho đúng. Khi không còn container dùng image lab:

~~~bash
docker image rm health007-demo:1.0
~~~

Không dùng `docker system prune -a` hoặc `docker rm -f` trên Docker Engine dùng chung để dọn một bài thực hành.

## 22. Lab mở rộng: Compose chờ service healthy tại startup

Từ thư mục `health007-lab` đã có Dockerfile và Python files, tạo `compose.yaml`:

~~~yaml
services:
  api:
    build: .
    image: health007-demo:1.0
    ports:
      - "127.0.0.1:18087:8080"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      start_period: 15s
      retries: 3

  observer:
    image: alpine:3.21
    command: ["sh", "-c", "echo 'api ready at startup'; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
~~~

Chạy trên Engine lab sau khi đã dọn `health007-app` để tránh xung đột cổng 18087:

~~~bash
docker compose -p health007demo config
docker compose -p health007demo up -d --build
docker compose -p health007demo ps
docker compose -p health007demo logs --tail 30
~~~

`observer` chỉ được tạo/khởi động theo quy tắc `service_healthy` khi `api` đạt healthy ở giai đoạn startup. Nó không tự test endpoint nghiệp vụ; đây là ví dụ về **thứ tự và điều kiện khởi động**.

Dọn:

~~~bash
docker compose -p health007demo down
~~~

**Không suy ra từ ví dụ:** Nếu `api` unhealthy sau một giờ hoạt động, `observer` sẽ tự bị restart. Compose không biến `depends_on` thành cơ chế giám sát dependency liên tục.

## 23. Probe HTTP sai cách: mẫu không nên sao chép

### 23.1. Gọi endpoint thay đổi dữ liệu

~~~dockerfile
# KHÔNG NÊN: endpoint tạo bản ghi mỗi lần check.
HEALTHCHECK CMD curl -fsS http://127.0.0.1:8080/api/create-test-order
~~~

**Sai:** Mỗi lần kiểm tra có thể tạo dữ liệu, gửi event, thay đổi bảng hoặc kích hoạt side effect. HTTP GET không bảo vệ bạn nếu handler không tuân thủ tính an toàn của GET.

**Đúng hơn:** Dùng đường `/health/ready` chỉ đọc trạng thái và đã xác minh không đi vào đường ghi.

### 23.2. Chạy query quét toàn bảng

~~~text
Mỗi 5 giây, trên mỗi replica:
  SELECT COUNT(*) FROM audit_events;
~~~

Nếu bảng rất lớn, query có thể tiêu thụ I/O/CPU đáng kể hoặc gây lock/đụng cache tùy DB/query plan. Healthcheck không phải nơi benchmark database.

**Đúng hơn:** Nếu DB là dependency thiết yếu, dùng một tín hiệu rẻ, có timeout và có thể cache ở ứng dụng; đánh giá liệu cần query database ở mọi lần probe hay không. Một truy vấn `SELECT 1` thường nhẹ hơn, nhưng trên nhiều replica vẫn tạo tải nếu mỗi lần mở connection mới.

### 23.3. Gọi nhiều upstream nối tiếp

~~~text
Healthcheck:
  call-auth-service
  call-payment-service
  call-email-service
  call-analytics-service
~~~

Khi một upstream chậm, toàn bộ check kéo dài và có thể fail dù API vẫn đáp ứng traffic chủ yếu. Đồng thời các request được nhân theo số replica.

**Đúng hơn:** Chỉ kiểm tra những dependency thiết yếu đối với mục đích readiness, giới hạn timeout, dùng circuit-breaker/trạng thái sẵn có và cho phép degrade nếu nghiệp vụ hỗ trợ.

### 23.4. Shell pipeline che exit code

~~~dockerfile
# KHÔNG NÊN: có thể che kết quả lệnh kiểm tra.
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health | cat
~~~

Trong một số shell, exit code của pipeline là exit code của lệnh cuối; `cat` có thể thành công dù `curl` thất bại.

**Đúng hơn:** Gọi trực tiếp chương trình probe với exit code xác định hoặc dùng script có kiểm soát lỗi, không nối pipeline tùy tiện.

### 23.5. Cài package trong mỗi lần check

~~~dockerfile
# KHÔNG NÊN: phụ thuộc Internet/package manager và thay đổi filesystem.
HEALTHCHECK CMD apk add --no-cache curl && curl -f http://127.0.0.1:8080/health
~~~

**Sai:** Healthcheck phải chạy lặp lại; mỗi lần cài package vừa tốn thời gian/network vừa thay đổi dữ liệu container. Nếu cần công cụ, đóng gói vào image khi build hoặc dùng probe binary nhỏ có sẵn.

## 24. Kiểm thử không side effect ở cấp ứng dụng

Chỉ có mã health endpoint “trông như read-only” chưa đủ. Cần bảo vệ tính chất đó bằng **test**.

### Các kiểu test hữu ích

| Test | Điều cần chứng minh |
| --- | --- |
| **Unit test** | Handler `/health/live`/`/health/ready` không gọi repository method ghi. |
| **Integration test với DB giả/lab** | Gọi health nhiều lần không làm tăng row count, sequence hoặc version nghiệp vụ. |
| **Mock dependency** | Probe không gọi service thanh toán/email/queue consume. |
| **Load test nhẹ** | Khi có nhiều replica, CPU, DB connections và latency của probe vẫn trong budget. |
| **Startup test** | Trước init: not ready; sau init: ready; không cần thực hiện migration trong probe. |
| **Failure injection** | Khi một dependency thiết yếu lỗi, status phù hợp và không tạo retry storm. |
| **Security test** | Health endpoint không lộ secret, metadata nội bộ hoặc cho phép ghi thông qua GET. |

Trong bài lab, kiểm tra `/demo/count` trước và sau nhiều lần gọi `/health/ready` là một hình thức đơn giản để quan sát tính không thay đổi state.

Với ứng dụng thật, phải kiểm tra cả **side effect gián tiếp**: middleware làm mới session, auto-create user, audit table write, queue polling, cache warmup hoặc background task được kích hoạt bởi request.

## 25. Healthcheck từ ngoài container vẫn cần thiết

HEALTHCHECK trong container nhìn thấy **môi trường cục bộ**; nó không chứng minh mọi khía cạnh của hạ tầng bên ngoài hoạt động.

Ví dụ:

| Loại kiểm tra | Chạy từ đâu? | Phát hiện được |
| --- | --- | --- |
| Docker HEALTHCHECK local | Trong network namespace/container | Listener/handler nội bộ, startup state cơ bản. |
| Request từ container khác | Cùng Docker/Compose network | DNS service name, routing nội bộ, port/container network. |
| Request từ host | Host của Docker Engine | Port publishing và host-side forwarding. |
| Synthetic monitoring bên ngoài | Vùng mạng tương tự người dùng | DNS public, TLS, ingress, reverse proxy, authentication, đường đi thực tế. |
| E2E test cô lập | Pipeline/staging/monitoring theo lịch | Luồng nghiệp vụ nhiều thành phần và correctness. |

**Không dùng một probe để thay thế mọi tầng.** Thay vì làm Docker HEALTHCHECK thành một bài E2E nặng, hãy đặt các phép đo bổ sung ở những lớp có tần suất, timeout và quyền riêng phù hợp.

Với production, synthetic transaction thay đổi dữ liệu nên dùng tài khoản và môi trường riêng, dữ liệu test có lifecycle rõ, rate thấp, cleanup được kiểm chứng và không gây ảnh hưởng khách hàng.

## 26. Các tình huống Docker Desktop và Docker context từ xa

Khi Docker CLI kết nối đến Docker Desktop hoặc remote daemon:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
~~~

**Chú ý:**

- Docker healthcheck chạy trong container của **daemon đang quản lý container**, không chạy trên laptop chỉ vì bạn gõ `docker inspect` từ laptop.
- URL `127.0.0.1` trong healthcheck là loopback container. URL `127.0.0.1` trong `curl` của host là loopback **máy đang chạy curl**.
- Docker Desktop có Linux VM/backend riêng, có thể có khác biệt startup time, resource limit và network forwarding.
- `docker ps`/`docker inspect` chỉ cho bạn biết trạng thái trên Docker Engine của **context đang chọn**; đừng trộn output từ staging/production.
- Container chạy trên remote Docker Engine có thể healthy nhưng laptop vẫn không tới được host-published port nếu không có tuyến mạng/tunnel phù hợp.

Khi debug, ghi rõ **vị trí của request**, container ID, Docker context, host/port, health status và thời điểm kiểm tra.

## 27. Bảo mật và ranh giới quyền của probe

Healthcheck là code được thực thi định kỳ trong container, nên cần xét quyền:

- Chạy với **USER non-root** của image khi phù hợp; không cấp quyền admin để có thể `curl` một endpoint.
- Không lưu credentials trong HEALTHCHECK command hoặc URL; command và health output có thể xuất hiện trong image metadata/inspect/logs.
- Không lấy health endpoint làm một kênh chạy lệnh quản trị, migration hoặc kết nối cloud có quyền rộng.
- Nếu readiness cần thông tin dependency có xác thực, cân nhắc tín hiệu nội bộ ứng dụng hoặc token/service identity scope tối thiểu; không đưa key vào Dockerfile.
- Không expose detailed health endpoint chứa stack trace ra public network.
- Không tùy tiện bật `--privileged`, `--network host` hoặc tắt TLS vì probe báo lỗi.
- Bảo vệ khỏi DoS: một endpoint health nặng có thể bị lợi dụng nếu truy cập công khai.
- Giữ health checks **idempotent, bounded, observable**; giám sát được tần suất và lỗi mà không in dữ liệu nhạy cảm.

## 28. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và cách xử lý |
| --- | --- | --- |
| Container `Up` nhưng `unhealthy` | Probe fail dù process chính vẫn sống. | Đọc `.State.Health.Log`, exit code, request local và readiness contract. |
| Health status mãi `starting` | Startup chưa xong, check chưa thành công hoặc grace chưa hết. | Đọc thời gian và logs; kiểm tra `interval/start-period`, khởi động thật. |
| Healthcheck luôn fail vì `curl: not found` | Image runtime không có curl. | Đóng gói probe phù hợp hoặc dùng công cụ đã có; không install trong mỗi check. |
| Check thành công trên host nhưng fail trong container | `localhost` hoặc network/DNS của hai môi trường khác nhau. | Chạy probe trong đúng container, kiểm tra listener và endpoint. |
| Healthcheck healthy nhưng người dùng không truy cập được | Probe local không kiểm tra host publish, proxy, DNS public/TLS. | Test từ host/client thật và tầng ingress. |
| Healthcheck báo unhealthy khi DB chậm nhưng API vẫn xử lý một phần | Readiness phụ thuộc quá nhiều, chưa phân biệt degradable/essential. | Tối giản dependency criteria và thiết kế graceful degradation. |
| DB load tăng mỗi khi scale replica | Probe mở DB connection/query mỗi lần. | Đo số lần probe × replicas, giảm fan-out, dùng state nhẹ/bounded. |
| Endpoint health tạo thêm record trong database | Có side effect trong handler/middleware. | Tách đường ghi, test DB row/transaction, không gọi action từ probe. |
| Healthcheck tự tạo session khi gọi GET | Middleware/session refresh hoặc audit update. | Exempt health route khỏi session nghiệp vụ, kiểm tra side effects. |
| Healthcheck bị timeout khi ứng dụng vẫn chạy | Event loop quá tải, probe nặng hoặc timeout quá ngắn. | Đo latency, CPU, queue, probe overhead; sizing timeout/retries. |
| Probe bị treo lâu và tồn tại nhiều process | Retry trong script hoặc gọi dependency không timeout. | Thêm deadline, bỏ vòng retry vô hạn, dùng timeout Docker + client. |
| `start-period` không ngăn mọi lần unhealthy | Đã có check thành công trong grace, sau đó fail liên tiếp. | Hiểu trạng thái success/failure; xem Health.Log và startup contract. |
| `unhealthy` nhưng container không restart | Docker restart policy không tự xử lý health failure. | Xác minh controller/orchestrator, thiết kế remediation riêng. |
| Compose service dependent khởi động trước khi API ready | Chưa dùng `service_healthy` hoặc probe không phản ánh readiness. | Kiểm tra Compose config, service condition và startup state. |
| Compose dependent vẫn chạy khi API unhealthy | `depends_on` không giám sát/restart liên tục sau startup. | Ứng dụng dependent cần retry/backoff và self-healing phù hợp. |
| Probe output chứa token/response nhạy cảm | Script in URL, header hoặc body vào health log. | Xóa secret khỏi logs, rotate token lộ, giảm thông tin output. |
| Browser/worker bị crash khi probe chạy dày | Probe tốn CPU/RAM/FD hoặc kích hoạt task nặng. | Profile và đo budget, thay bằng tín hiệu nội bộ nhẹ. |
| Health state không có trong inspect | Image không khai báo HEALTHCHECK hoặc bị disable/override. | Kiểm tra `.Config.Healthcheck`, container creation config. |
| Healthy nhưng business E2E vẫn fail | Health chỉ kiểm tra một tập tín hiệu hạn chế. | Tạo monitoring/E2E test riêng, không nhồi toàn bộ vào check nội bộ. |

### Quy trình điều tra ngắn

1. **Đúng Engine/container?** `docker context show`, `docker ps -a`.
2. **Có HEALTHCHECK không?** `docker image inspect` và `docker container inspect`.
3. **Kết quả thực?** `.State.Health.Status`, `.State.Health.Log`, exit code/timeout.
4. **Lệnh probe chạy ở đâu?** Có công cụ/script? `localhost` của container nào?
5. **Handler làm gì?** Có query/ghi/đụng queue, middleware hoặc network fan-out?
6. **Tải thực?** Số replica × frequency × external calls; đo latency/CPU/DB.
7. **Ai dùng health status?** Compose dependency, operator hay controller restart?
8. **Khắc phục đúng tầng**, rồi test startup, failure, recovery và tính không side effect.

## 29. Case study: healthcheck làm sập database khi mở rộng replica

Một hệ thống có 30 replica, mỗi replica chạy Docker healthcheck mỗi 5 giây. Endpoint `GET /health`:

1. Tạo connection mới tới PostgreSQL.
2. Chạy `SELECT COUNT(*) FROM orders` trên bảng giao dịch lớn.
3. Ghi thời điểm kiểm tra vào bảng `system_status`.
4. Trả `200` nếu toàn bộ thao tác thành công.

Trong giờ cao điểm, database bận và healthcheck chậm. Nhiều replica báo unhealthy, controller bên ngoài khởi động lại một phần workload, khiến connection storm tăng.

**Phân tích nguyên nhân:**

- Probe nặng hơn mức cần thiết để xác định một API có thể nhận request.
- Tần suất trên cụm tạo nhiều query và transaction không phục vụ người dùng.
- Health endpoint **ghi state** và có thể cạnh tranh lock/IO với request thật.
- Controller dùng health status làm tín hiệu self-healing, dẫn đến vòng lặp phản hồi.

**Hướng cải thiện:**

- Liveness chỉ đọc health của event loop/process.
- Readiness đọc trạng thái init và tín hiệu tối thiểu của dependency thiết yếu, có timeout và freshness policy.
- Xóa thao tác ghi `system_status` khỏi handler health.
- Dời kiểm tra DB phức tạp sang monitoring riêng với tần suất thấp.
- Chọn interval/retries, giới hạn startup concurrency và tránh restart cascade.
- Load test số replica lớn và so sánh database CPU/queries/locks trước–sau.

**Thước đo thành công:** Healthcheck dưới budget thời gian/CPU, không còn bản ghi nghiệp vụ phát sinh từ probe, DB không bị tăng tải đáng kể do scale số replica và hệ thống phân biệt đúng lỗi local so với dependency.

## 30. Case study: health endpoint âm thầm tạo dữ liệu

Một service tích hợp thanh toán có endpoint `GET /health` được lập trình viên viết bằng cách tái sử dụng “tạo giao dịch 0 đồng để xem payment gateway có hoạt động không”.

Ban đầu, endpoint chạy mỗi 30 giây trên một container nên ít người chú ý. Khi lên nhiều replica, nó tạo lượng lớn giao dịch giả và event audit, dù hầu hết được hủy sau đó.

**Vấn đề:** “Hủy giao dịch” không xóa được mọi side effect: gateway có thể vẫn ghi event, tạo ID, gửi webhook hoặc tính phí API. Đây là ví dụ tại sao **không dùng business workflow để làm Docker HEALTHCHECK**.

**Sửa thiết kế:**

- `/health/live` kiểm tra process local.
- `/health/ready` dùng tín hiệu init và trạng thái connection/circuit breaker tối thiểu theo yêu cầu nhận traffic.
- Payment sandbox synthetic test được tách sang một job riêng, có credentials/dữ liệu test và lịch chạy phù hợp, không dùng live payment API cho mỗi probe.
- Viết test bảo vệ quy tắc: gọi health N lần **không tạo giao dịch, webhook, message queue hoặc thay đổi dữ liệu**.
- Giới hạn quyền truy cập và output của health route.

**Bài học:** Một endpoint health có thể trả `200` liên tục nhưng lại chính là nguyên nhân khiến hệ thống phát sinh chi phí và dữ liệu ngoài ý muốn.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** `docker ps` báo `Up` có đồng nghĩa API sẵn sàng nhận request nghiệp vụ không?

*Gợi ý:* Không. Nó chỉ biểu thị trạng thái container/process, không chứng minh readiness.

**Câu 2.** Với `HEALTHCHECK --start-period=30s`, Docker có hoàn toàn không chạy probe trong 30 giây đầu không?

*Gợi ý:* Không. Probe vẫn có thể chạy; các thất bại trong grace thường chưa được tính, và một thành công sớm có thể kết thúc giai đoạn miễn trừ thất bại.

**Câu 3.** Docker Engine độc lập có tự restart container đang chạy khi health status thành `unhealthy` không?

*Gợi ý:* Không theo mặc định. Health status và restart policy là hai cơ chế khác nhau.

**Câu 4.** Tại sao `GET /health` có thể gây thay đổi dữ liệu dù dùng HTTP GET?

*Gợi ý:* Handler hoặc middleware có thể ghi DB, tạo session, consume queue hoặc gọi business action; method GET không tự bảo đảm code tuân thủ safe semantics.

**Câu 5.** Một healthcheck gọi ba upstream mỗi 5 giây và có 1.000 replica. Tải dependency trung bình khoảng bao nhiêu?

*Gợi ý:* Gần `1000 × 3 / 5 = 600` request/s, chưa tính burst/retry.

**Câu 6.** Một HTTP probe local `127.0.0.1:8080` thành công có chứng minh người dùng từ Internet truy cập được ứng dụng không?

*Gợi ý:* Không. Port mapping, DNS, TLS, firewall và ingress phải được kiểm tra từ điểm mạng khác.

**Câu 7.** Vì sao không nên gọi một workflow tạo rồi xóa bản ghi thử trong mỗi HEALTHCHECK?

*Gợi ý:* Nó vẫn có thể tạo ID, transaction log, event, lock, webhook hoặc chi phí không thể đảo ngược hoàn toàn.

**Câu 8.** Một probe script không có timeout khi gọi DB. Docker `--timeout` đã đặt thì có cần client timeout nữa không?

*Gợi ý:* Nên có. Client timeout ngắn hơn giúp đóng tài nguyên/ghi kết quả rõ ràng; Docker deadline là lớp bảo vệ ngoài.

**Câu 9.** Healthcheck của image `scratch` gọi `curl` nhưng luôn lỗi. Cần khắc phục thế nào?

*Gợi ý:* Image không có curl; dùng binary/script probe thực sự đóng gói trong image hoặc cơ chế quan sát thích hợp, không mặc định có shell.

**Câu 10.** `depends_on: condition: service_healthy` có tự bảo đảm service dependent restart mỗi khi dependency unhealthy về sau không?

*Gợi ý:* Không. Nó chủ yếu điều khiển điều kiện khởi động; ứng dụng vẫn phải có retry/backoff.

**Câu 11.** Trong lab, sau 20 lần healthcheck, `GET /demo/count` vẫn trả `actions=0`. Điều gì được chứng minh?

*Gợi ý:* Trong mô hình lab, handler health không gọi action làm tăng bộ đếm. Với hệ thống thật còn phải kiểm tra side effect gián tiếp.

**Câu 12.** Nếu readiness fail do analytics service tạm ngưng nhưng API vẫn xử lý checkout bình thường, nên xem lại điều gì?

*Gợi ý:* Phân loại dependency thiết yếu và degradable; readiness không nên thất bại bởi mọi dependency phụ.

## 32. Checklist trước khi phát hành HEALTHCHECK

- [ ] Đã phân biệt nhu cầu **liveness, readiness, startup và functional E2E test**.
- [ ] Định nghĩa rõ “healthy” dùng để làm gì và ai tiêu thụ kết quả.
- [ ] Probe không tạo, sửa, xóa dữ liệu nghiệp vụ; không consume/ack queue.
- [ ] Middleware của health route không tạo session hoặc transaction ngoài ý muốn.
- [ ] Không chạy migration, cache rebuild, package install hay browser process trong probe.
- [ ] Mỗi check có deadline rõ; client timeout nhỏ hơn timeout Docker.
- [ ] `interval` và `retries` được chọn theo tải và tốc độ phát hiện, không đặt quá dày theo mặc định.
- [ ] `start-period` đủ phù hợp với startup thực và đã hiểu cách tính kết quả trong grace.
- [ ] Không gọi quá nhiều dependency; chỉ kiểm tra mức thiết yếu và chi phí thấp.
- [ ] Đã tính tải probe theo số replica và kiểm tra burst khi deploy hàng loạt.
- [ ] Lệnh probe/công cụ có sẵn trong runtime image, exit code 0/1 rõ ràng.
- [ ] `docker inspect .State.Health` và Health.Log được kiểm tra ở đúng Docker context.
- [ ] Probe output/log không lộ secret, stack trace hoặc dữ liệu nhạy cảm.
- [ ] Docker Compose `service_healthy`/restart policy được hiểu đúng giới hạn.
- [ ] Có monitoring từ host/network bên ngoài và E2E test riêng khi cần.
- [ ] Đã thử tình huống startup chậm, dependency lỗi, recovery và falsy/false healthy.
- [ ] Health endpoint được bảo vệ trước truy cập ngoài ý muốn và DoS.
- [ ] Đã kiểm tra hiệu năng của chính lệnh healthcheck trên số replica dự kiến.

## 33. Tổng kết

**Healthcheck phải giúp xác định trạng thái ứng dụng, không được trở thành nguồn gây tải hoặc làm biến đổi dữ liệu.** Trong Docker, `HEALTHCHECK` chạy định kỳ trong container và chuyển kết quả lệnh thành trạng thái `starting`, `healthy` hoặc `unhealthy`. Bạn cần chọn thời gian, timeout, retries và startup grace hợp lý, đồng thời hiểu Docker Engine **không tự restart container chỉ vì unhealthy**.

Một thiết kế bền vững thường có **liveness nhẹ**, **readiness phù hợp với khả năng phục vụ thực tế**, **startup được kiểm soát độc lập** và các bài kiểm tra E2E đặt ở lớp quan sát riêng với tần suất thấp. Đường health không được tạo giao dịch, sửa database, consume queue hay kích hoạt migration; chi phí CPU/DB/network và log phải được giới hạn theo số lượng replica.

Quy trình nên ghi nhớ: **định nghĩa tín hiệu cần thiết → viết probe read-only, bounded → cấu hình HEALTHCHECK → kiểm tra trạng thái và logs → mô phỏng lỗi/startup → đo tải theo quy mô → xác minh không có side effect**. Đây là nền tảng vận hành Dockerfile, Compose và hệ thống triển khai container an toàn, dễ quan sát và ít gây lỗi dây chuyền.

## Tài liệu tham khảo chính thức

- [Docker Docs — Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck): cú pháp `HEALTHCHECK`, exit code, trạng thái, interval, timeout, start period và retries.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn `--health-*`, giới hạn và hành vi container.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc trạng thái container, cấu hình và lịch sử healthcheck.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): ngữ nghĩa restart policy và vòng đời container.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và `service_healthy`.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `healthcheck`, `depends_on`, `restart`.
- [Docker Docs — Docker networking](https://docs.docker.com/engine/network/): network namespace và loopback của container.
- [RFC 9110 — HTTP safe methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-safe-methods): tính an toàn theo ngữ nghĩa của HTTP GET và trách nhiệm của server.
