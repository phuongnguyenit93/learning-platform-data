# Kiểm chứng công thức mảng và QUERY bằng số hàng, khóa và tổng sau làm tròn

Một báo cáo Google Sheets có thể hiển thị tổng tiền hợp lý nhưng vẫn bỏ sót giao dịch, đếm trùng mã hoặc cộng sai do làm tròn ở sai cấp. Chẳng hạn, hàm QUERY trả về bốn nhóm tháng/kênh và tổng số tiền nhìn có vẻ đúng, nhưng một TxnID bị lặp, một CustomerID bị để trống hoặc các dòng được làm tròn trước khi cộng có thể khiến báo cáo không còn khớp với nguồn.

Trong **BUSINESS_INTELLIGENCE**, bảng tính không chỉ là nơi nhập và trình bày số liệu. Nó còn là một lớp kiểm tra trước khi chỉ số được đưa vào dashboard hoặc hệ thống BI. Bài thuộc chương **Google Sheets** và hướng dẫn kết hợp **ARRAYFORMULA, UNIQUE, FILTER và QUERY** để tự động tạo cột hỗ trợ, tổng hợp dữ liệu, sau đó kiểm chứng bằng **số dòng, khóa duy nhất, số dòng thiếu mã và tổng tiền trước/sau làm tròn**.

Bài sử dụng mười giao dịch **giả định**, có chín dòng PAID, một dòng CANCELLED và một dòng PAID thiếu CustomerID. Mọi số tiền đều là **VND**. Các số liệu chỉ dùng để học cách kiểm tra công thức và tổng hợp; không phải dữ liệu hay định nghĩa KPI của một doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Dùng **ARRAYFORMULA** để tạo cột MonthKey và số tiền làm tròn cho nhiều dòng mà không phải sao chép công thức thủ công.
2. Dùng **FILTER, UNIQUE và SORT** để tạo danh mục khóa, đồng thời phân biệt số dòng với số khóa khác nhau.
3. Viết **QUERY** với where, group by, order by, count, sum và tham số header phù hợp.
4. Kiểm tra số dòng nguồn, số dòng PAID, số khóa giao dịch duy nhất, số CustomerID duy nhất và số dòng thiếu mã.
5. Đối chiếu tổng từ QUERY với **SUMIFS** và phép tính độc lập trên dữ liệu nguồn.
6. Phân biệt **làm tròn từng dòng trước khi cộng** với **cộng số gốc rồi mới làm tròn tổng**.
7. Nhận biết lỗi kiểu dữ liệu, header, mảng không mở rộng, chuỗi ngày, số lưu dạng văn bản và giới hạn suy luận kiểu của QUERY.
8. Thiết lập checklist trước khi đưa bảng tổng hợp Google Sheets vào báo cáo BI.

## 1. Xác định câu hỏi kiểm toán trước khi viết công thức

### 1.1. Bốn câu hỏi cần trả lời

Với một bảng giao dịch, người kiểm tra cần biết:

- **Có bao nhiêu dòng?** Đếm bản ghi theo grain nguồn.
- **Có bao nhiêu khóa khác nhau?** Đếm mã giao dịch duy nhất, không đếm số lần xuất hiện.
- **Có bao nhiêu dòng hợp lệ theo KPI?** Ví dụ Status = PAID và có CustomerID.
- **Tổng tiền được tính theo chính sách nào?** Cộng số gốc, làm tròn từng dòng hay làm tròn sau khi tổng hợp.

Các câu hỏi này không thể thay thế cho nhau. Một bảng có 10 dòng không chứng minh có 10 giao dịch duy nhất; có 9 dòng PAID cũng không chứng minh có 9 khách hàng; tổng tiền sau làm tròn không nhất thiết bằng tổng các dòng đã làm tròn riêng.

### 1.2. Chốt grain và định nghĩa chỉ số

Trong bộ mẫu:

- **Một dòng là một giao dịch**, định danh bằng TxnID.
- TxnID phải không rỗng và duy nhất trong nguồn.
- CustomerID có thể rỗng nếu giao dịch chưa được gắn mã khách; dòng này phải được theo dõi chất lượng riêng.
- Status = PAID được tính vào **Paid Amount**.
- Status = CANCELLED không được tính vào Paid Amount, dù dòng vẫn có AmountVND.
- AmountVND là số tiền nguồn của một giao dịch, đơn vị VND.

Chỉ số chính:

**Paid Amount Raw = tổng AmountVND của các dòng Status = PAID.**

Bài còn tạo hai cách thể hiện theo nghìn VND, làm tròn đến **1.000 VND gần nhất**:

- **Rounded per row:** làm tròn từng giao dịch về bội số 1.000 VND rồi mới cộng.
- **Rounded grand total:** cộng AmountVND gốc của tất cả dòng PAID rồi làm tròn tổng về bội số 1.000 VND.

Hai cách này trả lời hai quy tắc khác nhau. Không chọn cách nào chỉ vì nó làm số trông gọn hơn; phải theo chính sách tài chính/nghiệp vụ được phê duyệt.

## 2. Bộ dữ liệu giao dịch thực hành

### 2.1. Mười dòng nguồn

Tạo sheet **Transactions** với các cột A:F:

| TxnID | TxnDate | CustomerID | Channel | Status | AmountVND |
|---|---|---|---|---|---:|
| **T001** | 02/11/2026 | C001 | WEB | PAID | **125.110** |
| **T002** | 03/11/2026 | C002 | APP | PAID | **125.210** |
| **T003** | 05/11/2026 | C001 | WEB | PAID | **125.310** |
| **T004** | 07/11/2026 | C003 | APP | PAID | **125.410** |
| **T005** | 10/11/2026 | C002 | WEB | PAID | **125.490** |
| **T006** | 12/11/2026 | C004 | APP | CANCELLED | **500.000** |
| **T007** | 01/12/2026 | C003 | WEB | PAID | **125.110** |
| **T008** | 03/12/2026 | C001 | APP | PAID | **125.210** |
| **T009** | 05/12/2026 | C005 | WEB | PAID | **125.310** |
| **T010** | 08/12/2026 | *(rỗng)* | APP | PAID | **125.410** |

Có **10 dòng nguồn**, trong đó **9 PAID** và **1 CANCELLED**. Dòng T010 được cố ý để CustomerID trống: giao dịch vẫn có trạng thái PAID và số tiền, nhưng chưa thể gán cho một khách có mã.

### 2.2. Kết quả kiểm soát dự kiến

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng nguồn theo TxnDate | **10** |
| Số TxnID khác nhau | **10** |
| Số TxnID rỗng | **0** |
| Số dòng PAID | **9** |
| Số dòng CANCELLED | **1** |
| Số dòng PAID có CustomerID | **8** |
| Số dòng PAID thiếu CustomerID | **1** |
| Số CustomerID duy nhất trong các dòng PAID có mã | **4** |

