# Đặt tên các phép tính trung gian bằng LET để tránh tính lặp

Một công thức Excel có thể đúng về mặt toán học nhưng vẫn rất khó bảo trì. Ví dụ khi tính **giá trị giao dịch trung bình của một chi nhánh**, người viết có thể lặp cùng một biểu thức **FILTER** ở tử số, mẫu số và bước kiểm tra dữ liệu trống. Nếu sau này quy tắc giao dịch hợp lệ đổi từ “PAID” sang “PAID hoặc SETTLED”, một trong những biểu thức lặp có thể bị bỏ sót, khiến KPI sai mà Excel không báo lỗi.

**LET** cho phép **đặt tên kết quả trung gian ngay trong một công thức**, rồi dùng lại tên đó. Khi kết hợp với **mảng động (dynamic arrays)** như **FILTER, UNIQUE, SORT, SORTBY, TAKE**, LET giúp công thức BI dễ đọc, giảm tính lặp không cần thiết và làm rõ các bước: **phạm vi → lọc → tổng hợp → trình bày**.

Bài học thuộc chương **Mảng động trong Excel** của mô-đun **BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số và tổ chức báo cáo hỗ trợ quyết định kinh doanh bằng **Excel**, đồng thời giữ các nguyên tắc có thể chuyển sang Power BI, Tableau hoặc Looker. Nội dung tập trung vào cách sử dụng LET **đúng ngữ nghĩa và có kiểm tra số liệu**, không chỉ rút ngắn độ dài công thức.

## 1. Tại sao cần LET trong công thức phân tích?

Giả sử muốn lấy **trung bình giá trị của các giao dịch đã thanh toán tại CN01**. Một công thức chưa dùng LET có thể viết:

~~~excel
=SUM(
  FILTER(
    tblSales[AmountVND],
    (tblSales[Status]="PAID")*(tblSales[StoreID]="CN01")
  )
)/
ROWS(
  FILTER(
    tblSales[AmountVND],
    (tblSales[Status]="PAID")*(tblSales[StoreID]="CN01")
  )
)
~~~

Điều kiện **Status = PAID và StoreID = CN01** được viết lại hai lần. Nếu sau này thêm điều kiện kỳ hoặc loại nhóm đơn, người dùng phải sửa **cả hai**. Trên dữ liệu lớn, các biểu thức lặp có thể gây thêm công việc tính toán.

Viết bằng LET:

~~~excel
=LET(
  validRows,
    (tblSales[Status]="PAID")*
    (tblSales[StoreID]="CN01"),
  paidAmounts,
    FILTER(tblSales[AmountVND],validRows),
  SUM(paidAmounts)/ROWS(paidAmounts)
)
~~~

Trong công thức thứ hai:

- **validRows** là mảng 1/0 xác định dòng nào phù hợp.
- **paidAmounts** là mảng tiền **đã lọc một lần trong công thức**.
- Cả **SUM** và **ROWS** dùng lại paidAmounts.
- Biểu thức cuối cùng là **giá trị được trả về của LET**.

Trên bộ dữ liệu mẫu ở mục 3, CN01 có **5 giao dịch PAID**, tổng **650.000 VND**, nên kết quả trung bình là **130.000 VND/giao dịch**.

**Giới hạn:** ví dụ này giả định chắc chắn có giao dịch. Nếu không có dòng phù hợp, FILTER có thể trả **#CALC!** khi không khai báo giá trị dự phòng. Phần sau sẽ xử lý trường hợp 0 giao dịch có chủ đích.

## 2. Cú pháp LET và phạm vi tên

Cú pháp tổng quát:

~~~excel
=LET(name1,value1,[name2,value2],...,calculation)
~~~

Ở đây:

- **name1, name2,...** là tên các biến trung gian, không đặt trong dấu nháy.
- **value1, value2,...** có thể là số, văn bản, điều kiện, mảng hoặc biểu thức trả về một kết quả.
- **calculation** cuối cùng là biểu thức kết quả của công thức.
- LET cho phép tối đa **126 cặp tên/giá trị** theo giới hạn được tài liệu hóa cho hàm. Không nên tận dụng tối đa giới hạn này; công thức quá dài vẫn khó kiểm soát.

Ví dụ nhỏ:

~~~excel
=LET(
  gross,200000,
  discount,20000,
  net,gross-discount,
  net
)
~~~

Kết quả = **180.000**. Tên **gross**, **discount** và **net** chỉ tồn tại **trong công thức LET này**; chúng không tự tạo các ô dữ liệu, cột bảng hoặc Named Range có thể dùng ở công thức khác.

### 2.1. LET không phải hàm định nghĩa tên toàn workbook

| Khái niệm | Phạm vi | Dùng khi nào |
|---|---|---|
| **Tên trong LET** | Chỉ trong công thức LET hiện tại | Đặt tên phép lọc, tổng trung gian, mẫu số |
| **Named Range / Name Manager** | Có thể ở workbook hoặc sheet tùy cách khai báo | Tham số hoặc vùng dùng chung ở nhiều công thức |
| **LAMBDA có đặt tên** | Có thể định nghĩa thành hàm tái sử dụng khi cấu hình trong Name Manager | Tái sử dụng logic tính giữa nhiều công thức |
| **Calculated column của Excel Table** | Tính cho mỗi dòng của bảng | Tạo trường dòng như GrossVND, NetVND |
| **Measure của mô hình BI** | Được đánh giá theo ngữ cảnh lọc của mô hình | Chỉ số tổng hợp có định nghĩa dùng chung |

LET giúp tránh tính lặp **bên trong một công thức**, chứ không tự thay thế bảng dữ liệu nguồn, danh mục KPI hay cơ chế tái sử dụng giữa các workbook.

### 2.2. Quy tắc đặt tên

Nên dùng tên nói rõ ý nghĩa như **paidMask, eligibleAmounts, storeTotal, companyTotal, periodEndExcl**. Đừng dùng những tên dễ nhầm với địa chỉ ô hoặc ký hiệu Excel không cho phép: tên phải tuân thủ **quy tắc tên hợp lệ của Excel**, không phải tên bất kỳ. Ví dụ tên **c** có thể xung đột quy tắc tham chiếu R1C1, và **A1** được hiểu là địa chỉ ô, nên không dùng làm tên LET.

Tên trong LET **không phân biệt chữ hoa/chữ thường**, và tên phía sau có thể sử dụng tên được khai báo trước nó. Điều này giúp viết logic tuần tự:

~~~excel
=LET(
  salesValue,250000,
  refundValue,40000,
  netValue,salesValue-refundValue,
  netValue
)
~~~

Kết quả = **210.000**. Không dùng tên trước khi định nghĩa; nên để tên biểu thị **tử số, mẫu số, đơn vị hoặc vai trò**.

### 2.3. LET có thực sự tính một lần không?

LET được thiết kế để **tính và dùng lại biểu thức đã đặt tên trong cùng một lần đánh giá công thức**, thay vì viết lại cùng biểu thức nhiều lần. Điều này có thể tăng hiệu quả khi một phép FILTER/SORT đắt được dùng lại, đồng thời làm công thức dễ sửa.

Tuy vậy, không nên hứa **“nhanh gấp đôi”** trong mọi trường hợp. Tốc độ phụ thuộc kích thước dữ liệu, phiên bản Excel, cách tính lại, bộ nhớ và loại hàm. LET **không chia sẻ bộ nhớ đệm giữa các ô công thức độc lập** và không thay đổi dữ liệu nguồn. Cần đo trên workbook thật nếu mục tiêu là tối ưu hiệu năng.

