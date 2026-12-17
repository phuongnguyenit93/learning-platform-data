# Tổng hợp bằng QUERY với SELECT, WHERE, GROUP BY, PIVOT và phân biệt với SQL

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vai trò của hàm `QUERY` trong Google Sheets và cấu trúc `QUERY(data, query, [headers])`.
2. Viết câu truy vấn dùng `SELECT`, `WHERE`, `GROUP BY`, `PIVOT`, `ORDER BY`, `LABEL` và `FORMAT` để tổng hợp dữ liệu báo cáo.
3. Phân biệt lọc dòng trước tổng hợp, nhóm dữ liệu và xoay chiều phân tích; hiểu cách các cột và kiểu dữ liệu ảnh hưởng kết quả.
4. Đối soát số dòng, tổng tiền, số bản ghi và kết quả theo cửa hàng/kênh để phát hiện dữ liệu thiếu hoặc sai kiểu.
5. Phân biệt ngôn ngữ truy vấn của hàm `QUERY` với SQL dùng trong hệ quản trị cơ sở dữ liệu, chọn công cụ phù hợp cho quy mô và nhu cầu BI.

## 1. QUERY giải quyết bài toán tổng hợp nào?

Trong **BUSINESS_INTELLIGENCE**, dữ liệu bán hàng, vận hành hoặc tài chính thường được lưu ở dạng bảng chi tiết. Người làm báo cáo cần chuyển bảng này thành các góc nhìn như:

- Doanh thu đã ghi nhận theo cửa hàng.
- Số giao dịch và doanh thu theo kênh.
- Doanh thu theo nhóm sản phẩm và tháng.
- Bảng chéo cửa hàng × kênh để so sánh cơ cấu.
- Danh sách giao dịch trong một khoảng thời gian, chỉ lấy trạng thái đủ điều kiện.

Trong Google Sheets, hàm `QUERY` cho phép viết một câu truy vấn theo ngôn ngữ gần với SQL trên một vùng dữ liệu, rồi trả về **mảng kết quả** ngay tại trang tính. Thay vì tạo nhiều cột phụ hoặc lọc thủ công, người dùng có thể xác định trường cần chọn, điều kiện lọc, cách nhóm và cách trình bày bằng một công thức.

`QUERY` đặc biệt hữu ích cho **báo cáo linh hoạt trong bảng tính**. Tuy nhiên, kết quả chỉ đáng tin khi vùng dữ liệu, kiểu cột, tiêu đề, điều kiện lọc và phép tổng hợp được định nghĩa đúng. Một câu truy vấn chạy thành công không tự chứng minh KPI đúng nghiệp vụ.

## 2. Cú pháp của hàm QUERY

~~~gs
=QUERY(data, query, [headers])
~~~

| Tham số | Ý nghĩa | Ví dụ |
|---|---|---|
| `data` | Vùng dữ liệu hoặc mảng đưa vào truy vấn | `A1:G100` |
| `query` | Chuỗi câu truy vấn theo Google Visualization API Query Language | `"select C, sum(F) group by C"` |
| `headers` | Số dòng tiêu đề ở đầu vùng dữ liệu; có thể bỏ để Sheets tự suy đoán | `1` nếu hàng đầu là tiêu đề |

Ví dụ:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F) where G = 'Posted' group by C",
  1)
~~~

Trong ví dụ:

- `A1:G13` là bảng gồm tiêu đề và 12 dòng dữ liệu.
- `C` là cột cửa hàng, `F` là doanh thu, `G` là trạng thái.
- `headers = 1` cho biết hàng đầu tiên là tiêu đề.
- Truy vấn chọn cửa hàng và tổng doanh thu, chỉ lấy các dòng có trạng thái `Posted`, sau đó nhóm theo cửa hàng.

**Nên chỉ định rõ tham số headers** khi cấu trúc nguồn đã biết. Nếu vùng bắt đầu từ dòng dữ liệu, dùng `headers = 0`; nếu có hai hàng tiêu đề, truyền `2`. Khi để trống, Google Sheets phải suy đoán số hàng tiêu đề và có thể diễn giải sai nếu phần đầu dữ liệu không rõ ràng.

### 2.1. Tham chiếu cột trong câu truy vấn

Khi `data` là một vùng trang tính liên tục như `A1:G13`, câu truy vấn thường dùng chữ cột `A`, `B`, `C`... theo vị trí cột trong sheet:

~~~gs
=QUERY(A1:G13,
  "select C, F where G = 'Posted'",
  1)
~~~

Khi `data` là một mảng được ghép từ nhiều vùng, ví dụ `{A2:A, C2:C, F2:F}`, dùng `Col1`, `Col2`, `Col3` theo thứ tự các cột của mảng:

~~~gs
=QUERY({A2:A,C2:C,F2:F},
  "select Col2, sum(Col3) group by Col2",
  0)
~~~

Đừng nhầm `Col1` với cột A của worksheet trong mọi trường hợp. Với mảng ghép, `Col1` có nghĩa **cột đầu tiên của mảng đầu vào**.

## 3. Bộ dữ liệu mẫu: doanh thu bán lẻ tháng 11/2026

Giả sử một doanh nghiệp có bảng giao dịch trong Google Sheets, tên trang là `Sales`, vùng `A1:G13`. Mỗi dòng là **một giao dịch đã ghi nhận hoặc đang chờ**, mã giao dịch duy nhất. Đây là dữ liệu **giả định để học**, không phải số liệu thực tế.

