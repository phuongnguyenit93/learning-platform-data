# So sánh kết nối từ container, container cùng mạng và máy chủ

Một ứng dụng chạy trong Docker có thể truy cập API bên ngoài, nhưng không gọi được cơ sở dữ liệu ở container bên cạnh. Một tình huống ngược lại: container A gọi được container B qua tên dịch vụ, trong khi người dùng chạy **curl localhost:8080** trên máy chủ lại nhận “connection refused”. Có người đề nghị mở firewall hoặc thay DNS; người khác muốn khởi động lại Docker. Trước khi can thiệp, cần xác định **lệnh được chạy trong network namespace nào, tên/địa chỉ đích được phân giải ra gì, gói sẽ đi qua interface hoặc NAT nào và ứng dụng thực sự lắng nghe trên IP:port nào**.

Bài thuộc chương **Docker và container** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán theo bằng chứng từ triệu chứng đến DNS, IP, routing, TCP, TLS và HTTP/gRPC, với trọng tâm **so sánh kết quả của cùng một phép thử ở ba nơi: container nguồn, container cùng Docker network và máy chủ chạy Docker**. Người học sử dụng Docker CLI, thông tin network namespace, route, DNS, socket và packet/log để tìm ranh giới lỗi thay vì sửa Docker network, firewall hoặc ứng dụng theo phỏng đoán.

**Phạm vi:** ví dụ ưu tiên **Docker Engine trên Linux với user-defined bridge network** và Docker Compose; những chỗ khác biệt trên **Docker Desktop (Windows/macOS)**, rootless Docker, host networking, overlay/Swarm và IPv6 được nêu riêng. Tên **app**, **api**, **db**, mạng **lab-net**, cổng, MAC, container IDs và IP trong dải **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32** chỉ minh họa. **Các dải tài liệu này không dùng để triển khai mạng Docker thực tế.** Không thao tác hoặc thu gói trên workload ngoài phạm vi được cấp quyền.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Giải thích tại sao **localhost** của container khác **localhost** của host và container khác.
2. So sánh các hướng **container → Internet**, **container A → container B cùng network**, **host → container**, **container → host** và **client bên ngoài → host published port**.
3. Phân biệt **container port** với **published host port**, **IP được bind** với **IP đích client sử dụng**, và sự khác nhau giữa Docker DNS nội bộ với DNS bên ngoài.
4. Đọc **docker ps**, **docker inspect**, **docker network inspect**, **docker port**, **docker exec**, route/socket và log đúng tầng.
5. Xác định tác động của **bridge, NAT, firewall, network namespace, Docker Desktop VM, service DNS, bind 127.0.0.1, IPv4/IPv6, proxy và TLS**.
6. Lập ma trận đối chứng các phép thử để khoanh vùng lỗi mà không tự động **docker network prune**, restart container hoặc tắt firewall.
7. Ghi một biên bản đầy đủ chứng cứ và nghiệm thu từ đúng nguồn từng gặp lỗi.

## 2. Mô hình tư duy: mỗi container có góc nhìn mạng riêng

Ở chế độ **bridge** điển hình trên Linux, container có network namespace riêng với interface, IP, routing table, socket và địa chỉ **127.0.0.1** của chính nó. Host chạy Docker có network namespace khác; Docker network kết nối các endpoint thông qua virtual Ethernet/bridge và có thể dùng NAT hoặc cơ chế forwarding theo cấu hình.

~~~mermaid
flowchart LR
    OUT["Client ngoài mạng"] -->|TCP host:8080| HOST["Docker host / port publishing"]
    HOST -->|forward/NAT| APP["Container app:80"]
    APP -->|DNS api:8080| API["Container api:8080"]
    APP -->|DNS public & route| NET["Upstream / Internet"]
    HOST -->|host routes / access| NET
    API -->|app response| APP
~~~

Hình là sơ đồ logic; đường gói cụ thể có thể khác theo Docker Engine, Desktop VM, rootless, userland proxy, firewall và các plugin network.

**Quy tắc nhận diện:**

- **127.0.0.1 trong container app** trỏ về container app, **không** trỏ tới host và **không** trỏ tới container api.
- **127.0.0.1 trong container api** trỏ về container api.
- **127.0.0.1 trên host** trỏ về host; có thể tiếp cận container **qua port đã publish** nếu Docker cấu hình binding/forwarding tương ứng.
- Hai container cùng **user-defined Docker network** thường kết nối bằng **tên dịch vụ/alias và container port**, không cần host published port.
- Container muốn gọi **dịch vụ chạy trên host** cần một host address/gateway phù hợp và dịch vụ host phải bind địa chỉ có thể tiếp cận từ container; không mặc định **localhost** sẽ dùng được.

## 3. Năm hướng truy cập phải đo tách biệt

| Nguồn chạy lệnh | Đích thử | Địa chỉ/port cần kiểm tra | Điều kiện trọng tâm |
| --- | --- | --- | --- |
| **A: container app** | API công cộng | FQDN/IP công cộng và service port | Container DNS, route, SNAT/egress, proxy, TLS |
| **B: container app** | Container api cùng user-defined network | **api:8080** (container port) | Hai endpoint chung network, service DNS, listener bind |
| **C: Docker host** | Container api | **127.0.0.1:18080** nếu publish như ví dụ | Host published port, host binding, NAT/proxy |
| **D: Container app** | Dịch vụ thật trên host | Host gateway/IP và **host service port** | Host address được nhận diện, host bind, firewall |
| **E: Client bên ngoài** | Dịch vụ trong container | **Host IP:published port** | Firewall/network reachability, host binding, DNAT/forwarding |

**Không so kết quả của B với C nếu cùng dùng port 18080.** Trong ví dụ B cần **container port 8080**, còn C cần **host published port 18080**. Một phép thử thất bại do nhầm hai số cổng không chứng minh ứng dụng hoặc bridge hỏng.

### Một cấu hình minh họa nhất quán

~~~yaml
services:
  app:
    image: example/app:demo
    networks: [lab-net]
  api:
    image: example/api:demo
    networks: [lab-net]
    ports:
      - "127.0.0.1:18080:8080"

networks:
  lab-net:
    driver: bridge
~~~

**Đây là cấu hình minh họa, không phải file được yêu cầu tạo/chạy.** Tên image example/app:demo và example/api:demo không phải images có thật được bảo đảm tồn tại. Giả sử app **listen 0.0.0.0:8080 trong container api**:

- Từ app: **http://api:8080/health**.
- Từ Docker host: **http://127.0.0.1:18080/health**.
- Từ host khác: với binding **127.0.0.1:18080**, **không mong đợi** truy cập trực tiếp qua host LAN IP:18080.

Trong Compose, tên mạng thực tế có thể mang tiền tố project, không nhất thiết đúng chuỗi **lab-net**. Hãy kiểm tra bằng **docker compose ps** và **docker network ls/inspect** thay vì suy tên network từ ví dụ.

## 4. Ba loại port khác nhau dễ nhầm

| Loại port | Ở đâu? | Ví dụ | Dùng khi nào? |
| --- | --- | --- | --- |
| **Container listening port** | Socket trong container api | TCP 8080 | A gọi B cùng mạng: api:8080 |
| **Published host port** | Port trên host được Docker forward vào container | TCP 18080 → 8080 | Host/remote vào container qua host IP:18080 |
| **Client source port** | Socket phía client phát request | TCP 53120 | Định danh phiên, thường không phải service port |

Docker option **-p 18080:8080** nghĩa phần bên trái là **host port**, phần bên phải là **container port**. Cấu hình **-p 127.0.0.1:18080:8080** còn giới hạn host bind address theo Docker mode/phiên bản. Cú pháp có thể chỉ rõ TCP/UDP, ví dụ **18080:8080/tcp**.

