# Đọc dữ liệu từ bàn phím, tệp và đầu vào chuẩn

Một script Ubuntu có thể nhận cùng loại dữ liệu từ người gõ ở terminal, từ một tệp hoặc từ stdout của lệnh khác. Bash cho phép giữ phần xử lý chung và thay nguồn đọc bằng redirection hoặc pipeline. Muốn làm đúng, cần biết stdin đang trỏ tới đâu, `read` giữ hay biến đổi những ký tự nào và mã kết thúc của nó nói gì về một lần đọc.

Bài thuộc chương Script Bash, dùng **Bash trên Ubuntu**. Các ví dụ đọc văn bản thuần không có byte NUL, giữ ranh giới dòng và dùng dữ liệu tự tạo trong thư mục tạm. Chúng không sửa cấu hình hệ thống, gọi dịch vụ mạng hay thực thi nội dung đã đọc như mã shell. `mapfile`, tùy chọn mở rộng của read và các mảng trong bài dành cho Bash, không mặc định có cùng hành vi trong `/bin/sh`.

## 1. Stdin là một luồng, không đồng nghĩa bàn phím

Mỗi tiến trình thường có ba file descriptor chuẩn:

| Descriptor | Tên | Vai trò thường gặp |
| ---: | --- | --- |
| 0 | stdin | Dữ liệu đầu vào |
| 1 | stdout | Kết quả đầu ra |
| 2 | stderr | Chẩn đoán và thông báo điều khiển |

Trong một terminal tương tác, stdin có thể nối với terminal để người dùng gõ. Khi chạy `command < file`, shell mở tệp làm stdin cho lệnh. Khi chạy `producer | command`, stdout của producer trở thành stdin của command.

```text
Bàn phím qua terminal ─┐
Tệp qua < file ────────┼──> stdin của lệnh đọc ──> xử lý văn bản
Lệnh khác qua pipe ────┘
```

Đoạn mã đọc stdin không cần tự biết mọi chi tiết của nguồn đó, nhưng nguồn khác nhau có thể có hành vi chờ khác nhau. Một tệp thường đã hết thì cho EOF; một pipe còn phía ghi mở có thể tiếp tục làm lệnh đọc chờ dữ liệu.

Redirection là cú pháp shell, không phải tên một tệp được gửi vào làm dữ liệu:

```bash
wc -l < notes.txt
printf '%s\n' 'notes.txt' | wc -l
```

Lệnh đầu đếm newline trong nội dung tệp. Lệnh sau chỉ đếm dòng chứa tên notes.txt. Pipe không tự yêu cầu công cụ mở tên đường dẫn được truyền trong luồng.

Tương tự, đối số của script và stdin là hai kênh riêng. `$1` có thể là đường dẫn nguồn, nhưng chỉ sau khi script mở hoặc redirection tệp đó thì read mới đọc nội dung. Không tự biến dữ liệu stdin thành danh sách đối số rồi để shell phân tích lại.

## 2. read gán dữ liệu cho biến của shell hiện tại

Ví dụ nhập một tên tại terminal:

```bash
printf '%s' 'Nhap nhan lab: ' >&2
if IFS= read -r lab_label; then
    printf 'label=<%s>\n' "$lab_label"
else
    printf '%s\n' 'Khong doc duoc mot dong hoan chinh' >&2
fi
```

Read là builtin của Bash, nên có thể gán biến `lab_label` ngay trong shell đang thực hiện nó. Viết tên biến sau read, không viết `$lab_label` ở vị trí đích nhận.

Hai lựa chọn quan trọng:

- `IFS=` đặt quy tắc tách trường rỗng cho lần gọi read này, giúp không bỏ khoảng trắng đầu/cuối khi đọc cả dòng vào biến.
- `-r` giữ backslash như dữ liệu, không cho nó làm escape hoặc nối dòng.

Read bỏ delimiter kết thúc, mặc định là newline. Vì thế biến chứa nội dung dòng mà không có LF cuối. “Giữ nguyên dòng” trong bài có nghĩa giữ các ký tự nội dung của văn bản không NUL theo cách đó, không phải giữ mọi byte nhị phân hay cả delimiter.

Bash read có thể bỏ qua byte NUL theo chế độ của nó, và biến shell không phù hợp chứa NUL. Không dùng một vòng read như công cụ sao chép ảnh, tệp nén hay mọi dữ liệu byte tùy ý.

### Enter trên dòng trống vẫn có thể là thành công

Nếu người học chỉ nhấn Enter, read nhận một dòng rỗng hoàn chỉnh và thường trả 0; `lab_label` là chuỗi rỗng. Không gõ dữ liệu và gặp EOF là trạng thái khác.

Trong terminal ở chế độ thông thường, Ctrl+D khi bộ đệm nhập đang rỗng có thể khiến lần đọc nhận EOF. Ctrl+D không phải một byte EOF được lưu trong tệp. Nếu đang có ký tự chưa gửi, hành vi của tổ hợp đó còn phụ thuộc cơ chế terminal.

Read trả khác 0 khi gặp EOF trước khi hoàn thành lần đọc, hết timeout hoặc gặp một số lỗi như descriptor/biến đích không hợp lệ. Không diễn giải mọi mã khác 0 là “người dùng nhập sai giá trị”. Quy tắc tùy chọn và trạng thái được mô tả trong [Bash manual về builtins](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html).

## 3. Tách việc đọc thành công khỏi việc dữ liệu hợp lệ

Một dòng đọc được chưa chắc là số hợp lệ. Ví dụ chỉ nhận số giây gồm 1–4 chữ số rồi giới hạn 1–3600:

```bash
printf '%s' 'Nhap so giay 1..3600: ' >&2
if IFS= read -r lab_seconds_raw; then
    if [[ $lab_seconds_raw =~ ^[0-9]{1,4}$ ]]; then
        lab_seconds=$((10#$lab_seconds_raw))
        if (( lab_seconds >= 1 && lab_seconds <= 3600 )); then
            printf 'seconds=%s\n' "$lab_seconds"
        else
            printf '%s\n' 'So nam ngoai khoang cho phep' >&2
        fi
    else
        printf '%s\n' 'Can mot chuoi 1..4 chu so thap phan' >&2
    fi
else
    printf '%s\n' 'Khong co dong nhap hoan chinh' >&2
fi
```

Giới hạn chiều dài và kiểm tra chữ số trước khi đưa vào số học. `10#` chọn cơ số thập phân cho chuỗi như `0008`; nó không tự kiểm tra chuỗi tùy ý hoặc làm mọi biểu thức trở thành dữ liệu an toàn.

Không dùng eval, source hay `bash -c "$lab_seconds_raw"` để xử lý dữ liệu nhập. Người nhập đang cung cấp giá trị theo hợp đồng của script, không cung cấp mã cần chạy.

Các câu hỏi khi thiết kế giao diện nhập:

1. Chuỗi rỗng có hợp lệ không, hay có giá trị mặc định?
2. EOF có nghĩa hủy, kết thúc bình thường hay thiếu dữ liệu bắt buộc?
3. Có cần giới hạn thời gian chờ không?
4. Script có được dùng trong pipeline hoặc cron, nơi không có người trả lời không?

Giá trị mặc định phải được chọn sau khi phân biệt các trạng thái đó. Đừng coi timeout, EOF và một Enter chủ động là ba cách đồng ý cùng một thao tác.

## 4. Chuẩn bị tệp mẫu giữ khoảng trắng, backslash và dòng cuối

Tạo thư mục mới:

```bash
lab_input_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_input_dir"
```

Chỉ tiếp tục khi lệnh thành công; giữ biến trong cùng Bash. Tạo dữ liệu:

```bash
printf '%s\n' \
  'alpha' \
  '  padded value  ' \
  'C:\lab\report.txt' \
  '' \
  '# ordinary data' > "$lab_input_dir/lines.txt"

printf '%s' 'last-without-newline' >> "$lab_input_dir/lines.txt"
```

Tệp có sáu bản ghi logic muốn xử lý:

| Vị trí | Nội dung |
| ---: | --- |
| 1 | `alpha` |
| 2 | Hai dấu cách, `padded value`, hai dấu cách |
| 3 | `C:\lab\report.txt` với các backslash literal |
| 4 | Chuỗi rỗng |
| 5 | `# ordinary data` |
| 6 | `last-without-newline`, không có LF cuối |

Có năm byte LF, nên `wc -l` cho 5 dù người học muốn xử lý sáu bản ghi logic:

```bash
wc -l < "$lab_input_dir/lines.txt"
sed -n 'l' "$lab_input_dir/lines.txt"
```

Lệnh sed ở đây giúp quan sát ký tự, không sửa tệp. Một dòng bắt đầu bằng `#` trong dữ liệu không tự là comment của Bash. Nội dung chỉ thành mã nếu người viết cố ý đưa nó qua một cơ chế phân tích/thực thi khác.

Tên chứa `C:\...` cũng chỉ là dữ liệu mẫu, không yêu cầu tạo đường dẫn Windows trên Ubuntu. Read không tự mở một đường dẫn tìm thấy trong dòng.

## 5. Đọc cả tệp bằng while read

Mẫu cơ bản cho các dòng có LF kết thúc:

```bash
lab_count=0
while IFS= read -r lab_line; do
    lab_count=$((lab_count + 1))
    printf '[%s]=<%s>\n' "$lab_count" "$lab_line"
done < "$lab_input_dir/lines.txt"
printf 'count=%s\n' "$lab_count"
```

Read nhận lần lượt mỗi dòng từ descriptor 0 của vòng lặp. `done < file` mở tệp làm nguồn cho **toàn vòng lặp**, không mở lại tệp từ đầu ở mỗi lần read.

Trong mẫu này, dòng cuối không có newline làm read trả khác 0 dù đã gán phần dữ liệu còn lại vào `lab_line`. Điều kiện while thất bại nên thân vòng lặp không chạy cho phần đó: chỉ có năm bản ghi được xử lý.

Để giữ phần cuối không rỗng ở EOF của văn bản:

```bash
lab_count=0
lab_line=''
while IFS= read -r lab_line || [[ -n $lab_line ]]; do
    lab_count=$((lab_count + 1))
    printf '[%s]=<%s>\n' "$lab_count" "$lab_line"
done < "$lab_input_dir/lines.txt"
printf 'count=%s\n' "$lab_count"
```

Kết quả cuối là `count=6`. Dòng 2 vẫn có khoảng trắng, dòng 3 vẫn có backslash, dòng 4 được in thành `<>`, dòng 5 vẫn là text có dấu `#`.

Phần `|| [[ -n $lab_line ]]` cho phép xử lý dữ liệu đã nhận dù read chưa gặp delimiter. Nó không tạo thêm một dòng rỗng giả ở cuối tệp chỉ vì tệp kết thúc bằng newline.

Đây là mẫu xử lý **văn bản theo dòng trong điều kiện đọc bình thường**, không phải cơ chế phân biệt mọi lỗi I/O với EOF: read có thể trả khác 0 vì lý do khác, và phần dữ liệu dở có thể vẫn được gán. Khi nguồn có yêu cầu phát hiện lỗi vận hành đầy đủ, cần thiết kế kênh trạng thái và công cụ đọc phù hợp, không báo “đã đọc toàn bộ không lỗi” chỉ từ việc vòng lặp dừng.

