# Tạo nhóm và tập hợp để phân tích khách hàng đạt tiêu chí

Trong **Business Intelligence (BI)**, nhóm kinh doanh thường cần phân loại khách hàng theo danh mục quản lý và xác định những khách hàng đáp ứng một tiêu chí cụ thể. Ví dụ, đội bán hàng có thể gom một số tài khoản vào danh sách chăm sóc trọng điểm, đồng thời tìm những khách hàng có doanh số cao và đã mua hàng nhiều lần.

Trong Tableau, **Group** và **Set** đều giúp phân loại thành viên của một dimension, nhưng phục vụ hai mục đích khác nhau:

- **Group** gom nhiều giá trị dimension thành một nhóm có tên do người phân tích đặt, thường dựa trên quy tắc phân loại thủ công.
- **Set** xác định một tập con thành viên của dimension. Mỗi thành viên được đánh dấu **IN** hoặc **OUT** theo lựa chọn thủ công, điều kiện hoặc thứ hạng.

Bài học thuộc chương **Trường tính toán Tableau** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là tạo nhóm và tập hợp để phân tích khách hàng đạt tiêu chí, kết hợp dữ liệu giao dịch với thông tin khách hàng và kiểm tra kết quả phân loại.

Sau bài học, bạn có thể:

- Phân biệt Group và Set trong Tableau.
- Gom khách hàng thành các nhóm quản lý theo danh sách được phê duyệt.
- Tạo Set tĩnh bằng cách chọn thành viên thủ công.
- Tạo Set động theo điều kiện doanh số và số đơn hàng.
- Tạo Set theo Top N khách hàng.
- Dùng trạng thái IN/OUT để lọc, tô màu và phân tích khách hàng.
- Đối soát doanh số, số đơn và số khách hàng trong từng nhóm/tập hợp.

## 1. Phân biệt Group và Set

### 1.1. Group: gom các thành viên thành một nhãn phân loại

Group kết hợp các giá trị của một dimension thành một giá trị nhóm mới. Ví dụ, đội bán hàng có thể gom hai khách hàng An Phát và Sao Mai thành nhóm **Key Accounts**, còn Minh Long và Hòa Bình thành **Growth Accounts** theo danh sách phân công đã được quản lý phê duyệt.

Group hữu ích khi:

- Cần gom các giá trị dimension thành nhóm dễ đọc.
- Quy tắc phân loại đến từ danh sách nghiệp vụ hoặc quyết định của người quản lý.
- Muốn dùng nhóm mới làm hàng, cột, màu hoặc bộ lọc trong worksheet.

Group không tự đánh giá doanh số hay số đơn để quyết định một khách hàng có đạt tiêu chí hay không. Nếu danh sách thành viên thay đổi, người quản lý cần cập nhật group tương ứng.

### 1.2. Set: chọn một tập con thành viên theo tiêu chí

Set xác định thành viên nào thuộc tập hợp và thành viên nào không thuộc tập hợp. Tableau biểu diễn trạng thái bằng:

- **IN:** thành viên nằm trong Set.
- **OUT:** thành viên không nằm trong Set.

Set có thể được tạo bằng:

- **General:** chọn thành viên cụ thể bằng tay.
- **Condition:** xác định thành viên theo điều kiện, ví dụ tổng doanh số từ 1.000 triệu VND trở lên và có ít nhất hai đơn hàng.
- **Top:** chọn Top N hoặc Bottom N thành viên theo một chỉ số.

Set dựa trên Condition hoặc Top có thể tự cập nhật thành viên khi dữ liệu được làm mới và kết quả tính toán thay đổi. Set chọn thành viên thủ công không tự chuyển thành viên mới vào tập hợp.

### 1.3. So sánh nhanh

| Tiêu chí | Group | Set |
|---|---|---|
| Mục đích | Gom các giá trị thành nhóm mới. | Xác định thành viên có thuộc một tập hợp hay không. |
| Kết quả | Một dimension đã được gom nhóm. | Trạng thái IN/OUT của từng thành viên. |
| Cách tạo thường gặp | Chọn nhiều giá trị rồi Group. | Chọn General, Condition hoặc Top. |
| Tính động | Nhóm thủ công cần được quản lý khi danh sách thay đổi. | Condition/Top được đánh giá lại theo dữ liệu; General là lựa chọn thủ công. |
| Ví dụ | Gom khách hàng thành Key Accounts và Growth Accounts. | Khách hàng doanh số cao và có ít nhất hai đơn hàng. |
| Cách dùng | Rows, Columns, Color, Label, Filter. | Filter, Color, Detail, Label hoặc trong calculated field. |

