# Cấu hình IPv6 cơ bản và nhận diện khi môi trường chỉ hỗ trợ IPv4

Container có thể sử dụng IPv4, IPv6 hoặc cả hai tùy cấu hình Docker Engine, network driver và hạ tầng host. Việc một container có địa chỉ IPv6 chưa đủ để kết luận nó truy cập được Internet qua IPv6; host còn cần route, firewall và kết nối upstream phù hợp. Ngược lại, một DNS record AAAA tồn tại cũng không chứng minh môi trường có đường đi IPv6.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container kết nối qua network namespace, bridge, routing và port publishing. Bài học này hướng dẫn cấu hình IPv6 cơ bản, kiểm tra dual-stack và nhận diện các dấu hiệu của môi trường IPv4-only để chọn cách triển khai phù hợp.

## 1. IPv4, IPv6 và dual-stack

IPv4 sử dụng địa chỉ 32 bit, thường được viết thành bốn octet thập phân, ví dụ **192.0.2.10**. IPv6 sử dụng địa chỉ 128 bit, viết dưới dạng các nhóm hexadecimal phân tách bằng dấu hai chấm, ví dụ **2001:db8:1::10**.

| Chế độ | Đặc điểm | Trường hợp sử dụng |
|---|---|---|
| IPv4-only | Network chỉ cấp và định tuyến IPv4 | Hạ tầng chưa triển khai IPv6 |
| IPv6-only | Workload dùng IPv6; truy cập IPv4 cần gateway hoặc cơ chế chuyển đổi phù hợp | Hạ tầng đã chuẩn hóa IPv6 |
| Dual-stack | Một interface hoặc network có cả IPv4 và IPv6 | Giai đoạn chuyển đổi, cần kết nối cả dịch vụ IPv4 và IPv6 |

Trong giai đoạn chuyển đổi, dual-stack thường giúp ứng dụng tiếp cận dịch vụ ở cả hai họ địa chỉ. Tuy nhiên, dual-stack làm tăng số đường đi cần kiểm tra: DNS có thể trả cả A và AAAA, ứng dụng có thể chọn IPv6 trước, trong khi firewall hoặc upstream chỉ cho phép IPv4.

Một số loại địa chỉ IPv6 thường gặp:

| Loại | Dải hoặc ví dụ | Phạm vi |
|---|---|---|
| Loopback | ::1/128 | Chính network namespace hiện tại |
| Link-local | fe80::/10 | Chỉ trên liên kết mạng cục bộ; router không chuyển tiếp như địa chỉ global |
| Unique Local Address (ULA) | fd00::/8, ví dụ fd42:1234:5678:1::10 | Mạng riêng, không được định tuyến trên Internet công cộng |
| Global Unicast | Thường thuộc 2000::/3 | Có thể định tuyến toàn cầu nếu được cấp phát và cấu hình đúng |
| Documentation | 2001:db8::/32 | Dùng trong tài liệu và ví dụ, không dùng làm địa chỉ triển khai thật |

Không nên tự chọn một địa chỉ global tùy ý. Đối với mạng container riêng, ULA phù hợp cho ví dụ và kết nối nội bộ; để kết nối Internet qua IPv6 cần prefix và route do hạ tầng mạng cung cấp.

## 2. IPv6 trong mạng container phụ thuộc những thành phần nào?

Để container giao tiếp qua IPv6, cần kiểm tra nhiều lớp:

1. **Ứng dụng:** lắng nghe và kết nối được qua IPv6; không chỉ bind vào địa chỉ IPv4 cụ thể.
2. **Network namespace:** interface của container có địa chỉ IPv6 và route phù hợp.
3. **Docker network:** driver và cấu hình network cho phép IPv6; bridge có subnet IPv6 nếu cần.
4. **Docker Engine:** cấu hình daemon và quy tắc firewall hỗ trợ IPv6.
5. **Host:** kernel bật IPv6, có địa chỉ và route cần thiết.
6. **Hạ tầng bên ngoài:** router, firewall, security group và upstream cho phép lưu lượng IPv6.
7. **DNS:** tên dịch vụ có record AAAA khi cần truy cập qua IPv6; resolver trả kết quả phù hợp.

~~~mermaid
flowchart LR
    A[Ứng dụng trong container] --> B[Container network namespace]
    B --> C[Docker bridge IPv6]
    C --> D[Host IPv6 routing và firewall]
    D --> E[Router / upstream IPv6]
    E --> F[Dịch vụ IPv6 bên ngoài]
    G[DNS AAAA] --> A
