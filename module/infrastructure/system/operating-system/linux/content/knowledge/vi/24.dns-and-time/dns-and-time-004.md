# Phân biệt /etc/resolv.conf với nguồn cấu hình DNS lâu dài

Bạn sửa DNS trong `/etc/resolv.conf`, tên miền phân giải được, nhưng sau khi nối lại Wi-Fi hoặc khởi động máy thì giá trị cũ quay lại. Tình huống này thường bắt đầu từ việc sửa một kết quả được công cụ mạng tạo ra, trong khi nguồn cấu hình của công cụ ấy vẫn giữ chính sách cũ.

Bài này thuộc chương **DNS và thời gian** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là xác định vai trò thực tế của resolv.conf trên một máy, truy ngược đến nguồn DNS lâu dài, sửa ở đúng nơi và kiểm chứng cả sau một sự kiện tái cấu hình.

## 1. Ba lớp: nguồn cấu hình, resolver và tệp tương thích

| Lớp | Ví dụ | Điều cần xác định |
| --- | --- | --- |
| Nguồn chính sách | Netplan, profile NetworkManager, DHCP, VPN, công cụ triển khai | Ai quyết định DNS nào được dùng? |
| Trạng thái resolver đang chạy | DNS/domain theo link trong systemd-resolved | Resolver hiện biết những DNS và miền nào? |
| Giao diện cho client | NSS, API resolver, stub DNS, resolv.conf | Ứng dụng gửi yêu cầu bằng đường nào? |

`/etc/resolv.conf` là một giao diện cấu hình mà các resolver/client tương thích có thể đọc. Trên một số máy, đó là tệp quản trị trực tiếp. Trên nhiều Ubuntu dùng công cụ quản lý mạng, nó là liên kết hoặc kết quả được tạo lại. Tên tệp giống nhau không có nghĩa quyền sở hữu giống nhau.

Ví dụ một mô hình thường gặp:

~~~mermaid
flowchart LR
    A[Netplan hoặc profile kết nối] --> B[Backend quản lý mạng]
    C[DHCP, RA hoặc VPN] --> B
    B --> D[systemd-resolved: DNS theo link]
    E[Ứng dụng qua NSS hoặc API] --> D
    F[Client DNS đọc resolv.conf] --> G[Stub cục bộ]
    G --> D
    D --> H[DNS upstream được chọn]
~~~

Sơ đồ mô tả một mô hình, không khẳng định mọi Ubuntu đều có đủ các thành phần ấy. Khi máy dùng một resolver khác, phải vẽ lại đường đi theo môi trường thực tế.

Một cấu hình DNS “lâu dài” cần tồn tại ở nguồn có thể tái tạo đúng trạng thái sau các sự kiện liên quan: bật lại kết nối, gia hạn DHCP, nối VPN, khởi động dịch vụ hoặc reboot. Tệp hiện tại chưa đổi trong vài phút không đủ chứng minh điều đó.

## 2. Đọc resolv.conf đúng ý nghĩa

### 2.1. Các dòng thông dụng

Ví dụ minh họa cho một client truyền thống:

~~~text
nameserver 192.0.2.53
nameserver 192.0.2.54
search lab.example.test
options timeout:2 attempts:2
~~~

| Thành phần | Ý nghĩa trong ngữ cảnh client hỗ trợ |
| --- | --- |
| `nameserver` | Địa chỉ IP của server mà client hỏi |
| `search` | Các hậu tố được dùng theo quy tắc tìm kiếm tên |
| `options` | Tùy chọn của resolver; không phải mọi client đều hiểu giống nhau |

Tệp không khai báo IP của card, default gateway hay bản ghi cho từng hostname. Server trong nameserver phải là dịch vụ DNS có thể liên lạc được, không phải bất kỳ địa chỉ router nào.

