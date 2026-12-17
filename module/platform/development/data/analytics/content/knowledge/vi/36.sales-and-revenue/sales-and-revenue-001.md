# Xác định mức chi tiết của cơ hội bán hàng, đơn hàng, dòng hàng và hóa đơn

Một người quản lý bán hàng hỏi: “Tháng này chúng ta tạo ra bao nhiêu **cơ hội**, chốt được bao nhiêu **đơn**, bán bao nhiêu **dịch vụ**, và đã phát hành bao nhiêu **hóa đơn**?” Nếu một nhà phân tích JOIN mọi bảng rồi cộng cột `amount`, họ có thể báo con số gấp đôi doanh thu thực tế — dù từng bảng nguồn có số liệu đúng.

Nguyên nhân thường nằm ở **mức chi tiết dữ liệu** (*data grain*): một dòng trong bảng biểu diễn **một cơ hội**, **một đơn**, **một dòng hàng**, hay **một hóa đơn**? Các thực thể không nhất thiết tương ứng 1–1. Một cơ hội có thể dẫn tới nhiều đơn; một đơn có nhiều dòng; một hóa đơn có thể gom dòng từ nhiều đơn hoặc một dòng đơn được lập hóa đơn thành nhiều đợt. **Grain không được nói rõ thì rất khó chọn đúng khóa, JOIN, mẫu số và phép cộng tiền.**

Bài thuộc chương **Bán hàng và doanh thu** của **DATA_ANALYTICS**, tập trung chuyển câu hỏi kinh doanh thành kế hoạch phân tích có căn cứ. Chúng ta dùng **một nền tảng dịch vụ hỗ trợ chuyển chỗ ở hoàn toàn giả định** để học cách chọn grain, thiết kế dữ liệu, đối soát số tiền và viết truy vấn bằng SQL, Python/pandas và R. Các con số, đơn hàng, trạng thái và luồng hóa đơn trong bài đều là **dữ liệu học tập**, không phải nghiệp vụ hay số liệu thật của một công ty.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích grain bằng câu “**một dòng tương ứng đúng một...**”.
2. Phân biệt **cơ hội bán hàng**, **đơn hàng**, **dòng hàng**, **hóa đơn**, **dòng hóa đơn** và **thanh toán**.
3. Định nghĩa khóa chính, khóa ngoại, khóa tự nhiên và ràng buộc duy nhất cho từng loại dữ liệu.
4. Nhận diện quan hệ **1–N**, **N–N** và thời điểm cần **bảng bridge/allocation**.
5. Phân biệt giá trị cơ hội dự kiến, giá trị đơn đã chốt, giá trị xuất hóa đơn, doanh thu ghi nhận và tiền đã thu.
6. Chọn **đúng fact table và đơn vị mẫu số** cho count opportunity, conversion, average order value, số lượng dịch vụ và giá trị hóa đơn.
7. Phát hiện hiện tượng **JOIN fanout** làm nhân tổng tiền và số dòng.
8. Biết khi nào có thể **SUM**, khi nào cần **COUNT(DISTINCT)** và khi nào cần **aggregate-before-join**.
9. Áp dụng ngày **tạo cơ hội, chốt cơ hội, đặt hàng, lập hóa đơn, ghi nhận doanh thu, thu tiền** đúng mục đích báo cáo.
10. Xử lý đơn hủy, dòng trả lại, hóa đơn điều chỉnh, thuế, chiết khấu, đa tiền tệ và dữ liệu trễ mà không đổi nghĩa KPI.
11. Dựng sơ đồ grain và truy vấn SQL kiểm toán quan hệ giữa các thực thể.
12. Tái tạo bộ số đếm minh họa bằng Python/pandas và base R.
13. Thiết kế kiểm tra chất lượng, đối soát số tiền, chính sách snapshot và phiên bản metric.
14. Diễn giải kết quả không suy nhầm **pipeline ≠ doanh thu ≠ tiền mặt**.

## 2. Grain là gì?

**Grain** là tuyên bố về một hàng trong bảng dữ liệu:

> “Mỗi dòng trong bảng `sales_order_lines` biểu diễn **một dòng hàng duy nhất trong một đơn bán hàng**, có khóa `(order_id, order_line_id)`.”

Ngược lại, câu “bảng này chứa dữ liệu bán hàng” **không phải định nghĩa grain**. Nó chưa nói một khách có bao nhiêu hàng, một đơn có bao nhiêu dòng, hoặc cùng một giao dịch có thể xuất hiện nhiều lần.

### 2.1. Vì sao grain phải có trước KPI và JOIN?

Giả sử cơ hội `OP01` trị giá dự kiến 2,8 triệu VND và tạo hai đơn, tổng cộng bốn dòng hàng. JOIN cơ hội → đơn → dòng hàng sẽ có **bốn hàng** mang giá trị cơ hội `2,8` triệu. Nếu lấy `SUM(opportunity_amount)` trên kết quả JOIN:

\[
4\times2{,}8=\boxed{11{,}2\text{ triệu VND}},
\]

trong khi ở bảng cơ hội chỉ có **một** `OP01` với số tiền **2,8 triệu**. Số 11,2 triệu là **số tiền nhân do JOIN**, không phải pipeline thực.

### 2.2. Một bảng có nhiều loại khóa không có nghĩa nhiều grain

Một dòng hóa đơn có thể mang `invoice_id`, `invoice_line_id`, `source_order_id`, `source_order_line_id` và `customer_id`. Nhưng grain của nó vẫn là **một dòng hóa đơn**, không đồng thời là một dòng đơn hay một khách. Khóa ngoại dùng để **điều hướng quan hệ**, không tự thay đổi mức chi tiết vật lý của dữ liệu.

### 2.3. Mô hình dữ liệu và metric là hai tầng riêng

- **Grain vật lý/logic:** cấu trúc một hàng, khóa nào là duy nhất.
- **Metric grain:** bạn muốn phân tích theo cơ hội, đơn, dòng hàng, hóa đơn, khách hay tháng?
- **Reporting grain:** các chiều cuối cùng được GROUP BY, ví dụ `month × sales_channel`.

Một bảng nguồn có grain **dòng hàng** có thể được **tổng hợp lên đơn** hoặc lên tháng; nhưng không thể đơn giản lấy con số của đơn rồi lặp trên từng dòng hàng và SUM trở lại như thể không có fanout.

## 3. Năm thực thể lõi cần phân biệt

| Thực thể | “Một dòng” trong bảng chuẩn | Khóa chính điển hình | Ví dụ metric |
| --- | --- | --- | --- |
| **Cơ hội bán hàng (opportunity)** | **Một cơ hội CRM** ở trạng thái tại một snapshot | `opportunity_id` | Số cơ hội mở/thắng/thua, pipeline dự kiến |
| **Đơn hàng (sales order)** | **Một đơn khách đã đặt** với trạng thái và tổng tiền của đơn | `order_id` | Số đơn, đơn hợp lệ, order value |
| **Dòng hàng (order line)** | **Một dòng dịch vụ/sản phẩm trong đơn** | `order_line_id` hoặc `(order_id,line_no)` | Số lượng, net line value, mix dịch vụ |
| **Hóa đơn (invoice header)** | **Một chứng từ hóa đơn** được phát hành theo hệ thống | `invoice_id` | Số hóa đơn, giá trị đã lập hóa đơn |
| **Dòng hóa đơn (invoice line)** | **Một dòng giá trị được xuất hóa đơn** liên quan nguồn dịch vụ | `invoice_line_id` hoặc `(invoice_id,line_no)` | Giá trị billed theo order line/product |

Thường còn một thực thể khác cần phân biệt:

| Thực thể bổ trợ | Một dòng | Khóa | Không nhầm với |
| --- | --- | --- | --- |
| **Thanh toán/thu tiền** | Một giao dịch tiền thực thu hoặc một phân bổ tiền vào hóa đơn | `payment_id` / `payment_allocation_id` | Billed amount, recognized revenue |

**Không phải mọi doanh nghiệp đều có đủ sáu bảng.** Có thể có đơn tạo trực tiếp không qua CRM, hóa đơn chưa phát hành, hay hóa đơn gộp nhiều đơn. Điều quan trọng là **định nghĩa grain tương ứng dữ liệu thật**, không cưỡng ép mô hình 1–1 vì báo cáo muốn đơn giản.

## 4. Quy trình nghiệp vụ không bảo đảm quan hệ 1–1

Một vòng đời minh họa:

~~~mermaid
flowchart TD
    A["Cơ hội bán hàng (CRM)"] -->|"0..N"| B["Đơn hàng"]
    C["Đơn trực tiếp, không từ CRM"] --> B
    B -->|"1..N"| D["Dòng hàng"]
    D -->|"0..N"| E["Dòng hóa đơn"]
    E -->|"N..1"| F["Hóa đơn"]
    F -->|"0..N"| G["Phân bổ thanh toán"]
    H["Thanh toán chung nhiều hóa đơn"] --> G
    I["Điều chỉnh, hoàn tiền, credit note"] --> F
~~~

Đây là **một thiết kế khả dĩ**, không phải chuẩn pháp lý chung cho mọi nơi. Một số hệ thống dùng bảng nối `invoice_order_allocations` thay vì để dòng hóa đơn trỏ trực tiếp tới dòng đơn; một số hóa đơn được lập từ contract/subscription thay vì order; một số khoản thu là đặt cọc chưa phải doanh thu.

### 4.1. Quan hệ và khả năng không có bản ghi đối ứng

- Một cơ hội có thể **thua hoặc còn mở**, nên chưa có đơn.
- Một cơ hội **đã thắng** có thể tạo **nhiều đơn** theo giai đoạn thực hiện.
- Một đơn có thể **không có opportunity_id** vì đơn được đặt trực tiếp.
- Một đơn có **nhiều dòng**, mỗi dòng có số lượng và chiết khấu riêng.
- Một dòng đơn có thể được **lập hóa đơn nhiều đợt**, hoặc **chưa lập hóa đơn**.
- Một hóa đơn có thể có dòng của **nhiều đơn** nếu chính sách hệ thống cho phép gộp.
- Một hóa đơn có thể được **thanh toán một phần**, nhiều lần hoặc còn nợ.

Vì vậy, **số cơ hội ≠ số đơn ≠ số dòng hàng ≠ số hóa đơn** là điều bình thường, không phải mặc định lỗi.

## 5. Phạm vi tình huống học tập và các quy ước tính tiền

Bộ số liệu giả định có:

- **5 cơ hội CRM**, gồm 3 `won`, 1 `open` và 1 `lost`.
- **5 đơn hàng**, trong đó 4 `fulfilled` và 1 `cancelled`.
- **8 dòng đơn**, trong đó 7 dòng thuộc đơn fulfilled và 1 dòng thuộc đơn cancelled.
- **5 hóa đơn issued**, có tổng **8 dòng hóa đơn**.
- **4 phân bổ thanh toán**, một phần hóa đơn còn chưa thu.

Tất cả giá dùng **VND**, không có VAT, thuế, ngoại tệ hay phí hạch toán riêng trong **bộ minh họa này**. Giá trị dòng:

\[
\boxed{
\text{line\_net}
=\text{quantity}\times\text{unit\_price}
-\text{line\_discount}.
}
\]

Đơn vị giá trong bảng có thể là **triệu VND** để dễ đọc; mã Python/R/SQL sẽ dùng **đồng VND dạng số nguyên** tránh sai số tiền khi nhân giá.

**Data snapshot minh họa:** `2026-12-01 00:00 UTC`, giả định các chứng từ và trạng thái được biết đầy đủ tại snapshot. Số `opportunity_amount` là **giá trị dự kiến của cơ hội theo CRM**, không phải booked order total. Các hóa đơn minh họa được phát hành **trước snapshot**, nhưng **không được tự coi là doanh thu đã ghi nhận theo chuẩn kế toán** chỉ vì có hóa đơn.

## 6. Bảng cơ hội bán hàng: grain một opportunity

| opportunity_id | Tình trạng tại snapshot | Giá trị dự kiến | Ngày chốt dự kiến/thực hiện |
| --- | --- | ---: | --- |
| **OP01** | `won` | **2,8 triệu VND** | 28/09/2026 |
| **OP02** | `won` | **2,0 triệu** | 20/10/2026 |
| **OP03** | `open` | **0,9 triệu** | 15/12/2026 (dự kiến) |
| **OP04** | `won` | **1,3 triệu** | 04/11/2026 |
| **OP05** | `lost` | **1,4 triệu** | 17/11/2026 |

**Phép đối soát riêng cho CRM:**

\[
\#\text{opportunities}=5,
\qquad
\#\text{won}=3,
\qquad
\#\text{open}=1,
\qquad
\#\text{lost}=1.
\]

Tổng **giá trị dự kiến của cơ hội đã thắng**:

\[
2{,}8+2{,}0+1{,}3=\boxed{6{,}1\text{ triệu VND}}.
\]

Giá trị cơ hội đang mở ở snapshot là **0,9 triệu**, không phải doanh thu. Giá trị dự kiến của toàn bộ 5 cơ hội `2{,}8+2{,}0+0{,}9+1{,}3+1{,}4=8{,}4` triệu, nhưng tổng ấy **trộn cả won/open/lost**, hiếm khi là KPI hữu ích nếu thiếu định nghĩa.

### 6.1. Tại sao “won amount” không bằng giá trị đơn?

Một cơ hội có thể dự kiến bán 2,8 triệu nhưng khách chốt các đơn có giá trị sau chiết khấu là 2,6 triệu. Đây là chênh lệch **được phép xuất hiện**:

- CRM amount là **ước tính/giá trị cam kết tại một thời điểm**;
- Order amount là **giá trị đơn hợp lệ theo order ledger**;
- Invoice amount là **giá trị lập hóa đơn**;
- Revenue recognized là **giá trị được ghi nhận theo chính sách kế toán**.

Không “sửa” order total cho bằng CRM amount hoặc làm ngược lại chỉ vì hai con số chưa trùng.

### 6.2. Snapshot state khác history

Nếu CRM lưu lịch sử `OP01` qua các trạng thái `new → qualified → proposal → won`, bảng **history** có nhiều hàng cho cùng `opportunity_id`. Nếu KPI hỏi **“số cơ hội hiện ở stage won tại snapshot”**, trước hết chọn **state mới nhất hợp lệ tính tới snapshot**, không đếm bốn hàng stage như bốn cơ hội.

Nếu KPI hỏi **“số lần chuyển từ proposal sang won”**, grain lại là **một stage transition event**, không còn là opportunity snapshot. Hai câu hỏi cần hai loại fact khác nhau.

## 7. Bảng đơn hàng: grain một order

| order_id | opportunity_id | Ngày đặt | Status | Tổng dòng theo đơn |
| --- | --- | --- | --- | ---: |
| **SO101** | OP01 | 03/10/2026 | `fulfilled` | **1,5 triệu** |
| **SO102** | OP01 | 14/10/2026 | `fulfilled` | **1,1 triệu** |
| **SO103** | OP02 | 25/10/2026 | `fulfilled` | **1,8 triệu** |
| **SO104** | OP04 | 10/11/2026 | `fulfilled` | **1,2 triệu** |
| **SO105** | *NULL* (đơn trực tiếp) | 22/11/2026 | `cancelled` | **0,7 triệu trước hủy** |

**Hai số khác nhau cần phân biệt:**

\[
\text{Tổng giá trị dòng của mọi đơn (kể cả hủy)}
=1{,}5+1{,}1+1{,}8+1{,}2+0{,}7
=\boxed{6{,}3\text{ triệu VND}},
\]

\[
\text{Tổng order value của đơn fulfilled}
=1{,}5+1{,}1+1{,}8+1{,}2
=\boxed{5{,}6\text{ triệu VND}}.
\]

Tỷ lệ đơn fulfilled tại snapshot `4/5=80\%` **chỉ mô tả tỷ lệ các đơn trong bộ dữ liệu**, không phải xác suất thắng cơ hội CRM. `OP03` vẫn đang mở, `OP05` đã thua và `SO105` không có opportunity.

### 7.1. Định nghĩa “đơn hợp lệ” trước khi tổng hợp

Ví dụ bài này chọn `status='fulfilled'` để tính **fulfilled order value**. Trong thực tế, doanh nghiệp có thể dùng:

- `placed` / `confirmed` cho **gross bookings**;
- `fulfilled` cho **net completed order value**;
- `cancelled` không vào net completed, nhưng **có thể** vào số đơn đặt và cancellation rate;
- `returned` / `refunded` cần chính sách hoàn/điều chỉnh riêng.

Một status filter hợp lý với metric này có thể **không đúng** với metric khác. Luôn báo **population + status policy**.

## 8. Bảng dòng hàng: grain một order line

| order_line_id | order_id | Item dịch vụ giả định | Qty | Unit price | Discount | Line net |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| **L101-1** | SO101 | Chuyển đồ | 1 | 1,20m | 0,20m | **1,00m** |
| **L101-2** | SO101 | Đóng gói | 2 | 0,30m | 0,10m | **0,50m** |
| **L102-1** | SO102 | Vệ sinh | 1 | 0,80m | 0 | **0,80m** |
| **L102-2** | SO102 | Thùng carton | 3 | 0,10m | 0 | **0,30m** |
| **L103-1** | SO103 | Chuyển đồ | 1 | 2,00m | 0,20m | **1,80m** |
| **L104-1** | SO104 | Lưu kho | 2 | 0,50m | 0 | **1,00m** |
| **L104-2** | SO104 | Thùng carton | 2 | 0,10m | 0 | **0,20m** |
| **L105-1** | SO105 | Đóng gói | 1 | 0,70m | 0 | **0,70m** (*đơn hủy*) |

