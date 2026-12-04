# Thiết kế tập đối số có khoảng trắng hoặc chuỗi rỗng

## 1. Bài toán: một dấu cách có thể làm thay đổi số đối số

Giả sử một chương trình nhận thông tin của một báo cáo:

```text
--name     "Ada Lovelace"
--note     ""
--output   "reports/Quarter 1/final report.csv"
--label    "finance & operations"
```

Người gọi muốn truyền:

- Tên báo cáo là **một giá trị có dấu cách**.
- Ghi chú là **một đối số có mặt nhưng giá trị rỗng**.
- Đường dẫn output là **một đối số duy nhất**, dù chứa nhiều khoảng trắng.
- Nhãn có dấu `&` là **dữ liệu**, không phải cú pháp nối lệnh.

Nếu người viết script ghép tất cả thành một chuỗi command, shell hoặc parser của chương trình đích có thể tách sai ranh giới. Một trường hợp thường gặp là:

```sh
# KHÔNG NÊN: biến thành một command string.
# command="report-tool --name $name --note $note --output $output"
# sh -c "$command"
```

Vấn đề cốt lõi không phải “có bao nhiêu dấu quote”, mà là **chương trình đích thực sự nhận được bao nhiêu đối số và nội dung từng đối số là gì**.

Bài học thuộc chương **Thực hành** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module giúp làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, tiến trình, PATH và khác biệt giữa Bash với PowerShell. Trong bài này, ta thực hành thiết kế, truyền và kiểm chứng **argument vector** có khoảng trắng, chuỗi rỗng và ký tự đặc biệt.

### 1.1. Mục tiêu thực hành

Sau bài học, bạn có thể:

- Biểu diễn một lời gọi chương trình dưới dạng **executable + danh sách đối số**.
- Phân biệt **chuỗi command** với **các phần tử argv**.
- Tạo một đối số chứa khoảng trắng, tab, newline hoặc Unicode mà không làm tăng số phần tử.
- Truyền **chuỗi rỗng như một đối số thật**, không làm nó biến mất.
- Hiểu quote của shell được bỏ đi khi parse, còn ký tự quote có thể vẫn là dữ liệu nếu được truyền qua API process.
- Dùng Bash array và POSIX `"$@"` để giữ nguyên ranh giới đối số.
- Dùng PowerShell array/splatting, .NET `ProcessStartInfo.ArgumentList` và nhận biết khác biệt Windows native argument parsing.
- Dùng Python `subprocess`, Node.js `spawn`, Go `exec.Command` và Java `ProcessBuilder`.
- Viết một chương trình ghi lại argv để xác minh **số lượng, thứ tự, độ dài và nội dung** từng đối số.
- Phân biệt lỗi quoting với lỗi option injection, CLI parser, encoding và giới hạn của hệ điều hành.

### 1.2. Sản phẩm thực hành

Cuối bài, bạn sẽ có một bộ test nhỏ:

```text
argv-lab/
  argv_dump.py       # chương trình quan sát argv
  test_cases.py      # tập test có whitespace/empty
  run-bash.sh        # lời gọi từ Bash
  run-powershell.ps1 # lời gọi từ PowerShell
```

Tên file chỉ minh họa cấu trúc. Bạn có thể tạo các file này trong một thư mục bài tập riêng; không ghi vào thư mục dự án hoặc dữ liệu production khi chưa chủ động chọn nơi lưu.

## 2. Hiểu đúng argument vector

### 2.1. Một process nhận executable và nhiều arguments

Trên hệ Unix/POSIX, process thường được khởi chạy với một danh sách đối số. Phần tử đầu tiên thường là tên/path được dùng làm `argv[0]`; các phần tử tiếp theo là dữ liệu mà chương trình nhận.

Ví dụ về **vector mong muốn**:

```text
argv[0] = "report-tool"
argv[1] = "--name"
argv[2] = "Ada Lovelace"
argv[3] = "--note"
argv[4] = ""
argv[5] = "--output"
argv[6] = "reports/Quarter 1/final report.csv"
argv[7] = "--label"
argv[8] = "finance & operations"
```

Ở đây có **9 phần tử**. Chuỗi rỗng tại `argv[4]` vẫn là một phần tử; nó không phải “không có argument”.

### 2.2. Chuỗi command không phải vector đối số

Một chuỗi:

```text
report-tool --name Ada Lovelace --note  --output reports/Quarter 1/final report.csv
```

không chứa thông tin đủ rõ để biết:

- `Ada` và `Lovelace` là một hay hai đối số?
- `--note` có đối số rỗng hay không có đối số?
- `Quarter`, `1/final` và `report.csv` thuộc cùng một path hay nhiều token?

Nếu đưa chuỗi ấy cho shell, shell áp dụng **quy tắc ngôn ngữ của nó** để phân tích. Nếu đưa qua API process dạng list, caller đã giữ ranh giới từng đối số.

### 2.3. Quote là cú pháp của shell, không mặc định là ký tự trong argv

Trong POSIX shell:

```sh
tool "Ada Lovelace" ""
```

Shell bỏ dấu double quote dùng để nhóm token. Chương trình nhận:

```text
argv[1] = "Ada Lovelace"
argv[2] = ""
```

Ngược lại, nếu một process API được gọi với giá trị chuỗi chứa hai ký tự `"`, chúng có thể là **nội dung thật của argument**. Không tự thêm quote kiểu shell vào giá trị đã truyền bằng list.

### 2.4. Dấu cách nằm ở đâu?

Ba giá trị sau khác nhau:

```text
"Ada Lovelace"   # một giá trị, có một dấu cách ở giữa
" Ada"           # một giá trị, có dấu cách đầu
"Ada "           # một giá trị, có dấu cách cuối
```

Đừng trim dữ liệu trước khi truyền trừ khi **hợp đồng nghiệp vụ** yêu cầu. Trimming có thể làm thay đổi tên file, nội dung người dùng hoặc chuỗi có ý nghĩa.

### 2.5. Đối số rỗng khác với đối số vắng mặt

So sánh:

```text
argv = ["--note", ""]
argv = ["--note"]
```

Vector đầu có hai phần tử: option và **một giá trị rỗng**. Vector sau chỉ có một phần tử: option không có value đi kèm. CLI parser có thể xử lý hai trường hợp khác nhau.

Đối số rỗng có thể cần thiết để:

- Biểu thị “xóa ghi chú”.
- Đặt một field có mặt nhưng không có nội dung.
- Chỉ định giá trị rỗng trong test parser.
- Truyền một tham số vị trí bắt buộc nhưng cho phép empty.

Đừng biến empty thành `null`, bỏ phần tử khỏi mảng hoặc không thêm token vào argv nếu contract yêu cầu **một chuỗi rỗng**.

### 2.6. Một số giới hạn chung

- **NUL byte** không thể nằm trong một đối số process theo mô hình argv Unix; nhiều API từ chối giá trị chứa NUL.
- Newline và tab có thể là dữ liệu hợp lệ trong một argument trên Unix, nhưng dễ làm hỏng log dạng dòng.
- Windows truyền command line qua một chuỗi UTF-16; chương trình đích tự phân tích chuỗi ấy theo quy tắc riêng. Không phải mọi parser native đều diễn giải giống nhau.
- Hệ điều hành có giới hạn tổng kích thước command line/arguments; truyền dữ liệu lớn nên dùng stdin, file hoặc protocol riêng.
- Đúng ranh giới argv **không tự bảo vệ** khỏi option injection, path traversal hoặc parser con của chương trình đích.

## 3. Chuẩn bị bộ dữ liệu test có chủ đích

### 3.1. Bảng các giá trị cần thử

| Nhãn test | Giá trị dữ liệu | Điều muốn kiểm tra |
| --- | --- | --- |
| SIMPLE | `report` | Đối số thông thường |
| SPACE | `Ada Lovelace` | Khoảng trắng ở giữa |
| EMPTY | Chuỗi rỗng `""` | Giữ một phần tử có độ dài 0 |
| LEADING | ` Ada` | Khoảng trắng đầu |
| TRAILING | `Ada ` | Khoảng trắng cuối |
| MULTI_SPACE | `A  B` | Hai khoảng trắng liên tiếp |
| TAB | `A<TAB>B` | Tab bên trong một argument |
| NEWLINE | `A<LF>B` | Newline bên trong một argument |
| QUOTE | `say "hello"` | Dấu quote là dữ liệu |
| APOSTROPHE | `owner's report` | Dấu apostrophe |
| SHELL_META | `A & B; C` | Ký tự có nghĩa với shell |
| DOLLAR | `$(demo) $HOME` | Dấu dollar và ngoặc |
| BACKSLASH | `folder\name` | Backslash trong dữ liệu |
| UNICODE | `Báo cáo quý I` | Unicode/tiếng Việt |
| DASH | `-draft` | Giá trị bắt đầu bằng dấu gạch |

Ký hiệu `<TAB>` và `<LF>` trong bảng là **ký hiệu mô tả**, không phải chuỗi literal gồm các dấu nhỏ hơn/lớn hơn.

### 3.2. Vector mục tiêu cho bài thực hành

Ta dùng vector sau trong các ví dụ:

```text
[
  "--name", "Ada Lovelace",
  "--note", "",
  "--output", "reports/Quarter 1/final report.csv",
  "--label", "finance & operations",
  "--literal", "$(demo); $HOME",
  "--unicode", "Báo cáo quý I"
]
```

Có **12 đối số sau tên executable**. Một test recorder tốt phải xác nhận đúng 12 phần tử, đúng thứ tự và đúng nội dung từng phần tử, bao gồm phần tử rỗng ở vị trí số 3 nếu đánh số từ 0 cho vector không gồm argv[0].

### 3.3. Không tạo test bằng cách copy/paste mù quáng

Khi viết test, hãy tự xác định:

1. Shell nào đang đọc câu lệnh?
2. Dấu quote nào là cú pháp shell và dấu quote nào là dữ liệu?
3. Có shell thứ hai hoặc `eval`/`sh -c`/`Invoke-Expression` ở tầng sau không?
4. Có bao nhiêu phần tử arguments thực tế được truyền?
5. Chương trình đích có parser option hoặc parser con nào?

Nếu chưa biết câu trả lời, dùng **argument recorder** ở phần tiếp theo thay vì đoán dựa trên cách command line trông có vẻ đúng.

## 4. Tạo argument recorder để nhìn thấy ranh giới thật

Đừng dùng cách “nhìn command line có vẻ đúng” làm bằng chứng. Ta cần một chương trình nhỏ in **cấu trúc từng argument**.

