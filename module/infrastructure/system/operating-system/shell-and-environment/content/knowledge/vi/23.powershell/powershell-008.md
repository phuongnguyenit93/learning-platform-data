# Phân biệt định dạng hiển thị và dữ liệu truyền cho lệnh sau

Khi chạy `Get-Process` trong PowerShell, màn hình thường hiện một bảng các tiến trình. Nhìn bảng này, người mới học dễ tưởng rằng `Get-Process` “trả về bảng văn bản”. Thực tế, **PowerShell thường truyền các đối tượng (objects) qua pipeline**; bảng chỉ là cách hệ thống hiển thị tạo ra khi kết quả đến cuối pipeline.

Sự khác biệt trở nên quan trọng khi nối thêm một lệnh. `Get-Process | Sort-Object CPU` có thể sắp xếp **các đối tượng tiến trình** theo property `CPU`. Nhưng `Get-Process | Format-Table | Sort-Object CPU` không còn cùng ý nghĩa: `Format-Table` đã chuyển đối tượng thành **các bản ghi định dạng** dùng cho output system. Lệnh sau không còn xử lý những process object ban đầu.

Bài **“Phân biệt định dạng hiển thị và dữ liệu truyền cho lệnh sau”**, thuộc chương **PowerShell**, là một phần của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Bên cạnh đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và điều khiển tiến trình, người học cần hiểu rõ **điều gì thực sự đi qua pipeline** khi tự động hóa PowerShell và khi kết nối với công cụ kiểu Bash.

> **Nguyên tắc trọng tâm:** **Biến đổi hoặc chọn dữ liệu trước; định dạng để người đọc sau cùng.** `Select-Object`, `Where-Object`, `Sort-Object` và `Group-Object` phục vụ xử lý đối tượng. `Format-Table`, `Format-List` và `Format-Wide` phục vụ **biểu diễn**, thường nên ở cuối chuỗi khi đích là màn hình. Xuất dữ liệu dùng `Export-Csv`, `ConvertTo-Json` hoặc serializer phù hợp; đừng lấy văn bản trình bày để thay thế dữ liệu có cấu trúc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **PowerShell object pipeline**, **formatting system** và **terminal/host rendering**.
- Phân biệt object mang property thật với **text hiển thị** của object.
- Sử dụng `Get-Member`, `Select-Object` và biểu thức property để kiểm tra dữ liệu thực tế.
- Giải thích vì sao `Get-Process` hiện bảng nhưng `Get-Process | Where-Object ...` vẫn lọc theo property.
- Dùng `Format-Table`, `Format-List`, `Format-Wide` và `Format-Custom` đúng chỗ.
- Nhận diện các đối tượng định dạng nội bộ khi đặt `Format-*` giữa pipeline.
- Sắp xếp, lọc, nhóm, đo lường và tính toán **trước** bước định dạng.
- Phân biệt `Out-Host`, `Out-String`, `Out-File`, `Out-Null` và `Write-Host`.
- Xuất CSV/JSON đúng thứ tự, tránh file chỉ chứa metadata định dạng.
- Hiểu sự khác nhau giữa dữ liệu có kiểu và chuỗi sau serialization/stringification.
- Kiểm soát ảnh hưởng của độ rộng cửa sổ, ellipsis, wrapping và `-AutoSize`.
- Phân biệt success output, error/warning/information streams và output của chương trình native.
- So sánh pipeline truyền object của PowerShell với pipeline byte/text của Bash và `cmd.exe`.
- Xây script xuất **data cho máy đọc** đồng thời in **báo cáo dễ đọc cho người** mà không trộn lẫn.
- Chẩn đoán lỗi “đã `Format-Table` nên không truy cập được property”, “CSV có `ClassId2e4f51ef...`”, “JSON chỉ là chuỗi bảng”, và “giá trị bị cắt trên màn hình”.
- Thực hành các bài tập có đáp án và kiểm tra kết quả ở từng ranh giới pipeline.

## 2. Mô hình ba lớp: dữ liệu, định dạng, hiển thị

Một PowerShell pipeline có thể đi qua ba lớp:

~~~mermaid
flowchart LR
    A["Cmdlet tạo objects"] --> B["Lọc / chọn / tính / sắp xếp objects"]
    B --> C{"Đích?"}
    C -->|Dữ liệu| D["Export-Csv / ConvertTo-Json / API"]
    C -->|Người đọc| E["Format-Table / Format-List ..."]
    E --> F["Out-Host / màn hình / Out-String"]
    D --> G["File/chuỗi dữ liệu có schema"]
    F --> H["Văn bản trình bày, độ rộng và layout"]
~~~

| Lớp | Mục đích | Ví dụ |
| --- | --- | --- |
| **Objects** | Dữ liệu có property, kiểu, method; xử lý bằng pipeline | `[pscustomobject]@{ Name='A'; Count=2 }` |
| **Formatting** | Chọn cách sắp đặt cho người đọc | `Format-Table Name,Count` |
| **Rendering/output** | Đưa biểu diễn tới host, text string, file hoặc device | `Out-Host`, `Out-String`, `Out-File` |

Quan trọng nhất là bước **formatting** không đồng nghĩa với việc “chọn hai property cho các cmdlet kế tiếp”. Dù màn hình có hai cột, chuỗi pipeline sau `Format-Table` không còn mang cùng những property data mà `Select-Object` giữ.

## 3. Bộ dữ liệu mẫu nhất quán và không gây tác dụng phụ

Để phân biệt rõ format và data, dùng **dữ liệu trong bộ nhớ** thay vì phụ thuộc vào process đang có trên máy.

~~~powershell
$items = @(
    [pscustomobject]@{
        Name = 'alpha'
        Category = 'api'
        Count = 12
        Enabled = $true
    }
    [pscustomobject]@{
        Name = 'beta'
        Category = 'worker'
        Count = 3
        Enabled = $false
    }
    [pscustomobject]@{
        Name = 'gamma'
        Category = 'api'
        Count = 25
        Enabled = $true
    }
)
~~~

Các object có cùng schema:

| Property | Kiểu kỳ vọng | Vai trò |
| --- | --- | --- |
| `Name` | String | Mã mục |
| `Category` | String | Nhóm |
| `Count` | Integer | Số lượng |
| `Enabled` | Boolean | Trạng thái |

Dùng dữ liệu này suốt bài giúp tránh hiểu sai vì `Get-Process` có thể trả property phụ thuộc hệ điều hành, phiên PowerShell, quyền truy cập hoặc trạng thái process thực.

### In ra màn hình

~~~powershell
$items
~~~

PowerShell có thể tự biểu diễn các object thành bảng hoặc danh sách thích hợp. **Bạn chưa gọi `Format-Table`**, nhưng vẫn nhìn thấy một cách trình bày dạng bảng: đây là **automatic formatting**.

## 4. Khi gõ biến trong console, cái gì được truyền?

~~~powershell
$items
~~~

Trong PowerShell, một expression đứng riêng ở vị trí phát output có thể gửi giá trị vào **success output stream**. Console nhận chúng ở cuối pipeline và format để người dùng đọc.

Thử:

~~~powershell
$items | Get-Member
~~~

Bạn sẽ thấy kiểu object, property và member được PowerShell nhận diện. Điều này cho biết thứ đi qua pipeline **không phải ba dòng văn bản được phân cột sẵn**.

### Xem kiểu và property một phần tử

~~~powershell
$items[0].GetType().FullName
$items[0].Count
$items[0].Enabled
~~~

Với `[pscustomobject]`, tên kiểu .NET của wrapper và tập property do bạn tạo là hai khía cạnh khác nhau. Đối với việc tìm schema, `Get-Member` hoặc liệt kê `PSObject.Properties` thường hữu ích hơn chỉ nhìn `GetType()`.

~~~powershell
$items[0].PSObject.Properties |
    Select-Object Name, MemberType, TypeNameOfValue, Value
~~~

Lệnh này xem **metadata property** của một object. Chính kết quả của lệnh cũng là object và có thể tiếp tục được PowerShell format khi hiển thị.

## 5. Object pipeline khác text pipeline

Trong Bash, pipeline thường truyền **byte streams** qua file descriptors:

~~~bash
printf '%s\n' alpha beta gamma | grep beta
~~~

`grep` nhận bytes/text qua stdin rồi tạo bytes/text ra stdout.

Trong PowerShell với cmdlet:

~~~powershell
$items |
    Where-Object { $_.Count -gt 10 } |
    Sort-Object Count |
    Select-Object Name, Count
~~~

`Where-Object` và `Sort-Object` nhận **PowerShell objects** từ success stream, còn `Select-Object` tạo projection mới gồm property được chọn. Khi terminal hiển thị bảng hai cột là việc của hệ định dạng ở **cuối** chuỗi.

### So sánh khái niệm

| Khía cạnh | Pipeline Bash thông thường | Pipeline PowerShell giữa cmdlets |
| --- | --- | --- |
| Đơn vị truyền | Byte stream/line text do ứng dụng tự diễn giải | Object instances |
| Cần parse text để lấy trường? | Thường có, trừ khi dùng định dạng structured hoặc binary protocol | Thường không, nếu cmdlet phát property đúng |
| Bảo toàn kiểu Number/Boolean? | Không mặc định qua text stream | Có thể giữ kiểu/property qua các bước |
| Hiển thị table đồng nghĩa table là dữ liệu? | Phụ thuộc chương trình, thường text | **Không** |
| Khi sang native executable | stdin/stdout dạng stream theo bridge | Phải chuyển đổi theo cách PowerShell/native tương tác |

**Không khẳng định PowerShell luôn truyền object giữa mọi process.** Khi pipeline đi qua **native executable**, có ranh giới chuyển đổi với text/byte streams. Phần đó được xử lý riêng ở cuối bài.

## 6. Automatic formatting: bảng không phải dữ liệu

Ví dụ:

~~~powershell
Get-Process | Select-Object -First 3
~~~

Có thể bạn thấy các cột như `Handles`, `CPU`, `Id` hoặc `ProcessName`. Đó là **default view** mà PowerShell chọn cho kiểu object và môi trường.

Một process object thường có nhiều property hơn số cột hiện ra:

~~~powershell
Get-Process |
    Select-Object -First 1 |
    Get-Member -MemberType Properties
~~~

### Default view không phải schema

PowerShell dùng những thông tin như type names, format views, default display property sets, host width và nội dung collection để chọn cách hiển thị. Do đó:

- Không hiển thị `Path` không có nghĩa property `Path` không tồn tại.
- Một property hiện trống có thể là `$null`, không có quyền đọc hoặc không được format.
- Bảng có thể chỉ hiện vài property.
- Column width khác giữa hai terminal không nhất thiết dữ liệu khác.
- Chạy command trong script/CI với redirected output có thể thay render.

**Muốn biết dữ liệu thật, quan sát property**, không suy luận từ cột mà terminal tự chọn.

## 7. `Get-Member`: kiểm tra dữ liệu khi chưa format

~~~powershell
$items | Get-Member
~~~

`Get-Member` cho thấy những member trên object **đang đi vào cmdlet**, như NoteProperty, Property, ScriptProperty hoặc Method.

### Khi cần xem đúng một object collection

~~~powershell
Get-Member -InputObject $items
~~~

Với `-InputObject`, bạn hỏi về **chính array** thay vì các phần tử đã được pipeline enumerate. So sánh:

