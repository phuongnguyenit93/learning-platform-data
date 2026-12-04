# Thứ tự chuyển hướng và sao chép descriptor

## 1. Vì sao đổi vị trí hai dấu chuyển hướng lại đổi kết quả?

Xét hai lệnh Bash có cùng chương trình đích:

```bash
command > combined.log 2>&1
command 2>&1 > stdout.log
```

Cả hai đều chứa `>` và `2>&1`, nhưng **không tương đương**. Lệnh thứ nhất đưa cả stdout và stderr vào `combined.log`. Lệnh thứ hai đưa stdout vào `stdout.log`, còn stderr vẫn hướng tới nơi **stdout đang trỏ lúc `2>&1` được áp dụng** — thông thường là terminal, nhưng cũng có thể là pipe hoặc file đã được chương trình cha thiết lập.

Đây không phải lỗi quoting. Nó xuất phát từ quy tắc Bash xử lý các **phép chuyển hướng từ trái sang phải** và `2>&1` **sao chép đích descriptor tại thời điểm xử lý**, chứ không tạo một đường liên kết sẽ tự động đi theo mọi thay đổi sau này.

Bài thuộc chương **Luồng và chuyển hướng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong hành trình làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, script, tiến trình và Bash/PowerShell, hiểu cơ chế này giúp tạo log đúng, không để mất lỗi và kiểm tra chính xác tác dụng của từng lệnh.

Sau bài học, bạn có thể:

- Phân biệt descriptor `0` (stdin), `1` (stdout), `2` (stderr) với nội dung dữ liệu đi qua chúng.
- Đọc đúng cú pháp `>file`, `2>file`, `2>&1`, `1>&2`, `3>file`, `<&`, `>&-` và dạng nối thêm.
- Dự đoán kết quả từ **thứ tự chuyển hướng** khi phối hợp file, pipe, lệnh và nhóm lệnh.
- Giải thích việc sao chép descriptor khác với mở lại cùng một file hoặc “ghép hai luồng” trên PowerShell.
- Sử dụng descriptor phụ để lưu và khôi phục stdout/stderr khi cần, không làm thay đổi terminal ngoài ý muốn.
- Viết ví dụ thu log, xác minh mã thoát và tách dữ liệu chuẩn khỏi thông báo lỗi.
- Nhận diện giới hạn khác nhau giữa Bash/POSIX shell, PowerShell và `cmd.exe`.

## 2. Bắt đầu bằng mô hình stdin, stdout, stderr

Mỗi tiến trình kiểu Unix thường có ba **file descriptor** tiêu chuẩn được kế thừa hoặc cấu hình trước khi chương trình chạy:

| FD | Tên | Mục đích thường gặp | Nếu không chuyển hướng trong terminal |
|---|---|---|---|
| `0` | Standard input, stdin | Dữ liệu đầu vào | Nhận dữ liệu từ terminal hoặc nguồn do tiến trình cha cấp |
| `1` | Standard output, stdout | Kết quả chính | Hiển thị lên terminal hoặc được tiến trình cha thu |
| `2` | Standard error, stderr | Thông báo lỗi/chẩn đoán | Hiển thị lên terminal hoặc được tiến trình cha thu |

Một **descriptor** là một số nguyên tham chiếu đến đối tượng I/O được tiến trình mở, không phải tên file hay bản thân nội dung dữ liệu. Đích có thể là terminal, file, pipe, socket hoặc thiết bị khác.

```mermaid
flowchart LR
    I["stdin (FD 0)"] --> P["Tiến trình command"]
    P --> O["stdout (FD 1)"]
    P --> E["stderr (FD 2)"]
    O --> T["Terminal / file / pipe"]
    E --> U["Terminal / file / pipe"]
```

Khi người dùng nhập `command` vào Bash, shell chuẩn bị các descriptor cho chương trình theo thứ tự đã được yêu cầu. Đích ban đầu của FD 1 và FD 2 trong **terminal tương tác** thường cùng là terminal, nhưng trong CI, container hoặc shell cha đã redirect, chúng có thể là hai nơi khác nhau.

Không nên đồng nhất “stdout = terminal” hay “stderr = file lỗi”. Đây chỉ là **quy ước sử dụng luồng**; nơi nhận dữ liệu do cấu hình descriptor quyết định.

## 3. Cú pháp chuyển hướng Bash cần đọc như một sơ đồ

| Cú pháp | Tác dụng trong Bash | Ghi chú |
|---|---|---|
| `command > file` | Mở `file` để ghi, gắn vào FD 1 | Thường tạo mới hoặc làm rỗng file hiện hữu |
| `command 1> file` | Tương đương `> file` | Viết tường minh FD 1 |
| `command >> file` | Mở file để ghi nối thêm từ FD 1 | Không thay thế toàn bộ nội dung |
| `command 2> file` | Chuyển FD 2 tới file | Chỉ stderr |
| `command 2>> file` | Nối thêm stderr vào file | Không đưa stdout vào |
| `command < file` | Mở file để đọc vào FD 0 | Cũng có thể viết `0< file` |
| `command 2>&1` | Sao chép đích FD 1 hiện tại sang FD 2 | **Không** có file tên `1` |
| `command 1>&2` | Sao chép đích FD 2 hiện tại sang FD 1 | Hữu ích để in diagnostics |
| `command 3> file` | Mở file và gắn vào FD 3 | Dùng descriptor phụ |
| `command 3>&1` | Sao chép FD 1 hiện tại sang FD 3 | Lưu một bản tham chiếu đầu ra |
| `command 0<&3` | Sao chép FD 3 vào FD 0 để đọc | FD 3 phải phù hợp với thao tác đọc |
| `command 3>&-` | Đóng FD 3 | Có thể khiến I/O qua FD 3 thất bại |
| `command &> file` | Bash: chuyển cả stdout/stderr vào file | Cú pháp mở rộng riêng của Bash |
| `command &>> file` | Bash: nối thêm cả stdout/stderr vào file | Không phải cú pháp chung cho mọi shell |

