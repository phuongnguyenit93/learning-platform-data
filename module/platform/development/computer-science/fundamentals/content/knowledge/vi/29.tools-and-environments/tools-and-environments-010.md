# Tự động hóa thao tác lặp lại và kiểm tra kết quả bằng mã thoát

Trong chương **Công cụ và môi trường**, người học cần biết biến một chuỗi thao tác thủ công thành quy trình có thể chạy lại, phát hiện lỗi và báo kết quả rõ ràng. Ví dụ, trước khi tạo báo cáo, một nhóm thường phải kiểm tra dữ liệu, chạy kiểm thử, sinh tệp đầu ra rồi chuyển kết quả cho bước tiếp theo. Nếu thực hiện bằng tay, rất dễ bỏ qua một bước hoặc tiếp tục dùng dữ liệu sai sau khi lệnh trước đã thất bại.

**Tự động hóa** là tổ chức các thao tác thành chương trình hoặc kịch bản thực thi có đầu vào, điều kiện, kết quả và cách xử lý lỗi xác định. **Mã thoát (exit code/exit status)** là tín hiệu đơn giản để một tiến trình báo cho chương trình gọi biết nó đã hoàn thành theo quy ước nào. Biết đọc tín hiệu này giúp tạo chuỗi công việc có thể dừng đúng chỗ, ghi nhận thất bại và tránh công bố kết quả không hợp lệ.

Kỹ năng này kết nối các khái niệm khoa học máy tính: **luồng điều khiển** quyết định bước kế tiếp, **logic** biểu diễn điều kiện thành công, **hệ điều hành** quản lý tiến trình và mã kết thúc, **I/O** tạo tác dụng phụ lên tệp hoặc mạng, còn **kiểm thử** giúp xác nhận rằng quy trình thật sự xử lý đúng cả đường thành công lẫn đường lỗi.

## 1. Từ thao tác lặp lại đến quy trình có hợp đồng

Xét một quy trình minh họa:

1. Nhận tệp CSV hàng tồn kho.
2. Kiểm tra cấu trúc và số lượng hàng.
3. Chạy bộ kiểm thử của chương trình xử lý.
4. Sinh báo cáo.
5. Chỉ bàn giao báo cáo khi các bước bắt buộc đã thành công.

Nếu bỏ qua bước 2 vì thao tác thủ công, chương trình tạo báo cáo có thể đọc nhầm dữ liệu âm hoặc sai định dạng. Nếu bước 3 thất bại nhưng vẫn chạy bước 4, kết quả có thể được sinh từ phiên bản phần mềm chưa đáng tin cậy.

```mermaid
flowchart TD
    A[Nhận tệp đầu vào] --> B[Kiểm tra dữ liệu]
    B --> C{Mã thoát bằng 0?}
    C -- Không --> X[Báo lỗi và dừng]
    C -- Có --> D[Chạy kiểm thử]
    D --> E{Kiểm thử đạt?}
    E -- Không --> X
    E -- Có --> F[Sinh báo cáo]
    F --> G{Bước sinh báo cáo đạt?}
    G -- Không --> X
    G -- Có --> H[Xác nhận đầu ra và bàn giao]
```

Mỗi bước nên có một **hợp đồng thực thi**: nhận đầu vào gì, tạo đầu ra gì, thành công nghĩa là gì, mã thoát nào báo thất bại, và có được chạy lại an toàn không. Khi quy trình gồm nhiều bước, hợp đồng của từng bước là nền tảng để tự động hóa toàn bộ.

| Thành phần của bước | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Đầu vào | Dữ liệu hoặc tham số đến từ đâu? | Đường dẫn `inventory.csv` |
| Tiền điều kiện | Điều gì phải đúng trước khi chạy? | Tệp tồn tại và có quyền đọc |
| Hành vi | Bước thực hiện công việc nào? | Xác minh cột và giá trị số lượng |
| Đầu ra | Kết quả nào được tạo? | Log, báo cáo, tệp kiểm tra |
| Thành công | Điều kiện nào để xem là đạt? | Không có dòng dữ liệu không hợp lệ |
| Thất bại | Báo hiệu và xử lý lỗi ra sao? | Exit code khác 0 và thông báo trên stderr |
| Chạy lại | Lặp bước có gây dữ liệu trùng hay ghi đè sai? | Chỉ tạo đầu ra sau khi toàn bộ dữ liệu hợp lệ |

## 2. Mã thoát của tiến trình là gì?

Khi một tiến trình kết thúc, hệ điều hành và môi trường thực thi có cơ chế ghi nhận trạng thái kết thúc. Trên các shell thông dụng, quy ước chính là:

- **`0` thường nghĩa là thành công** theo hợp đồng của chương trình.
- **Giá trị khác `0` thường nghĩa là lệnh không hoàn thành như dự kiến**, hoặc báo một kết quả điều kiện đặc biệt cần người gọi giải thích theo tài liệu của lệnh.

Không nên tự gán mọi mã khác 0 cùng một ý nghĩa. Chẳng hạn, một chương trình kiểm tra cú pháp có thể dùng `2` cho sai tham số; một công cụ tìm kiếm có thể dùng `1` cho “không tìm thấy kết quả”; một ứng dụng khác có thể định nghĩa các mã riêng.

| Kênh phản hồi | Được dùng để làm gì? | Có đủ để quyết định thành công? |
| --- | --- | --- |
| **stdout** | Dữ liệu kết quả thông thường; có thể được nối sang lệnh khác | Không, dữ liệu có thể tồn tại trước khi lệnh lỗi |
| **stderr** | Chẩn đoán, cảnh báo, thông báo lỗi | Không, có chương trình ghi cảnh báo mà vẫn trả mã 0 |
| **exit code** | Kết luận ngắn gọn về trạng thái kết thúc theo quy ước | Là tín hiệu điều khiển chính nhưng cần hiểu hợp đồng |
| **Tệp hoặc trạng thái đầu ra** | Sản phẩm và tác dụng phụ của công việc | Cần kiểm tra khi tính đúng đắn phụ thuộc nội dung |

