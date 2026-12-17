# Nhận diện điểm gãy, bất thường và nhóm đóng góp lớn

Trong **Data Analytics**, một đồ thị KPI tăng hoặc giảm không đủ để kết luận hoạt động kinh doanh đã thay đổi theo cơ chế nào. Cùng một chuỗi số liệu có thể chứa **điểm gãy** (mức hoạt động thay đổi tương đối bền vững), **bất thường cục bộ** (một thời điểm khác thường), và những **nhóm đóng góp khác chiều** (một kênh tăng mạnh nhưng kênh khác giảm). Nếu chỉ xem tổng toàn hệ thống, các thay đổi có thể che khuất hoặc triệt tiêu nhau.

Ví dụ, số đơn tuần của ứng dụng tăng liên tiếp sau một đợt cập nhật, trong khi một tuần số đơn web sụt mạnh. Tổng đơn trong tuần sụt có thể trông như trở về bình thường, dù ứng dụng vẫn giữ mặt bằng cao. Công việc **khám phá dữ liệu (Exploratory Data Analysis, EDA)** là làm rõ mẫu hình đó, kiểm tra chất lượng dữ liệu, mô tả **độ lớn và nơi phát sinh chênh lệch**, rồi đề xuất giả thuyết để kiểm chứng. EDA **không tự chứng minh** rằng một bản phát hành, chiến dịch hay thay đổi chính sách là nguyên nhân.

Bài thuộc chương **Khám phá dữ liệu** này hướng dẫn cách nhận diện ba hiện tượng trên bằng thống kê mô tả, phân rã theo nhóm và Python/pandas, nhằm tạo đầu vào có căn cứ cho kiểm định giả thuyết, phân khúc và dự báo.

> **Dữ liệu học tập:** Mọi tuần, số đơn và tên kênh bên dưới là **giả định**. Mỗi dòng đại diện cho **một kênh trong một tuần lịch đã chốt đầy đủ**; một đơn được gán vào đúng một kênh và không bị trùng. Định nghĩa này chỉ có hiệu lực trong tình huống minh họa, không phải đặc điểm mặc định của mọi hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **điểm gãy về mức, xu hướng hoặc độ biến thiên**, **bất thường đơn lẻ**, **mùa vụ** và **lỗi đo lường**.
2. Xác định đúng **hạt dữ liệu, trục thời gian, nhóm so sánh, thời kỳ nền (baseline)** và điều kiện hoàn tất dữ liệu trước khi vẽ đồ thị.
3. Dùng bảng, biểu đồ, trung vị/MAD và phép so sánh lân cận để **phát hiện ứng viên cần điều tra**, không gán nhãn lỗi dữ liệu từ một ngưỡng thống kê.
4. Phân rã thay đổi KPI toàn hệ thống thành **đóng góp có dấu** của từng kênh, giải thích trường hợp tỷ trọng đóng góp vượt 100%.
5. Kiểm tra khả năng **tổng tăng nhưng một nhóm giảm**, hoặc **tổng ổn định nhưng thành phần thay đổi**.
6. Viết mã pandas tự chứa, làm kiểm tra nhạy cảm và trình bày kết luận EDA theo dạng **quan sát → bằng chứng → giả thuyết → kiểm chứng tiếp theo**.

## 2. Phân biệt bốn hiện tượng nhìn có vẻ giống nhau

| Hiện tượng | Đặc điểm mô tả | Ví dụ | Câu cần kiểm tra |
| --- | --- | --- | --- |
| **Điểm gãy mức (level shift)** | Chuỗi chuyển sang một mặt bằng cao/thấp khác, tồn tại qua nhiều kỳ. | Đơn app từ khoảng 80–85 lên 120–135 đơn/tuần. | Có đủ tuần sau thay đổi để đánh giá tính bền vững không? |
| **Điểm gãy xu hướng (trend break)** | Tốc độ tăng/giảm theo thời gian đổi hướng hoặc đổi độ dốc. | Đơn đang tăng 2/tuần rồi chuyển sang giảm 5/tuần. | Có phải thay đổi độ dốc chứ không chỉ là một tuần đặc biệt? |
| **Bất thường cục bộ (local anomaly)** | Một thời điểm lệch đáng kể so với bối cảnh gần đó. | Web rơi xuống 50 đơn trong tuần mà hai tuần kề đều 100. | Đây là hoạt động thật, sự cố, ngày nghỉ hay thiếu dữ liệu? |
| **Mùa vụ / chu kỳ** | Mẫu hình lặp theo thứ, tuần, tháng, lễ hoặc cao điểm kinh doanh. | Đơn tăng đều mỗi cuối tháng. | Có lặp lại ở các chu kỳ tương ứng trước đó không? |

**Bất thường thống kê** không đồng nghĩa **lỗi dữ liệu**. Một tuần sụt đơn do cổng thanh toán gặp sự cố là một **biến cố kinh doanh thật** nếu nguồn ghi nhận chính xác; xóa tuần đó khỏi báo cáo sẽ che mất tín hiệu cần xử lý. Ngược lại, thiếu một trang API có thể tạo sụt giảm giả; phải khắc phục dữ liệu trước khi diễn giải kinh doanh.

Điểm gãy cũng có thể xuất hiện ở **độ biến thiên** chứ không chỉ trung bình: sau một thay đổi hệ thống, mức trung bình có thể giữ nguyên nhưng dao động giữa các tuần lớn hơn nhiều. Trong bài, tình huống chính minh họa **đổi mức** và **một tuần lệch cục bộ**.

### 2.1. Phát hiện ứng viên khác với xác nhận nguyên nhân

Một phép kiểm tra EDA có thể cho thấy **mức hoạt động sau 05/10 cao hơn trước**, nhưng chưa cho biết do chiến dịch, sản phẩm, thay đổi thành phần khách, mùa vụ hay thay đổi quy tắc đếm. Muốn kết luận nhân quả cần thêm bằng chứng, nhóm so sánh thích hợp hoặc thiết kế thử nghiệm. Nếu mốc thay đổi được chọn **sau khi đã nhìn thấy biểu đồ**, rủi ro chọn mốc thuận lợi và kiểm tra nhiều lần cũng phải được công bố.

## 3. Tình huống: tám tuần, ba kênh, một điểm gãy và một tuần sụt

