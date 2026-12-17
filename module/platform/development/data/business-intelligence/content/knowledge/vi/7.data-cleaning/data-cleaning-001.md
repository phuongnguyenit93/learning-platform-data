# Khảo sát phân bố, kiểu dữ liệu và mức độ thiếu của từng trường

## 1. Khảo sát dữ liệu trước khi làm sạch để giải quyết vấn đề gì?

Trong một hệ thống Business Intelligence (BI), bảng đơn hàng có thể chứa số tiền dưới dạng văn bản, tên kênh bán hàng không thống nhất, ngày tháng không rõ định dạng và ô tuổi khách hàng trống. Nếu vội tính doanh thu, tỷ lệ chuyển đổi hay số khách hàng theo nhóm tuổi, báo cáo có thể sai mà không xuất hiện lỗi kỹ thuật.

**Khảo sát dữ liệu (data profiling)** là bước thu thập bằng chứng về cấu trúc và nội dung thật của từng trường trước khi quyết định cách chuẩn hóa. Bài này thuộc phần **Làm sạch dữ liệu**: mục tiêu là hiểu dữ liệu hiện có, phân loại vấn đề và xây quy tắc xử lý có thể kiểm tra, phục vụ việc chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard trên Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt **kiểu lưu trữ** với **ý nghĩa nghiệp vụ** của từng trường.
2. Khảo sát phân bố của trường số, trường phân loại, ngày giờ và định danh.
3. Đo **số lượng và tỷ lệ thiếu** theo từng trường, phân biệt thiếu thật với giá trị không hợp lệ.
4. Tìm vấn đề ẩn trong nhóm nhỏ, theo thời gian hoặc giữa các trường.
5. Tạo báo cáo khảo sát có hành động, ngưỡng kiểm soát và bằng chứng đối soát.

**Không nên coi khảo sát là công đoạn tự động sửa dữ liệu.** Khảo sát trả lời “đang có gì và đáng nghi ở đâu”; việc thay giá trị, xóa dòng hay điền giá trị còn thiếu chỉ nên thực hiện sau khi hiểu hợp đồng dữ liệu và tác động đến KPI.

## 2. Xác định phạm vi, hạt dữ liệu và dữ liệu gốc

Trước khi tính bất kỳ tỷ lệ nào, hãy cố định:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Đơn vị quan sát (grain)** | Một dòng đại diện cho đối tượng nào? | Một đơn hàng, không phải một dòng sản phẩm. |
| **Khóa nghiệp vụ** | Trường nào xác định duy nhất một dòng trong phạm vi? | order_id; bản ghi cập nhật theo phiên bản có thể cần thêm version. |
| **Nguồn và phiên bản** | Dữ liệu đến từ đâu, thuộc lần trích xuất nào? | Bảng staging từ hệ thống đặt hàng, bản chụp lúc 08:00. |
| **Kỳ và múi giờ** | Giao dịch nào được đưa vào kỳ khảo sát? | Đơn tháng 5 theo Asia/Ho_Chi_Minh, xác định theo thời điểm tạo đơn. |
| **Mức dữ liệu** | Khảo sát raw, dữ liệu đã chuẩn hóa hay dữ liệu đã gộp? | Raw/staging trước mọi phép ép kiểu và loại bản ghi. |
| **Mục đích sử dụng** | Trường này dùng cho KPI hoặc phép nối nào? | Số tiền dùng tính doanh thu; mã vùng dùng phân nhóm. |
| **Định nghĩa thiếu/hợp lệ** | Giá trị trống, “N/A”, 0, số âm có ý nghĩa gì? | Tuổi “N/A” có thể là chưa thu thập; doanh thu bằng 0 có thể là đơn miễn phí. |

**Giữ bản gốc bất biến hoặc có thể tái dựng.** Hồ sơ khảo sát phải gắn với phiên bản dữ liệu và thời điểm quan sát (as-of), vì nguồn có thể cập nhật sau đó. Khi làm sạch, tạo trường chuẩn hóa/bảng kết quả riêng và lưu lại quy tắc cùng số dòng bị ảnh hưởng; nếu ghi đè dữ liệu thô, rất khó giải thích tại sao dashboard tháng trước thay đổi.

Với bảng nối nhiều nguồn, hãy khảo sát **trước và sau phép nối**. Nếu một đơn có ba dòng hàng, phép nối đơn với dòng hàng tạo ba hàng cho cùng order_id: đây có thể là quan hệ một-nhiều đúng về nghiệp vụ, không nhất thiết là trùng dữ liệu. Đếm tổng tiền ở hạt đơn sau phép nối mà không xử lý sẽ nhân doanh thu.

## 3. Khảo sát kiểu dữ liệu: lưu trữ khác với ngữ nghĩa

Một cột kiểu VARCHAR không nhất thiết là danh mục. Nó có thể chứa số tiền, ngày hoặc mã đơn. Ngược lại, một cột số nguyên có thể là **mã vùng** hoặc **mã khách hàng** và không nên được cộng hoặc lấy trung bình.

