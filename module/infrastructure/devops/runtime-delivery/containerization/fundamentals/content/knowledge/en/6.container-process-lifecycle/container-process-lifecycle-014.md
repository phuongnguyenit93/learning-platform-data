# Phân biệt pause, unpause, stop và restart

## Bối cảnh và mục tiêu

Container engine cung cấp nhiều thao tác để điều khiển vòng đời container. Bốn thao tác thường gặp là **pause**, **unpause**, **stop** và **restart**. Tên gọi có vẻ gần nhau nhưng tác động lên tiến trình rất khác nhau.

- **Pause** tạm đóng băng các tiến trình trong container. Tiến trình không tiếp tục thực thi, nhưng trạng thái bộ nhớ và trạng thái tiến trình vẫn được giữ.
- **Unpause** bỏ trạng thái đóng băng để các tiến trình tiếp tục chạy từ trạng thái trước đó.
- **Stop** yêu cầu tiến trình chính kết thúc có kiểm soát, sau đó buộc kết thúc nếu hết thời gian chờ.
- **Restart** dừng container rồi khởi chạy lại cùng container đó theo cấu hình hiện có.

Chọn nhầm thao tác có thể làm mất công việc đang xử lý, khiến ứng dụng giữ lock quá lâu, làm gián đoạn kết nối hoặc tạo ra hành vi khác với mục tiêu bảo trì. Pause phù hợp với việc tạm dừng thực thi trong thời gian ngắn; stop phù hợp với shutdown; restart phù hợp khi cần khởi động lại tiến trình hoặc áp dụng thay đổi có hiệu lực khi container được tạo/chạy lại.

Bài học thuộc chương **Chạy container và quản lý vòng đời tiến trình** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích tác động của pause và unpause lên tiến trình container.
- Phân biệt pause với stop ở mức process, memory và vòng đời container.
- Mô tả cách stop gửi tín hiệu và sử dụng grace period.
- Giải thích restart là chuỗi dừng và khởi chạy lại container hiện có.
- Phân biệt lệnh restart với restart policy.
- Chọn thao tác phù hợp cho bảo trì, debug, shutdown và khôi phục dịch vụ.
- Quan sát trạng thái container và thực hành các thao tác bằng Docker hoặc Podman.

## Bốn thao tác và trạng thái container

Một container thường được quản lý quanh tiến trình chính. Engine theo dõi trạng thái của container và phối hợp với runtime để thực hiện các thao tác.

| Thao tác | Tác động lên tiến trình | Container sau thao tác | Dữ liệu trong memory |
|---|---|---|---|
| pause | Đóng băng tiến trình trong container | Paused | Được giữ |
| unpause | Cho tiến trình tiếp tục thực thi | Running | Được giữ và tiếp tục sử dụng |
| stop | Yêu cầu tiến trình kết thúc; có thể gửi tín hiệu buộc dừng sau timeout | Exited | Không còn trạng thái tiến trình đang chạy |
| restart | Stop rồi start lại cùng container | Running nếu khởi động thành công | Trạng thái tiến trình cũ mất; tiến trình mới được tạo |

Luồng trạng thái khái quát:

    Created
       |
       | start
       v
    Running <-------------------+
       |                        |
       | pause                  | unpause
       v                        |
    Paused ---------------------+
       |
       | stop (engine yêu cầu dừng)
       v
    Exited
       |
       | start
       v
    Running

Restart là thao tác gồm dừng container đang chạy và khởi chạy lại. Nếu container đã dừng, lệnh start có thể khởi chạy nó mà không cần thực hiện giai đoạn stop.

Một container đang ở trạng thái paused vẫn được xem là tồn tại và giữ tài nguyên như memory, filesystem, namespace và các cấu trúc kernel liên quan. Một container đã stop không còn tiến trình ứng dụng đang chạy; writable layer và cấu hình container vẫn tồn tại cho đến khi container bị xóa.

## Pause: tạm đóng băng tiến trình

### Pause hoạt động như thế nào?

Pause yêu cầu runtime tạm ngừng thực thi các tiến trình thuộc container. Trên Linux, container engine thường sử dụng cơ chế freezer của cgroups để đóng băng nhóm tiến trình.

