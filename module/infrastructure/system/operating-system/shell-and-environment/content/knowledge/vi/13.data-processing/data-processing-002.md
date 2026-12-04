# Tìm, lọc, chọn cột và biến đổi văn bản

> **Chương:** Xử lý dữ liệu
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một hệ thống sinh ra hàng nghìn dòng log mỗi ngày. Bạn muốn tìm lỗi kết nối, lấy tên dịch vụ, đếm số lỗi theo từng dịch vụ, hoặc chuyển dữ liệu thành một báo cáo nhỏ. Có thể làm những việc đó ngay trong terminal bằng cách **tìm** (`grep`), **chọn cột** (`cut`), **biến đổi** (`sed`, `tr`), **lọc và tính toán theo trường** (`awk`), rồi **sắp xếp và tổng hợp** (`sort`, `uniq`).

Nhưng một pipeline ngắn không tự động là một pipeline đúng: dấu phân cách có thể xuất hiện trong dữ liệu, header có thể bị coi như một bản ghi, dấu cách có thể làm vỡ đường dẫn, mã thoát của lệnh đầu có thể bị che và log lỗi có thể lẫn vào dữ liệu. Bài này đi từ xử lý văn bản thuần kiểu POSIX/Bash đến pipeline PowerShell dựa trên **đối tượng**, đồng thời xây dựng một quy trình có thể kiểm tra từng bước.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tìm chuỗi**, **lọc dòng**, **chọn trường/cột** và **biến đổi văn bản**, thay vì sử dụng một lệnh cho mọi bài toán.
2. Dùng `grep -F`, `grep -E`, `grep -v`, `grep -n`, `grep -c` và kiểm tra mã thoát đúng cách.
3. Dùng `cut -d -f` để chọn cột từ dữ liệu phân cách đơn giản và hiểu giới hạn khi gặp dữ liệu CSV thật.
4. Dùng `sed` để chọn phạm vi dòng, thay thế và biến đổi luồng văn bản mà không mặc định sửa tệp gốc.
5. Dùng `awk` để lọc bản ghi theo giá trị cột, tạo cột mới, tính tổng và nhóm dữ liệu.
6. Ghép `sort`, `uniq`, `tr`, `head`, `wc` và pipeline để tổng hợp dữ liệu dễ kiểm tra.
7. Phân biệt **dữ liệu** trên stdout, **chẩn đoán** trên stderr và **mã thoát** của từng bước.
8. Chọn công cụ phù hợp cho TSV, văn bản phân cách ký tự, CSV có quoting, JSON và dữ liệu chứa ký tự Unicode.
9. Thực hiện các thao tác tương đương trong PowerShell bằng `Select-String`, `Where-Object`, `Select-Object`, `Import-Csv` và `Export-Csv`.
10. Tránh những lỗi liên quan đến quoting, regex injection, pipeline, locale, encoding và ghi đè tệp.

## 2. Mô hình xử lý dữ liệu bằng luồng

Một quy trình thường gồm nhiều bước nhỏ, mỗi bước giải quyết một yêu cầu riêng:

```mermaid
flowchart LR
    A["Tệp log hoặc stdin"] --> B["Tìm / lọc dòng"]
    B --> C["Tách và chọn trường"]
    C --> D["Biến đổi giá trị"]
    D --> E["Sắp xếp / đếm / tổng hợp"]
    E --> F["stdout hoặc tệp báo cáo"]
    B -.-> G["stderr: thông báo lỗi"]
    C -.-> G
    D -.-> G
    E -.-> G
```

Trong shell POSIX, dấu `|` thường nối **stdout** của lệnh bên trái với **stdin** của lệnh bên phải. Ví dụ:

```sh
grep -F '|ERROR|' events.psv | cut -d '|' -f 3
```

Luồng trên:

1. `grep` chỉ đưa những dòng chứa chuỗi literal `|ERROR|` ra stdout.
2. `cut` đọc các dòng đó từ stdin.
3. `cut` chọn trường thứ ba, dùng `|` làm dấu phân cách.
4. Kết quả có thể được in ra terminal, nối sang lệnh khác hoặc chuyển hướng vào tệp.

Đây là pipeline **văn bản theo dòng**. Nó không phải bộ phân tích CSV/JSON tổng quát và không tự xác thực cấu trúc mọi bản ghi.

## 3. Chuẩn bị một bộ dữ liệu nhỏ, có thể tái lập

Để theo dõi mọi ví dụ, dùng tệp có bốn cột: `timestamp`, `level`, `service`, `message`. Các cột ngăn bằng ký tự `|`. Chúng ta gọi đây là dữ liệu **PSV** (*pipe-separated values*) đơn giản; trong ví dụ này, giá trị từng cột **không chứa ký tự `|`**.

Để tránh ghi đè tệp người dùng, hãy chạy đoạn chuẩn bị sau trong một thư mục thực hành. Nó dừng nếu thư mục `./text-processing-lab` đã tồn tại, thay vì ghi đè dữ liệu cũ:

```sh
#!/bin/sh

lab='./text-processing-lab'

if ! mkdir "$lab"; then
    printf 'Khong tao duoc thu muc moi: %s\n' "$lab" >&2
    exit 1
fi

cat > "$lab/events.psv" <<'EOF'
timestamp|level|service|message
2026-12-01T09:00:00Z|INFO|api|Request started
2026-12-01T09:00:01Z|WARN|api|Latency above threshold
2026-12-01T09:00:02Z|ERROR|db|Connection refused
2026-12-01T09:00:03Z|INFO|auth|Login ok
2026-12-01T09:00:04Z|ERROR|auth|Invalid token
2026-12-01T09:00:05Z|INFO|api|Request completed
2026-12-01T09:00:06Z|WARN|db|Connection pool busy
2026-12-01T09:00:07Z|ERROR|api|Upstream timeout
EOF

printf 'Da tao: %s\n' "$lab/events.psv"
```

Cặp `<<'EOF'` giữ phần thân here-document nguyên văn, không mở rộng biến trong dữ liệu mẫu. Các phần tiếp theo giả định lệnh đang chạy **từ thư mục cha của `text-processing-lab`** và dùng:

```sh
file='./text-processing-lab/events.psv'
```

Dữ liệu có **một dòng header và tám dòng sự kiện**. Trong đó có ba dòng `INFO`, hai dòng `WARN`, ba dòng `ERROR`; dịch vụ `api` xuất hiện bốn lần, `db` hai lần, `auth` hai lần.

> **Phạm vi của ví dụ:** Đây là định dạng phân cách đơn giản phục vụ học công cụ dòng lệnh. Không suy rằng nó tương đương CSV chuẩn có trường trích dẫn, dấu phân cách trong dữ liệu, xuống dòng trong trường hoặc quy tắc escape phức tạp.

## 4. Tìm chuỗi literal bằng `grep -F`

Lệnh `grep` đọc từng dòng và in những dòng phù hợp với điều kiện tìm kiếm. Khi cần tìm **chuỗi chính xác theo nghĩa ký tự**, không phải biểu thức chính quy, chọn `-F` (*fixed strings*).

```sh
file='./text-processing-lab/events.psv'

grep -F '|ERROR|' "$file"
```

Kết quả:

```text
2026-12-01T09:00:02Z|ERROR|db|Connection refused
2026-12-01T09:00:04Z|ERROR|auth|Invalid token
2026-12-01T09:00:07Z|ERROR|api|Upstream timeout
```

Dấu `|` trong `grep -F` là ký tự literal, không phải toán tử regex. Cách chọn mẫu `|ERROR|` giúp tránh khớp nhầm những thông điệp có từ `ERROR` nằm trong cột `message`, **với điều kiện dữ liệu tuân thủ định dạng mẫu**.

### Phân biệt `grep` regex và fixed string

```sh
# Tìm chuỗi literal:
grep -F 'Connection refused' "$file"

# Tìm mẫu regex cơ bản:
grep 'Connection.*' "$file"

# Tìm regex mở rộng:
grep -E 'Connection (refused|pool)' "$file"
```