## 3. Bộ dữ liệu thực hành xuyên suốt

Một chuỗi bán lẻ **giả định** có các giao dịch trong ngày **05–10/11/2026** theo **Asia/Ho_Chi_Minh**. Mỗi dòng đại diện **một giao dịch bán**, có mã SaleID duy nhất, gắn với một nhóm hàng chính; trong dữ liệu thực, nếu một đơn có nhiều dòng sản phẩm, phải chốt lại grain và không xem số dòng bằng số đơn. Giá trị **AmountVND** là số tiền của giao dịch đã ghi nhận theo trạng thái, đơn vị **VND**, chưa đưa vào ví dụ chiết khấu/hoàn hay đa tiền tệ.

| SaleID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| S01 | 05/11/2026 | CN01 | Phụ kiện | 120.000 | PAID |
| S02 | 05/11/2026 | CN01 | Thời trang | 200.000 | PAID |
| S03 | 06/11/2026 | CN02 | Phụ kiện | 90.000 | PAID |
| S04 | 06/11/2026 | CN02 | Thời trang | 160.000 | PAID |
| S05 | 07/11/2026 | CN01 | Phụ kiện | 80.000 | PAID |
| S06 | 07/11/2026 | CN03 | Gia dụng | 140.000 | PAID |
| S07 | 08/11/2026 | CN02 | Phụ kiện | 70.000 | CANCELLED |
| S08 | 08/11/2026 | CN03 | Thời trang | 110.000 | PAID |
| S09 | 09/11/2026 | CN01 | Gia dụng | 150.000 | PAID |
| S10 | 09/11/2026 | CN03 | Phụ kiện | 60.000 | PAID |
| S11 | 10/11/2026 | CN02 | Gia dụng | 130.000 | PAID |
| S12 | 10/11/2026 | CN01 | Thời trang | 100.000 | PAID |

**Quy tắc KPI:** khi tính doanh thu đã thanh toán, **chỉ tính Status = "PAID"**, không cộng S07 CANCELLED. Dữ liệu đã được giả định **đủ và hợp lệ cho cả 6 ngày**; trong vận hành thật cần có trạng thái nguồn đã chốt trước khi hiểu tổng tiền là chính thức.

Các mốc tự kiểm tra:

| Mục | Giá trị mong đợi |
|---|---:|
| Tổng dòng nguồn | **12** |
| Giao dịch PAID | **11** |
| Giao dịch CANCELLED | **1** |
| Tổng AmountVND nguồn, chưa lọc | **1.410.000 VND** |
| Doanh thu PAID toàn chuỗi | **1.340.000 VND** |
| PAID của CN01 | **650.000 VND**, 5 giao dịch |
| PAID của CN02 | **380.000 VND**, 3 giao dịch |
| PAID của CN03 | **310.000 VND**, 3 giao dịch |
| PAID nhóm Phụ kiện | **350.000 VND** |
| PAID nhóm Thời trang | **570.000 VND** |
| PAID nhóm Gia dụng | **420.000 VND** |

Đối soát: **650.000 + 380.000 + 310.000 = 1.340.000**, cũng bằng **350.000 + 570.000 + 420.000**. Tiền CANCELLED **70.000** giải thích chênh giữa tổng mọi trạng thái **1.410.000** và tổng PAID **1.340.000**.

### 3.1. Chuẩn bị Excel Table

Đưa bảng vào sheet **01_RawSales**, dùng **Insert → Table**, đặt tên **tblSales**. Giữ thứ tự cột **SaleID, BusinessDate, StoreID, Category, AmountVND, Status** như ví dụ, vì phần chọn cột trong công thức Top N dựa trên thứ tự đó.

Kiểu dữ liệu cần chốt:

- **SaleID, StoreID, Category, Status** là Text, giữ nguyên mã.
- **BusinessDate** là Date thật, không phải chuỗi chỉ giống định dạng ngày.
- **AmountVND** là Number theo VND, không lưu chuỗi có dấu phân cách tiền tệ bên trong giá trị.
- Một SaleID được kỳ vọng xuất hiện **một lần** trong bộ mẫu.

Dữ liệu thật có thể nhận từ Power Query; nên giữ **Raw → bảng tính toán/kiểm tra → Report** phân trách nhiệm. Công thức LET phục vụ tính toán và trình bày, không dùng để chỉnh tay giá trị nguồn.

## 4. Viết công thức đầu tiên: tính một lần và dùng lại

### 4.1. Không lặp FILTER ở tử số và mẫu số

Muốn tính **giá trị trung bình mỗi giao dịch PAID tại CN01**:

~~~excel
=LET(
  paidCN01,
    FILTER(
      tblSales[AmountVND],
      (tblSales[Status]="PAID")*
      (tblSales[StoreID]="CN01")
    ),
  SUM(paidCN01)/ROWS(paidCN01)
)
~~~

Theo mẫu:

- paidCN01 = **{120.000; 200.000; 80.000; 150.000; 100.000}** theo thứ tự dòng nguồn.
- SUM(paidCN01) = **650.000 VND**.
- ROWS(paidCN01) = **5**.
- Trung bình = **130.000 VND/giao dịch**.

Các dấu chấm phân cách nghìn trong mảng vừa diễn giải là **định dạng hiển thị**, không phải cú pháp hằng số mảng phải nhập vào Excel. Cách dễ kiểm tra là dùng công thức FILTER riêng để nhìn năm kết quả rồi đối chiếu.

Không gọi chỉ số trên là **AOV theo đơn hàng** nếu một đơn có thể có nhiều dòng hoặc nhiều giao dịch; đây là **trung bình theo dòng giao dịch của bộ mẫu**.

### 4.2. Xử lý trường hợp không có dòng phù hợp

Nếu đổi điều kiện thành CN04 (không có trong tập mẫu), FILTER không có kết quả có thể trả **#CALC!**. Cách viết rõ ràng:

~~~excel
=LET(
  storePick,$B$3,
  paidMask,
    (tblSales[Status]="PAID")*
    (tblSales[StoreID]=storePick),
  hits,SUM(paidMask),
  IF(
    hits=0,
    "Không có giao dịch",
    LET(
      paidAmounts,FILTER(tblSales[AmountVND],paidMask),
      SUM(paidAmounts)/ROWS(paidAmounts)
    )
  )
)
~~~

Trong ví dụ:

- **B3 = CN01:** 130.000 VND/giao dịch.
- **B3 = CN04:** văn bản “Không có giao dịch”.
- **B3 = CN02:** 380.000/3 ≈ **126.666,67 VND/giao dịch**.

Ở đây **hits** được đặt tên để phân biệt **không có dòng** với **giá trị hợp lệ bằng 0**. Dùng IF kiểm tra trước khi tính trung bình, không tự đổi tỷ lệ không xác định thành 0 một cách tùy tiện.

Nếu người dùng cần số thực để vẽ biểu đồ, cần có quy tắc biểu diễn trạng thái không có mẫu số (ví dụ trả NA() và hiển thị chú thích), thay vì chỉ thay mọi lỗi bằng 0.

### 4.3. Lặp biểu thức trong một công thức không phải lặp dữ liệu