## 6. Vì sao không dùng for qua command substitution?

Mẫu thường gặp nhưng không giữ dòng:

```text
for line in $(cat file); do ...; done
```

Command substitution loại newline cuối; sau đó word splitting và globbing có thể làm mỗi dòng thành nhiều từ hoặc mở các dấu wildcard. Dòng rỗng mất ranh giới; khoảng trắng có thể biến mất; tên chứa dấu `*` có thể thành danh sách tên khác.

Thêm quote quanh toàn substitution lại tạo một chuỗi duy nhất, không tự phục hồi nhiều dòng như nhiều phần tử. Sửa từ cách đọc: dùng `while IFS= read -r` khi cần xử lý tuần tự, hoặc mapfile khi cần giữ các dòng trong mảng.

Cũng không viết:

```text
while IFS= read -r line < file; do ...; done
```

Redirection gắn riêng vào mỗi lệnh read có thể mở tệp lại từ đầu mỗi lần, làm lặp mãi dòng đầu. Đặt `< file` sau done hoặc quản lý một descriptor đã mở cho cả vòng.

`read` không có tên tệp đầu vào ở cuối cú pháp giống cat. Dòng `read -r file.txt` không có nghĩa mở file.txt; nó đang đưa một tên không phù hợp vào vị trí biến đích. Dùng redirection hoặc `-u` để chọn nguồn.

## 7. Pipeline có thể làm biến của vòng lặp không giữ được

```bash
lab_count=0
printf '%s\n' 'one' 'two' |
  while IFS= read -r lab_line; do
      lab_count=$((lab_count + 1))
  done
printf 'outside count=%s\n' "$lab_count"
```

Trong Bash tương tác thông thường, vòng lặp ở phía pipeline chạy trong môi trường con, nên bên ngoài vẫn thấy count bằng 0. Việc đếm bên trong không sai; trạng thái không tự truyền ngược về shell cha.

Bash có ngoại lệ liên quan lastpipe và job control. Không xây một script phụ thuộc việc môi trường cá nhân đã bật một tùy chọn đặc biệt mà không thể hiện yêu cầu đó.

Với tệp, đặt redirection lên vòng lặp như phần trước để vòng chạy trong shell hiện tại theo cách gọi thông thường. Khi nguồn là lệnh, process substitution có thể giữ vòng ở shell hiện tại:

```bash
lab_count=0
while IFS= read -r lab_line; do
    lab_count=$((lab_count + 1))
done < <(printf '%s\n' 'one' 'two')
printf 'outside count=%s\n' "$lab_count"
```

Kết quả là 2. Dấu `< <(...)` gồm redirection đầu vào và process substitution, không phải hai dấu `<` liền thành here-document.

Tuy nhiên, cách này không tự đưa exit status của producer thành mã của vòng lặp. Nếu producer thất bại hoặc tạo một phần dữ liệu, không được suy “vòng lặp kết thúc” là producer thành công. Với nguồn cần kiểm tra chặt, có thể tạo tệp trung gian và chỉ đọc sau khi producer thành công, hoặc thiết kế quản lý tiến trình/trạng thái riêng.

Các quy tắc về môi trường pipeline và mã kết thúc được nêu trong [Bash manual về Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html). Giữ được biến và phát hiện đủ lỗi producer là hai yêu cầu khác nhau.

## 8. Đọc nhiều trường khi định dạng cho phép

Khi cần tách theo khoảng trắng, dùng read với nhiều biến có thể là chủ đích:

```bash
read -r lab_service lab_requests lab_rest <<'LAB_ROW'
web 120 two remaining words
LAB_ROW

printf 'service=<%s> requests=<%s> rest=<%s>\n' \
  "$lab_service" "$lab_requests" "$lab_rest"
```

Trong điều kiện IFS khoảng trắng thông thường, biến cuối nhận phần còn lại thay vì báo “thừa trường”. Vì vậy có ba biến đích không chứng minh dữ liệu chỉ có ba trường. Dùng kiểm tra cấu trúc phù hợp nếu cần đúng số cột.

Đọc thành mảng theo khoảng trắng:

```bash
IFS=' ' read -r -a lab_words <<'LAB_WORDS'
Ubuntu Server 24
LAB_WORDS
printf 'words=%s\n' "${#lab_words[@]}"
```

Mảng có ba phần tử: Ubuntu, Server và 24. Đây là tách từ, không hiểu Ubuntu Server là một tên sản phẩm cần giữ một phần tử. `-a` gán vào mảng chỉ số; khi cần giữ toàn dòng thì dùng một biến với IFS rỗng.

### Dấu phân cách rõ không có nghĩa parser đầy đủ

```bash
IFS=':' read -r lab_user lab_id lab_note <<'LAB_COLON'
labuser:1001:demo account
LAB_COLON
```

Cách này phù hợp dòng mẫu có ba trường dùng dấu hai chấm và không có quy tắc escape. Nó không tự xác minh ID là số hoặc xử lý mọi dữ liệu có dấu hai chấm trong giá trị.

`IFS=, read ...` không phải parser CSV tổng quát: quote, dấu phẩy trong quote và bản ghi nhiều dòng cần công cụ hiểu định dạng. IFS cũng có quy tắc riêng cho whitespace, nên TSV có trường rỗng cần được xử lý có chủ đích; không mặc định hai tab liên tiếp luôn tạo một ô rỗng được giữ đúng trong mọi mẫu read.

