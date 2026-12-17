# Trích dẫn chuỗi, ký tự escape và mở rộng biến trong shell

Một đường dẫn có dấu cách, một biến rỗng hoặc một dấu `*` có thể làm số đối số của lệnh thay đổi ngoài ý muốn. Trích dẫn đúng giúp shell giữ dữ liệu thành đúng đối số, đồng thời cho phép những phép mở rộng mà người viết thực sự cần.

Bài học thuộc chương Dòng lệnh, dùng **Bash trên Ubuntu** làm môi trường. Mục tiêu là dự đoán được chương trình nhận những đối số nào sau khi shell xử lý, chọn giữa dấu nháy đơn, nháy kép và escape, rồi áp dụng khi làm việc với đường dẫn, biến và nội dung cấu hình. Không copy nguyên cú pháp Bash sang PowerShell hoặc một shell khác rồi giả định cùng hành vi.

## 1. Shell xử lý dòng lệnh trước khi chương trình nhận dữ liệu

Xét:

```bash
printf '<%s>\n' Linux lab
```

Shell nhận diện các từ và ký hiệu cú pháp, thực hiện các phép mở rộng liên quan rồi truyền đối số cho `printf`. Dòng trên có hai đối số dữ liệu `Linux` và `lab`, không phải một chuỗi `Linux lab`.

So với:

```bash
printf '<%s>\n' 'Linux lab'
```

Kết quả lần này là một đối số chứa dấu cách. Cặp nháy dùng làm cú pháp không được truyền như một phần của đối số; chương trình nhận dữ liệu bên trong.

### Mô hình xử lý đủ dùng cho bài

```text
Dòng lệnh được nhập
  -> nhận diện cú pháp và phần nào được quote
  -> thực hiện các phép mở rộng phù hợp
  -> word splitting khi áp dụng
  -> pathname expansion khi áp dụng
  -> bỏ các ký tự quote thuộc cú pháp
  -> gọi lệnh với danh sách đối số cuối
```

Đây là mô hình rút gọn, không phải một parser đầy đủ. Những ngữ cảnh như phép gán và biểu thức điều kiện có quy tắc riêng. Trong đối số lệnh thông thường, quote quanh phép mở rộng là một thói quen quan trọng để kiểm soát số đối số.

## 2. Công cụ quan sát đối số ngay trong Bash

Thay vì đoán qua `echo`, tạo một hàm nhỏ chỉ in những đối số nó nhận:

```bash
lab_args() {
    printf 'argc=%s\n' "$#"
    local lab_index=1
    local lab_arg
    for lab_arg in "$@"; do
        printf 'arg[%s]=<%s>\n' "$lab_index" "$lab_arg"
        lab_index=$((lab_index + 1))
    done
}
```

Hàm chỉ tồn tại trong shell hiện tại, không sửa tệp hay cấu hình hệ thống. `"$@"` giữ từng đối số đầu vào thành phần tử riêng; cú pháp hàm và `local` ở đây dành cho Bash.

Thử:

```bash
lab_args Linux lab
lab_args 'Linux lab'
lab_args ''
lab_args
```

Kết quả về số đối số lần lượt là **2, 1, 1, 0**. Đối số rỗng vẫn là một đối số, còn không có đối số là trạng thái khác.

Hàm quan sát này được dùng trong các ví dụ tiếp theo. Không cần chạy một lệnh ghi/xóa tệp để thử tác động của quoting.

## 3. Dấu nháy đơn: giữ nội dung theo nghĩa đen

Dạng:

```bash
lab_args 'noi dung can giu nguyen'
```

Trong dấu nháy đơn, Bash không mở rộng `$bien`, không chạy `$(lenh)` và không dùng `*` để tìm tên tệp. Dấu cách được giữ trong cùng đối số.

```bash
lab_user='labadmin'
lab_args '$lab_user'
lab_args '$(hostname)'
lab_args '*.log'
```

