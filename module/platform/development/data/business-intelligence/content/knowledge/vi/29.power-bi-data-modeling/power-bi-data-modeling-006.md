# Theo dõi hướng truyền bộ lọc từ bảng chiều tới bảng dữ kiện

## 1. Vì sao phải theo dõi hướng truyền bộ lọc?

Trong báo cáo bán hàng, người xem chọn một nhóm sản phẩm, khu vực hoặc ngày trên slicer và mong các biểu đồ doanh thu tự cập nhật. Điều đó chỉ xảy ra khi mô hình dữ liệu truyền bộ lọc qua các quan hệ theo đúng hướng. Một quan hệ có thể tồn tại nhưng bộ lọc vẫn không đi đến bảng cần phân tích; ngược lại, bật truyền bộ lọc hai chiều thiếu kiểm soát có thể tạo đường lọc mơ hồ, làm kết quả khó giải thích và giảm hiệu năng.

Trong chương **Mô hình dữ liệu Power BI** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn đọc và kiểm chứng hướng truyền bộ lọc từ bảng chiều (*dimension*) tới bảng dữ kiện (*fact*). Bạn sẽ dùng một mô hình sao nhỏ, theo dõi filter context, kiểm tra quan hệ một-nhiều, phân biệt Single và Both, xử lý các tình huống đặc biệt và xác nhận kết quả bằng measure DAX.

Sau bài học, bạn có thể:

- Giải thích bộ lọc đi từ bảng nào sang bảng nào trong một quan hệ.
- Kiểm tra cardinality, khóa duy nhất, trạng thái Active và Cross filter direction.
- Thiết kế quan hệ dimension-to-fact theo hướng Single làm mặc định.
- Nhận biết khi nào bộ lọc không truyền tới bảng khác dù measure vẫn tính đúng.
- Chẩn đoán lỗi do quan hệ Both, đường lọc mơ hồ hoặc bảng bridge.
- Kiểm thử số liệu bằng slicer, visual và measure đối soát.

## 2. Bộ lọc và quan hệ trong mô hình Power BI

Power BI dùng quan hệ giữa các bảng để truyền bộ lọc trong mô hình. Khi người dùng chọn một giá trị ở slicer hoặc một điểm dữ liệu trong visual, lựa chọn đó tạo ra **filter context**. Quan hệ cho biết filter context có thể đi từ bảng này sang bảng kia theo hướng nào.

Ví dụ: slicer đặt trên `DimProduct[Category]` chọn `Accessories`. Nếu quan hệ từ `DimProduct` tới `FactSales` hoạt động theo hướng dimension-to-fact, Power BI lọc các khóa sản phẩm thuộc Accessories trong DimProduct, rồi áp dụng các khóa đó lên FactSales. Measure tổng doanh thu chỉ cộng các dòng bán hàng phù hợp.

### 2.1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Câu hỏi cần kiểm tra |
|---|---|---|
| **Cardinality** | Số lượng giá trị khớp giữa hai phía, thường là One-to-many, Many-to-one hoặc Many-to-many | Phía nào có khóa duy nhất? |
| **Cross filter direction** | Hướng truyền filter context qua quan hệ: Single hoặc Both | Bộ lọc được truyền theo chiều nào? |
| **Active relationship** | Quan hệ đang được dùng mặc định khi truy vấn | Quan hệ này có đang Active không? |
| **Inactive relationship** | Quan hệ tồn tại nhưng không tự truyền bộ lọc trong truy vấn thông thường | Có cần kích hoạt trong measure bằng USERELATIONSHIP không? |
| **Filter context** | Tập điều kiện lọc đang áp dụng cho một phép tính DAX | Những slicer, hàng/cột visual và filter nào đang tác động? |

Cardinality và hướng lọc là hai thuộc tính khác nhau. Quan hệ One-to-many không tự nói rằng bộ lọc sẽ truyền một chiều hay hai chiều; cần xem Cross filter direction riêng. Quan hệ Active cũng không có nghĩa là Both.

### 2.2. Quy tắc mặc định của mô hình sao

Trong mô hình sao (*star schema*), dimension lưu thuộc tính để lọc và nhóm; fact lưu giao dịch hoặc sự kiện ở grain xác định. Hướng truyền bộ lọc phổ biến và dễ kiểm soát nhất là:

**Dimension (phía 1) → Fact (phía nhiều)**

Ví dụ:

- DimProduct lọc FactSales theo ProductKey.
- DimCustomer lọc FactSales theo CustomerKey.
- DimDate lọc FactSales theo DateKey.

Các dimension cùng lọc một fact độc lập. Nếu chọn Category = Accessories và Region = North, FactSales chỉ giữ những dòng đồng thời thỏa cả hai điều kiện. Không cần bật quan hệ hai chiều giữa các dimension để tạo giao điểm này.

## 3. Dữ liệu thực hành: một fact và ba dimension

Tạo mô hình gồm bốn bảng. Grain của `FactSales` là **một hàng cho mỗi dòng sản phẩm trong một đơn hàng**. `SalesAmount` là doanh thu của dòng hàng, tính bằng VND.

### 3.1. DimProduct

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Bàn phím | Accessories |
| P02 | Màn hình | Electronics |
| P03 | Chuột | Accessories |

### 3.2. DimCustomer

| CustomerKey | CustomerName | Region |
|---|---|---|
| C01 | An | North |
| C02 | Bình | Central |
| C03 | Chi | South |

