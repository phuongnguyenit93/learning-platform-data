# Chẩn đoán biến chưa export hoặc thay đổi sai phạm vi

Bạn đặt `APP_MODE=testing`, gõ `echo "$APP_MODE"` thấy đúng, nhưng một chương trình con lại báo thiếu cấu hình. Bạn chạy `cd` trong script, script hoàn tất mà terminal vẫn đứng ở thư mục cũ. Bạn sửa `$env:PATH` bằng PowerShell rồi mở cửa sổ terminal khác và không thấy giá trị mới. Một CI step đã tạo biến nhưng step tiếp theo lại trống. Những sự cố này thường không phải do lệnh gõ sai ký tự, mà do **biến chưa được đưa vào environment của process cần dùng, hoặc thay đổi được thực hiện ở sai phạm vi (scope)**.

Bài thuộc chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và khác biệt Bash–PowerShell để tự động hóa an toàn, dễ kiểm tra. Chủ đề trực tiếp là **“Chẩn đoán biến chưa export hoặc thay đổi sai phạm vi”**. Bài dùng Bash/POSIX shell làm nền tảng, đối chiếu PowerShell và CMD, rồi mở rộng sang SSH, `sudo`, service, cron, container và CI.

> **Tư tưởng chính:** Biến của **shell hiện tại** không nhất thiết nằm trong **environment của process con**. Environment thường truyền **từ cha sang con khi tạo process**, không truyền ngược từ con lên cha và không tự đồng bộ sang những process khác. “Đã đặt biến” chỉ có ý nghĩa khi biết **đặt ở process nào, scope nào, có export không, child đã được tạo chưa và ai đang đọc biến**.

## 1. Mục tiêu của bài

Sau khi hoàn thành, bạn có thể:

1. Phân biệt biến shell, biến environment, biến cục bộ của hàm và biến lưu lâu dài ở mức user/machine.
2. Giải thích ý nghĩa của `export` trong Bash, `$env:NAME` trong PowerShell, `set`/`setx` trong CMD.
3. Nhận diện lỗi biến không được kế thừa, bị ghi đè, bị lọc hoặc chỉ thay đổi trong subshell.
4. Phân biệt chạy script bằng process mới với `source`/`.` để thay đổi shell hiện tại.
5. Xác minh biến ở **đúng process tiêu thụ** mà không in toàn bộ môi trường chứa secret.
6. Chẩn đoán khác biệt về shell startup, PATH, working directory, quoting, pipeline và command substitution.
7. Phân tích ranh giới mới do `sudo`, SSH, cron, systemd, Task Scheduler, container và CI tạo ra.
8. Viết phép thử nhỏ, có thể lặp lại và không tác động tới cấu hình toàn máy.

Các ví dụ dùng biến thử `SCOPE_PROBE` hoặc `APP_MODE` **không chứa bí mật**. Không tự sửa PATH hệ thống, profile, service hay credential của người dùng để thử bài học.

## 2. Mô hình ba tầng: shell → environment → child process

```text
      Terminal A / Shell process (PID 101)
      +--------------------------------------+
      | shell variables                     |
      |   SCOPE_PROBE=hello  (chưa export)    |
      | exported environment                  |
      |   PATH, HOME, LANG, ...               |
      +------------------+-------------------+
                         |
              fork+exec / spawn process
                         |
                         v
      +--------------------------------------+
      | Child process (PID 202)              |
      | nhận các environment entries         |
      | được launcher chuyển sang             |
      | KHÔNG tự nhận mọi shell variable      |
      +------------------+-------------------+
                         |
                    child sửa env
                         |
                         v
      +--------------------------------------+
      | Grandchild process (PID 303)         |
      | có thể kế thừa env đã sửa từ child   |
      +--------------------------------------+

      Shell process (PID 101) không tự nhận
      ngược các thay đổi từ PID 202 / PID 303.
```

Sơ đồ là mô hình khái niệm: Unix thường dùng các cơ chế tạo process như `fork`/`execve`; Windows có `CreateProcess` và environment block riêng. Một launcher có thể **tự xây environment khác** thay vì chuyển tất cả entries của parent. Nguyên tắc quan trọng nhất là **kế thừa theo thời điểm tạo process, không đồng bộ hai chiều**.

### 2.1. Shell variable là dữ liệu bên trong shell

```bash
# Chạy trong một Bash thử nghiệm, biến không nhạy cảm:
SCOPE_PROBE='hello'
printf 'shell sees: %s\n' "$SCOPE_PROBE"
```

Shell biết tên và giá trị biến. Điều này **chưa chứng minh** một process khác biết nó.

### 2.2. Export đánh dấu biến để đưa vào environment cho child

```bash
export SCOPE_PROBE
```

Trong Bash, `export` đặt thuộc tính export lên biến shell. Khi Bash chạy external command, entry tương ứng được đưa vào environment của process con theo semantics của shell.

### 2.3. Child không thể sửa environment của parent bằng cách thông thường

Một script:

```bash
#!/usr/bin/env bash
SCOPE_PROBE='changed-in-child'
export SCOPE_PROBE
```

nếu chạy như một chương trình con (`bash script.sh` hoặc execute script theo shebang) không thể tự làm `SCOPE_PROBE` của terminal cha đổi theo. Nếu muốn thay đổi shell hiện tại, cần **thực thi trong cùng shell** (ví dụ `source`) hoặc dùng một protocol để parent đọc và áp kết quả có kiểm soát.

### 2.4. Mở terminal mới không phải tạo child của tab cũ

Terminal/tab mới có thể được tạo bởi desktop app, terminal service hoặc process launcher khác, không phải shell tab A. Do đó, `export SCOPE_PROBE=hello` ở tab A không tự hiện ở tab B.

## 3. Bốn trạng thái cần phân biệt: unset, empty, shell-only, exported

Một biến có thể có những trạng thái khác nhau:

| Trạng thái | Shell hiện tại đọc được? | Process con thông thường nhận được? |
| --- | --- | --- |
| Không tồn tại (unset) | Không, trừ fallback | Không theo nguồn này |
| Tồn tại nhưng rỗng, chưa export | Có, giá trị `""` | Thường không |
| Có giá trị, chưa export | Có | Thường không |
| Có giá trị và export | Có | Thường có nếu launcher không lọc |
| Rỗng và export | Có, giá trị rỗng | Có entry rỗng nếu launcher chuyển |
| Được child tự đặt | Child có | Parent không tự có |

### 3.1. Bash `-` và `+` trong parameter expansion

```bash
unset SCOPE_PROBE
printf 'unset value: %s\n' "${SCOPE_PROBE-<unset>}"
printf 'unset presence: %s\n' "${SCOPE_PROBE+x}"

SCOPE_PROBE=''
printf 'empty value: %s\n' "${SCOPE_PROBE-<unset>}"
printf 'empty presence: %s\n' "${SCOPE_PROBE+x}"
```

Kết quả khái niệm:

```text
unset value: <unset>
unset presence:
empty value:
empty presence: x
```

`${NAME+x}` trả `x` nếu biến **đã được set** (kể cả rỗng), còn `${NAME:-fallback}` dùng fallback khi biến **unset hoặc rỗng**. Không dùng hai biểu thức này thay thế tùy tiện.

### 3.2. Kiểm tra sự hiện diện không đồng nghĩa kiểm tra export

```bash
if [ "${SCOPE_PROBE+x}" = x ]; then
  printf 'set in this shell\n'
fi
```

Đây là kiểm tra biến **của shell hiện tại**. Muốn biết child nhận gì, phải kiểm tra trong một **child process** phù hợp, ví dụ lệnh `sh -c` với sentinel ở phần sau.

### 3.3. Không in toàn bộ environment để tìm một tên

`env` hoặc `printenv` không đối số có thể in secrets, proxy credentials, token và đường dẫn nội bộ. Đối với debug, sử dụng **một biến giả không nhạy cảm** và phép kiểm tra có kiểm soát.

## 4. Phép thử Bash tối thiểu: chưa export và đã export

Sử dụng một shell Bash thử nghiệm và chỉ sửa `SCOPE_PROBE`.

```bash
# Bắt đầu trạng thái rõ ràng trong shell thử nghiệm:
unset SCOPE_PROBE

# Shell biết giá trị nhưng chưa export:
SCOPE_PROBE='shell-only'
printf 'parent: %s\n' "$SCOPE_PROBE"
sh -c 'printf "child: %s\n" "${SCOPE_PROBE-<unset>}"'

# Đánh dấu export:
export SCOPE_PROBE
sh -c 'printf "child after export: %s\n" "${SCOPE_PROBE-<unset>}"'
```

Kết quả mong đợi trên Bash + POSIX-compatible `sh`:

```text
parent: shell-only
child: <unset>
child after export: shell-only
```

**Giải thích:** `sh -c` là một chương trình con tách khỏi Bash đang chạy. Nó đọc environment đã được truyền vào nó. Nó không thể nhìn thấy biến shell-only chỉ tồn tại trong bộ nhớ của Bash cha.

### 4.1. Kiểm tra bằng lệnh ngoài thay vì builtin

```bash
export SCOPE_PROBE='exported-test'
sh -c 'test "$SCOPE_PROBE" = exported-test'
printf 'child test exit=%s\n' "$?"
```

Bash `test` hoặc `[` có thể là shell builtin; điểm quan trọng ở đây là việc chạy **`sh` child**, không phải bản thân `test`. Kết quả `0` cho biết child có giá trị đúng theo phép thử.

### 4.2. Chỉ cần tên biến xuất hiện không chứng minh app dùng nó

Một chương trình có thể nhận `SCOPE_PROBE` nhưng bỏ qua vì nó đọc file cấu hình, CLI flag, một tên biến khác hoặc biến được wrapper ghi đè. Chẩn đoán nên kết thúc ở **hành vi của process tiêu thụ**, không chỉ câu “child in đúng biến”.

### 4.3. Trường hợp biến đã export từ trước

Nếu trước đó `SCOPE_PROBE` có thuộc tính export, gán lại:

```bash
SCOPE_PROBE='new-value'
```

không nhất thiết bỏ thuộc tính export. Đó là lý do phép thử phải `unset` một tên thử trước khi kiểm chứng “chưa export”. Không chạy `unset PATH` hoặc `unset HOME` trên shell đang làm việc chỉ để mô phỏng.

## 5. Những cách đặt/export biến trong Bash

| Cú pháp | Đối tượng thay đổi | Ghi chú |
| --- | --- | --- |
| `NAME=value` | Biến của shell hiện tại | Chưa đảm bảo export nếu chưa có thuộc tính export |
| `export NAME` | Đặt export attribute | Có thể export giá trị hiện tại nếu có |
| `export NAME=value` | Gán và export trong shell hiện tại | Child sau đó thường kế thừa |
| `NAME=value command` | Environment cho lời gọi command theo shell rules | Không giống gán vĩnh viễn trong mọi ngữ cảnh |
| `unset NAME` | Xóa biến/thuộc tính tương ứng ở shell hiện tại | Child sau đó không nhận từ nguồn này |
| `export -n NAME` | Bỏ export attribute trong Bash | Giá trị biến shell có thể còn |
| `readonly NAME` | Hạn chế gán lại/unset trong shell | Không tạo security boundary cho child |
| `declare -x NAME` | Bash-specific khai báo export | Không là cú pháp POSIX sh |

### 5.1. `export NAME=value` là một bước rõ ràng

```bash
export APP_MODE='readonly'
```

Phù hợp khi nhiều command con trong cùng shell cần biến ấy. Nhưng export rộng cho mọi process có thể khiến secret vô tình tới child không cần nó; với credentials, nên giới hạn lifetime và đối tượng nhận.

### 5.2. Assignment ngay trước một command

```bash
APP_MODE='dry-run' sh -c 'printf "%s\n" "$APP_MODE"'
```

Biến được cung cấp cho **command đó** theo semantics Bash/POSIX-like shell. Đừng ngộ nhận `APP_MODE='dry-run' sh -c ...` luôn sửa shell cha hay tồn tại ở command kế tiếp. Với special builtins trong POSIX shell có các quy tắc assignment khác; cần biết command thuộc loại gì.

### 5.3. Bash `export -n`: value còn nhưng child không nhận

```bash
export SCOPE_PROBE='visible-to-child'
export -n SCOPE_PROBE
printf 'parent still: %s\n' "$SCOPE_PROBE"
sh -c 'printf "child now: %s\n" "${SCOPE_PROBE-<unset>}"'
```

Đây là khả năng của Bash; không xem `export -n` là portable cho mọi shell. Trong Bash, nó bỏ thuộc tính export mà không bắt buộc xóa giá trị của biến.

### 5.4. Một biến readonly vẫn không tự “chia sẻ toàn hệ”

`readonly NAME` trong shell ngăn thay đổi qua những cơ chế shell tương ứng; nó không biến NAME thành immutable trên toàn OS. Process con có environment riêng và có thể xử lý hoặc thay giá trị theo quyền/logic của nó.

### 5.5. Dùng `env` với biến chỉ cho một subprocess

Trên hệ có utility `env` tương thích:

```sh
env APP_MODE=readonly sh -c 'printf "%s\n" "$APP_MODE"'
```

`env` tạo environment cho chương trình được gọi, nhưng option support, path lookup và các biến mặc định cần kiểm tra platform. `env APP_MODE=...` không phải cách thay đổi mọi process đã chạy.

## 6. Vì sao phép gán trước command không giống export lâu dài?

Một bản chẩn đoán tốt cần phân biệt **lifetime**:

```bash
unset SCOPE_PROBE

SCOPE_PROBE='only-for-this-command' sh -c 'printf "inside=%s\n" "$SCOPE_PROBE"'

printf 'after=%s\n' "${SCOPE_PROBE-<unset>}"
```