Lưu ý khoảng trắng khi gõ. Với Bash, `2>file` là redirect FD 2; nếu viết `2 > file`, số `2` có thể trở thành **một đối số dữ liệu**, còn `> file` chỉ áp dụng FD 1.

```bash
printf 'ERROR\n' >&2
```

Ở đây `>&2` sau `printf` là cách chuyển **stdout của lệnh `printf`** tới đích của stderr. Nó không thay đổi phân loại thông điệp trong bản thân lệnh; chỉ thay đổi nơi byte được ghi tới.

### Dấu `&` không có một ý nghĩa duy nhất

- `2>&1`: toán tử redirect sao chép descriptor số 1 vào số 2.
- `2>file`: redirect lỗi tới một file.
- `&>file`: Bash mở rộng cú pháp để redirect cả stdout và stderr.
- `command &`: chạy bất đồng bộ ở phía sau.

Các cú pháp trông tương tự nhưng phải đọc theo **vị trí và ngữ cảnh**.

## 4. Quy tắc vàng: Bash xử lý chuyển hướng từ trái sang phải

Giả sử trước khi chạy lệnh, FD 1 và FD 2 đều trỏ tới terminal.

### Trường hợp A: `command >out.log 2>&1`

| Bước | Thao tác | FD 1 sau bước đó | FD 2 sau bước đó |
|---|---|---|---|
| 0 | Ban đầu | Terminal | Terminal |
| 1 | `>out.log` | File `out.log` | Terminal |
| 2 | `2>&1` | File `out.log` | **Cùng đích đang được FD 1 tham chiếu** |

**Kết quả:** cả dữ liệu stdout và stderr vào `out.log`.

### Trường hợp B: `command 2>&1 >out.log`

| Bước | Thao tác | FD 1 sau bước đó | FD 2 sau bước đó |
|---|---|---|---|
| 0 | Ban đầu | Terminal | Terminal |
| 1 | `2>&1` | Terminal | **Bản sao của FD 1 đang trỏ terminal** |
| 2 | `>out.log` | File `out.log` | Vẫn trỏ terminal từ bước 1 |

**Kết quả:** stdout vào `out.log`, còn stderr trỏ tới đích stdout ban đầu. Thứ tự hai thao tác quyết định sơ đồ I/O cuối cùng.

```mermaid
flowchart TD
    A["Ban đầu: FD1 → terminal; FD2 → terminal"]
    A --> B["Lệnh A: >out.log"]
    B --> C["FD1 → file; FD2 → terminal"]
    C --> D["Sau 2>&1: FD1 → file; FD2 → file"]
    A --> E["Lệnh B: 2>&1"]
    E --> F["FD1 → terminal; FD2 → terminal (bản sao)"]
    F --> G["Sau >out.log: FD1 → file; FD2 → terminal"]
```

**Không nên nói `2>&1` “làm stderr luôn đi theo stdout”.** Khi FD 1 được chuyển tới nơi khác về sau, FD 2 **không tự động cập nhật** theo.

### Khi stdout ban đầu không phải terminal

Nếu lệnh đang ở trong pipeline, stdout ban đầu có thể là **đầu ghi của pipe**. Khi đó `command 2>&1 >out.log` có thể đưa stderr vào pipe còn stdout vào file. Quy tắc trái-sang-phải không đổi; **đích ban đầu thay đổi**.

## 5. Thực hành Bash: nhìn thấy hai trường hợp bằng một hàm

Đặt hai loại thông báo vào đúng luồng:

```bash
emit() {
  printf 'OUT: ket qua\n'
  printf 'ERR: canh bao\n' >&2
}
```

Dùng thư mục tạm riêng để tránh ghi đè file có sẵn:

```bash
lab_dir="$(mktemp -d)" || exit 1
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"

# Trường hợp A: cả hai luồng vào cùng một file.
emit > "$lab_dir/combined.log" 2>&1

# Trường hợp B: stdout vào file; stderr tới đích stdout ban đầu.
emit 2>&1 > "$lab_dir/only-stdout.log"

printf '%s\n' '--- combined.log ---'
cat -- "$lab_dir/combined.log"
printf '%s\n' '--- only-stdout.log ---'
cat -- "$lab_dir/only-stdout.log"

unset -f emit

# Sau khi xem đúng hai file trong thư mục mới tạo, có thể dọn có chủ đích:
# rm -- "$lab_dir/combined.log" "$lab_dir/only-stdout.log"
# rmdir -- "$lab_dir"
```

**Kỳ vọng:** `combined.log` có cả `OUT` và `ERR`; `only-stdout.log` chỉ có `OUT`. Trong terminal tương tác thông thường, dòng `ERR` của trường hợp B xuất hiện tại terminal. Nếu đang chạy trong CI hoặc môi trường có redirect sẵn, dòng ấy sẽ tới **đích stdout gốc** của tiến trình, không nhất thiết tới màn hình.

Dấu nháy quanh đường dẫn giúp giữ nguyên một đối số nếu thư mục tạm chứa ký tự đặc biệt. Các lệnh dọn được để bình luận nhằm cho phép người học kiểm tra file trước khi xóa.

## 6. Sao chép descriptor khác với ghi vào một file cùng tên

Khi Bash xử lý:

```bash
command > "$logfile" 2>&1
```

Nó mở file và gắn file đó vào FD 1, rồi **sao chép FD 1 sang FD 2**. Trong mô hình Unix, các descriptor được sao chép như vậy có thể tham chiếu tới cùng một **open file description**, qua đó chia sẻ một số trạng thái như vị trí đọc/ghi và cờ trạng thái của file.

Điều đó khác với việc **mở file hai lần**:

```bash
# Không nên dùng để gộp hai luồng vào cùng một file:
command 1> "$logfile" 2> "$logfile"
```

Lệnh trên có thể tạo **hai lần mở riêng biệt**, mỗi lần có trạng thái vị trí file riêng, dẫn tới dữ liệu bị ghi đè hoặc kết quả khó dự đoán khi stdout và stderr cùng ghi vào đó. Nếu muốn log kết hợp, ưu tiên:

```bash
command > "$logfile" 2>&1
```

