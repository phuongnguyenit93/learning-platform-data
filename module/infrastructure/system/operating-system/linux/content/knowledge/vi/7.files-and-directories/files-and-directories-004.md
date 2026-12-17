# Thao tác an toàn với tệp ẩn, dấu cách và tên bắt đầu bằng dấu gạch

## Mục tiêu bài học

Một tên tệp có dấu cách hoặc bắt đầu bằng `-` vẫn có thể hoàn toàn hợp lệ trên Linux. Khó khăn xuất hiện khi shell tách câu lệnh thành các đối số hoặc khi chương trình nhận một đối số giống tùy chọn. Tệp ẩn lại có thể bị bỏ sót nếu bạn chỉ nhìn danh sách mặc định hoặc dùng ký tự đại diện không phù hợp.

Sau bài học, bạn có thể:

- Hiển thị và nhận diện tệp ẩn mà không nhầm chúng với dữ liệu không cần giữ.
- Truyền chính xác một đường dẫn có dấu cách, ký tự đặc biệt hoặc giá trị lấy từ biến.
- Dùng `--` và tiền tố `./` đúng mục đích khi tên bắt đầu bằng dấu gạch ngang.
- Phân biệt một tên tệp cụ thể với mẫu glob như `*` hoặc `[abc]`.
- Xem trước đối tượng, kiểm tra đích và thao tác với tệp mẫu trong thư mục riêng.
- Nhận ra giới hạn của danh sách một tên mỗi dòng khi gặp tên bất thường.

Ví dụ dùng Bash và các công cụ GNU thường có trên Ubuntu. Không cần `sudo`. Phần thực hành chỉ tạo và thay đổi những tệp mẫu trong thư mục lab mới; không dùng thư mục nhà thật hay cấu hình hệ thống để thử xóa.

## 1. Tên trên màn hình và đối số chương trình nhận được

Xét tên tệp:

```text
report draft.txt
```

Trong Bash, lệnh:

```bash
ls -l report draft.txt
```

có thể truyền hai đối số đường dẫn riêng là `report` và `draft.txt`. Shell không biết bạn muốn chúng là một tên chỉ vì nhìn câu lệnh có vẻ giống tiêu đề tài liệu.

Cách diễn đạt một tên:

```bash
ls -l -- "report draft.txt"
```

Ở đây có hai lớp cần phân biệt:

1. Shell xử lý dấu nháy và truyền một đối số `report draft.txt`.
2. Chương trình `ls` xử lý tùy chọn, nhận đường dẫn sau `--` rồi tìm đối tượng đó.

Dấu nháy bảo vệ cách shell xử lý chuỗi. `--` kết thúc phần tùy chọn theo cú pháp của chương trình. Hai công cụ này giải quyết hai vấn đề khác nhau; dùng một cái không tự thay thế cái còn lại.

### Tên tệp không tự trở thành mã lệnh

Khi một đường dẫn được giữ trong biến và truyền dưới dạng `"$file_path"`, nó được dùng làm dữ liệu đối số. Không cần tạo một chuỗi lệnh rồi `eval` để hỗ trợ dấu cách. Việc diễn giải lại chuỗi bằng `eval` làm vấn đề khó hơn và có thể biến dữ liệu thành mã cần thực thi.

Trong bài này, luôn gọi công cụ bằng cú pháp rõ ràng, truyền từng đường dẫn đúng đối số và tránh dựng lệnh từ danh sách tên tệp.

## 2. Tệp ẩn là quy ước tên bắt đầu bằng dấu chấm

Trên Linux, một tên bắt đầu bằng `.` thường được coi là ẩn trong giao diện liệt kê thông thường. Ví dụ:

```text
.bashrc
.profile
.config
.local
```

Đó có thể là tệp thường, thư mục hoặc liên kết. Chữ “ẩn” không mô tả loại đối tượng, không chứng minh nội dung vô hại và không tạo cơ chế bảo vệ truy cập.

### Hiển thị với ls

```bash
ls
ls -a
ls -A
```

