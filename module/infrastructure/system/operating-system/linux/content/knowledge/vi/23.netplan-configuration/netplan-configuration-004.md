# Cấu hình Ethernet bằng DHCP cho IPv4 và IPv6

## 1. Bật DHCP là yêu cầu một cơ chế, không phải nhập một IP cố định

Với Ethernet cấu hình động, Netplan mô tả ý định; backend như systemd-networkd hoặc NetworkManager thực hiện việc cấu hình theo hỗ trợ và chính sách. Server, router và hạ tầng mạng vẫn phải cung cấp dịch vụ phù hợp.

Đặc biệt, DHCPv4 và DHCPv6 không phải hai bản sao có cùng chức năng:

~~~text
IPv4:
  DHCPv4 có thể cung cấp address, mask, router và các option khác.

IPv6:
  Address có thể từ SLAAC hoặc DHCPv6 stateful.
  Thông tin khác có thể từ DHCPv6 stateless hoặc RA theo hỗ trợ.
  Default router thông thường được học qua Router Advertisement,
  hoặc được cấu hình bằng route riêng.
~~~

Chỉ thêm `dhcp6: true` không tự tạo một router IPv6 hoặc một default route. Một môi trường có DHCPv4 chưa chắc có DHCPv6/RA.

Sau bài này, bạn có thể:

- Viết khai báo Ethernet DHCPv4 và DHCPv6 phù hợp trong Netplan.
- Phân biệt DHCPv6 stateful, stateless, SLAAC và Router Advertisement.
- Chọn đúng renderer, ID/match và nguồn cấu hình.
- Hiểu route/DNS do DHCP, RA hoặc cấu hình khác cung cấp.
- Áp thử trên VM riêng có console, giữ khả năng khôi phục.
- Xác minh address, route, resolver, backend log và phần chưa được kiểm chứng.
- Chẩn đoán khi chỉ IPv4 hoạt động, chỉ có IPv6 link-local hoặc có address nhưng thiếu đường ra.

Lab chỉ dành cho VM Ubuntu riêng trong mạng thực hành được phép. Không đổi cấu hình Ethernet đang mang một phiên SSH quan trọng mà chưa có console/recovery. Bài không dựng một DHCP/RA server trên mạng đang dùng chung.

## 2. DHCPv4 cung cấp gì?

### 2.1. Client, server và lease

Một client DHCPv4 yêu cầu cấu hình; server có thể cấp address và các option theo policy. Address thường đi cùng một thời hạn lease, với cơ chế gia hạn/rebind khi phù hợp.

Mô hình cấp mới thường được học qua:

~~~text
Discover → Offer → Request → Acknowledge
~~~

Đó không phải chuỗi bắt buộc xuất hiện nguyên vẹn ở mọi lần khởi động/capture. Client có thể còn thông tin lease trước, gia hạn hoặc ở trạng thái khác.

DHCPv4 dùng UDP, với client/server port quen thuộc 68/67 trong mô hình cơ bản. Relay và các mở rộng có chi tiết riêng. Xem [RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html).

### 2.2. Address, subnet, route và DNS là các dữ kiện khác nhau

Một lease có thể mang:

| Dữ kiện | Vai trò |
|---|---|
| Address | IPv4 được cấp cho interface |
| Mask/prefix | Mô tả phần mạng trong cơ chế tương ứng |
| Router/routes | Cung cấp đường đi theo option/chính sách |
| DNS server/search domain | Thông tin resolver nếu được cung cấp/chấp nhận |
| Lease/timer | Vòng đời cấp phát và gia hạn |
| Các option khác | Theo hạ tầng và hỗ trợ client/backend |

Server có thể không cấp đủ mọi option bạn muốn. Client cũng có thể được cấu hình bỏ DNS hoặc route từ DHCP.

Có address chưa chứng minh có default route. Có route chưa chứng minh gateway hoạt động. Có DNS server trong runtime chưa chứng minh lookup một domain thành công.

### 2.3. DHCP không cam kết address giữ nguyên

Address có thể đổi khi lease/pool/policy/client identity thay đổi. Reservation có thể giúp hạ tầng cấp ổn định hơn, nhưng đó là policy server, không phải client tự biến DHCP thành static.

Khi cần dịch vụ có endpoint ổn định, phải phối hợp reservation/DNS/discovery hoặc thiết kế thích hợp. Không chép address hiện được thuê vào YAML static rồi bỏ qua pool DHCP và khả năng trùng.

DHCP không phải xác thực an toàn cho mọi thông tin mạng. Dùng một server thử không được phép trên LAN có thể làm các máy khác nhận sai gateway/DNS; bài chỉ dùng dịch vụ hạ tầng đã được chuẩn bị.

## 3. IPv6: tách bốn câu hỏi

### 3.1. Link-local không phải address được DHCPv6 cấp

Một Ethernet interface IPv6 thường có link-local để giao tiếp trong link. Nó không tự chứng minh có DHCPv6 hoặc kết nối IPv6 ra ngoài link.

~~~text
Có link-local?
Có address phù hợp để giao tiếp ngoài link?
Có on-link/default route?
Có DNS và ứng dụng hoạt động?
~~~

Bốn câu hỏi cần kiểm tra riêng. Không tắt link-local để “chỉ giữ DHCPv6”; nó có vai trò quan trọng trong ND/RA và hoạt động IPv6 trên loại link này.

### 3.2. SLAAC và Router Advertisement

Router Advertisement thuộc ICMPv6/Neighbor Discovery. RA có thể cung cấp thông tin router, prefix và các tham số theo cấu hình/hỗ trợ.

SLAAC sử dụng prefix phù hợp và cơ chế tạo interface identifier để hình thành address. Nó không đồng nghĩa lấy address từ DHCPv6 server.

Các bit/giá trị không được trộn:

| Thông tin | Câu hỏi nó giúp trả lời |
|---|---|
| M trong RA | Có chỉ dẫn dùng cơ chế managed address configuration không? |
| O trong RA | Có chỉ dẫn lấy thông tin khác qua cơ chế tương ứng không? |
| A trong Prefix Information Option | Prefix đó có dùng cho autonomous address configuration không? |
| L trong Prefix Information Option | Prefix được quảng bá là on-link theo cơ chế này không? |
| Router Lifetime | Router có vai trò default router trong khoảng thời gian tương ứng không? |

M/O không nằm thay cho A/L của từng prefix. RA có thể quảng bá prefix nhưng Router Lifetime bằng0, nên không được mặc định học default router từ nó.

Cơ chế ND/router discovery và SLAAC được mô tả trong [RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html) và [RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html). Hành vi client thực còn phụ thuộc backend/config/version.

### 3.3. DHCPv6 stateful và stateless

| Chế độ | Điều có thể nhận | Address ngoài link thường từ đâu? |
|---|---|---|
| Stateful DHCPv6 | Address và option theo server/policy | DHCPv6 có thể cấp address |
| Stateless DHCPv6 | Thông tin như DNS theo cơ chế hỗ trợ, không cấp address trong chế độ này | Có thể từ SLAAC hoặc cấu hình khác |
| SLAAC với thông tin DNS qua RA | Address tự cấu hình, thông tin RA phù hợp | SLAAC; không nhất thiết có DHCPv6 exchange |

DHCPv6 còn có prefix delegation cho các bài toán router, khác việc cấp một address cho host Ethernet. Lab không cấu hình PD hoặc biến VM thành router.

