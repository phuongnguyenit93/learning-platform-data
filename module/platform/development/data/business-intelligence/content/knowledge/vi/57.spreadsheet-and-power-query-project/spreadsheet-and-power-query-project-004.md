# Ghép danh mục giá, liệt kê khóa trùng và xác nhận tổng sau khi ghép

Một bảng giao dịch thường cần được bổ sung thông tin từ danh mục giá để tính giá trị tham chiếu, phân tích sản phẩm hoặc chuẩn bị báo cáo. Công việc này tưởng đơn giản: lấy mã SKU ở bảng giao dịch, tìm giá tương ứng trong bảng danh mục rồi nhân với số lượng. Nhưng nếu danh mục có khóa trùng, giá cũ chưa được loại theo ngày hiệu lực, mã sản phẩm có khoảng trắng hoặc một SKU không có trong danh mục, kết quả có thể sai mà bảng tính vẫn trông hợp lệ.

Một phép ghép đúng phải trả lời được ba câu hỏi: khóa nào trùng và vì sao; mỗi dòng giao dịch có ghép được đúng một bản ghi giá hay không; và các tổng quan trọng có được bảo toàn sau khi ghép hay không. Bài học này xây dựng một dự án nhỏ từ dữ liệu thô tới bảng kết quả đã kiểm tra, sử dụng Excel và Power Query.

Bài học thuộc chương **Dự án bảng tính và Power Query** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung tập trung vào chuẩn hóa khóa, kiểm tra tính duy nhất của danh mục, xử lý phiên bản giá theo thời hạn hiệu lực, chọn kiểu join, lập danh sách không khớp, kiểm soát cardinality và đối soát số dòng, số lượng, giá trị sau khi ghép.

Sau khi hoàn thành, người học có thể:

1. Xác định grain và khóa ghép của bảng giao dịch và danh mục giá.
2. Chuẩn hóa mã SKU mà không làm mất số 0 ở đầu hoặc thay đổi ý nghĩa khóa.
3. Liệt kê khóa trùng và phân biệt bản ghi trùng nguyên vẹn với các phiên bản hợp lệ.
4. Chọn bản ghi giá đúng theo trạng thái và ngày hiệu lực.
5. Ghép bảng bằng XLOOKUP hoặc Power Query Merge.
6. Phát hiện khóa không khớp và khóa có nhiều hơn một bản ghi tương ứng.
7. Kiểm tra số dòng, khóa duy nhất, tổng số lượng và tổng giá trị trước/sau join.
8. Lưu quy tắc xử lý và tạo đầu ra có thể làm mới, truy vết và bàn giao.

## 1. Mục tiêu và phạm vi dự án

### 1.1. Bài toán nghiệp vụ

Nhóm BI nhận hai nguồn:

- Bảng dòng đơn hàng chứa SKU và số lượng bán.
- Danh mục giá chứa giá niêm yết theo SKU, trạng thái và thời hạn hiệu lực.

Yêu cầu là bổ sung giá niêm yết phù hợp vào từng dòng đơn hàng, tính giá trị tham chiếu và lập danh sách các dòng chưa tìm được giá. Báo cáo cần dùng để kiểm tra dữ liệu và hỗ trợ phân tích; giá niêm yết không mặc nhiên là doanh thu thực tế hoặc giá bán sau chiết khấu.

### 1.2. Đầu vào và đầu ra

| Thành phần | Mô tả |
|---|---|
| SalesLines | Bảng giao dịch, mỗi dòng là một dòng SKU trong đơn |
| PriceCatalogRaw | Danh mục giá thô, có thể chứa lịch sử và dòng nạp trùng |
| PriceCatalogClean | Danh mục giá đã lọc đúng thời hạn và duy nhất theo SKU tại ngày tham chiếu |
| DuplicateKeyList | Danh sách khóa xuất hiện nhiều lần và chi tiết liên quan |
| UnmatchedSales | Dòng giao dịch không tìm được giá hợp lệ |
| SalesJoined | Bảng giao dịch đã ghép giá |
| Reconciliation | Bảng đối soát số dòng, số lượng và giá trị |

### 1.3. Tiêu chí nghiệm thu

Dự án chỉ được xem là đạt khi:

- Khóa ghép đã được chuẩn hóa theo cùng một quy tắc.
- Các khóa trùng trong danh mục đã được liệt kê và phân loại.
- Bản ghi giá được chọn theo trạng thái và ngày hiệu lực đã thống nhất.
- Danh mục cuối có tối đa một bản ghi cho mỗi khóa ghép.
- Phép left join giữ nguyên số dòng và tổng số lượng của bảng giao dịch.
- Các dòng không khớp được liệt kê riêng, không âm thầm loại bỏ.
- Tổng giá trị sau ghép khớp phép tính kiểm soát độc lập trên các dòng có giá hợp lệ.
- Có thể làm mới lại quy trình mà không phải sửa thủ công từng dòng.

## 2. Hiểu grain và khóa trước khi ghép

### 2.1. Grain của bảng giao dịch

Trong dự án này, mỗi dòng SalesLines đại diện cho một SKU trong một đơn hàng. Khóa dòng giao dịch là LineID; SKU là khóa dùng để tìm danh mục giá.

Một bảng giao dịch có thể có nhiều dòng cùng SKU vì khách hàng mua cùng sản phẩm ở nhiều đơn hoặc nhiều dòng. Đây là điều bình thường.

Ví dụ:

| LineID | OrderDate | SKU | Quantity |
|---|---|---|---:|
| L001 | 2026-12-10 | SKU-A | 2 |
| L002 | 2026-12-10 | SKU-B | 3 |
| L003 | 2026-12-10 | SKU-C | 1 |
| L004 | 2026-12-11 | SKU-B | 2 |

SKU-B xuất hiện hai lần trong bảng giao dịch nhưng hai dòng có LineID khác nhau. Không được xóa các dòng này chỉ vì SKU giống nhau.

### 2.2. Grain của danh mục giá

Với danh mục giá hiện hành, grain kỳ vọng là một dòng cho mỗi SKU tại ngày tham chiếu. Nếu danh mục lưu lịch sử giá, grain có thể là một SKU cho mỗi khoảng thời gian hiệu lực.

Cần hỏi người sở hữu dữ liệu:

- Giá là giá hiện tại hay giá áp dụng tại ngày giao dịch?
- Một SKU có thể có nhiều đơn vị bán hoặc nhiều bảng giá không?
- Giá phụ thuộc khu vực, kênh bán hoặc loại khách hàng không?
- Trạng thái nào được phép dùng?
- Ngày bắt đầu và kết thúc hiệu lực có bao gồm cả hai đầu mút không?

Nếu giá phụ thuộc cả SKU và khu vực, khóa ghép có thể là SKU + Region. Nếu giá phụ thuộc SKU, currency và customer tier, chỉ ghép SKU là chưa đủ.

### 2.3. Khóa ghép phải phản ánh quy tắc nghiệp vụ

Khóa ghép là một hoặc nhiều trường xác định bản ghi tương ứng giữa hai bảng. Ví dụ:

| Nhu cầu | Khóa ghép có thể dùng |
|---|---|
| Giá hiện hành theo sản phẩm | SKU |
| Giá theo SKU và khu vực | SKU + Region |
| Giá theo SKU và kênh | SKU + Channel |
| Lịch sử giá theo thời gian | SKU + điều kiện ngày hiệu lực |
| Giá theo SKU, currency và tier | SKU + Currency + CustomerTier |

