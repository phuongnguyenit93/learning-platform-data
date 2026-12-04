# Chạy với tập biến tối thiểu để phát hiện phụ thuộc ngầm

> **Chương:** Tự động hóa  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — vận hành shell, PATH, quoting, environment, luồng I/O, mã thoát, Bash và PowerShell để tự động hóa an toàn, dễ kiểm chứng.  
> **Mục tiêu thực hành:** Tạo một môi trường tiến trình có **tập biến được khai báo tường minh**, chạy thử ứng dụng/CLI trong môi trường đó, quan sát lỗi do thiếu biến rồi xác định những phụ thuộc môi trường từng bị che khuất khi chạy trong terminal phát triển.

## 1. Học xong bài này, bạn làm được gì?

1. Phân biệt **shell variable**, **exported environment variable**, **environment của process con** và cấu hình được lưu trong file/OS.
2. Giải thích vì sao script chạy trên máy cá nhân nhưng thất bại khi chạy CI, cron, scheduler, container hoặc service.
3. Dùng `env -i` để kiểm thử với environment gần rỗng, thay vì sửa/xóa environment của phiên shell hiện tại.
4. Xây dựng **allowlist** những biến cần thiết: tìm chương trình, thư mục nhà/tạm, locale, timezone, user identity, đường dẫn cấu hình hoặc chứng chỉ khi thực sự cần.
5. Phân biệt phụ thuộc ngầm **bắt buộc**, **tùy chọn**, **chỉ dùng khi khởi động**, **phụ thuộc runtime** và **dữ liệu nhạy cảm**.
6. Tạo test đối chứng A/B: chạy bình thường và chạy với environment tối thiểu; bổ sung từng biến để chứng minh nguyên nhân.
7. Hiểu giới hạn của `env -i`: nó không làm sạch file system, working directory, command arguments, quyền, mạng, service manager hay OS defaults.
8. Kiểm soát quoting, PATH, shell startup, exit status, stdout/stderr, timeout và việc truyền biến vào process con.
9. Viết test tương đương bằng Python `subprocess.run(env=...)` và trên Windows PowerShell qua process environment của một **child mới**.
10. Đưa ra báo cáo cấu hình có khả năng tái hiện mà **không in lộ token/mật khẩu** hoặc phá môi trường làm việc.

**Điều kiện tiên quyết:** Biết `export`, `PATH`, `command -v`, shell quoting, `stdin/stdout/stderr`, exit code, và sự khác nhau giữa process cha/con. Các đoạn `sh` áp dụng cho môi trường Unix/POSIX; `env -i` là cách dùng phổ biến trên GNU/BSD, không phải mọi chương trình tên `env` đều có cùng option. Những ví dụ Windows được ghi rõ phạm vi.

## 2. Vấn đề: một script “tự chạy được” có thể đang nhờ rất nhiều cấu hình ẩn

Giả sử một script chỉ chứa:

~~~sh
#!/bin/sh
set -eu
some-tool --input ./data.txt
~~~

Kết quả thực tế có thể phụ thuộc vào nhiều yếu tố không được thể hiện trong file:

- `PATH` đang chứa thư mục cài `some-tool`, hoặc một wrapper/alias khác.
- `HOME` chỉ vào nơi có cấu hình mặc định, ví dụ `~/.config`.
- `LANG`/`LC_ALL` làm thay đổi cách tool xử lý ký tự, sort hoặc format.
- `TZ` điều khiển cách một thư viện biểu diễn thời gian địa phương.
- `HTTP_PROXY`/`HTTPS_PROXY` khiến request đi qua proxy nội bộ.
- `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE` trỏ tới CA bổ sung.
- `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS` hoặc `VIRTUAL_ENV` ảnh hưởng runtime/launcher.
- Một token trong environment cho phép tool xác thực mà script không nói đến.
- Current working directory, quyền truy cập, filesystem và chương trình đã cài sẵn làm kết quả khác nhau dù environment không đổi.

Vì vậy **“script đã chạy thành công” không chứng minh script có đủ cấu hình tường minh**. Cần thử bằng một môi trường kiểm soát được để xác định phụ thuộc thật sự.

### 2.1. Mô hình truyền cấu hình qua các tầng

~~~text
Terminal / IDE / scheduler / CI runner
           |
           | environment + argv + cwd
           v
       shell / launcher
           |
           | inherited or replaced environment
           v
          tool
           |
           +--> may start other child processes
           |
           +--> may read configs, certificates, home directory,
                locale, PATH, filesystem and remote services
~~~

Một biến có thể được dùng trực tiếp bởi tool, shell wrapper, thư viện runtime, hoặc một process con sâu hơn. Khi điều tra, phải xác định **ai thực sự đọc biến** và **đọc vào thời điểm nào**.

### 2.2. Phát hiện phụ thuộc ngầm không đồng nghĩa xóa hết biến

Mục tiêu không phải làm mọi chương trình chạy được trong environment hoàn toàn rỗng. Nhiều chương trình cần một số biến lành mạnh để vận hành. Mục tiêu là chuyển từ:

~~~text
“Chạy được vì máy tôi đã có sẵn cấu hình nào đó”
                   ↓
“Chạy được với chính xác tập input đã được công bố, kiểm soát và kiểm thử”
~~~

**Nguyên tắc:** Bắt đầu với tập biến nhỏ, bổ sung **có lý do**, và đặt những giá trị được duyệt ngay tại **ranh giới tạo process con**.

## 3. Phân biệt ba loại đầu vào: shell state, environment và hệ thống bên ngoài

| Loại | Ví dụ | `env -i` ảnh hưởng trực tiếp? |
|---|---|---|
| Biến local của shell hiện tại | `local_name=one` chưa export | Child thường không nhận từ đầu, trừ cơ chế shell riêng. |
| Exported environment | `export APP_STAGE=test` | **Có**, nếu child được gọi qua `env -i`. |
| Working directory | `pwd`, file tương đối | **Không** đổi working directory. |
| Command arguments | `--config path` | **Không** xóa argv. |
| Quyền user/group | User đang chạy process | **Không** thay UID/GID hay ACL. |
| Nội dung file/config | `./app.yml`, `/etc/...` | **Không** xóa hoặc cô lập file. |
| Executable đã cài | `/usr/bin/sh`, package dependencies | **Không** gỡ chương trình. |
| OS / network / service | DNS, firewall, socket, kernel | **Không** tạo sandbox hoặc cô lập mạng. |
| Environment của child sâu hơn | Child A tạo child B | B nhận environment do A/launcher của B chọn. |

Trên Unix, process environment thường là tập chuỗi tên–giá trị được truyền khi tạo process. Parent có thể truyền **bản environment riêng** cho child; khi child sửa environment của nó, biến ở parent không tự đổi. Trên Windows cũng có khái niệm **environment block** của process, với quy tắc tên biến và API riêng.

### 3.1. env -i không biến OS thành môi trường vô danh

Một child chạy dưới environment rỗng vẫn có process ID, user permissions, working directory, file descriptors, current umask, executable/library paths và file config theo cách hệ thống cung cấp. Vì vậy nói “hermetic hoàn toàn” chỉ từ `env -i` là **không chính xác**.

### 3.2. Một chương trình có thể tự tạo lại vài biến

Một số shell tự đặt `PWD`, `SHLVL`, `_` hoặc giá trị nội bộ khi khởi động. Vì vậy đừng giả định rằng output của `env` **bên trong một shell con** nhất thiết có 0 dòng chỉ vì parent đã gọi `env -i`. Điều cần kiểm tra là những **biến mục tiêu** đã được loại bỏ hay chưa.

### 3.3. Phụ thuộc được phát hiện là một giả thuyết cần xác minh

Nếu tool chỉ thất bại khi xóa `HOME`, có thể là:

1. Tool thật sự bắt buộc có `HOME` để xác định đường dẫn.
2. Tool đang đọc credential/config **nằm dưới HOME**, chứ không phụ thuộc bản thân tên biến.
3. Tool chỉ gặp một **bug fallback** khi HOME thiếu.
4. Một wrapper hoặc package manager cần HOME, còn chương trình chính không cần.

Phải làm test thay đổi một yếu tố và xem stack trace/exit code có kiểm soát; không kết luận quá sớm.

## 4. POSIX shell: chạy một command bằng env -i

### 4.1. Lần chạy đầu tiên: loại bỏ environment kế thừa

Trên một máy Unix có `/usr/bin/env` và `/bin/sh`:

~~~sh
/usr/bin/env -i /bin/sh -c '
    printf "demo=%s\n" "${LP_AUTO_DEMO_2026-unset}"
'
~~~

Output dự kiến:

~~~text
demo=unset
~~~

Lệnh này tạo **process con** có environment rỗng rồi khởi chạy shell con. Không chạy `unset` trên shell hiện tại; sau khi child kết thúc, biến của terminal cha không bị thay đổi.

**Tính di động:** Trên các Unix khác, `env` có thể nằm ở đường dẫn khác. Trước khi áp dụng ví dụ, có thể kiểm tra `command -v env` và `command -v sh`. Trên Windows CMD/PowerShell không có `/bin/sh` nếu chưa cài một môi trường POSIX.

### 4.2. Cấp lại những biến cần thiết theo allowlist

~~~sh
/usr/bin/env -i \
    PATH='/usr/bin:/bin' \
    LC_ALL=C \
    LP_AUTO_DEMO_2026='explicit-value' \
    /bin/sh -c '
        printf "demo=%s\n" "$LP_AUTO_DEMO_2026"
        printf "locale=%s\n" "$LC_ALL"
        command -v printf
    '
~~~

Output điển hình:

~~~text
demo=explicit-value
locale=C
printf
~~~

`printf` thường là shell builtin nên `command -v printf` có thể trả `printf` thay vì một absolute path. Đừng suy từ đó rằng PATH không có hiệu lực: `PATH` vẫn dùng cho **các external executables**.

### 4.3. Trình tự quan trọng: env -i chỉ áp dụng cho command được gọi

Trong:

~~~sh
export LP_AUTO_DEMO_2026='parent-value'
/usr/bin/env -i PATH='/usr/bin:/bin' /bin/sh -c \
    'printf "%s\n" "${LP_AUTO_DEMO_2026-unset}"'
printf 'parent=%s\n' "$LP_AUTO_DEMO_2026"
~~~

Child báo `unset`, còn parent vẫn có `parent-value`. Ví dụ có `export` sẽ **đặt biến demo trong shell gọi**; nếu không muốn chạm shell tương tác, hãy dùng subshell:

~~~sh
(
    LP_AUTO_DEMO_2026='parent-value'
    export LP_AUTO_DEMO_2026
    /usr/bin/env -i PATH='/usr/bin:/bin' /bin/sh -c \
        'printf "child=%s\n" "${LP_AUTO_DEMO_2026-unset}"'
    printf 'subshell=%s\n' "$LP_AUTO_DEMO_2026"
)
~~~

**Kết quả:**

~~~text
child=unset
subshell=parent-value
~~~

`(...)` cô lập thay đổi environment của phần test khỏi shell cha; tuy nhiên nó không cô lập filesystem, network hoặc tài khoản người dùng.

### 4.4. Dùng command tuyệt đối giúp test không phụ thuộc PATH tùy tiện

`/bin/sh` và `/usr/bin/env` trong ví dụ có absolute path. Nếu dùng:

~~~sh
env -i sh -c 'printf "hello\n"'
~~~

thì việc tìm `env` do shell cha xử lý, còn việc tìm `sh` do cơ chế exec/launcher thực hiện với environment mới hoặc đường tìm mặc định của implementation. Không dùng ví dụ thiếu `PATH` làm bảo chứng rằng mọi môi trường sẽ tìm đúng executable.

### 4.5. Không cần xóa các biến khỏi terminal thật

