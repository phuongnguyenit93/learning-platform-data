# Thư mục tạm, thư mục người dùng và thư mục cấu hình

## 1. Bài toán: chương trình chạy được nhưng không tìm thấy cấu hình

Một công cụ dòng lệnh chạy trong terminal cá nhân, nhưng trên CI hoặc dưới tài khoản dịch vụ lại báo `configuration not found`, `permission denied` hoặc sinh file ở một thư mục không mong đợi. Người vận hành thường thử sửa `PATH` hay chuyển về thư mục dự án; tuy nhiên nguyên nhân có thể là chương trình đang dùng **thư mục cấu hình**, **thư mục home**, **thư mục tạm** hoặc **thư mục cache** khác với phiên làm việc của người phát triển.

Ví dụ, ba đường dẫn dưới đây có các vai trò khác nhau:

```text
/tmp/app-AB12CD/report.tmp        # Kết quả trung gian, có thể xóa khi xong
/home/mai/.config/myapp/config.toml  # Cấu hình theo người dùng
/home/mai/.local/share/myapp/db      # Dữ liệu ứng dụng cần giữ
```

Đường dẫn trên chỉ minh họa cấu trúc Unix, không phải quy tắc bắt buộc trên mọi hệ điều hành. Với Windows, các vị trí thường liên quan đến `%TEMP%`, `%APPDATA%` và `%LOCALAPPDATA%`; PowerShell và .NET có API tương ứng để tra đường dẫn.

Bài học **“Thư mục tạm, thư mục người dùng và thư mục cấu hình”**, thuộc chương **Môi trường công cụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, giúp bạn hiểu shell, đường dẫn, quoting, environment, luồng vào/ra, pipeline và mã thoát khi tự động hóa bằng Bash, CMD và PowerShell.

**Mục tiêu học tập:**

1. Phân loại đúng temporary files, cache, cấu hình, dữ liệu bền vững và runtime state.
2. Tra cứu `HOME`, `TMPDIR` và các thư mục XDG trên Unix; `TEMP`, `APPDATA`, `LOCALAPPDATA` và Known Folders trên Windows.
3. Hiểu **biến môi trường không phải bảo đảm tồn tại/quyền truy cập**, và home không luôn giống working directory.
4. Tạo file/thư mục tạm **an toàn trước xung đột tên, symlink và rò rỉ dữ liệu**.
5. Chọn vị trí phù hợp cho config, log, cache, tokens, kết quả trung gian của scripts và các công cụ lập trình.
6. Kiểm tra đúng môi trường khi chạy shell khác, process con, `sudo`, service, container, SSH hoặc CI.
7. Xây dựng scripts có cleanup, path handling và phương án khôi phục rõ ràng.

## 2. Một chương trình cần nhiều loại thư mục, không chỉ một “thư mục của app”

| Loại | Đặc điểm chính | Ví dụ dữ liệu |
|---|---|---|
| **Temporary** | Chỉ cần trong quá trình xử lý; có thể bị dọn | File trung gian, file tải chưa hoàn thành |
| **Cache** | Có thể tái tạo từ nguồn đáng tin; xóa được nhưng tốn chi phí | Cache package, HTTP response, compile cache |
| **Configuration** | Thông số hành vi do người dùng hoặc admin chọn | `config.toml`, settings JSON, CLI preferences |
| **Persistent data** | Nội dung cần bảo toàn sau khi app thoát | Database cá nhân, lịch sử, tài liệu ứng dụng |
| **State** | Trạng thái ứng dụng cần giữ nhưng không hẳn là config | Lịch sử command, session metadata bền vững |
| **Runtime** | Socket, lock, PID, metadata có vòng đời gắn phiên | Unix socket, PID file runtime |
| **User directory** | Vùng dữ liệu/profiles thuộc tài khoản | `HOME`, user profile, Documents |
| **Working directory** | Nơi process hiện làm việc, giải quyết relative path | Thư mục chứa mã nguồn đang mở |

**Không dùng một chỗ cho tất cả.** Ví dụ, token xác thực không nên nằm trong cache tùy tiện; một database quan trọng không được coi là temporary; file lock đang hoạt động không nên đặt trong thư mục đồng bộ đám mây theo mặc định.

## 3. Sơ đồ quyết định vị trí lưu

```mermaid
flowchart TD
    A["Cần ghi một file"] --> B{"Có cần sống sau khi process thoát?"}
    B -->|"Không"| C["Temporary hoặc runtime directory"]
    B -->|"Có"| D{"Có thể tái tạo khi mất?"}
    D -->|"Có"| E["Cache directory"]
    D -->|"Không"| F{"Là cấu hình do người dùng quản lý?"}
    F -->|"Có"| G["Config directory"]
    F -->|"Không"| H{"Trạng thái vận hành hay dữ liệu?"}
    H -->|"Trạng thái"| I["State directory"]
    H -->|"Dữ liệu"| J["Persistent data directory"]
    C --> K["Kiểm tra owner, quyền, vòng đời, cleanup"]
    E --> K
    G --> K
    I --> K
    J --> K
```

Sơ đồ là mô hình chọn nơi lưu, không thay thế tài liệu nền tảng. Hệ điều hành, runtime và ứng dụng có thể định nghĩa đường dẫn khác; một tổ chức có thể yêu cầu lưu dữ liệu trong volume được quản lý, không trong home người dùng.

## 4. Biến môi trường chỉ là đầu vào, không là chứng nhận về filesystem

`HOME=/home/mai`, `TMPDIR=/tmp` hay `APPDATA=C:\Users\Mai\AppData\Roaming` đều là **chuỗi giá trị** mà ứng dụng có thể dùng. Chúng không tự chứng minh rằng:

- Thư mục thực sự tồn tại.
- Process có quyền tìm kiếm/đọc/ghi.
- Đường dẫn không phải symbolic link hoặc reparse point trỏ nơi khác.
- Vùng chứa đủ dung lượng, inode hoặc quota.
- Path có vòng đời phù hợp cho dữ liệu dự kiến.
- Biến do một nguồn tin cậy đặt, thay vì user hoặc launcher không được kiểm soát.

Đặt một biến trỏ vào thư mục khác **không tự chuyển file cũ**, không sửa permission và không thay identity của process.

## 5. Khác biệt giữa home, thư mục làm việc và vị trí script

Trên Bash:

```bash
printf 'HOME env: <%s>\n' "${HOME-}"
printf 'PWD shell: <%s>\n' "${PWD-}"
pwd -P
```

`HOME` thường là home của user, còn `pwd -P` cho đường dẫn vật lý của working directory khi shell hỗ trợ. Một script được gọi từ thư mục dự án có thể vẫn có home khác. File script cũng có thể nằm ở directory thứ ba.

Nếu cần tài nguyên **nằm cạnh script**, không suy từ `HOME` hoặc `PWD`. Với Bash, cách tìm đường dẫn script còn phụ thuộc symlink/source/launcher; cần một quy ước deployment rõ thay vì ghép `../config` theo phỏng đoán.

Với PowerShell, `Get-Location` (vị trí PowerShell provider hiện tại) và `$PSScriptRoot` (thư mục script đang thực thi, khi có) cũng không đồng nghĩa `$HOME`.

## 6. Unix: `/tmp`, `/var/tmp` và lưu trữ tạm không hoàn toàn giống nhau

Trên nhiều hệ Unix/Linux:

| Vị trí | Ý nghĩa điển hình | Điều cần kiểm chứng |
|---|---|---|
| `/tmp` | File tạm, có thể được dọn bởi hệ thống | Chính sách retention, quyền sticky bit, container mount |
| `/var/tmp` | File tạm có thể được giữ lâu hơn giữa các lần khởi động tùy OS | Không coi là persistent storage vô hạn |
| `/run` | Runtime state ở cấp hệ thống theo chính sách distro | Thường được dọn sau reboot |
| `/run/user/UID` | Runtime directory theo phiên user trên hệ hỗ trợ | Owner/mode/lifetime; không tự tạo bằng suy đoán |
| `$HOME/tmp` | Thư mục do user tự chọn | Không tự có lifecycle hoặc quota tạm |
| Container writable layer | Storage có thể mất khi container bị thay thế | Không phù hợp dữ liệu quan trọng nếu không gắn volume |

**Không hardcode `/tmp` cho mọi OS.** Chính sách cleanup là thuộc tính của triển khai. Trong môi trường container, serverless hoặc CI runner, temporary storage còn có quota và vòng đời job riêng.

## 7. `TMPDIR` trên Unix: chọn nơi tạo file tạm

Trên nhiều chương trình Unix/POSIX-like, `TMPDIR` chỉ nơi ưu tiên tạo temporary files. Ví dụ:

```bash
printf 'TMPDIR=<%s>\n' "${TMPDIR-}"
printf 'Fallback candidate: <%s>\n' "${TMPDIR:-/tmp}"
```

Khi trống hoặc chưa đặt, một số tool dùng `/tmp`, số khác dùng đường dẫn default được compile/runtime lựa chọn. **Không có cam kết mọi executable hoặc mọi ngôn ngữ đều đọc `TMPDIR` theo cùng cách.**

Lệnh `mktemp` và thư viện ứng dụng có những quy tắc riêng về templates, fallback và quyền; kiểm tra implementation mục tiêu. Với script dùng `TMPDIR`, cần xác minh giá trị là directory phù hợp trước khi tạo file.

## 8. Tại sao tên file tạm `/tmp/output.txt` nguy hiểm?

Mẫu không tốt:

```bash
# Không chạy mẫu này khi /tmp có thể là shared:
# echo data > /tmp/output.txt
```

Tên cố định có thể đã tồn tại và thuộc người khác, hoặc là symbolic link đến file không mong muốn. Hai job song song còn có thể ghi đè file của nhau.

Vấn đề thường gọi **TOCTOU** (*time-of-check to time-of-use*): kiểm tra file chưa tồn tại rồi tự tạo nó về sau không loại bỏ khoảng thời gian một process khác chen vào.

**Giải pháp:** dùng API tạo file/thư mục tạm **nguyên tử, không trùng tên**, với quyền phù hợp; không tự tạo tên từ PID + timestamp rồi kết luận an toàn.

## 9. `mktemp` tạo file hoặc directory tạm với tên không đoán trước

Trên nhiều Unix, `mktemp` tạo file với tên duy nhất theo một template:

```bash
# Không thực thi ở đây; ví dụ để chép vào script đã có trách nhiệm cleanup:
# tmp_file="$(mktemp)" || exit 1
# printf '%s\n' "temporary data" > "$tmp_file"
# rm -- "$tmp_file"
```

Nếu cần nhiều file trung gian, thường nên tạo **một thư mục riêng** bằng `mktemp -d` rồi làm việc bên trong. Templates và tùy chọn giữa GNU/BSD/macOS có thể khác nhau; để script portable, kiểm tra manual của OS mục tiêu.

`mktemp` giúp tránh đua tranh khi tạo tên; nhưng nội dung của file, quyền thư mục cha, quota, cleanup và việc truyền path cho process khác vẫn cần kiểm soát.

## 10. Ví dụ Bash: làm việc trong thư mục tạm riêng và dọn an toàn

Ví dụ dành cho Bash trên hệ có `mktemp`, `rmdir` và `rm`. Mẫu **không dùng `rm -rf`**, chỉ xóa file do chính script tạo trong directory riêng:

```bash
#!/usr/bin/env bash

(
  set -e
  umask 077

  base_dir="${TMPDIR:-/tmp}"
  [ -d "$base_dir" ] || { printf 'TMPDIR khong ton tai\n' >&2; exit 1; }

  scratch="$(mktemp -d "$base_dir/lesson.XXXXXXXX")" || exit 1
  cleanup() {
    rm -f -- "$scratch/result.txt"
    rmdir -- "$scratch"
  }
  trap cleanup EXIT

  printf 'done\n' > "$scratch/result.txt"
  cat -- "$scratch/result.txt"
)
```

Điểm quan trọng:

- `umask 077` trong subshell hạn chế permission cho file mới theo cơ chế thông thường.
- `mktemp -d` tránh tự chọn tên directory cố định.
- `scratch` là path trả về từ công cụ; dùng quote mỗi khi tham chiếu.
- Cleanup xóa **đúng file và directory** được tạo, không quét/xóa tùy ý toàn bộ `TMPDIR`.
- Nếu chương trình khác tạo thêm file trong directory, `rmdir` sẽ không xóa được — đó là hành vi an toàn hơn xóa đệ quy mù.

Trong ứng dụng thật cần xử lý cả lỗi khi cleanup và chính sách giữ artifacts khi job thất bại. Với dữ liệu không được phép mất, **không đưa dữ liệu duy nhất vào vùng tạm**.

## 11. `trap` cleanup chỉ giúp các đường thoát có thể bắt được

Bash `trap cleanup EXIT` thường chạy khi subshell/script kết thúc bình thường hoặc một số đường lỗi được xử lý, nhưng **không đảm bảo** chạy sau `SIGKILL`, power loss hoặc crash kernel.

Vì thế một hệ thống cần có **chính sách dọn file tạm còn sót**, không phụ thuộc hoàn toàn vào trap. Ngược lại, chính sách dọn tự động phải biết tuổi/file ownership để không xóa tài nguyên mà process khác đang dùng.

Đừng tin rằng `trap` khiến thao tác ghi file trở thành transaction. Nếu cần kết quả bền vững, ghi vào file tạm đúng filesystem rồi dùng quy trình kiểm tra/rename/flush phù hợp với cam kết độ bền của ứng dụng.

## 12. Quyền tệp tạm và sticky bit

Nhiều hệ Unix cấu hình thư mục tạm chia sẻ như `/tmp` có sticky bit, hiển thị dạng `t` trong mode. Sticky bit giúp hạn chế người dùng xóa/đổi tên file của người khác trong shared directory theo quy tắc hệ điều hành.

```bash
# Chỉ xem metadata, không sửa hệ thống:
ls -ld /tmp
```

Tuy vậy, **sticky bit không thay thế quyền của chính file**. Nội dung bí mật vẫn cần file mode chặt, owner phù hợp và tên được tạo bằng API an toàn. `umask`, default ACL, filesystem policy và cơ chế tạo file mới đều có vai trò.

Không đề xuất sửa `chmod` hoặc sticky bit của `/tmp` trên máy thật chỉ để giải quyết bài thực hành.

## 13. File tạm có thể chứa secrets hoặc dữ liệu cá nhân

Output trung gian có thể chứa access tokens, API responses, private keys, SQL export hoặc dữ liệu khách hàng. Những file này đòi hỏi:

- Thư mục do account tin cậy sở hữu.
- Quyền truy cập hạn chế, không ghi log path nhạy cảm tùy tiện.
- Cleanup phù hợp và retention policy được duyệt.
- Không sao chép từ vùng tạm vào thư mục cache/backup rộng quyền.
- Không dùng một shared temp directory do user khác kiểm soát để lưu nội dung nhạy cảm.

Xóa file thông thường **không phải phương pháp xóa an toàn tuyệt đối trên mọi SSD/snapshot/backup**. Nếu có yêu cầu bảo mật về dữ liệu nhạy cảm, cần cơ chế lưu trữ mã hóa, kiểm soát quyền và chính sách hủy dữ liệu của hệ thống.

## 14. Cache khác temporary như thế nào?

Cache thường tồn tại **qua nhiều lần chạy**, nhằm tăng tốc, và có thể tái tạo từ nguồn đã định nghĩa. File tạm chỉ sống đủ lâu cho một thao tác, thường được cleanup ngay.

Ví dụ:

- Package download cache của npm/pip: có thể chứa các archive đã tải lại được.
- Build cache: phục vụ tăng tốc compilation, có thể cần invalidation theo toolchain.
- HTTP cache: lưu responses theo HTTP cache policy.
- Temporary unzip directory: chỉ dùng để xử lý bản tải trong một invocation.

Một cache có thể chứa dữ liệu nhạy cảm dù “có thể xóa”; vì vậy **cache không tự đồng nghĩa dữ liệu công khai**. Dọn cache cần kiểm tra công cụ/quyền và không tự xóa một cache shared đang được process khác sử dụng.

## 15. XDG Base Directory: tách config, data, cache, state và runtime

Trên nhiều Linux/Unix applications có hỗ trợ XDG Base Directory Specification, các thư mục được quy ước như sau:

| Biến | Mục đích | Default thường gặp nếu không đặt |
|---|---|---|
| `XDG_CONFIG_HOME` | Config theo user | `$HOME/.config` |
| `XDG_DATA_HOME` | Dữ liệu ứng dụng theo user | `$HOME/.local/share` |
| `XDG_CACHE_HOME` | Cache theo user | `$HOME/.cache` |
| `XDG_STATE_HOME` | State theo user | `$HOME/.local/state` |
| `XDG_RUNTIME_DIR` | Runtime state theo user/session | **Không có fallback chung vào home** |
| `XDG_CONFIG_DIRS` | Config chung hệ thống | Thường `/etc/xdg` |
| `XDG_DATA_DIRS` | Thư mục data chia sẻ | Theo system configuration/spec |

Đây là **quy ước dành cho ứng dụng tuân thủ XDG**, không phải OS tự di chuyển file vào đúng nơi. Một ứng dụng vẫn có thể đọc `~/.toolrc`, config project-local hoặc một path riêng được flag chỉ định.

Theo XDG, đường dẫn trong những biến directory trên phải là **absolute paths**; ứng dụng tuân spec phải bỏ qua giá trị relative không hợp lệ. Không tự cho rằng `XDG_CONFIG_HOME=./config` được chấp nhận phổ quát.

## 16. `XDG_CONFIG_HOME` dành cho cấu hình theo người dùng

Một ứng dụng XDG-aware có thể dùng:

```text
$XDG_CONFIG_HOME/example-cli/settings.toml
$HOME/.config/example-cli/settings.toml   # khi XDG_CONFIG_HOME chưa đặt
```

Các file config thường do user hoặc admin quản lý và có thể chứa settings như endpoint, UI preferences, tên project, chế độ log. **Không mặc định** chúng chứa secret; nếu có secret thì cần permission, encryption/secret manager và chính sách riêng.

Một file config không nên bị xóa như cache. Mặc dù app có thể sinh file mặc định, config user chỉnh có thể là dữ liệu không thể tái tạo.

## 17. `XDG_DATA_HOME` dành cho dữ liệu cần bảo toàn

```text
$HOME/.local/share/example-cli/history.db
$HOME/.local/share/example-cli/templates/
```

Dữ liệu có thể là database nhỏ, collections hoặc mẫu do user tạo. Nhưng **đường dẫn có chữ “data” không tự tạo backup**. Cần quy trình backup, restore, đồng bộ và kiểm soát quota tương ứng với độ quan trọng.

Server process/service có thể cần storage quản lý như `/var/lib` hoặc volume riêng; không buộc service dùng home của user cá nhân chỉ để hợp thức hóa XDG.

## 18. `XDG_STATE_HOME` dành cho state tồn tại qua nhiều lần chạy

State khác config ở chỗ nó thường **không do user trực tiếp chỉnh sửa để đổi hành vi**:

```text
$HOME/.local/state/example-cli/session-state.json
$HOME/.local/state/example-cli/command-history
```

Có công cụ lưu log trong state directory, có công cụ dùng system journal hoặc đường dẫn riêng. Không thể suy tất cả logs đều ở `~/.local/state`.

State được giữ qua restart nhưng có thể cần locking/atomic updates; không chọn `XDG_RUNTIME_DIR` nếu phải duy trì trạng thái qua reboot.

## 19. `XDG_CACHE_HOME` và khả năng xóa để tái tạo

```bash
printf 'XDG_CACHE_HOME=<%s>\n' "${XDG_CACHE_HOME-}"
printf 'Candidate default=<%s>\n' "${XDG_CACHE_HOME:-$HOME/.cache}"
```

`Candidate default` chỉ minh họa convention: ứng dụng có thể không hỗ trợ XDG hoặc có override khác. Nếu biến được đặt relative, ứng dụng tuân spec phải bỏ qua thay vì giải thích nó theo working directory.

Khi gặp lỗi cache corrupted, tìm đúng **tool-specific cache directory**, kiểm tra quyền và các process còn hoạt động, rồi dùng lệnh repair/clear được tool hỗ trợ. **Không xóa toàn bộ `$HOME/.cache` theo phản xạ**.

## 20. `XDG_RUNTIME_DIR` khác `TMPDIR`

Theo spec, runtime directory có đặc tính bảo mật/vòng đời dành cho phiên user:

- Đường dẫn tuyệt đối và thuộc đúng user, thông thường mode `0700`.
- Có vòng đời gắn với session/user manager, không phục vụ dữ liệu bền.
- Thích hợp cho Unix-domain sockets, một số lock hoặc runtime metadata.
- Không tự có trong mọi CI/headless/container session.

Đặt `XDG_RUNTIME_DIR=/tmp` hoặc ghép `/tmp/$USER` là **không đáp ứng đầy đủ** yêu cầu ownership, mode và vòng đời của directory đó. Không tự tạo giả user session/DBus chỉ để giải quyết một lỗi ứng dụng.

`TMPDIR` cũng không đương nhiên có mode `0700`; nếu cần workspace riêng trong vùng tạm shared, tạo directory private bằng API nguyên tử.

## 21. `XDG_CONFIG_DIRS` và `XDG_DATA_DIRS` là danh sách đường dẫn

Trên Unix, các biến này thường là các đường dẫn tuyệt đối được nối bằng `:` để ứng dụng tra cấu hình/dữ liệu dùng chung:

```bash
printf 'XDG_CONFIG_DIRS=<%s>\n' "${XDG_CONFIG_DIRS-}"
printf 'XDG_DATA_DIRS=<%s>\n' "${XDG_DATA_DIRS-}"
```

Không đồng nhất chúng với Windows `PATH` (thường dùng dấu `;`), hoặc cho rằng mọi app merge config từ các directory với cùng thứ tự ưu tiên. **Cách ứng dụng xử lý collisions/overrides là hợp đồng của chính nó**.

## 22. Thư mục Documents, Downloads là một quy ước khác

Một số Linux desktop quản lý user-facing folders (Desktop, Downloads, Documents) qua **xdg-user-dirs**, không phải các biến `XDG_CONFIG_HOME`/`XDG_DATA_HOME`:

```bash
# Chỉ để tham khảo nếu đã có tiện ích:
# xdg-user-dir DOCUMENTS
# xdg-user-dir DOWNLOAD
```

Tên folder có thể được bản địa hóa, người dùng chuyển vị trí hoặc server hoàn toàn không có chúng. **Đừng hardcode `$HOME/Documents`** làm nơi ứng dụng lưu state hoặc cache, và đừng dùng Downloads làm temp chung của máy.

## 23. Dấu `~` và `HOME` có semantics khác nhau

Trong Bash, tilde expansion diễn ra theo cú pháp shell ở vị trí phù hợp:

```bash
printf 'Tilde expansion: %s\n' ~
printf 'HOME variable: %s\n' "$HOME"
printf 'Quoted tilde literal: %s\n' "~"
```

`~` ở dạng unquoted có thể mở rộng thành home, còn `"~"` chỉ là text. Nếu một user cung cấp chuỗi `~/report.txt` rồi bạn lưu nó vào biến, Bash không tự chạy thêm một vòng tilde expansion khi truyền biến vào lệnh.

**Không dùng `eval` để ép mở rộng tilde** của path đến từ input không tin cậy; hãy thiết kế quy tắc chọn path rõ, hoặc dùng API xử lý user home có kiểm tra.

## 24. Owner và quyền của config/data directories

Một lỗi phổ biến: file config của user vô tình do tài khoản root tạo nên process user bình thường không ghi sửa được.

```bash
# Chỉ đọc metadata nếu thư mục tồn tại:
ls -ld "$HOME" "$HOME/.config" 2>/dev/null || :
```

Không chữa bằng `chmod -R 777` hay `chown -R` cho cả home. Thư mục có thể chứa mount, token hoặc file thuộc ownership khác đúng chủ đích.

Cấu hình system-level nên được admin quản lý; user config/cache cần thuộc user đúng mục đích. **Quyền ghi chỉ cấp cho thành phần thực sự cần nó**, không cho mọi user.

## 25. Config trong project-local có thể ưu tiên hơn home config

Một số CLI tìm file trong thư mục project:

```text
workspace/
  .toolrc
  example.config.json
  .config/example-tool.toml
```

Tên và thứ tự ưu tiên rất khác giữa npm, Python tools, Git, editor, build/test tools. Một lệnh chạy ở workspace CI khác có thể nhận config khác dù `HOME` không đổi.

Hãy kiểm tra **working directory**, flags config/verbose được chính tool hỗ trợ và file nào được nó thực sự đọc. Đừng suy từ tên `.config` rằng đây chắc là XDG user config; `.config` nằm trong project vẫn có thể là project-scoped.

## 26. Thứ tự ưu tiên config là hợp đồng của từng công cụ

Một mô hình thường gặp, **không phải luật toàn hệ**:

```mermaid
flowchart TD
    A["CLI flag explicit"] --> R["Giá trị config được chọn"]
    B["Tool-specific environment"] --> R
    C["Project-local config"] --> R
    D["User config directory"] --> R
    E["System config và defaults"] --> R
```

Không phải tool nào cũng dùng thứ tự trên hoặc merge từng field như nhau. Một số khóa bị system policy khóa; một số file cấu hình có cơ chế include/import; flag có thể chỉ định **một file config khác** chứ không override từng khóa.

Cần tìm lệnh introspection của tool, chẳng hạn `config list` hoặc `--show-config` **nếu phiên bản đó hỗ trợ**, và ghi lại tool version trong báo cáo. Đừng mặc định mọi chương trình hỗ trợ cùng một flag `--config`.

## 27. Config file và secret cần quản lý khác nhau

Một file config thường có setting không nhạy cảm, nhưng có thể chứa URL có token, password hoặc credential reference. **Thư mục bắt đầu bằng dấu chấm không phải lớp bảo mật**.

Hướng thiết kế:

- Config lưu endpoint, project ID và tùy chọn; secrets lấy từ secret manager/keyring được duyệt.
- Nếu bắt buộc lưu secret trên disk, giới hạn owner, ACL/mode, backup và rotation.
- Không commit config chứa secret lên Git.
- Không in toàn bộ environment/config vào CI logs.
- Không tạo symlink config sang một file nhạy cảm ngoài vùng kiểm soát.
- Khi đổi user/service, kiểm tra account nào thật sự đọc được config.

Không đơn giản sao chép config của developer sang home của service account để chữa lỗi chạy tool nếu file đó chứa token cá nhân.

## 28. Cache tool, cache package và cache trình biên dịch

Các công cụ khác nhau có thể sử dụng những đường dẫn cache riêng:

- Python package tooling: cache tải/distribution theo cài đặt và version của `pip`; một số bản hỗ trợ lệnh xem cache directory.
- Node/npm: cache thường có override qua config/environment riêng, không phải chỉ `XDG_CACHE_HOME`.
- Rust/Cargo: `CARGO_HOME` thường liên quan cache registry và tool configuration; không đồng nghĩa target build output.
- Go: `GOCACHE` và `GOMODCACHE` có vai trò khác nhau; giá trị mặc định tùy OS và `go env`.
- Build systems: cache của tool, workspace output, shared cache và remote cache là những tầng riêng.

**Không học thuộc một path và áp dụng cho mọi version.** Dùng lệnh query chính thức của tool khi có, rồi xác minh directory owner, disk quota và policy. Một thư mục cache là location của **một công cụ**, không nhất thiết tuân spec XDG.

## 29. Build output không phải cache và cũng không phải temporary

`dist/`, `build/` hoặc `target/` có thể là **artifacts của project**, còn downloaded dependencies/cache có thể nằm trong home. Script cleanup cần phân biệt:

| Loại file | Có thể xóa theo ý định nào? | Lưu ý |
|---|---|---|
| Temporary intermediate | Khi invocation hoàn thành | Không giữ dữ liệu duy nhất |
| Rebuildable cache | Theo chính sách cache eviction | Có thể tốn thời gian tái tạo |
| Build output | Sau khi artifact đã được xác minh/publish hoặc khi build lại | Có thể chứa kết quả chưa được upload |
| User config | Chỉ khi có yêu cầu thay đổi/xóa config | Có thể chứa công sức user |
| Persistent app data | Theo quy trình backup/migration/retention | Xóa nhầm gây mất dữ liệu |
| Runtime socket/lock | Khi owner process và lifecycle xác định | Không tự xóa socket process khác |

Chạy `clean` của một tool khác với xóa thư mục bất kỳ có tên `cache`. Với workspace shared, càng phải biết đúng owner và phạm vi.

## 30. Home không luôn tồn tại hoặc ghi được

Trên server, CI hoặc container:

- Process có UID số không map được tên user.
- `HOME` có thể unset hoặc trỏ vào `/root` dù process là non-root.
- Home mount ở chế độ read-only.
- Quota đã đầy hoặc thư mục nằm trên network filesystem.
- User-specific session services chưa được khởi tạo.

Hệ quả: tool có thể không ghi được cache/config dù mọi executable đã có trong `PATH`. **Không giải quyết bằng cách chạy toàn bộ tool dưới root**; hãy cấp đúng storage location và permissions cho identity thực tế.

## 31. Windows: `%TEMP%` và `%TMP%`

Trên Windows, các biến môi trường thường chứa đường dẫn temporary của user/process:

```cmd
echo TEMP=%TEMP%
echo TMP=%TMP%
```

Hai giá trị **không bắt buộc luôn bằng nhau**, và có thể được process launcher hoặc user policy đặt khác. Ứng dụng có thể dùng Windows API hoặc .NET API để chọn temp directory, không nhất thiết tự ghép `%TEMP%`.

**Không suy `C:\Windows\Temp` hoặc `C:\Users\Name\AppData\Local\Temp` là vị trí universal.** Service accounts, CI runners, system processes và Windows versions có thể dùng những directory khác.

Không sửa User/Machine `TEMP` chỉ để một script chạy được; cấu hình process-specific temp nếu tool hỗ trợ, và kiểm tra owner/ACL/free space của đường dẫn đích.

## 32. Windows: `%USERPROFILE%` là user home/profile path theo environment

```cmd
echo USERPROFILE=%USERPROFILE%
echo HOMEDRIVE=%HOMEDRIVE%
echo HOMEPATH=%HOMEPATH%
echo USERNAME=%USERNAME%
```

`USERPROFILE` thường trỏ tới thư mục profile user, nhưng **không chứng minh process đang chạy với security token của account ấy**. Một service có thể có environment hoặc profile-loading rules riêng.