| Cột | Tên trường | Kiểu dữ liệu mong muốn | Ý nghĩa |
|---|---|---|---|
| A | `TxnDate` | Date thật của Sheets | Ngày hạch toán |
| B | `TxnID` | Văn bản | Mã giao dịch duy nhất |
| C | `Store` | Văn bản | Cửa hàng A, B hoặc C |
| D | `Channel` | Văn bản | Online hoặc Store |
| E | `Category` | Văn bản | Phụ kiện hoặc Thiết bị |
| F | `NetRevenueVND` | Number | Doanh thu thuần VND, có thể âm khi hoàn trả đã ghi nhận |
| G | `Status` | Văn bản | Posted hoặc Pending |

### 3.1. Dữ liệu chi tiết

| TxnDate | TxnID | Store | Channel | Category | NetRevenueVND | Status |
|---|---|---|---|---|---:|---|
| 01/11/2026 | T001 | A | Online | Phụ kiện | 120.000 | Posted |
| 02/11/2026 | T002 | A | Store | Thiết bị | 450.000 | Posted |
| 03/11/2026 | T003 | B | Online | Phụ kiện | 200.000 | Posted |
| 04/11/2026 | T004 | B | Store | Thiết bị | 300.000 | Posted |
| 05/11/2026 | T005 | C | Online | Phụ kiện | 150.000 | Posted |
| 06/11/2026 | T006 | C | Store | Thiết bị | 500.000 | Posted |
| 07/11/2026 | T007 | A | Online | Phụ kiện | **−80.000** | Posted |
| 08/11/2026 | T008 | B | Online | Thiết bị | 250.000 | Posted |
| 09/11/2026 | T009 | A | Store | Phụ kiện | 100.000 | **Pending** |
| 10/11/2026 | T010 | C | Online | Thiết bị | 350.000 | Posted |
| 11/11/2026 | T011 | B | Store | Phụ kiện | 90.000 | Posted |
| 12/11/2026 | T012 | C | Store | Thiết bị | 400.000 | Posted |

Quy ước nghiệp vụ:

- Chỉ các dòng `Posted` được tính vào **doanh thu đã ghi nhận**.
- Khoản hoàn trả T007 đã được ghi nhận và có giá trị âm **−80.000 VND**, vì vậy phải giữ dấu âm trong tổng.
- T009 có trạng thái `Pending`, chưa được tính vào doanh thu đã ghi nhận.
- Mọi dòng đều thuộc tháng 11/2026, ngày trong cột A phải là **giá trị Date thật**, không phải chuỗi ngày nhìn giống ngày.
- Mỗi `TxnID` là duy nhất; không có dòng trùng trong bộ dữ liệu mẫu.

### 3.2. Tổng kiểm soát độc lập

Số dòng `Posted` là **11**, số dòng `Pending` là **1**, tổng số dòng nguồn là **12**.

Tổng doanh thu đã ghi nhận:

~~~text
120.000 + 450.000 + 200.000 + 300.000
+ 150.000 + 500.000 - 80.000 + 250.000
+ 350.000 + 90.000 + 400.000
= 2.730.000 VND
~~~

Theo cửa hàng:

| Store | Các khoản Posted | Tổng doanh thu |
|---|---|---:|
| A | 120.000 + 450.000 − 80.000 | **490.000 VND** |
| B | 200.000 + 300.000 + 250.000 + 90.000 | **840.000 VND** |
| C | 150.000 + 500.000 + 350.000 + 400.000 | **1.400.000 VND** |
| **Tổng** | | **2.730.000 VND** |

Tổng tất cả 12 dòng nếu tính cả Pending là **2.830.000 VND**. Hai tổng trả lời hai câu hỏi khác nhau; không được so một truy vấn đã lọc Posted với tổng nguồn chưa lọc rồi kết luận sai lệch 100.000 VND.

## 4. SELECT: chọn cột và biểu thức cần hiển thị

`SELECT` xác định cột hoặc biểu thức được trả về. Ví dụ:

~~~gs
=QUERY(A1:G13,
  "select B, C, F",
  1)
~~~

Kết quả hiển thị mã giao dịch, cửa hàng và doanh thu. Nếu muốn chọn tất cả cột, có thể dùng `select *`, nhưng báo cáo nên chọn rõ trường cần thiết để tránh đưa dữ liệu không liên quan hoặc thông tin không cần thiết ra vùng chia sẻ.

### 4.1. Chọn cột và biểu thức tổng hợp

`QUERY` hỗ trợ các hàm tổng hợp thường dùng như:

- `sum(F)`: tổng giá trị.
- `avg(F)`: trung bình giá trị.
- `count(B)`: đếm giá trị không null trong cột.
- `min(F)` / `max(F)`: giá trị nhỏ nhất/lớn nhất.

Ví dụ tổng và số giao dịch theo cửa hàng:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F), count(B)
   where G = 'Posted'
   group by C",
  1)
~~~

Kết quả:

| Store | sum NetRevenueVND | count TxnID |
|---|---:|---:|
| A | **490.000** | **3** |
| B | **840.000** | **4** |
| C | **1.400.000** | **4** |

