# Điều kiện chạy tiếp, dừng hoặc thực hiện nhánh phục hồi

> **Chương:** Mã thoát và lỗi  
> **Trọng tâm:** Một script đáng tin cậy không chỉ “chạy các lệnh theo thứ tự”, mà phải biết **lệnh nào thành công, lệnh nào thất bại, lỗi nào có thể phục hồi, lỗi nào buộc dừng**, và kết quả cuối cùng phải được phản ánh qua **mã thoát**. Bài này xây dựng cách tư duy và các mẫu kiểm soát luồng cho POSIX sh/Bash và PowerShell, trong bối cảnh tự động hóa dòng lệnh, xử lý file, cấu hình môi trường, tiến trình và CI.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mã thoát `0`, mã khác `0`, biến `$?` trong POSIX sh/Bash và sự khác biệt với thông điệp in ra stdout/stderr.
2. Thiết kế ba quyết định **chạy tiếp**, **dừng có lỗi**, **rẽ sang nhánh phục hồi** dựa trên trạng thái có thể kiểm tra.
3. Sử dụng đúng `if command; then ... else ... fi`, `&&`, `||`, `case` và `exit N`; nhận diện bẫy logic của `cmd && next || recover`.
4. Đọc mã thoát ngay sau lệnh cần kiểm tra; tránh mất trạng thái do một lệnh khác ghi đè `$?` hoặc bởi toán tử phủ định `!`.
5. Hiểu những giới hạn của `set -e`, `set -u`, `pipefail` và trạng thái pipeline; không coi chúng là chiến lược xử lý lỗi thay cho nhánh tường minh.
6. Phân biệt lỗi đầu vào, lỗi môi trường, lỗi tạm thời và lỗi một phần; chọn hợp lý giữa **fail fast**, **retry có giới hạn**, **fallback**, **cleanup** và **compensation**.
7. Viết PowerShell với `try/catch/finally`, `throw`, `-ErrorAction Stop`, `$?` và `$LASTEXITCODE`; nhận diện lỗi cmdlet khác mã thoát native.
8. Thực hành hai lab an toàn, có thể dự đoán đầu ra và kiểm tra exit code trong Bash/POSIX hoặc PowerShell.

**Kiến thức đầu vào:** Biết shell, biến, quoting, tham số/đối số, stdin/stdout/stderr, pipeline và cách khởi chạy script. Các ví dụ chỉ dùng lệnh giả lập hoặc dữ liệu mẫu; không cần quyền quản trị và không thay đổi hệ thống thật.

## 2. Mã thoát là tín hiệu điều khiển, không phải thông báo trên màn hình

Trong POSIX sh/Bash, một lệnh kết thúc với **exit status**; thông thường:

- `0`: thành công theo quy ước của lệnh đó.
- **Khác 0**: một trạng thái không thành công, không khớp, lỗi hoặc điều kiện đặc biệt theo quy ước của **chính chương trình**.
- Trong Unix/POSIX, các mã status được shell biểu diễn trong phạm vi hữu hạn; nên chọn các mã dương nhỏ được định nghĩa rõ cho script, không tự suy ý nghĩa phổ quát cho tất cả mã khác 0.

Ví dụ:

~~~sh
(
    true
    printf 'true status=%s\n' "$?"
    false
    printf 'false status=%s\n' "$?"
)
~~~

Kết quả:

~~~text
true status=0
false status=1
~~~

`true` và `false` là các tiện ích/builtin giả lập trạng thái, không cần file thật. Chúng rất phù hợp cho bài thực hành về nhánh lỗi.

### 2.1. Ba kênh thông tin tách biệt

~~~text
                     Chương trình / lệnh
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
      stdout (fd 1)     stderr (fd 2)     exit status
      dữ liệu thường    chẩn đoán/lỗi     0, 1, 2, ...
          |                 |                 |
          v                 v                 v
      pipe / file        terminal/log      if/&&/||/CI
~~~

**Không được đánh đồng** việc “không có dòng lỗi trên màn hình” với exit status `0`. Một chương trình có thể:

- In thông báo lỗi qua stderr và trả mã khác `0`.
- Trả mã khác `0` **nhưng không in gì**, chẳng hạn một điều kiện không khớp.
- In một cảnh báo qua stderr nhưng vẫn trả `0`.
- In văn bản trông giống lỗi ra stdout nhưng trả `0`.

Khi tự động hóa, **hợp đồng mã thoát của từng công cụ** mới quyết định nhánh chạy, chứ không phải chỉ tìm chữ “error” trong output.

### 2.2. “Không tìm thấy” có phải lỗi bắt buộc không?

Ví dụ `grep` thường phân biệt:

| Exit status của `grep` | Ý nghĩa thực hành |
|---|---|
| `0` | Tìm thấy ít nhất một dòng khớp. |
| `1` | Không tìm thấy dòng khớp; có thể là kết quả **bình thường** tùy bài toán. |
| Lớn hơn `1` | Có lỗi xử lý trong các triển khai phổ biến; xem tài liệu công cụ đang dùng. |

Nếu bạn đang tìm xem có trường `ready` hay không, `grep` trả `1` có thể chỉ có nghĩa “chưa sẵn sàng”, cần chuyển sang nhánh đợi/chẩn đoán. Nếu một bước bắt buộc phải tìm thấy marker, cùng status đó có thể khiến **toàn script** phải dừng.

**Kết luận:** “Khác 0” không tự động là “hệ thống hỏng”; quyết định tiếp tục hay dừng phải gắn với **ngữ nghĩa của thao tác**.

## 3. Ma trận quyết định trước khi viết nhánh

Trước khi code, hãy phân loại kết quả:

| Tình huống | Ví dụ | Nhánh phù hợp | Lý do |
|---|---|---|---|
| Thành công | File đầu vào đúng schema; lệnh hoàn thành | **Tiếp tục** | Tiền điều kiện của bước sau đã thỏa. |
| Điều kiện không khớp nhưng bình thường | Không có bản ghi phù hợp bộ lọc | **Tiếp tục có nhánh khác** | Đây là một kết quả hợp lệ. |
| Thiếu đầu vào bắt buộc | Không có path/cấu hình cần thiết | **Dừng sớm** | Retry sẽ không tự tạo ra dữ liệu. |
| Lỗi cú pháp hoặc cấu hình | Giá trị tham số không hợp lệ | **Dừng và báo rõ** | Cần sửa yêu cầu hoặc cấu hình. |
| Lỗi tạm thời | Tài nguyên có thể đang bận, mạng thoáng gián đoạn | **Retry có giới hạn** | Có khả năng thành công ở lượt sau. |
| Lỗi có fallback đã định nghĩa | Không tìm thấy file cấu hình tùy chọn | **Dùng mặc định có kiểm soát** | Được phép tiếp tục theo hợp đồng. |
| Ghi được một phần rồi lỗi | Tạo file tạm xong, bước kiểm tra hỏng | **Cleanup/compensate rồi dừng** | Không để kết quả dang dở được hiểu là hoàn tất. |
| Lỗi không biết nguyên nhân | Status khác dự kiến | **Dừng và bảo toàn chứng cứ** | Đoán lỗi có thể gây hỏng dữ liệu thêm. |

Sơ đồ điều khiển tổng quát:

~~~text
              Thực hiện bước A
                     |
                     v
               Kiểm tra status
                     |
          +----------+-----------+
          |          |           |
        Success    Expected    Unexpected
          |       condition       error
          v          |             |
      Bước B      Chọn nhánh     Có retry an toàn?
                     |             |
                     v       +-----+-----+
                  Fallback   |           |
                         Có giới hạn?   Không
                              |           |
                              v           v
                           Thử lại    Dọn dẹp,
                                      báo lỗi,
                                      exit nonzero
~~~

**Hai câu hỏi cốt lõi:** “Nếu bỏ qua lỗi này, dữ liệu/trạng thái sau có còn hợp lệ không?” và “Thử lại có thể gây tác dụng phụ lặp hay không?”. Nếu chưa có câu trả lời, ưu tiên **không tự động tiếp tục**.

## 4. POSIX sh/Bash: rẽ nhánh theo trạng thái lệnh bằng `if`

### 4.1. Kiểm tra trực tiếp kết quả thay vì nhìn stdout

~~~sh
(
    if true; then
        printf '%s\n' 'step A: continue'
    else
        printf '%s\n' 'step A: failed'
    fi

    if false; then
        printf '%s\n' 'step B: continue'
    else
        printf '%s\n' 'step B: choose recovery'
    fi
)
~~~

Kết quả:

~~~text
step A: continue
step B: choose recovery
~~~

`if` kiểm tra **exit status của lệnh/nhóm lệnh điều kiện**, không yêu cầu lệnh đó in chuỗi `true` hoặc `false`.

### 4.2. Điều kiện file chỉ là phép kiểm tra trạng thái

~~~sh
(
    config='./optional-config.txt'

    if [ -f "$config" ]; then
        printf '%s\n' 'Use existing config'
    else
        printf '%s\n' 'Use documented defaults'
    fi
)
~~~

`[ -f "$config" ]` thành công khi đó là file thông thường (theo phép kiểm tra của `test`) và thất bại khi không thỏa điều kiện. Việc kiểm tra **không mở file** hay tự sửa cấu hình.

