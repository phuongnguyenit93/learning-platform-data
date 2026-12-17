# Chọn Data Model khi cần phân tích nhiều bảng có mức chi tiết khác nhau

## 1. Tại sao một PivotTable từ một bảng phẳng có thể không đủ?

Khi báo cáo kinh doanh chỉ lấy từ **một bảng giao dịch đã chuẩn hóa ở một mức chi tiết**, PivotTable thông thường thường đáp ứng tốt yêu cầu: chọn trường, nhóm theo cửa hàng/tháng và tính tổng. Nhưng khi báo cáo phải kết hợp **doanh thu ở cấp dòng sản phẩm**, **mục tiêu ở cấp cửa hàng–tháng**, **thông tin cửa hàng** và **danh mục sản phẩm**, việc kéo tất cả vào cùng một bảng Excel bằng các phép nối trực tiếp có thể làm **nhân dòng, lặp mục tiêu và sai chỉ số**.

Giả sử mục tiêu của cửa hàng HN01 trong tháng 10 là **800.000 VND**. Cửa hàng có bốn dòng hàng đã thanh toán. Nếu dùng Power Query Merge hoặc SQL join để gắn nguyên mục tiêu **800.000** lên cả bốn dòng, cột mục tiêu sẽ chứa:

~~~text
800.000 + 800.000 + 800.000 + 800.000 = 3.200.000 VND
~~~

Trong khi mục tiêu thực chỉ **800.000 VND**. PivotTable chọn **Sum of TargetVND** trên bảng đã ghép có thể trả số sai dù thao tác tổng hoàn toàn đúng với các hàng đang có.

**Excel Data Model** (mô hình dữ liệu tích hợp trong Excel, thường được quản lý bằng **Power Pivot**) cho phép giữ **các bảng riêng theo mức chi tiết riêng** và liên kết chúng thông qua **bảng chiều dùng chung**. Nhờ vậy, mỗi measure có thể được tính trên đúng bảng fact, đúng độ hạt và đúng ngữ cảnh lọc.

Bài thuộc chương **Power Pivot trong Excel** của module **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa KPI, lập mô hình dữ liệu, tạo bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật trên **Excel, Power BI, Tableau hoặc Looker**.

### Sau bài học, người học có thể

1. Phân biệt **Excel Table**, **PivotTable**, **Power Query**, **Data Model** và **Power Pivot** theo đúng vai trò.
2. Quyết định lúc nào nên dùng Data Model thay vì ghép thành một bảng phẳng.
3. Xác định **grain** của từng bảng fact và khóa duy nhất của các bảng chiều.
4. Thiết kế mô hình gồm **FactSalesLine** và **FactTarget** được lọc qua **DimStore** và **DimMonth**, tránh nối fact-to-fact.
5. Tạo PivotTable từ Data Model và viết measures DAX cho doanh thu, mục tiêu, chênh lệch, mức hoàn thành, số đơn duy nhất và AOV.
6. Nhận diện các phép so **không tương thích về mức chi tiết**, đặc biệt khi lọc theo sản phẩm hoặc ngày.
7. Đối soát mô hình bằng bảng số, phát hiện fanout, trùng khóa, thiếu kỳ và refresh sai.
8. Thực hiện bài tập độc lập và trình bày kết luận không vượt quá độ chi tiết của dữ liệu nguồn.

## 2. Năm khái niệm cần phân biệt

| Khái niệm | Chức năng chính | Có giải quyết bài toán nhiều grain không? |
|---|---|---|
| **Excel Table** | Đóng gói một vùng dữ liệu liên tục có tiêu đề, cột tính và vùng tự mở rộng. | Giúp quản lý bảng nguồn, nhưng **không tự tạo mô hình nhiều fact**. |
| **PivotTable thông thường** | Tổng hợp, nhóm, lọc các trường từ một nguồn hoặc phạm vi được chọn. | Tốt khi một bảng đã có đúng grain và metric. |
| **Power Query** | Kết nối, làm sạch, chuẩn hóa, Append, Merge, Unpivot và tải dữ liệu. | Giúp **chuẩn bị** nhiều bảng; Merge sai grain vẫn có thể nhân dòng. |
| **Excel Data Model** | Lưu nhiều bảng và **relationships**, cho phép measure tổng hợp theo ngữ cảnh. | **Phù hợp** khi các fact cần giữ grain riêng và dùng chung dimension. |
| **Power Pivot** | Giao diện và tính năng làm việc với Data Model, quan hệ, calculated columns và DAX measures. | Hỗ trợ triển khai, kiểm tra và quản trị mô hình trong những phiên bản Excel tương thích. |

**Data Model không phải một kiểu biểu đồ.** Đó là lớp tổ chức dữ liệu để PivotTable/PivotChart và các truy vấn trên workbook sử dụng kết quả nhất quán.

**Power Query không đối lập với Power Pivot.** Một quy trình tốt thường dùng Power Query để nạp, chuẩn hóa, kiểm tra; sau đó nạp các bảng vào Data Model và dùng DAX để định nghĩa KPI.

### 2.1. Quy tắc chọn nhanh

- **Một bảng sạch, một grain, KPI cộng được:** bắt đầu với Excel Table + PivotTable.
- **Nhiều file cùng schema, cùng grain:** thường **Append** trong Power Query thành một bảng nguồn rồi Pivot.
- **Bổ sung thuộc tính cửa hàng từ bảng danh mục có mã duy nhất:** có thể Merge hợp lệ hoặc tạo relationship; cân nhắc khả năng tái sử dụng.
- **Doanh thu dòng hàng và mục tiêu cửa hàng–tháng:** nên cân nhắc **Data Model với fact riêng**, không nhân mục tiêu xuống từng dòng.
- **Báo cáo có nhiều dimension, nhiều nguồn, distinct count và measures dùng lặp lại:** Data Model thường đáng giá.
- **Phân tích lớn, phân quyền phức tạp, chia sẻ rộng và quản trị tập trung:** có thể cần semantic model/warehouse hoặc Power BI/Looker/Tableau phù hợp thay vì workbook cục bộ.

Data Model **không bắt buộc** cho mọi file Excel. Nó thêm chi phí thiết kế relationships, DAX, kiểm thử, refresh và khả năng hỗ trợ theo phiên bản; nên dùng khi lợi ích của việc giữ nhiều grain và chuẩn hóa chỉ số vượt chi phí đó.

## 3. Mức chi tiết (grain): quyết định quan trọng trước khi dựng mô hình

**Grain** là định nghĩa **mỗi dòng biểu diễn đối tượng hoặc sự kiện nào**. Hai bảng có thể cùng cột tên **CuaHang** và **Thang**, nhưng có ý nghĩa rất khác.

| Bảng | Một dòng đại diện cho | Khóa hoặc tập khóa kỳ vọng | Ví dụ |
|---|---|---|---|
| **FactSalesLine** | Một dòng sản phẩm trong một đơn | `LineID` duy nhất | O101 có hai dòng sản phẩm. |
| **FactTarget** | Mục tiêu doanh thu cho **một cửa hàng × một tháng** | `StoreCode + MonthKey` duy nhất trong phiên bản mục tiêu được chọn | HN01, 202610, 800.000 VND. |
| **DimStore** | Một cửa hàng hiện hành trong danh mục | `StoreCode` duy nhất | HN01, vùng Bắc. |
| **DimMonth** | Một kỳ tháng trong lịch phân tích | `MonthKey` duy nhất | 202610, tháng 10/2026. |
| **DimProduct** | Một sản phẩm hiện hành | `ProductCode` duy nhất | P01, nhóm A. |

Trong bảng dòng hàng, **`OrderID` được lặp hợp lệ** nếu một đơn có nhiều sản phẩm. Trong bảng mục tiêu, **`StoreCode + MonthKey` phải duy nhất** với một kịch bản/phương án mục tiêu đã chọn; nếu có nhiều phiên bản, cần thêm chiều **phiên bản/kịch bản** hoặc lọc về một phiên bản đã được duyệt.

**Một dòng trong FactSalesLine ≠ một dòng trong FactTarget.** Không thể tự nối mỗi dòng bán hàng với một mục tiêu rồi cộng cả hai như những số có cùng grain.

### 3.1. Grain và đơn vị đo

Cần chốt từng metric có thể cộng theo chiều nào:

- **Giá trị thuần dòng hàng** có thể cộng theo dòng/cửa hàng/tháng nếu quy tắc tiền đã đầy đủ, không lặp.
- **Mục tiêu cửa hàng–tháng** cộng được qua các **cặp cửa hàng–tháng khác nhau**, nhưng **không cộng lặp theo từng dòng hàng**.
- **Số đơn duy nhất** thường **không cộng được qua sản phẩm**: một đơn chứa nhiều sản phẩm xuất hiện ở nhiều nhóm.
- **AOV** và **% đạt mục tiêu** là **tỷ lệ**, không được cộng hoặc lấy trung bình không trọng số giữa các nhóm.

