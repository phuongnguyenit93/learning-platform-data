# Đối chiếu theo nhiều tiêu chí khi một mã xuất hiện ở nhiều chi nhánh

Trong **Business Intelligence (BI)**, dữ liệu từ POS, ERP hoặc các tệp Excel thường chứa những mã như **0007**, **NV05** hoặc **KH102**. Một mã có thể xuất hiện tại nhiều chi nhánh nhưng **không đại diện cho cùng bản ghi danh mục, giá hay trách nhiệm quản lý**. Nếu chỉ dùng mã để tra cứu, Excel có thể lấy dòng đầu tiên tìm thấy, gắn sai đơn giá hoặc nhân bản giao dịch khi ghép bảng.

Ví dụ, **mã hàng 0007** trong một tháng có giá tham chiếu 150.000 VND ở **CN01**, 120.000 VND ở **CN02** và 90.000 VND ở **CN03**. Tra cứu chỉ bằng 0007 sẽ **không đủ thông tin** để biết giá đúng của một giao dịch. Khi bảng giá thay đổi ở tháng sau, còn cần xét **ngày hiệu lực** của dòng tham chiếu.

Bài học thuộc chương **Tra cứu và đối chiếu Excel** của mô-đun **BUSINESS_INTELLIGENCE**. Mục tiêu là thiết kế phép tra cứu và đối soát có thể kiểm chứng để xây báo cáo kinh doanh: định nghĩa khóa ghép **chi nhánh + mã + ngày**, triển khai bằng **COUNTIFS, XLOOKUP nhiều điều kiện, FILTER, SUMIFS** hoặc **Power Query**, phân loại lỗi **không tìm thấy / nhiều kết quả / chênh giá trị**, rồi xác nhận số tiền bảo toàn trước khi đưa vào PivotTable hoặc dashboard Excel, Power BI, Tableau, Looker.

## 1. Vì sao tra cứu một tiêu chí dễ sai?

Giả sử bảng danh mục bảng giá:

| BranchID | LocalSKU | UnitPriceVND |
|---|---|---:|
| CN01 | 0007 | 150.000 |
| CN02 | 0007 | 120.000 |
| CN03 | 0007 | 90.000 |

Với dòng bán **CN02 – mã 0007 – số lượng 3**, giá cần dùng là **120.000 VND** và tiền theo bảng giá là **360.000 VND**.

Công thức tra cứu một điều kiện:

~~~excel
=XLOOKUP([@LocalSKU],tblMap[LocalSKU],tblMap[UnitPriceVND],"NOT_FOUND",0)
~~~

không thể chọn đúng chi nhánh. Nếu dòng CN01 đứng trước, công thức có thể trả **150.000 VND**; tính 3 × 150.000 sẽ thành **450.000 VND**, tức cao hơn giá đúng **90.000 VND**. Nếu sắp lại bảng giá, dòng được trả về cũng có thể thay đổi.

Đây là lỗi **chọn sai bản ghi phù hợp**, không chỉ là lỗi định dạng ô. Thậm chí khi công thức không báo lỗi, kết quả vẫn có thể sai về nghiệp vụ.

### Hai loại trùng mã cần phân biệt

- **Trùng mã hợp lệ giữa chi nhánh:** CN01 và CN02 cùng có 0007, nhưng đó là **hai phạm vi mã khác nhau**. Muốn tra đúng cần thêm BranchID.
- **Trùng bản ghi bất hợp lệ trong cùng phạm vi:** hai dòng giá của **CN02 + 0007** cùng có hiệu lực vào một ngày. Khi đó phép tra cứu **mơ hồ**; không được chọn ngẫu nhiên giá đầu hoặc cuối.

Khi xây hệ thống BI, phải phân biệt “mã xuất hiện nhiều nơi” với “một khóa nghiệp vụ bị trùng không hợp lệ”.

## 2. Chọn đúng khóa tra cứu: mã không đủ, cần phạm vi

Trước khi viết công thức, xác định **một dòng bảng tham chiếu đại diện cho gì**.

| Tình huống | Khóa có thể cần | Vì sao |
|---|---|---|
| Giá sản phẩm theo chi nhánh | BranchID + LocalSKU + thời điểm hiệu lực | Một mã có nhiều giá theo nơi và kỳ |
| Nhân viên theo chi nhánh | BranchID + EmployeeCode | Mã NV05 có thể được tái sử dụng giữa chi nhánh |
| Mã khách của nhiều CRM | SourceSystem + CustomerCode | Hai nguồn có thể cùng mã cho hai khách |
| Chính sách chiết khấu theo kênh | BranchID + SKU + Channel + ngày hiệu lực | Kênh online/đại lý có quy tắc khác |
| Giá trị quy đổi đơn vị | SKU + UnitOfMeasure + ngày hiệu lực | Hộp, chiếc, thùng không cùng đơn vị |

Trong bài, một dòng **bảng giá** đại diện cho **một mã hàng ở một chi nhánh trong một khoảng hiệu lực**:

**Business key + hiệu lực:** (BranchID, LocalSKU, ValidFrom, ValidTo).

Khóa này không có nghĩa cùng một tổ hợp BranchID + LocalSKU chỉ xuất hiện **một lần trong toàn lịch sử**; khi giá đổi, có thể thêm phiên bản với khoảng hiệu lực mới. Nhưng **tại một ngày nghiệp vụ cụ thể**, một tổ hợp BranchID + LocalSKU phải khớp **đúng một** dòng giá nếu bảng giá được kỳ vọng đầy đủ.

### Ghi rõ grain ở hai bảng

- **Bảng giao dịch (fact):** một dòng là **một dòng bán của một đơn** với LineID riêng.
- **Bảng tham chiếu:** một dòng là **một phiên bản giá áp dụng cho một mã hàng tại một chi nhánh**.
- **Kết quả tra cứu:** mỗi LineID phải tìm được **0, 1 hoặc nhiều** dòng tham chiếu để được phân loại; **chỉ trường hợp đúng 1** mới có giá có thể dùng tự động.

Một phép Merge làm **một dòng giao dịch thành hai dòng kết quả** sẽ gây nhân tổng tiền, ngay cả khi mọi giá trị trên từng dòng đều là số hợp lệ.

## 3. Ngữ cảnh dữ liệu thực hành

Dữ liệu tiếp theo là **tình huống giả định cho học tập**, không phải giá niêm yết thật. Các ngày nghiệp vụ theo **Asia/Ho_Chi_Minh**, đơn vị tiền **VND**. Mã hàng **0007, 0012, 9999 phải giữ nguyên dưới dạng Text**; tiền trong cột là giá trị nguyên VND, chưa tính thuế/phí vận chuyển.

**Giả định nghiệp vụ:** giao dịch được thanh toán và không có giảm giá, thuế, phí hay hoàn tiền trong tập mẫu. Vì thế **PaidVND cần bằng Qty × UnitPriceVND của bảng giá chi nhánh có hiệu lực tại ngày bán**. Nếu doanh nghiệp có khuyến mại hoặc giá được chốt theo đơn, phải dùng thêm **DiscountVND, giá giao dịch và chính sách đối chiếu**; không được gọi mọi khác biệt là lỗi khi chưa loại các nguyên nhân hợp lệ.

### 3.1. Bảng tham chiếu tblMap

Các khoảng giá dùng quy tắc **[ValidFrom, ValidTo)**: bao gồm ngày đầu, không bao gồm ngày cuối. Mọi giá trong bảng này đã được giả định **phê duyệt**. Các cột ValidFrom/ValidTo là **Date thật**, không phải Text.

| MapID | BranchID | LocalSKU | ValidFrom | ValidTo (loại trừ) | ProductName | UnitPriceVND |
|---|---|---|---|---|---|---:|
| M01 | CN01 | 0007 | 01/11/2026 | 01/12/2026 | Bình giữ nhiệt | 150.000 |
| M02 | CN02 | 0007 | 01/11/2026 | 01/12/2026 | Bình mini | 120.000 |
| M03 | CN03 | 0007 | 01/11/2026 | 01/12/2026 | Bình nhựa | 90.000 |
| M04 | CN01 | 0012 | 01/11/2026 | 01/12/2026 | Túi vải | 80.000 |
| M05 | CN02 | 0012 | 01/11/2026 | 01/12/2026 | Túi vải | 85.000 |
| M06 | CN03 | 0012 | 01/11/2026 | 01/12/2026 | Túi vải | 80.000 |
| M07 | CN01 | 0007 | 01/12/2026 | 01/01/2027 | Bình giữ nhiệt | 155.000 |
| M08 | CN02 | 0007 | 01/12/2026 | 01/01/2027 | Bình mini | 130.000 |