Các mã khách PAID có mã là **C001, C002, C003 và C005**. C004 chỉ thuộc giao dịch CANCELLED; T010 không có mã khách.

Tổng số tiền PAID:

\[
125.110+125.210+125.310+125.410+125.490
+125.110+125.210+125.310+125.410
=\mathbf{1.127.570\ VND}
\]

Tổng AmountVND của mọi dòng, bao gồm CANCELLED, là **1.627.570 VND**. Nếu báo cáo Paid Amount ra số này thì điều kiện Status chưa được áp dụng đúng.

### 2.3. Tổng theo tháng và kênh để đối chiếu

| MonthKey | Channel | Paid rows | Tổng gốc (VND) |
|---|---|---:|---:|
| **2026-11** | APP | **2** | **250.620** |
| **2026-11** | WEB | **3** | **375.910** |
| **2026-12** | APP | **2** | **250.620** |
| **2026-12** | WEB | **2** | **250.420** |
| **Tổng** | | **9** | **1.127.570** |

Các dòng T001–T005 thuộc tháng 11; T007–T010 thuộc tháng 12. T006 là CANCELLED nên không nằm trong bảng tổng hợp PAID.

## 3. Chuẩn hóa dữ liệu nguồn trước khi dùng QUERY

### 3.1. Tạo hàng tiêu đề đúng một lần

Tại **Transactions!A1:F1**, nhập chính xác:

**TxnID | TxnDate | CustomerID | Channel | Status | AmountVND**

Nhập mười giao dịch vào **A2:F11**. Hãy kiểm tra:

- TxnID, CustomerID, Channel, Status là dữ liệu văn bản.
- TxnDate là ngày thực sự của Google Sheets, không phải chuỗi nhìn giống ngày.
- AmountVND là số, không gõ kèm chữ VND trong giá trị ô.
- Ô CustomerID của T010 thực sự trống; không nhập một dấu cách.
- Không có dòng tổng, dòng ghi chú hoặc hàng trống chen giữa dữ liệu.

Nếu dữ liệu đến từ CSV, xác nhận cách diễn giải ngày **dd/mm/yyyy** và dấu phân cách hàng nghìn theo locale của file. Chuỗi 02/11/2026 có thể bị hiểu thành ngày khác nếu locale nhập không phù hợp.

### 3.2. Kiểm tra khóa TxnID trước khi tổng hợp

Một giao dịch phải có một mã định danh duy nhất. Hai dòng cùng TxnID có thể khiến QUERY cộng tiền hai lần mà không báo lỗi. Trên sheet **Checks**, có thể dùng:

**Số dòng nguồn theo ngày:**

~~~excel
=COUNT(Transactions!B2:B11)
~~~

Kết quả: **10**. COUNT ở đây đồng thời kiểm tra TxnDate có phải giá trị ngày/số thực sự hay không.

**Số TxnID có mã:**

~~~excel
=COUNTA(Transactions!A2:A11)
~~~

Kết quả: **10**.

**Số TxnID khác nhau, bỏ ô rỗng:**

~~~excel
=COUNTUNIQUE(FILTER(Transactions!A2:A11,Transactions!A2:A11<>""))
~~~

Kết quả: **10**.

**Số mã bị lặp tính theo chênh lệch dòng và khóa duy nhất:**

~~~excel
=COUNTA(Transactions!A2:A11)-COUNTUNIQUE(FILTER(Transactions!A2:A11,Transactions!A2:A11<>""))
~~~

Kết quả: **0**.

**Số TxnID rỗng:**

~~~excel
=COUNTBLANK(Transactions!A2:A11)
~~~

Kết quả: **0**. Dùng vùng hữu hạn A2:A11 để không đếm những hàng trống phía dưới dữ liệu.

### 3.3. Đếm trạng thái và mã khách thiếu

**Số dòng PAID:**

~~~excel
=COUNTIF(Transactions!E2:E,"PAID")
~~~

Kết quả: **9**.

**Số dòng CANCELLED:**

~~~excel
=COUNTIF(Transactions!E2:E,"CANCELLED")
~~~

Kết quả: **1**.

**Số dòng PAID thiếu CustomerID:**

~~~excel
=COUNTIFS(Transactions!E2:E,"PAID",Transactions!C2:C,"")
~~~

Kết quả: **1** (T010).

**Số dòng PAID có CustomerID:**

~~~excel
=COUNTIFS(Transactions!E2:E,"PAID",Transactions!C2:C,"<>")
~~~

Kết quả: **8**.

Các số này phải thỏa:

**9 dòng PAID = 8 dòng có CustomerID + 1 dòng thiếu CustomerID.**

Đừng xóa T010 khỏi nguồn chỉ để làm số khách và số đơn khớp nhau. Phải giữ giao dịch, đánh dấu thiếu mã và báo cáo rõ phần chưa định danh.

### 3.4. Đếm khách duy nhất khác đếm dòng giao dịch

Danh mục CustomerID của các dòng PAID có mã:

~~~excel
=SORT(UNIQUE(FILTER(Transactions!C2:C,Transactions!E2:E="PAID",Transactions!C2:C<>"")))
~~~

Kết quả gồm:

- C001
- C002
- C003
- C005

Đếm số khách duy nhất:

~~~excel
=COUNTUNIQUE(FILTER(Transactions!C2:C,Transactions!E2:E="PAID",Transactions!C2:C<>""))
~~~

Kết quả: **4 khách có mã**.

Một khách có nhiều giao dịch nên **9 dòng PAID không tương đương 9 khách**. Tương tự, C004 không vào danh mục vì giao dịch duy nhất của C004 là CANCELLED.

## 4. Tạo cột hỗ trợ bằng ARRAYFORMULA

### 4.1. Cột MonthKey

Tại **G1**, đặt tiêu đề MonthKey. Tại **G2**, nhập một công thức:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",TEXT(B2:B,"yyyy-mm")))
~~~

Công thức áp dụng cho các dòng có TxnID:

- T001–T006 → 2026-11.
- T007–T010 → 2026-12.
- Dòng chưa có TxnID → để trống.

ARRAYFORMULA cho phép một công thức tạo kết quả cho nhiều dòng. Người dùng không cần sao chép công thức G2 xuống G11 mỗi khi có giao dịch mới, miễn vùng đầu ra được để trống và dữ liệu nguồn có ngày hợp lệ.

### 4.2. Cột RoundedAmountVND

Tại **H1**, đặt tiêu đề RoundedAmountVND. Tại **H2**, nhập:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",ROUND(F2:F,-3)))
~~~

