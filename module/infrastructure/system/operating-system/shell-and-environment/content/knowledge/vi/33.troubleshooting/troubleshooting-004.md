# Kiểm tra một tập biến cần thiết mà không xuất toàn bộ bí mật

## 1. Tình huống: “biến môi trường đã được cấu hình chưa?”

Một job triển khai cần ba biến môi trường: địa chỉ dịch vụ, chế độ chạy và một mã xác thực. Khi job thất bại vì thiếu cấu hình, cách kiểm tra dễ nghĩ tới là:

```sh
# KHÔNG CHẠY trong môi trường có bí mật:
# env
# printenv
# export -p
```

Những lệnh này có thể hiển thị **mọi biến môi trường mà process nhìn thấy**. Bên cạnh những giá trị vô hại như `LANG` hoặc `PATH`, có thể có access token, mật khẩu, chuỗi kết nối cơ sở dữ liệu, khóa dịch vụ và metadata nội bộ. Nếu output được đẩy vào log CI, terminal được chia sẻ hoặc ticket hỗ trợ, một thao tác “debug nhanh” có thể biến thành sự cố lộ dữ liệu.

Bài học thuộc chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu chung của module là nắm shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, tiến trình và khác biệt giữa Bash với PowerShell để viết tự động hóa an toàn, dễ kiểm tra. Tại đây, ta giải quyết một nhiệm vụ hẹp nhưng rất quan trọng: **kiểm tra đúng một danh sách biến bắt buộc, báo tình trạng có/thiếu/không hợp lệ mà không in giá trị nhạy cảm**.

Đây là hướng dẫn phòng ngừa lộ bí mật, không phải phương pháp xác nhận một token thực sự có quyền truy cập dịch vụ. “Biến tồn tại” và “credential sử dụng được” là **hai kết luận khác nhau**.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định rõ **tập tên biến được phép kiểm tra** thay vì liệt kê toàn bộ environment.
- Phân biệt **không được khai báo (*unset*)**, **được khai báo nhưng rỗng**, **có giá trị** và **giá trị không hợp lệ về định dạng**.
- Chỉ hiển thị **trạng thái**, không hiển thị nội dung, tiền tố, hậu tố, chiều dài hay fingerprint của bí mật nếu không cần.
- Viết kiểm tra an toàn trong POSIX `sh`, Bash, PowerShell, CMD/batch và Python.
- Hiểu việc process con **kế thừa environment** và vì sao một biến ở terminal chưa chắc có trong job/container.
- Tránh các đường rò qua `set -x`, `Write-Debug`, logging, exception, arguments, CI job output và artifact.
- Kiểm tra từ xa qua Docker/SSH mà không “dump” môi trường của container hoặc máy chủ.
- Thiết kế exit code, thông điệp lỗi và bảng trạng thái dễ tự động hóa mà không đưa secrets vào log.
- Tạo ca kiểm thử giả lập an toàn, bao gồm trường hợp giá trị chứa khoảng trắng, ký tự đặc biệt hoặc không được export.

### 1.2. Nguyên tắc thao tác

**Kiểm tra những tên đã biết, không khám phá mọi giá trị.** Một lệnh chẩn đoán tốt có dạng:

```text
service_endpoint: PRESENT
runtime_mode: PRESENT
service_credential: MISSING
configuration_check: FAILED
```

Các nhãn trên là **bí danh nghiệp vụ đã được duyệt**, không phải nội dung biến. Đầu ra không có mật khẩu, token hoặc URL có embedded credentials.

Đừng biến một bài kiểm tra thiếu cấu hình thành một bộ phận hiển thị secrets; điều cần biết để sửa lỗi thường chỉ là **biến nào cần bổ sung và vì sao process hiện tại không nhìn thấy nó**.

## 2. Environment thuộc về từng tiến trình, không phải một kho bí mật toàn cục

Biến môi trường là những cặp **tên → giá trị** gắn với môi trường của một tiến trình. Khi một process tạo process con, nó có thể truyền một tập environment mới hoặc cho con kế thừa môi trường hiện có. Environment **không** phải bảng key/value toàn hệ thống mà mọi process đều thấy giống nhau.

### 2.1. Sơ đồ đường đi của biến

```mermaid
flowchart TD
    A["Secret manager / cấu hình người vận hành"] --> B["Launcher hoặc CI runner"]
    B --> C["Process cha: shell / ứng dụng"]
    C --> D{"Biến có được truyền vào child?"}
    D -->|"Có"| E["Process con nhìn thấy tên và giá trị"]
    D -->|"Không"| F["Process con không có biến đó"]
    E --> G["Kiểm tra đúng tên biến"]
    F --> G
    G --> H["Chỉ xuất trạng thái: PRESENT / EMPTY / MISSING"]
    H --> I["Exit code + thông tin chẩn đoán tối thiểu"]
```

**Chẩn đoán phải chạy trong ngữ cảnh của process cần sửa.** Việc bạn gõ `echo "$TOKEN"` trong terminal cá nhân không chứng minh một dịch vụ do systemd, Task Scheduler, container hoặc CI runner khởi chạy đã nhận biến đó.

### 2.2. Biến shell khác với environment được export

Trong một shell POSIX/Bash:

```sh
LOCAL_ONLY=example
export EXPORTED_VALUE=example
```

`LOCAL_ONLY` là biến của shell; `EXPORTED_VALUE` được đánh dấu để truyền tới process con khi shell gọi chương trình theo cách thông thường.

Một shell có thể biết giá trị `LOCAL_ONLY`, nhưng một Python/Node process con thường **không nhận** nó nếu chưa được export. Bởi vậy, kiểm tra **trong shell** và kiểm tra **trong chương trình thực sự sử dụng biến** có thể cho kết quả khác.

### 2.3. Một process không tự thấy thay đổi của process khác

Nếu một shell đã khởi động job rồi bạn sửa environment trong terminal khác, job đang chạy thường **không nhận cập nhật ấy**. Một process con cũng không thể “export ngược” environment vào shell cha sau khi nó kết thúc.

Muốn biến mới được sử dụng, cần **cấu hình launcher** và khởi động lại/reload tiến trình theo cơ chế của dịch vụ khi phù hợp. Không cố chữa bằng cách dump mọi biến rồi sao chép thủ công secrets vào terminal.

### 2.4. Môi trường Windows và Unix không giống hoàn toàn

| Đặc điểm | Unix/POSIX shell | Windows/PowerShell/CMD |
| --- | --- | --- |
| Dạng tham chiếu thường dùng | `$NAME` hoặc `${NAME}` | PowerShell `$env:NAME`; CMD `%NAME%` |
| Phân biệt hoa/thường tên biến | Thông thường có | Windows thường so sánh tên environment không phân biệt hoa/thường |
| Truyền cho child | Biến đã `export` | Environment block của process/launcher |
| Phân biệt unset và empty | Shell có parameter expansion thích hợp | API môi trường/runtime có thể biểu diễn empty khác nhau |
| Startup/profile | Interactive/login/noninteractive khác nhau | Process/User/Machine scopes và startup host khác nhau |
| Cách kiểm tra bí mật | Kiểm tra trạng thái, không in giá trị | Tương tự; tránh `Get-ChildItem Env:` toàn bộ |

**Không dựa vào một case-sensitivity rule duy nhất** khi đem script qua Linux, macOS, Windows và container.

## 3. Định nghĩa chính xác “biến bắt buộc” trước khi viết lệnh

Điều quan trọng hơn cú pháp là **hợp đồng kiểm tra**. Một service có thể cần ba loại biến khác nhau:

| Loại | Ví dụ tên | Điều kiện tối thiểu | Có nên in giá trị? |
| --- | --- | --- | --- |
| Credential | `SERVICE_TOKEN` | Tồn tại, thường không rỗng | **Không** |
| Endpoint | `SERVICE_URL` | Tồn tại, URL phù hợp chính sách | Không in raw URL nếu có query/credentials |
| Mode | `APP_MODE` | Một trong `dev`, `test`, `prod` | Chỉ in nếu được duyệt, tốt nhất in trạng thái |
| Path | `WORK_DIR` | Tồn tại, thuộc root được phép, quyền phù hợp | Có thể nhạy cảm; không in tùy tiện |
| Boolean flag | `FEATURE_ENABLED` | `true` hoặc `false` theo contract | Có thể in trạng thái `VALID/INVALID` |
| Optional setting | `HTTP_PROXY` | Có thể không tồn tại | Không coi thiếu là lỗi nếu optional |

### 3.1. Bộ trạng thái gợi ý

Một kiểm tra có thể tạo trạng thái:

- **MISSING:** chưa có tên biến trong environment ở ngữ cảnh đang chạy.
- **EMPTY:** tên có nhưng giá trị rỗng (trong runtime phân biệt được).
- **PRESENT:** tên có và giá trị không rỗng.
- **INVALID:** có giá trị nhưng không đạt quy tắc định dạng/miền giá trị.
- **UNVERIFIED:** chưa xác minh được do lỗi API, quyền, launcher hoặc môi trường không hỗ trợ phân biệt.

Đối với biến credential, **PRESENT không đồng nghĩa AUTHENTICATED**. Việc thử xác thực thật qua network có thể cần một bước riêng với quyền, timeout và logging an toàn.

### 3.2. Empty khác whitespace

Giá trị `""` (zero-length string) và `"  "` (hai dấu cách) không giống nhau. Có ứng dụng xem whitespace-only là không hợp lệ, có ứng dụng lại cho phép khoảng trắng như dữ liệu.

Đừng tùy tiện **trim secret rồi in nó để kiểm tra**. Nếu policy yêu cầu “nonblank”, tính toán điều kiện trong bộ nhớ và chỉ báo `INVALID`; phải cẩn thận với Unicode whitespace và quy tắc của ngôn ngữ đích.

### 3.3. Tập tên biến phải được giới hạn

Danh sách kiểm tra nên là **allowlist do nhóm vận hành định nghĩa**:

```text
required:
  - SERVICE_TOKEN
  - SERVICE_URL
  - APP_MODE
optional:
  - LOG_LEVEL
```

Đây là ví dụ minh họa, không phải file cần tạo. Tránh quét tất cả tên rồi in danh sách “biến trông giống password/token”, vì ngay tên biến cũng có thể tiết lộ công nghệ hoặc topology nội bộ.

### 3.4. Quyết định trước format kết quả

Nếu script được CI dùng làm gate, hãy quy định:

1. In **tối đa những nhãn đã được duyệt**.
2. Trả **exit 0 khi tất cả yêu cầu đạt**.
3. Trả **mã nonzero cố định** khi thiếu hoặc invalid.
4. Không đưa secret vào stdout, stderr, exception, command line hoặc artifact.
5. Nếu không phân biệt được MISSING và EMPTY, **báo rõ giới hạn** chứ không đoán.

### 3.5. Không biến log thành nguồn xác thực

Một dòng `SERVICE_TOKEN: PRESENT` chỉ chứng minh “có một giá trị dưới tên đó tại thời điểm kiểm tra”. Token vẫn có thể **hết hạn, sai scope, bị revoke hoặc trỏ sang sai môi trường**.

Khi cần xác minh hiệu lực, gọi một endpoint kiểm tra an toàn bằng client **không in credential, không nhúng vào URL hoặc command-line arguments** và phân loại lỗi kết nối, lỗi auth và lỗi server riêng. Không nhập credential vào công cụ debug chỉ để thử tùy tiện.

## 4. POSIX `sh`: kiểm tra tên cố định mà không in giá trị

Trong POSIX shell, parameter expansion cung cấp cách kiểm tra **tên có được đặt hay chưa** mà không phải liệt kê toàn bộ environment.

### 4.1. Hai phép thử cơ bản

Với một tên biến **cố định**:

```sh
# Nếu biến chưa đặt: kết quả rỗng.
# Nếu đã đặt, kể cả là chuỗi rỗng: kết quả x.
[ "${SERVICE_TOKEN+x}" = x ]

# Nếu biến có giá trị ít nhất một ký tự: điều kiện đúng.
[ -n "${SERVICE_TOKEN-}" ]
```

Giải thích:

- `${SERVICE_TOKEN+x}` trả literal `x` nếu tên đã được **set** trong shell, kể cả khi giá trị rỗng.
- `${SERVICE_TOKEN-}` trả giá trị nếu tên đã được set; nếu unset thì trả chuỗi rỗng **mà không gây lỗi vì `set -u`**.
- Các biểu thức trên có thể được dùng **trong điều kiện**, không cần in hay lưu giá trị thật ra log.
- `[ -n ... ]` chỉ kiểm tra **độ dài khác không**, không chứng minh giá trị hợp lệ.