Tại ngày **05/11**, CN02 + 0007 có giá **120.000**; tại ngày **03/12**, giá **130.000**. Một bảng giá chỉ giữ giá mới nhất cũng **không đủ để đối chiếu lại giao dịch tháng 11**.

Tạo Excel Table tên **tblMap**. Cột MapID là mã bản ghi kỹ thuật, không thay thế điều kiện tra cứu chi nhánh–mã–ngày.

### 3.2. Bảng giao dịch tblSales

| LineID | BusinessDate | BranchID | LocalSKU | Qty | PaidVND |
|---|---|---|---|---:|---:|
| L01 | 05/11/2026 | CN01 | 0007 | 2 | 300.000 |
| L02 | 05/11/2026 | CN02 | 0007 | 3 | 360.000 |
| L03 | 06/11/2026 | CN03 | 0007 | 1 | 90.000 |
| L04 | 06/11/2026 | CN01 | 0012 | 2 | 160.000 |
| L05 | 07/11/2026 | CN02 | 0012 | 1 | 85.000 |
| L06 | 07/11/2026 | CN03 | 0012 | 1 | 80.000 |
| L07 | 03/12/2026 | CN01 | 0007 | 1 | 155.000 |
| L08 | 03/12/2026 | CN02 | 0007 | 2 | 260.000 |
| L09 | 08/11/2026 | CN01 | 9999 | 1 | 40.000 |
| L10 | 08/11/2026 | CN02 | 0012 | 2 | 160.000 |

Tạo Table tên **tblSales**; LineID là khóa dòng duy nhất trong bộ mẫu.

Tổng gốc, **không được mất vì tra cứu**:

- 10 dòng, tổng số lượng = **16 đơn vị**.
- Tổng PaidVND = **1.690.000 VND**.
- CN01 = **655.000 VND**; CN02 = **865.000 VND**; CN03 = **170.000 VND**; tổng ba chi nhánh = **1.690.000 VND**.
- Trong đó **tháng 11 = 1.275.000 VND**, **tháng 12 = 415.000 VND**.

**Hai dòng cần xử lý đặc biệt:**

- **L09:** CN01 + 9999 ngày 08/11 **không có trong bảng giá** → **NO_MATCH**. PaidVND 40.000 vẫn là một dòng nguồn và phải được giữ trong kiểm tra tổng.
- **L10:** CN02 + 0012 ngày 08/11 có giá tham chiếu 85.000, Qty = 2 → **170.000 VND**; nhưng POS ghi PaidVND = 160.000 → **AMOUNT_DIFF = −10.000 VND** (dấu âm theo quy ước Paid − Expected).

Không tự kết luận L10 là gian lận: có thể có giảm giá chưa được đưa vào tập dữ liệu hoặc lỗi ở bảng giá. Phải xác minh với nguồn và quy tắc giao dịch.

## 4. Tổ chức workbook và chuẩn hóa các cột khóa

Một workbook mẫu có thể dùng:

~~~text
01_RawSales            tblSales
02_ReferencePrices     tblMap
03_Reconciliation      tblRecon (một dòng kết quả cho mỗi LineID)
04_Report              KPI, tỷ lệ đối chiếu, ngoại lệ và biểu đồ
05_Metadata            kỳ, nguồn, người phụ trách, mốc cập nhật
~~~

Lớp Raw cần được bảo toàn. Các cột **MatchCount, MatchStatus, RefPriceVND, ExpectedVND, DiffVND, ReconcileStatus** nên được tạo ở **tblRecon** từ dữ liệu giao dịch, không ghi đè nguyên liệu ở tblSales.

### 4.1. Đừng làm mất số 0 đầu

Trong bảng nguồn, **0007** là mã **Text**. Nếu Excel tự chuyển thành 7 rồi lookup với danh mục chứa "0007" thì không khớp, dù người nhìn thấy có thể tưởng hai mã giống nhau.

- Khi nhập CSV, dùng **Data → Get Data / Power Query** và xác định LocalSKU là Text trước khi dữ liệu bị chuyển kiểu không mong muốn.
- Nếu đã mất số 0 và hợp đồng nguồn xác nhận mã **đúng bốn chữ số**, có thể tạo cột chuẩn bằng **=TEXT(A2,"0000")**. Không mặc định mọi SKU đều có độ dài bốn hoặc chỉ gồm chữ số.
- Giữ **LocalSKU gốc** cùng **LocalSKU chuẩn hóa** để có thể truy vết và xử lý trường hợp mã không chuyển đổi được.
- Chuẩn hóa BranchID theo danh mục chi nhánh: CN-01, CN01 hoặc " CN01 " có thể là cùng một nơi, nhưng cần quy tắc chính thức.

### 4.2. Khoảng trắng, ký tự lạ và kiểu ngày

Có thể dùng **TRIM** để loại khoảng trắng thừa; một số tệp chứa non-breaking space (CHAR(160)), có thể làm sạch bằng công thức:

~~~excel
=TRIM(SUBSTITUTE(A2,CHAR(160)," "))
~~~

Phải xác minh tác động của chuyển chữ hoa/thường, chuẩn Unicode và ký tự phân cách lên mã có ý nghĩa nghiệp vụ. Không tự bỏ dấu, gộp tên chi nhánh hoặc cắt bớt mã nếu chưa có quy tắc.

**BusinessDate, ValidFrom, ValidTo đều phải là Date thật**. Khi dữ liệu có thời điểm đến cấp giờ/phút, chuyển sang **timestamp cùng múi giờ chuẩn** và dùng khoảng hiệu lực tương ứng; không thể dùng ngày đơn giản nếu giá đổi giữa ngày.

### 4.3. Khóa ghép bằng nối chuỗi: hữu ích nhưng có giới hạn

Với bảng giá **chỉ áp dụng cho một snapshot không có phiên bản theo thời gian**, có thể tạo:

~~~excel
=[@BranchID]&"|"&[@LocalSKU]
~~~

Ví dụ **CN02|0007**. Công thức dùng trong bảng tblMap và tblSales nếu cần.

**Cảnh báo:** Nếu bảng giá có nhiều phiên bản trong thời gian, **CN02|0007 vẫn xuất hiện nhiều lần**; khóa ghép hai trường chưa đủ để tìm đúng mức giá của ngày bán. Ngoài ra, khi mã có thể chứa ký tự phân cách, nối chuỗi không được chuẩn hóa có nguy cơ va chạm. Trong bài, phương pháp chính là **xét trực tiếp nhiều điều kiện**, không dựa chỉ vào cột khóa nối.

## 5. Bước đầu tiên phải là COUNTIFS: có bao nhiêu dòng phù hợp?

**Không gọi XLOOKUP ngay.** Trước hết, xác minh mỗi giao dịch có **đúng một** mức giá hợp lệ.

Giả sử **tblRecon** đã có các cột **LineID, BusinessDate, BranchID, LocalSKU, Qty, PaidVND** từ tblSales. Tạo cột **MatchCount** bằng:

~~~excel
=COUNTIFS(
  tblMap[BranchID],[@BranchID],
  tblMap[LocalSKU],[@LocalSKU],
  tblMap[ValidFrom],"<="&[@BusinessDate],
  tblMap[ValidTo],">"&[@BusinessDate]
)
~~~

Công thức xét **đồng thời bốn điều kiện**:

1. Cùng BranchID.
2. Cùng LocalSKU.
3. ValidFrom **không sau** ngày giao dịch.
4. ValidTo **sau** ngày giao dịch (ranh giới trên loại trừ).

Kết quả đúng của bộ mẫu: **L01–L08 và L10 có MatchCount = 1; L09 có MatchCount = 0**.

### 5.1. Phân loại rõ ba trạng thái tra cứu

