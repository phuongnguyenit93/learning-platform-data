# Kiến thức Linux, mạng, container và hệ thống phân tán cần chuẩn bị

Module **DEVOPS_ORCHESTRATION_FUNDAMENTALS** giúp người học hiểu cách điều phối container trên một cluster: hệ thống ghi nhận trạng thái mong muốn, chọn node để chạy workload, cung cấp khả năng discovery và lưu trữ, theo dõi vòng đời workload, rollout phiên bản, tự phục hồi và mở rộng quy mô. Các khái niệm này dựa trên những cơ chế phổ biến trong Kubernetes.

Để hiểu được hành vi của cluster, người học cần một nền tảng vừa đủ về hệ điều hành Linux, mạng máy tính, container và hệ thống phân tán. Bốn mảng kiến thức liên kết với nhau: Linux quản lý tiến trình và tài nguyên trên từng node; mạng kết nối các tiến trình và node; container đóng gói ứng dụng cùng môi trường chạy; hệ thống phân tán giải thích cách nhiều node phối hợp khi có độ trễ, lỗi hoặc trạng thái thay đổi. Bài này hệ thống hóa những kiến thức nền cần chuẩn bị và chỉ ra cách chúng xuất hiện trong hoạt động điều phối.

## 1. Bức tranh tổng thể

Hãy hình dung một ứng dụng web được triển khai trên ba máy chủ. Mỗi máy chủ chạy Linux. Ứng dụng được đóng gói thành container image và khởi chạy thành các container. Các container cần giao tiếp qua mạng, có thể cần đọc dữ liệu từ volume và phải được giám sát để biết khi nào sẵn sàng phục vụ.

Khi một máy chủ gặp sự cố, cluster cần nhận biết workload bị ảnh hưởng và tạo workload thay thế trên node phù hợp. Khi phiên bản ứng dụng mới được triển khai, hệ thống cần thay thế các bản cũ theo tiến trình có kiểm soát. Khi lượng truy cập tăng, hệ thống có thể tăng số bản sao ứng dụng nếu có đủ tài nguyên và chính sách autoscaling phù hợp.

Những tình huống đó dựa trên các câu hỏi nền tảng:

- Linux đang chạy tiến trình nào, tiến trình dùng bao nhiêu CPU và bộ nhớ, và người dùng nào có quyền điều khiển nó?
- Một tiến trình có thể lắng nghe trên cổng nào, địa chỉ IP được định tuyến ra sao và tên dịch vụ được phân giải như thế nào?
- Image khác container đang chạy ở điểm nào, dữ liệu được lưu ở đâu và container phản ứng thế nào khi nhận tín hiệu dừng?
- Điều gì xảy ra khi một node, một tiến trình hoặc một kết nối mạng bị lỗi? Hệ thống phát hiện và khôi phục trạng thái ra sao?

## 2. Nền tảng Linux

Linux thường là hệ điều hành của các node trong cluster. Người học không cần quản trị sâu một bản phân phối cụ thể, nhưng cần hiểu cách Linux tổ chức tài nguyên và cung cấp môi trường cho tiến trình chạy.

### 2.1. Hệ thống tệp và mount

Linux tổ chức tài nguyên dưới dạng một cây thư mục bắt đầu từ `/`. Một số đường dẫn thường gặp:

| Đường dẫn | Vai trò thường gặp |
| --- | --- |
| `/etc` | Cấu hình hệ thống và dịch vụ |
| `/var/log` | Log của hệ thống và ứng dụng |
| `/var/lib` | Dữ liệu trạng thái của một số dịch vụ |
| `/tmp` | Tệp tạm thời |
| `/proc` | Thông tin ảo về tiến trình và kernel |
| `/sys` | Thông tin thiết bị và các giao diện kernel |
| `/dev` | Các thiết bị được biểu diễn dưới dạng tệp |

Một filesystem có thể được gắn (mount) vào một thư mục trong cây này. Vì vậy, đường dẫn mà tiến trình nhìn thấy có thể thuộc filesystem riêng hoặc thiết bị lưu trữ khác với filesystem gốc. Khái niệm mount đặc biệt quan trọng khi container cần đọc cấu hình, ghi log hoặc lưu dữ liệu bền vững qua nhiều lần khởi động.

