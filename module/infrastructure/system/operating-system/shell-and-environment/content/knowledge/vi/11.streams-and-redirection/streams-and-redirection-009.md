# Đóng descriptor và vòng đời tài nguyên

Trong shell, lệnh `command > output.log` thường được giải thích là “chuyển stdout vào tệp”. Nhưng phía sau ký hiệu `>` là một vấn đề quan trọng hơn: hệ điều hành và tiến trình phải **mở, sử dụng, sao chép và cuối cùng đóng** các đầu mối truy cập tài nguyên. Nếu một file descriptor (FD) không được đóng đúng lúc, script có thể giữ tệp hoặc pipe mở quá lâu, khiến chương trình đọc không thấy EOF, ứng dụng cạn descriptor hoặc ghi nhầm vào kênh không còn hợp lệ.

Bài thuộc chương **Luồng và chuyển hướng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu bản chất descriptor và vòng đời tài nguyên, thực hành cú pháp đóng trong Bash/POSIX shell, phân biệt **đóng** với **chuyển đến `/dev/null`**, hiểu thứ tự chuyển hướng, sự kế thừa giữa tiến trình và hành vi pipeline; đồng thời đối chiếu với PowerShell và Windows CMD để viết script, kiểm soát tiến trình, mã thoát và tự động hóa an toàn, dễ kiểm tra.

## 1. Descriptor là gì? Vì sao cần quan tâm đến vòng đời?

Trên hệ điều hành kiểu Unix, **file descriptor** là một số nguyên không âm trong bảng descriptor của **mỗi tiến trình**. Nó đại diện cho một đầu mối mà tiến trình có thể dùng để đọc hoặc ghi: tệp, terminal, pipe, socket và nhiều tài nguyên khác. Số descriptor **không phải tên tệp**, và cùng số `3` ở hai tiến trình có thể trỏ tới những tài nguyên hoàn toàn khác nhau.

Ba descriptor quy ước thường được tạo khi chương trình bắt đầu:

| FD | Tên quy ước | Vai trò thông thường |
| --- | --- | --- |
| `0` | **stdin** | Nơi chương trình nhận dữ liệu đầu vào. |
| `1` | **stdout** | Nơi chương trình ghi đầu ra thông thường. |
| `2` | **stderr** | Nơi chương trình ghi thông báo lỗi/chẩn đoán. |

Bash có thể thao tác thêm các FD khác, như `3`, `4`, `9` hoặc một FD do shell tự cấp. **Không được giả định mọi tiến trình luôn có đủ FD 0/1/2 đang mở:** chúng có thể đã được đóng hoặc chuyển hướng trước khi chương trình bắt đầu.

### 1.1. Mô hình ba lớp cần phân biệt

```mermaid
flowchart LR
    A["Lệnh và cú pháp shell<br/>3>file, 2>&1, 3>&-"] --> B["Bảng descriptor<br/>riêng của tiến trình"]
    B --> C["Open file description<br/>trạng thái mở, vị trí đọc/ghi"]
    C --> D["Tài nguyên bên dưới<br/>tệp, pipe, terminal, socket"]
```

Một **descriptor** là mục trong bảng FD; **open file description** là đối tượng/trạng thái mở của kernel mà một hoặc nhiều FD có thể cùng tham chiếu. Ví dụ khi sao chép bằng `3>&1`, hai FD có thể trỏ tới cùng open file description; đóng một FD không nhất thiết đóng FD còn lại.

Đừng nhầm thuật ngữ **file descriptor** với “tệp lưu trên ổ đĩa”. FD có thể trỏ tới pipe, terminal hoặc socket; đóng FD cũng không có nghĩa xóa tệp.

### 1.2. Vòng đời điển hình

1. **Tạo/mở:** tiến trình hoặc shell mở tệp, tạo pipe hoặc nhận descriptor đã được cung cấp.
2. **Sao chép/chuyển hướng:** shell có thể nối FD tới tài nguyên khác hoặc nhân bản từ một FD đang mở.
3. **Sử dụng:** chương trình đọc/ghi; kernel quản lý vị trí đọc, bộ đệm, trạng thái pipe và kết quả lỗi.
4. **Đóng:** một FD bị loại khỏi bảng của tiến trình, nhưng tài nguyên chỉ được giải phóng hoàn toàn khi không còn tham chiếu thích hợp.
5. **Kết thúc tiến trình:** hệ điều hành đóng những FD còn mở của tiến trình; tuy nhiên chờ đến lúc này có thể quá muộn đối với script chạy lâu hoặc một pipeline đang chờ EOF.

Một lỗi thường gặp là nghĩ “script chưa kết thúc nên chưa cần đóng gì”. Với pipe hoặc tệp log trong một công việc kéo dài, **thời điểm đóng** có thể quyết định tiến trình khác có tiếp tục được hay không.

## 2. Cú pháp đóng descriptor trong Bash và POSIX shell

Những cú pháp sau dành cho **Bash và shell kiểu POSIX**, không phải cách viết tương đương trong PowerShell hay `cmd.exe`.

| Cú pháp | Tác động ở ngữ cảnh chuyển hướng của shell |
| --- | --- |
| `n>&-` | Đóng descriptor **đầu ra** có số `n`. |
| `n<&-` | Đóng descriptor **đầu vào** có số `n`. |
| `1>&-` hoặc `>&-` | Đóng stdout (`1`) theo ngữ cảnh chuyển hướng. |
| `2>&-` | Đóng stderr (`2`). |
| `0<&-` hoặc `<&-` | Đóng stdin (`0`). |
| `3>&-` | Đóng FD `3` thường được sử dụng để ghi. |
| `3<&-` | Đóng FD `3` thường được sử dụng để đọc. |

