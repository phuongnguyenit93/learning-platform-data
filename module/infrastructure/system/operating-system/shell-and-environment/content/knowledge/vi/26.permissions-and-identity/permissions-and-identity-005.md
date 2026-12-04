# Thay người dùng và ảnh hưởng tới môi trường

## 1. Tình huống mở đầu: tên người dùng đã đổi nhưng lệnh vẫn không tìm thấy

Giả sử một chương trình chạy tốt trong terminal của tài khoản cá nhân nhưng thất bại khi chạy dưới danh tính của tài khoản dịch vụ. Người vận hành thử:

```bash
# Mô hình các lệnh kiểm tra, chỉ chạy sau khi có tài khoản đích
# và quyền được cấp chính thức:
# sudo -u service_user id
# sudo -u service_user env
# sudo -iu service_user
```

Tại sao một lệnh có thể dùng UID khác nhưng vẫn không có `PATH`, `HOME`, module, credential hay working directory mong muốn? Bởi **chuyển danh tính** và **khởi tạo môi trường làm việc** là hai việc có liên quan nhưng không đồng nhất.

Bài **“Thay người dùng và ảnh hưởng tới môi trường”** thuộc chương **Quyền và danh tính** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng dẫn làm chủ môi trường dòng lệnh, đường dẫn, quoting, biến môi trường, stdin/stdout, pipeline, mã thoát, script và đối chiếu Bash–PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Mục tiêu sau bài:**

1. Phân biệt real/effective user ID, nhóm và privilege với `USER`/`LOGNAME`/`HOME`.
2. Giải thích môi trường được **kế thừa**, **lọc**, **khởi tạo lại** và **nạp profile** ở những điểm nào.
3. Phân biệt các kiểu chạy `sudo -u`, `sudo -i`, `sudo -s`, `su`, `su -` và `runuser` trên hệ hỗ trợ.
4. Phân tích tác động tới `PATH`, `HOME`, `SHELL`, `PWD`, `TMPDIR`, `XDG_RUNTIME_DIR` và file permission.
5. Hiểu các ranh giới tương ứng trên Windows với token, `runas`, UAC, PowerShell, service và scheduled task.
6. Kiểm tra identity/environment bằng lệnh **chỉ đọc**, không phải tự tăng quyền hoặc sửa cấu hình hệ thống.
7. Thiết kế scripts/service/CI có quyền tối thiểu, dependency xác định và cách ghi log an toàn.

## 2. Ba lớp trạng thái: danh tính, environment và phiên shell

Một process có nhiều loại trạng thái độc lập:

| Tầng | Ví dụ | Quyết định điều gì? |
|---|---|---|
| **Identity/credentials của OS** | UID/EUID, GID, supplementary groups; Windows access token | Được phép đọc, ghi, thực thi tài nguyên nào |
| **Environment của process** | `HOME`, `USER`, `LOGNAME`, `PATH`, `TZ` | Dữ liệu đầu vào cho chương trình; cách nó tìm tool/config |
| **Shell session/application state** | Current directory, alias, function, options, profiles, open handles | Cách lệnh được resolve, parse và thực thi |

Một biến `USER=admin` trong environment **không cấp quyền admin**. Ngược lại, một process thực thi với effective UID của tài khoản khác **không được đảm bảo** đang có đúng environment của phiên login tài khoản đó.

Bởi vậy phải kiểm tra **hai loại bằng chứng**: identity thực tế theo kernel/token và environment thực tế trong **chính process lỗi**.

## 3. Sơ đồ luồng: launcher có thể can thiệp trước khi chương trình chạy

```mermaid
flowchart TD
    A["Terminal / SSH / CI / systemd / scheduler"] --> B["Launcher chọn user/token"]
    B --> C["Áp chính sách quyền và groups"]
    C --> D["Tạo hoặc lọc environment"]
    D --> E["Chọn working directory"]
    E --> F{"Có mở shell không?"}
    F -->|"Có"| G["Shell loại login/interactive và startup files"]
    F -->|"Không"| H["Executable được gọi trực tiếp"]
    G --> I["Program nhận identity + env + cwd"]
    H --> I
    I --> J["OS kiểm tra quyền; app tìm config và dependencies"]
```

Đây là một **mô hình kiểm tra**, không là cam kết thứ tự chính xác của mọi OS/launcher. Trong thực tế, credentials, groups, PAM sessions và environment setup có thể được điều phối theo các trình tự phức tạp hơn.

Ví dụ, `sudo` có chính sách `sudoers`, `su` có thể dùng PAM, service manager thiết lập chính sách riêng, và container runtime có thể chọn UID mà không có shell login nào.

## 4. Thay danh tính không tương đương tạo một phiên đăng nhập

Khi người dùng tương tác mở terminal, launcher có thể thiết lập:

- Home directory, working directory, locale, `PATH`, `SHELL` và các biến cho phiên.
- Shell startup files, alias và function.
- Session-related services, user bus, keyring/credential agent hoặc runtime directories.
- Authentication/authorization state cho một số ứng dụng.

Một lệnh “chạy dưới user khác” có thể **chỉ đổi thông tin credentials rồi exec chương trình**. Nó không có nghĩa toàn bộ phiên login, desktop session, DBus, agent, network mounts hay cấu hình cá nhân của user đích đã được khởi tạo.

**Đừng thử sửa lỗi thiếu profile bằng cách source mù `~/.bashrc`**, nhất là khi đang chạy lệnh có quyền cao. Profile là code có thể thực thi.

## 5. Linux/Unix: các lệnh kiểm tra identity ở trạng thái hiện tại

Các lệnh thường có trên hệ Unix-like:

```bash
id
id -u
id -un
id -g
id -gn
id -G
whoami
```

Ý nghĩa tiêu biểu:

| Lệnh | Quan sát |
|---|---|
| `id` | User/group IDs của process, có thể gồm real/effective và groups |
| `id -u` | Effective UID theo GNU coreutils và các hệ tương thích |
| `id -un` | Tên user ứng với effective UID |
| `id -g` | Effective GID |
| `id -gn` | Tên group ứng với effective GID |
| `id -G` | Danh sách group IDs liên quan |
| `whoami` | Tên tương ứng effective user ID trong cách triển khai thông dụng |

Các tên được tra qua **user database/NSS** hoặc cơ chế tương ứng, không chỉ đọc `USER`. Nếu tên không resolve, UID vẫn có thể tồn tại và có quyền theo kernel dù output tên bị lỗi.

Lệnh `id` và `whoami` mang tính quan sát; chúng không yêu cầu tăng quyền.

## 6. Real UID, effective UID và saved credentials

Trên hệ Unix có những trường như:

- **Real UID (RUID):** danh tính nguồn của process theo mô hình Unix.
- **Effective UID (EUID):** thường dùng trong kiểm tra quyền truy cập file và nhiều thao tác.
- **Saved set-user-ID:** hỗ trợ một số chuyển đổi EUID theo cơ chế kernel.
- **FSUID/FSGID:** trên Linux có cơ chế nội bộ phục vụ kiểm tra quyền filesystem.

Trong trường hợp thông thường, real và effective UID trùng nhau. Nhưng với chương trình setuid hoặc cơ chế ủy quyền, chúng có thể khác.

```bash
# Đọc UID thông thường:
id -u

# Trên những bản id hỗ trợ -r, đọc real UID:
id -ru
```

`id -u` và `id -ru` không phải lúc nào cũng khác nhau; trên shell cá nhân thường giống hệt. **Không tự coi `USER` hoặc `$HOME` là bằng chứng UID nào đang có hiệu lực.**

## 7. UID, GID và supplementary groups đều ảnh hưởng quyền

Một process còn có primary/effective group ID và danh sách supplementary groups. File có thể cho phép truy cập vì **group membership**, dù user không phải owner.

```bash
id -g
id -G
id -nG
```

Ví dụ một user chuyển sang tài khoản dịch vụ nhưng chương trình vẫn không đọc được file group-protected vì supplementary groups của process chưa đúng. Ngược lại, một nhóm bổ sung vô tình được giữ lại có thể cấp thêm quyền không mong muốn.

Tùy launcher, groups có thể được khởi tạo theo account database, theo phiên login, hoặc được chỉ định tường minh. **Không đoán group IDs của một process chỉ từ tài khoản được nhắc trên command line**; kiểm tra chúng trong process thực tế.

## 8. `id`, `whoami` và `logname` không trả lời cùng câu hỏi

`whoami` thường cho biết effective user name, còn `logname` trên Unix cố lấy thông tin **người dùng đăng nhập ban đầu** từ ngữ cảnh login/terminal khi có.

```bash
id -un
whoami

# Có thể không hoạt động trong CI/container không có login terminal:
# logname
```

Nếu gọi command dưới `sudo`, effective user có thể là tài khoản đích, nhưng login identity có thể vẫn liên hệ với người sử dụng terminal gốc. Trong service headless, `logname` có thể không có dữ liệu hợp lệ.

Không sử dụng `logname` để quyết định quyền truy cập; nó là một quan sát gắn với môi trường login, không thay thế kiểm tra identity/token của process.

## 9. Environment là bản chụp được truyền từ parent sang child

Trên POSIX-like OS, các environment variables được truyền cho child khi tạo process thông qua cơ chế exec/launcher. Child có thể thay environment của **chính nó và các child sau đó**, nhưng không tự sửa được environment của parent đã chạy.

```bash
(
  export LESSON_IDENTITY_CONTEXT=from_subshell
  printf 'Subshell variable: %s\n' "$LESSON_IDENTITY_CONTEXT"
)

printf 'Parent variable: <%s>\n' "${LESSON_IDENTITY_CONTEXT-}"
```

Ví dụ chạy trong subshell để không làm bẩn parent. Việc `sudo`/`su`/service manager **chọn biến nào được giữ hoặc bị lọc** còn phụ thuộc chính sách; chúng không đơn giản truyền nguyên toàn bộ environment trong mọi trường hợp.

## 10. `HOME`: dữ liệu hướng dẫn tìm config, không phải chứng minh user

`HOME` thường được ứng dụng sử dụng để tìm file cá nhân như `~/.config`, thư mục cache hoặc shell profile. Nhưng **`HOME` là biến môi trường có thể thay đổi**, không phải chứng chỉ danh tính.