Công thức làm tròn từng AmountVND đến **1.000 VND gần nhất**. Ví dụ:

| AmountVND | RoundedAmountVND |
|---:|---:|
| 125.110 | **125.000** |
| 125.210 | **125.000** |
| 125.310 | **125.000** |
| 125.410 | **125.000** |
| 125.490 | **125.000** |

Tất cả chín dòng PAID trong bộ mẫu đều được làm tròn thành **125.000 VND**. Dòng CANCELLED T006 có RoundedAmountVND = 500.000 nhưng vẫn phải loại khỏi Paid Amount bằng điều kiện Status.

### 4.3. Vùng đầu ra mảng phải trống

Trong Google Sheets, ARRAYFORMULA đặt ở G2 hoặc H2 sẽ trả kết quả xuống các ô bên dưới. Nếu G3/G4 hoặc H3/H4 đã có nội dung, công thức có thể báo **#REF!** với thông báo kết quả mảng không thể mở rộng vì sẽ ghi đè dữ liệu.

Quy tắc thực hành:

- Chỉ đặt công thức mảng ở **ô đầu vùng**.
- Xóa nội dung cũ trong vùng kết quả trước khi nhập công thức.
- Không nhập tay vào các ô G3:G hoặc H3:H đang thuộc kết quả mảng.
- Nếu cần ghi chú, đặt sang cột khác hoặc sheet khác.
- Khi thêm giao dịch, kiểm tra kết quả mảng đã bao gồm dòng mới.

Google Sheets không dùng toán tử tham chiếu spill A2# như Excel. Hãy tham chiếu vùng kết quả theo cột hoặc dùng FILTER/QUERY trực tiếp theo nhu cầu.

### 4.4. Kiểm tra MonthKey và cột làm tròn

**Đếm số dòng có MonthKey:**

~~~excel
=COUNTIF(G2:G,"2026-11")+COUNTIF(G2:G,"2026-12")
~~~

Kết quả: **10** dòng, bao gồm cả CANCELLED.

**Kiểm tra số tiền làm tròn có kiểu số:**

~~~excel
=COUNT(H2:H11)
~~~

Kết quả: **10**. Nếu nhỏ hơn 10, kiểm tra công thức mảng, AmountVND dạng text hoặc dữ liệu trống.

## 5. Dùng QUERY để tổng hợp theo tháng và kênh

### 5.1. Cú pháp QUERY

Cú pháp tổng quát:

~~~excel
=QUERY(data, query, [headers])
~~~

| Đối số | Ý nghĩa | Ví dụ |
|---|---|---|
| **data** | Vùng dữ liệu nguồn | Transactions!A1:H11 |
| **query** | Câu lệnh theo Google Visualization Query Language | select G, D, sum(F) ... |
| **headers** | Số hàng tiêu đề trong data | 1 nếu hàng đầu là header |

QUERY có cú pháp giống SQL ở một số phần, nhưng đây là **Google Visualization Query Language**, không phải SQL đầy đủ. Không mặc định mọi hàm, cú pháp JOIN, CTE hoặc kiểu ép dữ liệu của SQL đều dùng được trong QUERY.

Với vùng A1:H11, hàng 1 chứa tên cột nên tham số header là **1**. Nếu đưa vùng bắt đầu ở A2:H11 không có header, tham số là **0**. Khi bỏ qua tham số này, Sheets phải suy đoán số hàng tiêu đề; để báo cáo ổn định, hãy chỉ định rõ.

### 5.2. QUERY theo MonthKey và Channel

Tại **J1**, nhập:

~~~excel
=QUERY(
    Transactions!A1:H11,
    "select G, D, count(A), sum(F), sum(H)
     where E = 'PAID'
     group by G, D
     order by G, D
     label G 'MonthKey',
           D 'Channel',
           count(A) 'PaidRows',
           sum(F) 'RawAmountVND',
           sum(H) 'RoundedRowsAmountVND'",
    1
)
~~~

Giải thích:

- select G, D: lấy MonthKey và Channel.
- count(A): đếm TxnID có giá trị trong từng nhóm; trong bài TxnID đều có mã.
- sum(F): cộng AmountVND gốc.
- sum(H): cộng RoundedAmountVND đã làm tròn từng dòng.
- where E = 'PAID': loại dòng CANCELLED.
- group by G, D: gom theo tháng và kênh.
- order by G, D: sắp theo tháng rồi kênh.
- label: đặt nhãn cột kết quả.
- Tham số cuối 1: vùng data có một hàng header.

Kết quả kỳ vọng:

| MonthKey | Channel | PaidRows | RawAmountVND | RoundedRowsAmountVND |
|---|---|---:|---:|---:|
| 2026-11 | APP | **2** | **250.620** | **250.000** |
| 2026-11 | WEB | **3** | **375.910** | **375.000** |
| 2026-12 | APP | **2** | **250.620** | **250.000** |
| 2026-12 | WEB | **2** | **250.420** | **250.000** |

Tổng PaidRows = **9**; tổng RawAmountVND = **1.127.570**; tổng RoundedRowsAmountVND = **1.125.000**.

### 5.3. QUERY theo tháng mà không tách kênh

Nếu chỉ cần tổng theo tháng:

~~~excel
=QUERY(
    Transactions!A1:H11,
    "select G, count(A), sum(F), sum(H)
     where E = 'PAID'
     group by G
     order by G
     label G 'MonthKey',
           count(A) 'PaidRows',
           sum(F) 'RawAmountVND',
           sum(H) 'RoundedRowsAmountVND'",
    1
)
~~~

Kết quả:

| MonthKey | PaidRows | RawAmountVND | RoundedRowsAmountVND |
|---|---:|---:|---:|
| **2026-11** | **5** | **626.530** | **625.000** |
| **2026-12** | **4** | **501.040** | **500.000** |
| **Tổng** | **9** | **1.127.570** | **1.125.000** |

### 5.4. QUERY lọc theo ngày

Nếu muốn chỉ lấy PAID trong tháng 11, có thể lọc trực tiếp cột TxnDate:

~~~excel
=QUERY(
    Transactions!A1:H11,
    "select A, B, C, D, F
     where E = 'PAID'
       and B >= date '2026-11-01'
       and B < date '2026-12-01'
     order by B, A",
    1
)
~~~

Google Visualization Query Language sử dụng literal ngày dạng date 'yyyy-mm-dd'. Cột B phải là ngày thực sự. Nếu B là chuỗi văn bản, điều kiện ngày có thể không hoạt động như mong đợi.

Khoảng ngày **từ đầu tháng đến trước ngày đầu tháng sau** giúp bao gồm mọi ngày trong tháng, kể cả khi nguồn được chuyển thành DateTime có giờ. Tuy nhiên quan hệ kiểu dữ liệu và múi giờ vẫn phải được chuẩn hóa trước khi lọc.

