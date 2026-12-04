# Tách stderr khỏi dữ liệu truyền trong pipeline

## 1. Vì sao pipeline cần một kênh dữ liệu sạch?

Pipeline cho phép một chương trình tạo dữ liệu và một chương trình khác xử lý tiếp mà không phải lưu kết quả trung gian vào tệp. Tuy nhiên, **dữ liệu đầu ra** và **thông điệp chẩn đoán** có mục đích khác nhau. Nếu chúng bị trộn lẫn, bộ lọc hoặc bộ phân tích ở công đoạn sau có thể coi cảnh báo là dữ liệu, khiến kết quả sai hoặc không còn đúng định dạng.

Ví dụ, một công cụ xuất dữ liệu CSV cần tạo:

```text
name,count
alpha,2
beta,5
```

Nếu công cụ cũng in dòng `WARNING: cache not ready` vào cùng luồng, bước đọc CSV có thể hiểu đó là một bản ghi sai định dạng. Đó là lý do nhiều công cụ dòng lệnh tuân theo quy ước:

- **stdout**: dữ liệu chính, có thể truyền cho chương trình khác.
- **stderr**: lỗi, cảnh báo, trạng thái hoặc thông tin chẩn đoán.
- **mã thoát**: thông báo thành công/thất bại theo quy ước của chương trình; không nằm trong nội dung stdout hay stderr.

Bài học thuộc chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là dùng shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát đúng cách, đồng thời phân biệt Bash với PowerShell khi tự động hóa công việc an toàn, dễ kiểm tra.

> **Nguyên tắc chính:** Giữ stdout dành cho dữ liệu mà bước kế tiếp sẽ đọc; định tuyến stderr riêng và **kiểm tra mã thoát độc lập**. Tách luồng là cách bảo vệ giao diện dữ liệu, không phải cách tự động đảm bảo lệnh thành công.

## 2. Pipe kết nối những luồng nào?

Trong Bash/Unix, mỗi tiến trình thông thường có ba file descriptor chuẩn:

| FD | Tên | Vai trò |
| --- | --- | --- |
| `0` | stdin | Luồng chương trình đọc vào |
| `1` | stdout | Luồng chương trình ghi dữ liệu kết quả |
| `2` | stderr | Luồng chương trình ghi lỗi và chẩn đoán |

Một pipeline đơn giản:

```bash
printf 'alpha\nbeta\n' | grep 'alpha'
```

Shell nối **stdout (FD 1)** của `printf` với **stdin (FD 0)** của `grep`. Stderr (FD 2) của `printf` mặc định vẫn trỏ đến đích mà tiến trình đã kế thừa, thường là terminal hoặc bộ thu thập log.

```mermaid
flowchart LR
    P["producer"] -->|"stdout (1) → stdin (0)"| F["filter"]
    P -->|"stderr (2)"| D["Terminal / log chẩn đoán"]
    F -->|"stdout (1)"| O["Dữ liệu đã lọc"]
    F -->|"stderr (2)"| D
```

Các hình mũi tên mô tả kết nối *luồng*. Thông tin chương trình có thực thi thành công hay không được quan sát qua **exit status** của từng công đoạn, không suy ra chỉ từ việc một dòng xuất hiện ở stdout.

### 2.1. Minh họa bằng một producer tự chứa

Ví dụ Bash sau không yêu cầu tệp hay công cụ dự án có sẵn:

```bash
bash -c '
    printf "row:alpha\nrow:beta\n"
    printf "WARN: bo qua cache\n" >&2
' | grep '^row:'
```

Dòng `row:alpha` và `row:beta` đến `grep` vì nằm trên stdout. Cảnh báo `WARN: bo qua cache` đi qua stderr và thường vẫn hiện ở terminal, **không đi qua `grep`**.

Điều này không có nghĩa stderr bị mất. Nó đi theo một đường khác, giúp người vận hành quan sát thông điệp mà không làm thay đổi dữ liệu đầu vào của bộ lọc.

## 3. Các cách định tuyến stdout/stderr trong Bash

| Cấu hình pipeline | Ý nghĩa |
| --- | --- |
| Mặc định, nối hai lệnh bằng dấu pipe | Chỉ nối stdout của producer vào stdin của consumer |
| Đặt `2> errors.log` ở producer | Ghi stderr của producer vào tệp, chỉ chuyển stdout sang consumer |
| Đặt `2>> errors.log` ở producer | Nối thêm stderr vào tệp; stdout vẫn đi vào consumer |
| `producer > data.log 2> errors.log` | Lưu hai luồng vào hai tệp riêng, không tạo pipeline |
| Đặt `2>&1` ở producer, trước dấu pipe | Gộp stderr của producer với stdout vào cùng pipeline |
| Dùng toán tử pipeline gộp của Bash | Cũng đưa stderr và stdout producer đến consumer |

Trong bảng, các tên `producer`, `consumer` chỉ là **ký hiệu** cho chương trình hoặc hàm thật, không phải lệnh có sẵn. Những cú pháp `2>` và `>` có thể tạo mới hoặc **cắt ngắn tệp đang tồn tại**. Chỉ dùng tên log trong thư mục thử nghiệm hoặc tệp được phép ghi.

### 3.1. Mẫu nên dùng: chuyển stderr ra tệp riêng

```bash
bash -c '
    printf "item:1\nitem:2\n"
    printf "WARN: minh hoa\n" >&2
' 2> 'producer-errors.log' | grep '^item:'
```

Sau khi chạy:

- `grep` nhận đúng hai dòng `item:1` và `item:2` từ stdout.
- `producer-errors.log` nhận thông điệp `WARN: minh hoa` từ stderr.
- Stderr của **grep** không bị cú pháp `2>` ở phía producer bắt vào log đó; nếu grep phát lỗi, stderr của nó vẫn đến đích riêng theo ngữ cảnh.