Kết quả thường thấy:

```text
inside=only-for-this-command
after=<unset>
```

Đây là ví dụ với external `sh` child. Với Bash functions, builtins đặc biệt hoặc các shell khác, cách áp assignment và scope có thể có ngoại lệ. Khi viết script portable, không suy từ một thí nghiệm trên Bash rằng tất cả command kinds và mọi POSIX shell đều xử lý giống.

### 6.1. Bài học cho secret và config

Không cần `export DB_PASSWORD` toàn shell chỉ để một command đọc nó, nếu launcher/secret manager có cơ chế giới hạn phù hợp. Nhưng biến truyền qua environment vẫn có thể bị process tiêu thụ, child hoặc hệ thống logging nhìn thấy theo quyền; scope hẹp hơn không tự khiến secret tuyệt đối an toàn.

### 6.2. Dùng dấu nháy để không biến giá trị thành nhiều arguments

```bash
APP_MODE='report mode'
export APP_MODE
sh -c 'printf "value=<%s>\n" "$APP_MODE"'
```

Đoạn trên giữ dấu cách trong value. Không ghép giá trị chưa tin cậy thành `sh -c "$user_input"`: đây là rủi ro biến dữ liệu thành code, **không phải** lỗi export.

## 7. Chạy script bằng process con khác với `source`

Đây là một trong những lỗi scope thường gặp nhất.

Giả sử file `demo.sh` có nội dung:

```bash
#!/usr/bin/env bash
SCOPE_PROBE='from-script'
export SCOPE_PROBE
cd /tmp || exit 1
```

### 7.1. Chạy bằng `bash demo.sh`

```bash
# Ví dụ cần file demo.sh tồn tại, chỉ thử trong sandbox:
# bash ./demo.sh
# printf 'after=%s\n' "${SCOPE_PROBE-<unset>}"
# pwd
```

Bash tạo process mới để chạy file. Những thay đổi về `SCOPE_PROBE` và cwd xảy ra trong process script, **không tự sửa shell cha**. Ngay cả `export` trong script cũng chỉ cấp thuộc tính export cho các **child của script** hoặc những lệnh tiếp theo trong process script.

### 7.2. Chạy bằng `source demo.sh` hoặc `. demo.sh`

```bash
# Chỉ minh họa: source sẽ tác động shell đang dùng!
# source ./demo.sh
# printf 'after=%s\n' "$SCOPE_PROBE"
# pwd
```

`source` (Bash) và `.` (POSIX-like shells) thực thi nội dung trong **môi trường shell hiện tại** theo rules của shell. Vì vậy biến, cwd, shell options, functions, aliases và traps có thể thay đổi trực tiếp trong session gọi.

**Cảnh báo:** Không `source` một file chưa tin cậy hoặc không rõ tác dụng phụ. Nó là **thực thi code**, không phải một parser dữ liệu `.env` an toàn.

### 7.3. Chạy `./demo.sh` cũng thường không sửa shell cha

Khi kernel/shebang/permissions cho phép, chạy script như executable thường tạo process con. Chạy bằng `./demo.sh` không tương đương `. ./demo.sh`, dù chỉ khác một dấu chấm và khoảng trắng.

### 7.4. Khi nào có thể cần source?

Một số workflow cần tác động vào shell hiện tại, chẳng hạn một script activation cho virtual environment hoặc shell integration được tin cậy. Khi đó source là đúng về **scope**; nhưng cần review script, hiểu biến/path/traps sẽ bị thay và biết cách hoàn nguyên. Nếu chỉ muốn cung cấp config cho ứng dụng, nên dùng file parser/arguments/launcher thay vì source.

### 7.5. `exit` trong script được source có thể thoát shell gọi

Một file có `exit 1` khi chạy bằng process con thường dừng process script. Khi file được source vào shell tương tác, `exit` có thể dừng **cả shell hiện tại**. Đừng thử source một script chưa review trực tiếp trong terminal đang làm việc.

## 8. Function scope và `local` trong Bash

Bash functions chạy trong môi trường shell hiện tại trong nhiều trường hợp, nhưng `local`/`declare` và cách gọi hàm có thể giới hạn nơi biến tồn tại.

### 8.1. Biến trong hàm không `local`

```bash
unset SCOPE_PROBE
change_global() {
  SCOPE_PROBE='from-function'
}
change_global
printf 'after=%s\n' "$SCOPE_PROBE"
```

Trên Bash, phép gán trong function mà không khai báo `local` có thể thay biến ở scope đang thấy hoặc tạo shell variable global. Điều này khác script được chạy trong **process con**.

### 8.2. Dùng `local` để giới hạn lifetime

```bash
unset SCOPE_PROBE
change_local() {
  local SCOPE_PROBE='inside-function'
  printf 'inside=%s\n' "$SCOPE_PROBE"
}
change_local
printf 'outside=%s\n' "${SCOPE_PROBE-<unset>}"
```

Kết quả mong đợi:

```text
inside=inside-function
outside=<unset>
```

`local` không phải POSIX `sh` syntax tiêu chuẩn dù nhiều shell khác có extension tương tự. Với script đa shell, cần kiểm tra interpreter đích.

### 8.3. `local` và `export` có thể cùng áp dụng

```bash
inspect_local_export() {
  local SCOPE_PROBE='function-child'
  export SCOPE_PROBE
  sh -c 'printf "child=%s\n" "$SCOPE_PROBE"'
}
inspect_local_export
```

Child được tạo **trong lúc function chạy** có thể nhận biến local đã export. Khi function trả về, binding local kết thúc; không xem nó là biến được đăng ký lâu dài cho terminal.

### 8.4. Dynamic scoping của Bash cần lưu ý

Bash local variables có cơ chế scope động trong các hàm được gọi lồng nhau. Một function con có thể đọc/đổi binding local của caller nếu tên trùng và không tạo local binding riêng. Điều này có thể gây ra một biến “bị đổi sai phạm vi” dù không liên quan tới `export`.

```bash
outer() {
  local SCOPE_PROBE='outer'
  inner() { SCOPE_PROBE='inner-changed'; }
  inner
  printf 'outer now=%s\n' "$SCOPE_PROBE"
}
outer
```

Không nên dùng tên biến generic dễ va chạm trong shell libraries; cân nhắc truyền arguments, return values hoặc namespacing convention.

### 8.5. `declare` trong hàm cũng cần xem semantics Bash

Bash `declare` được gọi bên trong function thường tạo local variables trừ khi dùng options phù hợp. Nếu writer dự kiến đặt biến global, đây có thể là nguyên nhân giá trị “biến mất” sau khi hàm kết thúc. `declare -g` là Bash-specific và cần xác định side effects khi dùng.

## 9. Subshell: thay đổi bị giới hạn trong process/môi trường con

Bash/POSIX-like shells dùng dấu ngoặc tròn để tạo **subshell environment**:

```bash
SCOPE_PROBE='before'
(
  SCOPE_PROBE='inside-subshell'
  printf 'inside=%s\n' "$SCOPE_PROBE"
)
printf 'outside=%s\n' "$SCOPE_PROBE"
```

Kết quả:

```text
inside=inside-subshell
outside=before
```

Dù các implementation có thể tối ưu process creation trong một số trường hợp, ngữ nghĩa **các thay đổi shell không lan ngược ra enclosing shell** là điều quan trọng.

### 9.1. Dấu ngoặc nhọn không phải subshell thông thường

```bash
SCOPE_PROBE='before'
{ SCOPE_PROBE='changed-in-current-shell'; }
printf '%s\n' "$SCOPE_PROBE"
```

`{ list; }` là nhóm command chạy trong **current shell environment** theo shell grammar. Vì thế biến có thể đổi ở caller. Cú pháp đòi dấu cách và các separators đúng chỗ; không đánh đồng với expression braces của ngôn ngữ khác.

### 9.2. CWD cũng có scope tương tự

```sh
(
  cd /tmp || exit 1
  pwd
)
pwd
```

`cd` trong subshell không làm cwd của shell cha đổi. Đây thường là cách giữ working directory ổn định khi cần xử lý trong thư mục tạm theo logic của script.

### 9.3. Không dùng `export` để “đẩy ngược” biến

```bash
unset SCOPE_PROBE
(
  export SCOPE_PROBE='child-value'
)
printf 'parent=%s\n' "${SCOPE_PROBE-<unset>}"
```

`export` chỉ xác định biến truyền cho child của **subshell**, không tạo channel để cập nhật parent. Nếu app cần trả kết quả, dùng stdout, file, IPC hoặc return status theo contract đã thiết kế.

## 10. Command substitution `$(...)` làm thay đổi scope

Command substitution thường thực thi commands trong subshell environment và thay output stdout vào vị trí expression.

```bash
SCOPE_PROBE='outer'
value="$(
  SCOPE_PROBE='inner'
  printf '%s' "$SCOPE_PROBE"
)"
printf 'result=%s\n' "$value"
printf 'parent=%s\n' "$SCOPE_PROBE"
```

Kết quả:

```text
result=inner
parent=outer
```

### 10.1. stdout có thể mang dữ liệu về parent, nhưng không phải variable state

`value=$(some-command)` đặt **output text** vào biến của caller khi shell xử lý substitution, không đồng bộ tất cả variables của child. Nếu cần nhiều trường, dùng output format có framing/escaping rõ thay vì in các dòng khó parse.

### 10.2. Trailing newlines có thể bị loại

Trong POSIX-like command substitution, trailing newline characters ở output có thể bị loại theo quy tắc shell. Không dùng `$(...)` để truyền binary data hoặc text mà trailing newlines là dữ liệu bắt buộc.

### 10.3. NUL bytes và lỗi của child

Shell variables thông thường không lưu NUL nguyên vẹn. Exit status bên trong substitution có thể bị lệnh/assignment xung quanh che theo context. Nếu command có thể thất bại, xác định nơi lưu status thay vì chỉ đọc biến output và đoán success.

### 10.4. `source` nằm bên trong `$(...)` vẫn không sửa parent

```bash
# Minh họa: ngay cả sourced file cũng chạy trong environment
# của command substitution và không truyền thay đổi shell ngược lên.
# result=$(source ./trusted-settings.sh; printf '%s' "$SCOPE_PROBE")
```

Không dùng “source trong substitution” làm cách cập nhật biến của parent; điều đó chỉ trích xuất **stdout**, không phải state changes.

## 11. Pipeline và subshell: vì sao `while read` mất biến?

Một ví dụ thường gây nhầm:

```bash
count=0
printf '%s\n' alpha beta gamma | while IFS= read -r line; do
  count=$((count + 1))
done
printf 'count=%s\n' "$count"
```

Trong nhiều Bash configurations, các thành phần pipeline được chạy trong subshell, nên `count` của vòng `while` có thể bị thay **chỉ ở subshell**. Parent vẫn in `0`.

### 11.1. Không kết luận mọi shell đều luôn trả 0

Bash có `lastpipe` option trong các điều kiện thích hợp; một số shell khác có thể chạy phần cuối pipeline trong current shell. Vì vậy đây là vấn đề **portability và shell settings**. Kiểm tra shell/version/options thật, không chỉ dựa vào một ví dụ trên máy của người khác.

### 11.2. Process substitution trong Bash

```bash
count=0
while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta gamma)
printf 'count=%s\n' "$count"
```

Trong Bash, process substitution `<(...)` tạo một input source cho vòng `while`, còn chính vòng lặp được chạy trong current shell ở cách viết này. Do đó `count` thường được giữ lại. **`<(...)` không phải POSIX sh syntax.**

### 11.3. Input redirection từ file trong POSIX sh

```sh
count=0
while IFS= read -r line; do
  count=$((count + 1))
done < ./input.txt
printf 'count=%s\n' "$count"
```

Khi file test tồn tại và quyền đọc phù hợp, vòng `while` không cần pipeline để nhận stdin nên có thể giữ thay đổi biến trong enclosing shell. Đừng tạo/ghi đè file thật chỉ để kiểm tra ví dụ.

### 11.4. Một biến export trong vòng pipeline không đổi parent

`export COUNT` bên trong child loop chỉ đánh dấu export cho các lệnh con của loop đó. Nó không khắc phục bản chất subshell. Muốn đem aggregate về parent, thiết kế stdout/temporary data hoặc tránh subshell theo shell target.

## 12. Arrays, functions và aliases không được “export” như chuỗi đơn giản

### 12.1. Bash arrays không phải environment variables POSIX

```bash
items=('alpha' 'beta')
printf '%s\n' "${items[@]}"
```

Một array của Bash không tự được chuyển nguyên dạng qua POSIX environment `NAME=value`. Đừng `export items` rồi kỳ vọng child `sh` có một Bash array tương đương; hãy serialize theo format có hợp đồng hoặc truyền arguments.

### 12.2. Shell functions không là executable chung

Bash có một số cơ chế export functions theo định dạng riêng, nhưng không portable sang POSIX sh, PowerShell hoặc các applications khác. Exported shell functions cũng có lịch sử rủi ro bảo mật khi parser/runtime xử lý untrusted environment. Không dùng export functions qua ranh giới không tin cậy như cách truyền API.

### 12.3. Aliases là thông tin nội bộ của shell

```bash
alias ll='ls -l'
```

Alias thường là cú pháp shell expansion chứ không phải environment entry của process. Một child `sh` không tự có alias `ll` của Bash cha. Chọn executable/arguments rõ thay vì dựa vào alias của terminal tương tác.

### 12.4. Bash shell options và traps không được “export” như data