## 4. Dữ liệu ví dụ: hai fact ở hai grain khác nhau

Đây là **tình huống học tập giả định** của một chuỗi bán lẻ trong tháng **10 và 11/2026**, số liệu tính bằng **VND**. Mốc phân tích chỉ gồm hai tháng đã được kiểm soát và đánh dấu **COMPLETE**. Các dữ liệu không phải số liệu thật của doanh nghiệp.

### 4.1. FactSalesLine: doanh thu cấp dòng hàng

Mỗi dòng là **một sản phẩm trong một đơn**. Giá trị `NetLineVND` là tiền thuần vận hành đã tính và đối soát của dòng, không tự coi là doanh thu kế toán.

| LineID | OrderID | StoreCode | MonthKey | ProductCode | NetLineVND | Status |
|---|---|---|---:|---|---:|---|
| L01 | O101 | HN01 | 202610 | P01 | 300.000 | PAID |
| L02 | O101 | HN01 | 202610 | P02 | 180.000 | PAID |
| L03 | O102 | HN01 | 202610 | P01 | 150.000 | PAID |
| L04 | O103 | DN01 | 202610 | P03 | 270.000 | PAID |
| L05 | O104 | DN01 | 202610 | P02 | 400.000 | PAID |
| L06 | O105 | HN01 | 202610 | P03 | 100.000 | PAID |
| L07 | O106 | DN01 | 202610 | P01 | 290.000 | PAID |
| L08 | O106 | DN01 | 202610 | P02 | 200.000 | PAID |
| L09 | O107 | HN01 | 202611 | P01 | 300.000 | PAID |
| L10 | O108 | DN01 | 202611 | P03 | 200.000 | PAID |
| L11 | O109 | HN01 | 202610 | P02 | 200.000 | CANCELLED |
| L12 | O110 | DN01 | 202611 | P02 | 200.000 | REFUNDED |

**Quy tắc tình huống:**

- `LineID` là khóa dòng duy nhất; `OrderID` lặp ở O101 và O106 là hợp lệ.
- Tất cả dòng thuộc cùng `OrderID` có cùng cửa hàng, kỳ và trạng thái hiện hành.
- Chỉ `Status = "PAID"` được tính vào doanh thu thuần và số đơn thanh toán hợp lệ của **bài thực hành**.
- `CANCELLED` và `REFUNDED` không được cộng; cách hạch toán hoàn tiền thực tế của một tổ chức có thể khác.
- `MonthKey` là **khóa số nguyên YYYYMM** trong ví dụ, không phải chuỗi tên tháng và không phải ngày thực; có thể chuẩn hóa từ ngày sự kiện theo múi giờ nghiệp vụ.
- Dữ liệu **không trộn** phiên bản snapshot hay nhiều dòng trạng thái lịch sử của cùng một LineID.

### 4.2. FactTarget: mục tiêu cấp cửa hàng–tháng

Mỗi dòng mục tiêu là **một cửa hàng trong một tháng**, đã chọn **một phiên bản kế hoạch được phê duyệt**.

| StoreCode | MonthKey | TargetVND |
|---|---:|---:|
| HN01 | 202610 | 800.000 |
| DN01 | 202610 | 1.200.000 |
| HN01 | 202611 | 350.000 |
| DN01 | 202611 | 250.000 |
| **Tổng** | | **2.600.000** |

Các khóa `StoreCode + MonthKey` là duy nhất trong bảng này. **Không có ProductCode**, nên **không thể tự tính mục tiêu riêng từng sản phẩm** từ FactTarget mà không có kế hoạch phân bổ được duyệt.

### 4.3. Các bảng chiều

**DimStore**

| StoreCode | StoreName | Region |
|---|---|---|
| HN01 | Hà Nội 01 | Bắc |
| DN01 | Đà Nẵng 01 | Trung |

**DimMonth**

| MonthKey | MonthStart | MonthLabel | Year |
|---:|---|---|---:|
| 202610 | 01/10/2026 | 2026-10 | 2026 |
| 202611 | 01/11/2026 | 2026-11 | 2026 |

**DimProduct**

| ProductCode | ProductName | ProductGroup |
|---|---|---|
| P01 | Sản phẩm A | Nhóm A |
| P02 | Sản phẩm B | Nhóm A |
| P03 | Sản phẩm C | Nhóm B |

`MonthStart` nên lưu kiểu **Date**, còn `MonthKey` là **Whole Number** ở **cả dimension lẫn facts**. `StoreCode` và `ProductCode` nên cùng kiểu **Text** ở hai đầu relationship.

## 5. Đối soát kết quả chuẩn trước khi mô hình hóa

Trước khi tạo relationship, hãy tính kết quả đúng trên **từng fact riêng**. Nếu số chuẩn chưa rõ, sẽ rất khó nhận biết lỗi nối dữ liệu.

### 5.1. Doanh thu PAID theo cửa hàng–tháng

| StoreCode | MonthKey | Dòng PAID | Doanh thu PAID (VND) | Đơn duy nhất |
|---|---:|---:|---:|---:|
| HN01 | 202610 | 4 | **730.000** | 3 |
| DN01 | 202610 | 4 | **1.160.000** | 3 |
| HN01 | 202611 | 1 | **300.000** | 1 |
| DN01 | 202611 | 1 | **200.000** | 1 |
| **Tổng** | | **10** | **2.390.000** | **8** |

Diễn giải:

~~~text
HN01, tháng 10 = 300.000 + 180.000 + 150.000 + 100.000
               = 730.000 VND

DN01, tháng 10 = 270.000 + 400.000 + 290.000 + 200.000
               = 1.160.000 VND

HN01, tháng 11 = 300.000 VND
DN01, tháng 11 = 200.000 VND

Tổng PAID      = 730.000 + 1.160.000 + 300.000 + 200.000
               = 2.390.000 VND
Số dòng PAID   = 10
Số đơn PAID    = 8 (O101 ... O108)
~~~

**Đếm 10 dòng hàng không có nghĩa 10 đơn.** O101 và O106 mỗi đơn có hai dòng hàng. KPI số đơn phải dựa trên **Distinct Count OrderID** trong tập hợp lệ.

### 5.2. Các KPI cần đạt từ hai bảng

| Phạm vi | Doanh thu (VND) | Mục tiêu (VND) | Gap Actual − Target | Mức đạt |
|---|---:|---:|---:|---:|
| HN01, 10/2026 | 730.000 | 800.000 | **−70.000** | **91,25%** |
| DN01, 10/2026 | 1.160.000 | 1.200.000 | **−40.000** | **96,67%** |
| HN01, 11/2026 | 300.000 | 350.000 | **−50.000** | **85,71%** |
| DN01, 11/2026 | 200.000 | 250.000 | **−50.000** | **80,00%** |
| **Tổng** | **2.390.000** | **2.600.000** | **−210.000** | **91,92%** |

~~~text
Gap toàn kỳ = 2.390.000 − 2.600.000 = −210.000 VND
Mức đạt toàn kỳ = 2.390.000 / 2.600.000 × 100%
                 ≈ 91,92%
AOV = 2.390.000 / 8 = 298.750 VND/đơn
~~~

Tỷ lệ đạt **toàn kỳ** phải tính lại từ **tổng actual / tổng target**, **không lấy trung bình đơn giản** của bốn tỷ lệ theo cửa hàng–tháng.

## 6. Vì sao Merge thẳng fact với fact gây sai? (fanout)

Giả sử Power Query Merge hoặc SQL join FactTarget vào FactSalesLine theo cặp `StoreCode + MonthKey`. Trong ví dụ, sau khi lọc **chỉ PAID**, mỗi dòng hàng sẽ lặp lại mục tiêu của cửa hàng–tháng tương ứng.

| Cặp khóa | Số dòng PAID trong FactSalesLine | Target đúng | Target sau khi bị lặp và SUM |
|---|---:|---:|---:|
| HN01–202610 | 4 | 800.000 | **3.200.000** |
| DN01–202610 | 4 | 1.200.000 | **4.800.000** |
| HN01–202611 | 1 | 350.000 | **350.000** |
| DN01–202611 | 1 | 250.000 | **250.000** |
| **Tổng** | **10** | **2.600.000** | **8.600.000** |

~~~text
Target sai sau join PAID:
4×800.000 + 4×1.200.000 + 1×350.000 + 1×250.000
= 8.600.000 VND

Target đúng ở cấp Store×Month:
800.000 + 1.200.000 + 350.000 + 250.000
= 2.600.000 VND

Sai lệch = +6.000.000 VND
~~~

