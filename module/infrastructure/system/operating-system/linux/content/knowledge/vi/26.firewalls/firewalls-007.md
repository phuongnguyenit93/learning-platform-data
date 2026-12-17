# Phân biệt firewall máy chủ, router, NAT và security group

Một kết nối tới máy chủ có thể đi qua router, NAT, firewall mạng, security group rồi firewall trong hệ điều hành. Các thành phần này cùng ảnh hưởng khả năng truy cập nhưng không làm cùng một việc. Cho phép ở một lớp không sửa được route thiếu ở lớp khác; có NAT không thay thế chính sách cho phép truy cập; security group không khởi động ứng dụng trong Ubuntu.

Bài học xây một mô hình đủ rõ để người quản trị xác định thành phần nào cần kiểm tra trước. Ubuntu là môi trường thực hành cho firewall/router Linux; phần cloud dùng các ví dụ được gắn tên nhà cung cấp. Bài không yêu cầu tạo tài nguyên cloud hoặc thay rule của máy production.

Sau bài này, người học có thể:

- Phân biệt định tuyến, chuyển đổi địa chỉ và kiểm soát lưu lượng.
- Xác định local input, local output và forward trên máy Linux.
- Giải thích SNAT, DNAT, port forwarding và quan hệ với đường trả lời.
- So sánh firewall host với security group theo điểm thực thi, phạm vi và nguồn cấu hình.
- Đọc khác biệt giữa security group AWS, network ACL AWS và NSG Azure mà không suy rộng tên gọi.
- Phân tích đường truy cập VM, máy sau NAT và backend sau proxy.
- Thực hành routing, firewall router và firewall server trong network namespace riêng.
- Dùng bằng chứng từ route, listener, counter và kết nối mới để khoanh vùng lỗi.

Các địa chỉ public dạng `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và IPv6 `2001:db8::/32` trong ví dụ là địa chỉ phục vụ tài liệu. Dải `10.77...` được dành riêng cho lab cô lập của bài, không dùng để thay route mạng thật.

## 1. Bốn câu hỏi khác nhau trên cùng một đường kết nối

### Router: đi đâu?

Router chọn đường chuyển tiếp giữa các mạng theo thông tin định tuyến và các chính sách liên quan. Nó giải quyết câu hỏi next hop/interface nào phù hợp cho packet.

Một route tồn tại không tự cho phép traffic qua mọi firewall. Ngược lại, một rule allow không tự tạo route hoặc bật chức năng chuyển tiếp IP.

Router có thể là thiết bị mạng riêng, một dịch vụ cloud hoặc một máy Linux có nhiều interface và cấu hình thích hợp. “Router” là vai trò, không nhất thiết một hộp phần cứng duy nhất.

### NAT: đổi trường địa chỉ/port nào?

NAT biến đổi địa chỉ, và trong một số trường hợp port, theo mapping. Nó giúp giải quyết yêu cầu như nhiều máy private chia sẻ một địa chỉ ra ngoài hoặc công bố một cổng tới server bên trong.

NAT không xác thực người dùng và không tự mô tả ai có quyền truy cập ứng dụng. Một cơ chế NAT có thể làm inbound tự phát không tới được host private nếu không có mapping/đường phù hợp, nhưng đó chưa phải một chính sách bảo mật đầy đủ.

### Firewall: cho qua hay chặn?

Firewall đánh giá lưu lượng theo điều kiện/policy. Nó có thể lọc theo IP, giao thức, port, interface, trạng thái và những khả năng khác của sản phẩm.

Firewall có thể nằm trên router, trên server, ở hypervisor/cloud hoặc một appliance riêng. Vì vậy “router” và “firewall” không phải hai thiết bị bắt buộc tách biệt; chúng là hai chức năng cần phân biệt dù có thể cùng thực thi ở một nơi.

### Security group: kiểm soát theo đối tượng cloud nào?

Security group là tên một loại chính sách lọc lưu lượng trong một số nền tảng cloud. Cần biết nó gắn với tài nguyên/interface nào, có stateful không, thứ tự rule ra sao và các group kết hợp thế nào.

Không giả định security group luôn giống một file nftables trên Ubuntu. Nó có control plane và điểm thực thi do nền tảng quản lý, nằm ngoài một phần quyền nhìn thấy của VM.

### Bảng so sánh

| Thành phần | Việc chính | Nó không tự làm |
|---|---|---|
| Router | Chọn và chuyển packet giữa các mạng | Cấp quyền user, tạo listener, mặc định NAT |
| NAT | Biến đổi địa chỉ/port theo mapping | Xác thực ứng dụng, thay toàn bộ firewall |
| Firewall host | Lọc ở network stack/phạm vi host được quản lý | Sửa security group, route cloud hoặc trạng thái ứng dụng |
| Security group | Lọc traffic của tài nguyên cloud theo ngữ nghĩa nhà cung cấp | Cài firewall Ubuntu, tạo route, mở daemon |
| Proxy/load balancer | Kết thúc hoặc chuyển tiếp kết nối theo chế độ sản phẩm | Mặc định bảo toàn mọi địa chỉ client ở mọi lớp |

Một sản phẩm có thể kết hợp nhiều hàng. Khi chẩn đoán vẫn phải tách câu hỏi chức năng.

## 2. Vẽ đường packet trước khi sửa rule

### Một đường trực tiếp đơn giản

```text
Client
  |
Router nguồn
  |
Mạng trung gian
  |
Router đích / policy cloud nếu có
  |
Firewall host
  |
Socket và ứng dụng
```

Đây là sơ đồ logic. Một kiến trúc thật có thể thêm NAT, tunnel, reverse proxy, container bridge hoặc firewall subnet. Không cần vẽ mọi switch vật lý, nhưng phải có các điểm làm thay đổi route, địa chỉ hoặc quyết định cho qua.

### Chiều đi và chiều về

TCP cần cả yêu cầu và phản hồi. Ví dụ:

```text
Chiều đi:
192.0.2.10:53000  →  198.51.100.20:443

