# Xử lý tỷ lệ, trung bình có trọng số và nguy cơ tổng hợp sai

> **Chương:** Chỉ số kinh doanh  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa KPI, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo trong Excel, Power BI, Tableau hoặc Looker.

Một dashboard có thể hiển thị từng hàng đúng mà **tổng ở cuối bảng vẫn sai**. Lỗi thường xuất hiện khi lấy trung bình các tỷ lệ phần trăm, cộng các tỷ lệ theo tháng, hoặc lấy trung bình không trọng số của những nhóm có quy mô khác nhau. Người phân tích cần hiểu **đơn vị đo, tử số, mẫu số và mức hạt dữ liệu** trước khi chọn phép tổng hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt số đo **cộng được**, số đo **không cộng được** và số đo chỉ cộng được theo một số chiều.
2. Tính đúng tỷ lệ tổng từ **tổng tử số / tổng mẫu số**, thay vì lấy trung bình tùy tiện của các tỷ lệ con.
3. Tính và giải thích trung bình có trọng số; biết khi nào có thể dùng mẫu số làm trọng số và khi nào cần định nghĩa trọng số khác.
4. Nhận diện hiện tượng thay đổi cơ cấu nhóm, trường hợp nghịch lý Simpson, dữ liệu trùng sau phép nối và phép đếm người dùng duy nhất.
5. Thiết kế KPI và phép kiểm tra trong SQL, Excel, Power BI, Tableau hoặc Looker để các bảng, bộ lọc và tổng phụ nhất quán.

## 2. Bắt đầu bằng ý nghĩa của số đo

Trước khi tổng hợp một cột, hãy hỏi: **mỗi dòng biểu diễn điều gì, con số dùng đơn vị nào, và cộng qua chiều nào có ý nghĩa?**

| Loại số đo | Ví dụ | Có thể làm gì khi tổng hợp? | Điều cần chú ý |
|---|---|---|---|
| **Cộng được (additive)** | Số đơn hợp lệ, số sản phẩm bán, doanh thu trên các giao dịch không trùng | Cộng theo cửa hàng, sản phẩm, ngày, nếu cùng định nghĩa và tập bản ghi không chồng lấn | Một đơn bị lặp sau khi JOIN có thể khiến tổng sai. |
| **Không cộng được (non-additive)** | Tỷ lệ chuyển đổi, biên lợi nhuận %, giá bán bình quân, số người dùng duy nhất theo ngày | Tính lại từ thành phần gốc ở mức tổng mong muốn | Không cộng hoặc lấy trung bình đơn giản các tỷ lệ; số người dùng duy nhất không cộng được qua ngày nếu có người xuất hiện nhiều ngày. |
| **Chỉ cộng được theo một số chiều (semi-additive)** | Số dư tài khoản, tồn kho cuối ngày, lượng thuê bao tại một thời điểm | Có thể cộng giữa các cửa hàng/tài khoản tại **cùng mốc thời gian** nếu không trùng | Cộng tồn kho ngày 1 + ngày 2 thường không phải “tồn kho tháng”. |

Một **tỷ lệ (rate/ratio)** nói về mối quan hệ giữa hai đại lượng. Ví dụ:

\[
\text{Tỷ lệ chuyển đổi}=\frac{\text{Số phiên có chuyển đổi}}{\text{Tổng số phiên đủ điều kiện}}
\]

\[
\text{Giá trị đơn hàng bình quân (AOV)}=\frac{\text{Doanh thu đơn hàng hợp lệ}}{\text{Số đơn hàng hợp lệ}}
\]

\[
\text{Biên lợi nhuận gộp}=\frac{\text{Doanh thu thuần}-\text{Giá vốn}}{\text{Doanh thu thuần}}
\]

Các công thức chỉ đúng trong phạm vi **định nghĩa nghiệp vụ đã chốt**. Chẳng hạn “phiên có chuyển đổi” phải quy định thế nào là chuyển đổi, khoảng thời gian và việc một phiên phát sinh nhiều đơn có được tính một hay nhiều lần. AOV phải quy định đơn hủy, hoàn hàng, thuế và giảm giá; “biên lợi nhuận” cần phân biệt với **tỷ lệ cộng lãi trên giá vốn (markup)** vì mẫu số khác nhau.

### 2.1. Ba câu hỏi bắt buộc với một KPI tỷ lệ

