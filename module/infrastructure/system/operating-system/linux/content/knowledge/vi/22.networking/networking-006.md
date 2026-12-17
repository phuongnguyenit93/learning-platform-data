# Phân biệt địa chỉ tĩnh, DHCP, SLAAC và default gateway

Một máy Ubuntu có địa chỉ IP chưa chắc đã có đường ra mạng khác. Một địa chỉ giữ nguyên qua nhiều lần khởi động cũng chưa chắc được cấu hình tĩnh trên máy. Trong IPv6, máy có thể tự tạo địa chỉ nhờ SLAAC, nhận DNS bằng một cơ chế khác và học default router qua Router Advertisement.

Để đọc đúng cấu hình, cần tách ba câu hỏi: **địa chỉ đến từ đâu, đường đi được chọn thế nào và thông tin DNS đến từ đâu**. DHCP, SLAAC và default gateway không phải bốn lựa chọn thay thế lẫn nhau trên cùng một trục.

Bài học thuộc chương **Mạng Linux**, dùng Ubuntu làm môi trường quan sát và quản trị. Trọng tâm là hiểu cơ chế, nhận diện bằng chứng runtime và đọc các ví dụ Netplan trước khi thực hiện một thay đổi mạng có kế hoạch.

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Phân biệt địa chỉ cấu hình tĩnh trên host với địa chỉ được cấp qua DHCP.
- Giải thích vì sao DHCP reservation vẫn là DHCP ở phía client.
- Phân biệt DHCPv4, DHCPv6 và SLAAC.
- Giải thích vai trò Router Advertisement trong cấu hình IPv6 và default router.
- Tách địa chỉ/prefix, route, gateway và DNS khi chẩn đoán.
- Đọc địa chỉ, route và thông tin của trình quản lý mạng trên Ubuntu.
- Chọn cách cấu hình phù hợp mà không tự lấy một địa chỉ “trông có vẻ trống”.

Phần thực hành chính **chỉ đọc trạng thái và phân tích dữ liệu**. Các đoạn YAML là ví dụ để hiểu ý nghĩa, không phải yêu cầu chép đè cấu hình của máy hiện tại.

Tên interface `enp1s0`, địa chỉ IPv4 thuộc các dải `192.0.2.0/24`, `198.51.100.0/24` và prefix IPv6 `2001:db8::/32` đều dùng để minh họa. Khi quan sát thật, dùng interface và endpoint đã được cấp trong lab; không chờ các địa chỉ tài liệu hoạt động trên Internet.

## 1. Tách địa chỉ, prefix, route và DNS

Một bộ cấu hình mạng thường có nhiều phần:

| Thành phần | Câu hỏi nó giải quyết |
|---|---|
| Địa chỉ IP | Interface có địa chỉ nào để gửi/nhận theo family đó? |
| Prefix/độ dài mạng | Phạm vi địa chỉ liên quan tới link/route được mô tả thế nào? |
| Route | Với một đích cụ thể, nên gửi theo đường nào? |
| Next hop/default gateway | Router kế tiếp nào được dùng khi route tương ứng được chọn? |
| DNS/resolver | Tên được chuyển thành địa chỉ bằng cơ chế nào? |
| Chính sách bổ sung | Chọn source, bảng route, VPN hoặc quy tắc khác thế nào? |

Ví dụ IPv4 đơn giản:

```text
Địa chỉ host: 192.0.2.10/24
Gateway:      192.0.2.1
DNS:          192.0.2.53
```

Ba địa chỉ này có vai trò khác nhau. Có môi trường router và DNS cùng chạy ở một thiết bị, nhưng điều đó không làm hai vai trò trở thành một.

Tương tự, một DHCP server có thể nằm trên router nhỏ trong lab hoặc trên máy chủ khác qua relay. Không đồng nhất “DHCP server”, “gateway” và “DNS server” vì chúng tình cờ cùng một IP trong một mạng gia đình.

### Cùng link và ngoài link

Trong sơ đồ IPv4 /24 thông thường:

```text
Host A: 192.0.2.10/24
Host B: 192.0.2.20/24
Router: 192.0.2.1/24
```

A thường gửi trực tiếp tới B theo route cùng link. Với một đích ở mạng khác, A cần route phù hợp, có thể qua router.

Default route là phương án khớp rộng khi không có route cụ thể thích hợp trong quyết định định tuyến. Nó không phải bắt buộc cho mọi loại liên lạc, cũng không nhất thiết được sử dụng cho mọi packet.

Một máy chỉ trao đổi với thiết bị trong mạng thực hành cùng link có thể không cần default gateway. Một máy có route cụ thể tới các mạng cần dùng cũng có thể hoạt động theo thiết kế mà không có default route.

## 2. Địa chỉ tĩnh trên host là gì?

Trong bài, “địa chỉ tĩnh” nghĩa là địa chỉ/prefix được người quản trị hoặc hệ thống cấu hình khai báo trực tiếp cho host, thay vì client nhận một địa chỉ qua quá trình cấp phát DHCP.

Nó có thể được quản lý bằng Netplan, một profile NetworkManager, công cụ tự động hóa hoặc nền tảng cloud. “Tĩnh” không có nghĩa bắt buộc một người gõ tay từng máy.

### Những dữ kiện phải được cấp trước

Trước khi dùng địa chỉ tĩnh, cần biết:

- Interface/link/VLAN nào cần cấu hình.
- Địa chỉ và prefix được phân bổ cho host.
- Gateway hoặc các route cần có.
- DNS/search domain nếu ứng dụng cần phân giải tên.
- Phạm vi DHCP và các địa chỉ đã dành cho mục đích khác.
- Công cụ nào sở hữu cấu hình bền vững.

Không chọn một IP chỉ vì ping không có phản hồi. Thiết bị khác có thể đang tắt, chặn Echo hoặc chưa kết nối. Việc cấp phát địa chỉ cần hồ sơ/quy trình của mạng.

Địa chỉ tĩnh nằm trong pool mà DHCP có thể cấp cho client khác có thể tạo xung đột nếu không được loại trừ hoặc quản lý phù hợp. Cả hai phía cần cùng một kế hoạch địa chỉ.

### Tĩnh chưa có nghĩa đúng mạng

Ví dụ một máy được gán `192.0.2.10/24` nhưng thực tế kết nối vào một VLAN khác. Địa chỉ có thể vẫn xuất hiện trong `ip addr`, trong khi kết nối không đúng thiết kế.

Tương tự, prefix sai có thể làm máy coi một đích xa là cùng link hoặc gửi một đích gần qua router. Đừng chỉ so chuỗi IP mà bỏ độ dài prefix.

### Tĩnh ở runtime và cấu hình bền vững

Một địa chỉ được thêm trực tiếp bằng công cụ runtime có thể biến mất sau reboot hoặc sau khi trình quản lý mạng áp lại cấu hình. Việc nó có vẻ “được đặt thủ công” không chứng minh đã được lưu lâu dài.

Ngược lại, một file Netplan có địa chỉ tĩnh chưa chứng minh kernel hiện đã áp dụng đúng giá trị ấy. Cần đọc cả cấu hình và trạng thái thực tế.

Bài không dùng lệnh thêm/xóa địa chỉ để quan sát, vì điều đó có thể ảnh hưởng phiên SSH và mọi dịch vụ trên interface.

## 3. DHCPv4: client nhận cấu hình từ hệ thống cấp phát

DHCPv4 là cơ chế client/server cung cấp địa chỉ và các tham số cấu hình cho host. Nó có thể cấp địa chỉ theo lease, với khả năng gia hạn và tái sử dụng theo chính sách. [DHCPv4 trong RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html).

Một mô hình cấp phát ban đầu thường được minh họa bằng:

```text
Client                         DHCP server
   | --- Discover ------------> |
   | <--- Offer ---------------- |
   | --- Request -------------> |
   | <--- Acknowledgment ------- |
```

Đây là mô hình để hiểu lần cấp phát thông thường, không phải cam kết mọi lần khởi động đều có đúng bốn bước giống nhau. Client có thể còn thông tin cũ, thực hiện gia hạn hoặc theo một nhánh trạng thái khác.

