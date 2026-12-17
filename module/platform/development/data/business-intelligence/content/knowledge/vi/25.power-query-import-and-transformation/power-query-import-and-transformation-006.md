# Chuẩn hóa tiêu đề, khoảng trắng, mã danh mục và cột có nhiều thành phần

Dữ liệu từ POS, CRM, cửa hàng và các tệp Excel thường có cùng ý nghĩa nhưng cách ghi khác nhau: tiêu đề có khoảng trắng thừa, tên cột không thống nhất, mã chi nhánh viết hoa/thường lẫn lộn, tên nhóm hàng có dấu và không dấu, hoặc nhiều thuộc tính bị ghép vào một cột. Nếu đưa dữ liệu thô thẳng vào mô hình BI, các phép nhóm, nối bảng và đối soát có thể tạo ra nhiều nhóm giả, giá trị null hoặc số liệu bị bỏ sót.

**Power Query** giúp xây dựng quy trình nhập và chuẩn hóa có thể làm mới lặp lại. Bài học này tập trung vào bốn việc: chuẩn hóa tiêu đề cột, làm sạch khoảng trắng/ký tự điều khiển, chuẩn hóa mã danh mục bằng quy tắc có kiểm soát và tách cột chứa nhiều thành phần thành các trường có ý nghĩa.

Bài học thuộc chương **Nhập và biến đổi với Power Query** của mô-đun **BUSINESS_INTELLIGENCE**. Sau khi hoàn thành, người học có thể:

1. Phân biệt làm sạch tên cột với làm sạch giá trị trong cột.
2. Chuẩn hóa tên trường theo một quy ước ổn định và phát hiện tiêu đề trùng.
3. Loại khoảng trắng đầu/cuối, ký tự điều khiển và khoảng trắng không ngắt dòng.
4. Chuẩn hóa mã chi nhánh, trạng thái và nhóm hàng bằng quy tắc/mapping table.
5. Tách cột ghép như mã chi nhánh với tên chi nhánh hoặc nhóm hàng với phân nhóm.
6. Chuyển kiểu ngày và tiền theo locale đúng, đồng thời giữ lại các dòng ngoại lệ để kiểm tra.
7. Đối soát số dòng và tổng tiền trước khi nạp dữ liệu vào mô hình BI.

## 1. Vì sao phải chuẩn hóa trước khi phân tích?

Giả sử cùng một chi nhánh được ghi thành:

- CN01
- cn01
- CN01␠
- CN 01 (có khoảng trắng không ngắt dòng)
- CN01 | Quận 1

Với người đọc, các giá trị có vẻ tương đương. Với Power Query, đây có thể là các chuỗi khác nhau. Khi nhóm theo StoreID, hệ thống có thể tạo nhiều dòng chi nhánh; khi nối với bảng danh mục Store, một số dòng không khớp khóa.

Tương tự, các giá trị nhóm hàng sau có thể bị xem là khác nhau:

- Thời trang
- THỜI TRANG
- Thoi trang
- Thời trang␠
- Thời trang > Nam

Cần xác định đâu là lỗi định dạng, đâu là một thuộc tính khác. Ví dụ **Thời trang** là Category còn **Nam** là Subcategory; không nên xóa phần sau dấu phân cách và làm mất thông tin phân nhóm.

### 1.1. Bốn lớp chuẩn hóa

| Lớp | Ví dụ lỗi | Cách xử lý |
|---|---|---|
| **Tên cột** | " Ngày bán ", "ngày bán", "Ngày bán" | Clean/Trim tiêu đề, sau đó rename theo schema |
| **Văn bản** | " CN01 ", "cn01", ký tự ẩn | Trim, Clean, chuẩn hóa hoa/thường |
| **Mã danh mục** | "Thoi trang" và "Thời trang" | Mapping về mã/tên chuẩn bằng bảng tham chiếu |
| **Cột nhiều thành phần** | "CN01 \| Quận 1" | Tách thành StoreID và StoreName |

Không áp dụng một thao tác chung cho cả bốn lớp. Trim không giải quyết tên danh mục không dấu; uppercase không tách được hai thuộc tính ghép trong một cột; split không tự xác định mã nào hợp lệ.

### 1.2. Giữ dữ liệu gốc để truy vết

Một quy trình tốt nên có các lớp:

~~~text
Raw source
   |
   v
Staging query
   |  Giữ dữ liệu nguồn, ghi nhận schema ban đầu
   v
Clean headers and values
   |  Trim, Clean, chuẩn hóa mã
   v
Split and map attributes
   |  StoreID, StoreName, Category, Subcategory
   v
Type and quality checks
   |  Date, Number, missing key, unmapped category
   v
Curated table
      Dùng cho mô hình dữ liệu và báo cáo BI
~~~

Không ghi đè tệp nguồn. Trong Power Query, giữ query nguồn ở dạng **Connection Only** hoặc staging khi phù hợp; tạo query tham chiếu để làm sạch và biến đổi. Giữ cột raw quan trọng trong giai đoạn kiểm tra để có thể so sánh trước/sau.

## 2. Bộ dữ liệu thực hành

Dữ liệu dưới đây là **tình huống giả định dùng cho học tập**. Một chuỗi bán lẻ có ba chi nhánh CN01, CN02, CN03. Mỗi dòng là một giao dịch; mã đơn là khóa dòng trong bộ mẫu. Ngày nghiệp vụ thuộc kỳ **01–06/11/2026**, múi giờ **Asia/Ho_Chi_Minh**. Doanh thu trong bài chỉ tính giao dịch có Status = PAID.

### 2.1. Bảng dữ liệu thô

Tạo bảng Excel tên RawSales, rồi dùng **Data → From Table/Range** để mở Power Query Editor. Bảng có các tiêu đề chứa khoảng trắng và tên ghép:

| Mã đơn | Ngày bán | Chi nhánh \| Tên chi nhánh | Nhóm hàng > Phân nhóm | Số tiền VND | Trạng thái |
|---|---|---|---|---:|---|
| OD001 | 01/11/2026 | CN01 \| Quận 1 | Thoi trang > Nam | 120.000 | PAID |
| OD002 | 01/11/2026 | CN02 \| Quận 3 | Gia dụng > Bếp | 200.000 | PAID |
| OD003 | 02/11/2026 | CN01 \| Quận 1 | Thời trang > Nữ | 180.000 | PAID |
| OD004 | 02/11/2026 | CN02 \| Quận 3 | Phu kien > Túi | 90.000 | PAID |
| OD005 | 03/11/2026 | CN03 \| Thủ Đức | Gia dụng > Bếp | 250.000 | PAID |
| OD006 | 03/11/2026 | CN01 \| Quận 1 | Phụ kiện > Túi | 80.000 | CANCELLED |
| OD007 | 04/11/2026 | CN02 \| Quận 3 | Thời trang > Nam | 160.000 | PAID |
| OD008 | 05/11/2026 | CN03 \| Thủ Đức | Phụ kiện > Ví | 110.000 | PAID |
| OD009 | 05/11/2026 | CN01 \| Quận 1 | Gia dụng > Bếp | 140.000 | PAID |
| OD010 | 06/11/2026 | CN02 \| Quận 3 | Gia dụng > Bếp | 130.000 | PAID |

Trong một tệp thật, tiêu đề có thể chứa dấu cách đầu/cuối hoặc ký tự tab không nhìn thấy. Bảng trên hiển thị tiêu đề gọn để dễ đọc; hãy thử thêm khoảng trắng đầu/cuối vào một vài tiêu đề khi thực hành để quan sát bước Clean/Trim.

### 2.2. Mốc đối soát trước khi biến đổi

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng số dòng | **10** |
| Số giao dịch PAID | **9** |
| Số giao dịch CANCELLED | **1** |
| Tổng tiền mọi trạng thái | **1.460.000 VND** |
| Doanh thu PAID | **1.380.000 VND** |
| Tiền CANCELLED | **80.000 VND** |