### 3.3. DimDate

| DateKey | Date | Month |
|---:|---|---|
| 20260601 | 2026-06-01 | 2026-06 |
| 20260602 | 2026-06-02 | 2026-06 |
| 20260603 | 2026-06-03 | 2026-06 |
| 20260604 | 2026-06-04 | 2026-06 |

### 3.4. FactSales

| SalesLineID | OrderID | DateKey | ShipDateKey | ProductKey | CustomerKey | Qty | SalesAmount |
|---|---|---:|---:|---|---|---:|---:|
| S001 | O101 | 20260601 | 20260602 | P01 | C01 | 2 | 200.000 |
| S002 | O101 | 20260601 | 20260603 | P02 | C02 | 1 | 200.000 |
| S003 | O102 | 20260602 | 20260603 | P01 | C02 | 1 | 100.000 |
| S004 | O103 | 20260603 | 20260604 | P03 | C03 | 3 | 150.000 |
| S005 | O104 | 20260603 | 20260604 | P02 | C01 | 1 | 200.000 |

Tổng doanh thu toàn bộ fact là **850.000 VND** với **5 dòng**. Tổng theo từng dimension:

| Phân nhóm | Giá trị | Doanh thu |
|---|---|---:|
| Category | Accessories | 450.000 |
| Category | Electronics | 400.000 |
| Region | North | 400.000 |
| Region | Central | 300.000 |
| Region | South | 150.000 |
| Date | 2026-06-01 | 400.000 |
| Date | 2026-06-02 | 100.000 |
| Date | 2026-06-03 | 350.000 |
| Date | 2026-06-04 | 0 (không có đơn đặt ngày này) |

Các con số này là mốc đối soát độc lập. Khi một slicer lọc đúng, tổng phải thay đổi theo bảng trên.

## 4. Tạo quan hệ dimension-to-fact

Trong Power BI Desktop, mở **Model view**. Kéo khóa từ mỗi dimension sang khóa tương ứng trong FactSales hoặc dùng **Manage relationships → New**.

| Bảng phía 1 | Khóa | Bảng phía nhiều | Khóa | Cardinality | Cross filter direction |
|---|---|---|---|---|---|
| DimProduct | ProductKey | FactSales | ProductKey | One-to-many (1:*) | Single |
| DimCustomer | CustomerKey | FactSales | CustomerKey | One-to-many (1:*) | Single |
| DimDate | DateKey | FactSales | DateKey | One-to-many (1:*) | Single |
| DimDate | DateKey | FactSales | ShipDateKey | One-to-many (1:*) | Single, Inactive |

Đặt ba quan hệ ProductKey, CustomerKey và DateKey ở trạng thái **Active**. Quan hệ ShipDateKey để **Inactive** và chỉ kích hoạt trong measure cần phân tích theo ngày giao. Trong mỗi dimension, khóa phải duy nhất và không rỗng. Trong FactSales, khóa dimension có thể lặp vì nhiều dòng giao dịch cùng sản phẩm, khách hàng hoặc ngày.

### 4.1. Sơ đồ mô hình

~~~mermaid
flowchart TB
    P["DimProduct<br/>1 row per product"]
    C["DimCustomer<br/>1 row per customer"]
    D["DimDate<br/>1 row per date"]
    F["FactSales<br/>1 row per sales line"]
    P -->|"ProductKey 1 → *"| F
    C -->|"CustomerKey 1 → *"| F
    D -->|"DateKey 1 → *"| F
    D -.->|"ShipDateKey 1 → * (inactive)"| F
~~~

Mũi tên liền biểu thị các quan hệ Active Single. Mũi tên nét đứt biểu thị quan hệ ShipDateKey Inactive, chỉ được dùng khi measure kích hoạt bằng USERELATIONSHIP. Mỗi dimension có thể lọc FactSales theo hướng đã đặt; FactSales không tự truyền bộ lọc ngược về các dimension khác.

### 4.2. Kiểm tra phía 1 và phía nhiều

Trước khi tạo quan hệ:

- DimProduct[ProductKey] phải có đúng ba giá trị duy nhất P01, P02, P03.
- DimCustomer[CustomerKey] phải có đúng ba giá trị duy nhất C01, C02, C03.
- DimDate[DateKey] phải có đúng bốn giá trị duy nhất.
- FactSales có năm dòng, mỗi dòng mang đúng một khóa ProductKey, CustomerKey, DateKey và ShipDateKey.
- Mỗi khóa trong FactSales phải tìm thấy bản ghi tương ứng ở dimension; kiểm tra cả ShipDateKey dù quan hệ đó đang Inactive.

Nếu dimension có ProductKey trùng, Power BI không thể dùng nó làm phía 1 của quan hệ One-to-many. Cần sửa dữ liệu dimension hoặc tạo khóa đại diện đúng grain; không đổi sang Both để né lỗi khóa trùng.

## 5. Quan sát filter context bằng measure và slicer

Tạo các measure cơ bản trong bảng FactSales:

~~~dax
Sales Amount =
SUM ( FactSales[SalesAmount] )

Sales Rows =
COUNTROWS ( FactSales )

Distinct Orders =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Tạo một trang kiểm tra gồm:

- Slicer `DimProduct[Category]`.
- Slicer `DimCustomer[Region]`.
- Slicer `DimDate[Date]`.
- Card hiển thị `[Sales Amount]`, `[Sales Rows]`, `[Distinct Orders]`.
- Table visual hiển thị `DimProduct[ProductName]`, `[Sales Amount]`, `[Sales Rows]`.

