# Phối hợp filter action và highlight action cho đường đi từ tổng tới chi tiết

## 1. Mục tiêu của luồng tương tác

Một dashboard tổng quan thường cho người xem biết vùng nào có doanh thu cao hoặc thấp. Khi muốn tìm nguyên nhân, họ cần đi tiếp tới khách hàng và đơn hàng cụ thể. Nếu chỉ dùng filter action, các dòng không được chọn sẽ biến mất; nếu chỉ dùng highlight action, người xem vẫn thấy toàn bộ dữ liệu nhưng có thể chưa thu hẹp được phạm vi cần phân tích.

Có thể phối hợp hai hành động theo một luồng hai bước:

1. **Filter action:** chọn một vùng trên biểu đồ tổng quan để giới hạn danh sách khách hàng và đơn hàng thuộc vùng đó.
2. **Highlight action:** chọn một khách hàng trong danh sách đã được giới hạn để làm nổi bật các đơn của khách hàng đó trong bảng chi tiết, đồng thời giữ các đơn khác làm bối cảnh.

Filter action thay đổi tập mark hoặc dòng dữ liệu được hiển thị ở sheet đích. Highlight action thay đổi mức nhấn mạnh trực quan của mark phù hợp; các mark không khớp vẫn còn trên view nhưng được làm mờ. Hai hành động trả lời hai câu hỏi khác nhau: **cần xem tập dữ liệu nào** và **cần chú ý bản ghi nào trong tập đó**.

Trong **BUSINESS_INTELLIGENCE**, dashboard cần giúp người dùng chuyển từ chỉ số tổng hợp sang dữ liệu chi tiết mà vẫn hiểu được phạm vi đang xem. Bài học thuộc chương **Bàn giao dashboard Tableau**, tập trung phối hợp filter action và highlight action, kiểm tra hành vi khi chọn/bỏ chọn và bàn giao quy tắc tương tác cho người sử dụng.

Sau bài học, người học có thể:

1. Phân biệt filter action và highlight action.
2. Thiết kế nguồn, đích và trường liên kết cho từng action.
3. Tạo luồng chọn vùng để lọc khách hàng và đơn hàng.
4. Tạo luồng chọn khách hàng để highlight đơn hàng tương ứng.
5. Kiểm tra trạng thái khi chọn một mark, nhiều mark và bỏ chọn.
6. Nhận biết vì sao highlight không làm giảm số dòng hay thay đổi tổng.
7. Xử lý lỗi do trường ánh xạ, filter mặc định hoặc action chồng lấn.
8. Chuẩn bị hướng dẫn sử dụng và checklist bàn giao dashboard.

## 2. Dữ liệu mẫu và số kiểm soát

Tình huống: nhóm BI xây dựng dashboard bán hàng có biểu đồ doanh thu theo vùng, biểu đồ doanh thu theo khách hàng và bảng đơn hàng. Người quản lý muốn chọn vùng trước, sau đó chọn khách hàng để tìm các đơn liên quan.

Mỗi dòng của bảng dưới đây là một đơn hàng. OrderID là khóa duy nhất; một khách hàng có thể có nhiều đơn hàng.

```csv
OrderID,OrderDate,Region,Customer,Category,Sales
O-001,2026-01-03,North,C-01,Furniture,100
O-002,2026-01-05,North,C-01,Furniture,150
O-003,2026-01-08,North,C-02,Technology,200
O-004,2026-01-12,South,C-03,Furniture,300
O-005,2026-01-15,South,C-03,Technology,100
O-006,2026-01-18,South,C-04,Technology,400
O-007,2026-01-21,North,C-05,Furniture,50
O-008,2026-01-25,South,C-04,Furniture,150
```

### 2.1. Grain và kiểu dữ liệu

| Trường | Ý nghĩa | Kiểu dữ liệu |
| --- | --- | --- |
| OrderID | Mã đơn hàng duy nhất | String |
| OrderDate | Ngày đặt hàng | Date |
| Region | Vùng bán hàng | String |
| Customer | Mã khách hàng | String |
| Category | Ngành hàng | String |
| Sales | Doanh thu của đơn hàng | Number |

Nguồn có 8 đơn hàng và 5 khách hàng duy nhất. Sales dùng đơn vị tiền quy ước trong bài, không phải số liệu tiền tệ thực tế.

### 2.2. Số kiểm soát