Theo chi nhánh, chỉ tính PAID:

| StoreID | Số dòng | PaidVND |
|---|---:|---:|
| CN01 | 3 | **440.000** |
| CN02 | 4 | **580.000** |
| CN03 | 2 | **360.000** |
| **Tổng** | **9** | **1.380.000** |

Theo Category, chỉ tính PAID:

| Category | PaidVND |
|---|---:|
| Thời trang | **460.000** |
| Gia dụng | **720.000** |
| Phụ kiện | **200.000** |
| **Tổng** | **1.380.000** |

Các tổng kiểm tra này giúp phát hiện lỗi làm mất dòng, nhân dòng hoặc phân loại sai. Một query hoàn tất mà tổng không khớp vẫn chưa đạt.

## 3. Chuẩn hóa tiêu đề cột

### 3.1. Promote Headers trước khi rename

Trong Power Query Editor, nếu nguồn là CSV hoặc một vùng ô chưa có header và dòng đầu tiên chứa tên trường, chọn **Home → Use First Row as Headers**. Với Excel Table hoặc connector đã cung cấp tên cột, header thường đã có sẵn; không promote lần thứ hai.

Không promote headers nếu nguồn đã có tên cột đúng từ connector và dòng đầu tiên là dữ liệu. Promote nhầm có thể biến giao dịch đầu tiên thành tiêu đề và làm mất một dòng.

Sau khi promote, kiểm tra các tên:

- Có khoảng trắng đầu/cuối không?
- Có ký tự xuống dòng hoặc tab không?
- Có hai tiêu đề khác nhau chỉ vì viết hoa/thường hoặc khoảng trắng không?
- Tên có thay đổi giữa các file trong cùng thư mục không?

### 3.2. Clean và Trim tên cột

Các lệnh **Transform → Format → Trim/Clean** áp dụng cho giá trị trong cột. Để làm sạch chính tên cột, dùng Table.TransformColumnNames trong M hoặc rename thủ công sau khi kiểm tra header.

Ví dụ:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="RawSales"]}[Content],
    CleanHeaders = Table.TransformColumnNames(
        Source,
        each Text.Trim(Text.Clean(_))
    )
in
    CleanHeaders
~~~

- **Text.Clean** loại các ký tự điều khiển không in được.
- **Text.Trim** loại khoảng trắng ở đầu và cuối.
- Hai hàm này không thay thế bước rename theo schema doanh nghiệp.

### 3.3. Rename về tên trường chuẩn

Sau khi làm sạch tiêu đề, đổi tên trường theo quy ước ổn định:

| Tên nguồn | Tên chuẩn |
|---|---|
| Mã đơn | OrderID |
| Ngày bán | BusinessDate |
| Chi nhánh \| Tên chi nhánh | StoreRaw |
| Nhóm hàng > Phân nhóm | CategoryRaw |
| Số tiền VND | AmountVND |
| Trạng thái | Status |

M code:

~~~powerquery
Renamed = Table.RenameColumns(
    CleanHeaders,
    {
        {"Mã đơn", "OrderID"},
        {"Ngày bán", "BusinessDate"},
        {"Chi nhánh | Tên chi nhánh", "StoreRaw"},
        {"Nhóm hàng > Phân nhóm", "CategoryRaw"},
        {"Số tiền VND", "AmountVND"},
        {"Trạng thái", "Status"}
    },
    MissingField.Error
)
~~~

Dùng MissingField.Error khi cột bắt buộc không tồn tại để query báo lỗi rõ. Nếu schema có thể thiếu một trường tùy chọn, dùng MissingField.Ignore chỉ khi quy tắc nghiệp vụ đã quy định cách xử lý trường đó; không bỏ qua lỗi thiếu cột khóa hoặc cột KPI.

### 3.4. Kiểm tra tiêu đề trùng sau khi làm sạch

Ví dụ nguồn có hai cột "Store ID" và " Store ID ". Sau Trim, hai tên trở thành giống nhau. Power Query có thể tự điều chỉnh tên trùng trong một số đường nhập, nhưng không nên dựa vào hậu tố tự sinh làm hợp đồng dữ liệu.

Hãy kiểm tra tên cột sau bước clean:

- Mỗi trường bắt buộc chỉ xuất hiện một lần.
- Không có tên trống.
- Không có hai trường khác ý nghĩa bị gộp do chuẩn hóa quá mạnh.
- Tên chuẩn khớp mapping mà các bước sau sử dụng.

Nếu có hai cột cùng tên nhưng ý nghĩa khác nhau, xác minh với chủ nguồn rồi rename rõ nghĩa, ví dụ StoreID_Sales và StoreID_Service. Không xóa một cột chỉ vì tên sau Trim bị trùng.

## 4. Làm sạch khoảng trắng và ký tự trong giá trị

Làm sạch tiêu đề không tự làm sạch các giá trị bên dưới. Cột Status vẫn có thể chứa "PAID ", " paid" hoặc ký tự không nhìn thấy; StoreID vẫn có thể có khoảng trắng không ngắt dòng.

### 4.1. Phân biệt Trim, Clean và chuẩn hóa nhiều khoảng trắng

| Hàm M | Tác dụng |
|---|---|
| Text.Trim | Loại khoảng trắng ở đầu/cuối chuỗi |
| Text.Clean | Loại ký tự điều khiển |
| Text.Replace | Thay một chuỗi/ký tự cụ thể |
| Text.Upper | Đưa chữ về chữ hoa |
| Text.Lower | Đưa chữ về chữ thường |
| Text.Combine + Text.Split | Có thể gom nhiều khoảng trắng giữa từ về một dấu cách |

Một số nguồn web/CSV dùng **non-breaking space** (ký tự khoảng trắng không ngắt dòng). Trim đơn giản có thể không xử lý như người dùng mong đợi. Có thể thay ký tự mã 160 bằng dấu cách thông thường trước khi Trim.

### 4.2. Tạo hàm chuẩn hóa văn bản

M code dưới đây giữ null là null, thay non-breaking space, loại ký tự điều khiển, trim và gom nhiều dấu cách liên tiếp:

~~~powerquery
NormalizeText = (value as nullable text) as nullable text =>
    if value = null then
        null
    else
        Text.Combine(
            List.Select(
                Text.Split(
                    Text.Trim(
                        Text.Clean(
                            Text.Replace(
                                value,
                                Character.FromNumber(160),
                                " "
                            )
                        )
                    ),
                    " "
                ),
                each _ <> ""
            ),
            " "
        )
~~~

Có thể áp dụng cho các cột văn bản:

~~~powerquery
CleanValues = Table.TransformColumns(
    Renamed,
    {
        {"OrderID", each if _ = null then null else NormalizeText(Text.From(_)), type text},
        {"StoreRaw", each if _ = null then null else NormalizeText(Text.From(_)), type text},
        {"CategoryRaw", each if _ = null then null else NormalizeText(Text.From(_)), type text},
        {"Status", each if _ = null then null else Text.Upper(NormalizeText(Text.From(_))), type text}
    }
)
~~~

Status được đưa về chữ hoa để PAID, paid và Paid trở thành một dạng. Không áp dụng Text.Upper cho tên hiển thị nếu doanh nghiệp cần giữ đúng kiểu viết thương hiệu hoặc tên riêng; có thể giữ cột raw và chỉ chuẩn hóa khóa.

### 4.3. Chuẩn hóa mã định danh

Mã định danh nên có quy ước rõ, ví dụ:

- StoreID: chữ hoa, không có khoảng trắng.
- OrderID: giữ đúng định dạng mã nguồn, không tự xóa ký tự có ý nghĩa.
- Status: tập giá trị chuẩn như PAID, CANCELLED, REFUNDED.
- CategoryKey: khóa dùng để nối với bảng danh mục.

