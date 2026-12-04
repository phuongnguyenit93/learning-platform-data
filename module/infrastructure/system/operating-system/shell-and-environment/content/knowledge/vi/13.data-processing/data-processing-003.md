# Sắp xếp, gộp và thống kê dữ liệu

> **Chương:** Xử lý dữ liệu  
> **Phạm vi:** Biến các dòng văn bản và bảng dữ liệu nhỏ thành kết quả có thể kiểm tra qua shell: **sắp xếp** (sort), **loại trùng và đếm tần suất** (uniq), **ghép dữ liệu** (cat, paste, join), **tính tổng/nhóm** (awk), và thực hiện các thao tác tương ứng trên **đối tượng PowerShell**. Bài tập trung vào chuẩn POSIX sh và các tiện ích phổ biến trên Unix, đồng thời chỉ rõ nơi phải phân biệt dữ liệu văn bản với CSV thực sự, locale, kiểu số và cách gọi trong CI.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thao tác **sắp xếp**, **gộp nối dòng**, **ghép theo khóa**, **loại trùng**, **đếm tần suất** và **tổng hợp theo nhóm**; chọn đúng công cụ cho từng yêu cầu.
2. Sử dụng `sort` theo chữ, theo số, theo khóa/cột và theo thứ tự đảo, hiểu ảnh hưởng của `LC_COLLATE` / `LC_ALL`.
3. Giải thích vì sao `uniq` chỉ xử lý các dòng trùng **liền kề** và khi nào cần `sort | uniq -c`.
4. Dùng `awk` để đếm bản ghi, cộng số lượng, tính tổng tiền, nhóm theo khóa và xuất kết quả có định dạng.
5. Phân biệt `cat`, `paste`, `join` và `comm`; biết điều kiện tiền xử lý cho phép ghép dữ liệu theo khóa chính xác.
6. Đối chiếu pipeline văn bản POSIX/Bash với pipeline đối tượng PowerShell sử dụng `Sort-Object`, `Group-Object`, `Measure-Object` và `Import-Csv`.
7. Xử lý header, giá trị rỗng, dấu phân cách, số âm, dữ liệu chứa khoảng trắng, file lớn và những sai lệch do định dạng/locale.
8. Tạo một quy trình xử lý mẫu có kiểm tra trước khi ghi file hoặc dùng kết quả để ra quyết định.

**Điều kiện đầu vào:** Biết stdin/stdout/stderr, pipe `|`, chuyển hướng `>`, quoting đường dẫn/biến và cú pháp shell cơ bản. Các ví dụ chỉ thao tác trên dữ liệu minh họa, không cần tài khoản, quyền quản trị hay kết nối mạng.

## 2. Mô hình tư duy: luồng dòng, cột và bản ghi

Một pipeline xử lý văn bản thường có dạng:

~~~text
File / stdin
     |
     v
Chọn bản ghi và trường
     |
     v
Sắp xếp (sort)
     |
     +----> Loại trùng hoặc đếm tần suất (uniq)
     |
     +----> Ghép theo khóa (join) hoặc ghép theo thứ tự dòng (paste)
     |
     +----> Tổng hợp theo nhóm (awk)
     |
     v
stdout / tệp kết quả / chương trình tiếp theo
~~~

Nhưng các lệnh có trách nhiệm **khác nhau**:

| Nhu cầu | Công cụ thường dùng trên Unix | Câu hỏi quan trọng |
|---|---|---|
| Sắp xếp dòng | `sort` | So sánh toàn dòng, số hay trường thứ mấy? |
| Lấy các dòng duy nhất | `sort -u` hoặc `sort | uniq` | “Trùng” là trùng toàn dòng hay trùng một khóa? |
| Đếm số dòng giống nhau | `sort | uniq -c` | Dòng giống nhau đã đứng cạnh nhau chưa? |
| Nối nội dung các file theo chiều dọc | `cat` | Có cần giữ một dòng header duy nhất? |
| Ghép cột theo vị trí dòng | `paste` | Các file có cùng số dòng và cùng thứ tự không? |
| Ghép bảng theo khóa | `join` | Hai nguồn đã được sắp theo đúng khóa và cùng locale chưa? |
| Tìm giao/khác biệt giữa danh sách đã sắp | `comm` | Hai file có phải danh sách dòng đã sort không? |
| Tính tổng, số lượng, trung bình theo nhóm | `awk` | Định dạng số và dấu phân cách có được xác định không? |
| Xử lý dữ liệu có cấu trúc PowerShell | `Import-Csv` và các `*-Object` | Đang làm việc trên object hay chuỗi đã format? |

**Điểm mấu chốt:** Sắp xếp chỉ đổi **thứ tự**; gộp có thể thay đổi **số dòng/cột**; thống kê tạo **giá trị suy ra**. Không đồng nhất ba hoạt động này.

### 2.1. Một dữ liệu mẫu dùng xuyên suốt

Giả sử ta có file `sales.psv` với dấu `|` phân cách bốn trường:

~~~text
region|product|quantity|unit_price
north|pen|4|12
south|book|2|30
north|book|3|30
south|pen|1|12
north|pen|2|12
~~~

Ý nghĩa: mỗi dòng sau header là một giao dịch, `quantity` và `unit_price` là **số nguyên minh họa**, không có thuế hay đơn vị tiền cụ thể.

Tính bằng tay để có “đáp án chuẩn”:

| Vùng | Số giao dịch | Tổng sản phẩm | Tổng thành tiền |
|---|---:|---:|---:|
| `north` | 3 | 4 + 3 + 2 = **9** | 4×12 + 3×30 + 2×12 = **162** |
| `south` | 2 | 2 + 1 = **3** | 2×30 + 1×12 = **72** |
| **Toàn bộ** | **5** | **12** | **234** |

Trong bài này, `.psv` chỉ là cách gọi **pipe-separated values đơn giản**; đây không phải chuẩn CSV đa năng và **không xử lý được một giá trị có chứa dấu `|` không được escape**. Ở dữ liệu thực tế, định dạng có thể là CSV có quy tắc quote, TSV, JSON, JSON Lines hoặc dữ liệu database: phải chọn parser đúng với định dạng thật.

## 3. Chuẩn bị dữ liệu mẫu một cách an toàn

Để làm thử, tạo một thư mục **mới, riêng biệt** trong nơi có quyền ghi. Xác nhận `data-processing-lab` chưa tồn tại để không ghi đè dữ liệu cũ:

~~~sh
(
    if [ -e './data-processing-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './data-processing-lab' || exit 1
    cd './data-processing-lab' || exit 1

    cat > './sales.psv' <<'DATA'
region|product|quantity|unit_price
north|pen|4|12
south|book|2|30
north|book|3|30
south|pen|1|12
north|pen|2|12
DATA

    printf 'Created %s\n' "$PWD/sales.psv"
)
~~~

Khối `(...)` là một **subshell**: khi xong, CWD của terminal cha không đổi. File `sales.psv` vẫn nằm trong thư mục `data-processing-lab`, nên các lệnh tiếp theo có thể chạy bằng cách:

~~~sh
cd './data-processing-lab'
~~~

Hãy chỉ chạy `cd` nếu thư mục đã được tạo thành công. **Đừng xóa hoặc ghi đè thư mục trùng tên** chỉ để làm theo ví dụ. Trong các đoạn dưới, giả định bạn đang ở thư mục lab chứa `sales.psv`, trừ khi có ghi rõ khác.

Để kiểm tra file mẫu trước khi xử lý:

~~~sh
cat './sales.psv'
~~~

Nếu kết quả không khớp sáu dòng mẫu, hãy dừng và xác định đúng workspace thay vì xử lý nhầm file thật. Nếu đang ở PowerShell, dùng các bước tạo dữ liệu riêng tại phần lab PowerShell; không dán cú pháp heredoc POSIX vào PowerShell.

## 4. Sắp xếp dòng văn bản với `sort`

### 4.1. Sắp xếp theo thứ tự chữ

~~~sh
printf '%s\n' pear apple orange apple | LC_ALL=C sort
~~~

Kết quả:

~~~text
apple
apple
orange
pear
~~~

`sort` nhận các dòng từ stdin, sắp xếp và ghi ra stdout. Mặc định, nó **không xóa bản sao trùng**; hai dòng `apple` vẫn còn.

### 4.2. Đảo thứ tự và loại trùng

~~~sh
printf '%s\n' pear apple orange apple | LC_ALL=C sort -r
printf '%s\n' pear apple orange apple | LC_ALL=C sort -u
~~~

Lệnh đầu cho:

~~~text
pear
orange
apple
apple
~~~

Lệnh thứ hai cho:

~~~text
apple
orange
pear
~~~

Các tùy chọn thường gặp:

| Tùy chọn | Tác dụng | Lưu ý |
|---|---|---|
| `-r` | Đảo chiều so sánh. | Chữ Z–A hoặc số lớn–nhỏ tùy khóa so sánh. |
| `-u` | Chỉ giữ bản ghi duy nhất theo so sánh hiện hành. | Nếu dùng khóa `-k`, “trùng” có thể theo khóa, không phải trùng toàn dòng. |
| `-n` | So sánh theo giá trị số. | Khác so sánh từ điển. |
| `-t CHAR` | Chọn dấu phân cách trường. | Dùng delimiter đúng với dữ liệu. |
| `-k START[,END]` | Chọn trường/vùng ký tự làm khóa. | Nên xác định **điểm kết thúc** để tránh khóa kéo dài tới cuối dòng. |
| `-c` | Kiểm tra đầu vào đã được sắp xếp chưa. | Có thể báo lỗi và trả nonzero nếu sai thứ tự. |
| `-m` | Hợp nhất các đầu vào **đã sắp xếp**. | Không thay thế thao tác sort khi đầu vào chưa có thứ tự. |

Không cần sửa file để xem kết quả: lệnh `sort './sales.psv'` chỉ **in** các dòng đã sắp xếp. Muốn lưu, cần thêm chuyển hướng stdout ra một file đích được kiểm tra trước.

### 4.3. Mặc định là thứ tự văn bản, không phải thứ tự số

~~~sh
printf '%s\n' 2 10 3 -5 | LC_ALL=C sort
~~~

Kết quả theo ký tự:

~~~text
-5
10
2
3
~~~

Muốn sắp số:

~~~sh
printf '%s\n' 2 10 3 -5 | LC_ALL=C sort -n
~~~

Kết quả:

~~~text
-5
2
3
10
~~~

Một cột chứa **số nhưng lưu dưới dạng chuỗi** là trường hợp điển hình cần `-n`. Nhưng với số thập phân, cách ghi dấu chấm/phẩy và locale có thể ảnh hưởng cách phân tích; hãy định nghĩa format đầu vào rõ ràng.

## 5. Sắp xếp theo trường và theo số

### 5.1. Bỏ dòng header trước khi sort dữ liệu

Trong `sales.psv`, dòng đầu chứa tên cột, không phải giao dịch. Nếu đưa toàn bộ file vào sort, header sẽ bị sắp cùng dữ liệu.

Trong ví dụ chỉ có một header, có thể dùng:

~~~sh
awk 'NR > 1' './sales.psv' | LC_ALL=C sort
~~~

`NR` trong `awk` là **số thứ tự bản ghi** đã đọc; `NR > 1` bỏ dòng đầu. Trên dữ liệu thực, cần kiểm tra có nhiều header, dòng trống hoặc comment hay không trước khi chỉ bỏ bản ghi đầu.

### 5.2. Chọn cột bằng `-t` và `-k`

~~~sh
awk 'NR > 1' './sales.psv' |
    LC_ALL=C sort -t '|' -k 1,1 -k 2,2
~~~

Kết quả:

~~~text
north|book|3|30
north|pen|2|12
north|pen|4|12
south|book|2|30
south|pen|1|12
~~~

Ý nghĩa:

- `-t '|'`: xem ký tự `|` là dấu phân cách trường.
- `-k 1,1`: khóa chính chỉ là **trường 1** (region).
- `-k 2,2`: khóa phụ là **trường 2** (product).
- Nếu cả hai khóa bằng nhau, bản ghi có thể được phân xử theo những tiêu chí so sánh khác của implementation; đừng suy “giữ nguyên thứ tự gốc” khi chưa dùng đúng chế độ stable và xác định yêu cầu.

### 5.3. Sắp theo cột số: chú ý điểm kết thúc khóa

~~~sh
awk 'NR > 1' './sales.psv' |
    LC_ALL=C sort -t '|' -k 3,3n
~~~

Kết quả theo `quantity` tăng dần:

~~~text
south|pen|1|12
north|pen|2|12
south|book|2|30
north|book|3|30
north|pen|4|12
~~~

Ở đây `3,3n` là **trường thứ ba, chỉ đến hết trường thứ ba, so sánh số**. Cách ghi `-k 3` không giống `-k 3,3`: khóa có thể kéo dài từ trường 3 đến hết dòng. Một số kết quả cùng quantity có thể đổi thứ tự tùy kiểu so sánh phụ; nếu thứ tự phụ quan trọng, hãy khai báo khóa phụ tường minh.

Ví dụ muốn giảm theo số lượng, rồi tăng theo vùng:

~~~sh
awk 'NR > 1' './sales.psv' |
    LC_ALL=C sort -t '|' -k 3,3nr -k 1,1
~~~

Ở ví dụ này, `n` là so sánh số, `r` đảo chiều **khóa số**, còn khóa `-k 1,1` không có `r` nên tăng theo chữ. Một số hệ thống có tùy chọn mở rộng ngoài POSIX; khi cần portable, dùng tính năng được môi trường triển khai hỗ trợ và kiểm tra đầu ra thực tế.

### 5.4. Locale ảnh hưởng so sánh chuỗi và số

Kết quả sort có thể thay đổi theo `LC_COLLATE` và `LC_ALL` của process, nhất là với chữ có dấu, chữ hoa/thường và định dạng số.

~~~sh
LC_ALL=C sort './names.txt'
~~~

`LC_ALL=C` **chỉ áp dụng cho lần gọi `sort` đó**, không tự thay đổi environment toàn bộ terminal. Dùng locale cố định là cách giúp một pipeline CI có kết quả **có thể lặp lại**, nhưng thứ tự kiểu C không nhất thiết là thứ tự chữ tiếng Việt tự nhiên.

**Lưu ý:** với dữ liệu tiếng Việt cần sắp theo ngôn ngữ, chọn locale/phương pháp collation thích hợp thay vì ép `C` như quy tắc chung. Với phân tích dữ liệu máy, nên ghi lại locale đầu vào và quy ước phân cách thập phân.

## 6. `uniq`: loại trùng và đếm tần suất của dòng kề nhau

`uniq` so sánh các dòng **liên tiếp**. Nó không tự sắp xếp và không bảo đảm phát hiện những bản sao giống nhau nằm xa nhau.

~~~sh
printf '%s\n' apple pear apple | uniq
~~~

Kết quả:

~~~text
apple
pear
apple
~~~

Hai dòng `apple` không ở cạnh nhau, nên vẫn được in cả hai. Muốn loại trùng trên toàn danh sách:

~~~sh
printf '%s\n' apple pear apple | LC_ALL=C sort | uniq
~~~

Kết quả:

~~~text
apple
pear
~~~

### 6.1. Đếm từng giá trị với `uniq -c`

~~~sh
printf '%s\n' apple pear apple apple orange pear |
    LC_ALL=C sort |
    uniq -c
~~~

Kết quả về mặt giá trị:

~~~text
      3 apple
      1 orange
      2 pear
~~~

`uniq -c` thường căn số đếm bằng khoảng trắng đầu dòng; nếu cần parse kết quả, đừng phụ thuộc số lượng spaces chính xác trong output người đọc. Khi cần dữ liệu bảng có cấu trúc, dùng `awk` hoặc định dạng xuất tự định nghĩa.

### 6.2. Tần suất cao nhất: cần một bước sort số

~~~sh
printf '%s\n' apple pear apple apple orange pear |
    LC_ALL=C sort |
    uniq -c |
    LC_ALL=C sort -nr
~~~

Về bản chất, dòng `3 apple` đứng trước `2 pear` và `1 orange`. Thứ tự xử lý:

1. `sort` đưa các bản sao đứng cạnh nhau.
2. `uniq -c` đếm từng nhóm kề nhau.
3. `sort -nr` xếp dòng kết quả theo số đếm giảm dần.

Không nhầm `uniq` với `sort -u`: hai cách đều có thể cho tập dòng duy nhất, nhưng `uniq` chỉ biết dòng kề nhau, còn `sort -u` sắp và loại trùng theo **khóa so sánh**.

### 6.3. Đếm số lần xuất hiện của một trường

Trong file mẫu, muốn đếm **số giao dịch** theo region:

~~~sh
awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
    LC_ALL=C sort |
    uniq -c
~~~

Kết quả:

~~~text
      3 north
      2 south
~~~

`awk -F '|'` tách mỗi dòng theo dấu `|`; `$1` là trường region. Đây là một phép **đếm bản ghi**, khác với **tổng quantity**. Trong dữ liệu mẫu, vùng north có **3 giao dịch** nhưng **9 sản phẩm**.

## 7. `awk`: tính tổng và thống kê trên bản ghi

`awk` có thể đọc dòng, tách trường, thực hiện phép tính và in kết quả. Với file mẫu:

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    rows++
    total_qty += $3
    total_amount += $3 * $4
}
END {
    printf "rows=%d\n", rows
    printf "quantity=%.0f\n", total_qty
    printf "amount=%.0f\n", total_amount
}' './sales.psv'
~~~

Kết quả:

~~~text
rows=5
quantity=12
amount=234
~~~

### 7.1. Cấu trúc chương trình `awk`

