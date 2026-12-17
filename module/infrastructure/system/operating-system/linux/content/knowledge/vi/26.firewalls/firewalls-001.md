# Netfilter, nftables và quan hệ với các công cụ quản lý tường lửa

Một máy Ubuntu có thể đồng thời có các lệnh `nft`, `iptables`, `ufw` và một dịch vụ tạo rule cho container. Điều đó không có nghĩa có bốn tường lửa hoàn toàn độc lập. Một số công cụ cùng ghi vào một backend, một số quản lý phần khác của đường đi gói tin, và một số chỉ hiển thị phần rule do chính nó sở hữu.

Muốn quản trị đúng, cần xác định ba điều: gói tin đi qua đâu trong network stack, rule thực tế nằm ở cơ chế nào của nhân và công cụ nào chịu trách nhiệm tạo lại rule. Bài học xây dựng mô hình đó trước khi giới thiệu thao tác nftables.

Nội dung thuộc chương tường lửa của quản trị Linux, lấy Ubuntu làm môi trường thực hành. Những lệnh thay đổi rule trong bài chỉ dùng trong lab network namespace riêng trên máy thực hành được phép. Phần quan sát máy hiện tại không yêu cầu bật, tắt hay reset firewall.

Sau bài này, người học có thể:

- Phân biệt Netfilter, nf_tables, công cụ `nft` và các frontend quản lý chính sách.
- Theo dõi các đường INPUT, OUTPUT và FORWARD ở mức khái niệm, kể cả tác động của NAT.
- Đọc family, table, chain, hook, priority, rule và verdict của một ruleset nftables.
- Giải thích vì sao một rule accept chưa chắc là kết luận cuối cùng cho toàn đường đi.
- Nhận diện iptables-nft và iptables-legacy mà không tự thay backend.
- Xác định giới hạn của output UFW, firewalld và các công cụ tạo rule cho container.
- Thực hiện lab nhỏ, đối chiếu listener, counter và kết nối mới để kiểm chứng chính sách.

Các địa chỉ `192.0.2.0/24` và tên tài nguyên `nf-client`, `nf-server` trong bài phục vụ lab. Không dùng chúng để thay cấu hình mạng hiện có hoặc nối vào mạng thật.

## 1. Tường lửa là chính sách được thực thi trên đường đi dữ liệu

### Chính sách trước, câu lệnh sau

Một yêu cầu rõ có thể là: “Cho máy quản trị trong subnet được cấp kết nối TCP tới dịch vụ SSH của host; từ chối kết nối mới khác vào host; vẫn cho phép lưu lượng trả lời những kết nối được phép”.

Câu này chứa nhiều dữ kiện: nguồn, đích, giao thức, chiều lưu lượng, dịch vụ và trạng thái kết nối. “Mở port 22” chưa diễn tả đủ nếu máy có nhiều interface, IPv4/IPv6, container và nhiều vùng tin cậy.

Trước khi viết rule, ghi một bảng:

| Thuộc tính | Câu hỏi |
|---|---|
| Điểm thực thi | Host, router, namespace hay firewall bên ngoài? |
| Nguồn | IP/subnet/interface nào thực sự được thấy tại đó? |
| Đích | Dịch vụ local hay một máy/container phía sau? |
| Giao thức | TCP, UDP, ICMP hay giao thức khác? |
| Chiều | Tới host, do host phát ra hay đi xuyên qua host? |
| Trạng thái | Kết nối mới, dữ liệu trả lời hay lưu lượng liên quan? |
| Ngoại lệ vận hành | DNS, thời gian, giám sát, quản trị, IPv6? |
| Chủ sở hữu | Công cụ hoặc dịch vụ nào duy trì rule này? |

Bảng chính sách giúp giải thích mục đích của rule và xây phép thử. Không chọn một mẫu “deny all” rồi tìm cách cứu từng dịch vụ đang hỏng.

### Firewall không khởi động ứng dụng

Cho phép TCP port 443 không làm web server xuất hiện. Muốn client nhận được phản hồi còn cần route đúng, địa chỉ phù hợp, tiến trình listen, ứng dụng hoạt động và đường trả lời hợp lệ.

Ngược lại, thấy tiến trình listen không chứng minh dịch vụ được truy cập từ mọi nơi. Nó có thể chỉ bind loopback hoặc bị chặn ở một lớp khác.

Một kết luận vận hành cần tách:

- Có listener ở đúng namespace và địa chỉ.
- Gói đi tới được điểm thực thi.
- Chính sách ở các điểm liên quan cho phép đường đó.
- Ứng dụng đáp ứng đúng yêu cầu.

### Không chỉ có firewall trên host

Một kết nối tới VM cloud có thể đi qua security group, ACL mạng, router, NAT, firewall host và proxy trước khi vào ứng dụng. Rule host accept không ghi đè drop ở firewall mạng.

Tương tự, firewall host không thay xác thực người dùng, TLS, quyền filesystem hay cập nhật phần mềm. Nó giới hạn một tập đường mạng, không chứng nhận mọi gói được cho qua là nội dung hợp pháp.

## 2. Phân biệt Netfilter, nftables và công cụ quản lý

### Netfilter là hạ tầng trong nhân

Netfilter cung cấp các điểm móc trong network stack của Linux để các thành phần xử lý gói đăng ký hoạt động. Lọc gói, theo dõi kết nối, NAT và một số thao tác phân loại/biến đổi gói liên quan đến hệ sinh thái này.

