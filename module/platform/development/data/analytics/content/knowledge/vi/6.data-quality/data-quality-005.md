# Phân tích dữ liệu thiếu theo biến, thời gian và phân khúc

## 1. Vì sao phân tích dữ liệu thiếu là bước bắt buộc?

Trong **Data Analytics**, dữ liệu thiếu (missing data) không chỉ là những ô trống cần điền. Nó có thể cho thấy sự cố thu thập, một quy tắc nghiệp vụ, một bước hành trình bị bỏ qua hoặc đặc điểm của nhóm người dùng. Cùng một tỷ lệ thiếu tổng thể có thể che giấu lỗi nghiêm trọng ở một thiết bị, một phiên bản ứng dụng hay một giai đoạn cụ thể.

Ví dụ: một báo cáo cho biết **25% checkout không có số điện thoại liên hệ**. Chưa thể kết luận hệ thống đang mất 25% dữ liệu vì cần hỏi thêm: số điện thoại có bắt buộc với mọi loại checkout không, dữ liệu thuộc thời điểm nào, tỷ lệ thiếu tăng từ khi nào và nhóm nào bị ảnh hưởng?

Với một yêu cầu kinh doanh, phân tích dữ liệu thiếu có bốn nhiệm vụ:

1. **Định lượng:** thiếu bao nhiêu, trên tập bản ghi nào và theo định nghĩa nào?
2. **Khoanh vùng:** thiếu ở trường nào, thời gian nào, phân khúc nào và những tổ hợp trường nào?
3. **Giải thích nguồn gốc khả dĩ:** do nghiệp vụ, quy trình nhập liệu, tracking, pipeline, JOIN, quyền truy cập hay cơ chế chọn mẫu?
4. **Đánh giá hậu quả:** dữ liệu thiếu có làm sai KPI, kiểm định giả thuyết, phân khúc, thử nghiệm, mô hình dự báo hoặc khuyến nghị không?

**Mục tiêu học tập:** thiết lập mẫu số và quy tắc thiếu hợp lệ; lập bảng tỷ lệ thiếu theo biến, thời gian và phân khúc; phát hiện mẫu thiếu có hệ thống; thực hiện kiểm tra cơ bản bằng Python; lựa chọn cách xử lý phù hợp với mục đích phân tích và nêu giới hạn của kết luận.

## 2. “Thiếu” không phải lúc nào cũng có cùng một nghĩa

Trước khi tính tỷ lệ, phải thống nhất **trường nào đáng lẽ phải có giá trị**. Những trường hợp dưới đây trông giống nhau trong bảng dữ liệu nhưng có ý nghĩa khác nhau.

| Biểu hiện | Ý nghĩa có thể có | Cách xử lý trước khi thống kê |
| --- | --- | --- |
| NULL hoặc NaN | Chưa ghi nhận, chưa biết, không thu được dữ liệu | Đối chiếu quy tắc nghiệp vụ và nguồn gốc |
| Chuỗi rỗng hoặc chỉ có khoảng trắng | Hệ thống nhập liệu lưu “không điền” thành văn bản | Chuẩn hóa nếu được định nghĩa là thiếu |
| Giá trị quy ước như UNKNOWN, N/A, -1, 9999 | Có thể là giá trị thay thế cho thiếu hoặc một mã trạng thái có chủ ý | Tra định nghĩa từng trường; không xóa mọi giá trị giống mã thiếu |
| Không áp dụng (not applicable) | Trường không được yêu cầu trong trường hợp đó | Tách khỏi lỗi thiếu; cân nhắc loại khỏi mẫu số đủ điều kiện |
| Chưa đến lúc có dữ liệu (not yet available) | Trạng thái hoặc kết quả sẽ được ghi sau | Ghi thời điểm chốt, theo dõi độ trễ và chờ đủ cửa sổ |
| Bị che/masked vì quyền truy cập | Giá trị có ở nguồn nhưng người phân tích không được phép xem | Không suy ra nguồn thiếu; phải phân biệt với NULL nguồn |
| Mất cả bản ghi hoặc sự kiện | Đối tượng lẽ ra xuất hiện nhưng không có dòng dữ liệu | Cần đối soát với nguồn khác; đếm NULL trong bảng hiện có không phát hiện được |

Ví dụ: **mã giảm giá** bỏ trống vì người dùng không sử dụng mã là trạng thái nghiệp vụ bình thường; không có nghĩa hệ thống theo dõi ưu đãi bị hỏng. Ngược lại, **mã checkout** bị NULL trong bảng kết quả thanh toán có thể cản trở việc liên kết giao dịch và kiểm tra hiệu quả phễu.

Đừng thay NULL bằng 0 hoặc UNKNOWN trước khi xác nhận ý nghĩa. **Số tiền bằng 0**, **số tiền chưa biết** và **giao dịch không có khoản tiền áp dụng** là ba trường hợp khác nhau.

## 3. Định nghĩa đúng mẫu số và đơn vị quan sát

Giả sử bảng phân tích có một dòng cho mỗi checkout hợp lệ. Với trường \(j\) và bản ghi \(i\), định nghĩa:

- \(E_{ij}=1\) nếu trường \(j\) **đáng lẽ phải có giá trị** ở bản ghi \(i\), ngược lại bằng 0.
- \(M_{ij}=1\) nếu giá trị của trường \(j\) được xác định là **thiếu** ở bản ghi \(i\), ngược lại bằng 0.