Không chọn khóa chỉ vì hai bảng có một cột trùng tên. Phải xác nhận grain và quy tắc xác định một bản ghi hợp lệ.

## 3. Dữ liệu mẫu của dự án

Các dữ liệu sau là giả định dùng để thực hành. Ngày tham chiếu của danh mục giá hiện hành là **2026-12-15**. Giá tính bằng VND, chưa gồm thuế và chiết khấu.

### 3.1. Bảng SalesLines

| LineID | OrderDate | SKU | Quantity |
|---|---|---|---:|
| L001 | 2026-12-10 | SKU-A | 2 |
| L002 | 2026-12-10 | SKU-B | 3 |
| L003 | 2026-12-10 | SKU-C | 1 |
| L004 | 2026-12-11 | SKU-B | 2 |
| L005 | 2026-12-11 | SKU-D | 4 |
| L006 | 2026-12-11 | SKU-E | 1 |
| L007 | 2026-12-12 | SKU-X | 2 |
| L008 | 2026-12-12 | SKU-A | 1 |

Control ban đầu:

- Số dòng: 8.
- Số LineID duy nhất: 8.
- Tổng Quantity: 16.
- SKU xuất hiện ở nhiều dòng: SKU-A và SKU-B.
- SKU chưa biết có trong danh mục hay không: SKU-X.

### 3.2. Bảng PriceCatalogRaw

| SKU | UnitPrice | EffectiveFrom | EffectiveTo | Status |
|---|---:|---|---|---|
| SKU-A | 100.000 | 2026-12-01 |  | Approved |
| SKU-B | 150.000 | 2026-12-01 |  | Approved |
| SKU-B | 150.000 | 2026-12-01 |  | Approved |
| SKU-C | 80.000 | 2026-12-01 |  | Approved |
| SKU-D | 50.000 | 2026-10-01 | 2026-11-30 | Expired |
| SKU-D | 55.000 | 2026-12-01 |  | Approved |
| SKU-E | 120.000 | 2026-12-01 |  | Approved |

Danh mục thô có hai tình huống cần phân biệt:

- SKU-B có hai dòng trùng toàn bộ thông tin nghiệp vụ. Đây là dòng bị nạp lặp.
- SKU-D có hai dòng giá khác nhau nhưng thời hạn hiệu lực không chồng lấn. Đây là lịch sử giá hợp lệ, không phải hai mức giá cùng có hiệu lực.

Nếu chỉ nhóm theo SKU trên dữ liệu thô, cả SKU-B và SKU-D đều xuất hiện như khóa trùng. Điều đó chưa đủ để kết luận phải xóa một dòng. Cần lọc đúng ngày tham chiếu trước, sau đó mới đánh giá tính duy nhất của danh mục hiện hành.

### 3.3. Kỳ vọng danh mục giá tại ngày 2026-12-15

Điều kiện chọn giá:

- Status = Approved.
- EffectiveFrom nhỏ hơn hoặc bằng 2026-12-15.
- EffectiveTo để trống hoặc lớn hơn hoặc bằng 2026-12-15.

Sau khi lọc thời hạn, SKU-D chỉ còn mức giá 55.000. SKU-B vẫn còn hai dòng giống hệt nhau; giữ một dòng sau khi xác nhận đó là bản ghi nạp trùng.

Danh mục sạch kỳ vọng:

| SKU | UnitPrice | EffectiveFrom | EffectiveTo | Status |
|---|---:|---|---|---|
| SKU-A | 100.000 | 2026-12-01 |  | Approved |
| SKU-B | 150.000 | 2026-12-01 |  | Approved |
| SKU-C | 80.000 | 2026-12-01 |  | Approved |
| SKU-D | 55.000 | 2026-12-01 |  | Approved |
| SKU-E | 120.000 | 2026-12-01 |  | Approved |

Danh mục sạch có 5 dòng và 5 SKU duy nhất. SKU-X không có trong danh mục giá.

## 4. Vì sao khóa trùng làm sai kết quả ghép?

### 4.1. Quan hệ many-to-one mong muốn

Trong dự án này:

- SalesLines có nhiều dòng giao dịch cho cùng một SKU.
- PriceCatalogClean có đúng một dòng giá cho mỗi SKU tại ngày tham chiếu.

Đây là quan hệ many-to-one từ SalesLines tới PriceCatalogClean. Mỗi dòng giao dịch phải tìm được không quá một bản ghi giá.

### 4.2. Điều gì xảy ra khi danh mục có khóa trùng?

Giả sử SKU-B xuất hiện hai lần trong danh mục giá. Hai dòng SalesLines của SKU-B sẽ mỗi dòng ghép với cả hai bản ghi giá.

Kết quả:

- L002 xuất hiện hai lần.
- L004 xuất hiện hai lần.
- Số dòng tăng thêm 2 chỉ vì SKU-B.
- Tổng Quantity bị cộng lặp 3 + 2 = 5 đơn vị.

Nếu SKU-D cũng được ghép với cả giá cũ và giá mới, L005 xuất hiện hai lần và Quantity bị cộng lặp thêm 4 đơn vị.

Với toàn bộ PriceCatalogRaw chưa lọc và chưa xử lý, kết quả join mẫu có 11 dòng thay vì 8 dòng. Tổng Quantity sau join thành 25 thay vì 16.

### 4.3. Tổng giá trị cũng bị thổi phồng

Nếu nhân Quantity với tất cả giá ghép được từ danh mục thô:

- SKU-A: 3 × 100.000 = 300.000.
- SKU-B: 5 × 150.000 × 2 dòng danh mục = 1.500.000.
- SKU-C: 1 × 80.000 = 80.000.
- SKU-D: 4 × (50.000 + 55.000) = 420.000.
- SKU-E: 1 × 120.000 = 120.000.

Tổng sau join sai = 2.420.000 VND. Con số này không phản ánh giá tham chiếu hợp lệ vì đã nhân bản SKU-B và dùng cả giá SKU-D đã hết hiệu lực.

### 4.4. Không chữa lỗi bằng cách xóa trùng tùy tiện

Xóa dòng trùng mà không hiểu nguồn có thể làm mất:

- Phiên bản giá hợp lệ.
- Giá theo vùng hoặc kênh.
- Bản ghi có trạng thái khác nhau.
- Lịch sử cần cho báo cáo quá khứ.
- Dòng cần điều tra do hai hệ thống gửi dữ liệu khác nhau.

Quy tắc là phân loại trước, xử lý sau. Chỉ xóa bản ghi khi đã xác định nó là bản sao dư thừa theo quy tắc nghiệp vụ.

## 5. Chuẩn hóa khóa trước khi kiểm tra trùng

### 5.1. Các vấn đề thường gặp

Hai khóa trông giống nhau có thể không khớp do:

- Khoảng trắng ở đầu hoặc cuối.
- Non-breaking space từ file web hoặc copy/paste.
- Ký tự điều khiển.
- Chữ hoa/chữ thường khác nhau.
- Kiểu dữ liệu khác nhau, một bên là số và một bên là text.
- Số 0 ở đầu bị Excel loại bỏ.
- Ký tự gạch nối hoặc ký tự Unicode tương tự nhưng khác mã.

Không tự động xóa mọi dấu cách hoặc ký tự trong mã SKU. Chỉ áp dụng quy tắc chuẩn hóa được chủ dữ liệu chấp thuận.

