# Kiểm thử biến thiếu, biến rỗng và cấu hình không hợp lệ

Một script chạy được trên laptop vì biến `APP_PORT` đã được khai báo trong profile. Khi chạy qua cron hoặc CI, biến này không tồn tại và script dùng một giá trị mặc định không phù hợp. Ở môi trường khác, biến `API_TOKEN` có mặt nhưng là chuỗi rỗng; chương trình chỉ kiểm tra “biến đã được khai báo” nên đi tiếp và gặp lỗi xác thực khó hiểu. Một lần triển khai nữa, `WORKERS=08` làm phép toán số trong Bash thất bại do quy tắc cơ số tám. Đây không phải ba lỗi độc lập: chúng xuất phát từ việc **không định nghĩa và kiểm thử hợp đồng cấu hình tại ranh giới khởi chạy**.

Biến môi trường là đầu vào của tiến trình. Shell, scheduler, container runtime, PowerShell, CMD và ứng dụng đều có thể cung cấp hoặc thay giá trị này. Vì vậy một test cấu hình tốt phải phân biệt **không tồn tại**, **có nhưng rỗng**, **chỉ có khoảng trắng**, **có nhưng sai kiểu**, **ngoài phạm vi cho phép**, **mâu thuẫn với biến khác** và **hợp lệ**; đồng thời quan sát được lỗi qua exit code và stderr mà không làm lộ bí mật.

Bài thuộc chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, viết script, quản lý tiến trình và tự động hóa an toàn; so sánh Bash/POSIX shell với PowerShell/CMD. Nội dung đi từ hợp đồng cấu hình, cách đọc biến trong từng shell đến xây bảng ca kiểm thử, test process cô lập, phát hiện lỗi sớm, mô phỏng CI/SSH/container và bảo vệ secrets.

> **An toàn:** ví dụ dùng giá trị giả (`demo-only`, `example.invalid`), không yêu cầu token thật. Không in toàn bộ environment, không sửa PATH/User/Machine environment, registry hoặc profile, không chạy test vào dịch vụ sản xuất. Những phần có lệnh tạo tệp chỉ dành cho workspace thử được bạn sở hữu; trong bài này không cần tạo kết nối mạng hay truy cập secrets.

## 1. Tại sao `unset` và `empty` phải được coi là hai ca riêng?

Với một biến có tên `APP_PORT`, xem bảng:

| Trạng thái | Biểu diễn ví dụ | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| **Không tồn tại (unset/missing)** | Process không có key `APP_PORT`. | Có được dùng mặc định không, hay phải báo thiếu? |
| **Có nhưng rỗng (present-empty)** | Key `APP_PORT` có value `""`. | Người triển khai cố tình vô hiệu hóa hay gõ nhầm? |
| **Chỉ khoảng trắng (blank)** | `"   "` hoặc chỉ tab. | Có trim không, hay phải báo sai định dạng? |
| **Có giá trị sai kiểu** | `"eight"` cho số cổng. | Phát hiện trước khi mở socket như thế nào? |
| **Có giá trị ngoài miền** | `"70000"` cho TCP port. | Phải từ chối ở tầng cấu hình nào? |
| **Giá trị mơ hồ** | `"08"`, `"true "`, `"yes"` | Có chuẩn hóa hay yêu cầu exact syntax? |
| **Giá trị hợp lệ** | `"8080"` | Kiểm thử cả cách sử dụng thật, không chỉ parse. |
| **Mâu thuẫn** | `USE_TLS=true` nhưng không có cert path. | Kiểm tra quan hệ giữa các trường ra sao? |

Đối với nhiều cấu hình, **missing cho phép dùng default, empty lại cần báo lỗi**. Nhưng đây là một **quyết định thiết kế**, không phải quy tắc bắt buộc cho mọi biến. Ví dụ một biến tùy chọn `HTTP_PROXY` có thể dùng chuỗi rỗng để chủ động tắt proxy; một biến `API_TOKEN` rỗng lại phải bị từ chối.

### 1.1. “Có key” không đồng nghĩa “dùng được”

Hệ thống có thể cung cấp `API_TOKEN=` nhưng đó không phải token hợp lệ. `APP_PORT=0` có thể hợp lệ nếu ứng dụng yêu cầu cổng động, song không hợp lệ nếu ứng dụng bắt buộc cổng cố định trong khoảng 1–65535.

**Test phải xuất phát từ hợp đồng riêng từng biến**, không cố dùng chung một điều kiện `if value` cho mọi cấu hình.

## 2. Tách kiểm thử từ lúc đọc cấu hình đến lúc thực thi

```mermaid
flowchart TD
    A["Launcher / CI / scheduler / container"] --> B["Process environment + CLI args + config files"]
    B --> C["Presence: key có tồn tại?"]
    C --> D["Required / optional / default policy"]
    D --> E["Parse type, normalize theo quy tắc"]
    E --> F["Kiểm tra miền, đường dẫn, ràng buộc liên trường"]
    F --> G["Tạo cấu hình đã xác thực, bất biến nếu có thể"]
    G --> H["Ứng dụng gọi native tools, I/O, network"]
    I["Test matrix + exit code + stderr"] --> C
    I --> F
```

Các tầng cần tách:

1. **Nguồn**: environment, file, command line, secret store, default.
2. **Precedence**: nguồn nào thắng nếu nhiều nguồn cùng cung cấp một key.
3. **Presence**: có key hay không.
4. **Syntax**: string có đúng dạng dự kiến (số, boolean, enum, URL…)?
5. **Semantics**: giá trị có trong phạm vi và phù hợp các biến khác?
6. **Validation effect**: lỗi có được báo trước khi thực hiện side effects?
7. **Runtime outcome**: exit code, stdout/stderr, artifact, resource lifecycle.

Một test chỉ so sánh string không thay thế test chạy ứng dụng với cấu hình thật trong sandbox. Ngược lại, một end-to-end test không chỉ rõ nguyên nhân nếu không có test đơn vị cho parser cấu hình.

## 3. Viết “hợp đồng” trước khi viết lệnh `if`

Ví dụ một job giả có các biến:

| Biến | Yêu cầu | Chính sách missing | Chính sách empty/blank | Kiểu và miền |
| --- | --- | --- | --- | --- |
| `APP_PORT` | Bắt buộc | Lỗi `missing`. | Lỗi `invalid`. | Số thập phân ASCII từ 1 đến 65535; không nhận số 0 đầu. |
| `APP_TOKEN` | Bắt buộc | Lỗi `missing`. | Lỗi `invalid`. | Chuỗi có ít nhất một ký tự không phải whitespace; không log value. |
| `APP_MODE` | Tùy chọn | Mặc định `dev`. | Mặc định `dev` theo **thiết kế này**. | Một trong `dev`, `test`, `prod`. |
| `APP_DEBUG` | Tùy chọn | Mặc định `false`. | **Lỗi**, không đồng nhất với missing. | Chỉ `true` hoặc `false`, lowercase. |
| `TLS_CERT` | Có điều kiện | Hợp lệ khi không dùng TLS. | Lỗi nếu TLS bật. | Path đến file thuộc nguồn tin cậy. |
| `USE_TLS` | Tùy chọn | Mặc định `false`. | Lỗi. | `true`/`false`. |

Những chính sách khác cũng hợp lệ nếu được định nghĩa nhất quán. Ví dụ một hệ API có thể chấp nhận `"TRUE"` sau chuẩn hóa case; khi đó test phải bao phủ `"TRUE"` thành công. Không vừa viết spec “chỉ lowercase” vừa để implementation âm thầm nhận `"TRUE"`.

### 3.1. Schema nên mô tả nhiều hơn kiểu dữ liệu

Đối với mỗi biến, ghi rõ:

- Tên chuẩn, nguồn và ai có quyền đặt.
- Bắt buộc hay tùy chọn.
- Phân biệt unset/empty/whitespace ra sao.
- Giá trị mặc định: áp dụng **khi nào**, không chỉ là bao nhiêu.
- Parse, normalize và validate theo locale nào.
- Phạm vi, ràng buộc với biến khác.
- Xử lý lỗi, exit code và message không lộ dữ liệu.
- Có được reload trong phiên hay chỉ khi startup.
- Quy tắc override giữa CLI/config/env/secret provider.

**Test matrix là biểu diễn thực thi được của chính sách này.**

## 4. POSIX shell: kiểm tra biến có tồn tại bằng parameter expansion

Trong POSIX-compatible shell, có thể phân biệt unset và present-empty bằng các dạng expansion.

```sh
# Ví dụ chỉ dùng trong shell thử; không sửa environment ngoài phiên.
unset DEMO_VALUE
printf 'unset flag=%s\n' "${DEMO_VALUE+x}"
DEMO_VALUE=
printf 'empty flag=%s\n' "${DEMO_VALUE+x}"
```

Kết quả logic:

```text
Unset:       ${DEMO_VALUE+x} -> ""
Present:     ${DEMO_VALUE+x} -> "x"
```

Trong `${VAR+word}`, phần `word` được sử dụng nếu biến đã được **set**, kể cả rỗng. `word` chỉ là dữ liệu marker do test chọn.

### 4.1. Bảng bốn dạng expansion quan trọng

| Expansion | Biến unset | Biến set nhưng empty | Biến set nonempty |
| --- | --- | --- | --- |
| `${VAR-word}` | `word` | `""` | Value |
| `${VAR:-word}` | `word` | `word` | Value |
| `${VAR+word}` | `""` | `word` | `word` |
| `${VAR:+word}` | `""` | `""` | `word` |

Dấu `:` quyết định có coi **empty** giống **unset** khi áp dụng operation hay không. Đó là một khác biệt hợp đồng lớn, không phải chi tiết trang trí.

### 4.2. Một câu `if` dùng được trong POSIX shell

```sh
if [ "${APP_PORT+x}" != x ]; then
    printf '%s\n' 'APP_PORT is missing' >&2
elif [ -z "$APP_PORT" ]; then
    printf '%s\n' 'APP_PORT is present but empty' >&2
else
    printf '%s\n' 'APP_PORT has a value' >&2
fi
```

Sau nhánh đầu kiểm tra presence thành công, `"$APP_PORT"` có thể dùng mà không vô tình tham chiếu biến unset. Khi script có `set -u`, thứ tự kiểm tra này càng quan trọng.

## 5. Bash và POSIX `set -u`: hữu ích nhưng không phải validation

Trong Bash/POSIX shells phù hợp, `set -u` (`nounset`) có thể báo lỗi khi mở rộng biến chưa khai báo trong những ngữ cảnh nhất định.

```sh
set -u

# Không dùng khi VAR có thể unset:
# printf '%s\n' "$APP_PORT"

# Có thể đọc an toàn để phân loại:
printf 'value or empty=%s\n' "${APP_PORT-}"
printf 'present marker=%s\n' "${APP_PORT+x}"
```

