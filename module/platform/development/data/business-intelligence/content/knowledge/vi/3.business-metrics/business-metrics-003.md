# Định nghĩa công thức, tử số, mẫu số và đơn vị đo

Trong Business Intelligence (BI), một con số trên báo cáo chỉ hữu ích khi người đọc hiểu **nó đo điều gì, được tính trên tập dữ liệu nào và có đơn vị gì**. Chẳng hạn, hai bảng điều khiển cùng hiển thị “tỷ lệ chuyển đổi 3%” nhưng một bảng dùng số đơn hàng chia số phiên truy cập, bảng kia dùng số phiên có đặt hàng chia số phiên truy cập. Hai kết quả có thể khác nhau dù cùng mang tên *conversion rate*.

Để báo cáo thực sự phục vụ quyết định kinh doanh, mỗi chỉ số cần có một định nghĩa có thể triển khai và kiểm chứng. Bài này hướng dẫn cách xác định **công thức, tử số, mẫu số, đơn vị đo**, đồng thời chỉ rõ phạm vi, thời điểm và quy tắc tổng hợp. Các nguyên tắc áp dụng khi chuẩn hóa KPI, lập mô hình dữ liệu và xây dựng bảng tính hoặc dashboard với Excel, Power BI, Tableau hay Looker.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt chỉ số đếm, chỉ số cộng dồn, tỷ số, tỷ lệ phần trăm và mức thay đổi.
- Viết rõ tử số, mẫu số, phạm vi dữ liệu, thời điểm ghi nhận và đơn vị của một KPI.
- Tính đúng các KPI phổ biến như doanh thu thuần, giá trị đơn hàng trung bình (AOV), tỷ lệ chuyển đổi và biên lợi nhuận gộp.
- Phát hiện các lỗi thường gặp: chia sai tập đối tượng, lấy trung bình các tỷ lệ, nhân đôi dữ liệu sau phép nối và nhầm phần trăm với điểm phần trăm.
- Chuyển một định nghĩa nghiệp vụ thành biểu thức SQL hoặc phép đo trong công cụ BI.

## 2. Bắt đầu từ câu hỏi kinh doanh, không bắt đầu từ phép tính

Giả sử nhà quản lý hỏi: “Giá trị trung bình của một đơn hàng đã hoàn tất trong tháng là bao nhiêu?”. Định nghĩa cần trả lời đồng thời:

1. **Đối tượng:** đơn hàng nào được xem là đã hoàn tất?
2. **Thời gian:** dùng ngày đặt, ngày thanh toán hay ngày hoàn tất đơn?
3. **Tử số:** cộng số tiền nào, trước hay sau giảm giá và hoàn tiền?
4. **Mẫu số:** đếm số đơn hoàn tất hay tất cả đơn được tạo?
5. **Đơn vị:** đồng/đơn, nghìn đồng/đơn hay một giá trị không có đơn vị?
6. **Điều kiện khác:** có loại đơn thử nghiệm, thuế, phí vận chuyển hoặc kênh bán nào không?

Nếu thiếu một trong các quyết định trên, hai nhân sự phân tích có thể tạo hai công thức hợp lệ về mặt toán học nhưng phản ánh hai khái niệm nghiệp vụ khác nhau.

### 2.1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Chỉ số (metric)** | Đại lượng được đo hoặc tính từ dữ liệu. | Doanh thu thuần, số đơn hoàn tất, AOV. |
| **KPI** | Chỉ số được chọn để theo dõi mục tiêu và đánh giá kết quả. | AOV so với mục tiêu 1,2 triệu đồng/đơn. |
| **Chiều phân tích (dimension)** | Thuộc tính dùng để lọc hoặc phân nhóm. | Tháng, khu vực, ngành hàng, kênh bán. |
| **Độ hạt (grain)** | Một dòng dữ liệu đại diện cho thực thể/sự kiện nào. | Một dòng cho một đơn hàng; một dòng cho một sản phẩm trong đơn. |
| **Tập đủ điều kiện (eligible population)** | Tập đối tượng thỏa quy tắc để được đưa vào phép đo. | Phiên truy cập thật, không phải bot hoặc phiên thử nghiệm. |

Độ hạt đặc biệt quan trọng. Nếu bảng có một dòng cho **mỗi sản phẩm trong đơn**, đếm số dòng sẽ cho ra số dòng hàng, không phải số đơn. Khi tính số đơn phải đếm các mã đơn phân biệt hoặc đưa dữ liệu về độ hạt một dòng/một đơn trước.