Tỷ lệ thiếu trên các bản ghi **đủ điều kiện** là:

\[
r_j=\frac{\sum_{i=1}^{N} E_{ij}M_{ij}}
{\sum_{i=1}^{N}E_{ij}}\times100\%,
\qquad \sum_i E_{ij}>0.
\]

Khi tất cả checkout đều bắt buộc có trường \(j\), mẫu số là toàn bộ checkout hợp lệ. Khi trường chỉ bắt buộc ở một loại đơn hoặc kênh xác định, mẫu số phải là **tập thực sự bắt buộc**. Nếu không có bản ghi nào đủ điều kiện, hãy báo “không áp dụng/không xác định”, không báo 0% thiếu.

**Grain (đơn vị quan sát)** rất quan trọng:

- Một dòng trên **checkout**: tỷ lệ checkout thiếu địa chỉ liên hệ.
- Một dòng trên **payment attempt**: tỷ lệ lần thử thanh toán thiếu kết quả phản hồi.
- Một dòng trên **khách hàng**: tỷ lệ khách hàng thiếu quốc gia cư trú.
- Một dòng trên **sự kiện (event)**: tỷ lệ event thiếu khóa liên kết.

Nếu một checkout có ba lần thử thanh toán, JOIN trực tiếp bảng checkout với bảng attempt sẽ tạo nhiều dòng cho cùng checkout. Khi đó COUNT(*) có thể làm méo tỷ lệ thiếu tính trên **checkout**. Cần chọn bảng có đúng grain hoặc tạo bảng đại diện một dòng mỗi đối tượng trước khi tính.

Tối thiểu, mỗi báo cáo tỷ lệ thiếu cần ghi: **trường đo, quy tắc thiếu, tập đủ điều kiện, grain, khoảng thời gian, múi giờ, thời điểm chốt dữ liệu và số bản ghi ở mẫu số**.

## 4. Ví dụ xuyên suốt: dữ liệu checkout của nền tảng đặt thuê

Giả sử một nền tảng muốn kiểm tra chất lượng trường **contact_phone** trên checkout. Trong tình huống minh họa này, số điện thoại được quy định **bắt buộc với mọi checkout hợp lệ**. Dữ liệu đã khử trùng lặp theo checkout_id và gán tháng theo thời điểm bắt đầu checkout. Tất cả con số bên dưới là **giả định**, không phải dữ liệu thực của một doanh nghiệp.

| Tháng | Thiết bị | Checkout hợp lệ | Thiếu contact_phone | Tỷ lệ thiếu | Không điền coupon_code |
| --- | --- | ---: | ---: | ---: | ---: |
| 10/2026 | Mobile | 200 | 40 | 20% | 120 |
| 10/2026 | Desktop | 100 | 10 | 10% | 50 |
| 11/2026 | Mobile | 300 | 120 | 40% | 240 |
| 11/2026 | Desktop | 150 | 15 | 10% | 75 |
| **Tổng** | | **750** | **185** | **24,67%** | **485** |

Vì contact_phone bắt buộc cho cả 750 checkout, tỷ lệ thiếu chung là:

\[
r_{\text{phone}}=\frac{40+10+120+15}{200+100+300+150}
=\frac{185}{750}=24{,}67\%.
\]

Trong khi đó, **coupon_code là trường không bắt buộc**: 485 checkout không dùng mã không tự động là 485 lỗi thiếu dữ liệu. Nếu muốn phân tích mức sử dụng mã, câu hỏi phù hợp là **tỷ lệ checkout có áp dụng mã hợp lệ**, không phải “tỷ lệ dữ liệu coupon bị lỗi”.

Chỉ xem mức thiếu chung 24,67% sẽ bỏ lỡ dấu hiệu quan trọng: thay đổi nằm chủ yếu ở **mobile trong tháng 11**. Các phần tiếp theo lần lượt phân tích theo biến, thời gian và phân khúc.

## 5. Chiều thứ nhất: phân tích dữ liệu thiếu theo biến

Trên mỗi trường cần tạo một **hồ sơ đầy đủ dữ liệu (completeness profile)**. Hồ sơ tối thiểu gồm tên trường, vai trò nghiệp vụ, kiểu dữ liệu, quy tắc hợp lệ, mẫu số đủ điều kiện, số thiếu, tỷ lệ thiếu và mức ảnh hưởng đến phân tích.

| Trường minh họa | Quy tắc có dữ liệu | Khi thiếu có thể ảnh hưởng |
| --- | --- | --- |
| checkout_id | Bắt buộc, duy nhất cho một checkout | Không thể đếm, JOIN hoặc khử trùng lặp đúng |
| started_at | Bắt buộc với checkout được tạo | Sai cohort theo ngày/tháng, sai thứ tự sự kiện |
| device_type | Cần có để phân tích theo thiết bị | Nhóm UNKNOWN tăng hoặc bị loại làm sai cơ cấu |
| contact_phone | Bắt buộc trong giả định của bài | Vấn đề vận hành liên hệ; có thể là dấu hiệu lỗi ghi nhận |
| coupon_code | Tùy chọn nếu khách không áp dụng mã | NULL có thể là trạng thái hợp lệ, không phải lỗi |
| payment_result | Chỉ kỳ vọng sau khi xử lý attempt đủ thời gian | Thiếu có thể do trạng thái pending hoặc webhook đến muộn |