Chỉ chọn tách trường khi hợp đồng đầu vào đã rõ. Nếu chưa biết định dạng, đọc nguyên dòng trước để quan sát; đừng làm mất thông tin rồi tìm cách ghép lại.

## 9. Here-document và here-string là nguồn đọc do shell chuẩn bị

### Here-document cho nhiều dòng

```bash
while IFS= read -r lab_line; do
    printf '<%s>\n' "$lab_line"
done <<'LAB_INPUT'
Ubuntu Server
$HOME is literal here
LAB_INPUT
```

Delimiter được quote nên nội dung không mở rộng `$HOME` hay chạy command substitution trước khi đến stdin. Dòng kết thúc là `LAB_INPUT` riêng, không kèm nháy hoặc khoảng trắng thừa trong cách viết này.

Nếu bỏ quote trên delimiter, Bash có thể mở rộng biến và chạy substitution trong phần nội dung. Chọn có chủ đích khi tạo dữ liệu mẫu hoặc template, thay vì đồng nhất mọi here-document với một đoạn text literal.

### Here-string thêm một newline

```bash
lab_text='Ubuntu Server'
IFS= read -r lab_line <<< "$lab_text"
printf '<%s>\n' "$lab_line"
```

`<<<` đưa kết quả mở rộng của từ vào stdin và thêm newline. Nó tiện để đưa một giá trị vào một lệnh đọc, nhưng không phải cơ chế giữ nguyên byte của một chuỗi không LF.

Nếu biến chứa nhiều dòng, một lần read chỉ đọc tới delimiter đầu tiên; các dòng còn lại không tự trở thành phần của biến nhận. Để xử lý nhiều dòng, dùng vòng đọc hoặc mapfile theo yêu cầu.

Các nguồn này không phải tệp lưu bền trên đĩa do người học cần đặt tên. Cách shell chuẩn bị và nối chúng vào stdin được mô tả trong [Bash manual về Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).

Không dùng here-string như một cách “khôi phục nguyên tệp” sau `$(cat file)`: substitution đã bỏ newline cuối trước khi here-string thêm một newline khác. Dữ liệu có thể thay đổi ngay cả khi một ví dụ ngắn trông giống nhau trên màn hình.

## 10. mapfile: đọc các dòng vào mảng

Khi cần truy cập lại nhiều dòng của một tệp nhỏ:

```bash
if mapfile -t lab_lines < "$lab_input_dir/lines.txt"; then
    printf 'elements=%s\n' "${#lab_lines[@]}"
    for lab_index in "${!lab_lines[@]}"; do
        printf '[%s]=<%s>\n' "$lab_index" "${lab_lines[$lab_index]}"
    done
else
    printf '%s\n' 'Khong nap duoc dau vao vao mang' >&2
fi
```

Với tệp mẫu, có sáu phần tử ở chỉ số 0–5. Dòng rỗng ở vị trí 4 của tệp thành một phần tử chuỗi rỗng; dòng cuối không LF vẫn thành phần tử cuối.

`-t` bỏ delimiter cuối của mỗi dòng đã đọc, mặc định là newline. Không có `-t`, các dòng hoàn chỉnh có thể giữ newline trong phần tử; điều này khác với cách read thông thường bỏ delimiter.

Mapfile cũng có tên đồng nghĩa `readarray`. Nó không có trong mọi shell; kiểm tra bằng `help mapfile` trên Bash của máy đích khi dùng các tùy chọn ngoài ví dụ.

Không cần cộng thêm `IFS=` hoặc `-r` như read: mapfile không tách các dòng thành từ theo IFS và không xử lý backslash theo cùng cơ chế read mặc định. Tuy nhiên, Bash variables vẫn không phải vùng chứa binary NUL tổng quát.

### Khi nào không nên nạp hết vào mảng?

Mapfile giữ dữ liệu trong bộ nhớ. Một tệp danh sách nhỏ có thể phù hợp, còn log nhiều gigabyte thường nên được xử lý tuần tự bằng công cụ dòng/awk hoặc cơ chế chuyên dụng.

Tệp rỗng có thể cho mảng không có phần tử mà lệnh vẫn thành công. “Không có dữ liệu” có hợp lệ không là quy tắc của ứng dụng, không phải lỗi tự động của mapfile.

Với nguồn từ lệnh, dạng `mapfile -t array < <(producer)` cũng không tự phản ánh status producer ở status mapfile. Những giới hạn về kênh trạng thái vẫn tồn tại dù cách giữ dòng đã đúng.

## 11. Khi lệnh trong vòng lặp cũng đọc stdin

Mẫu `while read ...; do some_command; done < file` cho cả vòng lặp một nguồn stdin. Lệnh bên trong có thể kế thừa và đọc luôn phần dữ liệu mà read dự định đọc tiếp. Kết quả là các dòng bị bỏ qua hoặc vòng kết thúc sớm.

Ví dụ thực tế thường gặp khi gọi một chương trình tương tác hoặc một lệnh kết nối từ xa trong vòng. Cách sửa phụ thuộc công cụ: có thể truyền tùy chọn không đọc stdin của lệnh đó, hoặc nối stdin của nó với `/dev/null` khi công việc thật sự không cần đầu vào.

Không chuyển mọi lệnh sang `/dev/null` theo thói quen: một chương trình cần dữ liệu từ stdin sẽ nhận EOF và có thể không làm đúng việc.

### Dành descriptor riêng cho dữ liệu

Thử trong subshell để giới hạn vòng đời descriptor:

```bash
(
    if ! exec {lab_data_fd}< "$lab_input_dir/lines.txt"; then
        printf '%s\n' 'Khong mo duoc tep du lieu' >&2
        exit 1
    fi

    lab_line=''
    while IFS= read -r -u "$lab_data_fd" lab_line || [[ -n $lab_line ]]; do
        printf 'data=<%s>\n' "$lab_line"
    done

    exec {lab_data_fd}<&-
)
```

Bash chọn một số descriptor và gán vào `lab_data_fd`; `-u` yêu cầu read dùng descriptor đó thay vì stdin. Lệnh exec ở đây chỉ mở/đóng descriptor trong môi trường hiện tại, không thay shell bằng một chương trình khác.

Đọc qua descriptor riêng giúp không phải dùng descriptor 0 cho cả dữ liệu và tương tác. Những lệnh con vẫn có thể kế thừa descriptor đang mở; nếu dữ liệu nhạy cảm hoặc cần cách ly tài nguyên, phải quản lý cả việc kế thừa theo thiết kế cụ thể.

Luôn đóng descriptor khi không còn cần. Trong ví dụ, subshell kết thúc cũng giới hạn ảnh hưởng ra phiên ngoài; nếu mở trong một script chạy lâu thì cần xử lý những nhánh kết thúc sớm và dọn tài nguyên thích hợp.

## 12. Prompt chỉ dành cho người dùng không nên làm bẩn stdout

Một bộ lọc nhận stdin thường cần stdout chỉ chứa kết quả. Viết `printf 'Nhap du lieu...'` vào stdout có thể làm thông báo bị trộn vào báo cáo hoặc dữ liệu pipeline.

Khi thật sự tương tác, gửi prompt sang stderr:

```bash
printf '%s' 'Nhap ghi chu: ' >&2
IFS= read -r lab_note
```

Bash có dạng tiện dụng:

```bash
IFS= read -r -p 'Nhap ghi chu: ' lab_note
```

`-p` in prompt theo điều kiện terminal mà Bash quy định; nó không đổi nguồn đọc thành bàn phím nếu stdin đang là tệp hoặc pipe. Một script hỏi theo cách này trong chế độ batch có thể đọc mất dòng dữ liệu thay vì nhận câu trả lời từ người dùng.

Kiểm tra stdin có phải terminal:

```bash
if [[ -t 0 ]]; then
    printf '%s\n' 'stdin dang noi voi terminal' >&2
else
    printf '%s\n' 'stdin khong phai terminal: co the la tep hoac pipe' >&2
fi
```

`-t 0` nói về descriptor 0, không chứng minh toàn bộ chương trình có hoặc không có controlling terminal. Một script có stdin là pipe vẫn có thể đang được khởi chạy từ một terminal.

Nếu một thao tác được thiết kế bắt buộc tương tác độc lập với stdin, `/dev/tty` có thể là kênh tới controlling terminal. Ví dụ chỉ chọn một nhãn, không thực hiện thao tác xóa/cài đặt:

```bash
(
    if ! exec {lab_tty_fd}<> /dev/tty; then
        printf '%s\n' 'Khong co terminal tuong tac; can truyen gia tri qua tham so' >&2
        exit 2
    fi

    printf '%s' 'Chon nhan lab: ' >&"$lab_tty_fd"
    if IFS= read -r -u "$lab_tty_fd" lab_choice; then
        printf 'choice=<%s>\n' "$lab_choice"
    else
        printf '%s\n' 'Khong nhan duoc lua chon hoan chinh' >&2
    fi
    exec {lab_tty_fd}>&-
)
```

Môi trường CI, cron, dịch vụ hoặc một số phiên SSH không có controlling terminal. Không làm script batch bắt buộc mở `/dev/tty` để xác nhận một việc vốn đã được diễn đạt bằng đối số. Thiết kế chế độ tương tác và chế độ tự động rõ ràng ngay từ đầu.

## 13. Timeout, nhập im lặng và số ký tự

Những tùy chọn read thường gặp:

| Tùy chọn | Ý định |
| --- | --- |
| `-r` | Không dùng backslash làm escape |
| `-p PROMPT` | Prompt theo cơ chế terminal của read |
| `-t SECONDS` | Giới hạn thời gian hoàn thành lần đọc ở nguồn có hỗ trợ |
| `-s` | Không echo ký tự khi đọc từ terminal |
| `-n N` | Dừng sau số ký tự quy định hoặc delimiter thích hợp |
| `-u FD` | Chọn descriptor đầu vào |
| `-a ARRAY` | Tách và gán vào mảng chỉ số |
| `-d DELIM` | Đổi delimiter kết thúc |

Timeout chỉ có tác dụng ở những loại nguồn thích hợp như terminal/pipe, không phải một đồng hồ giới hạn mọi lần đọc tệp thường. Khi timeout, read có thể giữ phần dữ liệu đã nhận, nên biến khác rỗng chưa chứng minh người dùng hoàn tất một dòng.

Ví dụ tại terminal, chỉ báo trạng thái chứ không tự thực hiện một lựa chọn:

```bash
printf '%s' 'Nhap nhan trong 10 giay: ' >&2
if IFS= read -r -t 10 lab_timed_label; then
    printf 'complete=<%s>\n' "$lab_timed_label"
else
    lab_read_rc=$?
    printf 'Khong hoan thanh dong, status=%s\n' "$lab_read_rc" >&2
fi
```

Trong Bash, timeout có thể cho mã lớn hơn 128. Giữ status ngay sau read nếu cần phân loại; một lệnh printf xen giữa sẽ thay `$?`. Không coi phần nhập dở là đồng ý hoặc tự dùng giá trị mặc định có tác dụng vận hành.