```bash
printf 'Effective user: %s\n' "$(id -un)"
printf 'HOME env: <%s>\n' "${HOME-}"
printf 'PWD env: <%s>\n' "${PWD-}"
```

Một process có EUID của tài khoản B nhưng `HOME` vẫn là home của A có thể:

- Cố ghi config/cache vào thư mục A và bị từ chối.
- Vô tình đọc dữ liệu không phù hợp nếu quyền cho phép.
- Chạy plugin/command do A kiểm soát nếu ứng dụng lấy executable/config từ đường dẫn đó.
- Hiểu sai đường dẫn relative/tilde.

**Đừng “sửa” bằng `chmod 777` hoặc copy credential cá nhân sang tài khoản đích.** Hãy chọn environment/working directory phù hợp theo cơ chế launcher.

## 11. `USER` và `LOGNAME` không phải dữ liệu xác thực

`USER` và `LOGNAME` thường mô tả tài khoản theo convention của shell/session, nhưng có thể:

- Được inherited từ phiên gốc.
- Được launcher cập nhật theo chính sách.
- Bị đặt thành string khác UID thực tế.
- Hoàn toàn không tồn tại trong container/job tối giản.

Một ví dụ chỉ thay **environment của một child**, không đổi identity:

```bash
USER=someone_else LOGNAME=someone_else sh -c '
  printf "env USER=%s LOGNAME=%s\n" "${USER-}" "${LOGNAME-}"
  id -un
'
```

Dòng cuối `id -un` vẫn phản ánh effective UID của child. **Không dùng `$USER == root` làm cơ chế cấp quyền hoặc xác thực trong script.**

## 12. `PATH`: có thể khác khi đổi tài khoản hoặc dùng `sudo`

`PATH` xác định các thư mục shell hoặc launcher tìm executable bằng **tên không có slash**. Sau chuyển danh tính, giá trị PATH có thể:

- Được giữ một phần từ caller.
- Bị policy thay bằng `secure_path` hoặc default PATH.
- Được login shell khởi tạo lại.
- Bị shell startup files chỉnh tiếp.
- Không chứa `~/.local/bin` hay `/usr/local/bin` như terminal cá nhân.

```bash
printf 'PATH=<%s>\n' "${PATH-}"
command -v python3 || :
command -v git || :
```

Những lệnh trên chỉ quan sát trong phiên hiện tại. Khi xử lý chương trình chạy đặc quyền, **không tin PATH chứa thư mục writable bởi user không tin cậy**; hãy dùng executable path được xác minh hoặc một PATH tối giản theo policy.

## 13. `SHELL` không nhất thiết là shell thực sự đang parse lệnh

`SHELL` thường được thiết lập lúc login hoặc bởi launcher để nêu login shell của account. Giá trị này **không đảm bảo executable đang chạy là shell đó**.

```bash
printf 'SHELL env: <%s>\n' "${SHELL-}"
printf 'BASH_VERSION (neu dang o Bash): <%s>\n' "${BASH_VERSION-}"
```

Ví dụ một script chạy qua `/bin/sh` có thể inherited `SHELL=/bin/bash` của parent. Một process chạy trực tiếp không cần shell vẫn có thể có `SHELL`.

Để xác định interpreter của một script, xem **shebang**, lệnh launcher và process executable thực tế. Đừng dùng `$SHELL` làm kiểm tra duy nhất để quyết định cú pháp trong script.

## 14. Working directory và `PWD`: hai trạng thái liên quan nhưng khác nhau

Working directory thực tế của process thường được kernel giữ như trạng thái riêng. `PWD` là environment/shell variable mô tả working directory, có thể cũ hoặc bị thay giá trị.

```bash
pwd
pwd -P
printf 'PWD env=<%s>\n' "${PWD-}"
```

Một command chạy dưới tài khoản khác có thể **giữ nguyên current directory của caller** thay vì tự chuyển về home của account đích. Nếu thư mục không thể truy cập với credentials mới, `pwd`, relative paths hoặc mở file có thể lỗi.

**Không suy “đã thành user B” nên đang ở `/home/B`**. Nếu công việc cần một working directory xác định, cấu hình nó riêng ở launcher/service và xác nhận path được cấp quyền thích hợp.

## 15. `TMPDIR`, `XDG_RUNTIME_DIR` và dữ liệu dành riêng cho phiên

Các ứng dụng có thể dùng đường dẫn tạm/cấu hình của user:

| Biến/đường dẫn | Công dụng phổ biến | Rủi ro khi đổi identity |
|---|---|---|
| `TMPDIR` | Chỉ định nơi tạo tệp tạm trên Unix cho một số thư viện/tool | Không tồn tại, không có quyền ghi hoặc trỏ thư mục không tin cậy |
| `XDG_RUNTIME_DIR` | Directory runtime riêng cho user/session trên hệ theo XDG | Owner/mode không đúng UID mới; socket user bus/agent không sử dụng được |
| `XDG_CONFIG_HOME` | Gốc config user theo XDG | Có thể đọc nhầm config của caller |
| `XDG_CACHE_HOME` | Cache user | Lỗi permission hoặc ghi file sai owner |
| `DBUS_SESSION_BUS_ADDRESS` | Địa chỉ user-session bus khi được thiết lập | User đích có thể không có session bus tương ứng |
| `SSH_AUTH_SOCK` | Đường dẫn socket của SSH agent | Kế thừa socket không nghĩa user đích được quyền dùng |

`XDG_RUNTIME_DIR` theo XDG Base Directory Specification có những yêu cầu quan trọng về owner, permission và vòng đời session; **không tự đặt thành `/tmp` hoặc `/run/user/<UID>` theo suy đoán** để làm chương trình “hết lỗi”.

Chuyển UID không tự khởi tạo desktop login session, DBus user bus hoặc SSH agent của user đích. Hãy xác định có cần những dịch vụ phiên đó không và dùng session manager/launcher phù hợp.

## 16. `TZ`, locale, umask và các thiết lập khác cũng có thể thay đổi

Ngoài `HOME` và `PATH`, chuyển user có thể làm khác:

- `LANG`, `LC_ALL`, `LC_TIME` và các locale settings.
- `TZ` và cách runtime chọn múi giờ khi không có `TZ`.
- `umask` của process (không phải environment variable).
- Resource limits, capabilities, session IDs và security context.
- Thông tin certificate store, config location và proxy variables.

Một service account không nhận mọi customization của phiên cá nhân là **điều bình thường**, không mặc định một lỗi.

**Ví dụ:** hai process có cùng EUID nhưng khác `umask` sẽ tạo file mới với mode mặc định khác nhau; hai process có cùng `PATH` nhưng khác `HOME` sẽ tìm config khác nhau. Phải đo **trạng thái thực tế của process cần debug**.

## 17. Environment có thể là ranh giới bảo mật

Khi một launcher thực thi lệnh với quyền khác, việc giữ lại tùy tiện environment của caller có thể nguy hiểm:

- `PATH` có thể trỏ tới executable bị thay thế (command hijacking).
- `HOME` hoặc biến config của ứng dụng có thể trỏ tới script/plugin do caller kiểm soát.
- `PYTHONPATH`, `RUBYLIB`, `NODE_OPTIONS` và các runtime options có thể thay code/dependency loading.
- `LD_PRELOAD`, `LD_LIBRARY_PATH` và biến loader tương tự có ảnh hưởng tới cơ chế nạp thư viện trong một số trường hợp.
- `SSH_AUTH_SOCK`, proxy settings hoặc cloud credentials có thể ủy quyền ngoài ý định.

**Không có nghĩa mọi biến ấy luôn được chấp nhận.** Dynamic loader, `sudo` và các cơ chế secure-execution có thể bỏ qua hoặc lọc một số biến. Điều quan trọng là **chính sách lọc có tồn tại vì lý do bảo mật**; không tìm cách vượt qua nó chỉ để “mang nguyên terminal của tôi sang tài khoản khác”.

Nguyên tắc: môi trường đặc quyền nên **tối thiểu, rõ nguồn, rõ quyền và có thể kiểm chứng**.

## 18. `sudo -u USER command`: chạy một lệnh theo danh tính đích

Trên hệ có `sudo` và policy cấp phép, cú pháp thường là:

```bash
# Cấu trúc chỉ để tham khảo; KHÔNG chạy nếu chưa được ủy quyền:
# sudo -u target_user id
# sudo -u target_user /usr/bin/id -u
```

`-u` chọn user để command chạy (nếu `sudoers` cho phép). Một lệnh `sudo -u target_user command` **không tương đương** người đó đã đăng nhập bằng một terminal hoàn chỉnh.

Những yếu tố cần kiểm tra riêng:

1. Target EUID, primary group và supplementary groups.
2. Environment được `sudo` giữ, xóa hoặc sửa.
3. Current working directory có được giữ hay thay không.
4. Executable được tìm bằng `PATH` nào.
5. Shell có tham gia parsing không và có startup files nào được nạp.

Không đưa password vào command line hoặc script để gọi `sudo`. Nếu lệnh yêu cầu xác thực, xử lý qua cơ chế authentication được tổ chức cho phép.

## 19. `sudo -i`: mô phỏng môi trường login của user đích

`sudo -i` (*login*) được dùng để chạy shell hoặc command theo môi trường mô phỏng **initial login** của target user theo `sudoers`/OS.

```bash
# Chỉ minh họa, không mở shell đặc quyền trong bài lab:
# sudo -i
# sudo -iu target_user
# sudo -iu target_user id
```

Thường có những thay đổi như:

- `HOME` và working directory hướng tới home của target user.
- `USER`, `LOGNAME`, `SHELL` và `PATH` theo chính sách login/sudo.
- Nhiều environment variables của caller bị loại bỏ.
- Login-shell startup files có thể được đọc.

**“Login-like” không có nghĩa “bản sao hoàn chỉnh của desktop/SSH session”.** Một số session resources, mounts hoặc secrets của target user vẫn không được tự chuẩn bị. Các file startup còn có thể tùy shell và profile.

## 20. `sudo -s`: shell với privileges khác, không mặc định là login

`sudo -s` (*shell*) yêu cầu chạy một shell theo quyền của user đích theo cấu hình. Shell được chọn có thể dựa trên `SHELL`, passwd database hoặc policy triển khai.