1. **Tử số là gì?** Có cùng đơn vị/tập đối tượng với mẫu số hay không? Ví dụ, phiên có chuyển đổi phải thuộc tập phiên đủ điều kiện.
2. **Mẫu số là gì?** Đếm phiên, người dùng duy nhất, số đơn, số sản phẩm hay giờ làm việc? Nếu mẫu số bằng 0 thì báo cáo trả kết quả gì?
3. **Mức hạt và kỳ đo là gì?** Một dòng cho mỗi phiên, mỗi đơn, hay mỗi ngày–kênh? Ngày sự kiện xác định theo múi giờ nào? Các nhóm có loại trừ nhau không?

Đặt tên KPI là “tỷ lệ chuyển đổi” nhưng không trả lời được ba câu này thì chưa đủ điều kiện đưa lên dashboard quản trị.

## 3. Vì sao không được lấy trung bình các tỷ lệ tùy tiện?

Giả sử hai kênh marketing có số liệu **minh họa** của cùng một tháng; mỗi phiên chỉ thuộc một kênh và mỗi phiên có tối đa một trạng thái “đã chuyển đổi”:

| Kênh | Phiên đủ điều kiện | Phiên có chuyển đổi | Tỷ lệ kênh |
|---|---:|---:|---:|
| A | 100 | 40 | 40% |
| B | 900 | 90 | 10% |
| **Toàn bộ** | **1.000** | **130** | **13%** |

Nếu lấy trung bình đơn giản:

\[
\frac{40\%+10\%}{2}=25\%
\]

Con số **25% sai** khi trả lời “có bao nhiêu phần trăm trong **1.000 phiên** đã chuyển đổi?”, vì kênh A chỉ chiếm 100 phiên còn kênh B có 900 phiên.

Tỷ lệ toàn bộ phải tính lại bằng:

\[
R_{\text{toàn bộ}}=\frac{40+90}{100+900}=\frac{130}{1000}=\boxed{13\%}
\]

Có thể diễn giải dưới dạng **trung bình có trọng số theo mẫu số**:

\[
R_{\text{toàn bộ}}=
\frac{100\times 40\%+900\times10\%}{100+900}=13\%
\]

Nếu mục tiêu thực sự là “tỷ lệ trung bình của **một kênh được chọn ngẫu nhiên, mỗi kênh có trọng số như nhau**”, 25% có thể là chỉ số phù hợp. Nhưng tên và câu hỏi kinh doanh phải nói rõ đó là **trung bình giữa các kênh**, không phải tỷ lệ chuyển đổi của toàn bộ phiên.

### 3.1. Quy tắc tổng quát: tỷ lệ của tổng

Với các nhóm **không chồng lấn**, dùng cùng định nghĩa, cùng kỳ và cùng đơn vị:

\[
r_i=\frac{n_i}{d_i},\qquad
R=\frac{\sum_i n_i}{\sum_i d_i}
=\frac{\sum_i d_i r_i}{\sum_i d_i}
\]

Trong đó \(n_i\) là tử số và \(d_i\) là mẫu số của nhóm \(i\). Đẳng thức trung bình trọng số yêu cầu mẫu số khác 0 khi viết từng \(r_i\); khi tính **tỷ lệ tổng**, có thể cộng trực tiếp các thành phần hợp lệ rồi chia một lần.

Điều kiện quan trọng:

- Các nhóm có **cùng định nghĩa KPI**, không thay đổi cách đếm giữa các cửa hàng/tháng.
- Tử số, mẫu số thuộc **cùng phạm vi lọc và mốc thời gian**.
- Mỗi đối tượng được tính đúng số lần theo đặc tả; các nhóm cộng lại phải phản ánh đúng tổng thể.
- Mẫu số dùng làm trọng số có ý nghĩa và, với tỷ lệ phần trăm thông thường, là các lượng **không âm**. Trường hợp mẫu số âm (ví dụ một số số đo tài chính sau điều chỉnh) phải phân tích theo định nghĩa riêng.

**Không lấy trung bình của cột % đã làm tròn** nếu có sẵn tử số và mẫu số gốc. Làm tròn chỉ dành cho hiển thị.

## 4. Trung bình có trọng số: chọn trọng số theo câu hỏi

Trung bình có trọng số của các giá trị \(x_i\) với trọng số \(w_i\) là:

\[
\bar{x}_w=\frac{\sum_i w_i x_i}{\sum_i w_i}
\]

Với trung bình số học thông thường, mọi trọng số bằng nhau. Trong báo cáo kinh doanh, trọng số có thể là số đơn, số sản phẩm, số phản hồi hợp lệ, giờ hoạt động, doanh thu hoặc một đại lượng khác **được xác định trước trong đặc tả**.

### 4.1. Ví dụ: AOV qua hai tháng