`-s` chỉ giảm việc echo tại terminal, không mã hóa dữ liệu, không ngăn biến bị lộ qua debug/trace hoặc việc tự in sau đó. Nếu thử, chỉ dùng chuỗi giả và không bật trace để quan sát dữ liệu bí mật.

`-n 1` có thể hữu ích cho menu một phím, nhưng newline và ký tự còn trong bộ đệm có thể ảnh hưởng lần đọc tiếp. Khi chỉ cần một câu trả lời yes/no, đọc trọn dòng rồi kiểm tra một tập giá trị cho phép thường dễ giải thích hơn ghép nhiều lần đọc ký tự.

Các tùy chọn này không thay yêu cầu xác minh dữ liệu. Đọc được ba ký tự chưa có nghĩa đó là một mã hợp lệ, và nhập im lặng chưa có nghĩa giá trị được bảo vệ ở các bước xử lý sau.

## 14. Đường dẫn tùy ý cần ranh giới khác newline

Một tệp Linux có thể có dấu cách, tab hoặc newline trong tên. Vì thế danh sách đường dẫn phân cách bằng newline không biểu diễn được mọi tên một cách không nhập nhằng.

Với một quy trình biết đầu vào là tên tệp, có thể dùng NUL làm delimiter giữa tên:

```bash
while IFS= read -r -d '' lab_path; do
    printf 'path=<%s>\n' "$lab_path"
done < <(find "$lab_input_dir" -maxdepth 1 -type f -print0)
```

`find -print0` kết thúc từng tên bằng NUL; `read -d ''` dùng delimiter NUL theo Bash. NUL chỉ đóng vai trò phân cách, không được lưu vào biến. Đầu ra printf vẫn có thể hiển thị khó đọc nếu tên chứa newline; nó chỉ minh họa rằng dữ liệu đã đi vào biến đúng ranh giới.

Không thay `-print0` thành `-print` mà giữ `read -d ''`: hai phía sẽ không còn cùng hợp đồng. Cũng không lưu toàn bộ luồng NUL qua command substitution trong một biến Bash.

Ví dụ dùng process substitution nên vẫn phải nhớ giới hạn về status của find. Việc giữ đúng tên và việc xác nhận toàn cây đã được tìm không lỗi là hai yêu cầu riêng. Nếu chỉ muốn gọi một chương trình cho từng tệp, `find -exec ... {} +` có thể tránh bước chuyển danh sách qua text, tùy công việc.

Bài chính đọc bản ghi văn bản, không yêu cầu mọi dữ liệu phải đổi sang NUL. Chọn delimiter theo cấu trúc dữ liệu, thay vì áp một mẫu read cho cả log và tên tệp tùy ý.

## 15. CRLF, encoding và dữ liệu lớn

Read với delimiter LF bỏ LF nhưng có thể giữ CR đứng trước trong tệp CRLF. Một dòng nhìn như `PORT=80` thực tế có thể là `PORT=80` cộng CR; phép so sánh chuỗi chính xác sẽ khác.

Nếu đã xác nhận tệp là văn bản có CRLF và yêu cầu chuẩn hóa, chuyển sang một tệp mới bằng công cụ phù hợp rồi đọc bản mới. Không tự xóa mọi `\r` từ mọi dòng: CR có thể có ý nghĩa riêng trong một định dạng khác.

Cũng không xóa byte `00` để “đọc được UTF-16”. Cần giải mã từ encoding nguồn đã biết sang encoding ứng dụng yêu cầu, rồi mới áp mẫu đọc dòng UTF-8. IFS rỗng và `-r` không thực hiện chuyển bảng mã.

Với UTF-8, read lấy nội dung nhưng không tự chuẩn hóa Unicode hoặc kiểm tra mọi giá trị theo ngữ nghĩa. Terminal có thể vẽ sai do font dù byte đúng; xử lý theo dòng không sửa lớp hiển thị.

Một vòng đọc từng dòng không giữ toàn tệp trong bộ nhớ như mapfile, nhưng một dòng đơn cực dài vẫn là một giá trị lớn. Với log rất lớn, dữ liệu nhị phân hoặc yêu cầu tốc độ cao, cân nhắc awk, công cụ xử lý luồng hoặc thư viện phù hợp thay vì mặc định Bash là bộ xử lý tối ưu.

Đầu vào đang thay đổi cũng cần hợp đồng: tệp có thể được ghi tiếp, xoay log hoặc bị thay thế trong lúc đọc. Mẫu đọc một tệp tĩnh tới EOF không tự biến thành trình theo dõi log liên tục như `tail -f`.

## 16. Script hoàn chỉnh: nhận tệp hoặc stdin và đánh số dòng

### Hợp đồng của ví dụ

Script nhận tối đa một đối số:

- Không có đối số, hoặc đối số `-`: đọc stdin.
- Một đường dẫn khác `-`: đọc tệp thường đó.
- Dữ liệu là văn bản theo dòng, không có NUL; phần cuối không LF vẫn được xử lý nếu còn dữ liệu.
- Dòng rỗng, dấu cách, backslash và dòng bắt đầu `#` đều là dữ liệu, không có quy tắc bỏ comment.
- Stdout chứa các bản ghi đã đánh số; stderr có thống kê hoặc chẩn đoán.

Đây là bộ đọc cho dữ liệu lab, không sửa nguồn, không thực thi nội dung và không làm bộ đoán encoding. Nó xử lý EOF văn bản thông thường; không được dùng để chứng minh mọi lỗi I/O có thể xảy ra đã được phân biệt với EOF.

### Tạo script trong lab

