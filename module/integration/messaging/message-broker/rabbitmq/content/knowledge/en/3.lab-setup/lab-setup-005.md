# Bật Management Plugin và kiểm tra node sẵn sàng

> **Chương:** Môi trường thực hành  
> **Bài lab:** Bật Management Plugin và kiểm tra node sẵn sàng  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, thực hành exchange, queue, binding, routing, Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue và vận hành.

## 1. Mục tiêu và kết quả cần đạt

Kết thúc bài thực hành, bạn có thể:

1. Bật plugin `rabbitmq_management` trên RabbitMQ đã cài hoặc khởi chạy container đã tích hợp sẵn plugin.
2. Mở Management UI, đăng nhập bằng tài khoản được cấp quyền và phân biệt cổng HTTP với cổng AMQP.
3. Xác nhận node đang chạy, HTTP listener và AMQP listener hoạt động, không có alarm tài nguyên, đồng thời đọc trạng thái readiness bằng HTTP API.
4. Diễn giải các trường hợp `200`, `401`, `403`, `503`, lỗi kết nối; biết khi nào node chưa đủ điều kiện để ứng dụng Java/Spring AMQP kết nối.
5. Ghi lại bằng chứng hoàn thành bài lab và nêu được các lưu ý bảo mật khi triển khai nhiều node.

**Điều kiện hoàn thành:** truy cập được Management UI qua cổng HTTP, kiểm tra được listener AMQP, đọc HTTP API bằng tài khoản hợp lệ và endpoint `ready-to-serve-clients` trả `200 OK`. Đồng thời, công cụ diagnostics không báo alarm tài nguyên trên node được kiểm tra. Đây là bước chuẩn bị trước khi làm lab publisher/consumer.

## 2. Management Plugin làm gì, và không làm gì?

`rabbitmq_management` là plugin đi kèm bản phân phối RabbitMQ, cung cấp:

- **Management UI:** giao diện web để xem connections, channels, exchanges, queues, bindings, tốc độ publish/deliver/ack, node và alarm.
- **HTTP API:** các endpoint có xác thực để truy vấn trạng thái, giám sát, quản trị và một số thao tác với tài nguyên.
- **Thông tin hỗ trợ vận hành:** biểu đồ lưu lượng, thống kê hàng đợi và trạng thái node/cluster, hữu ích khi thực hành message routing, publisher confirm, retry và dead-letter.

Plugin **không thay thế RabbitMQ broker**. Producer/consumer Java hoặc Spring AMQP vẫn trao đổi thông điệp bằng AMQP tới listener của broker. Bật được web UI chưa chắc worker đã sẵn sàng nhận message nếu listener AMQP bị lỗi hoặc node đang thiếu tài nguyên.

| Thành phần | Cổng mặc định | Giao thức | Mục đích |
|---|---:|---|---|
| AMQP không TLS | `5672` | AMQP 0-9-1 và các giao thức AMQP được node hỗ trợ | Java client, Spring AMQP gửi/nhận message |
| Management UI/HTTP API | `15672` | HTTP | Trình duyệt, `curl`, dashboard, API |
| AMQP có TLS | `5671` | AMQP over TLS | Kết nối client bảo mật khi được cấu hình |
| Management HTTPS | `15671` | HTTPS | UI/API qua TLS khi được cấu hình |
| Inter-node/CLI | Thường `25672` và một số cổng liên quan | Erlang distribution | Giao tiếp cluster/CLI; không cần phơi ra Internet |

Cổng có thể được thay đổi trong cấu hình. Các giá trị trên là mặc định thường gặp, **không** bảo đảm cổng đã mở trên máy của bạn.

```mermaid
flowchart TB
    subgraph App["Client / Máy phát triển"]
        U["Trình duyệt / curl"]
        C["Java / Spring AMQP"]
        D["rabbitmq-diagnostics"]
    end
    subgraph Node["RabbitMQ node"]
        HTTP["Management UI + HTTP API\n:15672"]
        AMQP["AMQP listener\n:5672"]
        B["Broker\nexchange / queue / binding"]
        HTTP --> B
        AMQP --> B
    end
    U -->|"HTTP + xác thực"| HTTP
    C -->|"AMQP + xác thực"| AMQP
    D -.->|"CLI tới node"| B
```