~~~powershell
$items | Get-Member
Get-Member -InputObject $items
~~~

Một lệnh mô tả phần tử, lệnh còn lại có thể mô tả array/collection. Đây là khác biệt về **pipeline enumeration**, không phải formatter.

### Hãy kiểm tra điểm nghi vấn trước khi lỗi xuất hiện

~~~powershell
$items | Select-Object Name, Count | Get-Member
~~~

và:

~~~powershell
$items | Format-Table Name, Count | Get-Member
~~~

Kết quả ở hai phía **khác bản chất**, bởi vì `Format-Table` không phát data objects gốc.

## 8. `Select-Object`: chọn dữ liệu, không chỉ trình bày

~~~powershell
$selected = $items | Select-Object Name, Count

$selected | Get-Member
$selected[0].Name
$selected[0].Count
~~~

`Select-Object` tạo objects mới với những property đã chọn. Các command sau có thể dùng `.Count`, sắp xếp theo số hoặc export ra CSV.

~~~powershell
$selected |
    Where-Object { $_.Count -ge 10 } |
    Sort-Object Count -Descending
~~~

Với calculated properties:

~~~powershell
$items | Select-Object Name, Category, @{Name='DoubleCount'; Expression={$_.Count * 2}}
~~~

Giá trị của `DoubleCount` vẫn là **dữ liệu**, không phải chuỗi text bố cục table.

### Không hiểu lầm `Select-Object -ExpandProperty`

~~~powershell
$items | Select-Object -ExpandProperty Name
~~~

Lệnh này phát **các giá trị chuỗi** từ property `Name`, không phải PSCustomObject vẫn có `Category` hay `Count`. Nó là biến đổi dữ liệu có chủ đích, khác `Format-Table` nhưng cũng có thể làm mất các property khác.

## 9. `Format-Table`: biến object thành format records

~~~powershell
$items | Format-Table Name, Count
~~~

Ở cuối pipeline, câu lệnh này phù hợp để **hiển thị một bảng dễ đọc**.

Nhưng:

~~~powershell
$formatted = @($items | Format-Table Name, Count)
$formatted | Get-Member
~~~

Lúc này `$formatted` chứa các đối tượng định dạng nội bộ, không phải data objects có các property `Name` và `Count` ban đầu.

Một số tên type có thể gặp:

~~~text
Microsoft.PowerShell.Commands.Internal.Format.FormatStartData
Microsoft.PowerShell.Commands.Internal.Format.GroupStartData
Microsoft.PowerShell.Commands.Internal.Format.FormatEntryData
Microsoft.PowerShell.Commands.Internal.Format.GroupEndData
Microsoft.PowerShell.Commands.Internal.Format.FormatEndData
~~~

Đây là **đầu vào cho PowerShell output system**, không phải schema data bạn nên lọc hoặc serialize làm output nghiệp vụ.

### Kết luận quan trọng

`Format-Table` không chỉ “đặt chế độ bảng” cho object đi tiếp. Nó tạo **dữ liệu mô tả việc trình bày**. Hầu hết các cmdlet xử lý đối tượng **không nên được đặt sau `Format-Table`**.

## 10. Sai lầm: format trước rồi sort

Sai:

~~~powershell
$items |
    Format-Table Name, Count |
    Sort-Object Count
~~~

Lệnh `Sort-Object` trong đoạn trên không còn sắp xếp các item theo property `Count` của bộ dữ liệu gốc. Nó nhận **format records**.

Đúng:

~~~powershell
$items |
    Sort-Object Count -Descending |
    Format-Table Name, Count
~~~

Nếu cần tiếp tục xử lý machine-readable:

~~~powershell
$sorted = $items | Sort-Object Count -Descending
$sorted | Export-Csv -LiteralPath './items.csv' -NoTypeInformation
~~~

**Quy tắc:** Tính toán → lọc → sắp xếp → chọn fields → xuất dữ liệu hoặc format cuối. Không bắt đầu bằng formatter rồi cố “lấy lại” dữ liệu bằng parsing text.

## 11. Sai lầm: format trước rồi where

Sai:

~~~powershell
$items |
    Format-Table Name, Count |
    Where-Object { $_.Count -gt 10 }
~~~

`$_.Count` ở đây **không còn là property Count của mỗi item**. Kết quả có thể rỗng hoặc không có ý nghĩa.

Đúng:

~~~powershell
$items |
    Where-Object { $_.Count -gt 10 } |
    Format-Table Name, Count
~~~

Nếu cần cả tổng và danh sách:

~~~powershell
$filtered = @($items | Where-Object { $_.Count -gt 10 })

$filtered | Format-Table Name, Count
$filtered.Count
~~~

`$filtered.Count` là **số lượng item** trong array, trong khi `$filtered[0].Count` là property nghiệp vụ trên object đầu tiên. Hai khái niệm cần phân biệt khi biến và property đều tên Count.

## 12. Sai lầm: format rồi đo lường

Sai:

~~~powershell
$items | Format-Table Name, Count | Measure-Object
~~~

`Measure-Object` sẽ đo **số lượng format records** hoặc xử lý record không mang schema nghiệp vụ; con số không còn phản ánh số item theo ý định.

Đúng:

~~~powershell
$items | Measure-Object
$items | Measure-Object -Property Count -Sum -Average -Maximum
~~~

Các giá trị như `Sum`, `Average`, `Maximum` nằm trong **object kết quả `Measure-Object`**:

~~~powershell
$summary = $items | Measure-Object -Property Count -Sum -Average

$summary.Count
$summary.Sum
$summary.Average
~~~

Màn hình có thể in bảng property của kết quả nhưng kết quả vẫn là object. Không cần parse dòng `Sum : 40` để lấy số 40.

## 13. `Format-Table` nên đứng ở đâu?

Mẫu phù hợp khi **đích là người đọc**:

~~~powershell
$items |
    Where-Object { $_.Enabled } |
    Sort-Object Count -Descending |
    Select-Object Name, Category, Count |
    Format-Table -AutoSize
~~~

Mẫu phù hợp khi **đích là chương trình khác**:

~~~powershell
$data = $items |
    Where-Object { $_.Enabled } |
    Sort-Object Count -Descending |
    Select-Object Name, Category, Count

$data | ConvertTo-Json -Depth 3
~~~

Lưu ý `ConvertTo-Json` tạo **chuỗi JSON** ở cuối để xuất, không giữ PSCustomObject ở sau lệnh. Nếu còn cần thao tác tiếp theo các field, giữ `$data` làm dữ liệu và serialize **tại ranh giới truyền tải/ghi file**.

### Đưa formatter vào cuối chưa phải lúc nào cũng bắt buộc

Nếu mục tiêu cuối cùng là tạo **file báo cáo văn bản** chứ không phải dữ liệu, `Format-Table | Out-String` hoặc `Out-File` có thể đúng. Nhưng lúc ấy bạn đang sản xuất **document/text presentation**, không phải CSV/JSON schema cho máy đọc.

## 14. Bốn cmdlet định dạng phổ biến

PowerShell có nhiều cách chuẩn bị **presentation records** cho hệ thống output:

| Cmdlet | Mục đích | Khi nên chọn |
| --- | --- | --- |
| `Format-Table` | Các cột, mỗi item thường là một hàng | Xem nhanh tập object có vài property |
| `Format-List` | Mỗi item dưới dạng danh sách tên/value | Xem property dài hoặc nhiều trường |
| `Format-Wide` | Nhiều cột, thường một property/item | Liệt kê tên, nhãn hoặc đường dẫn ngắn |
| `Format-Custom` | Hiển thị cấu trúc lồng theo chiều sâu | Chẩn đoán object phức tạp bằng mắt |

Ví dụ dùng cùng bộ dữ liệu:

~~~powershell
$items | Format-Table Name, Category, Count
$items | Format-List Name, Category, Count, Enabled
$items | Format-Wide -Property Name -Column 2
$items | Format-Custom -Depth 2
~~~

### Chúng giống nhau ở điểm nào?

**Đều phục vụ hiển thị**. Sau một `Format-*`, pipeline không còn giữ nguyên những data objects ban đầu để `Where-Object`, `Export-Csv` hoặc `Group-Object` xử lý một cách bình thường.

### Chúng khác `Select-Object` thế nào?

~~~powershell
$items | Select-Object Name, Count
~~~

vẫn phát object dữ liệu. Ngược lại:

~~~powershell
$items | Format-List Name, Count
~~~

phát thông tin bố cục cho output system. Cả hai **trông tương tự trên màn hình** trong một số trường hợp nhưng không giống ở điểm dữ liệu truyền đi.

## 15. `Format-List` không phải object “được biến thành hashtable”

Một lệnh:

~~~powershell
$items[0] | Format-List *
~~~

có thể hiển thị:

~~~text
Name     : alpha
Category : api
Count    : 12
Enabled  : True
~~~

Đó là **văn bản hiển thị**, không phải dữ liệu dictionary/hashtable được truyền tiếp. Bạn không thể dùng:

~~~powershell
$items[0] | Format-List * | ForEach-Object { $_.Count }
~~~

rồi kỳ vọng lấy con số 12 từ bản ghi formatting.

Đúng:

~~~powershell
$items[0].Count
~~~

hoặc:

~~~powershell
$items | Select-Object -Property Name, Count
~~~

### Khi nào `Format-List *` hữu ích?

Để xem nhanh nhiều property của object trên màn hình hoặc ghi **báo cáo đọc bằng mắt** trong môi trường kiểm thử. Nhưng với các object chứa token, credential hoặc thông tin riêng tư, `*` có thể hiển thị những property bạn không định tiết lộ. Đối với log cần chia sẻ, hãy chọn property an toàn.

## 16. `Format-Table -AutoSize` và chi phí phải chờ dữ liệu

~~~powershell
$items | Format-Table Name, Category, Count -AutoSize
~~~

`-AutoSize` cho phép hệ thống định dạng xác định độ rộng cột dựa trên dữ liệu đầu vào. Nhược điểm: **có thể phải chờ thu thập đầu vào trước khi hiển thị**, làm tăng độ trễ và sử dụng bộ nhớ, đặc biệt khi pipeline rất dài hoặc phát dữ liệu liên tục.

### Ví dụ stream dài

~~~powershell
1..1000 | ForEach-Object {
    [pscustomobject]@{
        Index = $_
        Label = ('item-{0}' -f $_)
    }
} | Format-Table -AutoSize
~~~

Với một luồng không kết thúc, `-AutoSize` không phải lựa chọn tốt cho việc quan sát dữ liệu ngay khi đến.

### `-Wrap` và cách nhìn cột dài

~~~powershell
$items | Format-Table Name, Category, Count -Wrap
~~~

`-Wrap` cho phép một số nội dung ô dài xuống dòng thay vì bị cắt ngang, tùy bối cảnh hiển thị. Nó có thể làm bảng cao hơn, nhưng **không sửa kiểu hay giá trị property**.

**Nguyên tắc:** Không dùng `-AutoSize` chỉ để khắc phục một bug “mất dữ liệu”. Nếu cần dữ liệu đầy đủ, dùng property access/serializer; bảng chỉ là trình bày.

## 17. Giá trị bị cắt trên màn hình không có nghĩa object bị cắt

Giả sử có tên rất dài:

~~~powershell
$longItem = [pscustomobject]@{
    Name = 'a-very-long-service-name-used-for-diagnostics'
    Count = 20
}

$longItem | Format-Table Name, Count
~~~

Trong terminal hẹp, PowerShell có thể rút ngắn cột bằng dấu ba chấm hoặc thay cách layout.

Kiểm tra dữ liệu thật:

~~~powershell
$longItem.Name
$longItem.Name.Length
~~~

Một số cách hiển thị:

~~~powershell
$longItem | Format-List Name, Count
$longItem | Format-Table Name, Count -Wrap
$longItem | Format-Table Name, Count | Out-String -Width 160
~~~

Những cách này thay **biểu diễn**, không làm giá trị nguồn dài thêm hoặc tạo ra các byte đã bị cắt khỏi chuỗi gốc.

### Có hai loại “cắt” khác nhau

1. **Truncation chỉ ở view:** object gốc vẫn đầy đủ, có thể truy cập property.
2. **Truncation ở dữ liệu đầu vào/serializer/CLI:** thông tin đã mất từ nguồn, tăng độ rộng bảng không cứu được.

Muốn phân biệt, inspect property thật bằng `.Length`, `Get-Member`, so giá trị trước formatter hoặc lưu structured data.

## 18. `-GroupBy` của Format-Table khác `Group-Object`

Hai lệnh trông giống nhau nhưng khác mục tiêu.

Định dạng nhóm cho người đọc:

~~~powershell
$items |
    Sort-Object Category, Name |
    Format-Table Name, Count -GroupBy Category
~~~

Kết quả có thể gồm phần tiêu đề nhóm và bảng. Nhưng **không tạo nhóm object dữ liệu** cho command sau.

Nhóm dữ liệu thật:

~~~powershell
$groups = $items | Group-Object Category

$groups | Get-Member
$groups | Select-Object Name, Count
~~~

`Group-Object` trả **group information objects** có property như `Name`, `Count` và `Group`. Bạn có thể dùng:

~~~powershell
$groups |
    ForEach-Object {
        [pscustomobject]@{
            Category = $_.Name
            ItemCount = $_.Count
        }
    }
~~~

### Không hiểu nhầm `Count` ở hai tầng

- `$items[0].Count`: giá trị nghiệp vụ của item đầu.
- `$groups[0].Count`: số item thuộc group.
- `$items.Count`: số item trong array.

Tên property giống nhau có thể mang ý nghĩa khác. Hãy đặt tên mới như `ItemCount`, `TotalCount` hoặc `Quantity` khi tạo output schema.

## 19. Calculated property trong formatter và trong Select-Object

Cả hai có thể nhận một expression dạng @{Name=...;Expression=...}, nhưng **đầu ra khác nhau**.

Trình bày một cột ảo:

~~~powershell
$items | Format-Table Name, @{
    Label = 'Triple'
    Expression = { $_.Count * 3 }
}
~~~

Ở đây biểu thức được dùng **trong view**, không tạo property mới trên data objects cho bước sau.

Tạo property thật:

~~~powershell
$withTriple = $items | Select-Object Name, @{
    Name = 'Triple'
    Expression = { $_.Count * 3 }
}

$withTriple | Get-Member
$withTriple | Where-Object { $_.Triple -ge 30 }
~~~

Nếu cần định dạng số khi hiển thị:

~~~powershell
$items | Format-Table Name, @{
    Label = 'CountDisplay'
    Expression = { '{0:N0}' -f $_.Count }
}
~~~

`CountDisplay` trong ví dụ là chuỗi trình bày do format expression tạo. Nếu cần tính toán, giữ property `Count` dạng number, không dùng chuỗi với dấu phân cách hàng nghìn làm nguồn tính.

## 20. `Out-Host`: hiển thị, không trả lại dữ liệu pipeline

~~~powershell
$items | Out-Host
~~~

`Out-Host` gửi nội dung được format đến host để hiển thị. Nó **không chuyển tiếp data objects** vào success stream như `Select-Object`.

Ví dụ:

~~~powershell
$result = $items | Out-Host
$null -eq $result
~~~

`$result` thông thường là `$null` vì output đã được tiêu thụ để hiển thị.

### Không đặt Out-Host ở giữa khi còn cần dữ liệu

Sai:

~~~powershell
$items | Out-Host | Export-Csv -LiteralPath './items.csv'
~~~

Bạn đã tiêu thụ data vào host, không để lại các item thực cho exporter.

Đúng:

~~~powershell
$items | Export-Csv -LiteralPath './items.csv' -NoTypeInformation
$items | Format-Table Name, Count | Out-Host
~~~

Chia hai nhánh dùng cùng nguồn dữ liệu đã được lưu. Ví dụ này sẽ tạo/ghi đè `items.csv` trong thư mục đang chạy; chỉ thực hiện ở thư mục thử và kiểm tra quyền.

## 21. `Out-String`: chuyển presentation thành string

~~~powershell
$text = $items | Format-Table Name, Count | Out-String
$text.GetType().FullName
~~~

`Out-String` tạo **text representation**, thường một chuỗi nhiều dòng chứa bố cục bảng. Từ đây:

~~~powershell
$text | Get-Member
~~~

là đang xem **String**, không phải các item có property `Name` và `Count`.

### `-Stream` tạo các dòng string riêng

~~~powershell
$lines = @(
    $items | Format-Table Name, Count | Out-String -Stream
)

$lines | Get-Member
~~~

`-Stream` làm các dòng output được phát riêng dưới dạng strings. Nhưng các dòng có thể bao gồm header, gạch kẻ, blank lines và khoảng trắng căn lề. Chúng **không phải schema records** như CSV.

### `Out-String -Width`

~~~powershell
$text = $items |
    Format-Table Name, Category, Count |
    Out-String -Width 120
~~~

`-Width` quyết định độ rộng render được yêu cầu; thích hợp cho text report nhưng không biến nội dung thành dữ liệu có cấu trúc. Không parse bằng `-split '  +'` rồi coi đáng tin: cột/spacing thay đổi theo width, bản PowerShell và văn bản.

## 22. `Out-File` và redirection `>` tạo text, không phải CSV

Để lưu **báo cáo có bảng**:

~~~powershell
$items |
    Format-Table Name, Category, Count |
    Out-File -LiteralPath './items-report.txt' -Width 120 -Encoding utf8
~~~

Đây là tệp **văn bản để người đọc**, không phải các objects được serialize đủ property.

Ngược lại để lưu **dữ liệu**:

~~~powershell
$items |
    Select-Object Name, Category, Count, Enabled |
    Export-Csv -LiteralPath './items-data.csv' -NoTypeInformation -Encoding utf8
~~~

### `>` trong PowerShell

~~~powershell
$items > './display.txt'
~~~

Khi redirect output của **PowerShell objects**, tệp được tạo như output text của hệ thống, không phải CSV/JSON có schema đầy đủ. Không dựa vào `>` để “xuất object”.

**Ngoại lệ phiên bản quan trọng:** PowerShell 7.4+ có thay đổi liên quan byte-preserving redirection đối với stdout của **native commands**. Quy tắc đó **không làm cho object pipeline thành structured file**; hãy phân biệt lệnh PowerShell và native executable.

### Vấn đề encoding

`-Encoding utf8` giúp chỉ định encoding cho nhiều exporter/output cmdlets. Chi tiết BOM và default encoding khác giữa Windows PowerShell 5.1 và PowerShell 7+. Với chương trình downstream yêu cầu một dạng UTF-8 cụ thể, cần xác minh trên phiên thực tế, không chỉ dựa vào phần mở rộng file.

## 23. `Out-Null`: bỏ qua success objects khi đã biết mình không cần

~~~powershell
$items | Out-Null
~~~

`Out-Null` tiêu thụ output của success pipeline và không hiện giá trị. Nó không tạo format records để dùng tiếp.

Một ví dụ công việc:

~~~powershell
New-Item -ItemType Directory -Path './demo-output' -Force | Out-Null
~~~

Lệnh có thể tạo thư mục; chỉ dùng trong sandbox đã chọn. `Out-Null` chỉ bỏ qua object trả về của `New-Item`, **không tự chặn mọi warning/error**, không ngăn tạo thư mục và không làm biến mất mã lỗi của operation.

### Không dùng `Out-Null` để che thất bại

~~~powershell
# Bỏ output không làm lỗi biến thành thành công:
# Invoke-SomeOperation | Out-Null
~~~

Nếu cần phản ứng với lỗi, phải phân biệt non-terminating error, terminating exception, `-ErrorAction Stop` và native exit code. Đừng coi “màn hình không có text” là tác vụ đã thành công.

## 24. `Write-Output` và `Write-Host` có hợp đồng khác nhau

~~~powershell
Write-Output 'hello'
~~~

`Write-Output` đưa string/object vào **success output stream**. Nó có thể được lưu biến, pipe đến `ForEach-Object` hoặc redirect như dữ liệu thông thường.

~~~powershell
Write-Host 'hello'
~~~

`Write-Host` chủ yếu dùng để **hiển thị cho người dùng qua host**; trong PowerShell hiện đại nó liên quan **information stream**, nhưng không có ý định phát success objects vào pipeline để cmdlet sau xử lý.

Ví dụ:

~~~powershell
$fromOutput = Write-Output 'alpha'
$fromHost = Write-Host 'beta'

$fromOutput
$null -eq $fromHost
~~~

Thường `$fromOutput` là `'alpha'`, còn `$fromHost` không có data object tương ứng trong success stream. `Write-Host` vẫn có thể hiện text trên terminal.

### Dùng trong function

Sai nếu caller cần object:

~~~powershell
function Get-StatusWrong {
    Write-Host 'ready'
}

$result = Get-StatusWrong
~~~

Caller không nhận `'ready'` như success data object.

Đúng:

~~~powershell
function Get-Status {
    [pscustomobject]@{
        State = 'ready'
        Ok = $true
    }
}

$result = Get-Status
$result.Ok
~~~

Log thông tin nên dùng `Write-Verbose`, `Write-Information` hoặc `Write-Warning` phù hợp, thay vì trộn log text vào success data.

## 25. `Write-Host` cũng không nên được hiểu đơn giản là stdout native

PowerShell có nhiều **streams của chính PowerShell**, với success stream (1), error (2), warning (3), verbose (4), debug (5), information (6) và các cơ chế host/progress khác.

Một số cmdlet:

~~~powershell
Write-Output 'data'
Write-Warning 'warning'
Write-Verbose 'verbose detail' -Verbose
Write-Information 'information detail' -InformationAction Continue
Write-Host 'for human eyes'
~~~

Các dòng này **không có cùng ngữ nghĩa dữ liệu**.

### Vì sao điều này liên quan formatter?

- `Write-Output` phát object để được format khi đến cuối.
- `Write-Host` chủ yếu viết để hiển thị; không dành cho `Where-Object`.
- `Write-Warning` và `Write-Error` truyền thông tin chẩn đoán trên streams khác success.
- `Format-Table` xử lý success objects, không biến toàn bộ warning/error/progress thành fields của object dữ liệu.

Có thể redirect streams theo cú pháp PowerShell như `2>` hoặc `6>` trong các tình huống phù hợp. Nhưng **merge streams** có thể làm dữ liệu máy đọc lẫn error records hoặc text chẩn đoán; không tự động nhập tất cả vào một file CSV và kỳ vọng vẫn hợp lệ.

