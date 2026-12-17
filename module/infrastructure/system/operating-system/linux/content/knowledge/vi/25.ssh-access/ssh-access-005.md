# Quản lý ssh-agent và giới hạn chuyển tiếp agent

`ssh-agent` giúp dùng khóa SSH có passphrase mà không phải nhập lại passphrase ở mỗi lần xác thực. Sự thuận tiện này đi kèm một quyết định quản trị: tiến trình nào được quyền yêu cầu agent ký, bằng identity nào và trong bao lâu? Khi chuyển tiếp agent sang một máy khác, phạm vi quyết định mở rộng sang máy đó.

Bài học thuộc nội dung truy cập SSH trong quản trị Linux, lấy Ubuntu làm môi trường thực hành. Các ví dụ tập trung vào OpenSSH và shell Bash. Agent của desktop, trình quản lý mật khẩu hoặc thiết bị phần cứng có thể cung cấp giao diện tương tự nhưng khác về tính năng và vòng đời. Luôn kiểm tra công cụ thực tế trước khi áp dụng tùy chọn nâng cao.

Sau bài này, người học có thể:

- Phân biệt file private key, identity đã nạp, socket agent và quyền đăng nhập trên server.
- Xác định shell đang nói chuyện với agent nào; thêm, liệt kê và gỡ đúng identity.
- Đặt thời hạn, yêu cầu xác nhận và tổ chức agent riêng cho một công việc.
- Chọn ProxyJump hoặc agent forwarding theo nhu cầu thực tế.
- Giới hạn forwarding ở client, server và từng public key; hiểu giới hạn của destination constraints.
- Kiểm chứng hành vi bằng kết nối mới, phân biệt lỗi agent với lỗi host trust và quyền remote.

Các hostname có hậu tố `.example` là tên minh họa, không phải server công cộng để thử kết nối. Thay chúng bằng các máy trong lab được phép. Các đường dẫn key trong bài cũng là ví dụ; không giả định chúng đã tồn tại.

## 1. Bốn thành phần dễ bị nhầm

### File private key và passphrase

Private key là bí mật dùng để tạo chữ ký. File như `~/.ssh/id_ed25519_lab_admin` lưu key; file cùng tên có đuôi `.pub` chứa phần public.

Passphrase bảo vệ private key được mã hóa trên đĩa. Khi nạp thành công vào một software agent, agent giữ khả năng sử dụng identity đã mở khóa. Việc file gốc vẫn có passphrase không có nghĩa mỗi yêu cầu ký về sau đều phải nhập passphrase đó.

Không ghi passphrase vào shell command, biến môi trường, lịch sử terminal, tệp hướng dẫn nội bộ hoặc log tự động. Nhập qua lời nhắc của công cụ đã tin cậy. Bài này không yêu cầu hiển thị hay sao chép nội dung private key.

### Agent và identity

`ssh-agent` là tiến trình phục vụ thao tác xác thực liên quan đến key. `ssh-add` là công cụ quản lý các identity trong agent. Hai tên gọi không thay thế cho nhau: chạy agent chưa đồng nghĩa đã nạp key; chạy `ssh-add` cũng không khởi động mọi loại agent thay bạn.

Một agent mới có thể hoàn toàn rỗng. Desktop hoặc cấu hình `AddKeysToAgent` có thể làm identity xuất hiện sau đó. Kiểm tra trạng thái thực tế thay vì suy từ việc vừa mở terminal. [Tài liệu ssh-agent trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/ssh-agent.1.html).

### Socket và môi trường của shell

Client thường tìm agent qua `SSH_AUTH_SOCK`. Biến này chỉ đường tới Unix-domain socket, không chứa private key. Shell con kế thừa môi trường của shell cha tại thời điểm khởi chạy; hai terminal vì thế có thể trỏ tới hai socket khác nhau.

Từ góc nhìn vận hành, hãy ghi đủ ba thông tin: máy đang đứng, user đang chạy và socket đang dùng. Câu “tôi đã add key rồi” thiếu thông tin nếu thao tác add diễn ra ở một terminal khác hoặc trước khi agent được thay thế.

### Host trust và authorization remote

Ba câu hỏi độc lập phải có câu trả lời:

| Câu hỏi | Thành phần liên quan | Agent giải quyết đến đâu? |
|---|---|---|
| Tôi đang kết nối đúng server? | Host key, known_hosts, cơ chế xác minh của tổ chức | Không thay thế việc xác minh server |
| Tôi có thể chứng minh sở hữu user key? | Private key hoặc agent thực hiện chữ ký | Cung cấp khả năng ký theo điều kiện của identity |
| User/key này có được phép đăng nhập? | sshd, authorized_keys, chứng chỉ, chính sách tài khoản | Không tự cấp quyền trên server |

Một key có trong agent vẫn có thể bị server từ chối. Ngược lại, một key đã bị gỡ khỏi agent có thể vẫn được sử dụng bằng file private trên đĩa hoặc từ một agent khác. Khi điều tra, không gộp các lớp này thành một lỗi chung “SSH hỏng”.

## 2. Kiểm kê trước khi thay đổi

Mở terminal Ubuntu của tài khoản đang sử dụng SSH, chạy:

```bash
hostname
id -un
ssh -V
printf 'SSH_AUTH_SOCK=%s\n' "${SSH_AUTH_SOCK-}"
ssh-add -l
```

Lệnh `ssh -V` có thể ghi phiên bản ra stderr; đây không phải dấu hiệu lỗi chỉ vì cách hiển thị khác các lệnh còn lại. Ghi lại phiên bản để đối chiếu với man page cục bộ:

```bash
man ssh-agent
man ssh-add
man ssh_config
```

Tài liệu upstream mới có thể mô tả tính năng chưa có trên bản Ubuntu đang dùng. Với hệ thống được quản lý, không tự nâng gói chỉ vì một ví dụ đòi hỏi tùy chọn mới; trước hết xác định phiên bản và phương án phù hợp chính sách.

### Đọc ba trạng thái cơ bản

| Quan sát | Kết luận tạm thời | Bước tiếp theo |
|---|---|---|
| Biến socket rỗng, công cụ báo không liên lạc được agent | Shell chưa biết một endpoint dùng được | Tìm cách khởi tạo môi trường đúng của phiên đăng nhập |
| Có socket path nhưng liên lạc thất bại | Có thể path cũ, sai quyền hoặc agent đã dừng | Xác định chủ sở hữu và vòng đời endpoint |
| Công cụ báo agent không có identity | Đã liên lạc được agent nhưng chưa thấy key | Nạp đúng key nếu công việc cần |
| Có danh sách fingerprint | Agent trả về identity | Đối chiếu fingerprint; chưa kết luận đăng nhập được |

Với `ssh-add` của OpenSSH, exit status 2 biểu thị không liên lạc được agent; status 1 là thao tác không thành công. Khi chạy chẩn đoán thủ công có thể quan sát ngay sau lệnh:

```bash
ssh-add -l
printf 'ssh-add exit=%s\n' "$?"
```

