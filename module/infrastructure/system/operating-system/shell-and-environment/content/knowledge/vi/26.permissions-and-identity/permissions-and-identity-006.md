# sudo, su và chính sách giữ hoặc loại biến

## 1. Vì sao thêm sudo lại khiến lệnh không tìm thấy công cụ?

Trong một shell Linux thông thường, giả sử chương trình <code>my-tool</code> đã được cài vào thư mục riêng của người dùng. Bạn chạy:

~~~bash
command -v my-tool
my-tool --version
~~~

Lệnh hoạt động. Nhưng khi chạy dưới quyền của một tài khoản khác bằng <code>sudo</code>, bạn có thể gặp lỗi **command not found**, thiếu một biến cấu hình hoặc chương trình bất ngờ đọc một thư mục <code>HOME</code> khác. Đó không nhất thiết là lỗi executable: **thay đổi danh tính thực thi không đồng nghĩa giữ nguyên environment**.

Quá trình thường có các lớp:

1. Shell gọi lệnh có tập biến môi trường, <code>PATH</code>, thư mục làm việc và danh tính của mình.
2. <code>sudo</code> hoặc <code>su</code> xác thực/kiểm tra quyền rồi lựa chọn **UID/GID, nhóm, shell** theo điều kiện áp dụng.
3. Công cụ dựng **environment mới**: có thể giữ, loại, kiểm tra hoặc thay một số biến của caller.
4. Shell hoặc chương trình đích còn có thể đọc startup files, nhận cấu hình từ PAM hoặc tự thay environment.
5. Những process sinh sau đó thường kế thừa môi trường **của process tạo chúng**, không tự lấy lại mọi giá trị từ shell ban đầu.

Bài học **“sudo, su và chính sách giữ hoặc loại biến”** thuộc chương **Quyền và danh tính** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, cấu hình PATH và tự động hóa Bash/PowerShell một cách an toàn, dễ kiểm tra. Bài này tập trung vào **mối liên hệ giữa quyền thực thi và environment**, không hướng dẫn vượt qua chính sách cấp quyền.

**Sau bài học, bạn sẽ:**

- Phân biệt danh tính OS với chuỗi environment như <code>USER</code>, <code>HOME</code>, <code>SUDO_USER</code>.
- Giải thích khác biệt giữa <code>sudo command</code>, <code>sudo -i</code>, <code>sudo -s</code>, <code>su</code> và <code>su -</code>.
- Hiểu mục đích <code>env_reset</code>, <code>env_keep</code>, <code>env_delete</code>, <code>env_check</code>, <code>secure_path</code>.
- Dự đoán vì sao <code>-E</code>/<code>--preserve-env</code> không phải phép “giữ tất cả” bất chấp chính sách.
- Chẩn đoán <code>PATH</code>, <code>HOME</code>, locale, proxy, runtime paths và sự khác biệt login/non-login shell.
- Thiết kế script/CI có executable path, input, mã thoát và môi trường rõ ràng, không lộ secrets hay mở rộng quyền không cần thiết.

Các ví dụ chủ yếu dành cho Linux/Unix có <code>sudo</code> và <code>su</code> thông dụng. Kết quả có thể thay đổi theo phiên bản, sudoers, PAM, bản phân phối và chính sách tổ chức. Ví dụ cần quyền cao đều được ghi là **minh họa**; không thực hiện trên máy quan trọng nếu chưa có quyền và lý do vận hành.

## 2. Danh tính người chạy và environment là hai tầng độc lập

Một process có các thuộc tính khác nhau:

| Thuộc tính | Ví dụ | Nguồn chân thực |
| --- | --- | --- |
| Real/effective UID và GID | UID thực, EUID, nhóm | Credentials do kernel và OS quản lý |
| Supplementary groups | Các nhóm được cấp cho process | OS/launcher |
| Environment | <code>PATH</code>, <code>HOME</code>, <code>LANG</code> | Parent process, launcher, policy |
| Current working directory | Một thư mục trên filesystem | Thuộc tính cwd của process |
| File descriptors/streams | stdin, stdout, stderr | Redirection, pipe, launcher |
| Security context bổ sung | Capabilities, SELinux/AppArmor, namespace | OS/policy tương ứng |

Không có quy tắc rằng <code>HOME=/root</code> chứng minh process có UID 0, hay <code>USER=root</code> chứng minh có quyền root. Environment variables có thể được gán bằng chuỗi bất kỳ, nhưng **credential thực thi** chỉ được thay bằng cơ chế OS được cấp phép.

### 2.1. Những lệnh chỉ đọc không cần quyền cao

~~~bash
id
id -u
id -un
id -g
id -Gn
whoami
pwd -P
~~~

Trên GNU/Linux, <code>id -u</code> thường cho **effective UID**; <code>id -ru</code> cho real UID. Điều này quan trọng khi kiểm tra process có danh tính thực/effective khác nhau. <code>whoami</code> không phải một phép đọc biến <code>$USER</code> đơn giản.

### 2.2. Một tên biến USER giả không đổi UID

~~~bash
USER=not_the_real_account /usr/bin/id -u
~~~

Lệnh này chỉ đặt biến <code>USER</code> cho **child process**. Kết quả của <code>id -u</code> phản ánh credential thật; nó không tự đổi thành UID của tên <code>not_the_real_account</code>.

Đừng dùng <code>$USER</code>, <code>$LOGNAME</code> hay <code>$SUDO_USER</code> làm điều kiện **cấp quyền truy cập**. Những giá trị này có thể hữu ích cho hiển thị/audit khi được lấy từ nguồn tin cậy, nhưng không thay thế kernel credentials.

### 2.3. Biến shell và biến được export

~~~bash
local_note='only-in-current-shell'
export DEMO_MODE='test'

/usr/bin/env | grep '^DEMO_MODE='
~~~

Child chỉ thường thấy biến đã được export. Trong Bash, <code>local_note</code> chưa export vẫn thuộc state của shell đang gọi. Không nhầm biến shell với environment của child.

**An toàn:** ví dụ chỉ lọc đúng tên <code>DEMO_MODE</code>. Không đăng toàn bộ output <code>env</code>/<code>printenv</code> vào CI log; environment có thể chứa secrets, endpoints và tokens.

## 3. Chuỗi kế thừa và bộ lọc môi trường

~~~mermaid
flowchart TD
    A["Shell caller: identity A, environment E1"] --> B{"sudo / su"}
    B -->|"Xác thực và áp policy"| C["Credentials của target"]
    B -->|"Giữ, xóa, kiểm tra, thay biến"| D["Environment E2"]
    C --> E["Command hoặc shell đích"]
    D --> E
    E --> F["Child kế tiếp thường kế thừa E2"]
~~~

Một shell được khởi chạy qua sudo/su **không** nhất thiết dùng cùng environment với caller. Nhưng khi lệnh đích kết thúc, nó cũng **không tự viết ngược biến mới về parent shell**. Nếu bạn vào interactive shell qua sudo/su, các lệnh đang chạy trong shell con cho đến khi thoát nó.

Dòng thời gian quan trọng:

~~~text
T0 Shell A có PATH=/home/u/bin:/usr/bin
T1 sudo áp chính sách và tạo command B với PATH=/usr/sbin:/usr/bin
T2 B tạo child C: C thường kế thừa PATH của B
T3 B/C kết thúc: Shell A thường vẫn giữ PATH tại T0
~~~

Giá trị ở đây chỉ là minh họa. <code>sudoers</code> và <code>su</code> có thể xây dựng giá trị khác, và startup scripts của shell có thể tiếp tục thay chúng.

## 4. sudo: thực thi lệnh dưới danh tính được phép

<code>sudo</code> cho phép người gọi thực hiện một command hoặc shell dưới identity đích **nếu policy cho phép**. Đích mặc định trên nhiều hệ là root, nhưng người gọi có thể được phép chọn một user/group khác.

| Cách gọi | Ý nghĩa thông thường | Cảnh giác |
| --- | --- | --- |
| <code>sudo command</code> | Chạy một command với target identity mặc định | Environment được lọc/đặt lại theo policy |
| <code>sudo -u user command</code> | Chạy dưới target user | Quyền và target env tùy sudoers |
| <code>sudo -g group command</code> | Chọn target group khi được phép | Không có nghĩa mọi nhóm đều được phép |
| <code>sudo -s</code> | Khởi chạy shell | Không mặc định là login shell |
| <code>sudo -i</code> | Mô phỏng login target user | Có thể thay cwd, HOME, startup config |
| <code>sudo -E command</code> | Yêu cầu giữ caller environment | Có thể bị policy từ chối/giới hạn |
| <code>sudo -H command</code> | Yêu cầu HOME là home của target | Chi tiết phụ thuộc phiên bản/policy |

### 4.1. Đọc quyền được cấp trước khi hành động

~~~bash
sudo -l
~~~

Lệnh có thể cho biết policy liên quan và những command được phép. Nó có thể cần xác thực; output không nhất thiết là thông tin nên chia sẻ công khai. Nếu policy không cho phép, **không tìm cách vòng qua bằng đổi environment hoặc shell**.

Một ví dụ chỉ đọc, không mở password prompt:

~~~bash
# Chỉ dùng khi được cấp quyền; đường dẫn id có thể khác trên OS.
# sudo -n -- /usr/bin/id -u
~~~

Nếu sudo không có credential cache hoặc policy không cho phép, <code>-n</code> sẽ làm lệnh thất bại thay vì hỏi password. Lỗi đó không chứng minh PATH sai.