## 3. Chuẩn bị môi trường

Bạn có thể dùng **một trong hai cách** dưới đây: RabbitMQ đã cài trực tiếp trên hệ điều hành, hoặc Docker container phục vụ bài lab. Không cần tạo cả hai nếu chúng sẽ tranh chấp cùng cổng `5672` và `15672`.

Trước khi bắt đầu:

- Có RabbitMQ Server đang chạy, hoặc Docker Engine/ Docker Desktop sẵn sàng.
- Có quyền chạy `rabbitmq-plugins` và `rabbitmq-diagnostics` trên node hoặc trong container.
- Có tài khoản RabbitMQ hợp lệ với user tag cho phép truy cập Management UI (chẳng hạn `management`, `monitoring` hoặc `administrator`).
- Có trình duyệt và công cụ gửi HTTP như `curl` / `curl.exe`.
- Môi trường lab chỉ mở cổng cần thiết trên máy cục bộ; không công khai cổng quản trị.

**Giả định địa chỉ trong bài:** RabbitMQ sẽ truy cập từ cùng máy phát triển qua `127.0.0.1`. Nếu dùng máy ảo, máy chủ từ xa, Docker bridge hoặc Kubernetes, thay địa chỉ và cách publish/forward port cho đúng đường mạng thực tế.

### Phương án A — RabbitMQ đã cài trực tiếp

Mở terminal trên **máy chạy RabbitMQ**. Nếu dùng Linux/macOS với RabbitMQ CLI trong `PATH`:

```bash
# 1. Kiểm tra CLI liên lạc được với node
rabbitmq-diagnostics -q ping

# 2. Kiểm tra ứng dụng RabbitMQ trên node đang chạy
rabbitmq-diagnostics -q check_running

# 3. Bật plugin khi node đang chạy
rabbitmq-plugins enable rabbitmq_management

# 4. Xác minh plugin được bật
rabbitmq-plugins list -e

# 5. Kiểm tra node đang lắng nghe cổng nào
rabbitmq-diagnostics -s listeners
```

Trên Windows, các lệnh tương ứng là `rabbitmq-diagnostics.bat` và `rabbitmq-plugins.bat`, thường nằm trong thư mục `sbin` của RabbitMQ Server; chạy từ terminal phù hợp với quyền của tiến trình RabbitMQ:

```powershell
rabbitmq-diagnostics.bat -q ping
rabbitmq-diagnostics.bat -q check_running
rabbitmq-plugins.bat enable rabbitmq_management
rabbitmq-plugins.bat list -e
rabbitmq-diagnostics.bat -s listeners
```

**Kết quả kỳ vọng:** danh sách plugin có `rabbitmq_management` ở trạng thái enabled, và danh sách listener có mục HTTP API trên cổng `15672`, bên cạnh AMQP listener trên cổng `5672` nếu không thay đổi cấu hình. Theo tài liệu RabbitMQ, việc bật plugin theo cách này **không yêu cầu khởi động lại node**.

> Nếu `rabbitmq-diagnostics ping` thất bại trước khi bật plugin, cần xử lý RabbitMQ node/CLI trước. Việc bật web UI không chữa lỗi broker không chạy. Khi CLI báo sai node name hoặc Erlang cookie, đối chiếu tên node, tài khoản hệ điều hành và môi trường CLI với process đang chạy; không bỏ qua lỗi để đi tiếp.

### Phương án B — Dùng Docker image tích hợp Management Plugin

Với Docker, image biến thể `-management` đã cài/bật plugin. Lệnh minh họa dưới đây chạy **một node riêng cho lab**. Nó dùng tài khoản minh họa `lab-admin` và mật khẩu chỉ dành cho môi trường cục bộ; hãy đổi mật khẩu nếu giữ container lâu hơn buổi thực hành.

```bash
docker run -d --name rabbitmq-lab \
  -e RABBITMQ_DEFAULT_USER=lab-admin \
  -e RABBITMQ_DEFAULT_PASS=LabOnly_ChangeMe_2026 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  rabbitmq:4-management
```

**PowerShell trên Windows:** dùng dạng một dòng, tránh nhầm ký hiệu xuống dòng giữa Bash và PowerShell.