~~~

Nếu một lớp không được cấu hình, kết nối IPv6 có thể thất bại dù các lớp còn lại hoạt động. Vì vậy, hãy kiểm tra từ trong container ra ngoài, sau đó đối chiếu với host và network của Docker.

## 3. Kiểm tra IPv6 trên Linux host

Trước khi bật IPv6 cho container, xác định host có IPv6 hay không. Trên Linux host, kiểm tra địa chỉ:

~~~bash
ip -6 address show
~~~

Một interface có thể có:

- Địa chỉ link-local bắt đầu bằng fe80:.
- Địa chỉ ULA bắt đầu bằng fd.
- Địa chỉ global unicast, thường bắt đầu bằng một prefix được ISP hoặc mạng tổ chức cấp.

Kiểm tra bảng định tuyến:

~~~bash
ip -6 route show
~~~

Để truy cập IPv6 bên ngoài, host thường cần một default route hoặc route cụ thể đến đích. Nếu chỉ thấy route link-local hoặc route nội bộ, host có thể giao tiếp IPv6 trong một phạm vi giới hạn nhưng không có đường ra Internet IPv6.

Kiểm tra trạng thái kernel:

~~~bash
sysctl net.ipv6.conf.all.disable_ipv6
sysctl net.ipv6.conf.default.disable_ipv6
~~~

Giá trị 1 nghĩa là IPv6 bị vô hiệu hóa ở phạm vi sysctl tương ứng; 0 nghĩa là không bị vô hiệu hóa bởi tùy chọn đó. Cần kiểm tra thêm từng interface vì trạng thái và cấu hình có thể khác nhau.

Thử xác định route đến một địa chỉ IPv6 công cộng:

~~~bash
ip -6 route get 2606:4700:4700::1111
~~~

Địa chỉ 2606:4700:4700::1111 là ví dụ địa chỉ IPv6 của resolver công cộng. Lệnh route get chỉ kiểm tra kernel có chọn được đường đi hay không; nó chưa chứng minh firewall hoặc upstream cho phép kết nối.

Thử kết nối:

~~~bash
ping -6 -c 3 2606:4700:4700::1111
curl -6 --connect-timeout 5 https://example.com/
~~~

ICMP có thể bị chặn dù TCP/HTTPS hoạt động, nên không dùng riêng kết quả ping để kết luận. Dùng thêm một phép thử TCP/HTTPS tới dịch vụ mà môi trường được phép truy cập.

## 4. Bật IPv6 cho Docker bridge network

Trên Docker Engine chạy trực tiếp trên Linux, có thể bật IPv6 cho default bridge bằng cấu hình daemon. Ví dụ cấu hình trong /etc/docker/daemon.json:

~~~json
{
  "ipv6": true,
  "fixed-cidr-v6": "fd42:1234:5678:1::/64",
  "ip6tables": true
}
~~~

Trong ví dụ:

- ipv6 bật hỗ trợ IPv6 cho default bridge.
- fixed-cidr-v6 xác định prefix IPv6 được cấp cho container trên default bridge.
- ip6tables yêu cầu Docker quản lý các quy tắc ip6tables tương ứng nếu firewall backend và phiên bản Engine hỗ trợ cấu hình này.

Prefix ULA ở trên chỉ là ví dụ cho mạng riêng. Không dùng cùng prefix ở nhiều mạng không liên kết nếu chúng có thể được nối với nhau sau này; hãy quản lý prefix để tránh trùng lặp.

Sau khi sửa cấu hình daemon, cần kiểm tra cú pháp JSON và khởi động lại Docker Engine theo quy trình vận hành của host. Việc restart daemon có thể ảnh hưởng container đang chạy, vì vậy thực hiện trong cửa sổ bảo trì phù hợp. Nếu daemon không khởi động, kiểm tra log dịch vụ Docker và khôi phục cấu hình hợp lệ.

Không phải mọi bản cài Docker Desktop hoặc rootless Engine đều sử dụng trực tiếp file daemon trên Linux host. Trong các môi trường đó, cấu hình phụ thuộc backend, phiên bản và cơ chế networking của nền tảng.

## 5. Tạo user-defined bridge network có IPv6

Đối với ứng dụng, nên tạo user-defined bridge network thay vì phụ thuộc default bridge. Có thể khai báo cả subnet IPv4 và IPv6 để tạo dual-stack network:

~~~bash
docker network create --driver bridge --subnet 172.28.0.0/16 --ipv6 --subnet fd42:1234:5678:2::/64 app-dual
~~~

Trong ví dụ, subnet IPv4 và ULA IPv6 đều dành cho mạng nội bộ của lab. Hãy chọn dải không xung đột với LAN, VPN, subnet Docker khác hoặc mạng từ xa mà host cần kết nối.

Kiểm tra cấu hình:

~~~bash
docker network inspect app-dual
~~~

Trong phần IPAM.Config, xác nhận có subnet IPv4 và IPv6. Tạo container kết nối vào network:

~~~bash
docker run -d --name web-v6 --network app-dual nginx:alpine
~~~

Xem địa chỉ được Docker gán:

~~~bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{.GlobalIPv6Address}}{{end}}' web-v6
~~~

Tên trường GlobalIPv6Address là cách Docker biểu diễn địa chỉ IPv6 của endpoint trong network. Với ULA, chữ “Global” trong tên trường API không có nghĩa địa chỉ đó được định tuyến trên Internet toàn cầu.

Một container trên user-defined bridge thường có thể phân giải tên container/service khác trong cùng network thông qua DNS tích hợp của Docker. Khả năng phân giải tên không tự chứng minh đường truyền IPv6 đang hoạt động; cần kiểm tra địa chỉ được trả về và kết nối thực tế.

## 6. Kiểm tra IPv6 từ bên trong container

Image ứng dụng tối giản có thể không cài công cụ mạng. Để kiểm tra, có thể chạy một container chẩn đoán tạm thời trên cùng network. Ví dụ dùng Alpine và cài công cụ trong container dùng một lần:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache iproute2 iputils bind-tools curl >/dev/null && ip -6 addr show && ip -6 route show'
~~~

Kiểm tra địa chỉ và route giúp xác nhận container đã nhận cấu hình IPv6. Nếu chỉ có ::1 và địa chỉ link-local, container chưa có địa chỉ ULA/global phù hợp trên interface ứng dụng.

Có thể kiểm tra DNS AAAA:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache bind-tools >/dev/null && dig AAAA example.com'
~~~

Nếu DNS trả về AAAA, đó chỉ là địa chỉ IPv6 mà tên miền công bố. Cần thử kết nối IPv6 thực tế:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache curl >/dev/null && curl -6 --connect-timeout 5 https://example.com/'
~~~

So sánh với IPv4:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache curl >/dev/null && curl -4 --connect-timeout 5 https://example.com/'
~~~

Nếu curl -4 thành công còn curl -6 báo Network is unreachable, container hoặc đường đi của nó có thể chưa có IPv6 route. Nếu có route nhưng kết nối timeout, kiểm tra firewall, router, routing policy và upstream IPv6.

## 7. Nhận diện môi trường chỉ hỗ trợ IPv4

Không có một lệnh duy nhất đủ để kết luận toàn bộ môi trường IPv4-only. Cần kết hợp thông tin từ host, Docker network, container, DNS và phép thử kết nối.

### 7.1. Dấu hiệu trên host

Các dấu hiệu thường gặp:

- Kernel hoặc interface bị tắt IPv6 qua sysctl.
- Interface chỉ có IPv4 và không có địa chỉ IPv6 dùng được ngoài loopback/link-local.
- Không có default route IPv6 hoặc route đến prefix đích.
- Kết nối IPv4 thành công nhưng kết nối IPv6 tới cùng dịch vụ thất bại.
- Firewall hoặc security group chặn IPv6.

Địa chỉ link-local fe80::/10 có thể xuất hiện ngay cả khi host không có kết nối IPv6 ra ngoài. Vì vậy, thấy một địa chỉ IPv6 trong ip -6 addr không có nghĩa host có IPv6 Internet.

### 7.2. Dấu hiệu trong Docker

Kiểm tra network:

~~~bash
docker network ls
docker network inspect bridge
docker network inspect app-dual
~~~

Nếu network chỉ có subnet IPv4 và endpoint container không có IPv6 address, Docker network đó chưa cung cấp IPv6 cho container. Nếu network có subnet IPv6 nhưng container không có route phù hợp, hãy kiểm tra cấu hình endpoint và host.

Kiểm tra container:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' web-v6
~~~

Đừng kết luận môi trường chỉ hỗ trợ IPv4 chỉ vì default bridge không bật IPv6. User-defined network có thể có cấu hình riêng, còn Docker Desktop hoặc rootless Engine có thể sử dụng backend khác.

### 7.3. Ma trận chẩn đoán