`set -u` chỉ giúp phát hiện **một số truy cập đến biến unset**. Nó không kiểm tra:

- Biến có chuỗi rỗng.
- Chuỗi toàn whitespace.
- Giá trị số có hợp lệ.
- Boolean `"false"` so với `"true"`.
- Path có tồn tại/quyền phù hợp.
- Secret có bị lộ trong log.

### 5.1. `${VAR:?message}` có thể làm script dừng

Trong shell script không tương tác, expansion kiểu:

```sh
# KHÔNG chạy trên phiên đang mang dữ liệu quan trọng:
# : "${APP_PORT:?APP_PORT is required and must not be empty}"
```

có thể in diagnostics rồi khiến shell không tương tác thoát ngay nếu unset/empty. Đây là lựa chọn fail-fast hợp lệ trong **script entrypoint** được thiết kế như vậy; không nên đặt tùy tiện trong library file được `source` bởi shell khác.

### 5.2. `${VAR?message}` khác `${VAR:?message}`

- `${VAR?message}` báo lỗi khi biến **unset**.
- `${VAR:?message}` báo lỗi khi biến **unset hoặc empty**.

Các phép này không thay validation miền giá trị. Một `APP_PORT=abc` vẫn có thể vượt qua cả hai nếu chỉ kiểm tra nonempty.

## 6. Empty và whitespace là những trạng thái khác nhau

POSIX shell test:

```sh
value='   '
[ -z "$value" ] && printf '%s\n' empty || printf '%s\n' nonempty
```

Kết quả `nonempty`, vì `"   "` có độ dài lớn hơn 0.

### 6.1. Kiểm tra toàn whitespace theo policy

Trong POSIX `case`, có thể kiểm tra chuỗi chứa ít nhất một ký tự không phải lớp whitespace của locale hiện hành:

```sh
case "$value" in
    *[![:space:]]*)
        printf '%s\n' 'Contains non-whitespace'
        ;;
    *)
        printf '%s\n' 'Empty or only locale whitespace'
        ;;
esac
```

`[:space:]` phụ thuộc locale/implementation: **không mặc định** nó nhận diện mọi Unicode whitespace giống .NET. Nếu hệ cần định nghĩa chặt, chọn một policy explicit (ASCII spaces/tabs/newlines hoặc Unicode whitespace) và test đúng các code points.

### 6.2. Không trim mọi biến một cách mặc định

Đối với `APP_TOKEN`, một dấu cách có thể là ký tự **có ý nghĩa** trong một credential; với URL/path cũng vậy. Hệ thống có thể cần từ chối leading/trailing spaces chứ không được tự xóa chúng.

Trimming là **phép biến đổi dữ liệu**: phải nằm trong contract, không là một bước chữa lỗi phổ quát.

## 7. String boolean: `"false"` vẫn là chuỗi không rỗng

Một bẫy Bash:

```sh
APP_DEBUG=false

if [ -n "$APP_DEBUG" ]; then
    printf '%s\n' 'This branch runs: value is nonempty'
fi
```

`[ -n "$APP_DEBUG" ]` chỉ kiểm tra độ dài, không parse boolean. `"false"` là **giá trị nonempty**, không phải logic false của script.

Đúng hơn:

```sh
case "${APP_DEBUG-false}" in
    true)  debug_enabled=yes ;;
    false) debug_enabled=no ;;
    *) printf '%s\n' 'Invalid APP_DEBUG' >&2; exit 64 ;;
esac
```

Ở đây `${APP_DEBUG-false}` chỉ mặc định **khi unset**, nên `APP_DEBUG=` đi vào nhánh invalid. Exit code 64 chỉ là **quy ước của ứng dụng ví dụ** cho lỗi usage/config, không phải mã lỗi bắt buộc của mọi shell.

### 7.1. Có nên nhận `0`/`1`/`yes`/`no`?

Tùy hợp đồng. Nếu cho phép `"TRUE"`, `"1"` hoặc `"yes"`, hãy chuẩn hóa và test tất cả. Tránh để mỗi thành phần parse boolean theo một tập string khác nhau, nhất là khi liên quan bảo mật như `ALLOW_INSECURE=false`.

## 8. Kiểm tra số: validate chữ số trước khi tính toán

Shell environment cung cấp **strings**, không cung cấp integer có kiểu dữ liệu sẵn. Với `APP_PORT`, những input có thể gặp:

```text
8080
0
00080
-1
+8080
65536
1e3
 8080
"8080 "
giá trị rất dài
```

### 8.1. Vì sao `$(( APP_PORT ))` nguy hiểm khi input chưa validate?

Trong nhiều shell, arithmetic expansion có cú pháp riêng; ở Bash, số bắt đầu bằng `0` thường được hiểu theo cơ số tám trong context số học. `08` có thể gây lỗi thay vì cho giá trị tám.

Đầu vào không tin cậy cũng không nên được đưa thẳng vào một biểu thức arithmetic có thể thực hiện parsing phức tạp.

### 8.2. Quy trình an toàn hơn cho port

1. Phân biệt missing/empty.
2. Kiểm tra **chỉ chứa ASCII digits**.
3. Quy định leading zeros.
4. Giới hạn độ dài trước khi convert/comparison.
5. Kiểm tra miền 1–65535.
6. Sau đó mới dùng như một giá trị số/cổng.

Ví dụ `case`:

```sh
case "$APP_PORT" in
    '' | *[!0-9]* | 0*)
        printf '%s\n' 'APP_PORT must be decimal ASCII without leading zero' >&2
        exit 64
        ;;
esac

if [ "${#APP_PORT}" -gt 5 ]; then
    printf '%s\n' 'APP_PORT too long' >&2
    exit 64
fi

if [ "$APP_PORT" -gt 65535 ]; then
    printf '%s\n' 'APP_PORT out of range' >&2
    exit 64
fi
```

Vì đã loại zero/leading zero, các chữ không phải digit và chuỗi dài hơn năm, so sánh decimal trong miền nhỏ này tránh nhiều lỗi diễn giải dữ liệu.

### 8.3. “Port 0” có thể là hợp lệ ở hệ khác

Một số test server dùng port 0 để nhờ OS chọn cổng. Nhưng hợp đồng ví dụ ở đây **bác bỏ 0** vì job yêu cầu cổng đã định. Không copy miền giá trị này vào mọi ứng dụng mà không xem use case.

## 9. Enum và giá trị không hợp lệ

Với `APP_MODE`, hợp đồng giả định:

```text
dev
test
prod
```

Một POSIX shell validator:

```sh
mode=${APP_MODE:-dev}

case "$mode" in
    dev | test | prod)
        ;;
    *)
        printf '%s\n' 'APP_MODE must be dev, test, or prod' >&2
        exit 64
        ;;
esac
```

Trong ví dụ, missing và empty **đều thành `dev`**, vì dùng `:-`. Nhưng giá trị `"DEV"`, `"dev "` hoặc `"staging"` phải bị từ chối.

### 9.1. Không tự fallback khi giá trị sai

Sai về mặt thiết kế:

```sh
# Không nên dùng nếu cấu hình sai phải báo lỗi:
# case "$APP_MODE" in dev|test|prod) ;; *) APP_MODE=dev ;; esac
```

Điều này biến một typo của production config thành môi trường dev và có thể gây side effects nguy hiểm. **Default cho thiếu** khác với **che lỗi giá trị sai**.

## 10. Mẫu validator POSIX shell hoàn chỉnh

Ví dụ dưới đây chỉ **kiểm tra environment và in thông tin không nhạy cảm**, không mở network port, không ghi file và không dùng token thật. Người học có thể lưu nội dung thành `validate-config.sh` trong workspace thử của mình.

```sh
#!/bin/sh
set -eu

fail() {
    category=$1
    message=$2
    printf 'CONFIG_ERROR[%s]: %s\n' "$category" "$message" >&2
    exit 64
}

# 1. Required APP_PORT: phân biệt missing và empty.
if [ "${APP_PORT+x}" != x ]; then
    fail missing 'APP_PORT is required'
fi

case "$APP_PORT" in
    '' | *[!0-9]* | 0*)
        fail invalid 'APP_PORT must be decimal ASCII without a leading zero'
        ;;
esac

if [ "${#APP_PORT}" -gt 5 ]; then
    fail invalid 'APP_PORT must have at most five digits'
fi

if [ "$APP_PORT" -gt 65535 ]; then
    fail invalid 'APP_PORT must be between 1 and 65535'
fi

# 2. APP_MODE: missing/empty => default dev.
mode=${APP_MODE:-dev}

case "$mode" in
    dev | test | prod) ;;
    *) fail invalid 'APP_MODE must be dev, test, or prod' ;;
esac

# 3. APP_DEBUG: chỉ missing mới dùng default.
debug=${APP_DEBUG-false}

case "$debug" in
    true | false) ;;
    *) fail invalid 'APP_DEBUG must be true or false' ;;
esac

# 4. Required APP_TOKEN: không in giá trị trong lỗi hoặc success.
if [ "${APP_TOKEN+x}" != x ]; then
    fail missing 'APP_TOKEN is required'
fi

case "$APP_TOKEN" in
    *[![:space:]]*) ;;
    *) fail invalid 'APP_TOKEN must not be empty or blank' ;;
esac

# Chỉ đến đây mới được báo cấu hình hợp lệ.
printf 'CONFIG_OK mode=%s port=%s debug=%s\n' "$mode" "$APP_PORT" "$debug"
```

### 10.1. Điểm quan trọng trong cách tổ chức

- `set -u` giúp phát hiện tham chiếu unset ngoài dự kiến; mọi access tới required variables xảy ra **sau presence check**.
- `set -e` là một biện pháp hỗ trợ, **không thay** việc kiểm tra return codes trong mọi control-flow context.
- `fail` ghi message vào **stderr**, dùng exit code 64 theo contract của bài, và không in token.
- Validator không gọi `eval`, `source` file từ user hoặc thực hiện network I/O.
- Các ca invalid thất bại **trước khi** ứng dụng tạo resources.
- `APP_MODE` và `APP_DEBUG` cố tình có chính sách empty khác nhau để luyện phân biệt `:-` với `-`.

### 10.2. Giới hạn và cần bổ sung khi đưa vào sản phẩm thật

- `[:space:]` chịu ảnh hưởng locale; định nghĩa Unicode whitespace nếu sản phẩm yêu cầu.
- Một token có newline hoặc control characters khác có thể cần quy tắc riêng.
- Exit code 64 nên được mô tả rõ trong tài liệu CLI; không phải mọi app chọn code này.
- Không áp dụng validator này cho secrets thật trong shared CI runner; ví dụ chỉ dùng `APP_TOKEN=demo-only`.
- Sau validation, các giá trị vẫn có thể bị sửa nếu script viết lại biến; giữ configuration state rõ ràng và không mix nguồn.
- Cần integration tests cho việc ứng dụng thật dùng port/permissions và side effects.