```bash
cat > "$lab_input_dir/number-lines.sh" <<'BASH_SCRIPT'
#!/bin/bash

lab_number_stream() {
    local lab_line=''
    local lab_records=0
    local lab_empty=0

    while IFS= read -r lab_line || [[ -n $lab_line ]]; do
        lab_records=$((lab_records + 1))
        if [[ -z $lab_line ]]; then
            lab_empty=$((lab_empty + 1))
        fi
        printf '%d:<%s>\n' "$lab_records" "$lab_line" || return 1
    done

    printf 'records=%d empty=%d\n' "$lab_records" "$lab_empty" >&2
}

if (( $# > 1 )); then
    printf 'Cach dung: bash %s [file|-]\n' "$0" >&2
    exit 2
fi

lab_source=${1--}

if [[ $lab_source == '-' ]]; then
    lab_number_stream
else
    if [[ ! -f $lab_source ]]; then
        printf 'Can mot tep thuong: %s\n' "$lab_source" >&2
        exit 2
    fi
    lab_number_stream < "$lab_source"
fi
BASH_SCRIPT
```

`${1--}` dùng giá trị `-` khi chưa có đối số đầu tiên. Nếu người gọi truyền một đối số rỗng rõ ràng, script không tự đổi nó thành stdin; kiểm tra đường dẫn sẽ từ chối nó.

`-f` giới hạn nhánh đường dẫn vào tệp thường, không tự bảo đảm mở/đọc sẽ thành công ở thời điểm sau đó. Redirection thực vẫn có thể báo lỗi quyền hoặc đường dẫn thay đổi. Dùng status của cả lần chạy, không chỉ nhìn các dòng stdout đã xuất hiện.

Mỗi printf gửi bản ghi có kiểm tra thất bại ghi trong thân hàm. Nó không tạo rollback cho đầu ra đã gửi và không biến ví dụ thành một giao thức kiểm tra dữ liệu từ đầu đến cuối. Khi cần khả năng phát hiện cắt luồng hoặc đủ số lượng, phải bổ sung số bản ghi/độ dài/checksum đáng tin theo yêu cầu nguồn.

### Chạy từ tệp

```bash
bash -n "$lab_input_dir/number-lines.sh" &&
  bash "$lab_input_dir/number-lines.sh" "$lab_input_dir/lines.txt"
```

Không cần chmod vì đang gọi Bash đọc script. Cú pháp được kiểm tra bằng `bash -n`; lần chạy với nguồn biết trước kiểm tra hành vi cụ thể.

Stdout mong đợi:

```text
1:<alpha>
2:<  padded value  >
3:<C:\lab\report.txt>
4:<>
5:<# ordinary data>
6:<last-without-newline>
```

Stderr có `records=6 empty=1`. Bản ghi 2 chỉ có khoảng trắng bao quanh nên không rỗng theo `-z`; chỉ bản ghi 4 có chiều dài bằng 0.

### Chạy từ stdin

```bash
bash "$lab_input_dir/number-lines.sh" - < "$lab_input_dir/lines.txt"
```

Hoặc minh họa nguồn thật là một lệnh tạo văn bản:

```bash
printf '%s\n' 'Ubuntu Server' '' 'apt notes' |
  bash "$lab_input_dir/number-lines.sh" -
```

Lần này có ba bản ghi, một bản ghi rỗng. Script không tự hỏi tương tác nên dữ liệu không bị tiêu thụ làm câu trả lời ngoài dự kiến.

Nếu chạy script không đối số ngay tại terminal, nó sẽ đọc từ terminal tới EOF. Đó là một chế độ hợp lệ nhưng không phải phép thử tự hoàn thành; khi tự động hóa nên truyền nguồn hoặc dữ liệu rõ ràng.

### Lưu dữ liệu và thông báo riêng

```bash
if bash "$lab_input_dir/number-lines.sh" "$lab_input_dir/lines.txt" \
    > "$lab_input_dir/numbered.txt" 2> "$lab_input_dir/read-summary.log"
then
    printf '%s\n' 'Lan chay lab hoan thanh theo hop dong mau'
else
    lab_run_rc=$?
    printf 'Script khong hoan thanh, status=%s\n' "$lab_run_rc" >&2
fi
```

Các đích khác nguồn. Redirection `>` có thể cắt tệp đích đã có, nên ví dụ chọn các tên đầu ra mới trong lab. Không viết đầu ra trở lại `lines.txt` khi script vẫn đang đọc nguồn đó.

Một lỗi đầu vào không tồn tại hoặc đối số không phù hợp phải được nhận diện qua status và stderr. Lệnh chạy có dữ liệu vẫn có thể tạo một phần đầu ra trước lỗi ghi; không dùng sự tồn tại của `numbered.txt` làm điều kiện thành công duy nhất.

## 17. Những lỗi đọc dữ liệu thường gặp

| Dấu hiệu | Nguyên nhân cần kiểm tra |
| --- | --- |
| Mất khoảng trắng đầu/cuối | Đọc cả dòng nhưng chưa đặt IFS rỗng |
| Backslash mất hoặc hai dòng bị nối | Thiếu `-r` |
| Dòng cuối không được xử lý | Read gặp EOF trước LF; có cần giữ phần cuối không rỗng không? |
| Count đúng trong vòng nhưng ngoài bằng 0 | Vòng chạy ở môi trường con của pipeline |
| Lặp mãi dòng đầu | Mở lại tệp ở mỗi lần read thay vì một lần cho vòng |
| Biến cuối nhận nhiều từ | Quy tắc read nhiều biến gom phần còn lại vào biến cuối |
| Tệp có sáu bản ghi nhưng wc -l cho năm | Phần cuối không có LF; đang đếm newline khác bản ghi logic |
| Vòng nhảy qua nhiều dòng khi gọi lệnh con | Lệnh trong thân đang đọc chung stdin |
| Mở script mà nó chờ mãi | Stdin là terminal hoặc producer chưa đóng luồng |
| Timeout nhưng biến vẫn có dữ liệu | Phần nhập dở đã được lưu; chưa có dòng hoàn chỉnh |
| Đọc file CSV bị lệch cột | IFS không hiểu đầy đủ quote/escape của CSV |
| Mẫu so cuối dòng không khớp | Có thể còn CR, khoảng trắng hoặc encoding khác |