**Cảnh báo TOCTOU:** File có thể bị thay đổi giữa lúc `-f` kiểm tra và lệnh sau mở file. Với dữ liệu quan trọng, thao tác đọc/ghi thật vẫn phải xử lý lỗi, không lấy kết quả kiểm tra tồn tại làm bảo đảm.

### 4.3. Kiểm tra số tham số trước khi truy cập

~~~sh
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s INPUT\n' "$0" >&2
    exit 2
fi

input=$1
~~~

Mẫu trên dành cho **script**, không nên dán rời vào terminal tương tác vì `exit` có thể đóng shell. Kiểm tra thiếu/sai tham số trước khi thực hiện công việc sẽ giúp các lỗi cấu hình được phát hiện sớm.

### 4.4. Viết nhánh phục hồi có giới hạn

~~~sh
(
    available=no

    if [ "$available" = yes ]; then
        printf '%s\n' 'Use primary source'
    else
        printf '%s\n' 'Primary source unavailable'
        printf '%s\n' 'Use approved sample fallback'
    fi
)
~~~

Trong ứng dụng thật, fallback chỉ hợp lệ nếu **yêu cầu nghiệp vụ cho phép**. Ví dụ: dùng cấu hình mặc định được tài liệu hóa có thể chấp nhận; tự động dùng dữ liệu cũ để tính báo cáo tài chính khi nguồn mới lỗi có thể là hành vi sai.

## 5. `$?`: chụp trạng thái đúng lúc, không làm mất lỗi

`$?` phản ánh exit status của **lệnh/pipeline gần nhất** ở ngữ cảnh tương ứng. Một lệnh mới có thể thay đổi giá trị đó ngay lập tức.

### 5.1. Mẫu đúng

~~~sh
(
    false
    rc=$?
    printf 'recorded status=%s\n' "$rc"
)
~~~

Kết quả:

~~~text
recorded status=1
~~~

### 5.2. Mẫu sai

~~~sh
(
    false
    printf '%s\n' 'This line ran'
    printf 'wrong status=%s\n' "$?"
)
~~~

Kết quả của `$?` ở cuối phản ánh **lệnh `printf` trước đó**, thường là `0`, chứ không còn status của `false`.

**Quy tắc:** Nếu cần mã lỗi cụ thể, lưu nó vào biến **ngay sau** lệnh cần kiểm tra; hoặc dùng `if command; then ... else ... fi` để khỏi phụ thuộc thứ tự kiểm tra.

### 5.3. Nhánh `if` vẫn lấy được mã gốc

~~~sh
(
    if false; then
        printf '%s\n' 'unexpected success'
    else
        rc=$?
        printf 'failure status=%s\n' "$rc"
    fi
)
~~~

Kết quả:

~~~text
failure status=1
~~~

Ngay khi vào nhánh `else`, nếu chưa chạy thêm lệnh, `$?` vẫn phản ánh điều kiện thất bại. Trái lại, khi viết `if ! command; then`, toán tử `!` **đảo trạng thái**, nên `$?` trong nhánh đó không còn là mã gốc của lệnh (xem mục 8).

## 6. `&&`, `||` và ý nghĩa của short-circuit

### 6.1. Chỉ chạy bước sau nếu bước trước thành công

~~~sh
true && printf '%s\n' 'run next'
false && printf '%s\n' 'this is skipped'
~~~

Chỉ dòng `run next` được in. Toán tử `&&` không biến bước trước thành công; nó **bỏ qua vế phải khi vế trái thất bại**.

### 6.2. Chạy fallback nếu bước trước thất bại

~~~sh
false || printf '%s\n' 'perform fallback'
true || printf '%s\n' 'this is skipped'
~~~

Chỉ dòng `perform fallback` được in. Toán tử `||` đánh giá vế phải khi vế trái trả status khác `0`.

### 6.3. Bẫy `A && B || C`

~~~sh
(
    true &&
        false ||
        printf '%s\n' 'recovery branch also ran'
)
~~~

Kết quả:

~~~text
recovery branch also ran
~~~

Vì `A` thành công nên `B` chạy; **`B` thất bại**, khiến `C` chạy. Mẫu `A && B || C` **không tương đương tuyệt đối với `if A; then B; else C; fi`** nếu `B` có thể thất bại.

Trong POSIX sh, `&&` và `||` cùng mức ưu tiên và được kết hợp **từ trái sang phải**. Để có ngữ nghĩa rõ:

~~~sh
if prerequisite; then
    perform_main_step
else
    perform_fallback
fi
~~~

Đoạn trên là **mẫu cấu trúc**; các tên lệnh đại diện phải được thay bằng function/command thật trước khi chạy. Với logic nghiệp vụ có nhiều nhánh, `if` thường dễ đọc, dễ kiểm thử và dễ bảo toàn mã lỗi hơn việc nối dài chuỗi toán tử.

### 6.4. Tránh để `|| true` che lỗi quan trọng

~~~sh
# Chỉ thích hợp nếu thất bại thực sự được phép bỏ qua:
# optional_command || true
~~~

Nếu một lệnh bắt buộc bị bọc bằng `|| true`, status cuối có thể chuyển thành `0`, khiến CI tưởng mọi thứ đã thành công. Chỉ dùng cơ chế bỏ qua khi **đã xác định được loại lỗi nào được phép bỏ qua**, có ghi chú và quan sát thích hợp.

## 7. Chọn mã lỗi và thông báo khi script phải dừng

### 7.1. Ba loại kết quả nên được phân biệt

Một CLI thường cần xác định:

1. **Thành công:** kết quả đúng, status `0`.
2. **Từ chối đầu vào hoặc cấu hình:** phải sửa lời gọi/script, status khác `0` với hướng dẫn rõ.
3. **Lỗi khi thực thi:** một thao tác bắt buộc thất bại, status khác `0` và có thông báo ngắn về bước lỗi.

Không có bảng mã lỗi **duy nhất** bắt buộc cho mọi công cụ. Nhiều CLI sử dụng `2` cho lỗi cú pháp/usage, nhưng đây là **quy ước của từng công cụ**. Khi viết script cho CI, hãy tài liệu hóa mã mình chọn, không suy rằng `2` của mọi ứng dụng có cùng nghĩa.

### 7.2. Hàm usage và lỗi trong POSIX sh

~~~sh
#!/bin/sh
# Ví dụ file: check-input.sh

usage() {
    printf 'Usage: %s INPUT\n' "$0"
}

if [ "$#" -ne 1 ]; then
    printf '%s\n' 'ERROR: expected exactly one INPUT' >&2
    usage >&2
    exit 2
fi

input=$1
if [ ! -r "$input" ]; then
    printf '%s\n' 'ERROR: input cannot be read' >&2
    exit 3
fi

printf '%s\n' 'Input is available for the next step'
exit 0
~~~

Đây là script minh họa cú pháp. Nó chỉ kiểm tra điều kiện file đọc được, chưa đọc hay xử lý nội dung. Trong chương trình thật, **việc mở file có thể vẫn thất bại sau khi kiểm tra**, nên bước đọc tiếp theo cũng cần kiểm tra lỗi.

**Tránh in nguyên đường dẫn người dùng cung cấp vào log công khai** nếu đường dẫn chứa thông tin nhạy cảm hoặc ký tự điều khiển; tại đây thông báo lỗi được chuẩn hóa.

### 7.3. Mã thoát và `return` không đồng nghĩa

- `exit N` kết thúc **shell/script hiện tại** với mã `N`. Trong terminal tương tác, dùng `exit` không đúng chỗ có thể đóng phiên.
- `return N` dùng để kết thúc một **shell function** hoặc script được source/dot theo quy tắc shell, trả trạng thái cho caller mà không nhất thiết kết thúc toàn script.

~~~sh
(
    validate_demo() {
        [ "$1" = approved ] || return 2
        return 0
    }

    if validate_demo rejected; then
        printf '%s\n' 'continue'
    else
        rc=$?
        printf 'validation failed: %s\n' "$rc"
    fi

    printf '%s\n' 'outer script still running'
)
~~~

Kết quả:

~~~text
validation failed: 2
outer script still running
~~~

Function trả `2` nhưng caller **chọn** nhánh xử lý thay vì bị ép thoát. Tính tường minh này giúp thực hiện phục hồi khi được phép.

### 7.4. Một số mã cần hiểu theo chương trình đích

Trên các shell Unix, status `126` và `127` thường gắn với tình huống lệnh không thể chạy hoặc không tìm thấy, còn trạng thái do signal có thể được shell mã hóa theo quy ước riêng. Không lấy những con số đó làm bảng mã cho mọi chương trình và mọi nền tảng.

Khi nhận một mã lỗi khác dự kiến, giữ nguyên **mã gốc nếu phù hợp** hoặc ánh xạ có tài liệu sang mã của CLI mình. Đừng tùy tiện chuyển mọi lỗi thành `0` chỉ để “job xanh”.

## 8. Toán tử phủ định `!` và các tình huống mã gốc biến mất

Toán tử `!` đảo kết quả thành công/thất bại của pipeline theo quy tắc shell.

~~~sh
(
    if ! false; then
        printf 'inverted status=%s\n' "$?"
    fi
)
~~~