Vị trí đặt chuyển hướng rất quan trọng: `2> 'producer-errors.log'` áp dụng cho **lệnh producer**, không tự động áp dụng cho mọi lệnh ở bên phải dấu pipe.

### 3.2. Lưu stderr riêng cho từng công đoạn

```bash
bash -c 'printf "record:ok\n"; printf "WARN producer\n" >&2' \
    2> 'producer.log' |
grep '^record:' \
    2> 'filter.log'
```

Trong ví dụ này, nếu mỗi công đoạn có thông điệp lỗi, bạn có thể xác định công đoạn nào tạo ra nó nhờ **hai tệp log riêng**. Đồng thời, stdout của `grep` vẫn hiển thị trên terminal hoặc có thể tiếp tục nối sang một lệnh thứ ba.

Không đặt tất cả stderr vào một tệp rồi giả định các dòng log sẽ luôn đúng thứ tự thời gian giữa nhiều tiến trình. Những công đoạn pipeline có thể chạy đồng thời và được buffer/ghi xen kẽ.

### 3.3. Dùng `>>` khi muốn nối thay vì ghi đè

```bash
bash -c 'printf "new diagnostic\n" >&2' 2>> 'producer-errors.log'
```

Toán tử `2>>` mở tệp để **nối thêm** nội dung stderr. Nó phù hợp cho log của nhiều lần chạy trong môi trường thử nghiệm, nhưng cần chính sách quản lý dung lượng và quyền truy cập khi sử dụng thật.

Không nên mặc định `2>` thành `2>>` mà không suy nghĩ: log nối liên tục dễ chứa dữ liệu cũ và làm người điều tra nhầm lỗi lần chạy trước với lỗi hiện tại.

## 4. Vì sao `2>&1` thường không phù hợp với pipeline dữ liệu?

Trong Bash, `2>&1` yêu cầu stderr sao chép **đích hiện tại của stdout**. Khi đặt ở producer trước dấu pipe, stderr cũng đi vào đường truyền dữ liệu.

```bash
bash -c '
    printf "row:alpha\n"
    printf "ERROR: invalid row\n" >&2
' 2>&1 | grep '.'
```

Lúc này `grep` nhận cả `row:alpha` lẫn `ERROR: invalid row`. Nếu bước kế tiếp mong một dòng `row:...` hợp lệ hoặc JSON/CSV chuẩn, dòng lỗi có thể phá vỡ hợp đồng dữ liệu.

So sánh hai luồng dữ liệu:

```mermaid
flowchart TD
    A["producer stdout"] --> B["consumer: dữ liệu"]
    C["producer stderr"] --> D["Log riêng"]
    E["producer stdout + stderr (sau 2>&1)"] --> F["consumer: dữ liệu lẫn chẩn đoán"]
```

**Khi nào gộp là hợp lý?** Khi mục tiêu của bước sau chính là **phân tích tất cả văn bản chẩn đoán và kết quả**, ví dụ tìm một thông báo trong log tổng hợp. Khi đó hãy ghi rõ đây là pipeline *log*, không phải pipeline có hợp đồng dữ liệu máy đọc sạch.

### 4.1. Sự khác nhau giữa `2>&1 > file` và `> file 2>&1`

```bash
# Cả stdout và stderr vào combined.log:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' \
    > 'combined.log' 2>&1

# Chỉ stdout vào separate.log; stderr vẫn ở đích stdout ban đầu:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' \
    2>&1 > 'separate.log'
```

Các chuyển hướng được áp dụng **từ trái sang phải**. Dạng thứ nhất đổi đích stdout sang tệp trước rồi sao chép đích đó cho stderr. Dạng thứ hai sao chép đích stdout cũ cho stderr trước, sau đó mới đổi stdout sang tệp.

Trong pipeline, cần nhớ shell thiết lập pipe và các chuyển hướng theo ngữ nghĩa của từng công đoạn; thứ tự trong chính lệnh vẫn có ảnh hưởng. **Không xem `2>&1` như một công tắc “gộp ở bất kỳ vị trí nào cũng tương đương”.**

## 5. Giữ stdout sạch khi dùng `tee`

- `tee` nhận dữ liệu từ stdin rồi sao chép ra stdout và một hoặc nhiều tệp. Nó giúp vừa nhìn thấy dữ liệu vừa lưu bản sao, nhưng **không tự thu thập stderr** của producer.

```bash
bash -c '
    printf "row:1\nrow:2\n"
    printf "WARN: test\n" >&2
' 2> 'errors.log' |
tee 'raw-data.log' |
grep '^row:'
```

Kết quả định tuyến:

| Nguồn | Đích |
| --- | --- |
| Producer stdout | `tee` rồi `grep`; đồng thời lưu vào `raw-data.log` |
| Producer stderr | `errors.log` |
| Stderr của tee hoặc grep | Đích stderr được kế thừa, trừ khi chuyển hướng riêng |

Lệnh `tee 'raw-data.log'` có thể **ghi đè** tệp. Nếu muốn nối vào log, nhiều bản `tee` hỗ trợ `-a`. Khi dùng cho CI hoặc hệ thống dài hạn, nên quy định nơi lưu log, giới hạn dung lượng, quyền truy cập và chính sách xóa.

### 5.1. Thu cả dữ liệu và lỗi vào các tệp khác nhau

Khi không cần streaming tức thời, có thể chạy producer và lưu **hai tệp riêng**, sau đó mới gọi bước phân tích:

```bash
bash -c '
    printf "row:1\nrow:2\n"
    printf "WARN: test\n" >&2
' > 'data.log' 2> 'diagnostic.log'

grep '^row:' < 'data.log'
```