Trong cột **MatchStatus**:

~~~excel
=IF(
  [@MatchCount]=0,
  "NO_MATCH",
  IF([@MatchCount]>1,"AMBIGUOUS","MATCHED")
)
~~~

| MatchCount | MatchStatus | Ý nghĩa | Hành động |
|---:|---|---|---|
| 0 | **NO_MATCH** | Không có giá phù hợp tại chi nhánh và ngày bán | Giữ dòng nguồn, đưa vào danh sách cần bổ sung/kiểm tra |
| 1 | **MATCHED** | Có đúng một bản ghi giá phù hợp | Có thể lấy giá để tính kiểm tra tiếp |
| 2 trở lên | **AMBIGUOUS** | Nhiều bản ghi giá cùng hợp lệ | Chặn chọn tự động, kiểm tra trùng/chéo khoảng hiệu lực |

Đây là nguyên tắc **0–1–n**: không có thì ghi thiếu, đúng một thì tra, nhiều hơn một thì **không được giả vờ đó là một kết quả đúng**.

### 5.2. Ví dụ mơ hồ có thể gây mất tiền

Giả sử một người vô tình thêm bản M09 vào tblMap:

| MapID | BranchID | LocalSKU | ValidFrom | ValidTo | UnitPriceVND |
|---|---|---|---|---|---:|
| M09 | CN02 | 0007 | 01/11/2026 | 01/12/2026 | 125.000 |

Cùng với M02, dòng L02 ngày 05/11 sẽ có **MatchCount = 2**. Nếu chọn M02, giá tham chiếu 120.000; nếu chọn M09, giá 125.000. Với Qty = 3, số tiền theo bảng giá có thể là **360.000 hoặc 375.000 VND**.

Cần hỏi người quản lý danh mục bản nào có thẩm quyền, xác minh ngày hiệu lực rồi **sửa bảng mapping có dấu vết**. Không dùng XLOOKUP để chọn dòng đầu hay MAX để chọn giá cao nhất khi chưa có quy tắc được duyệt.

### 5.3. Kiểm tra trước khi dùng kết quả

Ngoài MatchCount, xác nhận:

- **LineID trong tblSales duy nhất**, không phải hai giao dịch đã bị ghi trùng.
- **BranchID và LocalSKU có kiểu/chuẩn chung** giữa Raw và bảng map.
- **ValidTo > ValidFrom** đối với mọi dòng map.
- Không có hai khoảng hiệu lực chồng lấn của cùng BranchID + LocalSKU.
- Bảng map có bằng chứng được phê duyệt; không lấy bảng nháp.
- Khi có nhiều SourceSystem, khóa cũng bao gồm **nguồn hoặc phạm vi tổ chức** cần thiết.

Một MatchCount = 1 chỉ chứng minh **một dòng khớp với điều kiện**, chưa chứng minh giá đó đúng với hóa đơn hoặc phù hợp chính sách.

## 6. XLOOKUP nhiều điều kiện để lấy giá đúng

Với **Excel có XLOOKUP** (Microsoft 365 hoặc các phiên bản hỗ trợ), có thể kết hợp điều kiện bằng phép nhân các mảng Boolean. Các giá trị TRUE/FALSE trở thành 1/0 trong biểu thức nhân.

Tạo cột **RefPriceVND** trong tblRecon:

~~~excel
=IF(
  [@MatchStatus]<>"MATCHED",
  "",
  XLOOKUP(
    1,
    (tblMap[BranchID]=[@BranchID])*
    (tblMap[LocalSKU]=[@LocalSKU])*
    (tblMap[ValidFrom]<=[@BusinessDate])*
    (tblMap[ValidTo]>[@BusinessDate]),
    tblMap[UnitPriceVND],
    NA(),
    0
  )
)
~~~

Đọc công thức như sau:

- Với dòng không **MATCHED**, trả **chuỗi rỗng** để **không tự tạo giá 0**. Trạng thái NO_MATCH/AMBIGUOUS vẫn hiện ở cột riêng.
- Với dòng MATCHED, chỉ dòng tham chiếu có **đủ mọi điều kiện bằng TRUE** mới có tích bằng 1.
- **XLOOKUP(1, ..., ..., NA(), 0)** tìm kết quả khớp chính xác; NA() báo lỗi nếu dữ liệu đã thay đổi giữa các bước khiến kết quả không còn tồn tại.
- Phải kiểm tra MatchCount **trước**. Nếu có hai dòng cùng khớp, XLOOKUP vẫn có thể trả một dòng đầu tiên và che khuất vấn đề.

**Excel 2019 trở về trước không có XLOOKUP**; có thể dùng INDEX/MATCH nhiều điều kiện theo khả năng phiên bản, Power Query Merge hoặc chuyển tra cứu vào database. Không đổi công thức sang một hàm mà máy người học chưa hỗ trợ.

### 6.1. Lấy thêm tên sản phẩm hoặc mã chuẩn

Cùng logic điều kiện có thể trả về **ProductName** hoặc một **CanonicalProductID** nếu bảng tham chiếu có trường đó. Để tránh mỗi cột tra cứu ra phiên bản khác nhau khi map bị sửa, có thể **xác định đúng MapID một lần**, sau đó tra các thuộc tính bằng MapID duy nhất và xác minh bản ghi không thay đổi trước khi phát hành.

Điều quan trọng là **tất cả trường từ cùng một phiên bản mapping**, không lấy giá từ CN02 nhưng tên hàng từ CN01.

### 6.2. Nếu chỉ cần một snapshot không có lịch sử

Khi bảng map được xác nhận **mỗi BranchID + LocalSKU xuất hiện đúng một lần trong snapshot**, công thức rút gọn có thể là:

~~~excel
=XLOOKUP(
  1,
  (tblMap[BranchID]=[@BranchID])*
  (tblMap[LocalSKU]=[@LocalSKU]),
  tblMap[UnitPriceVND],
  NA(),
  0
)
~~~

**Không dùng bản rút gọn trên tblMap ở mục 3:** CN01 + 0007 có hai bản M01/M07 với ngày hiệu lực khác nhau. Nếu bỏ điều kiện ngày, một giao dịch tháng 12 có thể dùng nhầm giá tháng 11.

## 7. Tính số tiền kỳ vọng và chênh lệch có kiểm soát

Sau khi có MatchStatus và RefPriceVND, tạo:

**ExpectedVND:**

~~~excel
=IF(
  [@MatchStatus]="MATCHED",
  [@Qty]*[@RefPriceVND],
  ""
)
~~~

**DiffVND (PaidVND − ExpectedVND):**

~~~excel
=IF(
  [@MatchStatus]="MATCHED",
  [@PaidVND]-[@ExpectedVND],
  ""
)
~~~

Đối với dòng NO_MATCH/AMBIGUOUS, các ô số tiền kỳ vọng và chênh lệch **được để trống có chủ đích**, không có nghĩa hàng đó có **giá 0 VND** hoặc chênh lệch bằng 0. **PaidVND nguồn luôn được giữ nguyên** để kiểm tra tổng.

Nếu tài liệu nghiệp vụ yêu cầu so sánh với giá sau chiết khấu, thay phép tính kỳ vọng bằng **Qty × RefPriceVND − ApprovedDiscountVND**, đồng thời giữ trường giảm giá có chứng cứ. Trong bộ mẫu không có giảm giá nên phép tính đơn giản ở trên là phù hợp.

### 7.1. Cờ đối soát số tiền

Đặt một ô tham số có tên **ToleranceVND**; trong bài đặt **0 VND** vì dữ liệu là số nguyên và yêu cầu khớp tuyệt đối. Cột **ReconcileStatus**:

~~~excel
=IF(
  [@MatchStatus]<>"MATCHED",
  "NOT_APPLICABLE",
  IF(
    ABS([@DiffVND])<=ToleranceVND,
    "AMOUNT_OK",
    "AMOUNT_DIFF"
  )
)
~~~

**Không chọn ngưỡng sai số tùy tiện để làm mọi dòng thành AMOUNT_OK.** Nếu so các giá trị quy đổi ngoại tệ hoặc làm tròn, ngưỡng chênh cần được chủ KPI phê duyệt, lưu cùng phiên bản chính sách, và thường cần cả mức tuyệt đối lẫn tỷ lệ theo quy mô.