**Các phép đo nên tách riêng:**

1. **Tỷ lệ NULL thô:** giá trị thực sự rỗng ở bảng nguồn hoặc mart.
2. **Tỷ lệ thiếu theo quy tắc nghiệp vụ:** tính cả chuỗi rỗng, mã thiếu được công nhận và chỉ trên bản ghi đủ điều kiện.
3. **Tỷ lệ không hợp lệ:** giá trị có mặt nhưng sai kiểu, định dạng, tập giá trị hoặc quan hệ nghiệp vụ.
4. **Tỷ lệ không áp dụng:** bản ghi không có nghĩa vụ cung cấp trường.
5. **Số bản ghi thiếu nhiều trường:** có thể ảnh hưởng phân tích đa biến khác với thiếu từng trường.

Một bảng dữ liệu có 99% giá trị **có mặt** không đồng nghĩa có 99% dữ liệu **đúng**. Ví dụ, mọi bản ghi đều có số điện thoại nhưng một phần chứa chuỗi “000000” vô nghĩa: kiểm tra đầy đủ đơn thuần sẽ bỏ sót chất lượng giá trị.

### Thiếu một biến hay thiếu nhiều biến cùng lúc?

Giả sử cần phân tích tác động của loại thiết bị và kênh thu hút đến tỷ lệ đặt thuê thành công. Ngay cả khi chỉ 5% giá trị device_type thiếu và 6% acquisition_channel thiếu, **số dòng đầy đủ cả hai trường** có thể thấp hơn dự kiến. Vì một dòng có thể thiếu cả hai, không thể tự động cộng hai tỷ lệ để suy ra số dòng cần loại.

Với từng bản ghi, lập **mẫu thiếu (missingness pattern)**, ví dụ:

| device_type | acquisition_channel | Cách diễn giải |
| --- | --- | --- |
| Có | Có | Đủ dữ kiện cho phân tích hai biến |
| Thiếu | Có | Chỉ có thể phân tích kênh nếu không cần thiết bị |
| Có | Thiếu | Chỉ có thể phân tích thiết bị nếu không cần kênh |
| Thiếu | Thiếu | Có khả năng chung một lỗi thu thập hoặc loại phiên |

Số lượng theo từng mẫu giúp kiểm tra các cặp thiếu đồng thời và đánh giá **complete-case analysis** (chỉ dùng dòng đủ biến) sẽ giữ lại bao nhiêu phần trăm mẫu. Việc hai trường thường thiếu cùng nhau **gợi ý** cùng nguyên nhân, chưa chứng minh được nguyên nhân.

## 6. Chiều thứ hai: phân tích dữ liệu thiếu theo thời gian

Từ ví dụ checkout:

| Tháng | Checkout | Thiếu contact_phone | Tỷ lệ thiếu |
| --- | ---: | ---: | ---: |
| 10/2026 | 300 | 50 | **16,67%** |
| 11/2026 | 450 | 135 | **30,00%** |

Tỷ lệ thiếu tăng từ 16,67% lên 30%, tức tăng **13,33 điểm phần trăm**. Nếu mô tả theo biến động tương đối, tỷ lệ thiếu tháng 11 cao khoảng **80%** so với tháng 10: \(30/16{,}67-1\approx 80\%\). Không nên gọi chênh lệch 13,33 điểm phần trăm là “tăng 13,33%”.

Một biểu đồ đường hoặc heatmap theo ngày/tuần/tháng giúp trả lời:

- Mức thiếu tăng **đột ngột** sau một đợt phát hành hay tăng dần qua nhiều kỳ?
- Có liên quan thời điểm chuyển SDK, thay đổi form hoặc thêm kênh thu hút mới không?
- Tỷ lệ thiếu tăng thật hay do **lượng bản ghi** thay đổi, khiến các nhóm ít người biến động mạnh?
- Event của những ngày gần hiện tại có **đủ thời gian đi qua pipeline** chưa?
- Có đợt **backfill** làm con số lịch sử thay đổi sau khi báo cáo đã xuất bản không?

### Chọn đồng hồ thời gian phù hợp

Phân biệt ít nhất ba thời điểm:

- **event_time / started_at:** khi checkout thực sự bắt đầu, dùng cho cohort hành vi.
- **ingested_at:** khi pipeline nhận bản ghi, dùng để điều tra độ trễ và sự cố truyền dữ liệu.
- **updated_at hoặc processed_at:** khi bản ghi được sửa hoặc xử lý, có thể cho thấy backfill hay đổi trạng thái.

Một bản ghi phát sinh cuối ngày 30/11 nhưng vào warehouse ngày 01/12 vẫn thường thuộc **cohort 30/11** khi theo dõi hành vi. Nếu nhóm tính theo ngày ingested_at thì một sự cố pipeline có thể trông giống thay đổi hành vi khách hàng.

### Cẩn thận với cohort chưa trưởng thành

