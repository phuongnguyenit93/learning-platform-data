# Cấu hình thời gian chờ, TCP keepalive và giới hạn kết nối trong Redis

Redis phục vụ nhiều client qua kết nối TCP tồn tại lâu dài. Một kết nối có thể đang xử lý lệnh, đang rảnh trong connection pool, chờ dữ liệu Pub/Sub hoặc bị gián đoạn do mạng. Vì vậy, quản lý kết nối cần trả lời ba câu hỏi khác nhau: Redis có nên đóng client lâu không gửi lệnh không, mạng có phát hiện được đầu bên kia đã biến mất không, và máy chủ có đủ tài nguyên để chấp nhận thêm kết nối không?

Bài này tập trung vào các tham số **timeout**, **tcp-keepalive** và **maxclients** ở phía Redis, cùng cách kiểm tra và vận hành chúng. Ngữ cảnh thực hành là một ứng dụng Java dùng Redis để cache hoặc lưu dữ liệu khóa–giá trị, nhưng nguyên tắc cũng áp dụng cho ứng dụng sử dụng String, Hash, Set, Sorted Set và Streams.

## 1. Phân biệt ba tham số

| Tham số trong Redis | Đơn vị | Tác dụng chính | Giá trị mặc định thường gặp trong Redis tự triển khai |
| --- | --- | --- | --- |
| **timeout** | Giây | Đóng kết nối client thông thường khi không có hoạt động ở tầng giao thức Redis quá lâu | **0** (không tự ngắt chỉ vì idle) |
| **tcp-keepalive** | Giây | Yêu cầu hệ điều hành dùng TCP keepalive để thăm dò kết nối nhàn rỗi và hỗ trợ giữ trạng thái qua thiết bị mạng | **300** |
| **maxclients** | Số kết nối | Giới hạn số client được Redis chấp nhận đồng thời | **10000** |

Các giá trị trong cột cuối là cấu hình phổ biến của Redis Open Source, không phải cam kết cho mọi phiên bản, bản phân phối hoặc dịch vụ managed Redis. Luôn kiểm tra máy chủ thực tế bằng **CONFIG GET**.

Ba tham số nằm ở ba lớp xử lý:

- **timeout**: Redis đánh giá thời gian kể từ tương tác có ý nghĩa với client. Đặt bằng 0 để tắt việc đóng kết nối do nhàn rỗi theo chính sách này.
- **tcp-keepalive**: Hệ điều hành trao đổi gói kiểm tra ở tầng TCP. Đây không phải lệnh **PING** của Redis, không làm mới TTL của khóa và không thay cho thời gian chờ lệnh của ứng dụng.
- **maxclients**: Redis quyết định có nhận thêm client hay không. Nó không quyết định một lệnh Redis được thực thi nhanh hay chậm.

Ví dụ, **timeout 600**, **tcp-keepalive 120**, **maxclients 2000** có nghĩa là: Redis có thể đóng một kết nối thông thường sau khoảng hơn 600 giây không có hoạt động; hệ điều hành có thể thăm dò socket bằng TCP keepalive theo chính sách tương ứng; và Redis giới hạn tối đa khoảng 2.000 kết nối client đồng thời, với điều kiện giới hạn tài nguyên của hệ điều hành cho phép.

~~~mermaid
flowchart TD
    A["Ứng dụng Java / connection pool"] --> B["TCP qua mạng, NAT hoặc proxy"]
    B --> C["Redis nhận kết nối"]
    C --> D{"Đã đạt maxclients?"}
    D -->|Có| E["Từ chối client mới"]
    D -->|Chưa| F["Client được phục vụ"]
    F --> G["Redis theo dõi idle: timeout"]
    F --> H["Hệ điều hành theo dõi TCP: tcp-keepalive"]
    G --> I["Có thể đóng client nhàn rỗi"]
    H --> J["Thăm dò peer và hỗ trợ giữ kết nối mạng"]
~~~

**Lưu ý:** hai nhánh **timeout** và **tcp-keepalive** hoạt động độc lập. Gói TCP keepalive không được tính như một lệnh Redis để đặt lại bộ đếm idle của Redis.