Trong môi trường container, một thư mục từ node có thể được mount vào container. Nếu container bị tạo lại, lớp filesystem ghi tạm của container thường không phải nơi thích hợp để giữ dữ liệu cần tồn tại lâu dài. Dữ liệu đó cần một volume hoặc cơ chế lưu trữ bền vững được quản lý riêng.

### 2.2. Tiến trình, tín hiệu và vòng đời

Tiến trình (process) là một chương trình đang thực thi. Mỗi tiến trình có PID, thông tin người dùng, trạng thái, tài nguyên đang sử dụng và các luồng thực thi. Tiến trình có thể tạo tiến trình con; hệ điều hành lập lịch cho các tiến trình và phân chia thời gian CPU.

Người học nên hiểu các trạng thái tiến trình ở mức cơ bản, cách xem tiến trình đang chạy và cách một tiến trình kết thúc. Khi cần dừng một dịch vụ, hệ thống thường gửi tín hiệu `SIGTERM` để tiến trình có cơ hội đóng kết nối, hoàn tất công việc và giải phóng tài nguyên. `SIGKILL` buộc tiến trình kết thúc và không cho tiến trình tự xử lý quá trình dừng. Vì vậy, ứng dụng nên xử lý tín hiệu dừng một cách phù hợp.

Trong container, tiến trình chính thường chạy với PID 1 bên trong không gian PID của container. Tiến trình này cần nhận và xử lý tín hiệu dừng đúng cách; nếu ứng dụng tạo tiến trình con, nó cũng cần xử lý các tiến trình con đã kết thúc. Cách viết `ENTRYPOINT` và `CMD` trong image có thể ảnh hưởng đến việc tín hiệu được chuyển đến ứng dụng.

Một tiến trình đang tồn tại chưa chắc ứng dụng đã sẵn sàng phục vụ. Tiến trình có thể đang khởi tạo kết nối cơ sở dữ liệu, nạp dữ liệu hoặc chờ một dịch vụ phụ thuộc. Sự khác biệt giữa trạng thái đang chạy và trạng thái sẵn sàng là cơ sở để hiểu health check và readiness probe.

### 2.3. Người dùng, nhóm và quyền truy cập

Linux gắn mỗi tiến trình và tệp với người dùng (UID) và nhóm (GID). Quyền đọc, ghi và thực thi được xét theo chủ sở hữu, nhóm và những người dùng khác. Tài khoản `root` có quyền quản trị rộng; ứng dụng nên chạy với quyền tối thiểu cần thiết để giảm hậu quả khi có lỗi hoặc bị khai thác.

Các khái niệm này xuất hiện trực tiếp khi cấu hình container. Một ứng dụng có thể không đọc được tệp được mount nếu UID/GID trong container không phù hợp với quyền của tệp trên node. Việc chạy container bằng `root` cũng có ảnh hưởng đến ranh giới bảo mật. Người học nên biết cách kiểm tra chủ sở hữu, quyền truy cập và người dùng hiện tại.

### 2.4. CPU, bộ nhớ, đĩa và log

Mỗi tiến trình tiêu thụ tài nguyên. CPU thể hiện lượng thời gian xử lý; bộ nhớ chứa dữ liệu đang được sử dụng; đĩa lưu dữ liệu lâu dài và dữ liệu tạm; log ghi lại sự kiện để hỗ trợ vận hành và chẩn đoán.

Hai khái niệm cần phân biệt khi đọc số liệu là mức sử dụng (usage) và giới hạn (limit). Một tiến trình có thể sử dụng nhiều tài nguyên hơn mức mà môi trường cho phép. Cơ chế cgroups của Linux hỗ trợ theo dõi và giới hạn tài nguyên cho nhóm tiến trình; container runtime và nền tảng điều phối sử dụng các cơ chế này để thực thi giới hạn CPU và bộ nhớ.