Ví dụ đưa StoreID về chữ hoa sau khi tách:

~~~powerquery
StoreIDNormalized = Table.TransformColumns(
    PreviousStep,
    {
        {"StoreID", each if _ = null then null else Text.Upper(Text.Trim(_)), type text}
    }
)
~~~

Không xóa dấu gạch ngang, số 0 đầu hoặc tiền tố mã nếu chưa xác nhận quy tắc. Mã "0012" có thể khác mã "12"; chuyển kiểu Number có thể làm mất số 0 đầu và phá khóa nối.

## 5. Tách cột chứa nhiều thành phần

Cột ghép thường xuất hiện khi hệ thống nguồn ưu tiên hiển thị cho con người hơn là phục vụ mô hình dữ liệu. Ví dụ:

- StoreRaw = CN01 | Quận 1.
- CategoryRaw = Thời trang > Nam.

Trong mô hình BI, cần các trường riêng:

| Cột gốc | Cột sau tách |
|---|---|
| StoreRaw | StoreID, StoreName |
| CategoryRaw | Category, Subcategory |

Giữ lại cột raw trong query staging cho đến khi kiểm tra tách thành công. Khi đã nghiệm thu, có thể chỉ nạp các cột cần dùng vào bảng curated, nhưng không nên xóa nguồn gốc khỏi quy trình kiểm toán.

### 5.1. Tách bằng giao diện Power Query

Với cột StoreRaw:

1. Chọn cột **StoreRaw**.
2. Chọn **Transform → Split Column → By Delimiter**.
3. Nhập delimiter là **space + dấu gạch đứng + space**.
4. Chọn tách tại **Left-most delimiter** nếu chỉ có một dấu phân cách cấu trúc.
5. Đặt tên hai cột thành **StoreID** và **StoreName**.
6. Kiểm tra các dòng không có delimiter hoặc có nhiều delimiter.

Với CategoryRaw:

1. Chọn cột CategoryRaw.
2. Split Column → By Delimiter.
3. Chọn delimiter **space + dấu lớn hơn + space**.
4. Đặt hai cột thành **Category** và **Subcategory**.
5. Kiểm tra giá trị thiếu hoặc nhiều cấp phân nhóm.

Không chọn tách tại mọi dấu phân cách nếu tên chi nhánh hoặc tên nhóm có thể chứa chính ký tự đó. Chọn quy tắc tách phù hợp với cấu trúc nguồn.

### 5.2. Tách bằng M code và giữ phần còn lại

Có thể dùng Text.BeforeDelimiter và Text.AfterDelimiter để tách tại delimiter đầu tiên:

~~~powerquery
WithStoreID = Table.AddColumn(
    CleanValues,
    "StoreID",
    each try Text.Upper(Text.Trim(Text.BeforeDelimiter([StoreRaw], " | "))) otherwise null,
    type text
),
WithStoreName = Table.AddColumn(
    WithStoreID,
    "StoreName",
    each try Text.Trim(Text.AfterDelimiter([StoreRaw], " | ")) otherwise null,
    type text
),
WithCategory = Table.AddColumn(
    WithStoreName,
    "Category",
    each try Text.Trim(Text.BeforeDelimiter([CategoryRaw], " > ")) otherwise null,
    type text
),
WithSubcategory = Table.AddColumn(
    WithCategory,
    "Subcategory",
    each try Text.Trim(Text.AfterDelimiter([CategoryRaw], " > ")) otherwise null,
    type text
)
~~~

Ví dụ kết quả:

| StoreRaw | StoreID | StoreName |
|---|---|---|
| CN01 \| Quận 1 | CN01 | Quận 1 |
| CN02 \| Quận 3 | CN02 | Quận 3 |
| CN03 \| Thủ Đức | CN03 | Thủ Đức |

| CategoryRaw | Category | Subcategory |
|---|---|---|
| Thoi trang > Nam | Thoi trang | Nam |
| Gia dụng > Bếp | Gia dụng | Bếp |
| Phu kien > Túi | Phu kien | Túi |

Hàm try ... otherwise null giúp query không dừng toàn bộ khi một dòng thiếu delimiter, nhưng không nên để dòng đó biến mất. Cần thêm cột trạng thái tách để đưa các dòng lỗi vào danh sách kiểm tra.

### 5.3. Đếm thành phần trước khi tách

Nếu quy tắc yêu cầu đúng một delimiter, có thể kiểm tra số phần trước khi split:

~~~powerquery
StoreSplitStatus = Table.AddColumn(
    WithSubcategory,
    "StoreSplitStatus",
    each
        if [StoreRaw] = null then
            "MISSING"
        else if List.Count(Text.Split([StoreRaw], " | ")) = 2 then
            "OK"
        else
            "CHECK",
    type text
)
~~~

Tương tự, kiểm tra CategoryRaw phải có đúng hai thành phần. Nếu có ba phần như "Thời trang > Nam > Áo sơ mi", cần xác định mô hình có ba cấp Category/Subcategory/ProductGroup hay chỉ lấy hai cấp đầu và giữ phần còn lại. Không tự cắt bỏ thành phần thứ ba.

### 5.4. Xử lý delimiter không đồng nhất

Nguồn có thể trộn các dạng:

- CN01 | Quận 1
- CN01|Quận 1
- CN01 - Quận 1
- CN01 / Quận 1

Trước khi tách, xác định delimiter hợp lệ với chủ dữ liệu. Nếu chỉ là biến thể trình bày, có thể chuẩn hóa chúng về một delimiter chuẩn trong bước riêng. Không thay mọi dấu gạch đứng hoặc dấu gạch ngang trên toàn bảng vì chúng có thể là một phần của mã hoặc tên.

Nếu delimiter có thể xuất hiện trong giá trị thật, ưu tiên yêu cầu nguồn cung cấp hai cột riêng hoặc một cấu trúc có escape/quote rõ ràng. Một chuỗi ghép không có quy tắc phân tách ổn định không thể được tách an toàn chỉ bằng đoán.

## 6. Chuẩn hóa mã danh mục bằng bảng tham chiếu

Trim và uppercase chỉ giải quyết khác biệt định dạng. Chúng không tự biến **Thoi trang** thành **Thời trang** hoặc **Phu kien** thành **Phụ kiện**. Với dữ liệu BI, nên dùng **mapping table** có chủ sở hữu thay vì rải nhiều bước Replace Values khó kiểm soát.

### 6.1. Tạo bảng CategoryMap

Tạo một bảng tham chiếu với hai cột:

| CategoryKey | CategoryCanonical |
|---|---|
| THOI TRANG | Thời trang |
| THỜI TRANG | Thời trang |
| GIA DỤNG | Gia dụng |
| GIA DUNG | Gia dụng |
| PHU KIEN | Phụ kiện |
| PHỤ KIỆN | Phụ kiện |

CategoryKey là giá trị đã trim và đưa về chữ hoa. CategoryCanonical là tên chuẩn được BI và nghiệp vụ thống nhất.

Trong thực tế, bảng mapping nên có thêm:

- Mã danh mục chuẩn nếu có.
- Tên chuẩn hiển thị.
- Hệ thống nguồn hoặc phạm vi áp dụng.
- Ngày hiệu lực.
- Người sở hữu/phê duyệt.
- Trạng thái đang dùng/ngừng dùng.

Không tự gán một tên gần giống nếu không có xác nhận. Ví dụ một từ viết sai có thể là một danh mục khác chứ không phải lỗi chính tả.

### 6.2. Tạo CategoryKey

Sau khi đã tách Category:

~~~powerquery
WithCategoryKey = Table.AddColumn(
    StoreSplitStatus,
    "CategoryKey",
    each if [Category] = null then null else Text.Upper(Text.Trim([Category])),
    type text
)
~~~

