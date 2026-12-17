# Cấu hình địa chỉ tĩnh, DNS, search domain và default route

Một máy Ubuntu có địa chỉ IP đúng vẫn có thể không truy cập được mạng ngoài; một máy đi được bằng IP vẫn có thể không phân giải được tên. Khi quản trị Linux, cần xác định từng thành phần của cấu hình mạng và kiểm chứng chúng riêng trước khi kết luận hệ thống đã hoạt động.

Bài này thuộc phần **Cấu hình Netplan** của module **OPERATING_SYSTEM_LINUX**. Môi trường thực hành là Ubuntu, tập trung vào cấu hình và chẩn đoán mạng trên máy trạm, máy chủ. Sau bài học, bạn cần tự viết được cấu hình IPv4 tĩnh, giải thích vai trò của DNS và search domain, khai báo default route, thử thay đổi có phương án khôi phục và thu thập bằng chứng từ trạng thái đang chạy.

## 1. Bốn thông tin trả lời bốn câu hỏi khác nhau

| Thành phần | Câu hỏi được giải quyết | Ví dụ trong bài | Điều chưa được bảo đảm |
| --- | --- | --- | --- |
| Địa chỉ và prefix | Máy dùng địa chỉ nguồn nào, mạng trực tiếp có phạm vi nào? | `192.0.2.20/24` | Chưa chứng minh có đường đến mạng ngoài |
| Default route | Gửi gói đi đâu nếu không có tuyến cụ thể hơn? | Qua `192.0.2.1` | Chưa chứng minh router chuyển tiếp được đến đích |
| DNS server | Hỏi máy chủ nào để phân giải tên? | `192.0.2.53` và `192.0.2.54` | Chưa chứng minh máy chủ có bản ghi cần tìm |
| Search domain | Có thể bổ sung hậu tố nào khi hỏi tên ngắn? | `lab.example.test` | Không tự tạo bản ghi DNS |

Hãy đọc yêu cầu “máy dùng IP tĩnh và DNS nội bộ” thành ít nhất hai việc: cấp một địa chỉ hợp lệ cho giao diện và cấu hình trình phân giải tên. Nếu cần truy cập dịch vụ ngoài subnet, còn phải có định tuyến và kết nối phía router.

Ví dụ, `192.0.2.20/24` thuộc mạng `192.0.2.0/24`. Trong lab Ethernet thông thường, máy gửi trực tiếp đến `192.0.2.53` cùng subnet; gói đến một mạng khác có thể đi qua gateway. Đặt DNS cùng subnet giúp bài thực hành tách lỗi DNS khỏi lỗi default route: mất default route chưa chắc làm mất liên lạc với DNS đó.

Prefix không phải một phần có thể bỏ qua. Nếu kế hoạch cấp `/24` nhưng bạn ghi `/16`, máy sẽ coi nhiều địa chỉ xa là trực tiếp trên liên kết và tìm láng giềng thay vì gửi đến router. Ngược lại, prefix quá hẹp có thể khiến gateway dự kiến không còn thuộc mạng trực tiếp.

## 2. Dữ kiện lab và điều kiện trước khi đổi mạng

### 2.1. Kế hoạch mẫu

Các địa chỉ và tên dưới đây chỉ dùng để minh họa. Chúng không đại diện cho một dịch vụ DNS hay gateway đang có sẵn. Hãy dựng lab cô lập tương ứng hoặc thay bằng thông số do quản trị viên cấp; không áp dụng nguyên mẫu lên mạng làm việc.

| Thuộc tính | Giá trị mẫu |
| --- | --- |
| Máy thực hành | Ubuntu có Netplan, quyền sudo và console máy ảo |
| Giao diện Ethernet | `enp1s0` |
| Backend của lab | `systemd-networkd`, khai báo bằng renderer `networkd` |
| Trình phân giải của lab | `systemd-resolved` đang hoạt động |
| IPv4 cấp cho máy | `192.0.2.20/24` |
| Gateway IPv4 | `192.0.2.1` trên cùng liên kết |
| DNS nội bộ | `192.0.2.53`, `192.0.2.54` |
| Search domain | `lab.example.test` |
| Bản ghi do người dựng lab chuẩn bị | `api.lab.example.test` trỏ đến dịch vụ thử nghiệm |

Để kiểm tra thành công việc phân giải, hai DNS phải được cấu hình trả lời vùng lab tương đương nhau và bản ghi mẫu phải thực sự tồn tại. Để kiểm tra ra mạng khác, router phải có khả năng chuyển tiếp và mạng đích phải có đường trả về. Bài không giả định có Internet và không cung cấp đầu ra thành công đã chạy trên một máy Ubuntu.

Tên giao diện của bạn có thể là `ens18`, `enp0s3` hoặc tên khác. Nếu cấu hình hiện tại dùng `match` và một ID logic, hãy giữ cách định danh đó; đừng thay bằng tên mẫu mà chưa kiểm tra. Nếu máy dùng NetworkManager, giữ renderer hiện hữu và đối chiếu hỗ trợ của phiên bản đang cài, thay vì chuyển backend chỉ để giống lab.

### 2.2. Địa chỉ phải được cấp, không chỉ “có vẻ chưa ai dùng”

Trước khi gán IP tĩnh, cần xác nhận với hệ thống quản lý địa chỉ hoặc quản trị viên rằng địa chỉ:

- Đúng VLAN, subnet và prefix của cổng đang nối.
- Chưa cấp cho máy khác, thiết bị mạng hay dịch vụ dự phòng.
- Được loại khỏi vùng cấp phát động hoặc được quản lý bằng cơ chế giữ chỗ phù hợp.
- Được phép dùng với MAC, cổng switch và chính sách của hạ tầng.

Ping không nhận phản hồi không chứng minh IP còn trống: thiết bị có thể tắt, chặn ICMP hoặc tạm ngắt mạng. Một xung đột IP cũng có thể chỉ lộ ra sau khi máy khác khởi động.

