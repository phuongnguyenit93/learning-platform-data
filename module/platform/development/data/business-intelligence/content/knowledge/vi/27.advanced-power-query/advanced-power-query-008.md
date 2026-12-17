# Đánh giá ghép gần đúng trên tên khách hàng bằng mẫu đã gán nhãn

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích khi nào nên dùng **Fuzzy Merge** trong Power Query để tìm các tên khách hàng có khả năng cùng chỉ một thực thể.
2. Chuẩn hóa dữ liệu tên trước khi ghép và phân biệt chuẩn hóa xác định với so khớp gần đúng.
3. Tạo một tập cặp tên đã được con người gán nhãn **Match/No match** để kiểm thử.
4. Dùng ngưỡng tương đồng, transformation table, tùy chọn bỏ qua hoa/thường và khoảng trắng, cùng cột similarity score để xem ứng viên.
5. Đo precision và recall trên tập đã gán nhãn, chọn vùng tự động ghép, cần rà soát và không ghép.
6. Thiết kế quy trình xác nhận khách hàng bằng thông tin định danh độc lập trước khi hợp nhất hồ sơ trong hệ thống **BUSINESS_INTELLIGENCE**.

## 1. Bài toán: cùng một khách hàng nhưng tên được ghi khác nhau

Một doanh nghiệp có dữ liệu khách hàng đến từ CRM, website, cửa hàng và hệ thống kế toán. Cùng một doanh nghiệp có thể được ghi thành:

- `Công ty An Phát`
- `CÔNG TY AN PHÁT`
- `Công ty An Phá`
- `CTY An Phát`

Một cá nhân cũng có thể xuất hiện với lỗi gõ hoặc biến thể:

- `Nguyễn Thị Hồng`
- `Nguyễn Thị Hông`
- `Nguyễn Thị Hồng `

Nếu ghép bằng phép so sánh chính xác (exact match), những tên có khác biệt nhỏ sẽ không khớp. Điều này làm số khách hàng bị đếm trùng, lịch sử giao dịch phân tán và KPI khách hàng duy nhất bị sai.

**Fuzzy Merge** trong Power Query giúp tìm các giá trị văn bản tương tự nhau và trả về một hoặc nhiều ứng viên có khả năng khớp. Nó hữu ích cho bước khám phá và đề xuất ghép, nhưng không tự chứng minh hai bản ghi là cùng một pháp nhân hoặc cùng một cá nhân.

Một tên gần giống có thể thuộc hai khách hàng khác nhau. Ví dụ `An Phát` và `An Phát Logistics` có thể là hai công ty riêng. Vì vậy, quy trình BI cần có dữ liệu đã gán nhãn, ngưỡng được kiểm thử, trạng thái rà soát và định danh độc lập như mã số thuế hoặc mã khách hàng nguồn.

## 2. Exact match, chuẩn hóa và fuzzy match khác nhau thế nào?

| Phương pháp | Cách hoạt động | Ví dụ | Vai trò |
|---|---|---|---|
| **Exact match** | So sánh giá trị theo đúng quy tắc so sánh | `AN PHAT` khác `An Phát` nếu chưa chuẩn hóa | Ghép khóa đáng tin cậy khi dữ liệu chuẩn |
| **Chuẩn hóa xác định** | Biến thể được xử lý theo quy tắc rõ ràng trước khi so sánh | Trim khoảng trắng, viết thường, chuẩn hóa dấu câu | Loại bỏ khác biệt trình bày có thể dự đoán |
| **Fuzzy match** | Tìm các chuỗi gần nhau theo thuật toán tương đồng | `Nguyễn Thị Hông` có thể được đề xuất gần `Nguyễn Thị Hồng` | Tìm ứng viên khi còn lỗi gõ hoặc biến thể |
| **Xác nhận thực thể** | Dùng định danh và quy tắc nghiệp vụ để quyết định có cùng khách hàng không | Mã số thuế, mã khách hàng, địa chỉ, điện thoại | Quyết định cuối cùng trước khi hợp nhất |

Nên dùng exact match trên khóa ổn định trước, chuẩn hóa các trường văn bản sau, rồi mới dùng fuzzy match cho phần chưa ghép được. Không cần fuzzy match mọi dòng nếu mã số thuế hoặc CustomerID đã xác định duy nhất.

## 3. Chuẩn bị dữ liệu và mức hạt

Ví dụ có hai bảng:

**CRMLeads** — tên được nhập từ biểu mẫu hoặc nhân viên:

| LeadID | CustomerName |
|---|---|
| L001 | Công ty An Phát |
| L002 | Nguyễn Thị Hông |
| L003 | An Bình Tradding |
| L004 | An Phát |
| L005 | Công ty Minh Long |
| L006 | Nguyễn Hồng |