`%HOMEDRIVE%%HOMEPATH%` cũng không chắc giống `%USERPROFILE%` trong mọi cấu hình, đặc biệt với môi trường mạng hoặc policy lịch sử. Khi cần known folder cụ thể, dùng API OS; không ghép chuỗi từ tên account.

## 33. Windows: `%APPDATA%` và `%LOCALAPPDATA%`

Hai thư mục thường thấy trên Windows:

| Biến | Mục đích thông dụng | Điểm cần nhớ |
|---|---|---|
| `APPDATA` | Application data dạng roaming theo profile | Không mặc định thực sự được đồng bộ trong mọi môi trường |
| `LOCALAPPDATA` | Application data dạng local theo profile/máy | Nơi nhiều ứng dụng đặt cache và dữ liệu local |
| `USERPROFILE` | Root profile directory | Không phải thư mục config riêng của tất cả app |
| `TEMP`/`TMP` | Temporary directory | Có thể bị cleanup; không dùng lưu dữ liệu duy nhất |
| `PROGRAMDATA` | Application data chia sẻ cấp máy | Cần ACL/installer/service policy thích hợp |

Tên directory như `Roaming`, `Local` là convention quan trọng nhưng **không thay thế quyết định ứng dụng**: có app giữ user config trong Local, app khác trong Roaming, một số dùng registry, và một số có policy riêng.

## 34. `ProgramData` không phải profile của một người dùng

Trên Windows, `%PROGRAMDATA%` thường là một vị trí dành cho dữ liệu/config shared ở cấp máy. Nhưng:

- Các thư mục con của ứng dụng vẫn cần owner và ACL phù hợp.
- User không mặc định có quyền ghi vào mọi app directory dưới ProgramData.
- Không dùng nơi shared cho secret cá nhân nếu không có kiểm soát.
- Thay đổi dữ liệu cấp máy có thể ảnh hưởng mọi account dùng ứng dụng.

Một installer hoặc service có thể tạo đúng application-specific directory và ACL; script của user bình thường không nên tự ghi đè hệ thống để “chữa lỗi cấu hình”.

## 35. Windows Known Folders đáng tin hơn việc ghép `C:\Users\...`

Windows có API Known Folders để lấy các vị trí như Documents, Roaming AppData, Local AppData và profile. Trên .NET/PowerShell, `Environment.GetFolderPath` cung cấp một số thư mục tương ứng:

```powershell
[Environment]::GetFolderPath('UserProfile')
[Environment]::GetFolderPath('ApplicationData')
[Environment]::GetFolderPath('LocalApplicationData')
[Environment]::GetFolderPath('MyDocuments')
```

Lệnh chỉ **đọc đường dẫn**. Trong một số môi trường headless, path có thể rỗng, bị redirected hoặc không có đủ quyền; không sử dụng kết quả mà bỏ qua validation.

Đặt file mới vào Documents là lựa chọn cần có chủ ý: tài liệu do user chọn khác với cache/config ẩn của chương trình.

## 36. PowerShell: `$HOME`, `$env:USERPROFILE` và `Get-Location`

Trong PowerShell trên Windows:

```powershell
Write-Output "PowerShell HOME: $HOME"
Write-Output "Env USERPROFILE: $env:USERPROFILE"
Write-Output "Current location: $(Get-Location)"
```

`$HOME` là một **automatic variable** của PowerShell dành cho user home theo host/OS; `$env:USERPROFILE` là một environment variable trên Windows. Chúng thường liên hệ nhưng **không là hai API đồng nghĩa trong mọi runtime**.

Trên Linux/macOS PowerShell, `$HOME` thường liên hệ home Unix, còn `$env:USERPROFILE` có thể không tồn tại. Trong code cross-platform, chọn API có nghĩa mong muốn thay vì ép tất cả đường dẫn thành chuỗi Windows.

## 37. PowerShell và `$PSScriptRoot`: thư mục script không phải cwd

Nếu một PowerShell script được thực thi từ directory khác:

```powershell
# Trong file .ps1, $PSScriptRoot là thư mục chứa chính script.
Write-Output "Script directory: $PSScriptRoot"
Write-Output "Current location: $(Get-Location)"
Write-Output "Home: $HOME"
```

`$PSScriptRoot` thường có giá trị rõ trong file script/module; tại phiên tương tác ngoài script, nó có thể rỗng. Không giả định `$PSScriptRoot` là nơi chương trình ghi user config: script source location có thể read-only hoặc shared.

Một app phân phối dưới `Program Files` không nên tạo config cá nhân ngay cạnh executable.

## 38. PowerShell: `[IO.Path]::GetTempPath()`

```powershell
$tempDirectory = [IO.Path]::GetTempPath()
Write-Output "Runtime temp directory: $tempDirectory"
```

API này trả về **đường dẫn tạm mà .NET runtime chọn theo OS, phiên bản và các cấu hình phù hợp**. Nó không khẳng định directory đó luôn writable hay có chỗ trống; ứng dụng vẫn phải xử lý lỗi khi tạo file.

Đừng cố tự diễn giải precedence đầy đủ từ tên `TEMP`/`TMP` trên mọi OS/.NET version. Trên Windows, một số runtime/API có cơ chế chọn temp path đặc thù; trong môi trường Unix, `TMPDIR` thường có vai trò nhưng không phải cam kết cho mọi chương trình.

## 39. PowerShell: tạo file tạm bằng API nhưng phải dọn đúng scope

PowerShell có `New-TemporaryFile` trên các phiên bản phù hợp; nó tạo một file tạm và thường trả object mô tả file đó. Ví dụ chỉ minh họa:

```powershell
# Tạo file tạm; nếu tạo thất bại thì dừng trước khi thử xử lý path:
$file = New-TemporaryFile -ErrorAction Stop
try {
    Set-Content -LiteralPath $file.FullName -Value 'lesson data'
    Get-Content -LiteralPath $file.FullName
}
finally {
    Remove-Item -LiteralPath $file.FullName -ErrorAction SilentlyContinue
}
```

**Lưu ý bảo mật:** cách chọn temp location và quyền file phụ thuộc implementation/OS/ACL. Không dùng `New-TemporaryFile` như bằng chứng rằng file có security policy phù hợp cho một secret; phải kiểm tra permissions và nhu cầu bảo vệ dữ liệu.

`finally` giúp cleanup khi PowerShell xử lý lỗi/exception thông thường, nhưng không chạy sau mọi process termination hoặc power loss. Không tự xóa cả temp directory khi chỉ sở hữu một file.

## 40. `[IO.Path]::GetTempFileName()` và `GetRandomFileName()` khác nhau

.NET có các API dễ nhầm:

- `GetTempFileName()` tạo một file tạm (theo implementation) và trả path.
- `GetRandomFileName()` chỉ tạo **tên ngẫu nhiên dạng chuỗi**, không tự tạo file.
- `GetTempPath()` trả directory path, không tạo file.
- `[Guid]::NewGuid()` tạo identifier, **không phải** API tạo file nguyên tử hay thiết lập ACL.

Dùng tên do GUID tạo rồi `Test-Path` trước khi ghi **không tự loại TOCTOU**. Với dữ liệu nhạy cảm hoặc shared temp, ưu tiên API file create-new, directory private và kiểm soát permissions.

## 41. CMD: không đánh đồng đường dẫn tạm với current directory

```cmd
echo Current directory: %CD%
echo User profile: %USERPROFILE%
echo Temporary: %TEMP%
echo Roaming app data: %APPDATA%
echo Local app data: %LOCALAPPDATA%
```

`%CD%` trong CMD liên quan working directory của phiên; `%TEMP%`, `%APPDATA%`... là environment/config paths. Hai loại này **không tự giống nhau** dù cùng trên ổ `C:`.

Một batch được chạy bởi Task Scheduler có current directory khác lúc chạy trong CMD tương tác. Khi dùng relative path, đặt working directory rõ hoặc dựa trên script path `%~dp0` theo đúng nhu cầu.

## 42. PowerShell `Join-Path` và API path tốt hơn nối string tùy tiện

Khi cần ghép một subdirectory vào một known folder, hãy để path library xử lý dấu phân cách:

```powershell
$configRoot = [Environment]::GetFolderPath('ApplicationData')
if (-not [string]::IsNullOrWhiteSpace($configRoot)) {
    $appConfig = Join-Path -Path $configRoot -ChildPath 'ExampleCli'
    Write-Output "Candidate config folder: $appConfig"
}
```

Ví dụ chỉ tính path, không tạo thư mục. `Join-Path` làm rõ ý nghĩa đường dẫn trên các PowerShell providers; trong .NET có `[IO.Path]::Combine(...)` cho filesystem paths.

**Không dùng phép cộng text** `$root + '\\file'` rồi tin rằng nó xử lý mọi trường hợp double separators, Unix paths, relative paths, UNC shares hoặc root path. Khi thao tác thật, ưu tiên `-LiteralPath` để tránh wildcard với tên file có `[` và `]`.

## 43. PowerShell: tạo directory config chỉ khi được phép

Một ứng dụng có thể cần tạo app-specific subdirectory. Mẫu minh họa cho **một thư mục do ứng dụng sở hữu**, không tự thực hiện trong bài lab:

```powershell
# $base = [Environment]::GetFolderPath('ApplicationData')
# if ([string]::IsNullOrWhiteSpace($base)) { throw 'No AppData folder.' }
# $appDirectory = Join-Path $base 'ExampleCli'
# New-Item -ItemType Directory -Path $appDirectory -Force
```

`-Force` **không nên được hiểu như bỏ qua mọi quyền filesystem**, cũng không đảm bảo chống các thủ thuật symlink/reparse point. Với dữ liệu nhạy cảm, cần kiểm tra quyền owner/ACL và chống race theo API thích hợp.

Không tạo directory tên giống app trong một vị trí shared chỉ từ input tùy ý của user; dùng app identifier cố định đã validate.

## 44. Quoting: đường dẫn có space và ký tự đặc biệt

Trên Bash:

```bash
config_file="$HOME/.config/My Tool/settings.conf"
printf 'Path: <%s>\n' "$config_file"

# Chỉ minh họa thao tác khi file đã được kiểm chứng:
# cat -- "$config_file"
```

Trên PowerShell:

```powershell
$configFile = Join-Path $HOME 'My Tool/settings.conf'
Write-Output $configFile

# Chỉ minh họa khi đã xác minh path:
# Get-Content -LiteralPath $configFile
```