Chọn từng giá trị và so sánh với mốc ở mục 3. Khi chọn Accessories, card phải hiển thị 450.000 VND và 3 dòng fact. Khi chọn Electronics, kết quả là 400.000 VND và 2 dòng. Khi chọn Region = North, kết quả là 400.000 VND và 2 dòng.

### 5.1. Theo dõi nhiều dimension cùng lọc một fact

Chọn Category = Accessories và Region = North. Hai dimension cùng truyền bộ lọc tới FactSales. Kết quả chỉ còn dòng S001 (P01, C01), nên:

- Sales Amount = **200.000 VND**.
- Sales Rows = **1**.
- Distinct Orders = **1**.

Đổi Region sang Central: kết quả là dòng S003 (P01, C02), doanh thu **100.000 VND**. Đổi Region sang South: kết quả là dòng S004 (P03, C03), doanh thu **150.000 VND**.

Đây là giao của hai tập khóa trong FactSales. Không cần tạo quan hệ DimProduct ↔ DimCustomer; cũng không cần Both để hai slicer cùng tác động lên FactSales.

### 5.2. Kiểm tra hướng lọc trên Model view

Chọn từng đường quan hệ và mở **Edit relationship**:

1. Xác nhận đúng cột khóa ở hai đầu.
2. Kiểm tra Cardinality là One-to-many (1:*).
3. Kiểm tra Cross filter direction là Single.
4. Kiểm tra Make this relationship active được bật.
5. Đóng hộp thoại và xem mũi tên trên sơ đồ model.

Nếu giao diện hiển thị tên phía 1 và phía nhiều ngược với dự kiến, hãy kiểm tra dữ liệu khóa và cardinality. Không chỉ dựa vào vị trí bảng trên canvas để suy luận hướng lọc.

## 6. Bộ lọc không truyền từ dimension này sang dimension khác

Với ba quan hệ Single trong mô hình sao, bộ lọc từ DimProduct đi tới FactSales. Nó không tự đi ngược từ FactSales sang DimCustomer hoặc DimDate.

Ví dụ, chọn Category = Electronics. FactSales chỉ còn S002 và S005, doanh thu 400.000 VND. Nhưng slicer hoặc danh sách CustomerName trong DimCustomer vẫn có thể hiển thị An, Bình và Chi vì bảng DimCustomer không được lọc ngược từ fact.

Điều này không có nghĩa measure theo khách hàng bị sai. Khi đặt DimCustomer[CustomerName] trên hàng của visual và [Sales Amount] ở Values, filter context của từng khách hàng và slicer sản phẩm cùng áp dụng lên FactSales:

| Customer | Doanh thu Electronics |
|---|---:|
| An | 200.000 |
| Bình | 200.000 |
| Chi | (blank) |

Khách Chi vẫn có thể xuất hiện như một mục dimension không có dữ liệu phù hợp. Nếu muốn chỉ hiển thị khách hàng có doanh thu trong lựa chọn hiện tại, đặt visual-level filter [Sales Amount] is not blank hoặc greater than 0. Cách này lọc visual theo measure, không cần đổi quan hệ thành Both.

### 6.1. Phân biệt lọc dữ liệu fact và lọc danh sách dimension

- **Measure trong visual:** filter từ nhiều dimension giao nhau tại fact; kết quả measure phản ánh đúng giao của các điều kiện.
- **Slicer/list dimension:** danh sách giá trị của dimension không nhất thiết bị thu hẹp bởi lựa chọn ở dimension khác khi các quan hệ đều Single.
- **Show items with no data:** có thể làm visual tiếp tục hiển thị thành viên dimension dù measure trả blank.
- **Visual-level filter:** có thể ẩn thành viên không có kết quả mà không thay đổi hướng truyền lọc trong model.

Đừng bật Both chỉ vì muốn danh sách slicer thứ hai tự rút gọn theo slicer thứ nhất. Trước tiên hãy xác định đó là yêu cầu về hiển thị danh sách hay yêu cầu tính toán measure.

## 7. Single và Both: khi nào nên dùng?

Cross filter direction **Single** cho phép bộ lọc truyền theo một chiều của quan hệ. Trong quan hệ dimension-to-fact, hướng đó thường là từ phía 1 sang phía nhiều. **Both** cho phép filter context truyền theo cả hai hướng qua quan hệ.

| Thiết lập | Hành vi | Hệ quả thường gặp |
|---|---|---|
| Single | Dimension lọc fact | Dễ dự đoán, phù hợp mô hình sao, thường là lựa chọn mặc định. |
| Both | Dimension và fact có thể lọc ngược lẫn nhau | Có thể giúp một số tình huống bridge/many-to-many, nhưng dễ tạo đường lọc mơ hồ và tăng chi phí tính toán. |

### 7.1. Điều gì thay đổi khi bật Both?

Trong một bản sao của mô hình thực hành, đổi quan hệ DimProduct–FactSales sang Both. Khi đó bộ lọc sản phẩm có thể truyền từ DimProduct vào FactSales rồi quay ngược lên DimCustomer qua quan hệ DimCustomer–FactSales nếu quan hệ này cũng cho phép đường truyền ngược phù hợp.