### 6.3. Nối bảng mapping

Giả sử CategoryMap đã được nạp thành query Power Query cùng tên:

~~~powerquery
JoinedCategory = Table.NestedJoin(
    WithCategoryKey,
    {"CategoryKey"},
    CategoryMap,
    {"CategoryKey"},
    "CategoryLookup",
    JoinKind.LeftOuter
),
ExpandedCategory = Table.ExpandTableColumn(
    JoinedCategory,
    "CategoryLookup",
    {"CategoryCanonical"},
    {"CategoryCanonical"}
)
~~~

Dùng **Left Outer Join** để giữ tất cả giao dịch nguồn. Nếu một CategoryKey không có trong bảng mapping, CategoryCanonical sẽ null; đó là một ngoại lệ cần xử lý, không phải lý do để xóa giao dịch.

### 6.4. Phát hiện khóa mapping trùng

Nếu CategoryMap có hai dòng cùng CategoryKey nhưng tên chuẩn khác nhau, phép join có thể nhân số dòng nguồn. Trước khi join, kiểm tra tính duy nhất của khóa:

~~~powerquery
CategoryMapKeys = CategoryMap[CategoryKey],
CategoryMapIsUnique =
    List.Count(CategoryMapKeys) =
    List.Count(List.Distinct(CategoryMapKeys)),
ValidatedCategoryMap =
    if CategoryMapIsUnique then
        CategoryMap
    else
        error "CategoryMap has duplicate CategoryKey values"
~~~

Dùng ValidatedCategoryMap làm bảng bên phải của NestedJoin. Nếu mapping trùng, sửa bảng tham chiếu và xác định một giá trị chuẩn duy nhất; không dùng Table.Distinct để âm thầm chọn một trong hai tên.

### 6.5. Đưa mã không ánh xạ vào danh sách ngoại lệ

Có thể thêm trạng thái:

~~~powerquery
WithCategoryStatus = Table.AddColumn(
    ExpandedCategory,
    "CategoryMapStatus",
    each
        if [CategoryKey] = null or [CategoryKey] = "" then
            "MISSING"
        else if [CategoryCanonical] = null then
            "UNMAPPED"
        else
            "MAPPED",
    type text
)
~~~

Tạo query tham chiếu chỉ giữ các dòng CategoryMapStatus khác MAPPED để người quản trị xử lý. Không bỏ các dòng này khỏi tổng đối soát trước khi biết chúng có phải giao dịch hợp lệ hay không.

## 7. Chuyển kiểu ngày và số theo locale

Sau khi làm sạch văn bản và tách trường, cần gán kiểu dữ liệu đúng. Một ngày hiển thị như 01/11/2026 có thể được hiểu khác nhau giữa locale dd/MM/yyyy và MM/dd/yyyy. Tương tự, số tiền 120.000 có thể là một trăm hai mươi nghìn theo locale Việt Nam, nhưng dấu chấm có thể được hiểu là dấu thập phân ở locale khác.

### 7.1. Dùng Change Type with Locale

Trong Power Query Editor:

1. Chọn cột BusinessDate.
2. Chọn **Data Type → Using Locale**.
3. Chọn kiểu **Date** và locale **Vietnamese (Vietnam)** nếu dữ liệu nguồn theo dd/MM/yyyy.
4. Chọn cột AmountVND.
5. Chọn kiểu số nguyên phù hợp và cùng locale.
6. Kiểm tra các dòng báo Error trước khi nạp.

Trong M, có thể chỉ định culture ở bước chuyển kiểu:

~~~powerquery
Typed = Table.TransformColumnTypes(
    PreviousStep,
    {
        {"BusinessDate", type date},
        {"AmountVND", Int64.Type}
    },
    "vi-VN"
)
~~~

Dùng culture phù hợp với **cách dữ liệu được ghi trong nguồn**, không chỉ dựa trên ngôn ngữ giao diện Excel. Nếu nguồn dùng ISO yyyy-MM-dd hoặc số đã là kiểu number, hãy kiểm tra trước khi ép lại theo locale.

### 7.2. Giữ lỗi chuyển kiểu để xử lý

Nếu dùng try ... otherwise null ngay lập tức, lỗi có thể biến thành null và không còn nhìn thấy nguyên nhân. Trong quy trình kiểm toán, nên giữ cột raw và thêm cột parsed cùng cột trạng thái.

Ví dụ cho ngày dạng text dd/MM/yyyy:

~~~powerquery
WithBusinessDate = Table.AddColumn(
    PreviousStep,
    "BusinessDateParsed",
    each
        if [BusinessDate] = null then
            null
        else
            try Date.FromText(
                Text.From([BusinessDate]),
                [Culture="vi-VN"]
            )
            otherwise null,
    type date
),
WithDateStatus = Table.AddColumn(
    WithBusinessDate,
    "DateParseStatus",
    each if [BusinessDateParsed] = null then "INVALID_OR_MISSING" else "OK",
    type text
)
~~~

Ví dụ cho AmountVND dạng text:

~~~powerquery
WithAmount = Table.AddColumn(
    WithDateStatus,
    "AmountVNDParsed",
    each
        let
            parsed = try Number.FromText(
                Text.From([AmountVND]),
                "vi-VN"
            ) otherwise null
        in
            if parsed = null then
                null
            else if Number.Round(parsed, 0) <> parsed then
                null
            else
                Int64.From(parsed),
    Int64.Type
),
WithAmountStatus = Table.AddColumn(
    WithAmount,
    "AmountParseStatus",
    each if [AmountVNDParsed] = null then "INVALID_OR_MISSING" else "OK",
    type text
)
~~~

Trong ví dụ, AmountVND được giả định là số VND nguyên. Nếu nghiệp vụ có số thập phân, không dùng Int64.Type; hãy chọn kiểu Decimal/Currency phù hợp và xác định quy tắc làm tròn.

Giữ AmountVND gốc để so sánh; khi nghiệm thu có thể đổi tên AmountVNDParsed thành AmountVND trong bảng curated và lưu raw trong staging.

### 7.3. Không biến lỗi thành số 0

Nếu ngày sai định dạng, không thay bằng ngày mặc định. Nếu số tiền không đọc được, không tự thay bằng 0. Hai trường hợp này có ý nghĩa khác nhau:

- **0 VND** có thể là giá trị hợp lệ.
- **Null/invalid** là dữ liệu chưa xác định hoặc cần điều tra.

Hãy tạo cột ParseStatus và query ngoại lệ riêng. Chỉ loại dòng khỏi bảng báo cáo sau khi có quy tắc nghiệp vụ và lưu số dòng bị loại cùng lý do.

## 8. Quy trình M code tổng hợp cho bộ dữ liệu mẫu

Đoạn M dưới đây ghép các bước chính thành một query để người học thấy thứ tự phụ thuộc. Giả định:

- RawSales là Excel Table đã có header.
- Các cột ngày và tiền đang là text theo định dạng Việt Nam.
- StoreRaw dùng delimiter " | ".
- CategoryRaw dùng delimiter " > ".
- CategoryMap được khai báo trong query mẫu; triển khai thật nên lấy từ bảng tham chiếu được chủ nghiệp vụ quản lý.

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="RawSales"]}[Content],

    CleanHeaders = Table.TransformColumnNames(
        Source,
        each Text.Trim(Text.Clean(_))
    ),

    Renamed = Table.RenameColumns(
        CleanHeaders,
        {
            {"Mã đơn", "OrderID"},
            {"Ngày bán", "BusinessDateRaw"},
            {"Chi nhánh | Tên chi nhánh", "StoreRaw"},
            {"Nhóm hàng > Phân nhóm", "CategoryRaw"},
            {"Số tiền VND", "AmountVND_Raw"},
            {"Trạng thái", "Status"}
        },
        MissingField.Error
    ),

    NormalizeText = (value as nullable text) as nullable text =>
        if value = null then
            null
        else
            Text.Combine(
                List.Select(
                    Text.Split(
                        Text.Trim(
                            Text.Clean(
                                Text.Replace(
                                    value,
                                    Character.FromNumber(160),
                                    " "
                                )
                            )
                        ),
                        " "
                    ),
                    each _ <> ""
                ),
                " "
            ),

    CleanValues = Table.TransformColumns(
        Renamed,
        {
            {"OrderID", each if _ = null then null else NormalizeText(Text.From(_)), type text},
            {"StoreRaw", each if _ = null then null else NormalizeText(Text.From(_)), type text},
            {"CategoryRaw", each if _ = null then null else NormalizeText(Text.From(_)), type text},
            {"Status", each if _ = null then null else Text.Upper(NormalizeText(Text.From(_))), type text}
        }
    ),

    StoreSplitStatus = Table.AddColumn(
        CleanValues,
        "StoreSplitStatus",
        each
            if [StoreRaw] = null then "MISSING"
            else if List.Count(Text.Split([StoreRaw], " | ")) = 2 then "OK"
            else "CHECK",
        type text
    ),

    WithStoreID = Table.AddColumn(
        StoreSplitStatus,
        "StoreID",
        each try Text.Upper(Text.Trim(Text.BeforeDelimiter([StoreRaw], " | "))) otherwise null,
        type text
    ),

    WithStoreName = Table.AddColumn(
        WithStoreID,
        "StoreName",
        each try Text.Trim(Text.AfterDelimiter([StoreRaw], " | ")) otherwise null,
        type text
    ),

    CategorySplitStatus = Table.AddColumn(
        WithStoreName,
        "CategorySplitStatus",
        each
            if [CategoryRaw] = null then "MISSING"
            else if List.Count(Text.Split([CategoryRaw], " > ")) = 2 then "OK"
            else "CHECK",
        type text
    ),

    WithCategory = Table.AddColumn(
        CategorySplitStatus,
        "Category",
        each try Text.Trim(Text.BeforeDelimiter([CategoryRaw], " > ")) otherwise null,
        type text
    ),

    WithSubcategory = Table.AddColumn(
        WithCategory,
        "Subcategory",
        each try Text.Trim(Text.AfterDelimiter([CategoryRaw], " > ")) otherwise null,
        type text
    ),

    WithBusinessDate = Table.AddColumn(
        WithSubcategory,
        "BusinessDate",
        each
            if [BusinessDateRaw] = null then null
            else try Date.FromText(Text.From([BusinessDateRaw]), [Culture="vi-VN"]) otherwise null,
        type date
    ),

    WithAmount = Table.AddColumn(
        WithBusinessDate,
        "AmountVND",
        each
            let
                parsed = try Number.FromText(Text.From([AmountVND_Raw]), "vi-VN") otherwise null
            in
                if parsed = null then null
                else if Number.Round(parsed, 0) <> parsed then null
                else Int64.From(parsed),
        Int64.Type
    ),

    WithCategoryKey = Table.AddColumn(
        WithAmount,
        "CategoryKey",
        each if [Category] = null then null else Text.Upper(Text.Trim([Category])),
        type text
    ),

    CategoryMap = #table(
        type table [CategoryKey = text, CategoryCanonical = text],
        {
            {"THOI TRANG", "Thời trang"},
            {"THỜI TRANG", "Thời trang"},
            {"GIA DỤNG", "Gia dụng"},
            {"GIA DUNG", "Gia dụng"},
            {"PHU KIEN", "Phụ kiện"},
            {"PHỤ KIỆN", "Phụ kiện"}
        }
    ),

    MapKeys = CategoryMap[CategoryKey],
    MapIsUnique = List.Count(MapKeys) = List.Count(List.Distinct(MapKeys)),
    ValidatedMap = if MapIsUnique then CategoryMap else error "Duplicate CategoryKey",

    Joined = Table.NestedJoin(
        WithCategoryKey,
        {"CategoryKey"},
        ValidatedMap,
        {"CategoryKey"},
        "CategoryLookup",
        JoinKind.LeftOuter
    ),

    Expanded = Table.ExpandTableColumn(
        Joined,
        "CategoryLookup",
        {"CategoryCanonical"},
        {"CategoryCanonical"}
    ),

    QualityStatus = Table.AddColumn(
        Expanded,
        "QualityStatus",
        each
            if [StoreSplitStatus] <> "OK"
                or [CategorySplitStatus] <> "OK"
                or [CategoryCanonical] = null
                or [BusinessDate] = null
                or [AmountVND] = null
                or [OrderID] = null
            then "CHECK"
            else "OK",
        type text
    )
in
    QualityStatus
~~~

Đây là query minh họa hoàn chỉnh cho bộ dữ liệu nhỏ. Khi dùng thật, hãy kiểm tra tên header chính xác, schema, locale, delimiter và quy tắc mapping; thay bảng CategoryMap khai báo trong mã bằng query tham chiếu được quản trị nếu danh mục thường xuyên thay đổi.

### 8.1. Tạo query ngoại lệ

Từ query kết quả, chọn **Reference** để tạo các query kiểm tra:

- **InvalidRows:** QualityStatus khác OK.
- **UnmappedCategories:** CategoryCanonical là null.
- **InvalidDates:** BusinessDate là null.
- **InvalidAmounts:** AmountVND là null.
- **MalformedCompositeFields:** StoreSplitStatus hoặc CategorySplitStatus khác OK.

Giữ các query ngoại lệ để chủ dữ liệu xử lý. Không chỉ nạp bảng sạch rồi bỏ qua các dòng lỗi; như vậy tổng báo cáo có thể giảm mà không ai biết vì sao.

### 8.2. Tách bảng sạch và bảng lỗi

Một mô hình đơn giản:

~~~text
RawSales
   |
   v
qSales_Staging
   |
   +--------------------------+
   |                          |
   v                          v
qSales_Curated             qSales_Exceptions
QualityStatus = OK         QualityStatus <> OK
   |                          |
   v                          v
Data Model / BI             Owner review / correction
~~~

Bảng curated dùng cho báo cáo theo định nghĩa KPI đã thống nhất. Bảng ngoại lệ dùng để theo dõi dữ liệu cần sửa. Nếu lỗi ảnh hưởng KPI trọng yếu, báo cáo cần được đánh dấu PROVISIONAL hoặc BLOCK theo chính sách.

## 9. Đối soát sau khi chuẩn hóa

Sau khi query tạo ra StoreID, StoreName, CategoryCanonical, BusinessDate và AmountVND, cần xác nhận dữ liệu không bị mất hoặc nhân dòng.

### 9.1. Kiểm tra số dòng và tổng tiền

Với bộ mẫu:

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| Tổng dòng sau làm sạch | **10** |
| Dòng có QualityStatus = OK | **10** |
| Dòng PAID | **9** |
| Dòng CANCELLED | **1** |
| Tổng tiền mọi trạng thái | **1.460.000 VND** |
| Tổng tiền PAID | **1.380.000 VND** |

Nếu tất cả dòng trong bộ mẫu đều tách được và ánh xạ được, QualityStatus phải là OK cho cả 10 dòng. Dòng CANCELLED vẫn có QualityStatus = OK vì dữ liệu hợp lệ; nó chỉ bị loại khỏi KPI doanh thu PAID ở bước nghiệp vụ sau.

### 9.2. Tạo bảng chỉ chứa giao dịch PAID

Trong query tham chiếu từ query chuẩn hóa, lọc:

~~~powerquery
PaidOnly = Table.SelectRows(
    QualityStatus,
    each [Status] = "PAID" and [QualityStatus] = "OK"
)
~~~

