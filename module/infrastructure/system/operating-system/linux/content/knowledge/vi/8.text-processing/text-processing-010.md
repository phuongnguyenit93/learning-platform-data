# Xây dựng pipeline phân tích nhật ký từ nhiều tệp

## Mục tiêu và phạm vi

Một sự cố Linux thường để lại dữ liệu ở nhiều tệp log: nhiều máy, nhiều tiến trình hoặc nhiều bản luân chuyển. Muốn thống kê đúng, bạn cần xác định tập đầu vào, định dạng, thời gian và đơn vị đang đếm. Một pipeline chạy không báo lỗi vẫn có thể bỏ sót tệp, đếm sai trường hoặc mất dấu vết về nguồn.

Sau bài học, bạn có thể:

- Chuyển câu hỏi điều tra thành các bước chọn nguồn, đọc, kiểm tra, lọc và tổng hợp.
- Giữ tên tệp và số dòng để truy lại bản ghi gốc.
- Phân biệt lỗi thực thi với bản ghi không đúng định dạng.
- Lọc theo trường và cửa sổ thời gian có giả định rõ ràng.
- Đếm bản ghi theo host, dịch vụ và thông điệp mà không tự loại sự kiện lặp.
- Kiểm chứng kết quả bằng phép đối chiếu số lượng ở từng bước.

Bài dùng Bash cùng find, xargs, awk, sort, cut và uniq trên Ubuntu. Dữ liệu thực hành là giả lập, được tạo trong một thư mục mới. Không cần đọc log đặc quyền, dừng dịch vụ hoặc sửa log thật.

## 1. Bắt đầu bằng câu hỏi cụ thể

Giả sử cần trả lời:

> Trong khoảng từ 10:00:00 UTC đến trước 10:04:00 UTC ngày 10-01-2026, có bao nhiêu bản ghi ERROR hợp lệ, tập trung ở host và dịch vụ nào?

Đây là khoảng nửa mở:

~~~text
[2026-01-10T10:00:00Z, 2026-01-10T10:04:00Z)
~~~

Có nhận bản ghi đúng thời điểm đầu, không nhận bản ghi đúng thời điểm cuối. Hai cửa sổ liền nhau dùng quy tắc này không tự đếm trùng bản ghi ở ranh giới.

Trước khi chạy lệnh, cần xác định:

| Câu hỏi | Điều cần ghi nhận |
|---|---|
| Nguồn nào thuộc phạm vi? | Thư mục, mẫu tên, bản current/rotated, quyền đọc |
| Một bản ghi là gì? | Một dòng hay một sự kiện nhiều dòng |
| Trường nào chứa mức log? | Không tìm ERROR tùy ý trong toàn nội dung |
| Timestamp có quy ước nào? | Múi giờ, độ chính xác, định dạng |
| Đang đếm cái gì? | Bản ghi log, sự kiện, request hay đối tượng khác |
| Dữ liệu sai định dạng xử lý ra sao? | Dừng, giữ riêng hoặc báo số lượng bị loại |
| Truy lại kết quả bằng gì? | Tệp nguồn, số dòng hoặc event ID |

Trong bài, tỷ lệ ERROR là tỷ lệ bản ghi log mang mức ERROR trong tập hợp lệ đã lọc. Nó không tự là tỷ lệ request thất bại: một request có thể sinh nhiều bản ghi hoặc không ghi đầy đủ mọi sự kiện.

## 2. Mô hình pipeline có điểm kiểm chứng

~~~text
Xác định tệp nguồn
      |
      v
Danh sách đường dẫn NUL
      |
      v
Đọc và kiểm tra từng bản ghi, giữ nguồn + số dòng
      |
      +--> Bản ghi REJECT và lý do
      |
      v
Bản ghi OK trong cửa sổ thời gian
      |
      +--> Dòng thời gian để đọc ngữ cảnh
      |
      +--> Đếm ERROR theo host/dịch vụ/thông điệp
      |
      v
Báo cáo kèm số lượng đầu vào, giới hạn và trạng thái chạy
~~~

Các tệp trung gian có định dạng rõ ràng giúp xem lại lý do một bản ghi được nhận hay bị loại. Sau khi các quy tắc đã được kiểm chứng, có thể tối ưu luồng cho khối lượng dữ liệu thực tế.

