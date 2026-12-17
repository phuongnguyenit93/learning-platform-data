# Dùng bảng cầu nối để xử lý quan hệ nhiều–nhiều

Một khách hàng có thể thuộc nhiều nhóm kinh doanh, chẳng hạn vừa là khách hàng SME, vừa mua hàng qua kênh Online và vừa tham gia chương trình Loyalty. Mỗi nhóm cũng có nhiều khách hàng. Khi cần phân tích doanh thu theo nhóm, việc nối trực tiếp hai bảng danh mục bằng một quan hệ nhiều–nhiều có thể làm mô hình khó kiểm soát, đặc biệt khi có thêm bảng doanh số, bộ lọc và nhiều chỉ số.

Trong chương **Mô hình dữ liệu Power BI** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn dùng **bảng cầu nối (bridge table)** để biểu diễn quan hệ nhiều–nhiều theo đúng độ hạt. Bảng cầu nối lưu từng cặp thành viên có quan hệ với nhau; các bảng danh mục và bảng sự kiện vẫn giữ vai trò riêng. Người học sẽ thiết kế quan hệ, kiểm soát hướng lọc, viết DAX để truyền bộ lọc qua cầu nối và phân biệt doanh thu được gắn đầy đủ vào nhiều nhóm với doanh thu được phân bổ theo tỷ trọng.

> **Nguyên tắc:** Bảng cầu nối giải quyết cách biểu diễn quan hệ nhiều–nhiều. Nó không tự quyết định một giao dịch được tính cho bao nhiêu nhóm hoặc doanh thu có được cộng ngang giữa các nhóm hay không. Quy tắc phân tích và phân bổ vẫn phải được định nghĩa riêng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện quan hệ nhiều–nhiều trong dữ liệu kinh doanh và giải thích vì sao khóa ở hai phía đều không duy nhất.
2. Xác định độ hạt của bảng danh mục, bảng cầu nối và bảng sự kiện.
3. Thiết kế bảng cầu nối có khóa ghép và các thuộc tính quan hệ cần thiết.
4. Tạo các quan hệ một–nhiều giữa bảng cầu nối với hai bảng danh mục trong Power BI.
5. Chọn hướng lọc một chiều, hai chiều hoặc dùng DAX TREATAS theo tình huống.
6. Phân biệt đếm khách hàng duy nhất với tổng số lượt khách hàng thuộc nhóm.
7. Phát hiện doanh thu bị đếm lặp khi một khách hàng thuộc nhiều nhóm.
8. Tính doanh thu phân bổ bằng trọng số và kiểm tra tổng trọng số theo khách hàng.
9. Kiểm tra mô hình bằng ma trận, slicer, tổng cộng và các ca dữ liệu biên.

## 2. Nhận diện quan hệ nhiều–nhiều

Quan hệ nhiều–nhiều xuất hiện khi một bản ghi ở bảng thứ nhất có thể liên kết với nhiều bản ghi ở bảng thứ hai, đồng thời một bản ghi ở bảng thứ hai cũng có thể liên kết với nhiều bản ghi ở bảng thứ nhất.

### 2.1. Ví dụ khách hàng và phân khúc

Một khách hàng có thể thuộc nhiều phân khúc:

- Khách hàng SME.
- Khách hàng mua qua kênh Online.
- Khách hàng Loyalty.

Một phân khúc cũng có nhiều khách hàng. Vì vậy:

- Một khách hàng có thể liên kết với nhiều phân khúc.
- Một phân khúc có thể liên kết với nhiều khách hàng.

Đây là quan hệ nhiều–nhiều giữa Customer và Segment.

### 2.2. Vì sao không thể đặt khóa duy nhất ở hai bảng danh mục?

Giả sử bảng DimCustomer:

| CustomerKey | CustomerName |
|---|---|
| C001 | An |
| C002 | Bình |
| C003 | Chi |

Bảng DimSegment:

| SegmentKey | SegmentName |
|---|---|
| S01 | SME |
| S02 | Online |
| S03 | Loyalty |

DimCustomer có một dòng cho mỗi khách hàng; DimSegment có một dòng cho mỗi phân khúc. Không thể thêm một cột SegmentKey duy nhất vào DimCustomer nếu một khách hàng có nhiều phân khúc. Cũng không thể thêm một CustomerKey duy nhất vào DimSegment vì mỗi phân khúc có nhiều khách hàng.

Nếu nhân bản dòng trong DimCustomer để ghi từng phân khúc, CustomerKey không còn duy nhất. Khi đó bảng khách hàng không còn là dimension ở độ hạt một dòng cho mỗi khách hàng và có thể làm nhân doanh số khi nối với FactSales.

### 2.3. Dùng bảng cầu nối

Tạo bảng **BridgeCustomerSegment**, mỗi dòng biểu diễn một quan hệ giữa một khách hàng và một phân khúc:

| CustomerKey | SegmentKey |
|---|---|
| C001 | S01 |
| C001 | S02 |
| C002 | S01 |
| C003 | S02 |
| C003 | S03 |

Độ hạt của bảng cầu nối là **một dòng cho mỗi cặp CustomerKey–SegmentKey hợp lệ**.

Khóa ghép của bảng này là:

**CustomerKey + SegmentKey**

