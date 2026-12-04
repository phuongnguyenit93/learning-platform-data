# Phân biệt dữ liệu đầu ra và định dạng chỉ dành cho hiển thị

Một lệnh có thể hiển thị bảng rất đẹp trên terminal, nhưng bảng đó không nhất thiết là **dữ liệu đầu ra có cấu trúc** mà lệnh tiếp theo nên phân tích. Ví dụ, PowerShell có thể in các cột `Name` và `Length` cho những đối tượng tệp; Bash có thể in kích thước `1.5K` bằng `ls -lh`. Nếu dùng những dòng đã được căn cột, tô màu hoặc rút gọn để làm dữ liệu cho chương trình khác, kết quả có thể sai khi độ rộng terminal, ngôn ngữ hiển thị, tên tệp hoặc phiên bản công cụ thay đổi.

Trong chương **Xử lý dữ liệu** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này phân biệt **dữ liệu mà chương trình tạo ra** với **hình thức dành cho mắt người**. Đây là kiến thức cần thiết khi làm chủ shell, quoting, đường dẫn, biến môi trường, pipeline, luồng chuẩn, mã thoát và các khác biệt giữa Bash với PowerShell. Mục tiêu là thiết kế những bước tự động hóa có đầu vào–đầu ra rõ ràng, không phụ thuộc vô tình vào giao diện terminal.

Sau bài học, bạn có thể:

- Phân biệt **đối tượng**, **giá trị dữ liệu**, **luồng byte/văn bản**, **bảng hiển thị**, **log** và **mã thoát**.
- Giải thích tại sao `Format-Table`, `Format-List` và `Out-String` trong PowerShell không nên đặt trước các bước xử lý dữ liệu.
- Biết khi nào dùng `Select-Object`, `Where-Object`, `Export-Csv` và `ConvertTo-Json`.
- Nhận ra những định dạng “dễ đọc” trong CLI Unix như `ls -l`, `df -h`, bảng căn cột hay màu ANSI không phải giao diện dữ liệu ổn định.
- Dùng JSON, CSV hoặc giao thức phân tách rõ ràng để giao tiếp giữa các chương trình.
- Phân luồng stdout/stderr đúng, kiểm tra mã thoát và tránh biến thông báo tiến độ thành dữ liệu.
- Kiểm chứng đầu ra thực sự bằng chương trình nhận và bài tập trên Bash/PowerShell.

## 1. Một chương trình có thể có nhiều lớp đầu ra

Khi nói “đầu ra của lệnh”, cần xác định bạn đang hỏi **lớp nào**:

| Lớp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Giá trị dữ liệu nội bộ** | Đối tượng có `Name`, `Bytes`, `Status` | Thông tin được chương trình quản lý |
| **Kết quả pipeline của shell** | Đối tượng PowerShell hoặc byte từ chương trình Unix | Thứ chương trình kế tiếp thực sự nhận |
| **Biểu diễn để hiển thị** | Bảng có tiêu đề, độ rộng cột, màu, dấu `…` | Cách trình bày giúp con người đọc |
| **Định dạng trao đổi** | JSON, CSV, một giao thức có schema | Cách mã hóa dữ liệu để bên nhận phân tích |
| **Thông báo chẩn đoán** | `INFO: loaded 20 files`, cảnh báo | Thông tin cho người vận hành, không nhất thiết là dữ liệu |
| **Trạng thái thực thi** | Mã thoát `0` hoặc khác `0` | Lệnh thành công hay thất bại theo hợp đồng của nó |

Các lớp trên không tương đương. Một bảng có vẻ giống CSV vẫn có thể là bảng hiển thị được căn bằng dấu cách; một chuỗi JSON cũng chỉ là một biểu diễn văn bản của cấu trúc dữ liệu, cần parser đọc đúng schema.

```mermaid
flowchart TD
    A[Dữ liệu nội bộ hoặc đối tượng] --> B[Biến đổi, lọc, tổng hợp]
    B --> C{Đích nhận}
    C -->|Con người| D[Format cho màn hình]
    C -->|Chương trình khác| E[JSON CSV hoặc giao thức dữ liệu]
    C -->|Tiến trình ngoài| F[Stdin stdout theo hợp đồng CLI]
    B --> G[Log và trạng thái lỗi]
    G --> H[stderr hoặc kênh chẩn đoán]
```

Nguyên tắc thực tế: **xử lý trên dữ liệu có cấu trúc càng lâu càng tốt; chỉ định dạng để hiển thị ở bước cuối cùng**.

## 2. Ví dụ trực quan: cùng dữ liệu, hai cách thể hiện

Giả sử bạn có hai tệp:

| Tên | Kích thước tính bằng byte | Trạng thái |
| --- | ---: | --- |
| Báo cáo cuối kỳ.txt | 1536 | ok |
| draft.txt | 47 | pending |

Một bảng thân thiện có thể hiển thị:

```text
Tên                    Kích thước  Trạng thái
---------------------  ----------  ----------
Báo cáo cuối kỳ.txt       1.5 KiB  ok
draft.txt                    47 B  pending
```

Nhưng để **lọc tệp lớn hơn 1000 byte**, chương trình cần giá trị số `1536` và `47`, không cần những chuỗi trình bày `1.5 KiB` và `47 B`. Nếu đọc bảng bằng cách tách tại dấu cách, tên `Báo cáo cuối kỳ.txt` còn có thể bị chia thành nhiều cột sai.

Dữ liệu máy có thể dùng JSON:

```json
{
  "schema_version": 1,
  "files": [
    {"name": "Báo cáo cuối kỳ.txt", "bytes": 1536, "status": "ok"},
    {"name": "draft.txt", "bytes": 47, "status": "pending"}
  ]
}
```

JSON ở đây giữ `bytes` dưới dạng **số**, tên tệp dưới dạng **chuỗi** và trạng thái dưới dạng trường xác định rõ. Hai biểu diễn đáp ứng hai mục đích khác nhau: bảng để đọc nhanh, JSON để trao đổi dữ liệu.

## 3. PowerShell ưu tiên luồng đối tượng trước bước hiển thị

