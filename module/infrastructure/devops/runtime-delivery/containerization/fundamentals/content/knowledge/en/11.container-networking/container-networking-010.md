# Truy cập từ container đến dịch vụ chạy trên host theo từng môi trường

Trong chương **Mạng container, DNS và công bố dịch vụ**, ứng dụng trong container đôi khi cần gọi một dịch vụ đang chạy trực tiếp trên máy host, chẳng hạn database phát triển, API nội bộ, proxy, dịch vụ giả lập hoặc công cụ quan sát. Địa chỉ **localhost** bên trong container không tự động trỏ tới máy host, vì container thường có network namespace riêng.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách xác định địa chỉ host có thể truy cập từ container trên Docker Engine Linux, Docker Desktop, WSL2 và chế độ host networking; đồng thời phân biệt DNS, routing, địa chỉ bind và firewall.

Sau bài học, người học có thể:

- Giải thích vì sao localhost trong container không phải mặc định là host.
- Truy cập dịch vụ host qua gateway của bridge network trên Docker Engine Linux.
- Dùng host.docker.internal trên Docker Desktop và cấu hình alias tương ứng trên Linux.
- Nhận biết khác biệt khi chạy Docker Engine trong WSL2.
- Giải thích ảnh hưởng của --network host và giới hạn theo nền tảng.
- Kiểm tra địa chỉ lắng nghe, DNS, route, firewall và cổng dịch vụ.
- Chẩn đoán các lỗi connection refused, timeout, DNS failure và lỗi HTTP.

## 1. Vì sao localhost trong container không phải localhost của host?

Trong cấu hình mạng bridge thông thường, container có network namespace riêng. Namespace này có giao diện mạng, địa chỉ IP, bảng định tuyến và loopback riêng.

Vì vậy:

- 127.0.0.1 bên trong container là loopback của chính container.
- localhost bên trong container thường phân giải về loopback của container.
- 127.0.0.1 trên host là loopback của host.
- Địa chỉ gateway của container thường là địa chỉ host ở phía bridge network.

~~~mermaid
flowchart LR
    subgraph HOST["Máy host"]
        HLO["127.0.0.1:8080"]
        HB["Host bridge address"]
        HS["Dịch vụ host"]
        HLO --- HS
        HB --- HS
    end
    subgraph CONT["Container network namespace"]
        CLO["127.0.0.1:8080"]
        CIP["Container IP"]
        APP["Ứng dụng"]
        APP --- CLO
        APP --- CIP
    end
    CIP --> HB
~~~

Sơ đồ minh họa hai loopback độc lập. Để container gọi được dịch vụ host qua bridge, container cần dùng một địa chỉ có thể định tuyến tới host và dịch vụ phải lắng nghe trên địa chỉ đó. Dùng localhost:8080 trong container chỉ gọi lại chính container, trừ trường hợp container chia sẻ network namespace với host.

## 2. Điều kiện chung để truy cập dịch vụ trên host

Trước khi chọn cú pháp theo môi trường, hãy kiểm tra bốn điều kiện:

1. **Địa chỉ đích:** container phải biết tên hoặc IP mà nó có thể định tuyến tới.
2. **Địa chỉ bind:** dịch vụ host phải lắng nghe trên địa chỉ có thể nhận kết nối từ đường mạng đó.
3. **Cổng:** ứng dụng phải lắng nghe đúng port và giao thức, ví dụ TCP 8080.
4. **Firewall/chính sách mạng:** host và các lớp mạng trung gian phải cho phép lưu lượng từ container.

Một dịch vụ chỉ bind vào 127.0.0.1 thường chỉ nhận kết nối qua loopback của host. Trên Linux với bridge networking, gói tin từ container đi tới địa chỉ bridge của host, không đi vào loopback host; vì vậy dịch vụ bind loopback sẽ không nhận kết nối đó.

Có thể kiểm tra trên host bằng:

~~~bash
ss -lntp
~~~

Hoặc lọc một cổng cụ thể:

~~~bash
ss -lntp | grep ':8080'
~~~

Ví dụ các địa chỉ lắng nghe:

| Địa chỉ bind | Ý nghĩa |
|---|---|
| 127.0.0.1:8080 | Chỉ nhận kết nối qua loopback của host |
| 192.168.1.10:8080 | Nhận kết nối qua interface có địa chỉ đó |
| 0.0.0.0:8080 | Lắng nghe trên mọi IPv4 interface |
| [::]:8080 | Lắng nghe trên IPv6 wildcard; hành vi IPv4 mapping tùy hệ thống |