### 4.2. Function và alias của Bash không tự thành executable dưới sudo

~~~bash
my_shortcut() { printf 'local function\n'; }

# Không suy rằng sudo biết function Bash phía trên:
# sudo my_shortcut
~~~

Function/alias nằm trong shell của người gọi. <code>sudo</code> thường chạy executable theo policy, không tự nhập mọi function của shell caller. Khi cần automation, tách logic thành script/executable **được kiểm tra và đặt ở đường dẫn tin cậy** thay vì export function vào một shell đặc quyền bằng mẹo parsing phức tạp.

## 5. su: chạy shell hoặc command như một tài khoản khác

<code>su</code> thường được dùng để chuyển identity cho shell/command. Tùy hệ, nó yêu cầu xác thực target account hoặc dùng quyền đã có; chi tiết PAM và policy khác nhau.

~~~bash
# Chỉ minh họa, có thể yêu cầu quyền/xác thực:
# su target_user
# su - target_user
# su -c 'id -un' target_user
# su -l target_user -c 'id -un'
~~~

So sánh ở mức ý tưởng:

| Tiêu chí | sudo | su |
| --- | --- | --- |
| Trọng tâm | Policy cho phép command/target | Vào shell/command dưới target |
| Xác thực thông dụng | Theo người gọi, tùy policy | Theo target, tùy policy |
| Kiểm soát từng lệnh | Có sudoers rules và audit tùy cấu hình | Không thay thế sudoers granular policy |
| Environment | Chính sách sudoers, PAM, flags | Login/non-login, PAM, flags |
| Sử dụng phù hợp | Một tác vụ có quyền rõ ràng | Phiên shell của account khác khi được phép |

Đừng tự cho rằng sudo “luôn bảo mật hơn” hoặc su “luôn giữ biến” trên mọi hệ. Cả hai chịu nhiều lớp policy và cấu hình.

## 6. sudo command, sudo -s và sudo -i khác nhau

### 6.1. Chạy một command cụ thể

~~~bash
# Ví dụ chỉ đọc, nếu được phép:
# sudo -u target_user -- /usr/bin/id -un
~~~

Một command không nhất thiết cần shell tương tác hoặc login profile. Đối với CI/scheduler, chỉ định **executable path** và arguments là cách giảm side effects.

### 6.2. sudo -s: shell, nhưng không mặc nhiên là login shell

~~~bash
# Chỉ minh họa:
# sudo -s
~~~

Một shell có thể được chọn theo <code>SHELL</code>, passwd database hoặc tùy chọn/phiên bản sudo. Nó có thể đọc các startup files khác với login shell. Không kết luận từ prompt rằng <code>HOME</code> hoặc <code>PATH</code> đã giống một phiên login của target user.

### 6.3. sudo -i: mô phỏng login

~~~bash
# Chỉ minh họa:
# sudo -i
# sudo -iu target_user
~~~

<code>-i</code> thường chuẩn bị môi trường theo ngữ cảnh login của target, có thể chuyển cwd về home và chạy shell login. Login startup files có thể thay PATH, locale, umask, aliases và output.

**Rủi ro với automation:** một script chạy được dưới <code>sudo -i</code> nhưng không chạy qua <code>sudo command</code> có thể **phụ thuộc profile**. Đây không phải giải pháp lâu dài cho command-not-found. Hãy thiết kế tác vụ không phụ thuộc profile interactive khi không cần.

## 7. su - (login) khác su non-login

Với <code>su</code> dạng util-linux phổ biến:

- <code>su target_user</code> thường giữ cwd và một số biến của caller, nhưng có thể sửa <code>HOME</code>, <code>SHELL</code>, <code>USER</code> và <code>LOGNAME</code>.
- <code>su - target_user</code> tương đương login mode thông dụng: khởi tạo environment hướng tới target, chuyển thư mục và chạy login shell.
- <code>su -c 'command' target_user</code> chạy lệnh với kiểu khởi tạo non-login; <code>su -l target_user -c 'command'</code> yêu cầu login mode.

| Thuộc tính | su non-login | su login |
| --- | --- | --- |
| Cwd | Thường giữ cwd caller | Thường chuyển tới home target |
| HOME/SHELL | Có thể đặt cho target | Thường đặt theo target |
| USER/LOGNAME | Theo quy tắc implementation/config | Thường target |
| PATH | Có thể giữ hoặc đặt lại | Thường khởi tạo theo login policy |
| Custom exported variables | Có thể giữ nhiều biến hơn | Phần lớn bị xóa, trừ ngoại lệ |
| Startup files | Không mặc định là login startup | Theo login shell |
| PAM | Có thể cập nhật environment | Có thể cập nhật environment |

Bảng là **mô hình dự đoán**, không phải lời hứa giá trị cụ thể ở mọi Unix. PAM có thể áp biến sau bước xây dựng environment của su. Nếu hệ dùng biến thể su khác util-linux, hãy dựa vào hành vi được tài liệu hóa của hệ đó.

## 8. Những biến nào đáng chú ý khi đổi danh tính?

| Biến/nhóm | Vai trò | Rủi ro khi giữ từ caller |
| --- | --- | --- |
| <code>PATH</code> | Chọn executable theo tên | PATH hijacking |
| <code>HOME</code> | Config/cache của ứng dụng | Đọc/ghi nhầm tài khoản |
| <code>USER</code>/<code>LOGNAME</code> | Tên user ở tầng ứng dụng | Không phản ánh credential đáng tin |
| <code>SHELL</code> | Chọn shell trong một số trường hợp | Khởi chạy shell ngoài ý muốn |
| <code>LANG</code>/<code>LC_*</code> | Locale, số, sort, thông báo | Parser/format thay đổi |
| <code>TMPDIR</code> | Vị trí file tạm | File, quyền và symlink không mong muốn |
| <code>XDG_CONFIG_HOME</code>/<code>XDG_CACHE_HOME</code> | Thư mục config/cache | App đặc quyền dùng config caller |
| <code>EDITOR</code>/<code>VISUAL</code>/<code>PAGER</code> | Công cụ phụ trợ | Chạy executable khác dự kiến |
| <code>PYTHONPATH</code> | Đường import module Python | Import code không tin cậy |
| <code>NODE_OPTIONS</code> | Thiết lập Node runtime | Runtime behavior bị đổi |
| <code>LD_PRELOAD</code>/<code>LD_LIBRARY_PATH</code> | Dynamic linking trên Linux | Nạp libraries không tin cậy |
| <code>HTTP_PROXY</code>/<code>HTTPS_PROXY</code> | Mạng của một số client | Điều hướng dữ liệu ra proxy khác |
| <code>SUDO_USER</code>/<code>SUDO_UID</code> | Metadata caller do sudo có thể tạo | Không dùng như kiểm tra quyền |
| Custom credentials | Token/API key | Lộ secret sang child đặc quyền |

**Không có danh sách giữ/xóa chung cho mọi máy.** Cấu hình sudoers, PAM, OS loader, target login shell và chính ứng dụng quyết định kết quả. Một biến bị giữ không có nghĩa mọi biến khác cũng được giữ.

### 8.1. HOME và cwd là hai thông tin khác nhau

~~~bash
pwd -P
printf 'HOME=%s\n' "$HOME"
~~~

<code>HOME</code> là một string environment; cwd là thuộc tính process. <code>sudo</code> chạy command dưới target identity **không nhất thiết chuyển cwd sang home target**, trừ khi hình thức gọi/policy quy định. Một chương trình đọc file tương đối theo cwd vẫn có thể chạm thư mục của caller dù <code>HOME</code> đã đổi.

### 8.2. PATH thay đổi không chứng minh quyền thay đổi

Một command được tìm thấy theo PATH mới không có nghĩa người chạy có quyền đọc/ghi mọi tài nguyên; và một command bị PATH che khuất có thể vẫn chạy được bằng đường dẫn tuyệt đối **nếu policy và quyền OS cho phép**. Phải xét **command resolution** và **authorization** riêng.

## 9. sudoers: chính sách quyền cũng quyết định biến môi trường

Trong các hệ thống dùng **sudoers policy plugin**, sudoers không chỉ quyết định người gọi có được thực thi command dưới target identity hay không. Nó còn ảnh hưởng **cách environment được xây dựng**.

| Tên thiết lập | Vai trò chính | Điều dễ hiểu nhầm |
| --- | --- | --- |
| <code>env_reset</code> | Xây dựng environment có giới hạn thay vì giữ nguyên toàn bộ từ caller | Tưởng mọi biến đều bị xóa |
| <code>env_keep</code> | Danh sách những biến được xem xét giữ khi reset | Tưởng đây là bộ lọc an toàn mọi giá trị |
| <code>env_delete</code> | Những tên biến phải loại bỏ theo cơ chế liên quan | Tưởng danh sách xóa có thể thay validation ở ứng dụng |
| <code>env_check</code> | Kiểm tra giá trị một số biến theo các quy tắc của sudoers | Tưởng kiểm tra xong thì dữ liệu hoàn toàn đáng tin |
| <code>secure_path</code> | Gán PATH do policy quy định cho các command qua sudo khi áp dụng | Tưởng <code>-E</code> luôn được giữ PATH |
| <code>setenv</code>/<code>SETENV</code> | Kiểm soát một số khả năng truyền/giữ environment | Tưởng user có thể tự vượt qua policy bằng option |

Các rule còn có thể phụ thuộc **host, user, target (Runas), command, options** và phiên bản sudo. Không suy chính xác config từ tên distro; phải kiểm tra chính sách được quản trị viên công bố.