Kết quả:

~~~text
inverted status=0
~~~

`false` trả `1`, nhưng `! false` thành công với status `0`. Trong thân `then`, giá trị `$?` không phải mã thất bại gốc.

### 8.1. Khi chỉ muốn boolean, `!` có thể phù hợp

~~~sh
if ! [ -e './optional.txt' ]; then
    printf '%s\n' 'Optional file is absent'
fi
~~~

Ở đây không cần mã lỗi gốc; chỉ cần kết quả **phủ định** một phép kiểm tra.

### 8.2. Khi cần chẩn đoán mã, dùng `else`

~~~sh
(
    if false; then
        printf '%s\n' 'success'
    else
        rc=$?
        printf 'original code=%s\n' "$rc"
    fi
)
~~~

Khi lệnh có nhiều kiểu lỗi và mã gốc quan trọng cho retry/cleanup, đừng dùng `if ! command; then rc=$?` để lấy mã gốc; nó thường đã trở thành `0`.

### 8.3. Phân loại nhiều mã lỗi với `case`

~~~sh
(
    sample_lookup() { return 1; }

    if sample_lookup; then
        printf '%s\n' 'Found'
    else
        rc=$?
        case $rc in
            1)
                printf '%s\n' 'Not found: use empty result'
                ;;
            2)
                printf '%s\n' 'Input error: stop'
                ;;
            *)
                printf 'Unexpected failure: %s\n' "$rc" >&2
                ;;
        esac
    fi
)
~~~

Đây là **hợp đồng mô phỏng** của function `sample_lookup`. Chỉ sử dụng bảng mã `1` = không tìm thấy, `2` = input error khi chương trình đích **đã định nghĩa** chúng như vậy.

## 9. `set -e`: dừng sớm hữu ích nhưng không phải “bắt tất cả lỗi”

Trong POSIX sh/Bash, `set -e` (*errexit*) yêu cầu shell thoát khi một số lệnh thất bại, nhưng có **nhiều ngoại lệ theo ngữ cảnh cú pháp**. Vì vậy nó không thể thay thế một chiến lược xử lý lỗi tường minh.

### 9.1. Minh họa trường hợp dừng

~~~sh
sh -c '
    set -e
    printf "%s\n" "before"
    false
    printf "%s\n" "after (not printed)"
' || printf '%s\n' 'child stopped because a required command failed'
~~~

Kết quả:

~~~text
before
child stopped because a required command failed
~~~

Ở đây sử dụng `sh -c` trong **tiến trình shell con** để trình diễn, không bật `set -e` cho terminal cha.

### 9.2. Các ngữ cảnh ngoại lệ thường gặp

Hành vi `errexit` bị ảnh hưởng khi lệnh là phần kiểm tra của `if`, `while` hoặc `until`, ở vế trái của `&&` / `||`, trong pipeline và trong một số ngữ cảnh phủ định `!`.

~~~sh
sh -c '
    set -e
    if false; then
        printf "%s\n" "not printed"
    fi
    printf "%s\n" "still running"
'
~~~

Kết quả:

~~~text
still running
~~~

Điều này **không phải lỗi của `set -e`**: một lệnh trả nonzero trong điều kiện `if` được dùng để **chọn nhánh**, không nhất thiết là lỗi khiến script phải thoát.

### 9.3. Đừng dựa vào `set -e` bên trong function phức tạp

Function được gọi trong một điều kiện, danh sách `&&/||` hoặc ngữ cảnh khác có thể khiến logic `errexit` bên trong function không hoạt động như trực giác. Các shell còn có khác biệt ở command substitution, subshell và pipeline.

**Nguyên tắc:** Với mỗi bước quan trọng (đọc input, tạo file, ghi kết quả, khởi chạy dịch vụ), viết kiểm tra trạng thái **ngay tại nơi gọi**:

~~~sh
# Mẫu cấu trúc trong script; critical_step phải là lệnh có thật.
if critical_step; then
    printf '%s\n' 'required step passed'
else
    rc=$?
    printf 'required step failed with status=%s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Nhờ vậy hành vi không phụ thuộc ngầm vào mọi ngoại lệ của `set -e`.

### 9.4. `set -u` khác `set -e`

`set -u` (*nounset*) khiến một số phép mở rộng tham số chưa được đặt gây lỗi, hữu ích để phát hiện lỗi chính tả biến. Nó **không** kiểm tra mọi lỗi ứng dụng, không có nghĩa biến rỗng là sai, và có thể cần cách kiểm tra an toàn:

~~~sh
if [ -n "${OPTIONAL_VALUE-}" ]; then
    printf '%s\n' 'Optional value is set and nonempty'
fi
~~~

Cú pháp `${OPTIONAL_VALUE-}` mở rộng thành chuỗi rỗng nếu biến chưa đặt, tránh lỗi unbound parameter trong những tình huống thông thường dưới `set -u`. Trong ví dụ, chỉ kiểm tra tính khác rỗng; không in nội dung biến.

**Nhớ:** `set -e` liên quan phản ứng khi lệnh thất bại; `set -u` liên quan tham số không được đặt. Không có cơ chế nào tự quyết định được lỗi nào cần retry hoặc fallback.

## 10. Pipeline: lỗi của bước trước có thể bị che khuất

Theo POSIX sh thông thường, trạng thái của `A | B` phản ánh **lệnh cuối `B`**, trừ ngữ cảnh phủ định và tính năng riêng của shell.

~~~sh
(
    false | true
    printf 'pipeline status=%s\n' "$?"
)
~~~

Kết quả:

~~~text
pipeline status=0
~~~

Lệnh `false` thất bại, nhưng `true` ở cuối pipeline thành công. Nếu bước `false` đại diện cho việc tạo dữ liệu quan trọng mà không hoàn thành, việc chỉ nhìn status `0` của pipeline là rất nguy hiểm.

### 10.1. Bash `pipefail`: hữu ích, không thuộc POSIX sh

Trong Bash:

~~~bash
(
    set -o pipefail
    false | true
    printf 'with pipefail=%s\n' "$?"
)
~~~

Kết quả:

~~~text
with pipefail=1
~~~

Khi `pipefail` bật trong Bash, status pipeline thường là status của **lệnh thất bại ngoài cùng bên phải** (hoặc `0` nếu tất cả thành công). Nó giúp phát hiện lỗi ở các bước trước, nhưng **không phải tiêu chuẩn POSIX** và không tự biết lỗi nào được phép bỏ qua.

**Không** đưa `set -o pipefail` vào script `#!/bin/sh` portable nếu không xác nhận shell đích hỗ trợ.

### 10.2. Bash `PIPESTATUS`: kiểm tra từng bước

~~~bash
false | true
codes=("${PIPESTATUS[@]}")
printf 'first=%s second=%s\n' "${codes[0]}" "${codes[1]}"
~~~

Kết quả:

~~~text
first=1 second=0
~~~

`PIPESTATUS` là mảng đặc biệt của Bash lưu trạng thái các thành phần của pipeline vừa chạy. **Bản thân lệnh tiếp theo** cũng làm cập nhật mảng này, nên cần sao chép ngay như ví dụ. Cú pháp mảng Bash không chạy trong POSIX `sh`.

### 10.3. Kiểm soát lỗi pipeline trong script portable

Với bước quan trọng, hãy cân nhắc **tách pipeline thành các giai đoạn được kiểm tra**. Ví dụ mô tả:

~~~sh
# Pseudocode dùng tên hàm minh họa:
# if ! produce_data > "$temp"; then
#     handle_failure
# fi
# if ! transform_data < "$temp" > "$output"; then
#     handle_failure
# fi
~~~

Trong script thật, hãy dùng file tạm **thuộc workspace riêng**, quyền phù hợp, tên không xung đột và cleanup khi lỗi. Tách bước khiến mã thoát của từng command rõ hơn, tránh phụ thuộc vào trạng thái chỉ của lệnh cuối pipeline.

### 10.4. Không nhầm status pipeline với dữ liệu trong pipe

Pipe truyền **stdout** của một lệnh thành **stdin** của lệnh sau. Nó không tự truyền stderr hoặc cấu trúc lỗi. Nếu cần biết **tại sao** bước A thất bại, cần có chiến lược log/chẩn đoán thích hợp chứ không chỉ đặt `| grep Error` rồi dựa trên output.

## 11. Retry: chỉ thử lại khi lỗi tạm thời và thao tác có thể lặp an toàn

Retry là một **nhánh phục hồi** đặc biệt: khi bước thất bại, script chờ hoặc đổi điều kiện rồi thử lại. Retry không thể sửa mọi vấn đề.

### 11.1. Điều kiện để retry đúng

| Câu hỏi | Ví dụ có thể retry | Ví dụ **không** nên retry tự động |
|---|---|---|
| Lỗi có khả năng tạm thời? | File lock do process khác giữ trong thời gian ngắn. | Lỗi cú pháp option, thiếu quyền vĩnh viễn. |
| Thao tác có **idempotent**? | Kiểm tra trạng thái, đọc file, ghi đè có điều kiện an toàn. | Tạo thanh toán/đơn hàng mới mỗi lần gọi không có idempotency key. |
| Có giới hạn số lần? | Tối đa 3 lượt, sau đó báo lỗi. | Vòng vô hạn khiến job treo. |
| Có chính sách đợi? | Chờ có giới hạn, thêm jitter nếu cần phân tán tải. | Retry liên tục làm quá tải hệ thống. |
| Có kiểm tra loại lỗi? | Chỉ retry mã “tạm thời” do công cụ định nghĩa. | Retry mọi nonzero kể cả tham số sai. |
| Có ghi lại kết quả cuối? | Trả `0` nếu thành công, nonzero nếu hết lượt. | In “thất bại” nhưng vô tình exit `0`. |