| Thành phần | Ý nghĩa |
|---|---|
| `-F '|'` | Chọn ký tự `|` làm dấu tách trường (input field separator). |
| `NR` | Số bản ghi đã đọc trên toàn bộ input hiện tại. |
| `NF` | Số trường mà `awk` xác định trong bản ghi hiện tại. |
| `$1`, `$3`, `$4` | Lần lượt là region, quantity, unit_price trên dữ liệu mẫu. |
| `NR == 1 { next }` | Bỏ header và chuyển sang dòng tiếp theo. |
| `rows++` | Tăng số giao dịch một đơn vị. |
| `total_qty += $3` | Cộng lượng hàng trên các giao dịch. |
| `total_amount += $3 * $4` | Cộng thành tiền của mỗi giao dịch. |
| `END { ... }` | Chạy sau khi đọc input để in kết quả tổng hợp. |

`awk` thường tự chuyển giá trị trường sang số khi dùng toán tử số học. **Không xem đây là kiểm tra hợp lệ:** chuỗi không hợp lệ có thể bị đổi thành số theo cách khiến kết quả sai nhưng không báo lỗi. Với dữ liệu thật, cần xác thực schema và kiểu trước khi tính.

### 7.2. Trung bình, nhỏ nhất và lớn nhất

Ví dụ trung bình quantity trên mỗi giao dịch:

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    n++
    sum += $3
}
END {
    if (n > 0)
        printf "average=%.2f\n", sum / n
    else
        print "no data"
}' './sales.psv'
~~~

Kết quả:

~~~text
average=2.40
~~~

Trung bình này là **12 sản phẩm / 5 giao dịch**, không phải trung bình unit_price và cũng không phải giá trung bình có trọng số.

Muốn tìm min/max quantity, nên khởi tạo bằng **bản ghi dữ liệu đầu tiên**, không mặc định min bằng 0 (vì dữ liệu có thể toàn số dương hoặc toàn số âm):

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
!have {
    minimum = $3
    maximum = $3
    have = 1
    next
}
{
    if ($3 < minimum) minimum = $3
    if ($3 > maximum) maximum = $3
}
END {
    if (have) printf "min=%.0f max=%.0f\n", minimum, maximum
    else print "no data"
}' './sales.psv'
~~~

Kết quả:

~~~text
min=1 max=4
~~~

### 7.3. Phân biệt tổng, số lượng và số nhóm

Trong thống kê thực tế, cần đặt tên chỉ số rõ:

- **Row count**: số giao dịch, `5`.
- **Quantity sum**: tổng số sản phẩm, `12`.
- **Distinct regions**: số vùng khác nhau, `2`.
- **Revenue-like amount** trong dữ liệu mẫu: tổng `quantity × unit_price`, bằng `234`.

Những phép tính này đo **khác nhau**; không gọi tất cả là “count”. Khi report, nêu định nghĩa dữ liệu, phạm vi thời gian và quy tắc xử lý giá trị thiếu.

## 8. Gộp theo khóa (*group by*) bằng mảng kết hợp trong `awk`

### 8.1. Đếm và tính tổng theo region

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    region = $1
    rows[region]++
    quantity[region] += $3
    amount[region] += $3 * $4
}
END {
    for (region in rows) {
        printf "%s|%d|%.0f|%.0f\n",
            region, rows[region], quantity[region], amount[region]
    }
}' './sales.psv' |
    LC_ALL=C sort -t '|' -k 1,1
~~~

Kết quả:

~~~text
north|3|9|162
south|2|3|72
~~~

`rows[region]`, `quantity[region]` và `amount[region]` là các **mảng kết hợp** của `awk`, được lập chỉ mục bằng tên vùng. Mỗi lần đọc giao dịch, các chỉ số cùng vùng được cập nhật.

**Vì sao còn có `sort` ở cuối?** Thứ tự duyệt mảng bằng `for (region in rows)` **không được bảo đảm** theo alphabet hay thứ tự xuất hiện. Nếu đầu ra được dùng trong tài liệu/CI, sắp theo khóa một cách tường minh giúp kết quả nhất quán.

### 8.2. Tổng hợp theo cặp region–product

Một khóa tổng hợp có thể gồm hai trường. Với dữ liệu mẫu không chứa ký tự phân tách trong tên trường, có thể tạo khóa phụ:

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{
    key = $1 SUBSEP $2
    quantity[key] += $3
}
END {
    for (key in quantity) {
        split(key, fields, SUBSEP)
        printf "%s|%s|%.0f\n", fields[1], fields[2], quantity[key]
    }
}' './sales.psv' |
    LC_ALL=C sort -t '|' -k 1,1 -k 2,2
~~~

Kết quả:

~~~text
north|book|3
north|pen|6
south|book|2
south|pen|1
~~~

`SUBSEP` là ký tự phân cách chỉ số mảng nhiều phần theo quy tắc của `awk`. Cách dùng này phù hợp với trường giá trị đơn giản, nhưng nếu dữ liệu có thể chứa separator nội bộ thì cần lựa chọn cấu trúc khóa hoặc parser thích hợp, không tự ghép chuỗi bằng một ký tự dễ đụng.

### 8.3. Đếm số nhóm duy nhất

~~~sh
LC_ALL=C awk -F '|' '
NR == 1 { next }
{ seen[$1] = 1 }
END {
    for (key in seen) groups++
    printf "regions=%d\n", groups
}' './sales.psv'
~~~

Kết quả:

~~~text
regions=2
~~~

Đếm distinct cần lưu các khóa đã thấy hoặc một cơ chế tương đương. Với dữ liệu có số khóa rất lớn, mảng `awk` có thể tiêu tốn đáng kể bộ nhớ; có thể cân nhắc `sort -u` hoặc hệ thống xử lý dữ liệu phù hợp.

### 8.4. Cảnh báo về tiền và số rất lớn

Trong ví dụ, quantity và unit_price là số nguyên nhỏ, nên phép `$3 * $4` dễ minh họa. Với tiền tệ thật, số thập phân có thể gặp sai số biểu diễn hoặc quy tắc làm tròn. Nếu cần độ chính xác tài chính, hãy dùng **số nguyên ở đơn vị nhỏ nhất** khi phù hợp (ví dụ xu), decimal arithmetic hoặc công cụ nghiệp vụ có quy tắc làm tròn rõ ràng. Đừng dùng ví dụ `awk` để mặc định xử lý mọi bài toán tiền chính xác tuyệt đối.

## 9. “Gộp” theo chiều dọc, theo vị trí và theo khóa khác nhau

### 9.1. `cat`: nối nội dung các nguồn theo chiều dọc

~~~sh
cat './part-a.txt' './part-b.txt'
~~~

`cat` đưa nội dung file A rồi file B ra stdout, **không tự loại trùng**, không ghép cột và không kiểm tra schema. Nếu hai file cùng có header, kết quả có **hai dòng header**.

Ví dụ hai file đều có một dòng header giống nhau; có thể giữ header từ file đầu:

~~~sh
awk 'FNR == 1 && NR != 1 { next } { print }' \
    './part-a.psv' './part-b.psv'
~~~

`FNR` là chỉ số bản ghi **trong file hiện tại**, được đặt lại khi sang file mới; `NR` tiếp tục đếm tổng bản ghi qua các file. Mẫu này chỉ hợp lệ khi các file cùng schema/header; cần kiểm tra file trước, đặc biệt nếu có file rỗng, comment hoặc file khác cột.

### 9.2. `paste`: ghép theo vị trí dòng

Giả sử `regions.txt` chứa:

~~~text
north
south
~~~

và `managers.txt` chứa:

~~~text
Linh
Minh
~~~

Lệnh:

~~~sh
paste -d '|' './regions.txt' './managers.txt'
~~~

sẽ cho:

~~~text
north|Linh
south|Minh
~~~

`paste` ghép **dòng thứ nhất với dòng thứ nhất**, **dòng thứ hai với dòng thứ hai**; nó **không tìm khóa chung**. Nếu một file mất một dòng hoặc hai nguồn bị sắp theo thứ tự khác, kết quả có thể gán nhầm người quản lý mà vẫn không báo lỗi.

Nếu chỉ có một nguồn và muốn ghép nhiều dòng thành các trường trên một dòng, một số dạng `paste` hỗ trợ chế độ `-s` (serial); hãy kiểm tra ý nghĩa khi số dòng không chia hết thành cặp hoặc delimiter cần escape.

### 9.3. `join`: ghép hai bảng theo khóa

Khác `paste`, `join` dùng **giá trị của một trường khóa** để kết hợp các dòng từ hai file.

Ví dụ file A (không có header):

~~~text
north|Northern area
south|Southern area
~~~

và file B:

~~~text
north|3|9|162
south|2|3|72
~~~

Hai file đã được sort theo trường đầu. Khi chúng nằm trong cùng thư mục:

~~~sh
LC_ALL=C join -t '|' -1 1 -2 1 './regions.sorted.psv' './totals.sorted.psv'
~~~

kết quả:

~~~text
north|Northern area|3|9|162
south|Southern area|2|3|72
~~~

Tùy chọn `-1 1` và `-2 1` chọn trường khóa thứ nhất của file 1 và file 2. `join` in khóa chung rồi các trường còn lại theo quy tắc của chương trình.

**Điều kiện quan trọng:** hai nguồn phải **được sắp theo khóa join**, dùng quy tắc so sánh tương thích (thường cố định `LC_ALL=C` nếu dữ liệu máy thích hợp). Chỉ vì từng file “đã từng được sort” không đủ: nó phải được sort **đúng cột đang dùng làm khóa**.