### 9.1. env_reset không phải xóa mọi biến

Khi <code>env_reset</code> áp dụng, sudo thường dựng một **minimal environment** gồm những biến cần cho target/command, sau đó xử lý danh sách được giữ cho phép. Một số tên được xử lý đặc biệt; PAM có thể thêm/sửa giá trị về sau.

Hai câu sau đều thiếu chính xác:

- “Bật env_reset thì chương trình đích không có bất kỳ biến nào.”
- “sudo luôn giữ mọi biến bình thường của caller, chỉ đổi UID.”

Thay vì đoán, cần xem **giá trị trong process đích** đối với từng biến thật sự cần.

### 9.2. env_keep là một allowlist có điều kiện

Ví dụ **cú pháp khái niệm** của sudoers:

~~~sudoers
# MINH HOA; khong duoc tu ghi sudoers neu chua duoc giao quyen.
# Defaults env_reset
# Defaults env_keep += "LANG LC_ALL"
~~~

Điều này minh họa rằng người quản trị có thể cấu hình giữ một số tên. Nó **không phải cấu hình mẫu nên áp dụng vô điều kiện**: locale ảnh hưởng parser/format của công cụ, và giá trị một biến được giữ vẫn cần được ứng dụng xác thực theo mục đích.

Sửa policy thật chỉ thuộc quy trình quản trị được phép, với công cụ kiểm tra cú pháp như <code>visudo</code>, review, kiểm thử và rollback. Không tự thêm rule mở rộng quyền như <code>NOPASSWD: ALL</code> để khắc phục một biến bị lọc.

### 9.3. env_delete, env_check không phải sanitizer của ứng dụng

Khi không dùng cơ chế reset thông thường hoặc khi policy cần lọc đặc biệt, <code>env_delete</code> có thể chỉ ra biến cần xóa. <code>env_check</code> kiểm tra giá trị của những biến được chỉ định theo quy tắc sudoers trước khi quyết định giữ.

Dù một giá trị vượt qua bộ lọc này, nó vẫn có thể là **đường dẫn không tin cậy**, một proxy sai hoặc một runtime setting không phù hợp. Sudoers không thay thế input validation, kiểm tra quyền file hoặc bảo mật riêng của application.

### 9.4. Không có công thức trừ/ghép tên biến tuyệt đối

Không nên coi environment sau sudo luôn bằng:

~~~text
caller environment - env_delete + env_keep
~~~

Vì còn có minimal variables, target account, login mode, secure_path, PAM, OS dynamic loader, startup shell và command-specific policy. Mô hình chính xác nhất là **quan sát kết quả dưới đúng điều kiện lệnh**.

## 10. secure_path và lỗi command not found

Giả sử shell thường có:

~~~text
PATH=/home/user/.local/bin:/usr/local/bin:/usr/bin:/bin
~~~

Nhưng command qua sudo được cấp một PATH riêng:

~~~text
PATH=/usr/sbin:/usr/bin:/sbin:/bin
~~~

Một tool ở <code>/home/user/.local/bin</code> có thể tìm được khi chạy bình thường nhưng không tìm thấy dưới sudo. **Không có nghĩa file thực thi biến mất.**

### 10.1. Vì sao secure_path tồn tại?

Nếu privileged process tìm executable qua thư mục mà người khác có quyền ghi, một chương trình **trùng tên** có thể được chọn thay vì binary dự kiến (*PATH hijacking*). <code>secure_path</code> giúp giảm rủi ro đó bằng cách cung cấp PATH do policy kiểm soát trong những trường hợp áp dụng.

Nó không thay thế kiểm soát owner/permissions của chính những thư mục thuộc PATH.

### 10.2. Dùng đường dẫn tuyệt đối giúp tách lookup khỏi authorization

~~~bash
# Minh họa, không chạy tool chưa kiểm chứng với quyền cao:
# sudo -- /opt/trusted-tools/my-tool --version
~~~

Nếu path được quản lý tin cậy và sudoers cho phép command đó, dùng absolute path giúp loại bớt phụ thuộc vào PATH khi tìm **executable chính**.

Nhưng:

- Đường dẫn tuyệt đối **không vượt qua sudoers/OS permissions**.
- Tool có thể gọi các lệnh phụ qua PATH.
- File có thể bị thay nếu thư mục hoặc symlink không được quản lý an toàn.
- <code>/opt/trusted-tools</code> chỉ là tên minh họa, không mặc nhiên đáng tin.

### 10.3. Không thêm thư mục người dùng có quyền ghi vào secure_path bừa bãi

Một “cách chữa” nguy hiểm là đặt thư mục writable của người gọi lên đầu secure_path để sudo tìm được tool tùy chọn. Điều đó làm tăng nguy cơ chạy executable giả mạo dưới quyền cao.

Hướng đúng là **cài tool ở vị trí do quản trị viên quản lý, kiểm tra ownership/permissions, dùng command rule cụ thể và đường dẫn rõ**.

### 10.4. Policy có thể có ngoại lệ

Một số sudoers setup có quy tắc miễn trừ theo nhóm hoặc áp dụng khác nhau theo command. Nếu một lần thử sudo vẫn giữ PATH, không kết luận toàn máy không có <code>secure_path</code>. Luôn xét điều kiện caller, target và rule tương ứng.

## 11. sudo -E và --preserve-env không phải lời hứa giữ tất cả biến

~~~bash
# Chi minh hoa, khong thuc thi privileged command:
# sudo -E /usr/bin/id -u
# sudo --preserve-env=LANG,EXAMPLE_MODE /usr/bin/id -u
~~~

- <code>-E</code> yêu cầu giữ environment của caller khi policy cho phép.
- <code>--preserve-env=NAME1,NAME2</code> yêu cầu giữ **những tên cụ thể**.
- Sudoers có thể từ chối bảo toàn env, ngay cả khi option tồn tại trong chương trình sudo.
- <code>secure_path</code> có thể thay PATH; một số biến dynamic loader có xử lý đặc biệt.
- Login mode <code>-i</code> có cách xây dựng environment riêng, nên không nên trộn với kỳ vọng giữ nguyên mọi biến.

### 11.1. Một quyền bị từ chối là tín hiệu policy

Nếu sudo báo không được phép preserve environment, không cố “đi vòng” bằng <code>env</code>, shell trung gian hoặc extra parsing để đưa biến qua filter. Hãy xác định biến thật sự cần, mục đích, rủi ro và yêu cầu cấu hình phù hợp từ người quản trị.

### 11.2. Các biến cần thận trọng khi giữ

~~~text
PATH
HOME
XDG_CONFIG_HOME
LD_PRELOAD
LD_LIBRARY_PATH
PYTHONPATH
NODE_OPTIONS
EDITOR
PAGER
HTTP_PROXY
HTTPS_PROXY
~~~

Những tên này có thể thay cách chương trình **chọn executable, nạp code, đọc config, gọi editor hoặc gửi mạng**. Vì vậy, khi một tool chỉ cần một biến chế độ không nhạy cảm, việc xin giữ **toàn bộ environment** thường là phạm vi rộng hơn cần thiết.

### 11.3. Gán biến ngay trong sudo command cũng phải theo policy

Một số cách gọi sudo cho phép assignment:

~~~bash
# Chi khi policy cho phep:
# sudo EXAMPLE_MODE=readonly /usr/bin/id -u
~~~

Không được xem kiểu truyền biến này là “đường vòng” hợp lệ để bỏ qua danh sách biến bị cấm. Sudoers có thể hạn chế những assignments, và OS loader có thể lọc thêm một số tên đặc biệt.

## 12. su -p / -m và chính sách preserve environment

Với nhiều hệ Linux dùng util-linux su, <code>-p</code> hoặc <code>-m</code> yêu cầu giữ environment theo điều kiện implementation:

~~~bash
# Chi minh hoa; su co the can password/authorization:
# su -p target_user
# su -m target_user -c 'id -un'
~~~

### 12.1. Preserve không có nghĩa credential không đổi

Có tình huống biến <code>USER</code> vẫn mang chuỗi từ caller, trong khi process đã có credential của target account. Vì thế thông tin danh tính để kiểm tra quyền phải lấy từ kernel/OS qua <code>id</code>, không tự tin vào giá trị một biến text.

### 12.2. su login và preserve là hai hành vi khác nhau

Với util-linux su, login mode thường xây dựng environment mới, trong khi preserve-environment là yêu cầu giữ các giá trị theo điều kiện khác. Đừng tự kết hợp <code>su -p - target</code> rồi kết luận chắc chắn vừa login như target vừa giữ mọi biến caller; behavior có thể không tương thích, bị bỏ qua hoặc phụ thuộc version.

### 12.3. Whitelist trong su login không giữ được mọi biến danh tính

Một số util-linux su hỗ trợ danh sách tên được giữ khi chạy login mode. Nhưng các biến quan trọng như <code>HOME</code>, <code>SHELL</code>, <code>USER</code>, <code>LOGNAME</code> và <code>PATH</code> thường được xử lý đặc biệt; PAM còn có thể điều chỉnh environment.

Ngay cả nếu một tùy chọn cho phép giữ biến, **không tự biến nó thành lựa chọn an toàn** để truyền secrets hoặc runtime injection variables qua boundary đặc quyền.
## 13. PAM: tại sao đọc sudoers vẫn chưa đủ để dự đoán environment?

**PAM** (Pluggable Authentication Modules) có thể tham gia authentication, account checks, session setup và cung cấp hoặc điều chỉnh environment theo cấu hình. Với triển khai sudo/su tích hợp PAM, môi trường có thể tiếp tục thay đổi **sau các bước thiết lập ban đầu**.

