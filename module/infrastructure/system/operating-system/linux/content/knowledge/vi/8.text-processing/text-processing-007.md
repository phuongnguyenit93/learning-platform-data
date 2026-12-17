# Kết hợp find với xargs và xử lý an toàn tên tệp

## Mục tiêu và phạm vi

`find` có thể chọn đúng các tệp theo đường dẫn, loại đối tượng hoặc tên. `xargs` nhận một danh sách và tổ chức những lần gọi chương trình để xử lý các mục đó. Nếu danh sách được truyền bằng định dạng không phù hợp, một tên có dấu cách hoặc newline có thể bị biến thành nhiều đối số, làm chương trình xử lý sai đối tượng.

Sau bài học, bạn có thể:

- Phân biệt dữ liệu đi qua stdin của `xargs` với đối số chương trình đích nhận được.
- Kết hợp `find -print0` và `xargs -0` để giữ ranh giới tên tệp.
- Dùng `-r`, `-n`, `-I` đúng mục đích và hiểu giới hạn của từng tùy chọn.
- So sánh pipeline với `find -exec ... {} +`.
- Giữ tên tệp làm dữ liệu thay vì chèn nó vào mã shell.
- Xem trước phạm vi, đọc lỗi và kiểm chứng thao tác trên dữ liệu mẫu.

Ví dụ dùng Bash, GNU findutils và các công cụ GNU trên Ubuntu. Phần thực hành chỉ đọc hoặc sao chép những tệp mẫu trong một thư mục mới, không cần `sudo` và không có yêu cầu xóa hàng loạt.

## 1. find tạo danh sách, xargs tạo các lần gọi lệnh

Cấu trúc điển hình:

```text
find chọn đối tượng → danh sách tên → xargs → chương trình nhận các tên làm đối số
```

Ví dụ đọc số byte của các tệp văn bản trong một phạm vi đã xác định:

```bash
find "$scan_root" -type f -name '*.txt' -print0 |
xargs -0 -r wc -c --
```

`scan_root` ở đây phải được đặt thành một đường dẫn tuyệt đối thật mà bạn được phép khảo sát. Đây là mẫu cú pháp; phần lab sẽ tạo giá trị cụ thể.

Ở mỗi lần gọi, chương trình đích nhận dạng tương tự:

```text
wc -c -- tên_1 tên_2 tên_3 ...
```

Danh sách trên stdin của `xargs` là các tên, không phải nội dung của những tệp đó. `wc` tự mở từng tệp theo các đối số nó nhận. Vì vậy, cần chọn một chương trình hỗ trợ nhận những tên tệp ở vị trí tương ứng.

### xargs có thể gọi nhiều lần

Giới hạn độ dài đối số của hệ điều hành khiến `xargs` có thể chia danh sách thành nhiều lô. Nó không bảo đảm mọi tên đều được đưa vào đúng một lần gọi duy nhất, dù bạn không đặt `-n`.

Tác vụ phải chịu được cách chia lô này. Chẳng hạn `wc` có thể in một dòng tổng cho từng lần gọi nhiều tệp; cộng các dòng tổng mà không hiểu cách chia lô có thể dẫn đến báo cáo sai.