Các lệnh sau hữu ích khi quan sát một node Linux:

| Lệnh | Mục đích |
| --- | --- |
| `ps -ef` | Liệt kê tiến trình |
| `top` hoặc `htop` | Quan sát CPU và bộ nhớ theo thời gian |
| `free -h` | Xem tình trạng bộ nhớ |
| `df -h` | Xem dung lượng filesystem |
| `du -sh <path>` | Ước lượng dung lượng một thư mục |
| `systemctl status <service>` | Xem trạng thái dịch vụ trên hệ thống dùng systemd |
| `journalctl -u <service>` | Đọc log của dịch vụ trên hệ thống dùng journald |
| `ss -lntup` | Xem các socket TCP/UDP đang lắng nghe |

Tên lệnh và công cụ có thể khác nhau giữa các bản phân phối Linux. Điều cần nắm là cách tìm tiến trình, tài nguyên, socket, log và trạng thái dịch vụ khi ứng dụng không hoạt động như mong đợi.

## 3. Nền tảng mạng máy tính

Các workload trong cluster thường giao tiếp qua mạng. Việc hiểu địa chỉ, định tuyến, cổng, DNS và các giao thức ứng dụng giúp người học xác định một lỗi nằm ở ứng dụng, tiến trình, cấu hình mạng hay dịch vụ phụ thuộc.

### 3.1. Địa chỉ IP, subnet và định tuyến

Địa chỉ IP xác định một giao diện mạng trong một phạm vi mạng. Subnet hoặc CIDR biểu diễn phần địa chỉ thuộc mạng, ví dụ `192.168.10.0/24`. Default gateway là điểm chuyển tiếp lưu lượng đến những mạng khác. Bảng định tuyến quyết định gói tin được gửi qua giao diện hoặc next hop nào.

Một node có thể có nhiều giao diện và nhiều địa chỉ IP. Container cũng có thể có network namespace và địa chỉ mạng riêng. Do đó, địa chỉ `localhost` bên trong container chỉ trỏ đến chính network namespace đó; nó không tự động trỏ đến máy chủ hoặc container khác.

NAT (Network Address Translation) thay đổi địa chỉ hoặc cổng khi lưu lượng đi qua một ranh giới mạng. Port mapping của container thường dùng cơ chế chuyển tiếp để đưa kết nối từ cổng trên node vào cổng của container. Mở một cổng trên node cũng không tự động bảo đảm dịch vụ có thể truy cập từ mọi nơi: firewall, route và chính sách mạng vẫn có thể chặn kết nối.

### 3.2. Cổng, socket và TCP/UDP

Địa chỉ IP xác định giao diện mạng; cổng xác định điểm cuối dịch vụ trên máy đó. Một socket là điểm giao tiếp được tiến trình sử dụng. Ví dụ, máy chủ web có thể lắng nghe TCP trên cổng `80` hoặc `443`.

TCP cung cấp luồng dữ liệu có kết nối, đảm bảo thứ tự và truyền lại dữ liệu khi cần. UDP gửi datagram mà không thiết lập kết nối theo cách của TCP; ứng dụng tự xử lý những yêu cầu về độ tin cậy nếu cần. Người học nên biết HTTP thường chạy trên TCP, DNS thường sử dụng UDP và cũng có thể sử dụng TCP, và một dịch vụ có thể lắng nghe trên một giao thức/cổng cụ thể.

Khi chẩn đoán kết nối, hãy kiểm tra theo thứ tự: tên có phân giải ra địa chỉ đúng không; địa chỉ có thể định tuyến đến không; cổng có tiến trình lắng nghe không; firewall hoặc chính sách mạng có cho phép không; cuối cùng ứng dụng có phản hồi đúng giao thức không.

### 3.3. DNS và discovery

DNS ánh xạ tên miền hoặc tên máy sang thông tin địa chỉ. Nhờ DNS, ứng dụng có thể kết nối đến một tên ổn định thay vì phải biết địa chỉ IP của từng tiến trình.