Không làm:

~~~sh
# KHÔNG chạy trong terminal làm việc chính:
# unset PATH HOME TMPDIR
# export PATH=''
~~~

Những thao tác đó có thể làm terminal, công cụ cài đặt hoặc script khôi phục hoạt động bất thường. Test bằng **child environment riêng** cho phép đóng phạm vi rủi ro.

## 5. Chọn biến tối thiểu: chia nhóm bắt buộc, điều kiện và cần loại bỏ

Không có tập environment “chuẩn duy nhất” cho mọi tool. Một chương trình chạy bằng absolute path và không truy cập home/network có thể cần rất ít biến; toolchain dùng package manager/SSH có thể cần thêm nhiều.

| Nhóm | Ví dụ | Quy tắc đưa vào allowlist |
|---|---|---|
| Command lookup | `PATH` | Đặt đường tìm **cụ thể, đã kiểm soát** nếu còn gọi executable bằng tên. |
| Thư mục người dùng | `HOME`, `USERPROFILE` | Chỉ cấp khi cần config/cache và chọn thư mục được phép. |
| Temporary files | `TMPDIR`, `TMP`, `TEMP` | Đặt theo contract của runtime và thư mục có quyền ghi. |
| Locale | `LANG`, `LC_ALL`, `LC_CTYPE` | Chọn locale có trên máy; `C` hữu ích cho byte/ASCII, không tương đương UTF-8. |
| Timezone | `TZ` | Chọn theo hợp đồng khi cần output thời gian xác định; không thay tất cả clock APIs. |
| Chứng chỉ TLS | `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` | Chỉ cấp nếu thư viện/network stack thực sự đọc và nguồn tin cậy. |
| Proxy | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | Cấp có chủ đích, tránh âm thầm đi qua proxy khác. |
| Runtime options | `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS` | **Mặc định không truyền** từ máy phát triển nếu không được duyệt. |
| Credentials/agents | `AWS_*`, `SSH_AUTH_SOCK`, `GITHUB_TOKEN` | Không chuyển sang child không cần; dùng secret mechanisms phù hợp. |
| XDG directories | `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `XDG_RUNTIME_DIR` | Cấp khi app dùng và đường dẫn có semantics/quyền phù hợp. |
| OS/platform | `SystemRoot`, `WINDIR`, `ComSpec`, `PATHEXT` | Trên Windows có thể cần giữ các biến nhất định để tạo process/chạy tooling. |

### 5.1. “Tối thiểu” nghĩa là vừa đủ cho một workflow đã chọn

Ví dụ hai allowlist hợp lý:

~~~text
A — Kiểm thử parser ASCII, không mạng:
    PATH=/usr/bin:/bin
    LC_ALL=C

B — Tool xuất báo cáo có config và thời gian:
    PATH=toolchain-path
    HOME=isolated-home
    TMPDIR=isolated-temp
    LANG=valid-UTF8-locale
    TZ=UTC
~~~

Đây là **minh họa**, không phải danh sách bắt buộc của mọi OS. Trong workflow B, thư mục `isolated-home` và `isolated-temp` phải được **tạo sẵn có kiểm soát** nếu tool cần chúng; `env -i` tự nó không tạo thư mục.

### 5.2. Cho phép một biến là một quyết định thiết kế

Với mỗi biến, trả lời:

1. Process nào đọc?
2. Nó cần **giá trị** hay chỉ cần **biến tồn tại**?
3. Khi thiếu, nó báo lỗi hay tự fallback?
4. Giá trị có phụ thuộc OS/container/user hay không?
5. Có chứa secret hoặc đường dẫn nội bộ cần bảo vệ?
6. Biến được đọc ở startup hay khi thực hiện tác vụ?
7. Có phương án truyền explicit CLI flag/config file rõ ràng hơn không?

Không giữ một biến chỉ vì “có nó thì chạy”, nếu thực tế nó che việc gọi nhầm công cụ hoặc truy cập credential không đúng.

## 6. Quy trình A/B để tìm phụ thuộc ngầm một cách có bằng chứng

### 6.1. Chuẩn bị một ca kiểm thử xác định

Chọn một tác vụ **read-only hoặc không có side effects nguy hiểm**, với input cố định và hậu điều kiện đo được. Ví dụ: command đọc một file dữ liệu mẫu, tạo checksum của input giả hoặc in một báo cáo nhỏ. Tránh dùng lệnh gửi email, triển khai, thanh toán hoặc xóa dữ liệu để thử A/B.

### 6.2. Các bước điều tra

~~~text
1. Xác định executable và argv thật
2. Ghi nhận working directory, runtime version, OS và input test
3. Chạy baseline với môi trường bình thường, kiểm tra exit + output
4. Chạy cùng command bằng allowlist tối thiểu
5. So sánh exit code, stderr đã lọc và hậu điều kiện
6. Nếu thất bại, bổ sung đúng một nhóm biến/đầu vào mỗi lần
7. Thu hẹp đến biến/giá trị thật sự cần thiết
8. Tài liệu hóa quyết định và chạy regression test
~~~

### 6.3. Một biến có thể thay đổi hành vi chứ không chỉ quyết định thành công

Giả sử hai lần chạy đều exit 0 nhưng:

- Một lần dùng timezone local, lần kia dùng UTC.
- Một lần sort theo locale, lần kia sort byte.
- Một lần dùng proxy/credential từ environment, lần kia truy cập trực tiếp.
- Một lần đọc config dưới HOME, lần kia dùng default.
- Một lần gọi tool từ `PATH` của developer, lần kia gọi bản của CI.

**Chỉ so exit code là thiếu.** Nên so **kết quả có ý nghĩa**: schema, checksum/output đã loại bỏ giá trị biến thiên, tool version, file được truy cập, remote endpoint hoặc test assertions.

### 6.4. Bổ sung biến từng nhóm, rồi từng tên

Ví dụ gặp lỗi “cannot locate config”:

~~~text
Minimal baseline: FAIL
 + PATH only:      FAIL
 + HOME only:      PASS
 + HOME=temp-home: FAIL
 + HOME=real-home: PASS
~~~

Kết luận hợp lý ở bước này: tool có thể phụ thuộc **nội dung nằm trong real HOME**, không chỉ cần HOME tồn tại. Đừng biến kết quả thành “bắt buộc truyền HOME thật” trước khi xác định chính xác file/credential đang được đọc.

### 6.5. A/B cần phân biệt nguyên nhân từ environment và file system

Nếu chỉ thay `HOME` nhưng file config dưới HOME cũng thay, bạn đã gián tiếp thay **đường dẫn tới filesystem data**. Muốn thật sự thử riêng biến, chuẩn bị test-home với nội dung kiểm soát hoặc cho tool một `--config` trỏ tới file thử; không đọc/sao chép secret từ HOME thật.

## 7. Chỉ loại bỏ một biến: env -u và unset trong subshell

### 7.1. Chạy một thử nghiệm riêng biệt

Trên các GNU/BSD implementation có hỗ trợ `env -u NAME`:

~~~sh
env -u LP_AUTO_DEMO_2026 /bin/sh -c \
    'printf "value=%s\n" "${LP_AUTO_DEMO_2026-unset}"'
~~~

`env -u` là tính năng phổ biến nhưng **không được bảo đảm trên mọi env implementation**. Kiểm tra manual của hệ đích; có thể thay thế bằng **subshell**:

~~~sh
(
    unset LP_AUTO_DEMO_2026
    /bin/sh -c 'printf "value=%s\n" "${LP_AUTO_DEMO_2026-unset}"'
)
~~~

Đoạn này loại bỏ tên biến trong environment của child mà không sửa shell cha. Tuy nhiên **mọi biến khác vẫn có thể được thừa hưởng**; đây là test riêng một biến, không phải allowlist đầy đủ.

### 7.2. Biến rỗng khác với biến không tồn tại

~~~sh
(
    LP_AUTO_DEMO_2026=''
    export LP_AUTO_DEMO_2026
    /bin/sh -c '
        if [ "${LP_AUTO_DEMO_2026+x}" = x ]; then
            printf "present (possibly empty)\n"
        else
            printf "missing\n"
        fi
    '
)
~~~

Trong POSIX shell, `${NAME+x}` kiểm tra **biến có được đặt không**; cú pháp `${NAME:-fallback}` lại chọn fallback khi biến thiếu **hoặc rỗng**. Đối với application, một giá trị empty có thể hợp lệ hoặc phải bị reject; cần định nghĩa contract.

### 7.3. Command-scoped assignment khác với biến persistent

~~~sh
LP_AUTO_DEMO_2026='one-command' \
    /bin/sh -c 'printf "%s\n" "$LP_AUTO_DEMO_2026"'
~~~

Biến được cấp cho invocation đó, không tự ghi vào profile hoặc cấu hình global. Đừng suy nó sẽ tồn tại ở CI step/process tiếp theo.

### 7.4. Biến từ parent có thể lọt lại qua phép mở rộng

~~~sh
/usr/bin/env -i PATH="$PATH" \
    /bin/sh -c 'printf "PATH was copied intentionally\n"'
~~~

`$PATH` được **shell cha mở rộng trước khi chạy env**, nên dòng này cố ý chuyển nguyên PATH cũ vào child. Tương tự, `HOME="$HOME"` hoặc `TOKEN="$TOKEN"` không phải biến đã được loại bỏ. Muốn test độc lập với cấu hình developer, chọn giá trị đã duyệt thay vì copy mù quáng.

## 8. PATH và command lookup là nguồn phụ thuộc ngầm thường gặp

### 8.1. Hai PATH có thể chọn hai executables khác nhau

~~~text
Developer: /home/dev/.local/bin:/opt/tool/bin:/usr/bin:/bin
CI:        /usr/bin:/bin
~~~

Chạy cùng tên `some-tool` có thể thành công ở một nơi, thất bại ở nơi kia; hoặc chọn các phiên bản khác nhau. Đừng chỉ ghi “tool hiện diện”; ghi **executable thật** và phiên bản.

### 8.2. Kiểm tra command resolution

~~~sh
command -v sh
command -v env
command -v sort
~~~

Trong Bash:

~~~bash
type -a sh
type -a sort
~~~

`type -a` là tính năng Bash, không phải mọi POSIX sh đều có. Kết quả trong shell tương tác **không chứng minh** command resolution của shell child với PATH khác.

### 8.3. Kiểm tra ngay bên trong môi trường tối thiểu

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c '
        printf "sort-path="
        command -v sort
        printf "sh-path="
        command -v sh
    '
~~~

Đường dẫn trả về phụ thuộc hệ thống, chẳng hạn `/usr/bin/sort` và `/usr/bin/sh`. Nếu một công cụ không ở PATH allowlist, command báo missing; đó là bằng chứng về toolchain cần công bố, **không phải lý do copy toàn bộ PATH từ máy cá nhân**.

### 8.4. Shell builtin không chứng minh PATH đúng

`cd`, `printf` và `export` thường là shell builtins. `command -v printf` có thể chỉ in `printf`. Hãy kiểm tra executable **bên ngoài** cụ thể, ví dụ `sort`:

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' /bin/sh -c '
    if command -v sort >/dev/null 2>&1; then
        printf "sort available\n"
    else
        printf "sort missing\n" >&2
        exit 127
    fi
'
~~~

Trong ví dụ, `exit 127` là mã do test tự đặt; không phải mọi ứng dụng có contract exit code giống nhau.

### 8.5. Alias, function, wrapper và cached lookup

Lệnh trong interactive shell có thể là alias/function, hoặc shell đã cache path. Một `/bin/sh -c` mới không nhất thiết đọc shell startup files hay thừa hưởng shell function. Một script wrapper cũng có thể thay PATH trước khi gọi tool thật. Khi viết báo cáo phải ghi **executable, argv, working directory, launcher và environment của process đích**, không chỉ command text.

## 9. HOME, TMPDIR và XDG: biến chỉ đường tới dữ liệu ngoài environment

### 9.1. Thiếu HOME có thể bộc lộ phụ thuộc vào dotfiles

Một CLI có thể lấy `$HOME/.config/tool/config`, hoặc hỏi OS/user database để tìm home directory. Khi `HOME` bị loại bỏ mà ứng dụng thất bại, cần biết ứng dụng muốn **biến HOME**, muốn **thư mục có quyền ghi**, hay muốn **file cấu hình trong HOME thật**.

Nếu app chỉ chạy khi cấp `HOME` thật, đó có thể là dấu hiệu nó đang dùng credential/cache dotfiles không được khai báo. Một test đáng tin cậy nên dùng **home fixture riêng**, chứa đúng các file được phép.

### 9.2. Cấp một test-home mới, không dùng HOME thật

Ví dụ trên Unix có `mktemp`:

~~~sh
(
    set -eu
    test_home=$(mktemp -d)
    trap 'test -n "$test_home" && rm -r "$test_home"' EXIT

    /usr/bin/env -i HOME="$test_home" PATH='/usr/bin:/bin' \
        LC_ALL=C /bin/sh -c '
            printf "home-configured=%s\n" "${HOME+x}"
            if [ -d "$HOME" ]; then printf "directory-exists=yes\n"; fi
        '
)
~~~

Kết quả:

~~~text
home-configured=x
directory-exists=yes
~~~

`mktemp -d` không phải tiện ích được bảo đảm trên mọi hệ POSIX; trên hệ khác dùng API tạo thư mục tạm an toàn của nền tảng. Cleanup chỉ được áp dụng cho **path duy nhất do lab vừa tạo**. Nếu bạn đang chạy trên máy chia sẻ/production, kiểm tra `mktemp` và đường dẫn trước khi xóa; không bao giờ làm `rm -rf "$HOME"` để “dọn test”.

### 9.3. TMPDIR, TEMP và TMP không hoàn toàn đồng nghĩa

`TMPDIR` thường ảnh hưởng một số tiện ích Unix, trong khi `TMP`/`TEMP` phổ biến trên Windows và các runtime khác. Có tool bỏ qua cả ba và dùng đường mặc định. Khi thêm vào allowlist phải kiểm tra:

- Thư mục tạm có **tồn tại và writable** không?
- Dung lượng/quota còn đủ không?
- Có yêu cầu **private permissions** cho file nhạy cảm không?
- Đường dẫn có tương thích runtime, container mount và sandbox không?
- Tool có cố tái sử dụng cached files từ lần chạy trước không?

### 9.4. XDG_CONFIG_HOME và XDG_RUNTIME_DIR có ý nghĩa khác nhau

`XDG_CONFIG_HOME` thường chọn nơi lưu cấu hình, `XDG_CACHE_HOME` chọn cache, còn `XDG_RUNTIME_DIR` trong môi trường desktop Linux thường do user session cung cấp với yêu cầu ownership/permission/lifetime riêng. Không lấy một thư mục ngẫu nhiên làm `XDG_RUNTIME_DIR` chỉ để “tắt báo lỗi” của các ứng dụng cần session sockets.

### 9.5. Bỏ HOME không cô lập filesystem

`env -i` không ngăn app mở `/etc/tool.conf`, file trong current directory hoặc user database. Nếu mục tiêu là **tránh đọc file ngoài**, cần thêm test fixture, filesystem sandbox, container hoặc quyền process phù hợp. Không nói một environment tối thiểu đã tạo ra sandbox bảo mật.

## 10. Locale, timezone và encoding: có thể làm output khác mà vẫn exit 0

### 10.1. Chọn locale phù hợp với loại dữ liệu

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c 'printf "locale=%s\n" "$LC_ALL"'
~~~

`C` locale thường tồn tại và giúp nhiều tiện ích POSIX xử lý dữ liệu ASCII/byte nhất quán. Nhưng nó thường **không phải UTF-8 locale**: nếu ứng dụng xử lý tiếng Việt/Unicode, phải chọn encoding/locale phù hợp và kiểm tra có sẵn trên môi trường đích.

~~~sh
locale -a
locale charmap
~~~

Các tên `C.UTF-8` hay `en_US.UTF-8` **không được bảo đảm có mặt** trong mọi container/image. Không tự thêm tên locale không tồn tại vào allowlist rồi bỏ qua warning.

### 10.2. TZ tạo quy tắc timezone, không làm thời gian đứng yên

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' TZ=UTC LC_ALL=C \
    /bin/sh -c 'date'
~~~

Nếu tiện ích và OS tôn trọng `TZ`, output được trình bày theo UTC. Tuy nhiên nó không thay clock thực, không đóng băng timestamp và không kiểm soát mọi API thời gian. Muốn test hoàn toàn deterministic cần đưa thời điểm cố định vào ứng dụng hoặc dùng clock injection.

### 10.3. Khác biệt được phép và lỗi do môi trường

Giả sử hai lượt test đều exit 0:

~~~text
Normal:  04/12/2026 10:00
Minimal: 2026-12-04T03:00:00Z
~~~

Đây là minh họa về cách **cùng một thời điểm** có thể hiển thị khác theo timezone/locale; không phải output của lệnh cụ thể. Test phải định nghĩa cần so giá trị thời gian nào, định dạng nào và có được phép thay đổi hay không.

### 10.4. Đặt biến trước khi runtime khởi động

Một số runtime đọc locale/timezone/encoding khi start hoặc khi tạo stream. Sửa environment sau khi process chạy không bảo đảm mọi subsystem tự reload. Trong test tối thiểu, đặt biến **ngay lúc tạo process con**, không đặt lại trong chính chương trình sau khi thư viện đã init.

## 11. Shell startup files và biến cấu hình interpreter

### 11.1. Một shell mới không nhất thiết đọc profile của bạn

Shell login, interactive và non-interactive có quy tắc đọc startup files khác nhau. Ví dụ:

| Loại shell | Thường có gì? | Cạm bẫy |
|---|---|---|
| Interactive Bash | Aliases, functions, shell options, user profile/rc | Script có thể phụ thuộc alias không tồn tại trong CI. |
| Non-interactive Bash | Chạy script/`-c`, có cơ chế `BASH_ENV` riêng | `BASH_ENV` có thể tự nạp file ảnh hưởng script. |
| POSIX sh | Quy tắc khởi động phụ thuộc mode/implementation | Không suy giống Bash. |
| PowerShell interactive | Có thể load profile | Automation với `-NoProfile` có môi trường lệnh khác. |
| Scheduler/service | Có thể không thông qua login shell | PATH/HOME/locale khác terminal. |

### 11.2. BASH_ENV là một environment dependency thật

Với một số cách chạy Bash non-interactive, Bash có thể đọc file do `BASH_ENV` trỏ tới. `bash --noprofile --norc` được dùng để bỏ một số profile/rc paths, nhưng **không có nghĩa mọi biến khởi tạo non-interactive đều bị bỏ qua**. Dùng `env -i` giúp loại `BASH_ENV` khỏi inherited environment nếu bạn không đưa nó lại vào allowlist.

### 11.3. Không source profile chỉ để lệnh chạy được

Nếu script chỉ thành công sau:

~~~sh
# Ví dụ cách làm cần xem xét kỹ:
# . "$HOME/.profile"
~~~

thì script đang lấy rất nhiều state không được kiểm soát, có thể bao gồm PATH, proxy, credentials và side effects. Thay vào đó, tìm đúng biến/cấu hình cần thiết, tạo nó ở launcher/CI config và chạy lại với environment tối thiểu.

### 11.4. Non-interactive mode là một phần của test

Với Bash installed, ví dụ:

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/bash --noprofile --norc -c \
    'printf "non-interactive-bash\n"'
~~~

`/bin/bash` không được bảo đảm tồn tại trên mọi Unix (macOS thường có, image tối giản có thể không). Nếu workflow sản xuất yêu cầu Bash, xác định đường executable/phiên bản đúng trước khi chạy; đừng thay `/bin/sh` tùy tiện rồi dùng những cú pháp chỉ Bash mới hiểu.

## 12. Secret, proxy và runtime flags: phụ thuộc ẩn nguy hiểm hơn lỗi PATH

### 12.1. Biến bí mật thường đi theo process con ngoài ý muốn

Token cloud, SSH agent socket, package registry credentials và database URLs có thể được truyền cho mọi child nếu launcher cho kế thừa nguyên environment. Một lệnh kiểm thử không cần cloud access **không nên có token** trong environment của nó.

Đừng thực hiện:

~~~sh
# KHÔNG dùng với environment thật có secret:
# env | sort
# printenv
# set
~~~

Những lệnh trên có thể làm lộ giá trị trong terminal recording, CI log hoặc ticket. Nếu cần kiểm kê, chỉ xuất **tên biến được duyệt**, không in giá trị.

### 12.2. Các biến có thể thay đổi hành vi mà code không nói đến

| Nhóm | Ví dụ | Tác động có thể |
|---|---|---|
| Credentials | `AWS_PROFILE`, `AWS_ACCESS_KEY_ID`, `GITHUB_TOKEN` | Authentication hoặc lựa chọn tài khoản. |
| Proxy | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | Đường truy cập mạng. |
| Certificate paths | `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` | Trust store/CA behavior ở thư viện hỗ trợ. |
| Interpreter lookup | `PYTHONPATH`, `PYTHONHOME`, `NODE_PATH` | Module/package resolution. |
| Runtime flags | `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` | Runtime initialization hoặc launcher options. |
| Dynamic loader | `LD_PRELOAD`, `LD_LIBRARY_PATH` | Library loading trên một số Unix/Linux. |
| Build/exec context | `VIRTUAL_ENV`, `CONDA_PREFIX` | Toolchain/cấu hình được wrapper lựa chọn. |

Các biến trên có semantics khác theo OS, runtime và version; `env -i` loại environment inherited **không đồng nghĩa xử lý mọi vấn đề injection hoặc privilege boundary**. Vẫn phải xác minh executable và trust boundary.

### 12.3. Báo cáo source mà không lộ giá trị

Ví dụ báo cáo:

~~~text
toolchain: configured and validated
HOME source: isolated test directory
proxy: intentionally absent
credentials: intentionally absent
runtime option injection: intentionally absent
locale: C
result: PASS
~~~

Đối với secret thật, báo cáo `present/missing` có thể đã tiết lộ thông tin trong một số ngữ cảnh; cân nhắc ẩn cả sự hiện diện nếu không cần. Không đặt literal token vào file bài tập, command arguments hoặc logs.

### 12.4. Minimal environment không phải security sandbox

Một command không có `AWS_ACCESS_KEY_ID` vẫn có thể truy cập instance role, metadata service, file credentials, socket agent, cloud workload identity hoặc network nếu OS/runner cấp. Cần phân quyền và isolation ở tầng thích hợp; môi trường tối thiểu chỉ là **một bước** của thử nghiệm phụ thuộc và giảm bề mặt truyền biến.

## 13. Windows và PowerShell: môi trường của process con, không phải của cửa sổ terminal

### 13.1. Những khác biệt cần hiểu

Trên Windows, environment của process có những đặc điểm riêng:

- Tên biến thường được tra cứu theo quy tắc **không phân biệt hoa/thường**, khác với Unix thông thường.
- `Path` thường dùng dấu `;` phân tách thư mục, còn `PATHEXT` ảnh hưởng cách một số command processors tìm executable theo extension.
- `SystemRoot`/`WINDIR` và những biến nền tảng khác có thể cần cho chương trình/Windows API. Xóa sạch mọi thứ không nhất thiết tạo môi trường dùng được.
- `$env:NAME` thay environment của **PowerShell process hiện tại**; nó không tự trở thành biến persistent trong User/Machine settings.
- Windows PowerShell 5.1 và PowerShell 7 có khả năng/option `Start-Process` khác nhau theo phiên bản.

Không dùng `setx` hoặc sửa Registry User/Machine để làm thí nghiệm minimal environment. Những thay đổi persistent có thể ảnh hưởng phiên khác và rất khó hoàn tác đúng.

### 13.2. Không thử bằng cách xóa biến ngay trong phiên PowerShell

Tránh:

~~~powershell
# KHÔNG chạy trong phiên đang làm việc:
# Remove-Item Env:\PATH
# Remove-Item Env:\SystemRoot
# $env:TEMP = ''
~~~

PowerShell script block `& { ... }` **không tự rollback những thay đổi ở Env: provider** khi thoát block. Nếu cần thử, hãy tạo một **child process** được cấp environment riêng.

### 13.3. .NET ProcessStartInfo cấp environment riêng cho child

Đây là ví dụ **Windows-only**, dùng `cmd.exe` từ đường dẫn `ComSpec` có sẵn, không sửa environment của PowerShell cha:

~~~powershell
& {
    $cmdExe = $env:ComSpec
    if (-not $cmdExe -or -not (Test-Path -LiteralPath $cmdExe)) {
        throw 'cmd.exe path is unavailable in ComSpec'
    }

    foreach ($includeDemo in @($false, $true)) {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $cmdExe
        $psi.Arguments = '/d /c "if defined LP_AUTO_DEMO_2026 (echo present) else (echo missing)"'
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $false

        $psi.EnvironmentVariables.Clear()
        if ($env:SystemRoot) {
            $psi.EnvironmentVariables['SystemRoot'] = $env:SystemRoot
        }
        if ($env:WINDIR) {
            $psi.EnvironmentVariables['WINDIR'] = $env:WINDIR
        }
        if ($includeDemo) {
            $psi.EnvironmentVariables['LP_AUTO_DEMO_2026'] = 'test-value'
        }

        $child = [System.Diagnostics.Process]::Start($psi)
        try {
            $output = $child.StandardOutput.ReadToEnd().Trim()
            $child.WaitForExit()
            Write-Output ("include={0}; result={1}; exit={2}" -f
                $includeDemo, $output, $child.ExitCode)
        }
        finally {
            $child.Dispose()
        }
    }
}
~~~

Kết quả dự kiến trên Windows thông thường:

~~~text
include=False; result=missing; exit=0
include=True; result=present; exit=0
~~~

`SystemRoot`/`WINDIR` được cấp lại vì đây là phép thử trên Windows, không phải hai biến đã được chứng minh không cần thiết. `ComSpec` chỉ được dùng ở parent để xác định executable, và không bị tự động cấp lại cho child. Dòng CMD chỉ in trạng thái **present/missing**, không in giá trị.

**Giới hạn của lab:** Kết quả phụ thuộc Windows configuration và chính `cmd.exe`. Vì child chỉ in một dòng rất ngắn và `stderr` không bị redirect thành pipe, `ReadToEnd()` tuần tự ở đây là đủ cho demo; **không sao chép thứ tự đọc này** sang một tool có hai pipe stdout/stderr và output không biết trước kích thước.

### 13.4. Start-Process có tính năng khác nhau giữa phiên bản

Một số bản PowerShell hiện đại cung cấp cách override environment trực tiếp khi start process; kiểm tra `Get-Help Start-Process -Full` của phiên bản đang dùng trước khi áp dụng. Tùy chọn `-UseNewEnvironment` trên Windows **không đồng nghĩa** “một environment hoàn toàn rỗng”: nó có thể sử dụng những machine-scope defaults. Để xác minh chính xác một allowlist, API tạo process có dictionary environment rõ ràng là cách biểu đạt tốt.

### 13.5. Windows CMD setlocal có ích nhưng không phải env -i

Trong CMD batch:

~~~bat
@echo off
setlocal
set "LP_AUTO_DEMO_2026=temporary"
echo %LP_AUTO_DEMO_2026%
endlocal
~~~

`setlocal` tạo scope cho thay đổi environment trong batch rồi khôi phục khi kết thúc, nhưng nó **không làm sạch toàn bộ inherited environment**. Nếu muốn kiểm tra phụ thuộc ngầm, phải xây environment block riêng cho child hoặc dùng môi trường test khác đã kiểm soát.

## 14. Python subprocess.run(env=...): thay toàn bộ inherited environment

### 14.1. Phân biệt env=None và env=dict

Trong Python:

~~~python
import subprocess

# env=None: thường kế thừa process environment hiện tại.
# env={"KEY": "VALUE"}: cung cấp mapping riêng cho child.
~~~

`env=None` là khác với `env={}`: dict rỗng là **yêu cầu cung cấp môi trường không chứa những key đã kế thừa**, trong chừng mực OS/runtime cho phép. Một số OS có biến/pseudo-environment đặc biệt hoặc yêu cầu hệ thống; nếu một child không khởi động, kiểm tra các điều kiện nền tảng thay vì kết luận API sai.

### 14.2. Mẫu Python A/B an toàn không dùng shell=True

~~~python
import os
import subprocess
import sys

code = (
    "import os; "
    "print('value=' + os.environ.get('LP_AUTO_DEMO_2026', 'missing'))"
)

minimal = {}
if os.name == "nt":
    # Một số Windows tools cần OS paths; giữ đúng biến được duyệt.
    for name in ("SystemRoot", "WINDIR"):
        if name in os.environ:
            minimal[name] = os.environ[name]
else:
    minimal["PATH"] = "/usr/bin:/bin"
    minimal["LC_ALL"] = "C"

for include in (False, True):
    child_env = minimal.copy()
    if include:
        child_env["LP_AUTO_DEMO_2026"] = "from-child-allowlist"

    result = subprocess.run(
        [sys.executable, "-c", code],
        env=child_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("include:", include)
    print("stdout:", result.stdout.strip())
    print("exit:", result.returncode)
~~~

Kết quả dự kiến:

~~~text
include: False
stdout: value=missing
exit: 0
include: True
stdout: value=from-child-allowlist
exit: 0
~~~

Child được gọi bằng `sys.executable` thay vì tìm `python` trên PATH, nên ví dụ kiểm tra **tập biến** chứ không vô tình kiểm tra một executable khác. `capture_output=True` chỉ hợp lý vì child in một dòng nhỏ; với output không giới hạn phải chọn streaming và giới hạn bộ nhớ.

### 14.3. Không nhầm Python startup flags với normal env data

`PYTHONPATH`, `PYTHONHOME`, `PYTHONUTF8` và `PYTHONIOENCODING` có thể ảnh hưởng interpreter startup. Nếu thử Python với `env={}` rồi import một package cài riêng thất bại, cần xem **venv, packaging, site paths, executable** và import setup; đừng tự ghép lại toàn bộ developer environment.

### 14.4. Environment của process cháu

Nếu Python child A lại dùng `subprocess.Popen` khởi tạo child B mà không truyền `env` riêng, B thường nhận environment của A. Nhưng nếu A tự sửa/sanitize environment hoặc runner áp policy khác, B có thể khác. Khi có nhiều tầng launcher, phải xem **process đích** chứ không chỉ process Python wrapper.

## 15. Node.js: spawn với env tường minh thay vì process.env toàn cục

### 15.1. Node có thể cấp một object env riêng

~~~javascript
const { spawn } = require("node:child_process");

const childScript = [
  "console.log('value=' + (process.env.LP_AUTO_DEMO_2026 || 'missing'));"
].join("");

const minimal = {};
if (process.platform === "win32" && process.env.SystemRoot) {
  minimal.SystemRoot = process.env.SystemRoot;
}

for (const include of [false, true]) {
  const env = { ...minimal };
  if (include) env.LP_AUTO_DEMO_2026 = "node-child";

  const child = spawn(process.execPath, ["-e", childScript], {
    env,
    shell: false,
    stdio: ["ignore", "pipe", "pipe"]
  });

  let output = "";
  child.stdout.on("data", chunk => { output += chunk.toString("utf8"); });
  child.stderr.on("data", chunk => {
    process.stderr.write("child error output: " + chunk.length + " bytes\n");
  });
  child.on("error", err => {
    process.stderr.write("spawn failed: " + err.message + "\n");
  });
  child.on("close", (code, signal) => {
    console.log("include=" + include +
      " output=" + output.trim() + " exit=" + code + " signal=" + signal);
  });
}
~~~

Trong môi trường Node bình thường:

~~~text
include=false output=value=missing exit=0 signal=null
include=true output=value=node-child exit=0 signal=null
~~~

Thứ tự các dòng output từ **hai children khởi chạy bất đồng bộ** không được bảo đảm. Lab chỉ tạo output ngắn; code production phải thêm **deadline**, xử lý lỗi sinh process và **bounded capture** để tránh treo/OOM.

### 15.2. process.env là mutable global state của Node process

Sửa `process.env.PATH` trong một web server đang xử lý request có thể ảnh hưởng những children được tạo sau bởi request khác. Thay vì đổi global state, dùng `spawn(executable, args, { env: sanitizedEnv })` ở **ranh giới từng lần gọi child**.

### 15.3. Không dùng shell command string để tái hiện test

`spawn` có `shell: false` và argv array, nên tránh parse lại câu lệnh shell với input không tin cậy. Tương tự Python `subprocess.run([...], shell=False)` và Java `ProcessBuilder("exe", "arg")` cung cấp từng đối số riêng. Đây là yếu tố **an toàn và tính tái hiện** độc lập với allowlist environment.

## 16. Java: ProcessBuilder.environment().clear()

### 16.1. JVM cha và child environment là hai thứ khác nhau

Trong Java, `System.getenv()` trả view environment của **JVM hiện tại**. `ProcessBuilder.environment()` trả một mapping cấu hình **environment sẽ cấp cho child do ProcessBuilder này tạo**. Vì vậy có thể chuẩn bị child tối thiểu mà không cố sửa global JVM environment.

~~~java
import java.io.File;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public class MinimalChildEnv {
    public static void main(String[] args) throws Exception {
        String os = System.getProperty("os.name", "");
        String executable = new File(
            new File(System.getProperty("java.home"), "bin"),
            os.startsWith("Windows") ? "java.exe" : "java"
        ).getPath();

        ProcessBuilder builder = new ProcessBuilder(executable, "-version");
        Map<String, String> env = builder.environment();
        env.clear();
        env.put("LP_AUTO_DEMO_2026", "from-allowlist");

        if (os.startsWith("Windows")) {
            String root = System.getenv("SystemRoot");
            if (root != null) env.put("SystemRoot", root);
        } else {
            env.put("PATH", "/usr/bin:/bin");
            env.put("LC_ALL", "C");
        }

        // Không capture output vào pipe mà không đọc.
        builder.inheritIO();
        Process child = builder.start();
        if (!child.waitFor(10, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("child timeout");
        }
        System.out.println("exit=" + child.exitValue());
    }
}
~~~

Đây là ví dụ Java 11+ thuộc lớp kiểm thử. `java -version` không nhất thiết in giá trị biến thử, nhưng chứng minh cách cấp allowlist cho một JVM con. Để test **child nhận biến**, cần một child Java/Python/test tool đọc đúng key đó, không chỉ nhìn `exit=0` của `-version`. Cài đặt Java runtime rút gọn có thể không có launcher trong `java.home/bin`; khi đó cần cung cấp executable rõ ràng của toolchain được dùng.

### 16.2. Java flags và environment khác nhau

`JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` hoặc các biến của build tool có thể ảnh hưởng JVM được launch. Nếu dùng `env.clear()` rồi chỉ đưa các key đã kiểm tra, bạn giảm khả năng inheriting runtime flags của terminal developer. Tuy nhiên `System.getProperty("lesson.mode")` trong child chỉ xuất hiện nếu launcher/code **chủ động đặt property**, không tự sinh ra vì có environment key tương tự.

### 16.3. Không đọc/ghi hai pipe theo thứ tự dễ deadlock

Nếu `ProcessBuilder` redirect stdout/stderr thành pipes, phải **drain cả hai** khi child còn chạy, hoặc merge/redirect output có chủ đích. `waitFor()` trước khi đọc có thể bế tắc khi pipe đầy. Ví dụ trên dùng `inheritIO()` vì test không cần capture, nhưng nếu CI parent stdout bản thân cũng là pipe, upstream vẫn cần consumer.

### 16.4. Đừng sửa System.getenv() map bằng reflection

Không dùng reflection hay API không được hỗ trợ để thay map environment của JVM hiện tại làm thử nghiệm. Có thể gây kết quả khác giữa JDK/OS và ảnh hưởng các thư viện đã cache config. Thao tác đúng là **tạo child với environment rõ ràng** hoặc inject config qua API chính thức.

## 17. Kiểm kê biến mà không tiết lộ giá trị

### 17.1. Chỉ xem tên biến, vẫn phải bảo vệ kết quả

Nếu máy có Python 3, có thể dùng environment mapping API để in **tên**, không phải giá trị:

~~~sh
# Chỉ dùng khi được phép kiểm kê tên biến của process này.
# Không xuất raw values; tên biến vẫn có thể là metadata nhạy cảm.
python3 -c 'import os; print("\n".join(sorted(os.environ.keys())))'
~~~

Không dùng `env | sed 's/=.*//'` như một cách che giá trị an toàn: environment value có thể chứa **newline**, khiến một phần value bị in như tên ở dòng kế tiếp. Mẫu Python trên không in values nhưng tên biến có thể chứa ký tự khiến định dạng theo dòng không phù hợp để parse bằng máy. Khi audit thật, chỉ báo cáo **các key được duyệt**, hoặc dùng định dạng có escaping đáng tin cậy với quyền truy cập phù hợp.

### 17.2. Kiểm tra một số tên đã biết thay vì dump tất cả

~~~sh
for name in PATH HOME LANG LC_ALL TZ LP_AUTO_DEMO_2026; do
    case "$name" in
        PATH)    [ "${PATH+x}" = x ] && present=yes || present=no ;;
        HOME)    [ "${HOME+x}" = x ] && present=yes || present=no ;;
        LANG)    [ "${LANG+x}" = x ] && present=yes || present=no ;;
        LC_ALL)  [ "${LC_ALL+x}" = x ] && present=yes || present=no ;;
        TZ)      [ "${TZ+x}" = x ] && present=yes || present=no ;;
        *)       [ "${LP_AUTO_DEMO_2026+x}" = x ] && present=yes || present=no ;;
    esac
    printf '%s: %s\n' "$name" "$present"
done
~~~

Đoạn mẫu khá dài để thể hiện rằng **indirect variable expansion không portable POSIX sh một cách trực tiếp**. Với nhiều biến, dùng ngôn ngữ có environment mapping API và danh sách key đã duyệt sẽ rõ ràng hơn. Không dùng `eval` để tự dựng tên biến từ input không tin cậy.

### 17.3. Bash và PowerShell có thể in danh sách tên theo API riêng

Bash có thể thao tác danh sách `export` theo format shell nhưng parser cần cẩn trọng; đừng coi `export -p` là danh sách secret-safe nếu nó có thể in giá trị.

PowerShell:

~~~powershell
Get-ChildItem Env: |
    Select-Object -ExpandProperty Name |
    Sort-Object
~~~

Điều này không in trực tiếp các giá trị environment, nhưng **tên biến cũng có thể tiết lộ tên dịch vụ, dự án hoặc secret provider**. Không tự đăng danh sách này lên ticket công khai.

### 17.4. Báo cáo thay vì snapshot toàn bộ environment

Một record gợi ý:

~~~text
test-id: minimal-env-001
target: /absolute/path/to/tool
working-dir: isolated-lab
allowlist-key-count: 4
missing-expected-key: LP_AUTO_DEMO_2026
runtime: checked
exit-code: 2
stderr: sanitized, bounded
result: FAIL (missing explicit config)
~~~

Để tái hiện chính xác có thể cần thêm config files, tool versions và input fixtures, nhưng **không nhất thiết ghi raw secret values** vào artifact.

## 18. CI, cron, service và container: tại sao test ở terminal chưa đủ?

### 18.1. Mỗi launcher có chính sách environment riêng

~~~text
Developer shell / IDE
    -> inherited shell environment

CI runner
    -> job / step / container / secret scope

Cron or scheduler
    -> often sparse or specially constructed environment

systemd or Windows service
    -> service manager environment + declared settings

Container
    -> image ENV + runtime overrides + orchestrator injection
~~~

Cùng một script có thể được gọi từ **những parent processes khác nhau**. Không có quy tắc rằng cron, systemd, IDE, CI runner đều source `.bashrc` hoặc đọc profile như terminal cá nhân.

### 18.2. Đặt test minimal environment thành một bước riêng

Ví dụ kiểu POSIX, nếu toolchain và file test thật có:

~~~sh
/usr/bin/env -i \
    PATH='/usr/bin:/bin' \
    LC_ALL=C \
    /bin/sh -c '
        set -eu
        # Gọi test command đã được duyệt bằng đường dẫn rõ ràng ở đây.
        printf "minimal-env smoke test\n"
    '
~~~

Trong CI thực tế, thay phần `printf` bằng **test read-only hoặc unit test** có exit status/hậu điều kiện rõ. Không biến smoke test thành lệnh deploy/ghi database chỉ vì runner có token.

### 18.3. Môi trường tối thiểu phải được tạo từ parent có quyền kiểm soát

Nếu CI job chạy:

~~~sh
env -i PATH='/usr/bin:/bin' /bin/sh -c './run-tests.sh'
~~~

thì shell con vẫn có thể đọc `./run-tests.sh` từ filesystem hiện tại. Nhưng nếu script cần `node`, `python`, `java` ở các thư mục khác, việc loại PATH có thể tạo lỗi **command missing** không trực tiếp chứng minh script phụ thuộc vào một secret. Cần bổ sung **toolchain path đúng** vào allowlist, hoặc gọi executable tuyệt đối.

### 18.4. Cron, Task Scheduler và services cần working directory rõ ràng

Ngay cả khi environment giống nhau, một script dùng `./config.json` có thể thất bại nếu working directory khác. Trong test, ghi nhận `pwd` và chọn working directory bằng API launcher/`cd` đúng chỗ, không lạm dụng `HOME` để bù lỗi relative path.

### 18.5. Container ENV là cấu hình, không phải isolation tuyệt đối

`ENV` trong Dockerfile hoặc environment của orchestrator có thể làm ứng dụng hoạt động, nhưng môi trường container còn chịu ảnh hưởng mount, network, service identity, OS image và PATH của toolchain. Dùng `env -i` **bên trong container** vẫn không cô lập những thứ ấy. Không đưa secrets vào Dockerfile `ENV` rồi coi chúng đã an toàn chỉ vì image được chạy trong CI.

### 18.6. Một job gồm nhiều process con

~~~text
CI step shell
  |
  +-- package manager
         |
         +-- build tool
               |
               +-- test runner
                    |
                    +-- external CLI
~~~

Tool wrapper có thể tự thêm biến hoặc load config. Một test ở step shell chỉ chứng minh môi trường **tại step đó**; nên kiểm tra key/value có ý nghĩa ở **process đích**. Nếu test runner spawn child với inherited environment quá rộng, hãy sanitize tại đường spawn đó.

## 19. Thiết kế test để phân biệt phụ thuộc tốt, fallback và lỗi thật

### 19.1. Ma trận test nên có ít nhất bốn trường hợp

| Ca | Environment | Dự đoán cần xác nhận |
|---|---|---|
| Normal | Developer/runner environment bình thường | Tác vụ có thể chạy, làm baseline. |
| Minimal | Chỉ các biến nền bắt buộc | Thiếu config cần thiết phải bị phát hiện rõ. |
| Explicit | Minimal + những biến app đã công bố | Tác vụ chạy và cho kết quả đúng. |
| Negative | Explicit nhưng giá trị thiếu/invalid | App fail rõ ràng, không fallback âm thầm sang secret/config khác. |

Nếu chỉ có ca Normal và Explicit, có thể **không phát hiện phụ thuộc ẩn**, vì cả hai tình cờ còn mang same inherited config.

### 19.2. Test biến thiếu và biến rỗng riêng

~~~text
Key not present:          LP_AUTO_REQUIRED_2026 = missing
Key present but empty:    LP_AUTO_REQUIRED_2026 = ""
Key with invalid value:   LP_AUTO_REQUIRED_2026 = "unknown"
Key with valid value:     LP_AUTO_REQUIRED_2026 = "test"
~~~

Ứng dụng tốt nên phân biệt từng trạng thái theo hợp đồng. Ví dụ giá trị invalid cần báo validation error thay vì âm thầm dùng production default.

### 19.3. Kiểm tra độ ổn định với order và environment ngoài ý muốn

Thử thêm một biến không liên quan:

~~~text
LP_AUTO_NOISE_2026=unrelated
~~~

Nếu output thay đổi, có thể có bug wildcard parsing, config source precedence, hoặc tool đọc environment quá rộng. Không nên giả định tên bắt đầu `LP_AUTO_` có semantics ở mọi app; đây chỉ là namespace demo.

### 19.4. Mutation testing: thay đúng một input mỗi lượt

Ví dụ workflow:

~~~text
Minimal baseline: FAIL missing APP_CONFIG
 + APP_CONFIG=sample-path: PASS
 + HOME=real-home only: PASS
 + HOME=temp-home only: FAIL
~~~

Phân tích hợp lý: config có thể được đọc từ `APP_CONFIG` hoặc fallback file trong real-home. Cần xác nhận **nguồn cấu hình hiệu lực** và nên làm sao để test không vô tình thành công nhờ file nhạy cảm ở real-home.

### 19.5. Assertion phải kiểm tra đúng kết quả nghiệp vụ

Một test được coi PASS khi:

1. Process khởi chạy đúng executable và working directory.
2. Không hết deadline và không gặp lỗi I/O.
3. Exit code phù hợp contract.
4. Output có schema/nội dung mong đợi, không bị truncate.
5. Không đọc dữ liệu từ nguồn ngoài allowlist nếu đó là yêu cầu test.
6. Không phát sinh side effect không được phép.

Khi output chứa timestamp/random ID, dùng dữ liệu giả được pin hoặc compare normalization **được định nghĩa**, không xóa mọi khác biệt để làm test xanh.

## 20. Lab 1: shell test nhận diện biến bắt buộc

**Mục tiêu:** Làm rõ sự khác nhau giữa “được phát hiện thiếu biến” và “được cấp biến đúng”, không cần file, mạng hay quyền quản trị.

### 20.1. Thiếu biến phải báo lỗi rõ

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c '
        set -eu
        : "${LP_AUTO_REQUIRED_2026:?LP_AUTO_REQUIRED_2026 is required}"
        printf "mode=%s\n" "$LP_AUTO_REQUIRED_2026"
    '
~~~

Output trên stderr thường có thông điệp chứa `LP_AUTO_REQUIRED_2026 is required` và process trả **mã khác 0**. Câu lệnh `: "${NAME:?message}"` chủ động kiểm tra missing/empty; shell không cần đợi tới một bước sâu hơn mới báo lỗi khó hiểu.

### 20.2. Cấp giá trị theo allowlist

~~~sh
/usr/bin/env -i \
    PATH='/usr/bin:/bin' \
    LC_ALL=C \
    LP_AUTO_REQUIRED_2026=test \
    /bin/sh -c '
        set -eu
        : "${LP_AUTO_REQUIRED_2026:?LP_AUTO_REQUIRED_2026 is required}"
        printf "mode=%s\n" "$LP_AUTO_REQUIRED_2026"
    '
~~~

Kết quả:

~~~text
mode=test
~~~

### 20.3. Biến rỗng cũng fail

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    LP_AUTO_REQUIRED_2026='' /bin/sh -c '
        : "${LP_AUTO_REQUIRED_2026:?must not be empty}"
    '
~~~

Kết quả nonzero. Nếu một app coi empty value có ý nghĩa khác, không áp dụng quy tắc `:?` một cách máy móc; hãy validate theo contract của app.

### 20.4. Giải thích kết quả

| Input | Kiểm tra `:?` | Hậu điều kiện |
|---|---|---|
| Không có `LP_AUTO_REQUIRED_2026` | Fail | Phát hiện phụ thuộc chưa được khai báo. |
| Có biến nhưng empty | Fail | Phát hiện invalid input. |
| Biến = `test` | Pass | Tác vụ đọc cấu hình tường minh. |

**Tiêu chí đạt:** Xác định đúng rằng kết quả thành công **không đến từ environment của shell cha**, vì `env -i` đã loại các biến inherited và test cấp đúng biến cần thiết.

## 21. Lab 2: test A/B tự động bằng Python, không phụ thuộc file ngoài

**Mục tiêu:** Tái hiện ba kết quả `missing`, `invalid` và `valid` với **ba child processes** riêng biệt. Không ghi file, không truy cập mạng, không dùng secret.

### 21.1. Chạy trong Python 3

~~~python
import os
import subprocess
import sys

child_script = """
import os
import sys

value = os.environ.get('LP_AUTO_REQUIRED_2026')
if value is None:
    print('missing')
    sys.exit(4)
if value != 'test':
    print('invalid')
    sys.exit(5)
print('valid')
sys.exit(0)
"""

minimal = {}
if os.name == "nt":
    for key in ("SystemRoot", "WINDIR"):
        if key in os.environ:
            minimal[key] = os.environ[key]
else:
    minimal["PATH"] = "/usr/bin:/bin"
    minimal["LC_ALL"] = "C"

cases = [
    ("missing", None, 4, "missing"),
    ("invalid", "wrong", 5, "invalid"),
    ("valid", "test", 0, "valid"),
]

for label, value, expected_code, expected_output in cases:
    child_env = minimal.copy()
    if value is not None:
        child_env["LP_AUTO_REQUIRED_2026"] = value

    result = subprocess.run(
        [sys.executable, "-c", child_script],
        env=child_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )

    observed_output = result.stdout.strip()
    passed = (
        result.returncode == expected_code
        and observed_output == expected_output
    )
    print(label, "PASS" if passed else "FAIL")
    if not passed:
        raise AssertionError(
            f"{label}: exit={result.returncode}, stdout={observed_output!r}"
        )
~~~

Kết quả:

~~~text
missing PASS
invalid PASS
valid PASS
~~~

### 21.2. Vì sao bài test không dùng environment parent?

`child_env` được tạo từ `minimal.copy()` rồi chỉ thêm key thử nghiệm khi cần. `sys.executable` đã xác định executable tuyệt đối cho Python child. `stdin=subprocess.DEVNULL` tránh đợi input từ terminal. Output nhỏ nên `capture_output=True` phù hợp; `timeout=5` ngăn chờ vô hạn trong phần lớn tình huống test process, nhưng bước tạo process có thể chưa bị gián đoạn ngay trên mọi OS.

### 21.3. Vì sao test failure vẫn là PASS?

Ca `missing` được **kỳ vọng exit 4**, ca `invalid` được **kỳ vọng exit 5**. Đây là phép **negative testing**: application xử lý đầu vào sai như hợp đồng thì test case phải đạt. Không lấy “exit code luôn phải 0” làm tiêu chí duy nhất trong một suite gồm cả các trường hợp lỗi có chủ đích.

### 21.4. Bài tập tự mở rộng

1. Thêm ca `("empty", "", 5, "invalid")`. Vì sao có thể khác missing? Vì `os.environ.get` trả chuỗi rỗng khi key hiện diện với giá trị rỗng.
2. Thêm biến không liên quan `LP_AUTO_NOISE_2026` vào child environment. Output có nên thay đổi không? Theo code hiện tại **không**.
3. Sửa code child để đọc `HOME` như fallback. Test nào có thể bắt đầu cho kết quả phụ thuộc hệ thống? Test dùng HOME inherited nếu thay sai `minimal` bằng `os.environ.copy()`.
4. Vì sao không in `result.stderr` nguyên văn mặc định vào CI public log? Vì với tool thật stderr có thể chứa dữ liệu nhạy cảm, dù lab dùng dữ liệu giả.

**Tiêu chí đạt:** Tất cả ba ca có output và exit status đúng expectation mà không sử dụng môi trường đầy đủ của tiến trình Python cha.

## 22. Lab 3: chứng minh PATH và working directory là hai phụ thuộc khác

**Mục tiêu:** Khi một command bị “missing”, biết phân biệt nguyên nhân do PATH với nguyên nhân do file tương đối/cwd. Không tạo hoặc xóa file.

### 22.1. Lượt 1: PATH không có thư mục executable

~~~sh
/usr/bin/env -i PATH='/dev/null' LC_ALL=C /bin/sh -c '
    if command -v sort >/dev/null 2>&1; then
        printf "sort available\n"
    else
        printf "sort unavailable in this PATH\n"
    fi
'
~~~

Kết quả điển hình:

~~~text
sort unavailable in this PATH
~~~

`/dev/null` là file đặc biệt, không phải một thư mục chứa `sort`. `/bin/sh` được chỉ rõ tuyệt đối nên vẫn chạy mà không cần PATH tìm `sh`.

### 22.2. Lượt 2: PATH có thư mục của các utilities hệ thống

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C /bin/sh -c '
    if command -v sort >/dev/null 2>&1; then
        printf "sort available\n"
    else
        printf "sort unavailable\n"
    fi
'
~~~

Kết quả thường:

~~~text
sort available
~~~

Nếu OS không cài `sort` ở những thư mục này, kết quả khác; đó là tín hiệu kiểm tra **installation/toolchain**, không nên tự thêm đường ngẫu nhiên.

### 22.3. Lượt 3: thay môi trường không đổi CWD

~~~sh
printf "parent-cwd=%s\n" "$PWD"
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c 'printf "child-cwd="; pwd'
~~~

Thông thường hai đường dẫn trùng nhau, trừ khi `PWD` của parent là chuỗi biểu diễn logical path (symbolic links) còn lệnh `pwd` của child chọn đường khác. Đây là lời nhắc **working directory được thừa hưởng theo process state**, không cần có biến `PWD` thì process mới biết nó đang ở thư mục nào.

### 22.4. Phân loại ba kết quả

| Triệu chứng | Khả năng | Bước kiểm tra |
|---|---|---|
| `command -v tool` không tìm thấy | PATH hoặc tool chưa được cài | Kiểm tra executable tuyệt đối và PATH allowlist. |
| `tool: not found` nhưng executable tồn tại | Loader/interpreter/path/runtime thiếu | Kiểm tra shebang, shared libraries, executable path. |
| `./config: No such file` | Relative path và CWD | Xác minh working directory và file test fixture. |

**Tiêu chí đạt:** Không cố “sửa PATH” khi vấn đề thật là CWD hoặc runtime loader, và không tưởng `env -i` thay đổi working directory.

## 23. Các lỗi thường gặp khi chạy với environment tối thiểu

### 23.1. “env -i rồi ngay cả sh cũng không tìm thấy”

**Nguyên nhân:** Bỏ PATH nhưng vẫn gọi executable bằng tên. **Khắc phục:** Chạy `/bin/sh` hoặc executable tuyệt đối, hoặc thiết lập PATH allowlist. Kiểm tra OS có đúng các absolute paths ấy.

### 23.2. “Sao env -i rồi trong shell con vẫn có PWD?”

**Nguyên nhân:** Shell/runtime có thể tự dựng biến/trạng thái khi khởi động. **Khắc phục:** Kiểm tra cụ thể những key cần loại bỏ; đừng khẳng định mọi shell child phải có environment 0 mục.

### 23.3. “Đã đặt PATH nhưng script vẫn dùng tool phiên bản cũ”

**Nguyên nhân:** Launcher chọn executable tuyệt đối, wrapper/alias, shell hashing, package manager hoặc config toolchain. **Khắc phục:** Kiểm tra executable **tại process đích** và version; không chỉ nhìn PATH.

### 23.4. “Chạy trong terminal được, cron không được”

**Nguyên nhân:** Cron/service có environment và working directory khác interactive shell. **Khắc phục:** Khai báo PATH, toolchain, cwd và biến cần thiết tại scheduler config hoặc child launcher.

### 23.5. “Chạy sau source .bashrc thì được”

**Nguyên nhân:** Script đang nhờ cấu hình startup không được khai báo. **Khắc phục:** Tìm đúng variable/tool path và cấu hình rõ; không source nguyên profile làm cách sửa tạm vĩnh viễn.

### 23.6. “env -i nhưng tool vẫn đọc config trong home thật”

**Nguyên nhân:** Tool có thể hỏi OS/user database, dùng default path hoặc config tuyệt đối, không chỉ dựa HOME environment. **Khắc phục:** Dùng test-home/fixture và sandbox nếu cần kiểm soát filesystem.

### 23.7. “Set HOME=temp rồi lệnh vẫn lỗi permission”

**Nguyên nhân:** Thư mục không tồn tại hoặc không writable. **Khắc phục:** Tạo test-home riêng có quyền phù hợp, kiểm tra path/ACL/quota.

### 23.8. “Mọi unit test fail khi dùng LC_ALL=C”

**Nguyên nhân:** Test thực sự cần UTF-8 locale hoặc collation theo ngôn ngữ. **Khắc phục:** Chọn locale hợp lệ đã cài và pin encoding đúng đầu vào/đầu ra.

### 23.9. “C.UTF-8 hoạt động trên máy tôi nhưng CI cảnh báo locale”

**Nguyên nhân:** Tên locale không được cài trên image. **Khắc phục:** Kiểm tra `locale -a`, dùng locale thật và xác nhận charmap.

### 23.10. “Cùng ngày nhưng output timestamp khác”

**Nguyên nhân:** TZ, locale hoặc default timezone/runtime khác. **Khắc phục:** Pin timestamp test, timezone/format theo contract; không chỉ so chuỗi bề ngoài.

### 23.11. “Tool bị lỗi TLS khi bỏ hết environment”

**Nguyên nhân:** Có thể bị mất proxy/CA bundle configuration, hoặc network policy khác. **Khắc phục:** Kiểm tra trust store được phép và TLS config; **không** tắt certificate verification để làm test xanh.

### 23.12. “Không có proxy thì tool không truy cập mạng”

**Nguyên nhân:** Hạ tầng cần proxy rõ ràng. **Khắc phục:** Tài liệu hóa proxy là một dependency của workflow, cấp có chủ đích và không log credential trong proxy URL.

### 23.13. “Build tool không tìm được package sau khi bỏ HOME”

**Nguyên nhân:** Package cache/config/registry credentials hoặc repository nằm dưới HOME. **Khắc phục:** Dùng cache/repository fixture được phép, explicit config và credential scope nhỏ nhất.

### 23.14. “Python không import được module khi bỏ PYTHONPATH”

**Nguyên nhân:** Module chỉ tồn tại qua đường tìm module tùy biến ở developer, hoặc venv/packaging chưa đúng. **Khắc phục:** Xác minh packaging và interpreter, không tự copy nguyên PYTHONPATH vào CI.

### 23.15. “Node app khác behavior khi bỏ NODE_OPTIONS”

**Nguyên nhân:** Launcher/runtime được cấu hình bằng startup flags từ environment. **Khắc phục:** Chỉ truyền các flags được duyệt, kiểm tra Node version và CLI flags thực sự cần.

### 23.16. “Java không còn đúng tính năng khi bỏ JAVA_TOOL_OPTIONS”

**Nguyên nhân:** JVM startup properties/options từng được inject từ environment. **Khắc phục:** Xác định option nào là contract, khai báo rõ trong launcher/build tool; tránh truyền lại toàn bộ biến không kiểm soát.

### 23.17. “Bỏ SSH_AUTH_SOCK rồi git qua SSH thất bại”

**Nguyên nhân:** Tool phụ thuộc SSH agent ngoài ý muốn hoặc thực sự cần xác thực. **Khắc phục:** Xác định hành động có cần network/auth không; trong test offline, dùng fixture; khi cần auth, quản lý agent/secret đúng scope.

### 23.18. “Python env={} vẫn có thể khởi chạy interpreter”

**Nguyên nhân:** Executable đã được xác định tuyệt đối và runtime có thể tìm standard libraries qua vị trí cài đặt. **Khắc phục:** Không suy từ việc chạy được rằng environment không còn bất kỳ cấu hình/OS dependency nào.

### 23.19. “Powershell & { ... } xong Env: chưa reset”

**Nguyên nhân:** Env: gắn với process environment, không phải biến lexical của script block. **Khắc phục:** Dùng child process với environment riêng; nếu sửa process env thật, lưu và khôi phục trong `finally`.

### 23.20. “PowerShell Start-Process -UseNewEnvironment vẫn có biến”

**Nguyên nhân:** Chế độ này không được định nghĩa là một dictionary environment rỗng cho mọi hệ/version. **Khắc phục:** Dùng API tạo child có environment block rõ ràng, kiểm tra actual child environment.

### 23.21. “Windows cmd.exe không chạy khi xóa SystemRoot”

**Nguyên nhân có thể:** Một số Windows programs/loader APIs phụ thuộc các biến nền tảng. **Khắc phục:** Khai báo những biến OS **thật sự cần** trong minimal environment thay vì đòi rỗng tuyệt đối.

### 23.22. “PowerShell Start-Process không có option như tài liệu máy khác”

**Nguyên nhân:** Khác phiên bản PowerShell/OS. **Khắc phục:** Kiểm tra `$PSVersionTable` và `Get-Help Start-Process -Full` của host thật, không giả định PS5.1 và PS7 giống nhau.

### 23.23. “Kiểm thử env -i exit 0 nhưng output sai”

**Nguyên nhân:** App dùng default locale/timezone/config khác nhưng vẫn thành công. **Khắc phục:** Thêm assertion về giá trị, version, schema và source của config.

### 23.24. “Test pass vì HOME thật chứa credential”

**Nguyên nhân:** Đường dẫn config/credential được kế thừa qua HOME hoặc OS lookup. **Khắc phục:** Dùng isolated fixture và test negative không credentials. Không sao chép credential thật vào fixture.

### 23.25. “Ghi env | sort vào CI log rồi lộ token”

**Nguyên nhân:** Lệnh đó in cả tên và giá trị environment. **Khắc phục:** Không dump toàn bộ; chỉ ghi key allowlist/validation, redact và kiểm soát quyền xem log.

### 23.26. “Chỉ in tên biến mà vẫn bị lộ metadata”

**Nguyên nhân:** Tên biến có thể tiết lộ tên hệ thống, môi trường hoặc secret provider. **Khắc phục:** Chỉ xuất tên được duyệt theo nhu cầu, không log toàn bộ names trong môi trường nhạy cảm.

### 23.27. “Truyền lại PATH=$PATH vào env -i và tưởng đã cô lập”

**Nguyên nhân:** Shell cha mở rộng `$PATH` trước khi chạy child; phụ thuộc cũ vẫn còn. **Khắc phục:** Xác định PATH tường minh hoặc dùng absolute executable.

### 23.28. “env -i không ngăn ứng dụng kết nối mạng”

**Nguyên nhân:** Đây không phải sandbox mạng/quyền. **Khắc phục:** Dùng network/firewall/container policy phù hợp nếu mục tiêu là cô lập truy cập.

### 23.29. “Một process cháu vẫn có secret dù child đầu tiên dùng allowlist”

**Nguyên nhân có thể:** Một launcher phía sau tự nạp config, metadata identity, hoặc secret từ file/OS API. **Khắc phục:** Audit ranh giới tiếp theo và nguồn credential thực tế.

### 23.30. “Thay env nhưng app vẫn dùng giá trị cũ”

**Nguyên nhân:** Runtime/framework đọc config lúc khởi động hoặc cache, hoặc process chưa được khởi chạy lại. **Khắc phục:** Cấp env trước start, phân biệt dynamic reload và immutable startup config.

### 23.31. “Một biến rỗng được coi như biến thiếu”

**Nguyên nhân:** Shell `:-` hoặc ứng dụng dùng default khi empty. **Khắc phục:** Test missing/empty riêng và định nghĩa validation contract.

### 23.32. “Chạy được khi copy toàn bộ environment máy dev”

**Nguyên nhân:** Bạn đã phục hồi những phụ thuộc ngầm thay vì xác định chúng. **Khắc phục:** Thu hẹp allowlist và kiểm chứng từng nguồn. Không coi copy-all là giải pháp tái lập hoặc bảo mật.

## 24. Câu hỏi tự kiểm tra

1. Vì sao một script chạy được trên máy cá nhân chưa chứng minh nó đủ cấu hình tường minh?
2. `env -i` thay đổi environment của shell hiện tại hay child process nó tạo?
3. Trên Unix, biến chưa `export` thường có tự truyền tới child không?
4. `env -i` có xóa file config, đổi working directory hoặc tắt mạng không?
5. Vì sao child shell sau `env -i` vẫn có thể có `PWD` hoặc `SHLVL`?
6. `env -u NAME` khác `env -i` ở đâu?
7. Vì sao `env -u` không thể xem như được hỗ trợ trên mọi POSIX env implementation?
8. Vì sao nên dùng subshell `(...)` thay vì unset các biến trong terminal chính?
9. `LP_AUTO_FLAG=''` và biến không tồn tại có luôn tương đương không?
10. Trong shell, `${NAME+x}` và `${NAME:-fallback}` kiểm tra giống nhau không?
11. Điều gì xảy ra khi truyền `PATH="$PATH"` vào `env -i`?
12. Khi `command -v printf` trả một builtin, nó có chứng minh PATH tìm external tools đúng không?
13. `PATH` có giống Java classpath hoặc Python `sys.path` không?
14. Tại sao test phải xác minh executable thật và version thay vì chỉ tên command?
15. HOME thiếu có thể gây lỗi từ bản thân biến hay từ file dưới HOME?
16. Tạo test-home rỗng có giống dùng HOME thật không?
17. `TMPDIR` có phải tên biến duy nhất mà mọi runtime dùng cho temp files không?
18. Vì sao không đặt một thư mục bất kỳ làm `XDG_RUNTIME_DIR`?
19. `LC_ALL=C` có luôn phù hợp với dữ liệu tiếng Việt không?
20. Vì sao cần kiểm tra `locale -a` trước khi chọn `C.UTF-8`?
21. Đặt `TZ=UTC` có làm thời gian hiện tại đứng yên không?
22. `BASH_ENV` có thể ảnh hưởng loại Bash nào?
23. Vì sao đọc toàn bộ `.bashrc` trong automation có thể che phụ thuộc ngầm?
24. Vì sao biến `SSH_AUTH_SOCK` hoặc `GITHUB_TOKEN` không nên được copy tới child không cần?
25. Chạy `env -i` có bảo đảm ứng dụng không còn quyền cloud hoặc network không?
26. Trên Windows, vì sao đôi khi cần giữ `SystemRoot` dù muốn minimal environment?
27. `setlocal` trong CMD có làm environment inherited trở thành rỗng không?
28. Trong Python, `subprocess.run(env=None)` khác `subprocess.run(env={})` thế nào?
29. Dùng `sys.executable` để chạy Python child tránh phụ thuộc ngầm nào?
30. Trong Node.js, vì sao nên dùng `spawn(..., {env: childEnv})` thay vì sửa `process.env` giữa nhiều request?
31. Trong Java, `ProcessBuilder.environment().clear()` có xóa environment của JVM cha không?
32. Vì sao cần test cả missing, empty, invalid và valid values?
33. Vì sao chỉ so exit code 0 giữa Normal và Minimal là chưa đủ?
34. Nếu chỉ với HOME thật thì tool chạy, kết luận “bắt buộc HOME thật” có chính xác chưa?
35. Nếu một process con được tạo với allowlist mà process cháu vẫn có secret, bạn sẽ điều tra ở đâu?
36. Khi chạy kiểm thử environment tối thiểu trong CI, cần ghi lại những thông tin gì mà không log bí mật?

## 25. Đáp án gợi ý

1. Vì nó có thể dựa vào PATH, HOME, credentials, proxy, locale, tool version, files và shell startup state không được khai báo.
2. Environment được cấp cho **child**, không xóa environment của shell gọi.
3. Không mặc định; cần `export` hoặc một cơ chế truyền khác.
4. Không; `env -i` chỉ thay tập environment cấp cho process, không phải sandbox.
5. Shell/runtime có thể tự khởi tạo những biến/trạng thái ấy sau khi start.
6. `env -u` bỏ **một biến**; `env -i` bỏ môi trường inherited để xây lại theo allowlist.
7. Vì cú pháp/tùy chọn `env` khác nhau giữa implementations; kiểm tra manual của OS.
8. Subshell cô lập thay đổi trong phiên thử, tránh làm hỏng môi trường tương tác.
9. Không; một app có thể phân biệt key missing với giá trị empty.
10. Không; `+x` kiểm tra presence, `:-` dùng fallback khi missing **hoặc empty**.
11. Shell cha mở rộng `$PATH` trước, chuyển nguyên PATH hiện tại vào child và có thể giữ phụ thuộc developer.
12. Không; shell builtin không chứng minh external command lookup.
13. Không; PATH tìm executables, Java classpath tìm classes, Python `sys.path` phục vụ imports.
14. Wrapper/alias/PATH order có thể chọn executable hoặc phiên bản khác giữa môi trường.
15. Cả hai khả năng đều có; cần so real HOME và test-home kiểm soát để xác minh.
16. Không; HOME thật có thể chứa files, cached packages và secret không có trong fixture.
17. Không; còn `TMP`, `TEMP`, API/runtime defaults và chính sách của từng tool.
18. `XDG_RUNTIME_DIR` thường có yêu cầu ownership/permission/session lifetime và sockets không thể giả lập bằng bất kỳ thư mục nào.
19. Không; locale C thường không phải UTF-8 và có hành vi ký tự không phù hợp Unicode.
20. Vì nhiều image/distro không cài locale cùng tên.
21. Không; `TZ` chọn quy tắc timezone, không đóng băng đồng hồ.
22. Có thể ảnh hưởng Bash non-interactive theo quy tắc startup của Bash.
23. Profile chứa nhiều side effects và settings ẩn, khiến test tiếp tục phụ thuộc máy developer.
24. Vì child có thể đọc hoặc làm lộ secret/agent socket; principle of least privilege.
25. Không; file credentials, workload identity, OS permissions và network vẫn có thể truy cập được.
26. Một số Windows programs/APIs yêu cầu biến nền tảng để thực thi hoặc tìm system resources.
27. Không; `setlocal` chỉ cô lập các thay đổi environment trong batch scope.
28. `env=None` thường kế thừa environment của parent; `env={}` đề nghị mapping child rỗng, trong giới hạn OS.
29. Không cần tìm `python` trên PATH, tránh vô tình chọn interpreter khác.
30. Vì process.env là shared mutable state; sửa nó có thể tác động children được tạo bởi request khác.
31. Không; nó chỉ thay map environment **dự kiến cho child** của ProcessBuilder.
32. Vì presence và validity khác nhau; negative tests xác minh chương trình fail minh bạch.
33. Vì output có thể thay locale/timezone/config/credentials/tool version nhưng exit code vẫn 0.
34. Chưa; có thể do file/config/cache nằm dưới HOME thật, không phải biến HOME bắt buộc mang đúng giá trị đó.
35. Kiểm tra các launcher sau, file config, agent sockets, workload identity, runtime hooks và process tree.
36. Ghi test ID, absolute executable (nếu không nhạy cảm), argv đã lọc, OS/runtime version, cwd, **tên biến được duyệt**, validation, exit, stderr giới hạn và hậu điều kiện; không log raw token/value bí mật.

## 26. Checklist áp dụng trong script, test harness và CI

| Câu hỏi cần trả lời | Điều cần làm |
|---|---|
| **Tác vụ có an toàn để chạy thử không?** | Dùng lệnh read-only/test fixtures; không dùng deploy, thanh toán, xóa dữ liệu. |
| **Đã xác định executable thật chưa?** | Ghi absolute executable và tool version, không chỉ tên command. |
| **Đã cố định argv chưa?** | Dùng argv array khi gọi từ ứng dụng; quote đúng khi dùng shell. |
| **Working directory có tường minh không?** | Dùng cwd rõ; không phụ thuộc thư mục từ terminal. |
| **Chương trình có cần shell không?** | Nếu không, gọi trực tiếp executable, không `sh -c` hay shell=True. |
| **Tập environment là allowlist thật?** | Bắt đầu với `env -i`/child env mapping; chỉ đưa các key đã duyệt. |
| **Có lỡ copy PATH của developer không?** | Tránh `PATH="$PATH"` nếu mục tiêu là kiểm thử PATH độc lập. |
| **Đường dẫn của OS/toolchain có hợp lệ không?** | Kiểm tra /bin/sh, /usr/bin/env hoặc nền tảng tương ứng. |
| **Có PATH cho commands bên trong script không?** | Cấp giá trị kiểm soát hoặc gọi executable tuyệt đối. |
| **HOME có được cấp vì cần config?** | Dùng isolated test-home; không ngầm đọc real HOME. |
| **Thư mục tạm tồn tại và writable?** | Tạo riêng với quyền và cleanup phù hợp. |
| **Locale/encoding có nhất quán?** | Chọn locale đã cài, dùng UTF-8 khi contract yêu cầu. |
| **Timezone có được xác định?** | Chọn `TZ` khi cần, đồng thời pin thời điểm test. |
| **Shell startup files có ảnh hưởng?** | Kiểm tra login/interactive/BASH_ENV/PowerShell profiles. |
| **Có inherited runtime flags?** | Rà soát NODE_OPTIONS/JAVA_TOOL_OPTIONS/PYTHONPATH... |
| **Proxy/TLS certificate được quản lý đúng?** | Chỉ bổ sung khi workflow cần, không tắt validation TLS. |
| **Credential có bị cấp dư?** | Giảm quyền/scope, không copy secrets vào test child. |
| **Environment rỗng khác empty value?** | Test missing, empty, invalid và valid riêng. |
| **Đã kiểm chứng output ngoài exit code?** | Assert schema/content/side effects theo contract. |
| **Có timeout và resource limits?** | Không để child chờ vô hạn hoặc tạo output vô hạn. |
| **Đã drain stdout/stderr đúng?** | Nếu capture pipes, tiêu thụ đồng thời và bounded. |
| **Đã biết cleanup chỉ tác động file/process lab?** | Không wildcard rộng, không kill tiến trình ngoài scope. |
| **Có nhiều tầng child process?** | Kiểm tra environment tại process đích, không chỉ launcher đầu. |
| **Có test chạy trên Windows?** | Giữ OS-required keys, dùng process environment mapping tường minh. |
| **Có phụ thuộc filesystem/network không?** | Ghi nhận riêng; env -i không cô lập các tài nguyên đó. |
| **Báo cáo có an toàn không?** | Không log raw env, credential, argv chứa secrets hoặc path nhạy cảm. |
| **Regression test có đủ Normal/Minimal/Explicit/Negative?** | Bảo đảm không che dependency bằng fallback ngầm. |
| **Kết luận đã có bằng chứng?** | Thay từng nhóm biến, tái hiện kết quả và lưu lý do allowlist. |

### 26.1. Mẫu hợp đồng allowlist cho một ứng dụng

~~~text
Command:   absolute-path-to-validated-tool
Argv:      fixed and quoted/structured
CWD:       isolated test workspace
Stdin:     explicitly provided or closed
Stdout:    bounded capture, validated
Stderr:    bounded diagnostics, sanitized
Timeout:   finite, with cleanup of owned child

Environment:
  PATH:    explicit toolchain search path
  LANG:    supported locale if text needs it
  HOME:    isolated directory if config/cache is needed
  TMPDIR:  controlled writable temporary directory
  APP_*:   only keys accepted by this tool

Omitted:
  Credentials and cloud agent sockets unless required
  Developer-specific runtime flags
  Undocumented config and proxy overrides
~~~

Đây là **hợp đồng mẫu**, không phải yêu cầu mọi app đều cần PATH, LANG, HOME và TMPDIR. Nếu một tool chỉ cần executable tuyệt đối và một input cố định, môi trường có thể nhỏ hơn. Nếu tool thật sự cần proxy/CA hoặc OS variables, hãy thêm chúng với lý do có thể kiểm tra.

### 26.2. Cây quyết định khi test Minimal thất bại

~~~text
                Minimal environment test FAIL
                             |
                             v
                     Spawn thành công?
                       /           \
                     Không          Có
                      |              |
                      v              v
                Executable,     Exit code/output?
                loader, PATH,       /        \
                OS variables     Missing      Invalid result
                                   |               |
                                   v               v
                            Kiểm tra config      Locale/TZ,
                            và input presence   cwd, files,
                                   |            tool version
                                   v               |
                           Thêm một biến/          |
                           nguồn mỗi lượt         |
                                   \               /
                                    v             v
                                 Test lại và xác minh
                                          |
                                          v
                            Ghi dependency + regression
~~~

### 26.3. Những điều tối thiểu phải lưu khi review

Một quyết định thêm environment key vào allowlist nên có: **tên key**, **process sử dụng**, **mục đích**, **source tin cậy**, **validation**, **khả năng chứa secret**, **platform support** và **test chứng minh thiếu nó thì fail hoặc thay đổi kết quả**. Những thông tin đó giúp tránh việc allowlist phình to thành bản sao environment của developer.

## 27. Tài liệu tham khảo chính thức

Các tài liệu sau mô tả cơ chế environment, startup và tạo process; kiểm tra phiên bản của OS/runtime đích trước khi dựa vào một option cụ thể:

- [POSIX — env utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/env.html): khái niệm chạy command với môi trường được cung cấp, ngữ nghĩa `-i`.
- [GNU Coreutils — env](https://www.gnu.org/software/coreutils/manual/coreutils.html#env-invocation): các lựa chọn `-i`, `-u`, thiết lập biến trước command.
- [POSIX — Environment Variables](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap08.html): ý nghĩa các biến environment chuẩn và tính phụ thuộc locale.
- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): interactive/login/non-interactive và `BASH_ENV`.
- [GNU Bash Manual — Environment](https://www.gnu.org/software/bash/manual/html_node/Environment.html): cách shell đưa exported variables vào environment của command.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): tham số `env`, `run`, `Popen`, timeout và streams.
- [Python Standard Library — os.environ](https://docs.python.org/3/library/os.html#os.environ): environment mapping của process Python.
- [Node.js — child_process](https://nodejs.org/api/child_process.html): `spawn()`, `env` và standard streams.
- [Node.js — process.env](https://nodejs.org/api/process.html#processenv): process environment trong Node runtime.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): `environment()`, `directory()`, `redirectErrorStream()`.
- [Microsoft Learn — Environment Variables in PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): `Env:`, Process/User/Machine scopes.
- [Microsoft Learn — ProcessStartInfo.EnvironmentVariables](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.environmentvariables): cấp environment cho child process.
- [freedesktop.org — XDG Base Directory Specification](https://specifications.freedesktop.org/basedir-spec/latest/): ý nghĩa XDG_CONFIG_HOME/XDG_RUNTIME_DIR và các yêu cầu của runtime directory.
- [Dockerfile reference — ENV](https://docs.docker.com/reference/dockerfile/#env): environment được khai báo trong image/container.

**Lưu ý:** Tài liệu về `env -u`, lựa chọn `Start-Process` và các biến của toolchain có thể khác theo hệ. Không xem ví dụ của GNU/Linux là đặc tả cho Windows PowerShell, CMD hoặc mọi Unix.

## 28. Tổng kết

**Chạy với tập biến tối thiểu** là một kỹ thuật kiểm thử sự **khai báo đầy đủ của cấu hình**, không phải mục tiêu làm mọi command chạy trong môi trường rỗng. Ý tưởng là thay environment kế thừa rộng lớn bằng một **allowlist có lý do**, rồi quan sát điều gì thay đổi.

~~~text
Normal run
   |
   v
Minimal environment run (env -i / child env mapping)
   |
   +-- FAIL?  ->  Xác minh executable, cwd, input, PATH,
   |               HOME/config, locale, proxy/CA, runtime flags
   |                  |
   |                  v
   |              Thêm từng input có bằng chứng
   |                  |
   |                  v
   |              Explicit run + negative tests
   |
   +-- PASS?  ->  So sánh output/side effects, không chỉ exit 0
                      |
                      v
                Ghi hợp đồng và regression test
~~~

| Công cụ | Cơ chế tạo child environment tối thiểu |
|---|---|
| POSIX/GNU-BSD Unix shell | `env -i KEY=value ... executable argv...`. |
| POSIX shell, chỉ bỏ một tên | `env -u NAME ...` khi hỗ trợ, hoặc `(...)` + `unset`. |
| Python | `subprocess.run(..., env=explicit_dict)`. |
| Node.js | `spawn(executable, args, {env: explicitObject})`. |
| Java | `ProcessBuilder.environment().clear()` rồi `put` đúng keys. |
| Windows/PowerShell | Tạo child qua `ProcessStartInfo` với environment mapping riêng và giữ các OS-required keys. |

Những biến như `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_ALL`, `TZ` hoặc proxy/CA **không cần giống nhau ở mọi tool**. Chỉ thêm khi một test có thể chứng minh vai trò, giá trị được phép và hành vi khi biến thiếu hoặc invalid. Dùng isolated fixtures thay vì vô tình phụ thuộc real-home, user profiles hoặc credentials của developer.

**Quan trọng nhất:** `env -i` không làm sạch filesystem, working directory, quyền, mạng, tool versions hoặc identity. Một phép thử tốt phải kiểm soát cả những yếu tố ấy theo nhu cầu, có timeout/quota và tránh log bí mật.

**Ghi nhớ cuối bài:** **Không sao chép nguyên environment từ máy phát triển để che lỗi. Hãy chạy trong child environment tối thiểu, bổ sung từng phụ thuộc có bằng chứng, kiểm chứng hành vi đầu ra và lưu allowlist như một phần hợp đồng chạy tự động.**