Với cgroups v1, freezer là một controller riêng. Với cgroups v2, chức năng đóng băng được tích hợp trong unified hierarchy qua file cgroup.freeze; trạng thái thực tế có thể quan sát qua cgroup.events. Runtime và engine xử lý chi tiết này, nên người dùng thường chỉ cần gọi lệnh pause.

Khi tiến trình bị đóng băng:

- CPU không tiếp tục thực thi lệnh của các tiến trình trong nhóm.
- Trạng thái memory của tiến trình được giữ nguyên.
- File descriptor, socket và các cấu trúc kernel mà tiến trình đang giữ vẫn tồn tại.
- Các tiến trình không chạy tiếp cho đến khi được unpause hoặc bị kết thúc.
- Container vẫn tồn tại và engine báo trạng thái paused.

Ví dụ:

    docker pause web

Với Podman:

    podman pause web

Lệnh trả về khi engine đã thực hiện yêu cầu pause theo cơ chế của runtime. Các tiến trình bên trong container không tiếp tục xử lý request hoặc chạy background task trong thời gian bị đóng băng.

### Pause không phải snapshot hay suspend máy ảo

Pause không tạo snapshot bộ nhớ ra file, không lưu trạng thái để chuyển sang máy khác và không phải thao tác hibernate. Memory vẫn chiếm chỗ trên host; các tiến trình vẫn tồn tại trong kernel nhưng bị ngăn thực thi.

Pause cũng không đóng container và không xóa writable layer. Khi unpause, tiến trình tiếp tục từ trạng thái đã được giữ, giống như một nhóm process được tạm ngừng rồi chạy tiếp.

### Tác động đến network và ứng dụng

Pause tập trung vào việc đóng băng tiến trình. Network stack của host và các thành phần kernel không bị tắt theo cùng cách với tiến trình ứng dụng. Vì ứng dụng không đọc socket hoặc xử lý request trong thời gian pause:

- Gói tin có thể tiếp tục đến network namespace hoặc socket queue.
- Buffer có giới hạn; dữ liệu có thể bị trễ, queue đầy hoặc kết nối bị timeout.
- Load balancer, client hoặc peer có thể coi dịch vụ không phản hồi.
- Heartbeat và health check ở cấp ứng dụng có thể thất bại.
- Lock và transaction đang giữ có thể tồn tại lâu hơn dự kiến.

Pause một database giữa transaction hoặc một service đang giữ distributed lock có thể gây hậu quả vận hành. Pause chỉ phù hợp khi đã hiểu trạng thái workload và thời gian đóng băng được kiểm soát.

### Khi nào nên dùng pause?

Pause hữu ích trong một số tình huống:

- Tạm ngừng workload ngắn hạn để thực hiện thao tác kiểm tra có kiểm soát.
- Đóng băng tiến trình trong môi trường lab để quan sát trạng thái.
- Tạm dừng một container không cần xử lý CPU trong thời gian ngắn nhưng muốn giữ nguyên trạng thái memory.
- Hỗ trợ một quy trình quản trị hoặc debug có yêu cầu giữ nguyên process state.

Pause không phải lựa chọn mặc định để bảo trì dịch vụ dài hạn. Nếu cần triển khai phiên bản mới, thay đổi cấu hình khởi chạy hoặc giải phóng tài nguyên, thường nên shutdown và khởi chạy lại theo quy trình phù hợp.

## Unpause: tiếp tục tiến trình đã pause

Unpause bỏ trạng thái freezer và cho các tiến trình trong container tiếp tục thực thi. Nó không tạo process mới, không đọc lại image và không khởi động lại ứng dụng.

Ví dụ:

    docker unpause web

Với Podman:

    podman unpause web

Sau unpause:

- Tiến trình tiếp tục từ trạng thái trước khi pause.
- Memory, file descriptor và trạng thái process được giữ.
- Ứng dụng có thể tiếp tục xử lý các socket và timer đang chờ.
- Các request hoặc heartbeat đã timeout ở phía client không tự động được khôi phục.
- Nếu container đã stop hoặc exited, unpause không phải thao tác thay thế cho start.