### 4.1. Tạo file `argv_dump.py`

```python
import json
import sys

arguments = sys.argv[1:]
report = {
    "argc": len(arguments),
    "arguments": [
        {
            "index": index,
            "repr": repr(value),
            "length": len(value),
            "value": value,
        }
        for index, value in enumerate(arguments)
    ],
}

print(json.dumps(report, ensure_ascii=False, indent=2))
```

Chương trình bỏ `sys.argv[0]` vì đó là tên/path của script recorder. Các phần tử được đánh số lại từ 0 để thuận tiện so sánh với **vector arguments mà caller định truyền**.

Ví dụ:

```sh
python3 argv_dump.py --name "Ada Lovelace" --note ""
```

phần output chính có ý nghĩa:

```json
{
  "argc": 4,
  "arguments": [
    {"index": 0, "repr": "'--name'", "length": 6, "value": "--name"},
    {"index": 1, "repr": "'Ada Lovelace'", "length": 12, "value": "Ada Lovelace"},
    {"index": 2, "repr": "'--note'", "length": 6, "value": "--note"},
    {"index": 3, "repr": "''", "length": 0, "value": ""}
  ]
}
```

Điểm cần kiểm tra: `argc` bằng 4, argument cuối có `length = 0` và `repr = "''"`. Đây là **một đối số rỗng có thật**.

### 4.2. Vì sao cần cả index, repr và length?

- **Index** xác nhận thứ tự và vị trí.
- **Repr** làm khoảng trắng đầu/cuối, newline và chuỗi rỗng dễ nhận ra.
- **Length** phân biệt chuỗi rỗng với một chuỗi chỉ gồm dấu cách.
- **Value** giúp đối chiếu dữ liệu Unicode/đường dẫn khi test dùng dữ liệu giả.

Không dùng recorder này để in credentials hoặc dữ liệu người dùng nhạy cảm trong production. Đây là **công cụ thực hành với dữ liệu demo**.

### 4.3. Kiểm tra vector mong muốn trong Python

```python
expected = [
    "--name",
    "Ada Lovelace",
    "--note",
    "",
    "--output",
    "reports/Quarter 1/final report.csv",
    "--label",
    "finance & operations",
    "--literal",
    "$(demo); $HOME",
    "--unicode",
    "Báo cáo quý I",
]

assert len(expected) == 12
assert expected[3] == ""
assert expected[1] == "Ada Lovelace"
assert expected[5] == "reports/Quarter 1/final report.csv"
```

Đây là **dữ liệu chuẩn** để so sánh. Không tự thêm quote vào các string như `"Ada Lovelace"`: phần tử vector chỉ chứa nội dung `Ada Lovelace`, không chứa dấu quote dùng khi viết source.

### 4.4. Một test recorder tốt không tự sửa input

Recorder chỉ quan sát `sys.argv`. Nó không nên:

- Trim whitespace.
- Bỏ phần tử rỗng.
- Split một argument theo dấu cách.
- Decode/encode lại một lần không cần thiết.
- Chuẩn hóa path trước khi ghi nhận.
- Parse option rồi chỉ lưu phần đã parse.

Nếu recorder tự chuẩn hóa, bạn sẽ không còn biết **caller đã truyền gì ban đầu**.

## 5. Thực hành với POSIX shell

### 5.1. Quote một giá trị có khoảng trắng

```sh
name='Ada Lovelace'
python3 argv_dump.py --name "$name"
```

Trong source shell, dấu double quote bảo vệ expansion khỏi word splitting và pathname expansion. Chương trình recorder nhận **một argument** `Ada Lovelace`.

### 5.2. Truyền một argument rỗng

```sh
python3 argv_dump.py --note ""
```

`""` là một word có mặt nhưng giá trị zero-length. Chương trình nhận hai arguments: `--note` và chuỗi rỗng.

Ngược lại:

```sh
python3 argv_dump.py --note
```

chỉ truyền một argument `--note`. Đây là hai vector khác nhau.

### 5.3. Dữ liệu có dấu quote, apostrophe hoặc ký tự shell

```sh
python3 argv_dump.py \
    --quote 'say "hello"' \
    --apostrophe "owner's report" \
    --meta 'finance & operations; $(demo)'
```

- Single quote ngoài giữ nguyên các ký tự bên trong, ngoại trừ quy tắc đóng/mở quote của chính POSIX shell.
- Double quote ngoài cho phép một số expansion như `$VAR` và `$(...)`.
- Dấu quote được dùng làm cú pháp **không xuất hiện** trong argument nếu nó chỉ đóng vai trò quote shell.

Ở đây `$(demo)` nằm trong single-quoted text nên không được thực thi bởi shell host. Recorder chỉ nhận literal string.

### 5.4. Biến chứa dấu cách phải được quote tại nơi sử dụng

```sh
output='reports/Quarter 1/final report.csv'

# TỐT:
python3 argv_dump.py --output "$output"

# KHÔNG NÊN:
# python3 argv_dump.py --output $output
```

Không quote biến có thể làm **word splitting** và pathname expansion. Kết quả thường là nhiều arguments thay vì một đường dẫn.

### 5.5. Chuỗi rỗng trong biến vẫn là một argument khi quote

```sh
note=''
python3 argv_dump.py --note "$note"
```

`"$note"` tạo một argument rỗng. Nếu viết `$note` không quote, expansion không tạo word nào khi giá trị rỗng; argument có thể biến mất hoàn toàn.

Đây là một trong những lý do quan trọng nhất phải quote biến trong shell.

### 5.6. Tạo nhiều arguments từ positional parameters

POSIX shell không có array như Bash, nhưng có thể dùng **positional parameters**:

```sh
set --
set -- "$@" --name "Ada Lovelace"
set -- "$@" --note ""
set -- "$@" --output "reports/Quarter 1/final report.csv"

python3 argv_dump.py "$@"
```

`set --` thay danh sách positional parameters của shell hiện tại/subshell. `"$@"` giữ **mỗi positional parameter thành một argument riêng**, bao gồm phần tử rỗng và giá trị có dấu cách.

Không thay bằng `"$*"` hoặc `$@` không quote. Hai cách ấy có thể làm mất ranh giới đối số.

### 5.7. Chuyển tiếp tất cả đối số caller đã truyền

Một wrapper POSIX:

```sh
#!/bin/sh
exec python3 /absolute/path/to/argv_dump.py "$@"
```

Nếu caller gọi:

```sh
/bin/sh ./forward.sh --name "Ada Lovelace" --note ""
```

thì wrapper chuyển nguyên các phần tử nhận được sang recorder. `exec` thay process shell bằng process Python trong ví dụ thông dụng; nó không tạo một chuỗi shell mới.

### 5.8. Tự quan sát từng phần tử trong shell

```sh
show_args() {
    index=0
    for arg do
        length=$(printf '%s' "$arg" | wc -c | tr -d '[:space:]')
        printf 'arg[%s]: bytes=%s value=<%s>\n' \
            "$index" "$length" "$arg"
        index=$((index + 1))
    done
}

show_args --name "Ada Lovelace" --note ""
```

Ví dụ này dùng `wc -c` để đếm **bytes**, không phải Unicode code points. Với newline trong argument, output dạng dòng có thể khó đọc; recorder JSON ở phần 4 phù hợp hơn.

Không dùng hàm hiển thị này cho dữ liệu nhạy cảm. Việc test ranh giới arguments không yêu cầu in credential.

### 5.9. Bẫy command substitution và newline

Command substitution:

```sh
value=$(printf 'A\n\n')
```

thường loại bỏ các newline ở cuối output. Nếu cần truyền **chính xác** chuỗi có newline cuối, command substitution có thể làm thay đổi dữ liệu. Tạo giá trị trong ngôn ngữ có string API rõ hoặc đọc từ file/stream có protocol phù hợp.

Đừng dùng `echo` để tạo dữ liệu test chính xác: cách xử lý `-n`, backslash escapes và newline có thể khác nhau. Dùng `printf` hoặc fixture bytes.

### 5.10. POSIX shell không có array — đừng giả lập array bằng chuỗi

Một lỗi thường gặp:

```sh
# KHÔNG NÊN:
# args="--name Ada Lovelace --note "
# python3 argv_dump.py $args
```

Chuỗi `args` không giữ metadata về ranh giới từng đối số. Nếu cần danh sách, dùng positional parameters `"$@"` hoặc viết phần launcher trong Python/Node/PowerShell có array rõ ràng.

## 6. Bash array: cách thuận tiện để thiết kế argument vector

Bash có indexed arrays, phù hợp để xây một danh sách arguments trước khi gọi executable.

### 6.1. Tạo array có cả whitespace và empty

```bash
#!/usr/bin/env bash

name='Ada Lovelace'
note=''
output='reports/Quarter 1/final report.csv'
label='finance & operations'

args=(
    --name "$name"
    --note "$note"
    --output "$output"
    --label "$label"
)

python3 argv_dump.py "${args[@]}"
```

`"${args[@]}"` mở rộng **mỗi phần tử array thành một argument riêng**. Phần tử rỗng vẫn được giữ; phần tử có dấu cách không bị tách.

### 6.2. Không bỏ quote quanh expansion array

So sánh:

```bash
# ĐÚNG:
python3 argv_dump.py "${args[@]}"

# KHÔNG NÊN:
# python3 argv_dump.py ${args[@]}
```

Expansion không quote có thể làm word splitting và pathname expansion trên từng phần tử. Kết quả có thể tăng số arguments, đổi nội dung hoặc mở rộng wildcard theo file trong CWD.

### 6.3. `"${args[*]}"` khác `"${args[@]}"`

```bash
args=(--name "Ada Lovelace" --note "")

python3 argv_dump.py "${args[@]}"
```

Trong ngữ cảnh double quotes:

- `"${args[@]}"` tạo **một word cho mỗi phần tử**.
- `"${args[*]}"` nối các phần tử thành **một word duy nhất**, phân tách bằng ký tự đầu tiên của `IFS`.

Với mục tiêu gọi executable nhận nhiều arguments, dùng `"${args[@]}"`.

### 6.4. Đếm và kiểm tra phần tử rỗng

```bash
args=(--name "Ada Lovelace" --note "")

printf 'argc=%s\n' "${#args[@]}"
printf 'note_length=%s\n' "${#args[3]}"
```

Kết quả mong đợi:

```text
argc=4
note_length=0
```

Đếm phần tử bằng `${#args[@]}`; lấy độ dài string ở index cụ thể bằng `${#args[3]}`. Đừng suy ra phần tử rỗng không tồn tại chỉ vì khi in nó không có ký tự hiển thị.