`count(B)` đếm mã giao dịch không rỗng trong các dòng đã lọc; ở ví dụ, mã đều có dữ liệu. Nếu cột đếm có ô trống, số đếm không còn tương đương số dòng. Nên đếm **khóa bản ghi bắt buộc và không trống**, hoặc kiểm tra dữ liệu trước.

## 5. WHERE: lọc dòng trước khi tổng hợp

`WHERE` giữ lại các dòng thỏa điều kiện trước khi `GROUP BY` hoặc tổng hợp. Một số toán tử thường dùng:

| Cú pháp | Ý nghĩa | Ví dụ |
|---|---|---|
| `=`, `<>` | Bằng, khác | `G = 'Posted'` |
| `>`, `>=`, `<`, `<=` | So sánh số/ngày | `F > 0` |
| `and`, `or` | Kết hợp điều kiện | `G = 'Posted' and C = 'A'` |
| `contains` | Chứa chuỗi | `C contains 'A'` |
| `starts with` | Bắt đầu bằng | `B starts with 'T00'` |
| `ends with` | Kết thúc bằng | `B ends with '12'` |
| `matches` | Khớp biểu thức chính quy RE2 | `B matches 'T00[1-5]'` |
| `is null`, `is not null` | Kiểm tra null | `F is not null` |

Chuỗi văn bản đặt trong dấu nháy đơn. Số không cần dấu nháy. Điều kiện ngày dùng **date literal**:

~~~gs
=QUERY(A1:G13,
  "select B, C, F
   where A >= date '2026-11-01'
     and A < date '2026-12-01'
     and G = 'Posted'",
  1)
~~~

Khoảng thời gian dùng **đầu kỳ bao gồm, đầu kỳ tiếp theo không bao gồm**: `[01/11, 01/12)`. Cách này an toàn khi cột nguồn chứa Date hoặc DateTime, miễn là giá trị thời gian được chuẩn hóa đúng kiểu và cùng quy ước múi giờ.

**Nếu A là văn bản**, so sánh với `date '2026-11-01'` không tự chuyển văn bản thành ngày. Hãy chuẩn hóa kiểu ngày trước khi truy vấn. Nếu timestamp có giờ hoặc nguồn dùng UTC, cần xác định ngày hạch toán theo múi giờ nghiệp vụ trước khi lọc.

### 5.1. Lọc Posted theo cửa hàng A

~~~gs
=QUERY(A1:G13,
  "select B, F
   where G = 'Posted'
     and C = 'A'",
  1)
~~~

Kết quả gồm T001, T002 và T007; **T009 bị loại** vì Pending. Tổng A vẫn là **490.000 VND**, có khoản hoàn −80.000 VND.

### 5.2. Lọc số dương có thể làm mất nghiệp vụ

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
     and F > 0
   group by C",
  1)
~~~

Truy vấn này **cố ý loại giao dịch âm**. Nó có thể hữu ích khi câu hỏi là “tổng bán hàng dương trước hoàn trả”, nhưng sai nếu mục tiêu là doanh thu thuần đã ghi nhận. Điều kiện lọc phải xuất phát từ **định nghĩa KPI**, không phải từ mong muốn làm biểu đồ đẹp hơn.

## 6. GROUP BY: gom các dòng thành nhóm

`GROUP BY` nhóm các dòng có cùng giá trị ở một hoặc nhiều trường. Khi chọn một cột không tổng hợp cùng một hàm tổng hợp, cột phân nhóm phải nằm trong `GROUP BY`.

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C",
  1)
~~~

Đọc theo thứ tự:

1. `SELECT C, sum(F)`: trả cửa hàng và tổng tiền.
2. `WHERE G = 'Posted'`: bỏ các giao dịch chưa ghi nhận.
3. `GROUP BY C`: tạo một dòng kết quả cho mỗi cửa hàng.

### 6.1. Nhóm theo nhiều chiều

~~~gs
=QUERY(A1:G13,
  "select C, E, sum(F)
   where G = 'Posted'
   group by C, E
   order by C, E",
  1)
~~~

Kết quả:

| Store | Category | Doanh thu Posted |
|---|---|---:|
| A | Phụ kiện | **40.000** |
| A | Thiết bị | **450.000** |
| B | Phụ kiện | **290.000** |
| B | Thiết bị | **550.000** |
| C | Phụ kiện | **150.000** |
| C | Thiết bị | **1.250.000** |

Tổng theo nhóm:

| Category | Doanh thu Posted |
|---|---:|
| Phụ kiện | **480.000 VND** |
| Thiết bị | **2.250.000 VND** |
| **Tổng** | **2.730.000 VND** |

Không lấy trung bình các tổng cửa hàng để suy ra tổng công ty; cộng **tử số và mẫu số đúng cấp**. Nếu muốn tỷ lệ, cần tính từ các thành phần phù hợp, không tự tạo tỷ lệ rồi nhóm trung bình khi quy mô nhóm khác nhau.

### 6.2. ORDER BY, LIMIT và LABEL

Sắp xếp cửa hàng theo doanh thu giảm dần:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C
   order by sum(F) desc",
  1)
~~~

Giới hạn hai cửa hàng doanh thu cao nhất:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C
   order by sum(F) desc
   limit 2",
  1)
~~~