**EXPOSE** trong image hoặc Compose **expose** mô tả/công bố cổng cho mục đích nội bộ/tài liệu; **không tự động publish port ra host**. Dù không có EXPOSE, ứng dụng vẫn có thể listen và kết nối được từ container khác khi policy cho phép. Muốn host/remote kết nối qua host port thường cần **ports**/**-p** hoặc một proxy/forwarder theo kiến trúc.

## 5. Ứng dụng phải listen trên địa chỉ phù hợp trong container

Giả sử process API chạy trong container **api**, TCP/8080:

~~~text
Trường hợp 1: LISTEN 127.0.0.1:8080 trong api
  - curl http://127.0.0.1:8080 từ chính api: có thể thành công
  - app → http://api:8080: thường không tới được
  - host published port → api container IP:8080: thường không tới được

Trường hợp 2: LISTEN 0.0.0.0:8080 trong api
  - curl localhost:8080 từ chính api: có thể thành công
  - app → api:8080: có thể thành công nếu chung network
  - host published port → api:8080: có thể thành công
~~~

**0.0.0.0 là địa chỉ bind mọi interface IPv4 trong namespace đang xét**, không phải destination IP mà client cần dùng. **127.0.0.1** chỉ là loopback của namespace ấy. Với IPv6, một listener ở **::** có hành vi dual-stack/IPv6Only phụ thuộc runtime và socket settings; phải thử IPv4/IPv6 thay vì mặc định :: bao phủ mọi trường hợp.

Các lỗi log thường gặp khi ứng dụng bind sai gồm **connection refused** khi gói tới IP:port không có listener, hoặc lỗi startup do cố bind một địa chỉ không tồn tại trong container. **Publish port không tự sửa app chỉ listen trên 127.0.0.1**.

## 6. User-defined bridge, default bridge và service-name DNS

| Đặc tính | Default bridge (bridge) | User-defined bridge |
| --- | --- | --- |
| Liên lạc qua container IP khi được phép | Thường có | Có |
| Phân giải tên container tự động theo Docker DNS | **Không mặc định như user-defined network** | Thường có theo tên/alias/network |
| Quản lý nhóm container trên một mạng riêng | Ít tách biệt hơn | Dễ giới hạn membership và chia network |
| Docker embedded DNS | Không suy 127.0.0.11 luôn hoạt động như nhau | Thường dùng 127.0.0.11 làm resolver trong namespace |
| Port publishing để host/remote vào | Tùy container publish config | Tùy container publish config |

Trong **Docker Compose**, services cùng project network mặc định thường phân giải nhau bằng **service name**, ví dụ **api**, mà không cần biết container IP. IP container có thể đổi khi recreate; vì vậy dùng tên/alias đúng mạng thay vì hardcode IP cũ.

**Điểm cần nhớ:** nếu cả hai container cùng user-defined network và service DNS đúng, gọi **api:8080**; không gọi **localhost:8080**, không gọi **host:18080** khi không cần và không dùng IP public chỉ để vòng lại cùng host.

## 7. Cùng mạng Docker nghĩa là cùng endpoint network, không phải cùng host

“Hai container cùng host” **không bảo đảm** chúng thuộc cùng Docker network. Chúng có thể ở các user-defined bridges riêng, mỗi bên isolated theo chính sách. Ngược lại, một container có thể tham gia nhiều networks; **DNS alias và route chỉ có nghĩa trong phạm vi mạng mà endpoint tham gia**.

Đọc membership:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Networks}}\t{{.Ports}}'
docker network ls
docker network inspect lab-net
~~~

Tên mạng **lab-net** là ví dụ. Output **docker network inspect** có thể chứa danh sách endpoints, driver, subnets, options và cấu hình nhạy cảm theo môi trường; **không sao chép toàn bộ JSON vào ticket công khai**. Muốn xem network của **container được cấp quyền** với output gọn:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' app
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Các lệnh inspect này không thay đổi network. Trường **Networks** phải có ít nhất một network chung phù hợp để kỳ vọng service-name DNS/traffic container-to-container trong scope đó. Nếu gọi service theo tên trùng trên nhiều networks, cần xem alias/scope tránh phân giải sang endpoint không mong muốn.

## 8. Docker Desktop và Linux Engine không có cùng góc nhìn host

Trên **Docker Engine Linux native**, user-defined bridge và các veth thường hiện trên network namespace Linux host; host có thể có route đến subnet container, nhưng **truy cập trực tiếp container IP không phải cách đo portable** giữa mọi triển khai.

Trên **Docker Desktop Windows/macOS**, Linux containers thường chạy bên trong **VM hoặc backend ảo hóa**; đường từ hệ điều hành desktop tới container bridge đi qua cơ chế forwarding. Vì vậy:

- Đừng kỳ vọng host Windows/macOS luôn ping hoặc curl trực tiếp **container private IP** được.
- **Published port** thường là điểm truy cập chủ đích từ host.
- **host.docker.internal** thường hỗ trợ container → host trên Docker Desktop, nhưng cần kiểm tra resolve và binding thực.
- Các lệnh **ip route**, **tcpdump -i docker0** hoặc **iptables** trên máy Windows/macOS host không phản ánh trực tiếp network namespace của Linux VM.
- Firewall, VPN, proxy và cách forwarding thay đổi theo phiên bản/nền tảng; ghi rõ **Docker Desktop/Engine version, OS, Linux/Windows container mode, rootless hay không**.

**Không kết luận Docker bridge hỏng vì host Desktop không thấy interface docker0.** Đó có thể là kiến trúc bình thường của sản phẩm.

## 9. Host networking và nguyên tắc ngoại lệ

Với **--network host** trên Docker Engine Linux tương thích, container thường **chia sẻ host network namespace**, nên ý nghĩa localhost và phân cách port khác bridge:

- Không có một container IPv4 riêng theo bridge để truy cập theo cách trên.
- **Port publishing -p/-P không có tác dụng theo mô hình host network**; không dùng cùng cách so hostPort/containerPort.
- Hai process bind trùng host IP:port có thể xung đột thật.
- Quy tắc DNS/network isolation của user-defined bridge không áp nguyên xi.

**Host networking trên Docker Desktop** có hỗ trợ tùy phiên bản, cấu hình bật/tắt và giới hạn; không mặc định giống native Linux trong mọi OS/container mode. Nếu một container không dùng bridge, hãy nhận diện network mode trước khi diễn giải IP, DNS và listener.

## 10. Chuẩn bị phép thử có đối chứng

Trước khi dùng docker exec, ghi rõ:

1. **Triệu chứng:** URL/endpoint, lỗi DNS, timeout, refused, TLS hay HTTP; thời điểm và phạm vi ảnh hưởng.
2. **Nguồn chạy lệnh:** host, container app, container api hay client bên ngoài; network namespace nào.
3. **Transport:** TCP, UDP/QUIC, HTTP/1.1, HTTP/2/gRPC hay TLS.
4. **Đích thực:** FQDN/IP, **container port** hoặc **host published port** tùy góc nhìn.
5. **Network membership:** cả hai có user-defined network chung không, aliases, gateway, subnet.
6. **IP binding của process:** 127.0.0.1, 0.0.0.0, IPv6 :: hay IP cụ thể.
7. **Bối cảnh triển khai:** Compose, Engine/ Desktop, Linux/Windows host, rootless, proxy, VPN, NAT, IPv6.
8. **Bằng chứng đối chứng:** một request thành công ở nguồn khác và một request thất bại tới cùng service/time window.

**Điều kiện an toàn:** dùng lệnh đọc và request nhỏ tới dịch vụ được cấp quyền. **docker exec** chạy lệnh trong container; không mặc định có bash, curl, ping, dig, ip, ss hoặc quyền root. Nếu image quá tối giản, chọn log/health endpoint hoặc debug container từ **image được tổ chức tin cậy và cho phép**; không tự cài package, chỉnh DNS hoặc mở privileged container lên production chỉ để chạy công cụ.

## 11. Xác nhận container, network, published ports trên host

Trên **Docker host hoặc máy có Docker CLI kết nối đúng daemon**, bắt đầu bằng:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}\t{{.Networks}}'
docker compose ps
docker port api
docker inspect --format '{{.HostConfig.NetworkMode}}' app
docker inspect --format '{{.HostConfig.NetworkMode}}' api
~~~

**docker compose ps** có ý nghĩa khi bạn đang ở đúng Compose project và được phép xem nó. Nếu Docker CLI trỏ đến **remote context** khác, “host” mà engine chạy **không phải** máy đang gõ lệnh:

~~~bash
docker context show
docker info --format '{{.OSType}}'
docker version
~~~

Các lệnh này chỉ phục vụ kiểm tra bối cảnh, không chuyển Docker context hoặc thay endpoint. Lưu **Docker context, daemon OS, network mode** trước khi quy một port cho máy local.

### Cách đọc docker port

Ví dụ kết quả:

~~~text
8080/tcp -> 127.0.0.1:18080
~~~

Điều đó cho biết container port **8080/tcp** được publish thành **host address 127.0.0.1, host port 18080** theo binding ghi nhận. Nó **không tự chứng minh** app bên trong đang listen, firewall chấp nhận, HTTP trả 200 hoặc host Desktop public LAN được phép truy cập.

Nếu **docker port api** không có kết quả, container vẫn có thể phục vụ **container khác trên cùng network** qua 8080. Không gọi đây là “container chưa mở cổng” nếu đang kiểm tra đường nội bộ B.

## 12. Đọc đúng network membership và địa chỉ container

Các lệnh read-only:

~~~bash
docker network ls
docker network inspect lab-net
docker inspect --format '{{json .NetworkSettings.Networks}}' app
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Với user-defined bridge, dữ liệu cần:

| Thuộc tính | Vì sao quan trọng |
| --- | --- |
| **Network ID/Name** | Xác định hai container thực sự chung network, không chỉ tên gần giống |
| **Driver** | Bridge, host, overlay, macvlan, plugin khác có semantics khác |
| **Container endpoint IP/subnet** | Phục vụ đối chiếu route và TCP/ICMP traffic |
| **Network aliases/service names** | Biết tên nào container A có thể resolve đến B |
| **Gateway** | Next hop dùng cho egress/host tùy topology |
| **Internal** | Network có thể được thiết kế chặn egress/ngoại tuyến |
| **IPv6 enabled / IPAM** | IPv4/IPv6 behavior và route |
| **Driver options/policy** | Có isolation, inter-container communication hoặc định tuyến đặc thù |

**Network inspect là ảnh chụp thời điểm đo**. Khi container recreate, endpoint IP, aliases, network ID, publish bindings hoặc labels có thể đổi. Trong incident, lưu container ID/name và thời điểm để phân biệt container cũ và mới.

Nếu một container kết nối nhiều Docker networks, **đừng mặc định default route/gateway và DNS answer sẽ thuộc network được chọn trong suy luận**. Ghi output route thực trong container và network scope của tên được gọi.

## 13. Từ container A ra Internet: kiểm tra DNS trước TCP

Giả sử container **app** cần gọi **https://api.example.test:443/health**. Nếu image có lệnh phù hợp:

~~~bash
docker exec app sh -c 'cat /etc/resolv.conf'
docker exec app sh -c 'getent hosts api.example.test'
docker exec app sh -c 'ip route'
docker exec app sh -c 'curl -v --connect-timeout 5 --max-time 15 https://api.example.test/health'
~~~

Không có **getent**, **ip** hoặc **curl** trong image là một **thiếu công cụ đo**, không phải bằng chứng mạng hỏng. Với image có trình shell nhưng thiếu DNS tools, log ứng dụng có thể cung cấp IP đã resolve; hoặc dùng debug image được phê duyệt cùng network context.

Khi đo:

1. **DNS:** FQDN resolve ra A/AAAA nào, container dùng DNS server nào, có search domains hoặc proxy env vars không?
2. **Route:** default gateway có tồn tại, interface container có địa chỉ và state phù hợp không?
3. **TCP:** connect tới IP:port thực thành công, timeout hay refused?
4. **TLS:** SNI/certificate/trust đúng hay báo alert/mismatch?
5. **HTTP:** status và headers có phải từ upstream mong muốn không?

Nếu DNS đã thành công nhưng TCP connect timeout, **đừng thay resolv.conf** để sửa lỗi TCP chưa được khoanh. Nếu TCP connect thành công và TLS lỗi, kiểm tra URL hostname, SNI, certificate chain/trust và proxy, không quy bridge chỉ vì toàn bộ request thất bại.

### Container DNS resolver 127.0.0.11

Trên **user-defined network** của Docker Engine, container thường có **nameserver 127.0.0.11** để dùng embedded DNS, hỗ trợ phân giải tên container/service trong network và chuyển tiếp truy vấn ngoài theo cấu hình daemon/host. **127.0.0.11 là DNS server trong network namespace container**, không phải IP của DNS public. Nếu file resolv.conf chứa 127.0.0.11, không kết luận “DNS trỏ về loopback sai”.

Không mặc định Docker Desktop, rootless, network mode host, image Windows hoặc network plugin tùy biến đều vận hành y hệt. Với lỗi DNS, kiểm tra network mode/driver và cách Docker chuyển tiếp DNS thực.

## 14. Từ container A đến B cùng mạng: thử service name và container port

Trong ví dụ Compose, cả **app** và **api** tham gia cùng user-defined bridge; API listen port **8080**:

~~~bash
docker exec app sh -c 'getent hosts api'
docker exec app sh -c 'curl -v --connect-timeout 5 --max-time 10 http://api:8080/health'
docker exec api sh -c 'curl -v --connect-timeout 5 --max-time 10 http://127.0.0.1:8080/health'
~~~

Ba câu hỏi khác nhau:

- **app resolve api?** Nếu không, kiểm tra network membership, alias, DNS scope và container DNS.
- **api tự gọi localhost:8080 được?** Nếu không, ưu tiên process/listener/config/app health trong api.
- **api local OK nhưng app→api:8080 lỗi?** Kiểm tra bind **127.0.0.1 vs 0.0.0.0**, destination IP mà DNS trả về, bridge isolation, endpoint IP, firewall và traffic hai phía.

**Đừng thử app→localhost:8080 để kiểm tra api.** Nó thử process trong **app**, không thử api. **Đừng dùng host published port 18080** cho đường app→api nếu không cần vòng qua host/NAT; đường nội bộ theo container port 8080 trực tiếp rõ ràng hơn.

### So DNS name với IP để tách nhóm lỗi

Nếu đã xác minh đúng container IP hiện tại từ inspect và được phép thử:

~~~text
app → http://api:8080/health
app → http://<container-api-ip>:8080/health
~~~

**Đây là hai phép thử khái niệm**, không phải lệnh gõ nguyên dấu ngoặc góc. Nếu dùng **IP** thành công nhưng dùng **name** lỗi, ưu tiên DNS/alias/scope. Nếu cả hai lỗi nhưng api localhost thành công, ưu tiên **bind/interface/policy** hoặc đường container-to-container. Với HTTPS, thử IP trực tiếp có thể làm đổi SNI/certificate validation, nên không dùng kết quả TLS của IP để quy lỗi DNS; hãy giữ URL hostname bằng công cụ hỗ trợ override IP khi cần.

## 15. Từ host đến container: ưu tiên host published port

Nếu **docker port api** cho thấy **8080/tcp → 127.0.0.1:18080**, thử từ **máy thực sự chạy Docker Engine hoặc host Desktop**:

~~~bash
curl -v --connect-timeout 5 --max-time 10 http://127.0.0.1:18080/health
~~~

Từ host, **localhost:18080** là binding host published port; **localhost:8080** chỉ có ý nghĩa nếu một process trên host thật sự listen 8080 hoặc forwarding khác được cấu hình. Hai cổng này không tự tương đương.

Nếu host không vào được 18080:

1. Kiểm tra container đang chạy, **docker port api** và đúng Docker context.
2. Kiểm tra api có listener **0.0.0.0:8080** trong container, app local health.
3. Kiểm tra port binding host: đúng IP/port/protocol hay chưa.
4. Kiểm tra host firewall, Docker-managed NAT/proxy, Docker Desktop VM forwarding.
5. Đối chiếu SYN/RST và logs nếu cần; không vội **docker restart**.

**Host trên Linux Engine có thể truy cập container IP trực tiếp trong vài topology**, nhưng cách này khác với published port, không portable trên Desktop và có thể vượt qua đường kiểm thử người dùng. Khi mục tiêu là “host published port có hoạt động không?”, phải kiểm tra **host address:published port**, không thay bằng private container IP rồi tuyên bố route vào đã tốt.

## 16. Từ máy khác vào Docker host: host bind address quyết định

Hai cấu hình:

~~~text
Case A: -p 127.0.0.1:18080:8080
  Docker host curl 127.0.0.1:18080: có thể thành công
  Remote client curl 192.0.2.10:18080: không nên kỳ vọng vào được

Case B: -p 18080:8080
  Docker host curl 127.0.0.1:18080: có thể thành công
  Remote client curl 192.0.2.10:18080: có thể thành công nếu policy cho phép
~~~

**Case B có thể mặc định bind mọi host interfaces (0.0.0.0/:: tùy settings)**, làm tăng bề mặt truy cập. Docker và các cấu hình phiên bản/daemon gateway mode có ngoại lệ; **kiểm tra output docker port/inspect và phép thử nguồn từ xa**, không dựa tuyệt đối vào cú pháp.

**Cảnh báo:** trên các phiên bản Docker Engine cũ từng có trường hợp port publish tới 127.0.0.1 vẫn bị máy cùng L2 tiếp cận trong một số điều kiện; không dùng localhost binding đơn lẻ làm chính sách bảo mật duy nhất. Cần kiểm tra Docker version, host firewall/network policy và hành vi thực của nền tảng.

Không tự đổi publish từ **127.0.0.1:18080** sang **0.0.0.0:18080** để thử; đó là thay đổi phạm vi exposure có thể mở API ra LAN/Internet. Nếu thiết kế yêu cầu public endpoint, cần phê duyệt và rule tối thiểu.

## 17. Từ container đến dịch vụ chạy trên host

Đây là chiều hoàn toàn khác **host→container**. Một backend trên máy host có thể listen **127.0.0.1:9000**, cho phép lệnh chạy trên host truy cập, nhưng container bridge gọi **127.0.0.1:9000** chỉ đến **container đó**, không tới host.

### Trên Docker Desktop

Nhiều cấu hình cung cấp tên **host.docker.internal** từ container để truy cập host. Ví dụ về mặt khái niệm:

~~~bash
docker exec app sh -c 'getent hosts host.docker.internal'
docker exec app sh -c 'curl -v --connect-timeout 5 --max-time 10 http://host.docker.internal:9000/health'
~~~

**Phân giải tên thành công chưa chứng minh host service có thể nhận kết nối.** Host process phải bind IP/interface phù hợp với đường host gateway/forwarding, firewall phải cho nguồn container/VM. Nếu chỉ bind host **127.0.0.1:9000**, cách container truy cập phụ thuộc nền tảng Desktop forwarding cụ thể; **không mặc định mọi nền tảng đều proxy loopback host tự động**.

### Trên Linux Engine

Tên host.docker.internal **không luôn được thêm mặc định**. Với Docker Engine tương thích, có thể cấu hình ánh xạ theo **host-gateway** lúc tạo container, ví dụ minh họa:

~~~text
--add-host=host.docker.internal:host-gateway
~~~

Đây là **cấu hình tạo container**, không phải lệnh cần chạy lên workload hiện hữu. Với Compose có cơ chế extra_hosts tương ứng nếu thiết kế hỗ trợ. Khi sử dụng, phải xem IP thực được trả về, network gateway và rootless/remote-daemon topology. **host-gateway không bảo đảm truy cập dịch vụ chỉ listen 127.0.0.1 trên host Linux**; host service thường cần bind một địa chỉ mà container route tới được, có firewall rule đúng scope.

Không lấy **172.17.0.1** làm “IP host luôn đúng”: subnet/gateway có thể khác, nhiều networks dùng gateway khác, Desktop/VM, rootless và custom IPAM có topology khác.

## 18. So sánh từng phép thử theo hướng, không chỉ theo port

| Phép thử | Kết quả nếu giả sử API listen 0.0.0.0:8080, published 127.0.0.1:18080 | Điều chứng minh |
| --- | --- | --- |
| **api→127.0.0.1:8080** | Thường thành công | App local listener khỏe trong api |
| **app→api:8080** | Thường thành công nếu chung network | Service DNS và đường container-to-container |
| **app→127.0.0.1:8080** | Thường thất bại nếu app không listen | Không nói gì về api |
| **host→127.0.0.1:18080** | Thường thành công | Host port publication/forwarding có hoạt động |
| **host→127.0.0.1:8080** | Không bảo đảm | Host có listener/forwarding khác không |
| **remote→hostLAN:18080** | Không mong đợi với loopback bind | Host bind scope từ nguồn remote |
| **app→host.docker.internal:9000** | Phụ thuộc host service và platform | Đường container→host, không phải app→api |
| **host→containerIP:8080** | Linux native có thể, Desktop không portable | Route tới private container IP, khác host published path |

**Các kết quả là kỳ vọng trong một giả định cụ thể, không phải bằng chứng hiện trạng.** Khi đường nào thất bại, hãy ghi actual name resolution, source/destination IP:port, connection error, latency và logs ngay tại phép thử đó.

## 19. Cách hiểu “connection refused” và “timeout” theo nguồn

| Triệu chứng | Các ứng viên đáng kiểm tra | Chứng cứ kế tiếp |
| --- | --- | --- |
| **Name not resolved** trong app→api | Khác network, sai alias, embedded DNS | docker network inspect, resolv.conf, DNS answer |
| **Connection refused** tới api:8080 | Sai port, api chỉ listen loopback, process chưa chạy, active reject | api listener, SYN/RST, app logs |
| **Timeout** app→api | Policy/isolation/route/packet drop, chiều về | IP route, capture hai phía, firewall |
| **Host localhost:18080 refused** | Port chưa publish, mapping sai, proxy/forwarder không chạy, backend không listen | docker port, app listener, host capture |
| **Remote hostIP:18080 timeout; host localhost OK** | Loopback-only bind, host firewall, network ACL, route | docker port bind, remote SYN, host firewall |
| **Container→Internet DNS OK, TCP timeout** | Egress firewall/NAT/route/VPN/proxy, destination down | route, NAT counters, SYN/ACK, path evidence |
| **TCP connect OK, TLS error** | SNI/SAN/CA/trust, intercepted TLS, app TLS config | TLS output, cert thật, proxy logs |
| **HTTP 502/503 sau TCP OK** | Reverse proxy upstream/backend lỗi | Upstream logs, request ID, container health |

**Refused không bảo đảm RST do app đích gửi**; firewall/proxy cũng có thể reject. **Timeout không đồng nghĩa DNS** nếu resolve đã thành công. **Một container healthy** cũng không đồng nghĩa kết nối giữa hai containers hoặc host published path hoạt động.

## 20. So sánh có kiểm soát và ghi ma trận

Mẫu đo:

~~~text
Timestamp UTC: 2026-12-08T10:00:00Z (minh họa)
Docker context / Engine/Desktop/OS:
Container app ID, api ID, network mode / common network:
Expected API listen: 0.0.0.0:8080 trong container api
Published mapping: 127.0.0.1:18080 -> api:8080/tcp
Per-source tests:
  A api → 127.0.0.1:8080      DNS N/A | TCP ? | HTTP ?
  B app → api:8080            DNS ?   | TCP ? | HTTP ?
  C host → 127.0.0.1:18080    DNS N/A | TCP ? | HTTP ?
  D remote → hostIP:18080     DNS N/A | TCP ? | HTTP ?
  E app → host gateway:9000   DNS ?   | TCP ? | HTTP ?
  F app → externalFQDN:443    DNS ?   | TCP ? | TLS ? | HTTP ?
For failures: actual IP, port, route, error, timeout, counters
~~~

Khi so, giữ **cùng API path, method, source network, thời gian và trạng thái app** trong phạm vi có thể. Nếu một test dùng HTTPS trong khi test khác HTTP, hoặc một test đi qua proxy còn test khác đi trực tiếp, sự khác biệt không chứng minh lỗi Docker network.

## 21. Đọc route, socket và IP bên trong đúng container

Chỉ chạy nếu image có công cụ:

~~~bash
docker exec app sh -c 'ip -br address; ip route; ip -6 route'
docker exec api sh -c 'ip -br address; ip route; ss -lnt'
docker exec api sh -c 'curl -v --connect-timeout 5 --max-time 10 http://127.0.0.1:8080/health'
~~~

Nếu không có **ss**, kiểm tra **/proc/net/tcp** có thể hỗ trợ nhưng dữ liệu dạng hex và parser cần hiểu chính xác network namespace/socket; ưu tiên app logs, Docker inspect hoặc debug tool có quyền rõ ràng. Không tự cài **net-tools** vào image production chỉ để chạy netstat.

