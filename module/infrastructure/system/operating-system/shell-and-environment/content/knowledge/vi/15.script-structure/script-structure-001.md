# Chọn ngôn ngữ và trình thông dịch

Một script có thể chạy khi bạn gõ `bash deploy.sh` nhưng lỗi nếu gọi `sh deploy.sh`. Một tệp `cleanup.ps1` có thể hoạt động trong PowerShell 7 nhưng thất bại trên Windows PowerShell 5.1. Đổi đuôi tệp, cài thêm terminal hay thêm dòng `#!/bin/bash` không tự giải quyết mọi trường hợp. **Ngôn ngữ viết script**, **trình thông dịch thực sự thực thi mã** và **môi trường khởi chạy** là ba quyết định khác nhau.

Trong chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn chọn giữa POSIX shell, Bash, PowerShell và một số ngôn ngữ như Python; xác định interpreter, phiên bản, CWD, `PATH` và biến môi trường; kiểm tra đối số, luồng vào ra và mã thoát. Mục tiêu là viết script an toàn, dễ kiểm chứng khi chuyển giữa terminal, IDE, CI/CD, container và máy chủ.

Sau bài học, bạn có thể:

- Chọn ngôn ngữ dựa trên nền tảng, yêu cầu di động, cấu trúc dữ liệu và độ phức tạp.
- Phân biệt shell tương tác, ngôn ngữ script, trình thông dịch/runtime và chương trình ngoài.
- Hiểu cơ chế shebang `#!` trên Unix và sự khác biệt khi gọi interpreter tường minh.
- So sánh `#!/bin/sh`, `#!/bin/bash` và `#!/usr/bin/env bash`.
- Kiểm tra phiên bản, đường dẫn runtime, quyền thực thi, CRLF/BOM và các lỗi phổ biến.
- Gọi đúng PowerShell 5.1 hoặc PowerShell 7+ và hiểu vai trò `.ps1`/`.cmd` trên Windows.
- Giữ đúng ranh giới đối số, cấu hình môi trường, stdout/stderr và mã thoát khi script gọi chương trình khác.

## 1. Tách bốn thành phần của một lời gọi script

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Ngôn ngữ** | POSIX `sh`, Bash, PowerShell, Python | Mã nguồn đang sử dụng cú pháp, thư viện nào? |
| **Trình thông dịch** | `dash`, `bash`, `pwsh`, `powershell.exe`, `python3` | Chương trình nào thực sự đọc mã? |
| **Môi trường khởi chạy** | Terminal, IDE, CI, WSL, container | Ai tạo tiến trình và cung cấp CWD, PATH, env? |
| **Lệnh mà script gọi** | `git`, `curl`, `grep` hoặc cmdlet `Get-ChildItem` | Script phụ thuộc công cụ nào? |

Ví dụ trên Linux:

```bash
bash ./report.sh
```

Bash là **trình thông dịch**, còn `report.sh` là tệp script được Bash đọc. Nếu script gọi `git`, Bash còn phải phân giải `git` tới chương trình hoặc cách triển khai lệnh tương ứng.

Ví dụ trong Windows:

```powershell
pwsh -NoProfile -File .\report.ps1
```

`pwsh` là executable PowerShell 7+, còn `report.ps1` là mã được nó thực thi. Windows PowerShell 5.1 dùng executable thông thường `powershell.exe`, không phải cùng runtime.

**Đuôi tệp mô tả quy ước, không tự đảm bảo interpreter được chọn đúng.**

## 2. Đường đi từ tệp tới tiến trình

```mermaid
flowchart TD
    A["Mã nguồn: script.sh / script.ps1 / script.py"] --> B["Cách khởi chạy"]
    B --> C["Gọi interpreter tường minh"]
    B --> D["Shebang hoặc liên kết tệp"]
    C --> E["Interpreter thực tế"]
    D --> E
    E --> F["Phân tích cú pháp và phiên bản"]
    F --> G["Nhận argv, CWD, PATH, environment"]
    G --> H["Gọi builtin / cmdlet / chương trình ngoài"]
    H --> I["Ghi stdout, stderr và mã thoát"]
```

Trên Unix, script có thể được thực thi nhờ **shebang và quyền thực thi**, hoặc được một interpreter đọc trực tiếp. Trên Windows, script PowerShell thường được gọi qua `pwsh` hoặc trong phiên PowerShell, không dựa trên cùng cơ chế shebang của kernel Unix.

Chọn interpreter không chỉ là chọn cú pháp: nó còn ảnh hưởng đến builtin, quoting, mảng, pipeline, xử lý lỗi, thư viện và tính tương thích phiên bản.

## 3. Chọn POSIX `sh` cho script Unix tối giản, di động

POSIX shell phù hợp khi cần tự động hóa Unix nhỏ, phối hợp công cụ chuẩn, tệp, biến môi trường, redirection và pipeline; đặc biệt hữu ích trong container/hệ thống tối giản.

Ví dụ `hello-sh.sh`:

```sh
#!/bin/sh

name=${1:-Guest}
printf 'Xin chào, %s\n' "$name"
```

Chạy:

```sh
sh ./hello-sh.sh "Minh Anh"
```

Kết quả:

```text
Xin chào, Minh Anh
```

Để script thực sự di động, không đưa tính năng Bash riêng vào `#!/bin/sh`:

| Tính năng | Bash | POSIX `sh` |
| --- | --- | --- |
| `[[ ... ]]` | Có | Không thuộc chuẩn |
| Mảng `a=(x y)` | Có | Không |
| `source file` | Có | Dùng `. file` |
| `<<< "$text"` | Có | Không thuộc chuẩn |
| `<(command)` | Có | Không thuộc chuẩn |
| `mapfile` | Có trên Bash hỗ trợ | Không |
| `(( expression ))` dạng lệnh số học | Có | Không thuộc POSIX |
| `$(( expression ))` dạng mở rộng số học | Có | Có |

**Lưu ý về số học:** cú pháp POSIX là **mở rộng** `$((expression))` khi có dấu `$` đứng ngay trước hai ngoặc mở; **lệnh số học Bash** viết `((expression))` (không có dấu `$`) không thuộc POSIX `sh`. Hai biểu thức trông giống nhau nhưng không cùng loại cú pháp.