Unpause chỉ có ý nghĩa với container đang ở trạng thái paused. Nếu lệnh báo container không ở trạng thái paused, hãy kiểm tra trạng thái hiện tại thay vì lặp lại lệnh.

## Stop: kết thúc tiến trình có kiểm soát

### Stop hoạt động như thế nào?

Stop yêu cầu container kết thúc. Với Docker, lệnh phổ biến là:

    docker stop web

Engine gửi stop signal đến tiến trình chính của container. Mặc định phổ biến là SIGTERM, trừ khi image hoặc cấu hình container chỉ định tín hiệu khác. Engine chờ một khoảng grace period để ứng dụng có thể shutdown. Nếu tiến trình vẫn chưa kết thúc sau thời gian chờ, engine gửi SIGKILL để buộc kết thúc.

Có thể chỉ định thời gian chờ:

    docker stop --time 30 web

Trong ví dụ này, engine chờ tối đa 30 giây trước khi buộc dừng. Thời gian thực tế còn phụ thuộc phiên bản, runtime và trạng thái tiến trình.

Podman có lệnh tương tự:

    podman stop --time 30 web

### Vì sao cần graceful shutdown?

Ứng dụng thường cần thời gian để:

- Ngừng nhận công việc mới.
- Hoàn tất hoặc hủy request đang xử lý.
- Flush dữ liệu và log.
- Đóng kết nối database, message broker và socket.
- Giải phóng lock hoặc lease.
- Dừng worker con và thu hồi trạng thái tiến trình.
- Ghi trạng thái cuối cùng trước khi thoát.

Ứng dụng cần cài signal handler phù hợp cho stop signal. Nếu không xử lý SIGTERM, hoặc PID 1 không chuyển tiếp tín hiệu đúng cách, tiến trình có thể không dừng trong grace period và bị SIGKILL.

SIGKILL không cho ứng dụng chạy cleanup handler. Vì vậy, stop với timeout quá ngắn có thể khiến ứng dụng bị kết thúc đột ngột.

### Stop khác pause

Stop kết thúc tiến trình và giải phóng trạng thái thực thi của nó. Pause chỉ đóng băng tiến trình và giữ nguyên trạng thái.

Sau stop, container ở trạng thái exited. Người dùng có thể xem log, inspect, start lại hoặc xóa container. Sau pause, container ở trạng thái paused và cần unpause để tiếp tục thực thi trạng thái cũ.

Stop phù hợp khi:

- Triển khai phiên bản ứng dụng mới.
- Thay đổi cấu hình khởi chạy cần tạo lại container.
- Tắt dịch vụ để bảo trì.
- Dừng workload không còn cần thiết.
- Thực hiện shutdown theo quy trình vận hành.

## Restart: dừng rồi khởi chạy lại cùng container

### Restart hoạt động như thế nào?

Restart là thao tác dừng container rồi khởi chạy lại container hiện có. Ví dụ:

    docker restart web

Có thể chỉ định thời gian chờ cho giai đoạn stop:

    docker restart --time 30 web

Với Podman:

    podman restart --time 30 web

Quá trình restart về cơ bản gồm:

1. Engine yêu cầu tiến trình hiện tại kết thúc theo cơ chế stop.
2. Engine chờ grace period.
3. Nếu tiến trình không kết thúc, engine có thể gửi SIGKILL.
4. Runtime khởi chạy lại container bằng cấu hình đã lưu.
5. Tiến trình chính mới được tạo và container chuyển về trạng thái running nếu khởi động thành công.

Restart không khôi phục memory state của tiến trình cũ. Nó tạo tiến trình mới từ image và cấu hình container hiện có. Dữ liệu trong writable layer và volume vẫn được giữ theo vòng đời tương ứng của chúng.

### Restart không giống recreate

Restart khởi động lại cùng container ID và cấu hình container đã tạo. Nó không tự động build image mới, pull image mới theo tag hoặc áp dụng mọi thay đổi trong Dockerfile/Compose file vào container hiện có.