Mẫu này dễ kiểm tra vì `data.log` không chứa stderr. Tuy nhiên, lệnh sau chỉ nên sử dụng dữ liệu **sau khi xác nhận producer đã hoàn thành thành công theo hợp đồng**. Ví dụ này minh họa cách tách luồng; phần về mã thoát bên dưới sẽ xử lý việc xác minh trạng thái.

## 6. Tách luồng không có nghĩa là đã bắt được lỗi thực thi

Giả sử producer in một số dữ liệu hợp lệ rồi **thoát với mã 7**, còn bộ lọc phía sau xử lý các dòng đã nhận và thoát 0:

```bash
bash -c '
    printf "row:partial\n"
    printf "ERROR: chua xuat xong\n" >&2
    exit 7
' 2> 'producer-errors.log' | grep '^row:'

pipeline_status=$?
printf 'Ma pipeline: %s\n' "$pipeline_status"
```

Trong Bash mặc định chưa bật `pipefail`, `pipeline_status` có thể bằng **0** vì trạng thái chung của pipeline thường là trạng thái công đoạn **cuối cùng** (ở đây `grep` tìm thấy dòng khớp). Nhưng producer đã thất bại với mã 7. Stderr đã được ghi vào file riêng đúng cách mà **thất bại vẫn có thể bị che khuất**.

Hậu quả quan trọng: downstream có thể nhận một phần dữ liệu trước khi producer lỗi. Vì vậy “có dữ liệu đầu ra” hoặc “bộ lọc cuối thành công” **không chứng minh bộ dữ liệu đã đầy đủ**.

### 6.1. Sao chép `PIPESTATUS` ngay sau pipeline

Trong Bash, mảng đặc biệt `PIPESTATUS` giữ trạng thái từng công đoạn của pipeline foreground gần nhất:

```bash
bash -c '
    printf "row:partial\n"
    printf "ERROR: incomplete\n" >&2
    exit 7
' 2> 'producer-errors.log' | grep '^row:'
stages=( "${PIPESTATUS[@]}" )

printf 'Producer=%s; Filter=%s\n' "${stages[0]}" "${stages[1]}"
```

Với ví dụ này, kết quả dự kiến là **Producer=7; Filter=0**. Lưu ý:

- Phải gán `stages=( "${PIPESTATUS[@]}" )` **ngay sau pipeline**. Lệnh `printf` hoặc lệnh khác chạy trước khi lưu có thể làm mảng thay đổi.
- Số phần tử phụ thuộc số công đoạn; pipeline hai lệnh có hai trạng thái. Không suy diễn số phần tử từ số tệp log.
- Mảng `PIPESTATUS` là tính năng Bash; không dùng nguyên cú pháp này trong PowerShell hoặc shell POSIX tối giản.

### 6.2. Bật `pipefail` khi muốn trạng thái chung phản ánh lỗi bên trong

```bash
(
    set -o pipefail

    bash -c 'printf "row:partial\n"; printf "ERR\n" >&2; exit 7' \
        2> 'producer-errors.log' | grep '^row:'

    pipeline_status=$?
    printf 'Ma pipeline co pipefail: %s\n' "$pipeline_status"
)
```

Với `pipefail`, Bash trả trạng thái của công đoạn **bên phải nhất có mã khác 0**, hoặc 0 nếu tất cả thành công. Ở ví dụ, mã là **7**. Cặp `( ... )` giới hạn thay đổi tùy chọn trong subshell của bài thử, không bật `pipefail` vĩnh viễn ở terminal cha.

**Giới hạn:** `pipefail` cho biết có một công đoạn lỗi, nhưng mã chung **không luôn xác định toàn bộ công đoạn lỗi** khi nhiều lệnh cùng trả mã khác 0. Nếu cần phân tích chính xác, lưu `PIPESTATUS`.

### 6.3. Tránh `set -e` làm mất cơ hội đọc trạng thái

Nếu script bật `set -e` và `pipefail`, một pipeline thất bại ở vị trí không được miễn `errexit` có thể làm script thoát **trước khi chạy đoạn kiểm tra**. Do vậy không nên sao chép ví dụ xử lý trạng thái sang một script dùng `set -e` mà không điều chỉnh cấu trúc điều kiện.

Một cách xử lý rõ ràng là đặt pipeline trong ngữ cảnh `if` khi chỉ cần biết toàn bộ pipeline thành công hay không:

```bash
if bash -c 'printf "row:ok\n"; exit 0' | grep '^row:'; then
    printf 'Pipeline thanh cong\n' >&2
else
    printf 'Pipeline khong thanh cong\n' >&2
fi
```

Khi cần chính xác **mã từng công đoạn**, dùng một cấu trúc riêng có thiết kế trạng thái rõ ràng; đồng thời xét ngữ nghĩa của `errexit` và `pipefail` trong môi trường đó. Không mặc định `set -e` là giải pháp phát hiện mọi lỗi tự động.

## 7. Chuyển hướng stderr cho nhóm lệnh hoặc hàm

Nhiều quy trình gồm nhiều thao tác liên tiếp. Nếu muốn chuyển stderr của **cả một nhóm**, Bash có dạng nhóm lệnh với dấu ngoặc nhọn:

```bash
{
    printf "row:one\n"
    printf "WARN: from group\n" >&2
    printf "row:two\n"
} 2> 'group-errors.log' | grep '^row:'
```

Chuyển hướng `2>` áp dụng cho **toàn bộ nhóm**; stdout nhóm đi qua pipeline. Dấu `{` và `}` là cú pháp nhóm lệnh của Bash, yêu cầu dấu cách/ngắt dòng và dấu phân tách phù hợp trước dấu đóng.

Đặt chuyển hướng **bên ngoài** nhóm khác với đặt `2>` trên một lệnh đơn lẻ trong nhóm. Tương tự, có thể dùng hàm:

```bash
emit_records() {
    printf "row:a\nrow:b\n"
    printf "WARN: example\n" >&2
}

emit_records 2> 'emitter-errors.log' | grep '^row:'
```

