# Xác định grain dữ liệu và tránh cộng hoặc lấy trung bình sai cấp

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **grain (độ hạt/mức chi tiết)** của một bảng dữ liệu và chỉ ra khóa nhận diện một quan sát ở grain đó.
2. Phân biệt **grain dữ liệu đầu vào**, **grain của phép tính chỉ số** và **grain của báo cáo**; nhận biết lúc cần tổng hợp hoặc chuyển đổi giữa các mức này.
3. Phân loại phép đo **cộng được**, **chỉ cộng được trên một số chiều** và **không cộng trực tiếp được** để tránh cộng trùng doanh thu, người dùng, tỷ lệ và số dư.
4. Tính đúng tỷ lệ tổng hợp, trung bình có trọng số và các chỉ số theo nhóm; phát hiện lỗi nhân bản bản ghi khi JOIN.
5. Áp dụng các phép kiểm tra bằng SQL hoặc Python để bảo đảm KPI phục vụ quyết định kinh doanh có đúng mẫu số, phạm vi và mức dữ liệu.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc và dự báo, rồi đề xuất hành động có căn cứ. Một KPI có thể sai ngay ở bước tổng hợp, dù truy vấn chạy thành công và biểu đồ trông hợp lý. Vì thế, trong phần **Chỉ số và KPI**, xác định grain là một yêu cầu nền tảng trước khi viết công thức.

## 1. Grain dữ liệu là gì?

**Grain** trả lời câu hỏi: **“Mỗi dòng của bảng đại diện cho đúng một đơn vị gì?”**

Ví dụ:

| Bảng hoặc tập dữ liệu | Grain của mỗi dòng | Khóa nhận diện một dòng tại grain đó | Câu hỏi có thể trả lời trực tiếp |
| --- | --- | --- | --- |
| Sự kiện ứng dụng | Một sự kiện phát sinh | event_id | Có bao nhiêu sự kiện lỗi được ghi nhận? |
| Phiên truy cập | Một phiên truy cập | session_id | Có bao nhiêu phiên bắt đầu thanh toán? |
| Đơn hàng | Một đơn hàng | order_id | Có bao nhiêu đơn, tổng giá trị đơn hàng bao nhiêu? |
| Chi tiết đơn hàng | Một **dòng** sản phẩm trong một đơn | (order_id, line_no) | Số lượng và doanh thu theo dòng sản phẩm là bao nhiêu? |
| Ảnh chụp trạng thái khách hàng | Một khách hàng tại một ngày | (customer_id, snapshot_date) | Khách thuộc nhóm nào ở thời điểm đó? |
| KPI theo ngày và thiết bị | Một tổ hợp ngày × thiết bị | (report_date, device) | Tỷ lệ chuyển đổi mỗi thiết bị trong từng ngày là bao nhiêu? |

Khóa ở đây là **khóa logic** của một quan sát, không nhất thiết chỉ gồm một cột trong cơ sở dữ liệu. Ví dụ, một khách hàng xuất hiện nhiều lần ở bảng snapshot vì mỗi lần tương ứng một ngày khác nhau. Một mã sản phẩm có thể xuất hiện ở nhiều dòng của cùng đơn hàng nếu cách tạo đơn cho phép tách dòng; do đó (order_id, product_id) chưa chắc là khóa duy nhất. Cần dựa vào quy tắc nghiệp vụ và dữ liệu thực tế để xác nhận.

### Ba grain cần phân biệt

1. **Grain nguồn:** từng dòng ban đầu là sự kiện, đơn hàng, dòng hàng, khách hay ảnh chụp theo thời điểm?
2. **Grain đo KPI:** chỉ số được định nghĩa ở mức nào? “Có đặt hàng” theo **phiên** khác với “số đơn hàng” theo **đơn**.
3. **Grain báo cáo:** kết quả hiển thị theo ngày, tháng, thiết bị, kênh hoặc phân khúc nào?

Ba mức này có thể khác nhau, nhưng phải chuyển đổi có chủ đích. Ví dụ, dữ liệu đầu vào ở mức **sự kiện**, KPI cần đếm **số phiên có ít nhất một lần thanh toán thành công**, rồi báo cáo ở mức **ngày × thiết bị**. Khi đó phải gom các sự kiện thành phiên trước, xác định một cờ thành công cho mỗi phiên, sau đó mới cộng theo ngày và thiết bị.

~~~text
Sự kiện: nhiều dòng / phiên
       |
       | gom theo session_id, xác định cờ có đơn hàng
       v
Phiên: một dòng / session_id
       |
       | nhóm theo report_date và device
       v
Báo cáo: một dòng / ngày × thiết bị
       |
       | cộng các bộ đếm phù hợp, tính lại tỷ lệ
       v
KPI của khoảng thời gian hoặc nhóm thiết bị
~~~

Không thể suy ra grain chỉ từ số cột hay cách đặt tên bảng. Cần kiểm tra khóa, quan hệ giữa các bảng, logic sinh bản ghi và thời điểm ghi nhận.

## 2. Ví dụ cốt lõi: một đơn hàng có nhiều dòng hàng