CustomerKey có thể lặp nhiều lần vì một khách hàng thuộc nhiều phân khúc. SegmentKey cũng có thể lặp nhiều lần vì một phân khúc có nhiều khách hàng. Nhưng cùng một cặp CustomerKey–SegmentKey không nên xuất hiện nhiều lần nếu quan hệ chỉ được ghi nhận một lần.

## 3. Phân biệt độ hạt của các bảng trong mô hình

Một mô hình Power BI rõ ràng cần nêu một dòng trong mỗi bảng đại diện cho điều gì.

| Bảng | Độ hạt | Khóa chính hoặc khóa duy nhất |
|---|---|---|
| **DimCustomer** | Một dòng cho mỗi khách hàng | CustomerKey |
| **DimSegment** | Một dòng cho mỗi phân khúc | SegmentKey |
| **BridgeCustomerSegment** | Một dòng cho mỗi cặp khách hàng–phân khúc | CustomerKey + SegmentKey |
| **FactSales** | Một dòng cho mỗi dòng giao dịch bán hàng | SalesLineKey |

### 3.1. Ví dụ bảng FactSales

Giả sử bảng doanh số có cấu trúc:

| SalesLineKey | OrderID | CustomerKey | NetSalesVND |
|---|---|---|---:|
| L001 | O1001 | C001 | 1.000.000 |
| L002 | O1002 | C001 | 500.000 |
| L003 | O1003 | C002 | 800.000 |
| L004 | O1004 | C003 | 700.000 |
| **Tổng** | | | **3.000.000** |

FactSales có bốn dòng và tổng doanh thu 3.000.000 VND. CustomerKey có thể lặp vì một khách hàng có nhiều dòng giao dịch. Đây là hành vi bình thường ở bảng fact.

### 3.2. Mô hình logic

~~~mermaid
flowchart LR
    Segment["DimSegment<br/>1 dòng / phân khúc"] -->|"1 : *"| Bridge["BridgeCustomerSegment<br/>1 dòng / cặp khách hàng–phân khúc"]
    Customer["DimCustomer<br/>1 dòng / khách hàng"] <-->|"1 : *"| Bridge
    Customer -->|"1 : *"| Sales["FactSales<br/>1 dòng / dòng bán hàng"]
~~~

Trong sơ đồ, quan hệ giữa DimCustomer và BridgeCustomerSegment có thể được cấu hình hai chiều khi cần cho phép bộ lọc đi từ phân khúc qua cầu nối tới khách hàng. Ở phần sau, bài học cũng trình bày phương án giữ quan hệ một chiều và dùng TREATAS trong measure.

### 3.3. Vì sao không nối FactSales trực tiếp với BridgeCustomerSegment?

FactSales có nhiều dòng cho một CustomerKey; BridgeCustomerSegment cũng có nhiều dòng cho một CustomerKey. Nối trực tiếp hai bảng này theo CustomerKey tạo quan hệ nhiều–nhiều ở cấp dữ liệu và có thể nhân số dòng doanh số theo số phân khúc của khách hàng.

Thay vào đó:

- DimCustomer là danh mục khách hàng, một dòng mỗi CustomerKey.
- FactSales nối với DimCustomer bằng quan hệ một–nhiều.
- BridgeCustomerSegment lưu các cặp khách hàng–phân khúc.
- DimSegment và DimCustomer kết nối qua bảng cầu nối.

Nhờ vậy, mỗi bảng giữ đúng độ hạt và vai trò trong mô hình.

## 4. Tạo bảng cầu nối trong Power Query

Có thể tạo bảng cầu nối từ bảng phân công khách hàng–phân khúc do nghiệp vụ cung cấp, hoặc từ dữ liệu gốc có một dòng cho mỗi thành viên của nhóm.

### 4.1. Bảng nguồn

Giả sử nguồn là Excel Table tên **tblCustomerSegment**:

| CustomerKey | SegmentKey |
|---|---|
| C001 | S01 |
| C001 | S02 |
| C002 | S01 |
| C003 | S02 |
| C003 | S03 |
| C003 | S03 |

Dòng C003–S03 bị lặp do nguồn nạp trùng. Trước khi nạp vào model, cần kiểm tra khóa và loại bỏ cặp trùng chính xác.