Nhóm phân tích theo dõi **số đơn thanh toán thành công** theo tuần, với ba kênh `web`, `app`, `partner`. Tuần bắt đầu vào **thứ Hai** theo múi giờ nghiệp vụ thống nhất. Trong tình huống giả định, tuần từ **05/10/2026** là mốc cần so sánh với bốn tuần trước đó.

| Tuần bắt đầu | Giai đoạn | web | app | partner | Tổng số đơn |
| --- | --- | ---: | ---: | ---: | ---: |
| 07/09/2026 | Baseline | 100 | 80 | 20 | **200** |
| 14/09/2026 | Baseline | 110 | 85 | 20 | **215** |
| 21/09/2026 | Baseline | 105 | 80 | 25 | **210** |
| 28/09/2026 | Baseline | 105 | 85 | 25 | **215** |
| 05/10/2026 | Sau mốc | 100 | 120 | 30 | **250** |
| 12/10/2026 | Sau mốc | 100 | 125 | 35 | **260** |
| 19/10/2026 | Sau mốc | **50** | 130 | 30 | **210** |
| 26/10/2026 | Sau mốc | 100 | 135 | 35 | **270** |

Nhìn vào bảng:

- Trước 05/10, **tổng đơn** nằm trong khoảng **200–215**, trung bình **210 đơn/tuần**.
- Từ 05/10, **app** đạt **120, 125, 130, 135** — cao hơn rõ rệt mức **80–85** trước đó.
- Web ở mức khoảng 100 trong phần lớn các tuần, **trừ tuần 19/10 chỉ còn 50**.
- Tổng tuần 19/10 bằng **210**, đúng bằng trung bình baseline, nhưng điều đó **không có nghĩa các kênh đã trở lại cơ cấu cũ**.

**Giả định chất lượng:** cả **24 tổ hợp tuần × kênh** đều có số đơn hợp lệ, không thiếu kỳ, không trùng khóa, không có bản cập nhật sau chốt và các kênh là những nhóm loại trừ nhau. Với nguồn thật, phải kiểm tra các điều kiện này thay vì tự suy từ bảng trông đầy đủ.

## 4. Trước khi tìm bất thường: kiểm tra hạt và độ bao phủ

Một lần JOIN đơn hàng với nhiều dòng hàng có thể nhân số đơn; một tuần không có dòng có thể là **0 thật** hoặc **pipeline chưa chạy**. Vì thế, thứ tự EDA nên là **kiểm tra nguồn → tổng hợp đúng grain → đảm bảo thời gian liên tục → khám phá**.

### 4.1. Các câu hỏi tiền kiểm

1. **Một dòng đang đại diện cho gì?** Ở đây là một **tuần–kênh**, không phải một đơn hoặc một lượt truy cập.
2. **Khóa nào phải duy nhất?** Cặp `(week_start, channel)`.
3. **Tuần đã chốt chưa?** Dữ liệu thanh toán có độ trễ; tuần cuối chưa đủ có thể thấp giả.
4. **Có đủ cả ba kênh cho mọi tuần không?** Thiếu riêng `web` có thể tạo điểm gãy giả.
5. **Quy tắc đếm có đổi không?** Nếu đổi từ đếm `payment_id` sang đếm `order_id`, đồ thị có thể nhảy mà không có thay đổi nhu cầu thật.
6. **Có khớp tổng nguồn đối chứng không?** Đối soát số đơn theo ngày/kênh với nguồn có thẩm quyền nếu khả thi.

Khi dữ liệu có ngày hoặc tuần chưa chốt, nên giữ **NULL kèm trạng thái** cho số chưa biết, không lấp bằng 0 chỉ để có một đường biểu đồ liên tục. **Số 0 thật** vẫn cần được giữ, bởi nó là thông tin kinh doanh hợp lệ.

### 4.2. Chọn mức thời gian theo câu hỏi

Tổng theo tuần giúp giảm nhiễu ngày trong tuần, nhưng cũng có thể **che sự cố một ngày**. Nếu phát hiện một tuần bất thường, hãy xem tiếp dữ liệu **theo ngày hoặc giờ**, đặc biệt là log hệ thống và trạng thái đơn. Ngược lại, dùng dữ liệu giờ để suy điểm gãy dài hạn mà không điều chỉnh chu kỳ giờ/ngày sẽ tạo rất nhiều cảnh báo giả.

Không so tuần đủ bảy ngày với tuần mới chạy ba ngày; không trộn tuần bắt đầu Chủ nhật và thứ Hai; không bỏ qua thay đổi múi giờ khi phân nhóm timestamp.

## 5. Phát hiện điểm gãy mức bằng baseline và đoạn sau

### 5.1. So sánh cùng độ dài cửa sổ

Chia đúng **bốn tuần trước 05/10** và **bốn tuần từ 05/10**. Với mỗi giai đoạn, tính **trung bình đơn/tuần** trên cùng định nghĩa:

\[
\overline{Y}_{\mathrm{before}}
=\frac{200+215+210+215}{4}
=\mathbf{210}.
\]

\[
\overline{Y}_{\mathrm{after}}
=\frac{250+260+210+270}{4}
=\mathbf{247{,}5}.
\]

Chênh lệch tuyệt đối và tương đối:

\[
\Delta Y=247{,}5-210=\mathbf{+37{,}5}\text{ đơn/tuần},
\]

\[
\%\Delta Y
=\frac{247{,}5-210}{210}\times100
\approx\mathbf{+17{,}86\%}.
\]

Tổng bốn tuần baseline là **840**, bốn tuần sau là **990**, hơn **150 đơn**; kết quả này nhất quán với chênh lệch trung bình **37,5 × 4 = 150** vì số tuần hai giai đoạn bằng nhau.

**Diễn giải đúng:** số đơn trung bình mỗi tuần trong cửa sổ sau **cao hơn 17,86%** so với bốn tuần trước trong **bộ dữ liệu giả định**. **Không kết luận** “một thay đổi làm tăng 17,86%” nếu chưa loại trừ yếu tố khác và chưa có thiết kế đánh giá tác động.

### 5.2. Vì sao đây là ứng viên điểm gãy chứ không chỉ một tuần cao?

