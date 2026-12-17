# Xây dựng bảng chiều khách hàng, sản phẩm, tổ chức và thời gian

Trong **Business Intelligence (BI)**, bảng giao dịch thường cho biết **đã bán bao nhiêu, vào ngày nào, cho ai và tại đơn vị nào**. Muốn người quản lý trả lời các câu hỏi như “Doanh số theo phân khúc khách hàng”, “Nhóm sản phẩm nào tăng trưởng” hay “Chi nhánh nào đóng góp nhiều nhất”, hệ thống cần mô hình dữ liệu hỗ trợ lọc và tổng hợp nhất quán. **Bảng chiều** (*dimension table*) là lớp mô tả các đối tượng dùng để phân tích bảng sự kiện (*fact table*).

Bài học thuộc chương **Mô hình dữ liệu** của module **BUSINESS_INTELLIGENCE**. Phạm vi là xây dựng bốn bảng chiều cốt lõi: **khách hàng, sản phẩm, tổ chức và thời gian**, phục vụ chuẩn hóa KPI, làm bảng tính Excel, mô hình Power BI, Tableau hoặc Looker, kiểm tra số liệu và cập nhật báo cáo định kỳ. Các ví dụ là **dữ liệu giả định phục vụ học tập**; quy tắc phân khúc, phân cấp và ghi nhận doanh thu trong một doanh nghiệp thật phải được chủ sở hữu nghiệp vụ xác nhận.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **grain**, khóa nghiệp vụ và khóa kỹ thuật của một bảng chiều, đồng thời phân biệt bảng chiều với bảng fact.
2. Thiết kế cấu trúc cơ bản của **DimCustomer, DimProduct, DimOrganization và DimDate**.
3. Chọn cách quản lý thuộc tính thay đổi theo thời gian: giữ giá trị mới nhất (*SCD Type 1*) hoặc tạo phiên bản lịch sử (*SCD Type 2*).
4. Gắn đúng phiên bản khách hàng/tổ chức với sự kiện theo ngày nghiệp vụ, tránh nhân dòng khi nối bảng.
5. Kiểm tra tính duy nhất, khóa ngoại, khoảng hiệu lực, độ bao phủ ngày và số tổng đối soát.
6. Tổ chức các bảng chiều dùng chung cho bảng tính và dashboard mà vẫn kiểm soát quyền truy cập và định nghĩa KPI.

## 1. Vai trò của bảng chiều trong mô hình BI

### 1.1. Fact và dimension trả lời những câu hỏi khác nhau

| Thành phần | Dữ liệu thường chứa | Ví dụ |
|---|---|---|
| **Fact** — bảng sự kiện/số đo | Sự kiện nghiệp vụ, khóa liên kết, giá trị có thể tổng hợp theo quy tắc | Dòng bán hàng, số lượng, giá trị bán sau giảm giá |
| **Dimension** — bảng chiều | Thuộc tính mô tả, nhóm phân tích, nhãn hiển thị, lịch sử của thực thể | Khách hàng, sản phẩm, chi nhánh, ngày |
| **Metric/KPI** — định nghĩa chỉ số | Công thức và điều kiện lọc/tổng hợp trên fact hoặc các nguồn liên quan | Doanh số = tổng giá trị dòng bán hợp lệ |

Ví dụ với báo cáo bán hàng, **FactSalesLine** chứa một dòng cho mỗi dòng hàng của đơn. Fact tham chiếu tới khách hàng, sản phẩm, tổ chức và ngày; mỗi dimension mô tả thực thể tương ứng.