**Mỗi dòng có đúng một ID dòng hàng; một đơn có thể xuất hiện nhiều lần theo số dòng.** Nếu dùng `(order_id,line_no)` làm khóa, `line_no` chỉ cần duy nhất **trong từng order**, không cần toàn bộ hệ thống.

### 8.1. Đối soát dòng về đơn

\[
\begin{aligned}
SO101 &: 1{,}00+0{,}50=1{,}50,\\
SO102 &: 0{,}80+0{,}30=1{,}10,\\
SO103 &: 1{,}80,\\
SO104 &: 1{,}00+0{,}20=1{,}20,\\
SO105 &: 0{,}70\quad(\text{đã hủy}).
\end{aligned}
\]

Tổng số **8 dòng hàng**, nhưng chỉ **5 đơn**. Tổng số **quantity** của 8 dòng là:

\[
1+2+1+3+1+2+2+1=\boxed{13\text{ đơn vị theo từng dòng}},
\]

và 13 **không** phải số đơn hoặc số người. Thậm chí không nên gọi 13 là “13 dịch vụ” nếu đơn vị bán khác nhau (hai tháng lưu kho, ba thùng carton, một lượt chuyển đồ). Khi cần tổng số lượng trên nhiều SKU/đơn vị, hãy giữ **đơn vị tính** và chỉ cộng những loại tương thích.

### 8.2. Cột tiền nào có thể cộng?

`line_net` đã phân bổ discount ở **grain dòng** có thể cộng lên order, sản phẩm, tháng nếu status và currency cùng scope. Nhưng `order_total` là số **header**: nếu JOIN vào từng dòng, order_total sẽ lặp theo số dòng. Không cộng cả `order_total` và `line_net` vào cùng doanh thu vì **hai biểu diễn cùng giá trị**, không phải hai nguồn thu khác nhau.

### 8.3. Trả hàng, bù trừ và ghi nhận theo thời gian

Trong dữ liệu thực, một dòng trả lại có thể nằm ở `return_lines`/`credit_note_lines` với số âm hoặc là sự kiện điều chỉnh. Đừng xóa dòng gốc và ghi đè im lặng nếu cần báo cáo **gross ordered, net orders, billed, refunded**. Dùng quy tắc restatement và snapshot đúng với mục tiêu; không đồng nhất “đơn đã fulfilled” với “sẽ không bao giờ có hoàn tiền”.

## 9. Bảng hóa đơn: grain một invoice header

| invoice_id | Ngày phát hành | Trạng thái | Giá trị net chưa thuế |
| --- | --- | --- | ---: |
| **INV01** | 06/10/2026 | `issued` | **1,0 triệu** |
| **INV02** | 16/10/2026 | `issued` | **1,1 triệu** |
| **INV03** | 02/11/2026 | `issued` | **2,3 triệu** |
| **INV04** | 12/11/2026 | `issued` | **1,0 triệu** |
| **INV05** | 18/11/2026 | `issued` | **0,2 triệu** |

**Tổng issued invoice net**:

\[
1{,}0+1{,}1+2{,}3+1{,}0+0{,}2
=\boxed{5{,}6\text{ triệu VND}}.
\]

Hóa đơn là chứng từ có `invoice_id` riêng. **Một đơn không nhất thiết có đúng một hóa đơn**, như phần sau sẽ thấy:

- `SO101` được xuất ở **INV01 và INV02**.
- `SO102` được xuất ở **INV02 và INV03**.
- **INV02** gồm các dòng từ **hai đơn** khác nhau.
- **INV03** gồm các dòng từ **SO102 và SO103**.

Ví dụ gộp nhiều đơn trong một hóa đơn là **cấu trúc phân tích giả định**; việc phát hành hóa đơn thực tế phải tuân thủ quy định và chính sách tài chính áp dụng tại địa phương.

### 9.1. Billed ≠ paid ≠ recognized

- **Issued invoice net**: tổng giá trị hóa đơn đã phát hành trong scope.
- **Paid / cash collected**: số tiền thực đã thu và phân bổ vào hóa đơn.
- **Recognized revenue**: doanh thu được ghi nhận theo nghĩa vụ thực hiện và chính sách kế toán.

Trong ví dụ, tổng giá trị hóa đơn tình cờ **bằng** tổng giá trị đơn fulfilled (cùng 5,6 triệu), nhưng **tháng phát hành khác tháng đặt** và **dòng tiền chưa thu đủ**. Đừng lấy sự bằng nhau của tổng kỳ làm chứng cứ ba loại metric đồng nghĩa.

## 10. Dòng hóa đơn và liên kết về dòng đơn

Để nối mức chi tiết, dùng `invoice_line_id` và `source_order_line_id`:

| invoice_line_id | invoice_id | source_order_line_id | Phần giá trị net được xuất hóa đơn |
| --- | --- | --- | ---: |
| **IL01** | INV01 | L101-1 | **1,00m** |
| **IL02** | INV02 | L101-2 | **0,50m** |
| **IL03** | INV02 | L102-1 | **0,60m** |
| **IL04** | INV03 | L102-1 | **0,20m** |
| **IL05** | INV03 | L102-2 | **0,30m** |
| **IL06** | INV03 | L103-1 | **1,80m** |
| **IL07** | INV04 | L104-1 | **1,00m** |
| **IL08** | INV05 | L104-2 | **0,20m** |

**Tổng tám dòng hóa đơn = 5,6 triệu**, khớp năm invoice headers và bảy order lines của đơn fulfilled.

### 10.1. Một dòng đơn có thể chia thành hai dòng hóa đơn

`L102-1` (dịch vụ vệ sinh) có `line_net=0,8` triệu, được xuất:

\[
0{,}60\text{m ở INV02}
+0{,}20\text{m ở INV03}
=\boxed{0{,}80\text{m}}.
\]

Do đó:

- `order_line_id=L102-1` xuất hiện **một lần** ở `order_lines`;
- `source_order_line_id=L102-1` xuất hiện **hai lần** ở `invoice_lines`;
- Một `order_line_id` **không** là khóa duy nhất của `invoice_lines`.

### 10.2. Một hóa đơn có thể chứa dòng từ hai đơn

`INV02`:

\[
0{,}50\text{m từ SO101}
+0{,}60\text{m từ SO102}
=1{,}10\text{m}.
\]

`INV03`:

\[
0{,}20\text{m}+0{,}30\text{m từ SO102}
+1{,}80\text{m từ SO103}
=2{,}30\text{m}.
\]

Nếu chỉ có `invoice_header.order_id` một cột và giả định `invoice_id\to order_id` duy nhất, **không biểu diễn được** hai hóa đơn này mà không mất thông tin hoặc bịa một đơn nguồn. Cần **invoice_lines có source line** hoặc bảng **invoice_order_line_allocations** có khóa và giá trị phân bổ.

### 10.3. Vì sao không lấy SUM(invoice total) sau JOIN invoice lines?

`INV03` có **3 dòng hóa đơn**. Nếu JOIN header vào lines rồi cộng `invoice_header.invoice_net`, giá trị 2,3m sẽ bị tính **3 lần = 6,9m** chỉ riêng invoice này.

Tổng sai do fanout nếu JOIN cả năm hóa đơn xuống tám dòng:

\[
1{,}0\times1+1{,}1\times2+2{,}3\times3
+1{,}0\times1+0{,}2\times1
=\boxed{11{,}3\text{ triệu VND}},
\]

thay vì tổng header thực **5,6 triệu**.

## 11. Bảng thanh toán: một thực thể thứ sáu, không đồng nghĩa hóa đơn

Trong bộ học tập, giả sử có bốn khoản **đã thu và phân bổ đúng một hóa đơn mỗi khoản**:

| payment_allocation_id | invoice_id | Số tiền thu/phân bổ |
| --- | --- | ---: |
| **PA01** | INV01 | **1,00m** |
| **PA02** | INV02 | **0,80m** |
| **PA03** | INV03 | **2,30m** |
| **PA04** | INV04 | **1,00m** |

Tổng đã thu:

\[
1{,}0+0{,}8+2{,}3+1{,}0
=\boxed{5{,}1\text{ triệu VND}}.
\]

Tổng còn phải thu trong ví dụ:

\[
5{,}6-5{,}1
=\boxed{0{,}5\text{ triệu VND}},
\]

gồm **INV02 còn 0,3m** và **INV05 còn 0,2m**. Đây là **gross open amount theo phạm vi minh họa**, giả định không có credit note/đặt cọc/withholding khác.

### 11.1. Một khoản thanh toán có thể gắn nhiều hóa đơn

Trong hệ thống thật, một `payment_id` có thể được chia cho nhiều hóa đơn, và một hóa đơn có thể được thu nhiều lần. Cách chuẩn là:

- `payments`: một dòng/giao dịch tiền;
- `payment_allocations`: một dòng/phần tiền được gán cho một hóa đơn, khóa `allocation_id`;
- kiểm tra `SUM(allocation_amount)≤received_amount` theo currency/credit policy, phần chưa phân bổ/đặt cọc phải có trạng thái riêng.

Không JOIN raw `payments` vào raw `invoice_lines` rồi SUM một cách trực tiếp, vì một invoice nhiều lines và nhiều payment allocations có thể tạo **tích số dòng**.

## 12. Bản đồ cardinality và khóa định danh

| Quan hệ | Cardinality minh họa | Khóa liên kết | Kiểm tra |
| --- | --- | --- | --- |
| `opportunities → orders` | **1→0..N** | `orders.opportunity_id` | OP01 có SO101 và SO102 |
| `orders → order_lines` | **1→1..N** trong bộ này | `order_lines.order_id` | SO101 có 2 dòng |
| `order_lines → invoice_lines` | **1→0..N** | `invoice_lines.source_order_line_id` | L102-1 có 2 invoice lines |
| `invoices → invoice_lines` | **1→1..N** trong bộ này | `invoice_lines.invoice_id` | INV03 có 3 dòng |
| `invoices → payment_allocations` | **1→0..N** | `payment_allocations.invoice_id` | INV05 chưa thu |
| `orders ↔ invoices` | **N↔N** qua invoice_lines | `order_lines.order_id` và `invoice_lines.invoice_id` | SO102 ↔ INV02/INV03; INV03 ↔ SO102/SO103 |

### 12.1. Sơ đồ quan hệ mức logic