Các dấu `>&-` và `<&-` là **toán tử chuyển hướng**: chúng không phải cách viết một chuỗi dữ liệu. Hướng dấu `<` hoặc `>` giúp thể hiện cách bạn đang dùng FD; điều cốt lõi là thao tác **đóng FD số `n`** trong ngữ cảnh shell tương ứng.

### 2.1. Đóng cho đúng một lệnh

Ví dụ Bash:

```bash
bash -c 'printf "Thong bao\n" >&2' 2>&-
printf 'Dong lenh tiep theo van co stdout\n'
```

Bash cha khởi chạy một `bash` con với **FD 2 đã đóng**. `printf` bên trong cố ghi vào stderr có thể báo lỗi hoặc trả trạng thái không thành công, tùy shell và cách ứng dụng xử lý. Lệnh `printf` sau đó ở shell cha vẫn có stdout bình thường; phép đóng gắn với lời gọi con, không đóng vĩnh viễn FD của cha.

**Lưu ý:** vì đã đóng stderr của con, chính lỗi do nó phát sinh có thể không hiển thị được. **Đóng stderr không phải cách xử lý lỗi tốt** nếu bạn vẫn cần chẩn đoán.

### 2.2. Đóng stdin đối với một chương trình

```bash
sh -c 'if IFS= read -r line; then printf "Co input\n"; else printf "Khong doc duoc dong\n"; fi' <&-
```

Lệnh con nhận stdin đã đóng. `read` thường thất bại vì descriptor không hợp lệ, không phải vì đã đọc hết một tệp bình thường. Nếu chỉ muốn chương trình nhìn thấy **EOF ngay lập tức** thay vì lỗi “bad file descriptor”, nên dùng `/dev/null` làm đầu vào:

```bash
sh -c 'if IFS= read -r line; then printf "Co input\n"; else printf "EOF hoac khong co dong\n"; fi' < /dev/null
```

Trong ví dụ thứ hai, FD 0 **vẫn mở**, nhưng việc đọc từ `/dev/null` trả về EOF. Hai hành vi có thể trông giống nhau ở mức logic của `read` nhưng khác nhau với chương trình kiểm tra lỗi hệ thống.

## 3. Đóng descriptor khác gì chuyển hướng sang `/dev/null`?

Đây là khác biệt nền tảng:

- **Đóng FD:** không còn đầu mối hợp lệ ở số descriptor đó. Một thao tác `read`/`write` lên FD đã đóng thường nhận lỗi như **EBADF** (“bad file descriptor”) trên Unix.
- **Chuyển đến `/dev/null`:** FD vẫn **mở và hợp lệ**, nhưng trỏ tới thiết bị nhận bỏ dữ liệu ghi; đọc từ thiết bị này thường trả EOF.

| Ý định | Bash/POSIX shell | Ý nghĩa |
| --- | --- | --- |
| Bỏ đầu ra thành công | `command > /dev/null` | FD 1 trỏ tới `/dev/null`, ghi thường thành công nhưng không lưu dữ liệu. |
| Bỏ cả stdout và stderr | `command > /dev/null 2>&1` | FD 1 và FD 2 cùng hướng tới sink đã mở. |
| Không cung cấp dữ liệu stdin | `command < /dev/null` | FD 0 mở và trả EOF khi đọc. |
| Đóng stdout | `command 1>&-` | FD 1 không còn mở trong ngữ cảnh gọi lệnh. |
| Đóng stderr | `command 2>&-` | FD 2 không còn mở; ứng dụng có thể không in được thông báo lỗi. |
| Đóng stdin | `command 0<&-` | FD 0 không còn mở; đọc có thể lỗi EBADF. |

Ví dụ minh họa bằng một lệnh nhỏ trong Bash:

```bash
sh -c 'printf "hello\n"' > /dev/null
printf 'Lenh dau van chay, nhung dau ra bi bo qua\n'
```

Mục đích là **bỏ qua đầu ra**, không phải gây lỗi ghi. Ngược lại, dùng `1>&-` có thể khiến chương trình đích phát hiện kênh ghi lỗi, kích hoạt đường xử lý khác hoặc thoát với mã khác. Vì vậy **đừng thay thế máy móc `> /dev/null` bằng `>&-`** chỉ để làm sạch log CI.

### 3.1. Nơi nào không nên đóng stderr?

Khi một job có khả năng thất bại, stderr là kênh chẩn đoán quan trọng. Đóng FD 2 có thể khiến thông báo mất hẳn, làm khó xác định lỗi. Nếu cần kiểm soát mức log, ưu tiên tùy chọn `--quiet`/verbosity chính thức của ứng dụng hoặc chuyển stderr có chủ đích đến tệp/log collector được phép.

Nếu ứng dụng ghi bí mật ra stderr, đóng stderr có thể che giấu triệu chứng, **không giải quyết** nguyên nhân rò rỉ dữ liệu. Không coi việc đóng luồng là cơ chế bảo mật.

## 4. Thứ tự chuyển hướng và nhân bản FD