```bash
# Cấu trúc minh họa:
# sudo -s
# sudo -u target_user -s
```

So với `sudo -i`, `sudo -s` **không mặc nhiên mô phỏng toàn bộ login environment**. Current working directory và environment có thể được giữ một phần hoặc bị policy thay đổi; shell startup tương ứng cũng tùy cách shell thực sự được gọi.

Đây là lý do lời khuyên “nếu `sudo -u` lỗi thì thêm `-s`” **không phải giải pháp chung**. Mở shell có quyền cao còn tạo nhiều cơ hội chạy lệnh ngoài phạm vi cần thiết, trái nguyên tắc least privilege.

## 21. `sudo -H`, `sudo -E`: hai mục đích rất khác

Một số tùy chọn thường gây nhầm lẫn:

| Tùy chọn | Ý định chính | Giới hạn |
|---|---|---|
| `-u USER` | Chọn user chạy command | Không tạo full login session |
| `-i` | Mô phỏng login environment của target | Có thể khởi chạy shell/profile |
| `-s` | Chạy một shell dưới privileges đích | Không tự giống `-i` |
| `-H` | Yêu cầu `HOME` đặt theo home của target user | Có thể tùy policy; không thiết lập mọi biến khác |
| `-E` | Yêu cầu giữ environment của caller | **Có thể bị từ chối** hoặc giới hạn bởi policy; tăng rủi ro |
| `--` | Đánh dấu kết thúc options của chính command launcher khi phù hợp | Không miễn trừ quy tắc parsing của executable đích |

`sudo -E` không nên được dùng theo phản xạ để “cho command chạy được”. Chính những biến cấu hình của caller có thể khiến chương trình đặc quyền nạp code không tin cậy hoặc làm lộ credential.

Nếu chỉ cần một biến dữ liệu không nhạy cảm, hãy dùng **cơ chế truyền biến được policy cho phép** hoặc config dành riêng cho service; không tự bật giữ toàn bộ environment.

## 22. `sudoers` có thể reset hoặc thay `PATH`

Các cài đặt `sudoers` và policy plugin có thể kiểm soát:

- `env_reset`: môi trường được xây lại theo quy tắc an toàn.
- `env_keep` và `env_check`: danh sách/quy tắc biến có thể được giữ.
- `secure_path`: PATH thay thế khi chạy command theo chính sách.
- `setenv` và các quy tắc liên quan tới việc thay environment.
- User/host/runas/command policy và yêu cầu xác thực.

Vì vậy một lệnh có thể hoạt động với `sudo -u user` trong máy A nhưng khác ở máy B, ngay cả khi hai tài khoản cùng tên.

**Không chỉnh `/etc/sudoers` hoặc chạy `visudo` trong bài lab**. Cấu hình sudoers là thay đổi đặc quyền có hậu quả lớn; được quản lý qua chính sách tổ chức. Nếu cần kiểm tra quyền được cấp, `sudo -l` là công cụ có thể được dùng **sau khi được phép và hiểu nó có thể yêu cầu xác thực**.

## 23. `su USER`: chuyển tài khoản với environment không nhất thiết sạch

`su` thường thay user cho một shell hoặc command. Trên các hệ có util-linux và PAM, hành vi với environment phụ thuộc tùy chọn, module PAM và cấu hình distro.

```bash
# Ví dụ cú pháp, KHÔNG chạy nếu không có quyền/tài khoản đích:
# su target_user
# su target_user -c 'id -un'
```

Một lời gọi `su target_user` **không có dấu `-` login** thường có thể giữ current directory và một phần environment của caller, nhưng có các biến được đặt lại và chính sách bổ sung.

Đừng khẳng định `su` “giữ nguyên toàn bộ environment”, vì `HOME`, `SHELL`, `USER`/`LOGNAME` và các biến khác có thể được xử lý riêng; PAM có thể thêm/ghi đè biến.

## 24. `su - USER` hoặc `su --login USER`: login-shell semantics

Trong nhiều triển khai util-linux:

```bash
# Chỉ để đối chiếu cú pháp:
# su - target_user
# su --login target_user
# su -l target_user -c 'id'
```

Dấu `-` chỉ login mode, thường dẫn tới:

1. Dọn nhiều biến môi trường cũ (giữ một số ngoại lệ theo implementation).
2. Khởi tạo `HOME`, `SHELL`, `USER`, `LOGNAME` và `PATH` phù hợp.
3. Chuyển về home của target user.
4. Khởi động shell dưới dạng login shell để áp dụng startup rules.

**Không dùng `su -` như cách tăng quyền tự động trong script:** hành vi xác thực/session và profile phụ thuộc host; job không tương tác cần launcher và policy rõ.

## 25. `su` và `sudo` khác về mô hình xác thực/ủy quyền

Thông thường:

- `su` hướng tới chuyển sang account khác bằng cơ chế authentication phù hợp, thường có thể yêu cầu **password account đích** nếu caller chưa có quyền.
- `sudo` cho phép một identity thực hiện command dưới identity khác **theo chính sách sudoers/plugin**, thường xác thực caller khi policy yêu cầu.
- Cả hai có thể thay đổi groups, environment và session; chi tiết không đồng nhất giữa OS.

Việc tổ chức cấm `su` nhưng cấp `sudo -u service_user /path/tool` không phải chuyện bất thường: **ủy quyền hẹp theo command** có thể an toàn hơn cho phép mở shell tùy ý.

Không lưu password của account đích trong source, environment hay command-line arguments để ép automation chạy.

## 26. `runuser`: lựa chọn chuyên biệt trên một số Linux

Trên Linux có util-linux, `runuser` thường được dùng cho bối cảnh được phép chạy command dưới user khác, đặc biệt khi caller đã có quyền thích hợp, với semantics và PAM config riêng.

```bash
# Tham khảo cú pháp util-linux; không dùng ở bài lab:
# runuser -u target_user -- /usr/bin/id
# runuser -l target_user -c 'id'
```

Không nhầm `runuser` là một API portable có sẵn trên macOS/BSD hoặc mọi container. Những tùy chọn như `-u` và `-l` có các ràng buộc riêng; **không kết hợp chúng theo suy đoán**.

Chọn `runuser`, `sudo`, `su` hay service manager theo **mô hình cấp phép thực tế**. Không dùng công cụ nào để vượt qua chính sách ủy quyền của tổ chức.

## 27. PAM và session modules có thể chỉnh environment sau chuyển user

Trên các hệ Linux dùng PAM, phiên thông qua `su`/`sudo`/`login`/`sshd` có thể chạy các PAM modules tương ứng, ảnh hưởng authentication, account policy, session và environment.

Ví dụ:

- Cấu hình PAM có thể đặt thêm biến environment.
- Session setup có thể áp giới hạn tài nguyên.
- Một session manager có thể tạo directory runtime và user bus.
- Cấu hình theo service name của PAM có thể khiến `su` và `sudo` khác nhau.

**Không suy từ `sudo -i` rằng nó tạo chính xác mọi thành phần PAM của một SSH login**, hay ngược lại.

Khi environment bất thường, cần biết **launcher nào và PAM service nào** đang liên quan. Chỉ đọc đúng logs/config trong phạm vi được phép; không tự sửa PAM modules trên máy hoạt động.

## 28. `env -i`: môi trường trống không phải danh tính khác

Lệnh `env -i` trên nhiều Unix có thể thực thi child process với environment rất hạn chế hoặc trống. Nó hữu ích để chứng minh **environment khác identity**:

```bash
# Một child environment tối giản; không đổi UID:
env -i PATH=/usr/bin:/bin /usr/bin/id -u

# Chạy shell con với biến cụ thể, không sửa parent:
env -i HOME=/tmp PATH=/usr/bin:/bin /bin/sh -c '
  printf "HOME=<%s>\n" "${HOME-}"
  id -u
'
```

Những ví dụ trên **không yêu cầu sudo**. `/usr/bin/id` và `/bin/sh` là đường dẫn thường gặp trên Linux, nhưng không portable tới mọi hệ (hãy kiểm tra trước khi chạy).

`env -i` có thể làm lệnh thiếu locale, config, `PATH` hoặc certificate/proxy cần thiết; đừng áp dụng nó cho ứng dụng production mà không xác định đầy đủ required environment.

## 29. Shell startup files có thể khác ngay cả khi cùng một UID

Bash phân biệt **login shell** và **interactive shell**:

| Bash invocation thông thường | File user startup được xét theo quy tắc Bash |
|---|---|
| Interactive login | `~/.bash_profile`, `~/.bash_login` hoặc `~/.profile` theo thứ tự tìm file đầu tiên; các file tương ứng |
| Interactive non-login | `~/.bashrc` |
| Noninteractive Bash | Không tự nạp `~/.bashrc` theo đường thông thường; `BASH_ENV` có vai trò trong trường hợp phù hợp |
| `bash --noprofile --norc ...` | Bỏ những startup paths tương ứng; vẫn cần xem environment đầu vào |
| Shell khác Bash | Theo quy tắc riêng của Zsh, POSIX `sh`, Fish hoặc PowerShell |

Có các **ngoại lệ/chi tiết đặc thù**, như một số cách khởi chạy Bash noninteractive qua remote shell daemon có thể khiến `~/.bashrc` được đọc. Vì vậy không thiết kế profile có side effect nguy hiểm chỉ dựa vào ý nghĩ “CI chắc chắn không bao giờ đọc bashrc”.

`sudo -i`/`su -` có thể gọi login shell, còn `sudo -u user program` có thể **không gọi shell nào**. Thực thi binary trực tiếp không cần alias hay `~/.bashrc`.

## 30. Alias và shell function không phải environment variables

Giả sử terminal có:

```bash
alias ll='ls -l'
mytool() { printf 'local shell function\n'; }
```

Alias và function là state của shell; chúng **không giống `PATH`, `HOME` hay environment variables bình thường**. Khi chuyển user rồi exec chương trình, đừng giả định những alias/function của caller tồn tại.

Trong Bash có cơ chế export function đặc thù, nhưng đây **không phải hợp đồng portable hoặc an toàn để chuyển code qua security boundary**. Chính sách `sudo`/shell có thể loại bỏ function-like environment entries.

