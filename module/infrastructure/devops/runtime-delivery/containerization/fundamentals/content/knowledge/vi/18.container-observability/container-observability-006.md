# Theo dõi sự kiện tạo, chạy, dừng và xóa container bằng docker events

Docker Engine phát ra các sự kiện khi tài nguyên được tạo, thay đổi hoặc xóa. Lệnh docker events mở một luồng sự kiện từ daemon đang được Docker CLI kết nối, giúp người vận hành theo dõi vòng đời container, image, network, volume và một số đối tượng khác. Với container, các sự kiện như create, start, die, stop và destroy cho biết những mốc quan trọng từ lúc tạo container đến khi tiến trình kết thúc và container bị xóa.

Event stream hữu ích cho giám sát, điều tra sự cố và tự động hóa vận hành. Tuy nhiên, nó không phải nhật ký audit bền vững: daemon chỉ giữ một lượng sự kiện gần đây để truy vấn lại, kết nối có thể bị gián đoạn và sự kiện không chứa đầy đủ log ứng dụng hay mọi hành động của người dùng. Hệ thống production nên chuyển tiếp sự kiện cần thiết tới nơi lưu trữ tập trung, kết hợp với container logs, metrics, deployment record và audit log của nền tảng.

Trong chương **Quan sát trạng thái, log và dấu vết vận hành**, người học tìm hiểu cách quan sát trạng thái container và thu thập dấu vết phục vụ vận hành. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Docker events là gì?

Docker events là luồng sự kiện do Docker daemon cung cấp qua Docker API. Lệnh:

~~~bash
docker events
~~~

giữ kết nối tới daemon và in sự kiện mới khi chúng xảy ra. Lệnh không chỉ theo dõi container; nó có thể nhận sự kiện thuộc nhiều loại tài nguyên như image, network, volume, plugin, service hoặc daemon tùy loại sự kiện và phiên bản Engine.

Với container, sự kiện phản ánh thay đổi trong vòng đời hoặc thao tác quản trị. Một số action thường gặp:

| Action | Ý nghĩa khái quát |
|---|---|
| create | Container được tạo từ image và cấu hình |
| attach | Client gắn vào luồng I/O của container |
| start | Container được khởi chạy |
| restart | Container được khởi động lại theo thao tác hoặc chính sách |
| pause | Các tiến trình trong container bị tạm dừng |
| unpause | Tiến trình được tiếp tục |
| kill | Daemon gửi tín hiệu tới tiến trình container |
| die | Tiến trình chính của container đã kết thúc |
| stop | Thao tác dừng container hoàn tất |
| destroy | Container bị xóa khỏi daemon |
| rename | Tên container được thay đổi |
| oom | Container gặp sự kiện out-of-memory được daemon ghi nhận |
| health_status | Trạng thái health check thay đổi |

Danh sách và chi tiết action phụ thuộc Docker Engine version. Có thể xem danh sách sự kiện trong tài liệu Docker API hoặc thử trên phiên bản đang vận hành.

### 1.1. Sự kiện khác với trạng thái hiện tại

Sự kiện mô tả một điều đã xảy ra tại một thời điểm. Trạng thái hiện tại là kết quả tích lũy của nhiều hành động sau đó.

Ví dụ:

- create cho biết container đã được tạo, nhưng chưa chắc đang chạy.
- start cho biết container đã được khởi động tại thời điểm đó.
- die cho biết tiến trình chính đã kết thúc; container vẫn có thể còn tồn tại ở trạng thái exited.
- destroy cho biết đối tượng container đã bị xóa khỏi daemon.

Nếu chỉ nhìn một event, không thể luôn suy ra trạng thái hiện tại. Sau event start, container có thể đã die rồi được restart; sau stop, nó có thể được start lại. Khi cần trạng thái hiện tại, truy vấn docker ps hoặc docker inspect.

### 1.2. Event stream thuộc daemon nào?

docker events theo dõi Docker daemon được chọn bởi Docker CLI context và endpoint hiện hành. Nếu context trỏ tới host từ xa, lệnh nhận sự kiện của daemon từ xa chứ không phải máy đang mở terminal.

Kiểm tra context:

~~~bash
docker context show
docker context ls
docker info
~~~

Khi điều tra, ghi nhận context, endpoint và thời điểm thu thập. Nếu đổi Docker context trong khi đang theo dõi, cần khởi tạo kết nối tới daemon đúng và tránh trộn sự kiện của nhiều host mà không gắn nhãn nguồn.

## 2. Vòng đời container qua các sự kiện