Giả sử trạng thái thanh toán có thể đến trong vòng 24 giờ từ khi checkout bắt đầu. Nếu trích dữ liệu lúc 09:00, các checkout mới bắt đầu lúc 08:50 **chưa thể được đánh giá theo đủ cửa sổ 24 giờ**. Gắn trạng thái chưa nhận là thiếu dữ liệu lỗi sẽ làm tỷ lệ thiếu của ngày hiện tại tăng giả tạo.

Một cách kiểm tra là chỉ lấy các checkout có:

\[
\text{started_at} \le \text{as_of} - 24\text{ giờ}
\]

và đã tính thêm **độ trễ nhận dữ liệu thực tế** nếu pipeline có late-arriving events. Cần ghi rõ chính sách khóa số liệu và tính lại những ngày bị bổ sung dữ liệu.

## 7. Chiều thứ ba: phân tích dữ liệu thiếu theo phân khúc

Tính theo thiết bị từ bảng ví dụ:

| Thiết bị | Checkout hai tháng | Thiếu phone | Tỷ lệ thiếu |
| --- | ---: | ---: | ---: |
| Mobile | 500 | 160 | **32%** |
| Desktop | 250 | 25 | **10%** |

Nhìn chung, mobile có tỷ lệ thiếu cao hơn desktop **22 điểm phần trăm**. Nhưng để khoanh vùng sự cố phải kết hợp **thời gian × phân khúc**:

| Phân khúc | Tháng 10 | Tháng 11 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Mobile | 40/200 = **20%** | 120/300 = **40%** | **+20 điểm phần trăm** |
| Desktop | 10/100 = **10%** | 15/150 = **10%** | **0 điểm phần trăm** |

Thông tin này gợi ý kiểm tra **tracking hoặc form trên mobile** tại thời điểm chuyển tháng. Tuy vậy, chưa đủ để khẳng định một lần phát hành gây lỗi: cần kiểm tra phiên bản ứng dụng, hệ điều hành, kênh truy cập, sự thay đổi quy định bắt buộc nhập phone và logic pipeline.

Phân khúc thường hữu ích: thiết bị, phiên bản ứng dụng, trình duyệt, kênh thu hút, khu vực, quốc gia, người dùng mới/cũ, loại hợp đồng, trạng thái quy trình và đường đi qua các bước sản phẩm. Chỉ dùng những phân khúc được phép và thực sự giúp đưa ra quyết định.

### Bẫy khi phân khúc chính cũng bị thiếu

Nếu **device_type** bị NULL, việc group theo mobile/desktop rồi tự loại các bản ghi chưa biết thiết bị có thể làm tỷ lệ thiếu bị đánh giá thấp hoặc cao giả tạo. Hãy tạo nhóm **UNKNOWN** và báo riêng số lượng của nhóm này, hoặc giải thích rõ dữ liệu bị loại.

Đừng so sánh tỷ lệ giữa các nhóm khi một nhóm có chỉ vài checkout. Ví dụ, 2/5 = 40% và 200/500 = 40% cho cùng tỷ lệ nhưng **mức bất định rất khác nhau**. Luôn hiển thị tử số và mẫu số, cân nhắc khoảng tin cậy hoặc gộp kỳ/nhóm khi thích hợp và có ý nghĩa nghiệp vụ.

### Cẩn thận với thay đổi cơ cấu (mix effect)

Tỷ lệ thiếu chung bằng **trung bình có trọng số** theo các nhóm:

\[
r_t=\sum_g w_{g,t}r_{g,t}, \qquad
w_{g,t}=\frac{n_{g,t}}{\sum_h n_{h,t}}.
\]

Do đó, tỷ lệ chung có thể tăng vì **tỷ lệ thiếu trong nhóm** tăng, vì **tỷ trọng nhóm vốn thiếu nhiều** tăng, hoặc cả hai. Trong dữ liệu minh họa, tỷ trọng mobile ở mỗi tháng đều bằng hai phần ba, nên mức tăng tỷ lệ thiếu toàn bộ đến từ biến động **bên trong nhóm**, chủ yếu mobile.

Khi so sánh hai kỳ có cơ cấu khác nhau, nên phân rã thay đổi do cơ cấu và do tỷ lệ trong nhóm trước khi kết luận chất lượng tracking chung đã xấu đi. Không lấy trung bình cộng tỷ lệ các nhóm khi số lượng khác nhau.

## 8. Dữ liệu thiếu có mang tính ngẫu nhiên không?

Khái niệm **cơ chế thiếu (missingness mechanism)** giúp hiểu liệu dữ liệu còn lại có thể đại diện cho những quan sát bị thiếu hay không.

| Cơ chế | Ý nghĩa | Ví dụ minh họa | Hàm ý |
| --- | --- | --- | --- |
| **MCAR – Missing Completely At Random** | Xác suất thiếu không phụ thuộc vào giá trị quan sát hay giá trị không quan sát được đang xét | Một sự cố lấy mẫu ngẫu nhiên làm mất độc lập một số dòng, không liên quan người dùng hay hành vi | Complete-case có thể không lệch theo cơ chế thiếu, nhưng mất độ chính xác do giảm mẫu |
| **MAR – Missing At Random** | Khi đã điều kiện theo các biến quan sát được, xác suất thiếu không phụ thuộc thêm vào giá trị bị thiếu | Một số phiên bản mobile thường không gửi contact_phone; phiên bản ứng dụng được ghi đủ | Có thể cân nhắc xử lý dựa trên các biến đã quan sát, với các giả định phù hợp |
| **MNAR – Missing Not At Random** | Xác suất thiếu vẫn liên quan đến chính giá trị chưa quan sát, ngay cả sau khi xét các biến quan sát | Người có trải nghiệm tệ nhất ít hoàn thành khảo sát hài lòng hơn, kể cả sau khi xét thiết bị và kênh | Thường cần dữ liệu bổ sung, mô hình cơ chế thiếu hoặc phân tích độ nhạy |

