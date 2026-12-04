# Thiết kế ví dụ thực hành trong phạm vi dữ liệu riêng

## 1. Vì sao một bài thực hành shell cũng cần ranh giới dữ liệu?

Khi học dòng lệnh, người học thường muốn dùng ngay `find`, `grep`, `sed`, `tar`, `Get-ChildItem` hoặc một script tự viết trên thư mục thật. Vấn đề là lệnh có thể đọc nhầm tài liệu cá nhân, ghi đè tệp quan trọng, in thông tin nhạy cảm vào log hoặc đi ra ngoài thư mục dự kiến khi gặp symbolic link, biến rỗng và đường dẫn bị ghép sai.

Ví dụ, một bài tập “liệt kê các file cấu hình” có thể vô tình quét cả thư mục chứa token, khóa SSH và tài liệu công việc nếu chạy từ `$HOME` với phạm vi quá rộng. Một script dọn file tạm có thể tác động nhầm thư mục khác nếu biến chứa đường dẫn đích rỗng hoặc không được kiểm tra. Bản thân việc chạy trong container, WSL hay SSH cũng **không mặc định** khiến dữ liệu ngoài phạm vi trở nên an toàn.

Chương **Bảo mật** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` hướng tới việc làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script và tiến trình để tự động hóa **an toàn, dễ kiểm tra**. Bài **“Thiết kế ví dụ thực hành trong phạm vi dữ liệu riêng”** tập trung vào cách tạo phòng thực hành nhỏ, rõ ràng, có thể kiểm chứng mà không phải động vào dữ liệu thật không cần thiết.

**Mục tiêu học tập:**

1. Xác định thế nào là dữ liệu **được sở hữu hoặc được phép sử dụng**, phân biệt với dữ liệu tình cờ truy cập được.
2. Thiết kế bộ dữ liệu **giả lập**, directory riêng, account quyền tối thiểu và các giới hạn được ghi thành văn bản.
3. Viết bài tập chỉ nhận input/output nằm trong phạm vi được cho phép, hạn chế lỗi quoting, wildcard, path traversal và symlink.
4. Phân biệt **stdout**, **stderr**, exit status và log có thể lộ dữ liệu khi dùng Bash, POSIX sh, PowerShell và CMD.
5. Kiểm thử cả trường hợp thành công lẫn thất bại mà không đọc/xóa/sửa file thật ngoài phạm vi.
6. Định nghĩa điều kiện hoàn thành, cleanup, retention và báo cáo kết quả mà không đính kèm secrets.

> **Nguyên tắc xuyên suốt:** Chỉ thực hành trên workspace mới, do bạn quản lý hoặc được cấp quyền rõ ràng, với dữ liệu **synthetic**. Đừng lấy file của người khác, dataset công ty, lịch sử terminal, thư mục home hay cloud bucket làm dữ liệu mẫu nếu chưa có quyền, mục đích và biện pháp phù hợp.

## 2. “Dữ liệu riêng” là một phạm vi được xác định, không phải cảm giác an toàn

“Riêng” không chỉ có nghĩa file nằm trong thư mục cá nhân, file có tên `private` hoặc container chạy dưới user của bạn. Đối với bài thực hành, phải trả lời được **ai được phép**, **được làm gì**, **ở đâu**, **trong bao lâu** và **kết quả được đưa ra đâu**.

| Câu hỏi | Ví dụ câu trả lời đạt yêu cầu | Ví dụ chưa đủ |
|---|---|---|
| **Nguồn dữ liệu?** | File CSV giả lập tự tạo, không chứa thông tin thật | “Lấy đại một file trên máy” |
| **Chủ thể có quyền?** | Người học tạo dữ liệu; runner dùng user riêng không đặc quyền | “Tài khoản này đọc được là được phép” |
| **Phạm vi đọc?** | Chỉ `input/events.csv` trong workspace thí nghiệm | “Tìm tất cả file trong home” |
| **Phạm vi ghi?** | Chỉ `output/summary.txt` mới tạo | “Ghi đè đường dẫn do người dùng nhập” |
| **Mạng?** | Không cần gọi mạng; không upload artifacts | “Cứ gửi output lên endpoint test” |
| **Thời gian lưu?** | Giữ tới khi người học kiểm tra, rồi dọn đúng workspace | “Không cần quan tâm log/cache/backup” |
| **Bằng chứng?** | Count, exit code, tên ca thử, kết quả không nhạy cảm | Dump raw data, toàn bộ env và terminal history |

**Quyền kỹ thuật không thay thế sự cho phép.** File thế giới-đọc-được vẫn có thể là tài liệu không được phép dùng cho bài tập; quyền truy cập vào hệ thống không chứng minh người dùng được quyền công khai hoặc xử lý theo mọi mục đích.

### 2.1. Phân loại dữ liệu cho hoạt động học

- **Dữ liệu tổng hợp (synthetic):** hàng và giá trị giả, không đại diện cho người thật; lựa chọn mặc định.
- **Dữ liệu công khai được cấp phép:** chỉ dùng nếu điều khoản/phạm vi cho phép; vẫn phải kiểm tra độ tin cậy và thông tin nhạy cảm bị đưa nhầm.
- **Dữ liệu cá nhân hoặc nội bộ thật:** chỉ dùng khi bài học bắt buộc và có quyền, chính sách lưu trữ, truy cập, masking và phê duyệt; **không cần** cho các ví dụ trong bài này.
- **Secrets/credentials:** token, API keys, private keys, mật khẩu; không đưa vào fixtures, source code, terminal transcript, ảnh chụp màn hình hoặc bài nộp.

Không thể làm dữ liệu thật trở thành synthetic chỉ bằng cách đổi tên cột hoặc thay một chữ số. Một tập dữ liệu có thể vẫn tái nhận dạng nếu giữ các giá trị đặc trưng hoặc nhiều trường kết hợp.

### 2.2. Ba ranh giới cần kiểm soát

```mermaid
flowchart LR
    A["Input giả lập đã được duyệt"] --> B["Workspace bài tập"]
    B --> C["Script / CLI quyền tối thiểu"]
    C --> D["Output aggregate"]
    C --> E["Diagnostics được giới hạn"]
    X["Home, credentials, dữ liệu người khác"] -. "KHÔNG thuộc phạm vi" .-> B
    C -. "Không upload/log toàn bộ" .-> Y["Mạng / CI artifacts / shared logs"]
```

1. **Ranh giới đầu vào:** script chỉ mở file do bài thực hành khai báo; không khám phá thêm bằng wildcard hoặc recursive scan ngoài nhu cầu.
2. **Ranh giới thực thi:** process chạy bằng identity cần thiết, dùng tools đáng tin, không tự nâng quyền, không chạy command text từ dữ liệu.
3. **Ranh giới đầu ra:** kết quả được tổng hợp, đặt trong output directory riêng, log không tiết lộ records hay secrets; không tự gửi ra nơi khác.

### 2.3. Mục đích và retention là một phần của thiết kế

Một bài thực hành đúng về kỹ thuật vẫn có thể tạo rủi ro nếu giữ file demo kèm dữ liệu thật trong thư mục sync cloud, log CI công khai hoặc share của cả nhóm. Trước khi chạy, quyết định workspace nằm ở đâu, ai đọc được và ai chịu trách nhiệm xóa khi hết nhu cầu. Nếu phải dùng môi trường doanh nghiệp, hãy dùng project/runner được quản trị cho phép.

## 3. Threat model tối thiểu cho một bài thực hành

Mục tiêu không phải xây một hệ thống chống mọi kiểu tấn công, mà là nhận diện lỗi có khả năng xảy ra và thiết kế bài tập tránh chúng.

| Tài sản | Sai sót/đe dọa | Hậu quả | Kiểm soát ưu tiên |
|---|---|---|---|
| File bên ngoài lab | Đường dẫn sai hoặc biến rỗng | Đọc/ghi nhầm | Root workspace riêng, input cố định, validation |
| File cá nhân | Recursive scan quá rộng | Lộ thông tin | Chỉ đọc fixtures; không quét `$HOME` |
| Secrets | `set -x`, env dump, log raw input | Secret bị lưu vào transcript | Không dùng secret thật, redaction và log policy |
| Tệp kết quả | Ghi đè file tồn tại | Mất dữ liệu | Tên output kiểm soát, no-overwrite/atomic write |
| Filesystem boundary | Symlink, `..`, reparse point | Vượt phạm vi | Không nhận arbitrary paths trong lab; kiểm tra qua API phù hợp |
| Command execution | `eval`, `Invoke-Expression`, `cmd /c` với input | Command injection | Arguments riêng, allowlist thao tác |
| Build/CI log | In quá nhiều dữ liệu | Lộ qua artifact/retention | In counts/status, không in hàng dữ liệu |
| CPU/RAM/ổ đĩa | File quá lớn, vòng lặp không giới hạn | Cạn tài nguyên | Giới hạn size, timeout, quotas |
| Process khác | Chạy bằng quyền admin/root không cần | Tác động ngoài bài | User không đặc quyền, thư mục demo |
| Dữ liệu sau khi học | Cleanup thiếu kiểm soát hoặc quá rộng | Rò rỉ hoặc xóa nhầm | Retention có kế hoạch, dọn theo danh sách đã tạo |

### 3.1. Bốn câu hỏi trước mỗi lệnh

1. Lệnh **có thể đọc** những đường dẫn nào sau expansion/globbing?
2. Lệnh **có thể ghi, đổi quyền hoặc xóa** gì, bao gồm file tạm và log?
3. Lệnh **có thể gọi process/endpoint** nào, và các quyền nào được kế thừa?
4. Nếu một biến trống, path có khoảng trắng, output thất bại hoặc người dùng dừng giữa chừng, **hậu quả tệ nhất** là gì?

Không trả lời được thì thu hẹp scope hoặc thay bằng ví dụ chỉ đọc.

## 4. Định nghĩa contract của phòng thực hành

Đề bài mẫu: **đọc một file CSV synthetic gồm các sự kiện kiểm thử và in tổng số kết quả ALLOW/DENY**, không in từng record, không làm thay đổi input và không đi ra mạng.

```text
Lab:
  input/observations.csv   (synthetic)
  output/summary.txt       (chỉ viết khi workflow yêu cầu)

Input:
  id,environment,result
  DEMO001,stage,ALLOW
  DEMO002,stage,DENY
  DEMO003,test,ALLOW
  DEMO004,test,ALLOW

Expected aggregate:
  allowed=3 denied=1

Failure policy:
  input không tồn tại -> nonzero, stderr rõ
  schema sai -> nonzero, không ghi output sai
  output path không ghi được -> nonzero, giữ input nguyên
  không có stdin/TTY -> không hỏi người dùng