## 3. Hiểu bản chất tử số và mẫu số

Với chỉ số có dạng tỷ số:

> **Chỉ số = Tử số / Mẫu số**

- **Tử số** là đại lượng cần đo trong phạm vi đã chọn: doanh thu, số đơn đạt điều kiện, số khách quay lại hoặc phần chênh lệch giữa hai kỳ.
- **Mẫu số** là cơ sở để chuẩn hóa tử số: số đơn, số phiên, số khách đủ điều kiện, doanh thu hoặc giá trị ở kỳ gốc.
- **Quy tắc tập hợp** quyết định dữ liệu nào đi vào hai vế. Đây là một phần của công thức, không phải một bộ lọc tùy ý được thêm sau.

Không phải chỉ số nào cũng có mẫu số. **Số đơn hoàn tất** là một phép đếm; **doanh thu thuần** là một phép cộng có điều chỉnh. Chỉ khi lấy doanh thu chia số đơn để tính AOV mới cần mẫu số.

### 3.1. Các nhóm công thức thường gặp

| Nhóm | Công thức tổng quát | Đơn vị điển hình | Lưu ý |
|---|---|---|---|
| Số lượng | Đếm thực thể/sự kiện đạt điều kiện | đơn, khách, phiên | Nêu rõ đếm dòng hay đếm mã phân biệt. |
| Tổng giá trị | Tổng giá trị phát sinh trong phạm vi | VND, USD, giờ | Chỉ cộng các thành phần cùng đơn vị và cùng nguyên tắc ghi nhận. |
| Bình quân trên một đơn vị | Tổng giá trị / Số đơn vị đủ điều kiện | VND/đơn, phút/cuộc gọi | Mẫu số phải khớp với tập tạo ra tử số. |
| Tỷ lệ một phần trong tổng | Số đối tượng đạt điều kiện / Số đối tượng đủ điều kiện | % | Với tỷ lệ thành công, tập ở tử số phải là tập con của mẫu số. |
| Biên lợi nhuận | Lợi nhuận / Doanh thu tương ứng | % | Chi phí và doanh thu phải cùng phạm vi. |
| Tăng trưởng | (Giá trị kỳ này − Giá trị kỳ gốc) / Giá trị kỳ gốc | % | Cần xác định kỳ so sánh; kỳ gốc bằng 0 thì tỷ lệ không xác định. |

**Kiểm tra đơn vị bằng phép chia**: VND ÷ đơn = VND/đơn; đơn ÷ phiên = đơn/phiên; VND ÷ VND = tỷ số không thứ nguyên, có thể trình bày dưới dạng %. Riêng “đơn/phiên” không tự động đồng nghĩa với “% phiên có đơn”: một phiên có thể đặt nhiều đơn.

### 3.2. Khi nào tử số phải là tập con của mẫu số?

Với tỷ lệ kiểu **số phiên có đơn / số phiên hợp lệ**, mọi phiên trong tử số cũng phải thuộc mẫu số. Khi đó, tỷ lệ nằm trong khoảng 0–100%.

Với **AOV = doanh thu thuần / số đơn hoàn tất**, tử số là tiền còn mẫu số là đơn, nên không thể nói tử số là “tập con” của mẫu số. Điều bắt buộc ở đây là doanh thu phải đến từ **cùng tập đơn được đếm**.

Với **tăng trưởng**, tử số là mức chênh lệch giữa hai kỳ, có thể âm và không phải tập con của mẫu số. Cần áp dụng đúng loại công thức thay vì máy móc coi mọi tử số là một số lượng con.

## 4. Ví dụ thống nhất: báo cáo bán hàng tháng 11/2026

Giả sử doanh nghiệp thương mại điện tử A báo cáo theo múi giờ **Asia/Ho_Chi_Minh**, không tính dữ liệu bot hoặc nội bộ. Để minh họa, ta có các số tổng hợp sau:

| Dữ liệu tháng 11/2026 | Giá trị | Cách xác định |
|---|---:|---|
| Phiên truy cập hợp lệ | 20.000 phiên | Theo ngày bắt đầu phiên trong tháng. |
| Phiên hợp lệ có ít nhất một đơn được đặt trong phiên | 500 phiên | Mỗi phiên chỉ đếm một lần. |
| Số đơn được đặt | 540 đơn | Theo ngày đặt đơn trong tháng. |
| Số đơn hoàn tất | 480 đơn | Theo ngày hoàn tất đơn trong tháng. |
| Tiền hàng trước giảm giá của các đơn hoàn tất | 600.000.000 VND | Không bao gồm VAT và phí giao hàng thu hộ. |
| Giảm giá phân bổ cho các đơn hoàn tất | 30.000.000 VND | Không trừ lại cùng ưu đãi ở bước khác. |
| Hoàn tiền một phần gắn với các đơn hoàn tất | 10.000.000 VND | Theo ảnh chụp dữ liệu dùng cho báo cáo. |
| Giá vốn của hàng đã bán trong các đơn hoàn tất | 392.000.000 VND | Đã điều chỉnh tương ứng với phần hoàn tiền/hàng trả. |

Đây là **dữ liệu giả định để học công thức**, không phải số liệu của một doanh nghiệp thực. Các KPI sử dụng những đồng hồ nghiệp vụ khác nhau: tỷ lệ chuyển đổi theo **phiên bắt đầu trong tháng**, AOV và biên lợi nhuận theo **đơn hoàn tất trong tháng**. Không được lấy 480 đơn hoàn tất chia 540 đơn được đặt rồi gọi đó là “tỷ lệ hoàn tất” của cùng một lứa đơn: hai tập theo hai mốc thời gian có thể không chứa cùng các đơn.

### 4.1. Doanh thu thuần của các đơn hoàn tất

Quy ước trong ví dụ:

**Doanh thu thuần thương mại = Tiền hàng trước giảm giá − Giảm giá phân bổ − Hoàn tiền một phần.**

Kết quả:

**600.000.000 − 30.000.000 − 10.000.000 = 560.000.000 VND.**

Đây là định nghĩa phục vụ phân tích bán hàng; không mặc nhiên đồng nhất với doanh thu được ghi nhận theo chuẩn mực kế toán. Với báo cáo kế toán, doanh nghiệp phải áp dụng chính sách ghi nhận doanh thu, thuế và các khoản giảm trừ tương ứng.

### 4.2. Giá trị đơn hàng trung bình (Average Order Value – AOV)

**AOV = Doanh thu thuần từ đơn hoàn tất / Số đơn hoàn tất**

= 560.000.000 VND / 480 đơn

≈ **1.166.667 VND/đơn**.

Mẫu số là **480 đơn hoàn tất**, không phải 540 đơn được đặt. Nếu dùng số đơn đặt làm mẫu số trong khi tử số chỉ gồm tiền từ đơn hoàn tất, chỉ số sẽ bị kéo xuống vì hai tập dữ liệu không đồng nhất.

### 4.3. Tỷ lệ chuyển đổi của phiên (Session Conversion Rate)

**Tỷ lệ chuyển đổi phiên = Số phiên hợp lệ có ít nhất một đơn đặt / Tổng phiên hợp lệ**

= 500 phiên / 20.000 phiên = 0,025 = **2,5%**.

Không dùng 540 đơn / 20.000 phiên nếu muốn diễn giải là “phần trăm phiên có phát sinh đơn”, vì một phiên có thể tạo nhiều đơn. Phép chia 540/20.000 cho kết quả **0,027 đơn/phiên**, một thước đo khác.

### 4.4. Lợi nhuận gộp và biên lợi nhuận gộp

**Lợi nhuận gộp = Doanh thu thuần − Giá vốn tương ứng**

= 560.000.000 − 392.000.000 = **168.000.000 VND**.

**Biên lợi nhuận gộp = Lợi nhuận gộp / Doanh thu thuần**

= 168.000.000 / 560.000.000 = **30%**.

Tử số và mẫu số cùng nói về những đơn hoàn tất tháng 11. Nếu giá vốn của toàn bộ đơn được đặt trong tháng được đem chia cho doanh thu từ các đơn hoàn tất trong tháng, biên lợi nhuận sẽ sai ngay cả khi từng trường dữ liệu ban đầu đều chính xác.

## 5. Viết “hợp đồng chỉ số” để mọi báo cáo tính giống nhau

Một định nghĩa dùng chung nên đủ chi tiết để người khác có thể tính lại mà không cần hỏi tác giả. Mẫu đặc tả đề xuất:

| Trường đặc tả | Cần ghi |
|---|---|
| Tên và mã chỉ số | Tên tiếng Việt, tên tiếng Anh nếu cần, mã duy nhất như **AOV_COMPLETED**. |
| Mục đích | Câu hỏi kinh doanh hoặc quyết định mà chỉ số hỗ trợ. |
| Định nghĩa nghiệp vụ | Diễn giải bằng ngôn ngữ dễ hiểu, không chỉ có ký hiệu. |
| Công thức | Ghi đủ các phép cộng, trừ, chia và bộ lọc. |
| Tử số | Trường/nguồn dữ liệu, điều kiện, quy tắc khử trùng và thời gian. |
| Mẫu số | Đối tượng được đếm, tập đủ điều kiện, cách tính distinct và quy tắc khi bằng 0. |
| Đơn vị và định dạng | VND, VND/đơn, %, số thập phân hiển thị, quy tắc làm tròn. |
| Mốc thời gian | Sự kiện dùng để xếp kỳ, múi giờ, khoảng ngày và thời điểm chốt dữ liệu. |
| Độ hạt và chiều phân tích | Một dòng nguồn là gì; cho phép phân tích theo tháng, khu vực, kênh nào. |
| Loại trừ/ngoại lệ | Hủy đơn, hoàn toàn bộ, dữ liệu thử nghiệm, bot, trường hợp thiếu giá trị. |
| Quy tắc tổng hợp | Cộng được hay phải tính lại tỷ lệ bằng tổng tử số / tổng mẫu số. |
| Quản trị và kiểm thử | Chủ sở hữu định nghĩa, nguồn tin cậy, lịch cập nhật và phép đối soát. |

### 5.1. Ví dụ đặc tả AOV hoàn tất

| Thành phần | Quy ước |
|---|---|
| Mã | **AOV_COMPLETED** |
| Diễn giải | Số tiền hàng thuần trung bình trên một đơn có trạng thái hoàn tất. |
| Tử số | Tổng (tiền hàng trước giảm giá − giảm giá phân bổ − hoàn tiền một phần) của các đơn hoàn tất, chưa tính VAT và phí giao hàng thu hộ. |
| Mẫu số | Số **order_id phân biệt** của cùng tập đơn hoàn tất. |
| Mốc thời gian | Ngày hoàn tất tại Việt Nam, khoảng đầu kỳ bao gồm và đầu kỳ tiếp theo không bao gồm. |
| Đơn vị | **VND/đơn**; lưu giá trị đủ chính xác, khi trình bày làm tròn đến VND. |
| Mẫu số bằng 0 | Trả về **không có giá trị (NULL/blank/N/A)**; không hiển thị 0 VND/đơn. |
| Tổng hợp theo vùng/tháng | Tính lại: **tổng doanh thu thuần / tổng số đơn hoàn tất**. |
| Điều kiện | Loại đơn thử nghiệm, đơn không hoàn tất và bản ghi trùng. |

Nếu tình huống kinh doanh thay đổi, ví dụ chuyển sang “AOV theo ngày đặt đơn”, cần tạo hoặc cập nhật một định nghĩa có kiểm soát; không thay mốc ngày âm thầm trong dashboard hiện có.

## 6. Đơn vị đo, định dạng và cách diễn giải

| Loại kết quả | Đơn vị gốc | Cách hiển thị phù hợp | Lỗi dễ gặp |
|---|---|---|---|
| Số đơn | đơn | 480 đơn | Ghi nhãn “khách” cho số đếm đơn. |
| Doanh thu | VND | 560 triệu VND | Trộn VND và nghìn VND trong cùng công thức. |
| AOV | VND/đơn | 1,17 triệu VND/đơn | Chỉ ghi “VND”, mất ý nghĩa bình quân. |
| Tỷ lệ chuyển đổi | tỷ số, chẳng hạn 0,025 | 2,5% | Vừa nhân 100 trong phép đo vừa áp định dạng %, thành 250%. |
| Biên lợi nhuận | tỷ số, chẳng hạn 0,30 | 30% | Hiển thị 0,30% vì hiểu nhầm thang đo. |
| Chênh lệch tỷ lệ | điểm phần trăm (pp) | +0,5 điểm phần trăm | Nhầm với mức tăng 0,5%. |

**Phần trăm (%) và điểm phần trăm (pp) khác nhau.** Khi tỷ lệ chuyển đổi từ 2,5% lên 3,0%:

- Chênh lệch tuyệt đối: **+0,5 điểm phần trăm** (tương đương 50 điểm cơ bản, hay 50 bps).
- Mức tăng tương đối: **(3,0% − 2,5%) / 2,5% = 20%**.

Một tỷ số được lưu ở dạng **0,025** và chỉ được định dạng thành **2,5%** tại lớp trình bày. Tiền tệ cũng nên có một đơn vị chuẩn tại lớp dữ liệu; chuyển từ VND sang triệu VND chủ yếu là lựa chọn hiển thị. Nếu dùng nhiều tiền tệ, phải ghi rõ đơn vị gốc, tỷ giá và ngày áp dụng tỷ giá trước khi cộng hoặc so sánh.

## 7. Tổng hợp chỉ số đúng khi đổi chiều phân tích

Các số đếm và số tiền có thể cộng qua các nhóm **không chồng lặp**, miễn là quy tắc ghi nhận giống nhau. Nhưng tỷ lệ và bình quân thường **không cộng được** và cũng không thể lấy trung bình số học của các tỷ lệ nhóm khi kích thước nhóm khác nhau.

Ví dụ:

| Ngày | Số đơn hoàn tất | Doanh thu thuần | AOV trong ngày |
|---|---:|---:|---:|
| Ngày A | 10 | 20.000.000 VND | 2.000.000 VND/đơn |
| Ngày B | 90 | 90.000.000 VND | 1.000.000 VND/đơn |
| **Tổng** | **100** | **110.000.000 VND** | **1.100.000 VND/đơn** |

AOV của hai ngày gộp lại là **110.000.000 / 100 = 1.100.000 VND/đơn**; không phải (2.000.000 + 1.000.000) / 2 = 1.500.000 VND/đơn. Trường hợp này cần dùng bình quân có trọng số theo số đơn, tương đương tỷ số của hai tổng.

Áp dụng nguyên tắc tương tự cho tỷ lệ chuyển đổi và biên lợi nhuận:

- Tỷ lệ chuyển đổi chung = **tổng phiên có đơn / tổng phiên hợp lệ**, với điều kiện các nhóm phiên không bị đếm lặp.
- Biên lợi nhuận gộp chung = **tổng lợi nhuận gộp / tổng doanh thu thuần**, không lấy trung bình đơn giản của biên lợi nhuận từng nhóm.
- Với **khách hàng duy nhất**, số khách distinct theo khu vực hoặc tháng có thể chồng lặp; không cộng các distinct count để ra distinct count toàn hệ thống.

Vì vậy, một mô hình BI nên giữ các **thành phần gốc của tỷ số** (tử số và mẫu số) và tính lại chỉ số ở ngữ cảnh lọc hiện tại.

## 8. Triển khai công thức trong SQL và công cụ BI

Giả sử bảng **fact_order** có đúng **một dòng cho một order_id**, các trường:

- **order_id:** mã đơn duy nhất.
- **completed_date_vn:** ngày hoàn tất đã quy đổi sang múi giờ Việt Nam.
- **status:** trạng thái đơn, trong đó giá trị **completed** được thống nhất là đơn hoàn tất.
- **item_amount_vnd, discount_vnd, partial_refund_vnd, cogs_vnd:** lần lượt là tiền hàng, giảm giá, hoàn tiền một phần và giá vốn của đơn, tính bằng VND.

Truy vấn minh họa cho tháng 11/2026:

~~~sql
SELECT
    COUNT(*) AS completed_orders,
    SUM(item_amount_vnd - discount_vnd - partial_refund_vnd)
        AS net_revenue_vnd,
    1.0 * SUM(item_amount_vnd - discount_vnd - partial_refund_vnd)
        / NULLIF(COUNT(*), 0) AS aov_vnd_per_order,
    1.0 * SUM(
        item_amount_vnd - discount_vnd - partial_refund_vnd - cogs_vnd
    ) / NULLIF(
        SUM(item_amount_vnd - discount_vnd - partial_refund_vnd), 0
    ) AS gross_margin_ratio
FROM fact_order
WHERE status = 'completed'
  AND completed_date_vn >= DATE '2026-11-01'
  AND completed_date_vn < DATE '2026-12-01';
~~~

Các giả định để truy vấn cho kết quả đúng:

1. **Một dòng/một đơn** đã được bảo đảm. Nếu nguồn ở độ hạt dòng sản phẩm, hãy tổng hợp về từng order_id trước khi đếm đơn. Dùng COUNT(*) khi bảng đã đúng độ hạt; nếu không, phải thiết kế bước khử trùng phù hợp.
2. Các cột tiền đều có giá trị hợp lệ và các khoản hoàn tiền được gắn đúng đơn. Giá vốn đã được điều chỉnh phù hợp với phần trả hàng. Khoảng ngày được tính theo ngày địa phương đã chuẩn hóa.
3. **NULLIF(mẫu_số, 0)** tránh chia cho 0; giá trị NULL có nghĩa là tỷ số chưa xác định. Hệ quản trị cơ sở dữ liệu có thể khác nhau về cú pháp và kiểu số, cần kiểm tra khi áp dụng thật.
4. Việc chốt số liệu và cập nhật hoàn tiền sau chốt phải có quy tắc rõ: giữ ảnh chụp số liệu tại một thời điểm hay cho phép điều chỉnh lại kỳ trước.

Trong **Excel**, nếu ô A2 là tử số và B2 là mẫu số, có thể dùng:

~~~excel
=IF(B2=0,"",A2/B2)
~~~

Định dạng ô kết quả là **%** nếu đo một tỷ lệ, hoặc **VND/đơn** nếu đo AOV. Trong **Power BI (DAX)**, dùng phép chia an toàn giữa hai measure đã định nghĩa:

~~~dax
AOV = DIVIDE([Doanh thu thuần], [Số đơn hoàn tất])
~~~

Với **Tableau** hoặc **Looker**, vẫn phải giữ cùng bộ lọc, độ hạt và quy tắc tổng hợp trong calculated field/semantic measure. Công cụ không tự suy ra “đơn hoàn tất”, “phiên hợp lệ” hay ý nghĩa của hoàn tiền nếu người thiết kế chưa định nghĩa.

## 9. Kiểm tra định nghĩa trước khi đưa lên dashboard

Một quy trình kiểm tra ngắn nhưng hiệu quả:

1. **Kiểm tra phạm vi:** ghi rõ tập đủ điều kiện của tử số và mẫu số; đặc biệt xác minh quan hệ tập con khi tính tỷ lệ thành công.
2. **Kiểm tra thời gian:** đối chiếu mốc sự kiện, múi giờ, khoảng đầu kỳ có bao gồm hay không, kỳ chốt dữ liệu và thời điểm cập nhật muộn.
3. **Kiểm tra độ hạt:** xem phép nối giữa các bảng có nhân bản đơn/phiên không; đối chiếu số dòng với số mã phân biệt.
4. **Kiểm tra đơn vị:** xác nhận tiền tệ, đơn vị gốc và định dạng; thử bằng phân tích thứ nguyên VND/đơn hoặc phiên/phiên.
5. **Kiểm tra trường hợp biên:** mẫu số bằng 0, giá trị thiếu, hoàn tiền dẫn tới doanh thu bằng 0 hoặc âm, dữ liệu bị trùng và trường hợp chưa đủ điều kiện.
6. **Kiểm tra phép cộng gộp:** so sánh KPI ở cấp tổng với kết quả tính lại từ tổng tử số và tổng mẫu số, thay vì trung bình tỷ lệ con.
7. **Đối soát dữ liệu:** chọn vài đơn/phiên cụ thể để truy vết, đối chiếu tổng với hệ thống giao dịch và lưu sai khác cùng lý do.

**Lưu ý khi mẫu số bằng 0:** AOV, tỷ lệ chuyển đổi hay biên lợi nhuận không xác định; cần hiển thị trống/N/A và giải thích, thay vì gán 0 khiến người dùng hiểu sai rằng hiệu quả bằng 0. Ngược lại, khi mẫu số dương nhưng tử số bằng 0, tỷ lệ 0% có thể hoàn toàn hợp lệ. Với biên lợi nhuận, doanh thu bằng 0 cũng cần xử lý riêng, kể cả khi lợi nhuận âm.

### Những lỗi có thể phát hiện bằng câu hỏi đơn giản

| Dấu hiệu | Câu hỏi kiểm tra |
|---|---|
| “Tỷ lệ chuyển đổi” vượt 100% | Tử số có thật sự là số phiên duy nhất thuộc mẫu số không? |
| AOV tổng khác xa phép tính từ doanh thu và số đơn | Dashboard có đang lấy trung bình AOV theo ngày/khu vực không? |
| Doanh thu tăng sau khi nối với bảng sản phẩm | Một đơn có bị nhân lên nhiều dòng do quan hệ một-nhiều không? |
| KPI của hai nhóm không so sánh được | Có cùng điều kiện loại trừ, mốc thời gian và đơn vị không? |
| Báo cáo tháng trước thay đổi sau vài ngày | Hoàn tiền hoặc trạng thái đơn được ghi nhận trễ? Quy tắc chốt là gì? |