| Nhóm ngữ nghĩa | Kiểu thường lưu | Cần kiểm tra | Sai lầm hay gặp |
|---|---|---|---|
| **Định danh** | Text/UUID/Integer | Tính duy nhất theo grain, null, khoảng trắng, số 0 ở đầu | Đọc mã 00125 thành số 125 rồi mất khả năng nối. |
| **Danh mục (categorical)** | Text/Code | Số loại khác nhau, tần suất, mã hiếm, alias, chữ hoa/thường | Coi “WEB”, “web ” và “web” là ba kênh khác nhau. |
| **Số đo (numeric)** | Decimal/Integer; đôi khi Text | Tỷ lệ ép kiểu, đơn vị, phân bố, 0, số âm, ngoại lệ | Dùng floating point cho tiền hoặc cộng các giá trị có đơn vị khác nhau. |
| **Ngày giờ (temporal)** | Date/Timestamp/Text | Định dạng, timezone, ngày không tồn tại, giá trị tương lai | Đảo ngày/tháng khi gặp 03/05/2026. |
| **Boolean/trạng thái** | Boolean/Code/Text | Tập trạng thái cho phép, null, trạng thái trung gian | Gộp “chưa xác định” vào “không”. |
| **Văn bản tự do** | Text | Độ dài, ngôn ngữ, ký tự điều khiển, trường rỗng | Dùng đếm số loại như danh mục có ít giá trị. |
| **Khóa ngoại** | Text/Integer | Tỷ lệ nối được với dimension, mã không còn hiệu lực | Xóa giao dịch chỉ vì dimension đến chậm. |

Nên phân biệt ít nhất ba lớp kiểu:

1. **Physical type**: kiểu thực tế trong file hoặc cơ sở dữ liệu (text, integer, timestamp...).
2. **Parsed type**: kiểu có thể chuyển đổi bằng quy tắc đã chọn (ví dụ text thành số nguyên VND).
3. **Business meaning**: ý nghĩa và phạm vi hợp lệ (tiền thanh toán, giá vốn, tuổi, mã hàng...).

Ví dụ, chuỗi **"000345"** có thể chuyển sang số 345 nhưng nếu đó là customer_id thì phải giữ các số 0 ở đầu. Chuỗi **"1.200,50"** có thể mang nghĩa 1.200,50 theo locale dùng dấu phẩy thập phân, trong khi hệ thống khác có thể phân tích khác; phải chốt locale và đơn vị trước khi ép kiểu.

### Kiểm tra kiểu dữ liệu nên thực hiện

- Tỷ lệ chuyển đổi thành công, thất bại và chưa đủ thông tin định dạng của từng trường.
- Số dạng biểu diễn thô khác nhau cho một giá trị chuẩn, ví dụ “HCM”, “TP HCM” và “Ho Chi Minh”.
- Ngưỡng hợp lệ theo nghiệp vụ, như tuổi khách hàng không thể là 999; ngưỡng tuổi hợp lệ cụ thể phải do nghiệp vụ xác nhận.
- Sự nhất quán kiểu và tập giá trị giữa các lần nạp: một trường từ numeric chuyển sang text có thể phá Power Query, DAX hoặc measure.

**Không tự đổi lỗi chuyển kiểu thành NULL** mà không giữ cờ lỗi. Giá trị bị thiếu từ nguồn và giá trị bị mất do parser thất bại có nguyên nhân, mức độ rủi ro và cách xử lý khác nhau.

## 4. Khảo sát phân bố của từng loại trường

Phân bố cho biết giá trị xuất hiện với tần suất và hình dạng ra sao. Phần lớn vấn đề lộ ra khi xem **cả phân bố lẫn tỷ lệ thiếu**, thay vì chỉ nhìn vài dòng đầu.

### 4.1. Trường danh mục và mã

Nên tính:

- **Tần suất từng loại:** số bản ghi mỗi mã/trạng thái; hiển thị số lượng và tỷ trọng trên cùng mẫu số.
- **Số loại khác nhau (cardinality):** số giá trị phân biệt trước và sau chuẩn hóa.
- **Giá trị ít gặp, ngoài danh mục và mới xuất hiện:** ví dụ một mã kênh chỉ có một giao dịch; cần kiểm tra đây là kênh mới hay lỗi gõ.
- **Tỷ lệ giá trị chưa biết:** tách “Unknown” có ý nghĩa nghiệp vụ khỏi NULL hoặc chuỗi rỗng.
- **Phân bố theo kỳ/nguồn:** một loại tăng đột biến có thể do chiến dịch thực, thay đổi hệ thống nhập liệu hoặc lỗi ánh xạ.

Ví dụ, các chuỗi “web”, “WEB” và “web ” thường có thể ánh xạ về cùng mã chuẩn **web** sau khi kiểm tra hợp đồng nguồn. Nhưng “app” và “web” không nên tự gộp chỉ vì cùng kênh trực tuyến: điều đó làm mất phân tích kênh và có thể làm sai tỷ lệ chuyển đổi.

Trường định danh như order_id có cardinality gần bằng số dòng khi mỗi đơn là một hàng. Vẽ biểu đồ “top 10 order_id” thường ít giá trị hơn kiểm tra trùng khóa, độ dài và số tiền tố bất thường.

### 4.2. Trường số

Các thước đo hữu ích gồm:

| Thước đo | Ý nghĩa | Cách đọc |
|---|---|---|
| Count hợp lệ | Số quan sát số có thể dùng để tính | Cần báo riêng số thiếu và số lỗi chuyển kiểu. |
| Min/max | Biên quan sát | Số tiền âm hoặc tuổi 999 là tín hiệu cần xác minh, chưa tự động là lỗi. |
| Trung bình | Tổng giá trị / số quan sát hợp lệ | Nhạy với giá trị cực lớn. |
| Trung vị (P50) | Điểm giữa phân bố | Bền vững hơn trung bình khi dữ liệu lệch. |
| P25/P75, IQR | Phân vị 25/75 và khoảng giữa tứ phân vị | Hỗ trợ khảo sát độ phân tán và ứng viên ngoại lệ. |
| P95/P99 | Ngưỡng đuôi trên | Dễ dùng cho số tiền, thời gian xử lý, độ trễ. |
| Số và tỷ lệ bằng 0/âm | Số quan sát có giá trị 0 hoặc âm | Chỉ kết luận hợp lệ/sai khi biết quy tắc nghiệp vụ. |
| Histogram/box plot | Hình dạng phân bố | Cho thấy lệch phải, nhiều cụm hoặc giá trị cực đoan. |

IQR = P75 − P25. Một cách **gắn cờ ứng viên** là kiểm tra giá trị nhỏ hơn P25 − 1,5 × IQR hoặc lớn hơn P75 + 1,5 × IQR. Đây là quy tắc thống kê mô tả, **không phải phép xác định bản ghi lỗi**. Giá trị giao dịch lớn thật có thể là khách hàng doanh nghiệp; xóa chúng sẽ khiến tổng doanh thu thấp đi.

Tỷ lệ thiếu phải đi kèm với phân bố: một cột chỉ còn 30% số liệu hợp lệ có thể có trung vị được tính đúng cho 30% đó, nhưng không đại diện cho toàn bộ khách hàng nếu phần thiếu tập trung ở nhóm khác.

### 4.3. Trường ngày giờ và dữ liệu theo thời gian

Nên khảo sát ngày sớm nhất/muộn nhất, ngày không tồn tại, tỷ lệ parse thất bại, số giao dịch theo ngày/giờ, khoảng thời gian không có dữ liệu và bản ghi tương lai bất thường. Phân biệt **ngày sự kiện**, **ngày nhận dữ liệu** và **ngày chốt báo cáo**. Nếu trộn timestamp UTC với ngày địa phương, các giao dịch gần nửa đêm có thể lệch kỳ.

Với phân bố theo thời gian, phải so sánh các ngày tương đương: thứ Hai với các thứ Hai khác, ngày lễ với ngày lễ phù hợp, mùa cao điểm với kỳ tương ứng. Khối lượng đơn giảm về 0 trong giờ ít khách chưa đủ chứng minh dữ liệu bị thiếu; cần kết hợp lịch nguồn, heartbeat và đối soát.

## 5. Định nghĩa và đo mức độ thiếu của từng trường

Định nghĩa cơ bản trên bảng gồm N hàng thuộc cùng một phạm vi:

~~~text
missing_count(c) = Số hàng mà trường c được xác định là thiếu
missing_rate(c)  = missing_count(c) / N
present_count(c) = N - missing_count(c)
parse_error_rate(c) = Số hàng không thiếu nhưng lỗi ép kiểu / N
~~~

Với N = 10 và trường tuổi có 2 giá trị thiếu, missing_rate = 2/10 = **20%**. Nếu một giá trị khác là 999 (ngoài phạm vi hợp lệ), cần báo **1 giá trị ngoài miền hợp lệ**, không lén chuyển nó thành “thiếu từ nguồn” trong thống kê ban đầu.

### Các trường hợp phải phân loại rõ

| Dạng dữ liệu | Có mặc nhiên là thiếu? | Cách xử lý khi khảo sát |
|---|---|---|
| SQL NULL hoặc ô thực sự trống | Thường có | Đếm là thiếu; phân biệt với lỗi đọc file nếu có. |
| Chuỗi rỗng hoặc chỉ có khoảng trắng | Thường có với trường nội dung | Trim để phát hiện, nhưng giữ giá trị gốc. |
| “N/A”, “NULL”, “-”, “Không rõ”, 999 | **Không mặc nhiên** | Chỉ ánh xạ thành thiếu khi data contract xác nhận là mã biểu diễn thiếu. |
| Số 0 | Không | Có thể là giá trị thật, không được tự điền/xóa. |
| False hoặc trạng thái “không” | Không | Có ý nghĩa riêng với unknown. |
| Giá trị không parse được | Không phải thiếu từ nguồn | Gắn cờ invalid/unparseable và lưu giá trị thô. |
| “Không áp dụng” có lý do | Có thể là thiếu theo cấu trúc | Theo dõi riêng **not applicable**, tránh chấm chất lượng như lỗi thu thập. |
| Bản ghi chưa tới | Không xuất hiện trong N | Phải đo **record coverage** so với nguồn chuẩn, không thể thấy qua missing_rate của cột. |

