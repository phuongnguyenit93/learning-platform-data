# Vai trò Netplan và quan hệ với systemd-networkd, NetworkManager

## 1. Netplan mô tả cấu hình, backend vận hành kết nối

Trên Ubuntu, một cấu hình mạng có thể đi qua nhiều lớp. Bạn sửa YAML trong Netplan, nhưng việc cấp địa chỉ, duy trì kết nối và phản ứng với link thường do một backend như systemd-networkd hoặc NetworkManager thực hiện.

Mô hình chính:

~~~text
Nguồn quản trị
  Người quản trị / bộ cài / cloud-init / công cụ desktop / automation
       │
       ▼
Cấu hình khai báo Netplan YAML
       │
       ▼
Netplan đọc, hợp nhất, kiểm tra và sinh cấu hình backend
       │
       ├── renderer networkd ──► systemd-networkd
       │
       └── renderer NetworkManager ──► NetworkManager
                                      │
                                      ▼
                         Thiết bị, địa chỉ, route trong kernel
                         và phối hợp các dịch vụ liên quan
~~~

Trong tích hợp desktop phù hợp, thao tác từ NetworkManager còn có thể được lưu trở lại Netplan YAML. Vì vậy đây không luôn là một pipeline một chiều do người quản trị gõ tay.

Sau bài này, bạn có thể:

- Phân biệt cấu hình khai báo, cấu hình sinh ra và trạng thái runtime.
- Giải thích renderer chọn backend nào và vì sao tên renderer không phải tên service.
- Xác định công cụ phù hợp để đọc trạng thái từng thiết bị.
- Nhận biết nguồn quản trị như cloud-init hoặc tích hợp NetworkManager–Netplan.
- Đọc kết quả hợp nhất nhiều file mà không chỉ dựa vào một YAML.
- Phân biệt get, generate, apply và try theo tác động.
- Lập một bản đồ quản lý mạng của VM Ubuntu mà không chuyển renderer hoặc apply cấu hình.

Lab của bài chỉ quan sát. Không đổi IP, không restart daemon mạng, không chạy apply/try và không tắt cloud-init. Các đoạn YAML là ví dụ để đọc kiến trúc, không phải cấu hình để chép đè lên máy.

## 2. Ba lớp dữ liệu cần giữ riêng

### 2.1. Cấu hình khai báo

Netplan YAML diễn đạt điều muốn hệ thống cấu hình: interface nào, DHCP hay address tĩnh, route, DNS, bridge, VLAN và những thuộc tính được hỗ trợ.

Ví dụ minh họa:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
~~~

Có thể đọc: definition enp1s0 được mô tả dưới nhóm Ethernet, yêu cầu DHCPv4 và chọn backend networkd theo phạm vi cấu hình này.

Chưa thể đọc thành:

- DHCP đã nhận lease thành công.
- Địa chỉ hiện tại là một giá trị cụ thể.
- Gateway có thể truy cập.
- DNS hoặc dịch vụ ngoài máy đang hoạt động.
- Thiết bị thật chắc chắn tên enp1s0 trên mọi VM.

`version: 2` là phiên bản định dạng cấu hình, không phải Netplan 2.0, IPv4 hay IPv6. `dhcp4: true` không tự nói rằng mọi cơ chế IPv6 bị tắt.