Ví dụ, chương trình in “Đã xử lý 100 dòng” rồi mới phát hiện dòng 101 không hợp lệ. Nếu nó trả mã khác 0, bên gọi **phải xem cả bước là thất bại**, ngay cả khi stdout có vẻ khả quan. Ngược lại, một lệnh trả 0 không tự chứng minh báo cáo có đúng nghiệp vụ, không bị cũ hoặc chưa được kiểm tra quyền truy cập.

### 2.1. Mã thoát là hợp đồng giữa các tiến trình

Tài liệu của một chương trình dòng lệnh có thể quy định:

| Exit code do chương trình tự định nghĩa | Ý nghĩa minh họa | Cách bộ điều phối xử lý |
| ---: | --- | --- |
| 0 | Công việc đạt | Cho phép bước phụ thuộc tiếp tục |
| 2 | Cách sử dụng hoặc tham số không hợp lệ | Dừng; sửa lệnh gọi |
| 3 | Dữ liệu đầu vào không đạt yêu cầu | Dừng; yêu cầu sửa dữ liệu |
| 4 | Không thể đọc tệp hoặc truy cập tài nguyên | Dừng; kiểm tra tệp/quyền/môi trường |
| 5 | Không tạo được đầu ra | Dừng; kiểm tra lỗi ghi và dữ liệu còn dang dở |

Đây là **bảng mã mẫu của bài học**, không phải chuẩn bắt buộc cho mọi chương trình. Khi gọi lệnh bên ngoài, cần đọc quy ước mã thoát của chính lệnh đó. Một hệ điều hành có thể còn phân biệt tiến trình kết thúc bình thường với bị hủy bởi tín hiệu hoặc sự cố khác.

### 2.2. Mã thoát khác ngoại lệ và thông báo log

- **Ngoại lệ (exception):** cơ chế báo lỗi trong nội bộ ngôn ngữ hoặc chương trình. Một ngoại lệ không được xử lý thường khiến chương trình thất bại, nhưng mapping sang exit code phụ thuộc runtime và lớp gọi.
- **Log:** bằng chứng về những gì đã diễn ra; không nhất thiết quyết định bước tiếp theo.
- **Exit code:** dữ liệu điều khiển mà shell, CI hoặc tiến trình cha có thể đọc sau khi chương trình kết thúc.

Một script có thể bắt ngoại lệ, ghi log rồi vô tình thoát với `0`. Đây là lỗi trong **hợp đồng tự động hóa**: bên gọi tưởng bước thành công và tiếp tục. Vì vậy, cần bảo đảm các tình huống thất bại quan trọng thật sự dẫn đến mã thoát khác 0.

## 3. Kiểm tra mã thoát bằng Bash

Trên môi trường Bash, `$?` lưu trạng thái thoát của lệnh hoặc pipeline vừa hoàn thành. Cần đọc **ngay sau lệnh quan tâm**, vì các lệnh tiếp theo có thể thay thế giá trị đó.

```bash
python3 check_inventory.py inventory.csv
code=$?

if [ "$code" -ne 0 ]; then
    printf 'Kiem tra du lieu that bai (code=%s)\n' "$code" >&2
    exit "$code"
fi

printf 'Du lieu da dat kiem tra.\n'
```

Một cách trực tiếp hơn là kiểm tra ngay điều kiện của lệnh:

```bash
if python3 check_inventory.py inventory.csv; then
    printf 'Du lieu hop le.\n'
else
    code=$?
    printf 'Khong the tiep tuc: code=%s\n' "$code" >&2
    exit "$code"
fi
```

Cách thứ hai giảm nguy cơ có lệnh khác chạy xen giữa rồi làm mất mã thoát cần kiểm tra. Với lệnh thành công bắt buộc, có thể dùng toán tử `&&` để chỉ chạy lệnh sau khi lệnh trước trả thành công:

```bash
python3 check_inventory.py inventory.csv &&
python3 build_report.py inventory.csv report.json
```

Tuy nhiên, một pipeline tự động hóa nhiều bước thường cần thông báo lỗi rõ ràng hơn một chuỗi toán tử đơn giản.

### 3.1. Ví dụ script điều phối Bash

Giả sử `check_inventory.py`, các kiểm thử trong thư mục `tests` và `build_report.py` đã tồn tại trong một dự án minh họa. Có thể tạo kịch bản Bash như sau:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s <input.csv> <output.json>\n' "$0" >&2
    exit 2
fi

input=$1
output=$2

printf '1. Validating input...\n'
if python3 check_inventory.py "$input"; then
    printf 'Validation passed.\n'
else
    code=$?
    printf 'Validation failed: code=%s\n' "$code" >&2
    exit "$code"
fi

printf '2. Running tests...\n'
if python3 -m unittest discover -s tests; then
    printf 'Tests passed.\n'
else
    code=$?
    printf 'Tests failed: code=%s\n' "$code" >&2
    exit "$code"
fi

printf '3. Building report...\n'
python3 build_report.py "$input" "$output"

