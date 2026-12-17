# Phân biệt relationships ở lớp logic với joins ở lớp vật lý

> **Chương:** Tableau và mô hình dữ liệu  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích hai lớp mô hình dữ liệu trong Tableau: lớp logic và lớp vật lý.
- Phân biệt relationship giữa các logical table với join giữa các physical table.
- Hiểu vì sao relationship giữ được mức chi tiết riêng của từng bảng khi phân tích.
- Nhận diện fan-out, nhân bản dòng và sai lệch tổng khi join các bảng có nhiều dòng khớp.
- Xác định grain và khóa phù hợp trước khi tạo relationship hoặc join.
- Thiết kế mô hình đơn giản theo dimension và fact.
- Cấu hình relationship, cardinality và referential integrity phù hợp với dữ liệu.
- Chọn khi nào nên dùng relationship, khi nào cần join hoặc union.
- Kiểm tra kết quả bằng tổng tiền, số dòng và số lượng khóa duy nhất.
- Khắc phục các lỗi thường gặp khi kết hợp nhiều bảng trong Tableau.

## 2. Bài toán: vì sao cùng dữ liệu nhưng tổng doanh thu có thể khác?

Một doanh nghiệp bán lẻ có hai bảng:

- `Orders`: mỗi dòng là một dòng hàng bán (order line), có OrderID, ProductKey, SalesAmount.
- `Returns`: mỗi dòng là một dòng hàng trả, có ReturnLineID, OrderID, ProductKey, ReturnAmount.

Một đơn hàng có thể có nhiều dòng hàng. Một đơn hàng cũng có thể có nhiều lần trả hàng. Nếu nối hai bảng trực tiếp theo OrderID, mỗi dòng bán có thể ghép với nhiều dòng trả hàng. Kết quả join tạo thêm dòng và có thể làm doanh thu bị cộng lặp.

Tableau cung cấp hai lớp mô hình để xử lý các tình huống này:

- **Relationships ở lớp logic:** giữ các bảng như những logical table riêng, mô tả cách chúng liên quan và để Tableau xác định cách kết hợp khi người dùng tạo view.
- **Joins ở lớp vật lý:** kết hợp các bảng thành một bảng vật lý với quy tắc join cố định trước khi phân tích.

Hai cách đều có mục đích và tình huống phù hợp. Chọn sai có thể làm mất dòng, nhân bản số tiền hoặc tạo kết quả khó giải thích.

## 3. Grain: nền tảng trước khi kết hợp bảng

Grain là ý nghĩa của một dòng trong bảng. Trước khi kéo hai bảng vào Tableau, hãy trả lời: “Một dòng trong bảng này đại diện cho điều gì?”

Ví dụ:

| Bảng | Grain | Khóa định danh |
|---|---|---|
| Orders | Một dòng hàng bán | OrderLineID |
| Returns | Một dòng hàng trả | ReturnLineID |
| Customers | Một khách hàng | CustomerKey |
| Products | Một sản phẩm | ProductKey |
| DailyInventory | Một sản phẩm tại một kho trong một ngày | ProductKey + WarehouseKey + SnapshotDate |

Một bảng có thể có OrderID lặp lại vì một đơn hàng có nhiều order line. Điều đó không có nghĩa bảng bị lỗi. Khóa cần kiểm tra phải phù hợp với grain, chẳng hạn OrderLineID mới là khóa duy nhất của Orders.

### 3.1. Khóa ở hai bảng không nhất thiết duy nhất cùng lúc

Khi kết nối Orders với Returns theo OrderID:

- Orders có thể có nhiều dòng cho một OrderID.
- Returns có thể có nhiều dòng cho một OrderID.
- OrderID có thể lặp ở cả hai bảng.

Đây là quan hệ nhiều-nhiều ở mức OrderID, dù mỗi bảng vẫn có khóa dòng riêng. Nếu giả định OrderID là duy nhất ở Orders hoặc Returns mà không kiểm tra, tổng hợp có thể sai.

### 3.2. Kiểm tra grain bằng dữ liệu

Ví dụ Orders:

| OrderLineID | OrderID | ProductKey | SalesAmount |
|---|---|---|---:|
| OL01 | O100 | P01 | 100 |
| OL02 | O100 | P02 | 50 |
| OL03 | O101 | P01 | 80 |

Ví dụ Returns:

| ReturnLineID | OrderID | ProductKey | ReturnAmount |
|---|---|---|---:|
| RL01 | O100 | P01 | 20 |
| RL02 | O100 | P02 | 10 |
| RL03 | O101 | P01 | 5 |

Tổng doanh thu trong Orders là 230. Tổng giá trị trả hàng trong Returns là 35. Đây là hai số liệu thuộc hai fact khác nhau và có grain khác nhau.

Không nên kết luận rằng có thể cộng hoặc nối mọi cột ở hai bảng chỉ vì chúng có chung OrderID.

## 4. Hai lớp mô hình dữ liệu trong Tableau

Trong Data Source page của Tableau (Tableau 2020.2 trở lên), mô hình dữ liệu được tổ chức theo hai lớp.

Trong giao diện, lớp logic hiển thị các logical table được nối bằng đường relationship (thường gọi là noodle); mở một logical table sẽ chuyển vào canvas vật lý để tạo join hoặc union.

### 4.1. Lớp logic (logical layer)

Lớp logic chứa các logical table. Mỗi logical table có thể đại diện cho một bảng nguồn hoặc một nhóm bảng đã được kết hợp ở lớp vật lý.

Khi kéo các bảng vào canvas logic, Tableau tạo relationship giữa chúng. Các logical table vẫn tách biệt; chúng không lập tức bị ép thành một bảng phẳng duy nhất.

Đặc điểm:

- Mỗi logical table giữ mức chi tiết của chính nó.
- Relationship mô tả trường dùng để liên kết và một số đặc tính của quan hệ.
- Tableau quyết định cách truy vấn và kết hợp dữ liệu theo các trường được dùng trong view.
- Có thể tạo view từ nhiều logical table mà không cần tạo sẵn một join cố định cho mọi trường hợp.