### 6.5. Thêm phần tử theo từng bước

```bash
args=()
args+=(--name)
args+=("Ada Lovelace")
args+=(--note)
args+=("")
args+=(--output)
args+=("reports/Quarter 1/final report.csv")

python3 argv_dump.py "${args[@]}"
```

Cú pháp `args+=(value)` nối một phần tử vào array. Khi value là một expansion, quote nó để giữ ranh giới:

```bash
args+=("$user_supplied_value")
```

### 6.6. Forward arguments qua function Bash

```bash
run_recorder() {
    python3 argv_dump.py "$@"
}

run_recorder --name "Ada Lovelace" --note ""
```

Trong function, `"$@"` đại diện positional parameters của function. Cách này giữ nguyên empty và whitespace, miễn caller đã truyền đúng.

### 6.7. Bash array không phải cú pháp POSIX sh

Đoạn:

```bash
args=(--name "Ada Lovelace")
```

không chạy trong mọi `/bin/sh`. Trên một số hệ, `/bin/sh` trỏ tới dash hoặc shell tối giản không có arrays. Nếu script cần chạy POSIX, dùng positional parameters `set -- ...` và `"$@"` như phần 5.

### 6.8. Không tạo một chuỗi rồi `eval` để gọi

```bash
# KHÔNG NÊN:
# command="python3 argv_dump.py ${args[*]}"
# eval "$command"
```

Array đã giữ sẵn ranh giới arguments; chuyển nó thành một command string rồi `eval` vừa mất thông tin cấu trúc, vừa tạo một vòng parse mới. Gọi trực tiếp:

```bash
python3 argv_dump.py "${args[@]}"
```

## 7. Thiết kế test vector hoàn chỉnh trong Bash

### 7.1. Tạo đúng 12 arguments sau recorder

```bash
#!/usr/bin/env bash
set -euo pipefail

args=(
    --name "Ada Lovelace"
    --note ""
    --output "reports/Quarter 1/final report.csv"
    --label "finance & operations"
    --literal '$(demo); $HOME'
    --unicode "Báo cáo quý I"
)

python3 argv_dump.py "${args[@]}"
```

Mỗi option/value là một phần tử riêng. Tổng cộng **12 phần tử** trong array. Giá trị `--note` được theo sau bởi một phần tử rỗng.

### 7.2. Assertion trong Bash

```bash
args=(
    --name "Ada Lovelace"
    --note ""
    --output "reports/Quarter 1/final report.csv"
)

[[ "${#args[@]}" -eq 6 ]]
[[ "${args[1]}" == "Ada Lovelace" ]]
[[ "${args[3]}" == "" ]]
[[ "${#args[3]}" -eq 0 ]]
```

Assertion kiểm tra **số lượng và vị trí**, không chỉ nội dung hiển thị. Nếu một phần tử bị bỏ, index các phần tử sau có thể đổi.

### 7.3. Đừng nhầm array index với option parser

Array có thể được truyền hoàn hảo nhưng chương trình đích vẫn từ chối:

```bash
args=(--note "")
python3 argv_dump.py "${args[@]}"
```

Recorder nhận đúng vector, nhưng CLI thật có thể yêu cầu `--note=value` hoặc không cho phép value rỗng. **Đó là contract của CLI parser**, không còn là lỗi shell splitting.

## 8. PowerShell: array, splatting và native process

PowerShell có array và splatting, nhưng khi gọi **native executable**, cần lưu ý cách phiên bản PowerShell serialize arguments xuống Windows/Linux process.

### 8.1. Tạo array giữ chuỗi rỗng

```powershell
$cliArgs = @(
    '--name'
    'Ada Lovelace'
    '--note'
    ''
    '--output'
    'reports/Quarter 1/final report.csv'
    '--label'
    'finance & operations'
)
```

Mỗi dòng là một phần tử của array. Phần tử thứ tư có giá trị `''`, vẫn có mặt trong array.

### 8.2. Splatting vào executable

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$recorder = (Join-Path $PSScriptRoot 'argv_dump.py')

& $python $recorder @cliArgs
$status = $LASTEXITCODE
Write-Output ("Recorder exit: {0}" -f $status)
```

`@cliArgs` là **splatting**: các phần tử array được truyền như những đối số riêng theo cơ chế gọi của PowerShell. Không nối array thành một chuỗi command.

**Lưu ý phiên bản:** native argument passing đã thay đổi qua các phiên bản PowerShell. PowerShell 7.3 bổ sung cơ chế native argument passing mới và biến preference `$PSNativeCommandArgumentPassing`; Windows PowerShell 5.1 có behavior cũ hơn. Với argument rỗng, dấu quote/backslash và chương trình native cần độ chính xác cao, hãy kiểm tra trên đúng phiên bản và executable mục tiêu.

### 8.3. Kiểm tra phần tử rỗng trong array trước khi gọi

```powershell
$cliArgs = @('--note', '')

if ($cliArgs.Count -ne 2) {
    throw 'Expected two arguments'
}
if ($cliArgs[1].Length -ne 0) {
    throw 'Expected an empty second argument'
}

Write-Output 'PowerShell array check: PASS'
```

Đây là kiểm tra **array của PowerShell**, chưa chứng minh native executable đã nhận đúng. Muốn kiểm tra tầng process, gọi `argv_dump.py` và đọc kết quả recorder.

### 8.4. Dùng `ProcessStartInfo.ArgumentList` để kiểm soát arguments

Với PowerShell 7/.NET hiện đại có `ProcessStartInfo.ArgumentList`:

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$recorder = Join-Path $PSScriptRoot 'argv_dump.py'

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $python
$psi.WorkingDirectory = $PSScriptRoot
$psi.UseShellExecute = $false

$psi.ArgumentList.Add($recorder)
$psi.ArgumentList.Add('--name')
$psi.ArgumentList.Add('Ada Lovelace')
$psi.ArgumentList.Add('--note')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add('--output')
$psi.ArgumentList.Add('reports/Quarter 1/final report.csv')

$child = [System.Diagnostics.Process]::Start($psi)
if ($null -eq $child) {
    throw 'Could not start the recorder'
}
try {
    $child.WaitForExit()
    $status = $child.ExitCode
}
finally {
    $child.Dispose()
}

Write-Output ("Recorder exit: {0}" -f $status)
```

Mỗi lời gọi `ArgumentList.Add` thêm **một phần tử riêng**, kể cả chuỗi rỗng. .NET chịu trách nhiệm serialize command line cho Windows; runtime của chương trình đích sẽ parse theo quy tắc của nó. Test vẫn cần xác minh **argv mà recorder nhìn thấy**.

### 8.5. Vì sao `Start-Process -ArgumentList` cần cẩn trọng?

`Start-Process` hữu ích để khởi chạy process, nhưng `-ArgumentList` thường ghép các phần tử thành một chuỗi command line; người gọi phải tự xử lý quoting cho những tình huống phức tạp. Với khoảng trắng, empty, dấu quote hoặc backslash cuối chuỗi, **không giả định mảng PowerShell luôn được giữ nguyên như POSIX argv**.

Nếu cần bảo toàn boundaries:

- Dùng `ProcessStartInfo.ArgumentList` khi runtime hỗ trợ.
- Hoặc gọi native executable qua cơ chế đã kiểm thử trên phiên bản PowerShell mục tiêu.
- Dùng recorder để xác nhận thực tế, nhất là trên Windows.

### 8.6. Windows command line khác Unix argv

Windows process creation truyền một command-line string cho process mới. Runtime của process đích tự quyết định cách tách string thành arguments. Các quy tắc thường gặp về dấu quote và backslash có thể theo quy ước Microsoft C runtime, nhưng **không phải mọi chương trình Windows đều dùng cùng parser**.

Do đó:

- API có list arguments là cách biểu đạt ý định rõ ràng.
- Serialization vẫn phải theo contract của OS/runtime.
- Program parser riêng có thể xử lý khác.
- Một test trên Linux không đủ chứng minh cùng vector được parse giống trên Windows.

### 8.7. Không dùng PowerShell string interpolation để dựng command line

```powershell
# KHÔNG NÊN:
# $command = "python argv_dump.py --name $name --note $note"
# Invoke-Expression $command
```

`Invoke-Expression` tạo một lượt parse PowerShell mới. Khoảng trắng, dấu quote, dấu chấm phẩy hoặc biểu thức trong dữ liệu có thể bị diễn giải thành cú pháp. Hãy giữ executable và array tách biệt.

## 9. CMD/batch: giới hạn khi biểu diễn danh sách arguments

CMD có biến `%1`...`%9`, `%*` và cơ chế quote/expansion riêng. Batch không có một array dữ liệu mạnh tương đương Bash/PowerShell.

### 9.1. Dấu quote giúp nhóm token nhưng không phải API argv có cấu trúc

Ví dụ batch:

```bat
@echo off
python argv_dump.py --name "Ada Lovelace" --note ""
```

Trên một Windows setup phù hợp, lệnh có thể truyền giá trị rỗng cho Python. Nhưng behavior phụ thuộc cách CMD tạo command line, runtime Python và parser đích. Test trên **Windows thật** thay vì suy từ POSIX shell.

### 9.2. `%*` là phần command line thô để chuyển tiếp

Trong batch wrapper:

```bat
@echo off
rem Chỉ minh họa forwarding; không ghép thêm input vào command string.
some-tool.exe %*
```

`%*` mở rộng phần arguments được truyền cho batch file theo quy tắc CMD. Đây không phải một array đã parse/validate mà bạn có thể tùy ý sửa từng phần tử an toàn. Khi forwarding qua một process mới, CMD có thể xử lý lại chuỗi; các trường hợp có empty, quote và metacharacters cần test riêng.

### 9.3. Không xây lại arguments bằng nối chuỗi

```bat
@echo off
rem KHÔNG NÊN:
rem set "ARGS=--name %~1 --note %~2"
rem python argv_dump.py %ARGS%
```

Mẫu trên dễ làm mất ranh giới, đặc biệt nếu `%~1` có khoảng trắng hoặc `%~2` rỗng. CMD còn có delayed expansion `!VAR!`, metacharacters và quy tắc parse block.

### 9.4. Chọn PowerShell/.NET khi cần vector phức tạp

Nếu bài toán cần:

- Nhiều phần tử arguments.
- Empty strings có ý nghĩa.
- Dữ liệu chứa quote/backslash/newline.
- Xây vector động từ input.