Bind vào 0.0.0.0 có thể khiến dịch vụ tiếp nhận kết nối trên nhiều interface hơn dự kiến. Khi có thể, hãy bind vào interface cần thiết và giới hạn firewall theo subnet hoặc nguồn kết nối của container.

## 3. Docker Engine trên Linux với bridge network

Trên Linux, Docker Engine thường tạo bridge network. Với bridge mặc định, host có địa chỉ ở phía bridge, thường gặp là 172.17.0.1, nhưng không nên hard-code giá trị này vì subnet có thể đã được thay đổi hoặc có nhiều network.

### Cách 1: Dùng gateway của container

Chạy container và xem route mặc định:

~~~bash
docker run --rm alpine:3.20 sh -c 'ip route'
~~~

Nếu image chưa có công cụ ip, có thể dùng một image chẩn đoán có iproute2 hoặc xem cấu hình network bằng Docker CLI:

~~~bash
docker network inspect bridge
~~~

Một kết quả route thường có dạng:

~~~text
default via 172.17.0.1 dev eth0
~~~

Trong ví dụ, 172.17.0.1 là gateway mà container sử dụng. Trên bridge network Docker, địa chỉ này thường thuộc interface bridge phía host. Có thể dùng nó làm địa chỉ đích nếu dịch vụ host đang lắng nghe trên địa chỉ đó.

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -qO- http://172.17.0.1:8080/health'
~~~

Thay IP bằng gateway thực tế của container và thay URL theo dịch vụ. Không xem 172.17.0.1 là hằng số cho mọi máy.

### Cách 2: Dùng tên host.docker.internal trên Linux

Docker Engine trên Linux không phải lúc nào cũng tự tạo tên host.docker.internal như Docker Desktop. Có thể thêm ánh xạ bằng giá trị đặc biệt host-gateway:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/health
~~~

host-gateway yêu cầu Docker ánh xạ tên đó tới địa chỉ host gateway được daemon cấu hình. Mặc định thường là địa chỉ gateway của bridge mặc định. Daemon có thể cấu hình giá trị host gateway khác.

Với user-defined bridge hoặc nhiều network, hãy kiểm tra đường đi và địa chỉ thực tế. Không giả định địa chỉ host-gateway luôn trùng gateway của mọi bridge tùy chỉnh.

### Cấu hình trong Docker Compose

Có thể khai báo ánh xạ host trong Compose:

~~~yaml
services:
  app:
    image: myapp:1.0
    extra_hosts:
      - "host.docker.internal:host-gateway"
    environment:
      HOST_API_URL: "http://host.docker.internal:8080"
~~~

extra_hosts thêm mục ánh xạ vào /etc/hosts của container. Ứng dụng dùng hostname host.docker.internal trong URL và không cần hard-code IP gateway trong cấu hình ứng dụng.

Nếu Docker Engine hoặc Compose phiên bản cũ không hỗ trợ host-gateway, cần nâng cấp hoặc dùng IP gateway được xác định từ network. Không nên tự ghi một IP phỏng đoán vào file cấu hình.

## 4. Docker Desktop trên macOS và Windows

Docker Desktop chạy Linux containers trong một môi trường Linux VM hoặc backend được quản lý bởi Desktop. Network namespace của container không phải network namespace trực tiếp của macOS hoặc Windows.

Docker Desktop cung cấp hostname đặc biệt:

~~~text
host.docker.internal
~~~

Từ container, dùng hostname này để truy cập dịch vụ đang chạy trên máy host:

~~~bash
docker run --rm curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/health
~~~

Thông thường không cần tự tìm IP gateway của VM hoặc thêm --add-host khi dùng Docker Desktop. Alias này được Desktop cung cấp để container có thể tìm host.

### macOS

Trên macOS, khi Docker Desktop quản lý Linux containers, dùng hostname host.docker.internal từ bên trong container:

~~~bash
curl http://host.docker.internal:8080/health
~~~

Lệnh trên phải chạy bên trong container, chẳng hạn qua docker run hoặc docker exec. Chạy curl http://localhost:8080 trực tiếp trên macOS terminal là kiểm tra từ host, không phải từ container.