Đừng coi việc hai luồng cùng trỏ tới một file là bảo đảm chúng sẽ xuất hiện **theo đúng thứ tự câu lệnh trong mã nguồn**. Stdout của ứng dụng có thể được buffer khác stderr; nhiều tiến trình có thể ghi đồng thời; và mỗi thao tác ghi có kích thước, thời điểm riêng.

### `2>&1` không phải `2>1`

```bash
command 2>&1   # FD 2 sao chép từ FD 1
command 2>1    # FD 2 ghi vào một file thật tên "1"
```

Tên file `1` không liên quan tới file descriptor số 1 chỉ vì trùng ký tự. **Ký tự `&` là yếu tố phân biệt** phép sao chép FD với mở file.

## 7. Ba cách tạo log: tách riêng, gộp và nối thêm

| Mục đích | Cú pháp Bash | Điều nhận được |
|---|---|---|
| Chỉ thu stdout | `command >out.log` | stderr giữ đích ban đầu |
| Chỉ thu stderr | `command 2>err.log` | stdout giữ đích ban đầu |
| Tách hai file | `command >out.log 2>err.log` | Hai nội dung riêng |
| Gộp stdout/stderr | `command >all.log 2>&1` | Một file kết hợp |
| Gộp bằng Bash shorthand | `command &>all.log` | Tương tự gộp stdout/stderr |
| Gộp và nối thêm | `command >>all.log 2>&1` | Thêm vào cuối file |
| Chỉ nối stderr | `command 2>>err.log` | stdout không bị ảnh hưởng |

Ví dụ dùng với hàm `emit` của phần trước (cần định nghĩa lại hàm nếu đã `unset -f`):

```bash
emit() {
  printf 'data\n'
  printf 'diagnostic\n' >&2
}

emit > "$lab_dir/data.log" 2> "$lab_dir/diagnostic.log"
emit >> "$lab_dir/combined.log" 2>&1

unset -f emit
```

`>` thường truncate (làm rỗng) file đã tồn tại, còn `>>` là append. Nếu nhiều tiến trình ghi cùng một file, **append không tự bảo đảm toàn bộ thông điệp nhiều dòng của mỗi tiến trình sẽ không bị xen kẽ**.

Với Bash, `&>file` và `&>>file` là cú pháp mở rộng tiện dụng. Nếu cần script tương thích POSIX `sh`, dùng các phép redirect tường minh như `>file 2>&1` và `>>file 2>&1` thay vì phụ thuộc cú pháp Bash.

## 8. Pipe được nối trước các redirect riêng của lệnh

Khi dùng pipeline trong Bash:

```bash
producer | consumer
```

Shell kết nối stdout của `producer` với stdin của `consumer`, **sau đó** áp dụng các redirect do chính `producer` khai báo. Điều này dẫn tới ba kết quả khác nhau.

Để mỗi ví dụ có thể chạy độc lập, định nghĩa lại hàm `emit` ghi `OUT` vào stdout và `ERR` vào stderr:

```bash
emit() {
  printf 'OUT\n'
  printf 'ERR\n' >&2
}

# Trường hợp 1: cả hai vào pipe.
emit 2>&1 | sed 's/^/[PIPE] /'

# Trường hợp 2: cả hai vào file; pipe không nhận hai dòng ấy.
emit > "$lab_dir/combined.log" 2>&1 | sed 's/^/[PIPE] /'

# Trường hợp 3: stderr vào pipe, stdout vào file.
emit 2>&1 > "$lab_dir/stdout.log" | sed 's/^/[PIPE] /'

unset -f emit
```

Ở trường hợp 3, **FD 1 ban đầu của `emit` đã là đầu ghi pipe**. Bash áp dụng `2>&1` trước: FD 2 sao chép đầu ghi pipe. Sau đó `>stdout.log` đổi FD 1 sang file; FD 2 vẫn đi vào pipe.

| Lệnh | Dữ liệu vào pipe | Dữ liệu vào file |
|---|---|---|
| `emit 2>&1 \| sed ...` | OUT và ERR | Không có file do ví dụ tạo |
| `emit >combined.log 2>&1 \| sed ...` | Không có OUT/ERR của `emit` | OUT và ERR |
| `emit 2>&1 >stdout.log \| sed ...` | ERR | OUT |

Cú pháp `|&` trong Bash là lối viết ngắn để đưa cả stdout và stderr của lệnh bên trái vào pipe, gần với `2>&1 |`. Tuy nhiên, chuyển hướng stderr ngầm định của `|&` được Bash thực hiện **sau các chuyển hướng khác của lệnh**, nên phải thận trọng nếu đã có `>file` ở lệnh bên trái.

**Không nên dùng việc “không thấy gì trong pipe” để kết luận producer không chạy.** Nó có thể đã ghi toàn bộ nội dung vào một file khác do redirect.

## 9. `tee` ghi log đồng thời với việc hiển thị

Khi muốn vừa xem đầu ra vừa lưu log, một mẫu Bash thường gặp là:

```bash
emit() {
  printf 'OUT: one\n'
  printf 'ERR: two\n' >&2
}

emit 2>&1 | tee "$lab_dir/tee.log"
unset -f emit
```

`2>&1` làm stderr đi vào cùng pipe với stdout; `tee` đọc từ stdin, ghi lên stdout của nó và ghi vào file `tee.log`.

Nếu muốn **giữ riêng stderr để phục vụ hệ thống quan sát lỗi**, đừng gộp hai luồng vào `tee` một cách vô điều kiện. Có thể chọn redirect riêng hoặc dùng cơ chế thu log của trình chạy tác vụ.

Trong pipeline, lệnh `tee` có thể kết thúc thành công ngay cả khi producer thất bại. Điều này liên quan **mã thoát của pipeline**, không phải chỉ sơ đồ luồng; phần sau sẽ trình bày cách kiểm tra.

Đừng giả định thứ tự dòng từ stdout/stderr sau khi gộp sẽ luôn đúng thứ tự ứng dụng phát lệnh `printf`. Buffering và đồng thời có thể làm thứ tự hiển thị khác nhau.

## 10. Đổi hướng thông điệp trong script: `1>&2` và `>&2`

