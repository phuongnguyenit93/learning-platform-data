# Chạy dịch vụ theo người dùng và quản lý phiên user systemd

## 1. Mục tiêu và môi trường

Trong chương Dịch vụ systemd của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn vận hành dịch vụ thuộc tài khoản người dùng trên Ubuntu. Đây là phần quản trị Linux ở mức phiên và tài khoản: chọn đúng manager, đặt unit đúng vị trí, kiểm soát môi trường chạy và chẩn đoán vòng đời khi đăng nhập hoặc đăng xuất.

Sau bài học, bạn có thể:

- Phân biệt system service chạy với User= và service do systemd --user quản lý.
- Tạo, kiểm tra, start, stop và enable một user service.
- Giải thích quan hệ giữa UID, phiên đăng nhập, user manager, user bus và runtime directory.
- Quyết định khi nào cần linger, khi nào cần tích hợp phiên đồ họa.
- Tìm nguyên nhân của lỗi không kết nối được user manager, không tìm thấy unit hoặc thiếu môi trường.

Thực hành trên máy ảo Ubuntu có systemd làm PID 1, dùng một tài khoản thường đã đăng nhập qua desktop, console hoặc SSH có thiết lập phiên phù hợp. Các lệnh dùng Bash. Không thực hành từ shell root hoặc từ một lần sudo su sang tài khoản khác rồi mặc định coi đó là phiên đăng nhập đầy đủ.

Bài dùng các khả năng phổ biến của systemd trên Ubuntu LTS, không yêu cầu bản systemd latest. Xem phiên bản thực cài bằng systemctl --version; đối chiếu man trên máy nếu tùy chọn khác tài liệu trực tuyến.

## 2. Hai manager có hai phạm vi quản lý

### 2.1. System manager và user manager

System manager là systemd PID 1, quản lý các dịch vụ của hệ thống. Tài khoản thường có thể có một user manager riêng, chạy ở chế độ systemd --user và quản lý tập unit của tài khoản đó.

```text
systemd PID 1
├─ các system service
└─ user-<UID>.slice
   ├─ user@<UID>.service
   │  └─ systemd --user
   │     └─ các user unit của UID đó
   └─ các session scope của cùng UID
```