Nếu ghép **cả CANCELLED và REFUNDED** trước khi lọc, số lần lặp còn khác. Đây là lý do không thể quyết định “mục tiêu đã được ghép vào mỗi dòng nên có thể SUM” chỉ dựa trên việc cột có kiểu số.

**Fanout** là hiện tượng một bản ghi phía “một” trở thành nhiều bản ghi phía “nhiều” sau join. Fanout có thể là hành vi **bình thường và cần thiết** khi bổ sung thuộc tính; nhưng **không được cộng trực tiếp số đo của bản ghi phía một** sau khi nó bị lặp.

### 6.1. Khi nào Merge là hợp lệ?

Merge không tự sai. Nếu bảng danh mục **DimStore** có đúng **một dòng/StoreCode**, gắn `Region` vào FactSalesLine thường là phép bổ sung thuộc tính hợp lệ: mỗi dòng bán hàng vẫn giữ một dòng, không tự nhân doanh thu. Tuy nhiên, nếu danh mục có hai bản ghi hiệu lực cùng mã cửa hàng hoặc join sai khóa, tiền vẫn có thể nhân.

Cũng có thể **tổng hợp FactSalesLine lên Store×Month trước**, sau đó Merge với FactTarget **đúng một dòng/Store×Month**. Phương pháp này phù hợp nếu báo cáo chỉ cần **cửa hàng–tháng**, không cần đi sâu về sản phẩm/đơn. Nó **mất khả năng phân tích dòng hàng** trong bảng tổng hợp đó, trừ khi giữ bảng chi tiết riêng.

### 6.2. Không dùng DISTINCT như “thuốc chữa” mọi phép nối

Một cách sửa sai thường thấy là `DISTINCT` hoặc Remove Duplicates trên cột Target sau join. Cách này có thể:

- Làm mất hai cửa hàng có **mục tiêu bằng tiền giống nhau**.
- Giữ một mục tiêu nhưng bỏ dòng giao dịch hợp lệ.
- Che vấn đề về phiên bản mục tiêu hoặc khóa chưa duy nhất.
- Dẫn đến tổng sai khi đổi phạm vi lọc.

Phải sửa **mô hình grain và khóa**, không chỉ xóa những con số nhìn trùng nhau.

## 7. Mô hình nhiều fact với các dimension dùng chung

Thay vì nối trực tiếp FactSalesLine vào FactTarget, tạo một mô hình dạng **constellation**: các **bảng chiều dùng chung** lọc xuống từng fact.

~~~mermaid
flowchart TB
    S["DimStore: 1 dòng/StoreCode"] -->|"1 → nhiều"| F["FactSalesLine: 1 dòng/LineID"]
    S -->|"1 → nhiều"| T["FactTarget: 1 dòng/Store×Month"]
    M["DimMonth: 1 dòng/MonthKey"] -->|"1 → nhiều"| F
    M -->|"1 → nhiều"| T
    P["DimProduct: 1 dòng/ProductCode"] -->|"1 → nhiều"| F
~~~

**Không tạo quan hệ fact-to-fact giữa FactSalesLine và FactTarget.** Trong ví dụ, các dimension cùng lọc cả hai fact theo cửa hàng và tháng, còn DimProduct chỉ lọc fact bán hàng vì mục tiêu chưa có cấp sản phẩm.

### 7.1. Bảng quan hệ cần có

| Bảng phía một | Cột khóa (duy nhất) | Bảng phía nhiều | Cột khóa | Ý nghĩa |
|---|---|---|---|---|
| DimStore | StoreCode | FactSalesLine | StoreCode | Lọc doanh thu theo cửa hàng/vùng. |
| DimStore | StoreCode | FactTarget | StoreCode | Lọc mục tiêu theo cửa hàng/vùng. |
| DimMonth | MonthKey | FactSalesLine | MonthKey | Lọc doanh thu theo tháng. |
| DimMonth | MonthKey | FactTarget | MonthKey | Lọc mục tiêu theo tháng. |
| DimProduct | ProductCode | FactSalesLine | ProductCode | Lọc doanh thu theo sản phẩm. |

Trong các quan hệ này:

- Bảng chiều có **khóa duy nhất, không rỗng**, một bản ghi cho mỗi phần tử của dimension được dùng.
- Fact có thể lặp StoreCode, MonthKey, ProductCode bao nhiêu lần tùy grain.
- Kiểu dữ liệu của cột khóa hai phía phải tương thích; ví dụ Whole Number 202610 không ghép với text `"202610"`.
- Tránh tạo nhiều đường lọc không rõ nghĩa hoặc những quan hệ nhiều-nhiều không được kiểm chứng.
- Khi dùng trường phân tích trên PivotTable, ưu tiên lấy **StoreName, Region, MonthLabel, ProductName** từ **các dimension**, không từ các fact riêng lẻ.

### 7.2. Vì sao không cần khóa ghép Store×Month trên mỗi fact để nối?

Data Model thường tạo quan hệ bằng **một cột khóa** từ dimension duy nhất sang cột tham chiếu ở fact. Để các phép tính cùng được lọc theo **hai tiêu chí**, ta dùng **hai dimension độc lập**: DimStore và DimMonth, mỗi dimension tạo quan hệ với **cả hai fact**. PivotTable có thể áp dụng đồng thời bộ lọc cửa hàng **và** tháng xuống từng fact.

Cặp StoreCode + MonthKey vẫn là **quy tắc duy nhất của FactTarget** cần kiểm tra, nhưng không buộc phải nối trực tiếp fact-to-fact bằng khóa ghép đó.

## 8. Vì sao đây không chỉ là “nhiều bảng”?

Data Model được chọn vì nhu cầu **phân tích các measure ở những mức chi tiết khác nhau trong cùng ngữ cảnh lọc**, không phải vì workbook có nhiều sheet.

### 8.1. Một workbook có nhiều sheet nhưng không cần Data Model

Nếu mỗi sheet là dữ liệu tháng giống schema và cùng grain, có thể Append thành **một bảng dài** rồi PivotTable thông thường. Nếu chỉ muốn lấy tên sản phẩm từ bảng danh mục có một dòng mỗi mã, XLOOKUP hoặc Merge với validation có thể đủ.

### 8.2. Một workbook ít bảng nhưng vẫn cần Data Model

Chỉ cần **hai fact** là có thể phát sinh vấn đề: FactSalesLine ở cấp dòng hàng và FactTarget ở cấp cửa hàng–tháng. Nếu phải phân tích cả:

- Actual vs Target theo cửa hàng và tháng.
- Doanh thu theo sản phẩm.
- Số đơn duy nhất theo tháng.
- Tỷ lệ đạt mục tiêu theo vùng.

thì Data Model giúp mỗi measure được tính **tại nguồn đúng**, còn cùng một bảng chiều điều khiển phạm vi.

### 8.3. Những câu hỏi Data Model không tự trả lời

- Có phải mọi đơn ở trạng thái PAID đều đủ điều kiện ghi nhận doanh thu không?
- Mục tiêu 202610 thuộc phiên bản nào?
- Khi chọn sản phẩm P01, mục tiêu của sản phẩm đó là bao nhiêu?
- Dữ liệu tháng đã đủ và đã chốt chưa?
- Ai được phép xem doanh thu từng cửa hàng?

Đây là **quy tắc nghiệp vụ, an toàn và quản trị dữ liệu** phải định nghĩa bên ngoài công cụ, rồi mới triển khai trong mô hình.

## 9. Chuẩn bị từng bảng trước khi tải vào Data Model

### 9.1. FactSalesLine

Trước khi tải, cần:

1. Đảm bảo **một hàng tiêu đề**, không merged cells, không subtotal hoặc hàng “Grand Total” nằm lẫn.
2. Kiểm tra `LineID` duy nhất, `OrderID` lặp hợp lệ.
3. Chuẩn hóa `Status` thành `PAID`, `CANCELLED`, `REFUNDED` theo danh mục được duyệt.
4. Xác minh `NetLineVND` kiểu số, đơn vị VND, không trộn giá trị thiếu với số 0 thật.
5. Đảm bảo `StoreCode`, `ProductCode` là text; `MonthKey` là Whole Number.
6. Xác minh mọi StoreCode/ProductCode/MonthKey tham chiếu đều có bản ghi dimension tương ứng.
7. Giữ cột truy vết như `source_batch`, `updated_at`, `data_status` nếu quy trình yêu cầu.

### 9.2. FactTarget

Trước khi tải:

1. Mỗi **StoreCode×MonthKey** có **một dòng** trong **một kịch bản mục tiêu đã chọn**.
2. `TargetVND` được lưu dạng số, cùng VND với actual và có **ngày/phiên bản hiệu lực**.
3. Nếu nguồn là bảng ngang: `StoreCode, Thang10, Thang11, ...`, nên **Unpivot** để thành `StoreCode, MonthKey, TargetVND`.
4. Nếu có target trùng vì hai phiên bản, **không SUM hai phiên bản**. Chọn bản theo quy trình phê duyệt hoặc thêm dimension kịch bản/phiên bản.
5. Cửa hàng đã đóng/mới mở có thể có target theo kỳ riêng; cần tránh tự coi target thiếu là 0.

