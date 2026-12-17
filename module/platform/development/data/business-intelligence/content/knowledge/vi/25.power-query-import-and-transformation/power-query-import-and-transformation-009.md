# Gom nhóm theo đơn hàng trước khi nối với số tiền đã thu

Một đơn hàng có thể có nhiều dòng sản phẩm và nhiều lần thanh toán. Nếu nối trực tiếp bảng dòng hàng với bảng giao dịch thanh toán theo OrderID, mỗi dòng hàng có thể ghép với tất cả lần thanh toán của đơn đó. Kết quả là số dòng tăng lên và cả doanh thu lẫn số tiền đã thu có thể bị nhân nhiều lần. Báo cáo vẫn chạy, không nhất thiết báo lỗi, nhưng tổng tiền không còn phản ánh giao dịch thật.

Trong chương **Nhập và biến đổi với Power Query** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn đưa hai bảng về cùng độ hạt **một dòng cho mỗi đơn hàng** trước khi Merge. Người học sẽ phân biệt bảng dòng hàng với bảng giao dịch thanh toán, lọc đúng trạng thái thanh toán, dùng Group By để tổng hợp, nối hai bảng tổng hợp và đối soát số tiền còn phải thu.

> **Nguyên tắc:** Trước khi Merge, hãy xác định độ hạt của mỗi bảng. Nếu bảng bên trái có nhiều dòng cho một OrderID và bảng bên phải cũng có nhiều dòng cho OrderID đó, phép nối tạo quan hệ nhiều-nhiều ở mức dữ liệu và có thể nhân số tiền. Muốn báo cáo ở cấp đơn hàng, hãy tổng hợp mỗi phía thành tối đa một dòng cho mỗi khóa đơn hàng rồi mới nối.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích độ hạt của bảng dòng hàng và bảng giao dịch thanh toán.
2. Nhận diện hiện tượng fan-out khi nối hai bảng cùng có nhiều dòng cho một OrderID.
3. Tính tác động của phép nối sai lên số dòng, doanh thu và số tiền đã thu.
4. Lọc đúng giao dịch thanh toán được ghi nhận trước khi tổng hợp.
5. Dùng **Group By / Table.Group** để đưa cả hai bảng về độ hạt đơn hàng.
6. Dùng **Merge / Table.NestedJoin** và Expand để nối hai bảng đã tổng hợp.
7. Giữ lại đơn chưa có thanh toán, phân biệt null với 0 và tính số tiền còn phải thu.
8. Kiểm tra khóa, trạng thái, tiền tệ, tổng tiền và số dòng sau mỗi bước.
9. Biết khi nào cần phân bổ tiền thanh toán xuống dòng hàng theo một quy tắc nghiệp vụ riêng.

## 2. Xác định độ hạt trước khi nối

**Độ hạt (grain)** mô tả một dòng trong bảng đại diện cho đối tượng hoặc sự kiện nào. Hai bảng cùng chứa OrderID không có nghĩa chúng có cùng độ hạt.

### 2.1. Bảng dòng hàng

Một bảng **OrderLines** thường có một dòng cho mỗi mặt hàng trong đơn:

| LineID | OrderID | ProductID | Quantity | NetSalesVND |
|---|---|---|---:|---:|
| L001 | O1001 | P01 | 2 | 200.000 |
| L002 | O1001 | P02 | 1 | 150.000 |

Đơn O1001 có hai dòng hàng. Tổng tiền hàng của đơn là 200.000 + 150.000 = **350.000 VND**.

### 2.2. Bảng giao dịch thanh toán

Một bảng **PaymentTransactions** thường có một dòng cho mỗi lần thu tiền, hoàn tiền hoặc sự kiện thanh toán:

| PaymentID | OrderID | AmountVND | PaymentStatus |
|---|---|---:|---|
| PAY001 | O1001 | 200.000 | CAPTURED |
| PAY002 | O1001 | 150.000 | CAPTURED |

Đơn O1001 có hai giao dịch thu tiền, tổng đã thu là 200.000 + 150.000 = **350.000 VND**.

### 2.3. Hai bảng có độ hạt khác nhau

| Bảng | Một dòng đại diện cho | Số dòng ví dụ của O1001 |
|---|---|---:|
| **OrderLines** | Một dòng sản phẩm trong đơn | 2 |
| **PaymentTransactions** | Một giao dịch thanh toán | 2 |
| **OrderSummary** | Một đơn hàng đã tổng hợp | 1 |
| **PaymentSummary** | Tổng tiền thu của một đơn hàng | 1 |

Nếu nối OrderLines trực tiếp với PaymentTransactions, mỗi dòng hàng của O1001 sẽ ghép với cả hai giao dịch thanh toán. Số kết quả là **2 × 2 = 4 dòng**. Tổng tiền hàng và tổng tiền thu đều bị lặp.

**Độ hạt đích của bài học là một dòng cho mỗi OrderID.** Vì vậy, cả OrderLines và PaymentTransactions cần được gom nhóm theo OrderID trước khi nối.

## 3. Bộ dữ liệu thực hành

Tạo hai Excel Table trong workbook:

- **tblOrderLines**: dữ liệu dòng hàng.
- **tblPaymentTransactions**: dữ liệu giao dịch thanh toán.

Tất cả số tiền dùng đơn vị **VND**, các đơn thuộc cùng một hệ thống bán hàng và không có chuyển đổi ngoại tệ. Đây là dữ liệu giả định để học.

### 3.1. Bảng tblOrderLines

