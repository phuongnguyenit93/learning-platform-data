# Cài Ubuntu trong VirtualBox hoặc KVM theo điều kiện máy chủ

Máy ảo cho phép thực hành quản trị Ubuntu trong một hệ thống có nhân, dịch vụ, đĩa và mạng riêng mà không cần thay hệ điều hành của máy đang dùng. Để môi trường đó hữu ích, cần chọn công cụ phù hợp với máy chủ chạy ảo hóa, cấp đủ tài nguyên và xác nhận Ubuntu thật sự khởi động từ đĩa đã cài.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Môi trường thực hành**, tạo nền tảng cho việc quản lý nhân, cài gói bằng APT hoặc Snap, cấu hình Netplan và nâng cấp LTS.

## 1. Mục tiêu và phạm vi thực hành

Sau bài học, bạn có thể:

- Chọn VirtualBox hoặc KVM dựa trên hệ điều hành host, kiến trúc và khả năng ảo hóa.
- Tạo máy ảo Ubuntu từ ISO cùng một đĩa ảo mới.
- Cài Ubuntu bằng trình cài đặt trong máy khách.
- Phân biệt thao tác trên host và guest.
- Kiểm tra đăng nhập, tài nguyên, mạng và khả năng khởi động lại sau cài.

Bài dùng **Ubuntu Server LTS với cài đặt thủ công** làm tuyến thực hành chính, vì phù hợp với các bài dòng lệnh và quản trị máy chủ. Có thể chọn Desktop nếu cần giao diện đồ họa, nhưng phải kiểm tra yêu cầu tài nguyên của chính bản Desktop được tải.

Các tên màn hình có thể thay đổi giữa phiên bản phần mềm. Hãy đối chiếu chức năng của màn hình với thông số của bài, không tìm một vị trí nút cố định nếu giao diện đã khác.

## 2. Phân biệt host, hypervisor và guest

- **Host:** hệ điều hành và máy đang cung cấp tài nguyên để chạy máy ảo.
- **Hypervisor hoặc lớp ảo hóa:** cung cấp và quản lý phần cứng ảo cho guest.
- **Guest:** Ubuntu được cài bên trong máy ảo.
- **Console máy ảo:** màn hình và bàn phím ảo để tương tác với guest, kể cả khi mạng guest chưa hoạt động.

```text
Máy vật lý / host
  CPU, RAM, ổ lưu trữ, kết nối mạng
                   |
      VirtualBox hoặc QEMU/KVM + libvirt
                   |
             Máy ảo Ubuntu
      vCPU, RAM ảo, đĩa ảo, card mạng ảo
                   |
          Lệnh và dịch vụ trong guest
```

Với KVM, nhân Linux hỗ trợ cơ chế ảo hóa; QEMU cung cấp nhiều thành phần của máy ảo; libvirt tổ chức việc quản lý; virt-manager là một giao diện đồ họa có thể dùng để điều khiển. Đây là các vai trò phối hợp, không phải những tên hoàn toàn thay thế nhau.

Trong bài, mỗi nhóm lệnh đều ghi rõ nơi chạy. Cài một gói trên host không có nghĩa gói đó xuất hiện trong guest. Khởi động lại guest cũng không đồng nghĩa khởi động lại host.

## 3. Chọn nhánh theo điều kiện host

| Điều kiện | Nhánh nên đánh giá | Điều cần kiểm tra |
|---|---|---|
| Host Windows trên x86-64 | VirtualBox cho host được hỗ trợ | Phiên bản hỗ trợ Windows hiện tại, khả năng ảo hóa và tương tác với các tính năng hypervisor của Windows |
| Host Linux x86-64 có KVM khả dụng | QEMU/KVM với libvirt | Thiết bị KVM, quyền quản lý, tài nguyên và mạng ảo |
| Host Linux muốn dùng giao diện VirtualBox | VirtualBox cho host được hỗ trợ | Module host, Secure Boot nếu liên quan và việc phối hợp với giải pháp ảo hóa khác |
| Host ARM64, chẳng hạn một số máy Mac | Xác minh hỗ trợ theo đúng phiên bản và kiến trúc | Không mặc định ISO amd64 sẽ chạy bằng tăng tốc phần cứng |
| Host hiện là một máy ảo hoặc máy thuê đám mây | Cần kiểm tra nested virtualization | Host bên ngoài có cho phép và cung cấp khả năng ảo hóa lồng nhau không? |