```

Các mã `DEMO001` là giả lập, không phải ID thật. Mẫu cố ý không chứa mật khẩu, địa chỉ email, IP cá nhân, URL nội bộ, danh sách user hoặc thông tin nhân sự.

### 4.1. Tiêu chí thành công kỹ thuật

**PASS** khi chỉ mở đúng input, đếm đúng 3/1, stdout chỉ chứa aggregate, stderr trống trên success, exit code là 0, và không có tệp ngoài workspace bị thay đổi. **FAIL** khi có record-level output, script tự quét directory khác, tạo file bất ngờ hoặc gọi mạng.

Đếm số dòng chỉ là một ví dụ học tập: số aggregate vẫn có thể là dữ liệu nhạy cảm đối với dataset thật nhỏ. Chính vì vậy bài này sử dụng **dữ liệu hoàn toàn giả lập**; không dùng lập luận “chỉ là count nên công khai được” để xử lý dữ liệu thật.

## 5. Thiết kế workspace riêng trên POSIX: tạo mới, ít quyền, không dùng dữ liệu sẵn có

Với bài tập Unix-like, cách dễ hiểu là tạo **một thư mục mới có tên khó trùng** trong vùng tạm được cho phép, rồi tạo đúng các file mẫu ở đó. Không yêu cầu người học chạy với `sudo`, không sử dụng thư mục của người khác và không chạm vào repository ngoài hai file bài học được giao.

### 5.1. Sơ đồ directory mong đợi

```text
<lab-root>/                    # tạo mới cho đúng một lần thực hành
├── .lab-marker               # chỉ để tránh dùng nhầm thư mục khi học
├── input/
│   └── observations.csv      # dữ liệu synthetic, chỉ đọc khi phân tích
└── output/                   # kết quả demo, không tự upload
```

Directory `input` không dùng làm chỗ đặt file tải từ hệ thống thật. `output` được tạo riêng; nếu xuất hiện dữ liệu ngoài kế hoạch, bài tập phải dừng và điều tra thay vì tự xóa.

### 5.2. Script khởi tạo phòng thực hành chỉ tạo file trong root mới

Ví dụ dưới đây là **nội dung file giả định** `setup-lab.sh`, để người học lưu và chạy **trong workspace thuộc quyền mình**. Mẫu hướng đến POSIX sh trên Unix có tiện ích `mktemp`, `mkdir`, `printf`; trên môi trường không có `mktemp -d TEMPLATE` tương thích phải dùng API tạo directory an toàn của platform.

```sh
#!/bin/sh
set -eu
umask 077

temp_parent=${TMPDIR:-/tmp}
if [ ! -d "$temp_parent" ]; then
    printf 'ERROR: temporary parent unavailable\n' >&2
    exit 73
fi

lab_root=$(mktemp -d "$temp_parent/shell-private-lab.XXXXXX") || {
    printf 'ERROR: could not create private lab\n' >&2
    exit 73
}

mkdir "$lab_root/input" "$lab_root/output" || exit 73
printf '%s\n' 'synthetic-shell-lab-v1' > "$lab_root/.lab-marker"

printf '%s\n' \
  'id,environment,result' \
  'DEMO001,stage,ALLOW' \
  'DEMO002,stage,DENY' \
  'DEMO003,test,ALLOW' \
  'DEMO004,test,ALLOW' \
  > "$lab_root/input/observations.csv"

# stdout chỉ có đường dẫn root để một runner có thể nhận làm input;
# chẩn đoán đi qua stderr, không in dữ liệu records.
printf '%s\n' "$lab_root"
```

**Ý nghĩa bảo vệ:** `umask 077` hạn chế quyền truy cập của file và directory mới theo mode bits Unix; `mktemp -d` tạo directory với tên duy nhất do tiện ích sinh ra, tránh tự chọn tên cố định dùng chung. Các file trong `input` là giá trị giả. Chương trình không gọi mạng, không đọc `$HOME`, không liệt kê filesystem rộng và không tự xóa gì.

**Giới hạn:** `umask` không vượt qua ACL, quyền của mount, identity hoặc hành vi filesystem; `mktemp` và parent directory còn phụ thuộc platform. Nếu biến `TMPDIR` được kiểm soát bởi bên không tin cậy, không xem đường dẫn nhận từ đó là security boundary. Trên môi trường có threat model mạnh, vị trí temporary root phải được launcher quyết định và xác minh.

### 5.3. Không dùng tên directory dự đoán được

Một mẫu như `mkdir /tmp/my-lab` dễ bị đụng với lần chạy khác; tệ hơn, khi code có bước ghi đè, một directory/file/symlink đã tồn tại có thể dẫn tới sai đường dẫn. Dùng cơ chế tạo **đối tượng mới atomically** do hệ thống hoặc runtime cung cấp, không tự ghép timestamp/PID rồi coi là đủ.

### 5.4. Không xóa bài tập ngay khi kết thúc

Bài này cố ý **để lại** workspace để người học đối chiếu file và quyền trước khi dọn. Cleanup là một bước riêng với xác minh đường dẫn do chính phiên học tạo. Không đưa `rm -rf "$lab_root"` vào một script có thể nhận root từ input tùy ý rồi tin rằng một kiểm tra prefix string là đủ an toàn.

## 6. Mẫu POSIX sh: chỉ đọc file synthetic và in kết quả tổng hợp

Đây là nội dung file `summarize-lab.sh`. Script nhận **một argument là root của lab do `setup-lab.sh` tạo**, đọc file tên cố định, kiểm tra schema/giá trị giả lập và chỉ in aggregate:

```sh
#!/bin/sh
set -eu
umask 077

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s LAB_ROOT\n' "$0" >&2
    exit 64
fi

lab_root=$1
marker="$lab_root/.lab-marker"
input="$lab_root/input/observations.csv"

if [ ! -d "$lab_root" ] ||
   [ -L "$lab_root" ] ||
   [ ! -f "$marker" ] ||
   [ -L "$marker" ] ||
   [ ! -f "$input" ] ||
   [ -L "$input" ]; then
    printf 'ERROR: invalid lab structure\n' >&2
    exit 66
fi

if [ "$(cat "$marker")" != 'synthetic-shell-lab-v1' ]; then
    printf 'ERROR: unexpected lab marker\n' >&2
    exit 66
fi

if ! command -v awk >/dev/null 2>&1; then
    printf 'ERROR: awk is required\n' >&2
    exit 69
fi