| LineID | OrderID | ProductID | Quantity | NetSalesVND |
|---|---|---|---:|---:|
| L001 | O1001 | P01 | 2 | 200.000 |
| L002 | O1001 | P02 | 1 | 150.000 |
| L003 | O1002 | P03 | 1 | 200.000 |
| L004 | O1002 | P04 | 2 | 100.000 |
| L005 | O1003 | P01 | 1 | 400.000 |
| L006 | O1004 | P02 | 3 | 300.000 |
| L007 | O1004 | P03 | 1 | 200.000 |
| L008 | O1005 | P04 | 1 | 100.000 |
| **Tổng** | **5 đơn** | | **12** | **1.650.000** |

Mỗi đơn có số dòng và tổng tiền:

| OrderID | LineCount | OrderSalesVND |
|---|---:|---:|
| O1001 | 2 | 350.000 |
| O1002 | 2 | 300.000 |
| O1003 | 1 | 400.000 |
| O1004 | 2 | 500.000 |
| O1005 | 1 | 100.000 |
| **Tổng** | **8** | **1.650.000** |

### 3.2. Bảng tblPaymentTransactions

| PaymentID | OrderID | AmountVND | PaymentStatus |
|---|---|---:|---|
| PAY001 | O1001 | 200.000 | CAPTURED |
| PAY002 | O1001 | 150.000 | CAPTURED |
| PAY003 | O1002 | 180.000 | CAPTURED |
| PAY004 | O1002 | 120.000 | CAPTURED |
| PAY005 | O1002 | 50.000 | FAILED |
| PAY006 | O1003 | 400.000 | CAPTURED |
| PAY007 | O1004 | 300.000 | CAPTURED |
| PAY008 | O1004 | 200.000 | CAPTURED |

PAY005 là lần thanh toán thất bại nên **không được tính vào số tiền đã thu**. Sau khi chỉ giữ trạng thái CAPTURED, có 7 giao dịch:

| OrderID | CapturedPaymentCount | CapturedAmountVND |
|---|---:|---:|
| O1001 | 2 | 350.000 |
| O1002 | 2 | 300.000 |
| O1003 | 1 | 400.000 |
| O1004 | 2 | 500.000 |
| **Tổng** | **7** | **1.550.000** |

O1005 chưa có giao dịch CAPTURED. Đơn này vẫn cần xuất hiện trong báo cáo công nợ, với số tiền đã thu bằng 0 cho mục đích tính số dư và trạng thái riêng là **NO_CAPTURE**.

### 3.3. Phạm vi nghiệp vụ của ví dụ

Trong bài thực hành:

- CAPTURED là giao dịch tiền đã thu thành công.
- FAILED không phải tiền đã thu.
- Không có giao dịch hoàn tiền trong bộ dữ liệu.
- NetSalesVND là tổng tiền hàng ròng của từng dòng, đã theo định nghĩa KPI giả định.
- Không cộng các loại tiền khác nhau.

Trong hệ thống thật, cần xác nhận trạng thái thanh toán có thể tính là đã thu, thời điểm ghi nhận, giao dịch hoàn/chargeback và quy tắc tiền tệ trước khi tổng hợp.

## 4. Vì sao nối trực tiếp làm nhân số tiền?

### 4.1. Phép nối nhiều dòng với nhiều dòng

Với mỗi OrderID, số dòng sau khi Expand một phép Left Outer Join thường phụ thuộc số bản ghi khớp ở hai phía:

- Nếu có **m** dòng hàng và **n** giao dịch thanh toán khớp, số dòng kết quả cho đơn đó là **m × n** khi cả hai phía đều có ít nhất một bản ghi.
- Nếu phía thanh toán không có bản ghi, Left Outer Join vẫn giữ mỗi dòng hàng một lần và các cột thanh toán là null.

### 4.2. Kết quả nối sai trên bộ dữ liệu

Sau khi lọc PaymentStatus = CAPTURED, nối trực tiếp OrderLines với PaymentTransactions theo OrderID rồi Expand:

| OrderID | Dòng hàng | Giao dịch thu | Số dòng sau nối | Tiền hàng bị lặp | Tiền thu bị lặp |
|---|---:|---:|---:|---:|---:|
| O1001 | 2 | 2 | 4 | 700.000 | 700.000 |
| O1002 | 2 | 2 | 4 | 600.000 | 600.000 |
| O1003 | 1 | 1 | 1 | 400.000 | 400.000 |
| O1004 | 2 | 2 | 4 | 1.000.000 | 1.000.000 |
| O1005 | 1 | 0 | 1 (Left Outer) | 100.000 | null |
| **Tổng** | **8** | **7** | **14** | **2.800.000** | **2.700.000** |

Tổng tiền hàng đúng của nguồn là **1.650.000 VND**, nhưng sau nối sai thành **2.800.000 VND**. Tổng giao dịch CAPTURED đúng là **1.550.000 VND**, nhưng sau nối sai thành **2.700.000 VND**.

Đơn O1001 có hai dòng hàng và hai lần thu tiền. Mỗi dòng hàng bị lặp hai lần; mỗi giao dịch thanh toán cũng xuất hiện trên cả hai dòng hàng. O1002 và O1004 gặp tình trạng tương tự.

### 4.3. Công thức giải thích fan-out

Với O1001:

~~~text
Số dòng sau nối = 2 dòng hàng × 2 giao dịch thu = 4
Tổng tiền hàng sau nối = 350.000 × 2 = 700.000
Tổng tiền thu sau nối = 350.000 × 2 = 700.000
~~~

Với O1004:

~~~text
Số dòng sau nối = 2 × 2 = 4
Tổng tiền hàng sau nối = 500.000 × 2 = 1.000.000
Tổng tiền thu sau nối = 500.000 × 2 = 1.000.000
~~~