Khi script cần ghi kết quả cho chương trình kế tiếp xử lý, nên giữ stdout chỉ chứa **dữ liệu chính** và gửi thông báo chẩn đoán sang stderr:

```bash
make_report() {
  printf 'id,value\n'
  printf '1,42\n'
  printf 'INFO: report da tao\n' >&2
}

make_report > "$lab_dir/report.csv"
unset -f make_report
```

`report.csv` chỉ chứa các dòng CSV; thông báo `INFO` đi tới stderr ban đầu. Một chương trình đọc stdout có thể xử lý CSV mà không bị thông báo chen vào.

Có thể viết `printf 'message\n' 1>&2` thay cho `>&2`. Về bản chất, chỉ stdout của **lệnh `printf` đó** được sao chép tới đích stderr.

Với CLI thật, đừng mặc định mọi thông báo “thông tin” phải nằm trên stderr; nhiều công cụ có hợp đồng riêng. Điều cần ghi nhớ là **tránh trộn thông báo chẩn đoán vào luồng dữ liệu máy cần phân tích** nếu giao diện lệnh không yêu cầu như vậy.

## 11. Chuyển hướng stdin và sao chép descriptor để đọc

FD 0 cũng có thể chuyển hướng:

```bash
wc -l < "$lab_dir/report.csv"
```

Lệnh `wc` nhận dữ liệu từ file qua stdin. Không cần truyền tên file thành một đối số; vì vậy kết quả của chương trình có thể khác cách gọi `wc -l filename` ở phần nhãn tên file được in ra.

Descriptor khác cũng có thể được mở để đọc:

```bash
(
  exec 3< "$lab_dir/report.csv"
  IFS= read -r header <&3
  printf 'Header: <%s>\n' "$header"
  exec 3<&-
)
```

Các bước:

1. `exec 3<file` mở file để đọc và gắn vào FD 3 của shell trong subshell.
2. `read ... <&3` sao chép FD 3 vào stdin của lệnh `read`.
3. `exec 3<&-` đóng descriptor 3.

Đây là ví dụ về **sao chép descriptor để đọc**: cú pháp `<&` tương ứng với hướng input, còn `>&` thường dùng khi thao tác hướng output.

Không dùng cùng một FD cho nhiều vai trò mà không kiểm soát. Mở/đóng descriptor sai có thể làm lệnh sau mất đầu vào hoặc làm rò tài nguyên trong script dài.

## 12. Dùng FD phụ để lưu và khôi phục stdout/stderr

Trong Bash, `exec` không có tên chương trình phía sau có thể áp dụng redirect cho **chính shell hiện tại**. Nó mạnh nhưng dễ gây khó chịu: lệnh `exec >log` nhập trực tiếp vào terminal có thể khiến mọi output của terminal ấy biến mất vào file.

Vì vậy, bài thực hành sau dùng **subshell `(...)`** để giới hạn tác động:

```bash
(
  # Chụp lại đích stdout và stderr ban đầu vào FD 3, 4.
  exec 3>&1 4>&2

  # Từ đây, cả stdout và stderr đều vào file log.
  exec > "$lab_dir/session.log" 2>&1

  printf 'DONG DU LIEU\n'
  printf 'CANH BAO\n' >&2

  # Gửi một dòng tới stdout gốc, không đi qua session.log.
  printf 'Da ghi file session.log\n' >&3

  # Khôi phục stdout và stderr ban đầu.
  exec 1>&3 2>&4

  # Đóng những bản sao không còn cần thiết.
  exec 3>&- 4>&-

  printf 'Da khoi phuc stdout\n'
  printf 'Da khoi phuc stderr\n' >&2
)
```

Sơ đồ:

```text
Bắt đầu:    1 → stdout gốc       2 → stderr gốc
Lưu lại:    3 → stdout gốc       4 → stderr gốc
Redirect:   1 → session.log      2 → session.log
Khôi phục:  1 → bản sao từ 3     2 → bản sao từ 4
Dọn:        đóng 3 và 4
```

**Cảnh báo:** FD 3 và 4 chỉ là ví dụ; trong script lớn, chúng có thể đã được dùng. Bash có cú pháp cấp descriptor động như `exec {saved_fd}>&1` trên các phiên bản hỗ trợ để giảm nguy cơ trùng số; cần đóng chính xác descriptor đã cấp phát.

Nếu không cần duy trì thay đổi redirect qua nhiều lệnh, **chuyển hướng trên một nhóm lệnh** (`{ ...; } >file 2>&1`) hoặc chạy trong subshell thường dễ đọc và an toàn hơn sửa stdout của shell cha bằng `exec`.

## 13. Nhóm lệnh, subshell và phạm vi chuyển hướng

Bash cho phép chuyển hướng áp dụng lên **toàn bộ nhóm lệnh**:

```bash
{
  printf 'du lieu 1\n'
  printf 'du lieu 2\n'
  printf 'loi trong nhom\n' >&2
} > "$lab_dir/group.log" 2>&1
```

Cả ba dòng xuất hiện trong `group.log`. Sau khi nhóm hoàn thành, stdout/stderr của shell ngoài nhóm được khôi phục theo cơ chế redirect của nhóm.

Với subshell:

```bash
(
  printf 'subshell: du lieu\n'
  printf 'subshell: loi\n' >&2
) > "$lab_dir/subshell.log" 2>&1
```

Khác biệt chính ở **scope thực thi**: `{ ...; }` chạy trong ngữ cảnh shell hiện tại (trừ các tác động của pipeline/ngữ cảnh cụ thể), còn `(...)` tạo môi trường subshell. Nếu các lệnh còn gán biến hoặc đổi working directory, hậu quả khác nhau.

### Một redirection không phải một lệnh shell độc lập có hiệu lực mãi mãi

```bash
printf 'A\n' > "$lab_dir/a.log"
printf 'B\n'
```

`B` vẫn đi tới stdout hiện tại vì redirect của lệnh đầu chỉ áp dụng cho lệnh đó. Trái lại, `exec >file` trực tiếp trong shell hiện hành thay đổi bảng descriptor cho những lệnh sau, cho tới khi được khôi phục hoặc shell kết thúc.

