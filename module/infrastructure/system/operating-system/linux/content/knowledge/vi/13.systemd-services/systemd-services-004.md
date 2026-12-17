# Viết service unit cho ứng dụng tự triển khai

Một chương trình chạy được trong terminal chưa chắc chạy đúng khi service manager khởi tạo nó. Thư mục làm việc, tài khoản, biến môi trường, quyền ghi và cách kết thúc đều có thể khác. Viết service unit là chuyển những điều kiện chạy đó thành một hợp đồng rõ ràng để systemd quản lý.

Bài học thuộc phần **Dịch vụ systemd**, sử dụng Ubuntu làm môi trường minh họa. Phần đầu trình bày một thiết kế cho ứng dụng tự triển khai; phần lab tạo một ứng dụng HTTP nhỏ trên loopback và một user service riêng để kiểm chứng trọn vòng đời.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định lệnh foreground và các điều kiện chạy của ứng dụng.
- Viết các phần [Unit], [Service] và [Install] theo đúng vai trò.
- Chọn Type phù hợp với cách ứng dụng khởi động và báo sẵn sàng.
- Khai báo tài khoản, đường dẫn, môi trường, log và chính sách restart/stop.
- Kiểm tra unit trước khi nạp và phân biệt daemon-reload, reload, restart.
- Đánh giá cả trạng thái manager lẫn phản hồi chức năng của ứng dụng.
- Thay đổi một cấu hình bằng drop-in và hoàn tác đúng phần đã sửa.

## 1. Chốt hợp đồng chạy trước khi viết unit

### 1.1. Những dữ kiện cần biết

| Câu hỏi | Ví dụ câu trả lời cần có |
|---|---|
| Chương trình chính là gì? | Đường dẫn executable hoặc runtime cụ thể |
| Nó chạy foreground thế nào? | Lệnh không tự tách nền, không cần terminal |
| Ai chạy chương trình? | Tài khoản dịch vụ hoặc người dùng của user manager |
| Cấu hình nằm ở đâu? | Tệp/đối số được ứng dụng hỗ trợ |
| Dữ liệu nào cần đọc hoặc ghi? | Mã chỉ đọc; thư mục state được ghi |
| Điều gì biểu thị sẵn sàng? | Socket đã nghe, health endpoint hoặc thông báo readiness |
| Làm sao dừng sạch? | Xử lý SIGTERM hoặc lệnh dừng có chờ hoàn tất |
| Khi nào được thử chạy lại? | Lỗi tạm thời, giới hạn số lần, khoảng chờ |
| Xem lỗi ở đâu? | stdout/stderr vào journal hoặc cơ chế log đã xác định |

Nếu chưa biết chương trình xử lý tín hiệu hoặc reload ra sao, không tự phát minh ExecStop hay ExecReload. Hãy dùng khả năng mà ứng dụng thực sự cung cấp.

### 1.2. Chạy foreground để manager theo dõi đúng

Một ứng dụng phù hợp có thể được gọi trực tiếp:

~~~text
/opt/report-app/current/bin/report-app --config /etc/report-app/app.conf
~~~

Đây là lệnh minh họa, chỉ có thể dùng khi các đường dẫn và đối số là thật trong môi trường của bạn.

Không thêm nohup hoặc dấu & để “biến thành service”. systemd đã chịu trách nhiệm khởi tạo và quản lý vòng đời. Nếu chương trình có tùy chọn --foreground hoặc --no-daemon, xem tài liệu của nó và dùng đúng tùy chọn.

