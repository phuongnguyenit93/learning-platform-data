# Giới hạn của việc dùng vòng lặp shell để xử lý dữ liệu lớn

## 1. Vì sao một vòng lặp đúng vẫn có thể trở thành nút thắt?

Một script Bash đọc từng dòng log và lọc các dòng chứa <code>ERROR</code> có thể được viết như sau:

~~~bash
while IFS= read -r line; do
    if printf '%s\n' "$line" | grep -qF 'ERROR'; then
        printf '%s\n' "$line"
    fi
done < './app.log'
~~~

Trên vài chục dòng, cách này có vẻ ổn. Nhưng với **hàng triệu dòng**, nó có thể chậm bất thường: mỗi lần lặp không chỉ chạy các thao tác của Bash mà còn tạo một pipeline và thường phải khởi chạy chương trình <code>grep</code> riêng. Chi phí chuẩn bị tiến trình, chuyển dữ liệu, chuyển ngữ cảnh và kiểm tra status được lặp lại hàng triệu lần.

Cùng nhiệm vụ có thể được diễn đạt ngắn hơn:

~~~bash
grep -F 'ERROR' './app.log'
~~~

Ở cách thứ hai, một tiến trình <code>grep</code> đọc và lọc cả luồng dữ liệu. Nó không phải khởi tạo lại cho từng dòng. Vấn đề không phải Bash không có khả năng xử lý dữ liệu, mà là **dùng vòng lặp shell ở độ hạt quá nhỏ**.

Bài này thuộc chương **Điều kiện và vòng lặp** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout, pipeline, mã thoát; viết script Bash và PowerShell, kiểm soát tiến trình, PATH và tự động hóa an toàn. Với dữ liệu lớn, bạn cần quyết định **đoạn nào dùng shell để điều phối**, **đoạn nào dùng công cụ xử lý dữ liệu chuyên dụng** và **lúc nào phải giữ cấu trúc/định dạng thay vì xử lý từng dòng**.

Sau bài học, bạn có thể:

- Giải thích giới hạn về chi phí mỗi vòng lặp, khởi tạo tiến trình và độ phức tạp thuật toán.
- Phân biệt cách đọc dữ liệu streaming với cách đưa cả file vào bộ nhớ.
- Nhận diện rủi ro ở <code>read</code>, <code>for</code>, <code>mapfile</code>, subshell, pipeline và command substitution.
- Chọn <code>grep</code>, <code>awk</code>, <code>sed</code>, <code>sort</code> hoặc công cụ parse CSV/JSON phù hợp thay cho vòng lặp thủ công khi có lợi.
- Biết khi nào <code>xargs</code>, batching hoặc xử lý song song hữu ích và khi nào có thể nguy hiểm.
- Hiểu PowerShell object pipeline, <code>Get-Content</code>, <code>ForEach-Object</code> và giới hạn của <code>-Parallel</code>.
- Đo hiệu năng, xử lý lỗi/mã thoát và kiểm tra tính đúng đắn trước khi tối ưu.

## 2. Một vòng lặp có ba loại chi phí

Không nên chỉ nhìn số dòng trong script. Tổng thời gian phụ thuộc vào chi phí mỗi phần tử, lượng dữ liệu và những thao tác ngoài shell.

Một mô hình gần đúng:

\[
T_{\text{total}} \approx T_{\text{read}} + N \times (T_{\text{shell}} + T_{\text{process}} + T_{\text{I/O}}) + T_{\text{finalize}}
\]

Trong đó:

- **N**: số bản ghi hoặc file cần xử lý.
- **T_shell**: chi phí Bash/PowerShell tính toán điều kiện, mở rộng biến, gọi function, tạo object...
- **T_process**: chi phí tạo chương trình con nếu mỗi vòng gọi executable khác.
- **T_I/O**: đọc/ghi file, mạng, cơ sở dữ liệu hoặc terminal.
- **T_finalize**: flush dữ liệu, đồng bộ, đóng file và tổng hợp trạng thái.

Công thức là **mô hình tư duy**, không phải benchmark hay phép đo chính xác cho mọi ứng dụng.

| Dạng công việc | Ví dụ | Điểm nghẽn dễ gặp |
| --- | --- | --- |
| Một phép so khớp đơn giản trong Bash | <code>[[ $line == *ERROR* ]]</code> | Vòng lặp và xử lý chuỗi trong interpreter |
| Một executable mới trên mỗi dòng | <code>echo "$line" &#124; grep ERROR</code> | Chi phí khởi tạo tiến trình/pipeline |
| Một request mạng trên mỗi dòng | Gọi HTTP CLI cho mỗi bản ghi | Latency mạng, rate limit, retry |
| Ghi console cho mỗi bản ghi | <code>printf</code> từng dòng vào terminal | Terminal render, stdout buffering |
| Đọc toàn bộ file vào mảng | <code>mapfile -t lines</code> | Dùng RAM tỷ lệ với lượng dữ liệu |
| Sắp xếp cả tập dữ liệu | <code>sort</code>, <code>Sort-Object</code> | Cần bộ nhớ, đĩa tạm hoặc buffer toàn bộ |
| Parse JSON/CSV tùy ý bằng split | <code>cut -d,</code> | **Sai dữ liệu**, không chỉ chậm |

**Quan trọng:** tốc độ không phải tiêu chí duy nhất. Một lệnh xử lý nhanh nhưng bỏ bản ghi, thay đổi Unicode, làm sai thứ tự hoặc che lỗi exit code **không phải tối ưu thành công**.

## 3. Vì sao gọi một chương trình mới ở mỗi vòng rất tốn kém?

Trên Unix, việc khởi chạy executable liên quan đến tạo tiến trình/thiết lập tiến trình, nạp chương trình, tham số/môi trường và đồng bộ chờ kết thúc. Mỗi lần có overhead, dù chương trình chỉ kiểm tra một chuỗi ngắn.

### 3.1. Phản ví dụ: grep bên trong vòng lặp

~~~bash
count=0

while IFS= read -r line; do
    if printf '%s\n' "$line" | grep -qF 'ERROR'; then
        count=$((count + 1))
    fi
done < './app.log'

printf 'Matched lines: %s\n' "$count"
~~~

Giả sử file có một triệu dòng. Câu lệnh điều kiện có thể tạo một pipeline tới <code>grep</code> cho từng dòng. Nếu chỉ cần đếm dòng khớp, còn có thể dùng:

~~~bash
grep -cF 'ERROR' './app.log'
~~~

<code>grep -c</code> đếm **số dòng khớp** (không phải số lần chuỗi xuất hiện). Nếu <code>ERROR</code> xuất hiện ba lần trên cùng một dòng, grep vẫn đếm một dòng.

**Chú ý mã thoát:** nhiều triển khai grep trả **1 khi không có dòng khớp**, dù có thể đã in số 0 từ <code>-c</code>. Khi dùng trong CI hoặc <code>set -e</code>, phải quyết định “không có lỗi trong log” là kết quả hợp lệ hay thất bại.

### 3.2. Tối ưu ở mức Bash không đủ nếu vẫn gọi external mỗi vòng

So sánh:

~~~bash
while IFS= read -r line; do
    if [[ $line == *ERROR* ]]; then
        printf '%s\n' "$line"
    fi
done < './app.log'
~~~

Cách này sử dụng phép pattern matching **builtin** của Bash thay vì tạo <code>grep</code> ở mỗi dòng, nên có thể giảm overhead đáng kể. Tuy nhiên, Bash vẫn thực hiện vòng lặp và thao tác chuỗi **một lần trên mỗi dòng**.

Với bài toán lọc đơn giản và dữ liệu lớn, một chương trình native được tối ưu như <code>grep</code> vẫn thường phù hợp hơn. **Không có quy tắc tuyệt đối**: nếu mỗi dòng phải làm logic trạng thái phức tạp hoặc cần tích hợp các builtin Bash thì vòng lặp có thể vẫn hợp lý.

### 3.3. Mẫu nên ưu tiên: điều phối ngoài, xử lý trong

~~~bash
grep -F 'ERROR' './app.log' |
    sort |
    uniq -c
~~~

Shell tạo pipeline một lần; <code>grep</code>, <code>sort</code>, <code>uniq</code> xử lý cả luồng. Các chặng có thể có thời gian chạy chồng lấp, nhưng <code>sort</code> có thể cần giữ nhiều dữ liệu/buffer trước khi xuất.

Không nên thêm <code>sort</code> chỉ vì muốn “tối ưu”: ở ví dụ này nó cần thiết nếu bạn muốn <code>uniq -c</code> đếm **toàn bộ các dòng giống nhau**, không chỉ những dòng giống nhau kề nhau.

## 4. Tốc độ của shell loop khác với độ phức tạp thuật toán

Chi phí interpreter là một phần. **Cách tổ chức thuật toán** mới là yếu tố quyết định khi dữ liệu tăng rất lớn.

Ví dụ kiểm tra mỗi dòng của file A có xuất hiện trong file B bằng cách quét B ở mỗi vòng:

~~~bash
while IFS= read -r line; do
    if grep -qxF -- "$line" './B.txt'; then
        printf '%s\n' "$line"
    fi