## 26. `Tee-Object`: giữ pipeline nhưng tệp thường vẫn là text

~~~powershell
$items |
    Tee-Object -FilePath './preview.txt' |
    Where-Object { $_.Count -gt 10 } |
    Select-Object Name, Count
~~~

`Tee-Object` giúp lưu một bản hiển thị/ghi file theo cơ chế cmdlet trong khi **vẫn chuyển tiếp objects** cho lệnh sau. Nhưng nội dung file `preview.txt` **không tự là một serialization schema đầy đủ**.

### Nếu cần CSV và vẫn tiếp tục pipeline

Có thể phân nhánh rõ:

~~~powershell
$data = @($items | Where-Object { $_.Count -gt 10 })

$data | Export-Csv -LiteralPath './filtered.csv' -NoTypeInformation
$data | Sort-Object Count -Descending | Format-Table Name, Count
~~~

Mô hình lưu `$data` làm nguồn truth dễ đọc và dễ xác minh hơn parse file từ Tee-Object.

### Đừng nhầm `Tee-Object` với tee của Bash

Bash `tee` nhận và phát **byte stream**; PowerShell `Tee-Object` nhận và phát **objects trên success stream**. Khi cả hai viết file text, phương pháp biểu diễn có thể khác. Quan trọng là xác định dữ liệu đầu vào của chúng.

## 27. `Export-Csv`: xuất property của object, không xuất bảng đã format

Mẫu đúng:

~~~powershell
$items |
    Select-Object Name, Category, Count, Enabled |
    Export-Csv -LiteralPath './items.csv' -NoTypeInformation -Encoding utf8
~~~

File CSV có header và các field data theo schema được chọn, ví dụ ý tưởng:

~~~csv
"Name","Category","Count","Enabled"
"alpha","api","12","True"
"beta","worker","3","False"
"gamma","api","25","True"
~~~

Đây là **biểu diễn văn bản CSV**, không phải object PowerShell còn sống. Import lại:

~~~powershell
$restored = Import-Csv -LiteralPath './items.csv'
$restored | Get-Member
~~~

Nhiều property sau `Import-Csv` là **string**, kể cả `Count` trước đó là integer và `Enabled` là Boolean. Nếu cần tính toán, chuyển kiểu có kiểm soát:

~~~powershell
$restored | ForEach-Object {
    [pscustomobject]@{
        Name = $_.Name
        Category = $_.Category
        Count = [int]$_.Count
        Enabled = [bool]::Parse($_.Enabled)
    }
}
~~~

Trong nguồn dữ liệu không tin cậy, chuyển kiểu có thể lỗi; dùng validation và error handling thay vì ép kiểu bừa bãi.

## 28. Bẫy nổi tiếng: `Format-Table | Export-Csv`

Không làm:

~~~powershell
$items | Format-Table Name, Count | Export-Csv -LiteralPath './wrong.csv'
~~~

Exporter sẽ nhìn thấy các **formatting records** và xuất property của chúng. Bạn có thể gặp các field hoặc giá trị nội bộ như `ClassId2e4f51ef...`, `shapeInfo` hoặc metadata khác, thay vì `Name`, `Count`.

### Vì sao lại xảy ra?

`Export-Csv` không “nhìn bảng trên màn hình” rồi đọc ngược các ô. Nó nhận object từ pipeline và liệt kê property trên object ấy. Sau `Format-Table`, object đã là **format records**, không phải dữ liệu nghiệp vụ.

Đúng:

~~~powershell
$items |
    Select-Object Name, Count |
    Export-Csv -LiteralPath './correct.csv' -NoTypeInformation
~~~

Tương tự, `ConvertTo-Json` sau `Format-Table` cũng sẽ serialize các record trình bày, chứ không biến chúng thành JSON schema bạn muốn.

## 29. `ConvertTo-Json`: dữ liệu có schema, không phải ảnh chụp terminal

Để xuất JSON cho API, chương trình khác hoặc test:

~~~powershell
$exportData = @(
    $items |
        Select-Object Name, Category, Count, Enabled
)

$json = ConvertTo-Json -InputObject $exportData -Depth 4
$json
~~~

JSON kỳ vọng biểu diễn các object dữ liệu:

~~~json
[
  {
    "Name": "alpha",
    "Category": "api",
    "Count": 12,
    "Enabled": true
  },
  {
    "Name": "beta",
    "Category": "worker",
    "Count": 3,
    "Enabled": false
  },
  {
    "Name": "gamma",
    "Category": "api",
    "Count": 25,
    "Enabled": true
  }
]
~~~

`-InputObject $exportData` giúp biểu diễn đúng **mảng dữ liệu** trong ví dụ. Khi đưa object qua pipeline, PowerShell có cơ chế enumerate; với tập chỉ có một phần tử, cần kiểm tra xem consumer muốn **JSON object** hay **JSON array**.

### Vì sao `-Depth` quan trọng?

`ConvertTo-Json` có giới hạn chiều sâu serialization mặc định. Với dữ liệu lồng, nếu depth không đủ, nested values có thể bị biến thành chuỗi/mô tả không như schema mong đợi. Chỉ định depth phù hợp với cấu trúc và kiểm tra output. Không đặt depth quá lớn tùy tiện khi dữ liệu phức tạp/vòng tham chiếu.

### JSON không phải PowerShell object

Sau `ConvertTo-Json`:

~~~powershell
$json.GetType().FullName
~~~

bạn thường có **System.String**. Khi cần lấy lại dữ liệu:

~~~powershell
$parsed = $json | ConvertFrom-Json

$parsed[0].Name
$parsed[0].Count
~~~

`ConvertFrom-Json` tạo các object/collection từ văn bản JSON. Kiểu số/ngày có thể phụ thuộc parser và version; không giả định khôi phục chính xác mọi .NET type/method ban đầu.

## 30. Không nhầm `ConvertTo-Json` với `Format-List | Out-String`

So sánh:

~~~powershell
# Dữ liệu JSON
$items | Select-Object Name, Count | ConvertTo-Json
~~~

và:

~~~powershell
# Văn bản trình bày cho người xem
$items | Format-List Name, Count | Out-String
~~~

Hai kết quả đều có thể là **String**, nhưng chỉ chuỗi đầu được tạo theo **quy tắc JSON serialization** có key/value schema. Chuỗi thứ hai phụ thuộc vào **formatter**, line breaks, spacing, header và width.

Không làm:

~~~powershell
$text = $items | Format-List Name, Count | Out-String
$text | ConvertTo-Json
~~~

nếu mục tiêu là danh sách JSON records. Kết quả sẽ là **JSON string chứa văn bản trình bày**, chứ không phải JSON array of items.

### Kiểm tra cấu trúc thay vì chỉ “file nhìn giống JSON”

~~~powershell
$json = ConvertTo-Json -InputObject $items -Depth 4
$data = $json | ConvertFrom-Json

$data[0].Name
~~~

Nếu bạn không truy cập được property tương ứng sau khi parse, hãy xác minh input serializer **trước khi** đổ lỗi cho JSON formatter.

## 31. CSV và JSON có hợp đồng kiểu dữ liệu khác nhau

| Khía cạnh | CSV | JSON |
| --- | --- | --- |
| Schema | Dòng header/cột theo quy ước | Keys và cấu trúc object/array |
| Kiểu số/Boolean | Thường nhập lại thành **strings** | Có numeric/Boolean/null literals |
| Nested objects | Cần flatten hoặc convention riêng | Hỗ trợ nested arrays/objects |
| Định dạng cho người đọc | Text với delimiter/quote | Text với cú pháp JSON |
| PowerShell cmdlets | `Export-Csv` / `Import-Csv` | `ConvertTo-Json` / `ConvertFrom-Json` |
| Ảnh hưởng độ rộng terminal | Không nên phụ thuộc | Không nên phụ thuộc |
| Khôi phục live .NET methods | Không mặc định | Không mặc định |

### CSV và dấu phân cách theo locale

CSV có thể dùng comma hoặc delimiter khác theo hệ thống/consumer. PowerShell hỗ trợ `-Delimiter` hoặc `-UseCulture` trong những tình huống tương ứng.

~~~powershell
$items |
    Select-Object Name, Category, Count |
    Export-Csv -LiteralPath './items-semicolon.csv' -Delimiter ';' -NoTypeInformation
~~~

Nếu import:

~~~powershell
Import-Csv -LiteralPath './items-semicolon.csv' -Delimiter ';'
~~~

Hãy dùng **cùng delimiter ở hai phía**, và xác nhận encoding/schema theo hợp đồng hệ tiêu thụ.

### CSV formula injection khi mở bằng bảng tính

Một trường dữ liệu không tin cậy bắt đầu bằng các ký tự như `=`, `+`, `-`, `@` có thể được một số chương trình spreadsheet diễn giải thành formula khi import. `Export-Csv` là serializer CSV, **không tự giải quyết mọi vấn đề an toàn của ứng dụng mở file**. Với dữ liệu bên ngoài, cần chính sách escape/sanitization phù hợp **theo spreadsheet consumer** mà không phá dữ liệu gốc trong API.

## 32. Khi muốn giữ PowerShell types: `Export-Clixml`

PowerShell còn có serialization XML dành cho PowerShell:

~~~powershell
$items | Export-Clixml -LiteralPath './items.clixml'

$restored = Import-Clixml -LiteralPath './items.clixml'
$restored | Get-Member
~~~

CLIXML có thể phù hợp khi trao đổi/giữ dữ liệu theo ecosystem PowerShell, với mức độ bảo toàn kiểu tốt hơn plain CSV ở những loại object được hỗ trợ.

Tuy nhiên:

- Không bảo đảm mọi object sẽ giữ nguyên **methods, handles, open connections, runspace state**.
- Nhiều object phức tạp được deserialize thành biểu diễn dữ liệu.
- Không mặc định portable giữa mọi phiên bản PowerShell/.NET/OS và mọi loại object.
- Không đưa CLIXML chứa dữ liệu nhạy cảm vào nơi công khai.
- Không coi mọi CLIXML là “encrypted”. Cơ chế bảo vệ credential/secure string tùy API, user và OS.

**Chọn serializer theo consumer**. Nếu consumer là web API, JSON thường tự nhiên hơn; nếu là PowerShell workflow nội bộ có yêu cầu cụ thể, CLIXML có thể phù hợp.

## 33. Kiểu dữ liệu, format string và culture

Ví dụ:

~~~powershell
$number = 1234.5

$number.GetType().FullName
'{0:N2}' -f $number
~~~

`$number` vẫn là một giá trị numeric, còn biểu thức format trả **chuỗi trình bày**; dấu phân cách hàng nghìn/thập phân có thể phụ thuộc culture.

Nếu lưu:

~~~powershell
$display = '{0:N2}' -f $number
~~~

rồi dùng `$display` cho toán học hoặc gửi vào API kỳ vọng số, bạn đã buộc downstream xử lý **text** và có nguy cơ sai locale.

### Giữ dữ liệu và phần hiển thị riêng

~~~powershell
[pscustomobject]@{
    RawValue = $number
    DisplayValue = '{0:N2}' -f $number
}
~~~

`RawValue` phục vụ tính toán; `DisplayValue` phục vụ UI. Khi xuất JSON/CSV, quyết định rõ consumer cần trường nào; không vô tình gán một chuỗi định dạng vào trường `Amount` mà API kỳ vọng number.