~~~mermaid
flowchart TD
    A["Caller env và credentials"] --> B["sudoers / su policy và env filtering"]
    B --> C["PAM có thể thêm hoặc sửa biến"]
    C --> D["Login shell / startup scripts nếu được gọi"]
    D --> E["Command nhìn environment cuối"]
~~~

Sơ đồ mô tả những **lớp có thể tham gia**, không khẳng định chính xác thứ tự và sự hiện diện trên mọi Unix. Không có lý do cho rằng mọi hệ đều có cùng tập PAM modules, file cấu hình hay rules.

### 13.1. Authentication, authorization và environment là ba câu hỏi

- **Authentication:** người gọi có chứng minh danh tính theo yêu cầu chưa?
- **Authorization:** identity đó được phép chạy command/target nào?
- **Environment construction:** process đích được cấp những biến nào?

Nếu <code>sudo</code> báo user không được chạy lệnh, đó là lỗi authorization. Nếu lệnh đã chạy nhưng thiếu <code>APP_MODE</code> hoặc không tìm thấy tool, có thể là lỗi environment, PATH hoặc chính ứng dụng. Không “sửa” lỗi phân quyền bằng cách thay PATH, và không “sửa” lỗi PATH bằng cách mở quyền vô hạn.

### 13.2. Locale có thể đến từ nhiều tầng

Một phiên login có thể có <code>LANG</code>/<code>LC_*</code> do session manager, PAM hoặc shell startup định nghĩa. Khi sudo/su thay environment, những biến này có thể thay đổi hoặc được giữ lại.

Nếu script parse **thông báo văn bản** phụ thuộc locale, kết quả có thể khác nhau. Với automation, ưu tiên machine-readable output, exit code và format được chỉ định thay vì phụ thuộc bản dịch thông báo lỗi.

### 13.3. Không đoán PAM order bằng việc nhìn một biến

Một biến cuối cùng có giá trị khác shell ban đầu không chứng minh PAM là nơi duy nhất sửa nó. Cùng một tên có thể bị sudo policy đặt, PAM điều chỉnh và shell startup ghi đè.

Cần quan sát process thật và dùng nguồn cấu hình nội bộ được cấp quyền để điều tra; nhiệm vụ này không yêu cầu đọc/sửa các file quản trị PAM.

## 14. LD_PRELOAD, LD_LIBRARY_PATH và lý do không giữ mọi biến

Trong Linux với dynamic linker phù hợp, các biến như <code>LD_PRELOAD</code> và <code>LD_LIBRARY_PATH</code> có thể tác động tới cách thư viện được tìm và tải. Truyền những giá trị không đáng tin sang process có quyền cao là một rủi ro bảo mật.

Có nhiều lớp kiểm soát:

1. Sudoers có thể lọc các biến này.
2. OS/dynamic loader có thể áp **secure-execution mode**, loại bỏ hoặc bỏ qua một số biến khi điều kiện bảo mật tương ứng xảy ra.
3. Ứng dụng có thể kiểm soát đường nạp module/library của chính nó.
4. Các hệ thống như SELinux/AppArmor có thể thêm ràng buộc bảo mật.

Do vậy, không thể khẳng định <code>sudo -E</code> chắc chắn giữ được <code>LD_PRELOAD</code> hoặc việc giữ giá trị đó có nghĩa loader sẽ dùng nó.

### 14.1. Runtime paths khác cũng cần xem xét

Các biến như <code>PYTHONPATH</code>, <code>NODE_OPTIONS</code> hoặc biến cấu hình nạp plugin có thể khiến ứng dụng tìm code tại những nơi khác với mặc định. Một công cụ quản trị sử dụng interpreter cũng có thể chịu rủi ro tương tự PATH hijacking dù executable chính được gọi bằng path tuyệt đối.

Khi thiết kế script đặc quyền:

- Không chạy code từ thư mục writable bởi người không tin cậy.
- Không tự động kế thừa plugin/module search paths từ shell caller.
- Không dùng environment variables chứa đường dẫn được dựng trực tiếp từ input chưa xác thực.
- Chọn runtime, dependencies và version theo quy trình được quản trị.

### 14.2. Không cần thí nghiệm library injection

Bài học này **không yêu cầu** thử nạp thư viện vào process root để kiểm chứng filtering. Hãy dùng biến tên giả vô hại trong thí nghiệm process thường, đọc tài liệu và kiểm tra policy hợp pháp nếu bạn có quyền; tránh hành động có thể thay đổi hành vi của command đặc quyền.

## 15. PATH, HOME và XDG: ba nhóm lỗi thường gặp

### 15.1. Tool ở ~/.local/bin biến mất dưới sudo

~~~text
Caller PATH:
  /home/example/.local/bin:/usr/local/bin:/usr/bin:/bin

Target PATH:
  /usr/sbin:/usr/bin:/sbin:/bin
~~~

Khi đó tên lệnh được tìm trong shell thường nhưng không tìm trong process target. Hãy xác định **tool đã được cài ở đâu, ai sở hữu nó, thư mục có an toàn không**, và rule sudo có cho phép đường dẫn cần thiết hay không.

Đừng chỉ chạy <code>sudo -E</code> rồi coi đó là cách sửa vĩnh viễn. Nếu <code>secure_path</code> áp dụng, PATH có thể vẫn khác.

### 15.2. HOME sai khiến config/cache bị tạo với owner không mong muốn

Một ứng dụng có thể đọc config từ <code>$HOME/.config</code>. Nếu EUID là tài khoản đích nhưng HOME vẫn chỉ tới thư mục của caller, chương trình có thể:

- Đọc file config của nhầm user.
- Tạo file cache/root-owned trong home của người dùng thường.
- Bị permission denied khi thao tác với thư mục không thuộc target.
- Dùng credential/config không dành cho tài khoản đang thực thi.

Khi sửa, cần biết **ứng dụng mong HOME của ai**. Không tự set HOME của caller vào process đặc quyền chỉ vì nó làm lỗi biến mất trong một lần thử.

### 15.3. XDG_CONFIG_HOME và XDG_CACHE_HOME cũng có ảnh hưởng

Không phải ứng dụng nào cũng dùng đúng <code>HOME/.config</code>. Với XDG conventions, các biến cấu hình có thể quyết định config/cache directory. Nếu giữ các biến XDG từ caller khi chạy privileged command, ứng dụng có thể đọc/ghi các file ở nơi khác dự kiến.

Nên dùng API/tùy chọn cấu hình của ứng dụng nếu có, và kiểm tra owner/permission của thư mục trước khi chạy tác vụ ảnh hưởng hệ thống.

### 15.4. TMPDIR có thể ảnh hưởng file tạm

<code>TMPDIR</code> có thể hướng ứng dụng tới thư mục tạm do người gọi chọn. Với chương trình đặc quyền, một thư mục không tin cậy có thể tạo rủi ro symlink hoặc file races nếu app dùng cách tạo file không an toàn.

Không tự đổi TMPDIR thành thư mục user-writable rồi chạy với quyền cao để xử lý một lỗi quyền. Dùng cơ chế tạo temporary files an toàn của runtime, đúng permission/mode và chính sách filesystem.

## 16. Thí nghiệm an toàn: tự dựng môi trường tối thiểu mà không cần sudo

Có thể hiểu phần lớn cơ chế giữ/xóa biến bằng lệnh <code>env</code> và một **process shell thường**, không cần root hay sửa sudoers.

### 16.1. Một child được truyền environment chọn lọc

~~~bash
export LESSON_MODE='from-parent'

/usr/bin/env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LANG=C \
    LESSON_MODE='controlled' \
    /bin/sh -c '
        printf "MODE=%s\n" "$LESSON_MODE"
        printf "HOME=%s\n" "$HOME"
        printf "LANG=%s\n" "$LANG"
    '

printf 'Caller MODE=%s\n' "$LESSON_MODE"
unset LESSON_MODE
~~~

Kết quả thường:

~~~text
MODE=controlled
HOME=/tmp
LANG=C
Caller MODE=from-parent
~~~

Phân tích:

1. <code>env -i</code> khởi chạy child với **environment trống ban đầu** trước khi thêm các assignments.
2. <code>PATH</code>, <code>HOME</code>, <code>LANG</code> và <code>LESSON_MODE</code> được đặt **chỉ cho child**.
3. <code>/bin/sh -c</code> dùng giá trị trong environment child.
4. Khi child kết thúc, biến <code>LESSON_MODE</code> trong shell caller vẫn là <code>from-parent</code>.
5. <code>unset</code> cuối chỉ dọn biến bài tập; nếu biến đã tồn tại trước khi thí nghiệm, hãy lưu và khôi phục thay vì xóa.

**Giới hạn:** đây là mô phỏng **environment filtering**, không mô phỏng cơ chế xác thực/UID/GID hay sudoers. <code>env -i</code> không biến người gọi thành root.

### 16.2. Môi trường tối thiểu không phải lúc nào cũng đủ

Một số chương trình cần <code>TERM</code>, locale, chứng chỉ CA, config path, <code>HOME</code> hay biến của runtime để hoạt động. Nếu xóa mọi biến, chương trình có thể thất bại mặc dù bản thân executable và quyền đều đúng.

Chính sách đúng không phải “chỉ giữ PATH trong mọi trường hợp”, mà là **xác định danh sách biến tối thiểu cần thiết cho tác vụ**, nguồn giá trị tin cậy và cơ chế cung cấp chúng.