PowerShell có một đặc điểm quan trọng: pipeline giữa các cmdlet thường truyền **đối tượng .NET**, không chỉ các dòng văn bản đã được in ra màn hình.

Tạo dữ liệu thử:

```powershell
$records = @(
    [pscustomobject]@{
        Name = 'Báo cáo cuối kỳ.txt'
        Bytes = 1536
        Status = 'ok'
    }
    [pscustomobject]@{
        Name = 'draft.txt'
        Bytes = 47
        Status = 'pending'
    }
)

$records
```

Tại terminal, PowerShell thường hiển thị một bảng có cột `Name`, `Bytes` và `Status`. Nhưng mỗi phần tử của `$records` **vẫn là đối tượng**, và `Bytes` vẫn là giá trị số.

Kiểm chứng:

```powershell
$records[0].GetType().FullName
$records[0].Bytes.GetType().FullName
$records[0].Bytes -gt 1000
```

Kết quả lần lượt cho biết kiểu đối tượng PowerShell, kiểu số (thường `System.Int32` ở đây) và `True`. Bảng hiển thị không có nghĩa các thuộc tính đã trở thành văn bản căn cột.

## 4. Formatter của PowerShell nằm ở cuối pipeline

Các cmdlet định dạng như `Format-Table` và `Format-List` chủ yếu chuẩn bị **thông tin định dạng** cho hệ thống xuất của PowerShell:

```powershell
$records | Format-Table Name, Bytes, Status

$records | Format-List Name, Bytes, Status
```

Cả hai có thể hiển thị **cùng dữ liệu** theo bố cục khác nhau. Một bảng căn cột hay danh sách nhiều dòng là **cách trình bày**, không phải hình dạng chuẩn mà các bước phân tích tiếp theo nên nhận.

Vị trí hợp lý:

```powershell
$records |
    Where-Object { $_.Bytes -gt 1000 } |
    Sort-Object Bytes -Descending |
    Format-Table Name, Bytes
```

Quy trình:

1. `Where-Object` lọc trên **thuộc tính số**.
2. `Sort-Object` sắp xếp theo giá trị số.
3. `Format-Table` chỉ hiển thị **sau cùng**.

Nếu cần đưa kết quả sang bước xử lý khác, hãy **bỏ `Format-Table`** ở đoạn giữa.

## 5. Bẫy: `Format-Table` không tạo đối tượng dữ liệu ban đầu

Ví dụ không nên dùng:

```powershell
# Không dùng formatter trước khi cần lọc/sắp xếp dữ liệu:
$records |
    Format-Table Name, Bytes |
    Where-Object { $_.Bytes -gt 1000 }
```

Sau `Format-Table`, pipeline không còn chuyển tiếp các đối tượng tệp với thuộc tính `Bytes` như đầu vào ban đầu. Nó tạo các **đối tượng mô tả định dạng** để trình xuất của PowerShell dựng bảng.

Bạn có thể tự quan sát:

```powershell
$records | Format-Table Name, Bytes | Get-Member
```

Các kiểu được quan sát liên quan đến hệ thống định dạng của PowerShell, không phải hai đối tượng bản ghi `Name`/`Bytes` như `$records`.

**Lỗi quan trọng:**

```powershell
# SAI về ý định xuất dữ liệu CSV:
$records | Format-Table Name, Bytes | Export-Csv '.\bad.csv'
```

Tệp xuất có thể chứa thuộc tính của **formatting records** thay vì các cột dữ liệu mong đợi. Đây là lỗi “đầu ra nhìn đúng trên terminal nhưng dữ liệu máy đọc sai”.

**Cách đúng:**

```powershell
$records |
    Select-Object Name, Bytes |
    Export-Csv -LiteralPath '.\files.csv' -NoTypeInformation -Encoding UTF8
```

`Select-Object` chọn thuộc tính dữ liệu; `Export-Csv` tạo biểu diễn CSV. `Format-Table` không tham gia đường đi dữ liệu.

## 6. `Select-Object` khác `Format-Table`

Hai lệnh có thể hiển thị trông tương tự:

```powershell
$records | Select-Object Name, Bytes
$records | Format-Table Name, Bytes
```

Nhưng ngữ nghĩa khác nhau:

| Lệnh | Kết quả trong pipeline | Phù hợp |
| --- | --- | --- |
| `Select-Object Name, Bytes` | Đối tượng có thuộc tính được chọn | Lọc, tính toán, serialize, xuất CSV/JSON |
| `Format-Table Name, Bytes` | Dữ liệu hướng dẫn hệ thống hiển thị bảng | Hiển thị cuối cùng |
| `Format-List Name, Bytes` | Dữ liệu hướng dẫn hệ thống hiển thị dạng danh sách | Hiển thị cuối cùng |
| `Out-String` | Chuyển nội dung hiển thị thành chuỗi | Khi **chủ đích** cần một đoạn văn bản đã format |
| `ConvertTo-Json` | Tạo văn bản JSON từ đối tượng | Trao đổi dữ liệu có cấu trúc theo schema |
| `Export-Csv` | Ghi nội dung CSV ra tệp | Trao đổi dữ liệu tabular |

Ví dụ xử lý đúng:

```powershell
$largeFiles = $records |
    Where-Object { $_.Bytes -ge 1000 } |
    Select-Object Name, Bytes

$largeFiles | ConvertTo-Json -Depth 3
```

Khi được dùng trong script, nên chọn một kiểu dữ liệu ổn định; **định dạng terminal có thể thay đổi** mà không nên ảnh hưởng logic.

## 7. `Out-String` thực sự tạo chuỗi, nhưng đó là chuỗi hiển thị

Có lúc bạn cần chèn bảng vào email hoặc ghi một bản tóm tắt con người có thể đọc. Khi đó định dạng thành chuỗi là lựa chọn có chủ đích:

```powershell
$report = $records |
    Format-Table Name, Bytes -AutoSize |
    Out-String -Width 120

Write-Output $report
```

`$report` bây giờ là **văn bản đã căn cột**, không phải mảng đối tượng `$records`. Có thể gửi nó trong một thông báo, nhưng không nên dùng nó làm dữ liệu để tính tổng byte hoặc lọc theo `Status`.