- `grep -F` xem mẫu là chuỗi ký tự.
- `grep` mặc định thường dùng **Basic Regular Expressions (BRE)**.
- `grep -E` dùng **Extended Regular Expressions (ERE)** với các cấu trúc như `(...)` và `|`.

Nếu đầu vào tìm kiếm đến từ người dùng và được hiểu là **văn bản thuần**, dùng `grep -F` để tránh ký tự như `.`, `*`, `[` bị diễn giải thành regex.

### Nếu mẫu bắt đầu bằng dấu `-`

Dùng `-e` để khai báo phần tiếp theo là **mẫu tìm kiếm**, kể cả khi bắt đầu bằng `-`:

```sh
needle='-flag'

grep -F -e "$needle" "$file"
```

Việc quote `"$needle"` bảo vệ dấu cách và glob của biến ở lớp shell. Tùy mục đích, vẫn cần giới hạn kích thước mẫu và kiểm soát lượng dữ liệu được tìm.

## 5. Tùy chọn thường dùng của `grep`

| Cú pháp | Mục đích | Ghi chú |
| --- | --- | --- |
| `grep -F 'text' file` | Tìm literal. | Không diễn giải regex metacharacters. |
| `grep -i 'error' file` | Không phân biệt hoa/thường. | Chi tiết so khớp có thể phụ thuộc locale. |
| `grep -n 'error' file` | Hiện số dòng. | Số dòng tính theo tệp đầu vào. |
| `grep -v 'DEBUG' file` | Chọn dòng **không khớp**. | Hữu ích để loại bản ghi. |
| `grep -c 'ERROR' file` | Đếm **dòng khớp**. | Không phải số lần xuất hiện của từ trong một dòng. |
| `grep -q 'ERROR' file` | Kiểm tra có khớp hay không, không in kết quả. | Cần đọc quy tắc exit status, nhất là khi I/O có lỗi. |
| `grep -E 'a|b' file` | Dùng ERE. | Dấu `|` mang nghĩa regex khi không được escape. |
| `grep -F -e "$term" file` | Tìm chuỗi người dùng đưa vào. | An toàn hơn ghép biến vào regex khi cần tìm literal. |

Ví dụ:

```sh
file='./text-processing-lab/events.psv'

grep -nF '|WARN|' "$file"
grep -cF '|ERROR|' "$file"
grep -vF '|INFO|' "$file"
```

Với dữ liệu mẫu, `grep -cF '|ERROR|'` in `3`. Lệnh `grep -vF '|INFO|'` vẫn giữ **dòng header**, vì header không chứa `|INFO|`; đó là điều cần lưu ý khi xử lý bảng dữ liệu.

### Lọc theo điều kiện giá trị cột thay vì tìm text toàn dòng

`grep -F '|ERROR|'` phù hợp mẫu đơn giản. Khi cần điều kiện chính xác theo một cột, đặc biệt nếu cột thông điệp cũng có thể chứa từ `ERROR`, `awk` hoặc parser định dạng sẽ rõ ràng hơn:

```sh
awk -F '[|]' 'NR > 1 && $2 == "ERROR" { print }' "$file"
```

Ở đây `$2` là cột `level`, không phải chuỗi bất kỳ trong dòng.

## 6. Mã thoát `grep`: khớp, không khớp và lỗi

Với cách dùng thông thường, `grep` phân biệt:

| Trạng thái | Exit status thông dụng |
| --- | --- |
| Có ít nhất một dòng khớp và không có lỗi nghiêm trọng | `0` |
| Không có dòng khớp | `1` |
| Lỗi khi đọc tệp, cú pháp hoặc môi trường | Giá trị lớn hơn `1` (thường `2`) |

Đây là một nguyên nhân khiến “không có dữ liệu” **khác** với “chương trình thất bại”. Cách kiểm tra tường minh:

```sh
file='./text-processing-lab/events.psv'

grep -F '|ERROR|' "$file" > /dev/null
status=$?

case "$status" in
    0)
        printf 'Co ban ghi ERROR\n'
        ;;
    1)
        printf 'Khong co ban ghi ERROR\n'
        ;;
    *)
        printf 'Loi khi tim kiem (status=%s)\n' "$status" >&2
        exit "$status"
        ;;
esac
```

Cần lưu `$?` **ngay sau lệnh cần kiểm tra**, trước khi chạy `printf` hoặc bất kỳ lệnh nào khác.

`grep -q` rất tiện để kiểm tra tồn tại, nhưng có quy tắc có thể trả thành công khi tìm thấy kết quả dù một lỗi đọc xảy ra ở nơi khác. Nếu bài toán cần chẩn đoán đầy đủ lỗi I/O, đừng mặc định `-q` là lựa chọn duy nhất.

## 7. Chọn cột đơn giản bằng `cut`

Khi dữ liệu có một ký tự phân cách cố định và không có quoting phức tạp, `cut -d` và `-f` chọn các trường rất nhanh.

```sh
file='./text-processing-lab/events.psv'

# Cột 2 = level, cột 3 = service.
cut -d '|' -f 2,3 "$file"
```

Phần đầu kết quả:

```text
level|service
INFO|api
WARN|api
ERROR|db
INFO|auth
```

Giải thích:

- `-d '|'` đặt dấu phân cách trường là ký tự `|`.
- `-f 2,3` chọn các trường thứ hai và thứ ba.
- `cut` mặc định giữ thứ tự trường theo vị trí trong dòng; **không phải công cụ tổng quát để tái sắp xếp cột tùy ý**.
- Dòng header cũng được xử lý như một dòng bình thường.

### Chọn một cột hoặc một khoảng cột

```sh
# Chỉ tên dịch vụ.
cut -d '|' -f 3 "$file"

# Từ cột 3 trở đi, hữu ích khi phần sau có thể chứa delimiter.
cut -d '|' -f 3- "$file"

# Bỏ header bằng sed trước khi chọn cột.
sed '1d' "$file" | cut -d '|' -f 3
```

`cut` làm việc trên **cấu trúc phân cách theo ký tự**. Nếu có thông điệp `Request | retry`, trường thông điệp sẽ bị tách thêm theo `|` và số cột thay đổi. Lúc đó cần xác định định dạng có escape hay chọn parser thích hợp.

### Dữ liệu không chứa delimiter

Với một dòng không có dấu `|`, `cut -d '|' -f 3` có thể in lại dòng đó theo quy tắc mặc định; đừng coi đó là “cột ba đã được kiểm tra”. Một số phiên bản `cut` có `-s` để loại các dòng không có delimiter; nhưng vẫn nên kiểm tra cấu trúc dòng trước khi phân tích dữ liệu quan trọng.

## 8. `cut -c`, `cut -b` và vấn đề Unicode

Ngoài chọn **trường**, `cut` còn có:

- `-b`: chọn vị trí **byte**.
- `-c`: chọn vị trí **ký tự** theo quy tắc/locale/triển khai.

```sh
printf '%s\n' 'abcdef' | cut -b 1-3
printf '%s\n' 'abcdef' | cut -c 4-6
```

Kết quả lần lượt là `abc` và `def`.

Với văn bản tiếng Việt UTF-8, một ký tự có dấu có thể chiếm **nhiều byte**. Việc `cut -b` chẻ giữa các byte của một ký tự có thể tạo đầu ra UTF-8 không hợp lệ. Khả năng phân biệt `-c` và `-b` đối với ký tự nhiều byte còn phụ thuộc công cụ và locale thực tế. Khi cần xử lý Unicode đúng theo **grapheme cluster** (ví dụ một ký tự hiển thị gồm nhiều code point), `cut` không phải giải pháp phổ quát.

**Quy tắc thực tế:** Để chọn cột **logic**, ưu tiên định dạng có delimiter rõ ràng hoặc parser cấu trúc; không cắt chuỗi theo byte khi dữ liệu chứa Unicode mà yêu cầu là “số ký tự hiển thị”.

## 9. `sed`: chọn dòng và biến đổi một luồng văn bản

`sed` là *stream editor*: nó đọc từng bản ghi văn bản, áp dụng các lệnh biến đổi, rồi đưa kết quả lên stdout. Mặc định, `sed` **không sửa tệp gốc** khi bạn gọi:

```sh
file='./text-processing-lab/events.psv'

sed '1d' "$file"
```