Sau bước này, kết quả có **9 dòng** và tổng AmountVND là **1.380.000 VND**. Đừng gộp điều kiện chất lượng với trạng thái thanh toán thành một nhãn duy nhất; một giao dịch CANCELLED vẫn có thể là bản ghi sạch và hợp lệ.

### 9.3. Tổng hợp theo chi nhánh

~~~powerquery
ByStore = Table.Group(
    PaidOnly,
    {"StoreID"},
    {
        {"PaidRows", each Table.RowCount(_), Int64.Type},
        {"PaidVND", each List.Sum([AmountVND]), Int64.Type}
    }
)
~~~

Kết quả:

| StoreID | PaidRows | PaidVND |
|---|---:|---:|
| CN01 | **3** | **440.000** |
| CN02 | **4** | **580.000** |
| CN03 | **2** | **360.000** |
| **Tổng** | **9** | **1.380.000** |

### 9.4. Tổng hợp theo Category chuẩn

~~~powerquery
ByCategory = Table.Group(
    PaidOnly,
    {"CategoryCanonical"},
    {
        {"PaidRows", each Table.RowCount(_), Int64.Type},
        {"PaidVND", each List.Sum([AmountVND]), Int64.Type}
    }
)
~~~

Kết quả:

| CategoryCanonical | PaidRows | PaidVND |
|---|---:|---:|
| Thời trang | **3** | **460.000** |
| Gia dụng | **4** | **720.000** |
| Phụ kiện | **2** | **200.000** |
| **Tổng** | **9** | **1.380.000** |

Tổng theo chi nhánh và tổng theo Category phải bằng nhau vì cùng một tập giao dịch PAID và cùng một grain.

### 9.5. Kiểm tra khóa đơn trùng

Nếu OrderID được quy định là duy nhất trong bộ dữ liệu, có thể kiểm tra:

~~~powerquery
OrderCounts = Table.Group(
    QualityStatus,
    {"OrderID"},
    {{"RowCount", each Table.RowCount(_), Int64.Type}}
),
DuplicateOrderIDs = Table.SelectRows(
    OrderCounts,
    each [RowCount] > 1
)
~~~

Bộ mẫu kỳ vọng DuplicateOrderIDs rỗng. Trong dữ liệu thật, cần xác nhận phạm vi duy nhất của khóa: có hệ thống chỉ đảm bảo OrderID duy nhất trong từng StoreID hoặc từng ngày. Khi đó khóa kiểm tra phải gồm nhiều trường, ví dụ StoreID + OrderID, thay vì chỉ OrderID.

Không xóa duplicate chỉ vì hai dòng trông giống nhau. Xác định đó là giao dịch lặp do nạp file nhiều lần, nhiều dòng chi tiết của một đơn, hay một khóa chưa đủ phạm vi.

### 9.6. Kiểm tra join có nhân dòng không

Trước khi join CategoryMap, số dòng là 10. Sau Left Outer Join và Expand, số dòng cũng phải là 10 nếu CategoryMap có khóa duy nhất. Nếu tăng lên 11 hoặc nhiều hơn, kiểm tra CategoryMap có nhiều dòng cùng CategoryKey hay không.

Một phép join một-nhiều có thể nhân AmountVND khi tổng hợp. Hãy so:

- Row count trước join.
- Row count sau join.
- Số khóa nguồn phân biệt.
- Số khóa mapping phân biệt.
- Tổng tiền trước/sau join.

Nếu số dòng tăng mà không có lý do nghiệp vụ, không nạp bảng vào Data Model.

## 10. Làm mới query và quản lý thay đổi nguồn

Power Query tạo các bước biến đổi có thể chạy lại khi nguồn thay đổi. Nhưng refresh thành công không có nghĩa schema vẫn đúng hoặc nguồn đã bao phủ kỳ mới.

### 10.1. Làm mới theo đúng thứ tự

Quy trình gợi ý:

1. Xác nhận tệp nguồn mới đã được cập nhật và đúng phiên bản.
2. Xác nhận bảng/tên tab và các header bắt buộc vẫn tồn tại.
3. Chọn **Refresh Preview** hoặc làm mới query trong Power Query Editor để kiểm tra dữ liệu đầu vào.
4. Kiểm tra lỗi tại các bước Rename, Split, Type và Merge.
5. Refresh query chuẩn hóa.
6. Kiểm tra bảng ngoại lệ và tổng kiểm soát.
7. Load vào worksheet hoặc Data Model theo thiết kế.
8. Refresh PivotTable/biểu đồ phụ thuộc nếu có.
9. Ghi lại thời điểm refresh thành công, kỳ nguồn bao phủ và phiên bản báo cáo.

Nếu query phụ thuộc nhiều query khác, mở **Query Dependencies** để xem thứ tự phụ thuộc. Không giả định mọi bảng đã cập nhật chỉ vì một query staging vừa hoàn tất.

### 10.2. Khi nguồn thêm hoặc đổi tên cột

- **Thêm cột mới:** thường không ảnh hưởng nếu query chỉ dùng các trường hiện có và không có bước chọn cột cố định làm rơi cột mới cần thiết.
- **Đổi tên cột:** bước RenameColumns có thể báo thiếu cột; xác minh header mới rồi cập nhật mapping.
- **Đổi thứ tự cột:** thao tác tham chiếu theo tên thường ổn định hơn tham chiếu theo vị trí; vẫn kiểm tra bước chọn cột và split.
- **Đổi kiểu dữ liệu:** kiểm tra locale và bước chuyển kiểu.
- **Đổi delimiter:** kiểm tra số thành phần và các dòng ngoại lệ.
- **Thay mã danh mục:** cập nhật CategoryMap sau khi được chủ dữ liệu phê duyệt.

Dùng MissingField.Error cho các trường bắt buộc giúp phát hiện schema drift sớm. Tránh đổi sang MissingField.Ignore để làm query chạy qua khi thiếu trường ảnh hưởng KPI.

### 10.3. Nhiều file cùng một thư mục

Nếu kết hợp nhiều file bằng **From Folder**, hãy chuẩn hóa header và schema trong hàm biến đổi mẫu áp dụng cho từng file. Trước khi Combine:

- Kiểm tra các file có cùng cấu trúc hay không.
- Loại file tạm, file ẩn hoặc file không thuộc kỳ.
- Kiểm tra header từng file.
- Ghi tên file nguồn hoặc batch để truy vết.
- Đưa file có schema bất thường vào danh sách ngoại lệ.

Không gộp file chỉ vì cùng thư mục. Một file tổng hợp cũ hoặc file nháp có thể bị nạp cùng dữ liệu chính thức nếu không có quy tắc chọn file.

### 10.4. Ghi nhận trạng thái dữ liệu sau refresh

Nên ghi metadata bên cạnh báo cáo:

| Trường | Ý nghĩa |
|---|---|
| SourceFile / SourceBatch | Tệp hoặc batch đã nạp |
| SourceCoveredThrough | Mốc nghiệp vụ được xác nhận đầy đủ |
| RefreshCompletedAt | Thời điểm query refresh thành công |
| InputRows | Số dòng nhận từ nguồn |
| CuratedRows | Số dòng đạt điều kiện chất lượng |
| ExceptionRows | Số dòng cần xử lý |
| PaidVND | Tổng doanh thu PAID sau đối soát |
| QueryVersion | Phiên bản logic biến đổi |