Đặc biệt trong pipeline triển khai, **không retry tác vụ có tác dụng phụ khó đảo ngược** nếu API không cung cấp cơ chế bảo đảm chống trùng.

### 11.2. Retry POSIX sh với một thao tác giả lập

~~~sh
(
    simulated_step() {
        # Fail for attempts 1, 2; succeed on attempt 3.
        [ "$1" -ge 3 ]
    }

    attempt=1
    maximum=3

    while [ "$attempt" -le "$maximum" ]; do
        if simulated_step "$attempt"; then
            printf 'attempt %s: success\n' "$attempt"
            break
        else
            rc=$?
            printf 'attempt %s: failed (%s)\n' "$attempt" "$rc"

            if [ "$attempt" -ge "$maximum" ]; then
                printf '%s\n' 'retry budget exhausted' >&2
                exit "$rc"
            fi
        fi

        attempt=$((attempt + 1))
    done
)
~~~

Kết quả:

~~~text
attempt 1: failed (1)
attempt 2: failed (1)
attempt 3: success
~~~

Không có truy cập mạng hay file; `simulated_step` chỉ trả về trạng thái dựa trên chỉ số attempt. Trong kịch bản thật, thay function giả bằng một lệnh có **hợp đồng exit status đã được kiểm tra** và thêm thời gian chờ theo chính sách.

### 11.3. Tại sao không dùng retry không giới hạn?

~~~sh
# Ví dụ thiết kế xấu, không chạy:
# until important_operation; do :; done
~~~

Vòng trên không giới hạn, không đợi, không phân biệt lỗi tạm thời/vĩnh viễn và không cung cấp đường thoát khi hệ thống liên tục thất bại. Một job CI có thể treo mãi hoặc tạo áp lực lên dịch vụ.

Nếu dùng `sleep` trong script thật, giá trị đợi phải được giới hạn và tính vào tổng thời gian cho phép của job. Với API có rate limit, dùng chính sách được dịch vụ hỗ trợ thay vì tự chọn nhịp retry tùy tiện.

### 11.4. Retry không phải fallback

Retry **thử lại cùng thao tác**. Fallback **đổi sang phương án thay thế**:

~~~sh
(
    primary_available=no

    if [ "$primary_available" = yes ]; then
        source_name=primary
    else
        source_name=documented-default
    fi

    printf 'using=%s\n' "$source_name"
)
~~~

Kết quả `using=documented-default`. Đây là lựa chọn có **hợp đồng xác định trước**. Không tự đổi sang dữ liệu cũ hoặc endpoint khác chỉ để script không báo lỗi khi yêu cầu độ chính xác/nguồn gốc dữ liệu.

## 12. Tiếp tục có kiểm soát: lỗi tùy chọn, kết quả rỗng và cảnh báo

### 12.1. Không có kết quả không phải lúc nào cũng là lỗi

~~~sh
(
    if printf '%s\n' alpha beta | grep -Fq 'gamma'; then
        printf '%s\n' 'match found: continue main branch'
    else
        rc=$?
        case $rc in
            1) printf '%s\n' 'no match: continue with empty result' ;;
            *) printf 'search error: %s\n' "$rc" >&2; exit "$rc" ;;
        esac
    fi
)
~~~

Kết quả:

~~~text
no match: continue with empty result
~~~

Tùy chọn `-F` chọn tìm chuỗi literal; `-q` chọn không in kết quả khớp. Mẫu này phân biệt **không khớp** với **lỗi tìm kiếm**, dựa trên hợp đồng của `grep`. Tránh viết `grep ... || true` khi cần phân biệt hai trường hợp.

### 12.2. Lệnh tùy chọn được phép không có

Nếu một **bước tối ưu hóa phụ** có thể bỏ qua, ghi rõ:

~~~sh
(
    optional_feature_enabled=no

    if [ "$optional_feature_enabled" = yes ]; then
        printf '%s\n' 'Run optional enhancement'
    else
        printf '%s\n' 'Skip optional enhancement by policy'
    fi

    printf '%s\n' 'Continue required workflow'
)
~~~

Bước tùy chọn bị **bỏ qua do chính sách** khác với bước bắt buộc **đã chạy nhưng lỗi**. Không nên dùng `|| true` để xóa dấu vết lỗi của tác vụ bắt buộc.

### 12.3. Có trường hợp phải dừng dù vẫn còn dữ liệu

Nếu bước đọc file có status khác `0` nhưng đã in **một phần output**, đừng tự coi phần đó là dữ liệu hoàn chỉnh để tính toán. Với giao dịch, migration hoặc cập nhật trạng thái, kết quả một phần có thể nguy hiểm hơn việc dừng và báo lỗi.

Khi chương trình trả kết quả theo kiểu **partial success**, cần tài liệu hóa loại lỗi, số bản ghi đã hoàn thành, tính nhất quán và hành động tiếp theo. Nếu không có đủ thông tin để phục hồi an toàn, **fail closed** là lựa chọn thận trọng.

## 13. Cleanup và rollback: dọn tài nguyên không đồng nghĩa khôi phục mọi thay đổi

Trong một script nhiều bước, một thao tác có thể tạo file tạm, giữ lock, mở phiên hoặc ghi một phần. Khi lỗi, cần phân biệt:

- **Cleanup:** đóng/kết thúc những tài nguyên tạm, dọn artifact thử nghiệm thuộc script.
- **Rollback:** khôi phục trạng thái về trước giao dịch, chỉ khả thi nếu hệ thống có cơ chế hỗ trợ.
- **Compensation:** thực hiện một hành động bù trừ khi rollback nguyên tử không tồn tại; có thể cần giám sát/phê duyệt.

### 13.1. Mẫu cleanup của POSIX sh bằng trap

Trong POSIX shell, `trap ... 0` đăng ký hành động chạy khi shell thoát bình thường theo quy tắc trap. Ví dụ **không xóa file**:

~~~sh
(
    cleanup() {
        printf '%s\n' 'cleanup: release simulated resources'
    }

    trap 'cleanup' 0
    printf '%s\n' 'start'
    false
    rc=$?
    printf 'main status=%s\n' "$rc"
    exit "$rc"
)
printf 'caller continues after subshell: %s\n' "$?"
~~~

Kết quả:

~~~text
start
main status=1
cleanup: release simulated resources
caller continues after subshell: 1
~~~

Ở đây `exit 1` chỉ kết thúc **subshell trong dấu ngoặc**. Trap cleanup được gọi trước khi subshell kết thúc, và terminal cha vẫn tiếp tục. Không bật trap phức tạp ngay trong phiên tương tác nếu chưa hiểu phạm vi.

### 13.2. Cleanup cũng có thể thất bại

Một vấn đề khó: lệnh cleanup trả lỗi có thể **làm che mã lỗi gốc** nếu script dùng sai thứ tự hoặc bỏ qua trạng thái. Với script quan trọng, hãy chụp mã lỗi chính trước khi cleanup, thông báo riêng lỗi cleanup, rồi quyết định status cuối theo hợp đồng ứng dụng.

Một mẫu tổ chức rõ:

~~~sh
# Pseudocode: tên các hàm bên dưới chỉ để mô tả kiến trúc.
# if perform_main_work; then
#     primary_rc=0
# else
#     primary_rc=$?
# fi
# if release_resources; then
#     cleanup_rc=0
# else
#     cleanup_rc=$?
# fi
# if [ "$primary_rc" -ne 0 ]; then exit "$primary_rc"; fi
# if [ "$cleanup_rc" -ne 0 ]; then exit "$cleanup_rc"; fi
# exit 0
~~~

Nếu chọn trap, cần cân nhắc cách xử lý signal, lỗi cleanup, mã thoát trong trap và tránh cleanup lặp. POSIX `trap` có chi tiết khác giữa các shell và ngữ cảnh; không coi trap là **transaction** tự động.

### 13.3. Ghi kết quả theo giai đoạn trước khi công bố

Quy trình thận trọng khi sinh báo cáo:

~~~text
Validate input
      |
      v
Create staging output in an owned workspace
      |
      v
Check status + schema + row counts
      |
      +-- ERROR --> cleanup staging --> exit nonzero
      |
      v
Commit/publish result using a controlled operation
      |
      +-- ERROR --> report incomplete publication
      |
      v
Exit 0 only after required postconditions pass
~~~

Không ghi thẳng kết quả chưa kiểm tra vào file đích có giá trị. Việc thay file “nguyên tử” còn phụ thuộc filesystem, rename semantics, quyền, nền tảng và cách ứng dụng giữ file; không dùng ví dụ đơn giản này làm cam kết nguyên tử trên mọi hệ thống.

### 13.4. Tín hiệu dừng và tiến trình con