Lệnh `1d` xóa **dòng đầu trong output**, nên bỏ header. Bản thân `events.psv` vẫn giữ nguyên.

### Chỉ in một khoảng dòng

```sh
# -n: không in mặc định; p: chủ động in.
sed -n '2,5p' "$file"
```

Kết quả gồm các dòng số 2, 3, 4, 5 của tệp, tức bốn sự kiện đầu, không có header.

### Thay thế văn bản

```sh
# In bản xem trước: thay "timeout" bằng "TIMEOUT".
sed 's/timeout/TIMEOUT/g' "$file"
```

Lệnh `s/old/new/g` thay tất cả những lần khớp **trên từng dòng**. Nó không ghi đè dữ liệu nguồn; chỉ đầu ra được thay đổi. Nếu muốn chọn một dòng rồi biến đổi:

```sh
sed -n '/|ERROR|/s/timeout/TIMEOUT/gp' "$file"
```

Tuy nhiên, mẫu ở ví dụ là mẫu regex của `sed`, không phải `grep -F`; ký tự có ý nghĩa regex cần được cân nhắc khi biến được sinh từ đầu vào bên ngoài.

### `sed -i` có phải POSIX không?

Không nên coi `sed -i` là cú pháp POSIX phổ quát. GNU sed và BSD/macOS sed có thể khác nhau về cú pháp sao lưu tại chỗ. Với tác vụ quan trọng, cách an toàn hơn là:

1. Sinh đầu ra mới vào **tệp tạm trong thư mục được kiểm soát**.
2. Kiểm tra lệnh có thành công và dữ liệu có đúng không.
3. Chỉ thay tệp đích khi đã xác minh, với chính sách sao lưu, quyền và thay thế tệp phù hợp.

Đừng chuyển hướng đọc và ghi **cùng một tệp** bằng `sed ... "$file" > "$file"`: shell có thể cắt ngắn đích **trước khi sed đọc**, dẫn đến mất nội dung.

## 10. `tr`: đổi từng ký tự và chuẩn hóa đơn giản

`tr` đọc **stdin**, biến đổi ký tự theo các tập được chỉ định, rồi ghi stdout. Nó thích hợp cho tác vụ đổi hoa/thường hoặc thay những ký tự đơn giản:

```sh
printf 'hello world\n' | tr '[:lower:]' '[:upper:]'
```

Kết quả:

```text
HELLO WORLD
```

Ví dụ thay dấu `:` thành dấu `|`:

```sh
printf 'alpha:beta:gamma\n' | tr ':' '|'
```

Kết quả là `alpha|beta|gamma`.

Một số cách dùng phổ biến:

| Cú pháp | Công dụng |
| --- | --- |
| `tr '[:lower:]' '[:upper:]'` | Chuyển chữ thường thành chữ hoa theo locale phù hợp. |
| `tr -d '\r'` | Xóa byte/ký tự carriage return trong dữ liệu dạng text đơn giản; cần cân nhắc dữ liệu thực tế. |
| `tr -s ' '` | Nén chuỗi dấu cách liên tiếp thành một dấu cách. |
| `tr ':' '|'` | Đổi một ký tự phân cách thành ký tự khác. |

**Giới hạn:** `tr` không hiểu hàng, cột, quoting của CSV hay cấu trúc JSON. Thay tất cả dấu `,` thành `|` trong CSV có thể làm hỏng dữ liệu nếu dấu phẩy nằm trong một trường trích dẫn. Chức năng đổi hoa/thường Unicode cũng phụ thuộc môi trường và không thay thế thư viện xử lý Unicode chuyên dụng.

## 11. `awk`: công cụ mạnh để lọc và xử lý theo cột

Nếu cần kiểm tra **giá trị một cột cụ thể**, chọn cột theo thứ tự mới hoặc tính số lượng, `awk` thường phù hợp hơn chuỗi nhiều `grep`/`cut`.

Dữ liệu mẫu phân cách bằng `|`; `awk -F` nhận một **biểu thức chính quy** để xác định delimiter. Để ghi rõ dấu pipe literal, dùng biểu thức lớp ký tự `[|]`:

```sh
file='./text-processing-lab/events.psv'

awk -F '[|]' 'NR > 1 && $2 == "ERROR" { print $3, $4 }' "$file"
```

Kết quả:

```text
db Connection refused
auth Invalid token
api Upstream timeout
```

Các ký hiệu cần hiểu:

| Ký hiệu `awk` | Ý nghĩa |
| --- | --- |
| `-F '[|]'` | Tách trường dựa trên dấu `|` literal. |
| `$0` | Toàn bộ bản ghi hiện tại. |
| `$1`, `$2`, `$3` | Giá trị trường thứ nhất, thứ hai, thứ ba. |
| `NF` | Số trường trong bản ghi hiện tại. |
| `NR` | Số bản ghi/dòng đã đọc từ đầu luồng đầu vào. |
| `FNR` | Số bản ghi trong **tệp hiện tại**; khác `NR` khi đọc nhiều tệp. |
| `BEGIN { ... }` | Khối chạy trước khi xử lý bản ghi. |
| `END { ... }` | Khối chạy sau khi đọc xong đầu vào. |
| `print` | In đầu ra. |
| `printf` | In theo định dạng, không tự thêm newline nếu format không yêu cầu. |

`NR > 1` bỏ header của **tệp đầu tiên**. Nếu đọc nhiều tệp đều có header, dùng điều kiện như `FNR > 1` để bỏ header từng tệp.

### Vì sao không dùng `grep ERROR | cut ...` cho mọi bài?

Chuỗi `grep` rồi `cut` lọc theo **toàn dòng**, không thể bảo đảm từ `ERROR` chỉ nằm ở cột `level`. Với `awk`, điều kiện `$2 == "ERROR"` thể hiện trực tiếp quy tắc nghiệp vụ. Khi dữ liệu có quoting hoặc cấu trúc phức tạp, ngay cả `awk -F` cũng có giới hạn và cần parser thích hợp.

## 12. Chọn và sắp lại thứ tự cột bằng `awk`

`cut` thích hợp chọn các trường giữ thứ tự vốn có. Với `awk`, có thể tạo đầu ra theo thứ tự và định dạng mới:

```sh
file='./text-processing-lab/events.psv'

awk -F '[|]' '
BEGIN {
    OFS = "|"
}
NR == 1 {
    print "service", "level", "timestamp"
    next
}
{
    print $3, $2, $1
}
' "$file"
```

Phần đầu đầu ra:

```text
service|level|timestamp
api|INFO|2026-12-01T09:00:00Z
api|WARN|2026-12-01T09:00:01Z
db|ERROR|2026-12-01T09:00:02Z
```

- `OFS` là **Output Field Separator**; mặc định thường là dấu cách.
- `print $3, $2, $1` in theo thứ tự mong muốn và chèn `OFS` giữa các giá trị.
- `NR == 1` in header mới rồi `next` để bỏ qua khối xử lý bản ghi dữ liệu.

Nếu dùng `print $3 "|" $2 "|" $1`, bạn đang nối chuỗi thủ công. Dùng `OFS` rõ ràng hơn khi có nhiều cột.

### Tạo cột mới

Ví dụ thêm cột đánh dấu bản ghi lỗi:

```sh
awk -F '[|]' '
BEGIN { OFS = "|" }
NR == 1 {
    print $0, "is_error"
    next
}
{
    is_error = ($2 == "ERROR") ? 1 : 0
    print $0, is_error
}
' "$file"
```

Điều kiện dạng `condition ? true_value : false_value` trả `1` nếu level là `ERROR`, ngược lại `0`. Chú ý biểu thức `$0` in toàn bộ bản ghi gốc, sau đó `OFS` được thêm trước cột mới.

## 13. Lọc bằng điều kiện kết hợp trong `awk`

Khi cần kết hợp nhiều điều kiện, việc viết thẳng biểu thức trong `awk` thường rõ ràng:

```sh
# Chỉ lỗi thuộc dịch vụ api.
awk -F '[|]' '
NR > 1 && $2 == "ERROR" && $3 == "api" {
    print $1, $4
}
' "$file"
```