Đừng viết một `echo "SERVICE_TOKEN=$SERVICE_TOKEN"` trước phép thử chỉ để biết nó có tồn tại hay không.

### 4.2. Mẫu đầy đủ cho ba tên đã biết

Ví dụ dưới là **POSIX sh script**. Nó không ghi giá trị của bất kỳ biến nào ra output. Hai tên đầu được coi là có thể chứa dữ liệu nhạy cảm; `APP_MODE` được kiểm tra thuộc một miền cho phép.

```sh
#!/bin/sh
# Chạy như script riêng, không source vào shell đang làm việc.
# Không chạy với shell tracing (-x).
set -u

failed=0

if [ "${SERVICE_TOKEN+x}" != x ]; then
    printf 'service_credential: MISSING\n' >&2
    failed=1
elif [ -z "$SERVICE_TOKEN" ]; then
    printf 'service_credential: EMPTY\n' >&2
    failed=1
else
    printf 'service_credential: PRESENT\n'
fi

if [ "${SERVICE_URL+x}" != x ]; then
    printf 'service_endpoint: MISSING\n' >&2
    failed=1
elif [ -z "$SERVICE_URL" ]; then
    printf 'service_endpoint: EMPTY\n' >&2
    failed=1
else
    printf 'service_endpoint: PRESENT\n'
fi

if [ "${APP_MODE+x}" != x ]; then
    printf 'runtime_mode: MISSING\n' >&2
    failed=1
else
    case "$APP_MODE" in
        dev|test|prod)
            printf 'runtime_mode: VALID\n'
            ;;
        *)
            printf 'runtime_mode: INVALID\n' >&2
            failed=1
            ;;
    esac
fi

if [ "$failed" -ne 0 ]; then
    printf 'configuration_check: FAILED\n' >&2
    exit 2
fi

printf 'configuration_check: PASSED\n'
exit 0
```

**Quan sát bảo mật:**

1. Output chỉ chứa **nhãn cố định** và **trạng thái**, không chứa chuỗi token hoặc URL.
2. Script dùng `set -u` nhưng không đọc biến chưa set nhờ kiểm tra `${NAME+x}` trước.
3. `case` đọc giá trị `APP_MODE` trong bộ nhớ nhưng chỉ xuất trạng thái; không in input sai ra stderr.
4. `failed=1` tích lũy lỗi để báo **tất cả tên cần sửa**, không dừng ngay ở biến đầu tiên.
5. Mã `2` là **quy ước ví dụ** của script, không phải một mã lỗi chuẩn chung cho mọi phần mềm.

Một URL có thể “PRESENT” nhưng không hợp lệ; ở ví dụ này ta **chỉ** kiểm tra URL tồn tại và không rỗng, chưa parse scheme/host. Nếu contract cần URL hợp lệ, bổ sung bước kiểm tra trong chương trình ứng dụng có API URL parser.

### 4.3. Vì sao không chọn `set -x` để chẩn đoán?

Shell tracing có thể in **câu lệnh sau khi parameter expansion**. Một điều kiện nhìn vô hại:

```sh
# KHÔNG bật tracing khi xử lý secrets:
# set -x
# [ -z "$SERVICE_TOKEN" ]
```

có thể khiến nội dung `SERVICE_TOKEN` hiện trong dòng trace trên stderr. **Ngay cả khi script không có `echo`**, giá trị vẫn có thể bị lộ bởi trace.

Đối với script bí mật, hãy bảo đảm tracing không được bật **trước lúc truy cập biến**, không chạy bằng `sh -x`, không bật `set -x` trong wrapper/CI step và không đưa biểu thức có secret qua chế độ verbose tương tự. Tắt tracing sau khi đã lộ dữ liệu **không xóa được log đã ghi**.

### 4.4. Lỗi của `set -u` với biến unset

Đoạn:

```sh
#!/bin/sh
set -u
# KHÔNG AN TOÀN VỀ ĐỘ BỀN: script có thể dừng nếu chưa đặt.
# if [ -z "$SERVICE_TOKEN" ]; then ...; fi
```

trong trường hợp biến unset có thể gây lỗi expansion và dừng **trước khi script in trạng thái an toàn**. Dùng `${SERVICE_TOKEN-}` hoặc kiểm tra set với `${SERVICE_TOKEN+x}` trước.

Không đưa nội dung token vào phần message của `${VAR:?message}` do lập trình viên tạo; tốt nhất dùng message tĩnh, không kèm giá trị hay input thô.

### 4.5. `${VAR?}` và `${VAR:?}` khác nhau

Trong POSIX shell parameter expansion:

- `${VAR?message}` phát sinh lỗi nếu biến **unset**.
- `${VAR:?message}` phát sinh lỗi nếu biến **unset hoặc rỗng**.
- `${VAR+x}` kiểm tra trạng thái **đã được set** mà không trả giá trị.

Các phép kiểm tra ngắn gọn hữu ích khi script chỉ cần fail-fast, nhưng một bài chẩn đoán cần **liệt kê nhiều biến** và phân biệt MISSING/EMPTY thường nên dùng `if/elif` rõ như trên.

### 4.6. Đây là kiểm tra trong shell, không tự bảo đảm biến đã export

Nếu bạn **source** script này vào một shell interactive, nó có thể nhìn thấy biến shell chưa export. Một executable được gọi sau đó **có thể không kế thừa biến ấy**.

Vì vậy:

- Đối với **biến environment mà service phải nhận**, chạy script như **một process con thực sự** trong cùng launcher/context với service.
- Đối với library function được source, cần kiểm tra export status riêng hoặc yêu cầu launcher thực thi một child probe.
- Không đánh đồng “shell hiện tại biết biến” với “mọi ứng dụng sẽ nhận biến”.

## 5. Bash: kiểm tra nhiều tên qua allowlist mà không dùng `eval`

Bash có các tính năng hỗ trợ danh sách như arrays và phép kiểm tra sự tồn tại của tên biến. Dùng một **allowlist cố định** thì code có thể mở rộng mà không phải viết lặp 20 khối `if`.

### 5.1. `[[ -v name ]]` và indirect parameter expansion

Trên Bash hỗ trợ `[[ -v ]]` (ví dụ Bash 4.2 trở lên), `[[ -v VAR ]]` kiểm tra biến tồn tại. Cú pháp indirect expansion `${!name}` có thể lấy **giá trị của biến được đặt tên trong `name`**.

Ví dụ:

```bash
#!/usr/bin/env bash
set -u

name='SERVICE_TOKEN'  # Literal từ allowlist, không lấy từ user.

if [[ ! -v "$name" ]]; then
    printf 'service_credential: MISSING\n' >&2
elif [[ -z "${!name}" ]]; then
    printf 'service_credential: EMPTY\n' >&2
else
    printf 'service_credential: PRESENT\n'
fi
```

**Giới hạn:** kiểm tra `[[ -v ]]` là kiểm tra **biến của Bash hiện tại**. Vì thế, script nên được **thực thi như process riêng**, không source vào shell cha nếu mục tiêu là xác nhận biến đã được export cho chương trình con.

**Không dùng tên biến tùy ý từ bên ngoài** với indirect expansion, `eval` hoặc tham chiếu kiểu array subscript. Trong ngữ cảnh này danh sách tên là **literal do developer kiểm soát** và chỉ gồm identifiers đơn giản.

### 5.2. Một vòng kiểm tra giữ tên và nhãn tách riêng

```bash
#!/usr/bin/env bash
set -u
# Bash >= 4.2. Không bật xtrace khi kiểm tra.

required_names=(SERVICE_TOKEN SERVICE_URL)
public_labels=(service_credential service_endpoint)
failed=0

for i in "${!required_names[@]}"; do
    name="${required_names[i]}"
    label="${public_labels[i]}"

    if [[ ! -v "$name" ]]; then
        printf '%s: MISSING\n' "$label" >&2
        failed=1
    elif [[ -z "${!name}" ]]; then
        printf '%s: EMPTY\n' "$label" >&2
        failed=1
    else
        printf '%s: PRESENT\n' "$label"
    fi
done

if (( failed )); then
    printf 'configuration_check: FAILED\n' >&2
    exit 2
fi

printf 'configuration_check: PASSED\n'
```

Hai mảng `required_names` và `public_labels` tương ứng từng vị trí. Trong môi trường production có thể dùng một cấu trúc mapping được review, nhưng **không lấy list từ user request rồi tự động truy vấn mọi tên biến**.

### 5.3. Độ tương thích Bash và POSIX

`[[ ... ]]`, indexed arrays, `${!name}` và `(( ... ))` là cú pháp Bash, **không phải POSIX sh phổ quát**. macOS mặc định ở nhiều phiên bản có Bash 3.2; nếu cần tương thích như vậy, dùng ví dụ **POSIX sh ở phần 4** hoặc chọn runtime Bash đủ mới một cách có chủ đích.

Không đổi shebang từ `#!/usr/bin/env bash` sang `#!/bin/sh` mà giữ nguyên array syntax.

### 5.4. Tên biến động không cần `eval`

Đừng dùng mẫu:

```bash
# KHÔNG DÙNG:
# eval "printf '%s\n' \$$name"
```

Nó vừa tạo một vòng parse mới, vừa dễ in nguyên secret. Nếu cần đọc một tên **đã có trong allowlist**, Bash indirect expansion (chỉ dùng trong phép thử) hoặc gọi API environment của ngôn ngữ ứng dụng là đủ.

### 5.5. Kiểm tra `whitespace-only`

Với một số cấu hình nonsecret, policy có thể yêu cầu giá trị không chỉ gồm khoảng trắng. **Không dùng `echo` để nhìn thử credential**. Với secrets, trước hết cân nhắc việc trim có phù hợp không: dấu cách có thể là ký tự hợp lệ trong secret của một số hệ thống.

Nếu cần kiểm tra tính hợp lệ của một value, thực hiện **in-memory validation** rồi chỉ trả `VALID/INVALID`. Tránh viết regex validation lên output của `env`/`printenv` đưa vào log hoặc file tạm.

## 6. Chứng minh biến thực sự tới process con: đừng chỉ kiểm tra trong shell

Một lỗi điển hình: biến xuất hiện trong shell hiện tại, nhưng chương trình Java/Python/Node không nhìn thấy vì nó **chưa được export** hoặc launcher cung cấp environment khác.

### 6.1. Thử nghiệm an toàn trên biến demo

**Không dùng token thật.** Trong Bash:

```bash
#!/usr/bin/env bash
set -u

DEMO_LOCAL_ONLY=local
export DEMO_EXPORTED=visible_to_child

printf 'Shell variable present: '
if [[ -v DEMO_LOCAL_ONLY ]]; then
    printf 'YES\n'
else
    printf 'NO\n'
fi

# Một process con chỉ biết environment đã được export.
python3 -c '
import os
print("child sees DEMO_LOCAL_ONLY:", "DEMO_LOCAL_ONLY" in os.environ)
print("child sees DEMO_EXPORTED:", "DEMO_EXPORTED" in os.environ)
'
```

Kết quả dự kiến khi script được chạy trong môi trường sạch và Python 3 sẵn có:

```text
Shell variable present: YES
child sees DEMO_LOCAL_ONLY: False
child sees DEMO_EXPORTED: True
```

Ví dụ này chỉ kiểm tra **tên demo**, không in giá trị của bất kỳ biến nào. Nếu biến `DEMO_LOCAL_ONLY` đã được export từ môi trường cha trước khi script bắt đầu, việc gán lại nó không nhất thiết xóa **export attribute**. Vì vậy, chạy trong một shell riêng/sạch hoặc dùng tên demo duy nhất nếu muốn quan sát đúng sự khác biệt.

### 6.2. Child environment có thể bị launcher thay thế

Một ứng dụng có thể tự tạo process con với **custom environment** thay vì kế thừa mặc định. Kể cả bạn đã export trong shell cha, wrapper có thể bỏ hoặc override biến khi gọi:

- Python `subprocess.run(..., env=custom_mapping)`.
- Node `spawn(..., {env: customObject})`.
- .NET `ProcessStartInfo.Environment`.
- Docker/Compose/Kubernetes với environment riêng cho container.
- systemd, Task Scheduler hoặc supervisor với cấu hình service riêng.

Muốn chẩn đoán đúng, hãy chạy probe **cùng launcher và cùng context** với chương trình thật, không sửa code service để in ra toàn bộ environment.

### 6.3. Không phân tích danh sách environment bằng cách dump

Mẫu dễ sai:

```sh
# KHÔNG NÊN:
# env | grep TOKEN
# printenv | sort
# set | grep -E '(KEY|PASSWORD)'
```