Trong Bash, các chuyển hướng của một lệnh được xử lý **từ trái sang phải**. Dấu `2>&1` có nghĩa “sao chép **đích đang có** của FD 1 sang FD 2 tại thời điểm này”, **không** có nghĩa “liên kết FD 2 với bất kỳ đích nào FD 1 sẽ có trong tương lai”.

So sánh hai lệnh dưới đây:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null 2>&1
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
```

- **Lệnh 1:** đầu tiên FD 1 trỏ `/dev/null`; tiếp theo FD 2 được sao chép từ FD 1, nên **cả OUT và ERR** đi vào `/dev/null`.
- **Lệnh 2:** trước tiên FD 2 sao chép stdout ban đầu (thường là terminal); rồi FD 1 mới đi vào `/dev/null`. **OUT bị bỏ, ERR vẫn hiện trên stdout ban đầu**, giả sử ban đầu FD 1 hướng về terminal.

Đây là ví dụ dễ quan sát **cùng ký hiệu nhưng thứ tự khác sẽ cho hành vi khác**.

### 4.1. `>&` sao chép, không “chuyển quyền sở hữu”

```bash
(
  exec 3>&1
  printf 'Thong bao qua FD 3\n' >&3
  exec 3>&-
)
```

Ở đầu khối:

1. `exec 3>&1` sao chép đích của FD 1 sang FD 3 trong subshell.
2. `printf ... >&3` ghi qua FD 3.
3. `exec 3>&-` đóng FD 3 khi không cần dùng nữa.

**FD 1 không bị đóng** khi `3>&-` chạy, bởi FD 1 và FD 3 là **hai descriptor khác nhau**. Chúng có thể cùng tham chiếu tới một open file description, nhưng không phải cùng một mục trong bảng FD.

### 4.2. Nếu đóng bản gốc, bản sao có còn không?

```bash
(
  exec 3>&1
  exec 1>&-
  printf 'FD 3 van co the ghi\n' >&3
  exec 3>&-
)
```

Thí nghiệm này chạy trong **subshell** để bảo vệ stdout của terminal cha. Sau `exec 1>&-`, stdout (FD 1) của subshell đã đóng nhưng FD 3 vẫn giữ bản sao đích trước đó, nên `printf ... >&3` có thể tiếp tục ghi. Đây là lý do một tiến trình/pipe có thể còn mở dù “đã đóng một descriptor”.

Đừng chạy `exec 1>&-` trực tiếp trong terminal chính nếu chưa hiểu tác động: shell hiện tại có thể mất stdout cho các lệnh tiếp theo.

### 4.3. Sao chép FD có thể chia sẻ vị trí đọc/ghi

Trên Unix, khi các FD được tạo bằng thao tác nhân bản phù hợp, chúng có thể cùng tham chiếu tới **một open file description**, bao gồm trạng thái như **file offset**. Đọc từ một FD có thể làm vị trí đọc qua bản sao khác tiến theo. **Sao chép FD không nhất thiết mở tệp độc lập**.

Đóng một FD làm mất **một tham chiếu**; vị trí và tài nguyên mở có thể tồn tại vì FD khác vẫn đang giữ. Nếu muốn hai luồng đọc độc lập với vị trí riêng, cách mở tài nguyên và API cần được lựa chọn theo mục tiêu, không mặc định “nhân bản là độc lập”.

## 5. `exec` có redirection: vòng đời kéo dài tới khi chủ động đóng

Chuyển hướng gắn với một lệnh ngoài thường chỉ áp dụng **trong lần thực thi lệnh**; shell gọi sẽ tiếp tục với FD của mình khi lệnh kết thúc. Ngược lại, trong Bash/POSIX shell, `exec` **chỉ có redirection và không có tên chương trình** có thể thay đổi FD của **shell hiện tại**.

Ví dụ Bash, mở và đóng FD 3 dành cho đọc:

```bash
(
  exec 3< /dev/null

  if IFS= read -r -u 3 line; then
    printf 'Doc duoc: %s\n' "$line"
  else
    printf 'FD 3 hop le nhung da toi EOF\n'
  fi

  exec 3<&-
)
```

- `exec 3< /dev/null`: mở thiết bị `/dev/null` cho FD 3 của subshell.
- `read -r -u 3`: builtin `read` của **Bash** đọc từ FD 3. Vì `/dev/null` trả EOF, không đọc được dòng.
- `exec 3<&-`: đóng FD 3 khi xong việc.

**`read -u` là tính năng Bash**, không phải cú pháp di động của mọi POSIX `sh`. Với POSIX shell, có thể thực hiện redirection stdin tạm cho lệnh `read` bằng `<&3` nếu FD 3 đã được mở đúng.

### 5.1. Thời gian sống khác nhau: lệnh, nhóm lệnh và shell

| Cách viết Bash | Phạm vi vòng đời FD |
| --- | --- |
| `command 3>file` | FD 3 được cung cấp cho lời gọi `command`; shell gọi không nhất thiết giữ FD 3 mở sau lệnh. |
| `( exec 3>file; command; exec 3>&- )` | FD 3 tồn tại trong **subshell** cho đến khi đóng hoặc subshell kết thúc. |
| `exec 3>file` ở shell tương tác | FD 3 được mở trong chính shell đang dùng, duy trì cho tới khi đóng/thay thế hoặc shell kết thúc. |
| `exec 3>&-` | Đóng FD 3 trong ngữ cảnh shell hiện tại. |
| `command 3>&-` | Gắn thao tác đóng FD 3 vào lời gọi `command`; không phải lệnh đóng FD 3 vĩnh viễn trong shell cha. |

Đặc biệt, hãy cẩn thận với `exec 3>file`: toán tử `>` có thể **tạo hoặc truncate tệp** ngay tại lúc redirection được thiết lập, trước khi chương trình đích thực hiện logic nghiệp vụ. Không mở nhầm file log, dữ liệu hoặc đường dẫn quan trọng khi đang thực hành.

### 5.2. Khi một FD đã đóng mà vẫn thử ghi

```bash
(
  exec 3>&1
  exec 3>&-

  if printf 'Khong the ghi qua FD 3\n' >&3; then
    printf 'Bat ngo: thao tac ghi thanh cong\n'
  else
    printf 'FD 3 da dong; lenh ghi that bai\n' >&2
  fi
)
```

Ở đây Bash có thể báo lỗi chuyển hướng vì FD 3 không còn hợp lệ. Lệnh tiếp tục vào nhánh `else` để mô tả hiện tượng. Tùy shell và ngữ cảnh (nhất là với `set -e`), cách xử lý lỗi có thể khác; **không dựa vào việc một lệnh ghi vào FD đã đóng “chỉ bị bỏ qua”**.

Trong thực tế, hãy đóng descriptor **sau lần sử dụng cuối cùng**, không đóng trước rồi cố tiếp tục ghi hoặc đọc.

## 6. Cấp FD tự động trong Bash: `exec {var}`

Để tránh tự chọn số FD có thể trùng với tài nguyên khác, Bash hỗ trợ cú pháp cấp descriptor động: `exec {var}>file`, thường cấp một số **từ 10 trở lên** và lưu vào biến shell. Đây là **tính năng Bash**, không bảo đảm có trên POSIX `sh`.

Ví dụ dưới đây tạo một tệp tạm an toàn hơn việc ghi vào file đang sử dụng; nó chỉ minh họa cú pháp trên hệ Unix có `mktemp`:

```bash
(
  temp_file=$(mktemp) || exit 1
  trap 'rm -f -- "$temp_file"' EXIT

  exec {log_fd}>"$temp_file" || exit 1
  printf 'Dong log thu nhat\n' >&"$log_fd"
  printf 'Dong log thu hai\n' >&"$log_fd"

  exec {log_fd}>&-
  cat -- "$temp_file"
)
```

Trình tự:

1. `mktemp` tạo tệp tạm; nếu thất bại, không tiếp tục.
2. `trap ... EXIT` lên kế hoạch xóa **đúng tệp tạm này** khi subshell kết thúc.
3. `exec {log_fd}>...` mở FD dành cho ghi và lưu **số FD** vào biến `log_fd`.
4. `>&"$log_fd"` chuyển một lời gọi `printf` đến FD đã mở.
5. `exec {log_fd}>&-` đóng FD trước khi `cat` đọc lại nội dung.
6. Khi subshell kết thúc, trap dọn file tạm.

Đoạn này chỉ dùng với dữ liệu minh họa. **Không** dùng `rm -f` với đường dẫn lấy tùy ý từ người dùng hoặc với biến chưa kiểm soát. Khi viết code sản xuất, cần xem xét kết quả của từng thao tác ghi/đóng, quyền tệp tạm, chính sách lưu log và xử lý sự cố. Việc đóng FD khi tiến trình kết thúc không thay thế bước dọn tệp tạm còn lại trên đĩa.

### 6.1. Đóng trong nhánh lỗi và xử lý `trap`

Nếu một hàm hoặc script có nhiều nhánh `return`/`exit`, hãy thiết kế **đường dọn dẹp chung**:

- Mở FD ở một chỗ rõ ràng.
- Ghi lại ai “sở hữu” trách nhiệm đóng descriptor.
- Đóng sau lần sử dụng cuối cùng; tránh đóng lặp một FD đã được tái sử dụng cho tài nguyên khác.
- Với Bash, có thể dùng `trap` cho tệp tạm/tài nguyên cần dọn khi shell kết thúc.
- Không assume `trap EXIT` chạy trong mọi tình huống: `SIGKILL`, mất điện hoặc tiến trình bị kernel chấm dứt bất thường không cho shell chạy phần dọn dẹp.
- Nếu trap cần đóng FD động, xử lý số FD đúng cú pháp Bash và **tránh `eval`** trên dữ liệu không tin cậy.

**Nguyên tắc cốt lõi:** chủ thể mở tài nguyên nên biết rõ lúc nào cần đóng, hoặc chuyển quyền sở hữu sang thành phần khác bằng một giao ước rõ ràng.

## 7. EOF, pipe và lý do một descriptor còn mở có thể gây treo

**EOF (end-of-file)** đối với tệp thường xảy ra khi vị trí đọc đến cuối dữ liệu. Với **pipe**, bên đọc nhận EOF khi **không còn đầu ghi nào đang mở** (và dữ liệu đã có trong pipe đã được đọc hết). Vì vậy, nếu vô tình giữ một bản sao đầu ghi mở, bên đọc có thể **tiếp tục chờ**, dù tiến trình ghi chính đã hoàn thành công việc của nó.

```mermaid
flowchart LR
    W["Writer chính"] --> P["Pipe"]
    H["Tiến trình khác còn giữ<br/>bản sao FD ghi"] --> P
    P --> R["Reader chờ EOF"]