## 11. Ma trận test cho mẫu POSIX

| Ca | `APP_PORT` | `APP_TOKEN` | `APP_MODE` | `APP_DEBUG` | Kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| T01 | Unset | Unset | Unset | Unset | Code 64, missing `APP_PORT`. |
| T02 | `""` | `demo-only` | Unset | Unset | Code 64, invalid `APP_PORT`. |
| T03 | `"   "` | `demo-only` | Unset | Unset | Code 64, invalid `APP_PORT`. |
| T04 | `"08"` | `demo-only` | Unset | Unset | Code 64, leading zero. |
| T05 | `"65536"` | `demo-only` | Unset | Unset | Code 64, out of range. |
| T06 | `"1e3"` | `demo-only` | Unset | Unset | Code 64, not decimal ASCII. |
| T07 | `"8080"` | Unset | Unset | Unset | Code 64, missing token. |
| T08 | `"8080"` | `""` | Unset | Unset | Code 64, invalid token. |
| T09 | `"8080"` | `"   "` | Unset | Unset | Code 64, blank token. |
| T10 | `"8080"` | `demo-only` | `""` | Unset | Code 0, mode `dev`. |
| T11 | `"8080"` | `demo-only` | `"staging"` | Unset | Code 64, invalid mode. |
| T12 | `"8080"` | `demo-only` | Unset | `""` | Code 64, invalid debug. |
| T13 | `"8080"` | `demo-only` | `prod` | `false` | Code 0. |
| T14 | `"1"` | `demo-only` | `test` | `true` | Code 0, boundary lower. |
| T15 | `"65535"` | `demo-only` | `prod` | `false` | Code 0, boundary upper. |

**Vì sao cần cả T10 và T12?** Vì optional variables không có nghĩa là mọi chuỗi rỗng đều hợp lệ. Hợp đồng `APP_MODE` default khi empty, `APP_DEBUG` chỉ default khi missing.

### 11.1. Ma trận nên có negative tests

Chỉ test happy path `APP_PORT=8080` sẽ không tìm được lỗi phổ biến như thiếu secret trong cron, rỗng do YAML interpolation hay port `"08"`. Với validation code, **invalid input coverage là phần cốt lõi**.

## 12. Test environment ở process con để không làm bẩn shell cha

Environment variables là một phần của **process environment**; children thường nhận bản sao/snapshot từ parent theo launcher/OS. Vì vậy cách kiểm thử tốt là tạo child với một environment có chủ đích.

Trên Linux sandbox có `/usr/bin/env`, `/bin/sh` và script demo, một lệnh minh họa:

```sh
# Chạy trong workspace thử, không gọi dịch vụ thật.
# Dữ liệu "demo-only" không phải secret.
# /usr/bin/env -i PATH=/usr/bin:/bin \
#   APP_PORT=8080 APP_TOKEN=demo-only APP_MODE=test \
#   /bin/sh ./validate-config.sh
```

`env -i` phổ biến trên GNU/BSD systems, nhưng **không nên giả định mọi POSIX image đều có**. Đường `/usr/bin/env` và `/bin/sh` chỉ là ví dụ cho Linux test image phù hợp; kiểm tra path trước khi chạy.

### 12.1. `env -i` có ích gì?

Nó tạo child với environment được chỉ định thay vì kế thừa nhiều biến như `BASH_ENV`, `PYTHONPATH`, proxy, token hoặc PATH của terminal.

Nhưng không tự thay đổi UID, quyền filesystem, CWD, kernel namespaces, network access hay content của script. **Empty environment không phải sandbox**.

### 12.2. Vì sao cần cấp PATH tối thiểu trong test?

Một số tools/helper cần tìm executable theo PATH. Nếu `env -i` xóa PATH rồi script vô tình gọi utility bằng tên trần, test sẽ fail vì môi trường quá khác production.

Dùng PATH **trusted và tối thiểu phù hợp test image**, không tự động copy nguyên PATH của host vào test.

### 12.3. Để kiểm tra missing, phải thực sự không truyền key

Nếu viết `APP_PORT=` thì đó là **present-empty** trong environment được tạo bằng `env` trên platform hỗ trợ. Đừng coi nó là test unset.

## 13. POSIX test runner tối giản, kiểm tra exit code

Sau khi tự lưu `validate-config.sh` trong workspace Linux test, có thể dùng một runner chỉ tạo process con và kiểm tra status.

```sh
#!/bin/sh
set -u

script=./validate-config.sh
env_bin=/usr/bin/env
shell_bin=/bin/sh

run_case() {
    name=$1
    expected=$2
    shift 2

    if output=$("$@" 2>&1); then
        actual=0
    else
        actual=$?
    fi

    if [ "$actual" -ne "$expected" ]; then
        printf 'FAIL %s expected=%s got=%s\n' \
            "$name" "$expected" "$actual" >&2
        return 1
    fi

    printf 'PASS %s exit=%s\n' "$name" "$actual"
}

run_case 'missing-port' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    "$shell_bin" "$script"

run_case 'empty-port' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT= APP_TOKEN=demo-only \
    "$shell_bin" "$script"

run_case 'blank-token' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 'APP_TOKEN=   ' \
    "$shell_bin" "$script"

run_case 'bad-mode' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only APP_MODE=staging \
    "$shell_bin" "$script"

run_case 'empty-debug' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only APP_DEBUG= \
    "$shell_bin" "$script"

run_case 'valid-defaults' 0 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only \
    "$shell_bin" "$script"

run_case 'valid-boundary' 0 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=65535 APP_TOKEN=demo-only APP_MODE=prod APP_DEBUG=false \
    "$shell_bin" "$script"
```

### 13.1. Cách hiểu và giới hạn của runner

- Runner sử dụng giá trị giả, không sửa parent environment.
- `if output=$(...)` giúp lấy status **mà không bị `set -e` vô tình chặn test** nếu child trả nonzero có chủ đích.
- Biến `output` dùng để giữ nội dung tạm nhưng không được in mặc định, tránh lộ token hay cấu hình.
- Bản đơn giản chỉ so **exit status**; cần thêm assertions về stderr/stdout/mã lỗi và không có side effect.
- Nếu một case FAIL, `return 1` trong function chưa đủ làm cả runner fail trong mọi shell context khi runner không bật `-e`: cần bộ đếm failures hoặc thoát rõ ràng.

### 13.2. Kết quả runner không phải chứng nhận bảo mật

`env -i` vẫn chạy script từ CWD, trên filesystem bạn đã cấp quyền. Không dùng làm “sandbox cho mã PR chưa tin cậy”. Process có thể vẫn truy cập network/files theo UID. Với input không tin cậy, cần runner/container được cô lập và quyền tối thiểu.

## 14. Thiết kế runner trả status đúng, không che ca FAIL

Bổ sung một biến cộng dồn lỗi trong **parent shell**:

```sh
failures=0

if run_case 'missing-port' 64 \
    "$env_bin" -i PATH=/usr/bin:/bin "$shell_bin" "$script"
then
    :
else
    failures=$((failures + 1))
fi

if run_case 'valid-defaults' 0 \
    "$env_bin" -i PATH=/usr/bin:/bin \
    APP_PORT=8080 APP_TOKEN=demo-only "$shell_bin" "$script"
then
    :
else
    failures=$((failures + 1))
fi

if [ "$failures" -ne 0 ]; then
    printf 'Test failures: %s\n' "$failures" >&2
    exit 1
fi

printf '%s\n' 'All selected tests passed'
```

Đây là **mảnh minh họa để mở rộng runner ở phần 13**, không phải một file độc lập vì dùng `run_case`, `env_bin`, `shell_bin` và `script` đã khai báo ở đó. Trong runner hoàn chỉnh, mỗi case đều phải được tính vào failure count.

### 14.1. Không đánh đồng exit code 64 với lỗi đúng

Một script có thể fail code 64 vì **lỗi khác** mà test vẫn báo PASS. Trong suite nghiêm túc, còn cần:

- Code 64 **và** `CONFIG_ERROR[missing]` hoặc `CONFIG_ERROR[invalid]` đúng.
- Stderr chứa tên biến nhưng **không chứa token**.
- Stdout rỗng khi validation fail.
- Không mở network, ghi artifact hoặc gọi tool sau khi validation fail.
- Success path trả code 0 và output schema đúng.

Trong CI, nên dùng framework test hoặc helper có khả năng capture **riêng stdout và stderr** khi yêu cầu này quan trọng.

## 15. Test thứ tự validate và side effect

Một chương trình có thể báo `CONFIG_ERROR` đúng nhưng **đã tạo file hoặc gọi network trước đó**. Đó vẫn là lỗi.

```mermaid
flowchart TD
    A["Nhận environment"] --> B["Parse + validate tất cả input"]
    B --> C{"Hợp lệ?"}
    C -->|"Không"| D["Stderr: safe error code, exit nonzero"]
    C -->|"Có"| E["Chuẩn bị resource"]
    E --> F["Thực thi công việc"]
    F --> G["Cleanup và exit status"]
```

### 15.1. Kiểm tra “fail before side effects”

Trong môi trường demo, có thể thiết kế một stub executable ghi nhận **nếu nó được gọi**. Những ca invalid phải không gọi stub này.

Không test bằng cách thật sự xóa file, gửi email hoặc chạm database production. Dùng temporary directory/fixture hoặc service fake, và kiểm tra **số lần gọi**.

### 15.2. Không chỉ test giá trị

Một config invalid có thể làm script treo chờ prompt, tự chuyển sang debug mode hoặc im lặng chạy fallback. Contract phải bao gồm **thời gian fail, status và phạm vi hành động**.

## 16. `set -e`, pipeline và những ca test dự kiến thất bại

Bash/POSIX `set -e` không có semantics “mọi lệnh nonzero làm script thoát tức thì” trong mọi ngữ cảnh. `if`, `while`, `&&`, `||`, pipeline và command substitutions có các ngoại lệ/quy tắc riêng.

Ví dụ một ca negative test:

```sh
if /bin/sh ./validate-config.sh; then
    printf '%s\n' 'Unexpected success' >&2
    exit 1
else
    status=$?
    printf 'Received expected failure? status=%s\n' "$status"
fi
```

Điều này đúng về **control flow**: mã nonzero là expected cho test invalid. Tuy nhiên nếu parent environment có `APP_PORT`/`APP_TOKEN` hợp lệ, child có thể success. Hãy dùng environment riêng trong test.

### 16.1. Pipeline có thể che mã lỗi

```sh
# KHÔNG dùng làm phép xác minh exit code của script:
# sh ./validate-config.sh | cat
```