Group trả lời câu hỏi **“những thành viên này được quản lý chung dưới tên nào?”**. Set trả lời câu hỏi **“thành viên này có đáp ứng tiêu chí của tập hợp không?”**.

## 2. Tình huống thực hành: phân nhóm và tìm khách hàng đủ điều kiện

Toàn bộ tên khách hàng, giao dịch và số liệu dưới đây là **giả định để học**. Đơn vị doanh số là **triệu VND**.

Nhóm BI có hai loại thông tin:

- Bảng khách hàng: một dòng cho mỗi khách hàng, chứa tên và khu vực.
- Bảng đơn hàng: một dòng cho mỗi đơn hàng, chứa mã khách hàng, ngày và doanh số.

### 2.1. Bảng khách hàng

| Customer ID | Customer Name | Region |
|---|---|---|
| C001 | An Phát | North |
| C002 | Minh Long | South |
| C003 | Sao Mai | North |
| C004 | Hòa Bình | South |
| C005 | Thiên Nam | North |
| C006 | Green Leaf | South |

### 2.2. Bảng đơn hàng

| Order ID | Customer ID | Order Date | Net Sales |
|---|---|---|---:|
| ORD-101 | C001 | 2026-01-05 | 600 |
| ORD-102 | C001 | 2026-02-12 | 500 |
| ORD-103 | C002 | 2026-01-08 | 400 |
| ORD-104 | C002 | 2026-02-20 | 350 |
| ORD-105 | C003 | 2026-01-15 | 1.200 |
| ORD-106 | C004 | 2026-01-19 | 300 |
| ORD-107 | C004 | 2026-02-28 | 250 |
| ORD-108 | C005 | 2026-02-10 | 900 |
| ORD-109 | C006 | 2026-02-25 | 150 |

### 2.3. Quy tắc phân tích

Đội bán hàng đã cung cấp danh sách quản lý tài khoản:

- **Key Accounts:** An Phát và Sao Mai.
- **Growth Accounts:** Minh Long và Hòa Bình.
- Các khách hàng còn lại chưa được gán vào hai danh sách trên.

Đồng thời, nhóm BI muốn tìm **khách hàng giá trị cao và mua lặp lại** theo tiêu chí:

- Tổng doanh số của khách hàng từ **1.000 triệu VND** trở lên.
- Có ít nhất **2 đơn hàng duy nhất**.

Hai yêu cầu này có bản chất khác nhau: Group thể hiện danh sách quản lý thủ công; Set thể hiện tiêu chí định lượng có thể được đánh giá lại khi có dữ liệu mới.

### 2.4. Bảng kết quả chuẩn để đối chiếu

| Khách hàng | Số đơn | Tổng doanh số (triệu VND) |
|---|---:|---:|
| An Phát | 2 | 1.100 |
| Minh Long | 2 | 750 |
| Sao Mai | 1 | 1.200 |
| Hòa Bình | 2 | 550 |
| Thiên Nam | 1 | 900 |
| Green Leaf | 1 | 150 |
| **Tổng** | **9** | **4.650** |

Theo tiêu chí giá trị cao và mua lặp lại, chỉ **An Phát** đạt cả hai điều kiện. Sao Mai có doanh số 1.200 triệu VND nhưng chỉ có một đơn hàng, nên không thuộc tập hợp này.

## 3. Kết nối và kiểm tra mô hình dữ liệu

Trong Tableau Desktop:

1. Kết nối tới bảng khách hàng và bảng đơn hàng từ file, database hoặc nguồn dữ liệu được cung cấp.
2. Đặt tên hai bảng dễ hiểu, ví dụ **Customers** và **Orders**.
3. Tạo Relationship theo khóa **Customer ID**.
4. Xác nhận Customers có một dòng duy nhất cho mỗi Customer ID.
5. Xác nhận Orders có thể có nhiều dòng cho cùng Customer ID.
6. Kiểm tra kiểu dữ liệu Customer ID ở hai bảng giống nhau.

