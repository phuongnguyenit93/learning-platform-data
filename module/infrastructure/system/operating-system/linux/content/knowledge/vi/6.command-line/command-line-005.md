# Globbing, brace expansion và command substitution

Khi chạy một lệnh trong Bash, các đối số mà chương trình nhận được có thể khác với những gì bạn vừa gõ. Mẫu `*.log` có thể trở thành nhiều tên tệp, `host{01..03}` có thể trở thành ba chuỗi, còn `$(hostname)` được thay bằng kết quả của một lệnh. Đây là các phép khai triển do shell thực hiện trước khi gọi chương trình đích.

Trong quản trị Ubuntu, các cơ chế này giúp chọn nhóm nhật ký, tạo cấu trúc thư mục thực hành và ghép thông tin hệ thống vào một câu lệnh. Hiểu đúng chúng cũng giúp tránh xử lý nhầm tập tệp hoặc phá vỡ tên tệp có khoảng trắng.

Bài học dùng **Bash trên Ubuntu**, với globbing và brace expansion được bật, trừ các phần chủ động thay đổi tùy chọn. Các khối `bash` dành cho terminal Linux, không nhập trực tiếp vào PowerShell. Bài không yêu cầu quyền quản trị, cài gói hay sửa cấu hình hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt khai triển tên đường dẫn, khai triển dấu ngoặc nhọn và thay thế lệnh.
- Dự đoán mẫu nào phụ thuộc vào tệp đang có và mẫu nào chỉ sinh chuỗi.
- Dùng dấu nháy để kiểm soát việc khai triển và ranh giới đối số.
- Xử lý trường hợp glob không tìm được tên phù hợp.
- Lấy đầu ra văn bản của lệnh mà không vô tình tách thành nhiều đối số.
- Duyệt nhóm tệp bằng glob hoặc mảng Bash, thay vì phân tích văn bản đầu ra của `ls`.

## 1. Ba phép khai triển giải quyết ba nhu cầu khác nhau

| Cơ chế | Cú pháp ví dụ | Dữ liệu quyết định kết quả | Có cần tên tệp tồn tại không? |
|---|---|---|---|
| Globbing, còn gọi là filename/pathname expansion | `*.log` | Các tên phù hợp trong hệ thống tệp và thiết lập Bash | Có, để thu được các tên khớp; khi không khớp còn phụ thuộc tùy chọn shell |
| Brace expansion | `host{01..03}` | Văn bản trong biểu thức | Không |
| Command substitution | `$(hostname)` | stdout của lệnh nằm bên trong | Không phải bản chất của cơ chế; lệnh bên trong có thể tự truy cập tệp |

Đừng suy luận rằng mọi ký hiệu trông giống mẫu đều được chương trình đích xử lý. Ví dụ:

```bash
printf '<%s>\n' host{01..03}
```

Bash sinh ra ba đối số dữ liệu rồi mới gọi `printf`. `printf` không cần biết cú pháp `{01..03}`.

Trong các ví dụ của bài, định dạng `'<%s>\n'` giúp nhìn ranh giới từng đối số: mỗi giá trị được in bên trong một cặp `<...>`. Đây là công cụ quan sát hữu ích hơn một dòng `echo` chỉ nối các giá trị bằng dấu cách.

## 2. Globbing: tìm các tên phù hợp với mẫu

Globbing là phép khai triển tên đường dẫn. Bash tìm tên khớp với mẫu rồi thay từ chứa mẫu bằng các tên đó. Kết quả có thể là một tên, nhiều tên hoặc một tình huống không khớp.

### 2.1. Các ký hiệu cơ bản

| Mẫu | Cách đọc | Ví dụ tên có thể khớp |
|---|---|---|
| `*.log` | Không hoặc nhiều ký tự, rồi đến `.log` | `app.log`, `kernel.log`, `bao cao.log` |
| `app?.log` | Đúng một ký tự giữa `app` và `.log` | `app1.log`, `appA.log` |
| `app[123].log` | Một ký tự thuộc tập `1`, `2`, `3` | `app1.log`, `app2.log`, `app3.log` |
| `app[!12].log` | Một ký tự không thuộc tập `1`, `2` | `app3.log`, `appA.log` |
| `logs/*.log` | Các tên kết thúc bằng `.log` ngay trong `logs` | `logs/app.log` |