POSIX `sh` hỗ trợ những cấu trúc như `[ ... ]`, `case`, `"$@"`, `printf` và mở rộng số học `$((...))`. Tuy vậy, tùy chọn của các **tiện ích ngoài** như `sed`, `find` hoặc `date` vẫn có thể khác giữa GNU/BSD dù mã shell tuân thủ POSIX.

## 4. Chọn Bash khi cần mảng và công cụ Unix

Bash phù hợp cho script ghép nhiều tiện ích Unix, sử dụng mảng đối số, function, kiểm tra điều kiện và xử lý pipeline.

```bash
#!/usr/bin/env bash

set -o pipefail
files=("$@")

for file in "${files[@]}"; do
  if [[ -f $file ]]; then
    printf 'FILE=<%s>\n' "$file"
  else
    printf 'NOT_FOUND=<%s>\n' "$file" >&2
  fi
done
```

Chạy:

```bash
bash ./inspect-files.bash "./Báo cáo cuối kỳ.txt" "./notes.txt"
```

Mảng `files=("$@")` giữ ranh giới từng đối số, kể cả đường dẫn có dấu cách hoặc chuỗi rỗng. `[[ -f $file ]]` là cú pháp Bash, không nên chép nguyên vào script POSIX `sh`.

Hãy kiểm tra **phiên bản Bash** trước khi dùng tính năng mới:

- Một số máy macOS cung cấp Bash 3.2 mặc định, không có mảng kết hợp `declare -A` của Bash 4+.
- `mapfile`/`readarray` xuất hiện từ Bash 4, không nên mặc định có trên Bash 3.x.
- `lastpipe` có từ Bash 4.2 và chỉ hoạt động trong những điều kiện thích hợp, không phải bảo đảm di động.

Nếu dự án yêu cầu Bash 4/5+, hãy khai báo và xác minh điều kiện đó ngay trong tài liệu triển khai và CI.

## 5. Chọn PowerShell cho pipeline đối tượng và quản trị Windows

PowerShell phù hợp khi quản trị Windows, dùng cmdlet/module Microsoft hoặc muốn pipeline đưa **đối tượng** thay vì chỉ văn bản. PowerShell 7+ chạy trên nhiều nền tảng, nhưng không phải cmdlet hoặc module nào cũng đa nền tảng.

Ví dụ `report.ps1`:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$item = Get-Item -LiteralPath $Path -ErrorAction Stop
[pscustomobject]@{
    Name = $item.Name
    Length = $item.Length
    FullName = $item.FullName
}
```

Chạy trong PowerShell:

```powershell
.\report.ps1 -Path '.\Báo cáo cuối kỳ.txt'
```

Hoặc gọi interpreter tường minh:

```text
pwsh -NoProfile -File ./report.ps1 -Path "./Báo cáo cuối kỳ.txt"
```

| Runtime | Executable thông dụng | Lưu ý |
| --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | Dùng .NET Framework; nhiều module Windows cũ |
| PowerShell 7+ | `pwsh` hoặc `pwsh.exe` | Đa nền tảng, .NET hiện đại, cơ chế native arguments cải thiện |

Cài PowerShell 7 không khiến `powershell.exe` tự chuyển thành PowerShell 7. Đừng mặc định script được chạy trong runtime mong muốn chỉ vì đuôi `.ps1`.

## 6. Chọn Python khi xử lý dữ liệu hoặc logic phức tạp

Nếu bài toán yêu cầu JSON/CSV, HTTP API, cấu trúc dữ liệu, kiểm thử chức năng hoặc quản lý tiến trình phức tạp, Python có thể phù hợp hơn một shell script dài.

Ví dụ `summarize.py`:

```python
#!/usr/bin/env python3

import argparse
import json
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--file", required=True)
args = parser.parse_args()

try:
    with open(args.file, encoding="utf-8") as stream:
        payload = json.load(stream)
    print(json.dumps({"items": len(payload)}, ensure_ascii=False))
except (OSError, ValueError, TypeError) as exc:
    print(f"ERROR: {exc}", file=sys.stderr)
    sys.exit(1)
```

Chạy:

```text
python3 ./summarize.py --file "./data.json"
```

Python có thư viện chuẩn về JSON, CSV, đường dẫn, tham số, tiến trình. Khi gọi chương trình con, ưu tiên `subprocess.run([...], shell=False)` để giữ **danh sách đối số**, không ghép một chuỗi rồi thực thi qua shell.

Những ngôn ngữ khác như Node.js, Ruby hay Go cũng hợp lý nếu hệ thống đã dùng chúng và có runtime/dependency ổn định. **Chọn công cụ phù hợp mục tiêu, không chỉ công cụ quen tay.**

## 7. Ma trận lựa chọn ngôn ngữ

| Nhu cầu | Lựa chọn thường hợp lý | Điều cần kiểm tra |
| --- | --- | --- |
| Bootstrap Unix tối giản | POSIX `sh` | Portable shell syntax; tiện ích ngoài |
| Script Linux/macOS có mảng, pipe, tiện ích Unix | Bash | Phiên bản Bash và môi trường runtime |
| Quản trị Windows, pipeline object | PowerShell | `powershell.exe` hay `pwsh`; module và OS |
| Đa nền tảng, JSON/CSV/API, logic có test | Python | Phiên bản và thư viện, môi trường ảo |
| Một tác vụ rất ngắn, dùng một lần | Lệnh shell trực tiếp | Có cần script riêng không? |
| Ứng dụng nhiều thành phần, lâu dài | Ngôn ngữ ứng dụng thích hợp | Packaging, test, bảo trì, vận hành |

Tiêu chí quan trọng: hệ điều hành đích, runtime sẵn có, hiệu quả bảo trì, số lượng dependency, tính di động, xử lý dữ liệu, khả năng kiểm tra lỗi và yêu cầu bảo mật.

## 8. Shebang `#!` trên hệ kiểu Unix

Shebang là dòng đặc biệt **đầu tiên** của một tệp có thể thực thi:

```bash
#!/usr/bin/env bash
printf 'Xin chào từ Bash\n'
```

Khi tệp được thực thi qua cơ chế hệ điều hành hỗ trợ shebang, dòng đầu chỉ ra interpreter. Đây không phải câu lệnh Bash thông thường chạy trước `printf`.

Những điều cần nhớ:

- Byte `#!` phải bắt đầu ngay từ **đầu tệp**; BOM UTF-8 đặt phía trước có thể làm cơ chế shebang không nhận ra.
- CRLF ở dòng shebang có thể gây lỗi vì ký tự `\r` trở thành một phần tên interpreter hoặc đối số.
- Shebang phải trỏ đến interpreter thực sự tồn tại.
- Đuôi `.sh`, `.bash` và `.py` **không thay cho shebang hoặc quyền thực thi**.
- **Gọi interpreter tường minh thường bỏ qua yêu cầu lựa chọn interpreter từ shebang**: `sh script.sh` dùng `sh` dù dòng đầu ghi `#!/usr/bin/env bash`.

Do đó, script dùng `[[ ... ]]` nhưng bị gọi bằng `sh script.sh` vẫn có thể thất bại dù có shebang Bash.

## 9. So sánh `#!/bin/sh`, `#!/bin/bash` và `#!/usr/bin/env bash`

| Shebang | Ý nghĩa | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| `#!/bin/sh` | Chạy interpreter ở `/bin/sh` | Phổ biến trên Unix tối giản | Không bảo đảm là Bash |
| `#!/bin/bash` | Chạy Bash ở đường dẫn cố định | Rõ ràng, không cần tìm Bash qua `PATH` | Đường dẫn/phiên bản có thể không tồn tại như mong muốn |
| `#!/usr/bin/env bash` | Chạy `env`, tìm Bash theo `PATH` | Linh hoạt với vị trí cài đặt | Phụ thuộc `/usr/bin/env` và `PATH`; có thể chọn sai bản |

Một script cần Bash 5 không thể chỉ dùng `#!/usr/bin/env bash` rồi mặc định tìm được Bash 5. Nếu cần runtime cố định, phải kiểm soát môi trường, phiên bản và nguồn executable.

**Bảo mật:** khi `PATH` chứa thư mục không tin cậy phía trước, `env bash` có thể chọn chương trình trùng tên ngoài dự định. Shebang qua `env` không phải cơ chế chứng thực interpreter.

## 10. Gọi interpreter tường minh hay chạy trực tiếp?

Giả sử `hello.sh` có shebang Bash. Ba cách gọi sau có ý nghĩa khác nhau:

```bash
bash ./hello.sh
sh ./hello.sh
./hello.sh
```

1. `bash ./hello.sh`: Bash đọc và thực thi nội dung; file cần được đọc, nhưng thông thường **không bắt buộc có bit executable**.
2. `sh ./hello.sh`: `sh` đọc và thực thi; **shebang Bash không buộc `sh` đổi sang Bash**. Nếu có Bashism, script có thể lỗi.
3. `./hello.sh`: shell yêu cầu hệ điều hành thực thi tệp; thông thường cần **quyền thực thi** và shebang phù hợp để chọn interpreter.

Nếu chỉ gõ `hello.sh` (không có `./`), shell thường tìm **tên lệnh qua `PATH`**. CWD không được mặc định nằm trong `PATH`. Đây là lỗi tìm lệnh, khác với lỗi cú pháp do interpreter không phù hợp.

**Source không giống thực thi script:**

```bash
source ./hello.sh
# Hoặc, trong POSIX sh/Bash:
. ./hello.sh
```

Hai cách này đọc mã trong **môi trường shell hiện tại**, thường không dùng shebang để chọn interpreter. Chúng có thể thay đổi biến, CWD hoặc thiết lập của phiên đang làm việc. Chỉ source mã **đáng tin cậy** và tương thích với shell hiện tại, khi mục tiêu thực sự là sửa môi trường phiên gọi.

## 11. Quyền đọc và quyền thực thi trên Unix

Để chạy script trực tiếp:

```bash
chmod u+x ./hello.sh
./hello.sh
```

`chmod u+x` thêm quyền thực thi cho chủ sở hữu. Nhưng quyền còn phụ thuộc ACL, thư mục cha, mount `noexec` và chính sách hệ thống.

Khi chạy:

```bash
bash ./hello.sh
```

Bash tự mở tệp và đọc nội dung, nên tệp thông thường không cần bit executable, nhưng phải **đọc được**. Đừng sửa mọi lỗi `Permission denied` bằng `chmod 777`. Hãy xác định đúng nguyên nhân và chỉ cấp quyền tối thiểu.

Kiểm tra:

```bash
ls -l ./hello.sh
test -r ./hello.sh && printf 'Có quyền đọc\n'
test -x ./hello.sh && printf 'Có quyền thực thi\n'
```

`ls -l` ở đây nhằm **quan sát quyền của một tệp**, không phải làm nguồn parse cấu trúc dữ liệu cho script. Dạng quyền hiển thị và điều kiện thực tế còn phụ thuộc hệ thống và cơ chế phân quyền.

## 12. Windows không chạy script dựa vào Unix shebang

Windows không dùng `#!` theo cùng cơ chế kernel Unix. Đuôi `.ps1`, `.cmd`, `.bat` và `.py` thường gợi ý nội dung và có thể liên quan tới file association hoặc công cụ mở file, nhưng không phải cam kết interpreter sẽ đúng khi chạy trong IDE hay CI.

Trong PowerShell:

```powershell
.\report.ps1 -Path '.\Báo cáo cuối kỳ.txt'
& 'C:\Scripts\report.ps1' -Path 'C:\Work Files\report.txt'
```