Nếu image tag đã được cập nhật trên registry, container hiện có vẫn tham chiếu image ID mà nó được tạo từ trước. Để dùng image mới, thường cần pull image và recreate container bằng quy trình triển khai phù hợp.

Tương tự, thay đổi các tham số lúc tạo container như port mapping, mount, environment hoặc một số cấu hình runtime thường yêu cầu tạo lại container. Restart không sửa cấu hình đã lưu của container.

### Dữ liệu sau restart

| Loại dữ liệu | Sau restart cùng container |
|---|---|
| Memory của tiến trình | Mất; process mới có address space mới |
| Biến toàn cục và trạng thái trong RAM | Mất, ứng dụng phải khởi tạo lại |
| File chỉ nằm trong writable layer | Thường được giữ vì container không bị xóa |
| Named volume | Được giữ theo vòng đời volume |
| Bind mount | Dữ liệu ở host tiếp tục tồn tại |
| Log đã được engine thu thập | Có thể tiếp tục xem theo logging driver |
| Kết nối mạng đang mở | Bị đóng khi tiến trình dừng; ứng dụng tạo kết nối mới sau restart |

Restart có thể khôi phục một tiến trình bị treo hoặc yêu cầu ứng dụng nạp lại trạng thái từ storage, nhưng không đảm bảo dữ liệu trong memory được bảo toàn. Ứng dụng cần có cơ chế persistence phù hợp.

## Phân biệt restart command và restart policy

Đây là hai tính năng dễ bị nhầm.

**Restart command** là thao tác người dùng yêu cầu engine restart container ngay lúc đó.

**Restart policy** là chính sách engine áp dụng khi container thoát hoặc daemon khởi động lại, tùy điều kiện của policy. Ví dụ với Docker:

    docker run -d \
      --name worker \
      --restart unless-stopped \
      my-worker:1.0

Một số policy phổ biến:

| Policy | Ý nghĩa khái quát |
|---|---|
| no | Không tự động restart |
| on-failure | Restart khi tiến trình thoát với exit code khác 0; có thể giới hạn số lần |
| always | Tự động restart khi container dừng, theo quy tắc của engine |
| unless-stopped | Tự động restart trừ khi container đã được người dùng chủ động stop theo trạng thái được ghi nhận |

Chi tiết hành vi có thể khác theo engine và phiên bản. Restart policy không thay thế health check, readiness check hoặc cơ chế orchestration. Một container có thể được restart thành công nhưng ứng dụng vẫn không sẵn sàng phục vụ request.

Với Docker, có thể cập nhật policy cho container hiện có bằng:

    docker update --restart unless-stopped worker

Cần lựa chọn policy theo đặc tính ứng dụng. Nếu ứng dụng crash liên tục, policy tự động restart có thể tạo vòng lặp restart mà không giải quyết nguyên nhân gốc.

## Trạng thái container và cách kiểm tra

Có thể dùng các lệnh sau để xem trạng thái:

    docker ps
    docker ps -a

docker ps thường liệt kê container đang chạy, bao gồm container paused theo cách hiển thị của engine. docker ps -a bao gồm cả container đã dừng.

Inspect cho biết trạng thái chi tiết:

    docker inspect --format '{{.State.Status}}' web
    docker inspect --format '{{.State.ExitCode}}' web
    docker inspect --format '{{.State.Error}}' web

Các trạng thái thường gặp trong Docker gồm created, running, paused, restarting, exited và dead. Không phải mọi trạng thái đều xuất hiện trong mọi workflow.

Có thể xem log sau stop hoặc restart:

    docker logs --tail 100 web

Theo dõi log liên tục:

    docker logs -f web

Ngắt lệnh theo dõi log không dừng container. Đây là thao tác quan sát output, tách biệt với pause, stop và restart.

## So sánh tổng hợp