Trong POSIX pipeline thông thường, status của pipeline thường gắn với lệnh cuối, nên `cat` thành công có thể che child validation fail. Bash có option `pipefail`, nhưng POSIX `sh` không bắt buộc có.

**Trước hết thu status của command được kiểm thử**, rồi mới format output; hoặc dùng framework có hỗ trợ stream capture.

### 16.2. Đừng dùng `|| true` cho assertion

```sh
# Pattern xấu nếu không kiểm tra lỗi:
# sh ./validate-config.sh || true
```

Nó có thể làm pipeline CI xanh dù validation sai. Với negative test, **so status expected** thay vì ép thành zero.

## 17. Test stdout, stderr và thông báo lỗi có cấu trúc

Một hợp đồng output có thể là:

| Kết quả | Stdout | Stderr | Exit |
| --- | --- | --- | --- |
| Cấu hình hợp lệ | `CONFIG_OK ...` hoặc output nghiệp vụ. | Không có lỗi cấu hình. | 0. |
| Thiếu biến | Rỗng. | `CONFIG_ERROR[missing]: APP_PORT ...` | 64. |
| Sai định dạng | Rỗng. | `CONFIG_ERROR[invalid]: APP_PORT ...` | 64. |
| Thiếu dependency | Rỗng hoặc theo policy. | `DEPENDENCY_ERROR ...` | Một code khác được định nghĩa. |
| Lỗi ứng dụng runtime | Theo protocol. | `RUNTIME_ERROR ...` | Nonzero riêng. |

### 17.1. Không in secret trong error

Sai:

```sh
# KHÔNG làm:
# printf 'Invalid API_TOKEN=%s\n' "$API_TOKEN" >&2
```

Đúng hơn:

```sh
printf '%s\n' 'CONFIG_ERROR[invalid]: APP_TOKEN format invalid' >&2
```

Đừng log hash của secret theo thói quen: hash có thể giúp dò đối với token yếu/giá trị ít khả năng, và vẫn là dữ liệu nhạy cảm theo policy. Chỉ ghi **field name, category, context ID không nhạy cảm**.

### 17.2. Cùng loại lỗi nên có message ổn định

Nếu CI parser dựa vào error code, tách **machine-readable identifier** khỏi thông điệp mô tả cho người dùng. Localization có thể thay phần văn bản, nhưng không nên phá `CONFIG_ERROR[invalid]`.

## 18. Kiểm thử thiếu biến không phải kiểm thử chuỗi rỗng

Cách tạo test thiếu biến trong một shell thử:

```sh
(
    unset APP_PORT
    printf 'APP_PORT present marker=<%s>\n' "${APP_PORT+x}"
)
```

Cách tạo test present-empty:

```sh
(
    APP_PORT=
    export APP_PORT
    printf 'APP_PORT present marker=<%s> length=%s\n' \
        "${APP_PORT+x}" "${#APP_PORT}"
)
```

Dấu ngoặc `(...)` chạy subshell đối với POSIX shell, nên không chủ động thay parent environment. Nhưng **subshell có thể kế thừa nhiều state** từ parent; nếu cần tách hẳn các biến nguy hiểm, dùng process child với environment tối giản.

### 18.1. `unset` không có nghĩa gán `$null` trên mọi platform

Trong Unix process environment, key có thể vắng mặt hoặc có string rỗng. Windows environment APIs/CMD/PowerShell editions có những quy tắc khác khi gán empty. Test phải dựa vào **khả năng biểu diễn** của launcher/OS, không chỉ syntax giống nhau.

## 19. Bash `${VAR-}` vs `${VAR:-}` trong test default

Một bảng test nhỏ:

```sh
unset X
printf 'unset with minus: <%s>\n' "${X-default}"
printf 'unset with colon-minus: <%s>\n' "${X:-default}"

X=
printf 'empty with minus: <%s>\n' "${X-default}"
printf 'empty with colon-minus: <%s>\n' "${X:-default}"

X=value
printf 'value with minus: <%s>\n' "${X-default}"
printf 'value with colon-minus: <%s>\n' "${X:-default}"
```

Expected:

```text
unset:   minus=default, colon-minus=default
empty:   minus="",      colon-minus=default
value:   minus=value,   colon-minus=value
```

### 19.1. Dùng chính contract để quyết định

- Optional mode: nếu policy cho empty nghĩa default, `${APP_MODE:-dev}`.
- Optional debug: nếu empty phải lỗi, `${APP_DEBUG-false}` rồi validate.
- Required token: không có default; phân loại missing/invalid.
- Required path: có thể cần phân biệt empty là “disable path” hay lỗi.

Nếu viết default trước khi validate, bạn có thể **làm mất thông tin về việc user đã gửi empty**. Chỉ áp dụng default theo đúng chính sách đã định.

## 20. PowerShell: kiểm tra `$null`, `''` và whitespace

PowerShell biểu diễn .NET strings; những phép kiểm tra phổ biến:

```powershell
$missingLike = $null
$emptyValue = ''
$blankValue = '   '
$normalValue = 'ok'

[string]::IsNullOrEmpty($missingLike)       # True
[string]::IsNullOrEmpty($emptyValue)        # True
[string]::IsNullOrEmpty($blankValue)        # False

[string]::IsNullOrWhiteSpace($missingLike)  # True
[string]::IsNullOrWhiteSpace($emptyValue)   # True
[string]::IsNullOrWhiteSpace($blankValue)   # True
[string]::IsNullOrWhiteSpace($normalValue)  # False
```

### 20.1. Chuỗi `"false"` không phải boolean False

Trong PowerShell, ép `[bool]` một string không rỗng thường cho `True`, kể cả string `"false"`:

```powershell
[bool]'false'  # True
```

**Không dùng** `if ($env:APP_DEBUG) { ... }` để quyết định một boolean environment được khai báo bằng text. Parse exact values theo policy.

### 20.2. PowerShell 5.1/7 và empty environment

Trong các phiên bản PowerShell cũ, gán `$env:NAME = ''` có thể loại bỏ biến. PowerShell 7.5 có hỗ trợ giữ giá trị empty qua environment provider/assignment theo behavior được cập nhật.

Do vậy nếu test phải phân biệt **env key absent** và **env key present-empty**, hãy ghi rõ **PowerShell version, OS và launcher**, rồi quan sát state trong child process. Không tuyên bố một snippet gán biến rỗng chạy giống nhau trên Windows PowerShell 5.1 và PowerShell 7.5.

## 21. PowerShell environment provider: có key chưa chắc có giá trị dùng được

Một phép đọc trong PowerShell:

```powershell
Get-Item -LiteralPath 'Env:APP_PORT' -ErrorAction SilentlyContinue
```

Có thể dùng để xem một item environment trong engine/context hỗ trợ. Không log giá trị `APP_TOKEN` trong CI.

### 21.1. Khi cần phân biệt presence chính xác

Một test `Get-Item Env:NAME` có kết quả phụ thuộc PowerShell edition/version khi biến được set empty. Trong hệ cần test strict presence, dùng API có semantics rõ trên **runtime mục tiêu** (ví dụ `[Environment]::GetEnvironmentVariables('Process')` và kiểm tra keys), rồi xác minh bằng **child process**; không giả định một cách đọc không đổi trên mọi version/OS.

### 21.2. `Get-Item` là quan sát, không là validator

Một biến có key `APP_PORT` và value `70000` vẫn không hợp lệ. Cần parse/domain check ở tầng cấu hình.

## 22. Script validation PowerShell 7+

Mẫu dưới đây có thể lưu thành `Validate-Config.ps1` trong workspace thử. Script không thực hiện network hoặc ghi file, dùng token giả và chỉ in những trường không nhạy cảm. Chọn PowerShell 7+ làm baseline để tránh nhập nhằng Windows PowerShell 5.1.