Ngay cả khi mục tiêu là tìm tên, output có thể chứa **nguyên giá trị** hoặc đi qua những bộ thu log ngoài ý muốn. Một lệnh `env | grep NAME` cũng đã đưa **toàn bộ environment** qua pipe cho `grep`, thay vì chỉ kiểm tra tên được phép.

Ưu tiên kiểm tra trực tiếp từng biến như phần 4–5, hoặc hỏi environment API bằng **đúng danh sách tên**, rồi chỉ in trạng thái.

## 7. PowerShell: kiểm tra đúng tên qua Environment API

Trong PowerShell, biến môi trường có thể được truy cập bằng `$env:NAME`, qua provider `Env:` hoặc qua API `System.Environment` của .NET. Khi chẩn đoán secrets, dùng **API lấy đúng một tên biến** là lựa chọn rõ ràng vì không phải liệt kê cả provider.

### 7.1. `GetEnvironmentVariable` và phạm vi `Process`

```powershell
$name = 'SERVICE_TOKEN'
$value = [System.Environment]::GetEnvironmentVariable(
    $name,
    [System.EnvironmentVariableTarget]::Process
)

if ($null -eq $value) {
    Write-Output 'service_credential: MISSING'
}
elseif ($value.Length -eq 0) {
    Write-Output 'service_credential: EMPTY'
}
else {
    Write-Output 'service_credential: PRESENT'
}

$value = $null
```

Lệnh đọc giá trị vào biến **trong bộ nhớ** để thực hiện phép thử. Nó **không in giá trị**. Việc đặt `$value = $null` chỉ bỏ tham chiếu trong scope; **không bảo đảm xóa sạch mọi bản sao secret trong RAM**, environment block hoặc garbage-collected memory.

Trong các runtime hỗ trợ phân biệt, `$null` thường tương ứng biến vắng mặt, còn chuỗi rỗng có `Length = 0`. Tuy nhiên, **cách lưu/đặt một biến rỗng** thay đổi theo phiên bản PowerShell, .NET và hệ điều hành. Nếu API/runtime không bảo toàn được empty variable, không thể coi báo cáo MISSING là bằng chứng rằng người vận hành chưa từng set biến thành chuỗi rỗng.

### 7.2. Mẫu kiểm tra nhiều tên, không đọc toàn bộ Env:

```powershell
# Chạy thành một script độc lập trong process cần chẩn đoán.
$required = @(
    @{ Name = 'SERVICE_TOKEN'; Label = 'service_credential' },
    @{ Name = 'SERVICE_URL';   Label = 'service_endpoint' }
)

$failed = $false

foreach ($item in $required) {
    $name = [string]$item.Name
    $label = [string]$item.Label
    $value = [Environment]::GetEnvironmentVariable(
        $name,
        [EnvironmentVariableTarget]::Process
    )

    if ($null -eq $value) {
        Write-Output ("{0}: MISSING" -f $label)
        $failed = $true
    }
    elseif ($value.Length -eq 0) {
        Write-Output ("{0}: EMPTY" -f $label)
        $failed = $true
    }
    else {
        Write-Output ("{0}: PRESENT" -f $label)
    }

    $value = $null
}

$mode = [Environment]::GetEnvironmentVariable(
    'APP_MODE', [EnvironmentVariableTarget]::Process
)

if ($null -eq $mode) {
    Write-Output 'runtime_mode: MISSING'
    $failed = $true
}
elseif (@('dev', 'test', 'prod') -ccontains $mode) {
    Write-Output 'runtime_mode: VALID'
}
else {
    Write-Output 'runtime_mode: INVALID'
    $failed = $true
}

if ($failed) {
    Write-Output 'configuration_check: FAILED'
    exit 2
}

Write-Output 'configuration_check: PASSED'
exit 0
```

**Điểm đáng chú ý:**

- `$required` chứa hai **tên cố định** và hai **nhãn công khai**, không chứa giá trị.
- Không dùng `Get-ChildItem Env:`, `dir Env:`, `Get-Item Env:SERVICE_TOKEN` hoặc biểu thức in `$env:SERVICE_TOKEN`.
- `-ccontains` kiểm tra miền giá trị **phân biệt hoa/thường** cho `APP_MODE` trong ví dụ. Đây là policy do ứng dụng đặt, khác với cách OS so sánh **tên biến environment**.
- Exit code được đặt rõ ở cuối script; dòng `Write-Output` không chứa secret.

### 7.3. Scope Process, User, Machine không thay thế cho nhau

Trên Windows, PowerShell/.NET có thể truy cập environment ở những phạm vi lưu cấu hình như User hoặc Machine. Nhưng **service đang chạy** sử dụng environment của **process cụ thể**, không tự đồng bộ tức thời mọi thay đổi trong registry hoặc profile người dùng.

Khi xác minh “ứng dụng hiện tại nhận được biến chưa?”, hãy dùng **Process scope**, chạy trong đúng ngữ cảnh ứng dụng/launcher. Việc giá trị được lưu trong User/Machine scope **không bảo đảm** một process đã chạy trước đó hoặc chạy bằng service account khác nhìn thấy giá trị.

### 7.4. Khác biệt tên biến và giá trị rỗng trên Windows

Trên Windows, việc tra cứu environment thường **không phân biệt hoa/thường** ở tên biến, còn Unix thường phân biệt. Một số phiên bản PowerShell khi gán `$env:NAME = ''` có thể xử lý như unset, trong khi runtime khác có thể giữ giá trị rỗng.

Vì vậy, **đừng dựa vào một mẹo “set empty rồi check” không kiểm tra phiên bản**, và khi phát hiện MISSING hãy xem cả cách launcher truyền biến — không chỉ logic kiểm tra.

### 7.5. Những lệnh PowerShell nên tránh khi có secrets

```powershell
# KHÔNG CHẠY trong terminal/log có bí mật:
# Get-ChildItem Env:
# Get-Item Env:SERVICE_TOKEN
# $env:SERVICE_TOKEN
# [Environment]::GetEnvironmentVariables()
# Get-ChildItem Env: | Out-File diagnostic.txt
```

`Get-ChildItem Env:` liệt kê các biến cùng giá trị. `Get-Item Env:SERVICE_TOKEN` có thể hiển thị giá trị dưới dạng object property. Dù bạn chỉ xem bằng mắt, transcript, screen sharing hoặc CI log có thể ghi lại nội dung.

Nếu cần chẩn đoán PowerShell, đừng dùng `Format-List *` hoặc output object chứa secret rồi hy vọng formatter sẽ tự redact. **Tạo object trạng thái mới** chỉ chứa nhãn và trạng thái.

### 7.6. Tracing và transcript

PowerShell có những cơ chế logging như transcript, verbose/debug streams và script/block logging tùy cấu hình tổ chức. Một lệnh xử lý secret có thể bị ghi lại theo cơ chế host hoặc auditing; **việc không gọi `Write-Output $secret` không bảo đảm tuyệt đối không có bản sao ở log của môi trường**.

Thiết kế chẩn đoán nên hạn chế việc tạo command line chứa giá trị, tránh verbose/debug hiển thị dữ liệu, và tuân thủ chính sách logging/secrets của tổ chức. Không tự tắt audit hệ thống để “làm biến mất bằng chứng”; thay vào đó giảm việc đưa bí mật vào những vị trí dễ bị ghi lại.

## 8. CMD/batch: kiểm tra `if defined` thay vì in `set`

CMD vẫn được dùng trong script cũ hoặc CI trên Windows. Nó có cú pháp expansion khác Bash/PowerShell và giới hạn khi phân biệt biến đã set nhưng rỗng.

### 8.1. Một batch script chỉ in status

```bat
@echo off
setlocal DisableDelayedExpansion
set "FAILED=0"

if defined SERVICE_TOKEN (
    echo service_credential: PRESENT
) else (
    echo service_credential: MISSING_OR_EMPTY
    set "FAILED=1"
)

if defined SERVICE_URL (
    echo service_endpoint: PRESENT
) else (
    echo service_endpoint: MISSING_OR_EMPTY
    set "FAILED=1"
)

if "%FAILED%"=="0" (
    echo configuration_check: PASSED
) else (
    echo configuration_check: FAILED
)

endlocal & exit /b %FAILED%
```

**Chú ý kỹ thuật:** Trong một parenthesized block, CMD có thể **mở rộng `%VAR%` khi toàn block được parse**. Ví dụ trên đặt/đọc `%FAILED%` ở các block tách biệt để tránh một số trường hợp mở rộng biến sai theo thời điểm, nhưng cần đặc biệt kiểm tra batch thực tế khi thêm vòng lặp/nesting.

**Quan trọng hơn:** `if defined NAME` trong batch kiểm tra theo ngữ nghĩa CMD, và khi `set "NAME="` thì biến thường bị **unset**. Không thể kết luận nó phân biệt được một môi trường rỗng với biến vắng mặt giống mọi API Unix; vì thế output nói rõ `MISSING_OR_EMPTY`.

### 8.2. Không dùng `set NAME` để kiểm tra presence

```bat
@echo off
rem KHÔNG DÙNG:
rem set SERVICE_TOKEN
rem echo %SERVICE_TOKEN%
```

Lệnh `set SERVICE_TOKEN` có thể **in toàn bộ giá trị** của những biến có tên bắt đầu bằng chuỗi ấy. Nó còn có thể match nhiều tên biến hơn dự kiến. Không dùng nó để debug secrets.

### 8.3. Vì sao tắt delayed expansion trong ví dụ?

Delayed expansion xử lý cú pháp `!NAME!` ở thời điểm khác và có thể làm thay đổi cách CMD diễn giải strings chứa dấu `!`. Mẫu kiểm tra ở phần này **không cần mở rộng giá trị secret** nên giữ `DisableDelayedExpansion` là một lựa chọn ít rủi ro hơn.

Điều này không có nghĩa `setlocal DisableDelayedExpansion` là một sandbox bảo mật hay sửa mọi vấn đề quote của batch. Nếu yêu cầu phân biệt MISSING/EMPTY hoặc có biến Unicode phức tạp, **PowerShell/.NET hoặc ứng dụng có environment API rõ** thường phù hợp hơn.

### 8.4. Batch không nên trả nguyên giá trị qua exit code

Exit code chỉ là trạng thái process, không dùng để mã hóa giá trị bí mật. Script `exit /b 0` nếu đạt hoặc `exit /b 1` nếu thiếu giúp CI kiểm tra mà **không cần biết credential là gì**.

Trong bài toán có nhiều lỗi cấu hình, in nhãn `credential: MISSING_OR_EMPTY` và `endpoint: PRESENT` đủ để vận hành biết cần xử lý gì.

## 9. Python: dùng `os.environ` với danh sách tên định trước

Trong Python, `os.environ` cung cấp mapping environment của **process Python hiện tại**. Có thể kiểm tra `name in os.environ` để phân biệt **tên không tồn tại** với **giá trị rỗng**, trong phạm vi mà OS/runtime hỗ trợ biểu diễn empty.

### 9.1. Hàm trả trạng thái, không trả giá trị secret

```python
import os

REQUIRED = {
    "SERVICE_TOKEN": "service_credential",
    "SERVICE_URL": "service_endpoint",
}

def state_of(name: str) -> str:
    if name not in os.environ:
        return "MISSING"
    if os.environ[name] == "":
        return "EMPTY"
    return "PRESENT"

failed = False
for name, public_label in REQUIRED.items():
    state = state_of(name)
    print(f"{public_label}: {state}")
    if state != "PRESENT":
        failed = True

mode = os.environ.get("APP_MODE")
if mode is None:
    mode_status = "MISSING"
elif mode in {"dev", "test", "prod"}:
    mode_status = "VALID"
else:
    mode_status = "INVALID"

print(f"runtime_mode: {mode_status}")
if mode_status != "VALID":
    failed = True

print("configuration_check:", "FAILED" if failed else "PASSED")
raise SystemExit(2 if failed else 0)
```

**Hợp đồng:** chương trình chỉ xuất **nhãn và trạng thái**. Nó không xuất nội dung secret, không cần `dict(os.environ)` hay `os.environ.items()`. Dù `state_of` đọc giá trị, nó chỉ dùng để so sánh với chuỗi rỗng.

### 9.2. Đừng dump `os.environ` trong exception/report

Các mẫu nguy hiểm khi chẩn đoán:

```python
# KHÔNG CHẠY khi có bí mật:
# print(dict(os.environ))
# logger.debug("Environment: %r", os.environ)
# json.dump(dict(os.environ), open("env-debug.json", "w"))
```

Chúng có thể lưu credentials vào stdout, log aggregator, artifact trên CI hoặc file được backup. Chỉ thêm một lớp `base64`, mã hóa URL hay `repr` **không phải redaction**.