Một luồng đơn giản khi tạo rồi chạy container có thể gồm:

~~~mermaid
flowchart TD
    A[docker create hoặc docker run] --> B[create]
    B --> C[docker start hoặc run tiếp tục]
    C --> D[start]
    D --> E[Tiến trình chạy]
    E --> F{Tiến trình kết thúc?}
    F -->|Có| G[die]
    F -->|Dừng có kiểm soát| H[stop hoàn tất]
    G --> I[Container vẫn có thể tồn tại]
    I --> J[docker start hoặc restart]
    J --> D
    I --> K[docker rm]
    K --> L[destroy]
~~~

Sơ đồ minh họa các mốc thường gặp, không phải hợp đồng đảm bảo mọi lệnh luôn phát đúng một chuỗi event giống hệt nhau. Sự kiện cụ thể phụ thuộc thao tác, phiên bản Engine, trạng thái container và cách tiến trình kết thúc.

### 2.1. create: container được tạo

Lệnh docker create tạo container nhưng không khởi chạy tiến trình chính:

~~~bash
docker create --name events-demo alpine:3.21 sleep 600
~~~

Daemon tạo đối tượng container và phát event create. Container ở trạng thái created cho tới khi được start. Có thể xem:

~~~bash
docker ps -a --filter name=events-demo
docker inspect -f '{{.State.Status}}' events-demo
~~~

Nếu dùng docker run, Docker thực hiện tạo và khởi chạy trong một thao tác CLI, nên người theo dõi có thể thấy create rồi start gần nhau.

### 2.2. start: container bắt đầu chạy

Khởi động container:

~~~bash
docker start events-demo
~~~

Daemon phát event start khi container được khởi động. Event này cho biết runtime đã chuyển container sang quá trình chạy; nó không bảo đảm ứng dụng đã sẵn sàng phục vụ request.

Để xác định readiness, kết hợp health check, ứng dụng metrics, log khởi động hoặc probe ở tầng dịch vụ. Event start là tín hiệu vòng đời, không phải tín hiệu readiness.

### 2.3. die: tiến trình chính kết thúc

Khi tiến trình chính của container thoát, daemon phát event die. Nguyên nhân có thể là:

- Ứng dụng kết thúc bình thường.
- Ứng dụng trả về exit code khác 0.
- Tiến trình nhận SIGTERM hoặc SIGKILL.
- Tiến trình lỗi hoặc crash.
- Kernel OOM killer kết thúc tiến trình trong một số tình huống.

Event die có thể chứa thuộc tính exitCode và các metadata liên quan. Giá trị này giúp định hướng điều tra nhưng không thay thế log ứng dụng, kernel log hoặc trạng thái OOM.

Container sau die thường vẫn còn đối tượng để có thể inspect, xem log hoặc start lại nếu chưa bị xóa.

### 2.4. stop: thao tác dừng container hoàn tất

Lệnh:

~~~bash
docker stop events-demo
~~~

thường gửi SIGTERM tới tiến trình chính và chờ khoảng timeout cấu hình; nếu tiến trình không kết thúc, daemon có thể gửi SIGKILL. Quá trình dừng có thể tạo các event như kill, die và stop.

Không dựa vào một thứ tự event cố định cho mọi phiên bản và mọi cách dừng. Hãy xem chuỗi event thực tế cùng timestamp, exit code và thao tác đã gọi. Stop khác với die ở ý nghĩa: die phản ánh tiến trình đã kết thúc; stop phản ánh thao tác dừng container ở cấp daemon.

### 2.5. destroy: container bị xóa

Sau khi container đã dừng, có thể xóa đối tượng:

~~~bash
docker rm events-demo
~~~

Daemon phát event destroy. Sau khi xóa, docker inspect theo tên hoặc ID container không còn trả về đối tượng đó. Nếu dùng docker rm -f với container đang chạy, daemon có thể phải dừng tiến trình trước khi xóa; event cụ thể cần được quan sát thay vì giả định chỉ có destroy.

Xóa container không đồng nghĩa mọi dữ liệu liên quan đều bị xóa. Named volume, bind mount, image và log driver có vòng đời riêng. Muốn xác định dữ liệu còn lại, kiểm tra volume, mount, image và hệ thống logging.

## 3. Theo dõi sự kiện trực tiếp

### 3.1. Theo dõi tất cả sự kiện

~~~bash
docker events
~~~

Lệnh giữ kết nối và chờ sự kiện mới. Dừng bằng Ctrl+C. Nếu không có filter, output có thể chứa nhiều loại tài nguyên và nhiều workload trên cùng daemon.