Giả sử các đơn hợp lệ không bị trùng giữa hai tháng:

| Tháng | Số đơn | Doanh thu hợp lệ (VND) | AOV (VND/đơn) |
|---|---:|---:|---:|
| Tháng 1 | 20 | 4.000.000 | 200.000 |
| Tháng 2 | 80 | 20.000.000 | 250.000 |
| **Cả hai tháng** | **100** | **24.000.000** | **240.000** |

Trung bình đơn giản hai AOV là \((200.000+250.000)/2=225.000\) VND/đơn, nhưng **AOV trên 100 đơn thực tế** là:

\[
\frac{4.000.000+20.000.000}{20+80}
=\frac{20\times200.000+80\times250.000}{100}
=\boxed{240.000\ \text{VND/đơn}}
\]

Trọng số đúng ở đây là **số đơn**, bởi mỗi giá trị AOV đại diện cho trung bình của một nhóm đơn. Trọng số “số tháng” bằng nhau sẽ trả lời một câu hỏi khác: “trung bình AOV của một tháng”.

### 4.2. Ví dụ: giá bán bình quân theo số lượng

Một cửa hàng bán 100 sản phẩm loại X với giá thực nhận 50.000 VND/sản phẩm và 10 sản phẩm loại Y với giá 200.000 VND/sản phẩm.

- Giá bình quân giữa **hai mức giá niêm kê** là \((50.000+200.000)/2=125.000\) VND, nếu hai loại được coi là ngang trọng số.
- **Giá thực nhận bình quân của 110 sản phẩm bán ra** là \((100\times50.000+10\times200.000)/110=7.000.000/110\approx63.636,36\) VND/sản phẩm.

Do đó, nếu chỉ có cột “đơn giá bình quân theo SKU” và muốn tính bình quân toàn cửa hàng, phải mang theo **số lượng** hoặc **doanh thu và số lượng gốc**. Không đủ thông tin nếu chỉ lưu các giá bình quân đã làm tròn.

### 4.3. Trọng số phải cùng ý nghĩa ở mọi cấp

Nếu muốn tổng hợp giá trị bình quân của một nhóm con từ nhiều nhóm nhỏ, có thể sử dụng **trung bình có trọng số của trung bình nhóm nhỏ** nếu:

- Mỗi bình quân nhỏ được tính trên cùng một đại lượng;
- Trọng số nhỏ đúng bằng số quan sát/độ lớn đã dùng để tính trung bình nhỏ;
- Không có quan sát bị đếm hai lần giữa các nhóm;
- Có đủ độ chính xác của giá trị và trọng số.

Ví dụ, giá trung bình của từng cửa hàng có thể gộp theo **số lượng bán**. Nhưng “trung bình giá theo cửa hàng” không nhất thiết gộp theo **doanh thu**, vì phép đó mô tả một chỉ số khác và có thể làm thiên lệch kết quả.

## 5. Nhận diện chỉ số không cộng được theo nhiều cấp

| KPI | Tổng hợp đúng khi nhóm không chồng lấn | Phép làm sai thường gặp |
|---|---|---|
| Tỷ lệ chuyển đổi | Tổng phiên có chuyển đổi / tổng phiên đủ điều kiện | `AVERAGE` cột tỷ lệ theo kênh hoặc `SUM` các tỷ lệ ngày |
| AOV | Tổng doanh thu hợp lệ / số đơn hợp lệ | Lấy trung bình AOV các cửa hàng không tính số đơn |
| Biên lợi nhuận gộp % | Tổng lợi nhuận gộp / tổng doanh thu thuần | Trung bình phần trăm biên lợi nhuận theo SKU không tính doanh thu |
| Tỷ lệ sản phẩm lỗi | Tổng số sản phẩm lỗi / tổng số sản phẩm đã kiểm tra | Trung bình tỷ lệ lỗi theo ca khi số lượng kiểm tra khác nhau |
| Giá bán bình quân mỗi đơn vị | Tổng tiền bán hợp lệ / tổng số đơn vị bán | Trung bình đơn giá theo SKU không tính số lượng |
| Số người dùng duy nhất | Đếm **distinct** từ mã người dùng trên phạm vi cần xem | Cộng DAU của nhiều ngày thành MAU/WAU |
| Tồn kho cuối kỳ | Lấy giá trị tại thời điểm chốt phù hợp, rồi cộng theo địa điểm không trùng | Cộng tồn kho của tất cả các ngày trong kỳ |

### 5.1. Trường hợp đếm DISTINCT không có mẫu số cộng được

