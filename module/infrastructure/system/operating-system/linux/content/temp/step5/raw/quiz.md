Câu 1: Điểm nào mô tả đúng Ubuntu LTS so với bản phát hành ngắn hạn?
A. Thời gian giữa hai bản phát hành ngắn hơn
B. Thời gian cập nhật bảo mật ngắn hơn
C. Thời gian khởi động hệ thống ngắn hơn
D. Thời gian hỗ trợ tiêu chuẩn dài hơn
Đáp án đúng: D

Câu 2: Ubuntu có quan hệ nguồn gốc trực tiếp với hệ sinh thái gói nào?
A. Dòng Debian với gói .deb
B. Dòng Fedora với gói .rpm
C. Dòng Arch với gói .pkg.tar.zst
D. Dòng openSUSE với gói .rpm
Đáp án đúng: A

Câu 3: Phát biểu nào đúng về Arch Linux so với Ubuntu LTS?
A. Arch dùng APT làm công cụ quản lý gói
B. Arch phát hành bản LTS theo chu kỳ đúng hai năm
C. Arch sử dụng gói .deb làm định dạng chính
D. Arch cập nhật theo mô hình rolling release
Đáp án đúng: D

Câu 4: Trên Fedora hiện đại, trình quản lý gói hệ thống thường dùng là gì?
A. APT quản lý các gói .deb
B. DNF quản lý các gói .rpm
C. Pacman quản lý các gói .deb
D. Zypper quản lý các gói .deb
Đáp án đúng: B

Câu 5: Khác biệt phổ biến của cài đặt Ubuntu Server mặc định so với Desktop là gì?
A. Server không hỗ trợ đăng nhập từ xa qua SSH
B. Server không cài sẵn giao diện đồ họa
C. Server không thể chạy ứng dụng Snap
D. Server không hỗ trợ phân vùng ext4
Đáp án đúng: B

Câu 6: Khi khởi động theo chuẩn UEFI, phân vùng nào chứa tệp bộ nạp khởi động?
A. Phân vùng swap được định dạng kiểu linux-swap
B. Phân vùng root được định dạng ext4
C. Phân vùng /home được định dạng ext4
D. Phân vùng EFI System được định dạng FAT32
Đáp án đúng: D

Câu 7: Trong sơ đồ phân vùng Linux, điểm gắn `/` đại diện cho điều gì?
A. Gốc cây thư mục của toàn hệ thống
B. Nơi lưu riêng dữ liệu tài khoản người dùng
C. Nơi dành riêng cho bộ nhớ hoán đổi
D. Nơi lưu riêng nhật ký của hệ thống
Đáp án đúng: A

Câu 8: Khi cài lại Ubuntu, tách `/home` thành phân vùng riêng chủ yếu giúp gì?
A. Tự động tăng dung lượng phân vùng gốc
B. Thay thế hoàn toàn việc sao lưu dữ liệu
C. Thuận tiện giữ dữ liệu người dùng
D. Bỏ qua bước tạo tài khoản đăng nhập
Đáp án đúng: C

Câu 9: Muốn kiểm tra ID và phiên bản bản phân phối từ tệp chuẩn, nên đọc tệp nào?
A. /etc/hostname
B. /etc/issue.net
C. /etc/default/grub
D. /etc/os-release
Đáp án đúng: D

Câu 10: Để xem phiên bản nhân Linux đang chạy, tùy chọn nào của `uname` phù hợp?
A. uname -m
B. uname -n
C. uname -r
D. uname -s
Đáp án đúng: C

Câu 11: Lệnh nào liệt kê các module nhân Linux đang được nạp?
A. modinfo
B. depmod
C. lsmod
D. rmmod
Đáp án đúng: C

Câu 12: Cần nạp module nhân và xử lý phụ thuộc tự động, nên dùng lệnh nào?
A. modprobe
B. insmod -f
C. modinfo
D. depmod
Đáp án đúng: A

Câu 13: Tác vụ nào được thực hiện bởi `sudo apt update`?
A. Nâng cấp các gói đang được cài đặt trên máy
B. Cài thêm gói từ kho đã cấu hình
C. Làm mới chỉ mục gói từ kho đã cấu hình
D. Xóa các gói không còn cần thiết
Đáp án đúng: C

Câu 14: Để cập nhật các gói đã cài theo danh sách gói mới, lệnh nào phù hợp?
A. sudo apt update
B. sudo apt autoremove
C. sudo apt upgrade
D. sudo apt search
Đáp án đúng: C

Câu 15: Muốn cài gói `htop` từ kho APT, câu lệnh nào đúng?
A. sudo apt install htop
B. sudo apt upgrade htop
C. sudo apt update htop
D. sudo apt autoremove htop
Đáp án đúng: A

Câu 16: Lệnh nào hiển thị phiên bản đang cài, ứng viên và nguồn gói `nginx`?
A. apt-cache show nginx
B. apt-cache search nginx
C. apt-cache depends nginx
D. apt-cache policy nginx
Đáp án đúng: D