**CustomerMaster** — danh mục khách hàng đã quản trị:

| CustomerID | CustomerName |
|---|---|
| C001 | Công ty An Phát |
| C002 | An Phát Logistics |
| C003 | Nguyễn Thị Hồng |
| C004 | An Bình Trading |
| C005 | Công ty Minh Long |
| C006 | Nguyễn Hồng Phát |

Mỗi dòng trong CRMLeads là một lead; mỗi dòng trong CustomerMaster là một hồ sơ khách hàng chuẩn. Hai bảng có mức hạt khác nhau. Một lead có thể có nhiều ứng viên, nhưng một hồ sơ master không nên bị gộp với hồ sơ khác chỉ vì tên gần nhau.

Trước khi ghép, xác định:

- `LeadID` và `CustomerID` có duy nhất trong từng bảng không?
- Tên khách hàng có null hoặc chuỗi rỗng không?
- Có mã số thuế, số điện thoại, email, địa chỉ hoặc quốc gia để xác nhận không?
- Một khách hàng có nhiều tên giao dịch hoặc thương hiệu hợp lệ không?
- Một pháp nhân có thể có nhiều chi nhánh nhưng dùng chung tên không?
- Có quy tắc nào cấm tự động ghép, ví dụ khách hàng cá nhân hoặc dữ liệu nhạy cảm không?

Không dùng tên làm khóa chính lâu dài. Fuzzy match chỉ đề xuất quan hệ giữa `LeadID` và `CustomerID`; khóa định danh vẫn phải là ID ổn định.

## 4. Chuẩn hóa tên trước khi so khớp

### 4.1. Các bước chuẩn hóa thường dùng

Trước khi bật fuzzy matching, nên áp dụng quy tắc xác định:

1. Giữ lại cột tên gốc để kiểm toán.
2. Loại ký tự điều khiển không in được.
3. Bỏ khoảng trắng ở đầu và cuối.
4. Chuẩn hóa chữ hoa/thường.
5. Thay một số dấu câu đã được thống nhất bằng khoảng trắng.
6. Gộp nhiều khoảng trắng liên tiếp thành một.
7. Chuẩn hóa các hậu tố hoặc chữ viết tắt chỉ khi có bảng quy tắc được duyệt.

Không nên xóa tùy tiện từ như `TNHH`, `JSC`, `Trading`, `Logistics` hoặc `Chi nhánh`. Những từ này có thể giúp phân biệt hai pháp nhân hoặc hai đơn vị kinh doanh khác nhau.

### 4.2. Tạo hàm chuẩn hóa tên

Tạo một Blank Query, mở Advanced Editor và đặt tên hàm `fnNormalizeCustomerName`:

~~~powerquery
(value as nullable text) as nullable text =>
let
    CleanText =
        if value = null then
            null
        else
            Text.Clean(value),

    Trimmed =
        if CleanText = null then
            null
        else
            Text.Trim(CleanText),

    Lowered =
        if Trimmed = null then
            null
        else
            Text.Lower(Trimmed, "vi-VN"),

    PunctuationNormalized =
        if Lowered = null then
            null
        else
            Text.Replace(
                Text.Replace(Lowered, ".", " "),
                ",",
                " "
            ),

    Parts =
        if PunctuationNormalized = null then
            {}
        else
            List.Select(
                Text.Split(PunctuationNormalized, " "),
                each _ <> ""
            ),

    Result = Text.Combine(Parts, " ")
in
    if Result = "" then null else Result
~~~

Hàm này:

- Giữ null là null.
- Loại ký tự điều khiển và khoảng trắng đầu/cuối.
- Chuyển chữ về dạng thường theo culture `vi-VN`.
- Chuẩn hóa dấu chấm và dấu phẩy thành khoảng trắng.
- Tách rồi ghép lại để gộp nhiều khoảng trắng liên tiếp.

Hàm **không xóa dấu tiếng Việt** và không loại các từ có ý nghĩa pháp lý. Không nên mặc định rằng khác biệt dấu tiếng Việt luôn được xử lý như nhau ở mọi nguồn hoặc phiên bản. Nếu dữ liệu nguồn thường bỏ dấu, hãy tạo quy tắc chuyển đổi có kiểm soát và kiểm thử trên tập tên thực tế trước khi dùng.

### 4.3. Giữ tên gốc và thêm cột NameKey

Trong mỗi bảng, thêm cột phụ:

~~~powerquery
Table.AddColumn(
    Source,
    "NameKey",
    each fnNormalizeCustomerName([CustomerName]),
    type nullable text
)
~~~

Kết quả ví dụ:

| CustomerName (gốc) | NameKey |
|---|---|
| `Công ty An Phát` | `công ty an phát` |
| ` CÔNG TY AN PHÁT ` | `công ty an phát` |
| `An Bình Trading` | `an bình trading` |
| `An Bình Tradding` | `an bình tradding` |

Chuẩn hóa làm cho một số khác biệt trình bày biến mất, nhưng lỗi gõ như `tradding` vẫn còn. Đó là phần fuzzy matching có thể giúp tìm ứng viên.

## 5. Tạo tập cặp đã gán nhãn

Trước khi chọn threshold, cần một bộ dữ liệu đại diện có kết luận của con người. Mỗi cặp gồm tên đầu vào, tên trong master và nhãn:

- `Match = true`: hai tên thuộc cùng một khách hàng đã được xác minh.
- `Match = false`: hai tên thuộc hai khách hàng khác nhau hoặc chưa đủ bằng chứng để xác nhận là cùng thực thể.

Ví dụ tập kiểm thử:

| CRM name | Master name | Nhãn | Lý do |
|---|---|---|---|
| Công ty An Phát | Công ty An Phát | Match | Trùng tên chuẩn |
| Nguyễn Thị Hông | Nguyễn Thị Hồng | Match | Sai một ký tự, đã xác minh bằng thông tin liên hệ |
| An Bình Tradding | An Bình Trading | Match | Lỗi gõ, đã xác minh mã số thuế |
| Công ty Minh Long | Công ty Minh Long | Match | Trùng tên chuẩn |
| An Phát | Công ty An Phát | No match | Chỉ có tên rút gọn, chưa đủ định danh |
| An Phát | An Phát Logistics | No match | Hai pháp nhân riêng |
| Nguyễn Hồng | Nguyễn Thị Hồng | No match | Thiếu thành phần tên, không có bằng chứng cùng người |
| Nguyễn Hồng | Nguyễn Hồng Phát | No match | Tên gần nhau nhưng là hồ sơ khác |

Đây là nhãn minh họa cho bài học. Trong dự án thật, nhãn phải do người có thẩm quyền xác minh từ dữ liệu đáng tin cậy; không gán nhãn chỉ dựa trên kết quả fuzzy mà chính mô hình vừa tạo ra.

### 5.1. Chia tập hiệu chỉnh và tập kiểm tra

Không nên chọn threshold rồi đánh giá trên đúng những cặp đã dùng để chọn ngưỡng mà không có kiểm tra độc lập. Hãy chia dữ liệu:

- **Tập hiệu chỉnh (validation):** dùng thử nhiều ngưỡng, tùy chọn và quy tắc.
- **Tập kiểm tra (holdout):** giữ lại các cặp chưa dùng khi hiệu chỉnh để ước lượng chất lượng trên dữ liệu mới.

Các cặp cần đại diện cho:

- Tên rất giống nhưng thuộc khách hàng khác nhau.
- Tên có lỗi gõ một hoặc hai ký tự.
- Tên có từ viết tắt.
- Tên bị đảo thứ tự từ.
- Tên thiếu hậu tố pháp lý.
- Tên phổ biến có nhiều khách hàng trùng hoặc gần nhau.

Nếu chỉ lấy các cặp dễ ghép, precision và recall đo được sẽ quá lạc quan so với dữ liệu vận hành.

## 6. Fuzzy Merge trong Power Query

### 6.1. Thao tác trên giao diện

1. Mở Power Query Editor và chọn truy vấn `CRMPrepared`.
2. Chọn **Home → Merge Queries** hoặc **Merge Queries as New**.
3. Chọn bảng thứ hai là `MasterPrepared`.
4. Chọn cột `NameKey` ở cả hai bảng.
5. Chọn loại join, thường là **Left Outer** để giữ mọi lead và trả về các ứng viên nếu có.
6. Bật **Use fuzzy matching to perform the merge**.
7. Mở **Fuzzy matching options** để cấu hình threshold, ignore case, ignore spaces, transformation table và similarity score nếu phiên bản hỗ trợ.
8. Xem các ứng viên được trả về; không mặc định chọn ứng viên đầu tiên làm khách hàng chuẩn.

Fuzzy merge áp dụng cho cột văn bản. Nếu cột đang là Any hoặc Number, chuyển sang Text có chủ đích trước khi ghép. Không chuyển ID số thành text rồi fuzzy match như thể ID là tên.

### 6.2. Các tùy chọn quan trọng