Ngày thứ Hai có 100 người dùng duy nhất; ngày thứ Ba có 120 người dùng duy nhất; **60 người có mặt ở cả hai ngày**.

\[
\text{Người dùng duy nhất của hai ngày}=100+120-60=\boxed{160}
\]

Không thể lấy \(100+120=220\) để gọi là “người dùng duy nhất trong hai ngày”. Khi tổng hợp từ ngày lên tuần/tháng, phải có định danh để **đếm lại distinct ở mức mới**, hoặc có một cấu trúc dữ liệu được thiết kế riêng cho phép ước lượng/hợp nhất tập hợp và nêu rõ sai số.

Nếu tỷ lệ của bạn dùng “người dùng duy nhất” làm mẫu số, quy tắc **cộng mẫu số rồi chia** chỉ áp dụng khi các tập người dùng của các nhóm **không giao nhau**. Các ngày liên tiếp có thể dùng chung người dùng nên cần tính lại từ dữ liệu đủ chi tiết. Đây là giới hạn quan trọng của công thức trung bình có trọng số, không phải lỗi của công cụ dashboard.

### 5.2. Chỉ số theo cohort và thời gian

Ví dụ tỷ lệ giữ chân ngày thứ 7 có tử số là số người trong **cohort đăng ký cùng ngày** quay lại vào ngày thứ 7, mẫu số là số người đủ điều kiện trong cohort ấy. Muốn gộp nhiều cohort, cần dùng đúng tử số và mẫu số của từng cohort, bảo đảm tất cả đã đủ thời gian quan sát ngày thứ 7. Không gộp cohort chưa đến ngày thứ 7 như nhóm có tỷ lệ 0%.

Nếu đang xem diễn biến hàng ngày, trung bình tỷ lệ giữ chân của các cohort bằng nhau có thể phục vụ câu hỏi “cohort điển hình ra sao?”, trong khi **tỷ lệ giữ chân tổng số người** cần trọng số theo số người đủ điều kiện. Hai câu hỏi đều có thể hợp lệ, nhưng phải đặt tên khác nhau.

## 6. Nguy cơ tổng hợp sai do cơ cấu nhóm: nghịch lý Simpson

Một nhóm có hiệu suất cao hơn **trong từng phân khúc** vẫn có thể có tỷ lệ tổng thấp hơn nhóm khác, do số lượng quan sát dồn vào những phân khúc có mức nền khác nhau. Hiện tượng này thường được gọi là **nghịch lý Simpson**.

Giả sử hai chiến dịch A và B có số phiên truy cập; các phiên chia thành hai nhóm **không chồng lấn**:

| Nhóm phiên | Chiến dịch A (chuyển đổi/phiên) | Tỷ lệ A | Chiến dịch B (chuyển đổi/phiên) | Tỷ lệ B |
|---|---|---:|---|---:|
| Khách quay lại | 9/10 | **90%** | 80/100 | 80% |
| Khách mới | 20/100 | **20%** | 1/10 | 10% |
| **Toàn bộ** | **29/110** | **26,36%** | **81/110** | **73,64%** |

**A cao hơn B trong từng nhóm**: 90% so với 80% ở khách quay lại, và 20% so với 10% ở khách mới. Nhưng xét toàn bộ, **B cao hơn A** vì B có nhiều phiên từ khách quay lại, là nhóm dễ chuyển đổi hơn.

Điều rút ra:

- Tỷ lệ tổng trong bảng vẫn **đúng về mặt số học**. Vấn đề là dùng tổng này để kết luận “B có phương pháp tốt hơn A” mà không xét cơ cấu.
- Khi so sánh hiệu quả giữa cửa hàng, kênh, nhân viên hoặc giai đoạn, nên kiểm tra các chiều liên quan như loại khách, nguồn truy cập, khu vực, mùa vụ và độ khó của ca xử lý.
- Nếu cần so sánh “cùng cơ cấu khách”, hãy thống nhất một **bộ trọng số tham chiếu** hoặc phân tích theo từng phân khúc; ghi rõ đây là tỷ lệ **đã chuẩn hóa cơ cấu**, khác tỷ lệ thực tế.
- Sự đảo chiều chưa đủ chứng minh quan hệ nhân quả. Có thể còn sai lệch chọn mẫu, khác biệt phân bổ chiến dịch hoặc yếu tố chưa được đo.

Trong dashboard, chỉ hiển thị một KPI “tỷ lệ chuyển đổi toàn chiến dịch” có thể che khuất sự khác nhau trong thành phần người dùng. Khi quyết định ngân sách, nên cho phép xem đồng thời **tỷ lệ, số phiên và cơ cấu phân khúc**.