### 9.4. Khóa trùng nhiều lần sẽ tạo nhiều kết hợp

Nếu vùng `north` xuất hiện hai dòng ở file A và ba dòng ở file B, một phép join theo khóa có thể tạo **sáu cặp khớp** cho vùng đó. Đây không phải bug của shell mà là ngữ nghĩa nhiều–nhiều.

Trước khi join để lập báo cáo, xác định khóa mong muốn là **unique** ở bên nào. Nếu cần một hàng trên mỗi region, hãy **aggregate theo region trước** rồi mới join metadata vùng.

### 9.5. `comm`: so sánh hai danh sách đã sort

Với hai file, mỗi file là danh sách tên vùng đã sort:

~~~text
regions-a.txt:    north, south
regions-b.txt:    east, north
~~~

`comm` có thể chia thành dòng chỉ thuộc A, chỉ thuộc B và có ở cả hai; các cột thường được phân tách bởi tab. Để in **chỉ những dòng chung**:

~~~sh
LC_ALL=C comm -12 './regions-a.sorted.txt' './regions-b.sorted.txt'
~~~

Kết quả dự kiến với nội dung ví dụ:

~~~text
north
~~~

Hai đầu vào phải đã được sort theo cùng quy tắc. `comm -12` không phải phép join trả về các cột khác, mà là phép so sánh **hai danh sách dòng**.

## 10. Gộp các file đã sắp xếp với `sort -m`

Nếu hai file thật sự **đã được sort theo cùng khóa, cùng locale và cùng quy ước**, `sort -m` có thể merge hai luồng đã sắp mà không cần sort lại toàn bộ theo cách thông thường.

~~~sh
LC_ALL=C sort -m './batch-a.sorted.txt' './batch-b.sorted.txt'
~~~

Điều kiện tiền đề quan trọng hơn sự ngắn gọn của lệnh:

1. Cả hai file phải được sort đúng theo **cùng tiêu chí**.
2. Định dạng trường, dấu phân cách, xử lý giá trị rỗng và locale phải tương thích.
3. Merge chỉ tạo một **luồng đã sắp chung**, không tự group-by hay loại trùng, trừ khi có thêm quy tắc phù hợp.

Nếu không chắc file đã được sort, hãy **kiểm tra** bằng `sort -c` với các tùy chọn khóa tương ứng hoặc sort lại trong một bước đã xác định. Nếu mục tiêu là gộp báo cáo theo khóa rồi cộng số lượng, `sort -m` một mình **không** tạo tổng số lượng.

## 11. Kiểm tra dữ liệu trước khi sắp xếp và thống kê

Các ví dụ đơn giản thường giả định mọi dòng đã đúng định dạng. Ở công việc thực tế, **lỗi dữ liệu đầu vào** nguy hiểm hơn lỗi cú pháp vì kết quả có thể trông hợp lý nhưng sai.

### 11.1. Kiểm tra schema

Đối với mẫu `sales.psv`, mỗi giao dịch phải có đúng bốn trường, region/product không rỗng và quantity/unit_price là các chữ số ASCII không âm. Có thể dùng một bước kiểm tra **chỉ đọc**:

~~~sh
if LC_ALL=C awk -F '|' '
    NR == 1 {
        if ($0 != "region|product|quantity|unit_price") exit 2
        next
    }
    NF != 4 || $1 == "" || $2 == "" ||
    $3 !~ /^[0-9]+$/ || $4 !~ /^[0-9]+$/ {
        exit 2
    }
    END {
        if (NR < 2) exit 2
    }
' './sales.psv'
then
    printf '%s\n' 'Input schema: valid'
else
    printf '%s\n' 'ERROR: invalid sales data' >&2
fi
~~~

Với dữ liệu mẫu, lệnh in:

~~~text
Input schema: valid
~~~

Đây là **schema validation tối thiểu**, chưa xác thực range số, độ dài khóa, dấu xuống dòng trong trường, giới hạn bộ nhớ hoặc việc dữ liệu thật có mang nghĩa nghiệp vụ hợp lệ. Bước `awk` trên cũng cố ý trả lỗi theo trạng thái thay vì in nguyên dòng dữ liệu nhạy cảm.

**Chú ý:** Khi chạy đoạn `if` trực tiếp trong terminal, lỗi không tự khiến cả phiên shell thoát. Trong script pipeline cần quyết định khi invalid thì **ngừng công việc tiếp theo** bằng mã thoát rõ ràng.

### 11.2. Không dùng `awk -F ','` làm CSV parser tổng quát

CSV có thể chứa trường được quote với dấu phẩy, dấu nháy kép đã escape hoặc newline:

~~~csv
name,city,count
"Lan, Nguyen","Ho Chi Minh City",2
~~~

`awk -F ','` sẽ cắt sai trường `"Lan, Nguyen"`. Vì thế:

- Với bảng thật sự là **CSV**: dùng CSV parser của ứng dụng hoặc công cụ hỗ trợ chuẩn CSV, ví dụ `Import-Csv` trong PowerShell nếu format tương thích.
- Với TSV đơn giản: dùng separator tab khi chắc chắn dữ liệu không chứa tab ở giữa một trường chưa escape.
- Với JSON/JSON Lines: dùng JSON parser thay vì chia chuỗi bằng dấu phân cách ngẫu nhiên.

Không đánh đồng việc file có phần mở rộng `.csv` hoặc `.tsv` với việc dữ liệu được sinh đúng chuẩn; kiểm tra nguồn tạo dữ liệu và schema.

### 11.3. Rỗng, trùng và bản ghi lỗi

Quyết định trước cách xử lý:

1. **Dòng trống:** bỏ hay báo lỗi?
2. **Thiếu cột:** loại bỏ, bổ sung giá trị mặc định hay dừng?
3. **Số rỗng:** là 0 hay là dữ liệu thiếu?
4. **Giao dịch trùng:** là sự kiện lặp hợp lệ hay bản sao cần loại?
5. **Khóa không tìm thấy khi join:** bỏ, báo lỗi hay giữ dòng với trường rỗng?

Ví dụ: `sort -u` trên toàn giao dịch sẽ xóa **các dòng giống hệt**. Nhưng hai giao dịch độc lập có cùng region, product, quantity và unit_price vẫn có thể là **hai sự kiện thật**. Không loại trùng dữ liệu nghiệp vụ nếu không có định nghĩa khóa trùng rõ ràng.

## 12. Pipeline: thứ tự thao tác và kiểm tra lỗi

### 12.1. Các thứ tự khác nhau cho các câu hỏi khác nhau

Muốn đếm region:

~~~sh
awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
    LC_ALL=C sort |
    uniq -c
~~~

Muốn tổng quantity theo region:

~~~sh
LC_ALL=C awk -F '|' '
NR > 1 { quantity[$1] += $3 }
END {
    for (region in quantity)
        printf "%s|%.0f\n", region, quantity[region]
}' './sales.psv' |
    LC_ALL=C sort
~~~

Kết quả thứ nhất là `north: 3 giao dịch` và `south: 2 giao dịch`. Kết quả thứ hai là `north: 9 sản phẩm` và `south: 3 sản phẩm`.

Hai pipeline đều đúng về mặt cú pháp, nhưng giải quyết **hai bài toán khác nhau**. Hãy xác định rõ **đơn vị đếm** trước khi chọn lệnh.

### 12.2. Pipe chuyển stdout sang stdin, không tự cộng các kết quả

`A | B` đưa **stdout của A** vào **stdin của B**. Nó không tự cộng, tự group hoặc đồng bộ lại thứ tự bản ghi. Những phép biến đổi vẫn do `A` và `B` thực hiện theo nghĩa của chúng.

Ví dụ `cat file1 file2 | sort` là nối và sắp dòng; `join file1 file2` là ghép theo khóa. Cả hai có thể tạo bảng có nhiều dòng, nhưng mục đích và rủi ro khác hẳn.

### 12.3. Mã thoát của pipeline: một lỗi dễ bị che khuất

Trong POSIX sh, mã thoát của một pipeline thông thường là mã của **lệnh cuối**, không nhất thiết phản ánh thất bại ở lệnh đầu.

~~~sh
awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
    LC_ALL=C sort |
    uniq -c
~~~

Nếu `awk` không đọc được file, các lệnh sau có thể vẫn chạy với input rỗng rồi kết thúc thành công. Không kết luận cả pipeline thành công chỉ dựa vào mã thoát của `uniq`.

Một số shell như Bash có `set -o pipefail` để thay đổi việc tổng hợp mã thoát của pipeline; **POSIX `sh` không yêu cầu hỗ trợ `pipefail`**. Khi cần tính đúng tuyệt đối trong script portable, có thể chia pipeline thành các bước có kiểm tra mã thoát và output trung gian được quản lý an toàn.

### 12.4. Không ghi đè file đầu vào bằng redirection tùy tiện

**Sai và nguy hiểm:**

~~~sh
# Không thực hành:
# sort './sales.psv' > './sales.psv'
~~~