### 5.5. QUERY không tự kiểm tra khóa duy nhất

Nếu hai dòng cùng TxnID, count(A) vẫn đếm cả hai dòng và sum(F) vẫn cộng cả hai AmountVND. QUERY không tự hiểu một trong hai là bản ghi trùng cần bỏ.

Vì vậy phải chạy kiểm tra khóa **trước hoặc song song** với QUERY:

- Số dòng nguồn.
- Số TxnID duy nhất.
- Số TxnID rỗng.
- Số bản ghi trùng.
- Số dòng PAID và CANCELLED.

Một bảng tổng hợp đẹp không thay cho kiểm tra tính duy nhất của khóa.

## 6. Kiểm chứng QUERY bằng số hàng và khóa

### 6.1. Đối chiếu số dòng QUERY với nguồn

Từ bảng QUERY theo tháng/kênh, tổng PaidRows là:

~~~excel
=SUM(L2:L)
~~~

Giả sử QUERY bắt đầu ở J1, cột L là PaidRows. Kết quả phải là **9**.

Đối chiếu với nguồn:

~~~excel
=COUNTIF(Transactions!E2:E,"PAID")
~~~

Kết quả cũng phải là **9**.

Nếu QUERY có 8 dòng trong khi nguồn có 9 dòng PAID, có thể có:

- MonthKey rỗng hoặc không được tạo.
- Channel rỗng khiến nhóm không như dự kiến.
- Status không khớp chính xác vì có khoảng trắng hoặc cách viết khác.
- TxnID rỗng khiến count(A) không đếm dòng.
- QUERY đang dùng phạm vi nguồn thiếu dòng.
- Kiểu dữ liệu lẫn lộn khiến một số giá trị bị coi như null.

### 6.2. Đếm dòng khác đếm khóa duy nhất

**Số dòng PAID:**

~~~excel
=COUNTIF(Transactions!E2:E,"PAID")
~~~

Kết quả **9**.

**Số TxnID duy nhất trên toàn nguồn:**

~~~excel
=COUNTUNIQUE(FILTER(Transactions!A2:A,Transactions!A2:A<>""))
~~~

Kết quả **10**.

**Số CustomerID duy nhất của PAID có mã:**

~~~excel
=COUNTUNIQUE(FILTER(Transactions!C2:C,Transactions!E2:E="PAID",Transactions!C2:C<>""))
~~~

Kết quả **4**.

Các con số khác nhau vì chúng đo những đối tượng khác nhau: 9 giao dịch PAID, 10 mã giao dịch duy nhất toàn nguồn (bao gồm một giao dịch CANCELLED) và 4 mã khách hàng duy nhất có giao dịch PAID.

### 6.3. Tạo cột kiểm tra khóa trùng

Có thể thêm cột **TxnIDCount** ở I1. Tại I2 nhập:

~~~excel
=ARRAYFORMULA(IF(A2:A="","",COUNTIF(A2:A,A2:A)))
~~~

Với bộ dữ liệu sạch, mỗi dòng có kết quả **1**. Nếu một TxnID xuất hiện hai lần, cả hai dòng có thể trả **2**.

Nếu công thức mảng COUNTIF trên phạm vi lớn gây chậm hoặc khó kiểm soát, dùng công thức ở một cột kiểm tra riêng rồi sao chép xuống:

~~~excel
=IF(A2="","",COUNTIF($A$2:$A,A2))
~~~

**Số dòng có TxnIDCount lớn hơn 1** là số dòng tham gia khóa trùng, không nhất thiết là số mã trùng khác nhau. Phải phân biệt số dòng lỗi với số khóa bị trùng.

### 6.4. Thử lỗi trùng có kiểm soát

Trên **bản sao thực hành**, đổi TxnID của T010 thành **T009**. Khi đó:

- Số dòng nguồn theo ngày vẫn là **10**.
- Số TxnID có mã vẫn là **10**.
- Số TxnID duy nhất giảm còn **9**.
- Chênh lệch giữa số mã có giá trị và số khóa duy nhất tăng lên **1**.
- QUERY theo tháng/kênh vẫn có thể cộng đủ cả 9 dòng PAID và trả số tiền cao hơn thực tế nếu hai dòng trùng được cộng cả hai.

Khôi phục TxnID T010 sau thử nghiệm. Không xóa một bản ghi trùng mà chưa xác minh nguồn gốc; có thể đó là hai sự kiện khác nhau bị gán cùng mã hoặc cùng một giao dịch được nạp lặp. Phải có quy tắc xử lý và bằng chứng nguồn.

## 7. Đối chiếu tổng tiền bằng SUMIFS

### 7.1. Tổng PAID trên dữ liệu nguồn

Tổng AmountVND gốc PAID:

~~~excel
=SUMIFS(Transactions!F2:F,Transactions!E2:E,"PAID")
~~~

Kết quả: **1.127.570 VND**.

Tổng AmountVND của mọi trạng thái:

~~~excel
=SUM(Transactions!F2:F)
~~~

Kết quả: **1.627.570 VND**.

Chênh lệch **500.000 VND** chính là dòng T006 CANCELLED. Nếu QUERY không lọc Status, tổng sẽ thành **1.627.570**, không phải Paid Amount.

### 7.2. Đối chiếu theo tháng

**Tháng 11/2026:**

~~~excel
=SUMIFS(
    Transactions!F2:F,
    Transactions!E2:E,"PAID",
    Transactions!G2:G,"2026-11"
)
~~~

Kết quả: **626.530 VND**.

**Tháng 12/2026:**

~~~excel
=SUMIFS(
    Transactions!F2:F,
    Transactions!E2:E,"PAID",
    Transactions!G2:G,"2026-12"
)
~~~

Kết quả: **501.040 VND**.

Cộng hai tháng: **626.530 + 501.040 = 1.127.570 VND**. Tổng theo QUERY phải khớp SUMIFS ở cùng điều kiện, cùng kỳ và cùng nguồn.

### 7.3. Đối chiếu theo tháng và kênh

| Nhóm | QUERY sum(F) | SUMIFS độc lập |
|---|---:|---:|
| 2026-11 / APP | **250.620** | **250.620** |
| 2026-11 / WEB | **375.910** | **375.910** |
| 2026-12 / APP | **250.620** | **250.620** |
| 2026-12 / WEB | **250.420** | **250.420** |

Ví dụ kiểm APP tháng 11:

~~~excel
=SUMIFS(
    Transactions!F2:F,
    Transactions!E2:E,"PAID",
    Transactions!G2:G,"2026-11",
    Transactions!D2:D,"APP"
)
~~~