DHCPv6 hiện được đặc tả trong [RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html). Không áp tên Discover/Offer/Request/Ack của DHCPv4 như một log chuẩn của DHCPv6; các thông điệp và trạng thái có tên/cơ chế riêng.

### 3.4. Default router thông thường không đến từ DHCPv6

Một host có thể nhận address stateful nhưng chưa có default route nếu thiếu RA/router lifetime phù hợp hoặc route được quản trị riêng.

Ví dụ khái niệm:

~~~text
DHCPv6: cấp một address cho host.
RA: chỉ tới next hop router trên link.
Resolver: nhận DNS từ nguồn được cấu hình/chấp nhận.
~~~

Một DHCPv6 server không buộc là router/default gateway. Default router IPv6 có thể được biểu diễn bằng link-local address kèm interface, hoàn toàn hợp lý.

Một address DHCPv6 có thể xuất hiện với /128 theo cách backend cài address; đó không tự là lỗi subnet. On-link prefix và đường đi cần được kiểm tra trong route/RA, không suy bằng cách thay/128 thành/64 tùy ý.

### 3.5. Nhiều IPv6 address có thể là bình thường

SLAAC, DHCPv6, link-local và temporary/stable address có thể cùng tồn tại theo policy. Không xóa tất cả trừ một address chỉ vì muốn output gọn.

Cũng không gắn nhãn mọi address dynamic là DHCPv6. Cần đọc backend state/lease, thông tin RA và log. Dynamic/lifetime là dữ kiện về vòng đời, không luôn là tên nguồn cấp.

Preferred/valid lifetime khác lease/route lifetime theo từng cơ chế. Một address còn trên interface chưa chứng minh default router hoặc DNS nguồn tương ứng vẫn hợp lệ.

## 4. Viết cấu hình Netplan đúng lớp

### 4.1. Xác định renderer và definition trước

Đọc interface thật, nguồn YAML và backend đang quản lý trước khi thay:

~~~bash
ip -br link
ip -br address
systemctl is-active systemd-networkd.service
systemctl is-active NetworkManager.service
sudo netplan get network.renderer
~~~

Chỉ một daemon active chưa đủ xác định owner của từng link. Có thể cần networkctl/nmcli khi backend đã active và đọc match/profile.

Nếu YAML dùng ID uplink cùng match tới enp1s0, chỉnh nhánh uplink chứ không tự tạo thêm definition enp1s0. Hai definition/profile khác nhau nhắm cùng link có thể tạo cạnh tranh.

Không chuyển renderer chỉ để ví dụ giống bài. Tên renderer trong YAML là `networkd` hoặc `NetworkManager` theo schema, không phải `systemd-networkd`.

### 4.2. DHCPv4 tối giản

Ví dụ đọc cấu trúc, thay tên bằng interface/ID đã xác minh nếu triển khai thật:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
~~~

Version 2 là định dạng. Không cần nhập addresses/gateway tĩnh chỉ để DHCPv4 hoạt động nếu hạ tầng cấp đúng và policy cho phép dùng.