```

Giả sử một tiến trình A và một tiến trình B cùng có FD ghi của một pipe. Khi A đóng đầu ghi, reader **chưa nhận EOF** nếu B vẫn giữ đầu ghi. Đến khi mọi tham chiếu đầu ghi được đóng, reader mới có thể quan sát EOF khi không còn dữ liệu đệm.

Đây là lý do việc **kế thừa FD không chủ đích** có thể tạo pipeline không kết thúc: một tiến trình con được tạo sau đó giữ đầu ghi dù nó không cần sử dụng.

### 7.1. Khi reader đóng sớm: broken pipe và `SIGPIPE`

Ở chiều ngược lại, nếu **không còn bên đọc** của pipe, một nỗ lực ghi tiếp của writer trên Unix có thể nhận **`EPIPE`** hoặc khiến tiến trình nhận **`SIGPIPE`**. Hành vi cụ thể phụ thuộc cách ứng dụng/cấu hình tín hiệu xử lý.

Ví dụ minh họa:

```bash
printf 'a\nb\nc\n' | head -n 1
```

`head` chỉ cần một dòng rồi kết thúc. Với lượng dữ liệu rất ít, writer có thể đã ghi xong trước lúc reader đóng, nên **không nhất thiết** có lỗi broken pipe. Trong pipeline sinh rất nhiều dữ liệu, writer có thể nhận `SIGPIPE` khi reader ngừng đọc.

Trong Bash, khi không bật `pipefail`, trạng thái pipeline thường là trạng thái của **lệnh cuối**. Nếu bật `set -o pipefail`, lỗi ở lệnh phía trước (chẳng hạn writer nhận `SIGPIPE`) có thể khiến cả pipeline có mã khác 0, **dù việc lấy một dòng đầu là chủ đích**. Vì vậy, không được mặc định mọi pipeline dùng `head` sẽ thành công theo cùng một cách với mọi cấu hình.

### 7.2. Đóng FD và EOF không tương đương trong mọi trường hợp

- **FD đọc bị đóng:** chương trình không thể đọc qua FD đó nữa; thao tác đọc có thể trả lỗi.
- **FD đọc vẫn mở nhưng tới cuối tệp:** `read` trả EOF bình thường.
- **Pipe có một writer còn giữ FD:** reader có thể chờ chứ chưa nhận EOF.
- **Pipe không còn reader:** writer có thể gặp broken pipe/`SIGPIPE`.

Cần kiểm tra các tình huống này bằng chương trình và môi trường cụ thể, không chỉ suy luận từ việc “không thấy dữ liệu”.

## 8. Descriptor được truyền cho tiến trình con thế nào?

Trên Unix-like, tiến trình con thường bắt đầu từ trạng thái FD do tiến trình cha và shell chuẩn bị. Những redirection trong lệnh sẽ tạo hoặc đóng FD trong ngữ cảnh tiến trình được khởi chạy. Nhưng **không phải mọi FD được mở trong shell đều chắc chắn được truyền cho mọi chương trình con**: còn có cơ chế **close-on-exec** (`FD_CLOEXEC`) hoặc chính sách của shell/runtime.

### 8.1. Cờ close-on-exec là gì?

Cờ **`FD_CLOEXEC`** bảo kernel đóng descriptor được đánh dấu khi tiến trình thực hiện **một lần `exec` thành công** để chuyển sang chương trình mới. Cờ này không có nghĩa “đóng ngay khi tạo FD” và cũng không phải “đóng khi gọi builtin shell”.

- Nếu một FD **không** bị đánh dấu close-on-exec và không bị shell/runtime đóng riêng, nó có thể được truyền sang chương trình mới.
- Nếu một FD có `FD_CLOEXEC`, kernel đóng nó khi `exec` thành công.
- Dùng API hỗ trợ thiết lập đóng khi exec ngay lúc mở/tạo descriptor (ví dụ `O_CLOEXEC` hoặc `pipe2` với cờ phù hợp khi có hỗ trợ) giúp tránh cửa sổ race trong chương trình đa luồng.

Các chi tiết này thuộc API hệ điều hành; shell script thường không trực tiếp quản lý mọi cờ của kernel. Khi cần chính sách FD chặt chẽ cho service hoặc ứng dụng đa tiến trình, nên kiểm soát tại **lớp tạo tiến trình và API mở tài nguyên**, thay vì giả định shell tự bảo vệ tất cả.

### 8.2. Không dùng số FD như danh tính tài nguyên

Số FD là **chỉ số có thể tái sử dụng**. Sau khi đóng FD `3`, một lệnh mở tài nguyên khác có thể nhận lại đúng số `3`. Nếu code giữ một số FD cũ rồi dùng lại mà không biết nó đã được đóng, có nguy cơ thao tác trên **tài nguyên khác**.

Vì vậy, nếu dùng FD động của Bash, hãy quản lý biến chứa FD theo vòng đời thực tế, tránh gọi dọn dẹp lặp lại không kiểm soát, và không chia sẻ một FD “chung” cho những thành phần có trách nhiệm đóng không rõ ràng.

## 9. Cạn FD, lỗi mở và khả năng quan sát

Mỗi tiến trình/hệ điều hành có giới hạn tài nguyên. Nếu một ứng dụng lặp đi lặp lại việc mở file hoặc pipe mà không đóng, nó có thể chạm giới hạn FD và gặp lỗi kiểu **“Too many open files”**. Trên Unix, giới hạn thường liên quan `RLIMIT_NOFILE`, có thể quan sát mức giới hạn shell bằng:

```bash
ulimit -n
```

Không cần tăng giới hạn chỉ để che một lỗi rò rỉ descriptor. Giải pháp đầu tiên là xem **mở ở đâu, đóng khi nào, có tiến trình con nào giữ bản sao không**.

### 9.1. Khi một redirection mở tệp thất bại

```bash
(
  if exec 3< /this/path/does/not/exist; then
    printf 'Mo FD 3 thanh cong\n'
    exec 3<&-
  else
    printf 'Mo FD 3 that bai; khong su dung FD 3\n' >&2
  fi
)
```

Đường dẫn chỉ là ví dụ minh họa và được cố ý chọn để không tồn tại trong môi trường thông thường. Nếu trên máy có đường dẫn này, hành vi sẽ khác; bài học là **kiểm tra kết quả mở tài nguyên trước khi dùng**. Đoạn ở trong subshell nên không làm đổi FD trong phiên chính.

Đối với redirection tạo tệp (`>`), còn phải xem quyền ghi, dung lượng đĩa, filesystem read-only, đường dẫn symlink và nguy cơ ghi đè. Bản thân việc mở descriptor có thể tạo/truncate tệp **trước khi ứng dụng đích chạy**.

### 9.2. Đọc mã thoát đúng thời điểm

```bash
sh -c 'exit 7' > /dev/null
status=$?
printf 'Exit code: %s\n' "$status"
```

`7` là mã do shell con trả về; `> /dev/null` không tự đổi nó thành `0`. Lưu `$?` **ngay sau lệnh cần theo dõi**, vì lệnh tiếp theo sẽ cập nhật trạng thái. Nếu lệnh là pipeline, hãy nhớ sự khác biệt giữa mã lệnh cuối và `pipefail`.

### 9.3. Phương pháp chẩn đoán

Trong quá trình debug, có thể quan sát descriptor bằng công cụ hệ điều hành phù hợp (`/proc/<pid>/fd` trên nhiều hệ Linux, `lsof` nếu đã cài, hoặc công cụ tracing được phép). **Đây không phải giao diện portable cho mọi hệ Unix và không phải lệnh cần chạy trong bài thực hành.**

Trước khi dùng công cụ chẩn đoán, hãy tự hỏi:

1. FD nào được mở và ở tiến trình nào?
2. Có bản sao FD nào được tạo bằng `dup`/redirection hay kế thừa cho child không?
3. Đã đóng **mọi đầu ghi** của pipe trước khi mong reader thấy EOF chưa?
4. Có mã lỗi `EBADF`, `EPIPE`, “too many open files” hoặc lỗi quyền không?
5. Có đang thay thế việc chuyển hướng tới `/dev/null` bằng việc đóng FD sai mục đích không?

## 10. PowerShell: luồng ngôn ngữ không đồng nhất với POSIX FD

PowerShell có hệ thống **luồng logic** cho output và thông điệp. Những luồng này **không phải lúc nào cũng tương ứng một-một với descriptor số nguyên của tiến trình native**.

| Luồng PowerShell | Số quy ước | Cách phát sinh thường gặp |
| --- | --- | --- |
| Success | `1` | `Write-Output`, kết quả biểu thức/cmdlet. |
| Error | `2` | `Write-Error`, bản ghi lỗi. |
| Warning | `3` | `Write-Warning`. |
| Verbose | `4` | `Write-Verbose` khi được phép hiển thị. |
| Debug | `5` | `Write-Debug`. |
| Information | `6` | `Write-Information`/luồng thông tin. |

Các toán tử `2>&1`, `*>file` hoặc `2>$null` của PowerShell làm việc theo **ngữ nghĩa luồng PowerShell**; không được suy diễn rằng `2>&1` trong PowerShell luôn tương đương nội bộ với POSIX `dup2`, hay `2>$null` là thao tác `close(2)` của kernel.

### 10.1. Bỏ hoặc hợp nhất luồng trong PowerShell

Ví dụ không ghi tệp:

```powershell
Write-Output 'Thong bao thong thuong' > $null
Write-Error 'Loi minh hoa' 2> $null
```

Dòng đầu chuyển **Success stream** vào sink `$null`; dòng thứ hai bỏ **Error stream** của PowerShell cho lời gọi đó. Đây là cách **lọc đầu ra ở cấp shell**, không phải đóng một FD POSIX.

Ví dụ hợp nhất Error vào Success:

```powershell
& {
    Write-Output 'OK'
    Write-Error 'BAD'
} 2>&1
```

PowerShell đưa thông điệp lỗi vào luồng success theo quy tắc của phiên bản đang dùng. Với chương trình native, việc xử lý stderr và chuyển mã hóa thành các đối tượng/chuỗi có khác biệt theo phiên bản PowerShell; hãy kiểm chứng trên nền tảng cụ thể nếu cần bảo toàn byte chính xác.

**Đừng coi việc ẩn Error stream là xử lý lỗi:** script vẫn cần xem trạng thái thực tế, exception và mã thoát của chương trình native.

### 10.2. Quản lý vòng đời luồng .NET

Khi PowerShell trực tiếp mở file/stream hoặc tạo tiến trình qua .NET, cần đóng/`Dispose()` đúng thời điểm. Với **.NET `Stream`**, giải phóng đối tượng thường làm đóng handle tài nguyên mà nó sở hữu (trừ những API/cấu hình yêu cầu giữ mở).

Ví dụ PowerShell chỉ dùng một **bộ nhớ đệm**, không tạo file:

```powershell
$stream = [System.IO.MemoryStream]::new()

