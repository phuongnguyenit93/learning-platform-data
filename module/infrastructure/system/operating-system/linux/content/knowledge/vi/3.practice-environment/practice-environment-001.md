# Lập phòng lab Linux an toàn bằng máy ảo và snapshot

Một phòng lab tốt cho phép người học sửa cấu hình, quan sát lỗi và quay lại trạng thái đã biết mà vẫn giữ được công việc trên máy cá nhân. Máy ảo cung cấp môi trường Ubuntu riêng; snapshot tạo điểm quay lại nhanh trước một bài thực hành. Hai công cụ này chỉ hiệu quả khi phạm vi lưu trữ, mạng và dữ liệu chia sẻ đã được xác định rõ.

Bài học thuộc chương Môi trường thực hành của module OPERATING_SYSTEM_LINUX. Phòng lab sẽ phục vụ các bài quản lý gói APT và Snap, quan sát nhân Linux, cấu hình Netplan và chuẩn bị nâng cấp LTS. Ví dụ thao tác quản lý dùng VirtualBox; nguyên tắc cũng áp dụng cho hypervisor khác có khả năng tương ứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt host, guest, đĩa ảo, snapshot và bản sao lưu.
- Tạo một máy Ubuntu lab với tài nguyên phù hợp và mạng có phạm vi rõ ràng.
- Đặt một mốc nền đã kiểm chứng trước khi thử thay đổi.
- Tạo, khôi phục và xác minh snapshot bằng dữ liệu thử không quan trọng.
- Ghi hồ sơ đủ để tái lập môi trường và tránh thao tác nhầm máy.

## 1. Các thành phần của phòng lab

| Thành phần | Vai trò |
| --- | --- |
| Host — máy chủ vật lý của VM | Máy đang chạy Windows, Linux hoặc hệ điều hành khác và chứa công việc của bạn |
| Hypervisor | Phần mềm quản lý phần cứng ảo và thực thi máy ảo |
| Guest — hệ điều hành khách | Ubuntu được cài bên trong máy ảo |
| Đĩa ảo | Thiết bị lưu trữ mà guest nhìn thấy, thường được host lưu dưới dạng tệp |
| Console của VM | Màn hình và bàn phím ảo để thao tác với guest, kể cả khi mạng guest bị lỗi |
| Snapshot/checkpoint | Mốc lưu trạng thái theo khả năng của nền tảng ảo hóa |
| Bản sao lưu độc lập | Bản phục hồi được lưu và quản lý ngoài quan hệ phụ thuộc của snapshot hiện tại |

Mô hình đề xuất cho một máy lab:

```text
Host: dữ liệu làm việc thật và phần mềm ảo hóa
└── VM ubuntu-lab01
    ├── đĩa ảo riêng
    ├── Ubuntu và tài khoản thực hành
    ├── console luôn truy cập được
    └── card mạng với chế độ đã chọn

Bản sao lưu bài ghi chép: lưu độc lập bên ngoài snapshot cần khôi phục
```

VM giúp tách hệ điều hành thử nghiệm khỏi hệ điều hành host. Tuy nhiên, thư mục chia sẻ, thiết bị gắn trực tiếp và kết nối mạng vẫn là các đường trao đổi với bên ngoài. Không coi máy ảo là một nơi mà mọi thao tác đều không có tác động ra ngoài.

## 2. Xác định phạm vi trước khi tạo máy

### Chọn hypervisor phù hợp với host

Có thể dùng VirtualBox, Hyper-V hoặc một nền tảng khác đã được môi trường cho phép. Kiểm tra hỗ trợ hệ điều hành host, kiến trúc CPU và khả năng chạy Ubuntu của phiên bản đang cài.