### 9.3. Dimensions

- DimStore phải có một dòng trên mỗi **StoreCode** được dùng trong mô hình tại mức hiện tại. Nếu cần theo dõi thay đổi vùng theo lịch sử (SCD), phải có thiết kế khóa surrogate/hiệu lực phù hợp; bảng hiện hành đơn giản không giải quyết lịch sử.
- DimMonth phải có một dòng trên mỗi MonthKey và thứ tự tháng nhất quán; dùng MonthStart làm **ngày thực** và MonthKey làm khóa.
- DimProduct phải có một dòng cho mỗi ProductCode; nếu sản phẩm thuộc nhiều nhóm đồng thời cần thiết kế phân loại rõ, tránh trùng khóa dimension.

**Không loại khóa trùng ở chiều hoặc fact bằng Remove Duplicates một cách máy móc.** Phải điều tra dữ liệu nguồn và đúng grain trước khi xóa.

## 10. Các bước nạp vào Excel Data Model

Tùy phiên bản Excel, hệ điều hành, license và chính sách tổ chức, menu Power Pivot/Data Model có thể khác nhau. Các bước sau mô tả một luồng phổ biến trên **Excel desktop hỗ trợ Data Model và Power Pivot**.

### Bước 1 — Tạo các bảng nguồn sạch

Chuẩn bị các bảng:

- `tblSalesLines`: 12 dòng dòng hàng.
- `tblTargets`: 4 dòng mục tiêu.
- `tblStores`: 2 cửa hàng.
- `tblMonths`: 2 tháng.
- `tblProducts`: 3 sản phẩm.

Mỗi bảng nên có **một hàng header**, trường đúng kiểu và không lẫn hàng tổng.

### Bước 2 — Nạp bằng Power Query hoặc Excel Table

Luồng phổ biến từ Power Query:

1. Chọn nguồn hoặc **Data → Get Data**.
2. Chuẩn hóa tên cột, kiểu dữ liệu, trạng thái và MonthKey.
3. Dùng **Close & Load To...** hoặc tùy chọn tải tương đương.
4. Chọn **Only Create Connection** và **Add this data to the Data Model** (khi phiên bản có tùy chọn này).

Với Excel Table, một số bản có lệnh **Power Pivot → Add to Data Model**. Tránh nạp lặp cùng một bảng từ hai đường dẫn mà không nhận biết: có thể tạo **hai bản sao** với tên giống nhau và làm người dùng chọn sai nguồn.

### Bước 3 — Mở cửa sổ Power Pivot

Nếu được hỗ trợ, bật add-in Power Pivot qua chức năng **COM Add-ins** hoặc thiết lập tương đương, sau đó chọn **Power Pivot → Manage**. Một số bản Excel, đặc biệt tùy hệ điều hành/phiên bản, không cung cấp toàn bộ công cụ Power Pivot như nhau; khi thiếu, cần dùng môi trường được tổ chức hỗ trợ.

### Bước 4 — Kiểm tra bảng, khóa và quan hệ

Trong **Diagram View** hoặc màn hình quản lý relationships:

Trước khi tạo quan hệ và measures, đặt **tên bảng trong Data Model** nhất quán với các ví dụ DAX ở mục 11: đổi `tblSalesLines` thành `FactSalesLine`, `tblTargets` thành `FactTarget`, `tblStores` thành `DimStore`, `tblMonths` thành `DimMonth` và `tblProducts` thành `DimProduct` (hoặc giữ tên gốc nhưng sửa **toàn bộ** công thức DAX/relationships tương ứng). Tên Excel Table nguồn và tên bảng đã tải vào Data Model có thể khác nhau.

- Kết nối DimStore → cả hai fact bằng StoreCode.
- Kết nối DimMonth → cả hai fact bằng MonthKey.
- Kết nối DimProduct → FactSalesLine bằng ProductCode.
- Kiểm tra chiều **1 → nhiều** theo khóa dimension duy nhất.
- **Không** nối FactSalesLine trực tiếp với FactTarget.

Nếu không tạo được relationship, kiểm tra **khóa phía một có trùng/NULL**, kiểu dữ liệu hai phía, khác biệt khoảng trắng hoặc giá trị không tìm thấy.

### Bước 5 — Tạo measures và PivotTable

Tạo measures DAX từ đúng fact, sau đó dùng **Insert → PivotTable** và chọn **Data Model/Use this workbook’s Data Model** khi bản Excel hỗ trợ. Dùng trường Rows/Columns từ dimension, Values là measures.

### Bước 6 — Đối soát và lưu phiên bản

Đối chiếu với bảng chuẩn ở mục 5, thêm kiểm thử theo bộ lọc, lưu phiên bản workbook, ngày cập nhật, người sở hữu và cách Refresh. Đừng coi mô hình hoàn thành chỉ vì sơ đồ relationship có các đường nối.

## 11. DAX measure khác calculated column như thế nào?

**DAX** (*Data Analysis Expressions*) là ngôn ngữ biểu thức sử dụng trong các mô hình dữ liệu dạng tabular. Với bài toán nhiều fact, **measures** đặc biệt quan trọng vì tính kết quả theo **filter context** khi người dùng đổi cửa hàng/tháng trên PivotTable.

| Đặc điểm | Calculated column | Measure |
|---|---|---|
| Thời điểm đánh giá chính | Khi xử lý/tính toán cột trong model theo từng dòng. | Khi truy vấn PivotTable/visual theo bộ lọc. |
| Mức chi tiết | Một giá trị trên mỗi dòng của bảng. | Một kết quả tổng hợp ở ngữ cảnh hiện tại. |
| Ví dụ | `NetLineVND` tính từ số lượng, giá và giảm giá dòng. | Tổng doanh thu PAID, mục tiêu, AOV, tỷ lệ đạt. |
| Lưu trữ | Thường làm tăng dữ liệu lưu trong model. | Không phải một cột giá trị trên từng bản ghi. |
| Rủi ro | Sao chép target cấp tháng xuống từng dòng và bị cộng lặp. | Sai ngữ cảnh khi dùng bộ lọc không tương thích với grain. |

Với `NetLineVND`, có thể tính trước trong Power Query khi cần kiểm tra dòng. Với `Net Sales`, `Target`, `Attainment`, nên ưu tiên **measure**.

### 11.1. DAX measures cho ví dụ

Trong các đoạn dưới đây, cú pháp `Tên measure = biểu thức` trình bày **định nghĩa logic**. Khi tạo trong **Power Pivot → Measures → New Measure**, nhập tên ở trường tên và phần biểu thức theo giao diện; không nhất thiết dán nguyên dòng khai báo vào một ô worksheet. Dấu phân cách đối số DAX có thể phụ thuộc locale/cấu hình phiên bản.

**Doanh thu thuần của các dòng PAID:**

~~~dax
Net Sales VND =
CALCULATE(
    SUM(FactSalesLine[NetLineVND]),
    FactSalesLine[Status] = "PAID"
)
~~~

**Mục tiêu doanh thu ở FactTarget:**

~~~dax
Sales Target VND =
SUM(FactTarget[TargetVND])
~~~

**Chênh lệch:**

~~~dax
Target Gap VND =
[Net Sales VND] - [Sales Target VND]
~~~

**Mức hoàn thành:**

~~~dax
Target Attainment =
DIVIDE(
    [Net Sales VND],
    [Sales Target VND]
)
~~~

**Số đơn PAID duy nhất:**

~~~dax
Paid Orders =
CALCULATE(
    DISTINCTCOUNT(FactSalesLine[OrderID]),
    FactSalesLine[Status] = "PAID"
)
~~~

**Giá trị đơn trung bình (AOV):**

~~~dax
AOV VND =
DIVIDE(
    [Net Sales VND],
    [Paid Orders]
)
~~~

**Ý nghĩa:**

- `CALCULATE` áp điều kiện trạng thái PAID lên phép tính trong ngữ cảnh đang xét.
- `SUM` tính trên cột tiền của **đúng fact**.
- `DISTINCTCOUNT` đếm mã đơn khác nhau, không đếm dòng hàng.
- `DIVIDE` trả **BLANK** theo mặc định khi mẫu số bằng 0 hoặc BLANK, tránh kết quả vô nghĩa; trong báo cáo cần giải thích trường hợp không áp dụng.
- Các phép lọc từ **DimStore** và **DimMonth** đi qua relationships đến cả FactSalesLine và FactTarget.