**Không thể suy ra chắc chắn cơ chế chỉ bằng cách nhìn heatmap NULL.** Kiểm tra nhóm có/không thiếu theo biến quan sát được giúp phát hiện sự phụ thuộc và bác bỏ một số giả thuyết đơn giản, nhưng không chứng minh MAR hay loại trừ MNAR. Ngay cả khi một kiểm định MCAR không phát hiện khác biệt, điều đó cũng không phải bằng chứng chắc chắn rằng dữ liệu là MCAR.

Ví dụ: nếu khảo sát hài lòng chỉ ghi nhận câu trả lời của những người muốn phản hồi, trung bình điểm hài lòng của người trả lời **không tự động đại diện** cho toàn bộ khách hàng. Điền điểm trung bình vào nhóm không trả lời có thể khiến độ bất định bị đánh giá thấp và che giấu sự khác biệt.

Khi báo cáo, nên viết: **“Dữ liệu thiếu liên quan rõ với thiết bị và thời gian; hiện chưa đủ bằng chứng xác định cơ chế thiếu đầy đủ.”** Câu này trung thực hơn việc gắn nhãn “MAR” chỉ dựa trên một tương quan quan sát được.

## 9. Quy trình khám phá bằng Python với dữ liệu minh họa

Đoạn Python sau tạo **750 checkout giả định** từ bảng mục 4, với số lượng thiếu contact_phone và ô trống coupon_code đúng từng nhóm. Mục tiêu là thực hành phát hiện thiếu và tổng hợp theo một hoặc nhiều chiều; ví dụ không đọc hay gửi dữ liệu người dùng thật.

~~~python
import pandas as pd

# period, device, number of checkouts, missing phone, unused coupon
groups = [
    ("2026-10", "mobile", 200, 40, 120),
    ("2026-10", "desktop", 100, 10, 50),
    ("2026-11", "mobile", 300, 120, 240),
    ("2026-11", "desktop", 150, 15, 75),
]

records = []
for period, device, count, miss_phone, no_coupon in groups:
    for i in range(count):
        records.append({
            "checkout_id": f"{period}-{device}-{i}",
            "period": period,
            "device": device,
            "contact_phone": None if i < miss_phone else f"masked_{i}",
            "coupon_code": None if i < no_coupon else f"coupon_{i}",
        })

df = pd.DataFrame(records)
assert len(df) == 750
assert df["checkout_id"].notna().all()
assert df["checkout_id"].is_unique

# Theo hợp đồng chỉ số: phone là bắt buộc ở tất cả checkout;
# NULL và chuỗi chỉ có khoảng trắng đều được coi là thiếu.
phone_text = df["contact_phone"].astype("string").str.strip()
df["phone_missing"] = (
    phone_text.isna() | phone_text.eq("").fillna(False)
)

def summarize(data, dimensions):
    grouped = (
        data.groupby(dimensions, dropna=False)
            .agg(
                n=("checkout_id", "size"),
                missing=("phone_missing", "sum"),
            )
            .reset_index()
    )
    grouped["missing_rate_pct"] = 100 * grouped["missing"] / grouped["n"]
    return grouped

overall_missing = int(df["phone_missing"].sum())
overall_rate = 100 * overall_missing / len(df)
by_period = summarize(df, ["period"])
by_device = summarize(df, ["device"])
by_both = summarize(df, ["period", "device"])

print("Toan bo:", overall_missing, "/", len(df), "=", round(overall_rate, 2), "%")
print("Theo thang:")
print(by_period.to_string(index=False))
print("Theo thiet bi:")
print(by_device.to_string(index=False))
print("Theo thang x thiet bi:")
print(by_both.to_string(index=False))

assert overall_missing == 185
assert round(overall_rate, 2) == 24.67
assert int(by_period["missing"].sum()) == overall_missing
assert int(by_both["n"].sum()) == len(df)
~~~

Các giá trị cần xuất hiện: **185/750 = 24,67%**; tháng 10 **50/300 = 16,67%**, tháng 11 **135/450 = 30%**; mobile **160/500 = 32%**, desktop **25/250 = 10%**. Vì dữ liệu được tạo trực tiếp theo từng nhóm, mã này có thể chạy độc lập khi cài **pandas**.

Trong dữ liệu thật, cần làm thêm trước khi dùng mẫu code:

1. Kiểm tra **grain và khóa duy nhất**. Nếu dữ liệu ở cấp event, phải chuyển về một dòng mỗi checkout bằng quy tắc đã được xác minh.
2. Định nghĩa **eligible** theo nghiệp vụ. Nếu trường chỉ bắt buộc với một loại checkout, lọc đúng đối tượng đó trước khi tính mẫu số.
3. Chuẩn hóa chuỗi rỗng và **mã thiếu theo từng trường**, không áp dụng một danh sách chung tùy tiện.
4. Dùng thời gian nghiệp vụ sau khi thống nhất **timezone**, độ trễ và thời điểm khóa dữ liệu.
5. Giữ riêng các giá trị **không áp dụng, chưa đến thời điểm có dữ liệu, bị che quyền truy cập**.
6. Hiển thị cả **n**, **missing** và **missing_rate**, không chỉ bảng phần trăm.