### 3.2. Chỉ theo dõi container

~~~bash
docker events --filter type=container
~~~

Filter type=container giới hạn kết quả vào sự kiện thuộc container. Đây là điểm bắt đầu phù hợp khi cần quan sát vòng đời container mà không muốn nhận event image, network hoặc volume.

### 3.3. Theo dõi một container

Có thể lọc theo tên hoặc ID:

~~~bash
docker events --filter type=container --filter container=events-demo
~~~

Tên container phù hợp khi đang quan sát một service có tên ổn định. Với điều tra dài hạn, ID đầy đủ hoặc ID đã ghi nhận trong deployment record giảm nguy cơ nhầm khi container bị xóa và tạo lại cùng tên.

### 3.4. Theo dõi một action cụ thể

Ví dụ chỉ theo dõi sự kiện start:

~~~bash
docker events --filter type=container --filter event=start
~~~

Theo dõi tiến trình kết thúc:

~~~bash
docker events --filter type=container --filter event=die
~~~

Theo dõi xóa:

~~~bash
docker events --filter type=container --filter event=destroy
~~~

Các bộ lọc khác nhau có thể kết hợp để thu hẹp nguồn. Khi cần nhiều action, có thể chạy một consumer với tập filter đã kiểm thử hoặc chạy các truy vấn riêng. Hãy xác minh quy tắc kết hợp filter của phiên bản CLI; không giả định các filter cùng khóa luôn có ngữ nghĩa AND.

### 3.5. Lọc theo label của Compose project

Compose gắn label project cho tài nguyên do nó quản lý. Có thể lọc sự kiện theo label:

~~~bash
docker events --filter type=container --filter label=com.docker.compose.project=orders-staging
~~~

Điều này hữu ích khi nhiều stack dùng chung Docker daemon. Nếu Compose file có label tùy chỉnh cho service, có thể lọc theo label đó để quan sát một nhóm workload.

Label giúp phân loại event, nhưng không phải ranh giới bảo mật. Client có quyền truy cập Docker API vẫn có thể quan sát các sự kiện daemon theo quyền được cấp.

## 4. Truy vấn sự kiện theo khoảng thời gian

docker events hỗ trợ giới hạn thời gian bằng --since và --until.

### 4.1. Lấy sự kiện trong khoảng gần đây

Ví dụ lấy sự kiện trong một giờ vừa qua:

~~~bash
docker events --since 1h --filter type=container
~~~

Giá trị --since có thể dùng timestamp hoặc dạng thời lượng mà Docker CLI hỗ trợ. Truy vấn này hữu ích khi vừa phát hiện container dừng và muốn xem các event gần trước thời điểm đó.

### 4.2. Chọn mốc thời gian cụ thể

~~~bash
docker events \
  --since '2026-12-01T08:00:00' \
  --until '2026-12-01T09:00:00' \
  --filter type=container
~~~

Timestamp cần được diễn giải nhất quán theo timezone và định dạng được CLI hỗ trợ. Khi điều tra sự cố đa host, nên chuẩn hóa thời gian về UTC và đồng bộ clock trên host để so sánh sự kiện.

### 4.3. Theo dõi trực tiếp từ một mốc

~~~bash
docker events --since 10m --filter type=container
~~~

Lệnh lấy các event còn có thể truy vấn trong cửa sổ gần đây rồi tiếp tục stream event mới. Đây là cách tiện để khởi động consumer sau khi triển khai hoặc sau một lần mất kết nối ngắn.

### 4.4. Giới hạn lịch sử sự kiện

Docker daemon chỉ giữ một lượng sự kiện gần đây để truy vấn lại; tài liệu Docker CLI nêu giới hạn 256 event gần nhất. Vì vậy, --since không phải truy vấn lịch sử không giới hạn. Nếu có nhiều event trong thời gian consumer ngừng hoạt động, một số event cũ có thể đã bị loại khỏi vùng lịch sử có thể truy xuất.

Không dùng Docker events làm nguồn audit duy nhất cho yêu cầu lưu giữ dài hạn. Nếu cần lịch sử đáng tin cậy, phải stream sự kiện tới hệ thống bên ngoài và lưu bền vững với retention, kiểm soát truy cập và giám sát tình trạng consumer.

## 5. Đọc cấu trúc một event

Output mặc định thường hiển thị thời gian, loại đối tượng, ID hoặc tên, action và một số thuộc tính. Ví dụ minh họa:

~~~text
2026-12-01T08:10:12.123456789Z container create 9f... (image=alpine:3.21, name=events-demo)
2026-12-01T08:10:13.123456789Z container start 9f... (image=alpine:3.21, name=events-demo)
2026-12-01T08:20:13.123456789Z container die 9f... (exitCode=0, image=alpine:3.21, name=events-demo)
2026-12-01T08:20:14.123456789Z container destroy 9f... (image=alpine:3.21, name=events-demo)
~~~

Đây là ví dụ minh họa, không phải output cố định của mọi phiên bản. Các trường thường cần chú ý:

| Trường | Ý nghĩa |
|---|---|
| time | Unix timestamp tính theo giây |
| timeNano | Timestamp độ phân giải nanosecond |
| Type | Loại đối tượng, ví dụ container, image, network hoặc volume |
| Action | Hành động/sự kiện đã xảy ra |
| Actor.ID | ID đối tượng phát sinh sự kiện |
| Actor.Attributes | Thuộc tính như name, image, exitCode hoặc label nếu có |
| scope | Phạm vi daemon/event, ví dụ local hoặc swarm tùy đối tượng |

Không phải mọi event có đủ mọi thuộc tính. Một event destroy có thể chứa tên và image; event die có thể có exitCode. Consumer nên xử lý trường thiếu, trường mới và thay đổi schema tương thích.

### 5.1. Actor ID và container name

Container name có thể được đổi bằng docker rename và có thể được tái sử dụng sau khi container cũ bị xóa. ID nhận diện một container cụ thể ổn định hơn tên trong vòng đời đối tượng.

Khi lưu event, nên giữ:

- Docker context hoặc daemon identity.
- Actor.ID đầy đủ nếu có.
- Actor.Attributes.name.
- Image reference hoặc image ID nếu có.
- Timestamp gốc.
- Action và Type.
- Labels phục vụ liên kết với Compose project hoặc deployment.

Không chỉ lưu tên container vì nhiều lần triển khai có thể tái sử dụng cùng tên.

### 5.2. exitCode và signal

Event die có thể chứa exitCode. Mã 0 thường biểu thị tiến trình kết thúc thành công; mã khác 0 cần được đối chiếu với ứng dụng. Một số thao tác dừng hoặc kill có thể cung cấp signal trong thuộc tính của event liên quan.

Exit code 137 thường gợi ý SIGKILL nhưng không chứng minh container bị OOM kill. Cần kiểm tra State.OOMKilled qua docker inspect, cgroup memory events và kernel log. Exit code 143 thường liên quan SIGTERM, nhưng ứng dụng có thể tự trả mã tương tự; hãy đối chiếu event kill và log.

### 5.3. Timestamp và độ chính xác

time thường biểu diễn thời điểm theo Unix epoch giây; timeNano có độ phân giải cao hơn. Khi xử lý nhiều event gần nhau, timeNano hữu ích để sắp xếp trong phạm vi độ chính xác mà daemon cung cấp.

Đồng hồ host có thể lệch giữa các node. Trong hệ thống nhiều daemon, lưu timestamp gốc, thời điểm collector nhận event và identity của nguồn để phân biệt độ trễ truyền với thời điểm phát sinh.

## 6. Dùng format để xử lý tự động

docker events hỗ trợ --format với Go template. Để xuất mỗi event dưới dạng JSON:

~~~bash
docker events --format '{{json .}}'
~~~

JSON phù hợp cho log collector hoặc script phân tích. Ví dụ có thể pipe vào một chương trình đọc từng dòng JSON:

~~~bash
docker events --format '{{json .}}' --filter type=container
~~~

Khi xây consumer, đừng giả định thứ tự key JSON hoặc sự hiện diện của mọi trường. Parse theo cấu trúc, xử lý trường tùy chọn và giữ lại payload gốc có kiểm soát để phục vụ điều tra.

### 6.1. Chọn các trường cần thiết

Go template có thể trích xuất trường cụ thể:

~~~bash
docker events --format '{{.TimeNano}} {{.Type}} {{.Action}} {{.Actor.ID}}'
~~~

Để xem attributes:

~~~bash
docker events --format '{{json .Actor.Attributes}}'
~~~

Output tùy chọn giúp giảm dung lượng, nhưng không loại bỏ dữ liệu nhạy cảm nếu attributes chứa label hoặc metadata có secret. Không đặt secret vào label container; label thường có thể được đọc qua Docker API.

### 6.2. Ghi sự kiện vào file