Khi hàm được chạy ở một công đoạn pipeline, Bash có thể thực thi công đoạn ấy trong một môi trường subshell; các thay đổi biến nội bộ của hàm không được tự động đồng bộ về shell cha. Phân biệt điều này với **việc chuyển hướng luồng**, vốn quyết định nơi dữ liệu được ghi.

### 7.1. Không vô ý chuyển cả pipeline sang một tệp dữ liệu

So sánh ý định:

```bash
# Log stderr của riêng producer:
emit_records 2> 'producer.log' | grep '^row:'

# Nếu chỉ muốn log lỗi của grep, đặt chuyển hướng ở grep:
emit_records | grep '^row:' 2> 'filter.log'
```

Hai lệnh đều giữ stdout producer làm dữ liệu vào bộ lọc, nhưng **file log thuộc hai công đoạn khác nhau**. Trong pipeline dài, đánh tên log theo công đoạn để người vận hành biết lỗi đến từ đâu.

## 8. Thiết kế producer có hợp đồng stdout/stderr rõ ràng

Tách stderr ở phía caller hiệu quả hơn khi **chương trình tạo dữ liệu cũng tuân thủ hợp đồng**. Một script Bash xuất các bản ghi có thể dùng:

```bash
#!/usr/bin/env bash

emit_data() {
    printf 'id,value\n'
    printf '101,alpha\n'
    printf '102,beta\n'
}

if ! emit_data; then
    printf 'Khong xuat duoc du lieu\n' >&2
    exit 1
fi

printf 'INFO: da xuat du lieu\n' >&2
```

Trong ví dụ, stdout là dữ liệu CSV; thông báo trạng thái nằm ở stderr. Script giả định dữ liệu tĩnh để minh họa, không cần truy cập dịch vụ bên ngoài.

**Nhưng có một lưu ý:** cú pháp `if ! emit_data` đảo mã thoát của lệnh cho việc phân nhánh. Nếu cần giữ nguyên mã lỗi cụ thể của `emit_data`, không lấy `$?` sau `!` rồi tin rằng đó vẫn là mã gốc. Dùng dạng `if emit_data; then ... else status=$?; ... fi` khi phải phân biệt mã.

### 8.1. Dữ liệu máy đọc không nên lẫn tiến độ

Không nên:

```bash
# Ví dụ phản diện: stdout bị trộn với dữ liệu
printf 'Dang ket noi...\n'
printf '{"status":"ok","items":2}\n'
```

Nếu người gọi trông đợi duy nhất một tài liệu JSON, dòng `Dang ket noi...` làm kết quả không còn là JSON hợp lệ. Nên tách:

```bash
printf 'Dang ket noi...\n' >&2
printf '{"status":"ok","items":2}\n'
```

Khi viết JSON thực tế với dữ liệu tùy ý, không tự ghép chuỗi mà nên dùng bộ tuần tự hóa phù hợp để xử lý escaping. Việc chuyển stderr riêng **không tự làm dữ liệu JSON đã in ra hợp lệ** nếu bản thân JSON sai.

### 8.2. Phân biệt warning với lỗi kết thúc

Một chương trình có thể in `WARN` lên stderr và vẫn trả mã 0. Ngược lại, nó có thể thất bại nhưng không kịp ghi thông báo. Do đó:

- Dùng stderr để người hoặc hệ thống giám sát quan sát điều kiện bất thường.
- Dùng mã thoát (hoặc một giao thức kết quả có cấu trúc được thỏa thuận) để quyết định thành công/thất bại.
- Không đặt quy tắc “stderr có ít nhất một byte ⇒ chắc chắn thất bại” khi công cụ có thể ghi cảnh báo/tiến độ lên stderr.

## 9. Theo dõi stderr thời gian thực mà vẫn giữ stdout sạch

Trong Bash, có lúc cần **vừa ghi stderr vào tệp vừa nhìn thấy lỗi trên terminal**, đồng thời tiếp tục xử lý stdout qua pipe. Có thể dùng *process substitution* cùng `tee`:

```bash
# Bash-specific; chạy trong thư mục thử nghiệm vì có thể tạo errors.log
bash -c '
    printf "row:1\n"
    printf "WARN: test\n" >&2
' 2> >(tee -a 'errors.log' >&2) | grep '^row:'
```

Ở cấu trúc trên:

1. Stdout producer đi thẳng đến `grep` qua pipe thông thường.
2. Stderr producer được đưa vào một luồng do process substitution cung cấp.
3. `tee` ghi dòng chẩn đoán vào `errors.log` và chuyển bản sao tới stderr của chính nó.

**Các giới hạn quan trọng:**

- `>(...)` là cú pháp process substitution của Bash và một số shell, **không phải POSIX sh chung** và không dùng nguyên xi trong PowerShell.
- Tiến trình phụ `tee` có thể chạy bất đồng bộ với pipeline chính. Khi cần chắc chắn tệp log đã hoàn tất và muốn kiểm tra mã thoát của `tee`, phải dùng một thiết kế chờ/giám sát riêng; không suy rằng trạng thái `grep` hay `PIPESTATUS` của pipeline chính đại diện đầy đủ cho process substitution.
- Log đồng thời có thể xuất hiện xen kẽ hoặc khác thứ tự giữa terminal, file và các tiến trình nếu buffering khác nhau.
- Không để process substitution làm phức tạp hóa công việc nếu mẫu `producer 2> errors.log | consumer` đã đáp ứng yêu cầu.

Đối với CI, việc **tách stderr ra tệp rồi tải artifact sau job** thường đơn giản, dễ kiểm chứng hơn một pipeline logging đa tiến trình mà không có cơ chế chờ tường minh.

## 10. PowerShell: Error stream không phải Success stream

