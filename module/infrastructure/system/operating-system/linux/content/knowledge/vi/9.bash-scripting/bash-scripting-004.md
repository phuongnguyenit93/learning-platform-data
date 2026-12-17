# Cấu trúc if, case, for, while và until

## Mục tiêu và phạm vi

Một script quản trị Linux cần lựa chọn theo trạng thái và lặp công việc trong phạm vi được kiểm soát: phân loại đường dẫn, xử lý các đối số, đọc một danh sách hoặc chờ điều kiện sẵn sàng. Viết đúng cấu trúc là bước đầu; còn phải giữ đúng dữ liệu và biết vì sao vòng lặp sẽ kết thúc.

Sau bài học, bạn có thể:

- Dùng if và case để chọn nhánh theo điều kiện hoặc mẫu.
- Dùng for cho danh sách đối tượng, while cho điều kiện tiếp diễn và until cho điều kiện dừng.
- Phân biệt giá trị số với mã kết thúc của một lệnh.
- Đọc dòng mà giữ khoảng trắng, backslash và phần cuối không có newline.
- Dùng break và continue đúng phạm vi, tránh bỏ qua bước cập nhật làm vòng lặp vô hạn.
- Xây dựng bài thử hữu hạn với trường hợp thành công, không có dữ liệu và thất bại.

Ví dụ dùng Bash trên Ubuntu. Những cú pháp như dấu ngoặc kép vuông, mảng và vòng for dạng số học là tính năng Bash; không mặc định chúng chạy được bằng sh. Phần thực hành không cần quyền quản trị, không khởi động lại dịch vụ và không xóa dữ liệu thật.

## 1. Điều kiện của shell là trạng thái thực thi

Trong Bash, if, while và until xét mã kết thúc của một lệnh hoặc danh sách lệnh. Theo quy ước:

| Mã kết thúc | Ý nghĩa ở tầng điều kiện |
|---|---|
| 0 | Thành công, được coi là đúng |
| Khác 0 | Không thành công, được coi là sai |

Điều đó không có nghĩa mọi mã khác 0 đều là một lỗi hệ thống. Một công cụ tìm kiếm có thể dùng mã riêng để chỉ “không có kết quả”. Khi phân nhánh theo công cụ, cần hiểu quy ước của chính công cụ đó.

Ví dụ:

~~~bash
if true; then
    printf 'Nhanh thanh cong\n'
fi

if false; then
    printf 'Dong nay khong duoc in\n'
fi
~~~

True trả trạng thái 0; false trả khác 0. Chúng không phải chuỗi văn bản mà if tự đoán ý nghĩa.

### Kiểm tra trực tiếp lệnh cần quan tâm

~~~bash
if wc -c -- "$file_path"; then
    printf 'Da doc xong tep\n'
else
    read_status=$?
    printf 'Khong doc duoc; status=%s\n' "$read_status" >&2
fi
~~~

Biến file_path phải được đặt thành đường dẫn được phép đọc. Trong nhánh else, lưu trạng thái ngay trước khi một lệnh khác thay đổi giá trị của dấu hỏi.

Nếu đặt một lệnh in thông báo vào giữa lệnh cần kiểm tra và bước đọc trạng thái, bạn có thể đang đọc mã của thông báo thay vì mã của tác vụ. Với điều kiện có nhiều lệnh, trạng thái của lệnh cuối trong danh sách có vai trò quyết định; không thêm thông báo cuối rồi vô tình thay kết quả điều kiện.