```powershell
#requires -Version 7.0

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

try {
    $portText = $env:APP_PORT

    if ([string]::IsNullOrWhiteSpace($portText)) {
        throw 'APP_PORT is required and must not be blank'
    }

    # Chỉ nhận ASCII decimal, 1..5 chữ số, không có số 0 đầu.
    if ($portText -cnotmatch '\A[1-9][0-9]{0,4}\z') {
        throw 'APP_PORT must be decimal ASCII without a leading zero'
    }

    $port = [int]::Parse(
        $portText,
        [Globalization.CultureInfo]::InvariantCulture
    )

    if ($port -gt 65535) {
        throw 'APP_PORT must not exceed 65535'
    }

    $mode = $env:APP_MODE
    if ([string]::IsNullOrEmpty($mode)) {
        $mode = 'dev'
    }

    if ($mode -cnotin @('dev', 'test', 'prod')) {
        throw 'APP_MODE must be dev, test, or prod'
    }

    $debugText = $env:APP_DEBUG
    if ($null -eq $debugText) {
        $debugText = 'false'
    }

    if ($debugText -cnotin @('true', 'false')) {
        throw 'APP_DEBUG must be true or false'
    }

    if ([string]::IsNullOrWhiteSpace($env:APP_TOKEN)) {
        throw 'APP_TOKEN is required and must not be blank'
    }

    # Không log token, không in toàn bộ environment.
    'CONFIG_OK mode={0} port={1} debug={2}' -f `
        $mode, $port, $debugText

    exit 0
}
catch {
    # Không dùng Write-Error trong catch khi ErrorActionPreference='Stop',
    # tránh một terminating error thứ hai che mất status.
    [Console]::Error.WriteLine('CONFIG_ERROR[invalid]: ' + $_.Exception.Message)
    exit 64
}
```

### 22.1. Điều gì không giống hoàn toàn POSIX version?

- PowerShell sample **gộp missing/empty/blank** của `APP_PORT` thành lỗi invalid; POSIX sample có hai category missing/invalid.
- PowerShell sample `APP_DEBUG` chỉ default nếu `$null`; phiên bản PowerShell có cách biểu diễn empty khác nhau nên test cần nêu rõ engine.
- .NET `[string]::IsNullOrWhiteSpace` có semantics Unicode rộng hơn POSIX `[:space:]` theo locale.
- Đoạn code dùng regex ASCII `[0-9]`, không dùng `\d` vốn có thể nhận Unicode digits.

Hai implementations có thể cùng **hợp đồng nghiệp vụ cốt lõi**, nhưng chưa được chứng minh đồng nhất từng error code category. Nếu hệ cần một schema error chung, phải chuẩn hóa validator và contract.

### 22.2. Vì sao dùng `-cnotin`?

PowerShell string comparisons mặc định có thể không phân biệt chữ hoa–thường. Chính sách ví dụ yêu cầu `dev`/`test`/`prod` lowercase nên dùng toán tử case-sensitive.

### 22.3. Nên kiểm thử cả stdout/stderr

`[Console]::Error.WriteLine` không in token. Khi test bằng Pester/framework khác, assert code, error category và **không xuất hiện chuỗi token giả** ở cả stdout và stderr.

## 23. PowerShell: cô lập thay đổi environment bằng child process

Trong phiên PowerShell tương tác, bạn có thể tạm gán biến trong một scope và khôi phục; nhưng nếu cần test phân biệt key absent/present-empty, parent environment có thể làm test sai, và một số versions không bảo toàn empty.

Thiết kế ưu tiên:

1. Tạo một **child `pwsh`** có environment được xác định.
2. Child chạy validator và báo status.
3. Parent kiểm tra status và outputs.
4. Không dùng token thật.
5. Tách ca `unset` và ca `''` chỉ ở những platform/runtime có thể biểu diễn trạng thái đó đúng.

### 23.1. .NET `ProcessStartInfo.Environment` trong PowerShell 7+

Một ứng dụng/test harness có thể tạo process bằng `.NET ProcessStartInfo`, dùng dictionary environment riêng và các API arguments phù hợp. Cần test runtime Windows vs Unix, quoting `ArgumentList` và việc key/value empty được hỗ trợ trên từng phiên bản.

**Không tạo một string command rồi `Invoke-Expression` chỉ để truyền `APP_PORT=`.**

### 23.2. Test một phiên child không chứng minh parent cùng trạng thái

Với process creation, `PATH`, working directory, profile loading, PSModulePath và modules có thể khác. Nếu job thực chạy từ Task Scheduler/CI, hãy tái hiện đúng launcher thay vì chỉ gọi `pwsh` từ terminal cá nhân.

## 24. Pester: thể hiện ca kiểm thử PowerShell có chủ đích

Pester là một framework kiểm thử PowerShell được dùng phổ biến nhưng **không phải thành phần bảo đảm có sẵn trong mọi image/version**. Khi đã có Pester đáng tin, có thể tổ chức các ca:

```powershell
# Pseudocode về đặc tả test, không phải bộ Pester copy-run đầy đủ.
Describe 'configuration validation' {
    It 'rejects missing APP_PORT' {
        # Spawn child with APP_PORT omitted.
        # Assert nonzero status and safe stderr.
    }

    It 'rejects blank APP_TOKEN without printing its value' {
        # Spawn child with dummy whitespace token.
        # Assert error category.
    }

    It 'accepts boundary APP_PORT=65535' {
        # Spawn child with all required values supplied.
        # Assert exit 0 and CONFIG_OK.
    }
}
```

### 24.1. Vì sao test nên tạo child thay vì set `$env:` trong cùng runspace?

- Tránh rò state giữa cases.
- Test đúng startup/CLI invocation.
- Có thể quan sát exit code và streams thực.
- Không phụ thuộc hoàn toàn vào hành vi environment provider khi gán empty.
- Hạn chế nguy cơ một test làm đổi PATH/PSModulePath của cả suite.

Nếu chỉ unit-test pure parser function, vẫn có thể chạy trong runspace; nhưng **integration test environment boundary** cần mô phỏng process environment thật.

## 25. CMD: `if defined` và giới hạn phân biệt empty

Trong CMD, người dùng thường viết:

```bat
if defined APP_PORT (
    echo APP_PORT exists as a nonempty variable in this CMD context
) else (
    echo APP_PORT missing or empty
)
```

CMD truyền thống không có một cách portable để giữ `NAME` với chuỗi rỗng qua cú pháp thông thường giống Unix `NAME=`: lệnh `set "NAME="` thường **xóa biến**.

### 25.1. Vì sao không nên coi CMD test giống POSIX test?

POSIX environment có thể có key present-empty; CMD `if defined` thực tế thường gộp missing và empty thành false theo process environment đó.

Nếu pipeline yêu cầu phân biệt strict, cần **launcher/API và test runner** hỗ trợ trạng thái phù hợp hoặc đặt policy rằng hai trạng thái được gộp ở boundary CMD.

### 25.2. `setlocal` giữ phạm vi môi trường batch

```bat
@echo off
setlocal DisableDelayedExpansion

if not defined APP_PORT (
    1>&2 echo CONFIG_ERROR: APP_PORT missing or empty
    exit /b 64
)

if not defined APP_TOKEN (
    1>&2 echo CONFIG_ERROR: APP_TOKEN missing or empty
    exit /b 64
)

echo Required keys are present; value validation still required
exit /b 0
```

Đoạn này **không thực hiện kiểm tra giá trị**. Trước khi công bố pass, app hoặc validator đáng tin khác phải kiểm tra numeric range, whitespace, enum và token contract.

### 25.3. Không mở rộng `%APP_TOKEN%` trong thông báo

Không bao giờ log nguyên `%APP_TOKEN%`. Ngoài rủi ro lộ secret, khi batch parser xử lý giá trị chứa `"`, `&`, `|`, `%`, `!`, chuỗi dựng từ dữ liệu có thể làm thay đổi cú pháp theo context.

## 26. CMD expansion trong khối `(...)` và delayed expansion

Trong CMD, `%VAR%` trong parenthesized blocks thường được mở rộng khi CMD parse block; khi giá trị thay đổi trong block, việc đọc có thể nhận **giá trị cũ**.

```bat
rem Ví dụ minh họa hiện tượng, không cần chạy trên máy thật.
set "X=old"
(
    set "X=new"
    echo %X%
)
```

Dùng `!X!` với delayed expansion giúp đọc biến khi execute trong các context phù hợp, nhưng các dấu `!` trong dữ liệu lại có thể bị parser xử lý. Đây là vấn đề bảo mật và độ toàn vẹn dữ liệu khi nhận secret/filename tùy ý.

### 26.1. Khi nào nên chuyển validation sang chương trình khác?

Khi giá trị có quotes, metacharacters, Unicode, số lớn hoặc data không tin cậy, batch thuần khó đảm bảo truyền và parse an toàn. Có thể để CMD làm launcher đơn giản với `if defined`, rồi dùng PowerShell/script native được tin cậy làm validation.

**Đừng tự dựng câu lệnh `cmd /c` từ input chưa tin cậy** chỉ để kiểm tra biến.

## 27. `PATH` và `PSModulePath`: cũng là cấu hình cần test

`PATH` rỗng có thể làm script không tìm được executable. Nhưng `PATH` hợp lệ về mặt text vẫn có thể chứa **directory không tin cậy** ở đầu, empty path elements hoặc entries tương đối.

Test nên bao gồm:

- Missing vs empty.
- Có directory cần thiết hay không.
- Dấu phân cách đúng theo OS (`:` Unix, `;` Windows).
- Untrusted writable directory nằm trước tool hệ thống?
- Có `.` hoặc empty components làm lookup từ CWD trên POSIX-like shell?
- Candidate executable trỏ tới file đúng và đáng tin?
- PATH thay đổi giữa terminal và scheduler?

PowerShell `PSModulePath` là đường tìm **PowerShell modules**, không phải executable PATH. Một module được tìm thấy chưa chắc load được trên Linux/macOS.

### 27.1. Không thay PATH toàn máy trong test

Dùng process-scoped environment/child. Test có thể **cố ý bỏ PATH** để xác minh thông báo lỗi tốt, nhưng đừng dùng case này trong production job đang có secrets/side effects.

## 28. Kiểm thử file path và đường dẫn cấu hình

Một biến `DATA_DIR` có giá trị `"./data"` có thể hợp lệ trên laptop nhưng sai khi cron chạy từ một CWD khác. `DATA_DIR=""` có thể vô tình trỏ tới CWD nếu chương trình ghép path sai.

Các trường hợp:

| Input | Cần thử |
| --- | --- |
| Missing | Có default thư mục đáng tin không? |
| Empty | Có bị vô tình diễn giải như CWD không? |
| `"   "` | Là path tên ba dấu cách hay giá trị invalid? |
| Relative | CWD do ai kiểm soát? |
| Absolute | Có symlink/reparse point và quyền đúng? |
| Nonexistent | App có được tạo directory không, nếu có với quyền nào? |
| File thay vì directory | Có báo lỗi chính xác không? |
| Permission denied | Có bị hiểu nhầm thành missing không? |
| Unicode/case | Windows/Linux/macOS khác nhau ra sao? |
| Path có `[` `]` `*` `?` | PowerShell dùng `-LiteralPath` khi muốn path literal? |

### 28.1. `Test-Path` không phải một security boundary

Kiểm tra path tồn tại rồi mở lại có thể gặp race. Với file nhạy cảm, phải quan tâm quyền của directory, symbolic links, atomic open APIs và ownership. Unit test path parser không chứng minh file không thể bị thay giữa các bước.

## 29. Cấu hình số âm, số rất lớn và integer overflow

Một validator “chỉ gọi `int()`” có thể thất bại theo nhiều kiểu không được kiểm soát:

- Số âm.
- Decimal fraction.
- Ký hiệu khoa học.
- Chuỗi chữ số dài hàng trăm nghìn ký tự.
- Số vượt phạm vi integer runtime.
- Unicode digits khi regex dùng `\d`.
- Leading zeros gây octal interpretation trong Bash arithmetic.
- Locale có dấu phân cách khác.

Test tốt có **biên dưới, biên trên, dưới biên, trên biên, type mismatch và input cực dài có giới hạn tài nguyên**.

### 29.1. Đừng test tải cực đoan trên shared runner

Một chuỗi dài hàng gigabyte có thể làm tiêu hao RAM/log và làm nghẽn CI. Chọn giới hạn thực tế (ví dụ 100 hoặc 1000 ký tự) phù hợp max config size, rồi đo thời gian fail trong sandbox.

### 29.2. Regex ASCII digits

Nếu hợp đồng port là decimal ASCII, dùng `[0-9]` và anchor `\A...\z` trong .NET regex phù hợp, không mặc định dùng `\d` vì Unicode digits có thể được nhận.

## 30. Boolean, whitespace và Unicode: tránh chuẩn hóa âm thầm

Một cấu hình `"true"` có thể bị nhập thành:

```text
TRUE
true
 true
"true "
true<TAB>
tr​ue (chứa zero-width space)
```

Một parser strict có thể từ chối tất cả ngoại trừ `"true"`. Một parser user-facing có thể trim, lower-case và normalize. Cả hai có thể hợp lệ nếu được đặc tả, nhưng **test không được đoán**.

### 30.1. Chẩn đoán Unicode whitespace

Trong PowerShell:

```powershell
$value = " true "
[string]::IsNullOrWhiteSpace($value)
$value.Length
```

`IsNullOrWhiteSpace(" true ")` là False do có chữ, nhưng value vẫn có spaces dư. Nếu policy không cho leading/trailing whitespace, validator phải kiểm tra value nguyên vẹn hoặc so với bản normalized theo contract.

### 30.2. Secret không nhất thiết nên bị trim