Ví dụ chọn Electronics có thể làm danh sách khách hàng chỉ còn An và Bình, vì hai khách đó có dòng fact thuộc Electronics. Tuy nhiên, kết quả phụ thuộc toàn bộ mạng quan hệ, các quan hệ Active và những đường lọc khác trong model. Khi thêm một dimension hoặc bridge mới, có thể xuất hiện nhiều đường truyền giữa hai bảng.

### 7.2. Rủi ro khi dùng Both thiếu kiểm soát

- **Ambiguous paths:** có hơn một đường truyền bộ lọc giữa hai bảng; Power BI có thể từ chối quan hệ hoặc kết quả trở nên khó dự đoán.
- **Filter propagation ngoài ý muốn:** chọn một giá trị có thể thu hẹp những bảng khác qua nhiều bước quan hệ.
- **Hiệu năng:** bộ máy phải đánh giá thêm đường lọc và tập giá trị trung gian; tác động phụ thuộc kích thước và độ phức tạp mô hình.
- **Khó bảo trì:** người khác khó biết measure bị tác động bởi đường lọc nào khi model có nhiều quan hệ Both.
- **Rủi ro bảo mật:** Cross filter direction và security filter direction là hai thiết lập khác nhau. Nếu cần RLS truyền ngược qua quan hệ, phải xem xét tùy chọn **Apply security filter in both directions** khi nền tảng cho phép và kiểm thử bằng View as role; không giả định chọn Both cho báo cáo thông thường đã cấu hình đúng RLS.

Both không tự động làm số liệu sai. Rủi ro xuất hiện khi bật mà không có mục đích rõ, không kiểm tra đường lọc và không đối soát kết quả.

### 7.3. Quy trình quyết định

Trước khi đổi một quan hệ sang Both, trả lời:

1. Bảng nào cần lọc bảng nào, trong tình huống báo cáo cụ thể nào?
2. Có thể đạt yêu cầu bằng visual-level filter hoặc measure DAX không?
3. Có thể tạo bridge với khóa và grain rõ ràng không?
4. Có đường quan hệ nào khác nối cùng các bảng không?
5. Kết quả measure, hiệu năng và RLS đã được kiểm tra sau thay đổi chưa?

Nếu chưa xác định được một tình huống cụ thể cần truyền ngược, giữ Single.

Lưu ý: để một bộ lọc sản phẩm đi qua FactSales rồi tiếp tục lọc DimCustomer, cả quan hệ DimProduct–FactSales và đường FactSales–DimCustomer phải cho phép truyền theo chiều cần thiết. Chỉ đổi một trong hai quan hệ sang Both có thể chưa tạo được đường lọc ngược hoàn chỉnh.

## 8. Bridge và many-to-many: truyền bộ lọc có chủ đích

Một khách hàng có thể thuộc nhiều nhóm, một đơn có thể mang nhiều tag hoặc một nhân viên có thể tham gia nhiều dự án. Đây là quan hệ nhiều-nhiều ở cấp nghiệp vụ. Thay vì nối trực tiếp hai bảng có khóa lặp ở cả hai phía, thường nên tạo **bridge table** ghi nhận từng cặp khóa.

Ví dụ một đơn có nhiều tag:

DimTag:

| TagKey | TagName |
|---|---|
| T01 | VIP |
| T02 | ONLINE |
| T03 | PROMO |

BridgeOrderTag:

| OrderID | TagKey |
|---|---|
| O101 | T01 |
| O101 | T02 |
| O102 | T03 |
| O104 | T01 |
| O104 | T03 |

DimOrder lưu mỗi OrderID đúng một lần: O101, O102, O103, O104.

Tạo các quan hệ:

| Phía 1 | Phía nhiều | Hướng |
|---|---|---|
| DimTag[TagKey] | BridgeOrderTag[TagKey] | Single |
| DimOrder[OrderID] | BridgeOrderTag[OrderID] | Single |
| DimOrder[OrderID] | FactSales[OrderID] | Single |

Với cả ba quan hệ Single, chọn tag lọc BridgeOrderTag nhưng không lọc ngược về DimOrder. Nếu muốn tính doanh thu của các đơn thuộc tag đã chọn, có thể chuyển danh sách OrderID từ bridge sang FactSales trong measure bằng TREATAS, không nhất thiết bật Both cho toàn bộ model.

~~~dax
Sales Amount =
SUM ( FactSales[SalesAmount] )

Sales by Selected Tags =
IF (
    ISFILTERED ( DimTag[TagName] ),
    CALCULATE (
        [Sales Amount],
        TREATAS (
            VALUES ( BridgeOrderTag[OrderID] ),
            FactSales[OrderID]
        )
    ),
    [Sales Amount]
)
~~~

Khi tag được chọn, VALUES(BridgeOrderTag[OrderID]) trả về các đơn khớp tag trong filter context hiện tại. TREATAS áp dụng tập OrderID đó lên FactSales. Khi không có filter Tag, measure trả tổng doanh thu thông thường để không vô tình loại các đơn không gắn tag.

### 8.1. Chọn Both hay dùng TREATAS?

| Tiêu chí | Both trên quan hệ bridge | TREATAS trong measure |
|---|---|---|
| Phạm vi tác động | Có thể thay đổi đường lọc của nhiều visual và measure | Chỉ tác động measure chứa TREATAS |
| Khả năng giải thích | Cần hiểu toàn bộ mạng quan hệ | Logic truyền khóa thể hiện ngay trong measure |
| Tái sử dụng | Có thể thuận tiện khi nhiều visual cần cùng hành vi | Có thể tạo measure dùng chung |
| Rủi ro | Tạo đường lọc mơ hồ khi model phức tạp | Measure cần xử lý rõ trường hợp không chọn tag và ngữ cảnh nhiều tag |