## 7. Sai do mức hạt và phép nối dữ liệu

Kể cả công thức `SUM(doanh_thu) / COUNT(DISTINCT don_hang)` cũng có thể sai nếu dữ liệu doanh thu bị nhân lên trong phép nối.

Giả sử bảng `orders` có:

| order_id | order_total_vnd |
|---|---:|
| O-1 | 100.000 |
| O-2 | 200.000 |

Và bảng `order_items` có hai dòng sản phẩm thuộc O-1, một dòng thuộc O-2. Khi `JOIN` đơn hàng với dòng sản phẩm, trường `order_total_vnd` bị lặp:

| order_id | item | order_total_vnd sau JOIN |
|---|---|---:|
| O-1 | X | 100.000 |
| O-1 | Y | 100.000 |
| O-2 | Z | 200.000 |

- AOV **đúng từ bảng đơn hàng**: \((100.000+200.000)/2=\boxed{150.000}\) VND/đơn.
- AOV **sai nếu cộng order_total sau JOIN**: \((100.000+100.000+200.000)/2=200.000\) VND/đơn, dù `COUNT(DISTINCT order_id)` vẫn bằng 2.

Biện pháp:

1. Viết rõ **hạt dữ liệu** của từng bảng: một dòng/đơn hay một dòng/chi tiết đơn.
2. Tổng hợp tại hạt phù hợp **trước khi nối**, hoặc dùng một fact có hạt đúng cho KPI.
3. Kiểm tra số dòng, khóa duy nhất và tổng trước/sau JOIN; nếu JOIN làm nhân bản fact, sửa quan hệ hoặc cách tính.
4. Chỉ dùng tổng từ các bảng đã có quy tắc phân bổ hợp lệ; `DISTINCT` trên một cột không thể sửa mọi lỗi nhân doanh thu.

Tương tự, nếu một phiên được gán đồng thời cho nhiều chiến dịch, cộng số phiên của từng chiến dịch sẽ đếm trùng. Phải chốt quy tắc **phân bổ duy nhất** hoặc chỉ rõ KPI là số lượt được gán, không phải số phiên duy nhất.

## 8. Mẫu số bằng 0, dữ liệu thiếu và làm tròn

| Tình huống | Cách biểu diễn/kiểm tra khuyến nghị | Vì sao? |
|---|---|---|
| Tử số = 0, mẫu số = 100 | **0%** | Có 100 cơ hội hợp lệ nhưng không có chuyển đổi. |
| Tử số = 0, mẫu số = 0 | **Không xác định** (`NULL`/`BLANK` hoặc “N/A”) | Không có cơ sở để xác định tỷ lệ; hiển thị 0% sẽ tạo hiểu nhầm. |
| Tử số = 3, mẫu số = 0 với tỷ lệ chuyển đổi | **Lỗi dữ liệu/định nghĩa**, không tính tỷ lệ | Tử số không thể lớn hơn 0 khi không có phiên đủ điều kiện. |
| Tử số lớn hơn mẫu số trong KPI chuyển đổi phiên | **Kiểm tra lỗi** nếu quy định một phiên chỉ được chuyển đổi tối đa một lần | Có thể do trùng dòng, khác hạt hoặc đếm số đơn thay vì số phiên chuyển đổi. |
| Một tỷ lệ được tính từ 1/2 phiên | Hiển thị **50%** cùng số phiên **2** | Mẫu nhỏ có độ bất định lớn; tỷ lệ cao không chắc phản ánh hiệu quả bền vững. |
| Nhóm thiếu nguồn dữ liệu | Gắn trạng thái **thiếu/chưa cập nhật** và quy tắc loại trừ | `NULL` không tự động có nghĩa là 0. |
| Tỷ lệ con đã làm tròn 1 chữ số thập phân | Tính tổng từ tử/mẫu gốc rồi mới làm tròn | Trung bình các tỷ lệ làm tròn tích lũy sai số. |

**Lưu ý về trọng số âm:** trong các chỉ số có doanh thu âm do hoàn/điều chỉnh, phép “trung bình có trọng số theo doanh thu” không còn cách hiểu trực quan như trọng số không âm. Nên tính KPI tài chính từ **tổng các thành phần được định nghĩa** (doanh thu, chi phí, lợi nhuận) và quyết định riêng cách thể hiện kỳ âm/0; không tự ép tỷ lệ vào khoảng 0–100%.