Trong cluster, địa chỉ của một workload có thể thay đổi khi workload được tạo lại hoặc chuyển sang node khác. Cơ chế service discovery cung cấp một tên hoặc điểm truy cập ổn định để các thành phần khác tìm được dịch vụ. Kubernetes thường tích hợp DNS nội bộ để workload có thể truy cập Service bằng tên.

DNS có cache và TTL, vì vậy thay đổi bản ghi không nhất thiết xuất hiện tức thời ở mọi nơi. Khi gặp lỗi discovery, cần xem xét cả bản ghi, cấu hình resolver, phạm vi mạng và thời gian cache.

### 3.4. HTTP, HTTPS và TLS

HTTP định nghĩa cách client và server trao đổi request/response. Một request thường có method, đường dẫn, header và có thể có body; response có status code, header và nội dung trả về. Các mã trạng thái như `200`, `404` và `503` giúp phân biệt phản hồi thành công, tài nguyên không tồn tại và dịch vụ tạm thời không đáp ứng.

HTTPS là HTTP được bảo vệ bằng TLS. TLS hỗ trợ mã hóa dữ liệu trên đường truyền, xác thực máy chủ thông qua chứng chỉ và bảo vệ tính toàn vẹn của dữ liệu. Khi kết nối HTTPS lỗi, cần xem xét tên máy chủ, chứng chỉ, thời hạn chứng chỉ và cấu hình TLS.

Một số lệnh hỗ trợ kiểm tra mạng:

| Lệnh | Mục đích |
| --- | --- |
| `ip addr` | Xem địa chỉ trên các giao diện mạng |
| `ip route` | Xem bảng định tuyến |
| `ss -lntup` | Xem socket đang lắng nghe |
| `getent hosts <name>` hoặc `dig <name>` | Kiểm tra phân giải tên |
| `curl -v http://<host>:<port>` | Quan sát quá trình kết nối HTTP |
| `curl -I https://<host>` | Xem header phản hồi HTTPS |

## 4. Nền tảng container

Container là cách cô lập một hoặc nhiều tiến trình cùng filesystem, mạng và tài nguyên mà chúng được phép sử dụng. Container dùng chung kernel của hệ điều hành host. Image là gói bất biến theo phiên bản dùng làm đầu vào để tạo container; container là một thể hiện đang chạy hoặc đã dừng được tạo từ image.

### 4.1. Image, registry và runtime

Container image thường gồm nhiều lớp filesystem và metadata mô tả cách khởi chạy ứng dụng. Image được lưu trữ và phân phối qua registry. Tag như `app:1.2` giúp con người chọn phiên bản, còn digest xác định nội dung image cụ thể. Trong môi trường triển khai cần khả năng tái lập, digest giúp xác định chính xác image đã được sử dụng.

Container runtime chịu trách nhiệm tạo và quản lý môi trường chạy container. Các chuẩn OCI định nghĩa định dạng image và giao diện runtime phổ biến, giúp các công cụ tương thích với nhau. Nền tảng điều phối giao tiếp với runtime qua lớp giao diện phù hợp để yêu cầu tạo, khởi động và dừng container.

### 4.2. Cô lập và giới hạn tài nguyên

Linux namespaces cung cấp các góc nhìn cô lập đối với những tài nguyên như PID, network, mount và hostname. Cgroups tổ chức tiến trình thành nhóm để theo dõi và giới hạn tài nguyên như CPU và bộ nhớ. Hai cơ chế này là nền tảng quan trọng của container trên Linux.

Cô lập không có nghĩa là container có một kernel riêng. Kernel vẫn thuộc host, nên cấu hình quyền, năng lực kernel và giới hạn tài nguyên trên node đều có thể ảnh hưởng đến container. Người học nên hiểu container chia sẻ kernel với host và cần được cấu hình quyền phù hợp.

### 4.3. Cấu hình, cổng và dữ liệu

Ứng dụng trong container thường nhận cấu hình qua biến môi trường hoặc tệp được mount. Cấu hình nên được tách khỏi image để cùng một image có thể chạy ở nhiều môi trường với giá trị khác nhau.