```powershell
docker run -d --name rabbitmq-lab -e RABBITMQ_DEFAULT_USER=lab-admin -e RABBITMQ_DEFAULT_PASS=LabOnly_ChangeMe_2026 -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 rabbitmq:4-management
```

Tiếp tục kiểm tra **bên trong** container:

```bash
docker ps --filter name=rabbitmq-lab
docker exec rabbitmq-lab rabbitmq-plugins list -e
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q check_running
docker exec rabbitmq-lab rabbitmq-diagnostics -s listeners
```

Nếu image/tag chưa có trên máy, Docker cần tải image. Khi cần tái lập môi trường chính xác trên nhiều máy, hãy pin **phiên bản RabbitMQ cụ thể** thay cho tag theo nhánh major.

**Trường hợp container đã tồn tại:** có thể bật plugin bằng `docker exec <container> rabbitmq-plugins enable rabbitmq_management`. Nhưng nếu container ban đầu **không publish cổng 15672 ra host**, chỉ bật plugin bên trong sẽ **không tự tạo ánh xạ cổng**. Phải cấu hình lại/recreate container hoặc truy cập từ mạng/container cho phép, đồng thời bảo toàn dữ liệu nếu container đang chứa dữ liệu cần giữ.

**Lưu ý bảo mật:** giá trị `RABBITMQ_DEFAULT_PASS` trong câu lệnh ví dụ có thể hiện trong lịch sử terminal và metadata container; không dùng cách này để lưu secret trong triển khai thực. Dùng secrets và TLS phù hợp môi trường.

## 4. Xác minh Management UI hoạt động

Mở địa chỉ trên máy phát triển:

**http://127.0.0.1:15672/**

Đăng nhập bằng user được phép truy cập Management UI. Với container mới ở phương án B:

- User: `lab-admin`
- Password: `LabOnly_ChangeMe_2026` (mật khẩu demo, chỉ dùng cho máy lab cục bộ)

Với cài đặt trực tiếp ở phương án A, dùng **tài khoản đã được cấu hình**. Tài khoản mặc định `guest/guest` (nếu node có) thông thường bị giới hạn chỉ kết nối từ loopback interface. Không mở khóa truy cập `guest` từ xa; tạo tài khoản riêng có mật khẩu đủ mạnh và quyền tối thiểu cần thiết.

### Các khu vực cần quan sát

| Nơi kiểm tra trong UI | Bạn cần tìm gì? | Ý nghĩa |
|---|---|---|
| **Overview** | Trạng thái chung, tốc độ message, tổng số connections/channels/queues, cảnh báo tài nguyên | Cho biết UI lấy được số liệu từ broker và có bất thường hiển thị không |
| **Nodes** | Node hiện diện, tên node, phiên bản, RAM/disk, trạng thái hoạt động | Xác nhận đang quan sát đúng node/cluster |
| **Connections / Channels** | Client đang kết nối, trạng thái channels | Là bằng chứng bổ sung sau khi chạy thử Java/Spring AMQP |
| **Exchanges / Queues** | Topology của lab và message ready/unacknowledged | Chuẩn bị cho bài routing, retry và dead-letter tiếp theo |

**Không diễn giải sai:** giao diện web mở được mới chứng minh listener HTTP và khả năng xác thực của tài khoản; vẫn phải kiểm tra **trạng thái RabbitMQ application**, **listener AMQP** và **health/readiness** ở bước kế tiếp.

## 5. Kiểm tra node bằng RabbitMQ CLI

Chạy lệnh trên cùng node đang kiểm tra (hoặc thêm `docker exec rabbitmq-lab` vào đầu lệnh nếu dùng container). Bộ kiểm tra tối thiểu:

```bash
# Node có phản hồi CLI?
rabbitmq-diagnostics -q ping

# RabbitMQ application thực sự đang chạy?
rabbitmq-diagnostics -q check_running

# Không có memory/disk alarms cục bộ?
rabbitmq-diagnostics -q check_local_alarms

# Broker đang lắng nghe AMQP không?
rabbitmq-diagnostics -q check_port_listener 5672

# Management listener có mặt không?
rabbitmq-diagnostics -q check_port_listener 15672

# Xem toàn bộ listener và mục đích từng cổng
rabbitmq-diagnostics -s listeners

# Thông tin bổ sung để điều tra khi xảy ra lỗi
rabbitmq-diagnostics status
```