**Phân biệt phần trăm và điểm phần trăm:** tỷ lệ tăng từ 10% lên 13% là **tăng 3 điểm phần trăm**, tương ứng **tăng tương đối 30%** vì \((13-10)/10=30\%\). Ghi “tăng 3%” là mơ hồ và thường sai khi diễn giải xu hướng tỷ lệ.

## 9. Chuẩn hóa KPI trước khi đưa vào mô hình BI

Một mục trong **từ điển chỉ số (metric catalog)** nên có:

| Trường đặc tả | Ví dụ với tỷ lệ chuyển đổi phiên |
|---|---|
| Mã và tên | `KPI-CONV-01` — Tỷ lệ phiên có chuyển đổi |
| Câu hỏi kinh doanh | Trong các phiên đủ điều kiện, tỷ lệ phiên có ít nhất một đơn hợp lệ là bao nhiêu? |
| Tử số | `converted_sessions` — số phiên đủ điều kiện có ít nhất một đơn hợp lệ, đếm phiên **một lần** |
| Mẫu số | `eligible_sessions` — số phiên đủ điều kiện theo phạm vi đã chốt |
| Công thức tổng | `SUM(converted_sessions) / NULLIF(SUM(eligible_sessions), 0)` khi các dòng là tập phiên **không trùng** |
| Hạt dữ liệu | Một dòng / ngày / kênh có phân bổ duy nhất, hoặc một dòng/phiên ở dữ liệu gốc |
| Chiều phân tích | Ngày, kênh, khu vực, loại khách; quy tắc phân bổ kênh phải nhất quán |
| Thời gian | Ngày bắt đầu phiên theo `Asia/Ho_Chi_Minh`; khoảng kỳ **bao gồm đầu, không bao gồm cuối** |
| Bộ lọc/ngoại lệ | Loại phiên bot/thử nghiệm theo danh sách và quy tắc thống nhất; ghi rõ phiên từ kênh chưa xác định |
| Trường hợp mẫu số 0 | Trả giá trị rỗng, hiển thị “N/A”, không ghi 0% |
| Định dạng | Lưu tỷ lệ dạng số thập phân, ví dụ `0.13`; hiển thị `13,00%` theo chuẩn hiển thị |
| Kiểm tra chất lượng | `0 <= converted_sessions <= eligible_sessions`; không âm, không trùng phiên, theo dõi dữ liệu trễ |
| Chủ sở hữu/phê duyệt | Bộ phận sở hữu KPI phê duyệt; BI triển khai và đối soát |
| Nguồn, lịch cập nhật | Nguồn phiên/đơn được chuẩn hóa; ghi snapshot, chu kỳ làm mới và phiên bản công thức |

Khi người dùng lọc báo cáo theo kênh hoặc tháng, phép tính **phải chạy lại trong ngữ cảnh bộ lọc đó**. Không nên chỉ lưu một cột phần trăm theo ngày rồi đem `AVERAGE` ở mọi cấp. Nếu nguồn chỉ có tỷ lệ đã làm tròn mà không còn tử số, mẫu số hoặc dữ liệu chi tiết, thường **không đủ thông tin để tính tỷ lệ tổng chính xác**.

## 10. Triển khai nhất quán trên Excel, SQL và công cụ dashboard

### 10.1. SQL: giữ tử số và mẫu số đến bước cuối

Giả sử bảng `daily_channel_metrics` có một dòng cho mỗi cặp `report_date, channel`, chứa `converted_sessions` và `eligible_sessions`. Mỗi phiên được phân bổ đúng một ngày và một kênh, các dòng không trùng nhau:

~~~sql
SELECT
    channel,
    SUM(converted_sessions) AS converted_sessions,
    SUM(eligible_sessions) AS eligible_sessions,
    1.0 * SUM(converted_sessions)
      / NULLIF(SUM(eligible_sessions), 0) AS conversion_rate
FROM daily_channel_metrics
WHERE report_date >= DATE '2026-11-01'
  AND report_date < DATE '2026-12-01'
GROUP BY channel;
~~~

`NULLIF(..., 0)` ngăn phép chia cho 0; `1.0 *` tránh phép chia nguyên ở nhiều hệ quản trị SQL. Cú pháp kiểu `DATE` và cách xử lý decimal có thể khác theo hệ cơ sở dữ liệu, nên kiểm tra trong môi trường triển khai. Muốn có tỷ lệ toàn bộ các kênh, tổng tử số và mẫu số **không nhóm theo channel**; không lấy trung bình cột `conversion_rate` của kết quả trên.

### 10.2. Excel: tính tỷ lệ tổng từ các ô số đếm