Nếu không kết nối được:

- Kiểm tra dịch vụ host có đang chạy đúng port không.
- Kiểm tra dịch vụ bind vào địa chỉ mà Docker Desktop có thể truy cập.
- Kiểm tra firewall của macOS và phần mềm bảo mật mạng.
- Kiểm tra ứng dụng có yêu cầu TLS, authentication hoặc một path khác không.

### Windows

Trên Windows với Docker Desktop, container có thể dùng:

~~~powershell
docker run --rm curlimages/curl:8.12.1 http://host.docker.internal:8080/health
~~~

Nếu dịch vụ chạy trên Windows host, kiểm tra listener bằng PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
~~~

Kiểm tra thêm Windows Defender Firewall hoặc chính sách endpoint security. Dịch vụ chỉ bind vào loopback có thể không nhận được kết nối từ backend mạng của Docker Desktop trong một số cấu hình; khi đó cần cấu hình listener trên interface có thể truy cập và giới hạn firewall phù hợp.

Không dùng IP gateway nội bộ của Docker Desktop như một hằng số. Các địa chỉ backend có thể thay đổi theo phiên bản và cấu hình Desktop; hostname host.docker.internal là giao diện ổn định hơn cho ứng dụng.

## 5. Môi trường WSL2

WSL2 có thể xuất hiện trong hai kiểu triển khai khác nhau:

1. Docker Desktop cung cấp Docker Engine, còn người dùng thao tác từ terminal WSL.
2. Docker Engine được cài và chạy trực tiếp bên trong một Linux distribution của WSL.

Hai kiểu này có network path khác nhau, nên cần xác định Docker daemon đang chạy ở đâu trước khi chọn địa chỉ host.

### Dùng Docker Desktop từ WSL2

Khi Docker CLI trong WSL kết nối tới Docker Desktop Engine, container vẫn chạy trong môi trường do Docker Desktop quản lý. Để gọi dịch vụ trên Windows host, thường dùng:

~~~bash
docker run --rm curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/health
~~~

Đây là cùng cách tiếp cận như Docker Desktop trên Windows. Nếu service chạy trong chính WSL distribution thay vì Windows, cần xác định địa chỉ interface mà container có thể truy cập và kiểm tra listener tương ứng.

### Chạy Docker Engine trực tiếp trong WSL2

Khi Docker daemon chạy bên trong WSL distribution, host trước tiên là môi trường Linux WSL đó. Container có thể truy cập dịch vụ WSL qua gateway của bridge network tương tự Docker Engine Linux thông thường.

Nếu muốn truy cập một dịch vụ chạy trên Windows host từ container do Docker Engine trong WSL quản lý, đường đi phụ thuộc chế độ networking của WSL:

- Ở chế độ NAT, Windows host thường có địa chỉ gateway phía WSL; cần xác định địa chỉ hiện tại theo cấu hình WSL thay vì dùng một IP cố định.
- Ở chế độ mirrored networking, khả năng truy cập qua localhost và interface khác có thể khác NAT; cần kiểm tra phiên bản WSL và cấu hình đang dùng.
- Windows Firewall vẫn có thể chặn kết nối tới dịch vụ host.

Không giả định localhost trong container trỏ tới Windows host chỉ vì Windows và WSL có hỗ trợ localhost forwarding. Forwarding từ Windows vào dịch vụ WSL và kết nối khởi tạo từ container tới Windows host là các hướng lưu lượng khác nhau.

Nếu dùng Docker Desktop, ưu tiên alias host.docker.internal. Nếu chạy daemon trực tiếp trong WSL, hãy xác định địa chỉ Windows host mà WSL network mode hiện tại công bố và kiểm tra từ container.

## 6. Chế độ host networking

Docker trên Linux hỗ trợ --network host, cho phép container dùng chung network namespace của host:

~~~bash
docker run --rm --network host myapp:1.0
~~~

Trong chế độ này:

- Container không có network namespace bridge riêng theo cách thông thường.
- localhost trong container là loopback của host.
- Ứng dụng trong container bind port trực tiếp trên network namespace host.
- Các container hoặc tiến trình khác có thể gặp xung đột nếu cùng bind một port.
- Port publishing như -p không có ý nghĩa theo cách dùng với bridge network.