Có thể ghi output JSON vào file trên host:

~~~bash
docker events --format '{{json .}}' --filter type=container >> container-events.jsonl
~~~

Đây chỉ là ví dụ đơn giản. File cục bộ có thể bị mất khi host hỏng, đầy disk hoặc log rotation cấu hình sai. Với môi trường production, dùng collector có quản lý reconnect, buffering, rotation, quyền truy cập và forward tới hệ thống lưu trữ bền vững.

## 7. Filter thường dùng

Docker events hỗ trợ các filter theo loại đối tượng và thuộc tính. Một số filter thường gặp:

| Filter | Mục đích |
|---|---|
| type=container | Chỉ sự kiện container |
| event=start | Chỉ action start |
| event=die | Chỉ action die |
| container=NAME_OR_ID | Giới hạn theo container |
| image=IMAGE | Giới hạn theo image |
| label=KEY | Đối tượng có label key |
| label=KEY=VALUE | Đối tượng có label bằng value |
| type=network | Sự kiện network |
| type=volume | Sự kiện volume |
| type=image | Sự kiện image |
| scope=local | Sự kiện trong phạm vi local khi filter hỗ trợ |
| scope=swarm | Sự kiện trong phạm vi swarm khi filter hỗ trợ |

Ví dụ:

~~~bash
# Sự kiện start của một container
docker events --filter type=container --filter event=start --filter container=orders-api

# Sự kiện liên quan một image
docker events --filter type=container --filter image=example/orders-api:1.0

# Container thuộc Compose project
docker events --filter type=container --filter label=com.docker.compose.project=orders-staging

# Sự kiện network
docker events --filter type=network
~~~

Filter giúp giảm nhiễu, nhưng cũng có thể che mất dấu vết cần điều tra nếu cấu hình quá hẹp. Khi debug sự cố bất ngờ, bắt đầu với type=container hoặc không filter trong một cửa sổ ngắn, sau đó thu hẹp theo ID, label và action.

## 8. Theo dõi thử vòng đời container

Mở terminal thứ nhất:

~~~bash
docker events --filter type=container --filter container=events-demo
~~~

Ở terminal thứ hai, tạo container:

~~~bash
docker create --name events-demo alpine:3.21 sleep 600
~~~

Khởi động:

~~~bash
docker start events-demo
~~~

Dừng:

~~~bash
docker stop events-demo
~~~

Xóa:

~~~bash
docker rm events-demo
~~~

Terminal theo dõi sẽ nhận các sự kiện liên quan. Tên action và các thuộc tính có thể khác tùy phiên bản Engine và thao tác. Có thể lặp lại với docker run để quan sát create và start xảy ra gần nhau.

### 8.1. Thử kết thúc tiến trình bằng exit code

Tạo container chạy lệnh trả về mã 42:

~~~bash
docker run --name exit-demo alpine:3.21 sh -c 'exit 42'
~~~

Container kết thúc và event die có thể chứa exitCode=42. Kiểm tra trạng thái:

~~~bash
docker inspect -f 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' exit-demo
~~~

Xóa container sau khi quan sát:

~~~bash
docker rm exit-demo
~~~

Thử nghiệm này giúp phân biệt tiến trình kết thúc với thao tác xóa đối tượng container.

### 8.2. Thử restart

~~~bash
docker run -d --name restart-demo --restart unless-stopped alpine:3.21 sh -c 'while true; do sleep 30; done'
docker restart restart-demo
docker rm -f restart-demo
~~~

Quan sát các event quanh thời điểm restart. Một lần restart có thể tạo nhiều event liên quan tới dừng và khởi chạy; không chỉ tìm action restart rồi bỏ qua các mốc die/start.

## 9. Kết hợp docker events với trạng thái và logs

Event trả lời câu hỏi hành động nào đã xảy ra và khi nào. Logs trả lời tiến trình đã ghi gì. Inspect trả lời trạng thái và cấu hình hiện tại. Metrics cho biết tài nguyên biến động như thế nào.

| Nguồn | Câu hỏi phù hợp |
|---|---|
| docker events | Container được tạo, start, die, stop, destroy lúc nào? |
| docker ps | Container nào đang chạy hoặc đã dừng? |
| docker inspect | Exit code, OOMKilled, health, mount và cấu hình hiện tại là gì? |
| docker logs | Ứng dụng ghi lỗi hoặc thông tin gì trước khi dừng? |
| docker stats | CPU, memory, network và block I/O đang biến động ra sao? |
| Kernel/system logs | Có OOM kill, lỗi filesystem hoặc lỗi kernel không? |
| CI/CD deployment record | Phiên bản nào được phát hành và ai đã kích hoạt rollout? |