### 16.3. Không in toàn bộ env để tìm một biến

Thay vì:

~~~bash
# Khong khuyen nghi trong CI/logs:
# env
~~~

hãy đọc có mục tiêu:

~~~bash
printf 'LESSON_MODE is set: '
if [ -n "$LESSON_MODE" ]; then
    printf 'yes\n'
else
    printf 'no or empty\n'
fi
~~~

Nếu giá trị có thể là secret, ngay cả việc in nó bằng <code>printf</code> cũng không phù hợp. Trường hợp cần phân biệt “unset” với “empty”, dùng cú pháp shell có contract rõ chứ không chỉ kiểm tra độ dài.

## 17. Kiểm tra đúng nơi: shell caller hay process đích?

Bạn có thể quan sát một <code>PATH</code> ở caller và một PATH khác ở command đã chạy qua sudo/su. Hành động ghi log nên **xác định được nơi thực thi**.

### 17.1. Một script kiểm tra chỉ đọc

~~~bash
#!/usr/bin/env bash

printf 'Effective UID: %s\n' "$(id -u)"
printf 'Real UID: %s\n' "$(id -ru)"
printf 'Effective user: %s\n' "$(id -un)"
printf 'Working directory: %s\n' "$(pwd -P)"
printf 'HOME is set: '
if [[ -v HOME ]]; then
    printf 'yes\n'
else
    printf 'no\n'
fi
printf 'PATH is set: '
if [[ -v PATH ]]; then
    printf 'yes\n'
else
    printf 'no\n'
fi
~~~

Cú pháp <code>[[ -v NAME ]]</code> dành cho **Bash có hỗ trợ**, không phải một test POSIX <code>/bin/sh</code> portable. Để an toàn, script không dump toàn bộ environment, không chạy tool thay đổi hệ thống và không cần quyền cao.

### 17.2. Cách xác định command được tìm thấy

~~~bash
command -v my-tool
type -a my-tool
~~~

<code>command -v</code> và <code>type -a</code> là công cụ chẩn đoán trong Bash/shell tương ứng, nhưng <code>type</code> có thể hiển thị aliases/functions của shell, không chỉ file trên PATH. Một lệnh chạy qua sudo có cơ chế lookup khác với alias/function trong shell caller.

Để kiểm tra command target, tốt nhất là có **một executable path thật do bên quản trị xác nhận** và biết rule sudoers cho phép gì, không thử ngẫu nhiên nhiều tên command dưới quyền cao.

### 17.3. Nếu đã được phép kiểm tra target bằng sudo

Ví dụ chỉ đọc và không prompt:

~~~bash
# Chỉ thực hiện khi có quyền đã cấp:
# sudo -n -u target_user -- /usr/bin/id -u
~~~

Nếu lệnh trả nonzero, có thể do quyền, chưa có xác thực, đường dẫn sai hoặc môi trường policy. Không kết luận chỉ dựa vào một exit code mà không xem loại lỗi. Không tăng quyền/chỉnh sudoers để ép lệnh chạy.

### 17.4. Đừng coi SUDO_USER là bằng chứng độc lập

Nếu command do sudo khởi chạy, một số biến <code>SUDO_USER</code>, <code>SUDO_UID</code>, <code>SUDO_GID</code> có thể giúp ghi nhận thông tin người gọi trong ngữ cảnh được sudo tạo. Nhưng một process bình thường cũng có thể **đặt chuỗi cùng tên**.

Với authorization, phải dùng credentials/OS policy thực. Với audit có yêu cầu pháp lý/bảo mật, dùng logging do hệ thống quản lý và bảo vệ thay vì chỉ ghi một environment string.
## 18. Login shell, startup files và biến do shell tự đặt lại

Sau khi sudo/su dựng environment, nếu command đích là một **shell**, bản thân shell có thể đọc thêm startup files và thay biến hoặc shell options. Đây là lý do hai cách chạy cùng UID nhưng khác kiểu shell vẫn có thể cho <code>PATH</code> hoặc locale khác nhau.

### 18.1. Mô hình Bash startup chỉ mang tính định hướng

| Tình huống | Những nguồn startup thường liên quan |
| --- | --- |
| Bash interactive login | Một số profile ở hệ thống và user theo quy tắc Bash |
| Bash interactive non-login | Thường dùng Bash rc files cho phiên tương tác |
| Bash noninteractive | Không mặc nhiên nạp cùng interactive rc; có những cơ chế riêng như <code>BASH_ENV</code> |
| <code>sudo -i</code> với Bash target | Có thể tạo ngữ cảnh login Bash |
| <code>sudo -s</code> với Bash target | Thường không mặc định là login Bash |
| <code>sudo command</code> chạy executable trực tiếp | Không tự biến thành Bash interactive/login |

Không được dùng bảng này làm danh sách startup files cố định cho mọi shell hoặc OS. <code>zsh</code>, <code>dash</code>, <code>fish</code> có quy tắc khác Bash; một distro có thể có cấu hình hệ thống riêng.

### 18.2. BASH_ENV là biến nhạy với noninteractive Bash

Một số cách gọi Bash noninteractive có thể đọc file được chỉ ra bởi <code>BASH_ENV</code> theo quy tắc Bash. Khi chạy script có quyền cao, việc giữ một biến như vậy từ caller có thể ảnh hưởng những lệnh khởi tạo trước script.

Đó là ví dụ điển hình cho việc **environment có thể dẫn đến thực thi code**, chứ không chỉ là chuỗi cấu hình hiển thị. Không giữ các biến điều hướng shell startup/runtime nếu không có nhu cầu chính thức và policy chặt.

### 18.3. Aliases, functions không tự đi qua process boundary

~~~bash
report_status() { printf 'from current Bash\n'; }

# Shell function không mặc nhiên hiện diện trong shell child khác.
# Đừng dùng sudo để cố gọi trực tiếp tên function này.
~~~

Ngay cả khi một biến được export, aliases/functions là một tầng khác của shell. Một số cơ chế đặc biệt có thể serialize/export functions, nhưng không nên dùng chúng để tự đưa code từ caller vào privileged shell; đây là bề mặt rủi ro cao và phụ thuộc implementation.

### 18.4. Umask có thể làm file mới mang quyền khác

Khi command qua sudo/su tạo file, ngoài UID/GID và environment còn có <code>umask</code> và quyền mặc định của thư mục. Một login shell có thể thay umask.

Kiểm tra chỉ đọc:

~~~bash
umask
id -u
id -g
~~~

Nếu một command tạo file với mode/owner bất ngờ, đừng chỉ kiểm tra HOME/PATH. Kiểm tra identity, umask, ACL, directory permissions và ứng dụng đang dùng cách tạo file nào.

## 19. CI, cron, systemd và container: sudo/su không thay thế launcher config

Một script chạy thành công trong terminal cá nhân nhưng thất bại trong scheduler có thể do **môi trường khởi chạy khác**, không chỉ thiếu sudo.

### 19.1. CI runner thường là process tồn tại lâu

Một CI runner có thể chạy dưới service account riêng, tạo jobs với environment do hệ thống CI xây dựng. PATH/HOME của runner có thể khác terminal của developer.

Giải pháp ổn định:

- Pin tool version và executable path theo runner image.
- Cung cấp những biến không nhạy cảm trong job config được quản lý.
- Dùng secret store của CI cho credentials thay vì đưa secret vào <code>sudo -E</code>.
- Gọi lệnh theo privilege rule cụ thể; không phụ thuộc password prompt tương tác.
- Thu exit status và output từ **chính process được chạy trong job**.

### 19.2. systemd service có environment và identity riêng

Với systemd, một service unit có thể khai báo <code>User=</code>, <code>Group=</code> và cách truyền environment, cùng sandboxing/working directory theo unit. Đó là một cách trực tiếp để chạy service dưới identity phù hợp, **không cần tự nhúng sudo trong process chính** của service.

Ví dụ *mô hình* về mục đích, không phải unit file được yêu cầu tạo:

~~~text
Service identity: dedicated_service_user
Environment: explicit non-secret configuration
Working directory: known service-owned directory
Executable: absolute path to verified binary
Secrets: service manager / external secret source
Logs and exit status: monitored by service manager
~~~

Không sửa units hoặc restart services production chỉ để thực hành bài này.

### 19.3. Cron có PATH tối giản

Cron thường chạy lệnh trong environment **ít biến hơn** interactive login shell, tùy implementation và crontab. Một cron job không tìm được executable không nhất thiết là do sudo; có thể do PATH scheduler không chứa thư mục tool.

Khi debug, xác định môi trường của **cron process**, dùng executable path rõ và đặt giá trị cần thiết theo cơ chế của scheduler. Không thêm <code>sudo -i</code> chỉ để nạp profile interactive của người dùng.

### 19.4. Container và namespaces làm cách hiểu UID phức tạp hơn

Một container có thể chạy process với UID 0 **bên trong namespace/container** nhưng quyền thực trên host còn phụ thuộc user namespaces, capabilities, mounts và các chính sách bảo mật khác. Môi trường của container thường đến từ image, orchestrator và entrypoint.

Không suy rằng <code>USER=root</code> trong container tương đương toàn quyền host. Và không coi <code>sudo</code> là công cụ mặc định cần có bên trong mọi container; nhiều image không cài sudo.

### 19.5. Windows PowerShell không dùng sudo/su theo cùng mô hình

Trên Windows, <code>Run as administrator</code>, UAC, token elevation và <code>Start-Process -Verb RunAs</code> thuộc mô hình bảo mật Windows; không tương đương 1:1 với sudoers hoặc util-linux su.