Sau 05/10, tổng đơn cao hơn baseline ở **05/10, 12/10, 26/10**, còn tuần 19/10 bị kéo xuống vì web. Quan trọng hơn, riêng **app** tăng lên mặt bằng trên 120 trong **cả bốn tuần sau**, thay vì chỉ có một đỉnh.

Một điểm gãy có thể biểu hiện bằng:

- **Mức mới duy trì** sau một mốc thời gian.
- **Độ dốc thay đổi** khi so đường xu hướng trước/sau.
- **Độ phân tán thay đổi**, dù trung bình gần như giữ nguyên.
- **Cơ cấu nhóm đổi**, khiến tổng thay đổi ít hơn từng thành phần.

Với **chỉ bốn quan sát trước và bốn quan sát sau**, chưa thể khẳng định xu hướng mới bền vững hay có ý nghĩa thống kê. Cần thêm nhiều chu kỳ tương đương, kiểm tra mùa vụ và những thay đổi nghiệp vụ đồng thời.

### 5.3. Trung vị và MAD: một tín hiệu tham khảo

Khi muốn phát hiện các giá trị khác nhiều so với baseline, có thể dùng **trung vị** và **median absolute deviation (MAD)**:

\[
m=\operatorname{median}(Y_{\mathrm{baseline}}),
\quad
\mathrm{MAD}=\operatorname{median}(|Y_i-m|).
\]

Với bốn tổng baseline **[200, 215, 210, 215]**, trung vị là **212,5**, còn MAD là **2,5**. Một điểm chuẩn hóa tham khảo:

\[
z_{\mathrm{robust}}(y)
=\frac{0{,}6745(y-m)}{\mathrm{MAD}},
\qquad \mathrm{MAD}>0.
\]

| Tuần sau mốc | Tổng đơn | Điểm robust so baseline (xấp xỉ) |
| --- | ---: | ---: |
| 05/10 | 250 | **10,12** |
| 12/10 | 260 | **12,82** |
| 19/10 | 210 | **−0,67** |
| 26/10 | 270 | **15,51** |

Giá trị tuyệt đối lớn chỉ cho biết điểm **khác mạnh so với baseline được chọn**. Ba tuần cao liên tiếp theo giai đoạn là một dấu hiệu đáng xem xét về **thay đổi mặt bằng**, chứ không nên tùy tiện xóa chúng như ba lỗi dữ liệu riêng.

**Cảnh báo quan trọng:** chỉ **bốn điểm** làm trung vị/MAD rất kém ổn định, dễ cho điểm chuẩn hóa cực lớn khi MAD nhỏ. Một ngưỡng phát hiện kinh nghiệm như \(|z|>3,5\) có thể dùng để **xếp hàng điều tra**, nhưng không phải bằng chứng kiểm định, mức ý nghĩa thống kê hay quy tắc xóa dữ liệu. Nếu **MAD = 0**, công thức trên không xác định; cần quy tắc xử lý khác, không chia cho 0.

## 6. Nhận diện bất thường cục bộ mà không đánh đồng với điểm gãy

### 6.1. Đặt tuần 19/10 trong bối cảnh lân cận

Ba tuần kề nhau cho kết quả:

| Kênh | 12/10 | **19/10** | 26/10 |
| --- | ---: | ---: | ---: |
| web | 100 | **50** | 100 |
| app | 125 | 130 | 135 |
| partner | 35 | 30 | 35 |
| **Tổng** | **260** | **210** | **270** |

Nếu dùng **trung bình hai tuần liền kề** làm mức tham khảo mô tả cho 19/10:

\[
\text{Tổng tham khảo}_{19/10}
=\frac{260+270}{2}
=265.
\]

\[
\text{Chênh lệch}_{19/10}
=210-265=\mathbf{-55}\text{ đơn}.
\]

Phân rã đúng theo kênh:

| Kênh | Mức tham khảo (12/10 và 26/10) | Số thực 19/10 | Chênh lệch |
| --- | ---: | ---: | ---: |
| web | 100 | 50 | **−50** |
| app | 130 | 130 | **0** |
| partner | 35 | 30 | **−5** |
| **Tổng** | **265** | **210** | **−55** |

Web chiếm **50/55 ≈ 90,91% độ hụt so với mức tham khảo**, partner chiếm **5/55 ≈ 9,09%**; app không gây hụt theo cách đối chiếu này. Kết quả mô tả **đóng góp số học vào chênh lệch tại tuần 19/10**, **không chứng minh nguyên nhân** sụt giảm web.

Tuần 19/10 có thể liên quan đến lỗi đăng nhập, lỗi thanh toán, lịch bảo trì, thay đổi chính sách phân bổ kênh, mùa vụ hoặc thiếu dữ liệu. Vì đây là **một tuần ở giữa**, dùng hai tuần lân cận có ích để tìm tín hiệu. Nhưng trong vận hành **theo thời gian thực**, ngày hoặc tuần tương lai **chưa có sẵn**; cách so này chỉ dùng cho **phân tích hồi cứu**, không được xem là bộ phát hiện cảnh báo trực tuyến không dùng dữ liệu tương lai.

### 6.2. Chọn chuẩn tham khảo phù hợp

Các cách phát hiện bất thường thường dùng:

- **So với cùng thứ/tuần mùa vụ:** ví dụ thứ Hai tuần này so với các thứ Hai cùng loại gần đây.
- **Rolling median và MAD:** dùng cửa sổ lịch sử đầy đủ, có đủ mẫu, tránh để một điểm bất thường kéo đường tham chiếu.
- **So với dự báo có khoảng dự đoán:** kiểm tra sai số ngoài dải dự kiến, có tính đến xu hướng và mùa vụ.
- **Phát hiện theo từng nhóm:** một kênh có thể bất thường dù tổng vẫn trong khoảng bình thường.
- **Theo dõi tỷ lệ:** nếu lưu lượng phiên giảm một nửa, số đơn giảm theo có thể không đồng nghĩa tỷ lệ chuyển đổi xấu đi.

Lựa chọn phương pháp phụ thuộc chu kỳ, cỡ mẫu và mức rủi ro. Không áp một ngưỡng chung cho mọi kênh nếu quy mô và biến động khác nhau.

### 6.3. Phân biệt bất thường thật với lỗi dữ liệu

Khi một tuần giảm mạnh, cần đối chiếu:

1. **Tính đầy đủ nguồn:** trạng thái job, số trang API, watermark, đối soát số bản ghi.
2. **Thay đổi schema/logic:** định nghĩa `PAID`, thời gian gán kênh, phép khử trùng.
3. **Sự kiện kinh doanh:** triển khai sản phẩm, bảo trì, ngày lễ, đứt nguồn cung, ngân sách quảng cáo.
4. **Mẫu số:** số phiên, khách đủ điều kiện, lượt tiếp cận — nếu KPI là số đơn, cần kiểm tra cơ hội tạo đơn có đổi không.

Một đỉnh hoặc đáy bất thường **có thể là điều doanh nghiệp cần biết**. Đừng loại bỏ trước khi xác minh và ghi nhận lý do.

## 7. Nhóm đóng góp lớn: phân rã chênh lệch tổng có dấu

### 7.1. Tính theo từng kênh, cùng mức thời gian

Vì ba kênh **loại trừ nhau** và tổng đơn bằng tổng số đơn của các kênh, có thể phân rã chênh lệch tổng bằng chênh lệch trung bình của từng kênh.

| Kênh | Mean baseline (đơn/tuần) | Mean sau mốc | Chênh lệch có dấu |
| --- | ---: | ---: | ---: |
| web | 105,0 | 87,5 | **−17,5** |
| app | 82,5 | 127,5 | **+45,0** |
| partner | 22,5 | 32,5 | **+10,0** |
| **Tổng** | **210,0** | **247,5** | **+37,5** |

Công thức phân rã:

\[
Y_t=\sum_g Y_{g,t},
\qquad
\Delta Y=\sum_g(\overline{Y}_{g,\mathrm{after}}
-\overline{Y}_{g,\mathrm{before}}).
\]

Thay số:

\[
\mathbf{+37{,}5}=\underbrace{-17{,}5}_{web}
+\underbrace{45}_{app}
+\underbrace{10}_{partner}.
\]

Điều này nói rằng **app là nhóm đóng góp tăng tuyệt đối lớn nhất** (+45 đơn/tuần), partner cũng tăng (+10), còn web **bù trừ giảm** (−17,5). Nếu chỉ xem +37,5 đơn/tuần ở tổng, nhóm phân tích có thể bỏ qua mức tăng 45 của app.

**Điều kiện để phép cộng chính xác:** các nhóm phải **không chồng lấn**, cùng kỳ, cùng quy tắc đếm và tổng toàn hệ thống đúng bằng tổng các nhóm. Nếu một đơn xuất hiện ở hai kênh hoặc có nhóm “unknown” bị bỏ sót, phân rã sẽ không khép kín.

### 7.2. Tỷ trọng đóng góp có thể vượt 100%

Nếu muốn lấy tỷ trọng so với **chênh lệch ròng +37,5**, có thể tính:

\[
\text{Net contribution share}_g
=\frac{\Delta Y_g}{\Delta Y_{\mathrm{total}}}\times100\%.
\]

| Kênh | Chênh lệch | Tỷ trọng so với **mức tăng ròng** |
| --- | ---: | ---: |
| web | −17,5 | **−46,67%** |
| app | +45 | **120,00%** |
| partner | +10 | **26,67%** |
| **Tổng** | **+37,5** | **100,00%** |

**App đóng góp 120% không phải lỗi toán học.** Các nhóm tăng góp **+55** trong khi web giảm **−17,5**, nên mức tăng ròng chỉ còn **+37,5**. Những tỷ trọng có dấu cộng lại bằng 100%.

Tuy nhiên, tỷ trọng so với **chênh lệch ròng** có thể rất khó diễn giải khi \(\Delta Y_{\mathrm{total}}\) nhỏ hoặc bằng 0. Nếu tổng thay đổi gần 0 do bù trừ lớn, các tỷ lệ có thể cực lớn hoặc không xác định. Khi đó nên báo:

- **Chênh lệch tuyệt đối có dấu** của từng nhóm.
- **Tổng phần tăng** và **tổng phần giảm** tách biệt.
- Nếu cần, tỷ trọng trong **riêng phần tăng**: app \(45/55≈81{,}82\%\), partner \(10/55≈18{,}18\%\).

**Không dùng số tuyệt đối \(|\Delta Y_g|\)** rồi gọi đó là “đóng góp vào mức tăng ròng”: nó làm mất dấu âm và có thể che việc bù trừ.

### 7.3. Nhóm lớn về quy mô không nhất thiết đóng góp lớn cho biến động

Một kênh chiếm nhiều đơn ở baseline có thể không phải động lực tăng trưởng. Ngược lại, một kênh nhỏ nhưng tăng nhanh có thể đóng góp nhiều vào chênh lệch. Vì vậy cần xem song song:

1. **Quy mô hiện tại** (số đơn ở kỳ sau).
2. **Chênh lệch tuyệt đối** so với baseline.
3. **Thay đổi tương đối** trên mức baseline của chính nhóm.
4. **Tỷ trọng đóng góp vào chênh lệch toàn hệ thống**.

Với những nhóm có baseline **bằng 0**, phần trăm tăng tương đối có mẫu số bằng 0 nên **không xác định**. Đừng hiển thị một tỷ lệ tăng vô hạn hoặc tự gán 100%; có thể báo “từ 0 lên N đơn” cùng độ lớn tuyệt đối và giải thích nhóm mới.

## 8. Kiểm tra độ nhạy: một tuần sụt có làm thay đổi kết luận?

Vì tuần 19/10 sụt riêng ở web, hãy thử **báo cáo độ nhạy**, tính trung bình giai đoạn sau **không gồm tuần 19/10**. Đây là cách hỏi “kết luận mô tả có phụ thuộc mạnh vào tuần đó không?”, **không phải phép xóa tuần bất lợi khỏi báo cáo chính thức**.

Ba tuần sau còn lại có tổng **250 + 260 + 270 = 780**, trung bình **260 đơn/tuần**. So với baseline **210**, chênh lệch **+50 đơn/tuần**, tương đương khoảng **+23,81%**.

| Kênh | Mean baseline | Mean sau mốc **trừ 19/10** | Chênh lệch |
| --- | ---: | ---: | ---: |
| web | 105,00 | 100,00 | **−5,00** |
| app | 82,50 | 126,67 | **+44,17** |
| partner | 22,50 | 33,33 | **+10,83** |
| **Tổng** | **210,00** | **260,00** | **+50,00** |