done < './A.txt'
~~~

Nếu A có N dòng và B có M dòng, cách này có thể quét tới **N × M phần tử** và khởi chạy grep N lần.

Nếu dữ liệu gồm các **dòng văn bản hợp lệ**, có thể sắp xếp và dùng công cụ xử lý tập hợp khi phù hợp:

~~~bash
LC_ALL=C comm -12 \
    <(LC_ALL=C sort -u './A.txt') \
    <(LC_ALL=C sort -u './B.txt')
~~~

Ý tưởng:

- <code>sort -u</code> tạo danh sách dòng duy nhất đã sắp xếp cho mỗi file.
- <code>comm -12</code> lấy các dòng xuất hiện ở cả hai danh sách đã sắp xếp.
- <code>LC_ALL=C</code> giúp cùng quy tắc thứ tự byte trên các chặng phù hợp.

**Giới hạn:** đây là giao thức **mỗi dòng là một bản ghi**, không an toàn cho record chứa newline; kết quả không giữ thứ tự xuất hiện ban đầu và loại trùng. <code>comm</code> và process substitution cần hệ có tiện ích/cú pháp tương ứng. Đừng chọn thuật toán dựa trên tên lệnh mà không hiểu yêu cầu giữ thứ tự, trùng lặp và định dạng.

### 4.1. Định lượng thay vì khẳng định cảm tính

Một script có N lần đọc và N lần so khớp thường tăng xấp xỉ theo N nếu mỗi lần xử lý tốn chi phí cố định. Nhưng khi mỗi vòng quét lại toàn bộ file M, tổng công việc tăng theo cả N và M.

Ngoài CPU, còn có:

- I/O đọc file B lặp lại từ đầu, gây tranh chấp disk/cache.
- Overhead tạo executable trong mỗi lượt.
- Latency truyền dữ liệu và đồng bộ mỗi request.
- Bộ nhớ để giữ dữ liệu trung gian.
- Buffering và tải lên terminal/log.

Thứ tự tối ưu nên là **đúng thuật toán** → **đúng công cụ** → **đo lường** → **vi chỉnh cú pháp**.

## 5. Streaming và giữ cả tập dữ liệu trong RAM

Một vòng lặp shell có thể **stream**: chỉ giữ một dòng hiện tại, không cần nạp cả file.

~~~bash
matched=0

while IFS= read -r line || [[ -n $line ]]; do
    if [[ $line == *ERROR* ]]; then
        matched=$((matched + 1))
    fi
done < './app.log'

printf 'Matched=%s\n' "$matched"
~~~

Ở đây, nếu một dòng không quá lớn, phần dữ liệu được giữ trong <code>line</code> mỗi vòng thường nhỏ so với toàn file. Biểu thức <code>|| [[ -n $line ]]</code> cho phép xử lý bản ghi cuối **không kết thúc bằng newline**.

Tuy nhiên, streaming không bảo đảm bộ nhớ luôn nhỏ:

- Một **dòng cực dài** vẫn có thể chiếm nhiều RAM.
- Các mảng/bảng hash kết quả do script tích lũy sẽ tăng theo số phần tử.
- Một lệnh sau đó như <code>sort</code> có thể phải buffer dữ liệu.
- Nếu một function giữ tham chiếu hoặc chuỗi trung gian, bộ nhớ vẫn có thể tăng.

### 5.1. mapfile/readarray: ngắn hơn không đồng nghĩa phù hợp với file lớn

~~~bash
mapfile -t lines < './app.log'
printf 'So phan tu: %s\n' "${#lines[@]}"
~~~

<code>mapfile</code> (hay <code>readarray</code>) đưa các dòng vào mảng Bash. <code>-t</code> bỏ dấu newline của mỗi dòng đọc. Đây là cách hợp lý khi **file nhỏ/vừa và bạn cần truy cập nhiều lần**, nhưng với hàng triệu dòng có thể dùng bộ nhớ lớn do mỗi phần tử là một chuỗi với overhead của mảng.

Với file cực lớn, không nên dùng <code>mapfile</code> chỉ vì tránh viết vòng lặp. Hãy xử lý streaming hoặc để công cụ chuyên dụng quản lý bộ nhớ/disk.

### 5.2. Command substitution không phải bộ chứa dữ liệu lớn/lưu byte

~~~bash
all_text=$(cat './app.log')
~~~

Đây thường là lựa chọn kém với log lớn:

- Nạp toàn bộ stdout vào **một biến Bash**.
- Command substitution loại bỏ các newline ở cuối output.
- Biến Bash **không thể chứa NUL nhúng** để bảo toàn file nhị phân.
- Dễ khiến người viết vô tình phân tách dữ liệu khi mở rộng biến mà không quote.

Nếu mục tiêu là lọc/đếm, dùng pipeline và streaming; nếu mục tiêu là thao tác byte, dùng file descriptor/công cụ byte chứ không dùng biến chuỗi Bash.

## 6. Đọc dòng Bash đúng cách trước khi tối ưu

Vòng lặp sau là mẫu đáng tin cậy cho **file text có newline là ranh giới record**:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    printf 'Record=<%s>\n' "$line"
done < './records.txt'
~~~

| Thành phần | Mục đích | Nếu thiếu |
| --- | --- | --- |
| <code>IFS=</code> | Giữ khoảng trắng đầu/cuối khi đọc | Dễ mất whitespace có ý nghĩa |
| <code>read -r</code> | Không diễn giải backslash như escape ở bước đọc | Dữ liệu chứa <code>\</code> có thể bị thay đổi |
| <code>|| [[ -n $line ]]</code> | Giữ bản ghi cuối không có LF | Có thể bỏ sót dòng cuối |
| <code>...</code> <code>&lt; file</code> | Không tạo một pipeline cho chính vòng while | Tránh vấn đề scope subshell thông thường |
| <code>"$line"</code> | Bảo toàn ranh giới đối số khi dùng dữ liệu | Word splitting/globbing có thể làm sai dữ liệu |

**Điều kiện:** mẫu này phù hợp khi newline **thực sự** phân tách bản ghi và dữ liệu không cần bảo toàn byte NUL. Với binary, tên file Unix tùy ý, CSV có trường nhiều dòng hoặc một định dạng đóng gói khác, cần cách framing và parser đúng định dạng.

### 6.1. Vòng lặp với cat | while có thể làm biến mất thay đổi biến

~~~bash
count=0

cat './records.txt' | while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count o shell cha: %s\n' "$count"
~~~

Trong Bash thông thường, vòng <code>while</code> là một chặng pipeline chạy trong môi trường subshell. Vì thế <code>count</code> bên ngoài có thể vẫn bằng 0. Có ngoại lệ theo cấu hình <code>lastpipe</code> và job control, nhưng không nên dựa vào ngoại lệ đó cho script đa môi trường.

Dùng redirect:

~~~bash
count=0

while IFS= read -r line || [[ -n $line ]]; do
    count=$((count + 1))
done < './records.txt'

printf 'Count=%s\n' "$count"
~~~

Đây là khác biệt **scope**, không phải bản thân dòng nào đọc nhanh hơn. Vừa bỏ một tiến trình <code>cat</code> không cần thiết, vừa giữ logic cập nhật biến tại shell cần nhận kết quả.

### 6.2. Một số dòng trống và dữ liệu đặc biệt cần chính sách rõ

Một file có dòng trống là dữ liệu hợp lệ. Đừng loại bằng điều kiện <code>[[ -n $line ]]</code> trong phần thân nếu nghiệp vụ không cho phép mất blank record.

Nếu mỗi dòng có thể chứa lượng văn bản rất lớn, cần đặt giới hạn kích thước record hoặc chọn parser đọc theo block phù hợp, chứ không tin rằng <code>read</code> luôn cố định kích thước bộ nhớ.

## 7. Tên file Unix và dữ liệu chứa NUL/newline: vòng lặp theo dòng có thể sai

Trên Unix, tên file có thể chứa dấu cách, tab và **newline**. Vì vậy:

~~~bash
find ./data -type f |
    while IFS= read -r filename; do
        printf 'Found: %s\n' "$filename"
    done
~~~

có thể tách **một tên file có newline thành nhiều record**, gây xử lý nhầm file. Quoting <code>"$filename"</code> không thể sửa lỗi vì ranh giới dữ liệu đã bị hiểu sai ở bước đọc.

Nếu cả producer và consumer hỗ trợ NUL-delimited records:

~~~bash
find ./data -type f -print0 |
    while IFS= read -r -d '' filename; do
        printf 'Found: %q\n' "$filename"
    done
~~~

<code>find -print0</code> dùng byte NUL phân tách các tên; <code>read -d ''</code> trong Bash nhận NUL làm delimiter. <code>%q</code> giúp hiển thị tên dưới dạng escape dành cho Bash (không phải định dạng trao đổi tên file với hệ khác).

Lưu ý tên file không chứa được byte NUL, nên NUL là delimiter thích hợp cho danh sách đường dẫn Unix. Nhưng biến Bash **không lưu được NUL nhúng**; ở ví dụ này NUL được dùng **làm dấu kết thúc**, không được cất trong biến.