if summary=$(awk -F, '
  NR == 1 {
    if ($0 != "id,environment,result") invalid = 1
    next
  }
  (NF != 3 || $1 !~ /^DEMO[0-9][0-9][0-9]$/ || $2 !~ /^(stage|test)$/ || $3 !~ /^(ALLOW|DENY)$/) {
    invalid = 1
    next
  }
  $3 == "ALLOW" { allowed++ }
  $3 == "DENY"  { denied++  }
  END {
    if (NR < 2 || invalid) exit 65
    printf "allowed=%d denied=%d\n", allowed, denied
  }
' "$input"); then
    printf '%s\n' "$summary"
else
    printf 'ERROR: invalid or unreadable synthetic input\n' >&2
    exit 65
fi
```

Chương trình không có tùy chọn chọn **arbitrary filename**; nó ghép các tên file cố định dưới root lab và không dùng recursive search, `eval`, ghi output hoặc network. Mẫu `cat`/`awk` có thể được thay bởi executable đã được xác minh nếu công việc cần chạy dưới quyền cao; trong bài tập không dùng quyền cao.

### 6.1. Kết quả mong đợi

```text
allowed=3 denied=1
```

**Đây là kết quả mong đợi khi chạy trên fixture được tạo ở mục 5, không phải kết quả thực thi đã được xác nhận trên máy người học.** Nếu file bị sửa sai schema hoặc bị thiếu, script trả mã lỗi và không in report aggregate giả.

### 6.2. Vì sao marker và `-L` chưa đủ làm sandbox?

File `.lab-marker` là dấu nhận diện để **tránh nhầm lẫn do bất cẩn**, không phải token bảo mật: người có quyền ghi có thể sao chép nó. POSIX `[ -L "$input" ]` kiểm tra symbolic link cuối cùng ở thời điểm kiểm tra, nhưng directory cha có thể bị thay bằng symlink, hard link có thể trỏ cùng inode và vẫn tồn tại race **TOCTOU** giữa kiểm tra và mở file.

Không dùng ví dụ này để xử lý đường dẫn từ kẻ tấn công có quyền sửa directory hoặc dữ liệu thực đặc biệt nhạy cảm. Khi cần boundary thật, dùng file-descriptor-relative operations, `openat`/`openat2` với flags phù hợp trên OS hỗ trợ, bảo vệ owner/ACL của directory và thực hiện authorization tại lớp ứng dụng.

### 6.3. Không nhầm sự cố dữ liệu với thành công

Kiểm tra status ngay sau thao tác; không đặt `echo done` cuối script để vô tình ghi đè exit status của bước phân tích. Trên POSIX sh, nếu thêm pipeline `awk ... | tee report`, status thường phản ánh stage cuối; điều đó có thể che lỗi producer. Hãy thu status producer và kiểm tra nội dung output trước khi coi là PASS.

## 7. Kịch bản người học: tạo lab rồi chạy script bằng non-interactive shell

Khi đã lưu hai script ví dụ trong một directory riêng, người học có thể chạy các bước minh họa:

```sh
# Chạy theo shell thực sự được yêu cầu; không dùng sudo.
lab_root=$(sh ./setup-lab.sh) || exit $?

# In lại path chỉ trong terminal riêng của bạn để kiểm tra;
# không đưa raw path/dữ liệu thực lên public CI logs.
printf 'Lab root: %s\n' "$lab_root"

sh ./summarize-lab.sh "$lab_root"
```

Nếu `setup-lab.sh` lỗi thì không chạy bước hai. Nếu `summarize-lab.sh` thành công, nó chỉ in số tổng hợp. Dấu quote trong `"$lab_root"` bảo toàn đường dẫn có khoảng trắng; không dùng command substitution chứa dữ liệu không đáng tin để ghép thành shell code.

### 7.1. Các bài kiểm tra nhỏ, không phá dữ liệu

- Chạy với thiếu argument: mong đợi usage + nonzero.
- Chạy với một directory demo khác **không có marker**: mong đợi nonzero, không liệt kê nó.
- Sửa bản sao fixture synthetic trong lab để thêm `result=UNKNOWN`: mong đợi báo invalid schema, không in aggregate như thể hợp lệ.
- Đặt workspace ở parent có tên chứa khoảng trắng, nếu hệ điều hành/runner cho phép: mong đợi vẫn đọc đúng nhờ quoting.
- Chạy stdin đóng: `sh ./summarize-lab.sh "$lab_root" </dev/null` trên Unix; script không được yêu cầu gõ Enter.

Các negative tests chỉ thao tác trong lab mới tạo. Không thử bằng cách đổi quyền file thật, di chuyển dữ liệu người khác hoặc yêu cầu root.

## 8. Mẫu PowerShell: tạo dữ liệu giả lập trong thư mục mới của phiên

Windows PowerShell 5.1 và PowerShell 7 có các công cụ làm việc với file/path khác POSIX sh. Ví dụ tiếp theo giữ cùng contract với lab CSV, nhưng không sử dụng Bash alias, `chmod` hay `rm`. Người học chạy trong account của mình, không chạy elevated.

### 8.1. Khởi tạo bằng API .NET và PowerShell

Nội dung file giả định `New-PrivateLab.ps1`:

```powershell
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

try {
    $parent = [System.IO.Path]::GetTempPath()
    $suffix = [guid]::NewGuid().ToString('N')
    $labRoot = Join-Path -Path $parent -ChildPath "shell-private-lab-$suffix"

    # Không dùng -Force: tránh chủ động dùng lại directory có sẵn.
    New-Item -ItemType Directory -Path $labRoot -ErrorAction Stop |
        Out-Null
    $inputDir = Join-Path -Path $labRoot -ChildPath 'input'
    $outputDir = Join-Path -Path $labRoot -ChildPath 'output'
    New-Item -ItemType Directory -Path $inputDir -ErrorAction Stop |
        Out-Null
    New-Item -ItemType Directory -Path $outputDir -ErrorAction Stop |
        Out-Null

    $marker = Join-Path -Path $labRoot -ChildPath '.lab-marker'
    $csv = Join-Path -Path $inputDir -ChildPath 'observations.csv'
    $utf8NoBom = [System.Text.UTF8Encoding]::new($false)

    [System.IO.File]::WriteAllText(
        $marker, 'synthetic-shell-lab-v1', $utf8NoBom
    )
    $lines = @(
        'id,environment,result'
        'DEMO001,stage,ALLOW'
        'DEMO002,stage,DENY'
        'DEMO003,test,ALLOW'
        'DEMO004,test,ALLOW'
    )
    [System.IO.File]::WriteAllText(
        $csv,
        ($lines -join [Environment]::NewLine) + [Environment]::NewLine,
        $utf8NoBom
    )

    # Chỉ trả về path của lab cho caller, không in dữ liệu hay secrets.
    Write-Output $labRoot
}
catch {
    [Console]::Error.WriteLine('ERROR: could not create synthetic lab')
    exit 73
}
```

**Giới hạn cần hiểu:** `Guid.NewGuid()` làm tên khó trùng, nhưng không tự tạo một sandbox hay bảo đảm directory chỉ có một user đọc được. `New-Item` kế thừa quyền/ACL theo thư mục cha và nền tảng. Trên Windows, cần xem ACL thật của directory. Trên Linux/macOS chạy PowerShell, cơ chế quyền là Unix-like; không áp nguyên Windows ACL.

Trong bài học, điều kiện tiên quyết là **temp parent thuộc môi trường tin cậy của user**, không có người khác thay thế tùy ý path giữa các bước. Một runner chịu input/đối thủ không tin cậy cần dùng API tạo và mở directory qua handles an toàn hơn, kiểm tra identity và phân quyền tại chỗ.

### 8.2. Đọc và xác minh dữ liệu giả lập mà không in record

File giả định `Get-LabSummary.ps1`:

```powershell
param(
    [string]$LabRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($LabRoot)) {
    [Console]::Error.WriteLine('Usage: Get-LabSummary.ps1 -LabRoot PATH')
    exit 64
}

try {
    $markerPath = Join-Path -Path $LabRoot -ChildPath '.lab-marker'
    $csvPath = Join-Path -Path $LabRoot -ChildPath 'input'
    $csvPath = Join-Path -Path $csvPath -ChildPath 'observations.csv'

    if (-not (Test-Path -LiteralPath $markerPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $csvPath -PathType Leaf)) {
        throw 'Invalid synthetic lab'
    }

    $marker = [System.IO.File]::ReadAllText($markerPath)
    if ($marker -ne 'synthetic-shell-lab-v1') {
        throw 'Unexpected lab marker'
    }

    $file = Get-Item -LiteralPath $csvPath -Force -ErrorAction Stop
    if (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Refusing reparse-point input'
    }

    $rows = @(Import-Csv -LiteralPath $csvPath -Encoding UTF8)
    if ($rows.Count -eq 0) {
        throw 'Empty or invalid CSV'
    }

    $columns = @($rows[0].PSObject.Properties.Name)
    if ($columns.Count -ne 3 -or
        $columns[0] -ne 'id' -or
        $columns[1] -ne 'environment' -or
        $columns[2] -ne 'result') {
        throw 'Unexpected CSV columns'
    }

    $allow = 0
    $deny = 0
    foreach ($row in $rows) {
        if ($row.id -cnotmatch '^DEMO[0-9]{3}$' -or
            $row.environment -cnotmatch '^(stage|test)$' -or
            $row.result -cnotmatch '^(ALLOW|DENY)$') {
            throw 'Invalid synthetic record'
        }
        if ($row.result -ceq 'ALLOW') { $allow++ } else { $deny++ }
    }

    Write-Output "allowed=$allow denied=$deny"
    exit 0
}
catch {
    [Console]::Error.WriteLine('ERROR: invalid or unreadable lab input')
    exit 65
}
```

Ở đây `-LiteralPath` ngăn PowerShell diễn giải wildcard trong tên path truyền vào các cmdlet tương ứng. `Import-Csv` phân tích CSV theo semantics PowerShell; phép kiểm tra thêm giới hạn header và giá trị giả lập. Một số lỗi malformed CSV phức tạp hoặc duplicate headers có thể được parser xử lý khác; bài học **không khẳng định mẫu này là CSV validator đầy đủ**.

`ReparsePoint` và `Test-Path` không loại bỏ mọi đường dẫn liên kết ở **các directory cha**, hard links, filesystem redirection hay race giữa check/open. Trong môi trường bị đối thủ kiểm soát, phải xác thực các path components và dùng API handles/ACL thích hợp.

### 8.3. Chạy như một job không cần profile/prompt

Ví dụ trong PowerShell CLI:

```powershell
# Trong thư mục chứa hai script demo tự tạo:
$labRoot = & ./New-PrivateLab.ps1
if (-not $labRoot) { throw 'Lab setup failed' }

# Chỉ chạy trên lab vừa tạo, không quét Documents/Home.
& ./Get-LabSummary.ps1 -LabRoot $labRoot
```

Đối với CI hoặc Scheduled Task, cấu hình chạy PowerShell với `-NoProfile -NonInteractive -File`, truyền path rõ và kiểm tra **process exit code**. Các script demo đặt trong cùng process ở ví dụ minh họa không thay thế test end-to-end về mã thoát của launcher.

### 8.4. ACL của lab trên Windows phải được xem trong ngữ cảnh thật

```powershell
# Chỉ đọc ACL của directory do chính bạn tạo, trên Windows:
Get-Acl -LiteralPath $labRoot |
    Select-Object Owner, AccessToString
```

Không xem `Get-Acl` trên đường dẫn tùy ý là phép kiểm tra toàn bộ khả năng truy cập thực: quyền còn phụ thuộc token, group membership, deny entries, share permissions, inherited ACL và policy khác. Không sửa ACL của thư mục chung hoặc `icacls` toàn bộ cây thư mục chỉ để làm bài.

## 9. CMD batch: giữ phạm vi nhỏ và thừa nhận giới hạn parser

CMD có quy tắc expansion và quoting khác cả Bash lẫn PowerShell. Trong batch, các ký tự `%`, `!`, `^`, `&`, `|`, `<` và `>` có thể thay nghĩa tùy ngữ cảnh.

Một bài tập CMD an toàn nên bắt đầu bằng **đường dẫn do người học tạo và biết trước**, đọc file demo duy nhất, không nhận filename bất kỳ từ Internet, email hoặc từ người dùng khác. Ví dụ minh họa basic flow trong `Check-Lab.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
  1>&2 echo Usage: Check-Lab.cmd LAB_ROOT
  endlocal & exit /b 64
)

if not exist "%~1\.lab-marker" (
  1>&2 echo ERROR: not a demo lab
  endlocal & exit /b 66
)

if not exist "%~1\input\observations.csv" (
  1>&2 echo ERROR: demo input missing
  endlocal & exit /b 66
)

echo Lab input exists
endlocal & exit /b 0
```

Đây **không phải một sandbox cho path không tin cậy** và cũng không kiểm tra nội dung CSV. CMD percent expansion có thể làm thay đổi một số tên đường dẫn có ký tự đặc biệt; quotation không giải quyết hết metacharacter cases. Với arbitrary Windows paths và bài toán bảo mật nghiêm túc, nên sử dụng PowerShell `-LiteralPath` hoặc API xử lý path trong một ngôn ngữ lập trình phù hợp.

**DOSKEY macros không phải dependency đáng tin của batch**, CMD AutoRun cũng có thể thay hành vi theo process context. Trong automation, `cmd /d /c` giúp giảm một loại startup customization nhưng không cô lập dữ liệu; batch phải kiểm tra mã thoát của công cụ thực.

## 10. Kiểm soát scope của đường dẫn: không phải cứ có quote là được phép truy cập

Đường dẫn là một trong những đầu vào rủi ro nhất của shell automation. Quote đúng giúp bảo toàn argument boundary, nhưng **không** giới hạn file mà chương trình có quyền mở.

### 10.1. Bốn lỗi độc lập cần phân biệt

| Lỗi | Ví dụ khái niệm | Quote có giải quyết không? |
|---|---|---|
| **Word splitting** | `$path` không quote thành nhiều arguments | Thường có, dùng `"$path"` |
| **Wildcard expansion** | `*.csv` mở rộng thành nhiều file | Quote ngăn expansion khi cần literal |
| **Path traversal** | `subdir/../../outside.txt` | **Không** |
| **Symlink/reparse point** | File trong lab trỏ ra ngoài | **Không** |
| **Option injection** | Filename `--output=/other` bị target hiểu là flag | Không nhất thiết |
| **TOCTOU** | File bị thay sau khi kiểm tra | **Không** |
| **Authorization** | Người dùng yêu cầu file mình không được phép xử lý | **Không** |

Vì vậy pipeline kiểm tra input cần tách **cú pháp arguments**, **giới hạn filesystem**, **quyền nghiệp vụ** và **tính toàn vẹn của đối tượng mở**.

### 10.2. Vì sao chỉ kiểm tra prefix string là không đủ?

```text
Allowed directory: /work/private-lab
Proposed path:     /work/private-lab/../other-team/file.txt