Mỗi bước cần trả lời hai vấn đề riêng:

- Công cụ có đọc và xử lý hết phạm vi được giao hay không?
- Dữ liệu đã đọc có đáp ứng quy tắc định dạng và câu hỏi phân tích hay không?

Một parser kết thúc thành công nhưng có bản ghi REJECT không đồng nghĩa dữ liệu hoàn toàn hợp lệ. Không thấy ERROR trong một tập đầu vào rỗng cũng không phải bằng chứng dịch vụ đang khỏe.

## 3. Chọn đúng tệp và giữ ranh giới tên

Tập nguồn phải có chủ đích. Mẫu tên quá rộng có thể đưa cả bản backup, kết quả phân tích cũ hoặc bản sao cùng dữ liệu vào phép đếm.

Ví dụ phạm vi gồm các tệp văn bản có đuôi .log và .log.1, không đi xuống thư mục con:

~~~bash
find "$log_root" -maxdepth 1 -type f \( -name '*.log' -o -name '*.log.1' \) -print0
~~~

Biến log_root phải là đường dẫn tuyệt đối đã biết và được phép đọc. Quote các mẫu để find xử lý, không để shell mở rộng từ thư mục hiện tại.

Tùy chọn -print0 dùng NUL phân cách tên; khi đưa qua xargs, phía đọc phải dùng -0. Cặp này bảo toàn dấu cách và newline trong tên ở tầng truyền danh sách. Tham khảo [GNU find manual page](https://manpages.debian.org/bookworm/findutils/find.1.en.html) và [GNU xargs manual page](https://manpages.debian.org/bookworm/findutils/xargs.1.en.html).

### Nguồn cần bộ đọc riêng

- Tệp nén không được đưa nguyên byte nén vào parser văn bản thường.
- Journal nhị phân cần công cụ đọc và xuất phù hợp, chẳng hạn cơ chế của journalctl.
- Traceback nhiều dòng cần quy tắc gom sự kiện trước khi đếm.
- Các định dạng khác nhau cần parser tương ứng hoặc bước chuẩn hóa đã xác định.

Đọc được byte chưa có nghĩa đã hiểu bản ghi. Bài thực hành dùng log văn bản thống nhất để làm rõ quy trình phân tích.

### Danh sách tên không phải snapshot nội dung

Lưu danh sách nguồn giúp biết đã chọn những đường dẫn nào. Nhưng tệp vẫn có thể được ghi thêm, xoay vòng hoặc thay thế sau khi liệt kê.

Với điều tra cần số liệu ổn định, dùng bản thu thập hoặc snapshot theo quy trình phù hợp, ghi thời điểm và giữ nguồn. Không lấy việc đã xem danh sách làm bằng chứng nội dung không đổi suốt lần chạy.

## 4. Quy ước dữ liệu thực hành

Mỗi dòng nguồn có đúng 5 trường TSV, ngăn bằng tab thật, không có header:

~~~text
timestamp<TAB>host<TAB>level<TAB>service<TAB>message
~~~

Các giả định:

1. Mỗi bản ghi nằm trọn trên một dòng, kết thúc theo LF trong dữ liệu mẫu.
2. Timestamp có dạng cố định YYYY-MM-DDTHH:MM:SSZ, cùng UTC và cùng độ chính xác giây.
3. Host và service là định danh ASCII gồm chữ, số, dấu chấm, gạch dưới hoặc gạch ngang.
4. Level thuộc INFO, WARN hoặc ERROR, giữ nguyên chữ hoa.
5. Message không rỗng, có thể có dấu cách nhưng không có tab hoặc newline nhúng.
6. Đường dẫn nguồn có thể chứa dấu cách nhưng không chứa tab, CR hoặc newline khi đưa vào bảng TSV kết quả.

Giả định cuối thuộc định dạng báo cáo, không phải giới hạn tên Linux. NUL bảo vệ danh sách truyền giữa công cụ nhưng không tự escape tên khi ghi vào cột TSV. Nếu nguồn vượt quy ước này, dừng bước xuất TSV và chọn cách serialization có escape hoặc định dạng có cấu trúc phù hợp.

### Cấu trúc trung gian giữ nguồn

Parser xuất đúng 8 cột:

| Cột | Tên | Ý nghĩa |
|---|---|---|
| 1 | status | OK hoặc REJECT |
| 2 | source | Tệp đầu vào |
| 3 | source_line | Số dòng trong tệp đó |
| 4 | timestamp | Timestamp của bản ghi hợp lệ |
| 5 | host | Host đã đọc |
| 6 | level | Mức log |
| 7 | service | Dịch vụ |
| 8 | message_or_reason | Message khi OK, lý do khi REJECT |

Với REJECT, cột 4 đến 7 để rỗng. Dòng gốc còn trong nguồn và truy lại được bằng source cùng source_line. Không trộn dữ liệu hỏng vào các cột hợp lệ rồi cố đoán ý nghĩa ở bước đếm.

Awk cung cấp FILENAME, FNR, NF, FS và OFS để làm việc với nguồn, số bản ghi và trường; tham khảo [tài liệu awk theo POSIX](https://man7.org/linux/man-pages/man1/awk.1p.html).

## 5. Tạo ba tệp nguồn có dữ kiện đối chiếu

### 5.1. Thư mục riêng

Trong Bash:

~~~bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-log-pipeline.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
~~~

Chỉ tiếp tục khi thành công và biến trỏ đúng thư mục mới. Nếu biến rỗng hoặc có lỗi, dừng; không thay bằng thư mục log thật.

~~~bash
mkdir -p -- "$lab_root/logs" "$lab_root/results"
~~~

Đầu ra đặt ngoài logs để lần chọn nguồn tiếp theo không tự đưa báo cáo vào đầu vào.

### 5.2. Nguồn TSV có tab thật

~~~bash
printf '2026-01-10T10:00:00Z\thost-a\tINFO\tapi\trequest_ok\n2026-01-10T10:01:00Z\thost-a\tERROR\tapi\ttimeout\n2026-01-10T10:02:00Z\thost-a\tWARN\tapi\tretry\n2026-01-10T10:03:00Z\thost-a\tERROR\tapi\ttimeout\n' > "$lab_root/logs/app-a.log"

printf '2026-01-10T10:00:30Z\thost-b\tINFO\tworker\tjob_ok\n2026-01-10T10:02:30Z\thost-b\tERROR\tworker\tqueue_full\n2026-01-10T10:04:00Z\thost-b\tERROR\tapi\trefused\nBROKEN LINE\n' > "$lab_root/logs/app-b current.log"

printf '2026-01-10T09:58:00Z\thost-b\tERROR\tworker\tqueue_full\n2026-01-10T09:59:00Z\thost-b\tINFO\tworker\tjob_ok\n' > "$lab_root/logs/app-b.log.1"
~~~

Dữ liệu cố ý có hai thông điệp timeout ở thời điểm khác nhau, một ERROR đúng thời điểm cuối cửa sổ, hai bản ghi cũ trong tệp rotated và một dòng sai định dạng.

Các chi tiết này phục vụ kiểm chứng quy tắc. Không sửa chúng để báo cáo trông sạch hơn.

## 6. Tạo manifest và kiểm tra tên đường dẫn

~~~bash
find "$lab_root/logs" -maxdepth 1 -type f \( -name '*.log' -o -name '*.log.1' \) -print0 > "$lab_root/results/inputs.nul"
find_status=$?
printf 'Trang thai find: %s\n' "$find_status"
~~~

Chỉ tiếp tục nếu trạng thái là 0. Manifest có dữ liệu không chứng minh phép duyệt không gặp lỗi; đọc cả thông báo stderr.

Đếm các mục NUL và xác nhận giả định tên dùng trong báo cáo TSV:

~~~bash
file_count=0
paths_ok=1
while IFS= read -r -d '' input_path; do
    file_count=$((file_count + 1))
    case "$input_path" in
        *$'\t'*|*$'\r'*|*$'\n'*)
            paths_ok=0
            printf 'Ten vuot quy uoc TSV: %q\n' "$input_path" >&2
            ;;
    esac
done < "$lab_root/results/inputs.nul"
printf 'So tep: %s; paths_ok=%s\n' "$file_count" "$paths_ok"
~~~

Với lab ban đầu, mong đợi 3 tệp và paths_ok=1. Nếu khác điều kiện, kiểm tra phạm vi trước khi tiếp tục. Nếu không có tệp, báo “không có dữ liệu đầu vào”, không báo “không có lỗi dịch vụ”.

Xem metadata nguồn:

~~~bash
xargs -0 -r -a "$lab_root/results/inputs.nul" ls -l --
~~~

Tên app-b current.log có dấu cách vẫn được truyền thành một đối số. Không dùng số dòng in bởi danh sách trình bày thay cho số mục NUL đã đếm.

## 7. Parser kiểm tra cấu trúc và giữ nguồn

Tạo chương trình awk riêng trong lab:

~~~bash
cat > "$lab_root/parse.awk" <<'AWK'
BEGIN {
    FS = OFS = "\t"
}
function reject(reason) {
    print "REJECT", FILENAME, FNR, "", "", "", "", reason
}
{
    if (index($0, "\r") > 0) {
        reject("carriage_return")
        next
    }
    if (NF != 5) {
        reject("field_count")
        next
    }
    if ($1 !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z$/) {
        reject("timestamp_shape")
        next
    }
    if ($2 !~ /^[A-Za-z0-9_.-]+$/ || $4 !~ /^[A-Za-z0-9_.-]+$/) {
        reject("identifier")
        next
    }
    if ($3 !~ /^(INFO|WARN|ERROR)$/) {
        reject("level")
        next
    }
    if ($5 == "") {
        reject("empty_message")
        next
    }
    print "OK", FILENAME, FNR, $1, $2, $3, $4, $5
}
AWK
~~~

Parser kiểm tra hình thức timestamp, chưa xác thực toàn bộ lịch và tính đúng của giờ. Timestamp của lab đã được xác định hợp lệ. Với nguồn tổng quát, cần parser thời gian hoặc xác thực đầy đủ hơn; regex hình thức không chứng nhận ngày giờ thật.

Chạy trên các tệp đã chọn:

~~~bash
LC_ALL=C xargs -0 -r -a "$lab_root/results/inputs.nul" awk -f "$lab_root/parse.awk" > "$lab_root/results/records.tsv"
parse_status=$?
printf 'Trang thai doc/parser: %s\n' "$parse_status"
~~~

Nếu có lỗi hoặc trạng thái khác 0, giữ kết quả để điều tra nhưng chưa coi đó là đầu ra đầy đủ. Các đường dẫn manifest đều tuyệt đối, giúp tránh mơ hồ tên giống tùy chọn hoặc phép gán của awk.

### Đặt tổng hợp ở đúng tầng

Xargs có thể chia nhiều lô và tạo nhiều tiến trình awk. Một biến tổng trong mỗi tiến trình chỉ đếm phần của lô đó.

Parser ở đây chỉ phát bản ghi có nguồn. Bước tiếp theo đọc toàn bộ tệp trung gian bằng một lần awk để tổng hợp. Như vậy, một số tổng cục bộ không bị gán nhầm cho toàn bộ log.

## 8. Đối chiếu số lượng trước khi lọc thời gian

~~~bash
awk -F '\t' '
    { total++; by_status[$1]++ }
    END {
        printf "rows=%d ok=%d rejected=%d\n", total, by_status["OK"], by_status["REJECT"]
    }
' "$lab_root/results/records.tsv"
~~~

Với nguồn mẫu thành công:

~~~text
rows=10 ok=9 rejected=1
~~~

Xem dòng bị loại:

~~~bash
awk -F '\t' '$1 == "REJECT"' "$lab_root/results/records.tsv"
~~~

Dòng BROKEN LINE ở dòng 4 của app-b current.log bị đánh dấu field_count. Source và số dòng giúp truy lại nguyên bản.

Trong bài, ta tiếp tục trên bản ghi hợp lệ và công bố riêng một dòng bị loại. Nếu quy trình thật yêu cầu không có dữ liệu hỏng, ngưỡng chấp nhận phải được đặt rõ; không tự bỏ REJECT rồi mô tả dữ liệu là hoàn chỉnh.

Phép đối chiếu đầu tiên:

~~~text
10 dòng được đọc = 9 OK + 1 REJECT
~~~

Bộ đếm bản ghi có thể khác wc -l nếu tệp không kết thúc bằng newline hoặc định dạng không phải một dòng một bản ghi. Lab đã quy định rõ những điều kiện đó.

## 9. Lọc theo trường và cửa sổ thời gian

~~~bash
LC_ALL=C awk -F '\t' \
    -v start='2026-01-10T10:00:00Z' \
    -v stop='2026-01-10T10:04:00Z' \
    '$1 == "OK" && $4 >= start && $4 < stop' \
    "$lab_root/results/records.tsv" > "$lab_root/results/window.tsv"
~~~

Trong cấu trúc trung gian, cột 4 là timestamp. Không dùng số cột của nguồn 5 trường cho kết quả 8 trường mà chưa cập nhật.

So sánh chuỗi phù hợp ở đây vì dữ liệu cùng UTC, định dạng cố định và độ chính xác. Không áp dụng trực tiếp cho nguồn trộn Z, offset múi giờ, định dạng ngày hoặc độ chính xác khác nhau. Cần parse và chuẩn hóa thời gian bằng công cụ hiểu ngữ nghĩa.

### Tạo dòng thời gian để đọc

~~~bash
LC_ALL=C sort -t $'\t' -k4,4 -- "$lab_root/results/window.tsv" > "$lab_root/results/timeline.tsv"
~~~

Delimiter được truyền bằng cú pháp tab của Bash. Cột source có dấu cách nên không thể tách trắng mặc định rồi cho rằng cột 4 vẫn là timestamp.

Khóa sắp xếp, delimiter và locale được mô tả trong [GNU sort manual page](https://manpages.debian.org/bookworm/coreutils/sort.1.en.html).

Thứ tự duyệt của find hoặc thứ tự ghép theo tên không phải thứ tự sự kiện. Sau sắp theo timestamp, những sự kiện cùng giây hoặc có sai lệch đồng hồ vẫn chưa có thứ tự nhân quả chắc chắn.

### Chọn level bằng đúng trường

~~~bash
awk -F '\t' '$6 == "ERROR"' "$lab_root/results/window.tsv" > "$lab_root/results/errors.tsv"
~~~

Điều kiện xét level, không đếm chữ ERROR chỉ vì nó nằm trong message hay tên tệp. Tìm chuỗi toàn dòng có thể hữu ích để đọc nhanh nhưng không thay quy tắc phân loại.

## 10. Tổng hợp và chọn đúng mẫu số

### 10.1. Theo host và service

~~~bash
awk -F '\t' '
    BEGIN { OFS = "\t" }
    { count[$5, $7]++ }
    END {
        for (key in count) {
            split(key, parts, SUBSEP)
            print count[key], parts[1], parts[2]
        }
    }
' "$lab_root/results/errors.tsv" |
LC_ALL=C sort -t $'\t' -k1,1nr -k2,2 -k3,3 > "$lab_root/results/error-counts.tsv"
~~~

Báo cáo có ba cột: count, host, service. Hai định danh đã được giới hạn là ASCII, không có delimiter nội bộ đặc biệt của mảng.

Sắp số lượng theo số giảm dần, rồi theo host/service để trình bày ổn định khi bằng nhau. Không lấy thứ tự duyệt mảng awk làm thứ tự sắp xếp được bảo đảm.

Kết quả:

~~~text
2<TAB>host-a<TAB>api
1<TAB>host-b<TAB>worker
~~~

Ký hiệu <TAB> chỉ minh họa; tệp chứa tab thật.

### 10.2. Theo thông điệp

~~~bash
cut -f 8 -- "$lab_root/results/errors.tsv" |
LC_ALL=C sort |
uniq -c |
LC_ALL=C sort -k1,1nr > "$lab_root/results/error-messages.txt"
~~~

Uniq -c đếm các dòng giống nhau liền kề, nên cần nhóm bằng sort khi muốn đếm toàn tập. Quy tắc được nêu trong [GNU uniq manual page](https://manpages.debian.org/bookworm/coreutils/uniq.1.en.html).

Trong cửa sổ, timeout có 2 bản ghi và queue_full có 1. Cùng message chưa chứng minh một sự kiện đã bị nhập hai lần.

### 10.3. Tỷ lệ bản ghi ERROR

~~~bash
LC_ALL=C awk -F '\t' '
    { total++; if ($6 == "ERROR") errors++ }
    END {
        printf "records=%d errors=%d\n", total, errors
        if (total > 0)
            printf "error_record_rate=%.2f%%\n", 100 * errors / total
        else
            print "error_record_rate=NA"
    }
' "$lab_root/results/window.tsv"
~~~

Kết quả:

~~~text
records=6 errors=3
error_record_rate=50.00%
~~~

Mẫu số là 6 bản ghi OK trong cửa sổ, không phải 10 dòng nguồn hoặc 9 bản ghi hợp lệ toàn thời gian. Khi mẫu số bằng 0, không báo 0% như một tỷ lệ có dữ liệu.

## 11. Những lỗi làm kết luận sai

### Current và rotated chồng dữ liệu

Hai nhóm có thể chồng dữ liệu do thu thập hoặc sao chép. Không tự đưa mọi tệp có chữ log vào rồi xem chúng là sự kiện độc lập.

Ngược lại, sort -u trên message hoặc toàn dòng không tự là cách loại trùng đúng. Hai sự kiện thật có thể cùng message và cùng timestamp ở độ chính xác đang dùng. Deduplication cần định nghĩa trùng theo event ID hoặc bằng chứng thu thập.

### Chuẩn hóa trước khi hiểu định dạng

Không thay mọi dấu hai chấm thành dấu cách nếu timestamp và message cũng có dấu hai chấm. Không xóa toàn bộ whitespace để làm sạch vì có thể mất newline và ranh giới bản ghi.

Giữ nguồn và chuẩn hóa trên kết quả có quy tắc. JSON, CSV có nháy hoặc log nhiều dòng cần parser tương ứng trước tổng hợp.

### Cắt mẫu rồi báo như toàn tập

Head giúp đọc thử, nhưng đặt nó trước bước đếm sẽ làm kết quả chỉ thuộc mẫu đã giữ. Không gán tổng của 100 dòng đầu cho toàn bộ nhiều tệp.

Sắp dữ liệu lớn có thể cần vùng tạm và I/O đáng kể. Xác định phạm vi, kiểm tra dung lượng đích và tài nguyên trước khi thực hiện phép quét lớn trên máy đang sự cố.

### Bỏ qua lỗi thực thi

Trong Bash, pipeline mặc định thường lấy trạng thái lệnh cuối. Pipefail có thể giúp báo khác 0 khi một thành phần thất bại; PIPESTATUS chụp ngay sau pipeline giúp nhìn từng phía. Những cơ chế này phát hiện lỗi công cụ, không xác thực nội dung nghiệp vụ.

Với mỗi bước ghi tệp, đọc trạng thái và stderr trước khi dùng nó ở bước sau. Tệp kết quả tồn tại không chứng minh đầy đủ. Khi lỗi, báo kết quả một phần và tránh trình bày tệp cũ như kết quả lần chạy mới.

Head kết thúc sớm cuối pipeline có thể làm phía trước nhận SIGPIPE. Phải đọc ngữ cảnh thay vì bỏ qua mọi trạng thái lỗi hoặc mặc định parser hỏng.

## 12. Thực hành và câu hỏi tự giải

### Bài thực hành

Hoàn thành quy trình trên và báo cáo:

1. Phạm vi nguồn cùng số tệp.
2. Tổng bản ghi đọc, OK, REJECT và lý do.
3. Cửa sổ thời gian, quy tắc bao gồm đầu và loại trừ cuối.
4. Tổng bản ghi hợp lệ trong cửa sổ và tổng ERROR.
5. Phân bố ERROR theo host/service và message.
6. Tỷ lệ bản ghi ERROR cùng mẫu số.
7. Một ví dụ truy lại nguồn và số dòng.
8. Giới hạn về kiểm tra timestamp, định dạng một dòng và nội dung có thể thay đổi.

Không sửa dòng hỏng, không loại timeout lặp và không đưa báo cáo vào tập log nguồn. Bài không yêu cầu xóa đệ quy lab. Có thể giữ kết quả để đối chiếu; thư mục tạm không phải nơi lưu bền vững dữ liệu quan trọng.

### Câu 1 — Biên thời gian

Bản ghi tại đúng 2026-01-10T10:04:00Z có được tính không? Nếu đổi điều kiện cuối thành nhỏ hơn hoặc bằng stop, số ERROR của lab thay đổi thế nào?

### Câu 2 — Dòng bị loại

Một parser bỏ mọi dòng sai số trường nhưng không báo số lượng hay nguồn. Vì sao tỷ lệ vẫn có thể trông hợp lý mà thiếu dữ kiện? Bạn sẽ giữ thông tin gì?

### Câu 3 — Tổng theo lô

Vì sao biến đếm trong END của chương trình awk được xargs gọi nhiều lần không tự là tổng toàn bộ log? Vị trí tổng hợp trong bài giải quyết điều gì?

### Câu 4 — Message lặp

Timeout xuất hiện ở hai timestamp khác nhau. Có nên giữ một bằng sort -u rồi tính lại tỷ lệ ERROR không? Cần định nghĩa gì trước khi loại trùng?

### Câu 5 — Timestamp khác định dạng

Một nguồn dùng UTC hậu tố Z, nguồn khác dùng giờ địa phương có offset. Có thể so sánh chuỗi như lab không? Bước bổ sung cần giải quyết điều gì?

### Câu 6 — Tên tệp và báo cáo

NUL truyền được tên có newline. Vì sao vẫn không thể in nguyên tên đó vào cột source của TSV một dòng một bản ghi mà không đổi thiết kế?

## 13. Hướng dẫn tự đối chiếu

### Kết quả lab

| Phạm vi | Kết quả |
|---|---|
| Tệp nguồn | 3 |
| Dòng parser đọc | 10 |
| OK | 9 |
| REJECT | 1, field_count |
| OK trong cửa sổ | 6 |
| OK ngoài cửa sổ | 3 |
| INFO trong cửa sổ | 2 |
| WARN trong cửa sổ | 1 |
| ERROR trong cửa sổ | 3 |
| ERROR theo host/service | host-a/api: 2; host-b/worker: 1 |
| ERROR theo message trong cửa sổ | timeout: 2; queue_full: 1 |
| Tỷ lệ bản ghi ERROR | 3/6 = 50% |

Đối chiếu:

~~~text
10 = 9 OK + 1 REJECT
9 OK = 6 trong cửa sổ + 3 ngoài cửa sổ
6 trong cửa sổ = 2 INFO + 1 WARN + 3 ERROR
3 ERROR = 2 host-a/api + 1 host-b/worker
~~~

Dòng hỏng là dòng 4 của app-b current.log. ERROR trong cửa sổ đến từ dòng 2 và 4 của app-a.log, cùng dòng 2 của app-b current.log.

Toàn bộ nguồn có 5 ERROR hợp lệ, nhưng câu hỏi chính chỉ có 3 trong cửa sổ. Không lẫn hai phạm vi trong tiêu đề báo cáo.

### Gợi ý câu hỏi

**Câu 1.** Khoảng nửa mở không nhận điểm cuối. Nhận cả điểm cuối thêm bản ghi refused; tập hợp lệ thành 7 và ERROR thành 4. Mẫu số cũng phải đổi theo phạm vi.

**Câu 2.** Dữ liệu bị loại có thể không phân bố ngẫu nhiên nên phần còn lại chưa đại diện toàn nguồn. Giữ trạng thái, lý do, nguồn và số dòng; báo số lượng bị loại và giữ raw source để điều tra.

**Câu 3.** Mỗi tiến trình có biến riêng và chỉ nhìn lô đầu vào của nó. Parser phát bản ghi chuẩn hóa rồi một bước sau tổng hợp toàn tệp, tránh gán tổng cục bộ thành tổng chung.

**Câu 4.** Không tự loại. Hai bản ghi có thể là sự kiện thật. Cần định nghĩa trùng theo event ID hoặc quan hệ thu thập; chỉ message giống nhau không đủ. Loại bớt sẽ làm thay đổi đơn vị và số lượng phân tích.

**Câu 5.** Không so sánh trực tiếp như lab. Cần parse, hiểu offset, chuẩn hóa cùng mốc/múi giờ và xác định độ chính xác trước lọc hay sắp xếp.

**Câu 6.** NUL chỉ giải quyết danh sách tên. Newline nguyên trong source tạo thêm dòng vật lý, tab tạo thêm cột. Cần escape hoặc serialization có cấu trúc, không chỉ đổi tùy chọn xargs.

Kết quả phân tích nhiều log cần đi kèm tập nguồn, quy tắc đọc, số được nhận/bị loại, phạm vi thời gian và cách truy lại bằng chứng. Các con số chỉ có ý nghĩa khi những điều kiện đó nhất quán qua toàn pipeline.