### 7.1. Khi không cần chạy vòng lặp riêng, find -exec có thể tốt hơn

~~~bash
find ./data -type f -name '*.log' -exec wc -c -- {} +
~~~

Lệnh cho <code>find</code> gom nhiều đường dẫn thành nhóm phù hợp rồi gọi <code>wc</code>, tránh khởi động một executable cho mỗi file như dạng <code>-exec ... {} \;</code>. Nó cũng **không parse tên file qua dòng text**, nên bảo toàn tên chứa whitespace/newline.

Tuy nhiên:

- <code>wc</code> có thể xuất thêm tổng khi xử lý nhiều file.
- Tên bắt đầu bằng dấu trừ phải được truyền qua công cụ có cơ chế bảo vệ option (ở ví dụ này dùng <code>--</code>).
- Phải xem công cụ được gọi có chấp nhận **nhiều file cùng lúc** và có cho kết quả nghiệp vụ mong muốn hay không.
- Số nhóm lệnh phụ thuộc giới hạn đối số của hệ thống.

Đừng đổi <code>-exec ... {} \;</code> sang <code>+</code> tự động nếu lệnh có tác dụng phụ theo từng file và yêu cầu thứ tự/phân tách riêng.

## 8. Đẩy phép lọc và tính toán vào đúng công cụ

Không nhất thiết phải bỏ mọi vòng lặp. Điểm tối ưu là **giảm số lần shell cần quyết định từng record** khi bài toán chỉ là lọc, biến đổi hoặc tổng hợp dữ liệu.

### 8.1. Lọc: grep thường tốt hơn shell loop khi chỉ cần mẫu

~~~bash
grep -F 'ERROR' './app.log'
~~~

- <code>-F</code> tìm chuỗi cố định; không diễn giải metacharacter regex.
- <code>grep -iF</code> thêm tìm không phân biệt hoa/thường, với ngữ nghĩa locale tùy môi trường.
- <code>grep -cF</code> đếm số **dòng khớp**, không đếm số lần chuỗi xuất hiện.
- <code>grep -qF</code> chỉ dùng **status**, hữu ích cho điều kiện tồn tại.

Với file đầu vào lớn, gọi <code>grep</code> **một lần** thường hợp lý hơn khởi chạy <code>grep</code> từ một triệu vòng của Bash.

### 8.2. Biến đổi theo dòng: sed hoặc awk

Ví dụ chỉ muốn in trường thứ nhất của dòng:

~~~bash
printf 'alpha 10\nbeta 20\n' |
    awk '{ print $1 }'
~~~

Kết quả:

~~~text
alpha
beta
~~~

<code>awk</code> ở đây xử lý input thành những dòng/field theo quy ước **whitespace**. Nếu cần lấy đúng giá trị của một record có cấu trúc, phải định nghĩa field separator hoặc parser phù hợp.

Với nhiều điều kiện và tổng hợp, <code>awk</code> tránh việc Bash phải chạy hàng triệu vòng thao tác chuỗi:

~~~bash
awk '
    $1 == "ERROR" { total++; if ($2 == "disk") disk++ }
    END {
        printf "ERROR=%d\n", total
        printf "Disk=%d\n", disk
    }
' './app.log'
~~~

Giả định log có trường level và loại lỗi theo whitespace, ví dụ <code>ERROR disk full</code>. Nếu message chứa dấu cách, các trường sau vẫn bị tách; hãy thiết kế quy tắc parse theo định dạng log thực tế.

### 8.3. Chỉ dùng sed khi nhiệm vụ thực sự là text transformation

Ví dụ loại tiền tố <code>DEBUG:</code> ở đầu mỗi dòng:

~~~bash
printf 'DEBUG:start\nINFO:ready\n' |
    sed 's/^DEBUG://'
~~~

<code>sed</code> là công cụ tốt cho các phép biến đổi văn bản theo dòng/stream, nhưng không phải parser JSON hay CSV. Chỉ vì dữ liệu có dấu phẩy, dấu ngoặc nhọn hoặc ký tự quote không có nghĩa có thể thay thế parser bằng một lệnh regex đơn giản.

### 8.4. Chặng nào buộc phải gom dữ liệu?

| Công cụ/tác vụ | Thường xử lý được streaming? | Lưu ý |
| --- | --- | --- |
| <code>grep</code> | Có, từng dòng/khối | Còn phụ thuộc buffering khi stdout đi vào pipe |
| <code>sed</code> lọc/thay text | Có ở nhiều trường hợp | Một số script sed giữ pattern/hold space |
| <code>awk</code> lọc/cộng biến | Thường có | Hash/map lớn có thể tăng RAM theo số key |
| <code>sort</code> | Thường phải nhìn toàn bộ dữ liệu để sắp | Có thể dùng đĩa tạm/external sorting |
| <code>uniq -c</code> | Có nếu dữ liệu đã nhóm các dòng giống nhau | Chỉ đếm các nhóm liền kề |
| <code>head -n N</code> | Có và có thể dừng sớm | Chặng trước có thể gặp SIGPIPE |
| Parser JSON đọc toàn văn bản | Không nhất thiết | Một số parser có streaming mode, phải kiểm tra |

Một công cụ **native** không mặc nhiên dùng ít RAM; ưu điểm của nó nằm ở thuật toán và cách triển khai cụ thể.

## 9. Batch công việc thay vì một process cho mỗi record

Khi bạn thật sự cần gọi một chương trình ngoài để xử lý **nhiều file**, hãy xem chương trình đích có nhận nhiều đường dẫn trong một lần gọi không.

### 9.1. Bài toán: kiểm tra số byte của nhiều file

Cách tạo nhiều process:

~~~bash
find ./data -type f -print0 |
    while IFS= read -r -d '' file; do
        wc -c -- "$file"
    done
~~~

Cách này bảo toàn tên file nhờ NUL, nhưng vẫn gọi <code>wc</code> **một lần mỗi file**.

Nếu tiện ích chấp nhận nhiều file:

~~~bash
find ./data -type f -exec wc -c -- {} +
~~~

<code>find</code> gom nhiều đường dẫn phù hợp trong mỗi lệnh thực thi, giảm số process cần tạo. **Định dạng đầu ra có thể thay đổi** so với trường hợp một file/lần, ví dụ <code>wc</code> có thể in dòng tổng. Chỉ chọn batching nếu chương trình hiểu đúng những đối số được gộp và kết quả vẫn đúng yêu cầu.

### 9.2. xargs và NUL-delimited input

Với GNU/Unix xargs hỗ trợ <code>-0</code>:

~~~bash
find ./data -type f -name '*.log' -print0 |
    xargs -0 -n 100 wc -c --
~~~

Ý nghĩa:

- <code>-0</code>: đọc tên file phân tách bằng NUL, không theo khoảng trắng/newline.
- <code>-n 100</code>: tối đa 100 đối số input trong mỗi nhóm.
- Xargs còn phải tuân giới hạn tổng kích thước argv/environment của OS, nên một nhóm thực tế có thể nhỏ hơn.
- Xargs sẽ gọi <code>wc</code> theo từng lô chứ không nhất thiết chỉ một lần.

**Kiểm tra trường hợp không có file:** hành vi gọi lệnh khi input rỗng khác nhau giữa một số triển khai xargs. GNU xargs có <code>-r</code> để tránh gọi lệnh nếu không có input; tùy chọn không portable cho mọi Unix. Nếu đích cần hành vi nhất quán, hãy cấu hình và kiểm thử rõ.

### 9.3. Lệnh đích phải là chương trình batch-safe

Không tự gom nhóm nếu lệnh:

- Mong chính xác **một đối số** mỗi lần.
- Có tác dụng phụ theo thứ tự.
- Dùng tên file làm output path duy nhất mà nhiều đối số có thể ghi đè nhau.
- Kết thúc khi gặp bản ghi lỗi đầu tiên và bỏ những bản ghi còn lại.
- Có API limit riêng về số file/record mỗi request.

Batching thay đổi **hợp đồng thực thi**; một tập dữ liệu có thể xử lý nhanh hơn nhưng tạo kết quả sai nếu công cụ không hỗ trợ nhiều input.

## 10. Xử lý song song không miễn phí

Giả sử bạn cần làm một tác vụ độc lập trên rất nhiều file. Khi từng tác vụ thực sự tốn nhiều CPU hoặc đợi I/O độc lập, có thể cân nhắc các worker đồng thời.

Trong Bash, một số môi trường có GNU xargs hỗ trợ <code>-P</code>:

~~~bash
find ./data -type f -name '*.log' -print0 |
    xargs -0 -n 1 -P 4 wc -c --
~~~

Ví dụ chạy tối đa **bốn lời gọi** đồng thời theo cơ chế xargs. Với bài toán đếm byte file này, dùng <code>-P</code> **không bảo đảm nhanh hơn**; nhiều tiến trình cùng đọc đĩa có thể tranh I/O và tổng overhead tăng.

Các điểm phải kiểm soát:

- **Giới hạn concurrency:** <code>-P 4</code> chỉ là một ví dụ, không phải giá trị tối ưu cho mọi máy.
- **Thứ tự output:** kết quả có thể xuất theo thứ tự các job hoàn tất, không giữ thứ tự input.
- **Ghi file/log:** nhiều worker ghi cùng đích có thể tạo nội dung xen kẽ, cần đồng bộ hoặc output riêng.
- **Tài nguyên:** CPU, bộ nhớ, file descriptors, disk throughput, network rate limit.
- **Lỗi:** một worker thất bại phải được tổng hợp và báo cho caller; không chỉ nhìn dòng cuối cùng.
- **Cancellation:** khi dừng job, cần cân nhắc cách hủy các tiến trình con đã khởi chạy.

Với file rất nhỏ và tác vụ đơn giản, xử lý tuần tự hoặc gọi một chương trình chuyên dụng **một lần** thường tốt hơn tạo hàng nghìn job nền.

### 10.1. Tránh lệnh ghép và eval khi dữ liệu chứa tên file

Không xây dựng chuỗi lệnh từ dữ liệu đầu vào rồi đưa vào <code>eval</code>:

~~~bash
# Khong nen:
# eval "my_tool $untrusted_filename"
~~~

Cách này vừa có nguy cơ **command injection**, vừa làm mất ranh giới đối số. Dùng <code>"$file"</code>, mảng Bash hoặc các cơ chế <code>find -exec ... {} +</code>/<code>xargs -0</code> để truyền giá trị như dữ liệu.

Nếu cần một job shell phức tạp trong <code>xargs</code>, phải hiểu rõ cách truyền argv cho <code>sh -c</code> hoặc <code>bash -c</code>, và tránh đưa dữ liệu vào chính đoạn mã lệnh.

## 11. Giới hạn kích thước dòng lệnh và danh sách đối số

Một cách tiếp cận tưởng đơn giản:

~~~bash
my_tool $(cat './file-list.txt')
~~~

là một trong những lựa chọn nguy hiểm nhất khi danh sách lớn:

- Command substitution biến dữ liệu thành chuỗi, loại trailing newlines.
- Nếu không quote, shell có thể thực hiện **word splitting** và **globbing**.
- Đường dẫn chứa dấu cách/newline bị tách sai.
- Khi danh sách quá dài, lời gọi có thể vượt giới hạn kích thước argv/environment của OS và thất bại với **Argument list too long**.
- Nếu quote toàn bộ substitution, bạn lại tạo **một đối số lớn duy nhất**, không phải danh sách file như mong muốn.

Thay vì vậy:

- Khi công cụ hỗ trợ **stdin**, đưa record vào stdin theo giao thức rõ ràng.
- Khi công cụ hỗ trợ **nhiều file**, dùng <code>find -exec ... {} +</code> hoặc <code>xargs -0</code>.
- Khi công cụ hỗ trợ **manifest file** hoặc <code>@response-file</code>, dùng đúng định dạng đó.
- Khi cần danh sách nhỏ có kiểm soát, dùng **mảng** và quote đầy đủ.

### 11.1. Mảng không xóa giới hạn argv

~~~bash
files=('./data/a.txt' './data/b.txt')
my_tool "${files[@]}"
~~~

Mảng giữ đúng ranh giới đối số, nhưng nếu bạn nạp **hàng triệu tên file** rồi truyền trong một lời gọi, giới hạn argv/environment vẫn tồn tại. Đúng quoting là điều kiện an toàn dữ liệu; batching là chiến lược giải quyết **quy mô**.

## 12. CSV, JSON, NDJSON: vòng lặp theo dòng chỉ đúng khi định dạng cho phép

### 12.1. CSV có dấu phẩy và newline bên trong trường

Ví dụ CSV hợp lệ:

~~~csv
id,note
1,"first line
second line"
2,"hello, world"
~~~

Đây là **ba record CSV** nếu tính cả header, nhưng số dòng vật lý nhiều hơn vì giá trị <code>note</code> của record 1 chứa newline.

Lệnh:

~~~bash
while IFS= read -r line; do
    # Khong duoc mac dinh moi dong la mot record CSV hoan chinh.
    printf 'Physical line: %s\n' "$line"
done < './input.csv'
~~~

không cung cấp parser CSV đầy đủ. Cũng không thể phân tích CSV tổng quát bằng <code>cut -d,</code> hay <code>IFS=, read</code> vì cần xử lý dấu quote, dấu phân tách trong giá trị và newline.

Với CSV thực tế, dùng **CSV parser tuân chuẩn** (ví dụ <code>Import-Csv</code> trong PowerShell hoặc thư viện CSV của một ngôn ngữ xử lý dữ liệu). Nếu file quá lớn, chọn parser **streaming** hoặc xử lý theo lô thay vì nạp toàn bộ.

### 12.2. JSON có thể trải trên nhiều dòng

~~~json
{
  "id": 1,
  "tags": ["a", "b"],
  "enabled": true
}
~~~

Đây là **một** object JSON nhưng trải trên nhiều dòng. Một vòng <code>read</code> chỉ nhìn thấy từng dòng vật lý và không thể tự suy ra ranh giới object khi thiếu parser JSON.

Nếu có <code>jq</code>:

~~~bash
jq -r '.id' './input.json'
~~~

Shell điều phối một chương trình parse JSON; bản thân pipe Unix vẫn truyền byte. Với tài liệu JSON rất lớn, một số chế độ của <code>jq</code> hoặc parser khác có thể làm việc theo stream, nhưng cần nghiên cứu đúng **giao diện streaming và định dạng dữ liệu**; không giả định toàn bộ JSON được xử lý trong bộ nhớ cố định.

### 12.3. NDJSON là định dạng *có chủ ý* một record mỗi dòng

~~~json
{"id":1,"level":"INFO"}
{"id":2,"level":"ERROR"}
{"id":3,"level":"ERROR"}
~~~

Trong **newline-delimited JSON**, mỗi dòng là một giá trị JSON hoàn chỉnh theo hợp đồng định dạng. Nếu dùng công cụ phù hợp:

~~~bash
jq -c 'select(.level == "ERROR")' './events.ndjson'
~~~

ta có thể phân tích và lọc dựa trên thuộc tính <code>level</code>. Tuy nhiên, vẫn phải xét encoding, dòng lỗi, kích thước record và policy khi parser gặp JSON không hợp lệ.

**Nguyên tắc:** dùng vòng lặp dòng khi **một dòng thật sự là một record**; dùng parser khi cấu trúc dữ liệu không trùng với dấu newline.

## 13. Buffering và backpressure: chạy chậm không nhất thiết vì vòng lặp

Một pipeline nhiều chặng:

~~~bash
producer | transform | consumer
~~~

là sơ đồ minh họa, không phải các chương trình có sẵn. Các chặng có thể có thời gian thực thi **chồng lấp**, nhưng:

- **Pipe buffer** có dung lượng hữu hạn.
- Consumer đọc chậm có thể khiến producer bị block ở thao tác ghi: **backpressure**.
- Một số chương trình dùng **block buffering** khi stdout đi vào pipe thay vì terminal.
- <code>sort</code> hay một bước tổng hợp có thể cần đọc toàn bộ input rồi mới xuất.
- Một chương trình gọi API từ xa mỗi record có thể chủ yếu chờ mạng, không phải chờ Bash tính toán.

### 13.1. Phân biệt throughput và latency

| Chỉ số | Nghĩa | Điều có thể làm sai suy luận |
| --- | --- | --- |
| Throughput | Số record/byte xử lý mỗi giây | Consumer chậm nhất, disk/network |
| Latency | Thời gian từ input tới output tương ứng | Buffering, sort, batch size |
| CPU usage | Tỷ lệ CPU được dùng | Chờ I/O có thể khiến CPU thấp dù job chậm |
| Peak memory | Đỉnh RAM sử dụng | Mảng Bash, các buffer/hashtable |
| Process count | Số process được tạo | Gọi external mỗi record, parallel quá mức |
| Error rate | Số record/task thất bại | Retry, skip lỗi, status bị che |

Tăng batch size có thể **tăng throughput** nhưng cũng làm **tăng latency** của record đầu nếu chương trình đợi đủ lô. Thêm worker có thể tăng tốc khi công việc độc lập, nhưng làm tràn rate limit hoặc bộ nhớ khi không kiểm soát.

### 13.2. Terminal output có thể là nút thắt

~~~bash
while IFS= read -r line; do
    printf '%s\n' "$line"
done < './huge.log'
~~~

Nếu in hàng triệu dòng vào terminal, thời gian render của terminal/log collection có thể chiếm phần lớn. Đừng so sánh không công bằng một script in ra màn hình với một lệnh khác chuyển đầu ra vào <code>/dev/null</code>. Khi benchmark, giữ **cùng đích stdout** và cùng lượng output mong muốn.

## 14. PowerShell: vòng lặp object và vòng lặp text cũng có chi phí

PowerShell có mô hình pipeline **đối tượng**, khác Unix pipeline chủ yếu truyền byte giữa các chương trình ngoài. Điều đó giúp lọc theo thuộc tính mà không phải parse cột văn bản, nhưng không có nghĩa mỗi lần <code>ForEach-Object</code> đều miễn phí.