Một token có whitespace hợp lệ trong định dạng riêng không được tự xóa. Nếu token string chỉ có whitespace phải invalid, **kiểm tra riêng điều đó**, không biến đổi mọi secret trước khi xác thực.

## 31. Kiểm thử ràng buộc giữa các biến

Cấu hình hợp lệ ở từng trường vẫn có thể **mâu thuẫn**.

Ví dụ:

| `USE_TLS` | `TLS_CERT` | `TLS_KEY` | Kết quả |
| --- | --- | --- | --- |
| Unset/`false` | Unset | Unset | Hợp lệ nếu chính sách cho HTTP. |
| `true` | Unset | Unset | Invalid: thiếu cả hai. |
| `true` | Present valid file | Unset | Invalid: thiếu key. |
| `true` | Present valid file | Present valid file | Có thể hợp lệ sau kiểm tra quyền/nội dung. |
| `false` | Present | Present | Theo policy: bỏ qua, cảnh báo hoặc từ chối cấu hình thừa. |
| `"TRUE"` | Present | Present | Invalid nếu chỉ nhận lowercase. |

### 31.1. Validate theo pha

1. Parse tất cả input thành types rõ.
2. Kiểm tra trường bắt buộc/tuỳ chọn.
3. Kiểm tra miền và interdependencies.
4. Kiểm tra file/certificate availability theo quyền và chính sách.
5. Chỉ sau đó mới bật network listener hoặc mở transaction.

Không dùng `if [ "$USE_TLS" ]` để parse boolean, vì `"false"` không rỗng.

### 31.2. Cấu hình thừa cũng có thể là lỗi

Một flag tên sai `USE_TSL=true` không được ứng dụng đọc; nếu không có kiểm tra unknown keys, job có thể chạy HTTP ngoài ý muốn. Với file configuration có schema, nên có test từ chối **unknown fields** khi phù hợp; environment chung có nhiều biến hệ thống nên không thể từ chối mọi key lạ một cách mù quáng.

## 32. Precedence giữa CLI, environment và file config

Một ứng dụng có thể đặt thứ tự:

```text
CLI flag > environment > config file > built-in default
```

Nhưng **presence semantics** quyết định điều gì xảy ra khi CLI flag có mặt với value `""`.

### 32.1. Hai mô hình có thể khác

**Mô hình A — Explicit empty overrides:**

```text
config file: API_ENDPOINT=https://service.example.invalid
environment: API_ENDPOINT=
effective:   ""
=> validator báo invalid
```

**Mô hình B — Empty means not supplied:**

```text
config file: API_ENDPOINT=https://service.example.invalid
environment: API_ENDPOINT=
effective:   https://service.example.invalid
```

Không có câu trả lời chung cho mọi hệ. Điều quan trọng là **quy tắc được công bố và có regression tests**.

### 32.2. Đừng áp default quá sớm

Nếu đọc env bằng `${VAR:-default}` ở tầng đầu, bạn đã gộp **unset và explicit empty**. Khi debug sai precedence, không còn dấu vết rằng operator đã cố đặt empty để vô hiệu hóa một giá trị từ file.

Tốt hơn parse nguồn thành một cấu trúc có `is_present`, `raw_value`, `source` rồi áp quy tắc precedence/validation rõ trước khi tạo effective config.

## 33. `.env`, YAML và JSON có semantics riêng

Một file `.env` không phải định dạng chuẩn duy nhất: các thư viện dotenv có quy tắc quoting, expansion, comments và empty values khác nhau. **Không mặc định `source .env` là an toàn** với file chưa tin cậy: thao tác đó là chạy shell code.

YAML/JSON có thể biểu diễn nhiều trạng thái:

```yaml
# Minh họa ý định cấu hình, không tự deploy.
service:
  port: null
  mode: ""
  workers: 4
```

- Key bị thiếu.
- Key có `null`.
- Key có `""`.
- Key có numeric value 4.
- Key có chuỗi `"4"`.

Những trạng thái không đồng nghĩa. Khi map sang environment **chỉ có strings hoặc absent key**, application/launcher phải định nghĩa chuyển đổi type/null.

### 33.1. Interpolation trong Compose/CI có thể làm mất distinction

Một biểu thức environment interpolation có default khi unset, hoặc khi unset **và empty**, tùy syntax/engine. Đừng suy cú pháp `${VAR:-default}` của Compose/YAML lúc nào cũng đồng nhất 100% với POSIX shell.

Sau khi interpolation, hãy test **effective container/job environment** trong context riêng, không chỉ nhìn YAML nguồn.

### 33.2. Không nối strings để tạo file config

Một giá trị chứa newline, `:`, `#` hoặc quote có thể phá YAML/JSON nếu được nối trực tiếp vào text. Dùng serializer theo schema thay vì ghép chuỗi và escape bằng thay thế thủ công.

## 34. Secret store và environment: có secret không có nghĩa hợp lệ

Một secret provider có thể trả:

- Không tìm thấy secret.
- Secret version bị disable/expired.
- File mount chưa sẵn sàng.
- Value rỗng hoặc chỉ newline do cách đọc.
- Value hợp lệ nhưng không đúng môi trường đích.
- Permission denied.
- API timeout.

**Không gộp tất cả thành “secret missing”** nếu cần vận hành chính xác. Phân biệt:

1. Không có key/reference.
2. Provider không thể truy cập.
3. Secret có nhưng invalid theo format/policy.
4. Credential bị từ chối bởi dịch vụ đích.

### 34.1. Không log token để “xác nhận nó đã được truyền”

Có thể log một trạng thái boolean như `token_present=true`, `token_valid_format=true` nhưng không in value, length chi tiết hoặc hash nếu policy không cho. Với secrets ngắn/đoán được, cả length/hash có thể là thông tin nhạy cảm.

### 34.2. Test bằng dummy, không bằng credential thật

Fixtures chỉ dùng `demo-only`, không kết nối mạng. Với integration test xác thực thật, dùng secret riêng cho sandbox, scope tối thiểu, thời hạn ngắn và rotation policy.

## 35. Case sensitivity của tên biến giữa Windows và Unix-like

Trên Unix-like, OS process environment thường phân biệt `APP_PORT` với `app_port`. Trên Windows, environment variables thường có key lookup không phân biệt chữ hoa–thường qua các APIs thông dụng.

### 35.1. Case test cần ở đúng OS

Một test tạo hai keys `Path`/`PATH` và so precedence có thể hoạt động khác trên Linux và Windows; thậm chí các API/framework có thể chuẩn hóa keys theo policy riêng.

**Định nghĩa tên biến chuẩn uppercase ASCII** và tránh trùng tên chỉ khác case khi thiết kế config portable.

### 35.2. `$env:NAME` trong PowerShell không thay POSIX semantics

PowerShell environment provider trên Windows/Linux/macOS phải tương tác với OS-specific behavior. Đừng viết một unit test chỉ trên Windows rồi tuyên bố Linux cũng coi `APP_PORT` và `app_port` giống nhau.

## 36. Kiểm thử environment inherited từ scheduler và shell startup

Một biến hợp lệ trên laptop có thể **không được truyền** qua cron, Task Scheduler, systemd service, SSH remote command hoặc CI runner.

Chẩn đoán:

- Launcher executable và arguments.
- Shell interactive/login/non-interactive.
- Startup files/profile có được nạp không?
- Environment variables nào được parent truyền vào?
- CWD và account.
- PATH, PSModulePath, locale.
- Container entrypoint và secret mounts.
- Nguồn config nào thắng cuối cùng.

### 36.1. Không `source ~/.bashrc` để fix CI

`.bashrc` là shell code, có thể chứa aliases/functions, prompts hoặc data nhạy cảm. Dùng **job configuration xác định** và environment allowlist, thay vì tạo phụ thuộc vào developer profile.

### 36.2. CMD AutoRun và PowerShell profile cũng cần xét

Một Windows Task Scheduler job có thể dùng `cmd.exe`, `powershell.exe` hoặc `pwsh`. CMD AutoRun registry và PowerShell `$PROFILE` là các cơ chế khác nhau; `-NoProfile` không tự loại code đã chạy ở launcher parent.

Test startup config trong **đúng process chain**.

## 37. Kiểm thử Unicode, newline và ký tự điều khiển trong config

Environment variables có thể chứa Unicode và **newline** theo OS/runtime, nhưng **không thể lưu byte NUL như một phần string environment** theo các process environment APIs thông dụng.

Các case nên xem xét:

| Case | Mục đích |
| --- | --- |
| `"Tiếng Việt"` | Bảo toàn Unicode khi launcher/decoder hoạt động. |
| `"a b"` | Không mất khoảng trắng trong argv. |
| `"a\nb"` | Newline có được chấp nhận trong token/path/config không? |
| `"a\rb"` | Carriage return có ý nghĩa trong protocol không? |
| `"a\tb"` | Tab có bị trim hoặc format sai không? |
| `"a\"b"` | Quote có trở thành cú pháp khi qua command string không? |
| `"a&b"` | CMD/Bash parser boundary có gây tách lệnh không? |
| Non-breaking space | Chính sách whitespace/Unicode normalization. |

Không nên in thẳng giá trị có control chars vào CI logs: chúng có thể làm hỏng format log hoặc che dòng output. Dùng test assertions trong memory hoặc serialize escaped text đã che secrets.

## 38. Option injection khác shell injection

Ngay cả khi dùng argument array, một filename do user cung cấp bắt đầu bằng `-` có thể bị **chương trình đích** coi là option.

Ví dụ:

```text
filename = -output
```

Nếu native CLI hỗ trợ `--` để kết thúc options, launcher có thể truyền nó trước filenames. Nhưng không phải mọi tool hỗ trợ `--`; phải đọc tài liệu CLI.

### 38.1. Test riêng

- Empty filename.
- Filename có spaces.
- Filename có `-` đầu.
- Filename chứa quotes, brackets và Unicode.
- Filename có newline nếu filesystem cho phép.
- Path absolute/relative và symlink.

**Quoting đúng** chống nhiều lỗi parser shell, nhưng không loại option injection hoặc executable hijacking qua PATH.

## 39. Kiểm thử bằng property-based/fuzz có kiểm soát

Với parser config, có thể sinh dữ liệu từ các nhóm:

- Missing/empty/whitespace.
- Printable ASCII.
- Unicode chữ có dấu.
- Unicode combining marks.
- Metacharacters shell.
- Chuỗi số đúng/ngoài biên.
- Chuỗi rất dài trong giới hạn test.
- Control characters được phép theo transport.

### 39.1. Các bất biến đáng kiểm tra