LET có thể giúp giảm tính lặp của **một FILTER được dùng ở hai nơi**. Nhưng nếu cần tổng PAID theo 20 cửa hàng, việc sao chép 20 công thức LET độc lập vẫn khiến mỗi ô có phép lọc riêng. Khi đó cân nhắc **PivotTable, SUMIFS có danh sách tham số hoặc bảng tổng hợp từ Power Query** thay vì nghĩ LET thay thế được mọi tối ưu mô hình dữ liệu.

## 5. LET với nhiều điều kiện: đặt tên mặt nạ lọc

Cấu trúc thường dùng trong phân tích BI:

~~~text
tham số kỳ/cửa hàng
    ↓
isPaid + inPeriod + inStore
    ↓
mask = isPaid * inPeriod * inStore
    ↓
FILTER(giá trị, mask)
    ↓
SUM / AVERAGE / SORT / bảng chi tiết
~~~

Trong Excel, phép nhân mảng Boolean thể hiện điều kiện **AND**; phép cộng mảng Boolean có thể thể hiện **OR** nếu dùng phép kiểm tra khác 0. Phải đặt ngoặc rõ để tránh lỗi thứ tự ưu tiên toán tử.

### 5.1. Báo cáo có ba ô tham số

Trên sheet **03_Report**, đặt:

| Ô | Ý nghĩa | Giá trị ví dụ |
|---|---|---|
| **B2** | Ngày bắt đầu | 05/11/2026, kiểu Date |
| **C2** | Ngày kết thúc bao gồm | 10/11/2026, kiểu Date |
| **B3** | Cửa hàng chọn | CN01 hoặc văn bản **Tất cả** |

Công thức **tổng doanh thu PAID** với LET:

~~~excel
=LET(
  startDay,$B$2,
  endDayExcl,$C$2+1,
  storePick,$B$3,
  isPaid,--(tblSales[Status]="PAID"),
  inPeriod,
    --(tblSales[BusinessDate]>=startDay)*
    --(tblSales[BusinessDate]<endDayExcl),
  inStore,
    IF(
      storePick="Tất cả",
      1,
      --(tblSales[StoreID]=storePick)
    ),
  mask,isPaid*inPeriod*inStore,
  SUM(FILTER(tblSales[AmountVND],mask,0))
)
~~~

Giải thích:

- **endDayExcl = ngày cuối + 1** thể hiện khoảng **[đầu kỳ, đầu ngày kế tiếp)**. Với cột Date, cách này bao gồm trọn ngày cuối. Nếu nguồn chứa timestamp, phải bảo đảm thời gian đã quy về **múi giờ nghiệp vụ** trước khi lọc.
- **isPaid** đánh dấu giao dịch hợp lệ theo KPI.
- **inPeriod** đánh dấu giao dịch trong kỳ đang chọn.
- **inStore** là 1 với mọi dòng nếu chọn “Tất cả”, hoặc 1/0 theo StoreID.
- **mask** tổng hợp các điều kiện rồi dùng đúng **một lần FILTER**.
- Tham số thứ ba của FILTER là **0** khi không có dòng; cách dùng này phù hợp phép **SUM tiền** nếu kỳ đã được kiểm tra đầy đủ. Nó không phù hợp cho một bảng chi tiết vì sẽ sinh số 0 dễ bị hiểu thành bản ghi thật.

Kết quả kỳ 05–10/11:

- B3 = **Tất cả**: **1.340.000 VND**.
- B3 = **CN01**: **650.000 VND**.
- B3 = **CN02**: **380.000 VND**.
- B3 = **CN03**: **310.000 VND**.

Nên kiểm tra **B2 <= C2** và ngày hợp lệ. Nếu người dùng nhập kỳ ngược hoặc tháng chưa có dữ liệu hoàn chỉnh, không mặc định coi tổng 0 là báo cáo chính thức.

### 5.2. OR và AND trong mặt nạ

Ví dụ lấy giao dịch PAID thuộc **CN01 hoặc CN02**:

~~~excel
=LET(
  isPaid,tblSales[Status]="PAID",
  isSelected,
    (tblSales[StoreID]="CN01")+
    (tblSales[StoreID]="CN02"),
  mask,isPaid*(isSelected>0),
  FILTER(tblSales[AmountVND],mask,"Không có dữ liệu")
)
~~~

Dấu **+** biểu thị OR, nhưng khi một dòng khớp cả hai điều kiện (ở các bài toán khác), tổng có thể lớn hơn 1; cách so **>0** chuyển lại thành Boolean rõ ràng. Dấu **\*** biểu thị AND. Trong bài này mã cửa hàng loại trừ nhau, nhưng công thức vẫn nên viết sao cho dễ kiểm tra.

### 5.3. Dùng LET với SUMIFS khi không cần mảng chi tiết

Không phải trường hợp nào cũng cần FILTER. Nếu cần **một giá trị tổng** theo điều kiện, SUMIFS có thể ngắn và dễ bảo trì:

~~~excel
=LET(
  chosenStore,$B$3,
  startDay,$B$2,
  endDayExcl,$C$2+1,
  SUMIFS(
    tblSales[AmountVND],
    tblSales[Status],"PAID",
    tblSales[StoreID],chosenStore,
    tblSales[BusinessDate],">="&startDay,
    tblSales[BusinessDate],"<"&endDayExcl
  )
)
~~~

Công thức này giả định **B3 là một StoreID cụ thể**, không phải “Tất cả”; nếu muốn lựa chọn “Tất cả” phải viết nhánh riêng hoặc dùng công thức mask ở trên. LET vẫn có ích vì đặt tên tham số kỳ, nhưng ở trường hợp đơn giản, có thể dùng SUMIFS trực tiếp nếu rõ hơn.

## 6. LET với FILTER, UNIQUE và SORT: sinh danh sách động

Đặt công thức sau ở ô **E6** trên Report, **ngoài Excel Table**:

~~~excel
=LET(
  paidCategories,
    FILTER(
      tblSales[Category],
      tblSales[Status]="PAID"
    ),
  SORT(UNIQUE(paidCategories))
)
~~~

Công thức có ba bước:

1. FILTER lấy các nhóm của giao dịch PAID.
2. UNIQUE loại nhóm trùng.
3. SORT sắp xếp danh sách để báo cáo dễ đọc.

Với tập mẫu, kết quả có **3 nhóm**:

- **Gia dụng**
- **Phụ kiện**
- **Thời trang**

Thứ tự hiển thị có thể phụ thuộc quy tắc so sánh văn bản và ngôn ngữ ở môi trường Excel; không nên dùng vị trí hàng sau SORT làm định danh nghiệp vụ.

### 6.1. Phạm vi tràn (spill range)

Giả sử kết quả nằm ở **E6:E8**. Công thức chỉ tồn tại ở **ô neo E6**, còn các ô dưới là **kết quả tràn**. Ở công thức khác, **E6#** tham chiếu đến **toàn bộ mảng đang tràn** từ E6.

Tại **F6**, có thể tính doanh thu PAID của từng nhóm trong danh sách E6#:

~~~excel
=SUMIFS(
  tblSales[AmountVND],
  tblSales[Category],E6#,
  tblSales[Status],"PAID"
)
~~~

Kết quả đối soát (theo tên nhóm, không phụ thuộc thứ tự sắp xếp):

| Category | PAID AmountVND |
|---|---:|
| Gia dụng | **420.000 VND** |
| Phụ kiện | **350.000 VND** |
| Thời trang | **570.000 VND** |
| **Tổng** | **1.340.000 VND** |

