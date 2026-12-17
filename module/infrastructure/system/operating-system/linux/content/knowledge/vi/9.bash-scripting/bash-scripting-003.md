# Điều kiện kiểm tra chuỗi, số, tệp và thư mục

Một script quản trị Linux thường phải quyết định có tiếp tục hay không: người gọi đã cung cấp đường dẫn chưa, số dòng yêu cầu có trong giới hạn không, đường dẫn có phải tệp thường và tài khoản hiện tại có đọc được nó không. Mỗi câu hỏi cần một phép kiểm tra phù hợp với loại dữ liệu.

Bash không tự suy ra ý nghĩa của một chuỗi. Chuỗi `0` không rỗng; chuỗi `false` cũng không rỗng. Một tên có đuôi `.conf` chưa chắc là tệp thường, còn một symlink hỏng vẫn là một đối tượng tồn tại. Nếu dùng sai phép kiểm tra, script có thể đi vào nhánh sai dù cú pháp không báo lỗi.

Bài học dùng Bash trên Ubuntu. Các ví dụ thực hành đọc dữ liệu trong thư mục tạm do người học tạo, không cần `sudo` và không sửa cấu hình hệ thống. Những cấu trúc như `[[ ... ]]` và `(( ... ))` trong bài yêu cầu Bash; không gọi script bằng `sh` rồi mặc định nó có cùng cú pháp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích điều kiện của `if` dựa trên mã thoát.
- Chọn giữa `test`, `[ ... ]`, `[[ ... ]]` và `(( ... ))` theo mục đích.
- Kiểm tra chuỗi rỗng, so sánh chuỗi và nhận biết việc so mẫu.
- Xác nhận dữ liệu số trước khi tính toán và giới hạn một giá trị số nguyên.
- Kiểm tra tồn tại, loại tệp, kích thước và khả năng truy cập của tệp hoặc thư mục.
- Phân biệt symlink còn tồn tại với đích liên kết còn tồn tại.
- Ghép điều kiện có thứ tự rõ ràng và vẫn kiểm tra kết quả của thao tác thật.

## 1. if kiểm tra mã thoát, không đọc chữ true trên màn hình

Dạng cơ bản:

```bash
if lenh_kiem_tra; then
    lenh_khi_dung
else
    lenh_khi_khong_dung
fi
```

`lenh_kiem_tra` có thể là một lệnh hoặc cấu trúc có trạng thái hoàn tất. Mã `0` đưa luồng vào `then`; mã khác `0` đưa luồng vào `else` nếu có. Các tên trong khối trên là ký hiệu mô tả cần thay bằng lệnh thật.

Ví dụ chạy được, chỉ in thông báo:

```bash
if true; then
    printf '%s\n' 'Di vao nhanh then'
fi

if false; then
    printf '%s\n' 'Khong in dong nay'
else
    printf '%s\n' 'Di vao nhanh else'
fi
```

Không cần một cặp ngoặc bao quanh mọi lệnh sau `if`. Chính lệnh `true` hoặc `false` trả mã để shell chọn nhánh. Tương tự, có thể đặt một công cụ kiểm tra thực tế trực tiếp sau `if` thay vì chạy xong rồi so sánh `$?` một cách vòng vèo.

Với phép kiểm tra hợp lệ, các công cụ điều kiện thường trả `0` khi đúng và `1` khi sai. Lỗi cú pháp hoặc dữ liệu không hợp lệ còn có thể trả mã khác. Vì `if` đưa mọi mã khác `0` về nhánh không đạt, cần đọc chẩn đoán; không mặc định mọi lần vào `else` đều là một kết quả nghiệp vụ bình thường.

### Nhiều nhánh có thứ tự

```bash
trang_thai='inactive'

if [[ "$trang_thai" == 'active' ]]; then
    printf '%s\n' 'Trang thai active'
elif [[ "$trang_thai" == 'inactive' ]]; then
    printf '%s\n' 'Trang thai inactive'
else
    printf '%s\n' 'Gia tri khong nam trong hai trang thai da dinh nghia'
fi
```

Các nhánh được xét từ trên xuống; khi một nhánh đạt, các nhánh còn lại trong cùng chuỗi không được chọn. Giá trị ví dụ chỉ là chuỗi đầu vào giả định, không kiểm tra trạng thái dịch vụ thật trên máy.

## 2. Bốn cách viết kiểm tra không có cùng quy tắc

| Cách viết | Vai trò | Điều cần nhớ |
|---|---|---|
| `test ...` | Lệnh kiểm tra biểu thức | Bash thường dùng builtin tương ứng |
| `[ ... ]` | Dạng gọi kiểm tra với dấu `]` kết thúc | Cần các đối số tách nhau đúng; biến thường cần dấu nháy |
| `[[ ... ]]` | Cấu trúc điều kiện của Bash | Không word splitting hoặc globbing trên các từ theo cách lệnh thường; có quy tắc so mẫu riêng |
| `(( ... ))` | Cấu trúc số học của Bash | Đánh giá biểu thức số nguyên; giá trị khác 0 làm trạng thái thành công |