Diễn giải thận trọng:

- **Đà tăng của app vẫn xuất hiện** khi không xét tuần 19/10; đây là tín hiệu thay đổi mặt bằng đáng điều tra.
- **Mức giảm của web ở giai đoạn sau nhạy cảm mạnh** với một tuần 19/10. Nếu web bị sự cố thật, nó vẫn phải nằm trong KPI chính thức.
- Nếu nhà phân tích chỉ giữ những tuần “đẹp” để ước lượng mức tăng thì kết quả bị **thiên lệch lựa chọn**. Bản báo cáo chính nên giữ đủ tuần và trình bày phép loại trừ **như một phân tích độ nhạy**, có lý do rõ ràng.

Không thể lấy chênh lệch **+50** ở ba tuần sau để so như một thước đo tác động nhân quả với bốn tuần baseline; hai cửa sổ khác độ dài và có thể khác điều kiện mùa vụ. Nó chỉ giúp thấy **mức phụ thuộc của mô tả** vào một điểm.

## 9. Thực hành Python/pandas: phân tích từ dữ liệu thô đến bảng đóng góp

Đoạn mã sau tự chứa toàn bộ **24 tổ hợp tuần–kênh** và các kiểm tra số học. Mã chỉ minh họa EDA; không truy cập hệ thống ngoài và không chạy mô hình thay đổi điểm gãy tự động.

### 9.1. Tạo và kiểm tra dữ liệu

~~~python
import numpy as np
import pandas as pd

weeks = pd.date_range(
    "2026-09-07", periods=8, freq="7D"
)
channels = ["web", "app", "partner"]

web =     [100, 110, 105, 105, 100, 100,  50, 100]
app =     [ 80,  85,  80,  85, 120, 125, 130, 135]
partner = [ 20,  20,  25,  25,  30,  35,  30,  35]

records = pd.DataFrame({
    "week_start": np.repeat(weeks, len(channels)),
    "channel": np.tile(channels, len(weeks)),
    "paid_orders": np.column_stack(
        [web, app, partner]
    ).reshape(-1),
})

assert len(records) == 24
assert not records.duplicated(
    ["week_start", "channel"]
).any()
assert records["paid_orders"].notna().all()
assert (records["paid_orders"] >= 0).all()
assert records["week_start"].nunique() == 8
assert records.groupby("week_start")["channel"].nunique().eq(3).all()
assert set(records["channel"]) == set(channels)

weekly = (
    records.groupby("week_start", as_index=False)
    .agg(total_orders=("paid_orders", "sum"))
    .sort_values("week_start")
)
assert weekly["total_orders"].tolist() == [
    200, 215, 210, 215, 250, 260, 210, 270
]
~~~

**Tại sao kiểm tra trước khi cộng?** Nếu cùng cặp `(week_start, channel)` xuất hiện hai lần do đồng bộ lại, tổng tuần có thể bị cộng đôi. Nếu một cặp bị thiếu, `.sum()` mặc định không cảnh báo dữ liệu không đầy đủ. Trong nguồn thật, kiểm tra số tuần trong phạm vi kỳ vọng, số kênh hoạt động, trạng thái chốt và khóa tham chiếu cần được tích hợp với kiểm toán nguồn.

### 9.2. So baseline với giai đoạn sau

~~~python
cutoff = pd.Timestamp("2026-10-05")
records["period"] = np.where(
    records["week_start"] < cutoff, "baseline", "post"
)
weekly["period"] = np.where(
    weekly["week_start"] < cutoff, "baseline", "post"
)

period_means = weekly.groupby("period")["total_orders"].mean()
before = float(period_means.loc["baseline"])
after = float(period_means.loc["post"])
net_delta = after - before
relative_change_pct = 100 * net_delta / before

assert np.isclose(before, 210)
assert np.isclose(after, 247.5)
assert np.isclose(net_delta, 37.5)
assert np.isclose(relative_change_pct, 17.8571428571)
assert weekly.loc[
    weekly["period"] == "baseline", "total_orders"
].sum() == 840
assert weekly.loc[
    weekly["period"] == "post", "total_orders"
].sum() == 990
~~~

Nếu `before` bằng 0, phần trăm thay đổi trên baseline **không xác định**. Hãy báo chênh lệch tuyệt đối hoặc thay đổi theo chỉ số khác được định nghĩa trước, không ép phép chia cho 0.

### 9.3. Bảng phân rã đóng góp có dấu

~~~python
by_channel = (
    records.groupby(["channel", "period"])["paid_orders"]
    .mean()
    .unstack("period")
)
by_channel["delta_orders_per_week"] = (
    by_channel["post"] - by_channel["baseline"]
)

by_channel["share_of_net_pct"] = (
    100 * by_channel["delta_orders_per_week"] / net_delta
)

assert np.isclose(
    by_channel["delta_orders_per_week"].sum(), net_delta
)
assert np.isclose(
    by_channel.loc["web", "delta_orders_per_week"], -17.5
)
assert np.isclose(
    by_channel.loc["app", "delta_orders_per_week"], 45.0
)
assert np.isclose(
    by_channel.loc["partner", "delta_orders_per_week"], 10.0
)
assert np.isclose(
    by_channel["share_of_net_pct"].sum(), 100
)

print(
    by_channel.sort_values(
        "delta_orders_per_week", ascending=False
    ).round(2)
)
~~~

Trong bài này `net_delta = 37,5` khác 0. Với dữ liệu thực, trước khi chia cho chênh lệch ròng hãy kiểm tra mẫu số có **khác 0 một cách có ý nghĩa** không; nếu gần 0, nên trình bày số tăng và giảm tuyệt đối thay vì tỷ trọng thiếu ổn định.

### 9.4. Điểm chuẩn hóa so với baseline và kiểm tra tuần 19/10

~~~python
baseline_values = weekly.loc[
    weekly["period"] == "baseline", "total_orders"
].to_numpy(dtype=float)

baseline_median = float(np.median(baseline_values))
baseline_mad = float(
    np.median(np.abs(baseline_values - baseline_median))
)
assert np.isclose(baseline_median, 212.5)
assert np.isclose(baseline_mad, 2.5)