## 14. Mở file, ghi đè, nối thêm và lỗi chuyển hướng

**Redirect có thể thất bại trước khi chương trình đích chạy.** Ví dụ, nếu đường dẫn đích nằm trong thư mục không tồn tại hoặc không có quyền ghi, Bash có thể báo lỗi mở file và không thực hiện chương trình dự kiến.

Với một file đã tồn tại:

```bash
printf 'first\n' > "$lab_dir/example.log"
printf 'second\n' > "$lab_dir/example.log"
```

Sau hai lệnh, file thông thường chỉ còn `second` vì `>` truncate trước khi ghi. Nếu muốn nối:

```bash
printf 'third\n' >> "$lab_dir/example.log"
```

File lúc này có `second` rồi `third`.

### `noclobber` không phải thay thế cho kiểm tra an toàn

Bash có tùy chọn `set -C` hoặc `set -o noclobber` để hạn chế ghi đè file hiện hữu bằng `>` trong một số tình huống. Tuy nhiên, hành vi với file đặc biệt, symlink, race và các trường hợp khác cần xem tài liệu và yêu cầu bảo mật; nó không phải cơ chế bảo vệ dữ liệu toàn diện.

`>|` là cú pháp override noclobber trong Bash; không dùng tùy tiện với đường dẫn do người dùng nhập. Trong bài thực hành, ưu tiên **thư mục tạm mới** và không tự ghi đè file làm việc.

### Thứ tự redirect có thể tạo tác dụng phụ trước khi lỗi

Khi nhiều redirect được xử lý từ trái sang phải, một file có thể **được tạo hoặc truncate** bởi redirect trước, dù redirect sau thất bại. Vì thế:

```bash
# KHÔNG chạy trên file quan trọng:
# command > important.log 2> /some/nonexistent/dir/error.log
```

Dòng ví dụ cho thấy redirect đầu có thể đã thay đổi `important.log` trước khi mở stderr gặp lỗi. Đừng chỉ xem chương trình có chạy thành công hay không để kết luận “không có tác dụng phụ lên file”.

## 15. Chuyển hướng và command substitution

Bash command substitution `$(...)` thu **stdout** của lệnh thành một chuỗi, nhưng stderr vẫn đi tới đích stderr hiện tại trừ khi redirect riêng.

```bash
emit() {
  printf 'DATA\n'
  printf 'WARN\n' >&2
}

value="$(emit)"
printf 'Gia tri thu duoc: <%s>\n' "$value"
```

`value` chứa `DATA`, còn `WARN` không tự nhập vào biến. Khi cố ý muốn thu cả hai:

```bash
combined="$(emit 2>&1)"
printf 'Da thu hai luong:\n%s\n' "$combined"
```

Nhưng lúc này thông tin “dòng nào vốn là stderr” đã mất khỏi kết quả kết hợp; hai nguồn dữ liệu đều trở thành văn bản chung.

**Hai hạn chế khác:** command substitution loại những LF liên tiếp ở cuối stdout; biến Bash cũng không chứa NUL. Do đó, `$(...)` không phải công cụ sao chép nguyên dạng mọi byte từ output hoặc truyền dữ liệu nhị phân. Nếu cần bảo toàn byte hoặc phân biệt hai stream, dùng pipe/file/API xử lý stream phù hợp.

Ví dụ trên chỉ để minh họa việc thu chuỗi; không cần gộp diagnostics vào nội dung dữ liệu chỉ để “dễ lấy một biến”.

## 16. Mã thoát không phải một luồng: đừng trộn khái niệm

Chuyển hướng quyết định **byte đi đâu**; exit status trả lời **lệnh thành công hay không theo hợp đồng của nó**.

```bash
attempt() {
  printf 'result\n'
  printf 'failure detail\n' >&2
  return 7
}

if attempt > "$lab_dir/result.out" 2> "$lab_dir/result.err"; then
  result_code=0
else
  result_code=$?
fi

printf 'Ma ket thuc: %s\n' "$result_code"
```

Lệnh `attempt` vẫn trả `7` dù stdout và stderr đã chuyển vào file. Trạng thái cần được lưu **ngay khi lệnh kết thúc**; một lệnh `printf` tiếp theo có thể thay đổi `$?`.

### Pipeline thường trả trạng thái của lệnh cuối

```bash
false | cat
pipeline_status=$?
printf 'Trang thai pipeline mac dinh: %s\n' "$pipeline_status"
```

Trong Bash mặc định, pipeline trên thường có trạng thái `0` vì `cat` kết thúc thành công, dù `false` trả `1`. Muốn phát hiện lỗi ở các thành phần trước, có thể dùng `set -o pipefail` hoặc chụp mảng `PIPESTATUS` **ngay sau pipeline**:

```bash
false | cat
pipeline_parts=("${PIPESTATUS[@]}")
printf 'false=%s; cat=%s\n' "${pipeline_parts[0]}" "${pipeline_parts[1]}"
```

Phép gán mảng cũng cập nhật trạng thái của shell; vì vậy chụp ngay trước khi chạy lệnh khác. Đừng suy ra thành công chỉ từ việc `tee` hoặc `cat` (lệnh cuối) có mã 0.

Không dùng `set -e` làm một bảo đảm tuyệt đối cho xử lý lỗi; Bash có nhiều ngoại lệ theo ngữ cảnh (`if`, `&&`/`||`, pipeline). Chọn kiểm tra rõ ràng cho tác vụ quan trọng.

## 17. Khác biệt căn bản: PowerShell có nhiều luồng logic

PowerShell có các **luồng thông điệp** ở tầng ngôn ngữ, không đồng nhất một-một với ba descriptor `stdin`/`stdout`/`stderr` của POSIX. Các luồng PowerShell có thể mang **đối tượng**, bản ghi lỗi hoặc thông báo cấu trúc, chứ không chỉ byte.

