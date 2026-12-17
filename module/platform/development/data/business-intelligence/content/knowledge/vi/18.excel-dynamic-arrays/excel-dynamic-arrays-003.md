# Kết hợp UNIQUE và SORT để tạo danh mục khách hàng tự cập nhật

Một báo cáo **Business Intelligence (BI)** thường cần một **danh sách khách hàng duy nhất** để tạo bộ lọc, bảng tra cứu hoặc kiểm tra số khách phát sinh giao dịch. Dữ liệu bán hàng lại có thể chứa **nhiều đơn của cùng một khách**: nếu sao chép nguyên cột CustomerID rồi sắp xếp, danh mục sẽ lặp mã; nếu dùng **Remove Duplicates** một lần, danh mục có nguy cơ không bao gồm khách mới được thêm sau đó.

Trong Excel hiện đại, **UNIQUE** tạo danh sách các giá trị phân biệt và **SORT** sắp xếp kết quả. Khi công thức tham chiếu tới cột của **Excel Table**, đầu ra dạng **mảng động (*dynamic array*)** có thể tự thay đổi số dòng sau khi nguồn được cập nhật và workbook tính toán lại. Kết hợp thêm **FILTER**, người lập báo cáo có thể xác định rõ khách nào được đưa vào danh mục, ví dụ **chỉ khách có đơn thanh toán hợp lệ và có CustomerID**.

Bài thuộc chương **Mảng động trong Excel** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu, cập nhật báo cáo với **Excel, Power BI, Tableau hoặc Looker**. Bài tập dùng dữ liệu giả định để học cách tạo, kiểm tra và vận hành **danh mục khách hàng tự cập nhật**, không giả định rằng mọi khách trong nguồn đã được xác minh danh tính hoặc mọi đơn đều đủ điều kiện tính KPI.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **danh sách giao dịch** và **danh mục CustomerID duy nhất**, hiểu vì sao tên khách không luôn là khóa duy nhất.
2. Sử dụng **UNIQUE(array)** để loại trùng giá trị và **SORT(array)** để sắp xếp danh mục.
3. Kết hợp **FILTER → UNIQUE → SORT** để chọn đúng khách theo trạng thái và loại mã rỗng.
4. Hiểu vùng **spill**, toán tử **#**, lỗi **#SPILL!**, **#CALC!**, sự khác biệt giữa vùng nguồn Excel Table và vùng đầu ra mảng động.
5. Thiết lập báo cáo mở rộng khi thêm giao dịch mới, kiểm số khách duy nhất, số dòng và doanh số theo khách.
6. Kiểm tra khóa, kiểu dữ liệu, khoảng trắng, quyền truy cập, phiên bản và trạng thái làm mới trước khi dùng danh mục trong BI.

## 1. Vì sao cần danh mục khách hàng riêng từ giao dịch?

### 1.1. Grain quyết định câu hỏi đang trả lời

Một bảng bán hàng có thể có **một dòng mỗi đơn hàng**. Một khách đặt ba đơn sẽ xuất hiện ba lần. Khi đếm số dòng bằng **ROWS** hoặc **COUNTA**, ta đang đếm **bản ghi** chứ không phải **khách hàng duy nhất**.

| Dữ liệu | Grain | Dùng để trả lời |
|---|---|---|
| **tblOrders** | Một dòng cho một **OrderID** trong bộ mẫu | Số đơn, giá trị thanh toán, kênh và ngày |
| **Danh mục CustomerID từ đơn PAID** | Một dòng cho một **CustomerID khác rỗng** có ít nhất một đơn PAID | Những mã khách nào có đơn thanh toán? |
| **tblCustomers** nếu có | Một dòng cho một **CustomerID** trong hệ khách hàng được quản trị | Tên chuẩn, phân nhóm và thuộc tính của khách |
| **Danh mục khách toàn hệ thống** | Phụ thuộc hợp đồng định danh khách | Có bao nhiêu khách được quản lý, kể cả chưa mua? |

**Một danh sách UNIQUE lấy từ các đơn PAID không phải danh sách mọi khách hàng trong CRM.** Nó chỉ thể hiện tập mã khách **xuất hiện trong nguồn và điều kiện lọc** đã chọn. Đó là giới hạn cần ghi ngay trên báo cáo.

### 1.2. Vì sao nên dùng CustomerID, không dùng CustomerName?

Tên có thể trùng giữa nhiều khách, có thể đổi theo thời gian hoặc bị nhập khác dấu/cách viết. Ví dụ hai CustomerID khác nhau hoàn toàn có thể cùng có tên “An Bình”. Vì vậy:

- **UNIQUE(CustomerID)** cho danh sách các **mã khách** khác nhau theo quy ước khóa.
- **UNIQUE(CustomerName)** cho danh sách **chuỗi tên** khác nhau, **không tương đương** số khách thực.
- Nếu một người có hai tài khoản hoặc mã khác nhau, UNIQUE vẫn đếm **hai mã**, trừ khi đã có quy trình hợp nhất định danh được phê duyệt.

Danh mục tự cập nhật về **mã** không tự giải quyết bài toán **khách hàng thực sự duy nhất** (*identity resolution*).

### 1.3. Mục tiêu dữ liệu của bài

Trong ví dụ, ta muốn một bảng đáp ứng câu hỏi:

> “Những **CustomerID không rỗng** nào có ít nhất một đơn **PAID** trong dữ liệu bán hàng đang có, được sắp xếp tăng dần theo mã?”

Đầu ra sẽ phục vụ **bộ lọc**, **đối chiếu khách có giao dịch** và **bảng kiểm thử**. Nó không phải bản xác nhận khách còn hoạt động trong CRM, và không hàm ý doanh số theo kỳ khi chưa chốt bộ lọc ngày.

## 2. Ba hàm chủ đạo: UNIQUE, SORT và FILTER

### 2.1. UNIQUE loại giá trị trùng

Cú pháp:

~~~excel
=UNIQUE(array,[by_col],[exactly_once])
~~~

| Đối số | Ý nghĩa | Cách dùng trong bài |
|---|---|---|
| **array** | Vùng/mảng cần lấy giá trị phân biệt | **tblOrders[CustomerID]** |
| **by_col** *(tùy chọn)* | TRUE: so cột; FALSE/mặc định: so dòng | Giữ mặc định FALSE vì danh sách CustomerID đi theo **dòng** |
| **exactly_once** *(tùy chọn)* | TRUE: chỉ giữ giá trị xuất hiện đúng **một lần** trong nguồn | **Không bật** cho bài toán danh sách khách duy nhất |

Ví dụ cơ bản:

~~~excel
=UNIQUE(tblOrders[CustomerID])
~~~

Hàm trả về mỗi mã một lần, nhưng **chưa lọc trạng thái PAID**, chưa loại mã rỗng và chưa sắp xếp.

**Phân biệt hai khái niệm dễ nhầm:**

- **Danh sách distinct**: C001 xuất hiện 3 đơn vẫn xuất hiện **1 lần**. Đây là hành vi mặc định của UNIQUE.
- **Chỉ các mã xuất hiện đúng một lần trong dữ liệu**: có thể dùng **exactly_once = TRUE**. Kết quả này **loại C001** vì khách có nhiều đơn; không phù hợp với yêu cầu danh mục khách có giao dịch.

### 2.2. SORT sắp xếp kết quả

Cú pháp:

~~~excel
=SORT(array,[sort_index],[sort_order],[by_col])
~~~

| Đối số | Ý nghĩa |
|---|---|
| **array** | Mảng cần sắp xếp |
| **sort_index** | Cột/hàng dùng làm khóa sắp; mặc định cột đầu |
| **sort_order** | **1** tăng dần (mặc định), **-1** giảm dần |
| **by_col** | FALSE/mặc định: sắp các **dòng** |