thì PowerShell array cộng `ProcessStartInfo.ArgumentList` (trên runtime hỗ trợ) hoặc một launcher .NET/Python/Node thường rõ ràng hơn batch. Không cố tạo một hàm “escape cho CMD” dùng chung mọi executable.

### 9.5. Dấu `--` và option injection

Một giá trị `-draft` vẫn có thể bị CLI parser coi là option dù đã được truyền đúng một argument. Nếu tool hỗ trợ separator `--`, có thể dùng:

```text
tool -- -draft
```

Separator chỉ có tác dụng theo **hợp đồng của tool**; một số subcommand/parser không hỗ trợ hoặc cần đặt marker ở vị trí khác. Đây là lỗi option parsing, không phải shell splitting.

## 10. Python: dùng list trong `subprocess`

Python là cách rõ ràng để xây một vector arguments động. `subprocess.run` nhận sequence khi bạn muốn chỉ định executable và từng argument riêng.

### 10.1. Tạo vector với phần tử rỗng

```python
import subprocess
import sys

recorder = "/absolute/path/to/argv_dump.py"

args = [
    "--name",
    "Ada Lovelace",
    "--note",
    "",
    "--output",
    "reports/Quarter 1/final report.csv",
    "--label",
    "finance & operations",
]

completed = subprocess.run(
    [sys.executable, recorder, *args],
    shell=False,
    check=True,
    text=True,
    encoding="utf-8",
    capture_output=True,
    timeout=10,
)
```

Trong Python, mỗi phần tử list là một argument. `""` ở vị trí `args[3]` được truyền như một chuỗi rỗng; không cần viết dấu quote vào nội dung.

### 10.2. Xác minh chính xác vector nhận được

```python
import json

actual_report = json.loads(completed.stdout)
actual = [item["value"] for item in actual_report["arguments"]]

assert actual == args
assert actual_report["argc"] == len(args)
assert actual[3] == ""
print("Argument vector: PASS")
```

Nếu chỉ kiểm tra `completed.returncode == 0`, bạn mới biết recorder chạy thành công. So sánh list giúp xác nhận **đúng từng phần tử, đúng thứ tự, đúng empty và whitespace**.

### 10.3. Dùng CWD và environment riêng

```python
from pathlib import Path
import os
import subprocess
import sys

lab_dir = Path("/absolute/path/to/argv-lab")
recorder = lab_dir / "argv_dump.py"

child_env = {
    "PYTHONIOENCODING": "utf-8",
    "PYTHONUTF8": "1",
}
if os.name == "nt":
    for key in ("SystemRoot", "WINDIR", "PATH"):
        if key in os.environ:
            child_env[key] = os.environ[key]

result = subprocess.run(
    [sys.executable, str(recorder), "--note", ""],
    cwd=lab_dir,
    env=child_env,
    shell=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=False,
)

assert result.returncode == 0
```

Ví dụ cho thấy `cwd` và `env` là các tham số riêng của process launcher. Các path là placeholder, cần thay bằng **thư mục lab thực sự do bạn tạo**. Trên Windows, tập environment nền tảng có thể cần bổ sung theo runtime; đừng sao chép toàn bộ secrets của parent.

### 10.4. `shell=False` và `shell=True`

Với:

```python
subprocess.run([sys.executable, recorder, "--note", ""], shell=False)
```

Python gọi executable với danh sách arguments, không yêu cầu shell phân tích một command string.

Ngược lại:

```python
# KHÔNG NÊN với dữ liệu chưa tin cậy:
# command = "python argv_dump.py --note " + note
# subprocess.run(command, shell=True)
```

`shell=True` thay đổi mô hình thực thi và đưa command string qua shell. Nếu chỉ cần truyền list arguments, không bật shell.

### 10.5. Không tự quote chuỗi trước khi đưa vào list

```python
note = ""

# ĐÚNG: argument value là chuỗi rỗng.
args = ["--note", note]

# SAI NẾU MUỐN EMPTY: dấu quote trở thành dữ liệu thật.
wrong_args = ["--note", '""']
```

`wrong_args` truyền **hai ký tự double quote**, không phải chuỗi rỗng. Dấu quote là cú pháp khi viết shell command, không cần đưa vào value của process API.

### 10.6. Tránh `shlex.split` để phân tích một vector đã có

Nếu arguments đã ở dạng list, không chuyển sang chuỗi rồi `shlex.split` để lấy lại:

```python
# Không cần và có thể làm thay đổi semantics:
# command_text = " ".join(args)
# reparsed = shlex.split(command_text)
```

Một chuỗi đã nối không giữ đủ thông tin về empty strings, quote literal và ranh giới ban đầu. Giữ list từ lúc nhận input tới lúc gọi process.

### 10.7. Khi CLI parser nhận option rỗng

Nếu chương trình thật dùng `argparse`:

```python
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--note", default=None)
parsed = parser.parse_args(["--note", ""])

assert parsed.note == ""
```

Parser nhận value rỗng vì list có phần tử `""`. Nếu gọi chỉ `["--note"]`, parser có thể báo thiếu argument. Đây là khác biệt **ở contract parser**, không phải khác biệt của shell.

### 10.8. Tên file bắt đầu bằng dấu gạch

```python
args = ["--", "-draft"]
```

Đây là cách biểu diễn thường gặp khi CLI hỗ trợ `--` kết thúc option parsing. Nhưng phải đặt marker đúng vị trí và xác minh tool đích hỗ trợ; không phải mọi CLI đều dùng quy ước giống nhau.

## 11. Node.js: `spawn` nhận danh sách arguments

### 11.1. Dùng `spawnSync` để làm thí nghiệm ngắn

```javascript
const { spawnSync } = require('node:child_process');
const path = require('node:path');

const labDir = __dirname;
const recorder = path.join(labDir, 'argv_dump.py');
const python = process.env.PYTHON ||
  (process.platform === 'win32' ? 'python' : 'python3');

const args = [
  '--name', 'Ada Lovelace',
  '--note', '',
  '--output', 'reports/Quarter 1/final report.csv',
  '--label', 'finance & operations'
];

const childEnv = {
  PATH: process.env.PATH || '',
  PYTHONIOENCODING: 'utf-8',
  PYTHONUTF8: '1'
};
if (process.platform === 'win32') {
  for (const key of ['SystemRoot', 'WINDIR']) {
    if (process.env[key]) childEnv[key] = process.env[key];
  }
}

const result = spawnSync(
  python,
  [recorder, ...args],
  {
    cwd: labDir,
    env: childEnv,
    shell: false,
    encoding: 'utf8',
    timeout: 10000,
    maxBuffer: 1024 * 1024
  }
);

if (result.error) throw result.error;
if (result.status !== 0) throw new Error('Recorder failed');

const report = JSON.parse(result.stdout);
const actual = report.arguments.map(item => item.value);
if (JSON.stringify(actual) !== JSON.stringify(args)) {
  throw new Error('Argument vector mismatch');
}
console.log('Node argument test: PASS');
```

Đây là mẫu cho Node.js hiện đại; `labDir` cần trỏ tới thư mục lab thực tế. Nếu chạy Windows, `python` có thể cần là đường dẫn executable cụ thể và environment phải giữ các biến hệ thống cần thiết. Không đưa secrets vào `env` hoặc stdout của recorder.

### 11.2. Dùng `spawn` bất đồng bộ cho job dài

```javascript
const { spawn } = require('node:child_process');
const python = process.env.PYTHON ||
  (process.platform === 'win32' ? 'python' : 'python3');

const childEnv = {
  PATH: process.env.PATH || '',
  PYTHONIOENCODING: 'utf-8'
};
if (process.platform === 'win32' && process.env.SystemRoot) {
  childEnv.SystemRoot = process.env.SystemRoot;
}

const child = spawn(
  python,
  [recorder, '--name', 'Ada Lovelace', '--note', ''],
  {
    cwd: labDir,
    env: childEnv,
    shell: false,
    stdio: ['ignore', 'pipe', 'pipe']
  }
);

let stdout = '';
let stderr = '';
child.stdout.setEncoding('utf8');
child.stderr.setEncoding('utf8');
child.stdout.on('data', chunk => { stdout += chunk; });
child.stderr.on('data', chunk => { stderr += chunk; });
child.on('error', error => {
  console.error('Could not spawn child:', error.message);
});
child.on('close', (code, signal) => {
  if (code !== 0) {
    console.error('Child failed:', code, signal);
    return;
  }
  const report = JSON.parse(stdout);
  console.log('argc:', report.argc);
});
```

Đây là ví dụ lifecycle; trong test thật phải **giới hạn kích thước output**, xử lý lỗi parse JSON và không log raw stderr nếu chương trình có thể đưa dữ liệu nhạy cảm vào đó. Với output lớn, dùng streaming parser hoặc file trong test workspace.

### 11.3. Windows và native argument passing của Node

`spawn`/`execFile` với `shell:false` không tự yêu cầu CMD/PowerShell parse command string. Tuy nhiên Windows vẫn dùng command-line string khi tạo process; Node serialize arguments và executable đích tự parse theo runtime/parser của nó.

Test trên Windows cần bao gồm:

- Chuỗi rỗng.
- Khoảng trắng đầu/cuối.
- Dấu quote và backslash cuối.
- Đường dẫn có khoảng trắng.
- Chương trình đích có parser native khác Python.

Không bật `shell:true` chỉ để sửa quoting.

## 12. Go, Java và .NET: giữ mỗi phần tử riêng tới API process

### 12.1. Go: `exec.Command`

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    python := "/usr/bin/python3"
    recorder := "/absolute/path/to/argv_dump.py"

    args := []string{
        "--name", "Ada Lovelace",
        "--note", "",
        "--output", "reports/Quarter 1/final report.csv",
    }

    commandArgs := append([]string{recorder}, args...)
    cmd := exec.Command(python, commandArgs...)
    cmd.Dir = "/absolute/path/to/argv-lab"
    cmd.Env = []string{
        "PATH=/usr/bin:/bin",
        "PYTHONIOENCODING=utf-8",
    }

    output, err := cmd.Output()
    if err != nil {
        fmt.Fprintln(os.Stderr, "recorder failed")
        os.Exit(1)
    }
    fmt.Print(string(output))
}
```

`exec.Command` nhận executable riêng và variadic arguments. Phần tử `""` vẫn nằm trong slice. `cmd.Dir` đặt CWD, `cmd.Env` đặt environment cho child.

Ví dụ dùng đường dẫn Linux giả định; điều chỉnh theo runner thực tế. Trên Windows, Go xử lý serialization command line theo quy tắc runtime/OS và cần test với executable đích.

### 12.2. Java: `ProcessBuilder` với list

```java
import java.io.File;
import java.util.ArrayList;
import java.util.List;