### 14.1. Đọc từng dòng với Get-Content

~~~powershell
Get-Content -LiteralPath './app.log' |
    ForEach-Object {
        if ($_ -like '*ERROR*') {
            $_
        }
    }
~~~

Ở đây <code>Get-Content</code> phát từng chuỗi dòng (theo ngữ nghĩa thông thường của cmdlet), còn <code>ForEach-Object</code> chạy script block cho từng giá trị.

Cách viết này dễ tùy chỉnh, nhưng với nhiều triệu dòng, chi phí xây dựng và truyền **đối tượng PowerShell** cùng việc gọi script block có thể đáng kể.

Với nhiệm vụ **tìm chuỗi cố định**, dùng cmdlet phù hợp:

~~~powershell
Select-String -LiteralPath './app.log' -Pattern 'ERROR' -SimpleMatch -CaseSensitive |
    ForEach-Object { $_.Line }
~~~

<code>Select-String</code> trả đối tượng <code>MatchInfo</code>; <code>$_.Line</code> lấy nội dung dòng khớp. Cần xét cùng quy ước case sensitivity, encoding và newline trước khi tuyên bố kết quả tương đương <code>grep</code>. Trên Windows PowerShell 5.1 và PowerShell 7, mặc định encoding cũng có thể khác.

**Điểm quan trọng:** <code>Select-String</code> không biến mọi bài toán vòng lặp thành bài toán tối ưu, nhưng nó giảm việc viết một script block so khớp thủ công trên mỗi record trong nhiều tình huống. Đo với dữ liệu thật.

### 14.2. Đối tượng có cấu trúc: không chuyển thành text rồi parse lại

Giả sử bạn đang lọc process theo thuộc tính:

~~~powershell
Get-Process |
    Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, Id, CPU
~~~

Ở đây PowerShell làm việc với thuộc tính có kiểu của object (nếu thuộc tính CPU có giá trị). Không nên:

~~~powershell
# Khong nen: tao bang text roi parse lai vi tri cot.
# Get-Process | Format-Table | Out-String | ...
~~~

Bảng format dành cho **hiển thị**, không phải giao thức dữ liệu chuẩn. Với dữ liệu có cấu trúc, ưu tiên giữ object và thuộc tính cho đến bước xuất CSV/JSON hoặc ghi log cuối cùng.

### 14.3. Get-Content -Raw có thể tăng RAM đáng kể

~~~powershell
$text = Get-Content -LiteralPath './huge.log' -Raw
~~~

<code>-Raw</code> đưa toàn bộ nội dung text thành **một chuỗi lớn**. Nếu bạn chỉ lọc vài dòng trong file rất lớn, cách này có thể làm tăng bộ nhớ đỉnh không cần thiết.

So sánh:

| Cách đọc | Hành vi | Khi nên cân nhắc |
| --- | --- | --- |
| <code>Get-Content file</code> | Thường phát từng dòng | Streaming log/text |
| <code>Get-Content file -Raw</code> | Một chuỗi lớn | Cần toàn bộ tài liệu để parser/regex tương ứng |
| <code>Get-Content file -ReadCount N</code> | Nhóm dòng theo batch | Giảm overhead pipeline object khi logic hỗ trợ |
| <code>[IO.File]::ReadLines(...)</code> | .NET enumerator duyệt dòng lười | Trường hợp cần kiểm soát/đo hiệu năng riêng |
| <code>Import-Csv file</code> | Parse CSV thành object | Dữ liệu CSV có schema |
| <code>ConvertFrom-Json</code> | Parse JSON text thành object | JSON phù hợp; cần xét kích thước bộ nhớ |

Không khẳng định mọi cách đọc trả byte giống nhau: các cmdlet text thường **giải mã encoding và xử lý dấu kết thúc dòng**. Với binary, phải dùng byte stream/API riêng.

## 15. PowerShell -ReadCount và các chiến lược giảm overhead

Trong PowerShell, <code>Get-Content -ReadCount</code> có thể giảm số lượt pipeline truyền từng dòng riêng lẻ khi nhận nhiều dòng cùng một lần.

~~~powershell
Get-Content -LiteralPath './app.log' -ReadCount 1000 |
    ForEach-Object {
        foreach ($line in $_) {
            if ($line.Contains('ERROR')) {
                $line
            }
        }
    }
~~~

- <code>-ReadCount 1000</code> yêu cầu lấy các dòng thành những nhóm theo thông số, thay vì một object cho từng dòng ở ranh giới pipeline.
- Bên trong, <code>foreach</code> xử lý từng phần tử của lô bằng ngữ nghĩa PowerShell.
- Dữ liệu vẫn có thể xuất dần theo lô, không cần giữ toàn bộ file.
- Batch size quá lớn làm tăng bộ nhớ tạm và **độ trễ** trước khi lô được đưa sang chặng sau.

Cần thử đúng **phiên bản PowerShell**. Một số khác biệt của xử lý pipeline array và <code>-ReadCount</code> phụ thuộc cách cmdlet triển khai; hãy kiểm tra số record/giá trị trả ra chứ không chỉ nhìn thời gian.

### 15.1. Dùng vòng foreach khi đã có collection

~~~powershell
$items = 1..1000

foreach ($item in $items) {
    $square = $item * $item
}
~~~

Khi dữ liệu đã nằm trong một collection nhỏ/vừa, <code>foreach</code> dạng câu lệnh có thể có overhead thấp hơn việc đẩy từng item qua script block của <code>ForEach-Object</code>. Nhưng việc **đưa toàn bộ file lớn vào <code>$items</code>** chỉ để dùng <code>foreach</code> lại có thể gây áp lực bộ nhớ.

Tối ưu là cân bằng *khối lượng công việc*, *cách nhận dữ liệu* và *kiểu dữ liệu*, không phải thay mọi <code>ForEach-Object</code> thành <code>foreach</code> một cách máy móc.

### 15.2. .NET ReadLines khi cần một enumerable streaming

Một lựa chọn trong PowerShell có .NET phù hợp:

~~~powershell
$path = (Resolve-Path -LiteralPath './app.log').ProviderPath

foreach ($line in [System.IO.File]::ReadLines($path)) {
    if ($line.Contains('ERROR')) {
        Write-Output $line
    }
}
~~~

<code>ReadLines</code> đọc dần từng dòng thay vì trả một mảng chứa tất cả các dòng như <code>ReadAllLines</code>. Tuy nhiên:

- Encoding mặc định và quy tắc giải mã cần đúng với file.
- Mỗi lần <code>Write-Output</code> vẫn đi qua PowerShell output pipeline.
- Các dòng rất dài hoặc logic giữ kết quả vẫn có thể tốn RAM.
- Việc gọi API .NET trực tiếp giảm một số tầng cmdlet nhưng cũng tăng yêu cầu bảo trì/kiểm thử.

Khi file cần encoding đặc biệt, hãy dùng overload và encoding phù hợp với runtime hoặc một parser chuyên biệt. Không coi ReadLines là lựa chọn luôn nhanh nhất mà không đo.

## 16. PowerShell -Parallel: song song hóa có thể tăng overhead

PowerShell 7 có:

~~~powershell
1..8 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 200
    "Processed $_"
} -ThrottleLimit 4
~~~

Điều này cho phép xử lý nhiều **item** trong các runspace song song theo mức giới hạn. Nhưng:

- Windows PowerShell 5.1 không có <code>ForEach-Object -Parallel</code> như PowerShell 7.
- Khởi tạo/quản lý runspace có chi phí; mỗi item quá nhỏ có thể **chậm hơn** vòng tuần tự.
- Thứ tự kết quả không mặc định giữ như thứ tự input.
- Dữ liệu chia sẻ, trạng thái mutable và ghi file phải được đồng bộ.
- Chạy quá nhiều job có thể làm tăng RAM, disk contention hoặc vượt rate limit của dịch vụ.
- Exception hoặc lỗi từng item cần được tổng hợp đúng, không chỉ xét item cuối.

**Đừng dùng <code>-Parallel</code> cho việc so sánh một chuỗi vài ký tự trên mỗi dòng log**. Đó là trường hợp nên dùng bộ lọc một pass như <code>Select-String</code> hoặc một chương trình chuyên dụng.

Song song hóa có thể đáng giá nếu mỗi item là một tác vụ **độc lập, đủ nặng** như kiểm tra một file lớn, xử lý ảnh hoặc gọi một dịch vụ chịu được mức concurrency được chọn.

### 16.1. PowerShell cmdlet pipeline thông thường không mặc nhiên chạy đa luồng

~~~powershell
1..5 |
    ForEach-Object { $_ * 2 } |
    Where-Object { $_ -gt 5 }
~~~

Đây là pipeline đối tượng. Mặc dù dữ liệu có thể được chuyển từng item qua các chặng, nó **không tự tạo các worker chạy song song** trên nhiều lõi. Không áp dụng trực tiếp mô hình “mỗi dấu pipe là một tiến trình độc lập” của các external commands trong Bash cho mọi cmdlet PowerShell.