Câu 17: Muốn tạm giữ phiên bản của gói `linux-image-generic` khi nâng cấp APT, dùng gì?
A. sudo apt-mark auto linux-image-generic
B. sudo apt-mark hold linux-image-generic
C. sudo apt-mark manual linux-image-generic
D. sudo apt-mark unhold linux-image-generic
Đáp án đúng: B

Câu 18: Lệnh nào yêu cầu kiểm tra và cập nhật các Snap đã cài?
A. sudo snap refresh
B. sudo snap install htop
C. sudo snap remove
D. sudo snap revert
Đáp án đúng: A

Câu 19: Trong Snap, chế độ `strict` chủ yếu quy định điều gì?
A. Cho phép ứng dụng truy cập toàn bộ tài nguyên hệ thống
B. Chỉ cho phép cài gói từ ổ đĩa cục bộ
C. Tự động tắt cập nhật ứng dụng đã cài
D. Giới hạn quyền ứng dụng qua giao diện đã cấp
Đáp án đúng: D

Câu 20: Điểm khác nhau điển hình giữa Snap và gói APT là gì?
A. Snap luôn sử dụng trực tiếp kho gói của APT
B. Snap thường có cơ chế tự cập nhật riêng
C. Snap chỉ chạy trên bản Ubuntu Server
D. Snap yêu cầu biên dịch trước khi cài
Đáp án đúng: B

Câu 21: Ubuntu lưu các tệp YAML cấu hình Netplan trong thư mục nào?
A. /etc/netplan/
B. /etc/network/
C. /etc/sysconfig/
D. /etc/resolvconf/
Đáp án đúng: A

Câu 22: Trên máy chủ truy cập từ xa, lệnh Netplan nào có thể hoàn tác nếu không xác nhận cấu hình?
A. sudo netplan apply
B. sudo netplan get
C. sudo netplan generate
D. sudo netplan try
Đáp án đúng: D

Câu 23: Sau khi chỉnh tệp YAML Netplan hợp lệ, lệnh nào áp dụng cấu hình?
A. sudo netplan get
B. sudo netplan apply
C. sudo netplan generate
D. sudo netplan status
Đáp án đúng: B

Câu 24: Trong Netplan, `renderer: networkd` giao việc cấu hình mạng cho thành phần nào?
A. NetworkManager
B. systemd-resolved
C. systemd-networkd
D. systemd-udevd
Đáp án đúng: C

Câu 25: Trong cấu hình Netplan cho `ethernets`, khóa `addresses` dùng để thiết lập gì?
A. Các địa chỉ máy chủ DNS phục vụ phân giải tên
B. Các địa chỉ gateway cho tuyến mặc định
C. Các địa chỉ MAC được hệ thống tạo mới
D. Các địa chỉ IP gắn trực tiếp lên giao diện
Đáp án đúng: D

Câu 26: Để khai báo DNS cho một interface bằng Netplan, cặp khóa nào phù hợp?
A. nameservers rồi đến addresses
B. routes rồi đến addresses
C. ethernets rồi đến gateway4
D. dhcp4-overrides rồi đến routes
Đáp án đúng: A

Câu 27: Khi máy có IP nhưng không ra mạng khác subnet, nên kiểm tra bảng định tuyến bằng lệnh nào?
A. ip address show
B. ip route show
C. ip link show
D. ip rule show
Đáp án đúng: B

Câu 28: Muốn xem máy chủ DNS đang được systemd-resolved sử dụng, lệnh nào phù hợp?
A. timedatectl status
B. resolvectl status
C. hostnamectl status
D. loginctl status
Đáp án đúng: B

Câu 29: Để liệt kê socket TCP ở trạng thái lắng nghe với cổng số, lệnh nào đúng?
A. ss -tnp
B. ss -lnu
C. ss -lnt
D. ss -ant
Đáp án đúng: C

Câu 30: Muốn biết dịch vụ `ssh` đang chạy hay lỗi, lệnh nào cho biết trạng thái chi tiết?
A. systemctl status ssh
B. systemctl start ssh
C. systemctl enable ssh
D. systemctl reload ssh
Đáp án đúng: A

Câu 31: Khi chạy `journalctl -u ssh`, tập bản ghi nào được lọc?
A. Nhật ký gắn với nhân Linux
B. Nhật ký gắn với unit ssh
C. Nhật ký gắn với phiên đăng nhập
D. Nhật ký gắn với thiết bị khối
Đáp án đúng: B

Câu 32: Muốn nâng Ubuntu LTS sang bản LTS tiếp theo qua công cụ chính thức, dùng gì?
A. sudo apt full-upgrade
B. sudo apt autoremove
C. sudo do-release-upgrade
D. sudo dpkg --configure -a
Đáp án đúng: C