Nếu yêu cầu là một measure cụ thể tính doanh thu theo tag, TREATAS thường dễ giới hạn phạm vi hơn. Nếu nhiều luồng phân tích thực sự cần truyền bộ lọc ngược qua bridge, có thể cân nhắc Both trên đúng quan hệ cần thiết sau khi kiểm tra ambiguity và RLS.

### 8.2. Chuẩn bị bảng bridge đầy đủ

Trong ví dụ này, tạo DimTag gồm các giá trị VIP, ONLINE và PROMO; BridgeOrderTag lưu từng cặp OrderID–TagKey. Tạo DimOrder với mỗi OrderID một lần. Các quan hệ đều Single:

- DimTag[TagKey] 1 → * BridgeOrderTag[TagKey].
- DimOrder[OrderID] 1 → * BridgeOrderTag[OrderID].
- DimOrder[OrderID] 1 → * FactSales[OrderID].

Đảm bảo DimOrder[OrderID] duy nhất. BridgeOrderTag không được có cặp OrderID–TagKey trùng nếu nghiệp vụ quy định mỗi tag chỉ gắn một lần cho một đơn.

Với slicer DimTag[TagName], measure Sales by Selected Tags sẽ trả:

| Tag được chọn | Các đơn phù hợp | Doanh thu |
|---|---|---:|
| VIP | O101, O104 | 600.000 |
| ONLINE | O101 | 400.000 |
| PROMO | O102, O104 | 300.000 |

O101 có cả VIP và ONLINE; O104 có VIP và PROMO. Khi chọn nhiều tag, measure lấy hợp các OrderID phù hợp và mỗi dòng FactSales chỉ được tính một lần trong tổng của lựa chọn đó. Tuy nhiên, nếu dựng biểu đồ doanh thu theo từng tag, doanh thu một đơn nhiều tag có thể xuất hiện ở nhiều cột tag; tổng các cột có thể lớn hơn tổng doanh thu duy nhất. Cần ghi rõ báo cáo đang phân bổ doanh thu theo tag hay đếm doanh thu đơn có gắn tag.

## 9. Quan hệ Active, Inactive và vai trò ngày

Một bảng FactSales có thể chứa nhiều ngày nghiệp vụ như OrderDate, ShipDate và DeliveryDate. Cùng một DimDate có thể nối tới nhiều cột ngày, nhưng thông thường chỉ một quan hệ giữa cùng hai bảng được Active tại một thời điểm để lọc mặc định.

Ví dụ:

| Dimension | Fact column | Trạng thái | Ý nghĩa |
|---|---|---|---|
| DimDate[DateKey] | FactSales[DateKey] | Active | Báo cáo theo ngày đặt hàng mặc định |
| DimDate[DateKey] | FactSales[ShipDateKey] | Inactive | Chỉ dùng khi measure yêu cầu ngày giao |

Measure dùng ngày đặt hàng:

~~~dax
Sales by Order Date =
SUM ( FactSales[SalesAmount] )
~~~

Measure dùng ngày giao hàng:

~~~dax
Sales by Ship Date =
CALCULATE (
    [Sales by Order Date],
    USERELATIONSHIP (
        DimDate[DateKey],
        FactSales[ShipDateKey]
    )
)
~~~

USERELATIONSHIP kích hoạt quan hệ Inactive trong phạm vi phép tính CALCULATE. Nó không thay đổi trạng thái Active của model và không phải là thiết lập Both. Với fixture, lọc theo ngày giao 2026-06-04 phải trả 350.000 VND (S004 + S005). Hướng truyền lọc của quan hệ vẫn cần được thiết kế rõ ràng.

### 9.1. Khi nào dùng hai bảng ngày riêng?

Nếu báo cáo cần đồng thời hiển thị slicer ngày đặt hàng và ngày giao hàng, có thể tạo hai role-playing dimensions như DimOrderDate và DimShipDate, mỗi bảng có quan hệ Active Single tới cột ngày tương ứng. Cách này giúp hai slicer hoạt động độc lập và người đọc dễ hiểu vai trò ngày.

Không tạo nhiều bản sao DimDate tùy tiện. Hãy đặt tên rõ vai trò, đánh dấu date table đúng cách và bảo đảm các bảng ngày có cùng dải ngày, thuộc tính năm/tháng và quy tắc ngày làm việc.

## 10. Đường lọc mơ hồ và cách đọc cảnh báo

Đường lọc mơ hồ (*ambiguous path*) xuất hiện khi mô hình có nhiều đường quan hệ có thể truyền bộ lọc giữa cùng các bảng. Tình huống thường gặp là bật Both trên nhiều quan hệ trong một mô hình có nhiều fact, bridge hoặc dimension dùng chung.

Ví dụ, nếu DimProduct và DimCustomer đều lọc FactSales theo Single, mô hình có hai nhánh độc lập cùng đi vào fact; điều đó không phải ambiguous path. Nhưng nếu thêm quan hệ Both hoặc bridge tạo thêm đường vòng giữa các bảng, Power BI có thể phát hiện nhiều đường lọc hợp lệ và không cho kích hoạt một số quan hệ.