Trên CMD/batch:

```bat
@echo off
setlocal
set "CONFIG_FILE=%APPDATA%\My Tool\settings.conf"
echo "%CONFIG_FILE%"
endlocal
```

**Quote giữ ranh giới đối số ở shell**, nhưng không tự xác minh owner/path hoặc dừng mọi parser lồng nhau. Khi giá trị chứa dấu quote do input chưa tin cậy, CMD có nhiều quy tắc parse phức tạp; tránh xây command text bằng cách ghép strings.

## 45. Filename là dữ liệu; tránh coi nó như lệnh

Tên file có thể chứa dấu cách, dấu nháy, wildcard, newline, dấu gạch ngang đầu tên hoặc ký tự Unicode. Khi dùng CLI:

- Bash: quote biến path; dùng `--` cho công cụ hỗ trợ để kết thúc options.
- PowerShell: dùng `-LiteralPath` với cmdlets hỗ trợ.
- CMD: dùng quote cho paths đã được validate; không chuyển dữ liệu lạ qua `CALL`/`cmd /c` nếu không cần.
- Native executable: kiểm thử argv riêng theo shell/OS/phiên bản.

**Đừng đọc một filename từ temp directory rồi đưa nguyên vào `eval`, `Invoke-Expression` hay shell command text.** Đây là ranh giới dữ liệu có thể dẫn đến command injection.

## 46. Path traversal khi ghép đường dẫn bên dưới thư mục ứng dụng

Một ứng dụng định ghi vào:

```text
<safe-app-dir>/<user-supplied-name>
```

Nếu `user-supplied-name` chứa `..`, đường dẫn tuyệt đối, symlink hoặc Windows reparse point, phép ghép chuỗi đơn giản có thể thoát khỏi thư mục dự kiến.

Để bảo vệ một vùng dữ liệu:

1. Chỉ chấp nhận tên relative và định dạng hợp lệ theo business contract.
2. Từ chối đường dẫn tuyệt đối và những thành phần `..` nguy hiểm.
3. Canonicalize/resolve path theo API OS cần thiết, nhưng nhớ thao tác resolve rồi dùng về sau vẫn có thể gặp race.
4. Kiểm soát owner, symlinks/reparse points, permission và file creation mode.
5. Dùng filesystem APIs phù hợp cho sandbox path/dir handles khi cần chống TOCTOU mạnh.

**Không coi một chuỗi bắt đầu bằng `$HOME/app` là bằng chứng không thể thoát khỏi app directory.**

## 47. Dung lượng, quota, inode và tính sẵn sàng của thư mục

Một temp directory có thể tồn tại và writable nhưng vẫn không cho phép ghi dữ liệu vì:

- Dung lượng không đủ hoặc filesystem full.
- Hết inode trên một số filesystem Unix.
- User/group quota.
- Read-only remount hoặc mount bị unmount.
- Resource limits của container/job.
- Chậm/tạm mất network filesystem.

```bash
# Chỉ đọc, có thể không có trên mọi Unix tối giản:
df -h /tmp
df -i /tmp
```

`df -i` không portable trên mọi hệ; kiểm tra OS triển khai. **Không tạo file lớn để “test dung lượng” trên shared server**. Ứng dụng phải xử lý write errors, không chỉ kiểm tra directory tồn tại ở đầu chương trình.

## 48. `sudo` và việc `HOME`/`PATH` bị reset

Trên Unix có `sudo`, môi trường của process đích có thể được lọc theo policy `sudoers`, trong đó có `env_reset` hoặc `secure_path`.

```bash
# Chỉ tham khảo nếu được tổ chức ủy quyền, không chạy trong bài lab:
# sudo -u service_user /usr/bin/id
# sudo -iu service_user
```

Sự khác nhau giữa `sudo -u service_user tool` và `sudo -iu service_user` có thể liên quan home, working directory, PATH và shell startup; **không được cam kết giống nhau trên mọi distro/config**.

Không giải quyết tool không tìm thấy config bằng `sudo -E` để giữ **toàn bộ** environment của caller. Điều đó có thể mang secrets, loader variables hoặc đường dẫn executable không tin cậy sang context đặc quyền.

## 49. App chạy dưới user khác có thể tạo file “sai owner”

Một trường hợp phổ biến:

1. User bình thường chạy tool và cần ghi vào `$HOME/.cache/example`.
2. User chạy lại cùng tool bằng `sudo` với environment home/path không như dự định.
3. Tool tạo file root-owned trong một vùng user sẽ dùng sau này.
4. Những lần chạy tiếp theo dưới user bình thường báo `Permission denied`.

Tình huống còn phụ thuộc policy `sudo`; không mặc định mọi `sudo` đều giữ HOME.

**Cách khắc phục:** xác định owner thực, executable và env của mỗi invocation; sửa **đúng những file thuộc app** qua quy trình được phép, rồi đảm bảo những lần chạy sau dùng một identity ổn định. Không chown đệ quy toàn home.

## 50. SSH remote: local home và remote home là hai môi trường

`ssh user@host command` thực thi chương trình trên máy remote dưới account remote, có home, temp, PATH và config files của remote session. Nó không “dùng chung” `HOME` trên laptop chỉ vì tên account giống nhau.

```bash
# Ví dụ cấu trúc không tự kết nối:
# ssh authorized-host 'printf "HOME=%s\n" "$HOME"; pwd'
```

Các biến môi trường forward qua SSH phụ thuộc `SendEnv`, `AcceptEnv` và policy. Không mặc định `XDG_CONFIG_HOME` hoặc `TMPDIR` của client được chuyển sang remote.

Khi xử lý lỗi cấu hình remote, **đọc bằng chứng từ process remote** với giới hạn quyền; không tự đồng bộ toàn bộ config/secret của máy local.

## 51. Cron và systemd: không tự có personal shell startup

Một job cron hoặc systemd service có environment/cwd do launcher cung cấp. Nó có thể thiếu biến XDG hoặc có `HOME` khác user terminal.

```ini
# Minh họa systemd unit, không triển khai:
[Service]
User=example_service
WorkingDirectory=/srv/example
Environment="TMPDIR=/var/tmp"
ExecStart=/usr/local/bin/example-worker
```

`TMPDIR=/var/tmp` trong ví dụ **chỉ là cấu hình mẫu**, không đảm bảo location phù hợp cho security/retention của service thực. `Environment=` không tự xác thực directory đã tồn tại hay writable.

Với systemd, các directive như `StateDirectory=`, `CacheDirectory=`, `LogsDirectory=` và `RuntimeDirectory=` có thể cấp/quản lý directory cho service theo tính năng phiên bản/OS. Đây thường là lựa chọn phù hợp hơn tự viết/chown paths trong script đặc quyền.

## 52. Container: writable layer, tmpfs và volumes có vòng đời khác nhau

Trong container, các nơi chứa dữ liệu có thể là:

| Vị trí | Tính chất điển hình | Rủi ro |
|---|---|---|
| Image filesystem | Thường là base readonly layers | Không phải vùng ghi runtime |
| Writable container layer | Gắn với container instance | Mất dữ liệu khi container bị thay thế |
| Tmpfs/ephemeral volume | Dữ liệu tạm theo vòng đời được cấu hình | Có giới hạn dung lượng; không persistent |
| Bind mount | Dùng directory từ host | UID/GID/permission có thể không khớp |
| Managed/persistent volume | Vùng lưu bền theo hợp đồng hạ tầng | Cần backup, quota, access policy |

Một biến `HOME=/home/app` không bảo đảm `/home/app` tồn tại trong image hoặc có quyền ghi. UID non-root của container có thể không có entry passwd hay user session.

Không xóa shared mounted volume chỉ để “reset temp”. Hãy xác định **volume nào ephemeral và volume nào persistent** trong deployment.

## 53. Kubernetes và serverless: môi trường có thể bị tạo lại

Kubernetes Pods, CI runners và serverless functions có thể dùng container filesystem tạm hoặc volumes theo hợp đồng triển khai. File được tạo trong một instance không được bảo đảm xuất hiện trong instance khác.

- Dữ liệu cần giữ qua restart phải có storage/service thích hợp.
- Temporary scratch nên nằm trong vùng được cấp và cleanup khi hoàn thành.
- Config có thể được mount/read-only qua mechanism hạ tầng.
- Secrets có thể được cung cấp qua secret store hoặc volume có policy riêng.
- Home có thể rỗng, read-only hoặc khác UID mong muốn.

Trong Kubernetes, `emptyDir` có vòng đời gắn với Pod và có thể được cung cấp bằng disk hoặc memory theo config; **không đồng nghĩa persistent volume**.

## 54. CI pipeline: HOME/TEMP/cache có thể được runner quản lý

Trong CI:

- Workspace checkout là nơi source/project artifacts.
- User home của runner phục vụ config và cache của tool.
- Temporary directory có vòng đời job.
- Shared cache/action cache có thể được tái sử dụng qua jobs theo key/policy.
- Artifact upload là thao tác **riêng**, không tự xảy ra vì file tồn tại trong temp.
- Secrets có thể được inject vào environment, nhưng không nên in trong logs.

**Không đoán đường dẫn** `/home/runner` hoặc `C:\hostedtoolcache` mà không kiểm chứng runner thực tế và tài liệu provider. Với kết quả build cần lưu, dùng artifact mechanism được CI hỗ trợ, không trông đợi temp directory sống qua job.

## 55. Concurrent jobs: tên file tạm và cache cần tránh xung đột

Hai process chạy cùng tool có thể:

- Ghi vào cùng một path cố định `/tmp/result.json`.
- Tranh chấp một cache lock.
- Tạo config file đồng thời.
- Dọn directory của nhau nếu script cleanup dùng pattern rộng.
- Cập nhật state không nguyên tử.

Giải pháp theo mục đích:

1. Temporary: **private directory/file tạo nguyên tử** per invocation.
2. Cache: tool-supported locking/atomic update hoặc partition theo job/version nếu cần.
3. State/data: transactional write hoặc locking theo hợp đồng.
4. Cleanup: xóa **chỉ những file thuộc job** và biết owner/retention.
5. Logs: phân biệt job ID, timestamp UTC, tránh ghi đè.

**PID hoặc timestamp đơn lẻ không bảo đảm uniqueness và không chống symlink attacks.** Dùng primitive tạo file an toàn của OS/runtime.

## 56. Thực hành A — quan sát home, cwd và temp trên Bash