Chiều về:
198.51.100.20:443  →  192.0.2.10:53000
```

Destination port dịch vụ và port động của client đảo vai trò ở chiều về. Với firewall stateless, policy chiều về cần được tính riêng. Với firewall stateful, phần trả lời có thể được cho phép theo trạng thái, nhưng vẫn cần route và đường mạng.

Không mở dải port động incoming từ toàn Internet trên mọi server chỉ vì thấy client dùng source port động. Chọn đúng điểm thực thi và ngữ nghĩa stateful/stateless.

### Địa chỉ ở mỗi điểm có thể khác

Qua SNAT, nguồn thay đổi. Qua DNAT, đích thay đổi. Qua proxy kết thúc TCP, backend có thể nhận một kết nối hoàn toàn mới từ proxy.

Do đó bảng điều tra cần có:

| Điểm quan sát | Nguồn nhìn thấy | Đích nhìn thấy | Chiều/hook | Owner chính sách |
|---|---|---|---|---|
| Trước NAT | Tuple gốc | Tuple gốc | Theo topology | Router/firewall ngoài |
| Sau NAT | Có thể đã đổi | Có thể đã đổi | Theo vị trí NAT | NAT/firewall |
| Interface VM | Tuple nền tảng giao vào VM | IP local VM thực tế | Input/forward | Hệ điều hành |
| Backend sau proxy | Có thể là IP proxy | Backend IP/port | Kết nối backend | Proxy và host |

Không dùng một IP “người dùng biết” cho tất cả dòng mà không kiểm chứng.

### Một allow không vượt mọi lớp

Muốn một kết nối mới thành công, các điều kiện liên quan trên đường phải cùng thỏa. Security group allow và host drop vẫn fail. Host allow nhưng route không tới được cũng fail.

Một deny ở điểm thật sự nằm trên đường có thể dừng lưu lượng. Tuy nhiên một rule deny ở sai interface/namespace/hook không có tác dụng với đường đang thử.

Không giải thích tổng policy bằng cách đếm số allow và deny. Phải biết packet có đi qua rule không, rule nào được xét trước và state nào được dùng.

## 3. Firewall máy chủ trên Ubuntu

### Phạm vi host

Firewall host thực thi policy tại network stack của máy/namespace đang xét. Nó có thể bảo vệ dịch vụ local, hạn chế traffic do host phát ra hoặc lọc traffic chuyển tiếp nếu máy có vai trò router.

UFW, firewalld, nft và các công cụ khác có thể là nguồn quản lý. Không cài/start một manager mới trên host đang có owner khác chỉ để có cùng lệnh như ví dụ.

Một lệnh status của một frontend không phải toàn bộ audit mọi cơ chế mạng. `ufw inactive` chưa chứng minh các rule khác, security group hoặc firewall ngoài đều tắt.

### Input, output và forward

Trong mô hình IP cơ bản:

- Packet tới socket của chính Linux đi đường input.
- Packet do tiến trình local tạo đi đường output.
- Packet được Linux chuyển sang host khác đi đường forward.

Rule input cho SSH vào router không tự cho phép client đi xuyên router tới SSH của server phía sau.

Tương tự, máy chạy container có thể nhận packet rồi DNAT/forward vào namespace khác. Cần xét network mode và routing thay vì mặc định mọi port được truy cập qua host input.

### Rule không tạo listener

Trước khi đổ lỗi firewall:

```bash
hostname
ip -br address
ip route
ip -6 route
sudo ss -lntup
```

Một listener `127.0.0.1:8080` không được remote vào trực tiếp chỉ nhờ allow 8080. Một wildcard listener có thể rộng hơn yêu cầu nếu firewall không giới hạn; cả bind và policy cần được đánh giá.

Nếu ứng dụng không chạy hoặc cấu hình sai port, security group và firewall host đúng vẫn không tạo được phản hồi dịch vụ.

### Quản trị và persistence

Host policy có thể được thay runtime hoặc qua cấu hình lưu. Rule trực tiếp do admin thêm có thể mất khi manager reload, hoặc conflict với container/VPN.

Nguồn cấu hình phải có owner, review và cách khôi phục. Không dùng `nft flush ruleset` hoặc `ufw reset` để “loại firewall khỏi phép thử” trên server thật; thay đổi rộng đó có thể xóa kiểm soát và phá mạng khác.

Bài chỉ nạp rule thay đổi trong namespace lab. Nó không thay firewall host đang dùng.

## 4. Router và forwarding trên Linux

### Route khác forwarding switch

Route cho biết next hop/interface. Linux còn có cấu hình cho phép chuyển packet giữa interface. Với IPv4, `net.ipv4.ip_forward` là một biến quan trọng của vai trò này.

Đọc trên host được phép quan sát:

```bash
sysctl net.ipv4.ip_forward
ip route
```

Giá trị 1 không chứng minh mọi traffic được forward, vì còn route, firewall và đường trả lời. Giá trị 0 cũng không cấm ứng dụng local tạo kết nối riêng.

Thay biến này có tác động tới vai trò mạng và các tham số liên quan; không bật toàn host để sửa một lỗi không rõ nguyên nhân. Lab sau chỉ đặt trong namespace router riêng. [Mô tả ip_forward của kernel Linux](https://docs.kernel.org/networking/ip-sysctl.html).

### Router có thể không NAT

Hai subnet private có route hai chiều hoàn toàn có thể trao đổi qua router mà giữ địa chỉ nguồn gốc, không cần NAT. Router giữa các subnet doanh nghiệp cũng thường có các policy định tuyến/lọc riêng.

NAT là lựa chọn khi bài toán địa chỉ/đường trả lời cần, không phải bước bắt buộc để mọi router hoạt động.

Nếu không có route về nguồn, thêm NAT có thể làm một ca test chạy được bằng cách đổi nguồn thành địa chỉ router. Nhưng làm vậy cũng đổi khả năng phân biệt client và policy ở server; cần quyết định thiết kế thay vì che lỗi route.

### Router cũng là một host

Router có thể có SSH, DNS, API hoặc giao thức điều khiển chạy local. Policy bảo vệ chính router dùng đường local input/output, khác policy transit forward.

Một router cho phép forward TCP 443 không có nghĩa nó tự mở một web server local 443. Một server không cho forward cũng vẫn có thể phục vụ web local.

Hỏi “packet đích là máy này hay máy phía sau?” trước khi chọn chain/policy.

### Return path và định tuyến bất đối xứng

Chiều về có thể đi đường khác chiều đi. Điều đó không luôn sai ở lớp IP, nhưng có thể xung đột với firewall stateful, NAT hoặc reverse-path validation ở những điểm cụ thể.

Không tắt kiểm tra reverse path toàn máy như bước đầu tiên. Xác định topology, bảng route và thiết kế luồng trước.

Trong lab, dùng đường hai chiều rõ để học chức năng. Những kiến trúc nhiều router, VPN và cân bằng đường cần phân tích riêng.


## 5. NAT, SNAT, DNAT và port forwarding

### SNAT đổi nguồn

Ví dụ khái niệm một client private đi ra ngoài:

```text
Trước SNAT:
10.10.1.25:53000 → 198.51.100.20:443

Sau SNAT:
203.0.113.5:61000 → 198.51.100.20:443
```

Thiết bị NAT lưu mapping phù hợp để đưa phản hồi về client. Port có thể được giữ hoặc đổi tùy triển khai/tình trạng mapping; không giả định luôn trùng.

Server ngoài nhìn thấy nguồn đã NAT. Một allowlist theo nguồn ở server cần biết source tại điểm đó, không dùng IP private của client nếu nó không đi nguyên tới server.

Masquerade là một hình thức SNAT tiện khi chọn địa chỉ theo interface ra. Nó không đồng nghĩa “cho phép mọi traffic đi qua”; lọc và routing vẫn cần riêng.

### DNAT đổi đích

Ví dụ công bố một dịch vụ:

```text
Client gọi:
192.0.2.10:54000 → 203.0.113.5:8443