Trên cloud, “IP tĩnh” trong hệ điều hành và “địa chỉ cố định” do nền tảng cấp là hai lớp quản lý. Có môi trường yêu cầu guest tiếp tục dùng DHCP để nhận đúng cấu hình. Chỉ chuyển sang tĩnh khi mô hình mạng của nền tảng cho phép.

### 2.3. Ghi nhận hiện trạng bằng lệnh chỉ đọc

Chạy trong Ubuntu, thay tên giao diện theo máy:

~~~bash
ip -br link
ip -br address
ip -4 route show
ip -6 route show
ip rule show
sudo netplan get
sudo netplan get ethernets.enp1s0
systemctl is-active systemd-networkd
systemctl is-active NetworkManager
systemctl is-active systemd-resolved
resolvectl status
~~~

Một dịch vụ báo không hoạt động chưa tự nó là lỗi: máy có thể dùng backend khác. Mục đích là xác định ai đang quản lý giao diện và DNS trước khi sửa. `netplan get` hiển thị cấu hình nguồn đã hợp nhất; nó không thay cho việc đọc địa chỉ hay bảng route đang chạy. Tham khảo [netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Giữ bản ghi địa chỉ quản trị hiện tại, giao diện, route đến máy quản trị, DNS, renderer, phiên bản Ubuntu và Netplan. Nếu đang SSH qua chính giao diện sắp đổi IP, phiên hiện tại có thể rớt dù cấu hình mới đúng. Console hypervisor hoặc kênh quản trị ngoài băng phải sẵn sàng trước lần thử.

## 3. Tìm đúng nguồn cấu hình trước khi viết

Netplan nhận YAML từ các vị trí cấu hình của hệ thống, không chỉ một tệp bạn vừa mở. Với tên tệp khác nhau, thứ tự từ điển tham gia quyết định việc hợp nhất; với cùng tên, tệp ở vị trí ưu tiên cao hơn có thể che tệp ở vị trí thấp hơn. Tài liệu mô tả ưu tiên cùng tên theo `/run/netplan`, `/etc/netplan` rồi `/lib/netplan`. Mapping được hợp nhất, giá trị scalar có thể bị thay thế, còn sequence được nối. Xem [cách Netplan đọc và hợp nhất cấu hình](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Hệ quả thực tế: tạo thêm `99-static.yaml` không bảo đảm xóa địa chỉ, DNS hay route cũ. Nếu tệp cũ và mới cùng khai báo danh sách `addresses`, kết quả có thể chứa cả hai địa chỉ. Với `dhcp4` là scalar, giá trị sau có thể thay giá trị trước, nhưng bạn vẫn phải xem kết quả hợp nhất.

Đọc các tệp nguồn liên quan trên máy lab và đối chiếu với `sudo netplan get`. Chọn rõ tệp đang sở hữu cấu hình của giao diện. Nếu phải chỉnh nhiều tệp, lập danh sách và sao lưu từng tệp trước; đừng xóa cả thư mục Netplan để bắt đầu lại.

Trên image cloud, tệp có thể do cloud-init hoặc công cụ quản lý cấu hình sinh ra. Cloud-init có thể nhận cấu hình từ datasource, cấu hình hệ thống hoặc dòng lệnh kernel; thay đổi trực tiếp một tệp sinh ra cần phù hợp với vòng đời quản lý đó. Hãy xử lý ở nguồn quản lý được chấp thuận nếu cấu hình có khả năng bị tạo lại. Không tắt cloud-init toàn bộ để sửa một vấn đề DNS. Tham khảo [nguồn cấu hình mạng của cloud-init](https://docs.cloud-init.io/en/latest/reference/network-config.html).

Trong các bước tiếp theo, giả sử bạn đã xác định `/etc/netplan/50-lab.yaml` là tệp hiện có cần chỉnh, và kết quả hợp nhất không có cấu hình khác mâu thuẫn với yêu cầu. Đây là tên phục vụ lab; hãy dùng đúng tệp thực tế của bạn.

## 4. Cấu hình IPv4 tĩnh đầy đủ

### 4.1. Mẫu cho backend networkd

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.20/24
      nameservers:
        addresses:
          - 192.0.2.53
          - 192.0.2.54
        search:
          - lab.example.test
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
~~~

Mẫu tuân theo cấu trúc địa chỉ tĩnh, nameserver và route của [các ví dụ Netplan](https://netplan.readthedocs.io/en/stable/examples/). Hãy giữ các phần cấu hình khác mà máy thực sự cần; đoạn trên là cấu hình hoàn chỉnh cho giả định lab một giao diện, không phải lệnh ghi đè mọi máy Ubuntu.

| Khóa | Cách đọc |
| --- | --- |
| `network.version: 2` | Phiên bản định dạng cấu hình Netplan |
| `renderer: networkd` | Backend được giả định trong lab này |
| `ethernets.enp1s0` | Giao diện đích; tên phải khớp máy |
| `dhcp4: false` | Không lấy cấu hình bằng DHCPv4 trên giao diện |
| `addresses` của giao diện | Danh sách địa chỉ gán cho máy, kèm prefix |
| `nameservers.addresses` | Địa chỉ các DNS server để resolver sử dụng |
| `nameservers.search` | Danh sách hậu tố tìm kiếm tên |
| `routes` | Các tuyến cần cấu hình |
| `to: default` | Tuyến mặc định; với gateway IPv4 tương ứng `0.0.0.0/0` |
| `via` | Địa chỉ next hop, ở đây là router `192.0.2.1` |
| `metric` | Một yếu tố lựa chọn tuyến giữa các tuyến phù hợp |

`nameservers.addresses` không gán IP cho máy. Nếu đặt nhầm `192.0.2.20` tại đó, bạn đang yêu cầu máy hỏi chính địa chỉ ấy như một DNS server, dù trên máy chưa hề có dịch vụ DNS.

### 4.2. Giới hạn của mẫu đối với IPv6

Mẫu chỉ thay đổi chính sách DHCPv4 và khai báo thông tin IPv4. Nó không khẳng định máy chỉ còn IPv4. Địa chỉ tĩnh có thể tồn tại cùng địa chỉ nhận qua DHCP hoặc Router Advertisement; `dhcp4: false` không tự tắt SLAAC, DHCPv6, RA hoặc địa chỉ link-local IPv6. Các khóa này có vai trò riêng, như mô tả trong [tham chiếu YAML Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Trước khi sửa IPv6, hãy kiểm tra yêu cầu hạ tầng và cấu hình hợp nhất. Một gateway IPv6 nhận qua RA có thể vẫn tồn tại sau khi bạn thay IPv4. Việc nhìn thấy một route `default` trong `ip -6 route` không có nghĩa cấu hình default IPv4 bị lặp.

### 4.3. Default route không thay thế mọi route khác

Kernel chọn route theo đích và chính sách định tuyến; tuyến có prefix cụ thể hơn có thể được chọn trước tuyến mặc định. Ví dụ, route riêng đến một subnet nội bộ có thể khiến lưu lượng đi VPN, dù default route trỏ ra LAN. Nếu có policy routing, còn phải đọc `ip rule` và bảng được rule tham chiếu.

`metric: 100` không làm máy tự giám sát sức khỏe Internet. Trong tình huống đơn giản có các route cùng prefix và cùng bảng, metric thấp hơn thường được ưu tiên; một gateway còn tồn tại trong bảng nhưng mất kết nối phía sau vẫn có thể gây gián đoạn.

Đừng thêm default route thứ hai chỉ vì thấy hai card mạng. Trước tiên phải xác định lưu lượng nào đi mỗi đường, địa chỉ nguồn nào dùng, tuyến trả về và có cần nhiều bảng định tuyến hay không. Các tên `gateway4` và `gateway6` đã bị Netplan đánh dấu deprecated; cấu hình mới nên dùng `routes` với `to: default`. Gateway khác subnet cũng không được sửa bằng cách thêm `on-link: true` theo thói quen: tùy chọn đó không tạo ra kết nối lớp liên kết hoặc router thật.

## 5. DNS và search domain: cấu hình đúng đường phân giải

### 5.1. Dùng DNS nội bộ có khả năng trả lời cùng vùng

Trong lab, cả `192.0.2.53` và `192.0.2.54` phải biết vùng `lab.example.test`, hoặc cùng chuyển tiếp đến nơi có thể trả lời vùng đó. Nếu máy cần phân giải tên ngoài lab, DNS nội bộ cũng phải có chính sách phân giải hoặc chuyển tiếp phù hợp.

Đừng hiểu danh sách DNS là “mọi câu hỏi luôn hỏi máy đầu, nếu không có bản ghi thì hỏi máy thứ hai”. Resolver có trạng thái lựa chọn máy chủ; một phản hồi hợp lệ rằng tên không tồn tại không tương đương với máy chủ không phản hồi. Trộn DNS nội bộ với DNS công cộng như “backup” có thể khiến tên nội bộ thất bại hoặc bị gửi ra ngoài. Hướng dẫn của systemd-resolved yêu cầu các DNS trong cùng phạm vi phục vụ vùng tương đương nhau. Xem [systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

Bạn cần phân biệt:

- **Timeout:** không nhận câu trả lời trong thời gian chờ; cần kiểm tra đường mạng, dịch vụ và lọc gói.
- **NXDOMAIN:** có câu trả lời rằng tên không tồn tại theo dữ liệu DNS đang được hỏi.
- **Có địa chỉ nhưng truy cập ứng dụng thất bại:** tiếp tục kiểm tra route đến địa chỉ đó, cổng dịch vụ, TLS và ứng dụng.

Thay DNS ngẫu nhiên có thể che mất nguyên nhân hoặc làm việc phân giải tên nội bộ kém ổn định hơn.

### 5.2. Search domain hỗ trợ tên ngắn

Với cấu hình:

~~~yaml
nameservers:
  addresses:
    - 192.0.2.53
    - 192.0.2.54
  search:
    - lab.example.test
~~~

khi truy vấn tên đơn `api` qua đường phân giải hỗ trợ search domain, resolver có thể thử tên `api.lab.example.test`. Muốn kiểm tra quy tắc này bằng systemd-resolved, dùng:

~~~bash
resolvectl query api.lab.example.test
resolvectl query api
~~~

Lệnh đầu kiểm tra tên đầy đủ được yêu cầu trong lab. Lệnh sau kiểm tra tên ngắn trong bối cảnh search hiện hành. `resolvectl query` có quy tắc xử lý search cho tên một nhãn; các tùy chọn như `--search=no` hoặc truy vấn loại bản ghi bằng `--type` thay đổi hành vi đó. Vì vậy đừng thêm tùy chọn một cách tùy tiện rồi dùng kết quả để kết luận search domain hỏng. Tham khảo [resolvectl query](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

Search domain không:

- Tạo bản ghi `api` hoặc `api.lab.example.test` trên DNS.
- Đổi hostname của Ubuntu hay đăng ký máy vào một miền xác thực.
- Cài DNS server hoặc tạo route IP đến DNS.
- Bảo đảm mọi ứng dụng đều bổ sung hậu tố giống nhau.

Một ứng dụng có resolver riêng, dùng DNS qua HTTPS hoặc chạy trong container có cấu hình khác có thể có kết quả khác với host. Khi điều tra lỗi ứng dụng, ghi rõ lệnh và đường phân giải đã dùng.

### 5.3. Phân biệt search domain và route-only domain

Trong mô hình split DNS dùng systemd-resolved, tên miền còn giúp chọn phạm vi DNS phù hợp. Cần phân biệt ba cách biểu diễn:

| Giá trị | Ý nghĩa cần nhớ |
| --- | --- |
| `lab.example.test` | Search domain thông thường; có thể bổ sung cho tên ngắn và tham gia lựa chọn phạm vi DNS |
| `~lab.example.test` | Route-only domain; chọn DNS cho các tên thuộc miền này, không dùng làm hậu tố tìm tên ngắn |
| `~.` | Route-only domain ở gốc; có thể thu hút các truy vấn không có miền khớp cụ thể hơn |

Ví dụ, một VPN dùng route-only domain `~lab.example.test` có thể phân giải được `api.lab.example.test` nhưng không tự làm `api` thành tên đầy đủ. Nếu muốn người dùng gõ tên ngắn, đó là một yêu cầu khác cần cấu hình search phù hợp.

Đây là **định tuyến truy vấn DNS**, không phải bảng route IP. Sau khi resolver chọn `192.0.2.53`, kernel vẫn cần có đường IP đến địa chỉ DNS ấy. Nhãn `DefaultRoute` trong thông tin DNS cũng không phải bằng chứng rằng kernel đã có default route IPv4.

Các khả năng split DNS phụ thuộc renderer, phiên bản Netplan và resolver thực tế. Chỉ dùng cú pháp mở rộng khi môi trường hỗ trợ và kiểm tra được trạng thái sau áp dụng; bài lab cơ bản giữ search domain thông thường. Tránh tự đặt vùng unicast mới dưới `.local` vì hậu tố đó có ý nghĩa mDNS. Tham khảo [mô hình phân giải và lựa chọn phạm vi DNS của systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

### 5.4. Vì sao thấy 127.0.0.53 trong resolv.conf?

Trên nhiều hệ thống Ubuntu dùng systemd-resolved, `/etc/resolv.conf` trỏ đến tệp stub và chứa `127.0.0.53`. Đó là địa chỉ resolver cục bộ, không nhất thiết là DNS upstream thật. Kiểm tra bằng:

~~~bash
ls -l /etc/resolv.conf
readlink -f /etc/resolv.conf
resolvectl status enp1s0
~~~

Đọc trường DNS server và domain của đúng link, đồng thời xem trạng thái toàn cục khi có VPN hay nhiều giao diện. Đừng ghi trực tiếp DNS mới vào `/etc/resolv.conf` hoặc đặt immutable để “giữ DNS”: cách đó có thể cắt rời tệp khỏi công cụ quản lý và phá xử lý DNS theo link.

Nếu lab không chạy systemd-resolved, `resolvectl` không phải công cụ phù hợp để kiểm chứng resolver ấy. Hãy quay về sơ đồ quản lý đã xác định, dùng công cụ backend tương ứng và ghi rõ khác biệt. Không khởi động hoặc thay resolver chỉ để có cùng đầu ra với bài.

### 5.5. DNS tĩnh có thể cùng tồn tại với DNS nhận tự động

Khai báo nameserver tĩnh không có nghĩa mọi nguồn DNS khác biến mất. Kiểm tra cả DHCPv4, DHCPv6, RA, VPN và cấu hình toàn cục. Đặc biệt, thêm `addresses` tĩnh khi `dhcp4: true` vẫn có thể để máy nhận thêm một địa chỉ DHCPv4.

Với backend networkd, Netplan cung cấp `dhcp4-overrides.use-dns: false` để không sử dụng DNS nhận bằng DHCPv4. Đây là lựa chọn cho tình huống vẫn cần DHCP, không phải phần phải thêm vào mẫu `dhcp4: false`. Nó không tắt địa chỉ DHCP, không tự bỏ route DHCP và không xử lý mọi nguồn DNS IPv6. `use-routes: false` lại có tác động khác: bỏ các route DHCP, không chỉ riêng default route.

Nếu cả DHCPv4 và DHCPv6 cùng bật với networkd, hãy đối chiếu yêu cầu về các khóa và giá trị override tương ứng trước khi cấu hình. Không sao chép tùy chọn theo tài liệu “stable” vào một Ubuntu cũ khi chưa kiểm tra phiên bản hỗ trợ. Tham chiếu các mục DHCP override trong [YAML Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

## 6. Thay đổi cấu hình như một giao dịch có thể khôi phục

Quy trình gồm: ghi nhận hiện trạng → sao lưu nguồn → sửa → kiểm tra hợp nhất và sinh cấu hình → thử có thời hạn → xác minh → xác nhận giữ cấu hình. Nếu không đạt, khôi phục nguồn và trạng thái đang chạy.

### 6.1. Chuẩn bị console và sao lưu đúng tệp

Ở lab máy ảo, tạo snapshot nếu quy trình của bạn cho phép và bảo đảm mở được console. Giữ phiên SSH hiện tại để quan sát, nhưng chuẩn bị việc kết nối lại bằng IP mới. Không thay đồng thời nhiều thành phần không liên quan trong lần thực hành đầu.

Đoạn lệnh dưới dành cho **Bash trên Ubuntu**. Nó giả định tệp `50-lab.yaml` đã tồn tại và là tệp được lựa chọn ở phần trước. Chạy từng bước; nếu kiểm tra hoặc sao lưu lỗi, dừng trước khi sửa.

~~~bash
NETPLAN_FILE=/etc/netplan/50-lab.yaml
BACKUP_FILE="/root/netplan-backups/50-lab.yaml.$(date +%Y%m%d-%H%M%S)"

sudo test -f "$NETPLAN_FILE"
sudo install -d -m 0700 /root/netplan-backups
sudo cp -a -- "$NETPLAN_FILE" "$BACKUP_FILE"
sudo test -s "$BACKUP_FILE"
printf 'Backup: %s\n' "$BACKUP_FILE"
~~~

Ghi lại đường dẫn backup thực tế để phục hồi từ console khác nếu phiên làm việc mất. Thư mục backup ở ngoài các nguồn Netplan nhằm tránh bản sao bị đọc như một cấu hình mạng bổ sung. Nếu tệp nguồn hợp lệ có thể rỗng theo thiết kế riêng, hãy xác minh bản sao theo nội dung và metadata thay vì áp dụng tiêu chí `test -s` của lab này.

Sao lưu những tệp khác nếu chúng cũng nằm trong kế hoạch sửa; backup một tệp không thể hoàn tác các thay đổi bạn làm ở tệp khác. Đồng thời lưu kết quả địa chỉ, route, DNS và cấu hình hợp nhất trước thay đổi để có cơ sở đối chiếu.

### 6.2. Chỉnh sửa có chủ đích và giữ quyền truy cập hạn chế

~~~bash
sudoedit "$NETPLAN_FILE"
sudo chown root:root "$NETPLAN_FILE"
sudo chmod 0600 "$NETPLAN_FILE"
sudo stat -c '%a %U:%G %n' "$NETPLAN_FILE"
~~~

Chèn hoặc sửa đúng cây cấu hình của giao diện. Dùng dấu cách để thụt lề YAML, không dùng tab. `addresses` phải nằm dưới đúng đối tượng: cùng tên khóa nhưng khác vị trí có ý nghĩa khác nhau.

Quyền `0600` với chủ sở hữu root giới hạn quyền đọc và ghi cấu hình. Netplan khuyến nghị YAML chỉ root đọc và ghi; một số cấu hình mạng còn có thể chứa thông tin nhạy cảm. Chỉ chỉnh quyền trên tệp đã chọn, không chạy chmod đệ quy trên toàn hệ thống. Xem [hướng dẫn bảo mật Netplan](https://netplan.readthedocs.io/en/stable/security/).

### 6.3. Đọc cấu hình hợp nhất và sinh cấu hình backend

~~~bash
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Ở kết quả hợp nhất, đối chiếu cụ thể:

- Đúng giao diện và renderer dự kiến.
- `dhcp4` đúng chính sách; địa chỉ tĩnh chỉ gồm những địa chỉ được cấp.
- DNS và search domain không còn giá trị ngoài dự kiến.
- Route mặc định đúng next hop, không có route xung đột từ nguồn khác.
- Các cấu hình đang cần cho máy ngoài giao diện lab vẫn được giữ.

Trong sử dụng tương tác thông thường trên máy đã khởi động, `netplan generate` sinh cấu hình backend và phát hiện lỗi cấu hình mà không áp dụng mạng mới. Lệnh thành công không chứng minh VLAN, gateway hay DNS thực sự tồn tại. Tham khảo [netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Nếu lệnh báo lỗi, sửa nguồn rồi chạy lại. Không chuyển ngay sang `netplan apply` với hy vọng nó tự sửa lỗi thụt lề hoặc khóa không được hỗ trợ. Không chỉnh tệp backend sinh tự động làm phương án cấu hình lâu dài vì lần generate sau có thể tạo lại chúng.

### 6.4. Thử với thời hạn rồi mới xác nhận

Từ console hoặc phiên có phương án truy cập dự phòng:

~~~bash
sudo netplan try --timeout 120
~~~

Netplan thử áp dụng và chờ xác nhận trong khoảng thời gian đã chọn. Chuẩn bị sẵn một console hoặc phiên thứ hai để kiểm tra nhanh địa chỉ, route và phân giải tên. Nếu thời gian 120 giây không đủ với cấu trúc mạng của bạn, chọn thời hạn thích hợp trước khi thử; không xác nhận vội chỉ để tránh hết giờ.

Khi cấu hình đạt tiêu chí đã định, xác nhận theo lời nhắc của chương trình. Cấu hình đã được áp dụng trong quá trình `try`; sau khi xác nhận thành công, không cần chạy thêm `apply` chỉ để “lưu lần nữa”.

Nếu không xác nhận, Netplan có cơ chế quay lại. Tuy vậy tài liệu nêu các trường hợp rollback có vấn đề, đặc biệt cần chú ý thiết bị ảo; sau timeout hoặc hủy phải kiểm tra việc hoàn nguyên có thực sự xảy ra. Cũng cần xác nhận nội dung trên đĩa trước khi reboot. Xem [netplan try và các giới hạn](https://netplan.readthedocs.io/en/stable/netplan-try/).

Không dùng việc giữ được một phiên SSH cũ làm tiêu chí duy nhất. Kiểm tra khả năng tạo kết nối mới đến IP quản trị dự kiến, vì kết nối đang có và kết nối mới không cung cấp cùng bằng chứng.

### 6.5. Khôi phục khi cấu hình thử không đạt

Từ console, kiểm tra địa chỉ, route và nguồn YAML thực tế sau timeout. Nếu cần trả về cấu hình ban đầu, dùng đúng backup đã ghi nhận. Các biến sau phải còn đúng; nếu mở shell mới, gán lại chúng bằng đường dẫn thực tế trước khi chạy:

~~~bash
sudo cp -a -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo netplan get ethernets.enp1s0
sudo netplan generate
sudo netplan apply
~~~

Trong quy trình này, `apply` dùng để áp dụng lại cấu hình đã phục hồi, từ console có thể kiểm soát. Chỉ chạy sau khi xác nhận bản sao đúng tệp và generate thành công. Nếu bạn đã chỉnh nhiều nguồn, phục hồi tất cả nguồn trong kế hoạch trước khi áp dụng.

Sau đó kiểm tra lại địa chỉ quản trị cũ, route đến nơi quản trị và DNS cũ; thử kết nối mới. Nếu nguồn trên đĩa và trạng thái runtime chưa khớp, không reboot để đoán kết quả. Điều tra bằng console và đối chiếu từng lớp.

Không minh họa xử lý sự cố bằng `ip addr flush`, xóa default route của phiên SSH hoặc reset toàn bộ mạng. Các thao tác đó có thể làm mất kênh quản trị mà chưa giải thích được nguyên nhân.

## 7. Kiểm chứng từ nguồn cấu hình đến ứng dụng

Không dùng một lệnh duy nhất để kết luận mạng đã đúng. Mỗi lớp cung cấp một loại bằng chứng khác nhau:

| Lớp | Công cụ | Có thể xác nhận |
| --- | --- | --- |
| Nguồn khai báo | `netplan get` | Kết quả hợp nhất có đúng ý định |
| Sinh backend | `netplan generate` | Cấu hình được Netplan chấp nhận ở bước sinh |
| Giao diện | `ip address` | Địa chỉ thực sự đang gắn trên giao diện |
| Quyết định định tuyến | `ip route get` | Kernel chọn đường và địa chỉ nguồn nào |
| Resolver đang chạy | `resolvectl status` | DNS và domain hiện hành theo link |
| Phân giải tên | `resolvectl query`, `dig` | Kết quả của đường truy vấn được chỉ định |
| Ứng dụng qua NSS | `getent ahosts` | Kết quả tên theo cấu hình NSS trên host |
| Kết nối dịch vụ | Công cụ của dịch vụ lab | Địa chỉ và cổng ứng dụng có dùng được |

### 7.1. Địa chỉ và liên kết

~~~bash
ip -br link show dev enp1s0
ip -4 address show dev enp1s0
ip -6 address show dev enp1s0
~~~

Cần nhìn thấy địa chỉ IPv4 được cấp cùng đúng prefix. Nếu thấy thêm địa chỉ ngoài dự kiến, kiểm tra nguồn hợp nhất, DHCP và công cụ quản lý khác. Một giao diện có thể mang nhiều địa chỉ; việc nhìn thấy IP mong muốn chưa chứng minh mọi địa chỉ dư đã biến mất. Tham khảo [ip address](https://man7.org/linux/man-pages/man8/ip-address.8.html).

Nếu link không có carrier, hãy kiểm tra cáp, cổng switch hoặc trạng thái card mạng ảo trước khi đổi DNS. Cấu hình YAML đúng không thể sửa một card ảo bị ngắt khỏi virtual switch.

### 7.2. Bảng route và đường đến DNS

~~~bash
ip -4 route show table main
ip rule show
ip -4 route get 192.0.2.53
ip -4 route get 198.51.100.10
ip neigh show dev enp1s0
~~~

Trong mô hình lab cơ bản:

- Đường đến `192.0.2.53` dự kiến dùng liên kết trực tiếp qua `enp1s0`, với địa chỉ nguồn phù hợp.
- `198.51.100.10` là đích minh họa ngoài subnet. Quyết định route dự kiến đi qua `192.0.2.1` nếu không có route cụ thể hơn hoặc rule khác.
- Bảng IPv4 dự kiến có route mặc định đúng gateway; các route của VPN hoặc giao diện khác phải được giải thích nếu chúng thay đổi kết quả.

`ip route get` thực hiện tra cứu đường đi; nó không gửi phép thử đến đích và không chứng minh đích phản hồi. Bạn có thể dùng địa chỉ minh họa ở đây để đọc quyết định của kernel mà không coi đó là dịch vụ thật. Tham khảo [ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

Nếu bảng neighbor có mục `INCOMPLETE` hoặc `FAILED` cho gateway sau khi có lưu lượng thử phù hợp, kiểm tra liên kết, VLAN, prefix và gateway. Không kết luận gateway hỏng chỉ từ một mục chưa được tạo. Ping gateway có thể giúp quan sát nhưng phản hồi ICMP không phải điều kiện bắt buộc trên mọi hạ tầng.

Với policy routing, hãy đọc thêm các bảng được rule sử dụng. `ip -4 route show` mặc định không cung cấp toàn bộ bức tranh của mọi bảng. Tương tự, dùng `ip -6 route` để điều tra IPv6 thay vì suy từ bảng IPv4.

### 7.3. DNS hiện hành, tên đầy đủ và tên ngắn

~~~bash
resolvectl status enp1s0
resolvectl query api.lab.example.test
resolvectl query api
~~~

Đối chiếu DNS server, search domain và link xử lý truy vấn. Nếu chỉ nhìn tệp YAML, bạn có thể bỏ sót DNS do DHCP, VPN hoặc công cụ khác đưa vào runtime. Đọc thêm `resolvectl status` không giới hạn link khi máy có nhiều kết nối.

Nếu tên đầy đủ phân giải được nhưng tên ngắn không được, ưu tiên kiểm tra search domain, đường phân giải của ứng dụng và khả năng trùng tên. Nếu cả hai không được, trước tiên kiểm tra đường IP đến DNS và phản hồi của vùng DNS.

Không lấy việc DNS trả bản ghi AAAA để kết luận truy vấn đã đi qua IPv6. Địa chỉ của DNS server xác định đường truyền đến server; loại bản ghi được hỏi là vấn đề khác. Một DNS liên lạc bằng IPv4 vẫn có thể trả lời bản ghi AAAA.

### 7.4. Kiểm tra đường mà nhiều ứng dụng hệ thống dùng

~~~bash
getent ahosts api.lab.example.test
getent ahosts api
~~~

`getent` tra cứu qua các thư viện Name Service Switch, được điều khiển bởi `/etc/nsswitch.conf`. Kết quả có thể đến từ `/etc/hosts` hoặc nguồn khác; thành công không tự chứng minh vừa có truy vấn DNS ra mạng. Xem [getent và cơ sở dữ liệu ahosts](https://man7.org/linux/man-pages/man1/getent.1.html).

Nếu `getent` và `resolvectl` khác nhau, ghi nhận sự khác biệt rồi kiểm tra cấu hình NSS, dữ liệu cục bộ và resolver. Với ứng dụng trong container hay có resolver riêng, tiếp tục kiểm tra bên trong đúng môi trường chạy ứng dụng. Kết quả của host không tự đại diện cho container.

### 7.5. Hỏi trực tiếp từng DNS khi cần tách lỗi

Nếu lab có công cụ `dig` và bạn được phép truy vấn các DNS nội bộ đã dựng:

~~~bash
dig @192.0.2.53 api.lab.example.test. A
dig @192.0.2.54 api.lab.example.test. A
~~~

Hai lệnh hỏi rõ tên tuyệt đối và loại bản ghi A đến từng DNS. Đọc mã phản hồi, phần trả lời, server được dùng và thời gian; không chỉ nhìn mã thoát của lệnh. Chỉ dùng địa chỉ DNS thực tế của lab được phép, thay cho địa chỉ tài liệu khi cần.

`dig @server` giúp tách câu hỏi “DNS này có trả lời bản ghi không?” khỏi việc resolver hệ thống chọn DNS nào. Nó không kiểm chứng search domain hoặc toàn bộ đường phân giải của ứng dụng. Nếu hỏi trực tiếp thành công nhưng `resolvectl` thất bại, tập trung vào cấu hình resolver, link và DNS routing. Tham khảo [dig trong tài liệu BIND](https://bind9.readthedocs.io/en/stable/manpages.html#dig-dns-lookup-utility).

Sau khi tên ra đúng địa chỉ, dùng công cụ phù hợp kiểm tra dịch vụ thử nghiệm được lab cung cấp. Đăng nhập được máy bằng IP không chứng minh dịch vụ web, TLS hoặc tên ứng dụng đã đúng; đó là các tiêu chí tiếp theo.

## 8. Chẩn đoán theo triệu chứng

Các hướng dưới đây là điểm bắt đầu, cần đối chiếu với bằng chứng. Không thay nhiều giá trị cùng lúc vì sẽ khó biết sửa đổi nào có tác dụng.

| Triệu chứng | Cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| `generate` báo lỗi YAML | Dòng lỗi, thụt lề, tab, cấu trúc danh sách | Sửa nguồn rồi generate lại; chưa áp dụng |
| `generate` báo khóa không hỗ trợ | Phiên bản Netplan, renderer, tài liệu tương ứng | Chọn cú pháp được môi trường hỗ trợ |
| Không thấy IP tĩnh trên giao diện | Tên hoặc match, cấu hình hợp nhất, backend, bước apply/try | Sửa đúng đối tượng, đọc log backend liên quan |
| Có thêm IP không mong muốn | DHCP, danh sách addresses từ nhiều tệp, quản lý song song | Xử lý nguồn gây thêm địa chỉ; không xóa runtime để che lỗi |
| Có IP nhưng mất liên lạc cùng VLAN | Carrier, VLAN, prefix, xung đột IP, lọc gói | Kiểm tra lớp liên kết và kế hoạch cấp IP |
| Đi cùng subnet được, ra subnet khác không được | Default route, rule, gateway, đường trả về | Dùng route get đến đích thật rồi kiểm tra router |
| DNS cùng subnet dùng được dù không ra mạng ngoài | Route trực tiếp khác default route | Sửa đường ra ngoài; chưa cần đổi DNS nội bộ |
| Đi IP được nhưng tên đầy đủ thất bại | Đường đến DNS, server hiện hành, phản hồi DNS | Phân biệt timeout, NXDOMAIN và lỗi resolver |
| Tên đầy đủ được, tên ngắn không được | Search domain thường hay route-only, resolver ứng dụng | Bổ sung đúng search domain nếu yêu cầu cần tên ngắn |
| `dig @DNS` được nhưng tra cứu hệ thống không được | DNS đang chọn, domain routing, NSS, resolv.conf | Sửa nguồn quản lý đúng; kiểm chứng lại hai đường |
| `getent` được nhưng DNS được hỏi trả NXDOMAIN | hosts, cache, NSS và vùng DNS đang hỏi | Xác định nguồn kết quả; không kết luận DNS đã tốt |
| Sau reboot cấu hình đổi lại | Cloud-init, công cụ quản lý, nguồn trên đĩa | Sửa tại nguồn sở hữu cấu hình theo quy trình |
| Hết giờ try nhưng mạng chưa như cũ | Runtime và YAML thực tế, giới hạn rollback | Dùng console, phục hồi backup và kiểm chứng |

Có thể đọc log của đúng backend sau khi xác định nó:

~~~bash
journalctl -b -u systemd-networkd --no-pager -n 80
journalctl -b -u systemd-resolved --no-pager -n 80
~~~

Với máy dùng NetworkManager, đọc log của NetworkManager thay vì coi việc networkd không quản lý giao diện là sự cố. Log cần được đọc cùng thời điểm thay đổi và tên giao diện, không dùng một thông báo cũ để giải thích mọi lỗi hiện tại.

## 9. Bài thực hành và câu hỏi tự giải

Các tình huống A–E độc lập. Không cộng dồn cấu hình hoặc lấy địa chỉ của tình huống trước sang tình huống sau.

### Tình huống A — Viết cấu hình từ kế hoạch cấp phát

Một máy lab dùng networkd, giao diện `enp1s0`, systemd-resolved hoạt động. Người quản trị đã cấp `192.0.2.30/24`, gateway `192.0.2.1`; DNS `192.0.2.53` và `192.0.2.54` phục vụ cùng vùng `lab.example.test`. IPv4 không dùng DHCP. Không có nguồn cấu hình khác mâu thuẫn.

1. Viết YAML chứa địa chỉ tĩnh, DNS, search domain và default route metric 100.
2. Chỉ ra hai lệnh dùng để kiểm tra trước khi thay runtime.
3. Nêu bằng chứng cần có trước khi xác nhận try.
4. Nếu chưa có DNS hoặc router trong lab, phần nào vẫn kiểm tra được và phần nào phải ghi “chưa xác minh”?

### Tình huống B — Kết quả tên không đồng nhất

`getent ahosts api.lab.example.test` trả một địa chỉ. Hỏi trực tiếp DNS nội bộ bằng `dig` lại nhận NXDOMAIN. Có thể kết luận DNS nội bộ tốt không? Hãy đề xuất bước kiểm tra tiếp theo, không sửa DNS ngẫu nhiên.

### Tình huống C — Có route-only domain

Máy phân giải được `api.lab.example.test`. Resolver chỉ có domain `~lab.example.test` trên link nội bộ, còn `api` không phân giải được. Vì sao kết quả này có thể phù hợp với cấu hình? Nếu cần tên ngắn thì phải làm rõ yêu cầu gì?

### Tình huống D — Kiểm tra prefix và gateway

Máy được ghi `192.0.2.70/26`, default route qua `192.0.2.1`. Trong mô hình Ethernet thông thường của bài, hai địa chỉ có cùng subnet không? Có nên thêm `on-link: true` ngay để tránh lỗi không?

### Tình huống E — Cấu hình tĩnh nhưng còn IPv6

Bạn đổi `dhcp4` thành false và gán IPv4 tĩnh. Sau đó `ip -6 address` vẫn có địa chỉ và `ip -6 route` vẫn có default route. Điều đó có đủ để khẳng định Netplan không áp dụng thay đổi không? Cần kiểm tra gì?

## 10. Gợi ý tự đối chiếu

### Đáp án A

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.30/24
      nameservers:
        addresses:
          - 192.0.2.53
          - 192.0.2.54
        search:
          - lab.example.test
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
~~~

Hai bước trước thay runtime là đọc `sudo netplan get ethernets.enp1s0` và chạy `sudo netplan generate`. Chúng không thay thế backup hay console.

Trước khi xác nhận try, cần thấy IP/prefix đúng, route lookup chọn đường đúng, resolver dùng DNS và search dự kiến, tên đầy đủ và tên ngắn đạt yêu cầu trong lab có DNS. Nếu thay địa chỉ quản trị, kiểm tra được kết nối quản trị mới bằng địa chỉ dự kiến.

Khi lab chưa có DNS hoặc gateway, vẫn có thể kiểm tra cú pháp, cấu hình hợp nhất, việc gắn địa chỉ và quyết định route của kernel. Phải ghi rõ chưa xác minh trao đổi với DNS, phân giải bản ghi và chuyển tiếp qua router. Không tạo đầu ra “thành công” để điền vào báo cáo.

### Đáp án B

Chưa thể kết luận DNS tốt. Kết quả `getent` có thể do dữ liệu hosts, NSS hoặc cache; cũng có thể bạn đang hỏi hai phạm vi DNS khác nhau. Đối chiếu `/etc/hosts`, dòng hosts trong `/etc/nsswitch.conf`, trạng thái resolver và DNS thực tế được từng lệnh sử dụng. Ghi rõ tên đầy đủ, loại bản ghi và server của phép thử trực tiếp, rồi xác định vùng DNS cần có bản ghi.

### Đáp án C

Route-only domain phục vụ lựa chọn phạm vi DNS cho tên đã thuộc miền, không tạo hậu tố cho tên ngắn. Vì vậy FQDN được còn `api` thất bại là tình huống có thể giải thích được. Nếu cần gõ `api`, xác nhận search domain thông thường thích hợp, tránh tên ngắn trùng giữa các miền, rồi cấu hình và thử bằng đúng đường resolver ứng dụng dùng.

### Đáp án D

`192.0.2.70/26` thuộc mạng `192.0.2.64/26`, có phạm vi địa chỉ host thông thường từ `192.0.2.65` đến `192.0.2.126`. `192.0.2.1` thuộc subnet khác. Trước tiên phải xác nhận lại IP, prefix và gateway với kế hoạch cấp phát. Chỉ dùng cấu hình gateway ngoài prefix khi hạ tầng thật sự yêu cầu và có cơ chế lớp liên kết thích hợp; `on-link` không tự làm gateway đó tồn tại.

### Đáp án E

Không đủ. DHCPv4 là một nguồn cấu hình riêng; IPv6 có thể được nhận qua RA/SLAAC, DHCPv6 hoặc được khai báo tĩnh. Địa chỉ link-local cũng là vấn đề riêng. Kiểm tra IPv4 để xác nhận thay đổi được yêu cầu, đồng thời đọc cấu hình IPv6 và runtime để giải thích nguồn của địa chỉ, route IPv6. Không tắt IPv6 chỉ vì mục tiêu hiện tại là đổi IPv4.

## 11. Tiêu chí hoàn thành và báo cáo thực hành

Một lần cấu hình chỉ được coi là đạt khi nguồn cấu hình và trạng thái đang chạy cùng phù hợp với kế hoạch. Báo cáo cần phân biệt **đã quan sát**, **suy luận từ cấu hình** và **chưa kiểm chứng**.

| Mục báo cáo | Nội dung cần ghi |
| --- | --- |
| Môi trường | Ubuntu, phiên bản Netplan, renderer, resolver, tên giao diện |
| Kế hoạch | IP/prefix đã cấp, gateway, DNS, search domain và nguồn cấp thông số |
| Tệp nguồn | Tệp đã sửa, các nguồn hợp nhất liên quan, công cụ đang sở hữu cấu hình |
| Khôi phục | Đường dẫn backup, cách vào console, kết quả rollback nếu đã thử |
| Kiểm tra trước áp dụng | Kết quả get và generate, lỗi hoặc cảnh báo đã xử lý |
| Runtime | Địa chỉ, route lookup đến DNS và đích ngoài subnet, rule liên quan |
| Phân giải tên | DNS hiện hành, kết quả FQDN, tên ngắn, đường truy vấn được dùng |
| Quản trị và dịch vụ | Kết nối mới đến máy, phép thử dịch vụ thật được lab cung cấp |
| Giới hạn | Thành phần chưa có trong lab và phép thử chưa thể hoàn thành |

Trước khi kết thúc, bảo đảm không còn địa chỉ hoặc DNS dư ngoài kế hoạch; nguồn trên đĩa là cấu hình bạn muốn dùng ở lần khởi động tới. Nếu cần kiểm tra tính bền vững sau reboot, thực hiện trong cửa sổ đã chuẩn bị console và lặp lại các kiểm chứng cần thiết. Việc áp dụng thành công một lần chưa tự chứng minh rằng công cụ quản lý khác sẽ không ghi lại cấu hình.

Người học cần giải thích được vì sao mỗi lệnh có mặt trong báo cáo. Đó là cơ sở để phân biệt lỗi địa chỉ, định tuyến, DNS và ứng dụng khi quản trị các máy Ubuntu tiếp theo.