Khi đọc **ip route**:

- Container bridge thường có local connected route đến subnet và default route qua gateway phù hợp.
- Các container cùng subnet bridge thường gửi trực tiếp qua virtual interface/bridge, không cần phải đi qua host published port.
- Nếu route đến IP nội bộ container B không thuộc interface/source dự kiến, kiểm tra attachment nhiều networks và routing.
- Network được cấu hình **internal** có thể hạn chế default egress; đó có thể là thiết kế bảo mật đúng, không phải lỗi.
- Nếu container sử dụng **network_mode: host/none/container:...** hoặc plugin, những giả định bridge bình thường có thể sai.

**Socket listener ở container api** là bằng chứng khác với **port publication trên host**. Hai dữ liệu cần ghép nhưng không thay thế nhau. Một container không có **ss** không đồng nghĩa process không listen; **ss** chạy trong namespace nào mới quan trọng.

## 22. Host socket không phải lúc nào cũng hiện published port

Trên Linux Engine, có thể đọc:

~~~bash
ss -lntp
docker port api
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

**Cạm bẫy:** Docker published port có thể được thực hiện bằng **NAT/firewall forwarding** mà không tồn tại một user-space process LISTEN đúng host port theo cách **ss -lntp** hiển thị. Một số cấu hình sử dụng **docker-proxy/userland proxy** và có listener thấy được; cấu hình khác không.

