# Chuyển một công việc giữa Bash và PowerShell theo hành vi

Một nhóm vận hành có script Bash đọc danh sách tác vụ, đếm bao nhiêu việc còn mở và đã hoàn thành rồi in một dòng kết quả cho CI. Khi chuyển một phần pipeline sang Windows và PowerShell, có người thay `grep` bằng `Select-String`, `wc -l` bằng `.Count` và `$?` bằng `$LASTEXITCODE`. Bản dịch chạy được với file mẫu nhỏ, nhưng bắt đầu sai khi tên file có dấu cách, dòng cuối không kết thúc bằng LF, đầu vào bị lỗi, hoặc PowerShell trả một object thay vì chuỗi. CI lại báo thành công mặc dù chương trình đã gặp lỗi.

Vấn đề không chỉ là cú pháp. **Chuyển công việc giữa hai shell phải bảo toàn hành vi quan sát được**: cùng tập đầu vào hợp lệ, cùng cách phân loại đầu vào không hợp lệ, cùng kết quả nghiệp vụ, cùng chính sách stdout/stderr, exit code và tác dụng phụ. Hai script không cần giống nhau về câu lệnh, cách tổ chức hàm hay kiểu dữ liệu nội bộ.

Bài **Thực hành** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: vận dụng shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình, PATH, cùng sự khác nhau giữa Bash và PowerShell để xây một phép chuyển đổi có thể **kiểm thử và giải thích bằng bằng chứng**. Lab chính triển khai cùng một công việc ở **Bash 3.2+** và **PowerShell 7+**, sau đó chạy ma trận kiểm thử, nghiên cứu các lỗi lệch hành vi và mở rộng sang môi trường CI.

> **Phạm vi an toàn:** ví dụ chỉ đọc file đầu vào và in kết quả; không xóa, đổi tên, triển khai hay kết nối mạng. Tạo dữ liệu giả trong workspace thử do bạn sở hữu. Không chạy script từ kho mã chưa tin cậy với quyền cao, không thay PATH, execution policy, profile hoặc environment toàn máy. Không đưa secret thật vào file thử hay log. Những output minh họa dưới đây là **kết quả dự kiến**, không phải báo cáo đã thực thi trên máy của người học.

## 1. Mục tiêu: chuyển “hành vi” chứ không dịch từ khóa

Hoàn thành bài khi bạn có thể:

1. Viết một **hợp đồng hành vi** trước khi chọn implementation.
2. Tạo hai script cho cùng công việc trên Bash và PowerShell 7+.
3. Kiểm tra đường dẫn có dấu cách bằng cách truyền đúng một argument.
4. Đọc file theo quy tắc đã định, kể cả dòng cuối không có newline.
5. Phân biệt comment, blank line, record hợp lệ và record lỗi.
6. In kết quả thành **một dòng dữ liệu trên stdout**.
7. In diagnostics **không chứa dữ liệu nhạy cảm** lên stderr.
8. Trả mã thoát `0`, `2`, `3`, `4` nhất quán theo nguyên nhân.
9. Không để lỗi pipeline, exception hoặc process wrapper che mất exit code.
10. So sánh kết quả sau khi chuẩn hóa khác biệt được cho phép, thay vì so output bằng mắt.
11. Chỉ rõ những vùng **chưa được hợp đồng bảo đảm**, như arbitrary binary, file encoding lạ hay quyền Windows/Unix.
12. Chạy regression tests trên OS/shell versions mà nhóm thực sự hỗ trợ.

**Đầu ra quan trọng nhất của bài là bộ phép thử và tiêu chí PASS**, không chỉ là hai file script có cú pháp hợp lệ.

## 2. Bản đồ một công việc di chuyển giữa hai runtime

```mermaid
flowchart TD
    I["Input: path và file worklist"] --> C["Hợp đồng hành vi"]
    C --> B["Bash implementation"]
    C --> P["PowerShell implementation"]
    B --> O1["stdout / stderr / exit code"]
    P --> O2["stdout / stderr / exit code"]
    O1 --> T["Bộ so sánh có chuẩn hóa"]
    O2 --> T
    T --> D{"Tương đương theo hợp đồng?"}
    D -->|"Có"| G["PASS / đưa vào CI"]
    D -->|"Không"| R["Xác định lệch ở parser, file, output hay launcher"]
```

Hợp đồng là một lớp độc lập với ngôn ngữ. Không nên bắt đầu bằng “Bash dùng `for`, PowerShell cũng phải dùng `foreach`”. Câu hỏi trước tiên là: **ứng dụng được phép làm gì, và người gọi quan sát được gì?**

### 2.1. Những gì có thể khác mà vẫn đúng

- Bash dùng `while IFS= read -r`, PowerShell dùng `.NET StreamReader`.
- Bash dùng `case` hoặc `[[ ... =~ ... ]]`, PowerShell dùng regex .NET.
- Bash đếm bằng biến số nguyên, PowerShell cũng có thể dùng số nguyên.
- Chuỗi command line để gọi script từ shell cha khác nhau.
- Windows thường dùng `CRLF` ở console output, Unix-like dùng `LF`.
- Cách phân giải relative path và directory separator phụ thuộc OS.

Nếu hợp đồng chỉ yêu cầu một **dòng text logic**, khác biệt newline kết thúc không nhất thiết là FAIL. Nếu hợp đồng yêu cầu **bytes giống nhau**, phải đưa encoding và newline vào chính sách.

### 2.2. Những gì không được khác

- Cùng file hợp lệ phải cho cùng bộ đếm.
- Cùng lỗi cấu trúc record phải bị từ chối, không âm thầm bỏ qua.
- Không được báo `TOTAL=...` lên stdout khi đầu vào invalid.
- Không được trả exit 0 khi gặp lỗi thực thi.
- Không được vô tình tạo file hoặc chạy executable từ input.
- Không được để nội dung file được thực thi như shell code.

## 3. Công việc mẫu: tổng hợp danh sách TODO/DONE

Tên công việc: **Worklist summary**.

Một file text chứa các record trạng thái công việc:

```text
# sample worklist
TODO|alpha-1
DONE|beta_2
TODO|gamma.3
```

Yêu cầu nghiệp vụ: đọc file, bỏ qua dòng rỗng và comment, kiểm tra record có đúng format không, đếm `TOTAL`, `TODO` và `DONE`, in một dòng tổng kết.

### 3.1. Hợp đồng dữ liệu đầu vào

Bản lab cơ sở **cố ý thu hẹp format** để kiểm chứng được và tránh phụ thuộc locale:

| Thuộc tính | Quy tắc |
| --- | --- |
| File | Regular text file do người học sở hữu, dung lượng nhỏ trong sandbox. |
| Encoding | UTF-8 **không BOM**, nội dung của từng record và comment chỉ dùng ASCII. |
| Xuống dòng | Hỗ trợ `LF` hoặc `CRLF` đồng nhất; chấp nhận dòng cuối không có newline. |
| Blank line | Dòng độ dài 0 được bỏ qua; dòng chứa spaces **không** được xem là blank. |
| Comment | Dòng có ký tự `#` ở ngay vị trí đầu tiên được bỏ qua. |
| Record | `STATUS|ID` với **một** ký tự pipe duy nhất. |
| `STATUS` | Chính xác `TODO` hoặc `DONE`, phân biệt hoa/thường. |
| `ID` | `[A-Za-z0-9][A-Za-z0-9_.-]*`; không có khoảng trắng. |
| Thứ tự | Không quan trọng đối với bộ đếm; không sort lại file. |
| Trùng ID | Được phép và tính như record riêng; chưa có chính sách uniqueness. |
| Bên ngoài phạm vi | Embedded NUL, binary, BOM, invalid UTF-8, CR-only và input vượt giới hạn tài nguyên test. |

**Lưu ý:** file path **có thể chứa khoảng trắng hoặc Unicode**, mặc dù *nội dung records* được giới hạn ASCII. Đây là hai thứ cần kiểm tra độc lập.

### 3.2. Ví dụ record hợp lệ

```text
TODO|a
DONE|task_2
TODO|v1.2
DONE|abc-99
# comment ignored

```

### 3.3. Ví dụ record không hợp lệ

```text
WAIT|alpha
todo|alpha
TODO|
DONE|two words
TODO|a|b
 TODO|alpha
```

Mỗi dòng trong khối trên là một ca test **riêng**, không phải một file cần chạy nguyên vẹn. Thay vì âm thầm `trim` mọi input, validator báo lỗi khi không khớp format.

## 4. Hợp đồng giao diện và đầu ra

Hai runtime dùng cú pháp gọi hợp với shell của mình nhưng đều nhận cùng **một tham số logic: đường dẫn file đầu vào**.

Bash:

```bash
bash ./summarize-work.sh "./tasks work.txt"
```

PowerShell 7+:

```powershell
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 -InputFile './tasks work.txt'
```

### 4.1. Stdout khi thành công

Với dữ liệu ví dụ:

```text
TOTAL=3 TODO=2 DONE=1
```

Yêu cầu là **đúng một dòng dữ liệu logic**, gồm ba bộ đếm theo thứ tự `TOTAL`, `TODO`, `DONE`. Newline kết thúc có thể theo OS; phép kiểm tra so sánh **dòng đã tách**, không yêu cầu Windows ghi đúng byte `0A` như Linux.

### 4.2. Stderr và exit code khi lỗi

| Tình huống | Exit | Stdout | Stderr logic |
| --- | ---: | --- | --- |
| Thành công | 0 | Một dòng tổng kết. | Rỗng. |
| Không cung cấp path hoặc path rỗng | 2 | Rỗng. | `ERROR[USAGE]: expected an input file` |
| File không tồn tại, là directory hoặc không đọc được | 3 | Rỗng. | `ERROR[IO]: cannot read input` |
| Record sai cấu trúc ở dòng 5 | 4 | Rỗng. | `ERROR[FORMAT]: line 5` |

`2`, `3`, `4` là mã **theo hợp đồng lab**, không phải quy tắc bắt buộc cho Bash/PowerShell hay hệ điều hành. Những lỗi thuộc ranh giới ngoài hợp đồng—chẳng hạn loader không khởi động được PowerShell, script syntax invalid hoặc host bị kill—có thể trả mã khác.

### 4.3. Không xuất kết quả một phần

Nếu 10 record đầu hợp lệ nhưng dòng 11 sai, cả hai chương trình **không được in tổng kết thành công**. Cần validate hết file trước khi xuất stdout.

### 4.4. Bảo mật diagnostics

Thông điệp lỗi chỉ nêu **loại lỗi và số dòng**, không echo nguyên record hoặc file path chứa thông tin nhạy cảm. Trong tình huống thật, một chính sách log khác có thể được lựa chọn, nhưng phải có redaction.