### 7.2. Kết quả từng dòng

| LineID | MatchCount | MatchStatus | RefPriceVND | ExpectedVND | PaidVND | DiffVND | ReconcileStatus |
|---|---:|---|---:|---:|---:|---:|---|
| L01 | 1 | MATCHED | 150.000 | 300.000 | 300.000 | 0 | AMOUNT_OK |
| L02 | 1 | MATCHED | 120.000 | 360.000 | 360.000 | 0 | AMOUNT_OK |
| L03 | 1 | MATCHED | 90.000 | 90.000 | 90.000 | 0 | AMOUNT_OK |
| L04 | 1 | MATCHED | 80.000 | 160.000 | 160.000 | 0 | AMOUNT_OK |
| L05 | 1 | MATCHED | 85.000 | 85.000 | 85.000 | 0 | AMOUNT_OK |
| L06 | 1 | MATCHED | 80.000 | 80.000 | 80.000 | 0 | AMOUNT_OK |
| L07 | 1 | MATCHED | 155.000 | 155.000 | 155.000 | 0 | AMOUNT_OK |
| L08 | 1 | MATCHED | 130.000 | 260.000 | 260.000 | 0 | AMOUNT_OK |
| L09 | 0 | NO_MATCH | — | — | 40.000 | — | NOT_APPLICABLE |
| L10 | 1 | MATCHED | 85.000 | 170.000 | 160.000 | **−10.000** | **AMOUNT_DIFF** |

Dấu **—** biểu thị **chưa tính được**; trong công thức là chuỗi rỗng, không phải số 0. Nếu xuất sang hệ thống khác, nên mang cả **MatchStatus và ReconcileStatus**, tránh trường hợp chỗ nhận tự biến trống thành 0 rồi báo kết quả sai.

### 7.3. Các tổng phải bảo toàn

Theo dữ liệu mẫu:

| Chỉ tiêu | Giá trị |
|---|---:|
| Tổng dòng nguồn | **10** |
| MATCHED | **9** |
| NO_MATCH | **1** |
| AMBIGUOUS | **0** |
| Tổng PaidVND nguồn | **1.690.000 VND** |
| PaidVND thuộc MATCHED | **1.650.000 VND** |
| PaidVND thuộc NO_MATCH | **40.000 VND** |
| ExpectedVND của MATCHED | **1.660.000 VND** |
| Chênh Paid − Expected trên MATCHED | **−10.000 VND** |
| AMOUNT_OK | **8 dòng** |
| AMOUNT_DIFF | **1 dòng (L10)** |

**Hai loại đối soát khác nhau:**

1. **Bảo toàn tiền nguồn:** 1.650.000 + 40.000 = **1.690.000 VND**. Không được loại L09 khỏi tổng gốc vì không có giá tham chiếu.
2. **Khớp với bảng giá cho những dòng đủ điều kiện:** 1.650.000 − 1.660.000 = **−10.000 VND**. Chênh phát sinh từ L10, không phải từ L09.

Một báo cáo chỉ hiển thị các dòng MATCHED mà không nói đã loại 40.000 VND nguồn có thể khiến người dùng tin sai rằng tổng doanh thu chỉ là 1.650.000 VND.

## 8. Dùng SUMIFS và COUNTIFS để đối soát theo từng chi nhánh

Tổng toàn hệ thống có thể khớp trong khi một chi nhánh bị thiếu hoặc lệch tiền. Vì thế cần một **bảng đối soát theo BranchID**, sau đó kiểm tra **grand total**.

### 8.1. Bảng đối soát kỳ vọng

| Chi nhánh | PaidVND từ nguồn | PaidVND MATCHED | PaidVND NO_MATCH | ExpectedVND MATCHED | DiffVND MATCHED |
|---|---:|---:|---:|---:|---:|
| CN01 | 655.000 | 615.000 | 40.000 | 615.000 | 0 |
| CN02 | 865.000 | 865.000 | 0 | 875.000 | **−10.000** |
| CN03 | 170.000 | 170.000 | 0 | 170.000 | 0 |
| **Tổng** | **1.690.000** | **1.650.000** | **40.000** | **1.660.000** | **−10.000** |

Ở CN01, L09 vẫn nằm trong **PaidVND từ nguồn** nhưng chưa có giá tham chiếu. Ở CN02, toàn bộ các dòng có mã tra được, nhưng **L10 chênh 10.000 VND so với bảng giá**. Hai nhóm vấn đề khác nhau, không được cộng chúng thành một con số “lỗi 50.000 VND” mà không nói rõ ý nghĩa.

### 8.2. Công thức tính tổng theo chi nhánh

Giả sử **A6** trên sheet Report chứa **CN01**, các hàng tiếp theo là CN02, CN03.

**Tổng PaidVND nguồn của chi nhánh:**

~~~excel
=SUMIFS(tblRecon[PaidVND],tblRecon[BranchID],$A6)
~~~

**Tiền nguồn có MatchStatus = MATCHED:**

~~~excel
=SUMIFS(
  tblRecon[PaidVND],
  tblRecon[BranchID],$A6,
  tblRecon[MatchStatus],"MATCHED"
)
~~~

**Tiền nguồn chưa tìm được tham chiếu:**

~~~excel
=SUMIFS(
  tblRecon[PaidVND],
  tblRecon[BranchID],$A6,
  tblRecon[MatchStatus],"NO_MATCH"
)
~~~

**Tiền kỳ vọng theo bảng giá với những dòng MATCHED:**

~~~excel
=SUMIFS(
  tblRecon[ExpectedVND],
  tblRecon[BranchID],$A6,
  tblRecon[MatchStatus],"MATCHED"
)
~~~

**Tổng chênh lệch đối chiếu trên tập MATCHED:**

~~~excel
=SUMIFS(
  tblRecon[DiffVND],
  tblRecon[BranchID],$A6,
  tblRecon[MatchStatus],"MATCHED"
)
~~~

Ở bộ mẫu, các cột **ExpectedVND và DiffVND là ô trống** cho NO_MATCH/AMBIGUOUS; các công thức chỉ SUM trong tập MATCHED. Không nên thay ô chưa tra được thành **0 VND** rồi nói tiền bán bằng không.

**Đếm dòng không tìm được:**

~~~excel
=COUNTIF(tblRecon[MatchStatus],"NO_MATCH")
~~~

**Đếm dòng tra cứu mơ hồ:**

~~~excel
=COUNTIF(tblRecon[MatchStatus],"AMBIGUOUS")
~~~

**Đếm dòng tiền chênh lệch:**

~~~excel
=COUNTIF(tblRecon[ReconcileStatus],"AMOUNT_DIFF")
~~~

Trong bộ mẫu ba chỉ số lần lượt là **1, 0, 1**.

### 8.3. Quy tắc đối soát đầy đủ

Một bảng đối soát đúng phải trả lời được:

1. **Nguồn có bao nhiêu dòng và bao nhiêu tiền?** 10 dòng, 1.690.000 VND.
2. **Mỗi dòng được phân loại thế nào?** MATCHED = 9, NO_MATCH = 1, AMBIGUOUS = 0, tổng = 10.
3. **Tiền nguồn được bảo toàn không?** 1.650.000 MATCHED + 40.000 NO_MATCH + 0 AMBIGUOUS = 1.690.000 VND.
4. **Trong tập đủ điều kiện, chênh với tham chiếu bao nhiêu?** −10.000 VND.
5. **Sai lệch nằm ở đâu?** L09 thiếu mã tại CN01; L10 chênh giá tại CN02.
6. **Có đủ điều kiện công bố KPI chính thức không?** Cần chủ nghiệp vụ xác nhận chính sách xử lý ngoại lệ.

**Không chỉ kiểm tra tổng tiền.** Nếu vô tình mất một dòng +100.000 và nhân đôi một dòng +100.000 khác, tổng tiền vẫn có thể bằng nhau trong khi số giao dịch và phân bổ sai. Hãy đối soát thêm **LineID duy nhất, số dòng, số lượng và số tiền theo ngày/chi nhánh/mã**.

## 9. Dùng FILTER để điều tra mọi dòng phù hợp

