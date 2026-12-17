# Đầu vào, đầu ra, lỗi chuẩn và chuyển hướng dữ liệu

## Mục tiêu bài học

Một lệnh Linux có thể nhận dữ liệu từ tệp, ghi kết quả sang tệp khác và gửi thông báo chẩn đoán ra màn hình. Nắm được những đường đi này giúp bạn lưu kết quả kiểm tra hệ thống, tách lỗi khỏi dữ liệu và đọc log chính xác khi quản trị Ubuntu.

Sau bài học, bạn có thể:

- Phân biệt đầu vào chuẩn, đầu ra chuẩn và lỗi chuẩn.
- Dùng `<`, `>`, `>>`, `2>` và `2>>` đúng mục đích.
- Giải thích `2>&1` và vì sao thứ tự chuyển hướng làm thay đổi kết quả.
- Kiểm tra mã kết thúc thay vì suy đoán thành công từ màn hình hoặc kích thước log.
- Tránh ghi đè ngoài ý muốn, đặc biệt khi đầu vào và đầu ra trỏ cùng một tệp.
- Thực hành tách và gộp dữ liệu trong một thư mục lab riêng, không cần quyền quản trị.

Ví dụ dùng Bash trên Ubuntu. Các lệnh chỉ ghi tệp mẫu trong môi trường thực hành; không cần chỉnh cấu hình hệ thống, đọc log đặc quyền hay dùng `sudo` để hoàn thành bài.

## 1. Ba luồng chuẩn của một tiến trình

Khi chạy một lệnh từ terminal, tiến trình thường được cung cấp ba mô tả tệp chuẩn, gọi là file descriptor:

| Số | Tên | Tên thường dùng | Vai trò thông thường |
|---|---|---|---|
| `0` | Standard input | stdin, đầu vào chuẩn | Dữ liệu đầu vào mà chương trình đọc |
| `1` | Standard output | stdout, đầu ra chuẩn | Kết quả thông thường mà chương trình xuất |
| `2` | Standard error | stderr, lỗi chuẩn | Thông báo chẩn đoán, cảnh báo hoặc lỗi |

Trong một phiên terminal tương tác thông thường, stdin nhận từ terminal, còn stdout và stderr cùng hiển thị ở terminal. Vì hai luồng ra xuất hiện trên cùng màn hình, bạn có thể tưởng chúng là một. Thực tế, shell có thể chuyển mỗi luồng đến nơi khác nhau.

```text
                       +------------------+
stdin, số 0 ---------->|    Chương trình   |----------> stdout, số 1
                       |                  |----------> stderr, số 2
                       +------------------+
```

Tên “lỗi chuẩn” không có nghĩa mọi nội dung ở đó đều là lỗi nghiêm trọng. Một công cụ có thể gửi tiến độ hoặc cảnh báo lên stderr trong khi vẫn hoàn thành thành công. Ngược lại, một chương trình có thể có quy ước đầu ra khác; hãy đọc tài liệu của chương trình khi cần diễn giải chính xác.

### Ví dụ quan sát hai luồng

```bash
printf 'ket qua binh thuong\n'
printf 'thong bao chan doan\n' >&2
```

Cả hai dòng có thể xuất hiện trên màn hình. Dòng thứ hai dùng `>&2` để gửi đầu ra của `printf` đến stderr. Sau khi thêm chuyển hướng, bạn sẽ thấy hai dòng có thể đi vào hai đích khác nhau.

Đầu ra chuẩn không phải nơi duy nhất chương trình có thể ghi dữ liệu. Một ứng dụng có thể tự mở tệp log hoặc gửi thông điệp đến dịch vụ ghi log; chuyển hướng stdout/stderr không tự thu được mọi nguồn log đó.

## 2. Shell thiết lập đường đi trước khi chương trình chạy

Xét câu lệnh minh họa:

```bash
sort < input.txt > sorted.txt
```

Shell nhận diện các toán tử chuyển hướng, mở các tệp cần thiết rồi thiết lập stdin và stdout cho `sort`. Các ký hiệu `<` và `>` không được truyền cho `sort` như những tên tệp thông thường.

Trong ví dụ:

- `sort` đọc từ stdin; stdin đã được nối với `input.txt`.
- `sort` ghi ra stdout; stdout đã được nối với `sorted.txt`.
- stderr chưa được chuyển hướng nên vẫn đi đến đích ban đầu, thường là terminal.

Nếu shell không mở được một tệp cần thiết, nó có thể báo lỗi và không khởi chạy chương trình. Bởi vậy, lỗi của thao tác chuyển hướng có thể xảy ra trước khi chương trình bắt đầu làm công việc chính.

### Đường dẫn vẫn chịu quy tắc thư mục làm việc

`input.txt` và `sorted.txt` là đường dẫn tương đối. Chúng được diễn giải từ thư mục làm việc của shell, không từ thư mục lưu chương trình `sort` và không tự tìm trong `/etc` hay thư mục nhà.

Trước thao tác ghi, kiểm tra vị trí và đích:

```bash
pwd
ls -ld .
```

Đối với tên chứa khoảng trắng, quote toàn bộ đường dẫn:

```bash
sort < "input data.txt" > "sorted data.txt"
```

Nếu đường dẫn nằm trong biến, dùng `"$bien_duong_dan"`. Việc quote không thay đổi ý nghĩa của chuyển hướng; nó giúp shell nhận đúng một tên tệp.

## 3. Nhận đầu vào bằng <

Toán tử `<` mở tệp để làm đầu vào chuẩn:

```bash
wc -l < input.txt
```

`wc -l` đếm số ký tự xuống dòng mà nó đọc. Khi đọc từ stdin như trên, kết quả thường chỉ có số đếm, không kèm tên tệp đầu vào.

So sánh:

```bash
wc -l input.txt
wc -l < input.txt
```

Dòng đầu đưa `input.txt` làm đối số để `wc` tự mở; dòng sau để shell mở tệp làm stdin. Với tệp văn bản mẫu kết thúc mỗi dòng bằng newline, hai lệnh cho cùng số đếm nhưng hình thức đầu ra có thể khác.

Với `cat`:

```bash
cat input.txt
cat < input.txt
```

hai cách đều có thể hiển thị cùng nội dung tệp mẫu. Điều đó không có nghĩa mọi chương trình đều coi đối số và stdin như nhau: hành vi phụ thuộc chương trình có đọc stdin hay không và cú pháp nó hỗ trợ.

### Khi lệnh chờ nhập

Chạy `cat` không có đối số và không có chuyển hướng khiến nó có thể chờ dữ liệu từ terminal. Nhập một dòng rồi Enter, bạn sẽ thấy dòng đó được đưa ra stdout. Để kết thúc đầu vào tương tác, nhấn `Ctrl+D` khi dòng nhập đang trống. `Ctrl+C` thường dùng để ngắt lệnh, không có cùng ý nghĩa với kết thúc đầu vào bình thường.

Nếu thấy terminal chờ, đừng vội kết luận lệnh bị treo. Kiểm tra xem chương trình có đang chờ stdin hay không.

## 4. Ghi đầu ra bằng > và >>

### 4.1. > tạo mới hoặc làm rỗng tệp đích

```bash
printf 'ban ghi thu nhat\n' > output.txt
```

Nếu `output.txt` chưa tồn tại và thư mục cho phép tạo, shell tạo tệp. Nếu tệp đã tồn tại và việc ghi được phép, `>` làm rỗng nó trước khi chương trình ghi dữ liệu mới.

```bash
printf 'noi dung A\n' > output.txt
printf 'noi dung B\n' > output.txt
```

Sau hai lệnh thành công, tệp chỉ còn `noi dung B` và ký tự xuống dòng. `>` không tự giữ lịch sử hay tạo bản sao nội dung A.

### 4.2. >> nối vào cuối tệp

```bash
printf 'ban ghi tiep theo\n' >> output.txt
```

`>>` mở tệp theo chế độ nối. Nếu tệp chưa tồn tại, nó có thể được tạo; nếu đã tồn tại, dữ liệu mới được ghi tiếp vào cuối thay vì làm rỗng trước.

Ví dụ:

```bash
printf 'lan 1\n' > run.log
printf 'lan 2\n' >> run.log
```

