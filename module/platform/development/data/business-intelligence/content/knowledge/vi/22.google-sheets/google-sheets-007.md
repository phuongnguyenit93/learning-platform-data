# Tái sử dụng công thức có tham số bằng LET và hàm được đặt tên

> **Chương:** Google Sheets  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Google Sheets, Power BI, Tableau hoặc Looker.

Một nhóm BI thường có cùng một phép tính lặp lại ở hàng trăm dòng: tính giá trị đơn sau chiết khấu, chỉ cộng đơn đã hoàn tất, kiểm tra tỷ lệ hợp lệ rồi đưa kết quả vào báo cáo theo tháng và cửa hàng. Nếu mỗi người tự viết công thức dài theo cách riêng, chỉ cần một dòng quên điều kiện COMPLETED hoặc dùng nhầm tỷ lệ 10 thay vì 10% là KPI có thể sai mà khó phát hiện.

Google Sheets có hai tính năng giúp công thức **dễ đọc và tái sử dụng**:

- **LET** đặt tên cho các giá trị trung gian trong một công thức, giúp không phải viết lặp cùng một biểu thức và làm rõ ý nghĩa phép tính.
- **Named functions (hàm được đặt tên)** đóng gói công thức thành một hàm có các tham số do người tạo khai báo, để nhiều ô và nhiều sheet trong cùng bảng tính gọi lại theo một quy tắc thống nhất.

Hai tính năng bổ trợ nhau nhưng giải quyết hai phạm vi khác nhau. LET tổ chức **một công thức**; Named function tái sử dụng **một quy tắc tính toán** ở nhiều nơi. Bài học này xây dựng cả hai từ một ví dụ doanh thu đơn hoàn tất, kiểm tra kết quả bằng số liệu độc lập và chỉ ra cách bảo trì hàm khi định nghĩa KPI thay đổi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cú pháp LET(name1,value1,...,formula_expression) và phạm vi sử dụng của các tên bên trong công thức.
2. Chuyển một công thức lặp biểu thức thành công thức LET dễ đọc, dễ kiểm tra và ít tính lại biểu thức giống nhau.
3. Tạo Named function trong Google Sheets bằng **function name**, **argument placeholders** và **formula definition**.
4. Phân biệt LET, Named function và Named range; biết khi nào nên dùng từng loại.
5. Tạo hàm có tham số cho giá trị đơn hoàn tất sau chiết khấu, xử lý trạng thái không tính và chặn dữ liệu đầu vào không hợp lệ.
6. Kiểm tra tổng, số dòng, số 0 hợp lệ và kết quả theo tháng/cửa hàng trước khi dùng công thức trong báo cáo BI.
7. Quản lý thay đổi định nghĩa hàm, quyền sử dụng và khả năng tái lập khi chia sẻ bảng tính.

## 2. Tình huống BI: một quy tắc, nhiều nơi cần dùng

Một doanh nghiệp bán hàng có dữ liệu đơn trên sheet Orders. Nhóm BI cần tính **giá trị đơn hoàn tất sau chiết khấu**:

\[
\text{Giá trị ròng}
=\text{Giá trị gộp}\times(1-\text{Tỷ lệ chiết khấu})
\]

Chỉ đơn có trạng thái COMPLETED được tính. Đơn PENDING và CANCELLED không đóng góp vào KPI. Đơn hoàn tất có số tiền bằng **0 VND** vẫn là một đơn hoàn tất hợp lệ và phải được giữ trong số lượng đơn.

Quy tắc này được dùng ở:

- Cột giá trị ròng từng đơn trên sheet dữ liệu.
- Tổng giá trị theo tháng trong báo cáo quản lý.
- Tổng theo cửa hàng trong bảng điều khiển.
- Bảng kiểm tra chất lượng trước khi phát hành báo cáo.

Nếu bốn nơi dùng bốn công thức viết tay, rủi ro sai khác tăng lên. Dùng LET làm từng công thức dễ hiểu; đóng gói quy tắc thành **Named function** giúp các nơi gọi cùng một định nghĩa.

## 3. Hợp đồng dữ liệu và bộ số mẫu

Tạo sheet Orders với bảng dữ liệu giả lập sau. Mỗi dòng là **một đơn hàng duy nhất** trong cùng snapshot; tiền là số VND, tỷ lệ chiết khấu là số phần trăm thật của Google Sheets, không phải chuỗi văn bản.

| order_id | order_date | store_id | status | gross_vnd | discount_rate |
|---|---|---|---|---:|---:|
| SO-101 | 2026-01-05 | CH-BAC | COMPLETED | 1.000.000 | 10% |
| SO-102 | 2026-01-12 | CH-NAM | COMPLETED | 800.000 | 0% |
| SO-103 | 2026-01-18 | CH-BAC | PENDING | 500.000 | 10% |
| SO-104 | 2026-02-02 | CH-NAM | COMPLETED | 600.000 | 5% |
| SO-105 | 2026-02-10 | CH-MOI | COMPLETED | **0** | 0% |
| SO-106 | 2026-02-16 | CH-BAC | CANCELLED | 900.000 | 10% |
| SO-107 | 2026-02-25 | CH-BAC | COMPLETED | 400.000 | 25% |
| SO-108 | 2026-03-03 | CH-MOI | COMPLETED | 1.200.000 | 10% |

**Định nghĩa KPI của bài:**

- Hạt dữ liệu: một dòng cho một order_id.
- Trường ngày: order_date, ngày đặt hàng theo lịch địa phương.
- Trạng thái được tính: chỉ COMPLETED.
- Công thức: gross_vnd × (1 − discount_rate).
- Tỷ lệ: 10% được lưu là giá trị số **0,1**, 5% là **0,05**.
- Đơn không hoàn tất: không đóng góp giá trị ròng; không biến trạng thái thành số 0 để thay thế.
- Đơn hoàn tất giá trị 0: vẫn được đếm là một đơn hợp lệ.