Nếu script cần một tool hoặc routine, hãy gọi executable bằng đường dẫn tin cậy hoặc **source/import thư viện đã triển khai và review có chủ đích**, không phụ thuộc alias trong personal profile.

## 31. Quyền file dựa trên credentials và ACL, không dựa vào `HOME`

Unix permission bits minh họa:

```text
-rw-r-----  owner: service_user  group: report_team  report.csv
drwxr-x---  owner: service_user  group: report_team  reports/
```

Quyền được quyết định bởi owner UID, group IDs, file mode và ACL/cơ chế security khác. Một tiến trình chạy với UID đích nhưng chưa có group cần thiết có thể không đọc được file; quá trình traverse directory cũng cần quyền **search/execute** trên mỗi thành phần đường dẫn.

Lệnh kiểm tra chỉ đọc:

```bash
id
ls -ld .
ls -l .
```

Đừng sửa mọi thứ bằng `chmod -R 777` hoặc `chown -R` trong thư mục production: những thay đổi ấy có thể làm lộ dữ liệu, thay ownership ngoài phạm vi và phá dịch vụ khác.

Cần xác định đúng **process identity + path permissions + ACL + filesystem/mount/security policy** trước khi thay đổi.

## 32. `umask` và file mới tạo: đổi user không nhất thiết đổi mode mặc định

`umask` là **process file-creation mask**, không phải một biến environment. Nó ảnh hưởng mode đề xuất khi chương trình tạo file mới, cùng với default ACL/FS permissions của môi trường.

```bash
# Chỉ đọc umask trong shell hiện tại:
umask
umask -S
```

Nếu job tạo file với mode khác dự kiến, không đủ để chỉ so `USER` và `HOME`; cần biết umask của process, nhóm và directory defaults.

**Không dùng `umask 000` để “giải quyết” một lỗi permission** mà không có phân tích, vì có thể cấp quyền đọc/ghi cho tài khoản ngoài ý muốn.

Khi service cần mode cụ thể, cấu hình umask ở launcher/service hoặc khâu tạo file phù hợp, bảo đảm quyền tối thiểu.

## 33. Bẫy redirection: `sudo command > file` không tăng quyền cho `>`

Shell của caller thường xử lý redirection **trước khi** exec command được thay danh tính:

```bash
# Đừng chạy mẫu sau; đây là trường hợp thường bị hiểu sai:
# sudo echo 'content' > /protected/path/file
```

Phần `> /protected/path/file` thường được **shell hiện tại** mở file theo credentials của caller, không phải theo target user của `sudo echo`. Vì vậy câu lệnh có thể báo permission denied ngay cả khi `echo` được phép chạy dưới user khác.

Nếu có nhu cầu ghi file thuộc hệ thống, phải có **công cụ và quy trình được ủy quyền** thực hiện chính thao tác mở/ghi trong đúng security context. Không dùng `sudo sh -c '...'` với path/content đến từ input chưa tin cậy: nó đưa thêm một vòng parser vào đường dữ liệu.

**Nguyên tắc:** phân biệt quyền của **shell đang xử lý redirection** với quyền của **executable được chạy sau đó**.

## 34. Pipeline: không có chuyện quyền tự lan sang mọi stage

Một pipeline có nhiều process:

```bash
# Mẫu chỉ để hiểu cấu trúc, KHÔNG đọc file nhạy cảm:
# sudo -u target_user cat /allowed/file | grep pattern
```

Trong ví dụ dạng này:

- `cat` có thể chạy dưới user đích nếu được policy cho phép.
- `grep` được shell gọi trong pipeline **không mặc nhiên có cùng quyền**.
- Dữ liệu in ra stdout của stage đầu có thể chảy sang stage sau dù stage sau có UID khác.
- Mã thoát pipeline phụ thuộc quy tắc shell, `pipefail` và các stage, không đồng nghĩa mỗi stage chạy dưới một user.

Điều này có ý nghĩa bảo mật: quyền được dùng để đọc dữ liệu ở stage đầu có thể **truyền dữ liệu nhạy cảm** sang một process ít đặc quyền hơn theo pipeline. Cần kiểm soát luồng dữ liệu và logging chứ không chỉ nói “stage sau không có quyền nên an toàn”.

## 35. Không tùy tiện mang credentials từ caller sang target user

Một số biến/đường dẫn có thể chứa hoặc tham chiếu credential:

- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, cloud tokens.
- `GITHUB_TOKEN`, CI secret variables.
- `SSH_AUTH_SOCK` và agent forwarding socket.
- Proxy credentials hoặc `HTTPS_PROXY` chứa secret.
- `KRB5CCNAME` hoặc ticket cache location trong môi trường Kerberos.
- Credential/config files được tìm từ `HOME` hoặc `XDG_CONFIG_HOME`.

Nếu chạy một chương trình theo UID khác nhưng giữ môi trường này, chương trình có thể vô tình truy cập credential **không dành cho nó**. Ngược lại, nếu policy lọc chúng, tool có thể thất bại vì không tìm thấy token.

**Không trả lời bằng “sudo -E cho tất cả biến” hoặc copy secret vào home của user khác**. Cấp riêng **identity và secret scope** mà service thực sự cần, qua cơ chế quản lý credential được chấp thuận.

## 36. SSH: account ở remote host và environment ở remote session

`ssh user@host command` thường yêu cầu remote server xác thực một identity và chạy command theo remote account tương ứng. Đây là **một tiến trình và không gian environment ở máy khác**, không phải lệnh nội bộ vẫn dùng nguyên UID/FS của laptop.

```bash
# Chỉ là cấu trúc, KHÔNG tạo kết nối nếu chưa được cho phép:
# ssh target_user@example-host 'id -un; printf "HOME=%s\n" "$HOME"'
```

Biến nào được forward từ client chịu quy tắc `SendEnv`/`AcceptEnv`, server configuration và shell startup behavior. Không cho rằng `PATH`, `TZ`, `HOME` hay alias ở local được mang sang remote.

**SSH agent forwarding** cũng là một capability mạnh: không bật vô điều kiện chỉ vì command remote cần Git. Khi debug permission, hãy đo **remote process** chứ không lấy `whoami` ở local làm bằng chứng.

## 37. Cron: job của user không giống terminal tương tác

Cron jobs thường chạy theo danh tính gắn với crontab/job, nhưng:

- Có thể dùng environment nhỏ hoặc được cấu hình riêng.
- Có thể dùng shell mặc định khác interactive Bash.
- Không tự đọc toàn bộ personal profile.
- Working directory và `PATH` có thể khác terminal.
- Scheduler time zone và time zone của process job là **hai lớp riêng**.

```text
# Ví dụ khái niệm cron, KHÔNG tự thêm vào crontab:
# SHELL=/bin/sh
# PATH=/usr/bin:/bin
# * * * * * /absolute/trusted/path/to/job.sh
```

Một job chạy từ crontab của user B không bảo đảm `HOME` hoặc shell startup giống lúc B mở desktop terminal. Hãy đưa dependency vào config/job script và dùng absolute path khi phù hợp; không tự thêm `sudo`/`su` vào cron để khắc phục mọi lỗi.

## 38. Systemd service: `User=` không tự tạo login shell

Một unit trên hệ có systemd có thể xác định credentials cho service:

```ini
# Ví dụ cấu trúc, KHÔNG deploy:
[Service]
User=example_service
Group=example_group
WorkingDirectory=/srv/example
ExecStart=/usr/local/bin/example-worker
```

Phần này thể hiện những **cấu hình độc lập**:

- `User=`/`Group=`: identity chính cho process.
- `WorkingDirectory=`: directory làm việc khi khởi động.
- `ExecStart=`: executable được gọi.
- Environment: được xác định qua service manager, unit và policy tương ứng; **không tự suy từ personal `.bashrc`**.

Nếu service sử dụng `Environment=` hoặc `EnvironmentFile=`, phải hiểu file format và quy tắc parse của systemd: chúng **không phải Bash scripts được source** một cách mặc định.

## 39. `DynamicUser=` và system accounts không nhất thiết có home truyền thống

Một số service managers, đặc biệt systemd, có cơ chế `DynamicUser=` để sử dụng user IDs phục vụ service trong phạm vi vòng đời và isolation. Một process cũng có thể chạy với UID số **không có entry passwd** trong container hoặc môi trường tối giản.

Hệ quả:

- `id -u` vẫn có thể cho UID.
- `id -un`/`whoami` có thể không resolve được tên.
- `HOME` có thể không tồn tại, không writable hoặc không liên quan identity.
- Cache/config nên được thiết kế theo directory mà launcher cấp, không theo `~/.config` tùy ý.

Với systemd, các directive như `StateDirectory=`, `CacheDirectory=` hoặc `RuntimeDirectory=` có thể được dùng theo phạm vi và phiên bản hỗ trợ. **Không tự cấp quyền toàn bộ `/home` để service chạy được**.

## 40. Container: `USER` instruction và UID số không tương đương một phiên login

Container images/runtime có thể chọn UID/GID cho process mà **không thực hiện login**, không tạo home và không chạy shell startup.

```dockerfile
# Ví dụ Dockerfile minh họa, KHÔNG build:
FROM example-image
USER 10001:10001
WORKDIR /app
CMD ["/app/worker"]
```

Chỉ dẫn `USER 10001:10001` tác động tới credentials mà container runtime dùng trong phạm vi image theo cơ chế của nó. Nó **không bảo đảm**:

- Có account name/entry passwd cho UID 10001.
- `HOME` được tự đổi sang một home writable.
- `PATH` chứa executable ứng dụng.
- Volume mount cho UID đó có permission đúng.
- Process không còn bất kỳ Linux capabilities hay security context đặc biệt nào (tùy runtime).

Phải kiểm tra user ID, group IDs, env và volume permissions của container **thật**, không chỉ đọc một dòng Dockerfile.

## 41. Kubernetes: `runAsUser`, `runAsGroup` và `fsGroup` khác nhau

Trong những Kubernetes environments hỗ trợ, pod/container security context có các trường:

| Trường | Ý nghĩa khái quát | Không nên suy ra |
|---|---|---|
| `runAsUser` | UID dùng khi chạy process | Có tên user/home phù hợp |
| `runAsGroup` | Primary GID | Đã có mọi supplementary groups cần thiết |
| `fsGroup` | Group liên quan cách access một số volumes theo policy/driver | Mọi volume đều được sửa permissions đúng |
| `runAsNonRoot` | Yêu cầu/kiểm tra không chạy root theo semantics runtime | Mọi capability/rủi ro đặc quyền đều biến mất |
| `allowPrivilegeEscalation` | Liên quan khả năng tăng đặc quyền theo security context | Toàn bộ quyền filesystem đã đúng |

Ngay cả khi pod security context đã chọn non-root UID, image có thể vẫn mang `HOME=/root` hoặc một path không writable. **Không sửa bằng cách mount secret vào home của root rồi mở rộng quyền tùy tiện.**

Khi container fail với “permission denied”, phải phân biệt image filesystem, mounted volumes, UID/GID và chính sách filesystem/security.

## 42. CI runners: account, workspace và secrets không phải terminal của developer

CI job có thể chạy theo tài khoản dịch vụ/runner khác hẳn user đăng nhập trên laptop:

- Home và cache directories được runner thiết lập.
- `PATH` chứa tools cài sẵn của runner, khác local.
- `USER` có thể không đáng tin hoặc không được đặt.
- Workspace checkout có owner/mode khác, đôi khi mount read-only.
- Environment chứa secrets của CI có **phạm vi chỉ dành cho job**.
- Shell mặc định có thể là Bash, `sh`, PowerShell hoặc `cmd.exe` theo runner.

Không dùng `sudo -E` trong CI để “sửa” lỗi truy cập toàn cục. Tốt hơn là chọn **job identity/permission rõ**, config dependency tường minh, và cấp đúng file ownership thông qua image/build/deployment process được phép.

Khi cần diagnostic, in UID/GID, working directory và **tên biến** cần thiết, không dump toàn bộ `env` ra build logs.

## 43. Windows: access token là căn cứ bảo mật, không phải `%USERNAME%`

Windows dùng **security access token** của process/thread để mô tả identity và authorization context: user SID, group SIDs, privileges, integrity level và các thuộc tính token khác.

Trong CMD trên Windows, các lệnh quan sát thông thường:

```cmd
whoami
whoami /user
whoami /groups
whoami /priv
```

Những lệnh này giúp kiểm tra identity/nhóm/privileges của **process hiện tại**. Việc có tên account hoặc một privilege hiển thị trong token **không tự chứng minh privilege đó được bật hoặc cho phép mọi thao tác**; ACL, integrity level và policy vẫn có hiệu lực.

Đổi `USERNAME` trong environment không chỉnh access token. Tương tự, một process chạy elevated có thể vẫn mang tên user giống process non-elevated.

## 44. `USERNAME`, `USERPROFILE`, `HOMEDRIVE` và `APPDATA` ở Windows

Các biến phổ biến:

```cmd
echo USERNAME=%USERNAME%
echo USERPROFILE=%USERPROFILE%
echo HOMEDRIVE=%HOMEDRIVE%
echo HOMEPATH=%HOMEPATH%
echo APPDATA=%APPDATA%
echo TEMP=%TEMP%
```

Đây là **đường dẫn và metadata được launcher/environment cung cấp**, không phải API chứng minh token. Nếu session dùng account/service khác, những biến có thể:

- Chỉ tới profile directory khác.
- Không được khởi tạo đầy đủ như một desktop login.
- Có giá trị kế thừa hoặc do application đặt riêng.
- Trỏ tới directory không writable hoặc không tồn tại.

Không cố sửa lỗi bằng cách đặt `USERPROFILE=C:\Users\Administrator`. Việc ấy **không cấp quyền Administrator** và có thể làm ứng dụng đọc/ghi nhầm cấu hình.

## 45. `runas.exe`: chạy process bằng account khác trên Windows

`runas` có thể yêu cầu Windows tạo process dùng credentials của account khác, theo quyền và chính sách hệ thống.

```cmd
REM Chi minh hoa, co the yeu cau password va mo cua so moi:
REM runas /user:DOMAIN\other_user "cmd.exe /c whoami"
```

Đây **không phải** cú pháp đổi user của Linux `su`; cơ chế token, profile, Windows logon session và policy khác nhau. Program mới có thể nhận environment/profile của account đích, nhưng không tự mặc định tất cả resources của interactive desktop session đã sẵn sàng.

Không đặt password trong argument, script hoặc log. Tránh `/savecred` khi chưa có phân tích an toàn và chính sách cho phép, vì nó có thể làm credentials được tái sử dụng không đúng kỳ vọng người vận hành.

## 46. `runas /netonly` không tương đương thay local identity

Windows `runas /netonly` có trường hợp đặc biệt: credentials được dùng cho **truy cập tài nguyên mạng**, trong khi **local security context** có thể vẫn là user gọi lệnh.

```cmd
REM Cau truc minh hoa, KHONG chay trong lab:
REM runas /netonly /user:DOMAIN\account "cmd.exe /c whoami"
```

Vì vậy một chương trình chạy với `/netonly` có thể:

- Hiển thị local `whoami` vẫn là caller.
- Truy cập network resource theo credentials được chỉ định khi được chấp nhận.
- Không có quyền local filesystem tương ứng với account mạng.

**Không dùng `/netonly` để yêu cầu file ACL local hoặc service local cấp quyền như target user.** Đó là mô hình logon chuyên biệt; phải kiểm tra đúng loại tài nguyên.

## 47. UAC elevation khác chuyển sang user khác

Windows User Account Control (UAC) có thể cho phép process chạy với **elevated token** theo policy. Có ít nhất hai tình huống cần phân biệt:

1. User thuộc nhóm administrators có token non-elevated và yêu cầu elevated token.
2. User thông thường nhập credentials của một account admin khác qua UAC, khi đó identity của process mới có thể khác.

```powershell
# Chỉ minh họa cú pháp Windows, KHÔNG mở prompt UAC trong lab:
# Start-Process -FilePath 'powershell.exe' -Verb RunAs
```

`-Verb RunAs` yêu cầu cơ chế elevation/shell association trên Windows, **không đồng nghĩa** `sudo -u user` của Unix. Elevated status cần kiểm tra token/integrity/privileges thực tế, không chỉ nhìn một biến môi trường.

Đừng tự đặt “Run as administrator” cho mọi script chỉ để vượt permission denied; nguyên nhân có thể là working directory, `PATH` hoặc profile.

## 48. PowerShell `Start-Process -Credential`: identity và environment phải kiểm tra riêng

Trên Windows, `Start-Process` có thể hỗ trợ parameter `-Credential` để khởi chạy process với credentials được cung cấp, tuỳ PowerShell version/OS/host và quyền.

```powershell
# Khái niệm; có thể mở hộp thoại nhập credentials, KHÔNG chạy tự động:
# $credential = Get-Credential
# Start-Process -FilePath 'powershell.exe' -Credential $credential
```

**Không lưu `PSCredential` dưới dạng plaintext password trong source.** `-Credential` không có nghĩa caller đã cấp tùy ý mọi quyền cho account đích: Windows policy, user logon rights và application permissions vẫn áp dụng.

`Start-Process -Verb RunAs` và `-Credential` phục vụ những cơ chế khác nhau và không được coi là hai switch thay thế qua lại tùy ý; chúng còn có các **parameter-set/host constraints**.

Với script chạy theo identity khác, kiểm tra process thực tế bằng `whoami`/WindowsIdentity và các đường dẫn user-specific bên trong process.

## 49. PowerShell đọc identity Windows và environment là hai thao tác khác nhau

Trên Windows, API .NET có thể đọc WindowsIdentity:

```powershell
# Chỉ chạy trên Windows có System.Security.Principal.WindowsIdentity:
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
Write-Output "Windows token identity: $($identity.Name)"

Write-Output "USERNAME environment: $env:USERNAME"
Write-Output "USERPROFILE environment: $env:USERPROFILE"
```

Nếu một process không chạy với account mà người vận hành tưởng, dòng đầu là **bằng chứng identity** đáng xem hơn string `$env:USERNAME`. Tuy vậy, để xác định **quyền cho một thao tác cụ thể** còn phải xét token groups, privileges, ACL, integrity level và resource security.

Trên Linux/macOS PowerShell, không giả định WindowsIdentity API hành xử như Windows; dùng công cụ identity của OS (ví dụ `id`) khi phù hợp.

## 50. Windows profile/hive và environment user không phải được load trong mọi process

Tài khoản Windows có thể có:

- User profile directory, ứng dụng config và cache.
- HKCU registry hive/cài đặt thuộc user context.
- Environment variables theo User/Machine/process scope.
- Credential Manager hoặc authentication state theo phiên/logon.
- Network drives mapped của một session.

Một process dùng credentials của account khác **không có cam kết** tự nhận tất cả những tài nguyên đã xuất hiện trong phiên desktop của account đó. Việc load profile/hive tùy logon mechanism và launcher; một service có thể dùng environment rất khác ứng dụng desktop.

Không sửa registry `HKCU` hay map drive chỉ để làm một lệnh thử chạy được nếu chưa biết process đang dùng token/profile nào. Trong automation, ưu tiên paths/config rõ, secrets manager và service account được cấp quyền hợp lệ.

## 51. Windows service và Task Scheduler: identity không kéo theo shell profile

Một Windows Service có thể chạy với tài khoản chuyên dụng hoặc built-in service identity như `LocalSystem`, `LocalService`, `NetworkService`, với quyền và network identity khác nhau.

Task Scheduler có thể chạy job dưới account cấu hình, và một số trigger/option như **“Run whether user is logged on or not”** tạo bối cảnh khác desktop session của user.

Hệ quả thường gặp:

- Không có interactive console hoặc mapped drive như trong Explorer.
- Working directory có thể là directory mặc định khác project.
- `PATH` và environment được lấy từ launcher/service context.
- PowerShell profile có thể không được load, đặc biệt với `-NoProfile`.
- Cấu hình credential và quyền đọc file phải đặt cho **service/task identity thực tế**.

Không sửa bằng cách chạy toàn bộ scheduler/service dưới LocalSystem khi chỉ thiếu quyền vào một directory. Hãy cấp đúng quyền tối thiểu hoặc chọn account/working directory phù hợp.