Mối quan hệ mong đợi là một khách hàng có thể có nhiều đơn hàng:

```text
Customers (1) ───── (*) Orders
       Customer ID
```

Relationship cho phép Tableau kết hợp dữ liệu ở mức truy vấn theo dimension được dùng trong worksheet. Nếu dùng physical join, cần kiểm tra hạt dữ liệu và tránh nhân bản doanh số do quan hệ một-nhiều.

Nếu nguồn đã là một bảng phẳng có đủ Customer ID, Customer Name, Region và Order ID, bạn có thể dùng trực tiếp bảng đó. Dù cách kết nối nào, cần xác định rõ mỗi dòng Orders đại diện cho một đơn hàng trong ví dụ này.

## 4. Tạo Group để gom khách hàng theo danh sách quản lý

Group được tạo từ một dimension. Trong ví dụ, ta gom các giá trị Customer Name theo danh sách do đội bán hàng cung cấp.

### 4.1. Tạo group từ Data pane

1. Trong Data pane, nhấp phải trường **Customer Name**.
2. Chọn **Create → Group**.
3. Trong hộp thoại Group, chọn **An Phát** và **Sao Mai**.
4. Chọn **Group** để tạo một nhóm.
5. Đổi tên nhóm thành **Key Accounts**.
6. Chọn **Minh Long** và **Hòa Bình**, tạo nhóm mới và đổi tên thành **Growth Accounts**.
7. Nhấn OK.

Tableau tạo một trường group mới, thường có tên theo dimension gốc kèm hậu tố Group. Có thể đổi tên trường thành **Account Portfolio** để người dùng dễ hiểu.

Tên và vị trí nút có thể khác đôi chút theo phiên bản Tableau. Bạn cũng có thể chọn nhiều mark trong một view rồi dùng lệnh Group trên toolbar hoặc menu ngữ cảnh để tạo nhóm từ các thành viên đang hiển thị.

### 4.2. Xử lý khách hàng chưa được gán nhóm

Khách hàng Thiên Nam và Green Leaf chưa nằm trong hai nhóm đã tạo.

Trong hộp thoại Group, nếu có tùy chọn **Include Other**, bật tùy chọn này để các giá trị chưa được gán được đưa vào thành viên **Other**. Nếu phiên bản hoặc ngữ cảnh không cung cấp tùy chọn này, các giá trị chưa nhóm có thể vẫn hiển thị riêng theo giá trị gốc.

Không xem Other là một nhóm nghiệp vụ đã được phê duyệt. Đây chỉ là nhãn gom phần còn lại để dễ quan sát; đội bán hàng vẫn cần quyết định khách hàng mới thuộc danh mục quản lý nào.

### 4.3. Kiểm tra group

Tạo worksheet:

- Kéo **Account Portfolio** vào Rows.
- Kéo **Customer Name** vào Rows bên dưới.
- Kéo **SUM(Net Sales)** vào Text hoặc Columns.

Kết quả kỳ vọng:

| Account Portfolio | Khách hàng | Doanh số (triệu VND) |
|---|---|---:|
| Key Accounts | An Phát | 1.100 |
|  | Sao Mai | 1.200 |
| Growth Accounts | Minh Long | 750 |
|  | Hòa Bình | 550 |
| Other hoặc giá trị chưa nhóm | Thiên Nam | 900 |
|  | Green Leaf | 150 |

Tổng Key Accounts là **2.300 triệu VND**; Growth Accounts là **1.300 triệu VND**; phần còn lại là **1.050 triệu VND**. Tổng ba phần phải khớp **4.650 triệu VND**.

## 5. Tạo Set tĩnh bằng cách chọn thành viên

Set tĩnh phù hợp khi người quản lý cung cấp danh sách khách hàng cần theo dõi và danh sách đó không được suy ra từ công thức.

Ví dụ, tạo danh sách **Campaign Pilot Customers** gồm An Phát, Minh Long và Thiên Nam:

1. Trong Data pane, nhấp phải **Customer ID**.
2. Chọn **Create → Set**.
3. Trong tab **General**, đánh dấu C001, C002 và C005.
4. Đặt tên Set là **Campaign Pilot Customers**.
5. Nhấn OK.

Khi đưa Set vào worksheet, Tableau đánh dấu C001, C002, C005 là **IN** và các khách hàng còn lại là **OUT**.