String prefix:     YES
Actually inside:   NO
```

Một phép kiểm tra `path.StartsWith(root)` còn có thể chấp nhận `/work/private-lab-copy`. So sánh path phải xét separators, normalized segments, canonical path và case-sensitivity của filesystem. **Dù vậy** phép `realpath`/`Resolve-Path` tại một thời điểm vẫn có race nếu attacker được quyền thay symlink giữa validation và open.

Trong lab do chính người học tạo và không có đối thủ thay filesystem, có thể giới hạn input bằng **tên cố định** như `input/observations.csv`, không nhận chuỗi path tùy ý. Trong dịch vụ xử lý dữ liệu không tin cậy, dùng APIs mở file theo directory handle và policy no-follow/resolve-beneath thích hợp của OS, đồng thời yêu cầu authorization cho từng đối tượng.

### 10.3. Symlink đến file ngoài lab

Một symbolic link nằm trong `input` có thể trỏ đến file ở `$HOME` hoặc ổ đĩa khác. Lệnh `cat "$lab_root/input/file.csv"` thường theo liên kết và **đọc target**, dù path ban đầu có vẻ nằm trong lab. Một số công cụ copy/backup còn có cờ đi theo link khi duyệt cây directory.

**Cách tổ chức bài tập:** không cần tạo liên kết trỏ tới dữ liệu thật để “thử hack”. Nếu muốn học riêng symlink, hãy tạo **hai file đều giả lập** trong một workspace riêng rồi kiểm tra tool xử lý link thế nào. Với bài aggregate, đơn giản hơn là **từ chối input symlink** và không recursively follow directory links.

### 10.4. Hard link và directory swap

Kiểm tra `-L` hoặc attribute ReparsePoint chỉ phát hiện một số dạng liên kết. **Hard link** có thể cùng inode/file object với file ngoài lab trên filesystem cho phép; quyền ghi directory cha có thể cho phép thay file hoặc một parent directory bằng link khác. Nếu dữ liệu được mở từ vùng người khác có thể ghi, cần bảo vệ directory ownership/ACL và dùng file handles theo cách giảm race.

### 10.5. Tránh tự coi biến môi trường là trusted path

Những biến như `HOME`, `TMPDIR`, `PWD`, `PATH` hoặc `$env:TEMP` có thể thay theo runner, user và process. Chúng hữu ích để tìm defaults, nhưng **không tự là authorization boundary**. Với job quan trọng, launcher phải provision workspace root và permissions, rồi truyền **reference đáng tin** vào script.

## 11. Quoting và tách arguments: bảo vệ dữ liệu khỏi bị biến thành lệnh

Trong chương trình học shell, một mục tiêu quan trọng là phân biệt **đầu vào dữ liệu** với **cú pháp điều khiển**. Đây là điều kiện cần trước khi nói tới phạm vi dữ liệu riêng.

### 11.1. POSIX sh: truyền từng argument rõ ràng

```sh
# Hai arguments độc lập, ngay cả khi filename có space:
some-tool --input "$lab_root/input/my report.csv"

# Không làm việc với output của glob ngoài phạm vi:
# some-tool /home/*/Documents/*.csv
```

Giả định `some-tool` tồn tại và có hợp đồng `--input`; đây là **cú pháp minh họa**, không phải lệnh cần chạy. Một chuỗi như `"; other-command"` là dữ liệu khi nằm trong quoted argument, nhưng có thể trở thành shell code nếu được ghép vào command string rồi `eval`.

### 11.2. Tránh `eval` và shell command string

```sh
# ANTI-PATTERN, KHÔNG chạy:
# command_text="grep -F $pattern $filename"
# eval "$command_text"
```

Vấn đề không đơn giản là thiếu cặp nháy: `eval` chạy **một lần parse mới** trên string đã ghép. Những ký tự đến từ input có thể được diễn giải như code. Tương tự, PowerShell `Invoke-Expression` và CMD `cmd /c` với command string ghép từ dữ liệu thêm tầng parser cần kiểm soát.

### 11.3. Dùng argument-list API khi gọi từ chương trình khác

```python
import subprocess

# Ví dụ chỉ đọc, giả định Unix path thuộc lab đã được cho phép.
result = subprocess.run(
    ["/usr/bin/grep", "-F", "--", "ALLOW", "/lab/input/observations.csv"],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=False,
)

if result.returncode not in (0, 1):
    raise RuntimeError("Synthetic data check failed")
```

Mảng strings làm rõ argument boundaries và `shell=False` là mặc định của `subprocess.run([...])`. Nhưng vẫn phải kiểm tra **executable path đáng tin**, input được phép, output size, encoding và return code theo hợp đồng target. Đoạn ví dụ chỉ kiểm tra mã lỗi; nó **không** là bộ xác minh đầy đủ và không dùng để đọc path ngoài lab.

### 11.4. Option injection vẫn tồn tại khi không dùng shell

Một filename do người dùng đặt bắt đầu bằng `-` có thể bị `grep`, `tar` hoặc tool khác hiểu là option. Khi tool hỗ trợ `--`, dùng nó để kết thúc danh sách options trước operands. Nếu tool không hỗ trợ, phải chọn convention/API khác và test đầu vào đặc biệt. Không tin rằng “truyền bằng array” tự ngăn mọi hành vi nguy hiểm của chương trình đích.

### 11.5. PowerShell: `-LiteralPath` và native command là hai chuyện khác

`Get-Content -LiteralPath $path` thường giúp tránh wildcard interpretation của PowerShell provider. Nhưng gọi native executable bằng `& $exe @args` phải theo hợp đồng argument parser của process đích; phiên bản PowerShell và Windows native argv handling có thể khác. Test input có dấu cách, empty argument, embedded quote và Unicode với **fixture in argv**, không chỉ dựa vào console display.

### 11.6. CMD: đừng chọn batch làm parser cho path tùy ý nếu không cần

CMD dùng percent expansion và delayed expansion riêng; `!`, `%`, `^`, `&`, `|` và quote có thể tạo sai lệch dù path là “hợp lệ trên Windows”. Với bài học này, batch chỉ dùng để nhận diện lab theo mẫu nhỏ. Nếu hệ thống phải nhận arbitrary filenames, dùng API filesystem và API process không cần CMD làm interpreter trung gian.

## 12. Ghi output an toàn: không ghi đè ngoài ý muốn và không lẫn dữ liệu nhạy cảm

Một bài thực hành xử lý file không chỉ cần phạm vi **đọc**, mà còn phạm vi **ghi**. Hãy tách hai chế độ:

- **Preview:** chỉ tính kết quả rồi in stdout hoặc trả một object; không tạo output file.
- **Commit:** ghi đúng một output artifact đã được kiểm tra trong thư mục được provision; không tự thay input.

Trong bài này, `summarize-lab.sh` thuộc chế độ Preview. Nếu cần file kết quả, chỉ ghi vào `output/summary.txt` của workspace demo và giữ bản dữ liệu input nguyên vẹn.

### 12.1. Vì sao redirect bằng `>` cần được review?

```sh
# Ví dụ chỉ dành cho output file MỚI trong lab:
sh ./summarize-lab.sh "$lab_root" > "$lab_root/output/summary.txt"
```

Shell có thể mở/truncate destination **trước khi command chính bắt đầu chạy**. Nếu `summary.txt` đã chứa kết quả cũ hoặc là symbolic link, bạn có thể làm mất nội dung hoặc ghi ra ngoài. Quote path không ngăn truncate. Không chạy ví dụ redirect này trong môi trường có output từ lần trước khi chưa quyết định overwrite policy.

### 12.2. Ghi tệp tạm cùng directory rồi kiểm tra

Với một lab local **do chính người học kiểm soát và không có đối thủ cùng quyền sửa directory**, một trình tự thận trọng hơn:

```sh
#!/bin/sh
set -eu
umask 077

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s LAB_ROOT\n' "$0" >&2
    exit 64
fi

lab_root=$1
out="$lab_root/output/summary.txt"
if [ ! -d "$lab_root/output" ] ||
   [ -e "$out" ] ||
   [ -L "$out" ]; then
    printf 'ERROR: output directory missing or report exists\n' >&2
    exit 73
fi

temp=$(mktemp "$lab_root/output/.summary.XXXXXX") || exit 73

if sh ./summarize-lab.sh "$lab_root" > "$temp"; then
    if [ -e "$out" ] || [ -L "$out" ]; then
        printf 'ERROR: report appeared; temporary file retained\n' >&2
        exit 73
    fi
    mv "$temp" "$out" || exit 73
    printf 'Report created inside the lab\n'
else
    printf 'ERROR: summary failed; temporary file retained\n' >&2
    exit 65
fi
```

Đây là code **minh họa ở phạm vi lab** với executable `mktemp`/`mv` tương thích, không phải cơ chế secure no-overwrite chống đối thủ. Giữa bước kiểm tra `[ -e "$out" ]` và `mv`, một process khác có quyền ghi có thể tạo/thay file, dẫn tới race; `mv` thông thường có thể overwrite destination. Nếu cần đảm bảo **không được phép overwrite trong hoàn cảnh cạnh tranh**, dùng API exclusive-create hoặc no-replace rename được OS hỗ trợ qua directory handles, không tự tin vào preflight string check.

File tạm cố ý được **giữ lại khi lỗi** để người học kiểm tra trong lab rồi dọn sau, không gọi lệnh xóa rộng. Trong ứng dụng thật cần quy định vòng đời file tạm, quotas, exception handling và cơ chế dọn có thẩm quyền. Việc cùng directory thường giúp rename tránh cross-filesystem move, nhưng không tự bảo đảm đã flush bền vững xuống storage.

### 12.3. Một luồng xử lý với postcondition rõ

```text
Validate trusted lab
      |
Read synthetic input
      |
Check schema and derive aggregate
      |
Write temporary output in lab/output
      |
Verify result + exit status
      |
Publish named artifact according to overwrite policy
      |