Vì E6# có ba giá trị, SUMIFS trong môi trường Excel mảng động trả **ba tổng tương ứng**, rồi tràn từ F6. Nếu danh sách danh mục thay đổi, vùng E6# và kết quả F6 có thể mở rộng hoặc thu hẹp.

**Đừng đặt công thức mảng tràn trong cột của Excel Table.** Dynamic array spill được đặt ở vùng lưới thông thường; Excel Table thích hợp làm **nguồn dữ liệu có cấu trúc**, không phải nơi đặt cả một bảng kết quả tràn nhiều hàng.

### 6.2. Chú ý không trộn số liệu đã lọc và chưa lọc

Công thức E6 chỉ lấy các category có **PAID**, và công thức F6 cũng chỉ SUM **PAID**. Nếu F6 bỏ điều kiện Status, nhóm Phụ kiện sẽ bị cộng thêm dòng CANCELLED 70.000 và kết quả thành **420.000 VND**, dù danh sách E6 vẫn xuất phát từ PAID.

**Đồng nhất điều kiện trong mọi phép tính** là tiêu chuẩn cơ bản của báo cáo BI. LET giúp đặt tên điều kiện *trong một công thức*, nhưng không tự buộc hai công thức E6/F6 dùng cùng quy tắc; khi báo cáo lớn nên có lớp dữ liệu đã chuẩn hóa hoặc measure trung tâm.

### 6.3. Không nên dùng phép SUMIFS trên mảng FILTER như một vùng tham chiếu tùy ý

SUMIFS được thiết kế để nhận các **range** tương ứng. Một mảng kết quả tạm thời từ FILTER không phải lúc nào cũng hoạt động như một **range thực** đối với các đối số range của SUMIFS ở mọi phiên bản. Mẫu trên dùng **tblSales[AmountVND] và tblSales[Category]** làm range thực, còn **E6#** chỉ làm danh sách điều kiện — cách dùng thường rõ ràng và an toàn hơn.

Nếu cần tổng hợp toàn bộ từ mảng đã lọc trong **một công thức**, có thể dùng thêm **MAP/LAMBDA/HSTACK** ở các phiên bản Excel hỗ trợ; xem mục tiếp theo về tính tương thích.

## 7. Tạo bảng tổng hợp trong một LET với MAP, LAMBDA và HSTACK

Ở các phiên bản **Microsoft 365 hỗ trợ MAP, LAMBDA và HSTACK**, có thể đặt tất cả bước trong cùng một công thức, không cần tách E6/F6:

~~~excel
=LET(
  paidMask,tblSales[Status]="PAID",
  categories,FILTER(tblSales[Category],paidMask),
  amounts,FILTER(tblSales[AmountVND],paidMask),
  categoryList,SORT(UNIQUE(categories)),
  totals,
    MAP(
      categoryList,
      LAMBDA(oneCategory,
        SUM(FILTER(amounts,categories=oneCategory,0))
      )
    ),
  HSTACK(categoryList,totals)
)
~~~

Cách đọc theo từng tên:

1. **paidMask:** tập giao dịch hợp lệ.
2. **categories:** cột danh mục chỉ gồm các dòng PAID.
3. **amounts:** cột tiền **lọc bằng chính paidMask** nên các vị trí khớp với categories.
4. **categoryList:** danh sách nhóm duy nhất, sắp xếp.
5. **totals:** MAP chạy một LAMBDA theo **từng nhóm**, tính SUM của amounts ở nhóm tương ứng.
6. **HSTACK:** ghép hai cột **nhóm** và **tiền**, trả về một mảng động nhiều hàng.

Kết quả vẫn là **Gia dụng 420.000, Phụ kiện 350.000, Thời trang 570.000 VND**. LET giúp không phải lặp hai lần điều kiện “PAID” và không phải tự tạo danh sách nhóm tĩnh.

### 7.1. Hệ quả khi không có giao dịch nào

Nếu bảng nguồn không có dòng PAID, cả **FILTER(categories)** và **FILTER(amounts)** có thể gặp trường hợp mảng rỗng; FILTER không trả một mảng rỗng đúng nghĩa trong các tình huống này và có thể hiển thị **#CALC!**.

Cách triển khai có kiểm soát là xác nhận **số dòng phù hợp** trước:

~~~excel
=LET(
  paidMask,tblSales[Status]="PAID",
  paidCount,SUM(--paidMask),
  IF(
    paidCount=0,
    "Không có giao dịch PAID",
    LET(
      categories,FILTER(tblSales[Category],paidMask),
      amounts,FILTER(tblSales[AmountVND],paidMask),
      categoryList,SORT(UNIQUE(categories)),
      totals,
        MAP(
          categoryList,
          LAMBDA(item,
            SUM(FILTER(amounts,categories=item,0))
          )
        ),
      HSTACK(categoryList,totals)
    )
  )
)
~~~

Phần văn bản **“Không có giao dịch PAID”** chỉ là trạng thái hiển thị, không phải một hàng danh mục và doanh thu hợp lệ. Khi dùng mảng kết quả cho biểu đồ hoặc bước tính tiếp, cần xử lý trạng thái này một cách riêng biệt.

**Lưu ý hiệu năng:** MAP chạy phép lọc theo từng nhóm; với rất nhiều danh mục và hàng triệu giao dịch, cách này có thể đắt hơn PivotTable hoặc tổng hợp ở Power Query/SQL. LET giảm lặp trong công thức, không bảo đảm đây là phương pháp nhóm dữ liệu hiệu quả nhất trên mọi quy mô.

## 8. Dùng LET để lọc và sắp xếp Top N

Báo cáo thường cần **Top 3 giao dịch PAID của chi nhánh CN01 theo số tiền**. Nếu vừa dùng FILTER, vừa SORTBY, vừa TAKE, các biểu thức trung gian nên được đặt tên để dễ kiểm tra.

Tại một ô trống ngoài Table trên sheet Report:

~~~excel
=LET(
  storePick,"CN01",
  takeCount,3,
  mask,
    (tblSales[Status]="PAID")*
    (tblSales[StoreID]=storePick),
  hits,SUM(mask),
  IF(
    hits=0,
    "Không có giao dịch",
    LET(
      records,FILTER(tblSales[[SaleID]:[Status]],mask),
      ordered,
        SORTBY(
          records,
          CHOOSECOLS(records,5),-1,
          CHOOSECOLS(records,1),1
        ),
      TAKE(ordered,MIN(takeCount,ROWS(ordered)))
    )
  )
)
~~~

Điều kiện để công thức đúng theo ví dụ:

- Các cột từ **SaleID đến Status** trong tblSales phải liền nhau theo thứ tự đã nêu ở mục 3.
- **Cột thứ năm** của records là **AmountVND**; dùng **-1** để xếp tiền giảm dần.
- **Cột thứ nhất** là SaleID; dùng **+1** làm tiêu chí phụ khi bằng tiền để thứ tự ổn định.
- **TAKE** lấy tối đa ba dòng, không lỗi khi chi nhánh có ít hơn ba.
- Biến **hits** cho phép báo trạng thái rõ khi không có giao dịch.

### Kết quả Top 3 ở CN01

| Xếp theo tiền | SaleID | StoreID | AmountVND |
|---|---|---|---:|
| 1 | S02 | CN01 | **200.000 VND** |
| 2 | S09 | CN01 | **150.000 VND** |
| 3 | S01 | CN01 | **120.000 VND** |