## 17. Đo hiệu năng công bằng và có thể lặp lại

Chỉ thay code khi có bằng chứng. Một benchmark tốt cần đo **cùng output, cùng input và cùng điều kiện**.

### 17.1. Tạo dữ liệu thử nghiệm có kiểm soát

Trên Unix có <code>awk</code> và <code>mktemp</code>:

~~~bash
bench_dir=$(mktemp -d) || exit 1
bench_file="$bench_dir/sample.log"

awk 'BEGIN {
    for (i = 1; i <= 100000; i++) {
        if (i % 10 == 0)
            printf "ERROR item=%d\n", i
        else
            printf "INFO item=%d\n", i
    }
}' > "$bench_file"

wc -l < "$bench_file"
~~~

Dữ liệu có **100.000 dòng**, trong đó mỗi dòng thứ mười bắt đầu bằng ERROR. File được tạo trong thư mục tạm riêng, không đè lên log thật.

**Lưu ý:** đây là dữ liệu ASCII ngắn, không đại diện cho mọi log Unicode/CSV hoặc record dài. Mục đích là làm phép thử có thể tái lập, không đưa ra kết luận hiệu năng phổ quát.

### 17.2. So sánh vòng lặp Bash builtin với grep

~~~bash
time (
    count=0
    while IFS= read -r line; do
        if [[ $line == *ERROR* ]]; then
            count=$((count + 1))
        fi
    done < "$bench_file"
    printf '%s\n' "$count"
)
~~~

~~~bash
time grep -cF 'ERROR' "$bench_file"
~~~

Cả hai cùng có mục tiêu đếm **số dòng chứa ERROR**, kỳ vọng là 10.000. Một số khác biệt cần lưu ý:

- Bash case-sensitive pattern và <code>grep -F</code> thường phân biệt hoa/thường; để so sánh nhất quán, dùng locale và dữ liệu thích hợp.
- Trên dữ liệu mẫu đã tạo, dòng cuối có newline; nếu file thật không có newline cuối, cần xem lại vòng lặp để giữ record cuối.
- Hai lệnh nên chạy trong cùng môi trường, cùng file, không đo một bên qua ổ mạng và bên kia qua cache nóng.
- Lặp lại vài lần và xem **khoảng biến động**, không diễn giải quá mức một kết quả đơn lẻ.

### 17.3. Benchmark cách tồi để minh họa overhead per-process

Với **một tập nhỏ hơn**, ví dụ vài trăm dòng, có thể so sánh trường hợp gọi grep từ từng vòng:

~~~bash
head -n 300 "$bench_file" |
    while IFS= read -r line; do
        printf '%s\n' "$line" | grep -qF 'ERROR'
    done
~~~

Đây là ví dụ **để nhận ra chi phí**, không phải giải pháp khuyến nghị. Nó khởi chạy nhiều <code>grep</code> nhỏ, và exit status của vòng lặp cuối chưa nói rõ có bao nhiêu dòng khớp.

Không cần chạy kiểu này trên toàn bộ hàng triệu dòng chỉ để chứng minh một thiết kế tốn quá nhiều process.

### 17.4. PowerShell Measure-Command

~~~powershell
Measure-Command {
    $matches = @(
        Get-Content -LiteralPath './app.log' |
            Where-Object { $_ -like '*ERROR*' }
    )
    $count = $matches.Count
}
~~~

Câu lệnh trên **nạp toàn bộ kết quả khớp vào mảng**, nên đang đo cả chi phí giữ dữ liệu, không phải chỉ thời gian của bộ lọc streaming. Nếu cần đo một cách khác, phải thiết kế đúng **cùng tác dụng**:

~~~powershell
Measure-Command {
    $matches = @(
        Select-String -LiteralPath './app.log' -SimpleMatch -CaseSensitive -Pattern 'ERROR'
    )
    $count = $matches.Count
}
~~~

Hai ví dụ đều đếm số phần tử khớp, nhưng so sánh vẫn chịu ảnh hưởng encoding/case/định dạng. Muốn đánh giá RAM, hãy đo riêng **peak working set** hoặc quan sát công cụ hệ thống; <code>Measure-Command</code> chỉ báo thời gian.

### 17.5. Những sai lầm benchmark thường gặp

- So một lệnh ghi file với một lệnh bỏ toàn bộ stdout.
- So regex với fixed string nhưng bỏ qua khác biệt ngữ nghĩa.
- Đo trong terminal đang in hàng triệu dòng rồi quy lỗi cho parser.
- Chạy một lần duy nhất, không xét I/O cache, antivirus, OS scheduling.
- Bỏ qua thời gian tạo dữ liệu, startup hoặc cleanup khi workflow thực tế phải làm các bước đó.
- Chỉ so thời gian và quên xác minh số bản ghi, checksum, thứ tự.
- Tăng số worker nhưng không đo memory/rate limit và error rate.

**Thứ tự đúng:** tạo dữ liệu kiểm thử → xác định kết quả kỳ vọng → đo baseline → thay một yếu tố → đo lại → đối chiếu độ đúng và mã thoát.

## 18. Không để tối ưu làm che lỗi pipeline

Một pipeline Bash chỉ đọc exit status của chặng cuối theo mặc định có thể **bỏ qua lỗi ở các chặng trước**.

~~~bash
false | true
printf 'Default pipeline status: %s\n' "$?"
~~~

Thông thường kết quả là 0. Khi xử lý hàng triệu record, một producer lỗi giữa chừng có thể khiến consumer nhận **dữ liệu thiếu** nhưng vẫn thành công và ghi ra một file đầu ra có vẻ hợp lệ.

### 18.1. pipefail giúp quan sát lỗi từ chặng trước

~~~bash
(
    set -o pipefail

    false | true
    rc=$?
    printf 'With pipefail: %s\n' "$rc"
)
~~~

Với <code>pipefail</code>, status là mã khác 0 của chặng thất bại ngoài cùng bên phải, hoặc 0 nếu tất cả chặng thành công.

Nếu muốn xem status từng chặng:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Producer=%s Consumer=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Sao chép <code>PIPESTATUS</code> ngay sau pipeline.** Một <code>printf</code> hoặc lệnh shell khác chạy xen vào có thể làm nó thay đổi.

### 18.2. set -e không phải công cụ chẩn đoán hoàn chỉnh

<code>set -e</code> có ngoại lệ trong <code>if</code>, danh sách điều kiện, pipeline và nhiều ngữ cảnh khác. Khi muốn xử lý lỗi rõ ràng:

~~~bash
(
    set -o pipefail

    if grep -F 'ERROR' './app.log' | sort > './errors.txt'; then
        printf 'Pipeline completed\n'
    else
        rc=$?
        printf 'Pipeline returned %s\n' "$rc" >&2
    fi
)
~~~

**Chú ý:** <code>grep</code> thường trả 1 khi không có dòng khớp; với policy “không có ERROR là tốt”, script phải phân biệt trường hợp đó với lỗi đọc file. Cũng cần lưu ý <code>errors.txt</code> có thể bị ghi dở nếu pipeline thất bại; khi xuất dữ liệu quan trọng, hãy dùng file tạm có kiểm soát rồi công bố sau khi validate.

### 18.3. SIGPIPE khi consumer dừng sớm

~~~bash
(
    set -o pipefail
    yes | head -n 3
    rc=$?
    printf 'Status=%s\n' "$rc"
)
~~~

Khi <code>head</code> lấy đủ dữ liệu rồi đóng pipe, producer có thể gặp **SIGPIPE** và trả status khác 0. Đây có thể là kết thúc sớm có chủ đích; không nên xóa mọi mã lỗi để tránh trường hợp này. Hãy hiểu giao thức tiêu thụ dữ liệu và chính sách nghiệp vụ của pipeline.

Không chạy <code>yes</code> đơn lẻ, vì nó tạo dữ liệu vô hạn.

### 18.4. Batching và parallel cần chính sách lỗi riêng

Khi một lệnh <code>xargs</code>, worker pool hoặc PowerShell <code>-Parallel</code> chạy nhiều tác vụ:

- Một tác vụ có thể thất bại trong khi các tác vụ khác thành công.
- Đầu ra giữa các worker có thể đến không theo thứ tự.
- Một số chương trình dừng ngay khi một phần tử lỗi; chương trình khác tiếp tục.
- Kết quả có thể là tập thành công **một phần**.

Cần xác định có chấp nhận thành công một phần hay không, cách retry idempotent và cách tổng hợp các mã thoát. Không coi việc một file output tồn tại là bằng chứng toàn bộ tác vụ đã thành công.

## 19. Quy trình quyết định: dùng shell loop, công cụ native hay một chương trình chuyên dụng?

Hãy trả lời các câu hỏi theo thứ tự sau trước khi bắt đầu tối ưu:

~~~mermaid
flowchart TD
    A["Cần xử lý tập dữ liệu lớn"] --> B{"Dữ liệu có framing/schema rõ?"}
    B -->|Không| C["Xác định encoding, record boundary, parser"]
    B -->|Có| D{"Phép toán chỉ lọc/biến đổi đơn giản?"}
    C --> D
    D -->|Có| E["Dùng grep, awk, sed, parser/CLI phù hợp"]
    D -->|Không| F{"Mỗi item có tác vụ độc lập và đủ nặng?"}
    F -->|Có| G["Batch, xargs/worker pool, concurrency giới hạn"]
    F -->|Không| H["Streaming loop hoặc ngôn ngữ có cấu trúc"]
    E --> I["Benchmark + xác minh dữ liệu/exit status"]
    G --> I
    H --> I
    I --> J{"Có đúng, nhanh và ổn định?"}
    J -->|Chưa| K["Phân tích bottleneck, thuật toán, I/O, memory"]
    K --> D
    J -->|Rồi| L["Đưa vào CI với giám sát và hợp đồng lỗi"]
~~~

### 19.1. Khi nào vòng lặp shell vẫn là lựa chọn tốt?

Một vòng lặp Bash/PowerShell có thể hợp lý khi:

- Chỉ xử lý **vài chục/vài trăm tác vụ điều phối** thay vì hàng triệu record.
- Mỗi bước cần gọi một chuỗi thao tác khác nhau và phải kiểm tra trạng thái giữa các bước.
- Logic tập trung vào **quyết định điều kiện, đường dẫn, môi trường, retry và logging**, không phải tính toán dữ liệu từng byte.
- Mỗi record có tác vụ riêng tương đối nặng nên overhead shell nhỏ so với tổng công việc.
- Cần thao tác streaming đơn giản mà một chương trình native/parser không có sẵn, và kết quả đo cho thấy đã đủ nhanh.
- Độ rõ ràng và tính dễ bảo trì quan trọng hơn một cải thiện rất nhỏ không đáng kể.

Ví dụ phù hợp:

~~~bash
for environment in dev staging production; do
    printf 'Kiem tra config cho %s\n' "$environment"
    # Thuc hien mot tac vu dieu phoi co kiem tra status.
done
~~~

Có ba môi trường cần điều phối; “tối ưu” bằng cách tạo một executable riêng để chạy vòng lặp ba lần không mang nhiều giá trị.

### 19.2. Khi nào nên chuyển sang công cụ chuyên dụng?

Nếu script thực hiện hàng triệu lần:

- So khớp chuỗi hoặc regex.
- Cắt trường, thống kê tổng/nhóm, chuyển đổi các dòng.
- Parse JSON/CSV/XML có cấu trúc.
- Tìm giao của hai tập dữ liệu lớn.
- Chuyển đổi định dạng, nén, giải nén hoặc sắp xếp.

hãy cân nhắc dùng chương trình tối ưu cho nhiệm vụ đó, streaming parser hoặc một ngôn ngữ xử lý dữ liệu với kiểu dữ liệu và cấu trúc phù hợp.

**Không phải lúc nào native process cũng nhanh hơn**: một chương trình mới cho mỗi phần tử có thể chậm hơn vòng Bash builtin; lợi ích đến khi một chương trình xử lý **cả luồng/lô** hiệu quả.

### 19.3. Khi nào cần một hệ thống khác thay vì script một máy?

Khi dữ liệu quá lớn so với một máy, có thể cần:

- Xử lý theo **partition/chunk** với kiểm tra kết quả.
- Hàng đợi công việc với retry và idempotency.
- Công cụ xử lý streaming được thiết kế cho throughput cao.
- Database/SQL engine để join, group và index thay vì quét đi quét lại text file.
- Điều phối phân tán khi CPU, RAM hoặc disk của một host không còn đáp ứng.

Đừng biến một script shell thành hệ thống điều phối phân tán bằng cách thêm thật nhiều dấu <code>&amp;</code> nếu chưa có cơ chế timeout, giám sát, dừng/hủy và thu lỗi.

## 20. Bài tập thực hành có đáp án định hướng

### Bài 1. Đếm dòng ERROR theo hai cách

Giả sử file <code>app.log</code> gồm nhiều dòng. So sánh:

~~~bash
count=0
while IFS= read -r line || [[ -n $line ]]; do
    [[ $line == *ERROR* ]] && count=$((count + 1))
done < './app.log'
printf '%s\n' "$count"
~~~

với:

~~~bash
grep -cF 'ERROR' './app.log'
~~~

**Yêu cầu:** hai cách đo số dòng khớp nào có thể nhanh hơn trên file lớn? Khi nào kết quả có thể khác?

**Đáp án định hướng:** grep một lần thường giảm overhead interpreter. Cần đảm bảo cùng case sensitivity/locale và cách xử lý byte, kể cả trường hợp dữ liệu nhị phân hoặc record dài; grep có mã 1 khi không khớp dù vẫn có thể xuất số 0.

### Bài 2. Vì sao một million grep là thiết kế kém?

~~~bash
while IFS= read -r line; do
    printf '%s\n' "$line" | grep -qF 'ERROR'
done < './huge.log'
~~~

**Câu hỏi:** nếu file có một triệu dòng, có thể phát sinh bao nhiêu lời gọi grep? Dòng cuối không có LF có được xử lý không?

**Đáp án:** thường tới khoảng **một triệu lần gọi grep**; mẫu <code>read</code> này còn có thể bỏ qua dòng cuối không kết thúc LF. Dùng grep một lần hoặc vòng builtin phù hợp sẽ rõ và ít overhead hơn.

### Bài 3. mapfile và dữ liệu hàng chục GB

~~~bash
mapfile -t records < './huge.log'
~~~

**Câu hỏi:** vì sao lệnh có thể làm tăng đáng kể RAM? Có phải mọi dòng log đều vừa vào bộ nhớ được không?

**Đáp án:** toàn bộ dòng được lưu thành các phần tử mảng Bash với overhead riêng; số lượng record và kích thước mỗi dòng đều làm RAM tăng. Streaming hoặc công cụ native là lựa chọn tốt hơn khi không cần truy cập ngẫu nhiên tất cả record.

### Bài 4. Phân biệt subshell với vòng lặp đọc file

~~~bash
count=0
printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done
printf '%s\n' "$count"
~~~

**Câu hỏi:** vì sao <code>count</code> có thể vẫn bằng 0? Cách nào tránh phụ thuộc cấu hình <code>lastpipe</code>?

**Đáp án:** chặng <code>while</code> của pipeline Bash thông thường chạy trong subshell; giá trị sửa bên trong không tự quay lại shell cha. Đọc từ file bằng redirect hoặc để pipeline tự xuất một kết quả rồi thu nhận có hợp đồng.

### Bài 5. Tên file chứa newline

Một tên file Unix chứa newline. Vì sao:

~~~bash
find ./data -type f | while IFS= read -r name; do
    printf '%s\n' "$name"
done
~~~

có thể sai? Hãy đề xuất cách không mất ranh giới bản ghi.

**Đáp án:** newline xuất hiện trong tên bị hiểu là dấu phân cách record. Dùng <code>find -print0</code> kết hợp <code>read -r -d ''</code>, hoặc <code>find -exec</code> để không parse tên file qua dòng.

### Bài 6. Batching không chỉ là tăng tốc

~~~bash
find ./data -type f -name '*.txt' -exec my_tool {} +
~~~

**Câu hỏi:** điều kiện nào cần kiểm tra trước khi đổi từ <code>-exec my_tool {} \;</code> sang dạng <code>+</code>?

**Đáp án:** <code>my_tool</code> phải chấp nhận nhiều đối số file, output phải có nghĩa tương đương, lỗi từng file được báo đủ, không phụ thuộc thứ tự và không ghi đè chung ngoài ý muốn. Nếu chương trình chỉ chấp nhận một file mỗi lần, không thể đổi chỉ để tăng tốc.

### Bài 7. PowerShell -Raw so với -ReadCount

~~~powershell
$all = Get-Content -LiteralPath './huge.log' -Raw
~~~

và:

~~~powershell
Get-Content -LiteralPath './huge.log' -ReadCount 500 |
    ForEach-Object {
        foreach ($line in $_) {
            if ($line.Contains('ERROR')) { $line }
        }
    }
~~~

**Câu hỏi:** cách nào có nguy cơ giữ toàn bộ file trong RAM? Cách nào phát dữ liệu theo lô? Giá trị 500 có tự tối ưu cho mọi workload không?

**Đáp án:** <code>-Raw</code> tạo chuỗi lớn. <code>-ReadCount 500</code> xử lý theo lô và có thể giảm overhead khi logic đúng; kích thước lô phải đo và cân bằng latency/bộ nhớ.

### Bài 8. PowerShell -Parallel có luôn tốt hơn không?

~~~powershell
1..10000 | ForEach-Object -Parallel {
    $_ * 2
} -ThrottleLimit 8
~~~

**Câu hỏi:** vì sao có thể chậm hơn phiên bản tuần tự? Đầu ra có giữ thứ tự không?

**Đáp án:** mỗi phép nhân rất nhỏ, overhead lập lịch/runspace có thể vượt chi phí xử lý. Thứ tự kết quả giữa các worker không được bảo đảm; dùng xử lý tuần tự hoặc các phép biến đổi vectorized/chuyên biệt khi phù hợp.