Log status/size/checksum as allowed, not input rows
```

**Không** cần dùng shell để ghi file nếu ứng dụng đã có file API an toàn hơn. Phần quan trọng là contract: path đúng, ownership đúng, không overwrite khi chưa cho phép, phát hiện lỗi và có hậu kiểm.

### 12.4. Không in nội dung input để “chứng minh script đã đọc”

Nhiều hướng dẫn debug đề xuất `head`, `cat` hoặc `tee` file input lên console. Với fixtures synthetic có thể chấp nhận trong phạm vi riêng, nhưng sẽ tạo thói quen nguy hiểm nếu chuyển sang dữ liệu thật. Bằng chứng tốt hơn là **kích thước, số dòng, schema/status** đã được policy cho phép, hoặc một test đối chiếu giá trị tổng hợp kỳ vọng.

## 13. Dữ liệu tạm, cleanup và rollback không được trở thành thao tác phá hoại

Lệnh xóa thường được dùng để “làm sạch” sau lab, nhưng chính cleanup có thể có blast radius lớn hơn bước chính nếu nhận đường dẫn rỗng hoặc sai.

### 13.1. Ba loại dữ liệu phải quản lý riêng

| Loại | Ví dụ | Quy tắc |
|---|---|---|
| Input synthetic | `input/observations.csv` | Không thay trong bước phân tích |
| Artifact | `output/summary.txt` | Có schema/retention, không ghi ra ngoài lab |
| Temporary | `output/.summary.XXXXXX` | Tạo tên riêng, không reuse path người khác |

Nếu bài tập được lặp lại, chọn một trong hai contract: **không overwrite** và yêu cầu workspace mới, hoặc **idempotent update** có version/checkpoint cụ thể. Không im lặng chuyển từ cái này sang cái kia.

### 13.2. Cleanup chỉ với danh sách đối tượng đã tạo

Một checklist dọn an toàn:

1. Xem lại **đường dẫn tuyệt đối** do bước setup trả về và xác nhận đây đúng là workspace demo của mình.
2. Xác minh marker, owner/ACL và danh sách file thực sự được tạo bởi lab.
3. Kiểm tra có mount, symlink, file lạ hoặc file người khác không; nếu có, **dừng và hỏi người quản trị**.
4. Xóa **các file được biết trước** bằng công cụ phù hợp và quyền được cấp; tránh gọi một lệnh xóa đệ quy nhận directory từ input tùy ý.
5. Chỉ loại bỏ directory khi rỗng và đúng owner; cập nhật tài liệu nếu còn artifact được giữ lại.

Ví dụ POSIX chỉ xóa hai file được tạo bởi chính lab, sau khi **tự kiểm tra** path:

```sh
# KHÔNG chạy nếu lab_root không phải chính root vừa tạo.
# File names cố định, không dùng glob hoặc -r.
rm -i "$lab_root/output/summary.txt"
rm -i "$lab_root/input/observations.csv"
```

`rm -i` hỏi xác nhận và có thể không phù hợp cho automation không có TTY; hai dòng trên là **hướng dẫn thao tác tay**, không phải script cleanup tự chạy. Nếu report không tồn tại, thông báo lỗi thông thường không nguy hiểm. Một giải pháp tự động cần dựa trên ownership/manifest và API an toàn, tránh dựa vào prompt xác nhận trong CI.

### 13.3. `trap` giúp cleanup, nhưng không làm path an toàn

Trong POSIX shell, `trap` có thể dùng để xử lý khi script nhận tín hiệu hoặc kết thúc, nhưng nếu handler chứa `rm -rf "$dir"` mà `$dir` không được kiểm tra, rủi ro vẫn còn. Traps cũng không chạy trong mọi trường hợp (ví dụ bị kill không thể bắt, mất nguồn hoặc process crash). Phải thiết kế **recoverable artifacts**, chứ không kỳ vọng cleanup luôn được thực thi.

### 13.4. Windows PowerShell: `Remove-Item` cần phạm vi rõ

`Remove-Item -LiteralPath` có lợi thế tránh wildcard expansion đối với path của provider, nhưng `-Recurse` trên directory sai vẫn có thể xóa lượng lớn dữ liệu. Không nhận `$LabRoot` từ bất kỳ chuỗi chưa xác thực rồi chạy xóa đệ quy. Trong môi trường quản lý, ưu tiên cleanup qua API/workspace lifecycle của runner, có owner, TTL và audit.

### 13.5. Dùng snapshot/backup đúng mục đích

Không coi snapshot là giấy phép thao tác lên file thật. Trên môi trường dùng chung, revert có thể ảnh hưởng người khác, và snapshot có thể vẫn chứa dữ liệu nhạy cảm. Với lab, dễ nhất là **tạo lại dataset giả lập**; không cần backup tài liệu cá nhân hay database production.

## 14. Logging, stdout/stderr và command history cũng có thể làm lộ dữ liệu

Một hệ thống có thể bảo vệ file bằng ACL nhưng vẫn lộ dữ liệu qua console, CI logs, terminal recording, crash dumps hoặc artifacts. Bài thực hành phải thiết kế cả các kênh quan sát.

| Kênh | Nội dung nên có | Cần tránh |
|---|---|---|
| **stdout** | Aggregate hoặc JSON schema đã cho phép | Raw records, token |
| **stderr** | Mã lỗi, bước thất bại, hướng dẫn | Full environment, stack trace chứa secret |
| **Exit status** | 0 và nonzero theo contract | Báo 0 khi xử lý thất bại |
| **Audit log** | Operation ID, timestamp, result | Mật khẩu, toàn bộ input |
| **CI artifact** | Test report và fixture synthetic | Bản sao thư mục home |
| **Terminal history** | Không dùng làm state của automation | Command chứa token |

Ngay cả path, tên user, thời gian và thống kê nhỏ cũng có thể là metadata nhạy cảm đối với dữ liệu thật.

### 14.1. Không bật trace khi command có credential

```sh
# ANTI-PATTERN: không chạy với secret thật
# set -x
# some-tool --token "$APP_TOKEN"
```

`set -x` có thể in command sau expansion. PowerShell `Set-PSDebug -Trace` và transcript có rủi ro tương tự. Việc unset biến sau đó không xóa nội dung đã lưu trong log. Không tự dump `env` hoặc `Get-ChildItem Env:` vào nhật ký công khai.

### 14.2. Không tự upload output của bài tập

Không dùng `curl`, `Invoke-WebRequest` hoặc webhook để upload output thô nếu chưa có mục đích, người nhận và quyền. Bài lab offline có thể chạy trong runner không cấp network egress. Nhưng cấm egress là **phòng vệ bổ sung**, không thay thế giới hạn file read và process permissions.

### 14.3. Pipeline có thể che lỗi producer

```sh
# Không phải mẫu để dùng trong production:
# some-tool "$input" | tee "$output"
```

Trong POSIX sh, exit status của pipeline thường phản ánh stage cuối; `tee` thành công không chứng minh `some-tool` đã thành công. Bash `pipefail`, PowerShell và CMD có semantics riêng. Trước khi phát hành output, kiểm tra status **của lệnh nguồn** và chất lượng dữ liệu.

### 14.4. Prompt không phải tín hiệu thành công

Prompt Bash `$`, PowerShell `PS>` hay CMD `C:\>` có thể xuất hiện sau cả lệnh thất bại. Trong CI hoặc process không tương tác, prompt có thể không có. Dùng exit status và hậu điều kiện thay vì regex prompt.

### 14.5. Thông báo lỗi không cần echo input

```text
ERROR: invalid synthetic input schema
code: 65
details: see test fixture documentation
```

Trong hệ thống thật, chi tiết điều tra có thể cần một restricted diagnostic channel với quyền, retention và redaction, không đưa records hoặc stack traces nhạy cảm vào stdout công khai.

## 15. Secrets và biến môi trường: mô phỏng, không dùng token thật

Không có bước nào trong lab CSV cần secret. Nếu bài học mở rộng sang API/private repository, dùng **mock provider** hoặc một giá trị dummy được ghi rõ là không phải credential. Không yêu cầu người học dán token cá nhân để minh họa quoting.

### 15.1. Những kênh secret có thể đi qua

```text
Secret provider
   |
   +-- process environment --> inherited by selected child processes
   +-- restricted file/volume mount
   +-- identity-based provider API

Possible leakage paths:
  CLI arguments, shell history, debug trace,
  log aggregation, crash dumps, artifacts.
```

Environment thuận tiện nhưng **không phải secret store tuyệt đối**: một số child processes có thể kế thừa, và diagnostics có thể hiển thị chúng cho người có quyền. Truyền token trực tiếp trên CLI còn có thể lưu trong history, command logs hoặc process inspection.

### 15.2. Không xác minh secret bằng cách in nó

Nếu một ứng dụng thật đã được cấp secret theo policy, có thể kiểm tra **sự hiện diện** rồi thực hiện một thao tác xác thực hợp lệ, ghi status chứ không ghi secret:

```sh
# Minh họa điều kiện; KHÔNG cần chạy trong lab này.
if [ -z "${SERVICE_TOKEN-}" ]; then
    printf 'ERROR: credential not configured\n' >&2
    exit 78
fi
```

Biến khác rỗng **không chứng minh credential hợp lệ** hoặc principal có quyền chính xác. Trong lab này chỉ dùng CSV synthetic; không cần mạng hay credential.

### 15.3. Không dùng dữ liệu có vẻ giả nhưng là credential

Tên file `id_rsa`, `secrets.txt` hoặc token thật được che vài ký tự là ví dụ tồi nếu người học bắt chước trên hệ thống thực. Dataset `observations.csv` với `DEMO001`... giúp nhấn mạnh dữ liệu không thuộc một người hoặc tổ chức thật.

### 15.4. Nếu bắt buộc xử lý dữ liệu riêng thật

Đó là **quy trình khác**: có ủy quyền và mục đích, đánh giá rủi ro, hạn chế trường dữ liệu, storage đã phê duyệt, masking, quyền truy cập, retention, monitoring và cách xóa được kiểm soát. Lab synthetic chạy đúng không phải giấy phép tự chuyển sang dữ liệu thật.

## 16. Quyền tối thiểu và identity của process

Shell có identity, groups, cwd, environment, file descriptors/handles và có thể tạo process con. Để **đọc CSV do chính mình tạo và in số tổng hợp** không cần quyền quản trị hệ thống.

### 16.1. Không chạy root/Administrator nếu không cần

Không dùng `sudo`, Windows “Run as administrator”, quyền ghi `/etc` hoặc registry system-wide chỉ để tạo dữ liệu CSV. Nếu không đủ quyền trong đường dẫn đã chọn, dùng workspace thuộc quyền của mình, không nới quyền cho mọi user hoặc thay security policy.

### 16.2. Quan sát identity Unix của chính mình

```sh
id
umask
```

`id` cho UID/GID/groups; `umask` cho file creation mask. Effective access còn phụ thuộc mode bits, ACL, mount flags, namespaces và filesystem. Trên Unix, `chmod 600` không thay thế kiểm tra ACL trong mọi môi trường.

### 16.3. Windows ACL và service account

Trên Windows, access token, group memberships, DACL, integrity, share permissions và các chính sách khác quyết định quyền hiệu dụng. `Get-Acl -LiteralPath` là công cụ quan sát, không tự chứng minh mọi access check sẽ pass. Nếu chạy Scheduled Task, dùng **account được provision** chỉ có quyền đọc input và ghi output cần thiết.

### 16.4. Container không bảo vệ mọi thứ

Container giúp cách ly một số tài nguyên, nhưng `--privileged`, Docker socket, host mounts, host network hoặc capabilities rộng có thể làm giảm hiệu lực. Một container có bind mount tới home vẫn có thể đọc/ghi trong đó nếu quyền cho phép.

Bài lab chỉ mount **thư mục synthetic** dưới user không đặc quyền, ưu tiên read-only input và giới hạn CPU/RAM/egress khi runner hỗ trợ. Không mount thư mục có credential thật.

### 16.5. Child processes kế thừa quyền theo quy tắc runtime

Một subprocess có thể nhận environment, cwd và open file descriptors từ parent. Không để một child chỉ nhằm đọc CSV tự động kế thừa secret environment hoặc handles không cần. Với Python/.NET/Node, truyền environment allowlist và stdio policy rõ; gọi executable trực tiếp nếu không cần shell syntax.

## 17. CI, container và SSH: không mở rộng phạm vi khi chuyển môi trường

Chạy cùng script dưới launcher khác có thể đổi **identity, cwd, PATH, mounts và nơi log lưu**. Dữ liệu giả lập vừa tạo trên laptop không tự xuất hiện trong container hay SSH host.

### 17.1. CI: tạo fixture mới cho mỗi job

Pipeline nên:

1. Checkout code đã được review.
2. Tạo **workspace test mới** do runner quản lý, không tái sử dụng path của job khác.
3. Sinh CSV synthetic, chạy test bằng user không đặc quyền.
4. Kiểm tra stdout/schema/exit code và side effects trong workspace.
5. Xuất test report thay vì toàn bộ input, environment hoặc secrets.
6. Để runner thực hiện cleanup theo lifecycle đã được phê duyệt.

Nếu CI artifact/log công khai, không dump `env`/`printenv` hay đính kèm toàn bộ home directory chỉ để debug.

### 17.2. Container: chỉ mount directory dữ liệu giả lập

```sh
# Image demo và executable phải do dự án tự build/review.
# Không chạy lệnh này khi chưa có image và lab phù hợp.
docker run --rm \
  --read-only \
  --network none \
  --mount "type=bind,src=$lab_root/input,dst=/data,readonly" \
  demo-lab-tool:reviewed \
  /app/summary --input /data/observations.csv