Đường nối dạng “noodle” giữa các logical table biểu diễn relationship.

### 4.2. Lớp vật lý (physical layer)

Lớp vật lý nằm bên trong một logical table. Khi mở logical table, người dùng có thể kéo nhiều bảng vật lý vào và kết hợp chúng bằng join hoặc union.

Đặc điểm:

- Join xác định cách các dòng được ghép bằng khóa và loại join.
- Bảng sau join có cấu trúc dòng được xác định trước.
- Các cột từ các bảng được đưa vào cùng một bảng vật lý.
- Mọi phép phân tích trên logical table đó sử dụng cấu trúc đã được join.

Một logical table có thể chỉ chứa một physical table, hoặc chứa nhiều bảng đã join/union.

### 4.3. Sơ đồ khái niệm

~~~mermaid
flowchart TB
    subgraph L["Lớp logic"]
      O["Logical table: Orders"]
      R["Logical table: Returns"]
      C["Logical table: Customers"]
      O ---|"Relationship"| R
      O ---|"Relationship"| C
    end
    subgraph P["Lớp vật lý bên trong logical table"]
      O1["Orders"]
      O2["OrderAdjustments"]
      O1 ---|"Join"| O2
    end
~~~

Relationship kết nối các logical table. Join kết hợp physical table bên trong một logical table. Hai thao tác ở hai lớp khác nhau và không nên dùng thay thế nhau theo thói quen.

## 5. Relationships ở lớp logic

Relationship mô tả cách hai logical table có liên hệ qua một hoặc nhiều cặp trường khóa. Tableau sử dụng metadata về relationship để xây dựng truy vấn khi cần.

### 5.1. Cách relationship hoạt động

Giả sử model có logical table Orders và Returns, liên kết bằng:

- `Orders[OrderID]`
- `Returns[OrderID]`

Khi view chỉ dùng SalesAmount từ Orders, Tableau có thể truy vấn Orders mà không cần đưa Returns vào phép tính đó. Khi view sử dụng thêm ReturnAmount từ Returns, Tableau xây dựng truy vấn kết hợp phù hợp với các trường và mức chi tiết đang được phân tích.

Vì các bảng vẫn tách biệt ở lớp logic, Tableau có thể tổng hợp từng bảng ở grain phù hợp trước khi kết hợp kết quả. Điều này giúp tránh nhiều trường hợp nhân bản measure xảy ra khi join phẳng hai bảng fact.

### 5.2. Relationship không phải một join cố định

Khi tạo relationship, người dùng không chọn Inner, Left, Right hoặc Full như trong hộp thoại join. Thay vào đó, người dùng chỉ định:

- Cặp trường liên kết.
- Cardinality của quan hệ.
- Referential integrity (mức độ đảm bảo các bản ghi có khớp).

Tableau dùng thông tin này để tối ưu truy vấn. Cách kết hợp thực tế phụ thuộc view, bảng và trường được sử dụng.

### 5.3. Relationship giữ mức chi tiết của bảng

Với ví dụ Orders và Returns:

- Orders vẫn có ba order line.
- Returns vẫn có ba return line.
- SalesAmount vẫn được tính từ bảng Orders.
- ReturnAmount vẫn được tính từ bảng Returns.

Khi xây dựng view có OrderID, ProductKey và cả hai measure, cần kiểm tra cách các bảng được tổng hợp và cách dimension chung ảnh hưởng đến kết quả. Relationship giảm nguy cơ nhân bản do join nhưng không tự sửa dữ liệu sai grain, khóa không đầy đủ hoặc định nghĩa KPI không nhất quán.

### 5.4. Relationship có thể dùng nhiều cặp trường

Nếu hai bảng cần ghép theo nhiều trường, có thể thêm nhiều điều kiện trong một relationship, ví dụ:

- `CompanyCode` với `CompanyCode`.
- `ProductKey` với `ProductKey`.

Điều này hữu ích khi mã sản phẩm chỉ duy nhất bên trong từng công ty. Không nên chỉ ghép ProductKey nếu cùng một mã có thể xuất hiện ở nhiều công ty và mang ý nghĩa khác nhau.


## 6. Joins ở lớp vật lý

Join kết hợp các physical table thành một bảng vật lý duy nhất. Người thiết kế chọn trường khóa, loại join và điều kiện ghép.

### 6.1. Các loại join cơ bản

| Loại join | Kết quả |
|---|---|
| Inner | Chỉ giữ dòng có khóa khớp ở cả hai bảng |
| Left | Giữ mọi dòng bên trái; cột bên phải là null nếu không khớp |
| Right | Giữ mọi dòng bên phải; cột bên trái là null nếu không khớp |
| Full outer | Giữ mọi dòng của cả hai bảng; phía không khớp có giá trị null |

Sơ đồ:

~~~mermaid
flowchart LR
    A["Bảng trái"] --> I["Inner: phần giao"]
    B["Bảng phải"] --> I
    A --> L["Left: toàn bộ trái"]
    B --> L
    A --> R["Right: toàn bộ phải"]
    B --> R
    A --> F["Full: hợp hai bảng"]
    B --> F
~~~

Loại join quyết định những dòng nào được giữ lại. Nó không tự giải quyết vấn đề nhiều dòng khớp ở hai phía.

### 6.2. Tạo join trong Tableau

1. Mở Data Source page.
2. Kéo bảng thứ nhất vào canvas logic.
3. Nhấp đúp logical table đó để mở physical layer.
4. Kéo bảng thứ hai vào canvas vật lý.
5. Chọn loại join: Inner, Left, Right hoặc Full.
6. Chọn cặp trường khóa tương ứng.
7. Nếu cần, thêm điều kiện join thứ hai hoặc thứ ba.
8. Kiểm tra preview dữ liệu, số dòng và các giá trị null.
9. Quay lại canvas logic khi hoàn tất.

Join tạo một cấu trúc vật lý cố định. Nếu sau này cần dùng bảng khác ở một grain độc lập, hãy cân nhắc tạo logical table riêng và dùng relationship.

### 6.3. Khi nào join phù hợp?

Join thường phù hợp khi:

- Hai bảng có grain tương thích và cần kết hợp thành một tập dòng cố định.
- Cần lọc hoặc chuẩn hóa dữ liệu ở cấp dòng trước khi đưa vào phân tích.
- Hai bảng là các phần bổ sung của cùng một thực thể và khóa ghép có tính duy nhất phù hợp.
- Nguồn dữ liệu hoặc logic xử lý yêu cầu một bảng phẳng.
- Cần tạo một logical table gồm nhiều physical table đã kết hợp.

Join không nên được chọn chỉ vì hai bảng có một cột trùng tên. Phải kiểm tra cardinality và grain trước.

## 7. Fan-out: join nhiều-nhiều làm nhân bản số liệu

Fan-out xảy ra khi một dòng ở bảng trái khớp với nhiều dòng ở bảng phải, đồng thời các dòng phía phải cũng có thể khớp với nhiều dòng phía trái. Kết quả join tạo nhiều tổ hợp dòng hơn số dòng ban đầu.

### 7.1. Ví dụ join Orders và Returns theo OrderID

Orders:

| OrderLineID | OrderID | SalesAmount |
|---|---|---:|
| OL01 | O100 | 100 |
| OL02 | O100 | 50 |
| OL03 | O101 | 80 |

Returns:

| ReturnLineID | OrderID | ReturnAmount |
|---|---|---:|
| RL01 | O100 | 20 |
| RL02 | O100 | 10 |
| RL03 | O101 | 5 |

Trước join:

- Orders có 3 dòng, tổng SalesAmount = 230.
- Returns có 3 dòng, tổng ReturnAmount = 35.

Nếu join theo OrderID:

- O100 có 2 dòng Orders × 2 dòng Returns = 4 tổ hợp.
- O101 có 1 dòng Orders × 1 dòng Returns = 1 tổ hợp.
- Bảng sau join có 5 dòng.

| OrderLineID | OrderID | SalesAmount | ReturnLineID | ReturnAmount |
|---|---|---:|---|---:|
| OL01 | O100 | 100 | RL01 | 20 |
| OL01 | O100 | 100 | RL02 | 10 |
| OL02 | O100 | 50 | RL01 | 20 |
| OL02 | O100 | 50 | RL02 | 10 |
| OL03 | O101 | 80 | RL03 | 5 |

Sau join:

- SUM(SalesAmount) = 100 + 100 + 50 + 50 + 80 = 380.
- SUM(ReturnAmount) = 20 + 10 + 20 + 10 + 5 = 65.

Cả hai tổng đều bị nhân lên. Doanh thu đúng là 230; giá trị trả hàng đúng là 35.

### 7.2. Vì sao Left join không tự sửa fan-out?

Nếu dùng Left join từ Orders sang Returns, các dòng Orders không có Returns vẫn được giữ. Tuy nhiên, O100 vẫn có hai dòng Returns nên mỗi order line của O100 vẫn bị lặp hai lần. Left join giải quyết việc giữ dòng bên trái, không giải quyết việc nhân bản do nhiều bản ghi khớp.

Tương tự, Inner join có thể làm mất order line không có bản ghi trả hàng. Full outer join giữ thêm dòng không khớp nhưng cũng không ngăn fan-out.

### 7.3. Cách xử lý

Có thể chọn một trong các cách sau tùy mục tiêu:

- Dùng relationship giữa hai logical table để Tableau duy trì grain của từng bảng khi truy vấn.
- Tổng hợp Returns về grain OrderID trước khi join nếu chỉ cần tổng tiền trả theo đơn.
- Tạo bảng bridge/aggregate có khóa và grain rõ ràng.
- Dùng khóa dòng phù hợp nếu quan hệ thực tế là giữa order line và return line.
- Tách các chỉ số doanh thu và trả hàng thành các measure từ đúng fact, không cộng tổng sau một join đã nhân dòng.

Không dùng COUNTD hoặc phép chia để che giấu fan-out nếu chưa sửa nguyên nhân mô hình. Một measure DISTINCT có thể làm một số chỉ tiêu trông hợp lý nhưng các phép SUM vẫn có thể sai.

### 7.4. Tổng hợp trước khi join

Nếu báo cáo chỉ cần doanh thu và tổng trả hàng theo OrderID, có thể tạo hai bảng ở cùng grain OrderID:

Orders by Order:

| OrderID | SalesByOrder |
|---|---:|
| O100 | 150 |
| O101 | 80 |

Returns by Order:

| OrderID | ReturnsByOrder |
|---|---:|
| O100 | 30 |
| O101 | 5 |

Join hai bảng đã tổng hợp theo OrderID tạo một dòng cho mỗi đơn và không lặp số tiền ở cấp order. Tuy nhiên, cách này làm mất khả năng phân tích theo OrderLineID hoặc ProductKey nếu các trường đó không còn trong bảng tổng hợp.

Hãy tổng hợp ở grain đúng với câu hỏi kinh doanh, không tổng hợp quá sớm.

## 8. So sánh relationship và join

| Tiêu chí | Relationship (lớp logic) | Join (lớp vật lý) |
|---|---|---|
| Vị trí | Giữa các logical table | Giữa các physical table bên trong logical table |
| Cách kết hợp | Tableau quyết định theo view và mức chi tiết | Kết hợp cố định theo điều kiện và loại join |
| Grain | Mỗi logical table giữ grain riêng | Kết quả có grain của bảng sau join |
| Fan-out | Giảm nguy cơ nhân bản do join phẳng; vẫn cần kiểm tra ngữ nghĩa measure | Có thể nhân bản dòng nếu nhiều bản ghi khớp |
| Loại join | Không chọn Inner/Left/Right/Full trực tiếp | Chọn rõ loại join |
| Null/không khớp | Tableau xử lý theo truy vấn và quan hệ | Phụ thuộc loại join và dữ liệu khớp |
| Dùng phổ biến | Kết nối fact với dimension hoặc nhiều fact khác grain | Ghép bảng bổ sung cùng grain hoặc chuẩn bị bảng phẳng |
| Tính linh hoạt | Cao theo từng view | Cố định hơn |