printf 'Pipeline completed.\n'
```

Đoạn script là **ví dụ cấu trúc**, không phải một workflow có sẵn trong module. Nó giả định hai chương trình Python được viết để tôn trọng hợp đồng đầu vào/đầu ra. `set -euo pipefail` là chế độ hữu ích trong Bash nhưng **không thay thế xử lý lỗi tường minh**:

- `-e` yêu cầu Bash thoát khi một số lệnh thất bại, nhưng có ngoại lệ trong ngữ cảnh `if`, `while`, `&&`, `||`, phủ định và một số trường hợp khác; không nên coi đó là cơ chế bắt mọi lỗi.
- `-u` giúp phát hiện việc dùng biến chưa được gán, nhưng không kiểm chứng giá trị biến có đúng hay không.
- `-o pipefail` giúp một pipeline báo lỗi khi một thành phần thất bại, thay vì chỉ dựa trên lệnh cuối; vẫn cần hiểu cách từng lệnh phân loại mã thoát.
- Đặt đường dẫn trong dấu ngoặc kép giúp xử lý tên tệp chứa khoảng trắng và giảm lỗi tách từ; không nên tự ghép chuỗi lệnh từ dữ liệu không tin cậy.

Nếu bước cuối `build_report.py` thất bại và mã thoát được truyền đi đúng, `set -e` sẽ ngừng trước dòng “Pipeline completed”. Với quy trình sản xuất có nhiều thao tác và yêu cầu dọn dẹp, nên bắt lỗi cuối cùng một cách tường minh hoặc dùng `trap` để đảm bảo trạng thái đầu ra được xử lý đúng.

### 3.2. Cẩn trọng với pipeline

Mặc định trong nhiều cấu hình Bash, trạng thái của pipeline là trạng thái của **lệnh cuối**:

```bash
# Nếu không bật pipefail, tee thành công có thể che lỗi
# của chương trình tạo báo cáo.
python3 build_report.py data.csv output.json | tee build.log
```

Để không bỏ sót lỗi của lệnh tạo báo cáo trong Bash:

```bash
set -o pipefail

if python3 build_report.py data.csv output.json | tee build.log; then
    printf 'Build step succeeded.\n'
else
    code=$?
    printf 'Build pipeline failed: %s\n' "$code" >&2
    exit "$code"
fi
```

`tee` trong ví dụ ghi **stdout** ra tệp và màn hình; stderr vẫn đi qua kênh lỗi riêng nếu không chuyển hướng. Với `pipefail`, Bash trả trạng thái khác 0 của lệnh thất bại ngoài cùng bên phải trong pipeline, hoặc 0 nếu tất cả thành công. Nếu cần biết **chính xác lệnh nào** thất bại, phải thu thập trạng thái từng thành phần (ví dụ `PIPESTATUS` ngay sau pipeline) hoặc tách các bước.

Một số lệnh dùng mã khác 0 cho kết quả điều kiện bình thường. Chẳng hạn `grep` thường trả 1 khi **không tìm thấy dòng khớp**. Trong bài toán “tìm xem có dòng ERROR không”, kết quả đó có thể là điều tốt. Không được mặc định mọi mã 1 trong một pipeline đều có nghĩa dữ liệu hỏng; phải xem tài liệu của lệnh và ý nghĩa nghiệp vụ.

## 4. Kiểm tra mã thoát trong PowerShell trên Windows

PowerShell có hai cơ chế cần phân biệt:

- `$LASTEXITCODE`: mã thoát của **chương trình native** vừa chạy, như `python.exe` hoặc một công cụ dòng lệnh bên ngoài. Không nên đọc nó sau một cmdlet rồi tưởng đó là trạng thái của cmdlet.
- `$?`: trạng thái thành công của **thao tác PowerShell gần nhất** theo quy tắc của phiên bản PowerShell. Biến này không phải bản sao tổng quát của `$LASTEXITCODE` và có thể thay đổi sau lệnh khác.

Ví dụ dùng Python như tiến trình con:

```powershell
python .\check_inventory.py .\inventory.csv
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Error "Validation failed (code=$code)"
    exit $code
}