`.\` chỉ rõ tệp trong thư mục hiện tại; `&` gọi tệp/lệnh nằm trong chuỗi hoặc biến, thuận tiện cho đường dẫn có khoảng trắng.

Nếu cần runtime PowerShell 7 cụ thể:

```powershell
pwsh -NoProfile -File '.\report.ps1' -Path '.\Báo cáo cuối kỳ.txt'
```

`-NoProfile` giảm phụ thuộc cấu hình profile cá nhân, **không tự làm script an toàn**. Script có thể vẫn phụ thuộc module, chính sách thực thi, biến môi trường hay hệ điều hành.

Trong `cmd.exe`, script `.cmd`/`.bat` dùng cú pháp khác:

```bat
@echo off
echo Hello from cmd.exe
exit /b 0
```

Không biến batch thành Bash bằng cách đổi đuôi `.bat` sang `.sh`. Các cơ chế `%VAR%`, quoting, delayed expansion và mã thoát phải được xử lý theo ngôn ngữ batch.

## 13. PowerShell execution policy và nguồn gốc script

Trên Windows, script `.ps1` có thể gặp thông báo rằng việc chạy bị hạn chế bởi **execution policy**. Đây là cơ chế kiểm soát cách PowerShell tải/chạy script trong một số môi trường; nó **không phải ranh giới bảo mật đầy đủ** và không thay thế xác minh nội dung script.

Kiểm tra trong phiên PowerShell:

```powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
```

Khi script bị chặn, cần xác định:

- Tệp có đến từ nguồn tin cậy hay chưa?
- Policy ở scope nào đang có hiệu lực? Có Group Policy do tổ chức quản lý không?
- Script có chữ ký, nguồn gốc hoặc yêu cầu quản trị cụ thể không?
- Việc chạy trong `pwsh` và `powershell.exe` có đang dùng cùng cấu hình/nền tảng không?

**Không tự ý bỏ qua chính sách tổ chức** chỉ để một bài thử hoạt động. Khi cần chạy script, hãy lựa chọn cơ chế được phê duyệt và kiểm chứng nguồn tệp. Trên Linux/macOS, việc thực thi còn tuân theo quyền tệp và các cơ chế bảo vệ nền tảng; không thể suy ra execution policy Windows áp dụng giống hệt.

## 14. Kiểm chứng interpreter được chọn và phiên bản thật

Trước khi viết script dùng tính năng đặc thù, cần biết interpreter **thực sự có trên môi trường đích**.

Trong Bash:

```bash
command -v bash
bash --version
printf 'Bash hiện tại: %s\n' "${BASH_VERSION-<not-in-bash>}"
```

`bash --version` kiểm tra executable `bash` được tìm qua `PATH`; biến `BASH_VERSION` cho biết phiên Bash đang thực hiện đoạn lệnh khi có biến ấy.

Trong POSIX `sh`:

```sh
command -v sh
printf 'Đang chạy một đoạn mã POSIX-compatible\n'
```

POSIX `sh` không bảo đảm hỗ trợ chung `sh --version`, nên đừng dùng nó như bài kiểm tra bắt buộc. Việc `command -v sh` tìm ra tệp cũng chưa chứng minh script hiện tại đang được đúng tệp đó phân tích.

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Command pwsh, powershell -ErrorAction SilentlyContinue
```

Trong Python:

```python
import sys
print(sys.version)
print(sys.executable)
```

`sys.executable` hỗ trợ nhận biết trình thông dịch Python đang chạy, nhưng đừng nhầm với `sys.argv[0]` là tên/đường dẫn script theo cách Python được khởi chạy.

Kiểm tra phiên bản **trong script hoặc trong đúng runner**, không chỉ trong một terminal khác trên cùng máy.

## 15. Script chạy trong IDE, CI và container có thể dùng interpreter khác

Một ví dụ thường gặp: script chạy được trong terminal tích hợp IDE nhưng lỗi khi nhấn nút **Run**. Có thể terminal dùng Bash 5, còn tác vụ Run dùng `/bin/sh`; hoặc terminal có `pwsh` còn runner chọn `powershell.exe`.

Trong CI:

```yaml
# Ví dụ minh họa ý tưởng cấu hình runner,
# không phải cú pháp chung của mọi hệ thống CI.
steps:
  - name: run script
    shell: bash
    run: bash ./scripts/build.sh
```

Chỉ dùng mẫu cấu hình thật phù hợp công cụ CI của bạn; các trường `steps`, `shell`, `run` không phải chuẩn dùng chung. Việc chỉ định interpreter trong lệnh gọi vẫn giúp biểu đạt ý định.

Container tối giản có thể chỉ cung cấp `/bin/sh` qua BusyBox `ash` hoặc Dash; `bash` và `python3` có thể chưa được cài. Trên WSL, script chạy trong môi trường Linux với đường dẫn/`PATH`/quyền và cách tìm chương trình riêng, không tự tương đương PowerShell trên Windows host.

**Quy trình xác minh cho mỗi môi trường:**

1. Chương trình nào khởi chạy script? Interpreter có được chỉ rõ không?
2. Nó nằm ở đường dẫn nào, là phiên bản bao nhiêu?
3. CWD, `PATH`, biến môi trường và locale là gì?
4. Shell nào giải thích quoting và toán tử của lệnh gọi?
5. Stdin/stdout/stderr được nối đi đâu? Ai đọc mã thoát?

Hãy quan sát **từ bên trong tác vụ thật**, không suy luận từ thiết lập terminal cá nhân.

## 16. Tránh viết script dựa vào profile hoặc alias cá nhân

Ở phiên tương tác, shell có thể tự tải cấu hình:

- Bash: `.bashrc`, `.bash_profile` hoặc file khác tùy login/interactive mode.
- PowerShell: các file `$PROFILE` phù hợp phiên và host.
- IDE/terminal có thể thêm alias, module, function và `PATH`.

Script chạy không tương tác thường **không nạp cùng cấu hình**. Vì thế alias `mydeploy` chạy được khi bạn nhập tay có thể không tồn tại trong CI.

Ví dụ Bash nên dùng công cụ thực hoặc function được định nghĩa trong script:

```bash
#!/usr/bin/env bash

check_dependency() {
  command -v "$1" >/dev/null 2>&1
}

if ! check_dependency git; then
  printf 'Thiếu git trong PATH\n' >&2
  exit 127
fi
```

Nếu workflow phụ thuộc phiên bản hoặc vị trí của `git`, phải kiểm tra thêm thông tin đó. `command -v` chỉ xác minh cách shell tìm **tên**, không chứng thực nguồn gốc hay độ an toàn của executable.

Trong PowerShell, `Import-Module` hoặc đường dẫn module có thể cần được chỉ rõ để tránh phụ thuộc module được profile nạp trước. Luôn cân nhắc tính di động của module giữa Windows PowerShell và PowerShell 7.

## 17. Script đọc đối số: cú pháp phụ thuộc ngôn ngữ

Bash lấy đối số vị trí bằng `$1`, `$2`, và chuyển tiếp nguyên vẹn bằng `"$@"`:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s FILE\n' "$0" >&2
  exit 2
fi

input=$1
printf 'Input: <%s>\n' "$input"
```

PowerShell dùng `param`:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

Write-Output "Input: <$InputPath>"
```