~~~mermaid
erDiagram
    OPPORTUNITIES ||--o{ ORDERS : "may_generate"
    ORDERS ||--|{ ORDER_LINES : "contains"
    ORDER_LINES ||--o{ INVOICE_LINES : "may_be_billed_as"
    INVOICES ||--|{ INVOICE_LINES : "contains"
    INVOICES ||--o{ PAYMENT_ALLOCATIONS : "settled_by"
    OPPORTUNITIES {
        string opportunity_id PK
        string stage_at_snapshot
        decimal expected_amount
    }
    ORDERS {
        string order_id PK
        string opportunity_id FK
        string status
        decimal order_total
    }
    ORDER_LINES {
        string order_line_id PK
        string order_id FK
        int quantity
        decimal line_net
    }
    INVOICE_LINES {
        string invoice_line_id PK
        string invoice_id FK
        string source_order_line_id FK
        decimal billed_net
    }
    INVOICES {
        string invoice_id PK
        date issue_date
        decimal invoice_net
    }
    PAYMENT_ALLOCATIONS {
        string allocation_id PK
        string invoice_id FK
        decimal paid_amount
    }
~~~

Vì Mermaid ER thường biểu diễn quan hệ `OPPORTUNITIES→ORDERS` bằng 1–N, cần nhớ **`orders.opportunity_id` có thể NULL** (đơn trực tiếp). Một invoice gồm nhiều orders được suy ra qua **invoice line attribution**, không nhất thiết từ một FK `invoice_header.order_id`.

### 12.2. Nếu quan hệ còn phức tạp hơn

Nếu **một dòng hóa đơn** lại bao gồm giá trị của **nhiều dòng đơn** hoặc một dòng đơn được phân bổ vào nhiều hóa đơn mà không có quan hệ 1 dòng invoice → 1 dòng order, cần thêm:

`invoice_order_line_allocations(allocation_id, invoice_line_id, order_line_id, allocated_billed_amount, currency, allocation_rule_version)`

với:

\[
\sum_{\text{allocation của invoice line}}
\text{allocated amount}
=\text{invoice line net},
\]

và các kiểm tra đối soát phù hợp ở phía order line. **Bridge có amount và khóa riêng**, không chỉ là danh sách ID, khi muốn phân bổ chính xác giá trị giữa N↔N.

## 13. Chọn đúng fact cho từng câu hỏi kinh doanh

Trước khi viết SQL, lập một **metric contract** với câu hỏi “một đơn vị được đếm/tính tiền là gì?”:

| Câu hỏi | Fact/grain xuất phát | Metric đơn vị | Điều kiện thường cần |
| --- | --- | --- | --- |
| Có bao nhiêu cơ hội được tạo trong tháng? | **Opportunity creation event** hoặc snapshot đã đủ `created_at` | `COUNT(DISTINCT opportunity_id)` | Lọc đúng ngày tạo; không nhân bởi stage history |
| Có bao nhiêu cơ hội đang mở tại thời điểm T? | **Opportunity state tại T** | Số opportunity distinct | Chọn state hiệu lực tại T, không dùng current state cho quá khứ |
| Có bao nhiêu cơ hội thắng? | **Opportunity closed transition/state** | Số won opportunity | Định nghĩa kỳ theo `closed_at` và closed denominator |
| Bao nhiêu đơn được đặt/hoàn tất? | **Order header** | Số `order_id` | `status`, `ordered_at`/`fulfilled_at` theo mục tiêu |
| Average order value (AOV)? | **Order header đã kiểm toán** | `SUM(order_net)/COUNT(order_id)` | Đơn eligible, không cộng dòng nhiều lần |
| Bao nhiêu thùng carton đã bán? | **Order line** | `SUM(quantity)` cho item tương ứng | Cùng đơn vị hàng, lọc status đơn |
| Net booked value theo sản phẩm? | **Order line** | `SUM(line_net)` | Chiết khấu line/header đã phân bổ nhất quán |
| Bao nhiêu hóa đơn issued? | **Invoice header** | `COUNT(invoice_id)` | `issued_at` và doc type |
| Bao nhiêu đã lập hóa đơn cho một dịch vụ? | **Invoice line** | `SUM(billed_net)` | Mapping nguồn và credit note policy |
| Bao nhiêu tiền đã thu? | **Payment allocations/settlement** | `SUM(allocated_paid_amount)` | Chỉ payment posted/settled, xử lý reversals |
| Còn bao nhiêu phải thu? | **Invoice + payment aggregate** | Issued net − paid/credits theo policy | Tính tại cùng snapshot và currency |
| Doanh thu được ghi nhận kỳ này? | **Revenue recognition ledger** | `SUM(recognized_revenue)` | Chính sách thực hiện nghĩa vụ và kế toán |

**Không có một bảng “sales” duy nhất đúng cho mọi câu hỏi.** Một chỉ số được gọi là “doanh thu” mà không có định nghĩa **booking, billing, recognition hay cash** thường là dấu hiệu cần làm rõ trước khi phân tích.

### 13.1. Grain của báo cáo tháng không xóa grain nguồn

Ví dụ dashboard cuối cùng có `report_month="2026-10"`. Có thể có bốn phiên bản rất khác:

- **Tháng cơ hội chốt:** won opportunities theo `closed_at`.
- **Tháng đơn hoàn tất:** fulfilled order value theo `fulfilled_at`.
- **Tháng phát hành hóa đơn:** issued invoice net theo `issued_at`.
- **Tháng tiền về:** settled payments theo `settled_at`.

Đều là “tháng 10”, nhưng dòng thời gian và mẫu số khác. Đặt tên cột như `order_fulfilled_net_vnd` và `invoice_issued_net_vnd` thay vì cả hai đều là `revenue`.

## 14. Tính các KPI cơ bản của bộ dữ liệu giả định

Từ các bảng ở mục 6–11:

| KPI và scope | Cách tính | Kết quả |
| --- | --- | ---: |
| **Số opportunities trong CRM** | `COUNT(opportunity_id)` | **5** |
| **Số won opportunities** | OP01, OP02, OP04 | **3** |
| **Số closed opportunities** | 3 won + 1 lost | **4** |
| **Observed closed win rate** | `3/4` | **75%** |
| **Open pipeline amount** | OP03 dự kiến | **0,9m** |
| **Expected value of won opp** | `2,8+2,0+1,3` | **6,1m** |
| **Số sales orders** | SO101–SO105 | **5** |
| **Số fulfilled orders** | SO101–SO104 | **4** |
| **Fulfilled order net value** | `1,5+1,1+1,8+1,2` | **5,6m** |
| **AOV của fulfilled orders** | `5,6/4` | **1,4m/đơn** |
| **Số fulfilled order lines** | 2 + 2 + 1 + 2 | **7** |
| **Tổng qty trên fulfilled lines** | `1+2+1+3+1+2+2` | **12 theo unit từng item** |
| **Số issued invoices** | INV01–INV05 | **5** |
| **Số issued invoice lines** | IL01–IL08 | **8** |
| **Issued invoice net** | `1,0+1,1+2,3+1,0+0,2` | **5,6m** |
| **Paid allocations posted** | PA01–PA04 | **5,1m** |
| **Unpaid amount trong ví dụ** | `5,6−5,1` | **0,5m** |

Đơn vị **m** trong bảng là **triệu VND**. Đây là KPI theo **snapshot chung** (trừ khi ghi khác), không có mục tiêu xây các chỉ số tài chính kế toán ngoài dữ liệu mô phỏng.

### 14.1. Tính closed win rate đúng mẫu số

`3/4=75\%` là tỷ lệ **trong các opportunity đã closed** (3 won, 1 lost) tại snapshot. Nếu chia won cho mọi cơ hội gồm cả open, `3/5=60\%` là **won share of all snapshot opportunities**, không cùng KPI.

Một số cơ hội `open` có thể được chốt sau đó, nên kết quả `3/5` ở một snapshot có thể thấp chỉ vì **chưa trưởng thành**. Muốn phân tích conversion theo thời gian phải chốt **cohort tạo cơ hội và maturity horizon**, không tùy tiện gọi hai tỷ lệ cùng là win rate.

### 14.2. AOV không phải average invoice value

\[
\mathrm{AOV}_{fulfilled}=\frac{5{,}6}{4}
=\boxed{1{,}4\text{ triệu VND/đơn}},
\]

trong khi:

\[
\mathrm{AvgIssuedInvoiceNet}
=\frac{5{,}6}{5}
=\boxed{1{,}12\text{ triệu VND/hóa đơn}}.
\]

Hai kết quả khác nhau vì **một đơn có thể được lập nhiều hóa đơn** và **một hóa đơn có thể gộp nhiều đơn**. Không dùng số hóa đơn làm mẫu số của AOV hay số order làm mẫu số average invoice value.

## 15. Khi JOIN tạo fanout: một lỗi có thể đội tiền lên gấp đôi

**Fanout** xảy ra khi một hàng ở phía 1 được lặp lại theo số bản ghi ở phía N. JOIN bản thân nó **không sai**: lỗi xảy ra khi ta **cộng một measure ở grain header** trên các hàng đã mở rộng xuống grain thấp hơn.

### 15.1. Sai ở order header → order lines

Với 4 fulfilled orders, số line từng order là **2,2,1,2**. Nếu chạy:

~~~sql
-- SAI: order_total lặp một lần cho mỗi order line.
SELECT SUM(o.order_total_vnd) AS claimed_booked_value
FROM sales_orders AS o
JOIN sales_order_lines AS l
  ON l.order_id = o.order_id
WHERE o.status = 'fulfilled';
~~~

Ta nhận **sai**:

\[
1{,}5\times2+1{,}1\times2
+1{,}8\times1+1{,}2\times2
=\boxed{9{,}4\text{ triệu VND}}.
\]

Số đúng là **5,6 triệu**. Truy vấn sai có thể vẫn trả về một con số không có lỗi cú pháp, vì vậy cần **kiểm tra cardinality và grain**.

**Cách đúng 1: tính hoàn toàn ở grain order.**

~~~sql
SELECT SUM(o.order_total_vnd) AS fulfilled_order_net_vnd
FROM sales_orders AS o
WHERE o.status = 'fulfilled';
-- 5.600.000 VND
~~~

**Cách đúng 2: tính hoàn toàn ở grain line** khi mỗi discount/charge đã được phân bổ:

~~~sql
SELECT SUM(l.line_net_vnd) AS fulfilled_order_net_vnd
FROM sales_order_lines AS l
JOIN sales_orders AS o ON o.order_id = l.order_id
WHERE o.status = 'fulfilled';
-- 5.600.000 VND: header là dimension/status, không SUM header.
~~~

### 15.2. Sai ở invoice header → invoice lines

~~~sql
-- SAI: header invoice_total được nhân bởi số invoice lines.
SELECT SUM(i.invoice_net_vnd) AS claimed_issued_net
FROM invoices AS i
JOIN invoice_lines AS il ON il.invoice_id = i.invoice_id
WHERE i.status = 'issued';
-- Bộ học tập: 11.300.000 VND (sai).
~~~

**Cách đúng**:

~~~sql
SELECT SUM(i.invoice_net_vnd) AS issued_invoice_net_vnd
FROM invoices AS i
WHERE i.status = 'issued';
-- 5.600.000 VND.
~~~

Hoặc `SUM(il.billed_net_vnd)` nếu tất cả dòng hóa đơn đúng scope, không cộng thêm một lần header.

### 15.3. Sai ở opportunity → orders → order lines

Với 3 `won` opportunities:

| Opportunity | Expected amount | Số dòng order của cơ hội | Sum sai khi JOIN rồi SUM expected amount |
| --- | ---: | ---: | ---: |
| OP01 | 2,8m | **4** | **11,2m** |
| OP02 | 2,0m | **1** | **2,0m** |
| OP04 | 1,3m | **2** | **2,6m** |
| **Tổng** | **6,1m đúng tại opp grain** | **7** | **15,8m sai** |

Một JOIN như:

~~~sql
-- SAI khi tính expected won opp amount.
SELECT SUM(opp.expected_amount_vnd)
FROM opportunities AS opp
JOIN sales_orders AS o
  ON o.opportunity_id = opp.opportunity_id
JOIN sales_order_lines AS l
  ON l.order_id = o.order_id
WHERE opp.stage_at_snapshot = 'won'
  AND o.status = 'fulfilled';
-- 15.800.000 VND thay vì 6.100.000 VND.
~~~

**Cách đúng:** `SUM(opp.expected_amount_vnd)` **từ opportunity snapshot** chỉ với won; nếu cần so với đơn, hãy tạo **hai bảng tổng riêng ở cùng dimension** rồi JOIN các tổng đã đủ điều kiện.

## 16. Tại sao `SUM(DISTINCT amount)` không phải thuốc chữa?

Một phản xạ dễ gặp khi thấy tiền bị nhân là:

~~~sql
SELECT SUM(DISTINCT o.order_total_vnd)
FROM sales_orders AS o
JOIN sales_order_lines AS l
  ON l.order_id = o.order_id;
~~~

Lệnh này **khử trùng giá trị tiền**, chứ **không khử trùng thực thể order**. Nếu hai đơn khác nhau đều có `order_total=1.200.000`, `SUM(DISTINCT order_total)` chỉ cộng 1,2 triệu **một lần**, bỏ sót một đơn thật.

### 16.1. Ví dụ độc lập về hai đơn cùng tiền

Giả sử hai order `SO-A` và `SO-B` đều có net **1 triệu VND**:

\[
\text{Tổng đúng}=1+1=2\text{ triệu},
\]

nhưng:

\[
\operatorname{SUM(DISTINCT\ order\_total)}=1\text{ triệu}.
\]

Vì vậy, **định danh `order_id`**, không phải `order_total`, mới là thứ cần giữ duy nhất ở grain đơn.

### 16.2. `COUNT(DISTINCT id)` có ích nhưng không tự sửa sum tiền

Sau JOIN order→lines, `COUNT(DISTINCT o.order_id)` vẫn có thể cho đúng **4 fulfilled orders**. Tuy nhiên `SUM(o.order_total_vnd)` vẫn sai **9,4 triệu**. Số lượng distinct và tổng tiền là **hai phép tổng hợp khác nhau**.

**Quy tắc:** muốn SUM header amount, trước hết giữ **một dòng/header ID**. Đừng cố phục hồi amount bằng distinct trên **giá trị số**.

## 17. Aggregate before join: quy tắc an toàn

Khi phải xuất một bảng gồm thông tin cơ hội, số đơn, tổng order value và total invoice billed, tốt hơn là **tổng hợp mỗi nhánh về đúng grain đích rồi mới JOIN**.

Ví dụ muốn một dòng mỗi `opportunity_id`:

~~~mermaid
flowchart LR
    A["opportunities (1/opp)"] --> D["report (1/opp)"]
    B["orders (1/order)"] --> E["GROUP BY opportunity_id"]
    E --> D
    C["invoice lines + order lines"] --> F["Phân bổ billed về 1/opp"]
    F --> D
~~~

### 17.1. Một ví dụ SQL tốt cho opportunity → orders

~~~sql
WITH orders_by_opp AS (
  SELECT
    opportunity_id,
    COUNT(*) AS fulfilled_orders,
    SUM(order_total_vnd) AS fulfilled_order_net_vnd
  FROM sales_orders
  WHERE status = 'fulfilled'
    AND opportunity_id IS NOT NULL
  GROUP BY opportunity_id
)
SELECT
  p.opportunity_id,
  p.stage_at_snapshot,
  p.expected_amount_vnd,
  COALESCE(o.fulfilled_orders, 0) AS fulfilled_orders,
  COALESCE(o.fulfilled_order_net_vnd, 0)
    AS fulfilled_order_net_vnd
FROM opportunities AS p
LEFT JOIN orders_by_opp AS o
  ON o.opportunity_id = p.opportunity_id
ORDER BY p.opportunity_id;
~~~

Mỗi bên JOIN có **tối đa một hàng cho mỗi `opportunity_id`**, nên opportunity expected amount không bị nhân. `OP03` và `OP05` vẫn xuất hiện với **0 fulfilled orders** — đây là **0 có nghĩa** theo tập dữ liệu đầy đủ ở snapshot. Nếu dữ liệu order chưa có coverage, không được tự mặc định thành zero.

### 17.2. Invoice billed theo opportunity cần đi qua bridge

Khi gắn invoice lines về cơ hội, đường đi đúng là:

`invoice_lines → order_lines → orders → opportunity_id`.

Không JOIN `invoice_headers` vào orders theo `invoice_id=order_id` hoặc dùng một cột tùy ý để “ước lượng” mối liên hệ. Nếu một invoice line có thể thuộc **nhiều order lines**, phải dùng **bảng allocation đã phê duyệt** thay vì sao chép toàn bộ invoice amount cho từng order.

## 18. Phân bổ hóa đơn về đơn: số học minh họa

Lấy từ tám `invoice_lines`:

| Order | Net order lines (fulfilled) | Billed từ invoice lines | Chưa được xuất hóa đơn trong ví dụ |
| --- | ---: | ---: | ---: |
| SO101 | 1,50m | IL01 1,00 + IL02 0,50 = **1,50m** | **0** |
| SO102 | 1,10m | IL03 0,60 + IL04 0,20 + IL05 0,30 = **1,10m** | **0** |
| SO103 | 1,80m | IL06 = **1,80m** | **0** |
| SO104 | 1,20m | IL07 1,00 + IL08 0,20 = **1,20m** | **0** |
| **Tổng** | **5,60m** | **5,60m** | **0** |

Trong bộ ví dụ, mọi dòng đơn fulfilled đã được billed đầy đủ tại snapshot. Nhưng **không được suy tất cả đều đã được thu tiền**; mục 11 còn **0,5 triệu chưa thu**.

### 18.1. Billed-to-booked coverage

Có thể định nghĩa:

\[
\text{Billed coverage}
=\frac{\text{issued billed net hợp lệ phân bổ về fulfilled order lines}}
{\text{net fulfilled order value cùng cohort và snapshot}}.
\]

Trong bộ này `5{,}6/5{,}6=100\%`. Trên dữ liệu thực, nếu có **credit notes**, tiền đặt cọc, phí không gắn order hoặc VAT, ratio có thể vượt 100% hoặc không cùng scope nếu không điều chỉnh đúng; cần ghi rõ numerator/denominator và nguyên nhân, **không ép ratio về [0,1]** mà không điều tra.

### 18.2. Đơn cancelled phải được xử lý minh bạch

`SO105` có `line_net=0,7m` nhưng status `cancelled`. Nó có thể xuất hiện trong **gross order submissions**, **cancellation funnel** hoặc một bảng số hàng bị hủy, nhưng **không góp vào fulfilled net booked value 5,6m**. Nếu có hóa đơn được lập trước khi hủy và sau đó credit, báo cáo billing cần thấy **cả invoice và credit note** để net đúng kỳ, không xóa lịch sử.

## 19. Thời gian là một chiều nghiệp vụ, không chỉ một cột ngày

Trong bộ học tập, fulfilled orders có ngày tháng:

| Metric | October 2026 | November 2026 | Tổng |
| --- | ---: | ---: | ---: |
| **Fulfilled order net theo ngày đặt đơn** | SO101+SO102+SO103 = **4,4m** | SO104 = **1,2m** | **5,6m** |
| **Issued invoice net theo ngày hóa đơn** | INV01+INV02 = **2,1m** | INV03+INV04+INV05 = **3,5m** | **5,6m** |

Tháng 10:

\[
\text{Booked}_{Oct}=4{,}4\text{m},\qquad
\text{Billed}_{Oct}=2{,}1\text{m}.
\]

Tháng 11:

\[
\text{Booked}_{Nov}=1{,}2\text{m},\qquad
\text{Billed}_{Nov}=3{,}5\text{m}.
\]

Hai chuỗi **không đồng nghĩa**. Việc issued invoice trong tháng 11 cao hơn order value tháng 11 một phần vì **INV03 tháng 11 xuất 2,3m cho các đơn SO102/SO103 được đặt trong tháng 10**.

### 19.1. “Doanh thu tháng 11” phải hỏi rõ là gì

Nếu lãnh đạo nói “doanh thu tháng 11”, trước khi viết SQL hãy xác nhận:

1. **Order bookings** tạo/hoàn tất trong tháng 11?
2. **Issued invoice net** có ngày phát hành trong tháng 11?
3. **Recognized revenue** được phân bổ tới tháng 11 theo nghĩa vụ thực hiện?
4. **Settled cash** thực thu tháng 11?

Các khoản có thể khác cả **tháng** lẫn **giá trị**. Một dashboard nên gắn tên rõ ngay ở tiêu đề: “Net fulfilled order value by order month”, không chỉ “Revenue”.

### 19.2. Event time, posting time và as-of

- `event_time`: thời điểm hành vi kinh doanh xảy ra, ví dụ đơn đặt hoặc hóa đơn phát hành.
- `posting_time`: thời điểm kế toán ghi một bút toán.
- `ingested_at`: lúc dữ liệu được đưa vào warehouse.
- `valid_from/valid_to`: thời điểm trạng thái CRM có hiệu lực.
- `data_as_of`: mốc kiến thức dùng cho lần xuất báo cáo.

Một hóa đơn phát hành ngày 31/10 nhưng ingest ngày 02/11 có thể thuộc **invoice month October** nếu event-time và completeness được xử lý đúng. Nếu dashboard từ chối late arrivals mà không nói, số tháng 10 sẽ bị thấp. Đặt **watermark, late data policy và restatement** trước khi công bố.

## 20. Opportunity pipeline và revenue không thay nhau

Một sơ đồ khái niệm:

~~~text
OPPORTUNITY          ORDER               INVOICE              PAYMENT
Tiềm năng bán    →    Giá trị đặt     →    Số tiền lập       →    Tiền thực
CRM expected          đã chốt/fulfilled   hóa đơn issued        thu/settled

      \                         Revenue recognition ledger
       \________________________ (quy tắc kế toán riêng)
~~~

Cùng một thương vụ có thể đi qua nhiều cột, nhưng **không cộng** expected opportunity + order value + invoice value + paid amount thành “tổng giá trị bán hàng”. Đó là **các phép đo ở các giai đoạn khác nhau của cùng hoạt động**, dẫn tới đếm nhiều lần một dòng giá trị.

### 20.1. Không dùng pipeline amount làm mẫu số revenue realization mặc định

Số 6,1m expected won opportunities và 5,6m fulfilled order value có thể dùng để **đối chiếu** ở tập cơ hội/đơn tương ứng, nhưng tỷ lệ `5{,}6/6{,}1≈91{,}80\%` **không tự là “revenue realization rate” kế toán**. Thông tin còn thiếu có thể gồm hoàn tiền, nghĩa vụ thực hiện, taxes, lead time và khách không thực hiện toàn bộ scope.

Nếu cần một KPI “won-to-booked conversion”, hãy đặt metric contract riêng: **đơn liên kết đúng won opp, thời gian/horizon rõ, tỷ lệ tiền hay tỷ lệ cơ hội, và xử lý opp thắng nhưng chưa giao dịch**.

## 21. Tránh chênh lệch do currency, quantity, discount và tax

### 21.1. Currency và tỷ giá

Trong ví dụ chỉ có VND. Hệ thống thật có thể có VND, USD, SGD. Không:

~~~sql
-- SAI nếu amount chứa nhiều currency.
SELECT SUM(amount) FROM sales_orders;
~~~

trừ khi đã **lọc một currency** hoặc quy đổi đúng tỷ giá/time policy:

- `transaction_currency` và `transaction_amount`.
- `reporting_currency` và `converted_amount`.
- `fx_rate_date`, nguồn tỷ giá, cách xử lý hoàn tiền.
- precision/scale và cách làm tròn có kiểm toán.

Không cộng “1.000 USD + 2.000.000 VND = 2.001.000” như một loại tiền.

### 21.2. Discount ở header và ở line

Nếu đơn có coupon **giảm 100k toàn đơn**, nhưng bảng dòng đã chứa `allocated_header_discount` tổng 100k, khi cộng `line_net` **không trừ coupon lần nữa**. Nếu chưa phân bổ, phải phân bổ theo quy tắc được chốt (theo giá trị, theo item hợp lệ, cap/rounding), rồi kiểm tra:

\[
\sum_{\text{order lines}}\text{allocated discount}
=\text{order header discount}.
\]

Giá, thuế, phụ phí vận chuyển, refund cũng phải được **phân tách hoặc phân bổ** trước khi tính net revenue theo item.

### 21.3. Tax trong hóa đơn

`invoice\_gross` có thể là `invoice\_net + tax - adjustments` theo hệ thống. Nếu KPI yêu cầu doanh thu thuần **chưa thuế**, cần dùng đúng `invoice_net` hoặc quy tắc loại thuế; đừng lấy gross là revenue nếu thuế thu hộ không thuộc doanh thu.

Quy tắc thuế và hóa đơn khác nhau theo hệ thống/pháp lý; bộ học tập **cố ý không có VAT** để tập trung vào grain. Khi dùng thật phải đối chiếu Finance/Tax policy, không sao chép giả định “không thuế” vào production.

### 21.4. Quantity có unit riêng

SO102 bán **3 thùng**, SO104 bán **2 thùng**, nên số thùng carton trong fulfilled orders là:

\[
3+2=\boxed{5\text{ thùng carton}}.
\]

Đây là metric có nghĩa vì cùng loại item/đơn vị. Ngược lại, tổng quantity “12” của mọi dòng fulfilled trộn **lượt chuyển, dịch vụ vệ sinh, thùng và đơn vị lưu kho** nên ít hữu ích để ra quyết định nếu không có quy đổi đơn vị phù hợp.

## 22. Dữ liệu trả lại, credit note và multiple versions

Thực tế giao dịch sau snapshot có thể thay đổi:

- Một đơn đã `fulfilled` nhưng có **refund**.
- Một hóa đơn `issued` sau đó có **credit note**.
- Một khoản thanh toán bị **chargeback**.
- CRM opportunity được **reopened** hoặc ghi sửa giá trị dự kiến.

Mọi điều chỉnh cần có **event/document identity**, timestamp và quy tắc đóng sổ. Hai cách hợp lý nhưng trả lời hai câu hỏi khác nhau:

1. **As originally reported:** giữ dữ liệu được biết ở snapshot lịch sử.
2. **Restated as of current knowledge:** cập nhật điều chỉnh liên quan quá khứ và ghi version.

Không âm thầm ghi đè số của tháng cũ mà không nói đó là **restatement**. Cũng không tạo một loại “net sales” cộng tất cả đơn đã đặt, trừ mọi khoản refund hiện tại mà không xác định **khoảng thời gian, đối tượng gốc và policy**.

### 22.1. Credit note không phải invoice thứ sáu “bình thường”

Nếu phát hành một credit note `-200k` cho một hóa đơn, tài liệu này có **doc_type** và số tiền âm hoặc ký hiệu điều chỉnh riêng. Khi báo “số chứng từ hóa đơn” có thể đếm nó như chứng từ; khi báo “issued invoice net” có thể tính **gross invoice issued − credits** theo policy. Không tự cộng số tiền âm vào số lượng hóa đơn mà bỏ qua phân loại.

## 23. Snapshot fact và transaction/event fact

Hai kiểu bảng hữu ích nhưng khác mục đích:

| Bảng | Grain | Câu hỏi |
| --- | --- | --- |
| `opportunity_snapshot_daily` | **opportunity_id × snapshot_date** | Tại ngày D, cơ hội đang ở stage nào, kỳ vọng bao nhiêu? |
| `opportunity_stage_events` | **stage_transition_id** | Ai/chuyển stage khi nào, stage duration? |
| `orders` | **order_id** hiện trạng hoặc versioned header | Số đơn, total, status theo policy |
| `order_status_events` | **order_status_event_id** | Đã chuyển pending→fulfilled lúc nào? |
| `invoice_issued_events` | **invoice_id/issue event** | Chứng từ nào phát hành trong kỳ? |
| `invoice_line_postings` | **invoice_line_id/posting event** | Billings theo sản phẩm/source line |
| `revenue_recognition_ledger` | **recognition_entry_id** | Revenue ghi nhận ở kỳ kế toán nào? |

Một cơ hội xuất hiện trong **31 daily snapshots** không có nghĩa “31 cơ hội được tạo trong tháng”. **Semi-additive snapshot measures** như open pipeline balance có thể cộng theo nhóm ngành/kênh **tại cùng snapshot**, nhưng **không** cộng 31 ngày như 31 giao dịch. Những event measures như số orders mới là loại có thể SUM qua ngày nếu thời gian/khóa không trùng.

### 23.1. Current state của một order không dựng lại lịch sử tự động

Nếu SO101 `fulfilled` hiện tại, không biết từ current row rằng nó ở trạng thái gì ngày 01/10, trừ khi có `valid_from`/history. Khi phân tích conversion funnel theo tháng và thời gian chuyển trạng thái, cần **event timestamp** thay vì dùng trạng thái hiện tại như “đã fulfilled ở mọi tháng”.

## 24. Python/pandas: tạo sáu bảng dữ liệu học tập đúng grain

Mã dưới đây **tự chứa**, dùng số **nguyên VND**, không đọc cơ sở dữ liệu hoặc sử dụng dữ liệu thật. Mỗi bảng được xây riêng, có khóa duy nhất và khóa ngoại rõ ràng. Các số liệu khớp mục 6–11.

~~~python
import pandas as pd
import numpy as np

opportunities = pd.DataFrame([
    ["OP01", "won",  2_800_000, "2026-09-28"],
    ["OP02", "won",  2_000_000, "2026-10-20"],
    ["OP03", "open",   900_000, "2026-12-15"],
    ["OP04", "won",  1_300_000, "2026-11-04"],
    ["OP05", "lost", 1_400_000, "2026-11-17"],
], columns=[
    "opportunity_id", "stage_at_snapshot",
    "expected_amount_vnd", "closed_or_expected_date",
])

orders = pd.DataFrame([
    ["SO101", "OP01", "2026-10-03", "fulfilled", 1_500_000],
    ["SO102", "OP01", "2026-10-14", "fulfilled", 1_100_000],
    ["SO103", "OP02", "2026-10-25", "fulfilled", 1_800_000],
    ["SO104", "OP04", "2026-11-10", "fulfilled", 1_200_000],
    ["SO105", None,   "2026-11-22", "cancelled",   700_000],
], columns=[
    "order_id", "opportunity_id",
    "ordered_at", "status", "order_total_vnd",
])

order_lines = pd.DataFrame([
    ["L101-1", "SO101", "moving",   1, 1_200_000, 200_000],
    ["L101-2", "SO101", "packing",  2,   300_000, 100_000],
    ["L102-1", "SO102", "cleaning", 1,   800_000,       0],
    ["L102-2", "SO102", "boxes",    3,   100_000,       0],
    ["L103-1", "SO103", "moving",   1, 2_000_000, 200_000],
    ["L104-1", "SO104", "storage",  2,   500_000,       0],
    ["L104-2", "SO104", "boxes",    2,   100_000,       0],
    ["L105-1", "SO105", "packing",  1,   700_000,       0],
], columns=[
    "order_line_id", "order_id", "item",
    "quantity", "unit_price_vnd", "discount_vnd",
])
order_lines["line_net_vnd"] = (
    order_lines["quantity"] * order_lines["unit_price_vnd"]
    - order_lines["discount_vnd"]
)

invoices = pd.DataFrame([
    ["INV01", "2026-10-06", "issued", 1_000_000],
    ["INV02", "2026-10-16", "issued", 1_100_000],
    ["INV03", "2026-11-02", "issued", 2_300_000],
    ["INV04", "2026-11-12", "issued", 1_000_000],
    ["INV05", "2026-11-18", "issued",   200_000],
], columns=[
    "invoice_id", "issued_at", "status",
    "invoice_net_vnd",
])

invoice_lines = pd.DataFrame([
    ["IL01", "INV01", "L101-1", 1_000_000],
    ["IL02", "INV02", "L101-2",   500_000],
    ["IL03", "INV02", "L102-1",   600_000],
    ["IL04", "INV03", "L102-1",   200_000],
    ["IL05", "INV03", "L102-2",   300_000],
    ["IL06", "INV03", "L103-1", 1_800_000],
    ["IL07", "INV04", "L104-1", 1_000_000],
    ["IL08", "INV05", "L104-2",   200_000],
], columns=[
    "invoice_line_id", "invoice_id",
    "source_order_line_id", "billed_net_vnd",
])

payment_allocations = pd.DataFrame([
    ["PA01", "INV01", 1_000_000],
    ["PA02", "INV02",   800_000],
    ["PA03", "INV03", 2_300_000],
    ["PA04", "INV04", 1_000_000],
], columns=[
    "allocation_id", "invoice_id", "paid_vnd",
])

assert len(opportunities) == 5
assert len(orders) == 5
assert len(order_lines) == 8
assert len(invoices) == 5
assert len(invoice_lines) == 8
assert len(payment_allocations) == 4

for frame, id_column in [
    (opportunities, "opportunity_id"),
    (orders, "order_id"),
    (order_lines, "order_line_id"),
    (invoices, "invoice_id"),
    (invoice_lines, "invoice_line_id"),
    (payment_allocations, "allocation_id"),
]:
    assert frame[id_column].notna().all()
    assert frame[id_column].is_unique

assert orders.loc[
    orders["opportunity_id"].notna(), "opportunity_id"
].isin(opportunities["opportunity_id"]).all()
assert order_lines["order_id"].isin(orders["order_id"]).all()
assert invoice_lines["invoice_id"].isin(invoices["invoice_id"]).all()
assert invoice_lines["source_order_line_id"].isin(
    order_lines["order_line_id"]
).all()
assert payment_allocations["invoice_id"].isin(
    invoices["invoice_id"]
).all()
assert (order_lines["quantity"] > 0).all()
assert (order_lines["discount_vnd"] >= 0).all()
assert (order_lines["line_net_vnd"] >= 0).all()

print("Six fact-like tables:",
      [len(x) for x in [
          opportunities, orders, order_lines,
          invoices, invoice_lines, payment_allocations
      ]])
~~~

### 24.1. Đừng dùng `reset_index()` làm khóa nghiệp vụ

`pandas` có thể tạo một chỉ số dòng từ 0 đến N−1, nhưng đó là **vị trí trong bảng tại một thời điểm**, không phải `order_id` hay `invoice_line_id` ổn định. Sau filter/sort/deduplicate, chỉ số có thể đổi. Sử dụng **ID được cấp từ hệ thống nguồn** hoặc surrogate key có quy tắc bền vững.

### 24.2. Dữ liệu giả định không tự kiểm chứng quy tắc kế toán

Các assertion ở đây kiểm tra **cấu trúc và phép tính**, không thay cho Finance/Tax QA về thời điểm ghi nhận doanh thu, chính sách hóa đơn gộp, thuế, completeness hay quyền sử dụng thông tin thật.

## 25. Python: đối soát header ↔ line theo khóa

Cần so sánh số tiền dòng với tiền header **trên đúng một dòng mỗi ID header**, không JOIN rồi SUM tiền header nhiều lần.

~~~python
# 1) Tổng order lines theo order_id.
order_line_totals = (
    order_lines.groupby("order_id", as_index=False)
    .agg(
        line_count=("order_line_id", "count"),
        line_value_vnd=("line_net_vnd", "sum"),
    )
)
order_check = orders.merge(
    order_line_totals, on="order_id",
    how="left", validate="one_to_one",
)
assert (order_check["order_total_vnd"]
        == order_check["line_value_vnd"]).all()
assert order_check["line_count"].tolist() == [2, 2, 1, 2, 1]

# 2) Tổng invoice lines theo invoice_id.
invoice_line_totals = (
    invoice_lines.groupby("invoice_id", as_index=False)
    .agg(
        invoice_line_count=("invoice_line_id", "count"),
        billed_sum_vnd=("billed_net_vnd", "sum"),
    )
)
invoice_check = invoices.merge(
    invoice_line_totals, on="invoice_id",
    how="left", validate="one_to_one",
)
assert (invoice_check["invoice_net_vnd"]
        == invoice_check["billed_sum_vnd"]).all()
assert invoice_check["invoice_line_count"].tolist() == [1, 2, 3, 1, 1]

# 3) Tổng invoiced per source order line.
billed_to_lines = (
    invoice_lines.groupby("source_order_line_id", as_index=False)
    ["billed_net_vnd"].sum()
)
line_check = order_lines.merge(
    billed_to_lines,
    left_on="order_line_id",
    right_on="source_order_line_id",
    how="left", validate="one_to_one",
)
line_check["billed_net_vnd"] = (
    line_check["billed_net_vnd"].fillna(0)
)
line_check = line_check.merge(
    orders[["order_id", "status"]],
    on="order_id", how="left", validate="many_to_one",
)

fulfilled_lines = line_check.loc[
    line_check["status"] == "fulfilled"
]
cancelled_lines = line_check.loc[
    line_check["status"] == "cancelled"
]
assert len(fulfilled_lines) == 7
assert len(cancelled_lines) == 1
assert (
    fulfilled_lines["line_net_vnd"]
    == fulfilled_lines["billed_net_vnd"]
).all()
assert (cancelled_lines["billed_net_vnd"] == 0).all()

assert orders.loc[
    orders["status"] == "fulfilled",
    "order_total_vnd",
].sum() == 5_600_000
assert order_lines["line_net_vnd"].sum() == 6_300_000
assert invoices["invoice_net_vnd"].sum() == 5_600_000
assert invoice_lines["billed_net_vnd"].sum() == 5_600_000

print("Order reconciliation:")
print(order_check.to_string(index=False))
print("Invoice reconciliation:")
print(invoice_check.to_string(index=False))
print("Source-order-line billing reconciliation:")
print(line_check.to_string(index=False))
~~~

### 25.1. Một kiểm tra chênh lệch bằng 0 chưa đủ

Kết quả tổng `SUM(invoice_lines) = SUM(invoice_headers)` vẫn có thể che lỗi **một invoice bị thừa 100k và một invoice khác thiếu 100k**. Vì vậy nên so **mỗi invoice_id**, không chỉ tổng toàn hệ thống. Tương tự đối soát từng order và từng source order line.

### 25.2. Billed bằng line net trong ví dụ không phải quy tắc chung

Trong bộ học tập, tất cả dòng fulfilled đã được xuất hóa đơn đủ **tại snapshot**. Dữ liệu thật có thể có partial billing, prepayment, hợp đồng trả theo mốc, write-offs, invoice fee, tax hoặc credit notes. Khi ấy `line_net−billed` có thể khác 0 hợp lý; dashboard cần **phân loại chênh lệch có nguyên nhân**, không tự sửa về 0.

## 26. Python: chủ động minh họa JOIN fanout và cách sửa

Mỗi ví dụ dưới đây tạo một `JOIN` hợp lệ về cú pháp rồi tính sai một cột header, để người học nhìn ra lỗi grain:

~~~python
# Order header JOIN order lines (chỉ fulfilled).
fulfilled_orders = orders.loc[
    orders["status"] == "fulfilled"
].copy()
order_join_lines = fulfilled_orders.merge(
    order_lines, on="order_id",
    how="inner", validate="one_to_many",
)
assert len(order_join_lines) == 7
wrong_order_sum = order_join_lines["order_total_vnd"].sum()
correct_order_sum = fulfilled_orders["order_total_vnd"].sum()
assert wrong_order_sum == 9_400_000
assert correct_order_sum == 5_600_000

# Invoice header JOIN invoice lines.
invoice_join_lines = invoices.merge(
    invoice_lines, on="invoice_id",
    how="inner", validate="one_to_many",
)
assert len(invoice_join_lines) == 8
wrong_invoice_sum = invoice_join_lines["invoice_net_vnd"].sum()
correct_invoice_sum = invoices["invoice_net_vnd"].sum()
assert wrong_invoice_sum == 11_300_000
assert correct_invoice_sum == 5_600_000

# Opportunities JOIN fulfilled orders JOIN lines.
won_opps = opportunities.loc[
    opportunities["stage_at_snapshot"] == "won"
].copy()
opp_to_order = won_opps.merge(
    fulfilled_orders, on="opportunity_id",
    how="inner", validate="one_to_many",
)
opp_to_line = opp_to_order.merge(
    order_lines, on="order_id",
    how="inner", validate="one_to_many",
)
assert len(opp_to_line) == 7
wrong_won_expected = opp_to_line["expected_amount_vnd"].sum()
correct_won_expected = won_opps["expected_amount_vnd"].sum()
assert wrong_won_expected == 15_800_000
assert correct_won_expected == 6_100_000

# DISTINCT số ID khác SUM(DISTINCT tiền).
assert order_join_lines["order_id"].nunique() == 4
assert invoice_join_lines["invoice_id"].nunique() == 5

print("Wrong order header SUM after line JOIN:", wrong_order_sum)
print("Correct order header SUM:", correct_order_sum)
print("Wrong invoice header SUM:", wrong_invoice_sum)
print("Correct invoice header SUM:", correct_invoice_sum)
print("Wrong opp expected SUM after two JOINs:", wrong_won_expected)
print("Correct opp expected SUM:", correct_won_expected)
~~~

### 26.1. `validate=...` là một kiểm tra cardinality hữu ích

`pandas.merge(validate="one_to_many")` giúp kiểm tra **left keys duy nhất, right keys có thể lặp**. Nếu vô tình có duplicate ở bảng header, phép merge có thể báo lỗi thay vì âm thầm fanout. Tuy vậy, `validate` không bảo đảm quy tắc tài chính, lựa chọn cohort hay status đúng; nó chỉ kiểm tra một đặc tính cấu trúc.

## 27. Python: tính KPI đúng từ đúng bảng

~~~python
won_expected_vnd = won_opps["expected_amount_vnd"].sum()
closed_opps = opportunities.loc[
    opportunities["stage_at_snapshot"].isin(["won", "lost"])
]
closed_win_rate = len(won_opps) / len(closed_opps)

fulfilled_order_count = len(fulfilled_orders)
fulfilled_order_net_vnd = (
    fulfilled_orders["order_total_vnd"].sum()
)
aov_vnd = fulfilled_order_net_vnd / fulfilled_order_count

issued_invoice_count = len(invoices.loc[
    invoices["status"] == "issued"
])
issued_invoice_net_vnd = invoices.loc[
    invoices["status"] == "issued",
    "invoice_net_vnd",
].sum()
average_invoice_vnd = (
    issued_invoice_net_vnd / issued_invoice_count
)

paid_vnd = payment_allocations["paid_vnd"].sum()
open_amount_vnd = issued_invoice_net_vnd - paid_vnd

assert len(opportunities) == 5
assert len(won_opps) == 3
assert len(closed_opps) == 4
assert np.isclose(closed_win_rate, 0.75)
assert won_expected_vnd == 6_100_000
assert fulfilled_order_count == 4
assert fulfilled_order_net_vnd == 5_600_000
assert aov_vnd == 1_400_000
assert issued_invoice_count == 5
assert issued_invoice_net_vnd == 5_600_000
assert average_invoice_vnd == 1_120_000
assert paid_vnd == 5_100_000
assert open_amount_vnd == 500_000

# Một metric hợp lệ ở item/qty grain.
fulfilled_line_items = order_lines.merge(
    orders[["order_id", "status"]],
    on="order_id", how="left", validate="many_to_one",
)
boxes_count = fulfilled_line_items.loc[
    (fulfilled_line_items["status"] == "fulfilled")
    & (fulfilled_line_items["item"] == "boxes"),
    "quantity",
].sum()
assert boxes_count == 5

print({
    "won_opps": len(won_opps),
    "closed_win_rate": closed_win_rate,
    "won_expected_vnd": int(won_expected_vnd),
    "fulfilled_orders": fulfilled_order_count,
    "fulfilled_order_net_vnd": int(fulfilled_order_net_vnd),
    "aov_vnd": aov_vnd,
    "issued_invoices": issued_invoice_count,
    "average_invoice_vnd": average_invoice_vnd,
    "cash_allocated_vnd": int(paid_vnd),
    "open_amount_vnd": int(open_amount_vnd),
    "fulfilled_boxes_qty": int(boxes_count),
})
~~~

### 27.1. Giới hạn của open amount = invoice − payment

Đây là số học đúng **trong bộ giả định không có credit notes, advance deposits, withholding hay write-offs**. Trong sổ thật, khoản còn phải thu có thể cần xử lý `credit_allocations`, điều chỉnh tỷ giá, overpayments và settlements. Đừng dùng một phép trừ đơn giản trên header của hai bảng raw như số AR chính thức khi chưa kiểm toán.

## 28. Python: order month và invoice month là hai trục thời gian

Các đơn fulfilled và issued invoices được GROUP BY **ngày nguồn tương ứng**:

~~~python
orders_by_month = fulfilled_orders.assign(
    order_month=lambda t: (
        pd.to_datetime(t["ordered_at"])
        .dt.to_period("M")
        .astype(str)
    )
).groupby("order_month")["order_total_vnd"].sum()

invoices_by_month = invoices.assign(
    invoice_month=lambda t: (
        pd.to_datetime(t["issued_at"])
        .dt.to_period("M")
        .astype(str)
    )
).groupby("invoice_month")["invoice_net_vnd"].sum()

assert orders_by_month.to_dict() == {
    "2026-10": 4_400_000,
    "2026-11": 1_200_000,
}
assert invoices_by_month.to_dict() == {
    "2026-10": 2_100_000,
    "2026-11": 3_500_000,
}
assert orders_by_month.sum() == invoices_by_month.sum()

comparison = (
    pd.DataFrame({
        "fulfilled_order_value_vnd": orders_by_month,
        "issued_invoice_net_vnd": invoices_by_month,
    })
    .fillna(0)
    .astype(int)
)
print(comparison)
~~~

**Điểm quan trọng:** hai chuỗi cùng tổng 5,6m trên **toàn horizon minh họa** nhưng **khác theo tháng**. Có thể xây báo cáo lịch chỉ khi chọn time basis minh bạch: order month hay invoice month. Việc dùng `pd.Period` làm tròn tháng ở đây dùng **ngày dạng YYYY-MM-DD không có timezone** đã được giả định UTC; trong dữ liệu thật hãy **chuẩn hóa timestamp về timezone hợp đồng** trước khi bucket tháng.

## 29. Python: phân bổ billed theo order và invoice

Từ `invoice_lines` nối đúng `source_order_line_id`, sau đó mới tổng hợp về order. Vì **mỗi invoice line tham chiếu đúng một source line** trong bộ học tập, billed amount không bị tự nhân.

~~~python
invoice_to_order_lines = invoice_lines.merge(
    order_lines[["order_line_id", "order_id"]],
    left_on="source_order_line_id",
    right_on="order_line_id",
    how="left", validate="many_to_one",
)
assert invoice_to_order_lines["order_id"].notna().all()

billed_by_order = (
    invoice_to_order_lines.groupby("order_id", as_index=False)
    .agg(
        billed_net_vnd=("billed_net_vnd", "sum"),
        invoice_line_count=("invoice_line_id", "count"),
        invoice_count=("invoice_id", "nunique"),
    )
)
order_billing_check = orders.merge(
    billed_by_order, on="order_id",
    how="left", validate="one_to_one",
)
order_billing_check["billed_net_vnd"] = (
    order_billing_check["billed_net_vnd"].fillna(0)
)
order_billing_check["unbilled_net_vnd"] = (
    order_billing_check["order_total_vnd"]
    - order_billing_check["billed_net_vnd"]
)

actual_billed = dict(zip(
    billed_by_order["order_id"],
    billed_by_order["billed_net_vnd"],
))
assert actual_billed == {
    "SO101": 1_500_000,
    "SO102": 1_100_000,
    "SO103": 1_800_000,
    "SO104": 1_200_000,
}
assert (
    order_billing_check.loc[
        order_billing_check["status"] == "fulfilled",
        "unbilled_net_vnd",
    ] == 0
).all()
assert order_billing_check.loc[
    order_billing_check["order_id"] == "SO105",
    "billed_net_vnd",
].iloc[0] == 0

invoice_orders = invoice_to_order_lines.groupby(
    "invoice_id"
)["order_id"].nunique()
assert invoice_orders["INV02"] == 2
assert invoice_orders["INV03"] == 2
assert int(
    billed_by_order.loc[
        billed_by_order["order_id"] == "SO102",
        "invoice_count",
    ].iloc[0]
) == 2

print(order_billing_check.to_string(index=False))
print("Distinct source orders per invoice:")
print(invoice_orders)
~~~

### 29.1. Hạn chế của phép trừ “unbilled” cho đơn hủy

`SO105` có order_total lịch sử 0,7m và billed 0 nên `unbilled=0,7m` nếu lấy **mọi** order. Nhưng đó **không phải khoản phải lập hóa đơn** vì SO105 **đã hủy**. Muốn báo **unbilled eligible order value**, phải lọc `status='fulfilled'`/eligible scope trước; không tính cancelled order vào backlog cần xuất hóa đơn.

### 29.2. Khi invoice line gộp nhiều source order lines

Mã này dựa trên ràng buộc **một invoice line → một source order line**. Nếu hệ thống có N↔N thật ở line level, phải thay phần JOIN bằng **invoice_line_allocations** với `allocated_billed_net_vnd` để cộng phần tiền **đã phân bổ**, không JOIN toàn bộ billed amount tới mọi source line rồi nhân giá trị.

## 30. Base R: tái tạo dữ liệu và định nghĩa grain

Đoạn **base R** dưới đây độc lập với Python, không cần package ngoài. Nó tái tạo số lượng, giá trị dòng, hóa đơn và phân bổ thanh toán; mọi phép kiểm tra chạy trên **bảng giả định**.

~~~r
opportunities <- data.frame(
  opportunity_id = c("OP01","OP02","OP03","OP04","OP05"),
  stage = c("won","won","open","won","lost"),
  expected_amount_vnd = c(
    2800000, 2000000, 900000, 1300000, 1400000
  ),
  stringsAsFactors = FALSE
)

orders <- data.frame(
  order_id = c("SO101","SO102","SO103","SO104","SO105"),
  opportunity_id = c("OP01","OP01","OP02","OP04", NA),
  ordered_at = c(
    "2026-10-03","2026-10-14","2026-10-25",
    "2026-11-10","2026-11-22"
  ),
  status = c(
    "fulfilled","fulfilled","fulfilled",
    "fulfilled","cancelled"
  ),
  order_total_vnd = c(
    1500000, 1100000, 1800000, 1200000, 700000
  ),
  stringsAsFactors = FALSE
)

order_lines <- data.frame(
  order_line_id = c(
    "L101-1","L101-2","L102-1","L102-2",
    "L103-1","L104-1","L104-2","L105-1"
  ),
  order_id = c(
    "SO101","SO101","SO102","SO102",
    "SO103","SO104","SO104","SO105"
  ),
  item = c(
    "moving","packing","cleaning","boxes",
    "moving","storage","boxes","packing"
  ),
  quantity = c(1,2,1,3,1,2,2,1),
  unit_price_vnd = c(
    1200000,300000,800000,100000,
    2000000,500000,100000,700000
  ),
  discount_vnd = c(
    200000,100000,0,0,200000,0,0,0
  ),
  stringsAsFactors = FALSE
)
order_lines$line_net_vnd <- (
  order_lines$quantity * order_lines$unit_price_vnd -
  order_lines$discount_vnd
)

invoices <- data.frame(
  invoice_id = c("INV01","INV02","INV03","INV04","INV05"),
  issued_at = c(
    "2026-10-06","2026-10-16","2026-11-02",
    "2026-11-12","2026-11-18"
  ),
  invoice_net_vnd = c(
    1000000,1100000,2300000,1000000,200000
  ),
  stringsAsFactors = FALSE
)

invoice_lines <- data.frame(
  invoice_line_id = paste0("IL",sprintf("%02d",1:8)),
  invoice_id = c(
    "INV01","INV02","INV02","INV03",
    "INV03","INV03","INV04","INV05"
  ),
  source_order_line_id = c(
    "L101-1","L101-2","L102-1","L102-1",
    "L102-2","L103-1","L104-1","L104-2"
  ),
  billed_net_vnd = c(
    1000000,500000,600000,200000,
    300000,1800000,1000000,200000
  ),
  stringsAsFactors = FALSE
)

payment_allocations <- data.frame(
  allocation_id = c("PA01","PA02","PA03","PA04"),
  invoice_id = c("INV01","INV02","INV03","INV04"),
  paid_vnd = c(1000000,800000,2300000,1000000),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(opportunities) == 5L,
  nrow(orders) == 5L,
  nrow(order_lines) == 8L,
  nrow(invoices) == 5L,
  nrow(invoice_lines) == 8L,
  nrow(payment_allocations) == 4L,
  !anyDuplicated(opportunities$opportunity_id),
  !anyDuplicated(orders$order_id),
  !anyDuplicated(order_lines$order_line_id),
  !anyDuplicated(invoices$invoice_id),
  !anyDuplicated(invoice_lines$invoice_line_id),
  !anyDuplicated(payment_allocations$allocation_id),
  all(order_lines$order_id %in% orders$order_id),
  all(invoice_lines$invoice_id %in% invoices$invoice_id),
  all(invoice_lines$source_order_line_id %in%
      order_lines$order_line_id)
)

print(orders)
print(order_lines)
print(invoices)
print(invoice_lines)
~~~

### 30.1. `NA` của `opportunity_id` không phải dữ liệu hỏng

SO105 được đặt **trực tiếp**, không có cơ hội CRM tương ứng. `NA` ở khóa ngoại này là **cho phép theo thiết kế**, không phải mọi trường thiếu liên kết đều phải bị loại. Khi viết báo cáo “đơn từ CRM”, lọc `opportunity_id` có nghĩa. Khi viết báo cáo “mọi đơn”, nếu dùng INNER JOIN opportunities sẽ **làm biến mất SO105** và có thể bỏ sót các đơn trực tiếp hợp lệ trong dữ liệu thật.

## 31. Base R: đối soát và tái hiện fanout

`aggregate` tạo một dòng mỗi khóa đích, `match` nối về header theo đúng ID, tránh lấy thứ tự dòng làm bằng chứng quan hệ.

~~~r
order_sum <- aggregate(
  line_net_vnd ~ order_id,
  data = order_lines, FUN = sum
)
order_expected <- orders$order_total_vnd[
  match(order_sum$order_id, orders$order_id)
]
stopifnot(
  all(order_sum$line_net_vnd == order_expected)
)

invoice_sum <- aggregate(
  billed_net_vnd ~ invoice_id,
  data = invoice_lines, FUN = sum
)
invoice_expected <- invoices$invoice_net_vnd[
  match(invoice_sum$invoice_id, invoices$invoice_id)
]
stopifnot(
  all(invoice_sum$billed_net_vnd == invoice_expected)
)

fulfilled_orders <- subset(
  orders, status == "fulfilled"
)
fulfilled_lines <- merge(
  fulfilled_orders, order_lines,
  by = "order_id", all = FALSE
)
stopifnot(
  nrow(fulfilled_orders) == 4L,
  nrow(fulfilled_lines) == 7L,
  sum(fulfilled_orders$order_total_vnd) == 5600000,
  sum(fulfilled_lines$order_total_vnd) == 9400000,
  sum(fulfilled_lines$line_net_vnd) == 5600000
)

invoice_join_lines <- merge(
  invoices, invoice_lines,
  by = "invoice_id", all = FALSE
)
stopifnot(
  nrow(invoice_join_lines) == 8L,
  sum(invoices$invoice_net_vnd) == 5600000,
  sum(invoice_join_lines$invoice_net_vnd) == 11300000,
  sum(invoice_join_lines$billed_net_vnd) == 5600000
)

won_opps <- subset(opportunities, stage == "won")
won_order <- merge(
  won_opps, fulfilled_orders,
  by = "opportunity_id", all = FALSE
)
won_order_line <- merge(
  won_order, order_lines,
  by = "order_id", all = FALSE
)
stopifnot(
  nrow(won_order_line) == 7L,
  sum(won_opps$expected_amount_vnd) == 6100000,
  sum(won_order_line$expected_amount_vnd) == 15800000
)

stopifnot(
  sum(payment_allocations$paid_vnd) == 5100000,
  sum(invoices$invoice_net_vnd) -
    sum(payment_allocations$paid_vnd) == 500000,
  sum(fulfilled_lines$quantity[
    fulfilled_lines$item == "boxes"
  ]) == 5
)

print(order_sum)
print(invoice_sum)
cat("Correct net fulfilled order:", 
    sum(fulfilled_orders$order_total_vnd), "\n")
cat("WRONG header order total after JOIN:", 
    sum(fulfilled_lines$order_total_vnd), "\n")
cat("WRONG invoice net after JOIN:", 
    sum(invoice_join_lines$invoice_net_vnd), "\n")
~~~

### 31.1. Có nên dùng R `unique()` để khử sai tiền?

Nếu lấy `unique(fulfilled_lines$order_total_vnd)` rồi SUM, nó chỉ đúng **tình cờ** khi bốn đơn có bốn tổng tiền khác nhau. Hai đơn trùng 1,2 triệu sẽ khiến phép này **khử mất một đơn thật**. Cần duy nhất theo **`order_id`**, không theo amount.

## 32. Base R: thời gian và giá trị theo tháng

~~~r
fulfilled_orders$order_month <- substr(
  fulfilled_orders$ordered_at, 1, 7
)
invoices$invoice_month <- substr(
  invoices$issued_at, 1, 7
)

ordered_by_month <- tapply(
  fulfilled_orders$order_total_vnd,
  fulfilled_orders$order_month,
  sum
)
invoiced_by_month <- tapply(
  invoices$invoice_net_vnd,
  invoices$invoice_month,
  sum
)

stopifnot(
  ordered_by_month["2026-10"] == 4400000,
  ordered_by_month["2026-11"] == 1200000,
  invoiced_by_month["2026-10"] == 2100000,
  invoiced_by_month["2026-11"] == 3500000
)
print(ordered_by_month)
print(invoiced_by_month)
~~~

`substr(YYYY-MM-DD,1,7)` chỉ là cách gom tháng đơn giản cho **ngày chuỗi định dạng ISO đã được chuẩn hóa UTC trong ví dụ**. Với datetime có timezone, daylight saving hoặc ingestion lag, phải dùng kiểu thời gian chuẩn và chính sách thời điểm, không cắt chuỗi không kiểm soát.

## 33. Một mô hình dimensional phù hợp cho dashboard doanh thu

Mô hình **star schema** có thể tách các fact theo grain:

| Fact | Grain cố định | Chiều dùng thường gặp | Measure |
| --- | --- | --- | --- |
| `fact_opportunity_snapshot` | Opportunity × snapshot date | Sales owner, stage, channel, region | Expected amount, weighted pipeline (định nghĩa rõ) |
| `fact_opportunity_stage_event` | Một stage transition | Date, stage_from, stage_to, owner | Transition count, duration |
| `fact_order` | Một order | Order date, customer, channel, status | Order net, order count |
| `fact_order_line` | Một order line | Product, order date, customer, channel | Qty, net line value |
| `fact_invoice` | Một issued invoice | Invoice issue date, legal entity, status | Invoice net, invoice count |
| `fact_invoice_line` | Một invoice line hoặc **allocation row** | Invoice date, product, source order | Billed net, billed qty nếu định nghĩa |
| `fact_payment_allocation` | Một payment-to-invoice allocation | Settlement date, method, invoice | Paid amount |
| `fact_revenue_recognition` | Một recognition ledger entry | Recognition period, obligation, product | Recognized revenue |

### 33.1. Có cần nhân bản `order_net` vào từng dòng không?

Có thể giữ `order_id` trong `fact_order_line` để liên kết khi cần, nhưng **không nên truyền `order_net` vào mọi line rồi cho người dùng SUM mặc định**. Nếu BI layer bắt buộc trình bày order-level metric cạnh product-level dimensions, có thể:

- Dựng **allocation measure** theo rule chính thức, tổng các allocated amounts bằng header.
- Giữ measure header ở fact riêng, BI engine biết **distinct/order-aware aggregation**.
- Xây bảng aggregate phù hợp từng câu hỏi thay vì một giant flat table.

### 33.2. Grain và additive/semi-additive/non-additive

| Loại | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Additive** | `line_net_vnd` trên order lines không trùng, cùng currency và scope | Có thể SUM theo các chiều hợp lệ |
| **Semi-additive** | Open pipeline balance tại một ngày snapshot; AR outstanding tại thời điểm T | Có thể SUM trên khách/kênh tại **cùng T**, không SUM các snapshot thời gian |
| **Non-additive** | Win rate, AOV, margin %, conversion rate | Tính lại từ **tử số và mẫu số** sau tổng hợp, không cộng tỷ lệ |

**Ví dụ:** AOV October = tổng giá trị đơn fulfilled October / số đơn fulfilled October. AOV November có thể khác, nhưng AOV cả hai tháng phải tính `(4,4+1,2)/(3+1)=1,4` triệu, **không** cộng AOV tháng October và November.

## 34. SQL: khóa và ràng buộc cho các bảng nguồn

Ví dụ PostgreSQL **minh họa thiết kế**, không phải DDL buộc áp dụng vào hệ thống đang chạy:

~~~sql
-- Đơn giản hóa: một loại tiền VND, chưa có tax/credit-note.
CREATE TABLE opportunities (
    opportunity_id TEXT PRIMARY KEY,
    stage_at_snapshot TEXT NOT NULL,
    expected_amount_vnd NUMERIC(18, 0) NOT NULL,
    snapshot_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE sales_orders (
    order_id TEXT PRIMARY KEY,
    opportunity_id TEXT NULL
      REFERENCES opportunities(opportunity_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    order_total_vnd NUMERIC(18, 0) NOT NULL
);

CREATE TABLE sales_order_lines (
    order_line_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES sales_orders(order_id),
    item_code TEXT NOT NULL,
    quantity NUMERIC(18, 3) NOT NULL,
    unit_price_vnd NUMERIC(18, 0) NOT NULL,
    discount_vnd NUMERIC(18, 0) NOT NULL,
    line_net_vnd NUMERIC(18, 0) NOT NULL
);

CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    issued_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    invoice_net_vnd NUMERIC(18, 0) NOT NULL
);

CREATE TABLE invoice_lines (
    invoice_line_id TEXT PRIMARY KEY,
    invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id),
    source_order_line_id TEXT NOT NULL
      REFERENCES sales_order_lines(order_line_id),
    billed_net_vnd NUMERIC(18, 0) NOT NULL
);

CREATE TABLE payment_allocations (
    allocation_id TEXT PRIMARY KEY,
    invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id),
    paid_vnd NUMERIC(18, 0) NOT NULL
);
~~~

**Cảnh báo:** DDL này cố ý không mô hình hóa đầy đủ legal entities, credit notes, tax lines, khoản ứng trước, lịch sử trạng thái, currency, idempotency, bút toán kế toán hay ownership. Một bộ khóa chính **không tự đảm bảo** mọi ràng buộc giá trị/line/header hoặc temporal integrity. Khi xây warehouse thật, nên có cả **unique, referential checks và reconciliation tests**.

### 34.1. Natural key hay surrogate key?

- `order_id` từ hệ thống đơn có thể là natural business ID trong một hệ.
- Nếu gom từ nhiều nguồn, `order_id="123"` có thể trùng giữa hai hệ; khóa ổn định có thể là `(source_system, source_order_id)` hoặc surrogate `order_sk`.
- `invoice_number` là số chứng từ hiển thị, có thể chỉ duy nhất **theo pháp nhân/kỳ/ký hiệu**, không tự là global ID. Nên tách `invoice_id` nội bộ và số hóa đơn theo quy tắc thực tế.
- Một dòng order có thể dùng `(order_id,line_no)` nếu hệ nguồn bảo đảm duy nhất; nếu line number có thể đổi sau chỉnh sửa, cần stable line ID và version.

**Không dùng tên khách, số tiền hoặc thời gian làm khóa duy nhất mặc định**: chúng có thể giống nhau hoặc thay đổi, không bảo đảm identity.

## 35. SQL: kiểm tra duplicate keys, orphan FKs và header-line reconciliation

Trong dữ liệu staging có thể chưa áp constraint; cần kiểm tra bằng truy vấn trước khi tính metric.

~~~sql
-- 1) Duplicate order IDs, kỳ vọng không hàng nào trả về.
SELECT order_id, COUNT(*) AS n
FROM sales_orders
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 2) Dòng đơn không có order header, kỳ vọng 0 hàng.
SELECT l.order_line_id, l.order_id
FROM sales_order_lines AS l
LEFT JOIN sales_orders AS o ON o.order_id = l.order_id
WHERE o.order_id IS NULL;

-- 3) Invoice lines không tìm thấy source order line.
SELECT il.invoice_line_id, il.source_order_line_id
FROM invoice_lines AS il
LEFT JOIN sales_order_lines AS l
  ON l.order_line_id = il.source_order_line_id
WHERE l.order_line_id IS NULL;

-- 4) Invoice header net không bằng tổng invoice line net.
WITH by_invoice AS (
  SELECT invoice_id, SUM(billed_net_vnd) AS lines_net
  FROM invoice_lines
  GROUP BY invoice_id
)
SELECT
  i.invoice_id, i.invoice_net_vnd,
  COALESCE(b.lines_net, 0) AS lines_net,
  i.invoice_net_vnd - COALESCE(b.lines_net, 0) AS diff