### `ToString()` không phải serializer dữ liệu tổng quát

Nhiều .NET objects có `ToString()` trả mô tả ngắn hoặc tên type. Một object có hàng chục properties có thể hiển thị một chuỗi duy nhất khi gọi `ToString()`.

~~~powershell
$items[0].ToString()
$items[0] | Get-Member
~~~

Kết quả không đồng nghĩa. **String representation không cam kết đủ thuộc tính hay kiểu** để tạo lại object ban đầu.

## 34. `Get-Content` đọc text; `Import-Csv`/`ConvertFrom-Json` đọc cấu trúc

Đọc file CSV như text:

~~~powershell
$lines = Get-Content -LiteralPath './items.csv'

$lines | Get-Member
~~~

`Get-Content` mặc định thường phát **các dòng String**. Một dòng có dấu phẩy **chưa phải object có fields**.

Đọc như CSV:

~~~powershell
$rows = Import-Csv -LiteralPath './items.csv'

$rows | Get-Member
$rows[0].Name
~~~

Đọc JSON như text rồi parse:

~~~powershell
$jsonText = Get-Content -LiteralPath './items.json' -Raw
$data = $jsonText | ConvertFrom-Json
~~~

`-Raw` hữu ích để giữ văn bản JSON như một chuỗi nguyên vẹn, thay vì pipeline từng dòng riêng.

### Vì sao parse cột bằng `-split ','` thường sai?

CSV có quy tắc quote/escape, dấu phẩy nằm trong field, newline trong field và delimiter khác nhau. Dùng `Import-Csv`, không dùng split đơn giản để nhận schema CSV thật.

Tương tự, không dùng regex trên bảng được `Format-Table` tạo ra rồi kết luận đó là nguồn dữ liệu ổn định.

## 35. Array, pipeline enumeration và kiểu của output

PowerShell có cơ chế tự enumerate nhiều collection khi phát ra pipeline. Điều này ảnh hưởng **số lượng đối tượng mà consumer nhận**, nhưng không phải do `Format-Table`.

~~~powershell
$array = @(1, 2, 3)

$array | Get-Member
Get-Member -InputObject $array
~~~

Lệnh thứ nhất thường inspect các **items**; lệnh thứ hai inspect **array object**.

### `Write-Output -NoEnumerate`

~~~powershell
$array = @(1, 2, 3)

Write-Output -InputObject $array -NoEnumerate |
    Get-Member
~~~

Mẫu này minh họa cách giữ một array như **một input object** cho cmdlet kế tiếp ở bối cảnh cụ thể. Nhưng downstream cmdlet vẫn có thể tự enumerate hoặc convert theo hợp đồng của nó; hãy kiểm tra thực tế.

### Khác biệt khi collection có 0, 1, nhiều item

Một function PowerShell phát từng item có thể khiến bên nhận `$result` trở thành:

- `$null` nếu không phát item.
- Một scalar object nếu đúng một item.
- Một array nếu nhiều items.

Để có collection ổn định ở caller:

~~~powershell
$result = @( $items | Where-Object { $_.Count -gt 10 } )
$result.Count
~~~

Với JSON API kỳ vọng array, có thể dùng `ConvertTo-Json -InputObject $result` để tránh đầu ra thay shape do số lượng phần tử.

## 36. Hàm PowerShell: mọi expression phát output đều trở thành dữ liệu

Đây là một nguồn lỗi độc lập với formatting:

~~~powershell
function Get-DemoData {
    'starting'
    [pscustomobject]@{ Name = 'alpha'; Count = 12 }
}
~~~

Caller:

~~~powershell
$result = @(Get-DemoData)
$result.Count
~~~

`$result` chứa **cả string `'starting'` và object dữ liệu**. PowerShell phát output từ expression ra success stream nếu không được gán/chặn.

### Cách viết function rõ hợp đồng

~~~powershell
function Get-DemoData {
    [CmdletBinding()]
    param()

    Write-Verbose 'Generating a data object'

    [pscustomobject]@{
        Name = 'alpha'
        Count = 12
    }
}
~~~

Caller:

~~~powershell
$data = Get-DemoData -Verbose
$data.Count
~~~

Verbose text hiển thị qua verbose stream theo yêu cầu, còn success output giữ **data object**.

### Hàm nhiều bước tạo object thừa

~~~powershell
function New-ExampleDirectory {
    param([string]$Path)

    New-Item -ItemType Directory -Path $Path -Force
    [pscustomobject]@{ Path = $Path; Ok = $true }
}
~~~

Function trên có thể phát cả đối tượng DirectoryInfo của `New-Item` và PSCustomObject kết quả. Nếu interface chỉ cần một result record, phải chủ động gán/suppress output trung gian, ví dụ `$null = New-Item ...` và xử lý lỗi.

Đây là vấn đề **hợp đồng success stream**, không thể sửa bằng cách thêm `Format-Table` vào cuối function.

## 37. `Return` và `Write-Output` không biến object thành text

Trong một PowerShell function:

~~~powershell
function Get-EnabledItems {
    param([object[]]$InputItems)

    foreach ($item in $InputItems) {
        if ($item.Enabled) {
            Write-Output $item
        }
    }
}
~~~

Caller nhận data objects:

~~~powershell
$enabled = @(Get-EnabledItems -InputItems $items)
$enabled | Sort-Object Count -Descending
~~~

`return` có thể được dùng để kết thúc/điều khiển flow của function và phát một expression, nhưng không phải ranh giới text serialization:

~~~powershell
function Get-OneItem {
    return [pscustomobject]@{ Name = 'one'; Count = 1 }
}
~~~

Hãy kiểm tra **những gì function phát từ success stream trong toàn bộ body**. Một `Write-Host` không phát object vào success stream, còn một expression không gán có thể phát output ngay cả khi function không viết `return`.

## 38. Native executable là ranh giới chuyển object thành text/bytes

Ví dụ:

~~~powershell
$items | Select-Object Name, Count
~~~

Trong chuỗi cmdlet, đối tượng vẫn có properties.

Nhưng khi đưa đầu vào tới native executable như `findstr.exe` hoặc `grep` (nếu có), PowerShell phải chuyển success objects thành **một representation phù hợp stdin** của chương trình đó.

~~~powershell
# Windows có findstr.exe:
'alpha', 'beta', 'gamma' | findstr.exe beta
~~~

Input ở đây là **strings** có nội dung rõ ràng, nên native text filter hoạt động theo dòng.

### Đừng tự đưa object phức tạp vào native text parser

Không nên kỳ vọng:

~~~powershell
$items | findstr.exe alpha
~~~

sẽ dùng cùng bảng hiển thị mà console tự chọn. PowerShell/native bridge có quy tắc conversion riêng; text được gửi đến native command **không phải bảo đảm định dạng table default**.

Đúng hơn, chọn chuỗi cần lọc:

~~~powershell
$items |
    Select-Object -ExpandProperty Name |
    findstr.exe alpha
~~~

Nhưng nếu bạn chỉ cần lọc theo property ở PowerShell, đơn giản nhất là:

~~~powershell
$items | Where-Object { $_.Name -like '*alpha*' }
~~~

### Chuyển có schema cho native tool

Nếu native tool nhận **CSV hoặc JSON**, tạo định dạng đó có chủ đích:

~~~powershell
$csvLines = $items | Select-Object Name, Count | ConvertTo-Csv -NoTypeInformation
$csvLines
~~~

`ConvertTo-Csv` phát **text lines**, thường có header và các dòng quote theo quy tắc CSV, không phải PSCustomObject. Khi gửi qua stdin, xác minh encoding/newline và format parser của ứng dụng native.

## 39. PowerShell trên Windows, Linux, macOS: object pipeline vẫn có nhưng native bridge khác

PowerShell 7 chạy đa nền tảng, nhưng native executables, encoding và terminal capabilities khác theo hệ.

| Bối cảnh | Điểm cần kiểm tra |
| --- | --- |
| Windows PowerShell 5.1 | Hành vi encoding/argument passing, cmdlets và runtime .NET Framework |
| PowerShell 7+ trên Windows | Native argument passing và redirect behavior hiện đại |
| PowerShell 7+ trên Linux/macOS | POSIX executables, locale/terminal, PATH separator |
| WSL Bash | Bash text/byte pipeline, không tự là PowerShell object pipeline |
| PowerShell gọi Bash qua executable | JSON/CSV/text là ranh giới data giữa processes |
| CI/host không có TTY | Width, ANSI rendering, encoding và stdout handling có thể khác terminal tương tác |

### Không truyền object PowerShell “nguyên vẹn” qua process boundary

Ví dụ:

~~~text
PowerShell cmdlets → [object pipeline] → ConvertTo-Json → [UTF-8 text/bytes] → Bash/python/tool
~~~

Ở phía nhận, ứng dụng phải **parse JSON** mới có dữ liệu có cấu trúc tương ứng.

Ngược lại, native executable phát stdout dạng text/bytes; PowerShell có thể cung cấp output theo chuỗi/records tùy cách gọi và phiên. Nó không tự “nhận biết” dòng CSV và tạo lại PSCustomObject cho bạn.

## 40. Native stdout redirection và PowerShell 7.4+

Một điểm thực hành dễ nhầm:

~~~powershell
& some-native-tool.exe > './native-output.bin'
~~~

Trong PowerShell 7.4+, redirection đối với **stdout native command** có cải tiến để bảo toàn byte stream trong những trường hợp được hỗ trợ. Trên các phiên cũ, có thể có chuyển đổi encoding qua text.

**Không suy rộng** từ thay đổi này rằng:

- `$items > file` cũng ghi raw .NET objects.
- `Format-Table` thành binary serializer.
- Mọi pipeline hỗn hợp cmdlet/native bảo toàn byte gốc.
- PowerShell 5.1 có cùng hành vi với PowerShell 7.4+.
- File output từ tool native luôn là một định dạng có schema.

Nếu cần xử lý binary chính xác, hãy thiết kế **đường đi dữ liệu byte-safe**, kiểm tra runtime version và không chèn `Out-String`/`Format-Table` trong ranh giới binary.

### Đừng dùng text renderer với file binary

~~~powershell
# Sai khi mục tiêu là lưu binary:
# Get-Content './input.bin' | Format-Table > './output.bin'
~~~

`Get-Content` không có tham số byte-mode thống nhất ở mọi phiên PowerShell; khi cần bytes, dùng API phù hợp hoặc native redirection với phiên đã xác minh.

## 41. `$PSStyle`, màu ANSI và output rendering

PowerShell 7.2+ có `$PSStyle` để điều khiển nhiều khía cạnh style/ANSI output. Một số thiết lập có thể tác động cách ANSI sequences được giữ, bỏ hoặc hiển thị trong những output contexts.

~~~powershell
if (Get-Variable -Name PSStyle -ErrorAction SilentlyContinue) {
    $PSStyle.OutputRendering
}
~~~

**Không mặc định Windows PowerShell 5.1 có `$PSStyle`** như PowerShell 7.

### Vì sao chuyện này liên quan dữ liệu?

Một giá trị string có ký tự điều khiển hoặc ANSI color codes có thể được hiển thị có màu trong terminal, nhưng khi ghi file hay truyền cho native tool, ký tự escape có thể được giữ/bỏ theo cơ chế renderer và version.

