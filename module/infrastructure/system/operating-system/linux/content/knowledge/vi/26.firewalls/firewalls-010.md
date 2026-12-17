# Hiểu tác động của container và công cụ mạng đến quy tắc firewall

Một máy Ubuntu có thể đang dùng UFW để bảo vệ dịch vụ host, Docker để công bố cổng container, libvirt để tạo mạng VM và VPN để thêm đường quản trị. Khi các thành phần này hoạt động, rule firewall không còn chỉ đến từ những lệnh người quản trị vừa nhập.

Hiện tượng “đã deny cổng nhưng vẫn truy cập được” hoặc “rule biến mất sau restart” thường liên quan đường đi packet và nguồn quản lý khác nhau. Muốn xử lý đúng, cần biết dịch vụ nằm trong network namespace nào, packet bị đổi địa chỉ ở đâu, hook nào thực sự được xét và ai sẽ tạo lại rule.

Bài học dùng Ubuntu làm môi trường quản trị. Docker Engine trên Linux là ví dụ chính cho container bridge; các phần về Kubernetes, rootless, VPN và VM chỉ ra những khác biệt cần kiểm tra. Bài không yêu cầu cài thêm runtime, đổi firewall backend hoặc reset firewall của host đang sử dụng.

Sau bài này, người học có thể:

- Phân biệt listener ứng dụng, cổng container và cổng được publish trên host.
- Theo dõi đường truy cập container qua bridge, DNAT và forward thay vì mặc định mọi traffic đi input.
- Nhận diện rule do runtime hoặc công cụ mạng tạo, cùng giới hạn của việc chỉnh trực tiếp.
- Phân biệt Docker dùng backend iptables, iptables-nft và native nftables.
- Giải thích vì sao policy UFW/firewalld cần được đánh giá cùng network mode và runtime.
- Kiểm kê trạng thái theo namespace, route, publish binding và nguồn cấu hình.
- Thực hành mô hình publish/DNAT trong lab namespace riêng và kiểm thử từ một nguồn bên ngoài mô phỏng.
- Đề xuất thay đổi có phạm vi, nguồn quản lý và bằng chứng phù hợp.

Tên namespace và địa chỉ `10.89...` trong bài chỉ dùng cho lab cô lập, không nối vào mạng thật. Các hostname hoặc IP ví dụ khác cần được thay bằng dữ kiện môi trường được phép quản trị.

## 1. Vì sao container làm mô hình firewall phức tạp hơn?

### Container không chỉ là một process có tên khác

Container Linux thường kết hợp nhiều cơ chế cô lập. Network namespace có thể cung cấp cho workload bộ interface, địa chỉ, route, socket và rule riêng. Cgroup, filesystem và quyền process là các lớp khác, không tự thay mô hình network namespace.

Hai container có thể chia sẻ network namespace, hoặc một container dùng network stack host. Không suy cấu trúc mạng chỉ từ việc ứng dụng được đóng gói trong image.

Một process listen `0.0.0.0:8080` bên trong namespace riêng không có nghĩa host cũng có một socket ứng dụng cùng địa chỉ. Ngược lại, một cổng host được runtime công bố có thể đưa traffic tới process ấy mà không có một listener ứng dụng thông thường như người mới tìm bằng `ss` trên host.

### Có thêm mặt điều khiển

Người quản trị viết policy host; runtime lại quản lý lifecycle network và container. Một lần tạo mạng, start container, đổi publish port hoặc restart daemon có thể tạo/xóa/cập nhật các đối tượng network.

Vì vậy có hai câu hỏi:

1. Trạng thái runtime hiện tại xử lý packet ra sao?
2. Thành phần nào tạo lại trạng thái đó khi workload hoặc dịch vụ thay đổi?

Sửa được một rule runtime chưa có nghĩa thay đổi bền vững. Chỉnh sai vùng owner có thể làm công cụ gốc ghi đè hoặc không còn duy trì đúng trạng thái.

### Tác động không chỉ là “thêm allow”

Công cụ mạng có thể:

- Tạo bridge, veth, tunnel và route mới.
- Thay đổi điều kiện IP forwarding.
- Tạo NAT, isolation và connection tracking policy.
- Đưa interface vào zone hoặc gắn network policy.
- Công bố dịch vụ trên một hoặc nhiều địa chỉ host.
- Tạo đường userspace proxy hoặc dataplane khác.
- Thay source/destination mà các rule phía sau nhìn thấy.

Một ruleset có thêm nhiều dòng không nhất thiết là ít an toàn hơn; đó có thể là phần isolation cần thiết. Một ruleset ngắn hơn sau flush cũng không chứng minh hệ đã được bảo vệ tốt hơn.

## 2. Phân biệt bốn đối tượng trước khi xem rule

| Đối tượng | Câu hỏi cần trả lời |
|---|---|
| Ứng dụng | Nó thực sự listen protocol/port/address nào? |
| Network namespace | Listener, interface và route thuộc stack nào? |
| Công bố dịch vụ | Client ngoài gọi địa chỉ/cổng nào và được chuyển tới đâu? |
| Policy | Điểm nào cho/chặn đường đó, do owner nào duy trì? |

### Listener trong workload

Ví dụ ứng dụng trong container listen TCP 8080 trên tất cả địa chỉ IPv4 của namespace đó. Nếu nó chỉ listen `127.0.0.1:8080` bên trong container, packet đi vào qua interface container thông thường không tự tới socket loopback.

Mở firewall hoặc publish thêm cổng không sửa bind address của ứng dụng. Xác minh bằng công cụ trong đúng namespace hoặc cơ chế runtime được cấp quyền.

### Cổng container

TCP 8080 và UDP 8080 là hai điều kiện transport khác nhau. Một khai báo số cổng không chứng minh ứng dụng hỗ trợ cả hai.

Image có metadata `EXPOSE` không tự mở đường truy cập từ mọi máy ngoài host. Metadata giúp mô tả cổng dự kiến; runtime configuration mới xác định việc publish trong mô hình tương ứng.

Không dùng việc image ghi EXPOSE làm bằng chứng listener đã chạy. App có thể chưa start, dùng port khác hoặc bind sai.

### Cổng host được publish

Ví dụ khái niệm:

```text
Client ngoài → host:18080 → container:8080
```

Hai số port khác nhau. Rule tại điểm trước DNAT có thể thấy 18080; sau DNAT có thể thấy 8080. Rule đúng port nhưng đặt sai điểm vẫn có thể không khớp.

Nếu runtime dùng proxy kết thúc kết nối hoặc rootless forwarding, source/đường hook còn có thể khác. Cần nhận diện cách triển khai thực thay vì áp một sơ đồ cho mọi mode.

### Policy không thay authorization

Cho TCP đi tới container không cấp account database, SSH key hoặc quyền API. Một container nội bộ cũng có thể chứa dịch vụ cần authentication.

Không xóa authentication vì đã giới hạn source ở firewall. NAT/proxy hoặc IP dùng chung có thể làm nhiều client cùng có một source nhìn thấy.

## 3. Network mode quyết định đường cần kiểm tra

### Bridge có namespace riêng

Mô hình Docker bridge rootful trên Linux thường có container namespace, cặp veth và bridge host. Runtime tạo các rule cần cho port publishing, NAT và isolation.

Traffic từ ngoài tới cổng publish có thể được DNAT rồi route/forward vào workload. Đây là mô hình chính của các sơ đồ tiếp theo, không phải cam kết mọi packet container đi cùng đường.

Bridge tự tạo một miền chuyển mạch, không tự là policy ứng dụng. Cần hiểu container nào cùng network, đường liên mạng và cổng nào được công bố.

### Host network

Với Docker host networking trên Linux, workload dùng network namespace của host, không có IP container tách riêng theo bridge model. Port publishing kiểu bridge không còn mang cùng vai trò; các cờ publish bị bỏ qua theo đặc tính mode này.