Không có lỗi cú pháp nào trong phép Merge. Sai lệch xuất hiện vì **độ hạt của hai bảng không tương thích với phép tổng hợp mong muốn**.

### 4.4. M code minh họa phép nối sai

Giả sử query **CapturedPayments** đã lọc chỉ các giao dịch CAPTURED. Đoạn M sau nối trực tiếp bảng dòng hàng với bảng thanh toán:

~~~powerquery
let
    NaiveMerge = Table.NestedJoin(
        OrderLinesTyped,
        {"OrderID"},
        CapturedPayments,
        {"OrderID"},
        "Payments",
        JoinKind.LeftOuter
    ),
    NaiveExpanded = Table.ExpandTableColumn(
        NaiveMerge,
        "Payments",
        {"PaymentID", "AmountVND"},
        {"PaymentID", "CapturedAmountVND"}
    )
in
    NaiveExpanded
~~~

Kết quả có **14 dòng**. Nếu Group By hoặc Sum NetSalesVND/CapturedAmountVND sau bước Expand, các giá trị sẽ bị nhân như bảng ở mục 4.2. M code hợp lệ về cú pháp nhưng sai độ hạt cho mục tiêu báo cáo cấp đơn.

### 4.5. Vì sao Inner Join còn có thể làm mất đơn chưa thu tiền?

Nếu dùng Inner Join, O1005 không có giao dịch CAPTURED nên bị loại khỏi kết quả. Báo cáo sẽ mất đơn có doanh thu 100.000 VND và không thể hiện công nợ chưa thu. Khi mục tiêu là báo cáo tình trạng thu tiền cho mọi đơn, thường phải bắt đầu từ OrderSummary và dùng **Left Outer Join** sang PaymentSummary.

## 5. Chiến lược đúng: tổng hợp hai phía về cùng độ hạt

Quy trình:

1. Chuẩn hóa kiểu dữ liệu và khóa OrderID trong cả hai nguồn.
2. Từ OrderLines, Group By OrderID để tính tổng tiền hàng và số dòng.
3. Từ PaymentTransactions, lọc giao dịch được ghi nhận là đã thu.
4. Group By OrderID để tính tổng tiền đã thu và số giao dịch thu.
5. Xác nhận mỗi bảng tổng hợp chỉ có một dòng cho mỗi OrderID.
6. Left Outer Merge OrderSummary với PaymentSummary theo OrderID.
7. Expand các chỉ số đã tổng hợp.
8. Giữ trạng thái không có thanh toán; tạo giá trị 0 riêng khi cần tính số dư.
9. Tính số tiền còn phải thu và đối soát tổng.

### 5.1. Hai bảng đầu vào và hai bảng tổng hợp

~~~mermaid
flowchart TD
    A["OrderLines: nhiều dòng / OrderID"] --> B["Group By OrderID"]
    B --> C["OrderSummary: 1 dòng / OrderID"]
    D["PaymentTransactions: nhiều giao dịch / OrderID"] --> E["Filter CAPTURED"]
    E --> F["Group By OrderID"]
    F --> G["PaymentSummary: 1 dòng / OrderID"]
    C --> H["Left Outer Merge: OrderID"]
    G --> H
    H --> I["OrderCollection: 1 dòng / OrderID"]
~~~

### 5.2. Vì sao phải lọc trạng thái thanh toán trước khi Group By?

Nếu cộng cả PAY005 (FAILED) của O1002, tổng tiền thanh toán của đơn này sẽ là:

~~~text
180.000 + 120.000 + 50.000 = 350.000 VND
~~~

Trong khi số tiền đã thu thành công chỉ là **300.000 VND**. Vì vậy, phải xác định trạng thái được tính vào metric **CapturedAmountVND** trước khi Group By.

Không nên đặt tên chung là **PaymentAmount** nếu chỉ số thực tế chỉ cộng CAPTURED. Hãy đặt tên phản ánh đúng nghiệp vụ, ví dụ **CapturedAmountVND**, **RefundedAmountVND**, **NetCollectedVND**.

## 6. Thực hiện bằng giao diện Power Query

### 6.1. Nạp hai Excel Table

Trong Excel:

1. Chuyển dữ liệu dòng hàng thành Table, đặt tên **tblOrderLines**.
2. Chuyển dữ liệu thanh toán thành Table, đặt tên **tblPaymentTransactions**.
3. Chọn **Data → From Table/Range** để nạp từng bảng vào Power Query.
4. Đặt tên query lần lượt là **OrderLines** và **PaymentTransactions**.
5. Kiểm tra các cột khóa, số tiền và trạng thái có kiểu dữ liệu đúng.

### 6.2. Tạo OrderSummary

Chọn query OrderLines:

1. Chọn cột **OrderID**.
2. Chọn **Home → Group By**.
3. Chuyển sang **Advanced** để thêm nhiều phép tổng hợp.
4. Tạo **LineCount** với Operation = Count Rows.
5. Tạo **OrderSalesVND** với Operation = Sum trên NetSalesVND.
6. Đặt tên query **OrderSummary**.

Kết quả có 5 dòng, một dòng cho mỗi đơn hàng.

### 6.3. Tạo PaymentSummary

Chọn query PaymentTransactions:

1. Lọc **PaymentStatus = CAPTURED**.
2. Chọn **OrderID** và Group By.
3. Tạo **CapturedPaymentCount** bằng Count Rows.
4. Tạo **CapturedAmountVND** bằng Sum trên AmountVND.
5. Đặt tên query **PaymentSummary**.

Kết quả có 4 dòng vì O1005 chưa có thanh toán CAPTURED.

### 6.4. Merge hai bảng tổng hợp