Container có filesystem ghi tạm gắn với vòng đời của nó. Nếu cần giữ dữ liệu qua việc thay container, ứng dụng phải ghi vào volume hoặc dịch vụ lưu trữ bền vững. Khi mount một thư mục vào container, cần kiểm tra đường dẫn, quyền UID/GID và chế độ đọc/ghi.

Container có thể lắng nghe trên một cổng bên trong network namespace. Để client bên ngoài truy cập được, cần có cấu hình mạng hoặc port mapping thích hợp. Việc tiến trình lắng nghe trên `127.0.0.1` bên trong container có thể khiến nó không nhận được kết nối đến từ giao diện mạng khác; cần hiểu địa chỉ bind của ứng dụng.

### 4.4. Vòng đời và log của container

Một container thường trải qua các trạng thái tạo, khởi động, đang chạy, dừng hoặc kết thúc. Nếu tiến trình chính kết thúc, container cũng kết thúc. Chính sách restart có thể yêu cầu runtime hoặc nền tảng điều phối khởi động lại container tùy điều kiện.

Ứng dụng nên ghi log ra standard output và standard error để runtime thu thập. Log cần có đủ ngữ cảnh để xác định thời điểm, thành phần và nguyên nhân lỗi. Khi dừng, ứng dụng nên xử lý tín hiệu, đóng kết nối và hoàn tất thao tác đang thực hiện trong khoảng thời gian cho phép.

Với Docker hoặc Podman, các lệnh minh họa sau giúp quan sát vòng đời container:

```bash
docker image ls
docker run --name web-lab -d -p 8080:80 nginx
docker ps
docker logs web-lab
docker inspect web-lab
docker stop web-lab
docker rm web-lab
```

Ví dụ trên chạy một web server thử nghiệm và ánh xạ cổng `8080` của host vào cổng `80` của container. Có thể thay `docker` bằng lệnh tương ứng của Podman nếu môi trường sử dụng Podman. Cần có runtime và quyền phù hợp để chạy các lệnh này.

## 5. Nền tảng hệ thống phân tán

Hệ thống phân tán gồm nhiều máy tính hoặc tiến trình độc lập phối hợp qua mạng để cung cấp một dịch vụ. Một cluster điều phối container là một hệ thống phân tán: node có thể khởi động lại, kết nối có thể chậm hoặc mất, và các thành phần có thể quan sát trạng thái ở những thời điểm khác nhau.

### 5.1. Node, cluster và mặt điều khiển

Node là một máy tham gia cluster và cung cấp tài nguyên để chạy workload. Cluster tập hợp các node cùng các thành phần quản lý. Trong kiến trúc Kubernetes, control plane lưu giữ và điều phối trạng thái cluster; worker node cung cấp môi trường chạy workload. Các thành phần trên node phối hợp với control plane để đưa workload vào trạng thái được yêu cầu.

Người học nên phân biệt tài nguyên khai báo (ví dụ một workload yêu cầu ba bản sao) với các tiến trình thực tế đang chạy trên node. Tài nguyên khai báo mô tả mục tiêu; trạng thái thực tế có thể thay đổi trong quá trình hệ thống thực hiện mục tiêu đó.

### 5.2. Trạng thái mong muốn và reconciliation

Một hệ thống khai báo cho người vận hành mô tả trạng thái cần đạt, chẳng hạn số bản sao, image, cổng và cấu hình. Controller quan sát trạng thái hiện tại, so sánh với trạng thái mong muốn rồi thực hiện hành động để giảm chênh lệch. Chu trình quan sát và điều chỉnh này được gọi là reconciliation.

Ví dụ, nếu một workload yêu cầu ba bản sao nhưng chỉ còn hai bản sao hoạt động, controller có thể tạo bản sao thay thế. Nếu cấu hình yêu cầu image mới, hệ thống có thể triển khai các bản sao mới theo chiến lược rollout. Quá trình này có thể mất thời gian; trong lúc đó trạng thái hiện tại chưa trùng hoàn toàn với trạng thái mong muốn.