VirtualBox có phần mềm cho nhiều hệ điều hành host, nhưng tổ hợp host, guest và kiến trúc phải được kiểm tra theo phiên bản đang cài. Không suy rằng mọi bản VirtualBox đều có khả năng giống nhau trên mọi kiến trúc. [Cấu hình máy ảo VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.1/user/BasicConcepts.html).

Đối với host ARM, dùng ảnh guest ARM phù hợp khi giải pháp ảo hóa hỗ trợ. Chạy guest khác kiến trúc bằng giả lập là một tình huống khác, có thể có giới hạn hiệu năng và nằm ngoài tuyến thực hành cơ bản này.

## 4. Chuẩn bị thông số máy ảo

Các con số dưới đây là **đề xuất cho bài lab nhẹ**, không phải yêu cầu tối thiểu chính thức cho mọi bản Ubuntu:

| Thông số | Máy Ubuntu Server thực hành |
|---|---|
| Tên máy ảo | `ubuntu-lab-01` |
| vCPU | 2 nếu host có đủ tài nguyên để chia sẻ |
| RAM guest | 4 GiB cho bài lab nhẹ |
| Đĩa ảo mới | 40 GiB, có thể cấp phát động |
| Card mạng | Một card, mạng NAT phù hợp công cụ |
| Môi trường cài đặt | Một bản Ubuntu Server LTS còn được hỗ trợ |
| Nguồn cài | ISO đúng kiến trúc đã kiểm tra |

Nếu host không còn đủ RAM cho chính nó và các ứng dụng đang mở, hãy giảm số máy ảo chạy đồng thời hoặc chọn máy host khác. Cấp nhiều vCPU không tự làm máy nhanh hơn; tranh chấp tài nguyên có thể làm cả host và guest chậm.

Đĩa cấp phát động có thể chiếm ít chỗ lúc đầu nhưng vẫn tăng khi guest ghi dữ liệu. Phải giữ đủ dung lượng thật trên host cho đĩa, ISO, nhật ký và các bản lưu trạng thái hoặc snapshot. Dung lượng danh nghĩa của đĩa ảo không thay thế dung lượng còn trống trên host.

Nếu chọn Ubuntu Desktop, đối chiếu yêu cầu chính thức của bản phát hành và cấp thêm tài nguyên phù hợp. Đừng lấy cấu hình lab Server ở bảng trên làm khuyến nghị cho một desktop hoặc tác vụ phát triển nặng.

## 5. Tải và kiểm tra ISO