| Quan sát | Kết luận có thể | Bước tiếp theo |
|---|---|---|
| Không có IPv6 address ngoài loopback/link-local và không có IPv6 route | Host có thể chưa được cấp hoặc chưa bật IPv6 | Kiểm tra sysctl, cấu hình NIC và mạng upstream |
| Host có IPv6 nhưng container không có IPv6 subnet/address | Docker network chưa bật IPv6 hoặc endpoint chưa được cấu hình | Kiểm tra daemon và network IPAM |
| Container có ULA nhưng không có default route IPv6 | Có thể chỉ có IPv6 nội bộ | Kiểm tra route và gateway nếu cần ra ngoài |
| DNS có AAAA nhưng curl -6 thất bại | DNS hỗ trợ IPv6, đường truyền chưa hoạt động | Kiểm tra route, firewall, upstream |
| curl -4 thành công, curl -6 thất bại | Dịch vụ hoặc đường IPv6 có vấn đề; môi trường có thể chỉ hoạt động qua IPv4 | Kiểm tra host, container và chính sách mạng |
| Host và container đều có IPv6 route nhưng TCP timeout | Có thể bị firewall/security group chặn hoặc dịch vụ không lắng nghe IPv6 | Kiểm tra listener, firewall và đường đi hai chiều |
| IPv6 hoạt động trong container nhưng không publish được ra ngoài | Port publishing hoặc firewall host chưa đúng | Kiểm tra bind address, mapping và quy tắc firewall |

Chỉ nên gọi môi trường là IPv4-only khi kiểm tra cho thấy IPv6 không được hỗ trợ hoặc không có đường kết nối khả dụng trong phạm vi triển khai. Nếu IPv6 chỉ bị chặn ở một route hoặc một dịch vụ, mô tả chính xác phạm vi lỗi thay vì kết luận toàn bộ hệ thống không có IPv6.

## 8. DNS A và AAAA khi chuyển đổi IPv6

DNS thường dùng:

- Record A để ánh xạ hostname sang địa chỉ IPv4.
- Record AAAA để ánh xạ hostname sang địa chỉ IPv6.

Kiểm tra hai loại record:

~~~bash
dig A api.example.com
dig AAAA api.example.com
~~~

Một hostname có thể chỉ có A, chỉ có AAAA hoặc có cả hai. Nếu ứng dụng nhận AAAA nhưng container không có đường IPv6, kết nối có thể thất bại hoặc phải chờ timeout trước khi thử IPv4 tùy thư viện và thuật toán lựa chọn địa chỉ.

Không nên xóa AAAA chỉ để xử lý một container cấu hình sai nếu dịch vụ vẫn cần IPv6 cho client khác. Trước tiên xác định endpoint nào không hỗ trợ IPv6: ứng dụng, container, Docker network, host hay upstream.

Với service discovery nội bộ trên user-defined bridge, Docker DNS có thể trả địa chỉ endpoint của container. Hãy kiểm tra record và địa chỉ thực tế trong network; không giả định mọi network driver có hành vi DNS giống nhau.

## 9. Publish port qua IPv4 và IPv6

Ứng dụng trong container cần lắng nghe trên địa chỉ phù hợp. Nếu server chỉ bind vào 127.0.0.1, client bên ngoài container thường không thể truy cập qua interface container. Với dual-stack, ứng dụng có thể bind wildcard phù hợp hoặc cấu hình listener riêng cho IPv4 và IPv6.

Ví dụ publish cổng host IPv4:

~~~bash
docker run -d --name web-v4 -p 0.0.0.0:8080:80 nginx:alpine
~~~

Ví dụ publish cổng trên mọi địa chỉ IPv6 của host:

~~~bash
docker run -d --name web-v6-published -p '[::]:8081:80' nginx:alpine
~~~

Cú pháp địa chỉ IPv6 trong port mapping cần đặt trong dấu ngoặc vuông. Khả năng publish IPv6 phụ thuộc cấu hình Engine, host và firewall. Sau khi tạo container, kiểm tra mapping:

~~~bash
docker port web-v6-published
docker inspect --format '{{json .NetworkSettings.Ports}}' web-v6-published
~~~

EXPOSE trong Dockerfile chỉ là metadata về cổng dự kiến của ứng dụng; nó không tự mở cổng trên host. Lệnh -p mới tạo port mapping. Mở port trên host cũng không đảm bảo firewall bên ngoài cho phép truy cập.