Đặt nhãn dễ đọc:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C
   order by sum(F) desc
   label C 'Cửa hàng',
         sum(F) 'Doanh thu đã ghi nhận'
   format sum(F) '#,##0'",
  1)
~~~

`LABEL` thay tiêu đề cột đầu ra; `FORMAT` định dạng cách hiển thị giá trị. **FORMAT không thay đổi bản chất hoặc đơn vị dữ liệu**: một giá trị 2.730.000 VND vẫn cần đơn vị/tiêu đề rõ, không thể chỉ dựa vào dấu phân cách hàng nghìn.

## 7. PIVOT: xoay giá trị của một chiều thành các cột

`PIVOT` tạo một cột đầu ra cho từng giá trị phân biệt của trường được pivot. Nó hữu ích khi muốn so sánh **cửa hàng theo kênh** hoặc **cửa hàng theo nhóm sản phẩm**.

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C
   pivot D",
  1)
~~~

Kết quả dự kiến (các cột kênh có thể được tạo theo giá trị xuất hiện trong dữ liệu):

| Store | Online | Store | Tổng theo hàng (đối soát) |
|---|---:|---:|---:|
| A | **40.000** | **450.000** | **490.000** |
| B | **450.000** | **390.000** | **840.000** |
| C | **500.000** | **900.000** | **1.400.000** |
| **Tổng** | **990.000** | **1.740.000** | **2.730.000** |

`QUERY` trả các cột pivot động theo giá trị có trong nguồn. Cột **Tổng theo hàng** ở bảng trên là phần tính đối soát giải thích; không giả định `PIVOT` luôn tự thêm Grand Total. Nếu kênh mới xuất hiện, kết quả có thể thêm cột; công thức, biểu đồ hoặc vùng downstream cần được thiết kế để chịu được thay đổi số cột.

### 7.1. Pivot theo nhóm sản phẩm

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C
   pivot E",
  1)
~~~

Kết quả:

| Store | Phụ kiện | Thiết bị |
|---|---:|---:|
| A | **40.000** | **450.000** |
| B | **290.000** | **550.000** |
| C | **150.000** | **1.250.000** |

**Không đưa trường pivot vào SELECT như một cột thông thường trong ví dụ này**; trường `E` được dùng trong `PIVOT` để tạo các cột riêng. Các cột đầu ra được sinh từ giá trị thực có trong dữ liệu và có thể thay đổi theo kỳ.

### 7.2. GROUP BY và PIVOT trả lời hai cách nhìn khác nhau

| Nhu cầu | Cách dùng | Hình dạng kết quả |
|---|---|---|
| Xem từng cửa hàng × từng kênh dưới dạng dòng | `GROUP BY C, D` | Một dòng cho mỗi cặp cửa hàng/kênh |
| So sánh kênh thành các cột trên cùng một dòng cửa hàng | `GROUP BY C PIVOT D` | Một dòng cho mỗi cửa hàng; mỗi kênh là cột |
| Tổng doanh thu toàn công ty | `SELECT sum(F)` cùng điều kiện lọc | Một dòng tổng hợp |

PIVOT thuận tiện cho bảng chéo, nhưng kết quả **rộng và động** có thể khó dùng làm nguồn cho công thức cố định hoặc dashboard có bộ lọc phức tạp. Chọn dạng dòng dài khi cần nối, phân tích tiếp hoặc xuất dữ liệu có cấu trúc ổn định.

## 8. Kết hợp các mệnh đề thành báo cáo hoàn chỉnh

Một truy vấn tổng hợp doanh thu Posted theo cửa hàng, sắp giảm dần và định dạng:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F), count(B)
   where G = 'Posted'
     and A >= date '2026-11-01'
     and A < date '2026-12-01'
   group by C
   order by sum(F) desc
   label C 'Cửa hàng',
         sum(F) 'Doanh thu thuần (VND)',
         count(B) 'Số giao dịch'
   format sum(F) '#,##0'",
  1)
~~~

Kết quả:

| Cửa hàng | Doanh thu thuần (VND) | Số giao dịch |
|---|---:|---:|
| C | **1.400.000** | **4** |
| B | **840.000** | **4** |
| A | **490.000** | **3** |
| **Tổng kiểm soát riêng** | **2.730.000** | **11** |

Grand Total ở bảng cuối là số kiểm tra độc lập; tùy cách viết `QUERY` và cấu hình kết quả, không mặc nhiên cho rằng mọi truy vấn GROUP BY sẽ trả dòng tổng chung.

### 8.1. Tạo báo cáo theo tháng

Vì ví dụ chỉ có tháng 11, truy vấn tháng được minh họa với ranh giới nửa mở:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where A >= date '2026-11-01'
     and A < date '2026-12-01'
     and G = 'Posted'
   group by C",
  1)
~~~

Nếu nguồn có nhiều tháng, có thể thêm một cột `MonthKey` được tạo từ **Date thật**, rồi nhóm theo tháng. Không nên nhóm chuỗi ngày như `"01/11/2026"` nếu mục tiêu là tháng; các chuỗi có định dạng khác nhau có thể thành những nhóm riêng dù cùng tháng.

### 8.2. Trường hợp nguồn là mảng chọn lọc

Khi muốn truy vấn một số cột không liền kề:

~~~gs
=QUERY({A1:A13,C1:C13,F1:F13,G1:G13},
  "select Col2, sum(Col3)
   where Col4 = 'Posted'
   group by Col2",
  1)