Vì reconciliation có thể lặp lại, thao tác điều khiển nên có tính idempotent: thực hiện lại cùng một yêu cầu không gây ra tác dụng phụ ngoài ý muốn. Người học cần hiểu sự khác biệt giữa gửi một lệnh tạo tài nguyên một lần và liên tục duy trì một trạng thái được khai báo.

### 5.3. Lỗi từng phần, timeout và retry

Trong hệ thống phân tán, một thành phần có thể lỗi trong khi các thành phần khác vẫn hoạt động. Client có thể không biết server đã xử lý request hay chưa nếu kết nối bị ngắt trước khi nhận response. Đây là lỗi từng phần (partial failure).

Timeout giới hạn thời gian chờ một thao tác. Retry thử lại thao tác thất bại, nhưng retry liên tục và quá nhanh có thể làm dịch vụ đang quá tải trở nên tệ hơn. Backoff tăng dần khoảng chờ giữa các lần thử; jitter thêm độ ngẫu nhiên để nhiều client không đồng loạt thử lại. Với thao tác có thể tạo dữ liệu hoặc tính phí, cần xem xét idempotency key hoặc cơ chế chống thực hiện trùng.

### 5.4. Replication, availability và consistency

Replication duy trì nhiều bản sao của dữ liệu hoặc workload để tăng khả năng phục vụ và khả năng chịu lỗi. Availability nói đến khả năng hệ thống tiếp tục đáp ứng yêu cầu; consistency nói đến mức độ các bản sao quan sát cùng một trạng thái dữ liệu.

Một dịch vụ có nhiều replica ứng dụng có thể tiếp tục nhận request khi một replica gặp lỗi, nếu còn replica khỏe và cơ chế phân phối lưu lượng hoạt động. Tuy nhiên, tăng số replica không tự động giải quyết mọi vấn đề: dữ liệu dùng chung, session, khóa đồng bộ và giới hạn của dịch vụ phụ thuộc vẫn cần được thiết kế phù hợp.

Với dữ liệu được sao chép, cập nhật có thể cần thời gian để lan truyền. Eventual consistency mô tả trường hợp các bản sao có thể tạm thời khác nhau nhưng sẽ hội tụ nếu không có cập nhật mới và quá trình đồng bộ hoàn tất. Người học nên nhận biết rằng kết quả đọc ngay sau khi ghi có thể phụ thuộc vào mô hình nhất quán của hệ thống.

### 5.5. Health check và quan sát hệ thống

Hệ thống cần tín hiệu để biết tiến trình có đang chạy, đã sẵn sàng nhận lưu lượng hay đang gặp lỗi. Một health check chỉ kiểm tra tiến trình còn tồn tại có thể bỏ sót trường hợp ứng dụng không thể phục vụ request. Trong Kubernetes, ba loại probe thường gặp có vai trò khác nhau:

- **Startup probe** cho ứng dụng thời gian khởi động dài; hệ thống chờ probe này thành công trước khi áp dụng các probe khác.
- **Readiness probe** cho biết workload có sẵn sàng nhận lưu lượng hay không.
- **Liveness probe** cho biết tiến trình có cần được khởi động lại do không còn hoạt động đúng cách hay không.

Quan sát hệ thống (observability) thường kết hợp log, metrics và traces. Log ghi sự kiện; metrics thể hiện số liệu theo thời gian như CPU, bộ nhớ, số request và tỷ lệ lỗi; traces theo dõi một request qua nhiều thành phần. Ba nguồn dữ liệu này hỗ trợ trả lời các câu hỏi khác nhau khi chẩn đoán sự cố.

## 6. YAML và cấu hình khai báo

Kubernetes thường dùng YAML để mô tả tài nguyên. Người học nên đọc được cấu trúc key-value, danh sách, chuỗi, số, boolean và cách thụt lề. YAML phụ thuộc vào khoảng trắng; các cấp lồng nhau phải được thụt lề nhất quán.

Ví dụ rút gọn về một cấu hình khai báo:

```yaml
replicas: 3
template:
  image: example/web:1.0
  ports:
    - containerPort: 8080
```