## 10. Bài thực hành: tính lại bốn chỉ số từ dữ liệu hai khu vực

Một doanh nghiệp có dữ liệu tháng 11/2026 như sau. Tất cả khoản tiền tính theo **triệu VND**, doanh thu và giá vốn chỉ liên quan đến **đơn hoàn tất**; phiên có đơn là tập con của phiên hợp lệ cùng khu vực. Không có khách/phiên trùng giữa hai khu vực trong ví dụ.

| Dữ liệu | Khu vực Đông | Khu vực Tây |
|---|---:|---:|
| Số đơn hoàn tất | 80 | 20 |
| Tiền hàng trước giảm giá | 120 | 20 |
| Giảm giá phân bổ | 10 | 2 |
| Hoàn tiền một phần | 6 | 0 |
| Giá vốn | 70 | 12 |
| Phiên truy cập hợp lệ | 4.000 | 1.000 |
| Phiên có ít nhất một đơn đặt | 80 | 30 |

**Yêu cầu:**

1. Tính **doanh thu thuần**, **AOV**, **biên lợi nhuận gộp** của từng khu vực.
2. Tính **tỷ lệ chuyển đổi phiên** của từng khu vực.
3. Tính bốn chỉ số tương ứng cho **toàn doanh nghiệp**. Giải thích vì sao không lấy trung bình đơn giản AOV và các tỷ lệ của Đông và Tây.
4. Viết đơn vị cho từng kết quả và cho biết cần làm gì khi mẫu số bằng 0.

### Đáp án để tự đối chiếu

| Chỉ số | Khu vực Đông | Khu vực Tây | Toàn doanh nghiệp |
|---|---:|---:|---:|
| Doanh thu thuần | 104 triệu VND | 18 triệu VND | **122 triệu VND** |
| AOV | 1,30 triệu VND/đơn | 0,90 triệu VND/đơn | **1,22 triệu VND/đơn** |
| Lợi nhuận gộp | 34 triệu VND | 6 triệu VND | **40 triệu VND** |
| Biên lợi nhuận gộp | 32,69% | 33,33% | **32,79%** |
| Tỷ lệ chuyển đổi phiên | 2,00% | 3,00% | **2,20%** |

Kiểm tra các phép tính tổng:

- **AOV chung = (104 + 18) / (80 + 20) = 1,22 triệu VND/đơn.**
- **Biên lợi nhuận gộp chung = (34 + 6) / (104 + 18) ≈ 32,79%.**
- **Tỷ lệ chuyển đổi phiên chung = (80 + 30) / (4.000 + 1.000) = 2,20%.**

Nếu một khu vực không có đơn hoàn tất, AOV của riêng khu vực ấy là **N/A**; phần doanh thu và số đơn hợp lệ từ khu vực khác vẫn có thể đóng góp vào kết quả chung theo quy tắc tổng hợp. Người thiết kế nên giữ giá trị gốc đủ chính xác và chỉ làm tròn tại phần hiển thị.

## 11. Ghi nhớ khi chuẩn hóa bộ chỉ số BI

Một chỉ số được định nghĩa tốt phải cho phép người khác **lần từ tên KPI về từng bản ghi nguồn**, tính lại kết quả và giải thích được sự khác biệt. Trước khi đưa KPI vào báo cáo ra quyết định, hãy bảo đảm:

- **Công thức** trả lời đúng câu hỏi nghiệp vụ.
- **Tử số và mẫu số** có điều kiện, độ hạt, thời điểm ghi nhận và quy tắc loại trừ minh bạch.
- **Đơn vị** rõ ràng, nhất quán từ nguồn đến biểu đồ.
- **Tỷ lệ và bình quân** được tính lại từ các thành phần phù hợp ở mọi mức tổng hợp.
- **Trường hợp không xác định** được xử lý đúng, không ngụy tạo thành số 0.

Đó là nền tảng để một chỉ số có thể dùng nhất quán trên bảng tính, mô hình dữ liệu và các bảng điều khiển quản trị.