Ví dụ cơ bản theo [Netplan: Enable DHCP](https://netplan.readthedocs.io/en/stable/examples/#how-to-enable-dhcp-on-an-interface). Nó không tự xóa các address/route đã được khai báo trong file khác.

### 4.3. Bật khả năng DHCP cho cả hai family, chấp nhận RA

Mẫu chính của bài:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: true
      accept-ra: true
~~~

Đọc đúng:

- Yêu cầu hỗ trợ DHCPv4/DHCPv6 theo backend.
- Cho phép tiếp nhận RA theo cơ chế renderer.
- Kết quả IPv6 còn phụ thuộc RA, server, chế độ client và policy.
- Không có address/router/DNS cụ thể nào được bảo đảm chỉ từ ba Boolean.

Netplan mô tả dhcp6 cho cả stateful/stateless và vai trò RA trong tự cấu hình; xem [Netplan YAML Reference](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Không coi dhcp6 true là lời hứa mọi backend/phiên bản sẽ luôn phát cùng chuỗi DHCPv6 dù không có RA. Networkd có các lựa chọn liên quan việc bắt đầu client không cần RA theo native config/version; đó là một nhánh thiết kế riêng, không phải lý do thêm khóa không được Netplan hỗ trợ.

### 4.4. Dùng NetworkManager theo cấu hình hiện có

Nếu interface thực được NetworkManager quản lý và hệ thống dùng Netplan cho profile đó, mẫu ý tưởng có thể là:

~~~yaml
network:
  version: 2
  renderer: NetworkManager
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: true
      accept-ra: true
~~~

Không chép đè một profile GUI/NM tích hợp đang có UUID/match/options khác bằng mẫu này. Giữ nguồn quản trị và các thuộc tính cần thiết của profile thật.

Các override/backend behavior không hoàn toàn giống networkd. Chọn tài liệu theo bản gói cài, generate/kiểm tra và quan sát runtime thay vì giả định thay mỗi renderer luôn tương đương.

### 4.5. Dhcp6 false không phải lệnh tắt IPv6 toàn bộ

Một cấu hình không bật DHCPv6 rõ ràng vẫn có thể có link-local, SLAAC hoặc address tĩnh theo các cơ chế khác. RA cũng có thể tác động hành vi client theo backend.

Muốn giải thích trạng thái phải đọc toàn cấu hình và runtime; không lấy `dhcp6: false` làm bằng chứng mọi inet6 phải biến mất. Ngược lại, `accept-ra: false` không phải một công thức phổ quát để dùng DHCPv6 mà vẫn giữ đường ra học qua RA.

Bài không tắt IPv6 hoặc sysctl để giải một vấn đề DHCP cụ thể.

## 5. Điều khiển route và DNS nhận từ nguồn động

### 5.1. Bắt đầu từ cấu hình tối giản

Với một uplink lab và hạ tầng cấp đúng, dùng DHCP/RA tối giản trước. Sau khi có baseline hoạt động, mới quyết định có bỏ route/DNS từ nguồn động hoặc thay metric hay không.

Thay nhiều policy cùng lúc làm khó phân biệt lỗi cấp phát với lỗi định tuyến hoặc resolver.

### 5.2. Route metric và use-routes

Ví dụ ý tưởng hai Ethernet DHCPv4, không phải cấu hình lab chính:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp4-overrides:
        route-metric: 100
    enp2s0:
      dhcp4: true
      dhcp4-overrides:
        route-metric: 200
~~~

Metric thấp hơn có thể ưu tiên route phù hợp trong cùng ngữ cảnh. Nó không làm default route thắng mọi route cụ thể hơn hoặc bỏ qua policy routing. Các số 100/200 chỉ minh họa.

Với `use-routes: false` trong DHCP override phù hợp, client bỏ các route từ DHCP theo hỗ trợ của backend. Muốn ra ngoài subnet phải có đường khác được thiết kế.

Một default route tĩnh, từ interface khác, VPN hoặc RA IPv6 có thể còn tồn tại. Không coi DHCP override là công tắc điều khiển mọi nguồn route của máy.

### 5.3. DNS DHCP và DNS RA là hai nguồn cần phân biệt

Một policy có thể yêu cầu bỏ DNS từ DHCP rồi đặt nameserver riêng. Nhưng DNS vẫn có thể được cung cấp từ RA, VPN hoặc link khác theo cơ chế của hệ thống.

Tham chiếu Netplan hiện mô tả phần lớn DHCP override có tác dụng với networkd, trong khi use-routes/route-metric có hỗ trợ cho cả hai backend. Use-dns có điều kiện riêng; không áp cách networkd sang NetworkManager chỉ vì parser nhận YAML.

Không sửa /etc/resolv.conf để bù một nguồn DNS chưa được hiểu. Đọc resolver runtime và DNS theo link trước.

Xem [Netplan DHCP Overrides](https://netplan.readthedocs.io/en/stable/netplan-yaml/#dhcp-overrides), đối chiếu phiên bản cài khi dùng một khóa mới.

### 5.4. Ràng buộc override khi bật cả hai family trên networkd

Khi dhcp4 và dhcp6 cùng true, Netplan với networkd yêu cầu hai mapping override có cùng keys/values theo quy tắc hỗ trợ.

Ví dụ minh họa có chủ đích:

~~~yaml
dhcp4: true
dhcp6: true
accept-ra: true
dhcp4-overrides:
  route-metric: 200
dhcp6-overrides:
  route-metric: 200
~~~

Chỉ thêm override ở một family có thể gây lỗi validation/generation trong cấu hình này. Đọc nguyên lỗi và tài liệu, không đổi renderer chỉ để làm lỗi biến mất.

NetworkManager có quy tắc/hỗ trợ khác. Khả năng đặt giá trị khác không chứng minh mọi key đều được hai backend thực thi giống nhau.

### 5.5. RA overrides phụ thuộc phiên bản

Một số Netplan mới có ra-overrides cho networkd với mốc phiên bản cụ thể. Không giả định mọi Ubuntu LTS cũ đã hỗ trợ.

Bài chỉ dùng accept-ra trong cấu hình chính và quan sát RA/runtime. Muốn đổi DNS/table của RA phải có kế hoạch riêng, xem schema/backend/version và ảnh hưởng tới default/on-link routes.

## 6. Vòng đời lease và danh tính client

### 6.1. Backend đang quản lý thì không mở thêm DHCP client tùy tiện

Networkd và NetworkManager quản lý DHCP theo cơ chế của chúng; không bắt buộc có một process dhclient riêng xuất hiện.

Không nhận lease chưa phải lý do chạy thêm dhclient trên cùng link trong lúc backend hoạt động. Hai client/cơ chế cạnh tranh có thể làm lease, route và log khó giải thích hơn.

Đọc state/log backend để biết đã yêu cầu/nhận gì. Chỉ dùng client khác trong một nhánh thử riêng có ownership rõ.

### 6.2. Address giữ nguyên không chứng minh không có tiến triển

Backend có thể giữ hoặc tái sử dụng lease phù hợp. Sau apply, address không đổi chưa tự là lỗi, cũng chưa chứng minh vừa diễn ra chuỗi cấp mới đầy đủ.

Ghi timestamp, lifetime/lease và log. Không release lease đang dùng để ép server cấp một IP khác hoặc tạo trace đẹp.

Kiểm tra renewal cần cửa sổ phù hợp với lease và hạ tầng thử. Bài không giảm lease toàn mạng hoặc gọi renew/release liên tục.

### 6.3. MAC không phải toàn bộ danh tính DHCP

Server có thể dùng client identifier, DUID/IAID, reservation và policy khác. Clone VM hoặc đổi identity có thể ảnh hưởng cấp phát.

Netplan có một số tùy chọn identifier theo backend. Không thêm dhcp-identifier mac để chữa mọi lỗi DHCPv4, hoặc coi nó là công tắc đồng nhất DHCPv6.

Khi nghi trùng/reservation, phối hợp chủ quản DHCP và đọc identifier thật. Không xóa machine-id, lease file hoặc toàn bộ state backend trên máy thật để đoán nguyên nhân.

## 7. Lab áp thử trên VM riêng có console

### 7.1. Điều kiện của nhánh chỉnh cấu hình

Dùng VM Ubuntu Server riêng, có console hypervisor và snapshot/recovery. Không có workload quan trọng, không dựa vào một phiên SSH duy nhất.

Nhánh chính yêu cầu:

- Ethernet thử đã được nhận diện; tên enp1s0 chỉ là ví dụ.
- Networkd là renderer/owner hiện tại, không chuyển renderer.
- Một file Netplan được quản trị thủ công là nguồn duy nhất cho definition thử.
- File đó dành riêng cho NIC lab, không chứa thiết bị ngoài phạm vi.
- Không có cloud-init/NM integration/automation sinh lại cùng definition trong buổi thử.
- Baseline đã bật DHCPv4 và có kết quả IPv4 thử hợp lệ.
- Mạng thử có DHCPv4, IPv6 RA và DHCPv6 theo một kịch bản đã biết.
- Có quyền đọc log, sửa đúng file và chạy Netplan trong VM.

Nếu nguồn do provisioning/profile khác quản lý mà chưa được phép chuyển ownership, dừng nhánh sửa file. Không tắt công cụ quản trị để giành interface.

Nếu virtual network chỉ có DHCPv4/NAT IPv4, chỉ kiểm chứng được nhánh IPv4. Thêm dhcp6 true không tạo server/RA. Có thể phân tích phần IPv6 bằng dữ liệu học tập và ghi thiếu hạ tầng.

### 7.2. Chọn kịch bản IPv6 trước khi thử

| Kịch bản hạ tầng | Kết quả mong đợi có điều kiện |
|---|---|
| RA có prefix A phù hợp, không yêu cầu DHCPv6 | Có thể có SLAAC; không bắt buộc thấy lease DHCPv6 |
| RA chỉ dẫn lấy thông tin khác, có SLAAC và DHCPv6 stateless | Address từ SLAAC, thông tin khác từ DHCPv6 theo policy |
| RA managed, DHCPv6 stateful và router lifetime phù hợp | Có thể có address DHCPv6 và default router qua RA |
| DHCPv6 có address nhưng thiếu RA/default route khác | Chưa đủ đường IPv6 ngoài link |

Thông tin phải được người quản trị lab cung cấp/xác minh. Không tự phát RA hoặc dựng DHCP server trên LAN thật để tạo một kết quả mẫu.

### 7.3. Baseline và định danh

Trong Bash trên console VM:

~~~bash
date -Is
ip -br link
ip -br address
ip -4 route show
ip -6 route show
systemctl is-active systemd-networkd.service
systemctl is-active NetworkManager.service
sudo netplan get network.renderer
~~~

Kiểm tra nguồn file, merged definition và các file khác có thể tác động. Không chỉ dựa vào tên 00/50/99.

Sau khi đã xác minh, đặt biến theo máy thật:

~~~bash
np_if='enp1s0'
np_cfg='/etc/netplan/60-dhcp-lab.yaml'
~~~

Chỉ giữ nguyên nếu đúng interface và file đã tồn tại, thuộc phạm vi lab. Không tạo file 60 mới để cạnh tranh với một nguồn đang có.

~~~bash
ip link show dev "$np_if"
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$np_cfg"
networkctl status "$np_if" --no-pager
~~~

File phải là file thường đúng nguồn đã xác minh. Nếu là symlink hoặc không đúng đối tượng, dừng để hiểu nguồn thay vì ghi đè. Ghi ID thật nếu khác tên interface.

Nếu systemd-resolved đã active, đọc resolvectl status để chụp DNS baseline; nếu resolver khác thì dùng nguồn phù hợp. Không bật thêm resolver trong lab.

### 7.4. Sao lưu ngoài thư mục Netplan

Chụp snapshot VM trước khi thay. Lưu bản file để đối chiếu/khôi phục:

~~~bash
np_backup_dir=$(sudo mktemp -d /var/tmp/netplan-dhcp-backup.XXXXXX)
backup_mktemp_rc=$?
printf 'backup directory exit=%s; path=%s\n' "$backup_mktemp_rc" "$np_backup_dir"
~~~

Chỉ tiếp tục nếu mã 0 và thư mục mới đúng dưới /var/tmp. Xác minh root ownership/mode 700 rồi sao lưu:

~~~bash
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$np_backup_dir"
sudo cp -a -- "$np_cfg" "$np_backup_dir/original.yaml"
sudo cmp -- "$np_cfg" "$np_backup_dir/original.yaml"
~~~

Kiểm tra từng lệnh thành công. Bản backup nằm ngoài các thư mục Netplan đọc, nên không tạo thêm YAML được merge. Không đặt backup vẫn đuôi .yaml cạnh nguồn trong /etc/netplan.

Ghi đường dẫn và baseline. Nếu có nhiều nguồn ngoài phạm vi hoặc thay đổi đồng thời, không tiếp tục như một ca đơn giản.

### 7.5. Chỉnh đúng definition và giữ renderer

~~~bash
sudoedit "$np_cfg"
~~~

Trong file riêng của NIC lab, cấu hình mục tiêu có dạng:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: true
      accept-ra: true
~~~

Nếu source dùng match/ID khác, giữ cấu trúc chọn thiết bị đó. Không đổi ID/rename card để giống ví dụ.

Không thêm static address/default route/DNS cứng để bù hạ tầng thiếu. Không giữ static config ngoài chủ đích rồi gọi đó là DHCP thuần; baseline nhánh lab đã yêu cầu file đơn giản, không có phần đó.

Dùng spaces, không dùng tab. Giữ owner/mode hạn chế theo policy VM, chẳng hạn root:root 0600 cho file quản trị hệ thống. Không chmod cả thư mục mạng hoặc profile khác.

### 7.6. Đọc kết quả hợp nhất rồi generate

~~~bash
sudo cat -- "$np_cfg"
sudo netplan get network.ethernets.enp1s0
~~~

Thay ID trong lệnh get nếu khác. File lab không có secret; không lấy toàn bộ get của máy có Wi-Fi/tunnel keys vào báo cáo.

Khi merged view đúng mục tiêu:

~~~bash
sudo netplan --debug generate
generate_rc=$?
printf 'generate exit=%s\n' "$generate_rc"
~~~

Đây là thao tác sinh/ghi đầu ra backend. Chỉ tiếp tục nếu thành công và warning đã được hiểu.

Nếu parse/schema/override lỗi, dừng trước apply/try. Sửa đúng nguồn hoặc khôi phục file lab theo backup. Generate thành công chưa kiểm chứng DHCP server, RA, VLAN, gateway, DNS hoặc đường về.

### 7.7. Try và tiêu chí xác nhận

Mở console thứ hai để đọc trạng thái trong lúc console thứ nhất chờ xác nhận.

Console thứ nhất:

~~~bash
sudo netplan try --timeout 180
try_rc=$?
printf 'netplan try exit=%s\n' "$try_rc"
~~~

180 giây là cửa sổ lab, không bảo đảm mọi hạ tầng hội tụ trong 3 phút. Try áp cấu hình và có thể đổi address/route; console VM đã được yêu cầu ngay từ đầu.

Trong khi prompt đang chờ, console thứ hai gán np_if đúng tên nếu chưa có biến, rồi đọc:

~~~bash
date -Is
ip -4 address show dev "$np_if"
ip -6 address show dev "$np_if"
ip -4 route show
ip -6 route show
networkctl status "$np_if" --no-pager
sudo journalctl -u systemd-networkd.service -b \
  --since '-5 minutes' --no-pager
~~~

Chỉ xác nhận ở console thứ nhất khi đạt tiêu chí của kịch bản: IPv4 baseline giữ chức năng, IPv6 có đúng phần address/RA/DHCP mong đợi, nguồn/route đúng và không có tác động ngoài phạm vi.

Nếu hạ tầng IPv6 chưa đáp ứng, không báo dual stack hoàn chỉnh và không nhấn Enter chỉ để kết thúc bài. Không xác nhận hoặc hủy theo prompt, rồi xác minh rollback.

Try có giới hạn/known issues. Sau timeout/cancel phải đọc runtime và cấu hình trên đĩa thật; xem [netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/). Mã trả về không thay toàn bộ kiểm tra trạng thái.

### 7.8. Sau try thành công

Một try đã xác nhận là lần áp có chủ đích. Không cần chạy apply thêm ngay chỉ để có đủ lệnh.

Nếu quy trình riêng chọn apply, đó vẫn là thay runtime cần baseline, console và kế hoạch lùi; không phải lệnh đọc.

Đọc lại merged config/runtime/log để ghi trạng thái cuối. Kiểm chứng boot là một nhánh tiếp theo: phải xác minh cấu hình trên đĩa và recovery trước reboot.

## 8. Xác minh kết quả theo từng lớp

### 8.1. Bảng chấp nhận cho mỗi family

| Lớp | IPv4 | IPv6 |
|---|---|---|
| Ý định | dhcp4 và override đúng | dhcp6, accept-ra và policy đúng kịch bản |
| Backend | Đúng owner, có tiến triển DHCP | Đúng owner, RA/DHCPv6/SLAAC theo chế độ |
| Address | Address/prefix usable theo lease | Link-local và address cần thiết, không còn lỗi DAD |
| Route | Connected/default hoặc route theo thiết kế | On-link/default theo RA hoặc nguồn được quản trị |
| DNS | Nguồn được phép có trong resolver | Nguồn RA/DHCPv6/khác được giải thích |
| Giao tiếp | Đích thử được phép, đúng source/path | Đích thử IPv6 được phép, đúng source/path |
| Persistence | Đúng nguồn bền vững | Đúng nguồn và các dependency IPv6 |

Không phải mọi lab cần Internet. Một lab chỉ có mạng nội bộ nên dùng đích nội bộ đã biết hoạt động và ghi giới hạn đó. Không thất bại một DHCP test chỉ vì một host công cộng tùy ý không trả ping.

### 8.2. Đọc address và trạng thái IPv6

~~~bash
ip -4 address show dev "$np_if"
ip -6 address show dev "$np_if"
~~~

Ghi address/prefix, scope, lifetime và cờ như tentative, deprecated hoặc dadfailed nếu có.

Tentative trong giai đoạn DAD khác usable address cuối cùng. Dadfailed cần điều tra trùng/cơ chế link, không sửa bằng cách tắt DAD để ép thành công.

Chỉ có fe80:: chưa chứng minh DHCPv6 thất bại hay thành công; nó chỉ cho một phần của cấu hình IPv6. Cần biết kịch bản hạ tầng mong đợi gì.

Có nhiều IPv6 address không tự là lỗi. Đối chiếu nguồn với backend log/state, không nhận diện DHCPv6 chỉ bằng hậu tố address.

### 8.3. Đọc route và nguồn được chọn

~~~bash
ip -4 route show
ip -6 route show
ip -4 rule show
ip -6 rule show
~~~

Với các đích thử thật đã được xác minh, có thể dùng route get để biết interface/source/next hop. Lệnh lookup không tự gửi phép kiểm tra kết nối.

Default IPv6 qua một fe80::... kèm dev có thể là kết quả RA đúng. Địa chỉ gateway này không phải một địa chỉ toàn cục để dùng thiếu interface trên mọi link.

Nếu có address DHCPv6 nhưng không có default route, xem RA, router lifetime và route nguồn khác trước khi tự thêm gateway. Đừng đoán router là ::1 theo thói quen IPv4 dùng .1.

Có hai default route không tự là hỏng; cần policy/metric/family/table. Nhưng lab một uplink phải giải thích được mọi default mới xuất hiện.

### 8.4. Đọc DNS đang có hiệu lực

Nếu systemd-resolved đang active:

~~~bash
resolvectl status "$np_if"
~~~

Xem DNS server, search/route domain và default-route DNS policy theo khả năng phiên bản. Nếu dùng resolver khác, đọc cơ chế thật.

Không cộng mọi DNS address từ IPv4, IPv6, VPN và static rồi gọi là “server ưu tiên” khi chưa biết policy resolver. Một lookup thực có thể được định tuyến tới một link cụ thể.

Với một tên lab đã được cung cấp và được phép truy vấn, dùng client resolver phù hợp rồi ghi tên, kết quả/family và source context. Không chạy truy vấn tới một domain ngẫu nhiên để làm bằng chứng DHCP.

Một tên có A nhưng không AAAA là tình huống khác một query không phản hồi. Resolver thành công cũng chưa chứng minh dịch vụ ứng dụng ở address trả về hoạt động.

### 8.5. Quan sát backend thay vì thêm client thứ hai

Với nhánh networkd đã active:

~~~bash
networkctl status "$np_if" --no-pager
sudo journalctl -u systemd-networkd.service -b \
  --since '-10 minutes' --no-pager
~~~

Tìm log gắn với đúng interface/time, sự kiện lease/address/router và các lỗi. Không yêu cầu mọi phiên bản in cùng tên trường hoặc cùng một câu thông báo.

Với NetworkManager đã là chủ quản, dùng nhánh tương ứng:

~~~bash
nmcli device show "$np_if"
nmcli -f NAME,UUID,TYPE,DEVICE connection show --active
sudo journalctl -u NetworkManager.service -b \
  --since '-10 minutes' --no-pager
~~~

Không đổi backend trong bước xác minh. Nếu một command không có vì gói không cài, ghi giới hạn và dùng nguồn đúng, không tự cài daemon mạng mới.

### 8.6. Kiểm tra giao tiếp có mục tiêu

Có thể thử một đích IPv4/IPv6 được lab cung cấp, với count/timeout hữu hạn bằng công cụ phù hợp. Mục tiêu không phải quét subnet.

Khi đọc kết quả:

- Ping không trả lời có thể do policy, không tự là không có lease.
- TCP connect được chưa chứng minh TLS hoặc nghiệp vụ.
- IPv4 thành công không đại diện IPv6.
- IP số dùng được nhưng tên lỗi gợi ý xem resolution/đích được chọn.
- Một IP được route qua interface khác chưa kiểm chứng NIC lab.

Ghi rõ test nào đã làm, source/family/endpoint và điều chưa thử. Không ghi Internet PASS chỉ vì default route tồn tại.

### 8.7. Phân biệt đủ cấu hình với bền vững sau boot

Sau khi try đã xác nhận, đọc file/merged view cuối và giữ backup. Nếu phạm vi có kiểm tra boot, thực hiện trong VM có console và snapshot sau khi cấu hình trên đĩa đã đúng.

Sau boot, đọc lại address, route, backend và resolver. Address có thể khác vì DHCP nhưng vẫn phù hợp; không yêu cầu từng byte giống trước nếu policy không giữ cố định.

Reboot thành công không chứng minh renewal qua mọi chu kỳ hoặc mọi lần reprovision. Ghi giới hạn thời gian kiểm chứng.

## 9. Khi thử không đạt: hoàn nguyên và đọc lại

### 9.1. Timeout của try cần được kiểm tra

Sau try timeout/cancel, kiểm tra:

~~~text
Phiên try đã kết thúc chưa?
File nguồn hiện chứa gì?
Merged config là gì?
Kernel address/route hiện là gì?
Backend đang quản lý đúng link không?
Đường lab baseline đã phục hồi chưa?
~~~

Không giả định file trên đĩa và runtime cùng tự về baseline. Không reboot trước khi biết cấu hình lưu sẽ được áp ở lần boot sau.

Nếu console thấy trạng thái chưa rõ, dừng thay đổi tiếp theo. Không chạy nhiều apply/try chồng nhau.

### 9.2. Khôi phục đúng file lab khi có đủ điều kiện

Chỉ dùng nhánh này khi:

- Đúng VM riêng và còn console/recovery.
- Đã xác minh backup là bản baseline của đúng file.
- Không có thay đổi đồng thời hoặc nguồn automation ghi lại.
- Phạm vi vẫn là một file/NIC lab được giao.

Đối chiếu nội dung/đường dẫn trước; khi cần khôi phục:

~~~bash
sudo cp -a -- "$np_backup_dir/original.yaml" "$np_cfg"
sudo cmp -- "$np_cfg" "$np_backup_dir/original.yaml"
sudo netplan --debug generate
~~~

Chạy từng lệnh, kiểm tra thành công. Không copy toàn bộ một thư mục backup cũ vào/etc/netplan khi cấu hình ngoài phạm vi đã đổi.

Sau restore file, cần áp baseline có kiểm soát theo trạng thái thật, chẳng hạn một lần try mới tại console, rồi xác minh và xác nhận khi đúng. Khôi phục disk file không tự tức thì đổi runtime.

Nếu cần recovery bằng snapshot, thực hiện theo hypervisor/VM lab. Bài không đưa lệnh phá hủy hoặc reset mạng chung cho mọi máy.

### 9.3. Khi chỉ IPv6 chưa đạt

Không nhận được IPv6 stateful trong một mạng chỉ SLAAC chưa phải lỗi client. So kỳ vọng với hạ tầng trước.

Nếu mạng yêu cầu stateful nhưng không có RA/server phù hợp, ghi blocker. Không chép một address/gateway tài liệu thành static rồi báo DHCPv6 đã thành công.

Có thể giữ baseline hoặc hoàn nguyên tùy mục tiêu lab. Nếu chỉ kiểm chứng được IPv4, báo phần đó và ghi IPv6 chưa đủ dữ liệu/hạ tầng.

## 10. Chẩn đoán các tình huống thường gặp

### 10.1. Không có carrier hoặc device không đúng

Không có link/virtual NIC bị disconnect, sai virtual switch/VLAN hoặc match không chọn đúng thiết bị đều có thể làm DHCP không tiến triển.

Đọc ip link, hypervisor attachment theo quyền và backend state. Ignore-carrier hoặc optional không tạo ra cable, DHCP server hay RA.

Không đổi tên interface ngẫu nhiên trong YAML nếu chưa biết ID/match và tên runtime.

### 10.2. DHCPv4 bật nhưng không có lease

Các nhánh cần xem:

| Nhánh | Dữ kiện |
|---|---|
| Cấu hình | Merged dhcp4 có đúng, backend có quản lý link không? |
| Link/hạ tầng | Carrier, VLAN, switch/virtual network, DHCP/relay đã có chưa? |
| Policy | DHCP scope/pool/reservation, ACL và quyền client |
| Danh tính | Client identifier/MAC có đúng theo policy server không? |
| Runtime cũ | Có static address hoặc client khác đang che tình trạng không? |
| Quan sát | Log đúng thời điểm, không chỉ ảnh sau sự kiện |

169.254 nếu có không tự là lease DHCPv4 thành công. Việc fallback link-local có xuất hiện hay không phụ thuộc cấu hình/backend; không yêu cầu mọi máy mất DHCP đều phải có 169.254.

### 10.3. IPv4 được, IPv6 chỉ có link-local

Kiểm tra RA đã có chưa, client có chấp nhận theo cấu hình không, cờ/prefix/lifetime có phù hợp kịch bản và DHCPv6 server có tồn tại không.

Bật dhcp6 không tạo RA hoặc default router. Có thể virtual network chỉ hỗ trợ IPv4; đây là giới hạn hạ tầng cần ghi.

Không tắt firewall toàn máy hoặc chặn/bỏ mọi ICMPv6. ND/RA và thông điệp IPv6 quan trọng không thể được xử lý như chỉ một phép ping tùy chọn.

### 10.4. DHCPv6 có address nhưng không có đường ngoài link

Xem default/on-link routes và RA Router Lifetime. DHCPv6 server không tự là default gateway.

Nếu RA lifetime0 hoặc không có router phù hợp, cần sửa hạ tầng/thiết kế hoặc route quản trị theo kế hoạch. Không đoán gateway từ phần prefix của address thuê.

Một address/128 không phải lý do tự sửa thành/64. Xác định route được cấp/quản trị thực.

### 10.5. Có IPv6 address nhưng chưa chắc là DHCPv6

SLAAC có thể tạo address với lifetime, và có thể coexist cùng DHCPv6. Dynamic flag không tự là bằng chứng nguồn.

Đọc backend log/state, RA context và lease theo công cụ của phiên bản. Không xóa SLAAC để ép “chỉ một address” khi bài toán không yêu cầu.

### 10.6. Có route nhưng DNS không như mong đợi

Kiểm tra DNS từ DHCPv4, DHCPv6, RA, static, VPN và các override đã được backend hỗ trợ. Policy bỏ DHCP DNS không tự loại DNS RA.

Nameservers trong YAML là ý định, resolver runtime và query thật mới cho biết sử dụng. Không sửa resolv.conf trước khi biết owner.

Nếu tài liệu backend có khác biệt về nhận DNS RA, dùng tài liệu/gói resolver của bản cài; không cài thêm daemon DNS chỉ vì một hướng dẫn cũ yêu cầu.

### 10.7. Lỗi override khi dual stack

Với networkd, kiểm tra mapping dhcp4-overrides và dhcp6-overrides có cùng keys/values theo yêu cầu. Một override không có tác dụng nếu family tương ứng không bật theo điều kiện của khóa.

Không bỏ qua lỗi generation rồi apply. Không thay renderer để né schema mà không đánh giá quyền quản lý/kết nối.

### 10.8. Boot chờ lâu hoặc optional bị dùng sai

Một lab không có DHCPv6/RA có thể khiến trạng thái chờ theo policy không đạt. Cần xác định đúng nguồn thiếu và yêu cầu online của hệ thống.

Optional hoặc optional-addresses theo hỗ trợ chỉ thay yêu cầu chờ/đánh giá, không làm server phản hồi và không biến IPv6 chưa cấu hình thành thành công.

Không tắt wait-online toàn máy để che một thiết kế dual stack chưa đủ hạ tầng. Nếu IPv6 thật sự không bắt buộc, khai báo chính sách có chủ đích và ghi rõ điều gì không được chờ.

### 10.9. Bắt gói chỉ khi cần, không ép renew để có traffic

Trên VM và mạng lab được phép, một capture nhỏ có thể giúp thấy DHCP/RA:

~~~bash
sudo timeout --signal=INT --kill-after=2s 20s \
  tcpdump -i "$np_if" -p -nn -c 60 \
  '(udp port 67 or udp port 68 or udp port 546 or udp port 547 or icmp6)'
~~~

Đây là quan sát có giới hạn, không tự tạo trao đổi mới. Không thấy packet trong 20 giây có thể do lease còn hiệu lực/timing, không tự chứng minh client không cấu hình.

Filter có thể lấy metadata nhạy cảm của link; chỉ dùng nơi được phép, không thêm -A/-X để in mọi payload. Bài không yêu cầu capture khi log/state đã đủ.

Nếu backend dùng DHCPv6 theo RA/policy cụ thể, chuỗi gói có thể khác kịch bản cấp mới stateful. So với chế độ thật, không yêu cầu mọi trace đều có cùng bộ thông điệp.

## 11. Báo cáo kết quả theo mức chứng cứ

Một mẫu:

~~~text
Môi trường:
  VM/console, interface, renderer/owner và nguồn Netplan.

Kịch bản hạ tầng:
  DHCPv4 có gì?
  IPv6 dùng SLAAC, DHCPv6 stateful/stateless, RA/router/DNS thế nào?

Thay đổi:
  File/ID chính xác, baseline, backup/snapshot.
  Các khóa đã sửa; không chuyển renderer ngoài kế hoạch.

Validation và áp:
  Merged view, generate result/warning.
  Try result, điều kiện xác nhận hoặc lý do rollback.

Runtime:
  IPv4 address/prefix/lease và route.
  IPv6 address/state/source, RA/on-link/default route.
  Resolver/DNS và nguồn thông tin.

Kiểm chứng:
  Đích/family/source, kết quả kết nối/query theo mục tiêu.
  Boot/renewal đã thử hay chưa.
  Blocker và phần chưa đủ hạ tầng/dữ liệu.
~~~

Một kết quả hợp lệ có thể là “IPv4 đạt; IPv6 chỉ có link-local vì mạng lab chưa có RA/DHCPv6”. Báo đúng giới hạn hữu ích hơn thêm static config để làm output giống mẫu.

## 12. Bài tập tự thực hành và phân tích

Làm phần đề trước khi đọc đáp án ở phần 13. Các ca độc lập, không yêu cầu dựng DHCP/RA server hoặc thay mạng dùng chung.

### Bài 1 — Đọc cấu hình dual stack

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    ens3:
      dhcp4: true
      dhcp6: true
      accept-ra: true
~~~

1. Renderer nào thực hiện cấu hình?
2. Ba Boolean có bảo đảm hai family có Internet không?
3. Có thể kết luận một IP, gateway hoặc DNS cụ thể từ YAML không?
4. Vì sao phải biết ens3 là ID/tên phù hợp với device thật?

### Bài 2 — Phân biệt nguồn IPv6

Gán các chức năng vào nguồn/cơ chế phù hợp:

- Tạo address theo prefix autonomous.
- Cấp address stateful cho host.
- Cung cấp default router thông thường.
- Cung cấp thông tin khác qua DHCPv6 stateless.
- Giao tiếp trong link bằng link-local.

Một nguồn có bắt buộc cung cấp đồng thời tất cả các chức năng trên không?

### Bài 3 — M, O, A và Router Lifetime

Dữ liệu học tập của một RA:

~~~text
Có prefix /64 dùng cho SLAAC theo A.
Có chỉ dẫn lấy thông tin khác qua DHCPv6.
Router Lifetime hợp lệ cho default router.
DHCPv6 server của lab chỉ cung cấp thông tin, không cấp address.
~~~

Address ngoài link có thể đến từ đâu? DHCPv6 có bắt buộc phải cấp một address mới không? M/O có phải hai bit thay cho A của từng prefix không?

### Bài 4 — Stateful nhưng thiếu default route

Client có address DHCPv6, backend xác nhận nguồn cấp. Không có default route IPv6; RA của lab có Router Lifetime 0 và không có route mặc định quản trị riêng.

Có mâu thuẫn không? Nên xem lớp nào trước? Có được lấy DHCPv6 server address làm gateway theo phỏng đoán không?

### Bài 5 — Chỉ có fe80::

Sau thử, IPv4 DHCP đạt; IPv6 chỉ có link-local. Virtual network mới được xác nhận chỉ cung cấp DHCPv4/NAT IPv4.

Có thể báo Netplan dhcp6 hỏng không? Bổ sung dữ kiện/hạ tầng gì để kiểm chứng IPv6 đúng kịch bản? Có nên tự phát RA trên LAN đang dùng không?

### Bài 6 — Dynamic chưa nói nguồn

Ip hiện hai IPv6 address scope phù hợp và lifetime động. Bạn chưa có backend log/lease/RA context.

Có đủ kết luận cả hai là DHCPv6 không? Nêu các nguồn có thể coexist và cách thu hẹp, không xóa address để làm output đơn giản.

### Bài 7 — Dhcp6 false và accept-ra false

1. Dhcp6 false có bắt buộc làm mọi inet6 biến mất không?
2. Accept-ra false có phải cách phổ quát để DHCPv6 vẫn cấp address và tự có default route không?
3. Vì sao không nên tắt link-local để chỉ giữ DHCPv6?

### Bài 8 — Override dual stack networkd

Mẫu dưới dùng networkd và bật cả hai family:

~~~yaml
dhcp4: true
dhcp6: true
dhcp4-overrides:
  route-metric: 100
dhcp6-overrides:
  route-metric: 200
~~~

Theo quy tắc Netplan đã học, vấn đề gì có thể xảy ra? Nếu thiết kế chỉ cần cùng policy cho hai family, có thể chỉnh cấu trúc thế nào? Có nên bỏ lỗi generation rồi apply không?

### Bài 9 — Route và DNS đến từ nhiều nguồn

Bạn bỏ route/DNS từ DHCP theo override được hỗ trợ. Runtime vẫn có một default route IPv6 từ RA và DNS từVPN.

Có đủ kết luận override không hoạt động không? Phải phân biệt source/family/table/resolver policy thế nào?

### Bài 10 — Client identifier và clone VM

Hai VM clone có hành vi cấp phát bất thường. Một người đề nghị xóa machine-id/lease state ngay hoặc thêm dhcp-identifier mac cho mọi family.

Vì sao chưa phù hợp? Cần phối hợp chủ quản DHCP và xác minh những dữ kiện nào? Một tùy chọn identifier của networkd có tự áp cho mọi backend/DHCPv6 không?

### Bài 11 — Generate thành công

File mới parse/generate thành công. Bạn chưa áp, chưa đọc runtime hoặc hạ tầng.

Có được báo dual stack đã hoạt động không? Nêu những câu hỏi generate chưa trả lời và vì sao nó vẫn là một bước ghi đầu ra, không phải phép đọc hoàn toàn không tác động.

### Bài 12 — Try timeout và cấu hình trên đĩa

Try timeout trong VM có console. Bạn định reboot ngay vì tin mọi thứ đã rollback.

Cần kiểm tra gì trước? Nếu phải khôi phục backup, vì sao phải đúng file/đúng phiên và không có thay đổi đồng thời? Restore file có tự đổi runtime ngay không?

### Bài 13 — DHCP client thứ hai

Networkd đang quản lý Ethernet nhưng chưa có lease như mong đợi. Bạn định chạy thêm dhclient song song để nhanh có IP.

Nêu rủi ro và cách điều tra phù hợp hơn. Không có process dhclient riêng có đủ chứng minh networkd không chạy DHCP không?

### Bài 14 — Optional và chờ online

Một mạng lab không có DHCPv6/RA. Người học đặt optional true để boot không chờ rồi báo đã cấu hình IPv6 thành công.

Chỉ số/chính sách nào đã thay đổi, điều gì chưa được giải quyết? Nếu IPv6 không bắt buộc, cần mô tả kết quả thế nào?

### Bài 15 — Không có gói trong capture 20 giây

Capture đúng interface với filter DHCP/ICMPv6 không thấy trao đổi mới. Backend hiện có lease còn hiệu lực.

Có thể kết luận client không làm DHCP không? Cần xem timing/vòng đời/state/log thế nào? Có nên release lease đang dùng chỉ để có một chuỗi gói đẹp không?

### Bài 16 — Viết báo cáo kết quả không đầy đủ

Dữ liệu học tập:

~~~text
VM riêng, networkd quản lý enp1s0.
Merged YAML bật dhcp4, dhcp6, accept-ra.
Generate thành công; try đã được xác nhận sau khi đọc trạng thái.
IPv4 có lease, route và truy cập đích nội bộ lab được phép.
IPv6 có address SLAAC và default router qua RA.
Chưa có chứng cứ cấp address DHCPv6 stateful.
Chưa kiểm tra Internet, boot hoặc renewal dài hạn.
~~~

Viết báo cáo 5–7 câu. Nêu điều đã quan sát và vì sao chưa được báo “đã chứng minh cấp address DHCPv6 stateful”.

## 13. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Renderer networkd chọn systemd-networkd. YAML yêu cầu các cơ chế, chưa bảo đảm server/router/policy hoặc kết nối thực.

Không có IP/gateway/DNS cụ thể được xác nhận từ ba Boolean. Cần device match đúng, backend quản lý, hạ tầng, address/route/resolver và phép thử theo mục tiêu. Ens3 chỉ là định danh trong ví dụ; không tạo card thật ở mọi máy.

### Đáp án 2

SLAAC tạo address theo prefix/cơ chế autonomous. DHCPv6 stateful có thể cấp address; stateless có thể cấp thông tin khác. RA/router discovery thông thường cung cấp default router; link-local phục vụ phạm vi link theo cơ chế IPv6.

Không có yêu cầu một nguồn phải làm tất cả. DHCPv6 server không bắt buộc là router, DNS không bắt buộc đến từ cùng nguồn cấp address, và link-local không phải bằng chứng nhận lease stateful.

### Đáp án 3

Address có thể đến từ SLAAC nếu prefix/client đáp ứng điều kiện. DHCPv6 stateless không bắt buộc cấp address trong kịch bản này; nó có thể cung cấp DNS hoặc thông tin được hỗ trợ.

M/O là chỉ dẫn ở RA, khác A/L trong từng Prefix Information Option. Default router dựa vào thông tin router/lifetime thích hợp, không được suy từ một address DHCPv6.

### Đáp án 4

Không mâu thuẫn. Address và default route có nguồn/vòng đời khác nhau. RA lifetime0 không tạo default router theo cơ chế đó; nếu không có đường mặc định khác, host chưa đủ đường ra ngoài link.

Kiểm tra RA/route và thiết kế hạ tầng. Không tự đặt server DHCPv6 làm gateway; cần router thật và route được quản trị phù hợp.

### Đáp án 5

Chưa đủ kết luận Netplan hỏng. Hạ tầng được xác nhận mới có IPv4, trong khi link-local chỉ cung cấp một phần IPv6.

Cần biết RA/prefix/router lifetime, DHCPv6 stateful/stateless nếu mục tiêu yêu cầu, policy và backend. Chuẩn bị mạng thử riêng có các dịch vụ đó hoặc ghi IPv6 chưa đủ hạ tầng. Không phát RA/server trên LAN dùng chung để ép kết quả.

### Đáp án 6

Chưa đủ. Address có thể đến từ SLAAC, DHCPv6, cấu hình khác hoặc các cơ chế stable/temporary theo policy.

Dùng backend state/log/lease, RA context và timestamp để phân biệt. Nhiều address có thể là đúng thiết kế. Dynamic/lifetime không tự là nhãn nguồn DHCPv6.

### Đáp án 7

Dhcp6 false không tắt mọi IPv6: link-local, SLAAC và static có thể còn theo cấu hình. Một số hành vi DHCPv6 còn cần được hiểu theo RA/backend.

Accept-ra false không bảo đảm mọi đường cấp address/route hoạt động như mong muốn. Trong mô hình thông thường, bỏ RA có thể làm mất thông tin default router và ảnh hưởng cách khởi động DHCPv6.

Link-local có vai trò trong hoạt động IPv6/ND/RA trên link; tắt nó không phải cách giữ riêng DHCPv6. Cần cấu hình theo mục tiêu, không gộp các cơ chế thành một công tắc.

### Đáp án 8

Hai mapping khác giá trị có thể bị Netplan/networkd từ chối theo ràng buộc khi bật cả hai family. Nếu cần cùng policy, dùng cùng keys/values, chẳng hạn metric 100 ở cả hai mapping hoặc cùng 200 theo thiết kế.

Không bỏ qua lỗi generation. Cũng không đổi renderer chỉ để né lỗi mà chưa đánh giá semantics/ownership. Metric DHCP không tự điều khiển mọi route học từ RA.

### Đáp án 9

Chưa đủ. Override DHCP nhắm nguồn DHCP theo điều kiện hỗ trợ, không bắt buộc loại route RA, VPN, static hoặc interface khác.

Đọc family, table, rule/metric và nguồn route. Với DNS, đọc resolver policy theo link/domain, DHCP/RA/static/VPN và backend hỗ trợ. Không đếm mọi DNS address như cùng một danh sách ưu tiên đơn giản.

### Đáp án 10

Xóa state/identity ngay có thể phá thông tin cần điều tra và tác động các dịch vụ khác. MAC không phải toàn bộ client identity; DUID/IAID/client identifier/reservation/policy có thể liên quan.

Đối chiếu identity thực, clone/provisioning, server logs và reservation với người quản trị DHCP. Tùy chọn identifier của một backend/family không tự áp phổ quát cho mọi giao thức. Không sửa hàng loạt trước khi thu hẹp nguyên nhân.

### Đáp án 11

Chưa. Generate không chứng minh DHCP/RA server phản hồi, link/VLAN đúng, gateway/DNS có thể dùng hoặc ứng dụng hoạt động. Runtime còn chưa được áp/đọc theo dữ kiện.

Generate phân tích và sinh cấu hình backend, có ghi đầu ra. Thành công là một điều kiện trong quy trình, không phải health check end-to-end.

### Đáp án 12

Kiểm tra phiên try đã kết thúc, file nguồn/merged view và kernel/backend/resolver hiện tại. Xác minh cấu hình trên đĩa trước reboot; rollback có giới hạn và không được thay bằng một giả định.

Nếu restore, backup phải đúng file/baseline, không có thay đổi đồng thời và nguồn quản trị phải rõ. Restore disk file không tự đổi runtime; cần áp baseline có kiểm soát và xác minh từ console. Không copy đè toàn bộ config cũ của nhiều interface.

### Đáp án 13

Client song song có thể cạnh tranh lease, address, route và làm log khó hiểu. Networkd/NM có cơ chế DHCP, không bắt buộc process dhclient riêng.

Đọc merged config, owner/match, backend state/log, carrier/VLAN, hạ tầng/pool/relay và client identity. Chỉ dùng một client khác trong nhánh thử tách biệt có ownership rõ.

### Đáp án 14

Optional thay yêu cầu chờ/đánh giá online theo hỗ trợ; nó không tạo server, RA, address hoặc default route.

Nếu IPv6 không bắt buộc, có thể thiết kế không chờ nó nhưng báo rõ chưa được cấu hình/kiểm chứng theo mục tiêu IPv6. Không đổi nhãn boot thành bằng chứng cấp phát thành công.

### Đáp án 15

Không. Lease còn hiệu lực và cửa sổ ngắn có thể không có trao đổi mới. Cần xem log, timer/lifetime, thời điểm activation/renewal và kịch bản DHCPv6/RA.

Không release lease chỉ để tạo packet. Capture là góc nhìn theo thời gian/filter; thiếu packet trong 20 giây không tự phủ nhận trạng thái đã được thiết lập từ trước.

### Đáp án 16

Một cách viết:

~~~text
Dữ liệu VM cho thấy networkd quản lý enp1s0 với Netplan bật DHCPv4/DHCPv6 và RA.
Generate thành công, try đã được xác nhận sau bước đọc trạng thái.
IPv4 có lease/route và đạt phép thử tới đích nội bộ lab được phép.
IPv6 quan sát được address SLAAC và default router từ RA.
Chưa có bằng chứng address được cấp qua DHCPv6 stateful, nên không báo nhánh đó PASS.
Chưa kiểm chứng Internet, boot hoặc renewal dài hạn.
Cần đối chiếu kịch bản RA/DHCPv6 và backend state/log nếu mục tiêu là stateful.
~~~

Nếu chỉ phân tích đề, ghi rõ là dữ liệu học tập. Không trình bày như chính bạn đã chạy lệnh trên VM.

## 14. Danh sách điều kiện trước khi báo hoàn tất

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Chọn đúng NIC chưa? | Tên runtime, ID/match và owner backend |
| Chỉnh đúng nguồn chưa? | File/profile/provisioning và merged view |
| Cấu hình được hỗ trợ chưa? | Version/schema và generate result |
| Áp có kiểm soát chưa? | Console, backup/snapshot, try/apply theo kế hoạch |
| IPv4 đạt phần nào? | Lease/address/prefix, route, DNS, phép thử phù hợp |
| IPv6 đạt cơ chế nào? | Link-local, SLAAC/stateful/stateless được phân biệt |
| Default route IPv6 từ đâu? | RA/router lifetime hoặc route quản trị riêng |
| DNS từ đâu? | DHCPv4/DHCPv6/RA/static/VPN và resolver policy |
| Nếu rollback, đã về đâu? | Disk config và runtime được đọc lại |
| Độ bền đã thử chưa? | Boot/renewal/provisioning hoặc ghi chưa kiểm chứng |

Cấu hình DHCP Ethernet tốt không chỉ là hai dòng true. Nó cần đúng chủ quản, hạ tầng cấp phát/router phù hợp và kết quả runtime được xác minh riêng cho IPv4, IPv6, route và DNS.