Các giả định này phải được chủ sở hữu KPI xác nhận khi dùng dữ liệu thật. Nếu chiết khấu được tính theo cấp hóa đơn, có giới hạn làm tròn hoặc hoàn tiền theo sự kiện riêng, cần điều chỉnh định nghĩa trước khi đóng gói hàm.

### 3.1. Đáp án độc lập của bộ số

| order_id | status | gross_vnd | discount_rate | Giá trị ròng hợp lệ |
|---|---|---:|---:|---:|
| SO-101 | COMPLETED | 1.000.000 | 10% | **900.000** |
| SO-102 | COMPLETED | 800.000 | 0% | **800.000** |
| SO-103 | PENDING | 500.000 | 10% | *(không tính)* |
| SO-104 | COMPLETED | 600.000 | 5% | **570.000** |
| SO-105 | COMPLETED | **0** | 0% | **0** |
| SO-106 | CANCELLED | 900.000 | 10% | *(không tính)* |
| SO-107 | COMPLETED | 400.000 | 25% | **300.000** |
| SO-108 | COMPLETED | 1.200.000 | 10% | **1.080.000** |

Kết quả kỳ vọng:

- Dòng nguồn: **8**.
- Đơn COMPLETED: **6**; PENDING: **1**; CANCELLED: **1**.
- Tổng giá trị gộp của các đơn hoàn tất: **4.000.000 VND**.
- Tổng chiết khấu của các đơn hoàn tất: **350.000 VND**.
- Tổng giá trị ròng hoàn tất: **3.650.000 VND**.

Theo tháng: tháng 01 = **1.700.000 VND**; tháng 02 = **870.000 VND**; tháng 03 = **1.080.000 VND**. Theo cửa hàng: CH-BAC = **1.200.000 VND**, CH-NAM = **1.370.000 VND**, CH-MOI = **1.080.000 VND**. Tổng theo tháng và tổng theo cửa hàng đều phải bằng **3.650.000 VND**.

## 4. Bắt đầu từ công thức thông thường

Giả sử các cột trên sheet Orders là:

| Cột | Trường |
|---|---|
| A | order_id |
| B | order_date |
| C | store_id |
| D | status |
| E | gross_vnd |
| F | discount_rate |
| G | net_completed_vnd |

Tại G2, công thức đơn giản:

~~~excel
=IF(D2="COMPLETED",E2*(1-F2),"")
~~~

Sau đó sao chép xuống G9. Với bộ dữ liệu mẫu, công thức trả giá trị số cho sáu đơn hoàn tất và chuỗi rỗng cho hai trạng thái còn lại.

### 4.1. Vì sao công thức dài dễ bảo trì kém?

Khi phải kiểm tra đầu vào, công thức thường được mở rộng:

~~~excel
=IF(
  D2<>"COMPLETED",
  "",
  IF(
    AND(ISNUMBER(E2),ISNUMBER(F2)),
    IF(AND(F2>=0,F2<=1),E2*(1-F2),NA()),
    NA()
  )
)
~~~

Công thức có thể đúng, nhưng người bảo trì phải nhớ:

- D2 là trạng thái.
- E2 là giá trị gộp.
- F2 là tỷ lệ chiết khấu.
- Tỷ lệ phải từ 0 đến 1.
- NA() là tín hiệu dữ liệu đầu vào không hợp lệ cho đơn hoàn tất.

Khi biểu thức còn dài hơn, cùng một tham chiếu hoặc phép tính có thể xuất hiện nhiều lần. Người đọc dễ nhầm tham số, sửa thiếu một vị trí hoặc làm công thức khó kiểm tra. **LET cho phép đặt tên có nghĩa cho những giá trị trung gian.**

## 5. LET: đặt tên cho giá trị trung gian trong một công thức

Cú pháp tổng quát:

~~~excel
=LET(name1,value_expression1,[name2,value_expression2,...],formula_expression)
~~~

Trong đó:

- name1, name2: tên biến cục bộ trong công thức.
- value_expression: giá trị hoặc biểu thức gán cho tên tương ứng.
- formula_expression: biểu thức cuối cùng sử dụng các tên đã khai báo.

**Quy tắc quan trọng:** mỗi tên phải đi kèm một giá trị; các cặp tên–giá trị được khai báo theo thứ tự, và **đối số cuối cùng luôn là biểu thức kết quả**. Tên trong LET chỉ có phạm vi trong công thức đó, không trở thành biến dùng chung cho toàn bảng tính.

### 5.1. Viết lại công thức với LET

Tại G2, dùng:

~~~excel
=LET(
  gross,E2,
  rate,F2,
  order_status,D2,
  net,gross*(1-rate),
  IF(order_status="COMPLETED",net,"")
)
~~~

Diễn giải theo từng bước:

1. gross nhận giá trị từ E2.
2. rate nhận tỷ lệ từ F2.
3. order_status nhận trạng thái từ D2.
4. net tính một lần gross*(1-rate).
5. Biểu thức cuối chỉ trả net khi trạng thái là COMPLETED; các trạng thái khác trả chuỗi rỗng.

Kết quả của LET giống công thức thông thường ở mục 4. Tuy nhiên người đọc thấy được **ý nghĩa của từng tham số**, thay vì phải nhớ cột E/F/D.

### 5.2. LET giúp tránh lặp biểu thức

Ví dụ tính tỷ lệ chiết khấu hiệu dụng:

~~~excel
=LET(
  gross,E2,
  net,G2,
  discount_amount,gross-net,
  IF(
    AND(D2="COMPLETED",ISNUMBER(gross),ISNUMBER(net),gross>0),
    discount_amount/gross,
    ""
  )
)
~~~