Trong WSL, <code>sudo</code> là công cụ của môi trường Linux WSL, hoạt động theo user/policy của Linux instance, không mặc nhiên cấp một Windows Administrator token cho ứng dụng Windows.

Vì module cũng học PowerShell, cần biết **đang chạy OS nào** trước khi chuyển các khái niệm về quyền và environment sang platform khác.

## 20. Shell quoting, redirection và pipeline khi có sudo

Không phải mọi lỗi sau sudo đều là lỗi lọc biến. Shell parser có thể quyết định **thứ tự redirection, variable expansion và nơi command được thực thi**.

### 20.1. Redirection thường do shell caller xử lý

Xét cách gọi:

~~~bash
# Chỉ minh họa, không ghi file hệ thống:
# sudo some-command > /protected/path/output.txt
~~~

Trong một shell thông thường, dấu <code>></code> được **shell caller** xử lý **trước khi** sudo chạy command. Nếu caller không có quyền ghi path, redirection có thể thất bại, dù command dự kiến chạy dưới quyền cao.

Điều đó không liên quan trực tiếp đến <code>env_keep</code> hoặc <code>secure_path</code>.

**Không** chữa lỗi bằng cách tùy tiện bao toàn command trong <code>sudo sh -c '...'</code> với input chưa tin cậy: cách làm này tạo thêm parser và có nguy cơ injection. Với tác vụ quản trị hợp pháp, dùng API/file-write của chương trình được quản trị và quy trình có giới hạn quyền phù hợp.

### 20.2. Dấu nháy quyết định shell nào expand biến

~~~bash
printf 'caller HOME: %s\n' "$HOME"

# Chỉ minh họa sự khác biệt parse:
# sudo /bin/sh -c 'printf "target HOME: %s\n" "$HOME"'
~~~

Trong lệnh minh họa thứ hai, chuỗi lệnh đặt trong **single quotes** của caller; <code>$HOME</code> được shell đích trong ngữ cảnh target xử lý. Nếu outer shell mở rộng <code>$HOME</code> trước khi sudo chạy, giá trị có thể là HOME caller dù process đích có environment khác.

Với script vận hành, hạn chế command strings nhiều lớp <code>sh -c</code>; hãy truyền arguments rõ và dùng executable/script đáng tin.

### 20.3. Pipeline truyền data, không chia sẻ environment

~~~bash
producer | consumer
~~~

Trên Unix, pipeline thường nối stdout của producer với stdin của consumer. Nó không biến environment của hai process thành một bảng chung. Nếu một chặng chạy qua sudo/su, nó có thể có identity/environment khác chặng kia. Đặc biệt stderr không tự đi vào stdin của consumer trừ khi redirect.

Đừng gộp logs/credentials của privileged command vào stdout của một parser chỉ để tiện xử lý. Giữ output machine-readable, stderr, exit status và quyền truy cập thông tin đúng mục đích.

### 20.4. Exit code của sudo có thể phản ánh nhiều lớp lỗi

Khi chạy:

~~~bash
# Minh họa, chỉ nếu đã có quyền:
# sudo -n -- /usr/bin/id -u
~~~

Kết quả thất bại có thể do:

- Policy từ chối.
- Chưa có xác thực mà <code>-n</code> không cho prompt.
- Command không tồn tại hoặc không thực thi được.
- Lỗi bản thân chương trình đích.
- Lỗi session/launcher khác.

Đừng suy từ “exit code khác 0” rằng target app đã chạy rồi lỗi. Cần phân loại output/status theo tài liệu sudo và command, đồng thời không dựa vào một message text theo locale làm API tuyệt đối.

## 21. Bảng chẩn đoán tổng hợp

| Biểu hiện | Nguyên nhân khả dĩ | Chẩn đoán ít tác động |
| --- | --- | --- |
| Lệnh thường chạy, sudo báo not found | secure_path/PATH khác | Xem command path caller và policy target |
| sudo -E bị từ chối | Sudoers không cho preserve | Xem quyền được cấp, yêu cầu rule chính thức |
| sudo -E vẫn không giữ PATH | secure_path/loader/policy | Không suy -E override mọi biến |
| Process target thấy HOME của caller | Mode/policy preserve biến hoặc shell startup | So UID, HOME, cwd và hành vi app |
| Process tạo file root-owned trong home user | HOME/cwd/config không khớp identity | Kiểm tra path và owner trước tác vụ |
| su - khác su về PATH | Login environment khác non-login | Xem cách khởi chạy shell |
| su - không giữ custom var | Login mode làm sạch môi trường | Dùng contract truyền config phù hợp |
| su -p không giữ biến như mong đợi | Triển khai, login mode hoặc PAM | Kiểm tra version su và policy |
| LANG/LC khác sau sudo | Sudoers/PAM/profile | Quan sát đúng process target |
| Tool Python nạp module lạ | PYTHONPATH/module paths không tin | Quản lý runtime và import path |
| Tool tìm library khác | Loader/runtime paths và secure execution | Không dùng LD_* để “lách” lọc |
| sudo: permission denied trên file | OS filesystem rights/ACL | Không đánh đồng với lỗi PATH |
| Redirect >file bị permission denied | Redirection chạy ở shell caller | Xác định bên nào thực hiện I/O |
| Lỗi chỉ xảy ra trong cron | Scheduler PATH/HOME khác | Cấu hình đúng launcher/job |
| Lỗi chỉ xảy ra trong CI | Runner account/environment khác | In chẩn đoán không nhạy cảm trong job |
| Service dùng biến cũ | Service chạy lâu, không reload env | Xem service config/restart policy |
| USER cho biết root nhưng id khác | Biến USER là text, không phải credential | Dùng id, không cấp quyền dựa env |
| SUDO_USER vắng mặt | Không chạy qua sudo hoặc policy/context khác | Không dùng làm điều kiện bắt buộc cho OS identity |
| Script cần password prompt trong CI | Dùng sudo tương tác sai ngữ cảnh | Rule tối thiểu đã cấp, noninteractive contract |
| App đọc config sai account | HOME/XDG variables không phù hợp | Xác định target user và config path |
| Command output thay ngôn ngữ | Locale thay đổi | Parse format ổn định; pin locale khi được phép |
| Proxy khác dẫn tới network lỗi | HTTP_PROXY/NO_PROXY thay | Xác minh policy và điểm kết nối thật |
| Lệnh chạy trong sudo -i nhưng không qua sudo command | Login startup đã đặt PATH/config | Tránh phụ thuộc profile interactive |
| Cấp quyền rộng để sửa env | Thiết kế policy quá rộng | Chuyển sang rule và variable allowlist tối thiểu |

### 21.1. Quy trình chẩn đoán 10 bước

1. **Xác định lỗi:** thiếu command, permission denied, missing config hay thất bại xác thực?
2. **Xem credentials caller** qua <code>id</code>, không dựa vào USER/LOGNAME.
3. **Xác định target identity** và cách gọi sudo/su chính xác.
4. **Kiểm tra quyền đã cấp** bằng phương pháp được quản trị hỗ trợ, không tự thay rule.
5. **Xác định mode:** command trực tiếp, login shell hay non-login shell?
6. **Ghi nhận cwd, HOME, PATH và config path** trong context liên quan, tránh in secrets.
7. **Xem những bộ lọc áp dụng:** env_reset, env_keep, secure_path, PAM, loader.
8. **Kiểm tra command lookup/quoting/redirect** riêng với policy environment.
9. **Thử bằng một task chỉ đọc và biến giả** nếu được cấp quyền, không đụng data production.
10. **Chọn giải pháp ít quyền nhất:** executable path rõ, config đầu vào rõ, policy tối thiểu, có kiểm thử và rollback.

**Không** bắt đầu bằng <code>sudo -E</code>, sửa sudoers hoặc vô hiệu hóa bảo vệ loader khi chưa biết lỗi thuộc tầng nào.
## 22. Bài tập tự kiểm tra kèm đáp án

Những bài dưới đây ưu tiên **phân tích hiện tượng** hoặc chạy lệnh chỉ đọc trong shell thông thường. Không yêu cầu tài khoản root, không cần sửa sudoers và không yêu cầu dùng <code>su</code> trên máy thật.

### Bài 1. USER=root có chứng minh process là root?

~~~bash
USER=root id -u
~~~

**Đáp án:** không. Environment variable <code>USER</code> chỉ là text; <code>id -u</code> đọc effective UID thực của process. Nếu caller thường là non-root thì output vẫn tương ứng UID của user đó.

### Bài 2. Tại sao sudo không tìm được tool ở ~/.local/bin?

**Câu hỏi:** shell thường có PATH chứa <code>/home/u/.local/bin</code>, sudo process dùng PATH không có thư mục này. Lỗi do quyền root thấp hơn user thường?

**Đáp án:** không phải kết luận đúng. Đây có thể là cơ chế <code>secure_path</code> hoặc policy reset PATH. Cần phân biệt **command lookup** với **filesystem permissions** và hỏi có executable được quản trị nào phù hợp.

### Bài 3. sudo -E có bảo đảm giữ tất cả environment?

**Đáp án:** không. Nó yêu cầu giữ environment khi sudoers/policy cho phép, nhưng vẫn có các biến bị cấm, môi trường được đặt lại, <code>secure_path</code> và bảo vệ từ runtime/loader. Không dùng <code>-E</code> như biện pháp mặc định để chữa thiếu một biến.

### Bài 4. env_reset có làm process không còn biến nào?