class ArgvLab {
    static void run(String python, String recorder, String labDir)
            throws Exception {
        List<String> command = new ArrayList<>();
        command.add(python);
        command.add(recorder);
        command.add("--name");
        command.add("Ada Lovelace");
        command.add("--note");
        command.add("");
        command.add("--output");
        command.add("reports/Quarter 1/final report.csv");

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(new File(labDir));
        builder.environment().put("PYTHONIOENCODING", "utf-8");
        builder.redirectErrorStream(false);

        Process child = builder.start();
        int status = child.waitFor();
        if (status != 0) {
            throw new IllegalStateException("Recorder failed");
        }
    }
}
```

`ProcessBuilder` dùng list string, trong đó phần tử rỗng vẫn được giữ. Ví dụ minh họa cấu trúc; code production/test hoàn chỉnh cần đọc stdout/stderr đồng thời trước hoặc trong khi đợi process, để tránh deadlock khi buffer đầy.

### 12.3. .NET: `ProcessStartInfo.ArgumentList`

```csharp
using System;
using System.Diagnostics;

class ArgvLab
{
    static int Run(string python, string recorder, string labDir)
    {
        var info = new ProcessStartInfo
        {
            FileName = python,
            WorkingDirectory = labDir,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };

        info.ArgumentList.Add(recorder);
        info.ArgumentList.Add("--name");
        info.ArgumentList.Add("Ada Lovelace");
        info.ArgumentList.Add("--note");
        info.ArgumentList.Add("");
        info.ArgumentList.Add("--output");
        info.ArgumentList.Add("reports/Quarter 1/final report.csv");

        using var child = Process.Start(info)
            ?? throw new InvalidOperationException("Could not start");

        // Khởi động đọc cả hai stream trước khi chờ process.
        var stdoutTask = child.StandardOutput.ReadToEndAsync();
        var stderrTask = child.StandardError.ReadToEndAsync();
        child.WaitForExit();
        string stdout = stdoutTask.GetAwaiter().GetResult();
        string stderr = stderrTask.GetAwaiter().GetResult();
        if (child.ExitCode != 0)
            throw new InvalidOperationException("Recorder failed");
        if (stderr.Length != 0 || !stdout.Contains("\"argc\""))
            throw new InvalidOperationException("Unexpected recorder output");
        return child.ExitCode;
    }
}
```

Đây là minh họa cho .NET hiện đại hỗ trợ `ArgumentList`. Trong ứng dụng bất đồng bộ, ưu tiên `await` các thao tác đọc stream thay vì chặn thread. Cần kiểm tra stderr theo policy, không log nguyên văn nếu chứa dữ liệu nhạy cảm.

### 12.4. Một lưu ý chung về API process

| API | Cách biểu diễn arguments | CWD |
| --- | --- | --- |
| Python `subprocess.run` | Sequence/list | `cwd=...` |
| Node `spawn` | Array | `cwd` trong options |
| Go `exec.Command` | Variadic string slice | `cmd.Dir` |
| Java `ProcessBuilder` | List | `directory` |
| .NET `ProcessStartInfo` | `ArgumentList` | `WorkingDirectory` |

Các API này giúp caller biểu đạt ranh giới arguments rõ ràng. Trên Windows, vẫn cần kiểm thử parser của executable thực tế; **không phải một list ở caller có nghĩa mọi binary tự động hiểu giống nhau**.

## 13. Xây test suite cho whitespace, empty và Unicode

### 13.1. Danh sách ca kiểm thử trong Python

```python
cases = [
    "",
    " ",
    "  ",
    " leading",
    "trailing ",
    "two  spaces",
    "A\tB",
    "A\nB",
    'say "hello"',
    "owner's report",
    "finance & operations; $(demo)",
    "Báo cáo quý I",
    "-draft",
    r"folder\name",
]
```

Mỗi phần tử là **một argument độc lập**. Những string chứa tab/newline vẫn có thể được truyền trên hệ hỗ trợ, nhưng recorder JSON giúp quan sát chúng rõ hơn output dạng dòng.

### 13.2. Chạy recorder và so sánh toàn bộ vector

```python
import json
import subprocess
import sys

recorder = "/absolute/path/to/argv_dump.py"

result = subprocess.run(
    [sys.executable, recorder, *cases],
    shell=False,
    check=True,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
)

report = json.loads(result.stdout)
actual = [entry["value"] for entry in report["arguments"]]

assert report["argc"] == len(cases)
assert actual == cases
print("Whitespace/empty/Unicode suite: PASS")
```

Test so sánh cả phần tử đầu/cuối có dấu cách, chuỗi rỗng, tab, newline, quote, backslash và Unicode. Nó không chỉ so sánh một chuỗi command line đã nối.

### 13.3. Phân biệt độ dài byte và độ dài ký tự

Trong Python:

```python
value = "Báo cáo"
print("code points:", len(value))
print("UTF-8 bytes:", len(value.encode("utf-8")))
```

Hai kết quả có thể khác nhau. Trong shell, `wc -c` đếm bytes của stream; trong Python `len(str)` đếm Unicode code points. Khi test argv, hãy xác định đang kiểm tra **nội dung string**, **số code points** hay **byte encoding**.

### 13.4. Test khoảng trắng đầu/cuối không bị trim

```python
cases = [" Ada", "Ada ", " Ada "]
```

Nếu application contract yêu cầu giữ nguyên, assertion phải so sánh chính xác. Nếu application chủ động trim input theo nghiệp vụ, test normalization đó **ở tầng parser/application**, không âm thầm trim trong launcher.

### 13.5. Test chuỗi rỗng và phần tử vắng mặt riêng

```python
with_empty = ["--note", ""]
without_value = ["--note"]

assert len(with_empty) == 2
assert len(without_value) == 1
assert with_empty != without_value
```

Một test parser nên kiểm tra hai trường hợp riêng nếu CLI hỗ trợ cả hai. Đừng chỉ assert “option có xuất hiện” rồi bỏ qua value.

### 13.6. NUL không phải ca truyền argv hợp lệ

```python
value = "before\x00after"
try:
    subprocess.run([sys.executable, "-c", "pass", value], check=True)
except ValueError:
    print("NUL rejected before spawn: expected")
```

Đây là một giới hạn của process arguments, không phải lỗi quoting cần sửa. Nếu cần truyền dữ liệu binary chứa byte NUL, dùng **stdin, file hoặc IPC protocol**, không cố nhét nó vào argv.

### 13.7. Không dùng newline-delimited text làm serialization tùy tiện

Nếu argument có newline, format:

```text
argument 1
argument 2
argument 3
```

không đủ phân biệt một argument chứa newline với nhiều arguments. Dùng JSON, length-prefix hoặc một protocol có framing rõ. JSON string escape newline thành `\n` nên phù hợp cho recorder bài tập.

## 14. Các lỗi thường gặp và cách nhận biết

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Một tên có dấu cách thành hai args | Shell word splitting | Quote variable hoặc dùng array/list |
| Chuỗi rỗng biến mất | Expansion không quote hoặc list bỏ phần tử | Truyền `""`/empty string như phần tử riêng |
| Ghi chú empty bị coi như không truyền | CLI parser contract khác mong đợi | Kiểm tra `--note ""` hoặc cú pháp `--note=` nếu hỗ trợ |
| Đường dẫn bị tách thành nhiều token | Ghép command string hoặc không quote | Giữ path thành một phần tử argv |
| Dấu quote xuất hiện trong giá trị | Tự thêm quote trước khi gọi API list | Truyền string thuần, không thêm quote cú pháp |
| Dấu `&` làm chạy lệnh khác | Data được ghép vào shell command string | Gọi trực tiếp executable với argv |
| `$(...)` bị thực thi | Dữ liệu được parse lại bởi shell | Dùng single quote ở source hoặc API process list |
| Argument chứa wildcard mở rộng thành file | Expansion không quote trong shell | Quote hoặc dùng array |
| Argument đầu bằng `-` làm hiện help | Option injection/parser hiểu nhầm | Dùng `--` nếu CLI hỗ trợ, validate theo contract |
| Bash array chạy được, sh báo lỗi | Dùng cú pháp Bash trong POSIX sh | Dùng `"$@"`/`set --` hoặc chạy Bash đúng phiên bản |
| PowerShell 5.1 khác PowerShell 7 | Native argument passing khác phiên bản | Test trên phiên bản được hỗ trợ |
| Windows binary nhận khác Python recorder | Executable dùng parser command line riêng | Test chính binary đích, không chỉ Python |
| Batch forwarding mất empty | CMD parse/forward string theo quy tắc riêng | Dùng PowerShell/.NET launcher khi vector phức tạp |
| Output nhìn như đúng nhưng số args sai | Chỉ in nối bằng dấu cách | Dùng recorder index/repr/length |
| Newline làm log khó đọc | Log line-based không có framing | Dùng JSON/length-prefix |
| Test chỉ pass trên máy cá nhân | PATH/CWD/config/launcher tình cờ khác | Dùng test vector và môi trường được kiểm soát |
| Command dài bị từ chối | Giới hạn command line/argv của OS | Chuyển dữ liệu lớn qua file/stdin |
| Test chạy được nhưng tool xử lý sai | CLI parser/option semantics khác | Kiểm thử contract của tool đích |

### 14.1. Một chuỗi được quote đúng không đảm bảo đúng option

Lời gọi:

```python
subprocess.run([trusted_tool, "--input", "-draft"], shell=False)
```

có ranh giới arguments rõ ràng. Nhưng CLI có thể hiểu `-draft` là một option. Đây là **option injection**, không phải shell injection. Nếu tool hỗ trợ `--`:

```python
subprocess.run([trusted_tool, "--input", "--", "-draft"], shell=False)
```

đặt marker ở đúng vị trí theo contract tool. Không giả định mọi chương trình chấp nhận cách này.

### 14.2. Empty value có thể không được parser cho phép

Recorder chứng minh chương trình nhận:

```text
argv = ["--note", ""]
```

nhưng tool thật có thể:

- Chấp nhận và lưu ghi chú rỗng.
- Coi empty tương đương “xóa ghi chú”.
- Từ chối vì value bắt buộc phải có ít nhất một ký tự.
- Cần cú pháp gắn liền `--note=` thay vì hai phần tử.

Đó là **hành vi ứng dụng**, không nên sửa bằng cách thay đổi vector một cách ngẫu nhiên.

### 14.3. Đừng debug bằng cách in arguments thật ở production

Một recorder hiển thị đầy đủ argv rất hữu ích trong lab, nhưng production arguments có thể chứa password, token, dữ liệu cá nhân hoặc nội dung nhạy cảm. Khi debug production:

- Chỉ log số lượng arguments hoặc nhãn được phép.
- Redact theo contract cụ thể nếu thật sự cần.
- Tránh ghi raw command line từ process inspection.
- Không dùng hash/prefix/length của secret như một cách che mặc định.
- Test bằng dữ liệu giả trong môi trường riêng.

## 15. Windows native command line: vì sao cần test đúng executable?

### 15.1. Process creation không nhận POSIX argv trực tiếp

Trên Unix, API process thường truyền một mảng chuỗi tới process mới. Trên Windows, process creation nhận một **command-line string** (Unicode); chương trình đích có trách nhiệm parse string đó thành arguments theo runtime/parser của nó.

Điều này tạo một tầng khác:

```text
PowerShell/.NET argument list
        |
        v