`-Width` kiểm soát chiều rộng trình bày; `-AutoSize` có thể cần thu thập nhiều dữ liệu trước khi quyết định cột, nên không phù hợp với mọi pipeline lớn hoặc vô hạn.

Hãy coi quá trình:

```text
Đối tượng -> Format-Table -> Out-String
```

là **bước kết thúc thông tin dành cho máy**, chuyển sang văn bản trình bày cho người đọc. Muốn xử lý dữ liệu tiếp, cần giữ đối tượng gốc hoặc tái tạo từ một giao thức cấu trúc đáng tin cậy, không nên parse ngược bảng căn cột.

## 8. `Write-Output`, `Write-Host` và các luồng trong PowerShell

Trong PowerShell, các lệnh trông giống nhau có thể đưa dữ liệu đến những kênh khác nhau:

```powershell
Write-Output 'data'
Write-Host 'display message'
Write-Error 'diagnostic error'
```

Ý nghĩa điển hình:

- `Write-Output` đưa giá trị vào **success output stream**, có thể được chuyển cho các cmdlet ở phía sau pipeline.
- `Write-Host` chủ yếu nhằm **hiển thị cho người dùng**; trong PowerShell từ phiên bản 5 trở lên nó dùng cơ chế information stream để tương tác với host, không phải cách chuẩn để trả dữ liệu pipeline.
- `Write-Error` tạo thông tin lỗi trên **error stream**, không nên trộn vào dữ liệu đầu ra thông thường.

Ví dụ:

```powershell
function Get-RecordCount {
    Write-Host 'Đang thống kê...'
    Write-Output $records.Count
}

$result = Get-RecordCount
Write-Output "Số bản ghi: $result"
```

`$result` nhận giá trị số do `Write-Output` xuất, không được thiết kế để chứa cả thông báo hiển thị. Nhưng `Write-Host` **không phải kênh bí mật**; nó vẫn có thể được chuyển hướng hoặc ghi nhận qua cơ chế information stream và host.

Nguyên tắc thiết kế function: **trả kết quả qua success stream; đưa thông báo trạng thái qua kênh chẩn đoán phù hợp**. Khi function được gọi từ script khác, điều này ngăn dòng thông báo tiến độ biến thành phần tử dữ liệu bất ngờ.

## 9. Xuất JSON từ đối tượng PowerShell

Khi bên nhận cần dữ liệu có cấu trúc, có thể chuyển đối tượng sang JSON:

```powershell
$payload = [pscustomobject]@{
    SchemaVersion = 1
    Files = @(
        [pscustomobject]@{
            Name = 'Báo cáo cuối kỳ.txt'
            Bytes = 1536
            Status = 'ok'
        }
        [pscustomobject]@{
            Name = 'draft.txt'
            Bytes = 47
            Status = 'pending'
        }
    )
}

$payload | ConvertTo-Json -Depth 5
```

Đầu ra JSON này có các trường và kiểu dữ liệu rõ ràng. Khi xuất một tập đối tượng, cần chú ý **hình dạng mảng hay đối tượng đơn** mà bên nhận yêu cầu. Đừng tự mặc định rằng một bản ghi và nhiều bản ghi tạo JSON với cùng hình dạng nếu không có quy ước.

Đặc biệt:

- `ConvertTo-Json` tạo **chuỗi JSON**, không còn là các đối tượng PowerShell gốc.
- Tham số `-Depth` cần đủ để biểu diễn cấu trúc lồng; độ sâu không phù hợp có thể khiến kết quả không như mong đợi.
- Một số kiểu .NET như thời gian, enum hoặc đối tượng phức tạp cần xác định rõ cách chuyển đổi và schema.
- Nếu dữ liệu phải được xử lý qua API trong thời gian dài, hãy định nghĩa tên trường, kiểu giá trị, đơn vị đo và phiên bản schema.

**Không dùng `Format-Table` trước `ConvertTo-Json`**. Nếu bên nhận cần dữ liệu, hãy serialize **đối tượng dữ liệu**, không phải đối tượng mô tả format.

## 10. CSV: phân cách có quy tắc, không phải bảng căn dấu cách

CSV có cơ chế trích dẫn khi trường chứa dấu phẩy, dấu nháy hoặc dấu xuống dòng. Một tên tệp `Báo cáo, bản cuối.txt` không được xử lý đúng bằng cách tùy ý `Split(',')`.

PowerShell có thể xuất CSV:

```powershell
$records |
    Select-Object Name, Bytes, Status |
    Export-Csv -LiteralPath '.\records.csv' -NoTypeInformation -Encoding UTF8
```

Để đọc lại:

```powershell
$imported = Import-Csv -LiteralPath '.\records.csv'
$imported | Select-Object -First 2 Name, Bytes, Status
```

**Cẩn thận với kiểu dữ liệu:** CSV lưu các **trường văn bản**. Sau `Import-Csv`, `Bytes` thường là chuỗi, không còn mặc định là số nguyên. Khi cần tính toán, chuyển kiểu có kiểm tra:

```powershell
$imported |
    ForEach-Object {
        [pscustomobject]@{
            Name = $_.Name
            Bytes = [long]$_.Bytes
            Status = $_.Status
        }
    } |
    Where-Object { $_.Bytes -ge 1000 }
```

CSV rất hữu ích cho dữ liệu dạng bảng, nhưng không bảo toàn đầy đủ kiểu dữ liệu như JSON schema tự mô tả hoặc đối tượng .NET. Với dữ liệu lồng nhau, cần chọn định dạng khác.

## 11. Công cụ Unix thường phát ra văn bản, không phải đối tượng PowerShell

Trong Bash/POSIX shell, pipeline giữa các chương trình ngoài thường chuyển **byte của stdout** sang **stdin**. Shell không tự duy trì một đối tượng có thuộc tính `Name`, `Size` hoặc `Status` khi một tiện ích in ra bảng.

Ví dụ:

```bash
ls -l
df -h
ps aux
```