### 5.2. Giữ mã định danh dưới dạng text

SKU, mã đơn, mã khách hàng và mã địa điểm là định danh, không phải đại lượng để tính toán. Nếu mã là 00125, nhập dưới dạng số có thể biến thành 125 và làm mất số 0 đầu.

Khi import:

- Chọn kiểu Text cho cột khóa ngay từ đầu.
- Không chuyển mã sang số chỉ để tiện sắp xếp.
- Kiểm tra chiều dài và mẫu ký tự.
- Không tự thêm số 0 nếu chưa có quy tắc padding chính thức.

### 5.3. Quy tắc chuẩn hóa gợi ý

Một quy tắc phổ biến:

1. Chuyển giá trị sang text.
2. Thay non-breaking space bằng khoảng trắng thường.
3. Loại ký tự điều khiển.
4. Trim khoảng trắng đầu/cuối.
5. Chuyển về chữ hoa nếu khóa không phân biệt hoa/thường.
6. Đưa chuỗi rỗng thành null.
7. Giữ nguyên dấu gạch nối và ký tự có ý nghĩa.

Không xóa khoảng trắng ở giữa hoặc dấu gạch nối trừ khi hệ thống chủ quản xác nhận các ký tự đó không có ý nghĩa.

### 5.4. Công thức Excel tạo SKU_Key

Giả sử dữ liệu nằm trong Excel Table và cột gốc tên SKU:

~~~excel
=IF([@SKU]="","",UPPER(TRIM(CLEAN(SUBSTITUTE([@SKU],CHAR(160)," ")))))
~~~

Tạo cột SKU_Key trong cả SalesLines và PriceCatalogRaw. Đặt cùng một công thức hoặc quy tắc tương đương cho hai bảng.

Nếu dữ liệu gốc đã là số và số 0 đầu đã bị mất trước khi import, công thức không thể khôi phục chắc chắn mã ban đầu. Phải lấy lại dữ liệu từ nguồn hoặc dùng quy tắc định dạng chính thức.

### 5.5. Chuẩn hóa trong Power Query

~~~powerquery
= Table.AddColumn(
    PreviousStep,
    "SKU_Key",
    each
        if [SKU] = null then null
        else
            let
                RawText = Text.From([SKU]),
                ReplaceNbsp = Text.Replace(RawText, Character.FromNumber(160), " "),
                CleanText = Text.Clean(ReplaceNbsp),
                Normalized = Text.Upper(Text.Trim(CleanText))
            in
                if Normalized = "" then null else Normalized,
    type text
)
~~~

Đổi PreviousStep thành tên bước thực tế. Đảm bảo cột SKU đã được đọc dưới kiểu text trước khi chuẩn hóa.

## 6. Liệt kê khóa trùng trong Excel

### 6.1. Đếm số lần xuất hiện của khóa

Trong PriceCatalogRaw, thêm cột KeyCount:

~~~excel
=COUNTIF(PriceCatalogRaw[SKU_Key],[@SKU_Key])
~~~

Lọc KeyCount lớn hơn 1 để xem các dòng có khóa lặp.

Công thức này đếm khóa trong toàn bộ bảng đang xét. Nếu cần kiểm tra danh mục hiện hành, phải tạo bảng đã lọc theo Status và EffectiveFrom/EffectiveTo trước rồi mới đếm.

### 6.2. Tạo danh sách khóa trùng duy nhất

Với Excel hỗ trợ dynamic arrays:

~~~excel
=UNIQUE(FILTER(PriceCatalogRaw[SKU_Key],(PriceCatalogRaw[SKU_Key]<>"")*(COUNTIF(PriceCatalogRaw[SKU_Key],PriceCatalogRaw[SKU_Key])>1),""))
~~~

Công thức trả về danh sách khóa xuất hiện nhiều hơn một lần. Có thể dùng FILTER để lấy toàn bộ dòng chi tiết tương ứng:

~~~excel
=FILTER(PriceCatalogRaw,ISNUMBER(XMATCH(PriceCatalogRaw[SKU_Key],DuplicateKeys)),"Không có khóa trùng")
~~~

DuplicateKeys là vùng chứa danh sách khóa trùng. Nếu Excel không hỗ trợ FILTER hoặc UNIQUE, dùng cột KeyCount và AutoFilter.

### 6.3. Phân biệt trùng khóa và trùng nguyên dòng

Một khóa trùng không nhất thiết là bản ghi trùng nguyên vẹn.

Ví dụ:

| SKU_Key | UnitPrice | EffectiveFrom | Ý nghĩa |
|---|---:|---|---|
| SKU-B | 150.000 | 2026-12-01 | Dòng giá hiện hành |
| SKU-B | 150.000 | 2026-12-01 | Có thể là bản sao nạp lặp |
| SKU-D | 50.000 | 2026-10-01 | Phiên bản giá cũ |
| SKU-D | 55.000 | 2026-12-01 | Phiên bản giá mới |

SKU-B trùng cả khóa và các trường nghiệp vụ. SKU-D trùng SKU nhưng khác khoảng thời gian và giá.

### 6.4. Kiểm tra số dòng và khóa duy nhất

Các công thức kiểm soát hữu ích:

~~~excel
=ROWS(PriceCatalogRaw[SKU_Key])
~~~

~~~excel
=COUNTA(UNIQUE(FILTER(PriceCatalogRaw[SKU_Key],PriceCatalogRaw[SKU_Key]<>"")))
~~~

Chênh lệch giữa tổng số dòng có khóa và số khóa duy nhất là tín hiệu cần điều tra, nhưng không cho biết bản ghi nào có thể xóa.

## 7. Liệt kê khóa trùng bằng Power Query

### 7.1. Group By theo khóa

Trong Power Query:

1. Chọn bảng PriceCatalogRaw.
2. Chọn Home → Group By.
3. Group by SKU_Key.
4. Thêm phép đếm số dòng, đặt tên RowCount.
5. Giữ bảng chi tiết nếu cần xem các trường giá và thời hạn.
6. Lọc RowCount lớn hơn 1.

M code minh họa:

~~~powerquery
let
    Source = PriceCatalogWithKey,
    ValidKeys = Table.SelectRows(
        Source,
        each [SKU_Key] <> null and [SKU_Key] <> ""
    ),
    Grouped = Table.Group(
        ValidKeys,
        {"SKU_Key"},
        {
            {"RowCount", each Table.RowCount(_), Int64.Type},
            {"Details", each _, type table}
        }
    ),
    DuplicateKeys = Table.SelectRows(
        Grouped,
        each [RowCount] > 1
    )
in
    DuplicateKeys
~~~

PriceCatalogWithKey là bước đã tạo SKU_Key. Cột Details cho phép mở rộng để xem các dòng cấu thành nhóm trùng.

### 7.2. Phân tích trùng trước và sau khi lọc hiệu lực

Với bộ dữ liệu mẫu:

| Thời điểm kiểm tra | Khóa | Số dòng | Diễn giải |
|---|---|---:|---|
| Dữ liệu thô | SKU-B | 2 | Trùng nguyên dòng, cần xác nhận nạp lặp |
| Dữ liệu thô | SKU-D | 2 | Hai phiên bản giá khác thời hạn |
| Giá hợp lệ tại 2026-12-15 | SKU-B | 2 | Còn trùng nguyên dòng |
| Giá hợp lệ tại 2026-12-15 | SKU-D | 1 | Chỉ còn giá hiện hành |