**XLOOKUP** thường trả một giá trị; khi nghi trùng hoặc cần giải thích lý do, phải xem **toàn bộ các ứng viên tham chiếu**.

Trong **Excel 365 hỗ trợ FILTER**, trên một vùng trống ngoài Excel Table, có thể dùng:

~~~excel
=FILTER(
  tblMap,
  (tblMap[BranchID]="CN02")*
  (tblMap[LocalSKU]="0007")*
  (tblMap[ValidFrom]<=DATE(2026,11,5))*
  (tblMap[ValidTo]>DATE(2026,11,5)),
  "NO_MATCH"
)
~~~

Kết quả hợp lệ là **M02**, giá 120.000 VND. Nếu thêm bản M09 chồng lấn, FILTER trả **cả M02 và M09**, giúp nhìn rõ vì sao MatchCount = 2.

**Cảnh báo:** FILTER là hàm có thể **tràn (spill)** nhiều dòng/cột; không đặt công thức tràn này bên trong một calculated column của Excel Table. Dùng nó trên vùng điều tra riêng hoặc sheet kiểm tra. Khi người dùng thêm/xóa cột trong tblMap, vùng spill cũng có thể đổi kích thước; cần kiểm tra kết quả.

### 9.1. Khả năng tương thích phiên bản Excel

| Công cụ | Tình huống dùng | Điểm cần lưu ý |
|---|---|---|
| **XLOOKUP** | Tìm một giá trị theo nhiều điều kiện | Có ở các phiên bản Excel hỗ trợ XLOOKUP; vẫn phải đếm kết quả trước |
| **FILTER** | Hiển thị tất cả ứng viên/ngoại lệ | Cần Excel hỗ trợ dynamic arrays; kết quả spill |
| **INDEX + MATCH** | Thay thế khi thiếu XLOOKUP | Dạng nhiều điều kiện có thể cần công thức mảng/Ctrl+Shift+Enter trên phiên bản cũ |
| **COUNTIFS** | Đếm số ứng viên và phát hiện trùng | Phù hợp Excel phổ biến; không trả thuộc tính giá |
| **SUMIFS** | Đối soát tổng tiền theo nhiều tiêu chí | Không nên dùng SUMIFS làm lookup đơn giá nếu chưa xác minh chỉ có một giá |
| **Power Query Merge** | Kết nối, làm sạch và đối chiếu nhiều dòng có thể refresh | Cần bảo toàn giao dịch thiếu map và chống nhân dòng |

Ví dụ **INDEX + MATCH nhiều điều kiện** khi cần tra UnitPriceVND trong môi trường hỗ trợ phép toán mảng:

~~~excel
=IF(
  [@MatchCount]<>1,
  "",
  INDEX(
    tblMap[UnitPriceVND],
    MATCH(
      1,
      (tblMap[BranchID]=[@BranchID])*
      (tblMap[LocalSKU]=[@LocalSKU])*
      (tblMap[ValidFrom]<=[@BusinessDate])*
      (tblMap[ValidTo]>[@BusinessDate]),
      0
    )
  )
)
~~~

Đây là **cú pháp minh họa**; một số phiên bản Excel cũ yêu cầu xác nhận công thức mảng bằng **Ctrl+Shift+Enter** hoặc thay bằng một công thức cột phụ được kiểm chứng. Bắt buộc thử trên phiên bản thật của nhóm, không sao chép nguyên công thức rồi kết luận nếu Excel báo lỗi tính năng.

### 9.2. Vì sao SUMIFS không thay XLOOKUP trong mọi trường hợp?

Nếu dùng:

~~~excel
=SUMIFS(
  tblMap[UnitPriceVND],
  tblMap[BranchID],[@BranchID],
  tblMap[LocalSKU],[@LocalSKU]
)
~~~

thì với CN02 + 0007 trong bảng giá lịch sử, SUMIFS có thể **cộng 120.000 và 130.000 thành 250.000 VND**. Đây không phải giá của bất kỳ giao dịch nào.

Ngay cả khi có thêm điều kiện ngày, SUMIFS vẫn sẽ cộng **hai bản tham chiếu chồng lấn** thay vì cảnh báo mơ hồ. Do đó **COUNTIFS xác định 0/1/n trước; XLOOKUP lấy đúng một kết quả sau** là một mô hình an toàn hơn cho thuộc tính như đơn giá, tên danh mục hoặc mã chuẩn.

## 10. Kiểm tra bảng mapping để không trùng khoảng hiệu lực

Kiểm tra giao dịch chỉ phát hiện vấn đề **tại ngày có giao dịch**. Nếu hai bản giá cùng tồn tại trong một khoảng mà chưa có dòng bán nào, lỗi vẫn cần được sửa trước khi kỳ đó phát sinh giao dịch.

Với mỗi dòng trong tblMap, tạo cột **OverlapCount** để đếm số khoảng hiệu lực của **cùng BranchID + LocalSKU** có giao nhau với khoảng hiện tại:

~~~excel
=COUNTIFS(
  tblMap[BranchID],[@BranchID],
  tblMap[LocalSKU],[@LocalSKU],
  tblMap[ValidFrom],"<"&[@ValidTo],
  tblMap[ValidTo],">"&[@ValidFrom]
)
~~~

Vì dòng hiện tại cũng khớp, **OverlapCount hợp lệ thường bằng 1**. Nếu **lớn hơn 1**, có ít nhất hai phiên bản chồng nhau. Cần bổ sung kiểm tra **ValidTo > ValidFrom**, kiểu ngày hợp lệ và phiên bản nguồn đã được duyệt.

Ví dụ hai khoảng:

- M02: **[01/11/2026, 01/12/2026)**.
- M08: **[01/12/2026, 01/01/2027)**.

Hai khoảng **liền nhau nhưng không chồng lấn**: giao dịch 30/11 dùng M02; giao dịch 01/12 dùng M08.

Ngược lại, nếu thêm M09: **[15/11/2026, 15/12/2026)** cho CN02 + 0007, nó chồng với **cả M02 và M08**. Cần xác nhận mốc và quy tắc ưu tiên từ nghiệp vụ, rồi sửa khoảng hoặc bản tham chiếu phù hợp; không sử dụng quy tắc “lấy giá mới nhất” nếu chưa được phê duyệt.

### Kiểm tra mốc biên

| Chi nhánh + mã | Ngày giao dịch | Giá đúng |
|---|---|---:|
| CN02 + 0007 | **30/11/2026** | **120.000 VND** |
| CN02 + 0007 | **01/12/2026** | **130.000 VND** |
| CN01 + 0007 | 30/11/2026 | 150.000 VND |
| CN01 + 0007 | 01/12/2026 | 155.000 VND |

Nếu ai đó dùng điều kiện **BusinessDate <= ValidTo**, ngày 01/12 có thể khớp cả bản tháng 11 và bản tháng 12. Điều kiện đúng trong bài là **BusinessDate < ValidTo**.

## 11. Khi dữ liệu lớn: dùng Power Query để Merge theo nhiều tiêu chí

Với workbook nhận dữ liệu định kỳ, Power Query giúp ghi lại các bước chuẩn hóa, tra cứu và đối soát để **refresh có thể tái lập**.

### 11.1. Chuẩn bị trước khi Merge

1. Nạp tblSales thành query **Sales**, tblMap thành query **Map**.
2. Xác nhận **BranchID, LocalSKU là Text**, các cột ngày là Date, số lượng/tiền là Number phù hợp.
3. Chuẩn hóa mã có dấu cách, số 0 đầu theo hợp đồng, giữ bản gốc.
4. Kiểm tra **LineID duy nhất** ở Sales, **ValidTo > ValidFrom** và **không chồng lấn** ở Map.
5. Xác nhận kỳ bao phủ và phiên bản bảng giá trước khi chạy.

### 11.2. Vì sao không mở rộng bảng nối ngay?

Một **Left Outer Merge** theo hai cột **BranchID + LocalSKU** có thể trả nhiều bản giá của cùng chi nhánh vì các phiên bản tháng 11/12 cùng tồn tại.

Nếu **Expand** các bản rồi **lọc ValidFrom/ValidTo** mà không kiểm soát đúng cách:

- Một giao dịch có thể bị **nhân dòng** khi bảng map chồng khoảng.
- Dòng **không có bản map** có thể bị loại khỏi kết quả nếu bước lọc sau Expand xử lý NULL không đúng.
- Báo cáo chỉ nhìn các dòng còn lại và bỏ mất tiền nguồn chưa tra được.

Một cách kiểm soát là giữ bảng ứng viên **dạng nested table** ở mỗi dòng Sales, lọc điều kiện thời gian bên trong ứng viên, **đếm số dòng hợp lệ trước khi Expand**, và chỉ lấy giá ở các dòng **MatchCount = 1**.

### 11.3. Ví dụ Power Query M (logic cốt lõi)

Giả sử đã có hai query **Sales** và **Map**, ngày đã có kiểu Date:

~~~powerquery
let
    Joined = Table.NestedJoin(
        Sales, {"BranchID", "LocalSKU"},
        Map, {"BranchID", "LocalSKU"},
        "Candidates",
        JoinKind.LeftOuter
    ),
    ValidCandidates = Table.AddColumn(
        Joined,
        "ValidCandidates",
        each
            let eventDate = [BusinessDate]
            in Table.SelectRows(
                [Candidates],
                (r) => r[ValidFrom] <= eventDate
                    and eventDate < r[ValidTo]
            ),
        type table
    ),
    WithCount = Table.AddColumn(
        ValidCandidates,
        "MatchCount",
        each Table.RowCount([ValidCandidates]),
        Int64.Type
    ),
    WithStatus = Table.AddColumn(
        WithCount,
        "MatchStatus",
        each if [MatchCount] = 0 then "NO_MATCH"
             else if [MatchCount] = 1 then "MATCHED"
             else "AMBIGUOUS",
        type text
    )
in
    WithStatus
~~~

Đây là **khung logic cho phần tra cứu**; cần bổ sung cột đơn giá, phép tính ExpectedVND/DiffVND, kiểm tra dữ liệu, xử lý lỗi và bước Load để hoàn thiện pipeline. Đặc biệt:

- Không tự **Expand ValidCandidates** ở dòng MatchCount > 1 rồi đưa vào fact đã công bố.
- Ở dòng MatchCount = 0, giữ nguyên **LineID, BranchID, PaidVND** và trạng thái NO_MATCH.
- Ở dòng MatchCount = 1, có thể lấy giá từ **một** bản hợp lệ rồi tính chênh.
- Sau Merge, đối soát **10 LineID nguồn = 10 LineID ở lớp kết quả** nếu quy trình giữ một dòng cho mỗi giao dịch.
- Nếu ValidTo có thể NULL theo thiết kế thực tế, phải viết quy tắc **khoảng chưa có kết thúc** riêng; mã M ở trên giả định ValidTo luôn có Date như bộ mẫu.

Trong bộ dữ liệu rất lớn, thao tác lọc nested table theo dòng có thể tốn tài nguyên. Cần kiểm tra **query folding, hiệu năng, cardinality và khả năng đẩy phép nối thời gian xuống database**; không mặc định Power Query là nhanh hơn SQL.

## 12. Quản lý ngoại lệ: giữ, cách ly hay chặn báo cáo?

Các trạng thái khác nhau cần cách xử lý khác nhau.

| Trạng thái | Vấn đề | Xử lý khả thi | Có thể tính ExpectedVND tự động? |
|---|---|---|---|
| **MATCHED + AMOUNT_OK** | Map một dòng, tiền khớp | Cho vào tập đối soát đạt | Có |
| **MATCHED + AMOUNT_DIFF** | Map một dòng nhưng tiền lệch | Giữ dòng, điều tra giá/khuyến mại/đổi đơn vị | Có, nhưng chưa coi là đạt |
| **NO_MATCH** | Không có tham chiếu đúng chi nhánh/ngày | Giữ dòng, bổ sung mapping có duyệt hoặc cách ly | Không |
| **AMBIGUOUS** | Có nhiều tham chiếu cùng hợp lệ | Chặn chọn tự động, xác minh version/hiệu lực | Không |
| **INVALID_INPUT** (nếu bổ sung) | Thiếu chi nhánh, mã, ngày, sai kiểu | Chặn lookup, yêu cầu sửa/chuẩn hóa nguồn | Không |

### 12.1. Cách ly ngoại lệ nhưng vẫn bảo toàn tiền

Nếu cần một bảng **ApprovedSales** cho báo cáo chính thức:

- Chỉ cho những dòng đáp ứng điều kiện chất lượng đã duyệt.
- Giữ các dòng còn lại ở **Exceptions**, có LineID, giá trị nguồn, trạng thái và lý do.
- Tổng nguồn phải đối soát: **Raw = Approved + Exceptions** theo số dòng và tiền, nếu hai tập không chồng nhau và bao phủ đầy đủ.
- Dashboard phải hiển thị **giá trị bị treo**, kỳ và ảnh hưởng. Không phát hành “doanh thu toàn bộ” khi đã âm thầm loại một phần tiền nguồn.

Nếu chính sách của tổ chức quy định **không có ngoại lệ trọng yếu mới được chốt**, bộ mẫu vẫn **chưa đủ điều kiện công bố bản chính thức**, vì có một NO_MATCH và một AMOUNT_DIFF. Có thể phát hành bản **sơ bộ** nếu nghiệp vụ cho phép, nhưng phải gắn nhãn và số lượng/giá trị ngoại lệ rõ.

### 12.2. Nếu L10 là giảm giá hợp lệ

Giả sử xác minh hóa đơn cho thấy **L10 có ApprovedDiscountVND = 10.000 VND**, nhưng dữ liệu ban đầu chưa có cột này. Với quy tắc được phê duyệt:

**ExpectedVND = Qty × RefPriceVND − ApprovedDiscountVND**.

Khi đó L10 có ExpectedVND = 2 × 85.000 − 10.000 = **160.000 VND** và DiffVND = **0**. Tuy nhiên điều chỉnh này **không tự chữa NO_MATCH của L09**, và không thay đổi PaidVND nguồn **1.690.000 VND**.

Cần lưu bản gốc, nguồn bằng chứng giảm giá, phiên bản logic và ngày công bố lại. Không sửa bảng giá CN02 + 0012 từ 85.000 xuống 80.000 chỉ để khớp một hóa đơn, vì như vậy có thể làm **các giao dịch khác bị đối chiếu sai**.

### 12.3. Tránh xóa lịch sử mã khi sửa mapping

Khi bổ sung giá cho CN01 + 9999, cần xác minh:

- Mã có thực sự thuộc chi nhánh CN01 không?
- Giá có hiệu lực vào **08/11/2026** không?
- Bản tham chiếu được chủ danh mục phê duyệt chưa?
- Có ảnh hưởng những dòng bán khác trong khoảng hiệu lực không?
- Việc backfill sẽ sửa những kỳ đã công bố nào?

Nếu cập nhật bảng tham chiếu có hiệu lực hồi tố, cần **tính lại các dòng giao dịch trong khoảng bị ảnh hưởng**, kiểm tra không nhân dòng và lưu thay đổi số tiền đối soát trước/sau.

## 13. Kiểm tra thiết kế báo cáo Excel và BI

### 13.1. Trang đối soát tối thiểu

Một trang Report nên có:

~~~text
ĐỐI CHIẾU GIAO DỊCH – BẢNG GIÁ THEO CHI NHÁNH

Kỳ nguồn: 05/11/2026 – 03/12/2026
Múi giờ: Asia/Ho_Chi_Minh (UTC+07)
Đơn vị: VND
Nguồn: POS_A -> tblSales / danh mục giá -> tblMap
Tổng tiền POS:                  1.690.000 VND
Tiền POS đã tra được mã:        1.650.000 VND
Tiền POS chưa tra được mã:         40.000 VND
Tiền kỳ vọng của dòng MATCHED:  1.660.000 VND
Chênh tiền MATCHED:               -10.000 VND

MATCHED: 9 | NO_MATCH: 1 | AMBIGUOUS: 0
AMOUNT_OK: 8 | AMOUNT_DIFF: 1
Trạng thái: CÒN NGOẠI LỆ / CHƯA CHỐT