**Lưu ý nghiệp vụ:** trong thực tế khi trạng thái đơn có lịch sử hoặc nhiều nguồn, cần xác nhận `Status = PAID` ở mức dòng có đủ để xác định một đơn hợp lệ ở thời điểm báo cáo hay chưa. Ví dụ học tập giả định một trạng thái hiện hành nhất quán cho toàn bộ dòng của mỗi đơn.

### 11.2. Vì sao measure có thể dùng lại trên nhiều PivotTable?

Cùng measure `Net Sales VND` có thể được xem:

- Theo **Region** từ DimStore.
- Theo **MonthLabel** từ DimMonth.
- Theo **ProductGroup** từ DimProduct.
- Theo **StoreName × MonthLabel**.

Excel tính lại measure theo **filter context** của từng ô PivotTable. Không cần tạo một cột tiền riêng cho mỗi cách nhóm.

## 12. Tạo PivotTable Actual vs Target với trường từ dimension

Một PivotTable thích hợp cho bảng mẫu:

- **Rows:** `DimStore[StoreName]`.
- **Columns:** `DimMonth[MonthLabel]` (đặt thứ tự đúng theo MonthKey/MonthStart).
- **Values:** `[Net Sales VND]`, `[Sales Target VND]`, `[Target Gap VND]`, `[Target Attainment]`.
- **Filters/Slicers:** Region từ DimStore, Month từ DimMonth nếu cần.

Kết quả phải khớp mục 5: **2.390.000 / 2.600.000 VND**, khoảng thiếu **210.000 VND**, mức đạt **91,92%**.

### 12.1. Chỉ dùng khóa cửa hàng từ fact có được không?

Nếu kéo `FactSalesLine[StoreCode]` vào Rows nhưng muốn hiển thị measure target ở FactTarget, lọc đó có thể **không lan sang FactTarget** theo quan hệ một chiều từ dimension xuống fact. Kết quả có thể là **mục tiêu toàn phạm vi bị lặp** trên nhiều hàng cửa hàng hoặc số khó diễn giải.

**Quy tắc:** dùng `DimStore`, `DimMonth` làm bộ lọc/nhóm chung. Dùng cột fact khi câu hỏi thực sự chỉ thuộc fact đó và đã biết ảnh hưởng của ngữ cảnh.

### 12.2. Cẩn trọng với Grand Total

PivotTable có thể **tính lại measure ở ngữ cảnh toàn bộ**, không chỉ cộng những con số nhìn thấy ở từng ô. Đây là hành vi đúng cho nhiều chỉ số:

- `Net Sales VND` và `Sales Target VND` thường cộng được theo cặp cửa hàng–tháng khác nhau.
- `Target Attainment` tính lại **tổng doanh thu / tổng mục tiêu**, không cộng tỷ lệ.
- `Paid Orders` đếm đơn duy nhất trên toàn tập, không nhất thiết là tổng các distinct count theo sản phẩm.

Không coi sự khác nhau giữa Grand Total và tổng các tỷ lệ/dòng hiển thị là lỗi của Data Model; phải xem **tính cộng được** của chỉ số.

## 13. Bộ lọc sản phẩm: nguy cơ so Actual cấp sản phẩm với Target toàn cửa hàng

`DimProduct` chỉ có quan hệ với `FactSalesLine`, **không có** quan hệ với `FactTarget`. Đây là quyết định **đúng theo grain**: target chỉ có cửa hàng–tháng, chưa có sản phẩm.

Giả sử trên PivotTable người dùng chọn `ProductCode = P01`:

- `[Net Sales VND]` bị lọc chỉ còn doanh thu của P01.
- `[Sales Target VND]` **không được lọc theo P01**, vì fact target không có ProductCode.
- Nếu hiện `[Target Attainment]` không có cảnh báo, nó có thể trở thành **doanh thu P01 / mục tiêu toàn cửa hàng**, **không phải mức đạt mục tiêu P01**.

### 13.1. Doanh thu theo sản phẩm trên dữ liệu mẫu

| Sản phẩm | Doanh thu PAID (VND) | Số đơn chứa sản phẩm |
|---|---:|---:|
| P01 | 1.040.000 | 4 |
| P02 | 780.000 | 3 |
| P03 | 570.000 | 3 |
| **Tổng doanh thu** | **2.390.000** | **8 đơn khác nhau trong toàn bộ tập** |

Tổng số đơn hiển thị theo sản phẩm là **4 + 3 + 3 = 10**, trong khi toàn bộ có **8 đơn duy nhất**, vì O101 và O106 có **cả P01 lẫn P02**. Số đơn duy nhất **không cộng được qua các nhóm sản phẩm chồng lấn**.

### 13.2. Cách xử lý đúng

Tùy mục tiêu:

1. **Báo cáo doanh thu theo sản phẩm:** chỉ hiển thị actual và các chỉ số **có ý nghĩa ở cấp sản phẩm**; không đưa target cửa hàng–tháng sang mà không giải thích.
2. **Báo cáo đạt mục tiêu cửa hàng:** giữ bộ lọc **cửa hàng–tháng**, không dùng slicer sản phẩm tác động vào KPI đạt mục tiêu chung nếu thiết kế không cho phép.
3. **Muốn có mục tiêu sản phẩm:** xây **bảng phân bổ/FactProductTarget** được nghiệp vụ phê duyệt ở grain `StoreCode + MonthKey + ProductCode`, đối soát tổng phân bổ với mục tiêu cửa hàng–tháng và định nghĩa thời gian hiệu lực.
4. **Guardrail trong measure/UI:** khi có bộ lọc sản phẩm, có thể trả **BLANK/N/A** cho mục tiêu hoặc tỷ lệ đạt cấp cửa hàng và hiển thị thông báo “Chưa có mục tiêu ở mức sản phẩm”. Cần kiểm thử đủ trường ProductCode, ProductGroup, ProductName, slicer và đường lọc thực tế.

**Không tự chia đều mục tiêu cho ba sản phẩm**, cũng không dùng tỷ trọng doanh thu thực tế để phân bổ target rồi tuyên bố đó là “kế hoạch sản phẩm” nếu không có phê duyệt; làm như vậy sử dụng kết quả để định nghĩa mục tiêu sau khi sự việc đã xảy ra.

## 14. Cột ngày theo ngày và mục tiêu theo tháng: khác grain về thời gian

Trong thực tế, `FactSalesLine` có thể có `PaidDate` theo ngày/giờ còn `FactTarget` chỉ có mục tiêu tháng. Ví dụ học tập sử dụng `MonthKey` cho cả hai để **so mục tiêu theo tháng**.

### 14.1. Chọn cấp thời gian chung

Để so actual với target tháng:

- Chuẩn hóa ngày giao dịch về **múi giờ nghiệp vụ**.
- Tạo `MonthKey` như **202610** cho mọi dòng thuộc tháng 10.
- Dùng `DimMonth` chung lọc cả hai fact.
- Không so actual **1–15/10** với target **cả tháng 10** rồi gọi là tỷ lệ đạt mục tiêu đến ngày 15.

Nếu cần báo cáo theo ngày, có thể thêm **DimDate** lọc FactSalesLine theo ngày, nhưng mục tiêu tháng **không tự phân bổ xuống ngày**. Khi một bộ lọc ngày chỉ làm actual thay đổi còn target đứng nguyên, tỷ lệ trở nên không tương thích về thời gian.

### 14.2. Khi nào được so tiến độ trong tháng?

Chỉ khi nghiệp vụ có:

- **Target-to-date** theo lịch ngày hoặc quy tắc phân bổ được duyệt.
- Cùng mốc chốt/coverage dữ liệu hai phía.
- Phân biệt **actual MTD**, **mục tiêu lũy kế** và **dự phóng cuối tháng**.
- Kiểm thử biến động cuối tuần, mùa vụ, ngày nghỉ và kỳ thiếu dữ liệu.

Không mặc định `TargetMonth / số ngày tháng` là mục tiêu mỗi ngày nếu kế hoạch thực tế không phân bổ đều.

### 14.3. Trường hợp một cửa hàng chưa có doanh thu

Nếu FactTarget có mục tiêu cho một cặp cửa hàng–tháng nhưng FactSalesLine không có dòng:

- Dùng **dimension** để cặp cửa hàng–tháng có thể được biểu diễn trong phân tích.
- Xem **trạng thái dữ liệu** trước: không có giao dịch được xác minh → doanh thu có thể là **0**; chưa nhận nguồn → **UNKNOWN/PARTIAL**, không được dùng 0.
- Không dùng **INNER JOIN từ FactTarget sang FactSalesLine** rồi làm mất những cửa hàng có target nhưng chưa phát sinh giao dịch.
- Kiểm tra cách PivotTable hiển thị các tổ hợp chưa có dữ liệu, đặc biệt tùy chọn show items with no data và measure trả BLANK.