Không có một quy tắc rằng relationship luôn đúng và join luôn sai. Relationship thường là lựa chọn bắt đầu tốt trong mô hình phân tích nhiều bảng có grain khác nhau. Join phù hợp khi cần tạo một bảng vật lý đã kết hợp và grain sau join đã được kiểm soát.


## 9. Cấu hình relationship trong Tableau

### 9.1. Tạo relationship

1. Mở workbook và vào Data Source page.
2. Chọn kết nối dữ liệu cần dùng.
3. Kéo logical table đầu tiên vào canvas.
4. Kéo logical table thứ hai vào canvas logic, cạnh bảng thứ nhất.
5. Tableau tạo đường nối relationship giữa hai bảng.
6. Nhấp đường nối để mở phần chỉnh sửa relationship.
7. Chọn cặp trường tương ứng, ví dụ Orders[OrderID] với Returns[OrderID].
8. Nếu cần, thêm các cặp trường khác.
9. Đóng hộp thoại và kiểm tra model bằng một worksheet đơn giản.

Relationship không cần chọn loại Inner/Left/Right/Full. Nếu đang ở physical layer, thao tác kéo bảng vào sẽ mở cấu hình join thay vì relationship.

### 9.2. Cặp trường relationship

Chọn trường thể hiện cùng một khái niệm nghiệp vụ và cùng miền giá trị:

- BranchKey với BranchKey.
- CustomerKey với CustomerKey.
- ProductKey với ProductKey.
- OrderID với OrderID.

Kiểm tra kiểu dữ liệu, khoảng trắng, chữ hoa/thường, số 0 đầu và quy ước mã. Ví dụ ProductKey dạng Text như `0012` không nên chuyển thành số 12 nếu số 0 đầu là một phần của mã.

Nếu cần nhiều trường để xác định một bản ghi, thêm tất cả điều kiện cần thiết. Không ghép theo một khóa không đủ duy nhất rồi kỳ vọng Tableau tự hiểu phần còn lại.

### 9.3. Cardinality

Cardinality mô tả số lượng bản ghi có thể khớp giữa hai logical table:

| Cardinality | Ý nghĩa |
|---|---|
| One-to-One | Mỗi giá trị khóa ở mỗi phía khớp tối đa một bản ghi phía kia |
| One-to-Many | Một bản ghi ở phía One có thể khớp nhiều bản ghi phía Many |
| Many-to-One | Nhiều bản ghi ở phía Many có thể khớp một bản ghi phía One |
| Many-to-Many | Cả hai phía đều có thể có nhiều bản ghi cùng khóa |

Ví dụ:

- Customers với Orders thường là One-to-Many nếu CustomerKey duy nhất trong Customers.
- Products với Orders thường là One-to-Many nếu ProductKey duy nhất trong Products.
- Orders với Returns theo OrderID có thể là Many-to-Many nếu cả hai bảng có nhiều dòng cho một đơn.

Cardinality cần phản ánh dữ liệu thật, không phải mong muốn của người thiết kế. Nếu chưa xác minh tính duy nhất, giữ lựa chọn bảo thủ Many-to-Many thay vì tự khai báo One.

### 9.4. Referential integrity

Tableau cho phép mô tả mức độ bản ghi ở hai phía có khớp nhau hay không:

- **Some records match:** có thể tồn tại bản ghi không tìm thấy đối tác ở bảng còn lại.
- **All records match:** các bản ghi liên quan được bảo đảm có bản ghi khớp theo điều kiện relationship.

Đây là thông tin để Tableau tối ưu truy vấn. Nó không tự làm sạch khóa, không tạo bản ghi dimension còn thiếu và không sửa dữ liệu nguồn.

Chỉ chọn All records match khi đã kiểm chứng bằng dữ liệu và quy tắc nghiệp vụ. Nếu một fact có thể chứa khóa dimension chưa được nạp, hoặc dimension có thể chứa giá trị chưa phát sinh giao dịch, hãy dùng Some records match.

### 9.5. Cardinality và referential integrity là metadata tối ưu

Hai thiết lập này mô tả giả định về dữ liệu để Tableau lựa chọn cách truy vấn hiệu quả hơn. Chúng không phải ràng buộc khóa được thực thi như trong hệ quản trị cơ sở dữ liệu.

Nếu khai báo One-to-Many nhưng khóa ở phía One bị trùng, hoặc khai báo All records match trong khi có khóa không khớp, Tableau có thể tối ưu dựa trên giả định sai và kết quả có thể không đúng như mong đợi.

Khi dữ liệu thay đổi, cần kiểm tra lại các giả định này. Đặc biệt, nếu nguồn mới thêm chi nhánh, sản phẩm hoặc giao dịch đến muộn, quan hệ từng đúng có thể không còn đúng.

## 10. Thiết kế mô hình theo dimension và fact

Relationships hữu ích khi mô hình có nhiều dimension và fact ở các grain khác nhau.

### 10.1. Star schema với một fact trung tâm

Ví dụ mô hình bán hàng:

~~~mermaid
flowchart TB
    C["DimCustomer"] --- F["FactSales"]
    P["DimProduct"] --- F
    D["DimDate"] --- F
    B["DimBranch"] --- F
    H["DimChannel"] --- F
~~~

Mỗi dimension có khóa duy nhất và liên kết đến fact. FactSales có một dòng cho mỗi order line.

Trong Tableau, có thể kéo các logical table dimension và fact vào lớp logic rồi tạo relationships theo khóa. Khi phân tích doanh thu theo khách hàng, sản phẩm, ngày hoặc chi nhánh, Tableau truy vấn các bảng cần thiết theo view.

### 10.2. Nhiều fact khác grain

Ví dụ:

| Fact | Grain |
|---|---|
| FactSales | Một order line |
| FactReturns | Một return line |
| FactBudget | Một chi nhánh, sản phẩm, tháng |
| FactInventory | Một sản phẩm, kho, ngày snapshot |

Không nên join trực tiếp bốn fact vào một bảng phẳng chỉ vì chúng có chung một số dimension key. FactSales và FactInventory có thể có số dòng và mức chi tiết rất khác nhau.