Đây là **Top 3 giao dịch theo số tiền**, không phải **Top 3 khách hàng** hay **Top 3 sản phẩm**. Muốn thay đổi đối tượng xếp hạng phải thay đổi grain hoặc phép tổng hợp trước khi SORTBY.

### 8.1. Khi cần Top N động theo tham số

Có thể thay **storePick** bằng **$B$3** và **takeCount** bằng **$B$4**. Nhưng B4 cần được ràng buộc **số nguyên dương** bằng Data Validation; giá trị 0 hoặc số âm có thể làm TAKE trả lỗi hoặc hành vi không đúng ý nghĩa Top N.

Không mặc định dùng giá trị Top N bằng số âm để “lấy cuối bảng” nếu mục tiêu nghiệp vụ là Top N lớn nhất. Cần có quy tắc rõ cho trường hợp ít hơn N dòng, nhiều giao dịch hòa hạng và điều kiện lọc.

### 8.2. Xếp hạng là xếp hạng trên phạm vi nào?

Nếu người dùng lọc chỉ CN01, Top 3 phải là trong **CN01**. Nếu chuyển “Tất cả”, kết quả sẽ là Top 3 **toàn chuỗi**. Nhãn báo cáo phải đổi tương ứng; một công thức động có thể đúng mà tiêu đề tĩnh vẫn gây hiểu nhầm.

Trong toàn chuỗi ở bộ mẫu, các giao dịch lớn nhất lần lượt:

- **S02: 200.000 VND**.
- **S04: 160.000 VND**.
- **S09: 150.000 VND**.

Nếu muốn Top 3 **sản phẩm theo tổng doanh thu**, trước tiên phải SUM theo danh mục/sản phẩm rồi mới xếp; dùng Top 3 dòng giao dịch sẽ không thay thế được.

## 9. Dùng LET để đặt tên tử số và mẫu số của KPI

Nhiều chỉ số BI là tỷ lệ. Viết rõ tên tử số, mẫu số giúp tránh sai mẫu số khi đổi filter.

Ví dụ: **CN01 đóng góp bao nhiêu phần trăm doanh thu PAID toàn chuỗi**?

~~~excel
=LET(
  paidMask,tblSales[Status]="PAID",
  allRevenue,
    SUM(FILTER(tblSales[AmountVND],paidMask,0)),
  cn01Revenue,
    SUM(
      FILTER(
        tblSales[AmountVND],
        paidMask*(tblSales[StoreID]="CN01"),
        0
      )
    ),
  IF(allRevenue=0,NA(),cn01Revenue/allRevenue)
)
~~~

Kết quả = **650.000 / 1.340.000 ≈ 48,51%**. Định dạng ô là Percentage, hai chữ số thập phân; **giá trị số gốc là khoảng 0,4851**, không phải 48,51.

Tên **allRevenue** cho thấy mẫu số là toàn chuỗi, dù người dùng đang xem CN01. Nếu muốn tỷ trọng **trong các cửa hàng được chọn**, phải thay mẫu số và nhãn rõ ràng.

Nếu không có doanh thu PAID nào, tỷ lệ này **không xác định**. Công thức chủ động dùng **NA()** để tránh hiển thị 0% như một chỉ số hợp lệ; giao diện hoặc báo cáo xuất có thể đổi #N/A sang chú thích “Không có cơ sở tính” theo quy tắc thiết kế.

### 9.1. Mẫu số bằng 0 và tỷ lệ âm

Có thể dùng **IF(denominator=0,NA(),numerator/denominator)** hoặc **IFERROR** trong những tình huống đã kiểm soát, nhưng không nên **IFERROR(mọi thứ,0)** vì nó còn che lỗi dữ liệu, tên cột hoặc công thức.

Nếu nguồn có số tiền âm (hoàn/hủy/điều chỉnh), tỷ trọng trên **tổng ròng âm hoặc gần 0** có thể mất ý nghĩa thông thường. Chủ KPI phải định nghĩa rõ trước khi dùng mảng động.

### 9.2. LET không sửa được KPI sai grain

Giả sử bảng dữ liệu thật có **hai dòng sản phẩm cho cùng một OrderID**. Số dòng trong FILTER không còn là số đơn. Dù LET giúp đặt tên điều kiện, **ROWS(filteredRows)** vẫn đếm **dòng**, không đếm **đơn phân biệt**.

Cần dùng **UNIQUE trên khóa đơn đã chuẩn hóa** hoặc lớp tổng hợp cấp đơn, xét trùng OrderID giữa cửa hàng/hệ thống. Không viết tên biến **orderCount** cho ROWS nếu mỗi dòng không phải một đơn.

## 10. LET cùng LAMBDA: tránh lặp một quy tắc ở nhiều phép tính

LET có thể chứa **LAMBDA tạm thời** để tái sử dụng một phép tính nhiều lần **trong cùng công thức**. Ví dụ tính phần trăm một cửa hàng trong toàn bộ với một hàm chia an toàn:

~~~excel
=LET(
  safeRatio,
    LAMBDA(numerator,denominator,
      IF(denominator=0,NA(),numerator/denominator)
    ),
  totalRevenue,
    SUMIFS(
      tblSales[AmountVND],
      tblSales[Status],"PAID"
    ),
  cn01Revenue,
    SUMIFS(
      tblSales[AmountVND],
      tblSales[Status],"PAID",
      tblSales[StoreID],"CN01"
    ),
  safeRatio(cn01Revenue,totalRevenue)
)
~~~

Trong công thức, **safeRatio** là tên của một LAMBDA được dùng tại cuối LET. Kết quả bằng **48,51%** sau định dạng.

Điểm cần lưu ý:

- Cặp tên LAMBDA **numerator, denominator** là tham số riêng của hàm, không phải cột nguồn.
- Tên **safeRatio** chỉ sống trong công thức này. Muốn dùng giữa nhiều sheet, cân nhắc đặt LAMBDA trong Name Manager với cơ chế phiên bản và kiểm thử.
- LET không phải công cụ thay thế **Data Validation, Power Query** hoặc việc phân quyền sửa công thức.

### 10.1. Quy tắc đặt tên phục vụ đọc và kiểm toán

Tên tốt thể hiện ý nghĩa, không chỉ rút ngắn:

| Tên khó hiểu | Tên rõ hơn | Lý do |
|---|---|---|
| x | paidMask | Cho biết đây là điều kiện giao dịch đã thanh toán |
| a | eligibleAmounts | Là tập tiền sau lọc |
| z | companyRevenue | Là mẫu số toàn chuỗi |
| t1 | periodStart | Là đầu kỳ |
| t2 | periodEndExcl | Là ngày kết thúc loại trừ |
| n | matchedCount | Là số dòng khớp điều kiện |

LET có thể thành một “đoạn chương trình nhỏ”. Nếu quá nhiều tên làm công thức khó theo dõi, hãy chuyển các bước làm sạch và tính trường nguồn sang **Power Query**, còn LET giữ các phép tổng hợp có tham số trong Report.

## 11. Mảng động: điểm mạnh và giới hạn khi dùng LET

### 11.1. Một công thức có thể trả nhiều ô

Nếu công thức LET cuối cùng trả:

~~~excel
FILTER(
  tblSales[[SaleID]:[Status]],
  tblSales[Status]="PAID"
)
~~~

nó có thể **tràn nhiều hàng và cột**. Nếu LET bao ngoài, mảng vẫn tràn từ **một ô neo**. Giá trị của các ô tràn phụ thuộc dữ liệu nguồn và bộ lọc, không nên gõ đè trực tiếp vào các ô đó.