| Tùy chọn | Tác dụng | Cách dùng có kiểm soát |
|---|---|---|
| **Similarity threshold** | Ngưỡng tối thiểu để coi một cặp là ứng viên | Thử nhiều ngưỡng trên dữ liệu đã gán nhãn |
| **Ignore case** | Bỏ qua khác biệt chữ hoa/thường | Thường bật khi chữ hoa/thường không mang ý nghĩa phân biệt |
| **Ignore spaces** | Bỏ qua một số khác biệt về khoảng trắng | Dùng cùng bước chuẩn hóa; kiểm tra tên có cấu trúc ghép từ |
| **Match by combining text parts** | Cho phép xem xét các phần từ khi thứ tự từ khác nhau | Chỉ bật nếu đảo thứ tự từ là biến thể hợp lệ trong dữ liệu |
| **Show similarity scores** | Trả về điểm tương đồng cho ứng viên | Dùng để xếp hạng và rà soát; không coi là xác suất |
| **Transformation table** | Áp dụng ánh xạ các biến thể từ/đến trước khi so khớp | Chỉ dùng bảng từ điển đã được duyệt |
| **Maximum number of matches** | Giới hạn số ứng viên trả về cho mỗi dòng (nếu giao diện/connector cung cấp) | Trả nhiều ứng viên để xem trường hợp mơ hồ; đừng chỉ lấy một khi chưa kiểm chứng |

Các tùy chọn và cách hiển thị có thể khác giữa Excel Power Query và Power BI Desktop. Kiểm tra giao diện phiên bản đang dùng trước khi đưa quy trình vào tài liệu vận hành.

### 6.3. Threshold không phải xác suất đúng

Threshold thường nằm trong khoảng từ 0 đến 1:

- Ngưỡng cao hơn thường làm điều kiện khớp chặt hơn, giảm số ứng viên nhưng có thể bỏ sót cặp đúng.
- Ngưỡng thấp hơn thường trả về nhiều ứng viên hơn, tăng cơ hội tìm được cặp đúng nhưng cũng tăng ghép nhầm.

Ví dụ, `0.80` không có nghĩa là có 80% khả năng hai hồ sơ là cùng khách hàng. Đây là ngưỡng tương đồng của thuật toán, không phải xác suất đã được hiệu chỉnh trên dữ liệu của doanh nghiệp.

Không chọn một threshold chung cho mọi bảng. Tên cá nhân, tên công ty, tên thương hiệu và tên địa điểm có cấu trúc khác nhau; mỗi loại có thể cần quy tắc riêng.

## 7. Transformation table cho chữ viết tắt và biến thể có kiểm soát

Khi dữ liệu có quy ước viết tắt ổn định, có thể tạo bảng chuyển đổi:

| From | To |
|---|---|
| cty tnhh | công ty trách nhiệm hữu hạn |
| cty | công ty |
| co ltd | company limited |

Trong Power Query, tạo bảng có hai cột văn bản tên chính xác `From` và `To`. Bảng này giúp thuật toán hiểu một số cách viết tương đương đã được phê duyệt.

Ví dụ tạo bảng bằng M:

~~~powerquery
#table(
    type table [From = text, To = text],
    {
        {"cty tnhh", "công ty trách nhiệm hữu hạn"},
        {"cty", "công ty"},
        {"co ltd", "company limited"}
    }
)
~~~

Chỉ thêm quy tắc khi có bằng chứng nghiệp vụ. Không ánh xạ `An Phát` thành `An Phát Logistics` chỉ vì hai tên thường xuất hiện cùng nhau; đó có thể là hai thực thể riêng. Sau khi cập nhật transformation table, phải chạy lại tập kiểm thử vì ánh xạ mới có thể làm thay đổi nhiều kết quả ghép.

## 8. Ví dụ M: tạo ứng viên fuzzy và giữ nhiều kết quả

Giả sử đã có hai Excel Table:

- `CRMLeads`: `LeadID`, `CustomerName`.
- `CustomerMaster`: `CustomerID`, `CustomerName`.

Đã tạo hàm `fnNormalizeCustomerName` ở mục 4.2. Tạo truy vấn mới:

~~~powerquery
let
    CRMSource =
        Excel.CurrentWorkbook(){[Name = "CRMLeads"]}[Content],

    MasterSource =
        Excel.CurrentWorkbook(){[Name = "CustomerMaster"]}[Content],

    CRMTyped =
        Table.TransformColumnTypes(
            CRMSource,
            {
                {"LeadID", type text},
                {"CustomerName", type text}
            }
        ),

    MasterTyped =
        Table.TransformColumnTypes(
            MasterSource,
            {
                {"CustomerID", type text},
                {"CustomerName", type text}
            }
        ),

    CRMPrepared =
        Table.AddColumn(
            CRMTyped,
            "NameKey",
            each fnNormalizeCustomerName([CustomerName]),
            type nullable text
        ),

    MasterPrepared =
        Table.AddColumn(
            MasterTyped,
            "NameKey",
            each fnNormalizeCustomerName([CustomerName]),
            type nullable text
        ),

    NameTransform =
        #table(
            type table [From = text, To = text],
            {
                {"cty tnhh", "công ty trách nhiệm hữu hạn"},
                {"cty", "công ty"}
            }
        ),

    FuzzyMerged =
        Table.FuzzyNestedJoin(
            CRMPrepared,
            {"NameKey"},
            MasterPrepared,
            {"NameKey"},
            "Candidates",
            JoinKind.LeftOuter,
            [
                IgnoreCase = true,
                IgnoreSpace = true,
                Threshold = 0.75,
                NumberOfMatches = 3,
                SimilarityColumnName = "Similarity",
                TransformationTable = NameTransform
            ]
        ),

    ExpandedCandidates =
        Table.ExpandTableColumn(
            FuzzyMerged,
            "Candidates",
            {"CustomerID", "CustomerName", "Similarity"},
            {
                "CandidateCustomerID",
                "CandidateCustomerName",
                "Similarity"
            }
        )