1. Mở query OrderSummary.
2. Chọn **Home → Merge Queries**.
3. Chọn bảng thứ hai là PaymentSummary.
4. Chọn OrderID ở cả hai bảng.
5. Chọn Join Kind **Left Outer (all from first, matching from second)**.
6. Xác nhận số dòng OrderSummary vẫn là 5.
7. Expand cột PaymentSummary, chỉ chọn CapturedAmountVND và CapturedPaymentCount.

Sau Expand, query vẫn có 5 dòng vì mỗi OrderID ở PaymentSummary chỉ xuất hiện tối đa một lần.

### 6.5. Giữ đơn chưa có thanh toán

Ở O1005, hai trường từ PaymentSummary là null. Không nên xóa dòng này nếu báo cáo cần thể hiện công nợ.

Có thể tạo:

- **PaymentMatchStatus** = NO_CAPTURE khi CapturedPaymentCount là null.
- **CapturedAmountForBalanceVND** = 0 khi không có giao dịch để tính số dư.
- **OutstandingVND** = OrderSalesVND − CapturedAmountForBalanceVND.

Giữ cột CapturedAmountVND nguyên bản để phân biệt null do không có bản ghi thanh toán với số 0 thực sự. Cột ForBalance là giá trị quy đổi có chủ đích cho phép tính.

## 7. M code hoàn chỉnh: Group By trước, Merge sau

Ví dụ giả định:

- Hai Excel Table có tên **tblOrderLines** và **tblPaymentTransactions**.
- OrderID được chuẩn hóa thành text ở cả hai nguồn.
- OrderID không null/rỗng và đã được trim khoảng trắng; các dòng không có khóa được tách sang bảng ngoại lệ trước khi chạy query.
- PaymentID duy nhất cho mỗi giao dịch CAPTURED đã được kiểm tra theo quy tắc của nguồn.
- NetSalesVND và AmountVND là số tiền VND hợp lệ.
- PaymentStatus đã chuẩn hóa thành CAPTURED hoặc FAILED.
- Một OrderID thuộc cùng một phạm vi hệ thống bán hàng.

~~~powerquery
let
    OrderLinesSource = Excel.CurrentWorkbook(){
        [Name="tblOrderLines"]
    }[Content],
    OrderLinesTyped = Table.TransformColumnTypes(
        OrderLinesSource,
        {
            {"LineID", type text},
            {"OrderID", type text},
            {"ProductID", type text},
            {"Quantity", Int64.Type},
            {"NetSalesVND", Currency.Type}
        }
    ),
    OrderSummary = Table.Group(
        OrderLinesTyped,
        {"OrderID"},
        {
            {"LineCount", each Table.RowCount(_), Int64.Type},
            {
                "OrderSalesVND",
                each List.Sum([NetSalesVND]),
                Currency.Type
            }
        }
    ),
    PaymentsSource = Excel.CurrentWorkbook(){
        [Name="tblPaymentTransactions"]
    }[Content],
    PaymentsTyped = Table.TransformColumnTypes(
        PaymentsSource,
        {
            {"PaymentID", type text},
            {"OrderID", type text},
            {"AmountVND", Currency.Type},
            {"PaymentStatus", type text}
        }
    ),
    CapturedPayments = Table.SelectRows(
        PaymentsTyped,
        each [PaymentStatus] = "CAPTURED"
    ),
    PaymentSummary = Table.Group(
        CapturedPayments,
        {"OrderID"},
        {
            {
                "CapturedPaymentCount",
                each Table.RowCount(_),
                Int64.Type
            },
            {
                "CapturedAmountVND",
                each List.Sum([AmountVND]),
                Currency.Type
            }
        }
    ),
    MergedSummaries = Table.NestedJoin(
        OrderSummary,
        {"OrderID"},
        PaymentSummary,
        {"OrderID"},
        "PaymentSummary",
        JoinKind.LeftOuter
    ),
    ExpandedPayments = Table.ExpandTableColumn(
        MergedSummaries,
        "PaymentSummary",
        {"CapturedPaymentCount", "CapturedAmountVND"},
        {"CapturedPaymentCount", "CapturedAmountVND"}
    ),
    AddedPaymentMatchStatus = Table.AddColumn(
        ExpandedPayments,
        "PaymentMatchStatus",
        each
            if [CapturedPaymentCount] = null
            then "NO_CAPTURE"
            else "HAS_CAPTURE",
        type text
    ),
    AddedCollectedForBalance = Table.AddColumn(
        AddedPaymentMatchStatus,
        "CapturedAmountForBalanceVND",
        each
            if [CapturedAmountVND] = null
            then 0
            else [CapturedAmountVND],
        Currency.Type
    ),
    AddedOutstanding = Table.AddColumn(
        AddedCollectedForBalance,
        "OutstandingVND",
        each [OrderSalesVND] - [CapturedAmountForBalanceVND],
        Currency.Type
    ),
    AddedCollectionStatus = Table.AddColumn(
        AddedOutstanding,
        "CollectionStatus",
        each
            if [CapturedAmountForBalanceVND] = 0 then "UNPAID"
            else if [CapturedAmountForBalanceVND] < [OrderSalesVND]
                then "PARTIAL"
            else if [CapturedAmountForBalanceVND] = [OrderSalesVND]
                then "SETTLED"
            else "OVERPAID",
        type text
    )
in
    AddedCollectionStatus
~~~

Đặt tên query kết quả là **OrderCollectionSummary**. Kết quả kỳ vọng:

| OrderID | LineCount | OrderSalesVND | CapturedPaymentCount | CapturedAmountVND | OutstandingVND | CollectionStatus |
|---|---:|---:|---:|---:|---:|---|
| O1001 | 2 | 350.000 | 2 | 350.000 | 0 | SETTLED |
| O1002 | 2 | 300.000 | 2 | 300.000 | 0 | SETTLED |
| O1003 | 1 | 400.000 | 1 | 400.000 | 0 | SETTLED |
| O1004 | 2 | 500.000 | 2 | 500.000 | 0 | SETTLED |
| O1005 | 1 | 100.000 | null | null | 100.000 | UNPAID |
| **Tổng** | **8** | **1.650.000** | **7** | **1.550.000** | **100.000** | |

Tổng OutstandingVND ở đây là tổng số tiền đơn hàng trừ tiền thu CAPTURED, chưa tính thuế/phí phát sinh, khoản giảm trừ sau bán hoặc các điều chỉnh công nợ khác. Trong quy trình thật, định nghĩa số dư phải khớp với hệ thống kế toán.

### 7.1. Tại sao dùng Currency.Type?

Power Query **Currency.Type** là kiểu số thập phân cố định với bốn chữ số thập phân. Nó hữu ích cho nhiều phép tính tiền và tránh một số vấn đề biểu diễn số thực. Tuy nhiên:

- Xác nhận độ chính xác nguồn có cần hơn bốn chữ số thập phân hay không.
- Không cộng nhiều loại tiền trong cùng một nhóm.
- Không tự thay thế chính sách làm tròn hoặc quy tắc tỷ giá.
- Nếu số tiền nguồn là text, cần chuẩn hóa theo locale trước khi đổi kiểu.

### 7.2. Kiểm tra trạng thái thanh toán

Trong ví dụ, PaymentStatus đã sạch và khớp chính xác CAPTURED. Nếu nguồn có giá trị như "captured ", "Captured" hoặc null, cần chuẩn hóa trước:

~~~powerquery
NormalizedPaymentStatus = Table.TransformColumns(
    PaymentsTyped,
    {
        {
            "PaymentStatus",
            each if _ = null then null else Text.Upper(Text.Trim(_)),
            type text
        }
    }
)
~~~

Sau đó lọc trên NormalizedPaymentStatus. Không dùng Text.Trim/Upper một cách mù quáng nếu hệ thống nguồn có mã trạng thái phân biệt hoa thường theo hợp đồng dữ liệu; hãy chuẩn hóa theo định nghĩa nguồn.

## 8. Kiểm chứng số dòng và tính duy nhất của khóa

Sau Group By, mỗi bảng phải có tối đa một dòng cho mỗi OrderID. Đây là điều kiện để Merge không tạo fan-out ở độ hạt đơn hàng.

### 8.1. Số dòng kỳ vọng

| Bước | Số dòng | Giải thích |
|---|---:|---|
| OrderLinesTyped | 8 | 8 dòng hàng. |
| OrderSummary | 5 | 5 đơn hàng khác nhau. |
| PaymentsTyped | 8 | 8 giao dịch thanh toán, gồm cả FAILED. |
| CapturedPayments | 7 | Loại PAY005 FAILED. |
| PaymentSummary | 4 | 4 đơn có tiền CAPTURED. |
| MergedSummaries | 5 | Left Outer giữ 5 đơn. |
| ExpandedPayments | 5 | Mỗi đơn khớp tối đa một dòng PaymentSummary. |

### 8.2. Kiểm tra khóa ở bảng tổng hợp

Có thể tạo query kiểm tra trùng OrderID:

~~~powerquery
OrderSummaryKeyCheck = Table.Group(
    OrderSummary,
    {"OrderID"},
    {{"KeyCount", each Table.RowCount(_), Int64.Type}}
),
DuplicateOrderSummaryKeys = Table.SelectRows(
    OrderSummaryKeyCheck,
    each [KeyCount] > 1
)
~~~

Vì OrderSummary được tạo bằng Group By theo OrderID, kết quả DuplicateOrderSummaryKeys phải rỗng. Có thể làm tương tự với PaymentSummary.

Nếu một OrderID không duy nhất trong toàn doanh nghiệp (ví dụ mỗi chi nhánh có thể có O1001), khóa nối cần bao gồm **CompanyID/StoreID + OrderID**. Group By và Merge phải dùng cùng bộ khóa ghép.

### 8.3. Kiểm tra khóa rỗng và mã thanh toán trùng

Không Group By các dòng có OrderID null hoặc rỗng như thể chúng là cùng một đơn. Trước khi tổng hợp, chuẩn hóa khoảng trắng và tách các dòng không có khóa ra bảng ngoại lệ:

~~~powerquery
OrderLinesNormalized = Table.TransformColumns(
    OrderLinesTyped,
    {
        {
            "OrderID",
            each if _ = null then null else Text.Trim(_),
            type text
        }
    }
),
InvalidOrderLineKeys = Table.SelectRows(
    OrderLinesNormalized,
    each if [OrderID] = null then true else [OrderID] = ""
),
ValidOrderLines = Table.SelectRows(
    OrderLinesNormalized,
    each if [OrderID] = null then false else [OrderID] <> ""
)
~~~

Làm tương tự với PaymentTransactions. Dùng ValidOrderLines làm đầu vào cho OrderSummary và giữ InvalidOrderLineKeys để xử lý. Không xóa các dòng ngoại lệ khỏi nguồn; cần báo số lượng và lý do.

Kiểm tra PaymentID trùng sau khi lọc CAPTURED:

~~~powerquery
PaymentKeyCounts = Table.Group(
    CapturedPayments,
    {"PaymentID"},
    {{"PaymentRowCount", each Table.RowCount(_), Int64.Type}}
),
DuplicatePaymentIDs = Table.SelectRows(
    PaymentKeyCounts,
    each [PaymentRowCount] > 1
)
~~~