Những lệnh này thuận tiện cho người quản trị đọc tại terminal. Nhưng việc trình bày có thể khác tùy hệ điều hành, phiên bản lệnh, độ rộng terminal, locale và cấu hình.

| Đầu ra dễ đọc | Bẫy khi parse |
| --- | --- |
| `ls -l` | Tên tệp chứa dấu cách/newline, định dạng ngày, liên kết, quyền khác nền tảng |
| `df -h` | Hậu tố kích thước, đổi đơn vị, cột hoặc định dạng theo phiên bản |
| `ps aux` | Nhiều tên cột, phần lệnh dài, khoảng trắng trong đối số, khác hệ |
| `du -h` | Giá trị có hậu tố đơn vị, không phù hợp so sánh chuỗi |
| `date` mặc định | Ngôn ngữ, múi giờ, thứ tự ngày/tháng và định dạng phụ thuộc môi trường |

Điều đó không có nghĩa **mọi stdout của CLI Unix đều chỉ dành để hiển thị**. Nhiều CLI có tùy chọn xuất dữ liệu máy đọc được. Điều quan trọng là **biết chính xác hợp đồng đầu ra của lệnh**.

## 12. Vì sao không nên parse `ls -l` để lấy tên tệp

Một cách dễ sai:

```bash
# Không lấy tên tệp bằng cách tách các cột của bảng hiển thị:
ls -l | awk '{ print $9 }'
```

Cách này thất bại với tên có khoảng trắng; một số tên rất lạ còn có ký tự xuống dòng hoặc dấu tab. Số cột và cách in phụ thuộc biến thể `ls` và locale.

Nếu mục tiêu là duyệt tệp ngay trong Bash, nên dùng **globbing hoặc API phù hợp**:

```bash
shopt -s nullglob

for file in ./*; do
    [[ -f $file ]] || continue
    printf 'Tệp: <%s>\n' "$file"
done
```

`nullglob` là tùy chọn Bash: khi mẫu không khớp gì, nó mở rộng thành danh sách rỗng thay vì giữ nguyên ký tự `*`. Dấu nháy quanh `"$file"` bảo toàn một tên tệp thành một đối số.

Nếu dùng `find` và cần xử lý tên có ký tự xuống dòng, các triển khai `find` phổ biến có `-print0` để phân cách tên bằng byte NUL:

```bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'Tệp: <%s>\n' "$file"
done
```

`-print0` là tính năng phổ biến của GNU/BSD `find` nhưng không phải mọi công cụ POSIX tối giản đều hỗ trợ. `read -d ''` là cú pháp Bash. Nếu cần thao tác với đường dẫn bất kỳ, **đừng dựa vào một dòng văn bản tương đương một tên tệp**.

## 13. Giá trị số khác chuỗi đã làm tròn để hiển thị

`df -h`, `du -h` hay `ls -lh` chuyển số byte thành những chuỗi như `1.5K`, `3.2M` để người đọc ước lượng nhanh. Biểu diễn ấy có thể đổi đơn vị và làm tròn. Nếu cần kiểm tra kích thước lớn hơn 1000 byte, hãy so sánh **giá trị số tính bằng byte**, không so sánh chuỗi có hậu tố.

| Giá trị nguồn | Chỉ để hiển thị | Dùng để tính toán |
| ---: | --- | --- |
| `1536` | `1.5 KiB` | Số `1536` |
| `47` | `47 B` | Số `47` |

Sắp xếp theo chuỗi `"100 B"` và `"9 B"` có thể cho thứ tự khác sắp xếp số `100` và `9`. Trong PowerShell:

```powershell
$records |
    Sort-Object Bytes -Descending |
    Select-Object Name, Bytes
```

Trong script Unix, nếu muốn lấy số từ tiện ích hệ thống, hãy xem công cụ có chế độ xuất số nguyên hoặc API ổn định không. `df -B1` trong **GNU coreutils** có thể in số theo đơn vị 1 byte nhưng tùy chọn này không portable với mọi `df` trên BSD/macOS. Chọn chế độ theo công cụ thực tế thay vì sửa cách hiển thị rồi parse lại.

## 14. Độ rộng terminal, tên cột và màu không phải schema

PowerShell có thể thay đổi độ rộng bảng tùy cửa sổ terminal:

```powershell
$records | Format-Table Name, Bytes, Status -AutoSize
```

Nếu bảng quá rộng, trình hiển thị có thể rút gọn, cắt bớt hoặc đổi bố cục. Việc đó có thể khiến đoạn script phụ thuộc vị trí cột bị sai:

```bash
# Thiết kế dễ hỏng nếu cột hiển thị đổi độ rộng:
some_tool_with_pretty_table | cut -c 15-26
```

Một CLI cũng có thể bật màu hoặc thanh tiến độ khi stdout được nối tới terminal (TTY), rồi chuyển sang chế độ gọn khi stdout đi qua pipe.

Kiểm tra trong Bash:

```bash
if [[ -t 1 ]]; then
    printf 'stdout là terminal\n'
else
    printf 'stdout không phải terminal\n'
fi
```

Mã màu ANSI cũng là **byte thật** nếu xuất vào pipe:

```bash
printf '\033[31mERROR\033[0m\n' | od -An -tx1
```

`1b` ở đầu là byte ESC. Terminal hỗ trợ ANSI có thể dùng byte ấy để tô màu, nhưng một chương trình phân tích nhận các byte điều khiển thay vì chỉ văn bản `ERROR`.

Đầu ra dành cho máy nên chủ động **tắt màu/tiến độ tương tác** bằng tùy chọn thực sự được CLI hỗ trợ, ví dụ `--color=never` với một số tiện ích GNU. Không giả định mọi CLI hỗ trợ cùng cờ hoặc tuân theo biến `NO_COLOR`.

## 15. Locale, múi giờ và định dạng ngày giờ

Biểu diễn dành cho người đọc có thể chịu ảnh hưởng bởi biến `LANG`, `LC_ALL`, culture của PowerShell, múi giờ, cách viết dấu thập phân và tên tháng.

Ví dụ Unix:

```bash
date
LC_ALL=C date
date -u +%Y-%m-%dT%H:%M:%SZ
```