~~~

Ở đây mảng đầu vào có bốn cột theo thứ tự: ngày, cửa hàng, tiền, trạng thái. Vì vậy truy vấn dùng `Col2`, `Col3`, `Col4`, không dùng chữ cột C/F/G của worksheet gốc.

Lưu ý: dấu phân cách trong **mảng ghép** và dấu phân cách đối số công thức có thể khác theo locale của Google Sheets. Ví dụ dùng dấu phẩy để minh họa; nếu locale bảng tính yêu cầu dấu chấm phẩy, điều chỉnh dấu phân cách theo giao diện, nhưng không đổi dấu nháy trong chuỗi truy vấn.

## 9. Khác biệt kiểu dữ liệu: lỗi âm thầm cần chú ý

Một điểm quan trọng của `QUERY` là **mỗi cột được xác định một kiểu dữ liệu chủ đạo**. Nếu một cột có nhiều kiểu, kiểu chiếm đa số thường được dùng để diễn giải; giá trị thuộc kiểu thiểu số có thể bị coi như null trong kết quả truy vấn.

Ví dụ cột `F` dự kiến là Number:

| Hàng | RawRevenue |
|---|---|
| 2 | 120000 |
| 3 | 450000 |
| 4 | `"200.000"` (text) |
| 5 | 300000 |

Nếu đa số là số, chuỗi text ở hàng 4 có thể được xử lý như null. Khi truy vấn `sum(F)`, 200.000 có thể bị bỏ qua mà không nhất thiết trả lỗi nổi bật. Ngược lại, nếu phần lớn giá trị là text và một số là Number, các số lẻ có thể bị xem như null.

**Cách xử lý:**

1. Kiểm tra kiểu cột trước truy vấn; không chỉ nhìn cách định dạng.
2. Chuẩn hóa tiền về Number và ngày về Date trước khi dùng `QUERY`.
3. Giữ cột gốc và cột trạng thái parse nếu cần điều tra; không đổi giá trị lỗi thành 0.
4. Tạo bảng ngoại lệ cho chuỗi tiền, ngày sai, giá trị rỗng và mã chưa ánh xạ.
5. So tổng truy vấn với tổng nguồn độc lập và đếm số dòng hợp lệ/ngoại lệ.

### 9.1. Phân biệt 0, null và chuỗi rỗng

| Giá trị | Ý nghĩa | Tác động khi tổng hợp |
|---|---|---|
| `0` dạng Number | Giá trị số bằng không | Được tính trong Sum; là dữ liệu hợp lệ nếu nghiệp vụ cho phép |
| `null`/ô không có giá trị | Không có dữ liệu | Có thể bị bỏ qua trong tổng; cần phân biệt thiếu với không phát sinh |
| Chuỗi `""` | Văn bản rỗng do công thức hoặc nguồn | Không giống số 0; có thể ảnh hưởng suy luận kiểu |
| `"N/A"` | Văn bản báo trạng thái | Không phải số; cần chuyển sang bảng ngoại lệ |

Không biến mọi ô trống thành 0 để làm tổng dễ tính. Nếu doanh thu chưa được nạp, 0 sẽ nói một điều khác với **chưa biết**.

## 10. QUERY khác SQL như thế nào?

Tên và cách viết có vẻ giống nhau, nhưng `QUERY` trong Google Sheets sử dụng **Google Visualization API Query Language**, một ngôn ngữ truy vấn dạng SQL-like với tập cú pháp và khả năng riêng. Nó không phải toàn bộ SQL của PostgreSQL, BigQuery, SQL Server hay MySQL.

### 10.1. So sánh cùng một bài toán

**Google Sheets:**

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C",
  1)
~~~

**SQL minh họa:**

~~~sql
SELECT
  store,
  SUM(net_revenue_vnd) AS posted_revenue
FROM sales
WHERE status = 'Posted'
GROUP BY store
ORDER BY posted_revenue DESC;
~~~

Cả hai đều lọc Posted, nhóm theo cửa hàng và cộng doanh thu. Nhưng cấu trúc khác:

| Nội dung | Google Sheets QUERY | SQL trong cơ sở dữ liệu |
|---|---|---|
| Nguồn dữ liệu | Tham số `data` là vùng hoặc mảng trong bảng tính | Mệnh đề `FROM` chỉ bảng/view hoặc nguồn được phép truy vấn |
| Kết quả | Mảng trả về trong sheet, tự mở rộng vùng kết quả | Tập dòng kết quả từ engine cơ sở dữ liệu, dùng bởi ứng dụng hoặc công cụ BI |
| Ngôn ngữ | Tập con Google Visualization Query Language | SQL có các phương ngữ và chuẩn khác nhau |
| Pivot | Có mệnh đề `PIVOT` trong ngôn ngữ truy vấn này | Cú pháp pivot phụ thuộc hệ quản trị; có thể dùng conditional aggregation |
| Kết hợp bảng | Không có cơ chế `JOIN` tổng quát như SQL trong QUERY language | `JOIN` là thao tác cốt lõi để kết hợp bảng |
| Truy vấn con/CTE | Không có đầy đủ `WITH` và subquery như SQL hiện đại | Thường hỗ trợ subquery, CTE tùy engine |
| Hàm cửa sổ | Không cung cấp đầy đủ window functions như SQL | Nhiều engine hỗ trợ `OVER(PARTITION BY ... ORDER BY ...)` |
| Thay đổi dữ liệu | QUERY chỉ tạo kết quả công thức, không sửa nguồn | SQL có thể hỗ trợ INSERT/UPDATE/DELETE/DDL/transactions tùy quyền |
| Quy mô/quản trị | Phù hợp dữ liệu trong spreadsheet, giới hạn theo hiệu năng và giới hạn Sheets | Có thể xử lý dữ liệu lớn, quản lý truy cập, lịch chạy và pipeline ở engine phù hợp |