Sau DNAT:
192.0.2.10:54000 → 10.10.2.20:443
```

Một rule DNAT/port forwarding có thể đưa traffic tới server trong mạng riêng. Để kết nối hoạt động còn cần forwarding/route, policy cho qua, server listen và đường phản hồi đúng mapping.

Nếu không có SNAT bổ sung, server có thể vẫn thấy IP nguồn client gốc. Nếu có SNAT hoặc proxy, nguồn có thể khác. Không coi port forwarding luôn che nguồn hoặc luôn giữ nguồn.

### Port forwarding không phải mở port trên ứng dụng

Chuyển `8443 → 443` không làm server bắt đầu listen 443 và không sửa TLS certificate/hostname. Nó cũng không tự cấp account của ứng dụng.

Một rule allow TCP 8443 trên input của router chưa chắc đúng cho packet đã DNAT sang server 443. Sau đổi đích, packet có thể được route qua forward.

Khi debug, viết cả tuple trước và sau chuyển đổi cùng hook/policy cần xét. Tên cổng “ngoài/trong” giúp giao tiếp nhưng không thay số port thực của packet tại mỗi điểm.

### Vì sao NAT hay bị nhầm là firewall?

Máy private sau một NAT outbound thông thường thường không nhận được kết nối mới tự phát từ bên ngoài nếu không có mapping/đường phù hợp. Người dùng vì thế thấy một hiệu ứng tương tự “đã chặn inbound”.

Tuy nhiên NAT chủ yếu quản lý địa chỉ/mapping. Port forwarding, UPnP, một đường route khác, IPv6 hoặc traffic nội bộ có thể đổi khả năng tiếp cận. NAT không biết user ứng dụng có hợp pháp hay không.

Giữ chính sách firewall rõ, kể cả khi hiện tại NAT làm một số đường không tới được. Không xây yêu cầu bảo mật chỉ bằng câu “máy có IP private”.

### IPv6 không bắt buộc có NAT để được bảo vệ

IPv6 có thể dùng địa chỉ globally routable và vẫn được bảo vệ bằng firewall stateful/policy phù hợp. Có địa chỉ route được không đồng nghĩa mọi kết nối mới đều được phép.

Không thêm NAT66 chỉ vì muốn “có firewall như IPv4”. Xác định yêu cầu route, địa chỉ và lọc riêng. Các cơ chế IPv6 outbound-only của nhà cung cấp cũng có ngữ nghĩa sản phẩm riêng.

### NAT gateway là một sản phẩm cụ thể

AWS NAT Gateway là ví dụ một dịch vụ managed NAT cho các kiểu kết nối được mô tả trong tài liệu AWS. Public NAT Gateway hỗ trợ các instance private chủ động đi ra Internet theo kiến trúc cần thiết; nó không phải dịch vụ công bố inbound tự do vào các instance đó.

Không suy mọi thiết bị có chữ NAT đều có cùng khả năng, cấu hình inbound hoặc điểm đặt policy. Với cloud, đọc loại public/private, route table, gateway liên quan và địa chỉ thực được nhìn thấy. [Tài liệu AWS NAT gateways](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html).

### Stateful NAT và phép thử mới

Mapping của một luồng thường được giữ theo state. Đổi rule NAT không có nghĩa một socket TCP cũ lập tức chuyển sang mapping mới.

Dùng kết nối mới và tuple dễ nhận diện để kiểm thử. Không flush conntrack toàn máy chỉ để “áp rule NAT mới”, vì có thể làm gián đoạn những phiên không liên quan.

## 6. Security group: điểm thực thi ngoài hệ điều hành

### Mô hình chung

Một security group cloud mô tả tập kết nối theo đối tượng gắn policy của nhà cung cấp. Nó có thể lọc trước khi packet được giao vào network stack của VM và lọc traffic VM gửi ra.

Quyền sửa thường nằm ở IAM/API/control plane cloud, khác quyền sudo trong Ubuntu. Một admin có root trên VM chưa chắc được sửa security group; người có quyền cloud chưa chắc có account hợp lệ trong VM.

Security group không phải dịch vụ người dùng nhìn thấy bằng `systemctl` trong Ubuntu. Rule của nó thường không xuất hiện như một table do `nft list ruleset` trong VM liệt kê.

### Luôn xác minh attachment

Một group có rule đúng nhưng không gắn vào interface/tài nguyên đang nhận traffic không giải quyết được ca kết nối.

VM nhiều interface, load balancer, database managed và endpoint riêng có thể có các association khác nhau. Ghi ID tài nguyên/interface/group thay vì chỉ tên dễ trùng.

Một thay đổi group dùng chung có thể ảnh hưởng nhiều tài nguyên cùng gắn group. Phạm vi thay đổi không luôn chỉ là máy bạn đang debug.

### Stateful không đồng nghĩa “mọi outbound được phép”

Nếu một sản phẩm có stateful filtering, phản hồi của luồng đã được allow có thể được cho qua theo tracking mà không cần một rule đối xứng giống hệt. Nhưng một kết nối mới outbound vẫn chịu policy outbound tương ứng.

Không lấy việc phản hồi được phép để suy rằng ứng dụng tùy ý mở kết nối mới tới mọi địa chỉ. Tách “response của luồng đã có” và “luồng do host khởi tạo”.

Stateful cũng không tạo route và không thay DNS/application auth. Nó là một đặc tính đánh giá lưu lượng.

### Không có một ngữ nghĩa chung cho mọi cloud

Tên gần giống không bảo đảm cùng hành vi:

| Câu hỏi phải đọc theo nhà cung cấp | Ví dụ khác biệt có thể gặp |
|---|---|
| Có allow và deny không? | Có nơi chỉ dùng allow; nơi khác có deny rõ |
| Rule có priority không? | Có nơi kết hợp tập allow; nơi khác first match theo số |
| Gắn ở đâu? | Interface, tài nguyên, subnet hoặc nhiều cấp |
| Nhiều group kết hợp thế nào? | Hợp tập allow hoặc cơ chế đánh giá khác |
| IPv4/IPv6 và nguồn theo group ID ra sao? | Phụ thuộc nền tảng/topology hỗ trợ |
| Luồng cũ sau đổi rule ra sao? | Phụ thuộc tracking và loại thay đổi |

Bài dùng AWS làm ví dụ security group cụ thể, rồi nêu Azure NSG để thấy giới hạn của việc suy tên.

## 7. Ví dụ AWS: security group và network ACL

### Security group AWS

Trong Amazon VPC, security group kiểm soát inbound/outbound của tài nguyên gắn group, với stateful response handling. Với các luồng được allow, phản hồi có thể được cho qua theo tracking thay vì cần rule phản hồi đối xứng.

Security group AWS dùng allow rules, không có deny rule theo cùng mô hình. Nếu nhiều group gắn một tài nguyên, các rule được tổng hợp thành tập cho phép. Một group “hẹp” không tự phủ định allow rộng từ group khác. [AWS security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html), [đặc tính rule AWS security group](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html).

Ví dụ yêu cầu SSH từ một IP quản trị cần kiểm tra tất cả group gắn interface liên quan. Chỉ nhìn group mang tên “admin-restricted” không đủ nếu còn group khác allow 22 từ `0.0.0.0/0`.

Những ngoại lệ với traffic dịch vụ nền tảng cũng cần đọc theo tài liệu. Đừng tuyên bố một outbound rule set có thể lọc mọi loại traffic đặc thù của provider theo cùng cách như traffic Internet thường.

### Source là group ID không phải chép rule của group kia

Một inbound rule tham chiếu group nguồn có thể giúp mô tả quan hệ giữa tầng ứng dụng theo điều kiện/topology AWS hỗ trợ. Nó không nhập toàn bộ rule của group được tham chiếu vào group đích.

Không coi group ID là một nhãn danh tính truyền xuyên mọi proxy/NAT/middlebox. Đường qua appliance hoặc topology khác có giới hạn; đọc tài liệu đúng trường hợp.

Ví dụ web → database nên xác minh nguồn thực và attachment của cả hai phía. Một tên role logic trong sơ đồ chưa đủ chứng minh request mang cùng source ở điểm kiểm soát.

### Network ACL AWS

Network ACL áp ở cấp subnet theo cơ chế AWS, có inbound/outbound, allow/deny và rule number theo thứ tự. Nó là stateless: allow chiều đi không tự allow response.

Vì vậy khi xét một kết nối TCP qua NACL, cần tính các port/direction chiều về phù hợp với hệ/client thực tế. Không mở một dải tùy ý theo truyền miệng mà chưa biết port động và vị trí subnet.

NACL không chỉ là “security group dùng chung”. Điểm gắn, order và statefulness khác nhau. [AWS network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html).

### Ba lớp có thể cùng tác động

```text
Route và các điều kiện mạng
       |
NACL của subnet theo đường traffic
       |
Security group của tài nguyên/interface
       |
Firewall trong Ubuntu
       |