Set General là lựa chọn thành viên thủ công. Khi có khách hàng mới hoặc đội chiến dịch thay đổi danh sách, cần sửa Set để cập nhật thành viên.

## 6. Tạo Set động theo điều kiện doanh số và số đơn

Đây là phần chính của bài học. Nhóm BI cần một tập hợp tự cập nhật khi dữ liệu bán hàng thay đổi.

### 6.1. Tạo Set từ Customer ID

1. Trong Data pane, nhấp phải **Customer ID**.
2. Chọn **Create → Set**.
3. Đặt tên **High Value & Repeat Customers**.
4. Mở tab **Condition**.
5. Chọn điều kiện theo công thức (**By formula**) nếu phiên bản Tableau hiển thị lựa chọn này.
6. Nhập biểu thức:

```tableau
SUM([Net Sales]) >= 1000
AND COUNTD([Order ID]) >= 2
```

7. Xác nhận công thức và nhấn OK.

Tableau đánh giá điều kiện cho từng thành viên Customer ID trong phạm vi dữ liệu hiện tại. Với mỗi khách hàng, công thức tính tổng Net Sales và số Order ID duy nhất của khách hàng đó. Thành viên đạt cả hai điều kiện được đưa vào Set.

Nếu tên trường trong nguồn khác ví dụ, chọn đúng trường tương ứng từ Data pane. Nếu giao diện không chấp nhận công thức, kiểm tra kiểu dữ liệu Net Sales, Order ID và việc Customer ID là dimension dùng để tạo Set.

### 6.2. Kết quả mong đợi

| Khách hàng | Tổng doanh số | Số đơn duy nhất | Set |
|---|---:|---:|---|
| An Phát | 1.100 | 2 | **IN** |
| Minh Long | 750 | 2 | OUT |
| Sao Mai | 1.200 | 1 | OUT |
| Hòa Bình | 550 | 2 | OUT |
| Thiên Nam | 900 | 1 | OUT |
| Green Leaf | 150 | 1 | OUT |

Chỉ An Phát đạt cả doanh số từ 1.000 triệu VND và ít nhất hai đơn hàng.

Nếu chỉ dùng điều kiện doanh số `SUM([Net Sales]) >= 1000`, An Phát và Sao Mai đều đạt. Điều kiện số đơn giúp phân biệt khách hàng mua lặp lại với khách hàng có một đơn lớn.

### 6.3. Set động thay đổi khi dữ liệu được làm mới

Giả sử tháng sau Minh Long phát sinh thêm một đơn hàng 300 triệu VND. Tổng doanh số của Minh Long sẽ tăng từ 750 lên 1.050 triệu VND và số đơn tăng từ hai lên ba. Khi nguồn dữ liệu được cập nhật và Tableau đánh giá lại Set theo Condition, Minh Long sẽ chuyển từ OUT sang IN.

Đây là điểm khác với Set tĩnh ở tab General: Condition được tính theo dữ liệu, còn danh sách chọn tay cần được người quản lý cập nhật.

## 7. Tạo Set theo Top N khách hàng

Ngoài điều kiện nghiệp vụ, có thể cần xem nhóm khách hàng có doanh số cao nhất.

1. Nhấp phải **Customer ID** trong Data pane.
2. Chọn **Create → Set**.
3. Đặt tên **Top 3 Customers by Sales**.
4. Mở tab **Top**.
5. Chọn **By field**.
6. Chọn **Top 3** theo **SUM(Net Sales)**.
7. Nhấn OK.

Với dữ liệu mẫu, thứ hạng theo doanh số:

| Thứ hạng | Khách hàng | Doanh số |
|---:|---|---:|
| 1 | Sao Mai | 1.200 |
| 2 | An Phát | 1.100 |
| 3 | Thiên Nam | 900 |

Set Top N được đánh giá lại theo số liệu khi refresh. Nếu có khách hàng vượt lên vị trí thứ ba, thành viên ở ranh giới Top 3 có thể thay đổi.

Top N trả lời câu hỏi về thứ hạng. Nó không tự kiểm tra số đơn tối thiểu; nếu yêu cầu là khách hàng có doanh số cao **và** mua lặp lại, dùng Set Condition như mục 6.