**Ô neo** chứa công thức; các ô khác thuộc vùng tràn của nó. Để dùng toàn vùng tràn trong công thức khác, có thể tham chiếu **ô neo kèm dấu #**, ví dụ **E6#**.

### 11.2. Không đặt spill trong Excel Table

Một công thức trả nhiều hàng thường cần đặt ở **vùng ô thường bên ngoài Table**. Excel Table có thể là **nguồn** của dynamic array thông qua structured references, nhưng không phải nơi phù hợp để cho cả một mảng kết quả tràn nhiều hàng.

Nếu cần đầu ra cho PivotTable hoặc mô hình BI có schema ổn định, hãy cân nhắc load kết quả từ Power Query hoặc bảng tổng hợp đã thiết kế. Spill thay đổi kích thước là một tiện ích tương tác, nhưng có thể gây khó khăn cho quy trình xuất/giao diện khi tên cột hoặc số hàng thay đổi bất ngờ.

### 11.3. Nguyên nhân phổ biến của #SPILL!

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Vùng dự kiến tràn có ô chứa dữ liệu khác | #SPILL! khi công thức cần mở rộng | Dọn nội dung chắn **sau khi xác minh không phải dữ liệu cần giữ** |
| Có ô merge trong vùng | Excel không thể đặt từng giá trị vào ô hợp nhất | Unmerge hoặc đổi vị trí đầu ra |
| Đặt công thức trả nhiều ô bên trong Table | Không thể spill trong cột Table | Chuyển ô neo ra ngoài Table |
| Không đủ chỗ ở rìa sheet | Mảng vượt giới hạn hàng/cột | Đổi vị trí hoặc giảm kích thước |
| Kích thước mảng không ổn định | Excel khó xác định vùng tràn | Tránh hàm thay đổi kích thước không ổn định trong phép tạo mảng |

Khi gặp #SPILL!, không tự cắt mảng thành một dòng rồi coi là kết quả đầy đủ. Phải kiểm tra nguồn và những ô đang cản vùng kết quả.

### 11.4. Một số lỗi khác cần phân biệt

| Thông báo | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| **#CALC!** | FILTER không có dòng và thiếu if_empty; mảng không hỗ trợ dạng rỗng | Kiểm tra mask và số dòng phù hợp |
| **#NAME?** | Hàm không có ở phiên bản Excel, tên LET sai hoặc typo | Kiểm tra hỗ trợ LET/FILTER/TAKE/MAP và tên trong công thức |
| **#VALUE!** | Mảng điều kiện khác chiều mảng nguồn, tham số sai kiểu | Kiểm tra số hàng và kiểu của các mảng |
| **#REF!** | Tham chiếu bị hỏng; mảng động liên kết workbook khác khi workbook nguồn đóng có thể không được hỗ trợ | Kiểm tra tham chiếu, tệp nguồn và kết nối |
| **#DIV/0!** | Mẫu số 0 khi tính tỷ lệ | Kiểm tra định nghĩa mẫu số và tình trạng nguồn |
| **#N/A** | NA() được dùng chủ ý hoặc lookup không có kết quả | Phân biệt trạng thái có chủ đích với lỗi tra cứu |

Không dùng **IFERROR(...,0)** để che mọi trường hợp, vì một lỗi schema hoặc phạm vi mảng có thể âm thầm biến thành KPI bằng 0.

### 11.5. Khả năng tương thích

- **LET** cần phiên bản Excel hỗ trợ hàm này; không phải mọi bản Excel cũ đều tính được.
- **FILTER, SORT, UNIQUE** cần Excel có cơ chế dynamic arrays phù hợp.
- **TAKE, CHOOSECOLS, HSTACK, MAP** là những hàm mới hơn; có thể không có trong một số môi trường dù LET hoạt động.
- **LAMBDA** cũng đòi hỏi phiên bản phù hợp; tùy phiên bản, môi trường web/desktop và chính sách cập nhật của tổ chức, tính khả dụng có thể khác nhau.
- Trong một số tình huống, **liên kết dynamic array giữa hai workbook** chỉ được hỗ trợ khi các workbook cần thiết đang mở; việc đóng workbook nguồn có thể gây #REF! sau khi tính lại.

Trước khi triển khai, hãy kiểm tra phiên bản Excel của **người nhận file**, không chỉ phiên bản của người tạo. Nếu cần tương thích rộng, có thể tách output bằng **Power Query/PivotTable**, hoặc chọn công thức đã được kiểm tra trên bản Excel mục tiêu.

## 12. Hiệu năng: LET giúp gì và không giúp gì?

### 12.1. Ba cấp tối ưu khác nhau

1. **Tránh lặp trong một công thức:** LET giữ một mask hoặc FILTER dùng ở nhiều phép tính.
2. **Tránh quét toàn bộ dữ liệu vô ích:** lọc theo kỳ, trạng thái, cửa hàng; dùng **Excel Table** thay vì tham chiếu toàn cột khi không cần.
3. **Giảm lặp giữa nhiều công thức và nhiều báo cáo:** có thể cần một bảng tổng hợp Power Query, PivotTable, Data Model hoặc data mart. LET **không tự chia sẻ mảng đã lọc giữa 100 ô công thức độc lập**.

Nếu workbook có hàng trăm nghìn dòng và hàng trăm công thức LET mỗi ô lọc toàn bộ bảng, quy trình refresh vẫn có thể chậm. Đo thời gian tính trên dữ liệu đại diện và cân nhắc chuyển phép nhóm ra khỏi lưới Excel.

### 12.2. Công thức đơn giản đôi khi tốt hơn

Nếu chỉ cần tổng PAID của CN01:

~~~excel
=SUMIFS(
  tblSales[AmountVND],
  tblSales[Status],"PAID",
  tblSales[StoreID],"CN01"
)
~~~

có thể rõ ràng hơn một LET dài. Dùng LET khi có **phép tính thực sự được dùng lại**, nhiều điều kiện dễ sai hoặc cần đặt tên để kiểm toán.

LET không phải mục tiêu tự thân; **độ đúng, dễ bảo trì và hiệu năng đo được** mới là tiêu chuẩn.

### 12.3. Chọn các điểm kiểm soát

Với công thức dài, có thể tạm đổi **biểu thức cuối** thành tên biến để xem kết quả trung gian, ví dụ đổi:

~~~excel
=LET(
  paidMask,tblSales[Status]="PAID",
  paidAmounts,FILTER(tblSales[AmountVND],paidMask),
  SUM(paidAmounts)
)
~~~

thành:

~~~excel
=LET(
  paidMask,tblSales[Status]="PAID",
  paidAmounts,FILTER(tblSales[AmountVND],paidMask),
  paidAmounts
)
~~~

Khi đó ô neo hiển thị **11 giá trị tiền PAID** theo dạng mảng tràn. Cách này hữu ích để kiểm tra **bộ lọc có bỏ đúng S07 CANCELLED hay không**. Sau khi kiểm tra, khôi phục biểu thức cuối thành SUM; đừng để công thức điều tra tràn vào khu vực báo cáo chính mà không có chú thích.

## 13. Tổ chức bảng tính và cập nhật dữ liệu cho BI

Một workbook thực hành có thể gồm:

~~~text
01_RawSales
  tblSales: dữ liệu nguồn và kiểu dữ liệu đúng

