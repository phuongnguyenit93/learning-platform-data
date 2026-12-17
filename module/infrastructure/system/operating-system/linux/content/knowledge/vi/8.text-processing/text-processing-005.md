# Trích xuất trường và tính toán đơn giản bằng awk

Một tệp văn bản có thể chứa nhiều cột nhưng báo cáo chỉ cần tên dịch vụ, số yêu cầu và tỉ lệ lỗi. Dùng grep giúp chọn dòng, còn `awk` kết hợp việc chọn bản ghi, truy cập trường và tính toán ngay trong một chương trình ngắn. Điều quan trọng là xác định đúng cách chia trường và ý nghĩa của từng cột trước khi cộng hay chia.

Bài thuộc chương Xử lý văn bản, thực hành bằng **Bash và awk trên Ubuntu**. Các ví dụ dùng phần ngôn ngữ phổ biến, không yêu cầu tính năng riêng của GNU awk trừ khi được nói rõ. `awk` trên một máy Ubuntu có thể được cung cấp bởi mawk, gawk hoặc implementation khác; không mặc định tên lệnh awk luôn là gawk.

Dữ liệu bài học được tạo trong thư mục tạm riêng, không đọc thông tin nhạy cảm hay sửa cấu hình hệ thống. Người học sẽ trích xuất trường, lọc theo giá trị, tính tổng/trung bình, nhóm theo khóa và kiểm tra dữ liệu trước khi tạo báo cáo.

## 1. Mô hình bản ghi – trường – điều kiện – hành động

Awk thường đọc đầu vào theo từng dòng. Trong mô hình mặc định, mỗi dòng là một **bản ghi**; bên trong nó được chia thành các **trường**.

```text
Dòng đầu vào
    -> chia trường
    -> thử các điều kiện của chương trình
    -> chạy hành động phù hợp
    -> đọc bản ghi tiếp theo
    -> thực hiện phần tổng kết khi hết đầu vào
```

Cấu trúc một quy tắc:

```text
dieu_kien { hanh_dong }
```

Ví dụ ngắn:

```bash
printf '%s\n' 'web 120' 'api 80' |
  awk '$2 >= 100 { print $1 }'
```

Kết quả là `web`: trường thứ hai của dòng đó đạt ngưỡng, nên hành động in trường thứ nhất được thực hiện.

Các thành phần cơ bản:

| Cú pháp hoặc biến | Ý nghĩa trong bài |
| --- | --- |
| `$0` | Toàn bộ bản ghi hiện tại |
| `$1`, `$2`, ... | Trường thứ nhất, thứ hai, ... |
| `NF` | Số trường của bản ghi hiện tại |
| `$NF` | Trường cuối cùng |
| `NR` | Số bản ghi đã đọc trên toàn bộ đầu vào |
| `FNR` | Số bản ghi đã đọc trong tệp hiện tại |
| `FS` | Quy tắc phân trường đầu vào |
| `OFS` | Dấu phân cách giữa các đối số của print |
| `ORS` | Dấu kết thúc bản ghi đầu ra của print |

`NF` là một số, còn `$NF` là giá trị của trường mang chỉ số đó. Đây là khác biệt thường cần nhớ khi đọc lệnh awk có nhiều ký hiệu `$`.