Trên Windows native, thay tên lệnh đầu bằng `rabbitmq-diagnostics.bat`.

**Cách đọc kết quả:** các lệnh `check_*` là health check CLI; khi thành công trả mã thoát `0`, khi không đạt thường trả **mã khác 0** kèm thông tin lỗi. Nếu dùng `-q`, đầu ra có thể ít hoặc rỗng, nên xem exit code của tiến trình thay vì chỉ dựa vào dòng chữ hiện ra.

```bash
rabbitmq-diagnostics -q check_running
echo "exit code: $?"
```

```powershell
rabbitmq-diagnostics.bat -q check_running
Write-Host "exit code: $LASTEXITCODE"
```

| Kiểm tra | PASS thể hiện điều gì? | Chưa chứng minh điều gì? |
|---|---|---|
| `ping` | CLI kết nối/trao đổi được với Erlang node đích | Ứng dụng RabbitMQ đã start; queue/AMQP hoạt động |
| `check_running` | RabbitMQ application đang chạy trên node đích | Cổng AMQP bên ngoài có thể truy cập được |
| `check_local_alarms` | Node không báo alarm tài nguyên cục bộ | Mọi node khác trong cluster không có alarm |
| `check_port_listener 5672` | Node có listener ở cổng 5672 | Client có thể kết nối xuyên firewall/proxy và xác thực |
| `check_port_listener 15672` | Node có listener ở cổng 15672 | UI/API cho user cụ thể được cấp quyền |
| `listeners` | Cho biết listener thật sự được cấu hình | Node đáp ứng được tải xử lý hiện tại |

Nếu triển khai dùng cổng tùy chỉnh, thay `5672` và `15672` bằng cổng thực tế xuất hiện trong `listeners`. Có thể thêm `rabbitmq-diagnostics check_port_connectivity` để thử kết nối TCP tới các listener của node, nhưng đây **không phải** phép bắt tay AMQP hoặc xác thực ứng dụng.

### Trong cluster nhiều node

Mỗi RabbitMQ node có trạng thái chạy, listener và alarm riêng. Chỉ kiểm tra một node **không chứng minh cả cluster khỏe**. Chạy diagnostics trên từng node liên quan và dùng:

```bash
rabbitmqctl cluster_status
```

để xem các node thuộc cluster, node đang chạy và thông tin cluster tổng quát. Nếu dùng quorum queue, readiness của một node riêng lẻ chưa đảm bảo queue có quorum và leader phục vụ được traffic; cần quan sát trạng thái queue/quorum khi sang bài vận hành cụm.

## 6. Kiểm tra bằng HTTP API

Sau khi Management Plugin hoạt động, API mặc định nằm dưới `http://127.0.0.1:15672/api/`. Các endpoint thông dụng **yêu cầu xác thực**, nên mã `401 Unauthorized` khi chưa gửi credentials không có nghĩa plugin bị hỏng.

### 6.1 Endpoint tổng quan

Dùng curl trên Linux/macOS; ví dụ yêu cầu nhập mật khẩu tương tác, tránh ghi password trực tiếp vào lệnh:

```bash
curl -i --user lab-admin http://127.0.0.1:15672/api/overview
```

Trên **Windows PowerShell**, gọi `curl.exe` để tránh nhầm alias `curl` của Windows PowerShell:

```powershell
curl.exe -i --user lab-admin http://127.0.0.1:15672/api/overview
```

Với phương án A, thay `lab-admin` bằng tên tài khoản Management UI hợp lệ. Khi thành công, kết quả có **`HTTP/1.1 200 OK`** (hoặc status line tương đương) và JSON chứa thông tin tổng quan broker.

### 6.2 Endpoint readiness: node sẵn sàng phục vụ client

```bash
curl -i --user lab-admin \
  http://127.0.0.1:15672/api/health/checks/ready-to-serve-clients
```

Trên PowerShell:

```powershell
curl.exe -i --user lab-admin http://127.0.0.1:15672/api/health/checks/ready-to-serve-clients
```

Cách hiểu:

- **`200 OK`:** node đã boot, đang ở trạng thái phục vụ, có AMQP/AMQPS listener phù hợp và chưa chạm giới hạn số AMQP connection theo kiểm tra readiness này.
- **`503 Service Unavailable`:** node không đạt ít nhất một điều kiện readiness ở trên; kiểm tra trạng thái node, listener AMQP, giới hạn connection hoặc trạng thái node đang được đưa ra khỏi dịch vụ.
- **`401 Unauthorized`:** thông tin đăng nhập HTTP sai hoặc thiếu.
- **`403 Forbidden`:** đăng nhập được nhưng không đủ quyền thực hiện thao tác API.
- **Không thể kết nối TCP / timeout:** kiểm tra plugin, HTTP listener, ánh xạ Docker, địa chỉ, firewall, proxy và đường mạng.

Endpoint này **không có nghĩa** mọi queue đã khỏe, mọi consumer đang nhận message, hay cluster có đủ quorum. Nó cũng không thay thế `check_local_alarms` và đo kết nối AMQP thực tế từ ứng dụng.

### 6.3 Phân biệt liveness và readiness

| Câu hỏi | Nên kiểm tra bằng gì? | Tác dụng khi triển khai |
|---|---|---|
| Erlang node có phản hồi? | `rabbitmq-diagnostics ping` | Tín hiệu kết nối điều khiển tới node |
| RabbitMQ application đang chạy? | `rabbitmq-diagnostics check_running` | Bước xác minh liveness ở tầng ứng dụng |
| Node sẵn sàng phục vụ AMQP client? | `GET /api/health/checks/ready-to-serve-clients` | Readiness; không nên đưa lưu lượng mới vào node khi trả 503 |
| HTTP UI/API đang hoạt động? | `GET /api/overview` hoặc truy cập UI | Xác minh riêng phần management |
| Tài nguyên node có alarm? | `rabbitmq-diagnostics check_local_alarms` | Tín hiệu broker có thể chặn publisher do áp lực tài nguyên |
| Đã gửi và nhận message thật? | Một test publish/consume AMQP qua Java hoặc Spring AMQP | Kiểm tra end-to-end, bổ sung sau lab này |

**Không dùng `/api/aliveness-test` làm tiêu chí readiness:** endpoint cũ này đã bị deprecated và trong các phiên bản RabbitMQ mới không thực hiện health check thực chất.

## 7. Bài tập thao tác: quan sát lỗi và khôi phục

### Thử nghiệm 1 — Tách biệt cổng HTTP và AMQP

1. Sau khi mở được UI ở cổng `15672`, xem `rabbitmq-diagnostics -s listeners`.
2. Xác nhận có listener `amqp` ở `5672` và listener `http` ở `15672`.
3. Mô tả vì sao kết nối Java AMQP đến `127.0.0.1:15672` là sai và vì sao trình duyệt mở `http://127.0.0.1:5672` không hiển thị UI.

**Kết quả mong đợi:** dùng `15672` cho Management UI/API và `5672` cho AMQP không TLS (nếu chạy với cấu hình mặc định).

### Thử nghiệm 2 — Không gửi thông tin đăng nhập

Thử lệnh:

```bash
curl -i http://127.0.0.1:15672/api/overview
```

Nếu endpoint yêu cầu xác thực, response là `401 Unauthorized`. Lặp lại với tài khoản hợp lệ và quan sát `200 OK`. Thử nghiệm chỉ đọc API; không cần sửa queue hay xóa message.

### Thử nghiệm 3 — Đo readiness

Thực hiện lần lượt:

```bash
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q check_port_listener 5672
```

Rồi gọi `GET /api/health/checks/ready-to-serve-clients`. Ghi lại HTTP status, timestamp, node đang kiểm tra. Nếu một kiểm tra báo FAIL, truy nguyên trước khi kết luận lab đã hoàn thành.

### Thử nghiệm 4 — Nhận biết tín hiệu trong Management UI

Ở trang **Overview** hoặc **Nodes**, tìm số node đang hoạt động, trạng thái alarm, số kết nối và queue. Khi chưa có ứng dụng producer/consumer, số connection hoặc message rate bằng 0 **vẫn là hợp lệ**; readiness không đòi hỏi phải có message đang được gửi.