Vì thế:

1. **docker port/inspect** cho biết Docker có khai báo mapping nào.
2. **ss** cho biết host sockets mà công cụ quan sát được; không đại diện tất cả luật DNAT.
3. Phép **TCP/HTTP test từ host** xác minh đường publication đến app.
4. **Remote test** xác minh host binding/firewall/routing từ nguồn bị lỗi.
5. Capture và firewall counters phân biệt gói nào vào host, được forward qua container và có phản hồi không.

**Đừng kết luận “Docker không mở port” chỉ vì ss trên host không thấy 18080**, nếu Docker-managed DNAT đang phục vụ lưu lượng. Ngược lại, một process LISTEN host port 18080 cũng chưa bảo đảm nó là Docker API: xác định owner và NAT mapping.

## 23. Bridge/NAT/firewall: nơi đường gói có thể đổi

~~~text
Remote client: 198.51.100.25:53120 → 192.0.2.10:18080
                    |
             Docker host/NAT
                    |
                    v
Container api: <container-ip>:8080
                    |
             API response path
                    |
                    v
Remote client nhận TCP/HTTP response
~~~

Với một published port trên Linux Engine bridge NAT điển hình, packet ở **host ingress** có destination hostIP:hostPort, còn packet ở **container-side** có thể mang destination containerIP:containerPort. Source IP cũng có thể thay tùy SNAT/hairpin/proxy; **không ghép PCAP hai phía chỉ bằng cùng 5-tuple nguyên vẹn**.

Những lớp cần phân biệt:

| Lớp | Vấn đề có thể | Cách đo |
| --- | --- | --- |
| Host ingress | SYN chưa đến host | Capture host NIC, route/LB/firewall phía trước |
| Docker published mapping | Host port/IP sai, forward không đúng | docker port, inspect, NAT rules/counters |
| Bridge/veth | Frame không đến endpoint container | Capture gần host bridge/veth hoặc trong namespace |
| Container listener | App chỉ bind loopback/sai port | ss trong container, app logs |
| Return path | SYN-ACK/response không về client | Capture hai chiều, conntrack, NAT state |
| L7 reverse proxy | TCP frontend OK nhưng upstream lỗi | Proxy logs, request ID, backend listener |

**Docker có thể thay đổi firewall chains và NAT rules.** Trên Linux, công cụ/chuỗi cụ thể phụ thuộc iptables hoặc nftables backend, bản Docker, rootless, network driver và phân phối Linux. Trong triển khai dùng **iptables backend**, **DOCKER-USER** thường là nơi chính sách quản trị lọc forwarded traffic, nhưng **không coi chuỗi này áp dụng cho mọi chế độ Docker hay host INPUT**. Nếu dùng nftables backend, cấu trúc hook/chains có thể khác.

Để **đọc có giới hạn** trên host Linux khi được cấp quyền:

~~~bash
sudo iptables -t nat -S
sudo iptables -S
sudo nft list ruleset
~~~

Các lệnh có thể in rất nhiều rule và thông tin hệ thống nhạy cảm; chọn tool phù hợp backend và **không dump toàn bộ trong ticket**. Chỉ dùng khi thực sự cần. **Không chạy iptables -F, nft flush ruleset hoặc tắt firewall** để “thử cho thông”.

## 24. Kiểm tra DNS nội bộ container và DNS Internet là hai bài toán

| Phép thử | Ai trả lời? | Nếu thất bại cần điều tra |
| --- | --- | --- |
| **app → resolve api** | Docker network-scoped DNS hoặc DNS theo cấu hình | Cùng network, aliases, DNS socket, service tồn tại |
| **app → resolve api.example.test** | DNS upstream/forwarding theo daemon/container config | Resolver, cache, VPN DNS, proxy/DoH, upstream reachability |
| **host → resolve api** | Host OS DNS | Thường không có Docker service DNS, không mặc định là lỗi |
| **host → resolve api.example.test** | Host DNS resolver | Không thay thế kết quả container resolver |
| **app → resolve host.docker.internal** | Tính năng/config platform | Docker Desktop vs Linux Engine, extra_hosts |

Một ví dụ khó hiểu:

~~~text
Trong container app: getent hosts api → 172.x.y.z
Trên host Linux:  getent hosts api → không tìm thấy
app → api:8080 → HTTP 200
~~~

Điều này **có thể hoàn toàn bình thường**: Docker embedded DNS trong user-defined network phục vụ service name trong container, không xuất bản tên ấy ra DNS của host OS.

Ngược lại:

~~~text
Trong container app: api.example.test resolve OK
app → api.example.test:443 timeout
~~~

Đó là **lỗi sau name resolution** hoặc route/tunnel/policy/service, không tự được giải quyết bằng việc đổi DNS server. Cần biết IP A/AAAA nào đang được thử và xác định TCP path.

## 25. Proxy môi trường và TLS làm phép thử khác hướng

Container có thể thừa hưởng **HTTP_PROXY, HTTPS_PROXY, NO_PROXY** hoặc cấu hình proxy riêng của app. Khi gọi **api:8080**, một HTTP client có thể đưa request qua proxy nếu NO_PROXY chưa bao gồm tên nội bộ; trong khi **curl từ host** không dùng proxy ấy.

Những điều cần ghi:

- URL thực, scheme **http/https**, hostname và port.
- Client có dùng HTTP proxy, CONNECT, SOCKS hoặc egress gateway hay không.
- **NO_PROXY** có bao phủ tên container, domain/port liên quan không; cách parsing NO_PROXY khác theo client library.
- DNS được resolve tại client hay proxy; HTTP proxy có thể quyết định việc resolve remote name.
- TLS hostname/SNI, certificate thực, CA trust trong container image và trên host.

**Không in nguyên toàn bộ environment của container ra log công khai**: các biến có thể chứa credentials. Nếu xem cấu hình proxy, chỉ trích tên biến/giá trị đã được phép và che bí mật.

Ví dụ:

~~~text
Host curl http://127.0.0.1:18080/health → 200
app curl http://api:8080/health → proxy trả 502
app có HTTPS_PROXY/HTTP_PROXY và NO_PROXY thiếu api
~~~