Chạy trong Bash trên Unix/Linux/macOS có các tiện ích thông dụng:

```bash
printf 'HOME=<%s>\n' "${HOME-}"
printf 'PWD variable=<%s>\n' "${PWD-}"
printf 'Physical cwd='
pwd -P

printf 'TMPDIR=<%s>\n' "${TMPDIR-}"
printf 'XDG_CONFIG_HOME=<%s>\n' "${XDG_CONFIG_HOME-}"
printf 'XDG_CACHE_HOME=<%s>\n' "${XDG_CACHE_HOME-}"
```

**Quan sát:** ba giá trị `HOME`, `PWD` và `TMPDIR` có nhất thiết giống nhau không? Nếu `TMPDIR` unset, có thể khẳng định mọi executable luôn dùng `/tmp` không? **Không**; mỗi tool/runtime có thể có default riêng.

Bài chỉ in biến cần thiết; tránh in toàn bộ `env` nếu environment chứa credentials. Không chạy `cd` hoặc sửa biến của phiên hiện tại.

## 57. Thực hành B — tách XDG config, cache, data và state

```bash
printf 'Config candidate: %s\n' "${XDG_CONFIG_HOME:-$HOME/.config}"
printf 'Cache candidate:  %s\n' "${XDG_CACHE_HOME:-$HOME/.cache}"
printf 'Data candidate:   %s\n' "${XDG_DATA_HOME:-$HOME/.local/share}"
printf 'State candidate:  %s\n' "${XDG_STATE_HOME:-$HOME/.local/state}"
```

**Kỳ vọng:** nhận bốn candidate paths. **Không coi các đường dẫn được in là proof directories tồn tại hoặc giá trị XDG tương đối được chấp nhận**. Lệnh Bash dùng fallback dễ hiểu, còn app tuân XDG có trách nhiệm bỏ qua relative paths không hợp lệ.

Bài tập: với một app quản lý tokens, database, downloaded cache và socket tạm, mỗi loại nên nằm ở khu vực nào? Với token phải ưu tiên credential storage được bảo vệ, không chỉ chọn một thư mục có tên “config”.

## 58. Thực hành C — quan sát ảnh hưởng của biến môi trường chỉ trong child

```bash
printf 'Parent TMPDIR=<%s>\n' "${TMPDIR-}"

TMPDIR=/tmp sh -c '
  printf "Child TMPDIR=<%s>\n" "${TMPDIR-}"
'

printf 'Parent TMPDIR after=<%s>\n' "${TMPDIR-}"
```

**Kỳ vọng:** child hiển thị `/tmp`, còn parent giữ nguyên giá trị trước đó. Đây là ví dụ tách **environment scope** khỏi các thay đổi User/Machine/System environment.

Nếu OS không có `/tmp`, đây chỉ là minh họa chuỗi biến; không có thao tác ghi file nên không cần thư mục ấy tồn tại.

## 59. Thực hành D — tạo thư mục tạm duy nhất và tự cleanup

Bài Bash chạy trên Unix có `mktemp -d`, `rmdir` và `rm`:

```bash
(
  set -e
  umask 077

  base="${TMPDIR:-/tmp}"
  [ -d "$base" ] || { printf 'Temp base not found\n' >&2; exit 1; }

  job_dir="$(mktemp -d "$base/lesson-lab.XXXXXXXX")" || exit 1
  finish() {
    rm -f -- "$job_dir/note.txt"
    rmdir -- "$job_dir"
  }
  trap finish EXIT

  printf 'temporary demonstration\n' > "$job_dir/note.txt"
  printf 'File content: '
  cat -- "$job_dir/note.txt"
)
```

**Kỳ vọng:** in một dòng dữ liệu, không giữ directory lab khi script hoàn tất bình thường. Chỉ xóa **note.txt** và directory do lab tạo, không xóa toàn bộ `TMPDIR`. Không chạy nếu base dir nằm trên một vị trí không tin cậy theo chính sách môi trường.

Kiểm tra tư duy: điều gì xảy ra nếu có thêm một file khác trong `job_dir`? `rmdir` không thể xóa directory còn nội dung; như vậy bài tránh hành vi xóa đệ quy các file không thuộc script.

## 60. Thực hành E — Windows CMD phân biệt TEMP, APPDATA và cwd

Trong **CMD trên Windows**:

```cmd
echo Current dir: %CD%
echo Profile: %USERPROFILE%
echo TEMP: %TEMP%
echo TMP: %TMP%
echo APPDATA: %APPDATA%
echo LOCALAPPDATA: %LOCALAPPDATA%
echo PROGRAMDATA: %PROGRAMDATA%
```

**Câu hỏi:** biến nào là current directory, biến nào thường phục vụ cấu hình/ứng dụng theo user và biến nào là dữ liệu shared toàn máy? Vì sao `APPDATA` không phải đường dẫn lưu temporary mặc định của mọi program?

Chỉ đọc biến, không sửa registry. Nếu chia sẻ output hỗ trợ kỹ thuật, cần xem xét che các đường dẫn nhạy cảm.

## 61. Thực hành F — PowerShell đọc thư mục đã được hệ điều hành cung cấp

```powershell
Write-Output "Current location: $(Get-Location)"
Write-Output "PowerShell home: $HOME"
Write-Output "Runtime temp: $([IO.Path]::GetTempPath())"

Write-Output "User profile: $([Environment]::GetFolderPath('UserProfile'))"
Write-Output "AppData: $([Environment]::GetFolderPath('ApplicationData'))"
Write-Output "LocalAppData: $([Environment]::GetFolderPath('LocalApplicationData'))"
```

**Kỳ vọng:** các đường dẫn có thể khác theo OS/account. `GetFolderPath` có thể trả trống trong một số host, vì vậy script production phải kiểm tra kết quả chứ không ghép tiếp vô điều kiện.

Với PowerShell chạy trên Unix, các Known Folders liên quan Windows có thể được map/không hỗ trợ theo runtime. Thực hành này giúp phát hiện chính khả năng đó, không buộc output giống Windows.

## 62. Thực hành G — PowerShell tạo rồi xóa một file temporary do mình sở hữu

```powershell
$file = New-TemporaryFile -ErrorAction Stop
try {
    Set-Content -LiteralPath $file.FullName -Value 'one temporary value'
    Get-Content -LiteralPath $file.FullName
}
finally {
    if ($null -ne $file) {
        Remove-Item -LiteralPath $file.FullName -ErrorAction SilentlyContinue
    }
}
```

**Kỳ vọng:** hiển thị một giá trị rồi dọn file được tạo. Bài có thao tác ghi/xóa **một file tạm riêng**, không đụng cấu hình hay dữ liệu user khác.

Lưu ý encoding của `Set-Content` khác theo Windows PowerShell 5.1/PowerShell 7+; khi xử lý dữ liệu thật, chỉ định encoding cần thiết và kiểm thử. `finally` không chạy sau `SIGKILL` hoặc máy mất nguồn; vẫn cần retention/cleanup policy.

## 63. Thực hành H — so sánh path join với string concat

```powershell
$base = [Environment]::GetFolderPath('UserProfile')

if ([string]::IsNullOrWhiteSpace($base)) {
    Write-Output 'UserProfile folder unavailable in this host.'
}
else {
    $candidate = Join-Path -Path $base -ChildPath 'ExampleTool'
    Write-Output "Candidate directory: $candidate"
}
```

Ví dụ chỉ tính path, không tạo directory. Hãy thay `'ExampleTool'` bằng một tên con cố định khác **trong bộ nhớ**, tránh tên có thành phần `..` hoặc input chưa validate.

Giải thích vì sao `Join-Path` và `[IO.Path]::Combine` có chủ đích hơn việc nối chuỗi với một dấu backslash cố định.

## 64. Thực hành I — kiểm tra một thư mục tồn tại không đồng nghĩa writable

```bash
# Không tạo file; chỉ quan sát directory nếu có:
if [ -d "$HOME/.config" ]; then
  printf 'Config directory exists\n'
else
  printf 'No .config directory at this path\n'
fi

ls -ld "$HOME/.config" 2>/dev/null || :
```

`-d` chỉ nói path thuộc directory theo cơ chế kiểm tra hiện tại, không bảo đảm ghi thành công hoặc path ổn định. `ls -ld` in metadata; cần xét owner, ACL, filesystem mount và quota.

Khi làm việc với app không đáng tin hoặc directory do user khác kiểm soát, kiểm tra rồi dùng sau vẫn có thể bị race; cần API tạo/mở file phù hợp.

## 65. Tình huống 1 — CLI chạy trong terminal, nhưng CI báo thiếu file config

**Bối cảnh:** CLI tìm config trong `$HOME/.config/example-cli` ở laptop. Trong CI, job chạy dưới account khác và checkout project tại `/workspace/project`.

Những bước kiểm tra hợp lý:

1. Đọc **user/UID và home** của process trong CI, không suy từ laptop.
2. Ghi nhận working directory và executable version.
3. Kiểm tra tool có hỗ trợ `XDG_CONFIG_HOME` và có nhận biến trong CI không.
4. Kiểm tra config ở **project-local** hoặc trong custom config path.
5. Xác minh file có tồn tại trong job không; một file ở laptop **không tự đồng bộ vào CI**.
6. Kiểm tra config có chứa secret cần inject qua secret manager, không commit bừa.
7. Dùng flags/config deployment được tool hỗ trợ, không đặt global HOME giả.

**Sai lầm cần tránh:** copy toàn bộ `~/.config` cá nhân vào CI, vì có thể lộ secrets hoặc phụ thuộc file cấu hình không ổn định.

## 66. Tình huống 2 — cache hoặc config bị tạo dưới quyền root

**Bối cảnh:** sau một lần chạy công cụ bằng `sudo`, user bình thường không thể update cache trong home.

Các câu hỏi:

- Lần chạy đặc quyền thực dùng UID nào?
- `HOME` khi chạy `sudo` trỏ đâu theo policy?
- File nào thuộc app bị root sở hữu, file nào đúng là system config?
- Có một service khác vẫn sử dụng những file đó không?
- App có hỗ trợ rootless execution hoặc thư mục cache override rõ ràng không?

**Cách xử lý có kiểm soát:** sửa quyền **đúng những file thuộc ứng dụng** theo authorization và backup plan, bảo đảm invocation tiếp theo dùng đúng identity. Không cấp writable cho `~/.config` của mọi user hay `chmod -R 777`.