Các tùy chọn như `set -e`, `pipefail`, `shopt` hoặc `trap` thuộc trạng thái shell, không phải chỉ một chuỗi environment mà mọi shell tự đồng bộ. Một số biến Bash như `SHELLOPTS` có thể ảnh hưởng child Bash theo quy tắc riêng, nhưng không phải cơ chế chung để đồng bộ shell state và có rủi ro khi được nhận từ untrusted source.

## 13. `exec` và sự thay thế process

Trong POSIX-like shells, `exec command` thường thay shell process hiện tại bằng command thay vì tạo một child và chờ.

```sh
# Minh họa, KHÔNG chạy trong terminal bạn cần giữ:
# exec /usr/bin/printf '%s\n' 'replaced shell'
```

### 13.1. Vì sao `exec` không giúp cập nhật parent?

Một process được thay thế bằng executable mới vẫn có environment được truyền theo rules `exec`; parent của process đó không được cập nhật environment ngược lại. `exec` không là kênh return variable.

### 13.2. `exec` có thể làm terminal/session kết thúc

Nếu chạy `exec` trực tiếp trong login shell hoặc terminal, shell bị thay thế và có thể thoát sau khi command kết thúc. Chỉ dùng trong script/entrypoint khi hiểu lifecycle và đã được phép.

### 13.3. `exec` hữu ích cho container entrypoints

Wrapper container có thể cấu hình environment rồi `exec` application để process chính nhận signals và lifecycle tốt hơn, nhưng cần kiểm soát source của biến và file/code paths. Đừng dùng `exec` như cách giải quyết lỗi export khi chưa xác định scope.

## 14. PowerShell có hai hệ scope cần tách riêng

Trong PowerShell, biến PowerShell thường (ví dụ `$SCOPE_PROBE`) và **environment variables** (ví dụ `$env:SCOPE_PROBE`) không phải một.

```powershell
$SCOPE_PROBE = 'PowerShell-variable'
$env:SCOPE_PROBE = 'process-environment'

Write-Output "PowerShell variable: $SCOPE_PROBE"
Write-Output "Environment: $env:SCOPE_PROBE"
```

Một native executable được launch từ PowerShell thường kế thừa **process environment**, không tự có PowerShell variable `$SCOPE_PROBE`.

### 14.1. Bảng scope và lifetime

| Cú pháp/nguồn | Phạm vi chính | Child native process có tự nhận? |
| --- | --- | --- |
| `$value` | PowerShell scope hiện tại | Không dưới dạng env entry |
| `$local:value` | Local scope trong PowerShell | Không |
| `$script:value` | Script scope theo quy tắc PowerShell | Không |
| `$global:value` | Global scope trong session/runspace | Không |
| `$env:VALUE` | Environment của process PowerShell | Thường có nếu launcher kế thừa |
| `[Environment]::SetEnvironmentVariable(...,'Process')` | Environment của process | Thường có với child |
| `[Environment]::SetEnvironmentVariable(...,'User')` trên Windows | Giá trị được lưu cho user theo OS mechanism | Không sửa process hiện tại tự động |
| `[Environment]::SetEnvironmentVariable(...,'Machine')` trên Windows | Giá trị machine-level, cần quyền phù hợp | Không sửa mọi process đang chạy |

### 14.2. Vì sao `$SCOPE_PROBE = ...` không thay `$env:SCOPE_PROBE`?

`$SCOPE_PROBE` thuộc PowerShell variable namespace. Trong khi đó `$env:SCOPE_PROBE` truy cập Environment provider chứa các entries mà process có thể truyền cho child. Chúng là **hai nơi lưu khác nhau** dù cùng một tên hiển thị.

### 14.3. Quan sát cả hai mà không in secret

```powershell
$SCOPE_PROBE = 'ps-value'
$env:SCOPE_PROBE = 'env-value'

Write-Output ('normal variable present: ' + [bool](Get-Variable -Name SCOPE_PROBE -ErrorAction SilentlyContinue))
Write-Output ('environment entry present: ' + (Test-Path Env:SCOPE_PROBE))
```

Hai phép kiểm tra existence không cho biết giá trị nào đang thắng trong application. Đối với biến có thể chứa secret, không gọi `Get-Variable` rồi in cả object/value lên log.

### 14.4. Child process không thấy global PowerShell variable thông thường

`$global:SCOPE_PROBE = 'x'` có thể làm các PowerShell scopes trong cùng session thấy biến qua scope resolution, nhưng native process hoặc một PowerShell process mới không tự nhận nó làm environment entry. Chỉ thêm prefix `global:` không thay việc cần `$env:`.

## 15. PowerShell `local`, `script`, `global` và function scope

Trong PowerShell, variable scoping thường tuân quy tắc tìm tên từ scope hiện tại tới parent scopes. Function tạo scope riêng khi được gọi theo cách thông thường.

### 15.1. Function gán một biến không prefix

```powershell
$SCOPE_PROBE = 'outer'
function Test-LocalAssignment {
    $SCOPE_PROBE = 'inside-function'
    Write-Output "inside=$SCOPE_PROBE"
}
Test-LocalAssignment
Write-Output "outside=$SCOPE_PROBE"
```

Kết quả khái niệm:

```text
inside=inside-function
outside=outer
```

Một phép gán trong function thường tạo/cập nhật binding trong **scope function** nếu không dùng modifier target khác, không sửa binding caller theo ý nghĩ “function là chung một shell”.

### 15.2. Thay đổi `$script:` hoặc `$global:` có chủ đích

```powershell
$script:SCOPE_PROBE = 'script-owned'
function Set-ScriptProbe {
    $script:SCOPE_PROBE = 'changed-in-script-scope'
}
Set-ScriptProbe
Write-Output $script:SCOPE_PROBE
```

`$script:` có ý nghĩa trong ngữ cảnh script/module; `$global:` là global scope của session/runspace. Không dùng chúng để “sửa mọi nơi” nếu biến cần được trả bằng output/return value: việc thay state global khiến code khó test và dễ gây xung đột giữa libraries.

### 15.3. Function output không tự là mutation của caller

PowerShell functions có thể xuất objects lên pipeline, rồi caller gán:

```powershell
function Get-Mode {
    'readonly'
}
$APP_MODE = Get-Mode
```

Đây là **trả dữ liệu rõ ràng**. Với mục tiêu chia sẻ một kết quả, nó thường dễ bảo trì hơn function sửa một biến `global:` mà caller không biết.

### 15.4. Dot-sourcing trong PowerShell

```powershell
# Chỉ minh họa với một script tin cậy:
# . ./trusted-config.ps1
```

Dấu chấm + khoảng trắng làm script được **dot-source** vào scope đang dùng, có thể làm biến/functions tồn tại sau khi script hoàn tất. Ngược lại:

```powershell
# Cách gọi một script như command:
# & ./trusted-config.ps1
```

`&` là call operator; script chạy theo PowerShell invocation/scoping rules, không có nghĩa các variables local của script được cập nhật trong caller. **Dot-source thực thi code**, không làm file config trở thành dữ liệu an toàn.

### 15.5. `$private:` không phải biến môi trường

PowerShell có scope modifier `private:` hạn chế cách biến được thấy qua child scopes theo semantics PowerShell. Nó không tự tạo protection ở OS/process boundary và không thay quyền của process. Đừng dùng `private:` thay secret management.

## 16. PowerShell `$env:` và kế thừa cho process con

### 16.1. Set trong process PowerShell hiện tại

```powershell
$env:SCOPE_PROBE = 'child-visible'
Write-Output $env:SCOPE_PROBE
```

Một process con mới được tạo bởi PowerShell thường nhận biến ấy nếu launcher không xây environment riêng.

### 16.2. Một phép thử với child PowerShell 7 khi có `pwsh`

```powershell
# Chỉ thử nếu pwsh được cài và đã xác minh đường dẫn:
$env:SCOPE_PROBE = 'from-parent-ps'
& pwsh -NoProfile -Command 'Write-Output $env:SCOPE_PROBE'
```

Kết quả mong đợi là `from-parent-ps`. Đây là ví dụ yêu cầu executable `pwsh` tồn tại trên PATH; Windows PowerShell 5.1 thường có `powershell.exe`, không phải `pwsh` mặc định.

### 16.3. Child thay `$env:` không sửa parent

```powershell
$env:SCOPE_PROBE = 'parent-value'
& pwsh -NoProfile -Command '$env:SCOPE_PROBE = "child-value"; Write-Output $env:SCOPE_PROBE'
Write-Output "parent=$env:SCOPE_PROBE"
```

Kết quả khái niệm:

```text
child-value
parent=parent-value
```

Child là process khác. Khi child thoát, environment của PowerShell cha vẫn giữ giá trị của chính nó.

### 16.4. Xóa environment variable cần xét phiên bản

Việc gán `$env:NAME = $null` hoặc chuỗi rỗng có khác biệt quan trọng giữa PowerShell versions, đặc biệt PowerShell 7.5 so với các bản cũ. Đừng dựa vào một cú pháp “gán rỗng là unset” cho mọi version. Với PowerShell/.NET phù hợp, có thể dùng `[Environment]::SetEnvironmentVariable('SCOPE_PROBE', $null, 'Process')` để xóa process entry theo API semantics và xác minh lại bằng `Test-Path Env:SCOPE_PROBE`.

### 16.5. `Start-Job` và các runspaces không giống session hiện tại

PowerShell background jobs có thể chạy trong process/runspace tách biệt; PowerShell variables có thể không tự có như caller, còn environment inheritance tùy cách job tạo. `Start-ThreadJob` hoặc `ForEach-Object -Parallel` có semantics khác với process jobs và khác nhau theo phiên bản. Khi cần truyền input, dùng `-ArgumentList`, `$using:` trong những ngữ cảnh được hỗ trợ hoặc explicit process environment, rồi đo ở job thực.

## 17. Process, User và Machine environment trên Windows

Windows có các nguồn giá trị environment được lưu theo process/user/machine, nhưng **process environment là snapshot được tạo khi process khởi động**, không phải một view tự làm mới liên tục.

### 17.1. Đặt biến trong process

```powershell
[Environment]::SetEnvironmentVariable('SCOPE_PROBE', 'session-only', 'Process')
[Environment]::GetEnvironmentVariable('SCOPE_PROBE', 'Process')
```

Lệnh sửa **process hiện tại**. Child mới có thể kế thừa entry đó, nhưng desktop app và service đã chạy không tự nhận thay đổi.

### 17.2. User/Machine settings là thay đổi persistent, không phải broadcast toàn bộ

Trên Windows, có API:

```powershell
# Minh họa API persistent, KHÔNG chạy chỉ để thực hành:
# [Environment]::SetEnvironmentVariable('SCOPE_PROBE', 'user-setting', 'User')
# [Environment]::SetEnvironmentVariable('SCOPE_PROBE', 'machine-setting', 'Machine')
```

`User`/`Machine` liên quan lưu trữ environment settings theo OS (thường Registry trên Windows), cần quyền phù hợp. Chúng không thay environment block của process hiện đang chạy; một process mới được tạo bởi **launcher còn giữ environment cũ** cũng có thể nhận snapshot cũ.

### 17.3. Một terminal mới không chắc đọc registry trực tiếp

Terminal được mở mới có thể kế thừa environment của Windows Explorer hoặc terminal host process đang chạy. Các thông báo thay đổi environment và hành vi launcher/app ảnh hưởng thời điểm giá trị mới có hiệu lực. Không hứa “sửa User PATH thì tab mới ngay lập tức nhận” nếu chưa đo nơi launcher lấy environment.

### 17.4. Ưu tiên test process-scoped variables

Thay User/Machine PATH có thể ảnh hưởng nhiều ứng dụng và yêu cầu restart. Để thử lỗi export, chỉ đặt `SCOPE_PROBE` trong process PowerShell thử nghiệm; nếu cần thay permanent settings cho ứng dụng, thực hiện theo quy trình quản trị riêng.

## 18. PowerShell profiles không tự áp vào mọi process

`$PROFILE` chỉ đường dẫn profile scripts phù hợp với host/current-user/all-users theo PowerShell rules. Profile có thể set aliases/functions, `$env:PATH` hoặc modules trong những phiên được nạp profile.

### 18.1. Profile chạy trong terminal không đồng nghĩa CI/service đọc nó

`powershell.exe -NoProfile` hoặc `pwsh -NoProfile` có chủ đích không nạp profiles thông thường. CI runner cũng có thể chạy `-NonInteractive` hoặc một host khác. Đặt cấu hình job duy nhất trong profile cá nhân thường tạo lỗi khó tái hiện.

### 18.2. Profiles giữa Windows PowerShell và PowerShell 7 có thể khác

Hai editions có paths/module ecosystems/encoding và runtime semantics khác nhau. Một script được test trong Windows Terminal PowerShell 7 không chứng minh Task Scheduler chạy `powershell.exe` sẽ có `$env:PATH` và module tương tự.

### 18.3. Không dot-source profile chưa tin cậy để chữa lỗi

Profile scripts có quyền thực thi code trong session. Nếu file từ nguồn chưa review, chẩn đoán phải kiểm tra code provenance/permissions trước khi nạp, không chạy thử với quyền admin.

## 19. `Start-Process`, terminal app và environment kế thừa

Một PowerShell script gọi child bằng `& executable`, `Start-Process`, .NET `ProcessStartInfo` hoặc scheduler APIs có thể tạo **environment khác nhau** tùy version và flags.

### 19.1. Không suy `-Environment` có ở mọi PowerShell

Các phiên bản PowerShell mới hơn có hỗ trợ cấu hình environment của `Start-Process` theo cơ chế riêng; Windows PowerShell 5.1 không có cùng tập options. Khi viết script đa phiên bản, kiểm tra `Get-Command Start-Process -Syntax` và docs của runtime đích, không copy options từ 7.x sang 5.1.