Write-Output "Validation passed."
```

**Ghi nhớ:** lưu `$LASTEXITCODE` ngay sau lệnh native mà bạn muốn theo dõi. Nếu chạy một công cụ khác trước đó, giá trị có thể đã bị thay đổi hoặc không còn phản ánh lệnh quan tâm. Nếu một chương trình được chạy qua lớp bọc khác, cần xác minh lớp bọc truyền lại mã thoát như thế nào.

Với **cmdlet PowerShell**, cách xử lý thường dùng là biến lỗi phù hợp thành ngoại lệ rồi bắt bằng `try/catch`:

```powershell
try {
    Copy-Item -LiteralPath ".\inventory.csv" `
        -Destination ".\inventory-copy.csv" -ErrorAction Stop
    Write-Output "Copy succeeded."
}
catch {
    Write-Error "Copy failed: $($_.Exception.Message)"
    exit 4
}
```

Trong PowerShell, nhiều lỗi của cmdlet là **non-terminating errors**: ghi thông báo lỗi nhưng không nhất thiết làm nhánh điều khiển dừng như một ngoại lệ. `-ErrorAction Stop` giúp chuyển lỗi phù hợp thành lỗi dừng để `catch` xử lý. Cơ chế này khác với kiểm tra exit code của chương trình native.

Không dùng `&&` và `||` theo cú pháp Bash trong **Windows PowerShell 5.1**; hãy dùng `if`, `try/catch` và kiểm tra mã thoát tường minh. Các phiên bản PowerShell mới hơn có thể hỗ trợ thêm cú pháp, nên phải ghi rõ shell mục tiêu khi chia sẻ script.

### 4.1. Kịch bản PowerShell điều phối ba bước

```powershell
param(
    [Parameter(Mandatory = $true)][string]$InputCsv,
    [Parameter(Mandatory = $true)][string]$OutputJson
)

python .\check_inventory.py $InputCsv
$code = $LASTEXITCODE
if ($code -ne 0) { exit $code }

python -m unittest discover -s tests
$code = $LASTEXITCODE
if ($code -ne 0) { exit $code }

python .\build_report.py $InputCsv $OutputJson
$code = $LASTEXITCODE
if ($code -ne 0) { exit $code }

Write-Output "Pipeline completed."
exit 0
```

Ví dụ giả định công cụ `python` khả dụng, chương trình và kiểm thử tuân thủ hợp đồng exit code, và các đường dẫn được chạy trong đúng thư mục dự án. Tham số bắt buộc được khai báo ở đầu script để giảm việc dùng giá trị mơ hồ.

## 5. Trả mã thoát rõ ràng từ chương trình Python

Để các script phối hợp đáng tin cậy, mỗi công cụ nên tự định nghĩa **điều kiện thành công** và **phân loại lỗi có ích**. Python có `sys.exit(code)`; một cách tổ chức rõ ràng là để hàm `main()` trả mã số nguyên, rồi chuyển mã đó thành trạng thái kết thúc.

Ví dụ công cụ `check_inventory.py` chỉ chấp nhận CSV có hai cột `sku,quantity`, mỗi `sku` không rỗng và `quantity` là số nguyên không âm viết bằng chữ số ASCII:

```python
import argparse
import csv
import re
import sys
from pathlib import Path


def validate_csv(path: Path) -> None:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)

        if reader.fieldnames != ["sku", "quantity"]:
            raise ValueError("Expected CSV columns: sku,quantity")

        for line_number, row in enumerate(reader, start=2):
            sku = row.get("sku")
            quantity_text = row.get("quantity")

            if not sku or not sku.strip():
                raise ValueError(f"Line {line_number}: empty sku")

            if quantity_text is None or not re.fullmatch(
                r"[0-9]+", quantity_text
            ):
                raise ValueError(
                    f"Line {line_number}: quantity must be non-negative integer"
                )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()

    try:
        validate_csv(args.file)
    except (OSError, UnicodeError) as exc:
        print(f"I/O error: {exc}", file=sys.stderr)
        return 4
    except (ValueError, csv.Error) as exc:
        print(f"Invalid data: {exc}", file=sys.stderr)
        return 3

    print("Validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Trong ví dụ:

- **0**: dữ liệu hợp lệ theo quy tắc đã nêu.
- **3**: nội dung CSV không thỏa cấu trúc hoặc quy tắc kiểm tra.
- **4**: không đọc/giải mã được tệp hoặc gặp lỗi I/O liên quan.
- **2**: `argparse` thông thường dùng cho lỗi cách gọi lệnh, chẳng hạn thiếu tham số bắt buộc.

Bảng này là hợp đồng minh họa của **riêng chương trình**. Với sản phẩm thực, có thể cần kiểm tra mã `sku` trùng, giới hạn số dòng, miền số lượng và định dạng dữ liệu khác. Không nên coi một ví dụ nhỏ đã chứng minh đủ tính đúng của quy trình hàng tồn kho.

### 5.1. Vì sao cần in lỗi ra stderr?

Dữ liệu đầu ra bình thường của một CLI có thể được chương trình khác đọc từ stdout. Thông báo lỗi nên được gửi qua stderr để không trộn vào dữ liệu có cấu trúc. Khi lỗi, script vẫn cần trả exit code khác 0 để hệ thống tự động hóa không phải đoán dựa trên chữ “ERROR” trong văn bản.

Ví dụ có thể kiểm tra thủ công:

```bash
python3 check_inventory.py valid.csv
printf 'exit=%s\n' "$?"

python3 check_inventory.py invalid.csv
printf 'exit=%s\n' "$?"

python3 check_inventory.py missing.csv
printf 'exit=%s\n' "$?"
```

Dự kiến nếu dữ liệu/tham số đúng như các tên tệp minh họa: tệp hợp lệ trả 0, nội dung CSV sai trả 3, và tệp không tồn tại trả 4. Đó là **kỳ vọng để kiểm thử**; chưa phải kết quả đã được thực thi trong dự án.

### 5.2. Đừng nuốt lỗi rồi trả mã 0

Một mẫu sai phổ biến:

```python
try:
    build_report()
except Exception as exc:
    print(f"Build failed: {exc}")
# Chương trình có thể kết thúc với status 0 dù báo cáo không hợp lệ.
```

Trong trường hợp lỗi cần chặn pipeline, hãy trả mã thất bại:

```python
try:
    build_report()
except Exception as exc:
    print(f"Build failed: {exc}", file=sys.stderr)
    sys.exit(5)
```

Bắt `Exception` rộng chỉ nên dùng ở **ranh giới chương trình** khi mục tiêu là chuẩn hóa thông báo và mã kết thúc; ở các tầng bên trong, nên bắt nhóm lỗi cụ thể để tránh che lỗi lập trình. Ngoài ra, không nên đưa trace hoặc dữ liệu nhạy cảm vào log công khai khi báo lỗi.

## 6. Gọi và kiểm tra tiến trình con trong Python

Python có mô-đun `subprocess` để khởi chạy công cụ khác và nhận trạng thái kết thúc. Cách gọi phổ biến là `subprocess.run()`, truyền danh sách tham số thay vì tự ghép một chuỗi shell:

```python
import subprocess
import sys

command = [
    sys.executable,
    "check_inventory.py",
    "inventory.csv",
]

result = subprocess.run(
    command,
    capture_output=True,
    text=True,
    timeout=30,
    check=False,
)

print("returncode:", result.returncode)

if result.returncode != 0:
    print(result.stderr, file=sys.stderr)
    sys.exit(result.returncode)

print(result.stdout)
```

`CompletedProcess.returncode` phản ánh trạng thái kết thúc mà Python thu nhận. Khi `check=True`, `subprocess.run` ném `CalledProcessError` nếu chương trình kết thúc với mã khác 0; dùng `check=False` như ví dụ khi muốn tự phân loại và xử lý trạng thái.

Các tình huống khác cần xử lý **ngoài** việc đọc return code:

| Tình huống | Cơ chế Python thường gặp | Cách xử lý |
| --- | --- | --- |
| Lệnh chạy xong và trả 0 | `returncode == 0` | Tiếp tục nếu kết quả nội dung hợp lệ |
| Lệnh chạy xong và trả khác 0 | `returncode != 0` hoặc `CalledProcessError` với `check=True` | Ghi lỗi, dừng hoặc phân loại retry |
| Không thể khởi chạy chương trình | `OSError`, thường là `FileNotFoundError` | Kiểm tra đường dẫn, quyền và môi trường |
| Chạy quá thời hạn cho phép | `subprocess.TimeoutExpired` | Báo timeout và xử lý dọn dẹp/tiến trình con liên quan |
| Bộ điều phối bị ngắt | Ngoại lệ/tín hiệu tùy nền tảng | Không công bố công việc chưa hoàn tất là thành công |

Ví dụ phòng trường hợp không chạy được hoặc timeout:

```python
try:
    result = subprocess.run(
        [sys.executable, "check_inventory.py", "inventory.csv"],
        timeout=30,
        check=True,
    )
except subprocess.TimeoutExpired:
    print("Validation timed out", file=sys.stderr)
    sys.exit(5)
except subprocess.CalledProcessError as exc:
    print(f"Validation returned {exc.returncode}", file=sys.stderr)
    sys.exit(exc.returncode)
except OSError as exc:
    print(f"Cannot start validator: {exc}", file=sys.stderr)
    sys.exit(4)
```

Ở đây `5` và `4` là mã lỗi **do bộ điều phối lựa chọn**. Việc dùng cùng giá trị với chương trình con cần được quy định rõ để không nhầm nguồn lỗi. Trên nền tảng POSIX, một `returncode` âm có thể thể hiện tiến trình bị kết thúc bởi tín hiệu; quy ước khi đưa ra ngoài làm exit code của bộ điều phối cần được thiết kế, không nên truyền mù quáng trong mọi trường hợp.

**Lưu ý an toàn và đúng đắn:** với tham số nhận từ người dùng, dùng danh sách đối số và `shell=False` (mặc định) giúp tránh lỗi shell interpretation không cần thiết. Nếu thật sự cần shell syntax, phải hiểu quoting, escaping, redirect và pipeline của shell đích.

## 7. Đặc tính cần có của một thao tác tự động hóa

Một workflow chỉ có thể chạy lại nhiều lần một cách đáng tin khi trạng thái và tác dụng phụ được kiểm soát.

### 7.1. Idempotency: chạy lặp có tạo kết quả sai không?

Một thao tác **idempotent** nghĩa là thực hiện nhiều lần với cùng điều kiện cho cùng hiệu ứng cuối theo hợp đồng. Ví dụ, ghi đè một tệp báo cáo bằng nội dung tính từ cùng dữ liệu có thể idempotent nếu thao tác ghi là an toàn và kết quả xác định. Trong khi đó, “cộng thêm 1 vào bộ đếm” hoặc “tạo một đơn hàng mới” không idempotent theo mặc định.

| Công việc | Chạy lại có thể gây gì? | Cách thiết kế |
| --- | --- | --- |
| Kiểm tra định dạng CSV | Không làm đổi dữ liệu | Đặt làm bước đọc thuần túy |
| Sinh lại báo cáo từ input cố định | Có thể ghi đè kết quả cũ | Đầu ra xác định, ghi an toàn, kiểm tra phiên bản |
| Sao chép dữ liệu | Có thể tạo bản sao trùng | Tên đích/khóa định danh ổn định |
| Gửi email | Có thể gửi lặp | Lưu trạng thái gửi, định danh sự kiện |
| Tạo giao dịch | Có thể tạo trùng | Idempotency key hoặc cơ chế xử lý trùng theo nghiệp vụ |

**Không nên tự động retry thao tác có tác dụng phụ** chỉ vì lệnh trả khác 0. Ví dụ lệnh tạo đơn có thể đã lưu đơn thành công nhưng mất phản hồi ở cuối; gửi lại có thể tạo đơn thứ hai. Cần xác định trạng thái cuối và dùng cơ chế idempotency phù hợp.

### 7.2. Atomicity và đầu ra dang dở

Một script có thể đang ghi `report.json` rồi bị ngắt, khiến tệp chỉ chứa một phần dữ liệu. Nếu bước sau chỉ kiểm tra “tệp có tồn tại”, nó có thể nhận nhầm sản phẩm lỗi.

Một cách thiết kế là:

1. Sinh dữ liệu vào **tệp tạm** trong cùng thư mục/vùng lưu trữ phù hợp.
2. Kiểm tra tính hợp lệ của tệp tạm, ví dụ có thể parse JSON và đủ trường mong đợi.
3. Thay thế tệp đích sau khi kiểm tra đạt, dùng thao tác phù hợp để tránh công bố tệp đang viết.
4. Dọn tệp tạm khi thất bại; nếu cần khả năng chịu mất điện, xem xét thêm flush, fsync và hợp đồng lưu trữ.

Đổi tên tệp trong cùng hệ thống tệp có thể cung cấp tính nguyên tử về khả năng nhìn thấy trong những điều kiện nhất định, nhưng không tự bảo đảm độ bền dữ liệu trước sự cố điện hoặc hành vi giống nhau ở mọi hệ thống tệp và nền tảng.

### 7.3. Điều kiện trước và sau

**Precondition:** file tồn tại, dữ liệu nằm trong miền cho phép, thư mục đích có quyền ghi, phiên bản công cụ đúng.

**Postcondition:** output tồn tại, có cấu trúc đúng, tham chiếu đúng phiên bản input, và khi có lỗi thì không công bố output mới là hợp lệ.

Một exit code 0 có giá trị hơn khi nó đại diện cho **postcondition đã được kiểm chứng**, thay vì chỉ cho biết chương trình chạy đến dòng cuối.

### 7.4. Không phụ thuộc thư mục hiện tại một cách mơ hồ

Script chạy ổn trong terminal nhưng lỗi ở cron hoặc CI thường do đường dẫn tương đối, biến môi trường, quyền tài khoản hoặc interpreter khác nhau.

Để dễ tái hiện, nên xác định rõ:

- Thư mục làm việc (working directory).
- Phiên bản runtime và dependencies.
- Biến môi trường bắt buộc, mặc định và nguồn cấu hình.
- Quyền truy cập đầu vào/đầu ra.
- Các file được phép tạo hoặc thay thế.
- Mã thoát và thông điệp lỗi của mỗi bước.

Không lưu mật khẩu, token hoặc khóa truy cập trực tiếp trong script hay log.

## 8. Timeout, retry và phân loại lỗi

Không phải mọi lỗi đều nên thử lại. Việc thử lại chỉ có ích khi lỗi có khả năng tạm thời và hành động có thể lặp an toàn.

| Tình huống | Có nên retry ngay? | Lý do |
| --- | --- | --- |
| Sai cú pháp lệnh, thiếu tham số | Không | Cần sửa cấu hình/lệnh |
| CSV có số lượng âm | Không | Cần sửa dữ liệu |
| Tệp không tồn tại | Thường không, trừ khi đang chờ nguồn tạo tệp | Retry mù quáng ít có ích |
| API trả lỗi quá tải tạm thời | Có thể, nếu hợp đồng cho phép | Cần backoff, giới hạn và deadline |
| Mạng gián đoạn ngắn | Có thể, với thao tác lặp an toàn | Phải xét trạng thái tác dụng phụ |
| Bị từ chối quyền truy cập | Thường không | Cần sửa quyền hoặc danh tính |
| Công việc đã vượt deadline | Không tiếp tục mặc định | Kết quả có thể không còn hữu ích |

Một retry policy thường cần **số lần tối đa**, **ngân sách thời gian**, **backoff**, **jitter**, và **điều kiện dừng**. Cần phân biệt lỗi do bên gọi (khó cải thiện khi thử lại) và lỗi thoáng qua ở phụ thuộc.

Ví dụ mã giả:

```text
for attempt in 1..max_attempts:
    result = run()
    if result.success:
        return success
    if not retryable(result) or deadline_expired():
        return failure
    wait(backoff_with_jitter(attempt))
return failure
```

Một lỗi có thông báo “timeout” chưa chứng minh thao tác chưa xảy ra. Trước khi tự động retry, phải xem liệu tiến trình con hoặc dịch vụ từ xa đã thực hiện tác dụng phụ nào chưa.

## 9. Logging, thông báo và quan sát kết quả

Log giúp con người hiểu một lần chạy thất bại ở đâu; exit code giúp máy quyết định bước tiếp theo. Quy trình tốt cần **cả hai**.

Một bản ghi tối thiểu có thể chứa:

```text
run_id=2026-11-29-001
step=validate_inventory
input=inventory.csv
status=FAILED
exit_code=3
duration_ms=82
reason="Line 15: quantity must be non-negative integer"
```

Đây là log minh họa, không phải kết quả chạy thực tế. Nếu xử lý dữ liệu nhạy cảm, không được đưa nội dung dòng dữ liệu, mã xác thực hoặc secret vào log không có kiểm soát truy cập.

Để theo dõi ổn định, thường cần:

- **Thời điểm bắt đầu/kết thúc** và thời lượng mỗi bước.
- **Mã thoát và tên bước** để phân biệt lỗi nguồn.
- **ID của lần chạy** giúp kết nối các log liên quan.
- **Số lượng đầu vào/đầu ra** và số bản ghi lỗi nếu phù hợp.
- **Kết quả xác nhận đầu ra**, không chỉ thông báo “đã chạy”.
- **Số lần retry, timeout**, và trạng thái công việc sau khi ngắt.
- **Thông tin phiên bản** của script/công cụ và cấu hình có ảnh hưởng.

Một cách thường gặp trong shell là dùng `tee` để vừa hiển thị vừa ghi stdout vào log, nhưng phải đảm bảo giữ đúng trạng thái thất bại của chương trình chính. Trong CI, tệp log và báo cáo kiểm thử có thể được lưu làm artifact; tuy nhiên điều đó không thay thế quy tắc fail build khi bước bắt buộc không đạt.

### 9.1. Đường thành công và đường thất bại cùng cần kiểm chứng

Một script chỉ in “done” khi thành công là chưa đủ. Hãy cố ý tạo tình huống:

- Thiếu tham số hoặc đường dẫn không tồn tại.
- Tệp CSV thiếu cột hoặc dữ liệu sai.
- Không có quyền ghi thư mục đích.
- Tiến trình con thoát với mã khác 0.
- Tác vụ chạy quá thời gian giới hạn.
- Bước sinh báo cáo viết tệp một phần rồi bị ngắt.

Với mỗi tình huống, cần xác nhận bộ điều phối dừng đúng bước, không đánh dấu pipeline thành công và không để lại đầu ra giả hợp lệ.

## 10. CI, lịch chạy và môi trường thực thi

Tự động hóa có thể bắt đầu từ lệnh chạy trong terminal, sau đó được đưa vào **CI**, tác vụ định kỳ hoặc job nền.

| Nơi chạy | Ví dụ mục đích | Điểm cần kiểm tra |
| --- | --- | --- |
| Terminal của lập trình viên | Kiểm tra dữ liệu trước khi commit | Shell, working directory, thư viện |
| CI pipeline | Test/lint/build tự động trên thay đổi mã | Exit code, artifact, môi trường cách ly |
| Cron trên Unix | Xử lý báo cáo định kỳ | PATH, lịch, timezone, tài khoản, log |
| Windows Task Scheduler | Chạy tác vụ theo lịch | Interpreter, quyền, đường dẫn, “last run result” |
| Job runner/worker | Xử lý công việc hàng đợi | Retry, idempotency, timeout, độ bền dữ liệu |
| Container | Đóng gói công cụ trong môi trường nhất quán | Entrypoint, truyền signal, exit code của tiến trình chính |

### 10.1. Một ví dụ CI mang tính khái niệm

```yaml
steps:
  - name: Validate inventory
    run: python check_inventory.py inventory.csv
  - name: Run tests
    run: python -m unittest discover -s tests
  - name: Build report
    run: python build_report.py inventory.csv report.json
```

Đây là **định dạng YAML minh họa**, không phải cấu hình có thể dùng nguyên vẹn cho mọi nền tảng CI. Runner thường đánh dấu bước thất bại khi lệnh kết thúc với mã khác 0 theo quy tắc của nền tảng. Cần kiểm tra cách CI xử lý shell wrapper, pipeline và tùy chọn “continue on error”; nếu vô tình bật chế độ bỏ qua lỗi, bước sau vẫn chạy dù bước trước hỏng.

### 10.2. Cron và Task Scheduler không tự hiểu nghiệp vụ

Một lịch chạy có thể báo “đã thực thi” dù báo cáo sinh ra sai, nếu script trả 0 khi gặp lỗi. Để xử lý:

1. Script phải phát tín hiệu thất bại qua exit code.
2. Công cụ điều phối cần lưu lại trạng thái và log.
3. Với công việc quan trọng, thêm kiểm tra postcondition, cảnh báo khi thất bại và cơ chế chạy lại an toàn.
4. Xác định cách xử lý nếu lần chạy trước chưa xong mà lịch mới đã đến: từ chối, nối hàng hoặc cho phép song song có giới hạn.

Tự động hóa theo lịch cần xem xét múi giờ và các thay đổi thời gian, nhưng không nên tính lịch bằng cách giả định mọi ngày luôn dài đúng 24 giờ ở mọi múi giờ. Dùng thư viện/lịch hệ thống phù hợp.

## 11. Lỗi phổ biến khi tự động hóa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không kiểm tra exit code | Tiếp tục sau khi dữ liệu hoặc build lỗi | Dừng ở bước bắt buộc khi trạng thái khác 0 |
| Ghi log lỗi nhưng kết thúc với 0 | CI/cron báo thành công sai | Trả mã thất bại tương ứng |
| Kiểm tra `$?` quá muộn | Đọc trạng thái lệnh khác | Lưu ngay sau lệnh hoặc dùng `if command` |
| Chỉ kiểm tra lệnh cuối của pipeline | Lỗi phía trước bị che | Dùng `pipefail` trong Bash và kiểm tra pipeline |
| Dùng `$LASTEXITCODE` cho mọi cmdlet PowerShell | Đọc trạng thái cũ không liên quan | Dùng `try/catch`, `-ErrorAction Stop` cho cmdlet |
| Giả định mọi nonzero đều retry được | Lặp vô hạn lỗi dữ liệu/cú pháp | Phân loại lỗi theo hợp đồng |
| Kiểm tra sự tồn tại tệp là đủ | Dùng output bị ghi dở/sai nội dung | Kiểm tra postcondition và công bố đầu ra an toàn |
| Ghép lệnh bằng chuỗi từ input | Sai quoting, nguy cơ chèn lệnh | Truyền argument list và kiểm soát shell |
| Chạy lại bước có tác dụng phụ mà không kiểm tra | Tạo giao dịch hoặc email trùng | Idempotency key, trạng thái và quy tắc retry |
| Không ghi rõ thư mục chạy | Hoạt động ở máy A nhưng lỗi trong CI | Cố định/kiểm tra working directory |
| Giấu stderr hoặc xóa log cần thiết | Khó điều tra vì mất bằng chứng | Ghi log có cấu trúc, bảo vệ dữ liệu |
| Xem exit code 0 là đủ chứng minh đúng | Chấp nhận dữ liệu nghiệp vụ sai | Kết hợp kiểm thử và kiểm tra đầu ra |

## 12. Bài tập thực hành

### Bài tập A — Đọc mã thoát và xác định điểm dừng

Giả sử pipeline có bốn bước: kiểm tra dữ liệu, kiểm thử, sinh báo cáo, tải báo cáo. Trong một lần chạy, mã thoát lần lượt dự kiến là `0`, `1`, chưa chạy, chưa chạy.

1. Bước nào thất bại?
2. Những bước nào không được chạy tiếp?
3. Điều gì xảy ra nếu script chỉ ghi “test failed” nhưng lại thoát với mã 0?
4. Hãy viết câu điều kiện Bash hoặc PowerShell chặn bước sinh báo cáo sau khi kiểm thử thất bại.

### Bài tập B — Phân biệt stdout, stderr và exit code

Một lệnh in ra 50 dòng kết quả, ghi “connection interrupted” vào stderr và trả mã 4. Hãy giải thích vì sao không được xem 50 dòng đã in là bằng chứng hoàn thành. Nếu cần phục hồi, phải xác định thêm điều gì về tính đầy đủ và tác dụng phụ của công việc?

### Bài tập C — Tạo dữ liệu thử cho `check_inventory.py`

Viết ba tệp CSV nhỏ:

```csv
sku,quantity
A,10
B,0
```

Tạo thêm một phiên bản thiếu cột `quantity`, một phiên bản có `quantity` bằng `-1`. Dự đoán exit code và stderr của từng trường hợp theo hợp đồng ví dụ. Giải thích vì sao giá trị `-1` không được chấp nhận dù phép chuyển `int("-1")` có thể thực hiện được.

### Bài tập D — Chặn lỗi pipeline bị che

Một script Bash gọi:

```bash
python3 build_report.py data.csv report.json | tee report.log
```

Giả sử lệnh `python3` thất bại nhưng `tee` thành công. Hãy giải thích vì sao pipeline có thể báo thành công khi chưa bật `pipefail`, và viết cách kiểm tra phù hợp. Nếu `tee` cũng thất bại, vì sao cần xem log và trạng thái từng thành phần?

### Bài tập E — Retry có an toàn không?

Một script gọi API “tạo hóa đơn” và bị timeout. Người dùng chạy lại script, kết quả xuất hiện hai hóa đơn có cùng nội dung.

1. Tại sao timeout không chứng minh thao tác chưa hoàn tất?
2. Exit code khác 0 có đủ để quyết định retry không?
3. Thiết kế cơ chế định danh yêu cầu, kiểm tra trạng thái và retry phù hợp.
4. Bổ sung một kiểm thử bảo đảm cùng một ý định nghiệp vụ không tạo hai hóa đơn.

### Bài tập F — Tạo hợp đồng cho một CLI

Thiết kế một lệnh giả định `verify_scores` kiểm tra tệp điểm học viên. Nêu đầu vào, đầu ra, mã 0, lỗi sai cú pháp, lỗi dữ liệu và lỗi đọc tệp. Mô tả cách một script điều phối dừng quy trình nếu tệp điểm có giá trị ngoài miền cho phép.

### Bài tập G — Kiểm chứng workflow kết thúc đúng

Lập bảng ít nhất sáu tình huống: thành công, thiếu input, dữ liệu sai, tiến trình con không chạy được, timeout và lỗi khi ghi output. Với mỗi tình huống, nêu:

- Điều kiện kích hoạt.
- Exit code mong đợi theo hợp đồng tự thiết kế.
- Thông báo hoặc log cần có.
- Bước nào được phép tiếp tục.
- Trạng thái các tệp đầu ra sau khi dừng.

**Tiêu chí tự đánh giá:** Có thể xác định mã thoát của từng bước; không nhầm thông báo log với kết quả; biết xử lý Bash, PowerShell và Python phù hợp; thiết kế được bước an toàn khi chạy lại và viết kiểm thử chứng minh rằng pipeline không công bố sản phẩm khi một công đoạn bắt buộc thất bại.

## 13. Checklist trước khi đưa script vào tự động hóa

1. **Mục tiêu:** Công việc nào cần lặp lại, khi nào chạy và thế nào là thành công?
2. **Đầu vào:** Tham số, đường dẫn, phiên bản công cụ và cấu hình đã rõ?
3. **Phụ thuộc:** Thứ tự các bước và điều kiện bắt đầu đã được diễn đạt?
4. **Exit code:** Các lỗi bắt buộc dừng có trả khác 0 và có ý nghĩa được tài liệu hóa?
5. **Shell:** Đã ghi rõ Bash/PowerShell và cách xử lý pipeline, quoting, lỗi?
6. **Dữ liệu:** Có kiểm tra cấu trúc, miền giá trị và quyền cần thiết?
7. **Đầu ra:** Có kiểm tra nội dung, xử lý tệp tạm và đầu ra dang dở?
8. **Retry:** Có phân biệt lỗi tạm thời, deadline và tính idempotent?
9. **Bảo mật:** Không đưa bí mật vào mã, lệnh hoặc log; không chèn dữ liệu vào shell tùy tiện?
10. **Quan sát:** Log có bước, trạng thái, mã thoát, thời gian, ID lần chạy?
11. **Kiểm thử:** Đã thử cả đường thành công, dữ liệu sai, thiếu quyền và tiến trình thất bại?
12. **Vận hành:** Đã kiểm tra working directory, tài khoản, lịch chạy và cách xử lý chạy trùng?

## 14. Ghi nhớ

**Tự động hóa đáng tin cậy** không chỉ giúp giảm số thao tác tay mà còn biến một chuỗi lệnh thành quy trình có thể kiểm chứng. Mỗi công đoạn cần hợp đồng đầu vào–đầu ra, điều kiện thành công, cách báo lỗi và quy tắc xử lý khi chạy lại. **Exit code** là tín hiệu quan trọng để các công cụ nối các bước với nhau: thông thường `0` nghĩa là đạt và khác `0` nghĩa là cần xử lý theo quy ước của chương trình.

Hãy kiểm tra mã thoát ngay sau lệnh, hiểu khác biệt giữa Bash và PowerShell, truyền lỗi của tiến trình con rõ ràng, và kết hợp exit code với kiểm tra nội dung kết quả. Khi thêm log, timeout, idempotency và kiểm thử đường thất bại, một thao tác lặp lại đơn giản có thể trở thành nền tảng cho pipeline kiểm thử, xây dựng phần mềm, xử lý dữ liệu và vận hành hệ thống.
