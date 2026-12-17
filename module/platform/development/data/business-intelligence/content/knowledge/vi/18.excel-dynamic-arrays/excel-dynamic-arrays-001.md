# Dự đoán kích thước vùng tràn và tham chiếu kết quả bằng toán tử #

## 1. Vì sao cần hiểu vùng tràn khi làm báo cáo BI?

Trong Excel hiện đại, một công thức có thể trả về **nhiều ô cùng lúc**. Ví dụ, công thức lọc đơn hàng của khu vực Bắc trả năm dòng hôm nay, nhưng khi có thêm một đơn hợp lệ vào ngày mai, kết quả sẽ tự tăng thành sáu dòng. Excel gọi những ô được kết quả chiếm là **vùng tràn (*spill range*)**. Người viết báo cáo phải biết vùng này có thể lớn đến đâu, ô nào sẽ bị chiếm và công thức khác cần bám theo kết quả như thế nào.

Trong module **BUSINESS_INTELLIGENCE**, mục đích không chỉ là học cú pháp Excel. Kết quả mảng động có thể làm nguồn cho bảng tính, danh sách chọn, biểu đồ và các bước đối soát trước khi đưa dữ liệu sang Power BI, Tableau hoặc Looker. Nếu chỉ tham chiếu một vùng cố định như `J7:L11`, bảng báo cáo có thể **bỏ sót đơn mới**; nếu vô tình đặt dữ liệu vào vùng tràn, công thức có thể trả lỗi `#SPILL!`; nếu đếm một dòng thông báo “Không có dữ liệu” như một giao dịch, KPI bị sai.

Bài này thuộc chương **Mảng động trong Excel** và tập trung vào hai kỹ năng:

1. **Dự đoán kích thước vùng tràn** từ số dòng thỏa điều kiện và số cột của công thức.
2. **Dùng toán tử `#`** để tham chiếu toàn bộ kết quả đang tràn, ngay cả khi số dòng/cột thay đổi.

Sau bài học, người học có thể thiết kế vị trí đặt công thức an toàn, áp dụng `FILTER`, `UNIQUE`, `SORT`, `SORTBY`, `SEQUENCE`, `ROWS`, `COLUMNS`, `CHOOSECOLS`; xử lý trạng thái không có dữ liệu; kiểm tra các lỗi tràn và đối soát một dashboard Excel đang cập nhật.

## 2. Hiểu ô neo, kích thước và toán tử #

Giả sử nhập vào **J7**:

~~~excel
=SEQUENCE(4,3,1,1)
~~~

Excel tạo một ma trận **4 dòng × 3 cột**:

| | J | K | L |
|---|---:|---:|---:|
| **7** | 1 | 2 | 3 |
| **8** | 4 | 5 | 6 |
| **9** | 7 | 8 | 9 |
| **10** | 10 | 11 | 12 |

**J7** là **ô neo (*anchor cell*)** chứa công thức. Các ô J8:L10 là các ô kết quả tràn; chúng không có công thức độc lập để người dùng sửa từng ô. Nếu muốn đổi kích thước, sửa công thức trong **ô neo**.

**Kích thước vùng tràn = số dòng kết quả × số cột kết quả.** Với ví dụ này, vùng thực tế là **J7:L10**, bao gồm 12 ô.

### 2.1. Toán tử `#` là gì?

Trong Excel hỗ trợ mảng động, đặt `#` sau địa chỉ **ô neo** để tham chiếu **toàn bộ vùng kết quả hiện tại**:

~~~excel
=ROWS(J7#)
=COLUMNS(J7#)
=SUM(J7#)
~~~

Với ví dụ `SEQUENCE(4,3)`, ba công thức trên lần lượt cho **4**, **3** và **78**. Nếu thay công thức ở J7 thành `=SEQUENCE(5,3)`, toán tử `J7#` tự tham chiếu **J7:L11**; `ROWS(J7#)` đổi thành **5** mà không cần sửa địa chỉ tham chiếu. **Ví dụ SEQUENCE chỉ để quan sát cơ chế tràn**; khi bắt đầu thực hành đơn hàng ở mục 4, hãy **thay công thức tại ô neo J7** bằng công thức FILTER của bài, không giữ hai công thức cùng lúc.

Toán tử `#` trong `J7#` **khác** phần `[#Headers]`, `[#Data]` trong **structured reference** của Excel Table. `J7#` là tham chiếu đến **vùng tràn của một công thức tại J7**, không phải ký hiệu “tất cả ô từ J7 trở xuống” và cũng không phải tham chiếu đến một ô bất kỳ trong vùng tràn.

### 2.2. Phân biệt tham chiếu cố định và tham chiếu vùng tràn

| Tham chiếu | Ý nghĩa | Khi kết quả mở rộng |
|---|---|---|
| `J7` | Chỉ ô đầu tiên của kết quả | Vẫn chỉ một ô. |
| `J7:L10` | Địa chỉ hình chữ nhật cố định | Không tự đổi theo số dòng thực tế. |
| **`J7#`** | Vùng tràn **hiện tại** có neo J7 | Tự mở rộng/thu hẹp theo công thức. |
| `$J$7#` | Vùng tràn neo J7, cố định địa chỉ ô neo khi sao chép công thức | Vùng tràn vẫn thay đổi kích thước. |

Ví dụ, `=SUM(J7#)` có thể tính tổng tất cả phần tử số của vùng tràn; nhưng khi vùng chứa cả **mã đơn, khu vực và doanh thu**, không nên dựa vào `SUM(J7#)` một cách mơ hồ. Hãy **chọn đúng cột số** như phần thực hành tiếp theo.

## 3. Dữ liệu mẫu: 12 đơn hàng với trạng thái khác nhau

Tạo một worksheet tên **BaoCao**. Tại **A1:F13** có sáu cột với tên chính xác **Date, OrderID, Region, Channel, RevenueVND, Status**. Chọn vùng và dùng **Insert → Table**, đánh dấu hàng tiêu đề, đặt tên Table là **`tblOrders`**. Mỗi dòng biểu thị **một đơn ở một trạng thái hiện hành**, không có OrderID trùng; ngày kinh doanh theo múi giờ **Asia/Ho_Chi_Minh**. Doanh thu có đơn vị **VND**, không có khoản điều chỉnh khác trong bài minh họa.

| Hàng | Date | OrderID | Region | Channel | RevenueVND | Status |
|---|---|---|---|---|---:|---|
| 2 | 2026-06-01 | O101 | BAC | WEB | 1.200.000 | PAID |
| 3 | 2026-06-01 | O102 | BAC | QUAY | 800.000 | PAID |
| 4 | 2026-06-01 | O103 | NAM | WEB | 1.000.000 | PAID |
| 5 | 2026-06-01 | O104 | NAM | QUAY | 600.000 | PAID |
| 6 | 2026-06-02 | O105 | BAC | WEB | 900.000 | PAID |
| 7 | 2026-06-02 | O106 | BAC | QUAY | 700.000 | PAID |
| 8 | 2026-06-02 | O107 | NAM | WEB | 1.400.000 | PAID |
| 9 | 2026-06-02 | O108 | NAM | QUAY | 400.000 | PAID |
| 10 | 2026-06-03 | O109 | BAC | WEB | 500.000 | CANCELED |
| 11 | 2026-06-03 | O110 | TRUNG | WEB | 1.100.000 | PAID |
| 12 | 2026-06-04 | O111 | BAC | WEB | 600.000 | PAID |
| 13 | 2026-06-04 | O112 | TRUNG | QUAY | 300.000 | PENDING |

Hãy nhập `Date` dưới dạng **ngày thật của Excel**, `RevenueVND` là **số**, và `OrderID`/`Region`/`Channel`/`Status` là **text**. Cách hiển thị dấu chấm phân cách hàng nghìn ở bảng trên **không phải một phần giá trị số phải gõ vào công thức**.

### 3.1. Đối soát dữ liệu nguồn trước khi dùng mảng động

| Phạm vi | Số đơn | Doanh thu (VND) |
|---|---:|---:|
| **PAID — BAC** | **5** | **4.200.000** |
| PAID — NAM | 4 | 3.400.000 |
| PAID — TRUNG | 1 | 1.100.000 |
| **Tổng PAID** | **10** | **8.700.000** |
| CANCELED | 1 | 500.000 |
| PENDING | 1 | 300.000 |
| **Tổng mọi trạng thái** | **12** | **9.500.000** |

Trong bài, báo cáo doanh thu **chỉ tính PAID**; doanh thu ghi trên dòng CANCELED/PENDING chỉ dùng để thử bộ lọc, **không được cộng vào KPI doanh thu đã thanh toán**. Số đơn là `COUNT` theo khóa đơn vì dữ liệu đã có **một dòng trên mỗi OrderID**; dữ liệu thực có nhiều dòng sản phẩm/đơn sẽ cần `COUNT(DISTINCT)` hoặc mô hình fact phù hợp.

## 4. Dự đoán vùng tràn từ COUNTIFS và số cột đầu ra

Trên cùng worksheet **BaoCao**, thiết lập:

| Ô | Nội dung |
|---|---|
| **H2** | `BAC` — vùng người dùng chọn. |
| **H3** | `PAID` — trạng thái người dùng chọn. |
| **H5** | Số bản ghi dự kiến thỏa cả hai điều kiện. |
| **J7** | Ô neo của bảng lọc động. |
| **N7** | Ô neo danh sách khu vực duy nhất đã có đơn PAID. |
| **P7** | Ô neo bảng kết quả đã sắp xếp. |

Trong **H5**, nhập:

~~~excel
=COUNTIFS(tblOrders[Region],$H$2,tblOrders[Status],$H$3)
~~~

Kết quả là **5** vì năm đơn O101, O102, O105, O106, O111 thuộc **BAC + PAID**. Bây giờ tại **J7** nhập:

~~~excel
=FILTER(
  CHOOSECOLS(tblOrders,2,3,5),
  (tblOrders[Region]=$H$2)*(tblOrders[Status]=$H$3),
  "Không có dữ liệu"
)
~~~

**Giải thích kích thước trước khi nhấn Enter:**

- `CHOOSECOLS(tblOrders,2,3,5)` chọn **3 cột** của bảng nguồn theo thứ tự: **OrderID, Region, RevenueVND**. Nguồn có 12 dòng dữ liệu và 6 cột; mảng đưa vào `FILTER` có kích thước 12 × 3.
- `(tblOrders[Region]=$H$2)` trả một mảng 12 điều kiện đúng/sai. Tương tự với trạng thái.
- Phép nhân `*` đóng vai trò **AND** theo từng dòng: chỉ giữ những dòng đồng thời thỏa **BAC** và **PAID**.
- `FILTER` loại những dòng không thỏa; từ 12 dòng còn **5 dòng** nhưng **giữ nguyên 3 cột**.
- Công thức có neo **J7** nên vùng cần trống là **J7:L11**: 5 hàng từ 7 đến 11 và 3 cột J–L.

### 4.1. Kết quả thực tế ở J7:L11

| Hàng | J — OrderID | K — Region | L — RevenueVND |
|---|---|---|---:|
| 7 | O101 | BAC | 1.200.000 |
| 8 | O102 | BAC | 800.000 |
| 9 | O105 | BAC | 900.000 |
| 10 | O106 | BAC | 700.000 |
| 11 | O111 | BAC | 600.000 |

Tổng tiền = 1.200.000 + 800.000 + 900.000 + 700.000 + 600.000 = **4.200.000 VND**. Đây là **dữ liệu chi tiết**, không phải bảng có header; nếu muốn hiển thị header, hãy đặt nhãn riêng phía trên hoặc dùng cấu trúc hiển thị có chủ đích, tránh đưa hàng header vào phép tính tổng.

### 4.2. Nguyên tắc dự đoán tổng quát

Với công thức lọc một bảng có `n` dòng nguồn và `c` cột được chọn:

~~~text
Số dòng thỏa điều kiện = k, với 0 ≤ k ≤ n.
Nếu k > 0:
    Vùng tràn FILTER = k dòng × c cột.
Nếu dùng if_empty = "Không có dữ liệu" và k = 0:
    Kết quả là một ô thông báo (1 dòng × 1 cột),
    KHÔNG phải một bảng 0 dòng × c cột.

Địa chỉ cuối (k > 0):
    dòng cuối = dòng neo + k - 1;
    cột cuối = cột neo + c - 1.
~~~

Ví dụ `k = 5`, `c = 3`, ô neo `J7` ⇒ **J7:L11**. Nếu chuyển H2 thành `NAM` và giữ H3 `PAID`, `k = 4` ⇒ **J7:L10**. Nếu chuyển H2 thành `TRUNG`, `k = 1` ⇒ **J7:L7**. Nếu chọn `BAC + PENDING` thì `k = 0`, chỉ thấy ô **J7** chứa thông báo “Không có dữ liệu”.

**Điểm quan trọng:** nếu công thức `FILTER` không có đối số `if_empty` mà không tìm được dòng, Excel thường trả **`#CALC!`** do không hỗ trợ hiển thị mảng rỗng dạng không có phần tử trong trường hợp này. Việc cung cấp thông báo giúp trang dễ hiểu hơn, nhưng nó làm **kích thước trả về là 1 × 1** và có thể ảnh hưởng công thức dùng `ROWS` phía sau.

## 5. Dùng toán tử # để tham chiếu kết quả đang thay đổi

Sau khi công thức `FILTER` ở J7 trả đủ năm dòng, những công thức dưới đây tham chiếu trực tiếp **vùng tràn hiện tại**:

| Công thức | Kết quả khi BAC + PAID | Ý nghĩa |
|---|---:|---|
| `=ROWS(J7#)` | **5** | Số hàng thực của mảng đang tràn. |
| `=COLUMNS(J7#)` | **3** | Số cột thực của kết quả. |
| `=INDEX(J7#,1,1)` | **O101** | Ô ở dòng 1, cột 1 trong mảng. |
| `=SUM(CHOOSECOLS(J7#,3))` | **4.200.000** | Tổng cột doanh thu là cột 3 trong vùng tràn. |
| `=J7#` | Mảng **5 × 3** ở nơi đặt công thức mới | Sao chép động toàn bộ vùng tràn, nếu nơi nhận đủ trống. |

`=J7#` **không phải phép gán một giá trị vào một ô**: công thức nhận cũng có thể tràn ra nhiều ô. Nếu đặt ở một nơi khác, phải dự phòng thêm một vùng trống; khi vùng nguồn tăng, vùng nhận cũng có thể tăng theo.

### 5.1. Đếm đúng số đơn khi không có kết quả

Giả sử đổi H2 = `BAC`, H3 = `PENDING`. Không có đơn nào thỏa điều kiện. Công thức J7 trả **một ô thông báo**. Khi đó `=ROWS(J7#)` cho **1**, nhưng **số đơn hợp lệ bằng 0**. Đây là một lỗi diễn giải rất thường gặp.

**Cách an toàn trong ví dụ:** lấy **H5** — số dòng đúng theo điều kiện nghiệp vụ — làm chỉ số đếm. Nếu thực sự cần đọc số dòng từ vùng tràn, bảo vệ nhánh không có dữ liệu:

~~~excel
=IF($H$5=0,0,ROWS(J7#))
~~~

Tương tự, chỉ tổng hợp cột doanh thu khi dữ liệu có ít nhất một dòng:

~~~excel
=IF($H$5=0,0,SUM(CHOOSECOLS(J7#,3)))
~~~

Để **đối soát độc lập** với vùng tràn, dùng `SUMIFS` trên bảng nguồn:

~~~excel
=SUMIFS(
  tblOrders[RevenueVND],
  tblOrders[Region],$H$2,
  tblOrders[Status],$H$3
)
~~~

Khi BAC + PAID, cả tổng tính từ `J7#` và tổng `SUMIFS` đều phải ra **4.200.000 VND**; số dòng `H5` bằng **5**. Khi không có kết quả, `SUMIFS` là 0 và công thức được bảo vệ bên trên cũng là 0; màn hình nên phân biệt rõ “0 đơn xác nhận” với lỗi kết nối hoặc nguồn dữ liệu chưa đầy đủ.

### 5.2. Dùng dấu $ đúng chỗ

`J7#` vẫn theo quy tắc tham chiếu tương đối nếu sao chép công thức. Khi muốn neo cứng địa chỉ công thức nguồn, viết **`$J$7#`**. Dấu `$` khóa tọa độ ô neo khi copy, **không** khóa kích thước vùng tràn. Tránh dùng `J8#` chỉ vì J8 đang có dữ liệu: J8 là một ô con trong mảng J7, còn tham chiếu vùng tràn cần bắt đầu từ **J7**.

## 6. Dùng UNIQUE và SORT để tạo danh sách chọn tự mở rộng

Ngoài bảng đơn hàng, dashboard thường cần **danh sách khu vực có dữ liệu**, tránh gõ BAC/NAM/TRUNG thủ công rồi quên bổ sung khu vực mới.

Tại **N7**, nhập:

~~~excel
=IF(
  COUNTIF(tblOrders[Status],"PAID")=0,
  "Không có khu vực",
  SORT(
    UNIQUE(
      FILTER(tblOrders[Region],tblOrders[Status]="PAID")
    )
  )
)
~~~

Với nguồn mẫu, các đơn PAID thuộc đúng **3 khu vực**. Công thức tràn **N7:N9**:

| Ô | Giá trị |
|---|---|
| N7 | BAC |
| N8 | NAM |
| N9 | TRUNG |

Nếu có thêm một khu vực `TAY` với đơn PAID hợp lệ, kết quả dự kiến thành **N7:N10**. Nếu không có đơn PAID nào, công thức chỉ trả **một ô thông báo ở N7**, không phải danh sách khu vực thực; **`ROWS(N7#)` = 1** khi đó không được coi là “một khu vực”.

Để ước lượng **số khu vực trước khi dựa vào mảng hiển thị**:

~~~excel
=IF(
  COUNTIF(tblOrders[Status],"PAID")=0,
  0,
  ROWS(
    UNIQUE(
      FILTER(tblOrders[Region],tblOrders[Status]="PAID")
    )
  )
)
~~~

Trong bài mẫu kết quả bằng **3**. Công thức này giả định `Region` đã được chuẩn hóa, không có khóa vùng rỗng và trạng thái PAID đáng tin cậy. Nếu có nhiều cách viết tên vùng hoặc dòng thiếu vùng, bước chuẩn hóa và kiểm soát chất lượng cần thực hiện **trước khi UNIQUE**.

### 6.1. Dùng kết quả làm nguồn cho danh sách chọn

Ở một số cấu hình Excel hỗ trợ mảng động, **Data Validation → List** có thể tham chiếu danh sách tại cùng sheet bằng **`=$N$7#`**. Với danh sách đặt ở sheet khác hoặc môi trường không chấp nhận trực tiếp địa chỉ tràn, có thể tạo **Named Range** tham chiếu `=BaoCao!$N$7#` rồi dùng tên đó trong Data Validation. **Cần thử trên phiên bản Excel đang triển khai**, kể cả trường hợp chỉ trả thông báo “Không có khu vực”; thông báo đó không nên trở thành một lựa chọn vùng hợp lệ.

Danh sách chọn chỉ là giao diện. Nếu KPI cần RLS/quyền truy cập theo khu vực, việc ẩn một lựa chọn trong Excel **không thay thế** phân quyền tại nguồn hoặc semantic layer.

### 6.2. Chuyển chiều mà vẫn tự mở rộng

Nếu muốn danh sách ba khu vực chạy ngang, đặt ở một vị trí trống khác, chẳng hạn **N13**:

~~~excel
=TRANSPOSE(N7#)
~~~

Trong dữ liệu mẫu, kết quả là **N13:P13** (1 dòng × 3 cột). Nếu danh sách N7# tăng thành bốn khu vực, kết quả ngang sẽ cần **N13:Q13**. Đây là ví dụ cho thấy kích thước vùng tràn không chỉ có thể thay đổi **số dòng** mà còn thay đổi **số cột**, tùy hàm biến đổi.

## 7. SORTBY và bảng Top N phụ thuộc vùng tràn

Giả sử quản lý muốn thấy **đơn có doanh thu cao nhất** trong tập đang lọc. Tại **P7** nhập:

~~~excel
=IF(
  $H$5=0,
  "Không có dòng",
  SORTBY(
    J7#,
    CHOOSECOLS(J7#,3),-1,
    CHOOSECOLS(J7#,1),1
  )
)
~~~

`SORTBY` sắp xếp vùng J7# theo **RevenueVND giảm dần**; nếu hai đơn có cùng tiền, dùng **OrderID tăng dần** làm tiêu chí phụ để thứ tự ổn định. Với H2 = BAC, H3 = PAID, kết quả cần **P7:R11** (5 dòng × 3 cột):

| Thứ tự | OrderID | Region | RevenueVND |
|---:|---|---|---:|
| 1 | O101 | BAC | 1.200.000 |
| 2 | O105 | BAC | 900.000 |
| 3 | O102 | BAC | 800.000 |
| 4 | O106 | BAC | 700.000 |
| 5 | O111 | BAC | 600.000 |

Khi H2 đổi thành NAM và H3 vẫn PAID, bảng tại P7 dự kiến co thành **4 dòng × 3 cột**, không cần sửa công thức. Khi không có dữ liệu, kết quả là **một ô text ở P7**. Cũng giống `FILTER`, vùng tràn có thể đổi hình dạng vì nhánh thay thế trong `IF` khác kích thước mảng chính.

### 7.1. Giới hạn Top 3 nhưng không làm sai tổng

Nếu phiên bản Excel hỗ trợ `TAKE`, tại vùng trống khác (ví dụ **T7**) có thể lấy ba dòng đầu:

~~~excel
=IF(
  $H$5=0,
  "Không có dòng",
  TAKE(P7#,MIN(3,$H$5))
)
~~~

Với năm đơn BAC + PAID, `T7#` có **3 dòng × 3 cột** chứa O101, O105, O102. Doanh thu ba đơn này bằng **2.900.000 VND**; **không** được ghi nhãn “Tổng doanh thu BAC” cho 2.900.000 vì doanh thu tất cả năm đơn BAC + PAID là **4.200.000 VND**. Nên hiển thị “Top 3 đơn — 2.900.000 VND” cùng KPI “Tổng BAC đã thanh toán — 4.200.000 VND”.

Nếu chỉ muốn lấy số dòng tối đa `N`, `TAKE` là giới hạn **có chủ đích**; đừng “giới hạn” bằng cách cố tham chiếu `P7:R9` rồi quên rằng trang đang bỏ mất dữ liệu mới. Với báo cáo nhiều trạng thái, `H5` phải phản ánh **đúng tập đủ điều kiện** trước khi chọn Top N.

## 8. Dự đoán trước các thay đổi kích thước

Để tránh đặt nhầm nội dung vào vùng tràn, hãy lập **bảng kịch bản** trước khi bố trí các visual quanh ô neo.

| Tình huống | H2 — Region | H3 — Status | H5: dòng hợp lệ | Vùng FILTER ở J7 | Vùng SORTBY ở P7 |
|---|---|---|---:|---|---|
| Mặc định | BAC | PAID | **5** | **J7:L11** | **P7:R11** |
| Chọn Nam | NAM | PAID | **4** | J7:L10 | P7:R10 |
| Chọn Trung | TRUNG | PAID | **1** | J7:L7 | P7:R7 |
| Đơn bị hủy Bắc | BAC | CANCELED | **1** | J7:L7 | P7:R7 |
| Không có đơn | BAC | PENDING | **0** | **J7** (thông báo 1 ô) | **P7** (thông báo 1 ô) |
| Thêm đơn O113 BAC/PAID | BAC | PAID | **6** | **J7:L12** | **P7:R12** |

Ở tình huống O113, giả sử **chỉ thêm** một đơn PAID giá trị **200.000 VND** cho vùng BAC vào cuối bảng `tblOrders`. Khi đó doanh thu BAC + PAID tăng từ 4.200.000 lên **4.400.000 VND**. Bảng nguồn tự mở rộng **khi dòng thực sự được thêm vào Excel Table**; các công thức dùng structured reference cập nhật theo. Phần minh họa này là **kịch bản thay đổi sau bộ dữ liệu gốc**, không phải dòng đã có trong 12 đơn đầu.

### 8.1. Dự toán cả không gian dự phòng

Khi làm dashboard có các khối cạnh nhau, nên đặt mảng chính và mảng phụ **ở khu vực riêng** với khoảng cách phù hợp. Nếu bảng FILTER dài 5 hàng nhưng có thể thành 500 hàng trong tương lai, một ô thông báo đặt ngay bên dưới hàng 11 sẽ gây lỗi khi dữ liệu mới xuất hiện.

Giải pháp thiết kế:

- Dành **sheet kết quả hoặc vùng xuất riêng** cho mảng động lớn; trang dashboard chỉ tiêu thụ chỉ số và bảng cần thiết.
- Nếu dữ liệu có thể dài hàng nghìn dòng, dùng lọc/sắp xếp có giới hạn theo mục đích, hoặc sử dụng Excel Table/Power Query để tạo lớp dữ liệu ổn định.
- Đặt ô neo sao cho có không gian theo **cả hai chiều**. Không giả định công thức `TRANSPOSE` hay `HSTACK` chỉ mở rộng theo chiều dọc.
- Theo dõi **số bản ghi dự kiến** bằng `COUNTIFS` và kiểm tra cảnh báo khi vượt ngưỡng giao diện đã duyệt.
- Không xóa dữ liệu quan trọng chỉ để giải phóng vùng tràn; **di chuyển vị trí ô neo hoặc tái cấu trúc layout** nếu có xung đột.

## 9. Lỗi #SPILL! và cách chẩn đoán

`#SPILL!` xảy ra khi Excel không thể đặt toàn bộ kết quả của công thức vào vùng cần tràn. Đây thường là lỗi **không gian hoặc cách triển khai**, không tự chứng minh hàm `FILTER` tính sai.

| Tình huống | Ví dụ tại J7 | Cách kiểm tra/xử lý |
|---|---|---|
| **Có ô đang chứa dữ liệu** | Đã gõ ghi chú tại K9 trong vùng J7:L11 | Chọn ô neo, xem vùng dự kiến và ô cản trở; dời ghi chú hoặc công thức theo quyền sở hữu nội dung. |
| **Có ô chứa công thức trả chuỗi rỗng** | K10 chứa `=""` nhưng nhìn như trống | Ô vẫn có công thức; kiểm tra thanh công thức và bố trí lại. |
| **Ô gộp (merged cell)** | Gộp K8:L8 để tạo nhãn trang | Bỏ gộp trong vùng kết quả hoặc chuyển output sang vùng không gộp. |
| **Công thức nằm bên trong Excel Table** | Đặt `FILTER` vào một cột tính của `tblOrders` | Đặt công thức mảng động **ngoài Table**; dữ liệu nguồn có thể tiếp tục nằm trong Table. |
| **Tràn vượt ranh giới worksheet** | Mảng rộng đụng cột cuối hoặc dài quá dòng cuối | Đổi ô neo hoặc giới hạn dữ liệu theo thiết kế; kiểm tra kích thước đầu ra. |
| **Kích thước không ổn định giữa các lần tính** | Dùng biểu thức biến động liên tục để quyết định số dòng | Chọn đầu vào kích thước có thể dự đoán, tránh logic kích thước dựa trên giá trị ngẫu nhiên/volatile khi không cần. |

**Quy trình xử lý:**

1. Chọn **ô neo** có lỗi, xác minh công thức và phạm vi điều kiện.
2. Xem vùng Excel dự định tràn; kiểm tra ô bị chiếm, ô gộp, ranh giới Table/worksheet.
3. Xác định blocker có nội dung hợp lệ hay không. **Không xóa bừa dữ liệu người dùng**.
4. Dời phần bị cản trở hoặc đổi vị trí công thức sang vùng đủ trống.
5. Tính lại, xác nhận `ROWS(J7#)`, `COLUMNS(J7#)` và tổng độc lập `SUMIFS`; thử cả tình huống mở rộng thêm dòng.

**Cách tái hiện lỗi trong bài kiểm thử:** khi FILTER ở J7 đã tràn thành công, Excel thường **không cho sửa trực tiếp ô con K9**. Muốn thử tình huống có ô cản trở, thực hiện trên **bản sao thực hành**: tạm xóa công thức ở ô neo J7, đặt ghi chú/công thức tại K9, sau đó nhập lại FILTER vào J7. Lúc này vùng dự kiến J7:L11 không còn trống. Sau khi kiểm thử, di chuyển nội dung cản trở đến chỗ thích hợp rồi khôi phục công thức; không xóa dữ liệu có giá trị trong workbook thật.

Khi `J7` đang lỗi `#SPILL!`, công thức phụ thuộc `J7#` có thể trả lỗi theo, nên sửa **ô neo nguồn trước**. Đừng sửa bằng cách thay mọi tham chiếu `J7#` thành một khoảng cố định: điều này thường chỉ che vấn đề hiện tại và tạo lỗi bỏ sót khi dữ liệu tăng.

## 10. Phân biệt #SPILL!, #CALC!, #REF! và thông báo không có dữ liệu

| Kết quả | Ý nghĩa thường gặp trong bài | Hướng điều tra |
|---|---|---|
| **`#SPILL!`** | Vùng đầu ra bị chặn/không hợp lệ/không xác định ổn định | Kiểm tra vị trí neo và vùng kết quả. |
| **`#CALC!`** | Một số phép mảng, chẳng hạn `FILTER` không có kết quả và không có `if_empty`, không tạo được mảng rỗng hỗ trợ | Cân nhắc `if_empty` hoặc quy tắc riêng cho tập rỗng. |
| **`#REF!`** | Tham chiếu không còn hợp lệ; một số liên kết mảng động sang workbook khác có thể cần workbook nguồn đang mở | Kiểm tra địa chỉ/ô neo, nguồn tham chiếu và trạng thái workbook liên quan. |
| **`#NAME?`** | Công cụ không nhận tên hàm, phiên bản Excel không hỗ trợ hoặc tên/named range sai | Xác minh phiên bản, cách viết hàm và phạm vi tên. |
| **`"Không có dữ liệu"`** | Nhánh `if_empty` trả text theo thiết kế | Không được đếm text là một giao dịch. |
| **0 giao dịch đã xác minh** | `COUNTIFS` bằng 0 trên nguồn đủ dữ liệu | KPI có thể bằng 0; phân biệt với tình huống nguồn chưa nạp đủ. |

Trong môi trường Microsoft 365, các hàm mảng động như `FILTER`, `UNIQUE`, `SORT`, `SEQUENCE` phổ biến; một số hàm như `CHOOSECOLS` hoặc `TAKE` phụ thuộc phiên bản/kênh cập nhật. Hãy kiểm tra **phiên bản Excel thực tế trong doanh nghiệp**; nếu không hỗ trợ, thiết kế cách thay thế bằng Power Query hoặc cấu trúc dữ liệu khác thay vì giả định công thức sẽ hoạt động ở mọi máy.

## 11. Tham chiếu kết quả trong biểu đồ, Data Validation và các sheet khác

Toán tử `#` hữu ích nhất khi **các phần của báo cáo cùng bám vào một nguồn mảng động**:

| Nơi dùng | Ví dụ | Lưu ý |
|---|---|---|
| **Tổng KPI** | `=SUM(CHOOSECOLS(J7#,3))` khi có dòng phù hợp | Có nhánh không dữ liệu; tổng đối soát với `SUMIFS`. |
| **Danh sách khu vực** | `=$N$7#` | Không biến ô thông báo không có dữ liệu thành lựa chọn. |
| **Nguồn tính bảng Top N** | `=TAKE(P7#,MIN(3,$H$5))` | Khác tổng toàn bộ; giải thích Top N. |
| **Công thức tại sheet khác** | `=ROWS(BaoCao!$J$7#)` | Chỉ đến neo của công thức; không viết vùng cố định. |
| **Named Range** | Tên `RegionsPaid` tham chiếu `=BaoCao!$N$7#` | Dùng lại ở nơi hỗ trợ tên động, kiểm thử khi kết quả co/giãn. |
| **Biểu đồ** | Dùng vùng tràn hoặc tên động làm nguồn dữ liệu khi tính năng đồ thị hỗ trợ | Không phải mọi phiên bản/loại chart đều hỗ trợ `#` giống nhau; kiểm thử khi mảng tăng/giảm. |

Đối với biểu đồ, nên tạo **bảng đầu ra chuẩn với tên cột và kiểu dữ liệu rõ ràng**, rồi kiểm thử bằng cách thêm đơn/khu vực. Nếu chart không chấp nhận tham chiếu `#` trực tiếp, có thể dùng Named Range, bảng trung gian hoặc datamart/PivotTable được cấu hình thích hợp. Không giả định chart tự cập nhật đúng chỉ vì công thức trong ô đã spill.

Một hạn chế cần lưu ý: tham chiếu mảng động **giữa hai workbook** có thể không hoạt động khi workbook nguồn bị đóng trong một số cấu hình, dẫn đến `#REF!`. Với báo cáo phải tự chạy khi nguồn đóng, cân nhắc nhập dữ liệu bằng Power Query hoặc lưu kết quả cần thiết tại workbook đích, có bước Refresh được kiểm soát.

## 12. Thiết kế dữ liệu và hiệu năng cho báo cáo thực tế

Một workbook BI có thể gồm ba lớp:

~~~mermaid
flowchart LR
    A["Bảng nguồn tblOrders\nMột dòng / đơn, có khóa & trạng thái"] --> B["Kết quả FILTER/UNIQUE/SORT\nÔ neo + vùng tràn"]
    B --> C["KPI, lựa chọn, biểu đồ\nTham chiếu bằng #"]
    A --> D["Đối soát COUNTIFS/SUMIFS"]
    D --> E["Kiểm tra KPI và độ đầy đủ"]
    C --> E
~~~

### Một số nguyên tắc thiết kế

- **Dữ liệu đầu vào trong Excel Table**, output spill **ngoài Table**: structured reference `tblOrders[Status]` tự mở rộng cùng bảng nguồn khi thêm dòng hợp lệ.
- **Dự đoán khối lượng:** `FILTER` 50.000 dòng × 10 cột đòi hỏi một vùng trống rất lớn, có thể làm dashboard chậm; chỉ xuất các cột cần thiết hoặc dùng Power Query/Power Pivot/kho dữ liệu.
- **Tránh nhiều lần tính cùng một lọc nặng:** lưu kết quả spill ở một ô neo rồi sử dụng `J7#` trong những công thức phụ, thay vì lặp cùng một `FILTER` tốn tài nguyên ở nhiều nơi. Với tập rất lớn, đánh giá hiệu năng thực tế.
- **Đảm bảo kiểu:** ngày là date, doanh thu là number, mã đơn là text; lọc trên chuỗi chuẩn hóa để tránh BAC/bac/“BAC ” bị xem thành các khóa khác nhau ngoài ý muốn.
- **Kiểm soát quyền và chia sẻ:** Excel filter/slicer không phải cơ chế cấp quyền; trước khi chia sẻ workbook hay xuất CSV/XLSX, cần áp dụng chính sách truy cập dữ liệu tại nguồn.
- **Giữ khả năng kiểm toán:** lưu thời điểm refresh, phiên bản quy tắc trạng thái và phép đối soát; nếu dữ liệu đến muộn, cùng công thức có thể cho kết quả khác sau khi bảng nguồn cập nhật.

Mảng động giúp **tự cập nhật vùng hiển thị**, nhưng không thay thế quy trình BI để xác nhận doanh thu, xử lý dữ liệu trùng, định nghĩa KPI và chốt báo cáo. Khi chuyển thành dashboard trên Power BI, Tableau hoặc Looker, nên đưa quy tắc lọc và phép đo vào mô hình dữ liệu/semantic layer dùng chung thay vì sao chép công thức Excel theo cách khác nhau ở từng công cụ.

## 13. Kịch bản kiểm thử thay đổi kích thước và không có kết quả

Một bài kiểm thử nên thay đổi **đầu vào thực sự**, không chỉ nhìn công thức ở trạng thái mặc định:

| Test | Hành động | Kích thước mong đợi | Số liệu phải khớp |
|---|---|---|---|
| **T01** | H2 = BAC, H3 = PAID | J7:L11 = **5 × 3** | 5 đơn; **4.200.000 VND** |
| **T02** | H2 = NAM, H3 = PAID | J7:L10 = **4 × 3** | 4 đơn; **3.400.000 VND** |
| **T03** | H2 = TRUNG, H3 = PAID | J7:L7 = **1 × 3** | O110; **1.100.000 VND** |
| **T04** | H2 = BAC, H3 = PENDING | J7 = **1 × 1** text thông báo | H5 = **0**; không đếm ô thông báo thành đơn |
| **T05** | Trên bản sao, tạm xóa công thức neo J7, gõ nội dung hợp lệ vào K9 rồi nhập lại công thức FILTER của T01 | Không tràn được do bị chặn; có thể `#SPILL!` | Sau khi bố trí lại, đối soát lại 5 đơn/4,2 triệu |
| **T06** | Bỏ vật cản, thêm O113 BAC/PAID 200.000 vào Excel Table | J7:L12 = **6 × 3** | 6 đơn; **4.400.000 VND** |
| **T07** | Với dữ liệu gốc, đọc N7# | N7:N9 = **3 × 1** | BAC, NAM, TRUNG |
| **T08** | Với dữ liệu gốc, TRANSPOSE N7# tại N13 | N13:P13 = **1 × 3** | Ba khu vực như T07, đổi từ dọc sang ngang |
| **T09** | Với dữ liệu gốc, bảng SORTBY tại P7, BAC + PAID | P7:R11 = **5 × 3** | O101, O105, O102, O106, O111 theo tiền giảm |
| **T10** | Với dữ liệu gốc, Top 3 từ P7# tại T7 | T7:V9 = **3 × 3** | 3 đơn; **2.900.000 VND** — không gọi là tổng BAC |

**Chú ý thứ tự:** T06 có thêm đơn O113, làm thay đổi dữ liệu nguồn. Để chạy T07–T10 đúng kết quả được liệt kê, **trở về bộ dữ liệu gốc 12 dòng** hoặc dùng một bản sao riêng phục vụ thử nghiệm. Không so kết quả của hai phiên bản dữ liệu như thể cùng một snapshot.

### Checklist nghiệm thu

1. Có thể dự đoán chính xác **dòng cuối, cột cuối** của output từ công thức và bộ lọc.
2. Khi đổi BAC → NAM → TRUNG, các tham chiếu `J7#` và `P7#` thay đổi theo mà không phải sửa tọa độ.
3. Không có ô vật cản, ô gộp hoặc công thức trả `""` trong vùng spill dự kiến.
4. Khi lọc rỗng, giao diện hiển thị thông báo nhưng chỉ số đơn vẫn là **0**, không phải 1.
5. Tổng doanh thu từ vùng tràn khớp tổng độc lập `SUMIFS` ở cùng bộ lọc và cùng snapshot.
6. Biểu đồ, Data Validation và các công thức phụ không giữ danh sách cũ sau khi mảng co/giãn.
7. Không sửa hoặc xóa các ô con của vùng spill; chỉ thay công thức ở ô neo.
8. Dữ liệu nguồn, bộ lọc, phiên bản Excel và thời điểm làm mới được ghi lại để tái lập kết quả.

## 14. Bài tập thực hành

Dùng **bảng gốc 12 đơn** tại mục 3, chưa thêm O113. Sheet `BaoCao` có dữ liệu ở A1:F13, ô chọn vùng H2, trạng thái H3, công thức `FILTER` ở J7, `UNIQUE` ở N7 và `SORTBY` ở P7 như hướng dẫn. Các mã Region/Status đều đã chuẩn hóa và bảng nguồn có đúng một dòng mỗi OrderID.

**Yêu cầu:**

1. Với H2 = `BAC`, H3 = `PAID`, tính số dòng/cột của `FILTER`, vùng spill chính xác và doanh thu của tập được lọc.
2. Viết ba công thức dùng `J7#` để đếm số dòng, lấy cột doanh thu tính tổng, và lấy mã đơn đầu tiên. Có cần điều kiện phụ khi bộ lọc không có dòng không?
3. Chuyển H2 thành `NAM` rồi `TRUNG` (giữ PAID): vùng spill, số đơn và doanh thu lần lượt là bao nhiêu?
4. Chuyển H2 thành `BAC`, H3 thành `PENDING`. `ROWS(J7#)` có giá trị bao nhiêu, còn số đơn nghiệp vụ bằng bao nhiêu? Giải thích vì sao khác nhau.
5. Danh sách khu vực có đơn PAID tại `N7#` chiếm vùng nào? Nếu dùng `TRANSPOSE(N7#)` ở N13, vùng mới là gì?
6. Khi BAC + PAID, muốn tạo Top 3 theo doanh thu có OrderID làm khóa phụ, dùng hàm nào? Tổng tiền Top 3 bằng bao nhiêu và khác tổng cả BAC bao nhiêu?
7. Nếu ô K9 có một công thức trả `""`, điều gì có thể xảy ra với `FILTER` ở J7? Hãy nêu cách xử lý mà không làm mất dữ liệu hợp lệ.
8. Thêm **một** đơn O113, ngày 05/06/2026, BAC/WEB, 200.000 VND, PAID vào cuối `tblOrders`. Hãy dự đoán vùng J7# mới và KPI doanh thu BAC + PAID; giải thích vì sao không nên sửa `J7:L11` bằng tay.
9. Nêu hai trường hợp trong đó toán tử `#` vẫn không đủ để bảo đảm dashboard BI đúng số liệu.

### Đáp án tự đối chiếu

| Câu | Đáp án |
|---|---|
| 1 | H5 = **5**; chọn **3** cột; vùng **J7:L11 (5 × 3)**; doanh thu **4.200.000 VND**. |
| 2 | `=ROWS(J7#)` → 5; `=SUM(CHOOSECOLS(J7#,3))` → 4.200.000; `=INDEX(J7#,1,1)` → O101. Khi không có dòng, phải dựa H5 hoặc bảo vệ `IF(H5=0,...)` để không đếm ô thông báo. |
| 3 | NAM + PAID: **J7:L10**, 4 đơn, **3.400.000 VND**. TRUNG + PAID: **J7:L7**, 1 đơn O110, **1.100.000 VND**. |
| 4 | `ROWS(J7#) = 1` vì một ô text “Không có dữ liệu” đang tràn/thay thế; số đơn đúng bằng **0** theo `COUNTIFS`. |
| 5 | `N7:N9` gồm BAC/NAM/TRUNG; `TRANSPOSE(N7#)` tại N13 cho **N13:P13**. |
| 6 | Dùng **`SORTBY`** để sắp doanh thu giảm và OrderID tăng, rồi **`TAKE`** nếu phiên bản hỗ trợ. Top 3: O101, O105, O102, tổng **2.900.000 VND**; ít hơn tổng BAC **1.300.000 VND**. |
| 7 | Có thể bị **`#SPILL!`** vì K9 không phải ô trống dù đang hiển thị chuỗi rỗng. Xác minh chủ sở hữu công thức và dời/vẽ lại vùng output, không xóa bừa. |
| 8 | H5 tăng lên **6**, vùng **J7:L12**, doanh thu BAC + PAID thành **4.400.000 VND**; `J7#` tự mở rộng theo Table. |
| 9 | Ví dụ: dữ liệu nguồn trùng OrderID khiến số tiền sai; các trạng thái CANCELED/PENDING bị tính vào doanh thu; nguồn đến muộn hoặc model khác định nghĩa KPI. `#` chỉ cập nhật **vùng tham chiếu**, không tự kiểm soát chất lượng nguồn. |

## 15. Ghi nhớ

Mảng động trong Excel cho phép **một công thức tự tạo bảng kết quả nhiều ô**. Muốn dự đoán vùng tràn, hãy xác định **số dòng sau lọc, số cột trả về và vị trí ô neo**, đồng thời xét riêng trường hợp không có dữ liệu. Toán tử **`J7#`** giúp các công thức và phần trình bày bám vào **toàn bộ kết quả hiện tại**, thay vì dùng một vùng cố định dễ bỏ sót dòng mới. Nhưng cần giữ không gian trống, xử lý `#SPILL!`, không đếm ô thông báo như bản ghi, đối soát bằng `COUNTIFS/SUMIFS` và duy trì cùng định nghĩa KPI. Khi dùng có kiểm soát, mảng động giúp xây báo cáo Excel linh hoạt hơn và hỗ trợ các bước phân tích BI đáng tin cậy.