Cơ chế ứng viên ở đây là **HTTP client đang định tuyến qua proxy khác**; không phải Docker bridge tự đánh rơi packet. Xác minh request có thực sự đến proxy và app chưa, trước khi sửa cấu hình.

## 26. IPv4/IPv6 và dual stack: đừng chỉ thử một family

Một container có thể có IPv4 ở user-defined bridge nhưng không có IPv6, hoặc network được bật IPv6 theo IPAM. Một FQDN công cộng có cả A và AAAA; runtime sẽ thử IPv6/IPv4 theo OS/library/Happy Eyeballs và policy.

Nếu image/curl hỗ trợ và được phép:

~~~bash
docker exec app sh -c 'curl -4 -v --connect-timeout 5 --max-time 10 https://api.example.test/health'
docker exec app sh -c 'curl -6 -v --connect-timeout 5 --max-time 10 https://api.example.test/health'
~~~

Kết quả:

- **-4 thành công, -6 không tìm được route**: cần kiểm tra IPv6 network/route/daemon support, không tự quy lỗi TLS.
- **IPv6 TCP thành công nhưng TLS hostname mismatch**: TLS endpoint/cert/SNI khác, không phải lỗi IPv6 ND tự thân.
- **Chỉ DNS AAAA trả, container không có IPv6 egress**: resolver/client fallback policy có thể gây timeout; xem actual IP/client behavior.
- **api chỉ listen IPv4 0.0.0.0:8080**, container B thử IPv6 alias: cần phân biệt DNS answer, listener IPv6 và routing.

**Không tự xóa AAAA, tắt IPv6 hoặc bật IPv6 bridge** để che triệu chứng. Quyết định theo thiết kế dual-stack, DNS policy, firewall và bảo mật.

## 27. MTU, tunnel, VPN: kết nối nhỏ OK nhưng tải lớn treo

Một service có thể trả health GET nhỏ thành công qua container bridge/overlay, nhưng request body lớn treo do **Path MTU Discovery** hoặc tunnel overhead (VPN, VXLAN, WireGuard...). Các dấu hiệu:

~~~text
app → api:8080/health (response nhỏ): HTTP 200
app → api:8080/download (response lớn): timeout
TCP handshake hoàn tất, retransmissions cùng byte range
Interface/tunnel MTU hoặc ICMP PTB bị lọc theo đường
~~~

Không kết luận “Docker DNS ngẫu nhiên hỏng” nếu DNS đã resolve, TCP established và chỉ payload lớn bị ảnh hưởng. Cần so **IP path/MTU**, TCP MSS, IP DF/ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big, packet capture tại tunnel ingress/egress.

**Docker bridge MTU và underlay/tunnel MTU có thể khác**. Nếu cần thay MTU của network, veth, daemon hoặc MSS clamp, phải có owner, kiểm tra mọi workload chung network, change approval và rollback. Giảm MTU tùy tiện có thể sửa một path nhưng làm giảm hiệu năng/ảnh hưởng traffic khác.

## 28. Healthcheck, container status và khả năng phục vụ thật

**docker ps** báo **Up** nghĩa process/container vẫn chạy. **Healthy** là kết quả một phép healthcheck được cấu hình—nó có thể chỉ thử localhost hoặc không bao trùm DNS/port forwarding từ nguồn người dùng.

Đọc trạng thái có chọn lọc:

~~~bash
docker ps --filter name=api
docker inspect --format '{{.State.Status}}' api
docker inspect --format '{{.State.Health.Status}}' api
docker logs --tail 100 api
~~~

Trường **State.Health.Status** có thể không tồn tại nếu không định nghĩa healthcheck; công cụ có thể trả giá trị trống/lỗi định dạng tùy trường hợp. Logs có thể chứa tokens và dữ liệu cá nhân; chỉ thu phần liên quan, hạn chế chia sẻ.

Một healthcheck chạy **curl localhost:8080** từ api có thể PASS ngay cả khi process **chỉ bind 127.0.0.1**, khiến **app→api:8080 thất bại**. Do đó cần kiểm tra từ **góc nhìn consumer** bằng service DNS/container IP nếu đó là SLO thực.

Với Docker Compose **depends_on**, thứ tự tạo/khởi động container không tự bảo đảm dịch vụ bên kia sẵn sàng phục vụ request; tùy Compose configuration có thể chờ health conditions, nhưng việc service Running/Healthy vẫn chưa thay thế thử TCP/HTTP end-to-end.

## 29. Tình huống A — Container app gọi localhost thay vì container api

**Bối cảnh:** app và api cùng mạng Compose **lab-net**; api listen 0.0.0.0:8080 và api localhost health thành công. Nhưng app cấu hình:

~~~text
API_URL=http://127.0.0.1:8080
app log: connect ECONNREFUSED 127.0.0.1:8080
~~~

**Cơ chế trực tiếp:** app kết nối **loopback của chính app**, không phải của api. Docker DNS, bridge và firewall chưa phải thủ phạm. Kiểm tra **app→http://api:8080/health** từ đúng namespace và đối chiếu logs.

**Khắc phục theo thiết kế:** dùng service name/network alias và container port, ví dụ **http://api:8080**; cập nhật cấu hình qua change procedure, không tạo published host port chỉ để cho hai services nội bộ nói chuyện.

## 30. Tình huống B — Cùng host nhưng hai container ở hai bridges

**Bối cảnh:** Docker host chứa app và api, nhưng:

~~~text
app NetworkSettings.Networks: frontend-net
api NetworkSettings.Networks: backend-net
Không có Docker network chung
app getent hosts api: not found
api curl localhost:8080: HTTP 200
~~~

**Nhận định:** không có căn cứ kỳ vọng DNS **api** trong app vì Docker network membership không chung. Việc cả hai container cùng daemon không tạo service DNS cross-network tự động. Có thể kiến trúc **cố ý tách frontend/backend**: app cần qua reverse proxy hoặc network được phép, không mặc định phải gắn cả hai container vào mọi network.

**Khắc phục nếu được phê duyệt:** thay Compose network attachments hoặc đặt điểm proxy được thiết kế; không chạy **docker network connect** tùy tiện vì mở thêm reachability ngang.

## 31. Tình huống C — Legacy default bridge không phân giải tên như Compose

**Bối cảnh:** hai container cùng default **bridge**; chúng ping/curl container IP được khi được phép, nhưng **getent hosts api** thất bại.

**Giải thích:** default bridge không có cùng cơ chế automatic name resolution bằng container aliases như user-defined bridge trong triển khai Docker phổ biến. Một số legacy link/hosts-file behavior có ngoại lệ, nhưng **đừng lấy kết quả của Docker Compose user-defined network làm kỳ vọng cho default bridge**.

**Bước tiếp:** xem docker network inspect bridge, inspect endpoints, /etc/resolv.conf và cấu hình alias; nếu thiết kế yêu cầu service discovery, dùng user-defined network theo chính sách, không hardcode IP container động.

## 32. Tình huống D — App chỉ bind 127.0.0.1, Docker publish vẫn không tới

**Bối cảnh:** API trong container api nghe trên **127.0.0.1:8080**:

~~~text
api → localhost:8080/health: HTTP 200
app → api:8080/health: Connection refused
host → 127.0.0.1:18080/health: Connection refused hoặc timeout
docker port api: 8080/tcp -> 127.0.0.1:18080
~~~

**Cơ chế trực tiếp:** publish host port và DNS nội bộ đều có thể đúng, nhưng API không listen trên container bridge IP. Chỉ healthcheck nội bộ **localhost** không đủ kiểm chứng.

**Khắc phục có điều kiện:** cấu hình app listen **0.0.0.0:8080** trong namespace api hoặc interface cụ thể theo thiết kế, giữ host publish chỉ trên loopback nếu mục tiêu không public. Không đổi host binding sang 0.0.0.0 để “sửa” listener trong container.

## 33. Tình huống E — Host vào được, remote không vào được vì publish loopback

**Bối cảnh:** API listen bình thường, docker port api báo **127.0.0.1:18080**:

~~~text
api localhost:8080      HTTP 200
app api:8080            HTTP 200
Docker host localhost:18080    HTTP 200
Remote 192.0.2.10:18080       timeout/refused
~~~

**Kết luận đúng:** host port được publish với **loopback bind** nên remote client không nên kỳ vọng truy cập qua host LAN IP trong cấu hình thông thường. Đây có thể là chủ đích bảo mật, không phải incident.

Nếu nhu cầu thực là public endpoint, cần thiết kế **reverse proxy / load balancer / published binding / firewall** có phê duyệt. Không đổi thành -p 18080:8080 trên máy production mà chưa đánh giá exposure.

## 34. Tình huống F — Docker Desktop host không truy cập container IP

**Bối cảnh:** laptop Windows/macOS dùng Docker Desktop; trong app **api:8080** hoạt động, host **localhost:18080** hoạt động, nhưng host ping/curl **private container IP** thất bại.

**Nhận định:** không có bằng chứng bridge Docker hỏng. Network Linux containers có thể nằm trong VM/backend riêng, và host Desktop truy cập bằng published ports/forwarding. **Host không route được container IP trực tiếp có thể là behavior bình thường**.

Không tạo route tĩnh tới subnet 172.x trên host chỉ để sửa phép thử không được thiết kế; có thể xung đột VPN/subnets. Dùng đúng published host endpoint để kiểm chứng host→container.

## 35. Tình huống G — Container không thể dùng localhost để gọi host service

**Bối cảnh:** máy Linux host có app quản trị listen **127.0.0.1:9000**, lệnh trên host gọi localhost:9000 thành công; từ container:

~~~text
app → http://127.0.0.1:9000: refused
app → host.docker.internal:9000: name not resolved hoặc refused
~~~

**Phân tích:** 127.0.0.1 trong app trỏ app, không trỏ host. Trên Linux Engine tên host.docker.internal có thể chưa được cấu hình; nếu đã resolve qua host-gateway nhưng host service chỉ listen **127.0.0.1**, Docker bridge route có thể vẫn không tiếp cận được.

