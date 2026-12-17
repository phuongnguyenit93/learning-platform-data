# Tạo trang kiểm soát số dòng, số khóa trùng và chênh lệch giữa các bảng

## Mục tiêu bài học

Một báo cáo Business Intelligence (BI) có thể hiển thị tổng tiền hợp lý nhưng vẫn chứa giao dịch bị thiếu, khóa bị lặp hoặc số liệu bị nhân đôi sau khi ghép bảng. Nếu chỉ nhìn một con số tổng, người kiểm tra khó biết dữ liệu sai ở đâu và mức độ ảnh hưởng đến KPI.

**Trang kiểm soát bảng tính (spreadsheet control page)** gom những phép kiểm tra quan trọng vào một nơi: số dòng, số khóa có giá trị, số khóa phân biệt, khóa trùng, khóa thiếu, bản ghi chỉ xuất hiện ở một phía, chênh lệch trường dữ liệu và chênh lệch tổng hợp. Trang này giúp người lập báo cáo phát hiện ngoại lệ trước khi dùng dữ liệu để ra quyết định.

Sau bài học, bạn có thể:

- Xác định grain và khóa đối chiếu của hai bảng cần so sánh.
- Phân biệt **số dòng**, **số khóa không trống**, **số khóa phân biệt** và **số dòng trùng vượt**.
- Tạo các chỉ số kiểm soát bằng Excel Table, COUNTIF/COUNTIFS, ROWS, UNIQUE và FILTER.
- Tìm khóa chỉ có ở bảng nguồn hoặc bảng đích bằng công thức và Power Query **Left Anti Join**.
- So sánh các trường quan trọng theo từng khóa, phát hiện bản ghi lệch giá trị hoặc trạng thái.
- Đối soát tổng tiền, số đơn và các measure theo cùng phạm vi nghiệp vụ.
- Thiết kế ngưỡng sai lệch, trạng thái PASS/FAIL, danh sách ngoại lệ và thời điểm dữ liệu.
- Phân biệt lỗi nguồn, lỗi biến đổi, lỗi mô hình và sai khác do định nghĩa KPI.
- Xây một trang kiểm soát có thể tái sử dụng sau mỗi lần refresh.

Bài học thuộc chương **Kiểm toán bảng tính** của module **BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

> **Dữ liệu minh họa:** Các đơn hàng, mã cửa hàng, ngày và giá trị tiền trong bài đều là giả định để học. “Giá trị đơn đủ điều kiện” được định nghĩa là tổng amount_vnd của các dòng có status = COMPLETED. Đây là chỉ số quản trị minh họa, không mặc định là doanh thu kế toán.

## 1. Trang kiểm soát giải quyết vấn đề gì?

Giả sử một nhóm BI nhận hai bảng cùng được cho là đại diện cho danh sách đơn hàng trong một kỳ:

- **SourceOrders:** dữ liệu trích xuất từ hệ thống nguồn.
- **CuratedOrders:** dữ liệu sau khi làm sạch, chuẩn hóa hoặc nạp vào lớp báo cáo.

Người kiểm tra thường bắt đầu bằng câu hỏi “Hai bảng có bao nhiêu dòng?”. Nhưng hai bảng có cùng số dòng **không có nghĩa là chứa cùng các đơn**.

Một bảng có thể:

- Bị thiếu một mã đơn.
- Có một mã đơn xuất hiện hai lần.
- Có đủ mã nhưng giá trị tiền hoặc trạng thái bị đổi.
- Có một dòng không có khóa.
- Có mã chỉ xuất hiện ở bảng nguồn hoặc chỉ xuất hiện ở bảng đích.
- Có tổng tiền khác nhau dù số đơn bằng nhau.
- Có cùng tổng tiền nhưng một số dòng lệch bù trừ cho nhau.

Một trang kiểm soát tốt trả lời được ít nhất bốn câu hỏi:

1. **Quy mô:** Số dòng và số khóa hợp lệ ở mỗi bảng có đúng kỳ vọng không?
2. **Định danh:** Khóa có trống, trùng, thiếu hoặc thừa không?
3. **Nội dung:** Với cùng khóa, các trường quan trọng có giống nhau không?
4. **Tổng hợp:** Tổng tiền, số đơn và các KPI cùng phạm vi có chênh lệch không?

Không nên kết luận “PASS” chỉ vì tổng tiền bằng nhau. Hai lỗi khác nhau có thể triệt tiêu nhau về tổng; kiểm tra theo khóa và trường dữ liệu mới giúp tìm nguyên nhân.

## 2. Xác định grain và khóa trước khi so sánh

### 2.1. Grain là đơn vị của một dòng

Trong bài này, hai bảng có grain:

> **Một dòng cho một đơn hàng, được định danh bởi sale_id.**

Do đó:

- sale_id phải không trống.
- sale_id phải duy nhất trong từng bảng.
- Một đơn có thể có cùng store_id với nhiều đơn khác.
- order_date là ngày đặt hàng đã chuẩn hóa.
- amount_vnd là giá trị của toàn đơn ở dạng số, cùng đơn vị VND.

Nếu bảng thực tế có một dòng trên mỗi mặt hàng, thì sale_id có thể lặp hợp lệ. Khi đó phải dùng khóa dòng hàng như order_line_id hoặc cặp sale_id + line_number để kiểm tra uniqueness; số đơn phải tính distinct sale_id. Không áp dụng máy móc quy tắc một dòng/một đơn cho mọi bảng.

### 2.2. Chọn khóa đối chiếu phù hợp

| Loại khóa | Ví dụ | Dùng để |
|---|---|---|
| Khóa giao dịch | sale_id | Định danh một đơn |
| Khóa dòng hàng | order_line_id | Định danh một dòng sản phẩm trong đơn |
| Khóa nghiệp vụ | customer_code, store_id | Định danh thực thể theo quy tắc nguồn |
| Khóa thay thế | customer_sk | Định danh phiên bản/thực thể trong mô hình dữ liệu |
| Khóa ghép | sale_id + line_number | Định danh khi không có một cột đơn |

Không chọn order_date + amount_vnd làm khóa chỉ vì hai trường này thường giống nhau. Hai đơn khác nhau có thể cùng ngày và cùng số tiền.

### 2.3. So sánh hai bảng cần cùng phạm vi

Trước khi đối chiếu, xác nhận:

- Cùng khoảng thời gian và cùng vai trò ngày.
- Cùng trạng thái được bao gồm.
- Cùng đơn vị tiền và quy tắc làm tròn.
- Cùng phiên bản dữ liệu hoặc watermark.
- Cùng grain.
- Cùng quy tắc loại giao dịch thử, hủy, hoàn hoặc điều chỉnh.

Nếu SourceOrders gồm tất cả trạng thái còn CuratedOrders chỉ giữ COMPLETED, số dòng và tổng tiền **không được kỳ vọng bằng nhau**. Chênh lệch có thể là chủ đích. Hãy chuẩn hóa phạm vi so sánh trước khi gọi đó là lỗi.

## 3. Bộ dữ liệu xuyên suốt: bảng nguồn và bảng đích

Ta dùng hai bảng có cùng cấu trúc:

| Trường | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| sale_id | Text | Mã đơn duy nhất |
| order_date | Date | Ngày đặt hàng |
| store_id | Text | Mã cửa hàng |
| status | Text | COMPLETED hoặc CANCELLED |
| amount_vnd | Number | Giá trị đơn theo VND |

Mọi ngày dưới đây theo dd/MM/yyyy và phải là **Excel Date thật**. Mọi giá trị amount_vnd là **Number**, không phải chuỗi có dấu phân cách.

