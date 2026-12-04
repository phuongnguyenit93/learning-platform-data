# So sánh biến cục bộ, biến export và cấu hình lưu lâu dài

Bạn gõ `PROJECT_MODE=dev` trong Bash rồi chạy một chương trình: tại sao chương trình ấy không thấy biến? Bạn thêm `export PROJECT_MODE=dev` thì chương trình thấy, nhưng mở terminal mới lại mất giá trị. Một người khác sửa `~/.bashrc`, tưởng tất cả script và service sẽ lập tức nhận cấu hình mới. Trên Windows, một biến PowerShell `$projectMode` không xuất hiện trong `$env:PROJECT_MODE`; đặt biến môi trường ở phạm vi User lại không làm phiên PowerShell đang mở tự cập nhật.

Những kết quả này không mâu thuẫn. Chúng phản ánh **ba trục độc lập**: (1) biến tồn tại và có thể được tham chiếu trong **scope** nào, (2) biến có được đưa vào **environment của tiến trình con** hay không, và (3) nguồn cấu hình có được **nạp trong những phiên tương lai** hay không.

Bài **“So sánh biến cục bộ, biến export và cấu hình lưu lâu dài”** thuộc chương **Thực hành** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Theo mục tiêu module, người học sẽ thực hành shell, quoting, môi trường, PATH, script và kiểm soát tiến trình, đồng thời phân biệt Bash với PowerShell để tự động hóa dễ kiểm tra, ít tác dụng phụ.

> **Mấu chốt:** **Export không phải lưu lâu dài.** “Lưu lâu dài” thường có nghĩa một *cấu hình được đọc trong phiên tương lai*, không phải sửa hồi tố environment của những tiến trình đang chạy. Và “local variable” trong Bash function khác với “shell variable chưa export”: cần gọi đúng loại ở từng thí nghiệm.

## 1. Mục tiêu thực hành

Sau bài này, bạn sẽ có thể:

- Nêu khác biệt giữa biến shell chưa export, biến export và cấu hình startup.
- Phân biệt Bash `local` (scope của function) với biến chỉ tồn tại trong shell hiện hành.
- Chứng minh child process kế thừa environment snapshot còn shell variables chưa export thì không.
- Quan sát vì sao child không thể tự ghi biến trở lại parent.
- So sánh `VAR=value`, `export VAR=value` và `VAR=value command`.
- Phân biệt `unset VAR` với `VAR=''` và biến chưa được export.
- Biết khi nào `source` thay current shell, khi nào chạy script tạo process mới.
- Dự đoán kết quả với subshell, command substitution và pipeline.
- Mô tả chính xác Bash login/interactive/noninteractive startup behavior và các files liên quan.
- Thực hiện mô phỏng cấu hình lâu dài **chỉ trong thư mục tạm** trước khi quyết định sửa profile thật.
- Hiểu `PATH` idempotency và rủi ro thứ tự thư mục, biến trống và bản sao.
- Phân biệt PowerShell `$name` với `$env:NAME`, function scope và profile.
- Biết khác nhau giữa PowerShell Process/User/Machine environment trên Windows.
- Hiểu CMD `set` và `setx`, cũng như lý do không dùng `setx` bừa bãi.
- Nhận diện các khác biệt giữa terminal, CI, SSH, container, WSL và systemd.
- Xây bảng chẩn đoán cho trường hợp “terminal thấy biến, script không thấy”.
- Thiết kế cấu hình an toàn, không source file chưa tin cậy hoặc đưa secrets vào logs.
- Hoàn thành bài tập có đáp án và checklist xác nhận.

## 2. Ba khái niệm cần tách

| Đặc tính | Biến trong shell hiện tại | Biến được export | Cấu hình được lưu để nạp về sau |
| --- | --- | --- | --- |
| Tồn tại trong shell hiện tại? | Có, khi còn scope | Có | Chỉ khi được nạp hoặc set |
| Child process nhìn thấy? | Không tự động | Thường có, qua environment | Chỉ nếu launcher/startup code thiết lập rồi truyền đi |
| Terminal độc lập đã mở nhìn thấy? | Không tự động | Không tự động | Không tự động; cần cơ chế nạp/cập nhật phù hợp |
| Terminal mở trong tương lai nhìn thấy? | Không bảo đảm | Không bảo đảm | Có thể, nếu loại session đó đọc cấu hình |
| Có thể thay parent process không? | Không qua child thường | Không qua child thường | Không hồi tố |
| Ý nghĩa với Bash | Shell variable, function-local scope | Thuộc tính export của shell variable | `.bashrc`, profile hoặc launcher config |
| Ý nghĩa với PowerShell | PowerShell variable `$x` | Environment entry `$env:X` | PowerShell profile hoặc User/Machine setting |

**Export là trạng thái của biến trong một shell process**, không phải một lệnh ghi database hệ thống. Còn startup file là **mã hoặc dữ liệu cấu hình được shell/launcher đọc** khi tạo phiên; nó không phải một loại biến.

## 3. Sơ đồ tiến trình: parent → child, không tự có chiều ngược

~~~mermaid
flowchart TD
    P["Parent shell\nLAB_ONLY=one\nexport LAB_SENT=two"] -->|Launch child with environment| C["Child shell\nLAB_SENT=two\nLAB_ONLY absent"]
    P -->|Launch sibling| S["Another child\nLAB_SENT=two"]
    C -->|Change LAB_SENT=child| D["Child's own environment"]
    D -. "Does not rewrite parent" .-> P
    F["Startup config file"] -->|Read at designated startup| N["Future shell process"]
~~~

- Shell có thể giữ **biến nội bộ** không thuộc process environment.
- Khi shell launch external command, những biến đánh dấu **exported** thường được đưa vào environment do launcher cung cấp.
- Child nhận **bản giá trị lúc được khởi chạy**, chứ không có một đường chia sẻ biến trực tiếp cho phép ghi ngược vào parent.
- Child có thể tự set/unset, nhưng những thay đổi đó không cập nhật parent hoặc sibling đã chạy.
- Một terminal mới có environment phụ thuộc **process cha/launcher** của terminal và các startup steps, không đơn giản phụ thuộc terminal khác.

> Trong lab, mọi tên biến đều dùng prefix `LAB_` để tránh đụng cấu hình thật. Những biến này chỉ phục vụ minh họa, không nên chứa passwords hoặc tokens.

## 4. Bash: gán biến không đồng nghĩa export

Trên Bash, phép gán:

~~~bash
LAB_ONLY='alpha'
printf 'in current shell: %s\n' "$LAB_ONLY"
~~~

tạo một shell variable trong scope hiện hành. Nó không tự đánh dấu biến để truyền cho external commands.

### Quan sát qua Bash child

~~~bash
LAB_ONLY='alpha'
bash -c 'printf "child sees: <%s>\n" "${LAB_ONLY-unset}"'
~~~

Nếu `LAB_ONLY` trước đó chưa được export trong môi trường thừa kế, child sẽ in `<unset>`.

**Điều kiện quan trọng:** Nếu cùng biến đã được exported ở shell parent trước thí nghiệm, phép gán mới **không hủy export attribute**. Để làm phép thử tái lập, cần dùng biến tên mới hoặc `export -n LAB_ONLY` theo Bash sau khi đánh giá tác động. Đừng suy một lệnh gán đơn lẻ luôn tạo biến unexported.

### Biến môi trường được kế thừa có thể bị sửa giá trị

Nếu parent nhận `LAB_X` từ môi trường ở trạng thái exported, gán `LAB_X=new` thường vẫn giữ export attribute. Vì thế cần phân biệt **giá trị** và **thuộc tính export**.

## 5. Bash: `export` làm child thấy giá trị hiện tại

~~~bash
LAB_SENT='bravo'
export LAB_SENT

bash -c 'printf "child sees: <%s>\n" "${LAB_SENT-unset}"'
~~~

Lúc này child được tạo từ parent sẽ nhận `LAB_SENT=bravo` qua environment (nếu launcher không lọc environment).

### Cú pháp rút gọn

~~~bash
export LAB_SENT='bravo'
~~~

Cả hai cách cùng đặt value và export attribute trong Bash.

### Không phải “toàn hệ thống”

- Một terminal khác đang mở sẽ không tự có `LAB_SENT`.
- Một process đã chạy không tự nhận value mới.
- Đóng shell parent có thể làm mất giá trị khỏi các phiên tương lai nếu không có nguồn cấu hình khác.
- Export không thay đổi environment của system service hoặc container độc lập.
- Program có thể lọc hoặc ghi đè variables theo security policy.

**Kết luận lab:** `export` là cơ chế **truyền xuống process tree**, không phải chức năng lưu trong registry/profile.

## 6. Bash: nhìn biến shell và environment là hai phép quan sát khác nhau

~~~bash
LAB_ONLY='only-in-shell'
export LAB_SENT='sent-to-child'

declare -p LAB_ONLY LAB_SENT
env | grep '^LAB_'
~~~

`declare -p` là Bash builtin hiển thị declaration/attributes; `env` là external utility thường chỉ thấy **exported environment** được truyền cho process đó.

### Lưu ý khi quan sát

- `declare -p LAB_SENT` có thể hiển thị `declare -x` nếu biến exported.
- `env` không tự thấy biến chỉ có trong shell khi không export.
- `grep '^LAB_'` chỉ là cách lọc dữ liệu **lab giả**; không dùng `env | sort` trong CI chứa secrets.
- `declare` là Bash-specific; POSIX `sh` có cú pháp/khả năng khác.
- Sự xuất hiện của một biến trong `env` chỉ chứng minh process `env` nhận được entry đó, không bảo đảm mọi launcher/service sẽ nhận giống hệt.

### Đối chiếu với `printenv`

~~~bash
printenv LAB_SENT
~~~

Nhiều Unix-like hosts có `printenv` để kiểm tra value được export. Không coi thiếu `printenv` trên máy tối giản là biến không tồn tại: đó có thể chỉ là thiếu utility.

## 7. Lab A — Biến shell và biến export trong process tree

Đặt thí nghiệm trong `(...)` để không làm thay đổi shell chính:

~~~bash
(
    unset LAB_ONLY LAB_SENT
    LAB_ONLY='alpha'
    LAB_SENT='bravo'
    export LAB_SENT

    printf 'parent: ONLY=%s SENT=%s\n' "$LAB_ONLY" "$LAB_SENT"
    bash -c '
        printf "child: ONLY=<%s> SENT=<%s>\n" \
            "${LAB_ONLY-unset}" "${LAB_SENT-unset}"
    '
)
~~~

### Hãy dự đoán

Parent in được cả hai biến không? Child in được `LAB_ONLY` không? Khi kết thúc dấu `)`, shell bạn đang dùng có bị sửa hai biến hay không?

### Đáp án

~~~text
parent: ONLY=alpha SENT=bravo
child: ONLY=<unset> SENT=<bravo>
~~~

Parent giữ cả hai biến, nhưng chỉ `LAB_SENT` được truyền vào child. Toàn bộ lệnh nằm trong subshell nên các thao tác `unset`/export không trực tiếp đổi shell chính. Việc child không thấy `LAB_ONLY` **không có nghĩa** biến ấy là function-local: nó là biến shell chưa được export.