Nếu PaymentID trùng, xác định đó là bản sao do nạp lặp hay hai sự kiện hợp lệ bị cấp cùng ID. Không loại giao dịch chỉ vì AmountVND giống nhau; hai lần thu hợp lệ có thể cùng số tiền. Nếu cùng PaymentID nhưng số tiền/trạng thái khác nhau, đưa vào xử lý xung đột trước khi cộng.

### 8.4. Kiểm tra tổng tiền

Đối soát riêng các chỉ số:

- Tổng NetSalesVND của dòng hợp lệ với tổng OrderSalesVND sau Group By.
- Tổng AmountVND của giao dịch CAPTURED hợp lệ với tổng CapturedAmountVND sau Group By.
- Số PaymentID duy nhất với số giao dịch CAPTURED được công nhận.
- Số OrderID duy nhất với số dòng OrderSummary.

Không chỉ kiểm tra tổng cuối. Hai lỗi khác nhau có thể triệt tiêu nhau về mặt số học; kiểm tra số dòng, khóa và trạng thái giúp phát hiện nguyên nhân.

### 8.5. Kết quả đối soát theo bộ dữ liệu

| Chỉ số | Nguồn | Kết quả mong đợi |
|---|---|---:|
| Tổng tiền hàng | OrderLinesTyped / OrderSummary | **1.650.000 VND** |
| Tổng giao dịch thanh toán CAPTURED | CapturedPayments / PaymentSummary | **1.550.000 VND** |
| Tổng số đơn | OrderSummary | **5** |
| Số đơn có thanh toán CAPTURED | PaymentSummary | **4** |
| Số đơn chưa có thanh toán CAPTURED | OrderCollectionSummary | **1** |
| Tổng số tiền còn phải thu | OrderCollectionSummary | **100.000 VND** |

Kiểm tra tổng:

~~~text
1.650.000 - 1.550.000 = 100.000 VND
~~~

Tổng tiền hàng và tổng tiền đã thu là hai chỉ số khác nhau; không yêu cầu chúng phải bằng nhau khi còn đơn chưa thu hoặc mới thu một phần.

## 9. Tạo bảng kiểm toán để so sánh nối sai và nối đúng

Trong giai đoạn phát triển, nên tạo một query kiểm toán nhỏ để ghi số dòng và tổng tiền trước/sau Merge.

### 9.1. Đối chiếu độ hạt

| Bảng | Độ hạt | Khóa dự kiến duy nhất |
|---|---|---|
| OrderLines | Một dòng sản phẩm/đơn | LineID |
| PaymentTransactions | Một giao dịch thu | PaymentID |
| OrderSummary | Một đơn hàng | OrderID hoặc CompanyID + OrderID |
| PaymentSummary | Tổng thu của một đơn | OrderID hoặc CompanyID + OrderID |
| OrderCollectionSummary | Một đơn hàng | OrderID hoặc CompanyID + OrderID |

Không kiểm tra tính duy nhất bằng cách chỉ nhìn số dòng. Cần nhóm theo khóa và xác nhận không có khóa nào có KeyCount > 1.

### 9.2. Bảng kết quả trước và sau

| Phương pháp | Số dòng kết quả | Tổng tiền hàng | Tổng tiền thu CAPTURED |
|---|---:|---:|---:|
| Nối trực tiếp hai bảng chi tiết (Left Outer) | **14** | **2.800.000** | **2.700.000** |
| Group By từng phía rồi Left Outer Merge | **5** | **1.650.000** | **1.550.000** |

Chênh lệch không phải do thay đổi dữ liệu nguồn. Nó xuất phát từ cách kết hợp các bảng có độ hạt khác nhau.

### 9.3. Kiểm tra đơn không khớp

Left Outer Merge từ OrderSummary giúp giữ O1005. Có thể tạo danh sách đơn chưa thu:

~~~powerquery
UnpaidOrders = Table.SelectRows(
    OrderCollectionSummary,
    each [PaymentMatchStatus] = "NO_CAPTURE"
)
~~~

Đơn thu một phần có thể được xác định bằng:

~~~powerquery
PartialOrders = Table.SelectRows(
    OrderCollectionSummary,
    each [CollectionStatus] = "PARTIAL"
)
~~~

Không thay null ở cột CapturedAmountVND thành 0 trước khi ghi nhận trạng thái khớp. Hãy giữ cả **giá trị gốc từ phép Merge** và **giá trị dùng cho tính toán**.

## 10. Các trường hợp nghiệp vụ cần xử lý riêng

### 10.1. Thanh toán nhiều lần

Một đơn có thể được thu thành nhiều lần: đặt cọc, thanh toán phần còn lại, thu bổ sung. Group By OrderID với Sum AmountVND cho biết tổng tiền đã thu thành công, còn Count Rows cho biết số giao dịch thu.

Không chọn một giao dịch duy nhất bằng Remove Duplicates nếu nghiệp vụ cho phép nhiều lần thu hợp lệ.

### 10.2. Giao dịch FAILED, PENDING hoặc AUTHORIZED

Không phải mọi dòng trong bảng thanh toán đều là tiền đã thu:

| Trạng thái | Cách xử lý gợi ý cho metric đã thu |
|---|---|
| **CAPTURED / SETTLED** | Cộng nếu đây là trạng thái được hệ thống kế toán xác nhận đã thu. |
| **FAILED** | Không cộng. |
| **PENDING** | Không cộng cho tới khi có trạng thái hoàn tất theo chính sách. |
| **AUTHORIZED** | Không mặc định là đã thu; authorization có thể chỉ giữ hạn mức. |
| **VOIDED** | Không cộng nếu giao dịch đã bị hủy/void. |
| **REFUNDED** | Theo dõi riêng; xác định hoàn toàn phần hay một phần và thời điểm ghi nhận. |