| Phạm vi | Số đơn | Doanh thu |
| --- | ---: | ---: |
| Toàn bộ | 8 | 1.450 |
| North | 4 | 500 |
| South | 4 | 950 |
| C-01 | 2 | 250 |
| C-02 | 1 | 200 |
| C-03 | 2 | 400 |
| C-04 | 2 | 550 |
| C-05 | 1 | 50 |

Đối chiếu thêm theo ngành hàng: Furniture = 750, Technology = 700. Tổng theo vùng, khách hàng và ngành hàng đều phải bằng 1.450.

## 3. Tạo ba worksheet phục vụ luồng tổng tới chi tiết

Kết nối Tableau Desktop tới CSV mẫu, kiểm tra kiểu dữ liệu và tạo hai calculated field. Đặt tên trường tính toán thứ nhất là **Total Sales**:

```tableau
SUM([Sales])
```

Đặt tên trường tính toán thứ hai là **Order Count**:

```tableau
COUNTD([OrderID])
```

### 3.1. Worksheet Doanh thu theo vùng

1. Tạo worksheet tên `Doanh thu theo vùng`.
2. Kéo Region vào Rows.
3. Kéo Total Sales vào Columns.
4. Chọn Bar chart.
5. Đưa Order Count vào Tooltip.
6. Sắp xếp giảm dần theo SUM(Sales).

Kết quả: North = 500, South = 950. Đây là sheet nguồn cho filter action.

### 3.2. Worksheet Khách hàng theo vùng

1. Tạo worksheet tên `Khách hàng theo vùng`.
2. Kéo Customer vào Rows.
3. Kéo Total Sales vào Columns.
4. Kéo Order Count vào Tooltip.
5. Hiển thị tên khách hàng và doanh thu.
6. Kéo Region vào Detail shelf để trường này có mặt trong view đích của filter action nhưng không cần hiển thị thành nhãn.

Sheet này sẽ nhận filter từ biểu đồ vùng. Khi người xem chọn North, sheet chỉ còn C-01 = 250, C-02 = 200 và C-05 = 50. Đây là sheet nguồn cho highlight action.

### 3.3. Worksheet Chi tiết đơn hàng

1. Tạo worksheet tên `Chi tiết đơn hàng`.
2. Kéo OrderID, OrderDate, Region, Customer, Category vào Rows hoặc Text để tạo bảng.
3. Kéo Sales vào Text dưới dạng SUM.
4. Đảm bảo Region và Customer đều có trong view; có thể đặt Customer trên Rows và Region trên Detail nếu không muốn hiển thị Region thành cột.
5. Kiểm tra mỗi OrderID chỉ xuất hiện một lần.

Sheet chi tiết là đích của cả filter action và highlight action. Trường Region cần có trong view để nhận filter; trường Customer cần có trong view để highlight theo khách hàng. Có thể ẩn tiêu đề hoặc điều chỉnh định dạng, nhưng không xóa các dimension cần cho action khỏi cấu trúc view.

## 4. Sắp xếp dashboard và xác định vai trò nguồn/đích

Tạo dashboard tên `Phân tích từ vùng tới đơn hàng`. Sắp xếp:

- Phía trên hoặc bên trái: Doanh thu theo vùng.
- Ở giữa: Khách hàng theo vùng.
- Phía dưới hoặc bên phải: Chi tiết đơn hàng.

Luồng tương tác mong muốn:

`Doanh thu theo vùng` → *Filter* → `Khách hàng theo vùng` và `Chi tiết đơn hàng`

`Khách hàng theo vùng` → *Highlight* → `Chi tiết đơn hàng`

Không đặt sheet chi tiết ở trạng thái lọc cứng theo một vùng hoặc khách hàng cụ thể. Các action sẽ cung cấp filter context trong lúc người xem thao tác.

## 5. Tạo filter action từ vùng tới khách hàng và đơn hàng

Filter action dùng lựa chọn trên sheet nguồn để lọc dữ liệu ở sheet đích. Trong bài này, một lựa chọn Region sẽ lọc cả sheet khách hàng và sheet chi tiết.

### 5.1. Cấu hình action

1. Mở dashboard `Phân tích từ vùng tới đơn hàng`.
2. Chọn **Dashboard → Actions**.
3. Chọn **Add Action → Filter**.
4. Đặt tên dễ hiểu, ví dụ `Lọc khách hàng và đơn theo vùng`.
5. Source Sheets: chọn `Doanh thu theo vùng`.
6. Run action on: chọn **Select**.
7. Target Sheets: chọn `Khách hàng theo vùng` và `Chi tiết đơn hàng`.
8. Clearing the selection will: chọn **Show all values**.
9. Trong Target Filters, chọn **Selected Fields**.
10. Ánh xạ trường `Region` từ source sang trường `Region` ở từng target sheet.
11. Xác nhận và đóng hộp thoại.