### 10.1. Quy trình tìm đường gây mơ hồ

1. Mở Model view và tạm ẩn các bảng không liên quan khỏi sơ đồ làm việc bằng cách sắp xếp canvas.
2. Tìm các quan hệ Both và quan hệ Many-to-many.
3. Theo dõi từng đường có thể đi từ dimension nguồn tới bảng đích.
4. Xác định đường nào là cần thiết cho nghiệp vụ và đường nào được tạo ra ngoài ý muốn.
5. Đưa quan hệ về Single nếu không cần truyền ngược; dùng bridge hoặc TREATAS nếu chỉ một measure cần luồng đặc biệt.
6. Kích hoạt lại quan hệ cần thiết và chạy lại bộ kiểm thử measure.

Không xóa quan hệ hoặc đổi cardinality chỉ để làm cảnh báo biến mất. Trước tiên xác nhận grain và khóa của từng bảng; sau đó mới chọn lại mô hình.

### 10.2. Không nhầm quan hệ mơ hồ với dữ liệu khóa không khớp

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Power BI báo không thể xác định đường lọc duy nhất | Nhiều đường quan hệ Active/Both nối các bảng |
| Một số dòng fact không xuất hiện khi lọc dimension | Khóa ngoại trong fact không có khóa tương ứng ở dimension |
| Không thể tạo quan hệ One-to-many | Khóa phía dimension bị trùng hoặc không đúng grain |
| Measure tổng toàn bộ đúng nhưng theo nhóm bị blank | Quan hệ sai cột, Inactive, filter direction hoặc khóa không khớp |
| Slicer hiển thị nhiều giá trị không có doanh thu | Dimension không bị lọc ngược, hoặc visual bật Show items with no data |

## 11. Kiểm tra hướng truyền lọc bằng DAX

Tạo thêm measure chẩn đoán:

~~~dax
Fact Row Count =
COUNTROWS ( FactSales )

Product Keys In Fact =
CONCATENATEX (
    VALUES ( FactSales[ProductKey] ),
    FactSales[ProductKey],
    ", ",
    FactSales[ProductKey],
    ASC
)

Product Keys In Dimension =
CONCATENATEX (
    VALUES ( DimProduct[ProductKey] ),
    DimProduct[ProductKey],
    ", ",
    DimProduct[ProductKey],
    ASC
)
~~~

Đặt ba measure trong Card hoặc Table, rồi chọn Category = Accessories. Kỳ vọng:

- Fact Row Count = **3**.
- Product Keys In Fact = **P01, P03**.
- Product Keys In Dimension = **P01, P03**.

Đổi Category = Electronics:

- Fact Row Count = **2**.
- Product Keys In Fact = **P02**.
- Product Keys In Dimension = **P02**.

Hai tập khóa khớp chứng minh bộ lọc từ DimProduct đã đến FactSales. Nếu dimension hiển thị P01, P02, P03 trong khi fact chỉ có P01, P03, hãy kiểm tra visual có đang bỏ qua slicer, dùng bảng không liên quan hoặc quan hệ chưa Active.

### 11.1. Kiểm tra bằng measure độc lập

~~~dax
Accessories Sales =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS ( DimProduct[Category] = "Accessories" )
)

Sales Ignoring Product =
CALCULATE (
    [Sales Amount],
    REMOVEFILTERS ( DimProduct )
)
~~~

Accessories Sales giữ filter context hiện tại và thêm điều kiện Category = Accessories. Sales Ignoring Product loại bộ lọc đến từ DimProduct nhưng vẫn giữ filter từ DimCustomer, DimDate và các bộ lọc khác. Với Region = North, Sales Ignoring Product phải là 400.000 VND; Accessories Sales là 200.000 VND.

REMOVEFILTERS chỉ thay đổi filter context bên trong measure. Nó không thay đổi hướng quan hệ của model.

## 12. Quy trình chẩn đoán khi slicer không lọc đúng

Khi chọn một giá trị nhưng card hoặc biểu đồ không thay đổi như mong đợi, kiểm tra theo thứ tự từ dữ liệu tới visual:

1. **Xác nhận trường slicer:** trường đang dùng phải thuộc đúng dimension liên quan, không phải cột cùng tên ở một bảng staging hoặc bảng rời.
2. **Kiểm tra quan hệ:** quan hệ phải tồn tại, Active và nối đúng khóa.
3. **Kiểm tra hướng:** dimension phải lọc được fact theo Cross filter direction hiện tại.
4. **Kiểm tra cardinality:** khóa phía 1 phải duy nhất; fact không có khóa ngoại bị thiếu hoặc không khớp.
5. **Kiểm tra filter context khác:** page filter, report filter, visual filter, interaction giữa visual và bookmark có thể đang giới hạn kết quả.
6. **Kiểm tra measure:** ALL, REMOVEFILTERS, ALLEXCEPT hoặc logic DAX có thể chủ động loại bỏ một số bộ lọc.
7. **Kiểm tra visual:** bật Show items with no data, visual interaction bị tắt hoặc trường hiển thị lấy từ bảng khác có thể khiến hành vi trông khác dự kiến.
8. **Kiểm tra quan hệ Inactive:** nếu measure cần dùng ngày hoặc vai trò khóa khác, xác nhận đã dùng USERELATIONSHIP đúng cặp cột.