try {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes('hello')
    $stream.Write($bytes, 0, $bytes.Length)
    "Length=$($stream.Length)"
}
finally {
    $stream.Dispose()
}
```

`try/finally` giúp `Dispose()` được gọi dù khối xử lý gặp lỗi theo cơ chế exception thông thường. Ví dụ này áp dụng cho PowerShell hỗ trợ cú pháp gọi constructor `.new()` (PowerShell 5 trở lên); trên môi trường cũ hơn có thể dùng `New-Object`. Trong ứng dụng thật, xử lý đồng thời stdout và stderr của tiến trình ngoài nếu redirect cả hai để tránh nguy cơ **deadlock do pipe đầy** khi đọc tuần tự một cách không phù hợp.

### 10.3. Mã thoát PowerShell và chương trình native

- `$LASTEXITCODE` giữ mã thoát gần nhất của ứng dụng native theo ngữ cảnh phù hợp; lưu nó **ngay sau** lệnh native.
- `$?` thể hiện trạng thái thành công của lệnh/pipeline PowerShell, thường là boolean chứ không phải một exit code số nguyên.
- `Write-Error` có thể tạo **non-terminating error**, không nhất thiết dừng script theo cách một exception sẽ làm. Chính sách `$ErrorActionPreference` và `-ErrorAction` có thể ảnh hưởng hành vi.

Không dùng `1>&-` của Bash để cố “đóng stdout” trong PowerShell: đó **không** phải thao tác đóng POSIX FD được định nghĩa tương ứng trong cú pháp luồng PowerShell.

## 11. Windows CMD: `NUL`, chuyển hướng và handle

Trong **`cmd.exe`**, ta thường dùng:

```bat
some_program.exe >NUL
some_program.exe >NUL 2>&1
some_program.exe <NUL
```

Các lệnh này chỉ có ý nghĩa nếu `some_program.exe` tồn tại. Trên Windows, `NUL` là tên thiết bị đặc biệt dùng làm sink hoặc nguồn EOF tương tự mục đích của `/dev/null` trên Unix-like.

- `>NUL`: chuyển stdout vào thiết bị `NUL`, **không đóng stdout**.
- `>NUL 2>&1`: chuyển cả stdout và stderr theo thứ tự chuyển hướng.
- `<NUL`: stdin nhận nguồn đọc trả EOF, không phải descriptor bị đóng.

Windows dùng hệ thống **HANDLE** và cơ chế handle inheritance ở lớp hệ điều hành; một chương trình C runtime có thể có khái niệm FD ánh xạ lên handle. Không coi cú pháp `n>&-` của Bash là cú pháp đóng handle portable trong CMD. Khi viết ứng dụng Windows, API mở/đóng handle và đối tượng stream/.NET mới là nơi cần quản lý vòng đời tài nguyên chủ động.

Nếu cần chạy một công việc không in đầu ra, ưu tiên **tùy chọn quiet của chương trình** hoặc redirection vào `NUL` theo mục đích, rồi kiểm tra `%ERRORLEVEL%` (với lưu ý mở rộng biến sớm trong batch có khối ngoặc).

## 12. An toàn: đóng descriptor không phải sandbox và không xóa dấu vết

Các rủi ro liên quan đến FD không chỉ là tiêu tốn tài nguyên:

- **Rò rỉ dữ liệu qua FD được kế thừa:** một tiến trình con có thể nhận đầu mối tới file/socket hoặc pipe mà nó không cần. Giới hạn việc kế thừa và đóng đầu mối không dùng ở lớp tạo tiến trình.
- **Dữ liệu có thể còn trong bộ đệm:** đóng FD hoặc gọi `close()` không đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ; còn liên quan đến buffering và, khi cần, `flush`/`fsync` hoặc cơ chế đồng bộ phù hợp.
- **Đóng nhầm stdout/stderr:** có thể che mất log, khiến ghi thất bại hoặc ảnh hưởng mã thoát. Không sử dụng việc đóng FD như biện pháp che giấu lỗi trong CI.
- **`/dev/null` và `NUL` không hạn chế quyền tiến trình:** chương trình vẫn có quyền filesystem/network theo tài khoản của nó.
- **FD số nguyên có thể được tái sử dụng:** đừng lưu số FD cũ rồi đóng lại khi một thành phần khác đã mở tài nguyên mới với cùng số.
- **Race khi kiểm tra đường dẫn:** tệp có thể đổi giữa kiểm tra và mở; với thao tác nhạy cảm, dùng API phù hợp, quyền tối thiểu, đường dẫn đáng tin và bảo vệ trước symlink.
- **Cleanup cần có chủ sở hữu:** ai mở FD phải xác định ai đóng; một bản sao chưa đóng có thể khiến pipe không báo EOF.
- **Không ghép dữ liệu người dùng thành câu lệnh shell:** đường dẫn chuyển hướng có thể chứa dấu cách/metacharacter; trong Bash luôn quote biến đường dẫn và tránh `eval`.

**Đóng descriptor là một thao tác quản lý tài nguyên**, không phải bằng chứng rằng dữ liệu đã biến mất hoặc ứng dụng đã thành công.

## 13. Quy trình chẩn đoán khi script treo hoặc mất log

1. **Xác nhận shell và tiến trình:** Bash/POSIX sh, PowerShell hay CMD? Có dùng shell con, pipeline, background job hoặc subprocess không?
2. **Xác định FD/luồng liên quan:** stdout, stderr, stdin, FD tự mở hoặc PowerShell stream logic?
3. **Phân biệt không có dữ liệu, EOF và FD đã đóng:** sink `/dev/null`, nguồn đọc `/dev/null`, pipe chưa hết writer và `EBADF` có hành vi khác nhau.
4. **Kiểm tra thứ tự redirection:** `>file 2>&1` khác `2>&1 >file`; `2>&1` sao chép đích tại thời điểm áp dụng.
5. **Tìm bản sao còn giữ tài nguyên:** `exec 3>&1`, tiến trình con kế thừa hoặc chương trình giữ đầu ghi pipe mở.
6. **Kiểm tra thời điểm đóng:** có `exec n>&-`/`exec n<&-` sau lần dùng cuối chưa? Có code path lỗi bỏ qua cleanup không?
7. **Xem dấu hiệu writer bị đóng đầu đọc:** `EPIPE`, `SIGPIPE`, pipeline với `head` và `pipefail`.
8. **Kiểm tra giới hạn và lỗi mở:** có lỗi quyền, đường dẫn không tồn tại hoặc “Too many open files” không?
9. **Giữ log và trạng thái:** thử nghiệm trước với tài nguyên vô hại; không đóng stderr khi cần chẩn đoán; lưu mã thoát chính xác ngay sau lệnh.
10. **Giảm số đầu mối cần quản lý:** nếu không cần FD giữ lâu, dùng redirection cho một lệnh thay vì `exec` mở FD vĩnh viễn trong shell.

## 14. Thực hành tự kiểm chứng

### Bài A — Đóng FD khác với gửi dữ liệu vào `/dev/null`

Trong Bash:

```bash
sh -c 'printf "hello\n"' > /dev/null
printf 'Sau redirect sang /dev/null\n'