Giả sử dòng 2–3 là hai kênh, **cột B** ghi phiên có chuyển đổi và **cột C** ghi phiên đủ điều kiện. Ô tỷ lệ tổng:

~~~excel
=IF(SUM(C2:C3)=0,"",SUM(B2:B3)/SUM(C2:C3))
~~~

Định dạng ô dưới dạng `Percentage` sau khi tính. Một số thiết lập ngôn ngữ Excel dùng dấu `;` thay dấu `,` để phân tách đối số. Trong PivotTable, nếu trường tỷ lệ đã được tính sẵn ở từng dòng, không dùng chế độ **Average** cho tổng phụ; thay vào đó tạo phép tính từ **SUM tử số / SUM mẫu số** ở đúng phạm vi tổng hợp.

### 10.3. Power BI: dùng measure trong ngữ cảnh bộ lọc

~~~dax
Converted Sessions = SUM('Traffic'[converted_sessions])
Eligible Sessions = SUM('Traffic'[eligible_sessions])
Conversion Rate =
    DIVIDE([Converted Sessions], [Eligible Sessions], BLANK())
~~~

Khi đặt measure `Conversion Rate` trên bảng theo kênh, thẻ KPI tổng, hoặc thay đổi bộ lọc ngày, Power BI sẽ tính lại tổng hai thành phần trong **filter context** tương ứng. Đừng thay bằng `AVERAGE('Traffic'[daily_conversion_rate])` nếu muốn tỷ lệ của toàn bộ phiên.

### 10.4. Tableau và Looker: bảo đảm phép tính diễn ra sau tổng hợp

Trong Tableau, phép tính tổng hợp tương đương:

~~~text
IF SUM([eligible_sessions]) = 0 THEN NULL
ELSE SUM([converted_sessions]) / SUM([eligible_sessions])
END
~~~

Trong Looker, có thể xây hai measure tổng `converted_sessions` và `eligible_sessions` trên một mô hình có hạt đúng, rồi định nghĩa measure tỷ lệ dựa trên **hai measure tổng**, có xử lý mẫu số 0. Cần xem xét fanout từ quan hệ join, quy tắc phân quyền và cách tổng phụ được tạo. Công cụ chỉ giúp triển khai; trách nhiệm về hạt, quan hệ và ý nghĩa KPI vẫn thuộc về thiết kế dữ liệu.

## 11. Kiểm tra tỷ lệ và trung bình trọng số trước khi phát hành

Nên chuẩn bị **bộ dữ liệu nhỏ có đáp án độc lập**, gồm những trường hợp đặc biệt:

| Mã kiểm tra | Đầu vào/điều kiện | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Kênh A: 40/100; kênh B: 90/900. Xem từng kênh và tổng. | A = **40%**, B = **10%**, tổng = **13%**; tuyệt đối không hiện 25% ở KPI tổng. |
| **AC-02** | Lọc chỉ kênh B. | Tổng tỷ lệ = **90/900 = 10%**, không giữ 13% từ trạng thái trước. |
| **AC-03** | Tháng 1: 20 đơn/4.000.000 VND; tháng 2: 80 đơn/20.000.000 VND. | AOV hai tháng = **240.000 VND/đơn**, không phải 225.000. |
| **AC-04** | Một nhóm có 0 phiên và 0 chuyển đổi. | Tỷ lệ hiển thị **N/A**/`BLANK`, kèm 0 phiên; không hiển thị 0% như kết quả thực đo. |
| **AC-05** | Nhóm có 3 chuyển đổi nhưng 0 phiên đủ điều kiện. | Phát hiện lỗi dữ liệu hoặc sai định nghĩa; không tính tỷ lệ hợp lệ. |
| **AC-06** | Hai ngày có 100 và 120 người dùng duy nhất, trùng 60 người. | Distinct toàn kỳ = **160**, không phải 220. |
| **AC-07** | Hai đơn 100.000 và 200.000 VND; đơn thứ nhất có 2 dòng sản phẩm. | AOV sau xử lý JOIN vẫn **150.000 VND/đơn**; doanh thu tổng = 300.000, không thành 400.000. |
| **AC-08** | Thay đổi bộ lọc tháng, kênh hoặc phân khúc; tải lại dashboard. | KPI tổng và các dòng chi tiết sử dụng **cùng dữ liệu, cùng bộ lọc, cùng snapshot**, tổng tử/mẫu đối soát đúng. |