### DHCP có thể cung cấp gì?

Các option DHCPv4 có thể mang subnet mask, router, DNS và nhiều tham số khác. Việc cấp được địa chỉ không bảo đảm server đã cung cấp mọi option mà ứng dụng cần, hoặc client đã chấp nhận/cài mọi thông tin nhận được. [Các option DHCP trong RFC 2132](https://www.rfc-editor.org/rfc/rfc2132.html).

Do đó hãy kiểm tra riêng:

| Dữ kiện | Cần xác minh |
|---|---|
| Địa chỉ/prefix | Có được gán và còn hợp lệ không? |
| Router/route | Có thông tin cấp và route runtime tương ứng không? |
| DNS | Có server/domain phù hợp trong resolver không? |
| Lease | Thời hạn và trạng thái gia hạn thế nào? |
| Source chính sách | Có override nào bỏ route/DNS nhận được không? |

Một client có thể được thiết kế lấy địa chỉ bằng DHCP nhưng bỏ route mặc định từ DHCP trên interface phụ. Khi đó “có lease nhưng không có default route trên link này” chưa chắc là lỗi.

### Lease không phải một quyền dùng địa chỉ vô thời hạn

Với lease hữu hạn, client cần gia hạn theo cơ chế và chính sách. Nếu server mất liên lạc, địa chỉ đang dùng không nhất thiết biến mất ngay giây đầu tiên; còn phải xét trạng thái và thời hạn.

Cũng không được tự chuyển sang khai báo tĩnh đúng địa chỉ lease cũ chỉ để tránh gia hạn. Việc đó có thể làm server cấp địa chỉ ấy cho client khác khi nó cho rằng lease đã hết.

Khi nghi DHCP không ổn định, giữ thông tin thời điểm, lease và log của trình quản lý mạng. Không giải phóng lease đang dùng cho SSH chỉ để xem có lấy lại được không.

### DHCP reservation: địa chỉ cố định, cơ chế vẫn là DHCP

Một reservation có thể khiến một client thường nhận cùng một địa chỉ dựa trên định danh được server dùng, ví dụ MAC/client identifier theo môi trường.

Ở phía client, cơ chế vẫn là DHCP. Nó không trở thành cấu hình địa chỉ tĩnh chỉ vì địa chỉ nhìn không đổi trong nhiều tuần.

Định danh cũng cần được quản lý: thay NIC, thay MAC, clone máy ảo hoặc thay client identifier có thể ảnh hưởng việc server nhận diện client. Không cho rằng mọi DHCP server chỉ nhìn MAC và không có dữ kiện khác.

So sánh hai tình huống:

| Tình huống | Nơi quản lý địa chỉ ổn định | Cơ chế ở client |
|---|---|---|
| Khai báo `addresses` tĩnh trên host | Cấu hình host/hệ thống tự động hóa | Không cần DHCP để nhận chính địa chỉ ấy |
| Reservation trên DHCP server | Hệ thống cấp phát DHCP | Client vẫn xin/nhận thông tin theo DHCP |

Cả hai có thể đáp ứng yêu cầu địa chỉ ổn định nếu được quản lý đúng, nhưng có phụ thuộc và cách điều tra khác nhau.

## 4. SLAAC: host tự cấu hình địa chỉ IPv6

SLAAC là Stateless Address Autoconfiguration của IPv6. Host kết hợp thông tin prefix được quảng bá và thông tin cục bộ để tạo địa chỉ phù hợp, thay vì nhận toàn bộ địa chỉ đó như một lease địa chỉ từ DHCP server. [Cơ chế SLAAC trong RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html).

Mô hình đơn giản:

```text
Router quảng bá prefix phù hợp qua RA
                     |
                     v
Host tạo phần nhận diện interface theo cơ chế của hệ điều hành
                     |
                     v
Host kiểm tra trùng địa chỉ theo quy trình IPv6
                     |
                     v
Địa chỉ có thể được sử dụng theo trạng thái và lifetime
```

“Stateless” không có nghĩa host không giữ trạng thái. Host vẫn có địa chỉ, lifetime, neighbor và các dữ kiện hoạt động. Ý chính ở đây là không cần DHCP server duy trì một lease cấp chính địa chỉ SLAAC ấy cho từng host.

### RA không phải DHCPv6

Router Advertisement, viết tắt RA, thuộc Neighbor Discovery của IPv6. Router có thể quảng bá thông tin prefix, default router và những tham số liên quan.

Một host có thể gửi Router Solicitation để yêu cầu thông tin từ router. Không gọi trao đổi RA/RS là “gói DHCPv6” vì chúng là các cơ chế khác nhau.

Trên Ethernet thông thường, SLAAC cho địa chỉ loại này thường gắn với prefix /64. Không từ đó suy ra mọi route hoặc mọi kiểu link IPv6 đều bắt buộc /64.

### Có link-local chưa có nghĩa đã có địa chỉ ra mạng xa

IPv6 thường có địa chỉ link-local `fe80::...` phục vụ giao tiếp cùng link và cơ chế điều khiển. Một máy chỉ có link-local chưa chứng minh đã nhận được prefix SLAAC cho các mạng khác, có default route hoặc có DNS.

Không lấy một dòng `inet6 fe80::...` để báo “IPv6 Internet đã hoạt động”. Cần xem scope, route và endpoint được phép kiểm tra.

### SLAAC không bắt buộc lấy địa chỉ từ MAC

Phần interface identifier có thể được tạo bằng nhiều cơ chế. Địa chỉ SLAAC ổn định không nhất thiết chứa MAC theo EUI-64. Các khuyến nghị về định danh ổn định hướng tới tránh nhúng địa chỉ tầng liên kết cố định vào IID khi không cần. [RFC 8064 về định danh IPv6 ổn định](https://www.rfc-editor.org/rfc/rfc8064.html).

Một máy cũng có thể tạo địa chỉ tạm thời phục vụ privacy, bên cạnh địa chỉ ổn định. Việc nhiều địa chỉ xuất hiện trên cùng interface không tự là cấu hình trùng hoặc sai. [Địa chỉ tạm thời SLAAC trong RFC 8981](https://www.rfc-editor.org/rfc/rfc8981.html).

Khi có yêu cầu truy cập máy chủ bằng địa chỉ ổn định, cần chính sách địa chỉ và DNS phù hợp. Không chép một địa chỉ temporary đang thấy vào tài liệu vận hành rồi coi nó vĩnh viễn.

### Preferred lifetime và valid lifetime

Một địa chỉ có thể còn hợp lệ nhưng không còn được ưu tiên cho các kết nối mới theo cơ chế chọn địa chỉ. Hai thời hạn không phải cùng một bộ đếm.

Ở mức thực hành:

| Dữ kiện | Câu hỏi |
|---|---|
| Preferred lifetime | Địa chỉ còn được ưu tiên dùng theo trạng thái hiện tại không? |
| Valid lifetime | Địa chỉ còn hợp lệ trong bao lâu theo thông tin đang có? |
| Trạng thái tentative | Quá trình kiểm tra/chuẩn bị địa chỉ đã hoàn tất chưa? |
| Trạng thái dadfailed | Có dấu hiệu kiểm tra trùng địa chỉ thất bại không? |

Nếu cần điều tra mất địa chỉ IPv6 theo thời gian, giữ các lifetime và log. Không chỉ chụp phần đầu địa chỉ rồi bỏ các trường trạng thái.

### DAD không phải giấy chứng nhận toàn mạng vĩnh viễn

Duplicate Address Detection hỗ trợ phát hiện trùng địa chỉ trên link theo cơ chế IPv6. Một lần hoàn tất không thay thế quản lý địa chỉ, không bảo đảm không bao giờ có lỗi về sau và không xác minh toàn bộ đường đi tới endpoint.

Nếu thấy tentative kéo dài hoặc dadfailed, điều tra link và cơ chế cấp/tạo địa chỉ. Đừng mặc định đó là lỗi DHCPv6 khi chưa xác định địa chỉ đến từ đâu.

## 5. DHCPv6: có thể cấp địa chỉ hoặc chỉ thông tin bổ sung

DHCPv6 là cơ chế client/server cho IPv6, có thể cung cấp địa chỉ và các thông tin cấu hình. Nó có thể hoạt động thay hoặc cùng SLAAC theo thiết kế mạng và hành vi client. [Đặc tả DHCPv6](https://datatracker.ietf.org/doc/html/rfc9915).

Hai cách dùng cần phân biệt:

| Cách dùng | Vai trò DHCPv6 |
|---|---|
| Stateful DHCPv6 | Server cấp địa chỉ/quản lý thông tin gắn với cấp phát tương ứng |
| Stateless DHCPv6 | Cung cấp thông tin khác, ví dụ DNS, khi địa chỉ có thể đến từ SLAAC hoặc nguồn khác |

Đừng hiểu “dhcp6 được bật” thành “mọi địa chỉ IPv6 trên interface đều do DHCPv6 cấp”. Một interface có thể có địa chỉ link-local, SLAAC ổn định, temporary và DHCPv6 cùng tồn tại.

### DHCPv6 không phải DHCPv4 đổi độ dài địa chỉ

Khác biệt quan trọng cho quản trị host: trong mô hình IPv6 thông thường, default router được học qua RA, không lấy từ một DHCPv6 Gateway option tương đương option router của DHCPv4. [Yêu cầu IPv6 về RA và default gateway](https://www.rfc-editor.org/rfc/rfc8504.html#section-8.2).

Vì vậy máy có thể nhận địa chỉ qua DHCPv6 nhưng vẫn thiếu default route nếu RA không được nhận/chấp nhận hoặc không quảng bá default router phù hợp. Việc tăng thời hạn DHCPv6 không tự xử lý phần route bị thiếu.

Một hệ thống cũng có thể có route tĩnh do quản trị viên/nền tảng thiết lập. Khi đó cần nhận diện nguồn route thực tế, không gán mọi route IPv6 tự động cho DHCPv6.

### RA flags là dữ kiện hướng dẫn, không phải biên bản cấp phát

Các cờ cần nhận diện ở mức khái niệm:

| Cờ/thông tin | Ý nghĩa cần phân biệt |
|---|---|
| A trong Prefix Information | Prefix được chỉ ra cho tự cấu hình địa chỉ theo điều kiện SLAAC |
| L trong Prefix Information | Thông tin phục vụ xác định prefix on-link |
| M trong RA | Thông tin địa chỉ có sẵn qua cơ chế quản lý như DHCPv6 |
| O trong RA | Thông tin cấu hình khác có sẵn qua cơ chế tương ứng |

A và L không phải một cờ. M bật cũng không tự tắt A ở prefix. Vì vậy không suy luận “có DHCPv6 thì chắc chắn không có SLAAC”.

Cờ phản ánh nội dung quảng bá; client còn phải có hỗ trợ và chính sách phù hợp. Nhìn cờ M/O chưa chứng minh một giao dịch DHCPv6 đã thành công hoặc địa chỉ nào đã được cài lên máy.

### Prefix delegation là vai trò khác

Bạn có thể gặp DHCPv6 Prefix Delegation trên router, nơi một prefix được cấp để dùng cho mạng phía dưới. Đó khác với việc cấp một địa chỉ cho interface của một host cuối.

Việc router nhận được prefix chưa tự chứng minh host trong LAN đã nhận RA, địa chỉ, DNS và route đúng. Mỗi đoạn có trạng thái riêng cần kiểm tra.

## 6. Default gateway là vai trò định tuyến

Default gateway là router next hop gắn với default route được chọn trong bối cảnh định tuyến tương ứng. Nó không phải một cách cấp địa chỉ như DHCP hoặc SLAAC.

Hai biểu diễn default route quen thuộc:

```text
IPv4: 0.0.0.0/0
IPv6: ::/0
```

`0.0.0.0/0` và `::/0` là các prefix khớp rộng cho route, không phải địa chỉ router bạn phải ping.

### Ví dụ IPv4

```text
default via 192.0.2.1 dev enp1s0
192.0.2.0/24 dev enp1s0 scope link src 192.0.2.10
```

Đích cùng /24 thường khớp route link cụ thể hơn; đích khác có thể dùng default route, nếu không có route/policy phù hợp khác.

Gateway thường phải tới được trên link theo bố trí thông thường, hoặc có thiết kế reachability riêng được cung cấp bởi nền tảng. Không tự thêm tùy chọn on-link để ép một gateway ở prefix khác trở thành hợp lệ khi chưa có thiết kế tương ứng.

Địa chỉ router không bắt buộc kết thúc bằng `.1` hoặc `.254`. Đó có thể là quy ước của một mạng cụ thể, không phải quy tắc của IPv4.

### Ví dụ IPv6

```text
default via fe80::1 dev enp1s0 proto ra
```

Một next hop link-local như vậy là điều bình thường trong nhiều mạng IPv6. Không yêu cầu gateway phải có cùng prefix global với địa chỉ global của host mới được dùng.

Với link-local, interface/scope là dữ kiện quan trọng. Cùng một chuỗi `fe80::1` trên hai link không tự là cùng một router.

### RA có nhiều lifetime độc lập

Router Lifetime trong RA quyết định thông tin default router có còn được dùng theo quảng bá ấy hay không. Lifetime này khác lifetime của prefix/địa chỉ.

Một RA có Router Lifetime bằng 0 có thể vẫn mang thông tin khác; nó không quảng bá router đó như default router. Vì vậy địa chỉ SLAAC còn hợp lệ và default route không có là hai trạng thái có thể cùng tồn tại. [Router Advertisement trong RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html#section-4.2).

Đây là một nguyên nhân khiến câu “máy có IPv6 rồi sao vẫn không ra ngoài?” cần kiểm tra route, không chỉ yêu cầu thêm địa chỉ.

### Nhiều default route không tự là lỗi

Máy có Ethernet, Wi-Fi, VPN hoặc nhiều uplink có thể có nhiều default route theo thiết kế. Việc chọn route còn xét family, policy, bảng route, độ cụ thể và các thuộc tính phù hợp.

Trong trường hợp đơn giản của cùng bảng, cùng độ cụ thể và điều kiện tương ứng, metric có thể giúp ưu tiên. Nhưng “metric thấp” không phải một cơ chế đo sức khỏe Internet hoặc một bảo đảm failover cho mọi lỗi upstream.

Để biết đường tới một endpoint, đọc route lookup cho chính đích đó thay vì chỉ nhìn một dòng default rồi kết luận.

## 7. DNS đến từ đâu?

DNS là một phần cấu hình riêng. Một số cách thường gặp:

| Bố trí | Nguồn thông tin resolver có thể có |
|---|---|
| IPv4 tĩnh | Khai báo tĩnh trong công cụ quản lý |
| DHCPv4 | Option DNS/search domain được client chấp nhận |
| SLAAC | RA có tùy chọn DNS, hoặc nguồn cấu hình khác |
| SLAAC kết hợp stateless DHCPv6 | DHCPv6 cung cấp thông tin bổ sung |
| Stateful DHCPv6 | DHCPv6 cung cấp thông tin cùng phần địa chỉ theo chính sách |
| Mạng có VPN | Có thể thêm DNS theo link/domain của VPN |

RA có các tùy chọn như RDNSS/DNSSL để quảng bá DNS server và danh sách tìm kiếm. Vì vậy không khẳng định SLAAC luôn bắt buộc cần DHCPv6 mới có DNS. [DNS qua Router Advertisement trong RFC 8106](https://www.rfc-editor.org/rfc/rfc8106.html).

Đồng thời, không khẳng định có prefix SLAAC là chắc đã có DNS. Router phải quảng bá thông tin phù hợp, client phải hỗ trợ/chấp nhận và resolver phải có trạng thái đúng.

### Cùng IP cho router và DNS là một bố trí triển khai

Trong mạng nhỏ, `192.0.2.1` có thể là gateway và một dịch vụ DNS forwarder. Trong mạng khác, gateway là `192.0.2.1` còn DNS là `192.0.2.53` hoặc một endpoint ở xa.

Không sửa DNS bằng cách chép gateway vào ô DNS nếu chưa biết router có cung cấp dịch vụ ấy. Cũng không sửa gateway bằng địa chỉ DNS vì “DNS vẫn ping được”.

### Phân giải tên thành công chưa chứng minh route đích đúng

Một tên có thể được trả từ cache, file hosts hoặc một resolver qua đường khác. Ngược lại, endpoint IP có thể tới được trong khi tên không phân giải.

Chẩn đoán cần đọc riêng tên/IP thực tế và route tới IP được chọn. Trong dual stack, tên có thể có A và AAAA; việc một family hoạt động không xác nhận family còn lại.

## 8. Bảng phân biệt tổng hợp theo vai trò

| Khái niệm | IPv4/IPv6 | Có cung cấp địa chỉ host không? | Liên hệ default route | Phụ thuộc vận hành chính |
|---|---|---|---|---|
| Địa chỉ tĩnh trên host | Cả hai | Người quản trị/hệ thống khai báo | Phải có route theo cấu hình/nguồn thích hợp | Hồ sơ địa chỉ và quản lý cấu hình |
| DHCPv4 | IPv4 | Có thể cấp địa chỉ | Có thể cung cấp router/route qua option | Client, server/relay, lease và chính sách |
| SLAAC | IPv6 | Host tự tạo theo prefix/thông tin phù hợp | Default router thường được học qua RA, là phần thông tin riêng | RA, client, prefix, lifetime và link |
| DHCPv6 | IPv6 | Stateful có thể cấp; stateless không cấp địa chỉ | Không thay thế cơ chế học default router thông thường qua RA | Client/server/relay và cấu hình IPv6 liên quan |
| Default gateway | Cả hai | Không phải cơ chế cấp địa chỉ | Là vai trò next hop của default route được chọn | Reachability, route/policy và thiết kế mạng |

Bảng này không dùng để chọn đúng một hàng cho toàn interface. Một máy có thể vừa DHCPv4 vừa SLAAC, hoặc có địa chỉ tĩnh bổ sung cùng một địa chỉ được cấp tự động.

### “Ổn định” và “tĩnh” là hai câu hỏi khác nhau

| Quan sát | Điều chưa được chứng minh |
|---|---|
| Địa chỉ không đổi lâu ngày | Chưa chứng minh host cấu hình tĩnh |
| Địa chỉ có valid_lft hữu hạn | Chưa chỉ rõ là DHCPv6 hay SLAAC |
| Có chữ dynamic trong đầu ra | Chưa thay thế bằng chứng nguồn cấp phát |
| Có valid_lft forever | Chưa tự chứng minh mọi thông tin được đặt thủ công |
| Có nhiều IPv6 trên một link | Chưa chứng minh cấu hình sai |
| Có DHCP lease | Chưa chứng minh default route/DNS đã được áp dụng |

Để xác định cơ chế, đối chiếu trạng thái runtime, cấu hình của công cụ quản lý và log/lease theo môi trường.

## 9. Quan sát địa chỉ và route trên Ubuntu

### Chọn đúng interface và ngữ cảnh

Bắt đầu bằng lệnh đọc:

```bash
date --iso-8601=seconds
ip -br link
ip -br addr
```

Ghi nhận interface đang dùng, VPN/container/namespace và họ địa chỉ cần điều tra. Đầu ra trên host không tự đại diện namespace của ứng dụng trong container.

Sau khi xác định interface thực tế, ví dụ minh họa:

```bash
ip -4 addr show dev enp1s0
ip -6 addr show dev enp1s0
```

Đọc đủ address/prefix, scope, trạng thái và lifetime. Đừng chỉ cắt phần địa chỉ rồi làm mất các dấu hiệu tentative, deprecated hoặc temporary.

### Đọc route riêng từng family

```bash
ip -4 route show
ip -6 route show
```

Một ví dụ IPv4 giả định:

```text
default via 192.0.2.1 dev enp1s0 proto dhcp metric 100
192.0.2.0/24 dev enp1s0 scope link src 192.0.2.20
```

Một ví dụ IPv6 giả định:

```text
2001:db8:10::/64 dev enp1s0 proto ra metric 100
default via fe80::1 dev enp1s0 proto ra metric 100
```

Các nhãn protocol hữu ích khi đối chiếu nguồn cài route, nhưng vẫn cần cấu hình/log để khẳng định toàn bộ cơ chế địa chỉ. `proto ra` của route không có nghĩa địa chỉ DHCPv6 không thể cùng tồn tại.

### Hỏi đường đi cho một đích cụ thể

Dùng endpoint thật của lab thay các địa chỉ minh họa:

```bash
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:200::20
```

Ghi source, interface và next hop mà kernel chọn trong lookup này. Có default route không chứng minh router chuyển tiếp được ra ngoài; route lookup cũng không phải phép kiểm tra dịch vụ end-to-end.

Nếu kết quả khác thiết kế, xem thêm bảng/rule/VPN theo phạm vi được phép trước khi sửa. Không xóa default route chỉ vì có nhiều hơn một dòng.

### Neighbor hỗ trợ kiểm tra next hop

```bash
ip -4 neigh show dev enp1s0
ip -6 neigh show dev enp1s0
```

Với next hop cùng link, bảng neighbor giúp xem thông tin ánh xạ/reachability. Trạng thái stale không tự là lỗi; incomplete/failed cần đặt cùng thời điểm và lưu lượng thực tế.

Không cần tìm MAC của một đích mạng xa trong bảng neighbor cục bộ khi packet đi qua gateway.

## 10. Xác định công cụ quản lý cấu hình

Ubuntu có thể dùng Netplan để mô tả cấu hình và một backend như systemd-networkd hoặc NetworkManager để thực hiện. Image cloud, công cụ tự động hóa hoặc profile riêng có thể tham gia việc tạo cấu hình.

Có thể đọc trạng thái service:

```bash
systemctl is-active systemd-networkd
systemctl is-active NetworkManager
```

Hai service cùng có trạng thái active chưa tự chứng minh chúng đang tranh chấp cùng interface; chúng có thể quản lý các phạm vi khác nhau. Cần xác định chủ sở hữu của interface đang điều tra.

### Khi interface được systemd-networkd quản lý

```bash
networkctl --no-pager status enp1s0
```

Đọc phần địa chỉ, gateway, DHCP và file cấu hình được hiển thị theo phiên bản. `networkctl` phản ánh góc nhìn của systemd-networkd, không thay thế việc đọc profile NetworkManager nếu link do NetworkManager quản lý. [Tài liệu networkctl](https://www.freedesktop.org/software/systemd/man/latest/networkctl.html).

Khi cần log theo khoảng thời gian:

```bash
journalctl -u systemd-networkd -b --since "-15 min" --no-pager
```

Quyền đọc và mức log ảnh hưởng dữ liệu có thấy được. Không có dòng lease trong một đoạn log ngắn chưa chứng minh chưa từng cấp lease.

### Khi interface được NetworkManager quản lý

```bash
nmcli device status
nmcli device show enp1s0
nmcli connection show --active
```

Sau khi nhận diện profile thực tế, đọc các thuộc tính liên quan của profile ấy. Phương thức như IPv4 automatic/manual và IPv6 automatic cần được đối chiếu với trạng thái runtime, DHCP và RA có thật.

`nmcli` có cả lệnh xem và lệnh sửa; phần này chỉ dùng nhóm xem. Không chạy connection down/up hoặc renew/reapply để bắt đầu điều tra. [Tài liệu nmcli](https://networkmanager.dev/docs/api/latest/nmcli.html).

### Đọc DNS runtime

Nếu máy dùng systemd-resolved và có công cụ tương ứng:

```bash
resolvectl status
```

Đọc DNS theo link/domain trong môi trường thực tế, không chỉ tìm một địa chỉ “DNS tổng”. VPN có thể thiết lập chính sách theo domain.

Nếu resolved không được dùng, chọn công cụ phù hợp với resolver thực tế. Không tạo dịch vụ resolver mới chỉ để có đầu ra giống ví dụ.

## 11. Ba lớp bằng chứng cần đối chiếu

| Lớp | Ví dụ | Có thể khác vì |
|---|---|---|
| Ý định cấu hình | Netplan/profile/deployment | File chưa được áp dụng, cấu hình do công cụ khác tạo |
| Hoạt động backend | NetworkManager/networkd và log | Override, điều kiện link, phản hồi server/RA |
| Runtime kernel/resolver | `ip addr`, `ip route`, trạng thái DNS | Lifetime, lease, thay đổi route và sự kiện thực tế |

Một file có `dhcp4: true` chỉ nói client được cấu hình dùng DHCPv4 ở mức mô tả ấy. Nó chưa chứng minh server đã trả lời.

Tương tự, file có `accept-ra: true` chưa chứng minh RA đã tới link, có prefix phù hợp, default router lifetime hợp lệ hoặc backend đã chấp nhận/cài tất cả thông tin.

Nếu gặp lệch giữa ba lớp, ghi nhận và tìm nguồn quản lý. Không sửa file được cloud-init hoặc hệ thống điều phối tạo mà bỏ qua cơ chế sẽ ghi lại file ở lần boot sau.

## 12. Đọc các ví dụ Netplan theo ý nghĩa

Các mẫu sau độc lập và dùng địa chỉ tài liệu. Chúng phục vụ phân biệt cơ chế, không phải một bộ file để áp đồng thời. Cấu hình thật cần khớp tên interface, backend, phiên bản và thiết kế mạng.

### Mẫu A: DHCPv4 trên interface

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
```

Ý nghĩa chính: bật cơ chế DHCPv4 ở interface được mô tả. Muốn biết kết quả, vẫn phải đọc địa chỉ, route, DNS và trạng thái lease.

Mẫu không tự mô tả đầy đủ chính sách IPv6 của cả hệ thống. Khi làm việc trên một máy dual stack, đọc các trường/cấu hình IPv6 liên quan thay vì suy từ dhcp4.

### Mẫu B: IPv4 tĩnh với default route và DNS khai báo

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
      nameservers:
        addresses:
          - 192.0.2.53
```

Đọc riêng ba nhóm:

- `addresses` khai báo địa chỉ/prefix.
- `routes` khai báo đường mặc định qua router.
- `nameservers` khai báo resolver.

Bỏ dòng default route không làm địa chỉ biến mất; nó thay đổi khả năng chọn đường tới các đích cần route đó. Bỏ nameservers cũng không xóa route, nhưng có thể ảnh hưởng phân giải tên theo cấu hình tổng thể.

Các mẫu dùng `routes` cho default route. Các khóa `gateway4`/`gateway6` cũ được tài liệu Netplan đánh dấu deprecated; khi đọc cấu hình hiện có cần hiểu ý nghĩa, còn mẫu mới nên dùng cú pháp route phù hợp. [Tham chiếu YAML Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

### Mẫu C: DHCPv4 cùng chấp nhận RA cho IPv6

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: false
      accept-ra: true
```

Đây là ví dụ để thấy DHCPv4 và cấu hình IPv6 qua RA là các quyết định riêng. Nếu mạng quảng bá prefix phù hợp cho SLAAC và client xử lý đúng, host có thể tạo địa chỉ IPv6 mà không nhận chính địa chỉ ấy từ DHCPv6.

`dhcp6: false` không có nghĩa mọi tự cấu hình IPv6 qua RA đều bị tắt. Đồng thời, `accept-ra: true` không bảo đảm mạng thực sự đang gửi RA thích hợp.

Trong mẫu có DHCPv4 để interface được đưa vào hoạt động theo bố trí minh họa. Với mạng chỉ IPv6, cách đưa link lên và tương tác backend cần đọc tài liệu đúng phiên bản; không cắt một khóa accept-ra đơn lẻ rồi coi đó là cấu hình SLAAC hoàn chỉnh cho mọi môi trường.

### Mẫu D: DHCPv6 cùng RA

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: true
      accept-ra: true
```

Ý nghĩa: bật DHCPv6 và chấp nhận RA theo cơ chế backend. Kết quả nhận địa chỉ stateful hay chỉ thông tin khác còn phụ thuộc mạng, nội dung RA và hành vi client.

Không thể nhìn mẫu rồi kết luận default gateway đến từ DHCPv6. Cũng không kết luận SLAAC bị tắt: nếu prefix RA cho tự cấu hình và client thực hiện, có thể có thêm địa chỉ SLAAC.

### Địa chỉ tĩnh có thể bổ sung cùng tự động

Netplan cho phép khai báo địa chỉ tĩnh cùng các cơ chế tự động trong một thiết kế phù hợp. Vì vậy không coi việc có `addresses` và `dhcp4: true` trong cùng cấu hình là lỗi cú pháp mặc định.

Tuy nhiên cần chủ đích rõ: địa chỉ nào dùng cho dịch vụ, source nào được chọn và route nào được cài. “Cùng tồn tại được” không có nghĩa nên bật mọi cơ chế trên mọi interface.

## 13. Chọn cách cấu hình theo nhu cầu

### Máy trạm hoặc laptop chuyển mạng

DHCPv4 cùng cấu hình IPv6 tự động phù hợp của mạng thường giúp máy thích nghi khi chuyển link. Địa chỉ tĩnh được lấy từ một mạng cũ không có nghĩa sẽ dùng được trên mạng mới.

Cần đọc chính sách của mạng nơi kết nối, nhất là VPN, DNS theo domain và profile của NetworkManager. Đừng đưa một preset gateway cố định vào mọi profile laptop.

### Máy chủ cần endpoint ổn định

Có thể cân nhắc:

| Lựa chọn | Điểm cần quản lý |
|---|---|
| Tĩnh trên host | Phân bổ IP, prefix, route/DNS, tránh xung đột và lưu cấu hình |
| DHCP reservation | Định danh client, hệ thống cấp phát, lease và khả năng phục hồi |
| IPv6 ổn định theo thiết kế | Nguồn địa chỉ/prefix, cơ chế tạo địa chỉ, DNS và lifetime |
| Địa chỉ dịch vụ riêng | Cách bind dịch vụ, route và vòng đời theo nền tảng |

Không suy rằng máy chủ bắt buộc dùng khai báo tĩnh ở host trong mọi môi trường. Một nền tảng có DHCP reservation và quản lý DNS tốt có thể đáp ứng yêu cầu; nền tảng khác yêu cầu địa chỉ tĩnh được phân bổ rõ.

Quan trọng là địa chỉ ổn định có chủ sở hữu và cách khôi phục, không chỉ là chuỗi IP tình cờ chưa thay đổi.

### Interface phục vụ một mạng riêng không có đường Internet

Một interface storage, quản trị nội bộ hoặc lab có thể chỉ cần địa chỉ và các route cụ thể. Thêm default gateway ở đó theo thói quen có thể làm lựa chọn đường ra khác thiết kế.

Nếu interface dùng DHCP nhưng không nên nhận route/DNS nhất định, cần xem khả năng override của backend và cấu hình thật. Không xóa lease để loại bỏ riêng một option.

### Thiết bị IPv6 cần tương thích nhiều client

Không phải mọi loại client hỗ trợ và ưu tiên các cơ chế IPv6 giống nhau. Khi thiết kế mạng, xác định tập client được hỗ trợ và cách cung cấp địa chỉ, default router, DNS.

Với quản trị host, điều tra kết quả thực tế: client có xử lý RA, có chạy DHCPv6 khi cần, có resolver phù hợp không? Một cờ trong RA không thay thế kiểm chứng khả năng dùng của từng client.

## 14. Những hiểu lầm thường làm chẩn đoán sai

| Nhận định vội | Cách hiểu chính xác hơn |
|---|---|
| IP không đổi nên là tĩnh | Có thể là reservation hoặc lease được giữ/gia hạn |
| Có IP thì chắc có Internet | Còn cần route, chính sách, đường về và dịch vụ |
| DHCP cấp IP nên chắc cấp đúng gateway/DNS | Phải kiểm tra option, override và runtime |
| Gateway chính là DNS | Là hai vai trò độc lập |
| Gateway bắt buộc là .1 | Phụ thuộc phân bổ thực tế |
| Tắt DHCPv6 là tắt SLAAC | SLAAC/RA là cơ chế riêng |
| Có SLAAC thì không thể có DHCPv6 | Có thể cùng dùng theo thiết kế |
| Có DHCPv6 thì không cần RA | Default router thông thường vẫn đến từ RA |
| Chỉ có fe80:: là IPv6 đầy đủ | Đó là link-local, chưa xác nhận route ra mạng khác |
| Nhiều IPv6 trên một interface là lỗi | Có thể do nhiều prefix, ổn định và temporary |
| Metric thấp nghĩa uplink chắc khỏe | Metric không đo mọi lỗi upstream |
| valid_lft forever chứng minh tĩnh | Phải đối chiếu thêm nguồn cấu hình |
| Không có default route thì không liên lạc được gì | Cùng link hoặc route cụ thể vẫn có thể dùng |

Bảng không thay thế đọc cấu hình. Nó giúp tránh chọn thao tác xử lý từ một suy luận chưa được kiểm chứng.

## 15. Chẩn đoán theo phần bị thiếu

### Có địa chỉ nhưng không tới mạng khác

Đọc route cho đúng IP/family cần dùng. Kiểm tra default hoặc route cụ thể, next hop và interface/source được chọn.

Nếu IPv6 có địa chỉ còn lifetime nhưng thiếu default route, đọc trạng thái RA, router lifetime và cấu hình chấp nhận RA. Đừng chỉ yêu cầu DHCPv6 cấp thêm một địa chỉ khác.

### Có DHCP lease nhưng thiếu route hoặc DNS

Đối chiếu thông tin server cung cấp với cấu hình client và runtime. Có thể có override không nhận route/DNS, option không có hoặc cấu hình của nguồn khác ưu tiên hơn.

Không mặc định lỗi server chỉ từ việc không thấy một dòng mong muốn. Cần tìm phần nào của chuỗi cấp–nhận–chấp nhận–áp dụng đang khác thiết kế.

### Chỉ có link-local IPv6

Xem link có RA/prefix phù hợp không, client có nhận/chấp nhận không và các trạng thái địa chỉ có vấn đề không.

Không gán bừa một IPv6 global từ prefix được thấy ở mạng khác. Địa chỉ và route phải thuộc thiết kế của link hiện tại.

### Mất kết nối sau đổi mạng hoặc gia hạn

Ghi thời điểm, địa chỉ/prefix trước/sau, route/DNS và log. So sánh lifetime/lease thay vì chỉ so IP có thay không.

Một địa chỉ cũ còn hiện không chứng minh nó còn là source phù hợp cho đường đi mới. Một địa chỉ mới xuất hiện cũng không tự bảo đảm route và DNS đã đúng.

### Hai máy có thể đang dùng cùng địa chỉ

Giữ bằng chứng và kiểm tra hồ sơ phân bổ, DHCP reservation/pool, cơ chế clone và cấu hình tĩnh. Không giải quyết bằng cách mỗi bên tự đổi sang một IP ngẫu nhiên khác.

DAD hoặc phát hiện xung đột là tín hiệu quan trọng nhưng không thay việc xác minh quản lý địa chỉ.

### Trước khi có một thay đổi thật

Chuẩn bị thay đổi đúng nơi sở hữu cấu hình, với bản sao và đường khôi phục phù hợp. Sau thay đổi, kiểm tra lại địa chỉ, route, DNS và dịch vụ; nếu cần bền vững, kiểm chứng ở lần boot phù hợp.

Đặc biệt khi quản trị qua SSH, việc restart mạng, release lease hoặc áp cấu hình mới có thể cắt chính phiên điều khiển. Phần thực hành của bài kết thúc ở quan sát/phân tích để không trộn việc hiểu cơ chế với một thay đổi chưa được thiết kế.

## 16. Thực hành quan sát trên một máy Ubuntu

Bài thực hành này không sửa cấu hình. Chọn máy ảo hoặc host được phép đọc, ghi lại thời điểm và không chạy bước renew/reapply.

### Bước 1: Ghi interface, địa chỉ và route

```bash
date --iso-8601=seconds
hostname
ip -br link
ip -br addr
ip -4 route show
ip -6 route show
```

Chọn một interface thật, ví dụ `enp1s0`, rồi đọc chi tiết:

```bash
ip -4 addr show dev enp1s0
ip -6 addr show dev enp1s0
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:200::20
ip -4 neigh show dev enp1s0
ip -6 neigh show dev enp1s0
```

Ghi lại:

- Địa chỉ/prefix mỗi family.
- Cờ dynamic, temporary, tentative hoặc deprecated nếu có.
- Route default và route cụ thể liên quan.
- Source, interface và next hop do lookup chọn.
- Trạng thái neighbor tại thời điểm đọc.

`ip address` có thể hiển thị các cờ và lifetime của địa chỉ; đừng cắt chỉ lấy chuỗi IP. [Tài liệu ip address](https://man7.org/linux/man-pages/man8/ip-address.8.html).

### Bước 2: Xác định backend

```bash
systemctl is-active systemd-networkd
systemctl is-active NetworkManager
networkctl --no-pager status enp1s0
nmcli device show enp1s0
nmcli connection show --active
```

Một số lệnh có thể báo backend không quản lý interface hoặc không được cài. Ghi kết quả đó. Không coi lỗi của một công cụ không sở hữu interface là lỗi cấu hình mạng.

Nếu dùng systemd-networkd, kiểm tra log chỉ đọc:

```bash
journalctl -u systemd-networkd -b --since "-15 min" --no-pager
```

Nếu dùng NetworkManager:

```bash
journalctl -u NetworkManager -b --since "-15 min" --no-pager
```

Chỉ kết luận có DHCP/RA event trong khoảng khi log hoặc trạng thái hỗ trợ điều đó. Không suy ra “tĩnh” chỉ vì không thấy một dòng log DHCP trong 15 phút.

### Bước 3: Đọc cấu hình Netplan đã được phép xem

Nếu Netplan được dùng trên máy và bạn có quyền đọc cấu hình, xem cấu hình hợp nhất:

```bash
sudo netplan get
```

Đối chiếu section liên quan interface với dữ liệu runtime và hồ sơ triển khai. Không sửa file trong bài. Không xuất các phần cấu hình không liên quan hoặc bí mật khi chia sẻ báo cáo.

`netplan get` là góc nhìn cấu hình theo công cụ/phiên bản; vẫn cần so với runtime. Nếu lệnh không có hoặc phiên bản khác, dùng tài liệu cục bộ và ghi hạn chế.

### Bước 4: Đọc DNS

```bash
resolvectl status
getent ahosts example.lab
```

Thay tên bằng hostname lab được cấp. Nếu resolver không phải systemd-resolved, đọc công cụ tương ứng. Ghi địa chỉ A/AAAA thực tế và link/domain resolver nếu có.

### Bước 5: Viết bảng đối chiếu

| Câu hỏi | Bằng chứng |
|---|---|
| Địa chỉ IPv4 đến từ đâu? | Cấu hình backend, cờ runtime, lease/log |
| Địa chỉ IPv6 đến từ đâu? | RA/SLAAC, DHCPv6, static config, lifetime |
| Default route đến từ đâu? | route/proto, backend, RA hoặc cấu hình tĩnh |
| DNS đến từ đâu? | resolver/link, DHCP/RA/static/profile |
| Có mâu thuẫn không? | So sánh cấu hình ý định và runtime |
| Cần thay đổi gì? | Chỉ nêu sau khi đã xác định chủ sở hữu |

Nếu chưa đủ bằng chứng để phân biệt tĩnh với reservation hoặc SLAAC với DHCPv6, ghi “chưa xác định” và nêu dữ liệu cần bổ sung. Đây là kết luận tốt hơn việc gán sai cơ chế.

## 17. Tình huống phân tích

Các ca dưới đây là dữ liệu giả định độc lập. Không cộng địa chỉ, route hoặc lease giữa các ca.

### Ca A: Địa chỉ IPv4 không đổi nhưng nguồn chưa rõ

Một máy có các quan sát:

```text
ip -4 addr: 192.0.2.20/24
ip -4 route: default via 192.0.2.1 dev enp1s0 proto dhcp
```

Địa chỉ này đã giống nhau trong 30 ngày. Hồ sơ DHCP server có reservation cho client identifier của máy. Netplan có `dhcp4: true`, không có địa chỉ IPv4 tĩnh bổ sung và trạng thái backend xác nhận lease DHCPv4 cho địa chỉ đang xét.

Yêu cầu:

1. Địa chỉ đang xét có phải tĩnh trên host không?
2. Có cơ chế nào đang giúp nó ổn định?
3. Dữ kiện `proto dhcp` hỗ trợ điều gì và chưa đủ để chứng minh điều gì nếu đứng riêng?
4. Có nên đổi sang `addresses` tĩnh chỉ vì cần địa chỉ ổn định không?
5. Khi clone máy ảo, cần kiểm tra định danh nào liên quan cấp phát?

### Ca B: IPv6 có địa chỉ nhưng không có default route

Máy có dữ liệu giả định:

```text
inet6 2001:db8:10::20/64 scope global
inet6 fe80::abcd/64 scope link
ip -6 route:
  2001:db8:10::/64 dev enp1s0 proto ra
  (không có ::/0)
```

Trong ca này, địa chỉ global được xác nhận là SLAAC và vẫn còn valid lifetime. Netplan có `accept-ra: true`. Chưa có bằng chứng về một default router đang còn lifetime hợp lệ trong khoảng quan sát.

Yêu cầu:

1. Địa chỉ global có chứng minh đã có default gateway không?
2. Nhánh cần điều tra tiếp là gì?
3. DHCPv6 có tự thêm gateway theo mô hình thông thường không?
4. Dữ liệu cần bổ sung để phân biệt RA thiếu, bị bỏ qua và Router Lifetime không phù hợp là gì?
5. Có được suy từ log ngắn không thấy RA thành “router chưa từng gửi RA” không?

### Ca C: Có lease DHCPv4 nhưng không dùng DNS từ DHCP

Quan sát:

- Interface có địa chỉ được backend xác nhận do DHCPv4.
- Có route default qua gateway.
- Hồ sơ cấp phát/log được phép đọc xác nhận server có cung cấp DNS option.
- Cấu hình hiệu lực có `dhcp4: true` và override `use-dns: false` với backend hỗ trợ.
- Resolver runtime không dùng DNS từ lease này.

Yêu cầu:

1. Địa chỉ/route có cho thấy DHCP hoàn toàn thất bại không?
2. Override đang giải thích phần nào?
3. Có nên đổi gateway thành địa chỉ DNS không?
4. Nếu muốn DNS tĩnh, cần thay đổi ở lớp nào và kiểm chứng gì?
5. Tại sao có IP và route chưa chứng minh phân giải tên hoạt động?

### Ca D: Hai địa chỉ IPv6 global xuất hiện

Một interface có:

```text
2001:db8:10::20/64                    scope global
2001:db8:10:0:1234:5678:9abc:def0/64     scope global temporary
fe80::abcd/64                         scope link
```

Các giá trị chỉ minh họa trạng thái, không phải kết quả thực thi lệnh. Hồ sơ client xác nhận địa chỉ đầu là SLAAC ổn định và địa chỉ thứ hai là temporary. Default route học qua RA. Ứng dụng client thường chọn source temporary.

Yêu cầu:

1. Có phải một địa chỉ chắc chắn là duplicate không?
2. Vì sao source temporary có thể thay đổi?
3. Khi cần địa chỉ ổn định cho dịch vụ, cần quyết định những phần nào?
4. Có nên xóa địa chỉ temporary bằng tay như bước đầu không?
5. Địa chỉ ổn định do SLAAC có nhất thiết là khai báo tĩnh trên host không?

### Ca E: Có DHCPv6 nhưng thiếu route

Một mạng có dịch vụ DHCPv6. Host nhận được một địa chỉ IPv6 theo log client, nhưng `ip -6 route` không có default route. Chính sách chấp nhận RA đang bị tắt trong profile backend; chưa có route tĩnh tương đương. Cấu hình phía router dự kiến phát RA có Router Lifetime dương.

Yêu cầu:

1. Có thể kết luận DHCPv6 server không cấp gateway đúng không?
2. Nhánh cần xem trước là gì?
3. Việc bật DHCPv6 thêm lần nữa có tự sửa default route theo mô hình thông thường không?
4. Cần đối chiếu RA nhận được, chính sách backend và route runtime thế nào?
5. Vì sao vẫn cần kiểm chứng sau khi thay đổi chính sách RA?

### Ca F: Interface phụ nhận default route không mong muốn

Máy có interface chính và interface storage. Interface storage dùng DHCPv4 để nhận địa chỉ nội bộ, đồng thời cài một default route có metric thấp hơn interface chính trong cùng bảng. Trong ca đơn giản này không có policy routing khác và route lookup cho một endpoint ngoài mạng đang chọn interface storage.

Yêu cầu:

1. Địa chỉ DHCP trên interface storage có nhất thiết phải bỏ không?
2. Vấn đề nằm ở thành phần nào của cấu hình?
3. Có nên xóa toàn bộ cơ chế DHCP để sửa ngay không?
4. Dữ liệu cần thu trước khi thay đổi là gì?
5. Metric thấp có chứng minh đường storage có khả năng ra Internet tốt hơn không?

### Ca G: Host tĩnh sai prefix

Một host được phân bổ `192.0.2.10/24` trong hồ sơ lab, nhưng runtime đang có `192.0.2.10/16`. Router của mạng là `192.0.2.1`; một đích cần dùng là `192.0.3.20`, được thiết kế đi qua router. Không có route cụ thể khác trong ca.

Yêu cầu:

1. IP đúng nhưng prefix sai có thể ảnh hưởng quyết định cùng link thế nào?
2. Vì sao host có thể cố phân giải neighbor cho đích mà đáng lẽ đi qua router?
3. Chỉ thêm một default route khác có giải quyết phần prefix sai không?
4. Cần đối chiếu cấu hình nguồn và runtime ra sao?
5. Vì sao không chọn một prefix rộng hơn chỉ để “bao hết mọi IP”?

## 18. Gợi ý tự đối chiếu

### Ca A

Địa chỉ đang xét được cấp qua DHCP ở client. Reservation là cơ chế phía server giúp duy trì lựa chọn địa chỉ cho định danh được quản lý.

`proto dhcp` hỗ trợ nhận diện nguồn cài route tại trạng thái ấy. Nếu đứng riêng, nó không chứng minh mọi địa chỉ trên interface đều là DHCP; ca này có thêm backend/lease và cấu hình để xác nhận địa chỉ cụ thể.

Nếu yêu cầu ổn định đã được đáp ứng với hệ thống reservation phù hợp, không đổi sang tĩnh chỉ vì muốn chuỗi IP không thay đổi. Với clone/thay NIC, cần kiểm tra MAC/client identifier và hồ sơ mà server thực sự dùng, tránh cho rằng mọi máy mới luôn có định danh độc nhất như mong muốn.

### Ca B

Địa chỉ SLAAC và default router có thông tin/lifetime riêng. Địa chỉ còn hợp lệ không chứng minh default route còn tồn tại.

Cần xem RA được nhận trên đúng interface, Router Lifetime, cấu hình chấp nhận/backend và log theo thời gian. DHCPv6 không cung cấp gateway theo mô hình thông thường của bài. Một đoạn log ngắn không có RA không chứng minh lịch sử toàn bộ hoạt động quảng bá.

Không cần gán thêm một địa chỉ global khác để xử lý thiếu route khi chưa xác định nguyên nhân.

### Ca C

DHCP đã đạt ít nhất phần địa chỉ và route theo dữ kiện. Override giải thích việc client không dùng DNS từ lease. Đây khác với trường hợp server không cung cấp option.

Gateway và DNS là hai vai trò riêng. Nếu muốn DNS tĩnh, cấu hình nameservers/profile resolver ở đúng nơi quản lý, đồng thời giữ chủ đích bỏ DNS DHCP và kiểm tra resolver runtime. Có địa chỉ và route chưa chứng minh chuyển tên sang địa chỉ hoạt động.

### Ca D

Hai địa chỉ có vai trò ổn định và temporary được xác nhận, không có bằng chứng duplicate chỉ từ việc cùng interface có nhiều địa chỉ.

Temporary có vòng đời/chính sách tạo mới, nên không phải một endpoint vĩnh viễn để chép vào tài liệu dịch vụ. Cần quyết định địa chỉ dịch vụ, cách bind, DNS, khả năng đổi prefix và quy trình khôi phục. Không xóa bằng tay khi công cụ có thể tạo lại và khi chưa có yêu cầu thay chính sách privacy.

Địa chỉ SLAAC ổn định vẫn do cơ chế tự cấu hình tạo, không tự trở thành khai báo tĩnh trên host.

### Ca E

Không quy lỗi gateway cho DHCPv6 server. Dữ kiện ưu tiên xem chính sách chấp nhận RA và quảng bá router phù hợp.

Bật DHCPv6 lại không thay vai trò RA. Sau thay đổi được thực hiện theo kế hoạch, vẫn phải quan sát RA/route runtime: router có thể chưa gửi, thông tin lifetime có thể khác dự kiến hoặc backend có điều kiện khác. Cấu hình cho phép chỉ là một phần chuỗi, chưa phải kết quả.

### Ca F

Địa chỉ nội bộ từ DHCP có thể vẫn cần. Vấn đề là route/default và chính sách chọn đường, không nhất thiết nằm ở việc cấp địa chỉ.

Cần đọc các route/metric, route lookup cho đích thật, yêu cầu storage và nguồn quản lý. Sau khi có thiết kế, có thể chọn bỏ route DHCP ở interface phụ hoặc dùng route/policy thích hợp theo backend. Không xóa toàn bộ DHCP nếu chỉ cần điều chỉnh một thành phần.

Metric không đo mọi loại lỗi/sức khỏe upstream. Metric thấp chỉ tham gia quyết định trong các điều kiện định tuyến đã nêu của ca.

### Ca G

Với /16 sai, host có thể coi `192.0.3.20` thuộc prefix trực tiếp thay vì gửi tới router theo thiết kế /24. Một route rộng/default không tự thắng route prefix trực tiếp cụ thể hơn trong mô hình đơn giản của ca.

Cần sửa đúng nguồn cấu hình được quản lý theo hồ sơ phân bổ rồi kiểm chứng runtime; không thêm nhiều default route để che prefix sai. Prefix rộng hơn không mở rộng miền liên kết vật lý và không làm mọi IP trong phạm vi đó tự tới được trên cùng link.

## 19. Câu hỏi củng cố

1. DHCP reservation có biến client thành tĩnh trên host không?
2. Địa chỉ tĩnh có tự tạo default route đúng cho mọi đích không?
3. Có lease DHCPv4 có chứng minh DNS đã được cài không?
4. SLAAC tạo địa chỉ dựa trên những nhóm thông tin nào?
5. DHCPv6 có phải nguồn default gateway IPv6 thông thường không?
6. RA có thể cung cấp thông tin DNS không?
7. `accept-ra: true` có chứng minh đã nhận RA không?
8. IPv6 link-local có đủ để kết luận có kết nối tới mạng xa không?
9. Vì sao một interface có thể có nhiều địa chỉ IPv6 global?
10. Vì sao cần đọc route cho đúng endpoint thay vì chỉ nhìn `default`?
11. `proto dhcp` trong route nói gì và chưa nói gì?
12. Tại sao không chọn IP tĩnh từ pool DHCP chỉ vì ping không trả lời?
13. Vì sao địa chỉ không đổi lâu ngày chưa chứng minh là tĩnh?
14. Khi cấu hình và runtime khác nhau, cần xác định điều gì trước?
15. Nếu thiếu default route IPv6 nhưng có địa chỉ global, nên điều tra RA hay chỉ bật DHCPv6?
16. Có cần default gateway để hai host cùng link giao tiếp theo thiết kế đơn giản không?
17. Preferred lifetime hết có đồng nghĩa valid lifetime đã hết không?
18. Vì sao một IP đúng nhưng prefix sai vẫn làm hỏng kết nối?

### Đáp án ngắn

1. Không; client vẫn dùng DHCP, reservation do server quản lý.
2. Không; route/gateway là phần riêng.
3. Không; phải đọc option, override và resolver runtime.
4. Thông tin prefix/quảng bá phù hợp và thông tin/cơ chế tạo địa chỉ cục bộ.
5. Không; default router thông thường được học qua RA hoặc cấu hình route thích hợp.
6. Có thể, qua tùy chọn DNS RA nếu mạng/client hỗ trợ.
7. Không; chỉ là chính sách chấp nhận, chưa chứng minh RA đã tới và được áp dụng.
8. Không; link-local chỉ có phạm vi cùng link.
9. Có thể do SLAAC ổn định, temporary privacy, DHCPv6, static hoặc nhiều prefix.
10. Vì route cụ thể, policy, source và các thuộc tính có thể thay đổi quyết định.
11. Hỗ trợ nhận diện nguồn cài route là DHCP trong trạng thái đó; chưa mô tả mọi địa chỉ/option hay sức khỏe server.
12. Vì có thể xung đột với lease/client khác hoặc thiết bị chưa phản hồi.
13. Có thể là reservation hoặc lease được giữ/gia hạn.
14. Chủ sở hữu cấu hình, thời điểm áp dụng và nguồn thay đổi.
15. Điều tra RA/Router Lifetime/chính sách chấp nhận và route; không giả định DHCPv6 tự thêm gateway.
16. Không bắt buộc; route cùng link phù hợp có thể đủ.
17. Không; là hai thời hạn có vai trò khác nhau.
18. Vì prefix ảnh hưởng cách xác định route/link và next hop.

## 20. Mẫu báo cáo và thói quen vận hành

Một báo cáo ngắn nên giữ các trường sau:

```text
Thời điểm/host/ngữ cảnh:
Interface và backend:

IPv4:
  Địa chỉ/prefix:
  Nguồn dự kiến và bằng chứng:
  Default route/source/metric:

IPv6:
  Địa chỉ/prefix/lifetime/trạng thái:
  RA/SLAAC/DHCPv6/static:
  Default route và bằng chứng về router:

DNS:
  Resolver/link/domain:
  Nguồn thông tin được xác nhận:

Cấu hình so với runtime:
Điều đã xác nhận:
Điều chưa xác định:
Dữ liệu cần bổ sung:
Thay đổi được đề xuất:
Cách kiểm chứng sau thay đổi:
```

Bốn câu hỏi cần trả lời trước khi kết luận:

1. Địa chỉ này được ai cấp hoặc tạo?
2. Địa chỉ còn hợp lệ và được ưu tiên dùng không?
3. Route tới đích cụ thể chọn interface/source/gateway nào?
4. DNS được lấy từ đâu và có thuộc cùng thiết kế không?

Khi sửa Netplan hoặc profile mạng thật, giữ bản sao, xác định đường khôi phục và chọn thời điểm phù hợp. Với phiên SSH, áp dụng cấu hình có thể làm mất kết nối; dùng công cụ thử/khôi phục theo phiên bản và quy trình của môi trường.

Địa chỉ tĩnh, DHCP, SLAAC và default gateway không phải bốn nhãn loại trừ. Một cấu hình vận hành tốt là cấu hình mà nguồn địa chỉ, route, DNS, lifetime và chủ sở hữu quản lý đều được xác định, có thể kiểm tra và khôi phục.