PowerShell có hệ thống **luồng thông điệp** riêng và truyền **đối tượng** giữa các cmdlet trong pipeline. Vì vậy câu “pipe chỉ lấy stdout” cần diễn giải chính xác hơn khi nói về PowerShell: pipeline cmdlet thông thường truyền **Success/Output stream (stream 1)**, còn lỗi của cmdlet đi trên **Error stream (stream 2)**.

Các stream thông dụng:

| Số | Tên stream PowerShell | Ví dụ |
| --- | --- | --- |
| 1 | Success/Output | `Write-Output` |
| 2 | Error | `Write-Error` |
| 3 | Warning | `Write-Warning` |
| 4 | Verbose | `Write-Verbose` |
| 5 | Debug | `Write-Debug` |
| 6 | Information (PowerShell 5+) | `Write-Information` |

Các số trên là **số stream của PowerShell**, không phải định nghĩa thêm file descriptor Unix 3–6. `Write-Host` cũng có liên hệ với information stream trong các phiên bản PowerShell hiện đại, nhưng mục đích chính vẫn là thông báo qua host, không phải trả dữ liệu để máy đọc.

### 10.1. Tách Error stream khỏi đối tượng qua pipeline

Ví dụ PowerShell tự chứa:

```powershell
& {
    Write-Output 'row:alpha'
    Write-Error 'WARN: data incomplete' -ErrorAction Continue
    Write-Output 'row:beta'
} 2> 'ps-errors.log' |
    Where-Object { $_ -like 'row:*' }
```

Trong ví dụ:

- Hai chuỗi `row:alpha` và `row:beta` thuộc **Success stream**, được truyền tới `Where-Object`.
- Thông điệp do `Write-Error` tạo ra thuộc **Error stream** và được chuyển sang tệp `ps-errors.log`.
- `Write-Error` với lỗi không kết thúc thường không tự làm cả script dừng, nên cần thiết kế **chính sách báo thất bại** riêng.

Không nên kết luận rằng PowerShell luôn chuyển chuỗi byte của stderr sang tệp một cách giống Bash. Error stream của cmdlet có thể chứa **ErrorRecord**; khi ghi ra tệp, PowerShell có bước chuyển đổi/định dạng phù hợp với từng phiên bản.

### 10.2. Warning stream cũng cần được định tuyến riêng khi có yêu cầu

```powershell
& {
    Write-Output 'row:1'
    Write-Warning 'warning demo'
    Write-Error 'error demo' -ErrorAction Continue
} 2> 'ps-errors.log' 3> 'ps-warnings.log' |
    Where-Object { $_ -like 'row:*' }
```

Khi chỉ chuyển `2>`, thông điệp `Write-Warning` ở stream 3 **không** tự chuyển vào error log. Ví dụ tách cả warning và error để người điều tra phân biệt mức độ thông điệp.

Mẫu PowerShell còn có `4>`, `5>`, `6>` để điều hướng Verbose, Debug và Information. Toán tử `*>` chuyển tất cả các stream có thể chuyển hướng; nó **không phù hợp nếu cần giữ Success stream riêng làm dữ liệu đầu vào cho pipeline**.

### 10.3. Vì sao `2>&1` thay đổi kiểu dữ liệu nhận được?

```powershell
& {
    Write-Output 'row:1'
    Write-Error 'example error' -ErrorAction Continue
} 2>&1 |
    ForEach-Object { $_.GetType().FullName }
```

Sau khi gộp Error stream vào Success stream, downstream có thể nhận **chuỗi dữ liệu** và **đối tượng lỗi** cùng qua pipeline. Với lỗi cmdlet, giá trị này có thể là `ErrorRecord` hoặc loại đối tượng liên quan theo phiên bản/ngữ cảnh. Vì vậy một câu `ForEach-Object` hoặc `Where-Object` phía sau không nên mặc nhiên coi tất cả phần tử đều là các chuỗi dữ liệu hợp lệ.

**Quy tắc PowerShell:** khi pipeline xử lý bản ghi dữ liệu, đừng gộp error stream vào success stream chỉ để “không mất thông báo”. Hãy chọn chuyển hướng lỗi sang log, xử lý `-ErrorAction Stop`/`try-catch` hoặc thiết kế một đối tượng kết quả có cấu trúc khi cần.

## 11. PowerShell khi gọi chương trình native

Đối với chương trình ngoài `.exe` trên Windows hoặc executable trên Unix, PowerShell phải tương tác với mô hình luồng của **tiến trình native**. Hành vi chuyển đổi giữa stdout/stderr native và các stream PowerShell có thể khác nhau theo phiên bản, nhất là Windows PowerShell 5.1 so với PowerShell 7+.

Mẫu minh họa khi đã có một công cụ native đáng tin:

```powershell
# $ToolPath phải là đường dẫn thực thi đã được xác minh:
# $ToolPath = 'C:\Tools\approved-exporter.exe'
# & $ToolPath --format lines 2> 'native-errors.log' |
#     Where-Object { $_ -like 'row:*' }
# $NativeStatus = $LASTEXITCODE
```

Những điểm cần kiểm tra:

1. `2> 'native-errors.log'` nhằm giữ thông điệp stderr của lệnh native ra khỏi dữ liệu vào `Where-Object`.
2. `$LASTEXITCODE` là mã thoát của chương trình native gần nhất trong ngữ cảnh hỗ trợ; hãy lưu ngay sau lệnh cần kiểm tra, trước khi chạy native command khác.
3. `$?` của PowerShell là **Boolean trạng thái thao tác gần nhất**, không tương đương số nguyên `$?` của Bash.
4. Pipeline có nhiều chương trình native có thể đòi hỏi cách giám sát từng tiến trình riêng; không coi `$LASTEXITCODE` là mảng trạng thái tương đương `PIPESTATUS` của Bash.

