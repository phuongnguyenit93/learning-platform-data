# Kiểm tra khóa duy nhất và quan hệ giữa bảng chiều với bảng giao dịch

## Mục tiêu bài học

Khi xây dựng báo cáo **Business Intelligence (BI)** bằng **Power Pivot trong Excel**, người học thường bắt đầu bằng cách nạp bảng giao dịch, bảng cửa hàng và bảng sản phẩm vào **Data Model**, rồi kéo thả các trường vào PivotTable. Tuy nhiên, một mô hình có thể cho kết quả **sai tổng**, **không lọc theo đúng danh mục** hoặc **hiện nhóm (Blank)** nếu khóa bảng chiều bị trùng, khóa giao dịch không khớp hay quan hệ được thiết lập sai.

Bài học này tập trung vào câu hỏi nền tảng: **Một trường được dùng làm khóa tra cứu có thật sự duy nhất, và mỗi dòng giao dịch có tìm được đúng bản ghi trong bảng chiều hay không?**

Sau bài học, bạn có thể:

- Phân biệt **bảng chiều (dimension)** và **bảng giao dịch/bảng sự kiện (fact)** theo hạt dữ liệu (*grain*).
- Giải thích **khóa chính/khóa duy nhất**, **khóa ngoại**, **khóa nghiệp vụ**, **khóa thay thế** và quan hệ **một–nhiều (1:*)**.
- Kiểm tra khóa của bảng chiều có **không trống, đúng kiểu và không trùng**; đồng thời kiểm tra các khóa ngoại trong bảng giao dịch có đối chiếu được với bảng chiều.
- Dùng Excel Table, công thức **COUNTIF/COUNTIFS**, Power Query và Power Pivot để phát hiện **duplicate keys**, **orphan foreign keys** và lỗi chuẩn hóa.
- Tạo quan hệ giữa **DimStore**, **DimProduct** và **FactSales** trong Data Model, rồi xác nhận hướng lọc bằng PivotTable.
- Xây các **measure DAX** để đối soát số đơn, số lượng và giá trị đơn đủ điều kiện.
- Phân tích tình huống dữ liệu chiều có lịch sử nhiều phiên bản (*slowly changing dimension*) mà khóa nghiệp vụ không còn duy nhất.
- Soạn checklist nghiệm thu quan hệ, bài tập thực hành và tự kiểm tra đáp án.

Bài học thuộc chương **Power Pivot trong Excel** của module **BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số, lập mô hình dữ liệu, xây bảng tính và dashboard phục vụ quyết định kinh doanh với Excel, Power BI, Tableau hoặc Looker.

> **Dữ liệu trong bài đều giả định.** “Giá trị đơn đủ điều kiện” được định nghĩa là tổng giá trị đơn có trạng thái **COMPLETED** trong bộ dữ liệu minh họa. Nó **không mặc định là doanh thu kế toán**. Khi áp dụng tại doanh nghiệp, phải thống nhất điều kiện nghiệp vụ, thời điểm ghi nhận, hoàn trả và nguồn dữ liệu với người sở hữu KPI.

## 1. Tại sao cần kiểm tra khóa trước khi xây báo cáo?

Hãy tưởng tượng báo cáo tổng giá trị đơn theo cửa hàng. Nếu một cửa hàng xuất hiện **hai lần trong bảng chiều** vì nhập sai hoặc vì có hai phiên bản tên, việc ghép bảng giao dịch bằng mã cửa hàng có thể:

- Bị Power Pivot từ chối khi tạo quan hệ do phía bảng tra cứu **không duy nhất**.
- Làm tổng bị **nhân đôi** nếu người học dùng Merge/Join trực tiếp trong bước chuẩn bị dữ liệu.
- Tạo hai nhãn cho cùng một cửa hàng trong báo cáo.
- Che giấu lỗi khi ai đó “xóa dòng trùng” mà không xác minh bản ghi nào là đúng.

Trường hợp ngược lại: một đơn có mã cửa hàng **S99** nhưng bảng DimStore không có S99. Khi đó, tổng giao dịch có thể vẫn chứa số tiền của đơn, nhưng bảng phân nhóm theo **tên cửa hàng** không thể gắn đơn đó vào cửa hàng hợp lệ; tùy mô hình và cách trình bày có thể xuất hiện nhóm trống hoặc sai lệch ở tổng các nhãn cửa hàng.

Hai lỗi này cần hai cách kiểm tra khác nhau:

| Tình huống | Kiểm tra cần thực hiện | Rủi ro |
|---|---|---|
| Khóa bảng chiều bị trùng | COUNT theo từng mã chiều | Không xác định một bản ghi tra cứu duy nhất |
| Khóa bảng chiều trống | Kiểm tra NULL/Blank/chuỗi rỗng | Không thể xác định danh tính bản ghi |
| Khóa ngoại fact không tồn tại trong chiều | Kiểm tra **anti-join** hoặc COUNTIF trả 0 | Giao dịch không được phân loại đúng |
| Khóa khác kiểu hoặc cách mã hóa | So khớp kiểu và quy tắc chuẩn hóa | Quan hệ không tạo được hoặc không khớp |
| Fact có nhiều dòng cho một giao dịch | Kiểm tra đúng grain của fact | COUNTROWS không còn bằng số đơn |
| Quan hệ nhầm cột | Kiểm tra cặp khóa và kết quả lọc | PivotTable cho số sai hoặc không phản ứng |

**Nguyên tắc:** Trước khi tạo quan hệ, phải biết **cột nào duy nhất ở chiều**, **cột nào được phép lặp ở fact**, và **mỗi dòng fact đang biểu diễn sự kiện gì**.

## 2. Hiểu grain, bảng chiều, bảng fact và các loại khóa

### 2.1. Grain của bảng chiều

Bảng **DimStore** minh họa có grain:

> **Một dòng cho một cửa hàng hiện hành**, định danh bởi store_id.

Bảng **DimProduct** có grain:

> **Một dòng cho một sản phẩm hiện hành**, định danh bởi product_id.

Những bảng này chứa các thuộc tính dùng để **lọc, nhóm và đặt tên**: tên cửa hàng, miền, tên sản phẩm, ngành hàng. Chúng không chứa nhiều dòng cho cùng một khóa nếu thiết kế là tra cứu **một phiên bản hiện hành**.

### 2.2. Grain của bảng giao dịch

Bảng **FactSales** trong bài có grain:

> **Một dòng cho một đơn hàng sale_id** đã được chuẩn hóa, chứa mã cửa hàng, mã sản phẩm chính, số lượng, thời điểm và giá trị đơn.

Một cửa hàng có thể phát sinh **nhiều đơn**, nên store_id trong FactSales **được phép lặp**. Tương tự product_id trong FactSales **được phép lặp** vì nhiều đơn cùng mua một sản phẩm.

Trong dữ liệu mẫu, **mỗi đơn chỉ có một mã sản phẩm chính** để minh họa mô hình. Nếu một đơn thực tế gồm nhiều sản phẩm, grain phù hợp có thể là **một dòng mặt hàng trong đơn**, khi đó sale_id có thể lặp và cách tính **số đơn duy nhất** cần thay đổi.

### 2.3. Phân biệt các loại khóa

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Khóa nghiệp vụ (natural/business key)** | store_id = S01 | Mã nhận diện cửa hàng từ hệ thống nghiệp vụ |
| **Khóa chính/duy nhất của chiều** | DimStore[store_id] | Mỗi khóa định danh tối đa một dòng tra cứu |
| **Khóa ngoại ở fact** | FactSales[store_id] | Trỏ tới cửa hàng của giao dịch |
| **Khóa giao dịch** | FactSales[sale_id] | Phân biệt từng đơn theo grain giả định |
| **Khóa thay thế (surrogate key)** | store_sk = 101 | Khóa kỹ thuật ổn định dùng trong mô hình nếu cần lịch sử nhiều phiên bản |

Một khóa phù hợp không nhất thiết là trường hiển thị đẹp nhất. **store_name** có thể trùng nhau hoặc thay đổi theo thời gian; vì vậy dùng **store_id** để liên kết, còn **store_name** để hiển thị.

### 2.4. Quan hệ một–nhiều

~~~mermaid
flowchart LR
    DS["DimStore\nstore_id (duy nhất)\nstore_name, region"] -->|"1 → *"| FS["FactSales\nsale_id (duy nhất trong ví dụ)\nstore_id, product_id\nqty, amount, status"]
    DP["DimProduct\nproduct_id (duy nhất)\nproduct_name, category"] -->|"1 → *"| FS
~~~

Trong mỗi quan hệ:

- **Phía 1:** Bảng chiều, mỗi khóa xuất hiện một lần.
- **Phía *:** Bảng giao dịch, khóa ngoại có thể xuất hiện nhiều lần.
- **Tác động mong muốn:** Lọc theo DimStore[region] hoặc DimProduct[category] làm các measure từ FactSales phản ánh đúng những giao dịch thuộc nhóm đó.

**Quan hệ không đồng nghĩa với việc nhân bản các cột mô tả của chiều vào fact.** Mô hình sao (*star schema*) giúp tái sử dụng dimension và measure một cách nhất quán.

## 3. Bộ dữ liệu ví dụ gồm hai bảng chiều và một bảng giao dịch

Hãy nhập ba bảng dưới đây vào Excel và chuyển từng bảng thành **Excel Table** với đúng tên **DimStore**, **DimProduct**, **FactSales**. Các tên viết hoa/thường phải được dùng nhất quán trong ví dụ DAX/Power Query.

### 3.1. Bảng chiều cửa hàng: DimStore

| store_id | store_name | region |
|---|---|---|
| S01 | Hà Nội 1 | Bắc |
| S02 | Hải Phòng | Bắc |
| S03 | TP. Hồ Chí Minh | Nam |
| S04 | Đà Nẵng | Trung |

**Grain:** Một dòng/cửa hàng; **store_id phải duy nhất**. S04 tồn tại trong danh mục nhưng **không phát sinh đơn** trong kỳ mẫu, nên hữu ích để kiểm tra cách hiển thị nhóm không có dữ liệu.

### 3.2. Bảng chiều sản phẩm: DimProduct

| product_id | product_name | category |
|---|---|---|
| P01 | Phụ kiện A | Phụ kiện |
| P02 | Phụ kiện B | Phụ kiện |
| P03 | Thiết bị C | Thiết bị |