Một bảng có 0% NULL vẫn có thể **thiếu bản ghi** và đưa ra KPI sai. Ví dụ, nguồn chuẩn xác nhận 1.000 giao dịch nhưng staging chỉ nhận 950 giao dịch, mỗi trường đều đầy đủ: tỷ lệ thiếu thuộc tính có thể bằng 0% trong 950 hàng, nhưng record coverage chỉ đạt **95%**. Cần kiểm tra hai đại lượng riêng.

### Thiếu ngẫu nhiên hay có hệ thống?

Đừng chỉ xem tỷ lệ thiếu toàn bảng. Hãy khảo sát theo thời gian, kênh, cửa hàng, phiên bản ứng dụng và trạng thái nghiệp vụ; so sánh phân bố doanh thu của nhóm **có** và **thiếu** trường cần phân tích. Ví dụ, tuổi có thể thiếu chủ yếu ở đơn khách vãng lai tại cửa hàng, khiến phân tích tuổi trên toàn bộ khách hàng bị lệch.

Các thuật ngữ nghiên cứu thường gặp là **MCAR** (thiếu hoàn toàn ngẫu nhiên), **MAR** (thiếu phụ thuộc vào biến đã quan sát) và **MNAR** (thiếu phụ thuộc vào giá trị chưa quan sát hoặc cơ chế khác không giải thích hết). Chỉ nhìn tỷ lệ thiếu theo nhóm **không thể chứng minh** cơ chế thiếu thuộc loại nào; hãy coi đó là giả thuyết và tham khảo quy trình thu thập thực tế khi lựa chọn phương pháp phân tích.

### Ma trận thiếu và thiếu đồng thời

Ngoài tỷ lệ từng trường, nên tính:

- Số hàng thiếu **ít nhất một trường bắt buộc**.
- Số hàng thiếu theo cặp trường, ví dụ vừa thiếu tuổi vừa thiếu vùng.
- Tỷ lệ thiếu theo từng nguồn, ngày và phiên bản.
- Mẫu kết hợp thiếu hay gặp (missingness pattern).

Các chỉ số này giúp phân biệt lỗi riêng lẻ với lỗi có nguồn gốc chung, chẳng hạn một phiên bản ứng dụng không gửi cả vùng và tuổi.

## 6. Ví dụ xuyên suốt: khảo sát một bảng đơn hàng chưa làm sạch

Giả sử có **10 đơn hàng minh họa**, mỗi dòng là một order_id duy nhất, đã lấy từ staging ở cùng một thời điểm quan sát. Các cột có hậu tố raw hiện lưu **dưới dạng văn bản**; ký hiệu **∅** trong bảng chỉ ô trống thực sự, không phải chuỗi “∅” lưu trong dữ liệu. Số tiền dùng đơn vị **VND**.

| order_id | order_date_raw | channel_raw | amount_raw | customer_age_raw | region_raw |
|---|---|---|---:|---:|---|
| O101 | 2026-05-01 | web | 450000 | 28 | HN |
| O102 | 2026-05-01 | app | 620000 | 34 | HCM |
| O103 | 2026-05-02 | web | ∅ | 29 | HN |
| O104 | 2026-05-02 | Store | 0 | ∅ | DN |
| O105 | 03/05/2026 | WEB | 800000 | 41 | HCM |
| O106 | ∅ | app | -100000 | 34 | ∅ |
| O107 | 2026-05-03 | ∅ | 1250000 | 999 | HCM |
| O108 | 2026-05-04 | web | 550000 | N/A | ∅ |
| O109 | 2026-05-04 | app | 450000 | 26 | HN |
| O110 | 2026-04-31 | web␠ | 700000 | 30 | DN |

Chú thích: **web␠** là chuỗi “web” có một khoảng trắng cuối. Trong ví dụ này, nghiệp vụ đã xác nhận:

- Kênh được phép: **web, app, store**; chữ hoa/thường và khoảng trắng dư không mang ý nghĩa.
- Ở trường tuổi, mã **N/A** biểu thị không có thông tin tuổi; các giá trị tuổi hợp lệ cho bài tập nằm trong khoảng **0–120**. Đây là ngưỡng minh họa, cần thay bằng quy tắc thật của nghiệp vụ.
- Định dạng ISO **YYYY-MM-DD** được chấp nhận. Chuỗi **03/05/2026** chưa thể kết luận là 3/5 hay 5/3 nếu chưa nhận được quy ước locale của nguồn; **2026-04-31** không phải ngày tồn tại.
- Chưa có xác nhận rằng amount_raw là giá trị đơn hàng luôn không âm hay là giá trị biến động có thể chứa hoàn tiền. Vì vậy **0** và **-100000** được giữ lại để điều tra, chưa bị đổi thành NULL hoặc xóa.

### 6.1. Hồ sơ ban đầu theo cột