### 4.2. Chuẩn hóa và khử trùng lặp cặp khóa

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){
        [Name="tblCustomerSegment"]
    }[Content],

    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"CustomerKey", type text},
            {"SegmentKey", type text}
        }
    ),

    Normalized = Table.TransformColumns(
        Typed,
        {
            {
                "CustomerKey",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            },
            {
                "SegmentKey",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    ),

    ValidKeys = Table.SelectRows(
        Normalized,
        each
            [CustomerKey] <> null
            and [CustomerKey] <> ""
            and [SegmentKey] <> null
            and [SegmentKey] <> ""
    ),

    DistinctPairs = Table.Distinct(
        ValidKeys,
        {"CustomerKey", "SegmentKey"}
    )
in
    DistinctPairs
~~~

Đặt tên query là **BridgeCustomerSegment**.

Table.Distinct phù hợp ở đây vì mục tiêu là loại các bản sao của cùng một cặp khóa. Nếu bảng cầu nối có thuộc tính quan hệ như ngày hiệu lực, vai trò hoặc trọng số, không được loại trùng chỉ theo hai khóa trước khi xác định quy tắc xử lý thuộc tính đó.

### 4.3. Kiểm tra khóa thiếu và khóa không tồn tại

Các cặp thiếu CustomerKey hoặc SegmentKey phải được đưa vào query ngoại lệ, không âm thầm xóa. Sau khi làm sạch, cần đối chiếu:

- Mọi CustomerKey trong bridge phải tồn tại trong DimCustomer.
- Mọi SegmentKey trong bridge phải tồn tại trong DimSegment.
- Không có cặp CustomerKey–SegmentKey bị lặp nếu quan hệ chỉ được lưu một lần.

Có thể dùng Merge Queries với Left Anti để tìm khóa mồ côi:

~~~powerquery
let
    Bridge = BridgeCustomerSegment,
    Customers = DimCustomer,

    OrphanCustomerLinks = Table.NestedJoin(
        Bridge,
        {"CustomerKey"},
        Customers,
        {"CustomerKey"},
        "CustomerMatch",
        JoinKind.LeftAnti
    )
in
    OrphanCustomerLinks
~~~

Tạo một query tương tự với DimSegment để tìm SegmentKey không có trong danh mục. Bản ghi mồ côi cần được sửa hoặc xác nhận theo quy trình quản trị dữ liệu.

## 5. Thiết lập quan hệ trong Power BI

Nạp bốn bảng vào Power BI Desktop:

- DimCustomer
- DimSegment
- BridgeCustomerSegment
- FactSales

Mở **Model view** và tạo các quan hệ.

### 5.1. Quan hệ giữa các bảng

| Bảng phía 1 | Bảng phía nhiều | Cardinality | Hướng lọc đề xuất ban đầu |
|---|---|---|---|
| DimSegment[SegmentKey] | BridgeCustomerSegment[SegmentKey] | One-to-many (1:*) | Single |
| DimCustomer[CustomerKey] | BridgeCustomerSegment[CustomerKey] | One-to-many (1:*) | Single hoặc Both có kiểm soát |
| DimCustomer[CustomerKey] | FactSales[CustomerKey] | One-to-many (1:*) | Single |

DimCustomer và DimSegment là dimension; BridgeCustomerSegment là bảng quan hệ; FactSales là fact. Cả hai dimension đều có khóa duy nhất ở phía 1.

### 5.2. Phương án A — dùng một quan hệ hai chiều có kiểm soát

Để bộ lọc Segment đi theo đường:

**DimSegment → BridgeCustomerSegment → DimCustomer → FactSales**

có thể cấu hình:

- DimSegment → BridgeCustomerSegment: Single.
- BridgeCustomerSegment ↔ DimCustomer: Both.
- DimCustomer → FactSales: Single.

Khi người dùng chọn S01, bộ lọc từ DimSegment đi tới các dòng bridge có S01. Quan hệ hai chiều giữa bridge và customer cho phép tập CustomerKey tương ứng lọc ngược về DimCustomer; từ đó DimCustomer lọc FactSales.

Đây là cách dễ quan sát trong Model view, nhưng cần thận trọng:

- Chỉ bật Both ở quan hệ cần thiết.
- Kiểm tra toàn bộ đường đi bộ lọc khi mô hình có nhiều fact, nhiều bridge hoặc dimension dùng chung.
- Tránh tạo nhiều đường lọc hai chiều có thể dẫn tới đường đi mơ hồ.
- Kiểm tra slicer từ các bảng liên quan và tổng cộng của visual.

### 5.3. Phương án B — giữ quan hệ một chiều và truyền bộ lọc bằng DAX

Nếu muốn giữ mô hình một chiều để kiểm soát luồng lọc, có thể để:

- DimSegment → BridgeCustomerSegment: Single.
- DimCustomer → BridgeCustomerSegment: Single.
- DimCustomer → FactSales: Single.

Khi đó filter Segment không tự đi ngược từ bridge sang DimCustomer. Measure có thể lấy tập khách hàng đang nằm trong bridge theo ngữ cảnh phân khúc, rồi dùng **TREATAS** truyền tập khóa đó vào DimCustomer.

~~~dax
Sales Revenue =
SUM ( FactSales[NetSalesVND] )

Sales Revenue by Segment =
VAR SegmentCustomers =
    VALUES ( BridgeCustomerSegment[CustomerKey] )
RETURN
    CALCULATE (
        [Sales Revenue],
        TREATAS (
            SegmentCustomers,
            DimCustomer[CustomerKey]
        )
    )
~~~

Measure Sales Revenue by Segment lấy các CustomerKey được lọc bởi DimSegment thông qua bridge, rồi áp tập khóa đó lên DimCustomer. Quan hệ một–nhiều từ DimCustomer tới FactSales tiếp tục truyền bộ lọc tới doanh số.

Ưu điểm của phương án này là luồng lọc được thể hiện ngay trong measure, không cần bật Both cho quan hệ bridge–customer. Đổi lại, người thiết kế phải dùng measure đúng cho visual phân tích theo Segment; một measure tổng doanh thu thông thường không tự nhận bộ lọc Segment trong mô hình một chiều này.

### 5.4. Chọn phương án nào?

| Tiêu chí | Both có kiểm soát | Single + TREATAS |
|---|---|---|
| Thiết lập | Dễ thấy luồng lọc trong Model view | Cần viết measure |
| Tác động bộ lọc | Có thể ảnh hưởng các visual qua nhiều đường quan hệ | Chỉ áp dụng trong measure dùng TREATAS |
| Rủi ro | Đường lọc mơ hồ khi mô hình phức tạp | Người dùng có thể chọn nhầm measure không truyền filter |
| Phù hợp | Mô hình nhỏ, đường lọc đơn giản, đã kiểm thử | Mô hình lớn cần kiểm soát hướng lọc rõ ràng |

Không có một lựa chọn duy nhất cho mọi mô hình. Cần ưu tiên mô hình dễ giải thích, không có đường lọc mơ hồ và cho kết quả đã đối soát.

## 6. Đếm khách hàng và doanh thu theo phân khúc

Một khách hàng có thể thuộc nhiều phân khúc. Vì vậy, số khách hàng theo từng phân khúc là số khách hàng duy nhất trong nhóm đó; tổng số giữa các nhóm có thể lớn hơn số khách hàng duy nhất toàn bộ.

### 6.1. Measure đếm khách hàng theo phân khúc

Với phương án Both có kiểm soát:

~~~dax
Customers in Segment =
DISTINCTCOUNT ( DimCustomer[CustomerKey] )
~~~

Với mô hình Single + TREATAS, có thể dùng:

~~~dax
Customers by Segment =
VAR SegmentCustomers =
    VALUES ( BridgeCustomerSegment[CustomerKey] )
RETURN
    CALCULATE (
        DISTINCTCOUNT ( DimCustomer[CustomerKey] ),
        TREATAS (
            SegmentCustomers,
            DimCustomer[CustomerKey]
        )
    )
~~~

### 6.2. Measure doanh thu toàn phần theo phân khúc

Với Both có kiểm soát, measure:

~~~dax
Sales Revenue =
SUM ( FactSales[NetSalesVND] )
~~~

Với Single + TREATAS, dùng measure Sales Revenue by Segment ở mục 5.3.

Measure này gắn toàn bộ doanh thu của khách hàng vào mỗi phân khúc mà khách hàng thuộc về. Đây là **doanh thu được liên kết với phân khúc**, không phải doanh thu đã phân bổ. Nếu một khách hàng thuộc hai phân khúc, doanh thu của khách hàng xuất hiện trong cả hai nhóm.

## 7. Vì sao tổng theo phân khúc có thể lớn hơn tổng toàn bộ?

Dùng bộ dữ liệu mẫu:

| CustomerKey | Phân khúc | Trọng số phân bổ |
|---|---|---:|
| C001 | SME | 60% |
| C001 | Online | 40% |
| C002 | SME | 100% |
| C003 | Online | 50% |
| C003 | Loyalty | 50% |

### 7.1. Doanh thu toàn phần gắn vào mỗi phân khúc

Doanh thu của khách hàng:

| CustomerKey | Doanh thu |
|---|---:|
| C001 | 1.500.000 |
| C002 | 800.000 |
| C003 | 700.000 |
| **Tổng duy nhất** | **3.000.000** |

Doanh thu theo phân khúc khi mỗi nhóm nhận toàn bộ doanh thu khách hàng:

| Phân khúc | Khách hàng | Doanh thu liên kết |
|---|---|---:|
| SME | C001, C002 | 2.300.000 |
| Online | C001, C003 | 2.200.000 |
| Loyalty | C003 | 700.000 |
| **Tổng các nhóm** | | **5.200.000** |

Tổng 5.200.000 VND lớn hơn tổng FactSales 3.000.000 VND vì C001 được tính toàn bộ doanh thu ở cả SME và Online; C003 cũng được tính toàn bộ ở Online và Loyalty.

Điều này không nhất thiết là lỗi. Nếu câu hỏi là **“Doanh thu của các khách hàng có liên quan tới từng phân khúc là bao nhiêu?”**, chỉ số liên kết toàn phần có ý nghĩa. Nhưng không được cộng các hàng phân khúc để tuyên bố tổng doanh thu công ty.

### 7.2. Đếm khách hàng cũng không cộng ngang

| Phân khúc | Số khách hàng duy nhất |
|---|---:|
| SME | 2 |
| Online | 2 |
| Loyalty | 1 |
| **Tổng các nhóm** | **5** |

Trong khi số khách hàng duy nhất toàn bộ chỉ là 3. C001 và C003 xuất hiện ở nhiều phân khúc. Vì vậy, tổng số khách hàng theo nhóm là số lượt thành viên phân khúc, không phải số khách hàng duy nhất toàn công ty.

### 7.3. Ghi nhãn visual để tránh diễn giải sai

Nên dùng tên rõ nghĩa:

- **Doanh thu khách hàng liên kết với phân khúc** nếu tính toàn phần.
- **Số khách hàng duy nhất trong phân khúc** nếu dùng DISTINCTCOUNT theo từng nhóm.
- **Doanh thu phân bổ theo trọng số** nếu đã áp dụng tỷ trọng.

Tránh dùng nhãn “Tổng doanh thu theo phân khúc” nếu người đọc có thể hiểu rằng cộng các nhóm sẽ bằng tổng doanh thu công ty.

## 8. Phân bổ doanh thu bằng trọng số

Nếu mục tiêu là phân tích mà tổng doanh thu giữa các phân khúc phải cộng lại đúng bằng doanh thu toàn công ty, cần có **quy tắc phân bổ**. Bảng cầu nối có thể lưu AllocationWeight cho từng cặp CustomerKey–SegmentKey.

### 8.1. Điều kiện của trọng số

Với mỗi khách hàng, tổng trọng số của tất cả phân khúc phải bằng 1:

| CustomerKey | Tổng trọng số |
|---|---:|
| C001 | 60% + 40% = 100% |
| C002 | 100% |
| C003 | 50% + 50% = 100% |

Nếu tổng trọng số là 0, thiếu hoặc lớn hơn 1, cần có quy tắc xử lý trước khi công bố doanh thu phân bổ.

### 8.2. Bảng cầu nối có trọng số

| CustomerKey | SegmentKey | AllocationWeight |
|---|---|---:|
| C001 | S01 | 0,60 |
| C001 | S02 | 0,40 |
| C002 | S01 | 1,00 |
| C003 | S02 | 0,50 |
| C003 | S03 | 0,50 |

Trọng số là tỷ lệ từ 0 đến 1. Cần xác định rõ cách phân bổ: theo doanh thu, số lượng, tỷ lệ quản lý, hoặc một chính sách được phê duyệt. Không tự chia đều nếu nghiệp vụ không quy định như vậy.

Với bài toán phân bổ, thêm cột AllocationWeight vào bảng nguồn và dùng phiên bản query có kiểm tra trọng số dưới đây làm **BridgeCustomerSegment**. Query hai cột ở mục 4.2 là phiên bản cơ bản khi chỉ cần membership, không cần phân bổ.

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){
        [Name="tblCustomerSegment"]
    }[Content],

    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"CustomerKey", type text},
            {"SegmentKey", type text},
            {"AllocationWeight", type number}
        },
        "vi-VN"
    ),

    Normalized = Table.TransformColumns(
        Typed,
        {
            {
                "CustomerKey",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            },
            {
                "SegmentKey",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    ),

    InvalidRows = Table.SelectRows(
        Normalized,
        each
            [CustomerKey] = null or [CustomerKey] = ""
            or [SegmentKey] = null or [SegmentKey] = ""
            or [AllocationWeight] = null
            or [AllocationWeight] < 0
            or [AllocationWeight] > 1
    ),

    PairCounts = Table.Group(
        Normalized,
        {"CustomerKey", "SegmentKey"},
        {{"PairCount", each Table.RowCount(_), Int64.Type}}
    ),

    DuplicatePairs = Table.SelectRows(
        PairCounts,
        each [PairCount] > 1
    ),

    CheckedBridge =
        if Table.RowCount(InvalidRows) > 0 then
            error Error.Record(
                "Bridge.InvalidMembership",
                "Bảng cầu nối có khóa hoặc trọng số không hợp lệ.",
                [InvalidRowCount = Table.RowCount(InvalidRows)]
            )
        else if Table.RowCount(DuplicatePairs) > 0 then
            error Error.Record(
                "Bridge.DuplicatePair",
                "Một cặp CustomerKey-SegmentKey xuất hiện nhiều lần.",
                [DuplicatePairCount = Table.RowCount(DuplicatePairs)]
            )
        else
            Normalized
in
    CheckedBridge
~~~

Nếu nguồn dùng dấu phẩy thập phân theo vi-VN, kiểu number được chuyển theo culture này. Với nguồn đã có kiểu số chuẩn, có thể bỏ đối số culture sau khi xác nhận kiểu dữ liệu đầu vào.

### 8.3. Measure doanh thu phân bổ

Measure sau phù hợp với mô hình quan hệ một chiều đã nêu ở mục 5.3:

~~~dax
Allocated Sales by Segment =
SUMX (
    VALUES ( DimCustomer[CustomerKey] ),
    VAR CustomerWeight =
        CALCULATE (
            SUM ( BridgeCustomerSegment[AllocationWeight] )
        )
    VAR CustomerSales =
        CALCULATE ( [Sales Revenue] )
    RETURN
        CustomerWeight * CustomerSales
)
~~~

Trong ngữ cảnh của một phân khúc:

1. DimSegment lọc BridgeCustomerSegment.
2. Với mỗi CustomerKey trong DimCustomer, CALCULATE chuyển ngữ cảnh dòng thành bộ lọc khách hàng.
3. SUM lấy trọng số của các cặp khách hàng–phân khúc đang nằm trong ngữ cảnh hiện tại. Ở một hàng phân khúc, đó là trọng số của phân khúc đó; ở Grand Total, tổng trọng số của khách hàng phải bằng 1.
4. CustomerSales lấy doanh thu của khách hàng qua quan hệ DimCustomer → FactSales.
5. SUMX cộng doanh thu nhân trọng số của từng khách hàng.

Measure này giả định mỗi cặp CustomerKey–SegmentKey chỉ có một dòng và một AllocationWeight. Dùng SUM giúp Grand Total cộng đủ trọng số của mọi phân khúc; dùng MAX sẽ chỉ lấy trọng số lớn nhất của từng khách hàng và làm Grand Total bị thiếu. Nếu có nhiều dòng hiệu lực theo thời gian, phải lọc đúng khoảng hiệu lực trước khi tính trọng số.

### 8.4. Kết quả phân bổ

| Phân khúc | Cách tính | Doanh thu phân bổ |
|---|---|---:|
| SME | 1.500.000 × 60% + 800.000 × 100% | 1.700.000 |
| Online | 1.500.000 × 40% + 700.000 × 50% | 950.000 |
| Loyalty | 700.000 × 50% | 350.000 |
| **Tổng** | | **3.000.000** |

Tổng phân bổ bằng tổng doanh thu FactSales vì trọng số của mỗi khách hàng cộng đúng 100%.

### 8.5. Kiểm tra tổng trọng số

Có thể tạo query kiểm tra trong Power Query:

~~~powerquery
let
    Source = Table.TransformColumnTypes(
        BridgeCustomerSegment,
        {{"AllocationWeight", type number}}
    ),

    WeightByCustomer = Table.Group(
        Source,
        {"CustomerKey"},
        {
            {
                "WeightTotal",
                each List.Sum([AllocationWeight]),
                type number
            },
            {
                "MissingWeightCount",
                each List.Count(
                    List.Select(
                        [AllocationWeight],
                        each _ = null
                    )
                ),
                Int64.Type
            },
            {
                "SegmentCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    ),

    InvalidWeights = Table.SelectRows(
        WeightByCustomer,
        each
            if [MissingWeightCount] > 0 then
                true
            else if [WeightTotal] = null then
                true
            else
                Number.Abs([WeightTotal] - 1) > 0.000001
    )
in
    InvalidWeights
~~~

Đặt tên query **qInvalidAllocationWeights**. Kết quả cần rỗng nếu chính sách yêu cầu mỗi khách hàng được phân bổ toàn bộ doanh thu vào các phân khúc. Nếu có khách hàng không thuộc phân khúc nào, cần quy định nhóm “Unassigned” hoặc cách xử lý riêng; không tự giả định tổng trọng số bằng 1.

## 9. Quan hệ nhiều–nhiều theo thời gian

Một khách hàng có thể đổi phân khúc theo thời gian. Ví dụ khách hàng C001 thuộc SME trong quý I, nhưng chuyển sang Enterprise trong quý II. Nếu bridge chỉ lưu CustomerKey và SegmentKey, mô hình không thể phân biệt các giai đoạn.

Khi membership có hiệu lực theo thời gian, cần mở rộng độ hạt:

| CustomerKey | SegmentKey | ValidFrom | ValidTo | AllocationWeight |
|---|---|---|---|---:|
| C001 | S01 | 01/01/2026 | 31/03/2026 | 1,00 |
| C001 | S04 | 01/04/2026 | null | 1,00 |

Mỗi dòng là một khoảng hiệu lực của quan hệ. Khi tính doanh thu theo ngày giao dịch, cần xác định membership có hiệu lực tại ngày đó. Không nối FactSales chỉ theo CustomerKey vào bridge lịch sử rồi cộng doanh thu, vì một giao dịch có thể khớp nhiều giai đoạn của cùng khách hàng.

Các cách xử lý phổ biến:

- Tạo khóa membership theo phiên bản khách hàng hoặc surrogate key theo thời gian.
- Xác định SegmentKey tại thời điểm giao dịch trong ETL/Power Query rồi lưu vào fact nếu nghiệp vụ yêu cầu mỗi giao dịch thuộc một phân khúc duy nhất.
- Dùng DAX với khoảng ValidFrom/ValidTo khi cần phân tích động, nhưng phải kiểm tra hiệu năng và trường hợp khoảng thời gian chồng lấp.

Nếu hai khoảng hiệu lực của cùng một quan hệ chồng lấp ngoài chủ đích, cần xử lý dữ liệu trước khi đưa vào mô hình.

## 10. Kiểm tra mô hình trong Power BI

Sau khi tạo quan hệ và measure, kiểm tra bằng một trang báo cáo thử nghiệm trước khi triển khai dashboard chính.

### 10.1. Visual kiểm tra

Tạo Matrix với:

- Rows: DimSegment[SegmentName].
- Values: Customers by Segment hoặc Customers in Segment.
- Values: Sales Revenue by Segment.
- Values: Allocated Sales by Segment.

Kết quả mẫu:

| Segment | Khách hàng duy nhất | Doanh thu liên kết | Doanh thu phân bổ |
|---|---:|---:|---:|
| SME | 2 | 2.300.000 | 1.700.000 |
| Online | 2 | 2.200.000 | 950.000 |
| Loyalty | 1 | 700.000 | 350.000 |
| **Tổng theo measure** | **3** | **3.000.000** | **3.000.000** |

Lưu ý: Grand Total của DISTINCTCOUNT là số khách hàng duy nhất toàn bộ, bằng 3; không phải tổng số khách hàng từng dòng phân khúc (2 + 2 + 1 = 5). Grand Total của measure doanh thu liên kết cũng tính theo ngữ cảnh toàn bộ, bằng 3.000.000 VND; không nhất thiết bằng tổng số học các hàng phân khúc 5.200.000 VND. Đây là hành vi bình thường của measure không cộng tính.

### 10.2. Kiểm tra slicer

Thử lần lượt:

1. Chọn SME: chỉ C001 và C002 được tính.
2. Chọn Online: chỉ C001 và C003 được tính.
3. Chọn Loyalty: chỉ C003 được tính.
4. Bỏ chọn tất cả: tổng khách hàng và doanh thu toàn bộ trở về giá trị tổng.
5. Chọn thêm bộ lọc ngày hoặc chi nhánh: bộ lọc vẫn truyền đúng tới FactSales.

Với mô hình Single + TREATAS, dùng measure có TREATAS trong visual theo Segment. Measure Sales Revenue thông thường không tự nhận filter Segment nếu không có đường lọc ngược qua bridge.

### 10.3. Kiểm tra cardinality và tính duy nhất

Trước khi công bố:

- DimCustomer[CustomerKey] phải duy nhất và không null.
- DimSegment[SegmentKey] phải duy nhất và không null.
- BridgeCustomerSegment không có cặp khóa trùng.
- FactSales[CustomerKey] có thể lặp nhưng phải khớp dimension hoặc được xử lý thành Unknown member theo quy tắc.
- AllocationWeight phải nằm trong khoảng cho phép; tổng theo khách hàng phải đạt chuẩn nghiệp vụ.

### 10.4. Kiểm tra tổng cộng

Đối chiếu:

- Tổng doanh thu FactSales = 3.000.000 VND.
- Tổng doanh thu phân bổ theo các phân khúc = 3.000.000 VND.
- Tổng doanh thu liên kết từng phân khúc = 5.200.000 VND khi cộng các hàng; không dùng tổng hàng này làm doanh thu toàn công ty.
- Số khách hàng duy nhất toàn bộ = 3.
- Tổng lượt thành viên phân khúc = 5.

Nếu các con số khác với kỳ vọng, kiểm tra hướng lọc, khóa cầu nối, cặp khóa trùng, measure đang dùng và trọng số phân bổ.

## 11. Lỗi thường gặp khi dùng bảng cầu nối

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nhân bản DimCustomer để ghi mỗi phân khúc | CustomerKey không còn duy nhất; doanh số có thể bị nhân. | Giữ DimCustomer một dòng mỗi khách hàng và tạo bridge. |
| Nối FactSales trực tiếp với bridge | Một giao dịch khớp nhiều dòng bridge, làm tăng số dòng khi Expand hoặc tính tổng sai. | Nối fact qua DimCustomer; dùng bridge để truyền membership filter. |
| Bật Both trên mọi quan hệ | Có thể tạo đường lọc mơ hồ và kết quả khó giải thích. | Chỉ bật hai chiều ở quan hệ cần thiết hoặc dùng TREATAS. |
| Dùng measure doanh thu thường với mô hình Single | Bộ lọc Segment không tới FactSales. | Dùng measure TREATAS hoặc thiết kế luồng lọc phù hợp. |
| Cộng doanh thu liên kết giữa các nhóm | Tổng lớn hơn doanh thu thực vì khách hàng thuộc nhiều nhóm. | Ghi nhãn rõ và dùng measure phân bổ nếu cần tổng cộng tính. |
| Đếm dòng bridge thay cho khách hàng | Đếm số membership, không phải số khách hàng duy nhất. | Dùng DISTINCTCOUNT CustomerKey. |
| Có cặp khóa bridge trùng | Membership bị nhân, trọng số có thể bị cộng nhiều lần. | Kiểm tra khóa ghép CustomerKey–SegmentKey. |
| Không xử lý khóa mồ côi | Bộ lọc không khớp hoặc thành viên biến mất khỏi visual. | Kiểm tra Left Anti với dimension. |
| Trọng số không cộng bằng 1 | Tổng doanh thu phân bổ thiếu hoặc thừa. | Tạo query kiểm tra tổng trọng số theo khách hàng. |
| Bỏ qua thời gian hiệu lực | Một giao dịch có thể khớp nhiều membership lịch sử. | Lưu ValidFrom/ValidTo và xác định membership tại ngày giao dịch. |
| Dùng cùng một measure cho doanh thu liên kết và doanh thu phân bổ | Người đọc hiểu sai ý nghĩa chỉ số. | Tạo hai measure riêng và đặt tên rõ ràng. |

## 12. Bài thực hành có đáp án

Một công ty có ba khách hàng và ba phân khúc. Một khách hàng có thể thuộc nhiều phân khúc. FactSales có bốn dòng giao dịch:

| SalesLineKey | CustomerKey | NetSalesVND |
|---|---|---:|
| L001 | C001 | 1.000.000 |
| L002 | C001 | 500.000 |
| L003 | C002 | 800.000 |
| L004 | C003 | 700.000 |

Bảng cầu nối:

| CustomerKey | SegmentKey | AllocationWeight |
|---|---|---:|
| C001 | S01 (SME) | 0,60 |
| C001 | S02 (Online) | 0,40 |
| C002 | S01 (SME) | 1,00 |
| C003 | S02 (Online) | 0,50 |
| C003 | S03 (Loyalty) | 0,50 |

Tổng doanh thu FactSales là 3.000.000 VND. Giả định trọng số là chính sách phân bổ đã được phê duyệt và mỗi khách hàng có tổng trọng số bằng 1.

### Yêu cầu

1. Xác định độ hạt của DimCustomer, DimSegment, BridgeCustomerSegment và FactSales.
2. Nêu khóa ghép của bảng cầu nối.
3. Giải thích đường lọc từ Segment tới FactSales khi dùng quan hệ hai chiều có kiểm soát.
4. Với mô hình một chiều, nêu cách dùng TREATAS để truyền danh sách khách hàng.
5. Tính doanh thu liên kết toàn phần của SME, Online và Loyalty.
6. Giải thích vì sao tổng doanh thu liên kết giữa ba phân khúc lớn hơn doanh thu FactSales.
7. Tính doanh thu phân bổ cho từng phân khúc theo trọng số.
8. Nêu các điều kiện cần kiểm tra trước khi dùng bridge trong mô hình thật.

### Đáp án tự đối chiếu

**1. Độ hạt:**

- DimCustomer: một dòng mỗi khách hàng.
- DimSegment: một dòng mỗi phân khúc.
- BridgeCustomerSegment: một dòng mỗi cặp khách hàng–phân khúc.
- FactSales: một dòng mỗi dòng giao dịch bán hàng.

**2. Khóa ghép:** CustomerKey + SegmentKey.

**3. Đường lọc Both có kiểm soát:** DimSegment lọc BridgeCustomerSegment; quan hệ hai chiều giữa BridgeCustomerSegment và DimCustomer cho phép tập khách hàng được lọc ngược; DimCustomer lọc FactSales.

**4. TREATAS:** Lấy VALUES(BridgeCustomerSegment[CustomerKey]) trong ngữ cảnh Segment và truyền tập đó tới DimCustomer[CustomerKey] bằng CALCULATE/TREATAS.

**5. Doanh thu liên kết:**

- SME = C001 1.500.000 + C002 800.000 = **2.300.000 VND**.
- Online = C001 1.500.000 + C003 700.000 = **2.200.000 VND**.
- Loyalty = C003 700.000 = **700.000 VND**.

**6. Tổng liên kết:** 2.300.000 + 2.200.000 + 700.000 = 5.200.000 VND. C001 xuất hiện ở SME và Online; C003 xuất hiện ở Online và Loyalty nên doanh thu của họ được tính đầy đủ ở nhiều nhóm.

**7. Doanh thu phân bổ:**

- SME = 1.500.000 × 0,60 + 800.000 × 1,00 = **1.700.000 VND**.
- Online = 1.500.000 × 0,40 + 700.000 × 0,50 = **950.000 VND**.
- Loyalty = 700.000 × 0,50 = **350.000 VND**.
- Tổng phân bổ = **3.000.000 VND**, bằng tổng FactSales.

**8. Kiểm tra:** Khóa dimension duy nhất; cặp khóa bridge duy nhất; khóa mồ côi; hướng lọc; measure phù hợp; trọng số theo khách hàng; membership theo thời gian; số dòng và tổng doanh thu trước/sau.

## 13. Checklist trước khi công bố mô hình nhiều–nhiều

- [ ] Đã xác định rõ quan hệ nào là nhiều–nhiều và vì sao.
- [ ] Độ hạt của từng dimension, bridge và fact được mô tả.
- [ ] DimCustomer và DimSegment có khóa duy nhất, không null.
- [ ] Bridge có khóa ghép đúng và không có cặp trùng ngoài chủ đích.
- [ ] Khóa mồ côi được phát hiện và xử lý.
- [ ] FactSales nối với dimension ở đúng độ hạt.
- [ ] Không nối trực tiếp hai bảng chi tiết làm nhân dòng.
- [ ] Hướng lọc được thiết kế có chủ đích và không có đường mơ hồ.
- [ ] Nếu dùng Both, chỉ bật ở quan hệ cần thiết và đã kiểm tra các đường lọc.
- [ ] Nếu dùng TREATAS, visual dùng measure truyền filter đúng.
- [ ] Measure doanh thu liên kết được phân biệt với doanh thu phân bổ.
- [ ] DISTINCTCOUNT được dùng khi cần số khách hàng duy nhất.
- [ ] Trọng số phân bổ có chính sách được duyệt và tổng theo khách hàng hợp lệ.
- [ ] Membership thay đổi theo thời gian được mô hình hóa theo khoảng hiệu lực hoặc phiên bản.
- [ ] Grand Total được diễn giải đúng với measure không cộng tính.
- [ ] Tổng doanh thu phân bổ được đối soát với FactSales.

**Kết luận:** Bảng cầu nối giúp mô hình Power BI biểu diễn quan hệ nhiều–nhiều mà vẫn giữ dimension và fact ở đúng độ hạt. Cần thiết kế khóa ghép, kiểm soát hướng lọc và chọn measure phù hợp. Khi khách hàng thuộc nhiều phân khúc, doanh thu liên kết có thể xuất hiện đầy đủ trong nhiều nhóm và không cộng ngang được; nếu cần tổng phân bổ bằng doanh thu công ty, phải có trọng số được phê duyệt và kiểm tra tổng trọng số theo từng khách hàng.
