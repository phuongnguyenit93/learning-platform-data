# Biến đổi nhiều cột với Table.TransformColumns và kiểm soát cột bị thiếu

> **Chương:** Ngôn ngữ M trong Power Query  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một báo cáo BI thường nhận dữ liệu từ nhiều file hoặc hệ thống. File tháng này có cột OrderDate, file tháng sau đổi thành ngày dạng text; tên trạng thái có khoảng trắng hoặc khác chữ hoa/thường; giá trị tiền được xuất dưới dạng text. Một số nguồn có thêm CampaignCode, nhưng nguồn khác lại không cung cấp cột đó. Nếu biến đổi từng cột bằng nhiều bước rời rạc và mặc định mọi cột luôn tồn tại, truy vấn có thể hỏng ngay khi schema nguồn thay đổi.

Trong Power Query M, **Table.TransformColumns** cho phép khai báo nhiều phép biến đổi cột trong một bước. Tham số **MissingField** quyết định cách xử lý khi cột được yêu cầu không có trong bảng: báo lỗi, bỏ qua hay tạo cột với giá trị null. Kết hợp hai phần này giúp xây dựng truy vấn có hợp đồng schema rõ ràng, dễ tái sử dụng và có khả năng xử lý biến thể nguồn một cách có chủ đích.

Điều cần phân biệt ngay từ đầu:

- **Cột bị thiếu** là vấn đề cấu trúc bảng — không có tên cột trong schema.
- **Ô null** là giá trị bị thiếu trong một cột đang tồn tại.
- **Giá trị sai định dạng** là dữ liệu có mặt nhưng không chuyển đổi được, ví dụ chuỗi "abc" trong cột tiền.

MissingField chỉ giải quyết trường hợp thứ nhất. Hai trường hợp còn lại cần hàm biến đổi và kiểm tra dữ liệu riêng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cú pháp và vai trò của Table.TransformColumns.
2. Khai báo nhiều phép biến đổi bằng transformOperations, gồm tên cột, hàm biến đổi và kiểu cột kết quả.
3. Sử dụng hàm lambda each để làm sạch, chuẩn hóa và chuyển kiểu dữ liệu.
4. Phân biệt MissingField.Error, MissingField.Ignore và MissingField.UseNull.
5. Kiểm tra schema trước khi biến đổi cột bắt buộc.
6. Xử lý null và lỗi chuyển kiểu mà không âm thầm biến dữ liệu lỗi thành số 0.
7. Dùng defaultTransformation có kiểm soát cho các cột không được liệt kê.
8. Thiết kế truy vấn Power Query ổn định khi file nguồn có cột tùy chọn hoặc schema thay đổi theo tháng.

## 2. Table.TransformColumns dùng để làm gì?

Table.TransformColumns nhận một bảng và một danh sách thao tác. Mỗi thao tác chỉ định cột cần biến đổi, hàm áp dụng lên từng giá trị của cột và có thể khai báo kiểu dữ liệu kết quả.

Cú pháp tổng quát:

~~~powerquery
Table.TransformColumns(
    table as table,
    transformOperations as list,
    optional defaultTransformation as nullable function,
    optional missingField as nullable number
) as table
~~~

Ý nghĩa các tham số:

| Tham số | Vai trò |
|---|---|
| table | Bảng đầu vào cần biến đổi |
| transformOperations | Một thao tác hoặc danh sách thao tác biến đổi cột |
| defaultTransformation | Hàm tùy chọn áp dụng cho các cột không được liệt kê |
| missingField | Cách xử lý khi cột được nêu trong thao tác không tồn tại |

Hàm trả về một bảng mới theo phép biến đổi đã khai báo. Power Query dùng biểu thức M theo mô hình đánh giá lười; việc khai báo một bước không đồng nghĩa dữ liệu đã được tải xuống ngay tại thời điểm viết công thức.

## 3. Cấu trúc transformOperations

Một thao tác cột có hai dạng:

~~~powerquery
{"ColumnName", transformationFunction}
~~~

Hoặc khai báo thêm kiểu dữ liệu của cột sau biến đổi:

~~~powerquery
{"ColumnName", transformationFunction, newColumnType}
~~~

Ví dụ một cột:

~~~powerquery
Table.TransformColumns(
    Source,
    {"AmountText", each Number.FromText(_), type number}
)
~~~

Ví dụ nhiều cột:

~~~powerquery
Table.TransformColumns(
    Source,
    {
        {"CustomerName", each Text.Trim(_), type text},
        {"Status", each Text.Upper(Text.Trim(_)), type text},
        {"AmountText", each Number.FromText(_), type number}
    }
)
~~~

Khi biến đổi nhiều cột, tham số thứ hai là **danh sách các thao tác**. Mỗi thao tác là một danh sách con gồm hai hoặc ba phần tử. Không nhầm danh sách thao tác với một thao tác đơn.

### 3.1. Thành phần của một thao tác

Với thao tác:

~~~powerquery
{"AmountText", each Number.FromText(_), type number}
~~~

- AmountText: tên cột cần xử lý.
- each Number.FromText(_): hàm nhận từng giá trị trong cột và chuyển thành số.
- type number: kiểu dữ liệu khai báo cho cột sau khi biến đổi.

Ký hiệu _ là giá trị hiện tại được truyền vào hàm biến đổi. Mỗi dòng được xử lý độc lập đối với cột đang chọn.

Phần tử thứ ba khai báo kiểu kết quả, không thay thế logic chuyển đổi. Nếu hàm vẫn trả về text mà khai báo type number, việc gán kiểu không tự bảo đảm chuỗi đã được phân tích thành số. Hãy dùng hàm chuyển đổi phù hợp trước khi khai báo kiểu.