Sơ đồ lược bỏ các slice trung gian. user@1000.service là system unit dùng khởi chạy manager cho UID 1000; nó không phải tên một user service của ứng dụng. Cấu trúc này được mô tả trong [user@.service](https://www.freedesktop.org/software/systemd/man/latest/user@.service.html).

| Đặc điểm | System service với User= | User service |
| --- | --- | --- |
| Manager nhận lệnh | System manager | Manager của tài khoản gọi lệnh |
| Lệnh thường dùng | systemctl hoặc sudo systemctl | systemctl --user |
| Vị trí quản trị điển hình | /etc/systemd/system | ~/.config/systemd/user |
| Danh tính tiến trình | Do cấu hình User= của system unit quy định | Tài khoản đang chạy user manager |
| Ai sửa định nghĩa cục bộ | Quản trị viên theo quyền file | Người dùng sở hữu file trong home |
| Khởi động theo | Target/dependency của hệ thống | Target/dependency của user manager |
| Quyền quản trị hệ thống | Có thể được manager đặc quyền thiết lập | Không tự có quyền root |

Một system service ghi User=an vẫn do PID 1 quản lý. Chuyển file sang thư mục user và thêm --user là thay đổi phạm vi quản lý, không chỉ thay cú pháp lệnh.

User service của tài khoản thường không phải cơ chế để đổi thành người dùng khác hoặc nâng quyền. Trong unit thực hành, không đặt User=root, Group=root hay sudo trong ExecStart. Quy tắc danh tính được trình bày trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

### 2.2. Cùng tên không có nghĩa cùng unit

Có thể tồn tại đồng thời hai unit tên my-worker.service, một trong system manager và một trong user manager. Mỗi unit có trạng thái, cấu hình và dependency riêng.

```bash
systemctl status my-worker.service
systemctl --user status my-worker.service
```

Hai lệnh này hỏi hai manager khác nhau. Khi xử lý sự cố, luôn ghi cả tên unit và phạm vi. Nếu một lệnh báo not-found, trước hết kiểm tra đang hỏi đúng manager hay chưa.

sudo systemctl --user thường chuyển ngữ cảnh người gọi sang root hoặc khiến môi trường kết nối không còn đúng. Nó không có nghĩa là “dùng quyền cao hơn để sửa user manager đang đăng nhập”. Với unit của chính mình, dùng systemctl --user trực tiếp.

## 3. Một user manager không đồng nghĩa một terminal

### 3.1. Quan hệ với các phiên đăng nhập

Một UID có thể có desktop, hai phiên SSH và một console cùng lúc. Trong mô hình thông thường, các phiên này dùng chung user manager của UID đó. Không có một bản sao dịch vụ riêng cho từng cửa sổ terminal.

Khi mở terminal thứ hai và start cùng một service đã active, bạn đang thao tác trên cùng unit. Khi đóng một terminal, desktop hoặc phiên SSH khác có thể vẫn duy trì sự hiện diện của người dùng.

pam_systemd phối hợp với logind để đăng ký phiên và chuẩn bị tài nguyên phiên. Nền tảng của việc đăng ký và runtime directory được mô tả trong [pam_systemd](https://www.freedesktop.org/software/systemd/man/latest/pam_systemd.html).

Phân biệt các hành động:

| Hành động | Điều có thể kết luận |
| --- | --- |
| Đóng một cửa sổ terminal | Shell đó kết thúc; chưa chắc phiên đăng nhập đã kết thúc |
| Khóa màn hình | Phiên đồ họa thường vẫn tồn tại |
| Ngắt một phiên SSH | Chưa chắc đó là phiên cuối của UID |
| Đăng xuất phiên cuối | Vòng đời manager còn phụ thuộc linger và chính sách logind |
| Dừng một user service | Chỉ yêu cầu dừng unit đó, không đồng nghĩa kết thúc toàn bộ user manager |

Không dùng việc một tiến trình còn sống ngay sau đóng terminal để kết luận linger đang bật. Hãy đọc trạng thái người dùng và các phiên còn lại.

### 3.2. Quan sát ba lớp

Chạy dưới tài khoản thường đang thực hành:

```bash
id
loginctl list-sessions
loginctl show-user "$(id -u)" \
    -p Name -p State -p Sessions -p Linger -p RuntimePath

systemctl status "user@$(id -u).service" --no-pager
systemctl --user list-units --type=service --no-pager
```

Lệnh status user@... hỏi system manager về manager của tài khoản. Lệnh list-units có --user hỏi manager đó về các service bên trong.

Tùy môi trường và chính sách đọc thông tin, một số trường có thể rỗng hoặc không truy cập được. Không suy từ một trường trống rằng toàn bộ phiên không tồn tại; đối chiếu cả danh sách phiên, manager và lỗi kết nối.

Nếu cần xem phiên cụ thể, lấy ID từ loginctl list-sessions rồi dùng loginctl show-session ID. Không đoán ID phiên bằng UID: chúng là hai định danh khác nhau.

## 4. Runtime directory và user bus

### 4.1. XDG_RUNTIME_DIR dùng cho tài nguyên tạm

Trên Ubuntu thông thường, XDG_RUNTIME_DIR trỏ tới /run/user/<UID>. Đây là nơi chứa socket và dữ liệu runtime riêng của người dùng, không phải nơi lưu cấu hình lâu dài.

```bash
printf 'uid=%s\n' "$(id -u)"
printf 'runtime=%s\n' "${XDG_RUNTIME_DIR:-<chưa được đặt>}"

if [ -n "${XDG_RUNTIME_DIR:-}" ]; then
    stat -c 'owner_uid=%u mode=%a path=%n' "$XDG_RUNTIME_DIR"
fi
```

Runtime directory cần thuộc đúng tài khoản và có quyền truy cập riêng phù hợp, thường là mode 0700. Không tự tạo một thư mục thay thế với chmod 777 để làm mất thông báo lỗi kết nối.

Dữ liệu cần còn sau logout hoặc reboot phải đặt ở vị trí lưu bền phù hợp trong home, không đặt dưới /run/user. Runtime directory có thể bị dọn khi vòng đời người dùng kết thúc.

### 4.2. User bus và lỗi kết nối

User bus thường có socket tại $XDG_RUNTIME_DIR/bus. Nó khác system bus của máy. Môi trường phiên, manager và bus phải thuộc cùng UID.

Phép kiểm tra thiết thực nhất cho bài này là hỏi manager:

```bash
systemctl --user list-units --no-pager
```

Nếu báo “Failed to connect to bus” hoặc lỗi tương đương, chưa thể kết luận unit bị sai. Những khả năng cần phân biệt gồm:

- Shell không nằm trong môi trường đăng nhập phù hợp, chẳng hạn chỉ đổi UID bằng sudo -u.
- User manager hoặc bus chưa chạy, hay đã kết thúc.
- XDG_RUNTIME_DIR hoặc địa chỉ bus còn giá trị của tài khoản khác.
- Môi trường thực hành không có systemd user manager như giả định.

Không sao chép socket của người khác, đổi owner /run/user của UID khác hoặc thêm bừa DBUS_SESSION_BUS_ADDRESS để ép lệnh chạy. Một địa chỉ được export không tự tạo manager, không đăng ký phiên và không cấp quyền truy cập bus.

## 5. Đặt và nạp user unit đúng chỗ

### 5.1. Các vị trí thường gặp

| Vị trí | Ý nghĩa thường gặp |
| --- | --- |
| ~/.config/systemd/user/ | Unit và override riêng, lưu bền của người dùng |
| /etc/systemd/user/ | Định nghĩa hoặc cấu hình user unit do quản trị viên cung cấp |
| /usr/lib/systemd/user/ | User unit do gói phần mềm cung cấp |
| $XDG_RUNTIME_DIR/systemd/user/ | Định nghĩa runtime, không nên coi là lưu bền |

Đây là các vị trí điển hình, không phải toàn bộ thứ tự tìm kiếm. XDG_CONFIG_HOME, XDG_DATA_HOME và cấu hình phân phối có thể làm đường dẫn khác đi. Xem trên máy:

```bash
systemd-analyze --user unit-paths
```

File trong /etc/systemd/user không tự trở thành system service. Vị trí này cung cấp user unit cho nhiều người dùng; chuyện có được enable, được kéo vào target và manager có đang chạy là các câu hỏi riêng. Đường dẫn và thứ tự ưu tiên được mô tả tại [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

### 5.2. Nạp định nghĩa không đồng nghĩa chạy lại tiến trình

Sau khi tự sửa file unit:

```bash
systemctl --user daemon-reload
```

Lệnh áp dụng cho manager của người gọi. Nó không phải systemctl daemon-reload của PID 1, cũng không yêu cầu chương trình đang chạy đọc lại mọi tham số.

Nếu thay ExecStart, WorkingDirectory hoặc môi trường khởi tạo, cần lần khởi chạy mới để tiến trình nhận chúng. Với ứng dụng đang phục vụ thật, xác định tác động trước khi restart.

Dùng các lệnh sau để đọc unit hiệu lực:

```bash
systemctl --user cat my-worker.service
systemctl --user show my-worker.service \
    -p FragmentPath -p DropInPaths -p LoadState
```

Tên my-worker.service là chỗ giữ chỗ. Không sao chép thao tác restart vào một unit chưa xác nhận.

## 6. Môi trường service không phải môi trường shell tương tác

### 6.1. Không dựa vào .bashrc

User manager có môi trường riêng. Service mới nhận môi trường do manager và unit thiết lập; nó không tự đọc .bashrc của terminal đang gõ lệnh.

Những lỗi điển hình:

- Chương trình chạy được khi gõ tên trong terminal nhưng service không tìm thấy executable.
- PATH chỉ có trong cấu hình shell hoặc công cụ quản lý phiên bản.
- Chương trình dùng đường dẫn tương đối và chạy sai thư mục làm việc.
- Biến của desktop chưa tồn tại lúc manager chạy từ boot bằng linger.
- Ứng dụng đợi nhập mật khẩu qua terminal trong khi service không có tương tác đó.

Ưu tiên executable có đường dẫn rõ, WorkingDirectory rõ và cấu hình môi trường tối thiểu. Không dùng một login shell dài trong ExecStart chỉ để che việc chưa xác định được môi trường cần thiết.

### 6.2. Specifier và đường dẫn

Trong user unit:

| Specifier | Ý nghĩa cần nhớ |
| --- | --- |
| %h | Home của tài khoản chạy manager |
| %u | Tên tài khoản chạy manager |
| %U | UID của tài khoản chạy manager |
| %t | Gốc runtime directory của manager |

Ví dụ:

```ini
[Service]
WorkingDirectory=%h
ExecStart="%h/.local/libexec/my-worker"
```

Dấu nháy ở đường dẫn ExecStart giúp diễn đạt một đối số executable. Không hiểu ExecStart như một dòng shell có sẵn xử lý ~, pipeline, chuyển hướng và command substitution. Nếu cần shell thì phải gọi shell có chủ đích, đồng thời chịu trách nhiệm về quoting và tín hiệu.

%h được tính theo tài khoản của manager. Với system manager, thêm User=an không làm %h tự chuyển từ home của root thành home của an. Vì vậy không chuyển ví dụ giữa hai phạm vi một cách máy móc.

### 6.3. Khai báo môi trường có phạm vi

Environment= và EnvironmentFile= giúp unit khai báo nhu cầu thay vì phụ thuộc terminal. EnvironmentFile là file gán biến theo cú pháp của systemd, không phải script để chạy; không trông chờ source, lệnh shell hoặc phép mở rộng biến như trong Bash.

Thay giá trị trong file môi trường sẽ ảnh hưởng lần spawn kế tiếp. Chỉ sửa file dữ liệu đó thường không cần daemon-reload; sửa chính directive trong unit thì cần nạp lại định nghĩa.

Tránh ghi secret trong Environment= hoặc đưa toàn bộ môi trường shell vào tài liệu chẩn đoán. Bài thực hành chỉ dùng nhãn không bí mật. Với ứng dụng thật, chọn cơ chế cung cấp credential phù hợp với bản systemd và ứng dụng.

Có thể nhập một vài biến phiên được lựa chọn bằng systemctl --user import-environment TÊN_BIẾN. Đây là thay đổi môi trường dùng chung của manager, không chỉ một terminal; nó không cập nhật môi trường của tiến trình đã chạy. Không gọi import-environment không đối số để nhập mọi biến. Hành vi lệnh này được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 7. Chọn target theo vòng đời cần có

### 7.1. Dịch vụ nền của người dùng

Một user unit muốn được kéo vào khi user manager khởi động thường dùng:

```ini
[Install]
WantedBy=default.target
```

Đây là default.target của user manager. Nó không phải multi-user.target của hệ thống và không khẳng định phiên đồ họa đã sẵn sàng.

Enable tạo liên kết theo [Install]; start chạy ngay; enable --now kết hợp cả hai. Enable không tự tạo user manager ở boot nếu vòng đời tài khoản chưa cho phép điều đó.

Vì manager có thể được dùng chung qua nhiều phiên, đăng nhập thêm không có nghĩa mọi unit enabled được chạy lại từ đầu. Một tác vụ đã hoàn tất trong manager vẫn tồn tại sẽ không tự chạy lại chỉ vì mở thêm terminal.

### 7.2. Dịch vụ gắn với desktop

Ứng dụng cần display, Wayland/X11 hoặc tài nguyên desktop phải tích hợp với môi trường đồ họa đang dùng. graphical-session.target là mốc có ý nghĩa cho vòng đời đó khi desktop hỗ trợ.

PartOf=graphical-session.target có thể dùng để lan truyền hành động dừng từ target tới service, nhưng PartOf không tự kéo service chạy. Cần dependency kích hoạt phù hợp; cũng không thể coi target là cách tự cấp DISPLAY, WAYLAND_DISPLAY hay quyền truy cập màn hình.

Không ép start target đồ họa chỉ để làm lệnh báo active. Mô hình target và tích hợp desktop được mô tả tại [systemd.special](https://www.freedesktop.org/software/systemd/man/latest/systemd.special.html).

## 8. Linger thay đổi vòng đời manager

### 8.1. Enable user unit và enable linger là hai việc

```text
enable unit
    → cho phép target kéo unit vào khi target được kích hoạt

enable linger cho tài khoản
    → cho phép manager được tạo từ boot và duy trì sau logout

start unit
    → yêu cầu chạy unit trong manager hiện tại
```

Khi linger bật, manager có thể hoạt động lúc tài khoản không có phiên đăng nhập. Đây là lựa chọn cho một tác vụ nền thuộc người dùng, không cần desktop, cần tồn tại sau logout.

Linger không tự enable một unit disabled, không sửa một service failed và không bảo đảm mạng, home được mã hóa hoặc credential tương tác đã sẵn sàng. Nó cũng không làm máy tiếp tục chạy khi hệ thống shutdown.

Xem trạng thái trước khi quyết định:

```bash
loginctl show-user "$(id -u)" -p Linger -p State -p Sessions
```

Cơ chế được định nghĩa ở [loginctl](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html).

### 8.2. Không dùng thời điểm logout như đồng hồ chính xác

Nếu không linger, manager thông thường gắn với sự hiện diện của người dùng. Tuy vậy, việc dừng có thể có độ trễ hoặc chính sách khác do logind và phân phối cấu hình. UserStopDelaySec ảnh hưởng thời điểm dừng sau phiên cuối; KillUserProcesses liên quan xử lý tiến trình phiên và không đồng nghĩa hoàn toàn với vòng đời user service.

Vì vậy, cần xem các phiên còn lại và cấu hình hiệu lực thay vì kết luận “logout là mọi PID biến mất ngay”. Tham khảo [logind.conf](https://www.freedesktop.org/software/systemd/man/latest/logind.conf.html).

Không dùng terminate-user, kill-user hoặc dừng user@<UID>.service như bước kiểm tra thường ngày trên tài khoản đang có desktop và công việc. Các thao tác đó có thể tác động cả tài khoản, rộng hơn việc dừng một service.

## 9. Giới hạn quyền và dependency

User service chạy bằng quyền của tài khoản. Nó không tự có quyền sửa Netplan, cài APT, quản lý kernel hoặc ghi vào thư mục root sở hữu. Nếu công việc thực sự thuộc quản trị hệ thống, cân nhắc system service với tài khoản chạy chuyên dụng và cấu hình do quản trị viên quản lý.

Các dependency được giải quyết trong manager đang quản lý unit. After=network-online.target trong user unit không tạo cạnh thứ tự trực tiếp tới network-online.target của PID 1. Cùng tên target không hợp nhất hai đồ thị.

Ngay cả khi có mốc mạng phù hợp, một dịch vụ ở máy khác vẫn có thể chưa sẵn sàng. Ứng dụng cần xử lý kết nối thất bại, retry có nhịp và báo lỗi rõ. Không chép nguyên các dependency của system unit sang user unit rồi coi đã bảo đảm sẵn sàng.

Những giới hạn hoặc sandbox directive đòi quyền đặc biệt còn tùy kernel, delegation và cấu hình hệ thống. Nếu manager không áp dụng được một tùy chọn, đọc lỗi cụ thể và tài liệu bản cài; không kết luận user service có mọi quyền hạn của PID 1.


## 10. Phòng thực hành: một dịch vụ nền thuộc tài khoản hiện tại

### 10.1. Phạm vi và giới hạn

Bài tạo đúng các thành phần:

- Unit: ~/.config/systemd/user/lab-user-session-demo.service.
- Script: ~/.local/libexec/lab-user-session-demo.sh.
- Thư mục cấu hình riêng: ~/.config/lab-user-session-demo/.
- Drop-in của unit, được tạo ở bước thực hành sau.

Script ghi vài dòng vào journal rồi tự kết thúc sau khoảng 120 giây. Unit có RuntimeMaxSec=150s làm giới hạn dự phòng và Restart=no. Vì vậy, bài không tạo daemon chạy vô hạn hoặc vòng lặp restart.

Các lệnh trong bài là hướng dẫn để người học thực hiện trên Ubuntu; chúng không phải kết quả thực thi được bảo đảm từ quá trình biên soạn. Dùng cùng một tài khoản thường trong suốt phòng thực hành.

### 10.2. Preflight: không ghi đè dữ liệu có sẵn

Ví dụ này dùng đường dẫn cấu hình mặc định của Ubuntu. Nếu bạn đã tùy biến XDG_CONFIG_HOME khác ~/.config, cần xác định lại vị trí đúng trước khi làm; không đổi biến chỉ để qua kiểm tra.

```bash
bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: hãy dùng tài khoản thường đã đăng nhập.\n' >&2
    exit 1
fi

account_home=$(getent passwd "$(id -u)" | cut -d: -f6)
if [ -z "$account_home" ] || [ "$HOME" != "$account_home" ]; then
    printf 'STOP: HOME không khớp home của tài khoản hiện tại.\n' >&2
    exit 1
fi

if [ -n "${XDG_CONFIG_HOME:-}" ] &&
   [ "$XDG_CONFIG_HOME" != "$HOME/.config" ]; then
    printf 'STOP: bài này giả định XDG_CONFIG_HOME mặc định.\n' >&2
    exit 1
fi

if ! systemctl --user show-environment >/dev/null; then
    printf 'STOP: chưa kết nối được user manager.\n' >&2
    exit 1
fi

for path in \
    "$HOME/.config/systemd/user/lab-user-session-demo.service" \
    "$HOME/.config/systemd/user/lab-user-session-demo.service.d" \
    "$HOME/.config/systemd/user/default.target.wants/lab-user-session-demo.service" \
    "$HOME/.local/libexec/lab-user-session-demo.sh" \
    "$HOME/.config/lab-user-session-demo"
do
    if [ -e "$path" ] || [ -L "$path" ]; then
        printf 'STOP: đường dẫn đã tồn tại: %s\n' "$path" >&2
        exit 1
    fi
done

load_state=$(systemctl --user show lab-user-session-demo.service \
    --property=LoadState --value 2>/dev/null)

if [ "$load_state" != not-found ]; then
    printf 'STOP: không xác nhận được tên unit còn trống: %s\n' \
        "$load_state" >&2
    exit 1
fi

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục nếu thấy PREFLIGHT PASS. Kiểm tra LoadState nhằm phát hiện cả unit cùng tên từ vị trí khác, không chỉ file trong home. Nếu có tên trùng, dừng để xác minh; không ghi đè hoặc xóa unit đó.

show-environment được chuyển vào /dev/null: bài chỉ kiểm tra khả năng kết nối, không in toàn bộ môi trường có thể chứa thông tin riêng.

### 10.3. Tạo script và file môi trường

Không dùng sudo cho các file thuộc home của mình:

```bash
mkdir -p "$HOME/.config/systemd/user" "$HOME/.local/libexec"
mkdir "$HOME/.config/lab-user-session-demo"
chmod 0700 "$HOME/.config/lab-user-session-demo"

cat > "$HOME/.config/lab-user-session-demo/demo.env" <<'ENV'
LAB_LABEL=from-env-file
ENV

cat > "$HOME/.local/libexec/lab-user-session-demo.sh" <<'SCRIPT'
#!/bin/bash
set -u

trap 'printf "demo-stop-clean pid=%s\n" "$$"; exit 0' TERM INT

printf 'demo-ready uid=%s pid=%s label=%s extra=%s cwd=%s\n' \
    "$(/usr/bin/id -u)" "$$" \
    "${LAB_LABEL:-unset}" "${LAB_EXTRA:-unset}" "$PWD"

tick=0
while [ "$tick" -lt 24 ]; do
    /bin/sleep 5 &
    wait "$!"
    tick=$((tick + 1))
    printf 'demo-tick=%s pid=%s\n' "$tick" "$$"
done

printf 'demo-complete pid=%s\n' "$$"
exit 0
SCRIPT

chmod 0600 "$HOME/.config/lab-user-session-demo/demo.env"
chmod 0700 "$HOME/.local/libexec/lab-user-session-demo.sh"
```

Nhãn LAB_LABEL không phải secret. Script chỉ ghi UID, PID, nhãn và thư mục làm việc; không dump toàn bộ môi trường. Chế độ sleep tránh chiếm CPU bằng vòng lặp rỗng.

### 10.4. Tạo và kiểm tra unit

```bash
cat > "$HOME/.config/systemd/user/lab-user-session-demo.service" <<'UNIT'
[Unit]
Description=Lab bounded user session service

[Service]
Type=exec
ExecStart="%h/.local/libexec/lab-user-session-demo.sh"
WorkingDirectory=%h
EnvironmentFile=%h/.config/lab-user-session-demo/demo.env
Restart=no
RuntimeMaxSec=150s
TimeoutStartSec=5s
TimeoutStopSec=5s
KillMode=control-group
UMask=0077
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
UNIT

chmod 0644 "$HOME/.config/systemd/user/lab-user-session-demo.service"

systemd-analyze --user verify \
    "$HOME/.config/systemd/user/lab-user-session-demo.service"

systemctl --user daemon-reload

systemctl --user show lab-user-session-demo.service \
    -p LoadState -p FragmentPath -p DropInPaths \
    -p WorkingDirectory -p EnvironmentFiles -p UnitFileState
```

Nếu verify báo lỗi trong file vừa tạo, sửa rồi kiểm tra lại trước khi start. Unit không có User= vì manager của tài khoản đã xác định danh tính thực thi.

FragmentPath cần trỏ đúng file vừa tạo. Nếu trỏ nơi khác hoặc unit masked, dừng để xem thứ tự ưu tiên và cấu hình đang áp dụng; không tiếp tục theo giả định.

### 10.5. Start và đọc bằng chứng

```bash
lab_since=$(date --iso-8601=seconds)
systemctl --user start lab-user-session-demo.service

systemctl --user status lab-user-session-demo.service --no-pager

systemctl --user show lab-user-session-demo.service \
    -p ActiveState -p SubState -p MainPID \
    -p Result -p InvocationID -p ControlGroup

journalctl --user -u lab-user-session-demo.service \
    --since "$lab_since" --no-pager
```

Cần thấy demo-ready với UID đúng tài khoản, label=from-env-file và cwd bằng home. Dòng này là bằng chứng từ chương trình mẫu, không biến Type=exec thành giao thức readiness như Type=notify.

Chạy các bước tiếp theo trong khoảng thời gian service còn sống. Nếu đã thấy demo-complete và unit inactive, script đã kết thúc hữu hạn như thiết kế; start lại khi cần một lần chạy mới. Restart=no nên không có lần chạy tiếp theo tự động.

systemctl status hoặc is-active có thể trả mã khác 0 khi unit đã inactive. Không coi riêng exit code đó là bằng chứng cấu hình sai, và không đặt toàn bộ bài trong script set -e rồi bỏ qua các trạng thái dự kiến.

## 11. Quan sát cùng một unit từ hai terminal

Mở terminal B bằng cùng tài khoản với terminal A. Nếu dùng hai kết nối SSH, đăng nhập cùng UID trên cùng máy. Trong cả hai terminal:

```bash
id -u
systemctl --user show lab-user-session-demo.service \
    -p MainPID -p InvocationID -p ActiveState
```

Trong cùng một lần chạy, hai nơi phải nhìn cùng unit và invocation. Nếu đã qua thời hạn chạy hoặc ai đó restart, ghi nhận lần chạy đã đổi thay vì ép PID phải khớp.

Từ terminal B:

```bash
systemctl --user stop lab-user-session-demo.service
```

Từ terminal A:

```bash
systemctl --user show lab-user-session-demo.service \
    -p ActiveState -p SubState -p MainPID -p Result

journalctl --user -u lab-user-session-demo.service \
    --since "$lab_since" --no-pager
```

Cả hai terminal đều thấy unit đã dừng. Log thường có demo-stop-clean nếu script đang chờ và đã nhận TERM. Đây không phải hai bản sao daemon riêng mà một unit chung thuộc UID.

Đóng terminal B không phải phép thử “phiên cuối đã logout” nếu terminal A hoặc desktop vẫn còn. Không dùng lệnh kết thúc toàn bộ tài khoản để ép bài thử.

## 12. Thử enable, start và disable riêng biệt

Sau bước stop ở trên:

```bash
systemctl --user enable lab-user-session-demo.service
systemctl --user is-enabled lab-user-session-demo.service
systemctl --user is-active lab-user-session-demo.service
```

Kỳ vọng unit enabled nhưng chưa active. Enable đã tạo quan hệ với default.target cho những lần kích hoạt tương ứng; nó không tự start một unit hiện đang dừng.

Chạy thủ công rồi chỉ disable:

```bash
systemctl --user start lab-user-session-demo.service
systemctl --user disable lab-user-session-demo.service

systemctl --user is-enabled lab-user-session-demo.service
systemctl --user is-active lab-user-session-demo.service
```

Trong khoảng 120 giây của lần chạy này, unit có thể vẫn active dù đã disabled. Disable bỏ liên kết enablement, không tự dừng tiến trình đang chạy.

Kết thúc ca:

```bash
systemctl --user stop lab-user-session-demo.service
```

Các dạng --now phối hợp hai ý nghĩa:

```bash
systemctl --user enable --now lab-user-session-demo.service
systemctl --user disable --now lab-user-session-demo.service
```

Chỉ chạy chúng trên unit lab. is-enabled báo disabled và is-active báo inactive có thể đi kèm mã trả về khác 0; đây là kết quả dự kiến ở cuối ca.

Enable vào user default.target không có nghĩa mỗi lần mở terminal là chạy lại script. Với linger hoặc còn phiên khác, manager có thể chưa từng dừng.

## 13. Thử drop-in và lần spawn mới

Ta thêm một biến không bí mật và đổi stop timeout, không sửa bản unit chính:

```bash
mkdir "$HOME/.config/systemd/user/lab-user-session-demo.service.d"

cat > "$HOME/.config/systemd/user/lab-user-session-demo.service.d/override.conf" <<'DROPIN'
[Service]
Environment=LAB_EXTRA=from-drop-in
TimeoutStopSec=7s
DROPIN

chmod 0644 \
    "$HOME/.config/systemd/user/lab-user-session-demo.service.d/override.conf"

systemd-analyze --user verify \
    "$HOME/.config/systemd/user/lab-user-session-demo.service"

systemctl --user daemon-reload
systemctl --user cat lab-user-session-demo.service

systemctl --user show lab-user-session-demo.service \
    -p FragmentPath -p DropInPaths -p TimeoutStopUSec
```

DropInPaths cần chỉ tới override.conf, và stop timeout hiệu lực tương ứng 7 giây. daemon-reload chỉ nạp định nghĩa. Để nhìn biến mới trong chương trình:

```bash
lab_dropin_since=$(date --iso-8601=seconds)
systemctl --user restart lab-user-session-demo.service

journalctl --user -u lab-user-session-demo.service \
    --since "$lab_dropin_since" --no-pager
```

Ở unit đang inactive, restart cũng yêu cầu start lại. Tìm demo-ready của lần mới với extra=from-drop-in. Nếu log chưa xuất hiện ngay, đọc lại sau một khoảng ngắn; không mặc định start đã trả về là mọi câu lệnh của script đã chạy xong.

Nếu chỉ sửa LAB_LABEL trong demo.env, tiến trình cũ không đổi biến ngay. Lần spawn mới sẽ đọc lại file. Chỉ đổi dữ liệu trong EnvironmentFile không có nghĩa phải sửa unit hoặc nhập biến vào môi trường toàn manager.

## 14. Nhánh tùy chọn: quan sát linger trên tài khoản thử nghiệm

### 14.1. Ghi trạng thái ban đầu

Chỉ làm nhánh này trên máy ảo và tài khoản có thể đăng xuất mà không mất công việc. Nếu cần chứng minh không còn phiên nào của tài khoản, dùng một tài khoản quản trị khác để quan sát. Bài chính không bắt buộc thay đổi linger.

```bash
lab_user=$(id -un)
lab_uid=$(id -u)

printf 'account=%s uid=%s\n' "$lab_user" "$lab_uid"
loginctl show-user "$lab_uid" -p Linger -p State -p Sessions
```

Ghi lại tên, UID, Linger ban đầu và mốc thời gian ra ghi chép còn truy cập được sau logout. Biến shell không tồn tại qua việc đóng phiên; đừng dựa vào biến để nhớ có cần hoàn tác hay không.

Nếu không xác định được Linger ban đầu, dừng nhánh tùy chọn. Nếu ban đầu là yes, giữ nguyên thiết lập, không cần bật lại để thực hành.

### 14.2. Bật có chủ đích và chạy unit lab

Nếu trạng thái ban đầu là no và đã quyết định thử vòng đời sau logout:

```bash
sudo loginctl enable-linger "$lab_user"
loginctl show-user "$lab_uid" -p Linger
```

Có thể cần xác thực quản trị theo chính sách máy. Đây là thay đổi ở logind cho tài khoản đã chọn, khác với enable một user unit.

```bash
lab_linger_since=$(date --iso-8601=seconds)
systemctl --user enable --now lab-user-session-demo.service

systemctl --user show lab-user-session-demo.service \
    -p MainPID -p InvocationID -p ActiveState

journalctl --user -u lab-user-session-demo.service \
    --since "$lab_linger_since" --no-pager
```

Ghi InvocationID và thời gian. Khi đã thấy demo-ready của lần này, có thể đăng xuất các phiên của tài khoản thử bằng cách kết thúc phiên bình thường.

### 14.3. Đọc đúng phạm vi của kết quả

Từ tài khoản quản trị khác, dùng tên và UID đã ghi để quan sát:

```text
loginctl show-user <TÊN_TÀI_KHOẢN_THỬ> -p Linger -p State -p Sessions
systemctl status user@<UID_ĐÃ_GHI>.service --no-pager
```

Các giá trị trong dấu <...> là chỗ giữ chỗ, cần thay trước khi chạy. Không dùng sudo systemctl --user để giả làm tài khoản thử.

Khi không còn phiên của tài khoản thử nhưng Linger=yes và user@UID.service vẫn hoạt động, đó là bằng chứng manager được duy trì ngoài phiên đăng nhập. Linger không yêu cầu script mẫu chạy mãi: sau khoảng 120 giây nó vẫn tự exit 0.

Đăng nhập lại bằng tài khoản thử và đọc journal của unit theo mốc đã ghi. Nếu kịp trước khi script kết thúc, có thể đối chiếu InvocationID; nếu script đã xong, đọc demo-complete và timestamp. Không diễn giải một tiến trình hữu hạn đã hoàn thành thành “linger không hoạt động”.

Nhánh này quan sát sau logout, chưa phải kiểm chứng cold boot. Một unit nằm trong home có thể không đọc được trước login nếu home còn bị khóa hoặc chưa mount. Linger cũng không cung cấp phiên đồ họa hoặc tự giải khóa credential. Không reboot máy chỉ để suy thêm một kết luận ngoài phạm vi thử nghiệm.

## 15. Đọc journal và trạng thái khi có lỗi

### 15.1. Truy vấn theo user unit

```bash
systemctl --user status lab-user-session-demo.service --no-pager

systemctl --user show lab-user-session-demo.service \
    -p LoadState -p ActiveState -p SubState -p Result \
    -p MainPID -p ExecMainCode -p ExecMainStatus -p InvocationID

journalctl --user -u lab-user-session-demo.service -b --no-pager
```

-u cùng --user chọn log user unit, không phải system unit có cùng tên. Có thể thu hẹp bằng --since hoặc -n để không trộn các lần thử. Cách lọc user unit được mô tả trong [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Nếu không thấy journal, kiểm tra phạm vi, thời gian, quyền đọc và cách journald lưu trữ trên máy. Một số môi trường không có user journal khả dụng như Ubuntu desktop thông thường. Không chmod rộng các file log để chữa lỗi truy cập.

Khi đã được phép dùng quyền quản trị để chẩn đoán chính tài khoản hiện tại, có thể lọc system journal bằng UID và user unit:

```bash
sudo journalctl \
    "_UID=$(id -u)" \
    "_SYSTEMD_USER_UNIT=lab-user-session-demo.service" \
    -b --no-pager
```

Lệnh này không tạo lại log chưa được lưu. Nó chỉ là cách truy vấn khác với quyền đọc phù hợp. Không thêm tài khoản vào nhóm đặc quyền đọc toàn bộ journal chỉ để qua bài.

### 15.2. Bảng chẩn đoán

| Triệu chứng | Cần xác minh trước | Hướng xử lý |
| --- | --- | --- |
| Failed to connect to bus | UID, phiên đăng nhập, runtime directory và manager | Quay về phiên đăng nhập đúng tài khoản; đọc lỗi manager thay vì sửa unit ngẫu nhiên |
| Unit not found | Có --user không, FragmentPath và đường tìm kiếm | Đặt đúng vị trí, kiểm tra tên rồi daemon-reload đúng manager |
| Báo EXEC hoặc không chạy executable | Đường dẫn, shebang, quyền thực thi, mount noexec | Sửa nguyên nhân cụ thể, không chmod 777 |
| Báo CHDIR | WorkingDirectory có tồn tại và truy cập được không | Dùng thư mục đúng quyền, chú ý home chưa mount khi chạy ngoài phiên |
| Chạy được trong shell, lỗi trong unit | PATH, biến cần thiết, cwd và việc cần tương tác | Khai báo môi trường và đường dẫn rõ |
| Enabled nhưng inactive | Unit đã từng start, đã hoàn thành hay manager chưa kích hoạt? | Phân biệt enablement với trạng thái chạy, đọc Result |
| Dừng sau logout | Đây có thật là phiên cuối, Linger và chính sách logind ra sao? | Chọn vòng đời phù hợp rồi thử lại bằng bằng chứng |
| GUI không hoạt động khi linger | Có phiên đồ họa và môi trường desktop phù hợp không? | Tích hợp desktop hoặc chọn tác vụ nền không cần GUI |
| After=network-online.target không giúp | Target đó thuộc manager nào, dependency thực tế ở đâu? | Không dựa vào cạnh thứ tự xuyên manager; xử lý readiness/retry của ứng dụng |
| Không thấy log mong đợi | Đúng UID, unit, boot, thời gian và quyền đọc chưa? | Lọc đúng phạm vi và kiểm tra lưu trữ journal |

Không dùng daemon-reexec, restart logind hoặc kết thúc toàn bộ user manager như bước mặc định để xử lý một lỗi trong script mẫu. Những thao tác rộng đó chưa có căn cứ chỉ vì một unit failed.

## 16. Kết thúc và hoàn tác phạm vi thực hành

Dừng và bỏ enable đúng unit của bài:

```bash
systemctl --user disable --now lab-user-session-demo.service
systemctl --user reset-failed lab-user-session-demo.service

systemctl --user show lab-user-session-demo.service \
    -p ActiveState -p SubState -p MainPID -p UnitFileState
```

Kỳ vọng inactive, MainPID=0 và UnitFileState=disabled. Giữ script, cấu hình, unit và drop-in để xem lại; không cần xóa thư mục hệ thống hay kill theo tên tiến trình chung.

Nếu bài đã đổi Linger từ no sang yes, sau khi dừng unit lab hãy hoàn tác riêng thay đổi đó:

```bash
sudo loginctl disable-linger "$(id -un)"
loginctl show-user "$(id -u)" -p Linger -p State -p Sessions
```

Chỉ chạy phần hoàn tác linger khi có ghi chép xác nhận giá trị ban đầu là no và chính bài đã bật nó. Nếu ban đầu là yes, giữ nguyên. Nếu không thực hiện nhánh linger, không đổi thiết lập này.

Disable linger không đồng nghĩa dừng ngay manager trong khi tài khoản vẫn có phiên đang mở. Không kết thúc các phiên đang dùng chỉ để ép State đổi ngay.

Bảng bằng chứng nên lưu:

| Nội dung | Bằng chứng |
| --- | --- |
| Đúng tài khoản và manager | UID, trạng thái user@UID.service, lệnh --user hoạt động |
| Đúng file cấu hình | FragmentPath và DropInPaths |
| Đúng môi trường tối thiểu | demo-ready có label và cwd như cấu hình |
| Chung manager giữa hai terminal | Cùng invocation trong cùng lần chạy, stop ở nơi này thấy ở nơi kia |
| Enable khác start | Enabled/inactive trước start; disabled có thể vẫn active trước stop |
| Drop-in được áp dụng | TimeoutStopUSec mới và extra=from-drop-in ở lần spawn mới |
| Linger nếu có thử | Giá trị ban đầu, giá trị thử, trạng thái phiên/manager và hoàn tác |
| Kết thúc | Unit disabled, inactive, không còn MainPID |

## 17. Bài tập tự kiểm tra

### 17.1. Câu hỏi

1. Một file nằm trong /etc/systemd/system có User=an. Đây có phải user service quản lý bằng systemctl --user không?
2. Hai phiên SSH cùng UID start cùng một unit. Có chắc tạo hai daemon độc lập không?
3. Đóng terminal cuối trên desktop có đủ chứng minh mọi phiên của tài khoản đã kết thúc không?
4. Unit đã enabled vào default.target nhưng tài khoản chưa có user manager chạy. Enable có tự bảo đảm service chạy ở boot không?
5. Tài khoản bật linger, một tác vụ hữu hạn exit 0 sau hai phút và Restart=no. Nó có phải chạy lại liên tục vì linger không?
6. Vì sao export một biến trong terminal rồi restart user service chưa đủ để bảo đảm service nhận đúng biến đó?
7. Có thể đặt After=network-online.target trong user unit rồi coi đã có dependency trực tiếp tới target của PID 1 không?
8. Service cần Wayland và chỉ hoạt động khi desktop có phiên. Linger có thay thế tích hợp phiên đồ họa không?
9. systemctl --user báo không kết nối được bus sau sudo -u sang người khác. Có nên tạo /run/user/UID rồi chmod 777 không?
10. Bài ghi Linger=yes ngay từ đầu. Khi dọn lab, có nên disable-linger để đưa mọi máy về cùng trạng thái không?

### 17.2. Gợi ý đối chiếu

1. Không. Đó là system service do PID 1 quản lý, dù tiến trình chạy với tài khoản an.
2. Không. Trong mô hình thông thường, hai phiên dùng chung user manager và cùng một unit theo UID.
3. Không. Phiên desktop có thể vẫn hoạt động; cần nhìn loginctl và các phiên còn lại.
4. Không. Enablement và vòng đời manager là hai vấn đề. Linger là một cơ chế cho manager hoạt động ngoài login, nhưng không tự enable mọi unit.
5. Không. Linger duy trì khả năng tồn tại của manager; nó không đổi Restart=no hoặc ý nghĩa hoàn thành của chương trình.
6. Service không phải con trực tiếp của shell đó. Nó nhận môi trường từ manager và cấu hình unit; tiến trình mới cũng không sửa môi trường của tiến trình đã chạy.
7. Không. Hai manager có hai đồ thị dependency. Ứng dụng cần cách xử lý readiness thực sự phù hợp.
8. Không. Linger không tạo desktop, display hay quyền truy cập phiên. Cần tích hợp vòng đời và môi trường của desktop đang dùng.
9. Không. Việc đổi quyền rộng gây sai quyền riêng tư mà không tự dựng đúng phiên, bus và manager. Hãy dùng phiên đăng nhập đúng và chẩn đoán nền tảng.
10. Không. Giữ nguyên thiết lập có sẵn. Chỉ hoàn tác giá trị mà bài thực sự đã thay, dựa trên ghi chép ban đầu.

## 18. Tiêu chí hoàn thành

Bạn hoàn thành bài khi tự giải thích được manager nào nhận từng lệnh, UID nào chạy tiến trình và điều gì làm unit được kích hoạt.

Trong thực hành, cần chứng minh được user service chạy từ file đúng, có môi trường đã khai báo, được quan sát chung từ hai terminal và phân biệt enable với active. Nếu thử linger, phải ghi nhận vòng đời theo các phiên và hoàn tác đúng trạng thái ban đầu.

Khi kết thúc, unit lab phải dừng và disabled, không có tiến trình lab còn chạy. Thành công của bài không chỉ là một dòng active: còn cần giải thích được vì sao service chạy ở thời điểm đó, vì sao nó dừng và dữ liệu nào còn tồn tại qua logout.