Các tùy chọn như timeout, attempts và ndots thuộc hành vi của thư viện/client cụ thể. Không suy rằng chúng điều khiển mọi ứng dụng hoặc mọi giao dịch của systemd-resolved. Tham khảo [resolv.conf của resolver glibc](https://man7.org/linux/man-pages/man5/resolv.conf.5.html).

Search domain không đổi hostname, không tạo bản ghi DNS và không tạo route IP. Tăng thời gian chờ có thể làm lỗi xuất hiện chậm hơn, nhưng không sửa một DNS server sai địa chỉ hoặc một vùng DNS không có bản ghi.

### 2.2. 127.0.0.53 có thể là đúng

Ví dụ khác:

~~~text
nameserver 127.0.0.53
search lab.example.test
~~~

Trong mô hình systemd-resolved, `127.0.0.53` là stub DNS cục bộ. Client gửi truy vấn đến resolver trên máy; resolver sau đó chọn upstream theo cấu hình và ngữ cảnh. Nó không có nghĩa Ubuntu đang hỏi một DNS công cộng mang địa chỉ ấy.

Muốn xem upstream, dùng trạng thái resolver, không kết luận từ dòng nameserver loopback. Thấy 127.0.0.53 chỉ bất thường nếu hệ thống đang mong dùng stub đó nhưng dịch vụ hoặc listener tương ứng không hoạt động. Tham khảo [systemd-resolved và các chế độ resolv.conf](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

Tương tự, một địa chỉ loopback khác có thể thuộc dnsmasq hoặc resolver cục bộ khác. Hãy tìm tiến trình và chính sách thực tế, không tự thay mọi địa chỉ loopback bằng DNS bên ngoài.

### 2.3. Một danh sách phẳng không chứa đủ chính sách split DNS

Giả sử laptop có:

- LAN dùng DNS cho các tên thông thường.
- VPN dùng DNS riêng cho miền nội bộ.
- Miền nội bộ cần được hỏi đúng link VPN.

Một tệp chỉ liệt kê ba địa chỉ DNS không mô tả đầy đủ “miền nào hỏi server nào qua link nào”. Chuyển từ stub sang danh sách upstream phẳng có thể thay đường đi của các client đọc tệp và làm mất hành vi mong muốn.

Vì vậy, việc thay symlink để nhìn thấy upstream trực tiếp không chỉ là đổi cách hiển thị. Nó có thể thay cách client phân giải và cách tên nội bộ được gửi đi. Cần chọn chế độ theo thiết kế, không theo mong muốn “tệp phải chứa DNS thật”.

## 3. Kiểm tra chỉ đọc trước khi sửa

### 3.1. Xác định tệp thường hay symlink

Trên Ubuntu:

~~~bash
ls -l /etc/resolv.conf
readlink /etc/resolv.conf
readlink -f /etc/resolv.conf
stat /etc/resolv.conf
stat -L /etc/resolv.conf
cat /etc/resolv.conf
~~~

Đọc từng lệnh theo mục tiêu:

- ls và readlink giúp nhận ra symlink cùng đích được lưu.
- readlink -f hỗ trợ theo dõi đích qua chuỗi đường dẫn; không dùng riêng nó để khẳng định dịch vụ tương ứng đang chạy.
- stat mặc định và stat -L giúp phân biệt đối tượng liên kết với đích.
- cat đọc nội dung mà đường dẫn hiện dẫn đến.

Readlink không có kết quả hoặc trả mã khác 0 khi đối tượng không phải symlink không tự là lỗi DNS. Symlink hỏng lại cần kiểm tra đích có tồn tại và ai có trách nhiệm tạo nó. Một tệp được ghi “do công cụ X quản lý” trong chú thích là manh mối, vẫn cần đối chiếu với dịch vụ và nguồn thực tế.

### 3.2. Phân loại các mô hình thường gặp

| Đối tượng hoặc đích thường thấy | Vai trò có thể có | Cần kiểm tra tiếp |
| --- | --- | --- |
| `/run/systemd/resolve/stub-resolv.conf` | Danh sách stub cùng search hiện hành | resolved hoạt động, DNS theo link |
| `/run/systemd/resolve/resolv.conf` | Danh sách upstream được resolved tổng hợp | Giới hạn per-link và đường client đọc tệp |
| `/usr/lib/systemd/resolv.conf` hoặc đường tương đương của gói | Tệp stub tĩnh, không mang search động như tệp stub runtime | Chế độ do bản phân phối/công cụ chọn |
| `/run/NetworkManager/resolv.conf` | Tệp runtime của NetworkManager | Profile, DNS plugin và rc-manager |
| Đường của resolvconf/netconfig | Kết quả của công cụ tổng hợp khác | Các nguồn đầu vào của công cụ đó |
| Tệp thường | Có thể thủ công hoặc do chương trình ghi trực tiếp | Không tự coi là nguồn lâu dài trước khi xác định bên ghi |

Không yêu cầu mọi đường trên đều tồn tại. Một hệ thống có thể dùng chế độ khác hợp lệ. Symlink cũng có thể dùng đường tương đối; hãy hiểu đích sau khi giải quyết tương đối, thay vì so văn bản một cách máy móc.

### 3.3. Đọc dịch vụ và DNS đang chạy

~~~bash
systemctl is-active systemd-resolved
systemctl is-active systemd-networkd
systemctl is-active NetworkManager
resolvectl status
resolvectl status enp1s0
grep '^hosts:' /etc/nsswitch.conf
~~~

Thay enp1s0 bằng giao diện thật. Một backend không chạy có thể đúng nếu máy dùng backend khác. Nếu không có systemd-resolved, resolvectl không phải công cụ để xác nhận resolver đó; đừng bật dịch vụ chỉ để cùng đầu ra với bài.

Dòng hosts trong nsswitch.conf điều khiển nguồn của các ứng dụng dùng NSS. Client đọc DNS trực tiếp hoặc resolver riêng có thể đi đường khác. Tham khảo [NSS và nguồn phân giải](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

Nếu NetworkManager quản lý kết nối:

~~~bash
nmcli -f NAME,UUID,TYPE,DEVICE connection show --active
nmcli device show enp1s0
~~~

Đọc cả cấu hình profile lẫn dữ liệu đang áp dụng. Nếu Netplan quản lý nguồn, dùng thêm:

~~~bash
sudo netplan get
sudo netplan get ethernets.enp1s0
~~~

Cần biết lớp nguồn trước khi chọn công cụ sửa. Một profile do Netplan sinh ra không nên được chỉnh song song bằng nhiều đường rồi mong lần generate sau giữ mọi giá trị.

## 4. Chọn nguồn cấu hình lâu dài theo môi trường

| Mô hình thực tế | Nguồn cần xem xét | Kết quả không nên chỉnh làm nguồn chính |
| --- | --- | --- |
| Netplan → networkd | YAML đang sở hữu giao diện, DHCP/RA upstream | Tệp backend dưới /run và resolv.conf sinh ra |
| Profile NetworkManager được quản lý trực tiếp | Đúng profile UUID và chính sách IPv4/IPv6/VPN | Tệp runtime chỉ phản ánh phiên đang hoạt động |
| Networkd được quản lý trực tiếp, không qua Netplan | Cấu hình .network và nguồn quản lý tương ứng | Tệp sinh bởi công cụ khác |
| Chính sách resolver toàn máy có chủ đích | Cấu hình/drop-in resolved, cùng chính sách per-link | Sửa tùy tiện tệp stub |
| Cloud image | Nguồn triển khai, datasource và công cụ sở hữu cấu hình | Một tệp có thể được tạo lại từ metadata |
| WSL hoặc container | Cấu hình nền tảng/runtime và mạng của môi trường | Bản sinh trong guest/container khi runtime sở hữu |
| Máy thủ công được thiết kế dùng tệp thường | Tệp theo chính sách quản trị đã xác nhận | Không cần tự chuyển sang một resolver mới |

“Lâu dài” không có nghĩa luôn là /etc/netplan hay luôn là resolved.conf. Nguồn đúng là nơi được mô hình quản lý dùng để tái tạo trạng thái bạn cần.

Nếu DNS sai do DHCP server cấp một địa chỉ cũ cho cả subnet, sửa chính sách ở DHCP có thể là giải pháp hệ thống. Ghim thủ công trên từng client có thể phù hợp một ngoại lệ đã quản lý, nhưng không tự sửa lỗi của cả mạng.

Cloud-init có thể lấy cấu hình mạng từ datasource, cấu hình hệ thống hoặc dòng lệnh kernel. Hãy hiểu vòng đời nguồn trước khi chỉnh đầu ra được sinh. Tham khảo [nguồn cấu hình mạng cloud-init](https://docs.cloud-init.io/en/latest/reference/network-config.html).

## 5. Lab: sửa nguồn Netplan, giữ nguyên resolv.conf

### 5.1. Dữ kiện và phạm vi

| Thành phần | Giả định lab |
| --- | --- |
| Máy | Ubuntu VM, có sudo và console |
| Giao diện | `enp1s0` |
| Nguồn | `/etc/netplan/50-lab.yaml` đã tồn tại và đang sở hữu cấu hình |
| Backend | networkd, giữ nguyên |
| Resolver | systemd-resolved đang hoạt động |
| resolv.conf | Đã dùng stub runtime của resolved theo thiết kế |
| Cấp địa chỉ/route | DHCPv4, giữ nguyên |
| IPv6 của ca | DHCPv6 và RA đã không dùng từ trước; không thay chính sách đó |
| DNS mong muốn | `192.0.2.53`, `192.0.2.54` phục vụ cùng vùng |
| Search domain | `lab.example.test` |
| Bản ghi thử | `api.lab.example.test` đã được dựng trong DNS lab |

Địa chỉ và tên chỉ là minh họa. Muốn kiểm tra trao đổi thật, thay bằng các server và bản ghi có thật trong lab được phép. Nếu DHCP/DNS/router chưa tồn tại, không thể ghi kết quả kết nối thành công.

Hai DNS phải phục vụ vùng tương đương nhau. Trộn một DNS nội bộ với DNS công cộng như “backup” có thể làm tên nội bộ không được trả lời hoặc bị gửi ra ngoài. Đừng hiểu danh sách là mỗi truy vấn luôn dùng đúng một thứ tự cố định, và đừng hiểu NXDOMAIN là lời yêu cầu hỏi server tiếp theo cho đến khi có kết quả mong muốn.

Mục tiêu của ca là giữ DHCPv4 cấp IP/route, bỏ DNS/domain nhận từ nguồn DHCPv4 và khai báo DNS/domain nội bộ có chủ đích. Nó không đổi IP sang tĩnh, không thay renderer và không chuyển chế độ resolv.conf.

### 5.2. Ghi hiện trạng và sao lưu nguồn

Trước hết ghi:

~~~bash
ls -l /etc/resolv.conf
readlink /etc/resolv.conf
cat /etc/resolv.conf
sudo netplan get ethernets.enp1s0
resolvectl status enp1s0
ip -br address
ip route show
~~~

Lưu đường dẫn symlink, nội dung hiện hành và các thông số nguồn để so sánh. Không chỉ lưu một bản cat rồi mất thông tin tệp là liên kết hay tệp thường.

Trong Bash trên Ubuntu:

~~~bash
NETPLAN_FILE=/etc/netplan/50-lab.yaml

sudo test -f "$NETPLAN_FILE"
sudo install -d -m 0700 /root/dns-source-backups
BACKUP_DIR=$(sudo mktemp -d /root/dns-source-backups/change.XXXXXXXX)
BACKUP_FILE="$BACKUP_DIR/50-lab.yaml.before"

sudo cp -a -- "$NETPLAN_FILE" "$BACKUP_FILE"
sudo cmp -- "$NETPLAN_FILE" "$BACKUP_FILE"
sudo cp -a -- /etc/resolv.conf "$BACKUP_DIR/resolv.conf.object.before"
printf 'Backup directory: %s\n' "$BACKUP_DIR"
~~~

Chạy từng bước và dừng nếu lỗi. Với cp -a không có dấu slash theo sau symlink, bản sao lưu giữ đối tượng liên kết; nó không phải snapshot nội dung runtime tại đích. Vì vậy phải giữ cả bản ghi nội dung đã quan sát trước đó nếu cần chẩn đoán.

Bản sao của resolv.conf ở đây là bằng chứng cấu trúc ban đầu, không phải tệp bạn định ghi lại sau mỗi lần khởi động. Lab sẽ không thay đối tượng này. Ghi đường backup thật để console khác dùng được; biến shell không tự có sau đăng nhập mới.

### 5.3. Cấu hình ứng viên

Sửa tệp đã chọn, giữ các phần khác mà máy cần:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: false
      accept-ra: false
      dhcp4-overrides:
        use-dns: false
        use-domains: false
      nameservers:
        addresses:
          - 192.0.2.53
          - 192.0.2.54
        search:
          - lab.example.test
~~~

Trong ca này, dhcp6 và accept-ra đã có chính sách như trên từ trước. Không sao chép hai dòng đó vào một mạng đang cần IPv6 chỉ vì muốn sửa DNS. Trên một máy dual stack, cần xem riêng DNS từ DHCPv6, RA, VPN và các link khác.

`use-dns: false` của DHCPv4 không bỏ địa chỉ DHCPv4 và không bỏ route DHCPv4. `use-domains: false` kiểm soát domain từ nguồn DHCP tương ứng; domain tĩnh được khai báo tại nameservers.search. Các khóa và khả năng renderer phải được đối chiếu với [tham chiếu YAML Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Không thay bằng use-routes false: khóa đó tác động route DHCP, không phải giải pháp bỏ DNS. Tương tự, tắt DHCPv4 hoàn toàn chỉ để bỏ DNS có thể làm mất chính địa chỉ và route quản trị.

Nếu DHCPv4 và DHCPv6 đều bật với networkd, Netplan có yêu cầu về các khóa/giá trị override tương ứng. DNS từ RA còn có cơ chế riêng; một số khóa RA mới cần phiên bản Netplan hỗ trợ. Không dùng bản mẫu IPv4 của ca này để khẳng định mọi nguồn DNS đã bị loại.

### 5.4. Đọc diff và kết quả hợp nhất

~~~bash
sudoedit "$NETPLAN_FILE"
sudo chown root:root "$NETPLAN_FILE"
sudo chmod 0600 "$NETPLAN_FILE"
sudo diff -u -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Diff có khác biệt là bình thường sau sửa; phải đọc xem thay đổi có đúng phạm vi. Generate thành công chưa chứng minh server DNS có thật. Quyền root và 0600 theo [khuyến nghị bảo vệ cấu hình Netplan](https://netplan.readthedocs.io/en/stable/security/).

Nếu nhiều YAML cùng đóng góp, danh sách DNS có thể được nối thay vì bị xóa sạch bởi tệp tên lớn hơn. Xử lý ở đúng nguồn, rồi đọc hợp nhất; không thêm 99-file để đoán rằng nó thắng mọi cấu hình cũ. Tham khảo [Netplan generate và quy tắc hợp nhất](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Không chỉnh tệp backend sinh dưới /run để làm cấu hình lâu dài. Khi Netplan sinh lại, thay đổi thủ công ở đó có thể bị mất dù tệp vừa sửa vẫn hoạt động trong phiên hiện tại.

### 5.5. Áp dụng thử và xác minh

Từ terminal có console cứu hộ sẵn sàng:

~~~bash
sudo netplan try --timeout 240
~~~

Trong phiên khác:

~~~bash
resolvectl status enp1s0
resolvectl query api.lab.example.test
resolvectl query api
getent ahosts api.lab.example.test
ls -l /etc/resolv.conf
cat /etc/resolv.conf
~~~

Đọc DNS theo link và kết quả truy vấn trước khi xác nhận theo prompt. Giữ kiểm tra địa chỉ, route và kết nối quản trị mới vì một thay đổi nguồn mạng vẫn có thể ảnh hưởng kết nối khi áp dụng.

Trong mô hình stub, bạn vẫn có thể thấy nameserver 127.0.0.53 sau khi upstream đã đổi đúng. Đây chính là kết quả cần giải thích: nguồn lâu dài mới đã đi qua backend đến resolver, còn giao diện stub giữ nguyên vai trò.

Try có cơ chế hoàn nguyên nếu không xác nhận, nhưng sau timeout/hủy phải kiểm tra lại runtime và nguồn trên đĩa. Tham khảo [netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

### 5.6. Kiểm tra tính bền vững và phục hồi

Sau khi chấp nhận, kiểm tra lại chính nguồn YAML, trạng thái resolver và phép thử tên. Để chứng minh tính bền vững, chọn một sự kiện phù hợp với mô hình lab, chẳng hạn kích hoạt lại kết nối hoặc reboot có kế hoạch từ console. Không thực hiện việc cắt kết nối quản trị chỉ để minh họa trên một máy làm việc.

Sau sự kiện, đọc lại cùng các lớp. Nội dung resolv.conf có thể vẫn là stub, còn DNS upstream phải đúng chính sách. Một phép thử chỉ trước sự kiện chưa xác nhận cấu hình tồn tại qua sự kiện đó.

Nếu cấu hình không đạt, sau khi lần try đã kết thúc/bị bỏ, phục hồi đúng nguồn từ console:

~~~bash
sudo cp -a -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Khi kết quả nguồn đã về điểm tốt và generate thành công:

~~~bash
sudo netplan apply
~~~

Kiểm tra DNS, IP/route và kết nối quản trị mới. Nếu sửa nhiều nguồn hoặc tạo thêm tệp, hoàn tác cả những hành động đó theo danh sách đã lập. Không chép một tệp resolv.conf cũ đè lên stub như cách thay thế cho việc phục hồi nguồn.

## 6. Các mô hình khác: giữ đúng bên sở hữu

### 6.1. NetworkManager quản lý profile trực tiếp

Đọc UUID của profile đang hoạt động; đừng dựa riêng vào tên hiển thị có thể trùng. Xem các thuộc tính:

- IPv4/IPv6 DNS khai báo.
- DNS search hoặc routing domain.
- Chính sách có nhận DNS tự động không.
- Profile VPN và độ ưu tiên DNS nếu mô hình dùng nhiều kết nối.

Với một profile IPv4 dùng phương thức auto, ignore-auto-dns có thể ngăn DNS/search nhận tự động để dùng các giá trị khai báo theo chính sách. Việc này độc lập với ignore-auto-routes. Xem [các thuộc tính IPv4 của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-ipv4.html).

Thay đổi profile bền vững và trạng thái kết nối hiện tại là hai bước cần phân biệt. Sau khi sửa bằng công cụ hỗ trợ, áp dụng theo quy trình của profile và chuẩn bị gián đoạn nếu phải kích hoạt lại. Kiểm tra profile sau lưu và DNS runtime sau áp dụng.

Nếu nguồn do Netplan quản lý, ưu tiên chỉnh nguồn Netplan phù hợp. Đừng dùng nmcli để sửa một profile sinh ra rồi bỏ qua khả năng nó bị tái tạo. Không chỉnh cả profile, Netplan và resolv.conf trong cùng một lần mà chưa xác định một nguồn làm chủ.

NetworkManager còn có DNS plugin và rc-manager quyết định cách cung cấp DNS cho resolver và cách quản lý resolv.conf. Tệp thường vẫn có thể do NetworkManager ghi trực tiếp; symlink không phải dấu hiệu duy nhất của tự động hóa. Tham khảo [NetworkManager.conf](https://networkmanager.dev/docs/api/latest/NetworkManager.conf.html).

### 6.2. Cấu hình systemd-resolved toàn cục có chủ đích

Nếu chính sách thật sự yêu cầu DNS toàn máy ở resolved, nguồn có thể là /etc/systemd/resolved.conf hoặc drop-in phù hợp, chẳng hạn một tệp cấu hình cục bộ:

~~~ini
[Resolve]
DNS=192.0.2.53 192.0.2.54
Domains=lab.example.test
~~~

Đây là minh họa nội dung, không phải chỉ thị thêm vào lab Netplan. Drop-in được quản lý giúp tách chính sách cục bộ khỏi tệp gói, nhưng phải đọc cả cấu hình hợp nhất và các nguồn per-link.

DNS toàn cục không tự có nghĩa “ghi đè mọi DNS trên mọi link”. FallbackDNS cũng không phải danh sách backup để hỏi lại mọi NXDOMAIN; nó được dùng khi không biết nguồn DNS khác theo cơ chế của resolved. Tham khảo [resolved.conf](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html).

Nếu yêu cầu là DNS theo giao diện hoặc VPN, đặt mọi server vào toàn cục có thể làm mất ý định phân tách truy vấn. Chọn phạm vi trước rồi mới chọn tệp. Khi cần áp dụng thay đổi resolver, lập kế hoạch cho việc nạp lại/khởi động lại dịch vụ theo phiên bản và kiểm tra sau đó; không restart chỉ vì đã nhìn thấy một tệp.

### 6.3. Lệnh resolvectl tạm thời không phải nguồn lâu dài

Các lệnh như resolvectl dns hoặc resolvectl domain có thể thay trạng thái per-link lúc chạy. Chúng hữu ích để chẩn đoán trong một lab có kế hoạch, nhưng không tự sửa YAML/profile hoặc bảo đảm qua lần tái cấu hình.

Trước một phép thử runtime, ghi các giá trị ban đầu và cách đưa công cụ sở hữu link áp dụng lại. Không coi resolvectl revert là khôi phục một snapshot bất kỳ của mọi nguồn: nó bỏ/reset các thiết lập per-link liên quan theo cơ chế của lệnh; nguồn quản lý cần cung cấp lại chính sách mong muốn. Xem [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

Khi phép thử tạm thành công, dùng kết quả để xác định nguyên nhân rồi đưa thay đổi cần giữ vào đúng nguồn. Đừng chỉ để một lệnh runtime trong lịch sử shell và gọi đó là cấu hình đã hoàn tất.

### 6.4. WSL và container

WSL có các thiết lập quản lý mạng và việc sinh resolv.conf; DNS tunneling và tương tác Windows/VPN còn phụ thuộc cấu hình, phiên bản. Xem [cấu hình WSL của Microsoft](https://learn.microsoft.com/en-us/windows/wsl/wsl-config). Không mặc định tắt tự sinh resolv.conf là bước sửa bắt buộc cho mọi lỗi DNS WSL.

Container có network namespace và DNS do runtime/network của nó cung cấp. Docker có cơ chế DNS khác nhau theo loại mạng; loopback trong container là chính container, không mặc nhiên là loopback của host. Xem [DNS trong mạng Docker](https://docs.docker.com/engine/network/#dns-services).

Nếu host phân giải được mà container không được, kiểm tra bên trong đúng container và nguồn runtime. Không chép nguyên dòng 127.0.0.53 từ host vào mọi container rồi kỳ vọng resolver host luôn ở đó.

## 7. Kiểm chứng theo đường mà ứng dụng sử dụng

### 7.1. Tách đường IP đến DNS khỏi phân giải tên

Trong lab có hai DNS thật tương ứng với ví dụ, đọc quyết định route:

~~~bash
ip route get 192.0.2.53
ip route get 192.0.2.54
~~~

Lệnh không gửi truy vấn DNS; nó giúp xem giao diện, next hop và địa chỉ nguồn. Nếu DNS nằm ngoài subnet hoặc qua VPN, kernel phải có đường thích hợp. Domain dùng để chọn DNS không tạo route IP đến server ấy.

Với DNS IPv6, kiểm tra bằng ip -6 route get với địa chỉ thật. DNS liên lạc bằng IPv4 vẫn có thể trả bản ghi AAAA; loại bản ghi không xác định họ giao thức của đường đến DNS.

### 7.2. Resolver hiện hành và các miền

~~~bash
resolvectl status
resolvectl status enp1s0
resolvectl query api.lab.example.test
resolvectl query api
~~~

Đọc cả trạng thái toàn cục và từng link nếu có VPN hoặc nhiều giao diện. Current DNS Server là thông tin runtime; danh sách DNS cấu hình và nguồn đã lưu cần được đối chiếu riêng.

Ba giá trị domain thường dễ nhầm:

| Giá trị | Ý nghĩa cần phân biệt |
| --- | --- |
| `lab.example.test` | Search domain thông thường; hỗ trợ tên ngắn theo cơ chế resolver và tham gia chọn phạm vi DNS |
| `~lab.example.test` | Route-only domain; không tự bổ sung hậu tố cho api |
| `~.` | Route-only ở gốc; có thể ảnh hưởng các truy vấn không có khớp cụ thể hơn |

Đây là định tuyến truy vấn DNS, khác default route IP. Nhãn DefaultRoute trong thông tin DNS của resolver không phải chứng minh kernel có tuyến mặc định ra mạng.

Nếu tên đầy đủ được mà tên ngắn không được, kiểm tra search domain và đường client. Nếu cả hai không được, phân biệt thiếu đường đến DNS với phản hồi DNS không có tên. Không thêm ~. vào mọi link để thử; nó có thể thay phạm vi truy vấn ngoài yêu cầu.

### 7.3. Đường NSS của ứng dụng hệ thống

~~~bash
getent ahosts api.lab.example.test
getent ahosts api
~~~

Kết quả getent phản ánh cơ sở dữ liệu NSS; có thể đến từ hosts hoặc nguồn khác. Một kết quả thành công không chứng minh có gói DNS vừa được gửi qua mạng. Các dòng STREAM/DGRAM/RAW có thể là cùng địa chỉ theo các kiểu socket, không phải ba bản ghi trùng. Tham khảo [getent](https://man7.org/linux/man-pages/man1/getent.1.html).

Nếu getent và resolvectl khác nhau, đọc nsswitch.conf, hosts và cấu hình resolver. Nếu ứng dụng vẫn khác cả hai, kiểm tra cache, resolver riêng, proxy hoặc môi trường container của chính ứng dụng. Không đổi DNS toàn máy chỉ từ một ứng dụng chưa được xác định đường phân giải.

### 7.4. Hỏi trực tiếp DNS để tách lỗi nguồn dữ liệu

Nếu có dig trong lab và được phép hỏi server:

~~~bash
dig @192.0.2.53 api.lab.example.test. A
dig @192.0.2.54 api.lab.example.test. A
~~~

Đọc mã phản hồi, địa chỉ server và dữ liệu trả về. Timeout khác NXDOMAIN; một phản hồi hợp lệ rằng tên không tồn tại không giống server không liên lạc được. Nếu ứng dụng cần AAAA, kiểm tra loại ấy riêng theo dữ liệu được dựng.

Dig hỏi trực tiếp server giúp xác định server đó trả gì, nhưng không kiểm chứng rằng ứng dụng sẽ chọn nó, dùng search domain hay chọn đúng link VPN. Ngược lại, hỏi dig không chỉ rõ server có thể đi qua stub hoặc nguồn trong resolv.conf. Luôn ghi lệnh đầy đủ để biết phép thử đang kiểm tra lớp nào. Xem [dig trong tài liệu BIND](https://bind9.readthedocs.io/en/stable/manpages.html#dig-dns-lookup-utility).

Nếu kết quả mới có thể đang ở cache, ghi khả năng đó trong bằng chứng. Chỉ làm mới cache có liên quan khi cần kiểm tra một giả thuyết cụ thể; flush cache không sửa bản ghi hoặc nguồn DNS sai. Không restart mọi dịch vụ mạng chỉ để làm “sạch” một kết quả chưa hiểu.

### 7.5. Chứng minh tính bền vững bằng cùng phép thử sau sự kiện

Lập bảng trước/sau cho một sự kiện đã chọn:

| Lớp | Trước sự kiện | Sau sự kiện |
| --- | --- | --- |
| Nguồn lưu | YAML/profile/drop-in đúng chính sách | Vẫn đúng, không bị nguồn khác tạo lại |
| Cấu trúc resolv.conf | Loại đối tượng và đích đã xác định | Đúng chế độ thiết kế |
| Runtime | DNS/domain theo link đúng | Vẫn đúng sau tái cấu hình |
| Phân giải | Tên đầy đủ và tên ngắn đạt yêu cầu | Vẫn đạt bằng cùng đường resolver |
| Ứng dụng | Kết nối dịch vụ theo tên dùng được | Vẫn dùng được |

Không cần mọi phép thử đều trả cùng một thứ tự địa chỉ nếu DNS được thiết kế có nhiều kết quả. Tiêu chí phải dựa trên tập địa chỉ/dịch vụ hợp lệ và chính sách, không so chuỗi đầu ra mù quáng.

Một lần reboot có thể là kiểm tra thích hợp trong VM, nhưng chưa tự thay cho kiểm tra VPN hoặc chuyển mạng nếu đó là tình huống người dùng thực sự gặp. Chọn sự kiện phù hợp thay vì liệt kê mọi thao tác gây gián đoạn.

## 8. Khi resolv.conf sai hoặc bị can thiệp

### 8.1. Không ép tệp bất biến để giữ một giá trị

Đặt immutable bằng chattr +i có thể ngăn công cụ quản lý cập nhật tệp. Với NetworkManager, trạng thái này còn ảnh hưởng chế độ quản lý resolv.conf. Kết quả có thể là tệp giữ nguyên nhưng DNS không theo DHCP/VPN như thiết kế.

Nếu phát hiện thuộc tính bất thường, xác định ai đã đặt và mục tiêu ban đầu, rồi xử lý trong kế hoạch phục hồi. Không gỡ/chỉnh thuộc tính hàng loạt trên /etc. “Tệp không bị ghi lại” không đồng nghĩa “chính sách DNS đã đúng”.

Tương tự, ghi nameserver bằng một lệnh redirect qua symlink có thể sửa đích runtime. Một editor khác có thể thay symlink bằng tệp thường tùy cách lưu. Luôn ghi nhận loại đối tượng trước/sau khi chẩn đoán, không coi mọi cách ghi tệp là tương đương.

### 8.2. Không thay symlink bằng một lệnh chung cho mọi máy

Nếu stub được thiết kế hoạt động nhưng liên kết bị thay, quy trình sửa cần:

1. Xác định chế độ mong muốn từ nguồn quản lý và cấu hình của hệ thống.
2. Ghi lại đối tượng hiện tại, đích symlink hoặc nội dung tệp thường.
3. Kiểm tra dịch vụ, tệp đích và listener cần thiết có sẵn.
4. Khôi phục đúng đối tượng liên kết theo thiết kế đã xác nhận.
5. Kiểm tra cả client đọc tệp, đường resolver và các tên nội bộ/VPN.

Không tự trỏ mọi máy đến stub-resolv.conf khi resolved đang tắt hoặc stub đã bị chủ đích vô hiệu hóa. Không thay sang tệp upstream chỉ vì muốn bỏ địa chỉ loopback. Bài không cung cấp một lệnh ln áp dụng đại trà vì đích đúng phụ thuộc mô hình vừa xác định.

Nếu có backup symlink, phục hồi cần bảo toàn **đối tượng** liên kết. Chép nội dung văn bản của đích cũ vào /etc/resolv.conf không tạo lại symlink. Sau sửa, dùng ls/readlink/stat để xác nhận cấu trúc, rồi mới đánh giá phân giải.

### 8.3. Tệp thường vẫn có thể là nguồn hợp lệ

Trong một hệ thống được thiết kế không có chương trình khác quản lý, resolv.conf là tệp thường do quản trị viên duy trì có thể là lựa chọn hợp lệ. Điều kiện là quyền sở hữu rõ, chính sách ứng dụng phù hợp và không có DHCP/VPN/runtime ghi chồng ngoài dự kiến.

Khi đó, không cần chuyển sang Netplan hoặc resolved chỉ vì các máy Ubuntu khác dùng chúng. Cần ghi chính sách thủ công, backup và giới hạn split DNS/client. Ngược lại, chỉ nhìn thấy tệp thường không chứng minh máy thuộc mô hình thủ công: có chương trình ghi trực tiếp tệp thường.

### 8.4. Nếu chỉ sửa DNS công cộng rồi tên nội bộ mất

DNS công cộng có thể phân giải tên Internet nhưng không biết vùng riêng. Nếu máy cần cả hai, kiểm tra DNS nội bộ có chuyển tiếp phù hợp hoặc cấu hình split DNS của VPN. Đừng ghép server ngẫu nhiên rồi kỳ vọng truy vấn tên nội bộ sẽ luôn rơi vào server biết vùng.

Việc một website công cộng vào được không xác nhận danh tính, registry gói nội bộ, kho mã hoặc dịch vụ doanh nghiệp đã hoạt động. Trong tiêu chí kiểm tra, phải có ít nhất tên nội bộ thật mà hệ thống cần nếu môi trường có tên nội bộ.

## 9. Bảng chẩn đoán nhanh

| Quan sát | Giả thuyết cần kiểm tra | Hành động tiếp theo |
| --- | --- | --- |
| Đổi tệp xong, nối Wi-Fi lại mất giá trị | Profile hoặc DHCP tái tạo DNS | Tìm profile/nguồn đang sở hữu |
| Reboot quay về cấu hình cũ | Nguồn lưu chưa đổi hoặc công cụ triển khai tạo lại | Đọc source và vòng đời quản lý |
| Chỉ thấy 127.0.0.53 | Stub có thể hoạt động đúng | Đọc resolved status và kiểm tra listener khi cần |
| Symlink trỏ /run nhưng đích không có | Dịch vụ không tạo runtime hoặc liên kết sai chế độ | Xác nhận thiết kế trước khi sửa |
| DNS upstream đúng nhưng tên nội bộ sai | Domain routing, vùng DNS, VPN hoặc cache | Hỏi đúng server và so đường resolver |
| Dig trực tiếp được, getent không được | NSS/resolver chọn nguồn khác | Đọc NSS, hosts và trạng thái per-link |
| Getent được, dig đến upstream NXDOMAIN | Dữ liệu cục bộ hoặc câu hỏi khác | Xác định nguồn câu trả lời |
| Đã bỏ DHCPv4 DNS nhưng còn server khác | DHCPv6, RA, VPN, global hoặc link khác | Kiểm kê mọi nguồn; đừng tắt IPv6 tùy tiện |
| Nguồn mới đúng, runtime cũ | Chưa áp dụng đúng profile/backend | Áp dụng bằng công cụ sở hữu có kế hoạch |
| Runtime mới đúng, reboot mất | Chỉ có lệnh runtime hoặc nguồn bị sinh lại | Đưa thay đổi vào nguồn lâu dài |
| Container lỗi, host được | DNS namespace/runtime khác | Kiểm tra trong container và cấu hình mạng của nó |
| Nameserver mới không liên lạc được | Sai địa chỉ, thiếu route hoặc dịch vụ/filter | Kiểm tra đường IP và server trước search domain |

Bảng đưa điểm bắt đầu, không phải kết luận tự động. Ghi thời điểm, giao diện, tên truy vấn và server dùng trong mỗi phép thử. Một lỗi cũ ở log không nhất thiết là nguyên nhân của thay đổi hiện tại.

## 10. Bài thực hành và câu hỏi

### Bài thực hành — Truy nguồn trước, sửa đúng nơi

Dùng một VM Ubuntu lab có cấu hình DNS và console. Không bắt buộc máy phải dùng đúng chế độ stub; bước đầu là xác định mô hình thực tế.

Yêu cầu:

1. Phân loại /etc/resolv.conf: tệp thường hay symlink, đích và bên quản lý.
2. Ghi resolver/backend cùng đường ứng dụng kiểm tra sẽ sử dụng.
3. Chỉ rõ nguồn lâu dài: tệp/profile/chính sách upstream cụ thể.
4. Viết mục tiêu DNS, search/routing domain và nguồn tự động cần giữ/bỏ.
5. Sao lưu đúng nguồn và cấu trúc liên quan.
6. Thay một cấu hình được cấp thông số, áp dụng có đường phục hồi.
7. Kiểm tra nguồn, runtime, client và dịch vụ.
8. Kiểm tra lại sau một sự kiện tái cấu hình phù hợp.
9. Ghi kết quả và hoàn tác trong lab nếu yêu cầu thực hành cần nhánh phục hồi.

Không dựng kết quả thành công nếu thiếu DNS thật hoặc bản ghi. Có thể hoàn thành phần phân loại và chỉ rõ các kiểm tra chưa đủ điều kiện, nhưng phải ghi giới hạn ấy.

### Tình huống A — Stub không đổi

Sau khi sửa DNS trong đúng YAML và áp dụng, resolvectl status cho thấy hai DNS nội bộ mới. Tên lab phân giải đúng, nhưng /etc/resolv.conf vẫn chứa 127.0.0.53.

Đây có đủ để kết luận sửa DNS thất bại không? Cần kiểm tra thêm gì để xác nhận tính bền vững?

### Tình huống B — Tệp thường bị ghi lại

/etc/resolv.conf là tệp thường. Người quản trị sửa trực tiếp, DNS dùng được tạm thời; khi kích hoạt lại profile NetworkManager, nội dung bị thay.

Vì sao “tệp thường” chưa đủ để coi đây là nguồn lâu dài? Nguồn nào cần đọc tiếp?

### Tình huống C — DNS từ nguồn khác

Một máy đã bỏ DNS DHCPv4 trên card LAN, nhưng resolver vẫn có DNS IPv6 và DNS của VPN. Người vận hành định tắt toàn bộ IPv6 và thay resolv.conf bằng DNS công cộng.

Hãy nêu các thiếu sót trong cách suy luận. Muốn bỏ một nguồn DNS nhưng giữ kết nối thì phải làm rõ điều gì?

### Tình huống D — VPN và tệp upstream phẳng

Laptop dùng DNS doanh nghiệp trên VPN cho lab.example.test. Người quản trị thay đường stub bằng tệp liệt kê upstream vì cho rằng đó là “DNS thật”.

Vì sao thay đổi này có thể làm một số client xử lý tên nội bộ khác trước? Cần kiểm tra trên những lớp nào?

### Tình huống E — Chỉ dùng lệnh runtime

Trong ca độc lập, người học dùng resolvectl để đặt DNS theo link. Mọi truy vấn hiện tại thành công, nhưng sau reboot giá trị không còn.

Điều đó có đủ để nói resolvectl bị lỗi không? Bước còn thiếu để cấu hình lâu dài là gì?

### Tình huống F — Host và container

Host dùng stub 127.0.0.53. Người học chép tệp ấy vào container có namespace mạng riêng nhưng không có stub trên địa chỉ đó. DNS trong container không dùng được.

Vì sao địa chỉ loopback giống nhau không chỉ đến cùng một resolver? Nguồn nào cần được quản lý thay cho việc chép tệp host?

## 11. Gợi ý tự đối chiếu

### Đáp án A

Chưa có bằng chứng thất bại. Trong mô hình stub, client vẫn hỏi 127.0.0.53 trong khi resolved sử dụng upstream mới. Cần xác nhận nguồn lưu đúng và lặp lại kiểm tra sau sự kiện tái cấu hình đã chọn; kiểm tra cả tên nội bộ và đường ứng dụng dùng.

### Đáp án B

Một chương trình có thể ghi trực tiếp tệp thường. Cần đọc đúng profile, DNS plugin/rc-manager và nguồn tự động của NetworkManager, đồng thời xác định profile có do công cụ khác sinh không. Sửa tại nguồn quản lý ấy rồi áp dụng và kiểm chứng, thay vì ép tệp bất biến.

### Đáp án C

DNS có thể đến từ nhiều giao thức và nhiều link. Bỏ DNS DHCPv4 chỉ kiểm soát nguồn ấy. Tắt IPv6 toàn bộ hoặc thay tệp phẳng có thể ảnh hưởng route, VPN và tên nội bộ vượt mục tiêu.

Cần xác định server đến từ DHCPv6, RA, VPN hay cấu hình global; xác định yêu cầu của từng nguồn và chọn cơ chế hỗ trợ để bỏ đúng phần DNS. Giữ địa chỉ/route cần thiết và kiểm tra kết nối sau thay đổi.

### Đáp án D

Tệp phẳng không biểu diễn đầy đủ DNS theo link/domain. Client đọc trực tiếp upstream có thể bỏ qua lựa chọn miền/link mà stub/resolver trước đó thực hiện. Cần kiểm tra chế độ liên kết, trạng thái DNS per-link, domain routing, route IP đến DNS và hành vi của chính client.

Không kết luận từ việc một tên Internet công cộng còn phân giải được. Tên nội bộ theo VPN là tiêu chí bắt buộc của tình huống.

### Đáp án E

Không đủ. Lệnh runtime không tự tạo nguồn lưu qua vòng đời máy. Cần đưa chính sách vào đúng YAML/profile/cấu hình resolver được quản lý, áp dụng bằng chủ sở hữu, rồi kiểm tra lại sau sự kiện.

Nếu phải bỏ phép thử tạm, dùng quy trình đưa nguồn quản lý áp dụng lại và xác nhận runtime, thay vì giả định mọi lệnh revert phục hồi một snapshot cũ.

### Đáp án F

Loopback thuộc namespace mạng nơi client chạy. Trong container riêng, 127.0.0.53 là địa chỉ cục bộ của container; không tự trỏ sang host. Cần quản lý DNS qua cấu hình runtime/network của container và kiểm tra bên trong môi trường đó. Việc host phân giải tốt không chứng minh container đã được cấp đúng đường DNS.

## 12. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Hiểu đối tượng resolv.conf | Loại tệp, đích symlink và chế độ mong muốn đã xác định |
| Biết quyền sở hữu | Có nguồn cụ thể và công cụ tái tạo trạng thái |
| Đúng phạm vi | DNS, search/routing domain và nguồn tự động được giữ/bỏ theo yêu cầu |
| Đúng runtime | Resolver hiện hành nhận đúng cấu hình theo link/global |
| Đúng đường ứng dụng | Phép thử NSS/resolver/DNS trực tiếp được phân biệt |
| Có tính bền vững | Kiểm chứng sau sự kiện phù hợp, không chỉ ngay sau lệnh |
| Có phục hồi | Nguồn và cấu trúc liên kết có thể trả về điểm tốt |
| Giới hạn rõ | Các dịch vụ, DNS hoặc phép thử chưa có điều kiện được ghi riêng |

Báo cáo cần ghi môi trường Ubuntu, backend, resolver, nguồn đã sửa, đối tượng resolv.conf trước/sau và kết quả kiểm tra. Kết luận chính phải trả lời được: **ai sẽ tạo lại DNS khi mạng thay đổi, và họ sẽ tạo lại từ đâu?**