FROM invoices AS i
LEFT JOIN by_invoice AS b ON b.invoice_id = i.invoice_id
WHERE i.invoice_net_vnd <> COALESCE(b.lines_net, 0);

-- 5) Order header net không bằng tổng order line net.
WITH by_order AS (
  SELECT order_id, SUM(line_net_vnd) AS lines_net
  FROM sales_order_lines
  GROUP BY order_id
)
SELECT
  o.order_id, o.order_total_vnd,
  COALESCE(l.lines_net, 0) AS lines_net
FROM sales_orders AS o
LEFT JOIN by_order AS l ON l.order_id = o.order_id
WHERE o.order_total_vnd <> COALESCE(l.lines_net, 0);
~~~

### 35.1. Trong môi trường thật, thế nào là chênh lệch “cho phép”?

Một số order headers chứa **shipping fee, header discount, service charge, tip, tax**, hoặc biến phí ở cấp chứng từ mà bảng lines chưa phân bổ. Nếu như vậy kiểm tra `order_total=SUM(line_net)` ở trên sẽ **flag khác 0 có thể hợp lệ về mặt nghiệp vụ**. Phải định nghĩa:

\[
\text{Order header total}
=\sum\text{Line net}
+\text{Unallocated fees}
+\text{Tax}
-\text{Header adjustments},
\]