**Grain:** Một dòng/sản phẩm; **product_id phải duy nhất**.

### 3.3. Bảng fact: FactSales

Dùng **ngày dd/MM/yyyy**, tiền **VND ở dạng số**. Fact có 12 dòng, gồm 10 đơn COMPLETED, một đơn CANCELLED và một đơn PENDING.

| sale_id | order_date | store_id | product_id | quantity | net_amount_vnd | status |
|---|---|---|---|---:|---:|---|
| T01 | 03/04/2026 | S01 | P01 | 2 | 200.000 | COMPLETED |
| T02 | 05/04/2026 | S02 | P02 | 1 | 300.000 | COMPLETED |
| T03 | 11/04/2026 | S03 | P03 | 1 | 500.000 | COMPLETED |
| T04 | 20/04/2026 | S01 | P02 | 1 | 300.000 | CANCELLED |
| T05 | 04/05/2026 | S01 | P01 | 3 | 300.000 | COMPLETED |
| T06 | 07/05/2026 | S02 | P03 | 1 | 500.000 | COMPLETED |
| T07 | 12/05/2026 | S03 | P02 | 2 | 600.000 | COMPLETED |
| T08 | 19/05/2026 | S01 | P03 | 1 | 500.000 | COMPLETED |
| T09 | 03/06/2026 | S02 | P01 | 4 | 400.000 | COMPLETED |
| T10 | 08/06/2026 | S03 | P03 | 2 | 1.000.000 | COMPLETED |
| T11 | 14/06/2026 | S01 | P02 | 1 | 300.000 | COMPLETED |
| T12 | 25/06/2026 | S03 | P01 | 1 | 100.000 | PENDING |

**Giả định dữ liệu:**

1. sale_id là khóa đơn duy nhất, không trùng, không trống.
2. Mọi mã store_id trong fact đều nằm trong DimStore, và mọi product_id đều nằm trong DimProduct.
3. order_date là Date thật trong Excel, đã được xác định theo múi giờ và vai trò ngày của báo cáo.
4. net_amount_vnd là Number, cùng tiền tệ VND, không có dữ liệu thử nghiệm hay khoản hoàn tiền cần xử lý riêng.
5. Dữ liệu 04–06/2026 đã được xác minh đầy đủ; số tiền của đơn CANCELLED/PENDING không được cộng vào KPI **giá trị đơn đủ điều kiện**.
6. Các phép thử tạo lỗi trong các phần sau chỉ là **tình huống độc lập**, **không thêm vào bộ dữ liệu chuẩn** khi đối soát kết quả chính.

### 3.4. Bộ số chuẩn đầu vào

~~~text
Tổng dòng fact = 12
Tổng mã sale_id duy nhất = 12

COMPLETED = 10 dòng
CANCELLED = 1 dòng (T04)
PENDING = 1 dòng (T12)

Tổng amount của mọi trạng thái:
4.600.000 + 300.000 + 100.000
= 5.000.000 VND

Giá trị đơn đủ điều kiện (COMPLETED):
= 4.600.000 VND

Số đơn đủ điều kiện = 10
Số lượng sản phẩm ở các đơn COMPLETED = 18
~~~

**Không dùng tổng 5.000.000 VND làm KPI đủ điều kiện** trong bài; số đó có cả đơn chưa được phép tính.

### 3.5. Kiểm tra theo tháng

| Tháng | Đơn COMPLETED | Số lượng từ đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|---:|
| 04/2026 | 3 | 4 | 1.000.000 |
| 05/2026 | 4 | 7 | 1.900.000 |
| 06/2026 | 3 | 7 | 1.700.000 |
| **Tổng** | **10** | **18** | **4.600.000** |

Tháng 04 gồm T01, T02, T03; tháng 05 gồm T05, T06, T07, T08; tháng 06 gồm T09, T10, T11. T04 và T12 bị loại khỏi KPI.

### 3.6. Kiểm tra theo cửa hàng và sản phẩm

| Cửa hàng | Số đơn COMPLETED | Số lượng | Giá trị COMPLETED (VND) |
|---|---:|---:|---:|
| S01 – Hà Nội 1 | 4 | 7 | 1.300.000 |
| S02 – Hải Phòng | 3 | 6 | 1.200.000 |
| S03 – TP. Hồ Chí Minh | 3 | 5 | 2.100.000 |
| S04 – Đà Nẵng | 0 | 0 | 0 |
| **Tổng** | **10** | **18** | **4.600.000** |

| Sản phẩm | Số đơn COMPLETED | Số lượng | Giá trị COMPLETED (VND) |
|---|---:|---:|---:|
| P01 – Phụ kiện A | 3 | 9 | 900.000 |
| P02 – Phụ kiện B | 3 | 4 | 1.200.000 |
| P03 – Thiết bị C | 4 | 5 | 2.500.000 |
| **Tổng** | **10** | **18** | **4.600.000** |

Tổng theo **tháng, cửa hàng và sản phẩm** phải bằng nhau vì chúng chỉ là ba phép phân nhóm **cùng tập đơn đủ điều kiện**.

## 4. Quy tắc toàn vẹn khóa trong mô hình sao

### 4.1. Điều kiện đối với bảng chiều

Mỗi bảng chiều dùng làm phía **1** phải thỏa:

- **Duy nhất:** Một khóa không có hai bản ghi ứng với cùng một thực thể trong phiên bản mô hình.
- **Không trống:** Không có giá trị NULL/Blank/chuỗi rỗng chưa được xử lý theo chính sách.
- **Đúng kiểu:** Khóa có cùng kiểu dữ liệu với khóa ngoại tương ứng; mã như S01 nên lưu dạng **Text**.
- **Chuẩn hóa ổn định:** Quy tắc viết hoa, khoảng trắng, dấu hoặc ký tự đặc biệt được kiểm soát.
- **Đúng danh tính:** Nếu mã S01 bị tái sử dụng cho cửa hàng khác, dù duy nhất về kỹ thuật vẫn có thể sai về nghiệp vụ.
- **Có chủ sở hữu:** Khi có mã lạ hoặc đổi tên, phải biết ai phê duyệt ánh xạ.

### 4.2. Điều kiện đối với bảng fact

- **sale_id duy nhất** vì grain bài là một dòng/đơn.
- **store_id có thể lặp** qua nhiều đơn nhưng phải tra cứu được từ DimStore.
- **product_id có thể lặp** qua nhiều đơn nhưng phải tra cứu được từ DimProduct.
- Mỗi dòng fact phải có khóa ngoại phù hợp; nếu nguồn cho phép khóa thiếu thì phải có **chính sách xử lý** và thống kê phần chưa ánh xạ.
- Không có dòng fact bị nhân đôi do JOIN dimension khi chuẩn bị dữ liệu.

### 4.3. Một ví dụ quan hệ hợp lệ

~~~text
DimStore:
S01 → Hà Nội 1
S02 → Hải Phòng
S03 → TP. Hồ Chí Minh
S04 → Đà Nẵng

FactSales:
T01 → S01
T04 → S01
T05 → S01
T08 → S01
T11 → S01
...
~~~

Nhiều đơn trỏ tới S01 là **hợp lệ**. Điều không hợp lệ trong thiết kế phía 1 là:

~~~text
DimStore:
S01 → Hà Nội 1
S01 → Hà Nội 1 - bản sao   (KHÔNG duy nhất)
~~~

### 4.4. Khóa duy nhất không đủ để bảo đảm đúng nghiệp vụ

Ngay cả khi DimStore có đúng một dòng cho mã S01, vẫn cần xác nhận dòng đó thực sự là cửa hàng của các đơn S01. Một danh mục có khóa không trùng nhưng gán sai region cũng tạo báo cáo miền sai mà phép kiểm tra uniqueness **không phát hiện được**.

Vì vậy kiểm soát tối thiểu gồm ba lớp:

1. **Tính duy nhất** của khóa phía bảng chiều.
2. **Khả năng ánh xạ đầy đủ** của khóa ngoại từ fact.
3. **Độ đúng về ngữ nghĩa** của mã, tên, nhóm và lịch sử thay đổi.

## 5. Kiểm tra khóa duy nhất ngay trong Excel

Trước khi nạp vào Power Pivot, có thể dùng các công thức Excel đơn giản để phát hiện lỗi ở bảng chiều.

### 5.1. Tạo Excel Table

Trên ba sheet độc lập, đặt tên các Table:

~~~text
DimStore   (store_id, store_name, region)
DimProduct (product_id, product_name, category)
FactSales  (sale_id, order_date, store_id, product_id,
            quantity, net_amount_vnd, status)
~~~

Dùng **Insert → Table** hoặc **Ctrl+T** rồi đặt tên bảng. Không thêm dòng tổng vào Table chứa dữ liệu chi tiết.

### 5.2. COUNTIF kiểm tra store_id có trùng không

Nếu thêm cột kiểm tra **key_count** bên trong DimStore:

~~~excel
=COUNTIF(DimStore[store_id];[@store_id])
~~~

Từng dòng ở bộ mẫu phải trả **1**.

Cột nhãn kiểm tra:

~~~excel
=IF(
    OR(
        [@store_id]="";
        COUNTIF(DimStore[store_id];[@store_id])<>1
    );
    "CHECK_KEY";
    "OK"
)
~~~

Nếu thêm một bản ghi **S02 thứ hai** vào DimStore, cả hai dòng S02 sẽ có **key_count = 2**. Khi đó không nên dùng DimStore làm phía 1 trước khi giải quyết bản ghi trùng.

**Lưu ý:** COUNTIF của Excel thường không phân biệt chữ hoa/thường; nếu cần quy tắc mã phân biệt hoa/thường, phải thiết kế kiểm tra riêng. Đừng cho rằng **S01** và **s01** là hai thực thể hợp lệ chỉ vì nguồn phân biệt kiểu chữ.

### 5.3. COUNTIF kiểm tra product_id

Trong DimProduct:

~~~excel
=COUNTIF(DimProduct[product_id];[@product_id])
~~~

Cả P01, P02, P03 phải có kết quả **1**.

### 5.4. Kiểm tra grain của FactSales

Trong FactSales:

~~~excel
=COUNTIF(FactSales[sale_id];[@sale_id])
~~~

Cả 12 dòng phải trả **1**, vì mỗi dòng đại diện cho một đơn. Nếu sale_id bị trùng, cần điều tra nguồn:

- Trùng vì nhập/chuyển dữ liệu lặp?
- Một đơn có nhiều dòng sản phẩm?
- Có nhiều phiên bản cập nhật trạng thái cho cùng đơn?
- Có bản điều chỉnh giá trị sau khi hoàn tiền?

**Không xóa trùng tùy tiện.** Nếu grain thực tế là dòng mặt hàng, phải đổi định nghĩa fact và phép đếm đơn thay vì cưỡng ép unique cho sale_id.

### 5.5. Kiểm tra Blank và kiểu khóa

Mã như S01/P01 phải là **Text**. Không nên lưu mã dạng số rồi định dạng thêm số 0, vì có thể mất số 0 đầu hoặc tạo so khớp nhầm.

Các tình huống cần cảnh báo:

| Dữ liệu nguồn | Vấn đề có thể xảy ra |
|---|---|
| store_id trống | Không biết cửa hàng của dòng |
| " S01 " | Khoảng trắng thừa có thể khiến JOIN không khớp |
| "s01" trong một nguồn, "S01" nguồn khác | Cần quy tắc chuẩn hóa và kiểm tra va chạm |
| store_id dạng Number ở fact, Text ở dim | Có thể không thiết lập được quan hệ hoặc sai ánh xạ |
| store_name đổi nhưng store_id giữ | Tên có thể thay đổi theo thời gian, không nên dùng tên làm khóa |

Có thể dùng **Power Query** để làm sạch kiểu và khoảng trắng; chỉ thay đổi khóa sau khi được chủ sở hữu mã xác nhận. Nếu **UPPER/TRIM** làm hai mã khác nhau thành một mã trùng, cần giải quyết **va chạm** chứ không im lặng giữ một dòng.

### 5.6. Không kết luận kiểm tra khóa bằng COUNTBLANK duy nhất

Một cột có 4 dòng với 4 mã khác nhau nhưng một mã là trống có thể có **DISTINCTCOUNT bằng COUNTROWS** trong một số cách đếm mà vẫn không hợp lệ. Vì vậy phải kiểm tra **cả uniqueness và blank**; không chỉ nhìn số lượng khóa phân biệt.

Tương tự, một dòng có store_id không trống vẫn có thể **không tồn tại trong bảng chiều**. Đó là bài kiểm tra khóa ngoại ở mục 6.

## 6. Kiểm tra khóa ngoại: mỗi giao dịch có ánh xạ tới đúng một dòng chiều?

Kiểm tra uniqueness ở DimStore và DimProduct **chưa đủ**. Còn phải kiểm tra từng mã ở FactSales.

### 6.1. Kiểm tra store_id trong fact bằng COUNTIF

Thêm cột **store_lookup_count** vào Excel Table FactSales:

~~~excel
=COUNTIF(DimStore[store_id];[@store_id])
~~~

Với 12 dòng chuẩn, mọi kết quả phải bằng **1** vì:

- T01/T04/T05/T08/T11 mang S01 và DimStore có đúng một S01.
- T02/T06/T09 mang S02 và DimStore có đúng một S02.
- T03/T07/T10/T12 mang S03 và DimStore có đúng một S03.
- S04 có trong chiều nhưng không xuất hiện ở fact: **không phải lỗi**.

Diễn giải:

| Kết quả COUNTIF | Ý nghĩa khi kiểm tra khóa ngoại |
|---:|---|
| 1 | Có đúng một bản ghi tra cứu, đạt về mặt cardinality |
| 0 | Không tìm được mã trong bảng chiều, **orphan** hoặc thiếu mã |
| Lớn hơn 1 | Bảng chiều còn khóa trùng, chưa thể ánh xạ một–một từ fact sang chiều |

Có thể tạo nhãn trạng thái:

~~~excel
=IF(
    [@store_id]="";
    "MISSING_STORE_KEY";
    IF(
        COUNTIF(DimStore[store_id];[@store_id])=1;
        "OK";
        "STORE_LOOKUP_ERROR"
    )
)
~~~

Công thức này kiểm tra **số bản ghi phù hợp**. Nó không xác minh rằng tên/miền của một mã đã đúng về mặt nghiệp vụ.

### 6.2. Kiểm tra product_id

Cột kiểm tra tương tự trong FactSales:

~~~excel
=COUNTIF(DimProduct[product_id];[@product_id])
~~~

Từng dòng chuẩn có kết quả **1**. Nếu một dòng chứa **P99** không có trong DimProduct, giá trị bằng **0**.

### 6.3. Thử lỗi độc lập: thêm T13 có store_id không tồn tại

**Đây là tình huống giả định riêng; không được giữ T13 trong bảng chuẩn khi tính đáp án 4.600.000 VND.**

Giả sử nguồn mới có một dòng:

| sale_id | order_date | store_id | product_id | quantity | net_amount_vnd | status |
|---|---|---|---|---:|---:|---|
| T13 | 16/06/2026 | S99 | P02 | 1 | 250.000 | COMPLETED |

Dòng T13 có:

- sale_id hợp lệ, không trùng.
- product_id = P02 **đã có** trong DimProduct.
- store_id = S99 **không có** trong DimStore.

Khi kiểm tra:

~~~text
COUNTIF(DimStore[store_id];"S99") = 0
COUNTIF(DimProduct[product_id];"P02") = 1
~~~

Tổng fact theo điều kiện COMPLETED lúc này là:

~~~text
4.600.000 + 250.000 = 4.850.000 VND
Số đơn COMPLETED = 10 + 1 = 11
~~~

Nhưng các **cửa hàng đã biết** S01/S02/S03/S04 vẫn chỉ cộng được **4.600.000 VND** nếu phân nhóm hoàn toàn theo các nhãn hợp lệ trong DimStore. **250.000 VND** của S99 cần được xử lý theo chính sách dữ liệu chưa ánh xạ; tùy cách hiển thị Pivot/Data Model, nó có thể hiện dưới nhãn trống/không xác định hoặc tạo chênh lệch giữa tổng và các nhóm đang được xem.

**Không “chữa” lỗi bằng cách gán S99 vào S01 theo suy đoán.** Cần xác minh:

- S99 có phải cửa hàng mới chưa cập nhật danh mục?
- S99 là lỗi mã hoặc lỗi nạp?
- Có cửa hàng bị đổi mã mà chưa có ánh xạ?
- Dòng giao dịch cần bị cách ly hay có thành viên **UNKNOWN** được quản trị riêng?

Việc dùng một dòng chiều **UNKNOWN** có thể là chính sách hợp lệ trong vài mô hình, nhưng phải có **mã kỹ thuật thống nhất, theo dõi số bản ghi, cảnh báo chất lượng và chấp thuận của chủ dữ liệu**. Không thay mọi mã lỗi thành UNKNOWN mà không giữ mã gốc để truy vết.

### 6.4. Thử lỗi độc lập: product_id không tồn tại

Giữ **bộ 12 dòng chuẩn**, không thêm T13, và giả sử một dòng T14 có mã sản phẩm **P99**. Phép kiểm tra khóa ngoại sẽ trả 0 cho P99. Điều này có thể làm bảng phân tích theo **category** bị thiếu nhóm, dù phân tích theo cửa hàng vẫn có mã hợp lệ.

**Hai phép thử T13 và T14 là hai ca độc lập.** Không cộng dồn giao dịch từ các ca lỗi vào bộ chuẩn hoặc lấy kết quả của ca này làm đáp án của ca kia.

### 6.5. Khác biệt giữa “không có bán hàng” và “không ánh xạ”

S04 có trong DimStore nhưng không có giao dịch: **không phải orphan**. Nó là một thành viên chiều hợp lệ **chưa phát sinh giao dịch** trong kỳ.

Ngược lại, S99 có giao dịch nhưng không có trong DimStore: đó là **orphan foreign key**, cần xử lý.

| Trường hợp | Có trong DimStore? | Có trong FactSales? | Ý nghĩa |
|---|---|---|---|
| S01 | Có | Có | Ánh xạ hợp lệ |
| S04 | Có | Không | Cửa hàng chưa có đơn |
| S99 | Không | Có trong ca lỗi | Khóa ngoại không ánh xạ |
| Khóa trống ở fact | Không định danh | Có thể có | Thiếu khóa cần xử lý |

Không tạo thêm quan hệ sai hoặc loại cửa hàng S04 chỉ vì giá trị KPI của nó đang trống.

## 7. Kiểm tra bằng Power Query trước khi nạp vào Data Model

**Power Query** phù hợp để tự động hóa kiểm tra khóa, loại bỏ nhiễu định dạng theo quy tắc và xuất các bảng lỗi cho người vận hành. Các thao tác dưới dùng **cùng ba bảng của ví dụ**; không cần tạo thêm tệp trên đĩa.

### 7.1. Nạp ba bảng từ Excel

Trong Excel có khả năng Power Query/Data Model phù hợp:

1. Chọn từng Excel Table và dùng **Data → From Table/Range**.
2. Tạo ba query **DimStore**, **DimProduct**, **FactSales**.
3. Đặt kiểu:
   - store_id, product_id, sale_id, tên và nhóm: **Text**;
   - order_date: **Date** (hoặc chuẩn hóa timestamp về Date đúng vai trò ngày trước khi nối lịch);
   - quantity, net_amount_vnd: kiểu số phù hợp.
4. Kiểm tra trạng thái theo danh mục đã phê duyệt.
5. Chỉ nạp các bảng vào **Data Model** sau khi các kiểm tra khóa quan trọng đạt yêu cầu.

**Không dựa vào thao tác đổi kiểu tự động** nếu nguồn chứa mã “001”, “01” hoặc ngày dd/MM và MM/dd lẫn lộn. Việc chuyển kiểu sai có thể gây **mất số 0 đầu** hoặc gán sai tháng.

### 7.2. Kiểm tra trùng khóa chiều bằng Group By

Giao diện Power Query:

1. Chọn query DimStore.
2. Dùng **Group By** theo **store_id**.
3. Tạo trường **key_count = Count Rows**.
4. Lọc các nhóm có **key_count > 1**.
5. Kiểm tra các trường hợp store_id trống hoặc chỉ có khoảng trắng **riêng**, không chỉ dựa vào Group By.

Với DimStore chuẩn, bảng lỗi duplicate **không có dòng**.

Một đoạn M minh họa trên query nguồn DimStore đã có kiểu Text:

~~~powerquery
let
    Counts = Table.Group(
        DimStore,
        {"store_id"},
        {{"key_count", each Table.RowCount(_), Int64.Type}}
    ),
    DuplicateKeys = Table.SelectRows(
        Counts,
        each [key_count] > 1
    )
in
    DuplicateKeys
~~~

**Không xóa tất cả bản ghi trùng tự động.** Nếu S02 lặp vì một bản là lịch sử miền cũ, cần thiết kế mô hình lịch sử thích hợp thay vì giữ ngẫu nhiên một bản.

### 7.3. Kiểm tra khóa ngoại không khớp bằng Left Anti Join

Trong Power Query, dùng:

1. Chọn **FactSales** làm bảng trái.
2. **Merge Queries** với DimStore theo cặp **store_id**.
3. Chọn kiểu **Left Anti** (giữ dòng bên trái không khớp bên phải).
4. Đưa những dòng kết quả vào một query kiểm tra, ví dụ **UnmatchedStoreKeys**.
5. Trích sale_id, store_id và giá trị để chủ dữ liệu kiểm tra.

M code minh họa:

~~~powerquery
let
    Orphans = Table.NestedJoin(
        FactSales,
        {"store_id"},
        DimStore,
        {"store_id"},
        "matched_store",
        JoinKind.LeftAnti
    ),
    Result = Table.SelectColumns(
        Orphans,
        {"sale_id", "store_id", "net_amount_vnd"}
    )
in
    Result
~~~

Với bộ chuẩn: **0 dòng**. Nếu chèn ca lỗi T13: trả **T13, S99, 250.000 VND**.

Làm tương tự cho product_id:

~~~powerquery
let
    Orphans = Table.NestedJoin(
        FactSales,
        {"product_id"},
        DimProduct,
        {"product_id"},
        "matched_product",
        JoinKind.LeftAnti
    ),
    Result = Table.SelectColumns(
        Orphans,
        {"sale_id", "product_id"}
    )
in
    Result
~~~

Với bộ chuẩn cũng phải trả **0 dòng**.

### 7.4. Chống lỗi khoảng trắng và va chạm sau chuẩn hóa

Nếu chính sách mã cho phép bỏ khoảng trắng đầu/cuối và viết hoa:

~~~powerquery
= Table.TransformColumns(
    DimStore,
    {{"store_id", each
        if _ = null then null else Text.Upper(Text.Trim(_)),
        type text}}
)
~~~

Đây chỉ là **minh họa kỹ thuật**. Trước khi áp vào nguồn, phải xác nhận quy tắc mã; sau khi chuẩn hóa, **chạy lại kiểm tra trùng khóa** vì hai mã khác nhau trước đó có thể trở thành cùng mã.

Đặc biệt:

- Không tự dùng Text.Upper cho các mã mà chữ hoa/thường có ý nghĩa phân biệt theo hợp đồng dữ liệu.
- Không tự chuyển “001” thành số 1 nếu mã là Text.
- Không xóa mã lạ trước khi ghi log.
- Không chạy mỗi phía một quy tắc khác nhau; khóa fact và khóa dim phải được chuẩn hóa **nhất quán**.

### 7.5. Lưu bảng lỗi riêng trong quy trình báo cáo

Có thể lập các query kiểm tra như:

| Query kiểm tra | Điều kiện lỗi | Kỳ vọng bộ chuẩn |
|---|---|---:|
| DuplicateStoreKeys | DimStore có count(store_id) > 1 | 0 |
| BlankStoreKeys | store_id ở DimStore trống/sai định dạng | 0 |
| DuplicateProductKeys | DimProduct có khóa trùng | 0 |
| BlankProductKeys | product_id ở DimProduct trống | 0 |
| DuplicateSaleIds | FactSales có sale_id trùng | 0 |
| UnmatchedStoreKeys | FactSales store_id không có ở DimStore | 0 |
| UnmatchedProductKeys | FactSales product_id không có ở DimProduct | 0 |
| MissingFactKeys | FactSales thiếu mã cửa hàng/sản phẩm | 0 |

Với dữ liệu thật, thiết lập **ngưỡng cảnh báo và trách nhiệm xử lý**. Ví dụ một query lỗi còn ba dòng không có nghĩa phải chấp nhận vì “ít”; nếu KPI trọng yếu yêu cầu toàn vẹn 100%, phải xử lý trước khi xuất báo cáo.

## 8. Thử tình huống trùng khóa làm nhân dòng khi Merge

Xét **một ca lỗi riêng**, giữ FactSales chuẩn 12 dòng nhưng làm DimStore có **hai dòng S02**:

~~~text
S02 | Hải Phòng          | Bắc
S02 | Hải Phòng - bản 2  | Bắc
~~~

Tổng số dòng DimStore tăng từ **4 lên 5**, nhưng số mã store_id phân biệt vẫn là **4**.

### 8.1. Power Pivot sẽ gặp vấn đề gì?

Khi dùng **DimStore[store_id]** làm phía tra cứu có yêu cầu duy nhất, hệ thống sẽ không thể thiết lập quan hệ chuẩn theo cột chứa hai dòng S02 nếu tính duy nhất không đạt. Đây là dấu hiệu cần sửa **nguồn/thiết kế dimension**, không phải lý do dùng một cột ngẫu nhiên khác để lách.

### 8.2. Merge trực tiếp trong Power Query có thể tạo lỗi gì?

Nếu ghép FactSales với DimStore theo store_id rồi **mở rộng (expand)** các dòng matched:

- Các đơn S01 vẫn có một dòng.
- Các đơn S03 vẫn có một dòng.
- **Ba đơn S02** (T02, T06, T09) sẽ khớp **hai bản ghi** mỗi đơn và bị nhân đôi khi expand.

Nếu giữ nguyên các dòng sau Merge và cộng doanh thu COMPLETED:

~~~text
Giá trị S02 bị nhân thêm = 1.200.000 VND
Tổng sai sau Merge = 4.600.000 + 1.200.000
                   = 5.800.000 VND

Số dòng sau Merge = 12 + 3 = 15
Số dòng COMPLETED sau Merge = 10 + 3 = 13
~~~

Đây là ví dụ về việc **JOIN sai cardinality làm tăng số**, không phải lỗi của phép SUM. Nếu chỉ kiểm tra báo cáo đã Merge mà không đối soát fact gốc, lỗi có thể đi vào dashboard.

### 8.3. Cách xử lý đúng

1. Xác định hai dòng S02 là **bản sao nhập lặp**, **hai phiên bản lịch sử**, hay **hai thực thể khác nhau bị trùng mã**.
2. Nếu chỉ là bản sao thực sự: xác minh bản ghi giữ lại theo quy tắc được duyệt rồi làm sạch nguồn.
3. Nếu là lịch sử: thiết kế dimension có phiên bản và khóa thay thế phù hợp (mục 14), không xóa lịch sử tùy tiện.
4. Nếu là hai thực thể: sửa hệ thống định danh để không dùng cùng khóa cho hai cửa hàng.
5. Chạy lại kiểm tra unique, anti-join và tổng tiền trước khi đưa vào Data Model.

**Không dùng DISTINCT/Remove Duplicates như một cách chữa chung** nếu chưa hiểu vì sao hai dòng cùng mã xuất hiện.

## 9. Tạo quan hệ trong Power Pivot/Data Model

Khi hai bảng chiều đã đạt uniqueness và fact đã qua kiểm tra khóa ngoại, hãy tạo quan hệ.

### 9.1. Nạp vào Data Model

Tùy phiên bản Excel và nền tảng được hỗ trợ, có thể nạp các Excel Table/query qua tùy chọn **Add this data to the Data Model** hoặc vào cửa sổ **Power Pivot**. Đường dẫn menu và khả năng sử dụng Power Pivot khác nhau theo phiên bản, giấy phép và hệ điều hành.

Yêu cầu cốt lõi: cả **DimStore, DimProduct, FactSales** đều hiện diện trong **cùng Data Model**, không chỉ tồn tại trên các worksheet độc lập.

### 9.2. Chọn chính xác cặp khóa

Hai quan hệ cần tạo:

~~~text
DimStore[store_id]    (1) ─── (*) FactSales[store_id]

DimProduct[product_id] (1) ─── (*) FactSales[product_id]
~~~

Trong nhiều giao diện của Power Pivot, có thể tạo qua **Diagram View** bằng cách liên kết cột khóa giữa hai bảng hoặc qua cửa sổ quản lý quan hệ. Hãy kiểm tra chiều nào là phía unique và xác nhận đúng cặp cột, không chỉ kiểm tra tên bảng.

### 9.3. Không dùng nhầm tên hiển thị làm khóa

Không dùng:

~~~text
DimStore[store_name] → FactSales[store_id]
~~~

vì hai cột khác ngữ nghĩa. Cũng không nên xây một trường **store_name** trong fact rồi nối với tên cửa hàng, vì tên có thể đổi hoặc trùng.

Trong một mô hình có DimStore và DimProduct, để **hai bảng chiều lọc cùng FactSales** là cấu trúc rõ ràng hơn việc nối DimStore trực tiếp sang DimProduct theo các mã không liên quan.

### 9.4. Hướng lọc cần hiểu đúng

Trong một mô hình sao Power Pivot thông dụng, khi dùng trường **region** từ DimStore hoặc **category** từ DimProduct trong PivotTable, bộ lọc trên dimension có thể giới hạn các dòng FactSales khớp khóa và làm measure đổi theo nhóm.

Ví dụ:

~~~text
Chọn region = Bắc
→ store_id hợp lệ: S01, S02
→ FactSales có mã S01/S02
→ Giá trị đơn COMPLETED = 1.300.000 + 1.200.000
                         = 2.500.000 VND
~~~

Không mặc định rằng chiều lọc có thể lan ngược từ fact sang mọi dimension hoặc tự tạo quan hệ nhiều–nhiều trong mọi phiên bản. Nếu có nhu cầu mô hình phức tạp, cần xem xét thiết kế Data Model, bảng trung gian hoặc nền tảng phù hợp.

### 9.5. Những kiểm tra ngay sau khi tạo quan hệ