Kết quả **250.620 VND**.

Công thức SUMIFS là phép kiểm độc lập về điều kiện nhóm, nhưng vẫn dùng cùng nguồn Transactions. Với báo cáo quan trọng, cần đối soát thêm với nguồn gốc hoặc hệ thống giao dịch để tránh cả QUERY và SUMIFS cùng bỏ sót một dòng do dữ liệu nguồn đã thiếu.

## 8. Làm tròn từng dòng và làm tròn sau tổng hợp

### 8.1. Hai phép tính không tương đương

Có hai quy tắc:

**A. Làm tròn từng dòng trước, rồi cộng:**

\[
T_{\text{row}}=\sum_{i=1}^{n}\operatorname{ROUND}(Amount_i,-3)
\]

**B. Cộng số gốc trước, rồi làm tròn tổng:**

\[
T_{\text{total}}=\operatorname{ROUND}\left(\sum_{i=1}^{n}Amount_i,-3\right)
\]

Với dữ liệu thực hành:

- Chín giao dịch PAID, mỗi dòng khi làm tròn đến 1.000 VND đều thành **125.000 VND**.
- Tổng các dòng đã làm tròn = **9 × 125.000 = 1.125.000 VND**.
- Tổng số gốc = **1.127.570 VND**.
- Làm tròn tổng số gốc đến 1.000 VND = **1.128.000 VND**.
- Chênh lệch = **3.000 VND**.

### 8.2. Công thức cho hai chính sách

**Cộng sau khi làm tròn từng dòng:**

~~~excel
=SUMIFS(Transactions!H2:H,Transactions!E2:E,"PAID")
~~~

Kết quả: **1.125.000 VND**.

**Cộng số gốc rồi làm tròn tổng:**

~~~excel
=ROUND(SUMIFS(Transactions!F2:F,Transactions!E2:E,"PAID"),-3)
~~~

Kết quả: **1.128.000 VND**.

**Chênh lệch hai phương pháp:**

~~~excel
=ROUND(SUMIFS(Transactions!F2:F,Transactions!E2:E,"PAID"),-3)
 - SUMIFS(Transactions!H2:H,Transactions!E2:E,"PAID")
~~~

Kết quả: **3.000 VND**.

Không dùng ROUND trong QUERY như thể đó là một hàm SQL bất kỳ nếu chưa xác minh cú pháp hỗ trợ. Tạo cột RoundedAmountVND bằng ARRAYFORMULA ở nguồn rồi QUERY sum(H) là cách rõ ràng và dễ kiểm tra.

### 8.3. Kết quả theo tháng

| MonthKey | Tổng gốc | Làm tròn từng dòng rồi cộng | Cộng gốc rồi làm tròn |
|---|---:|---:|---:|
| **2026-11** | **626.530** | **625.000** | **627.000** |
| **2026-12** | **501.040** | **500.000** | **501.000** |
| **Tổng** | **1.127.570** | **1.125.000** | **1.128.000** |

Nếu tổ chức muốn công bố theo nghìn VND, cần ghi rõ quy tắc:

- **Tổng số tiền chính thức** thường nên tính trên giá trị nguồn có độ chính xác được phê duyệt rồi làm tròn ở cấp báo cáo, trừ khi chính sách nghiệp vụ yêu cầu làm tròn từng dòng.
- **Làm tròn từng dòng** có thể phù hợp khi từng giao dịch phải được chốt/ghi nhận riêng theo quy tắc tiền tệ hoặc phân bổ cụ thể.
- Không cộng các số đã hiển thị làm tròn trên từng dòng rồi coi đó là tổng gốc nếu chính sách không nói vậy.

### 8.4. Làm tròn hiển thị khác làm tròn giá trị

Định dạng số trong Google Sheets chỉ thay cách nhìn, không thay giá trị lưu trữ. Hàm ROUND tạo ra giá trị số mới đã làm tròn.

Ví dụ:

- Ô F2 lưu **125.110**, định dạng có thể hiển thị 125.110 hoặc 125,1 nghìn tùy cách trình bày.
- Ô H2 chứa kết quả ROUND(F2,-3) = **125.000**.
- SUM(F2:F10) vẫn cộng số gốc.
- SUM(H2:H10) cộng số từng dòng đã làm tròn.

Khi so số giữa dashboard và bảng tính, hãy kiểm tra **measure đang dùng cột F hay H**, không chỉ nhìn số chữ số đang hiển thị.

## 9. Kiểm tra QUERY theo header, kiểu dữ liệu và locale

### 9.1. Tham số header ảnh hưởng nhãn kết quả

Với Transactions!A1:H11, hàng 1 là tiêu đề, nên dùng:

~~~excel
=QUERY(Transactions!A1:H11,"select G, D, sum(F) where E = 'PAID' group by G, D",1)
~~~

Nếu data bắt đầu ở hàng 2 và không chứa tiêu đề:

~~~excel
=QUERY(Transactions!A2:H11,"select Col7, Col4, sum(Col6) where Col5 = 'PAID' group by Col7, Col4",0)
~~~

Khi truyền một mảng tạo từ công thức hoặc vùng không có header, cách gọi Col1, Col2... thường phù hợp. Khi truyền range trên sheet, QUERY có thể dùng chữ cột như A, B, C. Không trộn nhầm Col1 với A theo một cách không nhất quán trong cùng query.

### 9.2. QUERY suy luận kiểu dữ liệu theo cột

QUERY xác định kiểu dữ liệu chủ đạo của từng cột. Nếu một cột trộn ngày thật với chuỗi, hoặc số với văn bản, các giá trị thuộc kiểu thiểu số có thể bị coi như null trong kết quả truy vấn.

Ví dụ lỗi:

- AmountVND có số 125110 nhưng một dòng nhập chuỗi "125.210 VND".
- TxnDate có ngày thật, một số dòng là chuỗi "03/12/2026".
- Status có "PAID" và "PAID " có dấu cách cuối.
- CustomerID có mã dạng số trong một số dòng và dạng văn bản trong dòng khác, làm mất số 0 đầu.

Cách xử lý là **chuẩn hóa kiểu và danh mục ở nguồn**, không chỉ sửa câu QUERY. Có thể tạo cột kiểm tra/chuẩn hóa, nhưng phải giữ giá trị gốc để truy vết và không xóa ý nghĩa của mã.

### 9.3. Ngày, văn bản và số tiền

- Ngày phải là giá trị Date thực sự.
- Số tiền phải là Number, không kèm ký hiệu tiền trong giá trị.
- ID phải là Text nếu có thể chứa số 0 đầu hoặc ký tự.
- Status/Channel phải theo danh mục chuẩn.
- Ô rỗng và chuỗi rỗng do công thức cần được xử lý rõ.