Nếu cần dữ liệu machine-readable:

- Không chèn màu vào property field.
- Giữ object data riêng và chỉ style ở **bước host presentation**.
- Dùng JSON/CSV có schema để trao đổi.
- Kiểm tra output thực tế bằng parser/test, không đánh giá bằng mắt.

### `Write-Host -ForegroundColor` không sửa trường dữ liệu

~~~powershell
Write-Host 'OK' -ForegroundColor Green
~~~

Đó là một yêu cầu hiển thị thông báo màu. Nó không khiến một PSCustomObject có property `StatusColor`, không trả object `Ok = $true` và không đủ cho hệ giám sát máy.

## 42. Ca chẩn đoán: bảng trông đúng nhưng file xuất không đúng

Một nhóm phát triển muốn xuất thông tin services ra CSV. Họ viết:

~~~powershell
Get-Service |
    Format-Table Name, Status |
    Export-Csv -LiteralPath './services.csv' -NoTypeInformation
~~~

Trên màn hình, `Get-Service | Format-Table Name,Status` trông hoàn toàn bình thường. Nhưng `services.csv` lại chứa **metadata định dạng**, không phải danh sách `Name` và `Status` như mong đợi.

### Bước 1: xác nhận object đầu vào

~~~powershell
Get-Service |
    Select-Object -First 1 |
    Get-Member
~~~

Các property mà `Get-Service` trả về có thể được truy cập qua pipeline. Lệnh trên không thay đổi trạng thái service; nhưng danh sách service và quyền đọc property có thể khác giữa hệ thống/phiên PowerShell.

### Bước 2: kiểm tra ranh giới format

~~~powershell
Get-Service |
    Select-Object -First 2 |
    Format-Table Name, Status |
    Get-Member
~~~

Kiểu object sau formatter cho thấy không còn là service objects. Do đó `Export-Csv` đang serialize đầu vào khác mục tiêu.

### Bước 3: sửa thứ tự

~~~powershell
Get-Service |
    Select-Object Name, Status |
    Export-Csv -LiteralPath './services.csv' -NoTypeInformation -Encoding utf8
~~~

Chạy trong thư mục thử được phép ghi. `Export-Csv` có thể ghi đè file, nên không dùng đường dẫn chứa dữ liệu chưa sao lưu.

### Bước 4: xác minh bằng parser

~~~powershell
$rows = @(Import-Csv -LiteralPath './services.csv')

$rows | Select-Object -First 3
$rows | Get-Member
~~~

Kiểm tra CSV có đúng các cột `Name` và `Status`, số row hợp lý, không có metadata `ClassId2e4f51ef...`.

### Bước 5: muốn hiển thị đồng thời thì chia nhánh

~~~powershell
$services = @(Get-Service | Select-Object Name, Status)

$services | Export-Csv -LiteralPath './services.csv' -NoTypeInformation
$services | Format-Table Name, Status
~~~

Đây không phải “gọi `Format-Table` hai lần”. Đây là **một nguồn dữ liệu được giữ nguyên** rồi dùng cho hai mục tiêu khác nhau: exporter và người đọc.

## 43. Ví dụ script hoàn chỉnh: xuất dữ liệu và báo cáo mà không trộn pipeline

Giả sử bạn viết `format-demo.ps1`, nhận một thư mục đầu ra đã được tạo và ghi **ba artifact tách biệt**: dữ liệu CSV, JSON và text report. Script còn phát các object đã lọc trên success stream để caller tiếp tục xử lý.

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$OutputDirectory
)

if (-not (Test-Path -LiteralPath $OutputDirectory -PathType Container)) {
    throw "Output directory does not exist: $OutputDirectory"
}

$items = @(
    [pscustomobject]@{
        Name = 'alpha'
        Category = 'api'
        Count = 12
        Enabled = $true
    }
    [pscustomobject]@{
        Name = 'beta'
        Category = 'worker'
        Count = 3
        Enabled = $false
    }
    [pscustomobject]@{
        Name = 'gamma'
        Category = 'api'
        Count = 25
        Enabled = $true
    }
)

# Giữ data objects. Chưa chuyển sang format records hoặc strings.
$report = @(
    $items |
        Where-Object { $_.Enabled } |
        Sort-Object Count -Descending |
        Select-Object Name, Category, Count, Enabled
)

$csvPath = Join-Path -Path $OutputDirectory -ChildPath 'enabled-items.csv'
$jsonPath = Join-Path -Path $OutputDirectory -ChildPath 'enabled-items.json'
$textPath = Join-Path -Path $OutputDirectory -ChildPath 'enabled-items.txt'

# Nhánh 1: data ở dạng CSV.
$report |
    Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding utf8

# Nhánh 2: JSON có mảng objects, có schema và typed values.
$json = ConvertTo-Json -InputObject $report -Depth 4
Set-Content -LiteralPath $jsonPath -Value $json -Encoding utf8

# Nhánh 3: văn bản có bố cục cho con người đọc.
$report |
    Format-Table Name, Category, Count -AutoSize |
    Out-String -Width 100 |
    Set-Content -LiteralPath $textPath -Encoding utf8

Write-Verbose "Wrote data files to $OutputDirectory"

# Hợp đồng trả về cho caller: các data objects, KHÔNG phải format records.
$report
~~~

### Cách thử trong thư mục sandbox

Lưu script trước, sau đó dùng một thư mục thử bạn có quyền quản lý:

~~~powershell
$testDir = Join-Path -Path (Get-Location).Path -ChildPath 'format-demo-output'

$null = New-Item -ItemType Directory -Path $testDir -Force

$results = @(
    & './format-demo.ps1' -OutputDirectory $testDir -Verbose
)

$results | Get-Member
$results | Where-Object { $_.Count -ge 20 }
~~~

Các lệnh có thể **tạo hoặc ghi đè** ba file `enabled-items.csv`, `enabled-items.json` và `enabled-items.txt` trong thư mục thử. Không dùng thư mục đang chứa bản dữ liệu thật chưa backup.

### Kiểm chứng ba output có đúng vai trò?

~~~powershell
# Import CSV: objects với giá trị phần lớn ở dạng String.
$csvRows = Import-Csv -LiteralPath (Join-Path $testDir 'enabled-items.csv')

# Parse JSON: objects có các giá trị JSON theo kiểu dữ liệu hỗ trợ.
$jsonRows = Get-Content -LiteralPath (Join-Path $testDir 'enabled-items.json') -Raw |
    ConvertFrom-Json

# Text: chỉ để đọc, không parse như table có schema.
$displayText = Get-Content -LiteralPath (Join-Path $testDir 'enabled-items.txt') -Raw

$csvRows.Count
$jsonRows.Count
$displayText.Length
~~~

### Kỳ vọng

- Có **hai** item enabled: `alpha` và `gamma`.
- `$report`/`$results` chứa những objects có `Name`, `Category`, `Count`, `Enabled`.
- CSV có các cột theo schema.
- JSON có mảng với số/Boolean theo quy tắc JSON.
- Text có bảng dễ đọc, không được dùng thay nguồn dữ liệu.
- Verbose log không chui vào success output của caller.
- Tổng Count là **37** (12 + 25), có thể đo bằng `Measure-Object` trên data objects.

### Giới hạn và cải tiến production

- Chưa có quy trình atomic write/rollback. Nếu hỏng giữa ba lần ghi, các artifact có thể không đồng bộ.
- Chưa chống nhiều process cùng ghi file đích; cần run ID, lock hoặc batch commit theo yêu cầu.
- Encoding `utf8` có BOM khác nhau giữa Windows PowerShell 5.1 và PowerShell 7; xác minh yêu cầu consumer.
- `Format-Table -AutoSize` cần buffer dữ liệu để tính width, chỉ nên dùng trên tập report đã biết kích thước.
- Lỗi ở `Set-Content` hoặc `Export-Csv` cần được xử lý bằng `-ErrorAction Stop` và policy cho production. Không coi ba file tồn tại là tất cả đều được ghi thành công.
- Nếu đầu vào là dữ liệu không tin cậy, cần validation và cơ chế an toàn khi mở CSV bằng spreadsheet.
- Không ghi token/secret vào text report/CSV/JSON chỉ vì chúng là property của object.

**Giá trị của mẫu:** Tách rõ **data source**, **serialization** và **presentation**; caller tiếp tục nhận data objects thay vì những gì terminal đã format.

## 44. Cây quyết định khi gặp dữ liệu không như mong đợi

~~~mermaid
flowchart TD
    A["Downstream thiếu property hoặc file sai"] --> B["Get-Member ngay trước bước nghi lỗi"]
    B --> C{"Đầu vào là object dữ liệu?"}
    C -->|Có| D["Kiểm tra Select/Expand/ForEach, kiểu property"]
    C -->|Không| E{"Format-* / Out-String / native bridge trước đó?"}
    E -->|Format-*| F["Đưa Format-* xuống cuối hoặc bỏ khỏi nhánh data"]
    E -->|Out-String| G["Giữ object; chỉ tạo string cho human report"]
    E -->|Native| H["Dùng JSON/CSV rõ schema, parse ở phía nhận"]
    D --> I["Xuất dữ liệu qua serializer phù hợp"]
    F --> I
    G --> I
    H --> I
    I --> J["Import/parse lại, xác minh key/type/count"]
~~~

### Ba câu hỏi kiểm chứng quan trọng

**Câu hỏi 1 — Đầu vào của consumer thực sự là kiểu gì?**

~~~powershell
$items | Get-Member
$items | Select-Object Name, Count | Get-Member
$items | Format-Table Name, Count | Get-Member
~~~

**Câu hỏi 2 — Bạn muốn object, structured text hay formatted text?**

| Mong muốn | Lựa chọn |
| --- | --- |
| Tiếp tục lọc/sắp xếp/tính toán | Objects và `Where-Object` / `Sort-Object` / `Select-Object` |
| JSON cho API | Objects → `ConvertTo-Json` |
| CSV cho consumer | Objects → `Export-Csv` |
| Text report | Objects → `Format-Table` → `Out-String`/`Out-File` |
| Hiển thị terminal | Objects → automatic formatting hoặc `Format-*` cuối |
| Chỉ in một lời nhắc | `Write-Host`/`Write-Information` phù hợp |
| Chạy native text filter | Chọn/serialize thành strings đúng contract |

**Câu hỏi 3 — Có mất dữ liệu thật hay chỉ view thay đổi?**

Kiểm tra property gốc (`$items[0].Name`), số phần tử, kiểu number/string, kết quả parse lại. Đừng chỉ tăng terminal width rồi nghĩ đã sửa được file CSV sai.

## 45. Những lỗi thường gặp khi nhầm presentation với data