- Các quan hệ hiển thị đúng **DimStore → FactSales** và **DimProduct → FactSales**.
- Cặp cột đúng kiểu dữ liệu.
- Không có cảnh báo uniqueness của phía chiều.
- PivotTable chọn S01/S02/S03 cho ra giá trị đúng.
- Chọn **region = Bắc** cho kết quả 2.500.000 VND.
- Chọn **category = Thiết bị** cho kết quả 2.500.000 VND.
- Khi áp đồng thời region và category, giá trị phải là giao hai điều kiện, không phải tổng hai nhóm.
- Khi có ca lỗi T13, cảnh báo/giải thích rõ phần chưa ánh xạ thay vì lặng lẽ bỏ qua.

### 9.6. Các quan hệ với bảng ngày nếu cần phân tích theo thời gian

Một Data Model thực tế thường có **DimDate[Date]** được định danh bằng từng ngày duy nhất, nối với **FactSales[order_date]** khi cả hai có cùng kiểu và cùng quy ước ngày.

Đối với tháng, nên đặt cột **YearMonth** và **MonthStart** ở DimDate để phân nhóm theo cả năm và tháng. **Không nối chỉ theo MonthNumber** (1–12), vì tháng 1 của nhiều năm không phải cùng một kỳ báo cáo.

Nếu order_date chứa timestamp có giờ còn DimDate chỉ chứa ngày 00:00, phải tạo cột **ngày nghiệp vụ** đã chuẩn hóa trước khi nối. Không dựa vào việc Excel hiển thị cùng “03/04/2026” để kết luận hai giá trị ngày–giờ bằng nhau.

## 10. Xác nhận quan hệ bằng measure DAX và PivotTable

Sau khi tạo hai quan hệ, bước kế tiếp là chứng minh **các phép lọc qua dimension thực sự cho kết quả đúng**.

### 10.1. Measure DAX cho giá trị đơn đủ điều kiện

Trong Power Pivot, định nghĩa measure (tên và cú pháp nhập tùy giao diện) theo ý tưởng:

~~~dax
NetSales :=
    CALCULATE(
        SUM(FactSales[net_amount_vnd]),
        FactSales[status] = "COMPLETED"
    )
~~~

Measure này cộng tiền trên các dòng FactSales thuộc ngữ cảnh lọc hiện tại **và** đáp ứng status COMPLETED.

**Lưu ý về cú pháp:** Ví dụ DAX dùng **dấu phẩy** phân tách đối số theo cú pháp thông dụng. Một số cấu hình Excel dùng dấu chấm phẩy. Tên measure có thể được đặt ở ô tên riêng và phần công thức bắt đầu bằng dấu bằng tùy giao diện. Điều quan trọng là giữ đúng biểu thức **CALCULATE(SUM(...), điều kiện status)**.

### 10.2. Measure số đơn

Với grain bài là **một dòng/sale_id**:

~~~dax
EligibleOrders :=
    CALCULATE(
        DISTINCTCOUNT(FactSales[sale_id]),
        FactSales[status] = "COMPLETED"
    )
~~~

Kết quả toàn kỳ là **10**.

Trong bộ dữ liệu đã kiểm tra duy nhất sale_id, ta cũng có thể dùng:

~~~dax
EligibleRows :=
    CALCULATE(
        COUNTROWS(FactSales),
        FactSales[status] = "COMPLETED"
    )
~~~

Hai measure cùng cho **10** vì một đơn có một dòng.

**Quan trọng:** Không lấy DISTINCTCOUNT để che giấu lỗi fact bị nhân dòng. Nếu sale_id trùng do lỗi JOIN, DISTINCTCOUNT có thể vẫn bằng 10 trong khi SUM(net_amount_vnd) đã bị nhân đôi. Phải kiểm tra grain và dòng trùng **ở nguồn**.

### 10.3. Measure số lượng và giá trị bình quân

~~~dax
EligibleQuantity :=
    CALCULATE(
        SUM(FactSales[quantity]),
        FactSales[status] = "COMPLETED"
    )
~~~

~~~dax
AOV :=
    DIVIDE([NetSales], [EligibleOrders])
~~~

Kết quả toàn kỳ:

~~~text
NetSales          = 4.600.000 VND
EligibleOrders    = 10
EligibleQuantity  = 18
AOV               = 4.600.000 / 10
                  = 460.000 VND/đơn
~~~

DAX **DIVIDE** xử lý mẫu số bằng 0 theo cơ chế của hàm; với nhóm không có đơn, thường nên hiển thị **Blank/N/A** cho AOV thay vì khẳng định AOV = 0.

### 10.4. Thêm trường bảng chiều vào PivotTable

Tạo PivotTable từ **This Workbook Data Model**. Ví dụ:

- **Rows:** DimStore[store_name].
- **Values:** [NetSales], [EligibleOrders], [EligibleQuantity].
- Có thể thêm **Slicer:** DimStore[region].

Kết quả kỳ vọng:

| Cửa hàng | Giá trị COMPLETED (VND) | Số đơn | Số lượng |
|---|---:|---:|---:|
| Hà Nội 1 | 1.300.000 | 4 | 7 |
| Hải Phòng | 1.200.000 | 3 | 6 |
| TP. Hồ Chí Minh | 2.100.000 | 3 | 5 |
| Đà Nẵng | 0 hoặc trống tùy hiển thị | 0 hoặc trống | 0 hoặc trống |
| **Grand Total** | **4.600.000** | **10** | **18** |

Một bảng chiều có S04 nhưng không phát sinh fact có thể **không hiển thị S04** khi PivotTable chỉ liệt kê mục có dữ liệu. Nếu muốn hiển thị thành viên không có giao dịch, hãy kiểm tra tùy chọn hiển thị mục không có dữ liệu và cách measure xử lý BLANK; **không tạo dòng giao dịch giả bằng 0 chỉ để thấy S04**.

### 10.5. Thử lọc theo miền

Chọn **Bắc**:

~~~text
S01 + S02 = 1.300.000 + 1.200.000
          = 2.500.000 VND

Số đơn = 4 + 3 = 7
Số lượng = 7 + 6 = 13
~~~

Chọn **Nam**:

~~~text
S03 = 2.100.000 VND
Số đơn = 3
Số lượng = 5
~~~

Chọn **Trung**:

~~~text
S04 không có đơn trong bộ mẫu
NetSales = BLANK hoặc 0 theo quy ước hiển thị
EligibleOrders = BLANK hoặc 0
~~~

Nếu chọn Bắc mà vẫn thấy **4.600.000 VND**, cần kiểm tra **quan hệ DimStore–FactSales**, vị trí trường region và liệu measure có cố ý xóa filter hay không.

### 10.6. Thử lọc theo sản phẩm

PivotTable với Rows = DimProduct[product_name]:

| Sản phẩm | NetSales (VND) | EligibleOrders | EligibleQuantity |
|---|---:|---:|---:|
| Phụ kiện A | 900.000 | 3 | 9 |
| Phụ kiện B | 1.200.000 | 3 | 4 |
| Thiết bị C | 2.500.000 | 4 | 5 |
| **Tổng** | **4.600.000** | **10** | **18** |

Nếu lọc **category = Phụ kiện**, kết quả là **2.100.000 VND / 6 đơn / 13 đơn vị sản phẩm**. Nếu lọc **category = Thiết bị**, kết quả là **2.500.000 VND / 4 đơn / 5 đơn vị**.

### 10.7. Thử giao hai bộ lọc

Chọn đồng thời:

~~~text
DimStore[region] = "Bắc"
DimProduct[category] = "Phụ kiện"
~~~

Các đơn COMPLETED khớp: **T01, T02, T05, T09, T11**.

~~~text
Tiền = 200.000 + 300.000 + 300.000 + 400.000 + 300.000
     = 1.500.000 VND

Số đơn = 5
Số lượng = 2 + 1 + 3 + 4 + 1
         = 11
~~~

Điều này kiểm tra rằng **hai dimension cùng lọc vào FactSales** theo quan hệ đúng. Kết quả không phải tổng “Bắc 2.500.000 + Phụ kiện 2.100.000” vì hai tập chồng lấn và phép lọc ở đây là **giao (AND)**.

### 10.8. Hành vi status filter cần có chủ đích

Measure NetSales ở trên **cố định status = COMPLETED**. Nếu người dùng tạo slicer status rồi chọn CANCELLED, cần hiểu rằng filter trong CALCULATE có thể **thay thế filter cùng cột** theo ngữ cảnh DAX; measure không nhất thiết đổi thành “giá trị CANCELLED”.

Trong báo cáo, nên đặt tên **NetSales – chỉ COMPLETED**, tránh gắn slicer trạng thái không có ý nghĩa với measure đó. Nếu mục tiêu là báo cáo so sánh trạng thái, tạo các measure phù hợp hoặc measure dựa trên trạng thái được người dùng chọn và kiểm thử rõ.

## 11. DAX để phát hiện lỗi khóa sau khi nạp mô hình

Các kiểm tra chính nên thực hiện **trước** tạo quan hệ. Khi mô hình đã tồn tại, DAX có thể bổ trợ để giám sát.

### 11.1. Kiểm tra số dòng và số khóa phân biệt

Measure minh họa:

~~~dax
StoreRows := COUNTROWS(DimStore)
~~~

~~~dax
DistinctStoreKeys := DISTINCTCOUNT(DimStore[store_id])
~~~

Với DimStore chuẩn:

~~~text
StoreRows = 4
DistinctStoreKeys = 4
~~~

Với tình huống S02 lặp hai dòng:

~~~text
StoreRows = 5
DistinctStoreKeys = 4
~~~

Kết quả khác nhau là dấu hiệu cần tìm khóa trùng, nhưng **hai con số bằng nhau không đủ để xác minh khóa không trống**. Cần kiểm tra BLANK/chuỗi rỗng riêng và xác nhận khóa đúng về ngữ nghĩa.

Kiểm tra tương tự cho DimProduct:

~~~dax
ProductRows := COUNTROWS(DimProduct)
DistinctProductKeys := DISTINCTCOUNT(DimProduct[product_id])
~~~

Trong bộ chuẩn: **3 và 3**.

### 11.2. Kiểm tra grain fact

~~~dax
FactRows := COUNTROWS(FactSales)
DistinctSaleIds := DISTINCTCOUNT(FactSales[sale_id])
~~~

Với bảng chuẩn:

~~~text
FactRows = 12
DistinctSaleIds = 12
~~~

Nếu FactRows > DistinctSaleIds, có thể có nhiều dòng cùng sale_id. Cần **xác định grain thực tế trước khi gọi đó là lỗi**. Một fact dòng mặt hàng có thể cho phép sale_id lặp và phải có khóa riêng cho từng dòng hàng.