**Encoding cũng có thể khác:** Windows PowerShell 5.1 có các mặc định chuyển hướng văn bản khác PowerShell 7; từ PowerShell 7.4, việc chuyển stdout native qua `>`/`>>` có thay đổi để bảo toàn byte. Khi cần dữ liệu máy đọc hoặc log byte chính xác, hãy thử nghiệm trên đúng phiên bản và cách gọi trong môi trường triển khai.

### 11.1. Đừng dùng thông điệp màu đỏ để suy ra mã lỗi

PowerShell hỗ trợ **non-terminating errors**: một cmdlet có thể ghi Error stream và tiếp tục. Khi muốn thao tác thật sự dừng:

```powershell
try {
    $record = Get-Content -LiteralPath './input.txt' -ErrorAction Stop
    $record | Where-Object { $_ -like 'row:*' }
} catch {
    [Console]::Error.WriteLine("Khong doc duoc du lieu: $($_.Exception.Message)")
    throw
}
```

Khối trên có thể chạy độc lập khi tệp `input.txt` tồn tại. `-ErrorAction Stop` chuyển các lỗi cmdlet tương ứng thành lỗi kết thúc để `catch` xử lý; `throw` tiếp tục báo thất bại cho bên gọi.

Với một chương trình native trả mã khác 0, `try/catch` **không tự thay thế việc xem `$LASTEXITCODE`** trên mọi phiên bản và cấu hình PowerShell. Cần xử lý theo hợp đồng của lệnh native.

## 12. Một quy trình xuất dữ liệu có kiểm tra lỗi trước khi công bố

Trong CI hoặc script định kỳ, bạn có thể cần **chặn việc công bố dữ liệu chưa đầy đủ**. Nếu chỉ chạy `producer | filter > published.csv`, phần dữ liệu producer đã ghi trước khi thất bại có thể nằm trong tệp đích.

Quy trình an toàn hơn là **ghi vào vị trí staging**, lưu chẩn đoán riêng và kiểm tra trạng thái trước khi chuyển nội dung sang đích chính thức.

### 12.1. Ví dụ Bash có lỗi được mô phỏng

Ví dụ sau chỉ dành cho **script thử nghiệm**, vì có `exit` và tạo các tệp trong thư mục làm việc:

```bash
#!/usr/bin/env bash

produce_rows() {
    printf 'row:alpha\nrow:beta\n'
    printf 'ERROR: producer failed after partial output\n' >&2
    return 7
}

produce_rows 2> 'export-errors.log' |
    grep '^row:' > 'staging-rows.txt'
stages=( "${PIPESTATUS[@]}" )

if (( stages[0] != 0 || stages[1] != 0 )); then
    printf 'Khong cong bo staging: producer=%s, filter=%s\n' \
        "${stages[0]}" "${stages[1]}" >&2
    exit 1
fi

printf 'Ca hai cong doan thanh cong; co the xac minh staging\n' >&2
```

Trong ví dụ, `produce_rows` trả mã 7 dù đã tạo hai dòng. `grep` có thể trả 0 vì nhận được dòng khớp, nhưng `stages[0]` vẫn là 7. Script **không đi vào nhánh công bố**.

Đây mới là ví dụ về cách **giữ lại dữ liệu staging và ngăn dùng nó khi lỗi**, không phải quy trình triển khai đầy đủ. Khi làm thật, cần tạo tệp staging ở thư mục được kiểm soát, tránh đụng tên, giới hạn quyền đọc/ghi, kiểm tra định dạng/nội dung, dọn dẹp hợp lý và có chiến lược thay thế tệp đích an toàn. Đừng ghi thẳng vào tệp phát hành chỉ vì pipeline có dữ liệu đầu ra.

### 12.2. Ý nghĩa của mã `grep` trong pipeline

- `grep` trả 0 khi thấy dòng khớp.

- `grep` thường trả 1 khi không thấy dòng khớp.

- `grep` có thể trả mã khác (ví dụ 2 trên nhiều bản) khi có lỗi.

Trong ví dụ staging, không có dòng khớp bị coi là lỗi vì quy trình **yêu cầu ít nhất một bản ghi**. Nhưng trong tác vụ tìm kiếm thông thường, “không có bản ghi” có thể hoàn toàn hợp lệ. Cần chọn chính sách xử lý mã thoát theo **hợp đồng dữ liệu**, không dựa vào quy tắc “mọi mã khác 0 đều là hỏng hệ thống”.

### 12.3. Đường dẫn, quoting và bảo mật log

Trong script thật, hãy đặt dấu nháy quanh biến đường dẫn chứa khoảng trắng khi dùng làm đối số và khi chuyển hướng:

```bash
error_log='./logs/export errors.log'
data_log='./logs/export data.log'

# Hai đường dẫn cần có thư mục cha tồn tại và đủ quyền:
# approved_exporter 2> "$error_log" > "$data_log"
```

Những điều cần xác minh trước khi lưu log:

- **Quyền ghi và mức tin cậy:** không để tiến trình ít tin cậy thay thế tệp log dùng trong bước có đặc quyền cao hơn; xem quyền thư mục và các liên kết.
- **Dữ liệu nhạy cảm:** stderr của một số công cụ có thể chứa URL, đường dẫn, tham số, token hoặc thông tin nội bộ; không mặc định tải toàn bộ log lên nơi công khai.
- **Ghi đè:** `2>` tạo/cắt ngắn file; `2>>` nối thêm. Cần quyết định cơ chế xoay vòng và giới hạn lưu trữ.
- **Tính đầy đủ:** log có thể ghi không thành công vì đĩa đầy hoặc thiếu quyền. Không coi file log rỗng là bằng chứng producer không gặp lỗi.

## 13. Các tình huống biên dễ làm kết quả khó hiểu

### 13.1. Đầu ra xen kẽ và buffering