**Đáp án:** không. <code>env_reset</code> thường tạo minimal environment và có thể cho giữ một số biến; PAM, policy và chương trình đích có thể thêm biến. Mục tiêu là môi trường được kiểm soát, không phải rỗng tuyệt đối.

### Bài 5. env_keep và env_check có nghĩa giống nhau?

**Đáp án:** không. <code>env_keep</code> dùng cho danh sách tên có thể được giữ; <code>env_check</code> liên quan kiểm tra giá trị của những biến được chỉ định theo sudoers. Cả hai không thay validation theo hợp đồng của ứng dụng.

### Bài 6. Có thể dùng secure_path chứa thư mục writable của user khác?

**Đáp án:** không nên. Một executable giả mạo trùng tên trong thư mục ghi được bởi bên không tin cậy có thể bị chọn. Ưu tiên path có owner/permissions được kiểm soát và rule cho command thật sự cần.

### Bài 7. HOME và cwd có luôn đi cùng nhau?

~~~bash
pwd -P
printf 'HOME=%s\n' "$HOME"
~~~

**Đáp án:** không. Cwd là thuộc tính process; HOME là biến môi trường. <code>sudo command</code> có thể đổi HOME theo policy nhưng vẫn giữ cwd của caller, hoặc shell startup có thể thay một trong hai.

### Bài 8. Một process có EUID của target nhưng USER của caller được không?

**Đáp án:** có thể, tùy môi trường và mode preserve. Không dùng biến <code>USER</code> để xác thực quyền. Dùng <code>id</code>/OS credentials.

### Bài 9. su - user và su user có chắc cùng environment?

**Đáp án:** không. Login mode thường reset nhiều biến, chuyển thư mục và khởi động login shell; non-login mode có thể giữ nhiều giá trị hơn. PAM và implementation quyết định chi tiết.

### Bài 10. su -p có cho phép giữ tất cả biến trong mọi trường hợp?

**Đáp án:** không có bảo đảm. Tùy version <code>su</code>, login mode, PAM và biến đặc biệt, <code>-p</code>/<code>-m</code> có thể có giới hạn, bị bỏ qua hoặc không phù hợp với cách gọi.

### Bài 11. Chạy sudo -i để có PATH của root có phải thiết kế tốt cho CI?

**Đáp án:** không phải mặc định. Nó có thể phụ thuộc login profile, startup output hoặc biến cấu hình ngoài hợp đồng job. CI nên có executable path, target identity, biến cần thiết và mã thoát rõ.

### Bài 12. Vì sao một function Bash không tự gọi được bằng sudo?

~~~bash
show_status() { printf 'caller function\n'; }
# sudo show_status
~~~

**Đáp án:** function thuộc state của shell caller, không phải một executable mà sudo tự biết. Đóng gói logic thành script tin cậy và gọi đường dẫn phù hợp nếu nhiệm vụ được phép.

### Bài 13. PAM có thể làm gì với environment?

**Đáp án:** PAM session/environment modules có thể đặt, giữ hoặc thay biến theo cấu hình, nên environment cuối cùng không nhất thiết chỉ phản ánh sudoers hoặc shell caller. Không suy PAM luôn dùng cùng file hay thứ tự trên mọi hệ.

### Bài 14. Giữ LD_PRELOAD có an toàn nếu cần “đúng runtime”?

**Đáp án:** không thể kết luận như vậy. Biến này có thể tác động dynamic loading và có cơ chế bảo vệ loader đặc biệt. Không thử library injection dưới quyền cao; dùng runtime/dependencies được kiểm soát và policy chính thức.

### Bài 15. Biến SUDO_USER có đủ làm authorization không?

**Đáp án:** không. Đó là metadata ở một số process do sudo tạo; một chương trình thường vẫn có thể đặt environment variable cùng tên. Cần kiểm tra identity/permission qua OS.

### Bài 16. Dùng redirection sau sudo có làm shell caller ghi file bằng root?

~~~bash
# sudo some-command > /protected/output
~~~

**Đáp án:** thông thường không. Dấu <code>></code> được shell caller xử lý khi chuẩn bị command. Lỗi quyền ở output path có thể xảy ra trước khi sudo command chạy. Không nhầm với lỗi environment.

### Bài 17. Vì sao LANG bị mất và output đổi ngôn ngữ?

**Đáp án:** sudoers, PAM hoặc login shell có thể thay locale. Dùng machine-readable output, định dạng cố định và cấu hình được phép; không phụ thuộc parse message người dùng ở một ngôn ngữ nhất định.

### Bài 18. env -i có cấp quyền root không?

~~~bash
env -i PATH=/usr/bin:/bin /usr/bin/id -u
~~~

**Đáp án:** không. Nó chỉ tạo environment tối giản cho child; UID vẫn theo người gọi trừ khi có cơ chế OS khác được cấp phép.

### Bài 19. Sau sudo command, shell cha có nhận PATH/HOME target không?

**Đáp án:** không tự nhận. Sudo khởi chạy process riêng, thường có environment riêng; nó không sửa ngược environment của shell caller sau khi thoát. Nếu dùng interactive shell, người dùng đang ở trong shell con cho tới lúc exit.

### Bài 20. CI cần một biến nhưng sudo -E bị từ chối: làm gì?

**Đáp án:** xác định chính xác biến cần thiết, dữ liệu có nhạy cảm/ảnh hưởng runtime không, command đích nào cần nó, và xin chính sách tối thiểu phù hợp từ người có quyền. Có thể cấu hình job/launcher hoặc application API để tránh truyền biến qua boundary sudo. **Không** sửa sudoers bừa bãi, không dùng wrappers để vượt lọc, không mở đặc quyền rộng.

## 23. Tình huống tổng hợp: CI chạy tool dưới service account khác

Một đội phát triển có job CI chạy dưới tài khoản <code>ci-runner</code> và cần thực hiện một bước phân tích dưới tài khoản service riêng <code>analysis-user</code>. Trong terminal cá nhân, <code>analyze-cli</code> chạy được. Nhưng trong CI, lệnh qua sudo báo không tìm thấy, hoặc ghi file cache vào thư mục sai.

Đội muốn sửa lỗi **mà không cấp quyền root không giới hạn và không rò secrets**.

### 23.1. Sơ đồ các ranh giới

~~~mermaid
flowchart TD
    A["Developer interactive shell"] --> B["PATH có tool riêng"]
    C["CI runner service"] --> D["Environment E1 của job"]
    D --> E{"sudo policy cho command cụ thể"}
    E --> F["Identity analysis-user"]
    E --> G["Environment E2: PATH/HOME/locale chọn lọc"]
    F --> H["analyze-cli"]
    G --> H
    H --> I["Output, status, cache files theo quyền target"]
~~~

Một CI job chạy được trong terminal của developer **không chứng minh** runner có cùng account, PATH, profile hay sudo policy. Nên điều tra trực tiếp trong runner context.

### 23.2. Chẩn đoán trước khi thay policy

Từ một bước Bash trong CI (chỉ đọc):

~~~bash
printf 'Runner effective UID: %s\n' "$(id -u)"
printf 'Runner cwd: %s\n' "$(pwd -P)"

if command -v analyze-cli >/dev/null 2>&1; then
    printf 'Tool is discoverable in runner PATH\n'
else
    printf 'Tool is not discoverable in runner PATH\n'
fi

# Không in toàn bộ env và không thử sudo với lệnh chưa được cấp phép.
~~~

Những câu hỏi tiếp theo:

1. Tool có thật được cài ở **máy/runner image** không?
2. Binary thuộc thư mục nào, ai có thể ghi vào đó?
3. Policy sudo có cho phép **đúng command path** và đúng Runas user không?
4. Target có HOME/cwd phù hợp và quyền ghi output/cache không?
5. Tool có dùng Python module paths, config XDG hoặc proxy cần kiểm soát không?
6. Job có bí mật nào cần truyền hay có thể tránh truyền hoàn toàn?
7. Runner có đang phụ thuộc login profile không?
8. Khi command lỗi, đó là sudo authorization error hay application exit status?

### 23.3. Một hướng thiết kế có giới hạn quyền

Thay vì yêu cầu “sudo chạy mọi thứ với môi trường caller”, hệ thống có thể được người quản trị thiết kế để:

- Tool ở **absolute path do admin quản lý**, phiên bản được pin.
- Executable cùng dependencies nằm ở nơi user không tin cậy không thể ghi.
- Rule cho phép **một command/target user cụ thể** theo nhu cầu nghiệp vụ, không cho wildcard quá rộng.
- Biến cấu hình không nhạy cảm được truyền theo API hoặc allowlist chính thức.
- Secrets lấy từ secret store được hỗ trợ bởi job/service, với quyền và log policy rõ.
- Target HOME/cache/output được thiết kế đúng owner và cleanup.
- Job thu stdout, stderr, exit status và không lộ các biến môi trường.
- Bước gọi là noninteractive theo rule được cấp quyền; nếu bị từ chối phải fail, không tự đổi route để lách.
- Có review, kiểm thử và rollback khi policy hay deployment thay đổi.

Đó là một **thiết kế tham chiếu**, không phải yêu cầu người học tạo sudoers rule hoặc thay cấu hình máy thật.

### 23.4. Phân biệt hai kết quả

**Kết quả A:** <code>sudo</code> từ chối chạy vì không được phép. Đây là **authorization failure**; phải điều chỉnh nhu cầu/quyền qua quy trình quản trị, không sửa PATH hoặc dùng <code>-E</code> như công cụ bypass.