Nếu nhập CSV, dùng đúng locale hoặc connector có bước chuyển kiểu tường minh. Không dùng VALUE/DATEVALUE trên toàn cột mà không thử trường hợp ngày mơ hồ theo locale.

### 9.4. Dấu phân cách đối số theo locale

Các công thức trong bài dùng **dấu phẩy** giữa đối số. Một số thiết lập Google Sheets dùng **dấu chấm phẩy**. Nếu công thức báo lỗi phân tích cú pháp:

1. Kiểm tra Locale trong **File → Settings**.
2. Đổi dấu phân cách đối số phù hợp.
3. Giữ nguyên nội dung chuỗi truy vấn QUERY, trong đó các dấu phẩy và dấu nháy thuộc ngôn ngữ truy vấn.
4. Kiểm tra định dạng ngày và số theo locale sau khi nhập.

Không thay dấu phẩy bên trong chuỗi QUERY một cách máy móc; chuỗi truy vấn có cú pháp riêng.

## 10. Tự động kiểm tra và cảnh báo sai lệch

### 10.1. Bảng Checks đề xuất

Tạo sheet **Checks** với các chỉ tiêu:

| Chỉ tiêu | Công thức kiểm | Kết quả mong đợi |
|---|---|---:|
| Source rows by date | =COUNT(Transactions!B2:B11) | **10** |
| Nonblank TxnID | =COUNTA(Transactions!A2:A11) | **10** |
| Unique TxnID | =COUNTUNIQUE(FILTER(Transactions!A2:A11,Transactions!A2:A11<>"")) | **10** |
| Duplicate gap | Nonblank TxnID − Unique TxnID | **0** |
| Blank TxnID | =COUNTBLANK(Transactions!A2:A11) | **0** |
| PAID rows | =COUNTIF(Transactions!E2:E11,"PAID") | **9** |
| CANCELLED rows | =COUNTIF(Transactions!E2:E11,"CANCELLED") | **1** |
| PAID with CustomerID | =COUNTIFS(Transactions!E2:E11,"PAID",Transactions!C2:C11,"<>") | **8** |
| PAID missing CustomerID | =COUNTIFS(Transactions!E2:E11,"PAID",Transactions!C2:C11,"") | **1** |
| Distinct paid customers | =COUNTUNIQUE(FILTER(Transactions!C2:C11,Transactions!E2:E11="PAID",Transactions!C2:C11<>"")) | **4** |
| Paid raw amount | =SUMIFS(Transactions!F2:F11,Transactions!E2:E11,"PAID") | **1.127.570** |
| Paid row-rounded amount | =SUMIFS(Transactions!H2:H11,Transactions!E2:E11,"PAID") | **1.125.000** |
| Paid rounded grand total | =ROUND(SUMIFS(Transactions!F2:F11,Transactions!E2:E11,"PAID"),-3) | **1.128.000** |

Các công thức trong bảng dùng vùng hữu hạn A2:A11 để khớp bộ mẫu. Khi mở rộng sản xuất, có thể dùng vùng mở như A2:A nhưng phải kiểm hiệu năng và tránh tính cả tiêu đề/ghi chú ngoài dữ liệu.

### 10.2. Đối soát tổng QUERY và SUMIFS

Giả sử QUERY đặt ở J1:N, kết quả gồm:

- J: MonthKey
- K: Channel
- L: PaidRows
- M: RawAmountVND
- N: RoundedRowsAmountVND

Có thể kiểm:

~~~excel
=SUM(L2:L)
~~~

Kết quả **9**.

~~~excel
=SUM(M2:M)
~~~

Kết quả **1.127.570**.

~~~excel
=SUM(N2:N)
~~~

Kết quả **1.125.000**.

Ba tổng phải khớp lần lượt với COUNTIF PAID, SUMIFS AmountVND và SUMIFS RoundedAmountVND từ nguồn. Nếu QUERY có thêm hàng tổng, hãy điều chỉnh vùng kiểm để không cộng cả hàng Grand Total một lần nữa.

### 10.3. Tạo trạng thái PASS/FAIL

Ví dụ một ô kiểm tra số tiền gốc:

~~~excel
=IF(
    SUM(M2:M)=SUMIFS(Transactions!F2:F11,Transactions!E2:E11,"PAID"),
    "PASS",
    "FAIL"
)
~~~

Kiểm số dòng:

~~~excel
=IF(
    SUM(L2:L)=COUNTIF(Transactions!E2:E11,"PAID"),
    "PASS",
    "FAIL"
)
~~~

Kiểm khóa:

~~~excel
=IF(
    COUNTA(Transactions!A2:A11)=COUNTUNIQUE(FILTER(Transactions!A2:A11,Transactions!A2:A11<>"")),
    "PASS",
    "FAIL"
)
~~~

Không gộp mọi kiểm tra thành một trạng thái PASS duy nhất nếu chưa biết lỗi thuộc phần nào. Nên hiển thị từng chỉ tiêu, trạng thái và chênh lệch để người phụ trách biết phải xử lý **dữ liệu, khóa, bộ lọc, công thức hay làm tròn**.

### 10.4. Khi nào phải chặn phát hành?

Nên dừng công bố tổng hợp chính thức khi:

- TxnID rỗng hoặc trùng mà chưa xử lý.
- Số dòng PAID giữa nguồn và QUERY không khớp.
- Tổng tiền gốc không khớp SUMIFS.
- Status hoặc Channel có giá trị ngoài danh mục.
- Ngày hoặc số tiền bị lưu dạng văn bản và QUERY có thể bỏ qua.
- Có dòng PAID thiếu CustomerID nhưng báo cáo lại tuyên bố đã phân bổ toàn bộ doanh số theo khách.
- Quy tắc làm tròn chưa được chủ KPI xác nhận.

Một số lỗi có thể được chấp nhận có điều kiện nếu báo cáo công bố rõ phạm vi và phần chưa xác định. Nhưng không được âm thầm biến lỗi thành số 0 hoặc bỏ dòng.

## 11. Khi dữ liệu tăng và nguồn được làm mới

### 11.1. ARRAYFORMULA tự mở rộng trên vùng nguồn đang có

ARRAYFORMULA với phạm vi mở như A2:A có thể áp dụng cho dòng mới khi người dùng thêm TxnID và ngày vào nguồn. Tuy nhiên:

- Công thức mảng cần vùng đầu ra trống.
- Dòng mới phải có dữ liệu nguồn hợp lệ.
- Không được ghi tay đè lên vùng kết quả.
- Nếu nguồn đến từ IMPORTRANGE, Form hoặc connector, phải xác minh nguồn đã cập nhật và được cấp quyền.
- Công thức có phạm vi toàn cột có thể ảnh hưởng hiệu năng ở file lớn; cân nhắc vùng hữu hạn hoặc thiết kế nạp dữ liệu phù hợp.