Nếu máy không khởi chạy được VM, kiểm tra cấu hình ảo hóa phần cứng và khả năng tương thích theo tài liệu của hypervisor. Không tự tắt cơ chế bảo mật hoặc gỡ các thành phần của host chỉ để thử cho đến khi hiểu nguyên nhân. Tài liệu [Ubuntu chạy trong VirtualBox](https://ubuntu.com/tutorials/how-to-run-ubuntu-desktop-on-a-virtual-machine-using-virtualbox) minh họa luồng tạo VM; ảnh chụp và phiên bản Ubuntu trong một hướng dẫn cũ không thay cho việc kiểm tra bản còn được hỗ trợ hiện tại.

### Chọn hệ điều hành và kiến trúc

Chọn một Ubuntu LTS còn được hỗ trợ và phù hợp bài học. Ubuntu Server thuận tiện cho thực hành dòng lệnh và dịch vụ; Ubuntu Desktop phù hợp nếu cần cả giao diện đồ họa. Không nhất thiết tạo cả hai ngay từ đầu.

Kiến trúc ISO phải khớp khả năng của nền tảng ảo hóa. Ví dụ, không suy rằng ISO amd64 sẽ được tăng tốc ảo hóa trực tiếp như guest cùng kiến trúc trên mọi host ARM.

Tải ảnh cài từ nguồn chính thức và kiểm tra theo [hướng dẫn xác minh bản tải Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu). So khớp SHA-256 giúp kiểm tra tính toàn vẹn; xác minh chữ ký của dữ liệu checksum với khóa đúng giúp xác thực nguồn của checksum. Một hash được sao chép từ trang bất kỳ không tự giải quyết vấn đề tin cậy nguồn tải.

### Dành tài nguyên cho cả host và guest

Cấu hình dưới đây là điểm bắt đầu minh họa cho **một VM Ubuntu Server dùng lệnh và dịch vụ nhỏ**, không phải yêu cầu tối thiểu chính thức:

| Tài nguyên | Giá trị minh họa |
| --- | --- |
| CPU ảo | 2 vCPU |
| RAM | 4 GiB |
| Dung lượng đĩa ảo | 30 GiB |
| Mạng ban đầu | 1 card NAT, chưa mở port forwarding |

Tăng tài nguyên nếu dùng Desktop hoặc tác vụ nặng; đối chiếu yêu cầu của đúng bản cài tại [tài liệu yêu cầu Ubuntu Server](https://ubuntu.com/server/docs/reference/installation/system-requirements/). Giữ đủ RAM, CPU và dung lượng host cho công việc đang chạy, ISO, đĩa VM, snapshot và bản sao lưu.

Đĩa cấp phát động chỉ giúp tệp đĩa tăng dần theo dữ liệu ghi; giới hạn dung lượng ảo không phải toàn bộ mức tiêu thụ tối đa của thư mục VM. Snapshot và các tệp khác có thể làm tổng dung lượng host tăng thêm. Theo dõi dung lượng thật trên host trong suốt bài học.

## 3. Chọn mạng theo đúng mục đích

Tên chế độ có thể khác giữa hypervisor. Bảng sau dùng thuật ngữ VirtualBox:

| Chế độ | Phạm vi thông thường | Phù hợp khi |
| --- | --- | --- |
| NAT | Guest có thể tạo kết nối ra ngoài qua host; truy cập từ ngoài vào guest cần cấu hình phù hợp | Tải gói và cập nhật trong lab cơ bản |
| Host-only | Guest và host, cùng các VM trên mạng đó, có thể giao tiếp; không tự tạo kết nối ra mạng ngoài | Muốn host truy cập dịch vụ lab qua mạng riêng |
| Internal Network | Các VM được gắn cùng mạng nội bộ có thể giao tiếp; host không tự trở thành thành viên | Bài nhiều máy cần tách khỏi host và LAN |
| Bridged | Guest tham gia mạng vật lý qua kết nối bridge | Chỉ dùng khi bài học cần và mạng đó cho phép |
| Ngắt card/cáp ảo | Không có đường mạng qua card đã ngắt | Bài không cần mạng và muốn loại kết nối đó |

Tham khảo phạm vi chi tiết trong [tài liệu mạng VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html).

### NAT thuận tiện nhưng không đồng nghĩa cô lập hoàn toàn

NAT có thể cho phép guest truy cập Internet, mạng nội bộ mà host đi tới được và một số dịch vụ host tùy nền tảng. Vì vậy, nó không phải lựa chọn cho yêu cầu “không được gửi lưu lượng ra ngoài”.

Với bài cơ bản, dùng một card NAT và chưa cấu hình port forwarding. Khi cần bài nhiều máy tách biệt, chuyển sang mạng nội bộ phù hợp; khi muốn không có mạng, ngắt card. Kiểm tra toàn bộ card của VM: một card internal không giúp cô lập nếu card NAT thứ hai vẫn đang hoạt động.

Khi thêm nhiều card, định tuyến và DNS có thể phức tạp hơn. Bắt đầu với một card giúp bài Netplan sau này dễ giải thích. Luôn giữ console để xử lý khi sửa mạng làm mất SSH.

### Thu hẹp kết nối chia sẻ theo nhu cầu

Tắt shared clipboard, kéo thả, thư mục chia sẻ và USB passthrough khi chưa có nhu cầu. Nếu phải dùng thư mục chia sẻ, chỉ chia sẻ một thư mục trao đổi riêng với quyền phù hợp, thay vì toàn bộ dữ liệu làm việc của host. [Hướng dẫn bảo mật VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/Security.html).

Một tệp được guest sửa trong thư mục chia sẻ là dữ liệu ở bên ngoài đĩa guest thông thường. Khôi phục snapshot guest không tự hoàn tác thay đổi đó.

## 4. Tạo và cài một VM Ubuntu lab

Các tên màn hình có thể thay đổi theo phiên bản VirtualBox. Thực hiện theo thứ tự chức năng:

1. Tạo VM mới tên `ubuntu-lab01`; đặt vị trí lưu VM ở nơi có đủ dung lượng và dễ nhận diện.
2. Chọn ảnh ISO đã xác minh, đúng kiến trúc. Nếu muốn tự đi qua trình cài đặt, chọn bỏ qua unattended installation khi phiên bản hypervisor cung cấp lựa chọn đó.
3. Đặt RAM, vCPU và tạo **một đĩa ảo mới dành riêng cho lab**.
4. Kiểm tra danh sách thiết bị lưu trữ: chỉ đĩa ảo của VM và ảnh ISO cần thiết; không gắn raw disk hoặc thiết bị lưu trữ thật của host.
5. Đặt một card NAT, chưa mở chuyển tiếp cổng, chưa bật thư mục chia sẻ.
6. Khởi động VM và cài Ubuntu vào đúng đĩa ảo vừa tạo.
7. Tạo tài khoản thực hành và hostname rõ ràng; dùng mật khẩu riêng cho lab.
8. Hoàn tất, khởi động lại từ đĩa ảo và tháo ISO cài đặt nếu nó vẫn được gắn khiến máy vào lại trình cài.

Trong màn hình phân vùng của trình cài đặt, xác nhận thiết bị guest nhìn thấy đúng với dung lượng đĩa ảo đã tạo. Lựa chọn sử dụng toàn bộ đĩa chỉ phù hợp ở đây khi đích đã được xác minh là đĩa ảo riêng, không phải một đĩa host được gắn trực tiếp. [Tài liệu cài Ubuntu Server](https://ubuntu.com/server/docs/tutorial/basic-installation/).

## 5. Xác minh máy trước khi đặt mốc nền

Mở console Ubuntu và chạy:

```bash
hostname
cat /etc/os-release
uname -r
id
lsblk -o NAME,SIZE,TYPE,MOUNTPOINTS
ip -brief address
ip route
```

Ghi lại:

- Tên VM trong hypervisor và hostname trong Ubuntu.
- Bản Ubuntu, kiến trúc đã chọn và nhân đang chạy.
- Tài khoản thực hành; thiết bị đĩa và điểm gắn kết.
- Tên giao diện mạng thực tế, địa chỉ và default route nếu có.

Không giả định giao diện luôn có tên `eth0` hoặc đĩa luôn là `/dev/sda`. Dữ liệu này sẽ được dùng để tránh nhập cấu hình dành cho một thiết bị không tồn tại.

Kiểm tra máy khởi động lại bình thường và tài khoản đăng nhập được. Hoàn thành cập nhật nền theo hướng dẫn quản lý gói của môi trường và xử lý yêu cầu khởi động lại nếu có, trước khi tuyên bố đây là trạng thái sạch. Một snapshot chỉ lưu lại trạng thái lúc chụp; nó không tự kiểm tra trạng thái đó có tốt hay không.

## 6. Hiểu đúng snapshot trước khi dùng

### Snapshot lưu gì?

Snapshot có thể lưu cấu hình VM, trạng thái đĩa nằm trong phạm vi snapshot và đôi khi cả RAM/trạng thái thực thi. Khả năng chính xác tùy hypervisor, loại đĩa và loại snapshot.

Để bài lab dễ hiểu, dùng **snapshot khi guest đã tắt sạch**. Cách này tránh đưa việc phục hồi RAM và kết nối đang mở vào bài đầu tiên. Không chọn Save State rồi coi đó là tắt hệ điều hành.

Trong VirtualBox, cơ chế snapshot thường tạo các ảnh đĩa chênh lệch liên kết với ảnh trước. Vì vậy, nhiều snapshot liên tiếp có thể tạo chuỗi phụ thuộc; không di chuyển hoặc xóa riêng các tệp đĩa trong thư mục snapshot bằng trình quản lý tệp. [Tài liệu lưu trữ VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/storage.html).

Với Hyper-V, checkpoint chuẩn và production checkpoint khác nhau về cách ghi trạng thái bộ nhớ và nhất quán dữ liệu. Không coi mọi checkpoint là một bản sao đầy đủ độc lập. [Tài liệu checkpoint Hyper-V](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/checkpoints).

### Restore không phải Delete

| Hành động | Ý nghĩa thực tế cần xác nhận |
| --- | --- |
| Take Snapshot/Create Checkpoint | Tạo một mốc mới |
| Restore/Apply/Revert | Đưa trạng thái nằm trong phạm vi mốc trở lại thời điểm đó |
| Delete Snapshot/Checkpoint | Loại mốc theo cơ chế quản lý của hypervisor, có thể cần hợp nhất dữ liệu |

Khôi phục mốc có thể bỏ các thay đổi hiện tại kể từ mốc đó. Xóa mốc không phải thao tác “quay lại mốc”. Trước khi bấm, đọc đúng hành động và đúng VM trong cửa sổ xác nhận. [Thao tác snapshot trong VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/working-with-vms.html).

### Những gì snapshot không tự hoàn tác

- Tệp đã ghi vào shared folder của host hoặc dịch vụ lưu trữ bên ngoài.
- Thư đã gửi, yêu cầu API đã thực hiện hoặc dữ liệu đã ghi lên máy khác.
- Thay đổi trên đĩa bị loại khỏi phạm vi snapshot theo cấu hình.
- Hỏng hóc hoặc mất toàn bộ ổ đĩa host chứa cả VM lẫn các snapshot.

Do đó, dùng dữ liệu giả trong lab và giữ bài ghi chép cần bảo toàn ở nơi độc lập. Trước bài nâng cấp hoặc thay đổi lớn, cần phương án sao lưu/phục hồi phù hợp ngoài snapshot.

## 7. Bài thực hành kiểm chứng snapshot

Bài thử dùng một tệp nhỏ, do chính bạn tạo trong guest, để chứng minh thao tác phục hồi hoạt động. Không cần làm hỏng cấu hình hoặc xóa dữ liệu hệ thống.

### Bước 1: tạo trạng thái trước thay đổi

**Chỉ chạy trong terminal của guest Ubuntu `ubuntu-lab01`**:

```bash
hostname
mkdir -p -- "$HOME/linux-lab"
printf 'before-snapshot\n' > "$HOME/linux-lab/snapshot-marker.txt"
cat -- "$HOME/linux-lab/snapshot-marker.txt"
```

Kết quả phải là:

```text
before-snapshot
```

Nếu thư mục hoặc tệp này đã có dữ liệu quan trọng từ lần thực hành trước, chọn tên mới trước khi ghi. Bài này giả định đây là dữ liệu thử riêng và có thể hoàn tác.

### Bước 2: tắt guest sạch và tạo snapshot

Dùng chức năng Shutdown của Ubuntu, hoặc trong terminal guest:

```bash
sudo systemctl poweroff
```

Chờ hypervisor báo VM đã tắt. Không nhầm cửa sổ đang hiển thị với VM đã hoàn thành tắt máy.

Trong VirtualBox Manager:

1. Chọn đúng `ubuntu-lab01` và mở phần Snapshots.
2. Tạo snapshot khi VM đã tắt.
3. Đặt tên `baseline-01` và mô tả gồm bản Ubuntu, ngày tạo, trạng thái cập nhật, cấu hình mạng và marker `before-snapshot`.
4. Kiểm tra mốc đã xuất hiện và thao tác chụp kết thúc thành công.

Với nền tảng khác, dùng chức năng checkpoint/snapshot tương ứng và xác nhận đĩa guest nằm trong phạm vi được lưu.

### Bước 3: thay đổi một dữ liệu thử

Khởi động cùng VM, đăng nhập lại và chạy:

```bash
printf 'after-snapshot\n' > "$HOME/linux-lab/snapshot-marker.txt"
cat -- "$HOME/linux-lab/snapshot-marker.txt"
```

Kết quả phải là `after-snapshot`. Ghi kết quả quan sát ra bài ghi chép bên ngoài guest nếu muốn giữ chứng cứ sau phục hồi.

Tắt Ubuntu sạch lần nữa. Ở thời điểm này, việc khôi phục baseline sẽ bỏ phiên bản marker `after-snapshot` và các thay đổi khác nằm trong phạm vi snapshot từ lúc chụp.

### Bước 4: khôi phục đúng mốc

Trong hypervisor, chọn `baseline-01` và dùng Restore/Apply tương ứng. Kiểm tra lại tên VM và mốc trước khi chấp nhận. Nếu muốn giữ một trạng thái hiện tại có giá trị, lưu nó theo cơ chế phù hợp trước khi phục hồi; trong bài thử này, thay đổi marker là dữ liệu được chủ động cho phép bỏ.

Chờ thao tác hoàn tất rồi khởi động VM. Không chỉ nhìn tên snapshot để kết luận phục hồi thành công.

### Bước 5: xác minh sau phục hồi

Trong guest:

```bash
hostname
cat -- "$HOME/linux-lab/snapshot-marker.txt"
cat /etc/os-release
ip -brief address
```

Đối chiếu:

| Điều kiện | Kết quả mong đợi |
| --- | --- |
| Đúng máy | Hostname là máy lab đã ghi nhận |
| Marker phục hồi | Nội dung quay lại `before-snapshot` |
| Hệ điều hành | Khởi động và đăng nhập được |
| Mạng | Phù hợp chế độ đã ghi trong mốc; địa chỉ DHCP có thể được cấp lại |
| Host | Tệp làm việc của host không bị thao tác bởi bài thử |

Nếu marker vẫn là `after-snapshot`, kiểm tra có phục hồi nhầm mốc, nhầm VM, thao tác chưa hoàn thành hoặc tệp nằm ngoài đĩa được snapshot không. Giải thích nguyên nhân trước khi dùng mốc đó cho các bài tiếp theo.

## 8. Quản lý các mốc và dung lượng

Một sơ đồ mốc đơn giản thường đủ cho học tập:

```text
baseline-01: Ubuntu khởi động được, marker đã xác minh
    └── before-netplan: trước bài đổi cấu hình mạng
            └── trạng thái hiện tại sau bài thử
```

Không tạo snapshot sau mọi lệnh nếu không có mục đích rõ. Với mỗi mốc, ghi “trước thay đổi gì” và “đã kiểm tra gì”. Những tên như `test1`, `new2`, `final-final` không giúp chọn đúng điểm phục hồi.

Dọn mốc bằng chức năng quản lý của hypervisor sau khi đã xác định không cần giữ. Việc hợp nhất có thể cần thời gian và dung lượng tạm; để quá trình hoàn tất. Không xóa tệp `.vdi`, `.vmdk`, `.avhdx` hoặc các tệp snapshot riêng lẻ để giải phóng dung lượng bằng tay.

Khi cần một bản sao độc lập, dùng chức năng full clone/export hoặc cơ chế backup được nền tảng hỗ trợ, hiểu rõ những thành phần được bao gồm. Linked clone vẫn phụ thuộc vào dữ liệu gốc và không tương đương bản sao độc lập. Kiểm thử bản phục hồi là bước xác nhận cần thiết.

## 9. Một số lỗi phòng lab thường gặp

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| VM rất chậm và host cũng chậm | Tổng RAM/vCPU đã cấp, tác vụ host, dung lượng và I/O đĩa; không tăng vCPU vô hạn |
| Khởi động lại quay vào trình cài Ubuntu | ISO còn gắn và thứ tự khởi động; xác nhận Ubuntu đã cài lên đĩa ảo |
| Mất SSH sau đổi Netplan | Dùng console guest; kiểm tra giao diện và route; khôi phục mốc nếu cần |
| Tưởng máy đã tắt nhưng trạng thái là Saved | Đó là trạng thái lưu thực thi, không phải guest đã shutdown sạch |
| Host gần hết dung lượng dù guest còn trống | Kiểm tra tệp đĩa ảo, snapshot và dung lượng host; hai góc nhìn không giống nhau |
| Restore không lấy lại tệp trong shared folder | Tệp đó thuộc host hoặc nơi bên ngoài phạm vi snapshot |
| Clone xuất hiện trùng hostname hoặc xung đột mạng | Kiểm tra danh tính guest, MAC/IP và cấu hình dịch vụ trước khi chạy nhiều máy cùng lúc |

Không dùng một ảnh lab vừa khôi phục để kết nối tùy tiện vào môi trường thật. Trạng thái cũ có thể mang khóa, thông tin đăng ký hoặc nhận dạng giống máy khác. Với bài cơ bản, giữ máy trong đúng mạng lab và dùng dữ liệu giả.

## 10. Tự luyện và tự đối chiếu

### Đề bài

Một người học có snapshot `before-network`. Sau mốc đó, họ sửa một tệp trong đĩa guest và một tệp ở thư mục host được chia sẻ. Họ đồng thời mở card NAT thứ hai để tải gói. Sau khi phục hồi mốc, tệp host vẫn giữ thay đổi; họ cho rằng snapshot hỏng.

Hãy giải thích:

1. Vì sao tệp host không trở lại trạng thái cũ?
2. Có thể kết luận VM luôn cô lập chỉ vì card thứ nhất dùng Internal Network không?
3. Cần kiểm tra gì sau phục hồi trước khi tiếp tục bài Netplan?
4. Nếu ổ đĩa host chứa cả VM và snapshot hỏng, snapshot có giải quyết được không?

### Gợi ý tự đối chiếu

1. Shared folder là đường truy cập dữ liệu bên ngoài đĩa guest thông thường. Snapshot guest không tự hoàn tác tệp ở đó.
2. Không. Phải xem toàn bộ card và đường định tuyến; NAT thứ hai có thể tạo kết nối ra ngoài.
3. Kiểm tra đúng VM/mốc, trạng thái card mạng, địa chỉ, route, khả năng dùng console và một dữ kiện đã biết như marker. Không suy cấu hình mạng chỉ từ tên snapshot.
4. Không. Cần bản sao lưu độc lập được giữ ở nơi phù hợp và đã thử phục hồi.

Phòng lab đạt yêu cầu khi máy Ubuntu khởi động được, vị trí đĩa và mạng đã rõ, console truy cập được, và bài marker chứng minh một lần phục hồi thành công. Từ nền đó, mỗi bài thực hành có thể bắt đầu bằng một mốc rõ ràng, dữ liệu thử phù hợp và một tiêu chí kiểm tra sau thay đổi.