RefreshCompletedAt khác SourceCoveredThrough. Query có thể làm mới lúc 08:00 nhưng nguồn chỉ xác nhận dữ liệu đầy đủ đến hết ngày hôm trước. Không dùng thời gian refresh thay cho mốc bao phủ nghiệp vụ.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Không tìm thấy cột khi RenameColumns | Header đổi tên, có ký tự ẩn hoặc chưa Clean | Xem tên cột thực tế sau CleanHeaders; cập nhật mapping sau khi xác minh |
| Lỗi duplicate column name | Hai header trở thành giống nhau sau Trim/Clean | Kiểm tra tên trùng và xác định ý nghĩa từng trường; rename rõ ràng |
| StoreID hoặc StoreName thành null | Thiếu delimiter, delimiter khác định dạng hoặc dữ liệu trống | Xem StoreRaw và StoreSplitStatus; đưa dòng lỗi vào query ngoại lệ |
| CategoryCanonical thành null | CategoryKey chưa có trong CategoryMap | Kiểm tra CategoryRaw/CategoryKey và xin chủ danh mục xác nhận mapping |
| Số dòng tăng sau Merge | CategoryMap có khóa lặp hoặc join sai grain | So row count trước/sau join; kiểm tra tính duy nhất của khóa mapping |
| Ngày bị Error hoặc null | Locale sai, ngày nguồn là text không đúng định dạng | Dùng Using Locale hoặc Date.FromText với culture phù hợp; giữ raw |
| Số tiền sai 1.000 lần hoặc sai dấu thập phân | Dùng sai locale hoặc nguồn có ký hiệu tiền | Kiểm tra chuỗi gốc và culture; chuẩn hóa tiền trước khi tổng hợp |
| Tổng tiền giảm sau bước Quality Filter | Có dòng bị đánh dấu CHECK | Đếm ExceptionRows, xem từng ParseStatus/SplitStatus và xác nhận cách xử lý |
| Refresh thành công nhưng thiếu dòng | Phạm vi nguồn hoặc file folder không đủ; bước filter bỏ dòng | Kiểm tra số dòng đầu vào, file nguồn, kỳ và điều kiện lọc |
| Query chạy lâu | Quá nhiều cột/dòng hoặc nhiều bước xử lý lặp | Chỉ giữ trường cần thiết sau khi xác minh; lọc sớm khi đúng nghiệp vụ; tránh join bảng tham chiếu trùng |

### 11.1. Xử lý lỗi chuyển kiểu mà không mất dữ liệu gốc

Khi một cột ngày có giá trị sai, đừng sửa trực tiếp raw bằng cách thay mọi lỗi thành một ngày mặc định. Tạo các trường:

- BusinessDateRaw: chuỗi ban đầu.
- BusinessDate: ngày đã parse.
- DateParseStatus: OK hoặc INVALID_OR_MISSING.

Tương tự cho AmountVNDRaw, AmountVND và AmountParseStatus. Cách này cho phép người kiểm toán biết dữ liệu nào đã được chuyển đổi và dữ liệu nào chưa.

### 11.2. Phân biệt null, chuỗi rỗng và giá trị không ánh xạ

Ba trạng thái này khác nhau:

- **null:** không có giá trị hoặc phép biến đổi không tạo ra giá trị.
- **Chuỗi rỗng:** có giá trị văn bản nhưng không chứa ký tự.
- **UNMAPPED:** có mã nhưng không có dòng tương ứng trong bảng tham chiếu.

Có thể chuẩn hóa chuỗi rỗng về null trong bước CleanValues nếu nghiệp vụ cho phép, nhưng phải giữ lý do ngoại lệ. Không thay UNMAPPED bằng một nhóm hàng mặc định như Khác nếu chủ dữ liệu chưa phê duyệt.

### 11.3. Không dùng Remove Errors để che lỗi

Remove Errors có thể làm query tiếp tục chạy bằng cách loại dòng lỗi. Điều đó phù hợp chỉ khi có quy tắc rõ về việc loại dòng và có bảng ngoại lệ ghi lại số lượng, khóa và lý do.

Với KPI doanh thu, xóa một dòng có AmountVND lỗi có thể làm tổng giảm. Hãy giữ query ngoại lệ và chỉ phát hành số liệu khi tác động đã được đánh giá.

## 12. Checklist nghiệm thu query chuẩn hóa

### 12.1. Checklist cấu trúc

- [ ] Nguồn đúng file, đúng sheet/table và đúng kỳ.
- [ ] Header được promote đúng một lần nếu nguồn chưa có header.
- [ ] Tên cột được Clean/Trim và rename theo schema chuẩn.
- [ ] Không có tên cột trùng hoặc tên bắt buộc bị thiếu.
- [ ] Các cột raw quan trọng vẫn được giữ trong staging.
- [ ] StoreRaw và CategoryRaw được tách theo đúng delimiter.
- [ ] Số thành phần của cột ghép đã được kiểm tra.
- [ ] StoreID và CategoryKey được chuẩn hóa theo quy tắc đã duyệt.
- [ ] CategoryMap có khóa duy nhất và được quản lý.
- [ ] Ngày và tiền được parse theo locale nguồn.
- [ ] Dòng lỗi có trạng thái và query ngoại lệ.

### 12.2. Checklist đối soát

| Kiểm tra | Giá trị mẫu |
|---|---:|
| InputRows | **10** |
| CuratedRows trước lọc PAID | **10** |
| PaidRows | **9** |
| CancelledRows | **1** |
| Tổng tiền mọi trạng thái | **1.460.000 VND** |
| Tổng PAID | **1.380.000 VND** |
| CN01 PAID | **440.000 VND** |
| CN02 PAID | **580.000 VND** |
| CN03 PAID | **360.000 VND** |
| Thời trang PAID | **460.000 VND** |
| Gia dụng PAID | **720.000 VND** |
| Phụ kiện PAID | **200.000 VND** |

Nếu tổng theo chi nhánh không bằng tổng theo nhóm hàng, kiểm tra tập giao dịch được dùng ở mỗi phép tổng hợp. Hai chiều phải cùng dùng Status = PAID, cùng kỳ và cùng phiên bản nguồn.

### 12.3. Trạng thái phát hành

- **PASS:** header, split, mapping, kiểu dữ liệu và tổng kiểm soát đều đạt; ngoại lệ không ảnh hưởng KPI hoặc đã được xử lý.
- **PROVISIONAL:** query chạy nhưng còn ngoại lệ chưa ảnh hưởng hoặc chưa xác định đầy đủ; có cảnh báo, chủ xử lý và thời hạn rõ.
- **BLOCK:** thiếu trường khóa/KPI, nguồn sai, số dòng bị nhân/mất không giải thích được, hoặc tổng tiền chưa đối soát.

Không gắn PASS chỉ vì Power Query không báo Error. Một query có thể hoàn tất nhưng đã loại mất dòng, map sai Category hoặc chuyển sai kiểu số.

## 13. Bài tập thực hành

Dùng bộ dữ liệu ở mục 2. Các bài tập độc lập, trừ khi đề bài nói rõ đang dùng cùng một tình huống.

### Bài 1 — Header và schema

Nguồn là Excel Table RawSales với tên cột đã có sẵn. Một CSV khác có dòng đầu chứa tên trường.

1. Với RawSales, có cần Promote Headers không?
2. Với CSV, khi nào cần dùng Use First Row as Headers?
3. Viết bước M để Clean và Trim tên cột.
4. Nếu hai header khác nhau chỉ vì khoảng trắng đầu/cuối, cần kiểm tra gì trước khi rename?

### Bài 2 — Làm sạch văn bản

Một cột Status có các giá trị PAID, " paid ", "PAID" kèm non-breaking space và CANCELLED.

1. Nêu vai trò của Text.Trim, Text.Clean và Text.Replace.
2. Viết hàm NormalizeText giữ null là null, thay ký tự 160, Clean, Trim và gom khoảng trắng liên tiếp.
3. Viết bước đưa Status về chữ hoa.
4. Vì sao không nên dùng Text.Upper cho tất cả cột tên hiển thị?

### Bài 3 — Tách cột ghép