Nếu tên trường ở hai sheet khác nhau, dùng ánh xạ trường nguồn và trường đích tương ứng. Không chọn All Fields một cách tùy tiện vì các dimension phụ có thể tạo điều kiện lọc ngoài ý muốn.

### 5.2. Kiểm tra filter action

- Chọn mark North trên biểu đồ vùng.
- Khách hàng theo vùng chỉ còn C-01, C-02 và C-05.
- Chi tiết đơn hàng chỉ còn O-001, O-002, O-003 và O-007.
- Tổng doanh thu ở sheet chi tiết là 500.
- Chọn South: khách hàng chỉ còn C-03 và C-04; chi tiết chỉ còn O-004, O-005, O-006 và O-008; tổng là 950.
- Bỏ chọn mark vùng: hai sheet đích trở lại hiển thị toàn bộ giá trị.

Filter action thay đổi tập dữ liệu của sheet đích. Vì vậy số dòng, số đơn và tổng doanh thu trên sheet đích có thể thay đổi.

## 6. Tạo highlight action từ khách hàng tới bảng chi tiết

Highlight action dùng một lựa chọn để làm nổi bật các mark có giá trị khớp trên sheet đích. Những mark không khớp vẫn hiển thị nhưng được làm mờ để người xem giữ được bối cảnh.

### 6.1. Cấu hình action

1. Trong dashboard, mở **Dashboard → Actions**.
2. Chọn **Add Action → Highlight**.
3. Đặt tên `Nhấn mạnh đơn hàng theo khách hàng`.
4. Source Sheets: chọn `Khách hàng theo vùng`.
5. Run action on: chọn **Select**.
6. Target Sheets: chọn `Chi tiết đơn hàng`.
7. Target Highlighting: chọn **Selected Fields**.
8. Ánh xạ `Customer` từ source sang `Customer` ở target.
9. Xác nhận cấu hình và đóng hộp thoại.

Không chọn Region làm trường highlight trong action này vì filter action ở bước trước đã giới hạn vùng. Highlight chỉ cần phân biệt khách hàng đang được chọn trong tập đơn thuộc vùng đó.

### 6.2. Kiểm tra highlight action

1. Trên biểu đồ vùng, chọn North để kích hoạt filter action.
2. Trên sheet Khách hàng theo vùng, chọn C-01.
3. Bảng Chi tiết đơn hàng vẫn hiển thị cả bốn đơn thuộc North.
4. O-001 và O-002 được làm nổi bật vì thuộc C-01.
5. O-003 và O-007 vẫn hiển thị nhưng bị làm mờ vì thuộc khách hàng khác.
6. Bỏ chọn khách hàng trên sheet nguồn; trạng thái nhấn mạnh được gỡ và các dòng trở lại hiển thị bình thường.

Highlight action không lọc bỏ các đơn O-003 và O-007. Nếu số dòng bảng chi tiết giảm từ 4 xuống 2 khi chọn C-01, hãy kiểm tra xem có Filter action nào khác đang dùng Customer hay không.

## 7. Luồng thao tác hoàn chỉnh và kết quả mong đợi

### 7.1. Từ tổng doanh thu tới khách hàng

Người dùng mở dashboard:

| Sheet | Kết quả ban đầu |
| --- | --- |
| Doanh thu theo vùng | North 500; South 950 |
| Khách hàng theo vùng | C-01 250; C-02 200; C-03 400; C-04 550; C-05 50 |
| Chi tiết đơn hàng | 8 đơn, tổng 1.450 |

Khi chọn North:

| Sheet | Kết quả sau filter action |
| --- | --- |
| Doanh thu theo vùng | Giữ biểu đồ tổng hợp vùng |
| Khách hàng theo vùng | C-01 250; C-02 200; C-05 50 |
| Chi tiết đơn hàng | O-001, O-002, O-003, O-007; 4 đơn; tổng 500 |

### 7.2. Từ khách hàng tới đơn hàng liên quan

Khi tiếp tục chọn C-01 trong sheet Khách hàng theo vùng:

| Đơn hàng | Khách hàng | Doanh thu | Trạng thái highlight |
| --- | --- | ---: | --- |
| O-001 | C-01 | 100 | Nổi bật |
| O-002 | C-01 | 150 | Nổi bật |
| O-003 | C-02 | 200 | Làm mờ |
| O-007 | C-05 | 50 | Làm mờ |
| **Tổng** | | **500** | **4 đơn vẫn hiển thị** |

Người xem vừa biết C-01 đóng góp 250 trong vùng North, vừa thấy hai đơn của C-01 bên cạnh các đơn còn lại để so sánh.

### 7.3. Chọn nhiều mark

Nếu người dùng chọn đồng thời C-01 và C-02 trong sheet khách hàng:

- Highlight action làm nổi O-001, O-002 và O-003.
- O-007 vẫn hiển thị nhưng bị làm mờ.
- Filter action theo Region vẫn giữ toàn bộ bốn đơn của North.

Nếu chọn nhiều vùng ở biểu đồ nguồn, filter action truyền tập giá trị vùng được chọn tới hai sheet đích. Cần kiểm tra kết quả với lựa chọn nhiều mark để bảo đảm dashboard hỗ trợ đúng cách người dùng thao tác.

## 8. Phân biệt hành vi và cách xóa lựa chọn

| Hành vi | Filter action | Highlight action |
| --- | --- | --- |
| Mục đích | Thu hẹp dữ liệu ở sheet đích | Nhấn mạnh mark khớp lựa chọn |
| Mark không khớp | Bị loại khỏi view đích | Vẫn hiển thị nhưng mờ đi |
| Số dòng/mark | Có thể giảm | Thông thường không giảm |
| Tổng measure ở sheet đích | Có thể thay đổi | Không đổi chỉ vì highlight |
| Trường ánh xạ mẫu | Region → Region | Customer → Customer |
| Nguồn/đích mẫu | Doanh thu theo vùng → Khách hàng và Chi tiết | Khách hàng theo vùng → Chi tiết |

### 8.1. Khi bỏ chọn vùng

Filter action được cấu hình **Show all values**, vì vậy bỏ chọn mark trên Doanh thu theo vùng sẽ trả sheet khách hàng và sheet chi tiết về toàn bộ dữ liệu. Nếu dashboard vẫn giữ một vùng, kiểm tra:

- Clearing the selection có được đặt là Show all values không.
- Có filter thủ công hoặc context filter nào đang giữ Region không.
- Có action thứ hai từ một sheet khác đang lọc cùng target không.

### 8.2. Khi bỏ chọn khách hàng

Bỏ chọn C-01 trong sheet Khách hàng theo vùng sẽ gỡ hiệu ứng highlight trên bảng chi tiết. Filter theo North vẫn còn hiệu lực vì nó đến từ filter action độc lập trên sheet Doanh thu theo vùng.

Hai trạng thái này cần được kiểm tra riêng: bỏ chọn khách hàng không được làm mất filter vùng; bỏ chọn vùng phải xóa giới hạn vùng theo cấu hình.

## 9. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chọn vùng nhưng sheet khách hàng không đổi | Thiếu target sheet hoặc ánh xạ Region sai | Mở Dashboard Actions và kiểm tra source, target, field mapping |
| Chọn vùng nhưng bảng chi tiết vẫn có vùng khác | Region chưa có trong target view hoặc action không truyền trường | Đưa Region vào view và kiểm tra Selected Fields |
| Chọn khách hàng làm các dòng khác biến mất | Đang có Filter action theo Customer thay vì Highlight action | Kiểm tra danh sách Actions và loại action |
| Highlight không tác động tới bảng | Customer không có trong target view hoặc mapping sai | Đưa Customer vào Detail/Rows và ánh xạ lại |
| Chọn vùng làm tổng bị lặp | Nguồn dữ liệu có fanout do join hoặc OrderID không duy nhất | Kiểm tra grain và số dòng trước khi xem action |
| Bỏ chọn vùng nhưng dữ liệu không trở lại | Clearing selection không phải Show all values hoặc còn filter khác | Kiểm tra filter action và filter shelf của target |
| Bỏ chọn khách hàng nhưng mark vẫn mờ | Còn lựa chọn khác hoặc action khác đang highlight | Xóa selection ở sheet nguồn và rà tất cả highlight actions |
| Dashboard phản hồi chậm khi rê chuột | Action đang chạy on Hover hoặc target có quá nhiều mark | Dùng Select, giới hạn dữ liệu chi tiết và đo lại |
| Chọn vùng không lọc đúng khách hàng | Region ở nguồn/đích có giá trị hoặc kiểu dữ liệu khác nhau | Chuẩn hóa mã vùng và kiểm tra field mapping |