(
  exec 3>&1
  exec 3>&-
  if printf 'x\n' >&3; then
    printf 'Bat ngo: ghi thanh cong\n'
  else
    printf 'Ghi FD 3 da dong that bai\n'
  fi
)
```

Giải thích vì sao lệnh đầu có thể ghi thành công mà không hiện nội dung, còn ghi vào FD 3 sau khi đóng có thể thất bại. Tại sao đóng FD không phải “bỏ đầu ra một cách an toàn” cho mọi ứng dụng?

### Bài B — Thứ tự chuyển hướng

Chạy trong Bash:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null 2>&1
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
```

Hãy dự đoán đầu ra nào còn thấy ở terminal. Vẽ trạng thái FD 1 và FD 2 **sau từng thao tác chuyển hướng**, không chỉ nhìn kết quả cuối.

### Bài C — FD sao chép vẫn còn sau khi đóng bản gốc

```bash
(
  exec 3>&1
  exec 1>&-
  printf 'Thong bao qua FD3\n' >&3
  exec 3>&-
)
```

Vì sao `printf` qua FD 3 vẫn hoạt động sau `exec 1>&-`? Đóng FD 3 có làm stdout của shell cha mất đi không?

### Bài D — EOF và đầu ghi pipe còn tồn tại

Giả sử reader đang chờ EOF của một pipe. Writer chính đã đóng đầu ghi, nhưng một tiến trình con vẫn giữ bản sao đầu ghi do được kế thừa. Hãy giải thích vì sao reader chưa nhận EOF và xác định tiến trình nào phải đóng FD nào. Phân biệt tình huống này với reader đã chủ động đóng đầu đọc dẫn tới broken pipe.