Refresh thành công: [mốc từ log chạy thật]
Phiên bản mapping: [mã đã được duyệt]
~~~

Các mốc trong ngoặc vuông **không được tự bịa hoặc thay bằng NOW() lúc mở file**. Dữ liệu mẫu không có log refresh thực, nên chúng là chỗ để điền khi triển khai hệ thống.

### 13.2. Biểu đồ hữu ích cho quyết định

- **Thanh ngang theo chi nhánh:** PaidVND nguồn và PaidVND đã tra được, có chú thích phần chưa tra được.
- **Bảng ngoại lệ:** LineID, BranchID, LocalSKU, BusinessDate, PaidVND, MatchStatus, DiffVND, lý do và người xử lý.
- **KPI chất lượng:** số dòng và giá trị NO_MATCH/AMBIGUOUS, số dòng AMOUNT_DIFF, tỷ lệ khớp.
- **Xu hướng theo kỳ:** tỷ lệ tra được mã và số chênh qua các tuần/tháng, nhưng chỉ so cùng phạm vi và kỳ đã hoàn tất.

**Tỷ lệ tra cứu thành công theo dòng** trong mẫu = 9/10 = **90%**. **Tỷ lệ tiền có map trên tổng tiền nguồn** = 1.650.000/1.690.000 × 100% ≈ **97,63%**. Hai chỉ số khác nhau vì L09 nhỏ so với phần còn lại. Cả hai đều **không nói rằng 97,63% tiền đã đối soát khớp**: L10 nằm trong MATCHED nhưng AMOUNT_DIFF.

Nếu cần tỷ lệ đạt cả tra cứu và đối soát theo tiền: tổng PaidVND của 8 dòng AMOUNT_OK là **1.490.000 VND**, tỷ trọng trên nguồn = 1.490.000/1.690.000 ≈ **88,17%**. Phải đặt nhãn **“Tiền giao dịch đạt đối soát / tổng tiền POS”**, tránh gọi chung “tỷ lệ chính xác” khi chưa định nghĩa.

### 13.3. Sử dụng ngoài Excel

- **Power BI:** lấy dataset đã có MatchStatus, ReconcileStatus, PaidVND, ExpectedVND và LineID; tạo measure rõ phạm vi. Không dùng phép JOIN nhiều–nhiều làm nhân PaidVND khi dimension có nhiều version.
- **Tableau:** có thể làm dashboard ngoại lệ theo chi nhánh, nhưng chú ý quan hệ dữ liệu, bộ lọc kỳ và dấu chênh lệch.
- **Looker:** chuẩn hóa tên measure, điều kiện lọc và logic phiên bản mapping ở lớp semantic/warehouse; không tách công thức Excel với logic của dashboard khác.
- **Excel:** giữ bảng nguồn, tham chiếu, tính toán và báo cáo tách trách nhiệm; dùng Table, Power Query và PivotTable có kiểm tra refresh.

Khi tổng tiền báo cáo chỉ có **1.650.000** thay vì **1.690.000**, cần tìm xem có phải các dòng NO_MATCH đã bị loại do INNER JOIN hay bộ lọc hay không, thay vì cho rằng tất cả dữ liệu nguồn đều sai.

## 14. Lỗi thường gặp và cách phòng tránh

| Sai lầm | Dấu hiệu/hậu quả | Cách tránh |
|---|---|---|
| XLOOKUP chỉ theo LocalSKU | CN02 lấy giá CN01 | Thêm BranchID và ngày hiệu lực |
| XLOOKUP lấy giá đầu tiên trong bảng lịch sử | Giao dịch tháng 12 dùng giá tháng 11 | Điều kiện ValidFrom <= date < ValidTo |
| VLOOKUP dùng chế độ gần đúng ngoài ý muốn | Trả bản ghi không trùng khóa | Dùng exact match, kiểm tra khóa và số ứng viên |
| Nối mã bằng chuỗi chưa chuẩn hóa | "0007" khác 7 hoặc mất số 0 | Định kiểu Text và chuẩn hóa theo hợp đồng |
| SUMIFS làm lookup giá khi nhiều bản map | Cộng nhiều đơn giá thành “giá” giả | COUNTIFS kiểm tra 0/1/n trước |
| Có hai khoảng hiệu lực chồng nhau | Một fact khớp hai giá | Kiểm tra OverlapCount trước khi công bố |
| INNER JOIN loại NO_MATCH | Tổng tiền nguồn bị thiếu | Left join, giữ ngoại lệ và đối soát đầy đủ |
| Expand Merge không xét cardinality | Nhân số dòng, nhân doanh thu | Đếm ứng viên, chỉ expand khi một kết quả |
| IFERROR(...,0) không có cờ | Dòng lỗi trông như giao dịch giá 0 | Giữ trạng thái NO_MATCH/AMBIGUOUS/REVIEW |
| Đổi tham chiếu để khớp hóa đơn | Làm sai các giao dịch khác | Xác minh giảm giá, đơn vị, ngày và nguồn |
| Gộp AMOUNT_DIFF với NO_MATCH | Không biết phần nào thiếu map, phần nào sai tiền | Hai loại trạng thái và phép đo riêng |
| Không kiểm tra theo chi nhánh | Sai lệch bù trừ nhau trong tổng | Reconcile theo BranchID, ngày và mã |
| Lấy ngày nạp thay ngày giao dịch | Tra nhầm version giá | Dùng BusinessDate/transaction time theo KPI |
| Công bố bản đối soát khi còn ngoại lệ mà không chú thích | Người xem tưởng số chính thức hoàn toàn đúng | Gắn trạng thái, mức ảnh hưởng và phiên bản |

## 15. Quy trình triển khai từ đầu đến nghiệm thu

1. **Chốt câu hỏi:** đối chiếu mã, đơn giá, số tiền hay danh mục? Thế nào là “khớp” và sai số được phép bao nhiêu?
2. **Chốt grain và khóa:** LineID của giao dịch; BranchID + LocalSKU + ngày hiệu lực cho tham chiếu, thêm SourceSystem khi cần.
3. **Nhận nguồn và lưu bản gốc:** tệp POS, danh mục giá, bảng phê duyệt và phiên bản kỳ.
4. **Chuẩn hóa:** mã Text, dấu cách, kiểu ngày, đơn vị VND, timezone và danh mục chi nhánh.
5. **Kiểm tra bản tham chiếu:** khóa, khoảng hiệu lực, trùng/chéo, nguồn phê duyệt.
6. **Đếm ứng viên:** COUNTIFS hoặc tương đương Power Query theo nhiều tiêu chí.
7. **Lấy đúng một kết quả:** XLOOKUP/FILTER/Power Query; không tự chọn nếu AMBIGUOUS.
8. **Tính và phân loại chênh:** ExpectedVND, DiffVND, ngưỡng và ReconcileStatus.
9. **Đối soát bảo toàn:** Raw = MATCHED + NO_MATCH + AMBIGUOUS; đối soát số dòng, tiền và từng chi nhánh.
10. **Xử lý ngoại lệ:** có chủ sở hữu, bằng chứng, trạng thái, tác động và cách reprocess.
11. **Làm mới báo cáo:** đảm bảo Pivot/cache/semantic dùng phiên bản đã kiểm tra, không phải lần refresh trước.
12. **Nghiệm thu:** người nghiệp vụ xác nhận phạm vi, mức chênh và thông tin công bố; đội dữ liệu xác nhận phép tính, truy vết và mốc nguồn.

### Checklist bàn giao

| Điều kiện | Kỳ vọng trên bộ mẫu |
|---|---|
| Mã giữ nguyên số 0 đầu | 0007, 0012, 9999 là Text |
| Khóa tra cứu đủ phạm vi | BranchID + LocalSKU + ngày hiệu lực |
| Khoảng bảng giá hợp lệ | Không chồng lấn, ValidTo > ValidFrom |
| LineID không nhân dòng | 10 dòng đầu vào, 10 dòng kết quả |
| Kết quả tra cứu | 9 MATCHED, 1 NO_MATCH, 0 AMBIGUOUS |
| Tiền nguồn được bảo toàn | 1.690.000 VND |
| Tiền nguồn MATCHED | 1.650.000 VND |
| Tiền nguồn chưa có map | 40.000 VND |
| Tiền kỳ vọng MATCHED | 1.660.000 VND |
| Tổng chênh trên MATCHED | −10.000 VND |
| Ngoại lệ có chủ sở hữu | L09 cần map; L10 cần xác minh chênh |
| Trạng thái công bố | Chưa chốt nếu chính sách không cho phép ngoại lệ |