| Tiêu chí | Pause | Unpause | Stop | Restart |
|---|---|---|---|---|
| Mục đích | Tạm đóng băng thực thi | Tiếp tục thực thi | Kết thúc tiến trình | Dừng rồi chạy lại |
| Tiến trình hiện tại | Được giữ nhưng không chạy | Tiếp tục chạy | Kết thúc | Kết thúc; process mới được tạo |
| Memory | Giữ nguyên | Giữ nguyên và tiếp tục dùng | Trạng thái process được giải phóng | Khởi tạo memory mới |
| PID | Giữ nguyên khi paused | Giữ nguyên | PID cũ kết thúc | Tiến trình mới thường có PID mới |
| Network/socket | Cấu trúc vẫn tồn tại, ứng dụng không xử lý | Tiếp tục xử lý | Kết nối của tiến trình đóng | Ứng dụng tạo kết nối mới |
| Writable layer | Giữ nguyên | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| Volume/bind mount | Giữ nguyên | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| Graceful shutdown | Không | Không | Có, theo stop signal và timeout | Có trong giai đoạn stop |
| Lệnh Docker | pause | unpause | stop | restart |

Có thể ghi nhớ theo mục tiêu:

- Muốn tạm ngừng thực thi và giữ nguyên process state: pause.
- Muốn tiếp tục process đã đóng băng: unpause.
- Muốn kết thúc ứng dụng có kiểm soát: stop.
- Muốn kết thúc rồi tạo lại tiến trình trong cùng container: restart.

## Thực hành với Docker

Các bước sau dùng image Nginx để quan sát trạng thái container. Có thể thay docker bằng podman nếu engine hỗ trợ các thao tác tương ứng.

### Bước 1: Tạo container chạy nền

    docker run -d --name lifecycle-web -p 8080:80 nginx:alpine

Kiểm tra:

    docker ps
    docker inspect --format '{{.State.Status}}' lifecycle-web

Container thường ở trạng thái running.

### Bước 2: Pause container

    docker pause lifecycle-web

Kiểm tra trạng thái:

    docker inspect --format '{{.State.Status}}' lifecycle-web

Trạng thái được báo là paused. Tiến trình Nginx không thực thi trong thời gian pause. Thử gửi request đến cổng 8080 có thể thấy request không được xử lý đúng hạn hoặc bị timeout tùy môi trường.

### Bước 3: Unpause container

    docker unpause lifecycle-web

Kiểm tra lại:

    docker inspect --format '{{.State.Status}}' lifecycle-web
    curl --max-time 3 http://localhost:8080

Container trở lại running và Nginx tiếp tục phục vụ request nếu ứng dụng vẫn khỏe.

### Bước 4: Stop container

    docker stop --time 10 lifecycle-web

Kiểm tra:

    docker ps -a
    docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' lifecycle-web

Container chuyển sang exited sau khi tiến trình chính kết thúc. Writable layer vẫn tồn tại vì container chưa bị xóa.

### Bước 5: Start lại container đã stop

    docker start lifecycle-web
    docker ps

Start khởi chạy lại container đã dừng. Tiến trình Nginx được tạo mới, còn container ID và writable layer vẫn thuộc container hiện có.

### Bước 6: Restart container

    docker restart --time 10 lifecycle-web
    docker inspect --format '{{.State.Status}}' lifecycle-web

Restart thực hiện stop rồi start. Quan sát log và trạng thái để xác nhận tiến trình đã khởi động lại.

### Bước 7: Dọn dẹp

    docker stop lifecycle-web
    docker rm lifecycle-web

Nếu container đang chạy, stop kết thúc tiến trình; rm xóa container đã dừng. Nếu muốn xóa container đang chạy trực tiếp, cần dùng thao tác force phù hợp, nhưng trong bài lab nên dừng có kiểm soát trước.

## Thực hành với Podman

Podman có các lệnh tương tự:

    podman run -d --name lifecycle-web -p 8080:80 docker.io/library/nginx:alpine

    podman pause lifecycle-web
    podman inspect --format '{{.State.Status}}' lifecycle-web

    podman unpause lifecycle-web
    podman inspect --format '{{.State.Status}}' lifecycle-web

    podman stop --time 10 lifecycle-web
    podman start lifecycle-web
    podman restart --time 10 lifecycle-web

    podman stop lifecycle-web
    podman rm lifecycle-web

Tùy phiên bản Podman và backend, một số tùy chọn hoặc cách hiển thị trạng thái có thể khác. Dùng podman --help và podman inspect để xác nhận cú pháp trên môi trường thực hành.