Quy tắc điều kiện và cấu trúc ghép có trong [Bash manual page](https://manpages.debian.org/bookworm/bash/bash.1.en.html).

## 2. if: chọn một nhánh theo thứ tự

Cấu trúc:

~~~bash
if dieu_kien_1; then
    lenh_nhanh_1
elif dieu_kien_2; then
    lenh_nhanh_2
else
    lenh_mac_dinh
fi
~~~

Đây là sơ đồ cú pháp; các tên mô tả không phải lệnh có sẵn. Bash xét điều kiện từ trên xuống và chạy nhánh đầu tiên có trạng thái đúng. Nhánh elif và else là tùy chọn.

Ví dụ phân loại đường dẫn:

~~~bash
if [[ -f "$file_path" ]]; then
    printf 'Tep thuong: %s\n' "$file_path"
elif [[ -d "$file_path" ]]; then
    printf 'Thu muc: %s\n' "$file_path"
else
    printf 'Khong phai tep thuong hay thu muc: %s\n' "$file_path"
fi
~~~

Hai phép kiểm tra đầu thông thường theo liên kết tượng trưng đến đích. Nếu cần phân loại chính liên kết, dùng phép kiểm tra tương ứng trước hoặc xác định chính sách theo link. Không gọi mọi đối tượng rơi vào else là “không tồn tại”: nó có thể là liên kết hỏng hoặc một loại đối tượng khác.

### Dấu phân cách và từ khóa

Nếu then nằm cùng dòng với điều kiện, cần dấu chấm phẩy trước nó. Bạn cũng có thể xuống dòng:

~~~bash
if [[ -d "$file_path" ]]
then
    printf 'La thu muc\n'
fi
~~~

Bash dùng elif, không dùng elseif. Khối kết thúc bằng fi. Một nhánh cần có lệnh; nếu chủ ý không làm gì, có thể dùng lệnh no-op là dấu hai chấm.

~~~bash
if [[ -d "$file_path" ]]; then
    :
else
    printf 'Can mot thu muc\n' >&2
fi
~~~

Tuy nhiên, khi chỉ quan tâm trường hợp thiếu điều kiện, viết điều kiện phủ định rõ ràng thường dễ đọc hơn việc để một nhánh trống.

## 3. Viết điều kiện bằng test, [[ ]] và số học

### 3.1. Kiểm tra chuỗi và đối tượng

| Điều kiện trong Bash | Ý nghĩa |
|---|---|
| [[ -f "$path" ]] | Đích là tệp thường |
| [[ -d "$path" ]] | Đích là thư mục |
| [[ -r "$path" ]] | Kiểm tra quyền đọc theo ngữ cảnh kiểm tra |
| [[ -e "$path" ]] | Đối tượng đích tồn tại; liên kết hỏng cần xét riêng |
| [[ -L "$path" ]] | Đường dẫn là liên kết tượng trưng |
| [[ -z "$value" ]] | Chuỗi rỗng |
| [[ -n "$value" ]] | Chuỗi không rỗng |
| [[ "$value" == "$expected" ]] | Hai giá trị chuỗi bằng nhau theo cách quote này |

Kiểm tra trước không bảo đảm đối tượng không đổi sau đó. Nếu bước tiếp theo mở tệp, vẫn phải kiểm tra kết quả của lệnh mở/đọc.

Bash cũng có dạng test hoặc dấu ngoặc vuông đơn:

~~~bash
if [ -d "$file_path" ]; then
    printf 'La thu muc\n'
fi
~~~

Dấu ngoặc vuông đơn là tên lệnh kiểm tra theo cú pháp của nó; cần khoảng trắng đúng giữa các đối số và dấu đóng. Viết sát thành một chuỗi không tự trở thành điều kiện.

Dấu ngoặc kép vuông là cấu trúc của Bash. Bài dùng dạng này để diễn đạt điều kiện ghép rõ ràng, nhưng vẫn quote biến khi chúng biểu thị dữ liệu chuỗi hoặc đường dẫn.

### 3.2. Kết hợp và phủ định

~~~bash
if [[ -f "$file_path" && -r "$file_path" ]]; then
    printf 'Co the thu doc tep thuong nay\n'
fi

if [[ ! -d "$file_path" ]]; then
    printf 'Khong phai thu muc theo phep kiem tra nay\n'
fi
~~~

Trong điều kiện ghép, && yêu cầu cả hai phần đúng; || chấp nhận ít nhất một phần đúng; ! phủ định kết quả.

Không dùng cú pháp ghép trong ngoặc kép vuông rồi sao chép nguyên vào ngoặc đơn. Với dạng test tương thích hơn, có thể ghép các lệnh kiểm tra bằng toán tử shell bên ngoài theo cú pháp phù hợp.

Nếu dùng if ! command rồi vào nhánh, trạng thái ngay sau dấu phủ định đã là kết quả phủ định. Muốn giữ mã lỗi gốc, một nhánh else của if command thường dễ kiểm tra hơn.

### 3.3. Số học có hai tầng ý nghĩa

~~~bash
count=3
if (( count > 0 )); then
    printf 'Co %s doi tuong\n' "$count"
fi
~~~

Giá trị khác 0 của biểu thức số học làm cấu trúc số học trả mã kết thúc 0. Biểu thức có giá trị 0 làm nó trả trạng thái khác 0.

| Cấu trúc | Giá trị biểu thức | Trạng thái điều kiện |
|---|---|---|
| (( 2 + 3 )) | 5 | 0, đúng |
| (( 0 )) | 0 | Khác 0, sai |
| (( count > 0 )) với count=3 | 1 | 0, đúng |

Không nhầm “số 0 là sai trong biểu thức” với “mã kết thúc 0 là đúng ở tầng shell”. Các biến số trong ví dụ đều do script tạo. Với dữ liệu số do người dùng cung cấp, cần xác thực định dạng, phạm vi và quy tắc cơ số trước khi đưa vào số học.

## 4. case: chọn theo mẫu giá trị

Case phù hợp với chế độ chạy, loại đối tượng hoặc một nhóm lựa chọn rõ ràng:

~~~bash
case "$mode" in
    show|list)
        printf 'Che do xem\n'
        ;;
    check)
        printf 'Che do kiem tra\n'
        ;;
    '')
        printf 'Chua co che do\n' >&2
        ;;
    *)
        printf 'Che do khong ho tro: %s\n' "$mode" >&2
        ;;