### 10.2. Những điều QUERY không nên bị coi là SQL đầy đủ

- Không có `FROM sales` vì nguồn đã truyền qua tham số `data`.
- Không có bộ cú pháp tổng quát để `JOIN` nhiều bảng như SQL; có thể ghép mảng/range trong Sheets nhưng đó không tương đương một join engine có kiểm soát khóa và mức hạt.
- Không có đầy đủ CTE, subquery, window functions hoặc transaction semantics như các hệ quản trị SQL thông dụng.
- `PIVOT` là cú pháp cụ thể của Google Visualization Query Language; đừng bê nguyên câu truy vấn sang BigQuery/PostgreSQL mà kỳ vọng chạy.
- Hàm `QUERY` trả kết quả ra một vùng sheet; nó không cập nhật bảng nguồn và không thay thế pipeline nạp dữ liệu.

**Khi cần kết hợp nhiều bảng lớn, quản trị quyền ở cấp dữ liệu, xử lý lịch sử hoặc tính KPI phức tạp**, nên cân nhắc kho dữ liệu và SQL hoặc công cụ BI phù hợp. Google Sheets QUERY có thể tiếp tục là lớp báo cáo nhẹ, bản thử nghiệm hoặc đầu ra cho nhóm nghiệp vụ.

### 10.4. Đặt QUERY trong bộ công cụ BUSINESS_INTELLIGENCE

- **Excel:** phù hợp phân tích bảng tính, PivotTable/PivotChart và Power Query để chuẩn hóa dữ liệu trước khi tổng hợp.
- **Google Sheets QUERY:** phù hợp lọc, nhóm và xoay dữ liệu ngay trên bảng tính cộng tác; nên giữ nguồn, kết quả và bảng ngoại lệ tách biệt.
- **Power BI:** phù hợp mô hình dữ liệu, measure dùng lại và báo cáo tương tác; có thể dùng SQL/Power Query ở bước chuẩn bị nguồn.
- **Tableau:** phù hợp phân tích trực quan và dashboard; cần giữ đúng kiểu dữ liệu, mức hạt và phép tổng hợp khi kết nối nguồn.
- **Looker:** phù hợp lớp ngữ nghĩa và báo cáo dựa trên mô hình dữ liệu được quản trị; truy vấn thường được thực thi trên nguồn dữ liệu hỗ trợ.

Các công cụ này có vai trò và khả năng khác nhau. Một bảng QUERY đúng trong Sheets vẫn cần được đối soát lại khi chuyển sang công cụ khác, vì kiểu dữ liệu, quan hệ, quy tắc lọc, múi giờ và cách tính tổng có thể thay đổi.

### 10.3. SQL PIVOT và QUERY PIVOT không phải cú pháp đồng nhất

Trong Google Sheets:

~~~gs
=QUERY(A1:G13,
  "select C, sum(F)
   where G = 'Posted'
   group by C
   pivot D",
  1)
~~~

Trong SQL chuẩn hoặc nhiều hệ quản trị, bảng chéo có thể được biểu diễn bằng **conditional aggregation**:

~~~sql
SELECT
  store,
  SUM(CASE WHEN channel = 'Online'
           THEN net_revenue_vnd ELSE 0 END) AS online_revenue,
  SUM(CASE WHEN channel = 'Store'
           THEN net_revenue_vnd ELSE 0 END) AS store_revenue
FROM sales
WHERE status = 'Posted'
GROUP BY store;
~~~

Một số hệ quản trị có toán tử `PIVOT` riêng, nhưng cú pháp và giới hạn khác nhau. Cần viết lại theo engine, không sao chép chuỗi query của Google Sheets.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `#VALUE!` hoặc lỗi cú pháp | Dấu nháy, tên cột, dấu phân cách đối số hoặc thứ tự mệnh đề sai | Kiểm tra chuỗi query, vùng data và locale công thức |
| Kết quả không có dòng | WHERE quá chặt, giá trị khác chính tả/space hoặc ngày sai kiểu | Xem giá trị phân biệt, bỏ từng điều kiện để khoanh vùng |
| Tổng tiền thấp hơn nguồn | Cột F có text thiểu số, Pending/Refund bị lọc không đúng ý nghĩa | Kiểm tra kiểu dữ liệu, trạng thái và tổng kiểm soát |
| Count thấp hơn số giao dịch | Cột đếm có null hoặc khóa trống | Đếm khóa giao dịch bắt buộc và kiểm tra tính duy nhất |
| Group by báo lỗi | Chọn cột không tổng hợp nhưng không đưa vào GROUP BY | Bổ sung trường phân nhóm hoặc bỏ khỏi SELECT |
| PIVOT không có cột mong đợi | Giá trị đó không có trong tập sau WHERE hoặc nguồn không đồng nhất | Kiểm tra dữ liệu sau lọc; không hardcode giả định cột sẽ luôn xuất hiện |
| Lọc ngày không đúng | Ngày đang là text hoặc timestamp khác múi giờ | Chuẩn hóa Date/DateTime và dùng date literal đúng |
| Nhãn kết quả không rõ | Chưa dùng LABEL hoặc nhãn mặc định khó hiểu | Đặt tên KPI, đơn vị và trạng thái trong output |
| Công thức kết quả bị ghi đè | Người dùng nhập vào vùng spill | Dành riêng vùng đầu ra QUERY; không nhập dữ liệu thủ công trong vùng kết quả |
| Báo cáo không cập nhật | Nguồn chưa được nạp, công thức chưa tính lại hoặc dữ liệu không thay đổi đúng range | Kiểm tra nguồn, range, công thức và trạng thái cập nhật |
| Dùng QUERY như SQL JOIN | Mong đợi tính năng không thuộc query language | Ghép/chuẩn hóa dữ liệu trước hoặc dùng SQL/database |