Python thường dùng `argparse` hoặc `sys.argv`. Ba ví dụ đều nhận một thông tin tương tự nhưng **quy tắc parse cú pháp gọi và thông báo lỗi** khác nhau.

Đặc biệt, trong Bash:

```bash
args=(--input "$input" --mode fast)
"$program" "${args[@]}"
```

Mảng giữ từng đối số là một phần tử. Đừng tự ghép nhiều đối số thành một chuỗi rồi thực thi bằng `eval`. Trong PowerShell cũng nên dùng mảng/splatting và toán tử gọi `&`; tránh `Invoke-Expression` với dữ liệu không tin cậy.

## 18. Biến môi trường và CWD không nằm trong mã nguồn script

Một script có thể dùng cùng mã nguồn nhưng nhận giá trị khác nhau vì môi trường:

```bash
APP_MODE=dev bash ./run.sh
APP_MODE=prod bash ./run.sh
```

Trong Bash, phép gán ngay trước lệnh cung cấp biến môi trường cho lời gọi bên ngoài; `export APP_MODE=dev` dùng khi cần nhiều tiến trình con cùng kế thừa.

Trong PowerShell:

```powershell
$env:APP_MODE = 'dev'
pwsh -NoProfile -File .\run.ps1
```

Biến PowerShell thông thường `$APP_MODE` không tự thành biến môi trường `$env:APP_MODE`.

Ngoài ra, một đường dẫn tương đối như `./data/input.json` thường được diễn giải theo **CWD của tiến trình**, không nhất thiết theo thư mục chứa script. Vì thế script chạy từ IDE hay CI có thể không tìm thấy tệp.

Trong Bash, khi thật sự cần thư mục chứa script, một cách hay gặp là dựa vào `BASH_SOURCE`, nhưng cần hiểu giới hạn với symlink/source:

```bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
printf 'Script directory: %s\n' "$script_dir"
```

Đây là ví dụ dành cho Bash; không dùng `BASH_SOURCE` trong POSIX `sh`. Với PowerShell script file, `$PSScriptRoot` thường biểu diễn thư mục chứa tệp script; với Python, có thể dựa vào `__file__` rồi xử lý bằng `pathlib.Path` tùy hoàn cảnh.

## 19. Quoting phải theo interpreter đang phân tích mã

Một chuỗi đường dẫn có dấu cách có thể cần quoting trong cả ba ngôn ngữ, nhưng **cú pháp escape khác nhau**.

| Mục đích | Bash/POSIX `sh` | PowerShell |
| --- | --- | --- |
| Chuỗi nguyên văn | `'C:\Data Files\input.txt'` | `'C:\Data Files\input.txt'` |
| Mở rộng biến trong chuỗi | `"$file"` | `"$file"` |
| Biến môi trường | `$HOME` hoặc `${HOME}` | `$env:HOME` |
| Nối biến với hậu tố | `"${prefix}-suffix"` | `"${prefix}-suffix"` hoặc toán tử `+` |
| Escape trong nháy kép | Backslash tùy ký tự | Backtick của PowerShell |
| Truyền nguyên đối số có dấu cách | `"$file"` | `& $program @arguments` với phần tử mảng |

**Lưu ý về cú pháp ranh giới biến:** trong Bash, để nối chuỗi `suffix` sau biến `prefix`, nên viết `"${prefix}-suffix"`. Trong PowerShell, biến có thể đặt trong cú pháp `${prefix}` khi cần phân biệt tên; ở đây hai shell có hình dạng gần giống nhưng nhiều quy tắc khác nhau.

Ví dụ Bash:

```bash
file='./Báo cáo cuối kỳ.txt'
printf 'Path: <%s>\n' "$file"
```

PowerShell:

```powershell
$file = '.\Báo cáo cuối kỳ.txt'
Write-Output "Path: <$file>"
```

Khi **một script gọi script khác qua shell thứ hai**, cần biết **shell nào xử lý lớp quoting nào**. Tránh đóng gói cả chương trình và đối số thành một chuỗi rồi sử dụng `bash -c`, `eval` hoặc `Invoke-Expression` với dữ liệu không tin cậy.

## 20. Luồng vào ra và mã thoát phải có hợp đồng rõ

Chọn interpreter đúng chưa đủ. Một script tự động hóa phải quy định:

- **stdin:** có đọc dữ liệu từ pipe, tệp hay terminal không?
- **stdout:** dữ liệu kết quả cho chương trình khác, hay báo cáo cho người đọc?
- **stderr:** lỗi/chẩn đoán có tách khỏi dữ liệu không?
- **Mã thoát:** khi nào là thành công, khi nào thất bại?

Mẫu Bash:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s FILE\n' "$0" >&2
  exit 2
fi

if [[ ! -f $1 ]]; then
  printf 'ERROR: missing file: %s\n' "$1" >&2
  exit 1
fi

printf '%s\n' "$1"
exit 0
```

Mẫu PowerShell:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    [Console]::Error.WriteLine("ERROR: missing file: $InputPath")
    exit 1
}

Write-Output $InputPath
exit 0
```

Trong Bash, `$?` chứa trạng thái lệnh vừa chạy; cần đọc ngay. Với chương trình native trong PowerShell, `$LASTEXITCODE` thường là mã thoát của chương trình native cuối, trong khi cmdlet PowerShell có cơ chế lỗi riêng. `exit` trong script PowerShell có thể kết thúc phiên/tiến trình khi chạy trong một số cách gọi; dùng có chủ đích thay vì sao chép mọi ví dụ Bash.

**Đầu ra trông đúng không chứng minh script đã thành công**: một script có thể in dữ liệu một phần rồi trả mã khác 0.

## 21. `set -e`, `pipefail` và xử lý lỗi phụ thuộc shell

Một số script Bash dùng:

```bash
set -euo pipefail
```

Các tùy chọn có vai trò:

- `-e` (*errexit*) yêu cầu Bash thoát ở nhiều tình huống lệnh thất bại, **nhưng có ngoại lệ** trong `if`, `while`, `&&`, `||` và pipeline.
- `-u` giúp phát hiện biến chưa được đặt trong các ngữ cảnh áp dụng.
- `pipefail` thay cách tổng hợp mã thoát pipeline khi thành phần trước lệnh cuối thất bại.