Đặc biệt, nếu muốn phân tích nguyên nhân tỷ lệ thiếu của **coupon_code**, phải đổi câu hỏi và chỉ số. Không tự xếp mọi ô coupon rỗng vào nhóm lỗi chất lượng vì trong ví dụ đó là trường tùy chọn.

## 10. Từ dấu hiệu đến điều tra nguyên nhân

Một quy trình điều tra dữ liệu thiếu hữu ích:

~~~mermaid
flowchart TD
    A["Phát hiện tỷ lệ thiếu tăng"] --> B["Xác nhận metric và mẫu số"]
    B --> C["Phân rã theo biến, thời gian, phân khúc"]
    C --> D{"Có thay đổi nghiệp vụ hoặc cách ghi nhận?"}
    D -->|"Có"| E["Đối chiếu release, schema, điều kiện bắt buộc"]
    D -->|"Chưa rõ"| F["Kiểm tra nguồn, event, JOIN, độ trễ"]
    E --> G["Đối soát nguồn và bảng phân tích"]
    F --> G
    G --> H["Đánh giá sai lệch KPI và mô hình"]
    H --> I["Sửa nguồn/định nghĩa hoặc xử lý có điều kiện"]
    I --> J["Theo dõi sau sửa và ghi hạn chế"]
~~~

Với ví dụ contact_phone thiếu chủ yếu ở **mobile tháng 11**, danh sách giả thuyết có thể gồm:

- Một phiên bản ứng dụng mới bỏ gửi trường phone trong request.
- Logic form cho phép bỏ qua trường ở một đường đi mới.
- Hệ thống backend đổi tên trường hoặc thay đổi schema; pipeline ETL chưa cập nhật mapping.
- Có thêm loại khách hàng không bắt buộc cung cấp số điện thoại nhưng hợp đồng chỉ số chưa được sửa.
- Bộ lọc hoặc phép JOIN khiến số điện thoại không nối về đúng checkout.
- Chính sách quyền truy cập hoặc cơ chế masking mới làm trường hiển thị NULL ở bảng phân tích.

**Cách kiểm tra:** so sánh phiên bản ứng dụng và thời điểm release; đối soát vài bản ghi từ client đến backend và mart theo ID; xem phân bố giá trị NULL ở bảng gốc so với bảng biến đổi; kiểm tra tỷ lệ join không khớp, thay đổi schema và log pipeline. Nếu nguồn đã không có phone, sửa JOIN trong mart không thể khôi phục giá trị; nếu nguồn có mà mart thiếu, cần sửa phép biến đổi trước khi yêu cầu người dùng nhập lại.

## 11. Dữ liệu thiếu ảnh hưởng kết quả phân tích như thế nào?

| Công việc | Ảnh hưởng nếu thiếu có hệ thống | Điều cần kiểm tra |
| --- | --- | --- |
| **Dashboard/KPI** | Đếm thiếu giao dịch, sai tỷ lệ vì tử số/mẫu số không có cùng mức đầy đủ | Đối soát nguồn, cohort, độ trễ và thay đổi metric |
| **Phân khúc** | Loại nhóm UNKNOWN làm mất một nhóm quan trọng, sai cơ cấu | Tỷ lệ thiếu riêng theo nhóm; nhóm nào bị loại? |
| **Kiểm định giả thuyết** | Cỡ mẫu giảm, độ mạnh kiểm định thấp, ước lượng có thể lệch | Cơ chế thiếu, cân bằng đặc trưng, giả định của phương pháp |
| **A/B test** | Tracking khác giữa hai nhánh khiến đo lường tác động bị sai | Tỷ lệ thiếu theo treatment/control và thời gian; lỗi phân nhóm |
| **Dự báo/ML** | Mô hình học mẫu thiếu hoặc vô tình dùng thông tin tương lai | Chia dữ liệu theo thời gian, pipeline xử lý học trên train, đánh giá theo phân khúc |
| **Khuyến nghị kinh doanh** | Can thiệp dựa trên số liệu đại diện kém, đánh giá sai lợi ích | Tính độ nhạy với giả định và mức độ không chắc chắn |

### Ví dụ về nguy cơ thiên lệch

Giả sử chỉ những khách hàng thanh toán thành công mới có trường **payment_method** đầy đủ. Nếu loại toàn bộ dòng thiếu payment_method rồi phân tích tỷ lệ thanh toán thành công, tập còn lại sẽ thiên về khách thành công; tỷ lệ thành công ước tính có thể bị **thổi phồng**. Đây không phải lỗi giải quyết bằng việc điền “khác” cho những dòng thiếu, vì sự thiếu có liên quan đến **kết quả cần đo**.

Trong A/B test, nếu một phiên bản giao diện mới làm mất event chỉ ở nhánh thử nghiệm, so sánh số event thành công giữa hai nhánh có thể phản ánh **khác biệt đo lường** thay vì tác động thật. Cần đối soát với nguồn chuẩn và kiểm tra sự cân bằng của dữ liệu ghi nhận trước khi báo cáo hiệu ứng.