if baseline_mad > 0:
    weekly["robust_z_vs_baseline"] = (
        0.6745
        * (weekly["total_orders"] - baseline_median)
        / baseline_mad
    )
else:
    weekly["robust_z_vs_baseline"] = np.nan

# So tuần 19/10 với hai tuần liền kề, chỉ dùng hồi cứu.
pivot = records.pivot(
    index="week_start",
    columns="channel",
    values="paid_orders"
).sort_index()

w6 = pd.Timestamp("2026-10-12")
w7 = pd.Timestamp("2026-10-19")
w8 = pd.Timestamp("2026-10-26")

neighbor_reference = (pivot.loc[w6] + pivot.loc[w8]) / 2
local_delta = pivot.loc[w7] - neighbor_reference

assert np.isclose(neighbor_reference.sum(), 265)
assert np.isclose(pivot.loc[w7].sum(), 210)
assert np.isclose(local_delta.loc["web"], -50)
assert np.isclose(local_delta.loc["app"], 0)
assert np.isclose(local_delta.loc["partner"], -5)
assert np.isclose(local_delta.sum(), -55)

print(weekly)
print(local_delta.sort_values())
~~~

### 9.5. Phân tích độ nhạy, không viết lại số KPI

~~~python
post_without_w7 = records.loc[
    (records["period"] == "post")
    & (records["week_start"] != w7)
]

mean_after_without_w7 = (
    post_without_w7.groupby("week_start")["paid_orders"]
    .sum()
    .mean()
)

assert np.isclose(mean_after_without_w7, 260)
assert np.isclose(
    mean_after_without_w7 - before, 50
)

# Luôn giữ bảng records gốc đầy đủ để báo cáo kỳ chính.
assert len(records) == 24
~~~

**Giới hạn:** mã thực hành chỉ dùng dữ liệu tổng hợp nhỏ, chưa có thông tin phiên truy cập, mùa vụ, sự kiện vận hành hoặc nhóm đối chứng. Không nên xuất kết luận nhân quả từ những bảng này. Việc không chạy kiểm định tự động cũng có chủ đích: ở bước EDA, nhiệm vụ đầu tiên là xác minh **định nghĩa số liệu, mẫu hình và giả thuyết**.

## 10. Tránh nhầm “nhóm tạo tăng đơn” với “nhóm tăng hiệu suất”

Một kênh có nhiều đơn hơn có thể do:

- **Nhiều phiên/khách đủ điều kiện hơn** (tăng quy mô cơ hội).
- **Tỷ lệ chuyển đổi cao hơn** trên cùng quy mô.
- **Thay đổi cách gán nguồn** (đơn chuyển từ web sang app trong hệ thống attribution).
- **Thay đổi định nghĩa hoặc chất lượng ghi nhận**.

Không có mẫu số như **số phiên đủ điều kiện**, dữ liệu bảng 3 **chưa cho phép kết luận app có tỷ lệ chuyển đổi tốt hơn**. Để phân tích hiệu suất, cần xác định:

\[
\text{CR}_{g}
=\frac{\text{converting sessions}_{g}}
{\text{eligible sessions}_{g}},
\]

với cùng kỳ và quy tắc nhận diện phiên. Trong tình huống một phiên có thể có nhiều đơn, **số đơn không tự bằng số phiên chuyển đổi**.

Ví dụ minh họa độc lập: kênh có **100 đơn/1.000 phiên** đạt 10%; kỳ sau có **120 đơn/2.000 phiên** đạt 6% nếu mỗi phiên tối đa một đơn. Số đơn **tăng 20%**, nhưng tỷ lệ chuyển đổi **giảm 4 điểm phần trăm**. Vì vậy, phân rã tăng **số lượng** là một câu trả lời, còn phân tích tăng **hiệu quả** đòi hỏi thêm mẫu số.

Ngoài ra, thay đổi tổng KPI có thể do **cơ cấu khách hàng, thiết bị, khu vực hoặc danh mục sản phẩm**. Nếu so tỷ lệ gộp mà không tách nhóm, có thể gặp **nghịch lý Simpson**: xu hướng tổng khác xu hướng trong từng nhóm khi trọng số thay đổi. Việc kiểm tra theo kênh chỉ là bước đầu; nên chọn thêm những phân khúc quan trọng **dựa trên giả thuyết nghiệp vụ**, tránh chia quá nhỏ khiến kết luận kém ổn định.

## 11. Khi cần phương pháp tìm điểm gãy nâng cao

Các phương pháp EDA đơn giản như so baseline/after, rolling median và vẽ biểu đồ thường đủ để **hình thành giả thuyết**. Khi dữ liệu dài và có nhiều thay đổi, có thể cân nhắc:

| Phương pháp | Khi hữu ích | Điều cần cảnh giác |
| --- | --- | --- |
| **Rolling mean / median** | Nhìn mặt bằng thay đổi trong cửa sổ thời gian. | Làm mờ mốc thay đổi, nhạy với chọn chiều dài cửa sổ và ngày thiếu. |
| **CUSUM / kiểm soát thống kê** | Theo dõi tích lũy lệch khỏi mức tham chiếu. | Cần baseline và giả định độ biến động phù hợp; điều chỉnh ngưỡng theo tỷ lệ báo động giả. |
| **Phân đoạn điểm gãy (change-point detection)** | Tìm mốc đổi mức, xu hướng hay phương sai trên chuỗi dài. | Phạt số mốc để tránh overfit; kiểm tra tính ổn định và mùa vụ. |
| **STL/phân rã chuỗi thời gian** | Tách xu hướng, mùa vụ và phần dư khi có đủ chu kỳ. | Mùa vụ phải có chu kỳ phù hợp, dữ liệu đủ dài và đủ liên tục. |
| **Dự báo và phần dư ngoài khoảng dự đoán** | Cảnh báo khi thực tế lệch hơn mức biến động kỳ vọng. | Tránh rò rỉ dữ liệu tương lai, drift và dự báo được fit theo cả thời gian cần kiểm tra. |