Ví dụ điều tra container bị dừng:

1. Dùng event die để xác định thời điểm và container ID.
2. Lấy docker inspect nếu đối tượng vẫn còn để đọc exit code, OOMKilled và state.
3. Dùng docker logs --timestamps để xem log quanh thời điểm đó.
4. Kiểm tra cgroup memory events và kernel log nếu nghi OOM.
5. Đối chiếu deployment record, restart policy và thay đổi cấu hình.

Không kết luận nguyên nhân chỉ từ event die. Event cho biết tiến trình đã kết thúc, không luôn giải thích tại sao.

## 10. Event stream không phải audit log đầy đủ

docker events được thiết kế để cung cấp sự kiện vận hành từ daemon. Nó không phải hệ thống audit bất biến và không bảo đảm lưu giữ vô hạn.

Những giới hạn cần hiểu:

- Chỉ một lượng event gần đây có thể truy vấn lại; Docker CLI nêu giới hạn 256 event gần nhất.
- Consumer bị ngắt kết nối có thể bỏ lỡ event nếu event đã rời khỏi vùng lịch sử có thể truy xuất.
- Daemon restart, host restart hoặc thay đổi Docker context ảnh hưởng khả năng quan sát và tính liên tục.
- Event không nhất thiết chứa danh tính con người đã khởi tạo thao tác.
- Event không chứa đầy đủ command output hoặc log ứng dụng.
- Không phải mọi thay đổi filesystem hoặc hành vi trong container đều phát thành Docker event.
- Một event có thể có trường khác nhau tùy loại đối tượng và phiên bản Engine.

Nếu cần chứng cứ ai đã gọi API nào, dùng audit log của host, Docker authorization layer, hệ thống IAM, CI/CD audit và log quản trị tương ứng. Docker events chỉ là một nguồn bổ sung để tái dựng trình tự vận hành.

## 11. Xây consumer sự kiện có độ tin cậy cao hơn

Một consumer production nên có các thành phần:

~~~mermaid
flowchart LR
    D[Docker daemon events API] --> C[Event collector]
    C --> N[Normalize và gắn daemon identity]
    N --> Q[Buffer / queue]
    Q --> S[Log store / SIEM]
    Q --> A[Alerting và automation]
    C --> H[Health monitoring]
~~~

### 11.1. Reconnect và khoảng thời gian chồng lấn

Consumer cần tự reconnect khi socket/API bị ngắt. Khi kết nối lại, truy vấn một cửa sổ thời gian gần đây bằng --since hoặc API since để bù sự kiện có thể đã bỏ lỡ. Vì event có thể được phát lại trong khoảng chồng lấn, downstream cần deduplicate.

Không có bảo đảm rằng replay từ daemon sẽ khôi phục mọi event nếu thời gian mất kết nối dài hơn lịch sử giữ lại. Vì vậy, cần giám sát độ trễ consumer và cảnh báo khi vượt khả năng replay.

### 11.2. Deduplication

Docker event payload không nhất thiết có một event ID toàn cục ổn định để deduplicate trong mọi phiên bản. Consumer có thể tạo khóa gần đúng từ daemon identity, Actor.ID, Type, Action, timeNano và một số attributes. Khóa này giúp giảm duplicate khi replay nhưng không nên được coi là định danh tuyệt đối nếu hai event giống nhau có thể xảy ra sát nhau.

Lưu payload gốc cùng timestamp và thời điểm nhận để hỗ trợ điều tra. Không loại bỏ event chỉ vì cùng container ID và action nếu chúng xảy ra ở hai thời điểm khác nhau.

### 11.3. Buffer và backpressure

Nếu hệ thống lưu trữ đích chậm, consumer cần buffer có giới hạn và chính sách backpressure. Nếu buffer đầy, ghi nhận số event bị drop và phát cảnh báo. Không âm thầm bỏ sự kiện mà vẫn báo consumer khỏe mạnh.

### 11.4. Gắn daemon identity

Actor.ID chỉ định danh đối tượng trong phạm vi daemon. Hai host có thể tạo container với ID khác nhau, nhưng dữ liệu phân tích cần thêm identity của host/daemon, Docker context hoặc endpoint đã được chuẩn hóa.

Không dùng tên context đơn thuần nếu tên có thể thay đổi hoặc được tái sử dụng. Gắn host identity ổn định theo inventory của tổ chức.