Stdout nối với pipe có thể được buffer khác stderr nối với terminal. Khi hai luồng ghi gần nhau, thứ tự hiển thị hoặc thứ tự trong các tệp thu thập **không nhất thiết phản ánh chính xác thứ tự lời gọi ghi**.

Nếu cần tái hiện dòng sự kiện chính xác, hãy thiết kế định dạng log có dấu thời gian/sequence ID và một cơ chế thu thập có quy tắc rõ; không suy thứ tự sự kiện chỉ từ vị trí các dòng trên terminal sau khi gộp bằng `2>&1`.

### 13.2. Consumer ngừng đọc sớm và `SIGPIPE`

Trong pipeline kiểu Unix, công đoạn bên phải có thể chỉ cần một vài dòng rồi thoát, chẳng hạn bộ lọc chỉ lấy bản ghi đầu tiên. Nếu producer tiếp tục ghi vào pipe đã không còn reader, nó có thể gặp lỗi write hoặc bị kết thúc bởi tín hiệu `SIGPIPE`.

Khi bật `pipefail`, điều này có thể khiến trạng thái pipeline khác 0 dù công đoạn nhận đã tìm thấy đủ dữ liệu cho nhu cầu của nó. Vì vậy cần phân biệt:

- Producer **thất bại vì dữ liệu bị lỗi**.
- Producer **không ghi tiếp được vì consumer chủ động ngừng đọc**.

Hai trường hợp cần chính sách xử lý khác nhau. Không nên tắt `pipefail` một cách mù quáng; hãy thiết kế pipeline phù hợp với giao thức tiêu thụ dữ liệu và phân tích mã từng công đoạn khi cần.

### 13.3. Một số công cụ cố tình dùng stderr cho tiến độ

Những công cụ tải tệp, sao lưu hoặc biên dịch có thể gửi progress bar, thông báo trạng thái hoặc cảnh báo ra stderr để giữ stdout sạch. Thấy stderr có dữ liệu **không đồng nghĩa** với mã thoát khác 0.

Khi tự động hóa:

- Chọn chế độ không tương tác hoặc output machine-readable nếu công cụ hỗ trợ.
- Cân nhắc log stderr riêng để điều tra, không trộn progress bar vào JSON/CSV.
- Xem tài liệu để hiểu mã thoát và tình huống một cảnh báo có thể chấp nhận.

### 13.4. Chuỗi lỗi không đáng tin vẫn là dữ liệu cần xử lý cẩn thận

Stderr có thể chứa văn bản xuất phát từ đầu vào không tin cậy. Việc tách nó khỏi stdout không khiến nội dung ấy trở thành đáng tin. Không dùng `eval`, `bash -c` hoặc một parser tùy tiện để biến chuỗi log thành mã lệnh; khi hiển thị trong giao diện, cần xử lý ký tự điều khiển/escape sequence theo quy định.

## 14. Bài tập thực hành và đáp án

### Bài tập A — Lỗi có đi vào `grep` hay không?

Trong Bash:

```bash
bash -c '
    printf "row:ready\n"
    printf "ERROR: demo\n" >&2
' | grep '^row:'
```

**Câu hỏi:** `grep` đọc bao nhiêu dòng, và người dùng có thể thấy lỗi không?

**Đáp án:** `grep` chỉ đọc một dòng `row:ready` từ stdout của producer. Thông điệp `ERROR: demo` được gửi qua stderr, thường vẫn hiện trên terminal hoặc trong bộ thu log, nhưng không thành dữ liệu của `grep`.

### Bài tập B — Đặt `2>&1` thay đổi điều gì?

```bash
bash -c '
    printf "row:ready\n"
    printf "ERROR: demo\n" >&2
' 2>&1 | grep '.'
```

**Đáp án:** đầu vào của `grep` bây giờ có **cả hai dòng**. Dòng lỗi không còn được tách khỏi dữ liệu; nếu downstream đòi chỉ nhận các bản ghi `row:...` thì đây là cách nối không phù hợp.

### Bài tập C — Chuyển lỗi của đúng công đoạn nào?

Xét:

```bash
bash -c 'printf "item:x\n"; printf "WARN left\n" >&2' \
    2> 'left.log' |
grep '^item:' 2> 'right.log'
```

**Đáp án:** stderr của lệnh Bash con đi vào `left.log`; stderr của `grep` (nếu có) đi vào `right.log`. Stdout của lệnh Bash con vẫn qua pipe đến `grep`. Hai tệp log không phải bản sao của cùng một luồng lỗi.

### Bài tập D — Producer thất bại sau khi có dữ liệu

```bash
bash -c 'printf "row:partial\n"; exit 7' | grep '^row:'
stages=( "${PIPESTATUS[@]}" )
printf 'Left=%s Right=%s\n' "${stages[0]}" "${stages[1]}"
```

**Đáp án:** dự kiến `Left=7 Right=0`. Bước lọc tìm thấy dòng nhưng producer thất bại. Trong Bash mặc định chưa bật `pipefail`, mã chung pipeline có thể là 0; đừng công bố dữ liệu từng phần khi producer chưa hoàn thành.

### Bài tập E — Dùng `tee` có lưu stderr không?

```bash
bash -c '
    printf "row:1\n"
    printf "WARN: test\n" >&2
' 2> 'error.log' | tee 'rows.log'
```

**Đáp án:** `rows.log` chứa `row:1`; `error.log` chứa `WARN: test`. `tee` chỉ nhận stdout từ producer qua pipeline, không tự đọc error stream của producer.

### Bài tập F — Sửa pipeline xuất JSON đang bị trộn log

Mã ban đầu:

```bash
bash -c '
    printf "Loading...\n"
    printf "{\"ok\":true}\n"
' | cat
```

**Yêu cầu:** chỉ đưa JSON cho công đoạn bên phải, nhưng vẫn thông báo tiến độ.

**Cách sửa:**

```bash
bash -c '
    printf "Loading...\n" >&2
    printf "{\"ok\":true}\n"
' | cat
```