Khoanh vùng bằng một nguồn nhỏ đã biết byte và một hàm chỉ printf dữ liệu ra dấu bao. Không dùng một lệnh triển khai, thay cấu hình hoặc xóa tệp để kiểm tra giả định chưa chắc về ranh giới đầu vào.

Khi báo cáo kết quả đọc, tách số bản ghi đã nhận khỏi kết luận nguồn đầy đủ. Một phần tử mảng tồn tại hay một biến khác rỗng không tự chứng minh producer thành công, dữ liệu hợp lệ và mọi thao tác đầu ra đã hoàn tất.

## 18. Bài thực hành và hướng đối chiếu

### Đề bài

1. Dùng `lines.txt`, đọc bằng `while IFS= read -r` thông thường. Giải thích vì sao thân vòng chỉ xử lý năm lần.
2. Bổ sung điều kiện giữ phần cuối thiếu LF và xác nhận cả sáu bản ghi. Dòng rỗng có làm vòng kết thúc không?
3. Chứng minh dòng có hai dấu cách hai đầu và backslash được giữ, không dùng eval hoặc echo để diễn giải lại.
4. Nạp cùng tệp bằng mapfile -t. Nêu số phần tử và vị trí phần tử rỗng.
5. Giải thích vì sao vòng đếm phía phải pipe có thể không cập nhật biến shell bên ngoài. Dùng redirection từ tệp để giữ biến đếm.
6. Trong một vòng đọc tệp, lệnh con cũng đọc stdin và làm các dòng sau biến mất. Nêu hai hướng thiết kế để tránh tranh nguồn đọc.
7. Chạy script đánh số dòng từ một tên tệp, rồi từ stdin. So các bản ghi đầu ra và xem riêng thống kê stderr.
8. Một lần read timeout để lại biến chứa `y`. Có được coi đó là một dòng trả lời hoàn chỉnh đồng ý không? Nêu thông tin còn thiếu.

### Hướng đối chiếu

**Câu 1:** Read cuối gán `last-without-newline` nhưng trả khác 0 do chưa có delimiter trước EOF. Điều kiện while thường không vào thân cho lần đó. Tệp có năm LF, sáu bản ghi logic theo hợp đồng bài.

**Câu 2:** Mẫu `while IFS= read -r lab_line || [[ -n $lab_line ]]; do ...; done < file` giữ phần cuối không rỗng. Một dòng rỗng có LF vẫn là lần read thành công, nên không tự kết thúc vòng. Đọc thất bại vẫn cần được diễn giải theo nguồn và yêu cầu vận hành.

**Câu 3:** In `printf '<%s>\n' "$lab_line"`. Quote giữ một đối số; IFS rỗng và -r giữ nội dung của những dòng mẫu. Ký tự `#` và backslash vẫn là dữ liệu, không tự biến thành comment/escape của một lần phân tích shell mới.

**Câu 4:** Có sáu phần tử, chỉ số 0–5; phần tử chỉ số 3 rỗng. Mapfile -t bỏ newline kết thúc ở phần tử hoàn chỉnh nhưng vẫn giữ nội dung phần cuối thiếu newline.

**Câu 5:** Pipeline thường đưa vòng vào môi trường con theo Bash thông thường; phép gán không truyền ngược. Redirection sau done cho vòng chạy ở shell hiện tại theo cách gọi đã nêu. Ngoại lệ lastpipe không nên là giả định ngầm.

**Câu 6:** Có thể dành descriptor riêng cho dữ liệu và dùng read -u; hoặc cấu hình lệnh con không đọc stdin khi chức năng của nó không cần đầu vào đó. Không đóng nguồn của lệnh cần dữ liệu mà chưa thay bằng kênh phù hợp.

**Câu 7:** Với cùng nguồn lines.txt, cả hai chế độ cho sáu bản ghi, một chuỗi rỗng. Stdout chỉ có dòng đã đánh số; stderr chứa thống kê/chẩn đoán. Nếu chuyển qua pipeline, trạng thái producer là một điều cần xem riêng khi yêu cầu độ đầy đủ.

**Câu 8:** Không. Cần biết lần read đã hoàn thành theo delimiter hoặc điều kiện nhập, mã kết thúc và hợp đồng chấp nhận câu trả lời. Dữ liệu dở do timeout không tự trở thành một lựa chọn hợp lệ.

### Tiêu chí hoàn thành

Người học giải thích được stdin đang nối với đâu, phần nào read loại bỏ và biến được gán trong môi trường nào. Vòng đọc giữ đúng ranh giới dữ liệu mẫu, xử lý được dòng rỗng và phần cuối thiếu LF theo hợp đồng; thông báo không trộn vào dữ liệu pipeline.

Trong script quản trị Ubuntu, xác định nguồn và định dạng đầu vào trước khi tính toán hay thực hiện hành động. Một bộ đọc dễ tin cậy không chỉ lấy được một chuỗi vào biến: nó cần diễn đạt rõ điều kiện kết thúc, xác minh giá trị và giới hạn của bằng chứng mà lần đọc cung cấp.