Kết quả:

```text
lan 1
lan 2
```

`>>` không tự chèn newline giữa hai lần ghi. Trong ví dụ, newline đến từ `\n` trong `printf`. Nếu các chương trình không kết thúc bản ghi bằng newline, nội dung có thể nối liền trên cùng một dòng.

### 4.3. Chuyển hướng không tạo thư mục cha

```bash
printf 'du lieu\n' > reports/today/output.txt
```

chỉ thành công nếu các thư mục cha cần thiết tồn tại và quyền cho phép. Shell không tự tạo cả cây `reports/today` khi gặp `>`.

Đối với log quản trị, chọn `>` khi muốn một kết quả mới thay thế bản cũ; chọn `>>` khi chủ ý giữ các lần ghi trước. Tệp nối liên tục sẽ lớn dần, vì vậy quy trình ghi log lâu dài cần có cách quản lý dung lượng riêng.

## 5. Chuyển stderr riêng bằng 2> và 2>>

Viết số mô tả tệp ngay trước toán tử để chọn luồng:

```bash
ls thu-muc-khong-ton-tai 2> errors.log
```

Ở đây, stderr được ghi vào `errors.log`; stdout chưa được chuyển hướng. Việc dùng `2>` vẫn có tính chất tạo mới hoặc làm rỗng tệp đích như `>`.

Muốn nối thông báo lỗi:

```bash
ls thu-muc-khong-ton-tai 2>> errors.log
```

Muốn lưu riêng hai luồng:

```bash
ls -l existing.txt missing.txt > result.txt 2> errors.log
```

Nếu `existing.txt` có thật và `missing.txt` không có, kết quả liệt kê đối tượng có thật có thể nằm trong `result.txt`, còn chẩn đoán về đối tượng thiếu nằm trong `errors.log`. Lệnh có thể tạo ra một phần kết quả rồi kết thúc với trạng thái không thành công.

Tên trong ví dụ là dữ kiện minh họa. Phần lab sẽ tạo một tệp thật để bạn quan sát kết quả chắc chắn hơn.

### Vị trí số 2 có ý nghĩa

Trong `2> errors.log`, số `2` là một phần cú pháp chuyển hướng vì nó nằm ngay trước `>`. Không viết `2 > errors.log` rồi cho rằng tương đương: số `2` có thể trở thành đối số của chương trình, còn `>` mặc định chuyển stdout.

Tóm tắt các toán tử cơ bản:

| Cú pháp | Luồng được tác động | Cách mở đích |
|---|---|---|
| `< input.txt` | stdin, số 0 | Đọc từ tệp |
| `> output.txt` | stdout, số 1 | Ghi, làm rỗng nếu tệp đã tồn tại |
| `1> output.txt` | stdout, số 1 | Tương đương `>` |
| `>> output.txt` | stdout, số 1 | Nối cuối |
| `2> errors.log` | stderr, số 2 | Ghi, làm rỗng nếu tệp đã tồn tại |
| `2>> errors.log` | stderr, số 2 | Nối cuối |

## 6. Gộp hai luồng và đọc thứ tự từ trái sang phải

### 6.1. Ý nghĩa của 2>&1

`2>&1` yêu cầu cho mô tả tệp số 2 đi đến cùng đích mà số 1 đang trỏ tới tại thời điểm xử lý. Dấu `&` trong cú pháp này chỉ việc sao chép đích của mô tả tệp; nó không có nghĩa chạy lệnh dưới nền.

Ví dụ:

```bash
some_command > combined.log 2>&1
```

Đọc lần lượt:

1. `> combined.log`: chuyển stdout vào tệp.
2. `2>&1`: cho stderr cùng đi đến đích stdout hiện tại, tức tệp đó.

Kết quả là cả hai luồng được gửi vào `combined.log`.

`some_command` ở đây là tên minh họa, không phải công cụ có sẵn cần chạy. Trong lab, bạn sẽ thay bằng một lệnh Bash tạo hai luồng rõ ràng.

### 6.2. Đổi thứ tự sẽ đổi kết quả

```bash
some_command 2>&1 > output.log
```

Lúc này:

1. `2>&1` cho stderr đi đến đích stdout ban đầu, thường là terminal.
2. `> output.log` chuyển riêng stdout sang tệp.

Stderr vẫn đi đến đích được sao chép ở bước 1. Nó không tự đi theo mọi thay đổi của stdout xảy ra sau đó.

```text
> combined.log 2>&1            2>&1 > output.log

stdout ----> combined.log     stdout ----> output.log
stderr ----> combined.log     stderr ----> đích stdout ban đầu
```

“Đích stdout ban đầu” có thể là terminal, tệp hoặc pipe tùy môi trường. Vì vậy, giải thích đúng quy tắc sao chép đích sẽ chính xác hơn việc luôn nói stderr đi ra màn hình.

### 6.3. Không dùng hai lần mở cùng tên tệp để thay thế việc gộp

Không dùng:

```bash
some_command > same.log 2> same.log
```

như một cách gộp thông thường. Hai lần mở riêng cùng tệp có thể gây ghi đè hoặc vị trí ghi không như mong muốn. Hãy dùng một lần mở rồi sao chép đích:

```bash
some_command > same.log 2>&1
```

Muốn nối cả hai luồng:

```bash
some_command >> same.log 2>&1
```

Bash còn có dạng rút gọn `&> same.log` và `&>> same.log`, nhưng không phải mọi shell đều hỗ trợ giống nhau. Bài này ưu tiên dạng tường minh để thấy rõ số luồng và thứ tự.

### 6.4. Log gộp vẫn cần được diễn giải

Gộp stdout và stderr giúp lưu thông tin cùng một nơi, nhưng không biến chúng thành dữ liệu có cấu trúc. Chương trình có thể đệm các luồng khác nhau; nhiều tiến trình cũng có thể ghi xen kẽ. Không khẳng định thứ tự dòng trong một log bất kỳ luôn phản ánh chính xác thứ tự sự kiện trong ứng dụng.

Nếu cần xử lý kết quả bằng máy, tách dữ liệu và chẩn đoán thường dễ dùng hơn. Nếu cần xem một ca lỗi thủ công, log gộp có thể thuận tiện. Chọn theo mục đích sử dụng.

## 7. /dev/null, pipe và tee

### 7.1. /dev/null bỏ dữ liệu được ghi vào nó

`/dev/null` là thiết bị đặc biệt nhận rồi bỏ dữ liệu ghi vào. Ví dụ:

```bash
some_command > /dev/null
```

bỏ stdout nhưng giữ stderr ở đích cũ. Tương tự:

```bash
some_command > /dev/null 2>&1
```

bỏ cả hai luồng. Những thao tác này không biến mã kết thúc lỗi thành thành công, cũng không ngăn chương trình tự ghi log ở nơi khác.

Trong quá trình chẩn đoán, hãy lưu và đọc thông báo trước khi quyết định bỏ chúng. Một lệnh yên lặng hơn chưa chắc là một lệnh đã được sửa lỗi.

### 7.2. Pipe thường nối stdout, không tự nối stderr

Toán tử `|` nối stdout của lệnh trước với stdin của lệnh sau:

```bash
printf 'beta\nalpha\n' | sort
```

Ở ví dụ này, `sort` nhận hai dòng qua stdin. Stderr của lệnh trước không tự trở thành dữ liệu đầu vào của `sort`.

Đây là điểm cần phân biệt với việc gộp luồng: `|` nối hai chương trình, còn `2>&1` quyết định đích của một mô tả tệp. Không gộp thông báo chẩn đoán vào dữ liệu chỉ vì muốn mọi thứ đi qua cùng một pipe.

### 7.3. tee vừa hiển thị vừa lưu

`tee` đọc stdin, sao chép ra stdout và ghi vào các tệp được chỉ định:

```bash
printf 'ban ghi mau\n' | tee sample.log
```

Bạn vẫn thấy bản ghi trên terminal và có bản trong `sample.log`. Mặc định tệp được ghi theo cách thay nội dung; dùng `tee -a` nếu chủ ý nối cuối:

```bash
printf 'ban ghi them\n' | tee -a sample.log
```