## 12. Chọn biện pháp xử lý theo mục đích và cơ chế

Không có một cách “điền NULL” phù hợp với mọi bài toán. Quyết định xử lý cần dựa trên mục tiêu, ý nghĩa nghiệp vụ, loại biến, tỷ lệ thiếu và giả định về cơ chế thiếu.

| Cách xử lý | Có thể phù hợp khi | Rủi ro và điều kiện |
| --- | --- | --- |
| **Sửa thu thập hoặc pipeline** | Mất trường do tracking, API, JOIN, schema, backfill | Ưu tiên nếu có thể khôi phục dữ liệu gốc; phải đối soát sau sửa |
| **Giữ nhãn UNKNOWN riêng** | Nhóm phân khúc có ý nghĩa “chưa biết” hoặc không thể suy ra | Không đồng nhất UNKNOWN với một nhóm nghiệp vụ thật |
| **Đánh dấu không áp dụng** | Trường không bắt buộc ở một loại đối tượng | Định nghĩa eligibility rõ; đừng tính thành lỗi thiếu |
| **Loại dòng hoàn chỉnh (complete-case)** | Tỷ lệ thiếu thấp và giả định thiếu phù hợp; mất mẫu có thể chấp nhận | Có thể gây bias nếu thiếu liên quan đến hành vi/kết quả |
| **Imputation đơn giản** | Phân tích khám phá hoặc mô hình có lý do dùng trung vị/mốt | Giảm biến thiên, làm sai quan hệ; không dùng cho khóa, sự kiện hoặc kết quả cốt lõi một cách tùy tiện |
| **Imputation theo mô hình/nhiều bộ dữ liệu** | Bài toán thống kê yêu cầu ước lượng, có biến hỗ trợ và giả định có cơ sở | Cần kiểm tra hội tụ, độ nhạy và truyền bất định; MAR không tự được bảo đảm |
| **Trọng số hiệu chỉnh** | Có cơ chế phản hồi/quan sát phụ thuộc biến đã biết và xác suất quan sát có thể ước tính | Trọng số lớn làm phương sai tăng; mô hình xác suất sai gây lệch |
| **Thu thêm dữ liệu hoặc phân tích độ nhạy** | Nghi ngờ MNAR hoặc dữ liệu thiếu ảnh hưởng quyết định quan trọng | Có thể chưa có một ước lượng điểm đáng tin; phải công khai kịch bản |

**Hai nguyên tắc tránh sai nghiêm trọng:**

1. **Không điền giá trị sau khi biết kết quả rồi đưa ngược về mô hình.** Trong phân tích dự báo, bộ imputer phải học tham số trên **tập train** và áp dụng nguyên tắc phù hợp lên validation/test; không dùng thông tin tương lai.
2. **Không impute khóa nghiệp vụ và kết quả một cách cơ học.** Một checkout_id thiếu hay booking_confirmed không được ghi nhận không thể được biến thành “đơn thành công” chỉ bằng điền giá trị trung bình. Cần xác minh với nguồn có thẩm quyền hoặc loại khỏi phép suy luận phù hợp và báo giới hạn.

Đối với tỷ lệ hoặc kiểm định có dữ liệu thiếu đáng kể, nên so sánh **kịch bản**: complete-case, xử lý có điều kiện và các giả định thận trọng. Nếu kết luận đảo chiều giữa các giả định hợp lý, khuyến nghị cần nhấn mạnh độ bất định hoặc đề xuất bổ sung đo lường.

## 13. Thiết kế giám sát chất lượng dữ liệu thiếu

Phân tích một lần giúp phát hiện vấn đề; **giám sát lặp lại** giúp phát hiện khi dữ liệu lại xấu đi. Chọn các trường quan trọng theo vai trò nghiệp vụ và thiết lập chỉ số giám sát:

- **Completeness rate theo trường:** số dòng có giá trị hợp lệ / số dòng đủ điều kiện.
- **Missing rate theo thời gian:** ngày, tuần, tháng theo event_time và theo thời gian nhận dữ liệu khi cần.
- **Missing rate theo phân khúc trọng yếu:** thiết bị, phiên bản, thị trường, kênh; có nhóm UNKNOWN.
- **Số lượng và mẫu số:** tránh chỉ nhìn tỷ lệ của nhóm có rất ít quan sát.
- **Độ trễ pipeline và backfill:** tỷ lệ sự kiện đến muộn, ngày nào đã chốt, ngày nào còn tính lại.
- **Đối soát upstream → mart:** mức chênh dữ liệu thiếu ở nguồn so với sau xử lý, số bản ghi không nối được khóa.

Ngưỡng cảnh báo cần dựa trên **yêu cầu nghiệp vụ**, đặc điểm mùa vụ và biến động lịch sử, không chọn tùy tiện một con số cố định cho mọi trường. Ví dụ, thiếu checkout_id có thể cần cảnh báo rất nghiêm, còn coupon_code bỏ trống là bình thường. Khi tỷ lệ vượt ngưỡng, dashboard nên cho phép truy xuống **thời gian × phân khúc × phiên bản** và dẫn tới chủ sở hữu nguồn hoặc pipeline.