Script có thể bị dừng do signal, người dùng hủy, timeout của CI hoặc sự cố tiến trình. `trap` có thể hỗ trợ cleanup cho **những signal có thể bắt**, nhưng không bảo đảm chạy trong mọi tình huống, đặc biệt khi tiến trình bị cưỡng bức hủy.

Muốn phục hồi đáng tin, hãy thiết kế tác vụ có thể **khởi động lại sau gián đoạn**: lưu trạng thái/checkpoint phù hợp, nhận diện kết quả đã hoàn tất và không lặp tác dụng phụ nguy hiểm. Không đặt toàn bộ bảo đảm an toàn vào một trap cuối script.

## 14. PowerShell: `$?` và `$LASTEXITCODE` không giống nhau

PowerShell có hệ thống lỗi theo **cmdlet**, **script/function** và **chương trình native**. Không chuyển nguyên các quy tắc của Bash vào PowerShell.

### 14.1. Biến `$?`: thành công gần nhất ở mức PowerShell

~~~powershell
& {
    Write-Output 'sample'
    $first = $?
    Write-Output "last-command-success=$first"
}
~~~

Kết quả:

~~~text
sample
last-command-success=True
~~~

`$?` là giá trị Boolean phản ánh kết quả của thao tác gần nhất theo ngữ nghĩa PowerShell. Nó **không phải mã số POSIX** và cũng có thể bị cập nhật khi bạn chạy lệnh tiếp theo. Khi cần lưu, hãy chụp nó ngay sau lệnh được quan sát.

### 14.2. Biến `$LASTEXITCODE`: status native hoặc script dùng `exit`

Khi gọi chương trình ngoài (*native executable*) từ PowerShell, `$LASTEXITCODE` thường được dùng để đọc mã thoát cuối cùng của chương trình đó:

~~~powershell
# Mẫu cấu trúc: chỉ chạy nếu $program là executable có thật.
# & $program --check
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     throw "Native command failed with exit code $code"
# }
~~~

**Quan trọng:**

- Chạy một **cmdlet PowerShell** không nhất thiết đặt lại `$LASTEXITCODE`; giá trị có thể còn là mã của chương trình native **trước đó**.
- Một chương trình native trả `0` vẫn có thể in cảnh báo, còn chương trình trả khác `0` có thể không in gì.
- Mức độ PowerShell tự biến exit code của native thành error chịu ảnh hưởng **phiên bản và cấu hình** (đặc biệt các hành vi mới ở PowerShell 7); không mặc định `try/catch` sẽ bắt mọi native nonzero trên mọi máy.
- Khi cần kiểm tra, đọc `$LASTEXITCODE` ngay sau lệnh native và biến lỗi thành `throw` hoặc nhánh xử lý theo chính sách đã định nghĩa.

### 14.3. So sánh trên một bảng

| Kết quả | POSIX sh/Bash | PowerShell |
|---|---|---|
| Status gần nhất | `$?` là **một số**. | `$?` là **Boolean**. |
| Mã thoát native | Thường xem `$?` ngay sau lần gọi. | Thường xem `$LASTEXITCODE` ngay sau lần gọi native. |
| Cmdlet không thành công | Không có cùng mô hình cmdlet. | Có non-terminating/terminating errors, tùy cmdlet và tham số. |
| Dừng script | `exit N`. | `exit N` trong ngữ cảnh script/process phù hợp. |
| Thoát khỏi function | `return N` đặt status số. | `return VALUE` trả **giá trị**, không tương đương quy ước exit status số. |
| Nhánh khi lỗi | `if command; then ... else`. | `try/catch` cho terminating error, `if` cho điều kiện/bool, hoặc kiểm tra native code. |
| Dọn dẹp | `trap`, nhánh tường minh. | `finally` và nhánh tường minh. |

Không xây điều kiện kiểu `if ($LASTEXITCODE -ne 0)` sau hàng loạt cmdlet và cho rằng đó là kết quả của cmdlet cuối. Đúng hơn là dùng cách xử lý lỗi của chính cmdlet và chỉ dùng `$LASTEXITCODE` cho lệnh native thích hợp.

## 15. PowerShell: `try/catch/finally` và loại lỗi có thể bắt

### 15.1. `throw` tạo terminating error

~~~powershell
& {
    try {
        Write-Output 'before'
        throw 'simulated failure'
        Write-Output 'after (not reached)'
    }
    catch {
        Write-Output 'caught: choose recovery branch'
    }
    finally {
        Write-Output 'finally: perform cleanup'
    }
}
~~~

Kết quả:

~~~text
before
caught: choose recovery branch
finally: perform cleanup
~~~

`throw` tạo một lỗi *terminating*; `catch` nhận lỗi đó và `finally` chạy khi rời cấu trúc `try/catch` theo quy tắc PowerShell. Nếu nhánh `catch` xử lý xong mà không ném lỗi lại, luồng có thể **tiếp tục**; đây là quyết định phải có chủ đích.

### 15.2. Non-terminating error không tự đi vào `catch`

Nhiều cmdlet PowerShell có thể báo **non-terminating error**: ghi bản ghi vào error stream nhưng tiếp tục xử lý. Do đó:

~~~powershell
# Mẫu: yêu cầu lỗi đọc file trở thành terminating để catch.
try {
    Get-Content -LiteralPath './required.txt' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Warning 'Required input could not be read'
}
~~~

`-ErrorAction Stop` của cmdlet hỗ trợ common parameter này chuyển những lỗi non-terminating trong lời gọi thành terminating, cho phép nhánh `catch` xử lý.

**Lưu ý:** Đoạn này chỉ minh họa; file `required.txt` có thể tồn tại hoặc không, nên kết quả phụ thuộc workspace. Khi cần một ví dụ cho kết quả cố định, dùng `throw 'simulated failure'` như mục trước.

### 15.3. Tăng mức lỗi cho đúng phạm vi

PowerShell có `$ErrorActionPreference` để điều chỉnh hành vi xử lý lỗi ở phạm vi phù hợp, nhưng đặt nó toàn cục có thể làm thay đổi nhiều lời gọi khác. Với một thao tác cần bắt lỗi, ưu tiên tham số cụ thể:

~~~powershell
# Một lời gọi cụ thể:
# Get-Item -LiteralPath $path -ErrorAction Stop
~~~

Không dùng `-ErrorAction SilentlyContinue` cho mọi lệnh để che lỗi bắt buộc. “Không hiện thông báo” khác hoàn toàn với “đã phục hồi đúng và trạng thái cuối thành công”.

### 15.4. `catch` nên phân biệt lỗi có thể và không thể phục hồi

~~~powershell
& {
    $fallbackAllowed = $true

    try {
        throw 'simulated optional lookup failure'
    }
    catch {
        if ($fallbackAllowed) {
            Write-Output 'use documented fallback'
        }
        else {
            throw
        }
    }
    finally {
        Write-Output 'release simulated resources'
    }
}
~~~

Kết quả:

~~~text
use documented fallback
release simulated resources
~~~

Trong hệ thống thật, không nên phân loại lỗi chỉ bằng việc chứa một chuỗi như `'timeout'` trong `$_.Exception.Message`. Dùng **loại exception, mã lỗi có cấu trúc hoặc contract của API**, và chỉ fallback với những tình huống được phép.

### 15.5. `finally` không phải rollback tự động

`finally` thích hợp để đóng connection hoặc giải phóng tài nguyên mà đoạn mã đang sở hữu. Nó không tự hoàn tác giao dịch đã ghi ra hệ thống khác. Bản thân cleanup trong `finally` cũng có thể phát sinh lỗi; nếu nó ghi đè/chặn ngoại lệ ban đầu, việc chẩn đoán trở nên khó. Thiết kế nên ghi nhận cả **lỗi chính** và **lỗi cleanup** theo mức độ phù hợp.

### 15.6. `return` và `exit` trong PowerShell

Trong function PowerShell, `return` chủ yếu **trả kết quả và thoát function**:

~~~powershell
function Get-SampleDecision {
    param([bool]$Approved)

    if (-not $Approved) {
        return 'Rejected'
    }

    return 'Approved'
}

Get-SampleDecision -Approved:$false
~~~

Kết quả:

~~~text
Rejected
~~~

Không suy ra function PowerShell trả chuỗi `Rejected` thì process exit status cũng là một mã lỗi cụ thể. Khi cần CI nhận thất bại, phải có **đường truyền lỗi hoặc exit code** rõ ở ranh giới script/process, tùy cơ chế gọi.

**An toàn khi thực hành:** Không dán `exit 2` tùy tiện vào phiên PowerShell tương tác. Hãy đặt nó trong file script mẫu hoặc process PowerShell con khi thực sự cần quan sát exit code.

## 16. PowerShell: retry có giới hạn và kiểm tra kết quả cuối

Ví dụ PowerShell dưới đây **không truy cập mạng**; mỗi attempt nhỏ hơn 3 giả lập lỗi, attempt thứ ba thành công.