theo quy tắc thực tế, rồi mới yêu cầu reconciliation bằng 0 sau adjustments. Bộ học tập **không có phí/thuế ở header**, nên equality trực tiếp là đúng.

### 35.2. Đừng gọi lặp source line trên invoice lines là duplicate

`L102-1` có mặt ở **IL03 và IL04** vì được xuất hai đợt. Truy vấn `GROUP BY source_order_line_id HAVING COUNT(*)>1` **sẽ tìm đúng trường hợp hợp lệ** này. Khóa duy nhất cần kiểm tra ở đây là **`invoice_line_id`**, cùng tổng billed phù hợp line gốc, không đặt `UNIQUE(source_order_line_id)` trừ khi quy tắc nghiệp vụ **thật sự cấm** partial billing.

## 36. SQL: chọn fact cho KPI và tránh nhân tiền

**KPI order**:

~~~sql
SELECT
  COUNT(*) AS fulfilled_orders,
  SUM(order_total_vnd) AS fulfilled_order_net_vnd,
  SUM(order_total_vnd)/NULLIF(COUNT(*), 0) AS aov_vnd
FROM sales_orders
WHERE status = 'fulfilled';
-- 4 orders, 5.600.000 VND, AOV=1.400.000.
~~~

**KPI item quantity**:

~~~sql
SELECT
  l.item_code,
  SUM(l.quantity) AS qty,
  SUM(l.line_net_vnd) AS item_order_net_vnd
FROM sales_order_lines AS l
JOIN sales_orders AS o ON o.order_id = l.order_id
WHERE o.status = 'fulfilled'
GROUP BY l.item_code
ORDER BY l.item_code;
-- boxes có qty=5 và net=500.000 VND.
~~~

**KPI issued invoice**:

~~~sql
SELECT
  COUNT(*) AS invoices_issued,
  SUM(invoice_net_vnd) AS issued_invoice_net_vnd
FROM invoices
WHERE status = 'issued';
-- 5 invoices, 5.600.000 VND.
~~~

**KPI won CRM opportunity**:

~~~sql
SELECT
  COUNT(*) AS won_opportunities,
  SUM(expected_amount_vnd) AS expected_won_value_vnd
FROM opportunities
WHERE stage_at_snapshot = 'won';
-- 3 opp, 6.100.000 VND tại snapshot của bảng ví dụ.
~~~

### 36.1. Tính một KPI tỷ lệ nên xuất tử số và mẫu số

~~~sql
SELECT
  COUNT(*) FILTER (
    WHERE stage_at_snapshot = 'won'
  ) AS n_won,
  COUNT(*) FILTER (
    WHERE stage_at_snapshot IN ('won','lost')
  ) AS n_closed,
  COUNT(*) FILTER (
    WHERE stage_at_snapshot = 'won'
  )::numeric
  / NULLIF(
      COUNT(*) FILTER (
        WHERE stage_at_snapshot IN ('won','lost')
      ), 0
    ) AS closed_win_rate
FROM opportunities;
-- n_won=3, n_closed=4, rate=0.75.
~~~

Không lưu một con số “75%” rồi trung bình tiếp giữa các vùng/tháng. Khi tổng hợp nhiều nhóm, dùng **`SUM(n_won)/SUM(n_closed)`** theo đúng phân hoạch, không trung bình rates nếu denominator khác nhau.

## 37. SQL: phân bổ invoice amount về nguồn order line và order

Ví dụ giải đáp “Đơn nào đã được lập hóa đơn bao nhiêu?”:

~~~sql
WITH billed_by_order_line AS (
  SELECT
    source_order_line_id AS order_line_id,
    SUM(billed_net_vnd) AS billed_line_net_vnd
  FROM invoice_lines
  GROUP BY source_order_line_id
),
billed_by_order AS (
  SELECT
    l.order_id,
    SUM(COALESCE(b.billed_line_net_vnd, 0))
      AS billed_order_net_vnd
  FROM sales_order_lines AS l
  LEFT JOIN billed_by_order_line AS b
    ON b.order_line_id = l.order_line_id
  GROUP BY l.order_id
)
SELECT
  o.order_id,
  o.status,
  o.order_total_vnd,
  COALESCE(b.billed_order_net_vnd, 0)
    AS billed_order_net_vnd,
  o.order_total_vnd - COALESCE(b.billed_order_net_vnd, 0)
    AS order_minus_billed_vnd
FROM sales_orders AS o
LEFT JOIN billed_by_order AS b ON b.order_id = o.order_id
ORDER BY o.order_id;
~~~

Trong bộ học tập:

- SO101, SO102, SO103, SO104 có billed bằng order net.
- SO105 `cancelled` có billed bằng 0, nhưng `order_minus_billed=700.000` **không phải khoản bắt buộc lập hóa đơn**.

Nếu cần metric **unbilled eligible order value**, lọc **đơn fulfilled/eligible** trước khi SUM chênh lệch. Nếu cần billings theo invoice issue month, JOIN invoice headers để lấy `issued_at` **nhưng SUM `billed_net_vnd` tại invoice line**, không SUM header invoice_net sau join.

### 37.1. Chỉ cần một dòng có source order sai sẽ làm sai attribution

Nếu `IL06` đáng lẽ thuộc `L103-1` nhưng mapping nhầm sang `L101-1`:

- Tổng invoice net hệ thống vẫn **5,6 triệu**.
- Tổng order fulfilled net vẫn **5,6 triệu**.
- Nhưng billed theo order sẽ **SO101 bị cao** và **SO103 bị thiếu**.

Vì vậy kiểm tra **tổng chung bằng nhau** chưa đủ. Phải kiểm tra **từng order_line, order_id**, và quy tắc source mapping/allocations theo hệ thống nguồn.

### 37.2. Khi có partial invoicing

Một line net **800k** được lập invoice **600k + 200k** trong hai chứng từ; không được đọc hai `invoice_lines` thành **hai dịch vụ vệ sinh**. Một metric `quantity_sold` phải xuất phát từ `order_lines.quantity`; nếu muốn `quantity_billed` phải có **billed_quantity** và quy tắc prorate đã phê duyệt, không đếm số dòng hóa đơn như quantity.

## 38. SQL: hóa đơn đã thu, đang nợ và bẫy JOIN hai nhánh 1–N

Nếu JOIN đồng thời:

`invoices → invoice_lines` và `invoices → payment_allocations`,

thì với invoice có **m dòng** và **p payments**, một invoice header có thể xuất hiện **m×p** hàng. SUM invoice amount, billed line net hay paid amount trên kết quả chưa aggregate có thể sai.

**Cách an toàn:** tổng hợp từng nhánh về **một dòng/invoice**, rồi JOIN hai bảng aggregate.

~~~sql
WITH billed_by_invoice AS (
  SELECT
    invoice_id,
    SUM(billed_net_vnd) AS billed_net_vnd
  FROM invoice_lines
  GROUP BY invoice_id
),
paid_by_invoice AS (
  SELECT
    invoice_id,
    SUM(paid_vnd) AS paid_vnd
  FROM payment_allocations
  GROUP BY invoice_id
)
SELECT
  i.invoice_id,
  i.invoice_net_vnd,
  COALESCE(b.billed_net_vnd, 0) AS lines_billed_net_vnd,
  COALESCE(p.paid_vnd, 0) AS paid_vnd,
  i.invoice_net_vnd - COALESCE(p.paid_vnd, 0)
    AS unpaid_vnd
FROM invoices AS i
LEFT JOIN billed_by_invoice AS b
  ON b.invoice_id = i.invoice_id
LEFT JOIN paid_by_invoice AS p
  ON p.invoice_id = i.invoice_id
ORDER BY i.invoice_id;
~~~

Kỳ vọng:

| Invoice | Net | Paid | Chưa thu |
| --- | ---: | ---: | ---: |
| INV01 | 1,00m | 1,00m | 0 |
| INV02 | 1,10m | 0,80m | **0,30m** |
| INV03 | 2,30m | 2,30m | 0 |
| INV04 | 1,00m | 1,00m | 0 |
| INV05 | 0,20m | 0 | **0,20m** |
| **Tổng** | **5,60m** | **5,10m** | **0,50m** |

**Giới hạn:** Trên dữ liệu thật có thể có tiền chưa phân bổ, credit notes, thanh toán thất bại/reversed, trả trước, currency, VAT và write-off. Khi đó công thức AR phải theo **accounting/settlement policy** chứ không chỉ `invoice_net - paid` như ví dụ đơn giản.

## 39. SQL: hai báo cáo theo tháng độc lập, tránh trộn timeline

Thay vì một JOIN orders–invoice lines–invoices rồi `GROUP BY DATE_TRUNC(order_date)`, nên tổng hợp từng fact theo ngày đúng nghĩa:

~~~sql
WITH fulfilled_orders_by_month AS (
  SELECT
    DATE_TRUNC(
      'month', ordered_at AT TIME ZONE 'UTC'
    )::date AS month_utc,
    COUNT(*) AS fulfilled_order_count,
    SUM(order_total_vnd) AS fulfilled_order_net_vnd
  FROM sales_orders
  WHERE status = 'fulfilled'
  GROUP BY 1
),
issued_invoices_by_month AS (
  SELECT
    DATE_TRUNC(
      'month', issued_at AT TIME ZONE 'UTC'
    )::date AS month_utc,
    COUNT(*) AS issued_invoice_count,
    SUM(invoice_net_vnd) AS issued_invoice_net_vnd
  FROM invoices
  WHERE status = 'issued'
  GROUP BY 1
)
SELECT
  COALESCE(o.month_utc, i.month_utc) AS month_utc,
  COALESCE(o.fulfilled_order_count, 0)
    AS fulfilled_order_count,
  COALESCE(o.fulfilled_order_net_vnd, 0)
    AS fulfilled_order_net_vnd,
  COALESCE(i.issued_invoice_count, 0)
    AS issued_invoice_count,
  COALESCE(i.issued_invoice_net_vnd, 0)
    AS issued_invoice_net_vnd
FROM fulfilled_orders_by_month AS o
FULL OUTER JOIN issued_invoices_by_month AS i
  ON i.month_utc = o.month_utc
ORDER BY month_utc;
~~~

**Kết quả bộ học tập:**

| Tháng UTC | Fulfilled orders | Order net | Issued invoices | Invoice net |
| --- | ---: | ---: | ---: | ---: |
| **2026-10** | **3** | **4,4m** | **2** | **2,1m** |
| **2026-11** | **1** | **1,2m** | **3** | **3,5m** |

`FULL OUTER JOIN` giữa **hai bảng tháng đã tổng hợp** là hợp lệ vì mỗi bên có **tối đa một hàng/tháng**. Nếu một nguồn không có dòng tháng nhưng được xác nhận coverage đầy đủ, `COALESCE(...,0)` có nghĩa **không có giao dịch trong tháng đó**. Nếu source chưa đủ dữ liệu, phải thêm **completeness status** và không tự coi một ô NULL là 0.

### 39.1. Đặt tên metric trên báo cáo

Chọn `fulfilled_order_net_vnd` và `issued_invoice_net_vnd` thay vì cả hai cùng tên `revenue_vnd`. Tên metric là một phần của **data contract** giúp người đọc không trộn hai thời điểm khác nhau.

## 40. Khi nào cần một bảng bridge riêng?

Trong bộ ví dụ, invoice lines chứa `source_order_line_id`, đủ để phân bổ. Nhưng hệ thống có thể có **consolidated invoice line** duy nhất chứa nhiều dòng đơn, chẳng hạn:

> Invoice line C01 trị giá 900.000 VND bao gồm **600.000 từ order line A** và **300.000 từ order line B**.