~~~mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_SALES_LINE : customer_key
    DIM_PRODUCT ||--o{ FACT_SALES_LINE : product_key
    DIM_ORGANIZATION ||--o{ FACT_SALES_LINE : organization_key
    DIM_DATE ||--o{ FACT_SALES_LINE : date_key
~~~

Cách tổ chức này thường gọi là **mô hình ngôi sao (*star schema*)**. Mỗi bảng chiều nằm phía **một** của quan hệ một-nhiều đến fact; bộ lọc từ chiều xác định các dòng fact được cộng vào KPI.

**Lưu ý:** tên “dimension” không tự bảo đảm dữ liệu đúng mô hình. Nếu DimCustomer có **hai dòng cùng CustomerKey** hoặc một fact khớp nhiều phiên bản khách hàng, tổng số tiền có thể bị nhân. Phải xác minh **khóa duy nhất ở chính grain bảng chiều**.

### 1.2. Quyết định grain trước khi tạo khóa

**Grain** là phát biểu “một dòng biểu diễn điều gì”. Ví dụ:

- **FactSalesLine:** một dòng cho **một dòng hàng** trong đơn đã ghi nhận, định danh bằng nguồn + Order ID + Line No.
- **DimProduct (không lưu lịch sử):** một dòng cho **một SKU** trong phạm vi hệ thống quản trị.
- **DimCustomer SCD Type 2:** một dòng cho **một phiên bản thuộc tính của khách hàng** tại một khoảng hiệu lực.
- **DimOrganization SCD Type 2:** một dòng cho **một phiên bản phân cấp quản lý của đơn vị** tại một khoảng hiệu lực.
- **DimDate:** một dòng cho **một ngày lịch** theo quy ước báo cáo.

Không thể quy định “Customer ID duy nhất trong DimCustomer” nếu cố ý giữ nhiều phiên bản lịch sử của cùng khách. Khi đó **CustomerKey kỹ thuật duy nhất trên từng dòng**, còn Customer ID nghiệp vụ có thể lặp qua các khoảng hiệu lực **không chồng lấn**.

### 1.3. Dimension dùng chung (*conformed dimension*)

Khi nhiều fact như **bán hàng, hoàn tiền, tồn kho** cùng sử dụng một cách phân loại sản phẩm, nên có một **DimProduct dùng chung** với định nghĩa SKU, nhóm sản phẩm và cách lưu lịch sử rõ ràng. Tương tự, các báo cáo theo tổ chức dùng cùng hệ mã chi nhánh và cây phân cấp đã phê duyệt.

Một bảng chiều dùng chung cần thống nhất **khóa, phạm vi, nhãn và quy tắc hiệu lực**; không mặc nhiên có nghĩa mọi fact dùng cùng một cách xác định kỳ hoặc cùng một KPI. Ví dụ, bán hàng theo ngày thanh toán khác hoàn tiền theo ngày xác nhận, dù cùng dùng DimDate.

## 2. Khóa, thuộc tính và quy ước thiết kế chung

### 2.1. Khóa nghiệp vụ và khóa thay thế

| Loại khóa | Đặc điểm | Minh họa |
|---|---|---|
| **Business/natural key** | Mã định danh ở nghiệp vụ hoặc hệ nguồn | Customer ID = C10, SKU = P01, Branch Code = B01 |
| **Composite business key** | Ghép thêm nguồn/phạm vi khi mã có thể trùng | Source System + Customer ID |
| **Surrogate key** | Mã kỹ thuật cho một dòng dimension cụ thể | CustomerKey = 501 hoặc 742 |
| **Foreign key trên fact** | Tham chiếu đúng một dòng dimension | FactSalesLine.CustomerKey = 501 |
| **Date key** | Khóa ổn định của một ngày | DateKey = 20260509 |

Không dùng **tên khách hàng, tên sản phẩm, tên chi nhánh** làm khóa vì có thể trùng, sai chính tả hoặc đổi tên. Mã SKU cũng không luôn là khóa toàn cục khi nhiều hệ thống cùng có SKU “P01”; nếu gộp nguồn phải quyết định phạm vi khóa và có bảng đối chiếu mã.

Một surrogate key có thể được tạo bằng số nguyên trong kho dữ liệu; **không gán ý nghĩa nghiệp vụ cho bản thân số đó**. Với SCD Type 2, một Business Key có thể trỏ đến nhiều Surrogate Key theo thời gian.

### 2.2. Thuộc tính theo nhóm chức năng

Một dimension thường có:

1. **Định danh:** khóa kỹ thuật, khóa nghiệp vụ, hệ nguồn, mã ánh xạ.
2. **Nhãn:** tên hiển thị, tên rút gọn, tên chuẩn hóa.
3. **Phân nhóm:** phân khúc khách, ngành hàng, cấp tổ chức, kỳ tháng/quý.
4. **Thời gian hiệu lực:** valid_from, valid_to, is_current nếu dùng SCD2.
5. **Dấu vết dữ liệu:** nguồn cập nhật, thời điểm tải, version thay đổi.

**IsCurrent** chỉ là cờ giúp tra cứu phiên bản hiện hành; điều kiện xác định lịch sử vẫn phải dựa vào **khoảng hiệu lực** khi báo cáo cần “đặc tính tại lúc giao dịch”. Tất cả timestamp phải thống nhất múi giờ và ý nghĩa thời điểm.

### 2.3. Thành viên chưa xác định

Trong thực tế, fact có thể đến trước khi thông tin khách hàng hoặc sản phẩm đã đồng bộ. Cần một quy tắc rõ:

- **Unknown/Chưa xác định:** nguồn chưa thể ánh xạ khóa.
- **Not applicable/Không áp dụng:** sự kiện hợp lệ nhưng chiều không phù hợp.
- **Missing/error:** khóa bắt buộc có lỗi, cần điều tra hoặc chặn phát hành.

Có thể tạo **một dòng dimension kỹ thuật** như CustomerKey = 0, nhãn “Chưa xác định”, để giữ số liệu fact không bị mất vì inner join. Tuy nhiên phải đo **tỷ lệ dòng chưa ánh xạ**; không dùng dòng Unknown để che lỗi nguồn kéo dài. Key 0 là quy ước minh họa, không bắt buộc trong mọi công cụ.

## 3. Xây dựng DimCustomer — bảng chiều khách hàng

### 3.1. Chọn grain và thuộc tính đúng mục tiêu

Một thiết kế cơ bản:

| Trường | Mục đích |
|---|---|
| **CustomerKey** | Surrogate key duy nhất cho **dòng phiên bản** |
| **CustomerID** | Business key ổn định trong hệ nguồn hoặc mã khách hợp nhất |
| **SourceSystem** | Nguồn phát sinh mã nếu gộp nhiều hệ |
| **CustomerSegment** | Phân khúc được phê duyệt: Standard, Premium… |
| **CustomerType** | Cá nhân/doanh nghiệp hoặc nhóm nghiệp vụ có định nghĩa |
| **AcquisitionChannel** | Kênh thu hút ban đầu nếu có định nghĩa và dữ liệu tin cậy |
| **RegionCode** | Mã địa bàn phục vụ phân nhóm khi được phép |
| **ValidFrom / ValidTo** | Khoảng hiệu lực của phiên bản, nếu dùng SCD2 |
| **IsCurrent** | Cờ phiên bản hiện hành |
| **SourceUpdatedAt** | Thời điểm nguồn thay đổi, phục vụ điều tra |

Không đưa email, số điện thoại, địa chỉ cụ thể hoặc mã định danh nhạy cảm vào mọi bảng chiều phục vụ dashboard chỉ vì nguồn có sẵn. Chỉ lưu trường cần thiết, theo quyền truy cập và chính sách bảo vệ dữ liệu.

**Cần làm rõ định nghĩa “khách hàng”.** Một người có nhiều tài khoản, khách vãng lai không có ID, khách sáp nhập tài khoản hoặc CRM và ứng dụng dùng mã khác nhau sẽ ảnh hưởng trực tiếp đến chỉ số **khách hàng duy nhất**. Tạo CustomerKey không tự giải quyết được bài toán nhận dạng trùng người.

### 3.2. Chọn cách lưu lịch sử phân khúc

Hai lựa chọn thường gặp:

- **SCD Type 1:** ghi đè thuộc tính cũ, phù hợp sửa lỗi chính tả hoặc khi chỉ cần trạng thái hiện tại; **không** tái hiện được phân khúc lịch sử từ riêng bảng này.
- **SCD Type 2:** tạo phiên bản mới khi thuộc tính được chọn thay đổi, giữ mỗi phiên bản cùng khoảng hiệu lực; phù hợp báo cáo “doanh số theo phân khúc **tại lúc bán**”.

Ví dụ giả định khách C10 chuyển từ Standard sang Premium tại ngày **10/05/2026**:

| CustomerKey | CustomerID | Segment | ValidFrom | ValidTo | IsCurrent |
|---:|---|---|---|---|---|
| **501** | C10 | Standard | 01/01/2026 | 10/05/2026 | No |
| **742** | C10 | Premium | 10/05/2026 | 31/12/9999 | Yes |
| **640** | C20 | Standard | 01/01/2026 | 31/12/9999 | Yes |

Quy ước **khoảng nửa mở [ValidFrom, ValidTo)**: tại ngày 09/05, C10 thuộc dòng 501; từ **10/05**, C10 thuộc dòng 742. Ngày kết thúc trong bảng chỉ là **mốc loại trừ**, không phải ngày cuối cùng phiên bản cũ còn hiệu lực.

**Không được nối fact lịch sử chỉ với dòng IsCurrent = Yes** khi muốn xem phân khúc lúc giao dịch: điều đó sẽ phân loại lại mọi đơn cũ của C10 thành Premium. Ngược lại, nếu yêu cầu là “xem toàn bộ doanh số lịch sử theo phân khúc hiện tại”, phải định nghĩa một phép phân tích riêng dùng trạng thái hiện tại, ghi nhãn rõ.

### 3.3. Quy tắc cập nhật DimCustomer

1. Chuẩn hóa Business Key, nguồn và thuộc tính phân khúc.
2. So sánh với phiên bản hiện hành của cùng Business Key.
3. Nếu chỉ đổi thuộc tính Type 1, cập nhật tại nơi quản lý theo chính sách đã phê duyệt.
4. Nếu đổi thuộc tính Type 2, **đóng** dòng hiện hành tại thời điểm hiệu lực và **mở** dòng mới từ chính thời điểm đó.
5. Đảm bảo không có hai phiên bản cùng hiệu lực cho một khách ở bất kỳ thời điểm nào.
6. Đối với fact đến trễ, tra lại phiên bản **đúng thời điểm giao dịch**; không dùng phiên bản mới nhất.
7. Lưu nguồn, thời điểm nhận thay đổi và khả năng xử lý **thay đổi được thông báo muộn/hồi tố**.

Nếu phân khúc được tính lại từ lịch sử mua hàng, cần biết quy tắc thời điểm tính và mốc dữ liệu; không được tự coi một phân khúc tính hôm nay là phân khúc mà doanh nghiệp **đã biết ở quá khứ**. Bài toán phân biệt thời gian có hiệu lực và thời gian hệ thống ghi nhận có thể cần lịch sử hai trục (*bitemporal*) nếu yêu cầu audit cao.

## 4. Xây dựng DimProduct — bảng chiều sản phẩm

### 4.1. Phân biệt sản phẩm, biến thể và SKU

Trong bán lẻ, một “sản phẩm” có thể có nhiều biến thể kích cỡ, màu sắc; SKU thường là đơn vị bán/tồn kho cụ thể. Trước khi tạo DimProduct, cần chốt:

- **Grain:** một dòng cho **SKU**, cho mã sản phẩm gốc hay cho từng phiên bản SKU?
- **Business Key:** SKU có tái sử dụng hoặc trùng giữa hệ thống/công ty không?
- **Nhóm ngành hàng:** Category/Subcategory do ai quản lý, có lưu lịch sử không?
- **Quy cách:** đơn vị tính, đóng gói, trạng thái hoạt động.
- **Đặc tính nhạy theo thời gian:** tên, thương hiệu, nhà cung cấp, phân loại, giá niêm yết.

Ví dụ trường:

| Trường | Vai trò |
|---|---|
| **ProductKey** | Khóa kỹ thuật của dòng sản phẩm/phiên bản |
| **SKU / SourceSystem** | Khóa nghiệp vụ và phạm vi mã |
| **ProductName** | Tên hiển thị |
| **Category / Subcategory** | Phân cấp ngành hàng |
| **Brand / Unit** | Thuộc tính phân tích nếu có dữ liệu tin cậy |
| **ProductStatus** | Đang bán, ngừng bán… |
| **ValidFrom / ValidTo** | Lịch sử phân loại khi áp dụng SCD2 |
| **IsCurrent** | Phiên bản hiện hành |

Đừng tự đưa **giá bán thực tế** vào một cột hiện hành của DimProduct rồi dùng để tính doanh thu lịch sử. Giá giao dịch, giảm giá và số lượng thường thuộc **fact dòng bán**; giá danh mục có hiệu lực theo ngày có thể nằm ở bảng giá hoặc dimension phiên bản riêng, tùy mô hình.

### 4.2. Khi ngành hàng thay đổi

Giả sử SKU P01 trước đây ở “Trang phục thể thao”, sau đó chuyển sang “Đồ tập”. Nếu dùng **Type 1**, báo cáo lịch sử sẽ được phân loại lại theo danh mục mới. Nếu báo cáo yêu cầu **ngành hàng tại thời điểm bán**, dùng **Type 2** hoặc cơ chế ánh xạ theo kỳ có kiểm soát. Cần quyết định với chủ sở hữu taxonomy sản phẩm và ghi chính sách so sánh.

Không phải mọi thay đổi đều cần tạo phiên bản: sửa lỗi dấu câu ở tên sản phẩm có thể là Type 1; thay đổi ngành hàng ảnh hưởng KPI lịch sử có thể là Type 2. Tránh tạo hàng loạt phiên bản cho các trường vận hành cập nhật liên tục nhưng không có ý nghĩa phân tích.

### 4.3. Ví dụ DimProduct không đổi trong kỳ thực hành

| ProductKey | SKU | ProductName | Category |
|---:|---|---|---|
| **101** | P01 | Áo thể thao | Trang phục |
| **102** | P02 | Bình nước | Phụ kiện |

Đây là hai SKU riêng, mỗi SKU có một dòng tại thời điểm minh họa. Nếu sau này thay đổi phân loại, phải chốt cách cập nhật lịch sử trước khi đưa số liệu theo Category lên dashboard.

## 5. Xây dựng DimOrganization — bảng chiều tổ chức

### 5.1. Đơn vị tổ chức có nhiều cấp và thay đổi

Một báo cáo điều hành thường cần lọc **Công ty → Vùng → Chi nhánh → Bộ phận**. Khi thiết kế, phải phân biệt:

- **Đơn vị thực:** chi nhánh, cửa hàng, pháp nhân, đội nhóm.
- **Cấp quản lý:** vùng hoặc phòng ban chịu trách nhiệm ở thời điểm nào.
- **Vai trò theo giao dịch:** chi nhánh bán hàng, nơi giao hàng, bộ phận sở hữu khách hàng… có thể khác nhau.
- **Hiệu lực tổ chức:** thay đổi cây quản lý, sáp nhập hoặc chuyển chi nhánh từ vùng này sang vùng khác.
- **Quyền truy cập:** ai được xem dữ liệu ở cấp chi nhánh/vùng, áp dụng theo tổ chức **hiện tại hay lịch sử**?

Một bảng chiều đơn giản có thể chứa OrganizationKey, BranchCode, BranchName, RegionCode, RegionName, ParentOrgCode, OrganizationLevel, ValidFrom, ValidTo và IsCurrent.

Nếu tổ chức có nhiều cấp thay đổi thất thường, không phải luôn có thể nhét mọi cấp vào các cột Level1–Level5 cố định. Có thể cần **bảng ánh xạ cây tổ chức theo phiên bản**, đường dẫn tổ chức hoặc bridge quan hệ cấp trên-cấp dưới, kèm điều kiện thời gian hiệu lực.

### 5.2. Tổ chức theo lịch sử và theo hiện trạng

Giả sử chi nhánh B01 không đổi địa chỉ nhưng **được chuyển quản lý từ vùng Bắc sang vùng Trung** vào **11/05/2026**. Thiết kế SCD2:

| OrganizationKey | BranchCode | BranchName | ManagingRegion | ValidFrom | ValidTo |
|---:|---|---|---|---|---|
| **201** | B01 | Chi nhánh 01 | Bắc | 01/01/2026 | 11/05/2026 |
| **301** | B01 | Chi nhánh 01 | Trung | 11/05/2026 | 31/12/9999 |
| **202** | B02 | Chi nhánh 02 | Nam | 01/01/2026 | 31/12/9999 |

Doanh số của B01 ngày **09/05** phải được quy về **Bắc** nếu báo cáo dùng cấu trúc tổ chức **tại thời điểm bán**. Doanh số B01 ngày **12/05** thuộc **Trung** theo cùng quy tắc. Nếu lãnh đạo muốn đánh giá tất cả doanh số lịch sử theo cơ cấu **đang quản lý hôm nay**, phải tạo cách xem theo tổ chức hiện tại riêng và ghi rõ định nghĩa.

**Phân quyền không đồng nghĩa với phân nhóm lịch sử.** Người quản lý vùng hiện tại có được thấy doanh số cũ của chi nhánh vừa chuyển vùng hay không là quyết định của chính sách truy cập, không tự suy từ join SCD2.

### 5.3. Rủi ro mã tổ chức và liên kết nhiều-nhiều

Một chi nhánh có thể đồng thời phục vụ nhiều nhóm kinh doanh; một giao dịch có thể được phân bổ cho nhiều bộ phận. Nếu không có quy tắc phân bổ, nối một fact với nhiều dòng tổ chức sẽ **nhân doanh số**. Khi thực sự cần quan hệ nhiều-nhiều, có thể dùng **bridge** với trọng số phân bổ có hiệu lực và kiểm tra tổng trọng số, hoặc thiết kế fact theo từng phần phân bổ. Không tự tạo trọng số bằng nhau khi nghiệp vụ chưa phê duyệt.

## 6. Xây dựng DimDate — bảng chiều thời gian

### 6.1. Một dòng cho một ngày lịch

DimDate thường được tạo chủ động từ **lịch liên tục** đủ phủ dữ liệu quá khứ và kỳ dự kiến, kể cả những ngày không có giao dịch. Những trường cơ bản:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| **DateKey** | 20260509 | Khóa ngày dạng số theo quy ước YYYYMMDD |
| **FullDate** | 09/05/2026 | Ngày lịch chuẩn |
| **Year / Quarter / Month** | 2026 / 2 / 5 | Gom nhóm theo năm, quý, tháng |
| **YearMonth** | 2026-05 | Sắp xếp tháng qua nhiều năm |
| **DayOfMonth** | 9 | Phân tích ngày trong tháng |
| **WeekdayNumber** | Theo quy ước 1–7 | Tách ngày làm việc/nghỉ theo quy tắc |
| **ISOWeek / ISOWeekYear** | Theo lịch ISO | Tổng hợp tuần không lẫn năm tại ranh giới |
| **IsBusinessDay** | Theo lịch doanh nghiệp đã phê duyệt | So số ngày làm việc |
| **FiscalPeriod** | Theo lịch tài chính đã phê duyệt | Báo cáo tài chính/điều hành nếu khác lịch thường |

**Không tự giả định** tuần bắt đầu Chủ nhật hay Thứ hai, hoặc năm tài chính bắt đầu tháng Một. Chính sách lịch, ngày nghỉ và tuần/quý tài chính phải được chủ sở hữu nghiệp vụ xác nhận. Nếu không có lịch tài chính riêng, chỉ dùng trường lịch thường.

DimDate có một dòng **09/05/2026** và một dòng **12/05/2026**, dù có thể có nhiều giao dịch cùng ngày. Cột DateKey phải duy nhất; FullDate cũng không được lặp tại grain một ngày.

### 6.2. DateKey và nhiều vai trò ngày

Một fact đơn hàng có thể có OrderDate, PaidDate, ShippedDate, ReturnedDate. Mỗi cột ngày đại diện cho **câu hỏi khác nhau**.

- **Ngày đặt:** số đơn được tạo.
- **Ngày thanh toán:** doanh số theo kỳ thanh toán.
- **Ngày giao:** tốc độ thực hiện và tỷ lệ giao đúng hẹn.
- **Ngày hoàn:** số khoản hoàn được xác nhận trong kỳ hoàn.

Có thể tái sử dụng DimDate như **role-playing dimension** bằng nhiều liên kết có vai trò rõ ràng. Trong Power BI, nếu chỉ cho một quan hệ ngày hoạt động mặc định giữa cùng hai bảng, measure muốn dùng ngày khác cần quan hệ/vận dụng DAX thích hợp, hoặc sử dụng các bản sao role-playing Date tách biệt. Không dùng một bộ lọc ngày mơ hồ để coi bốn KPI có cùng định nghĩa kỳ.

### 6.3. Thời gian kỹ thuật khác ngày kinh doanh

Sự kiện lúc 23:30 UTC có thể thuộc **ngày kế tiếp** ở múi giờ Asia/Ho_Chi_Minh. Vì vậy cần xác định cột ngày nghiệp vụ **sau khi quy đổi timezone** theo định nghĩa KPI trước khi tra DimDate. Không lấy ngày của ingestion hoặc ngày máy chủ thay cho ngày kinh doanh mà không có quy tắc rõ.

Với báo cáo theo giờ/phút, cần thêm dimension hoặc thuộc tính thời điểm phù hợp. **DimDate một dòng/ngày không đủ** để phân tích khung giờ 15 phút.

## 7. Quy trình dựng bốn bảng chiều và liên kết fact

### 7.1. Các bước triển khai

1. **Chốt câu hỏi/KPI**: doanh số theo phân khúc tại lúc bán hay theo phân khúc hiện tại? Doanh số theo vùng tại thời điểm bán hay vùng quản lý hiện nay?
2. **Chốt grain fact**: ví dụ một dòng bán hàng, khóa tự nhiên là source + Order ID + Line No.
3. **Lập bảng mapping nguồn**: Customer ID, SKU, mã chi nhánh, ngày nghiệp vụ; xử lý mã trùng giữa hệ thống.
4. **Tạo DimDate**: ngày liên tục trong phạm vi cần so sánh, quy tắc lịch và sắp xếp.
5. **Tạo các dimension nghiệp vụ**: chuẩn hóa thuộc tính khách hàng, sản phẩm, tổ chức; áp dụng Type 1/Type 2 theo từng trường đã được phê duyệt.
6. **Nạp fact và resolve surrogate key**: tìm đúng bản dimension theo Business Key và thời điểm hiệu lực của giao dịch.
7. **Xử lý ngoại lệ**: chưa có mã, fact đến trước dimension, khoảng hiệu lực trống/chồng nhau, mã cũ đổi tên, sự kiện cập nhật hồi tố.
8. **Kiểm tra đối soát**: không nhân dòng, tổng đo được giữ nguyên, khóa fact có dòng dimension tương ứng, mọi kỳ lịch có trong DimDate.
9. **Phát hành lớp mô hình**: tạo measure, thử các bộ lọc, quyền, làm mới và nhật ký thay đổi cho Excel/Power BI/Tableau/Looker.

### 7.2. Tra surrogate key theo ngày hiệu lực

Với một sự kiện bán có Customer ID = C10, SaleDate = 09/05/2026, tra phiên bản khách hàng chứa thời điểm đó theo **[ValidFrom, ValidTo)**. Không đơn giản chọn bản mới nhất.

SQL minh họa cho bảng nguồn đã chuẩn hóa; kiểu dữ liệu và cú pháp có thể khác giữa hệ quản trị:

~~~sql
SELECT
    s.order_id,
    s.line_no,
    c.customer_key,
    p.product_key,
    o.organization_key,
    d.date_key,
    s.quantity,
    s.sales_after_discount
FROM stg_sales_line AS s
LEFT JOIN dim_customer AS c
    ON s.customer_id = c.customer_id
   AND s.sale_date >= c.valid_from
   AND s.sale_date <  c.valid_to
LEFT JOIN dim_product AS p
    ON s.sku = p.sku
LEFT JOIN dim_organization AS o
    ON s.branch_code = o.branch_code
   AND s.sale_date >= o.valid_from
   AND s.sale_date <  o.valid_to
LEFT JOIN dim_date AS d
    ON s.sale_date = d.full_date;
~~~

Truy vấn này giả định **DimProduct có đúng một dòng mỗi SKU**, và mỗi Customer ID/Branch Code trong phạm vi này có tối đa một phiên bản hiệu lực tại một ngày. Khi dùng nhiều hệ nguồn, phải đưa **SourceSystem** và quy tắc ánh xạ vào điều kiện join. Nếu DimProduct cũng là SCD2, cần bổ sung điều kiện hiệu lực tương tự.

**Điều kiện an toàn:** với mỗi dòng staging, join phải tìm **đúng một dòng** ở mỗi dimension bắt buộc hoặc gán đúng hàng Unknown theo chính sách. Nếu tìm **hai dòng**, dữ liệu dimension có lỗi chồng lấn; nếu tìm **không dòng**, cần phân loại thiếu mapping, khoảng hiệu lực, dữ liệu đến trễ hoặc lỗi. Không âm thầm bỏ dòng bằng inner join.

### 7.3. Fact nên lưu gì?

| Trường FactSalesLine | Vai trò |
|---|---|
| **OrderID + LineNo (+ SourceSystem)** | Khóa định danh sự kiện ở grain dòng bán |
| **CustomerKey** | Khóa ngoại đúng phiên bản DimCustomer |
| **ProductKey** | Khóa ngoại DimProduct |
| **OrganizationKey** | Khóa ngoại đúng phiên bản DimOrganization |
| **DateKey** | Khóa ngày nghiệp vụ đã chuẩn hóa |
| **Quantity** | Số lượng ở dòng bán |
| **SalesAfterDiscount** | Giá trị bán sau giảm giá của dòng, trước hoàn/thuế/phí theo quy ước ví dụ |

Không đưa toàn bộ thuộc tính miêu tả lặp vào mỗi dòng fact khi đã có dimension quản trị được. Nhưng cũng không tự loại bỏ mọi thuộc tính fact: mã giao dịch dạng **degenerate dimension** như OrderID vẫn có ích để truy vết nếu không cần một bảng chiều đơn hàng riêng.

## 8. Tình huống thực hành xuyên suốt: bốn dimension và ba dòng bán

### 8.1. Giả định chung

Một hệ thống bán hàng ghi nhận **ba dòng bán** thuộc ngày 09 và 12 tháng 5 năm 2026. Mỗi dòng có giá trị đã trừ giảm giá; **chưa xét hoàn tiền, thuế, vận chuyển hoặc tỷ giá**. Các mã Customer ID, SKU và Branch Code đã được chuẩn hóa trong một hệ nguồn và không có dòng trùng.

**DimCustomer** có các phiên bản:

| CustomerKey | CustomerID | Segment | Khoảng hiệu lực |
|---:|---|---|---|
| **501** | C10 | Standard | 01/01/2026 đến trước 10/05/2026 |
| **742** | C10 | Premium | Từ 10/05/2026 |
| **640** | C20 | Standard | Từ 01/01/2026 |

**DimProduct**:

| ProductKey | SKU | Category |
|---:|---|---|
| **101** | P01 | Trang phục |
| **102** | P02 | Phụ kiện |

**DimOrganization**:

| OrganizationKey | BranchCode | Vùng quản lý | Khoảng hiệu lực |
|---:|---|---|---|
| **201** | B01 | Bắc | 01/01/2026 đến trước 11/05/2026 |
| **301** | B01 | Trung | Từ 11/05/2026 |
| **202** | B02 | Nam | Từ 01/01/2026 |

**DimDate** gồm lịch đầy đủ; trong bộ dữ liệu bán hàng chỉ xuất hiện hai khóa:

| DateKey | FullDate | YearMonth |
|---:|---|---|
| **20260509** | 09/05/2026 | 2026-05 |
| **20260512** | 12/05/2026 | 2026-05 |

### 8.2. Nguồn bán hàng và fact đã resolve

| Order ID | Line No | Ngày bán | Customer ID | SKU | Branch Code | Số lượng | Giá trị sau giảm giá (VND) |
|---|---:|---|---|---|---|---:|---:|
| **O100** | 1 | 09/05/2026 | C10 | P01 | B01 | 2 | **400.000** |
| **O101** | 1 | 12/05/2026 | C10 | P02 | B01 | 1 | **300.000** |
| **O102** | 1 | 12/05/2026 | C20 | P01 | B02 | 1 | **200.000** |

Khi nạp FactSalesLine, kết quả khóa ngoại **đúng lịch sử**:

| Order ID | DateKey | CustomerKey | ProductKey | OrganizationKey | Số lượng | Giá trị (VND) |
|---|---:|---:|---:|---:|---:|---:|
| O100 | 20260509 | **501** | **101** | **201** | 2 | 400.000 |
| O101 | 20260512 | **742** | **102** | **301** | 1 | 300.000 |
| O102 | 20260512 | **640** | **101** | **202** | 1 | 200.000 |
| **Tổng** | | | | | **4** | **900.000** |

Ví dụ gồm **3 dòng bán, 3 đơn, tổng 4 đơn vị hàng thuộc 2 SKU và giá trị bán sau giảm giá 900.000 VND**. Vì mỗi đơn chỉ có một dòng trong bộ mẫu, số dòng và số đơn cùng bằng 3; không được suy ra chúng luôn bằng nhau trong dữ liệu thực.

### 8.3. Đọc kết quả qua từng dimension

**Theo phân khúc tại lúc bán:**

| Segment | Dòng bán | Giá trị (VND) |
|---|---:|---:|
| **Standard** | O100 + O102 | **600.000** |
| **Premium** | O101 | **300.000** |
| **Tổng** | 3 dòng | **900.000** |

**Theo nhóm sản phẩm:**

| Category | Dòng bán | Giá trị (VND) |
|---|---|---:|
| **Trang phục** | O100 + O102 | **600.000** |
| **Phụ kiện** | O101 | **300.000** |

**Theo vùng quản lý tại lúc bán:**

| ManagingRegion | Dòng bán | Giá trị (VND) |
|---|---|---:|
| **Bắc** | O100 | **400.000** |
| **Trung** | O101 | **300.000** |
| **Nam** | O102 | **200.000** |

**Theo ngày:**

| Ngày | Giá trị (VND) |
|---|---:|
| **09/05/2026** | **400.000** |
| **12/05/2026** | **500.000** |
| **Tổng hai ngày có giao dịch** | **900.000** |

Nếu muốn biểu đồ liên tục 09–12/05, có thể dùng DimDate để hiện thêm 10 và 11/05. Nhưng chỉ hiển thị **0 VND** cho những ngày không giao dịch khi độ bao phủ nguồn đã được xác nhận; nếu nguồn chưa nhận đủ thì nên hiển thị dữ liệu **chưa xác nhận**, không tự biến thiếu thành 0.

### 8.4. Điều gì xảy ra khi join sai?

**Sai lầm 1 — chỉ dùng CustomerID để join vào bảng SCD2:** C10 khớp cả 501 và 742. Vì có hai dòng bán của C10, mỗi dòng bị nhân đôi: **400.000 × 2 + 300.000 × 2 + 200.000 = 1.600.000 VND**. Tổng tăng sai **700.000 VND**.

**Sai lầm 2 — gán tất cả giao dịch C10 cho phân khúc hiện tại Premium:** không nhân dòng nếu join chỉ một bản hiện hành, nhưng biến **O100 = 400.000 VND** từ Standard sang Premium. Khi đó Standard chỉ còn **200.000**, Premium thành **700.000** — **khác định nghĩa** “phân khúc tại lúc bán”.

**Sai lầm 3 — dùng vùng hiện tại Trung cho toàn bộ lịch sử chi nhánh B01:** O100 bị chuyển từ Bắc sang Trung. Báo cáo tổ chức lịch sử không còn phản ánh người quản lý tại thời điểm phát sinh giao dịch.

Các kết quả sai này cho thấy **tổng số liệu có thể sai hoặc đúng nhưng cách phân nhóm vẫn sai**. Phải kiểm tra cả **tổng fact** lẫn **phân bổ qua dimension**.

## 9. Kiểm tra chất lượng khi xây dựng bảng chiều

### 9.1. Các phép kiểm quan trọng

| Kiểm tra | Điều kiện đạt | Vì sao |
|---|---|---|
| **Uniqueness của surrogate key** | Mỗi Key chỉ thuộc một dòng dimension | Tránh nối trùng |
| **Business key theo grain** | Type 1: một dòng/mã; Type 2: một dòng/mã/khoảng hiệu lực không chồng lấn | Tránh nhiều phiên bản cùng áp dụng |
| **Not null và mã hợp lệ** | Khóa/thuộc tính bắt buộc đủ, ngoại lệ có lý do | Đảm bảo phân tích phân nhóm |
| **SCD2 intervals** | ValidFrom nhỏ hơn ValidTo; không có overlap; cờ Current phù hợp | Resolve theo ngày chính xác |
| **Fact-to-dimension mapping** | Mỗi fact khớp đúng một version cần thiết | Không nhân hoặc mất dòng |
| **Referential integrity** | Khóa ngoại fact tồn tại trong dimension | Bộ lọc và tổng hợp không bị rơi |
| **Đối soát tổng** | Tổng số dòng và số tiền không đổi khi gắn khóa chiều | Phát hiện join sai |
| **DimDate coverage** | Đủ mọi ngày theo phạm vi, ngày duy nhất | Biểu đồ và so kỳ tin cậy |
| **Organization hierarchy** | Không vòng lặp, không tự làm mất đơn vị; phân quyền đúng | Tránh tổng hợp/tiết lộ sai |
| **Metadata** | Có nguồn, người sở hữu, phiên bản, thời điểm cập nhật | Hỗ trợ điều tra và vận hành |

### 9.2. SQL kiểm tra SCD2 có khoảng giao nhau

Ví dụ SQL dùng hàm cửa sổ; tên cột có thể khác trong từng kho dữ liệu:

~~~sql
WITH versions AS (
    SELECT
        customer_id,
        valid_from,
        valid_to,
        LEAD(valid_from) OVER (
            PARTITION BY customer_id
            ORDER BY valid_from, valid_to
        ) AS next_valid_from
    FROM dim_customer
)
SELECT customer_id, valid_from, valid_to, next_valid_from
FROM versions
WHERE valid_from >= valid_to
   OR (next_valid_from IS NOT NULL AND next_valid_from < valid_to);
~~~

Kỳ vọng **không có dòng**. Truy vấn giả định một hệ nguồn; nếu Business Key gồm **source_system + customer_id**, phải thêm source_system trong PARTITION BY. Bên cạnh kiểm tra overlap, cần phát hiện **khoảng trống** giữa hai phiên bản nếu nghiệp vụ yêu cầu hiệu lực liên tục.

### 9.3. SQL kiểm tra fact có bị nhân khi join

Giả sử source đã chốt đúng 3 dòng theo khóa Order ID + Line No; sau khi resolve dimension, đối soát:

~~~sql
-- Đếm số dòng và tổng tiền trước, sau khi gắn khóa chiều.
SELECT COUNT(*) AS source_lines,
       SUM(sales_after_discount) AS source_amount
FROM stg_sales_line;

SELECT COUNT(*) AS fact_lines,
       SUM(sales_after_discount) AS fact_amount
FROM fact_sales_line;

-- Kiểm tra một giao dịch có bị ghi nhiều lần hay không.
SELECT order_id, line_no, COUNT(*) AS n
FROM fact_sales_line
GROUP BY order_id, line_no
HAVING COUNT(*) > 1;
~~~

Kỳ vọng của bộ mẫu: cả source và fact có **3 dòng, 900.000 VND**; truy vấn duplicate không trả kết quả. Nếu có nhiều source system, phải đưa SourceSystem vào khóa nhóm. Đối soát cùng bộ lọc và snapshot; không so hai bảng đang chứa những kỳ khác nhau.

### 9.4. Kiểm tra điều kiện ánh xạ bị thiếu

Nếu một khách có giao dịch trước ngày đầu tiên DimCustomer bắt đầu hiệu lực, join lịch sử sẽ không tìm thấy phiên bản; có thể cần tạo bản lịch sử phù hợp, gán Unknown và theo dõi hoặc điều tra nguồn. Không tự kéo lùi ValidFrom để làm vừa dữ liệu khi chưa có bằng chứng.

Để kiểm tra sâu hơn, có thể chạy truy vấn đếm số phiên bản dimension mà mỗi dòng staging khớp theo business key và ngày nghiệp vụ. Giá trị kỳ vọng là **1**; nếu **0** báo thiếu mapping, nếu **lớn hơn 1** báo overlap. Cách này phát hiện sai mà chỉ đối chiếu tổng fact chưa chắc phát hiện được.

## 10. Dùng bốn dimension trong Excel, Power BI, Tableau và Looker

### 10.1. Excel / Power Query

Trong Excel, có thể nhập fact và các dimension qua Power Query rồi tạo mô hình dữ liệu hoặc bảng tổng hợp. Khi merge:

- Xác định bảng nào có khóa **duy nhất**, đặc biệt nếu Customer ID có nhiều dòng lịch sử.
- Không dùng **XLOOKUP/VLOOKUP** theo Customer ID đơn thuần để tìm phiên bản lịch sử SCD2: một mã có nhiều bản ghi và hàm có thể chọn sai.
- Khi cần phân tích theo ngày hiệu lực, thực hiện xử lý mapping ở bước biến đổi dữ liệu hoặc nguồn kho dữ liệu với kiểm tra đủ điều kiện.
- Trình bày rõ **ngày dữ liệu chốt** và phiên bản dimension đã dùng trong workbook.

Nếu Excel chỉ nhận file kết quả đã gắn khóa và nhóm từ kho, cần ghi rõ **phiên bản xuất file** để bảng tính khác không trộn dữ liệu cũ/mới.

### 10.2. Power BI

Trong mô hình ngôi sao, thường xây quan hệ **DimCustomer[CustomerKey] (1) → FactSalesLine[CustomerKey] (*)** và tương tự cho DimProduct, DimOrganization, DimDate. Ưu tiên hướng lọc một chiều từ dimension đến fact khi phù hợp; chỉ dùng lọc hai chiều/many-to-many nếu đã hiểu rõ tác động.

Ví dụ các measure DAX cơ bản, với mô hình fact đã xử lý đúng grain và giá trị:

~~~dax
Sales After Discount =
    SUM(FactSalesLine[SalesAfterDiscount])

Units Sold =
    SUM(FactSalesLine[Quantity])

Sales Line Count =
    COUNTROWS(FactSalesLine)
~~~

Measure này tính **giá trị bán sau giảm giá** trong ví dụ; không tự gọi là “doanh thu thuần” khi chưa có quy tắc hoàn tiền, thuế và phí. Khi lọc DimCustomer[Segment] = Standard, giá trị trong bộ mẫu phải là **600.000 VND** nếu fact gắn đúng **CustomerKey lịch sử**.

Nếu cần báo cáo theo **ngày thanh toán** và **ngày đặt** trên cùng fact, phải đặt tên vai trò rõ ràng và sử dụng quan hệ/measure theo đúng cột ngày. Khi tạo lịch riêng cho nhiều bảng fact, phải kiểm tra quan hệ lọc và định nghĩa dùng chung.

### 10.3. Tableau và Looker

Trong Tableau, cần kiểm tra quan hệ logic hoặc phép join vật lý theo grain thực tế: đặt bảng chiều bên một và fact bên nhiều, tránh để một fact bị nhân bởi chiều lịch sử chưa chọn phiên bản. Trong Looker, khai báo primary key, relationship và các measure theo mô hình đã đối soát; không thể chỉ gắn nhãn quan hệ một-nhiều rồi coi dữ liệu tự đúng nếu dimension chứa các bản SCD2 chưa resolve.

Với cả hai công cụ, hãy kiểm tra **số tổng**, **lọc theo khách/sản phẩm/tổ chức**, **khoảng thời gian** và **quyền truy cập** sau mỗi thay đổi mô hình. Báo cáo dùng lại dimension chuẩn giúp giảm chênh lệch giữa phòng ban.

### 10.4. Phân quyền theo tổ chức

Phân quyền theo hàng (*row-level security*) có thể dựa trên mã chi nhánh/vùng mà người dùng được phép xem. Tuy nhiên cần chốt riêng chính sách:

- Người quản lý vùng **hiện tại** có được xem giao dịch **lịch sử** của chi nhánh vừa chuyển vùng không?
- Người dùng được xem số tổng toàn vùng hay chi tiết khách?
- Quyền có thay đổi theo ngày hiệu lực hoặc bản phân cấp của tổ chức không?

Không dùng duy nhất thuộc tính ManagingRegion của SCD2 làm **quy tắc quyền** mà chưa xem xét những câu hỏi đó. Kiểm thử quyền với các trường hợp chi nhánh chuyển vùng là cần thiết trước khi xuất bản dashboard.

## 11. Vận hành thay đổi dimension

### 11.1. Khi nguồn cập nhật và fact đến muộn

Một batch khách hàng có thể tới sau fact; một thay đổi tổ chức có thể được thông báo hôm nay nhưng hiệu lực từ tuần trước. Quy trình xử lý cần:

1. **Ghi bản thay đổi** từ nguồn và mốc hiệu lực, không chỉ thời gian ingestion.
2. Xác nhận đây là **sửa lỗi Type 1**, **thay đổi cần Type 2** hay cập nhật gây **điều chỉnh lịch sử**.
3. Nếu tạo phiên bản SCD2 hồi tố, tìm fact nằm trong khoảng ảnh hưởng và **resolve lại khóa ngoại** theo chính sách.
4. Đối soát trước/sau về tổng tiền, số dòng, phân bổ theo chiều; ghi rõ tác động KPI.
5. Chỉ phát hành phiên bản mới sau khi kiểm thử và được chủ sở hữu phù hợp chấp thuận.
6. Lưu run ID, nguồn, timestamp, version và bằng chứng kiểm tra; cho phép tái hiện báo cáo cũ khi cần.

**Không được mặc định** việc thay đổi nhóm phân tích sẽ làm thay đổi tổng số tiền. Nếu chỉ đổi cách phân vùng, **tổng fact toàn phạm vi phải giữ nguyên**; thay đổi tổng cho thấy có thể mất/nhân dòng hoặc nguồn fact cũng thay đổi.

### 11.2. Vai trò quản trị

| Vai trò | Trách nhiệm |
|---|---|
| **Chủ nghiệp vụ khách hàng** | Chốt định nghĩa khách, phân khúc, cách xử lý sáp nhập |
| **Chủ danh mục sản phẩm** | Chốt SKU, ngành hàng, hiệu lực phân loại |
| **Chủ tổ chức/nhân sự/điều hành** | Chốt cây đơn vị, ngày chuyển vùng và cách xem lịch sử |
| **Chủ lịch báo cáo/Tài chính** | Chốt tuần, quý, ngày làm việc, lịch tài chính |
| **Nhóm dữ liệu/BI** | Xây dimension, mapping fact, test, phát hành và giám sát |
| **Chủ bảo mật** | Phê duyệt quyền truy cập dữ liệu khách và tổ chức khi cần |

Các vai trò là minh họa; cần có **người chịu trách nhiệm cuối cùng** cho định nghĩa và thay đổi quan trọng. Khi có xung đột phân loại, không để mỗi dashboard tự lựa chọn một định nghĩa im lặng.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Không phát biểu grain | Trùng khóa hoặc tổng hợp sai | Viết “một dòng là gì” cho từng bảng |
| Dùng tên hiển thị làm khóa | Đổi tên hoặc trùng tên gây nối sai | Dùng Business Key và Surrogate Key |
| Join SCD2 chỉ bằng Business Key | Nhân dòng và số tiền | Resolve đúng phiên bản theo khoảng hiệu lực |
| Gán mọi fact lịch sử cho phiên bản hiện hành | Sai phân khúc/vùng tại thời điểm bán | Tách cách xem lịch sử và hiện trạng |
| Giữ toàn bộ thay đổi của mọi trường bằng Type 2 | Dimension phình lớn, khó vận hành | Chọn thuộc tính cần lưu lịch sử có chủ đích |
| Ghi đè ngành hàng khi cần so sánh lịch sử | KPI quá khứ đổi nhóm âm thầm | Chốt chính sách Type 1/Type 2 |
| Dùng đơn giá hiện tại tính bán hàng cũ | Sai giá trị giao dịch | Lưu tiền/giảm giá thực tế trong fact |
| Không có ngày trong DimDate vì hôm đó không bán | Biểu đồ và so sánh kỳ méo | Tạo lịch liên tục độc lập giao dịch |
| Dùng ngày ingestion thay ngày nghiệp vụ | Số liệu vào sai kỳ | Chốt múi giờ và định nghĩa ngày KPI |
| Để fact thiếu dimension bị loại bằng inner join | Mất tiền và mất giao dịch | Unknown/quarantine và đối soát |
| Dùng phân cấp tổ chức cho quyền mà không có chính sách | Xem sai phạm vi dữ liệu | Kiểm thử RLS với chuyển vùng/sáp nhập |
| Không ghi version và lineage | Không tái hiện được báo cáo sau thay đổi | Metadata và nhật ký phát hành |

## 13. Bài tập thực hành

Dùng **đúng bộ dữ liệu ba dòng bán và các bảng chiều tại mục 8**, không bổ sung giao dịch hoặc giả định mới.

**Câu 1.** Xác định grain và khóa của FactSalesLine, DimCustomer SCD2, DimProduct, DimOrganization SCD2 và DimDate. Vì sao Customer ID không duy nhất trong DimCustomer?

**Câu 2.** Gán CustomerKey, ProductKey, OrganizationKey và DateKey cho O100, O101, O102. Nêu điều kiện cần kiểm tra khi tìm đúng phiên bản SCD2.

**Câu 3.** Tính tổng số dòng bán, tổng số lượng, tổng giá trị và giá trị theo nhóm **Standard/Premium tại lúc bán**.

**Câu 4.** Tính giá trị theo **Bắc/Trung/Nam tại lúc bán**, giải thích vì sao O100 và O101 cùng B01 nhưng khác vùng.

**Câu 5.** Nếu nối cả hai phiên bản C10 chỉ theo Customer ID, số tiền tổng sai thành bao nhiêu? Nếu chỉ dùng phiên bản Premium hiện tại, tổng tiền có sai không và nhóm có sai không?

**Câu 6.** Khi biểu đồ DimDate hiển thị ngày 10 và 11/05 với giá trị 0, cần xác nhận điều gì trước khi tin vào giá trị 0?

**Câu 7.** Chi nhánh B01 chuyển về vùng khác vào ngày 11/05. Một trưởng vùng hiện tại yêu cầu xem toàn bộ doanh số lịch sử của chi nhánh. Nêu hai phương án phân tích và vấn đề quyền truy cập phải chốt.

### Gợi ý tự đối chiếu

1. **FactSalesLine:** một dòng/đơn × dòng hàng, khóa (Order ID, Line No) trong bộ mẫu; **DimCustomer SCD2:** một dòng/phiên bản khách, khóa CustomerKey; **DimOrganization SCD2:** một dòng/phiên bản chi nhánh, khóa OrganizationKey; **DimProduct:** một dòng/SKU, khóa ProductKey; **DimDate:** một dòng/ngày, khóa DateKey. C10 có hai phiên bản hiệu lực nối tiếp nhau nên Business Key lặp hợp lệ.
2. **O100:** 20260509/501/101/201; **O101:** 20260512/742/102/301; **O102:** 20260512/640/101/202 (thứ tự DateKey/CustomerKey/ProductKey/OrganizationKey). Mỗi dòng fact chỉ được khớp đúng một phiên bản có Business Key đúng và ngày nằm trong **[ValidFrom, ValidTo)**.
3. **3 dòng**, **4 đơn vị hàng thuộc 2 SKU**, **900.000 VND**. Standard = **600.000 VND** (O100 + O102); Premium = **300.000 VND** (O101).
4. Bắc = **400.000**, Trung = **300.000**, Nam = **200.000 VND**. B01 đã đổi vùng **từ ngày 11/05**, nên 09/05 và 12/05 thuộc hai phiên bản OrganizationKey khác nhau.
5. Join thiếu điều kiện hiệu lực cho C10 tạo tổng **1.600.000 VND**, cao sai **700.000 VND**. Chỉ dùng phiên bản hiện tại có thể giữ tổng **900.000 VND**, nhưng phân nhóm sai thành Standard **200.000**, Premium **700.000 VND**.
6. Nguồn phải được xác nhận **đủ bao phủ** 10–11/05 và không có giao dịch đủ điều kiện. Nếu chưa nhận dữ liệu, đó là **chưa xác nhận**, không phải số 0.
7. Có thể xem **theo vùng tại lúc giao dịch** hoặc **quy toàn bộ lịch sử vào vùng hiện tại**, ghi nhãn định nghĩa khác nhau. Quyền truy cập phải chốt ai được xem dữ liệu quá khứ của chi nhánh chuyển vùng, không tự suy từ SCD2.

### Checklist trước khi công bố mô hình chiều

- [ ] Mỗi fact và dimension đều có **phát biểu grain** và khóa nhất quán.
- [ ] Khóa nghiệp vụ được chuẩn hóa theo hệ nguồn; surrogate key duy nhất ở grain phiên bản.
- [ ] Đã chốt thuộc tính Type 1 và Type 2 cho khách hàng, sản phẩm và tổ chức.
- [ ] Khoảng hiệu lực SCD2 không chồng lấn; fact được gắn đúng phiên bản lịch sử.
- [ ] Nhóm sản phẩm, phân khúc khách, cây tổ chức có **chủ sở hữu nghiệp vụ**.
- [ ] DimDate có đủ ngày, múi giờ nghiệp vụ và quy ước tuần/quý/tài chính.
- [ ] Các quan hệ fact–dimension không làm mất hoặc nhân dòng; tổng đối soát khớp nguồn.
- [ ] Thành viên Unknown và fact đến muộn được xử lý có giám sát.
- [ ] Báo cáo phân biệt rõ thuộc tính **tại lúc giao dịch** với **hiện trạng**.
- [ ] Đã kiểm tra quyền truy cập, nguồn dữ liệu, phiên bản mô hình và lịch cập nhật trên công cụ BI.

**Ghi nhớ:** **DimCustomer** giúp phân tích theo khách và phân khúc; **DimProduct** theo SKU và ngành hàng; **DimOrganization** theo đơn vị và cấp quản lý; **DimDate** theo kỳ thời gian nhất quán. Bốn bảng chiều chỉ phát huy giá trị khi có **grain, khóa, quy tắc lịch sử và kiểm thử liên kết** rõ ràng, nhờ đó dữ liệu hỗ trợ quyết định kinh doanh mà không làm thay đổi số tổng hoặc gắn sai ý nghĩa phân nhóm.