## 52. User profile, PATH, registry và environment update không tự lan sang process cũ

Trên Windows, một process có environment block tại lúc được tạo. Thay User PATH hoặc Machine PATH trong Settings/registry không bảo đảm **mọi process đang chạy** lập tức nhận giá trị mới.

Tương tự, trên Unix, sửa `/etc/profile` hoặc `~/.bashrc` không tự cập nhật process đã chạy từ trước.

Một tiến trình được chạy theo user khác có thể lấy environment từ launcher **trước khi** thay đổi, hoặc được xây lại theo chính sách. Nếu sau đó bạn mở terminal mới và thấy PATH đúng, không có nghĩa Windows service/PID cũ cũng đã thay.

**Xác minh trong process đích hoặc chạy lại theo quy trình được phép** sau khi cấu hình được cập nhật. Không chẩn đoán chỉ từ terminal của người quản trị.

## 53. `SUDO_USER`, `SUDO_UID` và dấu vết caller

Khi một lệnh được chạy bởi `sudo` trên hệ hỗ trợ, các biến như `SUDO_USER`, `SUDO_UID`, `SUDO_GID` và `SUDO_COMMAND` có thể ghi lại thông tin caller/command theo cơ chế sudo.

```bash
# Trong shell thường, chỉ quan sát có đặt hay không:
printf 'SUDO_USER=<%s>\n' "${SUDO_USER-}"
printf 'SUDO_UID=<%s>\n' "${SUDO_UID-}"
```

**Không dùng những biến ấy thay kernel identity để cấp quyền.** Một program được gọi không qua sudo có thể nhận những chuỗi cùng tên từ environment bình thường; policy còn có thể khác giữa các máy.

`SUDO_COMMAND` và các log command-line có thể chứa tham số/đường dẫn nhạy cảm, nên tránh in cả environment khi debug. Nếu cần audit trail, sử dụng logging của launcher và chính sách tổ chức, không tự biến một environment variable thành chứng nhận bảo mật.

## 54. Quyền “root” còn phụ thuộc container, namespace và policy

Trên Linux, UID 0 thường có khả năng đặc quyền rộng, nhưng trong môi trường container/user namespace, security modules hoặc capabilities bị giới hạn, **UID 0 của một process không mặc nhiên có toàn quyền trên host**.

Một process non-root cũng có thể được cấp capabilities đặc thù theo policy. Vì vậy:

- `id -u` trả 0 chưa đủ kết luận container có thể sửa file host.
- `id -u` khác 0 chưa đủ để mô tả toàn bộ capabilities.
- Mount namespace, ACL, SELinux/AppArmor và security profiles có thể ngăn truy cập dù Unix mode bits có vẻ cho phép.
- Filesystem có thể read-only, NFS squash hoặc id mapping khiến ownership phức tạp hơn.

Đừng đề xuất chạy container `--privileged` để chữa lỗi “permission denied” chung. Hãy xác định **resource thực, access cần thiết và security boundary đang chặn**, rồi áp dụng quyền tối thiểu.

## 55. Trước khi đổi user: lập bảng đầu vào của process đích

Một thủ tục chẩn đoán có thể viết dưới dạng bảng:

| Cần xác định | Câu hỏi kiểm chứng | Nguồn đo phù hợp |
|---|---|---|
| Caller và target user | Ai yêu cầu? Process thực chạy với ai? | OS identity/token, `id`/`whoami` |
| Group memberships | Có đúng group/ACL không? | `id -G`, token groups, ACL |
| Launcher | Terminal, `sudo`, `su`, service, CI, container, task? | Unit/job/pod/process metadata |
| Login mode | Có khởi tạo login shell không? | Invocation thực, shell profile rules |
| Environment | `HOME`, `PATH`, `SHELL`, `TZ`, locale ra sao? | Trong process đích, chỉ log biến cần thiết |
| Working directory | Relative file path được resolve ở đâu? | `pwd`/`Get-Location`, launcher config |
| Config/plugin path | Chương trình đọc config của user nào? | App config introspection, đường dẫn xác minh |
| Credentials | Token/agent thuộc account/job nào? | Secret manager/authorized context, không log giá trị |
| File permissions | Đúng file/dir/volume có writable không? | Owner/group/mode/ACL/security policy |
| Shell parsing | Redirection/pipeline stage chạy dưới identity nào? | Phân tích command topology |
| Exit behavior | Command bị từ chối ở launcher hay trong app? | Exit code/error record/log đã lọc |

**Đừng thay tất cả `PATH`, `HOME` và quyền file cùng lúc.** Thay từng tầng làm việc kiểm tra nguyên nhân mất khả năng tái lập.

## 56. Bài thực hành A — so sánh UID thực với chuỗi `USER`

Dành cho Bash/Unix có `sh` và `id`, **không cần sudo**:

```bash
printf 'Current process: '
id -un

USER=not_my_real_login LOGNAME=not_my_real_login sh -c '
  printf "Env USER=<%s>\n" "${USER-}"
  printf "Env LOGNAME=<%s>\n" "${LOGNAME-}"
  printf "Effective user by OS: "
  id -un
'
```

**Kỳ vọng:** Hai environment values của child được đặt theo demo; `id -un` của child vẫn là tên của identity thật theo OS. Không có hành động đổi UID, không sửa file hay cấu hình hệ thống.

Câu hỏi: nếu một script dùng `if [ "$USER" = "root" ]` để kiểm tra quyền, điều gì có thể xảy ra? Nó có thể bị đánh lừa bởi text environment, vì vậy cần kiểm tra kernel identity và chính sách ủy quyền của thao tác thực.

## 57. Bài thực hành B — HOME không phải danh tính

```bash
printf 'Parent HOME=<%s>\n' "${HOME-}"

HOME=/nonexistent/lesson-home sh -c '
  printf "Child HOME=<%s>\n" "${HOME-}"
  id -u
'

printf 'Parent HOME after=<%s>\n' "${HOME-}"
```

Lệnh child chỉ in dữ liệu, không cố tạo directory hoặc đọc configuration. Nó cho thấy `HOME` có thể là chuỗi không tồn tại, trong khi UID được OS xác định độc lập.

**Không dùng đường dẫn `/nonexistent/lesson-home` làm cấu hình thực** cho app cần ghi cache/config. Đây chỉ là một phép thử phá vỡ giả định “HOME luôn là thư mục đúng của UID”.

## 58. Bài thực hành C — environment tối giản bằng `env -i`

Trên Linux thông thường có `/usr/bin/env`, `/usr/bin/id` và `/bin/sh`:

```bash
env -i PATH=/usr/bin:/bin HOME=/tmp /bin/sh -c '
  printf "HOME=<%s>\n" "${HOME-}"
  printf "PATH=<%s>\n" "${PATH-}"
  printf "USER=<%s>\n" "${USER-}"
  id -u
'
```

`env -i` làm child nhận **chỉ những biến được liệt kê**, còn OS user ID vẫn như cũ. Trên macOS/BSD/minimal images đường dẫn binary có thể khác; không chạy y nguyên nếu chưa xác minh chúng tồn tại.

**Không dùng `env -i` như cách "ẩn" danh tính hay bí mật khỏi OS**: nó chỉ kiểm soát environment child, không đổi credentials hoặc khả năng kiểm tra process của hệ thống.

## 59. Bài thực hành D — quan sát PATH và command resolution

```bash
printf 'PATH=<%s>\n' "${PATH-}"
command -v sh || :
command -v git || :
command -v python3 || :
```

Mục tiêu là quan sát **những executable nào** shell tìm thấy theo PATH của process hiện tại, không cài thêm phần mềm. Nếu `git` không được tìm thấy trong service/CI nhưng có ở terminal, cần xác định PATH và executable path của **chính service/CI**, không chỉ chạy các lệnh này ở máy developer.

Bài nâng cao: dùng `type -a git` trong Bash để so các command resolutions khi tool có nhiều bản; kết quả phụ thuộc alias/function/executable thực sự có trong shell đang dùng.

## 60. Bài thực hành E — phân biệt working directory với `HOME`

```bash
printf 'PWD from shell: <%s>\n' "${PWD-}"
printf 'Actual working directory: '
pwd -P

printf 'HOME=<%s>\n' "${HOME-}"
```

Ba giá trị có thể khác nhau. Nếu một process được run-as account khác nhưng giữ working directory của caller, nó có thể không đọc được file relative mặc dù có `HOME` hợp lệ.

**Không cần chạy `cd`, `su` hoặc `sudo` trong bài này.** Đây là bài quan sát read-only; nếu muốn kiểm tra đường dẫn của một service, cần diagnostic ở đúng process/service context.

## 61. Bài thực hành F — xem nhóm và `umask` mà không thay quyền

```bash
id
id -G
id -nG
umask
umask -S
ls -ld .
```

**Nhiệm vụ:** phân loại output nào thuộc OS identity (UID/GID/groups), output nào thuộc shell/process creation policy (`umask`), output nào mô tả filesystem metadata của working directory.

Không cần gọi `chmod`, `chown`, `sudo` hay tạo file. Nếu nhóm mong muốn chưa có, đừng tự chạy `usermod -aG`/`newgrp` trên máy dùng chung; cần quy trình quyền của hệ thống.

## 62. Bài thực hành G — Windows: token và environment

Chạy trong CMD trên Windows, không cần Admin:

```cmd
whoami
whoami /user
whoami /groups

echo Environment username: %USERNAME%
echo Environment userprofile: %USERPROFILE%
echo Environment path: %PATH%
```

Các lệnh chỉ đọc, nhưng `PATH` có thể dài và chứa đường dẫn riêng tư. **Không dán toàn bộ output vào log công khai**. Dùng `whoami /user` để hiểu identity/token, so với dữ liệu environment do process nhận.

**Nhiệm vụ:** phân biệt user SID của token với string `%USERNAME%`; vì sao thay `USERNAME` không giúp process có quyền admin?

## 63. Bài thực hành H — PowerShell xem identity Windows

```powershell
# Chỉ chạy trên Windows:
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
Write-Output "Identity: $($identity.Name)"

Write-Output "Environment username: $env:USERNAME"
Write-Output "Environment home: $env:USERPROFILE"
Write-Output "Working directory: $(Get-Location)"
```