## 2. Cấu hình timeout: xử lý kết nối nhàn rỗi

### 2.1. Ý nghĩa và cách chọn

Trong tệp cấu hình Redis:

~~~conf
# 0: không đóng client chỉ vì không gửi lệnh trong một khoảng thời gian.
timeout 0

# Ví dụ khác: đặt giới hạn nhàn rỗi 10 phút.
# timeout 600
~~~

Nếu cấu hình **timeout 600**, Redis có thể đóng các kết nối client thông thường đã rảnh hơn 600 giây. Việc kiểm tra xảy ra trong vòng xử lý định kỳ nên không cần mong chờ đóng đúng đến từng mili giây.

Redis xử lý một số loại client đặc biệt theo quy tắc riêng, chẳng hạn kết nối replication, Pub/Sub hoặc client đang bị block bởi lệnh chờ. Vì vậy không nên giả định mọi loại kết nối đều bị cắt chính xác theo cùng một ngưỡng **timeout**. Đối với từng phiên bản Redis và kiểu kết nối, hãy kiểm chứng trong môi trường thử nghiệm.

**Khi nào nên dùng timeout 0?** Khi ứng dụng sử dụng các kết nối lâu dài hoặc một connection pool quản lý việc tái sử dụng, tái kết nối và loại bỏ socket hỏng. Đây thường là lựa chọn ít gây bất ngờ nếu ứng dụng có những khoảng rảnh dài.

**Khi nào nên dùng timeout dương?** Khi hệ thống có nhiều client thông thường được tạo ra rồi bỏ quên, hoặc chính sách vận hành yêu cầu thu hồi kết nối rảnh. Chọn mức đủ lớn so với chu kỳ sử dụng thực tế và bảo đảm ứng dụng xử lý được việc Redis chủ động đóng kết nối.

### 2.2. Tương tác với pool kết nối

Giả sử 20 ứng dụng Java giữ mỗi ứng dụng 8 kết nối tới một Redis node. Khi ít truy cập, các socket trong pool có thể nhàn rỗi nhiều phút. Nếu **timeout 60** mà pool không kiểm tra hoặc tái tạo kết nối, lần mượn kết nối tiếp theo có thể gặp lỗi socket đã đóng.

Các biện pháp phù hợp gồm:

1. Tránh tạo Redis client hoặc kết nối mới cho từng HTTP request. Sử dụng vòng đời kết nối do thư viện quản lý.
2. Nếu cấu hình **timeout** dương, kiểm tra cơ chế xác thực kết nối trước khi mượn, tự reconnect, loại bỏ kết nối lỗi và thời gian lưu idle của pool.
3. Không gán thời gian chờ Redis server theo đúng thời gian timeout của truy vấn. Đây là hai vấn đề khác nhau.
4. Với Pub/Sub, Streams consumer hoặc thao tác blocking, kiểm tra riêng hành vi kết nối vì có thể có những quãng không phát sinh lệnh từ phía client.

Trong **CLIENT LIST**, thuộc tính **idle** cho biết số giây client không có tương tác gần đây theo cách Redis ghi nhận; dùng kết hợp với **age** (thời gian tồn tại kết nối) và **flags** để phân tích client nào đang tồn tại lâu nhưng ít hoạt động.

## 3. Cấu hình tcp-keepalive: kiểm tra kết nối ở tầng TCP

### 3.1. Cơ chế

~~~conf
# Bật TCP keepalive với khoảng thời gian 120 giây.
tcp-keepalive 120

# Tắt thiết lập TCP keepalive từ Redis.
# tcp-keepalive 0
~~~

Khi bật, Redis sử dụng cơ chế TCP keepalive của hệ điều hành cho socket phù hợp. Khi không có dữ liệu truyền trong một khoảng thời gian, TCP có thể gửi gói thăm dò và chờ phản hồi. Cơ chế này giúp:

- Phát hiện kết nối tới client đã mất mà ứng dụng chưa kịp nhận ra.
- Hạn chế tình huống bộ định tuyến, NAT, firewall hoặc load balancer xóa trạng thái của kết nối TCP chỉ vì im lặng quá lâu.
- Dọn dẹp tài nguyên của kết nối hỏng sau khi cơ chế thăm dò của TCP xác nhận peer không còn đáp ứng.

**Không được hiểu tcp-keepalive 120 là Redis chắc chắn cắt socket chết sau đúng 120 giây.** Thời điểm bắt đầu gửi probe, khoảng cách giữa các lần gửi, số lần thử lại và thời gian phát hiện lỗi phụ thuộc hệ điều hành cùng cách Redis thiết lập socket. Thời gian phát hiện lỗi thường lớn hơn thời gian cấu hình.

TCP keepalive cũng **không đảm bảo** kết nối sẽ sống qua mọi proxy: một số thiết bị tính thời gian idle khác nhau, đóng phiên theo giới hạn riêng hoặc không coi probe là lưu lượng hợp lệ. Phải kiểm tra đường truyền thực tế.

### 3.2. Tương tác với timeout

Giả sử một client còn kết nối mạng nhưng không gửi lệnh Redis trong 10 phút:

| Cấu hình | Hành vi có thể quan sát |
| --- | --- |
| **timeout 0**, **tcp-keepalive 120** | Redis không đóng chỉ vì idle; TCP có thể gửi các gói thăm dò trong lúc kết nối rảnh. |
| **timeout 180**, **tcp-keepalive 60** | TCP thăm dò khi idle, nhưng Redis vẫn có thể đóng client thông thường sau khoảng hơn 180 giây không tương tác Redis. |
| **timeout 600**, **tcp-keepalive 0** | Redis áp dụng chính sách idle 600 giây; Redis không chủ động bật TCP keepalive cho socket theo tham số này. |

Nếu proxy ngắt kết nối sau 120 giây không có gói TCP, đặt **tcp-keepalive 300** có thể quá muộn. Cần xem chính sách của proxy trước khi chọn giá trị và thử nghiệm cùng thiết bị mạng. Nếu cần bảo đảm một phiên ứng dụng luôn hoạt động, có thể bổ sung heartbeat cấp ứng dụng như **PING** theo nhu cầu; heartbeat này tạo ra lệnh Redis thực sự, khác với TCP keepalive.

### 3.3. Hệ điều hành có vai trò gì?

Để đánh giá hành vi trên Linux, có thể tham khảo:

~~~bash
# Giá trị keepalive mặc định của hệ điều hành.
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes

# Quan sát socket; quyền và thông tin hiển thị tùy môi trường.
ss -tan
~~~

Một số phiên bản Redis thiết lập tham số keepalive riêng trên từng socket, nên giá trị hệ thống ở trên **không nhất thiết là ngưỡng đang áp dụng cho socket Redis**. Không thay đổi sysctl toàn máy chỉ để sửa một cấu hình Redis khi chưa xác định nguyên nhân.

## 4. Cấu hình maxclients: giới hạn số kết nối đồng thời

### 4.1. maxclients kiểm soát điều gì?

~~~conf
# Ví dụ giới hạn tối đa 2.000 kết nối client đồng thời.
maxclients 2000
~~~

Khi đạt giới hạn, Redis không tiếp nhận thêm client mới; phía client có thể nhận thông báo **ERR max number of clients reached** hoặc thấy kết nối bị đóng, tùy cách thư viện báo lỗi. Thống kê **rejected_connections** giúp nhận diện hiện tượng từ chối do vượt giới hạn client.

**maxclients không phải số request mỗi giây**, cũng không phải số lệnh Redis đang chạy đồng thời. Một kết nối đang sống có thể thực hiện rất nhiều lệnh theo thời gian; một kết nối rảnh vẫn chiếm suất client. Tăng số kết nối không đồng nghĩa tăng throughput.

Giới hạn thực tế còn phụ thuộc số **file descriptor** của tiến trình Redis. Redis cần descriptor cho client và cho các hoạt động nội bộ, nên không thể sử dụng toàn bộ giới hạn mở tệp chỉ cho client. Nếu hệ điều hành không cho đủ descriptor, Redis có thể hạ giới hạn khả dụng khi khởi động hoặc từ chối tăng tham số. Hãy đọc log lúc khởi động để biết giới hạn thực tế.