## 15. Mô hình nhiều fact không giải quyết thay phân quyền và chất lượng dữ liệu

Data Model có thể tổng hợp đúng **những dòng được nạp**, nhưng không tự chứng minh rằng:

- Mọi cửa hàng đã gửi đủ dữ liệu.
- Tháng mới đã được chốt.
- Dữ liệu chỉ gồm giao dịch trong phạm vi tài khoản được phép xem.
- Mục tiêu đã đúng phiên bản.
- Bảng dòng hàng không còn bản ghi trùng.
- Doanh thu không bị lặp do nguồn snapshot cập nhật lại.

### 15.1. Quy tắc trạng thái cần đi cùng measure

| Tình trạng | Cách xử lý trước khi công bố KPI |
|---|---|
| **COMPLETE** | Có thể tính actual/target, nếu khóa và mục tiêu hợp lệ. |
| **ZERO_CONFIRMED** | Có thể hiện doanh thu 0 khi xác minh đầy đủ, target vẫn có ý nghĩa. |
| **NOT_YET_RECEIVED** | Không tự đổi thành 0 hoặc “0% hoàn thành”. |
| **PARTIAL** | Gắn nhãn tạm; không xếp hạng chính thức cùng kỳ hoàn chỉnh. |
| **TARGET_MISSING** | Không tính attainment; báo thiếu mục tiêu. |
| **TARGET_DUPLICATE** | Chặn công bố cho tới khi giải quyết phiên bản/khóa. |
| **QUERY/REFRESH_ERROR** | Cảnh báo số liệu có thể cũ, không coi là số mới nhất. |

**Kết luận về bảo mật:** Một workbook Excel có thể chứa dữ liệu chi tiết trong Data Model/Pivot cache; ẩn sheet hoặc chỉ cho người dùng chọn slicer không phải **bảo mật theo dòng đáng tin cậy**. Cần thực thi phân quyền ở nguồn hoặc quy trình cấp phát dữ liệu, workbook phù hợp phạm vi của người nhận. Nếu yêu cầu RLS tập trung/chia sẻ nhiều vai trò, cân nhắc nền tảng BI được quản trị phù hợp.

## 16. Mục tiêu có nhiều phiên bản: thêm chiều kịch bản đúng cách

Thực tế FactTarget có thể chứa:

| StoreCode | MonthKey | Scenario | TargetVND |
|---|---:|---|---:|
| HN01 | 202610 | ORIGINAL | 800.000 |
| HN01 | 202610 | REVISED | 850.000 |

Nếu nạp **hai dòng** mà measure `SUM(TargetVND)` không lọc Scenario, tổng mục tiêu HN01–10/2026 sẽ sai thành **1.650.000 VND**. Quy tắc cần là:

- **Chỉ nạp một phiên bản được duyệt** khi dashboard chỉ phục vụ kế hoạch hiện hành; hoặc
- Thêm `DimScenario` có một dòng/scenario, dùng bộ lọc kịch bản và chỉ công bố metric khi **một scenario được chọn rõ**.

Nếu bản kế hoạch được sửa trong tháng, phải xác định **mục tiêu ban đầu**, **mục tiêu hiệu chỉnh** và việc so kỳ lịch sử. Không tự lấy bản mới nhất theo thứ tự file mà không có tiêu chí hiệu lực và phê duyệt.

Một khi grain của FactTarget là **Store×Month×Scenario**, khóa duy nhất cũng phải mở rộng theo scenario; kiểm tra trùng chỉ dựa `Store+Month` sẽ báo sai.

## 17. Refresh: các bảng có thể cập nhật lệch nhau

Một mô hình đúng hôm nay có thể trở nên không đáng tin sau refresh nếu fact bán hàng đã cập nhật nhưng target hoặc dimension chưa cập nhật.

### 17.1. Quy trình refresh có kiểm soát

1. Ghi nhận **dataset_version/batch ID** cho dữ liệu doanh thu và mục tiêu.
2. Làm mới các nguồn qua Power Query/Connections theo lịch và thứ tự thích hợp.
3. Kiểm tra số dòng, số khóa, tổng PAID và kỳ/chốt của FactSalesLine.
4. Kiểm tra tính duy nhất `StoreCode+MonthKey` (hoặc thêm Scenario) và tổng FactTarget.
5. Kiểm tra mọi khóa fact đã có trong DimStore, DimMonth, DimProduct; không vô tình rơi vào nhóm **(blank)** do khóa mồ côi.
6. Refresh mô hình/PivotTable; đối soát các KPI và test case trọng yếu.
7. Ghi **source cutoff**, **published_at**, thời điểm refresh Excel và phiên bản metric.
8. Chỉ công bố khi các thành phần đã qua kiểm tra chất lượng và thuộc kỳ/phạm vi hợp lệ.

**Refresh All** là lệnh thao tác, **không phải bằng chứng** dữ liệu đã đầy đủ hoặc đúng mốc. Khi một nguồn lỗi và nguồn khác cập nhật, nên cảnh báo hoặc không công bố so actual/target mới nếu hai phiên bản không thể so sánh.

### 17.2. Khi thêm cửa hàng, sản phẩm hoặc tháng mới

- Bổ sung khóa mới vào đúng dimension, đảm bảo duy nhất.
- Chốt mục tiêu tương ứng nếu có; không tự tạo TargetVND = 0.
- Kiểm tra các relationship còn hợp lệ sau nạp.
- Đối soát tổng tiền trước/sau refresh; điều tra chênh lệch theo batch và kỳ.
- Kiểm tra trang Pivot/Charts, slicer, bản export và quyền truy cập.

## 18. Lỗi mô hình thường gặp và cách nhận diện

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
|---|---|---|
| Target cao gấp nhiều lần | Merge mục tiêu cửa hàng–tháng xuống từng dòng hàng rồi SUM. | Tách FactTarget, dùng dimension chung; đối soát 2,6 triệu vs 8,6 triệu. |
| Mỗi cửa hàng hiển thị cùng target tổng | Rows lấy StoreCode từ FactSalesLine thay vì DimStore. | Dùng bảng chiều chung và kiểm tra đường lọc. |
| Không tạo được relationship | Bảng chiều có khóa trùng, NULL hoặc kiểu khóa không khớp. | Sửa uniqueness/kiểu, kiểm tra mã không có trong danh mục. |
| Một số dòng vào nhóm (blank) | Khóa ở fact không có trong bảng chiều. | Kiểm tra orphan keys trước khi refresh. |
| Distinct Count bằng Count | Đếm LineID hoặc chưa dùng measure DISTINCTCOUNT(OrderID). | Xác định grain; O101/O106 lặp hợp lệ. |
| Tổng đơn theo sản phẩm lớn hơn toàn bộ | Một đơn có nhiều nhóm sản phẩm. | Không cộng các distinct count theo nhóm chồng lấn. |
| Target đứng nguyên khi chọn sản phẩm | Target không có ProductCode. | Ẩn/ghi N/A mục tiêu khi drill product hoặc thêm target cấp sản phẩm có phê duyệt. |
| Target đổi khi chỉ lọc fact hàng | Quan hệ/measure tạo đường lọc không dự kiến hoặc DAX can thiệp. | Kiểm tra mô hình và filter context; dùng slicer từ dimensions. |
| Tỷ lệ đạt tổng không bằng trung bình các ô | Đây có thể là **hành vi đúng** của tỷ lệ từ tổng. | Kiểm tra numerator/denominator, không bình quân % không trọng số. |
| Hai bản kế hoạch bị cộng | FactTarget có nhiều Scenario/Version. | Chọn một bản hoặc thêm dimension kịch bản và ngữ cảnh. |
| Kỳ chưa nhận dữ liệu hiển thị 0% đạt | BLANK/thiếu fact bị ép thành 0. | Dùng quality status, chặn KPI không đủ kỳ. |
| PivotTable thiếu tháng mới | DimMonth chưa có kỳ hoặc cache chưa refresh. | Kiểm tra dimension, phạm vi nguồn và refresh. |
| Model chạy chậm, workbook rất lớn | Dữ liệu chi tiết quá mức cần thiết, cột text dài, calculated columns lặp hoặc nhiều relationship dư. | Cắt cột không cần, chuẩn hóa, cân nhắc tổng hợp/warehouse. |
| Workbook lọc vùng nhưng vẫn chứa dữ liệu toàn doanh nghiệp | Slicer không phải cơ chế phân quyền. | Giới hạn dữ liệu ở nguồn/phân phối đúng quyền. |

## 19. Khi nào chuyển Data Model sang nền tảng BI khác?

Một Data Model trong Excel có thể là bước chuyển hữu ích từ workbook thủ công sang **semantic model**. Những nguyên tắc quan trọng vẫn giữ nguyên:

| Nhu cầu | Excel Power Pivot/Data Model | Mô hình BI tập trung |
|---|---|---|
| Phân tích cá nhân/nhóm nhỏ | Thường phù hợp nếu phiên bản Excel hỗ trợ. | Có thể quá nặng cho tác vụ đơn giản. |
| Nhiều fact và dimensions | Hỗ trợ mô hình quan hệ và DAX. | Cũng là thiết kế cốt lõi trong nhiều nền tảng. |
| Cập nhật liên tục quy mô lớn | Cần quản lý refresh và dung lượng workbook. | Có khả năng tổ chức refresh, giám sát và phân phối ở quy mô lớn hơn tùy kiến trúc. |
| Chia sẻ nhiều vai trò và phân quyền | Workbook cục bộ đòi hỏi quy trình bảo vệ nguồn/phân phối. | Có thể cung cấp kiểm soát quyền và mô hình dữ liệu tập trung. |
| Định nghĩa KPI thống nhất toàn tổ chức | Có thể lưu measure trong workbook nhưng dễ phân tán phiên bản. | Có lợi thế quản trị measure tập trung khi triển khai đúng. |
| Audit dữ liệu và thay đổi target | Có thể thực hiện với quy trình bổ sung. | Có thể tích hợp lineage, log, kiểm tra chất lượng và CI/CD phù hợp. |

**Power BI** sử dụng mô hình dữ liệu tabular/DAX tương đồng về nhiều nguyên lý. **Tableau** và **Looker** cũng cần xác định đúng grain, relationships/joins và semantics của metric, dù cách cấu hình khác nhau. Không chuyển nguyên một phép Merge sai grain sang công cụ mới rồi mong số tự đúng.

## 20. Quy trình ra quyết định: dùng hay không dùng Data Model?

Một quy trình thực hành có thể mô tả:

~~~mermaid
flowchart TD
    A["Xác định KPI và grain của từng nguồn"] --> B{"Có một bảng duy nhất đủ mọi KPI ở grain đúng?"}
    B -- "Có" --> C["Excel Table + PivotTable có thể đủ"]
    B -- "Không" --> D{"Các nguồn có cùng schema và cùng grain?"}
    D -- "Có" --> E["Append/chuẩn hóa rồi Pivot"]
    D -- "Không" --> F{"Có thể tổng hợp trước đến cùng grain và không mất yêu cầu phân tích?"}
    F -- "Có" --> G["Tổng hợp đúng grain; Merge có kiểm soát hoặc Pivot"]
    F -- "Không" --> H["Data Model: giữ các fact riêng và dimension chung"]
    H --> I["Relationships, DAX measures, filter-context tests"]
    I --> J["Đối soát KPI, refresh, quyền và công bố"]
~~~

Quy trình là **gợi ý lựa chọn thiết kế**, không phải tiêu chuẩn bắt buộc. Ngay cả khi câu trả lời “có thể tổng hợp trước”, Data Model vẫn có thể tốt hơn nếu nguồn cần tái sử dụng, mở rộng nhiều chiều hoặc phát hành nhiều báo cáo.

### 20.1. Bộ câu hỏi đánh giá trước khi chốt

1. Có bao nhiêu **fact**, mỗi fact ở grain nào?
2. KPI nào cần đọc trên **từng fact**? KPI nào phải kết hợp nhiều fact?
3. Các fact có các **dimension dùng chung** nào?
4. Nếu Merge, mỗi cặp khóa có tối đa bao nhiêu bản ghi ở hai phía?
5. Có target theo **sản phẩm** hay chỉ theo **cửa hàng–tháng**?
6. Số đơn cần **Distinct Count** hay có thể Count dòng?
7. Khi lọc theo cửa hàng/tháng/sản phẩm/ngày, measure nào **được phép thay đổi**?
8. Mẫu số 0, kỳ thiếu và mục tiêu không có phải hiển thị thế nào?
9. Ai cần cập nhật, ai cần xem, workbook có chứa dữ liệu vượt quyền hay không?
10. Có kế hoạch đối soát và phiên bản metric/target khi refresh không?

Nếu chưa trả lời được những câu này, chưa nên đưa biểu đồ vào dashboard quản trị.

## 21. Bộ kiểm thử chấp nhận mô hình

| ID | Tình huống kiểm thử | Kết quả bắt buộc |
|---|---|---|
| T01 | Nạp FactSalesLine gốc | **12 dòng**, 12 LineID duy nhất; 10 dòng PAID. |
| T02 | Kiểm tra FactTarget | **4 dòng**, mỗi Store×Month một mục tiêu, tổng **2.600.000 VND**. |
| T03 | Sum doanh thu PAID toàn kỳ | **2.390.000 VND**, không tính CANCELLED/REFUNDED. |
| T04 | Distinct Count OrderID PAID | **8 đơn**, không nhầm 10 dòng hàng. |
| T05 | Pivot theo DimStore×DimMonth | HN01 tháng 10 **730.000**, DN01 tháng 10 **1.160.000**, HN01 tháng 11 **300.000**, DN01 tháng 11 **200.000**. |
| T06 | Target theo cùng dimension | **800.000 / 1.200.000 / 350.000 / 250.000 VND** theo bốn cặp khóa. |
| T07 | Tổng Gap và attainment | Gap **−210.000 VND**, mức đạt **91,92%**. |
| T08 | Slicer vùng Bắc | Chỉ HN01, doanh thu **1.030.000**, target **1.150.000**. |
| T09 | Slicer tháng 10 | Actual **1.890.000**, target **2.000.000**, đạt **94,50%**. |
| T10 | Drill theo sản phẩm | Tổng doanh thu theo sản phẩm đúng; **không coi target cửa hàng–tháng là target sản phẩm**. |
| T11 | Distinct Count theo sản phẩm | 4 + 3 + 3 = 10 nhưng Grand Total đúng **8**. |
| T12 | Tạo thử Merge fact-to-fact ở phạm vi PAID | Phát hiện target sai **8.600.000 VND**; không dùng để công bố. |
| T13 | Thêm bản ghi target cùng khóa/tháng/phiên bản | Kiểm tra khóa chặn cộng trùng target trước công bố. |
| T14 | Xóa một mã cửa hàng trong DimStore | Phát hiện khóa fact không ánh xạ; không lặng lẽ mất doanh thu. |
| T15 | Đổi slicer sang tháng chưa chốt | Hiện PARTIAL/UNKNOWN phù hợp; không tự báo 0%. |
| T16 | Refresh một fact thất bại | Cảnh báo stale/mismatch phiên bản; không coi số cũ là mới. |
| T17 | Kiểm tra bộ lọc từ cột fact thay vì dimension | Nhận diện target không bị lọc đúng hoặc kết quả không thể so sánh. |
| T18 | Xuất/di chuyển workbook | Giữ đơn vị, kỳ chốt, phạm vi và không làm lộ dữ liệu ngoài quyền. |

Đây là **bộ tiêu chí kiểm thử minh họa**. Với hệ thống thật, bổ sung test cho dữ liệu lớn, performance, bản kế hoạch thay đổi, số lượng khóa tăng và điều kiện quyền riêng của tổ chức.

## 22. Bài tập độc lập: hai cửa hàng, hai tháng, mục tiêu một cấp cao hơn

Bài tập dưới đây **độc lập** với bộ dữ liệu HN01/DN01. Một công ty có **hai cửa hàng A và B**, hai kỳ **01 và 02/2027**, sản phẩm P1/P2/P3. Tất cả tiền là **VND**, các tháng đã chốt và đủ dữ liệu cho bài tập.

### 22.1. FactSalesLine

| LineID | OrderID | StoreCode | MonthKey | ProductCode | NetLineVND | Status |
|---|---|---|---:|---|---:|---|
| R01 | Q01 | A | 202701 | P1 | 100.000 | PAID |
| R02 | Q01 | A | 202701 | P2 | 50.000 | PAID |
| R03 | Q02 | A | 202701 | P1 | 200.000 | PAID |
| R04 | Q03 | B | 202701 | P3 | 300.000 | PAID |
| R05 | Q04 | A | 202702 | P2 | 120.000 | PAID |
| R06 | Q05 | B | 202702 | P1 | 80.000 | PAID |
| R07 | Q05 | B | 202702 | P3 | 70.000 | PAID |
| R08 | Q06 | B | 202702 | P2 | 100.000 | CANCELLED |
| R09 | Q07 | A | 202702 | P1 | 90.000 | REFUNDED |

### 22.2. FactTarget

| StoreCode | MonthKey | TargetVND |
|---|---:|---:|
| A | 202701 | 400.000 |
| B | 202701 | 350.000 |
| A | 202702 | 150.000 |
| B | 202702 | 180.000 |

`DimStore` chứa A và B; `DimMonth` chứa 202701 và 202702; `DimProduct` chứa P1, P2 và P3; tất cả khóa dimension là duy nhất.