### 9.3. Application-level validation khác shell-level probe

Nếu một service Python đọc trực tiếp biến môi trường, tốt nhất validate **ngay tại startup của service**, trong chính process đó. Một Bash wrapper có thể kiểm tra thành công nhưng service được khởi chạy qua launcher khác, custom env hoặc sandbox vẫn không nhận giá trị.

Ngược lại, nếu script Bash là chủ thể dùng environment để gọi CLI, kiểm tra trước trong shell có thể giúp fail-fast. **Đặt probe sát consumer** là chiến lược giảm nhầm ngữ cảnh.

### 9.4. Không dùng secrets thật trong unit test

Unit test nên tạo **môi trường giả lập** (mapping) rồi gọi hàm thuần kiểm tra trạng thái. Không cần gọi `printenv` hoặc dùng token production chỉ để test MISSING/PRESENT.

Phần thực hành sẽ tách logic `check_required(env_mapping)` khỏi môi trường OS, để test bằng dictionary demo không chứa secrets thật.

## 10. Node.js và .NET: kiểm tra qua API của chính ứng dụng

Nếu ứng dụng tiêu thụ biến môi trường trực tiếp, nơi có thông tin đúng nhất là **startup validation trong process ứng dụng**. Điều này tránh trường hợp một script shell ở bên ngoài có environment khác.

### 10.1. Node.js: `process.env` theo danh sách được phép

```javascript
// Node.js: không in process.env ra log.
const required = [
  ['SERVICE_TOKEN', 'service_credential'],
  ['SERVICE_URL', 'service_endpoint'],
];

let failed = false;

for (const [name, label] of required) {
  const exists = Object.prototype.hasOwnProperty.call(
    process.env, name
  );

  let state;
  if (!exists) {
    state = 'MISSING';
  } else if (process.env[name] === '') {
    state = 'EMPTY';
  } else {
    state = 'PRESENT';
  }

  console.log(label + ': ' + state);
  if (state !== 'PRESENT') failed = true;
}

const mode = process.env.APP_MODE;
const modeState = mode === undefined
  ? 'MISSING'
  : ['dev', 'test', 'prod'].includes(mode) ? 'VALID' : 'INVALID';

console.log('runtime_mode: ' + modeState);
if (modeState !== 'VALID') failed = true;

console.log('configuration_check: ' +
            (failed ? 'FAILED' : 'PASSED'));
process.exitCode = failed ? 2 : 0;
```

**Lưu ý:** `process.env` là API environment của Node process. Phân biệt empty/missing còn phụ thuộc vào OS và việc launcher có tạo được một environment entry rỗng hay không. Đừng gán một biến thành `undefined` hay `null` rồi xem đó là cách di động để mô phỏng unset; nên dùng môi trường giả lập riêng trong unit test hoặc API được runtime hỗ trợ.

Không dùng:

```javascript
// KHÔNG CHẠY trên process có secrets:
// console.log(process.env);
// logger.debug(JSON.stringify(process.env));
```

### 10.2. .NET/C#: `Environment.GetEnvironmentVariable`

```csharp
using System;

class EnvironmentCheck
{
    static int Main()
    {
        string[] names = { "SERVICE_TOKEN", "SERVICE_URL" };
        string[] labels = { "service_credential", "service_endpoint" };
        bool failed = false;

        for (int i = 0; i < names.Length; i++)
        {
            string? value = Environment.GetEnvironmentVariable(
                names[i],
                EnvironmentVariableTarget.Process
            );
            string state = value is null
                ? "MISSING"
                : value.Length == 0 ? "EMPTY" : "PRESENT";

            Console.WriteLine(labels[i] + ": " + state);
            if (state != "PRESENT") failed = true;
        }

        string? mode = Environment.GetEnvironmentVariable("APP_MODE");
        bool validMode =
            mode == "dev" || mode == "test" || mode == "prod";

        Console.WriteLine("runtime_mode: " +
            (validMode ? "VALID" : mode is null ? "MISSING" : "INVALID"));
        if (!validMode) failed = true;

        Console.WriteLine("configuration_check: " +
            (failed ? "FAILED" : "PASSED"));
        return failed ? 2 : 0;
    }
}
```

Đây là ví dụ C# dùng **nullable reference types** trong .NET/C# hiện đại. Với project cũ chưa bật nullable annotations, cần điều chỉnh `string?` theo cấu hình compiler. Việc so sánh với `null` và chuỗi rỗng phụ thuộc contract environment của OS/runtime.

**Không ghi `value` vào exception hoặc structured log**. Khi exception xuất hiện, báo **tên nhãn/cấu hình thiếu** thay vì thông báo gồm nguyên connection string.

### 10.3. Vì sao ở ứng dụng thường tốt hơn một lệnh `printenv` bên ngoài?

Ứng dụng biết:

- Tên cấu hình nào **thực sự được sử dụng**.
- Giá trị nào bắt buộc với mode hiện tại.
- Format nào hợp lệ theo business logic.
- Process đang chạy với environment nào.
- Khi nào nên fail startup trước khi mở network socket.

Một lệnh `printenv` trong terminal không có những bảo đảm đó. Bài chẩn đoán tốt vừa **tránh leak**, vừa **kiểm tra đúng ngữ cảnh sử dụng**.

### 10.4. Không buộc mọi hệ thống phải in từng nhãn

Với hệ thống nhiều tenant hoặc hạ tầng nhạy cảm, ngay cả tên `SERVICE_TOKEN` cũng có thể tiết lộ tên tích hợp. Có thể thay nhãn bằng những mã cấu hình đã được duyệt:

```text
required_01: PRESENT
required_02: MISSING
validation: FAILED
```

Những mã này phải có mapping nội bộ cho người vận hành có quyền. Đừng tạo mã dựa trên hash của **giá trị secret** chỉ để tránh in tên biến.

## 11. CI/CD: kiểm tra bí mật mà không để log job thành kho credential

Trong CI, một dòng log thường có nhiều người và hệ thống đọc được hơn terminal cá nhân. Đặc biệt cẩn trọng với diagnostics được bật khi job fail.

### 11.1. Ví dụ workflow truyền secret qua environment

Đây là ví dụ cấu trúc kiểu GitHub Actions. Chỉ chạy trong repository/job mà bạn có quyền và đã kiểm tra chính sách secrets:

```yaml
jobs:
  check-config:
    runs-on: ubuntu-latest
    env:
      SERVICE_TOKEN: ${{ secrets.SERVICE_TOKEN }}
    steps:
      - name: Validate required environment
        shell: bash
        run: |
          # Không bật set -x hoặc in biến.
          if [[ -z "${SERVICE_TOKEN-}" ]]; then
            printf 'service_credential: MISSING_OR_EMPTY\n' >&2
            exit 2
          fi
          printf 'service_credential: PRESENT\n'
```

Ví dụ minh họa một biến trong một job; cấu trúc YAML phải được đặt trong workflow đầy đủ tương ứng. Chương trình chỉ in **trạng thái**. Nó không đưa token vào argument của command như `tool --token "$SERVICE_TOKEN"`, và không dump environment.

**Không suy rằng mọi job CI đều nhận secrets:** các sự kiện từ fork, pull request không tin cậy, environment protection rules hoặc policy tổ chức có thể khiến secret không được cung cấp. Khi đó **MISSING_OR_EMPTY** là tín hiệu kiểm tra môi trường, không phải lời mời in toàn bộ context để tìm token.

### 11.2. Masking của CI không thay cho việc không in bí mật

Nhiều CI có cơ chế che một số secrets trong log, nhưng không nên dựa vào masking làm phòng tuyến duy nhất:

- Secrets có thể bị biến đổi (encoding, split, substring, checksum) khiến masking không khớp.
- Một token xuất hiện trong thông báo lỗi của tool ngoài có thể khác định dạng ban đầu.
- Artifacts, cache, process arguments, file tạm hoặc log của hệ khác có thể không áp masking.
- Một phần prefix/suffix/length của bí mật vẫn có thể là thông tin nhạy cảm.

**Cách an toàn nhất là đừng phát giá trị ra output ngay từ đầu.**

### 11.3. `set -x` trong CI và shell wrapper

Trong Bash, `set -x` làm log hiển thị command sau expansion. Khi một workflow debug bật xtrace cho toàn step, thậm chí biểu thức chỉ kiểm tra secret cũng có thể tạo log chứa giá trị.

Để giảm rủi ro:

1. Không bật xtrace trong bước xử lý credentials.
2. Không copy một template debug chung có `set -x` vào bước chẩn đoán secret.
3. Không truyền secret vào `-c` script source hoặc command-line arguments.
4. Rà soát wrapper shell/CI runner có tự bật tracing hay không.
5. Nếu nghi có log đã lộ bí mật, làm theo quy trình **thu hồi/rotate secret và kiểm soát log**, không chỉ xóa dòng ở lần chạy sau.

### 11.4. Đừng viết secrets vào job outputs

Một bước CI có thể tạo job outputs hoặc artifact để bước sau đọc. Nếu chỉ cần xác nhận cấu hình, chỉ ghi:

```text
configuration_check=passed
```

Không ghi `SERVICE_TOKEN=<value>` vào output file, env file xuất bản, artifact hay cache. Việc kiểm tra trạng thái không đòi hỏi **sao chép credential sang một kênh khác**.

### 11.5. Log có cấu trúc, không log bản đồ environment

Ví dụ output được duyệt:

```json
{
  "check": "required_environment",
  "service_credential": "PRESENT",
  "service_endpoint": "PRESENT",
  "runtime_mode": "VALID",
  "result": "PASSED"
}
```

Đây là **ví dụ nội dung**, không được sinh bằng cách serialize `process.env` rồi xóa một số key sau đó. Hãy **khởi tạo object trạng thái mới chỉ chứa các nhãn cho phép**.

### 11.6. Nếu cần thử xác thực thực tế

Một token có thể tồn tại nhưng hết hạn. Một bước health/auth probe riêng có thể thử API được phép bằng HTTP client có cơ chế credential handling an toàn, nhưng:

- Không đặt token trong URL query hoặc shell command-line string.
- Không bật verbose/debug dump HTTP headers.
- Không ghi response headers chứa set-cookie/token hoặc request Authorization vào log.
- Dùng deadline, retry policy, least privilege và endpoint test đã được phê duyệt.
- Trả trạng thái **AUTH_OK**, **AUTH_DENIED**, **NETWORK_ERROR** mà không in credential.

Tách bước **PRESENCE_CHECK** khỏi **CREDENTIAL_VALIDATION** giúp người vận hành không nhầm nguyên nhân.

## 12. Container và Kubernetes: kiểm tra đúng process mà không in môi trường

Container thường nhận environment từ image, runtime, Compose, Kubernetes hoặc secret manager. Vị trí chứa config ở host không đảm bảo service process bên trong có đúng biến.

### 12.1. Tránh những dump thường gặp

```bash
# KHÔNG DÙNG trên container có secrets:
# docker exec app-container env
# docker exec app-container printenv
# docker inspect app-container
# kubectl exec app-pod -- env
```

Output `env`/`printenv` có thể tiết lộ bí mật. Thậm chí metadata từ lệnh `inspect` hoặc một Pod manifest có thể chứa environment **inline**, paths hoặc tham chiếu secret cần bảo vệ. Không chia sẻ nguyên output để “nhờ xem hộ”.

### 12.2. Probe tên cố định trong Linux container có `sh`

Ví dụ trên **Bash host** gọi Linux container đang chạy và có `/bin/sh`:

```bash
docker exec app-container sh -c '
  if [ "${SERVICE_TOKEN+x}" != x ]; then
    printf "service_credential: MISSING\n"
    exit 2
  elif [ -z "$SERVICE_TOKEN" ]; then
    printf "service_credential: EMPTY\n"
    exit 2
  fi
  printf "service_credential: PRESENT\n"
'
```

Chú ý:

- Dấu single quotes bảo vệ `$SERVICE_TOKEN` khỏi **shell Bash trên host**; việc kiểm tra xảy ra trong shell **của container**.
- Command string chứa **mã cố định**, không chứa giá trị credential.
- Không in secret; chỉ in trạng thái và trả exit code.
- Không chạy nếu không xác minh đúng container/context và quyền truy cập.

**Caveat:** `docker exec` tạo **process mới**. Environment mà process mới nhận có thể đến từ cấu hình container/exec và không nhất thiết phản ánh mọi thay đổi runtime mà PID 1 đã tự thực hiện trong bộ nhớ. Vì thế một probe `docker exec` đạt **không thay thế validation của chính ứng dụng**.

### 12.3. Image không có shell

Nhiều image distroless/scratch không có `sh`, `env` hay `printenv`. Khi đó:

- Không ép `docker exec ... sh -c` rồi kết luận service lỗi.
- Ưu tiên startup validation **ngay trong ứng dụng**.
- Sử dụng health/status endpoint đã thiết kế để báo tình trạng cấu hình, không lộ values.
- Dùng cơ chế debug container/sidecar/host quan sát phù hợp policy khi cần.

**Không thêm shell vào image production chỉ để dump environment.** Việc bổ sung executable làm thay đổi attack surface và không giải quyết đúng bài toán bí mật.

### 12.4. `kubectl exec` với shell có sẵn

Trong một namespace test, Pod `app-pod` có container `app` và có `sh`:

```bash
kubectl exec app-pod -c app -- sh -c '
  if [ -n "${SERVICE_TOKEN-}" ]; then
    printf "service_credential: PRESENT\n"
  else
    printf "service_credential: MISSING_OR_EMPTY\n"
    exit 2
  fi
'
```

Lệnh này chỉ kiểm tra không rỗng, **không phân biệt** unset và empty. Nếu cần phân biệt, dùng mô hình `${SERVICE_TOKEN+x}` và `${SERVICE_TOKEN-}` như phần POSIX sh.

Lệnh cũng chỉ phản ánh **môi trường process mới được exec**; phải xác minh đúng namespace, Pod, container và policy. Không dùng quyền cluster production để chạy lệnh tùy ý theo yêu cầu bên ngoài.

### 12.5. Kubernetes Secret và thay đổi lúc runtime

Khi container nhận biến từ Kubernetes Secret/ConfigMap qua **environment injection**, các giá trị thường được xác định khi container khởi động. Sửa Secret/ConfigMap trong control plane **không tự bảo đảm environment của process đang chạy thay đổi ngay**.

Với dữ liệu cần cập nhật động, xem xét cơ chế được hệ thống cung cấp như mounted secret volumes hoặc ứng dụng reload config; mỗi cơ chế có chu kỳ cập nhật và giới hạn riêng. Không khắc phục bằng cách exec vào Pod rồi in biến secret để chứng minh nó “đã được cập nhật”.

### 12.6. Docker Compose: nội suy cấu hình khác với environment thực trong container

Compose có cơ chế nội suy từ `.env`/environment phía Compose và có trường `environment`/`env_file` cho service theo quy tắc riêng. Một biến có trong file `.env` **không đồng nghĩa chắc chắn đã được truyền vào mọi container**.

Để chẩn đoán:

1. Kiểm tra **tên biến cần truyền** trong cấu hình service (không in giá trị).
2. Xem launcher/Compose có sử dụng đúng config/project context không.
3. Dùng application-level probe chỉ báo state.
4. Nếu thiếu, sửa injection/config và restart theo lifecycle thích hợp.

Đừng đăng `docker compose config` nguyên văn nếu nó đã nội suy values nhạy cảm.

### 12.7. Docker context và Kubernetes context có thể trỏ nơi khác

Một lệnh `docker exec` hoặc `kubectl exec` có thể nhắm **daemon/cluster từ xa**. Trước khi chẩn đoán, xác minh context/namespace/container bằng metadata **không nhạy cảm**; đừng vội dump environment của môi trường không mong muốn.

Khi lỗi là **transport, permission hoặc resource not found**, không được suy thành “biến MISSING”. Nếu process kiểm tra còn **chưa khởi động được**, trạng thái nên là `UNVERIFIED` hoặc lỗi hạ tầng riêng.

## 13. SSH, service manager và Scheduled Task: cùng tên, khác process

Một biến được cấu hình trên laptop không nhất thiết được truyền vào shell SSH từ xa. Một biến được set trong profile người dùng cũng không nhất thiết tồn tại trong service do hệ thống khởi động.

### 13.1. SSH: command cố định, không in environment của máy chủ

Nếu máy đích chạy shell tương thích POSIX và bạn có quyền chẩn đoán, có thể dùng một **remote command cố định**:

```sh
# Ví dụ chỉ dành cho host đã xác minh và được phép truy cập.
ssh verified-host '
  if [ "${SERVICE_TOKEN+x}" != x ]; then
    printf "service_credential: MISSING\n"
    exit 2
  elif [ -z "$SERVICE_TOKEN" ]; then
    printf "service_credential: EMPTY\n"
    exit 2
  fi
  printf "service_credential: PRESENT\n"
'
```

Dấu quote ngoài của POSIX host shell giữ lại `$SERVICE_TOKEN` để remote shell xử lý. Giá trị credential **không được đưa từ host vào remote command string** và không in ra output.

**Giới hạn quan trọng:**

- SSH thường thực thi remote command trong **ngữ cảnh session/remote account**, không nhất thiết giống environment của service production.
- Hệ shell từ xa có thể khác POSIX sh; cần xác minh platform và shell.
- Nếu SSH client không kết nối được, không thể kết luận biến thiếu: đó là **lỗi chẩn đoán/transport**.
- Quyền chạy command từ xa phải được cấp hợp lệ, không dùng script kiểm tra để né phân quyền.

### 13.2. Không dùng `ssh host env` để “lấy bằng chứng”

```sh
# KHÔNG DÙNG trên máy có secrets:
# ssh verified-host env
# ssh verified-host printenv
```

Output đi qua transport, stdout của client, terminal hoặc log CI. Một danh sách environment được chia sẻ có thể tiết lộ tokens, proxy credentials và cấu hình nội bộ.

Nếu cần báo cho nhóm khác, gửi **tên nhãn và trạng thái**; nếu tên cấu hình cũng nhạy cảm, gửi mã cấu hình đã được duyệt.

### 13.3. systemd service không nhất thiết kế thừa shell tương tác

Trên nhiều Linux system dùng systemd, environment của service có thể đến từ **unit configuration, EnvironmentFile, service manager và các cơ chế credential riêng**. Việc thêm `export SERVICE_TOKEN=...` vào `~/.bashrc` không đồng nghĩa systemd service sẽ nhận biến đó.

Một số lệnh chẩn đoán cấu hình service có thể **in giá trị**:

```sh
# KHÔNG chia sẻ output nguyên văn khi unit có secrets:
# systemctl show ... -p Environment
# systemctl cat ...
# cat /path/to/environment-file
```

Nếu cần điều tra, hãy kiểm tra **cơ chế nguồn cấu hình** và chạy validation trong **process service hoặc wrapper được phép**, thay vì gửi raw unit/env file vào chat.

Khi thay đổi cấu hình, một service có thể cần reload/restart theo vòng đời được quản trị thiết kế. Không tự restart production service chỉ để “xem biến đã có chưa” nếu chưa có quyền.

### 13.4. Một credential được mount vào file không nhất thiết là environment

Nhiều cơ chế secret management cố ý cung cấp credential qua **file descriptor, mounted file hoặc credential store**, chứ không qua biến môi trường.

Nếu ứng dụng được cấu hình đọc `/run/credentials/...`, việc kiểm tra `SERVICE_TOKEN` rồi báo MISSING có thể là **kiểm tra sai contract**. Cần biết service dùng **biến chứa secret**, **biến chỉ chứa path**, hay **credential file**.

Nếu chỉ cần xác nhận file đã được cung cấp, kiểm tra sự hiện diện/quyền theo API phù hợp mà **không đọc/in nội dung**. Đường dẫn file cũng có thể nhạy cảm và cần redact.

### 13.5. Windows Task Scheduler chạy dưới tài khoản và session riêng

Một Windows scheduled task có thể chạy dưới account khác, không có profile tương tác hoặc có environment khác shell bạn vừa mở. Việc sửa User/Machine environment rồi kiểm tra trong PowerShell terminal hiện tại không chứng minh task đã nhận thay đổi.

Đối với Task Scheduler:

1. Xác minh **đúng tác vụ, đúng account và kiểu khởi chạy**.
2. Kiểm tra biến bằng một script PowerShell **được Task Scheduler gọi trong ngữ cảnh tương tự**, chỉ in trạng thái.
3. Không in nguyên User/Machine environment hoặc credentials của account.
4. Sau thay đổi cấu hình, kiểm tra **một lần chạy mới** theo quy trình đã được phê duyệt.

Không dùng quyền Administrator chỉ để sửa triệu chứng thiếu biến trước khi hiểu cách launcher tạo process.

### 13.6. Startup file và login/interactive shell

Các shell có nhiều chế độ startup (login, interactive, noninteractive). Một file như `.bashrc` hoặc `.profile` có thể được đọc ở một ngữ cảnh nhưng không được đọc trong một `sh -c` hoặc service job khác.

**Không “source tất cả profile” vào CI để có biến bí mật.** Profile còn có thể chứa side effects, in thông tin ra stdout hoặc thay PATH. Hãy cấu hình môi trường ở **đúng launcher** và đặt diagnostics sát consumer.

### 13.7. Truy cập environment của process khác là một thao tác nhạy cảm

Trên Linux, các cách như đọc `/proc/<pid>/environ` hoặc lệnh hiển thị environment của process khác có thể tiết lộ bí mật. Tùy hệ, quyền OS và cấu hình bảo vệ có thể hạn chế truy cập, nhưng **khả năng đọc được không đồng nghĩa nên xuất nội dung**.

Không dùng `ps eww`, raw proc environment hay memory dump làm bước mặc định cho ticket chẩn đoán. Nếu một cuộc điều tra cần chúng, phải theo chính sách bảo mật/forensics, kiểm soát truy cập, mã hóa và retention.

## 14. Thiết kế kết quả chẩn đoán tối thiểu, có thể dùng cho máy

Đừng để mỗi script tự phát minh format, khiến một nơi in status và nơi khác in nguyên secret. Một schema nhỏ, ổn định giúp CI và hệ giám sát xử lý mà không cần phân tích raw environment.

### 14.1. Một object trạng thái an toàn

```json
{
  "check": "required_environment",
  "items": [
    {"id": "service_credential", "state": "PRESENT"},
    {"id": "service_endpoint", "state": "PRESENT"},
    {"id": "runtime_mode", "state": "VALID"}
  ],
  "overall": "PASSED"
}
```

Không thêm những field như `value`, `preview`, `last_four`, `sha256`, `length` hay `prefix` cho credential chỉ vì “không in toàn bộ secret”. Một vài byte/metadata cũng có thể hỗ trợ nhận diện hoặc suy đoán bí mật, nhất là mật khẩu ngắn.

### 14.2. Mã thoát và kênh stdout/stderr

Một hợp đồng ví dụ:

| Kết quả | Trạng thái trong output | Exit code ví dụ |
| --- | --- | --- |
| Tất cả required đạt | `PASSED` | `0` |
| Thiếu/rỗng/invalid | `FAILED` | `2` |
| Probe không thể khởi chạy hoặc lỗi hạ tầng | `UNVERIFIED` | `3` |

Các mã 2/3 là **lựa chọn của ứng dụng**, không phải quy ước chuẩn bắt buộc. Một chương trình có thể chọn các mã khác; điều quan trọng là caller hiểu sự khác nhau giữa **cấu hình sai** và **không kiểm tra được**.

Nên viết stdout có cấu trúc khi máy cần parse; stderr chứa chẩn đoán kỹ thuật **không có secret**, theo hợp đồng riêng. **Stderr không rỗng không tự chứng minh cấu hình thất bại**, và một message “PRESENT” không tự chứng minh credential hợp lệ.

### 14.3. Không hiển thị những thông tin “nghe có vẻ đã che”

Các lựa chọn có thể rủi ro:

```text
service_credential: starts_with=sk_...
service_credential: length=37
service_credential: sha256=abc123...
service_endpoint: https://user:pass@example.com/path
service_credential: BASE64(...)
```

**Base64 không phải mã hóa bảo mật.** Hash không phải redaction vạn năng, nhất là khi secret có entropy thấp và có thể bị đoán từ dictionary. Với nhiệm vụ “có biến chưa?”, không cần bất kỳ giá trị suy ra từ secret nào.

### 14.4. Nhãn bí danh phải cố định, không lấy từ giá trị

Nếu code ghi:

```python
# KHÔNG NÊN: data chưa tin cậy có thể thành log label.
# logger.info("%s: PRESENT", user_supplied_label)
```

thì dù không in credential, nhãn có thể chứa newline/control sequences hoặc nội dung nhạy cảm. Dùng label trong một **mapping được review**, không in một field user tùy ý.

### 14.5. Không tự log exception có chứa secret

Một số thư viện lỗi khi parse URL/credential có thể chèn **giá trị đầu vào** vào exception message. Khi validate:

- Không log `repr(value)` hoặc “invalid URL: <raw URL>”.
- Chỉ báo `service_endpoint: INVALID`.
- Nếu cần trace nội bộ, dùng error code, tên phép kiểm tra hoặc loại exception không chứa giá trị.
- Rà soát log handler/global exception middleware vốn có thể tự serialize local variables.

### 14.6. Thông tin tối thiểu đủ hữu ích

Một báo cáo tốt có thể trả lời:

1. **Bước chẩn đoán đã chạy ở context nào** (ví dụ staging job, không phải raw host path/hostname nhạy cảm)?
2. **Những cấu hình được yêu cầu** thuộc tập nhãn nào?
3. **Biến nào MISSING/EMPTY/INVALID**?
4. **Kết quả chung** và **mã thoát**?
5. **Có kiểm tra được không** hay lỗi quyền/transport?

Không cần in nội dung credential để trả lời các câu hỏi trên.

## 15. Khi “PRESENT” vẫn chưa chạy được: các mức kiểm tra

Một kỹ thuật chẩn đoán tốt nên phân biệt các tầng sau:

```mermaid
flowchart TD
    A["Kiểm tra tên cần thiết trong đúng process"] --> B{"Có biến?"}
    B -->|"Không"| C["MISSING / hướng dẫn cấu hình launcher"]
    B -->|"Có"| D{"Rỗng theo contract?"}
    D -->|"Có"| E["EMPTY / sửa nguồn giá trị"]
    D -->|"Không"| F{"Định dạng / miền giá trị hợp lệ?"}
    F -->|"Không"| G["INVALID / sửa config"]
    F -->|"Có"| H["PRESENT hoặc VALID"]
    H --> I{"Có cần thử credential thực?"}
    I -->|"Không"| J["Hoàn tất presence check"]
    I -->|"Có"| K["Auth probe riêng: không log secret"]
    K --> L["AUTH_OK / AUTH_DENIED / NETWORK_ERROR"]
```

### 15.1. Presence check

Trả lời: **biến có mặt trong process không?**

Nên là bước nhanh, deterministic, không gọi network và không cần quyền ngoài việc đọc environment của process mình.

### 15.2. Basic validation

Trả lời: **value có đạt định dạng/miền giá trị cần thiết không?**

Ví dụ:

- `APP_MODE` có nằm trong allowlist?
- `PORT` có là số nguyên trong khoảng hợp lệ?
- `SERVICE_URL` có scheme và host hợp lệ, không có embedded credentials nếu policy cấm?
- `WORK_DIR` có là path được phép và không dẫn ra ngoài workspace?

Chỉ in `VALID/INVALID`. Không phản chiếu raw input khi parser báo lỗi.

### 15.3. Credential verification

Trả lời: **credential có được dịch vụ bên ngoài chấp nhận cho đúng operation không?**

Bước này cần:

- Endpoint kiểm tra an toàn đã được cho phép.
- Không ghi Authorization headers.
- Timeout, network error classification và tránh retry gây side effects.
- Giới hạn quyền/scope của credential.
- Không cho caller lấy credential thông qua debug output.

Không đồng nhất `AUTH_DENIED` với `MISSING`: một token đã có nhưng sai có cách sửa khác với biến chưa được injected.

### 15.4. Authorization và business behavior

Ngay cả khi auth probe trả `AUTH_OK`, ứng dụng vẫn có thể thiếu quyền trên một resource cụ thể hoặc dữ liệu đầu vào không hợp lệ. Presence/auth/authorization là **ba tầng** cần được phân loại riêng để tránh chẩn đoán sai.

### 15.5. Lỗi secret manager hoặc launcher

Nếu provider bị lỗi, script đôi khi nhìn thấy biến trống. Nhưng **không tự đổi mọi EMPTY thành “secret manager unavailable”**: cần bằng chứng từ launcher/provider (error code, service health) đã được xử lý không lộ secret.

Một kiểm tra có thể dùng:

```text
provider_state: UNVERIFIED
service_credential: MISSING_OR_EMPTY
overall: FAILED
```

Chỉ nên báo `provider_state` khi thực sự có nguồn thông tin đáng tin để xác định trạng thái đó. Không dùng suy đoán để làm bản ghi vận hành.

## 16. Bảng chẩn đoán các lỗi môi trường thường gặp

Mỗi dòng dưới đây nêu **giả thuyết**, không phải kết luận tự động. Chẩn đoán đúng cần kiểm tra đúng launcher, process và OS, không dùng lệnh dump environment để “tìm nhanh”.

| Triệu chứng | Nguyên nhân có thể | Cách xác minh không lộ secret |
| --- | --- | --- |
| Biến có trong terminal nhưng service báo MISSING | Service chạy bằng account/manager khác | Chạy probe trạng thái trong đúng service/launcher |
| Bash thấy biến, Python child không thấy | Biến chưa được `export` | Dùng tên demo, so sánh parent và child presence |
| Script ở CI báo EMPTY | Secret không được injected ở event/policy đó | Xem quy tắc runner, bảo vệ environment, không in secret |
| Unit systemd không nhận biến thêm trong `.bashrc` | Service không nạp interactive shell profile | Kiểm tra nguồn cấu hình service, restart theo policy |
| Scheduled Task không thấy User env mới | Account/session/launch time khác | Probe bằng script trong đúng task context |
| Windows báo MISSING thay vì EMPTY | Runtime/assignment xóa empty entry | Xem phiên bản và hợp đồng Environment API |
| Bash `set -u` làm script dừng trước status | Đọc biến unset trực tiếp | Dùng `${NAME-}` hoặc `${NAME+x}` |
| `[[ -v ]]` báo có nhưng child thiếu | Kiểm tra shell variable chưa export | Chạy probe trong process con hoặc kiểm tra export |
| Token in vào log dù không dùng `echo` | Shell xtrace, verbose, exception hoặc middleware | Tắt nguồn trace trước khi đọc secret, rà soát log policy |
| `env` output có quá nhiều dữ liệu | Dump toàn process environment | Thay bằng allowlist và chỉ in trạng thái |
| `printenv TOKEN` bị lộ | Lệnh in value trực tiếp | Đừng dùng stdout làm phép kiểm tra sự tồn tại |
| `Get-ChildItem Env:` làm lộ chuỗi kết nối | Provider liệt kê cả giá trị | Dùng `GetEnvironmentVariable` đúng tên |
| CMD `set TOKEN` làm lộ nhiều biến | `set` in các tên có prefix match | Dùng `if defined TOKEN` và status cố định |
| Python app nhận sai URL | URL hiện diện nhưng format/target sai | Parse/validate trong RAM, chỉ in VALID/INVALID |
| Token có nhưng API trả 401/403 | Credential hết hạn/sai scope | Auth probe riêng, không log header/token |
| Có config nhưng DNS/network lỗi | Không phải lỗi presence | Phân loại network error độc lập |
| Docker exec thấy PRESENT, server vẫn MISSING | Probe là process mới, env source khác | Validate trong chính application process |
| K8s Secret vừa sửa, Pod vẫn dùng giá trị cũ | Env của process không tự được thay nóng | Theo lifecycle/restart policy, không dump secret |
| Image distroless không có `sh` | Thiếu shell, không phải thiếu biến | App-level validation/health endpoint |
| Docker context trỏ nhầm cluster | Probe chạy sai môi trường | Xác minh context và danh tính target không nhạy cảm |
| SSH probe lỗi 255 | Transport/auth/command có thể lỗi | Phân tích nguồn lỗi; không suy ngay MISSING |
| `APP_MODE` có giá trị nhưng INVALID | Không khớp allowlist/case policy | In INVALID, không in raw value nếu không được duyệt |
| Biến credential là whitespace-only | Policy yêu cầu nonblank | Kiểm tra nội bộ theo contract, không trim/in tùy tiện |
| File credential được mount nhưng env thiếu | App đọc file thay vì biến | Kiểm tra đúng nguồn credential, không đọc nội dung |
| Secret bị lộ trong support ticket | Copy log/env dump không kiểm soát | Kiểm soát chia sẻ, rotate/revoke theo quy trình |
| Một job nhận secret dù không cần | Launcher kế thừa environment quá rộng | Giới hạn secret injection theo job/step |
| Mã exit của probe là 0 nhưng app lỗi | Probe chỉ check presence | Bổ sung validation/auth/health phù hợp |
| Exit nonzero bị hiểu là thiếu biến | Probe không chạy được/transport lỗi | Có trạng thái UNVERIFIED riêng |
| Test pass nhưng production thiếu biến | Test mock env, production launcher khác | Test integration trong đúng context có quyền |

### 16.1. Phân biệt lỗi “không có biến” và “không thể kiểm tra”

Đây là hai trường hợp khác nhau:

```text
case A: probe chạy được, kiểm tra tên X và trả MISSING
case B: probe không thể khởi chạy hoặc không liên hệ được remote
```

Chỉ case A cho phép kết luận **X chưa có trong context của probe**. Với case B, cần báo **UNVERIFIED**; không được tự bịa danh sách những biến bị thiếu.

### 16.2. Khi vừa debug vừa được yêu cầu “gửi nguyên log”

Nếu log có thể chứa secret, đừng gửi nguyên bản chỉ vì người nhận là đồng nghiệp. Hãy cung cấp:

- Tên job/môi trường ở mức được phép.
- Nhãn cấu hình thiếu, không có giá trị.
- Kết quả tổng hợp và exit code.
- Lỗi transport/launcher đã được redact.
- Thời điểm xảy ra và correlation ID không nhạy cảm.

Nếu trước đó đã in secret ra log, phải coi đó là **sự cố lộ dữ liệu tiềm ẩn**, xử lý theo chính sách sự cố và không gửi tiếp bản log gốc.

### 16.3. Khi biểu thức có secret bị đánh giá trong tracing

Giả sử một script:

```sh
# KHÔNG THỰC THI:
# set -x
# [ -n "$SERVICE_TOKEN" ]
```

Chính biểu thức **kiểm tra độ dài** có thể bị shell in lại với **giá trị đã mở rộng** trong xtrace. Đừng suy “không có echo nên không thể lộ”.

Đặc biệt khi dùng CI, shell wrapper hoặc chạy thử bằng `bash -x`, cần bảo đảm secret **không được mở rộng trong một dòng bị trace**. Thay vì in debug command lines, xuất **trạng thái đã được thiết kế**.

## 17. Runbook chẩn đoán không lộ bí mật

Một quy trình có thể được đưa vào tài liệu vận hành cho nhóm phát triển/DevOps:

### Bước 1. Xác định đúng đối tượng và mức độ nhạy cảm

Ghi tên service/job **ở mức được phép**, environment staging/production và chủ thể thực sự sử dụng cấu hình. Xác định biến nào chứa **credential** và biến nào chỉ là cấu hình không nhạy cảm.

Không đưa token vào ticket hay paste vào chat để “nhờ kiểm tra có đúng không”.

### Bước 2. Lập allowlist tối thiểu

Chỉ chọn những tên thực sự liên quan tới lỗi:

```text
service_credential <- SERVICE_TOKEN
service_endpoint   <- SERVICE_URL
runtime_mode       <- APP_MODE
```

Mapping này có thể là tài liệu nội bộ; output chỉ chứa những nhãn đã được duyệt. Đừng dump cả environment rồi tự lọc bằng mắt.

### Bước 3. Chọn đúng môi trường thực thi probe

Kiểm tra:

- Shell interactive hay script noninteractive?
- Process service, container PID 1, process `docker exec` hay một worker riêng?
- User/service account, working directory và OS nào?
- Biến được inject qua env, file mount hay secret manager API?
- Process được khởi động trước hay sau khi cấu hình thay đổi?

Một phép thử chạy ở **sai context** có thể chính xác về cú pháp nhưng vô ích về chẩn đoán.

### Bước 4. Chạy kiểm tra trạng thái, không bật trace

Chọn POSIX sh, Bash, PowerShell hoặc application-level API phù hợp. Đảm bảo:

- Không có `env`/`printenv`/`set`/`Get-ChildItem Env:` dump.
- Không có `set -x`, dump arguments, debug logger in locals.
- Không in values/length/hash/prefix.
- Probe chỉ đọc những tên trong allowlist.

### Bước 5. Phân biệt trạng thái của từng biến

Nếu **MISSING**: kiểm tra injection/launcher/export/profile/Secret reference.

Nếu **EMPTY**: kiểm tra nguồn cấu hình có cấp chuỗi rỗng hay không; **không in ra để chứng minh**.

Nếu **PRESENT nhưng INVALID**: kiểm tra rule định dạng/miền giá trị bằng code không xuất raw value.

Nếu **UNVERIFIED**: sửa probe/permission/transport trước khi bàn tới credential.

### Bước 6. Chỉ khi cần mới xác minh credential thực