Thiết kế daemon hiện đại có thể để manager xử lý nhiều trách nhiệm mà chương trình truyền thống tự tách nền từng đảm nhiệm. Tham khảo [daemon, new-style daemons](https://www.freedesktop.org/software/systemd/man/latest/daemon.html).

Một wrapper shell chỉ để chuẩn bị môi trường nên kết thúc bằng exec khi mục tiêu là thay chính wrapper bằng chương trình chính. Nếu wrapper cố ý điều phối nhiều tiến trình, cần thiết kế vòng đời riêng thay vì giả định mọi wrapper đều tương đương.

### 1.3. Không phụ thuộc ngầm vào terminal cá nhân

Những thao tác như kích hoạt virtual environment trong shell, cd tới thư mục dự án hoặc export biến trong terminal không tự trở thành cấu hình của system service.

Với Python virtual environment, có thể trỏ trực tiếp tới interpreter đã triển khai:

~~~text
/opt/report-app/current/.venv/bin/python -m report_app
~~~

Không cần source một script activate nếu đã gọi đúng interpreter và cung cấp môi trường cần thiết. Với runtime khác, cũng chọn đường dẫn và cách chạy theo gói ứng dụng thật.

Thử chương trình bằng đúng tài khoản và điều kiện cần thiết trước khi kết luận unit bị lỗi.

## 2. Chọn system service hay user service

| Phạm vi | Khi nào thường phù hợp | Công cụ |
|---|---|---|
| System service | Dịch vụ của máy, có danh tính và vòng đời vận hành riêng | systemctl |
| User service | Ứng dụng trong phạm vi một người dùng và user manager | systemctl --user |

Một user service chạy bằng danh tính của user manager. Nó không tự có quyền root, không tự trở thành dịch vụ boot của toàn máy và vẫn chịu chính sách vòng đời người dùng.

System service thường cần tài khoản dịch vụ được chuẩn bị riêng, cùng quyền đọc mã và ghi state. Việc ghi unit không tự tạo tài khoản đó nếu bạn chỉ dùng User= với một tên chưa tồn tại.

Các đường tìm kiếm unit khác nhau giữa hai phạm vi; xem [systemd.unit, unit load paths](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

Trong lab, mọi lệnh quản lý đều dùng --user. Không dùng sudo systemctl --user như cách sửa chung cho lỗi bus hoặc quyền truy cập.

## 3. Chọn Type theo hành vi thật của ứng dụng

| Type | Phù hợp với | Điều cần nhớ |
|---|---|---|
| exec | Chương trình chạy foreground, chưa có giao thức readiness riêng | Xác nhận bước exec; chưa xác nhận endpoint phục vụ được |
| simple | Một số chương trình foreground theo mô hình khởi tạo đơn giản | Mốc manager xem đã khởi động sớm hơn exec |
| notify | Ứng dụng thực sự gửi thông báo readiness được chấp nhận | Không dùng chỉ vì muốn có readiness |
| oneshot | Công việc chạy xong rồi kết thúc | Không phải kiểu cho HTTP server chạy liên tục |
| forking | Chương trình truyền thống bắt buộc tách nền theo mô hình tương ứng | Cần hiểu tiến trình chính và nhận diện PID |

Các quy tắc Type và lệnh vòng đời được mô tả trong [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

Với Type=exec, nếu executable không thể được gọi, manager có thể báo lỗi ở bước khởi động phù hợp. Nhưng một chương trình exec thành công rồi lỗi cấu hình ngay sau đó vẫn có thể làm lần kiểm tra tiếp theo thấy failed.

Với Type=notify, READY=1 cần được ứng dụng gửi đúng thời điểm theo giao thức. Tham khảo [sd_notify](https://www.freedesktop.org/software/systemd/man/latest/sd_notify.html). Không đổi Type cho một chương trình không hỗ trợ rồi chờ systemd tự thăm dò cổng.

Không dùng RemainAfterExit=yes để che việc một server đã kết thúc. Tùy chọn giữ trạng thái sau công việc phù hợp với một số mô hình oneshot, không thay thế tiến trình đang phục vụ.

## 4. Một system service minh họa

Mẫu sau giả định:

- Ứng dụng thật chạy foreground và hỗ trợ các đối số đã nêu.
- Tài khoản cùng nhóm report-app đã tồn tại.
- Mã triển khai nằm dưới /opt/report-app/current và không cần được dịch vụ sửa.
- Tệp cấu hình và environment được chuẩn bị đúng quyền.
- State được phép ghi dưới /var/lib/report-app.
- Ứng dụng dừng sạch khi nhận SIGTERM.

~~~ini
[Unit]
Description=Report application
StartLimitIntervalSec=60s
StartLimitBurst=5

[Service]
Type=exec
User=report-app
Group=report-app
WorkingDirectory=/opt/report-app/current
ExecStart=/opt/report-app/current/bin/report-app --config /etc/report-app/app.conf --state-dir /var/lib/report-app
EnvironmentFile=/etc/report-app/app.env
Restart=on-failure
RestartSec=5s
TimeoutStopSec=20s
KillMode=control-group
UMask=0027
StateDirectory=report-app
StateDirectoryMode=0750
StandardOutput=journal
StandardError=journal
NoNewPrivileges=yes

[Install]
WantedBy=multi-user.target
~~~

Đây là mẫu thiết kế, chưa phải một unit có thể chạy trên mọi máy. Nó không cài ứng dụng, tạo tài khoản, triển khai cấu hình hoặc xác minh yêu cầu nghiệp vụ.

### 4.1. Vai trò các phần

| Phần | Nội dung trọng tâm |
|---|---|
| [Unit] | Mô tả, quan hệ với unit khác, điều kiện và giới hạn kích hoạt |
| [Service] | Cách chạy chương trình, danh tính, môi trường và vòng đời |
| [Install] | Thông tin dùng khi cài liên kết enable |

StartLimitIntervalSec và StartLimitBurst ở [Unit], còn Restart và RestartSec ở [Service]. Đặt đúng section giúp tránh một dòng bị bỏ qua vì không thuộc vị trí đó.

WantedBy không tự chạy chương trình khi bạn chỉ lưu tệp. Nó được cơ chế enable dùng để tạo liên kết phù hợp. Lab không dùng enable để tránh để lại móc khởi động tự động.

### 4.2. Danh tính và quyền đường dẫn

User/Group của mẫu xác định danh tính dịch vụ. Tài khoản ấy cần x trên các thư mục cha, r với mã/cấu hình cần đọc và w ở vùng state.

StateDirectory giúp manager quản lý thư mục state theo cấu hình. Khi áp dụng vào dữ liệu đã tồn tại, phải đọc hành vi quản lý owner/mode của phiên bản và xác định phạm vi trước; không trỏ tùy ý vào một cây dùng chung.

NoNewPrivileges là một lớp hạn chế việc có thêm đặc quyền qua các lần thực thi theo cơ chế hệ thống. Nó không thay quyền đọc/ghi đúng trên dữ liệu.

Không đặt chown đệ quy trong ExecStartPre chỉ để mọi lần start đều “sửa quyền”. Cần triển khai ownership đúng ở bước chuẩn bị, rồi chỉ cho dịch vụ ghi nơi cần thiết.

### 4.3. WorkingDirectory và đường dẫn executable

WorkingDirectory đặt thư mục làm việc; nó không biến các đối số thành đường dẫn tuyệt đối hoặc thay thế việc xác định executable.

Dùng đường dẫn rõ ràng để tránh khác biệt PATH. Nếu ứng dụng đọc một tệp tương đối, ghi rõ nó được giải quyết từ thư mục nào và có chủ đích hay không.

Đặt executable dưới một thư mục không thể đọc hoặc đi qua bởi tài khoản dịch vụ vẫn gây lỗi, dù chính tệp có bit x.

## 5. ExecStart và môi trường không phải một shell phiên đăng nhập

### 5.1. Không chép nguyên pipeline terminal vào unit

Dòng sau không phải cách đáng tin cậy để biểu diễn một pipeline Bash:

~~~ini
ExecStart=/opt/report-app/bin/app | /usr/bin/logger
~~~

systemd phân tích command line theo quy tắc của nó. Không mặc định các ký hiệu |, >, &&, & hoặc phép thay lệnh được Bash xử lý.

Thông thường, để stdout/stderr đi journal bằng cấu hình log, thay vì thêm một pipeline chỉ để ghi log. Nếu thực sự cần shell, gọi shell hoặc một script riêng có vòng đời và mã kết thúc rõ ràng.

Một shell wrapper không có exec có thể làm MainPID là wrapper thay vì chương trình bạn nghĩ đang quản lý. Khi đó phải hiểu wrapper chuyển tiếp tín hiệu và đợi con ra sao.

### 5.2. EnvironmentFile không phải script shell

Một environment file phù hợp có dạng:

~~~text
APP_MODE=production
APP_MESSAGE=Report service
~~~

Không thêm export, source hoặc $(...) rồi chờ chúng được thực thi như một script.

Tệp environment trong mẫu là bắt buộc: dấu - trước đường dẫn có ý nghĩa cho phép bỏ qua lỗi liên quan theo quy tắc công cụ, nên không thêm nó chỉ để che một cấu hình bị thiếu.

Các quy tắc environment, đường dẫn và directory được mô tả trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Không dùng Environment/EnvironmentFile như kho bí mật chỉ vì tệp có quyền hạn chế. Với bí mật, dùng cơ chế credentials được ứng dụng và phiên bản hỗ trợ hoặc tệp riêng được quản lý phù hợp.

### 5.3. Phân biệt đối số, biến môi trường và specifier

Các biến môi trường và specifier như %n có cơ chế thay thế riêng của unit. Chúng không phải bản sao đầy đủ mọi quy tắc expansion của Bash.

Trong lab, đường dẫn được shell điền khi tạo tệp unit; script ứng dụng được lưu nguyên bằng heredoc có nháy. Phân biệt thời điểm “tạo cấu hình” với thời điểm “chạy ứng dụng” giúp tránh biến bị mở rộng ở sai lớp.

Với đường dẫn hoặc đối số có ký tự đặc biệt, đọc quy tắc quoting/escaping của unit thay vì chỉ áp kinh nghiệm shell. Các đường dẫn ngẫu nhiên trong lab được chọn đơn giản để tập trung vào hợp đồng dịch vụ.

## 6. Restart, dừng sạch và log

### 6.1. Restart cần chính sách và giới hạn

Restart=on-failure phù hợp với nhiều chương trình chạy dài khi muốn thử chạy lại sau một số kiểu kết thúc lỗi. Nó không có nghĩa mọi mã khác 0 đều là lỗi tạm thời có thể chữa bằng chạy lại.

Kết hợp:

- RestartSec đặt khoảng chờ giữa các lần thử theo chính sách.
- StartLimitIntervalSec/StartLimitBurst giới hạn tốc độ kích hoạt.
- Log phải chỉ ra nguyên nhân thất bại.
- Ứng dụng cần tránh làm hỏng dữ liệu khi được chạy lại.

Start rate limit còn liên quan các lần start thủ công, không chỉ các lần restart tự động. Khi chạm giới hạn, đừng reset-failed liên tục mà chưa sửa nguyên nhân.

Một thay đổi stop qua manager không bị mặc định coi như sự cố để Restart=on-failure chạy lại ngay. Đây là hành vi cần kiểm chứng khi bàn giao dịch vụ.

### 6.2. Để ứng dụng xử lý SIGTERM

Với chương trình đã xử lý SIGTERM đúng, có thể không cần ExecStop riêng. Manager gửi tín hiệu dừng theo cấu hình; ứng dụng đóng tài nguyên và kết thúc.

TimeoutStopSec dành thời gian cho quá trình dừng. Nếu tác vụ không thoát trong thời hạn, cơ chế dừng có thể chuyển sang bước kết thúc cưỡng bức theo cấu hình.

KillMode=control-group giúp quản lý các tiến trình còn lại thuộc unit khi dừng. Không đổi sang process hoặc none chỉ để giữ một worker ngoài vòng đời mà manager nghĩ đã kết thúc. Xem [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html).

Nếu ứng dụng có công cụ dừng riêng, ExecStop cần chờ quá trình dừng thật hoàn tất. Một lệnh chỉ gửi yêu cầu rồi thoát có thể không đủ để đồng bộ dừng.

Không dùng kill -9 làm thiết kế dừng bình thường cho công việc đang giữ dữ liệu.

### 6.3. Reload chỉ được khai báo khi ứng dụng hỗ trợ

Nếu ứng dụng không có giao thức reload, không tự thêm:

~~~ini
ExecReload=/bin/kill -HUP $MAINPID
~~~

chỉ vì nhiều daemon khác dùng SIGHUP. Với một chương trình, SIGHUP có thể kết thúc nó hoặc không làm điều bạn muốn.

Khi chưa có reload đúng nghĩa, cập nhật cấu hình rồi restart trong thời điểm phù hợp thường là hành vi rõ ràng hơn. Cần xác định tác động gián đoạn trước khi làm trên dịch vụ thật.

### 6.4. Ghi stdout/stderr vào journal

Dùng log có thời điểm và danh tính unit:

~~~bash
journalctl -u report-app.service --since '-10min' \
  --utc -o short-iso --no-pager
~~~

Đây là ví dụ system service; với user service, dùng --user và tên tương ứng. Chỉ dùng quyền đọc nhật ký đã được cấp. Các bộ lọc và phạm vi dữ liệu được mô tả trong [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Ứng dụng cần đẩy log ra đúng lúc. Với Python, -u hoặc cấu hình logging phù hợp giúp tránh hiểu nhầm một bộ đệm chưa flush là ứng dụng không chạy.

Không đưa mật khẩu, token hoặc toàn bộ môi trường vào log khởi động. Log hữu ích là log đủ biết phiên bản, giai đoạn, lỗi và kết quả mà không phơi dữ liệu không cần thiết.

## 7. Kiểm tra và đưa cấu hình vào quản lý

### 7.1. Ba lớp kiểm chứng

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Định nghĩa | Tệp unit có lỗi cấu hình rõ ràng không? | systemd-analyze verify |
| Vòng đời manager | Chương trình được khởi tạo và đang ở trạng thái nào? | status/show, MainPID, Result |
| Chức năng ứng dụng | Ứng dụng trả lời hoặc hoàn thành việc cần làm không? | Health request hoặc kiểm chứng nghiệp vụ phù hợp |

systemd-analyze verify phát hiện nhiều lỗi định nghĩa nhưng không thực thi đầy đủ công việc nghiệp vụ. Xem [systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Type=exec không biến lớp thứ hai thành bằng chứng đầy đủ cho lớp thứ ba. Lab sẽ có một yêu cầu HTTP thực để đối chiếu.

### 7.2. Nạp định nghĩa, khởi động và enable là các bước riêng

Trình tự khái niệm cho một system service mới:

1. Triển khai executable, cấu hình, danh tính và quyền.
2. Ghi unit vào vị trí quản trị phù hợp.
3. Verify và đọc lại định nghĩa.
4. daemon-reload để manager nạp cấu hình.
5. Start rồi kiểm chứng log/chức năng.
6. Chỉ enable khi muốn gắn vào vòng đời khởi động được thiết kế.

daemon-reload không tự restart ứng dụng. Sửa environment file cũng không thay môi trường của một tiến trình đang sống.

enable thiết lập liên kết cài đặt; start yêu cầu chạy. Nếu dùng --now, đó là yêu cầu kết hợp có chủ đích, không phải một quy tắc ngầm của enable.

Các lệnh quản lý và trạng thái có trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

### 7.3. Drop-in để sửa một cấu hình cụ thể

Với một unit đã có, drop-in phù hợp giúp ghi rõ phần được thay mà không sao chép toàn bộ định nghĩa gốc.

Một số mục có dạng danh sách cần xóa danh sách cũ trước khi đặt lại. Ví dụ thay ExecStart thường cần dòng ExecStart= rỗng rồi dòng mới, theo quy tắc loại service. Không thêm một ExecStart thứ hai vào service chạy dài rồi coi đó là hai bước shell tuần tự.

Sau thay đổi, đọc systemctl cat và show để biết cấu hình hiệu lực. Không chỉ nhìn một tệp riêng nếu còn drop-in khác.

Hoàn tác phải nhắm đúng tệp hoặc thuộc tính đã sửa. Không xóa toàn bộ cấu hình của ứng dụng chỉ để bỏ một thay đổi nhỏ.

## 8. Lab: triển khai một user service HTTP trên loopback

### 8.1. Phạm vi

Lab tạo một server nhỏ:

- Chỉ bind 127.0.0.1.
- Dùng cổng tự chọn của hệ điều hành để giảm xung đột.
- Trả /health và một thông điệp tại /.
- Ghi cổng đang dùng vào state của riêng lab.
- Xử lý SIGTERM để kết thúc.
- Tự kết thúc bình thường sau khoảng 300 giây nếu bạn quên dừng.

Đây là ứng dụng minh họa quản lý vòng đời, không phải mẫu HTTP server để đưa lên Internet. Thư viện HTTP dùng trong lab được mô tả trong [Python http.server](https://docs.python.org/3/library/http.server.html).

Không đặt dữ liệu bí mật trong thông điệp. Loopback không phải cơ chế phân quyền riêng cho một người dùng; các chương trình cục bộ khác có thể truy cập theo điều kiện môi trường.

Cần Ubuntu có user manager, /usr/bin/python3, curl, systemctl, systemd-analyze, journalctl và mktemp. Không cần sudo, không mở firewall và không tải gói từ Internet.

~~~bash
systemctl --user show --property=Version
systemd-analyze --user unit-paths
command -v curl mktemp systemctl systemd-analyze journalctl
test -x /usr/bin/python3
~~~

Nếu không có user manager hoặc công cụ, ghi giới hạn và làm bài tập tình huống. Không sửa system service đang có để thay thế lab.

### 8.2. Tạo phạm vi và kiểm tra tên

~~~bash
if lab_dir=$(mktemp -d /tmp/self-service-lab.XXXXXX); then
    printf 'Thu muc lab: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi đường dẫn mới được tạo đúng dưới /tmp/self-service-lab.

~~~bash
demo_unit="$(basename -- "$lab_dir").service"
unit_dir="$HOME/.config/systemd/user"
unit_path="$unit_dir/$demo_unit"
dropin_dir="$unit_path.d"
state_dir="$lab_dir/state"
~~~

Lab giả định đường dẫn user unit mặc định trên thuộc danh sách unit-paths đã xem. Nếu môi trường dùng XDG khác, xác nhận vị trí trước khi viết.

~~~bash
if [ -e "$unit_path" ] || [ -L "$unit_path" ] ||
   [ -e "$dropin_dir" ] || [ -L "$dropin_dir" ]; then
    printf 'Ten da ton tai; khong ghi de: %s\n' "$unit_path"
else
    printf 'Ten moi cho lab: %s\n' "$demo_unit"
fi
~~~

Chỉ tiếp tục ở nhánh tên mới. Nếu trùng, chọn phạm vi mới và giữ nguyên cấu hình cũ.

### 8.3. Viết ứng dụng foreground

~~~bash
mkdir -- "$state_dir"

cat > "$lab_dir/app.py" <<'EOF'
import argparse
import os
from pathlib import Path
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser()
parser.add_argument("--state-dir", required=True)
parser.add_argument("--max-seconds", type=int, default=300)
args = parser.parse_args()

if args.max_seconds <= 0:
    parser.error("--max-seconds must be positive")

state_dir = Path(args.state_dir)
if not state_dir.is_dir():
    raise SystemExit("state directory does not exist")

message = os.environ.get("APP_MESSAGE", "Service lab")
stop_requested = threading.Event()
port_file = state_dir / "port.txt"
temporary_port_file = state_dir / "port.tmp"

def request_stop(signum, frame):
    stop_requested.set()

signal.signal(signal.SIGTERM, request_stop)
signal.signal(signal.SIGINT, request_stop)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status = 200
            body = ("ok pid=%d\n" % os.getpid()).encode("utf-8")
        elif self.path == "/":
            status = 200
            body = (message + "\n").encode("utf-8")
        else:
            status = 404
            body = b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *values):
        pass

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
server.timeout = 0.5
deadline = time.monotonic() + args.max_seconds

try:
    port = server.server_address[1]
    temporary_port_file.write_text(str(port) + "\n", encoding="ascii")
    temporary_port_file.replace(port_file)
    print("READY pid=%d port=%d" % (os.getpid(), port), flush=True)

    while not stop_requested.is_set() and time.monotonic() < deadline:
        server.handle_request()
finally:
    server.server_close()
    try:
        port_file.unlink()
    except FileNotFoundError:
        pass
    print("STOPPED pid=%d" % os.getpid(), flush=True)
EOF
~~~

Chương trình không fork để tách nền và không cần terminal. Handler tín hiệu chỉ đặt cờ; vòng lặp chính thoát rồi đóng server.

Cổng được ghi qua tệp tạm rồi thay tên để giảm nguy cơ người đọc thấy một dòng số chưa ghi xong. Nó phục vụ lab, không phải cơ chế readiness tổng quát của systemd.

Cách xử lý signal và vòng nhận yêu cầu dựa trên các API được mô tả trong [Python signal](https://docs.python.org/3/library/signal.html) và [Python socketserver](https://docs.python.org/3/library/socketserver.html).

### 8.4. Tạo environment file và unit

~~~bash
printf '%s\n' 'APP_MESSAGE=Service lab v1' > "$lab_dir/app.env"
chmod 600 -- "$lab_dir/app.env"

mkdir -p -- "$unit_dir"

cat > "$unit_path" <<EOF
[Unit]
Description=Self deployed application lab
StartLimitIntervalSec=30s
StartLimitBurst=3

[Service]
Type=exec
WorkingDirectory=$lab_dir
ExecStart=/usr/bin/python3 -u "$lab_dir/app.py" --state-dir "$state_dir" --max-seconds 300
EnvironmentFile=$lab_dir/app.env
Restart=on-failure
RestartSec=3s
TimeoutStopSec=5s
KillMode=control-group
UMask=0077
StandardOutput=journal
StandardError=journal
NoNewPrivileges=yes

[Install]
WantedBy=default.target
EOF
~~~

User service không đặt User=report-app của mẫu system service. Nó chạy bằng người dùng hiện tại, có quyền trên thư mục riêng vừa tạo.

Tệp app.env không chứa bí mật. [Install] cho thấy vị trí khai báo nếu sau này muốn enable; lab **không enable** để tránh tạo móc khởi động vào một script tạm dưới /tmp.

Chương trình tự thoát 0 sau thời hạn thử nên Restart=on-failure không yêu cầu chạy lại chỉ vì hết 300 giây bình thường.

### 8.5. Verify, nạp và xem lại

~~~bash
systemd-analyze --user verify "$unit_path"
~~~

Đọc lỗi và sửa đúng phạm vi lab trước khi tiếp tục. Không có lỗi verify chưa chứng minh Python đã chạy được hoặc endpoint đang nghe.

~~~bash
systemctl --user daemon-reload
systemctl --user cat "$demo_unit"

systemctl --user show "$demo_unit" \
  -p LoadState -p UnitFileState -p Type -p WorkingDirectory \
  -p ExecStart -p Restart -p RestartUSec
~~~

Dự kiến unit loaded và chưa enable. Đối chiếu lại đường dẫn script, state, environment file và tên unit thực tế trước khi start.

## 9. Lab: kiểm chứng start, cập nhật cấu hình và stop

### 9.1. Khởi động và đọc trạng thái

~~~bash
systemctl --user start "$demo_unit"

systemctl --user show "$demo_unit" \
  -p ActiveState -p SubState -p MainPID \
  -p Result -p ExecMainCode -p ExecMainStatus

journalctl --user -u "$demo_unit" --since '-5min' \
  -o short-iso --no-pager
~~~

Dự kiến manager thấy active (running) trong khi ứng dụng còn phục vụ, và journal có dòng READY với PID/cổng.

READY ở đây chỉ là thông điệp log của chương trình. Lab dùng Type=exec, nên thông điệp ấy không phải một READY=1 gửi theo giao thức notify.

Nếu journal không có dữ liệu do quyền hoặc cấu hình lưu, ghi giới hạn. Vẫn cần kiểm chứng trạng thái và chức năng; không chỉ thay mọi lỗi log bằng giả định ứng dụng chưa chạy.

### 9.2. Kiểm tra sẵn sàng bằng yêu cầu thật

Định nghĩa một hàm thử có giới hạn trong Bash hiện tại:

~~~bash
probe_service() {
    local attempt candidate

    for attempt in {1..20}; do
        if [ -s "$state_dir/port.txt" ]; then
            candidate=$(cat -- "$state_dir/port.txt")

            if [[ "$candidate" =~ ^[0-9]+$ ]] &&
               (( candidate >= 1 && candidate <= 65535 )); then
                if curl --noproxy '*' --fail --silent --show-error \
                    --max-time 2 \
                    "http://127.0.0.1:$candidate/health"; then
                    port=$candidate
                    return 0
                fi
            fi
        fi
        sleep 0.25
    done

    return 1
}
~~~

Thử:

~~~bash
if probe_service; then
    printf 'HTTP da tra loi tai cong %s\n' "$port"
    curl --noproxy '*' --fail --show-error --max-time 2 \
      "http://127.0.0.1:$port/"
else
    printf 'Chua xac nhan HTTP; xem trang thai va log.\n' >&2
    systemctl --user status "$demo_unit" --no-pager
fi
~~~

Dự kiến /health trả ok kèm PID, còn / trả Service lab v1.

--noproxy giúp phép thử loopback không đi qua HTTP proxy từ môi trường terminal. Giới hạn thời gian và số lần thử tránh chờ vô hạn.

Không coi tệp port.txt có số là bằng chứng server còn hoạt động. Phép HTTP mới xác nhận tại thời điểm thử có phản hồi từ endpoint đã chọn.

Nếu ứng dụng đã tự kết thúc sau 300 giây trong lúc bạn đọc bài, inactive cùng kết quả success có thể phù hợp. Có thể start lại chính unit thử rồi kiểm tra, sau khi đã hiểu lý do; không tạo service mới trùng vai trò chỉ để có một PID khác.

### 9.3. Đối chiếu danh tính và tiến trình

~~~bash
main_pid=$(systemctl --user show "$demo_unit" -p MainPID --value)

if [[ "$main_pid" =~ ^[0-9]+$ ]] && (( main_pid > 0 )); then
    ps -p "$main_pid" -o pid,ppid,user,group,stat,args
fi
~~~

Dự kiến lệnh chính là /usr/bin/python3 với script và state của bài. Nó không phải một tiến trình Bash còn sống chỉ để giữ server ở nền.

PID là dữ kiện theo thời điểm. Sau restart hoặc khi tiến trình đã thoát, phải đọc lại MainPID thay vì dùng số cũ để điều khiển.

Với system service thật, còn cần kiểm tra quyền tài khoản dịch vụ và môi trường thực thi, không lấy kết quả của tài khoản quản trị làm bằng chứng thay thế.

### 9.4. Tạo cấu hình v2 và drop-in riêng

Chỉ sau khi đã xác nhận v1 hoạt động, tạo environment file mới:

~~~bash
printf '%s\n' 'APP_MESSAGE=Service lab v2' > "$lab_dir/app-v2.env"
chmod 600 -- "$lab_dir/app-v2.env"

mkdir -- "$dropin_dir"
dropin_file="$dropin_dir/10-message.conf"

cat > "$dropin_file" <<EOF
[Service]
EnvironmentFile=
EnvironmentFile=$lab_dir/app-v2.env
EOF
~~~

Dòng rỗng xóa danh sách EnvironmentFile kế thừa trước khi đặt danh sách mới. Đây là thao tác thay nguồn môi trường có chủ đích; không chỉ chèn một dòng Environment= rồi mặc định nó sẽ thắng mọi environment file đã có.

Kiểm tra và nạp lại:

~~~bash
systemd-analyze --user verify "$unit_path"
systemctl --user daemon-reload

systemctl --user cat "$demo_unit"
systemctl --user show "$demo_unit" -p EnvironmentFiles
~~~

Nếu ứng dụng v1 vẫn đang chạy, yêu cầu tới / lúc này vẫn có thể trả v1. daemon-reload đã đổi định nghĩa manager dùng cho lần thực thi phù hợp, không thay chuỗi message mà tiến trình Python đã đọc khi bắt đầu.

Lab không cấu hình ExecReload. Không dùng systemctl reload rồi mong chương trình tự đọc lại environment khi nó chưa có chức năng đó.

### 9.5. Restart và xác minh dữ liệu mới

~~~bash
systemctl --user restart "$demo_unit"

if probe_service; then
    curl --noproxy '*' --fail --show-error --max-time 2 \
      "http://127.0.0.1:$port/"
else
    printf 'Restart chua duoc kiem chung bang HTTP.\n' >&2
    systemctl --user status "$demo_unit" --no-pager
fi
~~~

Dự kiến phản hồi là Service lab v2. Đọc lại cổng qua hàm thử vì ứng dụng bind cổng tự chọn trong lần chạy mới; không mặc định nó dùng cổng cũ.

Xem vòng đời:

~~~bash
journalctl --user -u "$demo_unit" --since '-5min' \
  -o short-iso --no-pager

systemctl --user show "$demo_unit" \
  -p MainPID -p ActiveState -p SubState -p Result
~~~

Bạn có thể thấy STOPPED của lần cũ và READY của lần mới. Dùng PID/thời gian để ghép đúng các dòng, không coi mọi dòng trong cùng journal là một lần chạy.

Một manual restart không phải phép thử đầy đủ mọi trường hợp tự restart sau sự cố. Lab chỉ xác nhận thay cấu hình và vòng dừng/khởi động bình thường.

### 9.6. Hoàn tác đúng drop-in đã tạo

Giữ nguyên ứng dụng và unit chính, bỏ đúng thay đổi của bước 9.4:

~~~bash
rm -- "$dropin_file"
rmdir -- "$dropin_dir"

systemctl --user daemon-reload
systemctl --user restart "$demo_unit"
~~~

Đọc lại cấu hình và probe:

~~~bash
systemctl --user show "$demo_unit" -p EnvironmentFiles

if probe_service; then
    curl --noproxy '*' --fail --show-error --max-time 2 \
      "http://127.0.0.1:$port/"
fi
~~~

Dự kiến trở lại Service lab v1. Không dùng revert toàn bộ unit chỉ để bỏ một drop-in mà bạn đã biết chính xác tên.

Nếu có tệp khác trong dropin_dir ngoài dự kiến, rmdir sẽ báo lỗi. Hãy xem lại, không xóa đệ quy thư mục để bỏ qua sự khác biệt.

### 9.7. Dừng sạch và kiểm tra

~~~bash
systemctl --user stop "$demo_unit"

systemctl --user show "$demo_unit" \
  -p ActiveState -p SubState -p MainPID \
  -p Result -p ExecMainCode -p ExecMainStatus

journalctl --user -u "$demo_unit" --since '-5min' \
  -o short-iso --no-pager
~~~

Trong điều kiện bình thường, ứng dụng nhận SIGTERM, đặt cờ dừng, đóng server và ghi STOPPED. Unit chuyển về inactive; không bị Restart=on-failure chạy lại chỉ vì bạn yêu cầu stop.

Kiểm tra port.txt đã được chương trình dọn:

~~~bash
if [ -e "$state_dir/port.txt" ]; then
    printf 'Con port.txt; xem lai cach ung dung ket thuc.\n'
else
    printf 'Port file da duoc don.\n'
fi
~~~

Tệp biến mất là một dữ kiện phụ của chương trình thử, không thay toàn bộ kiểm tra trạng thái. Khi ứng dụng bị kết thúc cưỡng bức, phần finally không được bảo đảm chạy trong mọi trường hợp.

Không gửi yêu cầu tới cổng cũ sau một khoảng tùy ý rồi khẳng định đó vẫn là cùng ứng dụng; cổng có thể đã được sử dụng lại.

### 9.8. Dọn các tệp do lab tạo

Sau khi đã dừng và ghi kết quả, reset trạng thái lỗi của chính unit nếu nó từng failed:

~~~bash
if systemctl --user is-failed --quiet "$demo_unit"; then
    systemctl --user reset-failed "$demo_unit"
fi
~~~

Nếu chưa làm hoặc chưa hoàn tác drop-in, chỉ bỏ đúng tệp đã tạo khi nó tồn tại. Không xóa một drop-in khác:

~~~bash
if [ -f "$dropin_dir/10-message.conf" ]; then
    rm -- "$dropin_dir/10-message.conf"
fi
if [ -d "$dropin_dir" ]; then
    rmdir -- "$dropin_dir"
fi

rm -- "$unit_path"
systemctl --user daemon-reload
~~~

Lab không enable nên không có liên kết enable của bài cần disable. Không xóa thư mục user unit vì nó có thể chứa ứng dụng khác.

Xem lại phạm vi dữ liệu:

~~~bash
printf 'Thu muc sap don: %s\n' "$lab_dir"
ls -la -- "$lab_dir" "$state_dir"
~~~

Chỉ sau khi xác nhận đúng các tệp của bài:

~~~bash
rm -- "$lab_dir/app.py" "$lab_dir/app.env"
if [ -f "$lab_dir/app-v2.env" ]; then
    rm -- "$lab_dir/app-v2.env"
fi

if [ -f "$state_dir/port.txt" ]; then
    rm -- "$state_dir/port.txt"
fi
if [ -f "$state_dir/port.tmp" ]; then
    rm -- "$state_dir/port.tmp"
fi

rmdir -- "$state_dir"
rmdir -- "$lab_dir"
~~~

Các tệp port còn lại chỉ được dọn sau khi unit đã dừng và không còn ứng dụng thử ghi chúng. Nếu có dữ liệu khác, kiểm tra riêng thay vì thay bằng một lệnh xóa rộng.

## 10. Đọc lỗi khi ứng dụng không chạy

| Hiện tượng | Câu hỏi cần kiểm tra |
|---|---|
| Unit not found | Đúng tên, đúng system/user manager, đúng đường tìm kiếm và đã daemon-reload chưa? |
| Lỗi bước EXEC | Executable có tồn tại, thực thi được và đúng kiến trúc/interpreter không? |
| Lỗi bước CHDIR | WorkingDirectory tồn tại và danh tính dịch vụ đi qua được không? |
| Lỗi danh tính USER | Tài khoản có phân giải được trong phạm vi này không? |
| Python chạy rồi báo không thấy script/module | Runtime đã được exec, nhưng đường dẫn/venv/gói ứng dụng có đúng không? |
| active nhưng HTTP chưa trả lời | Đã bind cổng, cấu hình đúng, có readiness thật chưa? |
| Chạy trong terminal nhưng unit lỗi | Môi trường, thư mục, quyền, PATH và tệp cấu hình khác ở đâu? |
| Thay environment nhưng giá trị cũ | Tiến trình đã được chạy lại hoặc có cơ chế reload phù hợp chưa? |
| Start request repeated too quickly | Vì sao công việc liên tục lỗi và chạm rate limit? |
| Stop hết thời gian | Ứng dụng có nhận và hoàn tất dừng đúng hạn không? |
| Log đến chậm | Bộ đệm ứng dụng hay cấu hình journal nào đang tác động? |
| Có tiến trình con còn sống | Kiểm tra mô hình wrapper, cgroup, KillMode và vòng đời thực tế |

Không áp một cách sửa chung như root, chmod 777 hoặc Restart=always cho mọi hàng trong bảng.

Ví dụ, interpreter Python có thể đã được exec thành công nhưng script không tồn tại; khi đó lỗi thuộc chương trình gọi script, không cùng bước với executable /usr/bin/python3 không thể khởi tạo.

Khi làm việc với dịch vụ thật, giữ log theo đúng lần chạy và chỉ thay một phạm vi đã được xác định.

## 11. Từ lab tới triển khai thật

Lab đặt mã và state dưới thư mục tạm do một người dùng sở hữu để dễ dọn. Dịch vụ thực cần các quyết định khác:

- Mã và dependency được triển khai có phiên bản, với quyền ghi thuộc quy trình triển khai.
- State bền vững không phụ thuộc /tmp.
- Tài khoản dịch vụ có phạm vi đọc/ghi cần thiết.
- Cấu hình và credentials được quản lý theo vòng đời riêng.
- Health check phản ánh những phụ thuộc và khả năng phục vụ có ý nghĩa.
- Restart không che một lỗi cấu hình vĩnh viễn hoặc tạo vòng lặp làm hỏng dữ liệu.
- Cập nhật có tiêu chí kiểm chứng và phương án quay về phiên bản phù hợp.

Các lớp hạn chế như quyền tệp, NoNewPrivileges, namespace, giới hạn tài nguyên và AppArmor cần được thêm theo nhu cầu ứng dụng rồi chạy lại kiểm chứng. Không sao chép một tập hạn chế mà chưa xác nhận chương trình còn đọc/ghi được đúng nơi.

Một bản rollback ứng dụng cũng có thể phải xét schema hoặc dữ liệu đã đổi. Chỉ quay lại executable không bảo đảm dữ liệu còn tương thích.

## 12. Bài tập tình huống

Các ca độc lập, dùng dữ liệu giả định.

### Ca A — Chạy ở terminal nhưng unit thất bại

Một ứng dụng chạy được sau chuỗi thao tác terminal:

~~~text
cd /opt/demo/current
source .venv/bin/activate
export APP_MODE=lab
python -m demo_app
~~~

Unit mới chỉ có ExecStart=python -m demo_app, không chỉ rõ WorkingDirectory hoặc nguồn APP_MODE.

1. Nêu ba điều kiện chạy cần làm rõ.
2. Có cần source activate trong unit nếu đã dùng đúng interpreter của venv không?
3. Có đủ căn cứ đổi sang User=root để sửa mọi vấn đề trên không?

### Ca B — Type và sẵn sàng

Một unit Type=exec có systemctl start thành công. Ngay sau đó /health chưa trả lời; vài giây sau mới trả lời. Ứng dụng không gửi sd_notify.

1. start thành công có tự chứng minh /health đã phục vụ ở thời điểm đó không?
2. Có nên đổi Type=notify ngay mà không sửa ứng dụng không?
3. Cần bằng chứng chức năng nào trong một kiểm chứng triển khai?

### Ca C — Environment và thay đổi cấu hình

Service đã đọc APP_MESSAGE=v1 khi bắt đầu. Người quản trị thêm drop-in trỏ tới environment file v2, chạy daemon-reload rồi gọi endpoint; phản hồi vẫn là v1. Ứng dụng không có cơ chế reload.

1. Có mâu thuẫn với việc manager đã nạp drop-in không?
2. Bước vòng đời nào cần được cân nhắc để tiến trình nhận môi trường mới?
3. Vì sao phải đọc lại cấu hình hiệu lực trước khi làm bước đó?

### Ca D — Dừng và restart policy

Ứng dụng xử lý SIGTERM, có Restart=on-failure, RestartSec=5s. Người quản trị yêu cầu systemctl stop; chương trình đóng dữ liệu và thoát 0.

1. Có bắt buộc tự chạy lại sau 5 giây không?
2. Có cần thêm ExecStop chỉ để gửi lại SIGTERM dù cơ chế hiện tại đã đủ không?
3. Nếu chương trình luôn trả lỗi do thiếu tệp cấu hình, tăng StartLimitBurst có tự sửa nguyên nhân không?

### Ca E — Drop-in và phạm vi

Bạn chỉ tạo một drop-in tên 10-message.conf. Unit còn những drop-in khác do bộ phận vận hành quản lý.

1. Khi hoàn tác thử nghiệm, nên xóa đúng tệp nào?
2. Vì sao xóa cả thư mục .d hoặc revert toàn bộ unit có thể vượt mục tiêu?
3. Sau hoàn tác, chỉ daemon-reload có tự đổi môi trường của tiến trình đang chạy không?

## 13. Hướng dẫn tự đối chiếu

Hãy hoàn thành câu trả lời trước khi đọc phần này.

### 13.1. Ca A

1. Cần xác định interpreter và dependency thật, thư mục làm việc, cùng nguồn biến/cấu hình. Đồng thời kiểm tra danh tính và quyền trên đường dẫn.
2. Không bắt buộc. Có thể gọi trực tiếp interpreter trong venv và cung cấp các điều kiện còn lại.
3. Không. Root không tự tạo đúng venv, thư mục hoặc giá trị môi trường; đổi quyền rộng chưa dựa vào nguyên nhân.

### 13.2. Ca B

1. Không. Type=exec xác nhận bước thực thi, chưa đo endpoint.
2. Không. Ứng dụng phải hỗ trợ và gửi readiness đúng giao thức nếu dùng notify.
3. Có thể dùng yêu cầu health hoặc kiểm chứng nghiệp vụ phù hợp, cùng trạng thái và log đúng lần chạy. Một endpoint đơn giản chưa tự đại diện mọi chức năng nếu ứng dụng có thêm phụ thuộc.

### 13.3. Ca C

1. Không. Định nghĩa mới và môi trường của tiến trình đã sống là hai lớp khác nhau.
2. Khi không có reload, cần một vòng chạy lại phù hợp như restart, sau khi xác định tác động.
3. Để xác nhận đúng manager, nguồn environment mới và các drop-in khác không làm kết quả khác ý định. Restart một cấu hình chưa đúng chỉ tạo lần lỗi mới.

### 13.4. Ca D

1. Không. Stop có chủ đích qua manager không tự biến thành sự cố buộc Restart=on-failure chạy lại.
2. Không cần thêm một thao tác dư chỉ để lặp tín hiệu. ExecStop chỉ nên có khi ứng dụng cần quy trình riêng và đồng bộ đúng.
3. Không. Cần sửa hoặc triển khai tệp cấu hình thiếu; tăng số lần thử chỉ tăng việc lặp lại cùng lỗi.

### 13.5. Ca E

1. Xóa đúng 10-message.conf do bạn tạo, sau khi xác nhận đó vẫn là tệp thuộc thử nghiệm.
2. Các thao tác rộng có thể bỏ những cấu hình không thuộc thay đổi này.
3. Không. Cần vòng đời hoặc cơ chế reload phù hợp của ứng dụng để nhận cấu hình ở đúng lớp.

## 14. Mẫu bàn giao service tự triển khai

~~~text
Tên và mục đích service:
System/user manager:
Phiên bản executable/runtime:
Lệnh foreground chính xác:
Danh tính và các quyền dữ liệu:
WorkingDirectory:
Nguồn cấu hình và environment:
Cách cấp credentials nếu có:
Type và tiêu chí sẵn sàng:
Restart, khoảng chờ và rate limit:
Cách dừng, thời gian dừng:
Nơi xem log:
Unit chính và các drop-in:
Kết quả verify:
Kết quả trạng thái manager:
Kết quả kiểm chứng chức năng:
Chính sách enable/vòng đời khởi động:
Cách cập nhật và hoàn tác:
Các giới hạn đã xác định:
~~~

Một service unit tốt diễn đạt đủ điều kiện để người khác chạy lại, kiểm tra và dừng ứng dụng một cách có thể dự đoán. Kết quả triển khai cần được đánh giá bằng cả cấu hình, vòng đời manager và hành vi thật của chương trình.