Các kiểm tra nên lưu **mã KPI, phiên bản công thức, dữ liệu thử, thời gian snapshot, kết quả mong đợi, kết quả thực tế, trạng thái PASS/FAIL và bằng chứng**. Ngoài đối soát số học, cần kiểm tra quyền xem: một người không được cấp dữ liệu của kênh/cửa hàng khác thì KPI tổng của họ cũng không được tiết lộ phần dữ liệu bị hạn chế.

## 12. Bài tập vận dụng: chọn cách tổng hợp phù hợp

Một doanh nghiệp có dữ liệu truy cập website **giả lập** sau. Mỗi phiên được gán chính xác một kênh và một tháng theo giờ Việt Nam; `converted_sessions` đếm số phiên có ít nhất một đơn hợp lệ, không đếm số đơn.

| Tháng | Kênh | Phiên đủ điều kiện | Phiên có chuyển đổi |
|---|---|---:|---:|
| 11/2026 | Organic | 1.200 | 96 |
| 11/2026 | Paid | 300 | 60 |
| 12/2026 | Organic | 800 | 80 |
| 12/2026 | Paid | 700 | 70 |

**Yêu cầu thực hành:**

1. Tính tỷ lệ chuyển đổi của từng kênh từng tháng.
2. Tính tỷ lệ chuyển đổi **toàn website** riêng tháng 11, riêng tháng 12 và của **hai tháng gộp lại**.
3. Tính tỷ lệ chuyển đổi của Organic và Paid khi gộp hai tháng. So sánh với phép trung bình đơn giản của bốn tỷ lệ theo dòng; giải thích vì sao chênh lệch.
4. Viết một công thức hoặc measure cho phép tổng hợp đúng dù người dùng đổi bộ lọc tháng/kênh.
5. Giả sử cùng một phiên xuất hiện ở cả Organic và Paid do lỗi gán nguồn. Trình bày vì sao các tổng hiện tại có thể sai và đề xuất bước kiểm tra dữ liệu trước khi phát hành.

### Gợi ý tự đối chiếu

- **Từng dòng:** tháng 11 Organic \(96/1200=8\%\); tháng 11 Paid \(60/300=20\%\); tháng 12 Organic \(80/800=10\%\); tháng 12 Paid \(70/700=10\%\).
- **Tháng 11:** \(156/1500=\boxed{10,4\%}\). **Tháng 12:** \(150/1500=\boxed{10\%}\).
- **Hai tháng:** \((96+60+80+70)/(1200+300+800+700)=306/3000=\boxed{10,2\%}\).
- **Theo kênh hai tháng:** Organic \(176/2000=8,8\%\); Paid \(130/1000=13\%\). Trung bình đơn giản bốn tỷ lệ là \((8+20+10+10)/4=12\%\), không phải tỷ lệ của 3.000 phiên.
- Công thức chuẩn là `SUM(converted_sessions) / SUM(eligible_sessions)` có xử lý mẫu số 0; các tổng phải được tính lại sau mỗi bộ lọc. Nếu một phiên có nhiều kênh, cần kiểm tra mã phiên, quy tắc phân bổ kênh và khử trùng theo đúng hạt trước khi cộng.

## 13. Ghi nhớ khi thiết kế KPI kinh doanh

- Tỷ lệ là **quan hệ giữa hai tổng**, không phải một số phần trăm có thể cộng tùy ý.
- Trung bình có trọng số chỉ có ý nghĩa khi **trọng số phản ánh đúng đơn vị quan sát và câu hỏi kinh doanh**.
- Đối với các nhóm không chồng lấn và tỷ lệ cùng định nghĩa, **tổng tử / tổng mẫu = trung bình tỷ lệ nhóm theo trọng số mẫu số**.
- Với người dùng duy nhất, cohort, số dư theo thời điểm, dữ liệu có JOIN hoặc nhóm chồng lấn, cần **tính lại ở hạt thích hợp**; không máy móc cộng các số đã tổng hợp.
- Tỷ lệ tổng có thể thay đổi do **cơ cấu nhóm** ngay cả khi từng phân khúc không xấu đi; nên đọc tỷ lệ cùng với số lượng và thành phần mẫu.
- Quy định rõ **mẫu số 0, dữ liệu thiếu, làm tròn, kỳ thời gian, quyền xem và phiên bản công thức**; kiểm tra bằng số liệu độc lập trước khi công bố.

Trong BI, một dashboard đúng không chỉ có công thức tính chính xác ở từng dòng. Nó phải đưa ra **cùng một kết quả có thể giải thích và đối soát** khi người dùng thay đổi cấp tổng hợp, bộ lọc, kỳ thời gian hay công cụ hiển thị.