Có thể xem cơ chế đang được shell dùng:

```bash
type test
 type '['
help test
help '[['
```

Khoảng trắng trước `type '['` trong khối chỉ để trình bày, không làm thay đổi lệnh. Builtin của shell có thể khác với tiện ích bên ngoài cùng tên; tra trợ giúp của Bash khi đang viết script Bash.

### 2.1. Dấu cách là cú pháp cần thiết

Dạng đúng:

```bash
ten='ubuntu-lab'

if [ -n "$ten" ]; then
    printf '%s\n' 'Ten khong rong'
fi
```

`[`, `-n`, giá trị chuỗi và `]` phải là các thành phần được tách đúng. Viết `[-n "$ten"]` không biến thành cùng phép thử: shell có thể tìm một tên lệnh khác hoàn toàn.

Khi `then` nằm cùng dòng với phép kiểm tra, dấu `;` kết thúc lệnh kiểm tra. Cũng có thể đưa `then` xuống dòng riêng. Không thêm dấu phẩy như trong một số ngôn ngữ khác.

### 2.2. Chọn phong cách nhất quán trong Bash

Trong bài này:

- Dùng `[[ ... ]]` cho các điều kiện chuỗi, loại đối tượng và biểu thức ghép của Bash.
- Dùng `(( ... ))` cho số nguyên đã được xác nhận hợp lệ.
- Giới thiệu `[ ... ]` để đọc script thường gặp và hiểu cách viết phù hợp khi cần cú pháp shell có tính di động hơn.