Tạo logical table riêng cho từng fact và kết nối qua dimension dùng chung thường dễ bảo toàn grain hơn. Khi view kết hợp các chỉ số từ nhiều fact, kiểm tra kỹ định nghĩa tổng hợp và trường dimension chung.

### 10.3. Dimension dùng chung (conformed dimensions)

Một dimension dùng chung có thể kết nối nhiều fact:

- DimDate liên kết FactSales, FactBudget và FactInventory.
- DimProduct liên kết FactSales và FactInventory.
- DimBranch liên kết FactSales và FactBudget.

Khi người dùng chọn một tháng hoặc một chi nhánh, dimension chung cung cấp ngữ cảnh phân tích cho các fact có relationship phù hợp.

Nếu hai fact dùng hai mã chi nhánh khác nhau, hãy chuẩn hóa qua dimension hoặc mapping table có kiểm soát. Không tạo quan hệ bằng tên hiển thị gần giống.

### 10.4. Bridge table và quan hệ nhiều-nhiều

Một số nghiệp vụ có quan hệ nhiều-nhiều thực sự, ví dụ một nhân viên có thể phụ trách nhiều khách hàng và một khách hàng có thể có nhiều nhân viên phụ trách.

Khi đó, có thể dùng bridge table:

~~~mermaid
flowchart LR
    E["DimEmployee"] --- X["BridgeEmployeeCustomer"]
    X --- C["DimCustomer"]
    C --- S["FactSales"]
~~~

Bridge table chứa các cặp khóa EmployeeKey–CustomerKey. Cần xác định rõ grain của bridge, xử lý bản ghi trùng và kiểm tra cách filter đi qua mô hình.

Relationship có thể mô tả quan hệ nhiều-nhiều, nhưng không thay thế việc định nghĩa đúng nghiệp vụ, quyền sở hữu dữ liệu hoặc cách phân bổ số liệu. Nếu doanh thu cần phân bổ cho nhiều nhân viên, phải có quy tắc allocation; không nhân toàn bộ doanh thu cho mỗi nhân viên rồi cộng lại.

## 11. Union khác relationship và join như thế nào?

Union nối các dòng của những bảng có cấu trúc cột tương thích, thường là dữ liệu từ nhiều file hoặc kỳ khác nhau.

Ví dụ:

- Sales_2024 có OrderID, OrderDate, ProductKey, SalesAmount.
- Sales_2025 có cùng cấu trúc cột.

Union hai bảng sẽ xếp các dòng 2025 bên dưới các dòng 2024. Union không ghép cột theo khóa như join và không tạo quan hệ giữa các thực thể như relationship.

| Thao tác | Hướng kết hợp | Ví dụ |
|---|---|---|
| Relationship | Kết nối logical table theo khóa | Orders liên quan Customers |
| Join | Ghép cột/dòng vật lý theo điều kiện | Orders join OrderAdjustments |
| Union | Xếp chồng dòng của các bảng tương tự | Sales_2024 union Sales_2025 |

Nếu các file có tên cột khác nhau, hãy chuẩn hóa tên và kiểu dữ liệu trước khi union. Kiểm tra dòng tiêu đề, kiểu ngày, đơn vị tiền và cấu trúc cột để tránh union tạo nhiều cột gần giống nhưng không khớp.


## 12. Chọn relationship hay join cho từng tình huống?

Hãy chọn theo grain, câu hỏi kinh doanh và cấu trúc đầu ra cần có.

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| FactSales liên kết DimProduct | Relationship | Giữ fact và dimension riêng, phân tích theo sản phẩm |
| FactSales và FactReturns khác grain | Relationship | Tránh join phẳng gây nhân bản measure |
| Bảng đơn hàng và bảng thông tin giao hàng có một dòng cho mỗi OrderID | Join hoặc relationship | Cả hai có thể phù hợp; quyết định theo cách sử dụng và grain |
| Hai bảng bổ sung thuộc cùng một thực thể và cần một bảng dòng cố định | Join | Tạo logical table vật lý đã ghép |
| Nhiều file doanh thu theo từng năm có cùng cấu trúc | Union | Xếp chồng các dòng cùng loại |
| Cần tổng trả hàng theo đơn trước khi ghép với Orders | Aggregate rồi join hoặc relationship đến bảng aggregate | Đưa hai phía về grain tương thích |
| Hai fact có khóa chung nhưng khác mức chi tiết | Relationship | Giữ grain riêng, tránh fan-out |

### 12.1. Cây quyết định nhanh

~~~mermaid
flowchart TD
    A["Bắt đầu: cần kết hợp hai bảng"] --> B{"Các bảng có cùng grain và cần một bảng dòng cố định?"}
    B -->|"Có"| C["Cân nhắc physical join"]
    B -->|"Không"| D{"Các bảng có cùng cấu trúc và cần xếp chồng dòng?"}
    D -->|"Có"| E["Dùng union"]
    D -->|"Không"| F["Dùng relationship ở lớp logic"]
    C --> G["Kiểm tra khóa, join type, fan-out và tổng"]
    E --> H["Kiểm tra tên cột, kiểu dữ liệu và số dòng"]
    F --> I["Kiểm tra cardinality, referential integrity và kết quả view"]
~~~

Đây là hướng dẫn chọn ban đầu, không phải quy tắc tuyệt đối. Có trường hợp cần tổng hợp, chuẩn hóa hoặc tạo bridge trước khi dùng relationship hay join.

### 12.2. Khi nào nên chuyển join thành relationship?

Xem xét chuyển sang relationship nếu:

- Join hiện tại kết hợp nhiều fact có grain khác nhau.
- Tổng doanh thu hoặc số lượng bị nhân bản.
- View thay đổi theo trường được dùng và cần giữ grain của từng bảng.
- Bảng được join chỉ để truy cập các dimension hoặc measure có thể liên kết riêng ở lớp logic.

Trước khi chuyển, so sánh kết quả các worksheet quan trọng giữa mô hình cũ và mô hình mới. Không xóa join chỉ dựa trên việc tổng ở một worksheet đơn giản trông có vẻ đúng.