1. Input invalid **không** làm xuất hiện side effect.
2. Parser không crash/hang ngoài contract.
3. Mọi lỗi trả status hoặc exception được kiểm soát.
4. Secret values không xuất stdout/stderr.
5. Parse có tính deterministic khi locale/version đã pin.
6. Cấu hình sau validation có type/range đúng.
7. Không sinh command string chứa input chưa tin cậy.
8. Với config valid, apply default/precedence nhất quán.

Fuzz testing không thay code review và integration tests; nó giúp tìm các input ngoài ma trận thủ công.

## 40. Test reproducibility trên CI

Một CI suite đáng tin phải biết:

- OS image và architecture.
- Bash/dash/zsh/PowerShell version.
- PATH và executable được provision.
- Locale/timezone phù hợp.
- CWD/permissions.
- Công cụ `env`, `mktemp`, Pester/Bats có thực sự được cài?
- Có secrets nào được cấp cho test?
- Thời gian timeout và log artifact.
- Chạy trong process nào, có nạp profile hay không?

### 40.1. Đừng lạm dụng test trên production runner

Nếu một job test lấy secrets từ context production, **không** đưa input fuzzed/untrusted config vào cùng context. Sử dụng runner không secrets, account ít quyền, fixture rõ và giới hạn CPU/memory.

### 40.2. Kiểm tra matrix, không chỉ bản Bash developer

| Test target | Điều cần xác nhận |
| --- | --- |
| Linux POSIX `sh` | Không dùng Bash arrays/`[[ ... ]]` trong code portable. |
| Bash trên Linux | `set -u`, expansions, octal/number parsing. |
| macOS shell | BSD tools/locale, shell startup khác. |
| PowerShell 7 Windows | Case/empty environment và native argv. |
| PowerShell 7 Linux/macOS | Environment case, path/locale. |
| Windows PowerShell 5.1 | Empty assignment và module/encoding legacy. |
| CMD batch | `if defined`, `%`/`!`, `/D`/`/C`, `ERRORLEVEL`. |
| Container/SSH/cron | Launcher truyền config đúng và fail trước side effects. |

## 41. Test khi config bị thay giữa validation và use

Một ứng dụng có thể:

1. Đọc một biến hoặc file config.
2. Validate.
3. Chương trình con/lần gọi sau lại đọc config từ nguồn khác.
4. Có race hoặc precedence khác, dẫn tới trạng thái không nhất quán.

### 41.1. Tạo một config snapshot

Khi startup, đọc nguồn cấu hình, parse và validate **một lần** thành object/map đã xác thực. Các components sử dụng snapshot này thay vì tự đọc `$env:...` ở nhiều thời điểm.

Nếu hệ có hot reload, mỗi lần reload cần xây **một snapshot mới** và chỉ publish nếu validate toàn bộ thành công.

### 41.2. Test thay config giữa các bước

Test có thể thay file config trong sandbox sau khi parser đọc, kiểm tra ứng dụng có dùng snapshot cũ an toàn hoặc retry theo policy. Không tạo race bằng cách thay secret production.

## 42. Negative tests cho cấu hình xung đột và fallback nguy hiểm

Một vài trường hợp dễ bị bỏ sót:

| Trường hợp | Kỳ vọng hợp lý theo contract |
| --- | --- |
| `APP_MODE=prdo` | Báo invalid, không chuyển thầm thành `dev`. |
| `ALLOW_INSECURE=false` | Parse thành boolean False, không chỉ kiểm tra nonempty. |
| TLS bật, thiếu cert | Báo invalid trước khi listener mở. |
| Production mode nhưng dùng `example.invalid` endpoint | Báo policy violation nếu schema quy định. |
| `APP_DEBUG=''` | Invalid nếu chỉ missing mới default false. |
| `APP_TOKEN` thiếu khi feature yêu cầu xác thực | Báo missing, không chạy unauthenticated. |
| Thư mục log không writable | Báo lỗi path/permission có kiểm soát. |
| Port `"08"` | Bị reject theo policy no-leading-zero, không parse octal. |
| Config file unknown key | Reject nếu schema strict; không bỏ qua typo nhạy cảm. |

**Fail closed** với lựa chọn có thể làm yếu bảo mật. Nhưng cần phân biệt policy của từng hệ: không phải mọi default đều là rủi ro.

## 43. Thử nghiệm lỗi mà không thay PATH/profile/system config

Một chuỗi thử an toàn:

1. Chọn một workspace thử do bạn sở hữu.
2. Lưu script validator mẫu và các fixtures giả.
3. Chạy test process con bằng launcher đáng tin, không có secrets.
4. Đặt các biến từ ma trận trên **child environment**.
5. Capture status, stdout và stderr.
6. Assert category và không có side effects.
7. Reset bằng cách kết thúc child process, không cần sửa environment toàn máy.
8. So sánh trên OS/shell versions được hỗ trợ.
9. Chỉ sau khi PASS mới áp dụng thay đổi thực theo quy trình release.

Với ứng dụng có network, dùng fake server/loopback sandbox hoặc stub API; không gửi token tới endpoint thật để “xem validation có fail không”.

## 44. Tình huống A: cron thiếu `APP_PORT`

**Triệu chứng:** chạy trong terminal được, cron fail hoặc dùng cổng mặc định sai.

Chẩn đoán:

- Cron chọn shell nào và account nào?
- Environment có `APP_PORT` không, hay chỉ được export trong interactive profile?
- Cron chạy từ CWD nào?
- App có phân biệt missing và empty không?
- Có fallback làm che lỗi?
- Logs/exit status có ghi đúng config error trước khi mở socket không?

Giải pháp: khai báo environment ở job configuration một cách rõ, xác thực trước side effects và test bằng **process environment tương đương cron**. Không source toàn bộ `.bashrc` vào cron như một cách chữa tạm.

## 45. Tình huống B: CI truyền token rỗng nhưng test vẫn PASS

**Triệu chứng:** job có key `APP_TOKEN` nhưng API báo unauthorized. Test chỉ kiểm tra key tồn tại.

Cần:

1. Test missing và present-empty riêng khi launcher hỗ trợ.
2. Test whitespace-only/token format.
3. Không log value trong CI.
4. Tách lỗi secret provider (không truy cập được) khỏi lỗi token invalid.
5. Mock auth service nếu test ứng dụng thật.
6. Bắt job fail trước khi thực hiện hành động có quyền cao.
7. Kiểm tra secret scope của pull-request workflows.

Không thay secret rỗng bằng một token mặc định có quyền thật.

## 46. Tình huống C: `APP_PORT=08` lỗi trong Bash

**Triệu chứng:** Bash arithmetic báo số không hợp lệ hoặc giá trị không như kỳ vọng.

Nếu code đưa trực tiếp `08` vào arithmetic, có thể gặp cú pháp octal. Giải pháp của bài:

1. Validate input string chỉ gồm ASCII decimal.
2. Quy định có nhận leading zeros không.
3. Giới hạn length trước khi chuyển số.
4. Nếu policy không nhận leading zeros, reject `08`.
5. Test `8`, `08`, `0`, `65535`, `65536`, `999999999999...`.
6. Trả lỗi an toàn với code rõ.

Đừng dùng `eval` để “chuyển chuỗi thành số”.

## 47. Tình huống D: PowerShell `APP_DEBUG=false` vẫn bật debug

**Triệu chứng:**

```powershell
if ($env:APP_DEBUG) {
    # debug path
}
```

Vì string `"false"` không rỗng, nhánh có thể chạy. Thay bằng parsing explicit:

```powershell
switch -CaseSensitive ($env:APP_DEBUG) {
    'true'  { $debugEnabled = $true; break }
    'false' { $debugEnabled = $false; break }
    default { throw 'APP_DEBUG must be true or false' }
}
```

Đây là logic parse khi biến bắt buộc; nếu optional, phải áp default cho missing trước `switch` theo policy. Test cả `"TRUE"`, `"1"`, `""`, `$null` và whitespace.

## 48. Tình huống E: CMD đọc giá trị cũ trong block

**Triệu chứng:** batch gán `APP_MODE=prod` trong `(...)` nhưng `echo %APP_MODE%` in giá trị cũ.

Chẩn đoán:

- CMD parse expansion timing.
- Có delayed expansion `!APP_MODE!` không?
- Giá trị config có dấu `!` hoặc `%` từ nguồn không tin cậy?
- Batch có đi qua nhiều `cmd /c` layers không?
- Có thể chuyển validation/logic phức tạp sang PowerShell/native app không?

**Không chỉ bật delayed expansion toàn script** nếu dữ liệu chứa `!`; điều đó có thể làm biến đổi secret/path value.

## 49. Tình huống F: YAML config có `null`, `""` và key thiếu

Một pipeline đọc:

```yaml
port: null
mode: ""
workers: 4
```

và map sang environment strings.

Cần định nghĩa rõ:

- `port: null` sẽ thành unset, empty hay literal `"null"`?
- `mode: ""` có được default hay coi là explicit disable?
- `workers: 4` thành `"4"` hay được giữ kiểu number ở config object?
- Nếu key thiếu, tầng nào tạo default?
- Interpolation có diễn giải `:-` khác `-` không?

Không test chỉ file YAML nguồn: test cả **effective application config** sau merge/parse và process environment sau launcher.

## 50. Quy trình chẩn đoán lỗi cấu hình có hệ thống

```mermaid
flowchart TD
    A["Script/app thất bại hoặc hành vi lạ"] --> B["Xác minh launcher + source precedence"]
    B --> C["Đo state: absent/empty/blank/invalid"]
    C --> D["Đọc contract schema và default policy"]
    D --> E["Tái hiện trong child process không secrets"]
    E --> F["Assert error category, exit code, stdout/stderr"]
    F --> G["Kiểm tra fail-before-side-effects"]
    G --> H["Sửa parser/launcher/config đúng tầng"]
    H --> I["Regression matrix CI theo OS và shell"]
```

### 50.1. Trình tự điều tra tối thiểu

1. Ghi **tên field** lỗi, không ghi value nếu bí mật.
2. Xác định nguồn thắng và trường hợp key bị thiếu/rỗng.
3. Xác định shell/engine version thật.
4. So parser và default policy với spec.
5. Kiểm tra type, domain, conditional dependencies.
6. Tạo ca test nhỏ cô lập bằng dữ liệu giả.
7. Assert status/stderr và không có side effect.
8. Sửa đúng nguồn, validator hoặc precedence layer.
9. Test case hợp lệ và invalid ở cả môi trường liên quan.
10. Đưa regression vào CI, không thay profile/toàn máy tùy tiện.

## 51. Bảng đối chiếu hành vi các shell