`tee` không tự thu stderr của chương trình đứng trước. Nếu cần lưu cả hai luồng, phải cấu hình luồng rõ ràng trước khi dữ liệu tới `tee`. Việc kiểm tra trạng thái của một pipeline có quy tắc riêng; không lấy kết quả hiển thị của `tee` làm bằng chứng mọi chương trình trong pipeline đều thành công.

## 8. Mã kết thúc là tín hiệu khác với nội dung các luồng

Sau một lệnh, Bash cung cấp mã kết thúc gần nhất qua `$?`:

```bash
ls thu-muc-khong-ton-tai > result.txt 2> errors.log
command_status=$?
printf 'Ma ket thuc: %s\n' "$command_status"
```

Phải lưu ngay sau lệnh cần kiểm tra. Nếu chạy một lệnh khác rồi mới đọc `$?`, bạn có thể đang lấy trạng thái của lệnh vừa chạy sau đó.

Theo quy ước thông thường, mã `0` là thành công; mã khác `0` có ý nghĩa tùy chương trình. Ví dụ `grep` dùng mã `1` cho trường hợp không có dòng khớp, không đồng nghĩa một lỗi hệ thống. Khi tự động hóa, cần biết quy ước của lệnh cụ thể.

Các suy luận sau đều chưa đủ:

| Quan sát | Điều chưa thể kết luận |
|---|---|
| Terminal không hiện lỗi | Có thể stderr đã được chuyển hướng hoặc chương trình không in thông báo |
| `errors.log` có nội dung | Có thể chỉ là cảnh báo hoặc tiến độ, không nhất thiết mã kết thúc lỗi |
| `result.txt` đã được tạo | Shell có thể đã tạo nó trước khi chương trình thất bại |
| `result.txt` rỗng | Có thể không có dữ liệu kết quả hoặc chương trình không chạy thành công |
| Có một phần kết quả | Một phần công việc có thể thành công trước khi lệnh gặp lỗi |

Muốn đánh giá một lần chạy, kết hợp mã kết thúc, stdout, stderr và điều kiện cụ thể của công việc.

## 9. Các tình huống làm mất dữ liệu hoặc gây hiểu nhầm

### 9.1. Đọc và ghi cùng một tệp

Không dùng:

```bash
cat input.txt > input.txt
```

để “ghi lại nội dung cũ”. Shell mở đầu ra và làm rỗng `input.txt` trước khi `cat` đọc được nội dung ban đầu. Kết quả có thể là tệp rỗng và vẫn có mã kết thúc thành công.

Tương tự, `sort input.txt > input.txt` không phải cách sắp xếp an toàn tại chỗ. Dùng một tệp đầu ra khác trong thư mục được kiểm soát, kiểm tra kết quả, rồi quyết định bước thay thế theo yêu cầu sao lưu và quyền truy cập.

Hai chuỗi đường dẫn khác nhau cũng có thể chỉ cùng một đối tượng do liên kết. Vì vậy, chỉ đổi cách viết tên chưa đủ chứng minh nguồn và đích độc lập.

### 9.2. Chương trình không có kết quả nhưng tệp cũ đã bị xóa nội dung

Ngay cả khi chương trình không ghi byte nào, `> output.txt` vẫn có thể làm rỗng tệp ngay khi mở. Không chọn `>` chỉ vì bạn nghĩ “lệnh này chắc không in gì”.

Khi không muốn vô tình ghi đè tệp đã có, Bash hỗ trợ tùy chọn `noclobber`. Có thể thực hành trong một subshell để không làm thay đổi chế độ của phiên shell chính:

```bash
(
    set -C
    printf 'du lieu moi\n' > existing.txt
)
```

Nếu `existing.txt` là tệp thường đã tồn tại, Bash sẽ từ chối kiểu chuyển hướng này trong điều kiện thông thường. Nó là một lớp hỗ trợ, không thay thế việc kiểm tra đích và sao lưu; `>>` vẫn có ý nghĩa nối dữ liệu.

### 9.3. Quyền ghi thuộc tiến trình mở tệp

Trong cú pháp `sudo some_command > protected_file`, shell hiện tại xử lý `>`; chỉ chương trình phía sau `sudo` được yêu cầu chạy với quyền khác. Vì vậy, quyền cao của chương trình không tự áp dụng cho lần mở tệp do shell của bạn thực hiện.