| Triệu chứng | Nguyên nhân thường gặp | Cách chẩn đoán/sửa |
| --- | --- | --- |
| `Where-Object` không thấy `Count` sau `Format-Table` | Pipeline đang mang formatting records | Đưa `Where-Object` trước `Format-Table` |
| `Sort-Object` không đổi thứ tự bảng | Sort đang áp dụng cho format records | Sort data objects trước formatter |
| CSV có `ClassId2e4f51ef...` | `Export-Csv` nhận format metadata | Bỏ `Format-*` trước `Export-Csv` |
| JSON có `shapeInfo`/metadata nội bộ | `ConvertTo-Json` nhận format records | Serialize original objects |
| JSON là một chuỗi chứa bảng | `Out-String` trước serializer | Convert objects trực tiếp sang JSON |
| Export-Csv có header nhưng không có row mong đợi | Pipeline upstream đã tiêu thụ output | Kiểm tra `Out-Host`/`Out-Null`, Get-Member trước export |
| File `>` có bảng thay vì CSV | Redirected PowerShell objects được render text | Dùng `Export-Csv` cho data |
| Text file bị gãy cột | Formatter chịu ảnh hưởng width | `Out-String -Width`/`Out-File -Width`, chỉ cho báo cáo |
| Dữ liệu màn hình có dấu `...` | Default table view rút ngắn ô | Inspect property gốc, `Format-List`/`-Wrap` |
| `-AutoSize` “đứng im” trước khi hiển thị | Formatter cần đo độ rộng sau khi thu input | Bỏ auto size trên pipeline streaming |
| `$variable = Write-Host ...` nhận `$null` | `Write-Host` không phát data qua success stream | Trả object bằng `Write-Output`/expression |
| Hàm trả nhiều phần tử lạ | Expression phụ phát success output | Suppress output trung gian; dùng verbose/error streams |
| `Out-Host | ...` không có data | `Out-Host` đã tiêu thụ object | Chia nhánh trước output |
| `Out-String` khiến `Get-Member` chỉ thấy String | Đã render text | Giữ data trước render; không parse bảng |
| `Tee-Object` có file nhưng file không có schema | Tee ghi presentation text | `Export-Csv`/JSON cho structured file |
| `Import-Csv` số học sai | Property import là String | Validate và parse `[int]`/`[decimal]` |
| `[bool]'False'` cho kết quả không mong đợi | Cast nonempty string không giống parse literal | Dùng `[bool]::Parse('False')` khi input chuẩn |
| Format list có nhiều property nhạy cảm | `Format-List *` lộ fields | Chọn property an toàn, lọc trước |
| JSON thiếu nested fields | `ConvertTo-Json -Depth` không phù hợp | Chọn depth/schema, parse kiểm thử |
| JSON 1 item không phải array | Pipeline enumeration / shape thay đổi | Dùng explicit array và `-InputObject` phù hợp |
| Native text filter thấy tên type lạ | Object-to-string conversion qua bridge | Chọn property/ConvertTo-Csv/Json rồi đưa text |
| PowerShell + Bash ra dữ liệu khác | Khác pipeline, encoding, argv/culture | Xác định boundary, converter và parser |
| `Get-Content` trả String | Đang đọc dòng text, không parse CSV/JSON | `Import-Csv`/`ConvertFrom-Json` |
| Màu ANSI bị lưu vào file | Representation chứa escape sequences | Không đưa style vào data fields |
| ANSI mất màu khi redirect | Output rendering thay theo host/file và version | Kiểm tra `$PSStyle` và phiên PowerShell |
| Lệnh chạy có warning nhưng file JSON parse lỗi | Đã trộn các streams hoặc log vào stdout | Log riêng, serialize riêng, test parser |
| Một process object có ít cột hơn dự kiến | Default view chỉ hiện subset | `Get-Member`/`Select-Object` những property cần |
| `Get-Member -InputObject $array` ra array members | Đang inspect collection chứ không phải items | `$array | Get-Member` để xem item |
| Cùng một object hiển thị khác khi đổi terminal | Format view, width, host, culture khác | So property gốc và serializer output |
| `Format-Table` ở cuối function làm caller khó tái sử dụng | Function đã phát format records | Function trả objects; consumer quyết định format |
| File CSV bị bảng tính xử lý nguy hiểm | Untrusted cell có formula syntax | Dùng chính sách an toàn theo consumer |

### Quy trình sửa không gây mất thông tin

1. Xác định **cmdlet đầu tiên** chuyển dữ liệu sang string hoặc format records.
2. Kiểm tra `Get-Member` ngay **trước** điểm đó.
3. Đưa formatter sang **nhánh hiển thị cuối cùng**.
4. Để nhánh data dùng `Select-Object` và serializer đúng schema.
5. Import/parse lại artifact, xác nhận keys, số item, kiểu và giá trị.
6. Nếu vẫn sai, kiểm tra **nguồn dữ liệu** chứ không tiếp tục sửa bảng hiển thị.

## 46. Bài tập thực hành có đáp án

### Bài 1 — Bảng mặc định có phải output string không?

**Câu hỏi:** `Get-Process` hiển thị dạng bảng. Có phải các cmdlet sau `Get-Process` nhận text của bảng đó không?

**Đáp án:** Không. Trong pipeline PowerShell giữa cmdlets, `Get-Process` phát process objects. Bảng thường là **automatic formatting ở cuối pipeline** khi kết quả tới host.

### Bài 2 — Lọc ba item trong bộ dữ liệu mẫu

**Yêu cầu:** Chỉ lấy item có `Count` lớn hơn 10, giữ object đầy đủ.

**Đáp án:**

~~~powershell
$items | Where-Object { $_.Count -gt 10 }
~~~

Kết quả gồm `alpha` và `gamma`; chúng vẫn có `Category` và `Enabled`.

### Bài 3 — Chọn property làm dữ liệu

**Yêu cầu:** Chỉ giữ `Name` và `Count` trong objects mới.

**Đáp án:**

~~~powershell
$items | Select-Object Name, Count
~~~

`Select-Object` tạo projection với các property thật, khác `Format-Table`.

### Bài 4 — Vì sao biểu thức sau sai?

~~~powershell
$items | Format-Table Name, Count | Where-Object { $_.Count -gt 10 }
~~~

**Đáp án:** `Where-Object` nhận format records thay vì original items. Sửa:

~~~powershell
$items | Where-Object { $_.Count -gt 10 } | Format-Table Name, Count
~~~

### Bài 5 — Sắp xếp trước khi format

**Yêu cầu:** Hiện hai cột `Name`/`Count` theo `Count` giảm dần.

**Đáp án:**

~~~powershell
$items | Sort-Object Count -Descending | Format-Table Name, Count
~~~

### Bài 6 — Format-List và kiểu dữ liệu

**Câu hỏi:** `$items | Format-List *` có tạo các hashtable cho pipeline tiếp theo không?

**Đáp án:** Không. Nó phát thông tin định dạng để output system trình bày. Nếu cần object data, dùng `$items` hoặc `Select-Object`.

### Bài 7 — Điểm khác giữa Format-Wide và Select-Object

**Yêu cầu:** Liệt kê `Name` ở nhiều cột cho người đọc; sau đó cho chương trình khác nhận các Name strings.

**Đáp án:**

~~~powershell
# Human presentation:
$items | Format-Wide -Property Name -Column 2

# Data values:
$items | Select-Object -ExpandProperty Name
~~~

Lệnh thứ hai phát String values, không phải formatting records.

### Bài 8 — Tại sao `-AutoSize` có thể chậm?

**Đáp án:** Hệ định dạng có thể phải buffer/quan sát input để đo chiều rộng các cột. Với luồng lớn hoặc liên tục, điều đó làm chậm hiển thị và tăng tài nguyên.

### Bài 9 — Cắt hiển thị hay mất dữ liệu?

**Tình huống:** Bảng hiện `some-very-lo...`.

**Đáp án:** Trước hết kiểm tra property nguồn:

~~~powershell
$longItem.Name
$longItem.Name.Length
~~~

Nếu giá trị vẫn đầy đủ, đây là truncation của view. Dùng `Format-List`/`-Wrap`/`-Width` cho báo cáo, không sửa string nguồn.

### Bài 10 — Nhóm dữ liệu

**Yêu cầu:** Đếm số item theo `Category`, giữ result objects có thể xử lý.

**Đáp án:**

~~~powershell
$items |
    Group-Object Category |
    Select-Object Name, Count
~~~

`Group-Object` tạo group info objects, trong đó `Count` là **số phần tử trong nhóm**.

### Bài 11 — Calculated property thật

**Yêu cầu:** Tạo property `Triple` có giá trị `Count*3` để lọc được.

**Đáp án:**

~~~powershell
$items |
    Select-Object Name, @{Name='Triple'; Expression={$_.Count * 3}} |
    Where-Object { $_.Triple -gt 30 }
~~~

### Bài 12 — Tính tổng

**Yêu cầu:** Tính tổng property `Count` của ba items, không parse bảng.

**Đáp án:**

~~~powershell
$summary = $items | Measure-Object Count -Sum
$summary.Sum
~~~

Giá trị mong đợi là **40** (12 + 3 + 25).

### Bài 13 — Không dùng formatter để tạo CSV

**Yêu cầu:** Xuất các field `Name`, `Count` ra `items.csv`.

**Đáp án:**

~~~powershell
$items |
    Select-Object Name, Count |
    Export-Csv -LiteralPath './items.csv' -NoTypeInformation
~~~

Thực hiện trong thư mục test vì file có thể bị ghi đè.

### Bài 14 — CSV chứa ClassId

**Câu hỏi:** File CSV có `ClassId2e4f51ef...` thay vì Name, Count. Nguyên nhân thường gặp?

**Đáp án:** `Format-Table`/`Format-List` đã xuất formatting records vào `Export-Csv`. Export data objects trực tiếp.

### Bài 15 — JSON array có kiểu dữ liệu

**Yêu cầu:** Serialize ba items thành một JSON array, không chuyển bảng thành text trước.

**Đáp án:**

~~~powershell
ConvertTo-Json -InputObject $items -Depth 4
~~~

Vì input là array, serializer tạo JSON array theo schema của items. Không dùng `Format-Table` trước.

### Bài 16 — JSON string chứa bảng là đúng hay sai?

**Tình huống:** API kỳ vọng mảng JSON records, nhưng nhận JSON string chứa nhiều dòng căn cột.

**Đáp án:** Sai hợp đồng. Có thể pipeline đã dùng `Format-Table | Out-String | ConvertTo-Json`. Bỏ formatter/Out-String và serialize data objects.

### Bài 17 — Import-Csv và Boolean

**Tình huống:** `Import-Csv` trả `Enabled` bằng string `'False'`. Ép `[bool]$row.Enabled` có an toàn không?

**Đáp án:** Không. Chuỗi không rỗng như `'False'` có thể cast thành `$true`. Với dữ liệu đúng literal Boolean, dùng:

~~~powershell
[bool]::Parse($row.Enabled)
~~~

Nếu dữ liệu bên ngoài không đáng tin, dùng TryParse/validation và báo lỗi thích hợp.

### Bài 18 — `Out-String -Stream`

**Câu hỏi:** `Out-String -Stream` trả objects dữ liệu ban đầu chứ?

**Đáp án:** Không. Nó phát các **dòng text strings** riêng. Bố cục của bảng có thể gồm header, đường kẻ, blank lines và spaces; không có schema bền để parse.

### Bài 19 — `Write-Host` trong function

**Yêu cầu:** Function phải phát data record có `Ok=$true` cho caller. Có nên `Write-Host 'OK'` thay thế không?

**Đáp án:** Không. Trả object:

~~~powershell
function Get-CheckStatus {
    [pscustomobject]@{ Ok = $true; Message = 'OK' }
}
~~~

`Write-Host` dùng cho UI, không phát success object để caller truy cập `.Ok`.

### Bài 20 — `Out-Host` ở giữa pipeline

**Câu hỏi:** Vì sao `$items | Out-Host | Measure-Object` không đếm đúng các item?