Kết quả kiểm tra phải giữ được cả danh sách khóa và các dòng chi tiết. Đừng chỉ xuất một con số “có 2 khóa trùng” mà không lưu bằng chứng.

### 7.3. Tách truy vấn kiểm tra khỏi truy vấn đầu ra

Nên duy trì các query riêng:

- PriceCatalogRaw: nguồn thô.
- PriceDuplicateAudit: danh sách khóa trùng và chi tiết.
- PriceCatalogAsOf: các bản ghi hợp lệ tại ngày tham chiếu.
- PriceCatalogClean: danh mục cuối cùng sau xử lý.
- SalesUnmatched: các dòng không tìm được giá.
- SalesJoined: kết quả ghép.

Tách query giúp người dùng truy vết nguyên nhân và làm mới quy trình mà không ghi đè dữ liệu gốc.

## 8. Lọc giá đúng theo thời hạn hiệu lực

### 8.1. Vì sao cần ngày tham chiếu?

Một SKU có thể thay đổi giá theo thời gian. Nếu lấy giá hiện hành để tính cho đơn hàng quá khứ, kết quả sẽ sai.

Trong bộ dữ liệu mẫu, các dòng bán diễn ra từ 2026-12-10 tới 2026-12-12. Ngày tham chiếu 2026-12-15 cho thấy giá SKU-D 55.000 có hiệu lực; mức 50.000 đã hết hiệu lực từ 2026-11-30.

### 8.2. Điều kiện chọn bản ghi có hiệu lực

Một bản ghi giá hợp lệ tại ngày D nếu:

- Status là trạng thái được phê duyệt.
- EffectiveFrom ≤ D.
- EffectiveTo để trống hoặc EffectiveTo ≥ D.

Nếu khoảng hiệu lực dùng quy ước đầu mút loại trừ, điều kiện kết thúc phải đổi tương ứng. Cần thống nhất với chủ dữ liệu.

### 8.3. Lọc trong Power Query

~~~powerquery
let
    Source = PriceCatalogWithKey,
    AsOfDate = #date(2026, 12, 15),
    ApprovedRows = Table.SelectRows(
        Source,
        each
            [Status] = "Approved"
            and [EffectiveFrom] <= AsOfDate
            and (
                [EffectiveTo] = null
                or [EffectiveTo] >= AsOfDate
            )
    )
in
    ApprovedRows
~~~

Đảm bảo EffectiveFrom và EffectiveTo có kiểu Date. Nếu cột có DateTime hoặc timezone, phải chuẩn hóa trước khi so sánh.

### 8.4. Khi ghép lịch sử giao dịch

Nếu bảng giao dịch trải qua nhiều thời kỳ giá, không lọc toàn bộ danh mục theo một ngày hiện tại. Phải chọn giá theo từng OrderDate.

Logic ghép dạng SQL có thể mô tả:

~~~sql
SELECT
    s.LineID,
    s.OrderDate,
    s.SKU_Key,
    s.Quantity,
    p.UnitPrice
FROM SalesLines AS s
LEFT JOIN PriceCatalog AS p
    ON s.SKU_Key = p.SKU_Key
   AND s.OrderDate >= p.EffectiveFrom
   AND (
       p.EffectiveTo IS NULL
       OR s.OrderDate <= p.EffectiveTo
   )
   AND p.Status = 'Approved';
~~~

Sau khi ghép theo khoảng thời gian, vẫn phải kiểm tra mỗi LineID khớp tối đa một dòng giá. Nếu hai khoảng hiệu lực của cùng SKU chồng lấn, join vẫn nhân dòng.

### 8.5. Kiểm tra khoảng hiệu lực chồng lấn

Với từng SKU, sắp xếp EffectiveFrom tăng dần và so sánh EffectiveTo của dòng trước với EffectiveFrom của dòng sau. Nếu hai khoảng chồng lấn, cần chủ dữ liệu xử lý hoặc xác định thêm khóa như region/channel/currency.

Không tự chọn giá có ngày mới nhất nếu có nhiều dòng cùng hiệu lực nhưng khác giá, trừ khi quy tắc phê duyệt quy định rõ cách chọn.

## 9. Xử lý danh mục trùng có kiểm soát

### 9.1. Ba loại tình huống

| Loại | Dấu hiệu | Cách xử lý |
|---|---|---|
| Duplicate exact | Cùng khóa và cùng các trường nghiệp vụ | Xác minh nguồn nạp lặp, giữ một bản ghi |
| Versioned record | Cùng SKU nhưng thời hạn hiệu lực khác nhau | Giữ lịch sử, lọc đúng ngày giao dịch |
| Conflicting duplicate | Cùng khóa và cùng thời hạn nhưng giá/trạng thái khác | Dừng ghép, yêu cầu owner quyết định |

Có thể có loại thứ tư: cùng SKU nhưng khác Region, Channel, Currency hoặc CustomerTier. Đây có thể là nhiều bản ghi hợp lệ vì khóa ghép thực tế có nhiều thành phần.

### 9.2. Quy tắc cho duplicate exact

Nếu các trường nghiệp vụ giống nhau và nguồn xác nhận là do nạp lại:

- Lưu danh sách dòng trùng.
- Giữ một bản ghi trong bảng sử dụng.
- Ghi nhận số dòng đã loại.
- Giữ query gốc để truy vết.
- Không xóa bản ghi khỏi nguồn hệ thống chỉ từ báo cáo BI.

Nếu hai dòng chỉ giống giá nhưng khác ngày hiệu lực hoặc trạng thái, chúng không phải duplicate exact.

### 9.3. Quy tắc cho conflicting duplicate

Nếu cùng một SKU có hai giá khác nhau cùng hiệu lực:

- Không dùng XLOOKUP để lấy dòng đầu.
- Không dùng Remove Duplicates theo SKU một cách tùy tiện.
- Gắn trạng thái Conflict.
- Lưu chi tiết các bản ghi và nguồn.
- Yêu cầu Price Owner/Business Owner xác nhận giá hợp lệ.
- Chỉ đưa SKU vào PriceCatalogClean sau khi có quyết định.

### 9.4. Kiểm tra danh mục sạch có duy nhất

Sau xử lý, Group By SKU_Key lần nữa. Điều kiện đạt là mọi khóa có RowCount = 1.

Nếu còn khóa có RowCount lớn hơn 1, truy vấn cuối không được đưa vào trạng thái sẵn sàng ghép.

Một mẫu xử lý trong Power Query là loại bản sao theo các trường nghiệp vụ rồi kiểm tra lại số dòng theo khóa. Không đưa cột LoadTimestamp hoặc FileName vào danh sách trường so sánh nếu mục tiêu là nhận diện hai lần nạp cùng một bản ghi nghiệp vụ.

~~~powerquery
let
    Source = ApprovedRows,
    ValidKeys = Table.SelectRows(
        Source,
        each [SKU_Key] <> null and [SKU_Key] <> ""
    ),
    BusinessColumns = {
        "SKU_Key",
        "UnitPrice",
        "EffectiveFrom",
        "EffectiveTo",
        "Status"
    },
    ExactDuplicatesRemoved = Table.Distinct(
        ValidKeys,
        BusinessColumns
    ),
    CountsByKey = Table.Group(
        ExactDuplicatesRemoved,
        {"SKU_Key"},
        {{"RowCount", each Table.RowCount(_), Int64.Type}}
    ),
    ConflictingKeys = Table.SelectRows(
        CountsByKey,
        each [RowCount] > 1
    ),
    PriceCatalogClean =
        if Table.RowCount(ConflictingKeys) > 0 then
            error "Conflicting price rows remain for one or more SKUs"
        else
            ExactDuplicatesRemoved