Ở đây gross-net chỉ cần tính một lần và tên discount_amount nói rõ ý nghĩa. Với công thức dài, LET giúp tránh viết lặp biểu thức, làm rõ thứ tự xử lý và giúp người kiểm toán dò lỗi.

Google Sheets đánh giá mỗi **value expression** trong LET một lần trong lần tính công thức đó. Điều này có thể giảm tính lặp khi biểu thức trung gian được dùng nhiều lần; lợi ích hiệu năng thực tế phụ thuộc độ lớn và cấu trúc bảng tính. **Đừng dùng LET chỉ để thêm tên cho một phép tính đơn giản vốn đã rõ.**

### 5.3. Chọn tên biến hợp lệ và dễ hiểu

Nên dùng:

- gross_amount
- discount_rate
- order_status
- net_amount
- is_valid_rate

Tránh:

- Tên có khoảng trắng như gross amount.
- Tên bắt đầu bằng số như 1rate.
- Tên trông giống tham chiếu ô như A1, B2 hoặc dạng R1C1.
- Tên quá chung như x, v1, tmp trong công thức nghiệp vụ dài.

Tên LET phải là **định danh hợp lệ**, không phải địa chỉ ô. Đặt tên có ý nghĩa nghiệp vụ và nhất quán với từ điển dữ liệu giúp người khác đọc công thức mà không phải mở tài liệu khác.

## 6. LET có kiểm tra dữ liệu đầu vào

Công thức ở mục 5 phù hợp khi dữ liệu đã được xác thực. Với báo cáo BI, nên phát hiện trường hợp tỷ lệ bị nhập thành **10** thay vì **10%**, số tiền là văn bản hoặc thiếu giá trị.

Tại G2, dùng phiên bản có kiểm tra:

~~~excel
=LET(
  amount,E2,
  rate,F2,
  current_status,D2,
  IF(
    current_status<>"COMPLETED",
    "",
    IF(
      AND(ISNUMBER(amount),ISNUMBER(rate)),
      IF(AND(rate>=0,rate<=1),amount*(1-rate),NA()),
      NA()
    )
  )
)
~~~

Kết quả:

- Đơn PENDING hoặc CANCELLED: trả chuỗi rỗng, không đóng góp KPI.
- Đơn COMPLETED, giá trị và tỷ lệ đều là số, tỷ lệ trong khoảng 0–100%: trả giá trị ròng.
- Đơn COMPLETED có giá trị/tỷ lệ không phải số hoặc tỷ lệ ngoài khoảng 0–100%: trả #N/A để **lộ lỗi dữ liệu**, không biến lỗi thành số 0.

**Giới hạn có chủ ý:** công thức trên không xác thực danh mục trạng thái cho mọi dòng; trạng thái lạ không phải COMPLETED cũng trả rỗng. Vì vậy cần thêm kiểm tra chất lượng status riêng, chẳng hạn chỉ cho phép COMPLETED, PENDING, CANCELLED. Một cột tính toán không thay thế toàn bộ kiểm tra nguồn.

### 6.1. Vì sao dùng NA() thay cho 0?

Nếu một đơn hoàn tất có tỷ lệ chiết khấu 110%, công thức đúng phải **báo dữ liệu sai**. Trả 0 sẽ khiến người xem nghĩ đơn đã được tính và giá trị ròng bằng 0 hợp lệ. NA() giữ lỗi nhìn thấy để người vận hành điều tra.

Ngược lại, SO-105 có gross_vnd=0, discount_rate=0%, status=COMPLETED: đây là đầu vào hợp lệ và kết quả **0 VND**. Không được coi mọi kết quả 0 là lỗi.

### 6.2. Tính tổng và số lượng sau khi dùng LET

Tổng giá trị ròng:

~~~excel
=SUM(G2:G9)
~~~

Kỳ vọng **3.650.000 VND**.

Số dòng có kết quả số:

~~~excel
=COUNT(G2:G9)
~~~

Kỳ vọng **6**, bao gồm SO-105 có giá trị 0. COUNT đếm giá trị số 0; chuỗi rỗng "" không phải số.

Số đơn theo trạng thái:

~~~excel
=COUNTIF(D2:D9,"COMPLETED")
~~~

Kỳ vọng **6**. Nếu COUNT(G2:G9) nhỏ hơn COUNTIF(D2:D9,"COMPLETED"), có thể một hoặc nhiều dòng hoàn tất đang có lỗi đầu vào/công thức. Đây là một phép kiểm tra chéo hữu ích.

## 7. Từ LET sang Named function: tái sử dụng quy tắc

LET làm công thức tại G2 dễ đọc, nhưng nếu báo cáo có nhiều sheet, mỗi nơi vẫn cần chép cùng một đoạn LET. **Named function** cho phép định nghĩa một hàm do người dùng tạo với tên và các tham số rõ ràng, rồi gọi lại trong cùng bảng tính như một hàm thông thường.

Ví dụ mục tiêu:

~~~excel
=NET_COMPLETED_REVENUE(E2,F2,D2)
~~~

Tên hàm cho biết kết quả là **giá trị ròng của đơn hoàn tất**; ba đối số là giá trị gộp, tỷ lệ chiết khấu và trạng thái.

### 7.1. Phân biệt LET, Named function và Named range

| Tính năng | Dùng để làm gì? | Phạm vi |
|---|---|---|
| **LET** | Đặt tên giá trị trung gian để công thức dễ đọc, tránh lặp biểu thức | Bên trong một công thức |
| **Named function** | Đóng gói một quy tắc thành hàm có tham số để gọi lại | Có thể dùng ở nhiều ô/sheet trong cùng bảng tính |
| **Named range** | Đặt tên cho một ô hoặc vùng ô, ví dụ STANDARD_RATE trỏ tới Config!B2 | Trong bảng tính, dùng như tham chiếu dữ liệu |