## 12. Bảo mật khi thu thập Docker events

Để gọi Docker API, client cần quyền truy cập daemon. Trên cài đặt rootful phổ biến, quyền đọc socket Docker thường có thể dẫn đến quyền điều khiển daemon rộng, không chỉ quyền đọc event stream.

Không mount /var/run/docker.sock vào container giám sát chỉ vì muốn đọc sự kiện mà không đánh giá quyền API thực tế. Nếu collector chạy trong container:

- Ưu tiên agent chạy trên host hoặc một dịch vụ quản trị riêng.
- Nếu phải dùng socket, đặt collector trong vùng tin cậy và giới hạn ai có thể truy cập collector.
- Cân nhắc proxy/API authorization chỉ cho phép endpoint events cùng endpoint metadata thật sự cần.
- Không giả định mount socket :ro giới hạn API ở chế độ read-only.
- Không expose Docker API qua TCP không mã hóa hoặc không xác thực.
- Bảo vệ output vì event attributes và labels có thể chứa thông tin nội bộ.
- Ghi audit cho thao tác quản trị collector và quyền truy cập dữ liệu sự kiện.

### 12.1. Label không phải nơi lưu secret

Label hữu ích để gắn project, service, team hoặc môi trường vào container. Tuy nhiên, label có thể xuất hiện trong event attributes và Docker inspect. Không đặt password, API token hoặc private key vào label.

### 12.2. Giới hạn quyền người đọc event

Event có thể tiết lộ tên image nội bộ, tên service, đường dẫn mount, label, network và một số thuộc tính runtime. Cấp quyền xem dữ liệu event theo vai trò vận hành; redact thông tin nhạy cảm trước khi forward tới hệ thống có nhiều người dùng.

## 13. Sử dụng event trong cảnh báo và tự động hóa

Event có thể kích hoạt hành động phản ứng, nhưng cần tránh biến mọi event thành cảnh báo:

- create và destroy có thể xảy ra thường xuyên trong CI hoặc autoscaling.
- start/stop có thể là một phần bình thường của rollout.
- die có thể bình thường với batch job chạy xong.
- oom là tín hiệu cần điều tra, nhưng phải đối chiếu memory metrics và trạng thái container.
- health_status chuyển sang unhealthy có thể cần alert theo thời gian duy trì, không chỉ một event đơn lẻ.

### 13.1. Cảnh báo container dừng ngoài kế hoạch

Một rule có thể phát cảnh báo khi service quan trọng phát event die mà không có deployment hoặc maintenance window tương ứng. Để giảm false positive, cần:

- Gắn service criticality bằng label không nhạy cảm.
- Đối chiếu với deployment event và lịch bảo trì.
- Kiểm tra restart policy và số lần restart.
- Dùng health check hoặc metrics để xác định ảnh hưởng người dùng.
- Gom các event lặp thành một incident thay vì gửi nhiều alert.

### 13.2. Không tự động xóa container chỉ vì event die

Một automation nhận event die rồi xóa container ngay có thể làm mất bằng chứng, log hoặc cơ hội inspect. Với container cần điều tra, giữ lại đối tượng trong khoảng thời gian phù hợp và thu thập log/state trước khi cleanup.

Đối với batch workload, cleanup có thể hợp lệ nếu đã lưu exit code, log và metadata cần thiết. Quyết định phải dựa trên loại workload và chính sách retention.

### 13.3. Correlate với deployment

Khi rollout một service, event create/start/die/destroy có thể xuất hiện thành cụm. Gắn deployment ID, commit SHA và image digest vào label hoặc hệ thống deployment record để liên kết event với phiên bản. Không nhúng secret vào label.

Nếu có nhiều replica, theo dõi Actor.ID từng container và nhóm theo service label. Điều này giúp phân biệt một replica restart với toàn bộ stack bị thay thế.

## 14. Các loại sự kiện liên quan khác

Ngoài vòng đời container, một số event khác có ích:

| Loại | Ví dụ action | Ý nghĩa vận hành |
|---|---|---|
| image | pull, tag, untag, delete | Image được tải, gắn tag hoặc xóa |
| network | create, connect, disconnect, destroy | Network được tạo hoặc container tham gia/rời network |
| volume | create, mount, unmount, destroy tùy driver/phiên bản | Vòng đời volume và thao tác mount |
| daemon | reload | Cấu hình daemon được reload |
| service | create, update, remove trong môi trường swarm | Thay đổi service orchestration |
| container | health_status | Kết quả health check thay đổi |