### 11.2. QUERY tự tính lại không đồng nghĩa nguồn ngoài đã mới

QUERY tính trên vùng data được tham chiếu. Nếu dữ liệu chưa được nạp vào Google Sheets, QUERY không thể tự lấy giao dịch từ ERP hoặc API.

Luồng vận hành:

~~~mermaid
flowchart TD
    A["Nguồn giao dịch / CSV / Form"] --> B["Nạp vào Transactions"]
    B --> C["Kiểm kiểu dữ liệu, TxnID và Status"]
    C --> D["ARRAYFORMULA tạo MonthKey và RoundedAmount"]
    D --> E["QUERY tổng hợp theo tháng/kênh"]
    E --> F["Đối soát số dòng, khóa và SUMIFS"]
    F --> G{"Tất cả kiểm tra đạt?"}
    G -->|Không| H["Dừng phát hành, xử lý lỗi nguồn hoặc công thức"]
    G -->|Có| I["Ghi kỳ, thời điểm cập nhật và công bố"]
~~~

Nếu dùng IMPORTRANGE, lần đầu cần cấp quyền kết nối; sau đó vẫn phải kiểm độ mới và phạm vi nguồn. Nếu dữ liệu nạp từ connector khác, theo dõi thời điểm refresh thành công và số dòng đã nhận.

### 11.3. Đừng cộng dồn các lần tải lặp

Một file CSV có thể được nạp lại hai lần, tạo các TxnID trùng. QUERY vẫn cộng cả hai lần. Trước khi append dữ liệu:

- Kiểm mã giao dịch trong batch mới.
- Kiểm giao dịch mới so với toàn bộ lịch sử.
- Xác định quy tắc upsert/replace theo khóa.
- Ghi thời điểm và nguồn nạp.
- Chạy lại kiểm khóa và tổng sau mỗi lần refresh.

Không dùng UNIQUE trên bảng kết quả để che giao dịch trùng trong fact; loại trùng cần dựa trên **quy tắc nghiệp vụ và bằng chứng nguồn**, không chỉ giữ dòng đầu.

### 11.4. Chuyển kết quả sang dashboard BI

Khi Google Sheets là nguồn cho Power BI, Tableau hoặc Looker:

- Dùng bảng nguồn và bảng tổng hợp có tên, schema ổn định.
- Công bố rõ số liệu RawAmountVND hay RoundedRowsAmountVND.
- Ghi điều kiện Status = PAID và định nghĩa kỳ.
- Kiểm khóa trước khi nạp vào mô hình.
- Kiểm refresh của connector/extract; QUERY thay đổi trong sheet không đảm bảo dashboard đã đọc phiên bản mới.
- Tránh dùng bảng đã làm tròn từng dòng làm nguồn tài chính chính thức nếu chính sách yêu cầu cộng số gốc.

Báo cáo BI cần dùng cùng định nghĩa KPI, grain, khóa và quy tắc làm tròn với bảng tính nguồn.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách kiểm/khắc phục |
|---|---|---|
| ARRAYFORMULA không mở rộng | Cột MonthKey hoặc RoundedAmount thiếu dòng mới | Dọn vùng output, kiểm ô đầu và nguồn |
| Mảng báo #REF! | Kết quả sẽ ghi đè ô đã có dữ liệu | Xóa nội dung chặn hoặc chuyển vùng kết quả |
| QUERY trả thiếu dòng | Header, phạm vi, Status hoặc kiểu dữ liệu sai | Kiểm A1:H11, tham số header, giá trị Status |
| QUERY cộng quá cao | Dòng CANCELLED hoặc giao dịch trùng được cộng | Kiểm where Status và TxnID |
| count(A) thấp hơn số dòng PAID | TxnID rỗng hoặc cột A có giá trị null | Kiểm khóa và dùng COUNTIF/COUNTA độc lập |
| COUNTUNIQUE nhỏ hơn số dòng | Có nhiều giao dịch cùng khóa hoặc đang đếm khách thay vì giao dịch | Xác định đúng khóa/grain |
| QUERY không nhóm đúng tháng | MonthKey sai kiểu hoặc ngày đầu vào là text | Kiểm Date thật và công thức TEXT |
| Tổng QUERY lệch SUMIFS | Khác điều kiện, phạm vi hoặc QUERY bỏ kiểu thiểu số | Đối chiếu từng nhóm, kiểm kiểu và filter |
| Số tiền bị thiếu | AmountVND có văn bản như 125.210 VND | Chuẩn hóa thành Number, không ghép ký hiệu vào giá trị |
| Status PAID có khoảng trắng không được tính | Khoảng trắng/ký tự ẩn | Chuẩn hóa danh mục, kiểm giá trị distinct |
| Tổng sau làm tròn không khớp | Một bên round từng dòng, bên kia round tổng | Ghi rõ chính sách và dùng đúng cột |
| Cộng hàng tổng của QUERY thêm lần nữa | Tổng bị nhân đôi | Kiểm vùng SUM chỉ lấy các dòng nhóm |
| QUERY dùng Col1 sai | Tham chiếu không đúng cấu trúc data | Phân biệt range có cột A/B với array Col1/Col2 |
| Dữ liệu mới không xuất hiện | Nguồn ngoài chưa refresh hoặc vùng tham chiếu thiếu | Kiểm connector, quyền và thời điểm nạp |
| Mã khách rỗng bị tính như khách | Danh mục distinct bị sai | FILTER CustomerID khác rỗng, báo dòng thiếu |
| Dùng kết quả QUERY làm nguồn rồi append lại vào nguồn | Dữ liệu bị lặp qua mỗi lần chạy | Tách sheet nguồn và sheet output |

## 13. Bài tập thực hành

Dùng **đúng mười dòng T001–T010** ở mục 2. Không tự thêm giao dịch khi tính các đáp án.

**Câu 1.** Phát biểu grain của bảng Transactions. Vì sao 10 dòng nguồn không đồng nghĩa 10 khách hàng duy nhất?

**Câu 2.** Viết công thức ARRAYFORMULA tạo MonthKey từ TxnDate và RoundedAmountVND làm tròn đến 1.000 VND. Hai công thức nên đặt ở ô nào?

**Câu 3.** Tính số dòng nguồn, số TxnID duy nhất, số dòng PAID, số dòng CANCELLED, số dòng PAID có CustomerID và số dòng PAID thiếu CustomerID.

**Câu 4.** Viết công thức tạo danh mục CustomerID duy nhất của các giao dịch PAID có mã. Kết quả có bao nhiêu mã và gồm những mã nào?