**Đáp án:** `Out-Host` tiêu thụ objects để hiển thị và không chuyển chúng như success data. Đếm `$items` trước, rồi trình bày ở nhánh riêng.

### Bài 21 — Không ghi bảng ra file data

**Yêu cầu:** Có hai mục tiêu: `report.txt` là bảng human-readable, `data.csv` là dữ liệu. Làm sao tách?

**Đáp án:**

~~~powershell
$items | Export-Csv -LiteralPath './data.csv' -NoTypeInformation
$items | Format-Table Name, Category, Count | Out-File -LiteralPath './report.txt'
~~~

Hai file có **hợp đồng sử dụng khác nhau**.

### Bài 22 — Tee-Object giữ gì?

**Câu hỏi:** `Tee-Object -FilePath` có đồng thời giữ objects cho pipeline không? File của nó có mặc định là JSON không?

**Đáp án:** Nó thường chuyển tiếp objects trên success stream cho downstream, đồng thời ghi text file; file không mặc định là JSON/CSV có schema.

### Bài 23 — Get-Content khác Import-Csv

**Câu hỏi:** Vì sao `Get-Content items.csv` không cho phép truy cập `$row.Name`?

**Đáp án:** `Get-Content` phát strings theo dòng. Dùng `Import-Csv` để parse cột thành property của objects.

### Bài 24 — Mảng một phần tử và JSON

**Tình huống:** API luôn yêu cầu array dù chỉ còn một item.

**Đáp án:** Giữ collection tường minh và đưa **chính collection** cho serializer:

~~~powershell
$one = @( $items | Where-Object { $_.Name -eq 'alpha' } )
ConvertTo-Json -InputObject $one -Depth 4
~~~

Kiểm tra JSON parse lại có shape là array ở client phù hợp.

### Bài 25 — Get-Member -InputObject

**Câu hỏi:** Hai lệnh nào inspect items và chính array?

**Đáp án:**

~~~powershell
$items | Get-Member
Get-Member -InputObject $items
~~~

Lệnh đầu thường inspect từng PSCustomObject item; lệnh sau inspect array object.

### Bài 26 — Hàm vô tình phát hai objects

**Tình huống:** Function tạo thư mục bằng `New-Item` rồi phát một status object. Caller nhận hai objects ngoài ý muốn.

**Đáp án:** `New-Item` cũng phát một object thành công. Nếu interface không cần nó, có thể dùng `$null = New-Item ...`, xử lý error và chỉ phát status object mong muốn.

### Bài 27 — Native text filter

**Yêu cầu:** Chỉ gửi Name strings vào `findstr.exe beta` trên Windows.

**Đáp án:**

~~~powershell
$items |
    Select-Object -ExpandProperty Name |
    findstr.exe beta
~~~

Không mặc định native executable nhận các property của PSCustomObject qua pipeline PowerShell. Nếu chỉ lọc trong PowerShell, dùng `Where-Object`.

### Bài 28 — Vì sao chuyển object qua Bash cần schema?

**Đáp án:** Native stdin/stdout hoạt động qua text/byte representations; Bash không nhận trực tiếp live PowerShell objects. Dùng JSON/CSV có schema ở ranh giới và parser bên nhận nếu cần field types/structure.

### Bài 29 — `$PSStyle`

**Câu hỏi:** `Write-Host 'OK' -ForegroundColor Green` có làm data object mang property màu hay thay đổi JSON schema không?

**Đáp án:** Không. Nó là trình bày cho host. Với PowerShell hiện đại, `$PSStyle` ảnh hưởng ANSI/rendering nhưng không tự tạo field dữ liệu.

### Bài 30 — Chọn công cụ phù hợp

**Tình huống:** Một script cần xử lý 1.000 records, lưu CSV và hiển thị 10 records đầu cho người dùng.

**Đáp án:**

~~~powershell
$data = @( $items | Sort-Object Count -Descending )

$data | Export-Csv -LiteralPath './records.csv' -NoTypeInformation
$data | Select-Object -First 10 | Format-Table Name, Count
~~~

Đây là mẫu; `$items` trong dữ liệu học chỉ có ba records. Nguyên tắc là **export đủ data**, chỉ format subset để hiển thị.

### Bài 31 — `ConvertTo-Json -Depth`

**Câu hỏi:** Vì sao một nested object có thể không được serialize theo schema kỳ vọng?

**Đáp án:** Depth giới hạn hoặc cấu trúc data không phù hợp. Chỉ định depth đủ, validate schema, parse lại; không chữa bằng `Format-Custom` vì đó là formatter cho người.

### Bài 32 — Native redirection PowerShell 7.4

**Câu hỏi:** Tính năng giữ bytes của native stdout redirection trên PowerShell 7.4 có làm `$items > file` thành file objects có cấu trúc không?

**Đáp án:** Không. Cần phân biệt **native byte stream redirection** với **PowerShell object formatting/serialization**.

## 47. Checklist để không nhầm định dạng với dữ liệu

- [ ] Tôi hiểu **PowerShell pipeline giữa cmdlets thường truyền objects**, không phải bảng text.
- [ ] Tôi biết automatic formatting xảy ra ở cuối pipeline khi output đến host.
- [ ] Tôi dùng `Get-Member` để xác định kiểu/property thật.
- [ ] Tôi phân biệt `Get-Member -InputObject $array` với enumerate items qua pipeline.
- [ ] Tôi không lấy các cột hiển thị mặc định làm schema đầy đủ.
- [ ] Tôi dùng `Where-Object` và `Sort-Object` **trước** formatter.
- [ ] Tôi dùng `Select-Object` để chọn fields data.
- [ ] Tôi hiểu `Select-Object -ExpandProperty` có thể chỉ phát scalar/string values.
- [ ] Tôi dùng `Group-Object` để nhóm dữ liệu và `Format-Table -GroupBy` để tạo tiêu đề nhóm khi hiển thị.
- [ ] Tôi không dùng `Format-Table`/`Format-List`/`Format-Wide` ở giữa pipeline xử lý data.
- [ ] Tôi biết `Format-*` tạo formatting records nội bộ.
- [ ] Tôi không nối `Format-* | Export-Csv` hoặc `Format-* | ConvertTo-Json` cho dữ liệu.
- [ ] Tôi dùng `Export-Csv`/`Import-Csv` khi consumer cần CSV.
- [ ] Tôi dùng `ConvertTo-Json`/`ConvertFrom-Json` cho JSON schema.
- [ ] Tôi kiểm tra depth và array shape của JSON.
- [ ] Tôi nhớ `Import-Csv` thường trả string properties và cần validate/parse types.
- [ ] Tôi không dùng `[bool]'False'` như parser Boolean literal.
- [ ] Tôi chọn `Out-String` chỉ khi cần text representation.
- [ ] Tôi biết `Out-String -Stream` phát strings chứ không khôi phục data objects.
- [ ] Tôi không coi `Out-File` hoặc PowerShell redirection `>` là CSV/JSON serializer.
- [ ] Tôi dùng `Out-Host` để hiển thị, không làm input cho xử lý downstream.
- [ ] Tôi không coi `Out-Null` là xử lý lỗi hoặc rollback side effects.
- [ ] Tôi dùng `Write-Output`/expression/objects cho data; `Write-Host` cho host messages.
- [ ] Tôi đưa verbose/warning/error logs vào đúng stream, không trộn với success data.
- [ ] Tôi biết `Tee-Object` chuyển tiếp objects nhưng tệp của nó không tự có structured schema.
- [ ] Tôi phân biệt formatter `-AutoSize`/`-Wrap`/`-Width` với biến đổi data.
- [ ] Tôi không cho rằng dấu `...` trong table nghĩa source string bị cắt.
- [ ] Tôi giữ numeric/Boolean ở kiểu gốc cho tính toán; format string chỉ cho UI.
- [ ] Tôi không dùng `ToString()` của object phức tạp làm serializer tổng quát.
- [ ] Tôi phân biệt collection enumeration với stringification.
- [ ] Tôi chủ động giữ array shape khi API yêu cầu JSON array.
- [ ] Tôi hiểu success expressions trong function có thể phát output vô ý.
- [ ] Tôi không mặc định native executable nhận live PowerShell objects.
- [ ] Tôi chủ động chọn dữ liệu text/CSV/JSON khi truyền qua native command hoặc Bash.
- [ ] Tôi kiểm tra PowerShell version cho native byte redirection và encoding behavior.
- [ ] Tôi tách ANSI colors/host style khỏi property fields.
- [ ] Tôi tránh in các property nhạy cảm khi dùng `Format-List *` hoặc verbose logs.
- [ ] Tôi xác minh file structured bằng cách import/parse lại, kiểm tra key/type/count.
- [ ] Tôi giữ **một nguồn data**, rồi tách nhánh export và presentation.
- [ ] Tôi coi bước formatting là **ranh giới cuối để con người đọc**, không phải đầu vào cho business logic.

## 48. Ghi nhớ

**PowerShell objects và bảng hiển thị không phải cùng một thứ.** Các lệnh như `Get-Process`, `Get-Service` hoặc một function trả PSCustomObject phát **data objects** để `Where-Object`, `Sort-Object`, `Group-Object`, `Measure-Object` và `Select-Object` xử lý. Khi object đến cuối pipeline, PowerShell có thể tự format nó thành bảng, danh sách hoặc một view khác. **Cột được nhìn thấy không phải tập property đầy đủ**, và độ rộng terminal không quyết định dữ liệu gốc.

**`Format-Table`, `Format-List`, `Format-Wide` và `Format-Custom` tạo trình bày**, không phải “chọn fields và giữ object” cho downstream. Sau formatter, `Export-Csv` hoặc `ConvertTo-Json` có thể nhận **formatting records** với metadata nội bộ; `Out-String` tạo text, `Out-Host` tiêu thụ output để hiển thị, còn `Write-Host` phục vụ thông báo host thay vì success data. Muốn giữ property thật, dùng `Select-Object`; muốn báo cáo dễ đọc, dùng formatter **ở cuối nhánh trình bày**.

**Dữ liệu cho máy đọc cần serializer đúng hợp đồng.** `Export-Csv` tạo CSV với headers/columns, `ConvertTo-Json` tạo JSON objects/arrays; khi import phải biết khác biệt kiểu dữ liệu, array shape, encoding, culture và nested depth. Đừng parse text dạng bảng để lấy số liệu, và đừng coi `ToString()` hoặc `>` là serialization bảo toàn object. Khi kết nối với Bash hoặc native executable, phải nhận biết **ranh giới object → text/bytes → parser**, không kỳ vọng đối tượng PowerShell sống nguyên qua process boundary.

Công thức thực hành là: **nhận objects → lọc/biến đổi/tính toán → giữ data gốc → phân nhánh**. Một nhánh xuất JSON/CSV hoặc trả object cho caller; nhánh kia dùng `Format-*`, `Out-String`, `Out-File` hoặc host để hiển thị. Trước khi sửa một lỗi pipeline, hỏi ba điều: **Lệnh sau đang nhận kiểu object gì? Đây là data hay presentation? Kết quả có thể parse/kiểm chứng lại đúng schema không?** Trả lời được các câu hỏi ấy là nền tảng để viết PowerShell scripts có dữ liệu chuẩn, dễ quan sát và dễ tự động hóa.