Kết quả:

```text
2026-12-01T09:00:07Z Upstream timeout
```

### So sánh chuỗi và regex trong awk

```sh
# So sánh chính xác cột level:
awk -F '[|]' 'NR > 1 && $2 == "WARN" { print }' "$file"

# Tìm chuỗi theo biểu thức chính quy trong cột message:
awk -F '[|]' 'NR > 1 && $4 ~ /Connection/ { print }' "$file"
```

`==` là phép so sánh giá trị chuỗi (trong điều kiện này), còn `~ /Connection/` kiểm tra khớp regex. Với chuỗi có nguồn gốc từ người dùng, cần phân biệt rõ họ nhập **literal** hay **regex**; không tùy tiện nối giá trị không tin cậy thành mã `awk`:

```text
# MẪU KHÔNG AN TOÀN / DỄ LỖI — KHÔNG DÙNG:
awk '$3 == "'$USER_VALUE'" { print }' events.psv
```

Nếu cần dùng một giá trị đã được xác thực và không chứa các ký tự có ý nghĩa escape, có thể truyền qua `-v`:

```sh
service='api'
awk -F '[|]' -v target="$service" '
NR > 1 && $3 == target { print }
' "$file"
```

Tùy phiên bản awk, `-v` có thể diễn giải chuỗi escape như `\n`, `\t`; nó **không phải một cơ chế vận chuyển dữ liệu nhị phân nguyên vẹn**. Đối với dữ liệu tùy ý, cần lựa chọn một giao thức truyền dữ liệu rõ ràng hoặc parser phù hợp.

## 14. Đếm bản ghi và tổng hợp theo nhóm

Một lợi thế lớn của `awk` là có thể tăng biến đếm theo từng giá trị:

```sh
awk -F '[|]' '
NR > 1 {
    count[$2]++
}
END {
    for (level in count) {
        print level, count[level]
    }
}
' "$file" | LC_ALL=C sort
```

Kết quả dự kiến:

```text
ERROR 3
INFO 3
WARN 2
```

Giải thích:

- `count[$2]++` tăng số dòng theo giá trị của cột `level`.
- Mảng kết hợp `count` có khóa là chuỗi `ERROR`, `INFO`, `WARN`.
- Thứ tự duyệt mảng kết hợp của `awk` **không được đảm bảo**; vì vậy dùng `sort` nếu cần đầu ra ổn định.
- `LC_ALL=C sort` đặt locale sắp xếp cho **một lệnh sort**, không sửa toàn bộ môi trường shell.

### Đếm theo dịch vụ

```sh
awk -F '[|]' '
NR > 1 { count[$3]++ }
END {
    for (service in count) {
        print service, count[service]
    }
}
' "$file" | LC_ALL=C sort
```

Kết quả:

```text
api 4
auth 2
db 2
```

Khi chỉ đếm dòng, không nhất thiết phải dùng `grep | wc -l`; một phép đếm trong `awk` thường tránh tạo nhiều tiến trình và thể hiện chính xác điều kiện theo cột.

## 15. `sort` và `uniq`: sắp xếp rồi mới gom trùng

`sort` sắp xếp các dòng. `uniq` thường chỉ gom **những dòng trùng nằm liền nhau**, nên để đếm tất cả giá trị giống nhau trong một tập dữ liệu không được sắp, cần sắp trước:

```sh
sed '1d' "$file" |
    cut -d '|' -f 3 |
    LC_ALL=C sort |
    uniq -c
```

Kết quả có thể có khoảng trắng căn lề ở đầu:

```text
      4 api
      2 auth
      2 db
```

**Nếu bỏ `sort`**, các lần xuất hiện của `api` không liên tiếp trong dữ liệu mẫu sẽ không được gom thành một nhóm duy nhất.

Các thao tác thường dùng:

| Cú pháp | Mục đích |
| --- | --- |
| `sort file` | Sắp xếp dòng theo quy tắc locale mặc định. |
| `LC_ALL=C sort` | Sắp xếp theo quy tắc locale C, tiện để tái lập kết quả byte/ASCII đơn giản. |
| `sort -u file` | Sắp xếp và loại dòng trùng. |
| `uniq -c` | Đếm các nhóm dòng giống nhau **liền kề**. |
| `sort -n` | Sắp theo giá trị số, khác sort từ điển. |
| `sort -r` | Đảo thứ tự sort. |
| `sort -t '|' -k 2,2` | Dùng `|` làm delimiter và chọn trường thứ hai làm khóa sort. |

### Đừng sắp xếp header như bản ghi

Nếu muốn sắp dữ liệu theo `level`, bỏ header hoặc xử lý riêng:

```sh
sed '1d' "$file" | LC_ALL=C sort -t '|' -k 2,2
```

Nếu yêu cầu đưa header trở lại đầu báo cáo, hãy in riêng header rồi nối với kết quả đã sắp — không để một header tùy ý đi vào cùng phép sort mà kỳ vọng nó tự đứng đầu.

## 16. `wc`, `head`, `tail` và việc hiểu “đếm”

Một số lệnh nhỏ rất hữu ích khi quan sát trước khi viết pipeline dài:

```sh
# Số dòng trong tệp, gồm cả header.
wc -l < "$file"

# Năm dòng đầu (bao gồm header).
head -n 5 "$file"

# Ba dòng cuối.
tail -n 3 "$file"
```

Với tệp mẫu và newline cuối dòng đầy đủ, `wc -l < "$file"` in `9`, không phải `8`, vì **header cũng là một dòng**.

`wc -l` theo quy tắc POSIX đếm **ký tự xuống dòng**, không nhất thiết bằng số bản ghi logic nếu dòng cuối không kết thúc bằng newline. Trong dữ liệu thực tế, muốn đếm bản ghi sau header có thể dùng:

```sh
awk 'NR > 1 { count++ } END { print count + 0 }' "$file"
```

Kết quả là `8`. Dùng `count + 0` bảo đảm khi không có dòng dữ liệu, kết quả được in là `0` thay vì chuỗi rỗng.

**Cẩn trọng với pipeline chứa `head`:** Khi `head` đã lấy đủ số dòng, nó có thể đóng đầu đọc pipe. Tiến trình sản xuất ở bên trái có thể gặp `SIGPIPE` hoặc exit status khác thường; đó không nhất thiết là lỗi dữ liệu. Với tác vụ cần kiểm tra trạng thái đầy đủ của nguồn, đừng chỉ xem status của `head`.

## 17. Xây một pipeline từ các bước nhỏ

Mục tiêu: **tìm các sự kiện lỗi, lấy tên dịch vụ, rồi đếm lỗi theo dịch vụ**.

### Bước 1 — Tìm dòng có level ERROR

```sh
grep -F '|ERROR|' "$file"
```

Trong bộ dữ liệu mẫu: ba dòng.

### Bước 2 — Chọn tên dịch vụ

```sh
grep -F '|ERROR|' "$file" |
    cut -d '|' -f 3
```

Kết quả:

```text
db
auth
api
```

### Bước 3 — Sắp xếp

```sh
grep -F '|ERROR|' "$file" |
    cut -d '|' -f 3 |
    LC_ALL=C sort
```

Kết quả:

```text
api
auth
db
```

### Bước 4 — Đếm theo dịch vụ

```sh
grep -F '|ERROR|' "$file" |
    cut -d '|' -f 3 |
    LC_ALL=C sort |
    uniq -c
```

Kết quả:

```text
      1 api
      1 auth
      1 db
```

Pipeline trên đúng với dữ liệu mẫu có định dạng đơn giản. Tuy nhiên, điều kiện `grep` tìm toàn dòng và `cut` không phân tích CSV chuẩn. Nếu yêu cầu là cột `level` phải **bằng chính xác `ERROR`**, phiên bản `awk` thể hiện ý định rõ hơn:

```sh
awk -F '[|]' '
NR > 1 && $2 == "ERROR" {
    count[$3]++
}
END {
    for (service in count) {
        print service, count[service]
    }
}
' "$file" | LC_ALL=C sort
```

Kết quả:

```text
api 1
auth 1
db 1
```

## 18. Biến đổi cột `message` nhưng không sửa file gốc