Netfilter không phải một daemon mà người quản trị luôn bật/tắt bằng một lệnh dịch vụ duy nhất. Khi một chương trình userspace ghi rule vào nhân rồi thoát, rule có thể tiếp tục được thực thi mà không cần chương trình đó chạy thường trực. [Giới thiệu của dự án Netfilter](https://netfilter.org/).

### nftables và nf_tables

nftables là framework quản lý/phân loại gói của hệ sinh thái Netfilter. Phần subsystem trong nhân có tên `nf_tables`. Lệnh `nft` ở userspace là giao diện để khai báo, xem và thay đổi đối tượng của framework đó.

Khi nói “dùng nftables”, cần phân biệt đang nói về backend trong nhân, cú pháp ruleset hay chương trình `nft`. Một công cụ khác có thể sử dụng backend nf_tables mà người dùng không viết cú pháp nft trực tiếp.

### iptables là tên có lịch sử và nhiều backend

Cú pháp iptables quen thuộc có các chain như `INPUT`, `FORWARD`, `OUTPUT` và các match/target. Trên hệ thống hiện đại, lệnh tên `iptables` có thể là frontend dùng nf_tables; trên hệ khác nó dùng backend legacy.

Vì thế thấy một script chạy `iptables` chưa đủ kết luận máy đang dùng cơ chế legacy. Xem phiên bản và backend thực tế như phần 7.

### UFW và firewalld là lớp quản lý

UFW cung cấp cú pháp thuận tiện để mô tả chính sách host. firewalld tổ chức chính sách theo zone, service và các đối tượng liên quan. Chúng tạo và duy trì rule cấp thấp theo backend và cấu hình của phiên bản đang cài.

Công cụ quản lý còn chịu trách nhiệm về cấu hình lưu trên đĩa, reload và trạng thái mong muốn. Một lần sửa rule trực tiếp ở nhân có thể không được ghi lại trong cấu hình của công cụ đó.

### Sơ đồ các lớp

```mermaid
flowchart TD
    A["Chính sách: ai được truy cập dịch vụ nào"] --> B["Công cụ quản lý: UFW, firewalld, hệ thống tự động"]
    A --> C["Quản trị trực tiếp bằng nft"]
    A --> D["Cú pháp iptables"]
    B --> E["Backend theo công cụ và phiên bản"]
    D --> F["iptables-nft"]
    D --> G["iptables-legacy"]
    C --> H["nf_tables trong nhân"]
    F --> H
    E --> H
    E --> I["Backend khác được hỗ trợ"]
    G --> J["Cơ chế xtables legacy trong nhân"]
    H --> K["Các điểm xử lý Netfilter trên đường gói"]
    J --> K
```

Sơ đồ thể hiện quan hệ, không khẳng định mọi frontend luôn hỗ trợ mọi backend. Cần kiểm kê hệ thống thật thay vì suy từ bản phân phối hoặc tên lệnh.

### Hai mặt của quản trị

Mặt điều khiển là nơi bạn khai báo/thay đổi chính sách: file cấu hình, CLI, API, daemon. Mặt dữ liệu là nơi gói được xử lý bằng trạng thái đã nạp vào nhân.

Một file được sửa nhưng chưa được nạp có thể không ảnh hưởng gói. Một rule runtime hoạt động nhưng chưa lưu theo cơ chế đúng có thể mất sau reload hoặc reboot. Đây là hai loại sai lệch khác nhau.

## 3. Đường đi gói tin quyết định hook cần xét

### Ba trường hợp IP cơ bản

Giản lược cho lưu lượng IPv4/IPv6 thông thường:

```text
Gói từ interface vào
        |
    prerouting
        |
    quyết định route
       / \
  đích local  chuyển tiếp
      |           |
    input       forward
      |           |
  ứng dụng    postrouting
                  |
              interface ra

Ứng dụng local
      |
    output
      |
  xử lý route/đường ra
      |
  postrouting
      |
  interface ra
```

Đây là mô hình học đường IP, không phải toàn bộ mọi nhánh kernel. Bridge, ingress, tunnel, IPsec, policy routing, local loopback và offload có thể làm phân tích chi tiết hơn.

Các hook không phải tên ứng dụng. Một chain được đặt tên `input` nhưng không gắn hook và không được gọi không tự nhiên nhận mọi gói vào.

### Kết nối tới host

Client bên ngoài kết nối SSH tới địa chỉ của chính host thường đi vào đường input sau quyết định route. Rule lọc host incoming cần xét ở đường này.

Gói trả lời do sshd trên host tạo đi đường output rồi postrouting. “Kết nối vào” không có nghĩa mọi packet của phiên đều là input; chiều trả lời là một packet khác.

### Kết nối do host tạo

Một process local tải cập nhật sẽ tạo lưu lượng đi output. Phản hồi từ server đi vào input của host, thường được nhận diện bằng connection tracking.

Nếu chỉ mở destination port 443 ở input để sửa một ứng dụng local không tải HTTPS được, bạn có thể đang sửa sai chiều. Xác định packet đang được xét có nguồn/đích gì tại hook đó.

### Máy chuyển tiếp

Khi Linux định tuyến giữa hai mạng, packet đi qua forward nếu đích sau xử lý route không phải socket local. Rule input cho host không tự thay chính sách forward.

Cho phép forward cũng không tự bật IP forwarding, thêm route hoặc NAT. Những thành phần đó hợp tác nhưng có chức năng riêng.

### NAT có thể đổi điều packet sẽ khớp

Ví dụ một gói ban đầu tới host port công bố, sau DNAT có đích là IP container. Quyết định route sau đó có thể đưa nó vào forward thay vì input.

Khi đọc rule, cần hỏi “địa chỉ và port ở thời điểm nào?”. Một điều kiện so đích trước NAT không nhất thiết khớp cùng trường sau NAT.

Không áp sơ đồ host đơn giản cho mọi lưu lượng container. Vẽ lại đường từ interface vào, bước biến đổi và namespace cuối trước khi chọn chain cần kiểm.

### INPUT không có nghĩa “mọi thứ từ Internet”

Tên hook mô tả quan hệ với network stack tại điểm xét. Packet từ một VM lân cận, VPN hoặc loopback đều có thể là lưu lượng local delivery theo đường phù hợp.

Nguồn Internet hay nội bộ là phân loại tin cậy cần thêm điều kiện địa chỉ/interface và kiến trúc. Không suy mức tin cậy chỉ từ tên hook.


## 4. Đọc một ruleset nftables từ ngoài vào trong

Một rule không đứng riêng. Cần biết family, table và chain chứa nó; nếu là base chain còn cần hook, priority, type và policy.

### Family

| Family | Phạm vi cơ bản |
|---|---|
| `ip` | IPv4 |
| `ip6` | IPv6 |
| `inet` | Cùng một cấu trúc ruleset cho IPv4 và IPv6 |
| `arp` | ARP |
| `bridge` | Lưu lượng ở lớp bridge |
| `netdev` | Xử lý gắn với thiết bị ở các hook được hỗ trợ |

Family `inet` giúp dùng một số rule chung như TCP port hoặc conntrack cho cả hai họ IP. Tuy nhiên `ip saddr` vẫn là điều kiện IPv4; muốn giới hạn nguồn IPv6 cần điều kiện phù hợp như `ip6 saddr`.

Tạo table inet không có nghĩa toàn bộ chính sách dual-stack đã đúng. Còn cần xét địa chỉ, ICMPv6, neighbor discovery, DHCP và các phụ thuộc thực tế.

Đối tượng cùng tên ở family khác là đối tượng khác. `table ip filter` và `table inet filter` không phải cùng một table.

### Table

Table là nơi nhóm các chain, set, map và đối tượng liên quan. Tên table có thể do người quản trị hoặc phần mềm chọn, không có ý nghĩa xử lý tự động chỉ vì tên là `filter` hoặc `nat`.

Một table tên `filter` không chứng minh mọi chain trong đó đều được gắn vào đường gói. Một table tên `my_policy` vẫn có thể chứa base chain lọc thật.

Không đọc thứ tự table xuất hiện trong output như thứ tự packet đi qua. Hook và priority mới là dữ kiện điều phối các base chain.

### Base chain

Ví dụ khai báo để đọc, chưa nạp vào host:

```nft
table inet lesson_example {
    chain observe_input {
        type filter hook input priority filter; policy accept;
        tcp dport 8443 counter
    }
}
```

Trong ví dụ:

- `inet` là family.
- `lesson_example` là table.
- `observe_input` là tên chain.
- `type filter` mô tả kiểu chain.
- `hook input` gắn chain vào đường local delivery.
- `priority filter` là mức ưu tiên symbolic được công cụ hiểu; thường tương ứng 0.
- `policy accept` là chính sách khi xử lý base chain kết thúc mà không có quyết định khác.
- Rule TCP port 8443 chỉ đếm; nó chưa có verdict cho phép hoặc từ chối riêng.

Đây là chain quan sát có policy accept, không phải cấu hình bảo vệ host hoàn chỉnh.

### Regular chain

Một chain thông thường không khai báo hook. Nó được xử lý khi base chain hoặc chain khác gọi qua `jump`/`goto`.

Ví dụ một đoạn khái niệm:

```nft
chain admin_access {
    ip saddr 192.0.2.0/24 tcp dport 22 counter accept
    return
}
```

Nếu không có luồng nào gọi `admin_access`, nó không tự lọc SSH. Việc tồn tại một rule trong output không chứng minh gói có đường đi tới rule đó.

`jump` lưu chỗ quay lại; khi regular chain return, việc xử lý tiếp tục ở vị trí gọi phù hợp. `goto` có mô hình quay về khác; khi mới học, dùng sơ đồ điều khiển thay vì coi chúng đồng nghĩa.

### Rule: điều kiện và hành động

Ví dụ:

```nft
ip saddr 192.0.2.0/24 tcp dport 22 counter accept
```

Cần khớp địa chỉ nguồn IPv4 và TCP destination port trước khi đếm và accept ở rule này. Port 22 chỉ là số; nó không kiểm tra tiến trình thực sự là SSH hay payload có hợp pháp.

Các biểu thức được đánh giá theo trình tự. `counter tcp dport 22 accept` đặt counter trước điều kiện port nên số đếm có thể khác `tcp dport 22 counter accept`. Khi diễn giải counter, xem vị trí của nó trong rule.

Counter cũng không tự được thêm vào mọi rule nftables. Một rule không hiển thị số đếm không có nghĩa chưa từng xử lý gói.

### Set và map

Một anonymous set giúp nhóm nhiều giá trị:

```nft
tcp dport { 22, 443 } counter accept
```

Named set có định nghĩa riêng và có thể cập nhật phần tử theo quyền/cơ chế hỗ trợ. Với subnet IPv4, ví dụ khái niệm:

```nft
set admin_nets4 {
    type ipv4_addr
    flags interval
    elements = { 192.0.2.0/24 }
}
```

Rule sử dụng `ip saddr @admin_nets4` tham chiếu set đó. Nó không tự theo dõi một hostname DNS như danh sách IP sống nếu không có cơ chế cập nhật riêng.

Map ánh xạ một tập giá trị sang giá trị hoặc quyết định khác theo kiểu được hỗ trợ. Bài này ưu tiên đọc chain/rule; không cần sử dụng map để hiểu chính sách cơ bản.

Không đưa cấu trúc chưa được phiên bản/kernel hỗ trợ vào ruleset production chỉ vì ví dụ upstream có. Kiểm tra bằng man page cục bộ và phép nạp có kiểm soát. [Cú pháp nft và các loại đối tượng](https://netfilter.org/projects/nftables/manpage.html).

## 5. Thứ tự và verdict: accept chưa chắc kết thúc toàn đường đi

### Trong một chain

Nếu một packet không khớp điều kiện rule, xử lý chuyển tiếp theo cấu trúc chain. Nếu khớp một verdict terminal như accept/drop, phần còn lại của chain đó không được xét theo cách “cộng dồn mọi rule”.

Ví dụ khái niệm trong cùng chain:

```nft
tcp dport 22 accept
ip saddr 192.0.2.50 tcp dport 22 drop
```

Packet IPv4 từ `192.0.2.50` tới TCP 22 đã accept ở rule đầu thì không tới rule drop sau đó trong cùng lượt xử lý chain. Đặt điều kiện cụ thể đúng chỗ và kiểm tra luồng điều khiển trước khi kết luận rule cấm có hiệu lực.

Không tổng quát hóa ví dụ này thành “rule allow luôn thắng deny”. Thứ tự, jump và base chain khác có thể làm kết quả khác.

### Giữa các base chain trên cùng hook

Linux có thể có nhiều base chain cùng gắn input hoặc forward. Priority thấp hơn về giá trị số được xét trước priority cao hơn. Không dựa vào thứ tự tạo hoặc tên table.

Nếu hai chain có cùng priority, không dùng thứ tự không được bảo đảm đó làm nền cho chính sách. Chọn priority có chủ đích trong thiết kế phối hợp được quản lý.

Một verdict accept kết thúc đánh giá base chain hiện tại; packet vẫn có thể được các base chain tiếp theo hoặc hook sau từ chối. Một drop thì không thể được một accept ở chain sau “cứu lại”.

Vì vậy, thêm một table riêng chứa accept rộng không phải cách bảo đảm ghi đè mọi firewall khác. Nếu một chain khác drop, kết nối vẫn có thể hỏng. Và việc một chain policy accept không làm toàn host trở thành “cho phép tất cả” nếu còn chain khác. [Quy tắc đánh giá toàn ruleset](https://netfilter.org/projects/nftables/manpage.html#lbAL).

### Default policy

Policy của base chain áp dụng khi luồng xử lý kết thúc theo điều kiện tương ứng mà chưa có verdict khác. Với policy drop, cần các đường accept đủ cho những lưu lượng hợp pháp tại chính chain đó.

Một regular chain không có vai trò policy mặc định giống base chain. Khi đi hết regular chain được gọi bằng jump, nó return về luồng gọi.

Rule `counter` cuối chain có thể đếm packet còn lại rồi để policy quyết định. Đừng gọi nó là rule accept chỉ vì không thấy chữ drop trong chính dòng đó.

### Drop và reject

Drop loại packet mà không gửi thông báo từ chối theo cơ chế reject. Reject có thể gửi phản hồi phù hợp với giao thức/kiểu reject được chọn.

Timeout phía client có thể phù hợp với drop, nhưng không chứng minh đã bị firewall drop: mất route, mất phản hồi hoặc peer không hoạt động cũng có thể tạo timeout.

Connection refused thường liên quan TCP RST hoặc cơ chế reject tương ứng, nhưng cũng không đủ để xác định chính xác rule đã xử lý. Dùng counter/trace và trạng thái listener để bổ sung bằng chứng.

### Priority còn liên quan chức năng khác

Conntrack, DNAT, filtering và SNAT có thứ tự chức năng trong network stack. Chọn một con số priority tùy ý có thể khiến rule xét packet trước khi trạng thái hoặc địa chỉ bạn muốn dùng tồn tại.

Không ghi nhớ “0 là đầu tiên” cho mọi hook. Số âm có thể chạy sớm hơn; một chain filter priority 0 không phải toàn bộ mọi xử lý trước đó.

Khi cần phối hợp với manager/container runtime, xem các hook và priority mà chúng tạo. Đổi một priority để làm một ca test đi qua có thể làm logic NAT/tracking khác sai.

## 6. Connection tracking và NAT liên hệ thế nào?

### Stateful khác kiểm từng packet độc lập

Connection tracking theo dõi các luồng để gắn thông tin trạng thái cho packet. Nhờ đó policy có thể cho phép kết nối mới theo điều kiện, đồng thời nhận diện dữ liệu trả lời mà không mở một dải port phản hồi quá rộng.

Các state thường gặp:

| State | Cách hiểu phục vụ đọc rule |
|---|---|
| `new` | Luồng được xem là mới theo tracking; không đồng nghĩa riêng TCP SYN |
| `established` | Packet thuộc luồng đã có thông tin hai chiều phù hợp |
| `related` | Có quan hệ được tracking nhận diện với luồng khác |
| `invalid` | Không phân loại hợp lệ theo trạng thái tracking hiện tại |
| `untracked` | Được xử lý không theo connection tracking theo thiết kế tương ứng |

UDP không có bắt tay TCP nhưng vẫn có thể được conntrack theo dõi. `new` không phải nhãn “người dùng mới đăng nhập”; `established` không chứng minh ứng dụng đã xác thực đúng.

Rule quen thuộc:

```nft
ct state established,related accept
```

Nó chỉ là một thành phần chính sách. Việc cho phép kết nối mới, lựa chọn chiều và giới hạn các luồng được tracking vẫn cần thiết.

### Related cần quan hệ được nhận diện

Một số ICMP error có thể liên quan tới luồng hiện có. Một số giao thức cần helper để nhận diện quan hệ phức tạp, nhưng không vì vậy mà bật helper rộng hoặc mọi tính năng cũ cho tất cả dịch vụ.

Không coi related là mọi port do cùng một user sử dụng. Đây là trạng thái kỹ thuật của tracking, không phải quan hệ nghiệp vụ.

### Conntrack state khác state socket

`ss` xem socket/process của namespace đang xét. Công cụ `conntrack` xem bảng theo dõi luồng của Netfilter. Một router có conntrack entries cho lưu lượng đi qua dù không có listener ứng dụng tại port đích.

Ngược lại, có listener không tạo sẵn một entry established cho mọi client. Hai loại dữ liệu bổ sung cho nhau.

Có thể đọc một tập hẹp nếu công cụ được cài và có quyền:

```bash
sudo conntrack -L -p tcp
```

Lệnh này có thể hiển thị địa chỉ nội bộ và nhiều kết nối; trong vận hành nên thêm filter thích hợp và bảo vệ log. Bài không yêu cầu flush hay xóa conntrack để chẩn đoán. [Chức năng của conntrack-tools](https://netfilter.org/projects/conntrack-tools/conntrack-manpage.html).

### NAT là biến đổi, không phải authorization

DNAT đổi đích; SNAT/masquerade đổi nguồn theo cấu hình. Chúng phục vụ định tuyến/công bố/chia sẻ địa chỉ nhưng không tự chứng minh nguồn có quyền truy cập ứng dụng.

Với stateful NAT, quyết định mapping thường được thiết lập khi luồng mới đi qua; các packet tiếp theo sử dụng trạng thái đã tạo. Counter của một rule NAT vì thế không nhất thiết tăng cho mọi packet của cả phiên như một rule filter.

Đổi rule NAT không tự khiến mọi luồng cũ dùng mapping mới. Một phép thử cần kết nối mới và cách nhận diện luồng, không phải chỉ refresh một trang đang tái sử dụng kết nối.

### Không xóa state toàn máy để thử lại

Flush conntrack có thể làm ảnh hưởng NAT và các phiên khác. Nó không phải thao tác vệ sinh bắt buộc sau mỗi thay đổi rule.

Với bài này, tạo kết nối TCP mới trong namespace lab và quan sát counter đủ để học luồng chính. Nếu công việc thật cần xử lý một state cụ thể, phải xác định đúng tuple, phạm vi và tác động trước khi làm.

### Tài nguyên có giới hạn

Bảng tracking sử dụng bộ nhớ và có giới hạn. Khi điều tra lỗi dưới tải, cần xem số entry, dấu hiệu đầy bảng và timeout phù hợp thay vì thêm accept rộng hơn.

Không tự tăng giá trị sysctl theo một con số trên Internet. Hiểu workload, tài nguyên và phạm vi namespace của tham số trước khi điều chỉnh. [Các tham số conntrack trong tài liệu kernel](https://docs.kernel.org/networking/nf_conntrack-sysctl.html).


## 7. iptables-nft và iptables-legacy: kiểm tra trước khi kết luận

### Cùng cú pháp không có nghĩa cùng backend

Một script có lệnh:

```text
iptables -A INPUT -p tcp --dport 22 -j ACCEPT
```

chỉ cho biết cú pháp mà script gọi. Backend phụ thuộc binary/alternative thực tế. Đây là ví dụ để đọc, không yêu cầu chạy lệnh thêm rule trên host.

Kiểm tra không đổi backend:

```bash
iptables --version
ip6tables --version
command -v iptables
readlink -f "$(command -v iptables)"
```

Chỉ chạy `readlink` sau khi đã thấy công cụ tồn tại; nếu `command -v` không trả đường, ghi “chưa cài” thay vì đưa chuỗi rỗng vào lệnh.

Output version có thể ghi `(nf_tables)` hoặc `(legacy)`. Với hệ dùng Debian alternatives, có thể xem cấu hình lựa chọn:

```bash
update-alternatives --display iptables
update-alternatives --display ip6tables
```

Nếu công cụ không tồn tại hoặc tên alternative khác, đây là dữ kiện của môi trường, không phải lý do tự cài/chuyển backend trong bài quan sát.

### iptables-nft

Frontend này nhận cú pháp iptables nhưng dùng API nf_tables. Các rule nó tạo có thể xuất hiện khi xem `nft list ruleset`.

Tuy nhiên biểu diễn có thể gồm thành phần compatibility hoặc mang cấu trúc do frontend quản lý. Không chỉnh trực tiếp bằng nft vào một chain do iptables-nft hoặc manager sở hữu chỉ vì nhìn thấy nó.

Một thay đổi theo cú pháp khác có thể làm công cụ gốc không hiểu hoặc không duy trì được trạng thái mong muốn. Chọn một đường quản lý chính cho vùng rule, còn công cụ khác dùng để quan sát khi phù hợp. [Cơ chế xtables-nft](https://manpages.ubuntu.com/manpages/noble/man8/xtables-nft.8.html).

### iptables-legacy

Backend legacy có trạng thái riêng với nf_tables. `nft list ruleset` không phải công cụ liệt kê đầy đủ rule legacy.

Nếu cả legacy và nftables đều có rule, một packet có thể chịu chính sách ở nhiều cơ chế liên quan. Không kết luận “nft rỗng nghĩa là host không lọc” khi chưa kiểm kê legacy, manager và các lớp khác.

Trên máy đã được phép kiểm tra backend legacy, các lệnh save/list tương ứng giúp đọc trạng thái. Chúng không phải chỉ dẫn bật legacy:

```bash
sudo iptables-legacy-save
sudo ip6tables-legacy-save
```

Tương tự, các công cụ `iptables-nft-save` và `ip6tables-nft-save` đọc view thuộc backend đó nếu được cài. Việc một binary chưa có không chứng minh chắc backend kia đang có rule.

Một số lệnh frontend compatibility khi liệt kê có thể khởi tạo cấu trúc trống trên một hệ hoàn toàn mới theo cách triển khai. Vì vậy đừng coi mọi CLI mang nghĩa “list” là tuyệt đối không tạo đối tượng trong mọi phiên bản. Khi chỉ học kiến trúc, không cần gọi hàng loạt frontend trên host.

### Không đổi alternative để “sửa firewall” tức thì

Chuyển symlink lựa chọn backend thay đường mà lệnh sau này đọc/ghi. Nó không tự chuyển đổi chính sách, xóa state cũ, giải quyết các dịch vụ đang quản lý rule hoặc kiểm chứng tương đương.

Một migration cần kế hoạch riêng: inventory IPv4/IPv6, NAT, tracking, owner, cấu hình bền vững, thứ tự boot, test và rollback. Không dùng `update-alternatives --set` trong bài này.

### Dịch cú pháp không phải chứng minh hành vi tương đương

Công cụ translate có thể giúp xem một rule iptables được biểu diễn bằng nft như thế nào. Nhưng ruleset hoàn chỉnh còn có module, chain, priority, NAT và phụ thuộc dịch vụ.

Không nhập output dịch vào một máy đang có manager rồi gọi là hoàn tất migration. Việc đọc được cú pháp không thay thế kiểm thử đường kết nối và khả năng phục hồi.

## 8. Quan hệ với UFW, firewalld và các dịch vụ tạo rule

### UFW

UFW là lớp quản lý firewall quen thuộc trên Ubuntu. Lệnh như `ufw allow` mô tả ý định đơn giản hơn các đối tượng thấp hơn, còn trạng thái runtime được triển khai qua cơ chế mà phiên bản UFW/hệ thống sử dụng.

Quan sát khi UFW được cài:

```bash
sudo ufw status verbose
sudo ufw status numbered
```

`inactive` nghĩa UFW không đang áp chính sách theo trạng thái nó báo; không chứng minh toàn bộ Netfilter hoặc mọi firewall khác đều trống. `status` cũng không phải một audit đầy đủ của mọi rule trên máy.

Khi cần hiểu view UFW chi tiết hơn, đọc `man ufw` và các báo cáo như `ufw show raw` trên phiên bản hỗ trợ. Không bật, reload hoặc reset chỉ để có output đẹp.

UFW có chính sách incoming/outgoing/routed riêng. Một rule host incoming không đồng nghĩa cho phép/chặn mọi đường forward. Cấu hình IPv6 và profile ứng dụng cũng cần được xem trong ngữ cảnh thật. [Mô hình và lệnh UFW](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html).

### firewalld

firewalld tổ chức theo zone, interface/source, service và policy. Câu “đã mở ssh” thiếu zone hiệu lực và đường lưu lượng.

Một số lệnh quan sát, chỉ khi hệ đã dùng firewalld:

```bash
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --get-default-zone
sudo firewall-cmd --list-all-zones
```

Nếu daemon không chạy, ghi nhận trạng thái; không start nó trên host đang dùng UFW hoặc quản trị nft trực tiếp chỉ để thử.

firewalld phân biệt runtime với permanent. Một thay đổi chỉ runtime có thể mất khi reload/restart; thay đổi permanent có thể chưa áp vào runtime cho tới bước tương ứng. Việc lưu khác với việc đang chạy. [Khái niệm zone và cấu hình runtime/permanent](https://firewalld.org/documentation/concepts.html).

Backend của firewalld phụ thuộc phiên bản và cấu hình. Tài liệu hiện hành mô tả backend nftables và các giới hạn/khác biệt liên quan; đọc đúng bản cài thay vì dùng quy tắc “firewalld luôn bằng iptables”. [Cấu hình backend firewalld](https://firewalld.org/documentation/man-pages/firewalld.conf.html).

### nftables.service không phải “công tắc nhân”

Dịch vụ mang tên nftables thường dùng để nạp ruleset theo file và vòng đời của unit do bản phân phối cung cấp. Lệnh `nft` có thể dùng trực tiếp mà không cần daemon này luôn chạy.

Thấy unit `inactive` chưa đủ kết luận không có ruleset runtime. Unit có thể là oneshot, do công cụ khác ghi rule hoặc được nạp theo cơ chế khác. Cần đọc trạng thái runtime và quy trình owner.

Cũng không tự enable nftables.service trên một máy mà UFW/firewalld/container runtime đang quản lý trước khi xác định file nạp và tác động. Một file chứa `flush ruleset` có thể làm mất rule của những owner khác.

### Docker và port công bố

Docker có thể tạo rule cho network bridge, NAT và công bố port. Backend và cách tích hợp tùy phiên bản/cấu hình. Không xóa các chain do Docker tạo để “làm gọn” firewall.

Một port container được publish có thể đi qua DNAT/forward, khác với một process bind trực tiếp trên host. Vì vậy policy input đơn giản của host có thể không chặn đường này theo cách người mới dự đoán.

Tài liệu Docker nêu các tương tác với UFW và backend firewall. Dùng nó như tín hiệu cần phân tích đường packet, không khái quát rằng mọi loại container/network đều có cùng đường. [Docker và packet filtering](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

Không tắt việc Docker tạo rule mà chưa có thiết kế thay thế; điều đó có thể phá NAT/isolation hoặc để lộ dịch vụ theo cách khác. Với một yêu cầu chặn container, chọn điểm tích hợp được backend đang dùng hỗ trợ và kiểm chứng từ nguồn thật.

### Những owner khác

VPN, hypervisor, libvirt, Kubernetes/CNI, hệ thống chống xâm nhập và công cụ quản trị cấu hình đều có thể thêm rule. Một số dùng nft/iptables, một số sử dụng cơ chế như eBPF ở đường khác.

Tên chain hoặc comment có thể gợi ý owner nhưng không phải bằng chứng tuyệt đối. Kết hợp trạng thái dịch vụ, cấu hình được quản lý và nhật ký thay đổi theo quyền được cấp.

Không xóa một table chỉ vì không biết tên. Điều chưa hiểu là mục cần inventory, không phải dữ liệu thừa mặc định.

### Một phạm vi cần một owner chính

Có thể thiết kế nhiều hệ cùng tồn tại với ranh giới và priority rõ. Điều nguy hiểm là nhiều nguồn cùng cho rằng mình sở hữu toàn bộ ruleset hoặc cùng chain mà không phối hợp.

Ví dụ: UFW duy trì policy host, runtime container duy trì rule network của nó, còn automation thêm một rule trực tiếp không lưu vào đâu. Sau reload, rule trực tiếp biến mất hoặc thứ tự thay đổi, làm hành vi khác hôm trước.

Trong công việc thật, ghi ai là nguồn chân lý cho từng vùng: cấu hình UFW, firewalld, file nft, controller hay công cụ khác. Thay đổi ở đúng nguồn đó, quan sát runtime để xác minh.

## 9. Kiểm kê host trước khi thay đổi

### Bước đầu không sửa chính sách

Trên máy được phép quản trị:

```bash
hostname
uname -r
nft --version
ip -br address
ip route
ip -6 route
ss -lntup
```

Thông tin process của mọi user có thể cần quyền phù hợp. Không gửi nguyên output nếu nó lộ địa chỉ/dịch vụ nội bộ không cần cho bài.

Các lệnh này trả lời phiên bản và bối cảnh, chưa trả lời đầy đủ owner firewall. Ghi rõ đang ở host hay container/namespace; prompt terminal không đủ phân biệt.

### View runtime nftables

Nếu có quyền:

```bash
sudo nft list tables
sudo nft -a list ruleset
```

`-a` hiển thị handles, hữu ích để nhận diện rule trong một snapshot. Handle không phải số thứ tự ổn định vĩnh viễn cho cấu hình; sau thay đổi/reload cần đọc lại trước khi dùng cho thao tác.

Nếu báo operation not permitted, đó là lỗi quyền hoặc isolation, không phải ruleset rỗng. Nếu công cụ không cài, cũng chưa suy được nhân có/không có rule.

Một listing tại một thời điểm có thể thay đổi ngay sau đó do manager. Với hệ động, cần đối chiếu owner và thời điểm, không thao tác theo một ảnh chụp cũ.

### Trạng thái dịch vụ

Có thể quan sát từng unit liên quan:

```bash
systemctl status ufw.service --no-pager
systemctl status nftables.service --no-pager
systemctl status firewalld.service --no-pager
```

Unit không tìm thấy là một kết quả bình thường nếu chương trình chưa cài. Một status nonzero không có nghĩa toàn bộ lệnh kiểm kê thất bại.

Không suy từ “chỉ một service active” rằng chỉ có một nguồn rule. Những chương trình oneshot và container runtime có thể không nằm trong ba tên này.

### Giữ snapshot có ngữ cảnh

Nếu lưu output để review, ghi kèm hostname, network namespace, thời điểm và phiên bản. Bảo vệ tệp vì rule có thể tiết lộ topology, dải quản trị và dịch vụ nội bộ.

`nft list ruleset` có thể dùng trong một số quy trình xuất cấu hình, nhưng đừng coi mọi dump runtime là bản cấu hình bền vững lý tưởng. Nó có thể gồm counter, set động và đối tượng do dịch vụ khác tạo.

Rollback cần khôi phục đúng nguồn quản lý, không chỉ chạy lại bất kỳ output nào đã chụp. Không áp một snapshot cũ lên host đang có thay đổi hợp pháp khác.

### Những lệnh không thuộc bước kiểm kê

Các lệnh `nft flush ruleset`, `iptables -F`, `ufw reset` hoặc việc dừng một manager đều thay trạng thái. Chúng không phải bước “xem firewall có hoạt động không”.

Bài không yêu cầu chạy chúng trên host. Dùng namespace lab để học thay đổi có phạm vi.


## 10. Lab cô lập: hai network namespace

### Mục tiêu và giới hạn

Lab tạo hai network stack riêng trên một máy Ubuntu thực hành:

```text
nf-client                             nf-server
192.0.2.1/24                          192.0.2.2/24
    c0  ───────── cặp veth ─────────────  s0
                                          |
                                  listener TCP 8080
                                  listener TCP 8081
                                  table inet lesson_fw
```

Không có default route, NAT hoặc bridge nối cặp này với mạng thật. Không di chuyển card mạng vật lý của host. Những lệnh nft thay đổi trong phần lab luôn có tiền tố `ip netns exec nf-server`.

Network namespace tách thiết bị, route, socket và firewall rules theo phạm vi của nó. Nó không phải VM đầy đủ: các tiến trình vẫn dùng kernel chung và việc chạy bằng sudo vẫn có quyền đáng kể. Dùng máy lab được phép, không thử trong container thiếu quyền rồi tìm cách vượt giới hạn. [Phạm vi cô lập của network namespace](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).

Cần có `iproute2`, `nftables`, `iputils-ping` và `netcat-openbsd` phù hợp môi trường. Bài dùng cú pháp netcat OpenBSD; một biến thể `nc` khác có thể không hỗ trợ cùng cờ. Nếu thiếu công cụ hoặc quyền CAP_NET_ADMIN, dừng phần thay đổi và ghi giới hạn lab.

### Kiểm tra tên chưa thuộc tài nguyên khác

```bash
ip netns list
ip link show
```

Nếu đã có namespace `nf-client` hoặc `nf-server`, không xóa hay dùng lại. Xác minh owner và chọn một bộ tên mới nhất quán, hoặc dùng VM lab mới.

Tương tự, không dùng lại một interface host đã tồn tại mang tên `nf-c` hoặc `nf-s`. Lab không được chạy bằng cách “dọn sạch” các tên người khác đang sử dụng.

### Tạo hai namespace và một cặp veth

Chạy từng bước, dừng nếu có lỗi:

```bash
sudo ip netns add nf-client
sudo ip netns add nf-server

sudo ip link add nf-c type veth peer name nf-s
sudo ip link set nf-c netns nf-client
sudo ip link set nf-s netns nf-server

sudo ip -n nf-client link set nf-c name c0
sudo ip -n nf-server link set nf-s name s0

sudo ip -n nf-client address add 192.0.2.1/24 dev c0
sudo ip -n nf-server address add 192.0.2.2/24 dev s0

sudo ip -n nf-client link set lo up
sudo ip -n nf-server link set lo up
sudo ip -n nf-client link set c0 up
sudo ip -n nf-server link set s0 up
```

Các interface veth mới ban đầu chưa có cấu hình/ràng buộc mạng thật; hai đầu được chuyển vào namespace lab. Không thêm interface vào bridge host và không bật forwarding trên host.

Nếu một bước thất bại, kiểm kê trạng thái hiện có trước khi chạy tiếp. Không chạy lại nguyên chuỗi rồi bỏ qua thông báo “exists”; có thể đang thao tác lên tài nguyên của một lượt cũ chưa rõ nguồn.

### Kiểm tra baseline mạng

```bash
sudo ip -n nf-client -br address
sudo ip -n nf-server -br address
sudo ip -n nf-client route
sudo ip -n nf-server route

sudo ip netns exec nf-client ping -c 2 -W 1 192.0.2.2
sudo ip netns exec nf-server nft list ruleset
```

Ping cần thành công trước khi nạp policy. Ruleset namespace mới dự kiến không có table do lab chưa thêm; nếu có rule không giải thích được, dừng để tìm owner.

Một ruleset rỗng trong `nf-server` không nói gì về ruleset host. Ngược lại, `sudo nft list ruleset` không tiền tố namespace xem stack khác với lệnh lab.

### Tạo hai listener trong hai terminal riêng

Terminal A:

```bash
sudo ip netns exec nf-server nc -4 -lk 8080
```

Terminal B:

```bash
sudo ip netns exec nf-server nc -4 -lk 8081
```

Giữ cả hai đang chạy. Chúng là listener TCP để thử khả năng kết nối, không phải web server và không phục vụ dữ liệu thật.

Terminal C kiểm tra:

```bash
sudo ip netns exec nf-server ss -lnt
sudo ip netns exec nf-client nc -4 -zv -w 2 192.0.2.2 8080
sudo ip netns exec nf-client nc -4 -zv -w 2 192.0.2.2 8081
```

Cả hai phép kết nối mới cần thành công trước khi thêm rule. `-z` kiểm tra mở kết nối mà không gửi dữ liệu ứng dụng; `-w 2` đặt thời gian chờ của phép thử theo công cụ.

Nếu không có listener, lỗi sau đó không thể dùng làm bằng chứng rule chặn. `ss` phải chạy trong `nf-server` mới thấy các socket của hai tiến trình này. [Cờ listen và kết nối của netcat OpenBSD trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/nc_openbsd.1.html).

## 11. Nạp một table lab và đọc bằng chứng

### Đặt yêu cầu

Trong `nf-server`:

- Cho loopback.
- Cho dữ liệu thuộc các luồng được tracking phù hợp.
- Cho TCP 8080.
- Chủ động reject TCP 8081 để quan sát một kiểu kết quả khác timeout.
- Drop các lưu lượng IP còn lại trong phạm vi base chain này.

Đây là policy dạy học của namespace không có mạng thật. Nó chưa xử lý đầy đủ ICMPv6, DNS, DHCP, quản trị SSH và các phụ thuộc của host production. Không đưa nguyên policy lên server đang truy cập từ xa.

### Check trước khi nạp

Tại terminal C, khối sau chỉ kiểm tra, chưa áp:

```bash
sudo ip netns exec nf-server nft -c -f - <<'NFT'
table inet lesson_fw {
    chain host_input {
        type filter hook input priority 0; policy drop;

        iifname "lo" counter accept
        ct state established,related counter accept
        tcp dport 8080 counter accept
        tcp dport 8081 counter reject with tcp reset
        counter drop
    }
}
NFT
```

Dấu nháy ở `'NFT'` giữ nội dung heredoc khỏi bị Bash mở rộng biến. `-f -` đọc lệnh từ stdin. `-c` kiểm tra lệnh mà không áp thay đổi; vẫn cần bối cảnh/quyền kernel thích hợp.

Nếu check thất bại, đọc lỗi và xác định phiên bản, quyền hoặc đối tượng trùng tên. Không bỏ `-c` rồi thử nạp để “xem có được không”.

### Nạp đúng bản đã kiểm tra

Khi check thành công, dùng cùng nội dung, chỉ bỏ `-c`:

```bash
sudo ip netns exec nf-server nft -f - <<'NFT'
table inet lesson_fw {
    chain host_input {
        type filter hook input priority 0; policy drop;

        iifname "lo" counter accept
        ct state established,related counter accept
        tcp dport 8080 counter accept
        tcp dport 8081 counter reject with tcp reset
        counter drop
    }
}
NFT
```

Ngay sau đó:

```bash
sudo ip netns exec nf-server nft -a list table inet lesson_fw
```

Không chạy lại block khai báo như một cơ chế cập nhật không giới hạn. Lặp khai báo/add có thể gặp đối tượng tồn tại hoặc thêm các rule không như ý tùy lệnh; bài cần một table mới ở namespace sạch.

Không dùng `flush ruleset` để tránh lỗi tên. Nếu cần làm lại lab, xác định table của riêng bài và cách dọn phạm vi như phần cuối.

### Thử hai kết nối mới

```bash
sudo ip netns exec nf-client nc -4 -zv -w 2 192.0.2.2 8080
sudo ip netns exec nf-client nc -4 -zv -w 2 192.0.2.2 8081
sudo ip netns exec nf-server nft -a list chain inet lesson_fw host_input
```

Kỳ vọng:

| Đích | Kết quả dự kiến | Bằng chứng thêm |
|---|---|---|
| TCP 8080 | Thiết lập kết nối được | Counter rule accept tăng cho packet phù hợp |
| TCP 8081 | Bị từ chối bằng TCP reset | Counter rule reject tăng |
| Ping mới | Không được policy này cho phép | Counter cuối tăng với packet phù hợp |

Một lần TCP connect gồm nhiều packet; established rule có thể đếm những packet sau trong luồng. Không yêu cầu counter mỗi rule tăng đúng một cho mỗi lần chạy netcat.

Các packet nền như IPv6 tự phát trong namespace cũng có thể tác động counter rộng. Chỉ kết luận từ sự thay đổi có điều kiện và bộ match đang đọc, không diễn giải số đếm như số người dùng.

### Chứng minh listener vẫn còn

```bash
sudo ip netns exec nf-server ss -lnt
```

Hai listener vẫn có thể tồn tại, dù 8081 bị chặn. Đây là khác biệt giữa trạng thái ứng dụng và khả năng truy cập qua đường được thử.

Kiểm tra từ chính namespace server qua loopback không thay phép thử từ client, vì rule loopback được cho qua riêng. “Tôi curl localhost được” không chứng minh client khác vào được.

### Ping hỏng chưa kết luận mạng vật lý hỏng

Sau policy, ping có thể timeout vì ICMP không nằm trong tập allow. Baseline ping đã chứng minh route/link trước đó; rule và counter giải thích thay đổi.

Trong hệ thực, ICMP có vai trò chẩn đoán và điều khiển đường mạng, đặc biệt ICMPv6. Không lấy policy lab chặn hết ICMP làm mẫu khuyến nghị cho host.

## 12. Thử nhiều base chain: accept rồi vẫn drop

### Giữ table đầu và thêm một owner minh họa

Vẫn trong namespace lab, thêm table thứ hai ở priority 10:

```bash
sudo ip netns exec nf-server nft -c -f - <<'NFT'
table inet lesson_late {
    chain later_input {
        type filter hook input priority 10; policy accept;
        tcp dport 8080 counter drop
    }
}
NFT
```

Khi check thành công, nạp:

```bash
sudo ip netns exec nf-server nft -f - <<'NFT'
table inet lesson_late {
    chain later_input {
        type filter hook input priority 10; policy accept;
        tcp dport 8080 counter drop
    }
}
NFT
```

Table đầu vẫn accept TCP 8080 ở priority 0. Table mới xét sau và drop TCP 8080.

### Quan sát kết quả mới

```bash
sudo ip netns exec nf-client nc -4 -zv -w 2 192.0.2.2 8080

sudo ip netns exec nf-server nft list chain inet lesson_fw host_input
sudo ip netns exec nf-server nft list chain inet lesson_late later_input
```

Kết nối mới dự kiến timeout. Counter accept ở table đầu và drop ở table sau có thể đều tăng cho các SYN phù hợp.

Không có mâu thuẫn: accept ở base chain trước không bỏ qua base chain khác. `lesson_late` không cần cùng tên table/chain với rule trước để có tác động.

Với cùng một priority, không xây bài test dựa vào suy đoán thứ tự. Lab cố ý chọn 0 rồi 10 để thứ tự có thể giải thích rõ.

### Gỡ riêng phần vừa thêm

Đầu tiên xem đúng table trong đúng namespace:

```bash
sudo ip netns exec nf-server nft list table inet lesson_late
```

Chỉ khi xác nhận đó là table lab vừa tạo:

```bash
sudo ip netns exec nf-server nft delete table inet lesson_late
sudo ip netns exec nf-client nc -4 -zv -w 2 192.0.2.2 8080
```

TCP 8080 dự kiến kết nối lại được, vì table đầu vẫn cho phép và listener vẫn chạy. Không dùng lệnh xóa không có namespace prefix hoặc xóa toàn ruleset.

### Liên hệ với nhiều frontend

Lab không mô phỏng đầy đủ UFW/firewalld/Docker, nhưng thể hiện một nguyên tắc chung: hai thành phần cùng có thể tạo base chain có tác động trên một đường packet.

Khi thêm allow ở một manager mà kết nối vẫn hỏng, tìm toàn bộ đường và các chain khác trước khi kết luận rule không được nạp. Ngược lại, không sửa mọi owner đồng thời; xác định điểm thật sự ra quyết định rồi thay nguồn cấu hình phù hợp.


## 13. Counter, log, trace và giới hạn quan sát

### Counter trả lời một câu hẹp

Counter tăng cho thấy packet đã tới vị trí và khớp các điều kiện trước counter. Nó không chứng minh ứng dụng đã đọc dữ liệu, người dùng đã xác thực hoặc đường trả lời đi được.

Counter không tăng có thể vì:

- Không có packet mới trong khoảng quan sát.
- Packet bị chặn trước đó, ở hook/chain khác hoặc ngoài host.
- Sai family, IP, port, interface hoặc namespace.
- Có verdict trước vị trí đang xem.
- Lưu lượng đang dùng đường tăng tốc hoặc đường khác ngoài giả định.

Khi so sánh, ghi trước/sau và điều kiện tạo lưu lượng. Không reset counter toàn máy chỉ để có số nhỏ dễ đọc.

### Log cần có điều kiện và giới hạn

Log quá rộng có thể làm nhiễu nhật ký, tốn tài nguyên và lộ metadata. Một rule log còn có thể không ra verdict; cần đọc hành động theo sau nó.

Nếu dùng logging trong lab hoặc môi trường thật, chọn phạm vi nguồn/đích và rate limit thích hợp. Không ghi mọi packet của cả máy chỉ vì một kết nối lỗi.

Không có dòng log không chứng minh packet được allow; rule có thể không log, logging bị giới hạn hoặc packet chưa tới chỗ đó. Nhật ký là một nguồn bằng chứng, không phải bản sao đầy đủ của network stack.

### nft monitor khác nft monitor trace

`nft monitor` quan sát các sự kiện thay đổi đối tượng ruleset theo chế độ chọn. `nft monitor trace` quan sát các packet đã được bật metadata trace.

Lệnh monitor trace một mình không tự làm mọi packet được trace. Cần một rule hẹp đặt `meta nftrace set 1` trên đường phù hợp và đúng namespace. Rule đó là một thay đổi runtime phải có owner và được gỡ sau khi dùng.

Trong namespace lab, nếu muốn học trace, có thể chèn một rule chỉ cho nguồn `192.0.2.1` và TCP 8080:

```bash
sudo ip netns exec nf-server nft insert rule inet lesson_fw host_input \
  ip saddr 192.0.2.1 tcp dport 8080 \
  meta nftrace set 1 comment '"lesson trace"'
```

Shell cần truyền comment như một chuỗi có nháy phù hợp cho bộ phân tích nft. Nếu chưa quen quoting, dùng file/heredoc tin cậy và `nft -c` như các phần trước thay vì thử nhiều biến thể trên host.

Sau đó, một terminal quan sát:

```bash
sudo ip netns exec nf-server nft monitor trace
```

Terminal khác tạo đúng một kết nối mới từ `nf-client` tới 8080. Đối chiếu trace với family/table/chain và verdict. Dừng monitor bằng Ctrl+C.

Cuối cùng đọc `nft -a list chain inet lesson_fw host_input` trong namespace lab, xác định handle của rule có comment `lesson trace`, rồi gỡ chính rule đó nếu tiếp tục dùng lab. Không copy một handle từ tài liệu; handle phải lấy từ trạng thái hiện tại. Nếu kết thúc toàn lab, việc dọn namespace đúng phạm vi cũng kết thúc rule tạm đó. [Trace và các tùy chọn kiểm tra nft](https://manpages.debian.org/bookworm/nftables/nft.8.en.html).

### Packet capture thấy gì?

Một capture trên interface có thể thấy packet tới dù packet bị drop ở một điểm sau vị trí capture. Do đó “tcpdump thấy SYN” không đồng nghĩa firewall đã accept tới ứng dụng.

Ngược lại, capture ở sai namespace/interface có thể không thấy gì dù luồng thật đang đi nơi khác. Chọn filter và vị trí dựa trên sơ đồ đường gói.

Dữ liệu packet capture có thể chứa thông tin nhạy cảm. Trong bài cơ bản, counter và netcat ở lab đã đủ; không cần thu payload thật của hệ thống.

### Fast path và offload

Một hệ có flowtable hoặc hardware offload có thể đưa một phần dữ liệu của luồng đi theo đường nhanh, làm một số counter ở đường forward cổ điển không tăng như mong đợi.

Đây là giới hạn của giả định quan sát, không phải lý do tắt offload toàn host ngay lập tức. Kiểm tra kiến trúc và cấu hình thật, dùng kết nối mới cùng nguồn dữ liệu hỗ trợ. [Flowtable và đường bypass trong tài liệu kernel](https://docs.kernel.org/networking/nf_flowtable.html).

Lab của bài không cấu hình flowtable hoặc hardware offload. Không lấy số đếm đơn giản của lab làm cam kết rằng mọi hệ router hiệu năng cao sẽ có cùng pattern counter.

## 14. Runtime, persistence và quy trình thay đổi

### Một lệnh thành công chưa đảm bảo qua reboot

`nft add rule` hoặc `nft -f` thay trạng thái runtime trong network namespace đang được gọi. Lệnh đó không tự chọn file cấu hình boot và không thông báo cho UFW/firewalld lưu ý định vào nguồn của chúng.

Nếu policy cần tồn tại, ghi vào đúng nguồn quản lý được hệ thống sử dụng. Với quản trị nft trực tiếp, xác định file/Include và unit nạp. Với frontend, dùng cấu hình bền vững của frontend theo workflow tương ứng.

Trong lab namespace này, không enable dịch vụ hoặc ghi ruleset vào `/etc/nftables.conf`. Mục tiêu là trạng thái tạm trong namespace; kết thúc lab không để policy đó ảnh hưởng host khi boot.

### Check không phải mô phỏng kết nối

`nft -c -f` kiểm tra tính hợp lệ của lệnh theo môi trường. Nó không chứng minh bạn đã cho phép đường SSH, không tạo client test và không xác minh ứng dụng.

Một ruleset cú pháp đúng vẫn có thể khóa đường quản trị hoặc áp sai interface. Cần kết hợp review scope, phương án khôi phục và test từ nguồn thực tế.

Không gọi check là Content QA của một chính sách hoàn chỉnh. Nó là kiểm tra kỹ thuật một lớp trong quy trình thay đổi.

### Batch và tính nguyên tử

Một tập thay đổi gửi theo cơ chế transaction của nftables giúp tránh trạng thái trung gian giữa các bước trong batch được commit. Nhưng nhiều lần gọi `nft` riêng lẻ không tự trở thành một transaction lớn.

Tính nguyên tử không có nghĩa tự rollback sau khi phát hiện ứng dụng hỏng. Khi một batch hợp lệ được nạp, policy sai ý định vẫn có thể có hiệu lực ngay.

Đọc nội dung tệp sắp nạp, gồm các Include và lệnh xóa. Một ruleset có `flush ruleset` tác động rộng hơn một table nhỏ của bạn, dù toàn batch được áp nguyên tử.

### Thay đổi trên server từ xa

Trước khi thay policy đường quản trị thật:

1. Xác định nguồn quản trị mà server thực sự thấy, kể cả NAT/VPN/bastion.
2. Ghi các port/dịch vụ và hai họ IP cần giữ.
3. Chuẩn bị console hoặc kênh phục hồi độc lập, và phương án hoàn nguyên đã kiểm thử.
4. Review/check cấu hình đúng owner.
5. Áp thay đổi trong phạm vi và thời điểm được phép.
6. Giữ phiên hiện có, đồng thời thử một kết nối mới từ nguồn cần được phép.
7. Thử ca bị cấm từ nguồn lab phù hợp, rồi xác nhận persistence theo quy trình.

Một SSH session còn sống nhờ state established không chứng minh kết nối SSH mới sẽ được allow. Không đóng phiên cũ trước khi đã có bằng chứng đường mới hoạt động.

Bài không yêu cầu thực hiện các bước thay đổi firewall host production. Chúng giải thích vì sao lab cô lập cần được tách khỏi vận hành thật.

### Rollback phải đúng owner

Nếu UFW/firewalld/controller sẽ nạp lại trạng thái, rollback cần xử lý nguồn của nó. Một lệnh nft tạm “mở tất cả” có thể bị ghi đè hoặc tạo trạng thái mâu thuẫn.

Không flush mọi table để quay về “trạng thái ban đầu” nếu trạng thái ban đầu có rule của VPN/container. Snapshot phải có thời điểm và phạm vi; khôi phục phải tôn trọng thay đổi hợp pháp đã diễn ra sau đó.

Với firewalld, runtime và permanent khác nhau rõ; một reload có thể thay runtime bằng permanent. Hiểu nguồn nào là bản tốt trước khi dùng reload như cách phục hồi. [Runtime và permanent của firewalld](https://firewalld.org/documentation/configuration/runtime-versus-permanent.html).

## 15. Chẩn đoán theo các câu hỏi có thứ tự

### 1. Bạn đang xem network stack nào?

Ghi hostname, user và namespace/container. `ss` trên host không liệt kê mọi socket ở namespace khác theo cùng cách bạn mong đợi; `nft` không có tiền tố namespace có thể đọc ruleset khác.

Trong lab, nhầm bỏ `ip netns exec nf-server` là đủ khiến mọi counter “không đúng”. Trước khi sửa, xác định lại điểm quan sát.

### 2. Ứng dụng có listen đúng địa chỉ không?

Dùng `ss -lntup` trong stack của dịch vụ. Loopback-only khác bind interface bên ngoài; IPv4 khác IPv6 và cấu hình dual-stack phụ thuộc môi trường.

Một port đóng vì không có listener không cần chữa bằng allow rộng hơn. Trong lab, cả hai listener được xác minh trước policy để tránh nhầm này.

### 3. Packet đi tới đâu và qua hook nào?

Xem IP nguồn/đích thực tế, interface, route và NAT. Trường hợp local delivery dùng input; chuyển tiếp tới container có thể dùng forward sau DNAT.

Một rule input đúng cú pháp nhưng không nằm trên đường packet sẽ không xử lý yêu cầu đó. Counter bằng 0 cần được giải thích theo đường, không mặc định rule hỏng.

### 4. Công cụ đang báo view nào?

`ufw status` báo view của UFW, `iptables -S` báo backend mà binary đó dùng và table mặc định theo cách gọi, `nft list ruleset` báo nf_tables của namespace hiện tại.

Không dùng một output ngắn làm toàn bộ audit. Xác định backend/owner rồi chọn view phù hợp. Nếu không đủ quyền, ghi “chưa quan sát được”, không ghi “không có rule”.

### 5. Có verdict trước/sau không?

Trong cùng chain, rule trước có thể kết thúc luồng. Giữa base chain, accept vẫn có thể gặp drop tiếp. Một chain policy drop cần đường accept tương ứng tại chính chain đó.

Tìm jump/regular chain và priority, không chỉ tìm một dòng chứa port. Hai rule chứa cùng port có thể khác family, source, interface hoặc hook.

### 6. Kết nối mới hay luồng cũ?

HTTP keepalive, SSH ControlMaster, socket pool và state NAT có thể làm test tái dùng luồng đã tồn tại. Điều đó ảnh hưởng các rule stateful và việc đánh giá thay đổi.

Tạo một kết nối mới có tuple dễ nhận diện trong lab. Không flush state toàn máy để ép mọi ứng dụng reconnect.

### 7. Có manager đang viết lại rule không?

Nếu rule biến mất sau vài giây hoặc sau một service restart, tìm owner và nguồn cấu hình. Không tạo cron thêm lại rule liên tục để “chống” manager.

Một thay đổi bền vững cần nằm trong đúng API/file được quản lý. Comment/naming và journal có thể hỗ trợ truy vết nhưng phải đối chiếu với cấu hình thật.

### 8. Có lớp ngoài Netfilter không?

Cloud firewall, router, reverse proxy, eBPF/CNI, LSM, sysctl, route và ứng dụng đều có thể làm kết nối thất bại. Một accept trong nftables không vô hiệu hóa chúng.

Nếu packet chưa tới interface cần quan sát, sửa rule host không giải quyết nguyên nhân phía trước. Nếu packet tới và ứng dụng trả lỗi HTTP, đó có thể là lỗi ứng dụng chứ không phải chặn TCP.

### Bảng triệu chứng để bắt đầu

| Triệu chứng | Các giả thuyết cần phân biệt |
|---|---|
| Timeout | Drop, mất route, không có đường trả lời, peer không phản hồi |
| Connection refused | Không listener, TCP reject/reset, thành phần trung gian từ chối |
| Localhost được, remote không được | Bind address, input policy, route, firewall ngoài |
| Rule allow có counter, kết nối vẫn hỏng | Chain sau drop, output/đường trả lời, ứng dụng hoặc lớp khác |
| UFW inactive nhưng có lọc | Owner khác, legacy/nft rules, firewall ngoài |
| IPv4 được, IPv6 hỏng | Policy/family khác, route, neighbor discovery, listener |
| Port container truy cập được dù deny input | DNAT/forward và policy của runtime |
| nft không có quyền list | Capability/namespace/quyền; chưa kết luận ruleset rỗng |

Bảng là điểm khởi đầu, không phải ánh xạ một-một từ thông báo tới một nguyên nhân chắc chắn.

## 16. Kết thúc lab và ghi nhận

### Dừng đúng tiến trình đã mở

Quay lại Terminal A và B, dừng hai lệnh netcat bằng Ctrl+C. Dừng các monitor trace đã mở.

Từ terminal điều khiển, xem các tiến trình còn nằm trong namespace:

```bash
sudo ip netns pids nf-client
sudo ip netns pids nf-server
```

Nếu còn PID, xác định bằng công cụ xem tiến trình và dừng đúng tác vụ lab. Không dùng killall hoặc pipeline kill mọi PID nếu chưa biết chúng là gì.

Xóa tên namespace không bảo đảm mọi tiến trình còn tham chiếu nó đã kết thúc. Dừng tác vụ trước giúp tài nguyên được giải phóng theo ý định. [Quản lý vòng đời namespace bằng ip netns](https://man7.org/linux/man-pages/man8/ip-netns.8.html).

### Xóa đúng namespace do bài tạo

Chỉ khi đã xác minh tên thuộc lần lab này và không còn tác vụ cần giữ:

```bash
sudo ip netns delete nf-client
sudo ip netns delete nf-server
ip netns list
```

Cặp veth lab được giải phóng theo vòng đời namespace/device tương ứng khi không còn tham chiếu. Nếu tài nguyên còn do một bước tạo thất bại trước đó, kiểm kê owner và tên chính xác trước khi dọn; không xóa mọi interface veth của host.

Không cần flush ruleset host. Những rule của bài nằm trong stack lab; việc dọn đúng namespace là đủ cho phạm vi đó khi không còn tác vụ giữ nó.

### Mẫu báo cáo

```text
Máy lab / kernel / phiên bản nft:
Namespace và sơ đồ địa chỉ:
Công cụ quản lý host quan sát được:
Backend iptables nếu đã kiểm tra:
Baseline link/route/listener:
Family/table/chain/hook/priority/policy của lab:
Kết quả TCP 8080 và 8081:
Counter trước/sau và cách diễn giải:
Kết quả khi thêm base chain priority 10:
Kết quả sau gỡ riêng table lesson_late:
Phần chưa kiểm chứng:
Cách dừng tiến trình và dọn namespace:
```

Không ghi PASS cho phần chỉ mới đọc. Nếu môi trường không cho tạo namespace, báo rõ phần khái niệm đã phân tích và phần thực hành chưa chạy.

### Những gì lab chưa chứng minh

Lab chưa kiểm tra đầy đủ IPv6, bridge, NAT, router, container runtime, offload hoặc persistence sau reboot. Nó chủ yếu kiểm chứng local input trong hai stack mới và tương tác giữa hai base chain.

Đây không phải thiếu sót cần khắc phục bằng cách bật mọi tính năng trên host. Mỗi đường phức tạp hơn cần sơ đồ và phép thử riêng, sau khi nền tảng đã rõ.

## 17. Tình huống tự kiểm tra

Đọc và tự nêu kết luận cùng dữ kiện còn thiếu trước khi xem phần đối chiếu.

### Đề bài

**1. nftables.service inactive.** Một người kết luận nhân không lọc gói vì service inactive. Cần kiểm tra thêm gì?

**2. UFW inactive.** Server vẫn không nhận kết nối mới. Có thể bỏ qua firewall hoàn toàn không?

**3. Cú pháp iptables.** Script của ứng dụng gọi `iptables`. Vì sao chưa đủ để nói máy dùng legacy backend?

**4. Rule có mặt nhưng counter 0.** Một regular chain chứa allow SSH, không có hook và không được chain nào gọi. Sự có mặt của rule chứng minh điều gì?

**5. Accept rồi timeout.** Chain A input priority 0 accept TCP 8080; chain B input priority 10 drop TCP 8080. Kết quả nào phù hợp và vì sao?

**6. Hai chain cùng priority.** Một thiết kế phụ thuộc chain có tên `aaa` chạy trước `zzz`. Căn cứ đó có đáng dùng không?

**7. Mở input cho container.** Port publish container vẫn vào được dù có deny input trên host. Cần vẽ lại bước nào?

**8. Forward được cho phép nhưng router không chạy.** Đã có accept ở forward nhưng máy không chuyển packet sang mạng khác. Những thành phần nào ngoài verdict có thể thiếu?

**9. Inet có nghĩa mọi IPv6 đã được bảo vệ?** Ruleset inet chỉ có `ip saddr` cho subnet quản trị. Điều kiện này có giới hạn nguồn IPv6 giống vậy không?

**10. Counter không đúng số lần test.** Chạy netcat một lần nhưng nhiều packet được đếm; hoặc rule không có counter. Có nên kết luận công cụ hỏng?

**11. Conntrack established.** Một phiên SSH cũ sống sau policy mới, nhưng SSH mới thất bại. Phiên cũ có đủ chứng minh policy quản trị đúng không?

**12. Rule mất sau reload.** Một admin thêm nft rule trực tiếp vào vùng do manager quản lý. Rule biến mất khi reload. Nên thêm cron giữ lại hay sửa nguồn cấu hình?

**13. NAT counter thấp.** Một phiên truyền nhiều dữ liệu nhưng rule NAT chỉ có ít lượt match. Có nhất thiết NAT bỏ sót packet không?

**14. Check thành công.** `nft -c` không báo lỗi. Có thể áp ngay trên remote rồi đóng phiên SSH cũ không?

**15. Quyền xem ruleset bị từ chối.** Một container không có quyền `nft list ruleset`. Có thể ghi “không có firewall” trong báo cáo không?

**16. Dọn để test.** Một hướng dẫn đề nghị `nft flush ruleset` trên host để loại xung đột trước khi học. Vì sao cách đó không cần thiết cho lab này?

### Đối chiếu

**1.** Xem ruleset runtime, loại unit, các owner khác và namespace đang xét. Rule trong nhân không cần một daemon nft chạy liên tục.

**2.** Không. UFW là một view/owner; còn có rule khác, backend legacy/nft hoặc firewall ngoài. Đồng thời kiểm tra listener, route và đường trả lời.

**3.** `iptables` có thể dùng nf_tables qua frontend iptables-nft. Xem version/backend và đường binary, không đổi alternative chỉ để quan sát.

**4.** Chỉ chứng minh đối tượng đã tồn tại. Không có đường gọi tới chain thì packet không tự được rule xử lý.

**5.** Kết nối mới bị drop ở chain B. Accept kết thúc chain A, chưa bảo đảm vượt mọi chain/hook tiếp theo.

**6.** Không. Thứ tự tên không xác định thứ tự chain cùng priority. Thiết kế priority và trách nhiệm rõ, không dựa vào quan sát tình cờ.

**7.** Xem DNAT và quyết định route sau đó; packet có thể vào đường forward tới container thay vì local input. Kiểm tra backend/network mode thật.

**8.** IP forwarding, route, địa chỉ, neighbor resolution, đường trả lời, NAT khi cần và firewall ở các nơi khác. Allow không tự thiết lập chúng.

**9.** Không. `ip saddr` là điều kiện IPv4. Policy dual-stack cần điều kiện IPv6 phù hợp và các phụ thuộc như ICMPv6.

**10.** Không. TCP có nhiều packet, retransmission và state; counter tùy vị trí, còn counter không tự tồn tại trên mọi rule. Đối chiếu trước/sau theo match.

**11.** Không. Stateful allow có thể giữ luồng cũ; cần kết nối mới từ nguồn quản trị hợp lệ trước khi xác nhận và đóng phiên cũ.

**12.** Sửa đúng nguồn quản lý. Cron thêm lại tạo tranh chấp trạng thái và làm khó chẩn đoán, không giải quyết ownership.

**13.** Không. Stateful NAT thường chọn mapping theo luồng mới; packet sau dùng trạng thái. Counter NAT không đồng nghĩa tổng packet của phiên.

**14.** Không. Check kiểm hợp lệ kỹ thuật, chưa thử đường quản trị. Cần kênh phục hồi, review và phép kết nối mới theo quy trình.

**15.** Không. Không quan sát được là giới hạn quyền, không phải bằng chứng rỗng. Ghi đúng giới hạn và dùng thông tin được cấp.

**16.** Nó có thể xóa rule của host, container, VPN và owner khác. Lab dùng namespace riêng nên không cần phá trạng thái host để có ruleset thử.

## 18. Mô hình cần giữ khi quản trị

Bắt đầu từ đường packet và chính sách, sau đó xác định backend cùng owner. Netfilter là hạ tầng thực thi trong nhân; nftables/iptables là những giao diện và cơ chế liên quan; UFW/firewalld cùng các dịch vụ mạng tổ chức việc duy trì chính sách.

Đọc rule cùng family, chain, hook, priority và state. Xác minh bằng kết nối mới cùng listener/counter ở đúng namespace. Khi chuyển từ lab sang host thật, bổ sung ownership, persistence và khả năng phục hồi trước khi thay đổi.

Quản trị tường lửa có căn cứ là giải thích được packet đã đi tới đâu, thành phần nào ra quyết định và cấu hình nào sẽ tạo lại quyết định đó sau reload hoặc reboot.