### 12.3. Khi nào vẫn cần physical join?

Giữ join nếu:

- Cần một bảng vật lý duy nhất để xử lý dữ liệu ở cấp dòng.
- Có bảng lookup bổ sung với quan hệ một-một đã được xác nhận.
- Cần loại hoặc giữ dòng theo Inner/Left/Right/Full một cách rõ ràng.
- Cần chuẩn hóa nhiều bảng thành một logical table trước khi tạo relationship đến các bảng khác.
- Logic nghiệp vụ yêu cầu kết hợp dữ liệu trước khi phân tích.

Join hợp lý khi người thiết kế hiểu rõ số dòng sau join và có thể chứng minh các measure không bị nhân bản.

## 13. Ảnh hưởng của relationship và join đến phép tính

Cách mô hình hóa ảnh hưởng đến phép tổng hợp, distinct count và cấp chi tiết của visual.

### 13.1. Measure cần được tính từ đúng bảng

Trong ví dụ Orders và Returns:

~~~tableau
// Sales
SUM([SalesAmount])
~~~

~~~tableau
// Return Amount
SUM([ReturnAmount])
~~~

Các phép tính trên phải lấy trường từ đúng logical table. Nếu đã join vật lý và dữ liệu bị nhân bản, SUM có thể tăng sai dù công thức đơn giản là đúng.

### 13.2. Distinct count không thay thế mô hình đúng

Ví dụ:

~~~tableau
// Số đơn hàng
COUNTD([OrderID])
~~~

COUNTD có thể trả số đơn đúng trong khi SUM(SalesAmount) đã bị nhân bản. Vì vậy, không dùng việc số đơn hàng đúng để kết luận mô hình join đúng.

Kiểm tra ít nhất:

- Tổng tiền từ từng fact.
- Số dòng và số khóa dòng duy nhất.
- Số lượng OrderID/CustomerKey/ProductKey duy nhất.
- Các chỉ số trước và sau khi kết hợp bảng.
- Kết quả ở nhiều mức chi tiết, ví dụ toàn công ty, chi nhánh, sản phẩm và đơn hàng.

### 13.3. Null và khóa không khớp

Với join vật lý:

- Inner join loại dòng không có khóa khớp ở một trong hai phía.
- Left join giữ dòng bên trái và tạo null cho cột bên phải khi không khớp.
- Full outer join giữ dòng không khớp của cả hai phía.

Với relationship, cách kết hợp được Tableau quyết định theo truy vấn. Không nên giả định rằng mọi bản ghi không khớp sẽ luôn xuất hiện trong mọi view. Hãy tạo worksheet kiểm tra riêng để phát hiện khóa orphan và null.

Không thay null bằng một khóa chung mà không giữ lại khóa gốc và trạng thái lỗi. Nếu cần nhóm “Unknown”, hãy tạo member có quản trị và quy tắc mapping rõ ràng ở tầng dữ liệu.

### 13.4. Relationship không tự giải quyết mọi vấn đề dữ liệu

Relationship giúp Tableau xử lý nhiều mức chi tiết linh hoạt, nhưng vẫn cần:

- Khóa đúng và kiểu dữ liệu tương thích.
- Grain của mỗi logical table được định nghĩa.
- Measure có phép tổng hợp phù hợp.
- Dimension dùng chung có ý nghĩa nghiệp vụ nhất quán.
- Quy tắc xử lý bản ghi thiếu, trùng và đến muộn.

Nếu một dimension có ProductKey trùng trong khi người thiết kế khai báo quan hệ One-to-Many, cần sửa dimension hoặc chọn cardinality đúng. Relationship không biến khóa trùng thành duy nhất.

## 14. Hiệu năng và những giới hạn cần lưu ý

### 14.1. Query-time combination

Relationship cho phép Tableau trì hoãn việc kết hợp bảng cho đến khi view cần các trường liên quan. Điều này giúp tránh tạo một bảng phẳng lớn cho mọi trường hợp, nhưng truy vấn có thể phức tạp hơn khi dùng nhiều logical table và nhiều fact.

Hãy kiểm tra hiệu năng trên các worksheet thực tế, đặc biệt khi:

- Nguồn dữ liệu lớn.
- Dùng nhiều logical table cùng lúc.
- Có relationship nhiều-nhiều.
- View có nhiều dimension và measure.
- Nguồn là live connection hoặc truy vấn qua nhiều hệ thống.

### 14.2. Kiểm soát cardinality và referential integrity

- Đo tính duy nhất của khóa trước khi khai báo One.
- Kiểm tra các khóa fact không có trong dimension.
- Không chọn All records match nếu còn bản ghi không khớp.
- Khi nguồn thay đổi, chạy lại kiểm tra chất lượng.
- Dùng lựa chọn bảo thủ khi chưa có bằng chứng.

Không tối ưu bằng cách khai báo giả định đẹp hơn dữ liệu thực tế. Hiệu năng không đáng đổi lấy kết quả sai.

### 14.3. Live và extract

Với live connection, Tableau gửi truy vấn đến nguồn dữ liệu theo cấu hình kết nối. Hiệu năng relationship và join chịu ảnh hưởng bởi hệ quản trị nguồn, chỉ mục, khả năng tối ưu truy vấn và mạng.

Với extract, Tableau lưu bản sao dữ liệu trong định dạng extract. Việc tạo extract có thể giúp truy vấn nhanh hơn trong một số trường hợp, nhưng extract không sửa được grain hoặc join sai. Hãy kiểm tra kết quả sau khi tạo extract và sau mỗi lần refresh.

### 14.4. Phiên bản Tableau

Relationships ở lớp logic được giới thiệu trong mô hình dữ liệu Tableau từ phiên bản 2020.2. Workbook hoặc data source cũ có thể dùng cấu trúc join phẳng ở lớp vật lý. Khi mở workbook cũ, kiểm tra cách Tableau chuyển đổi model và xác minh lại các worksheet trọng yếu trước khi thay đổi cấu trúc.

Giao diện Data Source page và hộp thoại relationship có thể thay đổi theo phiên bản. Nguyên tắc phân biệt hai lớp vẫn giữ nguyên.