Cấu trúc chương trình và các trường cơ bản được mô tả trong [hướng dẫn awk POSIX](https://www.man7.org/linux/man-pages/man1/awk.1p.html). Bài giả định giữ ranh giới bản ghi mặc định theo newline; không thay `RS` để xử lý dữ liệu nhiều dòng.

## 2. Chuẩn bị dữ liệu với đơn vị và phạm vi rõ

Tạo thư mục mới:

```bash
lab_awk_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_awk_dir"
```

Chỉ tiếp tục khi lệnh thành công. Giữ biến `lab_awk_dir` trong cùng phiên Bash.

Tạo tệp:

```bash
cat > "$lab_awk_dir/batches.txt" <<'LAB_DATA'
service requests errors total_ms
web 120 3 6000
api 80 4 6400
worker 50 0 2500
web 30 1 1800
api 20 0 1400
LAB_DATA
```

Ý nghĩa dữ liệu mô phỏng:

- Dòng đầu là header, không phải dữ liệu số.
- Mỗi dòng sau là một lô yêu cầu **độc lập, không chồng lấn** của dịch vụ.
- `requests`: số yêu cầu trong lô, là số nguyên dương.
- `errors`: số yêu cầu lỗi trong lô, là số nguyên không âm và không vượt `requests`.
- `total_ms`: tổng thời gian xử lý của các yêu cầu trong lô, đơn vị millisecond, là số nguyên không âm.
- Tên dịch vụ không có khoảng trắng; mỗi lô có đúng bốn trường.

Cùng tên web hoặc api xuất hiện nhiều lần vì chúng có nhiều lô độc lập, không phải bản ghi trùng cần tự loại. `total_ms` là tổng thời gian của các yêu cầu, không phải một giá trị trung bình và cũng không phải độ dài thời gian quan sát để tính throughput.

Dữ kiện đối chiếu:

| Dịch vụ/lô | Yêu cầu | Lỗi | Tổng thời gian, ms |
| --- | ---: | ---: | ---: |
| web, lô 1 | 120 | 3 | 6000 |
| api, lô 1 | 80 | 4 | 6400 |
| worker | 50 | 0 | 2500 |
| web, lô 2 | 30 | 1 | 1800 |
| api, lô 2 | 20 | 0 | 1400 |
| Tổng năm lô | 300 | 8 | 18100 |

Những con số là dữ liệu lab, không đại diện một phép đo hiệu năng Ubuntu thực. Ta có đủ đơn vị và giả định để tính toán mà không cần đọc thêm log hệ thống.

## 3. Trích trường và giữ chương trình trong quote

In tên dịch vụ, gồm cả tên cột ở dòng header:

```bash
awk '{ print $1 }' "$lab_awk_dir/batches.txt"
```

Bỏ dòng đầu, chỉ in trường 1 và 3:

```bash
awk 'NR > 1 { print $1, $3 }' "$lab_awk_dir/batches.txt"
```

Kết quả:

```text
web 3
api 4
worker 0
web 1
api 0
```

Nháy đơn quanh chương trình giữ `$1` và `$3` để **awk** diễn giải. Nếu dùng nháy kép không xử lý đúng, Bash có thể mở rộng `$1` theo đối số của shell trước khi awk nhìn thấy chương trình.

Bên trong awk:

- `$1` là trường thứ nhất của bản ghi, không phải biến shell.
- `total`, `count` hay `limit` là biến awk và không có dấu `$` khi tham chiếu giá trị.
- `$limit` có nghĩa trường có chỉ số là giá trị của biến limit, không có nghĩa giá trị của biến limit.

In số bản ghi và số trường để quan sát:

```bash
awk '{ print "record=" NR, "NF=" NF, "last=" $NF }' \
  "$lab_awk_dir/batches.txt"
```

Tệp có sáu bản ghi, gồm một header và năm lô; mỗi dòng có NF bằng 4. `$NF` của dòng dữ liệu là total_ms, còn của header là tên cột `total_ms`.

Tham chiếu một trường không có thường tạo chuỗi rỗng thay vì báo lỗi ngay. Vì thế chỉ đọc được `$4` chưa chứng minh bản ghi có đúng cấu trúc; dùng NF khi cần xác minh số cột.

## 4. Phân trường mặc định và -F

### Khoảng trắng mặc định là một trường hợp đặc biệt

Với cấu hình FS mặc định, những dãy khoảng trắng được dùng làm ranh giới trường; nhiều dấu cách liền nhau không tạo nhiều trường rỗng.

```bash
printf '  web   120\t3  6000  \n' |
  awk '{ print NF, $1, $2, $3, $4 }'
```

Kết quả có NF là 4 và bốn giá trị web, 120, 3, 6000. Tab giữa các mục cũng được nhận như khoảng phân cách trong ví dụ này.

Vì vậy awk thích hợp để đọc nhiều bảng văn bản có cột căn bằng số dấu cách khác nhau. Nó không tự biết tên có dấu cách là “một trường”: tên `Ubuntu Server` sẽ thành hai trường nếu dữ liệu không có quy tắc khác.

Các quy tắc mặc định và sự khác biệt với dấu phân cách đơn được trình bày trong [GNU awk: Default Field Splitting](https://www.gnu.org/software/gawk/manual/html_node/Default-Field-Splitting.html).

### Dấu phân cách rõ bằng -F

Tạo một tệp ba cột đơn giản dùng dấu phẩy:

```bash
printf '%s\n' 'service,requests,errors' 'web,120,3' 'api,80,4' \
  > "$lab_awk_dir/simple.csv"

awk -F ',' 'NR > 1 { print $1, $3 }' "$lab_awk_dir/simple.csv"
```

`-F ','` chọn dấu phẩy làm ranh giới đầu vào. Dữ liệu này **không có quote, dấu phẩy bên trong giá trị hay newline nhúng**, nên cách tách đơn giản là đủ.

Với dấu phân cách đơn như phẩy, hai dấu phẩy liên tiếp tạo trường rỗng:

```bash
printf '%s\n' 'node-a,,ready' |
  awk -F ',' '{ print "NF=" NF, "field2=<" $2 ">" }'
```

Kết quả có NF là 3 và trường 2 rỗng. Đó là khác biệt với dãy khoảng trắng của chế độ mặc định.

**`awk -F ','` không phải parser CSV tổng quát.** Một hàng như `"Ubuntu, Server",120,3` có dấu phẩy trong chuỗi quote sẽ cần công cụ hiểu quy tắc CSV. Tương tự, không chia JSON theo dấu hai chấm rồi xem là đã đọc được cấu trúc JSON.

FS cũng có thể là regex để nhận nhiều dạng phân cách, nhưng phải chọn theo định dạng đã biết. Dùng một regex rộng như `[ ,:]+` có thể làm mất ý nghĩa trường rỗng và dữ liệu có dấu cách, nên không tự áp cho mọi tệp quản trị.

## 5. Chọn bản ghi bằng điều kiện

Tên dịch vụ chính xác:

```bash
awk 'NR > 1 && $1 == "api" { print $0 }' \
  "$lab_awk_dir/batches.txt"
```

Chọn hai lô api. So sánh `$1 == "api"` khác tìm chuỗi api ở bất kỳ vị trí nào của toàn dòng.

Lọc theo số:

```bash
awk 'NR > 1 && $3 > 0 { print $1, $2, $3 }' \
  "$lab_awk_dir/batches.txt"
```

Các lô có lỗi là web 120/3, api 80/4 và web 30/1. Worker và lô api cuối có 0 lỗi nên bị bỏ.

Trong các ví dụ đầu, dữ liệu đã được cung cấp theo đúng cấu trúc và số. Khi dùng đầu vào khác cần kiểm tra hợp lệ trước, không tin rằng mọi chuỗi ở trường 3 đều là số lỗi.

### So khớp regex với một trường

```bash
awk 'NR > 1 && $1 ~ /^w/ { print $1, $2 }' \
  "$lab_awk_dir/batches.txt"
```

`~` kiểm tra regex, nên web và worker đều khớp. `!~` là không khớp. Regex awk dùng họ ERE, không cần một tùy chọn `-E` như grep.

`$1 == "web"` kiểm tra đúng giá trị, còn `$1 ~ /web/` cũng có thể nhận một tên dài hơn chứa web. Chọn phép so sánh theo yêu cầu, đừng dùng regex cho mọi trường hợp chuỗi chính xác.

### Phép gán khác phép so sánh

`==` là so sánh, `=` là gán. Viết `$1 = "api"` trong vị trí điều kiện có thể thay giá trị trường và làm điều kiện đúng do chuỗi kết quả khác rỗng. Nó không phải cách chọn các dòng api.

Thay một trường trong bộ nhớ awk có thể làm `$0` được dựng lại theo OFS. Điều đó không tự ghi sửa tệp nguồn, nhưng có thể thay nội dung đầu ra không mong muốn.

## 6. next, điều kiện mặc định và thứ tự quy tắc

Một cách tổ chức thường dùng là xử lý header rồi bỏ qua nó:

```bash
awk '
    NR == 1 { next }
    $3 > 0 { print $1, $3 }
' "$lab_awk_dir/batches.txt"
```

`next` bỏ các quy tắc còn lại cho bản ghi hiện tại và chuyển sang đọc bản ghi tiếp theo. Nó không dừng toàn bộ chương trình; đó là khác biệt với `exit`.

Hai dạng rút gọn cần đọc được:

```bash
awk '{ print $1 }' "$lab_awk_dir/batches.txt"
awk 'NR > 1 && $3 > 0' "$lab_awk_dir/batches.txt"
```

- Không có điều kiện: hành động áp dụng cho mọi bản ghi.
- Không có hành động: điều kiện đúng thì awk mặc định in toàn bộ bản ghi.

Một bản ghi có thể khớp nhiều quy tắc; awk thực hiện chúng theo thứ tự trong chương trình. Đây không phải danh sách if/else tự động chỉ chạy một nhánh.

Ví dụ:

```bash
awk '
    NR == 1 { next }
    $1 == "web" { print "WEB:", $0 }
    $3 > 0     { print "HAS_ERRORS:", $0 }
' "$lab_awk_dir/batches.txt"
```

Mỗi lô web có lỗi được in hai lần với hai nhãn. Nếu chỉ muốn một hành động, thiết kế `if/else` hoặc dùng next tại chỗ có mục đích; không xóa quy tắc thứ hai mà chưa hiểu yêu cầu.

Với một tệp có comment hoặc dòng rỗng, có thể thêm quy tắc bỏ qua rõ. Trong bộ mẫu này chỉ có một header và không có dòng rỗng, nên không cần suy đoán thêm một cấu trúc đầu vào.

## 7. BEGIN và END: khởi tạo, xử lý từng dòng, tổng kết

```bash
awk '
    BEGIN { print "service errors" }
    NR > 1 { print $1, $3 }
    END { print "records_read", NR }
' "$lab_awk_dir/batches.txt"
```

`BEGIN` chạy trước khi đọc dữ liệu. Quy tắc giữa chạy theo bản ghi phù hợp. `END` tổng kết sau khi dữ liệu đã được xử lý, trừ các tình huống lỗi cần được diễn giải theo công cụ.

Ở ví dụ này, `records_read` là 6 vì NR gồm header. Không dùng NR như số lô đã lọc nếu đã bỏ một số dòng; tạo bộ đếm riêng cho những dòng thực sự được tính.

Tính tổng số yêu cầu:

```bash
awk '
    NR == 1 { next }
    {
        requests += $2
        batches++
    }
    END {
        print "batches", batches + 0
        print "requests", requests + 0
    }
' "$lab_awk_dir/batches.txt"
```

Kết quả là 5 lô và 300 yêu cầu. Biến mới có giá trị số ban đầu dùng được như 0 trong phép toán, nên `requests += $2` thực hiện cộng dồn mà không cần khai báo kiểu.

`+ 0` khi in giúp biểu diễn số 0 rõ nếu không có dòng được tính thay vì gặp một biến chưa khởi tạo theo ngữ cảnh chuỗi. Dù vậy, một báo cáo tổng bằng 0 chưa tự cho biết nguồn rỗng hợp lệ hay tất cả dòng đã bị loại; thiết kế thông báo theo yêu cầu.

Các giai đoạn BEGIN/END được mô tả trong [GNU awk: Startup and Cleanup Actions](https://www.gnu.org/software/gawk/manual/html_node/Using-BEGIN_002fEND.html). Giữ chúng tách khỏi phần xử lý dòng giúp người đọc nhìn thấy thời điểm mỗi phép tính xảy ra.

## 8. Print, OFS và phép nối chuỗi

Dấu phẩy giữa các biểu thức của `print` chèn OFS; mặc định là một dấu cách:

```bash
awk 'NR > 1 { print $1, $2, $3 }' "$lab_awk_dir/batches.txt"
```

Đổi đầu ra sang TSV đơn giản:

```bash
awk 'BEGIN { OFS = "\t" }
     NR > 1 { print $1, $2, $3 }' "$lab_awk_dir/batches.txt"
```

Đổi đầu ra sang dữ liệu phân cách bằng phẩy cho trường **không có phẩy/quote/newline** của bộ mẫu:

```bash
awk 'BEGIN { OFS = "," }
     NR > 1 { print $1, $2, $3 }' "$lab_awk_dir/batches.txt"
```

FS và OFS làm hai việc khác nhau. Đặt OFS không làm thay cách đọc đầu vào; dùng `-F` hoặc FS cho việc phân trường.

Hai biểu thức đứng cạnh nhau trong awk được nối thành chuỗi:

```bash
awk 'NR == 2 { print $1 $2; print $1, $2 }' \
  "$lab_awk_dir/batches.txt"
```

Lần lượt in `web120` và `web 120`. Đây là lý do thiếu dấu phẩy giữa các trường có thể tạo đầu ra dính liền nhưng chương trình vẫn hợp lệ.

`print $0` giữ bản ghi như đã đọc nếu chương trình chưa thay trường hoặc dựng lại bản ghi. `print $1, $2, $3, $4` chủ động tái định dạng theo OFS; hai cách có thể khác khoảng trắng dù giữ cùng giá trị các cột.

Đừng dùng đầu ra bảng căn lề như một định dạng trao đổi cho mọi tên tùy ý. Trong bài, tên dịch vụ giới hạn không có khoảng trắng hay dấu phân cách cần escape; với dữ liệu rộng hơn phải chọn quy tắc biểu diễn phù hợp.

## 9. Printf và tính toán từng lô

Tính thời gian trung bình cho từng lô bằng `total_ms / requests`:

```bash
LC_ALL=C awk '
    NR == 1 { next }
    {
        printf "%s requests=%d avg_ms=%.2f\n", $1, $2, $4 / $2
    }
' "$lab_awk_dir/batches.txt"
```

Kết quả:

```text
web requests=120 avg_ms=50.00
api requests=80 avg_ms=80.00
worker requests=50 avg_ms=50.00
web requests=30 avg_ms=60.00
api requests=20 avg_ms=70.00
```

`%.2f` hiển thị hai chữ số sau dấu thập phân. `LC_ALL=C` chỉ áp cho lệnh này, giúp ví dụ dùng dấu chấm và dữ liệu ASCII theo môi trường ổn định; nó không đổi locale toàn phiên.

Tính thêm phần trăm lỗi:

```bash
LC_ALL=C awk '
    NR == 1 { next }
    {
        printf "%s error_pct=%.2f%%\n", $1, 100 * $3 / $2
    }
' "$lab_awk_dir/batches.txt"
```

Các phần trăm theo lô là 2.50%, 5.00%, 0.00%, 3.33%, 0.00%. `%%` trong chuỗi format in một dấu `%` literal.

`printf` không tự thêm newline; cần `\n` trong format. OFS và ORS không tự chèn vào đầu ra printf. Các quy tắc được giải thích trong [GNU awk: Using printf Statements](https://www.gnu.org/software/gawk/manual/html_node/Printf.html).

Giữ format cố định và dữ liệu ở đối số riêng. Không viết `printf $1` cho dữ liệu tùy ý: dấu `%` trong trường có thể bị hiểu như chỉ thị format thay vì text cần in.

Các ví dụ chia đều dựa trên giả định requests dương. Với dữ liệu tổng quát, luôn kiểm tra mẫu số trước khi chia để tránh lỗi hoặc kết quả vô nghĩa.

## 10. Tổng, trung bình và đơn vị

Tính toàn bộ năm lô:

```bash
LC_ALL=C awk '
    NR == 1 { next }
    {
        batches++
        requests += $2
        errors += $3
        total_ms += $4
    }
    END {
        if (requests > 0) {
            printf "batches=%d requests=%d errors=%d total_ms=%.0f\n", \
                batches, requests, errors, total_ms
            printf "avg_ms=%.2f error_pct=%.2f%%\n", \
                total_ms / requests, 100 * errors / requests
        } else {
            print "Khong co tong requests duong de tinh trung binh"
        }
    }
' "$lab_awk_dir/batches.txt"
```

Giá trị mong đợi:

```text
batches=5 requests=300 errors=8 total_ms=18100
avg_ms=60.33 error_pct=2.67%
```

Cách suy ra:

- Trung bình mỗi yêu cầu = 18100 ms / 300 yêu cầu ≈ 60.33 ms/yêu cầu.
- Tỉ lệ lỗi = 8 / 300 × 100% ≈ 2.67%.

Không lấy trung bình đơn giản của các trung bình theo lô nếu lô có số yêu cầu khác nhau. Trung bình của 50, 80, 50, 60, 70 là 62 ms, nhưng nó cho mỗi lô cùng một trọng số; đó không phải trung bình mỗi yêu cầu của toàn bộ dữ liệu.

Tương tự, không cộng các phần trăm lỗi hoặc lấy trung bình không trọng số rồi gọi đó là tỉ lệ lỗi chung. Cộng tử số và mẫu số trên các lô độc lập rồi mới chia.

Vì `total_ms` là tổng thời gian xử lý các yêu cầu, không lấy 300 chia cho 18.1 giây rồi báo đó là thông lượng thực. Thiếu dữ liệu về khoảng thời gian quan sát và khả năng các yêu cầu chạy đồng thời để suy ra đại lượng đó.

Awk phổ biến dùng số thực cho phép toán; việc in hai chữ số chỉ định dạng đầu ra, không bảo đảm mọi phép tính là thập phân chính xác vô hạn. Các số đếm nhỏ của bài phù hợp; với số nguyên cực lớn hoặc yêu cầu tính thập phân tuyệt đối, cần công cụ/chế độ số thích hợp.

## 11. Nhóm theo tên bằng mảng kết hợp

Biến mảng có thể dùng tên dịch vụ làm khóa:

```bash
LC_ALL=C awk '
    NR == 1 { next }
    {
        requests[$1] += $2
        errors[$1] += $3
        total_ms[$1] += $4
        batches[$1]++
    }
    END {
        for (service in requests) {
            printf "%s %d %d %d %.2f\n", \
                service, batches[service], requests[service], \
                errors[service], total_ms[service] / requests[service]
        }
    }
' "$lab_awk_dir/batches.txt"
```

Mỗi dòng đầu ra có: tên, số lô, tổng yêu cầu, tổng lỗi, thời gian trung bình mỗi yêu cầu.

Tập kết quả cần có, không yêu cầu đúng thứ tự in:

| Dịch vụ | Số lô | Yêu cầu | Lỗi | Trung bình, ms/yêu cầu |
| --- | ---: | ---: | ---: | ---: |
| api | 2 | 100 | 4 | 78.00 |
| web | 2 | 150 | 4 | 52.00 |
| worker | 1 | 50 | 0 | 50.00 |

Cú pháp `requests[$1]` truy cập phần tử mảng khóa theo trường thứ nhất. Nó không yêu cầu các dòng cùng dịch vụ phải đứng liền nhau, khác cách `uniq` gom các dòng trùng kề nhau.

Thứ tự vòng `for (service in requests)` không được dùng như một cam kết sắp xếp. Nếu cần đầu ra ổn định, đưa phần thân dữ liệu qua `LC_ALL=C sort` hoặc chủ động quản lý thứ tự. Không mặc định kết quả xuất hiện theo lần gặp đầu hoặc theo alphabet chỉ vì một lần chạy tình cờ như vậy.

Một cách dễ đọc để sắp theo tên là dùng pipeline ngoài awk, giữ đầu ra không có header trong bước đó. Khi tạo pipeline cho báo cáo thật, kiểm tra trạng thái từng bước theo yêu cầu để lỗi awk không bị trạng thái sort che mất.

Mảng giúp cộng theo khóa nhưng dùng bộ nhớ theo số khóa khác nhau. Một cây log rất lớn với mỗi ID duy nhất sẽ có yêu cầu tài nguyên khác bộ mẫu chỉ có ba dịch vụ.

## 12. Truyền biến từ Bash bằng -v

Muốn ngưỡng là một tham số của lệnh:

```bash
lab_min_requests=60
awk -v min_requests="$lab_min_requests" '
    NR > 1 && $2 >= min_requests { print $1, $2 }
' "$lab_awk_dir/batches.txt"
```

Kết quả là web 120 và api 80. Biến Bash được quote khi truyền, còn biến awk `min_requests` được dùng không có dấu `$`.

Tìm đúng một tên:

```bash
lab_service='api'
awk -v wanted="$lab_service" '
    NR > 1 && $1 == wanted { print $0 }
' "$lab_awk_dir/batches.txt"
```

Đây là so sánh giá trị, không đưa tên dịch vụ vào mã awk bằng cách nối chuỗi chương trình. Các giá trị được chọn trong bài là tên/ngưỡng đơn giản đã biết hợp lệ.

`-v` gán trước khi BEGIN chạy. Nếu viết phép gán ở vị trí khác giữa các đối số tệp, thời điểm áp dụng có thể khác; dùng `-v` cho tham số cần ngay từ đầu giúp rõ ý định. Cách truyền này được mô tả trong [GNU awk: Using Shell Variables](https://www.gnu.org/software/gawk/manual/html_node/Using-Shell-Variables.html).

`-v` có xử lý các escape theo quy tắc awk, nên không mô tả nó là cơ chế giữ mọi chuỗi byte tùy ý nguyên vẹn. Với dữ liệu chứa backslash hoặc nội dung đặc biệt cần giữ literal, có thể thiết kế qua môi trường `ENVIRON` hoặc nguồn dữ liệu phù hợp thay vì ghép vào mã.

Ngoài ra, `wanted` là dữ liệu literal khi dùng `==`, nhưng trở thành một mẫu regex động khi viết `$1 ~ wanted`. Truyền qua biến không tự quyết định loại so khớp; toán tử trong chương trình quyết định điều đó.

## 13. Chuỗi thành số: tiện nhưng cần kiểm tra

Trong ngữ cảnh số học, awk có thể chuyển chuỗi sang số. Đây là lý do header hoặc dữ liệu như `N/A` có thể không tạo lỗi cú pháp nhưng làm tổng bị sai.

Ví dụ quan sát độc lập:

```bash
awk 'BEGIN {
    print "25ms" + 0
    print "N/A" + 0
}'
```

Kết quả thường là 25 và 0 theo quy tắc chuyển đổi đang học. Việc chuyển đổi lấy phần tiền tố số không chứng minh chuỗi ban đầu là một trường số hợp lệ. [GNU awk về chuyển đổi chuỗi và số](https://www.gnu.org/software/gawk/manual/html_node/Strings-And-Numbers.html) giải thích cơ chế này.

Đối với định dạng dữ liệu bài, số nguyên không âm được kiểm tra bằng:

```awk
$2 ~ /^[0-9]+$/
```

Sau đó mới xét requests phải dương, errors không vượt requests. Mẫu này cố ý **không** cho dấu âm, dấu cộng, phần thập phân, dấu phân nhóm hay số mũ. Nếu định dạng đầu vào cho phép các dạng đó, phải thay quy tắc theo đúng hợp đồng dữ liệu chứ không làm rộng tùy tiện.

Tạo tệp lỗi mẫu riêng:

```bash
cat > "$lab_awk_dir/invalid.txt" <<'LAB_BAD'
service requests errors total_ms
web 120 3 6000
api N/A 4 6400
worker 0 0 2500
LAB_BAD
```

Tệp này có một dòng `N/A` và một dòng requests bằng 0. Không trộn nó vào `batches.txt` rồi tiếp tục báo tổng chuẩn 300 yêu cầu.

Một chương trình tính toán nên xác định rõ chính sách: từ chối cả báo cáo khi có lỗi, hay bỏ dòng lỗi và ghi rõ phần bị bỏ. Đừng im lặng biến dữ liệu lỗi thành số 0 rồi in một tổng có vẻ hợp lý.

## 14. Một báo cáo có kiểm tra cấu trúc và giá trị

Với tệp định dạng của bài, có thể lưu chương trình để đọc dễ hơn. Tạo `report.awk` trong lab:

```bash
cat > "$lab_awk_dir/report.awk" <<'AWK_PROGRAM'
NR == 1 {
    if (NF != 4 || $1 != "service" || $2 != "requests" ||
        $3 != "errors" || $4 != "total_ms") {
        print "Header khong dung dinh dang" > "/dev/stderr"
        bad = 1
        exit 2
    }
    next
}

NF != 4 || $1 !~ /^[[:alnum:]_-]+$/ ||
$2 !~ /^[0-9]+$/ || $3 !~ /^[0-9]+$/ || $4 !~ /^[0-9]+$/ {
    printf "Dong %d sai so truong hoac gia tri\n", NR > "/dev/stderr"
    bad = 1
    next
}

($2 + 0) <= 0 || ($3 + 0) > ($2 + 0) {
    printf "Dong %d co requests/errors khong hop le\n", NR > "/dev/stderr"
    bad = 1
    next
}

{
    batches++
    requests += $2
    errors += $3
    total_ms += $4
}

END {
    if (bad)
        exit 2

    if (batches == 0) {
        print "Khong co lo du lieu hop le de bao cao" > "/dev/stderr"
        exit 3
    }

    printf "batches=%d requests=%d errors=%d total_ms=%.0f\n", \
        batches, requests, errors, total_ms
    printf "avg_ms=%.2f error_pct=%.2f%%\n", \
        total_ms / requests, 100 * errors / requests
}
AWK_PROGRAM
```

Chạy trên dữ liệu đúng:

```bash
LC_ALL=C awk -f "$lab_awk_dir/report.awk" "$lab_awk_dir/batches.txt"
```

Kết quả là tổng 5 lô, 300 yêu cầu, 8 lỗi, 18100 ms; trung bình 60.33 và tỉ lệ lỗi 2.67%. Trên Ubuntu, `/dev/stderr` trong chương trình dùng để gửi chẩn đoán sang luồng lỗi.

Chạy trên dữ liệu lỗi:

```bash
LC_ALL=C awk -f "$lab_awk_dir/report.awk" "$lab_awk_dir/invalid.txt"
lab_report_rc=$?
printf 'report status=%s\n' "$lab_report_rc"
```

Chương trình chỉ ra các dòng không đạt và trả mã 2 theo quy ước **do chương trình này chọn**, không in một tổng thành công của phần dữ liệu còn lại. Tệp chỉ có header hoặc hoàn toàn rỗng trả mã 3 vì không có lô để báo cáo.

`exit` ở phần xử lý bản ghi vẫn có thể dẫn tới END. Vì vậy END kiểm tra cờ `bad` trước khi in tổng; không đặt một `print "OK"` vô điều kiện ở cuối. Hành vi này được nêu trong [GNU awk: The exit Statement](https://www.gnu.org/software/gawk/manual/html_node/Exit-Statement.html).

Đây là bộ kiểm tra cho hợp đồng dữ liệu hẹp đã mô tả, không phải hệ kiểm định mọi số thực, mọi mã Unicode hoặc số đếm cực lớn. Lỗi mở/đọc/ghi của công cụ vẫn phải được kiểm tra bằng trạng thái lệnh và stderr; có vài dòng stdout chưa đủ chứng minh nguồn đã được xử lý trọn vẹn.

## 15. Nhiều tệp: NR khác FNR

Tạo tệp thứ hai chỉ để quan sát chỉ số:

```bash
printf '%s\n' 'service requests errors total_ms' 'cache 10 0 300' \
  > "$lab_awk_dir/second.txt"
```

In chỉ số:

```bash
awk '{ print FILENAME, "NR=" NR, "FNR=" FNR, $1 }' \
  "$lab_awk_dir/batches.txt" "$lab_awk_dir/second.txt"
```

Ở đầu tệp thứ hai, NR tiếp tục là 7, còn FNR bắt đầu lại từ 1. Header thứ hai không được loại chỉ bằng điều kiện `NR == 1`.

Nếu mỗi tệp đều có một header đã biết đúng:

```bash
awk 'FNR == 1 { next }
     { print $1, $2 }' \
  "$lab_awk_dir/batches.txt" "$lab_awk_dir/second.txt"
```

Cách này bỏ dòng đầu của từng tệp. Nó không kiểm tra header đúng; muốn áp dụng cho dữ liệu thật, xác minh từng header và tình huống tệp thiếu/khác định dạng.

Không đưa `second.txt` vào những lệnh đối chiếu tổng ban đầu rồi vẫn mong số 300. Nó bổ sung một lô độc lập có 10 yêu cầu, thay đổi phạm vi tính. Chương trình `report.awk` ở phần trước được thiết kế cho **một tệp** có một header, không được quảng bá là xử lý nhiều tệp header tự động.

## 16. Dùng trong pipeline và ghi đầu ra đúng nơi

Awk có thể đọc trực tiếp tệp, nên không cần `cat file | awk ...` cho mọi ví dụ. Stdin hữu ích khi đầu vào thật sự đến từ một công cụ khác:

```bash
printf '%s\n' 'web 120 3' 'api 80 4' |
  awk '$3 > 0 { print $1, $3 }'
```

Với báo cáo đã kiểm tra, ghi vào **tệp khác nguồn** và chỉ đọc kết quả khi lệnh thành công:

```bash
if LC_ALL=C awk -f "$lab_awk_dir/report.awk" \
    "$lab_awk_dir/batches.txt" > "$lab_awk_dir/summary.txt"
then
    cat -- "$lab_awk_dir/summary.txt"
else
    lab_report_rc=$?
    printf 'Khong hoan thanh bao cao, status=%s\n' "$lab_report_rc" >&2
fi
```

Shell có thể đã tạo hoặc cắt tệp `summary.txt` trước khi awk chạy. Thấy tệp tồn tại không có nghĩa báo cáo thành công. Khi thất bại, đích cũng có thể chứa dữ liệu dở nếu một chương trình khác in trước khi phát hiện lỗi.

**Không dùng `awk ... source > source`.** Redirection có thể cắt nguồn trước khi awk đọc. Giữ nguồn nguyên vẹn, ghi sang đường dẫn mới và đối chiếu rồi mới thay thế theo quy trình thực tế.

Nếu đưa awk qua `sort`, `tee` hoặc công cụ khác, mã pipeline mặc định của Bash có thể thuộc chặng cuối. Dùng `pipefail` hoặc cách lưu trạng thái phù hợp khi muốn báo cáo phản ánh cả lỗi ở awk. `pipefail` không tự kiểm tra đúng đơn vị, header hay tính đầy đủ của dữ liệu; các điều kiện đó thuộc chương trình.

Không đưa trường dữ liệu chưa kiểm soát vào `system()` hoặc ghép thành shell command chỉ để trích cột. Các phép trích xuất, số học và nhóm trong bài đều làm được bên trong awk mà không thực thi dữ liệu như mã lệnh.

## 17. Những lỗi thường gặp và cách khoanh vùng

| Dấu hiệu | Câu hỏi cần kiểm tra |
| --- | --- |
| `$1` biến mất hoặc chương trình bị sai cú pháp | Bash đã mở rộng `$1` vì quote sai chưa? |
| Cột bị lệch khi tên có dấu cách | Quy tắc phân trường có phù hợp định dạng không? |
| Nhiều dấu phân cách tạo trường rỗng | Đang dùng FS mặc định hay dấu phân cách đơn như phẩy? |
| Header bị cộng vào tổng | Đã bỏ/kiểm tra dòng tiêu đề trước số học chưa? |
| Tổng có vẻ đúng nhưng N/A không báo lỗi | Awk đã tự chuyển chuỗi thành 0 trong ngữ cảnh số chưa? |
| Kết quả dính liền | Có thiếu dấu phẩy trong print, gây nối chuỗi không? |
| Trung bình sai | Mẫu số là số bản ghi hay số yêu cầu thực? Có lô khác trọng số không? |
| Chia cho 0 | Đã kiểm tra mẫu số và dữ liệu rỗng chưa? |
| Thứ tự nhóm thay đổi | Có đang dựa vào thứ tự duyệt mảng không được bảo đảm không? |
| Đã `exit 2` mà vẫn có dòng tổng | END có kiểm tra cờ lỗi trước khi in không? |
| Tệp thứ hai có header lọt vào | Đang dùng NR thay vì FNR cho từng tệp không? |

Khi một trường khác dự đoán, bắt đầu bằng lệnh quan sát `NR`, `NF`, từng `$n` và `$0`. Giải quyết cách đọc dữ liệu trước khi sửa công thức tính.

Văn bản từ nguồn khác có thể chứa CRLF, mã hóa khác hoặc khoảng trắng đặc biệt. Một trường cuối có CR có thể không qua regex số dù nhìn trên terminal như toàn chữ số; dùng công cụ xem byte khi cần, giữ nguyên nguồn trước khi chuyển đổi.

Đối với log không có cấu trúc ổn định, bảng hiển thị có tên chứa khoảng trắng, JSON hoặc CSV đầy đủ, awk cơ bản có thể chỉ phù hợp cho bước chọn ứng viên. Hãy dùng định dạng đầu ra dành cho máy hoặc công cụ hiểu cấu trúc thay vì buộc mọi dữ liệu vào một phép tách cột đơn giản.

## 18. Bài thực hành và hướng đối chiếu

### Đề bài

Dùng đúng `batches.txt` gồm một header và năm lô độc lập; không cộng `second.txt` hoặc `invalid.txt` vào phạm vi này.

1. In tên dịch vụ và số yêu cầu cho các lô có ít nhất 50 yêu cầu.
2. In các lô api có lỗi lớn hơn 0, gồm tên, số lỗi và tỉ lệ lỗi hai chữ số thập phân.
3. Tính tổng yêu cầu, tổng lỗi và tỉ lệ lỗi của riêng web.
4. Tính thời gian trung bình mỗi yêu cầu của toàn bộ dữ liệu. Giải thích vì sao không lấy trung bình đơn giản của năm trung bình lô.
5. Nhóm tổng yêu cầu theo tên dịch vụ và nêu tập giá trị mong đợi, không phụ thuộc thứ tự in.
6. Giải thích khác nhau giữa `print $1 $2` và `print $1, $2`.
7. Vì sao chuỗi `25ms` chuyển được thành 25 trong phép cộng nhưng không được nhận là requests hợp lệ theo hợp đồng bài?
8. Chạy chương trình kiểm tra trên `invalid.txt`. Có được sử dụng tổng của riêng dòng web để báo cáo “toàn tệp hợp lệ” không?

### Hướng đối chiếu

**Câu 1:**

```bash
awk 'NR > 1 && $2 >= 50 { print $1, $2 }' "$lab_awk_dir/batches.txt"
```

Chọn web 120, api 80 và worker 50. Đây là lọc từng lô, khác lọc tổng theo dịch vụ sau khi nhóm.

**Câu 2:**

```bash
LC_ALL=C awk '
    NR > 1 && $1 == "api" && $3 > 0 {
        printf "%s %d %.2f%%\n", $1, $3, 100 * $3 / $2
    }
' "$lab_awk_dir/batches.txt"
```

Kết quả là `api 4 5.00%` từ lô 80 yêu cầu. Lô api 20 yêu cầu không có lỗi nên không được chọn.

**Câu 3:**

```bash
LC_ALL=C awk '
    NR > 1 && $1 == "web" { requests += $2; errors += $3 }
    END {
        if (requests > 0)
            printf "%d %d %.2f%%\n", requests, errors, 100 * errors / requests
    }
' "$lab_awk_dir/batches.txt"
```

Web có 150 yêu cầu, 4 lỗi, tỉ lệ khoảng 2.67%.

**Câu 4:** Tổng 18100 ms chia 300 yêu cầu cho khoảng 60.33 ms/yêu cầu. Trung bình năm giá trị trung bình cho mỗi lô cùng trọng số, dù số yêu cầu của các lô khác nhau, nên trả đại lượng khác.

**Câu 5:** Mảng cộng theo `$1` phải có api 100, web 150 và worker 50. Không coi thứ tự của vòng `for (key in array)` là một điều kiện đáp án.

**Câu 6:** Cách không có dấu phẩy nối chuỗi, với dòng web đầu sẽ là `web120`. Cách có dấu phẩy dùng OFS mặc định, cho `web 120`.

**Câu 7:** Chuyển đổi số có thể lấy tiền tố hợp lệ, nhưng hợp đồng requests yêu cầu toàn trường là số nguyên dương không có hậu tố. Phải kiểm tra cả dạng chuỗi lẫn điều kiện miền giá trị.

**Câu 8:** Không. Chính sách chương trình là có dòng lỗi thì không xuất báo cáo thành công. Giữ rõ mã lỗi, dòng chẩn đoán và phạm vi bị từ chối; không dùng một tổng con mà bỏ qua các dòng sai.

### Tiêu chí hoàn thành

Người học xác định được cách chia trường, bỏ header đúng phạm vi, chọn phép so sánh theo kiểu dữ liệu và bảo vệ các phép chia. Báo cáo cần nêu rõ đơn vị, mẫu số và dữ liệu được tính, đồng thời có cách nhận biết đầu vào hoặc lệnh xử lý thất bại.

Awk hữu ích trong chẩn đoán Ubuntu khi dữ liệu văn bản có cấu trúc đủ rõ. Một chương trình ngắn có thể trích cột và tổng hợp nhanh; độ tin cậy đến từ việc hiểu định dạng đầu vào và ý nghĩa của phép tính, không chỉ từ việc lệnh in được một con số.