Ví dụ chỉ minh họa cấu trúc YAML và ý nghĩa của một số trường. Tài nguyên Kubernetes thực tế có thêm `apiVersion`, `kind`, `metadata` và `spec`, với schema cụ thể cho từng loại tài nguyên. Khi chỉnh sửa YAML, cần kiểm tra cả cú pháp lẫn ý nghĩa của trường theo loại tài nguyên.

Ngoài YAML, người học nên quen với terminal, biến môi trường, mã thoát của lệnh, pipe và chuyển hướng đầu vào/đầu ra. Git cũng hữu ích để theo dõi thay đổi cấu hình và khôi phục phiên bản trước đó.

## 7. Các kiến thức nền kết nối với Kubernetes

Bảng sau liên hệ các khái niệm đã học với thành phần và hành vi thường gặp trong một cluster Kubernetes:

| Kiến thức nền | Xuất hiện trong cluster | Câu hỏi vận hành có thể trả lời |
| --- | --- | --- |
| Linux process và signal | Container process, kubelet và runtime | Tiến trình có chạy không? Nó có nhận tín hiệu dừng không? |
| Linux user, group và permission | `securityContext`, quyền truy cập tệp và volume | Vì sao ứng dụng không đọc hoặc ghi được tệp? |
| CPU, memory và cgroups | Resource requests/limits và giới hạn container | Vì sao workload bị thiếu tài nguyên hoặc bị giới hạn? |
| Filesystem và mount | Volume, PersistentVolume và mount trong container | Dữ liệu có tồn tại sau khi thay container không? |
| IP, route, port và TCP/UDP | Pod network, Service và NetworkPolicy | Vì sao hai workload không kết nối được? |
| DNS và discovery | DNS cho Service và tên dịch vụ trong cluster | Vì sao tên Service không phân giải hoặc trỏ sai? |
| Image và container runtime | Container image, pull image và vòng đời container | Vì sao image không tải được hoặc container không khởi động? |
| Reconciliation và trạng thái mong muốn | Deployment, StatefulSet và các controller | Vì sao số replica thực tế khác số replica khai báo? |
| Replication và lỗi từng phần | Replica, rollout và tự phục hồi | Hệ thống phản ứng thế nào khi một Pod hoặc node lỗi? |
| Health check và observability | Probes, logs, metrics và traces | Workload đang chạy, sẵn sàng hay cần khởi động lại? |
| Quyền và danh tính | RBAC, ServiceAccount và security context | Ai được phép xem hoặc thay đổi tài nguyên nào? |

Scheduler chọn node dựa trên tài nguyên được yêu cầu và các ràng buộc lập lịch. Kubelet trên node phối hợp với container runtime để chạy workload. CNI cung cấp kết nối mạng cho Pod; Service và DNS hỗ trợ discovery; CSI tích hợp các hệ thống lưu trữ. Controller theo dõi tài nguyên và điều chỉnh trạng thái. Nắm được nền tảng Linux, mạng, container và hệ thống phân tán giúp người học hiểu vai trò của các thành phần này khi thực hành.

## 8. Bài thực hành chuẩn bị

Có thể thực hiện các hoạt động ngắn sau trên một máy Linux hoặc môi trường lab tương đương. Mục tiêu là quan sát hành vi và giải thích kết quả, không cần triển khai một cluster hoàn chỉnh.

### Bài 1: Quan sát node Linux

1. Dùng `ps -ef` để tìm một tiến trình quen thuộc.
2. Dùng `top` hoặc `htop` để xem mức sử dụng CPU và bộ nhớ.
3. Dùng `df -h` để xem filesystem và `free -h` để xem bộ nhớ.
4. Dùng `ss -lntup` để tìm một cổng đang lắng nghe.
5. Chọn một dịch vụ có sẵn và đọc trạng thái hoặc log của nó bằng công cụ phù hợp với bản phân phối.

Sau khi quan sát, hãy giải thích tiến trình nào đang sở hữu socket, dịch vụ ghi log ở đâu và điều gì có thể xảy ra nếu tiến trình kết thúc.