### 11.3. Kiểm tra RELATED từ bảng fact

Khi quan hệ **DimStore[store_id] → FactSales[store_id]** đã tạo đúng, có thể dùng **calculated column** trong FactSales để lấy thuộc tính tương ứng:

~~~dax
=RELATED(DimStore[region])
~~~

Trong 12 dòng chuẩn, T01 nhận **Bắc**, T03 nhận **Nam**, v.v.

Một cột kiểm tra minh họa có thể xét trường khóa chiều liên kết:

~~~dax
=IF(
    ISBLANK(RELATED(DimStore[store_id])),
    "UNMATCHED",
    "OK"
)
~~~

Với mô hình và cột khóa hợp lệ, các dòng chuẩn phải được đánh dấu **OK**. Nếu có khóa ngoại không khớp trong một mô hình cho phép giữ bản ghi chưa ánh xạ, RELATED có thể trả BLANK.

**Giới hạn:** Kiểm tra bằng RELATED chỉ phù hợp **sau khi quan hệ đã tồn tại** và có đường nối hợp lệ. Nó không thay thế kiểm tra **Left Anti Join** trước khi nạp. Không dùng trường tên có thể trống hợp lệ để kết luận chắc chắn khóa không khớp; hãy kiểm tra trường khóa và dữ liệu nguồn.

### 11.4. Kiểm tra tiền chưa phân bổ theo chiều

Một phép đối soát quan trọng:

~~~text
Tổng NetSales từ FactSales
đối chiếu
Tổng NetSales của các thành viên DimStore đã nhận diện
~~~

Trong bộ chuẩn, cả hai phải là **4.600.000 VND** khi dùng cùng status và kỳ.

Trong ca T13 (S99, 250.000 VND):

- Tổng fact đã lọc COMPLETED: **4.850.000 VND**.
- Các cửa hàng đã nhận diện S01/S02/S03/S04: **4.600.000 VND**.
- Phần chưa ánh xạ theo cửa hàng: **250.000 VND**.

Một số cách hiển thị có thể xuất hiện nhãn **(Blank)** cho phần này. Không được chỉ xóa nhãn (Blank) khỏi PivotTable rồi tuyên bố báo cáo “đã sạch”; cần sửa khóa hoặc theo dõi ngoại lệ theo quy trình.

### 11.5. Kiểm tra khi người dùng đổi bộ lọc

Bất kỳ measure kiểm tra nào cũng cần biết **ngữ cảnh lọc**. Một DistinctStoreKeys đưa vào PivotTable đã lọc miền Bắc sẽ đếm khóa **trong miền Bắc**, không phải tổng bốn mã toàn công ty. Vì vậy:

- Đánh giá uniqueness ở tầng nguồn/Power Query không phụ thuộc slicer của báo cáo.
- Nếu dùng measure DAX làm giám sát, phải quy định rõ filter context.
- Không so một số “toàn công ty” với một số đã bị lọc theo trang.

## 12. Chẩn đoán các triệu chứng thường gặp trong Power Pivot

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Không tạo được quan hệ DimStore–FactSales | Cột phía 1 trùng, sai kiểu hoặc chọn sai cột | Group By store_id; đối chiếu kiểu; xác nhận cặp cột |
| Lọc region không đổi giá trị | Quan hệ thiếu/sai hoặc measure bỏ qua filter | Kiểm tra Diagram View; thử riêng S01, S02, S03 |
| Có nhóm (Blank) khi nhóm theo cửa hàng | store_id ở fact thiếu/không khớp hoặc chiều có thuộc tính trống | Left Anti Join; kiểm tra blank key và thuộc tính |
| Tổng theo cửa hàng nhỏ hơn tổng fact | Có giao dịch chưa ánh xạ bị bỏ khỏi nhóm hiển thị | Đối chiếu orphan value theo khóa |
| Tổng tăng sau Merge | Một khóa chiều khớp nhiều dòng và bị expand | Kiểm tra key_count; row count trước/sau JOIN |
| Một giao dịch có hai dòng | Grain fact không đúng giả định, lịch sử hoặc dữ liệu dòng hàng | Kiểm tra sale_id, order_line_id và trạng thái |
| Bảng Product có đúng nhưng lọc Category sai | DimProduct nối nhầm hoặc category bị gán sai | Kiểm tra quan hệ và dữ liệu thuộc tính |
| Giá trị tháng lệch sau nối DimDate | Khác kiểu Date/DateTime hoặc kỳ theo sai múi giờ | Kiểm tra vai trò ngày và chuyển kiểu trước nối |
| S04 không xuất hiện | Pivot chỉ hiển thị thành viên có dữ liệu | Kiểm tra tùy chọn hiện mục không có dữ liệu; không tạo fact giả |
| AOV thay đổi bất thường | Tử số/mẫu số khác phạm vi hoặc fact bị nhân bản | Đối soát NetSales, EligibleOrders và grain |

### 12.1. Một trình tự điều tra gọn

1. **Xác định KPI đang sai ở mức nào:** toàn bộ, từng cửa hàng, theo nhóm sản phẩm hay theo tháng?
2. **Kiểm tra grain và số dòng fact** trước/sau mọi bước merge.
3. **Kiểm tra uniqueness của phía bảng chiều.**
4. **Kiểm tra orphan** của fact theo từng FK.
5. **Kiểm tra quan hệ thực tế** trong Data Model.
6. **Thử một lọc đơn giản** có đáp án, chẳng hạn store_id = S01.
7. **Thử giao hai dimension** (Bắc ∩ Phụ kiện).
8. **Kiểm tra measure DAX, filter context và trạng thái đủ điều kiện.**
9. **Đối soát tổng** rồi mới giao dashboard cho người dùng.

Trình tự này giúp tránh tốn công chỉnh màu, nhãn hoặc PivotTable khi lỗi nằm ở mô hình dữ liệu.

## 13. Khóa tự nhiên, khóa thay thế và dữ liệu chiều có lịch sử

### 13.1. Khi một store_id có nhiều dòng lịch sử

Giả sử cửa hàng S02 chuyển miền từ Bắc sang Trung vào một ngày có hiệu lực, và doanh nghiệp muốn giữ **lịch sử miền tại thời điểm giao dịch**.

Một bảng chiều lịch sử có thể như sau:

| store_sk | store_id | region | valid_from | valid_to_exclusive |
|---:|---|---|---|---|
| 201 | S02 | Bắc | 01/01/2025 | 01/06/2026 |
| 202 | S02 | Trung | 01/06/2026 | 01/01/9999 |

Ở đây:

- **store_id = S02 xuất hiện hai lần là hợp lệ về mặt lịch sử**, nhưng **không còn duy nhất**.
- **store_sk** mới là khóa duy nhất từng phiên bản.
- Fact phải trỏ đến **đúng store_sk** được xác định theo thời điểm giao dịch, chẳng hạn các đơn trước 01/06 dùng 201, các đơn từ 01/06 dùng 202, nếu đó là quy tắc đã duyệt.

Khi đó quan hệ chuẩn có thể là:

~~~text
DimStoreHistory[store_sk] (1) → (*) FactSales[store_sk]
~~~

**Không cố tạo quan hệ 1:* bằng store_id** nếu DimStoreHistory cố ý chứa nhiều phiên bản cho cùng store_id.

### 13.2. Tránh xóa lịch sử để đạt UNIQUE

Nếu chỉ xóa dòng S02 cũ, báo cáo quá khứ có thể bị gán sang miền hiện tại. Ngược lại, nếu giữ cả hai dòng S02 trong một bảng tra cứu hiện hành mà không đổi mô hình, quan hệ sẽ không bảo đảm một dòng chiều cho mỗi mã.

Giải pháp tùy câu hỏi nghiệp vụ:

- **Báo cáo theo thuộc tính hiện tại:** Có thể tạo một DimStoreCurrent chỉ gồm phiên bản hiện hành, với store_id duy nhất.
- **Báo cáo lịch sử tại thời điểm giao dịch:** Dùng dimension SCD Type 2 có store_sk và ánh xạ giao dịch theo khoảng hiệu lực.
- **Báo cáo song song hiện tại và lịch sử:** Có thể cần các vai trò/thuộc tính riêng, mô hình được kiểm thử kỹ để tránh lọc mơ hồ.

### 13.3. Kiểm tra thời gian hiệu lực

Với bảng lịch sử, ngoài uniqueness của store_sk cần kiểm tra:

- **Không có khoảng hiệu lực chồng lấn** cho cùng store_id nếu quy tắc chỉ cho một phiên bản tại một thời điểm.
- Có chính sách cho khoảng trống thời gian.
- valid_from và valid_to dùng cùng quy ước múi giờ, ranh giới nửa mở.
- Fact có cách tìm đúng phiên bản tại thời điểm giao dịch.
- Có trách nhiệm sửa khi nguồn gửi thay đổi lịch sử muộn.

**Power Pivot relationship theo cột khóa không tự thực hiện phép nối theo khoảng thời gian hiệu lực**. Việc ánh xạ store_sk theo ngày cần được thực hiện ở tầng chuẩn bị/mô hình dữ liệu trước khi tạo quan hệ.

## 14. Kiểm tra theo lớp: từ nguồn đến báo cáo

Một quy trình nhiều lớp giúp người học phân biệt vị trí lỗi:

~~~mermaid
flowchart TD
    A["Nguồn: danh mục cửa hàng, sản phẩm, giao dịch"] --> B["Power Query: kiểu, chuẩn hóa, grain"]
    B --> C{"Khóa chiều duy nhất và không trống?"}
    C -->|Không| X["Cách ly lỗi, xác minh mã hoặc mô hình lịch sử"]
    C -->|Có| D{"Mỗi FK của fact khớp một dòng chiều?"}
    D -->|Không| Y["Orphan report và quy tắc xử lý"]
    D -->|Có| E["Data Model: 1:* relationships"]
    E --> F["DAX measures: COMPLETED only"]
    F --> G["PivotTable: store, region, product, category"]
    G --> H{"Tổng/chi tiết khớp kỳ vọng?"}
    H -->|Không| I["Kiểm tra JOIN, quan hệ, filter context, trạng thái"]
    H -->|Có| J["Sẵn sàng đưa vào dashboard và theo dõi refresh"]
~~~