~~~powershell
& {
    function Invoke-SimulatedStep {
        param([int]$Attempt)

        if ($Attempt -lt 3) {
            throw "temporary problem at attempt $Attempt"
        }

        return 'ok'
    }

    $maximum = 3
    $success = $false

    for ($attempt = 1; $attempt -le $maximum; $attempt++) {
        try {
            $value = Invoke-SimulatedStep -Attempt $attempt
            Write-Output ('attempt {0}: success ({1})' -f $attempt, $value)
            $success = $true
            break
        }
        catch {
            Write-Output ('attempt {0}: failed' -f $attempt)

            if ($attempt -eq $maximum) {
                Write-Output 'retry budget exhausted'
                throw
            }
        }
    }

    if ($success) {
        Write-Output 'workflow may continue'
    }
}
~~~

Kết quả:

~~~text
attempt 1: failed
attempt 2: failed
attempt 3: success (ok)
workflow may continue
~~~

**Giải thích:**

- `throw` đưa lỗi giả vào `catch`.
- `$maximum` giới hạn số lần gọi.
- `break` kết thúc vòng khi thành công.
- Khi hết lượt, `throw` trong `catch` ném lại lỗi, không cho luồng tiếp tục như thể thành công.
- Format string với `-f` tránh nhầm nội suy biến khi xuất câu có dấu `:` sau tên biến.
- Trong tác vụ thật, retry cần phân loại lỗi **có thể thử lại**, kiểm tra idempotency và bổ sung thời gian chờ có giới hạn. Không retry mọi lỗi PowerShell chỉ vì nó đi vào `catch`.

### 16.1. Native program nonzero không mặc định được retry qua `catch`

Nếu lệnh đích là executable native, đừng dựa vào `catch` một cách mù quáng. Một mẫu kiểm tra tường minh:

~~~powershell
# Chỉ là mã mẫu; $program phải trỏ đến executable có thật.
# & $program --check
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     throw "Native command failed with code $code"
# }
~~~

Trong PowerShell 7.x, các thiết lập xử lý native stderr/nonzero có thể thay đổi giữa bản phát hành. Mẫu kiểm tra `$LASTEXITCODE` ngay sau lệnh vẫn giúp người đọc nhìn thấy **quyết định rõ ràng**.

### 16.2. Không nuốt exception khi vượt số lượt

~~~powershell
# Sai về mặt hợp đồng nếu bước bắt buộc không thành công:
# try { Invoke-RequiredOperation } catch { Write-Output 'ignored' }
# Write-Output 'workflow succeeded'
~~~

Nếu bước bắt buộc hết lượt retry, script phải **để lỗi được báo ra ngoài**, hoặc chuyển thành một kết quả lỗi có cấu trúc mà caller/CI hiểu. `catch` không phải lệnh “bảo đảm mọi việc thành công”; nó chỉ là nơi bạn **ra quyết định** sau khi có lỗi.

## 17. Lab POSIX sh/Bash: tiếp tục, fallback, retry và dừng

**Mục tiêu:** tạo một CLI mô phỏng trong thư mục riêng, gọi nó bằng nhiều tình huống và quan sát mã thoát từ **shell cha**. Lab không truy cập mạng, không động tới cấu hình hệ thống, không xóa file thật và không thực hiện thao tác nghiệp vụ có tác dụng phụ.

**Chuẩn bị:** mở POSIX sh hoặc Bash tại một thư mục bạn có quyền ghi và kiểm tra **chưa có** thư mục `exit-policy-lab`. Nếu đã có, đổi workspace; không dùng `rm -rf` để “dọn nhanh”.

### 17.1. Tạo và chạy script mô phỏng

~~~sh
(
    if [ -e './exit-policy-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './exit-policy-lab' || exit 1
    cd './exit-policy-lab' || exit 1

    cat > './decision.sh' <<'SCRIPT'
#!/bin/sh
# Training script: no network access or real file operations.

usage() {
    printf 'Usage: %s ok|fallback|retry|fatal\n' "$0" >&2
}

if [ "$#" -ne 1 ]; then
    usage
    exit 2
fi

mode=$1

case $mode in
    ok)
        printf '%s\n' 'primary: success'
        exit 0
        ;;
    fallback)
        # Simulate the primary source being temporarily absent.
        printf '%s\n' 'primary: unavailable'
        printf '%s\n' 'fallback: approved default'
        exit 0
        ;;
    retry)
        attempt=1
        maximum=3

        while [ "$attempt" -le "$maximum" ]; do
            if [ "$attempt" -ge 3 ]; then
                printf 'attempt %s: success\n' "$attempt"
                exit 0
            fi

            printf 'attempt %s: transient failure\n' "$attempt"
            attempt=$((attempt + 1))
        done

        printf '%s\n' 'ERROR: attempts exhausted' >&2
        exit 7
        ;;
    fatal)
        printf '%s\n' 'ERROR: invalid required configuration' >&2
        exit 2
        ;;
    *)
        usage
        exit 2
        ;;
esac
SCRIPT

    printf '%s\n' '--- success ---'
    sh './decision.sh' ok
    printf 'exit=%s\n' "$?"

    printf '%s\n' '--- approved fallback ---'
    sh './decision.sh' fallback
    printf 'exit=%s\n' "$?"

    printf '%s\n' '--- bounded retry ---'
    sh './decision.sh' retry
    printf 'exit=%s\n' "$?"

    printf '%s\n' '--- fatal error ---'
    sh './decision.sh' fatal
    printf 'exit=%s\n' "$?"
)
~~~

### 17.2. Kết quả dự kiến

~~~text
--- success ---
primary: success
exit=0
--- approved fallback ---
primary: unavailable
fallback: approved default
exit=0
--- bounded retry ---
attempt 1: transient failure
attempt 2: transient failure
attempt 3: success
exit=0
--- fatal error ---
ERROR: invalid required configuration
exit=2
~~~

Lưu ý: thông báo lỗi trong tình huống `fatal` được ghi ra **stderr**, còn nhãn và mã thoát được in ra **stdout**. Nếu hệ thống gộp hoặc redirect hai luồng khác nhau, thứ tự hiển thị có thể khác; nhưng **các giá trị status** vẫn như trên.

### 17.3. Vì sao các kết quả trên hợp lý?

1. `ok`: bước bắt buộc thành công, nên tiếp tục và trả `0`.
2. `fallback`: nguồn chính không sẵn sàng nhưng có **chính sách dự phòng minh họa đã được cho phép**, nên vẫn trả `0` sau khi dùng mặc định.
3. `retry`: hai lượt đầu thất bại tạm thời, lượt cuối thành công trong giới hạn `3`, nên trả `0`.
4. `fatal`: cấu hình bắt buộc sai, không có cơ chế tự phục hồi, nên dừng và trả `2`.
5. Mã `exit` hiển thị sau mỗi lần chạy là **status của process shell con** `sh ./decision.sh`; terminal cha vẫn tiếp tục vì đã tránh dán `exit` vào top-level của shell tương tác.

### 17.4. Bài tập điều chỉnh có lời giải

1. **Đổi `maximum=3` thành `2`.** Khi nào script dừng? Hai lượt đều thất bại, in thông báo hết lượt và trả `7`.
2. **Đổi nhánh `fatal` thành `exit 0`.** Điều gì nguy hiểm? Caller/CI có thể ghi nhận thành công dù không có cấu hình hợp lệ.
3. **Thay `sh ./decision.sh fatal` bằng `sh ./decision.sh fatal || true`.** Status của toàn biểu thức sẽ là bao nhiêu? Thường là `0` do `true`; lỗi đã bị che.
4. **Dùng `if sh ./decision.sh fatal; then ... else rc=$?; fi`.** Bạn có lấy lại được mã `2` không? Có, khi lưu `$?` trước lệnh khác.
5. **Thử thêm mode mới không có trong `case`.** Parser làm gì? In usage qua stderr và trả `2`.

Lab cố ý làm retry **không có tác dụng phụ**. Đừng thay bằng thao tác ghi đè/xóa hoặc gọi API có thể tạo tài nguyên thật trước khi kiểm tra idempotency và quyền thao tác.

## 18. Lab PowerShell: ba quyết định và `finally`

**Mục tiêu:** quan sát nhánh thành công, lỗi có fallback và lỗi phải dừng trong PowerShell, với cleanup luôn được thử thực hiện. Không tạo file hay tiến trình mới.

### 18.1. Chạy script block mô phỏng

~~~powershell
& {
    foreach ($scenario in @('success', 'recoverable', 'fatal')) {
        try {
            if ($scenario -eq 'success') {
                Write-Output 'success: continue'
            }
            elseif ($scenario -eq 'recoverable') {
                throw [System.IO.IOException]::new('simulated temporary failure')
            }
            else {
                throw [System.ArgumentException]::new('simulated invalid input')
            }
        }
        catch [System.IO.IOException] {
            Write-Output 'recoverable: use approved fallback'
        }
        catch {
            Write-Output 'fatal: stop this operation'
        }
        finally {
            Write-Output ('{0}: cleanup' -f $scenario)
        }
    }
}
~~~

### 18.2. Kết quả dự kiến

~~~text
success: continue
success: cleanup
recoverable: use approved fallback
recoverable: cleanup
fatal: stop this operation
fatal: cleanup
~~~