## 15. Xử lý sự cố mô hình dữ liệu

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tổng doanh thu tăng sau join | Fan-out do nhiều dòng khớp | Đếm số dòng trước/sau join, kiểm tra khóa và grain |
| Tổng doanh thu giảm sau join | Inner join loại dòng không khớp | Kiểm tra loại join và khóa orphan |
| Một số khách hàng biến mất | Khóa customer null hoặc không có dimension match | Kiểm tra relationship và dữ liệu nguồn |
| Một measure thay đổi khi thêm trường từ bảng khác | View khiến Tableau truy vấn thêm logical table | Kiểm tra grain, relationship và phép tổng hợp |
| Cardinality One nhưng kết quả lạ | Khóa phía One không duy nhất | Kiểm tra duplicate key |
| All records match nhưng thiếu dòng | Giả định referential integrity không đúng | Đổi về Some records match và kiểm tra lại |
| Join đúng ở OrderID nhưng sai theo sản phẩm | Khóa join thiếu ProductKey hoặc CompanyCode | Bổ sung điều kiện khóa nghiệp vụ |
| Null xuất hiện sau Left join | Không có dòng khớp ở bảng phải | Phân biệt lỗi nguồn với trường hợp hợp lệ |
| Relationship nhiều-nhiều khó giải thích | Grain hai fact chưa được mô tả rõ | Tạo bridge hoặc aggregate theo grain báo cáo |
| Union tạo nhiều cột gần giống | Tên cột hoặc kiểu dữ liệu khác nhau | Chuẩn hóa schema trước khi union |
| View chậm sau khi thêm logical table | Truy vấn kết hợp nhiều bảng hoặc nguồn chậm | Dùng Performance Recording, tối giản trường và kiểm tra nguồn |

### 15.1. Quy trình khoanh vùng

1. Ghi lại tổng và số dòng của từng bảng nguồn.
2. Xác định grain và khóa dòng của mỗi bảng.
3. Kiểm tra uniqueness và null của các khóa relationship/join.
4. Tạo worksheet chỉ dùng trường từ logical table thứ nhất.
5. Thêm từng trường từ logical table thứ hai và quan sát thay đổi.
6. So sánh relationship với một phép join kiểm soát trên dữ liệu mẫu nếu cần.
7. Kiểm tra cardinality và referential integrity.
8. Đối soát các measure ở cấp tổng và cấp chi tiết.
9. Chỉ thay đổi model sau khi xác định được nguyên nhân.

Không sửa nhiều relationship cùng lúc vì sẽ khó biết thay đổi nào làm kết quả khác đi.

## 16. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ muốn phân tích doanh thu và giá trị trả hàng theo đơn hàng. Nhóm BI nhận hai bảng Orders và Returns. Yêu cầu là giữ đúng tổng của từng chỉ số và giải thích khác biệt giữa relationship và join.

### 16.1. Dữ liệu đầu vào

**Orders** — một dòng cho mỗi order line:

| OrderLineID | OrderID | ProductKey | SalesAmount |
|---|---|---|---:|
| OL01 | O100 | P01 | 100 |
| OL02 | O100 | P02 | 50 |
| OL03 | O101 | P01 | 80 |

**Returns** — một dòng cho mỗi return line:

| ReturnLineID | OrderID | ProductKey | ReturnAmount |
|---|---|---|---:|
| RL01 | O100 | P01 | 20 |
| RL02 | O100 | P02 | 10 |
| RL03 | O101 | P01 | 5 |

Đơn vị của SalesAmount và ReturnAmount là nghìn VND. OrderID có thể lặp ở cả hai bảng; OrderLineID và ReturnLineID là khóa dòng riêng.

### 16.2. Yêu cầu thực hành

1. Xác định grain và khóa duy nhất của Orders và Returns.
2. Tạo hai logical table Orders và Returns trong Tableau.
3. Tạo relationship theo OrderID.
4. Khai báo cardinality Many-to-Many nếu dữ liệu kiểm tra xác nhận OrderID có nhiều dòng ở cả hai phía.
5. Chọn referential integrity phù hợp; không giả định mọi OrderID đều có bản ghi ở cả hai bảng.
6. Tạo worksheet chỉ dùng SalesAmount và xác nhận tổng doanh thu.
7. Tạo worksheet chỉ dùng ReturnAmount và xác nhận tổng giá trị trả hàng.
8. Tạo view có OrderID cùng hai measure và kiểm tra kết quả ở từng đơn.
9. Mở physical layer, thử join Orders và Returns theo OrderID.
10. Ghi lại số dòng sau join và tổng hai measure.
11. Tổng hợp mỗi bảng về grain OrderID rồi join hai bảng aggregate.
12. So sánh kết quả của relationship, join trực tiếp và join sau tổng hợp.
13. Viết giải thích vì sao join trực tiếp gây fan-out.
14. Đề xuất cách mô hình hóa nếu cần phân tích đồng thời theo sản phẩm và chi nhánh.

### 16.3. Kết quả tự đối chiếu

Trước khi kết hợp:

- Orders: 3 dòng, tổng SalesAmount = 230 nghìn VND.
- Returns: 3 dòng, tổng ReturnAmount = 35 nghìn VND.

Join trực tiếp theo OrderID:

- O100 tạo 2 × 2 = 4 dòng.
- O101 tạo 1 × 1 = 1 dòng.
- Tổng cộng 5 dòng.
- SUM(SalesAmount) sau join = 380 nghìn VND.
- SUM(ReturnAmount) sau join = 65 nghìn VND.

Sau khi tổng hợp từng bảng về OrderID:

- O100: Sales 150, Returns 30.
- O101: Sales 80, Returns 5.
- Tổng Sales = 230.
- Tổng Returns = 35.

Kết quả cần đạt là hiểu vì sao relationship giữ grain của từng logical table khi Tableau truy vấn, trong khi physical join tạo một bảng dòng cố định và có thể nhân bản measure.