in
    PriceCatalogClean
~~~

Đoạn mã chỉ loại các dòng giống nhau trên các trường nghiệp vụ đã chọn. Dòng thiếu SKU_Key phải được đưa vào query exception riêng để xử lý, không được âm thầm bỏ qua. Nếu cùng SKU còn nhiều giá khác nhau hoặc nhiều khoảng hiệu lực chồng lấn, query sẽ dừng để xử lý xung đột thay vì tự chọn một dòng.

## 10. Ghép bảng trong Power Query

### 10.1. Chọn loại join

Với yêu cầu bổ sung giá cho mọi dòng giao dịch, chọn Left Outer:

- Giữ toàn bộ dòng SalesLines.
- Lấy thông tin giá nếu có SKU khớp.
- Dòng không khớp vẫn được giữ và có giá null.

Các loại join khác:

| Join | Kết quả | Khi nào dùng |
|---|---|---|
| Left Outer | Tất cả dòng trái và phần khớp bên phải | Ghép giá vào giao dịch |
| Inner | Chỉ dòng có khóa khớp ở cả hai bảng | Tập con đã ghép thành công |
| Left Anti | Dòng trái không có khóa bên phải | Liệt kê giao dịch thiếu giá |
| Right Anti | Dòng phải không có khóa bên trái | Liệt kê giá không được sử dụng |
| Full Outer | Tất cả dòng hai bên, kể cả không khớp | Đối soát hai danh mục |
| Right Outer | Tất cả dòng phải và phần khớp bên trái | Ít dùng cho bài toán này |

### 10.2. Trình tự Merge

1. Mở query SalesLines.
2. Chọn Home → Merge Queries.
3. Chọn PriceCatalogClean làm bảng thứ hai.
4. Chọn SKU_Key ở cả hai bảng.
5. Chọn Left Outer.
6. Xác nhận thứ tự và kiểu dữ liệu của khóa giống nhau.
7. Mở rộng cột bảng lồng để lấy UnitPrice và trường cần thiết.
8. Đổi tên cột rõ ràng, ví dụ ListUnitPrice.
9. Tạo cột ExtendedListValue.
10. Kiểm tra số dòng và khóa sau khi mở rộng.

Nếu khóa gồm nhiều cột, chọn các cột theo cùng thứ tự ở hai bảng. Không ghép chỉ một cột khi quy tắc nghiệp vụ yêu cầu nhiều thành phần.

### 10.3. Đếm số kết quả khớp trước khi mở rộng

Power Query Merge tạo một cột chứa bảng lồng. Trước khi Expand, thêm cột đếm số dòng trong bảng lồng.

~~~powerquery
= Table.AddColumn(
    MergedQueries,
    "PriceMatchCount",
    each Table.RowCount([PriceRows]),
    Int64.Type
)
~~~

Tên PriceRows là tên cột bảng lồng trong ví dụ. Kết quả mong đợi:

- 0: không tìm được giá.
- 1: tìm được đúng một bản ghi.
- Lớn hơn 1: khóa danh mục còn trùng hoặc khóa ghép chưa đủ.

Không Expand khi có PriceMatchCount lớn hơn 1 nếu chưa xử lý nguyên nhân.

### 10.4. Kiểm tra cardinality trước Expand

M code có thể chặn truy vấn khi có nhiều hơn một bản ghi giá:

~~~powerquery
let
    Merged = Table.NestedJoin(
        SalesLines,
        {"SKU_Key"},
        PriceCatalogClean,
        {"SKU_Key"},
        "PriceRows",
        JoinKind.LeftOuter
    ),
    WithMatchCount = Table.AddColumn(
        Merged,
        "PriceMatchCount",
        each Table.RowCount([PriceRows]),
        Int64.Type
    ),
    HasMultipleMatches = List.AnyTrue(
        List.Transform(
            WithMatchCount[PriceMatchCount],
            each _ > 1
        )
    ),
    Validated =
        if HasMultipleMatches then
            error "Price catalog has more than one row for a sales key"
        else
            WithMatchCount
in
    Validated
~~~

Sau khi kiểm tra không có multiple match, mới Expand UnitPrice. Điều này biến yêu cầu many-to-one thành một điều kiện có thể kiểm chứng.

### 10.5. Tạo giá trị tham chiếu

Sau khi mở rộng UnitPrice:

~~~powerquery
= Table.AddColumn(
    ExpandedPrice,
    "ExtendedListValue",
    each
        if [UnitPrice] = null then null
        else [Quantity] * [UnitPrice],
    Currency.Type
)
~~~

Giá trị null được giữ cho dòng không có giá. Không đổi null thành 0 để làm cho tổng trông đầy đủ. Dòng thiếu giá phải nằm trong danh sách exception.

## 11. Liệt kê dòng không khớp và giá không được sử dụng

### 11.1. Left Anti để tìm giao dịch không có giá

Tạo query từ SalesLines và Merge với PriceCatalogClean bằng Left Anti. Kết quả là các dòng giao dịch không có khóa giá tương ứng.

M code:

~~~powerquery
let
    UnmatchedSales = Table.NestedJoin(
        SalesLines,
        {"SKU_Key"},
        PriceCatalogClean,
        {"SKU_Key"},
        "PriceRows",
        JoinKind.LeftAnti
    )
in
    UnmatchedSales
~~~

Với dữ liệu mẫu, L007 có SKU-X và không tìm thấy giá. Đây là lỗi tham chiếu cần điều tra: SKU mới, SKU sai mã, sản phẩm ngừng bán hay danh mục giá chưa cập nhật.

### 11.2. Right Anti để tìm giá không được sử dụng

Có thể dùng Right Anti hoặc đổi thứ tự bảng để liệt kê các SKU trong danh mục không xuất hiện trong giao dịch.

Danh sách này hữu ích để:

- Tìm giá cho sản phẩm chưa phát sinh giao dịch.
- Phát hiện SKU đã ngừng bán nhưng còn trong danh mục.
- Kiểm tra danh mục thừa hoặc chưa được sử dụng.
- Đánh giá mức độ phủ của nguồn dữ liệu.

Không phải mọi giá không được sử dụng đều là lỗi. Cần phân biệt danh mục chuẩn với tập SKU thực sự bán trong kỳ.

### 11.3. Phân loại nguyên nhân không khớp

Một exception list nên có:

- LineID.
- SKU gốc và SKU_Key.
- OrderDate.
- Quantity.
- Trạng thái tìm kiếm.
- Nguyên nhân dự kiến.
- Owner xử lý.
- Ngày phát hiện.
- Due date.
- Resolution/status.

Không tự tạo giá thay thế hoặc dùng giá của SKU gần giống nếu chưa có phê duyệt.

## 12. Ghép bằng Excel khi không dùng Power Query

### 12.1. Kiểm tra danh mục trước XLOOKUP

XLOOKUP thường trả về kết quả khớp đầu tiên. Nó không tự cảnh báo rằng SKU có hai mức giá. Vì vậy, phải kiểm tra duplicate trước khi tra cứu.

Trong bảng giá đã làm sạch:

~~~excel
=COUNTIF(PriceCatalogClean[SKU_Key],[@SKU_Key])
~~~