### 19.2. `UseNewEnvironment` không phải “copy environment mới nhất” universal

Trên Windows, một số cách launch process có thể tạo môi trường dựa trên machine defaults thay vì environment current process. Điều đó có thể làm mất User variables hoặc path modifications đã set trong caller. Phải xác định chính xác API/flags khi chẩn đoán child thiếu biến.

### 19.3. Environment của remote process không tự đổi sau launch

Khi PowerShell khởi chạy remote process (WinRM/SSH/service control), môi trường cuối cùng do remote launcher và security settings quy định; nó không phải environment block của PowerShell local được copy tất cả.

### 19.4. Cần log environment ở child thật khi điều tra

Nếu app thất bại, dùng một diagnostic command có quyền phù hợp bên trong **chính action/runspace/worker** thay vì in `$env:SCOPE_PROBE` trong tab interactive. Để tránh secrets, dùng sentinel hoặc presence-only checks.

## 20. CMD `set` là environment của CMD process hiện tại

Trong Windows CMD, `set` dùng để xem/đặt environment của process `cmd.exe`.

```bat
@echo off
set "SCOPE_PROBE=cmd-session"
echo %SCOPE_PROBE%
```

Đây là code batch minh họa. Khi gõ trong cửa sổ CMD tương tác, biến ảnh hưởng environment của CMD process ấy và các child processes được tạo về sau. Nó không tự sửa biến của PowerShell tab khác hoặc toàn máy.

### 20.1. Vì sao viết `set "NAME=value"`?

Cách quote này giúp tránh vô tình đưa khoảng trắng sau value vào biến khi viết trong batch. Dấu nháy bao trùm cặp `NAME=value` theo cú pháp của CMD `set`; nó không phải cơ chế quoting POSIX shell.

### 20.2. `set` không giống POSIX `set`

POSIX shell `set` quản lý positional parameters/shell options và có thể in variables, còn CMD `set` chủ yếu thao tác environment. Trùng tên không có nghĩa cùng semantics. Đừng copy `set VAR=value` từ CMD sang Bash.

### 20.3. Child `cmd /C` nhận snapshot rồi thoát

```bat
@echo off
set "SCOPE_PROBE=parent-cmd"
cmd.exe /D /C "set SCOPE_PROBE=child-cmd"
echo %SCOPE_PROBE%
```

`/D` ngăn CMD AutoRun commands cho child theo Windows CMD behavior; `/C` chạy command rồi thoát. CMD cha vẫn có `SCOPE_PROBE=parent-cmd`, không nhận ngược thay đổi từ process con.

### 20.4. Batch script trong cùng CMD có thể sửa biến caller

Khi chạy một batch file theo các cơ chế của CMD, script có thể chạy trong ngữ cảnh `cmd.exe` hiện tại/chuỗi batch calls và ảnh hưởng environment nếu không giới hạn bằng `SETLOCAL`. Đây là điểm khác với Unix executable script thông thường. Trong batch-to-batch control flow, `CALL` cần thiết khi muốn quay về batch cha sau batch con theo CMD rules.

### 20.5. Không lẫn `set` với cập nhật Windows User PATH

CMD `set "PATH=..."` sửa current CMD environment. Nó không viết registry User/Machine PATH và không làm các services đã chạy nhận giá trị. Thay PATH ở process hiện tại có thể che executable commands; dùng `SCOPE_PROBE` để thực hành thay vì đổi PATH thật.

## 21. CMD `SETLOCAL` và `ENDLOCAL` giới hạn scope của batch

Trong batch, `SETLOCAL` tạo một phạm vi environment local cho các thay đổi sau nó; `ENDLOCAL` kết thúc phạm vi ấy theo CMD semantics.

```bat
@echo off
set "SCOPE_PROBE=outer"
setlocal
set "SCOPE_PROBE=inner"
echo inside=%SCOPE_PROBE%
endlocal
echo outside=%SCOPE_PROBE%
```

Kết quả thường thấy:

```text
inside=inner
outside=outer
```

### 21.1. `SETLOCAL` giúp batch không làm “bẩn” environment caller

Một script setup có thể set PATH/variables tạm thời để chạy commands rồi restore khi scope kết thúc. Nhưng các child được tạo **bên trong** `SETLOCAL` vẫn có thể nhận environment đang active trong scope ấy.

### 21.2. `SETLOCAL` không tạo security sandbox

Batch vẫn có quyền filesystem/network của account; `SETLOCAL` chỉ giới hạn những thay đổi environment và một số CMD settings. Không coi nó là biện pháp ngăn code chưa tin cậy đọc secret hay gọi executable.

### 21.3. Batch file kết thúc có thể tự kết thúc local scope

CMD có cơ chế tự dọn những `SETLOCAL` scope còn mở khi batch file kết thúc trong những trường hợp thông thường. Tuy nhiên, không nên dựa vào những cơ chế khó hiểu để truyền biến về caller. Dùng một interface rõ ràng và kiểm tra trong batch context.

### 21.4. Một mẹo truyền value qua `ENDLOCAL` cần hiểu expansion timing

Các mẫu như `endlocal & set "VAR=..."` thường dựa vào CMD percent expansion xảy ra trước khi command group thực thi. Đây là thủ thuật dễ lỗi nếu value chứa `%`, `!`, `&` hoặc các ký tự đặc biệt. Với automation quan trọng, ưu tiên output file/protocol hoặc script structure có scope/arguments tường minh, không tự ghép dữ liệu chưa tin cậy vào CMD command strings.

## 22. CMD `%VAR%` và delayed expansion: biến không hề mất nhưng đọc sai thời điểm

Một lỗi rất phổ biến: thay biến bên trong parenthesized block rồi dùng `%VAR%` đọc lại nhưng vẫn thấy giá trị cũ.

### 22.1. Ví dụ without delayed expansion

```bat
@echo off
set "SCOPE_PROBE=before"
(
    set "SCOPE_PROBE=after"
    echo inside block=%SCOPE_PROBE%
)
echo after block=%SCOPE_PROBE%
```

Trong CMD batch, `%SCOPE_PROBE%` bên trong một block có thể được expand khi **toàn block được parse**, trước lúc lệnh `set ...=after` chạy. Vì vậy `inside block` có thể in `before` dù value đã đổi.

### 22.2. Sử dụng delayed expansion có chủ đích

```bat
@echo off
setlocal EnableDelayedExpansion
set "SCOPE_PROBE=before"
(
    set "SCOPE_PROBE=after"
    echo inside block=!SCOPE_PROBE!
)
endlocal
```

`!SCOPE_PROBE!` được expand lúc thực thi theo delayed expansion semantics. Nhưng cần thận trọng: dấu `!` trong **dữ liệu thật** có thể bị thay đổi/mất nếu xử lý sai khi delayed expansion bật.

### 22.3. Phân biệt lỗi expansion với lỗi export

CMD `set` đã sửa environment trong cùng process. Nếu `echo %VAR%` in giá trị cũ trong block, thường là do **thời điểm CMD parser mở rộng biến**, không phải biến chưa được “export”.

### 22.4. `%ERRORLEVEL%` cũng có lỗi tương tự

Khi đọc exit status trong grouped blocks, `%ERRORLEVEL%` có thể bị expand sớm. CMD có thêm cú pháp `if errorlevel N` với semantics so sánh ngưỡng khác `if "%ERRORLEVEL%"=="N"`; cần xem contract của flow và xử lý failures theo đúng batch rules.

## 23. `setx` khác `set` và không sửa CMD đang chạy

`setx` là một Windows command để lưu environment settings ở user/machine scope trong những trường hợp được hỗ trợ. Nó **không giống** `set` dùng cho current CMD process.

### 23.1. Không dùng `setx` để thử một biến tạm

```bat
rem Ví dụ chỉ để nhận diện, KHÔNG chạy trong máy đang dùng:
rem setx SCOPE_PROBE permanent-value
```

`setx` có thể ảnh hưởng những process khởi tạo về sau, và một process hiện tại chưa chắc có thay đổi. Nó không giải quyết một script đang chạy cần nhận biến **ngay lập tức**.

### 23.2. Đặc biệt tránh `setx PATH ...` tùy tiện

Thao tác persistent PATH có thể làm hỏng lookup cho user/machine, thay thứ tự binaries hoặc đưa directory không đáng tin vào search path. Các phiên bản/platform có thể có giới hạn/biến đổi value khác nhau. Khi sửa PATH, dùng quy trình được quản trị và kiểm tra dữ liệu hiện có, không dùng CMD one-liner tự động để “fix missing export”.

### 23.3. Process mới có thể vẫn kế thừa environment cũ

Một ứng dụng launcher hoặc Windows service đang chạy trước khi `setx` ghi registry có thể tiếp tục tạo child với environment block cũ. Do đó, việc “đã lưu trong User variables” không bằng “job hiện tại đã nhận”.

### 23.4. Đọc lại bằng process đích

Nếu user setting được thay có chủ đích, cần kiểm tra trong **process mới được tạo theo cơ chế sản phẩm sẽ dùng**: Task Scheduler service, IDE, terminal host, explorer-launched app... Đừng lấy output từ một CMD tab khác làm bằng chứng tuyệt đối.

## 24. So sánh nhanh giữa Bash, PowerShell và CMD

| Mục tiêu | Bash/POSIX-like | PowerShell | CMD |
| --- | --- | --- | --- |
| Biến local của interpreter | `NAME=value` | `$name = 'value'` | Environment qua `set` |
| Tạo biến cho child | `export NAME=value` | `$env:NAME = 'value'` | `set "NAME=value"` |
| Chỉ cho một external command | `NAME=value command` | Xây child environment/đặt rồi phục hồi theo version | `cmd /C "set ... & command"` với quoting kiểm chứng |
| Đọc giá trị | `"$NAME"` | `$env:NAME` hoặc `$name` khác scope | `%NAME%` |
| Kiểm tra unset | `${NAME+x}` | `Test-Path Env:NAME` cho env | `if defined NAME ...` |
| Source/cùng scope | `. script.sh`; Bash `source` | `. script.ps1` | Batch invocation/`CALL` và `SETLOCAL` rules |
| Subprocess scope | `( ... )`, `bash script.sh` | `pwsh -Command ...`, `Start-Process` | `cmd /C ...` |
| Scope local của function | Bash `local` | PowerShell local function scope | `SETLOCAL` trong batch |
| Tạo persistent User setting | Thường qua login/OS config, không có một lệnh universal | Windows `SetEnvironmentVariable(...,'User')` | `setx` khi được phép |
| Sai khác dễ gặp | Subshell, pipeline, export | `$name` vs `$env:name`, script/global scope | Percent expansion trước execution |

### 24.1. Không có một lệnh “export” chung mọi OS

`export NAME=value` là cú pháp POSIX-like shell, không phải PowerShell/CMD. `setx` không là phiên bản Windows của `export`: một bên lưu persistent setting, một bên đánh dấu biến cho child environment trong shell.

### 24.2. Các cách sửa đúng phải nhắm process đang tiêu thụ

Đọc tên biến bằng `printenv` ở Bash local, `$env:NAME` trong PowerShell tab hoặc `set` trong CMD không chứng minh application chạy bởi cron, service hoặc CI đã nhận đúng value. Luôn đo **tại process boundary thật**.

### 24.3. Trước khi sao chép ví dụ, xác định shell

PowerShell gọi `sh` trong WSL/Git Bash, CMD gọi `powershell.exe`, Bash gọi `pwsh` là các **process transitions**, mỗi chuyển tiếp có environment inheritance/argv/encoding và permission effects. Không dịch cú pháp chỉ bằng thay `$` thành `%`.

## 25. SSH: local export không có nghĩa remote đã nhận biến

Một biến có thể được export trong terminal local, nhưng `ssh user@host command` thường chạy command trong **remote session do sshd/server tạo environment riêng**.

### 25.1. Ba nơi có thể bị nhầm

```text
Bash local
   |
   +-- SCOPE_PROBE=hello (shell-only)
   |
   +-- export SCOPE_PROBE
          |
          v
SSH client process
   |
   +-- SendEnv/SetEnv có yêu cầu gửi?
          |
          v
SSH server (AcceptEnv policy)
   |
   +-- tên được phép chấp nhận?
          |
          v
Remote shell / command
   |
   +-- profile/PAM/wrapper có override?
          |
          v
Remote application
```

Đây là **nhiều cổng kiểm soát**, không phải một lần export là xong.

### 25.2. OpenSSH `SendEnv` và `AcceptEnv`

Trong OpenSSH, client `SendEnv` có thể chọn tên biến từ environment local để đề nghị gửi, `SetEnv` có thể đặt cặp tên/giá trị được đề nghị; server `AcceptEnv` chọn các tên được phép nhận theo policy. Không mở `AcceptEnv *` trên production để sửa một biến thử.

### 25.3. Gán biến trong remote command là cơ chế khác

```sh
# Chỉ minh họa, chỉ chạy nếu có host được phép:
# ssh reporter@trusted-host 'SCOPE_PROBE=readonly sh -c '"'"'printf "%s\n" "$SCOPE_PROBE"'"'"''
```

Ví dụ nested quotes cho thấy dữ liệu được parser local và remote xử lý nhiều lần. Ở remote POSIX shell, assignment `SCOPE_PROBE=readonly` đứng trước `sh` là **thiết lập environment của command ở remote**, không phải SSH env forwarding request. Trong PowerShell/CMD local hoặc remote, cú pháp sẽ khác.

### 25.4. Kiểm tra không cần in toàn environment remote