### 3.2. Dùng each và hàm tùy chỉnh

each là cú pháp rút gọn để tạo hàm ẩn danh. Ví dụ:

~~~powerquery
each Text.Trim(_)
~~~

tương đương về ý nghĩa với:

~~~powerquery
(currentValue) => Text.Trim(currentValue)
~~~

Có thể đặt logic vào hàm riêng để tái sử dụng:

~~~powerquery
NormalizeStatus = (value as nullable text) as nullable text =>
    if value = null then
        null
    else
        Text.Upper(Text.Trim(value), "vi-VN")
~~~

Sau đó dùng:

~~~powerquery
{"Status", NormalizeStatus, type nullable text}
~~~

Hàm nhận giá trị của một ô trong cột hiện tại, không nhận toàn bộ dòng.

## 4. Bộ dữ liệu BI: làm sạch nhiều cột đơn hàng

Giả sử nhóm BI nhận bảng đơn hàng có các cột:

| Cột | Ý nghĩa | Dạng nguồn |
|---|---|---|
| OrderID | Mã đơn | Text có thể có khoảng trắng |
| OrderDate | Ngày đơn | Text dd/MM/yyyy |
| Status | Trạng thái | Text không đồng nhất chữ hoa/thường |
| NetAmount | Giá trị ròng | Text biểu diễn số |
| CampaignCode | Mã chiến dịch | Cột tùy chọn, có thể không tồn tại |

Tạo dữ liệu mẫu trong Power Query:

~~~powerquery
let
    Source =
        #table(
            type table [
                OrderID = nullable text,
                OrderDate = nullable text,
                Status = nullable text,
                NetAmount = nullable text
            ],
            {
                {" O-101 ", "01/04/2026", " completed ", "1250000"},
                {"O-102", "02/04/2026", "pending", "800000"},
                {"O-103", "03/04/2026", null, "0"},
                {"O-104", "04/04/2026", "cancelled", null}
            }
        )
in
    Source
~~~

Nguồn mẫu cố ý không có CampaignCode. Nó cũng có một Status null và một NetAmount null để minh họa rằng giá trị null khác với cột bị thiếu.

Kết quả kỳ vọng sau chuẩn hóa các cột bắt buộc:

| OrderID | OrderDate | Status | NetAmount |
|---|---|---|---:|
| O-101 | 01/04/2026 | COMPLETED | 1.250.000 |
| O-102 | 02/04/2026 | PENDING | 800.000 |
| O-103 | 03/04/2026 | null | 0 |
| O-104 | 04/04/2026 | CANCELLED | null |

Ngày được hiển thị theo dd/MM/yyyy để dễ đọc; kiểu dữ liệu sau biến đổi là date, không phải text.

## 5. Biến đổi nhiều cột trong một bước

Ví dụ sau làm sạch OrderID, chuyển OrderDate thành date, chuẩn hóa Status và chuyển NetAmount thành number:

~~~powerquery
let
    Source =
        #table(
            type table [
                OrderID = nullable text,
                OrderDate = nullable text,
                Status = nullable text,
                NetAmount = nullable text
            ],
            {
                {" O-101 ", "01/04/2026", " completed ", "1250000"},
                {"O-102", "02/04/2026", "pending", "800000"},
                {"O-103", "03/04/2026", null, "0"},
                {"O-104", "04/04/2026", "cancelled", null}
            }
        ),

    Cleaned =
        Table.TransformColumns(
            Source,
            {
                {
                    "OrderID",
                    each if _ = null then null else Text.Trim(_),
                    type nullable text
                },
                {
                    "OrderDate",
                    each
                        if _ = null then
                            null
                        else
                            Date.FromText(
                                _,
                                [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                            ),
                    type nullable date
                },
                {
                    "Status",
                    each
                        if _ = null then
                            null
                        else
                            Text.Upper(Text.Trim(_), "vi-VN"),
                    type nullable text
                },
                {
                    "NetAmount",
                    each
                        if _ = null then
                            null
                        else
                            Number.FromText(Text.Trim(_), "en-US"),
                    type nullable number
                }
            },
            null,
            MissingField.Error
        )
in
    Cleaned
~~~

Trong ví dụ:

- OrderID bỏ khoảng trắng ở hai đầu.
- OrderDate được phân tích theo định dạng dd/MM/yyyy và culture vi-VN.
- Status được bỏ khoảng trắng rồi chuyển thành chữ hoa.
- NetAmount được chuyển từ text sang number; culture en-US được nêu rõ vì chuỗi mẫu dùng chữ số không có dấu phân cách.
- Các phép biến đổi đều giữ null thành null.
- MissingField.Error yêu cầu tất cả cột bắt buộc phải có; nếu nguồn thiếu một cột, truy vấn báo lỗi.

Đây là cách phù hợp khi schema nguồn là hợp đồng bắt buộc. Không dùng Ignore để che việc một cột doanh nghiệp quan trọng đột nhiên biến mất.

## 6. Vì sao cần khai báo kiểu kết quả?

Sau khi chuyển đổi giá trị, nên khai báo kiểu dữ liệu tương ứng:

| Cột | Hàm chuyển đổi | Kiểu kết quả |
|---|---|---|
| OrderID | Text.Trim | type nullable text |
| OrderDate | Date.FromText | type nullable date |
| Status | Text.Upper và Text.Trim | type nullable text |
| NetAmount | Number.FromText | type nullable number |

Kiểu dữ liệu ảnh hưởng tới:

- Phép lọc và so sánh ngày.
- Tổng, trung bình và phép tính số học.
- Quan hệ và mô hình dữ liệu trong Power BI.
- Định dạng và hiển thị trong báo cáo.
- Việc phát hiện dữ liệu sai kiểu ở bước tiếp theo.

Không để ngày ở dạng text chỉ vì nó trông giống ngày. Ví dụ "01/04/2026" có thể bị hiểu khác nhau giữa dd/MM/yyyy và MM/dd/yyyy. Hãy chỉ rõ Format và Culture khi nguồn không có kiểu ngày thực hoặc định dạng có thể mơ hồ.

### 6.1. Culture khi chuyển số và ngày

Number.FromText và Date.FromText có thể nhận culture/format để phân tích dữ liệu theo quy ước vùng.

Ví dụ:

~~~powerquery
Number.FromText("1250000", "en-US")
~~~

hoặc với số thập phân theo quy ước Việt Nam:

~~~powerquery
Number.FromText("1.250.000,50", "vi-VN")
~~~

Với ngày:

~~~powerquery
Date.FromText(
    "01/04/2026",
    [Format = "dd/MM/yyyy", Culture = "vi-VN"]
)
~~~

Chọn culture theo định dạng thực tế của nguồn, không dựa vào ngôn ngữ giao diện của người đang mở báo cáo. Nếu một cột trộn nhiều quy ước định dạng, cần chuẩn hóa tại nguồn hoặc phân loại dòng trước khi chuyển đổi.

## 7. Kiểm soát cột bị thiếu bằng MissingField

Tham số cuối cùng của Table.TransformColumns là missingField. Nó quyết định điều gì xảy ra khi tên cột trong transformOperations không có trong bảng.

Ba giá trị thường dùng:

| Giá trị | Hành vi | Dùng khi |
|---|---|---|
| MissingField.Error | Báo lỗi nếu cột được yêu cầu không tồn tại; đây là mặc định | Cột bắt buộc của hợp đồng dữ liệu |
| MissingField.Ignore | Bỏ qua thao tác trên cột không tồn tại | Cột thực sự tùy chọn và downstream không cần cột đó |
| MissingField.UseNull | Bổ sung cột bị thiếu với giá trị null | Muốn giữ schema đầu ra ổn định dù nguồn không có cột |

Các giá trị enum có mã số tương ứng 0, 1 và 2, nhưng nên viết tên MissingField.Error, MissingField.Ignore hoặc MissingField.UseNull để code dễ đọc. Không nên thay bằng số 0/1/2.

### 7.1. MissingField.Error — dừng khi thiếu cột bắt buộc

Đây là hành vi mặc định nếu không truyền missingField. Có thể khai báo rõ:

~~~powerquery
Table.TransformColumns(
    Source,
    {
        {"OrderID", each Text.Trim(_), type text},
        {"NetAmount", each Number.FromText(_), type number}
    },
    null,
    MissingField.Error
)
~~~

Nếu Source không có NetAmount, truy vấn phát sinh lỗi. Đây thường là lựa chọn đúng cho cột bắt buộc như khóa giao dịch, ngày nghiệp vụ, trạng thái và số tiền dùng tính KPI.

Một lỗi schema sớm thường tốt hơn một báo cáo vẫn chạy nhưng bỏ sót toàn bộ giá trị tiền.

### 7.2. MissingField.Ignore — bỏ qua cột tùy chọn

Nếu CampaignCode không có ở một số file nguồn và truy vấn không cần cột này để tính KPI, có thể bỏ qua:

~~~powerquery
let
    WithOptionalCampaign =
        Table.TransformColumns(
            CleanRequired,
            {
                {
                    "CampaignCode",
                    each if _ = null then null else Text.Upper(Text.Trim(_)),
                    type nullable text
                }
            },
            null,
            MissingField.Ignore
        )
in
    WithOptionalCampaign
~~~

Nếu CampaignCode không tồn tại, thao tác biến đổi bị bỏ qua và cột không được tạo. Nếu cột có tồn tại, các giá trị được chuẩn hóa như đã khai báo.

Hãy nhớ rằng Ignore không tạo ra cột rỗng. Nếu bước sau tham chiếu [CampaignCode], truy vấn vẫn có thể lỗi khi nguồn không có cột đó.

### 7.3. MissingField.UseNull — tạo cột với giá trị null

Nếu các bước downstream yêu cầu mọi bảng đều có CampaignCode, hãy dùng UseNull:

~~~powerquery
let
    WithStableCampaignSchema =
        Table.TransformColumns(
            CleanRequired,
            {
                {
                    "CampaignCode",
                    each
                        if _ = null then
                            null
                        else
                            Text.Upper(Text.Trim(_)),
                    type nullable text
                }
            },
            null,
            MissingField.UseNull
        )
in
    WithStableCampaignSchema
~~~

Nếu cột không tồn tại, Power Query bổ sung CampaignCode với giá trị null cho các dòng. Nếu cột có tồn tại, hàm chuẩn hóa được áp dụng cho các giá trị hiện có.

**Hàm biến đổi vẫn cần xử lý null.** Ví dụ trên dùng điều kiện if _ = null then null. Một hàm chỉ chấp nhận text hoặc một hàm chuyển đổi không chấp nhận null có thể phát sinh lỗi khi được gọi với giá trị null.

UseNull giúp giữ schema ổn định nhưng không chứng minh rằng nguồn có cung cấp dữ liệu. Nếu nghiệp vụ cần phân biệt “nguồn không xuất cột” với “nguồn xuất cột nhưng mọi giá trị đều null”, hãy lưu thêm metadata schema.

## 8. Phân biệt cột bị thiếu, ô null và giá trị lỗi

Ba trường hợp có cách xử lý khác nhau:

| Trường hợp | Ví dụ | Cách kiểm soát |
|---|---|---|
| Cột không tồn tại | File tháng 04 không có CampaignCode | MissingField |
| Cột tồn tại, ô null | CampaignCode có nhưng một dòng không có mã | Hàm biến đổi null-safe và kiểm tra null |
| Giá trị sai định dạng | NetAmount = "unknown" | try/otherwise có kiểm soát hoặc để lỗi hiển thị |

### 8.1. Null-safe transformation

Không nên gọi một hàm chuyển đổi mà không xem xét null. Mẫu an toàn:

~~~powerquery
each if _ = null then null else Number.FromText(Text.Trim(_), "en-US")
~~~

Kết quả:

- Null vẫn là null.
- Text số hợp lệ được chuyển thành số.
- Text không hợp lệ vẫn tạo lỗi chuyển đổi để người vận hành phát hiện.

### 8.2. Kiểm tra cột bắt buộc trước khi biến đổi

Có thể dùng Table.ColumnNames và List.Difference để liệt kê cột thiếu:

~~~powerquery
let
    RequiredColumns = {"OrderID", "OrderDate", "Status", "NetAmount"},
    MissingRequired =
        List.Difference(
            RequiredColumns,
            Table.ColumnNames(Source)
        ),
    CheckedSource =
        if List.IsEmpty(MissingRequired) then
            Source
        else
            error Error.Record(
                "Schema.Error",
                "Nguồn thiếu một hoặc nhiều cột bắt buộc.",
                MissingRequired
            )
in
    CheckedSource
~~~

Thông báo lỗi mang danh sách cột thiếu, giúp xác định nhanh file nào thay đổi schema. Có thể dùng Table.HasColumns khi chỉ cần kiểm tra đúng/sai:

~~~powerquery
Table.HasColumns(Source, {"OrderID", "OrderDate", "Status", "NetAmount"})
~~~

Table.HasColumns trả true nếu bảng có các cột được yêu cầu và false nếu thiếu ít nhất một cột. Kiểm tra này phù hợp cho điều kiện trước bước biến đổi.

### 8.3. Ghi nhận cột tùy chọn có xuất hiện trong nguồn hay không

Nếu dùng UseNull, cột đầu ra luôn tồn tại; muốn biết nguồn ban đầu có CampaignCode hay không, lưu trạng thái schema trước khi thêm cột:

~~~powerquery
let
    CampaignColumnExists = Table.HasColumns(Source, "CampaignCode"),
    WithCampaign =
        Table.TransformColumns(
            Source,
            {
                {
                    "CampaignCode",
                    each if _ = null then null else Text.Trim(_),
                    type nullable text
                }
            },
            null,
            MissingField.UseNull
        ),
    WithSchemaMetadata =
        Table.AddColumn(
            WithCampaign,
            "CampaignCode_SourceColumnPresent",
            each CampaignColumnExists,
            type logical
        )
in
    WithSchemaMetadata
~~~

Với file không có CampaignCode, cột CampaignCode trong kết quả là null và CampaignCode_SourceColumnPresent là false. Nếu nguồn có cột, cờ là true; từng dòng vẫn có thể có giá trị null riêng.

## 9. Dùng defaultTransformation cho các cột còn lại

Tham số thứ ba defaultTransformation là một hàm tùy chọn được áp dụng cho tất cả các cột không được liệt kê trong transformOperations.

Ví dụ muốn:

- Chuyển NetAmount thành số.
- Trim mọi cột text còn lại.
- Giữ nguyên các kiểu dữ liệu không phải text.

~~~powerquery
Table.TransformColumns(
    Source,
    {
        {
            "NetAmount",
            each if _ = null then null else Number.FromText(Text.Trim(_), "en-US"),
            type nullable number
        }
    },
    each
        if Value.Is(_, type text) then
            Text.Trim(_)
        else
            _,
    MissingField.Error
)
~~~

Default transformation không chỉ áp dụng cho cột text; nó được gọi trên mọi cột không được liệt kê. Vì vậy hàm mẫu phải kiểm tra kiểu bằng Value.Is trước khi gọi Text.Trim. Nếu dùng Text.Trim trực tiếp làm defaultTransformation, cột số, ngày hoặc logical có thể phát sinh lỗi.

### 9.1. Trường hợp dùng defaultTransformation

Phù hợp khi:

- Có nhiều cột text cùng cần trim.
- Có quy tắc chung áp dụng cho mọi cột chưa được xử lý riêng.
- Có thể xác định an toàn kiểu dữ liệu của giá trị trước khi biến đổi.

Không nên dùng nếu:

- Mỗi cột có quy tắc nghiệp vụ khác nhau.
- Có cột text phải giữ nguyên khoảng trắng có ý nghĩa.
- Không biết rõ kiểu dữ liệu của các cột còn lại.

Khi cần kiểm soát rõ từng cột, khai báo từng operation thường dễ kiểm toán hơn.

## 10. Tạo danh sách thao tác động từ schema

Nếu nguồn có nhiều cột text và danh sách tên cột được cấu hình, có thể tạo transformOperations bằng List.Transform. Cách này hữu ích khi số cột thay đổi nhưng quy tắc làm sạch giống nhau.

~~~powerquery
let
    Source = InputTable,
    CandidateTextColumns = {"CustomerName", "City", "SalesChannel"},
    ExistingTextColumns =
        List.Intersect(
            {
                CandidateTextColumns,
                Table.ColumnNames(Source)
            }
        ),
    Operations =
        List.Transform(
            ExistingTextColumns,
            (columnName) =>
                {
                    columnName,
                    (value) =>
                        if value = null then
                            null
                        else
                            Text.Trim(Text.From(value)),
                    type nullable text
                }
        ),
    Cleaned =
        Table.TransformColumns(
            Source,
            Operations,
            null,
            MissingField.Error
        )
in
    Cleaned
~~~

List.Intersect giới hạn thao tác vào các cột vừa có trong cấu hình vừa có trong nguồn. Điều này hữu ích khi các cột cấu hình đều là tùy chọn. Với cột bắt buộc, hãy kiểm tra riêng bằng List.Difference và dừng nếu thiếu; không để List.Intersect âm thầm bỏ qua một trường quan trọng.

Nếu muốn chỉ biến đổi các cột có kiểu text theo schema hiện tại, có thể kết hợp Table.Schema hoặc Table.ColumnNames với metadata kiểu. Tuy nhiên, hãy kiểm tra kết quả schema sau khi chuyển đổi; không giả định tên cột luôn đồng nghĩa với kiểu dữ liệu.

## 11. Table.TransformColumns không xử lý logic phụ thuộc nhiều cột

Trong hàm biến đổi:

~~~powerquery
{"NetAmount", each Number.FromText(_), type number}
~~~

_ là giá trị hiện tại của ô NetAmount. Hàm không nhận record của cả dòng, nên không thể trực tiếp kiểm tra [Status] hoặc [DiscountRate] của cùng dòng trong operation đó.

Nếu quy tắc phụ thuộc nhiều cột, hãy dùng Table.AddColumn hoặc biến đổi theo record/dòng.

Ví dụ: chỉ tính giá trị đủ điều kiện KPI khi Status là COMPLETED:

~~~powerquery
let
    WithKPIAmount =
        Table.AddColumn(
            Cleaned,
            "KPIAmount",
            each
                if [Status] = "COMPLETED" then
                    [NetAmount]
                else
                    null,
            type nullable number
        )
in
    WithKPIAmount
~~~

Ở đây each nhận record của dòng, vì vậy có thể tham chiếu [Status] và [NetAmount]. Không cố nhồi logic liên cột vào Table.TransformColumns.

## 12. Xử lý lỗi chuyển kiểu mà không che dữ liệu sai

Ví dụ NetAmount chứa:

| Giá trị nguồn | Kết quả mong muốn |
|---|---|
| "1250000" | 1250000 |
| null | null |
| "unknown" | Lỗi chuyển đổi có thể điều tra |
| "" | Lỗi hoặc quy tắc blank được phê duyệt |

Hàm chuyển đổi trực tiếp:

~~~powerquery
each if _ = null then null else Number.FromText(Text.Trim(_), "en-US")
~~~

Nếu giá trị là "unknown", truy vấn báo lỗi. Đối với KPI tài chính, thường nên giữ lỗi để chặn refresh thay vì thay dữ liệu lỗi thành 0.

### 12.1. Dùng try để tạo cột kiểm tra

Có thể tạo một cột kết quả try trước khi quyết định cách xử lý:

~~~powerquery
let
    WithAmountCheck =
        Table.AddColumn(
            Source,
            "AmountParse",
            each
                if [NetAmount] = null then
                    [HasError = false, Value = null, Error = null]
                else
                    try Number.FromText(Text.Trim([NetAmount]), "en-US"),
            type record
        ),
    InvalidRows =
        Table.SelectRows(
            WithAmountCheck,
            each [AmountParse][HasError] = true
        )
in
    InvalidRows
~~~

Truy vấn này trả các dòng có lỗi phân tích số để người vận hành kiểm tra. Khi cần tạo bảng kết quả, chỉ chuyển đổi sau khi đã xác nhận InvalidRows rỗng hoặc đã áp dụng quy tắc xử lý được chủ KPI phê duyệt.

Không nên viết:

~~~powerquery
each try Number.FromText(_) otherwise 0
~~~

nếu 0 là một giá trị nghiệp vụ hợp lệ. Cách đó biến chuỗi sai định dạng thành doanh thu bằng 0, làm sai KPI và che mất vấn đề nguồn.

### 12.2. Khi nào mới thay lỗi bằng null?

Chỉ thay lỗi bằng null khi hợp đồng dữ liệu nói rõ:

- Trường đó không bắt buộc.
- Giá trị không hợp lệ được xem là chưa có dữ liệu.
- Có cột hoặc log riêng ghi nhận số dòng lỗi.
- Người dùng báo cáo hiểu rằng null không phải số 0.

Nếu không có quy tắc như vậy, giữ lỗi hoặc tách bảng lỗi để xử lý.

## 13. So sánh Table.TransformColumns với các hàm liên quan

| Hàm | Mục đích | Khi nên dùng |
|---|---|---|
| Table.TransformColumns | Áp dụng hàm lên giá trị của một hoặc nhiều cột | Làm sạch, chuẩn hóa, chuyển đổi tùy biến |
| Table.TransformColumnTypes | Chuyển kiểu cho nhiều cột, có hỗ trợ culture | Khi chỉ cần thay đổi kiểu dữ liệu theo quy tắc chuyển đổi chuẩn |
| Table.SelectColumns | Chọn các cột cần giữ và kiểm soát cột thiếu | Chuẩn hóa schema đầu ra |
| Table.RenameColumns | Đổi tên cột | Đồng nhất tên trường từ nhiều nguồn |
| Table.AddColumn | Tạo cột mới, có thể dùng nhiều trường của một dòng | Logic phụ thuộc nhiều cột |
| Table.HasColumns | Kiểm tra một hay nhiều tên cột có tồn tại | Kiểm tra schema trước khi biến đổi |
| Table.ColumnNames | Lấy danh sách tên cột | Tạo kiểm tra hoặc thao tác động |

Table.TransformColumnTypes thường phù hợp khi chỉ cần chuyển kiểu. Table.TransformColumns linh hoạt hơn vì cho phép dùng hàm tùy biến như trim, upper, chuẩn hóa mã và kiểm tra giá trị trước khi trả kết quả.

### 13.1. Kết hợp SelectColumns và TransformColumns

Một luồng chuẩn hóa có thể:

1. Kiểm tra các cột bắt buộc.
2. Chọn các cột cần đưa vào mô hình.
3. Biến đổi nhiều cột bằng Table.TransformColumns.
4. Bổ sung cột tùy chọn bằng MissingField.UseNull nếu schema đầu ra yêu cầu.
5. Kiểm tra số dòng, kiểu dữ liệu và khóa.

Thứ tự phải dựa trên hợp đồng dữ liệu. Nếu SelectColumns đã loại bỏ cột, bước TransformColumns sau đó không thể biến đổi cột đó.

## 14. Tổ chức truy vấn theo hợp đồng schema

Với quy trình BI nhiều nguồn, nên chia cột thành hai nhóm:

**Cột bắt buộc**

- Khóa giao dịch.
- Ngày nghiệp vụ.
- Trạng thái.
- Giá trị tiền dùng cho KPI.

Nếu thiếu một trong các cột này, báo lỗi schema và dừng refresh. Không sử dụng MissingField.Ignore để che sự thay đổi nguồn.

**Cột tùy chọn**

- CampaignCode.
- SalesRegionDescription.
- PromotionLabel.
- SourceNote.

Nếu downstream yêu cầu schema ổn định, dùng MissingField.UseNull và ghi nhận metadata cột có xuất hiện hay không. Nếu downstream không dùng cột đó, MissingField.Ignore có thể phù hợp.

Không coi tất cả cột đều tùy chọn. Một trường khóa hoặc amount bị thiếu có thể làm báo cáo vẫn chạy nhưng kết quả sai.

### 14.1. Schema contract mẫu

| Trường | Bắt buộc? | Khi thiếu | Kiểm tra |
|---|---|---|---|
| OrderID | Có | Error | Không null, duy nhất theo grain |
| OrderDate | Có | Error | Chuyển date, không text |
| Status | Có | Error | Nằm trong danh mục trạng thái |
| NetAmount | Có | Error | Numeric hoặc null theo quy tắc được duyệt |
| CampaignCode | Không | UseNull | Null được phép, có metadata schema |
| SourceNote | Không | Ignore | Không dùng trong KPI |

Đây là hợp đồng ví dụ; chủ sở hữu dữ liệu phải xác nhận trường nào bắt buộc trong hệ thống thực.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Expression.Error: The column ... wasn't found | Cột được yêu cầu không tồn tại, MissingField mặc định Error | Xác nhận schema; chọn Error/Ignore/UseNull đúng nghiệp vụ |
| Cột tùy chọn biến mất khỏi kết quả | Đã dùng MissingField.Ignore | Dùng UseNull nếu cần schema đầu ra ổn định |
| Lỗi khi dùng UseNull | Hàm biến đổi không chấp nhận null | Thêm nhánh if _ = null then null |
| Number.FromText báo lỗi | Giá trị text sai định dạng hoặc culture không đúng | Kiểm tra nguồn và culture, dùng try để điều tra |
| Ngày bị đảo tháng/ngày | Format/Culture không phù hợp | Dùng Date.FromText với Format rõ ràng |
| Cột số thành text | Hàm trả text hoặc không khai báo kiểu kết quả đúng | Dùng hàm chuyển đổi số và kiểu nullable number |
| Cột không liên quan cũng bị thay đổi | defaultTransformation áp dụng lên các cột không liệt kê | Giới hạn operation hoặc kiểm tra kiểu trong hàm mặc định |
| Logic theo Status không chạy trong TransformColumns | Hàm chỉ nhận giá trị ô hiện tại | Dùng Table.AddColumn với record của dòng |
| Cột bắt buộc bị âm thầm bỏ qua | Dùng MissingField.Ignore quá rộng | Kiểm tra schema bằng Table.HasColumns/List.Difference |
| Dòng bị loại hoặc số tổng giảm | Bước lọc hoặc xử lý lỗi ở bước khác | So row count trước/sau từng bước và giữ bảng lỗi |

## 16. Ví dụ truy vấn hoàn chỉnh có kiểm tra schema

Đoạn M sau kết hợp kiểm tra cột bắt buộc, biến đổi nhiều cột, thêm CampaignCode nếu thiếu và ghi lại việc nguồn có cột tùy chọn hay không:

~~~powerquery
let
    Source =
        #table(
            type table [
                OrderID = nullable text,
                OrderDate = nullable text,
                Status = nullable text,
                NetAmount = nullable text
            ],
            {
                {" O-101 ", "01/04/2026", " completed ", "1250000"},
                {"O-102", "02/04/2026", "pending", "800000"},
                {"O-103", "03/04/2026", null, "0"},
                {"O-104", "04/04/2026", "cancelled", null}
            }
        ),

    RequiredColumns = {"OrderID", "OrderDate", "Status", "NetAmount"},
    MissingRequired =
        List.Difference(
            RequiredColumns,
            Table.ColumnNames(Source)
        ),
    CheckedSource =
        if List.IsEmpty(MissingRequired) then
            Source
        else
            error Error.Record(
                "Schema.Error",
                "Thiếu cột bắt buộc.",
                MissingRequired
            ),

    CampaignColumnExists =
        Table.HasColumns(CheckedSource, "CampaignCode"),

    CleanRequired =
        Table.TransformColumns(
            CheckedSource,
            {
                {
                    "OrderID",
                    each if _ = null then null else Text.Trim(_),
                    type nullable text
                },
                {
                    "OrderDate",
                    each
                        if _ = null then
                            null
                        else
                            Date.FromText(
                                _,
                                [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                            ),
                    type nullable date
                },
                {
                    "Status",
                    each
                        if _ = null then
                            null
                        else
                            Text.Upper(Text.Trim(_), "vi-VN"),
                    type nullable text
                },
                {
                    "NetAmount",
                    each
                        if _ = null then
                            null
                        else
                            Number.FromText(Text.Trim(_), "en-US"),
                    type nullable number
                }
            },
            null,
            MissingField.Error
        ),

    WithCampaign =
        Table.TransformColumns(
            CleanRequired,
            {
                {
                    "CampaignCode",
                    each
                        if _ = null then
                            null
                        else
                            Text.Upper(Text.Trim(_), "vi-VN"),
                    type nullable text
                }
            },
            null,
            MissingField.UseNull
        ),

    WithSchemaFlag =
        Table.AddColumn(
            WithCampaign,
            "CampaignCode_SourceColumnPresent",
            each CampaignColumnExists,
            type logical
        )
in
    WithSchemaFlag
~~~

Với nguồn mẫu, kết quả có bốn cột dữ liệu ban đầu/chuẩn hóa, cộng thêm CampaignCode và cờ CampaignCode_SourceColumnPresent (tổng cộng sáu cột). CampaignCode là null trên mọi dòng và cờ là false vì nguồn ban đầu không có cột này.

Nếu nguồn có CampaignCode, giá trị được trim và uppercase; cờ là true. Nếu nguồn thiếu một trong bốn cột bắt buộc, truy vấn dừng ở CheckedSource và nêu danh sách cột thiếu.

## 17. Đối soát sau biến đổi

Sau khi chuẩn hóa, không chỉ kiểm tra xem truy vấn có refresh thành công hay không. Cần so sánh số dòng, khóa và tổng theo trạng thái.

Với dữ liệu mẫu:

| Chỉ số | Kết quả |
|---|---:|
| Số dòng nguồn | 4 |
| COMPLETED | 1 |
| PENDING | 1 |
| CANCELLED | 1 |
| Status null | 1 |
| Tổng NetAmount của mọi dòng có số | 2.050.000 |
| Tổng NetAmount của COMPLETED | 1.250.000 |

Có thể kiểm tra số dòng:

~~~powerquery
Table.RowCount(WithSchemaFlag)
~~~

Kiểm tra số đơn hoàn tất:

~~~powerquery
Table.RowCount(
    Table.SelectRows(
        WithSchemaFlag,
        each [Status] = "COMPLETED"
    )
)
~~~

Tổng NetAmount của đơn hoàn tất:

~~~powerquery
List.Sum(
    Table.SelectRows(
        WithSchemaFlag,
        each [Status] = "COMPLETED"
    )[NetAmount]
)
~~~

Nếu Status null hoặc NetAmount null, không tự coi là trạng thái hoàn tất hoặc số tiền bằng 0. Hãy phân loại ngoại lệ, xác định nguồn và quy tắc nghiệp vụ trước khi đưa vào KPI.

## 18. Bài tập độc lập: chuẩn hóa bảng hóa đơn từ nhiều file tháng

**Bộ dữ liệu riêng**, không cộng với O-101…O-104. Nhóm BI nhận một bảng hóa đơn có schema bắt buộc:

- InvoiceID: text.
- InvoiceDate: text dạng dd/MM/yyyy.
- Status: text.
- GrossAmount: text biểu diễn số nguyên.
- DiscountRate: text biểu diễn tỷ lệ thập phân, ví dụ "0.10".
- PromoCode: cột tùy chọn, một số tháng không xuất cột này.

Dữ liệu mẫu tháng 05/2026:

| InvoiceID | InvoiceDate | Status | GrossAmount | DiscountRate |
|---|---|---|---:|---:|
| I-201 | 05/05/2026 | paid | 500000 | 0.10 |
| I-202 | 06/05/2026 | pending | 250000 | 0.00 |
| I-203 | 07/05/2026 | PAID | 400000 | 0.05 |
| I-204 | 08/05/2026 | cancelled | 0 | 0.00 |

Nguồn tháng này không có PromoCode. Một nguồn khác có thể có cột đó với giá trị như SPRING hoặc VIP.

**Yêu cầu:**

1. Viết một lần Table.TransformColumns để trim InvoiceID, parse InvoiceDate, chuẩn hóa Status và chuyển GrossAmount/DiscountRate sang number.
2. Dùng MissingField.Error cho năm cột bắt buộc.
3. Dùng MissingField.UseNull để bảo đảm PromoCode luôn có trong schema đầu ra.
4. Thêm cột PromoCode_SourceColumnPresent để phân biệt nguồn không có cột với nguồn có cột nhưng giá trị null.
5. Tạo cột NetAmount chỉ tính cho Status = PAID bằng Table.AddColumn.
6. Nêu kết quả nếu nguồn thiếu GrossAmount, nếu nguồn thiếu PromoCode và nếu một dòng có GrossAmount = "unknown".
7. Đối soát số dòng, số PAID và tổng NetAmount.

### 18.1. Gợi ý tự đối chiếu

| InvoiceID | Status sau chuẩn hóa | NetAmount |
|---|---|---:|
| I-201 | PAID | 450.000 |
| I-202 | PENDING | null |
| I-203 | PAID | 380.000 |
| I-204 | CANCELLED | null |

Kết quả:

- Số dòng: **4**.
- PAID: **2**.
- Gross của PAID: **900.000**.
- Discount của PAID: **70.000**.
- NetAmount của PAID: **830.000**.
- PromoCode thiếu: UseNull tạo cột null; PromoCode_SourceColumnPresent = false.
- GrossAmount thiếu: MissingField.Error hoặc kiểm tra schema bắt buộc sẽ dừng truy vấn.
- GrossAmount = "unknown": lỗi chuyển đổi; không tự đổi thành 0.

Một công thức M minh họa cho cột NetAmount:

~~~powerquery
Table.AddColumn(
    Cleaned,
    "NetAmount",
    each
        if [Status] = "PAID" then
            [GrossAmount] * (1 - [DiscountRate])
        else
            null,
    type nullable number
)
~~~

## 19. Tiêu chí chấp nhận có thể kiểm thử

Dùng bộ dữ liệu Orders ở mục 4–5 và truy vấn hoàn chỉnh ở mục 16:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Biến đổi một cột bằng operation descriptor hai phần tử | Chỉ cột được chỉ định được biến đổi |
| **AC-02** | Biến đổi nhiều cột trong một lần gọi | Mỗi operation được áp dụng đúng cột tương ứng |
| **AC-03** | OrderID có khoảng trắng đầu/cuối | O-101 được trim thành O-101 |
| **AC-04** | OrderDate là text dd/MM/yyyy | Được chuyển thành kiểu date, ngày 01/04/2026 không bị đảo tháng/ngày |
| **AC-05** | Status có khoảng trắng và chữ thường | " completed " thành COMPLETED |
| **AC-06** | NetAmount chứa "1250000" | Được chuyển thành số 1.250.000 |
| **AC-07** | Status hoặc NetAmount là null | Null vẫn là null, không bị ép thành chuỗi hoặc số 0 |
| **AC-08** | Nguồn thiếu OrderID hoặc NetAmount bắt buộc | MissingField.Error/schema check làm truy vấn dừng |
| **AC-09** | Nguồn thiếu CampaignCode và dùng MissingField.Ignore | Không phát sinh lỗi từ operation tùy chọn; cột không được tạo |
| **AC-10** | Nguồn thiếu CampaignCode và dùng MissingField.UseNull | CampaignCode được tạo với giá trị null trên các dòng |
| **AC-11** | Nguồn có CampaignCode | Giá trị text được trim/uppercase theo hàm đã khai báo |
| **AC-12** | Dùng defaultTransformation với Value.Is | Chỉ giá trị text ở cột không liệt kê được trim; số và ngày giữ nguyên |
| **AC-13** | Thiếu cột bắt buộc được kiểm tra bằng List.Difference | Thông báo lỗi liệt kê đúng tên cột thiếu |
| **AC-14** | Dùng CampaignCode_SourceColumnPresent | Cờ false khi nguồn không có cột; true khi nguồn có cột, kể cả khi ô riêng lẻ là null |
| **AC-15** | NetAmount chứa "unknown" | Lỗi chuyển đổi được giữ/đưa vào bảng kiểm tra; không tự đổi thành 0 |
| **AC-16** | Quy tắc KPI phụ thuộc Status và NetAmount | Dùng Table.AddColumn với record của dòng, không tham chiếu cột khác trong lambda của TransformColumns |
| **AC-17** | Đối soát bảng Orders mẫu | 4 dòng; 1 COMPLETED; tổng COMPLETED 1.250.000 VND |
| **AC-18** | Đối soát bài tập hóa đơn | 4 dòng; 2 PAID; tổng NetAmount PAID 830.000 VND |

Với mỗi AC, lưu tên nguồn, schema trước/sau, giá trị đầu vào, giá trị mong đợi, kết quả thực tế và PASS/FAIL. Các AC-08 và AC-15 là ca lỗi; PASS nghĩa là truy vấn phát hiện và chặn dữ liệu không hợp lệ, không phải ép trả về một bảng có số liệu giả.

## 20. Checklist thiết kế Table.TransformColumns

- [ ] Đã xác định cột nào bắt buộc và cột nào tùy chọn?
- [ ] Có kiểm tra schema trước khi biến đổi cột bắt buộc?
- [ ] Mỗi operation có đúng tên cột, hàm biến đổi và kiểu kết quả?
- [ ] Danh sách operation nhiều cột có cấu trúc lồng nhau chính xác?
- [ ] Các hàm biến đổi có xử lý null theo quy tắc?
- [ ] Format/Culture đã rõ khi parse ngày và số từ text?
- [ ] MissingField.Error được dùng cho cột quan trọng?
- [ ] MissingField.Ignore chỉ dùng khi downstream không cần cột bị thiếu?
- [ ] MissingField.UseNull được dùng khi cần schema đầu ra ổn định?
- [ ] Có metadata để phân biệt cột nguồn không tồn tại với cột nguồn toàn null?
- [ ] defaultTransformation có kiểm tra kiểu dữ liệu trước khi áp dụng?
- [ ] Không dùng Table.TransformColumns cho logic cần truy cập nhiều cột của cùng một dòng?
- [ ] Lỗi chuyển kiểu được hiển thị hoặc ghi nhận, không âm thầm đổi thành 0?
- [ ] Đã đối soát số dòng, khóa, trạng thái, null và tổng trước/sau?
- [ ] Bước downstream chỉ tham chiếu những cột chắc chắn có trong schema đầu ra?

**Ghi nhớ:** Table.TransformColumns giúp khai báo nhiều phép biến đổi cột trong cùng một bước. MissingField.Error bảo vệ hợp đồng cột bắt buộc; MissingField.Ignore bỏ qua cột tùy chọn; MissingField.UseNull tạo cột null để giữ schema ổn định. Hãy xử lý null và lỗi chuyển kiểu riêng, kiểm tra schema trước khi tính KPI và dùng Table.AddColumn khi logic phụ thuộc nhiều cột của cùng một dòng.

**Tài liệu tham khảo chính thức:**

- [Table.TransformColumns — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-transformcolumns)
- [MissingField.Type — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/missingfield-type)
- [Table.HasColumns — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-hascolumns)
- [Table.ColumnNames — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-columnnames)
- [Table.TransformColumnTypes — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-transformcolumntypes)