### 11.1. Kết quả QUERY là mảng tràn

Kết quả hàm QUERY có thể mở rộng xuống dưới và sang phải. Hãy để trống vùng kết quả dự kiến. Nếu có dữ liệu cản trở, Sheets có thể báo không thể mở rộng mảng. Không gõ chú thích hoặc số liệu thủ công vào vị trí mà kết quả truy vấn có thể chiếm.

Nếu cần thêm ghi chú, đặt ngoài vùng tràn hoặc ở một trang riêng. Khi PIVOT tạo thêm một cột do xuất hiện kênh mới, vùng tràn có thể rộng hơn trước; công thức khác hoặc biểu đồ đặt sát bên có thể bị ảnh hưởng.

### 11.2. Hiệu năng và giới hạn

QUERY tiện lợi nhưng không phải kho dữ liệu. Vùng tham chiếu toàn cột, nhiều công thức QUERY lặp lại trên hàng trăm nghìn dòng hoặc chuỗi truy vấn phức tạp có thể làm workbook tính lại chậm. Có thể:

- Giới hạn vùng đến phạm vi dữ liệu thực hoặc dùng bảng nguồn được quản lý.
- Chuẩn hóa và tính các trường dùng chung một lần, tránh lặp logic.
- Dùng một kết quả tổng hợp làm nguồn cho biểu đồ thay vì nhiều truy vấn gần giống nhau.
- Chuyển xử lý lớn, nhiều bảng và lịch sử dài sang cơ sở dữ liệu/warehouse khi cần.

Không giả định QUERY có một tốc độ hoặc giới hạn dòng cố định cho mọi file; hiệu năng phụ thuộc kích thước, số công thức, độ phức tạp, kết nối và giới hạn hiện hành của Google Sheets.

## 12. Quy trình kiểm tra trước khi công bố báo cáo

~~~mermaid
flowchart TD
    A["Nhận dữ liệu nguồn và xác định mức hạt"] --> B["Kiểm tra kiểu cột, khóa, ngày và trạng thái"]
    B --> C["Chuẩn hóa ngoại lệ, giữ dữ liệu gốc"]
    C --> D["Viết QUERY SELECT và WHERE"]
    D --> E["Thêm GROUP BY hoặc PIVOT"]
    E --> F["Đối soát số dòng, tổng tiền và phân nhóm"]
    F --> G{"Kết quả khớp định nghĩa KPI?"}
    G -->|"Không"| H["Kiểm tra lại kiểu dữ liệu, điều kiện, mệnh đề và nguồn"]
    H --> D
    G -->|"Có"| I["Đặt LABEL/FORMAT, kiểm tra vùng tràn"]
    I --> J["Công bố phạm vi, thời điểm và ngoại lệ"]
~~~

Checklist:

- [ ] Xác định rõ mỗi dòng nguồn là giao dịch, dòng đơn hàng hay sự kiện gì.
- [ ] Kiểm tra `TxnID` duy nhất và các trường phân nhóm có giá trị hợp lệ.
- [ ] Kiểu ngày là Date/DateTime thật; kiểu tiền là Number; đơn vị VND thống nhất.
- [ ] Định nghĩa trạng thái nào được tính vào doanh thu đã ghi nhận.
- [ ] Chỉ định `headers` chính xác; kiểm tra thứ tự cột và phạm vi data.
- [ ] WHERE lọc đúng kỳ và đúng trạng thái; hoàn trả âm không bị loại nếu KPI là doanh thu thuần.
- [ ] GROUP BY chứa các trường không tổng hợp được chọn; PIVOT dùng đúng chiều cần xoay.
- [ ] Đối soát số dòng Posted/Pending và tổng theo cửa hàng, kênh, nhóm.
- [ ] Kiểm tra giá trị text thiểu số có bị coi null và bỏ khỏi phép tổng không.
- [ ] Đảm bảo vùng đầu ra QUERY trống đủ chỗ và các biểu đồ tham chiếu đúng.
- [ ] Ghi rõ nguồn, kỳ, mốc cập nhật và ngoại lệ chưa xử lý.

## 13. Bài thực hành: tạo bảng chéo doanh thu theo cửa hàng và kênh