```bash
# Mẫu Bash local + remote POSIX shell, chỉ host được phép:
# ssh -T reporter@trusted-host \
#   'printf "remote=%s\n" "${SCOPE_PROBE-<unset>}"'
```

Nếu output là `<unset>`, chưa đủ để biết biến bị mất ở client `SendEnv`, server `AcceptEnv`, shell startup hay wrapper. Phải kiểm chứng **từng chặng**.

### 25.5. `TERM` có trường hợp đặc biệt

OpenSSH thường xử lý `TERM` riêng khi cấp pseudo-terminal, không giống mọi arbitrary environment request. Đừng thấy TERM có mà suy `SCOPE_PROBE` sẽ được gửi hoặc server chấp nhận mọi biến.

### 25.6. Không dùng SSH env forwarding như secret channel mặc định

SSH mã hóa transport nhưng command line, config, logs và process environment có thể lộ dữ liệu ở endpoints. Chỉ truyền tên được phép; dùng credential delivery được quản trị cho tokens/password.

## 26. `sudo` và `su`: biến có thể bị lọc tại ranh giới đặc quyền

Một command chạy được trong Bash user bình thường nhưng thiếu biến sau `sudo`:

```text
User shell (exported SCOPE_PROBE)
    |
    v
sudo / su policy
    |
    +-- env_reset / env_keep / secure_path / PAM...
    |
    v
Process của account đích
```

### 26.1. `sudo` không mặc định bảo toàn toàn bộ environment

Các sudoers policies thường có thể bật `env_reset` hoặc áp `secure_path`. Dù biến được export ở user shell, `sudo command` có thể không truyền nó sang target process.

### 26.2. `sudo -E` không phải cách sửa chung

`-E` yêu cầu preserve environment khi policy cho phép. Với các biến `PATH`, `PYTHONPATH`, `LD_*` hay startup hooks, việc giữ toàn bộ environment khi nâng quyền có thể làm runtime nạp mã không đáng tin. Không dùng `sudo -E` để vượt policy; cấu hình biến cần thiết bằng cơ chế được duyệt.

### 26.3. Chẩn đoán identity trước, environment sau

Một phép thử có `sudo` cần quyền được cấp và không yêu cầu tương tác nếu job thực là non-interactive. Tránh `sudo env` toàn bộ vì có thể lộ secrets; so **identity/selected sentinel** bên trong command đích được phép.

### 26.4. `su -` và `su` có thể tạo môi trường khác

Login mode, target account, PAM và implementation ảnh hưởng HOME/PATH/profile. Không chỉ dựa vào dấu `-` để suy mọi hệ có cùng behavior. Đo đúng account và mode mà application đang dùng.

## 27. Cron và scheduler: process chạy sau này không nhận terminal export

Một cron daemon hoặc scheduler service thường tồn tại **độc lập với terminal của user**. Khi đến lịch, nó tạo process với environment theo scheduler configuration.

### 27.1. Vì sao `export` ở terminal không đổi cron job?

```text
Terminal A (export APP_MODE=report) ── X ──> Cron daemon đã chạy
                                             |
                                             v
                                        Cron job process
```

Cron không phải child được tạo từ terminal A sau khi export. Muốn job có `APP_MODE`, cần cấu hình environment ở **job launcher**, một script wrapper đáng tin hoặc nguồn config của ứng dụng.

### 27.2. Crontab environment assignment không phải Bash profile

Một số cron implementations cho phép khai báo biến ở các dòng riêng:

```cron
# Minh họa, không chỉnh crontab thật:
APP_MODE=readonly
# 0 2 * * * /opt/app/bin/report.sh
```

Parsing/expansion của cron khác Bash: không mặc định `PATH=$HOME/bin:$PATH` được mở rộng theo shell semantics. Giữ paths rõ và kiểm tra implementation của cron đang chạy.

### 27.3. `SHELL` trong crontab và shebang của script

Cron có thể dùng `/bin/sh` để parse command field, còn script có shebang khác. Nếu command field ghi `sh /opt/app/run.sh` thì có thể bỏ qua shebang Bash. Điều này có thể trông như lỗi biến/scope vì cú pháp `export`/arrays/`local` bị shell khác xử lý.

### 27.4. Cron có HOME, PATH và cwd riêng

Một script dùng `./config`, `python` hoặc `$HOME/.config` có thể tìm vị trí khác interactive terminal. Không chỉ so một biến: đo **identity, PATH, cwd, interpreter** trong job nếu những yếu tố ấy quyết định output.

### 27.5. Output và mã thoát cũng có thể “mất”

Cron job có thể chạy thành công/thất bại nhưng stdout/stderr được gửi tới mail/log hoặc bị redirect. Không lấy việc “không thấy echo” làm bằng chứng biến chưa export. Kiểm tra scheduler logs, exit status và output hậu điều kiện theo quyền được cấp.

## 28. systemd: environment thuộc service unit và manager

Một Linux systemd service thường nhận environment được systemd tạo từ unit/manager settings cùng các nguồn được hỗ trợ, **không tự nhận biến của shell đang gọi `systemctl`**.

### 28.1. Lệnh điều khiển service không truyền environment cho app mặc định

```sh
# Chỉ là ví dụ minh họa, không thực thi restart/start thật:
# APP_MODE=readonly systemctl start report.service
```

`APP_MODE` trong ví dụ chỉ được cấp cho **process `systemctl` ở local shell** theo POSIX assignment semantics. Không hứa service sẽ nhận `APP_MODE`.

### 28.2. Unit có thể định nghĩa environment tường minh

```ini
# Ví dụ cấu hình học tập; không sửa unit trên production:
[Service]
Type=oneshot
User=appworker
WorkingDirectory=/opt/example
Environment="APP_MODE=readonly"
ExecStart=/opt/example/bin/report
```

Service app chỉ nhận biến theo unit/manager và systemd rules, có thể chịu chính sách sandbox và identity riêng. `Environment=` không là lời đảm bảo mọi executable tồn tại.

### 28.3. `EnvironmentFile` không phải `source`

`EnvironmentFile=` của systemd đọc file định dạng do systemd parse, **không chạy shell script** như `source`. Một value có `$HOME` có thể không expand theo Bash; đừng copy một file `.bashrc` rồi đoán ứng dụng sẽ nhận như terminal.

### 28.4. Thay config chưa chắc áp vào service đang chạy

Một process đã chạy có environment snapshot riêng. Khi thay unit/config, cần lifecycle/reload/restart đúng theo quy trình của hệ, có thể ảnh hưởng production. Bài học không yêu cầu thực hiện thao tác đó, chỉ phân biệt cấu hình dự kiến với process hiện có.

### 28.5. User manager khác system manager

Systemd user services chạy qua user manager với environment và lifetime riêng; thay PATH trong terminal mở sau không bảo đảm user manager đã chạy cập nhật. Không dùng `echo "$PATH"` trong terminal làm bằng chứng cho user service.

### 28.6. Quan sát khi được cấp quyền

Các lệnh như `systemctl show` hoặc `systemctl cat` có thể giúp xem properties/unit definitions, nhưng chúng không nhất thiết phản ánh **tất cả biến cuối cùng của app** sau wrapper/startup. Tránh in secret values từ unit configuration vào ticket.

## 29. Container: host export khác environment trong container

Một container process có environment do image, runtime, Compose/Kubernetes config và entrypoint tạo. Environment của shell host không tự đi vào mọi container.

### 29.1. `docker run -e` là lựa chọn riêng của launcher

```sh
# Minh họa cú pháp, không khởi chạy container thật:
# docker run --rm -e APP_MODE=readonly trusted-image:version ...
```

Đây là một **cơ chế cấu hình container lúc tạo process**, khác export trong host shell. Trong deploy thật cần pin image, kiểm tra quyền, network/filesystem và không để secret trong command line/log.

### 29.2. Host đặt `APP_MODE` nhưng container không chắc có

```sh
APP_MODE=readonly
# docker run trusted-image:version ...
```

Nếu runtime không được yêu cầu truyền biến và image không tự đặt nó, application container có thể không nhận `APP_MODE`. Docker Compose có **interpolation từ project environment/.env** và **container environment** là hai tầng khác nhau; không coi file `.env` luôn được đưa toàn bộ vào container.

### 29.3. `docker exec` mở process mới với môi trường riêng

Một process được tạo bằng `docker exec` có thể nhận environment theo container config và explicit options của exec, không tự là child của **terminal host** trong cùng cây process như một shell local thông thường. Lệnh đọc biến qua `docker exec` không được dùng để suy mọi process đã chạy trong container có cùng environment (entrypoint có thể đã sửa các biến).

### 29.4. Kubernetes env/ConfigMap/Secret có lifecycle riêng

Container environment có thể được cấp qua pod spec/config/resource. Thay nguồn config không nhất thiết cập nhật process đang chạy; policy rollout/restart, mounted files và runtime semantics đều ảnh hưởng. Secret khi đưa vào environment vẫn có rủi ro bị process/log đọc theo quyền.

### 29.5. Dùng chính context của application

Nếu một init container, entrypoint script hoặc service wrapper sửa `PATH`, đo ở shell được mở sau bằng `docker exec` chưa chắc giống application. Quan sát selected variables trong app process/diagnostics được thiết kế an toàn.

## 30. CI/CD: một step set biến không tự cho step khác

Nhiều CI systems tạo process/shell riêng cho từng step, job hoặc container. Một biến được export trong một step có thể chỉ tồn tại trong **process và children của step đó**.

### 30.1. Hai bước shell không chia sẻ runtime memory

```text
Job orchestration
    |
    +--- Step 1 shell: export APP_MODE=readonly
    |           |
    |           +-- child of step 1 có thể nhận
    |
    +--- Step 2 shell: APP_MODE chưa chắc có
                (một process/shell khác)
```

Đây là lý do `echo "$APP_MODE"` trong step 1 có giá trị nhưng step 2 lại rỗng.

### 30.2. Mỗi CI platform có cách truyền biến chính thức

Một số CI systems hỗ trợ job-level environment, step outputs, context variables, dotenv artifacts hoặc files đặc biệt để truyền giá trị giữa steps. Ví dụ **GitHub Actions** có cơ chế ghi vào `GITHUB_ENV` để biến xuất hiện ở các bước tiếp theo trong job theo policy của runner; giá trị mới không tự tồn tại trong step hiện tại chỉ vì được ghi vào file đó.

**Không áp cú pháp một nền tảng sang nền tảng khác** và không dùng file truyền biến để né permission boundary giữa untrusted PR và deploy job.

### 30.3. Subshell trong cùng step vẫn có thể làm mất kết quả

Ngay cả khi CI chạy một script duy nhất, pattern `command | while read` trên Bash có thể đặt biến trong subshell; lỗi scope này khác lỗi **step isolation**. Hãy xác định tầng nào tạo process mới trước khi sửa pipeline YAML.

### 30.4. Secret và environment leak

Nếu CI cấp deploy token ở job scope, mọi child process trong phạm vi đó có thể nhận token theo policy. Không xuất token sang toàn pipeline chỉ để sửa một lỗi APP_MODE; ưu tiên scope tối thiểu và dùng secret outputs/permissions được quản trị.

### 30.5. Jobs riêng không tự chia sẻ environment

Hai jobs có thể chạy trên hai máy/container khác nhau. Muốn chia sẻ kết quả hợp lệ, dùng job outputs/artifacts hoặc backing store có access policy, không kỳ vọng `export` ở job A tác động job B.

## 31. IDE, notebook và terminal tích hợp: sai process cha

IDE và notebook servers thường là long-running processes. Nếu IDE được mở **trước khi** User PATH thay đổi, terminal tích hợp hoặc plugin job do IDE launch có thể kế thừa snapshot environment cũ.

### 31.1. Tab shell mới có thể vẫn từ terminal host cũ

Một terminal emulator chạy lâu có thể tạo child shells theo environment của process host, không phải đọc toàn bộ User settings mỗi lần. Đóng/mở một tab không nhất thiết giống restart terminal app.

### 31.2. Notebook kernel là process riêng

Thay `os.environ` trong Python notebook kernel không tự sửa environment của Jupyter server hoặc terminal ngoài kernel. Ngược lại, thay biến trong notebook cell có thể ảnh hưởng subprocess mới của **kernel ấy**. Khi kernel restart, mọi thay đổi process-only thường mất.

### 31.3. IDE run configuration có thể override

Một IDE có thể đặt environment từ launch configuration, project settings, dotenv plugin hoặc debugger. Điều tra variable effective ở **debuggee process**, không chỉ terminal tích hợp.

### 31.4. Tránh sửa global PATH để chữa một run configuration

Nếu chỉ một project cần Python/Node version cụ thể, chọn interpreter/environment trong run config hoặc toolchain manager phù hợp. Sửa Machine PATH rộng có thể làm application khác chọn binary khác, tạo lỗi mới.

## 32. An toàn khi chẩn đoán environment

Environment có thể chứa access tokens, credentials, proxy passwords, endpoints nội bộ, đường dẫn key files hoặc runtime startup switches. Chẩn đoán đúng không có nghĩa **in ra tất cả**.

### 32.1. Không mặc định dùng `env`/`printenv`/`set` không đối số

```sh
# Anti-pattern trong CI/production:
# env
# printenv
# set
```

Trên POSIX-like systems, những lệnh trên có thể in nhiều variables; Bash `set` còn có thể in shell variables không export. PowerShell `Get-ChildItem Env:` hoặc CMD `set` không đối số cũng có thể tiết lộ giá trị nhạy cảm.

### 32.2. Chỉ kiểm tra sentinel không bí mật

```bash
# Trong Bash thử nghiệm:
SCOPE_PROBE='scope-check-42'
export SCOPE_PROBE
sh -c 'if [ "$SCOPE_PROBE" = scope-check-42 ]; then printf "MATCH\n"; else printf "MISMATCH\n"; fi'
```