Nếu gắn C01 cho cả A và B mà không có amount allocation, JOIN tạo hai bản sao **900k**, báo billed tổng **1,8 triệu** thay vì 900k.

Cách đúng có bridge:

| allocation_id | invoice_line_id | order_line_id | allocated_billed_net_vnd |
| --- | --- | --- | ---: |
| AL01 | C01 | A | **600.000** |
| AL02 | C01 | B | **300.000** |

Kiểm tra:

\[
600.000+300.000=900.000
=\text{invoice line net}.
\]

**Đây là ví dụ độc lập**, không thêm C01/AL01/AL02 vào bảng 8 invoice lines ở phần chính.

### 40.1. Thuộc tính nên có ở bridge allocation

- `allocation_id` duy nhất.
- `source_invoice_line_id`, `target_order_line_id`.
- `allocated_amount` và `currency` cùng đơn vị.
- `allocation_rule_version`, `created_at`/`valid_as_of`.
- Nguyên nhân residual/remainder nếu chưa phân bổ hết.

Phải phân biệt **bảng bridge có trọng số phân bổ tiền** với **bảng mapping chỉ nói có liên quan**. Bảng mapping không có amount **không cho phép** phân bổ invoice total chính xác theo order.

### 40.2. Phân bổ header-level charge

Nếu một hóa đơn có phụ phí cố định ở header và muốn báo billings theo product, có thể cần một allocation khác cho phụ phí. Đừng nhân toàn bộ phụ phí cho từng dòng; phải dùng quy tắc phân bổ (ví dụ theo tỷ trọng net line) có tính đến làm tròn:

\[
\sum_{\text{lines}}\text{allocated header fee}
=\text{actual header fee}.
\]

Không giả định mọi fee bắt buộc phân bổ tới item; tùy KPI và policy, giữ khoản fee ở hạng mục riêng cũng có thể hợp lý và minh bạch hơn.

## 41. Chọn grain bằng cây quyết định

~~~mermaid
flowchart TD
    A["Câu hỏi cần đo là gì?"] --> B{"Đếm / cộng thứ gì?"}
    B -->|"Tiến trình bán hàng"| C["Cơ hội CRM: opportunity hoặc stage event"]
    B -->|"Đơn / AOV / bookings"| D["Order header: một order"]
    B -->|"Mặt hàng / quantity / mix"| E["Order lines: một dòng đơn"]
    B -->|"Số hóa đơn issued"| F["Invoice header: một chứng từ"]
    B -->|"Billings theo sản phẩm / nguồn"| G["Invoice line / allocation bridge"]
    B -->|"Tiền thực thu"| H["Payment / allocation / settlement"]
    B -->|"Doanh thu theo kế toán"| I["Revenue recognition ledger"]
    C --> J["Chốt ngày, trạng thái, cohort và định nghĩa tiền"]
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Kiểm tra unique keys, cardinality và fanout"]
    K --> L["Aggregate tại grain thích hợp rồi mới JOIN"]
    L --> M["Đối soát sums/counts và diễn giải KPI"]
~~~

### 41.1. Bốn câu hỏi bắt buộc trước khi dùng data mart có sẵn

1. **Mỗi dòng là một gì?** `opportunity_id`, `order_id`, `order_line_id` hay `invoice_id`?
2. **Cột amount nào ở grain này?** Header amount được lặp hay allocated line amount thực?
3. **Quan hệ với bảng kế là bao nhiêu hàng?** 1–1, 1–N, N–N, có NULL/FK thiếu?
4. **Cùng thời điểm và cùng population chưa?** Status, currency, VAT, snapshot, source coverage?

Nếu không trả lời được bốn câu này, nên **ngưng tổng hợp tiền** cho tới khi xác minh data contract, dù JOIN chạy thành công.

## 42. Danh sách kiểm toán cuối trước khi trình báo cáo

| Kiểm toán | Kết quả kỳ vọng trong ví dụ |
| --- | --- |
| **Opportunity PK** | 5 ID duy nhất |
| **Order PK** | 5 ID duy nhất, SO105 opp NULL được phép |
| **Order line PK** | 8 ID duy nhất, các order FK đều có |
| **Invoice PK** | 5 ID duy nhất |
| **Invoice line PK** | 8 ID duy nhất, các source line FK đều có |
| **Payment allocation PK** | 4 ID duy nhất |
| **Won opp count** | 3, closed win rate 3/4=75% |
| **Won expected amount** | 6,1m, **không** là fulfilled net |
| **Fulfilled order net** | 5,6m trên 4 orders |
| **All order lines including cancelled** | 6,3m trên 8 lines |
| **Fulfilled order lines** | 7 lines, net 5,6m |
| **Order header/line reconciliation** | SO101 1,5; SO102 1,1; SO103 1,8; SO104 1,2; SO105 0,7 |
| **Invoice header/line reconciliation** | INV01 1; INV02 1,1; INV03 2,3; INV04 1; INV05 0,2 |
| **Source order line L102-1** | Billings 0,6+0,2=0,8m |
| **Invoice issued net** | 5,6m trên 5 invoices |
| **Payment allocated** | 5,1m trên 4 allocation rows |
| **Open amount trong ví dụ** | 0,5m, gồm INV02 0,3 và INV05 0,2 |
| **Sai nếu SUM order header trên 7 fulfilled lines** | 9,4m (**phải phát hiện**) |
| **Sai nếu SUM invoice header trên 8 lines** | 11,3m (**phải phát hiện**) |
| **Sai nếu SUM won amount trên opp→orders→lines** | 15,8m (**phải phát hiện**) |
| **Order month Oct / Nov** | 4,4m / 1,2m |
| **Invoice month Oct / Nov** | 2,1m / 3,5m |
| **Quantity boxes fulfilled** | 5 thùng |
| **Currency / tax scope** | VND, không VAT trong bài |
| **Invoice status và finance recognition** | Chỉ `issued`; revenue recognition phải là nguồn riêng |

**Mục đích QA** không phải ép mọi report về cùng một số: một số metric hợp lệ **đương nhiên khác** nhau vì grain, phạm vi, tháng và business meaning. QA phải giúp nhận ra **khác biệt hợp lệ** với **sai lệch do fanout/thiếu dữ liệu**.

## 43. Những lỗi thường gặp khi trộn dữ liệu bán hàng và doanh thu

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi mọi bảng chứa `amount` là “sales” | Không biết tiền thuộc CRM/order/invoice | Đặt data contract và metric grain |
| Cộng `expected_amount` sau JOIN opp→orders | CRM pipeline bị nhân | SUM tại opportunity grain |
| Cộng `order_total` sau JOIN order lines | Order net 5,6m bị thành 9,4m | SUM order header trực tiếp hoặc line net |
| Cộng `invoice_net` sau JOIN invoice lines | Invoice net 5,6m bị thành 11,3m | SUM header trực tiếp hoặc billed line net |
| Dùng `SUM(DISTINCT amount)` | Hai đơn cùng tiền bị gộp sai | Distinct entity ID trước SUM |
| Dùng `COUNT(*)` trên JOIN lines để đếm đơn | Count 7 lines thay 4 fulfilled orders | COUNT ở order grain hoặc distinct ID |
| Coi `COUNT(DISTINCT order_id)` sửa mọi số tiền | Tổng header vẫn có fanout | Aggregate-before-join |
| Cho rằng một opp đúng một order | Bỏ SO102 của OP01 hoặc nhân opp | Cardinality 1→N |
| Cho rằng một order đúng một invoice | Mất partial billing hoặc gộp | Invoice line allocation |
| Cho rằng một invoice đúng một order | INV02/INV03 có nhiều order | Mapping từ invoice lines/bridge |
| Đòi unique `source_order_line_id` trong invoice lines | Cấm partial billing hợp lệ | Unique invoice line ID; tổng theo nguồn |
| Dùng invoice issued làm cash received | Bỏ qua 0,5m chưa thu | Payment settlement fact |
| Dùng invoice issued làm recognized revenue | Lệch timing/obligation | Revenue recognition ledger |
| Đặt tất cả timestamp vào cùng `month` | Booked Oct 4,4 khác billed Oct 2,1 | Time basis rõ cho từng metric |
| Đếm cancelled order thành completed order value | Net sale bị cao 0,7m | Status policy theo metric |
| Xóa cancelled order khỏi mọi báo cáo | Không đo được cancellation funnel | Gross và net metrics riêng |
| Đếm cùng product nhiều line là nhiều đơn | Nhầm grain | Distinct order hoặc đúng line measure |
| Cộng quantity khác unit | “12 dịch vụ” không có nghĩa | Product/unit-aware aggregation |
| Trừ header discount hai lần | Net bị thấp | Discount allocation/reconciliation |
| Cộng VAT với doanh thu thuần | Overstate net revenue | Net/tax/gross rõ, Finance policy |
| Cộng nhiều currency không đổi tỷ giá | Số vô nghĩa | Common reporting currency và FX policy |
| JOIN raw payments + raw invoice lines | Fanout m×p | Aggregate từng nhánh về invoice |
| Chỉ so tổng hệ thống không so từng ID | Bù trừ sai khác giữa chứng từ | Header-to-lines QA theo ID |
| Dùng current stage để dựng lại history | Look-ahead, stage duration sai | Stage transitions/as-of snapshots |
| Gán NULL opportunity là dữ liệu lỗi | Đơn trực tiếp bị bỏ | Cho phép nullable FK theo policy |
| Dùng order total làm KPI theo item mà không phân bổ | Một order chứa nhiều SKU bị nhân | Line net hoặc allocation có sum-to-header |
| Coi CRM “won” đồng nghĩa cash/revenue | Quá lạc quan về pipeline | Theo từng bước bán/thu/recognition |
| Không ghi snapshot và late data policy | Số quá khứ đổi không giải thích | Version hóa và restatement |

## 44. Bài tập thực hành

Các bài sử dụng **bộ dữ liệu giả định 5 opportunities, 5 orders, 8 order lines, 5 invoices, 8 invoice lines và 4 payment allocations** từ mục 6–11. Những bài có cụm từ **“tình huống độc lập”** không được cộng số liệu vào bộ chính. Hãy tự giải trước khi xem đáp án phía dưới.

### Bài 1 — Khẳng định grain

Viết một câu “một dòng tương ứng...” cho **opportunities**, **sales_orders**, **sales_order_lines**, **invoices** và **invoice_lines**. Nêu khóa duy nhất phù hợp trong bộ dữ liệu.

### Bài 2 — Khi nào `COUNT(*)` sai?

Khi JOIN bốn orders fulfilled với order lines, bảng thu được có bao nhiêu hàng? Nếu viết `COUNT(*)`, đó là số đơn hay số dòng? Nên đếm đơn fulfilled theo cách nào?

### Bài 3 — Win rate theo mẫu số

Có 3 won, 1 lost, 1 open opportunity. Tính **closed win rate** và **won share trong mọi opportunity**. Vì sao không gọi hai tỷ lệ cùng một KPI?

### Bài 4 — CRM amount không phải order net

Tính tổng expected amount của **ba won opportunities**, tổng fulfilled order net của các đơn liên kết ba opportunity đó và phần chênh. Có được tuyên bố chênh là refund đã xảy ra không?

### Bài 5 — Tổng order theo status

Tính tổng `order_total` của **mọi 5 đơn** và tổng chỉ **4 fulfilled orders**. Vì sao số 0,7 triệu của SO105 vẫn có thể xuất hiện trong báo cáo funnel nhưng không trong fulfilled order value?

### Bài 6 — Tính một order line

`L101-2` có quantity 2, unit price 300.000 VND, line discount 100.000 VND. Tính `line_net`. Khi JOIN về SO101, có được cộng thêm order_total 1,5 triệu vào line_net của hai dòng SO101 không?

### Bài 7 — Đối soát một đơn có hai dòng

SO102 có vệ sinh `0,8` triệu và thùng carton `3×0,1` triệu. Tính tổng dòng và so với header. Nếu query cho 2,2 triệu khi báo booked SO102, lỗi điển hình là gì?

### Bài 8 — Số lượng thùng carton

Có bao nhiêu thùng carton được bán trong **các đơn fulfilled**, xét hai dòng `L102-2` và `L104-2`? Vì sao không gọi tổng quantity 12 của mọi dòng fulfilled là “12 thùng”?

### Bài 9 — JOIN order header xuống line

Tính số tiền sai khi `SUM(order_total)` sau JOIN fulfilled orders với lines từ các line counts `[2,2,1,2]`. Số đúng là bao nhiêu, và hai cách sửa?

### Bài 10 — JOIN invoice header xuống line

Các invoice có total `[1,0;1,1;2,3;1,0;0,2]` triệu và số line `[1,2,3,1,1]`. Tính tổng **sai** nếu SUM invoice total sau JOIN, rồi tính tổng đúng.

### Bài 11 — JOIN từ cơ hội qua hai tầng

OP01 expected 2,8m có 4 order lines, OP02 expected 2m có 1 line, OP04 expected 1,3m có 2 lines. Tính `SUM(expected_amount)` sai trên bảng JOIN và số đúng ở opportunity grain.

### Bài 12 — Vì sao `SUM(DISTINCT amount)` nguy hiểm?

**Tình huống độc lập:** hai đơn khác ID đều có tổng 1 triệu VND. Tính `SUM(DISTINCT order_total)` và số tiền thực cần báo. Chỉ rõ “distinct” đúng nên căn theo trường nào.

### Bài 13 — Một order line xuất hai đợt

`L102-1` có line net 800.000, billed ở `IL03=600.000` và `IL04=200.000`. Hỏi có bao nhiêu **order lines** gốc, bao nhiêu **invoice lines** liên kết, và tổng billed từ line này?

### Bài 14 — Một hóa đơn gộp hai đơn

`INV02` gồm `IL02` từ SO101 500.000 và `IL03` từ SO102 600.000. Tính invoice net. Nếu chỉ có một `invoice_header.order_id`, tại sao không thể thể hiện đúng quan hệ này?

### Bài 15 — Invoice INV03 và mapping nguồn

Tính INV03 từ ba lines `0,2+0,3+1,8` triệu. Nó có bao nhiêu **source orders distinct**? Đơn nào?

### Bài 16 — Order vs invoice theo tháng

Tính fulfilled order net theo **order month** tháng 10 và 11. Tính issued invoice net theo **invoice month** cùng hai tháng. Vì sao một tháng có thể lệch nhiều dù tổng hai tháng bằng nhau?

### Bài 17 — AOV và average invoice

Tổng fulfilled order net 5,6 triệu trên 4 đơn, issued invoice net 5,6 triệu trên 5 hóa đơn. Tính AOV và average issued invoice net. Hai con số có thể được dùng thay nhau không?

### Bài 18 — Thanh toán và công nợ

INV02 net 1,1 triệu và đã được phân bổ thanh toán 0,8 triệu; INV05 net 0,2 triệu chưa thu. Tính unpaid hai hóa đơn và total unpaid trên mọi invoice trong dữ liệu.

### Bài 19 — Billed, recognized và collected

Giả sử INV03 được issued trong tháng 11 nhưng theo một hợp đồng thực hiện dịch vụ vào tháng 12. Có đủ căn cứ ghi **recognized revenue 2,3 triệu trong tháng 11** chỉ vì INV03 issued không? Cần nguồn dữ liệu/định nghĩa nào?

### Bài 20 — Khóa ngoại NULL hợp lệ

SO105 không có `opportunity_id`. Nếu INNER JOIN orders với opportunities rồi đếm **mọi orders**, điều gì xảy ra? Khi nào nên lọc chỉ đơn có liên kết CRM?

### Bài 21 — Dòng hủy ảnh hưởng số tiền

SO105 `cancelled` có một line net 700.000. Nếu một báo cáo net completed bán hàng cộng mọi order lines mà không lọc status, giá trị báo bị tăng bao nhiêu so với đúng?

### Bài 22 — Invoice line và tính duy nhất

Một truy vấn phát hiện `source_order_line_id=L102-1` có hai dòng trong invoice_lines. Có phải bằng chứng duplicate không? Nên đặt unique constraint ở khóa nào?

### Bài 23 — Bridge allocation nhiều nguồn

**Tình huống độc lập:** invoice line C01 900.000 được phân bổ 600.000 cho order line A và 300.000 cho B. Nếu gắn 900.000 toàn bộ vào mỗi order line rồi SUM, sẽ báo bao nhiêu? Cách đúng là gì?

### Bài 24 — Phân biệt stage snapshot và transition

`OP01` có lịch sử `new → qualified → proposal → won`. Nếu bảng history có bốn hàng, có được báo bốn cơ hội không? Muốn tính số lần đổi stage, grain phải là gì?

### Bài 25 — Nhiều payments và invoice lines

Một invoice có **3 invoice lines** và **2 payment allocations** trong tình huống độc lập. JOIN cả hai nhánh raw vào invoice header sẽ có tối đa bao nhiêu hàng? Cách tránh nhân số tiền?

### Bài 26 — Discount ở cấp đơn

**Tình huống độc lập:** một đơn có line net trước giảm giá header là 500.000 và 300.000, coupon header 100.000; trong fact lines đã phân bổ 60.000 và 40.000. Net order đúng bao nhiêu? Có được trừ 100.000 thêm lần nữa?

### Bài 27 — Tiền tệ và thuế

Một báo cáo có 1.000 USD và 2.000.000 VND, lại cộng trực tiếp thành 2.001.000 “đồng”. Nêu hai lỗi cốt lõi liên quan currency/units và cách khắc phục; nếu invoice gross gồm VAT thì có được gọi toàn bộ là net platform revenue không?

### Bài 28 — Chọn grain cho ba câu hỏi

Chọn fact đầu vào cho: **(a)** số cơ hội won ở snapshot, **(b)** số thùng carton theo đơn fulfilled, **(c)** doanh thu ghi nhận theo nghĩa vụ thực hiện trong tháng. Nêu vì sao không dùng `invoice_lines` để trả lời cả ba.