```

`demo-lab-tool:reviewed` và `/app/summary` là **tên minh họa**, không có artifact được bảo đảm tồn tại. `--read-only` có thể cần tmpfs/volume riêng nếu ứng dụng phải ghi tạm; `--network none` không cô lập host mounts hay đặc quyền Docker daemon.

Với dữ liệu thật còn phải xét ACL host, SELinux/AppArmor, UID mapping, host socket và khả năng người kiểm soát container runtime đọc các mounts. Một image read-only **không là sandbox hoàn chỉnh**.

### 17.3. SSH: dữ liệu riêng nằm ở máy đích

`ssh host command` chạy trong remote environment với identity, cwd, PATH và shell startup của máy chủ. Đừng chuyển toàn bộ home hoặc documents lên remote chỉ để có fixtures. Nếu cần test từ xa, tạo **CSV giả lập mới trong remote workspace đã được cho phép** hoặc chuyển chính xác file synthetic được policy chấp nhận.

Phải xác minh SSH host key và quyền truy cập remote; không tắt host-key verification để bài tập chạy. Nếu dùng shell command qua SSH, nhớ còn thêm một tầng quoting/expansion ở remote shell.

### 17.4. WSL và filesystem Windows không có quyền giống hệt Unix

Trong WSL, directory dưới Linux filesystem và directory Windows mounted qua `/mnt/c` có thể có ACL/mount behavior khác. `umask 077` không luôn khiến file ở Windows-mounted filesystem chỉ một user đọc được. Kiểm tra đúng filesystem và không dùng thư mục sync cloud làm lab tạm khi chưa có retention policy.

### 17.5. Runner headless không có alias, prompt và lịch sử cá nhân

Bash script không nên phụ thuộc `~/.bashrc`, aliases hay shell history. PowerShell nên được thử với `-NoProfile -NonInteractive`; CMD `/d` có thể tắt AutoRun cho invocation tương ứng. Quyền và PATH của runner phải được cấu hình trực tiếp, không giả lập cả interactive desktop.

## 18. Bộ test âm tính chỉ thao tác trên fixture giả lập

Kiểm thử bảo mật cần chứng minh “khi sai, chương trình không mở rộng phạm vi”. Điều đó không đòi cố đọc file thật không được phép.

| Test ID | Thay đổi chỉ trong lab synthetic | Kỳ vọng |
|---|---|---|
| SCOPE-01 | Không truyền LabRoot | Usage + nonzero |
| SCOPE-02 | Truyền directory demo không có marker | Fail, không quét directory |
| SCOPE-03 | Bỏ file fixture trong bản lab test | Fail, không tìm bản khác |
| SCOPE-04 | Thêm result `UNKNOWN` | Reject schema |
| SCOPE-05 | Đổi/mất header CSV | Reject schema |
| SCOPE-06 | Workspace path có space/Unicode | Quote đúng |
| SCOPE-07 | Symlink tới **file synthetic khác trong lab** | Theo contract: từ chối input link |
| SCOPE-08 | Output đã có trong lab | Không overwrite ngoài ý định |
| SCOPE-09 | Output test directory không writable | Fail, không tự nâng quyền |
| SCOPE-10 | stdin đóng, không TTY | Không hỏi |
| SCOPE-11 | PATH không thấy `awk` trong runner cô lập | Fail sớm |
| SCOPE-12 | File vượt giới hạn size của bài test | Reject hoặc dừng theo quota |
| SCOPE-13 | Chạy lại trên root có report | Theo chính sách no-overwrite |
| SCOPE-14 | Runner cancel giữa chừng | File tạm/cleanup policy rõ |
| SCOPE-15 | Không thể ghi artifact | Fail, không chmod rộng |
| SCOPE-16 | Input chứa chuỗi giống `$(...)` | Không thực thi thành shell code |

### 18.1. Những test không nên chạy trên file thật

Không dùng private keys, file nhân sự, `/etc/shadow`, shared drive hay production account làm “đích thử”. Với symlink test, chỉ tạo link giữa **hai fixture giả lập**. Permission test nên dùng isolated test account/container/ACL hoặc mock permission error, không thay ACL của thư mục chung.

### 18.2. Kiểm tra side effects bằng manifest

Trước test, ghi danh sách file được phép trong lab; sau test, đối chiếu những file mới/sửa và xác minh chỉ có output mong đợi. Nhưng chỉ liệt kê lab **không chứng minh tuyệt đối** process chưa ghi ngoài root, nhất là nếu nó có quyền rộng. Giới hạn quyền và filesystem mounts của process vẫn rất quan trọng.

### 18.3. “Không thấy file ngoài” khác “không thể đọc file ngoài”

Một lần chạy không tình cờ chạm vào dữ liệu nhạy cảm chưa chứng minh program **không có khả năng** đọc nó. Ranh giới thật cần OS permissions, sandbox hoặc application authorization. Với bài này, biện pháp mặc định là **dữ liệu synthetic + scope nhỏ + identity không đặc quyền**; không tuyên bố lab đã được harden chống attacker điều khiển filesystem.

## 19. Bằng chứng hoàn thành: đo đúng thứ cần đo mà không công bố dữ liệu

Để đánh giá bài thực hành, cần quy định **bằng chứng nhỏ nhất**. Nếu yêu cầu người học gửi ảnh chụp mọi lệnh, dump directory hoặc upload input, bài học vô tình khuyến khích rò rỉ.

### 19.1. Phiếu kết quả

```text
Lab case: synthetic-csv-aggregate-v1
Input: generated synthetic CSV, 4 rows
Expected: allowed=3 denied=1
Actual: allowed=3 denied=1
Exit code: 0
Secrets used: none
Network calls: none
Output artifact: aggregate only
```

Đây là phiếu **kỳ vọng**, không phải kết quả đã chạy trên một máy cụ thể. Trong CI có thể link test report theo commit/runner, không cần đính kèm raw environment hay dữ liệu thật.

### 19.2. Rubric đánh giá

| Tiêu chí | Trọng số gợi ý | PASS khi |
|---|---:|---|
| Phạm vi/ủy quyền | 25% | Chỉ synthetic workspace đã khai báo |
| Đầu vào và schema | 15% | Kiểm tra file/header/giá trị, fail rõ |
| Quoting và command safety | 15% | Không `eval`, không wildcard ngoài scope |
| Output và diagnostics | 15% | Aggregate đúng, không lộ records |
| Quyền và file tạm | 10% | Không nâng quyền, không dùng temp names cố định |
| Negative tests | 10% | Input sai/thiếu bị từ chối |
| Cleanup/retention | 10% | Không xóa đệ quy tùy ý |

Trọng số là **gợi ý thiết kế bài học**, không phải tiêu chuẩn bảo mật chung. Scope và privacy nên là điều kiện bắt buộc; không dùng điểm tổng cao để bù cho việc đọc file thật hoặc chuyển dữ liệu trái phép.

### 19.3. Đánh giá cả thất bại có kiểm soát

Một test file thiếu mong đợi ứng dụng trả nonzero, đó là **PASS của negative test**, dù status ứng dụng là failure. Phân biệt: application exit status, test pass/fail so với kỳ vọng và quyết định release cho workflow.

### 19.4. Giới hạn nội dung người học nộp

Chỉ nộp code thuộc bài, kết quả aggregate và test report. Không nộp screenshots chứa token/path cá nhân, dump `Env:` hoặc command history. Nếu platform tự thu logs, phải biết ai có quyền xem và retention.

## 20. Mở rộng từ lab sang dịch vụ có dữ liệu thật

Các ví dụ trên giảm nguy cơ vô tình đụng dữ liệu ngoài scope của người học, nhưng không phải thiết kế đầy đủ cho **multi-tenant service** tiếp nhận đường dẫn từ đối thủ hoặc dữ liệu nhạy cảm.

### 20.1. Tách authorization khỏi shell

```mermaid
flowchart TD
    U["User request"] --> A["Authenticate + authorize"]
    A --> V["Validate typed input"]
    V --> R["Resolve inside allowed root"]
    R --> F["Open via filesystem handle/API"]
    F --> P["Least-privileged worker"]
    P --> O["Aggregate + authorized output"]
    O --> L["Restricted audit status"]