### 14.1. Kiểm tra nguồn

- Có đủ bản ghi theo mốc dữ liệu được xác minh.
- Khóa định danh không thiếu và không bị tái sử dụng sai nghĩa.
- Số tiền, ngày và trạng thái được chuẩn hóa theo hợp đồng nghiệp vụ.
- Không nhập thêm dòng tổng vào fact.

### 14.2. Kiểm tra biến đổi

- Row count trước và sau làm sạch có đối soát.
- Mọi bước Remove Duplicates hoặc Merge đều có lý do.
- Các bảng lỗi duplicate và orphan có thể truy vết theo mã gốc.
- Không làm mất chữ số 0 đầu của khóa khi đổi kiểu.

### 14.3. Kiểm tra Data Model

- Phía bảng chiều là phía unique trong từng quan hệ.
- Quan hệ đúng cặp khóa và đúng grain.
- Không có đường lọc mơ hồ hoặc cặp khóa bị chọn nhầm.
- Dimension thời gian dùng **ngày với cả năm**, không nối đơn thuần theo số tháng.

### 14.4. Kiểm tra nghiệp vụ

- KPI được tính theo trạng thái đủ điều kiện đã duyệt.
- Tổng fact và tổng phân nhóm khớp cùng ngữ cảnh.
- Đơn vị tiền, số đơn và số lượng sản phẩm không lẫn nhau.
- Các bộ lọc Store × Product cho kết quả giao hai tập đúng.
- Dữ liệu ngoại lệ (nếu có) được ghi nhận và xử lý, không bị ẩn để làm đẹp báo cáo.

### 14.5. Kiểm tra refresh

Khi nạp thêm đơn hoặc cập nhật danh mục:

1. Chạy kiểm tra uniqueness và orphan sau cập nhật.
2. Xác nhận số lượng dòng fact và chiều không tăng bất thường.
3. Kiểm tra mã cửa hàng/sản phẩm mới đã có trong danh mục.
4. Refresh Data Model, measure và PivotTable theo quy trình.
5. Đối soát kết quả với nguồn tại cùng mốc dữ liệu.
6. Nếu có thay đổi định nghĩa KPI hoặc mô hình lịch sử, cập nhật tài liệu dữ liệu và thông báo cho người dùng.

Không kết luận rằng Power Pivot đã “tự làm sạch” chỉ vì Refresh không báo lỗi.

## 15. Checklist nghiệm thu và tài liệu hóa quan hệ

### 15.1. Bảng kiểm tra kỹ thuật

| Hạng mục | Tiêu chí chấp nhận | Bộ mẫu |
|---|---|---|
| Grain DimStore | Một dòng/store_id hiện hành | 4 dòng/4 khóa |
| Grain DimProduct | Một dòng/product_id hiện hành | 3 dòng/3 khóa |
| Grain FactSales | Một dòng/sale_id trong ví dụ | 12 dòng/12 khóa |
| Blank store_id ở DimStore | Không có mã trống | 0 |
| Blank product_id ở DimProduct | Không có mã trống | 0 |
| Duplicate store_id | COUNT theo khóa không vượt 1 | 0 |
| Duplicate product_id | COUNT theo khóa không vượt 1 | 0 |
| Duplicate sale_id | Không có theo grain ví dụ | 0 |
| Orphan FactSales[store_id] | Không có mã không khớp | 0 |
| Orphan FactSales[product_id] | Không có mã không khớp | 0 |
| Kiểu cột khóa | Text/Text cho store_id và product_id | Đúng |
| Quan hệ cửa hàng | DimStore(1) → FactSales(*) | Đúng |
| Quan hệ sản phẩm | DimProduct(1) → FactSales(*) | Đúng |
| NetSales | Chỉ status COMPLETED | 4.600.000 VND |
| EligibleOrders | 10 sale_id hợp lệ | 10 |
| EligibleQuantity | Tổng số lượng từ đơn hợp lệ | 18 |
| Tổng theo cửa hàng | Khớp grand total | 4.600.000 VND |
| Tổng theo sản phẩm | Khớp grand total | 4.600.000 VND |
| Lọc Bắc ∩ Phụ kiện | Đúng các giao dịch T01/T02/T05/T09/T11 | 1.500.000 VND |

### 15.2. Bảng kiểm tra người sở hữu dữ liệu cần duyệt

| Đối tượng | Câu hỏi nghiệp vụ |
|---|---|
| DimStore | S01–S04 có thật sự là bốn cửa hàng khác nhau? |
| DimStore[region] | Miền là thuộc tính hiện tại hay tại thời điểm giao dịch? |
| DimProduct | P01–P03 có đủ sản phẩm đang xuất hiện trong fact không? |
| FactSales[sale_id] | Mỗi sale_id thực sự chỉ có một dòng, hay nhiều dòng mặt hàng? |
| FactSales[status] | COMPLETED có phải trạng thái được tính vào KPI này? |
| FactSales[net_amount_vnd] | Đơn vị VND, cách trừ hoàn tiền/chiết khấu đã rõ chưa? |
| FactSales[order_date] | Ngày đặt/hoàn tất/ghi nhận; múi giờ đã xác nhận chưa? |
| Khóa chưa ánh xạ | Có chính sách xử lý và cảnh báo số tiền không gán được không? |
| Thay đổi danh mục | Ai duyệt mã mới, đổi tên, chuyển miền, lịch sử chiều? |

Không cần hiển thị toàn bộ checklist cho người xem dashboard, nhưng người phát triển và chủ sở hữu KPI phải có thể **truy vết** các quyết định này.

### 15.3. Quy tắc đặt tên, kiểu và quyền truy cập

- Tên khóa rõ ràng: **store_id**, **product_id**, **sale_id**, nếu có lịch sử thì **store_sk**.
- Tránh dùng trường mô tả làm khóa nếu có thể đổi tên.
- Kiểm soát kiểu dữ liệu **ở cả hai đầu quan hệ**.
- Không thay mã nguồn trực tiếp để làm PivotTable hết cảnh báo mà không ghi log.
- Data Model/PivotTable không thay thế kiểm soát quyền tại nguồn. **Ẩn sheet, ẩn cột hoặc ẩn slicer không phải biện pháp bảo mật dữ liệu**; khi có dữ liệu nhạy cảm, phải áp quyền và chia sẻ workbook theo chính sách tổ chức.
- Với mô hình lớn, tránh sao chép dữ liệu khách hàng nhạy cảm vào workbook đào tạo hoặc báo cáo không có quyền phù hợp.

### 15.4. Dấu hiệu cần dừng phát hành

Nên dừng hoặc đánh dấu báo cáo chưa đạt nghiệm thu nếu:

- Có khóa chiều trùng mà chưa xác định được bản ghi đúng/phiên bản đúng.
- Có orphan không được xử lý theo chính sách.
- Tổng theo dimension không đối soát được với fact.
- Số giao dịch tăng sau một bước Merge mà không có giải thích grain.
- Measure dùng sai trạng thái nghiệp vụ hoặc sai đơn vị.
- Lịch sử thuộc tính bị mất khiến kết quả vùng/kênh quá khứ sai.
- Chưa có mốc dữ liệu để xác minh phạm vi kỳ đang báo cáo.

Đây không phải yêu cầu “mọi nguồn phải hoàn hảo”, mà là yêu cầu **biết rõ chất lượng, phạm vi và tác động** trước khi đưa ra quyết định kinh doanh.

## 16. Bài tập thực hành

Dùng **ba bảng chuẩn ở mục 3**, không tự thêm giao dịch ngoài bài trừ khi đề yêu cầu **một ca kiểm thử độc lập**. Mọi phép tính KPI đều chỉ dùng **status = COMPLETED**; đơn vị tiền là **VND**.

### Bài 1 — Nhận diện grain và khóa

1. DimStore, DimProduct, FactSales có grain gì?
2. Cột nào bắt buộc duy nhất trong DimStore và DimProduct?
3. Vì sao store_id trong FactSales được phép lặp?
4. Có nên dùng store_name làm khóa nối mặc định không? Giải thích.
5. Nếu fact thực tế là một dòng mặt hàng trong đơn, kiểm tra uniqueness của sale_id có cần đổi không?

### Bài 2 — Kiểm tra uniqueness trong Excel

1. Viết COUNTIF trong DimStore để phát hiện khóa store_id bị trùng.
2. Nếu thêm bản ghi **S02 | Hải Phòng - bản 2 | Bắc**, số dòng và số store_id phân biệt là bao nhiêu?
3. Cặp khóa DimStore–FactSales còn tạo được quan hệ 1:* theo store_id như thiết kế không?
4. Vì sao “Remove Duplicates, giữ dòng đầu tiên” có thể không an toàn?
5. Nếu trường store_id bị trống nhưng số distinct vẫn bằng số dòng, đã đủ điều kiện làm khóa chưa?

### Bài 3 — Kiểm tra orphan

**Là ca thử riêng, không thêm T13 vào bộ chuẩn cuối cùng:**

~~~text
T13 | 16/06/2026 | S99 | P02 | 1 | 250.000 | COMPLETED
~~~

1. COUNTIF đối với S99 trong DimStore trả gì?
2. COUNTIF đối với P02 trong DimProduct trả gì?
3. Tổng giá trị đủ điều kiện của fact khi **có T13** là bao nhiêu?
4. Tổng các cửa hàng **đã nhận diện** S01–S04 còn là bao nhiêu?
5. Chênh lệch phản ánh vấn đề gì và cần xử lý thế nào?

### Bài 4 — Đối soát measure và bộ lọc

Từ ba bảng chuẩn:

1. Tổng NetSales, EligibleOrders, EligibleQuantity là bao nhiêu?
2. Kết quả cho S01 và S03 là bao nhiêu?
3. Lọc region = Bắc cho kết quả bao nhiêu?
4. Lọc category = Phụ kiện cho kết quả bao nhiêu?
5. Lọc đồng thời **Bắc ∩ Phụ kiện** cho kết quả bao nhiêu, gồm những đơn nào?
6. AOV toàn kỳ là bao nhiêu?

### Bài 5 — Phân biệt lỗi Merge và lỗi DAX

**Là ca thử khác với bài 3:** Giữ FactSales 12 dòng, nhưng DimStore có thêm một dòng **S02** thứ hai.