Nếu host chỉ hỗ trợ IPv4, publish IPv6 address sẽ không tạo ra kết nối IPv6 khả dụng. Hãy publish IPv4 và kiểm tra chính sách ingress của host. Nếu cần phục vụ cả hai họ địa chỉ, xác nhận listener, port mapping và firewall cho cả IPv4 lẫn IPv6.

## 10. IPv6 nội bộ không đồng nghĩa có IPv6 Internet

Một bridge network có thể cấp ULA cho container và cho phép các container giao tiếp với nhau qua IPv6. Điều này chỉ chứng minh IPv6 hoạt động trong phạm vi network đó.

Để truy cập dịch vụ IPv6 bên ngoài, còn cần:

- Host có prefix hoặc địa chỉ IPv6 phù hợp.
- Route từ bridge ra host và từ host đến upstream.
- Gateway/router biết đường quay về prefix của container hoặc có cơ chế chuyển đổi phù hợp.
- Firewall cho phép lưu lượng cần thiết theo cả chiều đi và chiều về.
- Dịch vụ đích có địa chỉ IPv6 và lắng nghe trên cổng tương ứng.
- DNS và ứng dụng chọn địa chỉ IPv6 khi phù hợp.

ULA không được định tuyến trên Internet công cộng. Nếu dùng ULA cho bridge, container có thể giao tiếp nội bộ; việc truy cập Internet IPv6 cần thiết kế routing hoặc gateway riêng. Không giả định Docker tự cấp global prefix hoặc tự tạo đường Internet IPv6 chỉ vì network có cờ --ipv6.

## 11. Khác biệt giữa Docker Engine Linux, Desktop và rootless

### 11.1. Docker Engine trên Linux

Với Engine chạy trực tiếp trên Linux, container bridge kết nối qua network namespace, veth pair và Linux bridge. Địa chỉ, route và firewall có thể kiểm tra từ host bằng các công cụ Linux. Cấu hình daemon, iptables/nftables và sysctl ảnh hưởng trực tiếp đến hoạt động IPv6.

### 11.2. Docker Desktop

Docker Desktop chạy Docker Engine trong môi trường Linux backend/VM. Địa chỉ và route nhìn thấy từ container thuộc môi trường backend đó; chúng không nhất thiết giống địa chỉ interface của Windows hoặc macOS host. Cấu hình mạng của Desktop và phiên bản sản phẩm có thể ảnh hưởng đến IPv6, DNS và port forwarding.

Khi chẩn đoán Desktop, hãy kiểm tra cả:

- IPv6 của hệ điều hành host.
- Network backend và cấu hình Docker Desktop.
- Địa chỉ/route bên trong container.
- Khả năng kết nối từ container và từ ứng dụng trên host.

Không dùng kết quả ip -6 route bên trong container để kết luận trực tiếp rằng Windows/macOS host có hay không có IPv6.

### 11.3. Rootless Docker

Rootless Engine sử dụng cơ chế networking khác với bridge do root quản lý trực tiếp. Khả năng IPv6, port forwarding và firewall phụ thuộc rootless networking driver cùng phiên bản. Hãy kiểm tra từ container và host theo đúng backend đang dùng; không áp dụng máy móc cấu hình daemon của rootful Engine.

## 12. Quy trình chuyển đổi ứng dụng từ IPv4-only sang dual-stack

Khi hạ tầng đang dùng IPv4 và muốn bổ sung IPv6, có thể triển khai theo từng bước:

1. Kiểm tra ứng dụng có bind và kết nối được qua IPv6 không.
2. Kiểm kê dependency bên ngoài: database, API, broker, DNS và endpoint health.
3. Xác nhận host, router, firewall và upstream có IPv6 route.
4. Tạo user-defined bridge network dual-stack trong môi trường thử nghiệm.
5. Kiểm tra địa chỉ, route và DNS từ bên trong container.
6. Thử kết nối đến dịch vụ IPv6 và IPv4; ghi lại hành vi khi một họ địa chỉ không khả dụng.
7. Kiểm tra port publishing và ingress firewall.
8. Chạy smoke test và quan sát log/metric theo từng họ địa chỉ.
9. Mở rộng sang staging, sau đó rollout có kiểm soát.
10. Giữ phương án fallback IPv4 cho dependency chưa hỗ trợ IPv6 nếu kiến trúc ứng dụng cho phép.