### 4.2. Tính toán dung lượng theo ứng dụng

Ước tính số kết nối tới **từng Redis node**:

**Số kết nối dự kiến = tổng (số replica ứng dụng × số kết nối tới node của mỗi replica) + kết nối dành cho công cụ/giám sát + phần dự phòng.**

Ví dụ một hệ thống có:

- 24 pod ứng dụng Java, mỗi pod tối đa 12 kết nối tới cùng một Redis node: **24 × 12 = 288**.
- 20 kết nối từ công cụ giám sát, tác vụ vận hành và ứng dụng khác: **20**.
- Tạm dự phòng thêm 50% cho giai đoạn triển khai đồng thời, tái kết nối hoặc tăng tải: **(288 + 20) × 1,5 = 462**.

Từ phép tính này có thể cân nhắc một ngưỡng lớn hơn 462; **maxclients 1000** hoặc **2000** đều có thể đủ cho mô hình ví dụ nếu tài nguyên cho phép. Ngưỡng chính xác phải dựa trên quan sát tải và kế hoạch tăng trưởng. Trong Redis Cluster, cần tính riêng theo từng node hoặc shard vì mỗi node nhận các kết nối của riêng mình.

Không nên tăng **maxclients** vô hạn: socket, cấu trúc dữ liệu mỗi client, bộ đệm đầu vào/đầu ra, TLS và hoạt động quản lý kết nối đều tiêu tốn RAM, CPU hoặc tài nguyên hệ thống. Đặc biệt, client Pub/Sub hoặc client đọc chậm có thể tích lũy output buffer; giới hạn cho bộ đệm đầu ra được quản lý bằng chính sách khác như **client-output-buffer-limit**.

### 4.3. Giới hạn file descriptor của tiến trình

Trên Linux, kiểm tra giới hạn thực tế của tiến trình Redis. Nếu Redis chạy bằng systemd, có thể kiểm tra thuộc tính **LimitNOFILE** của service tương ứng:

~~~bash
# Tên service có thể là redis-server, redis hoặc tên riêng của môi trường.
systemctl show redis-server -p LimitNOFILE
~~~

Trong môi trường do bạn quản trị, một ví dụ cấu hình override systemd là:

~~~ini
[Service]
LimitNOFILE=65536
~~~

Cần đặt nội dung này trong override của đúng service (ví dụ mở bằng **sudo systemctl edit redis-server**), sau đó áp dụng thay đổi và khởi động lại tiến trình theo quy trình vận hành. **LimitNOFILE** của systemd áp dụng cho tiến trình service; chạy **ulimit -n** ở terminal đăng nhập không đủ để suy ra giới hạn đang dùng của Redis.

Giới hạn OS, chính sách container/orchestrator và khả năng tài nguyên thực tế phải tương thích trước khi nâng **maxclients**. Với managed Redis, việc chỉnh file descriptor hoặc tham số client có thể thuộc quyền của nhà cung cấp.

## 5. Mẫu cấu hình và cách áp dụng an toàn

Giả sử hệ thống có nhiều dịch vụ Java dùng kết nối lâu dài, ứng dụng tự xử lý reconnect và cần giữ phiên qua các thiết bị mạng. Một cấu hình **tham khảo** trong **redis.conf**:

~~~conf
########################################
# Connection management - ví dụ, không phải giá trị bắt buộc
########################################

# Ứng dụng tự quản lý pool và tái kết nối.
timeout 0

# Thăm dò kết nối ở tầng TCP; phải kiểm tra chính sách proxy/NAT.
tcp-keepalive 120

# Dựa trên sức chứa server và tổng pool dự kiến.
maxclients 2000
~~~

Nếu muốn chủ động thu hồi client thông thường bỏ không quá 10 phút, thay dòng **timeout 0** bằng **timeout 600**, đồng thời kiểm tra lại connection pool.

Có hai đường áp dụng cấu hình:

**Cấu hình bền vững:** chỉnh file cấu hình hoặc tham số triển khai chính thức đang được Redis tải khi khởi động, sau đó áp dụng theo quy trình của dịch vụ. Với container hoặc managed Redis, nguồn cấu hình có thể là manifest, command line hoặc bảng điều khiển; cần sửa tại nơi thực sự quản lý cấu hình.

**Thay đổi khi đang chạy:** dùng **CONFIG SET** (khi tài khoản ACL có quyền và phiên bản Redis hỗ trợ tham số đó). Ví dụ trong môi trường thử nghiệm:

~~~bash
redis-cli CONFIG SET timeout 600
redis-cli CONFIG SET tcp-keepalive 120
redis-cli CONFIG SET maxclients 2000
~~~

**CONFIG SET** thay đổi giá trị đang hoạt động nhưng có thể không tồn tại sau restart. **CONFIG REWRITE** có thể ghi lại cấu hình vào file khi Redis được khởi chạy với file cấu hình có thể ghi và tính năng được phép sử dụng; trong dịch vụ do nền tảng quản lý, không nên dựa vào lệnh này thay cho nguồn cấu hình chính thức. Đừng thay đổi giới hạn kết nối trực tiếp trên production nếu chưa kiểm tra dung lượng descriptor và ảnh hưởng tới ứng dụng.

## 6. Kiểm tra cấu hình và số liệu thực tế

Chạy các lệnh sau bằng tài khoản có quyền vận hành phù hợp trên môi trường cần kiểm tra:

~~~bash
redis-cli CONFIG GET timeout
redis-cli CONFIG GET tcp-keepalive
redis-cli CONFIG GET maxclients

redis-cli INFO clients
redis-cli INFO stats
redis-cli CLIENT LIST
~~~

Nếu Redis có xác thực hoặc TLS, cần cấu hình **redis-cli** dùng cơ chế kết nối phù hợp; tránh nhập mật khẩu vào command line dễ bị lưu trong lịch sử shell.

| Chỉ số / thuộc tính | Xem ở đâu | Cách diễn giải |
| --- | --- | --- |
| **connected_clients** | **INFO clients** | Số client đang kết nối tới Redis tại thời điểm truy vấn. |
| **rejected_connections** | **INFO stats** | Tổng số kết nối bị từ chối từ khi bộ đếm được khởi tạo; phải quan sát mức tăng theo thời gian. |
| **total_connections_received** | **INFO stats** | Tổng số kết nối Redis đã nhận trong khoảng hoạt động của bộ đếm; tăng nhanh bất thường có thể do tạo kết nối liên tục. |
| **age**, **idle**, **flags**, **name**, **addr** | **CLIENT LIST** | Điều tra client nào giữ socket lâu, đang rảnh hoặc thuộc nhóm kết nối đặc biệt. |
| **maxclients** | **CONFIG GET maxclients** | Ngưỡng Redis đang áp dụng; đối chiếu với số client và tài nguyên OS. |

Chẳng hạn **connected_clients = 950**, **maxclients = 1000** và **rejected_connections** tăng liên tục là dấu hiệu cần xem lại giới hạn và cách mở connection. Ngược lại, **connected_clients = 100** nhưng một lệnh đọc bị timeout không chứng minh Redis thiếu suất kết nối; cần xem latency, mạng, bộ đệm và cấu hình timeout của client.

### Quy trình chẩn đoán nhanh

1. Xác định lỗi xảy ra **khi kết nối mới**, **sau quãng idle** hay **khi lệnh đang chạy**. Ba tình huống thường có nguyên nhân khác nhau.
2. Đọc **CONFIG GET** để xác nhận tham số thực tế, không chỉ đọc file cấu hình được cho là đang dùng.
3. Đo **connected_clients** và tốc độ tăng của **rejected_connections** trong lúc lỗi; theo dõi thời điểm deploy, scale pod và failover.
4. Dùng **CLIENT LIST** để xem tuổi thọ, thời gian idle và loại client. Kết hợp log ứng dụng, log Redis và metric của proxy/load balancer.
5. Khi cần điều chỉnh, thử trên staging có đường mạng tương đương; thay đổi một nhóm thông số một lần và theo dõi số lần reconnect, lỗi và độ trễ.