Named range không phải hàm: STANDARD_RATE đại diện một vùng/giá trị; Named function nhận đối số và **tính kết quả**. Một Named function có thể sử dụng Named range nếu quy tắc được thiết kế như vậy, nhưng với chiết khấu của từng đơn, truyền tỷ lệ theo tham số thường rõ ràng hơn việc phụ thuộc một ô cấu hình ngầm.

### 7.2. Khi nào dùng loại nào?

- Dùng **LET** khi công thức có nhiều bước trung gian, biểu thức bị lặp hoặc cần ghi rõ tên các giá trị.
- Dùng **Named function** khi cùng quy tắc được dùng ở nhiều vị trí hoặc nhiều người cần gọi theo một giao diện thống nhất.
- Dùng **Named range** khi muốn tham chiếu một ô/vùng cấu hình có ý nghĩa, như ngưỡng mục tiêu, hệ số chuẩn hoặc bảng tỷ giá.
- Có thể dùng **LET bên trong Named function** để định nghĩa hàm phức tạp theo từng bước.

Không cần tạo Named function cho mọi công thức một dòng. Quá nhiều hàm nhỏ với tên khó hiểu cũng làm workbook khó bảo trì.

## 8. Tạo Named function trong Google Sheets

Thực hiện trên bảng tính Google Sheets:

1. Mở menu **Data (Dữ liệu) → Named functions (Hàm được đặt tên)**.
2. Chọn **Add new function**.
3. Ở **Function name**, nhập NET_COMPLETED_REVENUE.
4. Thêm ba **Argument placeholders** theo đúng thứ tự:
   - gross_amount
   - discount_rate
   - status_value
5. Trong **Formula definition**, nhập công thức ở mục 9.
6. Kiểm tra tên hàm và thứ tự tham số, lưu hàm.
7. Trở lại sheet Orders, nhập công thức gọi hàm tại G2 rồi sao chép xuống G9.

Tên menu có thể thay đổi theo ngôn ngữ giao diện Google Sheets. Chức năng Named functions nằm trong phần quản lý công thức/dữ liệu của bảng tính; nếu không thấy, kiểm tra tài khoản, giao diện và quyền chỉnh sửa file.

**Lưu ý về placeholder:** các tên đối số là những tên mà công thức định nghĩa sẽ tham chiếu trực tiếp. Không nhập địa chỉ E2, F2, D2 vào định nghĩa hàm vì như vậy hàm sẽ phụ thuộc một hàng cụ thể thay vì nhận giá trị từ nơi gọi.

## 9. Định nghĩa hàm NET_COMPLETED_REVENUE

Trong ô **Formula definition** của Named function, nhập:

~~~excel
=LET(
  amount,gross_amount,
  rate,discount_rate,
  current_status,status_value,
  IF(
    current_status<>"COMPLETED",
    "",
    IF(
      AND(ISNUMBER(amount),ISNUMBER(rate)),
      IF(AND(rate>=0,rate<=1),amount*(1-rate),NA()),
      NA()
    )
  )
)
~~~

Hàm có ba tham số:

| Placeholder | Ý nghĩa | Ví dụ khi gọi |
|---|---|---|
| gross_amount | Giá trị gộp của đơn, kiểu số VND | E2 |
| discount_rate | Tỷ lệ chiết khấu, số từ 0 đến 1 | F2 |
| status_value | Trạng thái của đơn | D2 |

Trong định nghĩa, LET đặt các tên cục bộ amount, rate, current_status. Nhờ đó Named function vừa có giao diện tham số rõ ràng, vừa có công thức bên trong dễ đọc.

### 9.1. Công thức gọi hàm

Tại Orders!G2:

~~~excel
=NET_COMPLETED_REVENUE(E2,F2,D2)
~~~

Sao chép xuống G9. Kết quả phải giống phiên bản LET ở mục 6:

| order_id | Kết quả |
|---|---:|
| SO-101 | 900.000 |
| SO-102 | 800.000 |
| SO-103 | *(rỗng, PENDING)* |
| SO-104 | 570.000 |
| SO-105 | **0** |
| SO-106 | *(rỗng, CANCELLED)* |
| SO-107 | 300.000 |
| SO-108 | 1.080.000 |

Tổng G2:G9 vẫn phải là **3.650.000 VND**. Nếu kết quả khác công thức LET, hãy kiểm tra thứ tự placeholder, công thức định nghĩa, tên hàm và tham chiếu ở nơi gọi.

### 9.2. Không cần bọc thêm LAMBDA trong Named functions editor

Khi tạo Named function, Google Sheets đã cung cấp **argument placeholders** ở giao diện định nghĩa. Công thức định nghĩa tham chiếu trực tiếp các placeholder, như gross_amount và discount_rate; không cần tự bọc thêm một lớp LAMBDA(...) chỉ để khai báo các tham số này.

LAMBDA là một tính năng công thức riêng có thể dùng trong những bài toán mảng/hàm cao hơn. Bài này sử dụng Named functions editor để đóng gói quy tắc, không trộn hai cách khai báo.

## 10. Dùng cùng một hàm ở nhiều sheet

Giả sử sheet MonthlyReport cần tính tổng theo tháng, còn sheet StoreReport cần tổng theo cửa hàng. Cả hai không cần tự viết lại logic chiết khấu; chúng sử dụng cột G đã tính bằng Named function hoặc gọi lại hàm với tham số tương ứng.

**Tổng toàn kỳ:**