Nếu presence/format đều đạt mà dịch vụ vẫn không kết nối được, chạy **auth probe riêng** với endpoint được phép, timeout và redacted logs. Không đưa secret vào URL, command arguments hay HTTP debug trace.

### Bước 7. Sửa đúng nguồn, không sửa nhầm process

Sửa cấu hình tại secret manager/CI environment/unit/Task Scheduler/Compose/Pod theo **quy trình quyền hạn**. Sau đó tạo **lần chạy mới** hoặc reload/restart theo lifecycle phù hợp.

Đừng sửa value trực tiếp trong một shell rồi kỳ vọng service đã chạy tự cập nhật.

### Bước 8. Xác minh lại và lưu kết quả không nhạy cảm

Lưu:

```text
config_validation: PASSED
invalid_count: 0
credential_contents_logged: NO
```

Không cần lưu secret để chứng minh lỗi đã được sửa. Nếu status vẫn fail, báo đúng nhãn và giữ thông tin nguyên nhân đã được redact.

### Bước 9. Nếu đã lộ bí mật, chuyển sang xử lý sự cố

Nếu token/mật khẩu đã xuất hiện trong CI log, ticket, transcript hay artifact, không đủ nếu chỉ chạy lại bằng script mới. Theo chính sách tổ chức, có thể phải:

1. Giới hạn quyền truy cập log/artifact bị ảnh hưởng.
2. Thu hồi hoặc rotate credential.
3. Xác minh hệ thống phụ thuộc đã cập nhật credential mới.
4. Kiểm tra phạm vi chia sẻ/retention.
5. Đưa regression test ngăn lộ lại vào pipeline.

Không tự hứa có thể xóa sạch mọi bản sao trong cache/log aggregator/backup chỉ bằng xóa một dòng log.

## 18. Phòng thực hành an toàn

Những bài tập dưới đây dùng **biến và chuỗi demo**, không chứa credential thật, không yêu cầu quyền quản trị và không truy cập hệ thống production. Chúng giúp quan sát trạng thái mà không cần in toàn bộ environment.

### 18.1. Thực hành A — POSIX sh phân biệt unset/empty/present

Chạy trong một **shell hoặc script thử riêng**:

```sh
#!/bin/sh
unset DEMO_REQUIRED

if [ "${DEMO_REQUIRED+x}" = x ]; then
    printf 'demo: SET\n'
else
    printf 'demo: MISSING\n'
fi

DEMO_REQUIRED=''
if [ "${DEMO_REQUIRED+x}" = x ] && [ -z "$DEMO_REQUIRED" ]; then
    printf 'demo: EMPTY\n'
fi

DEMO_REQUIRED='illustrative-value'
if [ -n "$DEMO_REQUIRED" ]; then
    printf 'demo: PRESENT\n'
fi
```

Output dự kiến:

```text
demo: MISSING
demo: EMPTY
demo: PRESENT
```

Đây là thử nghiệm với tên/giá trị **demo**, không phải hướng dẫn unset biến production.

### 18.2. Thực hành B — Bash kiểm tra tên allowlist

```bash
#!/usr/bin/env bash
set -u

export DEMO_PRESENT='demo'
export DEMO_EMPTY=''
unset DEMO_MISSING

for name in DEMO_PRESENT DEMO_EMPTY DEMO_MISSING; do
    if [[ ! -v "$name" ]]; then
        printf '%s: MISSING\n' "$name"
    elif [[ -z "${!name}" ]]; then
        printf '%s: EMPTY\n' "$name"
    else
        printf '%s: PRESENT\n' "$name"
    fi
done
```

Output dự kiến trong Bash hỗ trợ `-v` và trên hệ giữ được empty env entry:

```text
DEMO_PRESENT: PRESENT
DEMO_EMPTY: EMPTY
DEMO_MISSING: MISSING
```

Các tên biến là literal trong code. Không nhận danh sách từ user request rồi thử indirect expansion trên các tên tùy ý.

### 18.3. Thực hành C — PowerShell với dữ liệu demo

```powershell
$env:DEMO_PRESENT = 'demo'

$value = [Environment]::GetEnvironmentVariable(
    'DEMO_PRESENT', [EnvironmentVariableTarget]::Process
)

if ($null -eq $value) {
    Write-Output 'DEMO_PRESENT: MISSING'
}
elseif ($value.Length -eq 0) {
    Write-Output 'DEMO_PRESENT: EMPTY'
}
else {
    Write-Output 'DEMO_PRESENT: PRESENT'
}
```

Output dự kiến: `DEMO_PRESENT: PRESENT`. Nếu thử với biến rỗng, kết quả phụ thuộc cách runtime/OS biểu diễn empty; đó chính là một phần điều cần học, không phải lỗi cần “sửa bằng cách in giá trị”.

### 18.4. Thực hành D — Python tạo mapping giả lập

```python
def status(env: dict[str, str], key: str) -> str:
    if key not in env:
        return "MISSING"
    if env[key] == "":
        return "EMPTY"
    return "PRESENT"

fake_env = {
    "DEMO_PRESENT": "not-a-real-secret",
    "DEMO_EMPTY": "",
}

assert status(fake_env, "DEMO_PRESENT") == "PRESENT"
assert status(fake_env, "DEMO_EMPTY") == "EMPTY"
assert status(fake_env, "DEMO_MISSING") == "MISSING"
print("Three state checks: PASS")
```

Script không đọc environment OS; nó kiểm thử một **dictionary giả lập**. Cách này giúp kiểm tra logic không cần cài secrets thật.

### 18.5. Thực hành E — output không chứa marker bí mật giả

Ta có thể kiểm tra cả hai điều kiện: trạng thái đúng và **output không chứa value demo**.

```python
from contextlib import redirect_stdout
from io import StringIO

fake_value = "DEMO_CANARY_DO_NOT_LOG"
fake_env = {"SERVICE_TOKEN": fake_value}

buffer = StringIO()
with redirect_stdout(buffer):
    state = (
        "MISSING" if "SERVICE_TOKEN" not in fake_env
        else "EMPTY" if fake_env["SERVICE_TOKEN"] == ""
        else "PRESENT"
    )
    print("service_credential:", state)

output = buffer.getvalue()
assert "service_credential: PRESENT" in output
assert fake_value not in output
print("No demo secret in stdout: PASS")
```

Đây là **canary giả**, không phải credential thật. Một test như vậy có thể phát hiện regression khi ai đó thêm `print(value)`. Nhưng nó **không chứng minh toàn bộ hệ thống không lộ bí mật** qua stderr, trace, exception, process command line, remote logs hoặc crash dump.

### 18.6. Thực hành F — kiểm tra sai context trên giấy

Cho:

```text
Terminal A:
  shell variable SERVICE_TOKEN set, not exported
Service process B:
  started earlier by systemd under another account
Python process C:
  started with explicit custom environment
```

**Câu hỏi:** Nếu Terminal A báo PRESENT, B và C có chắc có token không?

**Đáp án:** không. B có launcher/context khác; C có explicit environment. Cần probe chính trong B/C hoặc theo đúng launcher, **không xem shell A làm nguồn sự thật**.

### 18.7. Thực hành G — trộn stderr và mã thoát?

Một probe gặp lỗi kết nối SSH, không thể tạo remote process. Nó có nên in `service_credential: MISSING` không?

**Đáp án:** không. Trạng thái là **UNVERIFIED/TRANSPORT_ERROR**, vì chưa kiểm tra được environment remote. Mã nonzero của SSH client không tự chứng minh thiếu biến.

### 18.8. Thực hành H — secrets đến từ file

Ứng dụng đọc secret từ file được mount qua secret provider, không đọc `SERVICE_TOKEN`.

**Đáp án:** check `SERVICE_TOKEN` sẽ là **sai hợp đồng**. Cần kiểm tra file/path theo cơ chế được phép, không in contents; nếu app hỗ trợ, để ứng dụng tự báo state `credential_source_available`.

## 19. Bài tập tự kiểm tra có đáp án

### Bài tập A — Vì sao không chạy `env` trên CI?

**Câu hỏi:** Một job cần biết `SERVICE_TOKEN` có tồn tại không. Một kỹ sư đề xuất in toàn bộ environment để dễ nhìn. Vấn đề gì?

**Đáp án:** `env` hoặc `printenv` có thể in **mọi biến cùng giá trị**, gồm credential/chuỗi kết nối, vào log CI, artifact hoặc terminal chia sẻ. Chỉ kiểm tra **đúng tên** và in `PRESENT/MISSING/EMPTY`. Không cần khám phá những biến khác.

### Bài tập B — Biến unset và biến rỗng

Với POSIX shell:

```sh
unset DEMO_KEY
printf '%s\n' "${DEMO_KEY+x}"
DEMO_KEY=''
printf '%s\n' "${DEMO_KEY+x}"
```

**Đáp án:** lần đầu in **dòng rỗng**, lần sau in `x`. Biểu thức `${VAR+x}` giúp phân biệt **unset** với **set nhưng rỗng** mà không in giá trị thực.

### Bài tập C — `${VAR-}` có trả secret ra terminal không?

**Câu hỏi:** Khi dùng `[ -n "${SERVICE_TOKEN-}" ]` mà không `echo`, secret có chắc không thể lộ?

**Đáp án:** ở điều kiện bình thường, biểu thức chỉ phục vụ phép thử và **không chủ đích in value**. Nhưng nếu shell tracing `set -x`/`sh -x` đang bật, lệnh sau expansion **có thể được ghi vào stderr**, làm lộ value. Không bật trace trong đoạn xử lý secrets; còn phải xem wrapper/logging môi trường.

### Bài tập D — `set -u` gây lỗi trước khi chẩn đoán

```sh
#!/bin/sh
set -u
# if [ -z "$SERVICE_TOKEN" ]; then echo "missing"; fi
```

**Đáp án:** nếu biến chưa set, shell có thể dừng vì unbound variable trước khi báo status rõ. Dùng `${SERVICE_TOKEN-}` hoặc `${SERVICE_TOKEN+x}` để kiểm tra an toàn theo ngữ nghĩa POSIX.

### Bài tập E — Bash variable nhưng chưa export

Một người dùng nhập:

```bash
SERVICE_TOKEN='demo-value'
```

rồi chạy một ứng dụng Python bên ngoài. Ứng dụng có chắc đọc được biến đó?

**Đáp án:** không. Trong Bash, gán biến shell **không tự đánh dấu export** nếu nó chưa có export attribute. Cần biến được export hoặc được launcher truyền riêng. Kiểm tra trong shell không thay việc kiểm tra environment của Python process.

### Bài tập F — Bash 3.2 và `[[ -v ]]`

Một script dùng `[[ -v "$name" ]]` trên môi trường có Bash cũ. Có nên coi câu lệnh là POSIX portable?

**Đáp án:** không. `[[ ... ]]` và `-v` là Bash-specific và có yêu cầu phiên bản. Dùng mẫu POSIX `${NAME+x}` với **tên cố định**, hoặc chọn đúng Bash runtime đã kiểm chứng. Không thay shebang thành `#!/bin/sh` rồi giữ Bash arrays.

### Bài tập G — Tên biến đến từ request

Một API nhận một tên biến tùy ý từ user rồi tự lấy giá trị environment và trả về. Có vấn đề gì dù không có shell injection?

**Đáp án:** có. API có thể trở thành nơi **truy vấn bí mật environment**, rò cả giá trị hoặc thông tin tồn tại. Chỉ cho phép danh sách tên/nhãn được duyệt, áp authorization và chỉ xuất trạng thái cần thiết. Không mở chức năng “check any environment key” cho user không tin cậy.

### Bài tập H — PowerShell in trạng thái

Trong PowerShell:

```powershell
$value = [Environment]::GetEnvironmentVariable(
    'SERVICE_TOKEN', [EnvironmentVariableTarget]::Process
)

if ($null -eq $value) {
    'credential: MISSING'
} else {
    'credential: PRESENT_OR_EMPTY'
}
```

**Đáp án:** đoạn này không in value. Nhưng nhánh thứ hai chưa phân biệt rỗng; nếu runtime hỗ trợ empty entry, có thể kiểm tra `$value.Length -eq 0`. Đối với các platform/versions không bảo toàn empty, cần nêu rõ giới hạn.

### Bài tập I — CMD `if defined`

Một batch script dùng:

```bat
@echo off
if defined SERVICE_TOKEN (
    echo credential: PRESENT
) else (
    echo credential: MISSING_OR_EMPTY
)
```

**Đáp án:** đây là kiểm tra phù hợp để **không in value** trong CMD; thông điệp `MISSING_OR_EMPTY` tránh hứa phân biệt empty/unset như POSIX shell. Không thay bằng `set SERVICE_TOKEN` vì `set` có thể in giá trị và các tên có cùng prefix.