## 5. Chuẩn bị môi trường thí nghiệm

Chọn workspace thử do bạn sở hữu; trong đó lưu:

```text
lab/
  tasks work.txt
  summarize-work.sh
  Summarize-Work.ps1
```

Có thể chạy hai script trên **cùng một OS** nếu đã cài cả Bash và PowerShell 7+ (ví dụ Linux có `pwsh` hoặc Windows có Git Bash/WSL). Nhưng không nên coi Git Bash Windows và WSL Linux là cùng filesystem/OS API.

### 5.1. Kiểm tra đúng phiên bản

Trong Bash đang chạy:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
```

Trong PowerShell đang chạy:

```powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
```

`bash --version` và `pwsh --version` thường khởi chạy **process khác** theo PATH. Khi một job có nhiều installation, hãy xác nhận executable của **chính process chạy script**; không suy từ tên terminal.

### 5.2. Không cần admin

Các script không ghi vào system directories, không cài module, không tạo network listener, không đổi execution policy. Nếu PowerShell không có trên OS, bạn vẫn có thể chạy Bash lab và **review** script PowerShell, nhưng chưa thể tuyên bố parity đã được test thực tế.

### 5.3. Dùng dữ liệu ASCII trong content để giảm nhiễu

Kết quả in ra chỉ có ASCII, vì thế tránh được nhiều khác biệt console encoding. Lab sẽ **thử Unicode ở đường dẫn**, không mở rộng ngay tới Unicode normalization trong ID. Sau khi parity cơ sở PASS mới mở rộng format.

## 6. Tạo fixture hợp lệ trong Bash

Trong một thư mục thử, lệnh sau ghi **một file mới hoặc ghi đè file thử cùng tên**:

```bash
printf '%s\n' \
  '# sample worklist' \
  'TODO|alpha-1' \
  'DONE|beta_2' \
  'TODO|gamma.3' \
  > './tasks work.txt'
```

Nội dung chỉ gồm ASCII và `printf '%s\n'` tạo LF trên Bash thông dụng.

### 6.1. Tại sao quote tên file?

`'./tasks work.txt'` là **một đường dẫn** có khoảng trắng. Nếu dùng biến, gọi bằng `"$input"` để không xảy ra word splitting hoặc globbing.

### 6.2. Đừng dùng dữ liệu chưa tin cậy làm format string

Một ví dụ an toàn là `printf '%s\n' "$value"`, không phải `printf "$value"`. Cách sau khiến `%` và các ký tự escape có thể bị diễn giải như format.

### 6.3. Viết fixture từ PowerShell 7+

Trong workspace thử thuộc quyền bạn:

```powershell
$content = @(
    '# sample worklist'
    'TODO|alpha-1'
    'DONE|beta_2'
    'TODO|gamma.3'
) -join "`n"

$content += "`n"
$path = Join-Path (Get-Location).Path 'tasks work.txt'

[IO.File]::WriteAllText(
    $path,
    $content,
    [Text.UTF8Encoding]::new($false)
)
```

`WriteAllText` ghi đè file đích nếu tồn tại; chỉ áp dụng trong thư mục thử. Encoding được chỉ định **UTF-8 không BOM** để tránh nhầm mặc định Windows PowerShell 5.1 và PowerShell 7.

## 7. Bash implementation hoàn chỉnh

Lưu thành **`summarize-work.sh`**:

```bash
#!/usr/bin/env bash

# Hợp đồng: Bash 3.2+, input ASCII UTF-8 no BOM,
# LF/CRLF và chấp nhận dòng cuối không có LF.
set -u
export LC_ALL=C

fail() {
    local kind=$1
    local code=$2
    local detail=$3
    printf 'ERROR[%s]: %s\n' "$kind" "$detail" >&2
    exit "$code"
}