## 67. Tình huống 3 — một export quan trọng bị lưu trong temp

**Bối cảnh:** job tạo một file dữ liệu duy nhất trong `$TMPDIR`, in path cho công đoạn sau dùng, rồi job/container hoàn thành. Công đoạn sau báo file không tồn tại.

Phân tích: temporary storage có vòng đời giới hạn, còn container/CI workspace có thể được dọn. Nếu kết quả là artifact nghiệp vụ:

- Viết bản hoàn chỉnh và kiểm tra trước khi công bố.
- Chuyển nó sang artifact store/volume bền vững trong khi job còn sống.
- Đặt metadata/checksum/retention policy.
- Báo lỗi nếu upload/copy thất bại, không chỉ in path.
- Dùng temp **chỉ** làm vùng trung gian trong một invocation hoặc transaction.

**Không chữa** bằng cách tắt toàn bộ cleanup của máy chung hoặc ghi dữ liệu vào home của account khác.

## 68. Tình huống 4 — Windows Task Scheduler ghi file vào vị trí khó tìm

Một PowerShell script chạy từ terminal ghi vào `.\output.json`, nhưng Task Scheduler ghi ở directory không mong đợi.

Nguyên nhân: dấu `.` giải quyết theo working directory của process/provider, **không mặc nhiên là thư mục `.ps1`** hoặc user profile.

Hướng xử lý:

- Khi output thuộc script deployment, xác định `$PSScriptRoot`, nhưng tránh ghi cạnh script nếu read-only.
- Khi output là user data, dùng Known Folder phù hợp hoặc đường dẫn do user cấu hình.
- Khi output thuộc service, dùng service-specific storage directory có ACL đúng.
- Chọn absolute destination path và thiết lập working directory của task nếu hợp lý.
- Kiểm tra account và profile của task, không chỉ user ở desktop.

**Đừng bật quyền admin cho cả task chỉ vì chưa xác định được nơi file đang được ghi.**

## 69. Ma trận chẩn đoán thư mục và môi trường công cụ

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/xử lý |
|---|---|---|
| `HOME` khác kết quả `pwd` | Home và working directory là hai trạng thái khác | Quan sát cả hai, xác định mục đích |
| `TMPDIR` trống nhưng tool vẫn có temp | Runtime có default khác | Hỏi chính tool/API về temp path |
| Tool ghi vào `/tmp` dù có `TMPDIR` | Không hỗ trợ biến hoặc biến không được truyền | Kiểm tra process launcher và tool docs |
| File temp bị ghi đè khi chạy song song | Tên cố định, không atomic create | Dùng `mktemp`/API create-new/private dir |
| File temp trỏ sang file lạ | Symlink/race ở shared directory | Kiểm tra ownership, dùng primitive an toàn |
| Không xóa được temp file | Permission/handle còn mở/process khác dùng | Xác định owner và lifecycle |
| `trap` không cleanup sau crash | `SIGKILL`/power loss bỏ qua trap | Dùng retention/periodic cleanup policy |
| Temp disk full | Quota, inode hoặc storage limit | Đo filesystem và job size |
| `XDG_CONFIG_HOME` không có tác dụng | Tool không tuân XDG hoặc path relative | Kiểm tra support và absolute path |
| `XDG_RUNTIME_DIR` unset trong container | Không có user-session manager | Chọn thiết kế runtime directory phù hợp |
| `~/.cache` bị xóa làm tool tải lại | Cache có thể tái tạo | Đánh giá performance/caching policy |
| Xóa `~/.config` làm mất settings | Nhầm config với cache | Restore backup, phân loại data |
| Config sai khi chuyển cwd | Project-local config override | Xác minh directory và precedence |
| User không sửa được config | File thuộc root/ACL sai | Kiểm tra owner và sửa đúng scope có phép |
| App tìm data trong home nhưng home readonly | Service/container policy | Cấu hình volume/storage writable riêng |
| `$HOME/Documents` không tồn tại | User folder được localized/redirected | Dùng API/xdg-user-dirs nếu có |
| Windows `%APPDATA%` khác `%LOCALAPPDATA%` | Roaming vs Local conventions | Chọn location theo tool contract |
| `%TEMP%` khác `%TMP%` | Launcher/policy đặt khác | Dùng API mà runtime dùng |
| `GetTempPath()` không như `TEMP` | Runtime/API precedence khác | Query đúng runtime, không đoán |
| `%USERPROFILE%` trỏ sai account | Environment khác token/process identity | Kiểm tra account và launcher |
| `$HOME` khác `$env:USERPROFILE` | OS/PowerShell contexts khác | Chọn đúng API cho mục đích |
| `$PSScriptRoot` rỗng tại prompt | Không chạy trong script file | Dùng đường dẫn explicit ở prompt |
| `-Path` xử lý `[` như wildcard | PowerShell wildcard semantics | Dùng `-LiteralPath` nếu phù hợp |
| Windows path có space làm lệnh lỗi | Thiếu quote/argument boundaries | Quote và kiểm tra argv |
| File có tên bắt đầu bằng `-` bị coi là flag | CLI option parsing | Dùng `--` khi tool hỗ trợ |
| Tool ở CI có config khác | HOME/cwd/version/secret khác | Ghi metadata cần thiết, không dump env |
| Container restart mất file | Writable layer/ephemeral storage | Dùng persistent volume/artifact store |
| Kubernetes `emptyDir` không còn | Pod lifecycle | Đừng lưu data bền ở emptyDir |
| `sudo` làm cache root-owned | Identity và HOME/config policy khác | Kiểm tra trước khi đổi ownership |
| Log “permission denied” dù directory tồn tại | ACL, symlink, quota hoặc mount | Kiểm tra đường dẫn thật + policy |
| Batch PowerShell script cùng tên nhưng path khác | Shell cwd/quoting semantics | Absolute path và tool invocation rõ |
| Secret nằm trong cache/log | Chọn sai storage và retention | Secret manager, ACL và rotation |
| Cleanup xóa file project | Path ghép sai hoặc `rm -rf` quá rộng | Chỉ xóa directory do invocation tạo |
| Giờ log khác giữa CI/local | Locale/TZ khác, không phải directory | Ghi UTC timestamp, tách locale khỏi path |
| Tool query config location không tương thích | Phiên bản/OS của tool khác | Kiểm tra tool version và manual |

**Quy trình chẩn đoán:** xác định **process và identity** → đọc **HOME/TEMP/XDG/Known Folder** đúng runtime → ghi nhận **working directory** → xác định **tool config precedence** → kiểm tra **filesystem, ACL, mount, quota** → kiểm tra **vòng đời và cleanup** → chỉ sau đó mới sửa cấu hình.

## 70. Checklist khi viết scripts dùng thư mục tạm và cấu hình

1. **Phân loại mục đích file**: temporary, cache, config, state, runtime hoặc dữ liệu bền.
2. **Không dùng temp cho dữ liệu duy nhất** cần giữ sau job.
3. **Không coi HOME là working directory** hoặc script directory.
4. **Không hardcode path một user cụ thể** như `/home/alice`/`C:\Users\Alice`.
5. **Tra thư mục bằng API hoặc convention được tool hỗ trợ**, không đoán.
6. **Nếu dùng XDG, đòi absolute paths theo spec**, không dùng relative values vô điều kiện.
7. **Phân biệt XDG_CONFIG_HOME, DATA_HOME, CACHE_HOME và STATE_HOME**.
8. **Không dùng XDG_RUNTIME_DIR cho state bền vững**.
9. **Không tạo giả runtime directory bằng một path /tmp không kiểm tra owner/mode**.
10. **Dùng `mktemp`/atomic create primitives** để tránh tên temp cố định.
11. **Tạo private workspace** khi có nhiều temporary files.
12. **Hạn chế permissions** và kiểm tra ACL/owner đối với dữ liệu nhạy cảm.
13. **Quote mọi đường dẫn** có thể chứa spaces, glob hoặc metacharacters.
14. **Dùng `-LiteralPath` trong PowerShell** khi muốn filename literal.
15. **Không dùng eval/Invoke-Expression để mở rộng user paths**.
16. **Không cho input arbitrary path traversal** ra ngoài storage root dự kiến.
17. **Tách path logic khỏi việc thực thi command text** trên CMD/Unix.
18. **Kiểm tra directory có tồn tại và usable**, không chỉ env variable được đặt.
19. **Xử lý lỗi disk full/quota/inode**, không giả định ghi file luôn thành công.
20. **Thiết kế cleanup trong finally/trap**, nhưng không giả định chạy sau `SIGKILL`.
21. **Cleanup chỉ đúng file/directory thuộc invocation**, không xóa đệ quy vô hạn định.
22. **Không tự dọn cache shared** khi process khác vẫn hoạt động.
23. **Coi cache là dữ liệu có thể tái tạo**, nhưng vẫn đánh giá privacy.
24. **Không đặt secrets vào cache/temp tùy tiện**.
25. **Không log toàn bộ environment hoặc config** khi debug.
26. **Xác minh tool-specific config precedence**, đừng suy từ XDG một cách máy móc.
27. **Ghi nhận tool version** và khác biệt runtime/OS khi tái lập lỗi.
28. **Kiểm tra thư mục tool cache riêng**, không xóa toàn bộ `$HOME/.cache`.
29. **Dùng known folders trên Windows**, không ghép `C:\Users\...`.
30. **Phân biệt APPDATA và LOCALAPPDATA**, chọn đúng hợp đồng ứng dụng.
31. **Dùng `GetTempPath()` hoặc API temp tương ứng** khi viết ứng dụng .NET.
32. **Phân biệt PowerShell `$HOME`, `$env:USERPROFILE` và `$PSScriptRoot`**.
33. **Không mặc định `TEMP` và `TMP` luôn bằng nhau**.
34. **Không cho process service ghi cạnh binary** trong Program Files.
35. **Không dùng sudo -E để ép giữ toàn environment** chỉ nhằm tìm config.
36. **Kiểm tra identity/user home và owner file** nếu ứng dụng từng chạy bằng root.
37. **Trong CI/container, tách ephemeral storage khỏi persistent artifacts**.
38. **Trong systemd, ưu tiên service-managed state/cache/runtime dirs** khi phù hợp.
39. **Phân biệt build outputs, cache và publish artifacts**.
40. **Tránh file temp có tên dự đoán được trong shared directories**.
41. **Kiểm thử chạy song song** để phát hiện collisions/locking.
42. **Kiểm thử filenames có space, Unicode, dấu ngoặc và leading dash**.
43. **Thiết kế backup và retention** cho dữ liệu/state cần giữ.
44. **Không coi một path do environment cung cấp là trusted** nếu launcher chưa validate.
45. **Đặt các đường dẫn override có scope hẹp**, không sửa toàn máy cho một job.