**Kiểm chứng:** DNS answer, ip route, host bind **127.0.0.1 vs host gateway IP**, firewall và logs. Nếu cần truy cập thật từ container, thiết kế host service bind trên interface có kiểm soát hoặc dùng proxy/socket endpoint được phê duyệt. Không mở một cổng quản trị trên 0.0.0.0 chỉ để vượt lỗi.

## 36. Tình huống H — app→api bị HTTP proxy đưa ra ngoài

**Bối cảnh:** container app có HTTP_PROXY trỏ tới proxy doanh nghiệp, NO_PROXY thiếu tên **api**, app gọi **http://api:8080** nhận HTTP 502; API local và app→api direct path có bằng chứng tốt trong phép thử dùng HTTP client khác.

**Giả thuyết:** HTTP client chuyển request qua proxy, nơi không resolve được tên nội bộ Docker hoặc không có route vào bridge. Không quy “Docker DNS lỗi” chỉ vì app nhận 502.

**Bằng chứng cần:** proxy access log, app effective proxy config, request ID, actual remote socket destination. Nếu đúng, chỉnh NO_PROXY/application egress policy theo chuẩn và kiểm tra lại. Không log token proxy hoặc toàn bộ environment chứa bí mật.

## 37. Tình huống I — Host published port đúng nhưng firewall/ngõ vào chặn

**Bối cảnh:** API listen 0.0.0.0:8080, docker port api báo **0.0.0.0:18080**, host gọi localhost:18080 thành công. Remote client timeout.

**Các khả năng:** host firewall/forwarding policy, cloud security group, upstream ACL/LB, route chiều về, VPN, Docker NAT hoặc capture miss. **0.0.0.0 binding không hề bảo đảm Internet có thể truy cập**.

**Khoanh vùng:** capture **SYN ở remote client**, **SYN trên host ingress**, **packet forward tới api** và **SYN-ACK chiều về** theo IP/port trước-sau NAT; đối chiếu rule counters theo đúng time/flow. Không kết luận host firewall DROP nếu SYN chưa đến host.

## 38. Tình huống J — API Healthy nhưng consumer vẫn timeout

**Bối cảnh:** api có healthcheck nội bộ gọi **localhost:8080/health**, docker ps báo **healthy**; app gọi api:8080 timeout vì một ACL giữa endpoints hoặc route/scope network sai.

**Nhận định:** healthcheck đo **container-local app readiness**, không đo consumer path. Cần thêm phép thử **app→api:8080** từ đúng source, đối chiếu network membership, DNS answer, container listener và packet path.

**Không sửa** bằng cách xóa healthcheck hoặc restart api để chuyển trạng thái “healthy”. Sửa endpoint reachability/ACL theo thiết kế, rồi giữ cả healthcheck local và phép đo integration path.

## 39. Tình huống K — Container resolve được Internet nhưng không ra TCP/443

**Bối cảnh:** từ host, HTTPS tới api.example.test thành công. Trong app:

~~~text
getent hosts api.example.test: trả IP
curl https://api.example.test/health: connect timeout
app→api:8080 nội bộ: HTTP 200
~~~

**Bằng chứng:** Docker DNS/đường container nội bộ đang hoạt động ít nhất cho những phép thử này. Lỗi nằm trên đường **container egress** hoặc đích TCP/443; ứng viên gồm default route, masquerade/SNAT, egress firewall, Docker network **internal**, proxy/VPN, asymmetric return path hoặc destination filter.

**Cần kiểm tra:** route từ app, network inspect internal/driver/gateway, host uplink/NAT, actual IP:port, SYN/ACK trước-sau egress NAT, proxy logs và app error. Không đổi nameserver để sửa TCP timeout sau khi đã resolve thành công.

## 40. Tình huống L — DNS nội bộ tốt, tải lớn qua tunnel bị treo

**Bối cảnh:** app→api:8080 trả GET /health 200 ngay, nhưng tải file lớn qua một overlay/tunnel thường treo. Wireshark thấy TCP retransmission cùng byte range; link/tunnel có MTU nhỏ hơn packet mà sender dự kiến.

**Giả thuyết mạnh:** Path MTU/ICMP PTB bị lọc, encapsulation overhead hoặc một phần đường thực mất packet lớn. Một số mạng Docker overlay thêm header khiến effective MTU giảm; nhưng không suy chỉ từ kích thước file HTTP.

**Đối chứng:** cùng endpoint với body nhỏ/lớn, TCP MSS, DF/PTB counters, capture tại namespace container, VTEP/tunnel/host uplink và firewall. Nếu chứng minh PMTU black hole, lên kế hoạch điều chỉnh đúng network/tunnel MTU hoặc ICMP policy có phê duyệt; không tự thay mtu mọi bridge.

## 41. Tình huống M — Chỉ IPv6 API bên ngoài thất bại

**Bối cảnh:** trong app, curl -4 tới api.example.test thành công, curl -6 báo “Network is unreachable”. DNS AAAA tồn tại, nhưng Docker network chỉ có IPv4 route.

**Cơ chế trực tiếp:** thiếu IPv6 path theo ngữ cảnh container đang thử, không phải lỗi chứng thư hay port 443 của server. Kiểm tra daemon/network IPv6 support, default IPv6 route, platform/egress policy và client fallback; so kết quả trên host để xác định sự khác biệt.

**Không sửa** bằng cách loại AAAA khỏi DNS toàn hệ thống nếu dịch vụ cần dual-stack; cũng không bật IPv6 cho mọi network khi chưa hiểu firewall, ND và quản lý địa chỉ.

## 42. Tình huống N — Public TCP thành công nhưng reverse proxy trả 502

**Bối cảnh:** remote client kết nối **host:443**, proxy container trả HTTP 502; backend api nằm trong container khác, không cùng network hoặc chỉ listen 127.0.0.1:8080.

**Nhận định:** host published port :443 và TLS frontend **có thể đã hoạt động**, trong khi **proxy→api** thất bại. Đừng đổi firewall public :443 nếu TCP/TLS frontend đang tốt.

**Cần đo:** proxy listener, upstream name/port, network membership, DNS answer trong proxy, app bind trong api, proxy/backend logs theo request ID, TCP connect và response status tại từng chặng. Nếu proxy dùng một HTTP client qua proxy env, kiểm tra NO_PROXY.

## 43. Tình huống O — Rootless Docker làm host route/NAT khác mong đợi

**Bối cảnh:** triển khai chạy Docker **rootless**. Người vận hành cố tìm thông tin Docker bridge/veth/iptables trong network namespace host như với rootful Engine, nhưng đường publish/egress thực sử dụng các thành phần user-mode networking hoặc forwarding.

**Kết luận thận trọng:** công cụ/namespace được chọn có thể không quan sát được datapath thật của rootless Docker; không tự coi các chains rootful vắng mặt là “Docker không NAT”. Ghi Docker info/context, rootless mode và runtime networking backend, rồi so host published binding với phép TCP test.

Không chuyển sang rootful hay mở đặc quyền container để kiểm chứng khi chưa được phê duyệt; tác động bảo mật lớn hơn lỗi đang điều tra.

## 44. Tình huống P — Hai container trên hai Docker hosts

**Bối cảnh:** hai Docker hosts đều có một user-defined bridge tên **lab-net**. app trên host H1 cố resolve **api** thuộc network cùng tên ở host H2 nhưng không có kết quả.

**Giải thích:** **tên bridge network giống nhau trên hai Docker daemons không làm chúng thành một broadcast domain hoặc một service DNS chung**. Bridge local thường có phạm vi trên một host. Muốn cross-host networking cần kiến trúc cụ thể như routable IP + published ports, reverse proxy/service discovery, Docker Swarm overlay hoặc plugin/fabric được quản trị.

Nếu dịch vụ thực thuộc **overlay/Swarm**, phải xác định service DNS/VIP/task routing, overlay VNI/VTEP, node membership và firewall ports theo thiết kế. **Không mở tất cả overlay control/data ports** chỉ để “cho ping được”, vì còn phân vùng bảo mật và yêu cầu mã hóa.

## 45. Những ngộ nhận cần tránh

| Nhận định vội | Cách hiểu và kiểm tra đúng |
| --- | --- |
| “localhost trong app là localhost của host.” | 127.0.0.1 thuộc network namespace đang thực thi |
| “Hai container cùng Docker host chắc gọi tên nhau được.” | Kiểm tra có chung user-defined network/alias hay không |
| “Compose port 18080:8080 nghĩa app gọi api:18080.” | Nội bộ gọi **api:8080**, host gọi **hostIP:18080** |
| “EXPOSE 8080 là đã publish host port.” | EXPOSE là metadata; dùng ports/-p hoặc proxy theo thiết kế |
| “docker ps Up nghĩa endpoint được truy cập từ mọi nơi.” | Up chỉ xác nhận container process còn chạy |
| “Healthy chứng minh consumer→service OK.” | Healthcheck có thể chỉ chạy ở localhost trong service |
| “Không thấy docker-proxy trong ss thì không có publish.” | Port có thể thực hiện bằng DNAT không cần listener host |
| “Docker Desktop host phải ping được container IP.” | Private bridge nằm trong VM/backend, không portable |
| “Docker bridge luôn là 172.17.0.1.” | Gateway/IPAM tùy network, driver, rootless/Desktop |
| “Docker DNS 127.0.0.11 là DNS cấu hình sai.” | Embedded DNS trong container user-defined network có thể hợp lệ |
| “Docker host phải resolve service name api.” | Service-name DNS có scope trong Docker network |
| “Không có published port thì hai container không thể giao tiếp.” | Container cùng network dùng container port trực tiếp |
| “-p 18080:8080 bảo đảm app listen trong container.” | Docker mapping khác process socket bind |
| “Publish 0.0.0.0 là lựa chọn chỉ để thử.” | Có thể tăng exposure; phải có phê duyệt/security rule |
| “Một TCP/443 request thành công chứng minh TLS/HTTP tốt.” | Xác minh SNI/cert/Host/status và backend |
| “DNS resolve OK nghĩa đường TCP chắc tốt.” | Egress NAT, route, firewall, backend còn có thể lỗi |
| “Host curl OK nghĩa client ngoài mạng cũng OK.” | Binding, ACL, NAT, route và source khác |
| “Chỉ IPv6 lỗi thì nên tắt IPv6.” | Kiểm tra family, route, firewall và fallback theo thiết kế |
| “Container có HTTP_PROXY thì mọi lệnh đều đi direct.” | Proxy env và NO_PROXY có thể thay đường request |
| “Mọi Docker firewall đều dùng cùng DOCKER-USER chain.” | Backend/driver/rootless/Desktop có khác biệt |
| “Hai bridge trùng tên ở hai hosts là cùng mạng.” | Local bridges thuộc từng daemon; cần cross-host design |
| “Cứ docker network prune/restart thì hết lỗi.” | Có thể xóa network, ngắt workload và mất chứng cứ |