### Bài tập J — User/Machine vs Process environment

Một quản trị viên kiểm tra thấy một biến trong User environment trên Windows, nhưng ứng dụng Windows service hiện đang chạy báo MISSING. Có mâu thuẫn không?

**Đáp án:** không. Service có thể chạy bằng **account khác**, nhận environment khi khởi chạy hoặc dùng cấu hình Process riêng. Cần kiểm tra **environment của chính process/service**, không kết luận từ cấu hình persistent User/Machine của terminal khác.

### Bài tập K — Python `os.environ.get`

Một ứng dụng Python viết:

```python
value = os.environ.get("SERVICE_TOKEN")
if not value:
    print("credential: MISSING_OR_EMPTY")
```

**Đáp án:** cách viết gộp `None` (unset) và `""` (empty) vào một nhánh. Nếu cần tách hai trạng thái, kiểm tra `"SERVICE_TOKEN" in os.environ` rồi so sánh `os.environ["SERVICE_TOKEN"] == ""`. Không in giá trị ra terminal để tự xác nhận.

### Bài tập L — Có biến không chứng minh credential hợp lệ

Probe báo `service_credential: PRESENT`, nhưng API trả HTTP 401. Probe có sai không?

**Đáp án:** chưa chắc. Probe chỉ xác nhận biến có giá trị khác rỗng trong context của nó. Credential có thể sai, hết hạn hoặc bị revoke. Cần **auth verification riêng** không làm lộ token, không tự đổi kết quả PRESENCE thành AUTH_OK.

### Bài tập M — Log `length=32` có an toàn tuyệt đối không?

**Đáp án:** không. Độ dài, prefix, suffix và hash của secret có thể hỗ trợ nhận diện/đoán hoặc liên kết dữ liệu giữa các hệ thống. Trong bài toán chỉ cần biết biến có giá trị, **không xuất những thuộc tính phụ đó** nếu không có nhu cầu và chính sách rõ.

### Bài tập N — `docker exec` và PID 1

Một lệnh `docker exec app-container sh -c '...'` báo token PRESENT, nhưng server PID 1 báo MISSING. Có thể khẳng định server sai?

**Đáp án:** không. `docker exec` tạo process mới với môi trường do runtime cung cấp; server có thể đọc cấu hình từ nguồn khác, thay đổi environment hoặc đã khởi chạy ở một thời điểm khác. Cần kiểm tra **trong ứng dụng thực sự dùng token** hoặc theo đúng launcher.

### Bài tập O — Container không có `sh`

Probe `docker exec app-container sh -c ...` báo executable `sh` không tồn tại. Có nghĩa `SERVICE_TOKEN` thiếu?

**Đáp án:** không. **Probe không chạy được**, nên tình trạng biến là `UNVERIFIED`. Với image distroless/scratch, ưu tiên application-level validation hoặc diagnostics được thiết kế sẵn. Không coi lỗi “shell not found” là “secret missing”.

### Bài tập P — CI từ pull request không nhận secret

Một job thử nghiệm từ fork báo biến MISSING. Có nên in mọi CI environment để xem runner giấu ở đâu?

**Đáp án:** không. Nhiều hệ CI cố ý **không cung cấp secrets cho sự kiện không tin cậy**. Cần xem event/policy/env protection, thiết kế job không yêu cầu secret trong nhánh không phù hợp, không dump environment hoặc làm lộ secret ở job có quyền cao.

### Bài tập Q — Một URL chứa credentials

◻SERVICE_URL◻ đã có giá trị. Người vận hành muốn in URL để kiểm tra host. Có an toàn?

**Đáp án:** không mặc định. URL có thể chứa username/password, query token, path nhạy cảm hoặc nội dung nội bộ. Nếu cần kiểm tra **scheme/host**, parse trong chương trình và chỉ in **VALID/INVALID** hoặc một host alias đã được duyệt; tránh ghi raw URL.

### Bài tập R — Tên cấu hình cũng có thể nhạy cảm

Một ứng dụng cho phép khách hàng gọi endpoint “liệt kê mọi tên secret đã cấu hình” nhưng không trả value. Có cần kiểm soát?

**Đáp án:** có. Tên biến có thể tiết lộ thông tin tích hợp, topology, chiến lược authentication hoặc mức độ triển khai. Không cho user không tin cậy khám phá toàn bộ tên; cung cấp **nhãn/mã trạng thái trong allowlist có authorization**.

### Bài tập S — Lỗi SSH không phải MISSING

Client không xác thực được với server; lệnh chẩn đoán chưa chạy. CI lại ghi `service_credential: MISSING` vì exit code nonzero. Lỗi logic ở đâu?

**Đáp án:** không phân biệt **probe execution failure** với **kết quả kiểm tra environment**. Khi chưa chạy được remote probe, trạng thái phải là `UNVERIFIED` hoặc lỗi transport/authentication của SSH, không được suy đoán biến thiếu.

### Bài tập T — Thiết kế checklist kiểm tra cho một job triển khai

**Yêu cầu:** Job cần `SERVICE_TOKEN`, `SERVICE_URL` và `APP_MODE`. Hãy nêu tối thiểu sáu kiểm soát để không lộ bí mật.

**Đáp án mẫu:**

1. Liệt kê **đúng ba tên** trong allowlist, có thể dùng nhãn công khai.
2. Chạy probe trong **đúng job/process/launcher** sẽ dùng cấu hình.
3. Dùng API kiểm tra set/nonempty, không gọi `env`/`printenv` toàn bộ.
4. Không in value, prefix, suffix, hash hay độ dài của token.
5. Không bật `set -x`, verbose/debug logging chứa giá trị, CI command tracing.
6. Kiểm tra `APP_MODE` theo allowlist; URL parse nội bộ và chỉ in `VALID/INVALID`.
7. Phân biệt MISSING, EMPTY, INVALID và UNVERIFIED.
8. Trả exit code rõ, không dùng stderr thô làm bằng chứng duy nhất.
9. Không truyền token qua command-line args/URL hoặc đưa vào artifact/log.
10. Nếu cần kiểm tra credential thật, dùng auth probe riêng với redact/timeout.
11. Test bằng environment **giả lập**, có assert output không chứa canary.
12. Giới hạn quyền CI/service, review scope injection và retention của log.

Đây là đáp án tham khảo. Mỗi ứng dụng phải lựa chọn policy phù hợp **với contract cấu hình và môi trường thực tế**, không mặc định mọi biến có cùng quy tắc rỗng/hợp lệ.

### 19.1. Ba câu hỏi tự vấn trước khi gửi log

1. **Tôi cần biết trạng thái hay thật ra đang chuẩn bị gửi giá trị bí mật ra ngoài?**
2. **Probe đang chạy đúng process/launcher mà ứng dụng thật dùng không?**
3. **Nếu người khác đọc toàn bộ log, có nhìn thấy bất kỳ dữ liệu nào suy ra từ secret ngoài trạng thái đã được duyệt không?**

Nếu chưa trả lời được, không nên xuất environment dump để “debug cho nhanh”.

## 20. Checklist cuối bài: kiểm tra có chọn lọc, không tiết lộ

### 20.1. Trước khi viết lệnh

- **Hợp đồng:** đã biết những tên biến thực sự bắt buộc?
- **Phân loại:** variable là credential, URL, mode, path, boolean hay optional?
- **Allowed names:** danh sách được developer/operator kiểm soát, không do request tự chọn?
- **Nhạy cảm:** tên biến hoặc giá trị có cần che theo policy?
- **Đúng ngữ cảnh:** shell interactive, service, CI, container hay process con?
- **Cách truyền:** export, env injection, secret volume, config file hay secret manager?
- **Quy tắc rỗng:** missing và empty có được phân biệt trong runtime này không?
- **Mức kiểm tra:** presence, format, credential validity hay authorization?

### 20.2. Khi thực thi script

- **Không dump:** tránh `env`, `printenv`, `set`, `Get-ChildItem Env:` hoặc serialize `os.environ`.
- **Không trace secrets:** tránh `set -x`/`bash -x`/debug logger khi kiểm tra.
- **Dùng đúng API:** POSIX `${VAR+x}`, Bash `[[ -v ]]`, PowerShell/.NET Process environment, Python `os.environ`.
- **Không in value:** chỉ nhãn trạng thái `PRESENT/EMPTY/MISSING/INVALID`.
- **Không in suy diễn:** không hiển thị length, hash, prefix, suffix hay base64 của credential.
- **Đúng quoting:** quote path/labels, không đưa secret vào command-line arguments.
- **Đúng exit:** phân biệt lỗi cấu hình với lỗi probe/transport.
- **Không chuyển secrets:** không ghi status check bằng cách copy token vào file tạm/job output.

### 20.3. Khi chẩn đoán từ xa

- **Đúng target:** xác minh Docker/Kubernetes context, namespace, container, account, service.
- **Đúng shell:** shell chỉ được gọi nếu có sẵn và được phép.
- **Không in remote env:** không dùng `ssh host env`, `docker exec ... env` hoặc `kubectl exec ... env`.
- **Không nhầm process:** một `exec` probe mới có thể khác environment của PID 1.
- **Đúng thời điểm:** process đã restart sau khi secret/config được cập nhật chưa?
- **Secret source:** là environment hay file/credential store?
- **Lỗi hạ tầng:** nếu không chạy được probe, báo `UNVERIFIED`, không suy MISSING.

### 20.4. Khi báo cáo/ghi log

- **Output schema:** chỉ chứa nhãn cho phép và trạng thái.
- **Không phản chiếu:** không ghi raw input, exception message chứa URL/token hoặc HTTP headers.
- **Không dựa masking:** CI secret masking không thay việc ngăn output ở nguồn.
- **Kênh:** stdout/stderr/CI artifact/transcript đều được kiểm soát.
- **Retention:** logs có thời hạn và quyền đọc phù hợp.
- **Sự cố:** nếu lộ secret, thực hiện revoke/rotate theo quy trình thay vì chỉ xóa dòng log.
- **Bảo đảm:** phân biệt `PRESENT` với `AUTH_OK`.

### 20.5. Khi kiểm thử

- **Dữ liệu demo:** dùng biến giả và canary, không dùng secrets production.
- **Ba trạng thái:** test unset, empty, nonempty.
- **Ký tự đặc biệt:** thử whitespace, quote, newline, Unicode mà không in value.
- **Tracing:** kiểm tra wrapper không vô tình bật debug có giá trị mở rộng.
- **Context:** test trong child process thật khi cần xác minh export/inheritance.
- **Windows:** test empty/unset behavior theo CMD/PowerShell/runtime mục tiêu.
- **CI:** kiểm tra nhánh có/không được injected secret theo policy.
- **Regression:** assert **output không chứa canary**.

## 21. Tổng kết: biết đủ để sửa lỗi mà không cần biết bí mật

Một hệ thống có thể chẩn đoán **thiếu biến môi trường** mà không phải xuất toàn bộ secrets. Điều cần thiết là một **allowlist các tên được phép kiểm tra**, một **phép thử tồn tại/không rỗng** phù hợp với shell/runtime và **đầu ra chỉ chứa trạng thái**.

Trong POSIX `sh`, `${NAME+x}` giúp phân biệt unset và set, còn `${NAME-}` cho phép kiểm tra khi có `set -u`. Trong Bash, arrays và `[[ -v ]]` giúp kiểm tra nhiều tên nhưng có yêu cầu phiên bản. PowerShell/.NET có API `GetEnvironmentVariable`; CMD `if defined` thường chỉ nên báo MISSING_OR_EMPTY nếu không thể phân biệt. Python, Node.js và .NET có thể validate ngay trong ứng dụng, nơi có environment gần với consumer nhất.

**Tình trạng của môi trường luôn gắn với một process cụ thể.** Terminal, CI runner, systemd service, Scheduled Task và một process `docker exec` có thể nhìn thấy những environment khác nhau. Khi không thể chạy probe, trạng thái đúng là **UNVERIFIED**, không phải tự suy biến MISSING. Một credential **PRESENT** cũng không đồng nghĩa credential đã hợp lệ hoặc có quyền truy cập dịch vụ.

**Quy tắc thực hành:** *Chỉ kiểm tra những biến cần thiết, chỉ báo điều kiện đã được phê duyệt, không in hoặc suy diễn bí mật, và chẩn đoán trong đúng process sẽ sử dụng cấu hình*. Làm như vậy giúp shell scripts, PowerShell, ứng dụng và CI/CD **an toàn hơn, dễ kiểm tra và ít gây rủi ro lộ secrets khi xử lý sự cố**.