## 17. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Xác định grain Orders | Một dòng cho mỗi OrderLineID |
| **AC-02** | Xác định grain Returns | Một dòng cho mỗi ReturnLineID |
| **AC-03** | Kiểm tra khóa OrderLineID | Duy nhất trong Orders |
| **AC-04** | Kiểm tra khóa ReturnLineID | Duy nhất trong Returns |
| **AC-05** | OrderID lặp trong Orders | Nhận diện nhiều order line trong một đơn |
| **AC-06** | OrderID lặp trong Returns | Nhận diện nhiều return line trong một đơn |
| **AC-07** | Tạo relationship Orders–Returns | Hai logical table vẫn tách biệt |
| **AC-08** | Relationship dùng OrderID | Cặp trường khớp đúng kiểu dữ liệu và quy ước |
| **AC-09** | Cardinality Many-to-Many | Phản ánh dữ liệu có nhiều dòng ở cả hai phía |
| **AC-10** | Referential integrity Some records match | Không giả định tất cả khóa đều có đối tác |
| **AC-11** | View chỉ dùng SalesAmount | Tổng là 230 nghìn VND |
| **AC-12** | View chỉ dùng ReturnAmount | Tổng là 35 nghìn VND |
| **AC-13** | Join trực tiếp theo OrderID | Phát hiện 5 dòng do fan-out |
| **AC-14** | SUM SalesAmount sau join trực tiếp | Phát hiện tổng sai 380 thay vì 230 |
| **AC-15** | SUM ReturnAmount sau join trực tiếp | Phát hiện tổng sai 65 thay vì 35 |
| **AC-16** | Inner join có đơn không trả hàng | Xác định dòng bị loại |
| **AC-17** | Left join từ Orders sang Returns | Giữ dòng Orders nhưng vẫn có thể fan-out |
| **AC-18** | Tổng hợp Returns về OrderID | Một dòng trả hàng tổng hợp cho mỗi đơn |
| **AC-19** | Join hai bảng đã tổng hợp | Tổng Sales 230 và Returns 35 |
| **AC-20** | Dimension có khóa trùng | Không khai báo phía One nếu chưa xử lý |
| **AC-21** | All records match nhưng có khóa orphan | Không dùng giả định sai; kiểm tra lại integrity |
| **AC-22** | Relationship có nhiều cặp khóa | Tất cả điều kiện nghiệp vụ cần thiết được áp dụng |
| **AC-23** | Nhiều fact khác grain | Không join phẳng chỉ vì có dimension key chung |
| **AC-24** | Bridge table nhiều-nhiều | Grain và quy tắc phân bổ được định nghĩa |
| **AC-25** | Union hai bảng cùng cấu trúc | Dòng được xếp chồng và schema được chuẩn hóa |
| **AC-26** | Worksheet dùng trường từ hai logical table | Measure được đối soát theo grain |
| **AC-27** | Thay đổi view thêm dimension | Kiểm tra tổng có thay đổi ngoài dự kiến không |
| **AC-28** | Live và extract | Kết quả số liệu nhất quán giữa các chế độ kết nối |
| **AC-29** | Nguồn thêm khóa mới | Cardinality và referential integrity được kiểm tra lại |
| **AC-30** | Hiệu năng view nhiều logical table | Thời gian truy vấn đáp ứng yêu cầu báo cáo |

Mỗi ca kiểm thử ghi phiên bản workbook/data source, grain, khóa, relationship/join type, cardinality, referential integrity, số dòng, tổng measure mong đợi, kết quả thực tế và PASS/FAIL. Với fan-out, lưu số dòng trước/sau kết hợp để người rà soát thấy nguyên nhân.

## 18. Checklist trước khi phát hành và ghi nhớ

### 18.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Grain** | Đã mô tả ý nghĩa một dòng của từng bảng |
| **Keys** | Khóa dòng duy nhất được xác định và kiểm tra |
| **Logical layer** | Relationship nối đúng logical table |
| **Physical layer** | Join/union chỉ dùng khi cần cấu trúc vật lý đã kết hợp |
| **Relationship fields** | Kiểu dữ liệu và quy ước khóa tương thích |
| **Cardinality** | Phản ánh số lượng bản ghi khớp thực tế |
| **Referential integrity** | Chỉ khai báo All records match khi đã xác minh |
| **Fan-out** | Đã kiểm tra số dòng và tổng measure trước/sau join |
| **Join type** | Inner/Left/Right/Full được chọn theo yêu cầu giữ dòng |
| **Multiple facts** | Không nhân bản fact khác grain qua join phẳng |
| **Bridge/aggregate** | Có grain và quy tắc phân bổ rõ ràng |
| **Union** | Schema và đơn vị dữ liệu được chuẩn hóa |
| **Measures** | Mỗi measure lấy từ đúng bảng và được đối soát |
| **Performance** | Live/extract và view thực tế đáp ứng yêu cầu |
| **Regression** | Worksheet trọng yếu được kiểm tra sau khi đổi model |
| **Approval** | Chủ dữ liệu xác nhận định nghĩa grain và KPI |

### 18.2. Ghi nhớ

Trong Tableau, relationship thuộc lớp logic và join thuộc lớp vật lý. Relationship kết nối các logical table mà vẫn giữ grain riêng; Tableau quyết định cách truy vấn khi view sử dụng các trường từ những bảng đó. Join kết hợp physical table thành một bảng dòng cố định với điều kiện và loại join đã chọn.

Trước khi kết hợp dữ liệu, hãy xác định grain, khóa và số lượng bản ghi khớp. Join các bảng có nhiều dòng cùng khóa ở cả hai phía có thể gây fan-out, làm tổng tiền bị nhân bản hoặc làm mất dòng tùy loại join. Relationship giảm nhiều rủi ro này nhưng không thay thế kiểm tra chất lượng dữ liệu, cardinality và referential integrity.

Dùng relationship làm lựa chọn thường gặp khi phân tích nhiều fact/dimension khác grain; dùng join khi cần bảng vật lý đã ghép và grain sau join được kiểm soát; dùng union khi cần xếp chồng các bảng có cấu trúc tương tự.

**Chỉ phát hành mô hình khi grain, đường liên kết và tổng measure đều được kiểm tra ở nhiều mức chi tiết.**