Trong nhiều shell, `>` mở file đích để ghi/cắt ngắn **trước** khi `sort` bắt đầu đọc, làm mất dữ liệu gốc.

Thay vì vậy, lưu kết quả vào **file khác** trong workspace, kiểm tra nó và chỉ dùng thao tác thay thế file theo quy trình có khả năng khôi phục. Nếu chỉ muốn xem, giữ stdout ở terminal, không thêm `>`.

### 12.5. Dùng locale nhất quán xuyên pipeline

Nếu `sort` và `join` dùng quy tắc collation khác nhau, join có thể trả kết quả thiếu hoặc sai. Khi xử lý dữ liệu máy với khóa ASCII, có thể cố định `LC_ALL=C` cho **các lệnh liên quan**, không chỉ một lệnh:

~~~sh
LC_ALL=C sort -t '|' -k 1,1 './input.psv'
~~~

Khi xử lý chuỗi tiếng Việt, một locale hoặc thư viện so sánh phù hợp với ngôn ngữ có thể cần thiết. **Tính xác định** và **thứ tự ngôn ngữ mong muốn** là hai mục tiêu cần nêu rõ.

## 13. PowerShell: dữ liệu là đối tượng, không chỉ là dòng text

Trong PowerShell, pipeline của các cmdlet thường chuyển **đối tượng**. Khi nhập CSV, bạn có thể truy cập trường qua thuộc tính thay vì tách chuỗi bằng số cột.

### 13.1. Đọc dữ liệu mẫu với `Import-Csv`

Giả sử thư mục hiện tại có `sales.psv` như phần 2:

~~~powershell
$rows = Import-Csv -LiteralPath './sales.psv' -Delimiter '|'
$rows | Select-Object -First 2
~~~

Kết quả chứa hai object với các thuộc tính `region`, `product`, `quantity` và `unit_price`. Đầu ra có thể hiển thị dưới dạng bảng hoặc danh sách tùy host.

**Điểm quan trọng:** `Import-Csv` mặc định tạo giá trị thuộc tính ở dạng **chuỗi**, kể cả dữ liệu có hình thức số. Vì vậy muốn sort theo số hay tính toán, phải chuyển kiểu/kiểm tra giá trị.

### 13.2. `Sort-Object`: sắp theo thuộc tính

~~~powershell
$rows | Sort-Object -Property region, product |
    Select-Object region, product, quantity
~~~

Tùy chọn `-Property` cho PowerShell biết thuộc tính nào được dùng để so sánh. Để sort `quantity` theo **số nguyên**, thay vì theo chuỗi:

~~~powershell
$rows |
    Sort-Object -Property { [int]$_.quantity } |
    Select-Object region, product, quantity
~~~

Ví dụ dữ liệu `quantity` có `2` và `10` sẽ thể hiện khác biệt: khi so sánh chuỗi, `10` có thể đứng trước `2`; khi chuyển thành số nguyên, `2` đứng trước `10`.

Nếu giá trị có thể rỗng hoặc không phải số, `[int]` có thể tạo lỗi hoặc kết quả không đúng kỳ vọng. Trước khi sort, hãy validate hoặc chuyển về kiểu dữ liệu có quy tắc lỗi rõ ràng.

### 13.3. `Group-Object`: đếm số bản ghi theo khóa

~~~powershell
$rows |
    Group-Object -Property region |
    Sort-Object Name |
    Select-Object Name, Count
~~~

Kết quả về giá trị:

~~~text
Name   Count
north  3
south  2
~~~

`Group-Object` gom những object có cùng `region` và cung cấp `Count` là **số object trong nhóm**, tương đương số giao dịch nếu mỗi object là một giao dịch. Nó **không tự tính tổng quantity**.

### 13.4. `Measure-Object`: tổng, trung bình, min/max

~~~powershell
$rows |
    ForEach-Object { [int]$_.quantity } |
    Measure-Object -Sum -Average -Minimum -Maximum
~~~

Các kết quả kỳ vọng:

| Chỉ số | Giá trị |
|---|---:|
| `Count` | 5 |
| `Sum` | 12 |
| `Average` | 2.4 |
| `Minimum` | 1 |
| `Maximum` | 4 |

Ở đây `ForEach-Object` biến mỗi object giao dịch thành **một số nguyên quantity** trước khi `Measure-Object` nhận dữ liệu. Phép tổng khác phép đếm object và khác số nhóm.

### 13.5. Group + tổng theo nhóm bằng object

~~~powershell
$groups = $rows | Group-Object -Property region

$summary = foreach ($group in $groups) {
    $qty = 0
    $amount = 0

    foreach ($item in $group.Group) {
        $q = [int]$item.quantity
        $price = [int]$item.unit_price
        $qty += $q
        $amount += $q * $price
    }

    [pscustomobject]@{
        Region = $group.Name
        Transactions = $group.Count
        Quantity = $qty
        Amount = $amount
    }
}

$summary | Sort-Object -Property Region
~~~

Giá trị kết quả:

~~~text
Region  Transactions  Quantity  Amount
north              3         9     162
south              2         3      72
~~~

`$summary` vẫn chứa **các đối tượng với thuộc tính có tên**, không phải những dòng đã căn cột bằng dấu cách. Có thể tiếp tục lọc, sort, xuất CSV hoặc truyền cho các cmdlet khác.

**Không** dùng `Format-Table` ở giữa pipeline nếu bước sau vẫn cần dữ liệu có cấu trúc: `Format-Table` tạo dữ liệu phục vụ việc hiển thị, không phải bảng CSV hay các object nghiệp vụ gốc.

### 13.6. `Sort-Object -Unique` không phải phép đếm tần suất

~~~powershell
$rows | Sort-Object -Property region -Unique |
    Select-Object region
~~~

Lệnh này cho các region duy nhất, nhưng mỗi dòng output đại diện một object được giữ lại; nó không nói có bao nhiêu giao dịch trong region. Khi cần **tần suất**, dùng `Group-Object` và xem `Count`. Khi cần **tổng quantity**, dùng phép tính trên các item của nhóm.

### 13.7. Export bảng kết quả

Khi đã có `$summary`, bạn có thể xuất ra CSV trong **đường dẫn được phép ghi**:

~~~powershell
# Chỉ chạy khi bạn chấp nhận ghi file đích:
# $summary | Sort-Object Region |
#     Export-Csv -LiteralPath './summary.csv' -NoTypeInformation
~~~

Trong các phiên bản PowerShell, encoding mặc định của CSV có thể khác. Nếu file sẽ được sử dụng ở chương trình khác, chọn `-Encoding` phù hợp với phiên bản PowerShell và yêu cầu của hệ thống nhận, sau đó đọc lại bằng parser CSV để kiểm tra.

## 14. So sánh mô hình pipeline POSIX/Bash và PowerShell

| Nhu cầu | POSIX sh + tiện ích văn bản | PowerShell |
|---|---|---|
| Đọc file dạng dòng | `cat file`, `awk`, `sort`. | `Get-Content` trả string theo dòng; `Import-Csv` tạo object theo cột. |
| Sắp theo chữ | `LC_ALL=C sort` (khi cần thứ tự cố định kiểu C). | `Sort-Object -Property Name`. |
| Sắp theo số | `sort -n` hoặc `sort -t '|' -k 3,3n`. | `Sort-Object { [int]$_.quantity }`. |
| Loại dòng trùng | `sort -u` hoặc `sort | uniq`. | `Sort-Object -Unique` hoặc xử lý object theo khóa. |
| Đếm tần suất | `sort | uniq -c`. | `Group-Object` rồi đọc `Count`. |
| Tổng hợp | `awk` với biến/mảng kết hợp. | `Group-Object` + tính toán, hoặc `Measure-Object`. |
| Nối nội dung file | `cat a b`. | `Get-Content a,b` khi muốn đọc chuỗi; chú ý encoding. |
| Ghép theo vị trí dòng | `paste`. | Dùng mảng/logic zip có kiểm tra kích thước, không dùng `-join` để giả lập join theo khóa. |
| Ghép theo khóa | `join` trên hai file đã sort. | Dùng lookup qua hashtable/object; tự xác định xử lý khóa thiếu/trùng. |
| Xuất bảng có cấu trúc | `awk` in định dạng rõ hoặc trình tạo CSV phù hợp. | `Export-Csv` trên object. |

### 14.1. Sắp văn bản và sắp object không cho thứ tự giống nhau mặc định

`sort` chịu tác động của locale Unix và cách so sánh khóa. `Sort-Object` trong PowerShell có cơ chế so sánh/culture riêng, có thể khác thứ tự byte kiểu `LC_ALL=C`. Nếu cần báo cáo **tái lập giữa nền tảng**, chọn và ghi rõ quy tắc chuẩn hóa, kiểu dữ liệu và collation, thay vì trông chờ hai công cụ cho cùng kết quả với Unicode.

### 14.2. Kiểu dữ liệu là trách nhiệm rõ ràng