Một mẫu thông báo sự cố có thể gồm: “contact_phone thiếu 40% ở mobile tháng 11, tăng 20 điểm phần trăm so với tháng 10; n=300, thiếu=120; desktop ổn định 10%; nghi vấn thay đổi tracking mobile, **chưa xác nhận nguyên nhân**; đang đối soát backend và mart.” Cách viết này nêu đủ **mức độ, phạm vi, độ tin cậy và bước tiếp theo**.

## 14. Bài tập thực hành

### Đề bài

Một nhóm phân tích nhận bảng **giả định, độc lập với ví dụ chính** cho trường bắt buộc **shipping_contact**:

| Kỳ | Thiết bị | Checkout đủ điều kiện | Thiếu shipping_contact |
| --- | --- | ---: | ---: |
| Kỳ 0 | Mobile | 100 | 10 |
| Kỳ 0 | Desktop | 200 | 10 |
| Kỳ 1 | Mobile | 200 | 60 |
| Kỳ 1 | Desktop | 100 | 10 |

Hãy tự giải trước khi xem phần đối chiếu:

1. Tính tỷ lệ thiếu chung mỗi kỳ và mức thay đổi theo **điểm phần trăm**.
2. Tính tỷ lệ thiếu theo thiết bị ở từng kỳ; xác định phân khúc thay đổi mạnh nhất.
3. Nếu người quản lý nói “toàn bộ hệ thống lỗi do tỷ trọng mobile tăng”, hãy đánh giá kết luận đó.
4. Đề xuất ít nhất ba phép kiểm tra để tìm nguồn gốc khả dĩ và một cách báo cáo giới hạn của kết quả.

### Tự đối chiếu

- **Kỳ 0:** thiếu \(10+10=20\) trên \(100+200=300\) checkout, tức **6,67%**.
- **Kỳ 1:** thiếu \(60+10=70\) trên \(200+100=300\), tức **23,33%**; tăng khoảng **16,67 điểm phần trăm**.
- **Mobile:** \(10/100=10\%\) → \(60/200=30\%\), tăng **20 điểm phần trăm**.
- **Desktop:** \(10/200=5\%\) → \(10/100=10\%\), tăng **5 điểm phần trăm**.
- Tỷ trọng mobile **có tăng** từ \(100/300=33,33\%\) lên \(200/300=66,67\%\), nên cơ cấu góp phần vào biến động chung. Tuy nhiên **tỷ lệ thiếu bên trong cả hai nhóm cũng tăng**, đặc biệt mobile; không thể quy toàn bộ mức tăng cho cơ cấu.
- Cần kiểm tra phiên bản ứng dụng/release, điều kiện bắt buộc nhập trường, bảng nguồn so với mart, log API, khóa JOIN và độ trễ sự kiện. Kết luận đúng mức là **“thiếu tăng, mạnh nhất ở mobile; cơ cấu và tỷ lệ trong nhóm đều thay đổi; nguyên nhân kỹ thuật/nghiệp vụ chưa được xác nhận”**.

## 15. Checklist trước khi phát hành kết quả phân tích dữ liệu thiếu

- [ ] Đã xác định **đơn vị quan sát (grain)**, tập đủ điều kiện và mẫu số của từng trường.
- [ ] Đã phân biệt NULL, chuỗi rỗng, mã thiếu, không áp dụng, chưa đến lúc có và dữ liệu bị che.
- [ ] Đã tính **số lượng thiếu và tỷ lệ thiếu theo từng biến**, kèm mức ảnh hưởng nghiệp vụ.
- [ ] Đã phân tích theo **thời gian nghiệp vụ**, biết độ trễ và thời điểm chốt dữ liệu.
- [ ] Đã phân tích theo **phân khúc** và giao giữa **thời gian × phân khúc**; có nhóm UNKNOWN khi cần.
- [ ] Đã kiểm tra thay đổi **cơ cấu**, không suy biến động chung thành biến động của từng nhóm.
- [ ] Đã xem xét **mẫu thiếu đồng thời nhiều biến**, số dòng còn lại nếu complete-case.
- [ ] Đã kiểm tra nguồn, pipeline, schema, JOIN, tracking, backfill và các ngoại lệ nghiệp vụ.
- [ ] Đã phân biệt dấu hiệu quan sát với cơ chế MCAR/MAR/MNAR **chưa thể xác nhận hoàn toàn**.
- [ ] Đã đánh giá ảnh hưởng đến KPI, kiểm định, phân tích thử nghiệm, phân khúc và dự báo.
- [ ] Mọi cách loại dòng hoặc impute đều có lý do, giả định và kế hoạch kiểm tra độ nhạy.
- [ ] Báo cáo có **tử số, mẫu số, đơn vị, giới hạn kết luận, chủ sở hữu và bước xử lý tiếp**.

**Ghi nhớ:** Không có một “tỷ lệ thiếu của toàn bộ dữ liệu” đủ để kết luận dữ liệu dùng được hay không. Phải phân tích dữ liệu thiếu theo **biến, thời gian và phân khúc**, luôn gắn với quy trình tạo dữ liệu và quyết định kinh doanh. Khi thiếu có hệ thống, vấn đề lớn nhất thường không chỉ là mất một số dòng, mà là **mất khả năng suy luận đáng tin** về chính những nhóm hoặc thời điểm quan trọng nhất.