### 12.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Slicer Product không đổi Sales Amount | Quan hệ thiếu, Inactive hoặc nối sai ProductKey | Kiểm tra relationship properties và khóa. |
| Sales Amount đúng nhưng Customer list không thu hẹp | Single chỉ lọc dimension xuống fact | Dùng visual-level filter theo measure nếu mục tiêu là ẩn khách không có doanh thu. |
| Tổng theo Category lớn hơn tổng fact | Fact bị nhân bản ở bước ETL hoặc quan hệ/model tạo phép đếm lặp | Kiểm tra grain fact, khóa và phép merge/expand trước model. |
| Một số dòng fact không thuộc dimension nào | Khóa ngoại null hoặc không khớp | Tạo báo cáo orphan keys; bổ sung Unknown member nếu có quy tắc nghiệp vụ. |
| Không thể kích hoạt quan hệ | Có đường lọc khác gây ambiguity hoặc quan hệ trùng vai trò | Kiểm tra các đường Both, bridge và role-playing dimensions. |
| Measure theo ShipDate bằng blank | Quan hệ ShipDate Inactive chưa được kích hoạt hoặc kiểu ngày/khóa không khớp | Dùng USERELATIONSHIP và kiểm tra khóa ngày. |
| RLS trả dữ liệu khác dự kiến | Security filter không truyền theo đường cần thiết hoặc thiết lập RLS chưa đúng | Kiểm tra View as role và các quan hệ liên quan; không suy luận từ slicer thông thường. |

### 12.2. Kiểm tra khóa ngoại không khớp

Giả sử các query Power Query nguồn cũng được đặt tên FactSales và DimProduct. Có thể tạo một query kiểm tra để tìm các ProductKey trong FactSales không tồn tại ở DimProduct. Logic kiểm tra là left anti join:

~~~powerquery
OrphanProductKeys =
    Table.NestedJoin(
        FactSales,
        {"ProductKey"},
        DimProduct,
        {"ProductKey"},
        "ProductMatch",
        JoinKind.LeftAnti
    )
~~~

Kết quả phải rỗng nếu mọi dòng fact đều có sản phẩm hợp lệ. Lặp lại cho CustomerKey và DateKey. Nếu có khóa ngoại rỗng hoặc không khớp, quyết định cách xử lý với chủ sở hữu dữ liệu; không tự loại giao dịch khỏi báo cáo.

### 12.3. Kiểm tra tương tác visual

Nếu slicer hoạt động với một biểu đồ nhưng không tác động đến biểu đồ khác, chọn slicer rồi vào **Format → Edit interactions**. Kiểm tra biểu tượng Filter/None trên từng visual. Quan hệ model có thể hoàn toàn đúng nhưng tương tác giữa hai visual đã bị đặt thành None. Đây là thiết lập của trang báo cáo, không phải Cross filter direction.

Nếu dùng bookmark, kiểm tra bookmark có lưu trạng thái Data và có khôi phục lựa chọn slicer cũ hay không. Xóa bộ lọc trang và report trước khi kết luận quan hệ bị lỗi.

## 13. Ma trận kiểm thử hướng truyền bộ lọc

Sau khi tạo mô hình và measure ở các mục trước, chạy các ca sau. Xóa lựa chọn slicer trước mỗi test trừ khi ca kiểm thử yêu cầu kết hợp.

| Test | Thiết lập | Kết quả mong đợi |
|---|---|---|
| T01 — Baseline | Không chọn slicer | 850.000 VND, 5 dòng fact, 4 đơn. |
| T02 — Product category | Category = Accessories | 450.000 VND, 3 dòng fact, 3 đơn. |
| T03 — Product category | Category = Electronics | 400.000 VND, 2 dòng fact, 2 đơn. |
| T04 — Customer region | Region = North | 400.000 VND, 2 dòng fact, 2 đơn. |
| T05 — Date | Date = 2026-06-02 | 100.000 VND, 1 dòng fact, 1 đơn. |
| T06 — Intersect dimensions | Accessories + North | 200.000 VND, 1 dòng fact, 1 đơn. |
| T07 — Intersect dimensions | Accessories + Central | 100.000 VND, 1 dòng fact, 1 đơn. |
| T08 — Dimension list | Electronics + CustomerName visual | An 200.000; Bình 200.000; Chi blank nếu Show items with no data được bật. |
| T09 — Single direction | Product slicer và Customer list | Fact/measure thay đổi; danh sách dimension Customer không bị lọc ngược mặc định. |
| T10 — Both experiment | Bật Both trong bản sao model cho các quan hệ cần thiết | Customer list có thể thu hẹp; xác nhận không tạo đường mơ hồ. |
| T11 — Tag bridge | Tag = VIP | 600.000 VND qua measure Sales by Selected Tags. |
| T12 — Tag bridge | Tag = PROMO | 300.000 VND qua measure Sales by Selected Tags. |
| T13 — Multi-tag | Chọn VIP và PROMO | Hợp OrderID O101, O102, O104; doanh thu 700.000 VND, mỗi dòng fact chỉ tính một lần trong tổng lựa chọn. |
| T14 — ShipDate | Dùng measure USERELATIONSHIP và chọn 2026-06-04 | Measure theo ShipDate trả 350.000 VND; measure OrderDate theo quan hệ Active trả blank/0 vì không có đơn đặt ngày 04/06. |
| T15 — Orphan key | Thêm một FactSales.ProductKey không tồn tại trong DimProduct trên bản sao test | Query anti join trả dòng ngoại lệ; không âm thầm bỏ dòng. |