Kết quả `MATCH` cho biết **child `sh`** nhận đúng biến thử ở thời điểm đó. Nó không chứng minh script khác chạy qua systemd/SSH nhận cùng giá trị.

### 32.3. Tách kiểm tra presence và kiểm tra value

Với biến có thể là secret, kiểm tra **có tồn tại không** trước; chỉ khi được phép mới xem giá trị trong môi trường hạn chế. Không ghi hash ngây thơ của token vào log làm “ẩn danh”: nếu token thuộc không gian đoán được, hash vẫn có thể gây rủi ro; chỉ xuất bằng chứng tối thiểu theo policy.

### 32.4. `/proc/PID/environ` và công cụ process inspection có thể nhạy cảm

Trên Linux, môi trường process có thể được xem qua một số API/pseudo-files như `/proc/<pid>/environ` nếu quyền cho phép. Trên Windows, công cụ debug/process inspection cũng có thể hiển thị environment. Không chụp hoặc upload raw dump vì có thể chứa credentials. Quyền đọc còn phụ thuộc user, namespaces, ptrace policies và security controls.

### 32.5. Không tự mở rộng quyền chỉ để đọc environment

Nếu diagnostic bị `Permission denied`, đó không phải tín hiệu nên chạy toàn bộ tool bằng root/Administrator. Hỏi chủ sở hữu job để dùng logs đã redact, đường điều tra có kiểm soát hoặc application-level diagnostic phù hợp.

### 32.6. Không dùng `eval` để đọc tên biến động

`eval`, `sh -c "$INPUT"` hoặc `Invoke-Expression` chuyển dữ liệu thành code, có thể gây code injection. Nếu cần truy cập environment theo tên động, dùng API dictionary/provider của runtime với allowlist và validation, không ghép chuỗi shell.

### 32.7. Không coi `set -x` là chế độ debug vô hại

Bash tracing có thể in expanded arguments, bao gồm biến secret; PowerShell verbose/transcripts và CMD echo cũng có khả năng lộ data. Khi cần trace, dùng fixture không chứa credentials, giới hạn retention và bảo vệ logs.

## 33. Quy trình chẩn đoán tám bước

Khi ứng dụng báo thiếu biến, đừng sửa `.bashrc`, User PATH hay `sshd_config` ngay. Hãy trả lời lần lượt những câu hỏi sau.

### Bước 1 — Process thực sự đang thiếu biến là process nào?

Ghi tên ứng dụng, OS, shell/launcher, user/token, runtime và cách được chạy: interactive terminal, script, function, cron, systemd, Task Scheduler, CI, SSH hay container.

**Chứng cứ tốt:** “PID của Python worker chạy từ unit X bằng user appworker” thay vì “Bash của tôi thấy biến”.

### Bước 2 — Nguồn giá trị nằm ở đâu?

Biến được gán bởi command line, shell script, profile, CI setting, Windows User/Machine settings, Docker environment hay app config? Có thể có **nhiều nguồn** cạnh tranh; xác định owner và thứ tự precedence.

### Bước 3 — Shell hiện tại có tên biến không?

Trong Bash với biến thử:

```bash
if [ "${SCOPE_PROBE+x}" = x ]; then
  printf 'SCOPE_PROBE set in this shell\n'
else
  printf 'SCOPE_PROBE unset in this shell\n'
fi
```

Đây là kiểm tra shell presence, không phải export status.

### Bước 4 — Child thông thường có nhận không?

Nếu đúng Bash shell là parent được dùng để launch child:

```bash
sh -c 'if [ "${SCOPE_PROBE+x}" = x ]; then printf "child: set\n"; else printf "child: unset\n"; fi'
```

Nếu parent có mà child không, kiểm tra `export`, `export -n`, assignment scope hoặc launcher đã lọc environment. Thử bằng **child cùng kiểu với ứng dụng thật** khi được phép.

### Bước 5 — Biến có bị sửa ở scope khác không?

Dùng sơ đồ process:

```text
Caller shell
  |
  +-- function local?             -> lifetime trong function
  +-- source script?              -> sửa current shell
  +-- bash script.sh?             -> child process
  +-- ( commands )?              -> subshell
  +-- $( commands )?             -> substitution subshell
  +-- producer | while read ...?  -> pipeline scope
  +-- pwsh -Command ...?          -> new PowerShell process
  +-- cmd /C ...?                 -> new CMD process
```

Nếu giá trị chỉ xuất hiện bên trong một nhánh, khả năng cao đó là **đúng scope nhưng sai nơi được kiểm tra**.

### Bước 6 — Một launcher/policy có tạo environment mới không?

Kiểm tra SSH `SendEnv`/`AcceptEnv`, `sudo` env filtering, cron settings, systemd unit, Windows Task Scheduler action, container env, CI job/step scoping. Không sửa policy server trước khi có bằng chứng tên biến bị chặn.

### Bước 7 — Có lỗi parser hoặc thời điểm đánh giá biến không?

- Bash: single quotes giữ `$VAR` cho shell được chạy sau; double quotes expand sớm ở shell hiện tại.
- CMD: `%VAR%` trong block có thể expand trước lệnh `set`; `!VAR!` theo delayed expansion rules.
- PowerShell: `$var` không phải `$env:var`; `$script:`/`$global:` không là OS environment.
- Remote command: local và remote shell có thể cùng parse một chuỗi.
- Config file: `KEY=value` không tự được `source` hay parser YAML/INI hiểu giống nhau.

### Bước 8 — Kiểm tra lại trong application process thật

Sau khi điều chỉnh đúng nguồn config, xác minh ứng dụng **nhận giá trị đúng**, chạy đúng executable, mở đúng file/path, tạo output hợp lệ và trả status phù hợp. Chỉ kiểm tra `echo` ở terminal khác là chưa đủ.

## 34. Bảng triệu chứng → nguyên nhân → phép kiểm tra an toàn

| Triệu chứng | Nguyên nhân khả dĩ | Phép kiểm tra ưu tiên |
| --- | --- | --- |
| Bash `echo "$X"` có giá trị, `sh -c` không thấy | Chưa export | Child sentinel/presence check |
| Sau `export -n X` child mất biến | Export attribute bị bỏ | So shell vs child |
| `VAR=x command` chạy đúng, lệnh sau mất `VAR` | Assignment chỉ cho command | Đo ngay sau command |
| `bash script.sh` gán X nhưng caller không đổi | Script là process con | So `source` với execute về mặt lý thuyết |
| `source` làm terminal đổi cwd | Nội dung chạy trong current shell | Review script trước khi source |
| Function sửa `$local:` rồi caller không đổi | PowerShell function scope | Return value hoặc explicit scope |
| Bash function dùng `local`, bên ngoài unset | Local binding kết thúc | Đo trong/sau hàm |
| `( VAR=x )` rồi ngoài không đổi | Subshell | So `(...)` với `{ ...; }` |
| `VAR=$(cmd)` có output, biến bên trong cmd không giữ | Command substitution | Phân biệt stdout vs state |
| `cmd | while read` count vẫn 0 | Pipeline subshell | Redirect input/process substitution |
| Alias có ở terminal, script không thấy | Alias không export | Xem command resolution |
| PowerShell `$X` có, native child không thấy | Không dùng `$env:X` | Test env provider |
| `$global:X` có, `pwsh` child không thấy | Global scope chỉ trong session | Child process sentinel |
| PowerShell profile set biến, task không thấy | `-NoProfile`/host khác | Kiểm tra task process |
| CMD `set` rồi tab mới không thấy | Process-only | Xem launcher/tab process |
| CMD trong `(...)` in giá trị cũ | Percent expansion timing | Delayed expansion với data test |
| `SETLOCAL` xong biến biến mất | Đã kết thúc local scope | Xem trước/sau `ENDLOCAL` |
| `setx` đã chạy, CMD hiện tại chưa đổi | Persistent store vs process block | Kiểm tra process mới phù hợp |
| Terminal mới có User PATH cũ | Launcher còn snapshot cũ | Xem process cha |
| Cron không thấy biến export ở terminal | Daemon không là child của terminal | Job-level config |
| Systemd app không nhận `APP_MODE=x systemctl ...` | Unit/manager env khác shell | Xem effective unit/app |
| SSH remote thiếu biến local | Client chưa SendEnv/server không AcceptEnv | Kiểm tra hai policy |
| `sudo` command thiếu biến | env_reset/secure_path | Kiểm tra target account/policy |
| Container không có host variable | Runtime chưa inject | Kiểm tra container environment |
| CI step 2 thiếu biến step 1 | Process isolation | Dùng platform job outputs/env facility |
| IDE run thiếu PATH mới | IDE/terminal host cũ | Xem process launch/config |
| Child thấy biến nhưng app “bỏ qua” | Sai tên/case/config precedence | App-level diagnostic |
| Linux có `APP_MODE`, Windows không nhận `app_mode` như mong đợi | Case/platform semantics | Xác định case sensitivity OS/runtime |
| Biến có nhưng rỗng | Empty khác unset | Dùng presence + length check có kiểm soát |
| App báo “command not found” dù config có | PATH/interpreter/working dir | `command -v` trong process tương ứng |

### 34.1. Một sửa đổi, một phép đo

Sau khi xác định nguyên nhân, chỉ sửa **một lớp có căn cứ** (export trong caller, scope của function, task action config...) và đo lại trong process thật. Sửa global PATH, PowerShell profile, systemd unit và CI YAML đồng thời khiến không thể biết nguyên nhân được khắc phục bởi đâu.

### 34.2. Nếu không có quyền quan sát target, không đoán

Hỏi quản trị viên/owner cung cấp selected-variable diagnostic đã redact, unit settings hoặc test job được cho phép. Không vượt quyền để xem environment/credentials của process khác.

## 35. Tình huống chẩn đoán có dữ kiện và kết luận

### 35.1. Case 1 — Bash variable có giá trị nhưng Python process không thấy

**Quan sát:**

```bash
SCOPE_PROBE='report'
printf 'shell=%s\n' "$SCOPE_PROBE"
python3 -c 'import os; print(os.getenv("SCOPE_PROBE"))'
```

Trong một Bash shell mới chưa export tên thử, Python có thể in `None` dù shell in `report`.

**Giả thuyết:** `SCOPE_PROBE` chưa export. **Thử:** chạy lại trong shell sandbox với `export SCOPE_PROBE` và cùng Python interpreter. **Kết luận:** Nếu child lúc ấy thấy `report`, lỗi là inheritance; không cần sửa Python application hay file `.bashrc`.

### 35.2. Case 2 — Script setup được execute thay vì source

**Quan sát:**

```bash
# File trusted-setup.sh có dòng:
# export SCOPE_PROBE='setup-value'

# Caller:
# bash trusted-setup.sh
# printf '%s\n' "${SCOPE_PROBE-<unset>}"
```

Giá trị không xuất hiện ở caller.

**Giả thuyết:** Setup chạy trong process con. **Thử:** review nội dung file; nếu nó được thiết kế để thay current shell và được tin cậy, source trong **sandbox** hoặc chuyển sang output/launcher config. **Kết luận:** `export` trong child không đẩy state về parent.

### 35.3. Case 3 — Counter thay đổi trong pipeline rồi trở lại số cũ

**Quan sát:** Bash script dùng `printf ... | while read ...`, tăng `count` trong loop, sau loop in `count=0`.

**Giả thuyết:** Vòng lặp nằm trong subshell do pipeline. **Thử:** thay bằng `while ...; done < file`, hoặc Bash process substitution nếu phù hợp, rồi kiểm tra count. **Kết luận:** Không phải lỗi `export`; dữ liệu thay đổi ở sai scope.

### 35.4. Case 4 — PowerShell function đặt biến nhưng script ngoài không đổi

**Quan sát:**

```powershell
$Mode = 'outer'
function Set-Mode { $Mode = 'inner' }
Set-Mode
Write-Output $Mode
```

Caller vẫn thấy `outer`.

**Giả thuyết:** Assignment nằm trong function scope. **Thử:** cho function return value và caller gán kết quả, hoặc dùng `$script:Mode` có chủ đích nếu đây là state thuộc script. **Kết luận:** Không liên quan tới `$env:Mode` cho native child.

### 35.5. Case 5 — CMD gán trong block nhưng echo in giá trị cũ

**Quan sát:**

```bat
@echo off
set "SCOPE_PROBE=old"
(
    set "SCOPE_PROBE=new"
    echo %SCOPE_PROBE%
)
```

Output có thể là `old`.

**Giả thuyết:** `%...%` được expand lúc parse block. **Thử:** batch sandbox với `SETLOCAL EnableDelayedExpansion` và `!SCOPE_PROBE!`, dùng dữ liệu không chứa dấu `!`. **Kết luận:** Biến đã đổi nhưng **phép đọc** xảy ra sai thời điểm.

### 35.6. Case 6 — Windows User PATH cập nhật nhưng Task Scheduler không nhận

**Quan sát:** User chỉnh Windows environment settings, PowerShell mở mới có PATH đúng; scheduled task vẫn báo executable không tìm thấy.

**Giả thuyết:** Task Scheduler action/service account/launcher đang dùng environment khác; Start in khác; task có thể chạy bản PowerShell khác. **Thử:** xem executable action, account, cwd, PATH trong **test task được phép**. **Kết luận:** Persistent User settings không tự cập nhật mọi process đã chạy hoặc account khác.

### 35.7. Case 7 — Biến trong SSH shell có nhưng systemd app không có

**Quan sát:** `ssh host 'printenv APP_MODE'` có giá trị, nhưng service `report.service` báo thiếu.