Đừng bật `set -e` rồi dùng việc script dừng như bằng chứng agent hỏng: agent rỗng cũng có thể khiến phép liệt kê không trả status thành công. Đọc cả thông báo và trạng thái. [Exit status của ssh-add](https://man.openbsd.org/ssh-add#EXIT_STATUS).

### Một process đang chạy chưa phải endpoint của shell

`pgrep` thấy tiến trình có tên agent không chứng minh shell hiện tại dùng được nó. Không chọn PID ngẫu nhiên để gán vào `SSH_AGENT_PID`; biến này cũng không phải cơ chế phổ quát cho mọi agent desktop.

Tương tự, một đường dẫn trông giống socket không chứng minh đó là agent bạn muốn dùng. Không quét toàn bộ máy rồi tự gắn vào socket tìm thấy. Với agent do desktop quản lý, dùng cơ chế môi trường của phiên đăng nhập; với lab riêng, tạo agent có phạm vi rõ ràng như phần 4.

## 3. Agent dùng chung và các môi trường dễ gây nhầm

### Desktop và nhiều terminal

Một phiên desktop có thể chia sẻ cùng agent cho terminal, IDE và các công cụ Git. Gỡ identity ở một terminal có thể làm lần xác thực mới của ứng dụng khác thất bại. Khóa agent cũng tác động đến các client dùng chung endpoint đó.

Không tự thêm một dòng khởi động agent vô điều kiện vào `.bashrc` để xử lý mọi lỗi. Mỗi terminal có thể tạo thêm một agent rỗng, trong khi terminal cũ giữ identity khác. Kết quả là trạng thái khó giải thích và có tiến trình sống lâu hơn công việc.

Cách vận hành nên trả lời được: ai khởi động agent, ai xuất socket vào môi trường, ai nạp key và lúc nào agent dừng. Với workstation được tổ chức cấu hình sẵn, giữ cơ chế quản lý hiện có và dùng agent riêng cho phép thử có tác động.

### sudo không phải biện pháp sửa socket

Chạy `sudo ssh-add` có thể đổi user, mất biến socket hoặc tác động tới endpoint không mong muốn. Nó không phải cách chuẩn để “cho phép đọc key”. Trước khi thay quyền hay đổi user, xác định bạn đang quản lý identity của tài khoản nào.

Đừng dùng `chmod` mở rộng quyền socket hoặc copy môi trường agent sang tài khoản khác để vượt lỗi truy cập. Nếu một công việc cần tài khoản dịch vụ riêng, thiết kế identity và quyền của tài khoản đó theo yêu cầu thực tế.

### tmux, SSH nhiều tầng và container

Một tmux server sống lâu có thể giữ môi trường từ lần đăng nhập trước. Pane mới không nhất thiết nhận socket mới từ terminal bên ngoài. So sánh `SSH_AUTH_SOCK` và thử `ssh-add -l` ở cả hai phía trước khi thay cấu hình.

Trong một SSH session từ xa, biến socket có thể là endpoint forwarded. Chạy `ssh-add` tại đó có thể đang nói chuyện với agent ở laptop, không phải một agent trên server. Không dùng vị trí của terminal làm bằng chứng nơi lưu identity.

Mount socket vào container cũng là cấp khả năng sử dụng agent cho các tiến trình có quyền tương ứng trong container. Nó không chỉ “chia sẻ một file cấu hình”. Nếu build hoặc công cụ trong container không cần agent, không cấp socket chỉ để thuận tiện.

Các trường hợp này có cùng nguyên tắc chẩn đoán: theo dõi endpoint và chủ thể có quyền dùng nó, thay vì chỉ kiểm tra tên biến có tồn tại.

## 4. Tạo agent riêng cho một phiên thực hành

Thực hành thay đổi identity trên agent riêng giúp tránh ảnh hưởng agent desktop. Không cần thay shell startup file hoặc dừng các agent khác.

Từ Bash trong terminal cục bộ:

```bash
ssh-agent -t 30m bash --noprofile --norc
```

Bạn đang ở một Bash con. Trong shell con, kiểm tra:

```bash
printf 'LAB socket=%s\n' "${SSH_AUTH_SOCK-}"
ssh-add -l
```

Agent mới chưa có key là kết quả dự kiến. Tùy chọn `-t 30m` đặt lifetime mặc định cho identity nạp vào agent; nó không có nghĩa toàn bộ shell chỉ được chạy 30 phút. Agent ở command mode kết thúc khi command Bash tương ứng kết thúc. [Command mode và lifetime của ssh-agent](https://man.openbsd.org/ssh-agent).

### Chọn key lab đã có

Bài không yêu cầu tạo một key production mới. Dùng một key thực hành riêng đã được cấp và biết fingerprint. Nếu chưa có key, hoàn tất bước chuẩn bị key trong môi trường lab được quản trị trước khi làm các phần nạp hoặc đăng nhập; phần quan sát agent rỗng vẫn thực hiện được.

Đặt biến ngay bên trong Bash con:

```bash
LAB_KEY="$HOME/.ssh/id_ed25519_lab_admin"
test -f "$LAB_KEY" && test -f "$LAB_KEY.pub"
```

Nếu phép kiểm tra không thành công, dừng phần sử dụng key và sửa đường dẫn theo key lab thật. Không tự chọn key đầu tiên trong thư mục `.ssh`. Các biến shell ở terminal cha không tự truyền vào shell con nếu chúng không được export; việc gán biến trong shell con tránh sự phụ thuộc đó.

Đối chiếu fingerprint public key:

```bash
ssh-keygen -lf "$LAB_KEY.pub" -E sha256
```

Chỉ dùng public key cho thao tác kiểm tra fingerprint. Không dùng `cat` với private key để xác minh tên file.

### Kết thúc phiên agent riêng

Sau khi hoàn thành, thoát Bash con:

```bash
exit
```

Terminal trở lại môi trường cha. Agent được khởi chạy cho command này kết thúc theo vòng đời command. So sánh lại socket ở terminal cha nếu cần xác nhận đã trở về agent trước đó.

`ssh-agent -k` là một cách quản lý agent theo biến PID trong những mô hình khác, nhưng không phải lệnh “dọn tất cả agent”. Bài dùng command mode để không phải đoán PID và tránh tác động phiên khác.

## 5. Thêm, liệt kê và gỡ đúng identity

Các lệnh phần này chạy bên trong agent lab riêng. Nếu đã thoát, mở lại phiên như phần 4 và gán lại `LAB_KEY`.

### Thêm key với lifetime cụ thể

```bash
ssh-add -t 15m "$LAB_KEY"
```

Nhập passphrase khi được hỏi. Nếu key không có passphrase, lệnh có thể không hỏi; đừng xem việc không có lời nhắc là bằng chứng agent hoạt động sai. Với hardware-backed key, việc nạp và ký còn có thể phụ thuộc thiết bị, PIN và yêu cầu hiện diện người dùng.

Ở đây lifetime 15 phút của identity được nạp ghi đè mặc định 30 phút của agent lab cho lần nạp này. Chọn thời gian theo công việc thực tế, đừng kéo dài không giới hạn chỉ để tránh một lần nhập lại.

### Liệt kê và đối chiếu

```bash
ssh-add -l -E sha256
ssh-add -L
```

Dùng `-l` để đối chiếu fingerprint với file public; `-L` hiển thị public key. Không cần gửi toàn bộ output lên kênh chung nếu nó tiết lộ user, hostname hoặc comment nội bộ.

Không dùng comment làm định danh duy nhất. Hai key có thể có cùng comment; một key cũng có thể được đổi comment. Fingerprint của public key mới là dữ liệu phù hợp cho phép đối chiếu identity trong bài.

### Gỡ một key

```bash
ssh-add -d "$LAB_KEY.pub"
ssh-add -l
```

Lệnh gỡ nhắm vào identity tương ứng với public key được chỉ định. Nó không xóa file private/public, không sửa `authorized_keys` trên server và không ngắt các phiên SSH đã xác thực.

`ssh-add -D` gỡ mọi identity khỏi agent hiện tại. Chỉ dùng khi chủ động muốn làm rỗng một agent đã xác định rõ phạm vi, chẳng hạn agent lab riêng. Với agent dùng chung, chọn `-d` và fingerprint đã đối chiếu. [Các thao tác quản lý identity của ssh-add trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/ssh-add.1.html).

### Nạp lại không phải thao tác thu hồi

Sau khi gỡ, file private còn nguyên nên bạn có thể nạp lại. Ngược lại, một ứng dụng dùng `AddKeysToAgent` có thể tự nạp lại key từ đĩa khi xác thực. Nếu đang kiểm chứng chính sách, cần ghi cả cơ chế tự nạp này; một ảnh chụp danh sách agent rỗng chỉ phản ánh thời điểm chụp.

Việc thu hồi quyền cần được thực hiện ở nơi cấp quyền remote khi cần thiết. Agent quản lý khả năng ký trong runtime, không quản lý toàn bộ vòng đời tài khoản và authorization.


## 6. Agent là socket và quyền sử dụng, không phải bản sao private key

### Agent không gửi private key qua mạng

Trong mô hình bình thường, client gửi yêu cầu ký tới agent; agent trả chữ ký. Private key material không cần rời nơi agent đang chạy.

Điều này giảm việc copy private key lên bastion, nhưng không biến mọi nơi agent được forward thành đáng tin. Một tiến trình có quyền tiếp cận socket forwarded có thể yêu cầu agent ký bằng identity đang được phép.

### Môi trường quyết định socket nào được dùng

`SSH_AUTH_SOCK` thường trỏ tới Unix socket agent; `IdentityAgent` trong cấu hình SSH có thể chọn endpoint khác cho client. Một shell có biến này khác với shell không có, và một session SSH có thể nhận socket forwarded riêng.

Đọc:

```bash
printf 'SSH_AUTH_SOCK=%s\n' "${SSH_AUTH_SOCK-}"
ssh-add -l
env | grep '^SSH_'
```

Không in thông tin nhạy cảm ngoài path/socket cần chẩn đoán. Không gửi socket path cho host không tin cậy hoặc bind socket vào thư mục chia sẻ rộng chỉ để nhiều user dùng chung.

### Agent access là quyền trong local trust boundary

Nếu process khác cùng user hoặc một chủ thể có quyền kết nối socket nói chuyện được với agent, nó có thể yêu cầu ký theo khả năng của agent. Permissions của socket và isolation của user/session vì vậy quan trọng.

Agent không phải một UI kiểm soát tất cả yêu cầu. Passphrase được nhập khi add key bảo vệ việc nạp, không buộc mọi signature request sau đó hỏi lại, trừ khi identity được thêm với confirmation hoặc cơ chế phần cứng tương ứng.

### Timeout là giới hạn mềm hữu ích

Khi add:

```bash
ssh-add -t 30m "$HOME/.ssh/id_ed25519_lab_admin"
```

agent tự loại identity sau lifetime tương ứng nếu hỗ trợ đúng tùy chọn. Thời hạn này không thay việc gỡ public authorization ở server khi quyền lab kết thúc.

Agent khởi động với `-t` có thể đặt lifetime mặc định cho identity được add; ssh-add -t có thể đặt lifetime riêng. Ghi rõ bạn đang đặt giới hạn ở lớp nào. [Tài liệu ssh-agent](https://man.openbsd.org/ssh-agent), [tài liệu ssh-add](https://man.openbsd.org/ssh-add).

### Confirmation có điều kiện

```bash
ssh-add -c -t 30m "$HOME/.ssh/id_ed25519_lab_admin"
```

`-c` yêu cầu confirmation trước khi identity được dùng, thường cần ssh-askpass/desktop phù hợp. Trong môi trường headless, nó có thể không hoạt động theo kỳ vọng.

Confirmation popup không tự nói đầy đủ destination/path cho người dùng, và một malware có thể cố lừa tương tác. Không coi -c là giải pháp duy nhất cho agent forwarding không đáng tin.

### Lock/unlock agent

OpenSSH cung cấp thao tác khóa agent:

```bash
ssh-add -x
ssh-add -X
```

Các lệnh này bảo vệ việc agent sử dụng identity cho tới khi được mở khóa theo cơ chế hỗ trợ. Đọc trợ giúp phiên bản cục bộ; không chạy trên agent đang phục vụ nhiều cửa sổ/ứng dụng khác mà chưa biết tác động.

Lock agent không thu hồi public key remote và không xóa private key trên đĩa. Nó là trạng thái runtime của agent.

## 7. Destination constraints và key scope

### Vì sao cần constraints?

Nếu một key được forward qua bastion, destination constraint có thể giới hạn host/user/path mà agent cho phép key dùng tới, khi các phía hỗ trợ extension cần thiết.

Ví dụ khái niệm:

```bash
ssh-add -h "ssh-lab.example" \
  -h "ops@ssh-prod.example" \
  "$HOME/.ssh/id_ed25519_lab_admin"
```

Hai constraint trên cho phép dùng key từ máy gốc trực tiếp tới `ssh-lab.example`, hoặc trực tiếp tới `ssh-prod.example` với user `ops`. Chúng không cho phép đường forwarded `ssh-lab.example → ssh-prod.example`; đường đó cần thêm constraint cho chặng tương ứng như phần 9.

Đây chỉ là ví dụ cú pháp; dùng host key đã xác minh trong known_hosts và phiên bản hỗ trợ destination constraints. Không chạy nguyên hostname chưa được lab chuẩn bị.

`-h` của ssh-add ở đây là destination constraint, khác `-h` trợ giúp của nhiều công cụ khác. Đọc đúng man page trước khi copy lệnh.

### Constraints dựa trên host key, không chỉ tên

Agent cần đối chiếu destination với host key/known_hosts và đường SSH phù hợp. Một hostname đổi sang host key khác hoặc một alias chưa được mô tả có thể làm constraint không khớp hoặc cần cập nhật.

Không dùng wildcard rộng hơn nhu cầu chỉ vì kết nối test không qua. Xác minh host identity và path trước khi nới constraints.

### Constraints có yêu cầu phiên bản

Destination restrictions cần ssh-agent, ssh-add, ssh và sshd tương thích ở các phía liên quan trong trường hợp forwarding. Thiếu extension cần thiết có thể khiến key bị từ chối. Coi lỗi tương thích là điều cần chẩn đoán, không tự bỏ constraint để làm kết nối chạy được.

Tài liệu OpenSSH mô tả extension, per-hop constraints và giới hạn khi giao thức không đủ thông tin. [Agent restriction design](https://www.openssh.org/agent-restrict.html).

Destination constraints không biến host trung gian thành đáng tin. Kẻ kiểm soát host đã được phép có thể chuyển tiếp quyền truy cập socket qua kênh khác; giới hạn đích xác thực vẫn có vai trò, nhưng đường đi không phải bằng chứng tuyệt đối về nơi tiến trình yêu cầu ký đang chạy.

### Giới hạn khi dùng agent cho chữ ký khác SSH auth

Destination restrictions được thiết kế cho SSH user authentication. Key bị giới hạn theo cách này không phải một công cụ ký đa mục đích: thiết kế OpenSSH nêu giới hạn không dùng được chúng cho SSH signatures qua ssh-keygen hoặc thao tác CA. Đừng diễn giải điều đó thành việc các phép ký khác được tự do bỏ qua constraint.

Nếu key dùng cho nhiều mục đích ký, tách identity và giao thức. Không dựa vào một constraint SSH để tuyên bố tất cả chữ ký khác cũng được giới hạn cùng cách.

### Đối chiếu constraint ở agent

Sau khi add, xem danh sách:

```bash
ssh-add -l
ssh-add -L
```

Các lệnh này giúp thấy identity/public material, nhưng output ngắn không luôn hiển thị toàn bộ constraint theo cách dễ đọc. Ghi lại lệnh add, phiên bản và mục tiêu để audit.

Không dùng việc key xuất hiện trong -l làm bằng chứng constraint đã được kiểm tra. Phép thử đúng là thử các destination/path được phép và một số destination ngoài phạm vi trong lab có kiểm soát, nếu chính sách cho phép.

## 8. Forwarding: rủi ro và lựa chọn thay thế

### Client bật forwarding

```bash
ssh -A bastion.example
```

hoặc:

```sshconfig
Host bastion.example
    ForwardAgent yes
```

khiến remote host có thể truy cập agent socket được forward. Người có khả năng dùng socket có thể yêu cầu ký bằng các identity được agent cung cấp. Họ không lấy được private key bytes trực tiếp, nhưng khả năng xác thực bằng key có thể đủ nguy hiểm. [Cảnh báo của ssh về agent forwarding](https://man.openbsd.org/ssh).

Không đặt `ForwardAgent yes` trong `Host *` nếu chỉ một bastion đã được phê duyệt cần dùng.

### Server cho phép forwarding theo mặc định có thể cần đánh giá

sshd_config có `AllowAgentForwarding`; cấu hình server có thể cho phép hoặc từ chối. Tắt server forwarding không làm một user có shell không thể tự dựng mọi loại forwarder khác nếu họ có quyền chạy chương trình; đây là một chính sách giảm bề mặt, không phải ranh giới duy nhất. [Tài liệu AllowAgentForwarding](https://man.openbsd.org/sshd_config#AllowAgentForwarding).

Key authorized_keys có thể dùng `no-agent-forwarding` hoặc `restrict` cho identity không cần forwarding. Không thêm tùy chọn vào key tương tác nếu người dùng hợp pháp cần forwarding.

### ProxyJump thường giữ agent ở client

```bash
ssh -a -J bastion.example ops@ssh-prod.example
```

ProxyJump tạo đường chuyển tiếp kết nối; client vẫn thực hiện user authentication tới đích theo cấu hình identity, không nhất thiết cấp agent socket cho bastion.

Lệnh trên diễn đạt lựa chọn đường đi; cần kiểm tra cấu hình riêng của jump host và target để chắc forwarding đều tắt, như ví dụ đầy đủ ở phần 10.

Nó không làm bastion trở thành một thành phần không quan trọng: host trust, routing, logging và policy vẫn cần kiểm tra. Nhưng nó có thể giảm nhu cầu ForwardAgent.

Nếu môi trường yêu cầu một hop server thực hiện SSH client từ xa theo policy, đánh giá agent forwarding/constraints riêng; không thay một thiết kế đặc thù bằng ProxyJump chỉ vì tên lệnh ngắn hơn.

### Người dùng trên bastion không đồng nghĩa attacker toàn host

Rủi ro agent forwarding phụ thuộc quyền bypass permission tới socket, daemon/host integrity và user isolation. Không tuyên bố bất kỳ user nào trên bastion chắc chắn dùng được agent; cũng không giả định một server đã tin cậy chỉ vì nó là bastion.

Ghi threat model thực tế: ai có shell, ai có quyền root, socket nằm ở đâu, host có bị quản lý/giám sát không và agent có identity nào.

### Giảm identity được forward

Cách đơn giản nhất là không add key nhạy cảm vào agent dùng cho đường forward. Tách agent theo môi trường hoặc dùng destination-constrained key khi phiên bản/hệ thống hỗ trợ.

Một key lab hết hạn/gỡ khỏi agent sau ca giúp giảm phạm vi. Đừng dùng ssh-add -D trên agent chung để đạt mục tiêu này.



## 9. Destination constraints theo từng chặng

Phần này là bài thực hành tùy chọn cho lab có OpenSSH tương thích. Không thay thế bằng cách bỏ `-h` khi gặp lỗi. Nếu chưa chuẩn bị host key và quyền remote, chỉ phân tích sơ đồ và các kết quả dự kiến.

### Sơ đồ và mục tiêu cụ thể

Giả sử có ba máy:

| Máy | Vai trò | User dùng trong bài |
|---|---|---|
| Laptop Ubuntu | Nơi chạy agent riêng và giữ file private key | User cục bộ của người học |
| `bastion.lab.example` | Host được phép nhận forwarded agent | `ops` |
| `app.lab.example` | Server ứng dụng lab | `deploy` |

Mục tiêu: key lab được dùng để vào bastion, rồi từ bastion xác thực tới ứng dụng. Không cấp quyền dùng key đi thẳng từ laptop tới ứng dụng trong bộ constraint minh họa này.

```text
Máy gốc ── user ops ──> bastion.lab.example
                           │
                           └── user deploy ──> app.lab.example
```

Public key lab phải được cấp đúng quyền trên các tài khoản cần thử. Nếu server không cấp quyền cho key thì một lần thất bại chưa chứng minh constraint đã hoạt động. Muốn thử từ chối do constraint, cần phân biệt được nó với từ chối do authorization.

### Chuẩn bị host trust trước khi nạp

Agent nhận thông tin host key từ quá trình `ssh-add` giải tên đích qua known_hosts. Không chỉ thêm hostname vào lệnh rồi mong agent tự xác minh server sau đó.

Lab cần có sẵn các host key đã đối chiếu fingerprint qua kênh quản trị đáng tin. `ssh-keyscan` nếu dùng chỉ thu thập dữ liệu được mạng trả về; nó không tự chứng minh host đó là server hợp pháp. Không tự động append mọi key nhận được từ mạng để làm ví dụ chạy qua.

Nếu tên alias, cổng khác 22, HostKeyAlias hoặc host certificate được sử dụng, kiểm tra quy tắc tra cứu của phiên bản thực tế và dữ liệu known_hosts tương ứng. Không suy rằng alias trong `~/.ssh/config` sẽ được `ssh-add` diễn giải y hệt một lần chạy `ssh`.

### Nạp key có hai chặng được phép

Trong một agent lab riêng, với một key dành cho forwarding:

```bash
LAB_FORWARD_KEY="$HOME/.ssh/id_ed25519_lab_forward"

ssh-add -H "$HOME/.ssh/known_hosts" \
  -h 'ops@bastion.lab.example' \
  -h 'bastion.lab.example>deploy@app.lab.example' \
  -t 15m "$LAB_FORWARD_KEY"
```

Đọc bộ constraint như một tập các chặng được phép:

- `ops@bastion.lab.example`: từ máy gốc tới bastion với user `ops`.
- `bastion.lab.example>deploy@app.lab.example`: dùng qua bastion tới ứng dụng với user `deploy`.
- Không có `deploy@app.lab.example` riêng lẻ: đường trực tiếp từ gốc tới ứng dụng chưa được cấp trong ví dụ.
- Không có chặng từ bastion tới một host thứ ba: key không được cấp quyền dùng theo đường đó.

Các constraint là các quyền cho từng chặng, không phải một danh sách thứ tự lệnh được phép chạy. Đối với đường nhiều chặng, từng chặng cần được cho phép. Trường user sau `>` là user ở đích; đừng tự đặt cú pháp source-user không được tài liệu hỗ trợ.

Dấu `>` nằm trong dấu nháy đơn là bắt buộc ở đây để Bash không hiểu nó như toán tử chuyển hướng output. Nếu bỏ nháy, shell có thể xử lý câu lệnh theo nghĩa khác trước khi `ssh-add` nhận đối số.

Destination constraints xuất hiện từ OpenSSH 8.9; hỗ trợ forwarding còn phụ thuộc các thành phần client/server liên quan. Phiên bản cao hơn là điều cần kiểm tra, không phải bằng chứng đủ cho mọi agent của bên thứ ba. [Cú pháp và yêu cầu của destination constraints](https://man.openbsd.org/ssh-add#h).

### Xác định tiêu chí trước khi thử

| Phép thử bằng đúng key lab | Kết quả mục tiêu | Điều kiện để kết luận |
|---|---|---|
| Gốc → `ops@bastion` | Thành công nếu policy cho phép | Không dùng key/phương thức dự phòng |
| Qua bastion → `deploy@app` | Thành công | Đúng forwarded agent và đúng host keys |
| Gốc → `deploy@app` | Bị agent từ chối dùng key | Không để client đọc private key từ đĩa |
| Qua bastion → user khác trên app | Bị từ chối theo phạm vi user | Lab có cách phân biệt với lỗi quyền remote |
| Qua một đường chưa cấp | Bị từ chối dùng identity | Đường test được quản trị cho phép và không dùng agent khác |

Không cần thực hiện mọi ca âm trên hệ thống thật. Trong lab thiếu tài khoản hoặc host bổ sung, ghi “chưa kiểm chứng” cho ca đó. Một bảng kết quả trung thực có giá trị hơn việc suy đoán từ một lần login thành công.

### Không dùng một bản private key trên đĩa để vô hiệu hóa phép thử

Agent chỉ kiểm soát yêu cầu gửi tới nó. Client vẫn đọc được một bản private key không bị giới hạn trên đĩa thì có thể ký qua đường đó. Vì thế một lần đăng nhập thành công không tự chứng minh agent đã chấp nhận.

Phần 12 đưa cách chọn public key file để yêu cầu client tìm private identity tương ứng trong agent. Không di chuyển hoặc xóa private key chỉ để thử constraint. Với certificate, hardware key và hệ thống có nhiều phương thức xác thực, cần thêm cấu hình lab tương ứng trước khi rút kết luận.

### Host key là căn cước của đích

Trong triển khai dùng host key thông thường, hai máy chia sẻ cùng một host private key làm giảm khả năng phân biệt chúng theo cách mong muốn. Đừng nhân bản host private key khi clone máy chỉ để tránh cập nhật known_hosts.

Thay host key, thay tập key mà server trình bày hoặc luân chuyển CA có thể yêu cầu nạp lại bộ constraint sau khi xác minh thông tin mới. Không chữa bằng `StrictHostKeyChecking=no` hoặc xóa bừa mọi entry known_hosts.

Destination constraints vẫn là cơ chế ủy quyền có giới hạn. Nó không chứng minh bastion sạch malware, không thay thế logging ở ứng dụng và không cho phép bỏ qua quyền tài khoản remote.

## 10. Chọn cấu hình client theo nhu cầu

### Bốn tùy chọn giải quyết bốn việc khác nhau

| Tùy chọn | Câu hỏi nó trả lời |
|---|---|
| `ForwardAgent no` | Có mở quyền truy cập agent cho đầu xa của kết nối này không? |
| `IdentityAgent none` | Client SSH này có sử dụng agent để xác thực không? |
| `IdentitiesOnly yes` | Client có giới hạn identity chào theo cấu hình identity không? |
| `AddKeysToAgent no` | Client có tự nạp key từ file vào agent không? |

`ForwardAgent no` vẫn cho phép client dùng agent ở máy gốc để xác thực. `IdentityAgent none` không xóa key khỏi agent. `IdentitiesOnly yes` không lọc toàn bộ agent được forward chỉ còn một key.

Trên các phiên bản hỗ trợ, `ForwardAgent` còn có thể chỉ rõ socket thay vì chỉ `yes/no`. Khi đó socket được forward cần được xác định riêng với endpoint xác thực của client. Đừng kết luận agent được forward chỉ từ cấu hình `IdentityAgent`.

### Mặc định tắt, ngoại lệ viết rõ

Với workflow thật sự cần chạy SSH client trên bastion:

```sshconfig
Host lab-forward
    HostName bastion.lab.example
    User ops
    IdentityFile ~/.ssh/id_ed25519_lab_forward
    IdentitiesOnly yes
    ForwardAgent yes
    AddKeysToAgent no

Host *
    ForwardAgent no
```

Đây là đoạn cấu hình minh họa để ghép có chủ đích vào file tin cậy, không phải lệnh ghi đè toàn bộ `~/.ssh/config`. Giữ lại các tùy chọn hiện có và kiểm tra hiệu lực cuối cùng.

Phần lớn tùy chọn SSH lấy giá trị đầu tiên đã nhận. Vì thế đặt ngoại lệ cụ thể trước mặc định chung; đừng coi block nằm cuối luôn ghi đè block trước. Một số tùy chọn như `IdentityFile` có tính cộng dồn, nên vẫn cần xem toàn bộ danh sách hiệu lực. [Cách đọc ssh_config trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/ssh_config.5.html).

### Xem cấu hình thực tế

```bash
ssh -G lab-forward |
  grep -E '^(hostname|user|forwardagent|identityagent|identitiesonly|identityfile|addkeystoagent|controlmaster|controlpath) '
```

`ssh -G` in cấu hình sau xử lý; nó không thực hiện phép xác thực remote. Với file cấu hình có `Match exec`, quá trình đánh giá có thể chạy lệnh được khai báo. Chỉ kiểm tra cấu hình bạn tin cậy, không tải file lạ rồi dùng nó như dữ liệu thụ động.

Nếu output khác mong đợi, tìm nguồn giá trị trong các file và Include được phép quản trị. Không tự ghép thêm nhiều tùy chọn mâu thuẫn rồi hy vọng lần cuối sẽ thắng.

### ProxyJump với forwarding tắt ở cả hai host

Nếu mục tiêu là từ laptop quản trị app qua bastion, cấu hình sau thường tránh nhu cầu đưa agent lên bastion:

```sshconfig
Host lab-jump
    HostName bastion.lab.example
    User ops
    IdentityFile ~/.ssh/id_ed25519_lab_bastion
    IdentitiesOnly yes
    ForwardAgent no
    AddKeysToAgent no

Host lab-app
    HostName app.lab.example
    User deploy
    ProxyJump lab-jump
    IdentityFile ~/.ssh/id_ed25519_lab_app
    IdentitiesOnly yes
    ForwardAgent no
    AddKeysToAgent no

Host *
    ForwardAgent no
```

Kết nối:

```bash
ssh lab-app
```

Laptop thực hiện xác thực tới đích qua đường vận chuyển do jump host cung cấp. Không cần copy private key lên bastion. Kiểm tra cả hai tên:

```bash
ssh -G lab-jump | grep '^forwardagent '
ssh -G lab-app | grep '^forwardagent '
```

Jump host cần policy cho phép chuyển tiếp TCP phù hợp để thiết lập đường tới app. Nếu server cấm đường này, xử lý với quản trị viên theo quyền đã cấp; không đổi policy forwarding toàn server chỉ vì muốn câu lệnh kết nối thành công.

Tùy chọn trên lệnh target không nhất thiết được áp dụng y hệt cho quá trình kết nối jump host. Cấu hình riêng cho từng host làm ý định rõ ràng hơn. [ProxyJump và tùy chọn client](https://man.openbsd.org/ssh_config#ProxyJump).

### Tránh kết luận từ kết nối được tái sử dụng

Nếu ControlMaster/ControlPath tái sử dụng một kết nối đã có, thay đổi file config không làm mọi thuộc tính của kết nối đang sống được thương lượng lại. Một shell mới có thể vẫn đi qua transport cũ.

Cho phép thử riêng, dùng kết nối không ghép kênh:

```bash
ssh -a -o ControlMaster=no -o ControlPath=none lab-app
```

Nếu kiểm thử ProxyJump, bảo đảm jump host cũng không tái sử dụng một master ngoài ý muốn, chẳng hạn bằng cấu hình lab riêng với `ControlPath none` ở cả hai block. Không đóng master dùng chung của đồng nghiệp hoặc ứng dụng khác chỉ để làm sạch phép thử.

Mục tiêu là kiểm chứng một kết nối mới theo cấu hình đã biết. Ghi rõ nếu kết quả thuộc một session đã tồn tại từ trước.


## 11. Giới hạn ở server và từng authorized key

Phần này dành cho người có quyền quản trị server lab. Người chỉ có tài khoản SSH thông thường vẫn học được mô hình và thực hiện các phép quan sát; không cần sửa sshd để hoàn thành phần quản lý agent cục bộ.

### AllowAgentForwarding

Ví dụ chính sách theo user trong cấu hình sshd đã được quản lý:

```sshdconfig
Match User deploy
    AllowAgentForwarding no
```

Nó từ chối yêu cầu agent forwarding do SSH cung cấp cho user phù hợp. Nó không cấm client dùng agent ở laptop để xác thực vào user đó.

Đặt block đúng vị trí và xem phạm vi các block `Match` tiếp theo. Không append đoạn cấu hình vào cuối một file mà không xem ngữ cảnh, Include và giá trị hiệu lực. Chính sách đang áp dụng còn có thể phụ thuộc user, địa chỉ nguồn hoặc các điều kiện khác.

`DisableForwarding yes` mạnh hơn: nó tắt nhiều loại forwarding, gồm TCP, Unix socket, X11 và agent. Vì ProxyJump thường cần đường TCP qua bastion, dùng tùy chọn này để giải quyết riêng agent có thể làm hỏng một đường quản trị hợp pháp. [Các điều khiển forwarding của sshd](https://man.openbsd.org/sshd_config#DisableForwarding).

### Tùy chọn trên một public key

Nếu muốn một key cụ thể không được yêu cầu agent forwarding, authorized_keys hỗ trợ tiền tố:

```text
no-agent-forwarding ssh-ed25519 <PUBLIC_KEY_BASE64> lab-key
```

Dòng trên là mẫu cấu trúc, không phải public key hoàn chỉnh để dán nguyên vào server. Giữ đúng key thực tế và các tùy chọn đã có; không tạo thêm một dòng key không hạn chế trong cùng nguồn authorization vì có thể làm mất mục tiêu của chính sách.

`restrict` là một nhóm hạn chế rộng hơn, ảnh hưởng thêm các khả năng như forwarding khác, PTY và user rc. Nó hữu ích cho một số key tự động hóa nhưng không phải từ đồng nghĩa của `no-agent-forwarding`. Đọc các cờ của phiên bản server trước khi áp dụng cho tài khoản tương tác. [Định dạng và các tùy chọn authorized_keys](https://man.openbsd.org/sshd#AUTHORIZED_KEYS_FILE_FORMAT).

Chính sách key cần được kiểm thử bằng đúng key đó. Một lần login bằng key khác không chứng minh tiền tố của key vừa chỉnh đã có tác dụng.

### Kiểm tra trước khi áp dụng

Sau một thay đổi được phép trên lab:

```bash
sudo /usr/sbin/sshd -t
```

Lệnh thành công không in lỗi là kiểm tra cú pháp và các điều kiện liên quan, chưa phải kiểm chứng mọi luồng đăng nhập. Để xem cấu hình theo một kết nối ví dụ:

```bash
sudo /usr/sbin/sshd -T \
  -C user=deploy,addr=192.0.2.10,host=client.lab.example |
  grep -E '^(allowagentforwarding|disableforwarding|allowtcpforwarding) '
```

`192.0.2.10` chỉ là địa chỉ minh họa. Thay đúng địa chỉ nguồn mà server thấy; qua jump host có thể khác IP laptop. Tham số `host` là tên nguồn phục vụ đối chiếu điều kiện, không phải hostname của server đích. Nếu policy dùng điều kiện khác như địa chỉ/cổng local, đưa cả dữ kiện đó vào phép kiểm tra.

Chỉ reload khi có thay đổi thật sự cần áp dụng và đã kiểm tra thành công. Trên Ubuntu thông dụng, dịch vụ được quản lý bằng `ssh.service`; kiểm tra tên unit của môi trường đang dùng. Giữ phiên quản trị hiện tại, có đường console/phục hồi và thử kết nối mới trước khi đóng phiên cũ. Tài liệu Ubuntu hướng dẫn kiểm tra cấu hình trước khi thay đổi dịch vụ. [Quản lý OpenSSH server trên Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

Không cần reload server chỉ để thử `ForwardAgent no` ở client. Cũng không cần sửa server đang hoạt động cho một bài thực hành chỉ có mục tiêu quan sát.

### Hiểu giới hạn của policy server

Một user được chạy chương trình tùy ý có thể dựng cơ chế relay riêng ngoài tính năng agent forwarding của sshd. Vì vậy cấu hình trên là một lớp chính sách đối với tính năng SSH, không phải sandbox hoàn chỉnh cho mọi chương trình của user.

Nếu môi trường cần ngăn di chuyển quyền ký giữa các vùng tin cậy, phải xem cả quyền chạy lệnh, isolation, mạng và agent mà người dùng được cấp. Không dùng một dòng sshd_config để khẳng định mọi đường chuyển tiếp đã bị loại bỏ.

## 12. Kiểm thử mà không bị phương thức dự phòng che khuất

### Phân biệt bốn phép kiểm tra

| Phép kiểm tra | Nó có thể chứng minh | Nó chưa chứng minh |
|---|---|---|
| `ssh-add -l` | Agent trả danh sách identity nhìn thấy | Key được phép ký cho một đích |
| `ssh -G` | Giá trị cấu hình client hiệu lực | Server chấp nhận policy hoặc key |
| Một login thành công | Một đường xác thực và quyền remote đã đủ | Đường đó chắc chắn dùng agent được xét |
| Một login thất bại | Kết nối không hoàn tất theo điều kiện thử | Lỗi chắc chắn do constraint |

Phép thử cần có nhận diện key, endpoint, phương thức và đường đi. Kết quả không đủ dữ kiện nên ghi chưa kết luận, không ép về PASS hoặc FAIL.

### Phép thử chỉ dùng agent với key thường trong lab

Giả sử agent riêng đã nạp đúng một software key Ed25519 lab, public key được cấp cho `ops@bastion.lab.example` và host key đã xác minh. File `.pub` hiện hữu, còn client không được đọc file private thông qua cấu hình nào khác trong phép thử.

Trong shell lab:

```bash
LAB_KEY="$HOME/.ssh/id_ed25519_lab_admin"

ssh -vvv -F /dev/null \
  -o IdentityAgent="$SSH_AUTH_SOCK" \
  -o IdentitiesOnly=yes \
  -o AddKeysToAgent=no \
  -o ForwardAgent=no \
  -o ControlMaster=no \
  -o ControlPath=none \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  -o BatchMode=yes \
  -o StrictHostKeyChecking=yes \
  -i "$LAB_KEY.pub" \
  ops@bastion.lab.example true
```

Ý nghĩa của các điều kiện trong phép thử này:

- Chọn file public để client tìm identity private tương ứng trong agent; không chỉ định file private.
- `-F /dev/null` bỏ phụ thuộc vào cấu hình client cá nhân/hệ thống cho phép thử này. Dùng hostname, user và cổng thật của lab, không dùng alias vốn chỉ tồn tại trong file config.
- `IdentityAgent` chọn socket của agent lab. Các tùy chọn khác ngăn tự nạp và tránh dùng lại master.
- Chỉ cho phép xác thực public key, tránh một lần nhập password thành công che việc agent đã từ chối.
- Host key phải đã biết; không tự chấp nhận host mới chỉ để hoàn tất bài.

Cách chọn public key file và private identity tương ứng trong agent được mô tả ở `IdentityFile`. `-i private-file` một mình không phân biệt được chữ ký do agent hay đọc file, vì client có thể dùng key khớp trong agent. [IdentityFile và IdentitiesOnly](https://man.openbsd.org/ssh_config#IdentityFile).

Đây là phép thử cho lab public-key đơn thuần. Server yêu cầu MFA, hai public keys hoặc một phương thức bổ sung sẽ không hoàn tất với tập tùy chọn này; không bỏ MFA để biến nó thành PASS. Key yêu cầu confirmation hoặc tương tác phần cứng cũng cần môi trường tương tác được thiết kế riêng; `BatchMode` không bảo đảm mọi kiểu agent sẽ bỏ qua UI của chính nó.

### Kiểm tra gỡ key và lifetime

Trong cùng agent lab, sau một lần thành công theo điều kiện trên:

```bash
ssh-add -d "$LAB_KEY.pub"
ssh-add -l
```

Lặp lại đúng phép thử. Với lab đã kiểm soát các đường ký, lần mới phải không thể dùng identity vừa gỡ. Nếu vẫn thành công, dừng kết luận và tìm đường xác thực thực sự: agent khác, key khác, certificate, file private được đọc ở nơi khác hoặc kết nối master chưa được loại khỏi phép thử.

Để quan sát lifetime, có thể nạp key lab với thời hạn ngắn:

```bash
ssh-add -t 1m "$LAB_KEY"
ssh-add -l
```

Ghi thời điểm nạp và kiểm tra lại sau khi thời hạn đã qua. Dùng phép đăng nhập mới theo cùng điều kiện. Đừng mở lại key bằng phương thức fallback rồi gọi đó là thất bại của lifetime.

Một SSH session đã xác thực trước khi key hết hạn thường vẫn hoạt động vì chữ ký xác thực ban đầu đã hoàn tất. Lifetime không phải thời gian sống của session, không phải thời hạn tài khoản và không tự hủy các tác vụ remote đã bắt đầu.

### Kiểm tra forwarding tắt

Tạo kết nối mới, không dùng master:

```bash
ssh -a -o ControlMaster=no -o ControlPath=none lab-jump
```

Trong shell trên bastion:

```bash
hostname
id -un
printf 'REMOTE socket=%s\n' "${SSH_AUTH_SOCK-}"
```

Nếu không có agent nào khác được thiết lập ở remote, biến socket thường không có endpoint forwarded của kết nối này. Nếu vẫn có socket, xác định nguồn: profile của user có thể trỏ tới agent cục bộ remote hoặc môi trường cũ. Chỉ nhìn thấy biến không đủ để tuyên bố client đã forward.

Không xóa socket remote để làm biến rỗng. Không chạy `ssh-add -D` từ remote: nếu endpoint đó là forwarded agent, bạn có thể gỡ identity trong agent ở máy gốc.

### Kiểm tra forwarding được phép

Chỉ dùng agent riêng đã giới hạn identity và host lab đã phê duyệt:

```bash
ssh -A -o ControlMaster=no -o ControlPath=none lab-forward
```

Trên bastion, kiểm tra hostname, user, socket và `ssh-add -l`. Việc liệt kê không xuất private key, nhưng vẫn tiết lộ public identity và có thể bị lọc theo constraint. Không giả định danh sách sẽ luôn giống hệt máy gốc.

Để thử chặng bastion → app bằng agent, chuẩn bị trước một bản public key lab trên bastion, chẳng hạn `~/.ssh/id_ed25519_lab_forward.pub`. Chỉ public key được đưa lên; không copy private key. Với software key thường, có thể áp dụng các tùy chọn cô lập tương tự phép thử phía trên, chọn `.pub`, socket remote hiện tại và user `deploy` của app.

Đích app phải được xác minh host key từ góc nhìn client đang chạy trên bastion. Destination constraints tại máy gốc không thay thế bước host trust của SSH client remote.

Ghi riêng ba kết quả: đăng nhập bastion, endpoint forwarded đã được nhận diện, và xác thực chặng app. Nếu app thất bại, đừng gộp tất cả thành “forwarding không chạy”.

### Đọc log tối thiểu cần thiết

`ssh -vvv` giúp phân biệt key được chào, server đồng ý thử public key, agent ký hay từ chối và phương thức cuối cùng. Câu chữ log thay đổi theo phiên bản; hãy theo dõi fingerprint và trình tự thay vì tìm duy nhất một dòng cố định.

Log debug có thể chứa tên user, host, đường dẫn và thông tin hạ tầng. Khi chia sẻ để hỗ trợ, lọc dữ liệu không cần thiết theo chính sách, giữ fingerprint cần đối chiếu và các dòng lỗi liên quan. Không chèn passphrase hay private key vào log.

Không chạy lại mọi phép thử trên nhiều server chỉ để có thêm log. Bắt đầu từ ca lab nhỏ có kết quả mục tiêu rõ ràng.

## 13. Chẩn đoán theo triệu chứng

### Không liên lạc được agent

Bắt đầu bằng máy, user và socket. Biến không được thiết lập khác với socket cũ hoặc sai quyền. Nếu đang ở tmux, so sánh môi trường trong và ngoài tmux. Nếu vừa chuyển user hoặc dùng sudo, quay về đúng tài khoản trước khi kết luận.

Không sửa bằng `killall ssh-agent`, xóa mọi socket trong thư mục tạm hoặc tạo agent vô điều kiện ở mọi shell. Những thao tác đó làm mất ngữ cảnh và có thể phá phiên đang dùng hợp pháp.

### Agent không có identity

Đây là trạng thái hợp lệ của agent mới hoặc sau khi hết lifetime. Kiểm tra đúng file lab, fingerprint và việc nạp có thành công không. Nếu identity tự xuất hiện lại, kiểm tra ứng dụng nạp key, cơ chế desktop và `AddKeysToAgent`.

Không nạp tất cả key mặc định để thử may mắn. Chọn identity đúng cho công việc sẽ giảm cả nhầm lẫn và số lần chào key tới server.

### Agent refused operation

Thông báo này có thể liên quan khóa agent, confirmation không được chấp nhận, thiết bị phần cứng, ràng buộc đích hoặc khả năng tương thích. Không tự suy rằng passphrase sai và không bỏ constraint ngay.

Khoanh vùng bằng một thao tác lab được phép, một identity đã biết và một đích đã chuẩn bị. Nếu có `-c`, xác định môi trường askpass thực sự sẵn sàng. Nếu có hardware key, kiểm tra yêu cầu của thiết bị. Nếu có `-h`, đối chiếu host keys, từng chặng và user.

### Too many authentication failures

Client có thể chào nhiều identity trước khi tới key cần dùng, chạm giới hạn thử của server. Kiểm tra danh sách agent và identity trong cấu hình; dùng `IdentityFile` cụ thể cùng `IdentitiesOnly yes` khi thích hợp.

Không tăng giới hạn xác thực toàn server làm giải pháp đầu tiên cho một client chào sai key. Cũng không hiểu `IdentitiesOnly` là cách làm sạch agent hoặc giới hạn danh sách key được forward.

### Đăng nhập được nhưng không có forwarded agent

Đăng nhập và forwarding là hai bước khác nhau. Kiểm tra hiệu lực `ForwardAgent` ở client, agent nguồn có hoạt động không, policy server và tùy chọn key. Đảm bảo phép thử dùng kết nối mới.

Nếu chỉ cần đi tới server tiếp theo từ laptop, xem ProxyJump có đáp ứng được yêu cầu không. Không bật forwarding toàn cục chỉ vì lần đầu dùng `ssh -A` chưa thấy socket.

### Sửa config nhưng hành vi không đổi

Đọc `ssh -G` cho đúng alias; xem thứ tự block, Include và giá trị đầu tiên đã nhận. Kiểm tra ControlMaster. Với server, kiểm tra `sshd -T -C` cho đúng dữ kiện kết nối và phân biệt file đã sửa với cấu hình dịch vụ đang chạy.

Không thêm nhiều block lặp cùng tùy chọn mà chưa biết block nào có hiệu lực. Mỗi thay đổi tiếp theo nên giải thích được một quan sát cụ thể.

### Key hết hạn hoặc đã gỡ nhưng session vẫn chạy

Đây không phải bằng chứng agent phớt lờ yêu cầu. Tạo một kết nối mới được kiểm soát để kiểm tra khả năng xác thực. Nếu yêu cầu là ngắt truy cập hiện có hoặc thu hồi quyền lâu dài, đó là thao tác khác cần xử lý ở server và các phiên liên quan.


## 14. Quy trình thực hành và ghi nhận kết quả

Bài thực hành chia thành phần cục bộ bắt buộc và phần remote tùy điều kiện. Không yêu cầu dùng một server production để học quản lý agent.

### Phần A — Hoàn thành chỉ với máy Ubuntu cục bộ

Chuẩn bị một terminal Bash, OpenSSH client và key thực hành có public file đã biết fingerprint. Nếu chưa có key, chỉ thực hiện các bước quan sát không cần nạp và ghi rõ phần còn thiếu.

1. Ghi hostname, user, phiên bản và trạng thái socket ở terminal hiện tại. Không thay đổi agent dùng chung.
2. Mở agent riêng bằng command mode, xác nhận socket khác phạm vi phiên cha và agent mới chưa có key.
3. Gán biến đường dẫn key trong shell con. Đối chiếu fingerprint public file.
4. Nạp đúng key với lifetime 15 phút. Liệt kê fingerprint từ agent và so sánh.
5. Gỡ đúng identity bằng public file. Xác nhận agent lab không còn identity đó.
6. Nếu có đủ thời gian, nạp với lifetime ngắn để quan sát key biến mất sau hạn; không dùng thời gian còn sống của shell làm thước đo.
7. Thoát shell con; xác nhận quay lại môi trường của terminal cha.

Kết quả cần giải thích được tại sao nạp key ở shell lab không tự nạp vào agent desktop. Nếu hai terminal cho cùng kết quả nhưng chưa xác định socket, chưa đủ bằng chứng để trả lời.

Phần này không cần SSH tới bất kỳ máy nào, không sửa sshd và không thay authorized_keys. Khả năng đăng nhập remote chưa được kiểm tra là một giới hạn có chủ đích của báo cáo cục bộ.

### Phần B — Một host lab có quyền thử

Chuẩn bị host key được xác minh, tài khoản public-key lab, public authorization đúng và một agent riêng có key tương ứng.

Thực hiện phép thử agent-only ở phần 12 trước khi gỡ key. Ghi fingerprint và bằng chứng phương thức. Sau khi gỡ đúng identity, lặp lại cùng điều kiện. Nếu kết quả khác dự kiến, chỉ phân tích luồng xác thực; không mở thêm fallback để ép đăng nhập.

Tiếp theo, thử kết nối mới với forwarding tắt và xác định nguồn mọi socket xuất hiện remote. Nếu không có quyền xem cấu hình server, ghi giới hạn đó thay vì suy đoán giá trị policy.

### Phần C — Lab hai chặng được phê duyệt

Chỉ làm khi có bastion và app tương thích:

- Kiểm tra cấu hình ProxyJump với forwarding tắt ở cả jump và target.
- Quan sát việc tới app từ laptop mà không cần copy private key hoặc nhận socket agent trên bastion.
- Nếu workflow yêu cầu client chạy trên bastion, dùng agent riêng dành cho forwarding, lifetime ngắn và bộ constraint của phần 9.
- Thử đường được phép trước. Chỉ thử đường bị cấm khi có tài khoản/đích lab chuẩn bị và được phép kiểm thử.
- Phân biệt chặn do agent với chặn do server bằng điều kiện thử và log cần thiết.
- Đóng các kết nối forwarding của bài thực hành; gỡ identity lab hoặc thoát command-scoped agent khi kết thúc.

Không tạo ca âm bằng cách thử đăng nhập hàng loạt user không liên quan. Một phép thử có kiểm soát phải biết trước đích, key, quyền dự kiến và lý do từ chối đang cần quan sát.

### Mẫu ghi nhận

Có thể ghi kết quả học tập theo mẫu sau, không kèm bí mật:

```text
Máy / user:
Phiên bản OpenSSH và loại agent:
Socket thuộc agent cục bộ riêng, desktop hay forwarded:
Fingerprint key lab:
Cách nạp, lifetime, confirmation, constraints:
Cấu hình client có hiệu lực:
Có dùng kết nối mới và loại bỏ master reuse:
Phép thử được phép:
Phép thử từ chối:
Bằng chứng phương thức/key thực sự đã dùng:
Điều chưa kiểm chứng và nguyên nhân:
Cách kết thúc phiên lab:
```

Fingerprint và đường dẫn socket phục vụ đối chiếu trong phạm vi bài, không cần công bố toàn bộ dữ liệu hạ tầng. Báo cáo “không có lab remote nên chưa thử chặng forwarding” là hợp lệ; không ghi PASS cho một thao tác chưa thực hiện.

## 15. Tình huống và câu hỏi tự kiểm tra

Đọc tình huống trước, tự đưa ra chẩn đoán và hành động tiếp theo rồi mới xem phần đối chiếu.

### Đề bài

**Tình huống 1 — Hai terminal, hai kết quả.** Terminal A báo có một identity; terminal B báo không liên lạc được agent. Cùng hostname và cùng user. Có thể kết luận key đã hỏng không? Cần ghi thêm dữ kiện nào?

**Tình huống 2 — Agent desktop có nhiều key.** Bạn chỉ muốn kết thúc quyền ký của key lab. Một hướng dẫn ngắn đề nghị chạy `ssh-add -D`. Chọn thao tác nào và vì sao?

**Tình huống 3 — Passphrase mạnh nhưng bastion bị xâm nhập.** Người dùng cho rằng private key có passphrase nên cứ `ssh -A` tới bastion là an toàn. Hãy giải thích phần rủi ro còn lại mà không khẳng định private key đã bị xuất ra.

**Tình huống 4 — Một identity cho kết nối, ba key trong agent.** Client đặt `IdentityFile` và `IdentitiesOnly yes`, rồi bật forwarding. Người dùng kết luận bastion chỉ có thể yêu cầu dùng key trong `IdentityFile`. Kết luận có đủ căn cứ không?

**Tình huống 5 — Chỉ cần đi qua bastion.** Người quản trị làm việc từ laptop, cần tới app trong mạng riêng. Không có yêu cầu chạy SSH client trên bastion. Hãy chọn thiết kế kết nối và nêu cấu hình forwarding cần kiểm tra ở cả hai host.

**Tình huống 6 — Danh sách đích chưa phải đường đi.** Key được nạp với `-h 'bastion.lab.example' -h 'deploy@app.lab.example'`. Người dùng SSH vào bastion với agent forwarding rồi kết nối tới app bằng key đó. Vì sao bộ constraint này chưa cấp đúng đường mong muốn?

**Tình huống 7 — Lệnh có dấu lớn hơn.** Một người viết `-h bastion.lab.example>deploy@app.lab.example` không có dấu nháy. Shell có thể làm gì trước khi `ssh-add` chạy?

**Tình huống 8 — Key hết hạn, shell remote còn sống.** Sau lifetime một phút, `ssh-add -l` không còn key nhưng shell SSH đã mở vẫn chạy lệnh được. Đây có phải lỗi lifetime không? Kiểm chứng điều gì tiếp theo?

**Tình huống 9 — Mất đường ProxyJump.** Quản trị viên muốn tắt agent forwarding và đặt `DisableForwarding yes` trên bastion. Sau đó không tới app bằng ProxyJump. Tùy chọn đã tác động ngoài mục tiêu ban đầu như thế nào?

**Tình huống 10 — Confirmation trên máy không có desktop.** Key dùng `-c` xuất hiện trong danh sách nhưng ký bị từ chối. Vì sao danh sách identity chưa chứng minh key dùng được, và cần kiểm tra thành phần nào?

**Tình huống 11 — Đã sửa ForwardAgent nhưng vẫn thấy socket.** Một shell remote mới hiện biến socket. Người dùng khẳng định `ForwardAgent no` bị bỏ qua. Nêu ít nhất hai nguồn gây kết luận sai cần loại trừ.

**Tình huống 12 — Đăng nhập vẫn thành công sau khi gỡ.** Trong agent lab không còn key, nhưng `ssh -i private-file` vẫn login được. Điều gì trong phép thử chưa cô lập? Có cần xóa private file để chứng minh agent không ký không?

**Tình huống 13 — Host key lấy từ mạng.** Lab dùng `ssh-keyscan` thu key rồi ngay lập tức nạp destination constraints. Có thể khẳng định đã xác minh danh tính server chưa?

**Tình huống 14 — Bật confirmation có thay thế constraints?** Một popup hỏi cho phép dùng key xuất hiện đúng lúc bạn đang làm việc trên bastion. Có thể dựa vào thời điểm popup để chắc chắn đó là yêu cầu tới app mong muốn không?

### Gợi ý đối chiếu

**1.** Chưa có căn cứ nói key hỏng. So sánh `SSH_AUTH_SOCK`, vòng đời agent, môi trường terminal và việc terminal có nằm trong tmux/SSH session khác hay không. Cùng user không buộc hai shell dùng cùng agent.

**2.** Đối chiếu fingerprint và dùng `ssh-add -d` với public key lab. `-D` làm rỗng agent đang được trỏ tới, có thể ảnh hưởng IDE, Git và các phiên xác thực mới khác.

**3.** Passphrase bảo vệ file private khi chưa mở khóa. Forwarded socket trao khả năng yêu cầu agent thực hiện thao tác bằng identity đã nạp. Một bên có quyền dùng socket có thể lạm dụng chữ ký mà không cần lấy private key bytes.

**4.** Chưa đủ. `IdentitiesOnly` điều khiển identity client chào trong lần xác thực, không tạo một bộ lọc agent toàn cục cho đầu xa. Muốn giảm identity có thể dùng qua forwarding, chọn agent riêng và cơ chế giới hạn phù hợp rồi kiểm chứng.

**5.** Dùng ProxyJump nếu policy và mạng hỗ trợ. Giữ `ForwardAgent no` ở cả jump và target, chọn identity phù hợp từng host và kiểm tra cấu hình hiệu lực. Không cần đặt private key trên bastion.

**6.** Hai constraint đó cấp các đường trực tiếp từ gốc. Đường qua bastion tới app cần chặng `bastion.lab.example>deploy@app.lab.example` bên cạnh quyền qua bastion. Đối chiếu đầy đủ từng hop và user.

**7.** Bash có thể hiểu `>` là chuyển hướng output và xử lý tên tệp thay vì truyền nguyên constraint. Đặt toàn bộ đối số constraint trong dấu nháy; nếu đã chạy sai, kiểm tra tác động trong thư mục lab trước khi thử lại.

**8.** Không. Lifetime quản lý identity trong agent, không thu hồi session đã xác thực. Dùng một kết nối mới được cô lập để kiểm tra khả năng ký sau hạn; quyền tài khoản và session đang sống là các lớp khác.

**9.** `DisableForwarding` tắt cả TCP forwarding mà ProxyJump cần trên bastion. Nếu mục tiêu chỉ là agent, xem lại chính sách hẹp hơn và giữ nguyên các giới hạn TCP hợp pháp của hệ thống. Không bật tất cả forwarding để sửa nhanh.

**10.** Liệt kê chỉ cho biết identity được agent báo. Confirmation cần cơ chế askpass/UI thích hợp; hardware key còn có yêu cầu riêng. Kiểm tra môi trường xác nhận và log, không bỏ điều kiện bảo vệ chỉ để thử đăng nhập.

**11.** Kết nối có thể đang dùng một master cũ; profile remote cũng có thể trỏ tới agent cục bộ hoặc socket cũ. Ngoài ra phải xem đúng alias/config và nguồn giá trị đầu tiên. Nhận diện endpoint, tạo kết nối thật sự mới rồi kết luận.

**12.** Client vẫn có thể đọc private file hoặc dùng một đường ký/phương thức khác. Không cần xóa hay đổi tên key. Dùng public file làm identity selector, agent endpoint rõ ràng, cấu hình cô lập và phương thức thử được kiểm soát như phần 12.

**13.** Chưa. Thu thập key không đồng nghĩa xác minh server. Đối chiếu fingerprint với nguồn tin cậy trước khi đưa host vào tập đích được ủy quyền.

**14.** Không. Confirmation là một lớp tương tác, thời điểm popup không chứng minh đầy đủ đích và đường yêu cầu. Chỉ chấp nhận yêu cầu đã hiểu, giữ phạm vi agent nhỏ và dùng các giới hạn đích khi phù hợp.

## 16. Kết thúc công việc và xử lý nghi ngờ lạm dụng

### Kết thúc ca bình thường

Đóng các kết nối forwarding đã mở cho ca lab, gỡ identity tạm theo đúng fingerprint hoặc thoát agent command-scoped. Không dừng agent desktop dùng chung nếu nó còn phục vụ công việc khác.

Xác nhận đã trở lại môi trường cha và ghi rõ những kết nối nào còn tồn tại. Nếu đã sửa policy server trong lab quản trị, lưu trạng thái cuối theo quy trình lab, kiểm tra kết nối mới và bàn giao cấu hình thực tế. Không để lại một thay đổi tạm chưa được ghi nhận.

### Khi nghi socket đã bị sử dụng ngoài ý định

Ưu tiên thu hẹp đường ủy quyền đang mở: đóng đúng kết nối forwarding liên quan và loại identity bị ảnh hưởng khỏi đúng agent, hoặc kết thúc agent riêng nếu đó là phạm vi đã xác định.

Tiếp theo xác định host/user/identity và khoảng thời gian có thể bị dùng. Xem log xác thực và hoạt động remote theo quyền được cấp; một yêu cầu ký có thể đã tạo ra session tiếp tục sống sau khi agent không còn khả dụng.

Nếu cần thu hồi quyền, xử lý public authorization, chứng chỉ và tài khoản ở nơi cấp quyền theo chính sách sự cố. Việc gỡ key khỏi agent không đồng nghĩa thu hồi quyền ở mọi server; việc không tìm thấy private key bị xuất ra cũng không đủ loại trừ hành vi xác thực trái phép.

Không kết luận phải đổi mọi key chỉ từ việc thấy một socket path. Cũng không kết luận không có rủi ro chỉ vì private file vẫn nằm trên laptop. Hành động tiếp theo cần dựa vào phạm vi khả năng ký đã được cấp và bằng chứng sử dụng.

### Những điểm cần giữ trong thực hành hằng ngày

Agent nên có chủ sở hữu, vòng đời và tập identity có thể giải thích được. Bật forwarding cho một đường cụ thể khi có nhu cầu rõ ràng; với truy cập qua bastion từ laptop, đánh giá ProxyJump trước.

Dùng lifetime và confirmation đúng khả năng của môi trường. Khi có destination constraints, quản lý host trust, từng chặng và phiên bản tương thích. Đánh giá bằng kết nối mới có bằng chứng về key và phương thức, không chỉ bằng việc một shell đã mở vẫn chạy được.

Đó là cách chuyển từ “SSH đăng nhập được” sang quản lý có căn cứ về ai được yêu cầu agent ký, bằng key nào, tới đích nào và trong khoảng thời gian nào.