Những thuật toán này **đề xuất vị trí mốc hoặc mức khác thường**, không tự gán nguyên nhân kinh doanh. Nếu phát hiện mốc bằng chính dữ liệu rồi kiểm định trên cùng dữ liệu mà không điều chỉnh, độ tin cậy thống kê có thể bị phóng đại. Cần xem xét **thử nghiệm ngoài mẫu, mốc được đăng ký trước hoặc quy trình kiểm định có tính đến tìm kiếm nhiều mốc** khi mục đích là đưa ra kết luận chính thức.

### 11.1. Mùa vụ, ngày lễ và thay đổi lịch

Một điểm gãy nhìn thấy vào đầu tháng có thể là chu kỳ lương, đợt khuyến mại, mùa du lịch hoặc thay đổi độ dài kỳ ghi nhận. Cần so **cùng ngày trong tuần, cùng tuần mùa vụ hoặc kỳ tương đương** khi có đủ lịch sử, và dùng thêm các biến bối cảnh như giá, ngân sách, nguồn hàng. Chỉ so bốn tuần trước/sau như ví dụ là **khởi đầu EDA**, chưa đủ phân biệt tất cả yếu tố đó.

## 12. Từ phát hiện đến báo cáo và kế hoạch kiểm chứng

Một bản tóm tắt EDA hữu ích nên có bốn lớp thông tin:

1. **Quan sát chắc chắn:** mốc thời gian, giá trị trước/sau và nhóm đóng góp có dấu.
2. **Chất lượng và độ bao phủ:** nguồn đã chốt chưa, có thiếu/trùng kỳ, thay đổi quy tắc đo hay không.
3. **Giả thuyết cần kiểm chứng:** chiến dịch, thay đổi sản phẩm, sự cố kênh, đổi phân bổ lưu lượng.
4. **Hành động tiếp theo:** đối chiếu dữ liệu, đào sâu theo ngày/giờ, bổ sung mẫu số, tìm nhóm so sánh hoặc thiết kế thử nghiệm.

### 12.1. Mẫu kết luận bám sát bộ dữ liệu giả định

> Trong tám tuần quan sát, trung bình đơn/tuần tăng từ **210** ở bốn tuần baseline lên **247,5** ở bốn tuần sau 05/10, chênh **+37,5 đơn/tuần (+17,86%)**. Phân rã mức tăng ròng cho thấy **app +45**, **partner +10**, **web −17,5** đơn/tuần; đóng góp của app vượt 100% mức tăng ròng vì web giảm. Tuần 19/10 có tổng **210**, thấp hơn mức trung bình hai tuần liền kề **55 đơn**, chủ yếu do web (**−50**). Đây là **các quan sát mô tả** trên dữ liệu giả định; cần xác minh sự kiện vận hành, số phiên và tính bền vững của thay đổi trước khi kết luận nguyên nhân.

Để chuẩn bị một báo cáo cho quản lý, có thể bổ sung:

- **Biểu đồ đường** tổng đơn theo tuần, kèm đường theo từng kênh và đường đánh dấu mốc 05/10; ghi chú tuần 19/10.
- **Bảng phân rã chênh lệch có dấu** như mục 7, không chỉ biểu đồ top kênh tăng.
- **Bảng QA** cho từng tuần–kênh, trạng thái chốt, dữ liệu thiếu và định nghĩa chỉ số.
- **Tỷ lệ chuyển đổi, chi phí, doanh thu, lợi nhuận hoặc giá trị khách** nếu câu hỏi quyết định yêu cầu, với mẫu số và định nghĩa riêng.

### 12.2. Ưu tiên điều tra theo tác động và khả năng xác minh

| Dấu hiệu | Câu hỏi điều tra ưu tiên | Bằng chứng nên lấy |
| --- | --- | --- |
| App giữ mặt bằng 120–135 sau mốc | Có thay đổi lưu lượng, sản phẩm hay ghi nhận kênh? | Phiên đủ điều kiện, phiên bản ứng dụng, chương trình, log attribution. |
| Web giảm 50 đơn trong tuần 19/10 | Thiếu dữ liệu hay sự cố chuyển đổi thật? | Lịch job, trạng thái API, lỗi web/thanh toán, funnel theo ngày/giờ. |
| Partner tăng nhẹ 30–35 | Tăng số đơn hay đổi cơ cấu nguồn? | Đối tác đang hoạt động, nguồn cấp đơn, lịch khuyến mại. |
| Tổng tăng nhưng có nhóm giảm | Nhóm tăng có che thiệt hại ở nhóm khác không? | Chênh lệch có dấu, KPI chất lượng và chi phí theo kênh. |

**Không diễn giải đóng góp chênh lệch là đóng góp nhân quả.** Một phép cộng số học có thể xác định app chiếm bao nhiêu phần tăng của KPI, nhưng để nói “app tạo ra tăng trưởng nhờ tính năng X”, cần chứng minh hoặc kiểm định giả thuyết về X.

## 13. Những sai lầm thường gặp

1. **Nhìn một tuần cao rồi gọi là điểm gãy.** Điểm gãy thường đòi hỏi dấu hiệu thay đổi bền vững về mức, độ dốc hoặc biến thiên, với đủ quan sát trước/sau.
2. **Gọi mọi điểm ngoài ngưỡng là lỗi dữ liệu.** Sự cố kinh doanh hoặc khách hàng giá trị cao có thể là quan sát đúng; phải xác minh.
3. **Bỏ tuần có kết quả bất lợi để “làm sạch”.** Làm mất sự kiện thật và tạo thiên lệch; nếu loại để kiểm tra độ nhạy, phải trình bày cả hai.
4. **Không phân rã KPI tổng theo nhóm.** App tăng 45 và web giảm 17,5 dễ bị che bởi mức tăng ròng chỉ 37,5.
5. **Đặt tỷ trọng đóng góp vượt 100% là lỗi.** Khi một nhóm giảm, tỷ trọng so với chênh lệch ròng có thể âm hoặc lớn hơn 100%; cần giữ dấu và giải thích.
6. **Dùng phần trăm tăng khi baseline bằng 0.** Tỷ lệ không xác định; nên báo mức chênh tuyệt đối và bối cảnh nhóm mới.
7. **So số đơn rồi kết luận tỷ lệ chuyển đổi.** Số đơn còn phụ thuộc lượng phiên và cơ cấu khách.
8. **Tìm mốc sau khi xem dữ liệu nhưng báo như giả thuyết đăng ký trước.** Dễ phóng đại mức chắc chắn và gặp bài toán kiểm định nhiều lần.
9. **So tuần chưa chốt với tuần hoàn chỉnh.** Có thể tạo sụt giảm giả do dữ liệu đến muộn.
10. **Đồng nhất tương quan thời điểm với nguyên nhân.** Một chiến dịch bắt đầu cùng lúc KPI tăng chưa chứng minh chiến dịch tạo ra phần tăng.