Trong POSIX, `sort -n` đánh giá phần khóa theo số; còn `awk` có các toán tử số học và quy tắc chuyển kiểu. Trong PowerShell, dữ liệu import CSV ban đầu thường là chuỗi nên người viết phải chọn `[int]`, `[decimal]` hoặc kiểu khác phù hợp.

Đừng mặc định chuỗi `1,500`, `1.500` và `1500` mang cùng một số trong mọi locale/parser; cần chuẩn hóa định dạng và cách diễn giải **trước** khi so sánh/tính toán.

### 14.3. Ghép object theo khóa trong PowerShell

Nếu đã có `$summary` theo region, một lookup minh họa:

~~~powershell
$regionNames = @{
    north = 'Northern area'
    south = 'Southern area'
}

$enriched = foreach ($row in $summary) {
    if (-not $regionNames.ContainsKey($row.Region)) {
        throw 'A region lookup key was missing'
    }

    [pscustomobject]@{
        Region = $row.Region
        RegionName = $regionNames[$row.Region]
        Transactions = $row.Transactions
        Quantity = $row.Quantity
        Amount = $row.Amount
    }
}

$enriched | Sort-Object Region
~~~

Đây là ví dụ **ghép theo khóa qua hashtable**, không phải `-join` của PowerShell. Toán tử `-join` trong PowerShell **nối các phần tử thành chuỗi**, không phải phép relational join của dữ liệu bảng. Khi ghép dữ liệu lớn, cần công cụ hỗ trợ join/tập dữ liệu phù hợp, không tự coi hashtable mẫu là giải pháp tối ưu cho mọi trường hợp.

**Cảnh báo:** Tên khóa trong hashtable PowerShell thông thường có thể so sánh không phân biệt hoa/thường, trong khi khóa text của `LC_ALL=C sort` có thể phân biệt. Điều này cần được xác định trong yêu cầu nghiệp vụ nếu dữ liệu có cả `north` và `North`.

## 15. Kết quả đúng còn phụ thuộc môi trường và kích thước dữ liệu

### 15.1. Đầu vào lớn: sort có thể dùng đĩa, group có thể dùng bộ nhớ

- `sort` trên hệ thống Unix thường có thể dùng file tạm và cơ chế external sorting để xử lý dữ liệu lớn; cần lưu ý dung lượng đĩa tạm, quyền truy cập, dung lượng tối đa và dữ liệu nhạy cảm.
- `awk` group-by bằng mảng giữ thông tin từng khóa đã thấy; rất nhiều khóa duy nhất có thể làm tăng bộ nhớ.
- `Import-Csv | Group-Object` trong PowerShell cũng có thể tiêu thụ bộ nhớ đáng kể vì cần gom các object.
- Nếu dữ liệu quá lớn hoặc cần join/group-by nhiều bảng phức tạp, cân nhắc database, công cụ dữ liệu cột, hệ thống streaming hoặc thư viện chuyên dụng thay vì ép một pipeline shell giữ mọi nhóm trong RAM.

Không lấy một pipeline chạy tốt với năm dòng làm bằng chứng nó phù hợp với hàng trăm triệu dòng. Với dữ liệu nhạy cảm, kiểm tra cả **vị trí lưu file tạm, quyền truy cập và thời gian lưu**.

### 15.2. Dòng, byte và encoding

Các công cụ văn bản có thể gặp vấn đề khi:

- File có CRLF và ký tự `\r` còn dính ở trường cuối.
- Dữ liệu có NUL hoặc ký tự nhị phân, không phải text theo dòng thông thường.
- File không có newline kết thúc và công cụ có quy tắc xử lý khác nhau.
- Encoding của file là UTF-8, UTF-16 hoặc một bảng mã khác, nhưng shell/parser giả định khác.
- Khóa chứa dấu tiếng Việt và cần so sánh theo quy tắc ngôn ngữ.

Hãy xác nhận dữ liệu đầu vào ở đúng định dạng. Không tự thay `\r`, trim whitespace hoặc chuyển encoding hàng loạt trước khi biết đó là **dữ liệu** hay **ký tự điều khiển** có thể được phép xuất hiện trong trường.

### 15.3. Tên file không phải là các dòng dữ liệu tùy ý

Trên Unix, tên file có thể chứa newline. Nếu bạn dùng các công cụ dòng để xử lý **danh sách tên file** mà không có encoding/record separator phù hợp, một file có newline trong tên có thể trông thành hai bản ghi. Với danh sách file tùy ý, cần quy tắc NUL-delimited và những công cụ hỗ trợ tương ứng, lưu ý một số tùy chọn như `sort -z` là đặc điểm của các implementation (không phải tùy chọn POSIX phổ quát).

Trong bài này, các file ví dụ chứa **dữ liệu giao dịch theo dòng**, không phải danh sách tên file không đáng tin.

### 15.4. Không ghi log dữ liệu nhạy cảm để gỡ lỗi nhóm/sort

Trong dữ liệu thật, các trường có thể chứa token, tên người, mã định danh hoặc thông tin nghiệp vụ mật. Đừng gỡ lỗi bằng cách `cat` nguyên tập dữ liệu ra log CI hoặc in toàn bộ object. Thay vào đó, dùng tập dữ liệu giả hoặc đã giảm nhạy cảm và log **mã lỗi, số bản ghi, schema hợp lệ/không hợp lệ** nếu chính sách cho phép.

### 15.5. Quy tắc thống kê cần được mô tả

Bên cạnh công cụ, một báo cáo đáng tin nên nêu:

1. Cột nào là khóa và so sánh có phân biệt chữ hoa/thường hay không.
2. Số liệu là tổng, trung bình đơn giản, trung bình có trọng số hay tần suất.
3. Dữ liệu thiếu/trùng được xử lý thế nào.
4. Giá trị tiền dùng đơn vị gì, quy tắc làm tròn và giới hạn precision.
5. Thứ tự output được xác định bằng khóa nào và locale nào.
6. Nếu một bước thất bại thì pipeline có dừng và báo lỗi không.

## 16. Những lỗi thường gặp và cách sửa

### 16.1. “`sort` xếp 10 trước 2”

Bạn đang sort **chuỗi**. Kiểm tra cột cần so sánh và dùng `-n` hoặc `-k trường,trườngn` theo đúng định dạng số; trên PowerShell, chuyển sang kiểu số khi dùng `Sort-Object`.

### 16.2. “`uniq` không xóa mọi dòng trùng”

`uniq` chỉ xử lý những dòng giống nhau nằm **liền kề**. Nếu cần xét toàn input, thường sort trước: `LC_ALL=C sort | uniq`. Nhưng cân nhắc liệu các bản ghi giống hệt là **giao dịch hợp lệ**, không nên tự xóa.

### 16.3. “Tần suất vùng đúng mà tổng hàng sai”

`uniq -c` đếm **số dòng trong nhóm**. Nó không cộng trường quantity. Dùng `awk` để tổng `$3` theo region hoặc tính tổng thuộc tính object trong PowerShell.

### 16.4. “`sort -k 3` cho kết quả khó hiểu”

`-k 3` có thể dùng khóa từ trường 3 **đến hết dòng**. Nếu muốn chỉ trường 3, xác định điểm cuối bằng `-k 3,3n` và kiểm tra dấu phân cách `-t`.

### 16.5. “`paste` làm lệch thông tin”

`paste` ghép các dòng theo **vị trí**. Nếu bảng cần khớp theo region/ID, phải join theo khóa và xác minh các khóa duy nhất/phù hợp.

### 16.6. “`join` bỏ nhiều bản ghi”

Kiểm tra hai file có được sort theo **đúng khóa** và **cùng locale** không, khóa có trùng và giá trị có thiếu/trailing whitespace không. `join` thông thường chỉ xuất những cặp khớp (inner join); muốn giữ dòng không khớp cần chọn tùy chọn/hình thức xuất phù hợp với công cụ và yêu cầu.

### 16.7. “PowerShell đã import CSV nhưng sort quantity không đúng”

`Import-Csv` thường để cột ở dạng string. Hãy validate và chuyển kiểu số trong biểu thức `Sort-Object` hoặc chuyển dữ liệu sang object có thuộc tính numeric.

### 16.8. “`Group-Object` cho 3 nhưng báo cáo yêu cầu 9”

`Count` của nhóm là **số object giao dịch**, không phải tổng `quantity`. Xác định chỉ số nghiệp vụ rồi dùng `Measure-Object` hoặc vòng tính tổng.

### 16.9. “Dữ liệu CSV có tên chứa dấu phẩy bị chia sai”

`awk -F ','` không phải parser CSV chuẩn. Dùng thư viện/parser CSV, nắm quy tắc quote/escape và kiểm tra hàng có newline trong trường.

### 16.10. “Output trên máy khác đổi thứ tự”

Locale, encoding, kiểu so sánh chữ/hoa và quy tắc tie-break có thể khác. Chốt khóa sort và collation; đừng giả định thứ tự vòng lặp mảng `awk` hoặc của nhóm PowerShell là ổn định nếu không sắp xếp.

### 16.11. “Báo cáo rỗng nhưng pipeline trả thành công”