Tải ISO từ nguồn Ubuntu chính thức, ghi lại tên tệp, dòng LTS và kiến trúc. Ảnh cài đặt Server khác với một ảnh cloud được thiết kế để tự khởi tạo; trong bài này chọn ISO có trình cài đặt. [Tải Ubuntu Server](https://ubuntu.com/download/server).

Với host x86-64 và nhánh thực hành tăng tốc cùng kiến trúc, ảnh thường cần là `amd64`. Tên đó áp dụng cho môi trường x86-64 tương thích, không chỉ CPU mang nhãn AMD. Với host và guest ARM64 được hỗ trợ, chọn ảnh tương ứng.

Có thể tính SHA-256 để đối chiếu giá trị từ nguồn Ubuntu:

**Trên host Windows, PowerShell:**

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Lab\ubuntu-server.iso'
```

**Trên host Linux:**

```bash
sha256sum /duong-dan/ubuntu-server.iso
```

Thay đường dẫn bằng tệp thực tế. Tính được hash chưa đủ để xác nhận; phải so sánh với giá trị được công bố cho đúng tên tệp. Xác minh chữ ký của danh sách checksum cung cấp thêm căn cứ về nguồn gốc, theo hướng dẫn chính thức. [Kiểm tra bản tải Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu).

Không cần tạo USB để cài vào máy ảo: hypervisor có thể gắn ISO như một ổ quang ảo.

## 6. Nhánh A: tạo máy ảo bằng VirtualBox

### 6.1. Chuẩn bị trên host

Cài phiên bản VirtualBox hỗ trợ host từ nguồn chính thức, rồi mở trình quản lý. Nếu bộ cài yêu cầu quyền hoặc khởi động lại host, thực hiện theo hướng dẫn của phiên bản đó và điều kiện quản trị máy.

Trước khi bắt đầu, lưu công việc đang mở trên host. Bài thực hành không yêu cầu tắt các tính năng bảo vệ của host. Nếu gặp lỗi tương thích hypervisor, hãy ghi mã lỗi và đọc hướng dẫn đúng phiên bản trước khi thay đổi tính năng hệ thống.

### 6.2. Tạo cấu hình guest

Tạo một máy mới với tên đã chọn, chọn tệp ISO và chọn loại hệ điều hành phù hợp. Nếu giao diện có chế độ cài tự động, chọn bỏ qua để dùng trình cài đặt thủ công trong bài. Cấp RAM, vCPU, đĩa mới và kiểm tra bản tổng hợp trước khi khởi động. [Tạo máy Ubuntu với VirtualBox](https://ubuntu.com/tutorials/how-to-run-ubuntu-desktop-on-a-virtual-machine-using-virtualbox).

Các lựa chọn cho bài lab:

1. Chọn thư mục lưu máy ảo có đủ dung lượng trên host.
2. Gắn đúng ISO Ubuntu Server đã kiểm tra.
3. Cấp tài nguyên theo bảng lab hoặc thông số đã điều chỉnh cho host.
4. Tạo **đĩa ảo mới**, không gắn một đĩa vật lý có dữ liệu.
5. Chọn một card mạng ở chế độ NAT.
6. Giữ chế độ firmware nhất quán giữa lần cài và những lần khởi động sau.

Một đĩa ảo mới là tệp được hypervisor quản lý trên host. Đây là đích sẽ được trình cài đặt Ubuntu phân vùng. Kiểm tra tên máy, tên đĩa và dung lượng trước khi chuyển sang bước cài đặt.

Bài không cần shared folder, shared clipboard, kéo thả tệp hoặc USB passthrough. Chỉ bật thêm những tính năng đó khi có mục đích thực hành cụ thể và đã hiểu phạm vi trao đổi giữa host với guest.

### 6.3. Khởi động và giữ console

Khởi động máy ảo, kiểm tra màn hình xuất hiện từ ISO. Nếu chưa có cửa sổ trình cài đặt, xem trạng thái máy ảo, ổ quang ảo và thứ tự boot thay vì tạo liên tiếp nhiều máy mới.

Giữ khả năng mở console trong những bài mạng tiếp theo. Console là đường tiếp cận hữu ích khi cấu hình mạng hoặc SSH của guest bị sai.

## 7. Nhánh B: tạo máy ảo bằng KVM và virt-manager

Nhánh mẫu này giả định **host là Ubuntu x86-64 có giao diện đồ họa** và bạn được phép cài công cụ ảo hóa trên host. Nếu host là Linux khác hoặc có kiến trúc khác, cần dùng tên gói và yêu cầu tương ứng; không sao chép nguyên lệnh cài Ubuntu sang mọi Linux.

### 7.1. Cài công cụ trên host Ubuntu

Các lệnh trong phần này chạy trên **host**, không phải trong guest:

```bash
sudo apt update
sudo apt install qemu-kvm libvirt-daemon-system libvirt-clients virt-manager cpu-checker
```

Đọc danh sách thay đổi trước khi đồng ý cài. Sau đó kiểm tra:

```bash
kvm-ok
ls -l /dev/kvm
```

`kvm-ok` thuộc gói cpu-checker. Nếu báo thiếu hỗ trợ, xem khả năng CPU, thiết lập ảo hóa trong firmware và điều kiện nested virtualization khi host cũng là máy ảo. Chỉ có một cờ CPU chưa chứng minh toàn bộ môi trường KVM đã dùng được. [Thiết lập libvirt trên Ubuntu](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/).

### 7.2. Kiểm tra kết nối quản lý

Mở virt-manager và chọn kết nối QEMU/KVM ở phạm vi hệ thống cho bài lab. Có thể đối chiếu bằng:

```bash
virsh --connect qemu:///system list --all
```

Nếu gặp lỗi quyền, kiểm tra cách cấp quyền của bản Ubuntu đang dùng. Trong môi trường sử dụng nhóm `libvirt`, có thể thêm đúng người dùng quản lý theo hướng dẫn của hệ thống rồi đăng xuất, đăng nhập lại để quyền nhóm có hiệu lực. Không mở quyền toàn bộ tệp thiết bị hoặc thư mục đĩa ảo để thử khắc phục.

Phạm vi `qemu:///system` và `qemu:///session` có danh sách máy và cấu hình riêng. Nếu máy đã tạo “biến mất”, xác nhận bạn đang nhìn cùng một kết nối trước khi tạo lại.

### 7.3. Tạo guest trong virt-manager

Trong giao diện quản lý, tạo máy mới từ nguồn cài đặt cục bộ ISO, chọn Ubuntu phù hợp, cấp RAM/vCPU, tạo đĩa ảo mới và xem bản tổng hợp. Console cho phép tương tác với bộ cài như màn hình của một máy riêng. [Virtual Machine Manager trên Ubuntu](https://ubuntu.com/server/docs/how-to/virtualisation/virtual-machine-manager/).

Dùng các giá trị lab đã chuẩn bị. Với mạng, chọn mạng ảo NAT sẵn có, thường có tên `default` trong cấu hình libvirt thông dụng. Kiểm tra trên host:

```bash
virsh --connect qemu:///system net-list --all
```

Nếu mạng tên `default` đã tồn tại nhưng đang dừng và đúng là mạng lab bạn định dùng, có thể khởi động:

```bash
virsh --connect qemu:///system net-start default
```

Nếu không có mạng đó, không giả định lệnh khởi động sẽ tự tạo cấu hình. Kiểm tra thiết lập mạng ảo trong công cụ quản lý hoặc tài liệu của host. Bài không yêu cầu dựng bridge qua card mạng vật lý của host.

Nếu phần mềm không đọc được ISO, kiểm tra đường dẫn và quyền truy cập của dịch vụ quản lý. Có thể dùng vùng lưu trữ do công cụ quản lý hỗ trợ; không dùng `chmod 777` cho cả thư mục cá nhân để né lỗi quyền.

## 8. Cài Ubuntu Server bên trong guest

Từ đây, thao tác trong **console guest** của nhánh đã chọn. Không chạy lại bộ cài trên ổ của host. Quy trình cài Server gồm lựa chọn ngôn ngữ, bàn phím, mạng, lưu trữ và tài khoản, rồi khởi động lại hệ thống đã cài. [Cài đặt cơ bản Ubuntu Server](https://ubuntu.com/server/docs/tutorial/basic-installation/).

### 8.1. Ngôn ngữ, bàn phím và mạng

Chọn ngôn ngữ và bố trí bàn phím bạn có thể dùng chính xác. Kiểm tra việc nhập mật khẩu theo bố trí đó để tránh nhầm ký tự.

Với một card NAT, có thể giữ cấu hình DHCP cho bài đầu. Nếu bộ cài không nhận địa chỉ, kiểm tra card có bật và được gắn đúng mạng ảo không. Để proxy trống nếu mạng của bạn không yêu cầu proxy. Không tự điền địa chỉ từ một ví dụ không thuộc mạng đang dùng.

Nếu trình cài đặt đề nghị cập nhật chính nó, đọc thông tin trước khi chọn. Ghi nhận lựa chọn để khi so sánh màn hình với người khác bạn biết môi trường cài có thể khác.

### 8.2. Chọn đúng đĩa trước khi xác nhận

Bài lab dùng một đĩa ảo mới, chẳng hạn 40 GiB. Trên màn hình lưu trữ, đối chiếu dung lượng và mô tả đĩa với cấu hình máy ảo. Trong điều kiện đó, có thể dùng lựa chọn chiếm toàn bộ **đĩa ảo của lab** với bố cục được trình cài đặt đề xuất.

Xác nhận ghi thay đổi sẽ phân vùng hoặc định dạng đích đã chọn. Chỉ tiếp tục khi đã nhận diện đúng đĩa ảo mới, không chứa dữ liệu cần giữ. Nếu xuất hiện nhiều đĩa hoặc dung lượng không giống dự kiến, quay lại kiểm tra cấu hình máy ảo.

LVM hoặc mã hóa là những lựa chọn cần hiểu theo mục tiêu học. Nếu bật mã hóa, phải có cách lưu giữ bí mật mở khóa và khả năng thao tác console khi khởi động. Không chọn một cấu hình phức tạp chỉ để giống màn hình minh họa của người khác.

### 8.3. Tài khoản và thành phần bổ sung

Đặt hostname dễ nhận diện, ví dụ `ubuntu-lab-01`, tạo tài khoản học tập và mật khẩu riêng. Không dùng lại mật khẩu của một hệ thống quan trọng chỉ vì đây là lab.

Nếu muốn thực hành SSH ngay sau đó, có thể chọn cài OpenSSH server trong trình cài đặt. Nếu chưa cần, bỏ qua và dùng console. Bài không yêu cầu chọn thêm các ứng dụng máy chủ hoặc snap từ danh sách đề xuất.

Ghi lại tên người dùng và hostname, nhưng không đưa mật khẩu vào báo cáo thực hành. Người dùng đầu tiên cần được kiểm tra khả năng quản trị sau cài bằng thao tác xác nhận phù hợp.

### 8.4. Hoàn tất và tháo ISO

Chờ trình cài đặt hoàn tất, chọn khởi động lại. Khi được yêu cầu gỡ phương tiện cài đặt, tháo ISO khỏi ổ quang ảo bằng giao diện hypervisor rồi tiếp tục.

Nếu máy lại vào bộ cài, dừng ở đó và kiểm tra ISO hoặc thứ tự boot. Không cài lại ngay: có thể hệ điều hành trên đĩa đã cài thành công nhưng máy đang boot từ ISO trước.

## 9. Kiểm tra sau cài trong guest

Đăng nhập bằng tài khoản đã tạo, rồi chạy trong **guest Ubuntu**:

```bash
cat /etc/os-release
uname -r
uname -m
dpkg --print-architecture
free -h
df -h
ip -brief address
ip route
```

Đối chiếu kết quả với mục tiêu:

- Bản phân phối và kiến trúc phải phù hợp ISO đã chọn.
- Bộ nhớ phải hợp lý so với RAM được cấp; một phần được hệ thống sử dụng là bình thường.
- Hệ thống tệp gốc phải có dung lượng khả dụng. Nếu dùng LVM, dung lượng hệ thống tệp không nhất thiết bằng toàn bộ dung lượng đĩa ảo.
- Card mạng phải có địa chỉ phù hợp và có tuyến cần thiết cho truy cập ngoài mạng guest.

Để kiểm tra khả năng cập nhật gói từ guest:

```bash
sudo apt update
```

Đọc kết quả, phân biệt lỗi DNS, không kết nối được kho, lỗi chứng chỉ hoặc vấn đề nguồn gói. Thành công của lệnh này xác nhận việc làm mới chỉ mục trong điều kiện hiện tại, không có nghĩa mọi gói đã được nâng cấp.

Có thể kiểm tra quyền quản trị bằng:

```bash
sudo -v
```

Sau đó dùng cơ chế tắt hoặc khởi động lại bình thường của guest và xác nhận đăng nhập lại được. Một lần khởi động lại thành công từ đĩa là phép kiểm tra thiết thực hơn việc chỉ thấy màn hình hoàn tất của bộ cài.

## 10. Hiểu mạng NAT của hai nhánh

NAT thường giúp guest khởi tạo kết nối ra ngoài thông qua host, phù hợp việc tải gói trong lab. Đường truy cập từ host hoặc máy khác vào guest phụ thuộc cách mạng ảo được tổ chức, không giống nhau trong mọi hypervisor.

| Môi trường mẫu | Điều cần hiểu khi truy cập guest |
|---|---|
| NAT riêng của VirtualBox | Thường cần chuyển tiếp cổng hoặc một mạng khác phù hợp cho kết nối từ host vào dịch vụ guest |
| Mạng NAT libvirt thông dụng | Host thường có đường vào mạng ảo, nhưng máy khác trong LAN không tự có đường tương đương |
| Bridge ra LAN | Guest tham gia mạng ngoài theo cấu hình; cần xem chính sách và điều kiện mạng |

Vì bài chỉ cần guest cập nhật gói, chưa phải đổi sang bridge. Chọn bridge chỉ để “có IP giống host” có thể đưa dịch vụ lab ra một mạng rộng hơn dự kiến.

Nếu đã cài SSH, kiểm tra dịch vụ trong guest trước, sau đó xác định cách mạng của nhánh cung cấp đường truy cập. Không tắt tường lửa toàn hệ thống chỉ vì một kết nối chưa tới được guest.

Console cần được giữ sẵn khi học Netplan. Một cấu hình mạng sai trong guest có thể làm mất SSH trong khi máy vẫn đang chạy; console giúp chỉnh lại đúng lớp thay vì sửa mạng của host.

## 11. Ghi nhận trạng thái nền để tiếp tục học

Trước khi thử những thay đổi lớn, tắt guest đúng cách và lưu lại cấu hình nền của lab. Có thể dùng snapshot hoặc bản sao máy ảo theo khả năng của công cụ, sau khi hiểu định dạng đĩa và những gì được lưu.

Snapshot có thể hỗ trợ quay lại một trạng thái thực hành nhưng không thay thế bản sao lưu độc lập. Nếu host hoặc toàn bộ vùng lưu trữ máy ảo hỏng, các snapshot cùng vùng đó có thể cũng mất. Một snapshot khi hệ thống đang ghi dữ liệu cũng không tự bảo đảm tính nhất quán của mọi ứng dụng.

Mẫu hồ sơ lab:

| Mục | Giá trị cần điền |
|---|---|
| Host: hệ điều hành và kiến trúc | ... |
| Công cụ ảo hóa và phiên bản | ... |
| Guest: Ubuntu, dòng LTS, kiến trúc | ... |
| vCPU / RAM / đĩa | ... |
| Chế độ mạng và tên mạng ảo | ... |
| Tài khoản học tập và hostname | Chỉ tên, không ghi mật khẩu |
| Kết quả apt update | ... |
| Kết quả khởi động lại từ đĩa | ... |
| Đường tiếp cận console | ... |
| Cách phục hồi môi trường lab | ... |

## 12. Khoanh vùng các lỗi thường gặp

| Hiện tượng | Kiểm tra trước | Lớp liên quan |
|---|---|---|
| Không khởi động được máy ảo và có lỗi tăng tốc | Hỗ trợ ảo hóa, firmware, nested virtualization, tương thích công cụ | Host và lớp ảo hóa |
| Hiện “không có phương tiện boot” | ISO có gắn không, đúng kiến trúc không, thứ tự boot ra sao | Cấu hình guest và phương tiện cài |
| Máy cứ quay lại trình cài đặt | ISO chưa tháo hoặc ưu tiên boot | Cấu hình boot |
| Host và guest đều chậm | RAM thật, áp lực CPU, dung lượng và I/O của host | Tài nguyên chia sẻ |
| Guest có IP nhưng không tải được gói | Tuyến, DNS, kết nối kho, thông báo lỗi cụ thể | Mạng guest và đường mạng host |
| KVM không thấy máy đã tạo | URI system/session và kết nối đang chọn | Công cụ quản lý |
| Guest thấy đĩa lớn nhưng phân vùng gốc nhỏ hơn | Bố cục phân vùng, LVM và hệ thống tệp | Lưu trữ guest |

Với mỗi lỗi, ghi thông báo chính xác và thay đổi gần nhất. Một triệu chứng chưa đủ kết luận nguyên nhân; tránh cài lại cả guest trước khi kiểm tra đúng lớp.

## 13. Tiêu chí hoàn thành bài thực hành

Bài đạt mục tiêu khi bạn có thể đăng nhập Ubuntu đã cài, xác nhận phiên bản và kiến trúc, quan sát tài nguyên phù hợp, giải thích chế độ mạng, dùng quyền quản trị theo tài khoản học tập và khởi động lại được từ đĩa không phụ thuộc ISO.

Bạn cũng cần chỉ rõ mình chọn VirtualBox hay KVM vì điều kiện nào của host, cùng đường mở console khi mạng guest không dùng được. Một môi trường như vậy đủ cơ sở để tiếp tục các bài APT, Snap, kernel và Netplan mà vẫn biết mỗi thao tác đang tác động lên hệ thống nào.