Các thông tin được đọc **từ ba nguồn**: Windows token, environment và current directory. Chúng có thể nhất quán trong desktop session thông thường nhưng không nên coi đó là luật.

Không gọi `Start-Process -Verb RunAs` hoặc `Get-Credential` trong bài này; những thao tác đó có thể mở prompt hoặc chạy process khác, không cần thiết để học cách kiểm tra danh tính.

## 64. Tình huống 1 — job chạy dưới account dịch vụ không đọc được file

**Bối cảnh giả định:** một chương trình báo `Permission denied` khi được khởi chạy bằng service account. Người vận hành đã thử đặt `HOME` sang thư mục chứa file nhưng lỗi vẫn xảy ra.

**Giả thuyết đúng cần kiểm tra:**

- EUID/GID/supplementary groups không có quyền trên file hoặc directory cha.
- File có ACL khác Unix mode bits thông thường.
- Mount/read-only policy hoặc SELinux/AppArmor áp giới hạn.
- Relative path được resolve từ working directory khác.
- `HOME` thay đổi khiến app đọc **file khác**, không giải quyết quyền gốc.
- Process cần một service-managed directory thay vì ghi vào home của tài khoản cá nhân.

**Quy trình xác minh:** xác định process ID và identity thực, đúng path mà app mở, metadata/ACL của từng path component, rồi so với quyền cần thiết. Nếu service chạy trong container, kiểm tra thêm mount và UID mapping.

**Không làm:** chạy cả service dưới root, mở `chmod 777`, hoặc copy secrets sang thư mục shared không kiểm soát.

## 65. Tình huống 2 — cùng tên executable nhưng `sudo` tìm bản khác

**Bối cảnh giả định:** trong terminal, lệnh `mytool` resolve từ `~/.local/bin`. Khi chạy qua `sudo -u target_user`, chương trình báo “command not found” hoặc sử dụng một bản có phiên bản khác.

Các nguyên nhân có thể:

- `sudoers secure_path` đặt PATH khác caller.
- Target account không có executable trong home.
- Login shell của target account có profile chỉnh PATH, còn lệnh trực tiếp thì không.
- Alias/function trong terminal cá nhân không tồn tại trong command context.
- Binary cần runtime libraries/config/working directory khác.

**Cách khắc phục theo thiết kế:** chỉ định executable path **được triển khai và xác minh**, hoặc thiết lập PATH tối giản ở đúng launcher theo policy; xác nhận version của process chạy thực. Không dùng `sudo -E` để mang nguyên PATH của caller sang execution context có quyền khác.

## 66. Tình huống 3 — Windows scheduled task không giống nút Run trong PowerShell

**Bối cảnh giả định:** script dùng `$env:USERPROFILE` để đọc config và một ổ đĩa mapped. Chạy từ PowerShell desktop thành công, nhưng Task Scheduler báo file không tồn tại.

Điều cần điều tra:

1. Task dùng account/token nào, có elevated hay không?
2. Tác vụ đang chạy interactive hay noninteractive logon session?
3. `$env:USERPROFILE`, `$env:PATH` và working directory thực tế là gì?
4. User profile/hive có được load theo launcher config không?
5. Mapped drive letter có tồn tại trong logon session của task không?
6. Script có tự phụ thuộc profile PowerShell, alias hoặc module chỉ ở `Documents\PowerShell` của user?
7. Target file có quyền ACL cho task identity không?

**Giải pháp thường bền:** cấu hình working directory, dùng đường dẫn thực (UNC path khi được phép), triển khai modules rõ, và cấp quyền đúng service/task account. Đừng đơn giản đặt `USERNAME` thành tên developer hoặc bật “Run with highest privileges” khi không cần.

## 67. Bảng chẩn đoán nhanh khi chuyển user và môi trường thay đổi

| Triệu chứng | Nguyên nhân hay gặp | Hướng kiểm tra |
|---|---|---|
| `USER` in tên B nhưng file vẫn truy cập theo A | Chỉ đổi environment, không đổi UID | `id -u`/OS credentials, không tin text env |
| `id -u` đúng nhưng `HOME` sai | Launcher giữ/đặt HOME theo policy | Đọc HOME trong target process, xem login mode |
| `sudo -u` chạy được, `sudo -i` khác output | Login environment, cwd, startup files khác | So shell invocation và các biến tối thiểu |
| `sudo -s` không có alias của target | Không phải full login, alias không là env | Script import dependency rõ |
| `su user` và `su - user` khác cwd | Login flag thay environment/home | Kiểm tra cwd và shell startup |
| `sudo -E` bị từ chối | Policy hạn chế environment preservation | Không bypass, dùng cơ chế được phép |
| `PATH` bị thay khi sudo | `secure_path`/`env_reset` | Xem policy qua kênh được phép |
| Lệnh không tìm thấy dù file tồn tại | PATH khác hoặc alias/function không có | Xác minh executable path/permission |
| Process vào home của user khác và lỗi | HOME không phù hợp với identity, thiếu quyền | Chọn config path đúng, không chmod bừa |
| `id -un` lỗi trong container | UID số không resolve qua passwd/NSS | Kiểm tra UID và image user database |
| UID đúng nhưng file vẫn bị từ chối | Group/ACL/mount/security context | Kiểm tra supplementary groups và path chain |
| Service không ghi được cache | Home không writable/dynamic user | Dùng service-managed cache/state directory |
| Thay `umask` không sửa quyền file cũ | Umask ảnh hưởng file mới khi tạo | Kiểm tra file mode/ACL riêng |
| `sudo echo > file` báo permission denied | Shell caller thực hiện redirection | Xác định process thực mở/ghi file |
| Stage sau trong pipeline không có UID mới | sudo chỉ áp cho command được chỉ định | Phân tích từng process/stage |
| Mất SSH/cloud credentials | Launcher lọc environment hoặc session khác | Cấp secret đúng scope/identity |
| Được credential lạ khi chuyển user | Kế thừa env/agent không nên giữ | Loại bỏ/giới hạn credential ở trust boundary |
| `logname` không khớp `whoami` | Original login vs effective process user | Dùng OS identity cho authorization |
| `getent`/`whoami` không resolve tên | NSS/account data không sẵn | Dùng UID và kiểm tra mapping |
| Cron job không đọc `.bashrc` | Noninteractive/no-login shell | Dùng explicit config/dependency |
| systemd service khác terminal | Unit identity/env/cwd riêng | Kiểm tra `User=`, WorkingDirectory và env |
| Container `USER 10001` không ghi volume | Mount UID/GID mismatch hoặc read-only | Kiểm tra volume ownership/mapping |
| Kubernetes `fsGroup` không sửa quyền | Driver/policy và loại volume khác nhau | Kiểm tra CSI volume và security context |
| Windows `%USERNAME%` đúng nhưng không admin | Biến env không thay access token | `whoami /user`, token groups/privileges |
| `runas /netonly` không đổi local `whoami` | Local token vẫn là caller | Phân biệt network logon với local identity |
| UAC elevation xong vẫn thiếu config | Profile/cwd/path không tự giống target user | Kiểm tra process token và paths |
| Windows task thiếu mapped drive | Noninteractive session không có mapping | UNC/authentication theo policy |
| Thay User PATH nhưng service cũ không đổi | Process environment snapshot cũ | Cập nhật launcher/restart phù hợp |
| Lệnh tìm binary sai trong shell root | Untrusted PATH hoặc home config | Đường dẫn tuyệt đối tin cậy |
| Diagnostic leak secret | In toàn bộ `env` hoặc command line | Chỉ log tên/giá trị không nhạy cảm |

**Chiến lược tổng quát:** từ **process có lỗi** → quan sát **identity/token** → quan sát **groups và resource ACL** → quan sát **environment/cwd** → xác định **launcher/policy/startup** → kiểm tra **command resolution** → xử lý nguyên nhân tối thiểu. Đừng đảo ngược bằng cách mở quyền file trước khi biết process nào đang truy cập.

## 68. Bảng đối chiếu lệnh chuyển danh tính và môi trường

| Cơ chế | Môi trường triển khai | Phạm vi identity | Điều không được tự giả định |
|---|---|---|---|
| `sudo -u user command` | Unix có sudo và policy | User cho command được ủy quyền | Full login shell/home/profile |
| `sudo -i`/`sudo -iu user` | Unix có sudo | Login-like target context theo policy | Desktop/user bus/agent đầy đủ |
| `sudo -s` | Unix có sudo | Shell dưới target privileges | Tương đương login shell |
| `su user` | Unix có su | Account chuyển theo auth/policy | Mọi biến được giữ nguyên |
| `su - user` | Unix có su login mode | Login-like target context | Mọi distro có cùng PAM/startup |
| `runuser -u user -- cmd` | Linux util-linux ở môi trường phù hợp | User chạy cmd | Portable sang BSD/macOS |
| `env -i ... command` | Unix có env | **Không đổi UID** | Một security sandbox |
| `ssh user@host command` | Remote SSH | User ở remote host | Local environment/profile được sao chép |
| `User=...` trong systemd service | Linux có systemd | Service identity | Mở Bash login/profile |
| `USER uid:gid` trong Dockerfile | Container runtime | Credentials mặc định của container process | Account passwd/home tồn tại |
| `runAsUser` trong Kubernetes | Kubernetes/runtime | Numeric UID theo context | Volume permissions tự đúng |
| `runas /user:...` | Windows | Token/logon theo tài khoản đích | Cùng local desktop session mọi trường hợp |
| `runas /netonly` | Windows | Network credentials theo chế độ riêng | Local identity đã đổi |
| UAC elevation | Windows | Elevated security token theo policy | Một tài khoản khác nhất thiết được dùng |
| `Start-Process -Credential` | PowerShell trên Windows phù hợp | Credentials cho child process | Environment/profile giống terminal |

Điều kiện chung: mọi yêu cầu chuyển identity đều phải **được hệ thống cho phép**, không chỉ vì syntax tồn tại. Bài học không hướng dẫn vượt qua cơ chế authentication, sudoers, UAC hay security policy.

## 69. Checklist triển khai lệnh chạy dưới danh tính khác