Serialize thành Windows command-line string
        |
        v
Executable đích tự parse command line
        |
        v
Arguments mà ứng dụng nhìn thấy
```

Vì vậy, **caller có API list vẫn cần kiểm tra kết quả ở phía executable đích**. Một chương trình dùng quy tắc Microsoft C runtime có thể xử lý quote/backslash khác một chương trình tự viết parser riêng.

### 15.2. Backslash trước dấu quote cần test

Một số quy tắc Windows native phổ biến có xử lý đặc biệt chuỗi backslash đứng trước double quote. Ví dụ dữ liệu:

```text
folder with space\
say "hello"
path\\with\\slashes
```

có thể được serialize/parse khác nhau nếu caller tự nối command line bằng tay. Không tự viết hàm quote Windows bằng vài phép replace. Dùng API chuẩn như `ProcessStartInfo.ArgumentList` khi có thể, rồi test bằng executable recorder.

### 15.3. PowerShell native argument passing theo phiên bản

PowerShell 7.3 trở lên bổ sung chế độ native argument passing và biến `$PSNativeCommandArgumentPassing`. Behavior mặc định phụ thuộc platform; Windows có compatibility behavior cho một số chương trình/extension cũ. Windows PowerShell 5.1 có cách truyền arguments cũ hơn.

Khi một test phải hỗ trợ nhiều phiên bản:

1. Ghi rõ phiên bản PowerShell.
2. Xác định loại executable (native .exe hay .bat/.cmd).
3. Test empty string, whitespace, quote, backslash và newline.
4. So sánh argv trong chính executable đích.
5. Không coi một kết quả trên `pwsh` là bằng chứng cho `powershell.exe` 5.1.

### 15.4. Batch file không giống native executable

Một file `.bat`/`.cmd` được command processor diễn giải. Dù API process của caller có vẻ nhận array, batch có thể được chạy qua CMD và chịu quy tắc expansion/metacharacter của CMD.

Nếu cần truyền vector phức tạp tới một công cụ:

- Ưu tiên native executable có parser/contract rõ.
- Hoặc viết wrapper PowerShell/.NET được kiểm thử.
- Nếu bắt buộc dùng batch, test trên đúng CMD và không nối input không tin cậy vào command text.

### 15.5. Không dùng `Start-Process -ArgumentList` làm bộ serializer tổng quát

`Start-Process` phù hợp với nhiều trường hợp khởi chạy đơn giản, nhưng `-ArgumentList` có thể ghép các phần tử thành một chuỗi command line. Với argument rỗng và quote phức tạp, cần tự xác minh. `ProcessStartInfo.ArgumentList` thường biểu đạt ý định rõ hơn trên runtime hiện đại.

## 16. Shell quoting: dấu quote thuộc parser nào?

### 16.1. Bash/POSIX single quotes

```sh
python3 argv_dump.py 'Ada Lovelace' 'finance & operations' ''
```

Single quote bảo vệ gần như mọi ký tự bên trong khỏi expansion của shell. **Không thể đặt một single quote literal bên trong một single-quoted string** theo cách lồng trực tiếp; cần đóng quote, chèn quote đã escaped và mở lại.

Ví dụ truyền `owner's report`:

```sh
python3 argv_dump.py 'owner'"'"'s report'
```

Đối số nhận được là một string `owner's report`; các quote ngoài chỉ là cú pháp shell.

### 16.2. Bash/POSIX double quotes

```sh
name='Ada Lovelace'
python3 argv_dump.py "$name" "literal dollar: \$HOME"
```

Trong double quotes, parameter expansion và một số command substitution vẫn hoạt động. Dấu dollar muốn giữ literal cần được escape trong source. Nếu giá trị đến từ biến đã quote, nội dung của biến **không tự được parse lại** thành shell source.

### 16.3. PowerShell single-quoted string

```powershell
$value = 'owner''s report'
& $python $recorder $value
```

Trong single-quoted PowerShell string, một dấu single quote literal được biểu diễn bằng **hai single quotes liên tiếp**. String được truyền qua native argument mechanism của phiên bản đang chạy; kiểm tra bằng recorder.

### 16.4. PowerShell double-quoted string

```powershell
$name = 'Ada Lovelace'
$value = "Name: $name"
& $python $recorder $value
```

Double quotes cho phép interpolation. Kết quả interpolation là string argument; nội dung biến không tự trở thành PowerShell source trừ khi một cơ chế parse/evaluation khác được gọi.

### 16.5. Không dùng quote của một shell cho shell khác

| Nguồn gọi | Parser đầu tiên | Ví dụ cách nhóm giá trị |
| --- | --- | --- |
| Bash/POSIX | POSIX shell | `"Ada Lovelace"` hoặc `'Ada Lovelace'` |
| PowerShell | PowerShell parser | `'Ada Lovelace'` hoặc `"Ada Lovelace"` |
| CMD | CMD parser | Double quotes, caret/expansion rules |
| Python list | Không có shell ngầm nếu `shell=False` | String thuần trong list |
| Node `spawn` | Không có shell ngầm khi `shell:false` | String thuần trong array |
| .NET `ArgumentList` | API serialize theo OS | String thuần cho từng phần tử |

**Không có một hàm quote chung cho tất cả.** Nếu không cần shell, dùng API nhận list/array. Nếu buộc dùng shell, quote theo đúng shell thực sự parse source.

### 16.6. Quoting không giải quyết parser con

Một argument có thể được tool hiểu là:

- Regex pattern.
- SQL fragment.
- Response-file path.
- Template expression.
- Script/program của tool.
- Option hoặc subcommand.

Giữ đúng một argument chỉ bảo vệ **ranh giới process**, không thay validation của ngôn ngữ con mà chương trình đích sử dụng.

## 17. Lab tổng hợp: truyền cùng vector từ nhiều caller

Mục tiêu là mọi caller truyền **cùng một vector dữ liệu** cho recorder, không phụ thuộc khoảng trắng hay empty.

### 17.1. Vector chuẩn

```python
expected = [
    "--name", "Ada Lovelace",
    "--note", "",
    "--output", "reports/Quarter 1/final report.csv",
    "--label", "finance & operations",
    "--literal", "$(demo); $HOME",
    "--unicode", "Báo cáo quý I",
]
```

Tổng số: **12 arguments**. Đối số rỗng nằm ở index 3 trong list này. Các ký tự `$`, `;`, `&` là dữ liệu vì chúng được truyền qua list hoặc được quote phù hợp trong shell.

### 17.2. Caller Python hoàn chỉnh

```python
import json
import os
from pathlib import Path
import subprocess
import sys

lab_dir = Path(__file__).resolve().parent
recorder = lab_dir / "argv_dump.py"

expected = [
    "--name", "Ada Lovelace",
    "--note", "",
    "--output", "reports/Quarter 1/final report.csv",
    "--label", "finance & operations",
    "--literal", "$(demo); $HOME",
    "--unicode", "Báo cáo quý I",
]

child_env = {
    "PYTHONIOENCODING": "utf-8",
    "PYTHONUTF8": "1",
}
if os.name == "nt":
    for key in ("SystemRoot", "WINDIR", "PATH"):
        if key in os.environ:
            child_env[key] = os.environ[key]

result = subprocess.run(
    [sys.executable, str(recorder), *expected],
    cwd=lab_dir,
    env=child_env,
    shell=False,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=False,
)

assert result.returncode == 0
report = json.loads(result.stdout)
actual = [item["value"] for item in report["arguments"]]
assert report["argc"] == 12
assert actual == expected
assert actual[3] == ""
assert result.stderr == ""
print("Vector end-to-end: PASS")
```

Đây là một **lab code mẫu**, không phải bằng chứng đã chạy trên mọi OS. Cần đặt hai file trong cùng thư mục lab, chọn Python runtime phù hợp và thực thi trong môi trường test. Test giữ stdout/stderr trong bộ nhớ để so sánh; không in raw output nếu test data có bí mật.

### 17.3. Caller Bash

```bash
#!/usr/bin/env bash
set -euo pipefail

args=(
    --name "Ada Lovelace"
    --note ""
    --output "reports/Quarter 1/final report.csv"
    --label "finance & operations"
    --literal '$(demo); $HOME'
    --unicode "Báo cáo quý I"
)

python3 argv_dump.py "${args[@]}"
```

Nếu Bash chạy trong CWD khác thư mục chứa recorder, dùng path phù hợp tới recorder. Việc đổi path không được làm thay đổi các phần tử dữ liệu của vector.

### 17.4. Caller POSIX sh

```sh
#!/bin/sh
set --
set -- "$@" --name "Ada Lovelace"
set -- "$@" --note ""
set -- "$@" --output "reports/Quarter 1/final report.csv"
set -- "$@" --label "finance & operations"
set -- "$@" --literal '$(demo); $HOME'
set -- "$@" --unicode "Báo cáo quý I"

python3 argv_dump.py "$@"
```

POSIX shell không có array nhưng positional parameters có thể lưu empty và whitespace. Mỗi lần `set -- "$@" ...` nối thêm các phần tử riêng.

### 17.5. Caller PowerShell

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$recorder = Join-Path $PSScriptRoot 'argv_dump.py'
$cliArgs = @(
    '--name', 'Ada Lovelace',
    '--note', '',
    '--output', 'reports/Quarter 1/final report.csv',
    '--label', 'finance & operations',
    '--literal', '$(demo); $HOME',
    '--unicode', 'Báo cáo quý I'
)