| Trường | Thiếu (số/% trên 10 hàng) | Kiểm tra bổ sung | Nhận định |
|---|---:|---|---|
| order_id | 0 / **0%** | 10 giá trị duy nhất | Đạt tính duy nhất trong mẫu; chưa chứng minh toàn nguồn không trùng. |
| order_date_raw | 1 / **10%** | 1 ngày sai, 1 ngày chưa rõ định dạng | **7** dòng có ngày hợp lệ theo quy ước đang xác nhận. |
| channel_raw | 1 / **10%** | Còn 3 mã sau chuẩn hóa | Cần chuẩn hóa hoa/thường và khoảng trắng. |
| amount_raw | 1 / **10%** | 9 giá trị parse được; 1 số 0, 1 số âm | Cần xác minh ý nghĩa nghiệp vụ của 0 và âm. |
| customer_age_raw | 2 / **20%** | 1 giá trị ngoài miền: 999 | Có **7** độ tuổi hợp lệ; N/A được tính thiếu theo quy tắc đã cho. |
| region_raw | 2 / **20%** | HN: 3, HCM: 3, DN: 2 | Cần đối chiếu danh mục vùng và phạm vi sử dụng. |

**Lưu ý mẫu số:** missing_rate của từng trường tính trên **10 dòng**, kể cả dòng có lỗi ở cột khác. Nếu sau này lọc bỏ các dòng sai ngày rồi mới đo, tỷ lệ sẽ thay đổi và không còn so sánh trực tiếp với bảng trên.

### 6.2. Phân bố sau chuẩn hóa kênh

| Kênh chuẩn | Số dòng | Tỷ trọng trên toàn bộ 10 dòng |
|---|---:|---:|
| web | 5 | 50% |
| app | 3 | 30% |
| store | 1 | 10% |
| thiếu | 1 | 10% |
| **Tổng** | **10** | **100%** |

Trước chuẩn hóa, “web”, “WEB” và “web␠” xuất hiện thành các chuỗi thô khác nhau. Sau khi kiểm tra danh mục, chúng cùng thuộc web. Nếu bỏ dòng thiếu kênh, tỷ lệ web trong **9 dòng có kênh** sẽ là 5/9 ≈ **55,56%**, khác với tỷ trọng 50% trên toàn bảng. Cả hai tỷ lệ đều có thể hữu ích, nhưng phải ghi rõ mẫu số.

### 6.3. Phân bố số tiền và tuổi

Có **9 số tiền parse được**, sắp tăng dần: **-100.000; 0; 450.000; 450.000; 550.000; 620.000; 700.000; 800.000; 1.250.000 VND**.

| Thống kê số tiền | Giá trị |
|---|---:|
| Số quan sát có số | 9 |
| Tổng trên các giá trị parse được | **4.720.000 VND** |
| Trung bình | **524.444,44 VND** |
| Trung vị P50 | **550.000 VND** |
| Min / max | **-100.000 / 1.250.000 VND** |
| P25 / P75 (nội suy tuyến tính) | **450.000 / 700.000 VND** |
| IQR | **250.000 VND** |

Theo hàng rào IQR minh họa, biên dưới là 450.000 − 375.000 = **75.000 VND**, biên trên là 700.000 + 375.000 = **1.075.000 VND**. Do đó **-100.000, 0 và 1.250.000 VND** là **ứng viên cần kiểm tra**; không được xóa cả ba chỉ vì vượt ngưỡng thống kê.

Trong 10 dòng, tuổi thiếu ở **O104 và O108**, ngoài miền hợp lệ ở **O107 (999)**. Bảy tuổi hợp lệ sau khi sắp xếp là **26, 28, 29, 30, 34, 34, 41**; trung vị tuổi là **30**. Khi tính trung bình hoặc phân bố độ tuổi cho dashboard, không được đưa 999 vào nhóm “trên 60” rồi hiểu là khách hàng thực.

### 6.4. Phân tích thiếu đồng thời

Những dòng có **ít nhất một trường thiếu** là **O103, O104, O106, O107 và O108**: **5/10 = 50%**. Hai trường tuổi và vùng cùng thiếu ở **O108**: **1/10 = 10%**. Các dòng O105 và O110 có vấn đề định dạng ngày nhưng **không phải dòng thiếu ngày**; cần giữ riêng nhãn “chưa xác định định dạng” và “ngày không hợp lệ”.

Một báo cáo chỉ hiện “50% dòng có ô trống” chưa trả lời được dòng nào ảnh hưởng đến doanh thu: nếu amount_raw là trường bắt buộc cho KPI doanh thu, việc thiếu số tiền ở O103 có rủi ro khác với việc thiếu tuổi ở O104. Cần gắn mức quan trọng của trường với chỉ số đang xây.

## 7. Thực hành khảo sát bằng SQL mà chưa sửa dữ liệu nguồn

Ví dụ dưới đây dùng **PostgreSQL**. Giả sử bảng stg_orders có sáu trường như mẫu, đều giữ nguyên giá trị gốc; tiền, tuổi, ngày và các mã raw là text. SQL chỉ tính hồ sơ và giá trị parse thử. Các hệ CSDL khác có cú pháp ép kiểu an toàn và phân vị khác nhau.

### 7.1. Phát hiện thiếu, giá trị không parse được và phạm vi tuổi