| Số luồng PowerShell | Tên | Ví dụ nguồn |
|---|---|---|
| `1` | Success / output | `Write-Output`, kết quả cmdlet |
| `2` | Error | `Write-Error` và error records |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` (khi được kích hoạt) |
| `5` | Debug | `Write-Debug` (khi được kích hoạt) |
| `6` | Information | `Write-Information` hoặc nhiều thông điệp `Write-Host` |
| Không thuộc sáu luồng redirect tương tự | Progress | `Write-Progress` với cách trình bày riêng của host |

Trong PowerShell, `2>&1` là cú pháp **chuyển Error stream vào Success stream của PowerShell**, không nên giải thích máy móc thành thao tác nhân bản raw OS file descriptor trên cả cmdlet và native application.

PowerShell còn có `*> file` để redirect **các luồng có thể chuyển hướng** (1–6) vào cùng đích; `3>file` để redirect warning, `4>file` cho verbose và tương tự với các luồng khác. Việc nội dung nào thực sự phát sinh phụ thuộc preference variables, tham số `-Verbose`, `-Debug`, `-InformationAction` và cách lệnh phát thông điệp.

**Không sao chép bảng FD 0/1/2 của Bash và gọi Warning stream của PowerShell là file descriptor OS số 3.** Hai hệ thống sử dụng số giống nhau trong cú pháp nhưng có mục đích khác nhau.

## 18. PowerShell: ví dụ tách và gộp luồng

Lời gọi PowerShell đơn giản:

```powershell
Write-Output 'DATA'
Write-Warning 'Can kiem tra'
Write-Error 'Da xay ra loi' -ErrorAction Continue
```

Ba lệnh lần lượt phát thông tin lên Success, Warning và Error stream của PowerShell. Khi chuyển hướng:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARNING'
    Write-Error 'ERROR' -ErrorAction Continue
} 1> './success.txt' 2> './errors.txt' 3> './warnings.txt'
```

Ở ví dụ này, các file nằm trong **working directory của PowerShell**; chỉ chạy trong một thư mục thực hành, không ghi đè tệp quan trọng. Toán tử `1>`, `2>`, `3>` là redirect theo các **PowerShell stream** tương ứng.