02_Checks
  Kiểm tra SaleID, trạng thái, số dòng, tiền và kỳ

03_Report
  B2: PeriodStart
  C2: PeriodEnd
  B3: StorePick
  B4: TopN
  E6: danh sách nhóm động
  F6: tiền theo E6#
  KPI: tổng PAID, tỷ trọng, trung bình giao dịch
  Top N: LET + FILTER + SORTBY + TAKE

04_Metadata (nếu cần)
  tên nguồn, mốc bao phủ, thời điểm refresh thành công
  phiên bản logic KPI và người phụ trách
~~~

**Luồng phụ thuộc:** Raw/nguồn → Checks/tính toán → Report. Dùng Data Validation cho ô B2/C2/B3/B4 để người dùng không chọn giá trị không hợp lệ. Không sửa tblSales để khiến biểu đồ “đẹp” hơn.

### 13.1. Sau khi thêm dòng mới

Giả sử thêm một giao dịch PAID hợp lệ **S13**, ngày 10/11/2026, **CN03**, nhóm Gia dụng, **50.000 VND**.

Khi nguồn/Table và các phép kiểm tra đã cập nhật đúng:

| KPI | Trước thêm S13 | Sau thêm S13 |
|---|---:|---:|
| Dòng nguồn | 12 | **13** |
| Giao dịch PAID | 11 | **12** |
| Tổng PAID | 1.340.000 | **1.390.000 VND** |
| CN03 PAID | 310.000 | **360.000 VND** |
| Gia dụng PAID | 420.000 | **470.000 VND** |
| CN01 PAID | 650.000 | **650.000 VND** |

Danh sách UNIQUE nhóm vẫn gồm **3 nhóm**, vì S13 thuộc nhóm đã có. Một thay đổi dữ liệu không nhất thiết làm thay đổi **số hàng spill**; cần kiểm tra cả **nội dung số**, không chỉ xem mảng dài ra hay ngắn lại.

Nếu S13 có ngày ngoài phạm vi B2:C2, KPI trên Report đang lọc kỳ cũ **không được tăng**. Điều này không có nghĩa LET lỗi; đây là sự khác biệt giữa **nguồn mới** và **kỳ hiển thị**.

### 13.2. Thời điểm mở file không phải lúc nguồn cập nhật

LET có thể tính lại ngay khi ô tham số đổi, nhưng điều đó **không có nghĩa nguồn POS được làm mới**. Metadata nên tách:

- **BusinessDate**: ngày nghiệp vụ của giao dịch.
- **Source covered through**: nguồn đã xác nhận đủ dữ liệu đến đâu.
- **Query refresh completed**: lần nạp dữ liệu vào workbook hoàn tất khi nào.
- **Report published**: phiên bản báo cáo được công bố lúc nào.

Không dùng **=NOW()** và nhãn “Dữ liệu vừa cập nhật” nếu người dùng chỉ mở workbook hoặc thay StorePick. Với báo cáo chính thức, cần đánh dấu **Đã chốt/Sơ bộ/Thiếu dữ liệu** dựa trên kiểm tra nguồn, không chỉ dựa trên việc công thức có trả số.

### 13.3. Công cụ BI khác

Trong **Power BI, Tableau hoặc Looker**, người tạo báo cáo cũng cần **không lặp định nghĩa KPI**, giữ một lớp ngữ nghĩa chuẩn và quản lý bộ lọc/mẫu số. Tuy nhiên **cú pháp LET của Excel không tự chạy trong các công cụ đó**; khi chuyển, hãy chuyển **định nghĩa nghiệp vụ và phép đối soát** sang measure/semantic layer phù hợp.

Nếu một nhóm đang lưu toàn bộ phép tính công ty trong công thức LET lặp ở nhiều workbook, đã đến lúc cân nhắc **Power Query, Data Model hoặc kho dữ liệu** cho logic dùng chung.

## 14. Checklist kiểm tra công thức LET trước khi công bố

| Mục | Câu hỏi kiểm tra | Kỳ vọng trong bộ mẫu |
|---|---|---|
| Định nghĩa KPI | Doanh thu lấy trạng thái nào? | Chỉ **PAID** |
| Grain | Một dòng thể hiện đối tượng gì? | Một giao dịch, SaleID duy nhất |
| Kỳ | Ngày bắt đầu/kết thúc và múi giờ? | 05–10/11/2026, Asia/Ho_Chi_Minh |
| Trường tiền | AmountVND là Number hay Text? | Number theo VND |
| Mask | Có cùng độ dài và khớp dữ liệu nguồn? | 12 điều kiện cho 12 dòng |
| LET | Mỗi tên được định nghĩa trước khi dùng? | Không tên trùng/không hợp lệ |
| FILTER | Không có dòng được xử lý rõ không? | Trạng thái riêng hoặc 0 cho SUM đã kiểm chứng |
| Spill | Vùng kết quả có trống và ở ngoài Table? | Có |
| Chỉ số không cộng được | Tỷ lệ/AVG có mẫu số đúng? | Trung bình CN01 650.000/5 |
| Đối soát tổng | Phân nhóm cộng ra cùng grand total? | 1.340.000 VND |
| Dòng bị loại | CANCELLED có được loại đúng? | S07 70.000 không tính |
| Tính tương thích | Máy người nhận có hỗ trợ hàm? | Kiểm tra LET, FILTER, TAKE/MAP nếu dùng |
| Metadata | Nguồn và lần refresh có đúng bản? | Có log, không dùng giờ mở file |
| Xuất báo cáo | Đơn vị/kỳ/trạng thái còn khi copy hoặc in? | Có |

### Những lỗi dễ phát sinh khi đặt tên phép tính

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng tên LET như địa chỉ ô hoặc tên không hợp lệ | #NAME? hoặc lỗi cú pháp | Đặt tên mô tả phù hợp quy tắc Excel |
| Dùng cùng biểu thức FILTER ở nhiều chỗ mà sửa thiếu một chỗ | Tử số và mẫu số lệch điều kiện | Đặt mask/filteredValues trong LET |
| Dùng FILTER không có if_empty và không kiểm tra số khớp | #CALC! nếu không có dòng | Kiểm tra hits trước hoặc đặt kết quả vắng phù hợp |
| Dùng ROWS với mảng FILTER trả một ô trống | Đếm nhầm 1 dòng khi thực tế không có | Kiểm tra hits/COUNT riêng |
| Trả 0 thay mọi lỗi bằng IFERROR | Che lỗi nguồn và lỗi schema | Phân loại lỗi, log và xử lý theo KPI |
| Đặt mảng tràn trong Excel Table | #SPILL! | Đặt ô neo ở vùng thường |
| Cột rác chắn vùng spill | #SPILL! | Chuyển vị trí đầu ra hoặc dọn vùng đã xác minh |
| SORTBY theo sai số thứ tự cột | Top N sai metric | Xác nhận cột AmountVND trong records |
| Quên Status khi dùng SUMIFS | Cộng cả giao dịch CANCELLED | Có cùng điều kiện PAID ở mọi KPI |
| Đọc 130.000 VND/giao dịch thành AOV theo đơn khi grain khác | Sai ý nghĩa chỉ số | Chốt grain và tên KPI chính xác |
| Dùng 12 công thức LET nặng cho 12 cửa hàng khi một Pivot giải quyết được | Workbook refresh chậm | Tối ưu mô hình và đo thực tế |
| Cho rằng recalculation là refresh nguồn | Người dùng tin dữ liệu mới hơn thực tế | Mốc coverage/refresh từ log nguồn |