~~~sql
WITH normalized AS (
    SELECT
        order_id,
        NULLIF(BTRIM(order_date_raw), '') AS date_token,
        LOWER(NULLIF(BTRIM(channel_raw), '')) AS channel_norm,
        NULLIF(BTRIM(amount_raw), '') AS amount_token,
        CASE
            WHEN UPPER(BTRIM(COALESCE(customer_age_raw, '')))
                 IN ('', 'N/A') THEN NULL
            ELSE BTRIM(customer_age_raw)
        END AS age_token,
        UPPER(NULLIF(BTRIM(region_raw), '')) AS region_norm
    FROM stg_orders
),
parsed AS (
    SELECT
        *,
        CASE WHEN amount_token ~ '^-?[0-9]+$'
             THEN amount_token::numeric END AS amount_vnd,
        CASE WHEN age_token ~ '^[0-9]{1,3}$'
             THEN age_token::integer END AS age_years
    FROM normalized
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) FILTER (WHERE date_token IS NULL) AS date_missing,
    COUNT(*) FILTER (WHERE channel_norm IS NULL) AS channel_missing,
    COUNT(*) FILTER (WHERE amount_token IS NULL) AS amount_missing,
    COUNT(*) FILTER (WHERE age_token IS NULL) AS age_missing,
    COUNT(*) FILTER (WHERE region_norm IS NULL) AS region_missing,
    COUNT(*) FILTER (
        WHERE amount_token IS NOT NULL AND amount_vnd IS NULL
    ) AS amount_parse_errors,
    COUNT(*) FILTER (
        WHERE age_token IS NOT NULL
          AND (age_years IS NULL OR age_years > 120)
    ) AS age_invalid,
    COUNT(*) FILTER (
        WHERE date_token IS NULL OR channel_norm IS NULL
           OR amount_token IS NULL OR age_token IS NULL
           OR region_norm IS NULL
    ) AS rows_with_any_missing,
    COUNT(amount_vnd) AS amount_numeric_count,
    SUM(amount_vnd) AS amount_sum_vnd,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount_vnd
    ) AS amount_median_vnd
FROM parsed;
~~~

Trong bộ dữ liệu mẫu, truy vấn trả về **total_rows = 10, age_missing = 2, age_invalid = 1, rows_with_any_missing = 5, amount_numeric_count = 9, amount_sum_vnd = 4720000, amount_median_vnd = 550000**. Việc chuyển kiểu dùng CASE sau biểu thức kiểm tra chuỗi, tránh lỗi ép kiểu trực tiếp với text không phải số.

**Giới hạn có chủ đích:** SQL trên **chưa phân tích ngày** vì nguồn chưa xác nhận locale cho chuỗi 03/05/2026. Không nên ép trực tiếp toàn cột thành DATE rồi để câu lệnh dừng ở 2026-04-31, cũng không nên tự diễn giải ngày/tháng. Hãy lập quy tắc parse chính thức theo nguồn, kiểm tra cả ngày hợp lệ lẫn định dạng đầu vào, lưu số dòng lỗi/chưa phân giải và đối chiếu các giá trị chuyển đổi với nguồn. Truy vấn cũng chưa coi 0 hoặc số tiền âm là lỗi.

### 7.2. Xem phân bố kênh và phân vị số tiền

~~~sql
SELECT
    LOWER(NULLIF(BTRIM(channel_raw), '')) AS channel_norm,
    COUNT(*) AS n_rows
FROM stg_orders
GROUP BY 1
ORDER BY n_rows DESC, channel_norm NULLS LAST;
~~~

~~~sql
WITH amounts AS (
    SELECT
        CASE
            WHEN NULLIF(BTRIM(amount_raw), '') ~ '^-?[0-9]+$'
                THEN BTRIM(amount_raw)::numeric
        END AS amount_vnd
    FROM stg_orders
)
SELECT
    COUNT(amount_vnd) AS n_valid_numeric,
    MIN(amount_vnd) AS min_vnd,
    MAX(amount_vnd) AS max_vnd,
    AVG(amount_vnd) AS mean_vnd,
    PERCENTILE_CONT(0.25) WITHIN GROUP (
        ORDER BY amount_vnd
    ) AS p25_vnd,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount_vnd
    ) AS p50_vnd,
    PERCENTILE_CONT(0.75) WITHIN GROUP (
        ORDER BY amount_vnd
    ) AS p75_vnd
FROM amounts;
~~~

**Quan trọng với SQL và BI:** COUNT(*) đếm tất cả hàng, COUNT(cột) chỉ đếm giá trị khác NULL; COUNT(DISTINCT ...) thường bỏ qua NULL. Khi đo tỷ lệ, hãy giữ **tử số, mẫu số và điều kiện lọc**, tránh cộng hoặc lấy trung bình các tỷ lệ nhóm một cách đơn giản khi quy mô nhóm khác nhau. Dữ liệu một dòng có nhiều phiên bản cần quy tắc chọn phiên bản trước khi thống kê “một đơn”.

## 8. Thực hiện trên Excel, Power Query, Power BI, Tableau và Looker

Các công cụ khác nhau về thao tác nhưng nên dùng **cùng định nghĩa dữ liệu** từ tầng BI chung.