Quy trình điều tra:

1. Mở Dashboard → Actions và ghi lại từng action.
2. Kiểm tra source sheet, target sheet và Run action on.
3. Kiểm tra action type: Filter hay Highlight.
4. Kiểm tra Selected Fields và cặp trường ánh xạ.
5. Kiểm tra trường cần thiết có trong view đích hay không.
6. Thử một lựa chọn duy nhất, sau đó thử bỏ chọn.
7. Đối chiếu số dòng và tổng measure với số kiểm soát.

## 10. Bàn giao dashboard và bài thực hành

### 10.1. Nội dung cần bàn giao

Tài liệu bàn giao nên ghi rõ:

- Tên dashboard và mục đích của từng sheet.
- Sheet nguồn và sheet đích của mỗi action.
- Action chạy khi Select, Hover hay Menu.
- Trường ánh xạ của filter action và highlight action.
- Hành vi khi bỏ chọn.
- Các filter mặc định, quyền truy cập và nguồn dữ liệu.
- Số kiểm soát dùng để xác nhận dashboard.
- Cách quay về trạng thái ban đầu: bỏ chọn vùng rồi bỏ chọn khách hàng.

Nếu publish lên Tableau Server hoặc Tableau Cloud, kiểm tra lại action sau khi publish bằng tài khoản người xem. Xác nhận quyền truy cập nguồn dữ liệu, extract refresh và filter mặc định; không chỉ kiểm tra trong Tableau Desktop.

### 10.2. Bài thực hành

**Tình huống:** nhóm BI có tám đơn hàng và ba worksheet: Doanh thu theo vùng, Khách hàng theo vùng, Chi tiết đơn hàng. Người quản lý muốn chọn vùng để lọc hai sheet đích, sau đó chọn khách hàng để highlight đơn hàng liên quan nhưng vẫn giữ các đơn khác trong vùng.

**Yêu cầu:**

1. Nạp dữ liệu mẫu và kiểm tra tổng doanh thu 1.450, số đơn 8.
2. Tạo ba worksheet theo hướng dẫn ở phần 3.
3. Tạo filter action từ Doanh thu theo vùng tới Khách hàng theo vùng và Chi tiết đơn hàng, ánh xạ Region → Region.
4. Cấu hình Run on Select và clearing selection là Show all values.
5. Tạo highlight action từ Khách hàng theo vùng tới Chi tiết đơn hàng, ánh xạ Customer → Customer.
6. Chọn North và xác nhận chỉ còn bốn đơn O-001, O-002, O-003, O-007.
7. Chọn C-01 và xác nhận O-001, O-002 nổi bật trong khi O-003, O-007 vẫn hiển thị.
8. Bỏ chọn khách hàng và xác nhận filter North vẫn còn.
9. Bỏ chọn vùng và xác nhận toàn bộ tám đơn trở lại.
10. Thử chọn South và chọn C-04; ghi lại các đơn được highlight.

### 10.3. Phần tự đối chiếu

- Tổng nguồn: **8 đơn**, doanh thu **1.450**.
- Chọn North: **4 đơn**, doanh thu **500**.
- Khách hàng North: C-01 **250**, C-02 **200**, C-05 **50**.
- Chọn C-01 sau khi lọc North: O-001 và O-002 nổi bật; O-003 và O-007 vẫn hiển thị mờ; tổng vùng vẫn **500**.
- Bỏ chọn khách hàng: highlight được gỡ nhưng filter North vẫn còn.
- Bỏ chọn vùng: trở lại **8 đơn**, tổng **1.450**.
- Chọn South rồi C-04: O-006 và O-008 nổi bật; O-004 và O-005 vẫn hiển thị mờ; tổng vùng South là **950**.

**Ghi nhớ:** Filter action quyết định sheet đích cần hiển thị tập dữ liệu nào; highlight action giúp người xem nhận ra mark nào quan trọng trong tập đó. Trong luồng tổng tới chi tiết, hãy lọc theo vùng trước, sau đó highlight theo khách hàng. Kiểm tra riêng hành vi bỏ chọn của từng action, số dòng và tổng measure để bảo đảm dashboard giữ đúng bối cảnh và không làm người dùng hiểu nhầm.