Ngay trong `[[ ... ]]`, đặt dấu nháy quanh giá trị đường dẫn vẫn giúp thể hiện rõ chúng là dữ liệu. Nhưng dấu nháy ở phía phải của `==` hoặc `=~` còn ảnh hưởng ý nghĩa so mẫu, nên phải dùng có chủ đích chứ không bọc mọi toán hạng theo cùng một cách. Các quy tắc cấu trúc được nêu trong [hướng dẫn Bash, phần conditional commands](https://man7.org/linux/man-pages/man1/bash.1.html).

## 3. Kiểm tra chuỗi: rỗng, không rỗng và bằng nhau

| Biểu thức | Câu hỏi |
|---|---|
| `[[ -z "$gia_tri" ]]` | Chuỗi có độ dài bằng 0 không? |
| `[[ -n "$gia_tri" ]]` | Chuỗi có ít nhất một ký tự không? |
| `[[ "$a" == "$b" ]]` | Hai giá trị bằng nhau theo dạng so sánh nguyên văn được bảo vệ ở phía phải? |
| `[[ "$a" != "$b" ]]` | Hai giá trị khác nhau theo cách so sánh đó? |

Với `[ ... ]`, cách so chuỗi phổ biến có tính di động là:

```bash
[ "$a" = "$b" ]
[ "$a" != "$b" ]
[ -z "$gia_tri" ]
[ -n "$gia_tri" ]
```

Đây là các mẫu yêu cầu biến đã được gán hoặc được xử lý giá trị thiếu phù hợp. Các lệnh kiểm tra riêng thường không in gì; trạng thái mới là kết quả của phép thử.

### 3.1. Chuỗi có khoảng trắng không phải chuỗi rỗng

```bash
gia_tri='   '

if [[ -n "$gia_tri" ]]; then
    printf '%s\n' 'Co ky tu, du tat ca deu la dau cach'
fi
```

Độ dài chuỗi không tự diễn tả “người dùng đã nhập nội dung có ý nghĩa”. Nếu yêu cầu là không được toàn khoảng trắng, cần định nghĩa thêm cách kiểm tra hoặc chuẩn hóa. Không tự cắt khoảng trắng của mọi giá trị vì chúng có thể là phần hợp lệ của tên hoặc dữ liệu.

Tương tự:

```bash
co_bat='false'

if [[ -n "$co_bat" ]]; then
    printf '%s\n' 'Chuoi false van khong rong'
fi
```

Nếu giao diện chỉ nhận hai chuỗi `true` và `false`, phải so sánh đúng các chuỗi đó, không dùng độ dài thay cho ý nghĩa boolean. `[ "$co_bat" ]` cũng chỉ hỏi chuỗi có rỗng không; chuỗi `0` sẽ làm phép thử này đúng.

Không viết `if $co_bat; then` để kiểm tra một biến dữ liệu tùy ý: trong cách viết đó, giá trị bị dùng ở vị trí tên lệnh và shell cố thực thi nó.

### 3.2. Biến chưa gán khác biến đã gán chuỗi rỗng

Nếu chỉ cần xem một giá trị có nội dung hay không, kể cả khi biến chưa được thiết lập, có thể dùng giá trị mặc định khi khai triển:

```bash
if [[ -z "${ghi_chu-}" ]]; then
    printf '%s\n' 'Ghi chu chua co noi dung'
fi
```

`${ghi_chu-}` cho chuỗi rỗng khi biến chưa được gán. Cách này còn tránh lỗi khai triển biến chưa có nếu script đang bật `set -u`.

Khi cần biết biến đã được gán hay chưa trong Bash, có phép thử tên biến:

```bash
if [[ -v ghi_chu ]]; then
    printf '%s\n' 'Bien ghi_chu da duoc gan, co the van rong'
fi
```

Ở đây `ghi_chu` là tên biến, không phải `$ghi_chu`. Đừng dùng việc một biến đã được khai báo hoặc gán làm bằng chứng giá trị của nó hợp lệ với nghiệp vụ.

## 4. So nguyên văn khác so mẫu

Trong `[[ ... ]]`, phía phải không được bảo vệ của `==` có thể là một mẫu theo quy tắc Bash.

```bash
ten_tep='server.log'
mau='*.log'

if [[ "$ten_tep" == *.log ]]; then
    printf '%s\n' 'Ten khop mau .log'
fi

if [[ "$ten_tep" == "$mau" ]]; then
    printf '%s\n' 'Ten bang nguyen chuoi mau'
else
    printf '%s\n' 'Ten khong bang chuoi nguyen van *.log'
fi
```

Phép thứ nhất so theo mẫu, không tìm tệp trên đĩa. Phép thứ hai so với chuỗi `*.log` nguyên văn vì giá trị phía phải được đặt trong dấu nháy. `server.log` khớp mẫu nhưng không bằng chuỗi nguyên văn đó.

Vì vậy, một kết quả `[[ "$ten_tep" == *.log ]]` đúng chỉ xác nhận **tên chuỗi** khớp quy tắc. Nó không chứng minh có đối tượng tên đó, không chứng minh là tệp thường và không chứng minh bên trong là nhật ký.

### Biểu thức chính quy dùng toán tử khác

Bash hỗ trợ `=~` với biểu thức chính quy mở rộng. Ví dụ kiểm tra một hoặc hai chữ số ASCII:

```bash
gia_tri='08'

if [[ "$gia_tri" =~ ^[0-9]{1,2}$ ]]; then
    printf '%s\n' 'Dung dang mot hoac hai chu so'
fi
```

- `^` neo đầu chuỗi, `$` neo cuối chuỗi.
- `[0-9]` biểu thị chữ số trong phạm vi dữ liệu của ví dụ.
- `{1,2}` yêu cầu một hoặc hai chữ số.
- Phía phải là biểu thức chính quy không bị bọc toàn bộ trong dấu nháy.

Nếu viết `[[ "$gia_tri" =~ "^[0-9]{1,2}$" ]]`, phần được bảo vệ mang ý nghĩa nguyên văn theo quy tắc Bash hiện hành, không còn là cùng phép kiểm tra số định dạng như trên. So mẫu glob `*.log` và so regex là hai ngôn ngữ mẫu khác nhau.

Khi dữ liệu cần có quy tắc ký tự ổn định, thiết lập locale phù hợp cho chương trình kiểm tra, chẳng hạn `LC_ALL=C` trong script ví dụ sau. Nếu chỉ muốn hai chuỗi bằng nhau, dùng so sánh bằng có dấu nháy; không đưa regex vào tác vụ chưa cần nó.

## 5. So sánh số nguyên sau khi xác nhận dữ liệu

Với các số nguyên đã hợp lệ, các toán tử thường gặp trong `[ ... ]` hoặc `[[ ... ]]` là:

| Toán tử | Ý nghĩa |
|---|---|
| `-eq` | Bằng |
| `-ne` | Khác |
| `-lt` | Nhỏ hơn |
| `-le` | Nhỏ hơn hoặc bằng |
| `-gt` | Lớn hơn |
| `-ge` | Lớn hơn hoặc bằng |

Ví dụ với giá trị được đặt rõ:

```bash
so_lan=3

if [ "$so_lan" -ge 1 ]; then
    printf '%s\n' 'Co it nhat mot lan'
fi
```

Trong Bash, có thể diễn đạt phép tính rõ hơn:

```bash
if (( so_lan >= 1 && so_lan <= 5 )); then
    printf '%s\n' 'So lan nam trong khoang 1 den 5'
fi
```

Bên trong số học, có thể dùng tên biến mà không cần `$`. Điều này không có nghĩa dữ liệu đầu vào tự được xác nhận là một số hợp lệ.

### 5.1. Không nhầm số với thứ tự chuỗi

`[[ '10' < '2' ]]` là so sánh thứ tự chuỗi theo locale, không phải kiểm tra số 10 nhỏ hơn số 2. Khi cần số, dùng phép số học hoặc toán tử số phù hợp.

Với `[ ... ]`, các ký tự `<` và `>` không được bảo vệ còn có thể bị shell xử lý như chuyển hướng ở lớp cú pháp lệnh. Tránh dùng chúng để biểu đạt so sánh số trong dạng ngoặc đơn này; dùng `-lt`, `-gt` hoặc số học Bash có chủ đích.

Bash số học thông thường làm việc với số nguyên có giới hạn theo cách triển khai; không cung cấp phép tính thập phân tùy ý hoặc kiểm tra tràn số cho mọi biểu thức. Dữ liệu như `2.5` cần công cụ hoặc cách biểu diễn phù hợp, không được đưa vào cùng một phép thử số nguyên rồi gọi mọi lỗi là “nhỏ hơn ngưỡng”.

### 5.2. Giá trị 0 của biểu thức số học và mã 0 là hai lớp

```bash
if (( 0 )); then
    printf '%s\n' 'Khong chay nhanh nay'
else
    printf '%s\n' 'Bieu thuc so hoc bang 0 nen dieu kien sai'
fi
```

`(( bieu_thuc ))` trả trạng thái `0` khi **giá trị biểu thức khác 0**, và trạng thái `1` khi giá trị bằng 0. Các phép so sánh trong số học tạo giá trị 1 cho đúng và 0 cho sai; cấu trúc chuyển chúng thành mã thoát để `if` sử dụng.

Đây là lý do `(( 3 < 5 ))` đưa luồng vào `then`, trong khi `(( 0 ))` đưa vào `else`. Không suy ra trực tiếp “số 0 là thành công” cho mọi giá trị nằm trong biểu thức.

### 5.3. Số có tiền tố 0 và dữ liệu chưa tin cậy

Trong số học Bash, một hằng có tiền tố `0` có thể được đọc như cơ số 8. Vì vậy, đưa nguyên chuỗi `08` vào một biểu thức có thể gây lỗi vì 8 không phải chữ số bát phân.

Đối với một dữ liệu thập phân **không âm đã được kiểm tra**, có thể nêu cơ số 10:

```bash
gia_tri='08'

if [[ "$gia_tri" =~ ^[0-9]{1,2}$ ]]; then
    so=$((10#$gia_tri))
    if (( so >= 1 && so <= 20 )); then
        printf 'Gia tri thap phan hop le: %d\n' "$so"
    else
        printf '%s\n' 'Dung dang chu so nhung ngoai khoang 1 den 20'
    fi
else
    printf '%s\n' 'Khong dung dang mot hoac hai chu so'
fi
```

Ví dụ chấp nhận `08` rồi hiểu là số 8. Nó từ chối chuỗi rỗng, số âm, số thực và chuỗi dài hơn hai chữ số theo giao diện đã định nghĩa. Giới hạn độ dài trước tính toán cũng tránh đưa một chuỗi số quá lớn vào miền số nguyên của bài.

`10#` không phải bộ lọc đầu vào. Số học Bash có khả năng đánh giá biểu thức và tham chiếu biến; không đưa văn bản tùy ý của người dùng vào đó rồi mong nó chỉ là một số. Hãy kiểm tra định dạng, độ dài và miền giá trị phù hợp trước. Quy tắc cơ số và đánh giá biểu thức được mô tả trong [Bash, phần Arithmetic Evaluation](https://www.cst.cam.ac.uk/teaching/2223/UnixTools/bash.pdf#page=28).

## 6. Kiểm tra tệp và thư mục theo đúng câu hỏi

Các phép kiểm tra dưới đây dùng đường dẫn đã được giữ thành một giá trị:

| Phép thử | Câu hỏi chính |
|---|---|
| `[[ -e "$p" ]]` | Đường dẫn có phân giải tới đối tượng tồn tại không? |
| `[[ -f "$p" ]]` | Đối tượng sau phân giải có phải tệp thường không? |
| `[[ -d "$p" ]]` | Đối tượng sau phân giải có phải thư mục không? |
| `[[ -L "$p" ]]` | Bản thân mục tên đó có phải symlink không? |
| `[[ -s "$p" ]]` | Đối tượng có kích thước lớn hơn 0 theo phép thử không? |
| `[[ -r "$p" ]]` | Tài khoản/ngữ cảnh hiện tại có khả năng đọc theo phép kiểm tra không? |
| `[[ -w "$p" ]]` | Có khả năng ghi theo phép kiểm tra không? |
| `[[ -x "$p" ]]` | Có quyền thực thi, hoặc tìm kiếm nếu đối tượng là thư mục, theo phép kiểm tra không? |

Nếu cần tệp thường đọc được và không rỗng, phải kết hợp các câu hỏi ấy. `-e` một mình có thể đúng cho cả một thư mục, symlink tới đích có thật hoặc nhiều loại đối tượng khác. `-s` cũng không phải phép kiểm tra loại tệp.

Một tên có đuôi `.conf` không xác nhận nội dung cấu hình hợp lệ. Sau `-f`, `-r`, `-s` vẫn còn câu hỏi định dạng và ý nghĩa dữ liệu nếu chương trình sẽ sử dụng nội dung.

Các toán tử tệp được mô tả trong [test(1), phần file tests](https://linuxman7.org/linux/man-pages/man1/test.1.html). Trong script Bash, các dạng phổ biến tương ứng cũng dùng được với `[[ ... ]]`.

### 6.1. Tệp rỗng khác đường dẫn không tồn tại

Một tệp 0 byte vẫn có thể làm `-e` và `-f` đúng, nhưng `-s` sai. Nếu ứng dụng chấp nhận tệp rỗng, đừng loại bỏ nó chỉ vì muốn kiểm tra tồn tại. Nếu nghiệp vụ bắt buộc có nội dung, hãy nêu yêu cầu không rỗng riêng.

Một thư mục có kích thước metadata lớn hơn 0 không có nghĩa trong nó có tệp con. Không dùng `[[ -s "$thu_muc" ]]` để hỏi “thư mục có rỗng không”. Đó là bài toán liệt kê nội dung với quy tắc về tên ẩn và phạm vi riêng.

### 6.2. Quyền thư mục có nghĩa khác quyền tệp

Đối với thư mục:

- Quyền đọc liên quan khả năng xem danh sách tên.
- Quyền tìm kiếm, thường là bit x, liên quan khả năng đi qua thư mục để truy cập tên bên trong.
- Khả năng tạo hoặc bỏ tên còn liên quan quyền ghi và tìm kiếm, cùng các ràng buộc khác như sticky bit.

`-w` trên tệp không tự xác định bạn có thể xóa tên ấy; việc xóa tên chủ yếu tác động lên thư mục chứa nó. `-x` trên một tệp cũng không xác nhận nội dung có định dạng thực thi hợp lệ hoặc chương trình sẽ chạy thành công.

Kết quả kiểm tra quyền có thể khác giữa tài khoản thường và root. Không đổi sang root chỉ để làm các điều kiện quyền trở thành đúng; khi đang kiểm tra môi trường của ứng dụng, dùng đúng tài khoản và ngữ cảnh ứng dụng cần.

## 7. Symlink, danh tính đối tượng và mốc thời gian

### 7.1. Symlink hỏng có thể qua -L nhưng không qua -e

Giả sử `current.conf` là symlink chứa đường dẫn `missing.conf`, chưa có đích đó:

```bash
if [[ -L "$p" && ! -e "$p" ]]; then
    printf '%s\n' 'Co symlink nhung khong xac nhan duoc dich ton tai'
fi
```

Trong dữ liệu thực hành có quyền truy cập đầy đủ, tổ hợp này giúp nhận biết symlink hỏng. Ở môi trường khác, thiếu quyền đi qua một thư mục cũng có thể làm không xác nhận được đích. Đọc thêm chẩn đoán phân giải đường dẫn thay vì gọi mọi trường hợp là đã xóa đích.

Phần lớn phép thử tệp đi theo symlink; `-L` hoặc `-h` là cách hỏi chính liên kết. Nếu muốn chấp nhận một tên đã chiếm chỗ dù đó là symlink hỏng, câu hỏi tồn tại cần xét cả `-e` lẫn `-L` theo yêu cầu của tác vụ.

### 7.2. Hai đường dẫn có phải cùng đối tượng không?

```bash
if [[ "$a" -ef "$b" ]]; then
    printf '%s\n' 'Hai duong dan toi cung doi tuong theo thiet bi va inode'
fi
```

`-ef` so cặp thiết bị và inode trong ngữ cảnh kiểm tra. Nó không so nội dung theo byte: hai tệp độc lập có nội dung giống nhau không tự làm phép thử này đúng. Hard link tới cùng inode có thể làm nó đúng dù tên khác nhau.

Các phép `-nt` và `-ot` so sánh mtime mới hơn hoặc cũ hơn, không so chất lượng dữ liệu hoặc thứ tự phiên bản nghiệp vụ. Khi cần hai tệp đều có thật, hãy kiểm tra tồn tại trước vì hành vi với một phía vắng còn nằm trong quy tắc của phép thử. Hai nội dung khác nhau cũng có thể mang cùng mtime.

### 7.3. Kiểm tra trước không giữ trạng thái mãi mãi

Tệp có thể bị đổi tên, thay quyền hoặc thay nội dung sau khi một phép thử thành công. `[[ -r "$p" ]]` là quan sát, không giữ một quyền đọc vĩnh viễn và không khóa đường dẫn.

Vì vậy, cấu trúc đúng vẫn kiểm tra lệnh thật:

```bash
if head -n 5 -- "$p"; then
    printf '%s\n' 'Da doc duoc phan dau'
else
    ma_doc=$?
    printf 'Doc that that bai, ma = %d\n' "$ma_doc" >&2
fi
```

Phép thử trước giúp đưa ra thông báo rõ hoặc chọn nhánh phù hợp. Trạng thái của thao tác mở/đọc mới cho biết thao tác ấy đã thành công hay chưa.

## 8. Ghép điều kiện và giữ thứ tự rõ ràng

Trong một cấu trúc `[[ ... ]]`:

```bash
if [[ -f "$p" && -r "$p" && -s "$p" ]]; then
    printf '%s\n' 'Tep thuong, doc duoc va co kich thuoc lon hon 0'
fi
```

- `&&` yêu cầu các điều kiện đều đúng.
- `||` yêu cầu có điều kiện đúng.
- `!` phủ định điều kiện ngay sau nó theo quy tắc ưu tiên.
- Dấu ngoặc tròn nhóm các biểu thức trong `[[ ... ]]` mà không tạo shell con.

Ví dụ chấp nhận một trong hai nhãn và vẫn cần đường dẫn không rỗng:

```bash
if [[ ( "$che_do" == 'preview' || "$che_do" == 'inspect' ) && -n "$p" ]]; then
    printf '%s\n' 'Nhan va duong dan vuot qua kiem tra co ban'
fi
```

Bash có short-circuit: nhánh sau `&&` không cần được đánh giá nếu nhánh trước đã sai; nhánh sau `||` không cần được đánh giá nếu nhánh trước đã đúng. Điều này hữu ích khi một bước sau chỉ nên thực hiện sau kiểm tra kiểu hoặc định dạng.

Với `[ ... ]`, ghép các lệnh riêng rõ ràng:

```bash
if [ -f "$p" ] && [ -r "$p" ]; then
    printf '%s\n' 'Hai phep thu deu dat'
fi
```

Không đưa `&&` tùy tiện vào bên trong `[ ... ]` như thể nó có cùng ngữ pháp với `[[ ... ]]`. Tránh các biểu thức phức tạp dùng `-a` và `-o` để nối trong `test`; các cách phân tích theo số đối số có thể gây mơ hồ. Nhiều phép thử đơn nối bằng toán tử shell thường dễ đọc hơn.

Đừng thay một `if ... then ... else` rõ ràng bằng `A && B || C` nếu C chỉ được chạy khi A sai: cấu trúc đó còn có thể chạy C khi A đúng nhưng B thất bại. Dùng cấu trúc thể hiện đúng điều kiện cần kiểm soát.

## 9. Thực hành với các đối tượng tự tạo

### 9.1. Chuẩn bị

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/du lieu"
    printf 'alpha\nbeta\ngamma\n' > "$thu_muc_lab/du lieu/sample.txt"
    touch -- "$thu_muc_lab/empty.txt"
    ln -s -- 'du lieu/sample.txt' "$thu_muc_lab/good-link"
    ln -s -- missing.txt "$thu_muc_lab/broken-link"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các thao tác chuẩn bị thành công và biến chứa đúng thư mục vừa tạo. Tệp `sample.txt` có ba dòng, `empty.txt` rỗng, `good-link` có đích tồn tại, `broken-link` không có đích. Thư mục và các tệp do cùng tài khoản tạo; không dùng root để thay điều kiện thực hành.

### 9.2. Đề bài A: chuỗi có gì khác số?

Chạy từng câu hỏi trong các nhánh `if` hoặc xem ngay `$?` sau phép thử:

```bash
[[ -z '' ]]
printf 'Chuoi rong: %d\n' "$?"

[[ -n '0' ]]
printf 'Chuoi 0 khong rong: %d\n' "$?"

[[ '08' == '8' ]]
printf 'So sanh chuoi 08 va 8: %d\n' "$?"
```

Dự đoán ba trạng thái. Sau đó dùng ví dụ kiểm tra định dạng rồi chuyển `10#` ở phần 5 với `gia_tri='08'`. Giải thích tại sao khác nhau theo chuỗi nhưng biểu diễn được cùng giá trị thập phân 8.

### 9.3. Đề bài B: chọn phép thử cho từng đối tượng

Kiểm tra các tên `sample.txt`, `empty.txt`, `du lieu`, `good-link` và `broken-link` bằng các phép `-e`, `-f`, `-d`, `-L`, `-s`. Dùng đường dẫn tương ứng dưới thư mục lab và dự đoán trước khi chạy.

Ví dụ một phép thử có thông báo rõ:

```bash
p="$thu_muc_lab/empty.txt"

if [[ -f "$p" && ! -s "$p" ]]; then
    printf '%s\n' 'Day la tep thuong rong theo kich thuoc'
fi
```

Không dùng `-s` trên thư mục để đoán số mục bên trong. Với symlink, ghi rõ bạn đang hỏi bản thân liên kết hay đối tượng sau phân giải.

### 9.4. Đề bài C: viết script đọc tối đa N dòng của tệp

Script dưới đây yêu cầu đúng hai đối số: một đường dẫn tệp thường đọc được và một số dòng thập phân từ 1 đến 20. Giao diện cho phép một hoặc hai chữ số, nên `08` hợp lệ và được hiểu là 8. Script không nhận số âm, số thực hoặc số có ba chữ số.

Tạo script:

```bash
cat > "$thu_muc_lab/preview-file.sh" <<'EOF'
#!/bin/bash
export LC_ALL=C

if (( $# != 2 )); then
    printf 'Cach dung: %s TEP SO_DONG_1_DEN_20\n' "$0" >&2
    exit 2
fi

duong_dan=$1
so_dong_nhap=$2

if [[ -z "$duong_dan" ]]; then
    printf '%s\n' 'Loi: duong dan khong duoc rong.' >&2
    exit 2
fi

if [[ ! "$so_dong_nhap" =~ ^[0-9]{1,2}$ ]]; then
    printf '%s\n' 'Loi: so dong phai co mot hoac hai chu so.' >&2
    exit 2
fi

so_dong=$((10#$so_dong_nhap))

if (( so_dong < 1 || so_dong > 20 )); then
    printf '%s\n' 'Loi: so dong phai nam trong khoang 1 den 20.' >&2
    exit 2
fi

if [[ -d "$duong_dan" ]]; then
    printf '%s\n' 'Loi: can tep thuong, nhung nhan duong dan toi thu muc.' >&2
    exit 1
fi

if [[ ! -f "$duong_dan" || ! -r "$duong_dan" ]]; then
    printf '%s\n' 'Loi: khong xac nhan duoc tep thuong doc duoc.' >&2
    exit 1
fi

if [[ ! -s "$duong_dan" ]]; then
    printf '%s\n' 'Tep rong, khong co noi dung de hien thi.' >&2
    exit 0
fi

if head -n "$so_dong" -- "$duong_dan"; then
    exit 0
else
    ma_doc=$?
    printf 'Loi: thao tac doc that that bai, ma head = %d\n' "$ma_doc" >&2
    exit 1
fi
EOF
```

Here-document có dấu phân cách `'EOF'` để các biến được ghi nguyên vào mã, không bị shell ngoài khai triển lúc tạo tệp. Script đặt locale C cho các phép xử lý và thông báo bên trong, không đổi biến locale của shell cha khi được chạy riêng.

Kiểm tra cú pháp:

```bash
bash -n -- "$thu_muc_lab/preview-file.sh"
```

Chỉ thực hiện các lần chạy khi không có lỗi cú pháp. Dùng Bash đọc script nên không cần cấp bit thực thi cho phần thực hành này; không source script có `exit` vào shell đang dùng.

### 9.5. Đề bài D: dự đoán các nhánh và mã thoát

Thực hiện từng câu lệnh riêng, rồi lưu `$?` ngay sau lần gọi cần kiểm tra:

```bash
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu/sample.txt" 2
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu/sample.txt" 08
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu/sample.txt" 0
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu/sample.txt" 21
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu/sample.txt" abc
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/empty.txt" 2
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu" 2
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/broken-link" 2
```

Ví dụ cách ghi nhận một ca, không đặt một lệnh khác xen giữa:

```bash
bash -- "$thu_muc_lab/preview-file.sh" "$thu_muc_lab/du lieu/sample.txt" 2
ma_script=$?
printf 'Ma script: %d\n' "$ma_script"
```

Bài không yêu cầu tự động hóa tất cả ca kiểm tra. Mục tiêu là tự giải thích phép kiểm tra nào chọn nhánh trước khi xem kết quả.

## 10. Phần tự đối chiếu

**A:** `-z ''` đúng nên trạng thái `0`; `-n '0'` cũng đúng nên trạng thái `0`. Hai chuỗi `08` và `8` khác nhau nên phép so bằng chuỗi có trạng thái `1`. Sau khi định dạng được xác nhận và chuyển thập phân, `08` có giá trị số 8.

**B:** Các quan hệ cần có trong đúng thư mục thực hành:

| Đối tượng | `-e` | `-f` | `-d` | `-L` | Điều cần hiểu về `-s` |
|---|---|---|---|---|---|
| `du lieu/sample.txt` | Đúng | Đúng | Sai | Sai | Đúng vì nội dung lớn hơn 0 byte |
| `empty.txt` | Đúng | Đúng | Sai | Sai | Sai vì 0 byte |
| `du lieu` | Đúng | Sai | Đúng | Sai | Không dùng kết quả này để đếm mục trong thư mục |
| `good-link` | Đúng | Đúng | Sai | Đúng | Theo đích, đúng vì sample.txt có nội dung |
| `broken-link` | Sai | Sai | Sai | Đúng | Không có đích để xác nhận kích thước lớn hơn 0 |

`good-link` làm cả `-f` và `-L` đúng vì hai phép hỏi hai khía cạnh khác nhau: đích là tệp thường, còn mục tên ban đầu là symlink. Không có mâu thuẫn cần sửa.

**D:** Theo đúng dữ liệu đầu vào:

| Ca | Kết quả chính | Mã script |
|---|---|---:|
| sample.txt, `2` | In `alpha` và `beta` | 0 |
| sample.txt, `08` | Yêu cầu tối đa 8 dòng, nhưng tệp chỉ có 3 nên in cả 3 | 0 |
| sample.txt, `0` | Đúng dạng chữ số nhưng ngoài miền 1..20 | 2 |
| sample.txt, `21` | Đúng dạng nhưng ngoài miền | 2 |
| sample.txt, `abc` | Không đúng dạng một hoặc hai chữ số | 2 |
| empty.txt, `2` | Thông báo tệp rỗng; đây là trạng thái được script chấp nhận | 0 |
| Thư mục du lieu, `2` | Nhánh phát hiện đầu vào là thư mục | 1 |
| broken-link, `2` | Không xác nhận được tệp thường đọc được | 1 |

Các mã `1` và `2` trong bảng là giao diện do script này quy định. Tệp rỗng được chọn là thành công không có dữ liệu; một công việc khác có thể phải coi đó là lỗi, nhưng cần nêu chính sách rõ thay vì mặc định mọi script giống nhau.

Với đầu vào sai số đối số hoặc đường dẫn rỗng, script dừng sớm với mã `2`. Với symlink tốt trỏ tới sample.txt, script có thể đọc ba dòng đích nếu tham số số dòng phù hợp; nếu nghiệp vụ cấm nhận symlink, cần bổ sung phép kiểm tra `-L` theo chính sách đó.

### Dọn dữ liệu đã tạo

Khi biến còn trỏ đúng thư mục lab:

```bash
rm -- "$thu_muc_lab/du lieu/sample.txt" "$thu_muc_lab/empty.txt" "$thu_muc_lab/good-link" "$thu_muc_lab/broken-link" "$thu_muc_lab/preview-file.sh"
rmdir -- "$thu_muc_lab/du lieu"
rmdir -- "$thu_muc_lab"
```

Các toán hạng symlink được xóa là chính các liên kết, không theo chúng để xóa đích. Không cần xóa đệ quy. Nếu còn dữ liệu do bạn tạo thêm, kiểm tra trước; `rmdir` không bỏ một thư mục vẫn chứa mục khác.

## 11. Thiết kế điều kiện theo dữ liệu và hành động

Trước một phép thử, xác định bạn đang hỏi về chuỗi, giá trị số hay đối tượng trên đĩa. Sau đó chọn một câu hỏi hẹp: “không rỗng”, “trong miền 1..20”, “tệp thường đọc được”, thay vì dùng một điều kiện tồn tại để đại diện cho mọi yêu cầu.

Đặt các bước kiểm tra theo quan hệ phụ thuộc. Số tham số cần đúng trước khi lấy tham số bắt buộc; dạng số cần hợp lệ trước khi chuyển cơ số; loại đối tượng cần phù hợp trước khi chọn cách đọc. Khi lỗi có ý nghĩa khác nhau, các nhánh nhỏ với thông báo cụ thể thường dễ bảo trì hơn một biểu thức dài gộp tất cả.

Một phép thử quyền hoặc tồn tại chỉ là thông tin ở thời điểm kiểm tra. Hãy kiểm tra cả trạng thái thao tác thật và giữ chẩn đoán khi nó thất bại. Nhờ vậy, script Bash trên Ubuntu có thể phản hồi đúng với dữ liệu không hợp lệ, trạng thái hệ thống thay đổi và các trường hợp rỗng mà không biến mọi tình huống thành cùng một thông báo lỗi.