| Công cụ | Thao tác khảo sát hữu ích | Điều cần tránh |
|---|---|---|
| **Excel** | Bộ lọc, PivotTable, tần suất theo nhóm, thống kê mô tả; các hàm COUNTBLANK, COUNTIF, MEDIAN, MIN, MAX | Nhập tự động làm mất số 0 đầu mã, tự nhận ngày nhầm locale; dùng mẫu số không nhất quán. |
| **Power Query** | Column quality, Column distribution, Column profile; Trim/Clean, thay mã thiếu theo quy tắc; chuyển kiểu theo locale và lưu lỗi | Chỉ khảo sát mẫu dòng đầu mà tưởng là toàn dữ liệu; âm thầm loại “Errors”. |
| **Power BI** | Hiển thị bảng profile đã tính tại ETL/DWH, measure tỷ lệ và trend theo ngày/nguồn | Đổi công thức thiếu hoặc logic phân nhóm ở từng báo cáo dẫn tới KPI khác nhau. |
| **Tableau** | Xem phân bố với histogram, bar chart, box plot; tạo nhóm “Missing/Invalid/Valid” | Để bộ lọc loại NULL mà không ghi rõ tỷ lệ thiếu trong mẫu ban đầu. |
| **Looker** | Xây dimension/measure cho tỷ lệ thiếu, phân bố, kiểm tra theo kỳ tại mô hình ngữ nghĩa | Lấy trung bình tỷ lệ từ nhiều phân nhóm thay vì cộng tử số/mẫu số. |

Ví dụ với tuổi ở cột **E2:E11** của Excel, giả định các ký hiệu ∅ trong bảng trên đã nhập thành ô trống thật và “N/A” là chuỗi văn bản:

~~~excel
=COUNTBLANK(E2:E11)+COUNTIF(E2:E11,"N/A")
= (COUNTBLANK(E2:E11)+COUNTIF(E2:E11,"N/A"))/ROWS(E2:E11)
~~~

Kết quả là **2 giá trị thiếu** và **20%**. Công thức này **không tự kiểm tra** giá trị 999; cần một kiểm tra riêng theo quy tắc tuổi hợp lệ. Hàm COUNTBLANK không coi ô chứa toàn khoảng trắng là ô trống; vì vậy nên khảo sát cả khoảng trắng và placeholder trước khi tính tỷ lệ cuối cùng. Nếu dữ liệu đã chứa chuỗi “∅” thật thay vì ô trống, phải xác nhận và xử lý mã đó theo hợp đồng nguồn.

Trong Power Query, nên giữ cột raw, tạo cột đã Trim và cột trạng thái parse; chỉ sau khi được chấp thuận mới tạo cột ngày/số chuẩn. Khi dùng **Column profiling**, kiểm tra công cụ đang phân tích **toàn bộ tập dữ liệu hay chỉ phần mẫu** trước khi xem kết quả là tỷ lệ chất lượng cuối cùng. Với dữ liệu lớn, nên đẩy các phép đếm/kiểm tra tới nguồn hoặc ETL để quản lý hiệu năng và tái sử dụng kết quả.

## 9. Biến kết quả khảo sát thành kế hoạch làm sạch

Đừng chọn “điền trung bình cho mọi ô trống” hoặc “xóa mọi ngoại lệ” làm quy tắc mặc định. Bước tiếp theo nên phụ thuộc vào nguyên nhân, ý nghĩa nghiệp vụ và mức ảnh hưởng KPI.

| Phát hiện | Quy tắc xử lý cần phê duyệt | Kiểm tra sau xử lý |
|---|---|---|
| Kênh khác hoa/thường, dư khoảng trắng | Trim, chuẩn hóa chữ và ánh xạ theo danh mục có phiên bản | Tổng số dòng không đổi; phân bố kênh chuẩn khớp tổng dòng, mã lạ có danh sách xử lý. |
| Ngày thiếu hoặc chuỗi chưa rõ locale | Giữ raw, hỏi định dạng nguồn; parse theo quy tắc và gắn lỗi riêng | Không còn parse sai âm thầm; đối chiếu ngày với timestamp hoặc hồ sơ nguồn. |
| Tiền thiếu | Tra nguồn giao dịch hoặc gắn trạng thái chưa đầy đủ theo SLA | Không tự điền 0 gây giảm/tăng sai KPI; kiểm tra chênh doanh thu với nguồn chuẩn. |
| Tiền bằng 0 hoặc âm | Xác định hợp đồng: đơn miễn phí, điều chỉnh, hoàn tiền hay lỗi | Không cộng nhầm số tiền hoàn vào doanh thu gộp; giữ số dòng xử lý có thể truy vết. |
| Tuổi N/A, rỗng, 999 | Phân biệt thiếu từ nguồn, không áp dụng và sai miền giá trị | Báo riêng tỷ lệ thiếu/sai, không để 999 lọt nhóm tuổi. |
| Mã vùng thiếu | Tìm nguồn bổ sung nếu được phép; giữ nhóm chưa rõ khi không xác minh | Đối soát tổng số đơn, không loại mất doanh thu vì thiếu dimension. |
| Hàng trùng | Xác định đúng hạt dữ liệu, event_id và phiên bản trước khi khử | Mỗi hàng bị loại có lý do; tổng số đơn, doanh thu đối soát được. |

Một quy trình thực tế:

~~~mermaid
flowchart TD
    A["Chốt kỳ, nguồn, grain, as-of"] --> B["Khảo sát schema và kiểu dữ liệu thô"]
    B --> C["Đo phân bố, thiếu, invalid, ngoại lệ"]
    C --> D["Phân nhóm ảnh hưởng KPI và nguyên nhân"]
    D --> E["Duyệt quy tắc chuẩn hóa / bổ sung dữ liệu"]
    E --> F["Tạo lớp dữ liệu sạch có lineage"]
    F --> G["Đối soát tổng dòng, tổng tiền, khóa, tỷ lệ thiếu"]
    G --> H{"Đạt ngưỡng dùng báo cáo?"}
    H -->|Có| I["Cập nhật model và dashboard"]
    H -->|Chưa| J["Cách ly lỗi, điều tra, gắn trạng thái tạm tính"]
    J --> D
~~~

Trong bước đối soát, lưu một **data profile snapshot** gồm: tên bảng/cột, kiểu lưu trữ, kiểu mong đợi, N hàng, missing_count, invalid_count, distinct_count, top values, min/max/quantiles nếu phù hợp, thời điểm as-of, phiên bản quy tắc và người chịu trách nhiệm. Với trường quan trọng, theo dõi cùng những con số này qua các đợt nạp để phát hiện bất thường mới.

Ngưỡng cảnh báo cần gắn với **mức quan trọng của trường**: thiếu 1% order_id có thể khiến không ghép được đơn và thanh toán; thiếu 20% tuổi ở báo cáo tổng doanh thu có thể không làm sai tổng tiền nhưng giới hạn đáng kể phân tích nhân khẩu học. Việc một cột “đạt ngưỡng” chỉ có nghĩa đạt tiêu chí đã xác định, không bảo đảm toàn bộ dữ liệu là đúng.

## 10. Bài tập áp dụng và đáp án đối chiếu

Dùng đúng bảng **10 đơn hàng** ở mục 6, với cùng chính sách thiếu và hợp lệ đã mô tả. **Không xóa dòng, không tự sửa ngày, không biến 0 thành NULL.**

**Yêu cầu:**

1. Tính tỷ lệ thiếu của amount_raw, customer_age_raw và region_raw; giải thích mẫu số.
2. Tính số dòng có ít nhất một ô thiếu, và số dòng đồng thời thiếu tuổi và vùng.
3. Chuẩn hóa channel_raw theo đúng danh mục, tính tỷ lệ web trên **toàn bảng** và trên **những dòng có kênh**.
4. Xác định số giá trị tuổi hợp lệ và trung vị tuổi; nêu nguyên nhân không dùng giá trị 999.
5. Phân biệt **03/05/2026**, **2026-04-31** và ô ngày trống về loại vấn đề; đề xuất hành động đối với số tiền âm.

### Đáp án tự đối chiếu

| Câu hỏi | Kết quả |
|---|---|
| Tỷ lệ thiếu amount_raw | **1/10 = 10%** (O103). |
| Tỷ lệ thiếu customer_age_raw | **2/10 = 20%** (O104 trống, O108 N/A). |
| Tỷ lệ thiếu region_raw | **2/10 = 20%** (O106, O108). |
| Ít nhất một trường thiếu | **5/10 = 50%** (O103, O104, O106, O107, O108). |
| Thiếu đồng thời tuổi và vùng | **1/10 = 10%** (O108). |
| Tỷ trọng web trên 10 hàng | **5/10 = 50%**. |
| Tỷ trọng web trong 9 hàng có kênh | **5/9 ≈ 55,56%**. |
| Tuổi hợp lệ và trung vị | **7** giá trị; sau sắp xếp 26, 28, 29, 30, 34, 34, 41 → **30 tuổi**. |
| Vấn đề ngày | O105: **chưa xác định locale**; O110: **ngày không tồn tại**; O106: **thiếu ngày**. |
| Số tiền -100000 | **Chờ xác định bản chất khoản điều chỉnh/hoàn tiền**; giữ bản gốc, không tự xóa. |

Tất cả tỷ lệ thiếu trên được tính trên **10 dòng staging**, không chỉ các hàng đã qua bộ lọc “hợp lệ”. Khi triển khai thành báo cáo thật, cần đối chiếu lại mức bao phủ của **cả tập đơn** với nguồn có thẩm quyền: bảng mẫu đầy đủ theo cột không chứng minh hệ thống đã nhận đủ giao dịch.

## 11. Tóm tắt nguyên tắc thực hành

Khảo sát một trường dữ liệu tốt cần ghi được: **kiểu đang lưu → ý nghĩa mong đợi → tỷ lệ thiếu và invalid → phân bố các giá trị hợp lệ → phân nhóm bất thường → hành động và phép đối soát**. Khảo sát từng cột giúp tìm lỗi cụ thể; khảo sát kết hợp theo dòng, kỳ và nguồn giúp thấy lỗi có hệ thống. Khi định nghĩa, mẫu số và phiên bản được quản lý tập trung, Excel, Power BI, Tableau và Looker có thể dùng cùng một lớp dữ liệu sạch và tạo ra chỉ số kinh doanh đáng tin cậy.