Netplan là lớp cấu hình mô tả và trừu tượng hóa backend, theo [giới thiệu Netplan](https://netplan.readthedocs.io/en/stable/). Nó không thay TCP/IP stack trong kernel.

### 2.2. Cấu hình dành cho backend

Netplan chuyển khai báo sang định dạng backend hiểu. Trong cấu hình dùng systemd-networkd, có thể gặp các file .network/.netdev và những thành phần liên quan trong vùng runtime. Với NetworkManager, có thể gặp các profile .nmconnection được sinh ra.

Ví dụ vị trí thường cần đối chiếu theo phiên bản:

~~~text
/run/systemd/network/...
/run/NetworkManager/system-connections/...
~~~

Tên file cụ thể là chi tiết của máy/công cụ đang cài, không nên được đoán như một hằng số trong mọi hướng dẫn.

Đây là đầu ra có thể được tái tạo. Sửa trực tiếp một file sinh trong /run rồi kỳ vọng nó trở thành nguồn cấu hình bền vững có thể dẫn đến thay đổi mất sau generate/apply/boot hoặc bị nguồn khác ghi lại.

Không có file sinh đúng như tên bạn đoán chưa đủ kết luận Netplan không hoạt động; cần xác định renderer, version, nguồn profile và đường dẫn thật.

### 2.3. Trạng thái kernel và kết nối đang chạy

Địa chỉ và route đang tồn tại đọc được bằng:

~~~bash
ip -br link
ip -br address
ip -4 route show
ip -6 route show
~~~

Các lệnh này phản ánh runtime trong namespace đang quan sát. Runtime có thể do backend, một lệnh ip thủ công, container runtime, VPN hoặc công cụ khác tạo.

Ví dụ người quản trị thêm address bằng ip trong phiên chạy. Kernel có thể dùng address đó ngay, nhưng Netplan YAML không tự được cập nhật. Khi hệ thống tái cấu hình hoặc boot lại, kết quả có thể khác.

Ngược lại, một YAML chứa address mới nhưng chưa được apply hoặc bị lỗi ở backend có thể chưa có address đó trong kernel.

### 2.4. Đối chiếu ba lớp thay vì chọn một lớp làm chân lý duy nhất

| Câu hỏi | Nguồn nên xem trước | Cần đối chiếu thêm |
|---|---|---|
| Ý định Netplan hiện được đọc là gì? | YAML hợp nhất bằng netplan get | Nguồn file và chủ quản |
| Netplan đã sinh gì cho backend? | File/output generation đúng backend | Khả năng backend hỗ trợ/đọc file |
| Interface thực đang có gì? | ip, backend status | Log, lease/profile và timestamp |
| Vì sao thay đổi trở lại sau một lúc? | Nguồn quản trị/automation/profile | Merge, activation, boot và log |
| Dịch vụ dùng được không? | Phép kiểm tra endpoint/ứng dụng phù hợp | Route, DNS, policy, đường về |

Không tự sửa một lớp để làm nó giống lớp khác trước khi biết lớp nào được phép quản lý.

## 3. Renderer chọn ai thực hiện cấu hình?

### 3.1. Hai tên thường dùng

Giá trị renderer cơ bản:

~~~yaml
renderer: networkd
~~~

hoặc:

~~~yaml
renderer: NetworkManager
~~~

`networkd` là giá trị Netplan chọn systemd-networkd. Không viết `renderer: systemd-networkd` chỉ vì đó là tên daemon. `NetworkManager` có cách viết theo schema; không tự đổi thành networkmanager trong YAML.

Theo tham chiếu Netplan, renderer có mặc định và có thể khai báo ở các phạm vi được hỗ trợ. Tuy nhiên, mặc định của schema không đồng nghĩa mọi máy Ubuntu thực đang được quản lý bằng backend đó: cấu hình từ gói, bộ cài hoặc các file khác có thể chọn rõ backend.

Xem [Netplan YAML Reference](https://netplan.readthedocs.io/en/stable/netplan-yaml/) trước khi dùng một khóa hoặc backend-specific option. Không suy “cùng YAML” thành “mọi tùy chọn hoạt động hệt nhau trên hai backend”.

### 3.2. Phạm vi renderer và kế thừa

Một renderer ở cấp network là lựa chọn tổng quát. Một definition có renderer cụ thể có thể chọn backend khác theo cơ chế hỗ trợ.

Ví dụ kiến trúc, không dùng để apply:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
    enp2s0:
      renderer: NetworkManager
      dhcp4: true
~~~

Trong ví dụ đơn giản, enp1s0 dùng lựa chọn networkd tổng quát; enp2s0 chọn NetworkManager riêng. Cần nhìn cấu hình hợp nhất và các nguồn backend khác trước khi xác nhận chủ quản runtime của máy thật.

Một hệ thống có thể chạy cả hai daemon cho các thiết bị/phạm vi khác nhau. Việc cả hai service active chưa tự là xung đột.

Nguy cơ xuất hiện khi cùng thiết bị bị các cơ chế cạnh tranh quản lý không đúng thiết kế: DHCP/route/profile thay qua lại, address không như mong đợi hoặc trạng thái unmanaged khó hiểu.

### 3.3. Không có YAML không đồng nghĩa kernel sẽ tự chọn networkd

Nếu Netplan không có cấu hình áp dụng, nó không tự cấu hình tất cả thiết bị theo mọi giả định của người đọc. Backend có thể có native config/profile riêng, hoặc máy có cơ chế khác.

Trên Desktop, có thể có một snippet từ gói hệ thống chọn NetworkManager cho thiết bị theo mặc định. Vì vậy /etc/netplan trống không tự chứng minh Netplan không tham gia; phải xét cả các thư mục cấu hình khác và tích hợp thực.

Tài liệu mô tả snippet NetworkManager và vai trò gói desktop trong [NetworkManager Default Configuration](https://netplan.readthedocs.io/en/stable/nm-all/). Không lấy tên/path của một gói ở bản mới áp làm bằng chứng cho mọi Ubuntu cũ.

### 3.4. ID trong YAML không luôn là tên interface

Không có match, một ID của physical definition thường gắn với tên thiết bị theo quy tắc schema. Khi có match, ID có thể là nhãn tham chiếu và thiết bị thật được chọn theo thuộc tính.

Ví dụ:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    uplink:
      match:
        name: enp1s0
      dhcp4: true
~~~

Ở đây uplink là ID định nghĩa; interface thật được match theo tên enp1s0. Khi tìm khóa bằng netplan get, cần dùng ID; khi gọi ip/networkctl/nmcli cho thiết bị runtime, dùng tên interface thật.

`set-name` nếu dùng còn là yêu cầu đổi tên qua cơ chế liên quan, không phải một từ đồng nghĩa của ID. Bài không đổi tên card mạng và không giả định mọi rename đã xảy ra ngay trong phiên.

## 4. systemd-networkd làm gì?

### 4.1. Daemon quản lý link theo cấu hình phù hợp

Systemd-networkd là service quản lý mạng. Nó xử lý các thiết bị phù hợp với cấu hình, thiết lập address/route và có thể tạo thiết bị ảo theo định dạng hỗ trợ.

Không phải mọi interface có trong ip đều do networkd sở hữu. Một link không match cấu hình của nó có thể được bỏ qua hoặc được đánh dấu unmanaged theo chính sách.

Networkd có native config ở các vùng thư mục hệ thống/quản trị/runtime; Netplan là một nguồn sinh cấu hình, không phải nguồn duy nhất có thể xuất hiện. Xem [systemd-networkd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd-networkd.service.html).

### 4.2. .network, .netdev và .link không phải cùng nhiệm vụ

| Loại | Vai trò bước đầu |
|---|---|
| .network | Match và cấu hình mạng cho link, address/route và thuộc tính liên quan |
| .netdev | Định nghĩa một số thiết bị mạng ảo |
| .link | Các thuộc tính link mức thấp/đặt tên theo cơ chế systemd-udevd |

Không gọi mọi file dưới systemd/network là một file IP. Việc rename còn liên quan udev và thời điểm, không chỉ networkd đang active.

Cấu hình native từ/etc có thể tác động việc match/lựa chọn so với file sinh từ Netplan. Muốn biết file nào đang được dùng, đọc trạng thái/log và quy tắc phiên bản, không chỉ tìm một file có tên netplan.

### 4.3. Công cụ quan sát phù hợp

Khi networkd đã đang active và bạn được phép đọc:

~~~bash
networkctl list
networkctl status ten-interface-thuc-te
~~~

Tên interface là placeholder phải thay bằng tên thật. Networkctl giúp thấy trạng thái link và thông tin cấu hình theo khả năng phiên bản.

Networkctl không phải công cụ chỉ dành cho Netplan YAML. Nó xem/điều khiển networkd; một interface unmanaged trong góc nhìn này có thể đang do NetworkManager hoặc cơ chế khác quản lý.

Không restart networkd hoặc chạy reconfigure để biến một ảnh status thành configured trong lab quan sát.

### 4.4. Stop daemon chưa bằng xóa mọi cấu hình kernel

Một số cấu hình/link có thể còn lại khi daemon dừng hoặc một file bị bỏ. Vì vậy thấy address vẫn tồn tại sau stop không chứng minh daemon chưa dừng; cũng không chứng minh cấu hình đã được quản lý bền vững.

Ngược lại, reconfigure một link có thể thay address/route. Không dùng restart daemon mạng như một thao tác chẩn đoán không tác động.

Bài này đọc và giải thích quyền quản lý, không chuyển đổi backend hoặc dọn thiết bị ảo.

## 5. NetworkManager làm gì?

### 5.1. Quản lý thiết bị và connection profile

NetworkManager là daemon quản lý kết nối mạng, có API và nhiều giao diện như nmcli, nmtui hoặc công cụ desktop.

Hai đối tượng cần phân biệt:

| Đối tượng | Câu hỏi |
|---|---|
| Device/interface | Thiết bị nào đang tồn tại, được quản lý hay không, trạng thái gì? |
| Connection profile | Tập cấu hình nào có thể được kích hoạt cho một thiết bị/kết nối? |

Một device có thể có nhiều profile lưu, nhưng profile tồn tại chưa có nghĩa nó đang active. Tên profile không bắt buộc bằng tên interface; UUID profile cũng không phải MAC.

NetworkManager có thể quản lý Ethernet, Wi-Fi, VPN và các kiểu kết nối theo hỗ trợ/plugin. Nó không chỉ là một ứng dụng vẽ biểu tượng mạng trên desktop. Xem [NetworkManager Reference](https://networkmanager.dev/docs/api/latest/NetworkManager.html).

### 5.2. Netplan và nmcli không nhất thiết là hai nguồn tách biệt

Trong mô hình truyền thống, người quản trị có thể thấy profile native NetworkManager. Trong một số Ubuntu có tích hợp Netplan–NetworkManager, thay đổi từ GUI/nmcli được lưu qua Netplan API vào YAML, rồi sinh profile runtime cho NetworkManager.

Vì thế, không dùng quy tắc tuyệt đối:

~~~text
Sửa bằng GUI thì không liên quan Netplan.
Có YAML thì chắc chắn chỉ người quản trị gõ tay.
Có file trong /run thì không có cấu hình bền vững ở nơi khác.
~~~

Cần biết bản gói và tích hợp đang bật trên máy. Tài liệu Netplan mô tả tích hợp desktop có trong các Ubuntu phù hợp từ 23.10, với các profile bền vững có thể được lưu thành file 90-NM-<UUID>.yaml và sinh profile runtime. Temporary connection không nhất thiết được lưu theo cùng cách.

Xem [Netplan Desktop Integration](https://netplan.readthedocs.io/en/stable/netplan-everywhere/). Đó là hành vi của tích hợp phân phối/phiên bản tương ứng, không phải lời khẳng định mọi bản NetworkManager upstream trên mọi distro đều dùng Netplan.

### 5.3. Công cụ quan sát của NetworkManager

Khi service NetworkManager đã active:

~~~bash
nmcli general status
nmcli device status
nmcli -f NAME,UUID,TYPE,DEVICE connection show --active
~~~

Với thiết bị đã xác minh:

~~~bash
nmcli device show ten-interface-thuc-te
~~~

Đọc address/route/DNS và connection name theo các field khả dụng. Không dùng --show-secrets trong lab hoặc sao chép toàn bộ output có thông tin nhạy cảm vào nơi công khai.

Một profile chưa active có thể là phương án cho Wi-Fi khác hoặc một kết nối không dùng lúc này. Không xóa profile “dư” chỉ để danh sách giống ví dụ.

Các lệnh nmcli device connect/disconnect, connection up/down/modify hoặc networking off là hành động thay đổi, không thuộc lab quan sát.

### 5.4. “Unmanaged” cần được giải thích theo thiết kế

NetworkManager có thể nhìn thấy một device nhưng không quản lý nó vì policy, cấu hình plugin, renderer khác hoặc cơ chế riêng.

Nếu enp1s0 dùng networkd có chủ đích, nmcli báo unmanaged có thể phù hợp. Không chạy lệnh ép managed yes chỉ vì từ này trông như lỗi.

Ngược lại, nếu mục tiêu là NetworkManager quản lý enp1s0 mà nó unmanaged, cần đọc hợp nhất Netplan, cấu hình/policy NM, file sinh, phiên bản và log. Dịch vụ NM active một mình chưa chứng minh nó sở hữu thiết bị đó.

## 6. Đọc nhiều file Netplan và xác định nguồn chủ quản

### 6.1. Không chỉ có một file trong /etc/netplan

Các vị trí cấu hình Netplan thường gồm:

~~~text
/lib/netplan/*.yaml
/etc/netplan/*.yaml
/run/netplan/*.yaml
~~~

Trên hệ thống usr-merge, đường dẫn gói dưới /lib có thể liên quan /usr/lib theo bố trí của distro. Dùng vị trí/tài liệu của máy đang cài, không tạo thêm bản sao giống tên chỉ vì hai path trông khác.

Hai cơ chế cần tách:

1. Nếu trùng chính xác tên file ở các vị trí, file ở tầng ưu tiên cao hơn có thể shadow toàn file cùng tên ở tầng thấp hơn.
2. Với tên khác nhau, các file được xét theo thứ tự từ điển của tên, rồi hợp nhất theo quy tắc dữ liệu.

Ví dụ minh họa sự khác nhau:

~~~text
/run/netplan/10-site.yaml và /etc/netplan/10-site.yaml:
  cùng basename → xét shadow theo vị trí

/etc/netplan/10-base.yaml và /lib/netplan/20-extra.yaml:
  khác basename → xét thứ tự tên và merge
~~~

Không có quy tắc “mọi file/etc luôn thắng mọi file/lib bất kể tên”. Chi tiết xử lý nhiều file được ghi trong [netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

### 6.2. Merge không phải luôn thay toàn definition

Các giá trị scalar/Boolean có thể bị giá trị sau ghi đè. Mapping được hợp nhất theo khóa. Sequence/list có thể được nối theo quy tắc của Netplan, nên thêm một danh sách mới không mặc nhiên xóa danh sách trước.

Ví dụ học tập, hai file có tên khác nhau và thứ tự như nêu:

~~~yaml
# 10-base.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      addresses:
        - 192.0.2.10/24
~~~

~~~yaml
# 20-extra.yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.20/24
~~~

Trong mô hình merge này, dhcp4 có thể thành false, nhưng không được tự suy rằng address 10 đã biến mất chỉ vì file sau ghi address 20. Danh sách address cần được đọc trong kết quả hợp nhất.

Các address 192.0.2.x thuộc dải tài liệu, không phải cấu hình để apply. Bài chỉ dùng để giải thích vì sao người quản trị có thể thấy hai địa chỉ ngoài dự kiến.

Khi cần thay thế/xóa danh sách trong thay đổi thật, dùng cơ chế hỗ trợ của phiên bản và đọc merged config sau chỉnh. Không chỉ thêm một file99 có giá trị mới rồi hy vọng mọi giá trị cũ đều bị xóa.

### 6.3. Netplan get nhìn cấu hình hợp nhất, không nhìn lease thực

~~~bash
sudo netplan get network.renderer
~~~

Lệnh đọc ý định hợp nhất ở khóa tương ứng. Nếu renderer có ở cấp definition hoặc không được khai báo rõ ở cấp tổng, một output rỗng/không như mong đợi cần được giải thích bằng schema/cây cấu hình, không tự xem là lỗi mạng.

Có thể đọc một nhánh đã biết đúng ID:

~~~bash
sudo netplan get network.ethernets.enp1s0
~~~

Ở đây enp1s0 là ID ví dụ; với match/ID khác, thay bằng khóa thực. Lệnh không tự tìm definition chỉ vì tên interface runtime giống một phần chuỗi.

Get có thể hiển thị cấu hình nhạy cảm nếu đọc toàn bộ cây có Wi-Fi/khóa/tunnel. Chọn nhánh cần thiết và xử lý output theo môi trường.

Theo [netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/), đây là merged YAML view. Nó không chứng nhận backend đã áp hoặc DHCP đã cấp lease.

### 6.4. Cloud-init, bộ cài và automation có thể là nguồn sinh

Trong cloud/VM, cấu hình Netplan có thể được tạo bởi cloud-init hoặc nguồn provisioning. Tên file như50-cloud-init.yaml là một dấu hiệu cần kiểm tra nguồn, không phải bằng chứng đủ của mọi quy tắc vòng đời.

Cần biết:

- Dữ liệu mạng tới từ datasource/bộ cài/template nào.
- Công cụ nào có thể sinh lại hoặc cập nhật cấu hình.
- Có configuration management đang duy trì file không.
- Thay đổi thủ công có được chủ quản ghi nhận không.
- Trạng thái nào cần tồn tại sau reboot/reprovision.

Cloud-init có cơ chế nguồn cấu hình và render theo distro; xem [Cloud-init Network Configuration](https://docs.cloud-init.io/en/latest/reference/network-config.html). Không nhầm renderer của tầng provisioning với khóa renderer chọn backend trong Netplan: hai tầng có thể dùng cùng từ nhưng nhiệm vụ khác.

Không mặc định file cloud-init sẽ bị ghi lại ở mọi lần boot, cũng không mặc định sửa tay luôn bền. Điều đó phụ thuộc datasource, trạng thái instance, vòng đời và automation thực.

Bài không tắt network config của cloud-init, không chạy cloud-init clean/re-run và không xóa YAML để giành quyền quản lý. Đầu tiên phải xác định đúng nguồn thay đổi được phép.

### 6.5. Chọn một nguồn cấu hình được quản lý cho từng thay đổi

Một thiết bị có thể chịu nhiều nguồn: Netplan YAML, native backend config, profile GUI, lệnh ip tạm và automation. Cần biết nguồn nào là nơi sửa bền vững cho thay đổi đang làm.

Không cần ép mọi máy có cùng layout file. Mục tiêu là có chủ quản rõ, output backend phù hợp và runtime có thể giải thích.

Nếu GUI/NM tích hợp Netplan, phối hợp thay đổi qua công cụ được hỗ trợ thay vì giữ hai bản cấu hình cạnh tranh. Nếu networkd có native file riêng, xác định quy tắc match/ưu tiên trước khi thêm một Netplan definition giống thiết bị đó.

## 7. Get, generate, apply và try khác nhau

### 7.1. Bảng tác động

| Thao tác | Công việc chính | Kết luận không được suy |
|---|---|---|
| netplan get | Đọc merged YAML | Runtime đã giống YAML |
| netplan generate | Phân tích và sinh cấu hình backend | Kết nối thật đã hoạt động |
| netplan apply | Sinh và yêu cầu backend áp cấu hình hiện tại | Mọi mục tiêu ứng dụng/boot đã được kiểm chứng |
| netplan try | Áp thử với cơ chế xác nhận/rollback theo hỗ trợ | Không thể mất kết nối hoặc rollback luôn hoàn hảo |
| ip address/route show | Xem kernel runtime | Mọi giá trị đến từ Netplan và sẽ bền sau reboot |
| nmcli/networkctl read status | Xem góc nhìn backend | Daemon đó sở hữu mọi interface của máy |

Đây là các vai trò, không phải lệnh cần chạy tuần tự trong lab.

### 7.2. Generate không phải một phép thử kết nối

Trong một hệ thống đang chạy thông thường, generate chuyển YAML sang cấu hình backend mà không chủ động apply cấu hình mới như apply. Nó vẫn là một thao tác sinh/ghi đầu ra, không phải chỉ in một báo cáo.

Mã thành công giúp xác nhận một phần parse/validation/generation theo công cụ cài. Nó không biết chắc VLAN phía switch, gateway, DHCP server hoặc address có đang xung đột trong mạng thật.

Tài liệu mới còn có chi tiết về giai đoạn early boot/systemd generator khác invocation thông thường. Vì vậy không phát biểu tuyệt đối rằng mọi đường generate ở mọi giai đoạn đều không có tác động runtime. Xem [netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/) theo phiên bản/feature thực.

Lab quan sát không chạy generate trên root của máy thật chỉ để xem có lỗi không. Khi cần kiểm tra một cấu hình mới, đó là nhánh thay đổi có snapshot/baseline và phạm vi riêng.

### 7.3. Apply có thể làm gián đoạn đường đang quản trị

Apply gọi backend và có thể thay address, route, link hoặc các dependency. Nó không phải thao tác tương đương cat YAML.

Đặc biệt khi SSH qua interface cần thay, có thể mất phiên, mất đường về hoặc ảnh hưởng workload khác. Chuẩn bị console/recovery, cấu hình trước/sau, phương án hoàn nguyên và thời điểm kiểm chứng trước một thay đổi thật.

Không dùng apply như bước “refresh status” trong lab. Sửa một tên renderer rồi apply là chuyển quyền quản lý mạng, không phải đổi một nhãn hiển thị.

Cách apply phối hợp backend được mô tả trong [netplan apply](https://netplan.readthedocs.io/en/stable/netplan-apply/).

### 7.4. Try hỗ trợ kiểm soát nhưng không thay kế hoạch khôi phục

Try áp cấu hình rồi chờ xác nhận theo thời hạn; nếu không được xác nhận, nó có cơ chế rollback. Có giới hạn/known issues, nhất là các cấu hình/thiết bị ảo và tình huống phiên bản cụ thể.

Sau timeout/cancel, phải xác minh runtime và cấu hình trên đĩa đã ở trạng thái dự kiến. Không hứa rằng cứ chờ là mọi giá trị/thiết bị đều được khôi phục hoàn toàn.

Xem [netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/). Bài này không yêu cầu chạy try, và không dùng nó để khuyến khích đổi renderer trên máy từ xa chưa có console.

### 7.5. Có lệnh tên “status” vẫn cần xem tác động

Netplan status ở các phiên bản hỗ trợ cung cấp runtime view, nhưng tài liệu hiện mô tả dependency vào systemd-networkd và khả năng thử start nó nếu chưa bị mask.

Vì vậy, trong lab yêu cầu giữ nguyên trạng thái daemon, không gọi netplan status một cách tự động trên máy NetworkManager rồi coi đây là thao tác hoàn toàn không có tác động.

Có thể dùng ip và các lệnh đọc của backend đã active; ghi thiếu thông tin nếu chưa đủ. Xem [netplan status](https://netplan.readthedocs.io/en/stable/netplan-status/) và help/man của phiên bản cài trước khi chọn công cụ.

Điểm này giúp phân biệt ý định “quan sát” với tác động thật của một lệnh, không phải lý do để mask một service trong bài.

## 8. Những thành phần liên quan nhưng không đồng nhất với renderer

### 8.1. DHCP và Router Advertisement

YAML có thể yêu cầu DHCPv4/DHCPv6 hoặc hành vi liên quan IPv6 RA theo khóa/backend được hỗ trợ. Backend thực hiện hoặc phối hợp việc cấu hình theo cơ chế của nó.

Cần phân biệt:

~~~text
Ý định: bật DHCPv4
Cấu hình backend: chế độ DHCP phù hợp đã được sinh/đọc
Runtime: có address/route/lease thực hay chưa
Kết nối: gateway, DNS và ứng dụng có hoạt động theo mục tiêu không
~~~

DHCP true mà chưa có address không tự là lỗi YAML; có thể thiếu carrier, DHCP server, VLAN, policy hoặc backend chưa quản lý đúng link. Ngược lại, address tồn tại chưa chứng minh đó là lease vừa được lấy bằng cấu hình hiện tại.

Với IPv6, address, RA/on-link information, default route và DNS có vai trò khác nhau. Đừng kết luận chỉ từ một dòng inet6 link-local rằng đã có IPv6 tới mạng ngoài.

### 8.2. DNS và systemd-resolved

Nameservers trong Netplan là ý định cung cấp thông tin DNS theo cơ chế backend. Resolver thực của hệ thống có thể là systemd-resolved hoặc một cách triển khai khác.

Systemd-networkd, NetworkManager và systemd-resolved không phải ba renderer cùng loại:

| Thành phần | Vai trò trong mô hình |
|---|---|
| Netplan | Đọc khai báo, hợp nhất, sinh/phối hợp cấu hình |
| Networkd hoặc NetworkManager | Backend quản lý các thiết bị/kết nối được phân công |
| systemd-resolved nếu dùng | Dịch vụ phân giải tên và thông tin DNS theo cấu hình |
| Kernel | Link, address, route và xử lý packet |
| Ứng dụng | Sử dụng resolver/socket và thực hiện chức năng riêng |

Có DNS address trong YAML không bảo đảm lookup thành công. Backend có thể còn nhận DNS từ DHCP/RA/VPN theo policy; cần xem dữ liệu hợp nhất/runtime và resolver đang dùng.

Bài không sửa/etc/resolv.conf, không đổi symlink và không restart resolver để làm lab. Muốn sửa lỗi DNS phải biết chủ quản hiện tại trước.

### 8.3. Wait-online và network-online.target

Các service chờ mạng hoặc trạng thái online của backend phục vụ thứ tự khởi động theo định nghĩa/config. Chúng không phải phép kiểm tra mọi website hoặc database ngoài máy.

Một máy đạt một trạng thái online vẫn có thể không resolve được một domain cụ thể hoặc bị firewall chặn một port. Một wait-online chậm cũng không tự là lỗi Netplan; cần xem thiết bị nào được chờ và cấu hình chính sách.

Không tắt wait-online chỉ để thời gian boot ngắn hơn khi chưa biết service nào phụ thuộc mạng đó.

### 8.4. Runtime do VPN/container tạo

Thiết bị veth, bridge, VPN/tunnel hoặc route từ container runtime có thể do công cụ chuyên biệt quản lý, không nhất thiết được khai báo bền vững trong Netplan.

Không thêm mọi interface nhìn thấy vào YAML chỉ để Netplan get khớp toàn bộ ip link. Một số interface có vòng đời tạm và chủ quản ngoài Netplan.

Một cấu hình mạng có thể đúng khi Netplan quản lý uplink, NetworkManager quản lý Wi-Fi/VPN theo thiết kế và runtime tạo network riêng. Chẩn đoán từng phạm vi, không ép một công cụ sở hữu mọi thứ.

## 9. Lab quan sát: lập bản đồ quản lý mạng của VM Ubuntu

### 9.1. Điều kiện và kết quả cần có

Dùng một VM Ubuntu được phép đọc cấu hình, cùng network namespace của hệ điều hành cần quan sát. Không thực hiện trên một container rồi suy ngược cấu hình host.

Kết quả là một bảng đối chiếu, không phải một cấu hình mới:

~~~text
Interface runtime
→ Netplan ID/match nếu có
→ renderer khai báo hoặc kế thừa
→ backend đang quản lý theo chứng cứ
→ nguồn cấu hình/chủ quản
→ runtime address/route/DNS
→ phần chưa đủ dữ liệu
~~~

Không cần có cả hai backend. Nếu máy chỉ có NetworkManager hoặc chỉ networkd, đó là dữ kiện bình thường. Không cài/bật backend còn lại để hoàn thành bảng.

### 9.2. Ghi hệ điều hành và phiên bản gói

~~~bash
date -Is
cat /etc/os-release
command -v netplan
netplan --help
dpkg-query -W netplan.io systemd network-manager
~~~

Một gói không cài có thể làm dpkg-query báo thông tin/lỗi tương ứng. Ghi “không cài” thay vì coi version bằng 0 hoặc tự cài.

Help/khóa/tính năng thay đổi theo phiên bản và bản phân phối. Đọc man/help cài trên máy khi một tùy chọn không có; không lấy tài liệu stable mới làm bằng chứng mọi Ubuntu LTS cũ đã hỗ trợ.

### 9.3. Chụp kernel runtime

~~~bash
ip -br link
ip -br address
ip -4 route show
ip -6 route show
~~~

Chọn một interface phù hợp mục tiêu, không dùng tên từ ví dụ:

~~~bash
np_if='ten-interface-thuc-te'
ip link show dev "$np_if"
ip address show dev "$np_if"
~~~

Ghi trạng thái, address/prefix và route liên quan. UP/LOWER_UP chưa chứng minh Internet; address scope global cũng chưa là phép kiểm tra dịch vụ.

Nếu có bridge/bond, xác định interface nào giữ address và interface nào là member. Không yêu cầu IP phải nằm trên cổng vật lý chỉ vì đó là card có cable.

### 9.4. Xem trạng thái daemon mà không start/restart

~~~bash
systemctl is-active systemd-networkd.service
systemctl is-active NetworkManager.service
systemctl show systemd-networkd.service \
  -p ActiveState -p SubState -p UnitFileState
systemctl show NetworkManager.service \
  -p ActiveState -p SubState -p UnitFileState
~~~

Các trạng thái inactive, disabled hoặc unit không tồn tại cần ghi đúng. Enabled là policy boot, active là trạng thái runtime; chúng không thay cho ownership của từng thiết bị.

Không chạy start, enable, restart, stop hoặc mask trong lab. Một daemon active có thể quản lý thiết bị khác, hoặc chưa match thiết bị đang xét.

### 9.5. Kiểm kê nguồn Netplan ở mức cần thiết

Có quyền đọc thì xem tên/quyền file trong các thư mục cấu hình:

~~~bash
sudo ls -ld /lib/netplan /etc/netplan /run/netplan
sudo ls -l /lib/netplan
sudo ls -l /etc/netplan
sudo ls -l /run/netplan
~~~

Một thư mục không tồn tại có thể là đặc điểm của máy/gói. Không tạo nó chỉ để lệnh ls không báo lỗi.

Ghi basename, vị trí và những dấu hiệu nguồn gói/cloud-init/NM/automation. Tên file chỉ là đầu mối; muốn xác nhận cần đọc comment/nội dung liên quan và thông tin chủ quản được phép.

Không dump toàn bộ YAML có Wi-Fi/tunnel secrets vào báo cáo. Đọc đúng file/nhánh cần thiết trong phiên local và ghi lại renderer/ID/match không nhạy cảm.

### 9.6. Đọc merged config có mục tiêu

~~~bash
sudo netplan get network.renderer
~~~

Nếu đã xác minh ID enp1s0 thật trong YAML:

~~~bash
sudo netplan get network.ethernets.enp1s0
~~~

Thay ID khi khác. Không gọi tên interface runtime làm khóa mà chưa kiểm tra match/ID.

Trong bảng ghi:

~~~text
Renderer cấp tổng:
ID:
Match/set-name nếu có:
Renderer cấp definition nếu có:
DHCP/static/route/DNS liên quan:
Nguồn nào có thể khai báo/ghi đè giá trị:
~~~

Một giá trị không khai báo ở một cấp có thể được kế thừa/mặc định. Một lỗi parse hoặc key không có cần được giữ nguyên là dữ kiện, không dùng apply để “sửa trạng thái”.

### 9.7. Nhánh networkd đã active

Chỉ dùng nhánh này khi networkd đã active theo bước trước:

~~~bash
networkctl list --no-pager
networkctl status "$np_if" --no-pager
sudo journalctl -u systemd-networkd.service -b \
  --since '-15 minutes' --no-pager
~~~

Tìm trạng thái setup/operational, file cấu hình được nêu nếu có, address/route/lease và log gắn với link. Output phụ thuộc phiên bản.

Nếu backend báo unmanaged, quay lại renderer/match và chủ quản khác. Không reconfigure hoặc restart để ép nó managed.

Không mặc định mọi link “routable” đều đáp ứng mọi đích ứng dụng. Ghi góc nhìn của networkd và đối chiếu với kernel.

### 9.8. Nhánh NetworkManager đã active

Chỉ dùng khi NM đã active:

~~~bash
nmcli general status
nmcli device status
nmcli -f NAME,UUID,TYPE,DEVICE connection show --active
nmcli device show "$np_if"
sudo journalctl -u NetworkManager.service -b \
  --since '-15 minutes' --no-pager
~~~

Ghi connection profile/UUID đang active cho device nếu có. Một device không do NM quản lý cần được hiểu theo renderer/policy; không dùng device connect hoặc modify trong lab.

Nếu có YAML 90-NM và profile runtime tương ứng, đó là đầu mối tích hợp. Đối chiếu version/config và source, không chỉ suy từ prefix tên file.

Không mở --show-secrets và không đưa credential vào báo cáo.

### 9.9. Đối chiếu DNS nếu resolver đang hoạt động

Đầu tiên:

~~~bash
systemctl is-active systemd-resolved.service
~~~

Nếu đang active và công cụ có sẵn, có thể đọc:

~~~bash
resolvectl status
~~~

Ghi DNS theo link/route domain và scope liên quan. Không gọi đây là kết quả lookup đã thành công; chỉ là cấu hình/runtime view.

Nếu hệ thống dùng cơ chế resolver khác, ghi cơ chế thật và phần chưa biết; không cài/start systemd-resolved để làm bảng giống hướng dẫn.

### 9.10. Bảng tổng hợp và tiêu chí hoàn thành

| Interface | Netplan ID/match | Renderer dự kiến | Owner runtime theo chứng cứ | Nguồn bền vững | Điểm chưa rõ |
|---|---|---|---|---|---|
| Thiết bị 1 | ... | ... | networkctl/nmcli/log | file/provisioning/profile | ... |
| Thiết bị 2 nếu có | ... | ... | ... | ... | ... |

Hoàn thành khi giải thích được ít nhất một interface, hoặc ghi cụ thể vì sao dữ liệu hiện có chưa đủ. Không tự điền owner chỉ từ tên flavor Ubuntu.

Lab không chứng minh:

- Một thay đổi YAML mới sẽ apply thành công.
- Connectivity/DNS/service tới mọi đích.
- Persistence sau boot/reprovision.
- Chuyển renderer có thể không gián đoạn.
- Mọi interface tạm đều có YAML tương ứng.

Không có thay đổi cấu hình nào cần rollback sau lab, vì các bước chính chỉ quan sát. Nếu vô tình đã thay đổi, ghi rõ hành động và trạng thái thật; không báo “read-only” chỉ vì mục tiêu ban đầu là đọc.

## 10. Chẩn đoán sự khác nhau giữa các lớp

### 10.1. YAML đúng ý nhưng chưa có address mong đợi

Kiểm tra theo thứ tự:

1. Đang đọc đúng merged config hay chỉ một file?
2. ID/match có chọn đúng device hiện tại không?
3. Renderer có đúng và backend có đang quản lý device không?
4. Có native config/profile hoặc automation khác tác động không?
5. Backend log có parse/activation/DHCP/link error không?
6. Address/route có trên interface master như bridge thay vì member không?
7. Có điều kiện hạ tầng như carrier/VLAN/DHCP chưa đạt không?

Không bỏ qua những bước này rồi thêm address bằng ip để “hoàn thành Netplan”; lệnh runtime có thể che trạng thái sai mà không sửa nguồn.

### 10.2. Runtime có address không thấy trong YAML

Các khả năng:

- DHCP/RA đã cấp thông tin theo ý định động.
- Một profile native hoặc backend khác quản lý.
- Một lệnh ip tạm đã được thực hiện.
- VPN/container/proxy runtime tạo cấu hình.
- YAML được đọc thiếu file/nhánh hoặc ID không khớp.
- Runtime còn lại từ cấu hình trước, chưa được tái cấu hình như dự định.

Không tự xóa address; nó có thể là đường đang quản trị hoặc một address hợp lệ động. Trước hết xác minh nguồn, timestamp và dependency.

### 10.3. Cả hai daemon active và route thay đổi qua lại

Đây là một dấu hiệu cần xem ownership, không phải bằng chứng đủ để tắt ngay một service.

Chụp đúng interface, active profile/match, nguồn file và log. Hai backend có thể đúng khi quản lý hai thiết bị riêng; sai phạm vi mới là điều cần sửa.

Tắt toàn bộ NetworkManager có thể làm mất Wi-Fi/VPN, còn tắt networkd có thể ảnh hưởng uplink/bridge khác. Chỉ thay sau khi đã có bản đồ thiết bị và kế hoạch chuyển quyền.

### 10.4. Thay đổi biến mất sau apply hoặc boot

Nếu sửa trực tiếp file sinh trong /run, lần generate có thể tái tạo nó từ nguồn YAML. Nếu sửa runtime bằng ip, backend/boot có thể tái cấu hình theo nguồn khác.

Nếu sửa một YAML nguồn sinh từ automation hoặc profile tích hợp, cần thay tại điểm quản trị phù hợp. Không suy mọi trường hợp đều do cloud-init và tắt nó để thử.

Đối chiếu bốn thời điểm: trước sửa, sau sửa runtime, sau apply/reconfigure và sau boot/provisioning nếu thuộc phạm vi kiểm tra. Giữ phiên bản/config cùng timeline.

### 10.5. Generate thành công nhưng mất kết nối sau apply

Generate không kiểm tra đầy đủ hạ tầng và đường về. Có thể YAML/schema hợp lệ nhưng gateway, VLAN, route metric, DNS hoặc address không phù hợp mạng thật.

Trong sự cố thật, dùng console/recovery đã chuẩn bị, đọc runtime/log và nguồn cấu hình. Không apply lặp hoặc đổi renderer ngẫu nhiên. Khôi phục đúng phần thay đổi theo kế hoạch, rồi kiểm chứng cả cấu hình trên đĩa và trạng thái hiện tại trước reboot.

Bài không đưa lệnh hoàn nguyên chung cho mọi máy vì chúng phụ thuộc nguồn cấu hình và đường quản trị cụ thể.

## 11. Ví dụ đọc kiến trúc mà không apply

### 11.1. VM server dùng networkd

Dữ liệu học tập:

~~~text
Merged YAML: renderer cấp network là networkd.
Definition enp1s0 yêu cầu DHCPv4.
systemd-networkd: active.
NetworkManager: không cài.
networkctl status enp1s0: có cấu hình phù hợp và address động.
ip: thấy address/prefix và route qua enp1s0.
~~~

Có thể kết luận dữ liệu phù hợp một VM dùng Netplan để mô tả enp1s0, networkd làm backend và runtime đang có kết quả cấu hình động.

Chưa đủ kết luận DHCP/DNS/service sẽ ổn mãi hoặc mọi thứ bền sau reprovision. Cần kiểm chứng theo mục tiêu và biết nguồn YAML, chẳng hạn bộ cài hay cloud-init.

Không cần cài NetworkManager để làm Netplan “đủ thành phần”. Hai backend là lựa chọn theo nhu cầu, không phải hai gói bắt buộc cùng chạy.

### 11.2. Desktop dùng NetworkManager và tích hợp Netplan

Dữ liệu:

~~~text
NetworkManager: active, profile Wi-Fi đang active.
Có YAML 90-NM-<UUID> liên quan profile.
Có profile runtime được sinh theo tích hợp của bản gói.
networkctl không quản lý Wi-Fi theo trạng thái quan sát.
~~~

Cấu trúc có thể phù hợp tích hợp NM–Netplan: giao diện desktop/NM tạo cấu hình bền, Netplan lưu/sinh theo cơ chế và NM vận hành connection.

Không suy GUI bypass Netplan hoặc networkctl unmanaged là lỗi Wi-Fi. Cần đọc nmcli, YAML/UUID và log trong phạm vi này.

Đồng thời, không lấy ca này áp vào mọi Ubuntu cũ hoặc mọi distro chạy NetworkManager. Giữ thông tin version/integration trong báo cáo.

### 11.3. Hai backend cho hai interface

Ví dụ khai báo:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
    enp2s0:
      renderer: NetworkManager
      dhcp4: true
~~~

Nếu runtime xác nhận networkd quản lý enp1s0 và NM quản lý enp2s0, cả hai active có thể là cấu hình đúng. Nói “chỉ được có một daemon mạng trên cả máy” sẽ bỏ qua phạm vi thiết bị.

Cần biết các thiết bị ảo/master liên quan và kiểm tra không có native profile/config cạnh tranh trên cùng thiết bị. YAML chỉ nêu ý định; owner runtime vẫn cần chứng cứ.

### 11.4. Một nhãn renderer không sửa được mọi lỗi

Giả sử DHCP không nhận lease vì NIC nằm sai VLAN. Đổi renderer từ networkd sang NetworkManager có thể không giải quyết nguyên nhân, đồng thời tạo thêm thay đổi về profile/policy và mất đường quản trị.

Nếu lỗi là một backend không hỗ trợ tính năng thực sự cần, đổi backend có thể là lựa chọn có cơ sở. Nhưng cần kiểm tra hỗ trợ, chuyển cấu hình, credential, DNS, route, boot và phương án lùi; không chỉ sửa một dòng rồi restart.

Bài về vai trò các thành phần giúp quyết định có cần chuyển hay chỉ cần sửa đúng lớp.

## 12. Bài tập tự thực hành và phân tích

Làm phần đề trước khi đọc đáp án ở phần 13. Không chạy apply/try, không chuyển renderer và không tắt daemon trên máy thật để giải các câu này.

### Bài 1 — Gán trách nhiệm

Gán các hành động sau cho lớp phù hợp, nêu nơi cần quan sát:

- Lưu ý định DHCPv4 cho một interface.
- Chuyển YAML sang định dạng backend.
- Quản lý một active connection profile.
- Giữ address và route đang dùng để xử lý packet.
- Phân giải một tên bằng resolver đã cấu hình.
- Cung cấp cấu hình mạng từ metadata của VM.

Có phải tất cả đều do một daemon tên Netplan trực tiếp làm không?

### Bài 2 — Đọc một YAML đơn giản

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    ens3:
      dhcp4: true
~~~

1. version 2 có phải IPv6/phiên bản phần mềm không?
2. networkd chỉ tới backend/service nào?
3. Có thể kết luận địa chỉ IP cụ thể hoặc Internet đã hoạt động không?
4. Dhcp4 true có chứng minh mọi IPv6 bị tắt không?

### Bài 3 — Renderer kế thừa

Dữ liệu:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
    enp2s0:
      renderer: NetworkManager
      dhcp4: true
~~~

Xác định renderer dự kiến của từng definition. Cả hai service active có tự là lỗi không? Cần bằng chứng runtime nào trước khi xác nhận ownership?

### Bài 4 — ID và tên interface

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    uplink:
      match:
        name: enp1s0
      dhcp4: true
~~~

Khi đọc nhánh Netplan, dùng ID nào? Khi xem interface bằng ip hoặc networkctl, dùng tên nào trong mô hình này? Vì sao không đổi tên card thành uplink chỉ từ ID?

### Bài 5 — Hai file và danh sách address

Hai file khác tên, thứ tự 10 rồi20:

~~~text
10-base.yaml:
  dhcp4: true
  addresses: [192.0.2.10/24]

20-extra.yaml, cùng definition:
  dhcp4: false
  addresses: [192.0.2.20/24]
~~~

Phân tích dhcp4 và danh sách address theo mô hình merge đã học. Có được mặc định address 10 bị xóa không? Công cụ nào dùng đọc merged view mà chưa apply?

### Bài 6 — Cùng basename và khác basename

So sánh:

1. /run/netplan/10-site.yaml và /etc/netplan/10-site.yaml.
2. /etc/netplan/10-base.yaml và /lib/netplan/20-extra.yaml.

Vì sao không thể dùng cùng một câu “/etc luôn thắng /lib” để giải thích mọi xung đột? Phải phân biệt shadow toàn file với merge theo thứ tự tên thế nào?

### Bài 7 — Ba trạng thái không khớp

Một YAML mới có address A; file backend đã được sinh theo A; ip vẫn thấy address B. Bạn chỉ biết generate đã thành công.

Đã đủ để báo thay đổi mạng hoàn tất chưa? Nêu các giả thuyết hợp lý và dữ kiện cần đọc tiếp, không dùng apply như một phép kiểm tra không tác động.

### Bài 8 — Chỉnh runtime bằng ip

Một người thêm address bằng ip, thấy kết nối thành công rồi báo Netplan đã lưu. Sau reboot address mất.

Giải thích sự khác nhau giữa runtime và nguồn bền vững. Cần xác định những gì trước khi viết cấu hình lâu dài để tránh cạnh tranh chủ quản?

### Bài 9 — Sửa file trong /run

Bạn sửa một file sinh dưới /run/systemd/network. Sau lần apply tiếp theo, nội dung trở lại.

Có nhất thiết là lỗi quyền hoặc bị cloud-init ghi đè không? Nên sửa ở đâu trong quy trình được quản lý và cần đối chiếu những nguồn nào?

### Bài 10 — Desktop và GUI

Máy Ubuntu có tích hợp NetworkManager–Netplan; người dùng sửa connection bằng GUI, sau đó có YAML 90-NM tương ứng và profile runtime.

1. Có thể nói GUI không liên quan Netplan không?
2. NM profile UUID có phải MAC/interface name không?
3. Temporary VPN connection có bắt buộc được lưu giống profile bền vững không?
4. Vì sao cần giữ thông tin bản gói/integration khi mô tả?

### Bài 11 — Unmanaged và cả hai daemon

Nmcli báo enp1s0 unmanaged. Networkd đang quản lý enp1s0 theo thiết kế; NM quản lý Wi-Fi khác.

Có cần ép managed yes hoặc tắt networkd không? Nếu cả hai cùng cố quản lý enp1s0 ngoài thiết kế thì cần thu thập gì trước thay đổi?

### Bài 12 — Generate, apply, try

Phân biệt tác động của ba lệnh. Vì sao generate thành công chưa chứng minh gateway/DNS đúng? Vì sao try không thay console/recovery và kiểm tra cấu hình trên đĩa sau timeout?

### Bài 13 — Lệnh đọc trạng thái có tác động phụ

Mục tiêu lab là không start daemon nào. Networkd đang inactive, NM đang active. Bạn định dùng netplan status mà chưa đọc tài liệu bản cài.

Cần lưu ý gì theo mô tả hiện tại của lệnh? Những nguồn đọc nào phù hợp hơn để giữ mục tiêu lab? Có cần mask networkd để “an toàn hóa” câu lệnh không?

### Bài 14 — Cloud-init là đầu mối, chưa phải kết luận

Bạn thấy một file tên 50-cloud-init.yaml và một thay đổi mạng đã mất sau một sự kiện vận hành.

Có thể chắc file đó bị ghi lại ở mọi boot hoặc cứ tắt cloud-init là giải quyết không? Nêu các nguồn/timeline cần xem trước khi quyết định thay đổi nguồn cấu hình.

### Bài 15 — DNS và online

Merged YAML có nameservers. Backend báo một trạng thái online/routable. Một ứng dụng không truy cập được dịch vụ theo tên.

Đã đủ phủ nhận lỗi DNS, policy hoặc ứng dụng chưa? Phân biệt vai trò renderer, resolver và phép kiểm tra dịch vụ. Có cần sửa/etc/resolv.conf ngay không?

### Bài 16 — Báo cáo bản đồ quản lý

Dữ liệu học tập:

~~~text
ens3 có address động và route trong ip.
Merged YAML có renderer networkd và definition ens3 bật DHCPv4.
networkd active; networkctl có dữ liệu phù hợp cho ens3.
NetworkManager không cài.
YAML có nguồn provisioning, chưa kiểm chứng reprovision.
Không chạy generate/apply/try trong buổi quan sát.
~~~

Viết báo cáo 5–7 câu nêu điều được hỗ trợ, giới hạn và bước tiếp theo nếu cần thay đổi. Không báo mọi dịch vụ ngoài máy hoặc persistence sau reprovision đã PASS.

## 13. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Ý định DHCP có thể nằm trong YAML/profile nguồn; Netplan thực hiện parse/merge/generation theo quy trình. NetworkManager quản lý active connection profile trong phạm vi được phân công; networkd quản lý link qua native config của nó.

Kernel giữ trạng thái address/route và xử lý packet theo cơ chế. Resolver như systemd-resolved nếu được dùng xử lý phần phân giải tên tương ứng; provisioning/cloud-init có thể cung cấp/sinh nguồn cấu hình.

Không có nghĩa một daemon Netplan trực tiếp sở hữu và duy trì tất cả việc này. Cần nhìn từng lớp và API/service thực.

### Đáp án 2

1. Version 2 là định dạng cấu hình, không phải family hay phiên bản package.
2. Renderer networkd chọn systemd-networkd.
3. Chưa đủ; YAML mô tả DHCPv4, chưa cho biết lease/address/route/connectivity thực.
4. Không; cơ chế IPv6/RA/DHCPv6 còn có cấu hình và mặc định riêng theo backend.

Ens3 cũng phải tồn tại/match đúng trên máy thật. Một YAML hợp lệ không tạo ra card vật lý không có.

### Đáp án 3

Enp1s0 kế thừa networkd trong ví dụ; enp2s0 chọn NetworkManager cụ thể. Cả hai service active có thể đúng khi quản lý hai phạm vi thiết bị riêng.

Cần networkctl/nmcli đúng device, active profile/config match, log và runtime để xác nhận. Cũng cần biết native config hoặc automation khác có cạnh tranh cùng device không.

### Đáp án 4

ID là uplink, nên nhánh Netplan liên quan nằm dưới ethernets.uplink theo cú pháp truy vấn phù hợp. Interface runtime được match là enp1s0 trong ví dụ.

ID không phải lệnh đổi tên. Set-name/udev là cơ chế khác cần khai báo và điều kiện riêng. Không sửa tên runtime chỉ để ID và interface giống nhau.

### Đáp án 5

Dhcp4 là Boolean/scalar nên giá trị sau có thể ghi đè thành false. Danh sách address không được mặc định thay toàn bộ; trong mô hình merge sequence có thể nối, khiến cả 10 và 20 còn trong merged config.

Đọc netplan get cho definition đúng để kiểm tra kết quả, không apply để “xem thử”. Các address là dữ liệu tài liệu, không phải lệnh cấp IP thật.

### Đáp án 6

Cặp cùng basename dùng quy tắc shadow theo vị trí, với/run cao hơn/etc trong mô hình được nêu. File được shadow không chỉ mất một khóa; nó có thể không được đọc như một file độc lập nữa.

Cặp khác basename xét thứ tự từ điển của tên, rồi merge theo kiểu giá trị, bất kể chỉ nhìn vị trí. Vì vậy20-extra ở tầng thấp vẫn có thể được xét sau10-base khác tên. Cần cả vị trí, basename và cấu trúc dữ liệu, không chỉ một quy tắc thư mục.

### Đáp án 7

Chưa hoàn tất. Generate thành công chưa apply trạng thái mới. Backend có thể chưa đọc/kích hoạt, không quản lý đúng device, hoặc bị native config/profile khác tác động. Runtime B cũng có thể là giá trị động/cũ cần được hiểu.

Đọc merged YAML, output/backend match, service/device status, log và ip cùng timestamp. Nếu thay đổi thật cần apply/try, chuẩn bị baseline, console và phương án hoàn nguyên trước, không coi đó là lệnh đọc.

### Đáp án 8

Ip thay runtime không tự lưu vào Netplan. Sau boot hoặc backend tái cấu hình, nguồn bền vững có thể được áp lại và address tạm mất.

Trước khi lưu cần xác định ID/match, renderer, owner runtime, native profile/config, provisioning/automation và mục tiêu address/route/DNS. Sửa đúng nguồn được quản lý rồi kiểm chứng, tránh giữ hai cơ chế cạnh tranh cho cùng thiết bị.

### Đáp án 9

Không nhất thiết do cloud-init hoặc quyền. File/run có thể là output được Netplan sinh lại từ YAML, nên chỉnh tay bị thay là hành vi phù hợp với quy trình.

Cần thay tại nguồn có thẩm quyền: YAML được quản trị trực tiếp, GUI/NM tích hợp hoặc provisioning/automation theo thiết kế. Đối chiếu merged config và native backend config để biết nguồn nào thật sự quyết định. Không tự xóa file sinh để ngăn regeneration.

### Đáp án 10

Không thể nói GUI tách khỏi Netplan trong hệ thống tích hợp đã nêu. NM dùng API/tầng lưu theo tích hợp, còn NM vẫn vận hành connection.

Profile UUID định danh profile, không phải MAC hoặc tên interface. Temporary connection không bắt buộc được persist theo cùng cách. Bản gói/tích hợp quan trọng vì behavior này không đại diện mọi NM upstream hoặc Ubuntu cũ.

### Đáp án 11

Không cần ép NM quản lý enp1s0 khi networkd sở hữu đúng thiết kế; unmanaged trong góc nhìn NM có thể hợp lệ.

Nếu có cạnh tranh thật, ghi per-device owner, renderer hợp nhất, native config/profile, DHCP/route và log theo thời gian. Lập kế hoạch chuyển/loại nguồn xung đột có mục tiêu, không tắt toàn bộ daemon đang phục vụ device khác.

### Đáp án 12

Generate sinh cấu hình backend và có tác động ghi output; apply sinh/phối hợp backend để thay runtime; try áp thử có cơ chế xác nhận/rollback.

Validation không kiểm chứng toàn bộ mạng vật lý, DHCP, gateway, DNS hay đường về. Try có giới hạn/known issues; sau timeout/cancel phải xác minh runtime và disk config, không dựa duy nhất vào lời hứa tự rollback. Console/recovery vẫn cần khi đường quản trị có thể bị thay.

### Đáp án 13

Tài liệu hiện mô tả netplan status có thể thử start networkd để lấy dữ liệu nếu chưa bị mask. Vì thế không tự dùng nó trong lab yêu cầu không đổi trạng thái daemon.

Dùng ip và lệnh đọc của NM đã active, cùng get cho merged intent và đọc cấu hình cần thiết. Không cần mask networkd: mask cũng là thay đổi hệ thống, ngoài mục tiêu quan sát. Ghi dữ liệu còn thiếu thay vì gây thêm thay đổi để có một báo cáo đầy đủ hình thức.

### Đáp án 14

Tên file là đầu mối, chưa đủ để kết luận mọi boot đều ghi lại. Cần nguồn datasource/template, cloud-init state/vòng đời, automation khác và sự kiện cụ thể đã xảy ra.

Đối chiếu trước sửa, sau sửa, sau apply/reconfigure, sau boot/reprovision nếu có. Xác định điểm cấu hình bền vững được phép thay; không tắt cloud-init hoặc clean/re-run để đoán nguyên nhân.

### Đáp án 15

Chưa đủ. Nameservers trong intent và trạng thái online của backend không thay một phép lookup/route/service cụ thể.

Renderer quản lý link/connection; resolver có vai trò phân giải theo cấu hình thực; ứng dụng còn chịu policy, TLS, port và backend riêng. Đọc resolver runtime và thử mục tiêu phù hợp theo quyền trước khi sửa. Không đổi resolv.conf khi chưa biết ai quản lý nó.

### Đáp án 16

Một cách viết:

~~~text
Trong buổi quan sát, ens3 có address động và route trong kernel.
Merged Netplan chọn networkd và yêu cầu DHCPv4 cho definition ens3.
Networkd đang active, networkctl có dữ liệu phù hợp cho thiết bị đó.
Dữ liệu hỗ trợ mô hình Netplan khai báo và networkd làm backend của ens3.
NetworkManager không cài, nên không cần bật/cài thêm để giải thích trạng thái hiện tại.
Chưa kiểm chứng dịch vụ ngoài máy hoặc persistence qua reprovision.
Nếu cần thay đổi, phải xác định nguồn provisioning và chuẩn bị kế hoạch áp/hoàn nguyên;
buổi này không chạy generate/apply/try.
~~~

Nếu đây chỉ là dữ liệu đề, ghi rõ là phân tích ca học tập. Không trình bày như kết quả lệnh bạn đã thực thi trên một VM thật.

## 14. Mẫu ghi nhận trước một thay đổi Netplan

~~~text
Mục tiêu:
  Thiết bị/connection nào cần đổi và vì sao?

Nguồn quản trị:
  YAML thủ công / bộ cài / cloud-init / NM integration / automation.
  File hoặc profile nào có thẩm quyền và ai có thể sinh lại?

Khai báo:
  ID, match, tên interface thật, renderer cấp tổng/cấp definition.
  Kết quả merge và nguồn file liên quan.

Backend:
  Service nào đang active, ai quản lý từng device?
  Native config/profile và output được sinh nào đang tham gia?

Runtime:
  Address/prefix, route, DNS/resolver và các dependency.
  Bridge/bond/VLAN/VPN/container liên quan.

Kế hoạch:
  Baseline, cấu hình mong đợi và phạm vi tác động.
  Console/recovery, thời điểm và cách hoàn nguyên.
  Cách kiểm tra parse/generation, apply/try và runtime theo phiên bản.

Kiểm chứng:
  Device đúng, source/route/DNS đúng.
  Dịch vụ theo mục tiêu và đường về.
  Persistence sau boot/provisioning nếu thuộc phạm vi.
  Phần chưa kiểm chứng hoặc blocker.
~~~

Netplan giúp quản trị khai báo mạng nhất quán, còn backend biến khai báo phù hợp thành kết nối vận hành. Khi đọc được quan hệ giữa nguồn, renderer, backend và runtime, bạn có thể sửa đúng nơi và giải thích vì sao một máy đang có trạng thái mạng hiện tại.
