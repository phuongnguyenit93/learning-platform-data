# Strict confinement, classic confinement và quyền truy cập

## 1. Mục tiêu và môi trường

Trong chương Ứng dụng Snap của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn đọc và chẩn đoán quyền truy cập của snap trên Ubuntu. Trọng tâm là hiểu lớp nào đang cho phép hoặc từ chối một thao tác, từ đó sửa đúng nguyên nhân mà không mở rộng quyền quá nhu cầu.

Sau bài học, bạn có thể:

- Phân biệt strict, classic và devmode.
- Tách quyền quản trị khi cài với danh tính tiến trình khi chạy.
- Đọc confinement, install mode và các kết nối interface.
- Giải thích vì sao chmod hoặc sudo chưa chắc xử lý một lỗi của strict snap.
- Chọn đường dữ liệu và cơ chế cấp quyền phù hợp.
- Thu thập bằng chứng từ thao tác, profile và log trước khi thay đổi.

Thực hành trên VM Ubuntu có systemd, snapd và nền tảng confinement hoạt động. Dùng tài khoản thường với sudo cho thao tác quản trị cần thiết. Không thử trên dữ liệu thật, thiết bị nhạy cảm hoặc ứng dụng sản xuất.

Nhánh thực hành cài mới đúng hello-world, tạo một marker không bí mật trong home và một file thử ở vùng dữ liệu riêng của snap. Bài không yêu cầu classic, devmode, dangerous, tắt AppArmor hay sửa profile sinh bởi snapd.

Các lệnh Ubuntu là hướng dẫn thực hành, không phải báo cáo chúng đã được chạy khi biên soạn bài.

## 2. Một yêu cầu truy cập đi qua nhiều điều kiện

Ví dụ một tiến trình muốn đọc /home/an/Documents/report.txt. Không thể chỉ hỏi “ứng dụng có chạy bằng tài khoản an không?” rồi kết luận chắc chắn đọc được.

```text
Ứng dụng yêu cầu một thao tác
       ↓
Đường dẫn/tài nguyên có nằm trong môi trường nó nhìn thấy không?
       ↓
Danh tính, mode, nhóm và ACL có cho phép không?
       ↓
Chính sách confinement/interface có cho phép không?
       ↓
Các điều kiện ứng dụng, dịch vụ hoặc thiết bị có đáp ứng không?
       ↓
Thao tác thành công hoặc có lỗi cần đọc
```

Đây là sơ đồ phân tích, không mô tả thứ tự syscall/kernel tuyệt đối. Những điều kiện có thể tương tác; một thông báo Permission denied không tự chỉ ra duy nhất một lớp.

| Lớp | Ví dụ |
| --- | --- |
| Danh tính và quyền Unix | UID/GID, owner, mode, ACL, quyền đi qua thư mục cha |
| Môi trường filesystem | Mount chỉ đọc, namespace, đường dẫn được ánh xạ khác |
| Confinement | Profile AppArmor, seccomp và các cơ chế host hỗ trợ |
| Interface hoặc portal | Cách snap được phép sử dụng tài nguyên cụ thể |
| Ứng dụng/dịch vụ | Đăng nhập, cấu hình, dữ liệu, protocol và logic riêng |

Không dùng việc chmod 777 một file làm phép thử mặc định. Nó có thể làm yếu quyền trên host mà không thay đổi chính sách confinement.

## 3. Strict confinement

### 3.1. Ý nghĩa thực tế

Strict snap chạy với chính sách hạn chế truy cập vào host, cộng với các quyền được cung cấp qua cơ chế phù hợp như interface. snapd phối hợp với khả năng bảo mật của Linux để thực thi chính sách.

Strict không có nghĩa ứng dụng không được dùng bất kỳ file, mạng hay thiết bị nào. Nó có môi trường và vùng dữ liệu riêng, đồng thời có thể được cấp thêm khả năng theo khai báo/chính sách.