1. Trong Power Query, phép Merge mở rộng trên store_id có thể nhân thêm bao nhiêu dòng fact?
2. Tổng NetSales sai sau Merge có thể thành bao nhiêu nếu S02 bị nhân đôi?
3. DISTINCTCOUNT(FactSales[sale_id]) có chắc phát hiện được việc nhân tiền không?
4. Cần kiểm tra gì trước khi Merge và trước khi nạp vào Power Pivot?
5. Vì sao không nên coi việc đổi công thức SUM thành DISTINCTCOUNT là cách sửa mọi lỗi?

### Bài 6 — Power Query và DAX

1. Nêu các bước Power Query để phát hiện khóa store_id trùng.
2. Kiểu Join nào thích hợp để tìm FactSales có store_id không tìm thấy trong DimStore?
3. Viết DAX measure cộng tiền của đơn COMPLETED.
4. Viết DAX measure đếm sale_id duy nhất của đơn COMPLETED.
5. DAX RELATED có thể giúp kiểm tra điều gì sau khi tạo quan hệ? Khi nào không nên dùng nó làm bước kiểm tra duy nhất?

### Bài 7 — Lịch sử dimension

Giả sử S02 thuộc Bắc trước tháng 06/2026 và chuyển Trung từ 01/06/2026, doanh nghiệp cần xem miền **theo thời điểm giao dịch**.

1. Vì sao hai dòng có store_id = S02 không phải lúc nào cũng là lỗi dữ liệu?
2. Cột nào nên dùng làm khóa duy nhất của bảng dimension lịch sử?
3. Fact cần chứa hoặc được ánh xạ trường gì để nối đúng phiên bản?
4. Vì sao chỉ nối FactSales[store_id] vào DimStoreHistory[store_id] là không đủ?
5. Nếu báo cáo chỉ cần vùng **hiện tại**, có thể dùng loại dimension nào?

### Bài 8 — Quy trình nghiệm thu

Một dashboard hiển thị NetSales **4.600.000 VND** ở màn hình đầu, nhưng khi lọc miền Bắc vẫn là **4.600.000**; khi mở PivotTable theo store_name, có thể xuất hiện nhãn trống.

Hãy lập trình tự kiểm tra:

1. Những cột khóa và bảng nào phải kiểm tra trước?
2. Làm gì để phát hiện orphan?
3. Quan hệ nào phải tồn tại trong Data Model?
4. Bộ lọc đơn giản nào có thể dùng làm phép thử?
5. Vì sao một số tổng đúng ở màn hình đầu **chưa chứng minh quan hệ đúng**?

## 17. Đáp án và hướng tự đối chiếu

### Bài 1 — Grain và khóa

- **DimStore:** Một dòng cho một store_id hiện hành.
- **DimProduct:** Một dòng cho một product_id hiện hành.
- **FactSales:** Một dòng cho một sale_id trong bộ giả định.
- Khóa duy nhất của hai dimension lần lượt là **store_id** và **product_id**.
- Fact có nhiều đơn ở cùng cửa hàng nên store_id lặp là bình thường.
- store_name có thể đổi hoặc trùng; không nên dùng làm khóa liên kết mặc định.
- Nếu fact chuyển thành **một dòng mặt hàng**, sale_id có thể lặp, cần khóa dòng hàng hoặc cặp khóa phù hợp và dùng distinct sale_id để tính số đơn.

### Bài 2 — Uniqueness

Công thức:

~~~excel
=COUNTIF(DimStore[store_id];[@store_id])
~~~

Với hai dòng S02, DimStore có **5 dòng nhưng chỉ 4 store_id phân biệt**. Phía tra cứu theo store_id **không còn duy nhất**, nên không đạt điều kiện cho quan hệ 1:* chuẩn. Không được giữ ngẫu nhiên một bản nếu đó là dữ liệu lịch sử hoặc hai thực thể khác nhau. Một khóa trống vẫn **không hợp lệ** dù đếm distinct có thể không phát hiện; cần kiểm tra blank riêng.

### Bài 3 — Orphan

~~~text
COUNTIF(DimStore[store_id];"S99") = 0
COUNTIF(DimProduct[product_id];"P02") = 1

NetSales fact có T13 = 4.600.000 + 250.000
                      = 4.850.000 VND

Tổng các cửa hàng đã định danh:
S01 + S02 + S03 + S04 = 4.600.000 VND

Chênh = 250.000 VND của S99
~~~

Cần xác minh S99 là cửa hàng mới, đổi mã hay lỗi nguồn; xử lý danh mục/ánh xạ theo quy trình, giữ dấu vết và đối soát lại. Không gán S99 cho S01 theo phỏng đoán. T13 là **ca thử riêng**, không đưa vào tổng của các bài khác.

### Bài 4 — Các KPI và lọc

| Trạng thái | NetSales (VND) | EligibleOrders | EligibleQuantity |
|---|---:|---:|---:|
| Toàn kỳ | 4.600.000 | 10 | 18 |
| S01 | 1.300.000 | 4 | 7 |
| S03 | 2.100.000 | 3 | 5 |
| Region = Bắc | 2.500.000 | 7 | 13 |
| Category = Phụ kiện | 2.100.000 | 6 | 13 |
| Bắc ∩ Phụ kiện | 1.500.000 | 5 | 11 |

Bắc ∩ Phụ kiện gồm **T01, T02, T05, T09, T11**. AOV toàn kỳ **4.600.000 / 10 = 460.000 VND/đơn**.

### Bài 5 — Trùng khi Merge

S02 có **3 đơn trong fact**, nên khi phía tra cứu chứa hai dòng S02 và phép Merge mở rộng, có thể tạo **thêm 3 dòng**, từ 12 lên 15.

~~~text
NetSales hợp lệ gốc = 4.600.000 VND
NetSales S02 bị nhân thêm = 1.200.000 VND
NetSales sai sau Merge = 5.800.000 VND
~~~

**DISTINCTCOUNT(sale_id)** vẫn có thể trả **10** dù giá trị SUM đã bị nhân, vì các sale_id trùng không làm tăng số khóa phân biệt. Phải kiểm tra uniqueness phía dimension, row count trước/sau JOIN, số khóa trùng trong fact, cách expand và tổng tiền trước/sau biến đổi. Đổi phép đếm không chữa được lỗi **nhân tiền**.

### Bài 6 — Power Query và DAX

Power Query: Group By DimStore theo **store_id**, Count Rows, lọc key_count > 1, và kiểm tra blank riêng. Để tìm orphan, dùng **Left Anti Join** từ FactSales sang DimStore theo store_id.

DAX minh họa:

~~~dax
NetSales :=
    CALCULATE(
        SUM(FactSales[net_amount_vnd]),
        FactSales[status] = "COMPLETED"
    )
~~~

~~~dax
EligibleOrders :=
    CALCULATE(
        DISTINCTCOUNT(FactSales[sale_id]),
        FactSales[status] = "COMPLETED"
    )
~~~

RELATED có thể lấy region hoặc một khóa chiều vào calculated column trong fact **khi quan hệ đã tạo và hợp lệ**. Không dùng nó thay cho kiểm tra trước quan hệ bằng uniqueness và anti-join.

### Bài 7 — Dimension lịch sử

Hai dòng S02 có thể đại diện cho hai **phiên bản có thời hạn hiệu lực** của cùng cửa hàng. Bảng chiều lịch sử nên có **store_sk duy nhất**, và FactSales cần được ánh xạ đúng **store_sk tại ngày giao dịch** nếu yêu cầu báo cáo thuộc tính lịch sử. Nối trực tiếp bằng store_id không xác định được một phiên bản duy nhất. Nếu chỉ cần phân tích theo thông tin hiện tại, có thể dùng **DimStoreCurrent** với một dòng/store_id.

### Bài 8 — Nghiệm thu

Trình tự đề xuất:

1. Kiểm tra DimStore[store_id], DimProduct[product_id] **unique, nonblank, đúng kiểu**; FactSales có đúng grain và mã FK.
2. Power Query **Left Anti Join** để tìm store_id/product_id không khớp; kiểm tra trường hợp blank và mã sai định dạng.
3. Trong Data Model, xác nhận **DimStore(1) → FactSales(*)**, **DimProduct(1) → FactSales(*)**, đúng cột.
4. Thử lọc **S01 = 1.300.000** và **Bắc = 2.500.000**, rồi thử **Bắc ∩ Phụ kiện = 1.500.000**.
5. Tổng mặc định đúng vẫn có thể do tính trực tiếp từ fact, **không cần quan hệ hoạt động**. Do đó phải thử cách các dimension thực sự lọc fact, so tổng các nhóm và xem có phần chưa ánh xạ hay không.

## 18. Ghi nhớ để áp dụng

**Khóa duy nhất ở bảng chiều là điều kiện nền tảng cho quan hệ một–nhiều trong Power Pivot.** Nhưng uniqueness chỉ là bước đầu. Một mô hình BI đáng tin còn phải bảo đảm khóa ngoại của từng dòng giao dịch **khớp đúng một thành viên chiều**, dữ liệu có **grain đúng**, các thuộc tính phản ánh đúng nghiệp vụ và các measure dùng cùng định nghĩa KPI.

Quy trình ngắn nên thực hiện mỗi khi tạo hoặc thay đổi quan hệ:

~~~text
Xác định grain
   ↓
Kiểm tra khóa chiều (không trống + duy nhất)
   ↓
Kiểm tra khóa ngoại fact (khớp + đúng kiểu)
   ↓
Tạo quan hệ Dim (1) → Fact (*)
   ↓
Tạo measure DAX có điều kiện nghiệp vụ rõ
   ↓
PivotTable thử lọc từng chiều và giao nhiều chiều
   ↓
Đối soát tổng/chi tiết, ghi nhận ngoại lệ, theo dõi refresh
~~~

Trước khi phát hành báo cáo, hãy hỏi: **“Bảng nào là phía một? Khóa đó có thực sự duy nhất theo thời điểm cần báo cáo? Có giao dịch nào không tìm được mã chiều không? Phép Merge có làm nhân dòng fact không? Khi lọc theo cửa hàng hoặc sản phẩm, giá trị có đổi đúng như bộ dữ liệu đã đối soát không?”**

Khi trả lời được những câu hỏi này, Power Pivot không chỉ là công cụ nối bảng mà trở thành nền tảng mô hình dữ liệu có thể kiểm chứng cho hệ thống báo cáo phục vụ quyết định kinh doanh.