## 46. Quy trình quyết định chẩn đoán ba góc nhìn

~~~mermaid
flowchart TD
    A["Container / host / client không gọi được service"] --> B["Ghi source namespace, destination FQDN/IP:port, TCP/UDP"]
    B --> C["Đọc Docker context, network mode, membership, publish"]
    C --> D["Thử từ chính service: localhost:containerPort"]
    D --> E{"Service local OK?"}
    E -->|Không| F["App process, bind IP, port, startup logs"]
    E -->|Có| G["Thử consumer container → serviceName:containerPort"]
    G --> H{"Consumer nội bộ OK?"}
    H -->|Không| I["DNS alias, shared network, route, bind, firewall"]
    H -->|Có| J["Thử host → hostBind:publishedPort"]
    J --> K{"Host publication OK?"}
    K -->|Không| L["docker port, Docker forwarding/NAT, host policy"]
    K -->|Có| M["Thử remote → hostIP:publishedPort nếu thiết kế cho phép"]
    M --> N{"Remote OK?"}
    N -->|Không| O["Host bind, source ACL/firewall, LB/NAT và return path"]
    N -->|Có| P["So TLS/HTTP/gRPC, body size, latency, logs"]
    F --> Q["Đối chiếu bằng chứng/timeline và root cause"]
    I --> Q
    L --> Q
    O --> Q
    P --> Q
    Q --> R["Mitigation có phê duyệt, rollback, nghiệm thu"]
~~~

**Lưu ý:** flow trên là mô hình cho một API container vừa có consumer container vừa có host publish. Nếu hệ thống **không cần publish** hoặc không cho remote truy cập, bỏ nhánh host/remote đó; **đừng coi không có remote reachability là lỗi** khi policy cố ý chặn.

### Checklist 14 bước

1. **Nêu lỗi và phạm vi:** request thực, nguồn/đích, timestamp, DNS/TCP/TLS/HTTP/error code, tần suất.
2. **Định danh daemon:** Docker context, Engine/Desktop/rootless, host OS, Compose project, container IDs.
3. **Kiểm tra thiết kế:** consumer nào được phép gọi service, port/protocol nào, public hay private?
4. **Đọc Docker topology:** network mode, common network, aliases, subnet/gateway/IPAM, publish binding.
5. **Kiểm tra service socket:** process live, bind 127/0.0.0.0/IPv6, port/container health và startup errors.
6. **Thử service local:** api→localhost:8080, ghi status và log.
7. **Thử container consumer:** app→api:8080, ghi DNS answer, actual IP, TCP error, HTTP status.
8. **Thử host publication:** host→127.0.0.1:18080 hoặc đúng host bind IP, không thay bằng IP private tùy ý.
9. **Thử client remote nếu policy cho phép:** hostLAN:publishedPort từ nguồn từng lỗi; so host binding/ACL.
10. **Thử egress riêng:** app→external FQDN/IP; DNS, route, proxy, SNAT/egress firewall, TLS.
11. **Tách transport/family:** TCP vs UDP/QUIC, IPv4 vs IPv6, HTTP vs HTTPS/SNI.
12. **Đọc bằng chứng packet khi cần:** source/destination trước-sau NAT, SYN/SYN-ACK/RST, TCP SEQ/ACK, capture drops, route và timestamps.
13. **Đối chiếu log:** proxy/frontend, service backend, firewall, Docker network driver và change history.
14. **Kết luận/khắc phục:** cơ chế trực tiếp, root cause nếu đủ bằng chứng, phê duyệt, rollback, nghiệm thu theo nguồn từng lỗi.

## 47. Mẫu biên bản đối chiếu kết nối container, cùng mạng và host

~~~text
Incident ID / người phụ trách / timestamp UTC:
User action, URL, method, status/error/timeout, request ID:
Expected topology and security policy:
Docker context, Engine/Desktop version, host OS, rootless:
Compose project và container IDs app/api, network mode:
Container app IPs, routes, DNS/resolv.conf, proxy config:
Container api IPs, actual listener IP:port, process state:
Common Docker network Name/ID/Driver, aliases, IPAM:
Host published binding hostIP:hostPort → containerPort:
External FQDN A/AAAA, DNS answer and client address family:
Test A api→localhost:containerPort, result:
Test B app→serviceName:containerPort, result:
Test C host→hostBind:hostPort, result:
Test D remote→hostIP:hostPort if permitted, result:
Test E app→host gateway:hostServicePort if relevant:
Test F app→externalFQDN:443, result:
Firewall/NAT/bridge/veth/overlay/host route evidence:
PCAP locations, IP/port before/after NAT, SYN/ACK/RST:
TCP retrans/PMTU/ICMP, IPv4/IPv6 and proxy observations:
Capture drops, timestamps/clock uncertainty and sample quality:
Logs of frontend proxy, backend, service health/startup:
Control case: same endpoint from a working source:
Hypotheses, disconfirming tests and confidence:
Direct mechanism proven vs root cause still unresolved:
Approved change/owner/rollback and verification:
User-visible outcome, error rate and follow-up:
~~~

### Ví dụ kết luận khi chưa đủ bằng chứng

> “Container app không gọi được **http://api:8080/health**, còn container api gọi localhost:8080 trả HTTP 200. Chưa có output kiểm chứng hai container cùng user-defined network, tên api có resolve đúng IP hay API bind vào bridge interface. Chưa đủ cơ sở quy lỗi Docker firewall; cần đọc membership, DNS answer, socket bind và capture theo đúng source trước khi thay đổi cấu hình.”

### Ví dụ kết luận khi xác nhận sai địa chỉ bind

> “Trong cùng cửa sổ đo, app và api thuộc user-defined network X; app phân giải api ra đúng IP api trên X. API listen **127.0.0.1:8080** trong namespace của api và local health thành công, nhưng không có listener trên container IP:8080. TCP SYN từ app tới container IP:8080 nhận RST theo capture tại api. Cơ chế trực tiếp là **ứng dụng chỉ bind loopback**; thay đổi bind sang interface được thiết kế, sau khi phê duyệt, rồi nghiệm thu lại app→api:8080 và host published port.”

### Ví dụ kết luận khi publication chỉ cho localhost

> “Docker port api ghi **8080/tcp → 127.0.0.1:18080**, host curl 127.0.0.1:18080 thành công, còn client remote gọi hostLAN:18080 thất bại. Đây là hệ quả phù hợp của loopback-only published binding và có thể đúng security design; chưa gọi là firewall/network incident. Nhu cầu public phải được xem xét ở reverse proxy/firewall/port exposure theo phê duyệt.”

## 48. An toàn khi thu thập chứng cứ và đề xuất sửa

Một số thao tác có thể **ảnh hưởng trực tiếp tới production**:

| Thao tác | Rủi ro | Thay bằng bước quan sát nào? |
| --- | --- | --- |
| **docker network prune** | Xóa network không còn gắn container, tác động workflow kế tiếp | docker network ls/inspect, xác minh ownership |
| **docker network rm/connect/disconnect** | Thay connectivity, mở/đóng đường lateral | Đọc membership, change request có scope |
| **docker restart / compose down** | Ngắt sessions, mất trạng thái incident | docker ps/inspect/logs, health/readiness timeline |
| **-p 0.0.0.0:port:port** để thử | Có thể publish dịch vụ nội bộ ra LAN/Internet | Giữ loopback bind, thử từ host hoặc dùng proxy được duyệt |
| **--privileged / --network host** để debug | Tăng đặc quyền và phá ngữ nghĩa isolation | Debug method cấp quyền tối thiểu, logs/capture theo scope |
| **iptables -F / nft flush ruleset** | Có thể xóa bảo vệ và ngắt nhiều workloads | Đọc rule/counters, packet trace |
| **Thay MTU/daemon DNS toàn cục** | Ảnh hưởng mọi containers và tunnel | Test/telemetry theo flow, xác nhận phạm vi |
| **docker inspect/env dump nguyên bản** | Có thể lộ tokens, passwords, internal IP inventory | Chỉ trích trường mạng cần thiết, redaction |
| **Cài package trong container production** | Biến đổi image/runtime, mất tính tái tạo | Dùng logs hoặc debug container đã được duyệt |

**Nghiệm thu** phải gồm cả hai chiều cần phục vụ:

- **app→api:8080** thành công theo tên service nếu đây là consumer path chính.
- **Host→publishedPort** thành công nếu có yêu cầu publish.
- **Remote→host bind IP:port** thành công chỉ với nguồn/network được phép; nguồn không được phép vẫn bị chặn.
- Nếu service cần **container→Internet** hoặc **container→host**, kiểm tra riêng đúng FQDN/IP, proxy, TLS/HTTP và source IP.
- TCP handshake, TLS certificate/trust, HTTP/gRPC status, response body và latency phù hợp.
- Container recreate/redeploy không làm DNS alias, publish binding hoặc route biến mất; không hardcode IP container cũ.
- Error rate và application logs của nhóm từng lỗi cải thiện; có rollback nếu hồi quy.

## 49. Bài tự luyện và gợi ý đáp án

### Bài 1 — localhost của ai?

Container app gọi **http://127.0.0.1:8080** nhưng API ở container api khác. Địa chỉ đó thuộc namespace nào?