Hai lệnh đầu cho kết quả thay đổi theo thời điểm/môi trường. Lệnh cuối chủ động chọn UTC và một định dạng thời gian kiểu ISO 8601 gọn, phù hợp nhiều trường hợp lưu log.

Trong PowerShell:

```powershell
$utcTime = (Get-Date).ToUniversalTime()
$utcTime.ToString(
    'o',
    [System.Globalization.CultureInfo]::InvariantCulture
)
```

`'o'` tạo biểu diễn round-trip ISO 8601 theo .NET, giúp giảm phụ thuộc văn hóa hiển thị. Nếu giao thức bên nhận định nghĩa định dạng khác, phải tuân theo chính giao thức đó.

Tương tự, đừng tự hiểu chuỗi `1,234.5` và `1.234,5` có cùng quy ước dấu phân cách ở mọi máy. **Parse theo locale hoặc schema đã xác định**, sau đó mới tính toán.

## 16. Chọn CSV, TSV, JSON, JSON Lines hay NUL-separated

| Định dạng | Trường hợp phù hợp | Cảnh báo |
| --- | --- | --- |
| CSV | Dữ liệu bảng | Trường chứa dấu phẩy, quote, newline phải được escape; kiểu dữ liệu thường mất |
| TSV | Bảng đơn giản có hợp đồng tab | Tab/newline trong trường cần cách xử lý rõ ràng |
| JSON | Đối tượng, mảng, cấu trúc lồng | Parser/schema/kiểu cần thống nhất |
| JSON Lines/NDJSON | Nhiều bản ghi nối tiếp | Mỗi dòng là một JSON hợp lệ; newline trong chuỗi được escape |
| NUL-separated | Danh sách đường dẫn Unix có thể chứa newline | Cần công cụ hỗ trợ `-print0`/đọc NUL |
| Bảng căn cột | Màn hình, báo cáo người đọc | Không phải giao diện dữ liệu ổn định |

Ví dụ CSV:

```csv
name,bytes
"Báo cáo, bản cuối.txt",1536
"draft.txt",47
```

Phân tách CSV bằng `split(',')` sẽ chia sai tên có dấu phẩy. Hãy dùng thư viện đọc CSV tuân theo quy tắc quote.

Ví dụ JSON Lines:

```json
{"name":"Báo cáo cuối kỳ.txt","bytes":1536}
{"name":"draft.txt","bytes":47}
```

Đây là **hai bản ghi JSON Lines**, không phải một tài liệu JSON đơn hợp lệ gồm hai đối tượng đặt cạnh nhau. Bên nhận phải biết mình đang đọc JSON thường hay JSON Lines.

## 17. CLI xuất dữ liệu khác CLI in báo cáo

Một công cụ nên xác định rõ các chế độ:

- **Human-readable:** tên cột, màu, làm tròn, chữ giải thích; ưu tiên khả năng đọc và quan sát.
- **Machine-readable:** trường ổn định, đơn vị rõ, encoding quy định, lỗi có quy ước; ưu tiên khả năng parse.

Ví dụ về một giao diện do bạn thiết kế:

```text
data-tool report                 # xuất bảng cho người đọc
data-tool export --format json   # xuất JSON cho chương trình
data-tool export --format csv    # xuất CSV cho bảng dữ liệu
```

Các lệnh này chỉ là minh họa thiết kế API CLI, không phải một chương trình được cài sẵn. Một số CLI thật có tùy chọn `--output json`, `-o json` hoặc tương đương; không nên đoán tên cờ khi chưa kiểm tra tài liệu.

Một bản ghi dùng cho máy nên có **trường được định nghĩa rõ**, không đổi khi người dùng thay ngôn ngữ giao diện, đổi kích thước terminal hoặc bật/tắt màu.

## 18. Ví dụ thực hành: stdout cho JSON, stderr cho log

Tạo tệp `emit_records.py` trong thư mục thực hành:

```python
import json
import sys

records = [
    {"name": "Báo cáo cuối kỳ.txt", "bytes": 1536, "status": "ok"},
    {"name": "draft.txt", "bytes": 47, "status": "pending"},
]

payload = {"schema_version": 1, "files": records}

# Dữ liệu máy đọc được đi qua stdout.
sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")

# Thông báo vận hành đi qua stderr.
print(f"INFO: generated {len(records)} records", file=sys.stderr)
```

Trong Bash:

```bash
python3 ./emit_records.py > records.json 2> execution.log
status=$?
printf 'Exit code: %s\n' "$status"
```

Khi thành công, `records.json` chứa JSON, còn `execution.log` chứa thông báo `INFO`. Nếu chương trình in dòng `INFO` vào stdout, một parser JSON nhận dữ liệu ấy sẽ gặp lỗi.

Ví dụ xác lập ba hợp đồng riêng: **stdout** chứa dữ liệu có schema; **stderr** chứa log và chẩn đoán; **mã thoát** cho biết trạng thái chạy. `ensure_ascii=False` giữ Unicode dễ đọc trong chuỗi JSON, còn việc ghi byte UTF-8 cần được bảo đảm bằng cấu hình encoding stdout phù hợp với môi trường chạy.

## 19. Bên nhận parse JSON, không parse định dạng hiển thị

Tạo tệp `consume_records.py`:

```python
import json
import sys

try:
    payload = json.load(sys.stdin)
    if payload.get("schema_version") != 1:
        raise ValueError("unsupported schema_version")

    files = payload["files"]
    total_bytes = sum(int(item["bytes"]) for item in files)
except (ValueError, KeyError, TypeError) as exc:
    print(f"ERROR: invalid input: {exc}", file=sys.stderr)
    sys.exit(2)

print(f"File count: {len(files)}")
print(f"Total bytes: {total_bytes}")
```

Trong Bash:

```bash
python3 ./emit_records.py | python3 ./consume_records.py
```

Kết quả từ bên nhận:

```text
File count: 2
Total bytes: 1583
```

Thông báo `INFO` của bên phát vẫn có thể xuất hiện trên terminal qua stderr, nhưng **không đi vào stdin** của bên nhận. Ngược lại:

```bash
python3 ./emit_records.py 2>&1 | python3 ./consume_records.py
```

`2>&1` trộn stderr vào stdout của bên phát, khiến parser có thể nhận dòng `INFO` bên cạnh JSON và báo lỗi. Với dữ liệu máy đọc được, **không trộn log vào stdout trừ khi giao thức nhận cho phép**.

Việc `int(item["bytes"])` trong ví dụ giúp dễ quan sát, nhưng API thật nên kiểm tra chặt **kiểu số, khoảng giá trị và các trường bắt buộc** theo schema, không tự động chấp nhận mọi giá trị có thể ép thành số.

## 20. PowerShell nhận stdout của chương trình native

Pipeline giữa các cmdlet PowerShell truyền đối tượng, còn stdout của chương trình **native** như Python thông thường được PowerShell tiếp nhận dưới dạng **văn bản**, theo quy tắc giải mã và phiên bản.

```powershell
$jsonText = python .\emit_records.py
$producerExitCode = $LASTEXITCODE

if ($producerExitCode -ne 0) {
    throw "Producer failed with code $producerExitCode"
}

$payload = $jsonText | ConvertFrom-Json
$payload.files |
    Where-Object { $_.bytes -ge 1000 } |
    Select-Object name, bytes
```

`ConvertFrom-Json` là bước **giải mã có chủ đích**, tạo các đối tượng từ chuỗi JSON. PowerShell không tự suy ra schema chỉ vì stdout của công cụ ngoài trông giống JSON.

Ở chiều ngược lại, nếu muốn đưa đối tượng PowerShell sang một CLI nhận JSON, hãy dùng `ConvertTo-Json`, rồi chọn đúng kênh (stdin, đối số hoặc tệp). **Không đưa `Format-Table` hay `Out-String` vào giữa luồng dữ liệu máy đọc được.**

## 21. Kiểm tra mã thoát khi dùng pipeline

Trong Bash mặc định, mã thoát pipeline thường lấy từ **thành phần cuối**; lỗi của chương trình phát có thể bị che nếu bên nhận thành công.

```bash
set -o pipefail

if python3 ./emit_records.py | python3 ./consume_records.py; then
    printf 'Pipeline thành công\n'
else
    status=$?
    printf 'Pipeline lỗi, mã %s\n' "$status" >&2
fi
```

`pipefail` khiến pipeline báo lỗi khi một thành phần thất bại theo quy tắc Bash. Nó không tự bảo đảm dữ liệu đúng schema hoặc số liệu đã giữ nguyên độ chính xác.

Quan sát mã từng thành phần bằng `PIPESTATUS`:

```bash
python3 ./emit_records.py | python3 ./consume_records.py
statuses=("${PIPESTATUS[@]}")
printf 'Producer=%s Consumer=%s\n' \
    "${statuses[0]}" "${statuses[1]}"
```

Lưu `PIPESTATUS` **ngay sau pipeline**; chạy lệnh tiếp theo có thể thay đổi nó.

Trong PowerShell:

```powershell
python .\emit_records.py
$nativeExitCode = $LASTEXITCODE
Write-Output "Native exit code: $nativeExitCode"
```

`$LASTEXITCODE` thường chứa mã thoát của chương trình native cuối. Với cmdlet PowerShell, cơ chế lỗi liên quan **error records** và `$?`; không dùng một quy tắc mã thoát native để đánh giá mọi cmdlet.

## 22. Encoding, BOM và newline là phần của giao thức

Ngay cả JSON/CSV cũng cần thống nhất mã hóa ký tự, dấu xuống dòng và cách chuyển hướng:

- **UTF-8** là lựa chọn phổ biến cho dữ liệu trao đổi, nhưng không nên mặc định mọi tệp đều dùng UTF-8.
- **Windows PowerShell 5.1** và **PowerShell 7+** có những mặc định mã hóa khác nhau khi ghi tệp, chuyển hướng và xử lý chương trình native; đặc biệt có thể khác về BOM.
- Cơ chế chuyển hướng stdout native ở các phiên bản PowerShell hiện đại có thay đổi về việc bảo toàn byte so với phiên bản cũ.
- Nhiều tệp Unix dùng LF; nhiều tệp Windows dùng CRLF. Một bộ đọc dòng hoặc formatter có thể chuyển đổi ký tự xuống dòng.
- Terminal hiển thị tiếng Việt đúng không bảo đảm byte ghi vào tệp đúng encoding bên nhận mong đợi.

Ví dụ xuất CSV:

```powershell
$records |
    Select-Object Name, Bytes |
    Export-Csv -LiteralPath '.\records.csv' -Encoding UTF8 -NoTypeInformation
```

Hãy xác minh chính xác hành vi của `-Encoding UTF8` trên **phiên bản PowerShell đích**, đặc biệt khi yêu cầu có hoặc không có BOM.

Trên hệ có `od`, xem một số byte đầu tệp:

```bash
od -An -tx1 -N 32 records.json
```

Đây là cách kiểm tra BOM và ký tự bất thường ở đầu tệp; đừng chỉ nhìn kết quả trong terminal.

## 23. Gửi tiến độ mà không làm bẩn dữ liệu

Một chương trình có thể báo tiến độ mà không phải thêm dòng không hợp lệ vào dữ liệu:

```bash
printf 'INFO: bắt đầu xử lý\n' >&2
printf '%s\n' '{"ok":true,"count":2}'
printf 'INFO: đã hoàn tất\n' >&2
```

Chỉ JSON được gửi qua stdout; hai dòng `INFO` đi qua stderr.

Trong PowerShell:

```powershell
function Get-ExampleData {
    Write-Verbose 'Đang tạo dữ liệu'
    [pscustomobject]@{ Name = 'report.txt'; Bytes = 1536 }
}

$result = Get-ExampleData -Verbose
$result.Bytes
```

`Write-Verbose` gửi thông báo qua verbose stream, đối tượng được xuất qua success stream. `Write-Progress` cũng chủ yếu phục vụ tiến độ hiển thị, **không phải bản ghi dữ liệu**.