### Bài 9. Lỗi producer bị che

~~~bash
false | true
echo "$?"
~~~

**Câu hỏi:** vì sao trạng thái thường bằng 0? Cần gì để thấy mã của chặng đầu?

**Đáp án:** mặc định status pipeline là chặng cuối; lưu <code>PIPESTATUS</code> ngay sau pipeline, hoặc bật <code>set -o pipefail</code> trong phạm vi được kiểm soát.

### Bài 10. Chọn cách xử lý dữ liệu

Cho bốn nhiệm vụ:

| Nhiệm vụ | Hướng nên ưu tiên |
| --- | --- |
| Lọc một chuỗi cố định trên hàng triệu dòng | <code>grep -F</code> hoặc bộ lọc chuyên dụng một pass |
| Đọc JSON có object trải nhiều dòng | Parser JSON, không split bằng newline |
| Chạy một công cụ kiểm tra độc lập cho 100 file lớn | Batch/parallel giới hạn nếu công cụ và tài nguyên phù hợp |
| Nạp ba file cấu hình nhỏ trước khi chạy một job | Vòng lặp shell tuần tự với status/log rõ ràng |

**Giải thích:** lựa chọn dựa trên cấu trúc dữ liệu, chi phí mỗi record, tính độc lập, tài nguyên và hợp đồng kết quả, không chỉ số dòng trong file.

## 21. Ví dụ thực tế: xử lý log lớn và công bố kết quả an toàn

Giả sử yêu cầu là **đếm số dòng log bắt đầu bằng <code>ERROR</code>**, xuất một báo cáo và không công bố kết quả bị ghi dở khi có lỗi.

Một Bash script minh họa:

~~~bash
#!/usr/bin/env bash

input='./app.log'
out_dir='./reports'
final="$out_dir/error-count.txt"

if [[ ! -r $input ]]; then
    printf 'Cannot read input: %s\n' "$input" >&2
    exit 2
fi

mkdir -p -- "$out_dir" || exit 2

temp=$(mktemp "$out_dir/.error-count.XXXXXX") || exit 2
trap 'rm -f -- "$temp"' EXIT

if awk '
    /^ERROR([[:space:]]|$)/ { total++ }
    END { printf "ERROR_LINES=%d\n", total }
' "$input" > "$temp"; then
    if mv -- "$temp" "$final"; then
        trap - EXIT
        printf 'Report ready: %s\n' "$final"
        exit 0
    else
        rc=$?
        printf 'Cannot publish report: %s\n' "$rc" >&2
        exit "$rc"
    fi
else
    rc=$?
    printf 'Cannot analyze log: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Các chi tiết đáng chú ý:

1. Chương trình **<code>awk</code> xử lý cả luồng**; Bash không mở một process theo từng dòng.
2. Đầu vào và các đường dẫn được quote, còn <code>--</code> dùng khi tiện ích hỗ trợ để tránh tên file bị hiểu thành tùy chọn.
3. File tạm được tạo trong cùng thư mục output để thao tác đổi tên sau đó có thể phù hợp với cơ chế **rename trong cùng filesystem**.
4. Script chỉ công bố báo cáo sau khi <code>awk</code> trả thành công. Nếu <code>awk</code> lỗi khi đọc, output tạm được xóa bởi trap.
5. File không chứa dòng ERROR vẫn tạo <code>ERROR_LINES=0</code>: đây là **kết quả nghiệp vụ hợp lệ**, không bị nhầm với lỗi grep “không có match”.
6. Mã lỗi khi đọc, tạo thư mục hoặc công bố báo cáo được trả tới caller.
7. Script ghi log trạng thái sang stdout/stderr theo hợp đồng đơn giản; nếu cần stdout chỉ chứa machine-readable output, nên đưa thông báo tiến độ tới stderr.

**Điều kiện triển khai:** ví dụ dành cho Bash và các tiện ích Unix tương ứng; nó sẽ tạo thư mục <code>reports</code> và có thể **thay thế file báo cáo cũ** nếu đã tồn tại. Chỉ chạy trong thư mục thử nghiệm hoặc môi trường đã được cho phép. Với yêu cầu độ bền rất cao (crash consistency, fsync, nhiều writer đồng thời), phải thiết kế thêm cơ chế khóa và đồng bộ ghi; một lần <code>mv</code> không tự giải quyết mọi vấn đề đó.

### 21.1. Khi kết quả chính là dữ liệu có cấu trúc

Nếu log là JSON/NDJSON, không nên dùng regex <code>^ERROR</code>. Hãy đưa phép lọc vào một JSON parser có schema rõ ràng, hoặc viết một chương trình streaming tạo báo cáo chính xác. **Đúng dữ liệu trước, tối ưu sau.**

### 21.2. PowerShell phiên bản nhỏ gọn

Nếu chỉ cần đếm dòng chứa chuỗi cố định và file text không quá phức tạp:

~~~powershell
$inputPath = (Resolve-Path -LiteralPath './app.log').ProviderPath
$count = [long]0

foreach ($line in [System.IO.File]::ReadLines($inputPath)) {
    if ($line.Contains('ERROR')) {
        $count++
    }
}

[pscustomobject]@{
    Path = $inputPath
    MatchedLines = $count
}
~~~

Đây là ví dụ **không sinh process trên mỗi dòng** và không giữ toàn bộ dòng trong một mảng. Đối tượng kết quả có thể được dùng tiếp trong PowerShell hoặc serialize sang CSV/JSON. Giải mã text theo encoding mà runtime áp dụng, và phép <code>Contains</code> có tính phân biệt hoa/thường; nếu file dùng định dạng/encoding khác, cần dùng parser/encoding phù hợp.

## 22. Checklist khi xử lý dữ liệu lớn bằng shell

- **Xác định đúng cấu trúc bản ghi:** dòng LF, tên file NUL, CSV, JSON/NDJSON hay binary?
- **Giảm chi phí trên mỗi record:** tránh khởi chạy executable và pipeline riêng ở từng vòng khi có công cụ xử lý cả luồng.
- **Chọn thuật toán trước khi vi chỉnh:** tránh quét lại file B cho từng dòng A nếu có phương án tập hợp/join hiệu quả.
- **Ưu tiên streaming khi không cần toàn bộ dữ liệu:** không dùng <code>mapfile</code>, <code>Get-Content -Raw</code> hoặc mảng khổng lồ theo thói quen.
- **Giữ giới hạn bộ nhớ rõ ràng:** tính tới bản ghi cực dài, table lớn, bộ nhớ của công cụ sort và parser.
- **Bảo toàn ranh giới dữ liệu:** dùng <code>IFS= read -r</code>, xử lý dòng cuối thiếu LF, <code>find -print0</code>/<code>xargs -0</code>, quoting.
- **Không parse định dạng phức tạp bằng split tùy tiện:** CSV/JSON cần parser đúng schema.
- **Batch khi công cụ hỗ trợ nhiều input:** không tự đổi hợp đồng từ một item/lần thành nhiều item/lần nếu tác dụng phụ khác.
- **Chỉ parallel khi có lợi và kiểm soát:** giới hạn worker, theo dõi CPU/I/O/RAM, thứ tự output, rate limit và lỗi từng task.
- **Không cho data thành code:** tránh <code>eval</code>, <code>Invoke-Expression</code> và chuỗi lệnh ghép từ input.
- **Đọc đúng exit status:** Bash <code>$?</code>, <code>PIPESTATUS</code>/<code>pipefail</code>; PowerShell native <code>$LASTEXITCODE</code>.
- **Tách stdout và stderr:** không để log chẩn đoán phá dữ liệu JSON/CSV hoặc binary pipeline.
- **So sánh cùng kết quả:** đo thời gian, memory, throughput, latency và **tính đúng** trên cùng input.
- **Kiểm tra ca biên:** file rỗng, không match, newline cuối thiếu, Unicode, đường dẫn chứa newline, lỗi đọc, SIGPIPE.
- **Định nghĩa cách công bố kết quả:** tránh coi file output ghi dở là báo cáo hoàn chỉnh.
- **Thử trên đúng môi trường:** Bash và PowerShell có mô hình pipeline khác nhau; bản PowerShell và encoding cũng có thể khác.

---

**Ghi nhớ:** Vòng lặp shell hữu ích để **điều phối tác vụ và áp quyết định theo điều kiện**, nhưng với dữ liệu lớn, chi phí thực thi trên mỗi record, đặc biệt **tạo tiến trình ngoài mỗi lần lặp**, có thể trở thành nút thắt nghiêm trọng. Đừng giải quyết bằng cách nạp mọi thứ vào RAM hoặc tăng vô hạn số job song song. Hãy bắt đầu từ **định dạng và thuật toán**, chọn bộ lọc/parser native hoặc xử lý theo lô khi phù hợp, giữ streaming và ranh giới dữ liệu đúng, đồng thời kiểm tra mã thoát và tính toàn vẹn đầu ra. Trong PowerShell, pipeline đối tượng và runspace song song có chi phí khác với Bash, nên vẫn phải đo thực tế trước khi tối ưu.