Mục tiêu: chuẩn hóa thông điệp có từ `timeout` thành chữ hoa để người đọc dễ phát hiện, chỉ áp dụng cho cột `message`.

Một cách làm với `awk`:

```sh
awk -F '[|]' '
BEGIN { OFS = "|" }
NR == 1 {
    print
    next
}
{
    gsub(/timeout/, "TIMEOUT", $4)
    print $1, $2, $3, $4
}
' "$file"
```

`gsub` thay mọi lần khớp regex trong biến/chuỗi được chỉ định; ở đây `$4` là thông điệp. Dòng có `Upstream timeout` trở thành `Upstream TIMEOUT`. Các dòng khác được in theo bốn cột.

**Giới hạn thiết kế:** Nếu một bản ghi có hơn bốn cột do thông điệp chứa dấu `|`, đoạn trên sẽ không tự nối lại những phần dư. Đừng dùng nó cho dữ liệu không được bảo đảm đúng schema.

### Dùng `sed` khi chỉ cần thay chuỗi toàn dòng

```sh
sed 's/timeout/TIMEOUT/g' "$file"
```

Đây là cách ngắn hơn khi yêu cầu không phụ thuộc cột. Dù cách này đúng cho tệp mẫu, bạn phải kiểm tra xem việc thay **mọi chỗ xuất hiện** có phù hợp nghiệp vụ không.

## 19. Kiểm tra cấu trúc dữ liệu trước khi tính

Để một pipeline đáng tin cậy, bước đầu nên phát hiện bản ghi lỗi cấu trúc. Với định dạng mẫu quy định **đúng bốn trường, không có dấu `|` trong trường**, có thể kiểm tra:

```sh
awk -F '[|]' '
NF != 4 {
    printf "Bad row %d: found %d fields\n", NR, NF
    invalid = 1
}
END {
    exit invalid
}
' "$file" >&2

status=$?
if [ "$status" -ne 0 ]; then
    printf 'Du lieu khong dung dinh dang\n' >&2
    exit "$status"
fi
```

Ở đây:

- `NF != 4` phát hiện dòng thiếu hoặc thừa delimiter.
- `printf` của `awk` xuất thông báo; `>&2` bên ngoài chuyển **stdout của cả lệnh awk** sang stderr để báo lỗi.
- `END { exit invalid }` trả `0` nếu không có lỗi, `1` nếu có lỗi trong trường hợp đơn giản này.
- Không dùng `grep` hoặc `cut` để suy một file luôn có số trường cố định khi chưa xác minh.

Kiểm tra số trường **chưa đủ** để bảo đảm dữ liệu đúng nghiệp vụ. Ví dụ một dòng có bốn trường nhưng `level=OTHER` hoặc timestamp không hợp lệ vẫn cần các phép kiểm tra riêng.

### Kiểm tra header

```sh
first_line=$(sed -n '1p' "$file")

if [ "$first_line" != 'timestamp|level|service|message' ]; then
    printf 'Header khong dung\n' >&2
    exit 2
fi
```

Command substitution bỏ newline cuối kết quả; trong trường hợp header một dòng text đơn giản, việc này phù hợp. Với dữ liệu nhị phân hoặc tên tệp tùy ý, command substitution không phải cơ chế vận chuyển nguyên vẹn.

## 20. Phân biệt CSV thật với “chuỗi có dấu phân cách”

Một dòng CSV có thể chứa dấu phẩy **bên trong dấu nháy kép**:

```csv
id,name,comment
1,"Lan, Nguyen","Need review"
2,Minh,"Done"
```

Nếu dùng:

```sh
cut -d ',' -f 2
```

trên tệp CSV này, bạn sẽ không lấy đúng cột `name` của bản ghi đầu: `cut` không hiểu dấu phẩy nằm trong cặp nháy kép theo quy tắc CSV.

Dữ liệu CSV thật có thể chứa:

- Dấu phẩy, chấm phẩy hoặc delimiter riêng **trong một trường được quote**.
- Dấu nháy được escape bằng cách nhân đôi: `""`.
- Newline trong trường quoted.
- Quy tắc encoding, dấu BOM và dòng tiêu đề.
- Trường trống, giá trị `NULL` theo quy ước riêng của hệ thống.

Vì thế:

| Loại dữ liệu | Lựa chọn thường hợp lý |
| --- | --- |
| Log thuần, mỗi dòng là một bản ghi, tìm text | `grep`, `sed`, `awk` |
| TSV đơn giản, không có tab trong trường | `cut -f`, `awk -F '\t'` với kiểm tra tương thích |
| PSV tự thiết kế, đã bảo đảm không có `|` trong trường | `cut -d '|'`, `awk -F '[|]'` |
| CSV tuân thủ quoting chuẩn | Parser CSV như `Import-Csv` trong PowerShell hoặc thư viện CSV chuyên dụng |
| JSON / JSON Lines | JSON parser phù hợp, ví dụ `ConvertFrom-Json` hoặc công cụ chuyên dụng |
| Dữ liệu nhị phân | API byte hoặc công cụ native xử lý binary; không đưa qua text pipeline |

**Không dùng cách tách thủ công để xử lý dữ liệu có schema phức tạp.** Dữ liệu “nhìn giống một bảng” chưa chắc có thể phân tích đúng bằng dấu phân cách đơn.

## 21. Newline, CRLF, encoding và locale

Các tiện ích POSIX thường xử lý dữ liệu dưới dạng **dòng**. Trong thực tế có những khác biệt dễ gây lỗi:

1. **LF** là ký tự kết thúc dòng phổ biến trên Unix.
2. **CRLF** hay gặp ở tệp Windows; ký tự `CR` có thể còn lại trong trường cuối khi công cụ POSIX chỉ phân tách theo `LF`.
3. **UTF-8** có ký tự nhiều byte; `cut -b` hoặc các công cụ ở locale không phù hợp có thể xử lý không đúng “ký tự hiển thị”.
4. **Locale** có thể ảnh hưởng đến regex lớp ký tự, so sánh hoa/thường và thứ tự `sort`.
5. **BOM** ở đầu tệp có thể làm tên cột đầu hoặc chuỗi so sánh không khớp.

Ví dụ, khi tệp CRLF được đọc trong một môi trường chỉ nhận LF là dấu xuống dòng, cột cuối `message` có thể kết thúc bằng carriage return. Điều kiện `$4 == "Upstream timeout"` khi đó có thể không khớp dù màn hình hiển thị rất giống.

### Sắp xếp tái lập cho dữ liệu ASCII đơn giản

```sh
LC_ALL=C sort
```

đặt locale `C` chỉ cho lệnh `sort` khi được sử dụng dạng biến trước lệnh. Điều này giúp đầu ra ổn định trong bài thực hành nhưng **không phải** giải pháp ngôn ngữ học cho việc sắp xếp tiếng Việt. Nếu cần thứ tự tiếng Việt đúng theo quy tắc ngôn ngữ và Unicode, dùng thư viện hoặc cơ chế collation chuyên dụng.

### Không biến đổi byte nếu chỉ muốn tìm text

Dùng `tr -d '\r'` để chuẩn hóa CRLF có thể hữu ích cho log text đơn giản, nhưng xóa tất cả CR có thể làm thay đổi nội dung dữ liệu nếu CR được phép xuất hiện trong trường. Cần hiểu định dạng trước khi chuẩn hóa.

## 22. Shell, biến và quoting khi ghép pipeline

Ba quy tắc cơ bản:

**1. Quote đường dẫn và biến dữ liệu.**

```sh
file='./text-processing-lab/events.psv'
grep -F '|ERROR|' "$file"
```

Nếu đường dẫn chứa dấu cách, `"$file"` vẫn là một đối số. Không viết `grep ERROR $file` nếu `file` do bên ngoài cung cấp.

**2. Đừng ghép dữ liệu thành shell code bằng `eval`.**

```text
# KHÔNG AN TOÀN — KHÔNG CHẠY:
eval "grep $user_pattern $file"
```

Dữ liệu từ người dùng có thể chứa những ký tự mà một lượt phân tích cú pháp mới hiểu thành lệnh. Hãy truyền các giá trị bằng **đối số đã quote**, dùng `grep -F -e "$user_pattern" "$file"` khi yêu cầu là tìm literal.