Listener và ứng dụng
```

Sơ đồ phục vụ kiểm kê các lớp, không mô tả mọi chi tiết thứ tự nội bộ của hạ tầng AWS. Mỗi lớp cần đúng điều kiện; allow của SG không ghi đè deny của NACL hoặc drop trong host.

Không sửa cả ba lớp cùng lúc để xem “có thông không”. Một thay đổi tại một thời điểm, theo bằng chứng, giúp hiểu nguyên nhân và tránh để lại rule rộng không cần thiết.

### Loại subnet không thay listener/policy

“Public subnet” thường gắn với route kiến trúc ra gateway Internet trong ngữ cảnh AWS, không có nghĩa mọi instance ở đó tự có public IP hoặc mọi port được mở.

“Private subnet” cũng không chứng minh không thể có đường vào qua VPN, peering, load balancer hoặc một đường nội bộ hợp lệ. Xem route, địa chỉ và policy thực.

Không dùng tên subnet làm đánh giá bảo mật thay cho bảng đường truy cập.

## 8. Ví dụ Azure: tên gần giống, cách đọc khác

Azure Network Security Group có các rule allow/deny và priority. Giá trị priority nhỏ hơn được xét trước theo mô hình của sản phẩm; nó không phải cách hợp tập allow-only như AWS SG.

Azure NSG có stateful flow handling. Tài liệu cũng mô tả mối quan hệ giữa tuple dùng đánh giá và bước dịch public/private IP, nên địa chỉ nhập vào rule phải đúng điểm thực thi. [Tổng quan Azure network security groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview).

Không dùng hướng dẫn “SG không có deny” của AWS để đánh giá NSG Azure. Cũng không đem số priority của Azure sang UFW/nftables như thể cùng ý nghĩa.

NSG có thể được gắn theo các phạm vi được Azure hỗ trợ như subnet/interface. Khi có nhiều điểm gắn, cần xem hiệu lực toàn đường và các công cụ effective rules tương ứng, không đọc một đối tượng rời.

Bài không yêu cầu nhớ mọi default rule hay giới hạn của từng cloud. Kỹ năng chính là tìm đúng loại policy, attachment, direction, statefulness, order và nguồn/đích được đánh giá trước khi thay.

## 9. Chọn lớp xử lý theo mục tiêu

| Yêu cầu | Nơi thường cần xét đầu tiên | Những thứ vẫn phải kiểm |
|---|---|---|
| VM không nhận được packet từ mạng ngoài | Route, địa chỉ, SG/NACL/firewall ngoài | Listener và host policy sau đó |
| Packet tới VM nhưng bị host drop | Firewall host đúng namespace/hook | Đường trả lời và ứng dụng |
| Máy ở hai subnet không liên lạc | Route hai chiều, forwarding, transit policy | Không tự mặc định cần NAT |
| Nhiều client private cần đi ra bằng IP chung | SNAT/managed NAT cùng route phù hợp | Egress policy, DNS, quota/state |
| Công bố cổng tới server private | DNAT/proxy/load balancer theo thiết kế | Forward filter, host filter, return path |
| Cấm lateral movement giữa tầng ứng dụng | Policy mạng/SG và host theo yêu cầu | Attachment, source sau NAT/proxy, auth |
| Đăng nhập ứng dụng bị từ chối sau khi TCP pass | Authentication/authorization ứng dụng | Đừng mở rộng firewall để sửa mật khẩu |

“Đầu tiên” là điểm khoanh vùng dựa trên triệu chứng, không phải thứ tự thay đổi bắt buộc. Nếu có bằng chứng rõ từ counter/capture, theo bằng chứng đó.

Một policy tốt đặt kiểm soát ở các lớp có trách nhiệm phù hợp, tránh sao chép hàng trăm rule không ai sở hữu chỉ để có nhiều lớp. Mỗi lớp cần mục đích, nguồn cấu hình và phép kiểm riêng.


## 10. Lab: client, router và server trong ba namespace

### Mục tiêu

Lab dùng ba network namespace trên một Ubuntu thực hành được phép:

```text
edge-client                   edge-router                    edge-server
c0 10.77.1.2/24  ── veth ── r-client 10.77.1.1/24
                              r-server 10.77.2.1/24 ── veth ── s0 10.77.2.2/24
```

Client có route tới mạng server qua router. Server có route về mạng client qua router. Không có default route, không nối bridge/card vật lý của host và không có đường Internet.

Mục tiêu là thấy routing không cần NAT, input trên router khác forward, host server có policy riêng và SNAT làm thay nguồn server thấy.

Lab không mô phỏng security group của cloud. Một namespace firewall không tái hiện đầy đủ attachment, control plane, ngoại lệ hay state của AWS/Azure.

### Điều kiện

Cần `iproute2`, `nftables` và `netcat-openbsd`, cùng quyền quản trị network namespace. Kernel và công cụ phải hỗ trợ các thao tác đang dùng.

Namespace tách route, thiết bị, socket và firewall rule, nhưng không phải VM đầy đủ và vẫn dùng kernel chung. Không làm trên một môi trường cấm tạo namespace rồi tìm cách nới quyền ngoài phạm vi. [Network namespaces trên Linux](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).

Nếu chưa đủ điều kiện, có thể vẽ sơ đồ và phân tích bảng kết quả dự kiến; ghi rõ chưa chạy phần thực hành.

### Kiểm tra tên

```bash
ip netns list
ip link show
nft --version
nc -h
```

Không dùng lại/xóa namespace `edge-client`, `edge-router`, `edge-server` hoặc interface host mang tên sắp tạo nếu chúng đã có owner khác. Chọn bộ tên mới nhất quán hoặc dùng VM lab mới.

Chạy từng bước và dừng khi lỗi. Không chạy lại nguyên chuỗi rồi bỏ qua thông báo tồn tại.

### Tạo topology

```bash
sudo ip netns add edge-client
sudo ip netns add edge-router
sudo ip netns add edge-server

sudo ip link add edge-c type veth peer name edge-rc
sudo ip link set edge-c netns edge-client
sudo ip link set edge-rc netns edge-router

sudo ip link add edge-rs type veth peer name edge-s
sudo ip link set edge-rs netns edge-router
sudo ip link set edge-s netns edge-server

sudo ip -n edge-client link set edge-c name c0
sudo ip -n edge-router link set edge-rc name r-client
sudo ip -n edge-router link set edge-rs name r-server
sudo ip -n edge-server link set edge-s name s0

sudo ip -n edge-client address add 10.77.1.2/24 dev c0
sudo ip -n edge-router address add 10.77.1.1/24 dev r-client
sudo ip -n edge-router address add 10.77.2.1/24 dev r-server
sudo ip -n edge-server address add 10.77.2.2/24 dev s0

sudo ip -n edge-client link set lo up
sudo ip -n edge-router link set lo up
sudo ip -n edge-server link set lo up
sudo ip -n edge-client link set c0 up
sudo ip -n edge-router link set r-client up
sudo ip -n edge-router link set r-server up
sudo ip -n edge-server link set s0 up

sudo ip -n edge-client route add 10.77.2.0/24 via 10.77.1.1
sudo ip -n edge-server route add 10.77.1.0/24 via 10.77.2.1
```

Không có NAT được thêm. Router có hai mạng connected; client/server có route explicit tới mạng phía bên kia.

Xem trạng thái:

```bash
sudo ip -n edge-client route
sudo ip -n edge-router route
sudo ip -n edge-server route
sudo ip netns exec edge-router nft list ruleset
sudo ip netns exec edge-server nft list ruleset
```

Nếu thấy ruleset không biết nguồn gốc trong namespace mới, dừng để xác định owner thay vì flush.

### Listener trước firewall

Terminal A:

```bash
sudo ip netns exec edge-server nc -4 -lk 8080
```

Terminal B:

```bash
sudo ip netns exec edge-server nc -4 -lk 8081
```

Giữ hai terminal chạy. Đây là listener TCP lab, không có authentication và không phục vụ dữ liệu thật.

Terminal C:

```bash
sudo ip netns exec edge-server ss -lnt
sudo ip netns exec edge-router sysctl -w net.ipv4.ip_forward=0

sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8080
```

Khi forwarding router tắt, connect xuyên hai mạng không hoàn tất theo đường đã vẽ. Thông báo cụ thể có thể khác; không yêu cầu luôn là timeout.

Bây giờ chỉ bật trong namespace router:

```bash
sudo ip netns exec edge-router sysctl -w net.ipv4.ip_forward=1

sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8080
sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8081
```

Hai kết nối cần thành công. Nếu không, kiểm tra listener, link, địa chỉ và route ở cả ba stack trước khi nạp policy.

Kết quả này chứng minh topology có thể routing hai chiều không dùng NAT. Nó không chứng minh đã có policy production tốt, vì tại thời điểm baseline chưa thêm các rule hạn chế của bài.

## 11. Firewall router: input không thay forward

### Thêm một table riêng ở router

Bản sau có input quan sát TCP 8080, nhưng transit chain mặc định drop:

```bash
sudo ip netns exec edge-router nft -c -f - <<'NFT'
table inet edge_router_lab {
    chain router_input {
        type filter hook input priority 0; policy accept;
        tcp dport 8080 counter accept
    }

    chain transit {
        type filter hook forward priority 0; policy drop;
        ct state established,related counter accept
        counter drop
    }
}
NFT
```

Đây là table dạy học; input policy accept không phải mẫu bảo vệ router thật. `-c` chỉ check, chưa nạp. Heredoc được nháy để shell không mở rộng nội dung.

Khi check thành công, chạy lại cùng block bỏ duy nhất `-c` để nạp. Đọc ngay:

```bash
sudo ip netns exec edge-router nft -a list table inet edge_router_lab
sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8080
```

Kết nối mới dự kiến bị drop ở forward. Counter input TCP 8080 không tăng do ca này như một packet local delivery; packet đang tới server phía sau.

Như vậy một allow input cùng số port trên router không giải quyết yêu cầu transit. Mở thêm input rộng sẽ sửa sai lớp.

### Cho một đường transit cụ thể

Check một rule chèn trước final drop:

```bash
sudo ip netns exec edge-router nft -c insert rule inet edge_router_lab transit \
  iifname '"r-client"' oifname '"r-server"' \
  ip saddr 10.77.1.2 ip daddr 10.77.2.2 \
  tcp dport 8080 counter accept
```

Khi check thành công, chạy lại cùng lệnh bỏ `-c`. Dấu nháy trong đối số interface giữ biểu diễn chuỗi cho nft; nếu chưa quen, dùng heredoc tin cậy với cùng rule thay vì ghép nhiều lớp shell.

Thử:

```bash
sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8080
sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8081
sudo ip netns exec edge-router nft list chain inet edge_router_lab transit
```

8080 dự kiến pass, 8081 bị drop. Established/related cho phép phần trả lời theo state; route về vẫn phải tồn tại.

Rule không tạo listener hoặc source authentication. Nó giới hạn một tuple/đường trong lab này.

## 12. Firewall server: lớp độc lập sau router

### Cho router đi qua chưa đủ

Nạp một policy server chưa có allow cho kết nối mới 8080:

```bash
sudo ip netns exec edge-server nft -c -f - <<'NFT'
table inet edge_server_lab {
    chain server_input {
        type filter hook input priority 0; policy drop;
        iifname "lo" counter accept
        ct state established,related counter accept
        counter drop
    }
}
NFT
```

Check xong, nạp bằng cùng block bỏ `-c`. Các policy này chỉ ở namespace cô lập; không chép lên host thật vì chưa có các phụ thuộc quản trị/IPv6 khác.

Tạo kết nối mới:

```bash
sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8080
sudo ip netns exec edge-router nft list chain inet edge_router_lab transit
sudo ip netns exec edge-server nft list chain inet edge_server_lab server_input
```

Router allow có thể tăng counter nhưng server final drop cũng tăng; connect fail. Điều này tương tự nguyên tắc nhiều lớp cần cùng cho phép, dù lab không tái hiện cloud SG.

Counter allow trên router chưa chứng minh ứng dụng server đã nhận được kết nối.

### Cấp đúng nguồn tại server

Check:

```bash
sudo ip netns exec edge-server nft -c insert rule inet edge_server_lab server_input \
  iifname '"s0"' ip saddr 10.77.1.2 ip daddr 10.77.2.2 \
  tcp dport 8080 counter accept
```

Nạp bằng cùng lệnh bỏ `-c`, rồi thử kết nối mới 8080. Nó dự kiến pass. 8081 vẫn bị router transit policy chặn trước khi tới server theo đường này.

Có thể giữ một kết nối tương tác:

```bash
sudo ip netns exec edge-client nc -4 10.77.2.2 8080
```

Ở terminal điều khiển khác:

```bash
sudo ip netns exec edge-server ss -nt 'sport = :8080'
```

Peer dự kiến mang source `10.77.1.2` cùng port client. Dừng client tương tác bằng Ctrl+C trước khi sang phần SNAT, để phép thử tiếp theo dùng một luồng mới.

### Đường trả lời vẫn có vai trò

Xem route server tới client:

```bash
sudo ip -n edge-server route get 10.77.1.2
```

Kết quả cần trỏ qua `10.77.2.1` theo route lab. Allow ở hai firewall không thay route đó.

Không cần xóa route để chứng minh mọi lỗi trong một lần thực hành. Baseline, bảng route và source quan sát được đã đủ để hiểu vai trò đường về. Nếu thử lỗi route sâu hơn, chỉ thay trong namespace lab và ghi trạng thái để khôi phục. [Tra cứu và quản lý route bằng ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).


## 13. Lab tùy chọn: SNAT làm server thấy nguồn khác

Chỉ làm sau khi phần routing và hai firewall đã có kết quả như trên. Giữ nguyên topology, listener và policy; không nối Internet và không NAT mạng host.

### Dự đoán trước khi thêm NAT

Hiện server chỉ allow nguồn `10.77.1.2` cho TCP 8080. Nếu router đổi nguồn thành `10.77.2.1` trước khi gửi sang server, rule server cũ không khớp kết nối mới.

Router forward filter vẫn xét source gốc trong đường lab tại hook forward, trước SNAT postrouting. Vì vậy có thể xảy ra router allow nhưng server drop sau khi source đổi.

Dự đoán này thể hiện vì sao một allowlist host cần biết địa chỉ ở đúng điểm lọc.

### Thêm SNAT có phạm vi nhỏ

Check ở namespace router:

```bash
sudo ip netns exec edge-router nft -c -f - <<'NFT'
table ip edge_snat_lab {
    chain change_source {
        type nat hook postrouting priority 100; policy accept;
        oifname "r-server" ip saddr 10.77.1.2 ip daddr 10.77.2.2 tcp dport 8080 counter snat to 10.77.2.1
    }
}
NFT
```

Khi check thành công, nạp bằng cùng block bỏ `-c`. Chỉ tạo table này một lần; nếu tên đã tồn tại không giải thích được, dừng.

Thử một kết nối mới:

```bash
sudo ip netns exec edge-client nc -4 -zv -w 2 10.77.2.2 8080
sudo ip netns exec edge-router nft list table ip edge_snat_lab
sudo ip netns exec edge-server nft list chain inet edge_server_lab server_input
```

Dự kiến connect fail vì server chưa allow nguồn router. Xem counter cùng điều kiện; một counter NAT có thể chỉ phản ánh bước tạo mapping cho luồng, không đại diện mọi packet của phiên.

Không flush conntrack để ép ca test. Mỗi lệnh client mới cần tạo luồng mới; dừng các client cũ và ghi tuple nếu kết quả khác dự kiến.

### Cấp nguồn sau SNAT trong lab

Nếu mục tiêu lab là cho luồng NAT đó vào, check rule server:

```bash
sudo ip netns exec edge-server nft -c insert rule inet edge_server_lab server_input \
  iifname '"s0"' ip saddr 10.77.2.1 ip daddr 10.77.2.2 \
  tcp dport 8080 counter accept