## 8. Lab B — `VAR=value command` áp dụng cho một invocation

~~~bash
(
    unset LAB_PHASE
    LAB_PHASE='normal'
    LAB_PHASE='temporary' bash -c 'printf "child: %s\n" "$LAB_PHASE"'
    printf 'parent: %s\n' "$LAB_PHASE"
)
~~~

### Đáp án

~~~text
child: temporary
parent: normal
~~~

Assignment ngay trước external command tạo environment entry cho invocation ấy, không ghi giá trị `temporary` về parent.

**Giới hạn:** `VAR=value command` là shell syntax, không phải argument tự động của Python/Node APIs. POSIX special builtins và shell contexts đặc biệt có nuances khác; ví dụ chủ ý gọi external `bash`.

## 9. Lab C — `unset` khác gán chuỗi rỗng

Ba trạng thái quan trọng: **unset**, **set-empty**, **set-nonempty**.

~~~bash
(
    unset LAB_FLAG
    printf 'unset: <%s> / present=%s\n' \
        "${LAB_FLAG-unset}" "${LAB_FLAG+x}"

    LAB_FLAG=''
    printf 'empty: <%s> / present=%s\n' \
        "${LAB_FLAG-unset}" "${LAB_FLAG+x}"

    LAB_FLAG='on'
    printf 'value: <%s> / present=%s\n' \
        "${LAB_FLAG-unset}" "${LAB_FLAG+x}"
)
~~~

### Đáp án

~~~text
unset: <unset> / present=
empty: <> / present=x
value: <on> / present=x
~~~

`${LAB_FLAG+x}` kiểm tra biến **đã set** hay chưa. `${LAB_FLAG-unset}` dùng fallback khi unset; `${LAB_FLAG:-unset}` dùng fallback cả khi unset và khi value rỗng.

### Khi export empty value

~~~bash
(
    unset LAB_FLAG
    export LAB_FLAG=''
    bash -c 'printf "entry present: %s\n" "${LAB_FLAG+x}"'
)
~~~

Child có thể nhận environment entry `LAB_FLAG=` với value rỗng. `unset` và `export NAME=''` dẫn đến ứng dụng xử lý khác nếu nó kiểm tra sự hiện diện của biến.

## 10. Lab D — Bash `local` có phạm vi function

~~~bash
(
    LAB_COLOR='outer'
    show_color() {
        local LAB_COLOR='inner'
        printf 'inside: %s\n' "$LAB_COLOR"
    }
    show_color
    printf 'after: %s\n' "$LAB_COLOR"
)
~~~

### Đáp án

~~~text
inside: inner
after: outer
~~~

`local` trong Bash tạo biến thuộc scope của function. Bash sử dụng **dynamic scoping** cho function locals: function được gọi bên trong có thể thấy một local của caller theo lookup rules, trừ khi bị shadow.

### Function-local không đồng nghĩa exported

~~~bash
(
    unset LAB_LOCAL
    demo() {
        local LAB_LOCAL='inside'
        bash -c 'printf "child: <%s>\n" "${LAB_LOCAL-unset}"'
    }
    demo
)
~~~

Child thấy `<unset>` vì biến chưa export. Một function-local vẫn có thể mang export attribute nếu khai báo phù hợp: **scope** và **export** là hai thuộc tính độc lập.

`local` không bắt buộc được hỗ trợ giống hệt trên mọi POSIX `sh`; ví dụ này là Bash-specific.

## 11. Lab E — Child không cập nhật environment của parent

~~~bash
(
    export LAB_PARENT='before'
    bash -c '
        LAB_PARENT="after"
        export LAB_PARENT
        printf "in child: %s\n" "$LAB_PARENT"
    '
    printf 'after child in parent: %s\n' "$LAB_PARENT"
)
~~~

### Đáp án

~~~text
in child: after
after child in parent: before
~~~

Child có thể thay environment của **chính nó**, nhưng không gửi một phép gán ngược lên parent. Parent phải chủ động đọc output/file/IPC và cập nhật biến nếu muốn. Đây cũng là lý do `bash -c 'cd /tmp'` không làm cwd của parent thành `/tmp`.

## 12. Lab F — Chạy script khác với `source`

Giả sử một file **đã được review, đáng tin** chứa:

~~~bash
LAB_FROM_FILE='loaded'
export LAB_FROM_FILE
~~~

So sánh:

~~~bash
bash ./trusted-env.sh
# Child đọc script, kết thúc; parent không tự được cập nhật.

. ./trusted-env.sh
# Current shell đọc và chạy script; parent đổi giá trị ngay.
~~~

`source`/`.` thực thi **mã shell** trong phiên hiện tại: file có thể sửa PATH, cwd, traps, functions, shell options, gọi commands và gây side effects. Không dùng `source` với `.env` hoặc script lấy từ nguồn chưa tin cậy chỉ vì nó trông như dữ liệu `KEY=value`.

### Điều kiện môi trường

Trong Bash, `source` là cú pháp quen thuộc; `.` là dot command có trong POSIX shell nhưng rules tìm file có thể khác khi không dùng một path cụ thể. Viết `. ./trusted-env.sh` giúp rõ đối tượng cần nạp và không dựa vào PATH lookup.

## 13. Subshell, command substitution và pipeline

Các cấu trúc sau có thể làm biến “không tồn tại sau lệnh”:

~~~bash
(
    LAB_INNER='subshell'
)
# Thay đổi trong dấu (...) không tự truyền ngược shell gọi.
~~~

~~~bash
LAB_RESULT=$(printf 'generated')
# String stdout được capture và gán vào shell gọi.
# Nhưng phép gán riêng bên trong command substitution thường không truyền ngược.
~~~

~~~bash
printf 'hello\n' | while IFS= read -r line; do
    LAB_LINE="$line"
done
# Trong Bash thông thường loop chạy trong subshell khi là stage pipeline.
~~~

Bash có option `lastpipe` với điều kiện riêng, khiến stage cuối đôi khi chạy trong current shell. Những shells khác còn có behavior khác. Đừng giả định mọi pipeline luôn/nếu không luôn tạo subshell.

Nếu cần giữ biến trong Bash sau loop, dùng một input redirection (với text file được phép đọc):

~~~bash
while IFS= read -r line; do
    LAB_LINE="$line"
done < input.txt
~~~

Không dùng ví dụ để xử lý **filename tùy ý có newline**; khi đó cần protocol NUL-delimited hoặc filesystem APIs.

## 14. Exported function khác exported variable

Bash có `export -f function_name` để truyền function definition cho một số Bash child processes theo format environment đặc thù. Đây không phải feature chung của POSIX `sh`, PowerShell, Windows processes hoặc mọi runtime.

### Những điều cần nhớ

- Function **không được export tự động** chỉ vì được định nghĩa trong Bash.
- Environment chuẩn truyền name/value strings, không mang cấu trúc function theo cách portable.
- Bash-specific function export có lịch sử rủi ro bảo mật và có thể bị launcher/runtime lọc.
- Không dùng `export -f` làm giao diện cấu hình ổn định giữa các ứng dụng.
- Khi cần tái sử dụng hàm, đặt code trong **file thư viện được tin cậy**, rồi nạp theo quy trình đã quản trị.

### Thiết kế portable

Đối với một child program viết bằng Python/Node/Go, truyền giá trị cấu hình qua **exported string environment entries**, command arguments hoặc config file được parse đúng schema. Không trông đợi chương trình hiểu Bash functions, associative arrays hoặc shell aliases.

## 15. Lưu lâu dài là lưu **nguồn cấu hình**, không lưu process state

Khi bạn chạy:

~~~bash
export LAB_MODE='development'
~~~

environment của Bash hiện tại và các child mới có thể chứa `LAB_MODE`. Nhưng việc đóng shell rồi mở một shell độc lập không tự làm lệnh này được chạy lại.

Để cấu hình có hiệu lực trong **một nhóm phiên tương lai**, bạn cần một cơ chế phù hợp, ví dụ:

- Startup file do Bash đọc ở chế độ thích hợp.
- Environment do desktop/session manager truyền vào terminal.
- Cấu hình User/Machine ở Windows cùng launcher làm mới environment.
- Configuration của service manager, scheduled task, container, CI job.
- Application-specific config file (được **chương trình** đọc, không nhất thiết export).

### Sơ đồ vòng đời

~~~mermaid
flowchart TD
    C["Config file / user setting"] -->|Read during startup| L["Launcher or shell process"]
    L --> E["Process environment"]
    E -->|Inherit when created| K["New child process"]
    C -. "Does not retroactively update" .-> R["Already running processes"]
    K -. "Child assignment does not update" .-> L
~~~

### Hai ý nghĩa của “vẫn còn”

- **Tệp cấu hình vẫn còn trên disk:** nội dung sẽ chờ một cơ chế nạp cụ thể.
- **Biến còn trong environment:** chỉ đúng với những processes đã được set/inherit và chưa thay đổi nó.

Đây là lý do “đã thêm vào profile nhưng current terminal chưa thấy” có thể là behavior đúng.

## 16. Bash startup files phụ thuộc login/interactive mode

Các trường hợp thường gặp với Bash được gọi theo cách thông thường:

| Kiểu Bash | File/nguồn thường được đọc | Điều cần nhớ |
| --- | --- | --- |
| **Interactive login Bash** | `/etc/profile` và **file đầu tiên có thể đọc** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` | Những files này có thể tự source `~/.bashrc` |
| **Interactive non-login Bash** | `~/.bashrc` | Không mặc định đọc `~/.profile` |
| **Noninteractive Bash script** | Không tự đọc `~/.bashrc`; Bash có thể đọc file theo `BASH_ENV` | `BASH_ENV` cần được cấu hình/cấp rõ, có rủi ro khi không tin cậy |
| **Bash invoked as `sh`** | Có rules compatibility/startup riêng | Không suy dùng đầy đủ quy tắc Bash bình thường |
| **Remote, SSH, vendor integration** | Có ngoại lệ đặc thù theo shell/launcher | Phải quan sát phiên thực tế |

Bảng là mô hình đọc cho **Bash**, không phải quy tắc cố định cho mọi terminal emulator. Nhiều macOS mới dùng Zsh làm shell mặc định; Fish/PowerShell có profile khác.

### Thí nghiệm dự đoán

Nếu bạn thêm:

~~~bash
export LAB_TEAM='alpha'
~~~

vào `~/.bashrc`, một **interactive non-login Bash** mới có thể thấy giá trị, nhưng lệnh `bash -c '...'` được gọi noninteractive thường **không tự đọc `~/.bashrc`**. Nó vẫn có thể nhìn thấy giá trị **nếu parent đã export**, vì inheritance là cơ chế độc lập với startup file.

### Vấn đề cấu hình không chắc chắn

Một file startup có thể chứa điều kiện `[[ $- == *i* ]]` hoặc `case $- in *i*) ...`, có thể return sớm, overwrite PATH, source file khác hoặc gây side effects. Vì vậy không suy “file có dòng export” đồng nghĩa mọi Bash process nhận giá trị ấy.

## 17. `.bashrc` và `.profile` không dùng thay thế mù quáng

Một số hệ có:

~~~text
~/.bashrc         interactive Bash (thường non-login)
~/.bash_profile   user login Bash, nếu hiện hữu và được đọc
~/.bash_login     fallback của login Bash nếu file trước không được đọc
~/.profile        fallback login Bash nếu hai file trước không được đọc
~~~

### Không có nghĩa tất cả file đều chạy cùng lúc

Bash login shell đọc **file đầu tiên có thể đọc** trong thứ tự nói trên (cộng global profile theo điều kiện). Nếu `~/.bash_profile` đã tồn tại, Bash thường không tiếp tục đọc `~/.profile` như một phần tự động của cùng chuỗi lựa chọn.

Các distro có quy ước cho `~/.profile` hoặc `~/.bash_profile` **source `~/.bashrc`** khi thích hợp. Đó là code do distro/user thiết lập, không phải cơ chế tự động bắt buộc của Bash.

### Vấn đề khi viết cấu hình vào sai file

- Đưa output/interactive prompt vào startup file có thể làm SSH/automation không hoạt động.
- Đặt export chỉ trong interactive startup file có thể không đến với noninteractive CI script chạy độc lập.
- Đặt command tốn thời gian vào file login có thể làm mọi login shell chậm hoặc lỗi.
- Dùng dotfile của shell khác (Zsh, Fish, PowerShell) không khiến Bash tự đọc.

### Thay đổi an toàn

Chỉ sửa profile được người dùng/đơn vị quản trị cho phép, sao lưu và review trước. Bài này ưu tiên **mô phỏng bằng file trong thư mục tạm** thay vì yêu cầu trực tiếp thay dotfiles cá nhân.

## 18. Lab G — Mô phỏng “cấu hình lưu lâu dài” mà không sửa profile thật

Đoạn Bash dưới tạo file `config.sh` **trong thư mục tạm**, nạp ở một child shell và so với child không nạp. Nó không chỉnh `~/.bashrc` hay `/etc/profile`.

~~~bash
(
    lab_dir=$(mktemp -d) || exit 1
    trap 'rm -f -- "$lab_dir/config.sh"; rmdir -- "$lab_dir"' EXIT

    printf '%s\n' "export LAB_PERSIST_SIM='from-file'" > "$lab_dir/config.sh"

    unset LAB_PERSIST_SIM
    printf 'no load: '
    bash -c 'printf "<%s>\n" "${LAB_PERSIST_SIM-unset}"'

    printf 'explicit load: '
    bash -c '. "$1"; printf "<%s>\n" "$LAB_PERSIST_SIM"' \
        bash "$lab_dir/config.sh"

    printf 'another child, no load: '
    bash -c 'printf "<%s>\n" "${LAB_PERSIST_SIM-unset}"'
)
~~~

### Kết quả dự kiến

~~~text
no load: <unset>
explicit load: <from-file>
another child, no load: <unset>
~~~

File có nội dung `export LAB_PERSIST_SIM=...` vẫn tồn tại trong lab **cho đến cleanup**, nhưng chỉ child có lệnh `. "$1"` mới được file set giá trị. Đó là khác biệt quan trọng giữa **lưu config ở disk** và **nạp config vào một process**.

### Điều kiện an toàn

Đây là code `source` một file **do chính lab tạo với nội dung cố định**, không phải file từ người khác. Nếu `mktemp` không có sẵn hoặc mount temp có policy khác, đừng sửa bằng sudo; chọn môi trường lab phù hợp.

## 19. `BASH_ENV` và noninteractive Bash: tác động khó nhìn thấy

Khi Bash chạy noninteractive theo các quy tắc bình thường, nó có thể kiểm tra `BASH_ENV` và đọc nội dung file được chỉ định. Đây là **cơ chế startup**, khác với việc `export LAB_MODE` truyền biến trực tiếp.

### Ví dụ ý tưởng (không áp vào CI thật)

~~~bash
# Khái niệm: khi biến BASH_ENV được truyền cho child Bash,
# shell có thể nạp file cấu hình theo semantics Bash.
# Không chạy với một file chưa được review.
~~~

### Những rủi ro

- Cấu hình có thể chạy code khi bạn chỉ định chạy một Bash script tưởng như độc lập.
- Nếu `BASH_ENV` hoặc file đích bị attacker kiểm soát, script có thể nhận code/config ngoài mong muốn.
- Bash startup behavior còn phụ thuộc invocation mode, privileged mode và các exceptions.
- Một CI runner/container có thể chủ động lọc hoặc ghi đè biến này.

### Thiết kế đáng tin

Với automation, ưu tiên **explicit environment/config** ở job, service hoặc command launcher. Không dựa vào dotfile hoặc `BASH_ENV` vô hình của developer laptop như một dependency bắt buộc.

## 20. Lab H — Cấu hình trong file khác export trực tiếp

Bạn có file cấu hình dữ liệu (ví dụ):

~~~text
LAB_REGION=ap-southeast
LAB_RETRIES=3
~~~

File này **không tự** thay process environment. Nó chỉ có hiệu lực khi:

- Một shell/launcher **chạy code để gán và export**.
- Một application chủ động parse file rồi dùng values.
- Một service manager/config loader được cấu hình nhận file theo schema của nó.

### Phân biệt ba thiết kế

| Thiết kế | Hành vi | Trade-off |
| --- | --- | --- |
| `export LAB_REGION=...` trong shell hiện tại | Child mới inherit value | Tạm thời, theo process tree |
| Source file shell tin cậy có `export` | Thay current shell rồi descendants | Source chạy **shell code**, nhiều tác dụng phụ |
| Application đọc file JSON/TOML/YAML/INI theo schema | Ứng dụng lấy config theo hợp đồng | Không đòi toàn environment phải thay |

### Không tự giả định mọi `.env` được nạp

Dotenv là một **convention** có nhiều parser/library khác nhau; không phải Unix shell hoặc Windows tự tìm `.env` trong current directory. Parser của một tool có thể không hỗ trợ shell substitutions, quotes hoặc `export` keyword. Nên có schema và test với **chính loader được sử dụng**.

## 21. `PATH`: biến exported đặc biệt nhưng vẫn theo ba lớp

`PATH` chứa một danh sách directories mà nhiều shells/processes dùng khi tra cứu commands. Trên POSIX, dấu phân cách entries thường là `:`; Windows thường dùng `;`.

~~~bash
printf 'Current PATH contains %s bytes\n' "${#PATH}"
~~~

Chỉ in **độ dài** để quan sát an toàn hơn thay vì dump toàn bộ paths. Trong thực tế có thể cần xem từng entry nhưng phải cân nhắc privacy/trust.

### Cạm bẫy khi nối PATH

~~~bash
PATH="$PATH:$HOME/.local/bin"
export PATH
~~~

Được viết vào startup file và thực thi nhiều lần có thể tạo **bản sao lặp lại**. Nếu `PATH` ban đầu rỗng, cách nối trên có thể tạo một entry rỗng; trên nhiều POSIX implementations, một empty PATH component có thể có ngữ nghĩa tìm ở current directory — nguy cơ bảo mật.

### Không coi PATH là app config vĩnh viễn

PATH được lưu/khởi tạo theo shell/launcher/OS cụ thể. Chỉnh PATH trong một child không sửa current desktop session hay Windows Registry. Chỉnh một file config không tự kích hoạt re-resolution trong processes đã chạy.

## 22. Mẫu Bash thêm PATH tránh trùng lặp, trong phạm vi rõ ràng

Một mẫu Bash/POSIX-like với directory đã được tin cậy:

~~~bash
# Chỉ dùng cho directory đáng tin, owner và permissions phù hợp.
lab_bin="$HOME/.local/bin"

case ":${PATH-}:" in
    *":$lab_bin:"*) ;;
    *) PATH="$lab_bin${PATH:+:$PATH}" ;;
esac
export PATH
~~~

### Giải thích

- `case ":$PATH:"` thêm hai dấu `:` để tìm **một entry đầy đủ**, tránh nhầm `/bin` với `/bin-extra`.
- `${PATH:+:$PATH}` chỉ chèn dấu `:` khi PATH có nội dung, tránh tạo empty entry.
- `export PATH` bảo đảm child mới được truyền value.
- Lặp lại khi directory đã có trong PATH thường không thêm lần nữa.

### Giới hạn

Đây là quy tắc lexical cho PATH entries đơn giản, không canonicalize symlinks hoặc các path spellings tương đương. Một directory có ký tự path/list delimiter đặc biệt có thể làm phép thử không phù hợp; muốn production-hardening cần xác định conventions. Trước khi thêm directory vào PATH, phải kiểm tra **ownership và khả năng ghi của người khác**. Không chèn executable directory user-writable vào đầu PATH của script chạy quyền cao.

## 23. Thêm vào profile phải đi kèm **idempotency** và kiểm thử phiên

Một file startup có thể được source nhiều lần, chẳng hạn do login profile tự source interactive config. Vì thế đoạn cấu hình không nên:

- Lặp PATH entries mỗi lần đọc.
- Tạo background process hoặc ghi log nặng mà không có kiểm soát.
- Ghi ra stdout khi SSH/CI command cần output sạch.
- Có commands không an toàn nếu được chạy ở interactive và noninteractive contexts.
- Gắn secrets vào lịch sử terminal, shell trace hoặc repository.

### Quy trình thay đổi được quản trị

1. Xác định **loại shell** và **loại phiên** cần nhận cấu hình.
2. Chọn đúng file hoặc session/service manager theo policy.
3. Backup trước khi thay; giữ phần sửa nhỏ, dễ rollback.
4. Chỉ dùng executable/trusted files; không source untrusted files.
5. Kiểm thử trong shell/temporary profile riêng nếu có thể.
6. Mở **phiên mới** theo đúng loại để quan sát; không chỉ source trong current shell rồi tuyên bố persistence đã đúng.
7. Kiểm thử child inherit, duplicate PATH, stdout pollution và phiên độc lập.
8. Tài liệu hóa ownership, scope, trường hợp CI/SSH/service dùng cấu hình khác.

Trong bài thực hành này, không cần sửa profile cá nhân hay system profile thật; mô phỏng đã đủ để nắm cơ chế.

## 24. PowerShell có biến ngôn ngữ và environment provider riêng

Trong PowerShell, hai câu sau không tương đương:

~~~powershell
$labMode = 'development'
$env:LAB_MODE = 'development'
~~~

- `$labMode` là **PowerShell variable** trong scope của session/runspace/script/function.
- `$env:LAB_MODE` là entry trong **environment của PowerShell process**.
- Native executables hoặc child PowerShell processes thường nhận `$env:LAB_MODE` khi được launch, không tự nhận `$labMode`.
- Cả hai phép gán này **không tự lưu vào User/Machine environment settings** cho phiên tương lai.

### Đối chiếu với Bash

| Bash | PowerShell | Ý nghĩa |
| --- | --- | --- |
| `LAB_MODE=value` | `$labMode = 'value'` | Biến riêng của shell/ngôn ngữ |
| `export LAB_MODE=value` | `$env:LAB_MODE = 'value'` | Process environment cho descendants |
| `unset LAB_MODE` | `Remove-Item Env:LAB_MODE` | Bỏ environment entry trong process |
| `source ./file.sh` | `. ./file.ps1` | Chạy code trong current scope theo shell syntax |
| Bash startup file | PowerShell `$PROFILE` | Nguồn code có thể được nạp khi khởi động loại session thích hợp |

Cú pháp nhìn tương tự nhưng **scope, language/runtime và startup mechanics khác nhau**. Không copy Bash `export` vào PowerShell và mong nó tự chạy.

## 25. Lab PowerShell A — Biến thường và environment entry

Lab này chỉ đổi process variables với prefix `LAB_`, sau đó khôi phục giá trị environment cũ trong `finally`. Không sửa User/Machine settings.

~~~powershell
$old = [Environment]::GetEnvironmentVariable('LAB_PS_EXAMPLE', 'Process')

try {
    $labOnly = 'local-ps'
    $env:LAB_PS_EXAMPLE = 'env-ps'

    Write-Output "PowerShell variable: $labOnly"
    Write-Output "Environment entry: $env:LAB_PS_EXAMPLE"

    if (Get-Command pwsh -ErrorAction SilentlyContinue) {
        & pwsh -NoProfile -NonInteractive -Command @'
Write-Output "Child PowerShell variable: <$($labOnly)>"
Write-Output "Child env: <$env:LAB_PS_EXAMPLE>"
'@
    } else {
        Write-Output 'pwsh not available: child portion skipped'
    }
}
finally {
    if ($null -eq $old) {
        Remove-Item Env:LAB_PS_EXAMPLE -ErrorAction SilentlyContinue
    } else {
        $env:LAB_PS_EXAMPLE = $old
    }
}
~~~

### Dự đoán/đáp án

- Current PowerShell in `local-ps` và `env-ps`.
- Child `pwsh` không tự có `$labOnly`, vì đó là PowerShell variable của parent.
- Child thấy `$env:LAB_PS_EXAMPLE` với value `env-ps` nếu launcher không lọc variable.
- `-NoProfile` ngăn child nạp PowerShell profile, **không** ngăn environment inheritance từ parent.
- `finally` khôi phục environment entry của process theo value cũ, nhưng không xóa `$labOnly` trong parent PowerShell session. Vì thế lab này chủ ý minh họa hai loại biến; có thể dùng tên mới hoặc xóa `$labOnly` sau lab nếu muốn.

### Giới hạn runtime

`pwsh` là PowerShell 7+ executable. Windows PowerShell 5.1 thường gọi `powershell.exe`; nếu cần thử bản đó, thay child launcher đúng với máy và kiểm tra version. Một process mới tạo có thể có scopes mặc định khác; không suy từ child không thấy `$labOnly` rằng biến global/script scope trong parent đã biến mất.

## 26. PowerShell scope: Local, Script, Global không phải User/Machine environment

Một PowerShell script/function có các scope semantics, ví dụ:

~~~powershell
$labScope = 'outer'

function Show-LabScope {
    $labScope = 'inner'
    Write-Output "inside: $labScope"
}

Show-LabScope
Write-Output "after: $labScope"
~~~

Trong trường hợp function bình thường, phép gán local trong function không tự thay biến cùng tên ở calling scope như một command xuất ngược environment.

### Scope modifiers

- `$local:name`: current local scope.
- `$script:name`: script scope.
- `$global:name`: global scope của PowerShell session/runspace.
- `Set-Variable -Scope ...`: chọn PowerShell variable scope khi thực sự cần.

**Không nhầm `global` với environment của toàn máy**. `$global:labName` không biến thành Windows Machine setting; cũng không tự xuất hiện trong một process độc lập.

### Dot-sourcing PowerShell

~~~powershell
. .\trusted-setup.ps1
~~~

Dot-sourcing chạy script trong current scope thay vì scope riêng do invocation thông thường tạo. Nó cũng chạy **code**; chỉ làm với script đã được tin cậy, không dùng như cơ chế parse dữ liệu không tin cậy.

## 27. PowerShell environment tồn tại ở phạm vi **Process**

~~~powershell
$env:LAB_REGION = 'test'
[Environment]::GetEnvironmentVariable('LAB_REGION', 'Process')
~~~

Cả hai cho thấy environment trong process hiện hành. Child processes được tạo sau đó thường inherit snapshot tương ứng.

### Gỡ môi trường của process

~~~powershell
Remove-Item Env:LAB_REGION -ErrorAction SilentlyContinue
~~~

Không dùng `$env:LAB_REGION = ''` rồi mặc định hành vi **giữ entry rỗng** giống nhau trên Windows PowerShell 5.1 và mọi PowerShell 7.x version: xử lý empty/null environment variables có khác biệt theo phiên.

### Không chia sẻ ngược về shell khác

Một `pwsh` child có thể set `$env:LAB_REGION` nhưng không tự sửa environment của PowerShell parent. Cũng giống Bash, parent phải chủ động đọc output/config rồi cập nhật chính mình nếu muốn.

## 28. PowerShell profile: cấu hình **khi khởi động phiên phù hợp**

PowerShell có automatic variable `$PROFILE` và các paths profile theo user/host, trong đó thường có `CurrentUserCurrentHost`, `CurrentUserAllHosts`, `AllUsersCurrentHost`, `AllUsersAllHosts`.

### Chỉ đọc thông tin

~~~powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
Test-Path -LiteralPath $PROFILE.CurrentUserCurrentHost
~~~

### Mấu chốt

- File profile có thể chạy **PowerShell code**: không source chưa được review.
- Các hosts và phiên PowerShell có thể dùng profile paths khác nhau.
- `pwsh -NoProfile` chủ ý **không nạp profile**, nhưng vẫn có thể nhận inherited environment.
- PowerShell ExecutionPolicy/App Control có thể ảnh hưởng việc chạy profile scripts trên Windows.
- PowerShell được gọi trong CI, remoting, scheduled task hoặc service không nhất thiết dùng profile như terminal cá nhân.
- Sửa file profile không tự thay environment của **mọi process đang chạy**.

### Thiết kế

Nếu automation phụ thuộc một variable, truyền nó qua runner/service configuration hoặc explicit process environment; đừng biến profile interactive thành dependency ẩn của CI.

## 29. Windows User/Machine environment khác Process environment

Trên Windows, .NET cung cấp overload để **đọc** các environment targets:

~~~powershell
[Environment]::GetEnvironmentVariable('LAB_EXAMPLE', 'Process')
[Environment]::GetEnvironmentVariable('LAB_EXAMPLE', 'User')
[Environment]::GetEnvironmentVariable('LAB_EXAMPLE', 'Machine')
~~~

Các target mô tả **nguồn** khác nhau:

| Target | Vai trò thông thường trên Windows | Tác động |
| --- | --- | --- |
| `Process` | Environment block của process hiện tại | Có thể truyền cho child mới |
| `User` | Cấu hình môi trường của tài khoản trong Windows settings/registry | Có thể ảnh hưởng những phiên sau khi launcher nạp lại |
| `Machine` | Cấu hình toàn máy do admin/policy quản lý | Cần quyền quản trị thích hợp và refresh/session rules |

### Chỉ phân tích API ghi, không thực hiện trong lab

~~~powershell
# Minh họa API có khả năng thay persisted Windows User setting.
# KHÔNG chạy nếu chưa có ủy quyền và kế hoạch rollback:
# [Environment]::SetEnvironmentVariable('LAB_EXAMPLE', 'value', 'User')
~~~

Trên non-Windows .NET/PowerShell, target User/Machine có behavior khác hoặc không được hỗ trợ như Windows. Đừng dùng tên target để suy cross-platform semantics.

### Vì sao Windows User setting đổi mà terminal cũ chưa đổi?

Process hiện tại có **environment block riêng**. Việc thay registry/user settings không tự mutate từng process đang sống. Một launcher/desktop có thể cần xử lý thông báo thay đổi, làm mới environment hoặc khởi tạo session mới. Child khởi động từ **parent còn môi trường cũ** có thể tiếp tục inherit value cũ.

**Đáp án trọng tâm:** “Persisted cho future sessions” là một lời hứa có điều kiện về **launcher và thời điểm nạp**, không đồng nghĩa “mọi terminal sẽ thấy ngay”.

## 30. CMD `set` chỉ thay môi trường của cmd.exe hiện hành

Trong CMD:

~~~bat
set "LAB_CMD=alpha"
echo %LAB_CMD%
~~~

`set "NAME=value"` thường là mẫu giúp tránh dấu cách ngoài ý muốn trong value. Nếu bạn mở một `cmd.exe` mới bằng launcher không inherit value, biến ấy không tự tồn tại ở phiên mới.

### Tác động lên child

~~~bat
set "LAB_CMD=alpha"
cmd /c echo %LAB_CMD%
~~~

Trong CMD, `%LAB_CMD%` thường được **CMD gọi bên ngoài mở rộng trước** khi child parse command. Để kiểm tra inheritance mà không bị nhầm parent expansion, cần quoting/escaping đúng theo CMD và bối cảnh batch. Đừng lấy dòng trên làm bằng chứng child đã tự đọc variable.

### Cách quan sát an toàn hơn

Tạo một child CMD đọc environment của chính nó bằng cú pháp được quản lý riêng, hoặc đối chiếu thông qua một executable báo environment của process nó. Ví dụ `set LAB_CMD` trên CMD parent chỉ xác minh chính parent.

### Kết luận

`set` không ghi Windows User/Machine environment. Nó khác `setx`.

## 31. CMD `setx` có thể lưu cho phiên tương lai, nhưng không sửa current CMD

Windows có utility `setx` để ghi environment settings theo target/scope mà nó hỗ trợ. Nhưng đó là **persisted configuration**, không phải `set` trong current CMD.

### Không dùng `setx` tùy tiện

- `setx` không tự cập nhật value trong CMD process đang mở.
- Environment của những processes đã chạy không tự cập nhật.
- Có những giới hạn/version-specific behavior liên quan độ dài, expansion và cách xử lý PATH.
- Với PATH, một phép ghép chuỗi sai có thể gây **mất hoặc biến dạng toàn bộ danh sách**.
- Ghi Machine scope có thể cần quyền admin; corporate policy có thể cấm.
- Lệnh có secrets trong arguments có thể lộ qua history/process logging.

Vì thế bài này **không chạy `setx`**. Nếu cần cấu hình trên Windows thật, ưu tiên workflow Settings/admin API được quản trị, sao lưu value cũ, xác định User/Machine scope, kiểm tra process inheritance sau khi phiên mới được tạo và có rollback.

## 32. Lab PowerShell B — So sánh ba scope bằng **đọc**, không ghi registry

Trên Windows PowerShell/`pwsh`, dùng một tên biến giả:

~~~powershell
$varName = 'LAB_COMPARE_READONLY'

Write-Output 'Current Process:'
[Environment]::GetEnvironmentVariable($varName, 'Process')

Write-Output 'Current User setting:'
[Environment]::GetEnvironmentVariable($varName, 'User')

Write-Output 'Machine setting:'
[Environment]::GetEnvironmentVariable($varName, 'Machine')
~~~

### Dự đoán/giải thích

- Ba kết quả có thể khác nhau hoặc `$null`.
- `Process` là điều process hiện tại đang có.
- User/Machine là các settings được hệ điều hành dùng khi cấu tạo những environments sau này theo launcher/policy.
- Một value ở User/Machine chưa chắc xuất hiện ngay trong Process do thứ tự kế thừa và refresh.
- Trên non-Windows, cần kiểm tra .NET behavior: không coi trả `$null` chứng minh “không tồn tại cấu hình hệ thống ở bất kỳ nơi đâu”.

**Không điền token thật làm biến thử nghiệm.** Dùng một tên `LAB_` giả và chỉ đọc settings.

## 33. Bảng đối chiếu Bash, PowerShell và CMD

| Nhiệm vụ | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Gán biến của ngôn ngữ/shell | `LAB_X=one` | `$labX='one'` | CMD chủ yếu có `set` cho environment |
| Truyền cho child | `export LAB_X=one` | `$env:LAB_X='one'` | `set "LAB_X=one"` |
| Biến function-local | `local LAB_X=one` | Function scope/`$local:labX` | Batch `setlocal` tạo phạm vi environment trong batch |
| Bỏ environment entry | `unset LAB_X` | `Remove-Item Env:LAB_X` | `set "LAB_X="` |
| Tạo cấu hình dùng về sau | File startup/launcher/service config | `$PROFILE` hoặc Windows User/Machine settings | Windows settings hoặc `setx` theo policy |
| Nạp code vào current shell | `source` hoặc `.` | Dot-sourcing `. .\file.ps1` | CMD `call` có semantics batch riêng |
| Child thay parent environment? | Không tự động | Không tự động | Không tự động |

### Một chú thích về CMD `setlocal`

`setlocal` trong batch có thể giới hạn các environment changes trong phạm vi batch; `endlocal` khôi phục theo cmd.exe semantics. Đây là **scope control** trong batch, không phải persistent User setting.

### Đừng trộn các cú pháp

`export LAB_X=one` không phải PowerShell command phổ quát; `$env:LAB_X=one` không phải Bash variable assignment; và `setx` không phải “export phiên này”.

## 34. CI: biến “lưu lâu dài” trong laptop không phải config của runner

Một CI job thường được khởi chạy trong process tree riêng, trên runner/host/container do hệ thống CI quản lý. Nó không cần đọc `~/.bashrc` hoặc PowerShell `$PROFILE` của developer.

### Ba cấp config nên phân biệt

- **Step-level:** biến chỉ dành cho một step/command.
- **Job-level:** biến được runner cấp cho các steps trong một job theo provider contract.
- **Pipeline/project/organization-level:** cấu hình trong CI service có thể được inject khi jobs mới khởi chạy.

Scope và persistence ở đây là **khái niệm của CI provider**, không tự là Bash/PowerShell language scope.

### Ví dụ GitHub Actions (minh họa)

~~~yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    env:
      LAB_PROJECT_MODE: ci
    steps:
      - name: Check inherited environment
        shell: bash
        run: |
          printf 'job value=%s\n' "$LAB_PROJECT_MODE"
      - name: Override for one step
        shell: bash
        env:
          LAB_PROJECT_MODE: verify
        run: |
          printf 'step value=%s\n' "$LAB_PROJECT_MODE"
~~~

Đây là ví dụ cấu hình **giá trị giả**, không làm thay đổi User environment hay desktop Bash profile của người chạy. Giá trị ở step thứ hai chỉ theo scope của step tương ứng.

### CI persistence chưa chắc đồng nghĩa filesystem persistence

Một số CI providers có cơ chế truyền giá trị cho subsequent steps bằng output/environment files riêng. Đây là **protocol của runner**; lệnh `export FOO=bar` trong process Bash của một step không chắc được truyền sang một step độc lập. Luôn dùng cơ chế được provider tài liệu hóa.

## 35. SSH: shell remote không tự là shell bạn đang dùng ở local

~~~bash
export LAB_LOCATION='local-machine'
ssh user@remote.example.invalid 'printf "%s\n" "${LAB_LOCATION-unset}"'
~~~

### Đừng dự đoán “remote luôn thấy local export”

SSH mặc định không copy toàn bộ local environment của client vào remote shell. Chỉ một số variables có thể được truyền qua `SendEnv`/`AcceptEnv`/`SetEnv` hoặc policy triển khai, và remote launcher còn có thể đặt lại environment.

### Ba sự khác biệt

- Local shell có parent/child tree riêng.
- Remote session do sshd và shell trên server khởi tạo với policy riêng.
- Remote interactive login, noninteractive remote command và SFTP subsystem có startup behavior khác nhau.

**Không chạy ví dụ với host chưa được phép.** `remote.example.invalid` là placeholder. Kiểm tra remote behavior qua server/SSH config được cấp quyền, không tắt security checks để truyền biến bằng mọi giá.

### Cách thiết kế

Với remote automation, dùng explicit remote config/arguments hoặc cơ chế truyền environment được quản trị; không trông đợi remote user profile đúng như local laptop.

## 36. Containers: Dockerfile `ENV` không thay environment của host

Ví dụ Dockerfile khái niệm:

~~~dockerfile
FROM alpine:3
ENV LAB_MODE=container
CMD ["sh", "-c", "printf '%s\\n' \"$LAB_MODE\""]
~~~

### Phân biệt các nguồn

- Dockerfile `ENV` đặt cấu hình image/default environment cho container processes theo runtime.
- `docker run --env LAB_MODE=...` có thể override cho một container invocation.
- `docker exec` có thể tạo process mới nhận container environment theo runtime policy; không nhất thiết nhận mọi phép `export` của một interactive shell khác bên trong container.
- Host PowerShell/Bash không tự bị đổi environment do Dockerfile `ENV`.
- Thay image/container config không retroactively đổi environment của mọi process đang chạy.

### Kubernetes

Kubernetes Pods có thể inject environment từ pod spec, ConfigMaps hoặc Secrets theo cấu hình. Các entries truyền vào **environment của container process tại lúc tạo** thường không được tự cập nhật giữa chừng khi ConfigMap/Secret thay đổi; các cơ chế mounted files có lifecycle/refresh khác cần xét riêng.

### Không ghi secrets vào image

Không nhúng credentials vào Dockerfile `ENV`, image layer, build log hay source repository. Dùng secret manager/runtime injection có least privilege và audit; việc đặt secret vào environment cũng có rủi ro leak qua process inspection/logs.

## 37. Service manager, cron và scheduler có environment riêng

Một service chạy qua systemd không nhất thiết nạp `~/.bashrc`. Nó nhận environment do system manager, unit configuration, manager state và process launcher tạo.

Ví dụ ý tưởng `systemd` unit file:

~~~ini
[Service]
Environment=LAB_REGION=service
ExecStart=/usr/local/bin/example-service
~~~

### Chú ý

- `Environment=` là syntax của systemd, không tự là dòng Bash.
- `EnvironmentFile=` cũng có parsing rules riêng, **không phải** file shell code tùy ý để `source`.
- Thay unit file không tự cập nhật process service đang chạy; cần triển khai/reload/restart theo quy trình được quản trị.
- Một scheduler/cron job thường có minimal environment và không tự đọc full interactive shell profiles.
- Các tools có thể được gọi bằng absolute executable path để tránh phụ thuộc PATH của login terminal.

### Khi debug “chạy tay được, service lỗi”

Hỏi: service chạy dưới **identity nào**, được launcher nạp **environment nào**, working directory gì, PATH ra sao và config file nào thực sự được đọc? Đừng sửa toàn bộ system profile để chữa một service có cấu hình explicit.

## 38. WSL: Linux process environment và Windows settings khác miền

Trong WSL, một Bash process tuân theo shell/export semantics của Linux; Windows PowerShell còn có environment/settings riêng theo Win32 process model.

### Không đồng nhất

- `export LAB_X=foo` trong WSL Bash không ghi Windows User Registry.
- `$env:LAB_X = 'foo'` trong PowerShell không tự cập nhật một WSL Bash process đã chạy.
- Windows parent launching WSL có thể truyền environment theo interoperability và policy, nhưng mapping có thể đặc biệt.
- `WSLENV` có những semantics để giúp truyền môi trường giữa Windows/WSL theo cấu hình; không coi nó là export cho mọi nơi.
- Filesystem paths như `C:\Users\...` và `/mnt/c/...` không có semantics giống nhau trong mọi process.

### Một phép thử tư duy

Nếu hai terminal — một là PowerShell, một là WSL Bash — được mở độc lập và mỗi bên đổi biến `LAB_X`, chúng có tự đồng bộ với nhau không? **Không.** Phải có explicit bridge/launcher/config source tương ứng.

## 39. Environment không phải kho dữ liệu có cấu trúc

Environment entries thông thường truyền **cặp name/value dạng chuỗi**. Chúng không tự trở thành Bash associative arrays, PowerShell objects hoặc JSON documents có type.

### Ví dụ

~~~bash
export LAB_TIMEOUT='30'
export LAB_ENABLED='false'
export LAB_OPTIONS='{"retry":3,"strict":true}'
~~~

Child nhận các **strings**. Ứng dụng phải chủ động parse số, Boolean và JSON theo schema, xử lý invalid values và defaults.

### Đừng nhầm dấu hiệu “có biến” với “có giá trị đúng”

- `LAB_TIMEOUT=abc` vẫn là environment entry.
- `LAB_ENABLED=false` vẫn là chuỗi có nội dung; trong Bash `[[ -n "$LAB_ENABLED" ]]` là true.
- `LAB_OPTIONS` có JSON text nhưng chưa được validate và có thể bị malformed.
- Environment thường không phù hợp để vận chuyển binary có NUL hoặc cấu trúc lớn.
- Khả năng biểu diễn tên/value và giới hạn kích thước tùy OS, API và launcher.

### Cách thiết kế

Dùng environment cho một số **cấu hình string nhỏ** có schema; dữ liệu phức tạp nên ở structured config file, service API hoặc IPC với validation và permissions rõ.

## 40. Quản lý cấu hình lâu dài mà không làm rò secrets

Không phải biến nào cũng nên đặt vào shell profile. Những nơi dễ lộ:

- Dotfiles vô tình được commit/chia sẻ.
- Bash history hoặc PowerShell transcript/command history.
- CI logs, shell tracing, command arguments.
- Process environment inspection với quyền phù hợp.
- Container image metadata và build layers.
- Core dumps, crash reports và debug tooling.

### Phân nhóm

| Loại dữ liệu | Cách triển khai ưu tiên |
| --- | --- |
| Non-secret preference như locale, color mode | User profile/settings nếu cần |
| PATH/toolchain directories | Trusted startup/service config, kiểm tra thứ tự và ownership |
| Service endpoint/feature flag | Config theo môi trường, schema và rollout control |
| Password/API token/private key | Secret manager, scoped credentials, injection tối thiểu |
| Large JSON/binary | Protected config file/IPC, không nhét toàn bộ vào env |

### Mối nguy PATH

Một thư mục có thể ghi bởi user không tin cậy trong PATH của process quyền cao tạo nguy cơ binary hijacking. Export PATH không tự xác nhận command provenance. Không thêm current directory hoặc paths user-writable vào đầu trusted PATH cho privileged scripts.

### Không source secrets không tin cậy

Một file `.env` là shell code nếu bạn `source` nó, không còn là dữ liệu trơ. Với untrusted config, dùng parser đúng format, validate fields và hạn chế quyền ghi của file.

## 41. Checklist chứng cứ khi “biến mất”

Trước khi sửa profile, hãy xác định:

| Câu hỏi | Bằng chứng nên thu |
| --- | --- |
| Biến tên chính xác là gì? | Name, case, scope; không in secret value |
| Parent process là ai? | Launcher, terminal, CI runner, service manager |
| Child process là ai? | Bash, PowerShell, CMD, native app, container process |
| Biến chỉ nằm trong shell hay đã export? | Bash `declare -p`, child `printenv`; PowerShell `$env:...` |
| Lệnh được gọi ở current shell hay child? | `source` vs `bash file`, dot-sourcing vs `& file` |
| File config nào thực sự đã nạp? | Startup mode/launcher/profile flags |
| Shell interactive/login/noninteractive? | Invocation mode, startup rules |
| Biến được cập nhật trước hay sau child start? | Timestamp/process ancestry |
| Process có môi trường cũ? | Settings registry/profile mới thay, launcher chưa refresh |
| Có override không? | CI step env, Docker `ENV`, service EnvironmentFile, app defaults |
| Biến rỗng hay unset? | Kiểm tra existence, tránh hiểu nhầm default expansion |
| Có policy lọc biến không? | sudo, SSH, sandbox, secure launcher, privileged runtime |

### Trình tự chẩn đoán

1. Quan sát biến trong shell/PowerShell hiện tại bằng tên `LAB_` giả, không dump toàn environment.
2. Gọi một child riêng để xem entry có được export/inherit không.
3. Quan sát một phiên mới từ **đúng launcher** đang gặp lỗi.
4. Kiểm tra file/settings đã lưu và cơ chế nạp (đã đọc hay chưa).
5. So sánh scope/override và policy.
6. Sửa đúng lớp: shell value, export attribute, startup config hay service launcher.

## 42. Phép thử cô lập environment để tránh ảnh hưởng profile

Trên Unix-like có công cụ `env`, bạn có thể tạo một child với tập environment hẹp:

~~~bash
env -i PATH='/usr/bin:/bin' LAB_TEST='clean' \
    /bin/sh -c 'printf "value=%s\n" "$LAB_TEST"'
~~~

### Ý nghĩa

`env -i` thường bắt đầu child với environment rỗng rồi thêm entries được chỉ định. Nó giúp tách “biến inherited từ parent” khỏi “biến được đặt tường minh” để chẩn đoán.

### Cảnh báo

- Paths `/usr/bin`, `/bin` và `/bin/sh` có thể khác platform.
- Bỏ `HOME`, `LANG`, `TERM`, locale hoặc app-specific dependencies có thể làm behavior khác, không phải lỗi của công cụ.
- Một shell có thể tự tạo một số variables nội bộ khi startup.
- `env -i` **không phải sandbox bảo mật**; child vẫn có OS permissions của process identity.
- `env -u NAME` có trên nhiều GNU/BSD variants nhưng flags không nhất thiết có trên mọi POSIX host; cần kiểm tra portability.

## 43. Bảng lựa chọn: muốn hiệu lực tới đâu?

| Mục tiêu | Cơ chế phù hợp |
| --- | --- |
| Dùng một value trong Bash hiện tại | `LAB_X=value` |
| Bash child mới cũng đọc được | `export LAB_X=value` |
| Chỉ một command nhận value khác | `LAB_X=value command` |
| Chỉ trong function Bash | `local LAB_X=value`, xem inheritance/export riêng |
| Nạp file vào shell hiện tại | `source`/`.` với **file shell code tin cậy** |
| Bash interactive mới nhận value | File startup đúng loại hoặc launcher env config |
| CI job nhận value | Job/step-level env mechanism của CI provider |
| Service nhận value | Unit/service manager config rồi deploy/restart đúng policy |
| Container nhận value | Image/runtime/pod env config, không thay host |
| PowerShell process child nhận | `$env:LAB_X='value'` |
| Windows user sessions về sau | User setting được quản trị, launcher refresh phù hợp |
| Toàn máy Windows theo policy | Machine setting/admin policy, không dùng lab command để sửa |
| Lưu secrets | Secret manager, scoped runtime injection, không dotfile bừa bãi |

**Lời giải không nằm ở một câu lệnh “persist mọi biến”.** Nó nằm ở việc xác định **thời điểm và process nào phải nhận value**.

## 44. Tình huống A — `export` rồi mở terminal khác không thấy

**Bối cảnh:** Trong terminal A:

~~~bash
export LAB_MODE='dev'
~~~

Terminal B đã mở từ trước, hoặc được mở bởi desktop launcher không inherit environment của terminal A, không có `LAB_MODE`.

**Nguyên nhân:** Environment được truyền **parent → new child** khi tạo process, không phát tán theo tên người dùng cho toàn bộ sessions.

**Cách khắc phục:** Nếu chỉ cần current terminal, export là đủ. Nếu cần những sessions mới, chọn startup/launcher config đúng loại và kiểm thử từ chính launcher ấy. Nếu cần service/CI, cấu hình ngay ở service/CI thay vì dotfile cá nhân.

**Không làm:** Tự thêm `sudo`, đặt lại quyền file hoặc kết luận export “không hoạt động”.

## 45. Tình huống B — Bash có biến, Python/Node child không thấy

**Bối cảnh:**

~~~bash
LAB_API_BASE='https://example.invalid'
python app.py
~~~

Python dùng `os.getenv("LAB_API_BASE")` nhưng nhận `None`.

**Nguyên nhân ưu tiên:** Shell variable chưa được export. Python external process không tự đọc variable table nội bộ của Bash parent.

**Sửa theo contract:**

~~~bash
export LAB_API_BASE='https://example.invalid'
python app.py
~~~

Hoặc chỉ cho invocation:

~~~bash
LAB_API_BASE='https://example.invalid' python app.py
~~~

**Không nhầm:** Đây là URL dummy, không phải lời mời gửi dữ liệu mạng thật. Khi application chạy trên container/CI khác process tree, cần cơ chế environment riêng.

## 46. Tình huống C — Biến trong function bị mất sau khi return

~~~bash
(
    LAB_COLOR='outer'
    demo() {
        local LAB_COLOR='inner'
        printf '%s\n' "$LAB_COLOR"
    }
    demo
    printf '%s\n' "$LAB_COLOR"
)
~~~

**Giải thích:** `local` tạo binding của function; kết thúc function thì binding ấy không còn, lookup trở lại `outer`.

**Không nhầm với export:** Nếu function dùng `export LAB_COLOR`, nó là thuộc tính truyền child cho **binding thích hợp**. Việc đó không tự làm binding local sống mãi ngoài function.

**Sửa theo mục tiêu:** Muốn function trả dữ liệu, dùng stdout (cẩn trọng command substitution) hoặc thiết kế API/tham số rõ; không lạm dụng global variable để truyền state bí mật.

## 47. Tình huống D — Sửa `.bashrc`, CI vẫn không thấy PATH mới

**Bối cảnh:** Trên laptop, interactive Bash tìm thấy `mytool`; CI chạy `bash -c 'mytool --version'` nhưng báo command not found.

**Nguyên nhân khả dĩ:** CI runner có environment riêng; noninteractive Bash thường không đọc `~/.bashrc`, và tool có thể không được cài trong runner image.

**Kiểm tra:** Runner image/tool version, `command -v mytool`, explicit PATH trong job, shell startup mode, executable permissions.

**Sửa:** Cài đặt dependency/provision PATH trong CI config bằng đường dẫn trusted và kiểm tra reproducibility. Không gán phụ thuộc ẩn vào developer dotfile.

## 48. Tình huống E — PowerShell `$name` in được, child `pwsh` không thấy

**Bối cảnh:**

~~~powershell
$labName = 'hello'
& pwsh -NoProfile -Command 'Write-Output $labName'
~~~

Child không có PowerShell variable `$labName` của parent.

**Giải thích:** PowerShell variables thuộc session/runspace scopes; môi trường của external child nhận `$env:NAME`, không nhận mọi PowerShell variables.

**Sửa:**

~~~powershell
$env:LAB_NAME = 'hello'
& pwsh -NoProfile -Command 'Write-Output $env:LAB_NAME'
~~~

`-NoProfile` chỉ bỏ profile loading, không xóa environment được inherit. Lab nên dùng `LAB_NAME` giả và khôi phục giá trị cũ nếu chạy trong session dùng lâu dài.

## 49. Tình huống F — Windows User environment đổi nhưng terminal cũ không thấy

**Bối cảnh:** Người quản trị đã thay một Windows User environment setting qua workflow được phép; PowerShell đang mở vẫn in value cũ.

**Giải thích:** Process environment là một block riêng. Persisted setting không tự sửa tất cả đang chạy. New child của process **còn value cũ** có thể vẫn inherit value cũ.

**Kiểm tra:** So `[Environment]::GetEnvironmentVariable('NAME','User')` với `'Process'`; xác định launcher, refresh/session policy và có override hay không.

**Sửa:** Làm mới đúng launcher/session theo quy trình, không dùng `setx` lặp lại vô hạn hoặc đổi Machine setting bừa bãi.

## 50. Tình huống G — Hai shell trong cùng container không chia sẻ `export` vừa gõ

**Bối cảnh:** `docker exec` vào container A, chạy `export LAB_REGION=one` trong interactive shell. Một `docker exec` thứ hai vào cùng container lại không thấy `one`.

**Nguyên nhân:** Hai exec shells là các processes khác nhau, không phải parent–child của nhau theo cách sẽ truyền value của interactive shell thứ nhất.

**Sửa:** Set biến trong image/runtime/pod spec hoặc explicit invocation environment theo policy; không dùng một interactive debug shell làm persistent config store.

**Lưu ý:** Container vẫn có thể dùng volumes/config files để chia sẻ data, nhưng đó là kênh được app/launcher chủ động đọc, không phải environment block tự đồng bộ.

## 51. Bài thực hành tổng hợp — Dự đoán ba điểm quan sát

**Mục tiêu:** So sánh một biến shell-only, một biến export và một giá trị được nạp từ **file cấu hình còn tồn tại trên disk** trong hai Bash children độc lập. Không sửa `~/.bashrc` hoặc cấu hình hệ thống.

### Thí nghiệm Bash tự chứa

~~~bash
(
    unset LAB_ALPHA LAB_BETA LAB_GAMMA

    LAB_ALPHA='one'
    export LAB_BETA='two'

    config=$(mktemp) || exit 1
    trap 'rm -f -- "$config"' EXIT
    printf '%s\n' "export LAB_GAMMA='three'" > "$config"

    printf 'child A: '
    bash -c 'printf "A=%s B=%s C=%s\n" \
        "${LAB_ALPHA-unset}" "${LAB_BETA-unset}" "${LAB_GAMMA-unset}"'

    printf 'child B (loads config): '
    bash -c '. "$1"; printf "A=%s B=%s C=%s\n" \
        "${LAB_ALPHA-unset}" "${LAB_BETA-unset}" "${LAB_GAMMA-unset}"' \
        bash "$config"

    printf 'child C (without load): '
    bash -c 'printf "A=%s B=%s C=%s\n" \
        "${LAB_ALPHA-unset}" "${LAB_BETA-unset}" "${LAB_GAMMA-unset}"'
)
~~~

### Trước khi xem đáp án, điền bảng

| Process | `LAB_ALPHA` | `LAB_BETA` | `LAB_GAMMA` |
| --- | --- | --- | --- |
| Child A | ? | ? | ? |
| Child B có nạp file | ? | ? | ? |
| Child C không nạp file | ? | ? | ? |

### Đáp án

~~~text
child A: A=unset B=two C=unset
child B (loads config): A=unset B=two C=three
child C (without load): A=unset B=two C=unset
~~~

**Vì sao?**

1. `LAB_ALPHA` ở parent chưa export, nên các children không nhận.
2. `LAB_BETA` được export trước khi cả ba children được tạo.
3. File cấu hình chứa lệnh export `LAB_GAMMA` nhưng chỉ Child B đọc/nạp file đó.
4. Export bên Child B không ghi ngược `LAB_GAMMA` vào parent hoặc Child C.
5. Dấu `(...)` và trap cleanup khiến lab không sửa shell chính và chỉ xóa temporary config của chính nó.

### Thử thách mở rộng

Thêm `LAB_GAMMA='in-parent'` trong parent nhưng không export trước Child A, rồi dự đoán vì sao Child B vẫn in `three` sau khi source file. Thử đổi export cho `LAB_BETA` thành phép gán thường và quan sát cả ba children. Chỉ làm trên dummy variables, không chạm secrets thật.

## 52. Bộ bài tập ôn tập và đáp án

Các bài sau được thiết kế để người học dự đoán trước, giải thích **scope + inheritance + thời điểm nạp** rồi mới đối chiếu đáp án. Bài tập không yêu cầu sửa registry, profile thật hay máy của người khác. Có thể làm trên giấy khi không có Bash/PowerShell/CMD.

### Bài 1 — Định nghĩa biến shell

**Câu hỏi:** Trong Bash, `LAB_X=one` có tự làm một executable bên ngoài nhận `LAB_X` không?

**Đáp án:** Không, nếu variable trước đó chưa có export attribute. Nó là shell variable; child environment chỉ nhận các exported entries.

### Bài 2 — Export không phải persistence

**Câu hỏi:** `export LAB_X=one` có tự khiến terminal độc lập mở ngày mai nhận value không?

**Đáp án:** Không. Export truyền tới child mới của process, không ghi một persisted startup setting.

### Bài 3 — Biến trong current shell

**Câu hỏi:** Bash chưa export `LAB_X` nhưng `printf '%s' "$LAB_X"` vẫn in được, có mâu thuẫn không?

**Đáp án:** Không. Current shell có quyền truy cập shell variable của nó; child process chưa chắc nhận value.

### Bài 4 — Prefix environment

**Câu hỏi:** `LAB_X=temporary python app.py` thường làm gì?

**Đáp án:** Truyền một environment entry cho invocation `python app.py` và không tự ghi giá trị ấy về shell parent, với giả định external Python được launch qua shell hỗ trợ cú pháp.

### Bài 5 — Child không ghi ngược

**Tình huống:** Bash child `export LAB_X=child` rồi kết thúc; parent vẫn `LAB_X=parent`.

**Đáp án:** Bình thường. Process environment tách biệt; child không mutate environment block của parent.

### Bài 6 — Unset và empty

**Câu hỏi:** `unset LAB_X` khác `export LAB_X=''` ra sao?

**Đáp án:** Unset bỏ binding/entry trong shell context; export empty tạo exported variable với empty value. Application kiểm tra presence có thể xử lý khác.

### Bài 7 — Parameter fallback

**Câu hỏi:** `${LAB_X-default}` và `${LAB_X:-default}` khác nhau khi LAB_X rỗng?

**Đáp án:** Dấu `:-` dùng fallback khi unset **hoặc rỗng**; không có colon chỉ fallback khi unset.

### Bài 8 — Bash function local

**Câu hỏi:** `local LAB_X=inside` trong Bash function có tự được inherit bởi external child không?

**Đáp án:** Không chỉ vì nó local. Cần export attribute (hoặc explicit environment assignment) cho process child.

### Bài 9 — Scope và export

**Câu hỏi:** Một biến có thể vừa function-local vừa exported không?

**Đáp án:** Có trong Bash khi đặt attributes phù hợp. Scope của binding và việc truyền cho child là hai thuộc tính khác nhau.

### Bài 10 — Source

**Câu hỏi:** `source ./trusted.sh` khác `bash ./trusted.sh` ở chỗ nào?

**Đáp án:** Source chạy code trong current shell nên có thể thay shell state; gọi Bash chạy script ở child process, thay đổi không tự về parent.

### Bài 11 — Subshell

**Tình huống:** Trong Bash `( LAB_X=inside )` rồi parent đọc LAB_X. Parent có chắc thấy `inside`?

**Đáp án:** Không. Thay đổi diễn ra trong subshell; process cha không tự cập nhật.

### Bài 12 — Command substitution

**Câu hỏi:** `result=$(printf 'abc')` thường đưa dữ liệu nào vào result và mất điều gì?

**Đáp án:** Capture stdout text, thường bỏ trailing newline của substitution. Nó không tự mang stderr hoặc những phép gán biến riêng trong child về parent.

### Bài 13 — Pipeline loop

**Câu hỏi:** Biến gán trong `producer | while read ...` có chắc còn sau loop trong Bash không?

**Đáp án:** Không. Pipeline stages thường chạy trong subshell; `lastpipe` option/conditions làm behavior khác. Dùng input redirection nếu cần giữ state trong current shell.

### Bài 14 — Function export

**Câu hỏi:** Bash `export -f demo` có làm PowerShell/Python hiểu function demo như dữ liệu có cấu trúc không?

**Đáp án:** Không. Đây là Bash-specific function export, không phải mechanism portable giữa interpreters.

### Bài 15 — Bash login startup

**Câu hỏi:** Bash login shell thường chọn user startup file theo thứ tự nào?

**Đáp án:** Đầu tiên file có thể đọc trong `~/.bash_profile`, `~/.bash_login`, `~/.profile`, sau global profile theo quy tắc Bash. Không mặc định đọc cả ba user files.

### Bài 16 — Bash interactive non-login

**Câu hỏi:** Interactive non-login Bash thường đọc file nào?

**Đáp án:** `~/.bashrc` (theo Bash startup rules), trừ invocation/options/cấu hình khác làm thay đổi.

### Bài 17 — Noninteractive Bash

**Câu hỏi:** `bash -c '...'` có mặc định source `~/.bashrc` không?

**Đáp án:** Không theo thông thường. Bash noninteractive có thể dùng `BASH_ENV` theo điều kiện, và nhận environment exported từ parent.

### Bài 18 — File vẫn có, process không có biến

**Câu hỏi:** File `config.sh` có `export LAB_X=value` nhưng Bash mới không nạp nó. Có thấy LAB_X chắc chắn không?

**Đáp án:** Không. File tồn tại khác với việc startup/launcher/application thực sự đọc và áp dụng.

### Bài 19 — `.bash_profile` và `.profile`

**Câu hỏi:** Có `~/.bash_profile` được đọc thì Bash login tự đọc tiếp `~/.profile` không?

**Đáp án:** Không theo chuỗi lựa chọn file user startup thông thường, trừ khi code trong file trước chủ động source file sau.

### Bài 20 — Re-source file

**Câu hỏi:** Vì sao một dòng `PATH="$PATH:$HOME/bin"` trong profile có thể tạo nhiều entries?

**Đáp án:** File được source lặp lại sẽ nối thêm cùng path. Cần kiểm tra existing entry/idempotency và tránh empty PATH components.

### Bài 21 — PATH separator

**Câu hỏi:** Dấu phân tách PATH entries phổ biến trên POSIX và Windows là gì?

**Đáp án:** POSIX thường `:`; Windows thường `;`. Khác với directory separator.

### Bài 22 — PATH rỗng

**Câu hỏi:** Vì sao nối `"$HOME/bin:$PATH"` khi PATH rỗng cần cân nhắc?

**Đáp án:** Có thể tạo empty component hoặc thay command lookup ngoài ý định. Nên dùng conditional separator và trusted directories.

### Bài 23 — PATH và bảo mật

**Câu hỏi:** Có nên đặt user-writable directory trước `/usr/bin` trong PATH của privileged script?

**Đáp án:** Không. Nó tạo nguy cơ process gọi nhầm executable do người không tin cậy thay thế.

### Bài 24 — PowerShell variable

**Câu hỏi:** `$labMode='dev'` có tự tạo `$env:LAB_MODE` không?

**Đáp án:** Không. PowerShell variable và process environment entry khác nhau.

### Bài 25 — PowerShell environment

**Câu hỏi:** `$env:LAB_MODE='dev'` có thường truyền được tới native child không?

**Đáp án:** Có, nếu child được launch sau đó và launcher không lọc/override environment.

### Bài 26 — PowerShell function scope

**Câu hỏi:** `$local:labValue` hoặc một assignment trong function có tự lưu User environment không?

**Đáp án:** Không. Đây là PowerShell variable scope, khác Windows User/Machine environment targets.

### Bài 27 — PowerShell profile

**Câu hỏi:** `pwsh -NoProfile` có luôn loại bỏ các environment entries inherited từ parent không?

**Đáp án:** Không. Nó ngăn nạp profile code của PowerShell, không tự xóa inherited process environment.

### Bài 28 — User settings Windows

**Câu hỏi:** `[Environment]::GetEnvironmentVariable('X','User')` và `'Process'` có thể khác nhau không?

**Đáp án:** Có. User setting persisted và environment block của current process có thể khác vì thời điểm nạp, launcher và overrides.

### Bài 29 — CMD set

**Câu hỏi:** `set "LAB_X=one"` trong CMD có tương đương ghi Windows User setting không?

**Đáp án:** Không. `set` thay environment của cmd.exe hiện hành và processes con theo inheritance.

### Bài 30 — CMD setx

**Câu hỏi:** Vì sao không dùng `setx PATH ...` làm cách sửa PATH mặc định trong lab?

**Đáp án:** `setx` ghi persisted setting cho future contexts nhưng không current process, có giới hạn/risks liên quan expansion, length và overwrite PATH. Cần policy, backup và rollback.

### Bài 31 — CI variables

**Câu hỏi:** `export LAB_X=foo` trong Bash process của CI step A có tự xuất hiện trong CI step B độc lập không?

**Đáp án:** Không bảo đảm. Cần dùng job/step environment config hoặc cơ chế chia sẻ giá trị do CI provider hỗ trợ.

### Bài 32 — SSH remote

**Câu hỏi:** Local Bash `export LAB_X=one` có khiến remote SSH command luôn thấy LAB_X không?

**Đáp án:** Không. SSH chỉ truyền biến theo config/policy cụ thể; remote session có launcher/environment riêng.

### Bài 33 — Dockerfile ENV

**Câu hỏi:** Dockerfile `ENV LAB_X=one` có sửa `$env:LAB_X` trong Windows PowerShell host không?

**Đáp án:** Không. Nó cung cấp default environment cho container runtime/image contexts, không ghi host process environment.

### Bài 34 — Docker exec shells

**Tình huống:** Một `docker exec -it ... sh` export biến; một exec shell khác không thấy. Có lỗi container không?

**Đáp án:** Không nhất thiết. Hai shells độc lập không phải parent–child nên không chia sẻ cập nhật process environment.

### Bài 35 — systemd

**Câu hỏi:** Service unit đặt `Environment=LAB_X=foo` có cần `~/.bashrc` của user không?

**Đáp án:** Không. systemd cung cấp environment theo unit/manager configuration; syntax và lifecycle khác shell startup files.

### Bài 36 — WSL

**Câu hỏi:** `export LAB_X=foo` trong WSL Bash có trực tiếp sửa Windows User Registry environment không?

**Đáp án:** Không. WSL Linux process environment và Windows persisted user settings khác miền.

### Bài 37 — Secret trong profile

**Câu hỏi:** Có nên viết API token trực tiếp vào `~/.bashrc` rồi commit dotfile không?

**Đáp án:** Không. Cần secret manager/scoped injection, quyền truy cập và policy logging phù hợp; tránh đưa secrets vào repository/profile/history.

### Bài 38 — Structured data

**Câu hỏi:** `export LAB_ENABLED=false` có nghĩa Boolean false trong Bash `[[ -n "$LAB_ENABLED" ]]` không?

**Đáp án:** Không. `false` là non-empty string, nên `-n` đánh giá true. App cần parse type rõ.

### Bài 39 — Biến không còn sau reboot

**Tình huống:** Bạn export LAB_X trong interactive terminal, reboot, variable biến mất. Là bug `export` không?

**Đáp án:** Không. Export không persist; future processes cần settings/startup/launcher đúng.

### Bài 40 — Quy trình chẩn đoán

**Yêu cầu:** Nêu sáu thông tin cần kiểm tra khi terminal thấy LAB_X nhưng CI/service không thấy.

**Đáp án:** (1) OS/shell/launcher, (2) biến shell-only hay exported, (3) process tree và thời điểm launch, (4) login/interactive/noninteractive startup mode, (5) config file/settings nào thực sự nạp, (6) CI/service/container overrides và security policy. Không in secret value hoặc sửa profile bừa bãi.

## 53. Checklist xác nhận sau khi thực hành

- [ ] Tôi phân biệt biến shell hiện tại, biến exported và nguồn cấu hình trên disk.
- [ ] Tôi không dùng từ “local” để chỉ mọi biến chưa export.
- [ ] Tôi hiểu Bash `local` giới hạn function scope.
- [ ] Tôi biết scope và export attribute độc lập.
- [ ] Tôi có thể dự đoán child nào thấy biến shell-only.
- [ ] Tôi biết parent có thể đọc biến của chính nó dù chưa export.
- [ ] Tôi biết exported environment truyền parent → new child.
- [ ] Tôi không coi child có khả năng sửa environment của parent.
- [ ] Tôi biết các siblings đã chạy không tự cập nhật khi parent thay biến.
- [ ] Tôi phân biệt `VAR=value`, `export VAR=value` và `VAR=value command`.
- [ ] Tôi dùng `unset` khi muốn bỏ variable thay vì gán empty value.
- [ ] Tôi biết `${VAR-x}` khác `${VAR:-x}` khi value rỗng.
- [ ] Tôi không coi `source` là parser dữ liệu vô hại.
- [ ] Tôi chỉ source shell code từ nguồn đáng tin cậy.
- [ ] Tôi biết `bash file.sh` thường không sửa current shell.
- [ ] Tôi có thể giải thích tác động của `(...)` subshell và command substitution.
- [ ] Tôi hiểu Bash pipeline loop có thể chạy trong subshell.
- [ ] Tôi không dùng Bash `export -f` làm portable config interface.
- [ ] Tôi hiểu exported values thường là chuỗi, không phải object/Boolean.
- [ ] Tôi có thể phân biệt entry unset, set-empty và set-nonempty.
- [ ] Tôi hiểu “persisted” là source được nạp về sau, không phải hồi tố.
- [ ] Tôi biết file config vẫn tồn tại nhưng process chưa chắc đã nạp.
- [ ] Tôi biết shell startup files phụ thuộc login/interactive mode.
- [ ] Tôi biết interactive non-login Bash thường đọc `.bashrc`.
- [ ] Tôi biết login Bash chọn file user startup theo một thứ tự cụ thể.
- [ ] Tôi biết Bash noninteractive không tự đọc `.bashrc` như interactive shell.
- [ ] Tôi nhận diện rủi ro code injection qua `BASH_ENV`/startup files.
- [ ] Tôi biết một file `.env` không tự được mọi runtime nạp.
- [ ] Tôi không sửa dotfile thật trước khi kiểm tra bằng sandbox/profile tạm.
- [ ] Tôi kiểm tra persistence bằng phiên mới đúng loại/launcher.
- [ ] Tôi thêm PATH entries một cách idempotent khi được yêu cầu.
- [ ] Tôi tránh empty PATH entries và những directories không tin cậy.
- [ ] Tôi hiểu PATH thay đổi trong child không ảnh hưởng parent.
- [ ] Tôi phân biệt Bash `LAB_X` và PowerShell `$labX`/`$env:LAB_X`.
- [ ] Tôi biết PowerShell `$global:name` khác environment Machine setting.
- [ ] Tôi biết PowerShell `$PROFILE` có nhiều scopes/hosts.
- [ ] Tôi hiểu `pwsh -NoProfile` không tự xóa inherited environment.
- [ ] Tôi biết `$env:LAB_X` tác động process, không tự lưu User/Machine.
- [ ] Tôi phân biệt PowerShell `Remove-Item Env:...` và gán empty value.
- [ ] Tôi đọc Process/User/Machine settings khi cần xác định nguồn khác nhau.
- [ ] Tôi không viết Windows registry để thử một lab không cần persistence thật.
- [ ] Tôi biết Windows persisted User setting chưa chắc vào process đang chạy.
- [ ] Tôi biết `set` của CMD chỉ đổi process environment.
- [ ] Tôi hiểu rủi ro của `setx` khi thay PATH và secrets.
- [ ] Tôi phân biệt CMD `setlocal` với User/Machine settings.
- [ ] Tôi biết một CI step không tự nhận export từ step khác.
- [ ] Tôi sử dụng đúng cơ chế env/config của CI provider.
- [ ] Tôi không trông đợi local export được gửi qua SSH theo mặc định.
- [ ] Tôi biết Dockerfile `ENV` không thay environment của host.
- [ ] Tôi biết hai `docker exec` shells độc lập không chia sẻ phép export.
- [ ] Tôi không nghĩ service/cron tự đọc interactive Bash profile của tôi.
- [ ] Tôi phân biệt `EnvironmentFile=` systemd và shell `source`.
- [ ] Tôi không nhầm WSL Bash environment với Windows User Registry.
- [ ] Tôi không lưu secrets trực tiếp trong dotfile, repository hoặc image metadata.
- [ ] Tôi không dump full `env`/tokens vào CI logs để chẩn đoán.
- [ ] Tôi kiểm tra process tree, startup mode, override và thời điểm nạp.
- [ ] Tôi phân biệt lỗi thiếu export với lỗi cấu hình không được nạp.
- [ ] Tôi biết cách rollback một cấu hình startup sai mà không nới quyền.
- [ ] Tôi có thể giải thích cả ba kết quả trong bài lab tổng hợp.

## 54. Ghi nhớ

**Có ba câu hỏi khác nhau:** “Biến có thể được tham chiếu ở scope nào?”, “Biến có được đưa vào environment của child process mới không?” và “Nguồn cấu hình có được lưu để một phiên tương lai nạp lại không?”. Trong Bash, `LAB_X=foo` thường tạo shell variable; `export LAB_X=foo` cho phép child nhận environment entry; `local LAB_X=foo` kiểm soát binding trong function. `VAR=value command` cấp value cho một invocation. Child sửa biến không viết ngược được environment của parent; `source` là thực thi code trong current shell chứ không phải lưu lâu dài.

**Cấu hình persisted cần được nạp vào đúng thời điểm.** File `~/.bashrc`, `~/.bash_profile` hoặc `~/.profile` chỉ có hiệu lực theo Bash startup mode và nội dung file thực tế. Noninteractive scripts/CI/service/SSH có launcher riêng và không tự mang tất cả dotfiles của terminal cá nhân. File còn trên disk không chứng minh process đã nạp nó; export có hiệu lực ở current process không chứng minh terminal độc lập hoặc các processes đã chạy sẽ nhận value.

**Trên PowerShell và Windows, đừng trộn scope.** `$labX` là PowerShell variable trong session/runspace scope, `$env:LAB_X` là environment entry của process, còn `$PROFILE` hoặc Windows User/Machine settings là cơ chế cấu hình cho những contexts thích hợp. CMD `set` cũng chỉ tác động environment hiện tại, trong khi `setx` ghi persisted setting và có rủi ro khi thay PATH; không nên dùng như thao tác lab mặc định. Đổi Windows persisted setting không tự cập nhật mọi process đang sống.

**Môi trường tự động hóa phải có hợp đồng riêng.** CI jobs, services, containers, WSL và SSH có process trees, startup rules, configuration sources và policy riêng. Một biến có thể xuất hiện ở laptop nhưng vắng mặt trong CI mà không có bug nào trong `export`: runner không phải child của terminal đó. Cấu hình dependencies ở đúng job/service/runtime, test trên process thực tế và tránh phụ thuộc interactive profile.

**Bảo mật đi cùng tính đúng.** Không tự source files không tin cậy, không in toàn environment/secrets, không đặt untrusted executable directories trước trusted PATH, không đẩy token vào profile/image/CI logs. Đối với cấu hình lâu dài, cần backup, review, idempotency, thử phiên mới đúng loại và rollback. Bài lab tổng hợp cho thấy một kết quả quan trọng: **Child B thấy `LAB_GAMMA` không phải do file tự phát tán, mà vì Child B thật sự đọc file ấy.** Hiểu thời điểm nạp và ranh giới process giúp các script Bash/PowerShell portable, an toàn và dễ chẩn đoán hơn.