### 22.3. Yêu cầu thực hành

1. Xác định grain và khóa duy nhất của hai fact; giải thích vì sao `OrderID` được phép lặp.
2. Vẽ mô hình relationship: các dimension nào lọc cả hai fact, dimension nào chỉ lọc một fact?
3. Tính tổng doanh thu **PAID**, mục tiêu, gap và phần trăm đạt toàn kỳ.
4. Lập bảng Actual/Target theo **cửa hàng × tháng**, tổng theo tháng và cửa hàng.
5. Tính số dòng PAID, số đơn PAID duy nhất và AOV.
6. Nếu Merge FactTarget vào các dòng PAID theo Store×Month rồi SUM Target, tổng sai là bao nhiêu?
7. Tính doanh thu PAID theo P1/P2/P3 và số đơn duy nhất chứa từng sản phẩm; tại sao tổng số đơn theo sản phẩm lớn hơn số đơn chung?
8. Khi lọc P1, có nên đặt nhãn “% đạt mục tiêu sản phẩm P1” cho measure actual/target ban đầu không? Vì sao?
9. Nếu người dùng chọn tháng 03/2027 chưa có dữ liệu, có được tự báo actual 0, target 0 và đạt 100% không?
10. Nêu tối thiểu **sáu test case** trước khi công bố PivotTable từ Data Model.

### 22.4. Gợi ý tự đối chiếu

**Câu 1–2.** FactSalesLine ở **một dòng hàng/LineID**, FactTarget ở **một cửa hàng×tháng**. Q01 và Q05 có hai dòng hàng hợp lệ. DimStore và DimMonth liên kết **một-nhiều với cả hai fact**; DimProduct chỉ liên kết FactSalesLine. Không nối fact-to-fact.

**Câu 3.**

~~~text
Doanh thu PAID
= 100.000 + 50.000 + 200.000 + 300.000
  + 120.000 + 80.000 + 70.000
= 920.000 VND

Target = 400.000 + 350.000 + 150.000 + 180.000
       = 1.080.000 VND

Gap = 920.000 − 1.080.000 = −160.000 VND
Attainment = 920.000 / 1.080.000 ≈ 85,19%
~~~

**Câu 4.**

| StoreCode | MonthKey | Actual PAID | Target | Gap |
|---|---:|---:|---:|---:|
| A | 202701 | **350.000** | **400.000** | −50.000 |
| B | 202701 | **300.000** | **350.000** | −50.000 |
| A | 202702 | **120.000** | **150.000** | −30.000 |
| B | 202702 | **150.000** | **180.000** | −30.000 |
| **Tổng** | | **920.000** | **1.080.000** | **−160.000** |

~~~text
Tháng 01: Actual 650.000, Target 750.000
Tháng 02: Actual 270.000, Target 330.000

Cửa hàng A: Actual 470.000, Target 550.000
Cửa hàng B: Actual 450.000, Target 530.000
~~~

**Câu 5.** Có **7 dòng PAID** thuộc **5 đơn duy nhất** (Q01–Q05). AOV = **920.000 / 5 = 184.000 VND/đơn**. Không chia cho 7 dòng hàng.

**Câu 6.** Khi join target vào 7 dòng PAID:

~~~text
A tháng 01: 3 dòng × 400.000 = 1.200.000
B tháng 01: 1 dòng × 350.000 =   350.000
A tháng 02: 1 dòng × 150.000 =   150.000
B tháng 02: 2 dòng × 180.000 =   360.000

Tổng target sau join = 2.060.000 VND
Target đúng           = 1.080.000 VND
Bị cộng thừa          =   980.000 VND
~~~

**Câu 7.**

| Sản phẩm | Doanh thu PAID | Đơn duy nhất có sản phẩm |
|---|---:|---:|
| P1 | **380.000** | 3 (Q01, Q02, Q05) |
| P2 | **170.000** | 2 (Q01, Q04) |
| P3 | **370.000** | 2 (Q03, Q05) |
| **Tổng tiền** | **920.000** | **5 đơn duy nhất toàn bộ** |

Tổng đếm theo sản phẩm **3+2+2 = 7** lớn hơn **5** vì Q01 và Q05 xuất hiện ở hai sản phẩm khác nhau. **Tổng distinct count** không thể cộng đơn giản theo các nhóm sản phẩm chồng lấn.

**Câu 8.** **Không.** FactTarget chỉ ở cấp Store×Month, không có P1. Chọn P1 làm actual giảm nhưng target giữ nguyên cấp cửa hàng–tháng. Cần có phân bổ mục tiêu sản phẩm được duyệt hoặc không hiển thị attainment ở cấp sản phẩm.

**Câu 9.** **Không.** Nếu tháng 03 không có dữ liệu, phải phân biệt chưa có kỳ, nguồn chưa nhận, kỳ chưa chốt và zero thật; không gán target 0/actual 0 rồi suy đạt 100%.

**Câu 10.** Ví dụ kiểm thử:

1. 9 LineID nguồn duy nhất, 7 dòng PAID; OrderID có lặp hợp lệ.
2. Bốn cặp Store×Month của FactTarget duy nhất, tổng **1.080.000**.
3. Doanh thu PAID **920.000**, không tính CANCELLED/REFUNDED.
4. Paid Orders **5**, không nhầm 7 dòng.
5. Kết quả từng ô A/B × tháng khớp bảng đáp án.
6. Gap/Attainment tổng đúng **−160.000/85,19%**.
7. Lọc P1 không hiện target sản phẩm giả.
8. Kiểm tra tháng thiếu, khóa orphan, refresh và quyền phân phối workbook.

## 23. Checklist trước khi chọn và công bố Data Model

- [ ] Đã xác định **câu hỏi quyết định** và KPI cần so trên các nguồn.
- [ ] Mỗi bảng có mô tả **một dòng là gì (grain)**, khóa và trạng thái dữ liệu.
- [ ] Đã thử phương án đơn giản: PivotTable một nguồn, Append cùng grain, Merge dimension 1:1/many-to-one.
- [ ] Đã chỉ rõ vì sao **nhiều fact khác grain** cần giữ riêng để không nhân số.
- [ ] FactSalesLine và FactTarget được kiểm tra độc lập về số dòng và tổng.
- [ ] Mọi dimension có **khóa duy nhất, đúng kiểu**, bao phủ khóa tham chiếu từ facts.
- [ ] Relationships ưu tiên **dimension → fact**, không nối fact-to-fact tùy tiện.
- [ ] Slicer/Rows/Columns dùng dimension chung khi cần lọc nhiều facts.
- [ ] Measures DAX tính tiền và số đơn đúng bảng; `Distinct Count` không bị nhầm `Count`.
- [ ] Target không bị cộng lặp theo giao dịch, sản phẩm hoặc ngày.
- [ ] Không công bố **% đạt mục tiêu sản phẩm/ngày** nếu target chỉ có cấp cửa hàng–tháng.
- [ ] Tỷ lệ tổng được tính từ **tổng tử số/tổng mẫu số**, không lấy trung bình tùy tiện.
- [ ] Đã kiểm soát target theo **phiên bản/kịch bản** và ngày hiệu lực.
- [ ] Zero thật, dữ liệu thiếu, kỳ tạm, lỗi refresh và mục tiêu không hợp lệ được phân biệt.
- [ ] Có test cases cho **fanout, orphan keys, trùng khóa, kho dữ liệu chưa đủ kỳ**.
- [ ] Đã đối soát trên nhiều filter context: toàn kỳ, theo cửa hàng, theo tháng, theo sản phẩm.
- [ ] Đã kiểm tra khả năng Refresh Power Query/Data Model/PivotTable và dấu thời điểm công bố.
- [ ] Quyền được thực thi ở **nguồn/phân phối**, không chỉ bằng slicer/ẩn sheet.
- [ ] Workbook được lưu tên phiên bản, nguồn, metric definitions, người sở hữu và phạm vi áp dụng.
- [ ] Người dùng hiểu Data Model **giữ các grain đúng**, chứ không tự giải quyết mọi khác biệt nghiệp vụ.

**Ghi nhớ:** Hãy chọn **Excel Data Model/Power Pivot** khi bài toán yêu cầu nhiều bảng fact **có mức chi tiết khác nhau** nhưng phải được phân tích trong **cùng ngữ cảnh cửa hàng, kỳ hoặc chiều dùng chung**. Giữ mỗi fact ở grain của nó, kết nối qua dimension có khóa duy nhất, tính KPI bằng measures, và kiểm thử mọi bộ lọc làm thay đổi actual/target. Điều làm mô hình đáng tin không phải số bảng hoặc công thức DAX nhiều đến đâu, mà là **đúng grain, đúng quan hệ, đúng tử số–mẫu số, đúng quyền và đúng trạng thái dữ liệu**.