## 7. Phân biệt timeout phía Redis với timeout phía Java

Một client Redis trong Java thường có nhiều bộ đếm thời gian riêng:

| Loại | Được cấu hình ở đâu | Ý nghĩa |
| --- | --- | --- |
| **Redis timeout** | Redis server | Client thông thường quá lâu không tương tác có thể bị đóng kết nối. |
| **Redis tcp-keepalive** | Redis server / socket TCP | Hệ điều hành thăm dò socket ở tầng TCP. |
| **Connect timeout** | Thư viện Java / framework | Thời gian tối đa chờ thiết lập kết nối. |
| **Command/read timeout** | Thư viện Java / framework | Thời gian tối đa ứng dụng chờ kết quả thao tác Redis. |
| **Pool wait timeout** | Connection pool | Thời gian chờ mượn một kết nối khả dụng khi pool đã hết suất. |

Ví dụ trong ứng dụng Spring Boot sử dụng Spring Data Redis và Lettuce, các thuộc tính thường gặp là:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      connect-timeout: 2s
      timeout: 3s
      lettuce:
        pool:
          max-active: 8
          max-idle: 8
          min-idle: 0
~~~

Đây là **ví dụ cấu hình phía ứng dụng**, không đặt các tham số **timeout**, **tcp-keepalive** hoặc **maxclients** của Redis server. Cấu hình pool phụ thuộc việc ứng dụng bật pooling và thư viện pool phù hợp; nhiều trường hợp Lettuce có thể chia sẻ kết nối thread-safe, không cần tạo một pool lớn cho từng thành phần. Tên thuộc tính cũng cần đối chiếu với phiên bản Spring Boot đang sử dụng.

Tổng số connection thực tế thường bị nhân lên theo số replica ứng dụng, số Redis node mà ứng dụng truy cập, số pool độc lập và các dịch vụ phụ trợ. Nếu 40 pod cùng khai báo **max-active: 50** và đều mở đủ pool tới một node, lý thuyết có thể có khoảng **2.000 kết nối** chỉ từ nhóm ứng dụng đó. Nên tối ưu cách dùng kết nối và số lượng pool trước khi đơn giản tăng **maxclients**.

## 8. Những lỗi cấu hình thường gặp

| Hiện tượng | Khả năng cần kiểm tra | Hành động ưu tiên |
| --- | --- | --- |
| Lệnh đầu tiên sau nhiều phút rảnh gặp lỗi “connection reset/closed” | **timeout** Redis dương; proxy/NAT ngắt phiên; pool dùng lại socket hỏng | Kiểm tra Redis timeout, chính sách idle của proxy và khả năng kiểm tra/reconnect của client. |
| Kết nối im lặng bị mất sau một khoảng cố định trên mạng có load balancer | Giới hạn idle của thiết bị trung gian; **tcp-keepalive** quá dài hoặc không có tác dụng qua thiết bị đó | Xem timeout của thiết bị và thử TCP keepalive/heartbeat ở tầng ứng dụng phù hợp. |
| Lỗi “max number of clients reached” khi tăng số pod | Tổng số connection chạm **maxclients**; pool mở quá nhiều kết nối | Đối chiếu **connected_clients**, **rejected_connections**, công thức tính số pool, và giới hạn OS. |
| Tăng **maxclients** thất bại hoặc Redis tự hạ ngưỡng | Không đủ file descriptor cho Redis process | Kiểm tra giới hạn tiến trình/container, log khởi động và yêu cầu tài nguyên nội bộ. |
| Ứng dụng báo command timeout nhưng Redis chưa đầy client | Lệnh chậm, mạng, hàng đợi, độ trễ hệ thống, hoặc timeout client đặt quá thấp | Điều tra latency, lệnh nặng, tải CPU, mạng và thời gian chờ phía thư viện Java. |
| Sau restart các giá trị quay về như cũ | Chỉ áp dụng bằng **CONFIG SET**; sửa nhầm file hoặc cấu hình bị nền tảng ghi đè | Cập nhật nguồn cấu hình thực sự dùng lúc startup và xác minh bằng **CONFIG GET**. |