**3. Đừng đọc file theo cách chia theo dấu cách nếu muốn giữ nguyên từng dòng.**

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < "$file"
```

`IFS=` ngăn việc `read` loại dấu cách đầu/cuối theo quy tắc tách trường; `-r` giữ backslash literal; điều kiện thêm giúp xử lý dòng cuối không có newline. Dạng `done < "$file"` thường cho vòng lặp chạy trong shell hiện tại, khác với một số pipeline đặt vòng `while` trong subshell.

## 23. Mã thoát trong pipeline: không chỉ nhìn dòng cuối

Trong nhiều shell POSIX, exit status của một pipeline thông thường là exit status của **lệnh cuối**. Ví dụ:

```sh
grep -F 'NOT_PRESENT' "$file" | cut -d '|' -f 3
printf 'Pipeline status: %s\n' "$?"
```

Nếu `grep` không tìm thấy dòng, nó trả `1`, nhưng `cut` có thể đọc đầu vào rỗng và kết thúc thành công với status `0`. Vì thế dòng hiển thị cuối có thể là `Pipeline status: 0`. Điều này **không** chứng minh lệnh đầu có kết quả khớp.

Bash có thể bật `set -o pipefail` để thay đổi cách tính status pipeline, nhưng **đây không phải khả năng bảo đảm có trên mọi POSIX `sh`**. `pipefail` vẫn không tự phân biệt “không có dòng khớp” với “I/O lỗi” theo nghiệp vụ.

### Cách kiểm tra tách bước trong POSIX sh

```sh
file='./text-processing-lab/events.psv'

# Chỉ minh họa logic; output trung gian có thể xử lý riêng.
if grep -F '|ERROR|' "$file" > /dev/null; then
    printf 'Found at least one error record\n'
else
    status=$?
    if [ "$status" -eq 1 ]; then
        printf 'No matching error record\n'
    else
        printf 'Search failed: %s\n' "$status" >&2
        exit "$status"
    fi
fi
```

Trong quy trình sản xuất cần giữ kết quả trung gian, nên dùng tệp tạm trong thư mục kiểm soát và kiểm tra từng bước trước khi chuyển dữ liệu cho bước kế tiếp. Nếu cần **độ tin cậy cao**, đừng chỉ viết một pipeline dài rồi tin status của lệnh cuối.

## 24. PowerShell: lọc **dòng văn bản** bằng `Select-String`

PowerShell có lệnh `Select-String` với ý tưởng gần `grep`, nhưng đầu ra thường là **đối tượng `MatchInfo`**, không phải văn bản trần.

```powershell
$file = './text-processing-lab/events.psv'

Select-String -Path $file -Pattern '|ERROR|' -SimpleMatch
```

`-SimpleMatch` yêu cầu tìm literal, tránh hiểu dấu `|` là toán tử regex. Để chỉ lấy **nội dung dòng đã khớp**:

```powershell
Select-String -Path $file -Pattern '|ERROR|' -SimpleMatch |
    Select-Object -ExpandProperty Line
```

Đầu ra gồm ba dòng `ERROR`, tương ứng kết quả `grep -F`. Nếu cần vị trí hoặc tên file của kết quả, đối tượng `MatchInfo` còn có thông tin như `LineNumber`, `Path` và `Matches` tùy cách gọi.

### Dùng `Where-Object` với chuỗi văn bản

```powershell
Get-Content -LiteralPath $file |
    Where-Object { $_ -like '*|ERROR|*' }
```

Ở đây:

- `Get-Content` đọc các dòng text theo quy tắc encoding của PowerShell.
- `$_` là giá trị đang được xét trong pipeline.
- `-like` dùng wildcard của PowerShell, **không phải** regex POSIX.
- `*|ERROR|*` là mẫu wildcard chứa `|` literal.

Muốn regex, dùng `-match`; muốn so sánh chính xác một trường, nên parse dữ liệu thành đối tượng thay vì tìm trong toàn bộ dòng.

## 25. PowerShell: chọn cột và lọc bản ghi có cấu trúc

Vì bộ dữ liệu mẫu có header và các trường được ngăn bằng `|`, PowerShell có thể đọc nó như dữ liệu CSV dùng delimiter tùy chỉnh, **với điều kiện định dạng tuân thủ quy tắc parser CSV**.

```powershell
$file = './text-processing-lab/events.psv'

$rows = Import-Csv -LiteralPath $file -Delimiter '|'

$rows |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message
```

Kết quả là ba đối tượng có các thuộc tính `timestamp`, `service`, `message`, không phải ba dòng text chỉ vì có dấu `|`.

### Khác biệt giữa chọn cột dạng text và chọn property

| Yêu cầu | POSIX/Bash | PowerShell |
| --- | --- | --- |
| Tìm literal trong dòng | `grep -F '|ERROR|'` | `Select-String -SimpleMatch -Pattern '|ERROR|'` |
| Lọc theo cột `level` | `awk -F '[|]' '$2=="ERROR"'` | `Where-Object { $_.level -eq 'ERROR' }` sau `Import-Csv` |
| Chọn hai cột | `cut -d '|' -f 2,3` | `Select-Object level, service` |
| Tính số bản ghi | `awk 'END{print NR}'` | `($rows | Measure-Object).Count` hoặc `$rows.Count` khi kiểu phù hợp |
| Thay text trên dòng | `sed 's/old/new/g'` | Toán tử `-replace` với regex hoặc `.Replace()` cho literal |
| Xuất CSV đúng quoting | Dùng parser/serializer CSV chuyên dụng | `Export-Csv -NoTypeInformation` |

**Quan trọng:** `Select-Object` chọn **thuộc tính đối tượng**; nó không làm một chuỗi `"a|b|c"` tự trở thành đối tượng có cột `a`, `b`, `c`. Bước parse (`Import-Csv`) mới cung cấp schema.

### Chuyển bộ dữ liệu mẫu sang CSV dấu phẩy

```powershell
$file = './text-processing-lab/events.psv'

Import-Csv -LiteralPath $file -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message |
    Export-Csv -LiteralPath './text-processing-lab/errors.csv' -NoTypeInformation
```

`Export-Csv` xử lý dấu phẩy và quoting theo định dạng CSV, phù hợp hơn việc nối chuỗi thủ công. Encoding/BOM mặc định của `Export-Csv` có thể khác nhau giữa Windows PowerShell 5.1 và PowerShell 7; nếu file là giao diện cho chương trình khác, phải thống nhất encoding và newline ngay trong yêu cầu.

### Không nên dùng `Format-Table` như bước xuất dữ liệu có cấu trúc

```powershell
$rows | Format-Table level, service
```

`Format-Table` tạo thông tin trình bày cho người đọc. Nếu sau đó `>` ra tệp, bạn lưu **bảng text đã định dạng**, không phải CSV có thể parse lại chính xác. Muốn trao đổi dữ liệu, dùng `Export-Csv`, `ConvertTo-Json` hoặc serializer phù hợp.

## 26. PowerShell: biến đổi giá trị và nhóm theo cột

PowerShell cho phép tạo thuộc tính tính toán khi chọn dữ liệu:

```powershell
$file = './text-processing-lab/events.psv'
$rows = Import-Csv -LiteralPath $file -Delimiter '|'

$rows |
    Select-Object timestamp, service, @{
        Name = 'is_error'
        Expression = { $_.level -eq 'ERROR' }
    }
```

Thuộc tính `is_error` có giá trị Boolean (`True` hoặc `False`) dựa trên cột `level`.

### Đếm theo level bằng Group-Object

```powershell
$rows |
    Group-Object -Property level |
    Sort-Object -Property Name |
    Select-Object Name, Count
```

Kết quả gồm ba nhóm `ERROR = 3`, `INFO = 3`, `WARN = 2`. Đây là phép nhóm **đối tượng theo thuộc tính**, không cần parse đầu ra đã format của `sort | uniq`.

### Biến đổi chuỗi literal

Với dữ liệu text:

```powershell
$message = 'Upstream timeout'