> Không cố tình tạo alarm bằng cách làm đầy ổ đĩa hoặc cấp phát cạn RAM chỉ để thấy mã 503. Có thể học nhánh lỗi qua bảng giải thích và tài liệu mà không gây ảnh hưởng tới môi trường máy.

## 8. Xử lý sự cố thường gặp

| Triệu chứng | Khả năng thường gặp | Cách xác minh và xử lý |
|---|---|---|
| Truy cập `15672` bị `Connection refused` | Plugin chưa bật, listener chưa chạy, sai host/cổng hoặc container chưa publish port. | Kiểm tra `rabbitmq-plugins list -e`, `rabbitmq-diagnostics -s listeners`, `docker ps` và mapping `15672:15672`. |
| Đăng nhập UI thất bại | Sai user/password, user chưa tồn tại, dùng `guest` từ máy khác. | Kiểm tra danh sách user/quy tắc truy cập; dùng tài khoản riêng, không tắt giới hạn loopback của `guest`. |
| HTTP API trả `403` | Thiếu management tag hoặc không có quyền phù hợp. | Kiểm tra `rabbitmqctl list_users`, tags, permissions theo vhost; chỉ cấp quyền cần thiết. |
| CLI `ping` lỗi nhưng UI đang truy cập được | CLI đang trỏ sai node hoặc Erlang cookie, tài khoản OS không khớp. | Đối chiếu node name, môi trường CLI và quyền trên node; dùng `docker exec` khi kiểm tra trong container. |
| `check_running` thất bại | RabbitMQ application chưa chạy hoặc đang dừng. | Xem `rabbitmq-diagnostics status` và log của RabbitMQ/container. |
| `check_local_alarms` thất bại | Memory/disk alarm đang kích hoạt. | Kiểm tra disk free, memory watermark, lượng backlog và chính sách giới hạn tải. |
| `ready-to-serve-clients` trả `503` | Node chưa in-service, không có AMQP/AMQPS listener phù hợp hoặc đạt connection limit. | Xác minh `check_running`, `listeners`, cấu hình connection limit, trạng thái node drain/bảo trì. |
| UI ổn nhưng Java/Spring AMQP lỗi | Cổng AMQP chưa được publish, TLS/hostname/vhost/credentials sai, broker đang giới hạn kết nối. | Kiểm tra từ vị trí ứng dụng, dùng cổng `5672`/`5671`, xác thực và quyền vhost. |
| UI từ máy khác không mở | Firewall, reverse proxy, DNS hoặc bind interface không phù hợp. | Kiểm tra đường mạng; khi thật sự cần truy cập từ xa, dùng HTTPS/VPN và hạn chế IP. |
| Cluster có nhiều node nhưng chỉ nhìn thấy một | Đang kết nối nhầm broker/node hoặc có vấn đề cluster membership. | Kiểm tra `rabbitmqctl cluster_status` và trạng thái từng node; kiểm tra management plugin trên điểm truy cập. |

### Lưu ý riêng khi chạy với Docker

- `127.0.0.1` **bên trong container** là loopback của container, khác `127.0.0.1` trên host. Vì vậy kiểm tra từ host và kiểm tra trong container là hai góc nhìn mạng khác nhau.
- Câu lệnh `docker exec rabbitmq-lab ...` chạy CLI ngay trên node/container, thường tránh được vấn đề tìm node từ host.
- `docker logs rabbitmq-lab` hữu ích khi RabbitMQ không khởi động được; `docker ps -a` cho biết container đã thoát hay đang chạy.
- Không xóa container hoặc volume có dữ liệu lab quan trọng chỉ để thử khắc phục lỗi cổng; hãy kiểm tra mapping trước.

## 9. Checklist nghiệm thu bài lab

Điền kết quả thực tế; không ghi `PASS` khi chưa chạy lệnh:

| Hạng mục | Bằng chứng cần chụp/ghi | Kết quả |
|---|---|---|
| Management Plugin | `rabbitmq-plugins list -e` có `rabbitmq_management` | PASS / FAIL |
| Listener HTTP | `listeners` có HTTP API ở cổng thực tế (thường `15672`) | PASS / FAIL |
| Listener AMQP | `listeners` có AMQP/AMQPS tương ứng (thường `5672`) | PASS / FAIL |
| Node chạy | `check_running` exit code 0 | PASS / FAIL |
| Không alarm cục bộ | `check_local_alarms` exit code 0 | PASS / FAIL |
| UI đăng nhập | Trình duyệt hiển thị Overview/Nodes với tài khoản phù hợp | PASS / FAIL |
| Overview API | `GET /api/overview` trả 200 với credentials hợp lệ | PASS / FAIL |
| Readiness API | `GET /api/health/checks/ready-to-serve-clients` trả 200 | PASS / FAIL |
| Thông tin đối chiếu | Tên node, host, cổng AMQP/HTTP, timestamp kiểm tra | Đã ghi / Chưa ghi |

**Mẫu biên bản ngắn:**

```text
Ngày kiểm tra:
Môi trường: Native / Docker
Node name:
RabbitMQ version:
Management port:
AMQP port:
Management plugin enabled: PASS / FAIL
check_running: PASS / FAIL
check_local_alarms: PASS / FAIL
GET /api/overview: HTTP ...
GET /api/health/checks/ready-to-serve-clients: HTTP ...
Kết luận: READY / NOT READY
Ghi chú:
```

Để kết luận **READY** trong phạm vi lab này, cần có toàn bộ các điều kiện kỹ thuật của checklist, đặc biệt `check_running`, AMQP listener, `check_local_alarms` và HTTP readiness trả 200. Một kiểm tra thất bại phải được diễn giải rõ thay vì gộp vào trạng thái thành công.

## 10. Câu hỏi ôn tập

1. Vì sao UI vào được `15672` nhưng Java client vẫn có thể không kết nối được broker?
2. `rabbitmq-diagnostics ping` và `check_running` trả lời hai câu hỏi khác nhau như thế nào?
3. Khi endpoint readiness trả `503`, cần kiểm tra ba nhóm điều kiện nào trước?
4. Một node trong cluster trả `200` có chứng minh mọi quorum queue ở các node khác đều sẵn sàng không?
5. Vì sao không nên dùng `guest` để đăng nhập từ xa hoặc công khai HTTP Management UI lên Internet?
6. Nếu đã bật plugin bên trong container nhưng host vẫn không mở được `15672`, kiểm tra bước Docker nào?
7. Khi chưa có consumer và queue trống, node có thể được coi là sẵn sàng không? Giải thích.

**Gợi ý:** (1) Hai listener và hai giao thức khác nhau. (2) Erlang node phản hồi khác với RabbitMQ application đang chạy. (3) In-service, AMQP/AMQPS listener, connection limit. (4) Không, cần kiểm tra từng node và quorum/queue. (5) Mật khẩu mặc định và bề mặt quản trị cần được bảo vệ. (6) Publish port/bind IP. (7) Có, readiness kiểm tra khả năng phục vụ, không đòi hỏi backlog hay consumer.

## 11. Tài liệu chính thức

- [RabbitMQ Management Plugin](https://www.rabbitmq.com/docs/management) — bật plugin, UI, HTTP listener, phân quyền và TLS.
- [RabbitMQ HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference) — `/api/overview` và các endpoint health/readiness.
- [Monitoring](https://www.rabbitmq.com/docs/monitoring) — phân biệt các lớp kiểm tra trạng thái, metrics và readiness.
- [rabbitmq-diagnostics manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8) — `ping`, `check_running`, `check_local_alarms`, `listeners` và kiểm tra cổng.
- [Authentication and Access Control](https://www.rabbitmq.com/docs/access-control) — user, vhost permissions, tags và giới hạn tài khoản `guest`.
- [Networking](https://www.rabbitmq.com/docs/networking) — các loại listener và cổng mạng.

> **Kết nối với bài tiếp theo:** khi broker đã được xác nhận sẵn sàng, hãy dùng đúng AMQP endpoint để cấu hình `ConnectionFactory` của Java client hoặc Spring AMQP, sau đó thử gửi/nhận message và quan sát queue, consumer, publish rate, unacknowledged messages trên Management UI. Việc kiểm tra này giúp tách lỗi **môi trường RabbitMQ** khỏi lỗi **routing và xử lý nghiệp vụ**.