**Diễn giải:** Đây là bài tập **mô phỏng quyết định**, không phải một script báo lỗi cuối cho CI. Ở nhánh `fatal`, `catch` đã xử lý exception bằng cách in thông báo rồi **không ném lại**; do vậy script block có thể hoàn tất thành công. Nếu `fatal` thật sự là lỗi bắt buộc, cần **`throw` lại hoặc đặt exit code nonzero ở ranh giới script/process** sau cleanup, thay vì chỉ in `fatal`.

### 18.3. Biến bài tập thành quy trình có status thật

Trong môi trường production, có thể tách **kết quả xử lý** khỏi phần hiển thị:

~~~powershell
function Invoke-SampleWorkflow {
    param([ValidateSet('ok', 'fail')][string]$Mode)

    try {
        if ($Mode -eq 'fail') {
            throw 'required work failed'
        }

        return 'completed'
    }
    catch {
        throw
    }
    finally {
        # Real cleanup would be called here.
        Write-Verbose 'cleanup has been considered'
    }
}

try {
    Invoke-SampleWorkflow -Mode ok
}
catch {
    Write-Warning 'The required workflow failed'
}
~~~

Kết quả của lời gọi ở ví dụ là `completed`. Nếu đổi `-Mode ok` thành `-Mode fail`, function ném lỗi và caller rẽ sang `catch`. Trong script CI thực tế, caller phải quyết định tiếp tục hay kết thúc với trạng thái lỗi, không để một lời nhắc cảnh báo làm thay đổi hợp đồng thành công.

### 18.4. Bài tập suy luận

1. Thay `catch [System.IO.IOException]` bằng một `catch` chung. Bạn còn phân biệt loại lỗi nào được phép fallback không? Không, nếu không tự kiểm tra exception.
2. Thêm `throw` vào cuối nhánh fatal. `finally` có còn được thử chạy không? Có, theo ngữ nghĩa `try/catch/finally` thông thường.
3. Nếu một cmdlet chỉ phát non-terminating error, nó có tự đi vào `catch` không? Không; xem `-ErrorAction Stop` và contract của cmdlet.
4. Nếu gọi executable native trả mã `5`, có nên mặc định `catch` bắt được trên mọi PowerShell không? Không; kiểm tra `$LASTEXITCODE` theo phiên bản/cấu hình.
5. Nếu cleanup trong `finally` cũng lỗi, bạn cần bảo toàn gì? **Lỗi chính** và thông tin **lỗi cleanup**, cùng quyết định trạng thái cuối có tài liệu.

## 19. Những lỗi thường gặp khi quyết định tiếp tục hoặc dừng

### 19.1. “Lệnh lỗi nhưng script vẫn chạy tiếp”

**Nguyên nhân:** Shell không tự dừng mọi bước khi nonzero; `set -e` có ngoại lệ, hoặc script không kiểm tra `$?`. **Cách sửa:** Kiểm tra trạng thái của **bước bắt buộc** bằng `if command; then ... else ... fi` và trả nonzero khi không có phương án hợp lệ.

### 19.2. “`set -e` đang bật nhưng nhánh điều kiện vẫn cho chạy”

**Nguyên nhân:** Lệnh nằm trong ngữ cảnh kiểm tra của `if`, `while`, `&&` hoặc `||`. **Cách sửa:** Xác định đây là điều kiện bình thường hay một thất bại cần xử lý, và viết nhánh tường minh thay vì trông chờ `errexit`.

### 19.3. “Lấy `$?` thấy 0 dù lệnh trước đó vừa lỗi”

**Nguyên nhân:** Đã chạy thêm `printf`, `echo` hoặc một lệnh khác trước khi kiểm tra; hoặc dùng `!` khiến status bị đảo. **Cách sửa:** Chụp `rc=$?` ngay sau lệnh cần kiểm tra, hoặc dùng `else rc=$?`.

### 19.4. “`A && B || C` gọi nhánh C dù A thành công”

**Nguyên nhân:** B thất bại. `&&` và `||` có cơ chế short-circuit, không phải cấu trúc if/else cân xứng. **Cách sửa:** Dùng `if A; then B; else C; fi` và xử lý lỗi của B riêng.

### 19.5. “Pipeline báo thành công dù nguồn dữ liệu lỗi”

**Nguyên nhân:** POSIX pipeline thường trả trạng thái của lệnh cuối. **Cách sửa:** Bash có `pipefail` và `PIPESTATUS`, hoặc chia bước trong POSIX script và kiểm tra từng lệnh.

### 19.6. “Script gọi `grep` không thấy dòng nên CI bị fail”

**Nguyên nhân:** Status `1` của `grep` thường nghĩa “không khớp”, không phải lỗi đọc file. **Cách sửa:** Nếu không khớp là điều kiện hợp lệ, phân biệt `0` / `1` / lỗi khác và chọn nhánh đúng. Nếu dữ liệu **bắt buộc** phải khớp, việc fail có thể hoàn toàn đúng.

### 19.7. “Bọc lệnh bằng `|| true` nên CI luôn xanh”

**Nguyên nhân:** Bỏ qua mọi lỗi và biến kết quả cuối thành `0`. **Cách sửa:** Chỉ bỏ qua lỗi được định nghĩa rõ; mọi lỗi không dự kiến phải được báo và khiến bước bắt buộc thất bại.

### 19.8. “Retry không bao giờ kết thúc”

**Nguyên nhân:** Thiếu giới hạn attempt, thiếu timeout, không tăng bộ đếm hoặc retry mọi lỗi. **Cách sửa:** Có số lượt tối đa, nhịp đợi có giới hạn, kiểm tra lỗi có thể retry và dừng nonzero khi hết lượt.

### 19.9. “Retry tạo trùng dữ liệu”

**Nguyên nhân:** Thao tác có tác dụng phụ không idempotent, ví dụ gửi lệnh tạo mới hai lần sau lỗi timeout không rõ trạng thái. **Cách sửa:** Thiết kế idempotency key/checkpoint hoặc tìm hiểu trạng thái thực trước khi gửi lại; khi không xác minh được, dừng để xử lý có kiểm soát.

### 19.10. “Cleanup chạy rồi nhưng script mất mã lỗi chính”

**Nguyên nhân:** Một lệnh cleanup hoặc log đã ghi đè `$?`, hoặc PowerShell `finally` ném lỗi mới. **Cách sửa:** Lưu lỗi chính, xử lý cleanup trong nhánh riêng, bảo toàn cả hai thông tin và đặt trạng thái cuối theo chính sách. Đừng báo thành công chỉ vì cleanup thành công.

### 19.11. “PowerShell có lỗi đỏ nhưng `catch` không chạy”

**Nguyên nhân:** Cmdlet phát **non-terminating error**. **Cách sửa:** Dùng `-ErrorAction Stop` ở thao tác cần bắt, hoặc phân tích `$?` / error record theo mô hình phù hợp.

### 19.12. “`$LASTEXITCODE` vẫn là mã lỗi cũ”

**Nguyên nhân:** Cmdlet PowerShell mới chạy không nhất thiết cập nhật `$LASTEXITCODE`. **Cách sửa:** Chỉ dùng mã đó **ngay sau lời gọi native** thích hợp; với cmdlet, dùng error handling của cmdlet.

### 19.13. “`catch` chỉ in cảnh báo và CI vẫn thành công”

**Nguyên nhân:** Exception đã bị bắt và **nuốt**; không có throw lại hoặc đường ra trạng thái lỗi. **Cách sửa:** Nếu đây là lỗi bắt buộc, ném lại hoặc chuyển thành kết quả lỗi tường minh mà caller kiểm tra rồi exit nonzero.

### 19.14. “Không nhìn thấy stderr nên tưởng không có lỗi”

**Nguyên nhân:** stderr bị chuyển hướng sang file khác, ẩn bằng `2>/dev/null` hoặc `SilentlyContinue`; đồng thời status không được kiểm tra. **Cách sửa:** Giữ luồng chẩn đoán phù hợp, kiểm tra status và không làm lộ thông tin nhạy cảm khi ghi log.

### 19.15. “File đã thay đổi một phần dù script trả lỗi”

**Nguyên nhân:** Một số thao tác trước đó đã có tác dụng phụ, mã thoát chỉ báo trạng thái cuối chứ không tự rollback. **Cách sửa:** Sử dụng staging, kiểm tra postcondition, cơ chế transactional/compensation phù hợp và đặt trạng thái rõ cho lần chạy tiếp theo.

### 19.16. “Script con báo lỗi nhưng caller vẫn thành công”

**Nguyên nhân:** Caller chạy thêm một command thành công sau khi script con trả nonzero hoặc bỏ qua status. **Cách sửa:** Kiểm tra ngay mã của process con, ánh xạ phù hợp và không chuyển lỗi bắt buộc thành `0`.

## 20. Câu hỏi tự kiểm tra