Host networking có thể hữu ích cho một số workload cần network stack của host, nhưng làm giảm mức cô lập mạng. Hãy đánh giá cổng lắng nghe, firewall và quyền truy cập trước khi dùng.

### Host networking trên Docker Desktop

Host networking trên Docker Desktop phụ thuộc phiên bản, cấu hình và tính năng được bật. Hành vi không nên được giả định là giống hoàn toàn Docker Engine Linux. Với nhu cầu thông thường là gọi một dịch vụ trên host, host.docker.internal thường là lựa chọn rõ ràng và ít thay đổi kiến trúc hơn.

## 7. Dịch vụ host phải bind vào địa chỉ phù hợp

Một lỗi thường gặp là ứng dụng host chỉ lắng nghe:

~~~text
127.0.0.1:8080
~~~

Container bridge gửi gói tin đến địa chỉ host gateway, ví dụ 172.17.0.1:8080. Kernel không chuyển gói đó thành kết nối tới loopback host; vì vậy kết nối thường bị từ chối hoặc timeout.

Có thể cấu hình dịch vụ bind vào địa chỉ bridge cụ thể:

~~~text
172.17.0.1:8080
~~~

Hoặc bind vào mọi interface IPv4:

~~~text
0.0.0.0:8080
~~~

Bind vào bridge IP giới hạn phạm vi lắng nghe hơn nếu địa chỉ ổn định và phù hợp với cấu hình mạng. Bind 0.0.0.0 dễ triển khai nhưng có thể mở dịch vụ ra LAN hoặc interface khác. Khi sử dụng, hãy giới hạn firewall để chỉ cho phép subnet hoặc interface cần thiết.

Nếu ứng dụng framework có tùy chọn host/interface, hãy cấu hình rõ. Ví dụ một server phát triển có thể mặc định chỉ bind localhost; cần đổi bind address khi muốn nhận kết nối từ container.

## 8. Firewall và chính sách bảo mật trên host

Ngay cả khi DNS và routing đúng, firewall vẫn có thể chặn kết nối từ container.

Trên Linux, cần xem xét:

- Firewall của host, chẳng hạn nftables, iptables hoặc firewalld.
- Interface bridge và subnet nguồn của container.
- Chính sách INPUT đối với kết nối tới địa chỉ host.
- Quy tắc được Docker tạo và cách chúng tương tác với firewall hiện có.

Không nên tắt toàn bộ firewall để kiểm tra. Hãy xác định nguồn traffic và chỉ cho phép cổng cần thiết từ bridge subnet hoặc interface phù hợp.

Trên Windows, kiểm tra Windows Defender Firewall và chính sách bảo mật endpoint. Trên macOS, kiểm tra firewall hệ thống hoặc phần mềm bảo vệ mạng. Docker Desktop có lớp backend mạng riêng nên đường đi có thể không hiển thị như một interface bridge trực tiếp trên host.

Một dịch vụ host chỉ nên mở cho container nếu có nhu cầu thực tế. Không bind database hoặc admin API ra mọi interface chỉ để làm cho kết nối hoạt động. Dùng authentication, TLS và firewall theo mức độ nhạy cảm của dịch vụ.

## 9. Phân biệt truy cập host với truy cập container khác

Các tên và địa chỉ dùng cho những mục tiêu khác nhau:

| Mục tiêu | Cách truy cập thường dùng |
|---|---|
| Container gọi chính nó | localhost hoặc 127.0.0.1 |
| Container gọi host trên Docker Desktop | host.docker.internal |
| Container gọi host trên Linux Engine | Gateway host có thể định tuyến tới, hoặc alias host.docker.internal:host-gateway |
| Container gọi container khác trên user-defined bridge | Tên container/service hoặc network alias |
| Host gọi dịch vụ trong container | Port publishing hoặc cơ chế network phù hợp |

Không dùng IP container khác hoặc tên service Compose để thay cho host gateway. Tên service trong user-defined bridge được Docker DNS phân giải tới container tương ứng, không phải dịch vụ chạy trực tiếp trên host.

Nếu ứng dụng host có thể được đóng gói thành một container khác, đặt hai container trên cùng user-defined bridge thường giúp discovery rõ ràng hơn:

~~~yaml
services:
  api:
    image: my-api:1.0
  worker:
    image: my-worker:1.0
    environment:
      API_URL: "http://api:8080"