`?` không có nghĩa là “có cũng được, không có cũng được”: nó yêu cầu đúng một ký tự. Vì vậy, `app?.log` không khớp `app.log`, cũng không khớp `app12.log`.

Trong globbing, `*` không có nghĩa giống `*` của biểu thức chính quy. Chẳng hạn, glob `app*.log` là một mẫu tên đường dẫn; biểu thức chính quy `app*.log` lại được diễn giải theo quy tắc khác. Không dùng hai ngôn ngữ mẫu này thay thế cho nhau.

Các khoảng như `[a-z]` còn liên quan đến locale và quy tắc so khớp. Với bài nhập môn hoặc khi cần tập ký tự rõ ràng, nên ưu tiên một tập tường minh như `[123]` thay vì suy đoán ý nghĩa của mọi khoảng chữ trong mọi môi trường.

### 2.2. Mẫu hoạt động trên từng thành phần đường dẫn

Với:

```bash
printf '<%s>\n' logs/*.log
```

Bash xét các tên ngay trong thư mục `logs`. Mẫu này không tự đi vào `logs/archive/old.log`: dấu `/` phân chia các thành phần đường dẫn và không bị `*` thông thường vượt qua.

Bash có khả năng duyệt nhiều cấp với `**` khi bật `globstar`, nhưng đó là một chế độ riêng. Không tự giả định `**` luôn hoạt động như tìm đệ quy nếu chưa kiểm tra tùy chọn shell.

Globbing cũng không khẳng định kết quả là tệp thường. Một thư mục tên `reports.log` có thể khớp `*.log`. Khi tác vụ yêu cầu đọc tệp thường, cần thêm kiểm tra loại đối tượng, chẳng hạn `[ -f "$tep" ]` trong vòng lặp.

### 2.3. Tệp ẩn không tự được bao gồm

Theo thiết lập thông thường của Bash, `*` không khớp một thành phần tên bắt đầu bằng dấu chấm. Vì vậy, `*.log` thường không bao gồm `.debug.log`, dù phần đuôi của tên vẫn là `.log`.

Bạn có thể viết mẫu bắt đầu bằng dấu chấm khi muốn nhắm đến các tên đó, hoặc bật `dotglob` trong phạm vi có kiểm soát. Đừng dùng một kết quả liệt kê không có tệp ẩn để kết luận rằng không có nhật ký ẩn trong thư mục.