Xét hệ thống bán hàng với **dữ liệu minh họa giả định** trong hai ngày 01–02/11/2026. Giả sử ba đơn đều hợp lệ và đã thanh toán; để đơn giản, giá trị đơn bằng tổng giá trị các dòng hàng, chưa xét thuế, giảm giá, phí vận chuyển và hoàn tiền.

**Bảng orders — grain: một dòng cho một đơn hàng**

| order_id | customer_id | order_date | order_total (VND) |
| --- | --- | --- | ---: |
| O101 | C01 | 2026-11-01 | 120.000 |
| O102 | C02 | 2026-11-01 | 300.000 |
| O103 | C01 | 2026-11-02 | 80.000 |

**Bảng order_items — grain: một dòng hàng trong một đơn**

| order_id | line_no | product_id | quantity | line_amount (VND) |
| --- | ---: | --- | ---: | ---: |
| O101 | 1 | P01 | 1 | 50.000 |
| O101 | 2 | P02 | 2 | 70.000 |
| O102 | 1 | P01 | 2 | 100.000 |
| O102 | 2 | P03 | 1 | 200.000 |
| O103 | 1 | P04 | 1 | 80.000 |

Từ hai bảng, ta có:

- **3 đơn hàng**, vì có ba order_id khác nhau.
- **2 khách hàng đặt đơn**, vì C01 và C02 là hai customer_id khác nhau.
- **5 dòng hàng**, vì mỗi (order_id, line_no) là một dòng.
- **7 sản phẩm theo số lượng**, vì 1 + 2 + 2 + 1 + 1 = 7.
- **Tổng giá trị đơn hàng 500.000 VND**, vì 120.000 + 300.000 + 80.000 = 500.000; kết quả cũng bằng tổng 5 giá trị line_amount.
- **Giá trị đơn trung bình (AOV)** là 500.000 / 3 ≈ **166.667 VND/đơn**.

Những câu hỏi trên dùng **đơn vị đếm khác nhau**. Tổng số dòng hàng không phải tổng số đơn; số lượng sản phẩm không phải số khách; số đơn không tự động bằng số phiên có mua hàng.

### 2.1. Lỗi phổ biến khi JOIN: nhân bản giá trị cấp đơn

Nếu nối bảng orders với order_items theo order_id, đơn O101 xuất hiện **hai lần** vì có hai dòng hàng; đơn O102 cũng xuất hiện hai lần. Trên kết quả JOIN có 5 dòng, cột order_total bị lặp:

| order_id | line_no | order_total (VND) | line_amount (VND) |
| --- | ---: | ---: | ---: |
| O101 | 1 | 120.000 | 50.000 |
| O101 | 2 | 120.000 | 70.000 |
| O102 | 1 | 300.000 | 100.000 |
| O102 | 2 | 300.000 | 200.000 |
| O103 | 1 | 80.000 | 80.000 |

Nếu tính **SUM(order_total)** từ bảng đã JOIN, kết quả sai:

\[
120.000+120.000+300.000+300.000+80.000
=920.000\ \text{VND}.
\]

Trong khi doanh thu giả định đúng chỉ là **500.000 VND**. Sai lệch **420.000 VND**, tức báo cáo bị thổi phồng **84% so với giá trị đúng**. Bởi mỗi dòng hàng mang theo một bản sao của giá trị toàn đơn.

Việc dùng **COUNT(DISTINCT order_id)** có thể sửa số đơn bị đếm trùng, nhưng **không sửa** được SUM(order_total). Dùng **SUM(DISTINCT order_total)** cũng không phải giải pháp: hai đơn hàng khác nhau hoàn toàn có thể có cùng giá trị và bị gộp sai.

### 2.2. Chọn bảng đúng grain để tổng hợp

Muốn tính doanh thu theo **đơn hàng**, sử dụng bảng orders tại grain một đơn:

~~~sql
-- 1 dòng = 1 đơn hàng; giả định các đơn trong ví dụ đều hợp lệ.
SELECT
    COUNT(*) AS order_count,
    COUNT(DISTINCT customer_id) AS purchasing_customers,
    SUM(order_total) AS revenue_vnd,
    AVG(order_total) AS aov_vnd
FROM orders;
~~~

Muốn tính số lượng bán theo **sản phẩm**, dùng bảng chi tiết dòng hàng:

~~~sql
-- 1 dòng = 1 (order_id, line_no).
SELECT
    product_id,
    SUM(quantity) AS units_sold,
    SUM(line_amount) AS line_revenue_vnd
FROM order_items
GROUP BY product_id;
~~~

Nếu cần thông tin từ **cả hai bảng**, có thể tổng hợp trước bảng nhiều dòng về **một dòng trên mỗi order_id** rồi mới JOIN:

~~~sql
WITH item_by_order AS (
    SELECT
        order_id,
        SUM(line_amount) AS total_from_lines
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_total,
    i.total_from_lines
FROM orders AS o
LEFT JOIN item_by_order AS i
    ON o.order_id = i.order_id;
~~~

Khi đó mỗi order_id ở orders vẫn có tối đa một hàng từ item_by_order, giúp đối soát giá trị cấp đơn. Nếu cần phân bổ chiết khấu cấp đơn cho từng dòng, phải có **quy tắc phân bổ cụ thể** và kiểm tra tổng sau phân bổ; không được tự động coi nguyên giá dòng hàng là doanh thu thuần.

**Nguyên tắc:** chọn nguồn dữ liệu mà mỗi đóng góp kinh tế được ghi nhận **đúng một lần**, hoặc chuẩn hóa bảng về grain tương thích trước khi cộng.

## 3. Chỉ số nào cộng được và chỉ số nào không?

Không phải cột số nào cũng là giá trị có thể SUM. Khả năng cộng phụ thuộc cả **bản chất chỉ số** lẫn **chiều tổng hợp**.

| Nhóm chỉ số | Ví dụ | Cộng thế nào cho đúng? |
| --- | --- | --- |
| **Cộng được (additive)** | Doanh thu từng giao dịch, số đơn không trùng, số lượng bán | Có thể cộng qua các nhóm/thời gian **không chồng lắp**, cùng định nghĩa, đơn vị và phạm vi. |
| **Cộng được trên một số chiều (semi-additive)** | Số dư tài khoản cuối ngày, tồn kho cuối ngày | Có thể cộng qua tài khoản hoặc sản phẩm **tại cùng một thời điểm**, nhưng không cộng tồn kho của nhiều ngày như doanh số. |
| **Không cộng trực tiếp (non-additive)** | Tỷ lệ chuyển đổi, AOV, tỷ lệ lỗi, tỷ lệ hoàn tiền | Cộng **tử số/mẫu số phù hợp** rồi tính lại tỷ lệ; không SUM tỷ lệ. |
| **Đếm duy nhất (distinct count)** | Số người dùng khác nhau, số khách mua trong tháng | Chỉ cộng số đếm từ các nhóm **chắc chắn không trùng đối tượng**; nếu có giao nhau, cần khử trùng tại phạm vi đích. |
| **Thống kê phân bố** | Trung vị, p95 thời gian tải trang | Thường phải tính lại từ quan sát gốc hoặc cấu trúc tổng hợp được thiết kế riêng; không lấy trung bình các p95. |

Ví dụ **số dư tài khoản**: một tài khoản có 100 triệu VND ngày 01/11 và 110 triệu VND ngày 02/11. Cộng thành 210 triệu VND **không phải** số dư của cả hai ngày. Nếu muốn số dư cuối kỳ, chọn ảnh chụp tại ngày cuối; nếu muốn số dư bình quân theo thời gian, cần quy định các thời điểm/độ dài khoảng thời gian dùng để bình quân. Với hai tài khoản khác nhau tại **cùng ngày**, tổng số dư của hai tài khoản có thể có ý nghĩa.

Ví dụ **người dùng duy nhất**: ngày 01 có 120 người dùng hoạt động, ngày 02 có 100, trong đó **60 người xuất hiện ở cả hai ngày**. Số người dùng duy nhất trong **hai ngày** là:

\[
120+100-60=160,
\]

không phải 220. Tương tự, nếu một người dùng cả điện thoại và máy tính, cộng số người dùng duy nhất của hai thiết bị sẽ đếm người đó hai lần. Tỷ lệ và số lượng “unique” luôn cần xác định **đối tượng** cùng **cửa sổ thời gian**.

### Tính chất cộng được không cứu được dữ liệu trùng

Ngay cả một phép đo vốn cộng được, như doanh thu đơn hàng, cũng cho tổng sai khi:

- Cùng một đơn bị nhân bản do JOIN một-nhiều hoặc nhiều-nhiều.
- Gộp các nhóm chồng lắp, ví dụ một đơn được gán cho hai chiến dịch mà không có quy tắc phân bổ.
- Cộng doanh thu gộp với doanh thu thuần, hoặc trộn tiền tệ và đơn vị khác nhau.
- Cộng trạng thái lịch sử với trạng thái hiện tại mà không loại sự kiện đảo/hoàn tiền theo định nghĩa KPI.

Do đó, trước khi SUM phải kiểm tra **khóa duy nhất, tính loại trừ giữa các nhóm, định nghĩa nghiệp vụ và grain**.

## 4. Vì sao trung bình của các trung bình có thể sai?

Một lỗi tinh vi là tính đúng tỷ lệ hoặc trung bình **trong từng nhóm**, sau đó lấy trung bình số học của các kết quả nhóm.

### 4.1. Tỷ lệ chuyển đổi cần cùng đơn vị tử số và mẫu số

Giả sử một ứng dụng có số liệu giả định:

| Thiết bị | Phiên truy cập hợp lệ | Phiên có ít nhất một đơn hàng | Tỷ lệ chuyển đổi theo phiên |
| --- | ---: | ---: | ---: |
| Di động | 900 | 90 | 10,0% |
| Máy tính | 100 | 30 | 30,0% |
| **Tổng** | **1.000** | **120** | **12,0%** |

Nếu tính trung bình giản đơn của 10% và 30%, ta nhận **20%**, nhưng tỷ lệ tổng thể đúng là:

\[
\text{Conversion rate}=
\frac{\text{Số phiên có ít nhất một đơn}}
     {\text{Tổng số phiên hợp lệ}}
=\frac{90+30}{900+100}=12\%.
\]

Lý do: nhóm di động chiếm 90% phiên, máy tính chỉ chiếm 10%. Tỷ lệ tổng thể là **trung bình có trọng số theo mẫu số**:

\[
p_{\text{chung}}=
\frac{n_1p_1+n_2p_2}{n_1+n_2}
=0{,}9\times10\%+0{,}1\times30\%=12\%,
\]

trong đó \(n_g\) là số phiên hợp lệ trong nhóm \(g\), \(p_g\) là tỷ lệ chuyển đổi theo phiên của nhóm ấy.

**Điều kiện:** tử số phải đếm **phiên có đơn**, không phải số đơn, nếu mẫu số là số phiên. Một phiên có thể tạo hơn một đơn. Việc lấy **số đơn / số phiên** tạo ra một chỉ số khác (số đơn trên mỗi phiên), không phải xác suất một phiên chuyển đổi. Nếu tính theo **người dùng**, cả tử số lẫn mẫu số phải cùng mức người dùng và phải khử trùng trên đúng khoảng thời gian.

### 4.2. AOV cũng là tỷ số, không phải trung bình cửa hàng không trọng số

Giả sử có hai cửa hàng:

| Cửa hàng | Số đơn | Doanh thu đơn hàng (VND) | AOV |
| --- | ---: | ---: | ---: |
| A | 10 | 1.000.000 | 100.000 VND/đơn |
| B | 90 | 18.000.000 | 200.000 VND/đơn |
| **Tổng** | **100** | **19.000.000** | **190.000 VND/đơn** |

Tính sai: \((100.000+200.000)/2=150.000\) VND/đơn.

Tính đúng:

\[
\mathrm{AOV}_{\text{chung}}
=\frac{1.000.000+18.000.000}{10+90}
=190.000\ \text{VND/đơn}.
\]

Nếu mỗi cửa hàng có số đơn bằng nhau, trung bình đơn giản của hai AOV mới trùng với AOV chung. Trong trường hợp khác, có thể lấy **trung bình có trọng số theo số đơn**. Với nhiều cấp nhóm, cách bền vững nhất là lưu **doanh thu và số đơn**, rồi tính AOV từ hai tổng đó ở cấp cần báo cáo.

### 4.3. Công thức tổng quát và giới hạn

Với tỷ lệ hoặc trung bình có thể viết thành tỷ số của hai đại lượng **cộng được trên các nhóm không trùng nhau**:

\[
r_g=\frac{a_g}{b_g},\qquad
r_{\text{chung}}=\frac{\sum_g a_g}{\sum_g b_g}
=\frac{\sum_g b_gr_g}{\sum_g b_g}.
\]

Không dùng công thức này một cách máy móc khi **mẫu số của các nhóm có đối tượng chồng lắp** hoặc chỉ số không thể biểu diễn bằng tổng các phần đóng góp. Ví dụ, trung bình p95 theo nhóm không cho p95 của tập hợp; số khách hàng duy nhất theo tháng không tự động bằng tổng số khách duy nhất theo tuần.

Nếu dữ liệu chỉ lưu phần trăm đã làm tròn mà **không lưu tử số/mẫu số**, thường không thể phục hồi chính xác chỉ số tổng hợp. Báo cáo KPI nên giữ các **thành phần nền** của chỉ số thay vì chỉ giữ tỷ lệ hiển thị.

## 5. Grain của KPI trong hành trình người dùng

Một hành trình đăng ký, thanh toán hoặc dùng thử thường xuất phát từ log ở mức sự kiện. Lựa chọn grain sai làm thay đổi câu hỏi đang trả lời:

| Câu hỏi kinh doanh | Đơn vị đếm và chỉ số phù hợp | Cách đếm dễ gây nhầm |
| --- | --- | --- |
| Bao nhiêu người đã thử đăng ký? | Số **user_id duy nhất** có sự kiện bắt đầu đăng ký trong kỳ. | Số dòng sự kiện start, vì người dùng có thể thử nhiều lần. |
| Bao nhiêu phiên đã bắt đầu thanh toán? | Số **session_id duy nhất** có ít nhất một sự kiện bắt đầu thanh toán. | Tổng số lần bấm nút thanh toán. |
| Bao nhiêu đơn thành công? | Số **order_id duy nhất** thỏa định nghĩa trạng thái thành công. | Số dòng chi tiết đơn hoặc số sự kiện cập nhật trạng thái. |
| Tỷ lệ phiên chuyển đổi? | Phiên có ít nhất một đơn thành công / toàn bộ phiên đủ điều kiện cùng phạm vi. | Số đơn / số người dùng; pha trộn grain phiên và grain khách. |
| Tỷ lệ khách quay lại trong 30 ngày? | Người trong một **cohort khách hàng** có quay lại trong cửa sổ 30 ngày / khách đủ điều kiện của cohort đó. | Cộng các khách quay lại của từng ngày mà không xử lý trùng khách. |
| Số người dùng hoạt động toàn kỳ? | Số **user_id duy nhất trong toàn kỳ** đáp ứng tiêu chí hoạt động. | SUM số DAU của các ngày. |

Ví dụ một khách đăng nhập 3 lần trong một ngày, tạo 2 phiên và 1 đơn. Dữ liệu có thể ghi 15 sự kiện liên quan, nhưng vẫn chỉ là **1 người dùng**, **2 phiên** và **1 đơn**. Cùng những bản ghi đó, có thể tính nhiều KPI đúng nếu mỗi KPI dùng đúng grain.

### Cửa sổ thời gian cũng là một phần của grain

Hai báo cáo “người dùng hoạt động mỗi ngày” và “người dùng hoạt động trong tháng” khác **cửa sổ khử trùng**. Tương tự, nếu một khách mua trong tháng 11 rồi trả hàng trong tháng 12, KPI doanh thu theo ngày đặt hàng, ngày thanh toán và ngày hoàn tiền có thể khác nhau hợp lệ. Phải ghi rõ:

- Ngày nào được dùng làm ngày ghi nhận: sự kiện, đơn hàng, thanh toán hay hoàn tiền?
- Cửa sổ nào: ngày theo múi giờ nào, tuần, tháng, 7 ngày sau đăng ký hay cả đời khách?
- Dữ liệu được “chốt” tại thời điểm nào: có sự kiện muộn, giao dịch điều chỉnh hoặc bảng snapshot cập nhật lại không?

**Đúng grain nhưng sai thời gian** vẫn tạo ra KPI sai.

## 6. Phát hiện lỗi nhân đôi sau JOIN

Một phép JOIN có thể đổi grain đầu ra. Người phân tích nên mô tả lực lượng bản ghi (*cardinality*) trước khi JOIN:

| Quan hệ | Ví dụ | Tác động lên số dòng |
| --- | --- | --- |
| **Một–một (1:1)** | Đơn hàng ↔ bảng bổ sung thuộc tính duy nhất theo order_id. | Có thể giữ một dòng/đơn nếu khóa và lọc đúng. |
| **Một–nhiều (1:N)** | Đơn hàng ↔ chi tiết dòng hàng. | Một đơn có thể nở thành nhiều dòng. |
| **Nhiều–một (N:1)** | Dòng hàng ↔ bảng sản phẩm có một dòng cho mỗi product_id. | Có thể giữ grain dòng hàng nếu khóa bảng sản phẩm duy nhất. |
| **Nhiều–nhiều (N:M)** | Nhiều sự kiện ↔ nhiều lần gắn chiến dịch cho một khách. | Có nguy cơ nhân bản theo tích các bản ghi ghép được; cần quy tắc kết nối rõ. |

Để tự bảo vệ, hãy kiểm tra:

1. **Khóa trước JOIN:** số dòng có khớp số khóa duy nhất của grain dự kiến? Ví dụ COUNT(*) phải bằng COUNT(DISTINCT order_id) trong bảng orders.
2. **Số dòng sau JOIN:** nếu bảng đích cần một dòng/đơn, có đơn nào xuất hiện nhiều hơn một lần không?
3. **Tổng đối soát:** tổng giá trị đơn trước/sau thao tác có được bảo toàn theo thiết kế không?
4. **Dữ liệu thiếu và không khớp:** có order_id không có dòng hàng, hoặc dòng hàng không có đơn? LEFT JOIN và INNER JOIN tác động thế nào đến phạm vi?
5. **Khóa thời gian:** nếu một bảng chiều có lịch sử nhiều phiên bản cho một khóa, phải nối với **phiên bản có hiệu lực tại thời điểm giao dịch**, không chỉ nối theo mã khách/sản phẩm.

Truy vấn SQL kiểm tra sau JOIN:

~~~sql
-- Nếu mục tiêu là dữ liệu ở mức đơn, order_id không được xuất hiện nhiều lần.
SELECT
    order_id,
    COUNT(*) AS row_count
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Kiểm tra xem một đơn sinh bao nhiêu dòng sau phép nối với chi tiết.
SELECT
    o.order_id,
    COUNT(*) AS rows_after_join
FROM orders AS o
JOIN order_items AS i
    ON o.order_id = i.order_id
GROUP BY o.order_id
HAVING COUNT(*) > 1;
~~~

Truy vấn thứ hai sẽ trả về O101 và O102 trong ví dụ, điều **được mong đợi** ở JOIN 1:N; nó là dấu hiệu cảnh báo **nếu** bước sau vẫn định tính SUM(order_total) như một số đo ở mức đơn.

## 7. Thực hành bằng Python: kiểm tra khóa và tính KPI đúng cấp

Ví dụ sau sử dụng pandas, có thể chạy độc lập với dữ liệu giả định ở mục 2 và mục 4. Code minh họa rõ **mức dữ liệu trước và sau JOIN**, đồng thời tính lại tỷ lệ tổng từ tử số và mẫu số.

~~~python
import pandas as pd

# Grain của orders: 1 dòng / order_id.
orders = pd.DataFrame([
    {"order_id": "O101", "customer_id": "C01", "order_total": 120_000},
    {"order_id": "O102", "customer_id": "C02", "order_total": 300_000},
    {"order_id": "O103", "customer_id": "C01", "order_total": 80_000},
])

# Grain của items: 1 dòng / (order_id, line_no).
items = pd.DataFrame([
    {"order_id": "O101", "line_no": 1, "quantity": 1, "line_amount": 50_000},
    {"order_id": "O101", "line_no": 2, "quantity": 2, "line_amount": 70_000},
    {"order_id": "O102", "line_no": 1, "quantity": 2, "line_amount": 100_000},
    {"order_id": "O102", "line_no": 2, "quantity": 1, "line_amount": 200_000},
    {"order_id": "O103", "line_no": 1, "quantity": 1, "line_amount": 80_000},
])

# 1. Xác nhận khóa của từng nguồn.
assert orders["order_id"].is_unique
assert not items.duplicated(["order_id", "line_no"]).any()
assert items["order_id"].isin(orders["order_id"]).all()

revenue_from_orders = orders["order_total"].sum()
revenue_from_lines = items["line_amount"].sum()
order_count = orders["order_id"].nunique()
aov = revenue_from_orders / order_count
assert revenue_from_orders == revenue_from_lines == 500_000
assert order_count == 3

# 2. JOIN 1:N hợp lệ, nhưng SUM(order_total) sau JOIN sẽ bị nhân bản.
joined = orders.merge(
    items,
    on="order_id",
    how="inner",
    validate="one_to_many"
)
wrong_revenue = joined["order_total"].sum()  # 920000: SAI.
assert wrong_revenue == 920_000

# 3. Cộng dòng hàng tại grain riêng, hoặc lấy giá trị đơn từ orders.
revenue_per_order = (
    items.groupby("order_id", as_index=False)["line_amount"].sum()
)
checked = orders.merge(
    revenue_per_order,
    on="order_id",
    how="left",
    validate="one_to_one"
)
assert checked["line_amount"].notna().all()
assert (checked["order_total"] == checked["line_amount"]).all()
print("Revenue:", revenue_from_orders)  # 500000 VND.
print("AOV:", round(aov, 2))            # 166666.67 VND/don.

# 4. Tính tỷ lệ chuyển đổi tổng đúng grain: phiên có đơn / phiên hợp lệ.
traffic = pd.DataFrame([
    {"device": "mobile", "sessions": 900, "sessions_with_order": 90},
    {"device": "desktop", "sessions": 100, "sessions_with_order": 30},
])
assert (traffic["sessions"] > 0).all()
assert (traffic["sessions_with_order"] <= traffic["sessions"]).all()
traffic["conversion_rate"] = (
    traffic["sessions_with_order"] / traffic["sessions"]
)

wrong_avg_of_rates = traffic["conversion_rate"].mean()  # 0.20: SAI.
overall_rate = traffic["sessions_with_order"].sum() / traffic["sessions"].sum()
assert abs(overall_rate - 0.12) < 1e-12
print("Overall conversion:", f"{overall_rate:.1%}")  # 12.0%.
~~~

Tham số **validate="one_to_many"** trong pandas giúp kiểm tra phía orders là duy nhất nhưng **không ngăn** các dòng order_total lặp trong kết quả; phép toán tổng hợp vẫn cần được chọn theo grain. Tương tự, **validate="one_to_one"** sau khi tổng hợp chi tiết cho phép phát hiện lỗi khóa trong bước đối soát. Các lệnh assert ở đây là kiểm tra hình dạng và tính toàn vẹn theo giả định ví dụ, không thay thế xác minh logic kế toán trên dữ liệu thực tế.

### Mở rộng với R

Nguyên tắc không phụ thuộc công cụ. Với R, có thể dùng dplyr:

~~~r
library(dplyr)

traffic <- tibble(
  device = c("mobile", "desktop"),
  sessions = c(900, 100),
  sessions_with_order = c(90, 30)
)

# Tính tỷ lệ ở đúng cấp tổng.
traffic %>%
  summarise(
    sessions = sum(sessions),
    sessions_with_order = sum(sessions_with_order),
    conversion_rate = sessions_with_order / sessions
  )
# 1000 phiên, 120 phiên có đơn, conversion_rate = 0.12
~~~

Trong cả Python lẫn R, câu hỏi phải là **dòng đang đại diện cho điều gì**, sau đó mới chọn groupby, summarise, DISTINCT, SUM hay AVG.

## 8. Thiết kế bảng tổng hợp KPI để không mất khả năng cộng gộp

Một bảng báo cáo theo ngày và thiết bị nên lưu các **bộ đếm thành phần**:

| report_date | device | sessions | sessions_with_order | orders | revenue_vnd |
| --- | --- | ---: | ---: | ---: | ---: |
| 2026-11-01 | mobile | 600 | 60 | 68 | 6.800.000 |
| 2026-11-01 | desktop | 100 | 30 | 32 | 6.400.000 |
| 2026-11-02 | mobile | 300 | 30 | 33 | 3.300.000 |

Đây là **bảng minh họa riêng** cho thiết kế báo cáo, không cộng chung với bảng đơn hàng của mục 2 hoặc ví dụ chuyển đổi ở mục 4. Giả sử mỗi phiên được gán đúng một ngày và thiết bị, mỗi đơn được gán đúng một nhóm theo quy tắc nghiệp vụ, không có chồng lắp giữa các dòng tổng hợp.

Từ các thành phần này:

- **Tỷ lệ chuyển đổi theo phiên** = SUM(sessions_with_order) / SUM(sessions).
- **AOV** = SUM(revenue_vnd) / SUM(orders).
- **Số đơn trên mỗi phiên** = SUM(orders) / SUM(sessions), có thể khác tỷ lệ chuyển đổi vì một phiên có thể tạo nhiều đơn.
- **Doanh thu trên mỗi phiên** = SUM(revenue_vnd) / SUM(sessions).

Điều kiện là các thành phần phải có **cùng định nghĩa, bộ lọc và quy tắc phân bổ**. Nếu revenue_vnd bao gồm đơn từ khách mua lại trong khi sessions chỉ gồm khách mới, tỷ lệ doanh thu trên mỗi phiên không còn trả lời rõ câu hỏi đã định. Bảng cũng **không đủ** để tính số **người dùng duy nhất** trong hai ngày nếu không có thông tin người dùng giao nhau.

### Nên viết hợp đồng KPI (*metric contract*)

Mỗi KPI quan trọng cần mô tả:

| Trường định nghĩa | Ví dụ: tỷ lệ chuyển đổi theo phiên |
| --- | --- |
| **Mục đích kinh doanh** | Đo tỷ trọng phiên truy cập hợp lệ có ít nhất một đơn hoàn tất. |
| **Grain tính toán** | Phiên truy cập, định danh bằng session_id. |
| **Tử số** | Số session_id duy nhất có ít nhất một đơn thỏa điều kiện thành công trong phạm vi xác định. |
| **Mẫu số** | Số session_id duy nhất đủ điều kiện trong cùng kỳ/phạm vi. |
| **Kỳ và múi giờ** | Ngày theo Asia/Ho_Chi_Minh; quy tắc ghi nhận sự kiện/đơn trong phiên. |
| **Chiều phân tích** | Thiết bị, nguồn truy cập, quốc gia; quy tắc gán nhóm khi dữ liệu đa thiết bị. |
| **Loại trừ** | Bot, phiên thử nghiệm nội bộ, sự kiện trùng hoặc đơn bị loại theo định nghĩa. |
| **Nguồn và kiểm tra** | Log phiên, đơn hàng, mapping session–order, đối soát số đơn với hệ thống nghiệp vụ. |
| **Quy tắc tổng hợp** | Cộng các bộ đếm cho nhóm loại trừ nhau, tính lại tử số / mẫu số; không AVG phần trăm. |

Nếu mẫu số bằng 0, tỷ lệ cần được đánh dấu **không xác định/không có dữ liệu phù hợp**, không tự ép thành 0%. Nếu một phân khúc thiếu tracking hoặc dữ liệu mới cập nhật chưa đầy đủ, nên thể hiện chất lượng dữ liệu bên cạnh giá trị KPI.

## 9. Checklist trước khi công bố KPI

Để phát hiện lỗi sai cấp sớm, hãy kiểm tra theo thứ tự:

1. **Một dòng là gì?** Viết rõ grain của từng nguồn, từng bảng trung gian và kết quả cuối.
2. **Khóa duy nhất nào xác nhận grain?** Kiểm tra bản ghi trùng và null trong cột khóa.
3. **JOIN có đổi grain không?** Xác định quan hệ 1:1, 1:N hay N:M; đối soát số dòng và tổng trước/sau.
4. **Đang đếm cái gì?** Sự kiện, phiên, người dùng, đơn hàng, dòng hàng, hay thời điểm snapshot?
5. **Chỉ số có cộng được qua chiều này không?** Phân biệt doanh thu, số dư, tỷ lệ, distinct count, trung vị và phân vị.
6. **Tử số/mẫu số có cùng phạm vi không?** Cùng đơn vị đo, quần thể, khoảng thời gian, trạng thái và bộ lọc?
7. **Có lấy trung bình các nhóm sai không?** Với tỷ lệ/AOV, cộng lại thành phần trước; khi cần cân bằng quy mô nhóm, dùng trọng số phù hợp.
8. **Có nhóm chồng lắp hoặc nhiều tiền tệ không?** Quy định khử trùng hoặc phân bổ trước khi tổng hợp.
9. **Có đối soát với hệ thống gốc không?** Ghi chênh lệch, nguyên nhân, thời điểm trích xuất và cách xử lý dữ liệu cập nhật muộn.
10. **Người khác có thể tái lập KPI không?** Lưu định nghĩa grain, mã truy vấn, bộ lọc, snapshot nguồn và quy tắc tính.

Một báo cáo có tỷ lệ chuyển đổi “đẹp” nhưng dùng SUM tỷ lệ theo ngày, hoặc doanh thu tăng chỉ vì JOIN thêm bảng chi tiết, có thể dẫn đến quyết định kinh doanh sai. Các kiểm tra grain thường tiết kiệm nhiều công sức hơn việc sửa báo cáo sau khi đã được sử dụng.

## 10. Bài tập thực hành

### Bài A — Tính chỉ số đúng grain

Một công ty có thống kê hai nhóm người dùng trong **cùng một tuần**, giả định mỗi phiên thuộc đúng một nhóm:

| Nhóm | Số phiên đủ điều kiện | Phiên có ít nhất một đơn thành công | Tổng số đơn thành công |
| --- | ---: | ---: | ---: |
| Khách mới | 800 | 40 | 45 |
| Khách quay lại | 200 | 60 | 75 |

Hãy tính:

1. Tỷ lệ chuyển đổi **theo phiên** của từng nhóm và toàn bộ.
2. Số đơn trên mỗi phiên của toàn bộ.
3. Vì sao trung bình số học của tỷ lệ chuyển đổi hai nhóm là không đúng cho tổng thể?
4. Nếu người dùng có thể chuyển nhóm trong cùng tuần, cần kiểm tra thêm điều kiện gì trước khi cộng hai nhóm?

### Bài B — Phát hiện phép tổng hợp sai

Một bảng snapshot lưu số dư của **hai tài khoản** ở cuối mỗi ngày:

| Ngày | Tài khoản A (triệu VND) | Tài khoản B (triệu VND) |
| --- | ---: | ---: |
| 01/11 | 20 | 30 |
| 02/11 | 25 | 35 |

Hãy cho biết:

1. Tổng số dư của cả hai tài khoản **cuối ngày 02/11**.
2. Vì sao **20 + 30 + 25 + 35 = 110 triệu VND** không phải “tổng số dư trong hai ngày” theo nghĩa một ảnh chụp số dư?
3. Nếu muốn “số dư cuối kỳ”, phải chọn grain và thời điểm nào?

### Bài C — JOIN gây phình doanh thu

Theo bảng mục 2, một truy vấn JOIN orders với order_items trả về 5 dòng. Hãy:

1. Giải thích tại sao **SUM(order_total) = 920.000 VND** là sai.
2. Nêu **hai cách đúng** để tính tổng giá trị 500.000 VND.
3. Giải thích tại sao **SUM(DISTINCT order_total)** không phải cách sửa lỗi tổng quát.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài A:** Khách mới 40/800 = **5%**; khách quay lại 60/200 = **30%**; chung (40 + 60)/(800 + 200) = **10%**. Số đơn mỗi phiên = (45 + 75)/1.000 = **0,12 đơn/phiên**. Trung bình không trọng số (5% + 30%)/2 = **17,5%**, sai vì nhóm 800 phiên và 200 phiên có quy mô khác nhau. Nếu một phiên hoặc người dùng có thể bị xếp vào cả hai nhóm, phải làm rõ **đơn vị nhóm**, nguyên tắc phân loại tại thời điểm phiên và bảo đảm hai tập phiên không chồng lắp trước khi cộng.

**Bài B:** Cuối 02/11, tổng số dư = 25 + 35 = **60 triệu VND**. Cộng mọi snapshot qua ngày sẽ tính số dư của cùng tài khoản tại nhiều thời điểm, không biểu diễn trạng thái tại một thời điểm. Số dư cuối kỳ lấy ảnh chụp cuối 02/11 (grain một tài khoản × ngày) rồi cộng theo tài khoản tại ngày đó.

**Bài C:** Giá trị O101 và O102 lặp theo hai dòng hàng của mỗi đơn; SUM trên cột order_total sau JOIN cộng trùng. Cách đúng: **(i)** SUM(order_total) trực tiếp từ orders ở grain đơn; hoặc **(ii)** SUM(line_amount) từ order_items ở grain dòng hàng trong điều kiện tổng các dòng đúng bằng đơn. SUM(DISTINCT order_total) loại các giá trị **trùng số tiền**, nên nếu hai đơn khác nhau cùng 120.000 VND, một đơn sẽ bị bỏ qua sai.

</details>

## Ghi nhớ

- **Grain là đơn vị của một dòng** và phải được xác định trước khi JOIN, GROUP BY hoặc tính KPI.
- **Cộng đúng** đòi hỏi các đóng góp không chồng lắp, đúng định nghĩa, đúng chiều tổng hợp. Số dư theo thời gian, số người dùng duy nhất và các tỷ lệ có quy tắc riêng.
- **Tỷ lệ chung và trung bình chung** thường cần tính lại từ **tử số/mẫu số hoặc tổng có trọng số**; trung bình đơn giản của các tỷ lệ nhóm dễ sai.
- **JOIN làm thay đổi số dòng** có thể nhân bản các giá trị ở grain cao hơn; COUNT(DISTINCT) không tự sửa mọi phép SUM.
- **Kiểm tra grain, khóa, mẫu số, cửa sổ thời gian và đối soát** là bước bắt buộc để khuyến nghị phân tích dữ liệu có căn cứ.

Khi một chỉ số gây bất ngờ, trước khi tìm nguyên nhân kinh doanh hãy tự hỏi: **“Mỗi dòng đang đại diện cho cái gì, và mình đã cộng hoặc lấy trung bình ở đúng cấp chưa?”**