~~~

Trong ví dụ, worker gọi api qua DNS service name. Đây là giao tiếp container-to-container; không cần dùng host.docker.internal.

## 10. Chẩn đoán kết nối từ container tới host

Khi kết nối thất bại, hãy phân loại lỗi thay vì đổi ngẫu nhiên nhiều địa chỉ.

### Bước 1: Xác minh hostname phân giải

~~~bash
getent hosts host.docker.internal
~~~

Nếu image không có getent, dùng công cụ DNS phù hợp hoặc kiểm tra /etc/hosts:

~~~bash
cat /etc/hosts
~~~

Nếu hostname không phân giải, kiểm tra Docker Desktop alias hoặc extra_hosts/--add-host trên Docker Engine Linux.

### Bước 2: Kiểm tra route và gateway

~~~bash
ip route
~~~

Xác định default gateway và interface của container. Nếu dùng custom bridge, xem network đang gắn với container thay vì giả định gateway của bridge mặc định.

### Bước 3: Kiểm tra port có mở

~~~bash
nc -vz host.docker.internal 8080
~~~

Nếu image không có nc, có thể dùng curl -v, wget hoặc một image chẩn đoán phù hợp.

### Bước 4: Kiểm tra listener trên host

Linux:

~~~bash
ss -lntp | grep ':8080'
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
~~~

Xác minh dịch vụ lắng nghe trên địa chỉ mà container có thể tới, không chỉ trên loopback host.

### Bước 5: Phân biệt loại lỗi

| Kết quả | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| DNS lookup failure | Alias chưa được cấu hình hoặc DNS không phân giải | host.docker.internal, extra_hosts, /etc/hosts |
| Connection refused | Đã tới host nhưng không có listener phù hợp hoặc port sai | Bind address, port, service status |
| Timeout | Firewall, route hoặc service không phản hồi | Gateway, firewall, interface, network policy |
| HTTP 401/403 | Kết nối mạng thành công nhưng thiếu quyền | Authentication, token, policy |
| HTTP 404 | Đã tới HTTP server nhưng path không tồn tại | URL path, virtual host, route |
| HTTP 5xx | Dịch vụ nhận request nhưng xử lý thất bại | Log ứng dụng và dependency của host service |

Connection refused thường khác timeout: refused cho thấy đích đã phản hồi từ chối kết nối; timeout thường cho thấy gói tin hoặc phản hồi bị chặn, thất lạc hoặc dịch vụ không trả lời trong thời gian chờ.

## 11. Thực hành: gọi API chạy trên host từ Docker Engine Linux

Giả sử Linux host chạy một HTTP service ở cổng 8080. Service cần nhận kết nối từ Docker bridge.

### Bước 1: Khởi chạy dịch vụ host

Ví dụ dùng Python để tạo HTTP server phục vụ kiểm tra:

~~~bash
python3 -m http.server 8080 --bind 0.0.0.0
~~~

Lệnh này bind mọi IPv4 interface để minh họa. Chỉ dùng trong môi trường thực hành có kiểm soát; trong production nên chọn interface cụ thể và giới hạn firewall.

### Bước 2: Kiểm tra listener

~~~bash
ss -lntp | grep ':8080'
~~~

### Bước 3: Chạy container có alias host

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/
~~~

Container gọi dịch vụ trên host qua alias. Không cần publish port của host service vào container; container đang chủ động mở kết nối ra ngoài.

### Bước 4: Thử phân biệt localhost

~~~bash
docker run --rm curlimages/curl:8.12.1 http://127.0.0.1:8080/
~~~

Lệnh này gọi loopback của container. Nếu không có dịch vụ trong container lắng nghe cổng 8080, kết nối sẽ thất bại dù Python server trên host vẫn chạy.

## 12. Thực hành: cấu hình Docker Compose

Một ứng dụng Compose cần gọi API phát triển đang chạy trên host:

~~~yaml
services:
  frontend:
    image: frontend:1.0
    extra_hosts:
      - "host.docker.internal:host-gateway"
    environment:
      BACKEND_URL: "http://host.docker.internal:8080"
~~~

Trên Docker Desktop, hostname host.docker.internal thường đã được cung cấp. Trên Docker Engine Linux, extra_hosts với host-gateway giúp tạo ánh xạ rõ ràng.

Khởi động service:

~~~bash
docker compose up -d
docker compose exec frontend sh
~~~

Trong container, kiểm tra hostname và gọi API:

~~~sh
getent hosts host.docker.internal
curl -v "$BACKEND_URL"
~~~

Nếu image production không có shell hoặc curl, thực hiện kiểm tra từ một container chẩn đoán tạm thời trên cùng network. Không cần cài công cụ debug vào image production chỉ để xử lý một lần kiểm tra.

## 13. Những nhầm lẫn thường gặp

**“localhost trong container là máy host.”** Với bridge networking, localhost thuộc network namespace của container. Chỉ trong chế độ chia sẻ network namespace phù hợp, localhost mới là host loopback.

**“host.docker.internal luôn có sẵn trên mọi Docker Engine.”** Docker Desktop cung cấp alias này. Trên Docker Engine Linux, thường cần thêm --add-host=host.docker.internal:host-gateway hoặc cấu hình tương ứng.

**“Biết IP gateway là đủ để kết nối.”** Dịch vụ host còn phải lắng nghe trên địa chỉ có thể truy cập và firewall phải cho phép traffic.

**“Dịch vụ bind 127.0.0.1 trên host có thể nhận mọi kết nối từ container.”** Với bridge network, gói tin đến host bridge IP chứ không phải host loopback. Dịch vụ loopback-only thường không nhận kết nối bridge.

**“Cần publish port của host service bằng -p.”** Tùy chọn -p công bố cổng của container ra host. Container gọi một service đã chạy trên host là kết nối outbound; không cần publish port đó.

**“host.docker.internal là tên của container host service.”** Đây là alias để tìm môi trường host. Tên container/service trên user-defined bridge dùng để tìm container khác.

**“--network host tương đương bridge nhưng nhanh hơn.”** Host networking chia sẻ network namespace host và giảm cô lập. Port publishing không hoạt động theo cách bridge thông thường, và port có thể xung đột.

**“Windows và WSL2 luôn dùng cùng một gateway IP.”** Địa chỉ phụ thuộc Docker Desktop, WSL networking mode và nơi Docker daemon chạy. Cần xác định đúng môi trường trước khi cấu hình.

## 14. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Một container gọi http://localhost:8080 nhưng dịch vụ chỉ chạy trên Linux host. Vì sao kết nối thất bại và cần thay địa chỉ bằng gì?
2. Trên Docker Engine Linux, hãy dùng ip route để xác định gateway của container và giải thích vai trò của gateway đó.
3. Vì sao host.docker.internal hoạt động sẵn trên Docker Desktop nhưng có thể không phân giải trên Docker Engine Linux?
4. Một service host chỉ bind 127.0.0.1:5432. Vì sao container trên bridge không thể kết nối tới địa chỉ bridge gateway ở cổng 5432?
5. Docker Desktop chạy trên Windows, còn ứng dụng API chạy trực tiếp trên Windows host. Container cần dùng hostname nào để gọi API?
6. Docker Engine chạy trực tiếp trong WSL2. Vì sao cần phân biệt service nằm trong WSL distro với service nằm trên Windows host?
7. Một kết nối trả Connection refused. Cần kiểm tra những gì trước khi thay đổi firewall?
8. Khi nào --network host có thể phù hợp và những rủi ro cô lập mạng nào cần cân nhắc?

## 15. Ghi nhớ

- Container bridge có network namespace riêng; localhost trong container không tự động là localhost của host.
- Trên Docker Engine Linux, dùng gateway có thể định tuyến tới host hoặc ánh xạ host.docker.internal bằng host-gateway.
- Trên Docker Desktop macOS/Windows, host.docker.internal là hostname thông dụng để container truy cập host.
- Với WSL2, phải xác định Docker daemon chạy trong Docker Desktop hay trực tiếp trong WSL và dịch vụ nằm ở Windows hay Linux.
- Dịch vụ host phải bind vào địa chỉ mà container có thể truy cập; firewall cần cho phép đúng nguồn và cổng.
- --network host chia sẻ network namespace của host trên Linux, làm giảm cô lập và khiến port publishing không còn ý nghĩa như bridge.
- Phân biệt lỗi DNS, route, listener, firewall và HTTP để chẩn đoán đúng lớp sự cố.
- Container gọi host là traffic outbound; không cần -p để publish cổng của dịch vụ đang chạy trên host.