T10 là một thử nghiệm có chủ đích trên bản sao mô hình, không phải yêu cầu chuyển mọi quan hệ sang Both. Sau khi kiểm thử, ghi rõ quan hệ nào được giữ Single/Both và lý do.

## 14. Bài tập thực hành

Dùng bốn bảng DimProduct, DimCustomer, DimDate và FactSales tại mục 3. Mỗi dòng FactSales là một dòng sản phẩm; SalesAmount tính bằng VND. Ba quan hệ dimension-to-fact ban đầu đều Active, One-to-many, Single.

**Yêu cầu:**

1. Vẽ hướng truyền bộ lọc của ba quan hệ trong mô hình sao.
2. Khi chọn Category = Accessories, tính Sales Amount, Sales Rows và Distinct Orders.
3. Khi chọn Accessories + North, xác định dòng fact còn lại và doanh thu.
4. Khi chọn Electronics, giải thích vì sao Customer Chi vẫn có thể xuất hiện trong một visual dù measure trả blank.
5. Phân biệt cardinality One-to-many với Cross filter direction Single.
6. Nêu rủi ro nếu đổi cả quan hệ DimProduct–FactSales và DimCustomer–FactSales thành Both.
7. Dùng bridge tag và TREATAS, tính doanh thu khi chọn PROMO.
8. Giải thích vì sao chọn VIP và PROMO cùng lúc phải lấy hợp các OrderID, không cộng hai tổng tag một cách máy móc.
9. Viết measure dùng USERELATIONSHIP để tính theo ShipDate thay vì OrderDate.
10. Nêu thứ tự kiểm tra khi slicer không làm thay đổi measure.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | DimProduct → FactSales; DimCustomer → FactSales; DimDate → FactSales. Cả ba đều Single. |
| 2 | Accessories gồm P01 và P03: Sales Amount **450.000 VND**, Sales Rows **3**, Distinct Orders **3**. |
| 3 | Chỉ còn S001 (P01, C01): **200.000 VND**, 1 dòng, 1 đơn. |
| 4 | Single truyền filter từ DimProduct xuống FactSales, không lọc ngược danh sách DimCustomer. Measure cho Chi blank vì không có dòng FactSales vừa Electronics vừa Customer C03. |
| 5 | Cardinality nói về số lượng khóa ở hai phía; Cross filter direction nói về hướng truyền filter context. Hai thuộc tính độc lập. |
| 6 | Bộ lọc có thể truyền ngược từ fact tới các dimension, làm danh sách slicer thay đổi và có thể tạo đường lọc mơ hồ khi thêm quan hệ/bridge khác; cần kiểm tra hiệu năng và RLS. |
| 7 | PROMO gồm O102 và O104: 100.000 + 200.000 = **300.000 VND**. |
| 8 | O104 có thể xuất hiện ở cả VIP và PROMO. Khi chọn cả hai tag, VALUES(OrderID) tạo tập khóa phân biệt O101, O102, O104; FactSales chỉ tính mỗi dòng một lần, tổng **700.000 VND**. |
| 9 | Dùng CALCULATE([Sales by Order Date], USERELATIONSHIP(DimDate[DateKey], FactSales[ShipDateKey])). |
| 10 | Kiểm tra trường slicer → quan hệ Active/đúng khóa → hướng lọc → cardinality/khóa → filter context/visual interactions → logic measure → quan hệ Inactive/RLS. |

## 15. Checklist và ghi nhớ

- [ ] Fact có grain được mô tả rõ; khóa dimension trong fact là khóa ngoại.
- [ ] Khóa phía 1 của mỗi dimension duy nhất và không rỗng.
- [ ] Quan hệ nối đúng cặp khóa và đúng cardinality.
- [ ] Cross filter direction được đặt Single từ dimension tới fact làm mặc định.
- [ ] Quan hệ cần dùng mặc định được đặt Active; quan hệ vai trò khác được xử lý rõ bằng USERELATIONSHIP hoặc dimension riêng.
- [ ] Các dimension cùng lọc fact cho kết quả giao đúng; không tạo quan hệ trực tiếp giữa các dimension chỉ để nối slicer.
- [ ] Không bật Both chỉ để thu hẹp danh sách slicer; cân nhắc visual-level filter hoặc measure.
- [ ] Bridge có khóa và grain rõ; measure TREATAS xử lý đúng trường hợp không chọn và chọn nhiều giá trị.
- [ ] Đã kiểm tra đường lọc mơ hồ, hiệu năng và RLS sau khi thay đổi quan hệ.
- [ ] Đã chạy ma trận kiểm thử và đối soát tổng fact với tổng theo dimension.

Hướng truyền bộ lọc là một phần của thiết kế mô hình, không phải một tùy chọn giao diện có thể bật tùy ý. Với mô hình sao, hãy bắt đầu bằng quan hệ Active One-to-many, Single từ dimension tới fact. Các dimension có thể cùng lọc fact mà không cần lọc ngược lẫn nhau. Chỉ dùng Both khi có một luồng nghiệp vụ cần thiết và đã kiểm tra mọi đường quan hệ; với một phép tính đặc biệt, TREATAS hoặc USERELATIONSHIP thường cho phạm vi kiểm soát rõ hơn. Sau mỗi thay đổi, xác minh filter context bằng measure, khóa và tổng đối soát trước khi phát hành báo cáo.