Ba lời gọi trên lần lượt nhận các chuỗi theo nghĩa đen `$lab_user`, `$(hostname)` và `*.log`. Chúng không nhận giá trị biến, hostname hoặc danh sách log.

### Nháy đơn không thể nằm trực tiếp bên trong cặp nháy đơn

Backslash không tạo escape đặc biệt khi đang ở giữa nháy đơn. Vì vậy, không viết một chuỗi có apostrophe theo cách `'Ubuntu\'s shell'` rồi mong nó giống ngôn ngữ C.

Hai cách hợp lệ:

```bash
lab_args "Ubuntu's shell"
lab_args 'Ubuntu'\''s shell'
```

Ở cách thứ hai, shell ghép các phần liền nhau: phần được nháy đơn, apostrophe đã escape bên ngoài và phần nháy đơn tiếp. Cả biểu thức vẫn tạo **một đối số**.

Với dữ liệu có nhiều ký tự phức tạp, chọn cách dễ đọc nhất thay vì cố tăng số backslash. [Bash manual về quoting](https://www.gnu.org/software/bash/manual/html_node/Quoting.html) là tài liệu đối chiếu quy tắc của từng dạng.

## 4. Dấu nháy kép: giữ đối số, vẫn cho mở rộng cần thiết

Trong nháy kép, dấu cách và ký tự glob được giữ trong đối số, nhưng các dạng như `$bien`, `${bien}`, `$(lenh)` và `$((bieu_thuc))` vẫn có ý nghĩa.

```bash
lab_user='labadmin'
lab_args "Xin chao $lab_user"
lab_args "Tong: $((2 + 3))"
lab_args "*.log"
```

Kết quả là mỗi lần một đối số: `Xin chao labadmin`, `Tong: 5` và `*.log`. Dấu nháy kép không đồng nghĩa mọi ký tự bên trong đều theo nghĩa đen.

### Escape trong nháy kép có phạm vi riêng

Các ví dụ:

```bash
lab_args "Gia tri cua \$lab_user la $lab_user"
lab_args "Ten duoc dat trong \"nhay kep\""
lab_args "Mot dau backslash: \\"
```

Trong nháy kép, backslash chỉ có vai trò đặc biệt trước một số ký tự như `$`, backtick, `"`, `\` hoặc newline theo quy tắc Bash. Nó không tự giải mã mọi chuỗi kiểu `\n` thành newline.

Trong Bash tương tác, history expansion với `!` có thể là yếu tố riêng tùy chế độ. Khi cần text có dấu `!` theo nghĩa đen, nháy đơn là cách rõ ràng; không lấy một lần thử ở script để suy mọi shell tương tác xử lý giống hệt.

### Ghép các phần của một từ

```bash
lab_user='labadmin'
lab_args 'Tai khoan: '"$lab_user"' - Ubuntu'
```

Không có khoảng trắng ngoài quote giữa các phần, nên chúng được ghép thành một đối số. Dấu cách **bên trong** các phần quote vẫn là dữ liệu.

Không cần mở/đóng quote quá nhiều nếu toàn nội dung có thể viết dễ đọc bằng một cặp nháy kép. Tuy nhiên, hiểu cách ghép giúp đọc các mẫu như phần đường dẫn được quote kết hợp glob có chủ đích.

## 5. Backslash bên ngoài quote và nối dòng

Bên ngoài quote, `\` thường bỏ ý nghĩa cú pháp của ký tự kế tiếp, ngoại trừ cặp backslash–newline có vai trò nối dòng.

```bash
lab_args Linux\ lab
lab_args \$lab_user
lab_args \*
lab_args a\;b
```

Mỗi dòng tạo một đối số dữ liệu tương ứng: `Linux lab`, `$lab_user`, `*`, `a;b`. Dấu `;` được escape không còn là ký hiệu kết thúc lệnh trong cú pháp đó.

### Nối một lệnh sang nhiều dòng

```bash
printf '%s\n' \
  'Dong thu nhat' \
  'Dong thu hai'
```

Backslash phải nằm ngay trước newline. Khoảng trắng sau backslash có thể làm nó escape dấu cách thay vì nối dòng, khiến dòng tiếp theo không còn thuộc cùng lệnh theo dự định.

Nối dòng không tự thêm dấu cách vào dữ liệu. Các khoảng tách từ và quote vẫn cần được viết đúng. Trong nháy đơn, backslash là dữ liệu; trong một số dạng quote khác, quy tắc lại khác. Đừng áp “backslash luôn escape mọi thứ” cho mọi ngữ cảnh.

Nếu shell hiện prompt phụ như `>` vì thiếu dấu nháy hoặc cú pháp còn dang dở, có thể dùng Ctrl+C để bỏ dòng nhập **của ví dụ vô hại**, rồi nhập lại. Không paste các lệnh khác vào khi chưa biết shell còn đang đợi gì.

## 6. Khai báo biến và mở rộng tên biến

### 6.1. Phép gán không có dấu cách quanh `=`

```bash
lab_name='Ubuntu Server'
lab_port=2222
```

Đây là phép gán trong shell. Viết `lab_port = 2222` sẽ được phân tích theo các từ khác và thường khiến shell tìm một lệnh tên `lab_port`, không phải phép gán mong muốn.

Tên biến có phân biệt hoa/thường. Trong bài, dùng các tên bắt đầu `lab_` để tránh đè biến môi trường hệ thống. Không dùng những tên như `PATH`, `HOME` hoặc biến cấu hình shell để chứa dữ liệu thử.

Trong phép gán đơn giản, giá trị sau `=` có những quy tắc mở rộng riêng và không chịu word splitting/pathname expansion như một đối số thông thường. Nhưng khi **sử dụng** biến làm đối số, vẫn phải chọn quote đúng:

```bash
lab_args "$lab_name"
```

### 6.2. Dấu ngoặc nhọn xác định ranh giới tên, không tự quote

```bash
lab_base='report'
lab_args "${lab_base}_backup.txt"
```

`${lab_base}` ngăn `_backup` bị đọc thành một phần tên biến. So với:

```bash
lab_args "$lab_base_backup.txt"
```

Ở dòng thứ hai, Bash tìm biến `lab_base_backup`, có thể chưa được đặt. Kết quả không phải do quote kép thất bại, mà do đã chọn tên biến khác.

Quan trọng: `${lab_name}` ngoài quote vẫn có thể chịu splitting/globbing khi là đối số. Ngoặc nhọn không thay dấu nháy kép. Dạng thường cần là `"${lab_name}"` hoặc `"${lab_base}_backup.txt"`.

### 6.3. Biến rỗng khác biến chưa đặt

```bash
unset lab_optional
lab_args "${lab_optional-chua_dat}"
lab_args "${lab_optional:-rong_hoac_chua_dat}"

lab_optional=''
lab_args "${lab_optional-chua_dat}"
lab_args "${lab_optional:-rong_hoac_chua_dat}"
```

- `${bien-tu_thay_the}` dùng giá trị thay thế khi biến **chưa đặt**.
- `${bien:-tu_thay_the}` dùng khi biến **chưa đặt hoặc rỗng**.

Các dạng này trong ví dụ không tự gán giá trị thay thế vào biến. Những dạng khác như `:=` có thể gán, nên đọc đúng ký hiệu trước khi sử dụng trong script quản trị.

Không áp một giá trị mặc định nguy hiểm chỉ để không còn biến rỗng. Ví dụ đường dẫn đích cho thao tác ghi/xóa cần được xác minh, không mặc định về `/` hoặc thư mục ngoài phạm vi bài.

## 7. Word splitting: vì sao biến có dấu cách dễ đổi số đối số?

Trong đối số lệnh thông thường, kết quả của phép mở rộng biến **không được quote** có thể bị word splitting theo `IFS`, rồi tiếp tục pathname expansion.

Các ví dụ sau giả định `IFS` và tùy chọn Bash thông thường, chưa bị thay đổi:

```bash
lab_title='Linux Server Lab'
lab_args $lab_title
lab_args "$lab_title"
```

Lần đầu thường nhận 3 đối số; lần sau nhận 1 đối số có đầy đủ dấu cách. Bản thân chuỗi không “mất” trong biến; khác biệt nằm ở cách shell xử lý lúc dùng biến.

### Biến rỗng không quote có thể biến mất khỏi danh sách

```bash
lab_empty=''
lab_args $lab_empty
lab_args "$lab_empty"
```

Số đối số lần lượt thường là 0 và 1. Một chương trình có thể phân biệt “thiếu đối số” với “đối số là chuỗi rỗng”, nên khác biệt này có tác động thật.

### Dấu nháy nằm trong giá trị biến không biến thành cú pháp quote

```bash
lab_payload='"Linux Server"'
lab_args $lab_payload
lab_args "$lab_payload"
```

Ở lời gọi không quote theo điều kiện thông thường, dấu cách vẫn có thể tách dữ liệu thành nhiều đối số; các ký tự `"` được chứa trong giá trị vẫn chỉ là dữ liệu, không được shell tự đọc lại thành cặp quote mới.

Không sửa vấn đề này bằng cách thêm dấu nháy vào giá trị rồi dùng `eval`. Cách đúng là quote phép mở rộng ở dòng lệnh hoặc dùng cấu trúc giữ từng đối số như mảng.

## 8. Pathname expansion: dấu * có thể là dữ liệu hoặc mẫu tìm tệp

Dấu `*`, `?` và biểu thức ngoặc vuông có vai trò glob trong những từ không bị quote theo điều kiện của shell. Bash dùng chúng để tìm tên tệp phù hợp; chương trình có thể nhận danh sách đã được shell mở rộng.

### Thực hành trong một thư mục tạm riêng

Phần này tạo hai tệp vô hại trong thư mục mới do `mktemp` cấp, không sửa tệp hệ thống:

```bash
lab_glob_dir=$(mktemp -d) || exit
printf '%s\n' 'sample' > "$lab_glob_dir/one.log"
printf '%s\n' 'sample' > "$lab_glob_dir/two.log"

lab_args "$lab_glob_dir"/*.log
lab_args "$lab_glob_dir/*.log"
```

Lần đầu quote phần đường dẫn nhưng cố ý để `*.log` ngoài quote, nên nhận hai đường dẫn theo dữ kiện đã tạo. Lần sau quote toàn bộ từ nên nhận một đối số có dấu `*` nguyên nghĩa.

Không dùng `rm` để thử glob. Hàm `lab_args` đủ cho người học nhìn thấy số và nội dung đối số mà không gây tác động xóa.

Sau bài, ghi đường dẫn `lab_glob_dir` nếu muốn kiểm tra lại. Thư mục tạm có thể được dọn theo chính sách môi trường; không cần thêm một lệnh xóa theo biến trong bài quoting đầu tiên.

### Glob trong biến cũng có thể mở rộng nếu không quote

```bash
lab_pattern="$lab_glob_dir/*.log"
lab_args $lab_pattern
lab_args "$lab_pattern"
```

Lần không quote có thể áp pathname expansion; lần quote giữ một chuỗi. Trong công việc thật, nếu mục tiêu là gửi biểu thức cho một công cụ tự xử lý, cần giữ đúng dạng công cụ mong đợi, không để shell xử lý trước ngoài ý muốn.

Hành vi khi mẫu không khớp phụ thuộc tùy chọn như `nullglob`, `failglob` và cấu hình shell. Mặc định Bash thường giữ mẫu không khớp như dữ liệu, nhưng không dùng kết luận đó cho mọi môi trường đã tùy chỉnh.

## 9. Command substitution: có chạy lệnh, kể cả trong nháy kép

Dạng `$(...)` chạy một lệnh trong ngữ cảnh thay thế lệnh và đưa standard output của nó vào vị trí tương ứng. Nó loại các newline ở cuối đầu ra theo quy tắc Bash; stderr không tự trở thành một phần của kết quả thay thế.

Ví dụ vô hại:

```bash
lab_host=$(hostname)
lab_args "May: $lab_host"
lab_args "$(printf '%s' 'Ubuntu Server')"
lab_args '$(hostname)'
```

- Phép gán đầu lưu đầu ra hostname.
- Lời gọi có `"$(...)"` thực hiện command substitution, rồi giữ kết quả như một đối số thông thường trong ví dụ này.
- Lời gọi nháy đơn cuối chỉ gửi chuỗi ký tự `$(hostname)`.

Nháy kép ngăn kết quả substitution bị splitting/globbing khi dùng làm đối số theo trường hợp thông thường; **nó không ngăn lệnh bên trong chạy**.

### Không dùng command substitution để chuyên chở mọi dữ liệu

Newline cuối bị loại khiến substitution không giữ nguyên byte của một tệp văn bản bất kỳ. Biến Bash cũng không phù hợp để chứa dữ liệu nhị phân có byte NUL. Nếu cần truyền nội dung nguyên vẹn, dùng luồng hoặc tệp theo thiết kế, không đọc mọi thứ qua một biến rồi ghi lại.

### Dữ liệu trong biến không tự được parse thành lệnh lần hai

```bash
lab_literal='$(hostname); printf HIDDEN'
lab_args "$lab_literal"
```

Dòng trên chỉ in một đối số chứa các ký tự đó. Semicolon trong **giá trị biến** không tự trở thành toán tử kết thúc lệnh ở lần mở rộng thông thường.

Điều này khác với việc đem dữ liệu vào `eval`, `bash -c` hoặc một chuỗi mã được parse lại. Những cơ chế đó tạo thêm lớp diễn giải, nên không dùng chúng để “sửa quote” cho dữ liệu. Khi xây thao tác quản trị, giữ lệnh và dữ liệu dưới dạng đối số rõ ràng thay vì ghép thành một chuỗi shell lớn.

## 10. Escape của shell khác escape của chương trình

Xét hai dòng:

```bash
printf '%s\n' 'A\nB'
printf 'A\nB\n'
```

Ở dòng đầu, `%s` in đối số `A\nB` theo nguyên nghĩa, rồi phần `\n` trong **chuỗi định dạng** tạo newline cuối. Ở dòng sau, `printf` tự diễn giải `\n` trong format thành xuống dòng giữa A và B.

Dấu nháy đơn đã giữ backslash khi Bash xử lý. Việc đổi nó thành newline ở dòng hai là hành vi của `printf`, không phải nháy đơn làm shell mở rộng escape.

### Dạng ANSI-C quoting của Bash

```bash
lab_multiline=$'A\nB'
lab_args "$lab_multiline"
```

Dạng `$'...'` cho Bash giải mã các escape được hỗ trợ như `\n`, `\t`, `\\`. Nó khác nháy đơn thông thường và không mở rộng `$bien` như nháy kép.

Đừng dùng `$'...'` theo thói quen trong script tuyên bố chạy bằng một shell không hỗ trợ dạng đó theo môi trường đích. Bài này chọn Bash nên có thể quan sát rõ sự khác biệt.

### Format cố định, dữ liệu ở đối số riêng

Nên dùng:

```bash
lab_message='Tien do: 100% - %s chi la du lieu'
printf '%s\n' "$lab_message"
```

Không dùng giá trị tùy ý làm format như `printf "$lab_message"` khi mục tiêu là in nguyên nội dung. Dấu `%` và escape có thể được `printf` diễn giải theo quy tắc của nó.

Tương tự, một biểu thức regex được truyền cho grep có thể cần quote để shell không xử lý trước, nhưng regex vẫn có ý nghĩa với grep. **Quote cho shell không vô hiệu hóa cú pháp của chương trình nhận dữ liệu.**

## 11. Quote đường dẫn và phân biệt đối số với tùy chọn

Trong thao tác tệp, mẫu thường cần là:

```bash
lab_input='/tmp/Linux lab/input file.txt'
lab_args "$lab_input"
```

Quote giữ đường dẫn thành một đối số, nhưng không tự tạo tệp và không xác minh nó là đường dẫn đúng. Đường dẫn tồn tại, quyền và mục đích là những kiểm tra riêng.

### Dấu gạch đầu trong tên tệp

Một tên tệp như `-n` có thể được chương trình hiểu là tùy chọn nếu nó xuất hiện ở vị trí phân tích options. Quote `"-n"` chỉ giữ một đối số; đối số đó vẫn bắt đầu bằng `-`.

Với công cụ có hỗ trợ, dùng `--` để kết thúc tùy chọn hoặc dùng đường dẫn như `./-n` khi phù hợp. Ví dụ cú pháp quan sát cho GNU `ls`:

```bash
ls -ld -- ./-n
```

Lệnh sẽ báo không có tệp nếu tệp mẫu chưa tồn tại; bài không yêu cầu tạo tên đó. Điều cần hiểu là `--` được **chương trình** xử lý, không phải cú pháp quote chung bảo vệ mọi chương trình.

### Dấu ~ trong quote

```bash
lab_args ~
lab_args '~'
lab_args "$HOME"
```

Trong đối số ở trường hợp thông thường, `~` không quote ở vị trí phù hợp được mở rộng thành thư mục cá nhân; `'~'` là ký tự tilde; `"$HOME"` mở rộng biến HOME và giữ thành một đối số.

Không đặt `lab_dir='~/lab'` rồi mong `"$lab_dir"` tự mở rộng tilde thêm lần nữa. Có thể dùng `lab_dir="$HOME/lab"` khi mục tiêu là đường dẫn dưới home. Bài chỉ đọc HOME, không gán lại biến hệ thống này.

## 12. Here-document: nội dung nhiều dòng có mở rộng hay không?

Here-document đưa nhiều dòng vào standard input của một lệnh. Dấu quote trên delimiter quyết định việc mở rộng nội dung theo quy tắc của Bash.

### Nội dung có mở rộng

```bash
lab_user='labadmin'
cat <<LAB_TEXT
User: $lab_user
Host: $(hostname)
LAB_TEXT
```

Bash mở rộng biến và chạy command substitution trước khi nội dung tới `cat`. `cat` chỉ in dữ liệu nhận qua standard input; chính shell chuẩn bị nội dung đã mở rộng.

### Nội dung literal

```bash
cat <<'LAB_TEXT'
User: $lab_user
Host: $(hostname)
LAB_TEXT
```

Delimiter đã quote, nên các dòng giữ những ký tự `$lab_user` và `$(hostname)` theo nguyên nghĩa. Dòng kết thúc là `LAB_TEXT` không kèm dấu nháy; ở cú pháp đang dùng, nó phải là dòng riêng không có khoảng trắng thừa làm lệch delimiter.

Dấu nháy kép bao quanh delimiter, nếu được dùng, cũng có tác động chặn mở rộng trong nội dung theo cơ chế quote delimiter; không đồng nhất quy tắc này với nháy kép của một đối số thông thường.

### Liên hệ viết mẫu cấu hình

Nếu đang in một mẫu để người khác điền hoặc để một hệ khác mở rộng biến sau này, delimiter quote giúp giữ literal. Nếu muốn chèn giá trị hiện tại, cần một here-document có mở rộng và kiểm tra những biểu thức thực sự được chạy.

Ví dụ bài chỉ in ra terminal, không ghi `/etc`. Khi viết cấu hình thật, redirection có thể ghi đè tệp và cần quyền/backup riêng; hiểu quoting không thay bước xác minh đích ghi. Với nội dung có bí mật, việc in vào terminal cũng cần cân nhắc phạm vi log và lịch sử hiển thị.

## 13. Nhiều đối số: dùng mảng thay vì nhét quote vào chuỗi

Nếu một công việc Bash cần giữ nhiều đối số, một mảng thường biểu diễn chính xác hơn một biến chuỗi:

```bash
lab_items=('Ubuntu Server' 'kernel notes.txt' '*.log' '')
lab_args "${lab_items[@]}"
```

Kết quả có **4 đối số**, gồm một chuỗi rỗng cuối. `"${lab_items[@]}"` giữ mỗi phần tử thành một đối số. Dấu `*.log` trong phần tử là dữ liệu ở lời gọi quote này.

So với:

```bash
lab_combined='Ubuntu Server kernel notes.txt *.log'
lab_args "$lab_combined"
```

Chỉ có một đối số vì người viết đã tạo một chuỗi đơn. Bỏ quote không thể đáng tin cậy phục hồi các ranh giới mong muốn giữa `Ubuntu Server` và `kernel notes.txt`.

`"${lab_items[*]}"` lại ghép các phần tử theo quy tắc của nó thành một từ khi quote, khác `[@]`. Không thay qua lại `*` và `@` chỉ vì đầu ra nhìn gần giống trong một ví dụ không có dấu cách.

Mảng là đặc điểm cần dùng trong Bash đúng ngữ cảnh, không dùng nguyên cú pháp trong một script `/bin/sh` trên Ubuntu rồi giả định shell đó là Bash. Người học chưa cần viết script quản trị dài; hiểu cách lưu ranh giới đối số đã đủ tránh nhiều lỗi thực tế.

## 14. Bảng chọn quoting nhanh theo ý định

| Ý định | Mẫu phù hợp | Giải thích |
| --- | --- | --- |
| Giữ literal gồm `$` và `*` | `'gia tri $bien *.log'` | Không mở rộng nội dung bởi shell |
| Chèn biến, giữ một đối số | `"User: $lab_user"` | Mở rộng biến nhưng giữ dấu cách |
| Dùng một ký tự đặc biệt riêng lẻ | `\*` hoặc `'*'` | Không để nó thành glob |
| Giữ tên biến có hậu tố | `"${lab_base}_old"` | Ngoặc nhọn định ranh giới, quote giữ đối số |
| Mở glob trong một thư mục có dấu cách | `"$lab_dir"/*.log` | Chỉ phần glob được để ngoài quote có chủ đích |
| In dữ liệu tùy ý | `printf '%s\n' "$lab_value"` | Format cố định, dữ liệu riêng |
| Chạy lệnh và giữ đầu ra làm một đối số | `"$(hostname)"` | Lệnh vẫn chạy, kết quả không split trong trường hợp này |
| In mẫu nhiều dòng nguyên nghĩa | `<<'DELIMITER'` | Không mở rộng biến/substitution trong here-doc |
| Giữ nhiều đối số có ranh giới | `"${lab_items[@]}"` | Mỗi phần tử mảng là một đối số |

Đây là bảng ý định cho Bash, không phải lệnh tự sửa mọi dữ liệu. Vẫn phải xác định chương trình đích có đọc đối số như option, regex, template hoặc shell code thêm lần nữa hay không.

## 15. Bài thực hành dự đoán trước khi chạy

### Điều kiện

Dùng một Bash tương tác lab với cấu hình splitting/glob thông thường và có hàm `lab_args` ở phần đầu. Các biến bài đều bắt đầu `lab_`. Không cần quyền quản trị.

### Đề A — Dấu cách và literal

Thiết lập:

```bash
lab_name='Ubuntu Server'
lab_empty=''
```

Trước khi chạy, ghi số đối số và nội dung dự đoán:

```bash
lab_args $lab_name
lab_args "$lab_name"
lab_args '$lab_name'
lab_args pre"$lab_empty"post
lab_args "$lab_empty"
```

**Tự đối chiếu:** lần lượt là 2 đối số `Ubuntu`, `Server`; 1 đối số `Ubuntu Server`; 1 đối số literal `$lab_name`; 1 đối số `prepost`; 1 đối số rỗng.

Đừng dùng riêng `printf '%s\n'` không đếm đối số để kết luận biến rỗng có tạo đối số hay không: một số format vẫn in dòng ngay khi không có đối số tương ứng. Hàm đếm giúp nhìn đúng sự khác biệt.

### Đề B — Ranh giới tên biến và substitution

```bash
lab_base='kernel'
lab_base_old='old-value'
lab_args "$lab_base_old"
lab_args "${lab_base}_old"
lab_args "$(printf '%s' 'two words')"
lab_args '$(printf x)'
```

**Tự đối chiếu:** cả bốn lời gọi tạo một đối số lần lượt là `old-value`, `kernel_old`, `two words`, và literal `$(printf x)`. Chỉ dòng thứ ba trong nhóm lời gọi thực hiện command substitution.

### Đề C — Glob trong thư mục tạm đã chuẩn bị

Dùng hai tệp `one.log` và `two.log` của phần glob. So:

```bash
lab_args "$lab_glob_dir"/*.log
lab_args "$lab_glob_dir/*.log"
```

**Tự đối chiếu:** lời gọi đầu nhận hai đường dẫn, lời gọi sau nhận một mẫu literal chứa đường dẫn cùng dấu `*`. Nếu kết quả khác, kiểm tra biến còn giá trị không, thư mục/tệp có thật không và các tùy chọn shell; không suy rằng Bash bỏ qua quote.

### Đề D — Here-document

Chạy hai ví dụ `cat <<LAB_TEXT` và `cat <<'LAB_TEXT'` với dữ liệu phần trước. Ghi phần nào được shell mở rộng, phần nào vẫn literal và vì sao delimiter không có dấu nháy ở dòng kết thúc.

**Tiêu chí đạt:** giải thích được số đối số, nguồn gốc ký tự và chặng diễn giải, không chỉ chép lại đầu ra. Các ví dụ có thay đổi biến hoặc tạo tệp mẫu phải nằm trong phạm vi lab; không lấy lệnh quản trị thật để kiểm tra dự đoán chưa chắc chắn.

## 16. Tự kiểm tra kiến thức

1. **`${lab_name}` có tự giữ chuỗi có dấu cách thành một đối số không?** Không; ngoặc nhọn định ranh giới tên, cần quote phép mở rộng khi ý định là một đối số.
2. **Nháy kép có ngăn `$(...)` thực thi không?** Không; command substitution vẫn chạy, nháy kép chủ yếu giữ kết quả theo đối số trong các ví dụ thông thường.
3. **Đặt dấu `"` vào trong giá trị biến có làm shell đọc lại chúng thành cú pháp quote không?** Không trong mở rộng thông thường; không dùng eval để cố ép việc đó.
4. **`'A\nB'` có tự tạo newline do shell không?** Không; cần phân biệt shell literal với printf format hoặc ANSI-C quoting.
5. **Quote một tên bắt đầu `-` có ngăn chương trình xem nó là option không?** Không; dùng cơ chế như `--` hoặc đường dẫn phù hợp khi chương trình hỗ trợ.
6. **Dùng `"$lab_dir"/*.log` có nghĩa quên quote cả dòng không?** Không; đó có thể là chủ đích giữ phần đường dẫn và cho phần glob mở rộng.
7. **Biến rỗng quote và không quote có luôn cùng số đối số không?** Không; trong đối số thông thường, quote có thể giữ một đối số rỗng thay vì biến mất.
8. **Đổi quote của delimiter here-doc có ảnh hưởng nội dung được mở rộng không?** Có; delimiter được quote giúp giữ nội dung theo nghĩa đen theo cơ chế here-document.

Trước một lệnh quan trọng, hãy tự hỏi chương trình cuối cùng sẽ nhận bao nhiêu đối số và ký tự nào đã được shell xử lý. Dự đoán rõ ở chặng đó giúp viết lệnh Ubuntu chính xác hơn khi làm việc với tên tệp, cấu hình, gói phần mềm và các thao tác quản trị có biến đầu vào.