Cơ chế dựng lệnh, tùy chọn NUL và chia lô được mô tả trong [GNU xargs manual page](https://manpages.debian.org/bookworm/findutils/xargs.1.en.html).

## 2. Vì sao find -print rồi xargs mặc định có thể sai?

Một tên Linux có thể chứa dấu cách, tab, dấu nháy, dấu gạch chéo ngược hoặc newline. Ký tự NUL không được có trong thành phần tên; `/` được dùng làm dấu ngăn thành phần đường dẫn.

Giả sử có một tệp tên:

```text
report draft.txt
```

Đầu ra một tên mỗi dòng có thể trông rõ ràng với người đọc. Nhưng `xargs` mặc định có quy tắc tách theo khoảng trắng/newline và xử lý nháy hoặc backslash. Tên đó có thể thành hai đối số `report` và `draft.txt`.

Với tên có newline, “mỗi dòng một tên” không còn là một ranh giới đáng tin. Đổi sang `ls -1` cũng không giải quyết điều này.

### Những cách chưa giải quyết được ranh giới

Các kiểu dưới đây cần tránh khi xử lý tên tùy ý:

```text
find ... -print | xargs ...
for file_path in $(find ...); do ...; done
command $(find ...)
```

Command substitution rồi tách từ có thể làm hỏng tên. Chỉ đặt nháy quanh toàn bộ `"$(find ...)"` lại biến cả danh sách thành một đối số lớn, không tự tạo lại từng đường dẫn đúng.

Tự thêm dấu nháy vào chuỗi tên cũng đòi hỏi quy tắc escape tương ứng và vẫn dễ sai. Cách đơn giản hơn là chọn định dạng danh sách có ranh giới không thể xuất hiện trong tên.

## 3. NUL từ đầu đến cuối: -print0 và -0

```bash
find "$scan_root" -type f -name '*.txt' -print0 |
xargs -0 -r wc -c --
```

Đọc theo từng bước:

1. `find` duyệt phạm vi và chọn tệp thường có tên phù hợp.
2. `-print0` xuất mỗi đường dẫn, kết thúc bằng NUL thay vì newline.
3. `xargs -0` đọc đúng từng mục kết thúc bằng NUL, giữ khoảng trắng, nháy và backslash như dữ liệu.
4. `wc` nhận mỗi tên thành một đối số riêng.

NUL không phải chuỗi hai ký tự `\0` in ra màn hình. Nó là byte phân cách trong luồng. Đầu ra đó không thiết kế để đọc trực tiếp bằng mắt.

Các hành vi chọn tên và `-print0` được mô tả trong [GNU find manual page](https://manpages.debian.org/bookworm/findutils/find.1.en.html).

### Hai đầu phải dùng cùng định dạng

Chỉ đổi một phía là chưa đủ:

- `-print` với `xargs -0` có thể làm nhiều tên thành một mục lớn.
- `-print0` với `xargs` mặc định không tạo thành pipeline đọc NUL đúng yêu cầu.

Nếu chèn công cụ trung gian, nó cũng phải hiểu NUL hoặc truyền byte nguyên vẹn theo đúng mục tiêu. Ví dụ GNU `sort -z` hỗ trợ bản ghi NUL; `sort` mặc định lại dùng dòng. Không chèn `head` theo dòng rồi cho rằng nó đã chọn một số tên an toàn.

### Không lưu danh sách NUL vào biến chuỗi Bash

Một biến chuỗi Bash không phải nơi lưu nguyên vẹn danh sách chứa byte NUL. Không lấy `find -print0` qua command substitution rồi mong truyền lại mọi ranh giới.

Dùng pipe trực tiếp, tệp danh sách NUL hoặc cấu trúc mảng được nạp đúng cách nếu thật sự cần. Trong bài, pipeline và tệp danh sách là đủ để minh họa.

## 4. Ranh giới tên và cách đọc tùy chọn là hai vấn đề

`xargs -0` giữ tên thành một đối số. Nó không tự bảo đảm chương trình đích hiểu đối số đó là tên tệp thay vì tùy chọn.

Giả sử một tên bắt đầu bằng `-`. Khi công cụ hỗ trợ quy ước kết thúc tùy chọn, đặt `--` đúng chỗ:

```bash
find "$scan_root" -type f -print0 |
xargs -0 -r wc -c --
```

Ở đây `--` thuộc cú pháp của `wc`, đứng trước các tên được `xargs` nối vào. Nó không phải yêu cầu `xargs` thêm hai dấu gạch vào tên thật.

Dùng đường dẫn tuyệt đối hoặc đường dẫn tương đối có tiền tố `./` cũng giảm mơ hồ vì đối số không bắt đầu bằng dấu gạch. Nếu công cụ có toán hạng đặc biệt như `-` chỉ stdin, một đường dẫn `./-` giúp chỉ rõ tệp thật.

### Quote biến ở nơi shell đọc nó

```bash
find "$scan_root" -type f -name '*.txt' -print0
```

- `"$scan_root"` giữ nguyên đường dẫn gốc, kể cả khi có dấu cách.
- `'*.txt'` giữ mẫu để `find` xử lý, thay vì shell mở rộng từ thư mục hiện tại.

Quote ở bước tạo danh sách không thay cho định dạng NUL ở bước truyền danh sách. Mỗi tầng xử lý có trách nhiệm riêng.

## 5. Chọn phạm vi find trước khi nghĩ đến hành động

### 5.1. Đường dẫn gốc và loại đối tượng

Bắt đầu từ một thư mục cụ thể. Không dùng `/` chỉ vì muốn chắc chắn tìm được mọi thứ.

```bash
find "$scan_root" -maxdepth 1 -type f -name '*.txt' -print0
```

Trong GNU `find`:

- `-maxdepth 1` giới hạn ở thư mục gốc và các mục con trực tiếp.
- `-type f` chọn tệp thường theo chế độ theo liên kết đang dùng.
- `-name '*.txt'` xét tên cuối của đường dẫn theo mẫu.

Một thư mục tên `notes.txt` không trở thành tệp thường chỉ vì có đuôi `.txt`. Với hành vi mặc định không theo symbolic link, một liên kết cũng cần được phân biệt với tệp đích.

`find -name` có thể chọn các tên ẩn phù hợp mẫu, khác với giả định quen thuộc về `*` của shell chưa bật `dotglob`. Hãy kiểm tra dữ liệu thực tế thay vì suy từ hình thức dấu sao.

### 5.2. Nhiều mẫu cần nhóm đúng

```bash
find "$scan_root" -type f \( -name '*.txt' -o -name '*.log' \) -print0
```

Dấu ngoặc được escape để shell truyền cho `find`. Nhóm biểu đạt “là tệp thường và tên thuộc một trong hai mẫu”. Nếu bỏ nhóm hoặc đặt hành động sai vị trí, độ ưu tiên của biểu thức có thể làm tập được chọn khác yêu cầu.

Nếu cần giữ phạm vi trong một hệ thống tệp, có thể cân nhắc `-xdev`, nhưng phải hiểu cấu trúc mount. Tùy chọn này không thay thế việc xác định đường dẫn gốc và không chặn mọi trường hợp bind mount cùng thiết bị.

### 5.3. Xem trước không phải cấp quyền xóa

Một danh sách đúng tên chưa chứng minh các đối tượng được phép thay đổi. Kiểm tra loại dữ liệu, ứng dụng sở hữu, đích thao tác và cách khôi phục trước công việc ghi.

Bài chỉ áp dụng thao tác đọc và sao chép tệp mẫu. Không thêm `-delete`, quyền quản trị hoặc lệnh xóa vào ví dụ để thử trên dữ liệu thật.

## 6. Các tùy chọn xargs cần hiểu rõ

### 6.1. -r: không có mục thì không chạy

Trong GNU `xargs`, `-r` hay `--no-run-if-empty` tránh gọi chương trình khi không có mục đầu vào. Nếu bỏ tùy chọn này, chương trình thông thường có thể được chạy một lần dù danh sách rỗng.

Điều đó quan trọng vì một số công cụ có ý nghĩa khác khi không nhận tên tệp, chẳng hạn đọc stdin hoặc dùng giá trị mặc định. Tùy chọn và mặc định có thể khác ở triển khai khác; bài dùng GNU trên Ubuntu.

### 6.2. -n: số mục tối đa mỗi lần gọi

```bash
find "$scan_root" -type f -name '*.txt' -print0 |
xargs -0 -r -n 2 wc -c --
```

Mỗi lần gọi nhận tối đa hai tên đọc từ danh sách. Giới hạn kích thước lệnh vẫn có thể làm lô nhỏ hơn. `-n` đếm mục đối số, không đếm dòng văn bản sau khi tên được in ra.

Nếu có 5 tên ngắn và giới hạn lệnh cho phép, thường có ba lần gọi với số mục 2, 2 và 1. Không coi các dòng tổng riêng của `wc` là một tổng duy nhất cho toàn danh sách.

### 6.3. -I: đặt từng mục vào vị trí cần thiết

`-I` chọn một placeholder để thay trong các đối số ban đầu của chương trình. Với danh sách NUL, vẫn giữ `-0`:

```bash
find "$scan_root" -type f -name '*.txt' -print0 |
xargs -0 -r -I '{}' ls -ld -- '{}'
```

Trong ví dụ, placeholder là một đối số của `ls`, không phải mã shell. Dạng này thường tạo một lần gọi cho mỗi mục, có thể chậm hơn dạng nối nhiều mục vào cuối.

Không thêm đồng thời `-n`, `-L` và `-I` theo thói quen: chúng có quan hệ ghi đè hoặc xung đột theo triển khai. Chọn cơ chế phù hợp thay vì trộn để “an toàn hơn”.

### 6.4. -t và -p không có cùng vai trò

`-t` in lệnh chuẩn bị chạy ra stderr rồi vẫn chạy lệnh. Nó không phải chế độ chỉ xem trước.

`-p` hỏi trước khi chạy từng dòng lệnh đã dựng, không nhất thiết hỏi một lần cho mỗi tệp nếu một lô có nhiều tên. Câu hỏi này không thay thế việc hiểu phạm vi hoặc có bản sao dữ liệu.

Một cách xem trước đơn giản là dùng một công cụ chỉ đọc làm đích, chẳng hạn `ls -ld --quoting-style=shell-escape-always --`, để quan sát đối tượng và biểu diễn tên.

### 6.5. -P: song song cần đánh giá riêng

`-P` cho phép nhiều tiến trình đồng thời. Không thêm vào một tác vụ chỉ vì muốn nó nhanh hơn: đầu ra có thể xen kẽ, nhiều tiến trình có thể tranh cùng đích và kết quả một phần khó kiểm chứng.

Phần lab giữ thực thi tuần tự. Chỉ cân nhắc song song khi các mục độc lập, tài nguyên phù hợp, đầu ra được quản lý và có cách xử lý lỗi rõ ràng. `-P 0` có thể cho mức đồng thời rất lớn, không phải giá trị mặc định hợp lý cho mọi máy.

## 7. Khi nào dùng find -exec thay xargs?

Nếu mục tiêu chỉ là đưa tên tìm được trực tiếp vào một chương trình, có thể dùng:

```bash
find "$scan_root" -type f -name '*.txt' -exec wc -c -- {} +
```

`find` trực tiếp tạo đối số, không cần chuyển tên qua một định dạng văn bản để `xargs` đọc lại. Dạng `{}` đứng trước `+` cho phép gom các tên vào lô theo quy tắc của công cụ.

So sánh:

| Cách gọi | Khi hữu ích |
|---|---|
| `-print0` qua `xargs -0` | Cần tệp danh sách, điều khiển lô hoặc một bước trung gian hiểu NUL |
| `-exec command ... {} +` | Chạy trực tiếp công cụ nhận nhiều tên, ít lớp truyền dữ liệu |
| `-exec command ... {} \;` | Cần một lần gọi cho từng đối tượng theo cú pháp đó |

Dấu chấm phẩy của dạng cuối phải được bảo vệ khỏi shell, như `\;`. Dấu `+` của dạng gom lô có yêu cầu vị trí placeholder riêng; không đổi tùy tiện mọi ví dụ `\;` thành `+` mà bỏ qua cú pháp.

Cả hai hướng đều cần kiểm tra lỗi chương trình đích và tác động từng phần. `-exec` giảm vấn đề định dạng danh sách, không tự cấp tính nguyên tử hoặc chống mọi thay đổi cạnh tranh của hệ thống tệp.

## 8. Khi cần shell con: truyền tên bằng đối số, không chèn vào mã

Một số công việc cần vòng lặp hoặc nhiều lệnh. Nếu dùng `sh -c`, chương trình shell nên là chuỗi mã cố định, còn tên tệp được truyền riêng:

```bash
find "$scan_root" -type f -name '*.txt' -print0 |
xargs -0 -r -n 10 sh -c '
    for file_path in "$@"; do
        wc -c -- "$file_path"
    done
' worker
```

Trong ví dụ:

- Chuỗi trong nháy đơn là mã cố định.
- `worker` được dùng làm `$0` của shell con.
- Các tên được nối sau đó đi vào `$1`, `$2` và các đối số tiếp theo.
- `"$@"` giữ mỗi tên là một đối số.

Nếu không có đối số dành cho `$0`, tên đầu tiên có thể bị dùng làm tên shell thay vì nằm trong `"$@"`, làm nó bị bỏ khỏi vòng lặp.

Không dùng placeholder chèn tên trực tiếp vào nội dung mã, theo kiểu `sh -c 'tool {}'`. Một tên có ký tự đặc biệt có thể làm thay đổi cú pháp khi shell con phân tích lại chuỗi. `-0` chỉ giữ ranh giới lúc dựng đối số, không vô hiệu hóa ý nghĩa mã của một chuỗi được đưa cho shell diễn giải.

Nếu công cụ đích nhận các tên trực tiếp thì không cần thêm shell con. Ít lớp diễn giải hơn giúp phạm vi tác động dễ theo dõi hơn.

## 9. Lỗi, dữ liệu đầu vào rỗng và thay đổi trong lúc chạy

### Pipeline có hai phía cần kiểm tra

`find` có thể gặp nhánh thiếu quyền trong khi `xargs` vẫn xử lý phần danh sách đã nhận. Một trạng thái thành công của lệnh cuối không chứng minh phép duyệt đầy đủ.

Trong Bash, có thể chụp trạng thái ngay sau pipeline:

```bash
find "$scan_root" -type f -name '*.txt' -print0 |
xargs -0 -r wc -c --
stage_status=( "${PIPESTATUS[@]}" )
printf 'find=%s; xargs=%s\n' "${stage_status[0]}" "${stage_status[1]}"
```

Phải lưu ngay trước một lệnh khác làm thay đổi thông tin trạng thái. Mảng `PIPESTATUS` là tính năng Bash, không giả định tồn tại trong mọi `sh`.

GNU `xargs` có quy ước tổng hợp trạng thái riêng. Ví dụ trạng thái 123 có thể cho biết một lần gọi đích trả mã trong khoảng 1–125; mã 255 của chương trình đích có quy tắc dừng đặc biệt. Không coi `$?` của `xargs` là nguyên mã của một tệp hoặc một lần gọi duy nhất.

### Không có cơ chế hoàn tác toàn bộ tự động

Một lô lỗi không tự hoàn tác những lô trước đã chạy. Nếu thao tác ghi, kết quả có thể là một phần công việc đã xong và một phần chưa xong. Cần thiết kế cách ghi nhận, chạy lại và kiểm chứng theo công việc cụ thể.

Không giấu stderr chỉ để danh sách trông sạch. Thông báo thiếu quyền, tên không còn tồn tại hoặc lỗi đích là dữ kiện cần giữ.

### Có khoảng thời gian từ lúc tìm đến lúc dùng

Một tệp có thể bị đổi tên, thay nội dung hoặc thay bằng đối tượng khác sau khi `find` đã liệt kê. Danh sách NUL bảo toàn tên, không đóng băng inode hay nội dung.

Trong một cây do nhiều người có quyền ghi, không nâng quyền rồi xử lý hàng loạt chỉ dựa trên một danh sách đã xem. Cần đánh giá quyền ghi vào cây, liên kết, ranh giới tin cậy và cơ chế của ứng dụng. Các vấn đề này được nêu trong phần Security Considerations của tài liệu GNU findutils và ghi chú của `xargs`.

Tệp danh sách lưu lại giúp tái sử dụng cùng các chuỗi đường dẫn, nhưng không biến chúng thành một snapshot dữ liệu. Bài thực hành dùng cây mới thuộc tài khoản hiện tại để thu hẹp những biến số này.

## 10. Thực hành với tên có dấu cách và newline

### 10.1. Tạo cây mẫu

Trong Bash:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-xargs.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi thành công và biến trỏ đến thư mục mới. Nếu biến rỗng hoặc có lỗi, dừng; không dùng một thư mục dữ liệu có sẵn để thay thế.

```bash
mkdir -p -- "$lab_root/source" "$lab_root/copy"
mkdir -p -- "$lab_root/source/notes.txt"

printf 'AB\n' > "$lab_root/source/plain.txt"
printf 'CD\n' > "$lab_root/source/two words.txt"
printf 'E\n' > "$lab_root/source/-n.txt"
printf 'F\n' > "$lab_root/source/.hidden.txt"
newline_name=$'line\nbreak.txt'
printf 'G\n' > "$lab_root/source/$newline_name"
printf 'log\n' > "$lab_root/source/not-selected.log"
```

Cú pháp `$'line\nbreak.txt'` của Bash tạo một tên có newline thật, không phải hai ký tự gạch chéo ngược và n. Tệp chỉ dùng cho bài học; không cần gõ lại tên bằng mắt.

Có 5 tệp thường kết thúc bằng `.txt`. Thư mục `notes.txt` bị loại bởi `-type f`, còn tệp `.log` không khớp mẫu.

### 10.2. Xem trước bằng công cụ chỉ đọc

```bash
find "$lab_root/source" -maxdepth 1 -type f -name '*.txt' -print0 |
xargs -0 -r ls -ld --quoting-style=shell-escape-always --
```

Quan sát cách tên có dấu cách và newline được biểu diễn. Các ký hiệu quote/escape là hình thức trình bày, không có nghĩa chúng đều nằm nguyên trong tên.

So sánh danh sách với dữ liệu đã tạo, không phụ thuộc thứ tự duyệt của `find`. Không chạy phiên bản tách bằng khoảng trắng với lệnh ghi để minh họa lỗi.

### 10.3. Đếm byte và kiểm tra chia lô

```bash
find "$lab_root/source" -maxdepth 1 -type f -name '*.txt' -print0 |
xargs -0 -r wc -c --
```

Nội dung mẫu đều ASCII và có newline:

| Tệp | Số byte nội dung |
|---|---|
| `plain.txt` | 3 |
| `two words.txt` | 3 |
| `-n.txt` | 2 |
| `.hidden.txt` | 2 |
| Tên có newline | 2 |

Tổng nội dung là 12 byte, không tính metadata. Nếu `xargs` chia nhiều lần gọi, đầu ra có thể không có một dòng tổng duy nhất cho cả 5 tệp.

Thử giới hạn hai tên mỗi lần gọi:

```bash
find "$lab_root/source" -maxdepth 1 -type f -name '*.txt' -print0 |
xargs -0 -r -n 2 wc -c --
```

Nhận diện các dòng tổng theo lô nếu có. Không cộng cả số riêng từng tệp lẫn số tổng của lô vì sẽ đếm trùng. Tên có newline cũng có thể được công cụ trình bày bằng cách escape hoặc nhiều dòng; điều đó không chứng minh đối số đã bị tách sai.

### 10.4. So sánh với -exec

```bash
find "$lab_root/source" -maxdepth 1 -type f -name '*.txt' -exec wc -c -- {} +
```

Xác nhận cùng tập đối tượng được xử lý. Không yêu cầu thứ tự hoặc cách chia lô của hai cơ chế phải giống hệt.

### 10.5. Không có kết quả thì không gọi đích

```bash
find "$lab_root/source" -type f -name '*.does-not-exist' -print0 |
xargs -0 -r printf 'Da goi chuong trinh dich\n'
```

Với dữ liệu lab ban đầu, không có mục phù hợp nên dòng thông báo không được in. `printf` ở đây là chương trình đích vô hại để quan sát việc `-r` có ngăn lần gọi rỗng hay không.

### 10.6. Lưu và đọc lại danh sách NUL

```bash
find "$lab_root/source" -maxdepth 1 -type f -name '*.txt' -print0 > "$lab_root/candidates.nul"
find_status=$?
printf 'Trang thai tao danh sach: %s\n' "$find_status"
```

Chỉ tiếp tục nếu bước tìm thành công. Đọc lại danh sách bằng GNU `xargs -a`:

```bash
xargs -0 -r -a "$lab_root/candidates.nul" ls -ld --quoting-style=shell-escape-always --
```

Không dùng `cat` để suy ra số tên từ dòng hiển thị của tệp NUL. Danh sách chứa tên, không chứa bản sao dữ liệu của các tệp đó.

### 10.7. Sao chép các tệp mẫu sang đích riêng

Đích `copy` ở ngoài cây `source` và mới được tạo. Xác nhận nó chưa có dữ liệu từ lần thử khác:

```bash
ls -lA -- "$lab_root/copy"
```

Khi đúng điều kiện, dùng tùy chọn GNU `cp` để đặt thư mục đích trước danh sách nguồn:

```bash
xargs -0 -r -a "$lab_root/candidates.nul" cp --no-clobber --target-directory="$lab_root/copy" --
```

`--no-clobber` tránh ghi đè đích đã có theo quy tắc của `cp`. Không lấy riêng trạng thái cuối làm bằng chứng tất cả bản sao đã được tạo; kiểm tra lại kết quả:

```bash
find "$lab_root/copy" -maxdepth 1 -type f -name '*.txt' -print0 |
xargs -0 -r ls -ld --quoting-style=shell-escape-always --

find "$lab_root/copy" -maxdepth 1 -type f -name '*.txt' -print0 |
xargs -0 -r wc -c --
```

Trong điều kiện lab mới và các lệnh thành công, có đủ 5 bản sao tệp thường, tổng nội dung 12 byte. Nguồn giữ nguyên, thư mục `notes.txt` và tệp `.log` không thuộc danh sách sao chép.

Cách gọi này gom tên cuối vào một thư mục đích, không giữ cấu trúc cây của mọi nguồn. Nếu mở rộng tìm xuống nhiều cấp, các nguồn trùng basename có thể tranh cùng tên đích; cần một phương án sao chép khác theo yêu cầu cấu trúc.

### 10.8. Báo cáo

Nêu gốc tìm, điều kiện chọn, định dạng danh sách, công cụ đích, cách xử lý đầu vào rỗng và kết quả kiểm chứng. Ghi cả giới hạn nếu có lỗi quyền hoặc một bước không hoàn thành.

Bài không yêu cầu xóa đệ quy thư mục lab. Có thể giữ lại để đối chiếu; thư mục tạm không bảo đảm lưu lâu dài dữ liệu cần giữ.

## 11. Bài tập tự giải

### Câu 1 — Chọn cặp đúng

Vì sao `find ... -print0 | xargs -0 ...` bảo toàn tên có dấu cách và newline tốt hơn pipeline mặc định theo khoảng trắng? Chỉ dùng `-0` ở phía `xargs` có đủ không?

### Câu 2 — Tên giống tùy chọn

Sau khi dùng NUL đúng cách, chương trình đích vẫn hiểu một đối số `-n` là tùy chọn. Vấn đề thuộc tầng nào? Có thể dùng những cách diễn đạt đường dẫn hoặc mốc tùy chọn nào khi công cụ hỗ trợ?

### Câu 3 — Số lần gọi

Có 5 tên ngắn, giới hạn hệ thống cho phép ít nhất hai tên mỗi lần và dùng `xargs -n 2`. Thường có bao nhiêu lần gọi? Vì sao dòng tổng của một chương trình như `wc` có thể không đại diện toàn bộ danh sách?

### Câu 4 — -t có phải dry run?

Người học thêm `-t` vào một lệnh có thay đổi dữ liệu vì muốn “chỉ in lệnh để xem”. Nhận định đó sai thế nào? Cách xem trước trong bài dùng loại chương trình đích gì?

### Câu 5 — Shell con và placeholder

Vì sao chèn tên tệp bằng placeholder vào chuỗi mã của `sh -c` có thể nguy hiểm dù đã có `-0`? Trong cách truyền bằng `"$@"`, vai trò của đối số `worker` sau chuỗi mã là gì?

### Câu 6 — Danh sách đã duyệt

Bạn lưu danh sách NUL, kiểm tra xong rồi vài phút sau dùng nó để xử lý một thư mục nhiều người có quyền ghi. Danh sách có chứng minh những đường dẫn vẫn trỏ tới cùng đối tượng cũ không? Cần cân nhắc thêm gì?

### Câu 7 — Dữ liệu rỗng và lỗi một phần

`find` gặp thiếu quyền ở một nhánh, nhưng `xargs` xử lý thành công các tên đã nhận. Có thể báo toàn bộ phép tìm và xử lý thành công chỉ từ `$?` của lệnh cuối không? Cần giữ dữ kiện nào?

## 12. Hướng dẫn tự đối chiếu

### Kiểm chứng lab

- Có 5 tệp thường `.txt` được chọn, trong đó có tệp ẩn, tệp có dấu cách, tên bắt đầu bằng gạch và tên chứa newline.
- `notes.txt` là thư mục nên không được chọn bởi `-type f`; `.log` không khớp mẫu.
- Nội dung các tệp được chọn là 3, 3, 2, 2 và 2 byte, tổng 12 byte theo dữ liệu tạo thành công.
- Tùy thứ tự và cách chia lô, hình thức đầu ra `wc` có thể khác; không suy luận ranh giới tên từ số dòng hiển thị.
- Dùng `-r` với tập rỗng không gọi đích, nên không in thông báo mẫu.
- `-exec ... {} +` xử lý cùng tập tên mà không cần đưa danh sách qua `xargs`.
- Bản sao mới có 5 tệp được chọn với cùng lượng nội dung; nguồn không bị đổi và cây thư mục không được sao chép đệ quy theo ví dụ này.

### Gợi ý bài tập

**Câu 1.** NUL không xuất hiện bên trong tên nên có thể làm ranh giới chắc chắn. Hai đầu phải cùng dùng định dạng đó; phía phát vẫn dùng newline thì `-0` không tự biết đâu là từng tên.

**Câu 2.** Đây là cách chương trình đích phân tích đối số, khác với cách truyền danh sách. Dùng `--` đúng vị trí khi hỗ trợ, cùng đường dẫn tuyệt đối hoặc tiền tố `./` khi phù hợp. Một toán hạng đặc biệt như `-` còn cần đường dẫn để phân biệt với stdin.

**Câu 3.** Thường có ba lần với lô 2, 2, 1 theo giả định. Mỗi lần gọi là một tiến trình với tập đối số riêng, nên tổng nó in ra chỉ thuộc lô đó. Không cộng cả tổng và các thành phần để tính toàn bộ.

**Câu 4.** `-t` in rồi vẫn chạy. Cách xem trước trong bài dùng công cụ chỉ đọc để hiển thị thông tin và tên đã escape, không đưa ngay hành động ghi hoặc xóa vào đích.

**Câu 5.** Shell con phân tích lại chuỗi mã, nên ký tự của tên đã bị chèn có thể có vai trò cú pháp. Truyền tên bằng đối số rồi quote `"$@"` giữ chúng làm dữ liệu. `worker` nhận vị trí `$0`, để tên đầu tiên nằm trong `$1` và không bị bỏ khỏi tập `"$@"`.

**Câu 6.** Không. Nó chỉ giữ chuỗi đường dẫn tại thời điểm liệt kê, không giữ nguyên đối tượng hoặc nội dung. Đánh giá người có quyền thay đổi cây, liên kết, thời gian chờ, quyền thực thi và cách ứng dụng xử lý cạnh tranh. Không lấy NUL làm bảo đảm an toàn cho thao tác nâng quyền trên một cây không tin cậy.

**Câu 7.** Không. Lệnh cuối thành công có thể chỉ phản ánh phần danh sách đã nhận. Giữ stderr, trạng thái từng phía như `PIPESTATUS` trong Bash và phạm vi chưa duyệt được. Báo cáo kết quả một phần, không biến thiếu dữ kiện thành thành công đầy đủ.

Một quy trình tên tệp đáng tin cậy phải chọn đúng phạm vi, truyền đúng ranh giới, giữ tên làm đối số dữ liệu và kiểm chứng tác động. NUL giải quyết tốt phần định dạng danh sách, còn quyền, vòng đời đối tượng và hành vi chương trình đích vẫn cần được quản lý riêng.