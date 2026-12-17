# Chẩn đoán lỗi renderer, interface không lên và mất mạng sau reboot

“Mất mạng” là một triệu chứng, chưa phải nguyên nhân. Một máy Ubuntu có thể không thấy NIC, thấy NIC nhưng không có carrier, có địa chỉ nhưng không có route, hoặc đi được bằng IP nhưng không phân giải được tên. Mỗi trường hợp cần một nhánh chẩn đoán khác nhau.

Netplan đứng giữa khai báo YAML và backend quản lý mạng. Vì vậy, cần lần theo chuỗi **nguồn cấu hình → file sinh → renderer → thiết bị → địa chỉ/route/DNS → dịch vụ**. Việc restart mọi dịch vụ mạng hoặc đổi renderer ngay từ đầu dễ làm mất dấu trạng thái ban đầu và có thể cắt phiên quản trị.

Bài này hướng dẫn thu thập bằng chứng trên Ubuntu, phân biệt networkd với NetworkManager, xác định interface không lên ở lớp nào và tìm nguyên nhân cấu hình không tồn tại qua reboot. Các tên interface, địa chỉ và tình huống là ví dụ độc lập.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Mô tả chính xác triệu chứng thay vì chỉ nói “không có mạng”.
- Xác định renderer được khai báo và thành phần thực sự quản lý một interface.
- Phân biệt thiếu thiết bị, DOWN, NO-CARRIER, unmanaged và lỗi địa chỉ.
- Đối chiếu cây YAML hợp nhất, file backend và trạng thái runtime.
- Đọc log đúng boot, đúng dịch vụ và đúng thời điểm.
- Tìm nguyên nhân mất mạng sau reboot mà không tự quy mọi lỗi cho Netplan.
- Chuẩn bị sửa đổi nhỏ có kiểm chứng và xác nhận độ bền qua lần boot sau.

Các lệnh chẩn đoán chính là lệnh đọc. Những thao tác sinh cấu hình, áp dụng, bật dịch vụ hoặc sửa profile sẽ được tách rõ vì chúng thay đổi trạng thái.

Nếu mạng quản trị đã mất, thực hiện từ console của VM, serial console hoặc kênh quản trị độc lập đã được phép dùng. Không yêu cầu bạn chủ động làm hỏng mạng thật để thực hành.

## 1. Định nghĩa triệu chứng trước khi chạy lệnh sửa

Hãy viết một câu có chủ thể, thời điểm và phạm vi:

> Sau reboot lần B, host lab-a vẫn thấy enp1s0 và có carrier, nhưng không có IPv4 trên interface quản trị; cùng bộ YAML đã hoạt động trước reboot.

Câu này hữu ích hơn “Netplan lỗi sau reboot”, vì nó xác định điểm cần so sánh.

### Bảng phân loại nhanh

| Quan sát | Nhánh ưu tiên |
|---|---|
| NIC không có trong `ip link` | Thiết bị/namespace/driver/tên interface |
| Có NIC nhưng thiếu cờ UP | Quản lý link, cấu hình hoặc trạng thái quản trị |
| Có UP nhưng NO-CARRIER | Cáp, vNIC, switch, carrier hoặc lớp dưới |
| networkd báo unmanaged | Không có cấu hình phù hợp hoặc quyền sở hữu khác |
| NetworkManager báo unmanaged | Chính sách quản lý/udev/backend được chọn |
| Link có carrier nhưng không có IP mong muốn | DHCP, địa chỉ tĩnh, match, lớp đặt IP |
| Có IP nhưng không tới đích ngoài subnet | Route/gateway/upstream |
| Đi được bằng IP nhưng lỗi tên | Resolver/DNS/domain và dịch vụ liên quan |
| Sau reboot mất thay đổi | Nguồn bền vững, boot activation, nguồn tự sinh |
| Boot chờ lâu ở wait-online | Điều kiện chờ và interface cần thiết |

Một host có nhiều NIC có thể đồng thời có nhiều trạng thái. Chỉ chẩn đoán đối tượng liên quan đến đường bị lỗi.

### Chọn đích kiểm tra có ý nghĩa

Ghi rõ bạn muốn kiểm tra:

- Một host cùng subnet.
- Gateway nội bộ.
- Máy quản trị ở mạng khác.
- DNS server của môi trường.
- Một dịch vụ cụ thể với tên và cổng đã biết.

Không dùng duy nhất một địa chỉ công cộng để kết luận mọi thành phần Linux đều sai. Mạng lab có thể không được phép ra Internet, và một đích có thể không trả lời ICMP.

### Trước hay sau một tác động?

Ghi lại các sự kiện gần nhất:

| Sự kiện | Điều có thể đổi |
|---|---|
| Reboot | Mất trạng thái tạm, nạp nguồn/driver và thứ tự boot |
| Thay vNIC hoặc clone VM | MAC, tên/slot, profile và attachment |
| Cập nhật gói/kernel | Hành vi driver, tính năng và tên theo policy |
| Sửa YAML | Cây hợp nhất, renderer, match, IP/route |
| Sửa bằng `ip` hoặc `nmcli` | Runtime hoặc profile, tùy lệnh |
| Đổi switch/port group | VLAN, carrier, LACP và chính sách MAC |

Tương quan thời điểm là đầu mối. Nó chưa tự chứng minh sự kiện đó là nguyên nhân.

## 2. Chụp trạng thái ban đầu

Trên đúng host hoặc guest được phép kiểm tra:

```bash
date --iso-8601=seconds
hostname
uptime -s
ip -br link
ip -br addr
ip -4 route show
ip -6 route show
```

Các lệnh giúp ghi thời điểm boot, interface, địa chỉ và route trước khi có thay đổi. Nếu một lệnh không có trên image tối giản, ghi rõ thay vì cài thêm phần mềm giữa lúc thu thập trạng thái ban đầu.

### Giữ rõ phạm vi host, guest và namespace

Interface thấy trong container hoặc namespace riêng không nhất thiết là toàn bộ NIC của host. Một tên `eth0` trong container cũng không tự tương ứng cổng vật lý của host.

Đối với VM, đối chiếu đúng instance, adapter, MAC và port group. Không chọn NIC theo thứ tự dòng hoặc chỉ vì tên có số thấp nhất.

### Thu thập trạng thái dịch vụ bằng lệnh đọc

```bash
systemctl --no-pager --full status systemd-networkd.service
systemctl --no-pager --full status NetworkManager.service
systemctl is-enabled systemd-networkd.service
systemctl is-enabled NetworkManager.service
```

Lệnh status/is-enabled có thể trả mã khác 0 khi unit inactive, disabled hoặc không tồn tại; điều đó là dữ kiện, không có nghĩa phép thu thập thất bại vô dụng.

Không nối chúng thành một chuỗi chỉ chạy tiếp khi lệnh trước thành công, vì như vậy bạn có thể bỏ sót nhánh cần quan sát.

### active khác enabled

| Thuộc tính | Câu hỏi |
|---|---|
| active/inactive/failed | Unit đang ở trạng thái nào? |
| enabled/disabled/static/generated... | Cách unit được liên kết/kích hoạt theo cấu hình là gì? |
| masked | Có chặn việc kích hoạt unit theo cơ chế systemd không? |
| loaded/not-found | Unit có sẵn và nạp được không? |

Một dịch vụ có thể active do được gọi thủ công hoặc qua dependency dù trạng thái enablement không như bạn đoán. Ngược lại, enabled không chứng minh quá trình khởi động thành công hay interface đã có IP. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Không tự chạy `enable --now` cho cả networkd và NetworkManager. Việc ai quản lý interface phải được xác định trước.

### Công cụ status cũng có thể có tác động