Các quy tắc về tên khớp, dấu chấm và trường hợp không khớp được mô tả trong [Bash Reference Manual, phần Filename Expansion](https://www.gnu.org/software/bash/manual/bash.pdf#page=45).

## 3. Dấu nháy quyết định phần nào được globbing

So sánh ba lệnh:

```bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
```

Lệnh đầu cho phép Bash tìm các tên khớp. Hai lệnh sau truyền nguyên văn `*.log` làm một đối số dữ liệu. Dấu nháy đơn và dấu nháy kép đều bảo vệ dấu `*` trong trường hợp này.

### 3.1. Bảo vệ thư mục, để mẫu bên ngoài dấu nháy

Giả sử biến `thu_muc` chứa một đường dẫn có dấu cách:

```bash
thu_muc='/tmp/nhat ky thu nghiem'
printf '<%s>\n' "$thu_muc"/*.log
```

Phần `"$thu_muc"` được giữ nguyên thành một thành phần đường dẫn; phần `*.log` bên ngoài dấu nháy vẫn tham gia globbing. Các phần đứng liền nhau không có dấu cách sẽ tạo thành cùng một từ trước khi khai triển tên đường dẫn.

Nếu viết:

```bash
printf '<%s>\n' "$thu_muc/*.log"
```

thì dấu `*` cũng nằm trong dấu nháy. Chương trình nhận nguyên văn một đường dẫn kết thúc bằng `/*.log`, không nhận danh sách tệp.

Đây là trường hợp nên **bảo vệ giá trị biến, để ký hiệu mẫu ra ngoài dấu nháy**. Không phải mọi dấu `*` xuất hiện trong một câu lệnh đều nên được bọc giống nhau.

### 3.2. Tên khớp có khoảng trắng vẫn là một đối số

Nếu thư mục có `bao cao.log`, một glob khớp tên đó tạo ra một đối số chứa cả tên. Bash không tách lại tên vừa thu được từ globbing chỉ vì trong tên có dấu cách.

Nhưng nếu sau đó bạn lấy tên từ biến mà bỏ dấu nháy, phép khai triển biến có thể trải qua word splitting và globbing mới. Vì vậy, trong vòng lặp hãy viết:

```bash
for tep in "$thu_muc"/*.log; do
    [ -f "$tep" ] || continue
    printf 'Tep thuong: <%s>\n' "$tep"
done
```

`"$tep"` bảo toàn tên khi truyền cho phép thử và `printf`. Kiểm tra `-f` bỏ qua các đối tượng không phải tệp thường; nó cũng giúp mẫu chưa khớp bị giữ nguyên không trở thành một tệp được xử lý trong trường hợp thông thường.

Không dùng `for tep in $(ls ...)` để thay thế cách duyệt này. Đầu ra văn bản của `ls` không phải một danh sách đối số được bảo toàn ranh giới tên tệp.

## 4. Khi glob không khớp: ba cách xử lý khác nhau

Giả sử thư mục hiện tại không có tên kết thúc bằng `.xyz`.

| Chế độ | Kết quả đối với `*.xyz` không khớp |
|---|---|
| Mặc định thông thường, không bật `nullglob` hoặc `failglob` | Giữ nguyên chuỗi `*.xyz` |
| Bật `nullglob` | Loại bỏ từ chứa mẫu không khớp |
| Bật `failglob` | Báo lỗi khai triển và không chạy lệnh chứa mẫu ấy |

Vì vậy, không nên hiểu “không có tệp khớp” luôn đồng nghĩa với “chương trình nhận một danh sách rỗng”.

Có thể xem thiết lập hiện tại bằng:

```bash
shopt nullglob failglob dotglob globstar
```

Lệnh này hiển thị trạng thái các tùy chọn được hỏi; đừng lấy mã thoát của riêng `shopt` ở đây làm kết luận về kết quả tìm tệp.

### 4.1. Giới hạn thay đổi tùy chọn bằng subshell

Ví dụ dưới đây dùng ngoặc tròn để các thay đổi không tồn tại ngoài khối:

```bash
(
    shopt -u failglob
    shopt -s nullglob
    danh_sach=( "$thu_muc"/*.xyz )
    printf 'So ten khop: %d\n' "${#danh_sach[@]}"
)
```

Nếu không có tên khớp, mảng có 0 phần tử. Dùng mảng ở đây giúp đếm rõ ràng, thay vì suy ra từ một dòng đầu ra trống.

`nullglob` tiện cho vòng lặp và mảng, nhưng có thể làm thay đổi ý nghĩa của một lệnh khi toàn bộ toán hạng biến mất. Ví dụ, một tiện ích có thể chuyển sang đọc đầu vào chuẩn khi không còn đối số tệp. Hãy kiểm tra số phần tử trước khi gọi một tác vụ yêu cầu ít nhất một tệp.

### 4.2. Mảng giữ từng tên thành từng phần tử

Một mẫu thường dùng trong Bash:

```bash
(
    shopt -u failglob
    shopt -s nullglob
    tep_log=( "$thu_muc"/*.log )

    if ((${#tep_log[@]} == 0)); then
        printf '%s\n' 'Khong co ten khop mau .log'
    else
        for tep in "${tep_log[@]}"; do
            printf '<%s>\n' "$tep"
        done
    fi
)
```

`"${tep_log[@]}"` khai triển mỗi phần tử thành một đối số riêng. Đây là cú pháp mảng Bash, khác với một biến vô hướng chứa chuỗi nhiều tên cách nhau bằng dấu cách. Nếu cần tệp thường, thêm kiểm tra `-f` khi duyệt, vì mảng trên chỉ thể hiện các tên khớp mẫu.

## 5. Brace expansion: sinh chuỗi mà không tìm tệp

Brace expansion dùng dấu ngoặc nhọn để tạo nhiều chuỗi có phần chung. Nó không xác nhận chuỗi đó có phải tên tệp hay không và không tự tạo đối tượng trong hệ thống tệp.

### 5.1. Danh sách lựa chọn

```bash
printf '<%s>\n' service-{web,db,cache}
```

Kết quả:

```text
<service-web>
<service-db>
<service-cache>
```

Thứ tự theo danh sách viết trong dấu ngoặc nhọn. Các chuỗi không cần tồn tại trước.

Không thêm dấu cách như sau nếu bạn muốn một biểu thức duy nhất:

```bash
printf '<%s>\n' service-{web, db, cache}
```

Các dấu cách không được bảo vệ tách dòng lệnh thành nhiều từ, làm mất cấu trúc dự định. Viết gọn `{web,db,cache}` là cách phù hợp cho ví dụ này.

### 5.2. Dãy số và bước nhảy

```bash
printf '<%s>\n' host{01..03}
printf '<%s>\n' lan-{1..5..2}
printf '<%s>\n' nguoc-{3..1}
```

Ba nhóm kết quả tương ứng:

```text
<host01>
<host02>
<host03>
```

```text
<lan-1>
<lan-3>
<lan-5>
```

```text
<nguoc-3>
<nguoc-2>
<nguoc-1>
```

Số có tiền tố `0` trong biểu thức giúp giữ độ rộng như `01`, `02`, `03`. Một biểu thức có thể kết hợp nhiều nhóm:

```bash
printf '<%s>\n' {app,kernel}.{log,bak}
```

Nó sinh bốn chuỗi: `app.log`, `app.bak`, `kernel.log`, `kernel.bak`. Không chuỗi nào trong số đó được tạo thành tệp chỉ vì bạn chạy `printf`.

Nếu dùng với `mkdir`, chính `mkdir` mới tạo thư mục từ các đối số đã được Bash sinh ra. Ví dụ khái niệm `mkdir -p -- "$thu_muc"/{daily,weekly}` cần biến `thu_muc` trỏ đến nơi bạn chủ động quản lý.

### 5.3. Dấu nháy và biến không hoạt động như nhiều người dự đoán

```bash
printf '<%s>\n' 'host{01..03}'
```

in một chuỗi nguyên văn. Brace expansion cần các ký hiệu cấu trúc không bị bảo vệ bằng dấu nháy.

Mặt khác:

```bash
so_cuoi=3
printf '<%s>\n' {1..$so_cuoi}
```

không sinh dãy `1`, `2`, `3`. Brace expansion diễn ra trước khai triển biến; ở thời điểm đó, điểm cuối chưa phải số nguyên hợp lệ. Sau khai triển biến, kết quả thông thường là chuỗi `{1..3}`, và Bash không quay lại chạy brace expansion lần nữa.

Nếu giới hạn là một số động do chương trình tính ra, dùng vòng lặp số của Bash, sau khi kiểm tra rằng giá trị đầu vào là số nguyên phù hợp với nghiệp vụ:

```bash
so_cuoi=3
for ((i=1; i<=so_cuoi; i++)); do
    printf 'host%02d\n' "$i"
done
```

Không cần dùng `eval` để ép Bash diễn giải lại chuỗi. Với tác vụ này, vòng lặp thể hiện trực tiếp ý định và tránh thêm một vòng phân tích cú pháp.

Brace expansion là khả năng của Bash và một số shell khác, không phải cú pháp có thể mặc định dùng trong mọi `/bin/sh`. Chạy script Bash bằng Bash; gọi `sh script.sh` có thể đổi shell diễn giải và làm các biểu thức này không hoạt động như dự kiến. Xem [Bash: Brace Expansion](https://www.gnu.org/software/bash/manual/html_node/Brace-Expansion.html).

## 6. Command substitution: lấy stdout của lệnh làm dữ liệu

Cú pháp nên dùng trong bài là:

```bash
$(lenh)
```

Bash chạy phần lệnh bên trong rồi thay biểu thức bằng stdout của nó. Dạng dấu nháy ngược cũng tồn tại, nhưng `$(...)` thường dễ đọc và lồng nhau hơn.

Ví dụ thực tế trên Ubuntu:

```bash
ten_may=$(hostname)
printf 'May dang thao tac: %s\n' "$ten_may"
```

`hostname` được thực thi; đầu ra của nó được lưu vào biến `ten_may`. Khi truyền biến cho `printf`, dấu nháy kép giữ toàn bộ giá trị thành một đối số.

Một ví dụ không phụ thuộc tên máy:

```bash
ket_qua=$(printf '%s\n' 'bao cao ngay')
printf '<%s>\n' "$ket_qua"
```

Kết quả:

```text
<bao cao ngay>
```

Phép gán thông thường `ket_qua=$(...)` không thực hiện word splitting hay filename expansion trên giá trị gán. Nhưng khi dùng lại biến làm đối số, vẫn cần `"$ket_qua"` để giữ nguyên ranh giới.

### 6.1. Dấu nháy kép giữ dữ liệu; không ngăn chạy lệnh bên trong

```bash
printf '<%s>\n' "$(printf '%s\n' 'bao cao ngay')"
```

lấy kết quả và truyền thành một đối số. Command substitution vẫn được thực hiện bên trong dấu nháy kép.

Nếu bỏ dấu nháy ngoài:

```bash
printf '<%s>\n' $(printf '%s\n' 'bao cao ngay')
```

với `IFS` mặc định, đầu ra bị tách tại các dấu cách. Kết quả là ba đối số: `bao`, `cao`, `ngay`.

Nếu đầu ra còn chứa một mẫu như `*.log`, phần không được bảo vệ cũng có thể bị globbing sau khi bị tách. Vì vậy, command substitution không được đặt trong dấu nháy có thể vô tình biến dữ liệu của một lệnh thành danh sách tên tệp của thư mục hiện tại.

Ngược lại, dấu nháy đơn giữ nguyên toàn bộ văn bản:

```bash
printf '<%s>\n' '$(hostname)'
```

Lệnh này in `<$(hostname)>`, không gọi `hostname`. Tài liệu [Bash về Command Substitution](https://manpages.debian.org/trixie/bash/bash.1.en.html) nêu cả việc thu stdout và tác dụng của dấu nháy đối với bước tách từ, khai triển tên đường dẫn.

### 6.2. Các dòng xuống hàng ở cuối bị loại bỏ

Command substitution loại bỏ các ký tự xuống hàng ở **cuối** đầu ra. Nó không tự xóa các dòng xuống hàng nằm giữa nội dung.

```bash
noi_dung=$(printf 'A\nB\n\n')
printf '<%s>\n' "$noi_dung"
```

Kết quả:

```text
<A
B>
```

Ký tự xuống hàng giữa `A` và `B` vẫn còn. Hai ký tự xuống hàng sau `B` không còn trong giá trị biến; dấu `>` xuất hiện ngay sau `B`. Dấu nháy kép khi dùng lại biến bảo toàn dòng xuống hàng bên trong, nhưng không khôi phục các dòng cuối đã bị command substitution loại bỏ.

Do đặc điểm này, `$(cat tep)` không phải công cụ sao chép nguyên vẹn mọi byte của một tệp. Khi cần chuyển nguyên dữ liệu từ chương trình này sang chương trình khác, thường nên dùng chuyển hướng hoặc pipeline thay vì đưa toàn bộ nội dung vào biến shell. Dữ liệu nhị phân, đặc biệt ký tự NUL, cũng không phù hợp với biến chuỗi Bash.

### 6.3. Chỉ stdout được thu, stderr vẫn có đường riêng

```bash
ket_qua=$(
    printf '%s\n' 'du lieu'
    printf '%s\n' 'thong bao chan doan' >&2
)
printf 'Da thu: <%s>\n' "$ket_qua"
```

Bạn thấy thông báo chẩn đoán trên stderr, còn biến chỉ chứa `du lieu`. Nếu chủ động thêm `2>&1` bên trong, bạn sẽ trộn stderr vào stdout được thu. Chỉ làm vậy khi thực sự muốn dữ liệu và chẩn đoán nằm chung một chuỗi.

### 6.4. Môi trường subshell và mã thoát

Với dạng `$(...)`, lệnh chạy trong môi trường subshell. Ví dụ:

```bash
vi_tri=$(cd /etc && pwd)
printf 'Vi tri ben trong: %s\n' "$vi_tri"
pwd
```

Biến nhận đường dẫn do lệnh bên trong in ra. Lệnh `pwd` cuối vẫn cho biết thư mục của shell bên ngoài; thao tác `cd` bên trong không đổi thư mục của shell đó.

Đầu ra thu được và mã thoát là hai kênh khác nhau. Phép gán chỉ chứa command substitution có thể được kiểm tra trực tiếp:

```bash
if ten_may=$(hostname); then
    printf 'Ten may: %s\n' "$ten_may"
else
    ma_thoat=$?
    printf 'Khong lay duoc ten may; ma = %d\n' "$ma_thoat" >&2
fi
```

Đừng suy ra thành công chỉ từ việc biến có hoặc không có dữ liệu. Cũng đừng kiểm tra mã của `printf` bên ngoài để suy ra mã của một lệnh nằm trong `$(...)`: nếu bạn viết `printf '%s\n' "$(lenh)"`, mã cuối của lệnh đơn bên ngoài là của `printf`.

## 7. Thứ tự khai triển giải thích nhiều kết quả bất ngờ

Với các cơ chế đang học, thứ tự cần nhớ là:

```text
Brace expansion
    ↓
Khai triển biến và command substitution
    ↓
Word splitting, khi được phép
    ↓
Filename expansion, khi được phép
    ↓
Gỡ dấu nháy thuộc cú pháp và gọi lệnh
```

Đây là sơ đồ tập trung vào bài học, không liệt kê mọi loại khai triển của Bash. Dấu nháy quyết định nhiều bước có được áp dụng cho từng phần của từ hay không. Thứ tự tổng quát được mô tả trong [Bash, phần Shell Expansions](https://tool.oschina.net/uploads/apidocs/bash-manual/Shell-Expansions.html).

Ví dụ kết hợp:

```bash
printf '<%s>\n' "$thu_muc"/{app,kernel}*.log
```

Bash trước hết sinh hai nhánh văn bản có tiền tố `app` và `kernel`, rồi lấy giá trị biến thư mục và tìm các tên phù hợp với từng nhánh. Nếu một nhánh không khớp, quy tắc không khớp vẫn được áp dụng riêng cho nhánh đó.

Một hệ quả khác:

```bash
mau='{app,kernel}.log'
printf '<%s>\n' "$mau"
```

in nguyên giá trị `{app,kernel}.log`. Giá trị biến không được tự động diễn giải lại thành brace expansion.

Tương tự, đầu ra của command substitution không tự trở thành một đoạn mã shell mới. Dấu chấm phẩy xuất hiện trong dữ liệu thu được không tự chạy thêm một lệnh. Tuy vậy, dữ liệu không được bảo vệ vẫn có thể bị word splitting và globbing ở các bước sau. Phân biệt “không phân tích lại thành mã” với “không có khai triển tiếp theo” là điều cần thiết.

## 8. Thực hành trên một tập dữ liệu tự tạo

### 8.1. Chuẩn bị

Trong Bash trên Ubuntu, tạo một thư mục tạm và tập tên có chủ đích:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -p -- "$thu_muc_lab/logs/archive"
    printf '%s\n' 'app ready' > "$thu_muc_lab/logs/app.log"
    printf '%s\n' 'kernel ready' > "$thu_muc_lab/logs/kernel.log"
    printf '%s\n' 'report ready' > "$thu_muc_lab/logs/bao cao.log"
    printf '%s\n' 'hidden ready' > "$thu_muc_lab/logs/.hidden.log"
    printf '%s\n' 'old ready' > "$thu_muc_lab/logs/archive/old.log"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các thao tác tạo thư mục và ghi tệp không báo lỗi. Giữ biến `thu_muc_lab` trong cùng phiên shell; nếu mở phiên khác, giá trị không tự được giữ lại. Toàn bộ tệp thực hành nằm dưới thư mục tạm vừa in ra.

Tập dữ liệu có ba tệp `.log` không ẩn trực tiếp trong `logs`, một tệp `.log` ẩn và một tệp `.log` nằm sâu hơn trong `archive`. Không cộng tệp ở thư mục con vào kết quả của mẫu chỉ xét một cấp.

### 8.2. Đề bài: dự đoán trước khi chạy

**A. Quan sát các tên khớp và ranh giới đối số**

```bash
(
    unset GLOBIGNORE
    set +f
    shopt -u nullglob failglob dotglob
    printf '<%s>\n' "$thu_muc_lab"/logs/*.log
)
```

Có bao nhiêu đường dẫn được in? Tên `bao cao.log` chiếm một đối số hay hai? Tệp ẩn và tệp trong `archive` có xuất hiện không?

**B. Đưa cả dấu `*` vào dấu nháy**

```bash
printf '<%s>\n' "$thu_muc_lab/logs/*.log"
```

So sánh với A. Đây có phải là kiểm tra không có tệp phù hợp không?

**C. Không khớp trong hai chế độ**

```bash
(
    unset GLOBIGNORE
    set +f
    shopt -u nullglob failglob
    printf '<%s>\n' "$thu_muc_lab"/logs/*.xyz
)

(
    unset GLOBIGNORE
    set +f
    shopt -u failglob
    shopt -s nullglob
    ten_khop=( "$thu_muc_lab"/logs/*.xyz )
    printf 'So phan tu: %d\n' "${#ten_khop[@]}"
)
```

Giải thích sự khác biệt giữa một chuỗi mẫu được giữ nguyên và một mảng không có phần tử.

**D. Sinh tên có thể chưa tồn tại**

```bash
printf '<%s>\n' "$thu_muc_lab"/logs/{app,kernel,missing}.log
```

Có bao nhiêu chuỗi được in? Việc một đường dẫn được in có chứng minh tệp đó tồn tại không?

**E. Thu một chuỗi có dấu cách**

```bash
ket_qua=$(printf '%s\n' 'bao cao.log')
printf '<%s>\n' "$ket_qua"
```

Giải thích vì sao dấu xuống hàng do `printf` bên trong tạo ra không nằm ở cuối giá trị biến, còn dấu cách bên trong vẫn được giữ.

### 8.3. Phần tự đối chiếu

**A:** Có ba đường dẫn: `app.log`, `bao cao.log` và `kernel.log`, đều nằm trực tiếp trong `logs`. Đường dẫn chứa `bao cao.log` là một đối số. `.hidden.log` bị loại do chế độ thông thường không khớp dấu chấm đầu tên; `archive/old.log` nằm ở cấp sâu hơn. Thứ tự trình bày tên có thể chịu ảnh hưởng thiết lập môi trường; yêu cầu của bài là đúng tập tên và đúng số đối số.

**B:** Chỉ có một chuỗi chứa nguyên văn `*.log`. Đây là trường hợp không cho phép globbing ở vị trí đó; không phải bằng chứng rằng tìm kiếm đã chạy nhưng không tìm được tệp.

**C:** Khối đầu in một đường dẫn kết thúc nguyên văn bằng `*.xyz`, vì không có tên phù hợp và `nullglob` tắt. Khối sau tạo mảng 0 phần tử rồi in `So phan tu: 0`. Mỗi khối chạy trong subshell, nên các thay đổi tùy chọn không tồn tại ngoài khối.

**D:** Có ba chuỗi được in, theo thứ tự `app.log`, `kernel.log`, `missing.log` sau cùng một tiền tố thư mục. Brace expansion chỉ sinh văn bản, nên việc `missing.log` được in không chứng minh nó tồn tại. Trong tập dữ liệu đã chuẩn bị, tệp ấy chưa được tạo.

**E:** Biến chứa `bao cao.log` và không chứa ký tự xuống hàng ở cuối. `"$ket_qua"` truyền cả chuỗi thành một đối số, nên đầu ra là `<bao cao.log>` trên một dòng. Ký tự xuống hàng cuối dòng quan sát được lúc này do định dạng của `printf` bên ngoài tạo ra.

Có thể mở rộng thực hành bằng cách bật `dotglob` trong một subshell rồi đếm lại các tên `.log` trực tiếp trong `logs`: với đúng tập dữ liệu trên, kết quả sẽ có thêm `.hidden.log`, thành bốn tên. Tệp `archive/old.log` vẫn không được mẫu một cấp đưa vào.

## 9. Chọn cách viết theo loại dữ liệu

| Nhu cầu | Cách tiếp cận phù hợp |
|---|---|
| Chọn các tên hiện có theo phần đuôi | Glob như `"$thu_muc"/*.log`, kèm quy tắc khi không khớp |
| Sinh một tập tên cố định có phần chung | Brace expansion như `host{01..03}` |
| Sinh số lượng tên phụ thuộc một số đã tính | Vòng lặp số với dữ liệu đầu vào đã kiểm tra |
| Lấy một giá trị văn bản do lệnh trả về | `bien=$(lenh)`, kiểm tra mã thoát, dùng lại bằng `"$bien"` |
| Giữ một danh sách tên tệp | Mảng hoặc vòng lặp với từng đường dẫn được bảo toàn |
| Chuyển nguyên nội dung giữa các công cụ | Chuyển hướng hoặc pipeline, tùy tác vụ |

Khi đọc một lệnh có phép khai triển, hãy tự trả lời: chuỗi này đang đại diện cho dữ liệu văn bản hay một tập tên đường dẫn; điều gì xảy ra nếu kết quả rỗng; và dấu nháy đang bảo vệ phần nào. Ba câu hỏi đó giúp bạn dự đoán chính xác các đối số mà công cụ Linux thực sự nhận được.