in
    ExpandedCandidates
~~~

Giải thích:

1. Đọc hai bảng và đặt kiểu Text cho ID, tên.
2. Tạo `NameKey` từ tên gốc; cột `CustomerName` ban đầu vẫn được giữ.
3. Tạo transformation table có hai cột From/To.
4. `Table.FuzzyNestedJoin` ghép `NameKey` với `NameKey` và lưu các kết quả trong cột bảng lồng `Candidates`.
5. `Threshold = 0.75` và `NumberOfMatches = 3` chỉ là cấu hình minh họa để khám phá ứng viên, không phải ngưỡng khuyến nghị chung.
6. `SimilarityColumnName` yêu cầu trả về điểm tương đồng để người phân tích xem xét.
7. `Table.ExpandTableColumn` bung ứng viên thành các dòng để rà soát.

Nếu không có ứng viên, các cột candidate có thể là null. Nếu có nhiều ứng viên, một LeadID có thể xuất hiện trên nhiều dòng sau khi expand. Đừng đếm số lead bằng số dòng sau expand; hãy đếm distinct LeadID hoặc chọn một quan hệ đã được phê duyệt.

## 9. Đọc kết quả: ứng viên, không phải quyết định

Với bộ dữ liệu ví dụ, các trường hợp có thể cần xem xét:

| LeadID | Tên CRM | Ứng viên master | Cách xử lý |
|---|---|---|---|
| L001 | Công ty An Phát | C001 — Công ty An Phát | Exact match sau chuẩn hóa; vẫn kiểm tra ID nếu dùng để hợp nhất pháp nhân |
| L002 | Nguyễn Thị Hông | C003 — Nguyễn Thị Hồng | Ứng viên gần; xác minh bằng số điện thoại/email hoặc thông tin được phép |
| L003 | An Bình Tradding | C004 — An Bình Trading | Ứng viên lỗi gõ; xác minh mã số thuế hoặc địa chỉ |
| L004 | An Phát | C001 — Công ty An Phát; C002 — An Phát Logistics | Mơ hồ; không tự động chọn |
| L005 | Công ty Minh Long | C005 — Công ty Minh Long | Exact match sau chuẩn hóa |
| L006 | Nguyễn Hồng | C003 hoặc C006 | Tên ngắn và gần nhiều hồ sơ; yêu cầu xác minh thủ công |

Bảng trên minh họa quyết định nghiệp vụ, không khẳng định Power Query sẽ trả đúng các ứng viên hoặc điểm số cố định. Kết quả thực tế phụ thuộc dữ liệu, ngưỡng, tùy chọn và phiên bản.

### 9.1. Vì sao phải giữ nhiều ứng viên?

Nếu chỉ lấy ứng viên đầu tiên:

- Hai hồ sơ có tên gần nhau có thể bị ghép nhầm.
- Không biết ứng viên đứng thứ hai gần đến mức nào.
- Không phát hiện được trường hợp nhiều khách hàng cùng tên.
- Khó đánh giá độ mơ hồ của quyết định.

Giữ top 2–3 ứng viên trong giai đoạn kiểm thử giúp người rà soát thấy mức chênh giữa ứng viên tốt nhất và các ứng viên khác. Khi triển khai, số lượng ứng viên cần cân bằng giữa khả năng điều tra và hiệu năng.

### 9.2. Điểm similarity không phải xác suất

Điểm tương đồng cao chỉ nói rằng hai chuỗi gần nhau theo cách thuật toán đánh giá. Nó không xác nhận:

- Cùng mã số thuế.
- Cùng pháp nhân.
- Cùng người.
- Cùng địa chỉ.
- Cùng tài khoản thanh toán.

Một cặp tên gần như giống hệt vẫn có thể là hai doanh nghiệp độc lập. Ngược lại, một khách hàng có thể đổi tên pháp lý và không còn gần tên cũ; cần dựa vào ID và lịch sử thay đổi.