Khi quản trị thật, cần xác định tiến trình nào đọc, tiến trình nào ghi và ai có quyền tương ứng. Không dùng quyền quản trị để vượt qua mọi lỗi trước khi kiểm tra tên tệp, CWD và chủ sở hữu. Bài lab này không tạo tệp được bảo vệ và không cần thao tác nâng quyền.

## 10. Thực hành tách, gộp và kiểm tra dữ liệu

### 10.1. Tạo thư mục riêng

Trong Bash, tạo một thư mục mới duy nhất:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-streams.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục nếu lệnh thành công và đường dẫn được in ra đúng là thư mục mới cho lab. Nếu `mktemp` báo lỗi hoặc biến rỗng, dừng tại đây.

Tạo đầu vào:

```bash
printf 'beta\nalpha\n' > "$lab_root/input.txt"
cat -- "$lab_root/input.txt"
```

Tất cả các lệnh sau dùng đường dẫn tuyệt đối thông qua `lab_root`, giúp không phụ thuộc bạn đã `cd` đến đâu. Giữ cùng cửa sổ terminal để biến còn tồn tại.

### 10.2. Đọc stdin và ghi stdout

```bash
sort < "$lab_root/input.txt" > "$lab_root/sorted.txt"
sort_status=$?
printf 'Trang thai sort: %s\n' "$sort_status"
cat -- "$lab_root/sorted.txt"
```

Dự đoán trước khi đọc đáp án: dữ liệu nào xuất hiện trong `sorted.txt`? `input.txt` có thay đổi không?

Tiếp theo:

```bash
wc -l < "$lab_root/input.txt"
wc -l "$lab_root/input.txt"
```

So sánh phần tên tệp trong hai đầu ra. Không yêu cầu khoảng trắng định dạng phải giống nhau giữa các phiên bản công cụ.

### 10.3. Ghi đè và nối cuối

```bash
printf 'lan A\n' > "$lab_root/history.log"
printf 'lan B\n' >> "$lab_root/history.log"
cat -- "$lab_root/history.log"
printf 'lan C\n' > "$lab_root/history.log"
cat -- "$lab_root/history.log"
```

Ghi nội dung quan sát sau mỗi lần `cat`. Chỉ tệp mẫu `history.log` được thay đổi; không dùng đường dẫn của tài liệu cần giữ để thử tính chất ghi đè.

### 10.4. Tách một lệnh có cả kết quả và lỗi

Tệp `input.txt` có thật; tên `missing.txt` dưới đây chưa được tạo:

```bash
ls -l -- "$lab_root/input.txt" "$lab_root/missing.txt" > "$lab_root/list.out" 2> "$lab_root/list.err"
list_status=$?
printf 'Trang thai ls: %s\n' "$list_status"
cat -- "$lab_root/list.out"
cat -- "$lab_root/list.err"
```

Xác định tệp nào chứa kết quả liệt kê và tệp nào chứa thông báo về đường dẫn thiếu. Nội dung chẩn đoán có thể khác ngôn ngữ hoặc phiên bản, nhưng phải phản ánh đúng đối tượng không tồn tại.

Lệnh có tạo một phần stdout không? Mã kết thúc có cho thấy cả yêu cầu đã hoàn thành thành công không?

### 10.5. Quan sát thứ tự 2>&1

Dùng một tiến trình Bash con để tạo hai luồng rõ ràng:

```bash
bash -c 'printf "du lieu stdout\n"; printf "chan doan stderr\n" >&2' > "$lab_root/both.log" 2>&1
cat -- "$lab_root/both.log"
```

Cả hai thông điệp được gửi vào `both.log`. Sau đó đổi thứ tự:

```bash
bash -c 'printf "du lieu stdout\n"; printf "chan doan stderr\n" >&2' 2>&1 > "$lab_root/only-out.log"
cat -- "$lab_root/only-out.log"
```

Quan sát thông báo nào xuất hiện trực tiếp trước khi đọc tệp và thông báo nào được lưu. Nếu terminal của bạn đã nằm trong một hệ chuyển hướng khác, mô tả kết quả theo đích stdout ban đầu thay vì mặc định gọi đó là màn hình.