## 15. Bài tập thực hành

### Bài 1 — Rút gọn công thức lặp

Cần tính **giá trị trung bình giao dịch PAID của CN02**. Một công thức cũ có hai FILTER giống hệt nhau trong SUM và ROWS.

1. Viết phiên bản LET chỉ gọi FILTER **một lần**.
2. Chỉ rõ tên **mask** và **filteredAmounts** trả về loại dữ liệu gì.
3. Tính kết quả theo bộ mẫu.
4. Điều gì xảy ra nếu chuyển CN02 thành CN04, và nên xử lý thế nào?

### Bài 2 — Tổng với tham số động

Trên Report: B2 = 05/11/2026, C2 = 10/11/2026, B3 = CN01 hoặc “Tất cả”.

1. Viết LET dùng các tên startDay, endDayExcl, storePick, isPaid, inPeriod, inStore, mask.
2. Tính tổng nếu B3 = CN01.
3. Tính tổng nếu B3 = Tất cả.
4. Giải thích vì sao S07 bị loại và vì sao không thể coi kỳ chưa đủ dữ liệu là tổng 0 chính thức.

### Bài 3 — UNIQUE và phạm vi tràn

1. Viết LET tạo danh sách nhóm hàng duy nhất của các giao dịch PAID, có sắp xếp.
2. Nếu công thức ở E6, giải thích E6#.
3. Viết SUMIFS ở F6 tính tổng theo từng nhóm trong E6#, chỉ lấy PAID.
4. Đối soát tổng ba nhóm với tổng chuỗi.
5. Nếu xóa hết các giao dịch PAID, nên xử lý FILTER không có dữ liệu thế nào?

### Bài 4 — Xếp hạng Top 3

1. Viết LET trả ba dòng giao dịch PAID lớn nhất của CN01, dùng FILTER, SORTBY, CHOOSECOLS, TAKE.
2. Nêu ba SaleID và số tiền đúng.
3. Giải thích cách xử lý khi hai dòng bằng tiền và khi không có dòng nào khớp.
4. Vì sao kết quả không được đặt nhãn “Top 3 khách hàng”?

### Bài 5 — Tỷ trọng có mẫu số đúng

1. Dùng LET đặt tên allRevenue và cn01Revenue.
2. Tính tỷ trọng CN01 trong toàn chuỗi.
3. Nếu toàn chuỗi không có doanh thu PAID, nên trả 0% hay trạng thái không xác định?
4. Điều gì thay đổi nếu người dùng muốn tỷ trọng trên **các cửa hàng đang chọn** thay vì toàn chuỗi?

### Bài 6 — Lỗi mảng động và phiên bản

Một công thức LET + FILTER + SORTBY + TAKE đặt trong một Excel Table, dưới nó có các ô chứa dữ liệu. Máy người tạo hỗ trợ TAKE, nhưng máy người nhận dùng bản Excel không có TAKE.

1. Những nhóm lỗi nào có thể xuất hiện?
2. Thiết kế lại vị trí công thức và cách phân phối để người nhận dùng được.
3. Vì sao không nên sửa bằng IFERROR(...,0)?
4. Đề xuất hai phép kiểm tra trước khi công bố.

### Bài 7 — Dòng mới và dữ liệu cập nhật

Thêm S13 PAID tại CN03, nhóm Gia dụng, **50.000 VND**, ngày 10/11/2026.

1. Tính tổng PAID mới.
2. Tính tổng CN03 và Gia dụng mới.
3. Danh sách UNIQUE có thêm nhóm mới không?
4. Vì sao KPI CN01 không đổi?
5. Có thể dựa vào thời gian mở file để khẳng định nguồn đã cập nhật hoàn chỉnh không?

### Gợi ý tự đối chiếu

- **Bài 1:** Đặt mask = (Status="PAID")*(StoreID="CN02"), filteredAmounts = FILTER(AmountVND,mask), rồi SUM(filteredAmounts)/ROWS(filteredAmounts). CN02 có **90.000, 160.000, 130.000 VND**, tổng **380.000**, 3 giao dịch, trung bình ≈ **126.666,67 VND/giao dịch**. Với CN04 cần kiểm tra hits=0 để hiển thị “Không có giao dịch” hoặc trạng thái thích hợp, tránh phép chia mảng rỗng.
- **Bài 2:** Công thức mẫu ở mục 5.1. CN01 = **650.000 VND**, Tất cả = **1.340.000 VND**. S07 CANCELLED **70.000 VND** bị loại theo isPaid; dữ liệu thiếu không được gộp với 0 hợp lệ.
- **Bài 3:** Dùng **LET(paidCategories,FILTER(...),SORT(UNIQUE(paidCategories)))**. E6# là vùng tràn từ E6. SUMIFS dùng E6# làm điều kiện nhóm, Status="PAID". Gia dụng **420.000**, Phụ kiện **350.000**, Thời trang **570.000**; tổng **1.340.000 VND**. Với không có dòng, cần kiểm tra count hoặc if_empty/IF phù hợp, không tạo một danh mục giả từ chuỗi trống.
- **Bài 4:** Top 3 CN01: **S02 = 200.000**, **S09 = 150.000**, **S01 = 120.000 VND**. Dùng thứ tự phụ theo SaleID khi hòa, kiểm tra hits trước FILTER; đối tượng xếp hạng là **giao dịch**.
- **Bài 5:** allRevenue = **1.340.000**, cn01Revenue = **650.000**, tỷ trọng ≈ **48,51%**. Nếu mẫu số 0, trả trạng thái không xác định (có thể NA()) thay vì mặc định 0%. Nếu phạm vi cửa hàng được chọn thay đổi, mẫu số cần được định nghĩa và nhãn phải nói rõ.
- **Bài 6:** Công thức mảng tràn trong Table và vùng chắn có thể gây **#SPILL!**; TAKE chưa được hỗ trợ có thể gây **#NAME?**. Đưa ô neo ra vùng ngoài Table, dọn vùng đã kiểm tra hoặc dùng Pivot/Power Query/phiên bản hàm tương thích. Không che lỗi bằng 0. Đối soát số dòng, tổng PAID và kiểm tra trên phiên bản Excel của người nhận.
- **Bài 7:** Tổng PAID mới **1.390.000 VND**; CN03 **360.000 VND**; Gia dụng **470.000 VND**; UNIQUE vẫn **3 nhóm**; CN01 **650.000 VND** không đổi. Giờ mở file không phải mốc nguồn bao phủ hoặc hoàn tất refresh.

**Ghi nhớ:** **LET** giúp công thức Excel BI dễ đọc và ít lặp bằng cách đặt tên **điều kiện lọc, mảng kết quả, tử số, mẫu số và các phép tổng hợp trung gian**. Kết hợp đúng với **FILTER, UNIQUE, SORT, SORTBY, TAKE** và tham chiếu **vùng tràn** sẽ tạo báo cáo linh hoạt; nhưng điều kiện tiên quyết vẫn là **grain đúng, dữ liệu đủ, mẫu số đúng, xử lý mảng rỗng có chủ đích và đối soát grand total**. Dùng LET cho logic cần tái sử dụng trong một công thức, rồi chọn PivotTable, Power Query hoặc lớp BI quản trị tập trung khi phép tính cần dùng lại trên nhiều báo cáo.