## 8. Dùng Group và Set trong worksheet

### 8.1. Phân tích danh mục tài khoản

Tạo worksheet **Revenue by Account Portfolio**:

- Rows: **Account Portfolio**.
- Columns: **SUM(Net Sales)**.
- Label: **SUM(Net Sales)**.
- Tooltip: Customer Name và số đơn nếu cần.

Biểu đồ cho thấy doanh số của Key Accounts, Growth Accounts và phần khách hàng chưa được gán nhóm.

### 8.2. Tô màu khách hàng IN/OUT

Tạo worksheet **Qualified Customers**:

- Rows: **Customer Name**.
- Columns: **SUM(Net Sales)**.
- Kéo **High Value & Repeat Customers** vào Color.
- Kéo **COUNTD(Order ID)** vào Tooltip.

Tableau hiển thị hai trạng thái IN và OUT. Người xem nhận ra khách hàng đạt tiêu chí mà không cần tạo một calculated field doanh số riêng cho từng khách hàng.

### 8.3. Chỉ xem khách hàng đạt tiêu chí

Kéo Set **High Value & Repeat Customers** vào Filters và chọn **IN**. View chỉ còn các khách hàng thuộc tập hợp.

Nếu muốn so sánh khách hàng đạt và chưa đạt, giữ cả hai trạng thái IN/OUT trong view và dùng Set trên Color hoặc Rows.

### 8.4. Dùng Set trong calculated field

Set có thể được tham chiếu như một giá trị Boolean trong calculated field:

```tableau
IF [High Value & Repeat Customers] THEN
    "Qualified"
ELSE
    "Not Qualified"
END
```

Đặt tên calculated field là **Qualification Status**. Trường này trả về nhãn dễ đọc để dùng trong bảng, tooltip hoặc bộ lọc. Set vẫn là nơi quản lý tiêu chí thành viên; calculated field chỉ chuyển trạng thái thành nhãn.

## 9. Dùng Group và Set cùng nhau

Group và Set có thể cùng xuất hiện trong một worksheet vì chúng mô tả hai chiều phân loại khác nhau:

- **Account Portfolio** cho biết khách hàng thuộc danh mục quản lý nào.
- **High Value & Repeat Customers** cho biết khách hàng có đạt tiêu chí doanh số và số đơn hay không.

Tạo bảng:

- Rows: Account Portfolio, Customer Name.
- Columns: SUM(Net Sales).
- Color: High Value & Repeat Customers.
- Tooltip: COUNTD(Order ID), Qualification Status.

Ví dụ:

| Danh mục | Khách hàng | Doanh số | Đạt tiêu chí? |
|---|---|---:|---|
| Key Accounts | An Phát | 1.100 | IN |
| Key Accounts | Sao Mai | 1.200 | OUT |
| Growth Accounts | Minh Long | 750 | OUT |
| Growth Accounts | Hòa Bình | 550 | OUT |
| Other | Thiên Nam | 900 | OUT |
| Other | Green Leaf | 150 | OUT |

Sao Mai vẫn thuộc Key Accounts theo danh sách quản lý, dù không đạt Set mua lặp lại. An Phát vừa thuộc Key Accounts vừa thuộc Set đạt tiêu chí. Đây là hai thông tin độc lập và có thể cùng hữu ích cho quyết định chăm sóc khách hàng.

## 10. Kiểm soát khi dùng Group và Set

### 10.1. Kiểm tra tổng không bị mất hoặc nhân đôi

Trước khi áp dụng Set làm filter:

- Tổng doanh số toàn bộ khách hàng: **4.650 triệu VND**.
- Tổng Key Accounts: **2.300 triệu VND**.
- Tổng Growth Accounts: **1.300 triệu VND**.
- Tổng Other/chưa nhóm: **1.050 triệu VND**.
- Tổng ba nhóm: **4.650 triệu VND**.
- Doanh số Set IN: **1.100 triệu VND**.

Nếu chỉ lọc IN, tổng view giảm còn 1.100 triệu VND vì chỉ còn An Phát. Đây là thay đổi do filter, không phải mất dữ liệu nguồn.

### 10.2. Phân biệt số khách hàng và số đơn hàng

Một khách hàng có thể có nhiều đơn. Khi tạo view theo khách hàng:

- Dùng COUNTD(Customer ID) để đếm khách hàng.
- Dùng COUNTD(Order ID) để đếm đơn hàng.
- Dùng SUM(Net Sales) để cộng doanh số.

Không dùng COUNT(Order ID) để đếm khách hàng. Nếu một khách có hai đơn, phép đếm đơn sẽ ghi nhận hai giao dịch chứ không phải một khách hàng.

### 10.3. Kiểm tra Set có đang dùng đúng cấp thành viên

Set được tạo từ Customer ID nên thành viên IN/OUT là khách hàng. Nếu tạo Set từ Order ID, kết quả sẽ là tập hợp đơn hàng; không thể coi đó là danh sách khách hàng đạt tiêu chí.

Khi dùng Relationship hoặc Join, kiểm tra:

- Customer ID ở bảng khách hàng có duy nhất không.
- Mỗi đơn hàng liên kết đúng một khách hàng.
- Không có đơn hàng mất liên kết hoặc Customer ID null mà chưa được xử lý.
- Tổng doanh số trước và sau khi thêm dimension không bị nhân bản.

### 10.4. Filter context và thứ tự lọc

Set Condition dựa trên phép tổng hợp có thể chịu ảnh hưởng của các bộ lọc được áp dụng trong view, đặc biệt là context filters. Vì vậy, một Set doanh số cao có thể cho thành viên khác nhau nếu phạm vi dữ liệu được giới hạn theo thời gian hoặc khu vực.

Trước khi công bố danh sách IN:

- Xác định tiêu chí được tính trên toàn bộ lịch sử hay trong kỳ báo cáo.
- Kiểm tra các filter đang tác động lên view.
- Nếu muốn một filter ảnh hưởng đến việc đánh giá Set, đưa filter đó vào context theo thiết kế Tableau.
- Nếu muốn tiêu chí luôn xét toàn bộ lịch sử, tránh để bộ lọc thời gian ngoài dự kiến thay đổi phạm vi đánh giá.

Đừng chỉ nhìn trạng thái IN/OUT mà bỏ qua phạm vi dữ liệu dùng để tính điều kiện.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Group không gom đúng khách hàng | Chọn thiếu thành viên hoặc chọn nhầm giá trị. | Mở Edit Group và kiểm tra danh sách thành viên. |
| Khách hàng mới không vào group mong muốn | Group là phân loại thủ công. | Cập nhật mapping theo danh sách đã duyệt; kiểm tra Other. |
| Set Condition không trả khách hàng nào | Sai tên trường, kiểu dữ liệu hoặc điều kiện quá chặt. | Kiểm tra công thức, kiểu số và bảng dữ liệu ở cấp khách hàng. |
| Set có khách hàng doanh số cao nhưng không mua lặp lại | Chỉ đặt điều kiện doanh số, thiếu COUNTD(Order ID). | Thêm điều kiện số đơn duy nhất. |
| Top 3 thay đổi sau refresh | Thứ hạng doanh số thay đổi. | Đây là hành vi dự kiến của Top Set; kiểm tra kỳ và filter context. |
| Tất cả khách hàng đều IN | Set được tạo trên dimension không đúng hoặc công thức không phân biệt thành viên. | Tạo Set trên Customer ID và kiểm tra cách tính theo từng khách hàng. |
| Doanh số tăng bất thường sau khi kết nối bảng | Join làm nhân bản dòng fact hoặc khóa khách hàng không duy nhất. | Kiểm tra Relationship, hạt dữ liệu và cardinality. |
| IN/OUT không hiện như mong đợi | Set chưa được đưa vào view hoặc đang bị filter khác giới hạn. | Thêm Set vào Color, Rows hoặc Filters và kiểm tra filter khác. |
| Set tĩnh không cập nhật khách hàng mới | Thành viên General được chọn thủ công. | Chỉnh Set hoặc dùng Condition/Top nếu tiêu chí có thể mô tả bằng dữ liệu. |

## 12. Bài tập thực hành

Dùng sáu khách hàng và chín đơn hàng ở mục 2. Đơn vị doanh số là triệu VND. Đội bán hàng xác nhận danh sách Key Accounts gồm An Phát và Sao Mai; Growth Accounts gồm Minh Long và Hòa Bình.

Tự thực hiện trước khi xem đáp án:

1. Tạo Group **Key Accounts** và **Growth Accounts** từ Customer Name.
2. Tạo Set thủ công **Campaign Pilot Customers** gồm An Phát, Minh Long và Thiên Nam.
3. Tạo Set Condition **High Value & Repeat Customers** với tổng doanh số từ 1.000 trở lên và COUNTD(Order ID) từ 2 trở lên.
4. Tạo Set Top 3 theo SUM(Net Sales).
5. Đưa Group vào Rows và Set Condition vào Color.
6. Lọc Set Condition ở trạng thái IN và ghi lại số khách hàng cùng tổng doanh số.
7. Nếu Minh Long có thêm đơn hàng 300 triệu VND, xác định trạng thái Set mới.
8. Giải thích vì sao Sao Mai không đạt Set Condition dù doanh số là 1.200 triệu VND.
9. Tính tổng doanh số của Key Accounts, Growth Accounts và phần còn lại.
10. Nêu cách phát hiện một khách hàng mới chưa được gán vào Group.

### Đáp án tự đối chiếu

1. Key Accounts gồm An Phát và Sao Mai; Growth Accounts gồm Minh Long và Hòa Bình.
2. Campaign Pilot Customers có C001, C002, C005 ở trạng thái IN; khách hàng còn lại OUT.
3. Công thức Condition: `SUM([Net Sales]) >= 1000 AND COUNTD([Order ID]) >= 2`. Chỉ An Phát đạt cả hai điều kiện.
4. Top 3 theo doanh số: Sao Mai = 1.200; An Phát = 1.100; Thiên Nam = 900 triệu VND.
5. Group thể hiện danh mục quản lý; Set tô màu IN/OUT thể hiện khách hàng có đạt tiêu chí hay không.
6. Có 1 khách hàng IN là An Phát; tổng doanh số IN = **1.100 triệu VND**.
7. Minh Long tăng từ 750 lên 1.050 triệu VND và có ba đơn; khi Condition Set được đánh giá lại, Minh Long chuyển sang IN.
8. Sao Mai chỉ có một đơn, không đạt điều kiện COUNTD(Order ID) từ 2 trở lên.
9. Key Accounts = **2.300 triệu VND**; Growth Accounts = **1.300 triệu VND**; phần còn lại = **1.050 triệu VND**.
10. Kiểm tra Other hoặc các giá trị chưa nhóm trong view; đối chiếu Customer Name/Customer ID mới với danh sách Group đã duyệt.

## 13. Checklist trước khi chia sẻ phân tích khách hàng

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Mô hình** | Customer ID liên kết đúng với Orders; khóa dimension duy nhất. |
| **Hạt dữ liệu** | Biết rõ một dòng Orders là một đơn hàng hay một dòng sản phẩm. |
| **Group** | Danh sách thành viên và tên nhóm được chủ sở hữu nghiệp vụ xác nhận. |
| **Other** | Có cách nhận diện khách hàng chưa được gán nhóm. |
| **Set General** | Danh sách thủ công có người sở hữu và lịch cập nhật. |
| **Set Condition** | Công thức dùng đúng cấp khách hàng, doanh số và số đơn duy nhất. |
| **Set Top** | Xác định rõ N, chỉ số xếp hạng và phạm vi lọc. |
| **IN/OUT** | Kiểm tra số thành viên và tổng doanh số ở cả hai trạng thái. |
| **Đối soát** | Tổng doanh số toàn bộ là 4.650 triệu VND; các nhóm cộng lại khớp tổng. |
| **Refresh** | Xác nhận Condition/Top Set được đánh giá lại sau cập nhật dữ liệu. |
| **Bàn giao** | Nêu rõ Group là phân loại quản lý, Set là tập thành viên đạt tiêu chí. |

**Ghi nhớ:** Group gom các giá trị dimension thành nhãn quản lý; Set xác định thành viên IN/OUT theo lựa chọn, điều kiện hoặc thứ hạng. Dùng Group cho danh mục tài khoản được quản lý, dùng Set cho tiêu chí có thể kiểm tra như doanh số và số đơn. Kết hợp cả hai giúp người xem biết khách hàng thuộc danh mục nào và có đạt điều kiện kinh doanh hay không. Luôn kiểm tra cấp thành viên, quan hệ dữ liệu và tổng doanh số trước khi chia sẻ kết quả.