esac
~~~

Các mẫu được xét theo thứ tự. Với dấu kết thúc hai chấm phẩy trong ví dụ, sau khi chạy một nhánh phù hợp, case kết thúc; không tự chạy tiếp mọi nhánh còn lại.

### Mẫu case không phải regex

| Mẫu | Ý nghĩa cơ bản |
|---|---|
| show | Giá trị đúng là show |
| show\|list trong nhánh | Một trong hai mẫu |
| *.log | Giá trị kết thúc bằng .log |
| ? | Một ký tự theo quy tắc mẫu |
| '' | Chuỗi rỗng |
| * | Mọi giá trị còn lại, kể cả rỗng nếu chưa được chọn trước |

Trong mã thật, ký hiệu hoặc giữa các mẫu được viết như ví dụ show|list. Không đặt mẫu * quá sớm vì nó có thể bắt mọi lựa chọn trước các nhánh cụ thể.

Quote phần cần literal có thể đổi nghĩa mẫu. Một dấu sao được quote như một ký tự literal không còn đóng vai trò wildcard ở vị trí đó. Case chỉ khớp giá trị đang xét; nó không tự tìm các tệp cùng tên trên đĩa.

Những dạng kết thúc nhánh khác của Bash có thể cho phép tiếp tục, nhưng bài này dùng hai chấm phẩy để luồng điều khiển dễ theo dõi.

## 5. for: lặp qua một danh sách đối tượng

### 5.1. Danh sách viết rõ

~~~bash
for service_name in 'web api' worker cache; do
    printf 'Doi tuong: <%s>\n' "$service_name"
done
~~~

Có ba lượt, với web api được giữ thành một phần tử. Giá trị phần tử được gán cho biến vòng lặp, rồi thân vòng lặp chạy.

Để xử lý các đối số của script:

~~~bash
for file_path in "$@"; do
    printf 'Doi so: <%s>\n' "$file_path"
done
~~~

Dạng quote của dấu @ giữ từng đối số riêng, kể cả khi có dấu cách. Dạng quote của dấu sao thường gom các đối số thành một chuỗi nối, nên không thay thế tương đương cho danh sách từng phần tử.

Không có phần tử thì thân for không chạy. Đó là hành vi cần được xét nếu script yêu cầu ít nhất một đối tượng: kiểm tra số đối số trước vòng lặp thay vì trông chờ thân vòng lặp tự phát hiện.

### 5.2. Duyệt tên từ glob