Khái niệm và các chế độ được mô tả trong [Snap confinement](https://snapcraft.io/docs/explanation/security/snap-confinement/).

### 3.2. Quyền Unix vẫn có tác dụng

Một strict snap được cấp interface để truy cập một vùng dữ liệu vẫn phải đáp ứng các điều kiện quyền thông thường liên quan. Interface không tự đổi owner của file hoặc biến tiến trình người dùng thành root.

Ngược lại, một file do chính UID sở hữu và đọc được từ shell host có thể bị từ chối khi truy cập trực tiếp từ strict snap vì khác profile hoặc khác môi trường nhìn thấy.

Tách hai câu:

- Người dùng an được phép đọc file ở host.
- Command cụ thể trong snap, chạy với ngữ cảnh an, được phép đọc file đó theo chính sách hiện hành.

Câu thứ nhất không tự chứng minh câu thứ hai.

### 3.3. Giới hạn của kết luận bảo mật

Strict snap vẫn dùng kernel của host. Mức thực thi phụ thuộc nền tảng và cấu hình bảo mật thực tế; không suy từ cùng một tệp .snap rằng mọi Linux distribution có bảo vệ giống nhau.

Ứng dụng vẫn có thể đọc, sửa hoặc gửi đi dữ liệu mà nó được phép tiếp cận. Cấp network và quyền đọc một tập tài liệu là quyết định cần hiểu theo phạm vi thực, không chỉ theo nhãn strict.

Không diễn giải sandbox thành bảo đảm ứng dụng luôn đúng, không có lỗi hoặc không gây hại với tài nguyên đã được cấp.

## 4. Classic confinement

### 4.1. Quyền tiếp cận rộng hơn

Classic snap dùng mô hình tiếp cận host rộng hơn strict, gần cách phần mềm truyền thống sử dụng tài nguyên theo quyền của tiến trình. Một số công cụ có nhu cầu tích hợp host khó đáp ứng bằng strict và được xuất bản theo mô hình này.

Classic không đồng nghĩa mặc định chạy với UID 0. Nếu người dùng thường chạy chương trình, quyền Unix vẫn giới hạn nó theo danh tính đó. Chạy bằng root lại là một quyết định riêng.

Khi Store cung cấp một snap cần classic, quá trình cài yêu cầu sự lựa chọn rõ bằng --classic. Không xem đây là một lời gợi ý phải thêm cờ vào mọi lệnh lỗi.

### 4.2. Không phải công tắc đổi mọi strict snap thành classic

Một strict snap không tự trở thành classic chỉ vì thêm --classic lúc cài. Chế độ package và chế độ hỗ trợ của công cụ có ý nghĩa riêng; cờ không sửa lại metadata của một artifact đã đóng gói.

Nếu ứng dụng strict thiếu quyền hoặc thiết kế chưa phù hợp, cần xác định interface, đường dữ liệu hoặc phương án đóng gói mà nhà phát hành hỗ trợ. Không giả định có thể đổi confinement của bản đang dùng bằng một tham số chung.

Chi tiết về install mode, bao gồm --classic, nằm tại [Install modes](https://snapcraft.io/docs/explanation/snap-development/install-modes/).

### 4.3. Đánh giá classic theo nhu cầu

Trước khi dùng một classic snap, cần biết:

- Nhà xuất bản và nguồn phát hành.
- Tác vụ nào cần truy cập host rộng.
- Danh tính dùng chạy chương trình và dữ liệu nó tiếp cận.
- Ảnh hưởng của cập nhật và cách phục hồi.
- Có lựa chọn được hỗ trợ khác phù hợp hơn với môi trường không.

Đây là đánh giá ứng dụng cụ thể. Không kết luận mọi classic snap đều xấu hoặc mọi strict snap đều phù hợp với mọi dữ liệu.

## 5. Devmode và dangerous là hai chiều khác

| Chế độ/cờ | Điều liên quan | Không nên nhầm thành |
| --- | --- | --- |
| strict | Thực thi chính sách hạn chế truy cập | Không có quyền sử dụng tài nguyên nào |
| classic | Mô hình truy cập host rộng hơn | Tự có quyền root |
| devmode | Phục vụ phát triển, nới việc thực thi và ghi dấu các truy cập cần quyền | Strict đang bảo vệ như bình thường |
| --dangerous | Cài file cục bộ mà không kiểm chuỗi assertion/chữ ký tương ứng | Tự động cho mọi quyền classic |

Một local snap cài bằng dangerous vẫn có thể khai báo strict; việc bỏ xác thực và việc nới confinement không phải cùng một câu hỏi.

Devmode hữu ích trong quy trình phát triển/chẩn đoán được kiểm soát. Nó không phải cách chữa mặc định một ứng dụng người dùng không mở được file. Bài không bật chế độ này.

Tách ba quyết định:

```text
Tin artifact/publisher bằng cách nào?
       ≠
Ứng dụng được truy cập tài nguyên nào?
       ≠
Tiến trình chạy với UID/GID nào?
```

## 6. Quyền cài đặt khác quyền chạy ứng dụng

### 6.1. Sudo cho thao tác quản trị

Lệnh sudo snap install cần quyền quản lý để thay đổi trạng thái phần mềm trên máy. Nó không có nghĩa mọi lần người dùng chạy command của snap sau đó đều bằng root.

Với command người dùng:

```text
snap run ten-snap.ten-command
```

Chạy dưới tài khoản thường theo thiết kế. Với daemon, danh tính và scope còn tùy metadata và cơ chế mà snap cung cấp; không suy từ lệnh install.

### 6.2. Sudo không tắt strict confinement

Một root process thuộc strict profile vẫn chịu chính sách tương ứng. Đổi UID có thể thay kết quả ở lớp quyền Unix hoặc dữ liệu người dùng nhưng không tự loại bỏ mọi chính sách.

Chạy ứng dụng GUI bằng sudo để chữa lỗi mở file còn có thể dùng nhầm cấu hình/dữ liệu của root. Trước hết xác định thao tác nào thất bại và bằng chứng ở lớp nào.

### 6.3. Quyền Unix phải được kiểm tra có mục tiêu

Với đường dẫn đã xác minh:

```text
id
stat /duong/dan/da-xac-minh
namei -l /duong/dan/da-xac-minh
```

Đây là mẫu tra cứu, thay bằng đường dẫn thật có quyền xem. Đọc cả thư mục cha, không chỉ mode của file cuối.

ACL, mount read-only hoặc đặc điểm filesystem có thể bổ sung điều kiện khác. Không đổi owner của cả home hoặc /media theo một lỗi đơn lẻ.

## 7. Interface: nhu cầu, plug và kết nối

### 7.1. Ba trạng thái phải phân biệt

```text
Loại interface tồn tại trong snapd
        ↓ chưa đủ
Snap/package khai báo plug phù hợp cho command
        ↓ chưa đủ
Plug được kết nối với slot phù hợp theo chính sách
```

Người quản trị không thể dùng snap connect để thêm tùy ý một plug không có trong metadata của snap. Nếu package không khai báo khả năng phù hợp, cần nhà đóng gói thay đổi hoặc chọn quy trình ứng dụng được hỗ trợ.

Một snap có nhiều command; nhu cầu và profile có thể khác giữa các command. Đừng kết luận mọi command cùng tên snap có quyền giống nhau chỉ từ một lần thử.

### 7.2. Đọc connections

```text
snap connections ten-snap
```

Ví dụ giả định:

```text
Interface        Plug                         Slot          Notes
home             demo-editor:home             :home         -
removable-media  demo-editor:removable-media  -             -
```

Dòng thứ hai có plug nhưng chưa có slot kết nối. Dấu - trong Notes không đồng nghĩa cả dòng bị ngắt; phải đọc cột Slot.

Slot bắt đầu bằng dấu : thường thể hiện phía hệ thống cung cấp. Slot cũng có thể thuộc snap khác, tùy interface.

Không sao chép tên demo-editor như một snap thật của bài; bảng chỉ để tập đọc.

### 7.3. Connect/disconnect có phạm vi

Cú pháp minh họa:

```text
sudo snap connect ten-snap:ten-plug
sudo snap disconnect ten-snap:ten-plug

sudo snap connect snap-tieu-thu:plug snap-cung-cap:slot
```

Dùng tên plug thực tế, không nhất thiết luôn trùng tên loại interface. Chỉ kết nối khi đã hiểu tài nguyên được cấp.

Ngắt kết nối có thể làm chức năng phụ thuộc nó ngừng hoạt động. Nó không phải thao tác xóa bản sao dữ liệu mà ứng dụng đã đọc trước đó.

Đọc cơ chế tại [Connect interfaces](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/). Phần thực hành chính của bài chỉ đọc connections, không đổi kết nối của ứng dụng có sẵn.

### 7.4. Auto-connect là chính sách, không phải mặc định toàn cục

Một số interface thường được nối tự động; một số thường cần kết nối thủ công hoặc quyền/phê duyệt bổ sung. Có thể có ngoại lệ theo snap declaration và hệ thống.

Vì vậy, đọc trạng thái thực, không suy từ một bảng auto-connect rằng máy hiện tại chắc chắn đã nối. Các loại và thuộc tính hiện hành được liệt kê trong [Interfaces reference](https://snapcraft.io/docs/reference/interfaces/).

## 8. Các nhóm quyền thường gặp

### 8.1. Home không bao trùm mọi tệp ẩn

home interface cho phép phạm vi tệp không ẩn phù hợp trong home theo các điều kiện của interface và quyền truyền thống. Nó không phải quyền đọc mọi thư mục ẩn như .ssh hay .config.

Một ứng dụng đọc được ~/Documents không chứng minh nó đọc được ~/.config của ứng dụng khác.

Hành vi và thuộc tính cần đối chiếu ở [home interface](https://snapcraft.io/docs/reference/interfaces/home-interface/). Không đặt tài liệu thật vào một thư mục ẩn rồi thử bằng ứng dụng chưa rõ nguồn; bài dùng marker riêng.

### 8.2. Personal-files và system-files có đường dẫn cụ thể

personal-files cho phép khai báo những đường dẫn nhất định trong home với quyền read hoặc write tương ứng. Tên plug có thể mô tả dữ liệu được cấp thay vì chỉ mang tên personal-files.

system-files phục vụ các đường dẫn hệ thống được khai báo trong phạm vi được cho phép. Đây không phải quyền tự động đọc/ghi toàn bộ /etc, /proc, /sys hay thiết bị.

Đọc tài liệu [personal-files](https://snapcraft.io/docs/reference/interfaces/personal-files-interface/) và [system-files](https://snapcraft.io/docs/reference/interfaces/system-files-interface/) trước khi cấp kết nối liên quan dữ liệu cấu hình.

Người dùng không tự sửa file metadata dưới /snap để thêm đường dẫn. Payload chỉ đọc và policy do snapd quản lý không được thiết kế để thay bằng chỉnh tay như vậy.

### 8.3. Removable-media không chỉ là bật USB vật lý

removable-media liên quan quyền truy cập đường dẫn thuộc phạm vi như /media, /run/media hoặc /mnt theo khả năng phiên bản snapd và quyền Unix. Nó không tự mount ổ đĩa, giải mã volume hay đổi owner cho mọi file.

Với ổ đã mount, vẫn cần biết đường dẫn thật và permission của filesystem. Một symlink đặt trong Documents trỏ ra ổ ngoài không tự vượt phạm vi kiểm soát.

Xem [removable-media interface](https://snapcraft.io/docs/reference/interfaces/removable-media-interface/). Không cấp interface rộng cho một lỗi mà portal chọn một file đã đáp ứng được.

### 8.4. Mạng client khác quản trị mạng

network phục vụ truy cập mạng ở vai trò client; network-bind liên quan ứng dụng đóng vai trò dịch vụ mạng. Không nhầm chúng với quyền thay route, firewall hoặc cấu hình Netplan.

Các quyền quan sát/quản trị mạng có phạm vi khác. Một ứng dụng tải được trang web không cần vì thế được quyền sửa mạng host.

Ý nghĩa network và mối quan hệ với network-bind được mô tả trong [network interface](https://snapcraft.io/docs/reference/interfaces/network-interface/).

### 8.5. Âm thanh, camera và thiết bị

Quyền phát âm thanh, thu âm, camera và truy cập thiết bị là những nhu cầu khác nhau. Đừng cấp mọi interface phần cứng chỉ vì ứng dụng hiển thị một lỗi chung.

Trước khi thay kết nối, xác định thiết bị đang có, danh tính tiến trình, dịch vụ desktop và chức năng thực sự cần. Permission không tạo ra một camera chưa kết nối hoặc sửa driver đang lỗi.

## 9. Portal và quyền truy cập do người dùng chọn

Ứng dụng desktop có thể dùng XDG Desktop Portal để yêu cầu người dùng chọn file hoặc sử dụng một chức năng được môi giới qua desktop. Đây là một luồng khác truy cập trực tiếp một đường dẫn bất kỳ.

File mà ứng dụng nhìn thấy có thể có đường dẫn tài liệu trung gian dưới runtime directory, không giống đường dẫn người dùng đã chọn.

Vì vậy, một strict app mở được một file ẩn qua file chooser portal không có nghĩa home interface đã cấp quyền rộng tới mọi file ẩn. Ứng dụng cũng phải thực sự tích hợp portal và desktop cần có backend phù hợp.

Xem [XDG Desktop Portals](https://snapcraft.io/docs/explanation/snap-development/xdg-desktop-portals/). Trong chẩn đoán, ghi rõ thao tác mở file qua chooser hay truyền đường dẫn trực tiếp trên CLI.

## 10. Chọn vùng dữ liệu theo mục đích

| Vùng | Mục đích |
| --- | --- |
| Payload dưới /snap/<tên>/<revision> | Nội dung package chỉ đọc |
| SNAP_USER_DATA | Dữ liệu người dùng gắn revision |
| SNAP_USER_COMMON | Dữ liệu người dùng dùng chung theo cơ chế snap |
| SNAP_DATA/SNAP_COMMON | Dữ liệu hệ thống của snap trong phạm vi tương ứng |
| Tài liệu người dùng bên ngoài | Theo interface/portal và quyền Unix phù hợp |

Không dùng SNAP_USER_COMMON làm lời hứa backup hoặc khôi phục mọi dữ liệu của ứng dụng. Các thư mục có vòng đời riêng, còn ứng dụng có thể lưu dữ liệu ngoài đó.

Nếu lỗi ghi vào payload, kết nối home hoặc chmod một file trong ảnh SquashFS không phải giải pháp. Sửa ứng dụng/cấu hình để dùng nơi ghi phù hợp theo thiết kế.

Dữ liệu ứng dụng tạo được ở một vị trí không tự chứng minh nó có quyền ghi mọi nơi cùng filesystem. Cần đánh giá từng tài nguyên và loại thao tác.


## 11. Kiểm tra cấu hình hiện hành trước thử quyền

### 11.1. Nền tảng và chế độ cài

```bash
snap version
snap debug confinement
snap list
```

Đọc nền tảng trước. Nếu báo confinement partial hoặc lỗi tích hợp, ghi nhận môi trường khác giả định. Không dùng kết quả của một nền không thực thi đầy đủ để kết luận strict trên Ubuntu chuẩn cho phép một thao tác.

Với snap đã xác định:

```text
snap info --verbose ten-snap
snap list ten-snap
snap connections ten-snap
```

Đọc cả metadata confinement và trạng thái cài thực, gồm dấu classic/devmode trong Notes nếu có. Một artifact khai báo strict nhưng đang chạy theo chế độ phát triển không phải ca kiểm chứng strict thông thường.

### 11.2. Chọn command đúng

Nếu snap cung cấp nhiều command, xác định command đang lỗi từ snap info và cách ứng dụng được khởi chạy. Một shell kiểm tra dưới profile của command A không tự chứng minh quyền của command B.

Dùng snap run để gọi đúng command theo tên. Không chạy trực tiếp executable sâu dưới /snap để bỏ qua đường khởi chạy rồi so kết quả như thể cùng ngữ cảnh.

### 11.3. Ghi baseline đủ dùng

Ghi tên snap, revision, version, tracking, command, mode và connections ở thời điểm thử. Sau đó giữ đúng UID, đường dẫn, thao tác read/write và phương thức truy cập.

Nếu auto-refresh làm revision thay đổi giữa chừng, chia timeline thành hai ca. Không gán mọi khác biệt cho một interface nếu đồng thời artifact hoặc cấu hình khác đã đổi.

## 12. Phòng thực hành với dữ liệu giả

### 12.1. Mục tiêu và giới hạn

Ca thử quan sát:

1. Host đọc được marker do cùng người dùng tạo.
2. Strict snap ghi/đọc được một file thử trong vùng dữ liệu riêng.
3. Truy cập trực tiếp marker trong thư mục ẩn ngoài vùng dữ liệu snap bị kiểm soát.
4. Có thể liên hệ lỗi với mode, profile và log khi log được lưu.

Không đọc .ssh, browser profile, credential hoặc tài liệu thật. Không làm thao tác ghi ngoài vùng thử của snap.

Dùng một VM Ubuntu có nền confinement đầy đủ. hello-world phải chưa cài và chưa có dữ liệu cùng tên cần giữ. Nếu đã có, dùng VM khác hoặc chỉ đọc phần phân tích; không gỡ ứng dụng cũ để tạo nền sạch.

### 12.2. Preflight

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường cho ca thử.\n' >&2
    exit 1
fi

if ! command -v snap >/dev/null ||
   ! snap list >/dev/null; then
    printf 'STOP: chưa xác nhận được snap CLI/daemon hoạt động.\n' >&2
    exit 1
fi

if snap list hello-world >/dev/null 2>&1; then
    printf 'STOP: hello-world đã cài từ trước.\n' >&2
    exit 1
fi

for path in \
    "$HOME/snap/hello-world" \
    /var/snap/hello-world \
    /snap/hello-world
do
    if sudo test -e "$path" || sudo test -L "$path"; then
        printf 'STOP: có dữ liệu/đường dẫn cùng tên: %s\n' "$path" >&2
        exit 1
    fi
done

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS. Đọc thêm snap changes để không bắt đầu khi có một change liên quan đang lỗi/chạy chưa hiểu.

```bash
snap debug confinement
snap changes
snap info --verbose hello-world
```

Nếu nền không đầy đủ, không thực hiện phép kết luận từ chối như ca chuẩn. Với thông tin Store, xác nhận đúng [hello-world mẫu](https://snapcraft.io/hello-world), publisher dự định và một bản stable phù hợp.

Không dùng --classic, --devmode hoặc --dangerous. Nếu yêu cầu hiện tại khác mô hình bài, dừng để xác minh thay vì thêm cờ.

### 12.3. Tạo marker host trong một thư mục ẩn mới

```bash
lab_rights_dir=$(mktemp -d "$HOME/.lab-snap-rights.XXXXXX")
```

Chỉ tiếp tục sau khi lệnh thành công và biến là đường dẫn mới đúng trong home. Sau đó:

```bash
printf '%s\n' 'Dữ liệu giả của bài quyền Snap.' \
    > "$lab_rights_dir/host-marker.txt"

chmod 0700 "$lab_rights_dir"
chmod 0600 "$lab_rights_dir/host-marker.txt"

printf 'Marker host: %s\n' "$lab_rights_dir/host-marker.txt"
id
stat -c 'uid=%u mode=%a path=%n' \
    "$lab_rights_dir" "$lab_rights_dir/host-marker.txt"

cat "$lab_rights_dir/host-marker.txt"
```

Host đọc được file bằng tài khoản thường. Thư mục/file chỉ chứa marker không bí mật, còn mode giữ riêng cho người dùng.

Tên thư mục bắt đầu bằng dấu chấm để tạo một ca truy cập trực tiếp ngoài vùng dữ liệu snap, không phải để cất dữ liệu thật khỏi mọi ứng dụng. Thư mục ẩn không tự là cơ chế bảo mật ở shell host.

### 12.4. Lưu nền rồi cài snap mẫu

```bash
snap version > "$lab_rights_dir/snap-version.txt"
snap list --all > "$lab_rights_dir/snaps.before.txt"
snap saved > "$lab_rights_dir/snapshots.before.txt"

sudo snap install hello-world --channel=latest/stable
```

Đọc output; lệnh có thể lấy thêm base/prerequisite. Nếu cài lỗi, đọc change/task thay vì đi tiếp giả định snap sẵn sàng.

```bash
snap list hello-world
snap info --verbose hello-world
snap connections hello-world

snap connections hello-world > "$lab_rights_dir/connections.txt"
```

Xác nhận không classic/devmode và không có kết nối đặc biệt nhắm vào marker vừa tạo. Bài không connect thêm plug nào để mở quyền.

Các kết nối có thể khác giữa revision. Ghi dữ liệu thật, không bắt output phải có một dòng home cố định.

## 13. Đối chiếu từ trong môi trường strict snap

### 13.1. Mở shell đúng command

Ở shell host, ghi mốc và in đường dẫn marker để dùng trong shell tiếp theo:

```bash
lab_rights_since=$(date --iso-8601=seconds)
printf 'Dùng đúng đường dẫn này trong snap shell: %s\n' \
    "$lab_rights_dir/host-marker.txt"

cd -- "$HOME"
snap run --shell hello-world
```

Các biến shell cục bộ như lab_rights_dir không được mặc định tồn tại trong snap shell. Không gõ lại đường dẫn bằng ~ hoặc $HOME bên trong rồi coi đó chắc chắn là cùng đường dẫn host.

### 13.2. Nhận diện môi trường

Trong shell của snap:

```bash
id -u
printf 'name=%s revision=%s\n' "$SNAP_NAME" "$SNAP_REVISION"
printf 'payload=%s\n' "$SNAP"
printf 'user-common=%s\n' "$SNAP_USER_COMMON"
cat /proc/self/attr/current
```

Kết quả profile trên nền AppArmor phù hợp thường thể hiện ngữ cảnh của snap/command. Nếu file không đọc được, lệnh thiếu hoặc output khác, ghi nguyên kết quả; không coi đó tự động là một lần chứng minh profile đã được thực thi.

Không dump toàn bộ env. Các biến chọn lọc đã đủ cho câu hỏi của bài và tránh đưa thông tin phiên không cần thiết vào ghi chép.

### 13.3. Ghi dữ liệu trong vùng riêng

Vẫn trong shell snap:

```bash
if [ -z "${SNAP_USER_COMMON:-}" ]; then
    printf 'STOP: không có SNAP_USER_COMMON như giả định.\n' >&2
else
    mkdir -p "$SNAP_USER_COMMON"
    lab_snap_file="$SNAP_USER_COMMON/lab-rights-demo.txt"

    if [ -e "$lab_snap_file" ] || [ -L "$lab_snap_file" ]; then
        printf 'STOP: file thử đã tồn tại, không ghi đè.\n' >&2
    else
        printf '%s\n' 'Dữ liệu giả trong vùng riêng của snap.' \
            > "$lab_snap_file" &&
        cat "$lab_snap_file"
    fi
fi
```

Kỳ vọng tạo và đọc lại marker trong vùng riêng. Không cần quyền home rộng cho việc ghi vào dữ liệu riêng được thiết kế của snap.

Nếu bước này lỗi, lưu nguyên thông báo và dừng suy luận “confinement hoạt động đúng theo cả bài”. Phải xác định nó là lỗi môi trường, thư mục, quyền hay công cụ.

### 13.4. Đọc trực tiếp marker host

Vẫn trong shell snap, nhập đúng đường dẫn tuyệt đối vừa in ở host:

```bash
printf 'Nhập đường dẫn tuyệt đối tới host-marker.txt của bài: '
IFS= read -r lab_host_marker

if cat "$lab_host_marker"; then
    printf 'Đọc được: cần kiểm tra lại ngữ cảnh và chính sách trước kết luận.\n'
else
    printf 'Lần đọc không thành công; đối chiếu lỗi và bằng chứng host.\n'
fi
```

Chỉ dùng marker giả của bài, không thay bằng file riêng. Nhập đường dẫn như văn bản, không thêm dấu nháy, không dùng ~ hoặc biểu thức shell.

Trên nền strict đầy đủ của ca đã mô tả, một marker mới dưới thư mục ẩn không được cấp quyền trực tiếp thường bị từ chối. Đây là điều cần quan sát và giải thích, không phải yêu cầu phải làm mọi lỗi biến thành một dòng Permission denied.

Các kết quả phải phân loại:

| Kết quả | Cách đọc |
| --- | --- |
| Permission denied và đường dẫn đúng | Có truy cập bị chặn; tìm profile/log và đối chiếu quyền Unix |
| No such file or directory | Kiểm đường dẫn/namespace; chưa đủ để khẳng định AppArmor từ chối |
| cat không có hoặc không chạy | Lỗi công cụ/thực thi, chưa phải phép thử đọc marker |
| Đọc thành công ngoài dự tính | Kiểm mode, support, profile, đường dẫn, revision và quyền đã cấp |
| File own-common đọc được | Chứng minh vùng đó dùng được trong lần thử, không chứng minh quyền rộng tới host |

Không thay mode file, thêm sudo hoặc kết nối interface để ép kết quả. Giữ bằng chứng gốc.

Thoát shell snap:

```bash
exit
```

## 14. Liên hệ lỗi với log và lớp quyền

### 14.1. Xác nhận marker vẫn đọc được trên host

Trở lại shell host ban đầu:

```bash
id -u
cat "$lab_rights_dir/host-marker.txt"
stat -c 'uid=%u mode=%a path=%n' \
    "$lab_rights_dir" "$lab_rights_dir/host-marker.txt"
```

Nếu host cũng không đọc được, chưa thể nói khác biệt do confinement. Phải xác minh dữ kiện nền trước.

Một ca có giá trị là cùng UID, cùng đường dẫn tuyệt đối, cùng thao tác đọc nhưng khác ngữ cảnh profile/môi trường. Không so hai UID hoặc hai file rồi gán mọi khác biệt cho Snap.

### 14.2. Đọc denial trong khoảng thời gian thử

```bash
sudo journalctl -k --since "$lab_rights_since" --no-pager |
    grep -F 'apparmor="DENIED"' |
    grep -F 'profile="snap.hello-world.'
```

Chỉ xem những dòng liên quan ca thử. Kênh audit/kernel log và cách lưu có thể khác môi trường; lệnh không có dòng khớp có thể trả khác 0, không đồng nghĩa chính sách đã cho phép.

Các field thường hữu ích:

| Field | Ý nghĩa khi liên hệ ca |
| --- | --- |
| profile | Profile của command bị kiểm soát |
| operation | Thao tác đã bị từ chối |
| name | Đường dẫn/tài nguyên trong sự kiện |
| requested_mask/denied_mask | Loại truy cập được yêu cầu/bị chặn |
| pid, comm, timestamp | Giúp nối sự kiện với lần thực thi |
| fsuid, owner liên quan | Dữ kiện bổ sung về danh tính/quyền |

Một AppArmor DENIED đúng profile, đúng đường dẫn và đúng thời điểm là bằng chứng mạnh hơn chỉ một chuỗi lỗi chung. Tuy vậy, một sự kiện khác không được đem gán cho marker của bài.

Tài liệu [Debug snaps](https://snapcraft.io/docs/how-to-guides/snap-development/debug-snaps/) giải thích kiểu log AppArmor/seccomp. Bài chỉ đọc log, không sửa policy hoặc thay sysctl để tăng lượng log.

### 14.3. Không có denial thì điều tra thêm

Không thấy dòng AppArmor có thể do:

- Lệnh đã thất bại ở lớp khác trước đó.
- Chọn sai khoảng thời gian hoặc profile.
- Logging/rate limit/quyền đọc không đưa sự kiện vào nguồn đang xem.
- Ca thử không diễn ra trong mode/nền như giả định.
- Thao tác đó không bị AppArmor từ chối.

Đọc bằng chứng đầy đủ, không kết luận “chắc chắn lỗi ứng dụng” hoặc “chắc chắn không có confinement” chỉ từ một truy vấn rỗng.

Seccomp liên quan syscall và cách lỗi có thể khác lỗi đường dẫn. Không giải một seccomp event bằng chmod file.

## 15. Kết thúc ca thử

Sau khi ghi bằng chứng, bảo đảm đã thoát shell snap và gỡ đúng snap do bài cài mới:

```bash
sudo snap remove hello-world
snap list hello-world
snap saved
snap changes
```

Theo cơ chế mặc định của Ubuntu, remove có thể tạo snapshot dữ liệu. Không dùng --purge, không xóa snapshot cũ và không forget hàng loạt.

Nếu list báo không còn hello-world, mã trả về khác 0 có thể là kết quả dự kiến. Đọc change remove để xác nhận thao tác hoàn tất.

Giữ thư mục ẩn mới, marker và ghi chép ở home để xem lại. Chúng không có dữ liệu thật; bài không yêu cầu lệnh xóa đệ quy hoặc thay quyền home.

Base/prerequisite có thể còn. Không tự gỡ chúng chỉ vì không phải tên ứng dụng chính. Muốn quay lại đúng ảnh trước bài dùng snapshot VM đã chuẩn bị.

Nếu hello-world có sẵn từ trước, nhánh cài/gỡ phải được bỏ qua theo preflight, không dùng remove trong phần kết thúc.

## 16. Khi thật sự cần cấp thêm quyền

### 16.1. Quy trình theo một nhu cầu cụ thể

Giả sử một ứng dụng đọc tài liệu không mở được file trên ổ ngoài. Trước khi connect removable-media:

1. Xác định file, đường dẫn mount và thao tác cần: đọc hay ghi.
2. Kiểm tra ứng dụng nào và command nào đang xử lý.
3. Đọc mode cài, revision và connections.
4. Kiểm tra host có đọc được bằng cùng tài khoản không.
5. Xác định ứng dụng có hỗ trợ portal chọn file phù hợp không.
6. Nếu cần interface, xác nhận plug đã được khai báo và hiểu phạm vi.
7. Ghi trạng thái trước, thay đúng kết nối rồi mở một lần chạy mới để thử lại.
8. Xác minh chức năng và quyền cuối, hoàn tác nếu không còn cần.

Không cấp quyền sửa hệ thống cho một ứng dụng chỉ cần đọc một tài liệu. Một interface rộng hơn mục tiêu có thể không phải phương án thích hợp.

### 16.2. Hoàn tác chính sách không xóa tri thức đã có

Disconnect ngừng quyền kết nối theo cơ chế tương ứng. Nó không xóa bản sao dữ liệu đã đọc, không thu hồi một tài liệu ứng dụng đã gửi ra ngoài và không thay backup/retention.

Để kiểm tra thay đổi, nên đóng các tiến trình thử rồi khởi chạy lại theo hướng dẫn ứng dụng. Đừng suy một handle đang mở hoặc cache cũ là phép kiểm tra đầy đủ cho policy mới.

### 16.3. Khi không có plug phù hợp

Người dùng không thể tự thêm một plug bằng cách gọi connect tên bất kỳ. Hướng xử lý có thể là:

- Dùng vùng dữ liệu hoặc portal được ứng dụng hỗ trợ.
- Cấu hình đường dẫn theo tài liệu.
- Báo nhà đóng gói với bằng chứng thao tác bị chặn.
- Chọn bản phát hành/định dạng được hỗ trợ cho nhu cầu đó.

Không sửa /snap/.../meta/snap.yaml hoặc profile sinh tự động để tạo một thay đổi cục bộ không được quản lý trong vận hành thường ngày.

## 17. Các ca chẩn đoán thường gặp

| Hiện tượng | Điều cần tách | Hướng kiểm tra |
| --- | --- | --- |
| Host đọc được file, strict app không đọc | DAC đã đủ nhưng confinement/path có thể khác | Cùng UID/path, connections, profile/log |
| Classic app không ghi được file root sở hữu | Classic không tự có UID 0 | Mode, owner, ACL, mount |
| Kết nối home mà không đọc được .config | Home không bao trùm mọi đường dẫn ẩn | Metadata và personal-files/portal nếu phù hợp |
| Symlink trong home trỏ tới /mnt vẫn lỗi | Symlink không bỏ qua kiểm soát đích | Đường dẫn đích và interface |
| USB đã xuất hiện trong GUI nhưng app không thấy | Mount, DAC, interface và portal khác nhau | Mountpoint thật, phương thức mở file |
| File chooser mở được, CLI path trực tiếp lỗi | Portal môi giới quyền theo một luồng khác | Cách ứng dụng nhận file và path được cấp |
| Ghi vào /snap thất bại | Payload read-only | Chọn vùng dữ liệu ghi được theo ứng dụng |
| Cài bằng sudo nhưng chạy thường thiếu quyền | Quyền install khác runtime | UID của command và tài nguyên |
| Thêm --classic vào strict không giải lỗi | Cờ không đóng gói lại snap | Mode thực và cơ chế quyền phù hợp |
| Lỗi chỉ có trên container/WSL | Tích hợp nền có thể khác VM Ubuntu | snap debug confinement và môi trường |
| AppArmor denial trỏ command khác | Bằng chứng không thuộc thao tác đang xét | PID/profile/time/command |
| “Permission denied” không có log khớp | Có thể do lớp khác hoặc log chưa đủ | Thu hẹp từng điều kiện, không đoán một nguyên nhân |

Một permission grant không sửa được mật khẩu dịch vụ sai, driver lỗi hoặc server không đáp ứng. Tương tự, một kết nối network tồn tại chưa chứng minh DNS và API bên ngoài đang hoạt động.

## 18. Đánh giá classic trước khi triển khai

Một quyết định dùng classic có thể hợp lý khi nhu cầu ứng dụng và bản đóng gói yêu cầu mô hình đó. Cần ghi vì sao quyền host rộng là cần thiết và dùng danh tính nào để chạy.

Ví dụ giả định: công cụ phát triển cần làm việc với nhiều toolchain và cây dự án host. Câu hỏi không chỉ là “có classic không” mà còn:

- Nguồn tool được tin và cập nhật thế nào?
- Có cần chạy bằng root không, hay tài khoản thường đã đủ?
- Nó đọc được những credential/project nào trong tài khoản đó?
- Có thể dùng tài khoản/VM chuyên cho tác vụ để giới hạn dữ liệu tiếp cận không?
- Quy trình cập nhật và phục hồi có được kiểm tra không?

Không chuyển một ứng dụng từ strict sang một artifact classic khác chỉ để che lỗi đường dẫn chưa rõ. So sánh đúng nhà phát hành, chức năng, dữ liệu và vòng đời.

Với strict, cũng phải đánh giá những quyền đã kết nối. Một nhãn strict cùng nhiều interface mạnh không nên được diễn giải như một ứng dụng chỉ đọc được thư mục riêng.

## 19. Bài tập tự kiểm tra

### 19.1. Câu hỏi

1. File do cùng UID sở hữu và đọc được từ shell host có chắc đọc trực tiếp được từ strict snap không?
2. Một classic snap chạy bằng người dùng thường có tự ghi được mọi file của root không?
3. sudo snap install có nghĩa ứng dụng luôn chạy bằng root không?
4. Chạy một strict command bằng sudo có tự tắt AppArmor profile không?
5. home interface có mặc định cho mọi tệp ẩn trong home không?
6. Có thể snap connect một tên plug mà package không khai báo để thêm quyền mới không?
7. Cột Notes là - nhưng Slot là :home: kết nối home có chắc bị ngắt không?
8. App mở được file qua portal có chứng minh direct access tới mọi file cùng thư mục được cho phép không?
9. --dangerous có đồng nghĩa classic confinement không?
10. Devmode có phù hợp làm kết quả chứng minh strict đang chặn quyền không?
11. Disconnect một interface có xóa được dữ liệu ứng dụng đã đọc và sao chép trước đó không?
12. Một dòng AppArmor DENIED đúng tên snap nhưng khác command/thời điểm có đủ để giải thích ca hiện tại không?

### 19.2. Gợi ý đối chiếu

1. Không. Còn chính sách và môi trường thực thi cần đáp ứng.
2. Không. Classic không tự đổi UID; quyền Unix vẫn có tác dụng.
3. Không. Đó là quyền quản trị giao dịch cài, khác danh tính runtime.
4. Không. Root process có thể vẫn nằm trong strict profile.
5. Không. Cần xem phạm vi cụ thể; file ẩn có cơ chế khác nếu được hỗ trợ.
6. Không. Plug và phạm vi phải có trong thiết kế/metadata tương ứng.
7. Không. Đọc Slot; dấu - ở Notes không có ý nghĩa giống dấu - ở Slot.
8. Không. Portal là luồng cấp quyền môi giới theo lựa chọn/phạm vi tương ứng.
9. Không. Nó liên quan xác thực file cục bộ, khác mô hình quyền.
10. Không. Nền/chế độ đó đã khác điều kiện cần kiểm.
11. Không. Thu hồi kết nối không thu hồi dữ liệu đã được sao chép.
12. Không. Phải liên hệ profile, thao tác, tài nguyên và timeline.

### 19.3. Bài tập chọn bước xử lý

Các ca độc lập:

| Ca | Dữ kiện | Bước hợp lý tiếp theo |
| --- | --- | --- |
| A | Strict editor đọc Documents nhưng không đọc đường dẫn .config của ứng dụng khác | Xác minh nhu cầu và cơ chế đường dẫn cụ thể/portal, không mở quyền toàn home |
| B | Classic tool không ghi file root sở hữu, host user cũng không ghi được | Kiểm quyền Unix và mục tiêu tác vụ |
| C | Strict media app không mở file /mnt, plug liên quan chưa nối | Xác minh phạm vi, cân nhắc portal hoặc kết nối có ghi baseline |
| D | App lỗi do ghi vào payload /snap | Chọn/cấu hình vùng dữ liệu ghi được |
| E | Cùng thao tác đọc marker giả, host thành công, snap bị denial đúng profile | Ghi nhận bằng chứng confinement ở ca thử, không nới quyền chỉ để làm xanh |

Hãy giải thích vì sao chmod 777, sudo hoặc --classic không phải một câu trả lời chung cho cả năm ca.

Tự đối chiếu: các ca nằm ở những lớp khác nhau. A/C cần cơ chế truy cập phù hợp; B thuộc điều kiện host theo dữ kiện; D là thiết kế vùng dữ liệu; E là hành vi giới hạn đã chủ đích quan sát. Cần xử lý theo mục tiêu, không đổi mọi chính sách cùng lúc.

## 20. Tiêu chí hoàn thành

Bạn hoàn thành khi đọc được mode hiện hành, command/profile và các kết nối, đồng thời giải thích được quyền Unix vẫn có vai trò trong strict/classic.

Trong ca thử, cần có marker host không bí mật, bằng chứng đọc ở host, ghi/đọc vùng dữ liệu riêng của snap và kết quả truy cập trực tiếp được phân loại đúng. Nếu có log phù hợp, liên hệ bằng đường dẫn, profile và timestamp; nếu không có, nêu giới hạn bằng chứng.

Kết thúc chỉ gỡ snap mẫu đã cài mới và giữ dữ liệu thử/ghi chép theo phạm vi bài. Với ứng dụng thật, mọi quyền bổ sung cần phục vụ một nhu cầu rõ, có kiểm tra trước/sau và có cách hoàn tác được hiểu.