### Bài 29 — Kiểm tra tổng khớp chưa đủ

Invoice header totals cộng đúng bằng invoice line totals toàn hệ thống. Tuy nhiên INV02 bị gán thừa 100.000 và INV03 bị gán thiếu 100.000. Tại sao kiểm tra tổng sẽ bỏ sót lỗi? Đề xuất kiểm tra với grain thích hợp.

### Bài 30 — Trình bày báo cáo quản lý

Viết **5–7 câu** nêu **N opportunities/orders/lines/invoices**, giá trị won expected, fulfilled order net, invoice issued, collected/unpaid, một ví dụ fanout và cảnh báo rằng **booked, invoiced, recognized và collected** là các chỉ số khác nhau.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** `opportunities`: **một opportunity CRM** tại snapshot, khóa `opportunity_id`. `sales_orders`: **một order**, khóa `order_id`. `sales_order_lines`: **một order line**, khóa `order_line_id` hoặc `(order_id,line_no)`. `invoices`: **một invoice header**, khóa `invoice_id`. `invoice_lines`: **một invoice line**, khóa `invoice_line_id` hoặc `(invoice_id,line_no)`. Một bảng có nhiều FK không vì vậy mà tự có nhiều grain.

**Bài 2:** Bốn fulfilled orders có `2+2+1+2=7` order lines, nên JOIN cho **7 hàng**, và `COUNT(*)=7` đếm **dòng sau JOIN**, không phải đơn. Đếm **4** từ `orders` có `status='fulfilled'`, hoặc `COUNT(DISTINCT order_id)` khi đã JOIN, với điều kiện join không làm mất đơn không có dòng hợp lệ. Để SUM tiền header, không dựa vào COUNT DISTINCT.

**Bài 3:** Closed win rate `3/(3+1)=3/4=\boxed{75\%}`. Won share của tất cả opportunity `3/5=\boxed{60\%}`. Mẫu số closed loại open; mẫu số all bao gồm open, nên hai chỉ số đo hai khái niệm khác và nhạy với độ trưởng thành của opportunity.

**Bài 4:** Won expected `2,8+2,0+1,3=\boxed{6,1\text{ triệu}}`; fulfilled orders liên kết `1,5+1,1+1,8+1,2=\boxed{5,6\text{ triệu}}`; chênh `0,5` triệu. Chưa đủ bằng chứng đó là refund; có thể là chênh dự toán, scope, discount, timing hoặc một phần thương vụ chưa được đặt. Không tự gán nguyên nhân.

**Bài 5:** Tất cả order headers `1,5+1,1+1,8+1,2+0,7=\boxed{6,3\text{ triệu}}`; chỉ fulfilled `\boxed{5,6\text{ triệu}}`. SO105 cancelled có thể dùng cho **gross order submissions, canceled orders, lost demand**, nhưng không là **fulfilled net booked value**.

**Bài 6:** `L101-2=2\times300.000-100.000=\boxed{500.000\text{ VND}}`. SO101 có hai dòng net 1,0+0,5=1,5 triệu. Cộng thêm `order_total=1,5` triệu vào hai dòng sẽ **đếm lại cùng giá trị**, không phải doanh thu mới.

**Bài 7:** SO102 `0,8+3\times0,1=\boxed{1,1\text{ triệu}}`, khớp header 1,1m. Một phép SUM header qua hai line cho `1,1\times2=2,2` triệu là lỗi **JOIN fanout**. Đúng là sum line nets hoặc sum order header ở đúng grain.

**Bài 8:** `3+2=\boxed{5\text{ thùng carton}}` trên hai order lines của đơn fulfilled. Tổng quantity 12 của mọi dòng fulfilled trộn **thùng, lượt chuyển, đóng gói, vệ sinh, lưu kho**, đơn vị không đồng nhất nên không gọi 12 thùng.

**Bài 9:** Sai `1,5\times2+1,1\times2+1,8\times1+1,2\times2=\boxed{9,4}` triệu. Đúng `1,5+1,1+1,8+1,2=\boxed{5,6}` triệu. Cách sửa **(1)** SUM `order_total` trên `sales_orders` lọc fulfilled, hoặc **(2)** SUM `line_net` ở `order_lines` đã JOIN status đơn, đảm bảo discounts/charges đúng scope.

**Bài 10:** Sai `1\times1+1,1\times2+2,3\times3+1\times1+0,2\times1=\boxed{11,3}` triệu. Đúng `1+1,1+2,3+1+0,2=\boxed{5,6}` triệu. SUM invoice headers trực tiếp hoặc SUM billed net ở 8 invoice lines, không SUM header sau join line.

**Bài 11:** Sai `2,8\times4+2,0\times1+1,3\times2=\boxed{15,8}` triệu. Đúng won expected `2,8+2,0+1,3=\boxed{6,1}` triệu ở **opportunity grain**. Opportunity amount lặp theo số order lines nếu SUM trên JOIN.

**Bài 12:** `SUM(DISTINCT order_total)` trả **1 triệu** vì chỉ có một giá trị distinct; đúng tổng hai đơn `1+1=\boxed{2\text{ triệu}}`. Phải bảo đảm duy nhất theo **`order_id`**, không theo số tiền; có thể dùng subquery một dòng/order trước khi SUM.

**Bài 13:** Có **1 order line gốc** `L102-1` và **2 invoice lines** `IL03, IL04`, tổng billed `600.000+200.000=\boxed{800.000}`. Đếm hai invoice lines là hai dịch vụ vệ sinh **sai**; muốn đếm dịch vụ gốc dùng order lines/qty.

**Bài 14:** `INV02=500.000+600.000=\boxed{1.100.000\text{ VND}}`. Nó chứa SO101 và SO102; một cột `invoice_header.order_id` chỉ chứa một order ID không thể biểu diễn **cả hai** mà mất nguồn, nên cần invoice lines chứa source line IDs hoặc bảng mapping/allocations.

**Bài 15:** `INV03=0,2+0,3+1,8=\boxed{2,3\text{ triệu}}`, có **2 source orders distinct**: SO102 và SO103. Dù có 3 invoice lines, không có 3 đơn.

**Bài 16:** Fulfilled orders theo ngày order: **October 4,4m**, **November 1,2m**. Issued invoices theo issued date: **October 2,1m**, **November 3,5m**. Tổng cả hai nguồn trên toàn horizon đều 5,6m, nhưng hóa đơn INV03 **được phát hành tháng 11 cho đơn tháng 10**, làm khác phân bố tháng.

**Bài 17:** `AOV=5,6/4=\boxed{1,4\text{ triệu/đơn}}`; average issued invoice net `5,6/5=\boxed{1,12\text{ triệu/hóa đơn}}`. Không thay nhau do **số orders và invoices khác**, một invoice có thể chứa nhiều orders/ một order nhiều invoices.

**Bài 18:** INV02 unpaid `1,1-0,8=\boxed{0,3}` triệu; INV05 unpaid `0,2-0=\boxed{0,2}` triệu; tổng unpaid `\boxed{0,5\text{ triệu}}`. Tổng đã thu `5,1` triệu trên billed `5,6` triệu trong bộ học tập.

**Bài 19:** **Không.** Hóa đơn issued tháng 11 không tự chứng minh nghĩa vụ thực hiện đã hoàn tất/được ghi nhận trong tháng 11. Cần **revenue recognition ledger, hợp đồng/obligation, fulfillment evidence, chính sách kế toán và posting date** để xác định recognized revenue đúng kỳ.

**Bài 20:** INNER JOIN opportunities sẽ **loại SO105**, nên từ 5 orders còn 4 nếu ba opportunity nguồn có mặt (và một số orders khác vẫn được giữ). Nếu câu hỏi là “**orders linked to CRM opportunities**”, lọc có liên kết là có chủ đích. Nếu câu hỏi là “**mọi orders**”, cần LEFT JOIN để giữ đơn trực tiếp và kiểm tra source coverage.

**Bài 21:** Cộng tất cả dòng kể cả cancelled cho `6,3` triệu thay vì fulfilled net `5,6` triệu, báo **cao hơn 0,7 triệu**. Cần JOIN status của order và lọc đúng population.

**Bài 22:** Không nhất thiết là duplicate. `L102-1` được xuất hóa đơn hai đợt (600k và 200k), nên hai dòng hợp lệ. `invoice_line_id` phải unique; `source_order_line_id` được phép lặp theo chính sách partial invoicing, với tổng billed reconcile đúng.

**Bài 23:** Sai nếu nhân C01 900k cho cả A và B: `900k+900k=\boxed{1,8\text{ triệu}}`. Đúng với bridge có amounts là `600k+300k=\boxed{900k}`, đối soát tổng allocated về invoice line.

**Bài 24:** Không. Bốn hàng là **các trạng thái/transition** của **một OP01**, không phải bốn cơ hội. Muốn đếm cơ hội tại snapshot: một dòng/opportunity với latest valid state. Muốn đếm đổi stage: grain là **một stage transition event**, có `transition_id` và timestamp.

**Bài 25:** Một invoice có 3 lines và 2 allocations, JOIN hai nhánh trực tiếp có thể tạo **3×2=6 hàng** cho invoice đó. Tổng riêng billed/paid **về một dòng/invoice** ở các CTE rồi mới JOIN hai bảng aggregate, hoặc dùng nguồn ledger phù hợp grain.

**Bài 26:** Net order `(500k+300k)-100k=\boxed{700.000\text{ VND}}`. Fact lines đã phân bổ 60k+40k nên tổng các net lines sau phân bổ là `440k+260k=700k`. **Không trừ 100k lần nữa**, vì như thế net còn 600k sai.

**Bài 27:** Không thể cộng số tiền khác **currency** và **đơn vị** thành một số hợp lệ; cần lưu currency code, FX conversion rate/time policy, reporting currency và rounding. Nếu `invoice_gross` có VAT/thuế thu hộ, không tự coi toàn bộ gross là **net platform revenue**; phải tách tax và theo chính sách ghi nhận của doanh nghiệp.

**Bài 28:** (a) Dùng **opportunity snapshot as-of** cho won count; (b) dùng **order_lines JOIN order status** cho qty thùng, chỉ fulfilled; (c) dùng **revenue recognition ledger** theo kỳ ghi nhận. `invoice_lines` chỉ nói về dòng hóa đơn, không biết số opportunity hiện won, không nhất thiết có quantity gốc, cũng không tự xác định recognized revenue.

**Bài 29:** Tổng hệ thống hai sai lệch `+100k` và `−100k` **bù trừ** nhau thành 0, nên kiểm tra tổng bỏ sót. Cần đối soát `SUM(invoice_lines.billed_net)` với `invoice_header.invoice_net` **theo từng `invoice_id`**, đồng thời kiểm tra phân bổ theo source order line/credit policy.

**Bài 30:** Ví dụ: “Tại snapshot học tập, có **5 cơ hội CRM** (3 won, 1 open, 1 lost), **5 đơn hàng** (4 fulfilled, 1 cancelled), **8 dòng đơn** và **5 hóa đơn issued với 8 dòng hóa đơn**. Giá trị **expected amount của ba cơ hội won là 6,1 triệu VND**, không phải tiền bán thực. Bốn đơn fulfilled tạo **5,6 triệu VND order net**, và năm hóa đơn issued có **5,6 triệu VND invoice net**, nhưng thời điểm phát sinh theo tháng khác nhau. Tiền đã được phân bổ thanh toán là **5,1 triệu**, còn **0,5 triệu** chưa thu theo giả định ví dụ. Nếu SUM `order_total` sau JOIN xuống dòng đơn, số sẽ bị nhân thành **9,4 triệu** thay vì 5,6 triệu. Vì vậy báo cáo cần giữ đúng grain, phân biệt **booked, billed, recognized và collected**, đồng thời kiểm tra từng khóa cùng chính sách trạng thái/thời điểm trước khi quyết định kinh doanh.”

</details>

## 45. Checklist xác định grain trước khi viết báo cáo

- [ ] Đã chuyển câu hỏi kinh doanh thành **một metric có đơn vị và thời gian rõ ràng**.
- [ ] Biết “**một dòng là một gì**” cho mọi bảng có liên quan.
- [ ] Đã chốt **business/surrogate primary key** và các ràng buộc duy nhất đúng grain.
- [ ] Không dùng amount, tên khách, timestamp hoặc index vị trí làm khóa business mặc định.
- [ ] Đã kiểm tra **foreign keys** có tham chiếu tồn tại hay không, biết chỗ nào **NULL được phép**.
- [ ] Đã xác định **cardinality** 1–1, 1–N, N–N của từng bước JOIN.
- [ ] Cơ hội CRM có thể **không có đơn**, một cơ hội có thể có **nhiều đơn**.
- [ ] Đơn trực tiếp có thể **không có opportunity_id**.
- [ ] Một đơn có thể có **nhiều order lines**; quantity và unit theo từng item.
- [ ] Một order line có thể có **nhiều invoice lines** do partial billing.
- [ ] Một invoice có thể bao gồm **nhiều source orders** theo chính sách hệ thống.
- [ ] Nếu N–N cần phân bổ tiền, đã có **allocation amount** và đối soát tổng.
- [ ] Một invoice có thể được thu **một phần, nhiều lần hoặc chưa thu**.
- [ ] Đã chọn đúng **fact table/grain** cho opp count, order AOV, quantity, billings, cash và recognized revenue.
- [ ] Không gọi mọi trường `amount` là “revenue”.
- [ ] Không cộng pipeline + bookings + invoice + payment như các nguồn doanh thu độc lập.
- [ ] Số tiền ở header chỉ được **SUM ở header grain** hoặc sau khi khử trùng **theo ID**.
- [ ] Không dùng `SUM(DISTINCT amount)` để sửa fanout.
- [ ] Nếu JOIN nhiều nhánh, đã **tổng hợp mỗi nhánh về cùng grain đích trước JOIN**.
- [ ] Có kiểm tra **số hàng trước/sau JOIN**, `nunique(keys)` và các ràng buộc cardinality.
- [ ] Đã đối soát **order header ↔ order lines** theo từng order.
- [ ] Đã đối soát **invoice header ↔ invoice lines** theo từng invoice.
- [ ] Đã đối soát **invoice lines ↔ source order lines** và partial allocations.
- [ ] Đã đối soát **invoice ↔ payment allocations** và các khoản chưa thu.
- [ ] Đã chốt status policy: `open/won/lost`, `placed/fulfilled/cancelled`, `draft/issued/void/credit`.
- [ ] Đã chốt **event-time basis**: created/closed/order/fulfilled/issued/recognized/settled.
- [ ] Có `data_as_of`, watermark, completeness và chính sách late-arriving/restated data.
- [ ] Không dùng current stage snapshot để tính lịch sử stage transitions không có event log.
- [ ] Đã xử lý đúng **quantity units**, discounts, taxes, refunds, charges và credit notes.
- [ ] Tiền cùng currency hoặc đã FX-convert bằng **tỷ giá và chính sách rõ ràng**.
- [ ] Đã phân biệt **additive amounts** với semi-additive balances và non-additive rates.
- [ ] `AOV`, win rate và các tỷ lệ được tính từ **tổng tử/mẫu** khi gộp chiều.
- [ ] Đã ghi rõ đơn vị VND, không VAT của **bộ giả định** và không áp nguyên xi vào dữ liệu thật.
- [ ] Có owner, metric contract, source lineage, schema/version và người phê duyệt chính sách Finance.
- [ ] Có quyền truy cập dữ liệu phù hợp; hạn chế hiển thị thông tin định danh không cần thiết.
- [ ] Báo cáo nêu **con số nào đã đối soát, con số nào chưa đủ dữ liệu để kết luận**.

## 46. Ghi nhớ

Trong phân tích **Bán hàng và doanh thu**, việc đầu tiên không phải viết `SUM(amount)`, mà là xác định **mỗi dòng trong từng bảng tương ứng đúng một thực thể hoặc một sự kiện nào**. **Opportunity** đo tiềm năng và tiến trình bán; **order** đo đơn đã đặt/hoàn tất theo status; **order line** đo item, quantity và giá trị theo sản phẩm; **invoice** đo chứng từ billed; **invoice line/bridge** phân bổ số billed theo nguồn; **payment** đo dòng tiền; còn **recognized revenue** cần ledger kế toán riêng.

Với bộ dữ liệu giả định của bài:

- **5 opportunities**, gồm **3 won**, với **expected won amount 6,1 triệu VND**.
- **5 orders**, gồm **4 fulfilled**, có **fulfilled order net 5,6 triệu** và **AOV 1,4 triệu/đơn**.
- **8 order lines**, trong đó **7 dòng** thuộc fulfilled orders.
- **5 invoices và 8 invoice lines**, tổng **issued invoice net 5,6 triệu**; SO102/INV02/INV03 minh họa các quan hệ không 1–1.
- **5,1 triệu VND đã thu/phân bổ** và **0,5 triệu còn chưa thu** theo giả định bài.
- JOIN không đúng grain sẽ báo sai **order sum 9,4 triệu**, **invoice sum 11,3 triệu** hoặc **won CRM amount 15,8 triệu** dù số gốc lần lượt là **5,6 / 5,6 / 6,1 triệu**.

Quy trình của **DATA_ANALYTICS** là **chốt câu hỏi và metric → mô tả grain từng bảng → kiểm tra keys/cardinality/status/time → chọn fact đúng → aggregate tại grain thích hợp trước JOIN → đối soát header–line–allocation → phân biệt pipeline, bookings, billings, recognized revenue và collected cash → công bố kết quả với định nghĩa và giới hạn**. Khả năng giải thích chính xác **mẫu số, mức chi tiết và thời điểm ghi nhận** đáng tin cậy hơn một con số tổng tiền lớn nhưng không thể truy vết.