Với danh mục mã khách:

~~~excel
=SORT(UNIQUE(tblOrders[CustomerID]))
~~~

Nếu cần chủ đích rõ ràng hơn:

~~~excel
=SORT(UNIQUE(tblOrders[CustomerID]),1,1)
~~~

Đọc từ trong ra ngoài: UNIQUE tạo tập mã khác nhau → SORT sắp mã **tăng dần**. Ví dụ mã có định dạng đồng nhất **C001, C002, C003** sẽ có thứ tự dễ dự đoán.

**Cần lưu ý:** thứ tự sắp văn bản phụ thuộc kiểu mã, dấu, locale và cách biểu diễn; mã **C2** và **C10** không nhất thiết có thứ tự mong muốn nếu sắp như chuỗi. Với bộ mẫu, mọi mã đều có bốn ký tự dạng **Cnnn** nên sắp theo mã là rõ ràng.

### 2.3. FILTER lọc điều kiện trước khi loại trùng

Cú pháp:

~~~excel
=FILTER(array,include,[if_empty])
~~~

Trong đó:

- **array** là mảng giá trị muốn lấy.
- **include** là điều kiện TRUE/FALSE theo cùng các dòng của array.
- **if_empty** là giá trị trả về khi không có dòng hợp lệ, nếu được cung cấp.

Ví dụ lấy CustomerID của các đơn **PAID**:

~~~excel
=FILTER(tblOrders[CustomerID],tblOrders[Status]="PAID")
~~~

Nhưng công thức này vẫn có thể chứa **CustomerID rỗng** nếu đơn PAID chưa xác định được khách. Muốn loại mã rỗng, cần kết hợp hai điều kiện:

~~~excel
=FILTER(
    tblOrders[CustomerID],
    (tblOrders[Status]="PAID")*(tblOrders[CustomerID]<>"")
)
~~~

Phép nhân **\*** giữa hai mảng điều kiện hoạt động như **AND theo từng dòng**: một dòng chỉ được giữ khi **cả hai điều kiện** đúng. Với các phép OR, Excel thường dùng phép cộng các điều kiện, nhưng phải xây logic cẩn thận nếu có điều kiện chồng lấn.

### 2.4. Ghép FILTER → UNIQUE → SORT

Công thức trọng tâm của bài:

~~~excel
=SORT(
    UNIQUE(
        FILTER(
            tblOrders[CustomerID],
            (tblOrders[Status]="PAID")*(tblOrders[CustomerID]<>"")
        )
    )
)
~~~

Kết quả là **mảng dọc các CustomerID không rỗng đã có đơn PAID**, không trùng và được sắp tăng dần.

~~~mermaid
flowchart LR
    A["tblOrders: một dòng/đơn"] --> B["FILTER: Status=PAID và CustomerID không rỗng"]
    B --> C["UNIQUE: một lần mỗi CustomerID"]
    C --> D["SORT: mã tăng dần"]
    D --> E["CustomerList: vùng spill tự mở rộng"]
~~~

**Điều kiện:** dữ liệu nguồn cần được nhập đúng kiểu, đúng trạng thái và Table phải mở rộng khi có dòng mới. Công thức tự cập nhật **trên dữ liệu mà Excel đang có**, không tự kéo giao dịch từ hệ thống ngoài về.

## 3. Mảng động và vùng spill hoạt động thế nào?

### 3.1. Một công thức có thể tạo nhiều ô

Trong Excel hỗ trợ dynamic arrays, công thức nhập ở **một ô gốc**, ví dụ **CustomerList!A2**, có thể trả một mảng kết quả gồm nhiều dòng. Excel tự đưa các giá trị xuống ô bên dưới; đó là **spill range**.

Ví dụ sau khi lọc và sắp, kết quả tại sheet CustomerList:

~~~text
A1         B1            C1
CustomerID CustomerName  PaidOrders
A2: C001   B2: ...       C2: ...
A3: C002   B3: ...       C3: ...
A4: C003   B4: ...       C4: ...
A5: C005   B5: ...       C5: ...
~~~

**Chỉ ô A2 chứa công thức chính**; A3:A5 là các ô kết quả spill. Không nhập tay vào các ô spill vì có thể chặn vùng kết quả hoặc làm mất cơ chế mảng động.

### 3.2. Toán tử # tham chiếu cả vùng spill

Nếu danh mục bắt đầu tại **A2**:

~~~excel
=A2#
~~~

Cách viết này tham chiếu **toàn bộ mảng đang spill từ A2**, thay vì cố định A2:A5. Nếu sau này có thêm một mã C006, **A2#** có thể mở rộng từ **4 thành 5 dòng**.

Ví dụ đếm số mã hiện có:

~~~excel
=ROWS(A2#)
~~~

Công thức trả **4** ở trạng thái ban đầu của bài và **5** sau khi thêm dữ liệu như phần 7, với điều kiện không có lỗi spill và danh sách khác rỗng.

**Không nhầm:** **A2#** là kết quả hiện có của công thức động; nó **không tự xác nhận danh mục đang bao phủ đủ nguồn** hoặc rằng các mã tương ứng với người thật duy nhất.

### 3.3. Vùng spill phải nằm ngoài Excel Table

Excel Table hữu ích cho **nguồn dữ liệu tăng dòng**:

- **tblOrders** là Table chứa giao dịch.
- **CustomerList!A2** là ô đầu mảng động, đặt trong **vùng ô thông thường ngoài Table**.

Công thức động trả nhiều dòng **không thể spill trong phần thân của Excel Table** như một mảng nhiều ô. Nếu muốn danh sách tự nới kích thước, hãy đặt công thức trên một sheet báo cáo hoặc một vùng không phải Table, dành đủ chỗ trống.

Bên cạnh đó, các công thức dùng **[@CustomerID]** dành cho một dòng hiện tại của Table, trong khi **tblOrders[CustomerID]** trả **toàn cột dữ liệu** để UNIQUE/FILTER xử lý.

### 3.4. Các lỗi spill thường gặp

| Hiện tượng | Ý nghĩa khả dĩ | Cách khắc phục |
|---|---|---|
| **#SPILL!** | Vùng đầu ra bị chặn, có ô gộp, công thức ở trong Table hoặc kích thước thay đổi không được hỗ trợ | Chọn ô lỗi để xem vùng dự kiến, dọn các ô chặn, bỏ merge hoặc đặt công thức ngoài Table |
| **#CALC!** với FILTER | Không có dòng thỏa điều kiện và không cung cấp giá trị if_empty phù hợp | Xác nhận có dữ liệu hợp lệ, thiết kế nhãn trạng thái không có khách |
| **#NAME?** | Phiên bản Excel không hỗ trợ UNIQUE/SORT/FILTER hoặc tên hàm/cú pháp không được nhận | Kiểm phiên bản, locale và thay phương pháp nếu cần |
| **#REF!** | Vùng nguồn hoặc tham chiếu spill không còn hợp lệ; có thể gặp liên kết workbook ngoài đóng trong một số trường hợp | Kiểm workbook nguồn, Table và tham chiếu |
| **#VALUE!** | Các mảng điều kiện và mảng dữ liệu có kích thước/kiểu không tương thích | Kiểm công thức FILTER, tên cột và vùng tham chiếu |
| **Danh sách không đổi** | Dòng mới nằm ngoài Table, không refresh nguồn hoặc chưa tính lại | Kiểm phạm vi tblOrders, kết nối và Calculation Mode |
| **Có dòng rỗng hoặc 0 không mong đợi** | Nguồn có mã trống hoặc công thức chưa lọc mã rỗng | Áp dụng điều kiện **CustomerID<>""** |

Một bảng danh mục dùng cho báo cáo chính thức cần **hiển thị lỗi nguồn** và không để #SPILL! hoặc #CALC! bị diễn giải thành “không có khách”.

## 4. Chuẩn bị nguồn Excel Table theo đúng grain

### 4.1. Thiết kế dữ liệu giao dịch

Tạo sheet **Orders**, với Excel Table tên **tblOrders** và các cột:

| Tên cột | Kiểu | Quy tắc thực hành |
|---|---|---|
| **OrderID** | Văn bản | Một dòng/đơn; mã không rỗng và không trùng |
| **PaidDate** | Date của Excel | Ngày thanh toán đối với đơn PAID |
| **CustomerID** | Văn bản | Có thể thiếu theo nguồn; thiếu phải được giám sát |
| **CustomerName** | Văn bản | Chỉ để minh họa, không dùng làm khóa |
| **Channel** | WEB hoặc APP | Danh mục chuẩn |
| **Status** | PAID hoặc CANCELLED | Công thức chỉ lấy PAID |
| **PaidAmountVND** | Số | Giá trị thanh toán theo quy tắc ví dụ |

**Grain:** một dòng là **một đơn** trong cùng hệ nguồn giả định. Trong thực tế, nếu một đơn có nhiều dòng hàng, nhiều lần thanh toán hoặc nhiều snapshot, phải chuẩn hóa về grain phù hợp trước khi đếm **OrderID** hoặc tổng tiền.

Quy tắc KPI trong bài:

- **Paid Orders:** số đơn Status = PAID, mỗi OrderID một lần.
- **Paid Customers with ID:** số **CustomerID phân biệt** có ít nhất một đơn PAID và mã không rỗng.
- **Paid Amount:** SUM(PaidAmountVND) với Status = PAID.
- **Identified Paid Amount:** SUM(PaidAmountVND) với Status = PAID **và CustomerID không rỗng**.

Các số này dùng để **kiểm ví dụ**, không phải cách định nghĩa doanh thu kế toán. Ví dụ không xét hoàn tiền, thuế, phí hoặc quy đổi tiền tệ.

### 4.2. Chín giao dịch ban đầu

Dữ liệu giả định, đơn vị tiền là **VND**:

| OrderID | PaidDate | CustomerID | CustomerName | Channel | Status | PaidAmountVND |
|---|---|---|---|---|---|---:|
| **O101** | 02/11/2026 | **C003** | Công ty Nam Sơn | WEB | PAID | **450.000** |
| **O102** | 03/11/2026 | **C001** | An Bình | APP | PAID | **300.000** |
| **O103** | 04/11/2026 | **C002** | Bình Minh | WEB | PAID | **250.000** |
| **O104** | 05/11/2026 | **C001** | An Bình | WEB | PAID | **150.000** |
| **O105** | 06/11/2026 | **C004** | Hòa Phát | APP | CANCELLED | **200.000** |
| **O106** | 09/11/2026 | **C003** | Công ty Nam Sơn | APP | PAID | **400.000** |
| **O107** | 11/11/2026 | **C002** | Bình Minh | WEB | PAID | **200.000** |
| **O108** | 12/11/2026 | *(rỗng)* | *(rỗng)* | WEB | PAID | **100.000** |
| **O109** | 13/11/2026 | **C005** | Đại Dương | APP | PAID | **500.000** |

**Giải thích hai dòng đặc biệt:**

- **O105** có CustomerID C004 nhưng Status = **CANCELLED**, nên **C004 không vào danh mục khách có đơn PAID**.
- **O108** là một đơn **PAID nhưng chưa có CustomerID**. Đơn có thể thuộc số đơn và tổng tiền PAID theo chính sách, nhưng **không thể gán cho một CustomerID hợp lệ**. Dòng này phải được theo dõi chất lượng; không biến mã rỗng thành một khách thật.

Tất cả ngày trong ví dụ đều thuộc tháng 11/2026; dữ liệu nhập ban đầu mới đến ngày **13/11**. Không gọi đây là “đầy đủ cả tháng 11” nếu chưa có bằng chứng từ nguồn.

### 4.3. Tạo Table nguồn

1. Nhập đúng bảy tiêu đề ở **Orders!A1:G1**.
2. Nhập chín dòng dữ liệu vào **A2:G10**, với O108 có ô CustomerID và CustomerName thực sự rỗng.
3. Định dạng PaidDate thành **Date thực sự**, hiển thị **dd/mm/yyyy**; PaidAmountVND là số, không chứa chữ “VND” trong giá trị ô.
4. Chọn **A1:G10 → Insert → Table** hoặc **Ctrl + T**, bật **My table has headers**.
5. Đặt tên **tblOrders** qua **Table Design**.
6. Xác minh Table có **9 dòng dữ liệu**, OrderID không trùng, Status chỉ PAID/CANCELLED.

Để Table mở rộng khi thêm dòng, nhập dữ liệu **ngay trong hoặc liền dưới Table**, không chừa hàng trống. Nếu tự mở rộng không xảy ra, dùng **Resize Table** hoặc thêm **Table Rows** có kiểm soát.

## 5. Bắt đầu với UNIQUE, rồi bổ sung SORT và FILTER

### 5.1. Thử công thức đơn giản để quan sát vấn đề

Trên sheet **CustomerList**, nhập tiêu đề **CustomerID** vào A1; tại **A2** nhập:

~~~excel
=UNIQUE(tblOrders[CustomerID])
~~~

Danh sách này có thể chứa **C004** vì có trong đơn CANCELLED và **một mục từ ô CustomerID rỗng**. Thứ tự dựa trên lần xuất hiện đầu tiên trong nguồn, nên chưa chắc phù hợp danh mục lựa chọn ổn định.

Nếu dùng:

~~~excel
=SORT(UNIQUE(tblOrders[CustomerID]))
~~~

ta đã sắp xếp, nhưng **chưa giải quyết sai phạm vi**. Một danh mục được sắp đẹp vẫn có thể không đúng nghiệp vụ.

### 5.2. Công thức chính thức cho danh mục của bài

Thay công thức ở CustomerList!A2 bằng:

~~~excel
=SORT(
    UNIQUE(
        FILTER(
            tblOrders[CustomerID],
            (tblOrders[Status]="PAID")*(tblOrders[CustomerID]<>"")
        )
    )
)
~~~

Kết quả sau khi nhập **chín dòng ban đầu**:

| Vị trí spill | CustomerID |
|---|---|
| **A2** | **C001** |
| **A3** | **C002** |
| **A4** | **C003** |
| **A5** | **C005** |

**Số CustomerID duy nhất hợp lệ = 4.** Không có C004 vì chỉ xuất hiện trong đơn CANCELLED; không có mã trống từ O108.

Lưu ý **C001 có hai đơn, C002 có hai đơn và C003 có hai đơn**, nhưng mỗi mã chỉ xuất hiện một lần ở danh mục. C005 có một đơn. Như vậy **7 dòng PAID có CustomerID** tạo thành **4 mã phân biệt**.

### 5.3. Vì sao không dùng exactly_once = TRUE?

Nếu thay UNIQUE bằng dạng chỉ lấy giá trị xuất hiện đúng một lần:

~~~excel
=UNIQUE(
    FILTER(tblOrders[CustomerID],
        (tblOrders[Status]="PAID")*(tblOrders[CustomerID]<>"")
    ),
    FALSE,
    TRUE
)
~~~

Kết quả ban đầu chỉ còn **C005**, vì C001, C002, C003 đều xuất hiện trên hơn một đơn. Đây là bài toán **“mã xuất hiện đúng một dòng”**, không phải **“danh sách mã khách không trùng”**. Đối với danh mục, dùng mặc định **exactly_once = FALSE**.

### 5.4. Nếu cần lọc theo một kỳ cụ thể

Với báo cáo theo tháng, bổ sung điều kiện ngày:

~~~excel
=SORT(
    UNIQUE(
        FILTER(
            tblOrders[CustomerID],
            (tblOrders[Status]="PAID")*
            (tblOrders[CustomerID]<>"")*
            (tblOrders[PaidDate]>=DATE(2026,11,1))*
            (tblOrders[PaidDate]<DATE(2026,12,1))
        )
    )
)
~~~

Dùng khoảng **[01/11/2026, 01/12/2026)** để không bỏ sót bản ghi có thành phần giờ trong trường ngày/thời gian, với điều kiện cột nguồn thực sự là kiểu ngày. Trong bộ mẫu, mọi đơn đều nằm trong tháng 11 nên danh sách giống công thức không lọc kỳ.

Nếu chọn kỳ từ ô tham số, có thể đặt **Report!B2** là ngày đầu tháng và **Report!B3 = EDATE(B2,1)** rồi tham chiếu ngày bắt đầu/kết thúc. Người dùng cần biết **kỳ chưa hoàn tất** khác **kỳ đầy đủ**; công thức chỉ lọc những dòng đã tồn tại.

## 6. Thiết lập vùng danh mục để tự cập nhật an toàn

### 6.1. Bố cục trên sheet CustomerList

| Vùng | Mục đích | Công thức/vị trí |
|---|---|---|
| **A1** | Tiêu đề danh mục | CustomerID |
| **A2** | Công thức FILTER → UNIQUE → SORT | Một công thức duy nhất, spill xuống A3, A4… |
| **B1** | Tiêu đề tên khách | CustomerName |
| **B2** | Tra tên theo danh sách A2# nếu có bảng master | Ví dụ XLOOKUP trên vùng spill |
| **C1** | Tiêu đề số đơn PAID | PaidOrders |
| **C2** | Đếm số đơn theo từng mã trong A2# | COUNTIFS trả một mảng |
| **D1** | Tiêu đề tiền PAID | PaidAmountVND |
| **D2** | Tính tiền theo từng mã trong A2# | SUMIFS trả một mảng |

Không đặt chữ “Tổng”, ảnh hay ghi chú ở **A3:A100** hoặc vùng lân cận có thể được sử dụng cho các mảng B/C/D đang spill. Dành vùng trống đủ cho những khách mới xuất hiện.

**Không cần tạo Excel Table quanh phần kết quả A2#**. Excel Table dành cho nguồn có thể tăng dòng; đầu ra tự nới là **mảng động trên vùng thường**.

### 6.2. Khi nào danh mục thật sự tự cập nhật?

Có hai điều kiện khác nhau:

1. **Nguồn trong workbook đã thay đổi:** hàng mới phải thuộc **tblOrders**, Status/CustomerID đúng kiểu và đúng giá trị.
2. **Công thức đã tính lại:** Excel phải nhận thay đổi và Calculation Mode phù hợp; một số file dùng chế độ tính thủ công cần tính lại theo quy trình.

Nếu giao dịch đến từ **CSV, folder, database hay Power Query**, cần **refresh nguồn bên ngoài** trước; UNIQUE/SORT không tự gọi API hoặc lấy bản ghi từ máy chủ.

### 6.3. Các lỗi khi nguồn nới nhưng kết quả không nới

- Gõ O110 ở ngay dưới một hàng trống khiến nó **không thuộc tblOrders**.
- Công thức vẫn tham chiếu **Orders!C2:C10** cố định thay vì **tblOrders[CustomerID]**.
- Cột CustomerID của dòng mới bị **sai kiểu** hoặc có khoảng trắng.
- Status dòng mới là **“PAID ”** thay vì **“PAID”**.
- Có dữ liệu nằm dưới vùng A2# làm **#SPILL!**.
- Công thức workbook chưa tính lại hoặc nguồn Query chưa refresh.
- Dòng mới chỉ lặp lại CustomerID cũ: **danh mục không tăng dòng là hành vi đúng**, dù tổng đơn và doanh số có thể tăng.

## 7. Thêm giao dịch và theo dõi danh mục mở rộng

### 7.1. Ba dòng được thêm sau

Thêm ba dòng mới **vào tblOrders**:

| OrderID | PaidDate | CustomerID | CustomerName | Channel | Status | PaidAmountVND |
|---|---|---|---|---|---|---:|
| **O110** | 15/11/2026 | **C006** | Minh Khang | WEB | PAID | **350.000** |
| **O111** | 16/11/2026 | **C001** | An Bình | APP | PAID | **250.000** |
| **O112** | 17/11/2026 | **C007** | Việt Hưng | WEB | CANCELLED | **450.000** |

Những dòng này minh họa **ba tình huống khác nhau**:

- **O110/C006:** khách PAID mới → **danh mục thêm một mã**.
- **O111/C001:** khách cũ tiếp tục mua → **không thêm mã trùng**, nhưng số đơn/tiền của C001 tăng.
- **O112/C007:** khách xuất hiện chỉ trong đơn CANCELLED → **không thêm vào danh mục khách PAID**.

Sau khi cập nhật, Table phải có **12 dòng**. Đây là dữ liệu đã có tới 17/11/2026 theo ví dụ, **không phải một kỳ tháng 11 được chứng nhận hoàn chỉnh**.

### 7.2. Kết quả vùng spill tự nới

Trước khi thêm:

~~~text
CustomerList!A2#
C001
C002
C003
C005
~~~

Sau khi thêm:

~~~text
CustomerList!A2#
C001
C002
C003
C005
C006
~~~

**A2# từ 4 thành 5 dòng.** Vị trí của C001, C002, C003 và C005 không thay đổi theo thứ tự tăng dần trong bộ mẫu. **C004** và **C007** vẫn không có vì chỉ có đơn CANCELLED; ô CustomerID rỗng của O108 vẫn bị loại.

### 7.3. Kết quả kiểm toán trước/sau

| Chỉ tiêu | 9 dòng ban đầu | Sau khi thêm 3 dòng |
|---|---:|---:|
| **Số dòng tblOrders** | **9** | **12** |
| **Số đơn PAID** | **8** | **10** |
| **Số đơn CANCELLED** | **1** | **2** |
| **PAID có CustomerID** | **7 dòng** | **9 dòng** |
| **PAID thiếu CustomerID** | **1 dòng** | **1 dòng** |
| **Số CustomerID duy nhất của PAID có mã** | **4** | **5** |
| **Tổng PaidAmountVND của đơn PAID** | **2.350.000 VND** | **2.950.000 VND** |
| **Tiền PAID có CustomerID** | **2.250.000 VND** | **2.850.000 VND** |
| **Tiền PAID thiếu CustomerID** | **100.000 VND** | **100.000 VND** |

**Đối chiếu tiền:** 2.950.000 = **2.850.000 (có CustomerID)** + **100.000 (thiếu CustomerID)**. Số khách trong danh mục không bao gồm đơn O108, nhưng báo cáo tiền PAID toàn bộ không được âm thầm bỏ đơn nếu chính sách vẫn công nhận thanh toán đó.

### 7.4. Vì sao số khách tăng 1, không tăng 3?

Ba dòng được thêm gồm **một mã khách PAID mới (C006)**, **một đơn của khách PAID cũ (C001)** và **một mã chỉ xuất hiện ở đơn CANCELLED (C007)**. UNIQUE sau FILTER có nghĩa:

\[
\text{Danh mục mới}=\{\mathrm{C001,C002,C003,C005,C006}\}
\]

Nên số phần tử tăng từ **4 lên 5**, mặc dù số dòng giao dịch tăng từ **9 lên 12**. Đây là phép kiểm quan trọng trước khi dùng danh sách làm bộ lọc khách.

## 8. Liên kết danh mục spill với tên khách và số liệu

### 8.1. Tra tên từ bảng khách hàng chuẩn

Một danh sách CustomerID hữu ích hơn khi có nhãn tên. Tuy nhiên nên **ưu tiên bảng master** thay vì tự chọn tên từ dòng giao dịch đầu tiên.

Giả sử có Excel Table **tblCustomers** với **một dòng mỗi CustomerID**, được chủ dữ liệu khách hàng quản lý và đã đối soát:

| CustomerID | CustomerName |
|---|---|
| **C001** | An Bình |
| **C002** | Bình Minh |
| **C003** | Công ty Nam Sơn |
| **C004** | Hòa Phát |
| **C005** | Đại Dương |
| **C006** | Minh Khang |
| **C007** | Việt Hưng |

Tại **CustomerList!B2**:

~~~excel
=XLOOKUP(A2#,tblCustomers[CustomerID],tblCustomers[CustomerName],"CHƯA CÓ TÊN",0)
~~~

XLOOKUP nhận cả **A2#** làm mảng mã cần tra và có thể spill một **mảng tên** tương ứng. Với danh mục sau cập nhật:

| CustomerID | CustomerName |
|---|---|
| C001 | An Bình |
| C002 | Bình Minh |
| C003 | Công ty Nam Sơn |
| C005 | Đại Dương |
| C006 | Minh Khang |

Nếu tblCustomers **chưa có C006**, kết quả ở tên là **CHƯA CÓ TÊN**; **không xóa C006 khỏi danh mục** chỉ vì thiếu thuộc tính mô tả. Phải kiểm tra và cập nhật master theo người sở hữu.

**Cần phân biệt:** XLOOKUP trên mã có nhiều phiên bản lịch sử hoặc mã trùng có thể trả một tên không đúng kỳ; bảng master phải có **khóa duy nhất** hoặc phải chọn đúng phiên bản có hiệu lực. Đây không phải lỗi UNIQUE/SORT.

### 8.2. Đếm số đơn PAID cho từng mã

Tại **CustomerList!C2**, dùng mảng mã từ A2#:

~~~excel
=COUNTIFS(
    tblOrders[CustomerID],A2#,
    tblOrders[Status],"PAID"
)
~~~

Công thức trả một số đếm cho từng mã theo vị trí trong A2#. Đây là **số dòng đơn PAID** theo khách trong bộ mẫu; vì OrderID duy nhất nên cũng là số đơn. Nếu dữ liệu thực tế có nhiều dòng cho cùng OrderID, phải chuẩn hóa grain trước khi gọi đây là số đơn.

### 8.3. Tổng tiền PAID theo từng mã

Tại **CustomerList!D2**:

~~~excel
=SUMIFS(
    tblOrders[PaidAmountVND],
    tblOrders[CustomerID],A2#,
    tblOrders[Status],"PAID"
)
~~~

Khi số mã trong A2# tăng, kết quả COUNTIFS/SUMIFS trên Excel hỗ trợ dynamic array có thể spill theo **cùng số phần tử**. Nếu cần lọc tháng, bổ sung điều kiện PaidDate với cùng kỳ ở cả danh mục và số liệu, tránh danh mục chỉ lọc tháng 11 mà số tiền lại cộng lịch sử các tháng khác.

**Kết quả sau khi thêm O110–O112:**

| CustomerID | Tên chuẩn | Số đơn PAID | Tổng tiền PAID (VND) |
|---|---|---:|---:|
| **C001** | An Bình | **3** | **700.000** |
| **C002** | Bình Minh | **2** | **450.000** |
| **C003** | Công ty Nam Sơn | **2** | **850.000** |
| **C005** | Đại Dương | **1** | **500.000** |
| **C006** | Minh Khang | **1** | **350.000** |
| **Tổng khách có mã** | | **9** | **2.850.000** |

Mã **C003** có số tiền cao nhất trong bộ mẫu (**850.000 VND**), nhưng **SORT theo mã** không sắp danh sách theo giá trị tiền. Nếu người dùng cần xếp hạng theo doanh số, phải thiết kế **SORTBY theo measure** hoặc một bảng xếp hạng riêng, không đổi quy tắc sắp mã của danh mục.

### 8.4. Đối soát hai cấp: số khách và tiền theo khách

- Danh mục **5 CustomerID**.
- Tổng số đơn theo năm khách = **3 + 2 + 2 + 1 + 1 = 9**, bằng số đơn PAID có CustomerID.
- Tổng tiền theo năm khách = **700.000 + 450.000 + 850.000 + 500.000 + 350.000 = 2.850.000 VND**.
- Tổng tiền PAID của cả nguồn = **2.950.000 VND**.
- Chênh lệch **100.000 VND** đến từ O108 thiếu CustomerID; **không phải mất tiền do UNIQUE/SORT** mà do định nghĩa danh mục loại mã rỗng.

Nếu chỉ đối soát tổng tiền danh mục **2.850.000** với tổng tiền nguồn **2.950.000** rồi kết luận “lỗi”, ta đã quên **phạm vi lọc khác nhau**. Phải phân loại phần bị loại rõ ràng và đưa vào quality report.

## 9. Xử lý trường hợp không có dữ liệu thỏa điều kiện

### 9.1. Vì sao FILTER có thể báo #CALC!?

Nếu người dùng lọc một kỳ chưa có đơn PAID có CustomerID, **FILTER không có dòng phù hợp**. Khi không có giá trị **if_empty**, Excel có thể trả **#CALC!** vì không có mảng rỗng theo cách hàm cần hiển thị.

Đây là tình huống cần thiết kế giao diện, không phải lý do đưa **một mã khách giả** vào danh mục.

### 9.2. Công thức hiển thị thông báo mà không thêm khách giả

Có thể dùng **LET** để đặt tên mảng trung gian và kiểm trường hợp không có dòng:

~~~excel
=LET(
    ids,
    FILTER(
        tblOrders[CustomerID],
        (tblOrders[Status]="PAID")*(tblOrders[CustomerID]<>"" ),
        ""
    ),
    IF(
        AND(ROWS(ids)=1,INDEX(ids,1)=""),
        "Chưa có khách hàng hợp lệ",
        SORT(UNIQUE(ids))
    )
)
~~~

Công thức giả định CustomerID hợp lệ là **chuỗi văn bản không rỗng**, và FILTER đã loại các mã rỗng. Khi không có mã hợp lệ, hàm trả **một thông báo chữ** cho người xem, **không phải** một danh sách có một khách.

**Cảnh báo thiết kế:** lúc này A2# có thể trỏ tới **ô thông báo** thay vì danh mục mã; **ROWS(A2#) = 1 không có nghĩa một khách**. Các báo cáo tiêu thụ cần có cờ/trạng thái để không đếm văn bản thông báo thành một CustomerID.

Một cách đơn giản hơn trong workbook nhỏ là để công thức FILTER không có if_empty, **hiện cảnh báo nguồn ở một ô riêng** khi không có khách, và chỉ dùng kết quả A2# để phân tích khi trạng thái hợp lệ. Không dùng IFERROR bao phủ mọi trường hợp mà không kiểm nguyên nhân vì nó có thể che #SPILL!, #REF! hoặc lỗi cấu trúc.

### 9.3. Đếm số khách kể cả khi có tập rỗng

Nếu cần một ô **DistinctPaidCustomers** độc lập với văn bản thông báo:

~~~excel
=IFERROR(
    ROWS(
        UNIQUE(
            FILTER(
                tblOrders[CustomerID],
                (tblOrders[Status]="PAID")*(tblOrders[CustomerID]<>"")
            )
        )
    ),
    0
)
~~~

Công thức này cho 4/5 ở hai trạng thái dữ liệu bài tập và cho **0 khi FILTER không có kết quả**. Tuy nhiên **IFERROR cũng bắt mọi lỗi khác**: trong báo cáo chính thức, cần kiểm riêng lỗi nguồn/công thức và không diễn giải mọi kết quả 0 là “không có khách” khi chất lượng dữ liệu chưa xác nhận.

**Không nên** thay if_empty của FILTER bằng **"KHÔNG CÓ KHÁCH"** rồi đếm ROWS của mảng đó mà không có kiểm soát: một thông báo vẫn chiếm một dòng.

## 10. Mã rỗng, trùng, khoảng trắng và định danh khách

### 10.1. Các dạng dữ liệu gây lệch danh mục

| Dữ liệu nguồn | Hậu quả có thể xảy ra | Biện pháp |
|---|---|---|
| CustomerID rỗng | Có một mục rỗng/0 hoặc đếm sai | Lọc **<>""**, đồng thời theo dõi số dòng thiếu mã |
| **"C001 "** có khoảng trắng cuối | Có thể tạo mã khác với C001 | Chuẩn hóa có kiểm soát, kiểm khóa sau chuẩn |
| **c001** khác chữ hoa | Có thể trùng theo quy tắc so khớp không phân biệt hoa/thường | Quy định mã chuẩn và kiểm cách so sánh |
| **"0007"** và **7** | Mất số 0 đầu hoặc khác kiểu Text/Number | Dùng Text cho mã, kiểm CSV/Power Query import |
| CustomerName đổi tên | Danh mục tên có thể bị coi là nhiều khách | Dùng CustomerID làm khóa; tên từ master |
| Một khách có hai mã | UNIQUE trả hai mã | Quy trình hợp nhất định danh, không chỉ công thức |
| Hai khách có cùng tên | UNIQUE theo tên gộp sai hai người | Không dùng tên làm khóa định danh |
| CustomerID bị tái sử dụng | Một mã có thể trỏ đến hai chủ thể khác thời điểm | Thêm phạm vi nguồn, lịch sử và khóa chuẩn |
| Dữ liệu từ hai hệ thống đều dùng C001 | Gộp nhầm khách | Dùng **SourceSystem + CustomerID** hoặc mã khách hợp nhất |

Tùy thiết lập và phép so sánh, UNIQUE trên văn bản thông thường **không dùng để chứng minh phân biệt hoa/thường tuyệt đối**. Nếu mã nghiệp vụ phân biệt hoa/thường, yêu cầu cần được xử lý bằng cơ chế khóa phù hợp ở nguồn/warehouse hoặc công thức chuyên biệt đã được kiểm thử, không chỉ dựa vào kết quả UNIQUE mặc định.

### 10.2. Chuẩn hóa cần có chính sách

Nếu được xác nhận CustomerID **không phân biệt chữ hoa/thường** và bỏ khoảng trắng đầu/cuối không làm đổi nghĩa, có thể tạo **CustomerIDClean** trong Table:

~~~excel
=UPPER(TRIM([@CustomerID]))
~~~

Sau đó thay cột tra cứu trong FILTER/UNIQUE/SORT bằng **tblOrders[CustomerIDClean]**, kiểm lại mã trùng và khả năng nối với bảng khách hàng chuẩn.

**TRIM trong Excel không xử lý tất cả loại khoảng trắng Unicode** như non-breaking space trong một số nguồn. Không tự xóa các ký tự đặc biệt mà chưa xác nhận ý nghĩa; cần giữ CustomerID gốc để truy vết lỗi. Với nhiều hệ thống, khóa đơn giản kiểu **C001** có thể không duy nhất toàn cục.

### 10.3. Cột trạng thái kiểm CustomerID

Một cột kiểm thử đơn giản trên tblOrders có thể dùng:

~~~excel
=IF(
    [@CustomerID]="",
    "THIẾU MÃ KHÁCH",
    IF([@CustomerID]<>TRIM([@CustomerID]),"KIỂM KHOẢNG TRẮNG","OK")
)
~~~

Điều kiện này chỉ bắt **mã rỗng và khoảng trắng thông thường**; không phát hiện được mọi lỗi Unicode, mã tái sử dụng hoặc mã không tồn tại trong master. Nếu nguồn có yêu cầu khách vãng lai hợp lệ không có CustomerID, cần ghi **nhóm khách chưa xác định** như một trường hợp nghiệp vụ, không tự biến các đơn đó thành mã của một người duy nhất.

### 10.4. Đừng tính số khách “toàn công ty” bằng một danh sách đơn của một kênh

Cùng một công thức UNIQUE có thể đúng **trong phạm vi dữ liệu được cấp**, nhưng không đại diện toàn doanh nghiệp. Khi kết nối Excel với báo cáo có phân quyền theo vùng/kênh, số khách khác nhau giữa người xem có thể là đúng theo **phạm vi truy cập**.

Danh mục khách tự cập nhật phải có **ngày nguồn**, **kênh/phạm vi**, **quy tắc Status**, **loại trừ mã rỗng** và **người chịu trách nhiệm nguồn** để tránh được dùng nhầm như số tổng khách của CRM.

## 11. Dùng danh mục spill làm bộ lọc, báo cáo và nguồn BI

### 11.1. Danh sách chọn cho Data Validation

Nếu Excel đang dùng hỗ trợ tham chiếu spill làm nguồn danh sách chọn, có thể khai báo **một Named Range**, ví dụ **PaidCustomerOptions**, trỏ tới:

~~~excel
=CustomerList!$A$2#
~~~

Sau đó tại Data Validation của ô chọn mã, dùng nguồn:

~~~excel
=PaidCustomerOptions
~~~

**Cần thử trên phiên bản Excel thực tế.** Khả năng Data Validation chấp nhận trực tiếp công thức spill/xuyên sheet có thể khác theo phiên bản; dùng Named Range thường giúp quản trị và tái sử dụng tốt hơn. Khi vùng spill đang có **#SPILL!**, văn bản “Chưa có khách hàng hợp lệ” hoặc giá trị lỗi, không phát hành danh sách chọn như một nguồn mã hợp lệ.

### 11.2. Chart và PivotTable không tự đồng bộ ở mọi trường hợp

| Thành phần tiêu thụ | Hành vi khi thêm O110 |
|---|---|
| **tblOrders** | Cần bảo đảm dòng mới **thực sự vào Table** |
| **FILTER → UNIQUE → SORT ở A2** | Có thể tự spill thêm C006 sau tính lại |
| **C2/D2 dùng A2#** | Có thể tự spill thêm số đếm và tiền cho C006 |
| **Biểu đồ tham chiếu vùng A2:A5 cố định** | Có thể **không bao gồm C006** |
| **Biểu đồ/nguồn hỗ trợ tham chiếu động hoặc vùng tên** | Có thể mở rộng, nhưng cần thử cách dùng # trong phiên bản/công cụ |
| **PivotTable từ tblOrders** | Thường cần **Refresh** để cache có dòng mới |
| **Power Query đọc workbook/nguồn ngoài** | Cần refresh query/kết nối để lấy dữ liệu mới |
| **Power BI/Tableau/Looker đọc Excel hoặc kho dữ liệu** | Cần refresh/ingestion tương ứng, không tự nhận vì Excel đã spill |

**Tự cập nhật danh mục là một bước trong chuỗi**, không thay thế việc kiểm tra dữ liệu đã được cập nhật đến **bảng điều khiển cuối cùng**.

### 11.3. Đừng dùng vùng spill làm “dimension khách hàng chuẩn” khi thiếu thuộc tính quản trị

Một danh mục DISTINCT từ fact rất hữu ích cho **lọc nhanh** và **đối soát**. Nhưng một dimension khách hàng chính thức có thể cần:

- CustomerKey/Business Key và mapping các hệ nguồn.
- Tên chuẩn, phân khúc, vùng, quyền xem và trạng thái.
- Lịch sử thay đổi thuộc tính (ví dụ SCD Type 2).
- Quy tắc sáp nhập tài khoản, khách vãng lai và xóa/ẩn theo chính sách.

Do đó danh mục từ UNIQUE có thể là **consumer list** cho workbook, không tự thay **DimCustomer** trong mô hình ngôi sao của Power BI/Tableau/Looker.

## 12. Kiểm soát vận hành: danh mục đúng số và đúng thời điểm

### 12.1. Luồng cập nhật đề xuất

~~~mermaid
flowchart TD
    A["Nhận/refresh nguồn đơn hàng"] --> B["tblOrders có đủ dòng và đúng schema"]
    B --> C["Kiểm OrderID, CustomerID, Status, PaidDate"]
    C --> D["FILTER khách PAID có mã"]
    D --> E["UNIQUE rồi SORT"]
    E --> F["Kiểm spill, số khách và phân bổ theo mã"]
    F --> G{"Đối soát đạt?"}
    G -->|Không| H["Dừng công bố và xử lý lỗi nguồn/công thức"]
    G -->|Có| I["Cập nhật bộ lọc, Pivot/BI cần refresh"]
    I --> J["Ghi thời điểm nguồn, mốc dữ liệu và xác minh"]
~~~

Một workbook được **lưu lúc 10:00** không chứng minh giao dịch đã đầy đủ tới 10:00. Nếu bộ lọc lấy từ nguồn đã nạp đến **17/11**, hãy công bố mốc ấy rõ, không đặt tiêu đề “Khách PAID cả tháng 11” khi chưa có xác nhận phần còn lại của kỳ.

### 12.2. Những phép kiểm chất lượng tối thiểu

| Kiểm tra | Điều kiện đạt trong bộ mẫu cuối |
|---|---|
| **Grain giao dịch** | OrderID không trùng, 12 dòng |
| **Status** | 10 PAID, 2 CANCELLED |
| **CustomerID** | Một dòng PAID thiếu mã được phân loại, không che |
| **Distinct danh mục** | A2# có C001,C002,C003,C005,C006, đủ 5 mã |
| **Đếm đơn theo mã** | Tổng = 9, bằng PAID có CustomerID |
| **Tiền theo mã** | Tổng = 2.850.000 VND |
| **Tiền đơn PAID toàn nguồn** | 2.950.000 VND |
| **Giải thích chênh lệch** | 100.000 VND của O108 thiếu CustomerID |
| **Mã loại trừ** | C004 và C007 CANCELLED không vào danh mục |
| **Spill/Refresh** | A2# không lỗi, nguồn và lớp tiêu thụ đã tính/refresh đúng |
| **Phiên bản/kỳ** | Dữ liệu nhập tới 17/11, chưa chứng nhận đủ cả tháng |

### 12.3. Công thức đối soát nhanh trên sheet Checks

Đếm số dòng nguồn:

~~~excel
=ROWS(tblOrders[OrderID])
~~~

Đếm đơn PAID:

~~~excel
=COUNTIF(tblOrders[Status],"PAID")
~~~

Đếm đơn PAID có CustomerID:

~~~excel
=COUNTIFS(tblOrders[Status],"PAID",tblOrders[CustomerID],"<>")
~~~

Tổng tiền PAID toàn nguồn:

~~~excel
=SUMIFS(tblOrders[PaidAmountVND],tblOrders[Status],"PAID")
~~~

Tổng tiền PAID có CustomerID:

~~~excel
=SUMIFS(
    tblOrders[PaidAmountVND],
    tblOrders[Status],"PAID",
    tblOrders[CustomerID],"<>"
)
~~~

Kết quả cuối phải lần lượt là **12**, **10**, **9**, **2.950.000** và **2.850.000**. Tiêu chí Excel **"<>"** nghĩa là **khác ô rỗng**. Nếu nguồn có công thức trả chuỗi rỗng hoặc chứa khoảng trắng, cần kiểm hành vi thực tế và chất lượng mã; không mặc nhiên coi một ô có ký tự trắng là CustomerID hợp lệ.

**Không so số dòng PAID = 10 với số CustomerID duy nhất = 5 rồi coi đó là lỗi.** Đây là hai grain khác nhau: một khách có thể mua nhiều lần.

### 12.4. Đầu mối chịu trách nhiệm

- **Chủ nguồn đơn hàng:** xác nhận khóa, ngày, trạng thái và tính đầy đủ của dữ liệu.
- **Chủ dữ liệu khách hàng:** xác nhận CustomerID, mapping khách và tên/phân khúc chuẩn.
- **Người quản trị workbook:** quản lý Table, công thức, lỗi spill, kiểm tra và version.
- **Người phát triển BI:** đảm bảo bộ lọc/semantic/extract và quyền xem được cập nhật đúng.
- **Chủ KPI:** chốt cách hiểu “khách có giao dịch”, trạng thái hợp lệ và phạm vi báo cáo.

Khi nhiều người cùng sửa danh mục Excel, cần có người sở hữu và quy trình phát hành rõ để danh sách chọn không đổi giữa lúc đang chốt một báo cáo.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng **Remove Duplicates** một lần rồi coi là tự động | Danh sách cũ khi có khách mới | Dùng UNIQUE trên Table và kiểm refresh |
| Chỉ dùng UNIQUE mà không lọc Status | C004/C007 CANCELLED vẫn xuất hiện | FILTER Status=PAID trước UNIQUE |
| Không loại CustomerID rỗng | Danh mục có mục trống/0 hoặc đếm sai | FILTER CustomerID<>""; kiểm thiếu mã riêng |
| Dùng **exactly_once=TRUE** | Loại khách mua nhiều lần | Dùng UNIQUE mặc định để lấy distinct |
| Sắp xếp bảng nguồn bằng tay thay vì SORT | Danh mục có thể không ổn định, phá bố cục nguồn | Dùng SORT cho mảng đầu ra |
| Đặt công thức spill vào Excel Table | #SPILL! hoặc mảng không đổ đúng | Đặt công thức ngoài Table |
| Nhập chữ ở A5/A6 nơi kết quả cần spill | #SPILL! khi có khách mới | Chừa vùng trống và đặt ghi chú nơi khác |
| Tham chiếu A2:A5 trong các công thức downstream | Không lấy C006 khi danh mục lên 5 mã | Dùng A2# khi công cụ hỗ trợ |
| Tưởng workbook tự lấy dữ liệu ngoài | Danh mục chỉ dựa dữ liệu cũ | Refresh Power Query/kết nối trước |
| Dùng CustomerName thay CustomerID | Gộp nhầm hai khách cùng tên hoặc tách một khách đổi tên | Dùng ID chuẩn rồi tra nhãn từ master |
| Dùng SUM tiền theo khách và quên khách không có mã | Thấp hơn tổng nguồn mà không giải thích | Đối soát phần chưa định danh |
| Đếm ROWS của ô thông báo “Chưa có khách” | Báo một khách giả | Tách cờ có dữ liệu và số đếm hợp lệ |
| Coi mã C001 ở hai hệ nguồn là cùng người | Gộp sai định danh | Khóa ghép nguồn+mã hoặc mapping chuẩn |
| Biểu đồ/Pivot vẫn tham chiếu vùng cố định | Không thấy khách mới | Dùng nguồn động và refresh có kiểm chứng |
| Gọi danh mục đơn PAID là toàn bộ CRM | Sai phạm vi và kết luận quản trị | Công bố grain, nguồn và điều kiện lọc |
| Không kiểm RLS khi xuất danh sách khách | Người dùng thấy mã ngoài phạm vi quyền | Áp dụng quyền và kiểm export |

## 14. Bài tập thực hành

Dùng **duy nhất 9 dòng ban đầu và 3 dòng bổ sung O110–O112 ở phần 4 và 7**. Không tự thêm giao dịch ngoài bộ mẫu khi trả lời các câu tính toán.

**Câu 1.** Vì sao không thể lấy **ROWS(tblOrders[OrderID])** làm số khách duy nhất? Viết phát biểu grain cho hai bảng.

**Câu 2.** Viết công thức ghép **FILTER, UNIQUE và SORT** để trả các CustomerID không rỗng có Status=PAID. Nêu thứ tự thực hiện và vai trò của từng hàm.

**Câu 3.** Với chín dòng ban đầu, liệt kê danh mục CustomerID và số mã. Vì sao không có C004 và dòng rỗng của O108?

**Câu 4.** Sau khi thêm O110–O112, danh mục có bao nhiêu mã? Mã nào mới được thêm? Vì sao C001 và C007 không làm danh mục tăng thêm hai dòng?

**Câu 5.** Tính tổng đơn PAID, số đơn PAID có CustomerID, số đơn PAID thiếu mã và tổng tiền PAID sau khi thêm. Đối soát tiền theo khách với tiền toàn nguồn.

**Câu 6.** Viết công thức tại CustomerList!C2 để tính **số đơn PAID theo từng mã trong A2#**; giải thích vì sao chỉ cần **một công thức** tại C2.

**Câu 7.** Một đồng nghiệp nhập dòng tiêu đề “Báo cáo khách VIP” vào A6 ngay dưới kết quả bốn mã. Điều gì xảy ra khi C006 xuất hiện? Cách sửa?

**Câu 8.** Người dùng bật **exactly_once=TRUE** trong UNIQUE. Kết quả còn đáp ứng yêu cầu “danh mục CustomerID có đơn PAID” không? Vì sao?

**Câu 9.** Nếu trong tháng mới chưa có khách PAID, FILTER có thể trả lỗi nào? Có nên dùng ROWS(A2#) để đếm khi A2 đang hiển thị “Chưa có khách hàng hợp lệ” không?

**Câu 10.** Một đơn thuộc C006 đã có trong nguồn ERP nhưng chưa thấy ở tblOrders. Đó có thể là lỗi của SORT không? Nêu thứ tự kiểm tra từ nguồn đến báo cáo.

**Câu 11.** Vì sao UNIQUE theo CustomerName có thể đưa ra số khách sai? Khi nào cần bảng DimCustomer thay cho danh mục tạo từ đơn?

**Câu 12.** Một dashboard Power BI đọc Excel nhưng vẫn chỉ hiển thị bốn khách sau khi vùng A2# đã có năm khách. Nêu ba nguyên nhân/điểm kiểm tra.

### Gợi ý tự đối chiếu

1. **tblOrders:** một dòng/OrderID; **danh mục:** một dòng/CustomerID khác rỗng có ít nhất một đơn PAID. Một khách có nhiều đơn nên ROWS nguồn không bằng số khách.
2. **FILTER** giữ Status=PAID và CustomerID<>"", **UNIQUE** bỏ các mã lặp, **SORT** sắp mã. Công thức ở phần 5.2 dùng chính xác ba bước này.
3. **C001, C002, C003, C005** → **4 mã**. C004 chỉ có CANCELLED; O108 có CustomerID trống bị loại bởi điều kiện.
4. **5 mã**, thêm **C006**. C001 là khách cũ và C007 chỉ có đơn CANCELLED, nên không xuất hiện thêm hai mã.
5. **10 đơn PAID**, **9 có mã**, **1 thiếu mã**. Tổng tiền PAID **2.950.000 VND**; tiền phân bổ theo các khách có mã **2.850.000 VND**; chênh **100.000 VND** từ O108.
6. **COUNTIFS(tblOrders[CustomerID],A2#,tblOrders[Status],"PAID")**. A2# là mảng 5 mã; COUNTIFS có thể trả mảng 5 kết quả tương ứng trong Excel hỗ trợ dynamic arrays.
7. Ô A6 chặn vùng spill mở rộng, có thể gây **#SPILL!**. Di chuyển ghi chú và để vùng trống, không nhập tay lên các ô kết quả.
8. **Không.** exactly_once=TRUE chỉ lấy những mã xuất hiện đúng một lần, loại khách mua nhiều đơn; danh mục cần distinct, không cần singleton.
9. Có thể **#CALC!** khi không có kết quả. Nếu ô A2 chứa một thông báo chữ, **ROWS(A2#)=1** chỉ đếm ô thông báo, không phải một khách; cần nhánh kiểm tập rỗng/trạng thái.
10. Kiểm ERP đã xuất dữ liệu, query/kết nối đã refresh, hàng mới có thuộc tblOrders không, Status/CustomerID có đúng không, workbook đã tính lại chưa, cuối cùng mới xem lỗi spill/SORT.
11. Tên có thể trùng hoặc đổi; một người có nhiều ID cũng không được UNIQUE giải quyết. **DimCustomer** cần khi quản lý mã chuẩn, tên, phân khúc, lịch sử và quyền truy cập dùng chung giữa nhiều báo cáo.
12. Có thể nguồn Power BI chưa refresh, đang đọc **vùng cố định A2:A5** hoặc phiên bản workbook/extract cũ; cần kiểm nguồn, tên vùng, thời điểm refresh, quyền và kết quả tiêu thụ.

### Checklist trước khi công bố danh mục khách hàng động

- [ ] Đã phát biểu **grain** của bảng đơn và danh mục khách.
- [ ] Nguồn là **Excel Table** tên tblOrders với cột CustomerID, Status và khóa đơn được kiểm.
- [ ] Công thức dùng **FILTER → UNIQUE → SORT**, lọc PAID và loại CustomerID rỗng theo chính sách.
- [ ] **UNIQUE** dùng distinct mặc định, không dùng **exactly_once=TRUE**.
- [ ] Công thức spill nằm **ngoài Table**, vùng đầu ra không bị chặn bởi ô nhập tay/ô gộp.
- [ ] Các công thức và bộ lọc phụ thuộc được kiểm với **A2#**, không cố định A2:A5.
- [ ] Ban đầu danh mục có **4 mã**, sau thêm ba dòng có **5 mã**, thêm đúng C006.
- [ ] Dòng CANCELLED và PAID thiếu mã được **phân loại, không bị hiểu nhầm** thành khách.
- [ ] Đã đối soát **12 dòng, 10 PAID, 9 PAID có CustomerID, 5 mã, 2.950.000 VND** tiền PAID.
- [ ] Tổng theo khách **2.850.000 VND**, chênh **100.000 VND** được giải thích do thiếu CustomerID.
- [ ] Dữ liệu mới thực sự nằm trong tblOrders; nguồn ngoài và Pivot/dashboard được refresh khi cần.
- [ ] Kiểu CustomerID, khoảng trắng, số 0 đầu, mã trùng nguồn và tên từ master được kiểm.
- [ ] Không đếm thông báo “không có khách” thành một khách; có cảnh báo khi không có dữ liệu hoặc spill lỗi.
- [ ] Có metadata về **nguồn, ngày hoàn chỉnh mới nhất, kỳ báo cáo, phạm vi và người chịu trách nhiệm**.
- [ ] Phân quyền đối với danh sách khách và thao tác export được kiểm trước khi chia sẻ.

**Ghi nhớ:** **FILTER** chọn đúng khách theo điều kiện nghiệp vụ, **UNIQUE** lấy mỗi CustomerID một lần, **SORT** tạo thứ tự nhất quán, còn **Excel Table** giúp vùng nguồn bao gồm các giao dịch mới. **Vùng spill A2#** cho các phần khác của workbook dùng danh mục đang có thay vì một phạm vi cứng. Một danh mục chỉ đáng tin khi người dùng còn **kiểm trạng thái, mã rỗng, khóa, độ đủ nguồn và các lớp refresh**, không chỉ thấy danh sách đã tự tăng thêm một dòng.