Một bước đầu pipeline có thể lỗi trong khi bước cuối vẫn thành công với stdin rỗng. Kiểm tra status của từng bước quan trọng và xác thực kết quả có số dòng/schema dự kiến, thay vì chỉ xem status lệnh cuối.

### 16.12. “Dùng `sort input > input` làm file biến mất”

Chuyển hướng `>` có thể cắt ngắn file trước khi `sort` đọc. Không dùng trùng đường dẫn nguồn và đích; ghi ra file khác được kiểm tra và thay file theo quy trình an toàn nếu thực sự cần.

## 17. Lab POSIX sh/Bash: sort, group và join trong một workspace riêng

**Mục tiêu:** từ năm giao dịch, tạo một bảng tổng hợp theo region, kiểm tra số bản ghi, ghép thêm tên hiển thị của region và đối chiếu kết quả với bảng tính tay ở mục 2. Lab không cài phần mềm, không truy cập mạng và **không sửa dữ liệu gốc của bạn**.

**Chuẩn bị:** đứng tại một thư mục có quyền ghi; bảo đảm thư mục con `aggregation-practice` chưa tồn tại. Toàn bộ khối chạy trong subshell để giữ nguyên CWD và biến của terminal cha. Các file đầu ra được tạo **chỉ** trong thư mục lab mới.

### 17.1. Chạy nguyên khối

~~~sh
(
    if [ -e './aggregation-practice' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi
    mkdir './aggregation-practice' || exit 1
    cd './aggregation-practice' || exit 1

    cat > './sales.psv' <<'SALES'
region|product|quantity|unit_price
north|pen|4|12
south|book|2|30
north|book|3|30
south|pen|1|12
north|pen|2|12
SALES

    cat > './regions.psv' <<'REGIONS'
north|Northern area
south|Southern area
REGIONS

    if ! LC_ALL=C awk -F '|' '
        NR == 1 { next }
        {
            region = $1
            rows[region]++
            quantity[region] += $3
            amount[region] += $3 * $4
        }
        END {
            for (region in rows)
                printf "%s|%d|%.0f|%.0f\n",
                    region, rows[region], quantity[region], amount[region]
        }
    ' './sales.psv' > './totals.unsorted.psv'; then
        printf '%s\n' 'ERROR: aggregation failed' >&2
        exit 1
    fi

    if ! LC_ALL=C sort -t '|' -k 1,1 './totals.unsorted.psv' \
        > './totals.sorted.psv'; then
        printf '%s\n' 'ERROR: sort failed' >&2
        exit 1
    fi

    if ! LC_ALL=C sort -t '|' -k 1,1 './regions.psv' \
        > './regions.sorted.psv'; then
        printf '%s\n' 'ERROR: region sort failed' >&2
        exit 1
    fi

    printf '%s\n' '--- grouped ---'
    cat './totals.sorted.psv'

    printf '%s\n' '--- joined with region names ---'
    LC_ALL=C join -t '|' -1 1 -2 1 \
        './regions.sorted.psv' './totals.sorted.psv'

    printf '%s\n' '--- counts by region ---'
    awk -F '|' 'NR > 1 { print $1 }' './sales.psv' |
        LC_ALL=C sort |
        uniq -c
)
~~~

### 17.2. Kết quả dự kiến

~~~text
--- grouped ---
north|3|9|162
south|2|3|72
--- joined with region names ---
north|Northern area|3|9|162
south|Southern area|2|3|72
--- counts by region ---
      3 north
      2 south
~~~

Khoảng trắng trước số của `uniq -c` là định dạng trình bày; không cần trùng chính xác số spaces. Nếu số liệu khác, kiểm tra từng file, schema, thứ tự sort, cách tính và liệu bạn có chạy trong đúng workspace mới hay không.

### 17.3. Tự giải thích quy trình

1. `awk` tính `rows`, `quantity` và `amount` theo region.
2. Kết quả `awk` được ghi vào một file trung gian trong thư mục lab, giúp kiểm tra trạng thái trước khi chuyển bước.
3. `sort -t '|' -k 1,1` tạo hai file **được sắp theo chính khóa join**.
4. `join` kết hợp region với tên hiển thị và số liệu; không nhân số dòng vì mỗi vùng có một dòng ở cả hai bảng.
5. `uniq -c` cuối lab đếm số giao dịch, không phải tổng quantity.

### 17.4. Bài thực hành mở rộng

Thử lần lượt trên **bản sao trong lab**, không thay dữ liệu thật:

1. Thêm một giao dịch `south|pen|3|12` vào `sales.psv`. Dự đoán dòng south mới: **3 giao dịch**, **6 sản phẩm**, **108 thành tiền**.
2. Thêm một vùng `east` chỉ vào file `regions.psv`. Với phép join mặc định, dòng east có xuất hiện không? **Không**, vì không có khóa khớp trong tổng hợp.
3. Xóa bước sort khỏi file totals và đặt các vùng theo thứ tự không tương thích. Vì sao kết quả `join` không còn đáng tin?
4. Thay `awk` cộng quantity bằng `sort | uniq -c`. Kết quả nào sẽ mất? **Tổng quantity**; chỉ còn số giao dịch theo region.
5. Thử `sort -u` trên giao dịch trùng lặp. Khi nào việc xóa một dòng giống hệt có thể khiến số liệu nghiệp vụ **sai**?

**Lưu ý thực tế:** Những bước xử lý sau có thể tiếp tục đọc file đã tạo trong lab, nhưng đừng dùng ngay kết quả mẫu để ghi đè hệ thống sản xuất. Khi một báo cáo thật được xuất, cần validation schema và chính sách xử lý trùng/lỗi trước khi dùng dữ liệu.

## 18. Lab PowerShell: từ CSV object đến bảng tổng hợp

**Mục tiêu:** nhập cùng năm giao dịch từ file có dấu `|`, sắp theo thuộc tính, nhóm region và tính tổng mà không cần cắt chuỗi bằng số cột thủ công.

**Chuẩn bị:** đứng tại một thư mục có quyền ghi, chắc chắn chưa có thư mục `aggregation-pwsh-lab`. Toàn bộ ví dụ dùng dữ liệu giả và không thay đổi execution policy.

### 18.1. Chạy script block

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'aggregation-pwsh-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'Lab directory already exists; choose another workspace'
    }

    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
    $dataFile = Join-Path -Path $lab -ChildPath 'sales.psv'

    Set-Content -LiteralPath $dataFile -ErrorAction Stop -Value @(
        'region|product|quantity|unit_price',
        'north|pen|4|12',
        'south|book|2|30',
        'north|book|3|30',
        'south|pen|1|12',
        'north|pen|2|12'
    )

    $rows = @(Import-Csv -LiteralPath $dataFile -Delimiter '|')
    if ($rows.Count -ne 5) {
        throw 'Unexpected number of records in training data'
    }

    Write-Output '--- grouped ---'

    $summary = foreach ($group in ($rows | Group-Object -Property region)) {
        $quantity = 0
        $amount = 0

        foreach ($item in $group.Group) {
            $q = [int]$item.quantity
            $price = [int]$item.unit_price
            $quantity += $q
            $amount += $q * $price
        }

        [pscustomobject]@{
            Region = $group.Name
            Transactions = $group.Count
            Quantity = $quantity
            Amount = $amount
        }
    }

    $summary | Sort-Object Region | ForEach-Object {
        Write-Output ('{0}|{1}|{2}|{3}' -f
            $_.Region, $_.Transactions, $_.Quantity, $_.Amount)
    }

    Write-Output '--- numeric measure ---'
    $stats = $rows |
        ForEach-Object { [int]$_.quantity } |
        Measure-Object -Sum -Average -Minimum -Maximum

    Write-Output "count=$($stats.Count)"
    Write-Output "sum=$($stats.Sum)"
    Write-Output "min=$($stats.Minimum)"
    Write-Output "max=$($stats.Maximum)"
}
~~~

### 18.2. Kết quả dự kiến

~~~text
--- grouped ---
north|3|9|162
south|2|3|72
--- numeric measure ---
count=5
sum=12
min=1
max=4
~~~

**Phân tích:** `Import-Csv` dùng `-Delimiter '|'` để tạo object. `Group-Object` gom theo thuộc tính region, vòng lặp cộng giá trị số, `Sort-Object` đưa kết quả về thứ tự dự kiến. `Measure-Object` nhận **số đã chuyển kiểu**, không phải text hiển thị từ `Format-Table`.

File lab tồn tại để người học kiểm tra; không tự xóa file chưa kiểm tra. Nếu cần chia sẻ file giữa PowerShell 5.1 và 7+, chú ý encoding mặc định của `Set-Content`; các ký tự ASCII trong dữ liệu mẫu giúp tránh phụ thuộc phông/chữ có dấu.

### 18.3. Bài tự thay đổi