**Kết quả B:** <code>sudo</code> cho phép, tool bắt đầu chạy nhưng báo thiếu config/tool. Đây có thể là **environment, PATH, HOME, dependency, cwd hoặc application configuration**. Xử lý bằng cách quan sát đúng target, quản trị dependencies và chỉ giữ biến được phép cần thiết.

### 23.5. Tiêu chí hoàn thành cho CI

1. Job chạy dưới **đúng service account**, không cần đặc quyền vượt nhu cầu.
2. Executable thực sự được chọn có đúng đường dẫn và phiên bản tin cậy.
3. Môi trường target được giới hạn và xác minh những biến thật sự cần.
4. Không đưa PATH writable của caller vào privileged command lookup.
5. Không tạo file owner sai hoặc đặt cache/config ở home không phù hợp.
6. Không lộ token/secret qua environment dump, stdout hoặc error reports.
7. Mã thoát được truyền về CI chính xác khi policy từ chối hoặc app lỗi.
8. Workflow chạy được ở fresh runner, không phụ thuộc profile tương tác của developer.
9. Thay đổi policy/deployment có kiểm thử, review và rollback.
10. Không dùng đường vòng để vượt qua một quyền chưa được cấp.

**Kết luận của tình huống:** command under sudo không chỉ đổi UID. Nó cần **một contract rõ về command path, target account, environment, dữ liệu, permissions và error handling**.
## 24. Checklist thực hành: đổi danh tính mà không đánh mất kiểm soát môi trường

Trước khi quyết định sử dụng <code>sudo</code>, <code>su</code> hoặc giữ biến qua một boundary đặc quyền, hãy kiểm tra theo từng nhóm.

### 24.1. Danh tính và phạm vi quyền

- **Biết process đang chạy dưới identity nào.** Dùng OS credentials và <code>id</code>, không chỉ nhìn <code>$USER</code>.
- **Xác định target identity cần thiết.** Không chọn root nếu một service account có quyền nhỏ hơn đã đáp ứng nghiệp vụ.
- **Dùng sudo/su đúng mục đích.** <code>sudo command</code> cho tác vụ cụ thể, <code>su</code> cho shell/command của account khác khi được phép.
- **Không đánh đồng authentication với authorization.** Đã nhập password không có nghĩa được phép chạy mọi command.
- **Không tự mở sudoers rules.** Chỉ administrator được ủy quyền mới điều chỉnh policy theo review và rollback.
- **Không coi SUDO_USER là kiểm tra quyền.** Nó là metadata environment, không thay kernel credential.

### 24.2. Cách khởi chạy

- **Biết mình gọi command trực tiếp hay một shell.** Một shell tạo thêm lớp parse và có startup behavior.
- **Phân biệt <code>sudo -s</code> và <code>sudo -i</code>.** Login mode có thể thay cwd, HOME, PATH, profile và locale.
- **Phân biệt <code>su target</code> và <code>su - target</code>.** Non-login và login environments có thể khác đáng kể.
- **Không dựa vào <code>su -p</code> trên mọi OS** mà chưa xác minh implementation/PAM.
- **Tránh phụ thuộc profile interactive trong automation.** Dùng command, parameters và cấu hình rõ.
- **Biết shell nào expand biến trước khi sudo chạy.** Khác biệt single/double quotes có thể đổi nguồn HOME/PATH.
- **Nhớ redirection <code>></code> thường do caller shell làm.** Đừng chẩn đoán lỗi ghi output nhầm thành env filtering.

### 24.3. Chính sách môi trường

- **Xác định <code>env_reset</code> và rule thực tế.** Environment có thể bị xây dựng lại.
- **Xem nhu cầu <code>env_keep</code> có chọn lọc.** Không giữ mọi biến chỉ vì một biến bị thiếu.
- **Hiểu <code>env_delete</code>/<code>env_check</code>** là một lớp lọc, không phải validation đầy đủ.
- **Kiểm tra <code>secure_path</code>** trước khi cho rằng sudo phải tìm được mọi executable của caller.
- **Đừng mặc định <code>-E</code> luôn được phép.** Policy có thể từ chối hoặc tiếp tục thay biến.
- **Không coi <code>--preserve-env</code> là cách vượt policy.** Chỉ giữ những biến cần và được phê duyệt.
- **Nhớ PAM và shell startup có thể chỉnh environment sau bước lọc ban đầu.**
- **Không giữ biến nạp code tùy ý** như <code>LD_PRELOAD</code>, module search paths hoặc các shell startup variables khi không có nhu cầu được quản trị.

### 24.4. PATH, HOME, filesystem và runtime

- **Kiểm tra executable path thật.** Một tên command tìm thấy không đảm bảo đúng binary/version.
- **Tránh PATH writable bởi bên không tin cậy** khi process có quyền cao.
- **Không chỉ đổi HOME để chữa permission denied.** Kiểm tra application config, cwd, owner, ACL và umask.
- **Cẩn trọng với XDG_CONFIG_HOME, XDG_CACHE_HOME, TMPDIR.** Các biến này quyết định nơi privileged process đọc/ghi dữ liệu.
- **Biết locale/proxy làm đổi behavior của app.** Không parse thông báo dạng người đọc khi có API dữ liệu có cấu trúc.
- **Chọn dependencies/version tin cậy.** Đường dẫn tuyệt đối của executable chính chưa đủ nếu nó nạp module hoặc gọi tool khác từ PATH.
- **Không tự đưa user secrets vào command đặc quyền.** Dùng secret store/IPC chính thức khi cần và kiểm soát log.

### 24.5. Automation và vận hành

- **Ưu tiên environment của job/launcher rõ ràng** thay vì trông đợi terminal cá nhân giống CI runner.
- **Biết cron, systemd, container và WSL có context riêng.**
- **Dùng noninteractive behavior khi workflow yêu cầu**, theo rule đã được cấp, để job fail rõ nếu không có quyền.
- **Thu stdout, stderr và exit code riêng**; không dựa vào một dòng output duy nhất để đoán mọi nguyên nhân lỗi.
- **Tối thiểu hóa quyền và biến môi trường**, tránh mở rộng đặc quyền khi chỉ cần cài hoặc tìm đúng tool.
- **Dùng phép thử chỉ đọc** để phân biệt environment, identity và policy trước khi sửa cấu hình.
- **Không dump toàn bộ env ra logs/tickets.** Secret có thể nằm trong một biến ít ai ngờ tới.
- **Có rollback khi thay policy, launcher hoặc tool deployment.** Không thay đổi dịch vụ production chỉ để hoàn thành bài thực hành.

### 24.6. Sơ đồ quyết định khi một command chỉ lỗi dưới sudo/su

~~~mermaid
flowchart TD
    A["Command lỗi khi qua sudo / su"] --> B{"Có được policy cho phép chạy?"}
    B -->|Không| C["Yêu cầu quyền tối thiểu qua quy trình chính thức"]
    B -->|Có| D{"Command target có bắt đầu thực thi?"}
    D -->|Không| E["Kiểm tra path, loader, quyền executable, target"]
    D -->|Có| F{"Lỗi do file, config hoặc biến?"}
    F -->|Có| G["So HOME, cwd, PATH, locale, XDG và app config"]
    F -->|Không rõ| H["Thu exit code + stderr có giới hạn, phân loại lỗi"]
    G --> I{"Một biến thật sự cần giữ?"}
    I -->|Có| J["Chỉ truyền biến đã được policy phê duyệt"]
    I -->|Không| K["Giữ environment tối thiểu; sửa command/config"]
    J --> L["Kiểm thử đúng target + rollback"]
    K --> L
    E --> L
    H --> L
~~~

Sơ đồ dùng để **định hướng chẩn đoán**, không phải thủ tục cấp quyền. Bất cứ bước nào đòi thay sudoers, service config hoặc filesystem có quyền cao đều phải theo quy trình và vai trò quản trị phù hợp.

### 24.7. Năm câu kiểm tra cuối cùng

1. **Ai đang chạy?** Xác định UID/GID và target từ OS credentials.
2. **Lệnh nào đang chạy?** Biết executable path, arguments, shell/launcher và policy thực tế.
3. **Với environment nào?** Biết những tên được giữ, loại, ghi đè và lý do.
4. **Ai sở hữu dữ liệu?** Biết cwd, HOME, temp/cache/output paths, quyền file và secrets.
5. **Khi thất bại, ai biết?** Đảm bảo stderr, exit status, audit và rollback đúng lớp.

---

**Ghi nhớ:** <code>sudo</code> và <code>su</code> không chỉ thay danh tính thực thi; chúng còn có thể **dựng lại môi trường của command/shell đích**. Với sudoers, <code>env_reset</code>, <code>env_keep</code>, <code>env_delete</code>, <code>env_check</code> và <code>secure_path</code> là các công cụ kiểm soát biến, nhưng **không có một danh sách giữ/xóa áp dụng cho mọi máy**. <code>sudo -E</code> và các chế độ preserve chỉ là yêu cầu phải tuân theo policy; <code>sudo -i</code>, <code>sudo -s</code>, <code>su -</code> và <code>su</code> có thể tạo PATH, HOME, cwd và startup khác nhau. Biến environment như <code>USER</code> hay <code>SUDO_USER</code> **không phải OS credentials**. Khi tự động hóa, hãy xác định đúng target identity và command path, giữ **ít biến cần thiết nhất**, không đưa thư mục hoặc code không tin cậy vào môi trường đặc quyền, kiểm tra status/streams đúng nơi và ưu tiên **quyền tối thiểu, cấu hình rõ, khả năng kiểm thử và rollback**.