~~~bash
for file_path in "$work_dir"/*.txt; do
    if [[ ! -e "$file_path" && ! -L "$file_path" ]]; then
        continue
    fi
    printf 'Ung vien: %s\n' "$file_path"
done
~~~

Biến work_dir cần chỉ một thư mục đã biết. Phần thư mục được quote, còn mẫu sao để shell mở rộng tên.

Trong cấu hình Bash thông thường, mẫu không khớp có thể được giữ nguyên. Bước kiểm tra tránh coi chuỗi mẫu chưa khớp là một tệp thật. Các tùy chọn nullglob hoặc failglob có thể thay hành vi; đừng tự đổi cấu hình toàn phiên mà chưa hiểu tác động.

Glob thường không chọn dotfile nếu cấu hình chưa cho phép. Nếu cần danh sách tùy ý với tên bất thường, dùng cơ chế giữ ranh giới tên như NUL thay vì tách đầu ra ls hoặc dùng for với command substitution không quote.

### 5.3. for dạng số học

~~~bash
for (( round=1; round<=3; round++ )); do
    printf 'Vong %s\n' "$round"
done
~~~

Ba phần lần lượt là khởi tạo, điều kiện tiếp tục và cập nhật sau mỗi thân vòng lặp. Đây là cú pháp Bash, không phải dạng for bắt buộc mọi shell hỗ trợ.

Không dùng một danh sách brace với biến rồi mong shell tự tạo khoảng theo giá trị biến trong mọi cách viết. Với số vòng xác định bằng biến nội bộ, for số học diễn đạt điều kiện trực tiếp hơn.

## 6. while: tiếp tục khi điều kiện đúng

~~~bash
round=1
while (( round <= 3 )); do
    printf 'Vong %s\n' "$round"
    round=$((round + 1))
done
~~~

While kiểm tra trước mỗi lượt. Nếu điều kiện sai ngay lần đầu, thân không chạy.

Muốn giải thích vòng lặp này, cần chỉ ra:

- Trạng thái ban đầu là round=1.
- Điều kiện còn tiếp tục là round không vượt 3.
- Mỗi lượt tăng round.
- Khi round thành 4, lần kiểm tra sau dừng vòng.

Nếu bỏ bước tăng, điều kiện không đổi và có thể lặp mãi. Khi có continue, phải xem nó có bỏ qua bước cập nhật cần thiết không.

Các quy tắc for, while và until được mô tả trong mục Looping Constructs của [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf).

### While đọc tệp theo dòng

Dạng cơ bản:

~~~bash
line_no=0
while IFS= read -r line || [[ -n "$line" ]]; do
    line_no=$((line_no + 1))
    printf '%s: <%s>\n' "$line_no" "$line"
done < "$input_file"
~~~

Đường dẫn input_file phải được đặt và cho phép đọc. Các thành phần có mục đích riêng:

| Thành phần | Mục đích |
|---|---|
| IFS= | Không tự tách/cắt khoảng trắng theo quy tắc IFS thông thường ở lần read |
| read -r | Giữ backslash như dữ liệu |
| Biến line | Nhận nội dung dòng, không gồm delimiter newline đã đọc |
| Phần hoặc chuỗi không rỗng | Xử lý phần cuối có dữ liệu nhưng thiếu newline |
| Chuyển hướng sau done | Cấp tệp cho vòng lặp mà không thêm pipeline tạo phạm vi khác |

Dòng rỗng vẫn là một dòng có thể đọc thành công nếu có newline. Nó không tự làm read báo hết tệp.

Dạng có phần hoặc ở điều kiện dành cho tệp văn bản theo dòng. Nó không biến Bash thành nơi lưu dữ liệu nhị phân có NUL và không thay thế giao thức NUL cho danh sách tên tệp tùy ý.

### Biến đếm và phạm vi pipeline

Dạng cat file rồi pipe vào while thường chạy phần vòng lặp trong một subshell ở cấu hình Bash thông thường. Biến thay đổi trong đó có thể không còn giá trị mới ở shell bên ngoài.

Dùng chuyển hướng tệp vào vòng lặp như ví dụ trên khi cần giữ bộ đếm sau done. Một số tùy chọn Bash có thể đổi hành vi pipeline, nên không suy từ một phiên sang mọi môi trường.

## 7. until: lặp trong khi điều kiện còn sai

Cấu trúc:

~~~bash
until dieu_kien_san_sang; do
    cong_viec_khi_chua_san_sang
done
~~~

Until lặp khi điều kiện trả khác 0; dừng khi điều kiện trả 0. Nó cũng kiểm tra trước thân. Nếu điều kiện đã đúng ngay từ đầu, thân không chạy.

So sánh:

| Cấu trúc | Khi nào chạy thêm thân? |
|---|---|
| while điều_kiện | Khi trạng thái điều kiện là 0 |
| until điều_kiện | Khi trạng thái điều kiện khác 0 |

Một tình huống điển hình là chờ điều kiện sẵn sàng. Tuy nhiên, “khác 0” có thể là chưa sẵn sàng hoặc lỗi nghiêm trọng. Phải biết quy ước của phép kiểm tra và có giới hạn phù hợp.

### Ví dụ mô phỏng có giới hạn thử

~~~bash
attempt=0
max_attempts=3
ready=0
outcome=success

until (( ready == 1 )); do
    attempt=$((attempt + 1))
    printf 'Thu lan %s\n' "$attempt"

    if [[ "$outcome" == success ]] && (( attempt == 3 )); then
        ready=1
        continue
    fi

    if (( attempt >= max_attempts )); then
        printf 'Het so lan thu, chua san sang\n' >&2
        exit 1
    fi
    sleep 0.1
done
printf 'San sang sau %s lan thu\n' "$attempt"
~~~

Đây là mô phỏng, không gọi mạng hoặc sửa dịch vụ. Ở lượt 3, biến ready được đặt thành 1, continue đưa luồng về phép kiểm tra đầu vòng và until kết thúc.

Nếu outcome là never theo quy ước bài thử, không có lượt thành công; nhánh giới hạn kết thúc script với mã 1. Số lượt hữu hạn không tự bảo đảm thời gian hữu hạn nếu phép kiểm tra thật bên trong có thể bị treo; tác vụ thực tế còn cần timeout cho từng thao tác phù hợp.

## 8. break, continue và trạng thái kết thúc

Break kết thúc vòng lặp hiện tại; continue bỏ phần còn lại của lượt hiện tại và bắt đầu bước tiếp theo theo quy tắc của loại vòng lặp.

~~~bash
for value in one skip stop after; do
    case "$value" in
        skip)
            continue
            ;;
        stop)
            break
            ;;
    esac
    printf '%s\n' "$value"
done
~~~

Chỉ one được in. Skip không đi tới printf, stop kết thúc vòng và after không được xử lý.

Với vòng lồng nhau, mặc định break/continue tác động vòng trong cùng. Đừng suy ra chúng tự thoát toàn bộ script.

### Cập nhật trước khi bỏ lượt

Trong while, một continue nằm trước phép tăng biến có thể khiến cùng điều kiện lặp mãi. Đặt cập nhật ở vị trí phù hợp hoặc thiết kế thân sao cho mọi đường tiếp tục đều tiến tới trạng thái mới.

Không thêm set -e rồi giả định mọi lỗi trong vòng sẽ tự được xử lý đúng. Những lệnh nằm trong điều kiện có quy tắc riêng. Phép số học như hậu tăng cũng có mã kết thúc phụ thuộc giá trị biểu thức; ví dụ giá trị cũ bằng 0 có thể tạo trạng thái khác 0.

Với bộ đếm đơn giản, phép gán có mở rộng số học như attempt=$((attempt + 1)) làm ý định cập nhật dễ thấy. Bài dùng kiểm tra và exit rõ ràng cho các trường hợp cần báo lỗi.

### Mã của vòng lặp không tự là báo cáo toàn bộ tác vụ

Một vòng có thể gặp lỗi ở một lượt, sau đó in thông báo thành công và kết thúc với mã cuối là 0. Nếu yêu cầu “mọi đối tượng đều phải xử lý được”, cần biến ghi nhận lỗi hoặc thoát có chủ đích.

Tương tự, không có lượt nào chạy không tự chứng minh đã xử lý đúng một tập cần có dữ liệu. Phải xác định yêu cầu đầu vào và điều kiện hoàn thành riêng.

## 9. Thực hành với script điều khiển luồng

### 9.1. Tạo môi trường

Trong Bash:

~~~bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-flow.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
~~~

Chỉ tiếp tục khi lệnh thành công và biến là đường dẫn mới. Nếu biến rỗng hoặc có lỗi, dừng; không dùng thư mục tài liệu thật để thay thế.

~~~bash
mkdir -p -- "$lab_root/data/folder"
printf 'sample\n' > "$lab_root/data/notes with spaces.txt"
printf '# note\nalpha\n\n  beta  \nSTOP\nignored\n' > "$lab_root/lines.txt"
printf 'last-no-newline' > "$lab_root/final-fragment.txt"
~~~

Tệp lines có dòng rỗng, dòng có khoảng trắng đầu/cuối và marker STOP. Tệp cuối cố ý không có newline cuối.

### 9.2. Tạo script Bash

~~~bash
cat > "$lab_root/flow-lab.sh" <<'BASH'
#!/usr/bin/env bash

mode=${1-}
if (( $# > 0 )); then
    shift
fi

case "$mode" in
    inspect)
        if (( $# == 0 )); then
            printf 'inspect can it nhat mot duong dan\n' >&2
            exit 2
        fi
        missing=0
        for file_path in "$@"; do
            if [[ -L "$file_path" ]]; then
                printf 'LINK <%s>\n' "$file_path"
            elif [[ -f "$file_path" ]]; then
                printf 'FILE <%s>\n' "$file_path"
            elif [[ -d "$file_path" ]]; then
                printf 'DIR <%s>\n' "$file_path"
            else
                printf 'OTHER_OR_MISSING <%s>\n' "$file_path"
                missing=1
            fi
        done
        exit "$missing"
        ;;
    read)
        if (( $# != 1 )); then
            printf 'read can dung mot tep van ban\n' >&2
            exit 2
        fi
        input_file=$1
        if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
            printf 'Can tep thuong co the doc\n' >&2
            exit 1
        fi
        line_no=0
        emitted=0
        while IFS= read -r line || [[ -n "$line" ]]; do
            line_no=$((line_no + 1))
            case "$line" in
                ''|\#*)
                    continue
                    ;;
                STOP)
                    break
                    ;;
            esac
            emitted=$((emitted + 1))
            printf 'line=%s value=<%s>\n' "$line_no" "$line"
        done < "$input_file"
        printf 'lines_seen=%s emitted=%s\n' "$line_no" "$emitted"
        ;;
    retry-demo)
        if (( $# != 1 )); then
            printf 'retry-demo can success hoac never\n' >&2
            exit 2
        fi
        outcome=$1
        case "$outcome" in
            success|never) ;;
            *)
                printf 'Gia tri retry khong ho tro\n' >&2
                exit 2
                ;;
        esac
        attempt=0
        max_attempts=3
        ready=0
        until (( ready == 1 )); do
            attempt=$((attempt + 1))
            printf 'attempt=%s\n' "$attempt"

            if [[ "$outcome" == success ]] && (( attempt == 3 )); then
                ready=1
                continue
            fi

            if (( attempt >= max_attempts )); then
                printf 'not_ready after %s attempts\n' "$attempt" >&2
                exit 1
            fi
            sleep 0.1
        done
        printf 'ready after %s attempts\n' "$attempt"
        ;;
    *)
        printf 'Dung: flow-lab.sh inspect PATH... | read FILE | retry-demo success|never\n' >&2
        exit 2
        ;;
esac
BASH
~~~

Script phân loại liên kết trước để không tự gọi một liên kết tới tệp là FILE. Nhánh OTHER_OR_MISSING là mô tả rộng, không khẳng định mọi đối tượng còn lại đều không tồn tại.

Quy tắc đọc là chú thích bắt đầu bằng # ở ký tự đầu, dòng rỗng được bỏ, STOP phải khớp chính xác. Không tự trim các dòng còn lại; khoảng trắng đầu/cuối là dữ liệu.

Đây là script lab cho dữ liệu văn bản ổn định. Kiểm tra -f/-r trước không loại mọi tình huống đối tượng đổi trong lúc đọc; một công cụ xử lý dữ liệu quan trọng cần kiểm soát mở tệp và lỗi đọc theo yêu cầu cụ thể.

### 9.3. Kiểm tra cú pháp và chạy bằng Bash

~~~bash
bash -n "$lab_root/flow-lab.sh"
~~~

Chỉ tiếp tục khi kiểm tra thành công. Bash -n kiểm tra cú pháp, không chứng minh logic đúng, tệp đầu vào tồn tại hoặc mọi đường chạy đã được thử.

Chạy rõ bằng Bash, chưa cần chmod:

~~~bash
bash "$lab_root/flow-lab.sh" inspect \
    "$lab_root/data/notes with spaces.txt" \
    "$lab_root/data/folder"
inspect_status=$?
printf 'inspect_status=%s\n' "$inspect_status"
~~~

Thêm một đối tượng không có:

~~~bash
bash "$lab_root/flow-lab.sh" inspect "$lab_root/data/absent.txt"
missing_status=$?
printf 'missing_status=%s\n' "$missing_status"
~~~

Việc lưu trạng thái trước printf giúp báo đúng mã của script. Chạy bằng sh không phải cách kiểm chứng cùng chương trình Bash.

### 9.4. Đọc và dự đoán đường đi

~~~bash
bash "$lab_root/flow-lab.sh" read "$lab_root/lines.txt"
bash "$lab_root/flow-lab.sh" read "$lab_root/final-fragment.txt"
~~~

Với tệp lines, dự đoán dòng nào được in, dòng nào bị continue bỏ qua và tại dòng nào break xảy ra. Với tệp cuối, xác nhận phần không có newline vẫn được xử lý.

Dòng chỉ có khoảng trắng không phải chuỗi rỗng theo nhánh case đã viết. Nếu muốn quy tắc khác, phải mô tả yêu cầu rồi thay điều kiện, không tự cho rằng script đang bỏ mọi dòng trắng.

### 9.5. Thử thành công và hết lượt

~~~bash
bash "$lab_root/flow-lab.sh" retry-demo success
success_status=$?
printf 'success_status=%s\n' "$success_status"

bash "$lab_root/flow-lab.sh" retry-demo never
failure_status=$?
printf 'failure_status=%s\n' "$failure_status"
~~~

Hai tình huống đều có tối đa ba lần thử mô phỏng. Nhánh never chủ ý trả 1; đây là kết quả cần kiểm chứng, không phải lý do bỏ qua mã kết thúc.

Thử một chế độ không hỗ trợ hoặc thiếu đối số. Quan sát mã 2 theo quy ước script dành cho cách gọi không hợp lệ. Mã 1 và 2 ở đây là quy ước của ví dụ, không phải ý nghĩa bắt buộc mọi công cụ Linux phải dùng.

### 9.6. Báo cáo

Với mỗi lần chạy, ghi đầu vào, nhánh đã chọn, số lượt lặp, đầu ra và mã kết thúc. Chỉ rõ if, case, for, while và until đóng vai trò nào trong script.

Bài không yêu cầu sửa dịch vụ hay xóa đệ quy lab. Có thể giữ tệp để xem lại; thư mục tạm không phải nơi lưu lâu dài dữ liệu cần giữ.

## 10. Bài tập tự giải

### Câu 1 — Số và mã kết thúc

Vì sao if true chạy nhánh then trong khi if (( 0 )) không chạy? Phân biệt số của biểu thức với mã kết thúc.

### Câu 2 — Thứ tự case

Nếu đặt nhánh * lên đầu case, các nhánh show và check phía sau còn được chọn theo cách dùng hai chấm phẩy của bài không? Vì sao mẫu *.log không phải regex chứa dấu chấm và dấu sao theo nghĩa regex?

### Câu 3 — Giữ đối số

Script nhận hai đường dẫn, một tên có dấu cách. Vì sao for với dạng quote của dấu @ phù hợp? Dùng command substitution từ ls hoặc một chuỗi không quote có thể làm sai điều gì?

### Câu 4 — Vòng không tiến triển

Một while tăng biến ở cuối thân nhưng có continue trước bước tăng khi gặp một giá trị nhất định. Vì sao nó có thể lặp mãi? Bạn sẽ xem lại những đường đi nào?

### Câu 5 — Đọc dòng cuối

Tệp có dữ liệu ở cuối nhưng không có newline. Vì sao chỉ while read thành công có thể bỏ phần đó? Phần kiểm tra chuỗi không rỗng ở điều kiện giải quyết trường hợp nào?

### Câu 6 — While và until

Điều kiện đã trả 0 ngay từ đầu. While có chạy thân không? Until có chạy thân không? Nếu thân làm điều kiện đổi trạng thái, nó được xét lại ở lúc nào?

### Câu 7 — Kết quả lab

Từ dữ liệu lines.txt, hãy nêu số dòng đã thấy khi gặp STOP, số dòng được phát và nội dung từng dòng được phát. Dòng ignored có được xử lý không?

### Câu 8 — Thử lại có giới hạn

Vì sao giới hạn ba lượt không tự bảo đảm tổng thời gian hữu hạn nếu một phép kiểm tra thật có thể bị treo? Cần xác định thêm điều kiện nào khi thay mô phỏng bằng kiểm tra dịch vụ?

## 11. Hướng dẫn tự đối chiếu

### Kết quả lab

| Tình huống | Kết quả chính |
|---|---|
| inspect với tệp và thư mục có thật | FILE và DIR, mã 0 |
| inspect với absent.txt | OTHER_OR_MISSING, mã 1 |
| inspect không có đường dẫn | Thông báo cách gọi, mã 2 |
| read lines.txt | Phát dòng 2 và 4, thấy STOP ở dòng 5 |
| read final-fragment.txt | Phát một dòng dù nguồn không có newline cuối |
| retry-demo success | attempt 1, 2, 3; ready; mã 0 |
| retry-demo never | attempt 1, 2, 3; not_ready; mã 1 |
| Chế độ hoặc đối số không hợp lệ | Mã 2 theo quy ước ví dụ |

Kết quả đọc lines.txt:

~~~text
line=2 value=<alpha>
line=4 value=<  beta  >
lines_seen=5 emitted=2
~~~

Dòng 1 là chú thích và dòng 3 rỗng nên bị continue bỏ qua. STOP tại dòng 5 kết thúc vòng. Dòng ignored không được đọc vào thân sau đó.

Với final-fragment.txt, kết quả có một bản ghi chứa last-no-newline, lines_seen=1 và emitted=1.

### Gợi ý bài tập

**Câu 1.** True trả mã 0, nên được coi là đúng. Biểu thức số học có giá trị 0 trả mã khác 0. Hai con số thuộc hai tầng diễn giải khác nhau.

**Câu 2.** Mẫu * bắt mọi giá trị trước, và hai chấm phẩy kết thúc case sau nhánh đó. Case dùng mẫu glob; dấu sao khớp chuỗi, còn dấu chấm trong ví dụ là ký tự literal theo quy tắc mẫu đó, không phải dấu chấm regex.

**Câu 3.** Dạng quote của dấu @ giữ mỗi đối số thành một phần tử. Tách đầu ra ls hoặc mở rộng biến không quote có thể chia tên ở khoảng trắng và còn mở rộng mẫu tên tệp ngoài ý định.

**Câu 4.** Giá trị khiến continue xảy ra có thể không bao giờ được cập nhật. Xem tất cả đường đi có continue, break và điều kiện, đảm bảo mỗi đường lặp tiếp đều có tiến triển hoặc bị giới hạn.

**Câu 5.** Read có thể nhận phần cuối nhưng báo chưa có delimiter hoàn chỉnh ở EOF. Điều kiện hoặc chuỗi còn dữ liệu cho phép xử lý phần đó. Nó dành cho văn bản theo dòng, không phải cơ chế đọc mọi dữ liệu nhị phân.

**Câu 6.** While chạy thân khi trạng thái là 0; until bỏ qua thân khi trạng thái đã là 0. Sau mỗi lượt hoàn chỉnh hoặc continue theo quy tắc vòng, điều kiện được kiểm tra lại trước một lượt mới.

**Câu 7.** Đã thấy 5 dòng, phát 2 dòng là alpha và chuỗi có hai dấu cách trước/sau beta. Ignored không được xử lý vì break đã kết thúc vòng.

**Câu 8.** Một lượt có thể chờ vô hạn bên trong, nên bộ đếm không kịp tăng hoặc tới lần xét giới hạn. Cần timeout của thao tác, cách phân biệt chưa sẵn sàng với lỗi nghiêm trọng, thời gian nghỉ và tổng ngân sách chờ phù hợp.

Một cấu trúc điều khiển dễ kiểm chứng cần điều kiện rõ, dữ liệu giữ đúng ranh giới, đường đi có thể dự đoán và điểm kết thúc cụ thể. Khi viết vòng lặp, hãy chỉ ra điều gì thay đổi sau mỗi lượt và kết quả nào chứng minh công việc đã hoàn thành.