Event network connect/disconnect có thể giúp điều tra container mất kết nối. Event image pull có thể giúp đối chiếu thời điểm node lấy image mới. Event volume cần được xem cùng cấu hình storage driver và trạng thái thực tế của filesystem.

## 15. Lỗi thường gặp khi dùng docker events

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không thấy event của host mong muốn | Docker context trỏ sang daemon khác | Kiểm tra docker context show và endpoint |
| Chỉ thấy event mới, không thấy lịch sử dài | Lịch sử event daemon có giới hạn | Forward event liên tục tới hệ thống lưu trữ |
| Consumer mất kết nối và bỏ lỡ event | Không reconnect hoặc khoảng gián đoạn vượt cửa sổ replay | Tự reconnect, replay overlap và cảnh báo gap |
| Thấy die nhưng không biết lý do | Event không chứa toàn bộ nguyên nhân | Đối chiếu inspect, logs, cgroup và kernel logs |
| Không thấy ứng dụng đã sẵn sàng | start không đồng nghĩa readiness | Dùng health check và probe ứng dụng |
| Cùng tên container xuất hiện nhiều lần | Container cũ bị xóa rồi tạo lại cùng tên | Dùng Actor.ID và daemon identity |
| Output có thông tin nhạy cảm | Label/attributes chứa metadata không phù hợp | Không lưu secret trong label; redact trước khi forward |
| Consumer trong container cần Docker socket | Quyền socket rộng hơn quyền đọc event | Chạy collector trên host hoặc dùng API proxy hẹp |
| Sự kiện dừng không theo thứ tự dự kiến | Nhiều action và trạng thái có thể xen kẽ | Đối chiếu timestamp, state và thao tác thực tế |

## 16. Quy trình theo dõi và điều tra

1. Xác nhận Docker context và daemon endpoint.
2. Chọn phạm vi theo type, container ID, project label hoặc action.
3. Khởi động docker events với cửa sổ thời gian phù hợp.
4. Dùng --format JSON nếu cần forward hoặc phân tích tự động.
5. Ghi lại timeNano, Type, Action, Actor.ID, attributes và daemon identity.
6. Khi thấy die/oom/health_status bất thường, lấy inspect và logs ngay.
7. Đối chiếu cgroup metrics, kernel logs và deployment record.
8. Nếu consumer bị ngắt, reconnect và replay một cửa sổ overlap.
9. Deduplicate có kiểm soát và cảnh báo nếu có khoảng trống dữ liệu.
10. Lưu event vào hệ thống bền vững theo retention và quyền truy cập.

## 17. Checklist trước khi đưa vào vận hành

- Đã xác định đúng Docker context và daemon.
- Đã hiểu event là dấu vết hành động, không phải trạng thái hiện tại.
- Đã chọn filter phù hợp mà không bỏ sót phạm vi cần theo dõi.
- Đã kiểm tra các action create, start, die, stop và destroy trên phiên bản Engine thực tế.
- Đã lưu Actor.ID, daemon identity, timestamp và attributes cần thiết.
- Đã xử lý trường tùy chọn và thay đổi schema.
- Đã có reconnect, replay overlap và cơ chế phát hiện event gap.
- Đã có buffer, backpressure và cảnh báo khi collector không gửi được dữ liệu.
- Không coi Docker event history là audit log dài hạn.
- Đã forward sự kiện quan trọng tới hệ thống lưu trữ tập trung.
- Không cấp Docker socket rộng cho collector nếu không cần.
- Không lưu secret trong label hoặc event metadata.
- Đã đối chiếu event với logs, inspect, metrics và deployment records.

## 18. Nguyên tắc kết luận

docker events cung cấp luồng sự kiện từ Docker daemon để theo dõi các mốc tạo, chạy, kết thúc, dừng và xóa container. Dùng type, event, container và label filter để giảm nhiễu; dùng since/until để giới hạn thời gian; dùng format JSON để chuyển tiếp và phân tích. Khi điều tra, ưu tiên Actor.ID, daemon identity và timestamp thay vì chỉ dựa vào tên container.

Event giúp xác định điều gì đã xảy ra và khi nào, nhưng không thay thế trạng thái hiện tại, application logs, metrics hoặc audit log. Lịch sử daemon có giới hạn và consumer có thể mất sự kiện khi gián đoạn. Với production, hãy forward event liên tục tới hệ thống bền vững, giám sát consumer, reconnect có replay overlap và kết hợp event với các nguồn quan sát khác để dựng lại vòng đời container đáng tin cậy.