Không thể đem nguyên `set -euo pipefail` sang `#!/bin/sh`: `pipefail` không phải tùy chọn POSIX bắt buộc, và behavior `set -e` có những chi tiết khó dự đoán.

Đối với lệnh quan trọng, kiểm tra rõ:

```bash
if curl --fail --silent --show-error "$url" > output.json; then
  printf 'Tải dữ liệu thành công\n' >&2
else
  status=$?
  printf 'Tải dữ liệu thất bại: %s\n' "$status" >&2
  exit "$status"
fi
```

Ví dụ giả định `url` được cấu hình hợp lệ; `curl` chỉ có tính minh họa. Với shell không có `pipefail`, không được chỉ dựa vào trạng thái lệnh cuối pipeline để bảo đảm tất cả lệnh nguồn thành công.

Trong PowerShell, `$ErrorActionPreference` và tham số `-ErrorAction Stop` ảnh hưởng cách xử lý **lỗi không kết thúc** của cmdlet. Khi gọi chương trình native, vẫn phải kiểm tra mã thoát phù hợp; đặt `$ErrorActionPreference = 'Stop'` không tự chứng minh mọi executable trả `0`.

## 22. CRLF, UTF-8 BOM và lỗi “bad interpreter”

Một script Unix có shebang và quyền chạy vẫn có thể lỗi:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

Nguyên nhân thường là tệp được lưu theo newline **CRLF**: ký tự `\r` ở cuối dòng shebang có thể được coi là một phần đối số interpreter. Một lỗi khác là BOM UTF-8 đặt **trước `#!`** khiến shebang không còn ở byte đầu.

Trong dự án đa nền tảng:

1. Lưu script shell Unix dạng văn bản có **LF**.
2. Giữ `#!` ở **đầu tệp**, không có BOM đứng trước.
3. Dùng trình soạn thảo/IDE có cấu hình newline và encoding minh bạch.
4. Kiểm tra byte nếu thông báo lỗi khó hiểu; đừng chỉ nhìn văn bản hiển thị.

Ví dụ trên hệ có `od`:

```bash
od -An -tx1 -N 48 ./hello.sh
```

Byte mở đầu `23 21` tương ứng với `#!`; `0d 0a` là CRLF, còn `0a` là LF. Các ký tự khác trong tệp có thể dùng UTF-8, nhưng shebang vẫn cần đúng vị trí.

Không phải mọi lỗi interpreter đều do CRLF. `No such file or directory` còn có thể do **đường dẫn interpreter không tồn tại**, tệp không tìm thấy, symlink hỏng hoặc cấu hình runner sai.

## 23. Phiên bản runtime là một dependency

Script có thể phụ thuộc:

- Phiên bản Bash hỗ trợ mảng kết hợp hoặc builtin cụ thể.
- Phiên bản PowerShell có cmdlet, syntax hoặc cơ chế truyền native arguments mong muốn.
- Phiên bản Python có tính năng cú pháp/thư viện chuẩn nhất định.
- Module PowerShell, Python packages hoặc chương trình ngoài như `git`/`curl`.

Một bài kiểm tra tối thiểu trong Bash:

```bash
#!/usr/bin/env bash

if (( BASH_VERSINFO[0] < 4 )); then
  printf 'Cần Bash >= 4, hiện có %s\n' "$BASH_VERSION" >&2
  exit 2
fi
```

Đây là ví dụ **dành cho Bash**, không được parse bằng `sh`. Nếu yêu cầu tính năng của Bash 4.3 hoặc 5.2, cần kiểm tra cả số phiên bản phụ thích hợp, không chỉ major.

Trong PowerShell, một script có thể khai báo điều kiện phiên bản:

```powershell
#Requires -Version 7.2

param(
    [string]$InputPath
)

Write-Output $InputPath
```

Điều kiện `#Requires` có hiệu lực theo cơ chế PowerShell khi script được thực thi; ví dụ yêu cầu PowerShell tối thiểu 7.2, không bảo đảm module cụ thể đã tồn tại.

Với Python, **virtual environment** giúp tách dependency:

```text
python3 -m venv .venv
```

Sau đó chạy **đúng interpreter trong môi trường ảo** theo nền tảng, ví dụ `./.venv/bin/python` trên Unix hay `.\.venv\Scripts\python.exe` trên Windows. Đừng dựa vào việc `python` trỏ tới môi trường ảo khi task runner không thực hiện activation.

## 24. Không dùng shebang hoặc PATH như cơ chế bảo mật

Một script có thể bị ảnh hưởng bởi:

- `PATH` chứa thư mục không tin cậy, dẫn đến chọn nhầm `bash`, `python` hoặc một CLI cùng tên.
- Runtime hoặc package được tải từ nguồn không được kiểm soát.
- Dữ liệu đến từ người dùng bị ghép thành lệnh shell và đánh giá lại bằng `eval`, `bash -c` hoặc `Invoke-Expression`.
- Token bị in trong stdout, stderr, lịch sử lệnh hoặc log CI.
- Script có quyền ghi/xóa quá rộng so với nhiệm vụ.

Ví dụ thiết kế nên tránh:

```bash
input='./Báo cáo cuối kỳ.txt'
command_text="tool --input $input"

# Không dùng dữ liệu làm mã thực thi:
# eval "$command_text"
```

Cách tốt hơn là giữ từng phần tử:

```bash
args=(--input "$input")
tool "${args[@]}"
```

Nếu cần bảo đảm một executable cụ thể, dùng **đường dẫn đã được xác minh** và quyền truy cập phù hợp thay vì chỉ tin tên trần. Không cho phép một tệp script nhận từ nguồn không đáng tin cậy được source hoặc thực thi chỉ vì nó có đuôi `.sh` hay `.ps1`.

Với bí mật, ưu tiên cơ chế quản lý bí mật và kênh đầu vào mà ứng dụng hỗ trợ, không xem biến môi trường hoặc đối số là kho bí mật tự động an toàn.

## 25. Tình huống 1: script cài đặt chạy bằng `sh` nhưng lại dùng Bash

**Bối cảnh:** một script `install.sh` có mã:

```bash
#!/bin/sh
files=("./Báo cáo A.txt" "./Báo cáo B.txt")

for file in "${files[@]}"; do
  printf 'FILE: %s\n' "$file"
done
```