| Vấn đề | POSIX/Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Missing vs empty | `${V+x}` hoặc `${V-word}` vs `${V:-word}`. | `$env:V`, provider/API; phụ thuộc version khi empty. | `if defined` thường gộp missing/empty. |
| Default khi unset | `${V-default}`. | Kiểm tra presence/`$null` theo runtime. | `if not defined ... set "V=..."`. |
| Default khi unset/empty | `${V:-default}`. | `IsNullOrEmpty` + policy. | Thường gộp bằng `if not defined`. |
| Whitespace check | `case`/`[:space:]` phụ thuộc locale. | `IsNullOrWhiteSpace` theo .NET. | Cần logic riêng/validator khác. |
| Boolean `"false"` | Là string nonempty. | `[bool]'false'` thường True. | Là text, không tự thành False. |
| Parse integer | Test/case trước arithmetic. | Regex ASCII + `TryParse`/`Parse` invariant. | Cần validation robust ngoài `if defined`. |
| Test process cô lập | `env -i` khi tool hỗ trợ. | Child pwsh/.NET ProcessStartInfo. | CMD launcher/child env, giới hạn empty. |
| Mã lỗi | `$?`, `exit n`. | `exit n`, `$LASTEXITCODE` cho native. | `exit /b n`, `ERRORLEVEL`. |
| Script startup | `.profile`, `.bashrc`, `BASH_ENV` theo mode. | `$PROFILE`, `-NoProfile`. | CMD AutoRun, `/D`. |

Không có một lệnh duy nhất tạo ra **tất cả semantics giống nhau** trên ba shell. Phần portable nhất là **hợp đồng cấu hình + bài test theo từng runtime**.

## 52. Checklist trước khi chấp nhận một thay đổi cấu hình

- [ ] Biết nguồn cấu hình cuối cùng: CLI/env/file/secret/default?
- [ ] Có ghi chính sách khi biến không tồn tại?
- [ ] Có test biến present-empty riêng khi platform hỗ trợ?
- [ ] Có test whitespace-only theo locale/Unicode policy?
- [ ] Có phân biệt invalid string và out-of-range value?
- [ ] Có kiểm tra số âm, số 0, leading zero, chữ số Unicode và số rất dài?
- [ ] Có test enum sai case, typo và trailing whitespace?
- [ ] Có parse string boolean, không dựa vào truthiness?
- [ ] Có ràng buộc liên trường như USE_TLS/TLS_CERT/TLS_KEY?
- [ ] Có từ chối unknown keys/typos khi schema cho phép?
- [ ] Có thông báo lỗi ổn định, không lộ secret?
- [ ] Có exit status nonzero khi validation thất bại?
- [ ] Có tách stdout và stderr khi cần?
- [ ] Có kiểm tra fail-before-side-effects?
- [ ] Có test default áp dụng đúng khi unset và khi empty?
- [ ] Có test precedence giữa CLI/env/config file?
- [ ] Có cô lập environment từng case bằng child process?
- [ ] Có tránh `eval`, `Invoke-Expression`, `source` file không tin cậy?
- [ ] Có dùng executable/path tin cậy thay vì PATH không kiểm soát?
- [ ] Có kiểm tra PowerShell 5.1 vs 7.5 với empty environment?
- [ ] Có test CMD if defined và `%VAR%` trong blocks?
- [ ] Có test trên shell/OS/scheduler/CI thực sự được hỗ trợ?
- [ ] Có tránh log token, env dump và argv chứa secrets?
- [ ] Có giới hạn resource cho fuzz/long-string tests?
- [ ] Có regression suite và báo lỗi rõ cho người triển khai?

## 53. Bài thực hành

### Bài A — Phân biệt ba trạng thái

`APP_PORT` có ba ca: unset, `""`, `"   "`. Viết hợp đồng expected riêng cho required port và giải thích vì sao `-z` không coi chuỗi ba spaces là empty.

### Bài B — Bảng parameter expansion

Điền kết quả `${X-default}`, `${X:-default}`, `${X+present}`, `${X:+present}` khi `X` unset, set empty và set `"hello"`. Dấu `:` thay đổi chính sách nào?

### Bài C — `set -u`

Một script dùng `set -u` rồi đọc `"$API_TOKEN"` ngay đầu. Nếu token unset, điều gì có thể xảy ra? Viết kiểm tra presence tránh tham chiếu unset.

### Bài D — Required khác optional

`APP_MODE` cho default `dev` khi empty, còn `APP_DEBUG` empty là invalid. Vì sao không dùng `${VAR:-default}` cho cả hai?

### Bài E — Whitespace-only

Viết POSIX `case` từ chối token chỉ gồm whitespace, nhưng không in token. Lưu ý khác nhau giữa locale `[:space:]` và .NET Unicode whitespace.

### Bài F — `"false"` là text

Giải thích vì sao `[ -n "$APP_DEBUG" ]` trong shell và `[bool]'false'` trong PowerShell đều không parse đúng boolean. Thiết kế parser với tập values rõ.

### Bài G — Port có số 0 đầu

Giải thích vì sao Bash arithmetic có thể coi `08` là lỗi. Viết validation decimal ASCII trước khi so số, và quyết định policy leading zeros.

### Bài H — Upper/lower boundaries

Test `APP_PORT=1`, `65535`, `0`, `65536`, `-1`, `1e3`. Phân loại theo contract phần 3. Vì sao cần test cả biên hợp lệ và một đơn vị ngoài biên?

### Bài I — Input rất dài

Một giá trị port dài 1000 chữ số. Làm sao validator phải từ chối trước khi chuyển số, tránh overflow và test quá tải shared runner?

### Bài J — Không fallback sai

`APP_MODE=prdo` bị typo. Vì sao không tự đổi thành `dev`? Trong tình huống nào default là hợp lệ?

### Bài K — POSIX validator

Dùng `validate-config.sh` phần 10 để mô tả output/exit cho missing port, empty debug, blank token, valid mode và port tối đa.

### Bài L — Negative test runner

Viết `run_case` chạy child và so exit code mà không bị `set -e` nuốt. Vì sao chỉ so code 64 vẫn chưa đủ?

### Bài M — Fail-before-side-effects

Thiết kế một stub cho bước ghi artifact. Nếu APP_PORT invalid, stub có được gọi không? Cách nào kiểm chứng số lần gọi trong sandbox?

### Bài N — Pipeline che exit status

Một test chạy `validate-config.sh | cat` rồi chỉ xem `$?`. Vì sao có thể báo PASS sai? Nêu cách capture status của validator trực tiếp.

### Bài O — stdout/stderr

Thiết kế contract có `CONFIG_ERROR[missing]`, stdout rỗng khi fail và exit code 64. Làm sao test bảo đảm token giả không lộ trong log?

### Bài P — PowerShell empty environment

Tại sao test `$env:NAME = ''` có thể không tạo present-empty trên Windows PowerShell 5.1 nhưng hành vi được cập nhật trong PowerShell 7.5? Cần xác minh state bằng gì?

### Bài Q — PowerShell regex

Vì sao dùng `[0-9]` thay `\d` nếu chỉ cho ASCII decimal? Vì sao `-cnotin` hữu ích khi enum yêu cầu lowercase?

### Bài R — Pester và process isolation

Một Pester test sửa `$env:APP_PORT` trong cùng runspace rồi quên khôi phục. Điều gì có thể xảy ra với ca test tiếp theo? Khi nào cần tạo child process?

### Bài S — CMD `if defined`

Một batch dùng `if defined APP_TOKEN` rồi cho rằng token hợp lệ. Nêu ít nhất ba dạng invalid mà kiểm tra này bỏ sót. CMD có dễ bảo toàn present-empty không?

### Bài T — CMD delayed expansion

Một cấu hình chứa `!` và `%`. Vì sao bật delayed expansion để đọc biến mới trong block có thể biến đổi dữ liệu? Có nên nối giá trị vào `cmd /c` string không?

### Bài U — File path config

`DATA_DIR=""` làm app ghi vào current directory. Viết test kiểm tra empty/relative/nonexistent/permission denied và giải thích vì sao path validation không chỉ là `Test-Path`.

### Bài V — YAML null/empty

Một file có `port: null`, `mode: ""`, `workers: 4`. Sau khi map sang environment strings, có những trường hợp mất phân biệt nào? Thiết kế effective config assertions.

### Bài W — Biến liên quan nhau

Với `USE_TLS=true`, thiếu `TLS_CERT`, có `TLS_KEY`: tại sao vẫn invalid? Xây một bảng truth cases để kiểm thử đủ combinations.

### Bài X — Case sensitivity

Một job Linux có `APP_PORT` và `app_port`, trong khi job Windows không phân biệt tên key theo cùng cách. Đề xuất naming policy và matrix test portable.

### Bài Y — CI thiếu secrets

Một pull-request pipeline có token rỗng nhưng test vẫn xanh vì fallback. Hãy thiết kế job cô lập không có deploy secrets, validator fail-closed và test không log giá trị nhạy cảm.

### Bài Z — Runbook tổng hợp

Một hệ có Bash Linux cron, PowerShell 7 Windows Task Scheduler và CMD wrapper. Cấu hình đến từ CLI, env, YAML và secret provider. Các lỗi gồm `APP_PORT=08`, `APP_MODE=prdo`, `APP_DEBUG=false` bị hiểu là True, `API_TOKEN=` và `USE_TLS=true` nhưng không có certificate.

Hãy xây kế hoạch:

1. Xác định launcher, shell/engine version và source precedence.
2. Ghi trạng thái key absent, present-empty, whitespace và giá trị sai.
3. Viết contract required/default/validation cho từng trường.
4. Tạo fixtures giả, không dùng production credentials.
5. Dùng child process với environment xác định cho mỗi test.
6. Kiểm tra decimal/boolean/enum/conditional dependencies.
7. Không in token hay dump toàn bộ env.
8. Assert exit code, stderr category, stdout và không có side effects.
9. Test Windows/Linux và CMD/PowerShell/Bash semantics riêng.
10. Sửa đúng tầng launcher/parser/config, không sửa PATH/profiles toàn hệ.
11. Thêm regression matrix, giới hạn fuzz resources và kiểm tra lần triển khai sau.

Giải thích vì sao **chỉ thêm `set -u`**, **chỉ kiểm tra biến tồn tại** hoặc **chỉ dùng default khi lỗi** đều không đủ để tạo một hệ cấu hình an toàn và dễ kiểm thử.

**Kết quả cần đạt:** người học phân biệt được **missing / empty / whitespace / invalid / out-of-range / conflict**, dùng đúng `${VAR-word}`, `${VAR:-word}`, `${VAR+x}`, `${VAR:+word}` và `set -u` trong POSIX/Bash; viết validation string boolean, enum, decimal port và secret không rò dữ liệu; hiểu giới hạn PowerShell/CMD trong biểu diễn empty environment; tạo test process cô lập, kiểm tra exit code cùng stdout/stderr và fail-before-side-effects; xử lý precedence CLI/env/file/secret rõ ràng, chạy regression trên CI/scheduler/container và chẩn đoán cấu hình sai bằng bằng chứng chứ không đoán.