Một bảng dữ liệu **giả định độc lập** có tên `Orders`, phạm vi `A1:G9`, gồm một hàng tiêu đề và tám giao dịch. Các ngày trong cột A là **Date thật**, cột F là Number VND, mỗi mã giao dịch duy nhất.

| Date | TxnID | Store | Channel | Category | NetRevenueVND | Status |
|---|---|---|---|---|---:|---|
| 01/12/2026 | Q01 | Bắc | Online | Phụ kiện | 300.000 | Posted |
| 02/12/2026 | Q02 | Bắc | Store | Thiết bị | 500.000 | Posted |
| 03/12/2026 | Q03 | Nam | Online | Phụ kiện | 200.000 | Posted |
| 04/12/2026 | Q04 | Nam | Store | Thiết bị | 400.000 | Posted |
| 05/12/2026 | Q05 | Bắc | Online | Thiết bị | 100.000 | Pending |
| 06/12/2026 | Q06 | Trung | Online | Phụ kiện | 250.000 | Posted |
| 07/12/2026 | Q07 | Trung | Store | Thiết bị | 350.000 | Posted |
| 08/12/2026 | Q08 | Nam | Online | Thiết bị | **−50.000** | Posted |

**Yêu cầu:**

1. Viết QUERY chỉ chọn các giao dịch `Posted`, nhóm theo cửa hàng và tính tổng doanh thu cùng số giao dịch.
2. Viết truy vấn tương tự nhưng thêm `ORDER BY` để sắp xếp cửa hàng doanh thu giảm dần; đặt nhãn cột và định dạng tiền.
3. Dùng `GROUP BY Store PIVOT Channel` để tạo bảng chéo theo kênh; giải thích vì sao Q05 không được tính và Q08 phải giữ dấu âm.
4. Viết điều kiện lọc ngày từ **01/12/2026** đến trước **01/01/2027** bằng date literal.
5. Tính tổng Posted toàn bộ và theo từng cửa hàng/kênh để đối soát; tính riêng tổng nếu cộng cả Pending và giải thích sự khác nhau.
6. Nếu một dòng tiền trong cột F được nhập thành văn bản trong khi các dòng khác là số, mô tả nguy cơ và cách kiểm tra/chuẩn hóa.
7. Nêu ít nhất hai điểm khác nhau giữa truy vấn QUERY trong Sheets và truy vấn SQL có FROM/JOIN.

### Gợi ý tự đối chiếu

- Posted có **7 giao dịch**; Pending có **1** giao dịch Q05.
- Tổng Posted: **300.000 + 500.000 + 200.000 + 400.000 + 250.000 + 350.000 − 50.000 = 1.950.000 VND**.
- Theo cửa hàng: **Bắc = 800.000 VND**; **Nam = 550.000 VND**; **Trung = 600.000 VND**. Thứ tự giảm dần: Bắc, Trung, Nam.
- Theo kênh: **Online = 700.000 VND** (300 + 200 + 250 − 50); **Store = 1.250.000 VND** (500 + 400 + 350). Tổng hai kênh = 1.950.000 VND.
- Nếu cộng cả Pending, tổng nguồn thành **2.050.000 VND**; chênh **100.000 VND** chính là Q05, không phải lỗi cộng nếu định nghĩa KPI chỉ lấy Posted.
- Một truy vấn hợp lệ có dạng:

~~~gs
=QUERY(A1:G9,
  "select C, sum(F), count(B)
   where G = 'Posted'
     and A >= date '2026-12-01'
     and A < date '2027-01-01'
   group by C
   order by sum(F) desc
   label C 'Cửa hàng',
         sum(F) 'Doanh thu Posted (VND)',
         count(B) 'Số giao dịch'
   format sum(F) '#,##0'",
  1)
~~~

- PIVOT theo Channel tạo cột Online và Store. Cần đối soát tổng từng hàng và tổng hai cột về **1.950.000 VND**.
- Nếu một giá trị text là kiểu thiểu số, QUERY có thể xem như null và bỏ khỏi sum; kiểm tra bằng ISNUMBER/ISTEXT hoặc chuẩn hóa trước bằng Power Query/giá trị số có kiểm chứng. Không thay text sai bằng 0.
- QUERY lấy nguồn từ đối số data và có tập cú pháp riêng; SQL dùng FROM, có JOIN tổng quát và các khả năng tùy engine. Không sao chép nguyên văn chuỗi QUERY vào hệ quản trị SQL.

## Ghi nhớ

**SELECT chọn trường, WHERE lọc dòng, GROUP BY tạo nhóm, PIVOT xoay một chiều thành cột.** Hàm QUERY giúp tạo bảng tổng hợp linh hoạt trong Google Sheets, nhưng không phải SQL đầy đủ và không thay thế bước chuẩn hóa dữ liệu. Cần chỉ định số hàng tiêu đề, dùng ngày và tiền đúng kiểu, hiểu quy tắc lọc trạng thái, kiểm tra giá trị hỗn hợp kiểu và đối soát tổng độc lập trước khi công bố. Khi truy vấn phản ánh đúng định nghĩa KPI và phạm vi dữ liệu, Google Sheets có thể trở thành lớp báo cáo gọn, dễ cập nhật và hữu ích cho công việc BUSINESS_INTELLIGENCE.
