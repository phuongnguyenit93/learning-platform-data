# Quản lý NetworkManager, Wi-Fi và kết nối VPN qua giao diện

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Phân biệt thiết bị mạng, hồ sơ kết nối và kết nối đang hoạt động.
- Kết nối Wi-Fi, xem thông số IP, điều khiển tự kết nối và quên mạng.
- Thêm, bật, kiểm tra và ngắt VPN bằng giao diện Ubuntu.
- Khoanh vùng lỗi theo từng lớp thay vì đổi ngẫu nhiên mật khẩu, DNS hoặc tuyến mạng.

Môi trường minh họa là **Ubuntu Desktop 24.04 LTS với GNOME**. Bản Ubuntu, ngôn ngữ và plugin VPN khác nhau có thể làm vị trí hoặc tên nút thay đổi. Các nhãn tiếng Anh bên dưới giúp đối chiếu khi giao diện được dịch. Đây là bài quản trị máy trạm, không phải hướng dẫn đổi trình quản lý mạng trên Ubuntu Server.

> Thực hành tại máy có bàn phím và màn hình trực tiếp. Đổi Wi-Fi, IP hoặc VPN có thể làm rớt cuộc gọi, tải xuống và phiên điều khiển từ xa. Không tắt mạng để thử nghiệm trên đường kết nối duy nhất của một máy chủ đang vận hành.

## 1. Hiểu đúng vai trò của NetworkManager