## 10. Hiệu chỉnh threshold bằng tập đã gán nhãn

### 10.1. Tạo dự đoán ở từng ngưỡng

Chạy cùng một tập cặp đã gán nhãn với một số ngưỡng, ví dụ:

- 0.60
- 0.70
- 0.80
- 0.90

Đây chỉ là các điểm thử để quan sát sự thay đổi, không phải ngưỡng mặc định cho mọi dự án. Với mỗi ngưỡng, đánh dấu cặp được đề xuất là Match hoặc No match rồi so với nhãn thật.

### 10.2. Confusion matrix

| | Thực tế Match | Thực tế No match |
|---|---:|---:|
| **Dự đoán Match** | True Positive (TP) | False Positive (FP) |
| **Dự đoán No match** | False Negative (FN) | True Negative (TN) |

Các chỉ số:

**Precision**

`Precision = TP / (TP + FP)`

Trong các cặp hệ thống đề xuất ghép, có bao nhiêu cặp thực sự đúng?

**Recall**

`Recall = TP / (TP + FN)`

Trong tất cả cặp thực sự đúng, hệ thống tìm được bao nhiêu?

**F1 score**

`F1 = 2 × Precision × Recall / (Precision + Recall)`

F1 giúp xem cân bằng giữa precision và recall, nhưng không thay thế việc đánh giá chi phí của ghép nhầm và bỏ sót trong nghiệp vụ.

### 10.3. Ví dụ tính chỉ số

Giả sử trên tập kiểm tra:

- TP = 42
- FP = 3
- FN = 8
- TN = 147

Khi đó:

- Precision = 42 / (42 + 3) = **93,33%**.
- Recall = 42 / (42 + 8) = **84,00%**.
- F1 xấp xỉ **88,42%**.

Đây là số liệu minh họa để thực hành tính metric, không phải hiệu năng đo được của Power Query. Trong dự án thật, phải tính từ nhãn và dự đoán trên holdout set.

### 10.4. Chọn ngưỡng theo chi phí nghiệp vụ

Ghép nhầm hai pháp nhân có thể nghiêm trọng hơn bỏ sót một cặp đúng:

- Ghép nhầm có thể gộp doanh thu, công nợ, hạn mức tín dụng hoặc dữ liệu cá nhân vào sai hồ sơ.
- Bỏ sót có thể làm một khách hàng xuất hiện hai lần, khiến KPI khách hàng duy nhất cao hơn thực tế.

Nếu hậu quả của false positive lớn, ưu tiên precision cao và chuyển vùng không chắc chắn sang rà soát thủ công. Nếu mục tiêu chỉ là tạo danh sách gợi ý cho nhân viên xem, có thể ưu tiên recall cao hơn vì quyết định cuối vẫn do người dùng xác nhận.

Không dùng một threshold duy nhất làm chính sách tự động cho mọi loại khách hàng. Có thể có threshold riêng cho cá nhân, doanh nghiệp, khách hàng quốc tế, tên thương hiệu/chi nhánh và nguồn dữ liệu có chất lượng khác nhau.

## 11. Thiết kế ba vùng quyết định

Một quy trình vận hành có thể phân loại ứng viên thành ba vùng:

| Vùng | Điều kiện mẫu | Hành động |
|---|---|---|
| **Auto-match candidate** | Điểm trên ngưỡng cao, chỉ có một ứng viên nổi trội và định danh độc lập khớp | Tự liên kết khi chính sách cho phép, lưu bằng chứng và audit trail |
| **Manual review** | Điểm ở vùng trung gian, nhiều ứng viên gần nhau hoặc thiếu định danh phụ | Chuyển người có thẩm quyền xác minh |
| **No match / unmatched** | Không có ứng viên đạt ngưỡng thấp hoặc thông tin mâu thuẫn | Giữ hồ sơ độc lập, không hợp nhất |

Ví dụ có thể thử:

- Từ 0.92 trở lên: chỉ là vùng ứng viên tự động nếu đồng thời khớp mã số thuế hoặc một định danh mạnh khác.
- Từ 0.75 đến dưới 0.92: đưa rà soát.
- Dưới 0.75: chưa đề xuất ghép.

Các mốc trên chỉ minh họa cách thiết kế vùng. Phải hiệu chỉnh trên tập dữ liệu đã gán nhãn và phê duyệt trước khi vận hành. Nếu không có định danh phụ đáng tin cậy, không tự động hợp nhất hồ sơ pháp nhân chỉ dựa trên tên dù similarity cao.

### 11.1. Dùng khoảng cách giữa top candidate

Nếu hai ứng viên có điểm rất gần nhau, quyết định mơ hồ hơn trường hợp ứng viên đầu vượt xa ứng viên thứ hai.

Có thể tính:

`ScoreGap = Top1Similarity − Top2Similarity`

Một chính sách có thể yêu cầu:

- Top1 vượt threshold.
- ScoreGap lớn hơn mức tối thiểu đã kiểm thử.
- Mã số thuế hoặc ID phụ không mâu thuẫn.
- Không có cờ dữ liệu rủi ro.

ScoreGap cũng không phải xác suất; nó chỉ là một tín hiệu bổ sung để phát hiện trường hợp nhiều ứng viên cạnh tranh.

## 12. Tạo bảng kết quả rà soát và audit trail

Không ghi đè CustomerID vào bảng nguồn ngay sau fuzzy merge. Tạo bảng kết quả riêng với các trường:

| Trường | Ý nghĩa |
|---|---|
| LeadID | Hồ sơ nguồn |
| OriginalCustomerName | Tên gốc chưa thay đổi |
| CandidateCustomerID | Ứng viên master |
| CandidateCustomerName | Tên chuẩn của ứng viên |
| Similarity | Điểm tương đồng do Power Query trả về nếu được bật |
| CandidateRank | Thứ hạng ứng viên trong một LeadID |
| MatchDecision | AUTO_CANDIDATE, REVIEW, NO_MATCH, ACCEPTED hoặc REJECTED |
| Evidence | Mã số thuế/địa chỉ/điện thoại đã xác minh, lưu theo chính sách |
| Reviewer | Người quyết định |
| ReviewedAt | Thời điểm quyết định |
| RuleVersion | Phiên bản chuẩn hóa, threshold và transformation table |

Sau khi người có thẩm quyền duyệt:

1. Lưu quan hệ `LeadID → CustomerID` trong bảng crosswalk.
2. Giữ tên gốc và các ID nguồn để truy vết.
3. Không xóa các hồ sơ nguồn chỉ vì đã liên kết.
4. Có quy trình đảo quyết định nếu phát hiện ghép nhầm.
5. Lưu phiên bản rule để giải thích vì sao một cặp được đề xuất hoặc chấp nhận.

### 12.1. Vì sao cần crosswalk table?

Crosswalk giúp nối các mã từ CRM, kế toán, website và hệ thống bán hàng về một CustomerID chuẩn. Khi tên hoặc quy tắc ghép thay đổi, có thể cập nhật quan hệ ánh xạ mà không phải sửa lịch sử giao dịch gốc.

Một giao dịch cần tiếp tục giữ `SourceSystem`, `SourceCustomerID` và khóa giao dịch nguồn. CustomerID chuẩn là khóa liên kết bổ sung trong mô hình dữ liệu.

## 13. Các rủi ro thường gặp và cách giảm thiểu

| Rủi ro | Hậu quả | Kiểm soát |
|---|---|---|
| Threshold quá thấp | Ghép nhầm tên phổ biến | Tăng threshold, xem top candidates, kiểm tra định danh |
| Threshold quá cao | Bỏ sót biến thể tên | Bổ sung nhãn, xem recall và mở rộng vùng review |
| Xóa hậu tố pháp lý | Gộp nhầm công ty mẹ/chi nhánh hoặc pháp nhân khác | Giữ token có ý nghĩa, thử trên các cặp hard negative |
| Chỉ xem ứng viên đầu | Không thấy ứng viên cạnh tranh | Trả nhiều candidate và xem score gap |
| Dùng tên làm khóa chính | Khó xử lý đổi tên hoặc trùng tên | Dùng ID ổn định và crosswalk |
| Gán nhãn từ kết quả máy | Tạo vòng lặp tự xác nhận | Nhãn do người có thẩm quyền xác minh độc lập |
| Chỉ đo trên tập hiệu chỉnh | Metric lạc quan | Giữ holdout set và kiểm tra theo thời gian |
| Không lưu rule version | Không giải thích được lịch sử ghép | Lưu threshold, transformation table và ngày chạy |
| Tự động hợp nhất dữ liệu nhạy cảm | Sai hồ sơ, ảnh hưởng quyền lợi và riêng tư | Chỉ auto-link khi có định danh mạnh và phê duyệt |

## 14. Bài thực hành: hiệu chỉnh ghép gần đúng khách hàng

Một nhóm BI có bảng `CRMLeads` và `CustomerMaster` như ở mục 3. Nhóm đã chuẩn hóa tên bằng `fnNormalizeCustomerName` và có tập cặp kiểm thử sau:

| Pair | CRM name | Master name | Nhãn thật |
|---|---|---|---|
| P01 | Công ty An Phát | Công ty An Phát | Match |
| P02 | Nguyễn Thị Hông | Nguyễn Thị Hồng | Match |
| P03 | An Bình Tradding | An Bình Trading | Match |
| P04 | Công ty Minh Long | Công ty Minh Long | Match |
| P05 | An Phát | Công ty An Phát | No match |
| P06 | An Phát | An Phát Logistics | No match |
| P07 | Nguyễn Hồng | Nguyễn Thị Hồng | No match |
| P08 | Nguyễn Hồng | Nguyễn Hồng Phát | No match |