Không in token, mật khẩu hoặc toàn bộ môi trường vào log chỉ để gỡ lỗi. Có thể in số lượng, tên trường và ví dụ dữ liệu đã được khử thông tin nhạy cảm.

## 24. Tình huống thực tế: xuất CSV từ bảng PowerShell cho kết quả sai

**Bối cảnh:** Một script liệt kê tệp, hiển thị bảng hai cột đẹp trên màn hình, rồi cần gửi dữ liệu cho nhóm phân tích. Người viết thử:

```powershell
# Dễ gây lỗi: Format-Table đã chuyển sang đối tượng định dạng
Get-ChildItem -File |
    Format-Table Name, Length |
    Export-Csv -LiteralPath '.\files.csv' -NoTypeInformation
```

Vấn đề không phải dấu phẩy CSV. `Format-Table` đã biến đổi luồng thành thông tin định dạng; `Export-Csv` không còn nhận những đối tượng tệp như ý định ban đầu.

**Cách sửa:**

```powershell
Get-ChildItem -File |
    Select-Object Name, Length |
    Export-Csv -LiteralPath '.\files.csv' -Encoding UTF8 -NoTypeInformation
```

Nếu vẫn cần xem bảng:

```powershell
$files = Get-ChildItem -File | Select-Object Name, Length

# Phục vụ người đọc:
$files | Format-Table

# Phục vụ chương trình khác:
$files | Export-Csv -LiteralPath '.\files.csv' -Encoding UTF8 -NoTypeInformation
```

Một tập đối tượng được dùng cho **hai mục đích**, mỗi mục đích có đầu ra cuối riêng. Đừng nối chuỗi “format cho màn hình → parse lại để xuất CSV”.

## 25. Tình huống thực tế: script phân tích tên tệp từ bảng CLI

**Bối cảnh:** Một tác vụ Bash cần liệt kê tệp để đổi tên, nhưng script parse `ls -l` bằng `awk` và xử lý sai những tên có dấu cách.

Không nên:

```bash
ls -l | awk '{ print $9 }'
```

Với một thư mục cụ thể, nếu chỉ cần thao tác lên những tệp thông thường ngay tại thư mục đó, có thể dùng glob Bash:

```bash
shopt -s nullglob

for path in ./*; do
    [[ -f $path ]] || continue
    printf 'Sẽ xử lý: <%s>\n' "$path"
done
```

Quy trình an toàn:

1. Xác định **mục tiêu thật**: tệp trong thư mục hiện tại, tất cả tệp đệ quy, hay tệp theo phần mở rộng?
2. Dùng cơ chế liệt kê **đường dẫn thật**, không parse bảng trình bày.
3. Truyền mỗi đường dẫn dưới dạng **một đối số có quote**.
4. In danh sách thao tác dự kiến trên dữ liệu thử trước khi đổi tên/xóa.
5. Kiểm tra mã thoát từng thao tác; đừng dùng bảng hiển thị làm bằng chứng thay đổi đã thành công.

Với đường dẫn chứa newline, phải chọn cơ chế phân cách không nhập nhằng (như NUL-separated trên các công cụ hỗ trợ) hoặc API duyệt thư mục của ngôn ngữ lập trình.

## 26. Tình huống thực tế: log làm hỏng JSON trong CI

**Bối cảnh:** Một công việc CI mong lệnh xuất **một tài liệu JSON** trên stdout để chuyển cho một bước khác. Nhưng công cụ phát thêm dòng:

```text
INFO loading files
{"ok":true,"count":2}
```

Nếu bên nhận áp dụng JSON parser cho **toàn bộ stdout**, nó có thể lỗi vì đây không phải một tài liệu JSON đơn hợp lệ.

Giải pháp là thay thiết kế đầu ra:

```bash
printf 'INFO loading files\n' >&2
printf '%s\n' '{"ok":true,"count":2}'
```

Nếu chương trình không thể thay đổi, trước tiên hãy kiểm tra nó có **cờ silent/quiet**, **tùy chọn JSON mode** hoặc **đường ghi log riêng** hay không. Không nên tự xóa các dòng bắt đầu bằng `INFO` nếu chương trình không cam kết rõ cách trình bày; một dòng dữ liệu hợp lệ cũng có thể bắt đầu bằng cùng chữ đó.

Trong CI/CD, stderr có thể được hệ thống ghi log riêng hoặc gộp vào giao diện quan sát. Điều này khác với việc **stdin của chương trình kế tiếp** có nhận stderr hay không. Chỉ sử dụng `2>&1` khi biết chắc ứng dụng tiếp theo được thiết kế để tiếp nhận dữ liệu trộn.

## 27. Quy trình chẩn đoán khi “màn hình đúng nhưng script sai”

Hãy kiểm tra theo thứ tự:

1. **Xác định shell và chương trình:** Bash, PowerShell, trình thông dịch Python hay CLI khác? Bản thực thi nào được tìm qua `PATH`?
2. **Xác định kênh thực tế:** stdout, stderr, success stream PowerShell, host display hay mã thoát?
3. **Đối tượng hay chuỗi:** pipeline còn giữ thuộc tính/kiểu dữ liệu không, hay đã đi qua `Format-Table`/`Out-String`?
4. **Tính ổn định của biểu diễn:** tên cột, căn lề, màu ANSI, giá trị rút gọn và locale có thay đổi không?
5. **Kiểm tra schema:** JSON đơn, JSON Lines, CSV hay TSV? Có phiên bản, đơn vị và kiểu dữ liệu rõ ràng chưa?
6. **Kiểm tra tên tệp bất thường:** khoảng trắng, dấu phẩy, nháy kép, tab, LF, dấu `-` và ký tự Unicode.
7. **Kiểm tra mã hóa và newline:** BOM, UTF-8, CRLF/LF, khả năng xử lý Unicode của công cụ nhận.
8. **Kiểm tra tính toàn vẹn dữ liệu:** có bị làm tròn `1.5K`, cắt `…`, đổi tên cột hoặc mất thuộc tính không?
9. **Kiểm tra kết quả chạy:** chương trình nguồn có thất bại nhưng lệnh cuối pipeline vẫn thành công không?
10. **Thử bên nhận thật:** chuyển dữ liệu vào parser hoặc chương trình thử; không kết luận từ việc terminal hiển thị đẹp.

