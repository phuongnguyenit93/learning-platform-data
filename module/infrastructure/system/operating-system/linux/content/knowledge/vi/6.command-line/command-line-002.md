# Cấu trúc câu lệnh, tùy chọn, đối số và mã thoát

Một câu lệnh Linux không chỉ là một chuỗi ký tự để sao chép vào terminal. Trong công việc quản trị Ubuntu, người dùng cần biết chương trình nào sẽ chạy, tùy chọn nào thay đổi hành vi, dữ liệu nào được xử lý và chương trình báo kết quả ra sao. Đọc được các thành phần đó giúp bạn sửa một lệnh sai mà không phải thử ngẫu nhiên, đồng thời chuẩn bị cho việc viết script quản trị.

Bài học dùng Bash trên Ubuntu và các tiện ích GNU thường có sẵn. Các ví dụ thực hành không cần `sudo`, không cài gói và không sửa cấu hình hệ thống. Cú pháp tùy chọn của từng chương trình vẫn phải được tra theo tài liệu của chính chương trình đó.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tên lệnh, tùy chọn, giá trị của tùy chọn và toán hạng.
- Xác định ranh giới đối số khi có dấu cách, dấu nháy và biến.
- Đọc dòng mô tả cú pháp trong trang trợ giúp.
- Hiểu vai trò của `--` khi tên tệp bắt đầu bằng dấu gạch ngang.
- Lưu và diễn giải mã thoát, thay vì suy đoán kết quả từ nội dung trên màn hình.
- Dùng mã thoát trong `if`, `&&`, `||` và nhận biết giới hạn khi kiểm tra một pipeline.

## 1. Nhìn một câu lệnh theo từng thành phần

Với phần lớn lệnh đơn giản, bạn có thể bắt đầu bằng mô hình:

```text
ten_lenh [tuy_chon ...] [toan_hang ...]
```

Trong mô hình trên, dấu ngoặc vuông biểu thị thành phần có thể không xuất hiện; dấu ba chấm biểu thị thành phần có thể lặp lại. Đây là ký hiệu mô tả, không phải các ký tự phải nhập vào terminal.

Ví dụ:

```bash
ls -l -a -- /etc
```

| Thành phần | Vai trò trong ví dụ |
|---|---|
| `ls` | Tên lệnh, yêu cầu liệt kê thông tin tệp hoặc thư mục |
| `-l` | Tùy chọn chọn dạng liệt kê dài |
| `-a` | Tùy chọn bao gồm cả tên bắt đầu bằng dấu chấm |
| `--` | Dấu kết thúc danh sách tùy chọn theo quy ước được `ls` hỗ trợ |
| `/etc` | Toán hạng: thư mục cần liệt kê |

Một cách gọi khác thường gặp là “đối số của lệnh”. Theo nghĩa rộng, các giá trị đứng sau tên lệnh và được truyền cho chương trình đều là đối số, bao gồm cả `-l`, `-a`, `--` và `/etc`. Khi cần phân tích chính xác, ta dùng các tên hẹp hơn:

- **Tùy chọn — option:** lựa chọn cách chương trình hoạt động.
- **Đối số của tùy chọn — option argument:** giá trị đi kèm một tùy chọn cần dữ liệu.
- **Toán hạng — operand:** đối tượng hoặc dữ liệu chính mà chương trình xử lý, chẳng hạn tên tệp, thư mục hay mẫu tìm kiếm, tùy cú pháp.

Vì vậy, “tùy chọn” và “đối số” không phải hai nhóm hoàn toàn loại trừ nhau. Tùy chọn cũng được truyền qua danh sách đối số, nhưng có vai trò riêng khi chương trình phân tích danh sách đó.

### Shell và chương trình chia nhau công việc