- `ls` thông thường bỏ qua các mục có tên bắt đầu bằng dấu chấm khi liệt kê nội dung thư mục.
- `-a` đưa các mục đó vào danh sách, kể cả các mục đặc biệt `.` và `..`.
- `-A` hiển thị các mục ẩn nhưng bỏ `.` và `..` khỏi danh sách thông thường.

Có thể kết hợp dạng dài:

```bash
ls -lA -- .
```

Các tùy chọn này được mô tả trong [trang hướng dẫn GNU ls](https://manpages.debian.org/bookworm/coreutils/ls.1.en.html).

Khi đã chỉ đích danh một tệp ẩn, bạn không cần `-a` chỉ để truy cập nó:

```bash
ls -l -- .bashrc
```

Việc đối tượng có tồn tại và bạn có quyền đọc hay không vẫn phải kiểm tra riêng.

### Hai tên đặc biệt . và ..

`.` chỉ thư mục hiện tại, còn `..` tham gia chỉ thư mục cha. Chúng không phải các tài liệu ẩn cần dọn. Không sử dụng một mẫu rộng cho thao tác đệ quy chỉ vì danh sách bắt đầu bằng dấu chấm.

Để xem thông tin của một thư mục ẩn mà không liệt kê bên trong:

```bash
ls -ld -- .config
```

`-d` yêu cầu thông tin về chính đối tượng thư mục được chỉ định.

### Tệp ẩn có thể rất quan trọng

Trong thư mục nhà, tệp ẩn có thể giữ cấu hình shell, thông tin kết nối, khóa, hồ sơ ứng dụng hoặc dữ liệu khác. Xóa toàn bộ tệp ẩn có thể làm mất khả năng sử dụng công cụ hoặc dữ liệu cá nhân.

Trước khi thay đổi, xác định ứng dụng sở hữu, loại dữ liệu và cách sao lưu phù hợp. Không đồng nhất dấu chấm đầu tên với cache và không đưa nội dung nhạy cảm vào báo cáo thực hành.

## 3. Giữ đường dẫn có dấu cách thành một đối số

### 3.1. Nháy đơn, nháy kép và escape

Với tên cụ thể không cần mở rộng biến:

```bash
ls -l -- 'report draft.txt'
```

Với biến hoặc đường dẫn ghép từ biến:

```bash
file_path="$HOME/Project Notes/report draft.txt"
ls -l -- "$file_path"
```

Dấu nháy kép cho phép mở rộng `$HOME` hoặc `$file_path`, đồng thời giữ kết quả thành một đối số. Dấu nháy đơn giữ nguyên nội dung giữa hai dấu nháy:

```bash
printf '%s\n' '$HOME/Project Notes'
printf '%s\n' "$HOME/Project Notes"
```

Hai dòng không có cùng kết quả. Dòng đầu in chuỗi có ký hiệu `$HOME`, dòng sau dùng giá trị thư mục nhà.

Bạn cũng có thể escape dấu cách khi gõ tên trực tiếp:

```bash
ls -l -- report\ draft.txt
```

Với tên dài hoặc dùng biến, quote toàn bộ đường dẫn thường dễ kiểm tra hơn việc thêm nhiều dấu gạch chéo ngược.

### 3.2. Quote ở lúc gán chưa đủ cho lúc sử dụng

```bash
file_path='report draft.txt'
ls -l -- "$file_path"
```

Dấu nháy ở phép gán giúp đặt đúng giá trị. Khi dùng biến, vẫn cần quote. Dùng `$file_path` không quote trong ngữ cảnh đối số có thể làm kết quả bị tách từ hoặc mở rộng mẫu tên tệp.

Ví dụ cần phân tích, không dùng để sửa tệp:

```bash
ls -l -- $file_path
```

`--` không ngăn shell tách giá trị biến trước khi `ls` chạy. Muốn đúng một tên, cần cả cách mở rộng biến phù hợp lẫn cú pháp tùy chọn đúng.

### 3.3. Dấu cách không phải vấn đề duy nhất

Tên tệp có thể chứa ký tự tab, xuống dòng, dấu nháy, dấu ngoặc vuông hoặc các ký tự shell khác. Trong một thành phần tên tệp Linux, ký tự NUL không được dùng và `/` đóng vai trò phân cách đường dẫn, nhưng nhiều ký tự trông bất tiện vẫn có thể xuất hiện trong tên.

Không thay thế bừa ký tự chỉ để tên nhìn đơn giản hơn trước khi biết đó là đối tượng nào. Khi cần đổi tên, dùng một nguồn được chỉ định chính xác và kiểm tra đích trước.

## 4. Tên bắt đầu bằng -: quote chưa chặn việc đọc tùy chọn

Giả sử có tệp tên `--help`. Lệnh:

```bash
ls "--help"
```

vẫn có thể yêu cầu `ls` hiển thị trợ giúp. Shell đã truyền đúng một chuỗi, nhưng chuỗi đó vẫn giống một tùy chọn hợp lệ của `ls`.

### 4.1. Kết thúc tùy chọn bằng --

Với công cụ hỗ trợ quy ước này:

```bash
ls -l -- --help
ls -l -- '-n'
```

Dấu `--` đầu tiên là mốc kết thúc tùy chọn. Những đối số sau được xử lý như toán hạng theo cú pháp của công cụ. Nó không đổi tên tệp và không phải là một tiền tố cần thêm vào tên trên đĩa.

Khi thực hiện thao tác có thay đổi dữ liệu, đặt các tùy chọn trước mốc này:

```text
công_cụ tùy_chọn -- đường_dẫn_nguồn đường_dẫn_đích
```

Không suy ra mọi chương trình đều hỗ trợ `--`. Các công cụ GNU trong bài như `ls`, `cp`, `mv`, `rm` có quy ước phù hợp, nhưng cần đọc trợ giúp của công cụ khác đang dùng.

### 4.2. Tiền tố ./ làm rõ đây là đường dẫn tương đối

Nếu tệp ở thư mục hiện tại, bạn có thể dùng:

```bash
ls -l ./--help
ls -l ./-n
```

Đối số bây giờ bắt đầu bằng `.` thay vì `-`. Bạn vẫn cần quote nếu tên chứa dấu cách:

```bash
ls -l -- './-draft notes.txt'
```

Đường dẫn tuyệt đối cũng bắt đầu bằng `/`, ví dụ `/home/linh/work/-n`. Không cần tự đổi tên chỉ vì thành phần cuối bắt đầu bằng dấu gạch ngang.

Hướng dẫn `rm` nêu cả hai cách `--` và `./` cho tên bắt đầu bằng dấu gạch tại [GNU rm manual page](https://manpages.debian.org/bookworm/coreutils/rm.1.en.html).

### 4.3. Một dấu - riêng có thể là toán hạng đặc biệt

Một số công cụ dùng toán hạng `-` để chỉ stdin hoặc stdout. Trong những trường hợp đó, `--` kết thúc tùy chọn nhưng không tự vô hiệu ý nghĩa toán hạng này.

Ví dụ, để đọc tệp thật có tên đúng một dấu gạch bằng `cat`, dùng đường dẫn:

```bash
cat -- ./-
```

Cách viết `./-` giúp phân biệt tên tệp tại CWD với quy ước đầu vào chuẩn. Khi một công cụ vẫn có hành vi lạ sau khi đã quote và thêm `--`, kiểm tra các toán hạng đặc biệt mà công cụ hỗ trợ.

## 5. Glob là mẫu chọn tên, không phải một tên cụ thể

Các ký tự không được quote như `*`, `?` hoặc `[` có thể được Bash xử lý như mẫu mở rộng tên tệp:

| Mẫu cơ bản | Ý nghĩa định hướng |
|---|---|
| `*.txt` | Các tên phù hợp kết thúc bằng `.txt` |
| `report?.txt` | Một ký tự ở vị trí `?` theo quy tắc mẫu |
| `[abc].txt` | Tên có một trong các ký tự được chọn ở vị trí ngoặc vuông |

Giả sử có một tệp tên đúng là `[draft].txt`. Nếu bạn muốn chỉ tên đó, hãy quote:

```bash
ls -l -- '[draft].txt'
```

Viết `[draft].txt` không quote có thể trở thành một mẫu chọn các tên như `d.txt` hoặc `r.txt`, tùy đối tượng tồn tại. Không dùng một mẫu chỉ vì nó nhìn gần giống tên đang muốn xử lý.

### Tệp ẩn và dấu *

Trong cấu hình Bash thường gặp không bật `dotglob`, mẫu `*` không chọn các tên bắt đầu bằng dấu chấm. `ls -a` không thay đổi quy tắc glob của shell. Ngược lại, bật `dotglob`, thiết lập `GLOBIGNORE` hoặc các tùy chọn khác có thể làm tập được chọn khác đi.

Khi không có tên khớp, Bash cũng có thể giữ nguyên mẫu, bỏ mẫu hoặc báo lỗi tùy `nullglob` và `failglob`. Quy tắc này được mô tả trong mục Filename Expansion của [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf).

Do đó, không kết luận chắc chắn một lệnh chỉ tác động các tên bạn vừa nhìn thấy mà chưa kiểm tra mẫu và trạng thái shell. Đối với một vài tệp quan trọng, chỉ rõ từng đường dẫn sẽ dễ kiểm chứng hơn mẫu rộng.

### Sao chép nội dung thư mục, kể cả tệp ẩn

Nếu mục tiêu là sao chép toàn bộ nội dung một thư mục đã xác định sang thư mục đích đã có, một dạng GNU `cp` hữu ích là:

```bash
cp -a -- 'source/.' 'backup/'
```

`source/.` chỉ nội dung từ thư mục nguồn, không cần shell mở rộng `*`, nên không bỏ dotfile theo quy tắc glob thông thường. `-a` yêu cầu sao chép theo chế độ archive; nguồn, đích và chính sách ghi đè vẫn phải được kiểm tra. Tham khảo [GNU cp manual page](https://manpages.debian.org/bookworm/coreutils/cp.1.en.html).

Ví dụ trên không phải lệnh backup hoàn chỉnh cho cơ sở dữ liệu đang chạy hoặc một cây thư mục tùy ý. Không chạy trước khi biết rõ nguồn và đích. Phần lab bên dưới dùng hai thư mục mới có dữ liệu mẫu.

## 6. Quan sát tên bất thường trước khi thao tác

Một khoảng trắng cuối tên, một ký tự tab hoặc một dấu gạch khác mã có thể rất khó nhận ra bằng mắt. Bạn cần cách hiển thị làm rõ chuỗi thay vì đoán lại tên.

### Dạng hiển thị escape

Với GNU `ls`:

```bash
ls -lbA -- .
```

`-b` yêu cầu hiển thị ký tự không in thông thường bằng dạng escape. Một lựa chọn khác là kiểu quote rõ ràng:

```bash
ls -lA --quoting-style=shell-escape-always -- .
```

Các dấu nháy hoặc dấu gạch chéo được công cụ dùng để biểu diễn không nhất thiết có mặt trong tên tệp thật. Đọc chúng như cách hiển thị; không tự thêm mọi ký hiệu nhìn thấy vào tên mới.

Trong Bash, khi đã giữ đúng đường dẫn trong biến:

```bash
printf '%q\n' "$file_path"
```

`%q` cung cấp một cách biểu diễn có escape cho shell, hữu ích để kiểm tra. Không cần `eval` lại kết quả để thao tác với tệp: vẫn dùng trực tiếp `"$file_path"`.

### Hoàn thành bằng Tab

Khi gõ trực tiếp, hoàn thành tên bằng phím Tab có thể giảm lỗi nhập dấu cách hoặc dấu ngoặc. Tuy nhiên, hãy đọc lại dòng lệnh và kiểm tra ứng viên trước khi Enter. Nếu nhiều tên gần giống nhau, hoàn thành một phần chưa chứng minh bạn đã chọn đúng đối tượng.

Một dấu gạch Unicode nhìn giống `-` có thể là ký tự khác. Không sửa đồng loạt tên chỉ theo hình thức hiển thị. Dùng tên chính xác mà công cụ đã nhận diện hoặc thao tác qua giao diện quản lý tệp khi thích hợp.

## 7. Không xử lý danh sách tên bằng cách tách đầu ra ls

Một tên có thể chứa dấu cách hoặc newline. Vì vậy, đầu ra trình bày của `ls` không phải định dạng dữ liệu đáng tin để tách thành tên rồi đưa vào lệnh xóa.

Ví dụ kiểu làm cần tránh:

```text
for f in $(ls); do ...; done
```

Command substitution và tách từ có thể biến một tên thành nhiều phần. Đổi sang `ls -1` không giải quyết trường hợp một tên có newline: khi đó một dòng không còn chắc chắn tương ứng một tên.

Khi cần tự động hóa với tên tùy ý, dùng cách giữ ranh giới đối số hoặc dấu phân cách NUL. Ví dụ GNU `find` có `-print0`; tiêu thụ dữ liệu phải dùng công cụ hiểu NUL tương ứng. Đặc điểm của `find` và cách xử lý đường dẫn được mô tả trong [GNU find manual page](https://manpages.debian.org/bookworm/findutils/find.1.en.html).

Ví dụ nâng cao chỉ để in tên dưới dạng escape trong Bash:

```bash
find "$scan_root" -mindepth 1 -maxdepth 1 -print0 |
while IFS= read -r -d '' entry; do
    printf '%q\n' "$entry"
done
```

`scan_root` phải là một đường dẫn gốc đã được xác định, tốt nhất là tuyệt đối như đường dẫn lab. Đoạn này không xóa hoặc đổi tên. `IFS=` không tự bỏ khoảng trắng, `read -r` giữ dấu gạch chéo ngược và `-d ''` dùng NUL làm ranh giới trong Bash.

Không mở rộng đoạn xem trước thành thao tác ghi hàng loạt nếu chưa đánh giá phạm vi, liên kết, đối tượng thay đổi trong lúc chạy và cách xử lý lỗi. Với bài này, một số đường dẫn chỉ rõ là đủ để học thao tác cơ bản.

## 8. Quy trình trước thao tác có thay đổi dữ liệu

Đối với sao chép, đổi tên hoặc xóa, hãy làm theo một chuỗi kiểm tra cụ thể:

1. Xác nhận thư mục làm việc hoặc dùng đường dẫn tuyệt đối đã biết.
2. Liệt kê đúng đối tượng bằng `ls -ld -- "$file_path"`; kiểm tra nó là tệp, thư mục hay liên kết.
3. Kiểm tra đường dẫn đích, các tệp đang có và chính sách ghi đè.
4. Quote biến và đường dẫn; đặt tùy chọn trước `--` nếu công cụ hỗ trợ.
5. Chạy một thao tác nhỏ, đọc thông báo và kiểm tra lại kết quả.

`mv -i` hỏi trước khi ghi đè đích theo quy tắc công cụ, không hỏi trước mọi lần đổi tên. Nó không sửa lỗi chọn nhầm nguồn. Các tùy chọn được mô tả tại [GNU mv manual page](https://manpages.debian.org/bookworm/coreutils/mv.1.en.html).

`rm -i` hỏi trước khi xóa từng đối tượng, nhưng `rm` không tự chuyển tệp vào Thùng rác của desktop. Câu hỏi xác nhận là cơ hội đọc lại tên, không phải cơ chế backup hoặc undo.

Không thêm `-f`, quyền quản trị hay chế độ đệ quy để xử lý một lỗi chỉ do dấu cách hoặc tên giống tùy chọn. Trước hết sửa cách truyền đối số.

## 9. Thực hành trong một thư mục riêng

### 9.1. Tạo dữ liệu mẫu

Mở Bash trên Ubuntu bằng tài khoản thường:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-filenames.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi lệnh thành công và đường dẫn được in là thư mục mới do `mktemp` tạo. Nếu biến rỗng hoặc công cụ báo lỗi, dừng; không thay bằng một thư mục chứa tài liệu thật.

```bash
mkdir -p -- "$lab_root/source" "$lab_root/copy"
mkdir -p -- "$lab_root/source/folder with spaces"
printf 'cau hinh mau\n' > "$lab_root/source/.lab-settings"
printf 'ban nhap\n' > "$lab_root/source/report draft.txt"
printf 'ten bat dau bang gach\n' > "$lab_root/source/-n"
printf 'day la tep, khong phai tro giup\n' > "$lab_root/source/--help"
printf 'dau ngoac trong ten\n' > "$lab_root/source/[draft].txt"
```

Các đường dẫn đều nằm trong cây lab mới. Những tệp này không phải cấu hình thật của ứng dụng. Giữ cùng terminal để biến `lab_root` còn có giá trị.

### 9.2. So sánh việc hiển thị tệp ẩn

```bash
ls -- "$lab_root/source"
ls -A -- "$lab_root/source"
ls -la -- "$lab_root/source"
```

Ghi nhận:

- Lần nào có `.lab-settings`?
- Lần nào có `.` và `..`?
- Thư mục `folder with spaces` được biểu diễn thế nào trên terminal của bạn?

Đừng dựa vào dấu nháy hiển thị để kết luận đó là ký tự trong tên.

### 9.3. Đọc từng tên chính xác

```bash
file_path="$lab_root/source/report draft.txt"
ls -l -- "$file_path"
cat -- "$file_path"
printf 'Bieu dien ten: %q\n' "$file_path"
cat -- "$lab_root/source/[draft].txt"
```

Thử các tên bắt đầu bằng dấu gạch trong một subshell để không đổi CWD của shell chính:

```bash
(
    cd -- "$lab_root/source" || exit
    ls -l -- -n --help
    cat -- -n
    cat -- ./--help
)
```

Các đối số sau `--` là tên cần xử lý cho những công cụ này. Không bỏ `--` để thử với thao tác ghi hoặc xóa.

### 9.4. Xem trước hai tập tên bằng Bash

Khối sau chỉ liệt kê các đối tượng mà mẫu chọn, không thay đổi tệp. Thiết lập shell chỉ nằm trong subshell:

```bash
(
    cd -- "$lab_root/source" || exit
    unset GLOBIGNORE
    set +f
    shopt -u dotglob failglob
    shopt -s nullglob

    entries=( ./* )
    printf 'Chua bat dotglob: %s doi tuong\n' "${#entries[@]}"
    for entry in "${entries[@]}"; do
        printf '%q\n' "$entry"
    done

    shopt -s dotglob
    entries=( ./* )
    printf 'Da bat dotglob: %s doi tuong\n' "${#entries[@]}"
    for entry in "${entries[@]}"; do
        printf '%q\n' "$entry"
    done
)
```

`entries` là mảng Bash; `"${entries[@]}"` giữ mỗi phần tử thành một đối số riêng. `nullglob` tránh giữ nguyên chuỗi mẫu khi không có kết quả; phần lab hiện có các đối tượng mẫu nên bạn còn có thể đối chiếu số lượng. Không cần ghi những thiết lập này vào `.bashrc`.

### 9.5. Sao chép cả tệp ẩn sang đích đã chuẩn bị

Xem nguồn và đích trước:

```bash
ls -lA -- "$lab_root/source"
ls -lA -- "$lab_root/copy"
```

Đích `copy` mới tạo phải chưa có dữ liệu từ lần thử khác. Sau khi xác nhận:

```bash
cp -a -i -- "$lab_root/source/." "$lab_root/copy/"
ls -lA -- "$lab_root/copy"
```

Kiểm tra `.lab-settings`, tên có dấu cách, hai tên bắt đầu bằng gạch và tên có ngoặc đều được sao chép. Nếu chạy lại và xuất hiện câu hỏi ghi đè, đọc đúng tệp rồi quyết định; không tự động trả lời đồng ý hàng loạt.

### 9.6. Đổi tên đúng một bản sao

Thao tác ở thư mục `copy`, giữ nguyên nguồn:

```bash
ls -l -- "$lab_root/copy/report draft.txt"
ls -lA -- "$lab_root/copy"
mv -i -- "$lab_root/copy/report draft.txt" "$lab_root/copy/report final.txt"
ls -lA -- "$lab_root/copy"
```

Xác nhận bản sao đã có tên mới và tệp nguồn `source/report draft.txt` vẫn còn. `mv -i` chỉ hỏi khi có tình huống ghi đè phù hợp; không có câu hỏi không đồng nghĩa lệnh không chạy.

### 9.7. Xóa đúng một tệp mẫu

Chỉ xóa bản sao `--help`, sau khi đã xem rõ:

```bash
ls -l -- "$lab_root/copy/--help"
rm -i -- "$lab_root/copy/--help"
ls -lA -- "$lab_root/copy"
```

Đọc đường dẫn trong câu hỏi của `rm`; chỉ trả lời đồng ý nếu đúng tệp mẫu trong thư mục lab. Nếu chọn không, tệp vẫn phải còn. Đối chiếu kết quả với lựa chọn của bạn; không coi tệp còn lại là lỗi khi chính bạn đã từ chối xóa.

Bài không yêu cầu xóa đệ quy thư mục lab. Có thể giữ lại để xem cấu trúc. Thư mục tạm có thể được hệ thống dọn về sau, nên không dùng nó để lưu dữ liệu cần giữ.

## 10. Bài tập tự giải

### Câu 1 — Chọn đúng một tên

Bạn đang ở thư mục có tệp tên `Project Notes.txt`. Viết lệnh xem thông tin bằng `ls -l` sao cho shell truyền đúng một đường dẫn. Nếu tên được giữ trong biến `file_path`, viết lại lệnh đó.

### Câu 2 — Tên giống tùy chọn

Có tệp tên `--version` tại CWD. Vì sao `ls "--version"` có thể không liệt kê tệp? Viết hai cách chỉ rõ tệp, một dùng `--` và một dùng `./`.

### Câu 3 — Tệp ẩn bị bỏ sót

Một người chỉ sao chép các tên được chọn bởi mẫu `source/*` trong Bash chưa bật `dotglob`, rồi thấy tệp `.settings` không có ở bản sao. Nguyên nhân nằm ở quyền đọc hay có thể ở quy tắc chọn tên? Nêu cách kiểm tra và một cách sao chép nội dung thư mục không dựa vào mẫu đó.

### Câu 4 — Hai lớp bảo vệ

Biến `file_path` chứa `draft report.txt`. Dòng `ls -l -- $file_path` vẫn có thể sai ở đâu? Ngược lại, vì sao chỉ thêm nháy kép chưa đủ để tên `--help` luôn được công cụ hiểu là tệp?

### Câu 5 — Xóa và khả năng khôi phục

Người học dùng `rm -i` với đúng một tệp, trả lời đồng ý, rồi tìm tệp trong Thùng rác desktop. Kỳ vọng đó có đúng không? Điều gì cần được chuẩn bị trước nếu tệp có giá trị?

### Câu 6 — Danh sách một dòng một tên

Vì sao `ls -1` chưa đủ làm định dạng danh sách đáng tin để đưa vào một vòng lặp xử lý mọi tên tệp? Nêu cách giữ ranh giới tên khi tự động hóa với tên bất thường.

### Câu 7 — Dự đoán tập mẫu trong lab

Từ cây `source` vừa tạo, trước khi thêm bất kỳ đối tượng nào khác:

1. Mẫu `./*` không bật `dotglob` chọn bao nhiêu đối tượng?
2. Bật `dotglob` thì chọn bao nhiêu?
3. Số lượng này có tự chứng minh mọi đối tượng đều là tệp thường không?

Giả định các thiết lập đúng như khối xem trước của lab và tất cả lệnh tạo mẫu đã thành công.

## 11. Hướng dẫn tự đối chiếu

### Kết quả thực hành cần quan sát

| Bước | Kết quả cần kiểm chứng |
|---|---|
| Liệt kê mặc định | Thông thường chưa thấy `.lab-settings` |
| Liệt kê với `-A` | Có `.lab-settings`, không thêm `.` và `..` vào danh sách thông thường |
| Đọc tên có dấu cách | Nội dung tệp mẫu được đọc, không bị tách thành hai đường dẫn |
| Đọc `-n` và `--help` | Công cụ nhận chúng là tệp theo cú pháp đã chỉ rõ |
| Mẫu không có dotglob | Có 5 đối tượng cấp đầu, gồm một thư mục và bốn tệp không ẩn |
| Mẫu có dotglob | Có thêm `.lab-settings`, tổng 6 đối tượng cấp đầu |
| Sao chép bằng `source/.` | Bản sao có các đối tượng mẫu, gồm cả tệp ẩn |
| Đổi tên bản sao | `copy/report final.txt` có mặt, tên cũ ở copy không còn sau khi đổi thành công |
| Kiểm tra nguồn | `source/report draft.txt` vẫn giữ nguyên |
| Xóa tương tác | Bản sao `--help` chỉ mất nếu đã chọn đồng ý và thao tác thành công |

Những dấu nháy hoặc escape do `ls` và `%q` hiển thị có thể khác hình thức theo môi trường. Điều cốt lõi là ranh giới đúng từng đường dẫn và tác động đúng lên đối tượng.

### Gợi ý đáp án

**Câu 1.** Có thể dùng `ls -l -- 'Project Notes.txt'`. Với biến, dùng `ls -l -- "$file_path"`. Quote ở lúc truyền biến giúp giữ đúng một đối số.

**Câu 2.** Nháy kép chỉ ảnh hưởng bước shell; `ls` vẫn có thể nhận `--version` là tùy chọn. Dùng `ls -l -- --version` hoặc `ls -l ./--version`. Có thể kết hợp cả `--` và đường dẫn có tiền tố nếu muốn trình bày nhất quán.

**Câu 3.** Mẫu có thể đã không chọn tệp ẩn ngay từ đầu, chưa cần suy ra lỗi quyền. Xem nguồn và đích bằng `ls -lA`; kiểm tra cách chọn tên và thông báo của lệnh sao chép. Với nguồn/đích đã xác định và đích đã tồn tại, có thể dùng dạng `cp -a -- 'source/.' 'backup/'`, kèm chính sách ghi đè phù hợp.

**Câu 4.** Biến không quote có thể bị tách thành nhiều từ trước khi `ls` thấy `--`. Ngược lại, quote một tên giống tùy chọn giữ đúng chuỗi nhưng không chặn chương trình phân tích chuỗi đó làm tùy chọn. Cần xử lý đúng cả bước shell lẫn cú pháp công cụ.

**Câu 5.** Không. `rm` không tự đưa tệp vào Thùng rác desktop. Với dữ liệu cần giữ, chuẩn bị bản sao có thể khôi phục và xác nhận đúng nguồn; không dựa vào câu hỏi của `-i` như một cách hoàn tác.

**Câu 6.** Tên có thể chứa newline, nên ranh giới dòng không luôn là ranh giới tên. Dùng cơ chế truyền từng đối số trực tiếp, mảng đúng cách hoặc NUL từ đầu đến cuối với các công cụ tương ứng. Không tách đầu ra trình bày của `ls` bằng khoảng trắng.

**Câu 7.** Lần đầu là 5, lần sau là 6. Trong đó có thư mục `folder with spaces`, nên số đối tượng không đồng nghĩa số tệp thường. Cần xem loại đối tượng nếu bước tiếp theo chỉ cho phép xử lý tệp thường.

Trước khi tác động lên dữ liệu, hãy kiểm chứng tên đầy đủ, ranh giới đối số, cách công cụ hiểu tùy chọn và đối tượng đích. Khi những điều đó rõ ràng, tên ẩn, tên có dấu cách hoặc tên bắt đầu bằng dấu gạch đều có thể được xử lý bằng cú pháp cụ thể.