Đây **không phải script POSIX `sh`** vì có cú pháp mảng Bash. Trên hệ mà `/bin/sh` là Dash, script có thể báo lỗi cú pháp.

Có hai hướng sửa hợp lệ, tùy **hợp đồng nền tảng**:

**Hướng A — chủ đích yêu cầu Bash:**

```bash
#!/usr/bin/env bash
files=("./Báo cáo A.txt" "./Báo cáo B.txt")

for file in "${files[@]}"; do
  printf 'FILE: %s\n' "$file"
done
```

Ghi yêu cầu Bash trong tài liệu triển khai và **gọi bằng Bash** khi kiểm thử:

```bash
bash ./install.sh
```

**Hướng B — thật sự cần POSIX `sh`:** thay mảng bằng tham số vị trí:

```sh
#!/bin/sh
set -- "./Báo cáo A.txt" "./Báo cáo B.txt"

for file do
  printf 'FILE: %s\n' "$file"
done
```

Trong POSIX shell, `set --` có thể đặt các tham số vị trí cho script/function; `for file do` duyệt từng tham số. Cách này không cần mảng Bash nhưng lưu ý nó **thay thế danh sách tham số vị trí hiện tại**. Nếu các tham số cũ còn quan trọng, cần thiết kế phạm vi hoặc lưu/chuyển chúng thích hợp.

**Bài học:** sửa shebang chỉ đúng khi bạn **thay đổi hợp đồng runtime một cách có chủ đích**. Nếu mục tiêu là POSIX di động, phải sửa chính **cú pháp**.

## 26. Tình huống 2: script PowerShell chạy trên laptop nhưng lỗi ở CI

**Bối cảnh:** nhà phát triển chạy một tệp `build.ps1` bằng PowerShell 7, sử dụng tính năng chỉ có trong bản mới. CI trên Windows lại gọi `powershell.exe` và chạy trong Windows PowerShell 5.1.

Chẩn đoán **trong cùng tác vụ CI**:

```powershell
Write-Output "PSVersion: $($PSVersionTable.PSVersion)"
Write-Output "PSEdition: $($PSVersionTable.PSEdition)"
Write-Output "CWD: $(Get-Location)"
```

Sau đó chọn một trong hai hướng:

- **Yêu cầu PowerShell 7+:** cài/sử dụng `pwsh` trong runner, cấu hình tác vụ gọi executable phù hợp, kiểm tra module và kiến trúc.
- **Hỗ trợ PowerShell 5.1:** điều chỉnh cú pháp, APIs, module và cách truyền đối số; kiểm thử thật trên 5.1. Không chỉ xóa `#Requires` rồi hy vọng thành công.

Trong PowerShell 7, cách truyền một số đối số cho native executable (đặc biệt đối số rỗng và dấu nháy nhúng) còn khác các cơ chế cũ. Với đầu vào phức tạp, hãy dùng chương trình thử in từng đối số thực sự nhận được thay vì chỉ nhìn câu lệnh in trên màn hình.

**Bài học:** runtime là **dependency của tác vụ**, không phải thuộc tính vĩnh viễn của đuôi `.ps1`.

## 27. Tình huống 3: một script Python được chọn sai môi trường ảo

**Bối cảnh:** lệnh `python3 ./summarize.py` chạy được trong terminal phát triển, nhưng CI báo thiếu package hoặc sai phiên bản Python. Nguyên nhân thường là **`python3` trỏ tới interpreter khác**.

Trong chính tiến trình Python, kiểm tra:

```python
import os
import sys

print("Python:", sys.version)
print("Executable:", sys.executable)
print("CWD:", os.getcwd())
```

Nếu dùng virtual environment, nên để runner gọi đúng đường dẫn interpreter của môi trường ảo sau bước cài dependency, ví dụ:

```bash
./.venv/bin/python ./summarize.py --file ./data.json
```

Trên Windows, đường dẫn thường có dạng `.\.venv\Scripts\python.exe`. Tệp interpreter ấy phải tồn tại thật trong workspace và đúng nền tảng.

**Lưu ý:** virtual environment được tạo cho một môi trường có thể chứa đường dẫn tuyệt đối hoặc thư viện/nhị phân phụ thuộc nền tảng; không nên sao chép nguyên thư mục `.venv` giữa các hệ điều hành rồi giả định sẽ hoạt động. Hãy tái tạo môi trường và cài dependency theo file khai báo được kiểm soát.

## 28. Quy trình chọn ngôn ngữ và xác minh trình thông dịch

Trước khi viết hoặc chạy một script trong dự án, hãy lần lượt trả lời:

1. **Script phục vụ việc gì?** Ghép vài tiện ích, quản trị Windows, parse JSON, gọi API hay logic phức tạp?
2. **Chạy ở đâu?** Linux, macOS, Windows, WSL, container tối giản, IDE, CI hay máy chủ?
3. **Interpreter nào có sẵn?** `sh`, Bash, `pwsh`, Windows PowerShell, Python hay runtime khác? Phiên bản?
4. **Cần portable đến mức nào?** Chỉ một image cố định hay nhiều OS/phiên bản phải hỗ trợ?
5. **Có cần dữ liệu có cấu trúc không?** PowerShell objects, Python JSON/CSV hay chỉ dòng văn bản Unix?
6. **Cách khởi chạy có tường minh không?** Shebang hợp lệ, interpreter được chọn, quyền và đường dẫn phù hợp?
7. **Những gì được kế thừa?** CWD, `PATH`, env, locale, profile, quyền user, module và dependency.
8. **Các đối số có được bảo toàn không?** Dấu cách, ký tự đặc biệt, chuỗi rỗng và tên bắt đầu bằng dấu `-`.
9. **Giao diện đầu ra có ổn định không?** Stdout, stderr, dữ liệu JSON/CSV, trạng thái lỗi và encoding.
10. **Có rủi ro bảo mật không?** Đường thực thi giả mạo, source mã lạ, bí mật trong log, quyền xóa/ghi quá rộng.
11. **Đã thử ở runtime đích chưa?** Không chỉ trên terminal của người viết.

Nếu một câu trả lời còn chưa rõ, **đừng đoán**. Dùng lệnh quan sát tương ứng với shell và một bản thử nhỏ để thu bằng chứng trước khi triển khai tác vụ thực tế.

## 29. Bài tập thực hành