Danh sách trạng thái trên mang tính khái quát. Hãy dùng mapping do hệ thống thanh toán và bộ phận tài chính xác nhận.

### 10.3. Hoàn tiền và chargeback

Nếu có refund, không cộng refund dương vào CapturedAmountVND. Có thể tổng hợp riêng:

- **CapturedAmountVND**: tiền thu thành công.
- **RefundedAmountVND**: tiền hoàn thành công.
- **NetCollectedVND**: CapturedAmountVND − RefundedAmountVND, nếu định nghĩa báo cáo cho phép.

Khi tính NetCollected, phải xác nhận cách xử lý chargeback, giao dịch đảo, hoàn một phần và thời điểm hạch toán. Không trộn trạng thái hoàn với trạng thái thu mà không có quy tắc dấu và định nghĩa rõ.

### 10.4. Nhiều loại tiền

Không Group By OrderID rồi cộng USD, EUR và VND vào cùng một tổng. Có hai cách thường gặp:

1. Group By **OrderID + CurrencyCode**, giữ tổng theo từng loại tiền.
2. Quy đổi giao dịch về đồng tiền báo cáo theo tỷ giá và ngày hiệu lực đã được phê duyệt, rồi tổng hợp.

Nếu khóa OrderID không duy nhất theo pháp nhân/chi nhánh, thêm CompanyID, StoreID hoặc SourceSystem vào khóa nhóm và khóa Merge.

### 10.5. Phân bổ thanh toán xuống dòng hàng

Sau khi Group By theo đơn, số tiền thu chỉ còn ở cấp đơn hàng. Không thể gắn cùng toàn bộ CapturedAmountVND vào từng dòng sản phẩm rồi cộng lại, vì tiền thu sẽ bị lặp theo số dòng hàng.

Nếu báo cáo cần phân tích số tiền thu theo sản phẩm, phải có **quy tắc phân bổ** được phê duyệt, ví dụ phân bổ theo tỷ trọng NetSalesVND, theo thứ tự thanh toán hoặc theo từng dòng tham chiếu từ nguồn thanh toán. Mỗi phương pháp trả lời câu hỏi nghiệp vụ khác nhau.

Ví dụ phân bổ theo tỷ trọng cho O1001:

| LineID | NetSalesVND | Tỷ trọng | Phân bổ tiền thu 350.000 |
|---|---:|---:|---:|
| L001 | 200.000 | 57,1429% | khoảng 200.000 |
| L002 | 150.000 | 42,8571% | khoảng 150.000 |
| **Tổng** | **350.000** | **100%** | **350.000** |

Ở ví dụ này tiền thu bằng tiền hàng nên phân bổ trùng với tiền dòng. Nếu đơn mới thu một phần, cần quy định làm tròn và xử lý phần dư để tổng phân bổ bằng đúng số tiền thu. Không tự nhân tổng tiền thu của đơn vào từng dòng.

## 11. Lỗi thường gặp khi Group By và Merge

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nối OrderLines với PaymentTransactions trực tiếp | Fan-out làm nhân tiền hàng và tiền thu. | Group By cả hai phía về OrderID trước Merge. |
| Group By thanh toán nhưng không lọc trạng thái | FAILED/PENDING có thể bị tính là tiền đã thu. | Chuẩn hóa và lọc trạng thái được công nhận trước Group By. |
| Dùng Inner Join khi cần giữ đơn chưa thu | Đơn không có thanh toán biến mất khỏi báo cáo. | Dùng Left Outer từ OrderSummary. |
| Thay null thành 0 quá sớm | Không phân biệt không có giao dịch với giao dịch số tiền 0. | Giữ cột gốc và tạo cột số dùng cho phép tính. |
| OrderID không duy nhất giữa các công ty | Ghép nhầm đơn cùng mã ở hai nguồn. | Dùng khóa ghép phù hợp. |
| Gộp nhiều tiền tệ | Tổng tiền không có đơn vị nhất quán. | Group theo CurrencyCode hoặc quy đổi theo chính sách. |
| Xóa giao dịch thanh toán trùng chỉ bằng Amount | Có thể xóa hai lần thu hợp lệ cùng số tiền. | Dùng PaymentID và quy tắc chống trùng từ nguồn. |
| Phân bổ tổng thu vào mọi dòng hàng | Tổng tiền thu bị nhân theo số dòng. | Chỉ phân bổ khi có quy tắc được duyệt. |
| Không kiểm tra tổng trước/sau Merge | Báo cáo có thể sai mà không phát hiện. | Đối soát số dòng, khóa và tổng tiền. |

## 12. Bài thực hành có đáp án

Sử dụng đúng bộ dữ liệu ở mục 3: 8 dòng hàng, 8 giao dịch thanh toán, trong đó 7 CAPTURED và 1 FAILED. Tất cả số tiền là VND; mục tiêu là báo cáo **một dòng cho mỗi OrderID**. Không thêm refund hoặc loại tiền khác vào bộ dữ liệu này.

### Yêu cầu