**NetworkManager** là dịch vụ quản lý kết nối mạng. GNOME Settings là giao diện điều khiển dịch vụ này, không phải một trình quản lý mạng độc lập. Dịch vụ có thể quản lý Ethernet, Wi-Fi và các loại kết nối được hỗ trợ. Xem [mô tả chính thức của NetworkManager](https://networkmanager.dev/docs/api/latest/NetworkManager.html).

Ba khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa | Cách nhận biết |
|---|---|---|
| Thiết bị mạng | Phần cứng hoặc giao diện mạng mà hệ thống nhận diện | Bộ điều hợp Wi-Fi của laptop |
| Hồ sơ kết nối | Bộ thiết lập được lưu để dùng lại | Tên mạng, cách xác thực, IP và DNS |
| Kết nối hoạt động | Một hồ sơ đang được áp dụng | Wi-Fi hiển thị đã kết nối |

Một hồ sơ vẫn có thể tồn tại khi đang ngắt mạng. Tắt Wi-Fi không đồng nghĩa xóa hồ sơ; ngắt VPN cũng không xóa cấu hình VPN.

Trên Ubuntu Desktop có tích hợp NetworkManager–Netplan, cấu hình tạo qua giao diện có thể được lưu thông qua Netplan. Canonical ghi nhận tích hợp này từ Ubuntu 23.10, trong khi cách dùng Settings vẫn được giữ. Vì vậy, không kết luận hồ sơ bị mất chỉ vì không thấy tệp ở vị trí từng dùng trên bản cũ. Trong bài này, dùng giao diện làm nơi chỉnh sửa, không đồng thời sửa YAML. Xem [hướng dẫn NetworkManager–Netplan của Canonical](https://ubuntu.com/tutorials/access-desktop-networkmanager-settings-through-netplan).

## 2. Bản đồ giao diện cần nhớ

Mở menu hệ thống ở góc trên bên phải để bật hoặc tắt kết nối nhanh. Mở **Settings** để xem và sửa chi tiết.

| Nơi mở | Công việc chính |
|---|---|
| Settings → Wi-Fi | Bật Wi-Fi, chọn mạng, mở hồ sơ mạng không dây |
| Nút bánh răng cạnh tên mạng | Xem Details, Security, IPv4, IPv6 tùy hồ sơ |
| Settings → Network | Quản lý kết nối có dây và mục VPN |
| Dấu + ở mục VPN | Tạo hoặc nhập hồ sơ VPN |
| Công tắc cạnh tên VPN | Kết nối hoặc ngắt VPN đã lưu |

Các đường vào Wi-Fi và màn hình thông tin được minh họa trong [tài liệu Ubuntu Desktop của Canonical](https://ubuntu.com/tutorials/access-desktop-networkmanager-settings-through-netplan); thao tác thêm VPN được mô tả trong [GNOME Help](https://help.gnome.org/gnome-help/net-vpn-connect.html).

Khi Settings yêu cầu xác thực quản trị, hãy kiểm tra đúng thay đổi đang thực hiện. Tài khoản trên máy có thể bị giới hạn quyền sửa hồ sơ dùng chung. Không sửa quyền tệp hệ thống chỉ để bỏ qua hộp thoại này.

## 3. Quản lý Wi-Fi

### 3.1. Kết nối lần đầu

1. Mở Settings → Wi-Fi, bật Wi-Fi và kiểm tra chế độ máy bay.
2. Chọn đúng **SSID**, tức tên mạng đã được chủ mạng xác nhận.
3. Nhập mật khẩu hoặc thông tin xác thực được cấp.
4. Chờ trạng thái kết nối, không bấm lại liên tục.
5. Mở một trang HTTPS đã biết để kiểm tra khả năng sử dụng mạng.

Nếu không thấy mạng, cân nhắc khoảng cách, trạng thái bộ phát và khả năng mạng bị ẩn. Cột sóng mạnh chỉ phản ánh liên kết vô tuyến, không chứng minh đường Internet nhanh hoặc hoạt động. Xem [quy trình kết nối Wi-Fi của GNOME](https://help.gnome.org/gnome-help/net-wireless-connect.html).

Đừng chỉ dựa vào tên gần giống như mạng của cơ quan để nhập tài khoản. Với Wi-Fi công cộng có cổng đăng nhập, làm theo thông báo của địa điểm sau khi xác nhận đúng mạng. Không bỏ qua cảnh báo chứng chỉ HTTPS để hoàn tất đăng nhập.

### 3.2. Xem thông tin và điều khiển hồ sơ

Mở bánh răng cạnh mạng đang dùng. Ghi nhận địa chỉ IP, tuyến mặc định/gateway và DNS nếu màn hình có hiển thị. Dùng thông tin này để đối chiếu với yêu cầu của quản trị viên, không sao chép địa chỉ của máy bên cạnh.

Các thao tác có ý nghĩa khác nhau:

| Thao tác | Hiệu quả | Khi phù hợp |
|---|---|---|
| Disconnect | Dừng phiên hiện tại, giữ hồ sơ | Tạm ngắt hoặc đổi mạng |
| Tắt Wi-Fi | Dừng kết nối không dây trên thiết bị | Không muốn dùng Wi-Fi |
| Tắt tự kết nối | Giữ hồ sơ nhưng yêu cầu chọn thủ công | Mạng chỉ dùng thỉnh thoảng |
| Forget Connection | Loại bỏ hồ sơ Wi-Fi được chọn | Không còn dùng mạng hoặc cần nhập lại cấu hình |

Trong phần chi tiết, tìm **Connect automatically** hoặc nhãn tương đương nếu có. Không cần quên mạng chỉ để ngăn kết nối tự động. Ngược lại, trước khi quên một mạng doanh nghiệp, bảo đảm có thể lấy lại chứng chỉ và thông số.

GNOME hướng dẫn quên mạng bằng nút bánh răng rồi **Forget Connection**. Sau đó phải thiết lập lại nếu muốn sử dụng mạng ấy. Xem [hướng dẫn loại bỏ mạng không mong muốn](https://help.gnome.org/gnome-help/net-wrongnetwork.html). Ý nghĩa tự kết nối được định nghĩa trong [thuộc tính hồ sơ NetworkManager](https://networkmanager.dev/docs/api/latest/settings-connection.html).

### 3.3. Mạng ẩn và mạng doanh nghiệp

**Mạng ẩn:** mở menu của màn hình Wi-Fi, chọn **Connect to Hidden Network…** nếu có. Nhập chính xác SSID, kiểu bảo mật và thông tin được cấp. Ẩn SSID không thay thế mã hóa hay xác thực và không làm mạng trở nên vô hình. Xem [GNOME Help về mạng ẩn](https://help.gnome.org/gnome-help/net-wireless-hidden.html).

**Mạng doanh nghiệp dùng 802.1X:** có thể cần phương thức EAP, danh tính, phương thức xác thực bên trong, CA và tên miền máy chủ. Không chọn đại một phương thức chỉ vì có ô username/password. Nhập đúng bộ thông số do tổ chức cung cấp.

Khi dùng phương thức EAP dựa trên chứng chỉ máy chủ, phải xác minh CA và ràng buộc tên máy chủ/tên miền theo chính sách. Không chọn “không cần CA” chỉ để hết lỗi. NetworkManager cảnh báo việc bỏ xác minh CA có thể cho phép tấn công trung gian. Xem [tham chiếu xác thực 802.1X](https://networkmanager.dev/docs/api/latest/settings-802-1x.html).

## 4. IP, DNS và tuyến: chỉ đổi khi biết giá trị đúng

Trong bánh răng hồ sơ, tab **IPv4** hoặc **IPv6** cho phép chọn cách cấp địa chỉ. Với mạng dùng DHCP, giữ chế độ tự động, trừ khi quản trị viên yêu cầu khác.

| Thành phần | Câu hỏi nó trả lời |
|---|---|
| Địa chỉ và netmask/prefix | Máy thuộc mạng IP nào? |
| Gateway/tuyến mặc định | Gửi lưu lượng ra ngoài mạng cục bộ qua đâu? |
| DNS | Hỏi máy chủ nào để phân giải tên? |
| Routes | Những đích cụ thể phải đi theo đường nào? |

Nếu được cấp IP tĩnh, cần đủ địa chỉ chưa bị trùng, netmask/prefix, gateway khi cần và DNS phù hợp. Mở tab IP, chọn **Manual**, nhập các giá trị rồi **Apply**; có thể phải ngắt/kết nối lại hồ sơ để áp dụng. Xem [hướng dẫn nhập mạng thủ công của GNOME](https://help.gnome.org/gnome-help/net-manual.html).

Trước thay đổi, ghi lại chế độ cũ và những giá trị liên quan, không chụp mật khẩu. Nếu mạng vốn dùng DHCP và thử nghiệm làm mất kết nối, khôi phục chế độ IP tự động cùng DNS/tuyến tự động như trước, rồi kết nối lại.

Không đổi ngay sang DNS công cộng khi VPN không mở được tên nội bộ. DNS công cộng thường không có dữ liệu riêng của tổ chức. Tuyến đến một mạng IP và lựa chọn DNS là hai vấn đề khác nhau; sửa một thứ không bảo đảm sửa được thứ còn lại. NetworkManager mô tả riêng DNS, miền tìm kiếm và tuyến trong [thuộc tính IPv4](https://networkmanager.dev/docs/api/latest/settings-ipv4.html).

## 5. Thêm và sử dụng VPN qua giao diện

### 5.1. Chuẩn bị đúng loại VPN

VPN tạo kết nối logic tới một mạng khác qua đường mạng đang có. Wi-Fi/Ethernet là đường nền; VPN không thay thế bộ điều hợp Wi-Fi.

Trước khi tạo hồ sơ, cần biết:

- Loại VPN và ứng dụng được tổ chức hỗ trợ.
- Địa chỉ máy chủ, tài khoản, MFA nếu có.
- Tệp cấu hình, CA, chứng chỉ người dùng hoặc khóa được cấp.
- Chính sách định tuyến và tài nguyên dùng để kiểm tra.

GNOME hỗ trợ VPN thông qua các plugin phù hợp. Không phải mọi hệ thống VPN đều có thể cấu hình bằng GNOME Settings; một số cần ứng dụng do tổ chức chỉ định. Xem [hướng dẫn kết nối VPN của GNOME](https://help.gnome.org/gnome-help/net-vpn-connect.html).

Với OpenVPN trên Ubuntu 24.04, gói **network-manager-openvpn-gnome** cung cấp phần giao diện và phụ thuộc vào plugin lõi. Nếu mục OpenVPN còn thiếu, có thể cài gói từ kho Ubuntu được máy cấu hình:

```bash
sudo apt update
sudo apt install network-manager-openvpn-gnome
```

Đây là bước chuẩn bị tùy chọn, cần quyền quản trị và làm thay đổi các gói đã cài. Đọc đề xuất của APT trước khi đồng ý. Sau đó đóng/mở lại Settings. Không thay bằng một Snap có tên gần giống hoặc khởi động lại toàn bộ dịch vụ mạng khi đang dựa vào kết nối từ xa. Thông tin gói được xác nhận tại [Ubuntu Packages cho Noble](https://packages.ubuntu.com/en/noble/amd64/network-manager-openvpn-gnome).

### 5.2. Nhập hồ sơ OpenVPN

Nếu quản trị viên cấp tệp `.ovpn`:

1. Lưu tệp từ nguồn đã xác minh trong thư mục riêng, không phải thư mục chia sẻ.
2. Mở Settings → Network → VPN → **+**.
3. Chọn **Import from file…**, chọn tệp.
4. Đối chiếu gateway, kiểu xác thực và tham chiếu CA/chứng chỉ/khóa.
5. Đặt tên hồ sơ dễ nhận biết, bổ sung thông tin còn thiếu theo hướng dẫn được cấp rồi chọn **Add** hoặc **Apply**.
6. Bật công tắc VPN, nhập bí mật hoặc MFA nếu được yêu cầu.

Đường nhập cấu hình này được Canonical mô tả trong [hướng dẫn client OpenVPN](https://ubuntu.com/blog/secure-vpn-connection-with-ubuntu-core). Bài nguồn có phần dựng máy chủ cũ; ở đây chỉ áp dụng cách nhập hồ sơ client, không cài máy chủ hay làm theo toàn bộ bài đó.

Tệp `.ovpn` có thể chứa khóa riêng, không chỉ địa chỉ máy chủ. Không gửi tệp hoặc ảnh đầy đủ của tab xác thực lên diễn đàn. Nếu cấu hình tham chiếu tệp bên ngoài, giữ các tệp ở vị trí riêng ổn định và chọn lại đường dẫn khi cần. Nhập thành công cũng chưa chứng minh mọi tùy chọn của tệp đã được plugin hỗ trợ; nếu có cảnh báo, cần đối chiếu với bộ phận quản trị trước khi dùng.

### 5.3. Kiểm tra thay vì chỉ nhìn công tắc

Đánh giá theo thứ tự:

1. **Đường nền:** Wi-Fi hoặc Ethernet có hoạt động không?
2. **Phiên VPN:** có kết nối thành công, hay đang chờ xác thực?
3. **Tài nguyên:** mở đúng tài nguyên nội bộ được phép dùng.
4. **DNS:** tên nội bộ có được phân giải theo chính sách không?
5. **Phạm vi lưu lượng:** đường đi có phù hợp thiết kế VPN không?

Hai mô hình thường gặp:

| Mô hình | Ý nghĩa |
|---|---|
| Full tunnel | Lưu lượng trong phạm vi được cấu hình, thường gồm đường Internet mặc định, đi qua VPN |
| Split tunnel | Chỉ các mạng/đích được chỉ định đi qua VPN, phần còn lại dùng đường khác |

Không suy ra kiểu tunnel chỉ từ biểu tượng khóa. Một thiết lập chặn tuyến mặc định không tự tạo đủ tuyến và DNS cho split tunnel; IPv4 và IPv6 cũng cần được xét riêng. Không tự đổi chính sách VPN cơ quan để làm Internet “nhanh hơn”. Các thuộc tính tuyến mặc định và DNS được giải thích trong [tham chiếu IP của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-ipv4.html).

Khi kết thúc, tắt công tắc VPN rồi kiểm tra Wi-Fi vẫn hoạt động. Đó là ngắt phiên, không phải xóa hồ sơ. Chỉ xóa hồ sơ khi không còn cần hoặc khi quản trị viên yêu cầu thay mới.

**Lưu ý về tự kết nối:** tự kết nối Wi-Fi không đồng nghĩa tự bật VPN. NetworkManager không triển khai thuộc tính autoconnect thông thường cho hồ sơ VPN kiểu plugin; có cơ chế gắn VPN phụ với hồ sơ nền, nhưng giao diện không phải lúc nào cũng cung cấp. Không mặc định coi VPN có cơ chế chặn toàn bộ lưu lượng khi mất tunnel. Xem [thuộc tính connection và secondaries](https://networkmanager.dev/docs/api/latest/settings-connection.html).

## 6. Ví dụ thực hành có hướng dẫn: Wi-Fi phòng học và VPN được cấp

Đây là **một tình huống minh họa**, không phải kết quả đã chạy trên máy của bạn. Thực hiện trên laptop Ubuntu Desktop 24.04 tại chỗ, không qua phiên điều khiển từ xa.

### 6.1. Dữ kiện và điều kiện an toàn

Giảng viên chuẩn bị:

| Dữ kiện | Giá trị hoặc yêu cầu |
|---|---|
| Wi-Fi phòng học | SSID `LAB-LINUX`, WPA2-Personal, được xác nhận trực tiếp |
| Mật khẩu Wi-Fi | Cấp riêng, không ghi trong báo cáo |
| Cấp địa chỉ | DHCP; mạng dự kiến `192.168.50.0/24` |
| Gateway và DNS Wi-Fi | Dự kiến `192.168.50.1` |
| VPN | Hồ sơ OpenVPN riêng cho học viên, tương thích NetworkManager |
| Tệp client | `training.ovpn`, nhận qua kênh nội bộ đã xác minh |
| Chính sách VPN | Split tunnel; tuyến và DNS nội bộ đã được chuẩn bị trong cấu hình/phía máy chủ |
| Điểm kiểm tra | Một URL nội bộ và một trang HTTPS công khai do giảng viên chỉ định |

Không tự dựng máy chủ VPN cho bài này. Nếu thiếu hồ sơ hoặc tài nguyên nội bộ được phép thử, dừng phần VPN và ghi rõ điều kiện chưa có; không tải hồ sơ miễn phí ngẫu nhiên trên Internet.

### 6.2. Thực hiện và quan sát

**Bước 1: Lập mốc trước khi thay đổi.** Ghi tên Wi-Fi hiện tại và cách khôi phục. Đóng tác vụ phụ thuộc mạng. Chỉ tắt tự kết nối của hồ sơ `LAB-LINUX` nếu đây là máy cá nhân dùng nhiều mạng; không sửa hồ sơ khác.

**Bước 2: Vào Wi-Fi phòng học.** Mở Settings → Wi-Fi, chọn `LAB-LINUX`, nhập mật khẩu được cấp và chờ kết nối. Để IP, DNS và tuyến ở chế độ tự động.

**Bước 3: Đối chiếu thông tin.** Mở bánh răng của `LAB-LINUX`. Giả sử kết quả quan sát là:

```text
SSID:             LAB-LINUX
IPv4:             192.168.50.23
Netmask:          255.255.255.0
Default gateway:  192.168.50.1
DNS:              192.168.50.1
```

Đây là số liệu mẫu của một lease DHCP. Không chuyển sang Manual để ép máy nhận `192.168.50.23`; địa chỉ đó có thể đã được cấp cho thiết bị khác. Mở trang công khai được chỉ định để xác nhận đường nền.

**Bước 4: Nhập VPN.** Kiểm tra có plugin OpenVPN; nếu thiếu, thực hiện bước cài gói ở mục 5.1 theo quyền được cấp. Nhập `training.ovpn` bằng mục VPN, đặt tên hồ sơ `TRAINING-VPN`, kiểm tra thông tin rồi lưu. Không thay route, DNS hay bỏ kiểm tra chứng chỉ.

**Bước 5: Bật và kiểm chứng.** Bật `TRAINING-VPN`, hoàn tất xác thực. Mở URL nội bộ do giảng viên cấp, rồi kiểm tra lại trang công khai. Nếu trang nội bộ lỗi chứng chỉ, ghi nhận lỗi và dừng, không chọn tiếp tục không an toàn.

**Bước 6: Ngắt để đối chiếu.** Tắt VPN nhưng giữ Wi-Fi. Với tài nguyên chỉ được phép truy cập qua VPN trong tình huống này, một lần tải mới phải không truy cập được khi VPN tắt. Dùng tải lại không dùng cache hoặc cửa sổ riêng để tránh nhầm trang đã lưu. Nếu vẫn truy cập được, cần hỏi giảng viên về đường mạng khác hoặc khả năng tài nguyên được công bố công khai.

### 6.3. Kết quả cần ghi và cách tự đối chiếu

| Quan sát | Trước VPN | Khi bật VPN | Sau khi tắt VPN |
|---|---|---|---|
| Wi-Fi `LAB-LINUX` | Đã kết nối | Vẫn kết nối | Vẫn kết nối |
| Trang HTTPS công khai | Truy cập được | Truy cập được nếu chính sách cho phép | Truy cập được |
| URL chỉ có qua VPN | Không truy cập được | Truy cập được | Không truy cập được bằng yêu cầu mới |

Bảng đúng với giả định của bài chỉ chứng minh các phép thử này đạt, **không chứng minh mọi lưu lượng đang được bảo vệ** hoặc đã xác minh split tunnel. Nếu cần xác nhận đường đi thực tế, đối chiếu tuyến theo hướng dẫn của giảng viên.

Báo cáo ngắn gồm SSID, cách cấp IP, ba trạng thái kiểm thử và thông báo lỗi nếu có. Không đưa mật khẩu, mã MFA, khóa riêng hay toàn bộ tệp VPN vào báo cáo.

### 6.4. Hoàn tác

Tắt VPN, kết nối lại Wi-Fi ban đầu nếu cần. Nếu chỉ mượn môi trường phòng học, quên `LAB-LINUX` và xóa riêng hồ sơ `TRAINING-VPN` sau khi đã kiểm tra đúng tên. Xử lý tệp client theo hướng dẫn của giảng viên; xóa hồ sơ ở máy không đồng nghĩa thu hồi chứng chỉ trên máy chủ.

## 7. Chẩn đoán có thứ tự

Bảng dưới là quy trình suy luận từ các lớp kết nối. Một triệu chứng có nhiều nguyên nhân, vì vậy mỗi lần chỉ thay một yếu tố và ghi lại kết quả.

| Triệu chứng | Kiểm tra trước trong giao diện | Bước tiếp theo an toàn |
|---|---|---|
| Không có mục Wi-Fi hoặc không có bộ điều hợp | Chế độ máy bay, công tắc phần cứng nếu có | Kiểm tra hỗ trợ thiết bị/driver, không xóa hồ sơ hàng loạt |
| Không thấy SSID | Wi-Fi đã bật, phạm vi sóng, tên mạng đúng | Xác nhận mạng ẩn và kiểu bảo mật với người quản trị |
| Bị hỏi mật khẩu nhiều lần | SSID, bàn phím, kiểu xác thực | Kiểm tra thông tin được cấp; không bỏ xác minh chứng chỉ |
| Wi-Fi đã kết nối nhưng không mở web | IP, gateway, cổng đăng nhập của địa điểm | Phân biệt lỗi đường nền với lỗi DNS hoặc ứng dụng |
| Không có loại VPN cần dùng | Plugin và ứng dụng VPN được tổ chức hỗ trợ | Cài đúng gói hoặc dùng client được chỉ định |
| VPN không kết nối | Internet nền, tài khoản/MFA, ngày giờ, chứng chỉ | Ghi lỗi cụ thể; không hạ bảo mật để thử |
| VPN bật nhưng tên nội bộ không mở | Đúng tài nguyên, DNS và chính sách truy cập | Nhờ quản trị viên đối chiếu DNS, tuyến và quyền dịch vụ |
| Mất Internet chỉ khi bật VPN | Chính sách full/split tunnel | Đối chiếu hồ sơ; không tự ép bỏ tuyến VPN |

### Công cụ chỉ đọc khi cần hỗ trợ thêm

Bài ưu tiên giao diện. Khi cần gửi dữ kiện cho người quản trị, các lệnh sau bổ sung quan sát mà không sửa cấu hình:

```bash
nmcli device status
nmcli connection show --active
ip route show
ip -6 route show
resolvectl status
journalctl -u NetworkManager --since "-10 min" --no-pager
```

- Hai lệnh đầu cho biết thiết bị và hồ sơ đang hoạt động.
- Hai lệnh `ip` xem tuyến IPv4/IPv6; không nên chỉ xem một họ địa chỉ.
- `resolvectl` phù hợp khi máy dùng systemd-resolved.
- Nhật ký có thể bị giới hạn theo quyền tài khoản.

NetworkManager khuyến nghị xem cấu hình thực tế trước rồi mới xem log khi cần. Xem [hướng dẫn chẩn đoán của dự án](https://networkmanager.dev/docs/api/latest/NetworkManager.html). Cú pháp quan sát được mô tả trong [tham chiếu nmcli](https://networkmanager.dev/docs/api/latest/nmcli.html). Với DNS và nhật ký, xem thêm [resolvectl của systemd](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html) và [journalctl của systemd](https://freedesktop.org/software/systemd/man/latest/journalctl.html).

Không thêm `--show-secrets`. Dù lệnh không sửa mạng, kết quả vẫn có thể lộ SSID, tên tài khoản, IP hoặc tên miền nội bộ. Chỉ gửi phần cần thiết qua kênh hỗ trợ được phép, sau khi rà soát thông tin riêng.

## 8. Tự kiểm tra kiến thức

1. Máy đã lưu Wi-Fi nhưng chưa kết nối: đó là thiết bị, hồ sơ hay phiên hoạt động?
2. Vì sao cột sóng Wi-Fi đầy không chứng minh Internet hoạt động?
3. Muốn giữ cấu hình nhưng không tự vào mạng, có cần Forget Connection không?
4. VPN đã bật nhưng tên nội bộ không mở: cần phân biệt những lớp nào?
5. Tại sao không bỏ kiểm tra CA khi cấu hình mạng doanh nghiệp?

**Gợi ý đối chiếu:**

1. Hồ sơ tồn tại nhưng chưa có phiên hoạt động của hồ sơ ấy.
2. Cột sóng phản ánh liên kết vô tuyến, không phải toàn bộ đường tới Internet.
3. Không; tắt tự kết nối nếu giao diện cung cấp tùy chọn đó.
4. Đường nền, xác thực VPN, tuyến, DNS và quyền/tình trạng của dịch vụ đích.
5. Vì cần xác minh đúng máy chủ, tránh gửi thông tin xác thực cho bên giả mạo.

## Kết luận

Quy trình đáng tin cậy là: **xác nhận mạng → kết nối → xem thông số → kiểm tra tài nguyên → mới thay đổi cấu hình khi có bằng chứng**. Wi-Fi hoạt động, VPN hoạt động và ứng dụng nội bộ hoạt động là ba kết quả khác nhau. Quản lý tốt máy trạm Ubuntu bắt đầu từ việc phân biệt chúng và luôn giữ được cách hoàn tác.