```

**Authorization** xác định user được xử lý object nào. **Filesystem API** mở file theo policy, không ghép một command string rồi để shell tự phân xử. **Worker** được chạy với quyền, quotas và I/O policy rõ.

### 20.2. Khi người khác có thể sửa directory

Nếu attacker có quyền thay entries/symlinks trong lúc chương trình kiểm tra, chỉ `realpath` + prefix check + `cat` không bảo vệ khỏi mọi TOCTOU. Cần:

1. Mở root được ủy quyền thành directory handle.
2. Resolve path **tương đối với handle**, với options no-follow/beneath phù hợp OS.
3. Dùng exclusive open/no-overwrite khi ghi.
4. Xác minh access control tại đối tượng thực được mở.
5. Chạy worker dưới identity hạn chế, có quotas và audit.

Không có một lệnh POSIX sh portable bảo đảm toàn bộ các thuộc tính đó trên mọi filesystem. Đây là lúc dùng host language và OS APIs chuyên biệt, thay vì mở rộng script học tập.

### 20.3. Minimize dữ liệu ngay từ đầu

Nếu chỉ cần đếm, không tạo intermediate file chứa toàn bộ records rồi xóa. Có thể aggregate theo luồng và chỉ giữ số đếm trong bộ nhớ. Nếu bắt buộc tạo file tạm, dùng nơi có quyền riêng, retention và controlled cleanup; không upload raw file qua CI artifacts.

### 20.4. Log operation, không log dữ liệu

Audit có thể chứa `operation=aggregate`, input ID, principal ID, thời điểm, exit status, output artifact ID. Không cần ghi credential hoặc chuỗi command chứa raw path. Trong môi trường doanh nghiệp, áp chính sách data classification và log retention của tổ chức.

### 20.5. Giới hạn tài nguyên và hủy tiến trình

File quá lớn có thể gây hết memory/disk; child có thể treo chờ stdin hoặc block trên pipe. Worker cần giới hạn input size, timeout, memory/CPU, drain stdout/stderr và dọn process descendants theo OS. Shell `trap` hoặc kill một PID không tự giải quyết toàn bộ process tree.

### 20.6. Kiểm thử boundary thực, không chỉ lời hứa

Nếu quảng bá “không thể đọc dữ liệu ngoài scope”, phải có test với filesystem permissions/sandbox thực trên runner và identity đích. Nếu chưa có, ghi rõ **hỗ trợ lab single-user với synthetic fixtures; không dùng để xử lý input từ attacker có quyền thay filesystem**.

## 21. Kịch bản đào tạo ba mức, cùng một phạm vi dữ liệu

Thay vì bắt người học chuyển sang dữ liệu thật khi muốn nâng độ khó, có thể nâng **độ phức tạp của contract và kiểm thử** nhưng giữ nguyên dataset giả lập.

### 21.1. Mức cơ bản: xem và tổng hợp

Người học tạo root mới, đọc đúng `input/observations.csv`, in `allowed=3 denied=1`. Không ghi output, không mạng, không có thao tác xóa.

**Điều cần học:** đường dẫn, quoting, stdout/stderr và exit status.

### 21.2. Mức trung bình: kiểm tra dữ liệu không hợp lệ

Tạo **bản sao synthetic** riêng cho mỗi ca: thiếu header, result ngoài allowlist, không truyền root, file không tồn tại. Một ca thất bại được coi là PASS nếu script trả nonzero và không quét file ngoài lab.

**Điều cần học:** fail-closed, schema validation, error handling, negative tests.

### 21.3. Mức nâng cao: output, quyền và điều phối

Dùng output directory riêng, tạo report qua file tạm, kiểm tra chính sách no-overwrite; chạy dưới process noninteractive và giới hạn resource. Thử nghiệm trong CI/container với **cùng fixtures synthetic**.

**Điều cần học:** temporary files, race awareness, least privilege, portability và cleanup.

### 21.4. Mức nào cũng không cần dữ liệu thật

Không lấy việc đọc một file lương, secret, log production hoặc thư mục người khác làm “bài nâng cao”. Độ khó của an toàn nằm ở **đường ranh giới và hành vi khi lỗi**, không ở mức nhạy cảm của dữ liệu bị đưa vào phòng lab.

## 22. Mẫu phiếu giao bài và quy trình xét duyệt trước khi chạy

Một bài thực hành về bảo mật nên có “điều khoản vận hành” ngắn và dễ hiểu ngay trước code để người học không tự suy đoán nơi được phép thực hiện.

### 22.1. Phiếu bài tập mẫu

```yaml
lesson: synthetic-shell-aggregation
owner: learner
data_class: synthetic
purpose: learn safe shell input/output
allowed_read:
  - "<new lab root>/input/observations.csv"
allowed_write:
  - "<new lab root>/output/"
network: disabled_or_not_required
privilege: unprivileged
command_interpreter: "POSIX sh or documented PowerShell variant"
output_contract: "allowed=N denied=M"
required_tests:
  - valid_fixture
  - missing_input
  - invalid_schema
  - no_terminal
cleanup: "review exact lab root; remove only created files"
forbidden:
  - use_real_personal_or_company_data
  - upload_raw_input
  - escalate_privileges
  - follow_external_links_or_paths