1. Xác định độ hạt của tblOrderLines và tblPaymentTransactions.
2. Nếu lọc CAPTURED rồi nối trực tiếp hai bảng chi tiết theo OrderID, tính số dòng sau Left Outer Join và tổng tiền hàng sau nối.
3. Tính tổng tiền đã thu CAPTURED đúng; giải thích vì sao PAY005 không được tính.
4. Viết các bước Group By cần thiết để tạo OrderSummary và PaymentSummary.
5. Chọn Join Kind phù hợp để vẫn giữ O1005 chưa có thanh toán.
6. Tính tổng OrderSalesVND, CapturedAmountVND và OutstandingVND sau khi nối đúng.
7. Nếu một đơn có ba dòng hàng và hai giao dịch CAPTURED, có bao nhiêu dòng sau khi nối chi tiết? Vì sao?
8. Nếu báo cáo cần tiền thu theo sản phẩm, nêu điều kiện trước khi phân bổ số tiền cấp đơn xuống dòng.

### Đáp án tự đối chiếu

**1. Độ hạt:**

- tblOrderLines: một dòng cho mỗi dòng sản phẩm trong đơn.
- tblPaymentTransactions: một dòng cho mỗi giao dịch thanh toán.

**2. Nối chi tiết:** Sau lọc CAPTURED, số dòng theo đơn:

- O1001: 2 × 2 = 4.
- O1002: 2 × 2 = 4.
- O1003: 1 × 1 = 1.
- O1004: 2 × 2 = 4.
- O1005: 1 dòng hàng, không có thanh toán nên Left Outer giữ 1 dòng.

Tổng = **14 dòng**. Tổng tiền hàng bị nhân thành **2.800.000 VND**.

**3. Tổng đã thu:** CAPTURED gồm 7 giao dịch: 350.000 + 300.000 + 400.000 + 500.000 = **1.550.000 VND**. PAY005 là FAILED, không phải tiền đã thu.

**4. Group By:**

- OrderLines: Group By OrderID; Count Rows → LineCount; Sum NetSalesVND → OrderSalesVND.
- PaymentTransactions: lọc CAPTURED; Group By OrderID; Count Rows → CapturedPaymentCount; Sum AmountVND → CapturedAmountVND.

**5. Join Kind:** Left Outer từ OrderSummary sang PaymentSummary để giữ mọi đơn, gồm O1005 chưa có thanh toán.

**6. Tổng sau nối đúng:**

- OrderSalesVND = **1.650.000 VND**.
- CapturedAmountVND = **1.550.000 VND**.
- OutstandingVND = **100.000 VND**.
- Có **5 đơn**, trong đó **4 đơn có CAPTURED** và **1 đơn chưa có CAPTURED**.

**7. Ba dòng hàng và hai giao dịch thu:** Nối chi tiết tạo **3 × 2 = 6 dòng** cho đơn đó. Mỗi tiền dòng hàng bị lặp hai lần và mỗi giao dịch thu bị lặp ba lần.

**8. Phân bổ theo sản phẩm:** Cần quy tắc nghiệp vụ được phê duyệt, xác định cơ sở phân bổ, xử lý đơn thu một phần, tiền hoàn, làm tròn và phần dư. Không gắn toàn bộ tiền thu của đơn vào từng sản phẩm.

## 13. Checklist trước khi công bố báo cáo tiền hàng và tiền đã thu

- [ ] Đã xác định độ hạt của bảng dòng hàng và bảng giao dịch thanh toán.
- [ ] Đã xác định độ hạt đích của báo cáo là một dòng cho mỗi OrderID.
- [ ] OrderID được chuẩn hóa cùng kiểu dữ liệu và cùng phạm vi hệ thống.
- [ ] Khóa ghép bổ sung CompanyID/StoreID/SourceSystem nếu mã đơn có thể lặp.
- [ ] Đã xác định trạng thái nào được tính là tiền đã thu.
- [ ] Đã lọc FAILED/PENDING/AUTHORIZED và các trạng thái không hợp lệ theo chính sách trước khi tổng hợp.
- [ ] Hai bảng đã được Group By về một dòng cho mỗi khóa đơn trước Merge.
- [ ] Đã kiểm tra khóa duy nhất ở cả OrderSummary và PaymentSummary.
- [ ] Dùng Join Kind phù hợp; Left Outer nếu cần giữ đơn chưa thu.
- [ ] Expand chỉ các trường tổng hợp cần thiết.
- [ ] Giữ null từ phép nối để nhận biết không có giao dịch; chỉ tạo giá trị 0 riêng cho phép tính.
- [ ] Tổng tiền hàng trước/sau Group By được đối soát.
- [ ] Tổng tiền CAPTURED trước/sau Group By được đối soát.
- [ ] Số đơn, số dòng hàng và số giao dịch thanh toán được phân biệt.
- [ ] Refund, chargeback, nhiều loại tiền và thanh toán một phần có quy tắc riêng.
- [ ] Không phân bổ số tiền cấp đơn xuống sản phẩm nếu chưa có phương pháp được duyệt.
- [ ] Tổng công nợ và trạng thái thu tiền đã được đối chiếu với nguồn có thẩm quyền.

**Kết luận:** Khi một đơn hàng có nhiều dòng sản phẩm và nhiều giao dịch thanh toán, nối hai bảng chi tiết trực tiếp theo OrderID có thể tạo fan-out và nhân tổng tiền. Cách làm phù hợp cho báo cáo cấp đơn là **lọc đúng giao dịch thanh toán, Group By từng bảng về một dòng mỗi OrderID, kiểm tra tính duy nhất rồi mới Left Outer Merge**. Giữ riêng trạng thái không có giao dịch, đối soát số tiền hàng với số tiền đã thu và chỉ phân bổ xuống dòng khi có quy tắc nghiệp vụ được phê duyệt. Nhờ vậy, báo cáo thể hiện đúng doanh thu, tiền đã thu và số tiền còn phải thu sau mỗi lần refresh.