1. Trong POSIX sh/Bash, `0` thường mang nghĩa gì? Mọi status khác `0` có cùng ý nghĩa không?
2. Tại sao chỉ thấy stderr rỗng chưa thể kết luận lệnh thành công?
3. Phân biệt stdout, stderr và exit status trong một pipeline.
4. Vì sao `grep` trả `1` có thể là kết quả bình thường?
5. Khi nào nên dùng `if command; then ... else ... fi` thay cho cách kiểm tra output?
6. Điều gì xảy ra nếu bạn chạy `false; printf x; echo "$?"`?
7. Vì sao `if ! false; then printf '%s\n' "$?"; fi` không in mã lỗi gốc của `false`?
8. Vì sao `A && B || C` không luôn tương đương `if A; then B; else C; fi`?
9. Khi nào `exit 2` là hợp lý và tại sao không có một bảng mã lỗi bắt buộc cho mọi CLI?
10. `return N` trong function POSIX khác `exit N` như thế nào?
11. `set -e` có bảo đảm mọi lệnh nonzero khiến script thoát ngay không? Nêu ngoại lệ.
12. `set -u` bảo vệ nhóm lỗi nào và không xử lý được nhóm lỗi nào?
13. Trong POSIX, `false | true` có status thường là bao nhiêu?
14. Bash `pipefail` và `PIPESTATUS` khác nhau ra sao?
15. Nếu không dùng được Bash `pipefail`, làm sao kiểm tra lỗi của bước đầu pipeline quan trọng trong POSIX sh?
16. Retry nên có những giới hạn/điều kiện nào để tránh treo job hoặc lặp tác dụng phụ?
17. Khác biệt giữa retry, fallback, cleanup, rollback và compensation?
18. Vì sao một tác vụ ghi file có thể trả lỗi nhưng vẫn để lại file dở dang?
19. Trong PowerShell, `$?` và `$LASTEXITCODE` khác nhau ra sao?
20. Tại sao một cmdlet phát lỗi đỏ mà PowerShell `catch` vẫn có thể không chạy?
21. Khi nào dùng `-ErrorAction Stop`?
22. PowerShell `throw` khác `Write-Warning` trong điều khiển luồng thế nào?
23. Nếu PowerShell `catch` chỉ in “fatal” rồi không ném lỗi lại, caller có chắc thấy status thất bại không?
24. `finally` có bảo đảm rollback mọi tác dụng phụ của chương trình không?
25. Khi nào không nên tự retry một API tạo tài nguyên mới sau timeout?

### 20.1. Đáp án gợi ý

1. `0` thường là thành công theo contract. Nonzero có nhiều nghĩa tùy công cụ; cần xem tài liệu chương trình.
2. Lệnh có thể thất bại không in stderr, hoặc stderr đã chuyển hướng; phải kiểm tra status.
3. Stdout là dữ liệu thường, stderr là chẩn đoán/lỗi, status là tín hiệu trạng thái; pipe mặc định chỉ chuyển stdout sang stdin của bước sau.
4. Với `grep`, `1` thường nghĩa “không có dòng khớp”, là một điều kiện có thể hợp lệ.
5. Khi cần đưa ra quyết định từ trạng thái thành công/thất bại; `if` kiểm tra status trực tiếp.
6. `$?` ở `echo` phản ánh `printf` thành công gần nhất, thường là `0`, không còn là mã của `false`.
7. `!` đã đảo trạng thái thành công, nên mã của toàn điều kiện là `0`.
8. Nếu A thành công nhưng B thất bại, C vẫn chạy; đó là chuỗi short-circuit chứ không phải if/else tương đương.
9. Hợp lý khi CLI đã chọn `2` làm usage error. Không có quy định mọi CLI và mọi hệ dùng `2` giống nhau.
10. `return` thoát function và trả status cho caller; `exit` kết thúc shell/script hiện tại.
11. Không. Trong điều kiện `if`, `while`, danh sách `&&/||` và pipeline có ngoại lệ theo ngữ cảnh.
12. Nó giúp phát hiện phép mở rộng tham số chưa đặt; không giải quyết lỗi ứng dụng, retry, schema hoặc tính hợp lệ nghiệp vụ.
13. Thường `0`, vì lệnh cuối `true` thành công.
14. `pipefail` đổi cách tính trạng thái chung pipeline; `PIPESTATUS` của Bash cho từng trạng thái thành phần vừa chạy.
15. Tách các bước thành command được kiểm tra status riêng, cùng file/nguồn trung gian được quản lý an toàn.
16. Phải có số lần tối đa, timeout/backoff phù hợp, phân loại lỗi tạm thời, idempotency và status thất bại cuối.
17. Retry thử lại; fallback dùng cách khác; cleanup dọn tài nguyên; rollback khôi phục trạng thái giao dịch; compensation bù trừ tác dụng phụ.
18. Mã thoát không tự hoàn tác những ghi chép trước đó; cần staging, validation và cơ chế thay thế/rollback phù hợp.
19. `$?` là Boolean kết quả gần nhất theo PowerShell; `$LASTEXITCODE` lưu mã số của lời gọi native/script phù hợp và có thể còn giá trị cũ.
20. Vì nhiều cmdlet phát non-terminating error không làm ngắt luồng để đi vào `catch`.
21. Khi một cmdlet hỗ trợ common parameter và cần biến lỗi trong lời gọi thành terminating để `catch` xử lý.
22. `throw` tạo terminating error; `Write-Warning` chỉ báo cảnh báo, không mặc định kết thúc script.
23. Không. Nếu lỗi đã bị nuốt và không có status/error propagation rõ, script có thể được coi thành công.
24. Không. `finally` là nơi thực hiện cleanup, không tự có transactional rollback.
25. Khi không có idempotency key hoặc không xác minh được thao tác trước đã tạo tài nguyên chưa; retry có thể tạo trùng.

## 21. Checklist trước khi đưa xử lý lỗi vào script thật

| Câu hỏi | Quy tắc nên áp dụng |
|---|---|
| **Bước nào bắt buộc?** | Đánh dấu rõ bước có thể bỏ qua và bước bắt buộc phải thành công. |
| **Mã lỗi đích nghĩa là gì?** | Đọc contract/tài liệu của chương trình; không suy mọi nonzero giống nhau. |
| **Đọc status đúng thời điểm?** | POSIX/Bash: `$?` ngay sau lệnh. PowerShell native: `$LASTEXITCODE` ngay sau lời gọi. |
| **Có nhầm status với stdout/stderr?** | Không đoán thành công bằng việc không thấy lỗi trên terminal. |
| **Nhánh tiếp tục có hợp lệ?** | Chỉ tiếp tục khi tiền điều kiện/postcondition vẫn đúng, kể cả fallback. |
| **Có dùng `A && B || C`?** | Nếu logic không thật sự short-circuit, thay bằng `if/else` tường minh. |
| **Có bật `set -e`?** | Hiểu ngoại lệ; kiểm tra riêng mọi bước quan trọng. |
| **Có pipeline nhiều bước?** | Kiểm tra trạng thái từng bước; Bash có `pipefail`, POSIX cần chiến lược portable. |
| **Có retry?** | Chỉ retry lỗi tạm thời, có giới hạn lượt/thời gian và kiểm tra idempotency. |
| **Có fallback?** | Dự phòng phải được nghiệp vụ cho phép, không tự thay bằng dữ liệu cũ. |
| **Có ghi file hoặc tài nguyên thật?** | Dùng staging và kiểm tra trước khi công bố, không ghi đè đầu vào. |
| **Có cleanup/rollback?** | Phân biệt cleanup với rollback, bảo toàn thông tin lỗi chính và lỗi cleanup. |
| **Có nguy cơ leak secret?** | Không log token/tham số nhạy cảm; dùng mã lỗi/tên bước đã chuẩn hóa. |
| **PowerShell bắt lỗi cmdlet?** | Dùng `-ErrorAction Stop` nơi phù hợp, không coi warning là terminating error. |
| **PowerShell gọi native?** | Kiểm tra mã native theo phiên bản/cấu hình; không trông chờ mọi nonzero tự thành exception. |
| **Caller/CI có hiểu thất bại cuối?** | Khi bước bắt buộc thất bại, propagate exception hoặc trả exit code nonzero được tài liệu hóa. |
| **Đã thử nhiều tình huống?** | Kiểm tra success, no-match, thiếu tham số, lỗi không thể phục hồi, retry hết lượt, cleanup lỗi và hủy job. |

## 22. Tổng kết

Một kịch bản điều khiển lỗi tốt không chỉ có lệnh `exit`, mà có **chính sách trạng thái**: thành công thì **chạy tiếp**, kết quả hợp lệ nhưng không khớp thì **đi nhánh riêng**, lỗi có thể phục hồi thì **thử lại hoặc dùng fallback được phép**, lỗi không thể phục hồi thì **dọn tài nguyên, báo rõ và dừng với mã khác 0**.

Với POSIX sh/Bash, nền tảng là `if`, `$?`, `return`, `exit`, `&&/||`, trạng thái pipeline và `trap`. `set -e` hay Bash `pipefail` chỉ là công cụ hỗ trợ, không thay được điều kiện rõ ràng. Với PowerShell, phải phân biệt `$?`, `$LASTEXITCODE`, non-terminating error, `try/catch/finally` và mã thoát native.

**Ghi nhớ cuối bài:** Trước khi chọn “tiếp tục, dừng hay phục hồi”, luôn trả lời ba câu hỏi: **Lỗi này nghĩa gì? Tiếp tục/thử lại có an toàn không? Caller có nhận được kết quả cuối trung thực không?** Khi ba câu này được giải thích và kiểm chứng, script của bạn sẽ dễ vận hành, dễ chẩn đoán và đáng tin hơn trong tự động hóa Bash/PowerShell.