## 16. Bài tập thực hành

### Bài 1 — Vì sao không chỉ dùng mã sản phẩm?

Với CN01, CN02, CN03 đều có LocalSKU **0007**, hãy:

1. Viết số tiền kỳ vọng cho **L01, L02, L03**.
2. Nếu dùng XLOOKUP chỉ theo 0007 và bản CN01 đứng đầu, L02 sẽ nhận giá nào? Sai lệch là bao nhiêu so với giá đúng?
3. Nêu bộ trường phải tham gia tra cứu đối với dòng tháng 12.

### Bài 2 — Tính số ứng viên và trạng thái

Dùng tblMap và tblSales ở mục 3:

1. MatchCount của **L02, L07, L09 và L10** là bao nhiêu?
2. MatchStatus tương ứng?
3. Nếu thêm **M09** giống phạm vi CN02 + 0007 cho ngày 05/11 nhưng giá **125.000 VND**, MatchCount của L02 là bao nhiêu?
4. Vì sao không nên để XLOOKUP tự chọn một trong hai giá?

### Bài 3 — Phép tính đối soát và bảo toàn tiền

1. Tính tổng PaidVND từ 10 dòng nguồn.
2. Tính tổng PaidVND MATCHED và NO_MATCH, chứng minh tổng được bảo toàn.
3. Tính ExpectedVND, DiffVND của **L10**.
4. Tính tổng chênh trên tất cả MATCHED.
5. Tách theo **CN01, CN02, CN03** và xác định nơi có NO_MATCH/chênh tiền.

### Bài 4 — Kiểm tra mốc ngày hiệu lực

Giả sử có hai giao dịch mới cùng mã CN02 + 0007, **Qty = 2**, không giảm giá:

- Giao dịch A: **30/11/2026**.
- Giao dịch B: **01/12/2026**.

1. Bản bảng giá nào áp dụng cho từng dòng?
2. ExpectedVND tương ứng?
3. Vì sao ValidTo cần là điều kiện **lớn hơn** ngày giao dịch, không phải lớn hơn hoặc bằng?

### Bài 5 — Viết công thức Excel

Hãy viết các công thức cho:

1. MatchCount bằng COUNTIFS trên BranchID, LocalSKU và khoảng hiệu lực.
2. MatchStatus gồm NO_MATCH, AMBIGUOUS, MATCHED.
3. RefPriceVND bằng XLOOKUP nhiều điều kiện, chỉ khi MatchStatus = MATCHED.
4. ExpectedVND và DiffVND, không coi NO_MATCH là giá 0.
5. Tổng PaidVND của chi nhánh ghi trong Report!A6 và chỉ những dòng MATCHED.

### Bài 6 — Phân biệt lỗi tham chiếu và ưu đãi hợp lệ

Có chứng cứ cho thấy L10 được giảm **10.000 VND** so với giá bảng trong khi trước đó cột giảm giá bị thiếu.

1. Công thức đối soát cần thay đổi như thế nào?
2. L10 còn chênh không?
3. Tổng PaidVND nguồn và trạng thái L09 thay đổi không?
4. Vì sao sửa UnitPriceVND của toàn CN02 + 0012 thành 80.000 VND là không đúng?

### Bài 7 — Chọn Power Query và chính sách công bố

Một nhóm muốn Merge bảng Sales với bảng giá theo LocalSKU rồi Expand toàn bộ, sau đó lọc bằng ngày; dòng không tìm được sẽ bị loại cho báo cáo trông sạch.

1. Có những nguy cơ gì về **nhân dòng, mất tiền và nguồn đối soát**?
2. Hãy mô tả quy trình Left Outer Merge an toàn hơn.
3. Nêu ba KPI chất lượng cần hiện trên dashboard.
4. Khi còn L09 và L10, nhóm có nên coi 1.650.000 VND là **toàn bộ doanh thu** mà không chú thích?

### Gợi ý tự đối chiếu

- **Bài 1:** L01 = 2 × 150.000 = **300.000 VND**; L02 = 3 × 120.000 = **360.000 VND**; L03 = 1 × 90.000 = **90.000 VND**. Tra chỉ theo 0007 có thể lấy giá **150.000**, khiến L02 dự kiến **450.000**, cao hơn **90.000 VND**. Dòng tháng 12 cần BranchID, LocalSKU và BusinessDate nằm trong khoảng hiệu lực.
- **Bài 2:** L02 = 1/MATCHED; L07 = 1/MATCHED; L09 = 0/NO_MATCH; L10 = 1/MATCHED. Thêm M09 chồng lấn làm L02 = 2/AMBIGUOUS. XLOOKUP một kết quả bất kỳ có thể che việc hai bản giá cùng hợp lệ.
- **Bài 3:** PaidVND nguồn = **1.690.000 VND**; MATCHED = **1.650.000**, NO_MATCH = **40.000**, AMBIGUOUS = 0. L10 có giá 85.000, Qty = 2, Expected = **170.000**, Diff = 160.000 − 170.000 = **−10.000 VND**. Tổng Diff MATCHED = −10.000. CN01: nguồn 655.000, match 615.000, NO_MATCH 40.000, chênh 0; CN02: nguồn/match 865.000, Expected 875.000, chênh −10.000; CN03: 170.000, chênh 0.
- **Bài 4:** A ngày 30/11 dùng M02 giá 120.000, Expected **240.000 VND**; B ngày 01/12 dùng M08 giá 130.000, Expected **260.000 VND**. Hai bản liền kề không trùng khi khoảng là **[from, to)**; dùng <= ngày kết thúc sẽ gây khớp cả hai ở ngày 01/12.
- **Bài 5:** Dùng công thức các mục 5, 6, 7 và 8; điều kiện COUNTIFS phải đồng thời khớp chi nhánh, mã, ngày bắt đầu <= ngày bán, ngày kết thúc > ngày bán. Chỉ lấy RefPrice khi MatchCount = 1. Công thức SUMIFS MATCHED tại A6 có mẫu ở mục 8.2.
- **Bài 6:** Expected = **Qty × RefPrice − ApprovedDiscount**. Với ApprovedDiscountVND = 10.000 ở L10, Expected còn 160.000, Diff = 0; PaidVND tổng vẫn 1.690.000, L09 vẫn NO_MATCH 40.000. Đổi giá bảng tham chiếu chung sẽ làm các đơn khác bị kiểm tra theo giá sai.
- **Bài 7:** Merge chỉ theo LocalSKU có thể ghép nhiều chi nhánh, nhiều thời kỳ và nhân PaidVND; lọc sau Expand có thể bỏ dòng NO_MATCH. Nên Left Merge theo BranchID + LocalSKU, lọc ngày trong ứng viên nested, đếm MatchCount, chỉ chọn khi một kết quả, giữ ngoại lệ và đối soát số dòng/tiền. Dashboard cần số NO_MATCH, giá trị chưa map, số AMOUNT_DIFF (có thể thêm tỷ lệ thành công). **1.650.000 VND chỉ là tiền nguồn thuộc MATCHED, không phải toàn bộ nguồn 1.690.000 VND.**

**Ghi nhớ:** Khi một mã xuất hiện ở nhiều chi nhánh hoặc nhiều giai đoạn hiệu lực, **mã đơn lẻ không phải khóa tra cứu đủ**. Bước quan trọng nhất là **định nghĩa phạm vi và kiểm tra 0–1–n ứng viên trước khi lấy giá trị**. Kết hợp **BranchID + LocalSKU + ngày hiệu lực**, giữ nguyên dữ liệu nguồn và phân loại **NO_MATCH, AMBIGUOUS, AMOUNT_DIFF** sẽ giúp workbook Excel kiểm tra được số tiền, giải thích ngoại lệ và cung cấp dữ liệu đáng tin cậy cho báo cáo BI.