1. Sắp `$rows` theo `quantity` ở dạng string, rồi theo `[int]$_.quantity`. Thêm bản ghi có quantity 10 để thấy khác biệt.
2. Đổi `$group.Count` thành tổng `quantity`. Hai giá trị bằng nhau trong trường hợp nào?
3. Thêm region không có trong một bảng metadata minh họa. Nếu ghép bằng hashtable, nên **báo lỗi, bỏ qua hay để trống**? Hãy nêu quy tắc trước khi code.
4. Nếu một dòng có `quantity=unknown`, chuyển `[int]` sẽ thế nào? Hãy thử trên dữ liệu giả rồi bổ sung validation trước bước tổng hợp.
5. Nếu muốn xuất CSV, vì sao nên truyền trực tiếp `$summary` cho `Export-Csv` thay vì truyền output từ `Format-Table`?

## 19. Câu hỏi tự kiểm tra

1. `sort` khác `uniq` ở chức năng chính như thế nào?
2. Vì sao `uniq` có thể không xóa hai dòng `apple` nằm cách nhau bởi dòng `pear`?
3. Muốn đếm tần suất từng dòng trên toàn tập, pipeline nào thường được dùng?
4. Kết quả `LC_ALL=C sort` có nhất thiết là thứ tự tiếng Việt tự nhiên không?
5. Vì sao `sort` mặc định có thể đặt `10` trước `2`?
6. `-t '|' -k 3,3n` có ý nghĩa gì?
7. Vì sao `-k 3` không tương đương `-k 3,3`?
8. Nếu file có header, điều gì xảy ra khi sort toàn bộ mà không tách header?
9. Trong file mẫu, có bao nhiêu giao dịch, tổng quantity và tổng thành tiền?
10. Vùng `north` có bao nhiêu giao dịch và bao nhiêu sản phẩm?
11. `awk` dùng `NR`, `NF` và `$3` để biểu diễn những gì?
12. Tại sao kết quả duyệt mảng kết hợp của `awk` nên được sort nếu muốn đầu ra ổn định?
13. `cat`, `paste` và `join` khác nhau thế nào?
14. Vì sao không nên dùng `paste` để ghép bảng theo region khi hai file có thứ tự khác nhau?
15. Hai điều kiện quan trọng trước khi dùng `join` theo khóa là gì?
16. Phép join theo khóa trùng nhiều lần có thể tạo thêm số dòng ra sao?
17. `sort -m` có tự group-by và cộng quantity không?
18. `comm -12` thường dùng làm gì với hai file đã sort?
19. Tại sao `awk -F ','` không phải CSV parser tổng quát?
20. `Group-Object` và `Measure-Object -Sum` khác nhau ra sao?
21. Vì sao nên chuyển quantity sang số khi sort/tính từ kết quả `Import-Csv`?
22. Tại sao `Format-Table` không nên đứng giữa pipeline trước `Export-Csv`?
23. Vì sao `sort input > input` có thể làm mất dữ liệu?
24. Trong POSIX sh, mã thoát của pipeline thường phản ánh lệnh nào?
25. Khi dữ liệu rất lớn hoặc cần thống kê tiền chính xác, phải xem xét thêm yếu tố gì?

### 19.1. Đáp án gợi ý

1. `sort` sắp xếp bản ghi; `uniq` nhận diện/loại các bản ghi giống nhau **liền kề** và có thể đếm.
2. Vì `uniq` không tự sort, chỉ so sánh các dòng kề nhau.
3. `LC_ALL=C sort | uniq -c`, khi kiểu so sánh này phù hợp.
4. Không; locale C hướng đến thứ tự xác định kiểu C, không phải collation tiếng Việt.
5. Vì nó so sánh như chuỗi; để so sánh số cần `-n` hoặc khóa số phù hợp.
6. Dấu `|` phân cột, chỉ trường 3 làm khóa và so sánh trường đó theo số.
7. `-k 3` có thể lấy khóa từ trường 3 đến cuối dòng, còn `-k 3,3` chỉ lấy trường 3.
8. Header có thể bị đưa vào giữa dữ liệu, làm file kết quả không còn header ở dòng đầu.
9. **5 giao dịch**, **12 sản phẩm**, **234 thành tiền**.
10. **3 giao dịch**, **9 sản phẩm**.
11. `NR`: số bản ghi đã đọc; `NF`: số trường của bản ghi hiện tại; `$3`: giá trị trường thứ ba.
12. Thứ tự `for (key in array)` không được bảo đảm; sort giúp kết quả nhất quán.
13. `cat` nối văn bản theo chiều dọc; `paste` ghép theo số thứ tự dòng; `join` ghép theo giá trị khóa.
14. Các dòng cùng vị trí có thể thuộc hai region khác nhau và tạo kết quả gán nhầm.
15. Đúng trường khóa, hai đầu vào đã sắp theo khóa với quy tắc so sánh tương thích; cần thêm xem khóa trùng/thiếu theo nghiệp vụ.
16. Một khóa có nhiều dòng ở cả hai nguồn có thể tạo nhiều cặp kết hợp, ví dụ 2 × 3 = 6.
17. Không. Nó chỉ hợp nhất các input đã được sort, không tự tạo tổng.
18. Lấy các dòng xuất hiện **ở cả hai** danh sách đã sắp.
19. CSV có thể chứa dấu phẩy và newline bên trong trường được quote; tách đơn thuần bằng dấu phẩy sẽ sai.
20. `Group-Object` gom object và cho số phần tử theo nhóm; `Measure-Object -Sum` cộng các giá trị số đã chọn.
21. `Import-Csv` thường tạo property dạng string; so sánh chuỗi và so sánh số khác nhau.
22. `Format-Table` chuyển sang đối tượng phục vụ hiển thị, làm mất cấu trúc dữ liệu nghiệp vụ cần xuất.
23. Shell có thể mở/cắt ngắn file đích trước khi `sort` bắt đầu đọc chính file đó.
24. Thường là lệnh cuối; lỗi của bước trước có thể bị che.
25. Bộ nhớ/đĩa tạm, tốc độ, schema, độ chính xác thập phân, làm tròn, quyền dữ liệu, encoding, locale và khả năng báo lỗi.

## 20. Checklist trước khi vận hành pipeline dữ liệu

| Câu hỏi | Hành động nên làm |
|---|---|
| **Mỗi dòng là gì?** | Xác định bản ghi, header, comment, dòng trống và số trường. |
| **Định dạng có thực sự đơn giản?** | CSV phức tạp dùng parser CSV; JSON/YAML dùng parser tương ứng. |
| **Khóa và kiểu dữ liệu đã rõ?** | Xác định trường làm khóa, kiểu số, dấu phân cách, trường được phép rỗng. |
| **Thứ tự cần theo chữ hay số?** | Chọn `sort -n` / `-k` hoặc chuyển kiểu PowerShell. |
| **Locale có ảnh hưởng không?** | Ghi rõ collation và quy tắc số; dùng `LC_ALL=C` khi thích hợp với dữ liệu máy. |
| **Trùng là dòng giống hay khóa giống?** | Không xóa giao dịch hợp lệ bằng `sort -u` theo phỏng đoán. |
| **Đang đếm dòng hay cộng trường?** | `uniq -c` / `Group-Object.Count` là tần suất; `awk` / `Measure-Object` là phép tính giá trị. |
| **Ghép bằng vị trí hay bằng khóa?** | Dùng `paste` cho dòng đồng vị trí, `join` / lookup cho khóa. |
| **Khóa join có duy nhất không?** | Kiểm tra trường hợp thiếu/trùng để tránh nhân bản hoặc mất bản ghi. |
| **Đầu vào join đã được sort?** | Sort theo đúng khóa và locale tương thích. |
| **Mã thoát pipeline có đáng tin?** | Kiểm tra từng bước quan trọng; lưu ý POSIX pipeline mặc định báo status lệnh cuối. |
| **Đã kiểm tra kích thước/nguồn lực?** | Tính đến memory, file tạm, disk space và thời gian với dữ liệu lớn. |
| **Có dữ liệu bí mật hoặc cá nhân?** | Không dump log toàn bộ; dùng dữ liệu giả, giới hạn quyền/retention. |
| **Có ghi đè file không?** | Không dùng cùng đường dẫn cho đầu vào và `>`; kiểm tra file đích, dùng bước lưu an toàn. |
| **Kết quả đã được đối soát?** | So tổng số giao dịch, tổng quantity, tổng amount và vài nhóm mẫu với phép tính độc lập. |

## 21. Tổng kết

**Sắp xếp** là đặt bản ghi theo một quy tắc so sánh, **gộp** có thể là nối các dòng, ghép cột cùng vị trí hoặc ghép bảng theo khóa, còn **thống kê** tạo ra tổng, trung bình, min/max hoặc tần suất. Trên POSIX sh/Bash, bộ công cụ `sort`, `uniq`, `cat`, `paste`, `join` và `awk` giải quyết các tác vụ này bằng **luồng văn bản**; trên PowerShell, `Import-Csv` và các cmdlet `*-Object` cho phép giữ **thuộc tính có cấu trúc** xuyên pipeline.

Để kết quả đáng tin, đừng chỉ nhìn output “có vẻ đúng”: hãy kiểm tra **schema → kiểu dữ liệu → khóa → locale → quy tắc trùng → mã thoát → kết quả đối soát**. Đây là nền tảng để viết script xử lý dữ liệu bằng Bash/PowerShell có thể kiểm tra, lặp lại và vận hành an toàn.