~~~excel
=SUM(Orders!G2:G9)
~~~

Kỳ vọng **3.650.000 VND**.

**Tổng tháng 02/2026:**

~~~excel
=SUMIFS(
  Orders!$G$2:$G$9,
  Orders!$B$2:$B$9,">="&DATE(2026,2,1),
  Orders!$B$2:$B$9,"<"&DATE(2026,3,1)
)
~~~

Kỳ vọng **870.000 VND**.

**Tổng của cửa hàng CH-NAM:**

~~~excel
=SUMIFS(Orders!$G$2:$G$9,Orders!$C$2:$C$9,"CH-NAM")
~~~

Kỳ vọng **1.370.000 VND**.

Named function chuẩn hóa **giá trị từng dòng**; SUMIFS tổng hợp kết quả theo tháng/cửa hàng. Hai việc có vai trò khác nhau và có thể phối hợp.

### 10.1. Đối soát bằng cách tính độc lập

\[
1000000(1-10\%)+800000(1-0\%)
+600000(1-5\%)+0
+400000(1-25\%)+1200000(1-10\%)
=3650000
\]

Tổng theo tháng:

\[
1700000+870000+1080000=\boxed{3650000\ \text{VND}}
\]

Tổng theo cửa hàng:

\[
1200000+1370000+1080000=\boxed{3650000\ \text{VND}}
\]

Ba cách phải bằng nhau. Nếu chỉ tổng toàn kỳ đúng nhưng một tháng sai, cần kiểm tra tham chiếu ngày và điều kiện tổng hợp, không sửa kết quả cuối.

## 11. Quản lý Named function khi chia sẻ bảng tính

Named function thuộc **bảng tính chứa định nghĩa**. Người dùng trong file có thể gọi hàm nếu hàm tồn tại trong bảng tính và họ có quyền phù hợp. Khi dùng trong một bảng tính khác, không mặc định hàm tự xuất hiện toàn tài khoản.

### 11.1. Chia sẻ sang bảng tính khác

Google Sheets hỗ trợ **Import function** trong giao diện Named functions để nhập định nghĩa từ một bảng tính khác mà người dùng có quyền truy cập. Khi tái sử dụng:

1. Mở file đích.
2. Mở Data → Named functions.
3. Dùng tùy chọn **Import function** nếu có và chọn hàm cần nhập từ file nguồn.
4. Kiểm tra placeholder, công thức định nghĩa và các tham chiếu phụ thuộc.
5. Gọi hàm trên dữ liệu của file đích và chạy lại bộ kiểm thử.

Nếu hàm phụ thuộc Named range, sheet cấu hình hoặc một Named function khác, phải kiểm tra cả các phụ thuộc đó. **Import một hàm không tự đảm bảo mọi dữ liệu và tham chiếu phụ trợ đã được mang sang đúng.**

### 11.2. Quyền và trách nhiệm thay đổi

- Người có quyền chỉnh sửa định nghĩa có thể làm thay đổi kết quả **của mọi nơi gọi hàm** trong file.
- Người chỉ xem file không nên được cấp quyền sửa công thức/hàm nếu không có nhiệm vụ.
- Ghi lại người sở hữu, định nghĩa KPI, ngày thay đổi, lý do, kết quả test và version.
- Trước khi đổi logic, sao lưu/ghi nhận định nghĩa đang dùng và thử thay đổi trên bản candidate.
- Nếu thay đổi có thể phá tương thích, tạo hàm mới có version trong tên, ví dụ NET_COMPLETED_REVENUE_V2, kiểm tra các nơi gọi rồi mới chuyển sang dùng hàm mới.

**Không sửa Named function đã dùng rộng rãi mà không biết tác động:** một thay đổi tưởng nhỏ như xử lý đơn REFUNDED có thể làm thay đổi báo cáo của nhiều sheet cùng lúc.

## 12. Khi nào nên dùng Named range thay cho tham số?

Giả sử sheet Config có:

| Ô | Tên cấu hình | Giá trị |
|---|---|---:|
| B2 | DEFAULT_DISCOUNT_CAP | 100% |
| B3 | TARGET_NET_REVENUE | 5.000.000 |

Có thể tạo Named range cho B2 và B3 để công thức dùng tên có ý nghĩa. Tuy nhiên, **tỷ lệ chiết khấu từng đơn** trong ví dụ nằm ở F2:F9 và phải được truyền làm đối số của Named function; không thay bằng một Named range toàn cục vì mỗi đơn có thể có mức chiết khấu khác nhau.

Quy tắc lựa chọn:

- Giá trị thay đổi theo từng hàng/bản ghi → thường truyền **tham số**.
- Tham số cấu hình dùng chung cho toàn workbook → có thể dùng **Named range**.
- Giá trị trung gian chỉ cần trong một phép tính → dùng **LET**.
- Quy tắc cần gọi ở nhiều vị trí → dùng **Named function**.

Nếu một Named function dùng Named range toàn cục, tài liệu phải ghi rõ phụ thuộc đó. Khi sao chép hàm sang file khác, cần nhập/cấu hình Named range tương ứng trước khi coi kết quả đúng.