Để gộp những luồng PowerShell có thể redirect:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARNING'
    Write-Error 'ERROR' -ErrorAction Continue
} *> './all-streams.txt'
```

Lưu ý: khi redirect PowerShell streams vào file, thông tin ở tầng đối tượng có thể được **định dạng/chuyển thành văn bản**; không nên giả định file là bản sao nguyên byte của thông điệp nội bộ. Thứ tự hiển thị sau khi gộp có thể phụ thuộc lệnh và host.

### PowerShell `2>&1` phù hợp khi nào?

```powershell
& {
    Write-Output 'DATA'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1 | ForEach-Object { $_.GetType().Name }
```

PowerShell chuyển lỗi vào pipeline Success; các phần tử có thể mang kiểu khác nhau (ví dụ chuỗi từ `Write-Output` và bản ghi lỗi). Điều này khác với Bash chỉ chuyển byte từ một FD sang pipe. Không trộn kết quả lỗi vào dữ liệu có cấu trúc rồi mong các đối tượng còn cùng kiểu.

Khi gọi **chương trình native**, còn phải xét cơ chế native argument passing, chuyển đổi stream và khác biệt phiên bản PowerShell; không áp kết quả chi tiết của cmdlet lên mọi executable.

## 19. PowerShell: thực hành dùng thư mục tạm và dọn đúng phạm vi

Ví dụ sau tạo một thư mục tạm mới với tên ngẫu nhiên, rồi tách dữ liệu, lỗi và warning của một script block. Nó không chỉnh cấu hình User/Machine.

```powershell
$labDir = Join-Path ([IO.Path]::GetTempPath()) (
    'redirection-' + [guid]::NewGuid().ToString('N')
)

try {
    New-Item -ItemType Directory -Path $labDir -ErrorAction Stop | Out-Null

    $outPath = Join-Path $labDir 'out.txt'
    $errPath = Join-Path $labDir 'err.txt'
    $warnPath = Join-Path $labDir 'warn.txt'

    & {
        Write-Output 'OUT'
        Write-Warning 'WARN'
        Write-Error 'ERR' -ErrorAction Continue
    } 1> $outPath 2> $errPath 3> $warnPath

    Write-Output ('stdout: ' + (Get-Content -LiteralPath $outPath -Raw))
    Write-Output ('stderr: ' + (Get-Content -LiteralPath $errPath -Raw))
    Write-Output ('warning: ' + (Get-Content -LiteralPath $warnPath -Raw))
}
finally {
    # Chỉ dọn đúng thư mục vừa tạo, không dùng một đường dẫn bên ngoài.
    if (Test-Path -LiteralPath $labDir -PathType Container) {
        Remove-Item -LiteralPath $labDir -Recurse -Force
    }
}
```

Kết quả mong đợi: `out.txt` chứa dữ liệu từ `Write-Output`; `err.txt` chứa thông báo lỗi được định dạng; `warn.txt` chứa cảnh báo. Hình thức cụ thể của văn bản lỗi/warning phụ thuộc phiên bản và host.

Đoạn dọn dẹp dùng `-Recurse` **chỉ trên thư mục tạm có tên ngẫu nhiên vừa tạo**; trong chương trình thực tế vẫn cần bảo vệ khỏi race, đối tượng thay đổi bất ngờ và lỗi quyền truy cập. Bài thực hành không dọn dữ liệu ở thư mục làm việc hiện tại.

## 20. cmd.exe của Windows và sự khác biệt khi gõ trong PowerShell

Trong `cmd.exe`, stdout và stderr của nhiều chương trình console cũng có handle tương ứng, và cú pháp có thể trông giống Bash:

```bat
mytool > output.log 2>&1
mytool 2>&1 > output.log
```

Đối với phần lớn thao tác redirect cơ bản, **thứ tự là yếu tố quan trọng**: sao chép handle trước hay mở file trước quyết định nơi stderr hướng tới. Nhưng các toán tử khác, quoting, mở rộng biến `%VAR%`/`!VAR!` và cách xử lý nhóm lệnh `(...)` của `cmd.exe` khác Bash.

**Không nhầm `cmd.exe` với PowerShell.** PowerShell có các luồng logic (Success, Error, Warning, Verbose, Debug, Information), object pipeline và cú pháp riêng. `&>` là shorthand Bash, `*>` là cú pháp PowerShell; chúng không phải lệnh tương đương hoàn toàn về kiểu dữ liệu hoặc tính tương thích.

Nếu dùng PowerShell để gọi `cmd.exe /c`, bạn đã thêm một **lớp parse command-line**; lệnh có quote, redirect hoặc ký tự `&`/`|` từ đầu vào chưa tin cậy càng khó kiểm soát. Ưu tiên lệnh PowerShell tường minh hoặc API tạo tiến trình với redirect riêng khi cần.

## 21. Dùng redirect an toàn khi viết script thực tế

- **Quyết định trước hợp đồng đầu ra:** stdout chứa dữ liệu máy đọc hay thông tin cho người dùng? stderr chứa lỗi/chẩn đoán nào? Không trộn vô ý vào CSV/JSON.
- **Viết redirect theo thứ tự bạn muốn thực thi.** `>file 2>&1` và `2>&1 >file` không hoán đổi được. Khi có pipeline, trước hết xác định đích stdout ban đầu của lệnh.
- **Sao chép FD khác mở file hai lần.** Nếu muốn file log chung trong Bash, dùng `>file 2>&1` thay cho `1>file 2>file`.
- **Giữ đường dẫn như một đối số.** Quote file đích `> "$logfile"` nếu tên có khoảng trắng hoặc ký tự đặc biệt; kiểm tra thư mục làm việc khi script chạy từ CI/service.
- **Cẩn thận với truncate.** `>` có thể làm rỗng file trước khi chương trình chạy; dùng thư mục tạm, bản sao và kiểm tra phạm vi trước thao tác nguy hiểm.
- **Không làm mất lỗi bằng cách đóng stderr.** `2>&-` có thể chặn thông báo lỗi và khiến ứng dụng có hành vi I/O khác. Chỉ đóng descriptor khi có lý do kỹ thuật rõ ràng.
- **Đừng lưu dữ liệu nhạy cảm vào log chung mà không kiểm soát.** Stdout/stderr có thể chứa token, đường dẫn nội bộ, thông tin đầu vào; log cần quyền truy cập và thời hạn lưu phù hợp.
- **Không in dữ liệu không tin cậy trực tiếp vào terminal nếu cần log đáng tin cậy.** Ký tự điều khiển có thể làm hiển thị khác bytes gốc; cân nhắc escape/sanitize ở tầng hiển thị.
- **Kiểm tra exit status tách với redirection.** Sau pipeline cần hiểu `pipefail`/`PIPESTATUS`; trong PowerShell phân biệt `$?` với `$LASTEXITCODE` cho ứng dụng native.
- **Không coi một câu lệnh redirect là portable tuyệt đối.** Bash, POSIX `sh`, PowerShell, `cmd.exe` có các cú pháp và semantics khác nhau.

## 22. Ma trận chẩn đoán: vì sao log sai hoặc biến mất?

| Triệu chứng | Khả năng cao | Cách kiểm tra |
|---|---|---|
| stderr vẫn xuất hiện ở terminal dù có `>out.log` | Chỉ redirect stdout | Thêm `2>err.log` hoặc `2>&1` đúng vị trí |
| `command 2>&1 >out.log` không gộp log | Sao chép trước khi đổi FD 1 | Dùng `>out.log 2>&1` nếu muốn gộp |
| stderr vào pipe, stdout vào file | `2>&1 >file \| consumer` | Xem đích stdout trước khi redirect |
| File log trống nhưng command đã chạy | Dữ liệu đã đi sang FD khác/pipe | Vẽ trạng thái FD sau từng phép redirect |
| Hai stream ghi cùng một file nhưng văn bản bị ghi đè | Mở file hai lần `1>file 2>file` | Dùng sao chép descriptor để cùng open file description |
| Log cũ bị mất | `>` truncate file | Đổi sang `>>` khi cần append, xác minh đúng file |
| File bị thay đổi dù chương trình báo không chạy | Một redirect đã mở/truncate file trước khi redirect khác lỗi | Kiểm tra thứ tự và đường dẫn/permission |
| `2>&1` xuất hiện trong file như văn bản | Quoting sai hoặc lệnh không chạy qua shell mong muốn | Kiểm tra command parser thực sự |
| Pipeline có trạng thái 0 dù producer lỗi | Trạng thái của lệnh cuối | `PIPESTATUS` hoặc `pipefail` trong Bash |
| `tee` làm mất khả năng phân biệt stdout/stderr | Gộp hai stream trước `tee` | Tách log theo stream trước, hoặc có format log tường minh |
| PowerShell `2>&1` trả những kiểu đối tượng khác nhau | Merge Error stream vào Success stream | Kiểm tra `ErrorRecord` và hành vi cmdlet |
| PowerShell Warning không có trong `2>file` | Warning là stream 3, không phải Error stream 2 | Dùng `3>` hoặc `*>` theo mục tiêu |
| Native tool hoạt động khác giữa PS5.1 và PS7+ | Cách host/phiên bản xử lý native stdout/stderr | Kiểm tra chính executable và phiên bản triển khai |

### Quy trình năm bước

1. **Vẽ trạng thái ban đầu:** FD 0, 1, 2 (hoặc các PowerShell stream) đang trỏ đâu?
2. **Đọc redirect từ trái sang phải** ở đúng shell đang chạy.
3. **Xác định loại đích:** mở file mới, sao chép FD đã có hay nối pipe.
4. **Quan sát kết quả ở cả hai nơi:** file và terminal/consumer; tránh kết luận dựa trên một nơi duy nhất.
5. **Kiểm tra exit status và lỗi mở file**, vì thay đổi file có thể đã xảy ra trước khi chương trình thực thi.

## 23. Bài tập củng cố Bash: dự đoán sơ đồ FD

Giả sử `emit` ghi `OUT` ra stdout và `ERR` ra stderr, cả hai FD ban đầu đều trỏ terminal. Với mỗi lệnh, hãy điền **đích cuối của FD 1 và FD 2** rồi mới thực hành:

| Lệnh | FD 1 cuối | FD 2 cuối |
|---|---|---|
| `emit >a.log` | File `a.log` | Terminal |
| `emit 2>a.err` | Terminal | File `a.err` |
| `emit >b.log 2>&1` | File `b.log` | File `b.log` |
| `emit 2>&1 >c.log` | File `c.log` | Terminal |
| `emit 1>&2 2>d.err` | Terminal gốc từ FD 2 | File `d.err` |
| `emit 2>d.err 1>&2` | File `d.err` | File `d.err` |

Hai dòng cuối là cách kiểm tra chiều ngược: `1>&2` sao chép **stderr hiện tại sang stdout**. Nếu `2>d.err` được đặt trước, cả hai FD trỏ `d.err`; nếu đặt sau, stdout đã được chụp từ stderr gốc và không tự thay đổi.

### Bài tập có pipeline

Dự đoán với lệnh:

```bash
emit() {
  printf 'OUT\n'
  printf 'ERR\n' >&2
}

emit 2>&1 > "$lab_dir/out.log" | sed 's/^/[CAPTURE] /'
unset -f emit
```

Đáp án: `OUT` vào `out.log`; `ERR` đi qua pipe và được `sed` thêm `[CAPTURE]`. Đổi vị trí thành `emit > "$lab_dir/out.log" 2>&1 | sed ...` sẽ đưa cả hai vào file và consumer không có những dòng ấy để biến đổi.

### Bài tập về mã thoát

Định nghĩa hàm trả mã khác 0, chuyển cả hai stream vào log và kiểm tra trạng thái:

```bash
emit_failure() {
  printf 'partial output\n'
  printf 'diagnostic\n' >&2
  return 7
}

if emit_failure > "$lab_dir/failure.log" 2>&1; then
  status=0
else
  status=$?
fi

printf 'Status=%s\n' "$status"
unset -f emit_failure
```

Kỳ vọng `Status=7`. Redirect không tự biến thất bại thành thành công. Lưu ý mọi bài tập tạo file đều giả định `lab_dir` là thư mục tạm đã khởi tạo ở phần 5.

## 24. Câu hỏi tự kiểm tra và ghi nhớ

1. Descriptor 0, 1, 2 trong hệ kiểu Unix thường dùng cho mục đích gì? Chúng có bắt buộc phải trỏ terminal không?
2. Vì sao `2>&1` không có nghĩa “stderr sẽ luôn đi theo stdout”?
3. Phân biệt kết quả của `command >out 2>&1` và `command 2>&1 >out` khi ban đầu stdout/stderr đều trỏ terminal.
4. `2>&1` khác gì `2>1`?
5. Vì sao `command 1>same.log 2>same.log` có thể không an toàn để kết hợp log?
6. Trong pipeline, tại sao `command 2>&1 >out.log | consumer` có thể đưa stderr vào pipe?
7. `|&` của Bash được xử lý tương đối với các redirect viết trên lệnh bên trái như thế nào?
8. Vì sao `tee` thành công không chứng minh producer trong pipeline thành công?
9. Khi dùng `exec 3>&1`, FD 3 tham chiếu đích nào? Vì sao nên đóng FD 3 sau khi không cần?
10. `exec >log 2>&1` khác redirect chỉ trên một lệnh như thế nào về phạm vi?
11. Khi dùng `read -r line <&3`, FD nào được sao chép và để làm gì?
12. Vì sao `>file` có thể thay đổi file ngay cả khi chương trình đích không chạy?
13. PowerShell có những stream logic nào ngoài Success và Error?
14. `2>&1` của PowerShell có hoàn toàn giống sao chép raw FD của Bash không?
15. Tại sao Warning của PowerShell không tự đi vào `2>errors.txt`?
16. Một file log kết hợp có đảm bảo thứ tự byte của stdout và stderr giống đúng thứ tự lệnh `printf` trong mã nguồn không?
17. Vì sao không nên đóng stderr hoặc redirect log vào thư mục không đáng tin chỉ để “giảm nhiễu”?
18. Khi gỡ lỗi chuyển hướng, nên kiểm tra thêm điều gì ngoài nội dung file kết quả?

**Gợi ý trả lời:** (1) stdin/stdout/stderr, có thể là file/pipe; (2) phép sao chép chụp đích tại thời điểm thực hiện; (3) cả hai vào file so với stdout vào file/stderr giữ đích stdout gốc; (4) sao chép FD so với mở file tên `1`; (5) mở file hai lần với vị trí ghi riêng; (6) trước redirect, FD 1 đã nối vào pipe và FD 2 sao chép đích ấy; (7) redirect ngầm định của `|&` được áp dụng sau các redirect tường minh của lệnh; (8) trạng thái pipeline mặc định thường theo lệnh cuối; (9) đích FD 1 hiện tại, tránh rò descriptor; (10) `exec` thay đổi shell đang chạy; (11) sao chép FD 3 vào stdin tạm của `read`; (12) shell mở/truncate trước khi chạy chương trình; (13) Warning, Verbose, Debug, Information và Progress có cơ chế riêng; (14) không; (15) Warning là stream số 3; (16) không, có buffering/đồng thời; (17) có thể mất chẩn đoán hoặc lộ thông tin; (18) sơ đồ FD, parser, quyền mở file, pipe và mã thoát.

**Ghi nhớ:** `2>&1` là một **phép sao chép descriptor tại một thời điểm**, không phải lời hứa stderr sẽ luôn đi theo stdout. Trong Bash, đọc các phép chuyển hướng **từ trái sang phải**, đặt chúng vào sơ đồ FD 0/1/2, rồi mới suy luận dữ liệu sẽ đến file, terminal hay pipe. Trong PowerShell, phân biệt các luồng logic và kiểu đối tượng trước khi áp dụng cú pháp tương tự. Kỹ năng này giúp thiết kế log rõ ràng, giữ dữ liệu đầu ra sạch và xử lý lỗi chính xác trong script tự động hóa.