Hai điểm bổ sung khi phân tích sự cố:

- **tcp-backlog** là số kết nối TCP đang chờ được chấp nhận ở lớp listen backlog, khác với **maxclients** là số client Redis được phép duy trì đồng thời. Một đợt kết nối mới quá dồn dập có thể gặp vấn đề backlog hoặc mạng ngay cả khi **connected_clients** còn thấp.
- **client-output-buffer-limit** điều chỉnh mức bộ đệm đầu ra cho những nhóm client nhất định, không phải giới hạn số kết nối. Client đọc dữ liệu quá chậm có thể bị đóng vì bộ đệm đầu ra, kể cả khi **timeout 0**.

## 9. Bài thực hành có kiểm soát

Thực hiện trong một Redis local hoặc staging tách biệt. Mục tiêu là phân biệt việc Redis đóng client do rảnh, TCP keepalive và ngưỡng kết nối:

**Bước 1 — Lấy số liệu nền.** Dùng **CONFIG GET** cho ba tham số, **INFO clients** và **INFO stats** để ghi nhận trước khi sửa.

**Bước 2 — Quan sát timeout.** Thử **CONFIG SET timeout 30**, mở một kết nối thông thường và để kết nối đó không gửi lệnh hơn 30 giây. Kiểm tra bằng **CLIENT LIST** từ một kết nối quản trị khác và quan sát cách client ban đầu phản ứng. Một số chương trình, bao gồm CLI hoặc thư viện Java, có thể tự kết nối lại nên thao tác **PING** tiếp theo thành công chưa đủ để kết luận socket cũ vẫn còn.

**Bước 3 — Quan sát TCP keepalive.** Trả **timeout** về **0**, thử **tcp-keepalive 15** và theo dõi hoạt động socket ở máy chủ/máy khách bằng công cụ mạng. Không kỳ vọng TCP keepalive tạo thêm lệnh trong Redis hoặc thay đổi TTL của dữ liệu.

**Bước 4 — Kiểm tra giới hạn client.** Chọn một giá trị **maxclients** thấp nhưng vẫn đủ cho kết nối quản trị và những dịch vụ đang dùng môi trường thử nghiệm; tạo nhiều client độc lập có kiểm soát rồi theo dõi **connected_clients** và **rejected_connections**. Nếu cần tăng tham số trở lại, xác nhận giới hạn file descriptor trước.

**Bước 5 — Khôi phục.** Đưa các giá trị về cấu hình ban đầu đã ghi nhận và kiểm tra lại bằng **CONFIG GET**. Nếu thử trên một instance có file cấu hình riêng, bảo đảm không để **CONFIG REWRITE** vô tình lưu các tham số thử nghiệm.

### Câu hỏi tự đánh giá

1. Vì sao **tcp-keepalive 60** không ngăn được Redis đóng client thông thường khi **timeout 300** đã hết?
2. Với 50 pod, mỗi pod tối đa 16 kết nối tới cùng một node, cần tính thêm những nguồn kết nối nào trước khi chọn **maxclients**?
3. **rejected_connections** tăng nhưng **connected_clients** đã hạ sau sự cố: điều này có đủ để khẳng định hiện tại server vẫn bị quá giới hạn không?
4. Nếu Redis có **timeout 0** mà client vẫn bị ngắt sau đúng 5 phút, bạn sẽ kiểm tra những lớp nào trên đường truyền?
5. Thay đổi **maxclients** bằng **CONFIG SET** rồi restart bị mất giá trị: phải xác định lại nguồn cấu hình nào?

Việc lựa chọn ba tham số cần dựa trên **vòng đời kết nối của ứng dụng**, **giới hạn mạng và hệ điều hành** và **số kết nối đo được trên từng Redis node**. Theo dõi các chỉ số thực tế sau khi thay đổi giúp phát hiện sớm trường hợp client reconnect liên tục, cạn suất kết nối hoặc giữ quá nhiều socket không cần thiết.