Một process container bind một port host lúc đó có hệ quả gần với process host về địa chỉ listen và xung đột port. Từ “container” không còn đủ để suy rằng nó nằm sau một đường DNAT riêng. [Docker host network driver](https://docs.docker.com/engine/network/drivers/host/).

Không chuyển sang host network chỉ để chữa kết nối hỏng mà chưa đánh giá mức cô lập và phạm vi cổng sẽ lộ.

### Macvlan và ipvlan

Các driver này có mô hình địa chỉ/interface riêng khác bridge NAT thông thường. Client có thể cần routing/layer-2 phù hợp để tới địa chỉ workload.

Không tìm chain Docker bridge rồi kết luận không có policy nào cho một container macvlan. Cũng không khẳng định traffic luôn đi qua input/forward host theo đúng sơ đồ bridge trong bài.

Xác minh driver, parent interface, route và điểm enforcement được hỗ trợ. Chế độ này không tự thay firewall mạng hoặc authentication.

### None hoặc mạng bị cô lập

Mode không có kết nối ngoài theo runtime vẫn có thể có loopback và các tài nguyên cụ thể. Nếu một ứng dụng không tới mạng, trước tiên kiểm tra mode đã được chọn có chủ đích không.

Không thêm allow host hoặc bật forwarding rộng để vượt một thiết kế workload không cần mạng.

### Rootless

Runtime rootless có thể dùng namespace và công cụ forwarding/userspace networking khác mô hình Docker rootful bridge. Process nhận port host và nguồn ứng dụng thấy có thể khác.

Đọc loại helper/backend thực tế và tài liệu của runtime đang dùng. Một rule trong `DOCKER-USER` của rootful daemon không tự quản lý mọi runtime rootless của mọi user.

Không suy “không có quyền root” nghĩa không thể công bố dịch vụ ra một port được phép. Bind address và authentication của ứng dụng vẫn cần kiểm soát.

## 4. Đường publish: vì sao deny input có thể không chặn?

### Đường từ client ngoài

Giả sử host có IP `192.0.2.20`, publish TCP 18080 tới container `10.30.0.2:8080`:

```text
Client
  |
host interface: đích 192.0.2.20:18080
  |
prerouting / DNAT
  |
đích mới 10.30.0.2:8080
  |
quyết định route: workload ở namespace khác
  |
forward / policy runtime và quản trị
  |
bridge, veth
  |
namespace workload → listener 8080
```

Đây là đường Linux DNAT/forward minh họa, chưa gồm mọi biến thể proxy, IPv6, local traffic hay dataplane nâng cao.

Rule chỉ ở input host cho 18080 không nhất thiết được xét cho packet đã route vào đường forward. Thêm deny input rộng hơn không sửa được điểm đặt sai.

### Địa chỉ sau chuyển đổi

Tại một forward chain sau DNAT, điều kiện destination thường là IP/port container. Nếu muốn xét endpoint gốc của request cần cơ chế đọc tuple gốc phù hợp, không chỉ thay port theo phỏng đoán.

Với Docker backend iptables, tài liệu nêu packet tới `DOCKER-USER` đã qua DNAT; match original destination có thể dùng extension conntrack theo hướng dẫn và chi phí tương ứng. [Docker với iptables](https://docs.docker.com/engine/network/firewall-iptables/).

Không copy một rule destination port host vào điểm sau DNAT rồi cho rằng nó bảo vệ port publish. Ghi rõ tuple trước/sau trong thiết kế.

### Đường từ chính host có thể khác

Một client chạy trên host tới localhost hoặc IP host có thể dùng output/NAT/proxy với đường khác client ngoài. Nó không nhất thiết đi prerouting như packet từ interface ngoài.

Vì vậy `curl localhost:18080` thành công không chứng minh remote được phép; thất bại cũng chưa chứng minh publish không hoạt động từ ngoài. Cần test từ đúng vùng nguồn của yêu cầu.

### Đường giữa workload cũng khác

Hai container cùng bridge, khác bridge hoặc khác host có thể đi những datapath khác nhau. Một rule bảo vệ cổng publish không tự là policy east-west giữa workload.

Cùng một ứng dụng có thể có nhiều đường vào: địa chỉ host publish, IP workload trực tiếp, proxy/Ingress hoặc đường nội bộ. Inventory tất cả đường thuộc yêu cầu thay vì chỉ test một hostname.

### IPv6 và direct routing

Có triển khai công bố qua NAT; có triển khai route trực tiếp tới địa chỉ container. IPv6 và gateway mode của network có thể thay mô hình.

“Không publish” không phải câu kết luận tuyệt đối về mọi nguồn trong mọi mode. Host và workload cùng network có thể có khả năng truy cập khác máy ngoài; direct routing có thể được cấu hình chủ đích.

Kết luận phạm vi tiếp cận phải nêu driver, gateway mode, route và nguồn test. Không dùng một mặc định Docker của phiên bản khác để thay kiểm tra.

## 5. Publish binding là một quyết định mở dịch vụ

### Đọc cú pháp

Các ví dụ dưới đây mô tả cấu hình, không yêu cầu chạy image công cộng:

```text
-p 18080:8080
-p 127.0.0.1:18080:8080
-p 192.0.2.20:18080:8080
-p 18080:8080/udp
```

Trong mô hình Docker port mapping thông thường, bỏ địa chỉ host có thể publish trên các địa chỉ host theo mặc định cấu hình. Chỉ định loopback thu hẹp đường trực tiếp mong muốn, còn chỉ định một IP host giới hạn binding tương ứng.

Protocol cũng là một phần của mapping. Không hiểu số port giống nhau là cả TCP và UDP được mở.

### Kiểm tra bằng runtime, không đoán từ command cũ

Container có thể được tạo qua Compose, một controller hoặc cấu hình đã đổi. Xem mapping thực tế, network mode và network attachment hiện tại.

Một file compose có “ports” và “expose” là hai loại ý định khác. Đọc cấu hình triển khai đang làm nguồn chân lý, không chỉ một Dockerfile được dùng để build.

Nếu một reverse proxy chạy trên host cần truy cập backend, loopback binding có thể là một thiết kế phù hợp. Nếu proxy ở một namespace khác, loopback của nó không tự là loopback host; topology cần rõ.

### Loopback có giới hạn theo phiên bản và đường proxy

Tài liệu Docker lưu ý các phiên bản cũ hơn 28.0.0 có trường hợp host cùng segment layer 2 truy cập được port publish tới localhost. Khi phụ thuộc vào loopback để thu hẹp exposure, kiểm tra phiên bản và phép thử từ ngoài theo deployment.

Một proxy trên host còn có thể công bố lại dịch vụ loopback bằng một endpoint khác. Loopback binding không chứng minh toàn ứng dụng không có bất kỳ đường ngoài nào. [Docker port publishing và phạm vi binding](https://docs.docker.com/engine/network/port-publishing/).

### Không công bố cổng khi không có nhu cầu

Nếu chỉ các workload trong network được cấp cần trao đổi, có thể không cần host publish. Vẫn phải đánh giá isolation và policy giữa workload theo yêu cầu.

Không thêm `-p` cho mọi EXPOSE để “container hoạt động đầy đủ”. Công bố cổng là thay đổi bề mặt mạng, cần mục đích, nguồn được phép và test.


## 6. Docker backend: ba điều dễ bị gộp làm một

### iptables-legacy

Một binary iptables dùng legacy API có trạng thái ruleset khác nf_tables. Xem `nft list ruleset` không phải audit đầy đủ backend legacy.

Không đổi alternative để làm một output “nhìn thấy hết”. Việc đổi công cụ mặc định có thể khiến những lệnh sau đọc/ghi backend khác, trong khi state cũ và các dịch vụ còn giữ giả định trước đó.

### iptables-nft

Đây là frontend nhận cú pháp iptables nhưng dùng nf_tables phía dưới. Vì vậy rule do một chương trình gọi iptables có thể xuất hiện trong view nft.

Điều đó chưa có nghĩa Docker đã dùng native nftables backend. Cần tách “API/backend của binary iptables” và “lựa chọn firewall backend của runtime”.

Kiểm tra khi công cụ có sẵn:

```bash
iptables --version
ip6tables --version
nft --version
```

Chuỗi `(nf_tables)` trong version iptables chỉ là một dữ kiện của frontend đó. Nó không cho phép bỏ qua cấu hình runtime và ownership.

### Docker native nftables

Tài liệu Docker hiện hành mô tả một native nftables backend, với trạng thái và giới hạn theo phiên bản. Backend này được giới thiệu ở Docker 29.0.0 dưới dạng experimental trong tài liệu đang đối chiếu.

Không bật chỉ vì host có lệnh nft hoặc vì muốn câu lệnh giống một bài hướng dẫn. Migration ảnh hưởng chain, forwarding, rule tùy biến và workload như Swarm theo mức hỗ trợ thực tế.

Trong backend native nftables được tài liệu mô tả, không có `DOCKER-USER` như mô hình iptables. Policy tùy biến dùng cấu trúc/table riêng và hook/priority phù hợp; không tự tạo một chain cùng tên rồi cho rằng Docker sẽ gọi nó. [Docker với nftables và hướng dẫn migration](https://docs.docker.com/engine/network/firewall-nftables/).

### Tên table không phải API ổn định vĩnh viễn

Runtime có thể đổi tên, cấu trúc và cách tạo rule giữa các phiên bản. Chain/table trong output hữu ích để điều tra, nhưng không nên là một giao diện tự chọn để automation chèn lệnh nếu tài liệu không hỗ trợ.

Ghi phiên bản Docker server, backend đã cấu hình, network driver và network mode khi báo lỗi. Một snippet “Docker firewall” không kèm các dữ kiện đó khó đánh giá.

## 7. Phối hợp với UFW, firewalld và policy tùy biến

### UFW chủ yếu diễn đạt policy host

Một lệnh deny incoming có thể đúng cho process bind trực tiếp trên host nhưng không khớp đường DNAT/forward của container publish. Đó là khác biệt datapath, không phải bằng chứng mọi firewall Linux bị vô hiệu hóa.

Tài liệu Docker nêu tương tác giữa publish port và UFW. Khi dùng cả hai, cần một thiết kế đã kiểm thử cho host services và container services, không giả định output status UFW tự tổng hợp tất cả đường runtime. [Docker và các firewall frontend](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

Không giải quyết bằng một trong hai cực: tắt hết UFW hoặc xóa hết Docker rule. Cả hai có thể đang thực thi các chức năng cần thiết khác.

### Điểm mở rộng ở backend iptables

Docker cung cấp `DOCKER-USER` để policy quản trị được xử lý trước các chain Docker liên quan trong đường forward được tài liệu mô tả. Append một rule vào cuối `FORWARD` có thể quá muộn nếu verdict đã xảy ra trước.

Đây là một điểm tích hợp theo backend/đường cụ thể. Rule ở đó vẫn cần đúng interface, source và tuple sau DNAT hoặc original tuple phù hợp.

Bài không cung cấp một lệnh drop `DOCKER-USER` tổng quát, vì nó có thể chặn cả egress, network liên container hoặc forward không thuộc mục tiêu nếu match quá rộng. Thiết kế cần nêu rõ chiều, nguồn và ngoại lệ established.

### Điểm mở rộng ở backend nftables

Với nhiều base chain, accept ở chain của bạn không chắc vượt drop trong chain khác; drop thì có thể kết thúc đường packet. Priority cần được đặt theo thiết kế và tài liệu backend, không dựa vào thứ tự table được in.

Không nhập “allow all” vào table riêng để ghi đè isolation runtime. Nó có thể không có tác dụng mong muốn và làm chính sách khó hiểu hơn.

Khi chỉ cần hạn chế một đường đã được runtime cho phép, rule hẹp ở điểm được hỗ trợ có thể là một phần thiết kế. Khi cần cho phép thứ runtime đang chặn, phải hiểu cách override được sản phẩm hỗ trợ; không tự suy accept luôn thắng.

### firewalld và zone

firewalld có thể gắn interface/source vào zone. Docker có tích hợp firewalld trong một số cấu hình, tạo zone/policy phục vụ bridge traffic theo tài liệu của nó.

Thấy zone mang tên docker không có nghĩa tất cả traffic container được policy host mong muốn bảo vệ. Xem interface nằm trong zone nào, policy giữa zone và phiên bản backend thực.

Không chuyển một bridge runtime vào zone bất kỳ để chữa một lần test mà không đánh giá DNS, DHCP, forwarding và isolation. Công cụ quản lý có thể thay lại association khi lifecycle network diễn ra.

### Runtime và permanent khác nhau

firewalld tách runtime/permanent; thay đổi runtime không tự được lưu thành cấu hình permanent. Một reload có thể thay tập đang chạy theo bản lưu.

Tương tự, một nft rule trực tiếp không tự trở thành ý định của UFW, Docker hoặc controller. Cần lưu đúng nguồn quản lý thay vì thêm script sau boot để “đánh lại” trạng thái không rõ owner. [firewalld runtime và permanent](https://firewalld.org/documentation/configuration/runtime-versus-permanent.html).

### Tắt runtime tạo rule có hệ quả

Các tùy chọn Docker ngăn tạo firewall rule không phải cách đơn giản để “để UFW quản hết”. Nếu không có chính sách thay thế đầy đủ, NAT/egress/isolation có thể hỏng hoặc exposure đổi ngoài dự kiến.

Không set `iptables=false`, `ip6tables=false`, đổi backend hoặc restart daemon trên host thật như một phép thử không chuẩn bị. Đó là thay đổi kiến trúc, cần kế hoạch riêng và rollback.

## 8. Các công cụ mạng khác cũng có thể đổi kết quả firewall

### VPN

VPN có thể thêm interface tunnel, route, policy routing và các script/rule hỗ trợ. Packet bên ngoài đã mã hóa và packet bên trong sau giải mã là hai lớp cần xét riêng.

Ví dụ traffic SSH hợp lệ có thể đi vào `wg0` sau giải mã, trong khi UDP vận chuyển WireGuard đi interface public. Allow UDP VPN không tự allow mọi dịch vụ bên trong; deny source trên card public không mặc định xét được source bên trong tunnel.

Với namespace nâng cao, socket vận chuyển và interface cleartext còn có thể thuộc các stack khác nhau theo thiết kế. Không giả định cùng một lệnh nft trong một stack thấy mọi lớp của tunnel. [WireGuard và network namespace](https://www.wireguard.com/netns/).

Không bật/tắt VPN để “xóa nhiễu” trên một phiên quản trị đang phụ thuộc VPN. Ghi route/interface thật và giữ đường phục hồi.

### libvirt và VM

Một mạng libvirt có thể có bridge, NAT/routing/isolation và dịch vụ DHCP/DNS phục vụ guest. Nó có thể tạo policy để host/guest liên lạc theo network mode.

Rule nhìn lạ quanh bridge `virbr...` không mặc định là rác. Xóa chúng có thể làm guest mất DHCP, DNS hoặc egress, hoặc đổi isolation.

Tài liệu libvirt mô tả các vai trò mạng/filter khác nhau; backend và chi tiết của bản cài phải được kiểm tra thay vì lấy mọi ví dụ lịch sử làm cấu hình hiện tại. [Firewall và network filtering trong libvirt](https://libvirt.org/firewall.html).

Nếu host đồng thời là router của một mạng khác, policy forward do runtime/container thay có thể ảnh hưởng VM hoặc transit. Kiểm tra cả workload không phải mục tiêu của lần cài mới.

### NetworkManager và cấu hình interface

Một connection profile có thể ảnh hưởng tên/interface, route, DNS và zone firewalld. Reconnect một profile có thể làm dữ kiện match interface/zone khác với trước đó.

Không sửa rule firewall để bù cho một profile gắn sai zone mà chưa hiểu owner. Nếu zone là một thuộc tính được quản lý trong profile, chỉnh ở đúng nguồn và kiểm thử lifecycle reconnect theo kế hoạch. [Thuộc tính connection profile của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-connection.html).

Netplan thường mô tả cấu hình mạng và renderer, không phải một bản sao đầy đủ của firewall policy. Thay network config có thể đổi đường packet mà không trực tiếp xóa rule; một rule còn nguyên vẫn có thể không khớp đường mới.

### Công cụ chống tấn công và quản trị cấu hình

Một dịch vụ chặn nguồn theo sự kiện có thể thêm set/rule động. Automation có thể nạp ruleset theo lịch hoặc khi boot. Tên/comment giúp gợi ý, nhưng phải đối chiếu dịch vụ/cấu hình được cấp.

Rule xuất hiện trở lại sau khi xóa không nên được xử lý bằng vòng lặp xóa liên tục. Tìm nguồn tạo và lý do state mong muốn trước.

Không tắt agent bảo mật hoặc manager chỉ để test dễ hơn. Dùng whitelist/maintenance scope theo cơ chế được hỗ trợ khi thật sự cần và được phép.

## 9. Kubernetes và CNI: không thể áp mọi công thức Docker

### Service và Pod network khác port publish đơn lẻ

Kubernetes Service có thể được thực thi bởi kube-proxy hoặc một dataplane khác, với nhiều mode. Backend endpoint thay theo controller; sửa một rule endpoint trực tiếp không là cấu hình Service bền vững.

NodePort, ClusterIP, LoadBalancer và Ingress không phải bốn tên của một đường duy nhất. Chúng có thể thêm NAT, proxy, route và health-check traffic khác nhau.

Không dùng một test từ node tới ClusterIP để chứng minh mọi client ngoài vào NodePort được, hoặc ngược lại. Ghi source test và endpoint thực.

### kube-proxy có nhiều mode

Tài liệu Kubernetes mô tả các mode Linux như iptables, IPVS và nftables theo mức hỗ trợ/phiên bản. Một số hệ thay kube-proxy bằng dataplane khác.

Vì vậy không thấy một chain iptables quen thuộc chưa đủ kết luận Service không được thực thi. Xem thành phần networking của cluster và mode thật trước. [Kubernetes virtual IPs và Service proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/).

Không chuyển mode trên node đang chạy để làm output giống hướng dẫn. Migration mode và CNI là công việc cluster có phạm vi lớn hơn bài học firewall host.

### NetworkPolicy cần implementation thực thi

Tạo object NetworkPolicy không tự bảo đảm mọi plugin mạng thực thi nó. Cluster phải có giải pháp networking hỗ trợ enforcement tương ứng.

Kết luận cần dựa vào selector, ingress/egress, plugin, endpoint thật và phép thử giữa nguồn/đích phù hợp. Policy ở mức Pod cũng không tự thay host firewall hay policy cloud.

Một số plugin dùng iptables/nft, một số dùng eBPF hoặc kết hợp nhiều điểm. Đừng xóa rule host vì cho rằng YAML policy sẽ tạo lại mọi thứ theo đúng mô hình bạn đoán. [NetworkPolicy và yêu cầu network plugin](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

### IP rewrite và đường policy có thể phụ thuộc triển khai

Source/destination trước và sau Service NAT hoặc gateway có thể khác. Vị trí enforcement so với rewrite phụ thuộc tổ hợp plugin/provider/Service implementation trong những trường hợp được tài liệu nêu.

Không dùng `ipBlock` theo một IP client cuối nếu chưa biết nó còn tồn tại tại điểm policy. Không coi hostNetwork Pod chắc chắn được cô lập giống Pod network mà không kiểm tra khả năng plugin.

Bài không yêu cầu cài Kubernetes để học các nguyên tắc này. Mục tiêu là nhận ra khi nào cần tài liệu đúng dataplane thay vì tiếp tục áp lệnh Docker host.


## 10. Kiểm kê theo owner trước khi thay đổi

### Bảng inventory

| Vùng | Dữ kiện cần ghi | Ví dụ owner |
|---|---|---|
| Interface/route | Bridge, veth, tunnel, IP, route/rule | Runtime, network manager, VPN |
| Publish | Host IP/port, protocol, đích workload | Docker/Compose/controller |
| Filter/NAT | Family, hook, priority, chain và set | Manager host hoặc runtime |
| Workload | Namespace, listener, network mode | Ứng dụng và runtime |
| Persistence | File/API tạo lại state | Cấu hình dịch vụ, IaC, orchestrator |
| Lớp ngoài | Firewall cloud/router/load balancer | Đội mạng hoặc nền tảng |

Ghi điều chưa biết là chưa biết. Không tự gán ownership chỉ từ một tên chain gần giống sản phẩm.

### Quan sát host

Trên Ubuntu được phép quản trị:

```bash
hostname
uname -r
ip -br link
ip -br address
ip route
ip -6 route
ip rule
ss -lntup
sysctl net.ipv4.ip_forward
```

Quyền xem process/socket có thể hạn chế; không thấy tên process chưa có nghĩa không có listener. Thông tin địa chỉ, route và port có thể nhạy cảm theo môi trường, chỉ chia sẻ phần cần thiết.

Những lệnh này chưa xác định hết owner. Chúng tạo baseline để đối chiếu với trạng thái runtime/container và manager.

### Quan sát ruleset đúng backend

Nếu có quyền và công cụ:

```bash
sudo nft list tables
sudo nft -a list ruleset
iptables --version
ip6tables --version
```

View nft không bao gồm đầy đủ legacy state. Khi môi trường thực có legacy owner, dùng lệnh save/list của backend đó theo quyền và phạm vi. Không chuyển alternative hoặc cài thêm manager trong bước inventory.

Output có handles là một snapshot. Handle có thể đổi sau reload/recreate; không dùng handle từ log hôm trước để xóa rule hôm nay.

Nếu báo operation not permitted, ghi giới hạn quyền. Không chuyển nó thành kết luận ruleset rỗng.

### Quan sát Docker trong đúng context

Chỉ dùng khi đã có Docker được cấp quyền:

```bash
docker context show
docker version
docker info
docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Ports}}'
docker network ls
```

Docker context có thể trỏ daemon remote. Một lệnh docker thành công không chứng minh container đang chạy trên chính máy mà terminal local vừa dùng `nft`.

Đọc endpoint/context trước khi ghép output. Không tự thêm sudo để đổi từ daemon rootless của user sang daemon rootful khác rồi trộn hai trạng thái.

Lệnh `docker info` có nhiều thông tin môi trường; giữ dữ liệu nội bộ trong phạm vi cần dùng. Không gửi toàn bộ cấu hình chứa thông tin không liên quan.

### Quan sát một workload đã được giao

Thay `CONTAINER_NAME` bằng đúng workload được phép đọc:

```text
docker port CONTAINER_NAME
docker inspect --format '{{.HostConfig.NetworkMode}}' CONTAINER_NAME
docker inspect --format '{{json .NetworkSettings.Ports}}' CONTAINER_NAME
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_NAME
```

Các khối có placeholder không được chạy nguyên. Xem publish mapping, IP/network attachment và mode cùng nhau. Container nhiều network có nhiều đường, không chỉ một IP.

Không dùng toàn bộ output inspect làm báo cáo mặc định: nó có thể chứa biến môi trường hoặc dữ liệu triển khai không cần thiết. Chọn field cần thiết.

Địa chỉ container có thể đổi khi recreate. Một policy dựa vào IP tạm cần cơ chế cập nhật/nguồn quản lý; không coi IP hôm nay là định danh workload vĩnh viễn.

### Namespace container có thể không hiện trong ip netns list

Runtime không bắt buộc tạo tên namespace theo convention `ip netns`. Danh sách rỗng ở lệnh đó không chứng minh mọi container chia sẻ host stack.

Nếu cần quan sát bằng PID, đọc PID hiện tại của workload được cấp rồi dùng công cụ vào network namespace có chủ đích. PID có thể đổi hoặc được tái sử dụng; xác minh ngay trước thao tác.

Ví dụ cấu trúc sau chỉ để đọc:

```text
nsenter -t CURRENT_VERIFIED_PID -n ss -lnt
```

Nó thay context quan sát, không phải cách cấp quyền mới cho container. Không vào namespace của process chưa xác định hoặc chạy một lệnh thay rule ngoài mục tiêu.

Trong Kubernetes/managed runtime, công cụ hỗ trợ chính thức của nền tảng có thể là lựa chọn phù hợp hơn truy cập node. Đừng tự tạo debug container có đặc quyền chỉ vì image ứng dụng không chứa công cụ.

### So sánh trước/sau một sự kiện

Nếu được làm lab với runtime thật, ghi snapshot trước và sau một sự kiện duy nhất: tạo network, start container hoặc thay mapping. Dùng ID và thời điểm để liên hệ.

Không snapshot toàn máy rồi restart mọi service để xem “cái gì thay đổi”. Nhiều sự kiện đồng thời làm khó xác định owner.

Tên interface và counter thay đổi là dữ kiện, không tự là lỗi. Một recreate hợp lệ có thể thay veth/IP; policy quản lý phải phù hợp lifecycle ấy.

## 11. Lab mô hình publish không cần Docker

### Mục tiêu và giới hạn

Lab tạo ba namespace và một bridge trong stack mô phỏng node:

```text
pub-client                     pub-node                        pub-app
c0 10.89.1.2/24 ── veth ── n-ext 10.89.1.1/24

                              br-lab 10.89.2.1/24
                                   |
                                  n-app ── veth ── a0 10.89.2.2/24
                                                        listener TCP 8080

Client gọi 10.89.1.1:18080
DNAT trong pub-node → 10.89.2.2:8080
```

`pub-node` là một host mô phỏng trong namespace riêng, không phải network stack thật của Ubuntu đang dùng. Mọi thay đổi nft, bridge và forwarding trong lab được đặt tại các namespace chỉ định.

Lab không tái hiện toàn bộ Docker isolation, direct routing protection, DNS, userland proxy, IPv6 hoặc backend migration. Nó chỉ chứng minh đường DNAT/forward và giới hạn của một deny input.

### Điều kiện

Cần Ubuntu lab với `iproute2`, `nftables`, `iputils-ping` và `netcat-openbsd` phù hợp. Cần quyền tạo network namespace/bridge/veth và nạp rule tại đó.

Network namespace cô lập nhiều tài nguyên mạng nhưng dùng kernel chung, không phải VM sandbox hoàn chỉnh. Không đưa card vật lý vào lab hoặc nới quyền một môi trường đã cấm các thao tác này. [Phạm vi network namespace](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).

Nếu thiếu điều kiện, có thể phân tích sơ đồ và dự đoán kết quả; báo rõ chưa chạy phần thực hành.

### Kiểm tra tài nguyên chưa tồn tại

```bash
ip netns list
ip link show
nft --version
nc -h
```

Nếu đã có `pub-client`, `pub-node`, `pub-app` hoặc tên veth host sắp tạo, không xóa/dùng lại khi chưa biết owner. Chọn bộ tên mới nhất quán hoặc VM mới.

Lab yêu cầu namespace mới, không cần flush ruleset thật. Chạy từng bước và dừng nếu lỗi, không bỏ qua “exists” rồi tiếp tục trên một trạng thái không rõ.

### Tạo namespace và đường ngoài mô phỏng

```bash
sudo ip netns add pub-client
sudo ip netns add pub-node
sudo ip netns add pub-app

sudo ip link add pub-c type veth peer name pub-n
sudo ip link set pub-c netns pub-client
sudo ip link set pub-n netns pub-node

sudo ip -n pub-client link set pub-c name c0
sudo ip -n pub-node link set pub-n name n-ext

sudo ip -n pub-client address add 10.89.1.2/24 dev c0
sudo ip -n pub-client address add 10.89.1.3/24 dev c0
sudo ip -n pub-node address add 10.89.1.1/24 dev n-ext
```

IP phụ .3 dùng cho ca nguồn không được phép ở phần sau. Nó không mô phỏng một attacker thật hoặc chứng minh source IP là danh tính người dùng.

### Tạo bridge và workload

```bash
sudo ip netns exec pub-node ip link add br-lab type bridge
sudo ip -n pub-node address add 10.89.2.1/24 dev br-lab

sudo ip link add pub-na type veth peer name pub-a
sudo ip link set pub-na netns pub-node
sudo ip link set pub-a netns pub-app

sudo ip -n pub-node link set pub-na name n-app
sudo ip -n pub-app link set pub-a name a0
sudo ip -n pub-node link set n-app master br-lab
sudo ip -n pub-app address add 10.89.2.2/24 dev a0

sudo ip -n pub-client link set lo up
sudo ip -n pub-node link set lo up
sudo ip -n pub-app link set lo up

sudo ip -n pub-client link set c0 up
sudo ip -n pub-node link set n-ext up
sudo ip -n pub-node link set br-lab up
sudo ip -n pub-node link set n-app up
sudo ip -n pub-app link set a0 up

sudo ip -n pub-app route add 10.89.1.0/24 via 10.89.2.1
sudo ip netns exec pub-node sysctl -w net.ipv4.ip_forward=1
```

Bridge được tạo trong pub-node, không gắn card hoặc bridge của host thật. Không thêm default route ở client; endpoint publish nằm trên mạng connected của client nên đủ để gửi tới node.

Route app về `10.89.1.0/24` bảo đảm đường phản hồi qua node. Lab không dùng SNAT; app có thể giữ source IP client trong kết nối được DNAT.

### Baseline trước publish

Xem trạng thái:

```bash
sudo ip -n pub-client -br address
sudo ip -n pub-node -br address
sudo ip -n pub-app -br address
sudo ip -n pub-app route

sudo ip netns exec pub-node nft list ruleset
sudo ip netns exec pub-app nft list ruleset
sudo ip netns exec pub-client ping -c 2 -W 1 10.89.1.1
```

Ruleset namespace mới cần có nguồn gốc giải thích được; dự kiến lab chưa tạo table nào. Không lấy output nft không tiền tố namespace trên host thay cho hai view này.

Terminal A mở listener:

```bash
sudo ip netns exec pub-app nc -4 -lk 8080
```

Terminal B kiểm tra:

```bash
sudo ip netns exec pub-app ss -lnt
sudo ip netns exec pub-node nc -4 -zv -w 2 10.89.2.2 8080
```

Phép thử từ node tới app cần pass. Nó xác minh listener và đường nội bộ cơ bản, chưa chứng minh client ngoài publish vào được.

Trong pub-node, `ss -lnt` không có listener netcat ứng dụng 8080 vì listener nằm trong pub-app. Đây là kết quả đúng của mô hình namespace.

Client gọi 18080 trước khi nạp mapping sẽ chưa được chuyển tới app. Không cần tạo một listener local node để làm publish trong bài này.


## 12. Nạp publish mapping và một deny input để so sánh

### Đặt các giả định

Trong lab:

- Client dùng `10.89.1.1:18080`.
- DNAT đưa tới `10.89.2.2:8080`.
- App có listener, route trả lời và không có policy riêng chặn đường.
- pub-node có một rule input drop TCP 18080.
- Forward view có counter cho port trước và sau DNAT.

Policy input ở đây chỉ để chứng minh điểm đặt rule; nó không là firewall production đầy đủ. Không nạp block này vào host thật hoặc table runtime.

### Kiểm tra cú pháp và đối tượng

Chạy tại terminal điều khiển:

```bash
sudo ip netns exec pub-node nft -c -f - <<'NFT'
table ip publish_map_lab {
    chain incoming_map {
        type nat hook prerouting priority -100; policy accept;
        iifname "n-ext" ip daddr 10.89.1.1 tcp dport 18080 counter dnat to 10.89.2.2:8080
    }

    chain outgoing_map {
        type nat hook postrouting priority 100; policy accept;
    }
}

table inet node_view_lab {
    chain node_input {
        type filter hook input priority 0; policy accept;
        tcp dport 18080 counter drop
    }

    chain node_forward {
        type filter hook forward priority 0; policy accept;
        tcp dport 18080 counter
        ip daddr 10.89.2.2 tcp dport 8080 counter accept
        counter
    }
}
NFT
```

`-c` check mà chưa áp. Heredoc nháy tránh Bash mở rộng nội dung; `-f -` đọc từ stdin. Check có thể vẫn cần quyền và khả năng kernel tương ứng.

Nếu lỗi, dừng để đọc thông báo, phiên bản và scope. Không bỏ check rồi nạp để thử may mắn.

### Nạp bản đã kiểm tra

Sau khi check thành công, chạy lại nguyên block trên, bỏ duy nhất `-c` ở lệnh đầu thành:

```text
sudo ip netns exec pub-node nft -f - <<'NFT'
... giữ nguyên nội dung hai table vừa kiểm tra ...
NFT
```

Khối dấu ba chấm chỉ nhắc cách thao tác, không phải nội dung nft cần đưa vào. Phải dùng nguyên hai table trong block đầy đủ ở trên. Không chạy nhiều lần như cơ chế “đảm bảo tồn tại”, vì rule có thể bị lặp hoặc gặp trạng thái đối tượng đã tồn tại.

Đọc lại:

```bash
sudo ip netns exec pub-node nft -a list table ip publish_map_lab
sudo ip netns exec pub-node nft -a list table inet node_view_lab
```

Không dùng flush ruleset để làm lại một table. Trong lab sạch chỉ có các table được bài tạo; nếu state khác, xác minh nguyên nhân trước.

### Tạo kết nối từ client mô phỏng bên ngoài

```bash
sudo ip netns exec pub-client nc -4 -s 10.89.1.2 \
  -zv -w 2 10.89.1.1 18080

sudo ip netns exec pub-node nft list table ip publish_map_lab
sudo ip netns exec pub-node nft list table inet node_view_lab
```

Kết nối mới dự kiến pass dù có deny input TCP 18080. Cần đối chiếu:

| Vị trí | Quan sát dự kiến cho ca publish |
|---|---|
| DNAT prerouting | Mapping được chọn cho luồng phù hợp |
| Input TCP 18080 | Không phải điểm packet DNAT được local-deliver trong ca này |
| Forward TCP 18080 | Không khớp port đích sau DNAT |
| Forward IP app, TCP 8080 | Khớp và counter tăng |
| App listener 8080 | Có thể nhận kết nối |

Counter NAT không nhất thiết tăng một lần cho mỗi packet của phiên. Counter filter cũng không nhất thiết tăng đúng một cho mỗi lần chạy client vì TCP có nhiều packet.

Không kết luận từ một con số tuyệt đối nếu đã tạo traffic khác. Ghi trước/sau và đọc match tại vị trí counter.

### Chứng minh nơi có socket

```bash
sudo ip netns exec pub-node ss -lnt
sudo ip netns exec pub-app ss -lnt
```

Trong mô hình DNAT này, pub-node không cần một socket netcat 18080; app mới có listener 8080. Vì vậy “ss node không có 18080” không chứng minh endpoint publish không hoạt động.

Trong runtime thực, userland proxy có thể tạo listener, nên đừng đảo thành quy tắc “publish không bao giờ có socket host”. Luôn xem mode/implementation.

### Host-local test chưa được mô hình hóa

Block NAT chỉ gắn prerouting cho traffic vào n-ext. Nó không khai báo DNAT output cho client chạy trong pub-node tới địa chỉ của chính node.

Nếu thử từ pub-node tới `10.89.1.1:18080` và không được kết quả giống pub-client, đó không tự là lỗi NAT. Hai nguồn đi qua đường khác mà lab chưa cấu hình tương đương.

Điểm cần giữ là dùng đúng vị trí client của yêu cầu. Bài không dùng một test localhost để đánh giá exposure từ ngoài.

## 13. Thêm policy quản trị riêng trên đường forward

### Chính sách mục tiêu

Giữ mapping do “runtime mô phỏng” sở hữu, thêm một table riêng do “người quản trị mô phỏng” sở hữu: chặn nguồn `10.89.1.3` tới app 8080 qua đường forward, trong khi nguồn .2 vẫn dùng được.

Đây là bài học ownership và điểm enforcement, không phải cấu hình thay thế DOCKER-USER cho mọi Docker. Backend thật phải dùng cơ chế tích hợp phù hợp tài liệu phiên bản.

### Baseline cho nguồn thứ hai

Trước khi thêm guard:

```bash
sudo ip netns exec pub-client nc -4 -s 10.89.1.3 \
  -zv -w 2 10.89.1.1 18080
```

Nó dự kiến pass ở policy lab ban đầu. Như vậy ca âm tiếp theo có baseline: source .3 có đường tới endpoint và app hoạt động.

Nếu baseline fail, không gọi một lần fail sau thêm guard là chứng minh chính sách. Tìm lỗi setup trước.

### Check và nạp guard

```bash
sudo ip netns exec pub-node nft -c -f - <<'NFT'
table inet admin_guard_lab {
    chain guard_forward {
        type filter hook forward priority 10; policy accept;
        iifname "n-ext" ip saddr 10.89.1.3 ip daddr 10.89.2.2 tcp dport 8080 counter drop
    }
}
NFT
```

Sau check thành công, chạy lại đúng block bỏ `-c` để áp. Rule match destination sau DNAT, không phải endpoint 18080 trước đó.

Không chỉnh trực tiếp table `publish_map_lab` hoặc `node_view_lab` để chèn guard. Lab tách tên/phạm vi owner giúp thấy policy quản trị có thể được duy trì riêng khi kiến trúc cho phép.

### Kiểm ca dương và âm bằng luồng mới

```bash
sudo ip netns exec pub-client nc -4 -s 10.89.1.2 \
  -zv -w 2 10.89.1.1 18080

sudo ip netns exec pub-client nc -4 -s 10.89.1.3 \
  -zv -w 2 10.89.1.1 18080

sudo ip netns exec pub-node nft list table inet node_view_lab
sudo ip netns exec pub-node nft list table inet admin_guard_lab
```

Nguồn .2 dự kiến pass; nguồn .3 dự kiến timeout do drop. Rule accept ở base chain priority 0 không bỏ qua chain guard priority 10.

Điều này không mâu thuẫn: accept kết thúc base chain hiện tại, còn một chain sau có thể drop. Các priority khác nhau được chọn có chủ đích; không dựa vào thứ tự tên table hoặc hai chain cùng priority. [Cách đánh giá ruleset và verdict nftables](https://netfilter.org/projects/nftables/manpage.html).

Guard chỉ chặn chiều/tuple đã mô tả. Nó không là default-deny hoàn chỉnh cho mọi dịch vụ hoặc mọi source và không kiểm authentication ứng dụng.

### Gỡ riêng guard và xác nhận

Trước tiên xem đúng table:

```bash
sudo ip netns exec pub-node nft list table inet admin_guard_lab
```

Chỉ khi xác nhận table thuộc lượt lab này:

```bash
sudo ip netns exec pub-node nft delete table inet admin_guard_lab
sudo ip netns exec pub-client nc -4 -s 10.89.1.3 \
  -zv -w 2 10.89.1.1 18080
```

Nguồn .3 dự kiến pass lại vì mapping và app không bị xóa. Không flush mọi table để gỡ một guard.

Nếu kết quả khác, kiểm tra listener vẫn sống, tuple mới, bảng route và table còn lại. Không mở rộng policy host thật để sửa một phép thử namespace.

### Những kết luận lab cho phép

Có thể kết luận trong topology này:

- Publish được thực hiện bằng DNAT vào workload.
- Deny input node không lọc đường forward đã đổi đích.
- Match port host sau DNAT không tương đương match port workload.
- Một policy drop đúng đường có thể hạn chế traffic dù chain trước accept.
- Gỡ policy riêng không đòi hỏi xóa state của owner mapping.

Không thể kết luận tất cả Docker/Kubernetes/rootless có cùng tên chain, priority hoặc direct routing policy. Lab là mô hình packet, không là implementation đầy đủ của runtime.

## 14. Chẩn đoán sự cố có container hoặc công cụ mạng

### “Deny port rồi mà vẫn vào được”

Xác định endpoint đang gọi: host port, container IP, proxy hostname hay node/service IP. Ghi protocol và family.

Xem đường local input hay forward sau NAT; kiểm tra rule có match source/interface thật không. Tìm allow rộng và các path khác, kể cả IPv6 hoặc proxy công bố lại.

Không tăng số deny input khi packet không đi input. Cũng không tuyên bố UFW bị tắt chỉ từ kết quả đó.

### “Không thấy listener host nhưng port hoạt động”

Có thể endpoint được thực thi bằng NAT/forward, hoặc listener thuộc namespace khác. Kiểm tra runtime port mapping, workload listener và ruleset đúng stack.

Ngược lại, thấy một proxy listener host chưa cho biết backend app khỏe. Cần kiểm endpoint sau proxy và chức năng ứng dụng.

Không dùng một `ss` view duy nhất để tổng hợp toàn hệ có nhiều namespace.

### “Container ra Internet được nhưng dịch vụ không vào được”

Egress có thể dùng SNAT/masquerade và state trả lời, trong khi inbound mới cần publish/route/filter riêng. Hai yêu cầu khác nhau.

Xem app bind, mapping, host IP binding, policy ngoài host và đường forward. Không bật privileged hoặc host network như biện pháp mặc định.

### “Cài Docker xong máy không còn làm router”

Một backend/cấu hình có thể bật forwarding và đặt forward policy theo yêu cầu isolation của runtime. Transit traffic không thuộc Docker có thể bị ảnh hưởng nếu host trước đó còn làm router.

So sánh trước/sau, backend và owner. Không đặt toàn bộ forward accept chỉ để restore một đường; định nghĩa traffic router cần được cho và điểm phối hợp được hỗ trợ.

Đây là lý do cần inventory các vai trò khác của host trước khi cài/đổi runtime, không chỉ nhìn danh sách container.

### “Reload firewall làm container mất mạng”

Có thể một manager đã nạp lại state với phạm vi rộng hoặc xóa rule do runtime cần. Cũng có thể zone/interface association thay đổi.

Xác định thay đổi cụ thể bằng snapshot/events và nguồn cấu hình. Không biến restart Docker thành cron chữa bệnh nếu nguyên nhân ownership chưa được xử lý.

Khôi phục cần tôn trọng cả policy host lẫn runtime. Không chỉ nạp lại dump cũ ghi đè mọi thay đổi hợp pháp đang có.

### “Restart runtime làm mất rule tự thêm”

Nếu rule được chèn vào vùng runtime sở hữu, việc bị tạo lại theo ý định runtime là điều có thể xảy ra. Chuyển thay đổi sang nguồn/điểm mở rộng được hỗ trợ và có persistence rõ.

Không chống manager bằng hai tiến trình cùng liên tục ghi rule ngược nhau. Điều đó tạo race và khoảng thời gian policy không đúng.

### “Container cùng host được, khác host không được”

Các đường có thể khác: bridge local so với overlay/routing underlay, tunnel port, MTU, policy node hoặc cloud firewall. Một ca local pass chưa kiểm đường liên host.

Xem dataplane/CNI và test từ nguồn phù hợp. Không mở toàn bộ port trên mọi node theo phỏng đoán để làm overlay hoạt động.

### “DNS container lỗi nhưng TCP tới IP được”

Có thể vấn đề ở DNS resolver/path, rule DNS trong namespace, network attachment hoặc cấu hình runtime. Đừng mở toàn incoming host chỉ vì một truy vấn tên fail.

Tách DNS, routing, TCP connect và ứng dụng. Một failure name resolution xảy ra trước lúc thử TCP tới địa chỉ cuối.

### “Chỉ hostname hoặc IPv6 có lỗi”

Client có thể chọn AAAA, publish binding IPv6 khác IPv4 hoặc đường proxy IPv6-to-IPv4 có đặc tính riêng. Ghi địa chỉ thật.

Không gọi test IPv4 một lần là kiểm dual-stack. Không xóa/tắt IPv6 để né ca chưa hiểu.

### “Không thấy rule quen thuộc trong Kubernetes”

Kiểm mode kube-proxy hoặc dataplane thay thế trước. IPVS/eBPF/native nftables có thể không hiện theo snippet iptables bạn đang tìm.

Xem API object chưa đủ chứng minh enforcement; xem controller/plugin có xử lý không và phép thử thực tế. Không sửa chain KUBE-* trực tiếp làm cấu hình lâu dài.

### “Rule có counter nhưng ứng dụng vẫn hỏng”

Counter chỉ chứng minh packet tới và khớp tại vị trí đó. Chain sau, return path, MTU, proxy/backend hoặc authentication vẫn có thể gây lỗi.

TCP connect thành công chưa là phép kiểm HTTP/SSH/database đầy đủ. Khi đã vượt lớp mạng cần thiết, chuyển sang log/protocol ứng dụng thay vì tiếp tục mở firewall.


## 15. Thay đổi policy theo đúng nguồn quản lý

### Viết yêu cầu có thể review

Thay vì “chặn container khỏi Internet”, nêu rõ:

- Workload nào, network mode và runtime nào?
- Chặn ingress mới, egress mới hay cả hai?
- Endpoint host publish, IP workload hay Service/proxy?
- Nguồn/đích, protocol và port nào cần cho phép?
- DNS, thời gian, health check, registry hoặc dịch vụ phụ thuộc nào cần?
- IPv4/IPv6 và đường VPN/cloud nào thuộc phạm vi?
- Ai quản lý rule và ai kiểm chứng kết quả?

Một yêu cầu có đủ trường giúp tránh rule drop rộng làm mất cả đường quản trị hoặc các container khác.

### Chọn nguồn chân lý

| Thay đổi | Nguồn thường cần review |
|---|---|
| Bỏ host publish không cần | Cấu hình tạo workload/Compose/controller |
| Thu hẹp host IP binding | Cấu hình publish của workload |
| Giới hạn nguồn qua backend runtime | Điểm policy tùy biến được runtime hỗ trợ |
| Điều chỉnh host service | Manager firewall host và cấu hình listener |
| Policy Pod | NetworkPolicy/plugin hoặc cơ chế cluster được chọn |
| Zone của interface quản lý | firewalld/connection profile theo owner |
| Route/tunnel thay đường vào | Cấu hình network/VPN phù hợp |
| Firewall cloud | Policy/attachment/IaC ngoài VM |

Bảng không thay tài liệu từng deployment. Nó giúp hỏi đúng owner thay vì chọn một chain nhìn thấy trong output làm nơi sửa.

### Một thay đổi tại một thời điểm

Giữ baseline và ca test tái hiện. Thay một yếu tố có lý do, xem state/runtime mới rồi kiểm dương/âm.

Không đồng thời đổi bind IP, backend, route, UFW và app port để “làm cho thông”. Nếu pass, bạn sẽ khó biết ngoại lệ nào thật sự cần và dễ để lại phạm vi rộng.

Thay backend hoặc network driver là thay đổi kiến trúc, không cùng mức với gỡ một host publish không cần. Cần kế hoạch phù hợp, workload list và rollback.

### Lưu cấu hình và xử lý lifecycle

Một container recreate phải nhận lại publish/network policy mong muốn từ nguồn triển khai. Không chỉ sửa một instance đang chạy rồi quên file/controller.

Một policy runtime cần được tạo đúng lúc và gỡ đúng lúc, với tên/ID không va chạm owner khác. Tránh phụ thuộc vào IP container tạm nếu chưa có cơ chế cập nhật.

Kiểm tra các sự kiện có liên quan: recreate workload, restart manager, reconnect VPN/network và reboot nếu phạm vi công việc yêu cầu. Không chạy tất cả các sự kiện phá gián đoạn trên production chỉ để “kiểm cho chắc”; dùng lab và cửa sổ phù hợp.

### Rollback giữ các vai trò khác

Trước thao tác, ghi host còn làm VPN gateway, router VM hay node cluster không. Một restore toàn ruleset cũ có thể xóa thay đổi hợp pháp của các owner đang hoạt động.

Phương án rollback tốt khôi phục ý định của đúng nguồn và đúng phạm vi. Không dùng flush/reset hoặc dừng daemon chung như một nút hoàn nguyên cho một rule nhỏ.

Nếu thay đổi ảnh hưởng kết nối quản trị, giữ đường console/khôi phục và test một kết nối mới trước khi đóng session đang dùng.

## 16. Bảng kiểm thử cho một dịch vụ container

### Chọn những nguồn thật sự có ý nghĩa

| Nguồn test | Điều có thể kiểm | Điều chưa tự kiểm |
|---|---|---|
| Bên trong container | Listener và đường local ứng dụng | Exposure từ host/mạng ngoài |
| Host tới IP workload | Đường host → workload | Publish mapping từ ngoài |
| Host tới loopback publish | Đường local publish/proxy | Đường ingress từ interface ngoài |
| Máy ngoài được phép | Exposure đúng vùng nguồn | Policy giữa các workload khác |
| Máy ngoài không được phép | Giới hạn nguồn theo đường đó | Mọi alternate path/IPv6 |
| Workload cùng network | Kết nối east-west cục bộ | Kết nối khác node/network |
| Workload khác vùng | Isolation theo topology | Chính sách của nguồn chưa thử |

Không buộc phải thực hiện mọi hàng nếu chúng không thuộc yêu cầu hoặc chưa có lab. Ghi phần chưa thử và giới hạn kết luận.

### Dương và âm có baseline

Một ca âm hữu ích cần biết endpoint có thể hoạt động trong điều kiện khác tương ứng. Lab source .3 pass trước guard rồi fail sau guard là một ví dụ.

Nếu một port không có listener từ đầu, connect fail không chứng minh firewall đã chặn. Nếu client dùng sai địa chỉ, ca âm cũng không chứng minh policy đúng.

Đối với UDP, status “đã gửi” không thay payload/phản hồi/counter phía nhận. Đối với TCP, connect pass chưa chứng minh user được ứng dụng cấp quyền.

### Kết nối mới và state

NAT mapping, established allow, connection pool hoặc proxy reuse có thể làm một socket cũ không phản ánh policy cho luồng mới. Ghi cách tạo kết nối mới và endpoint thực.

Không flush mọi conntrack để có môi trường test sạch. Chọn client test riêng, dừng đúng session lab và kiểm tuple khi cần.

Nếu yêu cầu là thu hồi cả session đang tồn tại, thiết kế thao tác đó riêng theo runtime/ứng dụng và policy; không suy rằng xóa allow mới tự ngắt mọi session.

### Phép kiểm sau lifecycle

Với workload lab được cấp, sau recreate phải kiểm lại mapping, namespace IP/mode và ca test. Với manager reload, kiểm policy tùy biến còn được duy trì đúng nguồn.

Không chỉ so số dòng ruleset. Một ruleset có cấu trúc khác có thể vẫn đúng chính sách; ngược lại một rule cùng tên có thể chứa địa chỉ cũ và không còn tác dụng.

Bằng chứng nên gắn với kết quả đường truy cập cùng state giải thích được, không chỉ ảnh chụp CLI.

## 17. Bài thực hành quan sát runtime đã có

Phần này không bắt buộc cài hay chạy thêm container. Chỉ quan sát một workload/network được giao trong môi trường lab hoặc hệ có quyền read-only tương ứng.

### Nhiệm vụ

1. Ghi Docker context/daemon thực tế và phiên bản server nếu dùng Docker.
2. Đọc network mode, network attachment và publish bindings của đúng workload.
3. Phân biệt image EXPOSE với mapping thực.
4. Xác định listener trong đúng stack bằng cách được cấp.
5. Vẽ endpoint trước và sau chuyển đổi hoặc proxy.
6. Liệt kê owner host firewall, runtime và công cụ VPN/VM liên quan.
7. Xác định backend mà rule tùy biến sẽ phải phối hợp.
8. Lập bảng ca test dương/âm theo nguồn, protocol và family.
9. Ghi những điều chưa quan sát được thay vì tự tạo policy mới.

Không gọi `docker inspect` toàn bộ mọi workload để tìm bí mật hoặc thông tin không cần. Chọn field và tài nguyên trong phạm vi đã cấp.

### Câu hỏi phân tích

Nếu port publish là loopback nhưng reverse proxy host công bố nó, nguồn ngoài có thể vào ứng dụng qua proxy không? Có: binding trực tiếp và đường proxy là hai endpoint cần xem riêng.

Nếu workload không publish nhưng một container cùng network vào được, có phải firewall đã “rò rỉ Internet” không? Chưa: phạm vi cùng network khác nguồn ngoài. Cần đọc policy east-west và yêu cầu isolation.

Nếu một container dùng host network, có nên tìm IP bridge của nó để viết rule không? Không theo giả định đó; xác minh listener và network stack host.

### Không tạo workload chỉ để khớp hướng dẫn

Nếu chưa có runtime/image tin cậy trong lab, namespace model của bài đã đủ cho mục tiêu packet. Không cần pull image tùy ý hoặc cấp privileged.

Nếu tổ chức muốn một lab Docker thực, cung cấp trước image/phiên bản đã duyệt, cấu hình listen, giới hạn tài nguyên, mạng VM riêng và cách dọn. Kiểm thử cần dựa trên các dữ kiện đó, không giả định một tag latest luôn cùng hành vi.

## 18. Kết thúc lab namespace và ghi nhận

### Dừng đúng tác vụ

Dùng Ctrl+C ở listener pub-app và các client tương tác/monitor đã mở. Kiểm tra tác vụ còn lại:

```bash
sudo ip netns pids pub-client
sudo ip netns pids pub-node
sudo ip netns pids pub-app
```

Nếu còn PID, xác định owner và công việc trước khi dừng. Không killall hoặc xóa mọi namespace của host để giải phóng tên.

Xóa tên namespace không tự là bằng chứng mọi process giữ tham chiếu đã kết thúc. Dừng tác vụ lab trước để vòng đời tài nguyên rõ.

### Xóa đúng namespace

Chỉ khi ba tên thuộc lượt lab này và không còn tác vụ cần giữ:

```bash
sudo ip netns delete pub-client
sudo ip netns delete pub-node
sudo ip netns delete pub-app
ip netns list
```

Bridge, veth, route và rule lab được giải phóng theo vòng đời tài nguyên khi không còn tham chiếu. Không cần reset UFW hoặc flush host ruleset.

Nếu một bước setup thất bại để lại veth host, kiểm kê tên/owner của phần lab trước khi dọn riêng. Không xóa toàn bộ bridge/veth vì runtime thật cũng dùng chúng.

### Báo cáo

```text
Máy / kernel / phiên bản:
Phạm vi quan sát: host thật, runtime hay namespace model:
Runtime context và backend nếu đã kiểm:
Network mode và owner:
Listener workload:
Host publish endpoint:
Tuple trước/sau NAT hoặc proxy:
Hook/chain nơi policy được đánh giá:
Baseline trước policy:
Kết quả deny input:
Kết quả guard forward cho nguồn .2 và .3:
Counter hoặc bằng chứng ứng dụng:
Lifecycle đã thử:
Phần chưa kiểm chứng:
Tài nguyên đã dừng/dọn:
```

Không ghi “đã kiểm Docker firewall” nếu chỉ làm namespace model. Không ghi “IPv6 an toàn” nếu chưa có ca IPv6. Một báo cáo đúng giới hạn giúp người sau áp dụng kiến thức mà không suy quá dữ kiện.

## 19. Tình huống tự kiểm tra

Tự trả lời trước khi đọc phần đối chiếu.

### Đề bài

**1. EXPOSE và publish.** Image ghi EXPOSE 8080 nhưng không có mapping host. Có đủ căn cứ nói mọi máy ngoài vào được 8080 không?

**2. Bind loopback trong app.** Ứng dụng container chỉ listen 127.0.0.1:8080 bên trong namespace. Publish host 18080 tới 8080 có tự sửa bind không?

**3. Deny input không tác dụng.** Cổng publish DNAT tới workload vẫn dùng được dù deny host input cùng host port. Cần xem đường nào?

**4. Port sau DNAT.** Host publish 18080 → container 8080. Một rule ở forward chỉ match destination port 18080 không tăng counter. Vì sao?

**5. Không có socket host.** Client ngoài tới port publish được, nhưng ss trên host không thấy ứng dụng listen port đó. Có thể kết luận output mâu thuẫn không?

**6. Localhost pass.** Curl từ host tới localhost publish thành công. Có đủ chứng minh nguồn ngoài bị giới hạn đúng không?

**7. iptables version nf_tables.** Chuỗi version có nf_tables. Có thể suy Docker chắc đang dùng native nftables backend không?

**8. DOCKER-USER ở mọi backend?** Người vận hành tạo một chain tên DOCKER-USER trong native nftables rồi thêm rule. Tên đó có tự làm Docker gọi chain không?

**9. Tắt runtime tạo rule.** Cấu hình iptables=false có phải cách đơn giản để giữ mọi chức năng Docker nhưng giao toàn bộ lọc cho UFW không?

**10. Recreate mất rule.** Rule chèn trực tiếp vào table runtime biến mất khi container/network được tạo lại. Nên làm cron thêm lại hay tìm điểm tích hợp?

**11. VPN đổi đường vào.** Source quản trị không đổi nhưng interface sau giải mã là wg0 thay card public. Rule interface cũ có chắc còn khớp không?

**12. Kubernetes YAML đã tạo.** Object NetworkPolicy tồn tại trong API nhưng plugin không hỗ trợ enforcement. Có thể coi Pod đã được cô lập chưa?

**13. Rootless khác rootful.** Một user dùng runtime rootless, admin lại xem DOCKER-USER của daemon rootful. View đó có đủ để kết luận policy runtime user không?

**14. Hai chain.** Chain runtime accept packet ở priority 0; chain guard riêng drop cùng packet ở priority 10. Tại sao connect vẫn fail?

**15. Rule trước/sau restart.** Sau một manager reload, container mất egress. Có nên flush rồi restart mọi dịch vụ để “làm sạch” không?

**16. Test cùng network.** Hai container cùng network liên lạc được dù không có host publish. Điều này có tự chứng minh exposure Internet không?

**17. Context remote.** Docker CLI trỏ daemon khác máy terminal. Vì sao ghép docker inspect với nft local có thể cho kết luận sai?

**18. Counter allow và HTTP lỗi.** Counter forward allow tăng, TCP pass nhưng ứng dụng trả 403. Mở firewall rộng hơn có giải quyết đúng lớp không?

### Đối chiếu

**1.** Không. EXPOSE là metadata, còn mapping, route, network mode và policy quyết định đường truy cập. Listener thật cũng cần được kiểm.

**2.** Không. Bind thuộc namespace ứng dụng; packet tới interface container không tự thành loopback của app. Sửa cấu hình listen theo thiết kế, không mở thêm source.

**3.** Xem DNAT, quyết định route và forward policy tới namespace workload. Input có thể không nằm trên đường đó.

**4.** Packet sau DNAT có port đích 8080 trong mô hình này. Muốn xét endpoint gốc cần cơ chế phù hợp; không đặt nhầm port tại hook sau chuyển đổi.

**5.** Không. NAT/forward không nhất thiết cần socket ứng dụng host. Nhưng một implementation proxy có thể có socket, nên phải xác minh mode thực.

**6.** Chưa. Host-local path khác ingress ngoài. Cần test nguồn được phép và ngoài scope theo protocol/family yêu cầu.

**7.** Không. Đó có thể chỉ là frontend iptables-nft. Xem lựa chọn backend runtime, phiên bản và ruleset owner.

**8.** Không. Tên chain không tạo hook/luồng gọi. Native backend có cơ chế policy tùy biến khác theo tài liệu.

**9.** Không. Nếu thiếu thiết kế thay thế, NAT/egress/isolation có thể hỏng hoặc đổi exposure. Đây là thay đổi kiến trúc, không là cờ chữa xung đột đơn giản.

**10.** Tìm nguồn cấu hình và điểm tích hợp được hỗ trợ. Hai vòng lặp tranh ghi state không tạo một policy dễ kiểm chứng.

**11.** Không. Cần xem lớp packet sau giải mã, route và namespace. Allow outer VPN transport khác allow inner dịch vụ quản trị.

**12.** Chưa. Policy cần plugin thực thi và phép thử tương ứng. API object tồn tại không đủ chứng minh dataplane.

**13.** Không. Hai daemon/datapath có thể khác. Ghi context, helper, network mode và điểm nhận port của runtime thật.

**14.** Accept ở base chain hiện tại không bỏ qua chain sau; drop đúng đường có thể kết thúc xử lý. Thứ tự dựa priority, không tên table.

**15.** Không. So state trước/sau và xác định owner đã xóa/đổi gì; khôi phục đúng phạm vi và nguồn. Flush có thể phá thêm VPN/VM/runtime.

**16.** Không. Cùng network là một phạm vi khác. Đánh giá yêu cầu east-west và exposure ngoài riêng.

**17.** Mapping/listener thuộc daemon remote, còn nft local thuộc stack máy khác. Xác minh endpoint của từng tool trước khi nối bằng chứng.

**18.** Không theo dữ kiện đó. HTTP 403 thường là kết quả lớp ứng dụng/proxy đã xử lý request; cần kiểm authentication/authorization và cấu hình ứng dụng phù hợp.

## 20. Mô hình cần giữ khi quản trị

Luôn xác định workload, network mode, endpoint và đường packet trước khi viết rule. Container và công cụ mạng có thể tạo route, NAT, zone và policy ngoài những lệnh firewall host vừa nhập.

Giữ ranh giới owner rõ, thay ở nguồn cấu hình được hỗ trợ và kiểm bằng kết nối mới từ đúng vùng nguồn. Dùng counter/listener/tuple để giải thích kết quả; một lệnh status hoặc một test localhost không đại diện toàn hệ nhiều namespace.

Kết luận tốt phải chỉ ra packet được công bố tới đâu, đã đổi địa chỉ/cổng ở điểm nào, policy nào thực sự xét nó và thành phần nào sẽ duy trì policy sau lifecycle của workload.