Khi chạy fuzzy merge, nhóm cần so sánh các threshold 0.60, 0.70, 0.80 và 0.90. Điểm similarity thực tế do Power Query trả về; không được tự gán score trong bảng nhãn.

**Yêu cầu:**

1. Giải thích vì sao phải giữ cột tên gốc và tạo `NameKey` riêng.
2. Tạo hàm M chuẩn hóa tên; chỉ bỏ khoảng trắng và dấu câu đã quy định.
3. Dùng `Table.FuzzyNestedJoin` với Left Outer, bật ignore case, trả tối đa ba ứng viên và similarity score.
4. Chạy các threshold thử nghiệm và ghi lại TP, FP, FN, TN trên tập có nhãn.
5. Tính precision, recall và F1 ở từng threshold.
6. Chọn vùng auto candidate, manual review và unmatched dựa trên chi phí ghép nhầm.
7. Đề xuất cách xử lý P05 và P06 để không gộp hai pháp nhân chỉ vì cùng chứa tên An Phát.
8. Thiết kế bảng crosswalk và audit trail sau khi người có thẩm quyền duyệt.

### Gợi ý tự đối chiếu

- P01–P04 là bốn cặp Match; P05–P08 là bốn cặp No match theo nhãn giả định.
- Nếu một threshold tạo dự đoán, đếm TP là cặp dự đoán Match và nhãn Match; FP là dự đoán Match nhưng nhãn No match; FN là dự đoán No match nhưng nhãn Match; TN là dự đoán No match và nhãn No match.
- Precision = TP/(TP+FP); Recall = TP/(TP+FN); F1 = 2×Precision×Recall/(Precision+Recall). Nếu mẫu số bằng 0, ghi metric là chưa xác định thay vì tự gán 0 hoặc 100%.
- Không có score chuẩn nào có thể suy ra chỉ từ tên trong đề; phải chạy Power Query trên phiên bản và dữ liệu đang dùng.
- P05/P06 cần rà soát; tên An Phát có thể thuộc nhiều pháp nhân. Xác minh mã số thuế, địa chỉ hoặc định danh độc lập trước khi chấp nhận.
- Crosswalk cần giữ LeadID, CustomerID, tên gốc, quyết định, bằng chứng, người duyệt, thời điểm và phiên bản quy tắc.

## 15. Checklist trước khi triển khai fuzzy matching

### Dữ liệu

- [ ] Đã thử exact match trên khóa ổn định trước fuzzy matching.
- [ ] ID nguồn duy nhất và mức hạt hai bảng đã được xác định.
- [ ] Tên gốc được giữ lại.
- [ ] Quy tắc chuẩn hóa có tài liệu và không xóa token pháp lý tùy tiện.
- [ ] Null và tên rỗng được xử lý riêng.

### Hiệu chỉnh

- [ ] Có cặp Match/No match do người có thẩm quyền gán nhãn.
- [ ] Có hard negative: tên gần giống nhưng là thực thể khác.
- [ ] Có tập holdout độc lập.
- [ ] Đã thử nhiều threshold và số ứng viên.
- [ ] Đã tính precision, recall và F1.
- [ ] Đã đánh giá score gap và định danh phụ.

### Phê duyệt và vận hành

- [ ] Không coi similarity là xác suất cùng khách hàng.
- [ ] Không tự động hợp nhất chỉ dựa vào tên nếu thiếu định danh mạnh.
- [ ] Có vùng manual review và người chịu trách nhiệm.
- [ ] Có crosswalk, audit trail và rule version.
- [ ] Có quy trình đảo quyết định và xử lý ghép nhầm.
- [ ] Metric được theo dõi định kỳ khi nguồn dữ liệu thay đổi.

## Ghi nhớ

**Fuzzy Merge là công cụ tìm ứng viên, còn quyết định hai hồ sơ có cùng khách hàng hay không phải dựa trên bằng chứng.** Chuẩn hóa tên trước, tạo tập cặp đã gán nhãn, thử threshold và đo precision/recall trên dữ liệu kiểm tra độc lập. Giữ nhiều ứng viên khi tên mơ hồ, xem similarity như điểm xếp hạng chứ không phải xác suất, và xác minh bằng mã số thuế hoặc định danh phù hợp. Lưu quyết định trong crosswalk cùng audit trail để kết quả ghép có thể giải thích, kiểm tra và sửa lại khi cần trong hệ thống BUSINESS_INTELLIGENCE.