Mọi SKU trong danh mục sạch phải có số lần xuất hiện bằng 1.

### 12.2. Tra giá bằng XLOOKUP

~~~excel
=XLOOKUP([@SKU_Key],PriceCatalogClean[SKU_Key],PriceCatalogClean[UnitPrice],"",0)
~~~

Tham số cuối 0 yêu cầu khớp chính xác. Nếu không tìm thấy, trả chuỗi rỗng. Có thể dùng NA() để làm lỗi dễ phát hiện, nhưng cần xử lý có chủ đích trong bảng exception.

### 12.3. Tạo MatchCount riêng

~~~excel
=COUNTIF(PriceCatalogClean[SKU_Key],[@SKU_Key])
~~~

Diễn giải:

- 0: không khớp.
- 1: khớp duy nhất.
- Trên 1: danh mục sạch chưa đạt điều kiện.

Không chỉ dựa vào cột giá trống vì giá 0 hoặc giá bị lỗi có thể cần phân biệt với không tìm thấy khóa.

### 12.4. Tính giá trị tham chiếu

~~~excel
=IF([@PriceMatchCount]=1,[@Quantity]*[@ListUnitPrice],"")
~~~

Giữ trống khi không có đúng một giá. Sau đó lọc MatchCount khác 1 để xử lý.

### 12.5. Khác biệt theo phiên bản Excel

XLOOKUP, FILTER và UNIQUE có trong các phiên bản Excel hỗ trợ dynamic arrays. Với phiên bản cũ hơn, có thể dùng INDEX/MATCH, COUNTIF và AutoFilter; hoặc dùng Power Query nếu có sẵn.

Dấu phân cách tham số trong công thức có thể là dấu phẩy hoặc chấm phẩy tùy thiết lập vùng. Tên hàm có thể được bản địa hóa theo ngôn ngữ Excel.

## 13. Xác nhận tổng trước và sau khi ghép

### 13.1. Vì sao cần control totals?

Một bảng sau ghép có thể trông hợp lý nhưng vẫn bị nhân dòng hoặc mất giao dịch. Cần xác nhận các đại lượng bất biến và các đại lượng được phép thay đổi.

Với Left Outer many-to-one:

- Số dòng SalesLines phải giữ nguyên.
- Số LineID duy nhất phải giữ nguyên.
- Tổng Quantity phải giữ nguyên.
- Số dòng có giá và không có giá phải giải thích được.
- Tổng ExtendedListValue chỉ tính trên dòng có giá hợp lệ.
- Mọi bản ghi giá ghép được phải có đúng một kết quả.

### 13.2. Control totals ban đầu

Với SalesLines mẫu:

| Control | Trước ghép |
|---|---:|
| Row count | 8 |
| Distinct LineID | 8 |
| Total Quantity | 16 |
| SKU-B quantity | 5 |
| SKU-D quantity | 4 |
| SKU-X quantity | 2 |

### 13.3. Kết quả sau khi lọc và làm sạch giá

Giá hợp lệ tại 2026-12-15:

| SKU | UnitPrice | Tổng Quantity giao dịch | ExtendedListValue |
|---|---:|---:|---:|
| SKU-A | 100.000 | 3 | 300.000 |
| SKU-B | 150.000 | 5 | 750.000 |
| SKU-C | 80.000 | 1 | 80.000 |
| SKU-D | 55.000 | 4 | 220.000 |
| SKU-E | 120.000 | 1 | 120.000 |
| SKU-X | Chưa có giá | 2 | Null |

Tổng giá trị tham chiếu trên các dòng ghép được:

300.000 + 750.000 + 80.000 + 220.000 + 120.000 = **1.470.000 VND**.

SKU-X vẫn có Quantity 2 nhưng không có giá, nên không được tự tính thành 0 đồng. Tổng 1.470.000 chỉ là giá trị tham chiếu của 7 dòng có giá hợp lệ.

### 13.4. Đối soát tổng thể

| Control | Trước ghép | Sau ghép đã làm sạch | Kết quả |
|---|---:|---:|---|
| Row count | 8 | 8 | Khớp |
| Distinct LineID | 8 | 8 | Khớp |
| Total Quantity | 16 | 16 | Khớp |
| Matched lines | — | 7 | 7/8 |
| Unmatched lines | — | 1 | SKU-X |
| Matched quantity | — | 14 | 14/16 |
| Unmatched quantity | — | 2 | SKU-X |
| ExtendedListValue | — | 1.470.000 | Chỉ gồm dòng có giá |

Line match rate = 7 / 8 × 100% = 87,5%.

Quantity coverage = 14 / 16 × 100% = 87,5%.

Hai tỷ lệ này cho biết phạm vi giao dịch được ghép giá, không phải tỷ lệ chính xác của giá hay doanh thu.

### 13.5. So sánh kết quả ghép sai

| Cách ghép | Số dòng | Tổng Quantity | Tổng giá trị tham chiếu |
|---|---:|---:|---:|
| Ghép trực tiếp danh mục thô | 11 | 25 | 2.420.000 |
| Lọc hiệu lực nhưng chưa xử lý SKU-B trùng | 10 | 21 | 2.220.000 |
| Lọc hiệu lực và loại bản sao SKU-B đã xác nhận | 8 | 16 | 1.470.000 |

Kết quả đầu tiên bị nhân do SKU-B có hai dòng trùng và SKU-D có hai phiên bản giá. Kết quả thứ hai vẫn bị nhân SKU-B. Chỉ kết quả cuối đáp ứng quan hệ many-to-one tại ngày tham chiếu.

### 13.6. Không chỉ so tổng tiền

Một tổng tiền có thể tình cờ khớp dù có hai lỗi bù trừ nhau. Hãy kiểm tra đồng thời:

- Row count.
- Distinct LineID.
- Quantity theo SKU.
- Số dòng match 0/1/nhiều.
- Tổng giá trị theo SKU.
- Tổng giá trị theo ngày.
- Danh sách ngoại lệ.

Đối soát càng chi tiết càng dễ xác định nơi phát sinh chênh lệch.

## 14. Công thức và query đối soát trong Excel

### 14.1. Số dòng và khóa duy nhất

~~~excel
=ROWS(SalesLines[LineID])
~~~

~~~excel
=COUNTA(UNIQUE(SalesLines[LineID]))
~~~

Hai kết quả phải bằng nhau nếu LineID được quy định là duy nhất.

### 14.2. Tổng số lượng trước và sau

~~~excel
=SUM(SalesLines[Quantity])
~~~

~~~excel
=SUM(SalesJoined[Quantity])
~~~

Với left join many-to-one đã kiểm soát, hai tổng phải bằng nhau.

### 14.3. Đếm dòng match và unmatched

~~~excel
=COUNTIF(SalesJoined[PriceMatchCount],1)
~~~

~~~excel
=COUNTIF(SalesJoined[PriceMatchCount],0)
~~~

~~~excel
=COUNTIF(SalesJoined[PriceMatchCount],">1")
~~~

Kỳ vọng lần lượt là 7, 1 và 0. Nếu dòng có nhiều match lớn hơn 0, không nghiệm thu.

### 14.4. Tổng giá trị có giá hợp lệ

~~~excel
=SUM(SalesJoined[ExtendedListValue])
~~~

Kỳ vọng 1.470.000 VND. SUM bỏ qua ô trống; cần báo cáo riêng số dòng và số lượng chưa có giá để tránh người đọc hiểu nhầm rằng tổng đã bao phủ toàn bộ giao dịch.