## 14. Bài tập vận dụng

Sử dụng **đúng tám tuần và ba kênh ở mục 3**. Tự giải trước khi xem phần đối chiếu; không cần tải dữ liệu ngoài.

1. Hãy tính trung bình tổng đơn của **bốn tuần baseline** và **bốn tuần sau 05/10**. Nêu chênh lệch tuyệt đối, tỷ lệ tương đối và tổng số đơn của hai giai đoạn.
2. Tính trung bình trước/sau và chênh lệch có dấu cho **web, app, partner**. Xác nhận tổng các chênh lệch kênh bằng chênh lệch tổng.
3. Tính tỷ trọng đóng góp của từng kênh **so với +37,5 đơn/tuần ròng**. Vì sao app có thể vượt 100%?
4. Nếu chỉ quan sát tổng tuần 19/10 là **210**, ta có thể kết luận các kênh đã trở lại trạng thái baseline không? Hãy so riêng số đơn web và app với các tuần gần đó.
5. Tính mức tham khảo cho tuần 19/10 bằng trung bình tuần **12/10 và 26/10**, sau đó phân rã chênh lệch **theo từng kênh**.
6. Tính trung vị và MAD trên bốn tổng baseline. Đưa ra một lý do không nên xem điểm robust cao ở tuần 05/10 là bằng chứng lỗi dữ liệu.
7. Nếu **không xét tuần 19/10** chỉ để kiểm tra độ nhạy, tổng trung bình sau mốc và chênh lệch so với baseline là bao nhiêu? Vì sao không nên thay thế luôn KPI chính thức?
8. Nếu có một tuần `web` bị thiếu toàn bộ do API lỗi, phép `groupby().sum()` có thể gây hiểu nhầm thế nào? Cần kiểm tra gì trước khi tính điểm gãy?
9. Vì sao chuỗi đơn app tăng chưa chứng minh **conversion rate** tăng? Hãy nêu mẫu số cần bổ sung và một trường hợp số đơn tăng nhưng tỷ lệ giảm.
10. Viết một đoạn báo cáo ngắn gồm **quan sát số học**, **giới hạn suy luận**, **giả thuyết** và **hành động kiểm chứng**.

### Tự đối chiếu

1. Baseline tổng **840**, trung bình **210**; giai đoạn sau tổng **990**, trung bình **247,5**. Chênh **+37,5 đơn/tuần**, tương đương **+17,86%** so với baseline.
2. **Web:** 105 → 87,5 (**−17,5**); **app:** 82,5 → 127,5 (**+45**); **partner:** 22,5 → 32,5 (**+10**). Tổng \(-17,5+45+10=+37,5\).
3. Web **−46,67%**; app **120%**; partner **26,67%**; cộng lại 100%. App vượt 100% vì phần tăng của nó bị phần giảm của web bù trừ.
4. **Không.** Tuần 19/10 web chỉ **50** trong khi 12/10 và 26/10 đều 100; app **130** vẫn cao hơn mức 80–85 ở baseline. Tổng bằng 210 có thể che thay đổi cơ cấu.
5. Tổng tham khảo **265** so với thực tế **210**: chênh **−55**. Web **−50**, app **0**, partner **−5**, tức web giải thích **50/55 ≈ 90,91% độ hụt mô tả**.
6. Trung vị baseline **212,5**; MAD **2,5**. MAD chỉ tính trên bốn điểm nên kém ổn định, và giá trị cao nhiều tuần có thể phản ánh một mức kinh doanh mới hợp lệ chứ không phải lỗi dữ liệu.
7. Trung bình sau khi bỏ riêng tuần 19/10 để kiểm tra nhạy cảm là **260**, cao hơn baseline **50 đơn/tuần (+23,81%)**. Không thay KPI gốc vì tuần 19/10 có thể là một sự cố thật và việc chọn bỏ một tuần làm thay đổi quần thể.
8. Nếu không phát hiện tổ hợp tuần–kênh bị mất, tổng tự động thấp giả và `sum()` có thể không báo. Cần kiểm tra lịch đủ tuần, khóa duy nhất, tất cả kênh, trạng thái chốt và đối soát nguồn.
9. Cần có **phiên đủ điều kiện** và cách định nghĩa phiên chuyển đổi. Ví dụ 100/1.000 = 10%, sau đó 120/2.000 = 6%: số đơn tăng, nhưng tỷ lệ giảm.
10. Ví dụ: “Trong dữ liệu giả định, tổng đơn trung bình tăng **37,5/tuần (+17,86%)** sau mốc 05/10, chủ yếu nhờ **app +45**, trong khi **web −17,5**. Tuần 19/10 sụt **55 đơn** so với mức hai tuần kề và web chiếm phần lớn độ hụt. Đây là quan sát EDA, chưa chứng minh chiến dịch hay sản phẩm là nguyên nhân. Cần đối chiếu log web, số phiên, chất lượng dữ liệu và thêm các tuần so sánh trước khi quyết định thay đổi ngân sách.”

## Ghi nhớ

**Nhận diện điểm gãy, bất thường và nhóm đóng góp lớn là ba nhiệm vụ liên quan nhưng không thay thế nhau.** Điểm gãy mô tả **thay đổi mặt bằng/xu hướng có tính kéo dài**; bất thường nhấn mạnh **điểm lệch so với bối cảnh phù hợp**; phân rã đóng góp cho biết **nhóm nào tăng, nhóm nào giảm và mức bù trừ trong KPI tổng**. Luôn kiểm tra **grain, tính đầy đủ, mùa vụ, mẫu số và định nghĩa KPI**, giữ nguyên sự kiện thật khi phân tích độ nhạy, và báo cáo rõ đâu là **quan sát**, đâu là **giả thuyết** và đâu là **bằng chứng còn thiếu**. Đây là nền tảng để chuyển EDA thành kế hoạch kiểm định và khuyến nghị kinh doanh có căn cứ.