Nếu nguồn chỉ cung cấp đầu ra dành cho người đọc, có thể cần dùng **API chính thức**, thư viện phù hợp hoặc chế độ xuất khác thay vì cố suy ra cấu trúc từ màn hình. Nếu vẫn phải parse văn bản, phải ghi rõ phụ thuộc vào phiên bản/locale và có bài kiểm thử dữ liệu ngoại lệ.

## 28. Bài tập thực hành

**Bài 1 — Dữ liệu hay trình bày?** Cho đối tượng có `Name='Báo cáo cuối kỳ.txt'` và `Bytes=1536`. Phân biệt giá trị nguồn với cách hiển thị `1.5 KiB`; giá trị nào nên dùng để so sánh với ngưỡng 1000 byte?

**Bài 2 — PowerShell object pipeline.** Tạo `$records` như mục 3. Thử `$records | Where-Object { $_.Bytes -ge 1000 }`; quan sát kiểu dữ liệu bằng `Get-Member`.

**Bài 3 — Formatter.** So sánh `$records | Select-Object Name,Bytes | Get-Member` với `$records | Format-Table Name,Bytes | Get-Member`. Chỉ ra vì sao một luồng còn thuộc tính dữ liệu, luồng kia đã phục vụ hệ thống hiển thị.

**Bài 4 — Xuất CSV đúng.** Dùng `Select-Object` và `Export-Csv` để xuất hai cột. Nhập lại bằng `Import-Csv` và cho biết vì sao cần chuyển `Bytes` về kiểu số khi tính tổng.

**Bài 5 — JSON.** Chuyển `$records` sang JSON bằng `ConvertTo-Json`. Thêm bản ghi thứ ba, kiểm tra hình dạng đầu ra và trường `Bytes` còn là số không.

**Bài 6 — Out-String.** Tạo một chuỗi báo cáo bằng `Format-Table | Out-String`. Thử phân tích lại để lấy `Bytes`, giải thích vì sao không nên dùng chuỗi ấy thay đối tượng.

**Bài 7 — Tên tệp có dấu cách.** Trong thư mục thử, tạo tên tệp có dấu cách. Chứng minh cách `ls -l | awk '{print $9}'` không an toàn; thay bằng vòng lặp Bash có quoting.

**Bài 8 — Byte và màu.** Chạy `printf '\033[31mERROR\033[0m\n' | od -An -tx1`. Xác định byte ESC và giải thích vì sao parser máy có thể sai nếu nhận ANSI escape.

**Bài 9 — Locale.** So sánh `date`, `LC_ALL=C date` và `date -u +%Y-%m-%dT%H:%M:%SZ` trên môi trường có hỗ trợ. Nêu trường hợp nào phù hợp hơn cho giao thức có định dạng thời gian xác định.

**Bài 10 — JSON và stderr.** Tạo hai tệp Python `emit_records.py`, `consume_records.py`. Chạy pipeline thường rồi thử `2>&1` ở bên phát. Vì sao một trường hợp có thể làm hỏng JSON?

**Bài 11 — Kiểm tra mã thoát.** Dùng `PIPESTATUS` hoặc `pipefail` để nhận biết một chương trình phát dữ liệu thất bại trước khi chương trình nhận hoàn tất. Phân biệt “có dữ liệu” với “xử lý thành công”.

**Bài 12 — PowerShell và native CLI.** Chạy Python phát JSON, dùng `ConvertFrom-Json` và lọc `bytes -ge 1000`. Vì sao PowerShell không tự coi stdout native là đối tượng chỉ vì nội dung trông giống JSON?

**Bài 13 — Encoding.** Ghi tệp CSV có tiếng Việt trong PowerShell. Kiểm tra phiên bản shell, BOM/encoding và giải thích vì sao nhìn thấy tiếng Việt đúng trên terminal chưa chứng minh tệp có đúng byte.

**Bài 14 — Thiết kế CLI.** Thiết kế một công cụ có hai chế độ `report` và `export --format json`. Xác định rõ schema dữ liệu, thông điệp stderr, mã thoát, đơn vị kích thước và cách kiểm tra đầu ra.

## 29. Ghi nhớ

- **Dữ liệu đầu ra không đồng nghĩa với cách nó được trình bày trên terminal.** Bảng căn cột, màu và giá trị làm tròn chủ yếu phục vụ con người.
- **PowerShell pipeline giữa các cmdlet thường truyền đối tượng.** Dùng `Where-Object`, `Select-Object`, `Sort-Object` trước khi format.
- **`Format-Table` và `Format-List` phục vụ hiển thị**, không phải bước chuẩn bị đối tượng cho `Export-Csv` hoặc `ConvertTo-Json`.
- **`Out-String` tạo văn bản đã format**, không giữ nguyên đối tượng dữ liệu.
- **Trong Bash, stdout của tiện ích là byte/văn bản**, nhưng `ls -l`, `df -h` và bảng `ps` không phải mặc định là giao thức dữ liệu máy đọc ổn định.
- **Dùng JSON/CSV/JSON Lines hoặc API phù hợp**, xác định schema, encoding, kiểu dữ liệu, đơn vị và cách phân cách trường.
- **Stdout dành cho dữ liệu, stderr cho chẩn đoán, mã thoát cho trạng thái** khi xây dựng CLI có đầu ra máy đọc được.
- **Kiểm tra TTY, màu ANSI, locale, múi giờ và newline** khi kết quả khác giữa terminal, redirect, pipe, IDE và CI.
- **Đừng parse bảng hiển thị nếu có thể giữ đối tượng hoặc dùng định dạng trao đổi có hợp đồng rõ ràng.**

Khi phân biệt được **dữ liệu đầu ra** với **định dạng chỉ dành cho hiển thị**, bạn có thể xây dựng pipeline Bash–PowerShell đáng tin cậy, giữ đúng kiểu dữ liệu và ranh giới bản ghi, đồng thời dễ chẩn đoán lỗi giữa máy phát triển, terminal, container và hệ thống tự động hóa.