Ứng dụng cần xử lý trường hợp DNS trả nhiều địa chỉ. Không nên giả định mọi địa chỉ trả về đều có thể kết nối; hãy dùng thư viện network có chiến lược address selection/fallback phù hợp và timeout hợp lý.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Container không có IPv6 address | Network chưa bật IPv6 hoặc IPAM chưa có subnet IPv6 | docker network inspect, docker inspect |
| Chỉ có địa chỉ fe80:: | Mới có link-local, chưa có địa chỉ ULA/global trên network | Kiểm tra network IPAM và cấu hình endpoint |
| Có ULA nhưng không truy cập Internet IPv6 | Không có route/upstream hoặc ULA không được định tuyến công cộng | ip -6 route, firewall và gateway |
| DNS trả AAAA nhưng kết nối timeout | Route hoặc firewall IPv6 không hoạt động | So sánh curl -4 và curl -6 |
| Báo Network is unreachable | Không có route phù hợp trong namespace | Kiểm tra ip -6 route |
| Kết nối nội bộ được nhưng từ ngoài không vào được | Port publish, listener hoặc firewall ingress chưa đúng | docker port, listener và firewall |
| Host IPv6 hoạt động nhưng container không hoạt động | Docker bridge/backend chưa cấp route hoặc IPv6 | Inspect network và daemon/backend |
| Hoạt động trên Linux nhưng lỗi trên Desktop | Khác biệt backend hoặc cấu hình mạng Desktop | Kiểm tra backend và địa chỉ ở từng lớp |
| Ping IPv6 thất bại nhưng HTTPS hoạt động | ICMP có thể bị chặn | Kiểm tra TCP/HTTPS thay vì chỉ ping |

Khi khắc phục, thay đổi từng lớp một và lặp lại cùng phép thử. Điều này giúp xác định lỗi do network IPAM, host route, firewall, DNS hay ứng dụng.

## 14. Checklist kiểm chứng IPv6 và IPv4-only

Trước khi kết luận một môi trường có hỗ trợ IPv6, xác nhận:

- Host có IPv6 được bật trên interface phù hợp.
- Host có route đến prefix hoặc địa chỉ đích.
- Docker network có subnet IPv6 nếu workload cần IPv6.
- Container có địa chỉ IPv6 và route phù hợp.
- DNS trả A/AAAA đúng với yêu cầu.
- Ứng dụng lắng nghe hoặc kết nối qua họ địa chỉ mong muốn.
- Port mapping và firewall cho phép lưu lượng cần thiết.
- Kết nối thử nghiệm thành công qua IPv6, không chỉ qua IPv4.
- Đã phân biệt IPv6 nội bộ ULA với IPv6 global có thể định tuyến.
- Đã kiểm tra khác biệt backend nếu chạy Docker Desktop hoặc rootless.

Nếu chỉ IPv4 hoạt động, ghi rõ giới hạn ở host, Docker network, container hay upstream. Thông tin này giúp nhóm triển khai quyết định dùng IPv4 tạm thời, bật dual-stack hoặc yêu cầu thay đổi hạ tầng.

## 15. Ghi nhớ

- Docker có thể chạy IPv4-only, IPv6-only hoặc dual-stack tùy Engine, network driver và hạ tầng.
- Bật IPv6 cho Docker bridge không tự tạo kết nối Internet IPv6.
- ULA phù hợp cho mạng riêng; link-local chỉ có phạm vi liên kết; global unicast cần prefix và routing phù hợp.
- Dùng ipv6 và fixed-cidr-v6 cho default bridge trên Linux Engine khi phù hợp; user-defined bridge có thể tạo bằng docker network create --ipv6.
- Kiểm tra host bằng ip -6 address, ip -6 route, sysctl và phép thử kết nối.
- Kiểm tra Docker network bằng docker network inspect, endpoint bằng docker inspect và route bên trong container.
- DNS AAAA chỉ cho biết tên miền công bố địa chỉ IPv6; cần thử kết nối thực tế bằng curl -6 hoặc công cụ tương đương.
- Phân biệt thiếu route với firewall chặn, dịch vụ không lắng nghe và giới hạn của upstream.
- Kiểm tra port publishing cho IPv4/IPv6 riêng biệt; EXPOSE không tự mở cổng.
- Docker Desktop và rootless có backend networking riêng; xác minh trên môi trường thực tế.

Khi kiểm tra đồng thời địa chỉ, route, DNS, firewall và khả năng kết nối từ trong container, người vận hành có thể xác định chính xác IPv6 đang được hỗ trợ ở phạm vi nào và nhận diện môi trường thực sự chỉ hoạt động qua IPv4.