& $python $recorder @cliArgs
$status = $LASTEXITCODE
if ($status -ne 0) {
    throw 'Argument recorder failed'
}
```

Kiểm tra trên đúng PowerShell version và Python executable. Nếu cần đảm bảo serialization Windows phức tạp, dùng `ProcessStartInfo.ArgumentList` như phần 8.4.

### 17.6. So sánh kết quả giữa các caller

| Caller | Cấu trúc giữ dữ liệu | Điều cần xác minh |
| --- | --- | --- |
| POSIX sh | Positional parameters `"$@"` | Empty/whitespace được giữ |
| Bash | Array `"${args[@]}"` | Mỗi phần tử thành một argument |
| PowerShell | Array/splatting hoặc .NET ArgumentList | Phiên bản và native parser |
| Python | List + `shell=False` | `actual == expected` |
| Node.js | Array + `shell:false` | Exit/status và argv recorder |
| Go | Slice truyền vào `exec.Command` | Mỗi string là một phần tử |
| Java | List trong `ProcessBuilder` | Empty string không bị bỏ |
| .NET | `ArgumentList` | Runtime/OS parser của executable |

Một caller được coi là đúng khi recorder nhận **cùng vector**, không phải khi command text của caller trông giống nhau.

### 17.7. Lưu ý về CWD của lab

Nếu vector có path tương đối như `reports/Quarter 1/final report.csv`, recorder chỉ in nó chứ không mở file. Khi chuyển sang tool thật, path sẽ được giải quyết theo CWD của process. Vì thế, lab truyền arguments **không tự kiểm tra path tồn tại**; thêm test filesystem riêng nếu CLI sẽ mở file.

## 18. Giới hạn, bảo mật và cách truyền dữ liệu lớn

### 18.1. Arguments không phải kênh bí mật

Nhiều hệ thống cho phép người có quyền phù hợp xem command line của process thông qua process inspection, telemetry, crash report hoặc audit. Vì vậy **không truyền password/token/private key qua argv** chỉ vì bạn đã quote đúng.

Nếu chương trình cần credential, ưu tiên cơ chế secret/credential được thiết kế cho hệ thống, file descriptor hoặc stdin có quyền phù hợp. Environment cũng có thể bị quan sát trong một số ngữ cảnh; không xem nó là kho bí mật tuyệt đối.

### 18.2. Dữ liệu lớn không nên nhồi vào argv

Arguments có giới hạn tổng kích thước theo OS/runtime. Nếu truyền văn bản lớn, nhiều records hoặc binary:

- Dùng **stdin** với protocol/framing rõ.
- Dùng file tạm do test sở hữu, quyền hạn phù hợp và cleanup.
- Dùng API/IPC chuyên biệt.
- Nếu CLI hỗ trợ **response file**, đọc đúng cú pháp response file của chính tool.

### 18.3. Response file `@file` không phải chuẩn chung

Một số CLI hỗ trợ:

```text
tool @arguments.txt
```

Nhưng cách parser đọc file có thể khác nhau: có tool dùng quoting kiểu shell, có tool dùng mỗi dòng một argument, có tool không hỗ trợ empty argument hoặc escape riêng. **Không tự tạo file response theo một quy tắc đoán mò**; đọc contract của executable.

Test response file nên có:

- Một value có khoảng trắng.
- Một value rỗng nếu tool tuyên bố hỗ trợ.
- Quote/backslash literal.
- Unicode và newline.
- Đường dẫn tương đối được resolve theo CWD hay theo vị trí response file (xác minh riêng).

### 18.4. Một đối số có thể được tool diễn giải như ngôn ngữ con

Ví dụ:

```text
search-tool --pattern "A|B"
```

Không có shell pipeline nếu được gọi bằng argv trực tiếp. Nhưng nếu `--pattern` là regex, dấu `|` có thể có ý nghĩa với **regex parser**. Nếu giá trị là SQL/template/script, parser con vẫn cần validation hoặc parameterization phù hợp.

### 18.5. File path không chỉ là chuỗi cần quote

Đường dẫn có dấu cách được giữ đúng trong argv nhưng vẫn có thể:

- Không tồn tại.
- Trỏ ra ngoài thư mục được phép.
- Là symlink tới file khác.
- Bắt đầu bằng dấu gạch và bị parser hiểu như option.
- Trỏ tới file có quyền truy cập không phù hợp.

Quoting giải quyết **ranh giới argument**, không giải quyết path authorization hoặc filesystem race.

### 18.6. Đối số rỗng và CLI parser

Các CLI có thể biểu diễn empty theo những cách khác nhau:

```text
tool --note ""
tool --note=
tool --note ""
```

Hai cách đầu thường có semantics khác nhau ở parser: một cách là option theo sau bởi argument rỗng; cách kia là một token gắn value ngay trong option. Cách thứ ba chỉ lặp lại ví dụ để nhấn mạnh rằng **shell syntax và CLI contract phải được kiểm tra riêng**.

Không thay đổi vector chỉ để làm parser “chịu chạy”; trước hết xác định API của chương trình muốn empty được hiểu thế nào.

### 18.7. Không dùng output recorder làm log production

Recorder ở bài này cố ý hiển thị mọi argument. Đó là công cụ **lab** với dữ liệu giả. Trong production, một vector có thể chứa:

- Nội dung cá nhân.
- Tên file nhạy cảm.
- Query chứa thông tin nội bộ.
- Token hoặc mật khẩu do caller thiết kế sai.

Production telemetry nên ghi operation ID, executable ID, số lượng argument và trạng thái đã duyệt, không ghi raw vector một cách mặc định.

## 19. Hai mươi bài tập tự kiểm tra có đáp án

### Bài tập A — Đếm arguments

Cho vector:

```python
args = ["--name", "Ada Lovelace", "--note", ""]
```

**Câu hỏi:** có bao nhiêu arguments và phần tử nào rỗng?

**Đáp án:** có **4 phần tử**. Index 3 là chuỗi rỗng. Chuỗi `Ada Lovelace` chỉ là một phần tử dù có khoảng trắng.

### Bài tập B — Quote của shell có nằm trong argv không?

```sh
tool "Ada Lovelace" ""
```

**Đáp án:** dấu double quote là cú pháp shell để nhóm token và tạo empty word; chúng không xuất hiện trong argument nếu chỉ dùng làm quote cú pháp. Chương trình nhận một value có dấu cách và một value rỗng.

### Bài tập C — Empty khác với không truyền

**Câu hỏi:** khác nhau giữa `["--note", ""]` và `["--note"]`?

**Đáp án:** vector đầu có một argument value rỗng sau option; vector sau chỉ có option. CLI parser có thể chấp nhận, từ chối hoặc diễn giải hai trường hợp khác nhau.

### Bài tập D — Vì sao `$note` không quote làm mất argument?

```sh
note=''
python3 argv_dump.py --note $note
```

**Đáp án:** expansion rỗng không quote có thể tạo **không word nào**, khiến recorder chỉ nhận `--note`. Dùng `"$note"` để giữ một argument rỗng.

### Bài tập E — Bash array expansion nào giữ ranh giới?

**Đáp án:** `"${args[@]}"` tạo một argument riêng cho mỗi phần tử array. `"${args[*]}"` trong double quotes nối phần tử thành một word. Expansion không quote có thể làm splitting/globbing.

### Bài tập F — POSIX sh có array không?

**Đáp án:** không có indexed arrays theo chuẩn POSIX. Dùng positional parameters với `set -- ...` và forward bằng `"$@"`. Đừng dùng cú pháp Bash array trong script shebang `/bin/sh`.

### Bài tập G — `"$@"` và `"$*"`

**Câu hỏi:** khi forward đối số caller, nên dùng cái nào?

**Đáp án:** dùng `"$@"` để giữ từng positional parameter thành một argument. `"$*"` trong double quotes ghép chúng thành một word duy nhất theo IFS.

### Bài tập H — Giá trị chứa dấu chấm phẩy

```sh
python3 argv_dump.py 'A; B'
```

**Đáp án:** single quote giữ dấu chấm phẩy là dữ liệu. Recorder nhận một argument `A; B`; không có lệnh thứ hai được shell chạy.

### Bài tập I — Giá trị chứa apostrophe trong POSIX shell

**Câu hỏi:** truyền chuỗi `owner's report` bằng single quotes như thế nào?

**Đáp án:**

```sh
python3 argv_dump.py 'owner'"'"'s report'
```

Shell đóng single quote, chèn apostrophe đã được quote bằng double quotes, rồi mở single quote lại. Kết quả là một argument duy nhất.

### Bài tập J — Bash biến có chứa `$(...)`

```bash
value='$(demo); $HOME'
python3 argv_dump.py "$value"
```

**Đáp án:** nội dung biến đã quote được truyền như dữ liệu; shell không parse lại chuỗi trong biến thành command substitution. Dấu single quote khi gán cũng giữ literal text.

### Bài tập K — PowerShell array có phần tử rỗng

```powershell
$items = @('--note', '')
```

**Đáp án:** array có hai phần tử; phần tử index 1 là chuỗi rỗng. Cần kiểm tra thêm cách phiên bản PowerShell serialize arguments khi gọi native executable.

### Bài tập L — Vì sao cẩn thận với `Start-Process -ArgumentList`?

**Đáp án:** `ArgumentList` có thể được ghép thành command-line string và cần quoting thủ công cho trường hợp phức tạp. Khi runtime hỗ trợ, `ProcessStartInfo.ArgumentList` biểu đạt từng argument rõ hơn. Vẫn phải test parser của executable Windows đích.

### Bài tập M — CMD `%*` có phải array không?

**Đáp án:** không. `%*` là cách mở rộng phần command-line arguments của batch theo quy tắc CMD, không phải một mảng đã parse/validate mà có thể thao tác từng phần tử một cách độc lập. Với vector phức tạp, cân nhắc PowerShell/.NET launcher.

### Bài tập N — Python list và `shell=False`

```python
subprocess.run([sys.executable, recorder, "--note", ""], shell=False)
```

**Đáp án:** list giữ từng argument, bao gồm empty. `shell=False` không yêu cầu shell parse một command string. CLI parser của chương trình đích vẫn cần được kiểm tra.

### Bài tập O — Có nên tự thêm dấu quote vào string trong list?

```python
args = ["--name", '"Ada Lovelace"']
```

**Đáp án:** nếu muốn value là `Ada Lovelace` thì cách trên sai; nó truyền cả ký tự quote như nội dung. Dùng `["--name", "Ada Lovelace"]`. Quote cú pháp chỉ cần khi viết source của shell.

### Bài tập P — Node.js `spawn`

**Câu hỏi:** truyền arguments ở dạng nào để không yêu cầu shell?