**Gợi ý:** 127.0.0.1 của **container app**, không phải api hoặc Docker host. Dùng **api:8080** nếu hai container chung user-defined network và API listen đúng IP/port.

### Bài 2 — Chọn đúng port từ Compose

api có cấu hình **ports: ["127.0.0.1:18080:8080"]**. Từ container app cùng network phải gọi cổng nào? Từ host gọi cổng nào?

**Gợi ý:** app→**api:8080**; host→**127.0.0.1:18080**. Không đổi hai số cho nhau.

### Bài 3 — Không publish có nghĩa không kết nối nội bộ?

api không có **ports** trong Compose nhưng listen 0.0.0.0:8080, app cùng network có thể gọi api:8080 không?

**Gợi ý:** có thể. Published port dùng cho host/remote, không phải điều kiện bắt buộc để hai container cùng network giao tiếp.

### Bài 4 — EXPOSE có mở host port không?

Dockerfile của api có **EXPOSE 8080** nhưng docker port api trống. Host phải vào được localhost:8080 không?

**Gợi ý:** không. EXPOSE là metadata, không tự publish port. Cần mapping hoặc reverse proxy theo kiến trúc.

### Bài 5 — Cùng host, khác network

app ở frontend-net, api ở backend-net, cùng Docker daemon. app resolve **api** thất bại. Có chứng minh DNS public lỗi không?

**Gợi ý:** không. Service DNS scoped theo Docker network; kiểm tra common membership, aliases và design isolation. Không tùy tiện nối networks.

### Bài 6 — Default bridge

Hai containers dùng default **bridge**, dùng IP container kết nối thành công nhưng resolve container name không được. Có bất thường không?

**Gợi ý:** có thể bình thường với default bridge (không tự có DNS container-name như user-defined network). Legacy links có ngoại lệ. Kiểm tra network mode trước khi sửa.

### Bài 7 — App chỉ listen loopback

api local curl 127.0.0.1:8080 trả 200; app→api:8080 refused; inspect cho thấy IP api hợp lệ. Lệnh nào giúp phân biệt listener?

**Gợi ý:** dùng **ss -lnt** hoặc app logs trong api. Nếu chỉ bind **127.0.0.1**, endpoint bridge IP không có listener; host publish cũng không tự sửa.

### Bài 8 — Vì sao host không gọi container IP trên Desktop?

Docker Desktop Windows host gọi localhost:18080 tốt nhưng gọi IP private container không được. Có thể kết luận container chết không?

**Gợi ý:** không. Container network thường ở VM/backend; published host port là đường truy cập được hỗ trợ và portable hơn.

### Bài 9 — Service name trên host

Host Linux chạy **getent hosts api** thất bại nhưng app container resolve api thành công. Điều đó có mâu thuẫn không?

**Gợi ý:** không. Docker embedded DNS name resolution trên user-defined network chỉ có scope phù hợp với containers, không phải host OS DNS mặc định.

### Bài 10 — Container gọi host service

Host Linux chạy app listen **127.0.0.1:9000**. Container gọi **127.0.0.1:9000** refused. Có thể coi lỗi Docker NAT không?

**Gợi ý:** chưa. Container localhost không phải host; cần route/host gateway/IP phù hợp và host service binding/access policy. Không mở 0.0.0.0 tùy tiện.

### Bài 11 — host.docker.internal

Trên Docker Engine Linux, container không resolve host.docker.internal. Tên này có phải bắt buộc tự tồn tại như trên Docker Desktop không?

**Gợi ý:** không. Trên Engine Linux có thể cần cấu hình host-gateway/extra_hosts tùy phiên bản/thiết kế; kiểm tra IP host thực, route và host listener sau khi resolve.

### Bài 12 — Remote không vào được host publish

docker port api cho **127.0.0.1:18080**, host curl thành công, remote vào hostLAN:18080 thất bại. Có chắc firewall gây lỗi không?

**Gợi ý:** chưa. Loopback-only published binding đã giải thích vì sao remote không có đường thông thường vào port. Kiểm tra policy có chủ đích và bảo mật trước khi thay publish.

### Bài 13 — Host socket trống nhưng Docker port tồn tại

docker port api có **0.0.0.0:18080**, host lệnh **ss -lntp** không thấy listener 18080, nhưng client kết nối được. Có mâu thuẫn không?

**Gợi ý:** không nhất thiết. Published port có thể qua DNAT/forwarding không cần docker-proxy user-space listener. Cần kiểm tra Docker NAT/packet path thay vì kết luận port không mở.

### Bài 14 — DNS OK, TCP timeout

app resolve api.example.test ra IP nhưng curl TCP/443 timeout. Có nên đổi nameserver 127.0.0.11 ngay?

**Gợi ý:** không. Name resolution đã trả IP; điều tra route, NAT/egress ACL, proxy, SYN/SYN-ACK và destination service.

### Bài 15 — HTTP_PROXY và NO_PROXY

app→http://api:8080 trả 502 từ proxy ngoài, trong khi api local trả 200 và app có HTTP_PROXY. Cần đối chứng gì?

**Gợi ý:** actual request route, proxy log, NO_PROXY policy cho tên api và TCP destination. Không suy bridge drop khi request thực đi qua proxy.

### Bài 16 — TLS qua IP trực tiếp

app gọi HTTPS theo FQDN bị lỗi; dùng container IP trực tiếp trong URL cho kết quả certificate mismatch. Có chứng minh DNS sai không?

**Gợi ý:** không. URL IP thay hostname/SNI và certificate validation; cần giữ hostname khi override destination IP hoặc dùng logs/TLS test phù hợp.

### Bài 17 — Chỉ IPv6 không có route

curl -4 từ container tới API công cộng hoạt động, curl -6 báo network unreachable, container không có default IPv6 route. Cơ chế trực tiếp?

**Gợi ý:** thiếu IPv6 path trong namespace/container network. Không tắt IPv6 hoặc sửa CA/TLS để chữa route thiếu.

### Bài 18 — Container Healthy nhưng consumer lỗi

api healthcheck localhost PASS; app→api:8080 timeout. Có phải healthcheck sai hoàn toàn?

**Gợi ý:** healthcheck có thể đo đúng readiness **nội bộ**, nhưng không đo **consumer network path**. Cần thêm kiểm tra từ app và topology/policy.

### Bài 19 — Client bên ngoài bị chặn, host vẫn thành công

Host→localhost:18080 trả HTTP 200; remote→hostIP:18080 timeout. Bạn sẽ đặt các điểm capture ở đâu?

**Gợi ý:** client remote NIC, host ingress NIC, Docker forwarding/container endpoint và return path; ghép tuple trước/sau NAT, xem host bind/ACL. Không kết luận firewall nào drop nếu chỉ có test ở host.

### Bài 20 — MTU tunnel

Request nhỏ app→api qua overlay OK; response lớn treo, TCP retrans cùng byte range và router có ICMP PTB bị chặn. Bạn nghi cơ chế nào?

**Gợi ý:** nghi **Path MTU black hole** do tunnel overhead và ICMP PTB filtering, cần counters/captures ở sender, tunnel, receiver. Không sửa Docker DNS.

### Bài 21 — Hai bridge trùng tên trên hai hosts

Host H1 và H2 cùng có user-defined bridge tên lab-net; app ở H1 không resolve api ở H2. Vì sao?

**Gợi ý:** local bridges thuộc **hai Docker daemons**, không tạo network DNS/cross-host L2 chung. Cần thiết kế overlay/routable service discovery hoặc proxy.

### Bài 22 — --network host

Container dùng host networking trên Linux Engine. Có nên kỳ vọng -p 18080:8080 tạo port forwarding bridge như thường?

**Gợi ý:** không. Container dùng host network namespace, publish -p/-P bị bỏ qua theo mô hình host network, app bind host IP/port thực và có thể xung đột process host.

### Bài 23 — Rootless Docker

Trên rootless Docker, host iptables chains không giống rootful và packet capture host không thấy lưu lượng mong muốn. Có đủ nói Docker không NAT không?

**Gợi ý:** chưa. Rootless có thể dùng user-mode networking/forwarding; phải xác định Docker info/backend và chọn đúng góc quan sát.

### Bài 24 — Viết kết luận có giới hạn bằng chứng

Bạn có output: api local health OK, app→api:8080 refused, docker inspect xác nhận app/api cùng network, app resolve api ra IP đúng, nhưng chưa đọc socket bind của api. Viết một kết luận thận trọng.

**Gợi ý:** “Container api xử lý request loopback thành công; app tìm đúng container IP nhưng TCP tới IP:8080 bị từ chối. Cơ chế ứng viên là API chỉ bind loopback hoặc endpoint/ACL chủ động reject; cần đọc listener và capture ở api trước khi quy root cause hoặc thay network.”

## 50. Ghi nhớ

**Muốn chẩn đoán Docker network chính xác, phải ghi rõ phép thử chạy từ host hay từ container nào.** Trong user-defined bridge, container A thường gọi container B bằng **serviceName:containerPort**; host gọi container qua **hostBindIP:publishedHostPort** nếu đã publish; container gọi host bằng **host address/gateway phù hợp**, không mặc định 127.0.0.1. **localhost của mỗi network namespace là khác nhau**. Docker Desktop/VM, rootless, host network, overlay, IPv6 và Docker-managed NAT có đường gói khác; không ép mô hình Linux bridge lên mọi nền tảng.

Khi một phép thử thất bại, dùng thứ tự **đúng đích → DNS → IP/route → listener bind → TCP/NAT/firewall → TLS → HTTP/gRPC**, đối chiếu từ chính API, container consumer, host và remote client theo thiết kế. **Healthy, EXPOSE, docker port hay một TCP connect thành công đều chỉ chứng minh từng điều kiện riêng**; không thể thay thế phép thử end-to-end. Giữ logs và packet evidence, không xóa network, restart workload, tắt firewall hoặc publish cổng rộng theo phỏng đoán. Chỉ chỉnh đúng cơ chế đã xác minh, có phê duyệt, rollback và nghiệm thu tại **nguồn từng gặp lỗi**.