`netplan status` tiện để tổng hợp runtime ở các phiên bản hỗ trợ. Tuy nhiên, tài liệu hiện hành cho biết nó phụ thuộc networkd làm nguồn dữ liệu và có thể thử khởi động networkd nếu không bị masked. [Tài liệu netplan status](https://netplan.readthedocs.io/en/stable/netplan-status/).

Vì mục tiêu ban đầu là chụp trạng thái chưa can thiệp, bài ưu tiên `ip`, `systemctl status` và công cụ của backend đang chạy. Không dùng mọi lệnh có chữ status như thể tất cả đều hoàn toàn không tác động.

## 3. Chuỗi bằng chứng của Netplan

```text
YAML nguồn và công cụ tạo nguồn
           |
           v
Cây Netplan hợp nhất
           |
           v
File backend được sinh
           |
           v
Backend nhận và chọn cấu hình
           |
           v
Link / địa chỉ / route / DNS
           |
           v
Kết nối và dịch vụ đầu cuối
```

Để kết luận “renderer sai”, phải chỉ ra sự khác nhau giữa ý định, khai báo và thành phần thực tế. Một dòng unmanaged trong công cụ của backend không sở hữu thiết bị có thể hoàn toàn bình thường.

### Mỗi công cụ trả lời một câu hỏi

| Nguồn | Câu hỏi chính |
|---|---|
| `netplan get` | Netplan hiểu khai báo đã hợp nhất là gì? |
| File `.network`/`.netdev`/`.link` | networkd/udev sẽ nhận bản dịch nào? |
| File `.nmconnection` | NetworkManager có profile nào ở lớp file? |
| `networkctl status` | networkd thấy và quản lý link ra sao? |
| `nmcli device show` | NetworkManager thấy thiết bị ra sao? |
| `ip link/addr/route` | Kernel đang có đối tượng và trạng thái gì? |
| Journal đúng boot | Đã xảy ra sự kiện/lỗi nào trong lần khởi động đó? |

Không dùng câu trả lời ở một dòng để thay thế mọi dòng còn lại.


## 4. Đọc nguồn hiệu lực trước khi đổi renderer

### Xem cây hợp nhất

```bash
sudo netplan get
```

Đây là góc nhìn khai báo hợp nhất, không phải bằng chứng rằng các giá trị đã được áp dụng. [Tài liệu netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Đối với một Ethernet:

```bash
sudo netplan get ethernets.enp1s0
```

Nếu định nghĩa dùng ID logic khác tên runtime, truy vấn đúng ID trong cây cấu hình. Đừng coi một nhánh không tồn tại là bằng chứng kernel không có interface.

### Renderer có thể nằm ở nhiều phạm vi

Ví dụ để phân tích:

```yaml
network:
  version: 2
  renderer: NetworkManager
  ethernets:
    enp1s0:
      renderer: networkd
      dhcp4: true
```

Dù renderer toàn cục là NetworkManager, định nghĩa này chỉ định networkd cho `enp1s0`. Phải đọc đúng phạm vi thay vì chỉ grep dòng renderer đầu tiên.

Netplan cho phép chọn renderer ở phạm vi mạng, loại thiết bị hoặc định nghĩa cụ thể; tính năng của từng thuộc tính còn phụ thuộc backend/phiên bản. [Tham chiếu renderer của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/#properties-for-all-device-types).

Không đổi renderer chỉ vì một máy là “server” hay “desktop”. Đọc cấu hình và chủ sở hữu thiết bị thực tế.

### Liệt kê nguồn trong đúng phạm vi

Tập đầu vào thông thường có thể ở:

```text
/lib/netplan/*.yaml
/etc/netplan/*.yaml
/run/netplan/*.yaml
```

Khi được phép xem cấu hình trên máy:

```bash
sudo find /lib/netplan /etc/netplan /run/netplan \
  -maxdepth 1 -type f -name '*.yaml' -print
```

Một thư mục không tồn tại có thể sinh thông báo riêng. Ghi lại và đối chiếu môi trường; không tạo cấu hình mới chỉ để các đường dẫn đều có dữ liệu.

Với file cùng tên, `/run` che `/etc` và `/etc` che `/lib`. Với tên khác nhau, thứ tự tên được dùng để xử lý; scalar có thể bị thay, danh sách có thể được nối. [Quy tắc nhiều file Netplan](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

Một file backup vẫn có đuôi `.yaml` trong thư mục nguồn có thể tiếp tục tham gia hợp nhất. Không mặc định chữ backup trong tên đã vô hiệu hóa nó.

### Kiểm tra đúng thiết bị được chọn

Ví dụ:

```yaml
ethernets:
  management-nic:
    match:
      macaddress: "52:54:00:12:34:56"
    dhcp4: true
```

`management-nic` là ID cấu hình. Không có `set-name` thì riêng ID đó không yêu cầu Linux đổi tên runtime thành management-nic.

Nếu VM đã thay adapter và MAC permanent đổi, match cũ có thể không chọn thiết bị mới. Cần đối chiếu inventory và loại địa chỉ, không tự sửa MAC hoạt động chỉ để làm bảng khớp.

Nếu cùng lúc có `match.name` và `match.macaddress`, các điều kiện được chỉ định phải cùng thỏa. Một tên cũ có thể loại thiết bị dù MAC đúng.

## 5. Nhánh networkd: dịch vụ chạy nhưng interface chưa được quản lý

### Bắt đầu từ công cụ của networkd

```bash
networkctl --no-pager list
networkctl --no-pager status enp1s0
journalctl -b -u systemd-networkd.service \
  --no-pager -n 180
```

Thay tên bằng tên runtime đã xác nhận. Nếu networkd không chạy và thiết kế dùng NetworkManager, không khởi động nó chỉ để công cụ có kết quả đẹp.

Trong `networkctl`, operational state và setup state là hai góc nhìn khác nhau. Ví dụ carrier phản ánh một mức sẵn sàng của link, còn unmanaged nói networkd không quản lý cấu hình link đó. [Tài liệu networkctl](https://www.freedesktop.org/software/systemd/man/latest/networkctl.html).

### unmanaged có thể là bình thường

Một interface do NetworkManager quản lý có thể không được networkd cấu hình. Điều đó không tự là lỗi.

Với một interface được **dự kiến** giao cho networkd, unmanaged là lý do để kiểm tra:

- Có định nghĩa Netplan chọn đúng thiết bị không?
- Renderer hiệu lực đúng chưa?
- File backend đã được tạo ở đúng root không?
- Điều kiện match có thỏa không?
- Có chính sách quyền sở hữu khác đang loại thiết bị không?

Cần viết rõ “unmanaged bởi networkd” thay vì “không có ai quản lý” cho tới khi đã kiểm tra cả hệ thống sở hữu.

### File sinh tồn tại chưa chứng minh nó được chọn

Các file networkd thường nằm trong `/run/systemd/network` khi được Netplan sinh. Cấu hình trực tiếp khác có thể ở `/etc/systemd/network` hoặc vị trí hệ thống.

Đọc danh sách trước:

```bash
sudo find /run/systemd/network /etc/systemd/network \
  -maxdepth 2 -type f -print
```

Sau đó mở đúng file liên quan đã thấy. Không xóa mọi file trong các thư mục này để loại xung đột.

networkd xử lý file `.network` theo thứ tự tên và chọn file phù hợp đầu tiên; file cùng tên còn có quy tắc ưu tiên vị trí. Một file trực tiếp khác có thể tác động tới kết quả được chọn. [Tài liệu systemd.network](https://www.freedesktop.org/software/systemd/man/latest/systemd.network.html).

### Đọc Match và dấu hiệu file được dùng

Trong output `networkctl status`, khi phiên bản hiển thị đường dẫn network file/link file, dùng dữ kiện đó để đối chiếu. Nếu không có, kết hợp log và danh sách file.

Một cấu hình IP đúng nằm trong file không được chọn không làm runtime nhận IP đó.

Đừng chỉ grep thấy địa chỉ đúng trong `/run` rồi kết luận daemon hỏng. Hãy xác định nó có phải file đúng cho interface và đúng lần sinh hay không.

### failed hoặc configuring kéo dài

Nếu setup state cho thấy thất bại hoặc đang cấu hình lâu, đọc log theo thời điểm. Phân biệt:

| Dữ kiện | Hướng điều tra |
|---|---|
| Không match file | Nguồn/renderer/định danh |
| Không tạo được thiết bị ảo | Tham chiếu, loại thiết bị, khả năng kernel/backend |
| Chờ DHCP | Carrier, VLAN, DHCP server và profile |
| Địa chỉ tĩnh không hợp lệ/không thêm được | Giá trị, xung đột hoặc lỗi kernel/backend được log |
| Thiết bị thấp hơn chưa sẵn | Bond/VLAN/bridge theo thứ tự |
| File khác được chọn | Thứ tự và nguồn sở hữu cấu hình trực tiếp |

Không dùng restart như một phép thử thay cho việc đọc nhóm lỗi.

## 6. Nhánh NetworkManager: device, profile và quyền quản lý

### Chụp trạng thái thiết bị và kết nối

```bash
nmcli general status
nmcli device status
nmcli device show enp1s0
nmcli connection show
nmcli connection show --active
journalctl -b -u NetworkManager.service \
  --no-pager -n 180
```

Các nhóm `show`/`status` ở đây đọc dữ liệu; các lệnh `up`, `down`, `connect` hoặc `disconnect` có tác động và không thuộc bước chụp ban đầu. [Tài liệu nmcli](https://networkmanager.dev/docs/api/latest/nmcli.html).

Nếu daemon không chạy, công cụ có thể báo lỗi kết nối. Ghi lỗi đó cùng trạng thái systemd, không kết luận NIC không tồn tại.

### Phân biệt các đối tượng

| Từ trong NetworkManager | Ý nghĩa cần giữ riêng |
|---|---|
| Device | Thiết bị/interface mà daemon thấy |
| Connection/profile | Bộ thiết lập mạng |
| Connection ID | Tên profile do người dùng/hệ thống đặt |
| UUID | Định danh profile |
| Active connection | Profile đang được dùng trên thiết bị cụ thể |

Profile tên Management có thể gắn với `enp7s0`. Tên profile không chứng minh vai trò port group hoặc tên runtime.

Dùng UUID khi cần phân biệt những profile có tên hiển thị giống nhau.

### unmanaged khác disconnected

Một device unmanaged bị loại khỏi quyền quản lý của NetworkManager theo một nguyên nhân. Một device disconnected có thể vẫn được quản lý nhưng chưa có profile hoạt động.

Không chữa cả hai bằng cùng lệnh “managed yes”. Trước hết đọc lý do ở device/log và nguồn chính sách.

Nguyên nhân cần kiểm tra gồm cấu hình NetworkManager, thuộc tính udev, renderer/ownership được chọn và các chính sách do gói hoặc quản trị viên đặt. Tài liệu mô tả nhiều nguồn cấu hình và quy tắc unmanaged, nên một thay đổi runtime không phải lúc nào cũng ghi đè mọi loại loại trừ. [Tài liệu NetworkManager.conf](https://networkmanager.dev/docs/api/latest/NetworkManager.conf.html).

### Profile có nhưng không tự kích hoạt sau boot

Đọc profile cụ thể bằng UUID đã lấy từ danh sách:

```bash
nmcli connection show uuid UUID_CUA_PROFILE
```

`UUID_CUA_PROFILE` là chỗ thay bằng giá trị thật, không phải chuỗi cần chạy nguyên xi.

Kiểm tra các thuộc tính liên quan:

- Interface name hoặc MAC ràng buộc còn đúng không.
- Autoconnect có được bật theo yêu cầu không.
- Có nhiều profile cạnh tranh trên cùng device không.
- Quan hệ controller/port của bridge hoặc bond có đúng không.
- Có phụ thuộc secret hoặc phiên người dùng làm profile chưa sẵn sàng không.

Autoconnect là chính sách kích hoạt profile trong điều kiện thích hợp; nó không tạo carrier hoặc bỏ qua mọi lỗi. [Thuộc tính connection của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-connection.html).

### Keyfile không được nạp hoặc sai quyền

Profile sinh có thể nằm dưới `/run/NetworkManager/system-connections`, trong khi profile bền vững trực tiếp có thể ở các vị trí khác được hỗ trợ.

NetworkManager có yêu cầu quyền file chặt chẽ vì profile có thể chứa secret. Một file có nội dung trông đúng nhưng quyền không phù hợp có thể bị bỏ qua. [Tài liệu keyfile NetworkManager](https://networkmanager.dev/docs/api/latest/nm-settings-keyfile.html).

Đọc quyền của đúng file đã xác định:

```bash
sudo stat -c '%a %U:%G %n' /duong/dan/profile-da-xac-dinh.nmconnection
```

Không dùng chmod 777 để chữa. Không sửa file sinh để tuyên bố nguồn Netplan đã được sửa bền vững. Việc reload/kích hoạt profile, nếu cần, là bước thay đổi sau khi đã xác định nguyên nhân.

### Hai daemon cùng active chưa chứng minh xung đột

Một hệ thống có thể chia thiết bị cho nhiều backend. Cần xác định quyền quản lý **trên cùng interface**, không chỉ đếm dịch vụ.

Xung đột đáng điều tra là hai cấu hình/daemon cùng cố áp địa chỉ, route hoặc quản lý cùng link ngoài ý định. Hãy dùng log, file được chọn và active profile để chứng minh.

Đừng mask cả một backend chỉ vì nó không sở hữu NIC đang xét; nó có thể phục vụ NIC khác.


## 7. Interface không lên: tách tên, trạng thái quản trị và carrier

### Không có tên trong ip link

Nếu cấu hình nhắc `enp1s0` nhưng không thấy tên đó:

```bash
ip -br link
ip -d link show
uname -r
journalctl -k -b --no-pager -n 180
```

Câu hỏi theo thứ tự:

1. Có đang ở đúng host/guest/namespace không?
2. NIC/vNIC còn được gắn và bật kết nối ở nền tảng không?
3. Thiết bị có xuất hiện dưới một tên khác không?
4. Driver có nhận thiết bị và có lỗi trong log kernel không?
5. Một chính sách đổi tên hoặc thay đổi slot/MAC có liên quan không?

Không tạo một dummy interface trùng tên để làm Netplan hết thiếu thiết bị. Dummy không thay thế uplink thật.

Nếu có `lspci`/`lsusb`, các công cụ này có thể giúp đối chiếu phần cứng; việc một thiết bị bus tồn tại vẫn chưa chứng minh driver mạng đã tạo interface.

Không reload driver hoặc thay kernel ngay khi chưa xác định đúng thiết bị. Những thao tác đó có thể ảnh hưởng nhiều cổng cùng driver.

### Có tên nhưng trạng thái DOWN

Đọc chi tiết:

```bash
ip link show dev enp1s0
```

Phân biệt cờ trong dấu `<...>` với trường `state`. Cờ `UP` nói trạng thái quản trị được bật; điều đó chưa chứng minh lớp dưới có thể truyền dữ liệu.

Nếu thiếu UP, kiểm tra backend có quản lý và có chủ đích kích hoạt interface không. Một thiết bị được giữ manual/down theo chính sách cũng khác một thiết bị bị lỗi.

Không dùng một lần `ip link set ... up` làm kết luận cấu hình boot đã đúng. Lệnh đó thay runtime và có thể che vấn đề kích hoạt sau reboot.

### UP nhưng NO-CARRIER hoặc LOWERLAYERDOWN

Các trạng thái này hướng tới lớp dưới:

| Đối tượng | Điều cần đọc tiếp |
|---|---|
| Ethernet vật lý | Cáp, cổng switch, trạng thái admin upstream, module/quang |
| vNIC | Attached/connected, mạng ảo/port group, trạng thái adapter |
| VLAN | Parent có link và VLAN upstream phù hợp không |
| Bond | Thành viên, mode, monitor và partner |
| Bridge | Cổng thành viên, trạng thái và topology |

`LOWER_UP` phản ánh tín hiệu carrier từ driver. `LOWERLAYERDOWN` có thể xuất hiện ở một interface xếp trên link thấp hơn đang down. Kernel phân biệt administrative state và operational state, nên một chữ “UP” ở một chỗ không đủ diễn giải toàn bộ link. [Tài liệu operational states của Linux](https://docs.kernel.org/networking/operstates.html).

Nếu có `ethtool` hỗ trợ:

```bash
ethtool enp1s0
```

Chỉ đọc thông tin link. Không tự restart auto-negotiation, chạy self-test hoặc đổi tốc độ/duplex khi bước hiện tại mới là quan sát.

### UNKNOWN không luôn là lỗi

Loopback và một số thiết bị ảo có thể báo operational state UNKNOWN. Điều này không tự đồng nghĩa không dùng được.

Cần diễn giải theo loại thiết bị, cờ, cấu trúc phía dưới và trạng thái cấu hình. Đừng áp kỳ vọng của cổng Ethernet vật lý lên mọi interface logic.

### Wi-Fi là một nhánh khác

Wi-Fi cần thêm trạng thái radio, association và xác thực. Một interface xuất hiện nhưng chưa kết nối access point không cùng nhóm với Ethernet bị rút cáp.

Đọc trạng thái thiết bị/profile và log của backend. Không thay SSID, mật khẩu hoặc mở mạng chỉ để có IP trong lúc chẩn đoán. Bài dùng các ví dụ Ethernet để giữ chuỗi phân tích rõ ràng.

## 8. Link có nhưng IP hoặc đường đi không đúng

### Không có IP trên cổng thấp hơn có thể là đúng

Ví dụ:

```text
enp1s0/enp2s0 -> bond0 -> vlan120 -> br120 -> IP host
```

IP nằm trên `br120`. Không có IP trên `enp1s0` không chứng minh cổng chưa được dùng.

Đọc cấu trúc:

```bash
ip -d link show
ip link show master bond0
ip link show master br120
cat /proc/net/bonding/bond0
bridge link show
```

Các lệnh chỉ phù hợp khi những đối tượng ấy thực sự tồn tại. Nếu máy không có bond, không cần tạo bond để làm theo danh sách.

### DHCP không hoàn tất

Cần nối các dữ kiện:

- Backend có profile/khai báo bật DHCP ở đúng lớp không?
- Có carrier và đúng VLAN không?
- Log có cho thấy tiến trình chờ, nhận hoặc mất lease không?
- DHCP server của mạng đó có sẵn và cho phép client không?
- Sau thay vNIC, MAC/client identity có khác với reservation hoặc chính sách không?

Không chạy thêm `dhclient` độc lập để đua với backend đang quản lý. Một IP được cấp bởi một client tạm thời có thể làm phiên hiện tại chạy nhưng khiến trạng thái khó hiểu hơn sau reboot.

Đừng gán tĩnh một IP đoán từ máy bên cạnh. Cần địa chỉ được cấp và thông số mạng chính xác.

### Địa chỉ link-local không thay địa chỉ mong muốn

Một địa chỉ IPv6 bắt đầu bằng `fe80::` hoặc IPv4 link-local không chứng minh host đã nhận đúng IP quản trị.

Ngược lại, có một địa chỉ link-local không tự là lỗi nếu thiết kế cho phép nó. So với yêu cầu của interface cụ thể.

`dhcp6: false` không tự có nghĩa mọi cơ chế IPv6 như RA hoặc link-local đều bị tắt. Đọc các thuộc tính riêng và chính sách IPv6 của môi trường trước khi thay đổi.

### Có IP nhưng route tới đích sai

```bash
ip -4 route show
ip -6 route show
ip route get 192.0.2.20
```

`192.0.2.20` là máy quản trị minh họa; thay bằng đích thực sự của môi trường.

Đọc interface ra, next hop và địa chỉ nguồn được chọn. Một default route đúng với một mạng chưa chắc phù hợp đường về của phiên quản trị ở mạng khác.

Nếu có policy routing:

```bash
ip rule show
ip route show table all
```

Không sửa metric hoặc thêm default route mới trước khi biết các bảng/quy tắc hiện tại. Một route mới có thể khiến một đích chạy được nhưng làm đường khác sai.

### Neighbor và gateway

```bash
ip neigh show dev enp1s0
```

Dùng đúng interface lớp 3. Với IP trên bridge, đọc neighbor ở bridge tương ứng.

Trạng thái neighbor là một dữ kiện về liên lạc lớp gần; cần diễn giải cùng traffic và thời điểm. Không flush bảng neighbor để làm phép chẩn đoán đầu tiên, vì đó là thay đổi trạng thái.

### Đi được bằng IP nhưng lỗi tên

Nếu dùng systemd-resolved:

```bash
resolvectl status
resolvectl status enp1s0
```

Đọc DNS theo link, domain và chính sách resolver. [Tài liệu resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

Đối với một tên nội bộ đã biết:

```bash
getent ahosts may-chu-noi-bo.lab.example
```

Tên này là ví dụ, không phải một dịch vụ công cộng được bảo đảm có thật. Thay bằng tên được môi trường cung cấp.

Không tự thay `/etc/resolv.conf` thành một file DNS công cộng cố định. Trước hết xác định file đó do thành phần nào quản lý, có split DNS hay domain nội bộ nào cần giữ không.

### SSH lỗi chưa chứng minh interface down

Nếu IP/route có vẻ đúng nhưng không mở được một dịch vụ:

- Dịch vụ đích có chạy và lắng nghe không?
- Có firewall hoặc chính sách mạng trên đường đi không?
- Địa chỉ IP của host có đổi do DHCP không?
- Đường về có dùng đúng route không?
- Chỉ kết nối cũ lỗi hay một phiên mới cũng lỗi?

Không tắt toàn bộ firewall để thử. Chọn phép kiểm tra hẹp theo dịch vụ và bằng chứng.


## 9. Mất mạng sau reboot: so sánh hai lần boot

Reboot là một ranh giới kiểm tra tính bền vững. Nó làm lộ khác biệt giữa “đã sửa để phiên hiện tại chạy” và “nguồn có thể tái tạo đúng trạng thái”.

### Chốt boot đang xem

```bash
journalctl --list-boots
journalctl -b -u systemd-networkd.service --no-pager -n 180
journalctl -b -u NetworkManager.service --no-pager -n 180
```

Nếu journal còn giữ boot trước:

```bash
journalctl -b -1 -u systemd-networkd.service \
  --no-pager -n 180
journalctl -b -1 -u NetworkManager.service \
  --no-pager -n 180
```

`-b` chọn boot hiện tại; `-b -1` là boot trước trong dữ liệu còn lưu. Nếu không có log cũ, không kết luận boot trước không có lỗi. Có thể journal chưa được lưu bền vững hoặc đã xoay/xóa theo chính sách. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Dùng cùng chuẩn thời gian khi so log với sự kiện hypervisor hoặc hệ thống quản lý. Nếu đồng hồ chưa đồng bộ lúc đầu boot, cần diễn giải timestamp thận trọng.

### Một bảng so sánh hữu ích

| Dữ kiện | Trước reboot | Sau reboot |
|---|---|---|
| Tên/MAC của NIC đích | | |
| Kernel/driver liên quan | | |
| Cây Netplan hợp nhất | | |
| File nguồn và checksum nếu có | | |
| Renderer dự kiến/thực tế | | |
| Unit active/enablement | | |
| Active profile hoặc network file | | |
| IP/prefix | | |
| Route tới máy quản trị | | |
| DNS/domain | | |
| Upstream attachment/VLAN | | |

Chỉ so những thông tin cùng loại. IP DHCP mới khác IP cũ không tự có nghĩa Linux mất mạng; máy quản trị có thể đang tìm một địa chỉ không còn được cấp.

### Nguyên nhân A: chỉ sửa runtime

Các thao tác như thêm IP hoặc route bằng `ip` không tự tạo khai báo Netplan bền vững. Sau reboot, kernel dựng lại trạng thái từ các nguồn được quản lý.

Tương tự, không thể nói mọi lệnh `nmcli` đều tạm thời: có lệnh sửa profile lưu trên đĩa, có chế độ tạm hoặc chỉ tác động phiên đang chạy. Cần xem đúng lệnh đã dùng và nơi profile được lưu.

Dấu hiệu điển hình là runtime trước reboot có một giá trị nhưng nguồn hợp nhất không hề khai báo nó và không có nguồn quản lý khác tạo lại.

Hướng sửa là đưa ý định đúng vào nguồn có chủ sở hữu, kiểm tra và triển khai; không thêm một lệnh khởi động tùy tiện để che một cấu hình chưa hiểu.

### Nguyên nhân B: sửa file sinh ở /run

Các file backend trong `/run` là dữ liệu runtime được sinh lại theo vòng đời boot. Nếu bạn từng sửa trực tiếp một file `.network` hoặc `.nmconnection` ở đó, thay đổi có thể biến mất khi được tạo lại.

Câu hỏi cần trả lời:

1. File nào đã được sửa?
2. Nó là nguồn bền vững hay đầu ra?
3. Ai tạo lại nó?
4. Nguồn hiện tại có diễn đạt thay đổi mong muốn không?

Không copy file sinh ngược vào một thư mục bất kỳ để “giữ lại” khi chưa xác định cơ chế quản lý. Chọn một nguồn cấu hình nhất quán và sửa tại đó.

### Nguyên nhân C: nguồn bị công cụ khác tạo lại

Cloud-init, công cụ quản lý cấu hình hoặc image có thể là chủ sở hữu cấu hình mạng. Chú thích trong file là một manh mối; log và lịch sử thay đổi mới giúp xác nhận sự kiện.

Nếu có cloud-init:

```bash
cloud-init status --long
```

Lệnh báo trạng thái cloud-init, không tự chứng minh chính nó đã ghi đè một file cụ thể. [Tài liệu trạng thái cloud-init](https://docs.cloud-init.io/en/latest/howto/status.html).

Cloud-init có thể lấy cấu hình mạng từ datasource, cấu hình hệ thống hoặc kernel command line theo quy tắc của nó. [Tài liệu cấu hình mạng cloud-init](https://docs.cloud-init.io/en/latest/reference/network-config.html).

Không dùng giả định “cloud-init luôn ghi lại mọi cấu hình ở mỗi reboot”. Hành vi cụ thể phụ thuộc datasource, giai đoạn và môi trường. Cần chứng minh file/giá trị nào thay đổi và sự kiện nào tạo nó.

Không chạy `cloud-init clean`, ép chạy lại cloud-init hoặc vô hiệu hóa toàn bộ cloud-init để làm phép thử đầu tiên. Những thao tác đó có phạm vi vượt một NIC và có thể tái chạy nhiều cấu hình khác.

### Nguyên nhân D: tên/MAC hoặc attachment thay đổi

Reboot có thể trùng với thay adapter, thay slot, clone hoặc một thay đổi nền tảng. So:

- Tên runtime.
- MAC hiện tại và permanent khi có.
- Path/bus/driver.
- MAC/attachment trên hypervisor hoặc cloud.
- Điều kiện match và ràng buộc profile.

Tên giữ nguyên không chứng minh cùng vNIC; MAC giữ nguyên cũng không chứng minh cùng port group. Cần đối chiếu cả thiết bị và mạng được nối.

Không sửa tất cả định nghĩa thành một mẫu tên rộng để “match được đâu cũng được”. Cách đó có thể cấu hình nhầm NIC dữ liệu thành NIC quản trị.

### Nguyên nhân E: backend không được kích hoạt như dự kiến

Trước reboot, backend có thể từng được start thủ công. Sau reboot, cơ chế kích hoạt khác với kỳ vọng hoặc unit bị masked/failed.

Đọc trạng thái unit, dependency/drop-in liên quan nếu có và log đúng boot. Một unit disabled không luôn là nguyên nhân duy nhất, vì nó còn có thể được kích hoạt qua dependency hoặc generator.

Chỉ đề xuất thay đổi enablement sau khi biết kiến trúc của image/gói và backend phải sở hữu interface nào. Không bật cả hai dịch vụ để thử.

### Nguyên nhân F: profile không autoconnect hoặc chọn profile khác

NetworkManager có thể có một profile bạn từng kích hoạt thủ công nhưng không tự kích hoạt ở boot, hoặc có một profile khác được chọn.

Đối chiếu UUID, device, autoconnect, priority, các điều kiện thiết bị và quan hệ bridge/bond. Tên profile giống nhau không đủ để nhận diện.

Việc bạn chạy `nmcli connection up` và mạng xuất hiện chỉ là một bằng chứng về kích hoạt thủ công; cần giải quyết nguyên nhân vì sao boot không chọn hoặc không hoàn tất đúng profile.

### Nguyên nhân G: đường mạng khởi động chậm hơn dịch vụ

Nếu network có sau một lúc nhưng dịch vụ đã khởi động sớm rồi thất bại, lỗi có thể là dependency/readiness hoặc cơ chế retry của dịch vụ.

Đừng thêm sleep cố định vào boot trước khi đo mốc xuất hiện link, IP và thời điểm dịch vụ cần mạng. Một khoảng chờ đủ hôm nay có thể thiếu ở lần boot khác.

Cần phân biệt “host không bao giờ có mạng” và “dịch vụ không phục hồi khi mạng tới muộn”.

### Nguyên nhân H: driver hoặc kernel khác sau reboot

Một lần cập nhật có thể cài kernel mới nhưng chỉ reboot mới dùng nó. Đọc `uname -r`, log kernel và bằng chứng về driver/firmware của NIC.

Nếu thiết bị không được tạo hoặc driver báo lỗi, đó là nhánh phần cứng/driver cần điều tra. Sửa DNS hoặc đổi renderer không tạo được một interface mà kernel chưa có.

Giữ kết luận ở mức bằng chứng. Không hạ kernel, đổi bootloader hoặc gỡ driver chỉ từ việc thời điểm lỗi gần lần cập nhật.

## 10. Boot chờ lâu: wait-online không phải renderer

### Đọc đúng unit

```bash
systemctl --no-pager --full status systemd-networkd-wait-online.service
systemctl --no-pager --full status NetworkManager-wait-online.service
systemctl --failed --no-pager
```

Chỉ một số unit tồn tại hoặc được dùng trong image của bạn. Không enable unit thiếu chỉ vì danh sách có tên nó.

networkd-wait-online chờ điều kiện cấu hình/operational state theo các link và tùy chọn được đặt. Nó không là daemon cấp IP và cũng không phải kiểm tra mọi dịch vụ Internet. [Tài liệu networkd-wait-online](https://www.freedesktop.org/software/systemd/man/latest/systemd-networkd-wait-online.service.html).

NetworkManager-wait-online gắn với trạng thái hoàn tất startup của NetworkManager; profile còn activating, cổng controller chưa tự hoạt động hoặc carrier tới muộn có thể ảnh hưởng thời gian chờ. [Tài liệu NetworkManager-wait-online](https://networkmanager.dev/docs/api/latest/NetworkManager-wait-online.service.html).

### Đừng tắt chờ để tuyên bố mạng đã được sửa

Nếu một NIC dự phòng không cắm làm boot chờ, cần xem NIC đó có thật sự bắt buộc cho dịch vụ hay không. Chính sách optional/điều kiện chờ có thể cần điều chỉnh đúng phạm vi.

Nhưng nếu NIC là đường tới remote filesystem bắt buộc, bỏ chờ có thể chỉ đẩy lỗi sang dịch vụ khác.

Hãy ghi hai kết quả riêng: thời gian boot và khả năng mạng/dịch vụ. Boot nhanh hơn không tự chứng minh cấu hình mạng đúng.


## 11. Dùng generate trong chẩn đoán đúng thời điểm

`netplan generate` hữu ích để kiểm tra đầu vào nhưng có ghi lại file sinh. Do đó hãy thu thập log, danh sách và nội dung đầu ra cần giữ **trước** khi chạy lại trên root thật.

### Kiểm tra phiên bản và phạm vi

```bash
command -v netplan
dpkg-query -W -f='${Package} ${Version}\n' netplan.io
netplan generate --help
```

Nếu dùng cơ chế cài khác, ghi đúng cơ chế đó. Trợ giúp cục bộ quyết định tùy chọn nào thực sự có trên bản Ubuntu của bạn.

Khi cần kiểm tra một bản đề xuất riêng, có thể dùng root lab ở phiên bản hỗ trợ. Kết quả của root lab không chứng nhận toàn bộ bộ nguồn trên root thật.

### Ghi trạng thái lệnh chính xác

Ví dụ khi đã quyết định kiểm tra/sinh lại bộ nguồn thật trong phạm vi được phép:

```bash
if sudo netplan --debug generate
then
  NETPLAN_GENERATE_RC=0
else
  NETPLAN_GENERATE_RC=$?
fi

printf 'Generate rc=%s\n' "$NETPLAN_GENERATE_RC"
```

Nếu lưu log, giữ cả stdout và stderr ở nơi có quyền phù hợp. Dữ liệu cấu hình có thể chứa secret; không chia sẻ toàn bộ output nhạy cảm.

Đừng lấy `$?` sau khi đã chạy `cat` hoặc một lệnh khác rồi gán nó cho Netplan. Đừng thêm `|| true` để tạo trạng thái thành công giả.

### Diễn giải kết quả

| Kết quả | Kết luận |
|---|---|
| YAML/schema lỗi | Sửa nguồn ở file/khóa được xác định trước |
| Backend không hỗ trợ thuộc tính | Kiểm tra phiên bản/renderer và ý định |
| Lỗi ghi file/permission | Điều tra lớp I/O, không quy ngay là sai YAML |
| Mã 0, có warning | Lệnh hoàn thành, warning vẫn cần đánh giá |
| Mã 0, output đúng | Đã có bằng chứng bước sinh; chưa chứng minh apply/runtime |
| File có sẵn từ lần trước | Không đủ chứng minh lần mới thành công |

Trong CLI thông thường sau boot, generate không thực hiện bước apply, nhưng không phải lệnh chỉ đọc; bối cảnh early boot/generator có khác biệt được tài liệu mô tả. [Tài liệu netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

### Tại sao boot được không chứng minh YAML sạch?

Luồng generator lúc boot có thể bỏ qua lỗi parsing theo mặc định và tạo cấu hình không đầy đủ. Một số interface chạy được trong boot không có nghĩa mọi định nghĩa đều hợp lệ.

Dùng CLI để phát hiện lỗi, giữ log và sửa nguồn; không gọi trực tiếp generator với ý định bỏ qua lỗi để làm hệ thống “có output”. [Giải thích Netplan Generator](https://netplan.readthedocs.io/en/stable/generator/).

## 12. Chuyển từ giả thuyết sang sửa đổi nhỏ

Một giả thuyết tốt có dạng:

> Nguồn đang ràng buộc tên enp1s0, nhưng đúng NIC quản trị hiện là enp7s0; backend không chọn được cấu hình vì tên cũ không còn tồn tại.

Nó dẫn tới một thay đổi có thể kiểm tra. “Netplan hay lỗi” không dẫn tới một phép sửa có phạm vi rõ.

### Ma trận sửa theo nguyên nhân đã xác nhận

| Nguyên nhân đã có bằng chứng | Hướng sửa phù hợp | Điều cần kiểm tra lại |
|---|---|---|
| Sai tên/MAC match | Cập nhật định danh của đúng NIC theo inventory | Match duy nhất và đúng vai trò |
| Renderer hiệu lực khác thiết kế | Sửa ở đúng phạm vi nguồn, xử lý ownership cũ | File sinh và backend sở hữu |
| DHCP/IP nằm trên cổng sai tầng | Chuyển khai báo lên interface lớp 3 đã thiết kế | Cây hợp nhất và IP runtime |
| Profile đúng nhưng không autoconnect | Sửa profile/nguồn quản lý đúng | Boot tự kích hoạt đúng UUID |
| File đầu ra bị sửa tạm | Đưa ý định vào nguồn bền vững | Sinh lại và boot kiểm chứng |
| Cấu hình do hệ thống khác tạo lại | Sửa ở nguồn quản lý hoặc bàn giao ownership có kế hoạch | Không bị tái tạo sai |
| Cáp/vNIC disconnected | Khôi phục đúng đường vật lý/nền tảng | Carrier rồi mới IP/route |
| Driver không tạo thiết bị | Điều tra driver/firmware/kernel theo quy trình | Thiết bị xuất hiện ổn định |

Không thực hiện mọi hàng trong bảng. Chỉ chọn hàng có bằng chứng tương ứng.

### Ví dụ sửa định danh: chỉ sau khi xác nhận NIC

Bản nháp cũ:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
```

Inventory và runtime xác nhận đúng NIC quản trị ở máy đích hiện là `enp7s0`. Một phương án khai báo theo tên là:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp7s0:
      dhcp4: true
```

Đây là ví dụ phân tích hai phương án, không ghép thành hai NIC DHCP. Trước thay đổi thật còn phải xét cấu hình khác tham chiếu tên cũ và lựa chọn định danh bền vững phù hợp.

Không lấy một máy mẫu để tự quyết tên của máy đang chẩn đoán.

### Ví dụ autoconnect: sửa đúng lớp sở hữu

Nếu một profile NetworkManager trực tiếp do nhóm quản trị sở hữu được xác nhận đúng nhưng không autoconnect, một thay đổi profile có thể phù hợp.

Nếu profile do Netplan sinh, sửa trực tiếp file/runtime profile có thể không bền vững. Hãy tìm cách biểu đạt yêu cầu ở nguồn quản lý hoặc cơ chế được phiên bản hỗ trợ.

Đừng tăng priority cho mọi profile hoặc xóa hết các profile khác trước khi biết chúng phục vụ NIC nào.

### Khi phải đổi ownership renderer

Chuyển một interface từ networkd sang NetworkManager hoặc ngược lại là thay đổi kiến trúc quản lý:

- Nguồn nào sẽ là nguồn chính?
- Cấu hình cũ ở backend kia còn không?
- Các thiết bị phụ thuộc như bridge/bond/VLAN được quản lý cùng chuỗi ra sao?
- Điều gì kích hoạt backend ở boot?
- Các secret, profile và route sẽ được chuyển thế nào?
- Cách hoàn nguyên là gì?

Việc đổi một từ renderer không tự trả lời toàn bộ các câu hỏi đó.

Không stop một backend đang phục vụ nhiều NIC chỉ để kiểm tra một NIC mới.

## 13. Áp dụng và xác nhận sau sửa

### Điều kiện trước khi thay đổi mạng

Chỉ áp dụng trong phạm vi được phép, có console khi đường quản trị có thể bị tác động. Giữ bản sao nguồn hiệu lực và trạng thái ban đầu.

Bản backup không nên vô tình trở thành một file `*.yaml` đầu vào khác trong thư mục Netplan. Biết chính xác file nào sẽ khôi phục, quyền/owner và nguồn tự sinh liên quan.

### try không phải phép kiểm tra chỉ đọc

Với cấu hình và phiên bản phù hợp, có thể dùng một lần thử có timeout theo kế hoạch:

```bash
sudo netplan try --timeout 180
```

Lệnh có áp dụng mạng. Chỉ xác nhận khi các tiêu chí đã được kiểm tra từ đúng phía.

Một số thay đổi quanh thiết bị ảo hoặc tham số có giới hạn rollback; nếu công cụ báo không hỗ trợ, đừng ép bỏ qua rồi coi đã được bảo vệ. Tài liệu còn yêu cầu xác minh thực tế khi timeout/cancel. [Tài liệu netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

Nếu dùng apply theo kế hoạch triển khai, hiểu rằng đó là thao tác tác động hệ thống, không phải cách “xem thử”. Không áp dụng tiếp ngay sau một lần thử lỗi mà chưa biết trạng thái hiện tại.

### Thiết bị ảo cũ còn lại

Bridge/bond cũ có thể còn tồn tại dù định nghĩa đã bị bỏ khỏi nguồn, tùy luồng và phiên bản. Netplan apply có các giới hạn được ghi nhận về việc dọn thiết bị ảo. [Tài liệu netplan apply](https://netplan.readthedocs.io/en/stable/netplan-apply/).

Không xóa hàng loạt thiết bị ảo. Xác định chủ sở hữu và phụ thuộc VM/container/đường quản trị trước khi có kế hoạch dọn.

### Tiêu chí nghiệm thu ngay sau sửa

Ghi từng kết quả:

1. Đúng NIC/vNIC được nhận diện.
2. Đúng backend nhận quản lý.
3. Link và các lớp thấp hơn sẵn sàng.
4. IP/prefix nằm đúng interface.
5. Route tới đích quản trị và dịch vụ phù hợp.
6. DNS nội bộ/ngoài theo yêu cầu hoạt động.
7. Một phiên quản trị mới từ máy ngoài thành công.
8. Không có địa chỉ/route ngoài ý định.
9. Log không còn lỗi nguyên nhân đã xử lý.

Không đòi hỏi mọi log phải trống warning; đánh giá từng thông báo theo tác động và phạm vi.

### Nghiệm thu độ bền qua reboot

Chỉ reboot trong cửa sổ được phép với console và phương án khôi phục. Trước đó chốt nguồn, trạng thái và tiêu chí.

Sau reboot, lặp lại cùng bộ kiểm tra và xác nhận **trước mọi lệnh sửa thủ công**. Nếu phải start backend hoặc up profile bằng tay mới chạy, vấn đề độ bền chưa được giải quyết.

Ghi boot ID/thời điểm và profile/network file được chọn. Kết quả “đã reboot và vẫn mở được terminal local” không thay thế việc kiểm tra đường quản trị và dịch vụ.


## 14. Thực hành chẩn đoán từ dữ kiện

Các ca dưới đây độc lập. Không tạo lỗi trên máy sản xuất và không thực thi các thao tác sửa từ một ca khi chưa khớp môi trường.

### Ca A: Unmanaged nhưng mạng đang hoạt động

Dữ kiện:

```text
Netplan của enp1s0: renderer NetworkManager
NetworkManager: active
nmcli: enp1s0 connected, profile Management
networkctl: enp1s0 unmanaged
IP/route và dịch vụ: đúng yêu cầu
```

**Yêu cầu:** Có đủ căn cứ gọi đây là lỗi renderer không? Cần diễn giải unmanaged theo phạm vi nào?

### Ca B: Link có carrier nhưng chưa ai nhận cấu hình mong muốn

Dữ kiện:

```text
Đúng NIC quản trị hiện tên enp7s0.
Inventory MAC và guest đã được đối chiếu.
YAML không có match, chỉ có ID enp1s0 với dhcp4: true.
enp1s0 không tồn tại.
networkd đang chạy.
Generate CLI trả mã 0.
enp7s0 không có IPv4 quản trị.
```

**Yêu cầu:** Vì sao generate thành công không giải quyết triệu chứng? Nêu giả thuyết và bước xác minh tiếp, chưa cần apply.

### Ca C: UP nhưng NO-CARRIER

Dữ kiện:

```text
ip link: enp1s0 có cờ UP, có NO-CARRIER.
Renderer và file match đúng.
Hypervisor: vNIC còn attached nhưng Connected đang tắt.
```

**Yêu cầu:** Lớp nào có bằng chứng lỗi rõ nhất? Có nên sửa DNS hoặc đổi renderer đầu tiên không?

### Ca D: IP nằm trên bridge

Dữ kiện:

```text
enp1s0: master br0, không có IP của host.
br0: 192.0.2.10/24.
Route tới máy quản trị đi qua br0.
Sơ đồ được duyệt: uplink -> br0 -> host và VM.
```

**Yêu cầu:** Không có IP trên enp1s0 có tự là lỗi không? Nêu ba dữ kiện cần kiểm tra thêm nếu guest không liên lạc được.

### Ca E: Chạy trước reboot nhờ route tạm

Dữ kiện:

```text
Trước reboot, một người thêm route bằng lệnh ip.
Netplan hợp nhất không có route đó.
Không có nguồn quản lý khác tạo route theo yêu cầu.
Sau reboot, IP host vẫn đúng nhưng thiếu route.
```

**Yêu cầu:** Nguyên nhân phù hợp nhất là gì? Sửa độ bền ở lớp nào thay vì chỉ chạy lại lệnh ip?

### Ca F: Profile chỉ lên khi kích hoạt thủ công

Dữ kiện:

```text
NetworkManager quản lý đúng enp1s0, có carrier.
Profile trực tiếp do nhóm quản trị sở hữu: UUID X.
connection.autoconnect = no.
Sau boot, profile không active.
Khi kích hoạt thủ công đúng profile, IP và dịch vụ đạt yêu cầu.
```

**Yêu cầu:** Dữ kiện nào hỗ trợ nguyên nhân? Có cần đổi renderer không? Nghiệm thu độ bền cần làm gì?

### Ca G: Mất thay đổi đã sửa ở /run

Dữ kiện:

```text
Một người sửa /run/systemd/network/10-netplan-enp1s0.network.
YAML nguồn không được sửa.
Sau reboot, file được sinh lại từ nguồn và giá trị sửa tay biến mất.
```

**Yêu cầu:** Có đủ lý do đổ lỗi rằng reboot làm hỏng Netplan không? Nguồn sửa phù hợp là đâu?

### Ca H: Chưa có log boot trước

Dữ kiện:

```text
journalctl --list-boots chỉ có boot hiện tại.
Không có output cho -b -1.
Người viết báo cáo: “boot trước không có lỗi networkd”.
```

**Yêu cầu:** Vì sao kết luận không hợp lệ? Cần ghi giới hạn bằng chứng thế nào?

### Ca I: wait-online timeout nhưng một mạng vẫn dùng được

Dữ kiện:

```text
Host có NIC quản trị và NIC lab không cắm.
NIC quản trị có IP/route, truy cập quản trị thành công.
wait-online timeout.
Nguồn chưa phân loại rõ NIC nào bắt buộc ở boot.
```

**Yêu cầu:** Có thể nói mọi mạng của host đều hỏng không? Cần làm rõ điều kiện chờ nào trước khi thay đổi chính sách?

### Ca J: Nghi cloud-init ghi đè nhưng chưa có bằng chứng

Dữ kiện:

```text
File tên 50-cloud-init.yaml.
Sau reboot có một giá trị không như người vận hành nhớ.
Chưa có checksum/backup trước reboot.
Chưa đọc trạng thái/log hoặc nguồn metadata.
```

**Yêu cầu:** Đã đủ chứng minh cloud-init ghi đè lần này chưa? Cần thu thập gì và thao tác nào không nên dùng làm phép thử đầu tiên?

### Ca K: Đi được bằng IP nhưng không bằng tên

Dữ kiện:

```text
Interface quản trị có đúng IP/prefix.
Route tới server đích đúng.
Dịch vụ truy cập bằng IP hoạt động.
Tên nội bộ không được phân giải.
```

**Yêu cầu:** Nhánh nào nên điều tra tiếp? Vì sao chưa có cơ sở khởi động lại toàn bộ mạng hoặc thay DNS công cộng?

### Ca L: Hai daemon cùng active

Dữ kiện:

```text
networkd active, quản lý NIC dữ liệu.
NetworkManager active, quản lý NIC quản trị.
Không có bằng chứng hai daemon cùng cấu hình một NIC.
Cả hai mạng đạt yêu cầu.
```

**Yêu cầu:** Có thể kết luận xung đột chỉ từ hai dịch vụ active không? Cần điều gì mới chứng minh xung đột quản lý?

## 15. Tự đối chiếu lời giải

### Ca A

Chưa có lỗi renderer theo dữ kiện. Interface được khai báo cho NetworkManager và chính backend đó đã quản lý đúng.

Unmanaged ở networkctl nghĩa là networkd không quản lý interface ấy. Không chuyển ownership chỉ để mọi công cụ cùng báo managed.

### Ca B

Generator có thể xử lý một khai báo tên hợp lệ mà tên ấy không phải thiết bị hiện tại. Thành công bước sinh không chứng minh NIC thật được chọn.

Giả thuyết là định nghĩa theo tên cũ không chọn đúng NIC quản trị. Xác minh cây hợp nhất, file backend và điều kiện match với enp7s0; sau đó mới chuẩn bị thay đổi định danh có phạm vi rõ.

### Ca C

Bằng chứng rõ nhất ở trạng thái kết nối vNIC trên hypervisor và carrier phía guest.

Khôi phục đúng kết nối nền tảng theo quyền được cấp, rồi kiểm tra carrier và IP. DNS hoặc renderer không làm một đường bị ngắt ở nền tảng tự trở lại.

### Ca D

Không tự là lỗi; IP host ở bridge đúng với sơ đồ.

Nếu guest không liên lạc, kiểm tra tap/vNIC gắn đúng bridge, cấu hình IP/route của guest và chính sách upstream đối với MAC/VLAN. Host liên lạc được không thay thế kiểm tra guest.

### Ca E

Route trước đó chỉ tồn tại ở runtime và không có nguồn tái tạo. Reboot làm lộ sự thiếu khai báo bền vững.

Đưa route đúng vào nguồn được quản lý với đầy đủ đích/next hop và thuộc tính cần thiết, kiểm tra/sinh/triển khai có kế hoạch rồi nghiệm thu lại sau reboot.

### Ca F

Autoconnect tắt cùng việc kích hoạt thủ công thành công hỗ trợ giả thuyết thiếu chính sách tự kích hoạt profile. Vẫn phải giữ các điều kiện profile và nguồn sở hữu đúng như ca cho.

Không có lý do cần đổi renderer chỉ từ dữ kiện này. Sau khi sửa đúng nguồn/profile, reboot có kiểm soát và xác nhận UUID X tự active trước mọi lệnh kích hoạt thủ công.

### Ca G

Đây là khác biệt giữa đầu ra sinh và nguồn, không phải bằng chứng reboot phá một nguồn đúng.

Sửa ý định ở YAML hoặc nguồn quản lý phù hợp, rồi sinh lại và kiểm chứng. Không tiếp tục vá file /run sau mỗi boot.

### Ca H

Không có log cũ không có nghĩa boot cũ không có lỗi. Chỉ có thể nói dữ liệu journal hiện có không cho phép đối chiếu boot trước.

Ghi giới hạn đó, dùng bằng chứng khác nếu có và chuẩn bị lưu log theo chính sách cho phép kiểm tra lần sau. Không bịa một trạng thái “sạch”.

### Ca I

Không thể nói mọi mạng đều hỏng khi đường quản trị đang đạt yêu cầu. Timeout liên quan điều kiện chờ cần phân tích riêng.

Xác định NIC nào là bắt buộc với dịch vụ, điều kiện online thực tế và vì sao NIC không cắm bị chờ. Chỉ điều chỉnh optional/chờ khi phù hợp yêu cầu, không tắt unit để che một lỗi cần giải quyết.

### Ca J

Chưa đủ. Tên file là manh mối về nguồn, không chứng minh sự kiện ghi đè ở lần boot này.

Cần đối chiếu bản nguồn/backup, giá trị hợp nhất, thời điểm file, trạng thái/log và cấu hình datasource/quản lý liên quan. Không clean hoặc ép chạy lại cloud-init, cũng không vô hiệu hóa nó chỉ để xem mạng có khác đi không.

### Ca K

Điều tra resolver, DNS theo link, search/split domain và bản ghi của tên nội bộ. Đường IP của dịch vụ đã có bằng chứng hoạt động trong phạm vi phép thử.

DNS công cộng có thể không biết tên nội bộ và có thể phá chính sách domain. Restart toàn mạng không phải một phép kiểm tra hẹp cho lỗi tên.

### Ca L

Hai daemon active chưa đủ chứng minh xung đột. Hệ thống có thể chia quyền quản lý theo NIC.

Cần bằng chứng hai daemon/cấu hình cùng tác động ngoài ý định lên một thiết bị hoặc cùng tạo địa chỉ/route gây mâu thuẫn. Chẩn đoán theo đối tượng, không theo số lượng process.

## 16. Quy trình thực hành trên một máy đang hoạt động

Không cần tạo lỗi để luyện cách thu thập dữ kiện:

1. Chọn một interface quản trị hoặc lab đã biết vai trò.
2. Ghi hostname, thời điểm và phạm vi host/guest.
3. Chụp link, địa chỉ, route và trạng thái dịch vụ.
4. Đọc cây Netplan hợp nhất.
5. Xác định backend được khai báo và backend thực sự sở hữu.
6. Đọc network file hoặc profile phù hợp.
7. Đọc log của boot hiện tại cho backend.
8. Vẽ đường từ NIC tới interface lớp 3 nếu có bond/VLAN/bridge.
9. Nêu điều gì đang đúng và những phần chưa được kiểm chứng.
10. Không thực hiện thay đổi nếu không có vấn đề hoặc yêu cầu.

Nếu được giao một sự cố thật, giữ cùng cách thu thập rồi thêm giả thuyết và phép xác minh hẹp. Không biến bài thực hành thành danh sách mọi lệnh sửa có thể chạy.

### Mẫu báo cáo chẩn đoán

```text
Host/VM và phạm vi:
Thời điểm / boot:
Triệu chứng chính xác:
Đích/dịch vụ bị ảnh hưởng:
Sự kiện gần nhất:

Thiết bị:
- Tên runtime / MAC / vai trò:
- UP và carrier:
- Driver/kernel nếu liên quan:
- Master/parent/thành viên:

Nguồn:
- File/chủ sở hữu:
- Cây hợp nhất:
- Renderer của đúng định nghĩa:
- Match/định danh:
- File backend hoặc UUID profile:

Backend:
- Active và enablement:
- Trạng thái quản lý interface:
- Network file/profile được chọn:
- Log đúng boot và thời điểm:

Runtime:
- IP/prefix:
- Route tới đích:
- DNS/domain:
- Kết quả dịch vụ:

So sánh trước/sau reboot:
- Dữ kiện giữ nguyên:
- Dữ kiện thay đổi:
- Log còn thiếu:

Giả thuyết:
Bằng chứng hỗ trợ:
Điểm phản chứng hoặc chưa biết:
Nguyên nhân đã xác nhận:

Thay đổi đã chuẩn bị/thực hiện:
Phương án khôi phục:
Kết quả sau sửa:
Kết quả sau reboot có kiểm soát:
Giới hạn kết luận:
```

Một báo cáo chẩn đoán có giá trị chỉ ra được lớp lỗi và nguồn tạo trạng thái đó. Mục tiêu là cấu hình có thể tái tạo đúng sau boot, với đúng backend sở hữu đúng thiết bị, thay vì một phiên hiện tại chỉ hoạt động nhờ các lệnh sửa thủ công.