## 13. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| #NAME? khi gọi NET_COMPLETED_REVENUE | Hàm chưa được tạo/import, sai tên hoặc file đích không có định nghĩa | Mở Named functions, xác nhận tên và import/định nghĩa đúng |
| Hàm trả #N/A ở đơn COMPLETED | Gross hoặc rate không phải số; rate ngoài 0–100% | Kiểm tra kiểu dữ liệu, tỷ lệ lưu dạng phần trăm và nguồn |
| Tất cả đơn PENDING trả rỗng | Đúng theo định nghĩa hàm | Xem cột status và không coi rỗng là số 0 |
| SO-105 trả 0 | Đơn hoàn tất có gross bằng 0 | Giữ giá trị 0 và vẫn đếm đơn |
| Kết quả sai 10 lần | Tỷ lệ nhập 10 thay vì 10%/0,1 | Chuẩn hóa discount_rate và data validation |
| Hàm trả rỗng cho trạng thái lạ | Hàm chỉ tính COMPLETED, các trạng thái khác đều bỏ qua | Tạo kiểm tra danh mục status riêng |
| Kết quả LET khác Named function | Thứ tự tham số, placeholder hoặc định nghĩa không giống | So sánh công thức theo từng tham số, chạy test mẫu |
| Đổi hàm làm nhiều sheet thay đổi | Định nghĩa được dùng chung | Version hóa, kiểm thử tác động và ghi changelog |
| Công thức không chạy sau khi import | Thiếu Named range, hàm phụ thuộc hoặc tham chiếu sheet | Kiểm tra toàn bộ dependency của định nghĩa |
| Lỗi phân tích cú pháp | Dấu phân cách đối số khác locale hoặc dấu ngoặc sai | Dùng dấu phẩy hoặc chấm phẩy theo cài đặt file, kiểm tra ngoặc |

### 13.1. Quy tắc locale

Các công thức trong bài dùng tên hàm tiếng Anh và dấu phẩy giữa các đối số. Tùy **Locale** của bảng tính, Google Sheets có thể yêu cầu dấu chấm phẩy. Khi đó thay **dấu phân cách đối số**, không thay dấu chấm thập phân, dấu phân cách hàng nghìn hoặc nội dung mã tùy tiện. Kiểm tra **File → Settings → Locale** của bảng tính trước khi kết luận cú pháp sai.

### 13.2. Không biến lỗi thành số 0 bằng IFERROR

Tránh:

~~~excel
=IFERROR(NET_COMPLETED_REVENUE(E2,F2,D2),0)
~~~

Công thức này có thể biến tỷ lệ 110% hoặc dữ liệu tiền sai kiểu thành **0 VND** trông có vẻ hợp lệ. Trong báo cáo BI, giữ lỗi để điều tra và chặn phát hành; nếu nghiệp vụ thật sự có quy tắc thay thế, phải quy định rõ trạng thái thay thế và cách báo cáo.

## 14. Kiểm tra chất lượng đầu vào và công thức

Named function không thay thế bước xác thực nguồn. Nên kết hợp:

### 14.1. Kiểm tra discount_rate

Thiết lập **Data → Data validation** cho cột F:

- Kiểu dữ liệu là số.
- Giá trị nằm trong khoảng **0 đến 1**.
- Hiển thị dưới dạng phần trăm.
- Có thông báo hướng dẫn, ví dụ “Nhập 10% hoặc 0,1; không nhập 10”.

Validation giúp ngăn nhập sai qua giao diện, nhưng dữ liệu được paste/import vẫn cần kiểm tra lại.

### 14.2. Kiểm tra status

Tạo danh sách giá trị được phép:

- COMPLETED
- PENDING
- CANCELLED

Không tự thêm REFUNDED, PARTIAL hoặc trạng thái mới vào công thức khi chưa có định nghĩa KPI được duyệt. Nếu nguồn có trạng thái khác, đánh dấu ngoại lệ và yêu cầu chủ KPI quyết định.

### 14.3. Kiểm tra khóa và số lượng

Trong bộ dữ liệu mẫu:

~~~excel
=COUNTA(A2:A9)
~~~

Kết quả **8** mã có giá trị.

~~~excel
=COUNTUNIQUE(A2:A9)
~~~

Kết quả **8** mã duy nhất. Nếu số duy nhất nhỏ hơn số dòng, kiểm tra đơn trùng, dòng lịch sử, phạm vi snapshot và quy tắc grain trước khi cộng tiền.

Các phép kiểm tra:

~~~excel
=COUNTIF(D2:D9,"COMPLETED")
~~~

Kỳ vọng **6**.

~~~excel
=COUNT(G2:G9)
~~~

Kỳ vọng **6** kết quả số, có bao gồm số 0. Nếu khác số đơn hoàn tất, kiểm tra lỗi đầu vào hoặc công thức bị thiếu.

## 15. Mở rộng: dùng LET để viết KPI tổng hợp dễ đọc

LET cũng hữu ích cho công thức báo cáo tổng hợp có nhiều tham số. Ví dụ, tổng giá trị ròng tháng 02:

~~~excel
=LET(
  dates,B2:B9,
  net_values,G2:G9,
  month_start,DATE(2026,2,1),
  next_month,EDATE(month_start,1),
  SUMIFS(
    net_values,
    dates,">="&month_start,
    dates,"<"&next_month
  )
)
~~~

Kỳ vọng **870.000 VND**. Tên month_start và next_month làm rõ khoảng thời gian **đầu tháng bao gồm, đầu tháng kế tiếp không bao gồm**, tránh sai khi cột ngày có cả phần thời gian.

### 15.1. Dùng tham số thay cho ngày cố định

Trong báo cáo dùng lặp theo tháng, có thể tham chiếu một ô chọn kỳ, ví dụ J2 chứa ngày đầu tháng. Khi đó:

~~~excel
=LET(
  dates,B2:B9,
  net_values,G2:G9,
  month_start,DATE(YEAR(J2),MONTH(J2),1),
  next_month,EDATE(month_start,1),
  SUMIFS(
    net_values,
    dates,">="&month_start,
    dates,"<"&next_month
  )
)
~~~

Thay đổi J2 sẽ đổi kỳ báo cáo mà không phải sửa nhiều vị trí trong công thức. Nếu ngày ở J2 là text hoặc trống, cần kiểm tra đầu vào trước khi dùng; LET không tự biến dữ liệu sai thành đúng.