Cho StoreRaw = CN02 | Quận 3 và CategoryRaw = Phu kien > Túi.

1. Xác định hai trường đầu ra từ mỗi cột.
2. Viết M code lấy phần trước và sau delimiter đầu tiên.
3. Nếu StoreRaw chỉ có CN02, cần gắn trạng thái gì?
4. Nếu tên cửa hàng có thể chứa dấu gạch đứng, cần thay đổi thiết kế nguồn như thế nào?

### Bài 4 — Chuẩn hóa Category

Category có các giá trị Thời trang, Thoi trang, Gia dụng, Gia dung, Phụ kiện và Phu kien.

1. Tạo CategoryKey bằng Trim và Upper.
2. Xây bảng CategoryMap có CategoryKey và CategoryCanonical.
3. Dùng NestedJoin kiểu Left Outer để map.
4. Nếu một CategoryKey không có trong mapping, cần xử lý thế nào?
5. Vì sao mapping table cần khóa duy nhất?

### Bài 5 — Chuyển kiểu theo locale

BusinessDate là text dd/MM/yyyy; AmountVND là text như 120.000.

1. Viết phép chuyển ngày theo culture vi-VN.
2. Viết phép chuyển AmountVND thành số nguyên VND.
3. Nếu một dòng có AmountVND = "không rõ", nên trả về 0 hay null?
4. Nêu các cột raw/parsed/status cần giữ để kiểm toán.

### Bài 6 — Đối soát tổng

1. Tính tổng mọi trạng thái và tổng PAID của bộ mẫu.
2. Tính doanh thu PAID theo CN01, CN02, CN03.
3. Tính doanh thu PAID theo Category chuẩn.
4. Vì sao tổng theo chi nhánh và tổng theo Category phải bằng nhau?

### Bài 7 — Phát hiện join nhân dòng

Sau khi join CategoryMap, số dòng tăng từ 10 lên 12; PaidVND tăng từ 1.380.000 lên 1.560.000.

1. Nguyên nhân có thể là gì?
2. Kiểm tra CategoryMap bằng cách nào?
3. Vì sao Table.Distinct không phải cách sửa an toàn nếu hai dòng cùng key có CategoryCanonical khác nhau?
4. Nêu cách ngăn phát hành cho đến khi join được xác minh.

### Bài 8 — Thiết kế luồng refresh

Một thư mục có bốn CSV: ba file dữ liệu của ba cửa hàng và một file có hậu tố Draft. File mới có thêm cột DiscountRate và thay tên header Store thành Branch.

1. Nêu các bước kiểm tra trước Combine.
2. Cập nhật schema/mapping như thế nào?
3. Làm sao phát hiện file Draft bị nhập nhầm?
4. Metadata nào cần ghi sau refresh?
5. Đề xuất điều kiện PASS/PROVISIONAL/BLOCK.

## 14. Gợi ý tự đối chiếu

### Bài 1

- Excel Table RawSales đã có header trong metadata của Table; không Promote lần nữa.
- CSV cần Promote khi dòng đầu thực sự chứa tên trường và connector chưa nhận header.
- Dùng Table.TransformColumnNames(Source, each Text.Trim(Text.Clean(_))).
- Kiểm tra hai cột có cùng ý nghĩa hay không; nếu khác ý nghĩa, rename riêng trước khi mapping.

### Bài 2

- Text.Trim loại khoảng trắng đầu/cuối; Text.Clean loại ký tự điều khiển; Text.Replace thay non-breaking space bằng dấu cách thường.
- Hàm NormalizeText mẫu ở mục 4.2.
- Áp dụng Table.TransformColumns với Text.Upper(NormalizeText(Text.From(_))) cho Status, có kiểm tra null.
- Tên hiển thị có thể cần giữ kiểu chữ thương hiệu/tên riêng; chỉ chuẩn hóa khóa theo quy tắc.

### Bài 3

- StoreRaw tách thành StoreID = CN02 và StoreName = Quận 3.
- CategoryRaw tách thành Category = Phu kien và Subcategory = Túi.
- Thiếu delimiter nên đánh dấu CHECK hoặc MISSING, giữ dòng trong query ngoại lệ.
- Nếu delimiter có thể xuất hiện trong tên, yêu cầu nguồn có cột riêng hoặc cấu trúc quote/escape ổn định.

### Bài 4

- CategoryKey = Text.Upper(Text.Trim([Category])).
- Mapping: THỜI TRANG/THOI TRANG → Thời trang; GIA DỤNG/GIA DUNG → Gia dụng; PHỤ KIỆN/PHU KIEN → Phụ kiện.
- Dùng Table.NestedJoin với JoinKind.LeftOuter và Expand CategoryCanonical.
- Mã không có mapping cần gắn UNMAPPED, gửi chủ danh mục xác nhận; không tự xóa hoặc gán mặc định.
- Khóa trùng có thể làm join một-nhiều và nhân giao dịch/tiền.

### Bài 5

- Dùng Date.FromText(Text.From([BusinessDateRaw]), [Culture="vi-VN"]).
- Dùng Number.FromText(Text.From([AmountVND_Raw]), "vi-VN"), kiểm tra là số nguyên rồi chuyển Int64.Type.
- Giá trị không đọc được phải là null kèm INVALID_OR_MISSING, không đổi thành 0.
- Giữ BusinessDateRaw, BusinessDateParsed/BusinessDate, DateParseStatus; AmountVND_Raw, AmountVNDParsed/AmountVND, AmountParseStatus.

### Bài 6

- Tổng mọi trạng thái = **1.460.000 VND**.
- Tổng PAID = **1.380.000 VND**.
- Chi nhánh: CN01 **440.000**, CN02 **580.000**, CN03 **360.000 VND**.
- Category: Thời trang **460.000**, Gia dụng **720.000**, Phụ kiện **200.000 VND**.
- Cùng một tập 9 giao dịch PAID được phân nhóm theo hai chiều khác nhau nên grand total phải bằng nhau.

### Bài 7

- Có thể CategoryMap chứa nhiều dòng cùng CategoryKey; join làm mỗi giao dịch khớp nhiều dòng và nhân AmountVND.
- Group CategoryMap theo CategoryKey, đếm số dòng; kiểm tra các key có RowCount lớn hơn 1 và nội dung mapping xung đột.
- Table.Distinct có thể giữ tùy ý một dòng, che xung đột mapping.
- Gắn BLOCK, sửa mapping và chạy lại đối soát row count, khóa và tổng tiền trước khi load.

### Bài 8

- Kiểm tra danh sách file, loại Draft theo quy tắc tên/trạng thái, xác nhận ba file đúng kỳ và đúng chủ nguồn.
- Mapping Branch sang StoreID sau khi xác minh ý nghĩa; thêm DiscountRate vào schema nếu cần và xác định kiểu/phạm vi.
- Dùng Source.Name hoặc metadata file để lọc Draft, ghi lại file đã nạp.
- Ghi SourceFile/Batch, SourceCoveredThrough, RefreshCompletedAt, InputRows, CuratedRows, ExceptionRows, PaidVND và QueryVersion.
- PASS khi schema, mapping, kiểu dữ liệu, tổng và coverage đạt; PROVISIONAL khi có ngoại lệ được kiểm soát; BLOCK khi nguồn sai, join nhân dòng hoặc tổng chưa đối soát.

**Ghi nhớ:** Power Query chuẩn hóa dữ liệu tốt khi mỗi bước có mục đích và có thể kiểm tra. Clean/Trim xử lý hình thức; mapping table thống nhất mã nghiệp vụ; split đưa thuộc tính ghép về đúng trường; locale chuyển ngày và tiền đúng kiểu. Giữ dữ liệu raw, ghi lại ngoại lệ và đối soát số dòng cùng tổng tiền trước khi nạp bảng curated vào mô hình BI.