# .Replace() thay chuỗi literal, không dùng regex.
$message.Replace('timeout', 'TIMEOUT')
```

Nếu dùng:

```powershell
$message -replace 'timeout', 'TIMEOUT'
```

thì PowerShell hiểu toán hạng tìm kiếm là **regex**. Khi giá trị cần tìm do người dùng nhập và yêu cầu là literal, `.Replace()` hoặc thao tác escape regex thích hợp rõ nghĩa hơn.

## 27. Khác biệt luồng byte và đối tượng khi dùng PowerShell

PowerShell pipeline giữa cmdlet **truyền đối tượng .NET**, không đơn giản là kênh byte như pipeline POSIX thường dùng giữa các native programs.

Ví dụ:

```powershell
Get-Process |
    Where-Object { $_.CPU -gt 0 } |
    Select-Object ProcessName, CPU
```

Lệnh này làm việc với thuộc tính `CPU` dạng số/nullable trên đối tượng tiến trình; không cần tách cột trong bảng text bằng dấu cách.

Còn POSIX:

```sh
ps | grep ...
```

thường xử lý **văn bản đã được định dạng** từ `ps`; khoảng trắng trong output và cách đặt cột có thể thay đổi theo nền tảng. Với tác vụ PowerShell, hãy ưu tiên lọc đối tượng **trước khi** biến chúng thành văn bản.

### Chú ý khi dùng native tool trong PowerShell

Lệnh native như `grep.exe` hoặc `sort.exe` không đồng nhất với `Select-String`/`Sort-Object`. Trong PowerShell, `sort` thường là alias của `Sort-Object`, không phải tiện ích Unix `sort`. `where` cũng có thể là alias của `Where-Object`, khác `where.exe` trên Windows.

Để biết lệnh nào được gọi:

```powershell
Get-Command sort -All
Get-Command Where-Object
```

Trên một máy có WSL/Git Bash, việc công cụ Unix có tồn tại và cách giải mã stdout phụ thuộc tiến trình thực thi. Khi cần xử lý byte nhị phân, đừng áp dụng các phương pháp tách văn bản của bài học này.

## 28. Một pipeline thực tế: báo cáo lỗi theo dịch vụ

Mục tiêu: xuất báo cáo **dịch vụ và số lỗi** từ `events.psv`, với thứ tự ổn định. Có thể giải bằng hai hướng.

### Cách A — POSIX sh với awk + sort

```sh
#!/bin/sh

file='./text-processing-lab/events.psv'

if [ ! -r "$file" ]; then
    printf 'Cannot read file: %s\n' "$file" >&2
    exit 1
fi

awk -F '[|]' '
NR == 1 { next }
$2 == "ERROR" {
    errors[$3]++
}
END {
    for (service in errors) {
        printf "%s|%d\n", service, errors[service]
    }
}
' "$file" | LC_ALL=C sort
```

Kết quả:

```text
api|1
auth|1
db|1
```

Đây là pipeline gọn và phù hợp với dữ liệu mẫu đã biết. Tuy vậy, nếu cần **bắt lỗi đọc của awk một cách nghiêm ngặt**, không nên chỉ dựa trên exit status của `sort` trong pipeline POSIX. Có thể chia thành hai bước qua tệp tạm đã kiểm soát, kiểm tra status của `awk` trước khi sắp xếp.

### Cách B — PowerShell với đối tượng

```powershell
$file = './text-processing-lab/events.psv'

Import-Csv -LiteralPath $file -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Group-Object -Property service |
    Sort-Object -Property Name |
    Select-Object @{Name='service';Expression={$_.Name}}, Count