**Giả thuyết:** systemd manager tự tạo environment từ unit; việc điều khiển service từ SSH shell không chuyển APP_MODE vào service. **Thử:** xem unit/EnvironmentFile và application diagnostic. **Kết luận:** Cần sửa nguồn config của **service** theo quyền, không mở `AcceptEnv *`.

### 35.8. Case 8 — CI job step 1 có biến, step 2 thiếu

**Quan sát:** Step 1 chạy `export SCOPE_PROBE=ok`; step 2 đọc biến rỗng.

**Giả thuyết:** Hai steps dùng shell/process khác nhau. **Thử:** dùng environment/job-output cơ chế của CI platform, với biến sentinel. **Kết luận:** Export đúng trong step 1 không tạo persistent/shared job state.

### 35.9. Case 9 — Export đã đúng nhưng app đọc sai tên

**Quan sát:** Child đọc `SCOPE_PROBE` thành công, app lại dùng `SCOPE_MODE` theo documentation.

**Giả thuyết:** Sai tên biến, không phải sai inheritance. **Thử:** đối chiếu schema/config precedence của app; log Boolean “effective mode recognized” khi an toàn. **Kết luận:** Không chỉnh global profile để chữa lỗi tên config.

### 35.10. Case 10 — Trường hợp security: debug env làm lộ token

**Quan sát:** Người điều tra chạy `env` để tìm `APP_MODE` và dán output đầy đủ vào ticket.

**Vấn đề:** Log có thể chứa credentials. **Xử lý:** Thu hẹp quyền xem và thực hiện quy trình incident response/credential rotation nếu có khả năng tiết lộ. **Cách phòng ngừa:** Chỉ dùng tên/sentinel không bí mật hoặc presence check, không dump toàn environment.

### 35.11. Case 11 — PID và lifecycle làm thông tin trở nên cũ

**Quan sát:** Một người đọc environment của process A, restart service, rồi giả định process B vừa khởi động có cùng giá trị.

**Giả thuyết:** Process B được launcher mới với môi trường mới. **Thử:** đo dưới PID/start time tương ứng, không tái sử dụng kết quả chẩn đoán của process đã thoát. **Kết luận:** Environment gắn với **lifecycle của từng process**, không gắn cố định với tên service.

### 35.12. Case 12 — Biến vẫn có nhưng giá trị rỗng

**Quan sát:** `printenv SCOPE_PROBE` in một dòng rỗng, chương trình dùng fallback không như ý.

**Giả thuyết:** Biến đã set với chuỗi rỗng, không phải unset; ứng dụng phân biệt hai trạng thái. **Thử:** kiểm tra presence và length với sentinel/diagnostic được phép. **Kết luận:** “Biến không hiển thị chữ” chưa đủ để kết luận chưa export.

## 36. Bài thực hành có đáp án

**Phạm vi:** Bài tập chủ yếu yêu cầu dự đoán và giải thích. Những đoạn code dùng biến thử không bí mật trong shell/terminal sandbox. Không thay PATH toàn máy, chạy `setx`, sửa `sudoers`/`sshd_config` hay restart service production.

### Bài A — Gán biến trong Bash

```bash
unset SCOPE_PROBE
SCOPE_PROBE='hello'
printf '%s\n' "$SCOPE_PROBE"
```

**Đáp án:** Shell in `hello`. Chưa chứng minh external child nhận biến vì chưa export.

### Bài B — Child không thấy biến

```bash
unset SCOPE_PROBE
SCOPE_PROBE='x'
sh -c 'printf "%s\n" "${SCOPE_PROBE-<unset>}"'
```

**Đáp án:** Child thường in `<unset>` do biến chỉ nằm trong Bash shell mà chưa export.

### Bài C — Export trước khi tạo child

```bash
unset SCOPE_PROBE
export SCOPE_PROBE='x'
sh -c 'printf "%s\n" "$SCOPE_PROBE"'
```

**Đáp án:** Child in `x` nếu launcher không lọc biến.

### Bài D — Unset khác rỗng

```bash
unset SCOPE_PROBE
printf '<%s>\n' "${SCOPE_PROBE+x}"
SCOPE_PROBE=''
printf '<%s>\n' "${SCOPE_PROBE+x}"
```

**Đáp án:** Dòng đầu `<>`, dòng sau `<x>`; presence expansion phân biệt unset với set rỗng.

### Bài E — `export -n`

```bash
export SCOPE_PROBE='x'
export -n SCOPE_PROBE
printf '%s\n' "$SCOPE_PROBE"
sh -c 'printf "%s\n" "${SCOPE_PROBE-<unset>}"'
```

**Đáp án:** Bash cha vẫn thấy `x`, child thường in `<unset>`; `export -n` bỏ export attribute.

### Bài F — Assignment cho external command

```bash
unset SCOPE_PROBE
SCOPE_PROBE=one sh -c 'printf "%s\n" "$SCOPE_PROBE"'
printf '%s\n' "${SCOPE_PROBE-<unset>}"
```

**Đáp án:** Child in `one`; parent in `<unset>`, theo quy tắc assignment cho external command.

### Bài G — Chạy setup script trong child

Script có `export SCOPE_PROBE=report`. Caller chạy `bash script.sh` rồi vẫn không có biến.

**Đáp án:** Script chạy trong process con; export không trả state ngược. Nếu muốn sửa current shell thì script được review có thể được source, hoặc dùng giao thức dữ liệu tường minh.

### Bài H — Source file từ mạng?

**Đáp án:** Không nên source file không tin cậy; đó là thực thi code trong current shell.

### Bài I — `./script.sh` khác `. ./script.sh`?

**Đáp án:** Execute script thường tạo process riêng; dot command chạy trong current shell theo shell semantics.

### Bài J — Bash function không `local`

```bash
unset SCOPE_PROBE
set_probe() { SCOPE_PROBE='function-value'; }
set_probe
printf '%s\n' "$SCOPE_PROBE"
```

**Đáp án:** Bash thường in `function-value`; function không phải process con chỉ vì được gọi.

### Bài K — Bash function có `local`

```bash
unset SCOPE_PROBE
set_probe() { local SCOPE_PROBE='local-value'; }
set_probe
printf '%s\n' "${SCOPE_PROBE-<unset>}"
```

**Đáp án:** In `<unset>`; local binding kết thúc khi function return.

### Bài L — Export local variable trong function

**Đáp án:** Child được tạo **khi hàm đang chạy** có thể nhận biến local đã export, nhưng biến không mặc nhiên còn trong caller sau khi hàm return.

### Bài M — Subshell trong Bash

```bash
SCOPE_PROBE='outside'
( SCOPE_PROBE='inside'; printf '%s\n' "$SCOPE_PROBE" )
printf '%s\n' "$SCOPE_PROBE"
```

**Đáp án:** In `inside` rồi `outside`; subshell không cập nhật parent.

### Bài N — Group dùng dấu ngoặc nhọn

```bash
SCOPE_PROBE='outside'
{ SCOPE_PROBE='inside'; }
printf '%s\n' "$SCOPE_PROBE"
```

**Đáp án:** In `inside`; brace group chạy trong current shell.

### Bài O — Command substitution

```bash
SCOPE_PROBE=outer
result=$(SCOPE_PROBE=inner; printf '%s' "$SCOPE_PROBE")
printf '%s / %s\n' "$result" "$SCOPE_PROBE"
```

**Đáp án:** `inner / outer`; stdout được nhận ở caller, variable state bên trong substitution không quay lại.

### Bài P — Trailing newline trong substitution

**Đáp án:** POSIX-like command substitution có thể loại bỏ trailing newlines; không dùng nó để giữ nguyên mọi byte của output.

### Bài Q — Count trong pipeline

```bash
n=0
printf '%s\n' a b | while read -r line; do n=$((n + 1)); done
printf '%s\n' "$n"
```

**Đáp án:** Trong Bash thông thường khi loop chạy ở subshell, caller có thể in `0`; không khẳng định vậy ở mọi shell/lastpipe setting.

### Bài R — Count với file redirection

```bash
n=0
while read -r line; do n=$((n + 1)); done < ./input.txt
```

**Đáp án:** Nếu file tồn tại/đọc được, vòng lặp chạy trong enclosing shell theo cách viết thường gặp; biến `n` được giữ. Còn phải xử lý dòng cuối thiếu newline theo yêu cầu dữ liệu.

### Bài S — Export Bash array sang POSIX sh

**Đáp án:** Child POSIX sh không tự nhận Bash array structure; truyền arguments hoặc serialize với định dạng rõ.

### Bài T — Alias được export?

**Đáp án:** Không mặc định. Alias thuộc shell parsing state, không phải environment entry chung cho mọi child.

### Bài U — PowerShell `$var` và `$env:var`

```powershell
$SCOPE_PROBE = 'regular'
$env:SCOPE_PROBE = 'environment'
Write-Output "$SCOPE_PROBE / $env:SCOPE_PROBE"
```

**Đáp án:** In `regular / environment`; đây là hai namespaces khác nhau.

### Bài V — PowerShell `$global:` có sửa native child environment?

**Đáp án:** Không. `$global:SCOPE_PROBE` là PowerShell scope variable, không tự tạo environment entry; child native cần `$env:SCOPE_PROBE` hoặc launcher env rõ.

### Bài W — PowerShell function gán biến nhưng caller không đổi

**Đáp án:** Function scope riêng; nên return value để caller gán, hoặc dùng `$script:`/`$global:` có chủ đích khi thiết kế yêu cầu shared state.

### Bài X — PowerShell dot-source khác call operator

**Đáp án:** `. ./script.ps1` dot-source trong caller scope, còn `& ./script.ps1` gọi như script command theo invocation rules. Chỉ dot-source script được review.

### Bài Y — PowerShell `$env:NAME` và process mới

**Đáp án:** Child mới thường kế thừa environment nếu launcher không lọc; tab/process không phải child của session đó không tự đồng bộ.

### Bài Z — `SetEnvironmentVariable(..., 'User')` sửa process hiện tại?

**Đáp án:** Không. Trên Windows, User setting được lưu theo OS mechanism; process mới có thể còn nhận giá trị cũ từ launcher chưa cập nhật.

### Bài AA — Windows PowerShell 5.1 có `pwsh` mặc định?

**Đáp án:** Không. `powershell.exe` khác `pwsh.exe`; chỉ dùng `pwsh` khi đã cài và xác minh path/version.

### Bài AB — `Start-Process -Environment` có ở mọi PowerShell?

**Đáp án:** Không. Parameters khác nhau theo version; kiểm tra help và dùng API tương thích.

### Bài AC — CMD `set` và `setx`

**Đáp án:** `set` sửa current CMD environment; `setx` lưu persistent settings theo scope được hỗ trợ nhưng không sửa process hiện tại.

### Bài AD — Child `cmd /C` sửa environment của caller?

**Đáp án:** Không. Child có environment riêng, không gửi state modifications ngược về CMD parent.

### Bài AE — CMD `SETLOCAL`

**Đáp án:** Giới hạn environment modifications trong một batch scope; `ENDLOCAL` khôi phục binding trước đó theo CMD rules. Không phải security sandbox.

### Bài AF — CMD in giá trị cũ trong block

```bat
set "SCOPE_PROBE=a"
(
  set "SCOPE_PROBE=b"
  echo %SCOPE_PROBE%
)
```

**Đáp án:** `%SCOPE_PROBE%` có thể expand sớm lúc parse block. Dùng delayed expansion `!SCOPE_PROBE!` khi hiểu rủi ro với ký tự `!` trong data.

### Bài AG — Export local có đủ cho SSH remote?

**Đáp án:** Không. OpenSSH client cần yêu cầu env forwarding và server cần cho phép tên theo `AcceptEnv`; remote startup cũng có thể override.

### Bài AH — `sudo -E` để giữ đủ biến có phải mặc định an toàn?

**Đáp án:** Không. Nó có thể mang PATH/loader/import paths chưa tin cậy qua privilege boundary; phải tuân sudo policy và chỉ cấp biến cần thiết.

### Bài AI — `export` trong terminal có sửa cron job?

**Đáp án:** Không; cron daemon thường tạo jobs từ environment riêng. Biến cần được cấu hình tại job launcher.

### Bài AJ — `APP_MODE=x systemctl start app.service` truyền APP_MODE vào service?

**Đáp án:** Không được giả định. Biến tạm chủ yếu cấp cho `systemctl` process; service nhận environment từ manager/unit/config của nó.

### Bài AK — Container có tự nhận biến host?

**Đáp án:** Không. Container runtime, image và entrypoint quyết định environment; injection options như `docker run -e` là cơ chế riêng.

### Bài AL — CI step 1 export rồi step 2 unset?

**Đáp án:** Hai steps thường là các shells/processes khác nhau. Dùng job-level environment hoặc outputs/step-env mechanism do CI platform hỗ trợ.

### Bài AM — `env` dump có phải cách debug an toàn mọi biến?

**Đáp án:** Không trong job có secrets. Dùng presence/sentinel checks và kênh điều tra theo quyền.

### Bài AN — Child nhận biến nhưng application vẫn báo thiếu

**Đáp án:** Có thể app đọc tên khác, config precedence override, wrapper lọc, value rỗng/không hợp lệ, hoặc process được đo không phải app thật. Kiểm chứng tại consumer cùng output nghiệp vụ.

## 37. Câu hỏi tự kiểm tra