### 15.2. Kết hợp Named function và LET

Một cấu trúc dễ bảo trì:

1. Named function xử lý **một đơn** theo hợp đồng rõ ràng.
2. LET đặt tên cho **phạm vi ngày, tháng đầu và tháng kế tiếp** trong công thức tổng hợp.
3. SUMIFS tổng hợp giá trị đã tính theo trạng thái/kỳ.
4. COUNTIFS hoặc COUNT kiểm tra số đơn độc lập.

Không cần đưa toàn bộ logic tổng hợp vào một Named function duy nhất nếu điều đó khiến tham số quá nhiều và khó kiểm thử. Tách hàm theo **một trách nhiệm rõ ràng**.

## 16. Quy tắc thiết kế Named function bền vững

- **Tên hàm mô tả kết quả:** NET_COMPLETED_REVENUE rõ hơn CALC1.
- **Tham số có nghĩa:** gross_amount, discount_rate, status_value rõ hơn a,b,c.
- **Thứ tự tham số ổn định:** ghi trong mô tả và không tự đổi vị trí khi cập nhật.
- **Đơn vị rõ ràng:** VND, phần trăm dạng số, ngày kiểu date; không trộn text và number.
- **Quy tắc lỗi rõ ràng:** khi nào trả blank, khi nào trả lỗi, không âm thầm đổi thành 0.
- **Không hard-code ô của một hàng:** dùng placeholder thay cho E2, F2, D2 trong định nghĩa.
- **Không hard-code giả định ẩn:** nếu có ngưỡng/thuế/tỷ giá dùng chung, đưa thành tham số hoặc Named range được tài liệu hóa.
- **Có bộ kiểm thử:** dữ liệu bình thường, số 0, tỷ lệ 0%, tỷ lệ 100%, trạng thái không tính và đầu vào không hợp lệ.
- **Có chủ sở hữu:** người chịu trách nhiệm phê duyệt thay đổi công thức.
- **Version hóa khi thay hợp đồng:** tạo hàm mới hoặc thay đổi có kế hoạch, kiểm tra mọi nơi gọi.

### 16.1. Khi nào không nên tạo Named function?

- Công thức chỉ dùng một lần và rất ngắn.
- Logic còn đang thử nghiệm, thay đổi hàng ngày và chưa có chủ sở hữu KPI.
- Tham số/đơn vị chưa rõ, chưa có đáp án kiểm tra.
- Hàm phụ thuộc nhiều Named range hoặc sheet ẩn mà người dùng khác không thể kiểm tra.
- Hàm quá tổng quát đến mức người gọi không hiểu đầu vào nào hợp lệ.

Tính tái sử dụng chỉ có giá trị khi **quy tắc được hiểu, kiểm tra và quản lý**.

## 17. Tiêu chí chấp nhận có thể kiểm thử

Dùng dữ liệu mẫu mục 3, công thức LET mục 6 và Named function mục 9:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Nhập LET đơn giản cho SO-101 | Giá trị ròng **900.000 VND** |
| **AC-02** | LET đặt tên gross, rate, status và net | Kết quả của cả 8 dòng giống công thức cơ bản |
| **AC-03** | Tạo Named function với 3 placeholder đúng thứ tự | Lưu thành công và gọi được bằng NET_COMPLETED_REVENUE(E2,F2,D2) |
| **AC-04** | Dùng Named function cho SO-101 | **900.000 VND** |
| **AC-05** | Dùng Named function cho SO-104 | **570.000 VND** |
| **AC-06** | Dùng Named function cho SO-105 có gross 0 và status COMPLETED | Trả **0 số học**, không phải chuỗi rỗng/lỗi |
| **AC-07** | Dùng Named function cho SO-103 PENDING | Trả chuỗi rỗng, không cộng vào KPI |
| **AC-08** | Dùng Named function cho SO-106 CANCELLED | Trả chuỗi rỗng, không cộng vào KPI |
| **AC-09** | Đối soát toàn bộ dữ liệu | 6 COMPLETED, tổng **3.650.000 VND** |
| **AC-10** | Đối soát tổng giá trị gộp và chiết khấu của đơn hoàn tất | Gộp **4.000.000**, chiết khấu **350.000 VND** |
| **AC-11** | Đối soát theo tháng | Tháng 01 **1.700.000**, tháng 02 **870.000**, tháng 03 **1.080.000 VND** |
| **AC-12** | Đối soát theo cửa hàng | CH-BAC **1.200.000**, CH-NAM **1.370.000**, CH-MOI **1.080.000 VND** |
| **AC-13** | Đổi discount_rate của một đơn COMPLETED thành 110% trong bản thử | Hàm trả **#N/A**; không tự đổi thành 0 hoặc chấp nhận tỷ lệ |
| **AC-14** | Đổi gross_amount của một đơn COMPLETED thành văn bản | Hàm báo lỗi dữ liệu; không trả số hợp lệ giả |
| **AC-15** | Đổi status thành một giá trị lạ | Kiểm tra status riêng phát hiện ngoại lệ; không âm thầm tính là COMPLETED |
| **AC-16** | Import Named function sang bảng tính khác | Kiểm tra placeholder, phụ thuộc và test mẫu; không mặc định Named range được mang sang |
| **AC-17** | Thay định nghĩa hàm dùng chung | Ghi thay đổi, chạy lại test và xác nhận mọi sheet gọi hàm |
| **AC-18** | Mở bảng tính bằng locale dùng dấu chấm phẩy | Công thức được điều chỉnh separator và vẫn cho cùng kết quả |