### 14.5. Đối soát theo SKU

Dùng PivotTable hoặc SUMIFS để so sánh Quantity theo SKU giữa SalesLines và SalesJoined. Nếu tổng Quantity theo SKU thay đổi sau left join, có khả năng bị fan-out hoặc mất dòng.

## 15. Kiểm tra chất lượng trước khi bàn giao

### 15.1. Kiểm tra khóa

- Không null hoặc blank trong khóa bắt buộc.
- Kiểu dữ liệu đồng nhất.
- Quy tắc chuẩn hóa giống nhau ở hai bảng.
- Không mất số 0 đầu.
- Không có ký tự không nhìn thấy.
- Khóa ghép phản ánh đúng grain nghiệp vụ.

### 15.2. Kiểm tra danh mục

- Status hợp lệ.
- EffectiveFrom/EffectiveTo có kiểu ngày.
- Khoảng hiệu lực không chồng lấn khi quy tắc yêu cầu một giá tại một thời điểm.
- Duplicate exact đã được xác nhận.
- Conflicting duplicate được chuyển owner xử lý.
- Danh mục cuối duy nhất theo khóa ghép.

### 15.3. Kiểm tra sau ghép

- Left join giữ nguyên mọi dòng giao dịch.
- LineID không bị nhân bản.
- PriceMatchCount chỉ có 0 hoặc 1.
- Unmatched được liệt kê.
- UnitPrice có kiểu số/currency đúng.
- ExtendedListValue tính đúng.
- Tổng Quantity trước/sau khớp.
- Tổng giá trị theo SKU được đối soát.
- Dữ liệu thiếu không bị thay bằng 0 ngoài chủ đích.

### 15.4. Kiểm tra làm mới

Khi nguồn được cập nhật:

1. Refresh cả hai nguồn.
2. Chạy lại duplicate audit.
3. Kiểm tra số dòng giá hợp lệ.
4. Chạy merge và kiểm tra cardinality.
5. Làm mới unmatched list.
6. So sánh control totals với lần chạy trước.
7. Ghi nhận thay đổi bất thường và owner xác nhận.

Không giả định quy trình đã đúng mãi mãi chỉ vì lần đầu tiên cho kết quả đúng.

## 16. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| XLOOKUP trả về một giá nhưng danh mục có nhiều dòng | XLOOKUP lấy kết quả khớp đầu tiên | Kiểm tra COUNTIF và duplicate audit trước tra cứu |
| Số dòng sau Merge tăng | Danh mục có khóa trùng hoặc khóa ghép thiếu | Kiểm tra match count trước Expand |
| Tổng Quantity tăng sau ghép | Dòng giao dịch bị nhân bản | Đối chiếu cardinality và group theo LineID |
| Không tìm thấy SKU nhìn giống nhau | Khoảng trắng, kiểu dữ liệu hoặc ký tự ẩn | Chuẩn hóa khóa có kiểm soát |
| SKU 00125 thành 125 | Mã bị import thành số | Đọc khóa dạng text từ nguồn |
| Giá lịch sử bị dùng cho giao dịch mới | Chưa lọc thời hạn hiệu lực | Áp dụng as-of date hoặc temporal join |
| Giá hiện tại dùng cho đơn hàng cũ | Dùng một ngày tham chiếu cho cả lịch sử | Ghép theo OrderDate |
| Xóa nhầm phiên bản giá | Remove Duplicates theo SKU tùy tiện | Phân biệt exact duplicate và versioned record |
| Dòng không khớp biến thành 0 | Thay null bằng 0 khi chưa xử lý | Giữ null và tạo exception list |
| Tổng giá trị khớp nhưng một SKU sai | Chỉ kiểm tra tổng toàn cục | Đối soát theo SKU, ngày và LineID |
| Refresh lần sau cho kết quả khác | Nguồn thay đổi hoặc quy tắc chọn giá không cố định | Version hóa quy tắc và ghi nhận as-of date |
| Giá trị bị sai đơn vị/currency | Không chuẩn hóa UOM hoặc currency | Xác nhận đơn vị và quy tắc quy đổi |

## 17. Hồ sơ bàn giao dự án

Một gói bàn giao nên gồm:

| Tài sản | Nội dung |
|---|---|
| Source SalesLines | Nguồn giao dịch gốc và mô tả grain |
| Source PriceCatalogRaw | Nguồn danh mục giá gốc |
| PriceDuplicateAudit | Khóa trùng, số lần xuất hiện và chi tiết |
| PriceCatalogClean | Danh mục đã lọc thời hạn và duy nhất |
| SalesJoined | Bảng giao dịch đã ghép giá |
| SalesUnmatched | Dòng không tìm được giá |
| Reconciliation | Control totals trước/sau và theo SKU |
| Data dictionary | Định nghĩa cột, khóa và đơn vị |
| Business rules | Ngày tham chiếu, status, hiệu lực và cách xử lý trùng |
| Refresh instructions | Cách làm mới và xử lý lỗi |
| Owner | Người chịu trách nhiệm từng nguồn và ngoại lệ |

Ghi rõ giá trong kết quả là giá niêm yết tham chiếu, không phải giá thực thu hoặc doanh thu kế toán nếu chưa áp dụng các quy tắc chiết khấu, thuế, hoàn trả và ghi nhận.

## 18. Checklist nghiệm thu

### 18.1. Trước khi ghép

- [ ] Đã xác định grain của SalesLines và PriceCatalog.
- [ ] Đã xác định khóa ghép và các thành phần bắt buộc.
- [ ] SKU được import dưới dạng text.
- [ ] Đã chuẩn hóa khóa theo cùng một quy tắc.
- [ ] Đã xác định ngày tham chiếu hoặc dùng OrderDate.
- [ ] Đã lọc trạng thái và thời hạn giá hợp lệ.
- [ ] Đã tạo danh sách khóa trùng và lưu chi tiết.
- [ ] Duplicate exact, versioned và conflicting được phân loại.

### 18.2. Trong khi ghép

- [ ] Dùng đúng JoinKind.
- [ ] Danh mục cuối duy nhất theo khóa ghép.
- [ ] Đếm PriceMatchCount trước Expand.
- [ ] Không có khóa với nhiều hơn một giá.
- [ ] Dòng không khớp được giữ lại và phân loại.
- [ ] Cột giá và số lượng có kiểu dữ liệu đúng.
- [ ] Giá trị mở rộng được tính đúng.

### 18.3. Sau khi ghép

- [ ] Row count trước/sau bằng nhau.
- [ ] Distinct LineID trước/sau bằng nhau.
- [ ] Total Quantity trước/sau bằng nhau.
- [ ] Match và unmatched count được giải thích.
- [ ] Tổng giá trị khớp với phép tính độc lập.
- [ ] Đã đối soát theo SKU.
- [ ] Null không bị thay bằng 0 ngoài chủ đích.
- [ ] Refresh có thể chạy lại và có hướng dẫn.
- [ ] Owner đã xác nhận các ngoại lệ còn mở.

## 19. Bài tập thực hành

Một nhóm BI nhận bảng giao dịch và danh mục giá từ hai hệ thống. Hãy sử dụng bộ dữ liệu ở mục 3 cho các bài sau. Các bài tập cùng dùng ngày tham chiếu 2026-12-15 trừ khi đề bài nói khác.