### Bài E — Luồng PowerShell và CMD

Trong PowerShell:

```powershell
Write-Output 'OK' > $null
Write-Error 'BAD' 2> $null
```

Trong CMD (chỉ khi có chương trình cần chạy):

```bat
some_program.exe >NUL 2>&1
```

Vì sao hai ví dụ trên thường dùng để **bỏ dữ liệu đầu ra**, nhưng không nên diễn giải đơn giản thành “đóng FD 1/2 của kernel”? Nếu ứng dụng trả mã lỗi, bạn sẽ kiểm tra `$LASTEXITCODE` hoặc `%ERRORLEVEL%` như thế nào và tại sao không được suy ra thành công chỉ vì màn hình không có log?

### Bài F — Phạm vi và cleanup của FD tự mở

Chạy ví dụ `exec {log_fd}` trong phần 6 trên Bash có `mktemp`. Xác định: thời điểm mở descriptor, thời điểm đóng, thời điểm file tạm được xóa. Thử mô tả điều gì xảy ra nếu script gặp lỗi và thoát trước khi đóng FD, nhưng `trap EXIT` vẫn có cơ hội chạy. Vì sao không được dựa hoàn toàn vào trap nếu tiến trình bị `SIGKILL`?

**Kết quả cần đạt:** người học phân biệt được **descriptor, tài nguyên mở, EOF và lỗi ghi**, dùng đúng toán tử đóng FD trong Bash, biết ảnh hưởng của `exec`, nhân bản và thứ tự chuyển hướng, tránh rò rỉ đầu mối pipe/file, đồng thời hiểu rằng PowerShell stream và Windows handle không đồng nhất với POSIX FD. Những nguyên tắc này giúp script quản lý tiến trình, pipeline và mã thoát một cách an toàn, dễ kiểm tra.