### 3.1. SourceOrders — bảng nguồn

| sale_id | order_date | store_id | status | amount_vnd |
|---|---|---|---|---:|
| A001 | 05/01/2026 | S01 | COMPLETED | 100.000 |
| A002 | 08/01/2026 | S02 | COMPLETED | 200.000 |
| A003 | 12/01/2026 | S01 | COMPLETED | 150.000 |
| A004 | 03/02/2026 | S02 | COMPLETED | 250.000 |
| A005 | 10/02/2026 | S03 | COMPLETED | 300.000 |
| A006 | 18/02/2026 | S01 | CANCELLED | 80.000 |
| A007 | 02/03/2026 | S02 | COMPLETED | 120.000 |
| A008 | 09/03/2026 | S03 | COMPLETED | 180.000 |
| A009 | 15/03/2026 | S01 | COMPLETED | 220.000 |
| A010 | 21/03/2026 | S02 | COMPLETED | 90.000 |
| A011 | 25/03/2026 | S03 | COMPLETED | 160.000 |
| A012 | 28/03/2026 | S01 | COMPLETED | 110.000 |

**Grain:** Một dòng/đơn; có 12 sale_id khác nhau. Chỉ A006 là CANCELLED.

### 3.2. CuratedOrders — bảng sau xử lý

Giả sử bảng đích sau một lần xử lý có dữ liệu như sau:

| sale_id | order_date | store_id | status | amount_vnd |
|---|---|---|---|---:|
| A001 | 05/01/2026 | S01 | COMPLETED | 100.000 |
| A002 | 08/01/2026 | S02 | COMPLETED | 200.000 |
| A003 | 12/01/2026 | S01 | COMPLETED | 150.000 |
| A004 | 03/02/2026 | S02 | COMPLETED | 250.000 |
| A004 | 03/02/2026 | S02 | COMPLETED | 250.000 |
| A005 | 10/02/2026 | S03 | COMPLETED | 300.000 |
| A006 | 18/02/2026 | S01 | CANCELLED | 80.000 |
| A007 | 02/03/2026 | S02 | COMPLETED | 120.000 |
| A009 | 15/03/2026 | S01 | COMPLETED | 220.000 |
| A010 | 21/03/2026 | S02 | COMPLETED | 95.000 |
| A011 | 25/03/2026 | S03 | COMPLETED | 160.000 |
| A012 | 28/03/2026 | S01 | COMPLETED | 110.000 |

Bảng đích có ba vấn đề được cài vào để thực hành:

- **A004 bị lặp** hai lần.
- **A008 bị thiếu**.
- **A010 có amount_vnd = 95.000**, khác giá trị nguồn 90.000.

Hai bảng đều có **12 dòng**, nhưng nội dung không giống nhau. Đây là lý do trang kiểm soát cần nhiều phép kiểm tra độc lập.

### 3.3. Tổng nguồn để đối soát

| Chỉ số | SourceOrders |
|---|---:|
| Số dòng | 12 |
| Số sale_id không trống | 12 |
| Số sale_id phân biệt | 12 |
| Số dòng COMPLETED | 11 |
| Số dòng CANCELLED | 1 |
| Tổng amount mọi trạng thái | 1.960.000 VND |
| Tổng amount COMPLETED | 1.880.000 VND |

Tính tổng:

~~~text
100.000 + 200.000 + 150.000 + 250.000
+ 300.000 + 80.000 + 120.000 + 180.000
+ 220.000 + 90.000 + 160.000 + 110.000
= 1.960.000 VND

Giá trị COMPLETED = 1.960.000 - 80.000
                  = 1.880.000 VND
~~~

### 3.4. Tổng đích để đối soát

| Chỉ số | CuratedOrders |
|---|---:|
| Số dòng | 12 |
| Số sale_id không trống | 12 |
| Số sale_id phân biệt | 11 |
| Số dòng COMPLETED | 11 |
| Số dòng CANCELLED | 1 |
| Tổng amount mọi trạng thái | 2.035.000 VND |
| Tổng amount COMPLETED | 1.955.000 VND |

Chênh lệch tổng:

~~~text
Tổng đích - Tổng nguồn
= 2.035.000 - 1.960.000
= +75.000 VND
~~~

Có thể giải thích từ ba ngoại lệ:

~~~text
A004 bị lặp:          +250.000 VND
A008 bị thiếu:        -180.000 VND
A010 tăng giá trị:      +5.000 VND
                       -----------
Chênh lệch ròng:       +75.000 VND
~~~

Số dòng và số đơn COMPLETED đều bằng nhau giữa hai bảng, nhưng khóa và giá trị vẫn sai. **Không dùng một KPI tổng duy nhất làm bằng chứng chất lượng dữ liệu.**

## 4. Cấu trúc workbook có trang kiểm soát riêng

Một workbook có thể tổ chức thành các sheet:

~~~text
01_Source
    Excel Table: SourceOrders
    Dữ liệu trích xuất, giữ nguyên để truy vết

02_Curated
    Excel Table: CuratedOrders
    Dữ liệu sau xử lý hoặc nạp báo cáo

03_Controls
    Số dòng, số khóa, trùng, thiếu, thừa, chênh lệch tổng
    PASS / FAIL / REVIEW

04_Exceptions
    Danh sách sale_id trùng, thiếu, chỉ có một phía
    Danh sách trường bị lệch

05_Notes
    Định nghĩa KPI, kỳ dữ liệu, dung sai, người phụ trách
~~~

Có thể thêm Dashboard riêng nếu người dùng cần xem KPI quản trị. **Controls** phải giữ đủ thông tin để người kiểm tra truy vết về các dòng gốc; một thẻ đỏ “FAIL” không đủ để sửa dữ liệu.

### 4.1. Chuẩn bị hai Excel Table

Trên sheet 01_Source:

1. Chọn dữ liệu nguồn, gồm tiêu đề.
2. Dùng **Insert → Table** hoặc **Ctrl+T**.
3. Đặt Table Name là **SourceOrders**.

Làm tương tự trên 02_Curated, đặt tên **CuratedOrders**.

Không thêm dòng tổng vào hai Table. Không sửa trực tiếp dữ liệu nguồn để làm cho hai bảng khớp; ghi nhận ngoại lệ và sửa ở đúng bước biến đổi.

### 4.2. Trang Controls cần hiển thị gì?

| Khu vực | Chỉ số kiểm soát |
|---|---|
| Quy mô | Source rows, target rows, row delta |
| Khóa | Nonblank keys, distinct keys, duplicate excess rows |
| Đối chiếu khóa | Missing keys, target-only keys, duplicate key values |
| So sánh nội dung | Matched rows, duplicate-key rows, field mismatches |
| Tổng hợp | Source amount, target amount, amount delta |
| KPI nghiệp vụ | Completed count, completed amount, delta |
| Trạng thái | PASS / FAIL / REVIEW, tolerance, as-of time |

Nên có các trường **kỳ kiểm tra**, **thời điểm nguồn cập nhật**, **thời điểm chạy đối soát**, **người sở hữu**, **phiên bản quy tắc**. Không ghi một trạng thái PASS mà không biết nó áp dụng cho lần refresh nào.

## 5. Kiểm tra số dòng và khóa trống

### 5.1. Số dòng trong Table

Tại Controls, tính số dòng:

~~~excel
=ROWS(SourceOrders[#Data])
~~~

~~~excel
=ROWS(CuratedOrders[#Data])
~~~

Bộ mẫu cho kết quả **12 và 12**.

**ROWS** đếm số hàng của vùng dữ liệu trong Table, kể cả một hàng có sale_id trống. Đây là lý do cần tách kiểm tra số dòng với số khóa không trống.

### 5.2. Đếm khóa không trống

~~~excel
=COUNTIF(SourceOrders[sale_id];"<>")
~~~

~~~excel
=COUNTIF(CuratedOrders[sale_id];"<>")
~~~

Bộ mẫu: **12 và 12**.

Nếu bảng có một dòng trống sale_id nhưng vẫn chứa các trường khác, số dòng vẫn 12 còn số khóa không trống giảm xuống 11. Sự khác nhau đó là một tín hiệu cần xem xét.

### 5.3. Đếm khóa trống

~~~excel
=COUNTBLANK(SourceOrders[sale_id])
~~~

~~~excel
=COUNTBLANK(CuratedOrders[sale_id])
~~~

Bộ mẫu: **0 và 0**.

**Lưu ý:** COUNTBLANK có thể xem ô có công thức trả chuỗi rỗng là trống. Khi kiểm tra dữ liệu nạp từ nhiều nguồn, hãy xác định cách xử lý NULL, chuỗi rỗng và chuỗi chỉ chứa khoảng trắng. Một mã chỉ có khoảng trắng nhìn có vẻ không trống nhưng không phải khóa hợp lệ.

### 5.4. Kiểm tra kiểu dữ liệu

Các khóa sale_id phải là **Text** ở cả hai bảng. Nếu một phía bị nạp thành số hoặc mất số 0 đầu, phép đối chiếu có thể không khớp.

Có thể kiểm tra một ô bằng:

~~~excel
=ISTEXT(A2)
~~~

Ngày cần được xác nhận là Date thật; tiền phải là Number:

~~~excel
=ISNUMBER(B2)
=ISNUMBER(E2)
~~~

Các công thức kiểm tra trên là ví dụ nếu B là order_date và E là amount_vnd trong bố cục tương ứng. Hãy thay địa chỉ cho đúng workbook thực tế.

### 5.5. Tạo trạng thái cho dòng thiếu khóa

Trong Table, thêm cột **key_quality**:

~~~excel
=IF(
    OR([@sale_id]="";LEN(TRIM([@sale_id]))=0);
    "MISSING_KEY";
    "OK"
)
~~~

Công thức phát hiện ô trống và chuỗi chỉ chứa khoảng trắng ở mức cơ bản. Với mã Unicode có khoảng trắng đặc biệt, cần chuẩn hóa thêm bằng Power Query và kiểm tra riêng. Không âm thầm biến mọi ký tự trong mã thành một dạng mới nếu chưa có quy tắc được duyệt.

## 6. Đếm khóa phân biệt và số dòng trùng

### 6.1. Số khóa phân biệt

Với Excel có **UNIQUE** và **FILTER**:

~~~excel
=IFERROR(
    ROWS(
        UNIQUE(
            FILTER(
                SourceOrders[sale_id];
                SourceOrders[sale_id]<>""
            )
        )
    );
    0
)
~~~

Tương tự cho CuratedOrders:

~~~excel
=IFERROR(
    ROWS(
        UNIQUE(
            FILTER(
                CuratedOrders[sale_id];
                CuratedOrders[sale_id]<>""
            )
        )
    );
    0
)
~~~

Kết quả:

- SourceOrders: **12 khóa phân biệt**.
- CuratedOrders: **11 khóa phân biệt**.

Nếu Excel không hỗ trợ UNIQUE/FILTER, có thể dùng **Data Model/PivotTable với Distinct Count** nếu phiên bản và cấu hình cho phép, hoặc Group By trong Power Query.

### 6.2. Số dòng trùng vượt (duplicate excess rows)

Một cách tính:

~~~excel
=COUNTIF(SourceOrders[sale_id];"<>")
 - IFERROR(
     ROWS(UNIQUE(FILTER(SourceOrders[sale_id];SourceOrders[sale_id]<>"")));
     0
   )
~~~

Với CuratedOrders, thay tên bảng tương ứng.

Kết quả:

| Bảng | Khóa không trống | Khóa phân biệt | Dòng trùng vượt |
|---|---:|---:|---:|
| SourceOrders | 12 | 12 | 0 |
| CuratedOrders | 12 | 11 | 1 |

**Dòng trùng vượt** là số lần xuất hiện dư ra ngoài lần đầu của mỗi khóa. Trong ví dụ, A004 có hai dòng, nên có **một dòng vượt**.

Chỉ số này không luôn bằng số **giá trị khóa bị trùng**. Ví dụ A004 xuất hiện ba lần và A005 xuất hiện hai lần thì có 3 dòng trùng vượt nhưng chỉ có 2 khóa bị trùng. Khi cần đếm số khóa trùng phân biệt, hãy Group By theo sale_id và đếm nhóm có count > 1 trong Power Query.

### 6.3. Dùng COUNTIF để phát hiện từng khóa trùng

Thêm cột **key_count** trong CuratedOrders:

~~~excel
=COUNTIF(CuratedOrders[sale_id];[@sale_id])
~~~

Bộ mẫu:

- A004 có key_count = **2**.
- Các khóa còn lại có key_count = **1**.

Thêm cột trạng thái:

~~~excel
=IF([@sale_id]="";"MISSING_KEY";IF([@key_count]>1;"DUPLICATE";"UNIQUE"))
~~~

Dùng Conditional Formatting để làm nổi bật DUPLICATE. Không dùng màu làm tín hiệu duy nhất; giữ cả nhãn văn bản để người dùng lọc và đọc được.

### 6.4. Trùng khóa không đồng nghĩa bản ghi giống hệt

Hai dòng cùng sale_id có thể:

- Giống toàn bộ trường: duplicate do nạp lặp.
- Khác amount_vnd: xung đột giá trị.
- Khác status: nhiều phiên bản trạng thái.
- Khác order_date/store_id: có thể sai mã hoặc thay đổi dữ liệu.

Vì vậy sau khi phát hiện duplicate, cần xem **toàn bộ bản ghi liên quan**, không chỉ xóa một dòng bất kỳ.

## 7. So sánh tập khóa giữa hai bảng

Có ba nhóm cần tách biệt:

- **Missing in target:** khóa có trong SourceOrders nhưng không có trong CuratedOrders.
- **Target-only / unexpected:** khóa có trong CuratedOrders nhưng không có trong SourceOrders.
- **Matched:** khóa có ở cả hai bảng; sau đó mới so sánh số lần xuất hiện và các trường.

### 7.1. Kiểm tra khóa nguồn có trong bảng đích bao nhiêu lần

Trên một vùng audit, tạo danh sách khóa nguồn duy nhất. Với Excel hỗ trợ mảng động, tại A2:

~~~excel
=UNIQUE(FILTER(SourceOrders[sale_id];SourceOrders[sale_id]<>""))
~~~

Tại B2:

~~~excel
=COUNTIF(CuratedOrders[sale_id];A2#)
~~~

Nếu cách kết hợp mảng không được phiên bản Excel hỗ trợ, đặt danh sách unique ở cột A rồi sao chép công thức COUNTIF từng dòng.

Diễn giải:

| COUNTIF ở bảng đích | Phân loại |
|---:|---|
| 0 | Missing in target |
| 1 | Matched đúng một lần |
| >1 | Duplicate in target |

Trong bộ mẫu:

| sale_id | Số lần xuất hiện trong CuratedOrders | Kết quả |
|---|---:|---|
| A001 | 1 | Matched |
| A002 | 1 | Matched |
| A003 | 1 | Matched |
| A004 | 2 | Duplicate |
| A005 | 1 | Matched |
| A006 | 1 | Matched |
| A007 | 1 | Matched |
| A008 | 0 | Missing |
| A009 | 1 | Matched |
| A010 | 1 | Matched |
| A011 | 1 | Matched |
| A012 | 1 | Matched |

Có **10 khóa khớp đúng một lần**, **1 khóa bị lặp** và **1 khóa bị thiếu**.

### 7.2. Kiểm tra khóa chỉ có trong bảng đích

Tạo danh sách khóa đích duy nhất rồi đếm trong SourceOrders:

~~~excel
=UNIQUE(FILTER(CuratedOrders[sale_id];CuratedOrders[sale_id]<>""))
~~~

~~~excel
=COUNTIF(SourceOrders[sale_id];A2#)
~~~

Nếu kết quả bằng 0, đó là **target-only key**. Bộ mẫu không có target-only key.

### 7.3. Công thức đếm missing và unexpected theo danh sách audit

Giả sử vùng A2:A13 chứa danh sách sale_id duy nhất từ nguồn và B2:B13 chứa số lần xuất hiện trong đích:

~~~excel
=COUNTIF(B2:B13;0)
~~~

Kết quả **1 missing key**.

Nếu danh sách khóa duy nhất từ đích ở D2:D12 và E2:E12 là số lần xuất hiện trong nguồn:

~~~excel
=COUNTIF(E2:E12;0)
~~~

Kết quả **0 target-only keys**.

**Không dùng số dòng để suy ra số khóa thiếu.** Bộ mẫu có row count bằng nhau nhưng vẫn thiếu A008 và lặp A004.

### 7.4. Khóa trùng phải được phân loại trước khi so giá trị

Nếu A004 xuất hiện hai lần ở CuratedOrders, XLOOKUP(A004, ...) chỉ trả về một kết quả phù hợp đầu tiên. Nó không tự báo rằng còn một bản ghi A004 khác.

Do đó, trình tự nên là:

1. Kiểm tra khóa trống.
2. Kiểm tra uniqueness ở từng bảng.
3. Phân loại missing/duplicate/target-only.
4. Chỉ so sánh nội dung cho khóa có **đúng một dòng ở mỗi phía**.
5. Giữ riêng các nhóm cần điều tra.

## 8. So sánh giá trị từng dòng theo khóa

Sau khi biết khóa nào khớp đúng một lần, mới kiểm tra các trường quan trọng.

### 8.1. Tạo bảng audit theo khóa nguồn

Trong một vùng audit có các cột:

| sale_id | target_count | target_amount | target_status | row_check |
|---|---:|---:|---|---|

Danh sách sale_id có thể dùng UNIQUE/FILTER như mục 7.

Tại B2:

~~~excel
=COUNTIF(CuratedOrders[sale_id];[@sale_id])
~~~

Tại C2, dùng XLOOKUP khi phiên bản hỗ trợ:

~~~excel
=IF(
    [@target_count]=1;
    XLOOKUP([@sale_id];CuratedOrders[sale_id];CuratedOrders[amount_vnd]);
    ""
)
~~~

Tại D2:

~~~excel
=IF(
    [@target_count]=1;
    XLOOKUP([@sale_id];CuratedOrders[sale_id];CuratedOrders[status]);
    ""
)
~~~

### 8.2. Phân loại bản ghi

Tại E2:

~~~excel
=IF(
    [@target_count]=0;
    "MISSING";
    IF(
        [@target_count]>1;
        "DUPLICATE";
        IF(
            AND(
                [@target_amount]=XLOOKUP([@sale_id];SourceOrders[sale_id];SourceOrders[amount_vnd]);
                [@target_status]=XLOOKUP([@sale_id];SourceOrders[sale_id];SourceOrders[status])
            );
            "MATCH";
            "FIELD_MISMATCH"
        )
    )
)
~~~

Công thức minh họa giả định bảng audit có đủ các cột như trên và sale_id trong SourceOrders là duy nhất. Trong triển khai, có thể lấy target amount/status và source amount/status vào các cột riêng để dễ đọc và giảm lặp XLOOKUP.

Kết quả kỳ vọng:

- A004: **DUPLICATE**.
- A008: **MISSING**.
- A010: **FIELD_MISMATCH** vì amount_vnd khác 5.000 VND.
- Những khóa còn lại: **MATCH**.

### 8.3. So sánh thêm các trường

Một đối soát chi tiết có thể bao gồm:

- order_date.
- store_id.
- status.
- amount_vnd.
- currency_code nếu có nhiều loại tiền.
- source_system hoặc batch_id nếu cần truy vết.

Không so sánh các trường mô tả đã được phép chuẩn hóa theo quy tắc khác nhau mà chưa định nghĩa. Ví dụ store_name có thể thay đổi cách viết nhưng store_id và thuộc tính nghiệp vụ vẫn giống nhau.

### 8.4. So sánh số tiền có dung sai

Với VND nguyên và không có bước quy đổi/làm tròn trong ví dụ, dung sai là **0 VND**. Khi có chuyển đổi ngoại tệ, làm tròn hoặc số thập phân, phải quy định tolerance theo nghiệp vụ, ví dụ 1 VND hoặc mức nhỏ hơn đã được duyệt.

Một công thức:

~~~excel
=IF(ABS([@target_amount]-[@source_amount])<=$B$4;"MATCH";"AMOUNT_MISMATCH")
~~~

B4 là ô **tolerance_vnd**. Không tự chọn một dung sai lớn chỉ để chuyển FAIL thành PASS.

### 8.5. Không dùng XLOOKUP để che duplicate

XLOOKUP thường trả về một kết quả phù hợp, không đảm bảo rằng khóa chỉ xuất hiện một lần. Vì vậy phải kiểm tra **target_count = 1** trước khi dùng XLOOKUP để so trường. Nếu target_count > 1, phân loại DUPLICATE và điều tra toàn bộ các dòng.

Với Excel không hỗ trợ XLOOKUP, có thể dùng INDEX/MATCH sau khi xác nhận khóa duy nhất:

~~~excel
=INDEX(CuratedOrders[amount_vnd];MATCH([@sale_id];CuratedOrders[sale_id];0))
~~~

INDEX/MATCH cũng không thay thế kiểm tra uniqueness; nó chỉ trả về một vị trí phù hợp.

## 9. Đối soát tổng hợp giữa hai bảng

Kiểm tra theo khóa giúp phát hiện từng ngoại lệ; đối soát tổng hợp cho biết tác động lên KPI.

### 9.1. So sánh tổng tiền mọi trạng thái

~~~excel
=SUM(SourceOrders[amount_vnd])
~~~

~~~excel
=SUM(CuratedOrders[amount_vnd])
~~~

Kết quả:

| Chỉ số | SourceOrders | CuratedOrders | Đích - nguồn |
|---|---:|---:|---:|
| Tổng amount mọi trạng thái | 1.960.000 | 2.035.000 | +75.000 |

### 9.2. So sánh số đơn và giá trị COMPLETED

~~~excel
=COUNTIFS(SourceOrders[status];"COMPLETED")
~~~

~~~excel
=COUNTIFS(CuratedOrders[status];"COMPLETED")
~~~

~~~excel
=SUMIFS(SourceOrders[amount_vnd];SourceOrders[status];"COMPLETED")
~~~

~~~excel
=SUMIFS(CuratedOrders[amount_vnd];CuratedOrders[status];"COMPLETED")
~~~

Kết quả:

| KPI | SourceOrders | CuratedOrders | Đích - nguồn |
|---|---:|---:|---:|
| Số dòng COMPLETED | 11 | 11 | 0 |
| Giá trị COMPLETED (VND) | 1.880.000 | 1.955.000 | +75.000 |

**Số dòng COMPLETED bằng nhau nhưng giá trị khác nhau.** A004 bị đếm hai lần, A008 bị bỏ và A010 bị tăng tiền; ba ngoại lệ tạo ra chênh lệch ròng +75.000 VND.

### 9.3. Đối soát theo tháng

Có thể tạo các ô tháng bắt đầu và kết thúc rồi dùng SUMIFS với điều kiện:

~~~excel
=SUMIFS(
    SourceOrders[amount_vnd];
    SourceOrders[status];"COMPLETED";
    SourceOrders[order_date];">="&$A2;
    SourceOrders[order_date];"<"&EDATE($A2;1)
)
~~~

Thay SourceOrders bằng CuratedOrders để có cột đối chiếu.

Với dữ liệu mẫu và chỉ tính COMPLETED:

- Tháng 01/2026: nguồn **450.000 VND**, đích **450.000 VND**.
- Tháng 02/2026: nguồn **550.000 VND**, đích **800.000 VND** do A004 bị lặp.
- Tháng 03/2026: nguồn **880.000 VND**, đích **705.000 VND** do A008 bị thiếu và A010 tăng 5.000 VND.

Bảng theo tháng có thể cho thấy **lệch tập trung ở kỳ nào**, nhưng không thay thế kiểm tra từng khóa.

### 9.4. Đối soát theo cửa hàng

Dùng SUMIFS theo store_id hoặc một PivotTable để kiểm tra:

- S01: source **660.000 VND**; target **660.000 VND**.
- S02: source **660.000 VND**; target **915.000 VND**.
- S03: source **640.000 VND**; target **460.000 VND**.

Tổng:

~~~text
Source = 660.000 + 660.000 + 640.000
       = 1.960.000 VND

Target = 660.000 + 915.000 + 460.000
       = 2.035.000 VND
~~~

Ở đây S02 tăng **255.000 VND** do A004 lặp (+250.000) và A010 tăng tiền (+5.000); S03 giảm **180.000 VND** do A008 bị thiếu. So sánh theo dimension giúp định vị phạm vi, sau đó kiểm tra khóa để tìm đúng bản ghi.

### 9.5. Đừng chỉ đối soát tổng cuối cùng

Một tổng bằng nhau có thể che giấu:

- A001 bị tăng 100.000 và A002 bị giảm 100.000.
- Một khóa bị thiếu nhưng khóa khác bị nhân.
- Hai dòng sai trạng thái làm số lượng không đổi.
- Chênh lệch giữa các nhóm triệt tiêu nhau.

Vì vậy trang kiểm soát cần cả **row count, key checks, field checks và aggregate checks**.

## 10. Tạo trạng thái PASS / FAIL / REVIEW

Một trang kiểm soát phải có quy tắc quyết định rõ ràng. Không dùng màu đỏ/xanh theo cảm tính.

### 10.1. Bảng ngưỡng đề xuất cho bộ mẫu

| Kiểm tra | Điều kiện PASS | Kết quả mẫu |
|---|---|---|
| Số dòng | Chênh lệch = 0 nếu hai bảng cùng phạm vi | PASS |
| Khóa trống | Cả hai bảng = 0 | PASS |
| Khóa trùng | Dòng trùng vượt = 0 | FAIL ở đích |
| Missing keys | = 0 | FAIL: 1 |
| Target-only keys | = 0 | PASS: 0 |
| Field mismatch | = 0 | FAIL: 1 |
| Chênh lệch tiền | Nằm trong tolerance đã duyệt | FAIL: +75.000 |
| Số dòng COMPLETED | Chênh lệch = 0 | PASS |
| Giá trị COMPLETED | Chênh lệch trong tolerance | FAIL: +75.000 |

### 10.2. Công thức trạng thái

Giả sử:

- B2 là row delta.
- B3 là duplicate excess rows của đích.
- B4 là missing key count.
- B5 là target-only key count.
- B6 là field mismatch count.
- B7 là amount delta.
- B8 là tolerance VND.

Trạng thái tổng hợp:

~~~excel
=IF(
    OR(B2<>0;B3<>0;B4<>0;B5<>0;B6<>0;ABS(B7)>B8);
    "FAIL";
    "PASS"
)
~~~

Nếu còn kiểm tra nào **chưa chạy** hoặc dữ liệu chưa đủ kỳ, nên có trạng thái **REVIEW/NOT_READY** riêng. Không để ô trống bị hiểu như PASS.

Một quy tắc ưu tiên:

1. **NOT_READY:** Chưa có đủ nguồn hoặc chưa xác nhận phạm vi.
2. **FAIL:** Có vi phạm điều kiện kiểm soát đã định nghĩa.
3. **REVIEW:** Có ngoại lệ được phép nhưng cần người có thẩm quyền duyệt.
4. **PASS:** Tất cả kiểm tra bắt buộc đạt và đã xác nhận mốc dữ liệu.

### 10.3. Không để một kiểm tra PASS che kiểm tra khác FAIL

Trong bộ mẫu, row count PASS nhưng duplicate, missing và amount mismatch FAIL. Trạng thái tổng phải **FAIL**.

Có thể hiển thị từng chỉ số riêng:

~~~text
Rows                 PASS
Blank keys           PASS
Duplicate keys       FAIL
Missing keys         FAIL
Target-only keys     PASS
Field mismatch       FAIL
Completed row count  PASS
Completed amount     FAIL
Overall              FAIL
~~~

Người dùng thấy ngay **điều gì đạt và điều gì cần xử lý**.

## 11. Power Query: cách bền vững để tìm duplicate và khác biệt khóa

Với bảng lớn hoặc kiểm tra lặp lại, Power Query thường dễ quản lý hơn nhiều công thức rải trên worksheet.

### 11.1. Nạp hai bảng

Từ Excel:

1. Chọn SourceOrders → **Data → From Table/Range**.
2. Đặt tên query **SourceOrders**.
3. Nạp CuratedOrders tương tự.
4. Chuẩn hóa kiểu dữ liệu, nhưng giữ lại khóa gốc để truy vết.
5. Xác nhận grain và phạm vi hai query giống nhau trước khi so sánh.

Không tự động bỏ dòng trùng trong bước đầu. Hãy tạo query **kiểm tra lỗi** trước, để người phụ trách biết có bao nhiêu dòng và mã nào bị lặp.

### 11.2. Group By để tìm khóa trùng

Trong Power Query:

1. Chọn query CuratedOrders.
2. Chọn **Group By** theo sale_id.
3. Thêm phép tính **Count Rows**.
4. Lọc các nhóm có count > 1.
5. Giữ sale_id và count để tạo danh sách ngoại lệ.

M code minh họa:

~~~powerquery
let
    Grouped = Table.Group(
        CuratedOrders,
        {"sale_id"},
        {{"row_count", each Table.RowCount(_), Int64.Type}}
    ),
    Duplicates = Table.SelectRows(
        Grouped,
        each [sale_id] = null or [sale_id] = "" or [row_count] > 1
    )
in
    Duplicates
~~~

Trong bộ mẫu, kết quả khóa trùng là **A004, row_count = 2**. Cần kiểm tra Blank riêng vì một số nguồn có thể chứa chuỗi chỉ có khoảng trắng.

### 11.3. Left Anti Join: tìm khóa thiếu ở đích

Muốn tìm những khóa có ở nguồn nhưng không có ở đích:

- Bảng trái: **SourceOrders**.
- Bảng phải: **CuratedOrders**.
- Cột ghép: **sale_id**.
- Join kind: **Left Anti**.

M code:

~~~powerquery
let
    MissingInTarget = Table.NestedJoin(
        SourceOrders,
        {"sale_id"},
        CuratedOrders,
        {"sale_id"},
        "Target",
        JoinKind.LeftAnti
    )
in
    MissingInTarget
~~~

Kết quả mẫu: **A008**.

### 11.4. Left Anti Join chiều ngược: tìm khóa thừa ở đích

Đổi hai bảng:

~~~powerquery
let
    TargetOnly = Table.NestedJoin(
        CuratedOrders,
        {"sale_id"},
        SourceOrders,
        {"sale_id"},
        "Source",
        JoinKind.LeftAnti
    )
in
    TargetOnly
~~~

Kết quả mẫu: **0 dòng**.

**Lưu ý:** Anti Join trên khóa không tự phát hiện bản ghi trùng trong bảng phải; nó kiểm tra có/không có khóa. Cần chạy Group By duplicate riêng.

### 11.5. Merge để so sánh trường

Sau khi xử lý hoặc cách ly khóa trùng, có thể Merge hai bảng theo sale_id với **Left Outer** để giữ các dòng nguồn và đưa dữ liệu đích vào cùng một bản ghi kiểm tra.

Mở rộng các trường:

- Target.order_date.
- Target.store_id.
- Target.status.
- Target.amount_vnd.

Tạo cột kiểm tra:

~~~powerquery
if [Target.sale_id] = null then "MISSING"
else if [amount_vnd] <> [Target.amount_vnd] then "AMOUNT_MISMATCH"
else if [status] <> [Target.status] then "STATUS_MISMATCH"
else "MATCH"
~~~

Đây là ý tưởng minh họa; tên cột sau khi Expand phụ thuộc tên query và lựa chọn trong giao diện. **Phải giải quyết duplicate trước khi Expand**, nếu không một dòng nguồn có thể thành nhiều dòng đích và làm sai tổng.

### 11.6. Tách query kiểm soát và query dữ liệu dùng báo cáo

Có thể duy trì:

| Query | Vai trò |
|---|---|
| SourceOrders_Raw | Bản trích xuất nguyên gốc |
| CuratedOrders_Staging | Dữ liệu sau bước làm sạch |
| DuplicateKeys | Danh sách khóa trùng |
| MissingInTarget | Khóa nguồn không có ở đích |
| TargetOnly | Khóa chỉ có ở đích |
| FieldMismatches | Khóa khớp nhưng trường lệch |
| CuratedOrders_Approved | Dữ liệu được phép nạp báo cáo sau kiểm soát |

Tên query chỉ là gợi ý. Không nạp các query ngoại lệ vào báo cáo như thể chúng là dữ liệu kinh doanh đã được duyệt.

## 12. Những sai lệch có thể bị bỏ sót nếu chỉ so sánh tổng

### 12.1. Tổng bằng nhau nhưng khóa khác nhau

Giả sử bảng đích bỏ A008 trị giá 180.000 và thêm một dòng A013 trị giá 180.000. Tổng tiền vẫn bằng nguồn, nhưng tập khóa đã khác.

Chỉ số tổng không phát hiện được; **Anti Join** sẽ thấy:

- A008 chỉ có ở nguồn.
- A013 chỉ có ở đích.

### 12.2. Số dòng bằng nhau nhưng một khóa lặp và một khóa thiếu

Đây chính là tình huống CuratedOrders:

- Row count: 12 = 12.
- Distinct sale_id: 12 so với 11.
- A004 duplicate.
- A008 missing.

Số dòng bằng nhau **không chứng minh** hai bảng tương đương.

### 12.3. Số đơn bằng nhau nhưng tiền lệch

Số dòng COMPLETED ở hai bảng đều là 11, nhưng A010 tăng 5.000, trong khi A004 lặp và A008 thiếu tạo thêm chênh lệch.

Cần so sánh cả **count** và **sum**; hai measure kiểm tra hai khía cạnh khác nhau.

### 12.4. Tổng tiền bằng nhau nhưng phân nhóm sai

Nếu một đơn bị gán nhầm store_id từ S01 sang S02 nhưng amount không đổi:

- Tổng toàn công ty không đổi.
- Tổng theo cửa hàng thay đổi.
- Số dòng và số khóa có thể vẫn đúng.

Vì vậy cần so sánh **store_id, product_id, category hoặc các trường phân loại quan trọng** theo khóa, không chỉ tiền.

### 12.5. Khác biệt có chủ đích không phải lỗi

Ví dụ bảng CuratedOrders loại đơn CANCELLED theo định nghĩa nghiệp vụ. Khi đó so sánh row count thô với SourceOrders có thể tạo chênh lệch hợp lệ.

Cách làm đúng:

- Định nghĩa phạm vi so sánh trước.
- Có cột/điều kiện ghi rõ các trạng thái được bao gồm.
- Đối chiếu trên cùng phạm vi hoặc giải thích phần bị loại.
- Giữ số liệu kiểm soát cả **trước và sau lọc** nếu cần truy vết.

Không “sửa” bảng đích để khớp bảng nguồn khi bước biến đổi có yêu cầu loại bản ghi hợp lệ.

## 13. Tổ chức trang Controls để người khác sử dụng được

### 13.1. Khối thông tin đầu trang

Hiển thị:

| Thuộc tính | Ví dụ |
|---|---|
| Tên kiểm soát | SourceOrders vs CuratedOrders |
| Kỳ dữ liệu | 01/01/2026–31/03/2026 |
| Grain | Một dòng/một sale_id |
| Khóa đối chiếu | sale_id |
| Đơn vị tiền | VND |
| Nguồn | Hệ thống bán hàng |
| Mốc cập nhật nguồn | Timestamp thực tế |
| Thời điểm chạy kiểm soát | Timestamp thực tế |
| Tolerance tiền | 0 VND trong bộ mẫu |
| Người phụ trách | Owner của quy trình |

Không dùng timestamp minh họa như dữ liệu thực. Trong workbook triển khai, giá trị này cần được ghi tự động hoặc nhập theo quy trình kiểm soát.

### 13.2. Khối KPI kiểm soát

Có thể đặt thẻ:

- **Source rows:** 12.
- **Target rows:** 12.
- **Source distinct keys:** 12.
- **Target distinct keys:** 11.
- **Duplicate excess rows:** 1.
- **Missing keys:** 1.
- **Target-only keys:** 0.
- **Field mismatches:** 1.
- **Completed amount delta:** +75.000 VND.
- **Overall status:** FAIL.

### 13.3. Danh sách ngoại lệ cần hành động

| Exception type | sale_id | Chi tiết | Hướng xử lý |
|---|---|---|---|
| DUPLICATE | A004 | Có 2 dòng ở CuratedOrders | Kiểm tra bước nạp/merge |
| MISSING | A008 | Có ở SourceOrders, không có ở đích | Kiểm tra điều kiện lọc/loại |
| AMOUNT_MISMATCH | A010 | Nguồn 90.000, đích 95.000 | Kiểm tra quy tắc tính/biến đổi |

Một danh sách ngoại lệ tốt có **mã khóa, trường, giá trị nguồn, giá trị đích, loại lỗi, người xử lý, trạng thái và ghi chú**. Tránh chỉ ghi “dữ liệu sai” mà không có dòng để tìm.

### 13.4. Quy tắc màu và khả năng đọc

- Có thể dùng đỏ cho FAIL, vàng cho REVIEW và xanh cho PASS.
- Luôn có **nhãn chữ** đi cùng màu.
- Không dùng màu làm cách duy nhất để truyền đạt trạng thái.
- Giữ số tiền ở dạng Number; đặt đơn vị ở tiêu đề.
- Định dạng số, ngày và mã nhất quán.
- Không ẩn hàng lỗi chỉ để trang tổng quan trông sạch.

## 14. Thiết lập quy tắc dung sai và phân loại sai khác

Không phải mọi chênh lệch đều có cùng mức độ.

### 14.1. Dung sai phải có chủ sở hữu

Ví dụ:

- Khóa giao dịch trùng: dung sai **0** nếu grain yêu cầu một dòng/một đơn.
- Khóa thiếu: dung sai **0** nếu phạm vi hai bảng phải đồng nhất.
- Sai trạng thái: dung sai **0** với KPI dùng trạng thái đã duyệt.
- Chênh lệch tiền VND nguyên: **0 VND** trong bộ mẫu.
- Sai khác do làm tròn ngoại tệ: có thể có tolerance được phê duyệt và tài liệu hóa.

Không tự đặt tolerance 10.000 VND chỉ vì số liệu đang lệch 5.000 VND.

### 14.2. Phân loại mức độ

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Khóa trùng gây nhân tiền, thiếu nhiều giao dịch, sai kỳ | Chặn phát hành |
| High | Một số khóa orphan hoặc amount mismatch ảnh hưởng KPI | Điều tra và phê duyệt trước phát hành |
| Medium | Khác nhãn mô tả không ảnh hưởng phép tính | Sửa theo SLA |
| Informational | Dòng mới được dự kiến loại theo quy tắc | Ghi nhận, lưu lý do |

Mức độ phải dựa trên **tác động nghiệp vụ và chính sách kiểm soát**; không suy ra chỉ từ số lượng ngoại lệ.

### 14.3. Phân biệt lỗi với cảnh báo

- **FAIL:** Vi phạm một điều kiện bắt buộc.
- **REVIEW:** Có ngoại lệ được phép nhưng cần người chịu trách nhiệm duyệt.
- **INFO:** Khác biệt đã giải thích, được ghi nhận.
- **PASS:** Tất cả kiểm tra bắt buộc đạt.

Một dòng bị loại có lý do không nhất thiết là FAIL. Nhưng lý do phải được ghi lại và có thể truy vết, không chỉ là lời giải thích miệng.

## 15. Các lỗi thường gặp khi xây trang kiểm soát

### 15.1. Chỉ so sánh ROWS

Hai bảng đều 12 dòng nhưng A004 lặp và A008 thiếu. Bổ sung distinct count, duplicate và anti-join.

### 15.2. Dùng COUNTA thay cho kiểm tra khóa hợp lệ

COUNTA đếm ô không trống, nhưng một mã có thể là khoảng trắng, sai kiểu hoặc không tồn tại ở bảng đối chiếu. Cần kiểm tra nội dung và kiểu.

### 15.3. Dùng DISTINCTCOUNT để che lỗi duplicate

Distinct count có thể cho biết số khóa phân biệt, nhưng không thay thế danh sách các dòng trùng. Giữ cả số khóa phân biệt và dòng trùng vượt.

### 15.4. Chạy XLOOKUP trước khi kiểm tra khóa trùng

XLOOKUP chỉ trả một kết quả. Nó có thể làm người kiểm tra bỏ qua những bản ghi trùng còn lại. Hãy kiểm tra target_count trước.

### 15.5. Merge rồi mới phát hiện cardinality sai

Nếu bảng phải có khóa trùng, Merge có thể nhân dòng fact khi expand. Group By kiểm tra khóa chiều trước khi Merge và so row count trước/sau.

### 15.6. So sánh hai bảng không cùng kỳ

Một bảng đến hết 31/03, bảng kia đến 30/03. Chênh lệch có thể do dữ liệu chưa đến chứ không phải mất bản ghi. Ghi rõ watermark và trạng thái hoàn tất kỳ.

### 15.7. Coi mọi khác biệt là lỗi

Bảng đích có thể loại đơn thử hoặc trạng thái không hợp lệ theo thiết kế. So sánh phải theo cùng định nghĩa hoặc tách rõ phần được loại.

### 15.8. Đối soát tiền nhưng bỏ qua đơn vị

Một bảng là VND, bảng khác là triệu VND hoặc USD. Tổng số khác nhau không phải do khóa. Kiểm tra currency_code, scale và tỷ giá trước khi kết luận.

### 15.9. Không kiểm tra bản ghi thay đổi giá trị

Khóa đủ và tổng gần nhau không chứng minh amount/status đúng từng dòng. So sánh trường theo khóa và kiểm tra chênh lệch có chủ đích.

### 15.10. Xóa ngoại lệ mà không lưu bằng chứng

Không xóa dòng trùng, khóa thiếu hoặc sai số trước khi lưu bản nguồn, danh sách lỗi và lý do xử lý. Nếu không, kiểm toán sau này không thể tái dựng nguyên nhân.

## 16. Quy trình vận hành sau mỗi lần refresh

Một quy trình lặp lại có thể gồm:

1. **Chốt đầu vào:** Lưu mốc thời gian, kỳ, nguồn và phiên bản trích xuất.
2. **Nạp nguồn:** Refresh SourceOrders và CuratedOrders theo đúng thứ tự.
3. **Kiểm tra cấu trúc:** Tên cột, kiểu dữ liệu, grain, khóa.
4. **Kiểm tra dòng:** Row count, blank keys, distinct keys, duplicate excess.
5. **Kiểm tra tập khóa:** Missing, target-only, matched.
6. **Kiểm tra nội dung:** Amount, status, store_id, order_date và các trường trọng yếu.
7. **Đối soát tổng:** Tổng tiền, số đơn, trạng thái và nhóm phân tích.
8. **Phân loại ngoại lệ:** Critical/High/Medium/Info và người xử lý.
9. **Phê duyệt:** Chỉ công bố khi trạng thái đạt chính sách.
10. **Lưu bằng chứng:** Thời điểm chạy, kết quả, danh sách lỗi, quyết định xử lý.

Không coi refresh thành công là kiểm soát thành công. Refresh chỉ cho biết dữ liệu đã được tải; trang kiểm soát mới cho biết dữ liệu có đạt các quy tắc đã đặt ra hay không.

## 17. Bài tập thực hành

Dùng **SourceOrders và CuratedOrders** ở mục 3. Đơn vị tiền VND; grain một dòng/một sale_id; trạng thái COMPLETED được tính vào giá trị đơn đủ điều kiện.

### Bài 1 — Đếm quy mô và khóa

1. Tính row count của hai bảng.
2. Tính số sale_id không trống.
3. Tính số sale_id phân biệt của từng bảng.
4. Tính số dòng trùng vượt của CuratedOrders.
5. Vì sao row count bằng nhau chưa đủ để kết luận hai bảng giống nhau?

### Bài 2 — Phân loại khóa

1. Liệt kê khóa có trong nguồn nhưng không có ở đích.
2. Liệt kê khóa chỉ có ở đích.
3. Khóa nào bị lặp trong đích?
4. Có bao nhiêu khóa khớp đúng một lần?
5. Vì sao cần kiểm tra duplicate trước khi XLOOKUP?

### Bài 3 — So sánh giá trị từng khóa

1. Tìm khóa có amount_vnd khác nhau.
2. Chênh lệch của khóa đó là bao nhiêu?
3. Vì sao A004 không nên được phân loại MATCH dù hai dòng đích có cùng giá trị 250.000?
4. Nêu các trường khác cần so sánh ngoài amount_vnd.

### Bài 4 — Đối soát tổng hợp

1. Tổng amount mọi trạng thái ở nguồn và đích là bao nhiêu?
2. Chênh lệch đích trừ nguồn là bao nhiêu?
3. Số dòng COMPLETED ở hai bảng có bằng nhau không?
4. Giá trị COMPLETED ở hai bảng chênh bao nhiêu?
5. Phân rã chênh lệch thành ba ngoại lệ A004, A008, A010.

### Bài 5 — Công thức kiểm soát

Viết công thức hoặc mô tả thao tác để:

1. Đếm khóa trống.
2. Đếm khóa phân biệt bằng UNIQUE/FILTER.
3. Đếm dòng trùng vượt.
4. Đếm số lần mỗi khóa nguồn xuất hiện trong bảng đích.
5. Tạo nhãn MISSING / DUPLICATE / MATCH / FIELD_MISMATCH.

### Bài 6 — Power Query

1. Dùng Group By thế nào để tìm khóa trùng?
2. Dùng Left Anti Join theo hướng nào để tìm missing keys?
3. Đảo hai bảng thế nào để tìm target-only keys?
4. Vì sao cần kiểm tra duplicate trước khi Merge và Expand?
5. Nêu hai trường hợp Remove Duplicates có thể làm mất thông tin cần giữ.

### Bài 7 — Thiết kế trạng thái PASS/FAIL

Một Controls page có row delta = 0, duplicate excess = 1, missing = 1, target-only = 0, field mismatch = 1, amount delta = +75.000 VND và tolerance = 0.

1. Row count có PASS không?
2. Tổng trạng thái có PASS không?
3. Những kiểm tra nào FAIL?
4. Nếu đổi tolerance thành 100.000 VND, có được coi toàn bộ trang là PASS không? Vì sao?

### Bài 8 — Thiết kế trang kiểm soát tái sử dụng

Đề xuất bố cục một sheet Controls có:

- Phạm vi/kỳ dữ liệu.
- Row count và distinct keys.
- Duplicate, missing, target-only.
- Field mismatch.
- Tổng tiền và KPI nghiệp vụ.
- Tolerance, trạng thái tổng.
- Danh sách ngoại lệ và người phụ trách.

Giải thích cách bạn phân biệt **dữ liệu chưa tải đủ**, **số 0 hợp lệ** và **khác biệt được phép theo nghiệp vụ**.

## 18. Gợi ý tự đối chiếu

### Bài 1

| Chỉ số | SourceOrders | CuratedOrders |
|---|---:|---:|
| Row count | 12 | 12 |
| Sale_id không trống | 12 | 12 |
| Sale_id phân biệt | 12 | 11 |
| Dòng trùng vượt | 0 | 1 |

Row count bằng nhau vì một khóa bị thiếu và một khóa khác bị lặp; số dòng không cho biết tập khóa có giống nhau không.

### Bài 2

- Missing in target: **A008**.
- Target-only: **không có**.
- Duplicate trong target: **A004**, xuất hiện 2 lần.
- Khớp đúng một lần: **10 khóa**.
- XLOOKUP trước khi kiểm tra duplicate có thể trả một dòng A004 và che dòng lặp còn lại.

### Bài 3

- Khóa có amount khác: **A010**.
- Source 90.000, target 95.000, chênh **+5.000 VND**.
- A004 là DUPLICATE vì target_count = 2, dù giá trị hai dòng giống nhau.
- Các trường cần so: order_date, store_id, status, amount_vnd, currency_code hoặc source_system nếu có.

### Bài 4

~~~text
Source total mọi trạng thái = 1.960.000 VND
Target total mọi trạng thái = 2.035.000 VND
Delta = +75.000 VND

Source COMPLETED = 11 dòng / 1.880.000 VND
Target COMPLETED = 11 dòng / 1.955.000 VND
Delta COMPLETED = +75.000 VND

A004 duplicate       +250.000
A008 missing         -180.000
A010 amount changed    +5.000
                     --------
Net delta             +75.000 VND
~~~

Số dòng COMPLETED bằng nhau nhưng tập sale_id phân biệt và tổng tiền không bằng nhau.

### Bài 5

Ví dụ:

~~~excel
=COUNTBLANK(SourceOrders[sale_id])
~~~

~~~excel
=IFERROR(ROWS(UNIQUE(FILTER(SourceOrders[sale_id];SourceOrders[sale_id]<>"")));0)
~~~

~~~excel
=COUNTIF(CuratedOrders[sale_id];"<>")
 - IFERROR(ROWS(UNIQUE(FILTER(CuratedOrders[sale_id];CuratedOrders[sale_id]<>"")));0)
~~~

Trong danh sách khóa nguồn, COUNTIF vào CuratedOrders bằng 0 là MISSING, lớn hơn 1 là DUPLICATE, bằng 1 thì tiếp tục so trường để phân biệt MATCH và FIELD_MISMATCH.

### Bài 6

- Group By theo sale_id, Count Rows, lọc row_count > 1.
- SourceOrders Left Anti CuratedOrders để tìm missing ở đích.
- CuratedOrders Left Anti SourceOrders để tìm target-only.
- Duplicate trước Merge có thể làm Expand nhân dòng; kiểm tra cardinality trước khi nối.
- Remove Duplicates có thể xóa một phiên bản lịch sử hoặc một dòng có giá trị khác; phải xác minh grain và ý nghĩa trước.

### Bài 7

- Row delta = 0: **PASS riêng kiểm tra số dòng**.
- Overall: **FAIL** vì duplicate, missing và field mismatch khác 0.
- Amount delta +75.000 với tolerance 0: **FAIL**.
- Tăng tolerance lên 100.000 chỉ có thể làm phép kiểm tra tiền đạt ngưỡng; nó **không xóa lỗi khóa trùng, thiếu và lệch trường**. Không được kết luận toàn trang PASS.

### Bài 8

Một bố cục phù hợp có phần đầu trang ghi **kỳ, nguồn, watermark, grain, khóa, đơn vị, tolerance**; phần giữa hiển thị thẻ row count, distinct, duplicate, missing, extra, mismatch, amount delta; phần dưới là bảng ngoại lệ có mã, loại lỗi, giá trị hai phía, owner, trạng thái và ghi chú.

Trạng thái kỳ nên đến từ thông tin completeness hoặc watermark của pipeline. Nếu kỳ đã chốt và không có giao dịch, 0 có thể là số đúng. Nếu chưa nạp đủ, hiển thị NOT_READY/OPEN_PARTIAL. Khác biệt được phép phải có quy tắc và người phê duyệt; không gộp chúng vào lỗi hoặc tự chuyển thành PASS.

## Ghi nhớ để áp dụng

Một trang kiểm soát số liệu đáng tin cần nhìn dữ liệu ở nhiều cấp: **số dòng**, **khóa không trống**, **khóa phân biệt**, **khóa trùng**, **khóa thiếu/thừa**, **nội dung từng bản ghi** và **tổng hợp KPI**. Mỗi phép kiểm tra phát hiện một kiểu lỗi riêng; không phép nào thay thế được toàn bộ các phép còn lại.

Trước khi phát hành báo cáo, hãy xác nhận: **hai bảng cùng grain và cùng phạm vi chưa? Khóa có duy nhất và không trống không? Có mã nào chỉ xuất hiện ở một phía? Những khóa khớp có cùng giá trị và trạng thái? Tổng tiền và số đơn có đối soát theo cùng quy tắc? Ngoại lệ đã có người chịu trách nhiệm và bằng chứng xử lý chưa?**

Khi trang Controls trả lời được những câu hỏi đó sau mỗi lần refresh, nhóm BI có thể phát hiện sai lệch sớm, giải thích được chênh lệch và cung cấp dữ liệu đáng tin cậy hơn cho quyết định kinh doanh.