### Bài 1 — Xác định grain và khóa

Nêu grain của SalesLines và PriceCatalogRaw. Vì sao SKU có thể lặp trong SalesLines nhưng phải duy nhất trong PriceCatalogClean tại ngày tham chiếu?

### Bài 2 — Liệt kê khóa trùng

Từ PriceCatalogRaw, liệt kê khóa có hơn một dòng. Phân loại SKU-B và SKU-D; giải thích vì sao không thể xóa cả hai theo cùng một quy tắc.

### Bài 3 — Chuẩn hóa khóa

Nêu cách xử lý các giá trị SKU sau trước khi ghép: “ sku-a ”, “SKU-A” có non-breaking space ở cuối, và mã “00125”. Chỉ ra điều gì không thể khôi phục nếu mã 00125 đã bị chuyển thành số 125 khi import.

### Bài 4 — Lọc danh mục giá hợp lệ

Áp dụng Status = Approved, EffectiveFrom ≤ 2026-12-15 và EffectiveTo trống hoặc ≥ 2026-12-15. Sau đó xử lý duplicate exact. Liệt kê danh mục sạch.

### Bài 5 — Chọn join và kiểm tra cardinality

Chọn loại join để giữ mọi dòng giao dịch. Nêu cách kiểm tra số bản ghi giá ghép được trước khi Expand và cách xử lý nếu một dòng có hai kết quả.

### Bài 6 — Tính control totals

Tính số dòng, số LineID duy nhất và tổng Quantity trước ghép. Sau ghép đúng, các giá trị này phải là bao nhiêu? Tính số dòng matched, unmatched và Quantity chưa có giá.

### Bài 7 — Xác nhận tổng giá trị

Tính ExtendedListValue theo SKU và tổng giá trị tham chiếu của các dòng có giá hợp lệ. Giải thích vì sao không được tự đổi giá null của SKU-X thành 0 rồi kết luận dữ liệu đầy đủ.

### Bài 8 — Phát hiện join sai

Nếu ghép trực tiếp PriceCatalogRaw mà không lọc hiệu lực và không xử lý trùng, dự kiến số dòng, tổng Quantity và tổng giá trị tham chiếu là bao nhiêu? Giải thích nguyên nhân chênh lệch.

## 20. Gợi ý tự đối chiếu

### Bài 1

- SalesLines có grain là một dòng SKU trong một đơn hàng; LineID định danh dòng giao dịch.
- PriceCatalogRaw lưu lịch sử giá nên SKU có thể lặp theo phiên bản và thời hạn.
- PriceCatalogClean tại ngày tham chiếu cần một dòng cho mỗi SKU để phép ghép theo SKU là many-to-one.
- SKU lặp trong SalesLines là hợp lệ; xóa các dòng đó sẽ làm mất giao dịch.

### Bài 2

Trên dữ liệu thô:

- SKU-B có 2 dòng giống nhau về các trường nghiệp vụ: duplicate exact, cần xác nhận là bản sao nạp lặp.
- SKU-D có 2 dòng với EffectiveFrom/EffectiveTo và UnitPrice khác nhau: hai phiên bản lịch sử, không xóa lịch sử.

Sau khi lọc ngày 2026-12-15, SKU-D chỉ còn dòng giá 55.000; SKU-B vẫn có hai dòng giống nhau và chỉ giữ một sau khi xác nhận.

### Bài 3

- Trim khoảng trắng đầu/cuối, thay non-breaking space, clean ký tự điều khiển và uppercase theo quy tắc chung.
- “ sku-a ” và “SKU-A” trở thành SKU-A nếu khóa không phân biệt hoa/thường.
- Non-breaking space cuối chuỗi được chuẩn hóa thành khoảng trắng thường rồi trim.
- 00125 phải được đọc dạng text. Nếu đã bị chuyển thành 125 và không có quy tắc độ dài/padding chính thức, không thể xác định chắc chắn mã gốc chỉ từ giá trị 125.

### Bài 4

Danh mục sạch:

| SKU | UnitPrice |
|---|---:|
| SKU-A | 100.000 |
| SKU-B | 150.000 |
| SKU-C | 80.000 |
| SKU-D | 55.000 |
| SKU-E | 120.000 |

Có 5 dòng và 5 khóa duy nhất.

### Bài 5

Dùng Left Outer vì cần giữ mọi dòng SalesLines. Trước Expand, đếm số dòng trong bảng lồng:

- 0: unmatched.
- 1: match hợp lệ.
- Trên 1: danh mục trùng hoặc khóa ghép thiếu.

Nếu có hai kết quả, không tự chọn dòng đầu. Kiểm tra thời hạn, trạng thái, vùng/kênh/currency và yêu cầu owner xử lý xung đột.

### Bài 6

Trước ghép:

- Row count = 8.
- Distinct LineID = 8.
- Total Quantity = 16.

Sau left join many-to-one đúng:

- Row count = 8.
- Distinct LineID = 8.
- Total Quantity = 16.
- Matched lines = 7.
- Unmatched lines = 1.
- Matched quantity = 14.
- Unmatched quantity = 2.

Dòng unmatched là L007 với SKU-X.

### Bài 7

- SKU-A: 3 × 100.000 = 300.000.
- SKU-B: 5 × 150.000 = 750.000.
- SKU-C: 1 × 80.000 = 80.000.
- SKU-D: 4 × 55.000 = 220.000.
- SKU-E: 1 × 120.000 = 120.000.
- SKU-X: không có giá, ExtendedListValue là null.

Tổng giá trị tham chiếu của các dòng có giá = 1.470.000 VND.

Giá null nghĩa là chưa tìm được giá hợp lệ. Đổi thành 0 sẽ trộn lẫn “không có giá” với “giá bằng 0”, làm mất tín hiệu cần xử lý. Phải báo riêng dòng và số lượng chưa có giá.

### Bài 8

Ghép trực tiếp danh mục thô:

- SKU-B có hai dòng giá nên L002 và L004 bị nhân đôi, thêm 5 đơn vị.
- SKU-D có giá cũ và giá mới nên L005 bị nhân đôi, thêm 4 đơn vị.
- Tổng số dòng = 8 + 2 + 1 = 11.
- Tổng Quantity = 16 + 5 + 4 = 25.
- Giá trị SKU-A = 300.000.
- Giá trị SKU-B = 1.500.000 do hai dòng giá.
- Giá trị SKU-C = 80.000.
- Giá trị SKU-D = 420.000 do cộng cả giá cũ và mới.
- Giá trị SKU-E = 120.000.
- Tổng sai = 2.420.000 VND.

Kết quả này sai vì vi phạm cardinality many-to-one và không chọn đúng phiên bản giá. Sau khi lọc hiệu lực và loại duplicate exact đã xác nhận, kết quả đúng có 8 dòng, 16 đơn vị và 1.470.000 VND giá trị tham chiếu trên 7 dòng có giá.

**Ghi nhớ:** Trước khi ghép, phải hiểu grain, khóa và thời hạn hiệu lực. Liệt kê khóa trùng không đồng nghĩa xóa mọi dòng lặp; cần phân biệt bản sao, lịch sử và xung đột. Sau khi ghép, kiểm tra cardinality, số dòng, khóa duy nhất, tổng số lượng, dòng không khớp và tổng giá trị theo từng nhóm. Một phép ghép chỉ đáng tin khi kết quả có thể giải thích, đối soát và làm mới lại theo cùng quy tắc.