## 71. Câu hỏi tự kiểm tra

1. Một file temporary khác cache ở đặc tính vòng đời nào?
2. Một config file có nên bị xóa cùng policy dọn cache không?
3. Khi nào một file thuộc persistent data thay vì state hoặc runtime?
4. `HOME` và working directory có nhất thiết trùng nhau không?
5. Vì sao `TMPDIR=/some/path` không chứng minh directory writable?
6. Tại sao đặt tên cố định `/tmp/result.json` có thể nguy hiểm khi chạy song song?
7. TOCTOU trong tạo file tạm là gì?
8. `mktemp -d` giải quyết vấn đề gì?
9. `umask 077` giúp gì trong một script tạo temporary files?
10. `trap cleanup EXIT` có chạy sau `SIGKILL` hoặc power loss không?
11. Sticky bit ở shared temp directory có thay file ACL không?
12. Vì sao xóa file thông thường không bảo đảm secure erasure trên mọi storage?
13. `XDG_CONFIG_HOME` thường dùng để lưu loại dữ liệu nào?
14. `XDG_DATA_HOME` và `XDG_CACHE_HOME` có thể hoán đổi tùy ý không?
15. `XDG_STATE_HOME` khác `XDG_RUNTIME_DIR` ở vòng đời nào?
16. Nếu `XDG_CONFIG_HOME` là relative path, app tuân XDG spec nên làm gì?
17. Có phải mọi CLI Linux đều hỗ trợ XDG Base Directory Specification không?
18. `XDG_CONFIG_DIRS` dùng dấu phân cách thường gặp nào trên Unix?
19. `xdg-user-dir DOWNLOAD` có giống `XDG_DATA_HOME` không?
20. Vì sao `"~"` trong Bash thường không mở rộng thành home?
21. `eval` có nên được dùng để mở rộng một path string nhập từ user không?
22. Khi một user service không có home, có nên tạo giả `/home/user` mà không có policy không?
23. Vì sao config precedence phải xem tài liệu từng tool?
24. Những điểm khác nhau giữa cache package và build artifacts là gì?
25. `APPDATA` và `LOCALAPPDATA` trên Windows dùng cho hai convention nào?
26. `PROGRAMDATA` có tự writable với mọi user không?
27. Vì sao không hardcode `C:\Users\Name\AppData\Roaming`?
28. `Environment.GetFolderPath('ApplicationData')` và `%APPDATA%` có thể được dùng thế nào?
29. `$HOME` và `$env:USERPROFILE` trong PowerShell có bắt buộc giống nhau không?
30. `$PSScriptRoot` có luôn tồn tại khi bạn gõ ở interactive prompt không?
31. `Get-Location` có luôn là thư mục chứa file script không?
32. `[IO.Path]::GetTempPath()` có tự tạo temporary file không?
33. `[IO.Path]::GetRandomFileName()` có tự mở file an toàn không?
34. `New-TemporaryFile` có làm mọi file nội dung bí mật tự an toàn không?
35. Vì sao phải dùng `-LiteralPath` khi filename có dấu `[` trong PowerShell?
36. Nếu một value từ input chứa `..`, phép nối path có thể gặp rủi ro gì?
37. Vì sao `mkdir` với tên tự ghép PID/timestamp không tự chống race?
38. Vì sao `sudo` có thể làm CLI tạo cache root-owned?
39. Vì sao trong CI, file được tạo ở temp không mặc nhiên trở thành artifact?
40. Tại sao container writable layer không phù hợp cho database quan trọng?
41. Kubernetes `emptyDir` có vòng đời như một persistent volume không?
42. File log trong stdout/stderr có giống state/log storage bền vững không?
43. Tại sao tên path có space cần được quote và leading dash có thể cần `--`?
44. Khi disk đầy nhưng directory vẫn tồn tại, kiểm tra nào là cần thiết?
45. Khi nào một đường dẫn lấy từ environment phải bị coi là input không tin cậy?
46. Vì sao không nên xóa toàn bộ `~/.cache` hoặc `%TEMP%` chỉ để sửa một tool?
47. Có thể coi một app config nằm trong folder bắt đầu bằng `.` là được bảo mật chưa?
48. Cần phân biệt những gì khi một tool chạy được trên laptop nhưng không trên CI?
49. Nếu một runtime không có XDG_RUNTIME_DIR, có phải luôn đặt nó thành `/tmp` là đúng không?
50. Hãy trình bày quy trình chọn và kiểm chứng storage directory cho một job tự động.

**Gợi ý đáp án:** (1) temp chỉ cần theo invocation; cache có thể tái dùng và tái tạo; (2) không; (3) cần giữ, không thể tái tạo hoặc phục vụ data nghiệp vụ; (4) không; (5) environment chỉ là chuỗi; (6) collisions/symlink; (7) khoảng thời gian giữa kiểm tra và dùng; (8) tạo directory không trùng theo primitive an toàn; (9) hạn chế file permissions; (10) không; (11) không; (12) snapshots/SSD/backups có thể giữ dữ liệu; (13) config user; (14) không; (15) state bền qua restart, runtime có vòng đời phiên; (16) bỏ qua giá trị không hợp lệ; (17) không; (18) dấu `:`; (19) không; (20) quoted literal; (21) không; (22) không; (23) precedence do app định nghĩa; (24) cache tái tạo được, artifact là kết quả cần kiểm chứng/phát hành; (25) roaming và local application data; (26) không; (27) user profile có thể được chuyển/hệ khác; (28) tra known folder qua .NET hoặc env có kiểm chứng; (29) không; (30) không; (31) không; (32) không; (33) không; (34) không; (35) `-Path` có wildcard semantics; (36) path traversal; (37) không atomic/unique bảo đảm; (38) identity và HOME/policy khác; (39) cần upload/persist theo provider; (40) dữ liệu có thể mất khi container thay; (41) không; (42) không; (43) giữ argv và tránh nhầm option; (44) quota/inode/mount/space; (45) khi nguồn chưa xác thực hoặc security boundary mới; (46) có thể xóa dữ liệu của process khác; (47) không; (48) identity/env/cwd/tool version/config/permissions/lifecycle; (49) không; (50) phân loại dữ liệu → chọn API/path đúng OS → kiểm tra quyền/owner/quota → thực thi atomic writes → cleanup/retention/backup theo vòng đời.

## 72. Bảng tra cứu nhanh theo hệ điều hành

| Bạn cần gì? | Unix/Bash trên hệ hỗ trợ | Windows CMD | PowerShell/.NET |
|---|---|---|---|
| User home | `$HOME` và account API | `%USERPROFILE%` | `$HOME` hoặc `GetFolderPath('UserProfile')` |
| Current directory | `pwd` / `pwd -P` | `%CD%` | `Get-Location` |
| Temporary directory | `$TMPDIR` hoặc tool-specific default | `%TEMP%`/`%TMP%` | `[IO.Path]::GetTempPath()` |
| Private temporary file | `mktemp` | Dùng công cụ/API tạo file an toàn | `New-TemporaryFile` hoặc File API |
| Private temporary workspace | `mktemp -d` với permissions phù hợp | Windows API/ACL phù hợp | .NET create-directory + policy/validation |
| User config | `XDG_CONFIG_HOME` hoặc app-specific | `%APPDATA%`/app config | `GetFolderPath('ApplicationData')` khi phù hợp |
| User cache | `XDG_CACHE_HOME` nếu app hỗ trợ | Thường LocalAppData/app-specific | KnownFolder/LocalAppData hoặc tool API |
| User data | `XDG_DATA_HOME` nếu app hỗ trợ | `APPDATA`/`LOCALAPPDATA` theo app | KnownFolder/API và app contract |
| Runtime state | `XDG_RUNTIME_DIR` nếu được cung cấp | App-specific temp/runtime location | OS/runtime-specific mechanism |
| Script directory | Theo ngôn ngữ/launcher/shebang | `%~dp0` trong batch | `$PSScriptRoot` trong script |
| Config precedence | Tool-specific | Tool-specific | Tool-specific |
| Kiểm tra quyền | `id`/`ls -ld`/ACL API | ACL/token APIs | `Get-Acl` và OS identity API nếu cần |

**Đây là bảng định hướng, không phải cam kết mỗi tool luôn dùng một đường dẫn.** Một app có thể chỉ hỗ trợ cấu hình được truyền tường minh. Với dịch vụ, đường dẫn state/cache nên do service manager/deployment quản lý hơn là tự đoán theo personal home.

## 73. Tổng kết

**Thư mục tạm, home, config, data, cache, state và runtime là các khái niệm khác nhau** với vòng đời, quyền truy cập và trách nhiệm bảo vệ dữ liệu khác nhau. Biến môi trường `HOME`, `TMPDIR`, `XDG_CONFIG_HOME`, `APPDATA` hoặc `TEMP` là đầu vào hữu ích, nhưng chúng không tự xác nhận directory tồn tại, writable, an toàn hoặc có backup.

Trên Unix, hãy nhận biết conventions XDG, dùng `mktemp` và private workspace cho file tạm, quote đường dẫn, giới hạn permissions và cleanup đúng phạm vi. Trên Windows, dùng Known Folders và API tạo temp file, phân biệt `APPDATA` và `LOCALAPPDATA`. Với Bash, CMD và PowerShell, tách user home khỏi current directory và script location. Trong service, container và CI, xác minh lại identity, working directory, tool configuration và storage lifecycle ngay trong **process thực tế**.

Khi tự động hóa công việc thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nguyên tắc bền vững nhất là **chọn đúng nơi lưu theo mục đích dữ liệu, tạo tệp an toàn, làm rõ thứ tự cấu hình, và không để thao tác dọn dẹp vượt quá tài nguyên mà job sở hữu**. Nhờ đó các scripts giữ được dữ liệu quan trọng, tránh rò rỉ secret và chạy có thể kiểm chứng trên nhiều shell, OS và môi trường triển khai.