```

Đây là **schema minh họa**, không có chương trình nào tự hiểu hoặc cưỡng chế nó. Những giá trị trong góc nhọn là ký hiệu để người học thay bằng root do bước setup tạo; không lưu nguyên như một path thật. Điều kiện **network disabled_or_not_required** nêu ý định; muốn bảo đảm không egress cần runner/container policy có kiểm thử.

### 22.2. Người hướng dẫn cần xác minh gì?

- Đề bài không yêu cầu quyền hoặc thông tin đăng nhập vượt nhu cầu.
- Dữ liệu đầu vào **có thể được sinh lại từ code**, không lấy từ directory cá nhân.
- Commands có execution boundary rõ; không yêu cầu chạy `sudo` hoặc đưa input vào `eval`.
- Mọi thao tác ghi/xóa đều có path cụ thể hoặc diễn ra trong workspace tạo mới.
- Kết quả chấm không chứa thông tin người thật hoặc secrets.
- Có negative tests và quy tắc khi quyền/path/config không hợp lệ.
- Đã ghi giới hạn của các kiểm tra path/symlink, không gắn nhãn “sandbox” sai mức.

### 22.3. Một bảng mapping mục tiêu học với bằng chứng

| Mục tiêu | Thao tác trong lab | Bằng chứng |
|---|---|---|
| Quoting path | Workspace name có space | Aggregate chính xác |
| Validate input | Thiếu file/header sai | Nonzero + stderr |
| Giới hạn read | Tên input cố định | Không có recursive scan |
| Giới hạn write | Output path bên trong root | Report đúng chỗ |
| Không log secret | Synthetic values duy nhất | Log chỉ có test status |
| Không phụ thuộc terminal | stdin EOF/noninteractive | Không prompt/hang |
| Không nâng quyền | Chạy bằng account thường | Không có bước elevation |
| Cleanup đúng | Xác nhận danh sách file đã tạo | Chỉ xử lý artifact trong lab |

### 22.4. Phản ứng khi bài tập có dấu hiệu đi ra ngoài phạm vi

Nếu người học nhận thấy lệnh đang quét home directory, in file lạ, yêu cầu quyền cao hoặc định gửi output đi mạng, **dừng bước đó** và giữ bằng chứng an toàn ở mức status/log đã redacted. Không chạy tiếp để “xem nó có thực sự gây hại không”. Sửa đề bài/command, tái tạo một workspace synthetic mới và review lại trước khi thực hiện.

## 23. Bài tập tình huống có đáp án

### Bài A — Có quyền đọc là được phép dùng?

**Tình huống:** Người học có thể đọc một thư mục dùng chung chứa tài liệu nội bộ. Họ đề xuất lấy vài file để làm mẫu cho bài tập `grep`.

**Đáp án:** Không. Quyền kỹ thuật chỉ cho biết access có thể thành công; sử dụng dữ liệu cho mục đích đào tạo phải có ủy quyền và chính sách phù hợp. Cách an toàn hơn là **tự tạo fixtures synthetic**, không chứa tên, ID, email hay dữ liệu công việc thật.

### Bài B — CSV chỉ có số đếm thì có vô hại?

**Tình huống:** Report in số lượng hồ sơ bị từ chối của một nhóm rất nhỏ.

**Đáp án:** Không mặc nhiên. Aggregate trên dataset thật có thể tiết lộ thông tin khi kích thước nhóm nhỏ hoặc kết hợp với thông tin khác. Trong lab này dùng bốn records giả; với dữ liệu thật phải áp privacy policy, minimum group size/aggregation rules nếu phù hợp và đánh giá nguy cơ suy luận.

### Bài C — Vì sao tạo thư mục mới bằng `mktemp -d`?

**Đáp án:** Nó giúp tránh trùng tên dự đoán được và nguy cơ ghi vào một directory đã tồn tại. `umask 077` còn hạn chế mode của file mới trên POSIX filesystem phù hợp. Tuy nhiên `mktemp` không tự sandbox process; parent directory/ACL, platform và các mount vẫn phải được kiểm soát.

### Bài D — `"$path"` đã đủ ngăn đọc ngoài lab?

**Đáp án:** Không. Quote ngăn word splitting/globbing ở một tầng shell, nhưng `../`, symlink, hard link, path normalization, authorization và race là các vấn đề khác. Với lab, chỉ đọc tên file cố định dưới root mới tạo; với hệ thống không tin cậy, cần handle-based filesystem API và boundary thật.

### Bài E — Marker có phải khóa bảo mật?

**Tình huống:** Script kiểm tra file `.lab-marker` có chuỗi đúng rồi kết luận mọi nội dung directory là an toàn.

**Đáp án:** Không. Marker giúp người học nhận diện workspace và tránh nhầm thao tác, nhưng ai có quyền sửa directory có thể sao chép marker, thay file hoặc symlink. Nó không thay ownership/ACL và authorization. Phải nêu rõ đây chỉ là **guard chống nhầm lẫn**, không là cơ chế chống attacker.

### Bài F — Tại sao không quét `$HOME` để tìm CSV?

**Đáp án:** Home có thể chứa thư tín, credentials, dự án và dữ liệu không liên quan. Recursive scan mở rộng phạm vi đọc không cần thiết, đồng thời có thể gặp symlink và mount. Bài tập đã biết tên `input/observations.csv` trong lab; không có lý do mở rộng sang toàn bộ home.

### Bài G — Thêm `sudo` cho script bị permission denied?

**Đáp án:** Không. Đây là bài đọc file do chính user tạo nên không cần quyền cao. Kiểm tra root path, ownership và runtime account; nếu workspace không thuộc quyền mình, chuyển sang workspace được phép thay vì vượt quyền hoặc dùng `chmod -R 777`.

### Bài H — Dữ liệu trong lab chứa `$(touch x)`

**Tình huống:** Một cột CSV synthetic có chuỗi giống cú pháp command substitution. Có nên để shell `eval` cả dòng để “xử lý cho tiện”?

**Đáp án:** Không. Đó là dữ liệu, không phải mã; `eval` có thể biến input thành lệnh. Dùng CSV parser/array argument và validate schema. Nếu giá trị ngoài allowlist, từ chối bằng nonzero chứ không thực thi hoặc diễn giải như shell expression.

### Bài I — `> output.txt` có làm gì trước khi lệnh chạy?

**Đáp án:** Shell có thể mở/truncate output file **trước khi** chạy command chính. Nếu path sai hoặc đã tồn tại, có thể mất dữ liệu kể cả command sau đó lỗi. Dùng directory output riêng, no-overwrite policy, file tạm hoặc API an toàn; kiểm tra symlink và race theo threat model.

### Bài J — Xóa toàn bộ temp directory khi thất bại?

**Tình huống:** Script muốn thêm `trap 'rm -rf "$ROOT"' EXIT`, trong khi `ROOT` lấy trực tiếp từ argument.

**Đáp án:** Không nên. Một giá trị thiếu/sai hoặc đường dẫn liên kết có thể khiến cleanup tác động ngoài lab. Traps không thay authorization và có thể không chạy khi process bị dừng mạnh. Dùng manifest các file được tạo, root do runner quản lý và cleanup có giới hạn; trong bài học cho phép giữ file tạm để người học kiểm tra.

### Bài K — Vì sao `set -x` không thích hợp với secret?

**Đáp án:** Shell tracing có thể in arguments và biến sau khi mở rộng, rồi được CI/terminal log giữ lại. `unset` về sau không xóa nhật ký cũ. Trong bài lab không dùng secret thật, chỉ ghi loại lỗi và số tổng hợp; trong ứng dụng thật dùng secret provider và redaction/log policy.

### Bài L — `tee` thành công chứng minh pipeline thành công?

**Đáp án:** Không. Trong POSIX sh, pipeline status thường phản ánh stage cuối; producer có thể lỗi còn `tee` vẫn trả 0. Cần thu status producer theo shell/runtime cụ thể, kiểm tra output schema và không công bố artifact khi dữ liệu chưa được xác minh.

### Bài M — Sửa ACL để bài test pass

**Tình huống:** PowerShell script bị lỗi trên một shared NTFS directory; người học đề xuất cấp Full Control cho Everyone.

**Đáp án:** Không. Quyền quá rộng làm tăng rủi ro cho dữ liệu khác. Hãy chuyển bài tập tới một lab directory mới dưới user hiện tại hoặc provision quyền tối thiểu đúng service identity. Test quyền cần isolated workspace, không thay ACL của thư mục dùng chung.

### Bài N — Symlink nằm trong directory thuộc phạm vi

**Tình huống:** `input/observations.csv` là symlink trỏ tới một file bên ngoài lab. Script vẫn dùng path bắt đầu bằng `$lab_root`.

**Đáp án:** Prefix của path không xác nhận target. Đối với bài aggregate, từ chối symlink input và không theo directory links; với attacker-controlled filesystem cần kiểm tra toàn bộ path components qua API/handles và quyền thích hợp. Không phải tạo symlink trỏ tới file thật để thử, chỉ dùng **hai fixtures synthetic**.

### Bài O — Có nên upload toàn bộ workspace để người hướng dẫn chấm?

**Đáp án:** Không mặc định. Bằng chứng đủ gồm source code được yêu cầu, test status, aggregate và checklist. Upload toàn workspace có thể cuốn theo file tạm, log, environment hoặc dữ liệu ngoài phạm vi. Chọn artifacts theo allowlist và kiểm tra nội dung trước khi chia sẻ.

### Bài P — Chạy lab bằng Docker có tự an toàn?

**Đáp án:** Không. Container có thể bind mount thư mục home, được cấp capabilities hoặc socket quản trị. Dùng image đã kiểm soát, identity không đặc quyền, chỉ mount directory synthetic cần thiết ở chế độ read-only khi phù hợp, hạn chế network/quota; kiểm tra chính sách runtime thật.

### Bài Q — SSH vào server rồi chạy bài giống hệt?

**Đáp án:** Không nếu server có root path, identity, PATH và chính sách khác. Không tự `scp` cả home lên remote. Tạo fixture synthetic trong workspace được phép của remote user, xác minh host key và điều kiện chạy noninteractive; thu exit status thay vì prompt.

### Bài R — Test thiếu file trả nonzero: bài làm thất bại?

**Đáp án:** Với **negative test** yêu cầu từ chối file thiếu, nonzero đúng là PASS của ca kiểm thử. Cần phân biệt app exit status và test status. Ngược lại, app trả 0 khi bỏ qua input thiếu là lỗi dù dashboard chỉ nhìn màu xanh.

### Bài S — Marker + `-L` đủ an toàn chống attacker?

**Đáp án:** Không. Marker có thể được sao chép; `-L` chỉ kiểm tra loại link tại thời điểm gọi và có thể bỏ qua parent symlinks, hard links và TOCTOU. Phòng lab này dành cho single-user synthetic fixtures. Dịch vụ multi-tenant cần authorization, directory handles, exclusive open và filesystem permissions đáng tin.

### Bài T — Thiết kế một bài tập bảo mật đúng phạm vi

**Yêu cầu:** Nêu tối thiểu tám quy tắc để giao một bài lọc CSV cho người mới, không làm lộ dữ liệu cá nhân.

**Đáp án:** (1) Sinh CSV giả lập; (2) tạo directory mới thuộc user, quyền hạn chế; (3) định nghĩa chính xác input và output; (4) không dùng root/Admin; (5) truyền paths có quote/API literal; (6) không `eval` hay ghép command text từ input; (7) kiểm tra schema và error codes; (8) stdout chỉ aggregate, stderr đã redacted; (9) không dùng token hoặc network; (10) negative tests chỉ trên fixtures; (11) không xóa đệ quy đường dẫn tùy ý; (12) có retention/cleanup và rubric chứng cứ rõ. Nếu chuyển sang dữ liệu thật, phải có ủy quyền và quy trình kiểm soát riêng.

## 24. Checklist tổng kết trước khi chạy, nộp và dọn bài lab

### 24.1. Trước khi chạy

- [ ] Đã đọc phạm vi: dữ liệu **synthetic hoặc được ủy quyền rõ**, không có file cá nhân thật.
- [ ] Workspace được tạo mới, có tên riêng và quyền/ACL phù hợp.
- [ ] Không dùng home directory, system directory, shared drive hoặc cloud bucket làm nơi thử tùy tiện.
- [ ] Có danh sách chính xác những file script được phép đọc và ghi.
- [ ] Có input schema, output schema, exit code contract và expected result.
- [ ] Không yêu cầu token, password, key, sudo/Administrator hoặc Docker socket đặc quyền.
- [ ] Interpreter/OS/CLI dependencies đã xác minh; không trông đợi alias/history/profile cá nhân.
- [ ] Biến môi trường dùng làm config được kiểm soát; không coi `TMPDIR`/`HOME` mặc định là security boundary.
- [ ] Có timeout/quota khi workload có thể xử lý file lớn hoặc spawn child.

### 24.2. Khi viết code

- [ ] Path/arguments được quote hoặc truyền qua API nhận danh sách arguments/literal path.
- [ ] Không xây `eval`, `Invoke-Expression` hoặc `cmd /c` từ dữ liệu ngoài.
- [ ] Không recursive scan directory ngoài root; không follow external symlinks theo tùy tiện.
- [ ] Xử lý filename bắt đầu bằng dấu `-` theo hợp đồng tool; không nhầm option injection với shell injection.
- [ ] Schema validation có nhánh lỗi; không tự bỏ qua dòng invalid.
- [ ] Output được ghi trong directory riêng, có no-overwrite/idempotence policy.
- [ ] Tệp tạm dùng tên mới và được quản lý lifecycle; không dùng path temp cố định/shared.
- [ ] Không log raw records hoặc credentials; stdout/stderr được tách theo contract.
- [ ] Status producer, process exit và postcondition được kiểm tra; không chỉ in `Done`.
- [ ] Không tự nâng quyền hoặc đổi mode toàn bộ directory để “chạy cho được”.

### 24.3. Khi kiểm thử

- [ ] Positive test có expected aggregate `allowed=3 denied=1` trên fixture gốc.
- [ ] Negative tests có missing file, invalid schema, output exists, no TTY, quyền thiếu.
- [ ] Symlink test chỉ liên kết những file giả lập, không có target ngoài lab là dữ liệu thật.
- [ ] Test path spaces/Unicode trên OS/runtime thực, không chỉ trên laptop.
- [ ] stdout không có raw rows; stderr không có path/secret nhạy cảm không cần thiết.
- [ ] Có evidence cho đúng identity/cwd/tool versions và một phần filesystem/mount policy.
- [ ] Không upload hoặc in toàn bộ environment, terminal history hay file nội bộ.

### 24.4. Khi hoàn thành và cleanup

- [ ] Chỉ nộp những outputs được yêu cầu, không nộp toàn workspace.
- [ ] Xác nhận exact lab root trước thao tác xóa; không gọi recursive delete với root lấy từ input tùy ý.
- [ ] Dọn theo danh sách file đã tạo hoặc để runner làm đúng lifecycle.
- [ ] Có retention cho log, temp files và artifacts; biết nơi nào lưu bản sao.
- [ ] Nếu phát hiện file ngoài scope, dừng việc thực hành và xử lý như sự cố phạm vi, không tiếp tục quét.

### 24.5. Năm nguyên tắc cần ghi nhớ

1. **Chỉ sử dụng dữ liệu được phép; mặc định dùng synthetic fixtures.**
2. **Giảm blast radius:** workspace mới, identity không đặc quyền, input/output rõ và không network nếu không cần.
3. **Tách data khỏi code:** quote đúng, dùng argument lists, không eval và không cho file path thành shell script.
4. **Đo bằng kết quả và mã lỗi:** stdout/schema, stderr có kiểm soát, negative tests và hậu điều kiện.
5. **Tôn trọng lifecycle:** tệp tạm, logs, artifacts và cleanup đều nằm trong phạm vi bảo mật.

**Kết luận:** Thiết kế ví dụ thực hành trong phạm vi dữ liệu riêng không phải chỉ viết thêm vài câu “cẩn thận khi dùng lệnh”. Đó là cách quy định **nguồn dữ liệu, quyền, đường dẫn, process, luồng thông tin, tests và hậu kiểm** để người học có thể thử sai mà không tác động tới tài sản không liên quan. Khi mở rộng từ lab sang ứng dụng thật, những guard chống nhầm lẫn phải được thay hoặc bổ sung bằng authorization, filesystem APIs và sandbox phù hợp với threat model.

### Tài liệu kỹ thuật tham khảo

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — quoting, parameter expansion, redirection, pipelines và exit status.
- [GNU Bash Manual](https://www.gnu.org/software/bash/manual/) — Bash functions, shell expansions, tracing, traps, builtins và file operations.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html) — arguments, shell invocation, timeout, stdout/stderr.
- [Python tempfile](https://docs.python.org/3/library/tempfile.html) — tạo tệp/thư mục tạm với API phù hợp.
- [Linux man-pages — openat2(2)](https://man7.org/linux/man-pages/man2/openat2.2.html) — một cơ chế resolution theo directory handle, giới hạn traversal trên Linux có hỗ trợ.
- [Linux man-pages — mkstemp(3)](https://man7.org/linux/man-pages/man3/mkstemp.3.html) — tạo temporary file an toàn hơn tên cố định.
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — PowerShell quoting và expansion.
- [Microsoft Learn — about_Locations](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_locations) — location/current directory semantics.
- [Microsoft Learn — Get-ChildItem](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-childitem) — `-LiteralPath` và providers.
- [Microsoft Learn — Import-Csv](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/import-csv) — CSV parsing trong PowerShell.
- [Microsoft Learn — Get-Acl](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-acl) — quan sát ACL và giới hạn.
- [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh) — chạy script không profile/không tương tác.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — bind mounts, khả năng ghi và nguồn dữ liệu host.
- [Docker Docs — Security](https://docs.docker.com/engine/security/) — nguyên tắc an toàn Docker runtime.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — identity, quyền, securityContext.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — rủi ro traversal khi nhận path từ người dùng.
- [OWASP — OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) — tách arguments, validation và hạn chế command execution.