```

Sau check, nạp cùng lệnh bỏ `-c`. Thử lại 8080 dự kiến pass. Mở một client tương tác mới:

```bash
sudo ip netns exec edge-client nc -4 10.77.2.2 8080
```

Ở server:

```bash
sudo ip netns exec edge-server ss -nt 'sport = :8080'
```

Peer lúc này dự kiến là `10.77.2.1`. So với phần trước, server không còn dùng source IP network của client gốc trong chính kết nối đó.

### Kết luận đúng phạm vi

SNAT đã đổi source để server nhìn thấy router. Nếu nhiều client được router cho đi và dùng cùng source NAT, allow nguồn router ở server có thể cho cả nhóm đó có đường thử kết nối; không còn phân biệt từng client bằng source IP sau NAT.

Router có thể vẫn lọc theo client gốc trước SNAT theo thiết kế. Ứng dụng vẫn cần authentication riêng. NAT không tạo identity người dùng.

Lab chưa chứng minh mọi proxy/NAT đều xử lý giống hệt hoặc mọi vị trí cloud filter đều thấy cùng source. Nó chỉ kiểm chứng một mapping postrouting ở topology Linux đã biết.

Nếu chỉ hoàn thành phần không NAT, kết luận “routing hai subnet làm việc không cần NAT” vẫn hợp lệ. SNAT là phần mở rộng để thấy đổi địa chỉ có hệ quả policy.

## 14. Phân tích các kiến trúc thường gặp

### Server Ubuntu có public IP

Đường logical có thể là client → gateway/route cloud → policy cloud → interface VM → firewall host → listener. Public IP có thể được ánh xạ ở hạ tầng, không nhất thiết cấu hình trực tiếp trên NIC Ubuntu.

Khi host rule giới hạn destination, dùng IP mà VM thực thấy tại điểm lọc. Với source, xác minh có proxy, NAT hay load balancer không.

Không mở `0.0.0.0/0` hoặc `::/0` cho port quản trị chỉ để bỏ qua câu hỏi nguồn. Nếu cần truy cập quản trị, chọn đường được thiết kế như VPN/bastion và policy phù hợp.

### Server private sau NAT outbound

Máy private có thể chủ động tải cập nhật qua NAT gateway nếu route và egress policy cho phép. Điều đó không chứng minh client ngoài có thể chủ động vào SSH.

Để có đường quản trị, cần thiết kế như VPN, bastion, cơ chế quản lý của nền tảng hoặc một hình thức công bố được phê duyệt. Không tự thêm port forwarding chỉ vì máy đã có outbound Internet.

NAT outbound không thay chính sách lateral traffic giữa các máy private. Một máy khác trong cùng mạng hoặc qua peering vẫn có thể có route nội bộ tới server.

### Backend sau load balancer hoặc reverse proxy

Client kết nối tới frontend; backend có thể nhận một kết nối mới từ load balancer/proxy. Host firewall backend thường cần giới hạn nguồn thực thuộc lớp proxy theo kiến trúc.

Header chứa client IP không tự là source IP của packet. Chỉ tin thông tin proxy theo cấu hình ứng dụng đã bảo vệ, và không để client ngoài tự giả header để vượt authorization.

Một security group reference giữa các tầng có thể phù hợp khi provider/topology hỗ trợ, nhưng không áp nguyên cho mọi middlebox. Cần đọc đặc tính chuyển tiếp cụ thể.

### Máy Linux làm router/firewall cho LAN

Router có interface LAN/WAN, forwarding, route và policy transit. NAT có thể cần cho IPv4 private đi Internet, nhưng không phải chức năng duy nhất.

Bảo vệ chính router bằng policy local input riêng. Cho LAN ra Internet không đồng nghĩa cho Internet vào trang quản trị router.

Nếu router có VPN hoặc nhiều uplink, đường trở về và source NAT phải được xét theo luồng. Một rule masquerade quá rộng có thể làm mất thông tin nguồn ở những đường nội bộ không cần NAT.

### VM chạy container

Một port publish có thể đi qua NAT/forward tới namespace container, hoặc một chế độ network khác có đường khác. Lọc input trên host chưa chắc đúng điểm cho traffic được chuyển tiếp.

Container có firewall/network stack riêng hoặc policy CNI tùy môi trường. Không tuyên bố security group host luôn tương đương policy từng workload.

Khi có lỗi, vẽ chuỗi host interface → NAT/bridge/overlay → namespace → listener. Không xóa chain của runtime để làm topology đơn giản theo mong muốn.

### IPv6 bên cạnh IPv4

IPv4 đi qua NAT nhưng IPv6 có thể đi đường route trực tiếp với policy khác. Một kết luận “không vào được vì private sau NAT” có thể chỉ đúng IPv4.

Kiểm tra DNS A/AAAA, địa chỉ thực của client và server, SG/firewall cho từng họ. Đừng tắt IPv6 toàn hệ chỉ để một test hostname chuyển sang IPv4 và trông như đã sửa.

## 15. Quy trình chẩn đoán theo từng điểm

### Bước 1 — Ghi đúng kết nối

Ghi hostname/IP đích, protocol, port, source mà bạn mong server thấy và thời điểm. Xác định test từ máy nào, qua VPN/proxy/bastion nào, dùng IPv4 hay IPv6.

Phân biệt kết nối TCP mới với socket cũ hoặc pool được tái dùng. Thay rule có thể chỉ biểu hiện rõ ở luồng mới theo cơ chế tracking.

Không bắt đầu bằng thay nhiều lớp cùng lúc. Một ca test lặp lại được có giá trị hơn một tập “mở thử” không nhớ đã sửa gì.

### Bước 2 — Listener và binding

Trên server/namespace đúng:

```bash
sudo ss -lntup
ip -br address
```

Nếu không listen hoặc bind sai, xử lý ứng dụng theo quyền. Nếu TCP đã connect được nhưng authentication fail, chuyển sang lớp ứng dụng thay vì tiếp tục mở firewall.

### Bước 3 — Route cả hai chiều

Dùng `ip route` và `ip route get` trong từng stack phù hợp. Router cần forwarding cho transit; server cần đường trả lời nếu không có mapping/proxy làm thay quan hệ đó.

Một default route tồn tại không chứng minh đúng next hop cho mọi đích. Policy routing, VPN hoặc route cụ thể hơn có thể đổi đường.

Không thêm NAT như biện pháp mặc định cho route về thiếu. Xem mục tiêu giữ source IP và thiết kế mạng trước khi chọn.

### Bước 4 — Packet có tới điểm quan sát chưa?

Một capture hẹp trên interface đúng có thể cho biết SYN tới hay chưa; counter tại rule giúp biết packet khớp ở điểm đó.

Capture thấy gói ở interface không chứng minh nó đã vượt mọi rule sau đó. Không thấy gói ở sai interface/namespace cũng không chứng minh cloud chặn.

Giữ phạm vi capture và log phù hợp dữ liệu nội bộ. Bài lab không cần thu payload thật hay credential.

### Bước 5 — Policy bên ngoài host

Nếu VM chưa thấy packet, kiểm tra route/gateway, attachment SG/NSG, subnet ACL và các appliance trên đường. Dùng công cụ effective rules/flow logs được nền tảng hỗ trợ theo quyền read-only.

Một view SG của sai interface không giải thích được đường đúng. Một flow log thiếu record có thể do phạm vi/độ trễ/hạn chế của logging, không đủ kết luận ngay một rule cụ thể.

Bài không yêu cầu đăng nhập cloud hay thay rule thực. Khi làm việc thật, ghi ID tài nguyên và rule để review, không chỉ chụp tên.

### Bước 6 — Firewall host/router đúng hook

Ở Linux, xem family, hook, source/destination sau NAT, interface và thứ tự/priority. Input của router không phải forward; input server chỉ thấy những packet đã tới nó.

Một allow ở chain đầu chưa chắc vượt chain khác. Một frontend status có thể chỉ hiển thị vùng nó quản lý.

Không flush rule để “xác định chắc”. Dùng counter/trace hẹp hoặc một thay đổi kiểm thử có scope được phép và rollback.

### Bước 7 — NAT và state

Ghi mapping trước/sau, source server thật thấy và return path. Với một luồng mới, xác định NAT policy có được áp không.

Không suy từ một session cũ rằng mapping mới đã có hiệu lực. Không suy một NAT counter thấp là dữ liệu không qua; cơ chế stateful có thể chỉ xét rule khi tạo mapping.

### Bước 8 — Chứng minh kết quả và đóng thay đổi tạm

Khi sửa xong, thử nguồn được phép và ngoài scope theo policy, từng protocol/họ IP cần có. Lưu bằng chứng đủ cho kết luận.

Gỡ rule chẩn đoán và ngoại lệ tạm theo owner. Đảm bảo cấu hình bền vững phản ánh quyết định được chấp nhận, không để runtime và nguồn cấu hình lệch nhau.

## 16. Các suy luận sai thường gặp

| Suy luận | Vì sao thiếu căn cứ | Dữ kiện cần thêm |
|---|---|---|
| Ping được nên port ứng dụng phải được | ICMP khác TCP/UDP và ứng dụng | Kết nối mới tới đúng port/protocol |
| Host allow rồi nên cloud không liên quan | Policy ngoài host vẫn có thể chặn | Attachment/rule/route đúng tài nguyên |
| SG allow nên nên tắt host firewall | Hai lớp có trách nhiệm riêng | Mục tiêu policy và bằng chứng điểm drop |
| IP private nên không ai vào được | Có đường nội bộ/VPN/proxy/forwarding | Sơ đồ route và công bố dịch vụ |
| Router hoạt động phải có NAT | Routing có thể giữ nguyên source | Route hai chiều và forwarding |
| NAT là authentication | Mapping không biết quyền user | TLS/authentication/authorization |
| Đổi rule là ngắt mọi session | State và sản phẩm có hành vi khác | Test kết nối mới, chính sách session |
| Mở input router là mở server sau router | Local delivery khác transit | Hook forward và host server |
| NACL và SG giống nhau | Scope/order/state khác theo AWS | Loại policy và ngữ nghĩa provider |
| NSG Azure cũng allow-only như AWS | NSG có allow/deny theo priority | Tài liệu đúng nền tảng |
| Timeout chắc là firewall | Route/peer/return path cũng có thể lỗi | Counter/capture/listener và đường về |
| Source app header là source firewall | Lớp ứng dụng khác packet IP | Source network và độ tin cậy proxy |

Các lỗi này thường xuất hiện khi một nhãn như “firewall” hoặc “NAT” thay cho sơ đồ thực tế. Dùng câu hỏi chức năng và điểm quan sát sẽ giúp tránh sửa sai lớp.


## 17. Bài tập phân tích kiến trúc, không cần tài khoản cloud

### Dữ kiện

Một hệ thống giả định có:

- Client quản trị ngoài mạng, IP public mà nền tảng thấy là `192.0.2.10`.
- Frontend cloud có địa chỉ truy cập `198.51.100.20`, nhận HTTPS TCP 443.
- Backend Ubuntu dùng IP riêng `10.20.2.20`, ứng dụng listen TCP 8080.
- Frontend kết thúc TCP và tạo một kết nối mới tới backend bằng IP riêng `10.20.1.10`.
- Firewall host backend chỉ cho source `192.0.2.10` vào TCP 8080.
- Route giữa các subnet đã có hai chiều.
- Chưa có dữ kiện đủ về security group/NSG và ACL.

Đây là một ca phân tích độc lập với lab `10.77...`. Không cộng địa chỉ hoặc rule của hai ca thành một cấu hình.

### Nhiệm vụ

1. Vẽ hai kết nối TCP thay vì một mũi tên xuyên suốt.
2. Nêu source backend nhìn thấy ở lớp IP.
3. Giải thích vì sao rule host hiện tại không thể hiện đúng đường qua frontend.
4. Liệt kê những dữ kiện cloud cần đọc trước khi đề xuất rule.
5. Nêu hai phép thử dương và ít nhất một ca ngoài phạm vi.
6. Nêu điều không thể kết luận chỉ từ một lỗi HTTP 502 ở frontend.

### Tự đối chiếu

Kết nối thứ nhất từ client tới frontend 443; kết nối thứ hai từ frontend `10.20.1.10` tới backend `10.20.2.20:8080`. Với dữ kiện đã cho, backend thấy source của frontend, không phải client cuối trên tuple TCP backend.

Rule host theo IP client cuối không khớp đường đó. Đề xuất policy backend cần giới hạn tới nguồn/frontend thực theo kiến trúc và cơ chế provider được hỗ trợ, vẫn giữ authentication ứng dụng phù hợp.

Cần đọc loại policy cloud, tất cả attachment liên quan, inbound/outbound, cơ chế nhiều group, route/ACL và giới hạn của source reference. Không thể viết một bộ rule cuối chỉ từ tên “security group”.

Ca dương gồm frontend tới backend theo đường phục vụ và client được phép tới frontend. Ca âm có thể là một nguồn backend không thuộc frontend không được mở trực tiếp 8080, với điều kiện đường test và quyền kiểm thử đã chuẩn bị.

HTTP 502 có thể liên quan kết nối backend, listener, TLS/protocol, health check hoặc logic proxy. Nó không chứng minh một firewall cụ thể drop. Dùng log/counter và kiểm tra từ điểm frontend phù hợp để phân biệt.

### Biến thể để tự suy nghĩ

Nếu frontend chuyển từ proxy TCP kết thúc sang một chế độ giữ source khác, địa chỉ backend thấy có thể đổi theo sản phẩm. Bài không cung cấp mode mới nên chưa có đủ dữ kiện để đổi rule.

Câu trả lời đúng lúc đó là xác minh mode và đường packet, không tự giữ nguyên giả định của ca cũ.

## 18. Kết thúc namespace lab và báo cáo

### Dừng các tác vụ đã mở

Dùng Ctrl+C ở terminal netcat client tương tác và hai listener server. Dừng monitor/capture nếu có tạo thêm theo phạm vi riêng.

Xem tác vụ còn trong namespace:

```bash
sudo ip netns pids edge-client
sudo ip netns pids edge-router
sudo ip netns pids edge-server
```

Nếu còn PID, xác định tác vụ và owner trước khi dừng. Không killall hoặc xử lý mọi namespace của host để làm sạch bài.

Xóa tên namespace không tự là bằng chứng mọi process tham chiếu nó đã kết thúc. Dừng đúng tác vụ trước giúp vòng đời tài nguyên dễ xác minh.

### Xóa đúng ba namespace do bài tạo

Chỉ khi tên thuộc lần lab này và không còn tác vụ cần giữ:

```bash
sudo ip netns delete edge-client
sudo ip netns delete edge-router
sudo ip netns delete edge-server
ip netns list
```

Rule, route và veth lab được giải phóng theo vòng đời stack/device khi không còn tham chiếu. Không cần `nft flush ruleset` hoặc thay `net.ipv4.ip_forward` của host để dọn bài.

Nếu setup từng lỗi và còn một veth ở host, kiểm kê đúng tên/owner rồi xử lý riêng theo phạm vi lab. Không xóa tất cả veth vì các workload khác cũng sử dụng chúng.

### Báo cáo theo lớp

```text
Môi trường / kernel / phiên bản:
Topology và namespace:
Route chiều đi:
Route chiều về:
Forwarding tại router:
Listener tại server:
Kết quả baseline không NAT:
Policy router input:
Policy router forward:
Policy server input:
Ca được phép / bị cấm:
Source server thấy trước SNAT:
Source server thấy sau SNAT nếu đã thử:
Counter và kết nối mới dùng làm bằng chứng:
Phần cloud chỉ phân tích, chưa kiểm thực:
Giới hạn kết luận:
Tài nguyên đã dừng/dọn:
```

Không báo “đã kiểm security group” nếu chỉ làm lab nftables. Không báo “firewall tốt” chỉ vì 8080 pass; cần gắn kết luận với phạm vi policy được thử.

Nếu chưa đủ quyền tạo namespace, báo các phần chưa chạy. Việc phân tích khái niệm không tự biến thành kết quả thực nghiệm.

### Persistence không thuộc mục tiêu namespace

Không lưu ruleset lab vào `/etc/nftables.conf` và không enable dịch vụ boot để giữ nó. Các rule được thiết kế cho địa chỉ/tên interface tạm, không phải policy host thật.

Nếu áp dụng kiến thức vào môi trường thật, tạo một thiết kế riêng có owner, nguồn cấu hình, review, rollback và ca kiểm phù hợp. Không triển khai nguyên lệnh lab chỉ vì nó từng pass trong topology cô lập.

## 19. Câu hỏi tình huống tự kiểm tra

Tự trả lời trước khi đọc phần đối chiếu. Mỗi câu nên nêu thêm dữ kiện còn thiếu nếu chưa thể kết luận.

### Đề bài

**1. Router có route nhưng forwarding tắt.** Client có route tới server qua Linux router. Vì sao allow firewall chưa đủ để packet đi xuyên router?

**2. Hai subnet private.** Route hai chiều và forwarding đã đủ, chưa có NAT. Có thể client và server liên lạc với source gốc không, hay NAT bắt buộc?

**3. Input thay forward.** Admin allow TCP 8080 trong input router để client tới server sau router. Vì sao rule này có thể không thấy packet đang thử?

**4. Server drop sau router allow.** Counter allow transit tăng, nhưng server final drop cũng tăng. Kết luận “router không hoạt động” có phù hợp không?

**5. SG allow, host drop.** Cloud policy cho TCP 443 nhưng UFW/nft trong Ubuntu chặn. Allow cloud có ghi đè host policy không?

**6. Host allow, SG sai attachment.** Rule đúng nằm trong một group không gắn interface VM nhận traffic. Vì sao host không thấy request?

**7. NAT outbound và SSH inbound.** VM private tải cập nhật được qua NAT gateway. Có thể suy client ngoài được chủ động SSH vào VM không?

**8. Port forward và listener.** Router DNAT public 8443 tới server 443 nhưng server không listen. NAT đã làm đúng có tạo ra ứng dụng không?

**9. SNAT làm đổi source.** Server chỉ allow `10.77.1.2`. Router SNAT source thành `10.77.2.1`. Với kết nối mới, vì sao rule server cũ không khớp?

**10. Nhiều client cùng NAT.** Server allow IP NAT chung. Có thể gọi đó là allow một thiết bị cuối duy nhất không?

**11. AWS nhiều SG.** Group A allow SSH từ một IP; group B allow SSH từ Anywhere; cả hai gắn cùng tài nguyên. Có thể group A “hẹp hơn” tự chặn phần B cho phép không?

**12. AWS NACL chiều về.** NACL stateless cho phép chiều request nhưng thiếu response thích hợp. Tại sao stateful SG không tự sửa được lớp này?

**13. Azure NSG.** Một người áp quy tắc “security group chỉ allow, không có priority” vào Azure NSG. Sai ở giả định nào?

**14. Kết nối cũ sau đổi rule.** Một SSH session vẫn sống sau khi xóa allow. Có thể kết luận rule chưa được cập nhật không?

**15. Public subnet.** Instance nằm trong subnet có tên public. Có đủ thông tin để khẳng định nó có public IP và mọi port đều truy cập được không?

**16. Proxy và header client.** Backend thấy IP proxy trên TCP nhưng header ghi IP client. Firewall host source-IP sẽ so với trường nào?

**17. IPv4 sau NAT, IPv6 route trực tiếp.** Đánh giá bảo mật chỉ dựa vào việc IPv4 không có inbound mapping có thiếu gì?

**18. Timeout.** Chỉ từ timeout có thể xác định security group drop, thay vì route hoặc host firewall không?

**19. Namespace lab.** Router namespace đã bật forwarding. Có cần bật lại forwarding của host thật để lab chạy không?

**20. Chẩn đoán nhiều lớp.** Một người cùng lúc mở SG, NACL, host firewall và thêm NAT. Kết nối pass nhưng không biết bước nào cần. Cần cải thiện quy trình gì?

### Đối chiếu

**1.** Linux còn cần cho phép IP forwarding đúng stack, route và đường trả lời. Firewall allow không bật vai trò chuyển tiếp hoặc tạo next hop.

**2.** Có thể liên lạc không NAT khi routing hai chiều và policy cho phép. NAT là lựa chọn giải bài toán địa chỉ/mapping, không là điều kiện bắt buộc của mọi router.

**3.** Packet đích server được chuyển tiếp nên đi forward theo đường IP đó, không local input của router. Phân biệt dịch vụ router với transit traffic.

**4.** Không. Router đã cho qua tới server theo bằng chứng; server là lớp độc lập đang drop. Cần sửa đúng host policy nếu yêu cầu hợp lệ, không mở rộng transit tùy ý.

**5.** Không. Các điểm thực thi liên quan vẫn có quyền chặn; kết nối cần các điều kiện toàn đường thỏa.

**6.** Rule không gắn đúng đối tượng không áp theo ý định. Xác định interface/resource/group ID thực, không chỉ nhìn tên group.

**7.** Không. Outbound mapping/route không tạo đường inbound tùy ý. Cần một thiết kế quản trị riêng như VPN/bastion/cơ chế nền tảng phù hợp.

**8.** Không. NAT chỉ đổi đích theo mapping, không khởi động listener, sửa TLS hoặc cấp quyền ứng dụng.

**9.** Server nhìn source sau SNAT tại điểm đó. Policy theo source gốc cần được review theo thiết kế; không bỏ source giới hạn thành any để làm pass.

**10.** Không. Nhiều chủ thể có thể dùng cùng IP nguồn sau NAT. Cần policy ở điểm còn thấy client gốc và authentication phù hợp.

**11.** Không theo mô hình allow-only tổng hợp của AWS SG. Cần review tất cả group gắn vào tài nguyên; group hẹp không tạo deny phủ định group khác.

**12.** NACL tự đánh giá từng chiều và không lấy state SG làm cơ chế response riêng của nó. Lớp này cần rule phù hợp với tuple/đường chiều về.

**13.** Azure NSG có allow/deny và priority theo tài liệu của nó. Tên gần giống không bảo đảm cùng ngữ nghĩa với AWS SG.

**14.** Chưa. State/tracking và sản phẩm có thể giữ luồng cũ. Tạo kết nối mới theo điều kiện đã biết trước khi kết luận.

**15.** Không. Cần route thực, địa chỉ gắn tài nguyên, SG/ACL/host policy và listener. Tên subnet không thay bằng chứng.

**16.** Source-IP packet mà host thật nhận, trong ca này là proxy. Header ở lớp ứng dụng cần cơ chế tin cậy riêng, không tự thay source network.

**17.** Cần kiểm IPv6, DNS AAAA, route và policy IPv6. NAT IPv4 không bảo vệ tự động một đường IPv6 khác.

**18.** Không. Timeout có nhiều nguyên nhân; cần listener, route hai chiều, điểm packet tới được và bằng chứng policy.

**19.** Không. Lab đã có stack router riêng và veth nội bộ, không cần đổi host forwarding. Nếu không chạy, kiểm tra trong đúng namespace.

**20.** Thay một lớp theo bằng chứng tại một thời điểm, giữ baseline và test tái hiện, ghi thay đổi/rollback. Sau khi tìm nguyên nhân, gỡ mọi ngoại lệ không cần thiết.

## 20. Cách giữ mô hình đúng khi vận hành

Vẽ đường đi và ghi địa chỉ tại từng điểm trước khi sửa cấu hình. Router quyết định chuyển tiếp, NAT biến đổi tuple, firewall đánh giá policy và security group áp ngữ nghĩa của nền tảng vào tài nguyên đã gắn.

Khi một kết nối fail, tìm điểm cuối cùng có bằng chứng packet đã tới và điểm đầu tiên có quyết định hoặc điều kiện không thỏa. Kết luận theo đúng lớp, dùng kết nối mới và giữ đường phục hồi cho mọi thay đổi ảnh hưởng quản trị.

Một thiết kế rõ không chỉ nói “đã mở port”. Nó giải thích nguồn nào đi qua đường nào, ai ra quyết định cho phép, địa chỉ đã đổi ở đâu và cấu hình nào duy trì các quyết định đó.