1. **Biến shell và environment variable giống nhau hoàn toàn không?** Không; shell có thể giữ biến chưa export.
2. **`export` có làm biến xuất hiện trong terminal khác không?** Không tự động.
3. **`export` có cập nhật process đang chạy không?** Không theo cơ chế kế thừa thông thường.
4. **Quá trình truyền environment chủ yếu diễn ra khi nào?** Khi process mới được tạo và launcher cấp environment.
5. **Child có thể sửa environment của parent trực tiếp bằng `export` không?** Không.
6. **Biến unset khác biến set rỗng thế nào?** Một bên không có entry/binding, bên kia có nhưng value rỗng.
7. **Bash `${NAME+x}` kiểm tra điều gì?** Biến đã set hay chưa.
8. **`${NAME:-fallback}` dùng fallback khi nào?** Khi biến unset hoặc rỗng.
9. **`echo "$NAME"` trong shell chứng minh child nhận biến không?** Không.
10. **Nên kiểm tra export ở đâu?** Trong child process cùng kiểu launcher sẽ dùng, bằng sentinel không bí mật.
11. **`export -n NAME` của Bash làm gì?** Bỏ export attribute, không nhất thiết xóa value.
12. **`NAME=value external-command` có luôn sửa parent shell không?** Không.
13. **`source script.sh` khác `bash script.sh` ở đâu?** Source chạy trong current shell, Bash script thường chạy trong child process.
14. **`./script.sh` có đồng nghĩa `. ./script.sh` không?** Không.
15. **`source` có an toàn với file chưa tin cậy không?** Không, đó là thực thi code.
16. **Một function Bash có tạo child process chỉ vì được gọi không?** Không phải mặc định.
17. **`local` trong Bash function làm gì?** Tạo binding local theo scope/lifetime của function.
18. **`local` có phải POSIX sh chuẩn không?** Không.
19. **Export local variable trong function có thể tới child nào?** Các child được tạo khi binding/export active.
20. **Bash có dynamic scoping đối với function locals không?** Có, theo semantics Bash.
21. **`( ... )` trong shell làm gì?** Tạo subshell environment.
22. **`{ ...; }` khác `( ... )` thế nào?** Brace group thường chạy trong current shell.
23. **`$(...)` trả lại shell variable state không?** Không, chủ yếu trả stdout text.
24. **Command substitution có giữ mọi trailing newline không?** Không.
25. **`while read` trong pipeline có thể mất biến vì sao?** Loop có thể chạy ở subshell.
26. **Có nên khẳng định pipeline loop luôn chạy subshell trên mọi shell?** Không.
27. **Bash process substitution `<(...)` có thuộc POSIX sh không?** Không.
28. **Một Bash array có tự thành environment entry cho POSIX sh không?** Không.
29. **Alias có được export như biến environment thông thường không?** Không.
30. **`exec command` có cập nhật environment của parent không?** Không.
31. **`$var` trong PowerShell có là `$env:var` không?** Không.
32. **`$global:var` có tạo environment entry cho native child không?** Không.
33. **PowerShell function mặc định có thể tạo scope mới không?** Có.
34. **`$script:var` được dùng để làm gì?** Tham chiếu binding trong script scope theo PowerShell rules.
35. **PowerShell dot-sourcing có chạy script ở caller scope không?** Có.
36. **`& ./script.ps1` có giống dot-source không?** Không.
37. **Child `pwsh` sửa `$env:var` có tác động tới parent `pwsh` không?** Không tự động.
38. **PowerShell `Start-Job` và `Start-ThreadJob` có semantics giống nhau không?** Không nhất thiết.
39. **Windows User/Machine settings có cập nhật mọi process đang chạy không?** Không.
40. **`$env:PATH` trong tab PowerShell có sửa Machine PATH không?** Không.
41. **PowerShell `-NoProfile` có nạp profile scripts thông thường không?** Không.
42. **Windows PowerShell 5.1 và PowerShell 7 luôn có cùng parameters không?** Không.
43. **CMD `set` dùng cho scope nào?** Current CMD process environment.
44. **CMD `setx` có sửa current CMD environment ngay không?** Không.
45. **`SETLOCAL` và `ENDLOCAL` trong CMD dùng để làm gì?** Giới hạn/hoàn nguyên batch environment scope.
46. **Vì sao `%VAR%` trong CMD block in giá trị cũ?** Percent expansion có thể xảy ra lúc parse block.
47. **`!VAR!` có rủi ro gì?** Dữ liệu chứa `!` có thể bị biến đổi trong delayed expansion mode.
48. **Export ở local có đủ cho SSH remote không?** Không; client/server env forwarding policies còn liên quan.
49. **`sudo` có thể lọc environment không?** Có, theo sudoers/policy.
50. **Cron có tự nhận export của một terminal không?** Không nên giả định.
51. **`systemctl start` có truyền toàn bộ environment của caller vào service không?** Không mặc định.
52. **Container có tự nhận mọi biến host không?** Không.
53. **CI steps có luôn là một shell liên tục không?** Không, tùy platform.
54. **Vì sao không in `env` toàn bộ khi debug?** Có thể lộ tokens/credentials/internal configuration.
55. **Khi nào nói đã chữa đúng lỗi scope?** Khi biến đúng ở process tiêu thụ và application đạt hậu điều kiện, không chỉ echo trong terminal.

## 38. Checklist chẩn đoán biến chưa export hoặc thay đổi sai phạm vi

### 38.1. Xác định đúng process và nguồn dữ liệu

- [ ] Đã biết chính xác process/application nào báo thiếu biến?
- [ ] Đã xác định OS, shell, interpreter và launcher thật?
- [ ] Đã biết job chạy interactive, non-interactive, login hay service?
- [ ] Đã xác định identity/UID/Windows token của process đích?
- [ ] Đã xác định process cha thực sự tạo child?
- [ ] Đã biết biến được đặt trong shell, config, CI, container hay service manager?
- [ ] Đã ghi rõ biến cần thiết là string, enum, path, credential hay flag?
- [ ] Đã kiểm tra tên biến đúng chính tả/case theo OS/runtime?
- [ ] Đã kiểm tra cùng tên biến có được set ở nhiều nguồn không?
- [ ] Đã biết process được khởi chạy **trước hay sau** lúc thay giá trị?
- [ ] Đã kiểm tra cwd/HOME/PATH khi chúng ảnh hưởng việc ứng dụng đọc config?
- [ ] Không lấy terminal của developer làm chứng cứ duy nhất cho service/CI?

### 38.2. Bash/POSIX shell: trạng thái và export

- [ ] Đã phân biệt unset với biến set có chuỗi rỗng?
- [ ] Đã dùng `${NAME+x}` để kiểm tra shell presence khi phù hợp?
- [ ] Đã xác minh biến có export attribute nếu cần cho child?
- [ ] Đã kiểm tra bằng một child process thật với sentinel không bí mật?
- [ ] Đã tránh in toàn `env`/`set` lên logs?
- [ ] Đã xem giá trị có bị thay bởi assignment khác trước khi launch child?
- [ ] Đã xem `NAME=value command` có chỉ áp cho một command không?
- [ ] Đã kiểm tra `export -n` hoặc `unset` có xóa/đổi trạng thái không?
- [ ] Đã hiểu biến readonly không phải immutable environment toàn hệ?
- [ ] Đã phân biệt shell builtin, external command và special builtin khi cần?
- [ ] Đã xác định interpreter của script là `sh`, Bash hay shell khác?
- [ ] Không dùng Bash-specific `local`/arrays/process substitution với POSIX `sh`?

### 38.3. Function, script, subshell và pipeline

- [ ] Đã phân biệt execute `bash script.sh` với `source script.sh`?
- [ ] Không source file chưa được review chỉ để thay scope?
- [ ] Đã kiểm tra function có khai báo `local` hoặc `declare` không?
- [ ] Đã hiểu local binding lifetime và dynamic scoping của Bash?
- [ ] Đã kiểm tra code nằm trong `( ... )` subshell không?
- [ ] Đã phân biệt `{ ...; }` command group với subshell?
- [ ] Đã xem command substitution `$(...)` có chỉ trả stdout không?
- [ ] Đã kiểm tra trailing newline/serialization khi dùng substitution?
- [ ] Đã xem `producer | while read ...` có chạy loop trong subshell không?
- [ ] Không áp kết luận Bash pipeline scope cho mọi shell/version mù quáng?
- [ ] Đã dùng input redirection/process substitution phù hợp khi cần giữ biến?
- [ ] Đã phân biệt shell alias/function/array với environment entries?
- [ ] Không dùng export trong child để kỳ vọng sửa shell cha?
- [ ] Đã ghi nhận exit status riêng khi child có thể thất bại?

### 38.4. PowerShell và Windows

- [ ] Đã phân biệt `$var` với `$env:var`?
- [ ] Đã kiểm tra `$local:`, `$script:`, `$global:` của PowerShell?
- [ ] Đã phân biệt dot-sourcing với gọi script bằng `&`?
- [ ] Đã biết child `pwsh`/`powershell.exe` là process khác?
- [ ] Đã kiểm tra PowerShell edition/version và command availability?
- [ ] Đã xem `-NoProfile` có làm profile không được đọc?
- [ ] Đã biết User/Machine environment settings khác process environment?
- [ ] Đã kiểm tra terminal/IDE launcher có đang giữ environment cũ?
- [ ] Đã phân biệt `Start-Process` và native invocation khi cần?
- [ ] Không dùng `Start-Process -Environment` trên PowerShell version không hỗ trợ?
- [ ] Đã phân biệt CMD `set` với `setx`?
- [ ] Đã kiểm tra `SETLOCAL`/`ENDLOCAL` trong batch file?
- [ ] Đã xem `%VAR%` bị expand trước execution trong parenthesized block?
- [ ] Đã dùng delayed expansion chỉ khi hiểu rủi ro ký tự `!`?
- [ ] Đã xác minh child `cmd /C` không tự gửi thay đổi về caller?
- [ ] Không sửa Windows Machine PATH chỉ để debug một biến thử?

### 38.5. Môi trường từ launcher, service, network

- [ ] Nếu SSH, đã xem client `SendEnv`/`SetEnv` và server `AcceptEnv`?
- [ ] Đã biết env forwarding khác gán biến trực tiếp trong remote command?
- [ ] Không mở whitelist `AcceptEnv *` chỉ để sửa một tên biến?
- [ ] Nếu `sudo`, đã xem env_reset/env_keep/secure_path và quyền đích?
- [ ] Không dùng `sudo -E` bừa để vượt giới hạn environment?
- [ ] Nếu cron, đã đặt biến trong đúng job/launcher chứ không chỉ terminal?
- [ ] Đã xem cron `SHELL`, interpreter shebang, HOME, PATH và cwd?
- [ ] Nếu systemd, đã xem `Environment=`/`EnvironmentFile=`/manager settings?
- [ ] Đã xác minh process service không tự nhận env từ `systemctl` caller?
- [ ] Không restart/reload production service chỉ để thử biến?
- [ ] Nếu Docker/Compose, đã phân biệt host interpolation với container env?
- [ ] Nếu Kubernetes, đã hiểu env lifecycle và rollout policy?
- [ ] Nếu CI, đã phân biệt step scope, job scope và cross-job outputs?
- [ ] Đã tách untrusted PR code khỏi environment chứa deploy secrets?
- [ ] Nếu IDE/Jupyter, đã xác định kernel/debuggee/terminal process thật?
- [ ] Đã đo trong **application process**, không chỉ một shell cùng host?

### 38.6. Bảo mật, xác minh và hoàn tất

- [ ] Biến thử/sentinel hoàn toàn không nhạy cảm?
- [ ] Không in token, password, toàn environment hoặc process dumps công khai?
- [ ] Đã tránh `eval`/`Invoke-Expression` với tên/value từ untrusted input?
- [ ] Đã phân biệt presence, export, inheritance và consumer validation?
- [ ] Đã biết environment entry có thể đến từ nhiều nguồn theo precedence?
- [ ] Đã sửa đúng nơi sở hữu cấu hình, không đồng thời nhiều lớp?
- [ ] Đã xác minh status và stderr khi child không thấy biến?
- [ ] Đã kiểm tra value rỗng, không hợp lệ hoặc sai encoding?
- [ ] Đã xác minh đúng executable/module/version ở app process nếu liên quan?
- [ ] Đã có test tương ứng cho Windows PowerShell 5.1/PowerShell 7 nếu cần?
- [ ] Đã thử process mới sau khi thay process-level settings?
- [ ] Đã kiểm tra persistent settings có hiệu lực qua đúng launcher không?
- [ ] Đã xác minh kết quả nghiệp vụ, không chỉ `echo` một biến?
- [ ] Đã ghi lại nguyên nhân gốc: export, scope, timing hay launcher policy?
- [ ] Đã có cách rollback khi biến ảnh hưởng PATH/production configuration?
- [ ] Đã không thay đổi quyền hệ thống vượt phạm vi chỉ để chẩn đoán?

**Ghi nhớ:** Đừng hỏi đơn giản “biến đã được đặt chưa?” mà hãy hỏi **“biến được đặt ở đâu, có export không, child nào được tạo sau đó, process nào đã thay đổi nó, và application cuối cùng có thực sự dùng nó không?”** Trong Bash, biến shell-only khác biến exported; `source` khác execute; `local`, subshell, pipeline và `$(...)` có scope riêng. Trong PowerShell, `$var` khác `$env:var` và User/Machine settings không đồng bộ với mọi process. Trong CMD, `set` khác `setx`, `SETLOCAL` giới hạn scope và `%VAR%` có thể bị expand quá sớm. SSH, `sudo`, cron, systemd, container và CI lại tạo thêm những **ranh giới environment**. Chẩn đoán đáng tin bắt đầu bằng sentinel không bí mật, đo đúng process và kết thúc bằng việc xác minh **giá trị, mã thoát và hậu điều kiện nghiệp vụ** — không phải bằng một lệnh `echo` trong terminal khác.