**Giải thích:** chuyển thông điệp `Loading...` sang stderr, giữ stdout chỉ chứa JSON. Trong ứng dụng thật cần dùng bộ tuần tự hóa JSON phù hợp thay vì tự nối chuỗi từ dữ liệu không đáng tin.

### Bài tập G — PowerShell có mấy luồng được tách?

```powershell
& {
    Write-Output 'row:x'
    Write-Warning 'warn'
    Write-Error 'error' -ErrorAction Continue
} 2> 'errors.log' 3> 'warnings.log' |
    Where-Object { $_ -like 'row:*' }
```

**Đáp án:** success stream chứa `row:x` đi vào `Where-Object`; Error stream được chuyển vào `errors.log`; Warning stream vào `warnings.log`. Lỗi không kết thúc từ `Write-Error` không tự bảo đảm script dừng, nên vẫn cần chính sách xử lý thất bại khi ứng dụng đòi hỏi.

### Bài tập H — Vì sao không chỉ kiểm tra kích thước tệp stdout?

Một bước xuất báo cáo ghi 100 dòng vào `staging.csv` rồi trả mã 7. Vì tệp không rỗng, người viết đề xuất đưa ngay nó vào thư mục phát hành.

**Đáp án:** không đủ an toàn. Dữ liệu có thể chỉ là **phần đầu** của một báo cáo chưa hoàn tất. Cần kiểm tra mã của producer và các công đoạn, xác minh tính toàn vẹn/định dạng, rồi mới quyết định công bố. Tệp không rỗng hoặc lệnh lọc cuối thành công không chứng minh producer thành công.

### Bài tập I — Muốn vừa xem stderr vừa lưu log thì làm thế nào?

Một người dùng Bash muốn stdout tiếp tục truyền sang bộ lọc, nhưng muốn cảnh báo của producer xuất hiện trên terminal và được ghi vào file.

**Đáp án:** có thể sử dụng process substitution Bash với `2> >(tee -a 'errors.log' >&2)` nếu hiểu rõ giới hạn bất đồng bộ và cần thiết kế cơ chế chờ/kiểm tra trạng thái của `tee`. Nếu không có yêu cầu thời gian thực, `producer 2> errors.log | consumer` rồi đọc log sau khi producer hoàn thành đơn giản và dễ kiểm chứng hơn.

### Bài tập J — Khi bật `pipefail`, lỗi có luôn là dữ liệu sai không?

Consumer chỉ đọc vài dòng đầu rồi chủ động đóng pipe. Producer tiếp tục ghi và nhận lỗi `SIGPIPE`.

**Đáp án:** không nhất thiết là dữ liệu nguồn sai; đây có thể là hệ quả của việc consumer không còn đọc. Cần xác định giao thức tiêu thụ dữ liệu trước khi kết luận pipeline thất bại nghiệp vụ hay chỉ kết thúc sớm theo ý định. `pipefail` giúp phát hiện mã khác 0 nhưng không tự giải thích **nguyên nhân**.

## 15. Checklist trước khi dùng pipeline trong CI hoặc script

| Câu hỏi kiểm tra | Cách xử lý |
| --- | --- |
| Downstream mong loại dữ liệu gì? | Xác định hợp đồng đầu vào: CSV, JSON, danh sách đường dẫn hay đối tượng PowerShell. |
| Producer có in thông báo chẩn đoán lên stdout không? | Đưa log/chẩn đoán sang stderr; giữ stdout sạch. |
| Stderr đang đi đâu? | Để đến terminal, bộ thu log hoặc chuyển có chủ đích bằng `2>`/`2>>`. |
| Log cần theo từng công đoạn? | Chuyển hướng stderr ở đúng lệnh/hàm hoặc nhóm lệnh, đặt tên file dễ truy vết. |
| Có dùng `2>&1` hay toán tử pipe gộp của Bash không? | Chỉ dùng khi downstream thực sự muốn đọc cả dữ liệu và chẩn đoán. |
| Có dùng `tee` không? | Hiểu nó đọc **stdin của chính tee**, thường là stdout của producer qua pipe. |
| Producer có thể thất bại sau khi xuất dữ liệu? | Không công bố kết quả chưa xác minh; xem mã từng công đoạn. |
| Có bỏ sót lỗi pipeline không? | Trong Bash, cân nhắc `pipefail` và lưu `PIPESTATUS` ngay sau pipeline. |
| Dùng PowerShell hay Bash? | Phân biệt PowerShell Success/Error/Warning streams, pipeline đối tượng và lỗi native. |
| Có thông điệp không kết thúc? | Với PowerShell, xác định khi nào cần `-ErrorAction Stop`/`try-catch`. |
| Có định tuyến log qua process substitution? | Thiết kế cách chờ/giám sát tiến trình phụ và tránh coi mã pipeline chính là mã của `tee`. |
| Log và tệp staging có an toàn? | Kiểm tra đường dẫn, quyền ghi, dữ liệu nhạy cảm, chính sách ghi đè và thời gian lưu. |

**Kết luận:** một pipeline đáng tin cậy phải bảo vệ cả **đường đi của dữ liệu** lẫn **tín hiệu lỗi**. Trong Bash, dấu pipe thông thường đưa stdout của công đoạn trước vào stdin công đoạn sau; stderr nên đi đến kênh chẩn đoán riêng bằng `2>` hoặc cơ chế logging phù hợp. Trong PowerShell, Success stream truyền dữ liệu/đối tượng, còn Error/Warning và các stream khác cần được quản lý theo đúng mục đích. Bất kể shell nào, **tách stderr không thay thế kiểm tra mã thoát, trạng thái từng công đoạn và tính đầy đủ của kết quả**. Đó là nền tảng của pipeline tự động hóa an toàn, dễ vận hành và dễ kiểm chứng.