## Tình huống vận hành và lựa chọn thao tác

### Bảo trì ngắn cần giữ process state

Nếu cần đóng băng workload trong một khoảng ngắn để quan sát hoặc thực hiện thao tác được kiểm soát, pause có thể phù hợp. Cần tính đến timeout của client, health check, lock và việc tiến trình không xử lý request trong lúc pause. Sau thao tác, unpause để tiếp tục.

### Triển khai phiên bản mới

Nếu image mới đã được build và push, stop/restart container hiện có không tự động chuyển container sang image mới. Cần pull image mới và recreate container theo cấu hình triển khai để container sử dụng image mới.

### Ứng dụng bị treo

Pause rồi unpause thường không sửa được deadlock hoặc lỗi logic; nó chỉ tạm dừng và tiếp tục trạng thái cũ. Restart có thể khởi tạo lại process nhưng làm mất trạng thái trong memory. Trước khi restart, cần xem log, exit status, health và khả năng dữ liệu đã được ghi bền vững.

### Container cần dừng an toàn

Dùng stop với grace period phù hợp. Kiểm tra ứng dụng có xử lý SIGTERM, có hoàn tất transaction và flush dữ liệu không. Chỉ tăng timeout nếu ứng dụng cần thêm thời gian thực sự; timeout dài không thay thế graceful shutdown đúng cách.

### Container tự restart liên tục

Kiểm tra restart policy, exit code, log, health check và nguyên nhân tiến trình kết thúc. Một policy như always có thể khiến container tiếp tục khởi chạy sau mỗi lần thoát, nhưng không sửa lỗi cấu hình hoặc lỗi ứng dụng.

## Những lỗi và nhầm lẫn thường gặp

| Nhầm lẫn hoặc lỗi | Cách hiểu và hướng xử lý |
|---|---|
| Pause giống stop | Pause đóng băng tiến trình và giữ memory; stop kết thúc tiến trình |
| Unpause giống start | Unpause tiếp tục process đang tồn tại; start tạo tiến trình mới trong container đã dừng |
| Restart giữ nguyên trạng thái RAM | Restart tạo process mới; trạng thái memory cũ mất |
| Pause giải phóng tài nguyên memory | Memory vẫn được giữ trong khi paused |
| Restart cập nhật image mới | Restart dùng image/container configuration hiện có; muốn dùng image mới thường phải recreate |
| Stop xóa container | Stop chỉ kết thúc tiến trình; container và writable layer vẫn tồn tại |
| Restart policy là lệnh restart | Policy là quy tắc tự động; restart command là thao tác chủ động tại một thời điểm |
| Pause dịch vụ dài hạn là an toàn | Process giữ lock và socket nhưng không xử lý; peer có thể timeout |
| Tăng stop timeout luôn giải quyết shutdown | Ứng dụng vẫn phải xử lý stop signal và hoàn tất cleanup |
| Unpause container đã exited | Unpause chỉ áp dụng cho container đang paused; container exited cần start |

## Ghi nhớ

Pause dùng freezer cgroup để tạm đóng băng tiến trình trong container và giữ nguyên trạng thái memory. Unpause bỏ trạng thái đóng băng để tiến trình tiếp tục. Hai thao tác này không tạo process mới và không phải snapshot.

Stop yêu cầu tiến trình kết thúc có kiểm soát bằng stop signal, chờ grace period rồi có thể dùng SIGKILL nếu tiến trình không thoát. Restart là stop kết hợp start trên cùng container: tiến trình cũ kết thúc, tiến trình mới được tạo, trong khi writable layer và volume tiếp tục theo vòng đời lưu trữ của chúng.

Restart command khác restart policy. Restart cũng không tự động dùng image mới; muốn thay image hoặc thay đổi cấu hình lúc tạo container thường cần pull và recreate. Hãy chọn thao tác theo mục tiêu thực tế, kiểm tra trạng thái bằng ps/inspect, xem log và bảo đảm ứng dụng xử lý graceful shutdown trước khi triển khai trên môi trường quan trọng.