1. **Xác định mục tiêu quyền:** tài nguyên nào thực sự cần truy cập và mức permission tối thiểu là gì?
2. **Chọn target identity rõ ràng** thay vì mặc định chạy root/Administrator.
3. **Xác nhận policy ủy quyền**: sudoers, PAM, service account, UAC, task rights hoặc container security context.
4. **Kiểm tra UID/EUID/GID/groups hoặc Windows token**, không chỉ các biến `USER`/`USERNAME`.
5. **Phân biệt real UID và effective UID** khi môi trường thực sự có cơ chế chuyển privileges.
6. **Không coi `HOME` và `USERPROFILE` là bằng chứng identity**.
7. **Định nghĩa working directory tường minh** khi script dùng relative paths.
8. **Quyết định có cần login shell không**, đừng thêm `-i` chỉ để sửa lỗi không rõ.
9. **Không dựa vào alias, function hoặc profile cá nhân** để thực thi job production.
10. **Đặt PATH tối thiểu, đáng tin**; xác minh executable khi cần quyền cao.
11. **Không dùng `sudo -E` chỉ vì tiện** nếu không có đánh giá env trust.
12. **Không cố giữ loader/runtime injection variables** qua security boundary.
13. **Không truyền password trực tiếp trên command line** hoặc lưu plaintext trong script.
14. **Cấp secrets qua mechanism được ủy quyền** và đúng phạm vi user/service/job.
15. **Không dump toàn bộ environment vào log**, đặc biệt ở CI.
16. **Kiểm tra supplementary groups/ACL**, không chỉ owner permission bits.
17. **Kiểm tra search permission trên directory ancestors** của file đích.
18. **Không sửa permission bằng `chmod 777` hoặc recursive chown mù**.
19. **Phân biệt quyền của shell xử lý redirection và command được sudo gọi**.
20. **Phân biệt danh tính từng stage trong pipeline**, không giả định sudo lan truyền.
21. **Kiểm tra umask khi tạo file mới**, nhưng không coi umask là cách sửa file cũ.
22. **Không dùng `XDG_RUNTIME_DIR=/tmp` để giả tạo user session**.
23. **Không tự forward SSH agent hoặc cloud tokens** nếu target process không cần.
24. **Hiểu `su`/`su -`/`sudo -u`/`sudo -i`/`sudo -s` khác nhau**, và kiểm tra implementation.
25. **Biết PAM/session manager có thể sửa environment** nhưng không hứa hẹn mọi login resource.
26. **Với systemd, khai báo `User=`, `WorkingDirectory=`, executable và environment riêng**.
27. **Với container, kiểm tra UID số, home, volumes và capabilities**.
28. **Với Kubernetes, phân biệt `runAsUser`, `runAsGroup`, `fsGroup`**.
29. **Với Windows, dùng token/SID để xác minh identity**, không dùng `%USERNAME%`.
30. **Phân biệt UAC elevation và `runas /netonly`**; hai cơ chế có mục đích khác nhau.
31. **Không mặc định Windows service/task có mapped drives hay PowerShell profile** của desktop.
32. **Kiểm tra environment trong process thực tế sau khi launcher tạo nó**, không dựa vào một terminal khác.
33. **Không cho rằng User/Machine PATH updates tự ảnh hưởng process cũ**.
34. **Đảm bảo có cơ chế rollback** cho thay đổi policy, user/group, ACL và service config.
35. **Thử nghiệm bằng lệnh chỉ đọc trước**; khi cần thay đổi quyền hệ thống phải theo approval.
36. **Không dùng một identity có đặc quyền rộng nếu có thể cấp một permission hẹp**.
37. **Không biến dữ liệu input thành command source** khi ghép `sudo sh -c`, `cmd /c` hay nested interpreters.
38. **Ghi nhận user/group, launcher, path, version và exit code** ở mức vừa đủ và tránh lộ secrets.
39. **Test trên đúng OS/runtime/scheduler** thay vì chỉ thử dưới shell của developer.
40. **Phân biệt bước nào là identity change, environment setup, shell parsing hay file access** trong mọi sự cố.

## 70. Câu hỏi tự kiểm tra và gợi ý

1. Đổi `USER=admin` có làm kernel coi process là admin không?
2. Biến `HOME` có chứng minh process đang có EUID của account ấy không?
3. Real UID và effective UID khác nhau ở chức năng gì?
4. Vì sao supplementary groups có thể quyết định một process đọc được file không?
5. `id -un` và `logname` luôn giống nhau không?
6. Child process tự sửa environment của parent đã chạy được không?
7. `PATH` ảnh hưởng điều gì khi bạn gọi một lệnh không có slash?
8. `SHELL=/bin/bash` có đảm bảo script đang được Bash parse không?
9. Current directory có tự chuyển về home của user đích sau mọi `sudo -u` không?
10. Vì sao một process có UID khác nhưng vẫn `HOME` cũ có thể gây rủi ro?
11. `XDG_RUNTIME_DIR` có nên được đoán theo UID và gán thủ công không?
12. `SSH_AUTH_SOCK` có thể liên quan đến capability nào?
13. Vì sao loader variables như `LD_PRELOAD` cần được xem là security-sensitive?
14. `sudo -u USER command` có tự mở login shell của USER không?
15. `sudo -i` làm gì khác so với `sudo -u` thông thường?
16. `sudo -s` có phải luôn tương đương `sudo -i` không?
17. `sudo -E` có được phép trên mọi máy không?
18. `secure_path` thường giải quyết vấn đề gì?
19. `su user` và `su - user` có thể khác nhau về environment/cwd thế nào?
20. Vì sao PAM có thể khiến hành vi `su` khác giữa hai máy?
21. `runuser` có sẵn/portable trên mọi Unix không?
22. `env -i` có tạo một OS identity mới không?
23. Alias/function của caller có luôn xuất hiện trong process chuyển user không?
24. Vì sao `sudo echo text > protected-file` có thể thất bại?
25. `sudo cmd1 | cmd2` có tự chạy cmd2 dưới user đích không?
26. Vì sao pipe stdout từ lệnh có quyền cao sang lệnh ít quyền vẫn cần đánh giá bảo mật?
27. `umask` là environment variable hay process creation policy?
28. Một thư mục chứa file có cần execute/search permission khi truy cập file không?
29. `SUDO_USER` có phải bằng chứng xác thực không thể giả mạo không?
30. Vì sao UID 0 trong container không nhất thiết có toàn quyền trên host?
31. `User=` của systemd có nghĩa tự source `.bashrc` của user đó không?
32. Một service dùng `DynamicUser=` có nhất thiết có home directory không?
33. `USER 10001:10001` trong Dockerfile có tự tạo passwd entry không?
34. `fsGroup` ở Kubernetes có đảm bảo mọi volume ghi được không?
35. CI job có chắc dùng `HOME`/`PATH` như terminal developer không?
36. Windows kiểm tra quyền truy cập bằng environment `USERNAME` hay access token?
37. `runas /netonly` có đổi local `whoami` sang account mạng không?
38. UAC elevation có đồng nghĩa luôn đổi sang tài khoản khác không?
39. Vì sao Windows Task Scheduler có thể không thấy ổ mapped drive từ Explorer?
40. `Start-Process -Credential` có đảm bảo profile và GUI session hoàn toàn giống desktop user không?
41. User PATH của Windows đổi xong, service PID cũ tự cập nhật ngay không?
42. Tại sao không dùng `chmod 777` để giải quyết mọi lỗi access?
43. Một lệnh có EUID đúng nhưng thiếu quyền đọc file cần kiểm tra những tầng nào?
44. Khi cần chạy job dưới user khác, ba loại trạng thái nào nên kiểm tra riêng?
45. Nêu quy trình an toàn để debug “command not found” sau `sudo -u`.

**Gợi ý đáp án:** (1) không; (2) không; (3) effective thường dùng cho kiểm tra quyền; (4) group permissions/ACL; (5) không; (6) không; (7) command lookup; (8) không; (9) không; (10) đọc/ghi config sai và hijacking; (11) không; (12) SSH agent/socket; (13) có thể đổi code nạp khi chạy; (14) không; (15) mô phỏng login environment; (16) không; (17) phụ thuộc policy; (18) PATH tin cậy cho lệnh sudo; (19) login mode thường reset biến/chuyển home; (20) PAM service modules khác; (21) không; (22) không; (23) không; (24) redirection do caller shell mở file; (25) không; (26) dữ liệu nhạy cảm vẫn chuyển qua pipe; (27) process file-creation mask; (28) có; (29) không; (30) user namespace/capabilities/security modules; (31) không; (32) không; (33) không; (34) không; (35) không; (36) token/SID/ACL; (37) không mặc nhiên; (38) không; (39) khác logon session; (40) không; (41) không; (42) mất kiểm soát quyền; (43) GID/groups, ACL, ancestor directories, mount, policy; (44) credentials, environment, shell/application state; (45) xác minh target identity → PATH/secure_path → executable path → launcher/startup → chính sách và dependency.

## 71. Kết luận

**Thay người dùng không đồng nghĩa thay tất cả môi trường.** Trên Unix, effective UID, groups và quyền truy cập là đặc tính của process/OS; còn `USER`, `LOGNAME`, `HOME`, `PATH`, `SHELL` và `TZ` là dữ liệu chịu ảnh hưởng từ launcher, policy và shell startup. Trên Windows, access token quyết định security context, không phải chuỗi `%USERNAME%` hoặc `$env:USERPROFILE`.

`sudo -u`, `sudo -i`, `sudo -s`, `su`, `su -` và `runuser` có thể tạo những kết quả khác nhau về identity, environment, current directory và startup behavior. SSH, cron, systemd, container, Kubernetes, CI, Windows services và Task Scheduler còn có những cơ chế khởi chạy riêng. **Không có một lệnh “switch user” bảo đảm tạo đầy đủ một interactive login session trên mọi nền tảng.**

Khi xây dựng automation trong **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, hãy thiết kế **identity tối thiểu, executable/path đáng tin, environment cần thiết và quyền file tường minh**. Khi có lỗi, đo đúng identity/token và environment **trong process thực tế**, tách shell parsing khỏi authorization và không tăng quyền rộng để che một nguyên nhân chưa rõ. Nhờ đó scripts có thể vận hành an toàn, lặp lại được và dễ kiểm chứng dù chạy trong terminal, service, CI hay container.