### Bài 2: Kiểm tra đường đi của một request

1. Dùng `ip addr` và `ip route` để xem địa chỉ cùng tuyến mặc định của máy.
2. Dùng `getent hosts <name>` hoặc `dig <name>` để kiểm tra DNS.
3. Dùng `curl -v https://<host>` với một máy chủ thử nghiệm phù hợp để quan sát kết nối và phản hồi HTTP.
4. Nếu có lỗi, xác định lỗi xuất hiện ở bước phân giải tên, kết nối TCP, bắt tay TLS hay phản hồi HTTP.

Không đưa thông tin xác thực hoặc dữ liệu riêng tư vào URL hay lệnh thử nghiệm.

### Bài 3: Theo dõi vòng đời container

Nếu máy có Docker hoặc Podman, chạy web server thử nghiệm theo ví dụ ở phần 4. Sau đó kiểm tra danh sách container, log, thông tin cấu hình và khả năng truy cập qua cổng host. Dừng và xóa container sau khi hoàn thành.

Hãy trả lời: image nào đã được sử dụng; tiến trình chính là gì; cổng nào được ánh xạ; log được lấy từ đâu; dữ liệu nào sẽ mất khi container bị xóa; điều gì cần thay đổi nếu muốn giữ dữ liệu qua lần chạy tiếp theo?

### Bài 4: Suy luận về một cluster

Giả sử một Deployment yêu cầu ba replica nhưng một node bị mất kết nối. Hãy mô tả những điều cần kiểm tra:

- Trạng thái node và các Pod đang được lập lịch trên node đó.
- Số replica đang sẵn sàng so với số replica mong muốn.
- Khả năng scheduler đặt workload thay thế lên node khác còn đủ tài nguyên.
- Khả năng kết nối mạng, discovery và volume của workload thay thế.
- Log, event và metrics cần xem để tìm nguyên nhân.

Hoạt động này giúp kết nối các khái niệm nền với cách controller, scheduler và các thành phần trên node phối hợp để khôi phục dịch vụ.

## 9. Mức độ sẵn sàng trước khi học module

Người học đã có nền tảng phù hợp khi có thể:

- Dùng terminal để duyệt thư mục, đọc tệp, tìm tiến trình và kiểm tra tài nguyên cơ bản.
- Giải thích PID, signal, UID/GID, quyền tệp và ý nghĩa của mount.
- Phân biệt IP, subnet, gateway, port, socket, DNS và định tuyến.
- Mô tả khác biệt giữa TCP và UDP, cũng như một request HTTP/HTTPS đi qua mạng như thế nào.
- Phân biệt image với container, hiểu vai trò của registry và runtime.
- Giải thích vì sao container cần cấu hình, volume, giới hạn tài nguyên và xử lý tín hiệu dừng.
- Hiểu rằng một cluster có thể gặp lỗi từng phần, độ trễ và trạng thái tạm thời chưa đồng nhất.
- Đọc được YAML cơ bản và hiểu ý nghĩa của trạng thái mong muốn.

Nếu còn thiếu một vài nội dung, người học có thể bổ sung song song trong quá trình thực hành. Ưu tiên nắm vững tiến trình Linux, IP/DNS/cổng, vòng đời container và ý tưởng trạng thái mong muốn; đây là các điểm xuất hiện thường xuyên khi triển khai, quan sát và xử lý sự cố workload.

## 10. Kết nối với các nội dung tiếp theo

Khi đã hiểu cách Linux quản lý tiến trình và tài nguyên, người học có thể lý giải vì sao workload cần requests, limits và quyền truy cập phù hợp. Khi nắm được IP, port, DNS và định tuyến, người học có thể theo dõi đường đi của lưu lượng giữa các Pod và Service. Khi hiểu image, runtime, filesystem và tín hiệu dừng, người học có thể đọc cấu hình workload và chẩn đoán lỗi khởi động. Cuối cùng, kiến thức về trạng thái mong muốn, reconciliation, replication và lỗi từng phần tạo nền tảng để học scheduling, rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố trên cluster.