Khi bạn nhấn Enter, Bash xử lý cú pháp shell, các dấu nháy và phép khai triển trước khi gọi lệnh. Chương trình sau đó nhận các đối số và diễn giải tùy chọn theo quy tắc của nó. Chẳng hạn, Bash giữ `"bao cao.txt"` thành một đối số; chương trình nhận tên `bao cao.txt`, không nhận hai dấu nháy bao quanh. Tài liệu [Bash về lệnh đơn giản](https://man7.org/linux/man-pages/man1/bash.1.html) mô tả việc truyền các từ còn lại thành đối số của lệnh.

Phân biệt hai lớp này giúp khoanh vùng lỗi:

- Bạn quên dấu nháy, làm một đường dẫn bị tách thành hai đối số: xem lại cách viết câu lệnh cho shell.
- Bạn dùng một tùy chọn không tồn tại: xem lại cú pháp của chương trình.
- Bạn nhập đúng cú pháp nhưng tệp không tồn tại: kiểm tra đối tượng và đường dẫn.

## 2. Tùy chọn ngắn, tùy chọn dài và giá trị đi kèm

### 2.1. Tùy chọn không cần giá trị

Nhiều tiện ích dùng một dấu gạch ngang trước tùy chọn ngắn:

```bash
ls -l -a -h /etc
```

Với `ls`, ba tùy chọn ngắn trên có thể được gộp:

```bash
ls -lah /etc
```

`-l` chọn dạng dài, `-a` bao gồm các tên ẩn và `-h` biểu diễn kích thước theo đơn vị dễ đọc khi dùng trong dạng hiển thị phù hợp. Việc gộp này có nghĩa vì cả ba tùy chọn trong ví dụ đều không nhận giá trị riêng.

Không suy ra rằng mọi lệnh đều cho phép gộp tùy chọn, hoặc cùng một chữ cái luôn có cùng nghĩa. Ví dụ, `-h` ở chương trình này có thể nói về kích thước, nhưng ở chương trình khác lại dùng cho trợ giúp hoặc một chức năng khác.

### 2.2. Tùy chọn cần giá trị

Xét lệnh đọc tối đa năm dòng đầu của một tệp:

```bash
head -n 5 /etc/os-release
```

Ở đây:

- `head` là tên lệnh.
- `-n` là tùy chọn cần một giá trị số dòng.
- `5` là giá trị của `-n`, không phải tên tệp.
- `/etc/os-release` là toán hạng tệp đầu vào.

Tiện ích GNU `head` cũng chấp nhận:

```bash
head --lines=5 /etc/os-release
```

Hai cách viết đều chọn số dòng là 5. Dấu `=` gắn giá trị vào tùy chọn dài thành một đối số. Một số chương trình còn cho phép viết giá trị cách tùy chọn bằng dấu cách; hãy đọc phần mô tả cụ thể để biết những dạng nào được hỗ trợ.

Nếu viết `head -n /etc/os-release`, đường dẫn có thể bị đọc ở vị trí cần số dòng. Vấn đề lúc này là thiếu hoặc sai giá trị của tùy chọn, chứ không đơn thuần là “không tìm thấy tệp”.

### 2.3. Thứ tự và phạm vi tùy chọn

Một thói quen dễ đọc là đặt tùy chọn trước toán hạng:

```bash
head -n 5 /etc/os-release
```

Một số tiện ích GNU chấp nhận tùy chọn sau toán hạng, nhưng đó không phải quy tắc áp dụng cho mọi chương trình hoặc mọi môi trường. Tài liệu [tùy chọn chung của GNU Coreutils](https://gnu.org/software/coreutils/manual/coreutils.pdf) nêu cả cách xử lý thông thường lẫn các ngoại lệ. Khi viết hướng dẫn hoặc script, nên dùng thứ tự được tài liệu của lệnh mô tả rõ.

Một lệnh có lệnh con cũng có thể có nhiều lớp cú pháp. Trong ví dụ minh họa:

```text
systemctl --no-pager status ten-don-vi.service
```

`systemctl` là chương trình, `--no-pager` là tùy chọn, `status` là lệnh con và `ten-don-vi.service` là tên đơn vị cần kiểm tra. Chuỗi `ten-don-vi.service` là tên minh họa, cần thay bằng đơn vị thực tế. Không phải mọi từ sau tên chương trình đều là đường dẫn tệp.

## 3. Đếm đối số: khoảng trắng và dấu nháy rất quan trọng

Xem hai câu lệnh chỉ in dữ liệu, không sửa tệp:

```bash
printf '<%s>\n' bao cao.txt
printf '<%s>\n' 'bao cao.txt'
```

Câu lệnh thứ nhất in:

```text
<bao>
<cao.txt>
```

Câu lệnh thứ hai in:

```text
<bao cao.txt>
```

Trong câu lệnh đầu, `bao` và `cao.txt` là hai đối số dữ liệu khác nhau. Trong câu lệnh sau, dấu nháy đơn giữ toàn bộ `bao cao.txt` thành một đối số. Định dạng `<%s>\n` giúp nhìn rõ ranh giới từng giá trị được `printf` in ra.

Dấu cách bên trong một tên tệp không phải điều bất thường. Sai sót nằm ở việc không bảo toàn ranh giới của tên đó khi truyền cho lệnh.

### 3.1. Dấu nháy đơn, dấu nháy kép và dấu gạch chéo ngược

| Cách viết | Ý nghĩa cơ bản trong Bash |
|---|---|
| `'bao cao.txt'` | Giữ nguyên chuỗi bên trong, không khai triển biến |
| `"bao cao.txt"` | Giữ chuỗi thành một đối số; vẫn cho phép những phép khai triển như biến |
| `bao\ cao.txt` | Dấu `\` bảo vệ dấu cách ngay sau nó |

Ví dụ với biến:

```bash
ten_tep='bao cao.txt'
printf '<%s>\n' "$ten_tep"
printf '<%s>\n' '$ten_tep'
```

Kết quả lần lượt là:

```text
<bao cao.txt>
<$ten_tep>
```

Dấu nháy kép cho phép Bash lấy giá trị của biến; dấu nháy đơn giữ nguyên văn bản `$ten_tep`. Trong những ví dụ này, dùng `"$ten_tep"` bảo toàn giá trị thành một đối số, kể cả khi giá trị có dấu cách hoặc rỗng. Đây là cách viết phù hợp cho một biến chứa một đường dẫn. Các quy tắc dấu nháy được trình bày trong [Bash Reference Manual, phần Quoting](https://www.gnu.org/software/bash/manual/bash.pdf#page=12).

Không biến kiến thức này thành quy tắc “bọc cả câu lệnh trong dấu nháy”. Ví dụ:

```bash
'ls -l /etc'
```

không có nghĩa là chạy `ls` với hai đối số. Bash nhận toàn bộ chuỗi đó ở vị trí tên lệnh và cố tìm một lệnh có tên như vậy.

### 3.2. Ký tự đại diện có thể làm số đối số thay đổi

Khi không được bảo vệ bằng dấu nháy, mẫu như `*.log` có thể được Bash khai triển thành các tên tệp phù hợp trong thư mục hiện tại, trước khi chương trình chạy. Vì thế, câu lệnh bạn nhìn thấy có thể chứa một mẫu nhưng chương trình lại nhận nhiều tên tệp.

So sánh:

```bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
```

Lệnh đầu phụ thuộc vào các tệp hiện có và thiết lập shell; lệnh sau in nguyên văn `<*.log>`. Khi chưa có tên phù hợp, Bash mặc định thường giữ nguyên mẫu; các tùy chọn shell có thể thay đổi hành vi này. Không dự đoán số đối số của mẫu đại diện nếu chưa biết thư mục và thiết lập đang dùng.

### 3.3. Những ký tự thuộc cú pháp shell

Các ký tự như `|`, `>`, `;`, `&&` và `||` có ý nghĩa điều khiển khi không được bảo vệ. Chúng không tự động trở thành dữ liệu của chương trình.

Ví dụ:

```bash
printf '%s\n' 'a|b'
```

in chuỗi `a|b`. Còn một dấu `|` đứng ngoài dấu nháy dùng để nối luồng giữa hai lệnh. Tương tự, trong lệnh:

```bash
printf '%s\n' 'ready' > ket-qua.txt
```

Bash xử lý `>` và đường dẫn đích để chuyển hướng đầu ra; `printf` không nhận `>` làm đối số. Lệnh này tạo hoặc ghi đè `ket-qua.txt` trong thư mục hiện tại, vì vậy chỉ dùng trong thư mục thực hành do bạn kiểm soát.

## 4. Dấu `--` và tên tệp bắt đầu bằng `-`

Giả sử thư mục hiện tại có tệp tên `-bao-cao`. Nếu viết:

```bash
ls -l -bao-cao
```

`ls` có thể cố phân tích `-bao-cao` như một nhóm tùy chọn. Đặt tên đó trong dấu nháy không giải quyết lớp phân tích này:

```bash
ls -l '-bao-cao'
```

Dấu nháy được shell xử lý trước, nên chương trình vẫn nhận một đối số bắt đầu bằng `-`.

Với `ls`, có thể kết thúc danh sách tùy chọn:

```bash
ls -l -- -bao-cao
```

Hoặc dùng đường dẫn tương đối có tiền tố `./`:

```bash
ls -l ./-bao-cao
```

Trong cách thứ hai, đối số bắt đầu bằng dấu chấm, không bắt đầu bằng dấu gạch ngang. Hai cách trên minh họa hai vấn đề khác nhau: dấu nháy bảo toàn ranh giới đối số cho shell; `--` thông báo cho chương trình ngừng nhận tùy chọn. Quy ước `--` được mô tả trong [GNU Coreutils: Common options](https://gnu.org/software/coreutils/manual/coreutils.pdf).

Một dấu `-` đứng riêng lại có thể có ý nghĩa khác. Chẳng hạn, nhiều tiện ích đọc văn bản dùng nó để chỉ đầu vào chuẩn. Đó là quy ước của tiện ích; không tự hiểu `-` và `--` là tương đương.

## 5. Đọc trợ giúp mà không nhập nhầm ký hiệu mô tả

Các cách tra cứu thường dùng trên Ubuntu:

```bash
head --help
man head
help cd
```

`--help` thường gặp ở tiện ích GNU; `man` mở trang hướng dẫn nếu trang đó đã được cài; `help` là cơ chế trợ giúp của Bash cho các lệnh tích hợp như `cd`. Không phải chương trình nào cũng hỗ trợ đủ cả ba cách này.

Một dòng mô tả cú pháp có thể có dạng:

```text
head [OPTION]... [FILE]...
```

Đọc như sau:

| Ký hiệu | Cách hiểu |
|---|---|
| `head` | Tên lệnh cần nhập |
| `[OPTION]` | Có thể có tùy chọn, cũng có thể không |
| `[FILE]` | Có thể có toán hạng tệp |
| `...` | Thành phần trước đó có thể xuất hiện nhiều lần |
| `NUM`, `FILE`, `PATTERN` trong mô tả | Tên thay thế cho một giá trị thực tế |

Không nhập nguyên chữ `FILE` nếu bạn muốn đọc một tệp khác. Không nhập các dấu ngoặc chỉ dùng để mô tả. Đặc biệt, nếu tài liệu dùng `<ten-tep>` làm chỗ giữ chỗ, bạn phải thay cả cụm đó bằng tên thực tế; dấu `<` và `>` khi nhập nguyên văn có thể bị shell hiểu là chuyển hướng.

Khi đọc một tùy chọn, hãy tìm ba thông tin: nó làm gì, có cần giá trị không, và giá trị hợp lệ là gì. Đọc tiếp phần mã thoát nếu bạn định dùng lệnh trong kiểm tra hoặc tự động hóa.

## 6. Mã thoát là một kênh kết quả riêng

Một lệnh có thể cung cấp:

- Dữ liệu qua đầu ra chuẩn, thường gọi là **stdout**.
- Thông báo chẩn đoán qua đầu ra lỗi chuẩn, thường gọi là **stderr**.
- Một số nguyên báo trạng thái hoàn tất, gọi là **mã thoát — exit status**.

Mã thoát không tự xuất hiện trên màn hình. Trong Bash, bạn đọc mã của lệnh vừa hoàn tất qua `$?`.

```bash
true
printf 'Ma thoat: %d\n' "$?"

false
printf 'Ma thoat: %d\n' "$?"
```

Hai dòng kết quả dự kiến là:

```text
Ma thoat: 0
Ma thoat: 1
```

`true` và `false` là các lệnh hữu ích để thử cơ chế trạng thái: chúng không cần in nội dung để báo kết quả. Ngược lại, một lệnh in nhiều dòng cũng chưa đủ chứng minh toàn bộ công việc đã thành công.

Đối với điều kiện của shell, `0` biểu thị thành công hoặc đúng; giá trị khác `0` biểu thị không thành công hoặc sai. Đây là quy ước đánh giá điều kiện của shell, không phải phép so sánh số thông thường mà bạn có thể quen trong ngôn ngữ khác.

### 6.1. Lưu `$?` ngay sau lệnh cần kiểm tra

Cách rõ ràng là lưu vào một biến:

```bash
false
ma_thoat=$?
printf 'Lenh false tra ve: %d\n' "$ma_thoat"
```

Tránh làm như sau:

```bash
false
printf '%s\n' 'Da chay xong'
printf 'Ma thoat: %d\n' "$?"
```

Ở dòng cuối, `$?` phản ánh lệnh `printf` ngay trước đó, không còn phản ánh `false`. Nếu `printf` thành công, bạn sẽ thấy `0` và có thể kết luận nhầm.

Ngay cả một lệnh gán thông thường cũng có trạng thái riêng. Dòng `ma_thoat=$?` lấy giá trị cũ trước khi phép gán hoàn tất, nên biến giữ đúng mã cần lưu; sau đó hãy đọc biến ấy. Các quy tắc về mã thoát và `$?` được mô tả trong [Bash Reference Manual, phần Exit Status](https://www.gnu.org/software/bash/manual/bash.pdf#page=54).

### 6.2. Các mã thường gặp và giới hạn diễn giải

| Mã | Cách hiểu trong bối cảnh Bash và chương trình được gọi |
|---|---|
| `0` | Shell đánh giá là thành công |
| `1` | Thường là không thành công hoặc điều kiện không đúng; ý nghĩa chi tiết phụ thuộc lệnh |
| `2` | Có thể là lỗi sử dụng hoặc lỗi khác theo quy ước của chương trình; không có một nghĩa chung cho mọi lệnh |
| `126` | Bash tìm thấy lệnh nhưng không thể thực thi |
| `127` | Bash không tìm thấy lệnh cần chạy |
| `128 + N` | Cách Bash biểu diễn trường hợp lệnh kết thúc do tín hiệu số `N` |

Trong Bash, các mã được quan sát ở đây thuộc khoảng `0` đến `255`. Nếu thấy `126`, cần đọc thêm chẩn đoán và kiểm tra khả năng thực thi; không nên tự động thêm quyền hoặc dùng `sudo`. Nếu thấy `127`, hãy kiểm tra chính tả tên lệnh, đường dẫn và việc chương trình có được cài hay không. Không có bảng mã nào thay thế được tài liệu riêng và thông báo lỗi của chương trình.

### 6.3. Không tìm thấy dữ liệu có thể là một kết quả hợp lệ

GNU `grep` minh họa rõ điều này. Trong cách dùng thông thường:

| Mã của `grep` | Ý nghĩa |
|---|---|
| `0` | Có dòng được chọn theo điều kiện tìm kiếm |
| `1` | Không có dòng nào được chọn |
| `2` | Có lỗi, chẳng hạn không đọc được tệp |

`1` trong trường hợp này không tự chứng minh tệp hỏng hay chương trình bị lỗi. Nếu bạn đang hỏi “có thông báo này không?”, câu trả lời “không có” là thông tin cần xử lý. Khi dùng biến thể `grep` khác, hoặc các tùy chọn đặc biệt như `-q`, cần kiểm tra lại tài liệu; GNU `grep -q` có ngoại lệ khi đã tìm thấy dòng phù hợp dù đồng thời có lỗi. Tham khảo [GNU grep, phần Exit Status](https://www.gnu.org/s/grep/manual/grep.pdf#page=15).

Chuyển hướng dữ liệu cũng không thay đổi trực tiếp quy ước này:

```bash
grep -F -- 'boot ready' nhat-ky.txt > /dev/null
ma_thoat=$?
```

Đầu ra chuẩn được bỏ đi, nhưng mã thoát vẫn cần được kiểm tra và thông báo lỗi vẫn có thể xuất hiện trên stderr. Mặt khác, nếu bản thân thao tác chuyển hướng thất bại thì lệnh có thể chưa chạy; đó cũng là một nguyên nhân cần đọc chẩn đoán.

## 7. Dùng mã thoát để chọn lệnh tiếp theo

### 7.1. Kiểm tra trực tiếp bằng `if`

Bạn không bắt buộc in `$?` rồi mới kiểm tra. Bash có thể dùng kết quả của lệnh làm điều kiện:

```bash
if grep -F -- 'boot ready' nhat-ky.txt > /dev/null; then
    printf '%s\n' 'Co thong bao boot ready'
else
    ma_thoat=$?
    printf 'Khong di vao nhanh thanh cong; ma grep = %d\n' "$ma_thoat"
fi
```

Ví dụ trên giả định `nhat-ky.txt` là tệp thực hành trong thư mục hiện tại. Nhánh `then` chạy khi `grep` trả về `0`. Nhánh `else` có thể xuất phát từ không khớp mẫu hoặc từ lỗi; muốn tách hai tình huống, phải xem mã đã lưu. Dòng lưu mã nằm đầu nhánh `else` để chưa có lệnh khác ghi đè trạng thái cần đọc.

Không viết `if [ $? ]; then` để kiểm tra “mã bằng 0”: phép thử ấy chủ yếu kiểm tra chuỗi có rỗng không, và chuỗi `0` cũng không rỗng. Cách trực tiếp `if ten_lenh ...; then` tránh sự nhầm lẫn này. Nếu đã lưu mã trong biến, có thể so sánh số bằng `[ "$ma_thoat" -eq 0 ]`.

### 7.2. Phân biệt `;`, `&&` và `||`

| Cấu trúc | Khi nào lệnh B chạy? |
|---|---|
| `A; B` | Sau khi A kết thúc, không phụ thuộc A thành công hay thất bại |
| `A && B` | Chỉ khi A trả về `0` |
| `A || B` | Chỉ khi A trả về khác `0` |

Ví dụ chỉ in thông báo:

```bash
true && printf '%s\n' 'Nhanh thanh cong'
false || printf '%s\n' 'Nhanh khong thanh cong'
false; printf '%s\n' 'Van chay lenh sau'
```

Ba dòng `printf` đều được thực hiện. Với trường hợp quản trị cần tuần tự phụ thuộc, chẳng hạn chỉ kiểm tra tệp sau khi chuyển thành công vào thư mục, `&&` thể hiện điều kiện đó:

```bash
cd /etc && head -n 5 os-release
```

Lệnh này thay đổi thư mục hiện tại nếu `cd` thành công. Nếu muốn tránh tác động đến thư mục của shell đang dùng, có thể đặt trong một subshell:

```bash
(cd /etc && head -n 5 os-release)
```

Các toán tử danh sách dùng mã thoát theo quy tắc của [Bash về lệnh và danh sách điều kiện](https://man7.org/linux/man-pages/man1/bash.1.html).

Không coi `A && B || C` là phép thay thế tổng quát cho `if A; then B; else C; fi`. Trong cấu trúc đầu, nếu A thành công nhưng B thất bại thì C vẫn có thể chạy. Khi có hai nhánh nghiệp vụ rõ ràng, `if` thường diễn đạt ý định dễ hiểu hơn.

## 8. Mã thoát của pipeline cần được hiểu riêng

Pipeline nối đầu ra của lệnh này với đầu vào của lệnh sau:

```bash
lenh_A | lenh_B
```

Khi `pipefail` chưa bật, mã thoát của pipeline trong Bash lấy từ lệnh cuối. Điều đó có nghĩa lệnh cuối thành công chưa bảo đảm lệnh đầu thành công.

Hai ví dụ sau dùng subshell để không thay đổi tùy chọn của shell hiện tại:

```bash
(
    set +o pipefail
    false | true
    printf 'Khong bat pipefail: %d\n' "$?"
)

(
    set -o pipefail
    false | true
    printf 'Co bat pipefail: %d\n' "$?"
)
```

Kết quả dự kiến:

```text
Khong bat pipefail: 0
Co bat pipefail: 1
```

Khi bật `pipefail`, pipeline có mã khác `0` nếu có thành phần không thành công; nếu nhiều thành phần khác `0`, Bash chọn mã của thành phần khác `0` nằm ngoài cùng bên phải. Nếu tất cả thành công, pipeline trả về `0`. Đây là quy tắc của [Bash Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).

Điểm cần nhớ ở mức nhập môn: trước khi dùng `$?` để kết luận về cả một chuỗi xử lý, hãy xác định câu lệnh vừa chạy là một lệnh đơn hay một pipeline, và `pipefail` đang ở trạng thái nào. Việc bật tùy chọn này có thể làm thay đổi luồng điều kiện của script; hãy chọn có chủ đích thay vì thêm vào mọi nơi mà chưa xét các lệnh bên trong.

## 9. Thực hành: đọc lệnh và đối chiếu kết quả

### 9.1. Chuẩn bị dữ liệu riêng

Thực hiện trong Bash trên Ubuntu bằng tài khoản thường. Các lệnh dưới đây tạo một thư mục tạm mới và hai tệp bên trong. Chỉ thực hiện phần tiếp theo nếu `mktemp` thành công và biến `thu_muc_lab` chứa đường dẫn thư mục tạm vừa tạo.

```bash
thu_muc_lab=$(mktemp -d)
printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"

printf '%s\n' 'boot ready' 'network pending' 'boot ready' > "$thu_muc_lab/nhat ky.txt"
printf '%s\n' 'du lieu thu nghiem' > "$thu_muc_lab/-bao-cao"
```

Tệp `nhat ky.txt` có ba dòng, theo đúng thứ tự:

```text
boot ready
network pending
boot ready
```

Không nhập dấu nhắc `$` nếu terminal hoặc tài liệu khác hiển thị nó trước lệnh. Các khối lệnh trong bài đã bỏ dấu nhắc để có thể đọc trực tiếp.

### 9.2. Yêu cầu thực hành

Trước mỗi thao tác, dự đoán đầu ra và mã thoát rồi mới chạy.

**A. Phân tích từng đối số**

```bash
grep -n -F -e 'boot ready' -- "$thu_muc_lab/nhat ky.txt"
ma_thoat=$?
printf 'Ma thoat A: %d\n' "$ma_thoat"
```

Trả lời: tùy chọn nào cần giá trị, chuỗi nào là giá trị ấy, và tại sao đường dẫn có khoảng trắng vẫn là một đối số?

**B. Tìm một chuỗi không có trong dữ liệu**

```bash
grep -n -F -e 'disk failed' -- "$thu_muc_lab/nhat ky.txt"
ma_thoat=$?
printf 'Ma thoat B: %d\n' "$ma_thoat"
```

Phân biệt “không có dòng phù hợp” với “không mở được tệp”.

**C. Thử đọc tệp chưa tồn tại trong thư mục thực hành**

```bash
grep -n -F -e 'boot ready' -- "$thu_muc_lab/khong-ton-tai.txt"
ma_thoat=$?
printf 'Ma thoat C: %d\n' "$ma_thoat"
```

Quan sát cả thông báo chẩn đoán và mã thoát. Ngôn ngữ của thông báo có thể khác theo thiết lập locale.

**D. Liệt kê tệp có tên bắt đầu bằng dấu gạch ngang**

```bash
(cd "$thu_muc_lab" && ls -l -- -bao-cao)
```

Giải thích riêng vai trò của dấu nháy kép, `&&`, `--` và cặp ngoặc tròn. Không cần thử các lệnh xóa hay sửa quyền để hoàn thành bài này.

### 9.3. Tự đối chiếu sau khi làm

**A:** `grep` nhận sáu đối số sau tên lệnh: `-n`, `-F`, `-e`, `boot ready`, `--` và đường dẫn tệp. `-n` bật số dòng; `-F` chọn tìm chuỗi cố định; `-e` nhận mẫu `boot ready`; đường dẫn là một toán hạng. Dấu nháy đơn bảo toàn mẫu có dấu cách. Dấu nháy kép cho phép lấy giá trị biến nhưng vẫn giữ cả đường dẫn thành một đối số.

Đầu ra phần tìm kiếm:

```text
1:boot ready
3:boot ready
Ma thoat A: 0
```

**B:** Không có dòng khớp và `grep` không in dòng dữ liệu; dòng thông báo tự in của bạn là `Ma thoat B: 1`. Tệp vẫn có thể được đọc bình thường.

**C:** GNU `grep` báo lỗi không mở được tệp, rồi dòng thông báo tự in cho thấy `Ma thoat C: 2`. Không cần thông báo chẩn đoán giống nguyên văn để nhận biết đúng tình huống.

**D:** `cd` và `ls` chạy trong subshell nên thư mục của shell bên ngoài không thay đổi. `ls` chỉ chạy nếu `cd` thành công. `--` làm cho `-bao-cao` được hiểu là tên tệp. Dạng dài hiển thị quyền, chủ sở hữu, kích thước và thời điểm theo dữ liệu thực tế của máy; không có một dòng kết quả cố định giống nhau trên mọi máy.

Sau khi hoàn tất, có thể dọn đúng hai tệp do bài tạo và bỏ thư mục rỗng:

```bash
rm -- "$thu_muc_lab/nhat ky.txt" "$thu_muc_lab/-bao-cao"
rmdir -- "$thu_muc_lab"
```

Chỉ chạy phần dọn dẹp khi biến vẫn trỏ đến thư mục thực hành đã tạo. Các lệnh trên không xóa đệ quy; nếu thư mục còn tệp khác, `rmdir` sẽ không loại bỏ thư mục đó.

## 10. Quy trình tự kiểm tra một lệnh mới

Khi gặp một câu lệnh chưa hiểu, hãy đi theo thứ tự:

1. Xác định tên chương trình và lệnh con, nếu có.
2. Tra từng tùy chọn; đánh dấu tùy chọn nào cần giá trị.
3. Xác định các toán hạng thực tế và kiểm tra ranh giới của đường dẫn hoặc chuỗi có dấu cách.
4. Nhận ra phần cú pháp shell như chuyển hướng, pipeline và toán tử điều kiện.
5. Kiểm tra thư mục hiện tại và phạm vi tác động trước khi thực hiện lệnh có ghi dữ liệu.
6. Chạy trong phạm vi thực hành phù hợp; lưu mã thoát ngay nếu cần phân tích.
7. Diễn giải mã cùng tài liệu của chương trình, stdout và stderr.

Một câu lệnh được hiểu đầy đủ khi bạn giải thích được cả đầu vào và kết quả: chương trình nhận những đối số nào, xử lý đối tượng nào, và điều kiện nào được coi là thành công. Đây là nền tảng để sử dụng công cụ quản trị Linux một cách có thể kiểm tra và lặp lại.