### 10.6. Mã kết thúc không thể suy ra từ stderr

```bash
bash -c 'printf "canh bao mau\n" >&2; exit 0' > "$lab_root/warn.out" 2> "$lab_root/warn.err"
warn_status=$?
printf 'Trang thai: %s\n' "$warn_status"
cat -- "$lab_root/warn.err"
```

Tệp stderr có nội dung, nhưng mã kết thúc được chủ động đặt là `0` trong ví dụ. Đây là thí nghiệm về ba tín hiệu riêng, không phải quy tắc rằng mọi cảnh báo ngoài đời đều có thể bỏ qua.

### 10.7. Thử noclobber trong phạm vi hẹp

```bash
printf 'noi dung can giu\n' > "$lab_root/keep.txt"
(
    set -C
    printf 'noi dung thay the\n' > "$lab_root/keep.txt"
)
clobber_status=$?
printf 'Trang thai thu ghi de: %s\n' "$clobber_status"
cat -- "$lab_root/keep.txt"
```

Quan sát thông báo từ shell, mã kết thúc và nội dung còn lại trong tệp. Tùy chọn được bật trong subshell giữa hai dấu ngoặc, nên không cần đổi lại chế độ cho shell cha.

### 10.8. Vừa xem vừa lưu bằng tee

```bash
printf 'ket qua lan 1\n' | tee "$lab_root/visible.log"
printf 'ket qua lan 2\n' | tee -a "$lab_root/visible.log"
cat -- "$lab_root/visible.log"
```

Hai lần chạy vừa hiện nội dung vừa lưu vào tệp. Đọc lại tệp để xác nhận nối cuối theo ý muốn.

Không cần thử lệnh đọc và ghi cùng một tệp trên dữ liệu thật. Giữ thư mục lab để xem lại nếu cần; không có yêu cầu xóa đệ quy trong bài. Dữ liệu ở thư mục tạm có thể bị hệ thống dọn nên không dùng làm bản lưu lâu dài.

## 11. Bài tập tự giải

### Câu 1 — Chọn toán tử

Viết cú pháp chuyển hướng cho các yêu cầu sau, dùng `some_command` làm tên lệnh minh họa:

1. Ghi mới stdout vào `result.txt`, để stderr ở đích hiện tại.
2. Nối stderr vào `errors.log`, giữ stdout ở đích hiện tại.
3. Ghi mới stdout vào `result.txt` và stderr vào `errors.log`.
4. Nối cả hai luồng vào `run.log`.

### Câu 2 — Dự đoán nội dung

Giả sử mọi lệnh thành công và ban đầu không có `sample.txt`:

```bash
printf 'A\n' > sample.txt
printf 'B\n' >> sample.txt
printf 'C\n' > sample.txt
```

Tệp cuối có những dòng nào? Nếu lệnh cuối dùng `>>`, kết quả sẽ khác ra sao?

### Câu 3 — Đọc thứ tự

So sánh:

```bash
some_command > run.log 2>&1
some_command 2>&1 > run.log
```

Trong trường hợp stdout ban đầu là terminal, stderr đi đâu ở mỗi dòng? Giải thích theo từng phép thiết lập, không chỉ ghi kết quả.

### Câu 4 — Một tệp rỗng nhưng không thấy lỗi

Người học muốn sao chép lại nội dung hiện có bằng:

```bash
cat report.txt > report.txt
```

Sau lệnh, tệp rỗng và mã kết thúc là `0`. Điều đó có mâu thuẫn không? Phải thay đổi cách làm thế nào để giữ nội dung cũ khi cần biến đổi dữ liệu?

### Câu 5 — Đánh giá một lần chạy

Một công cụ ghi 20 dòng kết quả vào stdout, một thông báo lỗi vào stderr và trả mã khác `0`. Có thể báo “thành công vì tệp kết quả có dữ liệu” không? Cần trình bày kết quả thế nào?

### Câu 6 — Quyền và chuyển hướng