# Chỉ nhận một path argument, không lấy ngầm từ CWD.
if (( $# != 1 )); then
    fail USAGE 2 'expected an input file'
fi

input=$1
if [[ -z $input ]]; then
    fail USAGE 2 'expected an input file'
fi

if [[ ! -f $input || ! -r $input ]]; then
    fail IO 3 'cannot read input'
fi

total=0
todo=0
done_count=0
line_number=0

while IFS= read -r row || [[ -n $row ]]; do
    ((line_number += 1))

    # Bỏ một CR của kết thúc dòng CRLF.
    if [[ $row == *$'\r' ]]; then
        row=${row%$'\r'}
    fi

    # Chỉ dòng thật sự rỗng hoặc bắt đầu bằng # được bỏ qua.
    if [[ -z $row || $row == \#* ]]; then
        continue
    fi

    # Một record: TODO|ID hoặc DONE|ID.
    # Regex ASCII và giới hạn ký tự ID.
    if [[ ! $row =~ ^(TODO|DONE)\|([A-Za-z0-9][A-Za-z0-9_.-]*)$ ]]; then
        fail FORMAT 4 "line $line_number"
    fi

    case "${BASH_REMATCH[1]}" in
        TODO) ((todo += 1)) ;;
        DONE) ((done_count += 1)) ;;
    esac
    ((total += 1))
done < "$input"

# Chỉ in stdout sau khi duyệt toàn bộ input thành công.
printf 'TOTAL=%d TODO=%d DONE=%d\n' "$total" "$todo" "$done_count"
exit 0
```

### 7.1. Vì sao không dùng `cat file | while read ...`?

Trong Bash, pipeline có thể làm thân `while` chạy ở subshell context, khiến biến đếm không về shell ngoài. Dùng:

```bash
while ...; do
    ...
done < "$input"
```

để vòng lặp cập nhật biến trong execution context phù hợp của script. Không suy rằng mọi shell/version xử lý pipeline loops giống nhau.

### 7.2. Vì sao không dùng `for line in $(cat file)`?

Command substitution có thể loại trailing newlines; sau đó word splitting và pathname expansion phá ranh giới dòng, đặc biệt khi có spaces hoặc wildcard. Đó không phải một file line reader đáng tin.

### 7.3. Vì sao dùng `IFS= read -r`?

- `IFS=` ngăn `read` tự trim/split input theo IFS trong context này.
- `-r` giữ backslash literal.
- Nhánh `|| [[ -n $row ]]` giữ dòng cuối thiếu newline.
- Bước bỏ CR xử lý CRLF đúng theo format lab.

Nếu file chứa arbitrary binary/NUL, shell line reading **không bảo đảm bảo toàn bytes**; bài cố ý không hỗ trợ đầu vào đó.

### 7.4. Vì sao không `set -e` làm cơ chế kiểm tra duy nhất?

Một lệnh arithmetic như `((n++))` có thể trả status 1 khi giá trị expression trước tăng bằng 0, dù thao tác đã tăng biến. Với `set -e`, điều này đôi khi làm script thoát ngoài ý muốn. Mẫu dùng `((n += 1))` và **kiểm soát lỗi tường minh** ở các nhánh quan trọng.

`set -u` giúp bắt một số biến unset, không thay validation input, error handling hoặc exit code contract.

### 7.5. Giới hạn I/O của mẫu cơ sở

`-f`/`-r` là quan sát trước khi mở file, **không loại được race** nếu file bị thay giữa kiểm tra và đọc. Các lỗi filesystem phát sinh giữa lúc đọc stream không được chuẩn hóa hoàn toàn như một production-grade binary reader. Trong lab, chỉ dùng file nhỏ, regular, ổn định và thuộc quyền người học. Phần mở rộng sẽ nói cách thiết kế I/O chặt hơn.

## 8. Đọc output của bản Bash

Với fixture hợp lệ:

```bash
bash ./summarize-work.sh './tasks work.txt'
```

Kết quả kỳ vọng:

```text
TOTAL=3 TODO=2 DONE=1
```

Một cách quan sát status trong shell test:

```bash
bash ./summarize-work.sh './tasks work.txt'
status=$?
printf 'exit=%s\n' "$status"
```

Expected status `0`.

**Lưu ý:** câu `printf 'exit=...'` là output của **test launcher**, không phải output nghiệp vụ của script. Khi đối chiếu hai chương trình, chỉ capture output từ chương trình cần test.

## 9. PowerShell 7+ implementation hoàn chỉnh

Lưu thành **`Summarize-Work.ps1`**:

```powershell
#requires -Version 7.0
param(
    [string]$InputFile
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail-Work {
    param(
        [string]$Kind,
        [int]$Code,
        [string]$Detail
    )

    [Console]::Error.WriteLine(
        ('ERROR[{0}]: {1}' -f $Kind, $Detail)
    )
    exit $Code
}

# Một tham số logic: path. Tham số PowerShell dùng tên -InputFile.
if ([string]::IsNullOrEmpty($InputFile) -or $args.Count -gt 0) {
    Fail-Work USAGE 2 'expected an input file'
}

if (-not [IO.File]::Exists($InputFile)) {
    Fail-Work IO 3 'cannot read input'
}

$total = 0
$todo = 0
$doneCount = 0
$lineNumber = 0
$reader = $null

try {
    # Strict UTF-8 để không âm thầm thay các byte sai.
    $utf8 = [Text.UTF8Encoding]::new($false, $true)

    # detectEncodingFromByteOrderMarks = false theo contract.
    $reader = [IO.StreamReader]::new(
        $InputFile,
        $utf8,
        $false
    )

    $pattern = '\A(TODO|DONE)\|([A-Za-z0-9][A-Za-z0-9_.-]*)\z'
    $options = [Text.RegularExpressions.RegexOptions]::CultureInvariant

    while ($null -ne ($line = $reader.ReadLine())) {
        $lineNumber += 1

        # ReadLine bỏ LF/CRLF; không tự trim spaces trong nội dung.
        if ($line.Length -eq 0 -or $line.StartsWith('#')) {
            continue
        }

        $match = [regex]::Match($line, $pattern, $options)
        if (-not $match.Success) {
            Fail-Work FORMAT 4 "line $lineNumber"
        }

        if ($match.Groups[1].Value -ceq 'TODO') {
            $todo += 1
        }
        else {
            $doneCount += 1
        }
        $total += 1
    }
}
catch [Text.DecoderFallbackException] {
    Fail-Work FORMAT 4 'invalid UTF-8'
}
catch [IO.IOException] {
    Fail-Work IO 3 'cannot read input'
}
catch [UnauthorizedAccessException] {
    Fail-Work IO 3 'cannot read input'
}
finally {
    if ($null -ne $reader) {
        $reader.Dispose()
    }
}

# Không in partial result; một dòng stdout sau validation.
[Console]::Out.WriteLine(
    ('TOTAL={0} TODO={1} DONE={2}' -f $total, $todo, $doneCount)
)
exit 0
```

### 9.1. Vì sao dùng `.NET StreamReader` thay `Get-Content`?

`Get-Content` trả đối tượng theo PowerShell pipeline, có behavior và options về encoding, newline, `-Raw` và output cardinality khác Bash `read`. `.NET StreamReader` cho vòng đọc dòng rõ ràng, có thể dùng UTF-8 decoder strict và xử lý file từ một source ổn định.

Điều này **không có nghĩa** `Get-Content` sai. Nó hoàn toàn phù hợp ở những bài toán khác; ở đây ta chọn một API dễ thể hiện **hợp đồng line reader**.

### 9.2. Vì sao dùng regex .NET thay `-split '\|'`?

Vì `STATUS|ID` cần một record đúng toàn phần. Regex có anchor `\A`/`\z` và tập ký tự ASCII rõ ràng. `-split '\|'` tự nó chưa kiểm tra số lượng phần tử, ID hợp lệ hay dấu pipe thứ hai.

### 9.3. Vì sao không dùng `$Matches` mù quáng?

PowerShell regex operators có thể tạo hoặc giữ state `$Matches` theo những điều kiện khác nhau; khi chuyển logic từ Bash `BASH_REMATCH`, sử dụng **object `Regex.Match` tại chỗ** tránh phụ thuộc biến tự động từ phép kiểm tra trước.

### 9.4. Vì sao dùng `-ceq`?

Toán tử so sánh chuỗi PowerShell không có tiền tố `c` thường không phân biệt case. Bài yêu cầu `TODO` và `DONE` viết hoa đúng; `-ceq` giúp thể hiện contract này khi so match result.

### 9.5. Vì sao dùng `[Console]::Error.WriteLine`?

PowerShell có các stream và error records riêng; `Write-Error` có thể tạo nonterminating hoặc terminating errors tùy `$ErrorActionPreference`. Mẫu chọn một **stderr text contract rõ** cho chương trình CLI; dùng `[Console]::Error.WriteLine` rồi `exit n` tránh tình huống PowerShell host tự format error record khác nhau giữa versions.

Đây là lựa chọn cho **CLI text-oriented**. Nếu API PowerShell cần trả error records có cấu trúc cho caller trong cùng engine, bạn có thể thiết kế khác, miễn bộ test biết được contract.

### 9.6. Vì sao không chỉ dùng `throw`?

`throw` thường làm script lỗi nhưng exit status/message có thể theo host và exception formatting. Hợp đồng ở đây yêu cầu error category và code ổn định, nên `Fail-Work` xử lý tình huống **đầu vào thuộc miền lỗi đã biết**. Lỗi không dự kiến vẫn cần log/kiểm tra riêng, không che bằng success 0.

## 10. Chạy bản PowerShell và đọc exit code

Trong PowerShell 7+:

```powershell
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 `
    -InputFile './tasks work.txt'

$exitCode = $LASTEXITCODE
"exit=$exitCode"
```

Kỳ vọng một dòng output nghiệp vụ và status 0.

### 10.1. `-NoProfile` giảm biến thiên, không tạo sandbox

Cờ này tránh nạp PowerShell profile của engine/host theo semantics phù hợp. Nó **không xóa inherited environment, không cấm filesystem/network, không xác minh script** và không thay modules được script tự import.

### 10.2. PowerShell version trong task quan trọng hơn terminal

Windows PowerShell 5.1 được gọi bằng `powershell.exe`, PowerShell 7+ bằng `pwsh.exe` trên Windows và `pwsh` trên Unix-like. Nếu Windows Task Scheduler gọi `powershell.exe`, bài thử trong terminal `pwsh` **không chứng minh** task cũng dùng PS7.

### 10.3. Cách đặt tham số PowerShell là chủ ý

PowerShell dùng `-InputFile`, còn Bash nhận một positional argument. **Cùng hành vi đầu vào** không buộc cùng cú pháp CLI: điều quan trọng là adapter/launcher biết cách đưa cùng một file path đến implementation tương ứng.

Nếu sản phẩm yêu cầu **identical CLI byte syntax**, thiết kế thêm wrapper hoặc parsing layer, rồi test wrapper đó riêng.

## 11. So sánh hai implementation theo từng quyết định

| Quyết định | Bash | PowerShell 7+ |
| --- | --- | --- |
| Một file path | `$1` sau `"$#"` check. | `param([string]$InputFile)`. |
| Chống tách path có space | `"$input"` trong redirection. | `[IO.StreamReader]::new($InputFile,...)` nhận một string path. |
| Kiểm tra file thường | `[[ -f $input && -r $input ]]`. | `[IO.File]::Exists($InputFile)` và open. |
| Đọc từng dòng | `IFS= read -r row`. | `$reader.ReadLine()`. |
| Dòng cuối thiếu newline | `read ... || [[ -n $row ]]`. | `ReadLine()` trả dòng cuối. |
| CRLF | Bỏ một trailing CR sau `read`. | `StreamReader.ReadLine()` nhận CRLF. |
| Dòng trống | `[[ -z $row ]]`. | `$line.Length -eq 0`. |
| Comment | Pattern bắt đầu `#`. | `.StartsWith('#')`. |
| Validate ASCII record | Bash regex `[[ ... =~ ... ]]`. | .NET Regex.Match. |
| Chữ hoa/thường | `LC_ALL=C` + exact regex. | Regex mặc định phân biệt case và `-ceq`. |
| Tăng số đếm | `((todo += 1))`. | `$todo += 1`. |
| Lỗi dự kiến | `fail` in stderr, `exit n`. | `Fail-Work` in stderr, `exit n`. |
| Thành công | `printf ...` rồi `exit 0`. | `Console.Out.WriteLine` rồi `exit 0`. |
| Không in kết quả một phần | In sau vòng `while`. | In sau `try`/`finally`. |

Bảng này là **mapping theo quyết định thiết kế**, không phải từ điển “lệnh A = lệnh B”.

## 12. Tự chứng minh với fixture mẫu

Sau khi tạo `tasks work.txt`, chạy hai phiên **với cùng bytes file**:

Bash:

```bash
bash ./summarize-work.sh './tasks work.txt'
```

PowerShell:

```powershell
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 `
    -InputFile './tasks work.txt'
```

Expected:

```text
TOTAL=3 TODO=2 DONE=1
```

Nếu một phiên không có executable hoặc lỗi do host config, phân loại đó là **lỗi setup/test environment**, đừng vội sửa logic nghiệp vụ.

### 12.1. Không bắt buộc terminal phải hiển thị cùng một newline byte

Windows Console/PowerShell có thể dùng line terminator theo platform; Bash thường in LF. So **nội dung dòng**, count và exit code khi hợp đồng quy định logical line, đồng thời giữ stderr riêng.

### 12.2. Không dùng `Write-Host` làm output machine-readable

PowerShell `Write-Host` hướng tới hiển thị; trong các version có semantics stream khác. Mẫu chọn `[Console]::Out.WriteLine` để tạo đúng CLI stdout text; PowerShell-native function có thể lựa chọn output object nhưng phải xác định adapter khi xuất sang tools ngoài.

## 13. Bộ test input: từ hợp lệ đến lỗi

Mỗi ca dùng **một fixture riêng**:

| ID | File content (dòng logic) | Kỳ vọng |
| --- | --- | --- |
| T01 | File rỗng | `TOTAL=0 TODO=0 DONE=0`, exit 0. |
| T02 | Chỉ comment và dòng trống | Tất cả 0, exit 0. |
| T03 | `TODO|a` | `TOTAL=1 TODO=1 DONE=0`, exit 0. |
| T04 | `DONE|a` | `TOTAL=1 TODO=0 DONE=1`, exit 0. |
| T05 | `TODO|a`, `DONE|b`, `TODO|c` | `TOTAL=3 TODO=2 DONE=1`, exit 0. |
| T06 | Record hợp lệ, cuối file không có LF | Vẫn tính dòng cuối, exit 0. |
| T07 | File CRLF | Đếm giống bản LF, exit 0. |
| T08 | Path chứa khoảng trắng | Đếm đúng, exit 0. |
| T09 | Path chứa Unicode, nội dung ASCII | Đếm đúng nếu filesystem/launcher hỗ trợ, exit 0. |
| T10 | `WAIT|a` | `ERROR[FORMAT]: line 1`, exit 4. |
| T11 | `todo|a` | Format error, exit 4. |
| T12 | `TODO|` | Format error, exit 4. |
| T13 | `TODO|a|b` | Format error, exit 4. |
| T14 | `TODO|two words` | Format error, exit 4. |
| T15 | Một dòng chỉ spaces | Format error, exit 4. |
| T16 | Dòng 1 comment, dòng 2 `DONE|x`, dòng 3 sai | `ERROR[FORMAT]: line 3`, exit 4, stdout rỗng. |
| T17 | Không có file path | Usage error, exit 2. |
| T18 | File không tồn tại | IO error, exit 3. |
| T19 | Path trỏ directory | IO error, exit 3. |
| T20 | File không đọc được theo account | IO error nếu OS thực sự từ chối; không giả định mọi account/OS. |

Các ca ngoài hợp đồng nền (UTF-8 BOM, NUL, invalid UTF-8, CR-only) nên được **ghi là unsupported** chứ không đánh đồng với một PASS parity đã được bảo đảm.

## 14. Tạo các fixture lỗi mà không chạm production

Trong thư mục thử với Bash:

```bash
printf '%s\n' 'WAIT|a' > './case-bad-status.txt'
printf '%s\n' 'TODO|' > './case-empty-id.txt'
printf 'TODO|last-no-newline' > './case-no-final-lf.txt'
printf 'TODO|a\r\nDONE|b\r\n' > './case-crlf.txt'
printf '%s\n' 'TODO|a' 'bad-row' > './case-line-2.txt'
```

Đây là các thao tác **ghi đè tên file fixture cụ thể**. Chỉ chạy trong workspace của bài.

### 14.1. Kiểm tra bằng bytes khi cần

Trên Unix-like có utility `od`:

```sh
od -An -tx1 -N 64 ./case-crlf.txt
```

Các cặp `0D 0A` xác minh CRLF; `0A` là LF. Tool/option availability khác giữa GNU, BSD và BusyBox.

### 14.2. Không kiểm tra CRLF chỉ bằng editor

Một editor có thể render CRLF giống LF. Khi parity chỉ sai trên Linux container, kiểm tra bytes thực của file tại **điểm process đọc**, không chỉ file hiển thị ở máy developer.

## 15. Một test harness Bash cho bản Bash

Trong workspace thử, có thể tạo một script smoke test với helper sau:

```bash
#!/usr/bin/env bash
set -u

program=./summarize-work.sh
failures=0

run_case() {
    local name=$1 expected_status=$2 expected_stdout=$3
    shift 3

    local stdout
    local status

    if stdout=$(bash "$program" "$@" 2>/dev/null); then
        status=0
    else
        status=$?
    fi

    if [[ $status -ne $expected_status ||
          $stdout != "$expected_stdout" ]]; then
        printf 'FAIL %s exit=%s\n' "$name" "$status" >&2
        failures=$((failures + 1))
    else
        printf 'PASS %s\n' "$name"
    fi
}

run_case good 0 'TOTAL=3 TODO=2 DONE=1' './tasks work.txt'
run_case bad 4 '' './case-bad-status.txt'
run_case missing-file 3 '' './not-a-real-worklist.txt'
run_case no-argument 2 ''

if (( failures != 0 )); then
    printf 'FAILURES=%d\n' "$failures" >&2
    exit 1
fi

printf '%s\n' 'PASS: selected Bash behavior tests'
```

### 15.1. Đây mới là smoke test, không phải parity test

Helper trên **chưa so sánh** với bản PowerShell; nó chỉ xác minh một số kết quả Bash. Nó cũng bỏ stderr bằng `2>/dev/null`, vì vậy chưa assert message/category. Khi triển khai bộ test chính thức, capture **stdout và stderr riêng** bằng file tạm trong workspace sandbox, rồi so cả error line.

### 15.2. Vì sao dùng `if stdout=$(...)`?

Một test negative **dự kiến** child trả nonzero. Nếu chỉ dùng `set -e` và gọi lệnh trực tiếp, runner có thể thoát trước khi so status. Mẫu ghi status trong cả nhánh success/error.

### 15.3. Command substitution có thể bỏ trailing newline

`$(...)` bỏ trailing newline của output, nên phép so sánh này áp dụng cho **một dòng logic**, không chứng minh byte-for-byte equivalence. Để test bytes, dùng file binary capture và utility tương ứng.

## 16. Test harness PowerShell cho script PowerShell

Trong PowerShell 7+ mở tại workspace thử:

```powershell
$scriptPath = Join-Path (Get-Location).Path 'Summarize-Work.ps1'
$pwshPath = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source

$cases = @(
    @{ Name = 'good';     Path = './tasks work.txt';           Exit = 0 },
    @{ Name = 'bad';      Path = './case-bad-status.txt';      Exit = 4 },
    @{ Name = 'missing';  Path = './not-a-real-worklist.txt'; Exit = 3 }
)

foreach ($case in $cases) {
    $output = & $pwshPath -NoProfile -NonInteractive `
        -File $scriptPath -InputFile $case.Path

    $exitCode = $LASTEXITCODE

    if ($exitCode -ne $case.Exit) {
        throw ('FAIL {0}: expected {1}, got {2}' -f `
            $case.Name, $case.Exit, $exitCode)
    }

    if ($case.Exit -eq 0) {
        if (($output -join "`n") -cne 'TOTAL=3 TODO=2 DONE=1') {
            throw ('FAIL {0}: output mismatch' -f $case.Name)
        }
    }
    else {
        if (@($output).Count -gt 0) {
            throw ('FAIL {0}: unexpected stdout' -f $case.Name)
        }
    }

    'PASS {0} exit={1}' -f $case.Name, $exitCode
}
```

### 16.1. Giới hạn của test harness minh họa

- `$output` capture stdout text qua PowerShell pipeline; stderr được để riêng và **chưa assert**.
- Khi PowerShell native command trả nonzero, behavior error handling còn có thể phụ thuộc `$PSNativeCommandUseErrorActionPreference` và phiên bản; ở framework test thực tế cần cấu hình rõ.
- Mỗi fixture được test trong process con `pwsh -NoProfile` nên tránh phụ thuộc profile của terminal test.
- Nếu `Get-Command pwsh` tìm trúng một installation khác với target release, pin executable path trong test config.
- Test file không tồn tại không được trùng tên một file thật ngoài ý muốn; kiểm tra workspace test.

### 16.2. Cần thêm case không có tham số

Bản PowerShell dùng `param([string]$InputFile)`. Khi gọi `-File` không kèm `-InputFile`, validator chủ động trả usage 2. Bổ sung một ca spawn thiếu named argument và assert code 2 trong harness hoàn chỉnh.

## 17. Thiết kế một parity test thật sự

Một parity test phải đưa **cùng file input byte-level** cho hai implementations, rồi so kết quả theo hợp đồng:

```text
fixture bytes
    |
    +--> bash summarize-work.sh "file" ------+
    |                                         |
    +--> pwsh -File Summarize-Work.ps1 ... ---+--> comparator
                                              |
                                              +-- same semantic stdout?
                                              +-- same stderr category?
                                              +-- same exit status?
                                              +-- no unexpected file writes?
```

### 17.1. Không phải cứ hai chương trình đều exit 0 là PASS

Nếu Bash in `TOTAL=3 TODO=2 DONE=1` còn PowerShell in `TOTAL=4 TODO=2 DONE=2`, cả hai exit 0 vẫn **khác hành vi**.

### 17.2. Không chỉ so text in trên terminal

Một bên có thể in lỗi lên stdout, bên kia in lên stderr; người nhìn terminal thấy gần giống nhau, nhưng automation parse output sẽ khác.

### 17.3. Chọn normalization có chủ đích

Cho phép:

- Newline kết thúc `LF` vs `CRLF` nếu contract là một dòng logic.
- Hình thức command invocation khác nhau giữa Bash và PowerShell.

Không cho phép:

- Thay status khác 0 bằng status 0.
- Đổi `ERROR[FORMAT]` thành `ERROR[IO]`.
- Bỏ qua record invalid.
- Bỏ mất dòng cuối không có newline.
- Trim ID chưa được hợp đồng cho phép.

## 18. Bảng sai lầm khi dịch lệnh theo hình dạng

| Bash idiom | Cách dịch dễ sai | Điều cần bảo toàn |
| --- | --- | --- |
| `grep pattern file` | `Select-String` rồi đếm `.Count` ngay. | Dòng/record hợp lệ, regex semantics và output cardinality. |
| `wc -l file` | `Get-Content file | Measure-Object -Line`. | Có tính dòng cuối thiếu LF không? Newline trong field có ý nghĩa gì? |
| `for x in ...` | `foreach` mọi nơi. | Input là filenames, strings hay objects? |
| `printf '%s\n'` | `Write-Host`. | Stdout machine-readable, không thêm formatting. |
| `echo "$value"` | `Write-Output $value`. | Expansion, object enumeration, newline semantics. |
| `[ -z "$v" ]` | `if (!$v)`. | Null/empty/whitespace và truthiness khác nhau. |
| `set -e` | `$ErrorActionPreference='Stop'`. | Nonzero native exit vs PowerShell exception không tương đương. |
| `$?` | `$LASTEXITCODE`. | `$?` trong Bash là last pipeline status; PowerShell có semantics riêng. |
| `2>&1` | `2>&1` mà không xét stream types. | stdout/stderr phân biệt trước khi merge. |
| `"${args[@]}"` | Một string nối arguments. | Ranh giới argv, empty args, quote và Windows parser. |
| `./tool` | `tool` trong PowerShell. | PowerShell không mặc định tìm CWD theo tên trần. |
| `$(...)` | `$()` trong PowerShell. | Command substitution vs subexpression, object pipeline. |

Các ví dụ trên không cấm dùng `Select-String`, `Measure-Object` hoặc `Write-Output`. Chúng nhắc rằng **cùng hình dạng code chưa đủ chứng minh cùng hành vi**.

## 19. Shell pipeline là bytes/text, PowerShell pipeline thường là objects

Trong Bash/POSIX shell, pipeline thông thường truyền **byte streams** giữa các processes:

```bash
printf '%s\n' one two
```

PowerShell có pipeline object-oriented cho cmdlets và các rules chuyển text/bytes khi tương tác native programs.

### 19.1. Cùng một input, số phần tử có thể khác

`Get-Content` thường phát từng line object; `Get-Content -Raw` phát một string có thể chứa newline. `.Count` trên scalar/array chịu PowerShell enumeration semantics. Do đó `($content).Count` không phải bản dịch chung của `wc -l`.

### 19.2. Chỉ định tầng chuyển đổi

Nếu muốn ứng dụng PowerShell trả objects cho một caller PowerShell, đó là một API hợp lệ. Nhưng bài lab yêu cầu một **CLI text contract** được Bash hoặc tool khác parse, nên PowerShell script chủ động format text ASCII trước khi ghi stdout.

### 19.3. Native stdout redirection thay đổi theo PowerShell version

Windows PowerShell 5.1, PowerShell 7 và PowerShell 7.4+ có các khác biệt về encoding/redirection native bytes. Không dùng `>` rồi kết luận bytes file output giống Bash trên mọi engine.

## 20. Kiểu dữ liệu và so sánh: string trong shell khác object trong PowerShell

Trong Bash:

```bash
value=10
if [[ $value == 10 ]]; then
    printf '%s\n' 'text equals 10'
fi
```

Trong PowerShell:

```powershell
$value = '10'
if ($value -ceq '10') {
    'text equals 10'
}
```

Các ví dụ so sánh strings. Nếu chuyển sang so số, cần parse rõ:

- Bash arithmetic có quirks như số bắt đầu `0` có thể được hiểu base 8.
- PowerShell có numeric types và conversion rules.
- Locale, Unicode digits và overflow có thể ảnh hưởng input.
- Regex Bash và .NET không mặc định cùng set features.

Trong lab, ta chỉ đếm từ số 0 và dùng regex ASCII xác định, giảm khác biệt parsing.

## 21. Quoting: chuyển ý định giữ argument, không chuyển dấu nháy

Bash:

```bash
file='./tasks work.txt'
bash ./summarize-work.sh "$file"
```

PowerShell:

```powershell
$file = './tasks work.txt'
pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 -InputFile $file
```

Cả hai dùng **một string file path** ở boundary. Nhưng grammar của dấu nháy và expansion khác nhau.

### 21.1. Dấu nháy đơn

- Bash single quotes giữ phần lớn ký tự literal và không chèn trực tiếp một apostrophe vào cặp quotes đó.
- PowerShell single-quoted string dùng hai apostrophes `''` để biểu diễn một apostrophe literal.
- CMD không coi single quotes là quoting syntax tương đương.

### 21.2. Dấu nháy kép

- Bash double quotes vẫn cho phép variable/command expansion, đồng thời hạn chế word splitting/globbing theo context.
- PowerShell double quotes cho phép `$var`, `$()` expansion và dùng backtick escaping.
- CMD dùng các quy tắc `%VAR%`, `!VAR!`, `^`, double quotes và parser riêng.

Không đem `\"` từ JSON/Bash vào PowerShell hoặc CMD rồi mặc định an toàn.

### 21.3. Tên file chứa dấu `-` ở đầu

Đối với native tool, một string bắt đầu bằng `-` có thể bị hiểu là option dù đã quote đúng. Nếu CLI hỗ trợ `--`, dùng marker end-of-options theo tài liệu tool; nếu không, dùng relative/absolute path hoặc API phù hợp. Đây là **option injection**, khác shell injection.

## 22. Đường dẫn và thư mục làm việc: behavior cần test riêng

Một script lấy file bằng `./tasks work.txt` sẽ đọc dựa trên **current working directory** của process, không nhất thiết thư mục chứa script.

Bash:

```bash
pwd
printf 'script arg0=%s\n' "$0"
```

PowerShell:

```powershell
Get-Location
$PSScriptRoot
$PSCommandPath
```

`$PSScriptRoot` liên quan thư mục script; `Get-Location` là vị trí hiện tại. Hai nơi có thể khác nhau.

### 22.1. Không lén `cd` trong bản port

Nếu Bash script cũ đọc relative input từ caller CWD, còn bản PowerShell mới tự đổi location sang `$PSScriptRoot`, hai chương trình không còn cùng hợp đồng. Có thể muốn chuyển contract sang “relative to script directory”, nhưng đó là **thay đổi behavior có chủ đích** và phải cập nhật tests.

### 22.2. Windows paths và Unix paths

Windows có drive letters, UNC, backslash và reparse points; Unix có `/`, symlinks và case sensitivity khác. Nếu cả hai implementations chạy trên **cùng Linux host**, so được nhiều đường dẫn giống nhau; khi khác OS, nên so **cùng nội dung fixture** tại đường dẫn hợp lệ của từng OS, không bắt path bytes giống nhau.

### 22.3. `Test-Path -Path` và wildcard expansion

Trong PowerShell, `-Path` của một số cmdlets có wildcard semantics; khi cần path literal, ưu tiên `-LiteralPath` nếu API hỗ trợ. `.NET File.Exists` và `StreamReader` nhận string path không phải PowerShell wildcard glob.

## 23. Encoding và CRLF: giống ý nghĩa chưa chắc giống bytes

Trong mẫu Bash, `read` xử lý dòng theo LF rồi script bỏ một CR cuối dòng. Trong PowerShell, `StreamReader.ReadLine()` xử lý CR, LF và CRLF theo rules .NET.

### 23.1. Giới hạn chính thức của lab

Hỗ trợ file ASCII UTF-8 không BOM, dùng LF hoặc CRLF. Không khẳng định parity với file **chỉ dùng CR**, BOM, arbitrary binary hay invalid UTF-8. PS strict decoder có thể báo rõ invalid UTF-8, còn Bash line reader hoạt động ở byte/string shell context; nếu định mở rộng format, phải viết thêm một lớp validation bytes cho cả hai.

### 23.2. Dòng cuối không có newline

Bash cần nhánh `|| [[ -n $row ]]`; .NET `ReadLine()` vẫn trả dòng cuối. Cả hai chương trình phải xử lý T06 như một record.

### 23.3. BOM có thể tạo khác biệt

Nếu file bắt đầu `EF BB BF`, shell Bash có thể nhìn ký tự này ở đầu record/comment; một text reader PowerShell/.NET có thể phát hiện hoặc xử lý BOM theo constructor/API. Đừng đưa BOM vào fixture và vô tình tuyên bố hai implementations khác nhau hoặc giống nhau khi format chưa hỗ trợ nó.

### 23.4. Unicode file path khác nội dung Unicode

Một file tên `Báo cáo việc.txt` vẫn có thể chứa record ASCII. Kiểm thử tên path ở cả hai OS/launcher mà không cần mở rộng text parser ngay tới normalization, code pages hoặc case-folding.

## 24. `exit`, `$?`, `$LASTEXITCODE` và lỗi pipeline

Bash:

```bash
bash ./summarize-work.sh './tasks work.txt'
status=$?
printf 'status=%s\n' "$status"
```

PowerShell:

```powershell
& pwsh -NoProfile -NonInteractive -File ./Summarize-Work.ps1 `
    -InputFile './tasks work.txt'

$status = $LASTEXITCODE
"status=$status"
```

Trong Bash, `$?` là exit status của command/pipeline vừa chạy. Trong PowerShell, `$LASTEXITCODE` liên quan native executables và các invocation phù hợp; `$?` biểu thị success của **PowerShell command/pipeline** với semantics khác.

### 24.1. Capture status ngay

Nếu chạy thêm `printf` hoặc `Write-Output`, last-command status đã có thể thay. Lấy status **ngay sau process cần kiểm tra**, không sau một lệnh format output.

### 24.2. Pipeline có thể che exit code

Trong shell POSIX thông thường:

```sh
# KHÔNG dùng làm test exit code của script:
# bash ./summarize-work.sh missing.txt | cat
```

Pipeline status mặc định thường là status lệnh cuối. Bash `set -o pipefail` có thể thay behavior, nhưng PowerShell pipeline/native error handling không giống hoàn toàn.

### 24.3. ErrorActionPreference không phải pipefail

`$ErrorActionPreference='Stop'` điều khiển PowerShell errors theo các rules riêng. Không tự biến mọi native exit code khác 0 thành terminating exception ở mọi PowerShell version. Trong lab, script **tự exit** các mã đã quy định; test **kiểm tra `$LASTEXITCODE`** khi gọi child `pwsh`.

## 25. Lỗi một thành phần vs lỗi nghiệp vụ

Hai implementation có thể báo lỗi vì những tầng khác nhau:

```text
Launcher: pwsh không tồn tại        -> setup failure
PowerShell parser không hiểu code   -> compile/parse failure
File không tồn tại                  -> ERROR[IO], code 3
Dòng "WAIT|a"                       -> ERROR[FORMAT], code 4
Tổng kết đúng                       -> exit 0
```

Khi một runtime chưa khởi động được, đừng cố bắt output đó khớp `ERROR[IO]` của script. Phải xác định **tầng nào đã chạy**.

### 25.1. Fail-before-output

Một bản port sai có thể in một phần tổng kết trước khi gặp lỗi định dạng. Contract cấm điều đó. Kiểm thử cả **stdout rỗng trên case invalid**.

### 25.2. Diagnostics không được thành dữ liệu

Nếu PowerShell script in câu "processing..." lên stdout trước JSON/text report, CI có thể đọc lỗi. Đưa progress diagnostics vào stderr hoặc logger riêng theo policy; đừng trộn với stdout dùng làm giao thức máy.

## 26. Các trường hợp cần so thêm: biến môi trường

Lab chính không cần secret và không dùng environment variables để quyết định nghiệp vụ; đây là cách giữ một thí nghiệm rõ nguồn input.

Khi port công việc thực có:

```text
APP_MODE
APP_TOKEN
DATA_DIR
PATH
```

cần xác định:

- Missing và present-empty có khác nhau không?
- Có default khi nào?
- Có giữ secret trong logs?
- Parent/CI cấp biến cho child ra sao?
- Có startup files/profile sửa env không?
- Biến chỉ nằm trong Bash shell hay đã `export`?
- PowerShell `$env:APP_MODE` có khác `$APP_MODE` không?

### 26.1. POSIX Bash

```bash
if [[ ${APP_MODE+x} ]]; then
    printf '%s\n' 'APP_MODE is set (may be empty)'
fi
```

`export APP_MODE` ảnh hưởng environment của các child mới. Một biến shell chưa export **không tự đến** child `pwsh`.

### 26.2. PowerShell

```powershell
$env:APP_MODE
```

Trong PowerShell, `$APP_MODE` là một PowerShell variable khác. Quy tắc `empty`/`null` của environment provider còn phụ thuộc engine/OS version. Không giả định giống POSIX `${VAR+x}` trên mọi runtime.

### 26.3. Child không thay parent

Một script PowerShell được khởi chạy như process con có thể sửa `$env:APP_MODE` của chính nó mà không sửa Bash parent. Ngược lại, script Bash child cũng không thể tự sửa environment của PowerShell parent.

## 27. Nếu công việc gọi một executable native khác

Giả sử yêu cầu thêm: sau khi đếm, gọi một tool đáng tin để upload report. Lúc đó cần bổ sung các hợp đồng mới:

1. Executable path phải xác minh rõ, tránh `PATH` hijacking.
2. Truyền arguments thành phần tử, không ghép command string.
3. Empty args và literal quotes cần test trên PowerShell/Windows.
4. CWD, environment, stderr và timeout phải rõ.
5. Native exit status khác 0 phải làm job fail theo policy.
6. Retry phải xét idempotence để không upload trùng.
7. Không thử trên endpoint production với dữ liệu lab.

### 27.1. Bash array

```bash
args=(--input "$input" --mode test)
# "/trusted/path/tool" "${args[@]}"
```

### 27.2. PowerShell argument array

```powershell
$arguments = @('--input', $InputFile, '--mode', 'test')
# & $trustedTool @arguments
```

**Không suy rằng mọi `.exe`, `.cmd`, `.bat` nhận arguments giống nhau** khi PowerShell chạy trên Windows. PowerShell 7.3+ cải thiện native argument passing; Windows PowerShell 5.1 và CMD parser khác. Cần dùng argv inspector trong môi trường test nếu truyền quotes/backslashes/empty strings.

## 28. Trường hợp làm biến đổi hành vi dù output trông đúng

Các sai lệch thường bị bỏ sót:

- Bash có `LC_ALL=C`, PowerShell regex dùng Unicode mặc định, khiến `\d` hoặc case-fold khác.
- Bash `grep -c` đếm **dòng match**, PowerShell `.Count` có thể đếm **match objects**.
- Bash bỏ dòng cuối không có LF khi dùng `read` thiếu nhánh `||`.
- PowerShell `Get-Content`/`Out-File` thay encoding hoặc BOM so với bản cũ.
- Bash xử lý relative path theo CWD, PowerShell chuyển sang `$PSScriptRoot`.
- Bản PowerShell in một object kèm formatted headers, không phải một dòng CLI.
- Bash test dùng `set -e` và pipeline che mã lỗi.
- PowerShell `$ErrorActionPreference='Stop'` không catch native exit code như tưởng.
- Bash bỏ `-r`, khiến backslash trong dữ liệu bị xử lý.
- PowerShell dùng `-match` không case-sensitive mặc định khi spec yêu cầu chữ hoa.
- Một bản `Trim()` spaces còn bản kia báo invalid.
- Một bản bỏ qua duplicate IDs còn bản kia tính cả hai.

**Mọi sai lệch trên phải được phán quyết theo hợp đồng và test**, không dựa vào việc tác giả thích syntax nào.

## 29. Đọc file và lỗi I/O: khi cần nâng cấp production

Bản lab giả định regular files nhỏ và không bị thay trong lúc đọc. Ở production, cần cân nhắc:

- Kiểm tra/sandbox user-controlled paths.
- File permissions, symlinks, reparse points.
- Rủi ro thay file giữa `Exists`/`-f` và open.
- Quy định dung lượng tối đa.
- Xử lý read errors mid-stream.
- Encoding strictness.
- Timeout/resource quota.
- Không mở file đặc biệt/device/pipe khi chỉ muốn regular file.
- Bảo toàn nguyên trạng input, không sửa in-place.

### 29.1. Không cần biến lab thành file validator hoàn chỉnh ngay

Mục tiêu hiện tại là **quan sát sự khác biệt giữa hai ngôn ngữ**. Với phạm vi test rõ ràng, không cần xây một binary parser phức tạp. Khi yêu cầu đổi sang arbitrary UTF-8/JSON/CSV hoặc file lớn, cập nhật contract và test trước rồi mới sửa implementation.

### 29.2. “Đúng path” chưa là “trusted path”

Một absolute path vẫn có thể trỏ qua symlink tới nơi không tin cậy. Với tools privileged, cần kiểm soát quyền của file và mọi thư mục cha, không chỉ gọi `Test-Path`.

## 30. Khi nào không nên chuyển từng dòng?

Một số Bash scripts thực chất là tập các lệnh Unix tools (`awk`, `sed`, `find`, `xargs`) và assumptions của GNU coreutils. PowerShell có object pipeline, cmdlets và APIs riêng; viết lại theo hành vi có thể **đơn giản và chính xác hơn**.

Cũng có trường hợp chỉ nên giữ một implementation:

- Cả hai OS đều có runtime chung đáng tin.
- Bộ test quá lớn để duy trì hai bản.
- Input/output contract yêu cầu byte processing khó diễn đạt bằng shell.
- Cần transactional filesystem operations hoặc parse JSON/CSV chặt.
- Một phần nghiệp vụ nên đặt trong library/app thay vì shell.

**Porting không phải nghĩa vụ phải nhân đôi mọi câu lệnh bằng mọi giá.** Đôi khi cách tốt nhất là trích nghiệp vụ thành chương trình độc lập và để Bash/PowerShell làm launcher mỏng.

## 31. Một bảng mapping hữu ích khi code review

| Câu hỏi hành vi | Bash cần kiểm tra | PowerShell cần kiểm tra |
| --- | --- | --- |
| Có đúng một path không? | `"$#"`, `"$1"`. | Parameter binding/`$args`. |
| Có giữ spaces trong path? | Quote mọi variable expansion ở boundary. | String argument, `-LiteralPath` hoặc API path literal. |
| Có đọc đúng last line? | `read` + nhánh EOF. | `ReadLine`/`Get-Content` semantics. |
| Regex có full-match? | `^...$` + locale. | `\A...\z`, RegexOptions/case rules. |
| Blank/whitespace khác nhau? | `-z` vs character-class validation. | Length vs IsNullOrWhiteSpace. |
| Có in đúng một dòng? | `printf`. | Console stdout hoặc output serializer rõ. |
| Có phân biệt stderr? | `>&2`. | Console.Error/PowerShell error stream policy. |
| Có exit nonzero? | `exit n`, `$?`. | `exit n`, `$LASTEXITCODE`. |
| Pipeline có che lỗi? | Shell pipeline/pipefail. | Native exit/PowerShell preference. |
| File bytes có giống nhau? | `od`/byte-aware utility. | File.ReadAllBytes/Format-Hex theo version. |
| Startup có ảnh hưởng? | `.bashrc`, `BASH_ENV` theo mode. | `$PROFILE`, `-NoProfile`. |
| CWD có tương đương? | `pwd`. | `Get-Location`. |
| Có secrets trong logs? | `set -x`, `env`, argument trace. | Verbose/transcript, env/command logging. |

## 32. CI matrix để chứng minh parity trên hệ thật

Một matrix hợp lý (tùy hệ được hỗ trợ):

| Runner | Bash | PowerShell | Fixture bytes |
| --- | --- | --- | --- |
| Ubuntu/Linux | System Bash hoặc pinned Bash | PowerShell 7+ được cài/pin | Cùng file từ repository. |
| Windows | Git Bash hoặc WSL với rõ runtime | `pwsh.exe` 7+ | File checkout được xác minh encoding/newline. |
| macOS | Bash 3.2 hoặc bản khác được chỉ rõ | PowerShell 7+ nếu có | Fixture LF/CRLF theo policy. |
| Linux container | `/bin/bash` nếu image có | `pwsh` nếu image có | Test trong đúng image. |

### 32.1. Không suy từ green test chỉ trên một máy

Nếu Ubuntu PASS nhưng Windows chưa chạy, trạng thái đúng là **PASS trên Ubuntu; Windows chưa xác minh**. Không báo “cross-platform complete”.

### 32.2. Kiểm tra checkout line endings

Git `core.autocrlf`, `.gitattributes` và editor settings có thể khiến file script hoặc fixture có CRLF trên Windows. Unix shebang như `#!/usr/bin/env bash` cần LF khi chạy trực tiếp trên Linux.

Mẫu gọi `bash script.sh` có thể bypass interpreter selection từ shebang, nhưng **CRLF bên trong script vẫn có thể làm Bash parser lỗi**. Dùng policy repo phù hợp khi porting nghiêm túc.

### 32.3. Không chạy test privileged với untrusted PR code

Khi CI test PR chưa tin cậy, không cấp deploy tokens hoặc privileged runner. PATH và tool resolution phải được kiểm soát để không chạy fake `bash`/`pwsh` từ workspace.

## 33. Thêm assertions về stderr và status

Smoke tests ở phần 15–16 chỉ là bước đầu. Bộ regression chính thức nên kiểm tra:

- Exit code bằng chính số `0/2/3/4`.
- Stdout có đúng 1 dòng ở success, 0 ở error.
- Stderr rỗng ở success.
- Stderr có đúng error identifier/line ở error.
- Không có partial summary khi row lỗi.
- Không có file nào ngoài fixture được tạo/sửa.
- Không có token hoặc path bí mật xuất log.
- Không bị treo/hỏi input tương tác.

### 33.1. So chuẩn hóa newline, không loại mọi whitespace

Nếu contract là dòng ASCII, có thể chuẩn hóa một newline kết thúc `\r\n` hoặc `\n`. **Không dùng `Trim()` toàn bộ output** vì nó sẽ che trường hợp xuất thêm spaces trái hợp đồng.

### 33.2. Không chỉ dùng grep “có chứa TOTAL”

Nếu output là:

```text
debug: read tasks
TOTAL=3 TODO=2 DONE=1
```

việc grep thấy `TOTAL=` không chứng minh output contract PASS. Phải assert **chính xác một dòng hợp lệ**.

## 34. Các cách gọi không tương đương

| Người gọi | Ví dụ | Mối quan tâm |
| --- | --- | --- |
| Bash shell | `bash ./summarize-work.sh "./tasks work.txt"` | Parser Bash chọn arguments. |
| PowerShell shell | `pwsh -File ./Summarize-Work.ps1 -InputFile './tasks work.txt'` | PowerShell named parameter. |
| CMD | `pwsh.exe -NoProfile -File ".\Summarize-Work.ps1" -InputFile "tasks work.txt"` | CMD quoting và Windows paths. |
| Scheduler | Action executable + arguments + working directory. | CWD, profile, user, env. |
| SSH remote | Server-shell command string. | Local/remote parser layers. |
| CI step | Runner shell spec. | Shell version, `-e`, PATH, env. |
| Docker exec form | Argument array trực tiếp. | Không tự thêm shell parser. |

### 34.1. Không dùng shell string khi API cho phép argv array

Trong Python/Node/.NET process APIs, truyền executable + argument list tách phần tử thường giảm shell injection so với `shell=True`/`sh -c`/`cmd /c` với input ghép chuỗi. Nhưng **nếu executable chỉ là tên trần**, còn có rủi ro PATH lookup; `shell=False` không xác minh binary identity.

### 34.2. CLI adapter cần được test riêng

Nếu CI muốn gọi cả hai implementations qua một interface chung, hãy viết một wrapper với contract rõ và test **wrapper → script**. Đừng vô tình thay kết quả do quoting hai lớp.

## 35. Trường hợp PowerShell native invocation trên Windows

PowerShell 7.3+ hỗ trợ cơ chế native argument passing cải tiến và các chế độ theo OS/version, ví dụ `$PSNativeCommandArgumentPassing`. Windows PowerShell 5.1 có behavior legacy.

Trong lab, `pwsh -File ... -InputFile ...` nhận một path đơn giản. Khi mở rộng sang file có literal quotes, empty strings, `!`, `%`, trailing backslashes hoặc `.cmd` wrapper, phải dùng **argv inspector** ở OS mục tiêu để kiểm tra child thực nhận gì.

### 35.1. `Start-Process -ArgumentList` không phải phép chứng minh chung

Một argument list truyền cho cmdlet có thể được xử lý thành command line string theo các phiên bản/đường thực thi khác nhau. Không mặc định nó bảo toàn mọi ranh giới giống `.NET ProcessStartInfo.ArgumentList`.

### 35.2. PowerShell không tìm CWD bằng tên trần như CMD

Trong PowerShell, chạy một executable/script trong current directory thường cần `./tool` hoặc `.\tool.exe`; CMD có rules khác. Khi thay launcher, kiểm tra **đúng executable** đã được chọn, không chỉ lệnh chạy thành công.

## 36. Quản lý lỗi và exceptions khi porting

Bash script thường kiểm tra status của lệnh:

```bash
if some_command; then
    printf '%s\n' success
else
    status=$?
    printf 'ERROR: command exit=%s\n' "$status" >&2
fi
```

PowerShell cmdlet có thể phát nonterminating error, terminating exception, hoặc native executable có `$LASTEXITCODE`:

```powershell
try {
    # Invoke a trusted cmdlet/API.
    # Check return values and expected outcomes.
}
catch {
    [Console]::Error.WriteLine('ERROR: operation failed')
    exit 1
}
```

### 36.1. Một bản port cần bảng lỗi

Tạo bảng:

| Nguyên nhân | Bash behavior | PowerShell behavior | Kỳ vọng chung |
| --- | --- | --- | --- |
| Input invalid | `fail FORMAT 4`. | `Fail-Work FORMAT 4`. | Như nhau. |
| File missing | `-f` fail. | File.Exists false. | IO 3. |
| Read permission failure | `-r`/open fail. | .NET IOException/UnauthorizedAccess. | IO 3 trong phạm vi thử. |
| Error không dự kiến | Có thể có shell/native diagnostics. | Có thể throw. | Fail nonzero, điều tra; không báo success. |

### 36.2. Không catch mọi thứ rồi `exit 0`

Điều này biến lỗi thật thành job thành công. Với error không thuộc contract, có thể fail với code khác và log được bảo vệ; không giả vờ rằng mọi lỗi là “input format”.

## 37. Khi dữ liệu đầu vào là JSON hoặc CSV

Bài chọn format `STATUS|ID` đơn giản để tập trung vào portability. Trong sản phẩm, nếu dữ liệu là JSON/CSV:

- Dùng parser theo format, không split dòng tùy tiện.
- CSV có thể chứa quoted fields với newline.
- JSON escaping khác shell quoting.
- Input bytes và BOM/encoding phải được định nghĩa.
- Output schema/type/ordering phải được test.
- PowerShell `Import-Csv`/`ConvertFrom-Json` có behavior/version riêng; Bash thường cần tool ngoài được tin cậy.

Khi chuyển một pipeline JSON/CSV, **đổi format parser là một thay đổi kiến trúc**, không chỉ thay `grep` bằng `Select-String`.

## 38. Làm sao biết bản port có thực sự giữ behavior?

Một **behavioral equivalence report** tốt có thể ghi:

| Hạng mục | Bash | PowerShell | Trạng thái |
| --- | --- | --- | --- |
| T05: 3 records | `TOTAL=3 TODO=2 DONE=1` | Cùng một dòng logic | PASS nếu đã chạy và so. |
| T06: no final LF | Counts đúng | Counts đúng | PASS nếu đã chạy và so. |
| T07: CRLF | Counts đúng | Counts đúng | PASS nếu đã chạy và so. |
| T13: `TODO|a|b` | FORMAT 4 | FORMAT 4 | PASS nếu đã chạy và so. |
| T17: missing path | USAGE 2 | USAGE 2 | PASS nếu đã chạy và so. |
| Path Unicode | Đã chạy hoặc N/A | Đã chạy hoặc N/A | Theo environment thực. |
| Unsupported bytes | Ngoài contract | Ngoài contract | N/A, không ghi PASS. |

**Quan trọng:** bảng trên là **mẫu báo cáo**. Chỉ đánh dấu PASS sau khi có log/status từ test execution thực, không dựa vào việc đọc code rồi dự đoán.

## 39. Quy trình review một thay đổi porting

```mermaid
flowchart TD
    A["Đọc hành vi Bash hiện có"] --> B["Viết contract input/output/error"]
    B --> C["Chọn fixtures và edge cases"]
    C --> D["Bản Bash làm baseline qua test"]
    D --> E["Viết bản PowerShell theo contract"]
    E --> F["Chạy hai runtime cùng fixture"]
    F --> G{"Status, output, side effects khớp?"}
    G -->|"Không"| H["Phân loại: parser, argv, I/O, env, launcher"]
    H --> E
    G -->|"Có"| I["CI matrix và regression"]
```

### 39.1. Không dùng “bản Bash cũ luôn đúng” làm giả định tuyệt đối

Nếu bản Bash có bug (bỏ dòng cuối, nuốt lỗi pipeline), mục tiêu porting có thể là **sửa hợp đồng** chứ không cố bảo tồn bug. Nhưng quyết định ấy phải có chủ sở hữu, được mô tả rõ và regression tests cập nhật.

### 39.2. Có thể dùng golden test cho output nhỏ

Lưu expected stdout/stderr/exit trong fixtures hoặc test framework. Golden files giúp review thay đổi, nhưng phải nêu normalization/encoding trước khi so bytes.

## 40. Lab mở rộng: thay đổi hợp đồng với `WARN` hoặc `SKIP`

Tưởng tượng nghiệp vụ cần thêm trạng thái `BLOCKED`:

```text
BLOCKED|delta-4
```

Trước khi sửa code:

1. Quyết định `TOTAL` có tính BLOCKED không.
2. Output schema thêm `BLOCKED=n` hay giữ nguyên?
3. Có ảnh hưởng consumers đọc `TOTAL TODO DONE` không?
4. Giá trị `BLOCKED` phân biệt case không?
5. Các rows cũ có giữ kết quả trước kia?
6. Nên cập nhật hai bản trong cùng PR với test matrix?
7. Có thể dùng một implementation chung thay hai bản không?

Đây là bài luyện **contract-first change**, không chỉ thêm một nhánh `case`/`switch`.

## 41. Lab mở rộng: output JSON machine-readable

Nếu yêu cầu output JSON:

```json
{"total":3,"todo":2,"done":1}
```

- PowerShell có `ConvertTo-Json` nhưng ordering/format/version cần xác định.
- Bash không có JSON serializer chuẩn; muốn output an toàn với arbitrary strings nên dùng thư viện/tool chuyên dụng, không nối text tùy tiện.
- Cần quyết định keys, types (numbers vs strings), encoding UTF-8 và newline policy.
- So JSON theo **parsed data structure** khi key order không là contract, không chỉ so raw text.

Với ba số không âm, output text của lab cố ý đơn giản hơn; JSON là một **thay đổi giao thức có chủ đích**.

## 42. Lab mở rộng: hỗ trợ UTF-8 Unicode IDs

Nếu muốn:

```text
TODO|Báo-cáo
```

phải định nghĩa thêm:

1. Unicode normalization (NFC/NFD?).
2. Ký tự nào được chấp nhận trong ID.
3. Case sensitivity/case folding.
4. Regex engine của Bash có hỗ trợ chính xác không dưới locale/OS?
5. PowerShell/.NET regex `\w`, Unicode categories và normalization.
6. UTF-8 strict decoder ở cả hai bên.
7. Output/log encoding và terminal.
8. Filenames có thể chứa CR/LF hoặc ký tự ẩn không?

Một cách thiết kế tốt hơn là **tách parser Unicode thành thư viện dùng chung** hoặc dùng format dữ liệu có schema, thay vì cố “nới regex” một cách tùy tiện ở hai shells.

## 43. Lab mở rộng: yêu cầu idempotence khi ghi report

Bản hiện tại không ghi file, nên không có vấn đề ghi trùng. Nếu thêm `--output report.txt`, cần xác định:

- Ghi đè hay append?
- Có tạo directory không?
- Nếu format error giữa file, có để lại partial output không?
- Có ghi qua temporary file rồi atomic replace không?
- Symlink/race/permissions?
- Encoding và newline output là gì?
- File hash có ổn định sau hai lần chạy không?
- Windows và Unix file locking/rename semantics có khác không?

**Kết quả cùng text chưa đủ chứng minh parity khi đã có side effects.** Cần test trạng thái filesystem trước/sau.

## 44. Chẩn đoán tình huống A: Bash đúng, PowerShell đếm dư

**Triệu chứng:** input có ba record, Bash báo TOTAL=3, PowerShell báo TOTAL=4.

Giả thuyết:

- Bản PowerShell đếm comment.
- `Get-Content` trả phần tử rỗng cuối cùng theo cách xử lý khác.
- Regex PowerShell chấp nhận case/whitespace khác.
- Tệp thực PowerShell đọc **không giống bytes** mà Bash đọc.
- CWD khác làm hai chương trình mở hai file trùng tên.

Runbook: xác định path và hash bytes, số dòng logic, record filter, output của parser với dữ liệu giả, rồi sửa đúng tầng.

## 45. Chẩn đoán tình huống B: Windows chỉ lỗi với path có space

Một job gọi:

```text
C:\Work Files\tasks work.txt
```

Bash chạy trong WSL, PowerShell chạy Windows. Hai môi trường có **path namespaces khác nhau**; không thể chỉ quote đường dẫn Windows rồi kỳ vọng Bash WSL mở được path ấy.

Kiểm tra:

- Shell nào đang parse?
- Path thuộc Windows hay Linux filesystem?
- Có conversion/mount mapping hay không?
- Là một argument hay bị tách?
- File bytes thật ở mỗi vị trí có giống nhau không?
- Có thể đặt fixture trên filesystem/mount mà cả hai cùng truy cập một cách có chủ đích không?

Quoting chỉ bảo toàn ranh giới argument, **không dịch đường dẫn giữa hai OS**.

## 46. Chẩn đoán tình huống C: job xanh dù script lỗi

Một pipeline:

```sh
# Dạng dễ che lỗi:
# bash ./summarize-work.sh missing.txt | cat
```

Nếu chỉ kiểm tra status cuối pipeline trong shell không có pipefail, command cuối thành công có thể che Bash script exit 3.

Trong PowerShell, native command exit 3 không nhất thiết tạo exception theo cách một cmdlet terminating error làm. Cần capture `$LASTEXITCODE` trước khi pipeline/format khác thay context.

Đổi giải pháp từ “luôn bật một flag toàn hệ” sang **đặt assertion ở đúng process boundary**.

## 47. Chẩn đoán tình huống D: BOM/CRLF làm hỏng Bash

Một checkout Windows lưu script `.sh` với CRLF hoặc UTF-8 BOM. Khi chạy trực tiếp bằng shebang trên Linux, có thể báo `bad interpreter` hoặc tên `bash\r`.

Đây là lỗi **source file bytes / interpreter lookup**, không phải logic đếm TODO. Kiểm tra `#!` ở hai byte đầu, CRLF của script, executable bit và interpreter path; không sửa bằng `chmod -R 777`.

Fixture worklist CRLF lại **được hỗ trợ** theo hợp đồng bài: phân biệt line endings **của script** và **của dữ liệu**.

## 48. Chẩn đoán tình huống E: PowerShell log thêm object formatting

Một tác giả thay output bằng:

```powershell
[pscustomobject]@{
    Total = $total
    Todo  = $todo
    Done  = $doneCount
}
```

Khi tương tác, màn hình có thể hiển thị bảng; trong một PowerShell pipeline khác, output là object. Đó là một API tốt cho PowerShell-native consumers, nhưng **không còn là stdout text contract `TOTAL=...`** khi gọi từ CLI wrapper cần parse một dòng.

Có thể thêm adapter serialize rõ, hoặc thay contract để consumers hiểu JSON/object. Không nên tuyên bố tương đương chỉ vì cùng ba con số.

## 49. Checklist trước khi kết luận porting hoàn tất

- [ ] Có đặc tả **hành vi**, không chỉ danh sách lệnh tương ứng?
- [ ] Có ghi input format, encoding, newline và giới hạn hỗ trợ?
- [ ] Có xác định shell/engine version thực?
- [ ] Đã giữ đúng path/argument boundary cho file có spaces?
- [ ] Có kiểm tra relative path dựa trên cùng CWD policy?
- [ ] Có phân biệt case/regex và whitespace theo contract?
- [ ] Có xử lý dòng cuối không có LF?
- [ ] Có test CRLF/LF?
- [ ] Có từ chối malformed record, không im lặng bỏ qua?
- [ ] Có kiểm tra duplicates theo quy tắc đã định?
- [ ] Có kiểm tra output đúng **một dòng**?
- [ ] Có kiểm tra stderr rỗng khi success?
- [ ] Có kiểm tra stdout rỗng khi error?
- [ ] Có error identifiers và exit codes ổn định?
- [ ] Có capture exit code ngay sau process?
- [ ] Có tránh pipeline che lỗi?
- [ ] Có kiểm tra profile/startup và inherited environment?
- [ ] Có kiểm tra đường dẫn executable và PATH trust?
- [ ] Có test Bash 3.2+ và PowerShell 7+ theo target?
- [ ] Có phân biệt Windows PowerShell 5.1 với PowerShell 7?
- [ ] Có test trên OS/runner thực, không chỉ đọc code?
- [ ] Có tránh in secrets hoặc dump environment?
- [ ] Có ghi rõ unsupported inputs thay vì đánh dấu PASS?
- [ ] Có regression tests và mẫu báo cáo parity?
- [ ] Nếu có side effects, đã test trạng thái trước/sau và idempotence?

## 50. Bài thực hành A–Z

### Bài A — Viết contract độc lập với shell

Không nhìn source code, hãy viết contract cho Worklist summary: input hợp lệ, output thành công, 3 nhóm lỗi, exit codes, side effects. Nêu rõ điều gì là **behavior** và điều gì chỉ là cách implementation.

### Bài B — Đọc dữ liệu mẫu

Cho các dòng `TODO|a`, `DONE|b`, `TODO|c`, comment và blank line, dự đoán ba bộ đếm. Nếu thay thứ tự dòng hợp lệ, tổng kết có đổi không?

### Bài C — Dòng cuối thiếu newline

Dùng một fixture có đúng `TODO|last` không có LF cuối. Vì sao vòng `while read` Bash đơn giản có thể bỏ record ấy? `.NET ReadLine()` có xử lý khác không?

### Bài D — File CRLF

Tạo cùng record content ở LF và CRLF. Chỉ ra bước Bash bỏ `\r` và behavior của PowerShell `ReadLine`. Dùng hex để xác minh bytes thay vì xem editor.

### Bài E — File có Unicode trong tên

Đặt file là `Báo cáo việc.txt` nhưng nội dung record ASCII. Tách rủi ro path quoting, filesystem support và text encoding của content.

### Bài F — Spaces trong path

Trong Bash, bỏ dấu quote quanh `"$input"` ở vị trí gọi file. Điều gì có thể xảy ra? Trong PowerShell, vì sao truyền `$InputFile` vào `.NET API` không tương đương nối vào `Invoke-Expression`?

### Bài G — Regex phân biệt case

Vì sao `todo|a` phải lỗi? Regex Bash trong `LC_ALL=C` và .NET Regex.Match xử lý case ra sao? Nếu PowerShell dùng `-match` thông thường, cần xét flag gì?

### Bài H — Record có pipe thứ hai

`TODO|a|b` có nên được split rồi lấy hai field đầu và bỏ field thứ ba? Theo contract, kết quả là gì?

### Bài I — Dòng chỉ spaces

Dòng `"   "` khác blank line như thế nào? Nếu một implementation gọi `Trim()`, behavior thay đổi ở ca nào?

### Bài J — Duplicate ID

`TODO|a` xuất hiện hai lần. Theo contract, tổng kết phải tăng bao nhiêu? Nếu nghiệp vụ cần unique ID, phải cập nhật spec và tests thế nào?

### Bài K — Error message và line number

File có 2 dòng hợp lệ và dòng thứ 3 `WAIT|x`. Hãy nêu exact stderr category, exit code và lý do stdout phải rỗng.

### Bài L — Missing vs empty path

Một invocation không truyền path; một invocation truyền string rỗng. Hợp đồng hai trường hợp này có khác nhau không? Cách Bash/PowerShell báo usage phải nhất quán ra sao?

### Bài M — File không tồn tại

Nêu sự khác nhau giữa **script launcher không tìm thấy `pwsh`** và **script đã chạy nhưng input file không tồn tại**. Trường hợp nào thuộc IO 3 của bài?

### Bài N — Directory thay file

Chạy với path trỏ tới directory trong sandbox. Vì sao `[IO.File]::Exists` và `[[ -f ]]` được dùng để nhận diện sai input type? Giới hạn khi permissions/race là gì?

### Bài O — Bash `set -e`

Trong một bản sao test, thay `((total += 1))` bằng `((total++))` và bật `set -e`. Vì sao kết quả có thể thay dù phép tăng số học không sai nghiệp vụ?

### Bài P — PowerShell nonterminating vs terminating error

Giải thích vì sao `$ErrorActionPreference='Stop'` không tương đương hoàn toàn `set -e` cho native processes. Test `$LASTEXITCODE` đúng lúc nào?

### Bài Q — Stdout vs stderr

Một bản port dùng `Write-Host` cho summary và `Write-Error` cho lỗi. Cần xác minh stream/output behavior theo phiên bản và consumers ra sao trước khi coi là parity?

### Bài R — File encoding

File worklist chứa UTF-8 BOM. Theo contract bài, trạng thái hỗ trợ là gì? Vì sao không nên tự tuyên bố hai bản phải xử lý giống nhau nếu parser/reader khác?

### Bài S — Regex Unicode

Nếu đổi ID thành Unicode, vì sao cần xem lại regex, normalization, case-folding, decoder và filesystem? Đề xuất test matrix tối thiểu.

### Bài T — PowerShell output cardinality

Nếu thay `.NET StreamReader` bằng `Get-Content` và dùng `.Count`, điều gì cần kiểm tra khi file rỗng, một dòng và dòng cuối không có newline?

### Bài U — CLI argument boundary

Giả sử cần thêm `--mode test`. So sánh Bash array và PowerShell argument array, phân biệt với một command string có input ghép trực tiếp.

### Bài V — Cross-OS path

PowerShell Windows nhận `C:\Work\tasks.txt`; Bash WSL không mở được path ấy theo cùng syntax. Đây là lỗi quoting, encoding hay path namespace? Nêu chiến lược fixture dùng chung.

### Bài W — CI matrix

Thiết kế matrix Linux/Windows/macOS theo phạm vi supported shells. Khi thiếu PowerShell trên một runner, có được báo PASS parity trên runner đó không?

### Bài X — Partial output

Một bản implementation in `TOTAL=...` trước khi hoàn tất parse rồi gặp invalid row. Tại sao vi phạm contract dù exit code cuối bằng 4?

### Bài Y — Native child và secrets

Nếu mở rộng công việc bằng upload executable, hãy thiết kế argv/environment allowlist, cách kiểm tra PATH trust, exit code, timeout và không dùng secrets thật khi test.

### Bài Z — Dự án tổng hợp

Thiết kế một pull request chuyển một job Bash sang PowerShell:

1. Đọc behavior hiện có và viết contract.
2. Chỉ định input bytes/encoding/newline, fields và validator.
3. Lưu fixture hợp lệ có spaces trong filename.
4. Thêm invalid fixture về status, ID, blank và pipe thứ hai.
5. Thêm LF/CRLF/no-final-LF cases.
6. Viết Bash baseline cùng exit/stderr contract.
7. Viết PowerShell 7+ implementation với parser/reader tương đương.
8. Capture stdout, stderr và exit codes độc lập.
9. So các logical lines mà không trim nội dung vô cớ.
10. Kiểm tra fail-before-output và no side effects.
11. Run CI trên OS/shell matrix được hỗ trợ.
12. Ghi rõ unsupported Unicode/binary cases.
13. Review security: PATH, profiles, args, secrets.
14. Đưa báo cáo parity PASS/FAIL/N/A kèm bằng chứng.

**Tiêu chí PASS:** hai implementations trả cùng **kết quả nghiệp vụ và phân loại lỗi** cho mọi fixture trong hợp đồng; sai khác được phép (như newline kết thúc do OS) được chuẩn hóa **có chủ đích**; mọi ca chưa chạy trên target platform phải được ghi **chưa xác minh**, không tự tuyên bố thành công.

## 51. Mẫu báo cáo kết quả thực hành

| Mục | Nội dung cần ghi |
| --- | --- |
| OS và shell | Linux/Bash version, PowerShell 7 version; hoặc Windows runner đã xác minh. |
| Fixtures | Danh sách filenames và hash/encoding khi cần. |
| Contract | Format `STATUS|ID`, stdout line, error categories và codes. |
| Cách gọi Bash | Exact executable + arguments. |
| Cách gọi PowerShell | Exact executable + arguments, có `-NoProfile`. |
| Normalization | Cho phép CRLF/LF ở **newline kết thúc output**, không trim dữ liệu. |
| Kết quả | PASS/FAIL/N/A theo từng test case. |
| Trường hợp unsupported | BOM, binary, CR-only hoặc phiên bản chưa test. |
| Side effects | Không tạo/đổi file ngoài fixtures; log redacted. |
| Rủi ro còn lại | Permissions/race, module/loader paths và môi trường production. |

### 51.1. Phân biệt dự đoán với phép đo

Viết: “Code cho thấy hai bản **được thiết kế** trả code 4 cho malformed row; cần chạy T10–T16 để xác minh trên từng runtime.”

Chỉ sau khi chạy test mới viết: “T10–T16 **đã PASS** trên runner X, với logs đã kiểm tra.” Đừng báo kết quả chạy thử mà chưa thực hiện.

## 52. Tổng kết: tư duy “tương đương theo hợp đồng”

Khi chuyển việc từ Bash sang PowerShell, sai lầm nguy hiểm nhất là ngầm coi “cú pháp trông tương tự” nghĩa là “hành vi tương đương”. Bash xử lý expansions và byte streams theo các quy tắc shell; PowerShell có objects, .NET APIs và cách xử lý native processes/streams riêng. Cả hai đều có những điểm mạnh, nhưng cả hai chỉ có thể được đánh giá công bằng khi **đặt chung một hợp đồng**.

Công việc mẫu đã xác định chính xác input, format, output, lỗi, exit codes và giới hạn; thực hiện trên hai runtime; đưa ra fixtures, negative tests, smoke tests và parity assertions; đồng thời chỉ rõ những chỗ còn cần kiểm thử trên OS thật, phiên bản thực và file encoding thực.

**Kết quả cần đạt:** người học tự viết được một script Bash và một script PowerShell thực hiện **cùng công việc theo hành vi**, không phụ thuộc phép dịch từng lệnh; kiểm soát được paths có spaces, record parsing, LF/CRLF, stdout/stderr, exit codes, environment và process boundaries; phát hiện lệch do parser, pipeline, phiên bản và launcher; thiết kế bộ regression tests có giới hạn hỗ trợ minh bạch, ít side effects và an toàn khi đưa vào CI.