**Câu 5.** Viết QUERY tổng hợp theo MonthKey và Channel, có PaidRows, RawAmountVND và RoundedRowsAmountVND. Vì sao tham số header là 1?

**Câu 6.** Tính tổng RawAmountVND theo từng tháng và theo kênh. Đối chiếu với SUMIFS độc lập.

**Câu 7.** Tính Paid Amount Raw, tổng làm tròn từng dòng rồi cộng và tổng cộng trước rồi làm tròn đến 1.000 VND. Chênh lệch hai cách là bao nhiêu?

**Câu 8.** Nếu đổi TxnID của T010 thành T009 trên bản sao, số dòng nguồn và số khóa duy nhất thay đổi thế nào? QUERY có tự loại bản ghi trùng không?

**Câu 9.** Nếu T010 bị nhập CustomerID là một dấu cách thay vì để trống, điều gì có thể xảy ra với danh mục khách? Nêu cách chuẩn hóa và giữ dấu vết nguồn.

**Câu 10.** QUERY chỉ trả 8 PaidRows trong khi COUNTIF trả 9. Hãy liệt kê các bước chẩn đoán từ vùng data, header, Status, TxnID tới kiểu dữ liệu.

**Câu 11.** Một báo cáo hiển thị 1.125.000 VND và một báo cáo khác hiển thị 1.128.000 VND. Hai báo cáo có nhất thiết một cái sai không? Cần hỏi chủ KPI điều gì?

**Câu 12.** Khi dữ liệu được nạp bằng IMPORTRANGE hoặc connector, vì sao QUERY tự tính lại không chứng minh dữ liệu nguồn đã đầy đủ và mới nhất?

### Gợi ý tự đối chiếu

1. Một dòng là một giao dịch/TxnID. Một khách có thể có nhiều giao dịch; T010 còn thiếu CustomerID.
2. Tại **G2**: ARRAYFORMULA kết hợp IF và TEXT trên cột B; tại **H2**: ARRAYFORMULA kết hợp IF và ROUND trên cột F với số chữ số -3.
3. Nguồn **10** dòng; TxnID duy nhất **10**; PAID **9**; CANCELLED **1**; PAID có mã **8**; PAID thiếu mã **1**.
4. Dùng SORT(UNIQUE(FILTER(...))) với Status = PAID và CustomerID khác rỗng. Có **4 mã: C001, C002, C003, C005**.
5. Dùng QUERY ở mục 5.2. Data A1:H11 có một hàng header nên tham số cuối là **1**.
6. Tháng 11 **626.530 VND**; tháng 12 **501.040 VND**. Theo nhóm: 2026-11 APP **250.620**, WEB **375.910**; 2026-12 APP **250.620**, WEB **250.420**.
7. Paid raw **1.127.570 VND**; làm tròn từng dòng rồi cộng **1.125.000 VND**; cộng trước rồi làm tròn **1.128.000 VND**; chênh **3.000 VND**.
8. Số dòng theo ngày vẫn **10**, TxnID có mã vẫn **10**, TxnID duy nhất còn **9**. QUERY không tự loại trùng; nó cộng cả hai dòng nếu cả hai đều PAID.
9. Dấu cách có thể được coi là một giá trị văn bản khác rỗng, tạo khóa giả. Chuẩn hóa có kiểm soát (ví dụ TRIM nếu chính sách cho phép), giữ cột gốc và kiểm khóa sau chuẩn hóa.
10. Kiểm QUERY range có đủ 10 dòng, header=1, Status có đúng PAID, TxnID có rỗng không, MonthKey/Channel có null không, kiểu dữ liệu cột và điều kiện where. Đối chiếu từng nhóm với COUNTIFS/SUMIFS.
11. Không nhất thiết. Một cách làm tròn **từng dòng trước khi cộng**, cách kia **cộng số gốc rồi làm tròn tổng**. Chủ KPI phải xác nhận chính sách ghi nhận và cấp làm tròn.
12. QUERY chỉ xử lý dữ liệu đang có trong vùng được tham chiếu. Connector/IMPORTRANGE phải được cấp quyền và refresh; kiểm timestamp, số dòng và độ phủ nguồn trước khi phát hành.

### Checklist nghiệm thu Google Sheets

- [ ] Grain nguồn đã xác định: một dòng cho một giao dịch, TxnID là khóa.
- [ ] TxnID không rỗng, không trùng; đã đối chiếu số dòng với số khóa duy nhất.
- [ ] Status và Channel theo danh mục chuẩn; PAID/CANCELLED được phân biệt rõ.
- [ ] CustomerID rỗng được phát hiện và báo cáo riêng, không tính thành khách giả.
- [ ] TxnDate là Date thật, AmountVND là Number và locale nhập đã được kiểm.
- [ ] ARRAYFORMULA ở G2/H2 mở rộng đúng; vùng output không bị ô khác chặn.
- [ ] QUERY dùng đúng vùng, tham số header và các điều kiện where/group/order.
- [ ] PaidRows QUERY = **9**, bằng COUNTIF Status=PAID.
- [ ] Tổng QUERY theo tháng/kênh khớp SUMIFS độc lập: **1.127.570 VND**.
- [ ] Số CustomerID duy nhất của PAID có mã = **4**; có **1** dòng PAID thiếu mã.
- [ ] Đã phân biệt tổng làm tròn từng dòng **1.125.000 VND** với tổng gốc làm tròn **1.128.000 VND**.
- [ ] Chính sách làm tròn đã được chủ KPI xác nhận; không sửa tay số để ép khớp.
- [ ] Đã thử trường hợp TxnID trùng, CustomerID có khoảng trắng và số tiền lưu dạng text trên bản sao.
- [ ] Nguồn ngoài/IMPORTRANGE/connector đã refresh; số dòng, cutoff và thời điểm dữ liệu được ghi rõ.
- [ ] QUERY output không bị dùng làm nguồn append ngược vào Transactions.
- [ ] Báo cáo ghi định nghĩa KPI, đơn vị, phạm vi, trạng thái nguồn và người xác minh.

**Ghi nhớ:** **ARRAYFORMULA** giúp công thức áp dụng theo dòng; **UNIQUE/FILTER** giúp kiểm danh mục khóa theo điều kiện; **QUERY** giúp tổng hợp; nhưng độ tin cậy đến từ việc kiểm **số dòng, khóa duy nhất, dòng thiếu mã và tổng độc lập**. Với tiền, luôn ghi rõ đang **làm tròn từng giao dịch** hay **làm tròn sau khi cộng**. Một báo cáo chỉ đạt khi các con số khớp cùng grain, cùng điều kiện và cùng chính sách làm tròn.