Vì sao một lệnh chạy qua `sudo` vẫn có thể nhận `Permission denied` ở thao tác `> protected_file`? Ai mở tệp trong cú pháp này? Không cần viết lệnh ghi vào vị trí hệ thống để trả lời.

## 12. Hướng dẫn tự đối chiếu

### Kết quả chính của lab

| Thao tác | Kết quả cần quan sát |
|---|---|
| `sort` đọc input và ghi sorted | `sorted.txt` có `alpha` rồi `beta`, mỗi từ một dòng; input giữ nguyên |
| `wc -l` với và không có `<` | Cùng số đếm là 2 cho tệp mẫu; cách có đối số thường kèm tên tệp |
| Ghi A rồi nối B | `history.log` chứa hai dòng A và B theo nội dung mẫu |
| Ghi C bằng `>` | Tệp chỉ còn dòng C theo nội dung mẫu |
| `ls` với một đường dẫn thiếu | Có kết quả cho tệp thật, có chẩn đoán cho tên thiếu, trạng thái khác 0 |
| `> both.log 2>&1` | Hai thông điệp cùng được gửi vào tệp |
| `2>&1 > only-out.log` | Tệp nhận stdout; stderr đến đích stdout ban đầu |
| Cảnh báo mẫu rồi `exit 0` | Stderr có nội dung, trạng thái vẫn là 0 theo thiết kế của ví dụ |
| Thử ghi đè với `set -C` | Shell từ chối ghi đè tệp thường có sẵn; nội dung cần giữ không bị thay |
| `tee`, sau đó `tee -a` | Có thể quan sát trực tiếp và đọc lại cả hai bản ghi trong tệp |

Nếu kết quả khác, kiểm tra từng câu lệnh, dấu nháy, vị trí số `2`, biến `lab_root` và trạng thái lệnh ngay trước. Không suy luận rằng stdout/stderr đã tự đổi ý nghĩa chỉ từ vị trí dòng trên terminal.

### Gợi ý đáp án

**Câu 1.** Cú pháp tương ứng:

```bash
some_command > result.txt
some_command 2>> errors.log
some_command > result.txt 2> errors.log
some_command >> run.log 2>&1
```

Các đường dẫn đều được diễn giải từ CWD nếu viết tương đối như trên. Cần biết rõ tệp đích có được phép ghi đè hoặc nối hay không.

**Câu 2.** Cuối cùng chỉ có dòng `C` vì lệnh cuối làm rỗng tệp trước khi ghi. Nếu dùng `>>` ở lệnh cuối, tệp có A, B, C theo thứ tự, mỗi mục một dòng nhờ `\n`.

**Câu 3.** Dòng đầu chuyển stdout sang tệp rồi sao chép đích đó cho stderr, nên cả hai vào tệp. Dòng sau sao chép đích stdout ban đầu cho stderr trước; sau đó chỉ stdout được chuyển sang tệp, nên stderr vẫn ra terminal trong giả định đã nêu.

**Câu 4.** Không mâu thuẫn. Tệp đã bị làm rỗng khi shell thiết lập stdout; `cat` có thể đọc một tệp rỗng rồi kết thúc thành công. Muốn biến đổi nội dung, dùng một đích riêng, kiểm tra đầy đủ kết quả và có bản sao khi cần trước bước thay thế; không dùng nguồn và đích là cùng đối tượng.

**Câu 5.** Chưa thể báo thành công toàn bộ. Có thể đã có kết quả một phần. Báo mã kết thúc, phần dữ liệu thu được và chẩn đoán, sau đó đối chiếu điều kiện thành công theo tài liệu công cụ. Không xóa log lỗi chỉ để làm báo cáo trông sạch hơn.

**Câu 6.** Shell của người dùng thực hiện phép mở tệp cho `>` trước khi khởi chạy lệnh. Quyền của chương trình được chạy qua `sudo` không tự nâng quyền thao tác mở tệp đó. Cần nhận diện đúng tiến trình mở tệp và chính sách quyền khi thiết kế thao tác quản trị.

Một lần chuyển hướng được kiểm chứng đầy đủ khi bạn biết nguồn dữ liệu, đích của từng luồng, tác động lên tệp có sẵn và trạng thái kết thúc của công việc.