**Bài 1 — Nhận biết bốn thành phần.** Với lệnh `bash ./backup.sh -f "Báo cáo cuối kỳ.txt"`, xác định interpreter, tệp script, các đối số của script và những thành phần phụ thuộc môi trường.

**Bài 2 — Chọn POSIX hay Bash.** Một script dùng `[[ ... ]]`, mảng `items=(a b)` và `mapfile`. Nó có chạy với `#!/bin/sh` trên mọi Unix không? Nêu hai hướng sửa khác nhau.

**Bài 3 — Shebang.** So sánh `#!/bin/sh`, `#!/bin/bash` và `#!/usr/bin/env bash`. Trường hợp nào phụ thuộc tìm `bash` qua `PATH`? Trường hợp nào không bảo đảm runtime là Bash?

**Bài 4 — Chế độ gọi.** Với script có shebang Bash, dự đoán sự khác nhau giữa `./script.sh`, `bash script.sh`, `sh script.sh` và `source script.sh`. Trường hợp nào cần executable bit, trường hợp nào ảnh hưởng shell hiện tại?

**Bài 5 — Quyền.** Tạo một script Unix trong thư mục thực hành và thử chạy bằng `bash ./script.sh` trước khi thêm quyền thực thi. Sau đó dùng `chmod u+x` để chạy trực tiếp. Giải thích vai trò quyền đọc, quyền chạy và shebang.

**Bài 6 — Phiên bản.** Kiểm tra `bash --version`, `$BASH_VERSION` trong Bash, `$PSVersionTable.PSVersion` trong PowerShell và `sys.executable` trong Python. Thông tin nào cho thấy interpreter đang chạy mã?

**Bài 7 — Bash 3 và Bash 4.** Vì sao script có `declare -A` hoặc `mapfile` có thể thất bại trên một máy macOS cung cấp Bash 3.2 mặc định? Đề xuất cách xác nhận phiên bản hoặc thay tính năng.

**Bài 8 — PowerShell 5.1 và 7+.** Giải thích vì sao `powershell.exe` và `pwsh` không nên được coi là một runtime. Hãy liệt kê những thứ cần xác minh trước khi chạy một script `.ps1` trong CI.

**Bài 9 — CRLF và BOM.** Một script có shebang đúng nhưng báo `bad interpreter` hoặc không nhận ra interpreter. Nêu cách dùng `od` quan sát byte và giải thích tác động của `0d 0a`, BOM trước `#!`.

**Bài 10 — Quoting.** Một script gọi chương trình với đường dẫn `Báo cáo cuối kỳ.txt`. Viết cách bảo toàn một đối số trong Bash và PowerShell; giải thích vì sao không nên dùng `eval` hoặc `Invoke-Expression`.

**Bài 11 — CWD.** Script đọc `./data/input.json` chạy được trong terminal nhưng lỗi trong IDE. Phân biệt CWD, thư mục chứa script và `PATH`; nêu phép kiểm tra trong Bash/PowerShell/Python.

**Bài 12 — Luồng và mã thoát.** Viết một script xuất dữ liệu duy nhất lên stdout, thông báo lỗi lên stderr và mã khác 0 khi đầu vào không tồn tại. So sánh cách làm trong Bash và PowerShell.

**Bài 13 — Runtime Python.** Tạo một virtual environment trong thư mục thử (khi máy có Python), gọi trực tiếp interpreter trong môi trường đó và in `sys.executable`. Vì sao không nên chỉ tin tên `python` trong một terminal khác?

**Bài 14 — Chọn ngôn ngữ.** Với ba nhiệm vụ: bootstrap container tối giản, báo cáo dịch vụ Windows và xử lý nhiều tệp JSON kèm test, hãy chọn ngôn ngữ/runtime và giải thích ưu/nhược điểm.

**Bài 15 — CI có shell khác.** Một script Bash chạy được cục bộ nhưng CI mặc định dùng `sh` và lỗi `Syntax error: "(" unexpected`. Hãy đề xuất quy trình tìm nguyên nhân, sửa cấu hình runner hoặc chuyển mã về POSIX.

**Bài 16 — Bảo mật.** Một pipeline CI tải script từ nguồn chưa kiểm chứng rồi chạy trực tiếp với quyền ghi rộng. Liệt kê các rủi ro về nguồn mã, interpreter/`PATH`, quyền, biến môi trường và log; đề xuất quy trình an toàn hơn.

## 30. Ghi nhớ

- **Ngôn ngữ, trình thông dịch, cách khởi chạy và môi trường tiến trình là những quyết định khác nhau.**
- **POSIX `sh`** phù hợp script Unix tối giản, di động; không đưa Bashism vào `#!/bin/sh`.
- **Bash** phù hợp khi cần mảng, điều kiện và phối hợp công cụ Unix, nhưng cần kiểm tra phiên bản.
- **PowerShell** có pipeline đối tượng; phân biệt `powershell.exe` (Windows PowerShell) với `pwsh` (PowerShell 7+).
- **Python** thường hợp lý khi xử lý dữ liệu có cấu trúc, API và logic cần kiểm thử sâu.
- **Shebang `#!` trên Unix chỉ định interpreter khi tệp được thực thi theo cơ chế hỗ trợ**; gọi `sh script.sh` không bị shebang Bash chuyển thành Bash.
- **`#!/usr/bin/env bash` phụ thuộc `PATH`**, còn shebang đường dẫn cố định phụ thuộc tệp interpreter thực sự tồn tại.
- **Trực tiếp thực thi script Unix thường cần quyền executable**; gọi bằng interpreter cần quyền đọc và phụ thuộc quy tắc interpreter.
- **CRLF, BOM, CWD, PATH, phiên bản và profile** có thể khiến một tệp mã giống nhau hoạt động khác giữa terminal, IDE, CI và container.
- **Script tốt phải có hợp đồng đối số, môi trường, stdout/stderr và mã thoát rõ ràng**, đồng thời kiểm tra độ an toàn của interpreter và chương trình ngoài.

Chọn **đúng ngôn ngữ và trình thông dịch** ngay từ đầu giúp script dễ bảo trì, tránh lỗi chỉ xuất hiện khi đổi môi trường, đồng thời đặt nền tảng cho việc tự động hóa dòng lệnh an toàn, có thể kiểm chứng trên Bash, PowerShell và các runtime khác.