Với mỗi AC, lưu **công thức/định nghĩa, dữ liệu đầu vào, giá trị mong đợi, kết quả thực tế và PASS/FAIL**. Các ca AC-13 đến AC-15 là kiểm thử lỗi; PASS nghĩa là phát hiện/hiển thị dữ liệu không hợp lệ, không phải ép công thức trả số.

## 18. Bài tập độc lập: chuẩn hóa hàm giá trị ròng cho nhóm dịch vụ

**Bộ dữ liệu riêng**, không cộng với SO-101…SO-108. Nhóm dịch vụ muốn tính giá trị ròng của các phiếu đã đóng bằng Google Sheets. Tạo sheet Practice với các cột ticket_id, branch_id, status, gross_vnd, discount_rate.

| ticket_id | branch_id | status | gross_vnd (VND) | discount_rate |
|---|---|---|---:|---:|
| T-01 | BR-A | COMPLETED | 500.000 | 10% |
| T-02 | BR-B | COMPLETED | 300.000 | 0% |
| T-03 | BR-A | PENDING | 200.000 | 10% |
| T-04 | BR-C | COMPLETED | **0** | 0% |
| T-05 | BR-B | COMPLETED | 400.000 | 25% |

**Yêu cầu:**

1. Viết công thức LET trong cột kết quả để tính giá trị ròng cho COMPLETED; trạng thái khác trả blank.
2. Tạo Named function tên NET_CLOSED_TICKET với placeholder gross_amount, discount_rate, status_value.
3. Dùng LET bên trong định nghĩa Named function và gọi hàm cho cả năm dòng.
4. Tính số phiếu hoàn tất, tổng gross của phiếu hoàn tất, tổng chiết khấu và tổng net.
5. Đối soát theo chi nhánh BR-A, BR-B, BR-C.
6. Thử thay discount_rate của T-05 thành 110% trong bản kiểm thử; xác định kết quả và cách xử lý.
7. Giải thích vì sao T-04 bằng 0 vẫn được đếm, còn T-03 PENDING không đóng góp vào tổng.

### 18.1. Gợi ý tự đối chiếu

| ticket_id | Trạng thái | Giá trị ròng |
|---|---|---:|
| T-01 | COMPLETED | **450.000** |
| T-02 | COMPLETED | **300.000** |
| T-03 | PENDING | *(rỗng)* |
| T-04 | COMPLETED | **0** |
| T-05 | COMPLETED | **300.000** |

Kết quả:

- Số phiếu COMPLETED: **4**.
- Gross của phiếu COMPLETED: **1.200.000 VND**.
- Chiết khấu: **150.000 VND**.
- Net: **1.050.000 VND**.
- BR-A: **450.000 VND**; BR-B: **600.000 VND**; BR-C: **0 VND**.
- T-04 có **Count = 1, Sum = 0**. T-03 PENDING trả blank và không tính vào KPI.
- Khi T-05 dùng discount_rate **110%**, Named function trả **#N/A** để báo lỗi đầu vào. Sau khi xác minh và sửa nguồn về tỷ lệ được phê duyệt, chạy lại phép tính và đối soát tổng.

Một công thức gọi hàm minh họa tại Practice!F2:

~~~excel
=NET_CLOSED_TICKET(D2,E2,C2)
~~~

Định nghĩa hàm có thể giữ cùng logic kiểm tra như NET_COMPLETED_REVENUE, chỉ đổi tên hàm và tham số theo dữ liệu bài tập. Không sửa định nghĩa hàm đang dùng trong bộ số chính chỉ để làm bài tập.

## 19. Checklist trước khi dùng LET và Named function trong báo cáo BI

- [ ] Định nghĩa KPI có nêu rõ **hạt dữ liệu, trạng thái được tính, đơn vị và công thức**?
- [ ] Các cột gross, rate, status có kiểu dữ liệu và danh mục hợp lệ?
- [ ] LET đặt tên có ý nghĩa, không dùng tên giống địa chỉ ô hoặc tên gây nhầm?
- [ ] Biểu thức trung gian được khai báo đúng thứ tự và công thức kết quả là đối số cuối?
- [ ] Named function có tên rõ ràng, placeholder mô tả đúng tham số và thứ tự ổn định?
- [ ] Formula definition dùng placeholder thay cho địa chỉ hàng cụ thể?
- [ ] Đã kiểm thử tỷ lệ 0%, 100%, ngoài khoảng và giá trị 0 hợp lệ?
- [ ] Trạng thái PENDING/CANCELLED được phân biệt với số 0?
- [ ] Không dùng IFERROR(...,0) để che dữ liệu sai thành kết quả hợp lệ?
- [ ] Đã đối soát số dòng, số đơn, gross, discount, net, theo tháng và theo cửa hàng?
- [ ] Đã kiểm tra Named function phụ thuộc Named range hoặc hàm khác?
- [ ] Khi import sang file khác, đã kiểm tra định nghĩa và toàn bộ dependency?
- [ ] Có người sở hữu, version, changelog và test evidence cho thay đổi công thức?
- [ ] Quyền chỉnh sửa định nghĩa hàm phù hợp, người đọc không bị cấp quyền sửa ngoài nhu cầu?
- [ ] Locale của bảng tính được xác nhận; dấu phân cách công thức tương thích?
- [ ] Sau refresh, các công thức mới và vùng kết quả vẫn được tính đầy đủ?

**Ghi nhớ:** **LET giúp một công thức có cấu trúc; Named function giúp nhiều nơi dùng cùng một quy tắc.** Khi đặt tên có ý nghĩa, truyền tham số đúng, kiểm tra đầu vào và giữ bằng chứng đối soát, Google Sheets trở thành một phần đáng tin cậy của quy trình BI — nơi người khác có thể đọc, dùng lại và bảo trì công thức mà không phải đoán logic từ một chuỗi biểu thức dài.