```

Với dữ liệu mẫu, báo cáo cũng có `api 1`, `auth 1`, `db 1`. Nếu cần ghi ra tệp CSV, nối `Export-Csv` thay vì dùng `Format-Table` như dữ liệu trung gian.

**Không có một công cụ luôn tốt nhất.** Nếu nguồn là log text đơn giản, công cụ POSIX ngắn gọn và dễ kết hợp. Nếu nguồn là dữ liệu có cột rõ ràng hoặc PowerShell cmdlet đã trả đối tượng, xử lý theo property thường giảm nhu cầu tự parse chuỗi.

## 29. Kiểm tra tính đúng đắn, hiệu năng và tính tái lập

Khi một lệnh chạy được với 8 dòng mẫu, chưa chắc nó đúng với 8 triệu dòng. Hãy xem xét:

### Giới hạn bộ nhớ

- `grep`, `sed`, `cut`, `tr`, nhiều biểu thức `awk` và vòng `read` có thể xử lý theo luồng, không cần giữ toàn bộ tệp.
- `sort` phải tổ chức dữ liệu để sắp xếp và có thể dùng bộ nhớ/tệp tạm; chi phí khác với chỉ lọc.
- `awk` nhóm theo khóa cần lưu bộ đếm cho các khóa gặp phải; số khóa rất lớn có thể tiêu tốn bộ nhớ.
- `Get-Content` trong pipeline có thể xử lý lần lượt, nhưng `$rows = Import-Csv ...` thường giữ toàn bộ đối tượng trong biến; cân nhắc quy mô dữ liệu.

### Tính ổn định của kết quả

- Dùng locale rõ ràng khi muốn thứ tự `sort` tái lập cho tập ASCII.
- Không dựa vào thứ tự duyệt mảng kết hợp của `awk`.
- Không mặc định `uniq` tự gom các bản ghi không kề nhau.
- Xác định rõ xử lý header, dòng cuối không có newline, CRLF, BOM và trường trống.
- Có kế hoạch xử lý file lỗi, tệp trùng tên, đường dẫn không đáng tin và mã thoát khác `0`.

### Thử các trường hợp biên

| Trường hợp | Điều cần kiểm tra |
| --- | --- |
| Tệp chỉ có header | Kết quả đếm nên là `0`, không phải chuỗi rỗng khó hiểu. |
| Không có dòng ERROR | `grep` có status `1`; có phải nghiệp vụ coi đây là bình thường? |
| Cột `message` chứa delimiter | Parser có còn phân biệt đúng trường? |
| Dòng cuối thiếu newline | `wc -l` và `read` có đếm/đọc giống nhau không? |
| Tên file chứa khoảng trắng | Đã quote mọi biến đường dẫn? |
| Chuỗi tìm bắt đầu bằng `-` hoặc chứa `*` | Có dùng `-e` và `-F` nếu tìm literal? |
| Văn bản tiếng Việt | Công cụ và locale có xử lý Unicode đúng yêu cầu? |
| Pipeline đầu lỗi, cuối thành công | Có bỏ sót status lỗi của lệnh đầu? |
| File đích đã tồn tại | Redirection `>` có thể cắt ngắn dữ liệu cũ? |

## 30. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách đúng hơn |
| --- | --- | --- |
| `grep "$user_text"` khi chỉ muốn tìm literal | Ký tự regex có thể đổi ý nghĩa tìm kiếm. | `grep -F -e "$user_text"` |
| `cut -d ','` để parse CSV có quoted fields | Cột chứa dấu phẩy bị tách sai. | Dùng parser CSV. |
| `grep ERROR | cut ...` để lọc đúng cột level | Có thể khớp `ERROR` ở cột message. | `awk -F '[|]' '$2=="ERROR"'` hoặc parser bảng. |
| `uniq -c` trên dữ liệu chưa sort | Chỉ gom các dòng trùng kề nhau. | `sort | uniq -c` hoặc bộ đếm theo khóa. |
| `sed ... "$file" > "$file"` | Shell cắt ngắn file trước khi sed đọc. | Ghi file tạm mới, kiểm tra rồi thay thế có kiểm soát. |
| Dùng `tr` như parser CSV | Không hiểu quoting hay cấu trúc cột. | Parser đúng định dạng. |
| Dùng `cut -b` để lấy ký tự tiếng Việt | Có thể cắt giữa các byte UTF-8. | Dùng công cụ hiểu Unicode và yêu cầu đếm ký tự. |
| Không bỏ header trước tổng hợp | Header bị tính như bản ghi dữ liệu. | Bỏ hoặc xử lý riêng header. |
| Không kiểm tra mã thoát trước khi dùng output | Tệp trung gian có thể thiếu hoặc sai. | Kiểm tra status, stderr và schema. |
| Dùng `eval` với mẫu tìm do người dùng cung cấp | Dữ liệu bị phân tích lại thành lệnh shell. | Truyền dữ liệu qua đối số đã quote. |
| Dùng `Format-Table > result.csv` trong PowerShell | Lưu bảng text, không phải CSV hợp lệ. | `Export-Csv`. |
| Coi `Select-String` trả chuỗi thuần | Pipeline kế tiếp nhận `MatchInfo` thay vì String. | `Select-Object -ExpandProperty Line` khi cần text. |
| Coi PowerShell `sort` là Unix `sort` | Có thể gọi alias `Sort-Object`. | Kiểm tra `Get-Command`, dùng công cụ theo đúng ngôn ngữ. |

## 31. Bài tập thực hành

### Bài 1 — Tìm ERROR

**Yêu cầu:** Từ file `events.psv`, in mọi dòng có `|ERROR|` theo nghĩa literal.

**Đáp án gợi ý:**

```sh
file='./text-processing-lab/events.psv'
grep -F '|ERROR|' "$file"
```

Kết quả có ba dòng.

### Bài 2 — Tìm không phân biệt hoa/thường

**Yêu cầu:** Tìm các dòng chứa `connection` bất kể chữ hoa hay thường.

**Đáp án gợi ý:**

```sh
grep -iF 'connection' "$file"
```

Theo dữ liệu mẫu, kết quả gồm `Connection refused` và `Connection pool busy`. Với Unicode, quy tắc so sánh chữ hoa/thường còn phụ thuộc locale.

### Bài 3 — Chọn cột

**Yêu cầu:** Chọn cột `level` và `service` theo thứ tự ban đầu, dùng `|` làm delimiter.

**Đáp án gợi ý:**

```sh
cut -d '|' -f 2,3 "$file"
```

Đầu ra có header `level|service`. Nếu muốn bỏ header, thêm bước `sed '1d'`.

### Bài 4 — Lọc theo cột chính xác

**Yêu cầu:** In `timestamp` và `message` cho những bản ghi có `level` bằng `WARN`.

**Đáp án gợi ý:**

```sh
awk -F '[|]' 'NR > 1 && $2 == "WARN" { print $1, $4 }' "$file"
```

Có hai dòng tương ứng với các sự kiện cảnh báo của `api` và `db`.

### Bài 5 — Tổng hợp lỗi theo dịch vụ

**Yêu cầu:** Đếm số lỗi theo `service` và in theo thứ tự tên dịch vụ.

**Đáp án gợi ý:**

```sh
awk -F '[|]' '
NR > 1 && $2 == "ERROR" { count[$3]++ }
END { for (service in count) print service, count[service] }
' "$file" | LC_ALL=C sort
```

Kết quả gồm `api 1`, `auth 1`, `db 1`.

### Bài 6 — Khi nào `uniq` chưa đúng?

**Yêu cầu:** Giải thích vì sao `cut -d '|' -f 3 "$file" | uniq -c` có thể không cho số lần xuất hiện chính xác của từng dịch vụ.

**Đáp án gợi ý:** Các dòng cùng dịch vụ không liên tiếp; `uniq` chỉ gom các dòng trùng **liền kề**. Cần bỏ header và sắp xếp trước:

```sh
sed '1d' "$file" | cut -d '|' -f 3 | LC_ALL=C sort | uniq -c
```

### Bài 7 — Thay thế không sửa file nguồn

**Yêu cầu:** Xem trước kết quả đổi mọi chữ `timeout` thành `TIMEOUT` mà không viết vào `events.psv`.

**Đáp án gợi ý:**

```sh
sed 's/timeout/TIMEOUT/g' "$file"
```

`sed` in bản biến đổi lên stdout; tệp nguồn không đổi.

### Bài 8 — Mã thoát grep

**Yêu cầu:** `grep` trả status `1` khi không có dòng khớp. Có nên báo lỗi hạ tầng ngay không?

**Đáp án gợi ý:** Không nhất thiết. `1` có nghĩa không tìm thấy dòng khớp, có thể là kết quả hợp lệ theo nghiệp vụ. Cần phân biệt `0` (khớp), `1` (không khớp) và status lỗi I/O/cú pháp, đồng thời kiểm tra `$?` ngay sau `grep`.

### Bài 9 — CSV có dấu phẩy bên trong dữ liệu

**Yêu cầu:** Với dòng `1,"Lan, Nguyen","Need review"`, vì sao `cut -d ',' -f 2` không đọc đúng cột tên?

**Đáp án gợi ý:** Vì dấu phẩy trong `"Lan, Nguyen"` là **một phần của trường được quote** theo quy tắc CSV; `cut` không hiểu quy tắc đó. Dùng parser CSV.

### Bài 10 — Lọc theo object trong PowerShell

**Yêu cầu:** Đọc file mẫu bằng PowerShell, chọn các dòng `level=ERROR`, rồi xuất các cột `timestamp`, `service`, `message` thành đối tượng.

**Đáp án gợi ý:**

```powershell
Import-Csv -LiteralPath './text-processing-lab/events.psv' -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message
```

### Bài 11 — Xuất CSV PowerShell

**Yêu cầu:** Từ pipeline ở bài 10, xuất dữ liệu vào tệp CSV đúng quoting, không dùng `Format-Table`.

**Đáp án gợi ý:**

```powershell
Import-Csv -LiteralPath './text-processing-lab/events.psv' -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message |
    Export-Csv -LiteralPath './text-processing-lab/errors.csv' -NoTypeInformation
```

Chú ý phiên bản PowerShell và yêu cầu encoding khi cần trao đổi file với hệ khác.

### Bài 12 — Viết pipeline đáng tin cậy hơn

**Yêu cầu:** Pipeline `grep ERROR "$file" | cut -d '|' -f 3 | sort | uniq -c` có thể sai trong những trường hợp nào?

**Đáp án gợi ý:** Nó có thể chọn nhầm từ `ERROR` trong cột message, `cut` không parse được trường có delimiter escape, header có thể bị tính nếu logic thay đổi, locale làm thứ tự khác và exit status của `grep` có thể bị che bởi lệnh cuối. Với dữ liệu có schema, dùng parser hoặc `awk` lọc chính xác cột; khi quan trọng, kiểm tra cấu trúc và mã thoát từng bước.

## 32. Tổng kết

**Tìm**, **lọc**, **chọn cột** và **biến đổi** là bốn thao tác liên quan nhưng không giống nhau:

- Dùng **`grep -F`** khi tìm chuỗi literal, **`grep -E`** khi chủ đích dùng regex, và đọc exit status để phân biệt khớp/không khớp/lỗi.
- Dùng **`cut`** khi dữ liệu thực sự có delimiter đơn giản và cố định; đừng xem `cut` là parser CSV đầy đủ.
- Dùng **`sed`** để chọn dòng và thay thế text trên một luồng; không đưa cùng tệp vào cả input và output qua `>`.
- Dùng **`awk`** khi muốn kiểm tra giá trị cột, đổi thứ tự cột, tạo cột mới, tính số lượng hoặc nhóm theo khóa.
- Dùng **`sort | uniq -c`** để đếm các giá trị lặp sau khi đã sắp, hoặc đếm trực tiếp theo khóa với `awk`.
- Dùng **PowerShell `Select-String`** cho text, nhưng ưu tiên **`Import-Csv` + `Where-Object` + `Select-Object`** khi đã có schema và cần pipeline theo **đối tượng**.
- Luôn xét **quoting, delimiter, newline, encoding, locale, stderr, mã thoát và cách ghi tệp** khi xây pipeline dùng trong thực tế.

Khi dữ liệu được mô tả bằng quy tắc rõ ràng, bạn có thể ghép các công cụ nhỏ thành một quy trình xử lý minh bạch, kiểm chứng được và an toàn hơn. Quan trọng nhất không phải nhớ thật nhiều câu lệnh, mà là xác định đúng **định dạng nguồn, điều kiện lọc, cột cần lấy, phép biến đổi và hợp đồng đầu ra** trước khi viết pipeline.