**Đáp án:** dùng `spawn(executable, args, {shell:false})` với array. Không ghép một command string rồi dùng `exec` khi chỉ cần gọi binary.

### Bài tập Q — Windows và Unix có cùng process argument model?

**Đáp án:** không hoàn toàn. Unix truyền vector argv qua process API; Windows process creation truyền command-line string, executable đích parse thành arguments. Vì vậy cần kiểm tra native parser thật trên Windows, nhất là empty, quote và backslash.

### Bài tập R — Argument bắt đầu bằng dấu gạch

**Câu hỏi:** đã truyền `-draft` thành một argument riêng thì đã tránh mọi rủi ro chưa?

**Đáp án:** chưa. CLI có thể coi nó là option. Dùng `--` nếu tool hỗ trợ và đúng vị trí, hoặc validation/API khác theo contract.

### Bài tập S — NUL có thể truyền trong argv?

**Đáp án:** không theo mô hình argv Unix; NUL là ký tự kết thúc chuỗi và nhiều API từ chối. Dùng stdin, file hoặc IPC cho dữ liệu binary cần byte NUL.

### Bài tập T — Test nào chứng minh vector đúng?

**Câu hỏi:** chỉ nhìn command line đã nối hoặc exit code 0 có đủ không?

**Đáp án:** không. Dùng recorder ở process đích để kiểm tra **argc, index, repr, length và value**, rồi so sánh toàn bộ vector với expected. Kiểm tra thêm status và output theo contract.

### 19.1. Tự đánh giá sau 20 câu

Bạn đã nắm bài nếu có thể giải thích mà không nhìn tài liệu:

1. Vì sao chuỗi rỗng là một argument hợp lệ?
2. Vì sao quote cú pháp không nằm trong argv?
3. Vì sao Bash dùng `"${array[@]}"` còn POSIX sh dùng `"$@"`?
4. Vì sao Windows cần test parser của executable?
5. Vì sao API list vẫn không giải quyết option injection?

## 20. Mười hai thử thách thực hành theo thứ tự

Các thử thách dùng recorder ở phần 4 và dữ liệu giả. Mỗi thử thách yêu cầu bạn **dự đoán vector trước**, sau đó mới chạy recorder để xác minh.

### 20.1. Thử thách 1 — Một dấu cách, một argument

**Nhiệm vụ:** gọi recorder để truyền một argument có giá trị `Ada Lovelace`.

```sh
python3 argv_dump.py "Ada Lovelace"
```

**Kỳ vọng:** `argc = 1`; phần tử index 0 có length 12.

### 20.2. Thử thách 2 — Empty khác absent

**Nhiệm vụ:** truyền hai arguments `--note` và chuỗi rỗng.

```sh
python3 argv_dump.py --note ""
```

**Kỳ vọng:** `argc = 2`; phần tử index 1 có length 0. Bỏ `""` sẽ làm argc còn 1.

### 20.3. Thử thách 3 — Giữ khoảng trắng đầu/cuối

**Nhiệm vụ:** truyền một argument chứa khoảng trắng đầu và cuối.

```sh
python3 argv_dump.py " Ada "
```

**Kỳ vọng:** recorder nhận đúng một argument; không được trim thành `Ada`.

### 20.4. Thử thách 4 — Hai khoảng trắng liên tiếp

**Nhiệm vụ:** truyền `A  B` với hai khoảng trắng ở giữa.

```sh
python3 argv_dump.py 'A  B'
```

**Kỳ vọng:** một argument có length 4: `A`, hai spaces, `B`.

### 20.5. Thử thách 5 — Tab và newline

**Nhiệm vụ:** tạo trong Python hai string `A<TAB>B` và `A<LF>B`, truyền qua list:

```python
values = ["A\tB", "A\nB"]
subprocess.run([sys.executable, recorder, *values], check=True)
```

**Kỳ vọng:** recorder báo `argc = 2`. JSON output escape control characters; đừng dựa vào log dạng dòng để phân biệt.

### 20.6. Thử thách 6 — Dấu quote là dữ liệu

**Nhiệm vụ:** truyền string `say "hello"`.

```sh
python3 argv_dump.py 'say "hello"'
```

**Kỳ vọng:** một argument chứa hai dấu double quote literal. Single quote ngoài không xuất hiện trong value.

### 20.7. Thử thách 7 — Apostrophe trong POSIX shell

**Nhiệm vụ:** truyền `owner's report`.

```sh
python3 argv_dump.py 'owner'"'"'s report'
```

**Kỳ vọng:** một argument; apostrophe là ký tự dữ liệu ở giữa string.

### 20.8. Thử thách 8 — Bash array với empty

**Nhiệm vụ:** tạo array bốn phần tử, trong đó phần tử cuối rỗng.

```bash
args=(--name "Ada Lovelace" --note "")
printf 'count=%s\n' "${#args[@]}"
python3 argv_dump.py "${args[@]}"
```

**Kỳ vọng:** count bằng 4; recorder nhận đúng 4 phần tử.

### 20.9. Thử thách 9 — POSIX wrapper forward nguyên vẹn

**Nhiệm vụ:** viết wrapper chỉ forward arguments:

```sh
#!/bin/sh
exec python3 /absolute/path/to/argv_dump.py "$@"
```

Gọi wrapper với `--name "Ada Lovelace" --note ""`.

**Kỳ vọng:** wrapper không làm mất empty hay tách tên thành hai arguments.

### 20.10. Thử thách 10 — Python list, không shell

**Nhiệm vụ:** gọi recorder với:

```python
args = ["--name", "Ada Lovelace", "--note", ""]
subprocess.run(
    [sys.executable, recorder, *args],
    shell=False,
    check=True,
)
```

**Kỳ vọng:** child nhận cùng vector với list. Không cần quote string trong list.

### 20.11. Thử thách 11 — PowerShell array và native recorder

**Nhiệm vụ:** tạo:

```powershell
$items = @('--name', 'Ada Lovelace', '--note', '')
```

Truyền qua splatting tới recorder trên đúng PowerShell version.

**Kỳ vọng:** PowerShell array có 4 phần tử; recorder native phải xác nhận empty được truyền đúng. Nếu phiên bản không giữ đúng, chuyển sang `ProcessStartInfo.ArgumentList` và kiểm thử lại.

### 20.12. Thử thách 12 — Giá trị bắt đầu bằng dấu gạch

**Nhiệm vụ:** truyền `-draft` cho một CLI thật có hỗ trợ `--`.

```text
tool -- -draft
```

**Kỳ vọng:** parser coi `-draft` là positional value theo contract của tool. Nếu tool không hỗ trợ `--`, cần cách truyền khác được tài liệu hóa; không tự giả định marker hoạt động.

## 21. Checklist trước khi kết luận argument vector đúng

### 21.1. Thiết kế dữ liệu

- **Số lượng:** đã ghi rõ expected argc?
- **Thứ tự:** từng phần tử có index mong đợi?
- **Empty:** có phân biệt chuỗi rỗng với phần tử bị bỏ?
- **Whitespace:** đã test space đầu/cuối, nhiều space, tab và newline khi cần?
- **Quote:** đã phân biệt quote cú pháp với quote literal?
- **Unicode:** đã xác định encoding và so sánh string/bytes phù hợp?
- **Special characters:** đã thử ký tự shell như `&`, `;`, `$`, `()`?
- **Leading dash:** đã xét option injection và `--` theo contract CLI?
- **NUL/size:** có dữ liệu không thể truyền qua argv hoặc vượt giới hạn OS không?
- **Secret:** có đang định truyền dữ liệu bí mật qua command line không?

### 21.2. Cách gọi

- **POSIX sh:** quote expansion và forward bằng `"$@"`?
- **Bash:** dùng array và `"${args[@]}"`?
- **PowerShell:** dùng array/splatting, biết version native argument passing?
- **CMD:** có đang dựa vào `%*` hoặc command string không giữ boundaries?
- **Python:** truyền list, `shell=False`?
- **Node.js:** dùng `spawn`/`execFile` với array và `shell:false`?
- **Go/Java/.NET:** dùng API process có danh sách arguments?
- **Windows:** đã test executable đích, không chỉ caller API?
- **Remote/container:** có shell hoặc parser khác ở tầng sau không?

### 21.3. Xác minh

- **Recorder:** executable đích có ghi lại argc/index/repr/length/value?
- **Expected:** test so sánh vector thực tế với vector mong muốn?
- **Empty:** recorder chứng minh phần tử rỗng vẫn có mặt?
- **Output:** JSON/format có framing để biểu diễn newline?
- **Exit:** đã kiểm tra exit status riêng với argument equality?
- **CLI parser:** chương trình thật có chấp nhận empty/value/option theo contract?
- **Side effects:** test dùng workspace và dữ liệu giả?
- **Version:** đã ghi shell/runtime/OS được kiểm thử?
- **Logs:** không ghi raw arguments nhạy cảm trong production?

## 22. Tổng kết: truyền dữ liệu theo cấu trúc, không đoán từ chuỗi

Một argument có khoảng trắng hoặc chuỗi rỗng không phải trường hợp đặc biệt nếu bạn giữ **ranh giới phần tử** từ lúc thiết kế tới khi gọi process. Trên POSIX shell, quote đúng hoặc dùng `"$@"`; trong Bash, dùng array với `"${args[@]}"`; trong PowerShell, dùng array/splatting hoặc `ProcessStartInfo.ArgumentList`; trong Python, Node.js, Go, Java và .NET, dùng API nhận danh sách arguments.

**Dấu quote trong source shell là cú pháp; dấu quote trong string của process API có thể là dữ liệu.** Empty string là một argument có thật nếu nó vẫn là phần tử trong vector. Không ghép danh sách thành một command string rồi parse lại bằng `eval`, `sh -c` hoặc `Invoke-Expression` chỉ để xử lý khoảng trắng.

Windows có mô hình command-line serialization và parser native khác Unix; hãy kiểm tra bằng recorder chạy trong **chính executable đích**. Một vector đúng vẫn cần xem option injection, parser con, path authorization và giới hạn độ dài. Dữ liệu bí mật không nên được đưa vào argv chỉ vì đã quote đúng.

**Quy tắc thực hành:** *Viết expected vector trước, truyền bằng API/cú pháp giữ từng phần tử, rồi xác minh argc và từng value ở phía process nhận*. Đó là cách kiểm thử arguments có khoảng trắng, chuỗi rỗng và ký tự đặc biệt một cách **rõ ràng, có thể tái hiện và ít phụ thuộc shell hơn**.
