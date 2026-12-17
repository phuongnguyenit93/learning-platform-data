# Đánh giá cỡ mẫu, biến động, ý nghĩa thống kê và ý nghĩa thực tiễn trong giới hạn suy luận

Một thử nghiệm SEO có thể cho thấy số lượt nhấp tăng, tỷ lệ chuyển đổi cải thiện hoặc doanh thu từ organic search cao hơn. Tuy nhiên, thay đổi quan sát được chưa chắc do thử nghiệm tạo ra. Kết quả có thể đến từ biến động ngẫu nhiên, mùa vụ, thay đổi nhu cầu tìm kiếm, cập nhật thuật toán, thay đổi cơ cấu truy vấn hoặc một thay đổi khác diễn ra cùng thời điểm. Nếu không đánh giá cỡ mẫu, mức biến động và giới hạn suy luận, đội ngũ có thể triển khai một thay đổi không có tác dụng, loại bỏ một cải tiến hữu ích hoặc tuyên bố quan hệ nhân quả khi dữ liệu chưa đủ cơ sở.

Đánh giá thử nghiệm cần trả lời bốn câu hỏi khác nhau. Cỡ mẫu có đủ để phát hiện mức tác động đáng quan tâm không? Dữ liệu biến động đến mức nào và ước lượng còn bất định ra sao? Kết quả có đủ bằng chứng thống kê theo thiết kế đã chọn không? Nếu có tác động, quy mô tác động có đủ quan trọng về kinh doanh, SEO và chi phí triển khai không?

Bài học này hướng dẫn cách xác định giả thuyết, đơn vị thử nghiệm, chỉ số chính, mức tác động tối thiểu đáng quan tâm, cỡ mẫu, power, khoảng tin cậy, p-value và ý nghĩa thực tiễn. Nội dung cũng trình bày các giới hạn riêng của thử nghiệm SEO như dữ liệu theo trang và truy vấn có tương quan, độ trễ crawl/index, mùa vụ, cập nhật thuật toán, thay đổi toàn site và việc không thể ngẫu nhiên hóa mọi tình huống. Mục tiêu là đưa ra kết luận có mức độ chắc chắn phù hợp với bằng chứng, không diễn giải quá mức dữ liệu.

## 1. Vì sao phải đánh giá thử nghiệm trước khi ra quyết định?

Thử nghiệm thường so sánh kết quả giữa một nhóm nhận thay đổi và một nhóm đối chứng. Nếu nhóm thử nghiệm tốt hơn, điều đó có thể là tín hiệu tích cực. Nhưng trước khi kết luận, cần xem thiết kế có tạo ra một phép so sánh công bằng hay không.

Ví dụ, đội SEO thay title cho 40 trang danh mục có traffic cao trong tháng có nhu cầu tăng, rồi so sánh với tháng trước. Click tăng 18%. Con số này chưa chứng minh title mới là nguyên nhân vì:
- Nhu cầu tìm kiếm có thể tăng theo mùa.
- Google có thể đã cập nhật hệ thống xếp hạng.
- Một chiến dịch thương hiệu có thể làm tăng truy vấn.
- Đội ngũ có thể đã thay đổi internal links cùng lúc.
- Nhóm trang được chọn vốn có xu hướng tăng nhanh hơn.
- Cơ cấu truy vấn và thiết bị có thể đã thay đổi.

Đánh giá thử nghiệm giúp phân biệt thay đổi quan sát được với tác động có thể quy cho can thiệp trong phạm vi thiết kế.

### 1.1. Bốn câu hỏi cần tách riêng

| Câu hỏi | Nội dung cần đánh giá |
|---|---|
| Cỡ mẫu | Có đủ đơn vị quan sát độc lập để phát hiện tác động đã xác định không? |
| Biến động | Dữ liệu dao động bao nhiêu và ước lượng có bất định đến mức nào? |
| Ý nghĩa thống kê | Kết quả có khó xảy ra nếu giả thuyết không có tác động là đúng, theo mô hình đã chọn không? |
| Ý nghĩa thực tiễn | Tác động có đủ lớn để đáng triển khai, xét lợi ích, chi phí và rủi ro không? |

Một thử nghiệm có thể đạt ý nghĩa thống kê nhưng không có giá trị kinh doanh. Một thử nghiệm có thể cho thấy tác động đáng kể về kinh doanh nhưng cỡ mẫu quá nhỏ để kết luận chắc chắn. Không nên gộp bốn câu hỏi thành một nhãn thắng/thua đơn giản.

### 1.2. Kết quả thử nghiệm không phải lúc nào cũng là bằng chứng nhân quả

Một phép so sánh trước/sau cho thấy hai thời điểm khác nhau. Nó không tự chứng minh rằng thay đổi SEO gây ra chênh lệch. Suy luận nhân quả cần thiết kế phù hợp, nhóm so sánh đáng tin cậy và các giả định được nêu rõ.

## 2. Xác định câu hỏi và giả thuyết trước khi thử nghiệm

Một thử nghiệm bắt đầu từ câu hỏi có thể kiểm tra, không bắt đầu từ mong muốn chứng minh một thay đổi là đúng.

Ví dụ câu hỏi:
- Việc viết lại title theo mẫu thống nhất có cải thiện CTR của nhóm trang danh mục không?
- Thêm nội dung giải thích tiêu chí lựa chọn có làm tăng organic clicks đủ điều kiện không?
- Cải thiện liên kết nội bộ đến trang dịch vụ có tăng số lead organic hợp lệ không?
- Thay đổi cấu trúc FAQ có cải thiện khả năng người dùng tìm thấy câu trả lời mà không làm giảm chuyển đổi không?

### 2.1. Giả thuyết không và giả thuyết đối

Giả thuyết không (null hypothesis, H0) mô tả trạng thái không có khác biệt hoặc không có tác động theo đại lượng đang kiểm tra.

Giả thuyết đối (alternative hypothesis, H1) mô tả tác động hoặc khác biệt mà thử nghiệm tìm cách phát hiện.

Ví dụ:
- H0: CTR trung bình của nhóm treatment bằng CTR của nhóm control.
- H1: CTR trung bình của hai nhóm khác nhau.

Nếu ngay từ đầu chỉ quan tâm tăng CTR, có thể định nghĩa kiểm định một phía, nhưng cần có lý do và ghi rõ trước khi xem dữ liệu. Không được đổi từ kiểm định hai phía sang một phía sau khi nhìn thấy hướng kết quả.

### 2.2. Xác định đại lượng cần ước lượng

Đại lượng mục tiêu (estimand) là tác động mà thử nghiệm muốn ước lượng, ví dụ:
- Chênh lệch CTR trung bình giữa treatment và control.
- Chênh lệch số click organic trên mỗi trang trong một khoảng thời gian.
- Tỷ lệ lead đủ điều kiện trên mỗi organic session.
- Chênh lệch doanh thu đóng góp trên mỗi trang đủ điều kiện.
- Tác động trung bình của một thay đổi template trên nhóm trang được thử nghiệm.

Phải xác định rõ đại lượng, đơn vị và khoảng thời gian. “SEO tốt hơn” quá mơ hồ để kiểm định.

### 2.3. Viết giả thuyết có thể bác bỏ

Ví dụ:

“Với các trang danh mục sản phẩm đang được index và có impressions ổn định, mẫu title mới sẽ làm CTR tăng ít nhất 0,5 điểm phần trăm trong 8 tuần sau khi Google xử lý thay đổi, mà không làm giảm qualified leads trên mỗi trang.”

Câu này xác định:
- Đối tượng.
- Can thiệp.
- Chỉ số.
- Mức tác động.
- Thời gian.
- Điều kiện bảo vệ.

Đây là giả thuyết có thể kiểm tra và cũng chỉ rõ điều gì sẽ khiến nhóm không triển khai.

## 3. Chọn chỉ số chính, chỉ số phụ và guardrail

Một thử nghiệm nên có một chỉ số chính được xác định trước. Nếu theo dõi hàng chục chỉ số rồi chỉ chọn chỉ số tăng đẹp nhất, nguy cơ kết luận sai sẽ tăng.

### 3.1. Primary metric

Primary metric là chỉ số chính dùng để đánh giá giả thuyết. Ví dụ:
- CTR organic.
- Click organic trên mỗi trang đủ điều kiện.
- Qualified lead rate từ organic.
- Doanh thu đóng góp trên mỗi organic session.
- Tỷ lệ trang được index trong nhóm mục tiêu, nếu đây là câu hỏi thử nghiệm.

Chỉ số chính phải khớp mục tiêu. Nếu mục tiêu là lead chất lượng, không nên dùng pageview làm chỉ số chính.

### 3.2. Secondary metrics

Secondary metrics giúp giải thích tác động:
- Impressions.
- Average position.
- Organic sessions.
- Form starts.
- Form completions.
- Qualified leads.
- Revenue.
- Clicks theo thiết bị hoặc nhóm truy vấn.

Không thay primary metric bằng secondary metric chỉ vì kết quả phụ trông thuận lợi hơn.

### 3.3. Guardrail metrics

Guardrail là chỉ số bảo vệ để bảo đảm cải tiến ở một chiều không gây hại ở chiều khác.

Ví dụ:
- Qualified leads không giảm.
- Organic clicks tổng không giảm quá ngưỡng chấp nhận.
- Tỷ lệ trang lỗi hoặc noindex không tăng.
- Tốc độ trang không suy giảm đáng kể.
- Tỷ lệ hoàn tiền hoặc hủy đơn không tăng.
- Không phát sinh vấn đề về nội dung, accessibility hoặc chính sách.

Một title có thể tăng CTR nhưng thu hút truy vấn sai ý định và làm qualified lead giảm. Guardrail giúp phát hiện trade-off này.

### 3.4. Không chọn quá nhiều primary metrics

Nếu có nhiều primary metrics, cần định nghĩa cách kiểm soát xác suất dương tính giả do nhiều phép kiểm định. Với thử nghiệm nhỏ, nên chọn một primary metric và một số ít guardrail quan trọng.

## 4. Xác định đơn vị thử nghiệm và đơn vị phân tích

Cỡ mẫu chỉ có ý nghĩa khi biết một quan sát là gì. Trong SEO, nhầm impressions với các đơn vị độc lập có thể khiến cỡ mẫu bị đánh giá quá cao.

### 4.1. Unit of randomization

Đơn vị ngẫu nhiên hóa là đối tượng được phân vào treatment hoặc control:
- URL.
- Nhóm trang.
- Template.
- Danh mục.
- Khu vực.
- Người dùng hoặc session trong một thử nghiệm trải nghiệm trên website.

Với thay đổi SEO ảnh hưởng đến cách Google crawl và index, thường cần phân nhóm ở cấp trang hoặc nhóm trang. Không phải mọi loại thử nghiệm đều phù hợp với randomization ở cấp người dùng.

### 4.2. Unit of analysis

Đơn vị phân tích là đối tượng được dùng trong mô hình thống kê. Nó có thể trùng với unit of randomization, nhưng không phải lúc nào cũng vậy.

Ví dụ:
- Ngẫu nhiên hóa theo URL, phân tích click mỗi URL trong từng tuần.
- Ngẫu nhiên hóa theo cụm danh mục, phân tích kết quả ở cấp cụm.
- Ngẫu nhiên hóa theo người dùng, phân tích chuyển đổi theo người dùng.

Nếu treatment được phân theo trang, 10.000 impressions của cùng một trang không tương đương 10.000 trang độc lập.

### 4.3. Tránh pseudoreplication

Pseudoreplication xảy ra khi các quan sát có tương quan bị xem như độc lập. Ví dụ:
- Nhiều impressions đến từ cùng URL.
- Nhiều ngày đo trên cùng một trang.
- Nhiều truy vấn cùng chịu ảnh hưởng từ một template.
- Nhiều trang cùng thuộc một danh mục và chịu chung thay đổi.

Nếu bỏ qua tương quan, standard error có thể nhỏ giả tạo, khoảng tin cậy hẹp giả tạo và p-value thấp hơn thực tế.

### 4.4. Ghi rõ đơn vị trong kế hoạch

Trước thử nghiệm, ghi:
- Đơn vị phân nhóm.
- Đơn vị phân tích.
- Số lượng đơn vị dự kiến.
- Số lần đo lặp trên mỗi đơn vị.
- Cách xử lý tương quan trong cùng cụm hoặc theo thời gian.

## 5. Chọn thiết kế thử nghiệm phù hợp với SEO

Không phải thay đổi SEO nào cũng có thể thử nghiệm theo cùng một cách.

### 5.1. Randomized controlled experiment

Phân ngẫu nhiên các đơn vị tương đồng vào treatment và control. Nếu được triển khai đúng, thiết kế này giúp giảm sai lệch do các yếu tố nền khác nhau.

Ví dụ:
- Chọn 200 trang danh mục đủ điều kiện.
- Phân ngẫu nhiên 100 trang vào treatment và 100 trang vào control.
- Chỉ treatment nhận title mới.
- Theo dõi cùng khoảng thời gian.
- So sánh kết quả theo đơn vị trang và điều chỉnh tương quan nếu cần.

Ngẫu nhiên hóa không loại bỏ mọi vấn đề, nhưng giúp cân bằng các yếu tố đã biết và chưa biết theo kỳ vọng khi số đơn vị đủ lớn.

### 5.2. Matched control

Khi không thể phân ngẫu nhiên hoàn toàn, có thể ghép các trang tương tự theo:
- Traffic nền.
- Impressions.
- Chủ đề.
- Search intent.
- Loại template.
- Tuổi trang.
- Thiết bị.
- Mức độ index.
- Xu hướng trước thử nghiệm.

Sau đó so sánh treatment và control. Ghép cặp làm giảm một số khác biệt quan sát được, nhưng không bảo đảm cân bằng yếu tố không đo được.

### 5.3. Before-after

So sánh cùng nhóm trang trước và sau thay đổi. Thiết kế này dễ thực hiện nhưng dễ bị ảnh hưởng bởi:
- Mùa vụ.
- Cập nhật thuật toán.
- Xu hướng ngành.
- Thay đổi kỹ thuật khác.
- Thay đổi cơ cấu truy vấn.
- Thời điểm crawl và index.

Kết quả trước/sau nên được gọi là thay đổi quan sát được, trừ khi có thiết kế bổ sung đủ cơ sở để suy luận nhân quả.

### 5.4. Difference-in-differences

Difference-in-differences (DiD) so sánh mức thay đổi của nhóm treatment với mức thay đổi của nhóm control.

\[
\text{DiD} =
(Y_{T,\ after}-Y_{T,\ before})
-
(Y_{C,\ after}-Y_{C,\ before})
\]

Trong đó:
- T là nhóm treatment.
- C là nhóm control.
- before và after là hai giai đoạn.

DiD dựa trên giả định quan trọng rằng nếu không có can thiệp, xu hướng của hai nhóm sẽ song song. Cần kiểm tra xu hướng trước thử nghiệm và xem có sự kiện nào tác động khác nhau lên hai nhóm hay không.

### 5.5. Interrupted time series

Dùng chuỗi thời gian trước và sau một thay đổi để đánh giá mức hoặc xu hướng thay đổi. Cần đủ điểm dữ liệu trước và sau, kiểm soát mùa vụ, autocorrelation và các sự kiện đồng thời.

Nếu có cập nhật thuật toán cùng ngày, khó tách riêng tác động của thay đổi SEO nếu không có nhóm so sánh phù hợp.

### 5.6. Không có thiết kế hoàn hảo cho mọi tình huống

Nếu website nhỏ, chỉ có vài trang đủ điều kiện hoặc không thể giữ nhóm control, có thể dùng nghiên cứu quan sát, case study hoặc theo dõi trước/sau. Nhưng cần ghi rõ mức độ bằng chứng thấp hơn và không tuyên bố nhân quả quá mức.

## 6. Hiểu cỡ mẫu

Cỡ mẫu là số đơn vị quan sát cần thiết để thử nghiệm có khả năng phát hiện một tác động đã xác định, với mức sai lầm và power được lựa chọn.

Cỡ mẫu không chỉ là số dòng trong báo cáo. Nó phụ thuộc:
- Baseline rate hoặc mức trung bình nền.
- Mức tác động nhỏ nhất đáng quan tâm.
- Độ biến động của chỉ số.
- Mức ý nghĩa thống kê.
- Statistical power.
- Tỷ lệ phân bổ treatment/control.
- Tương quan giữa các quan sát.
- Tỷ lệ dữ liệu thiếu hoặc đơn vị bị loại.
- Thiết kế cụm và số lần đo lặp.

### 6.1. Cỡ mẫu không thể chọn sau khi xem kết quả

Không nên chạy thử nghiệm đến khi số liệu trông đủ đẹp rồi dừng. Cần tính hoặc xác định cỡ mẫu và thời gian trước khi bắt đầu.

### 6.2. Cỡ mẫu lớn không sửa được thiết kế sai

Một triệu impressions không cứu được thử nghiệm nếu:
- Treatment và control khác nhau ngay từ đầu.
- Treatment chỉ được áp dụng cho trang tốt nhất.
- Cùng lúc thay đổi title, nội dung, internal links và template.
- Đơn vị phân tích không độc lập nhưng bị coi là độc lập.
- Tracking bị lỗi.
- Có sự kiện bên ngoài tác động không đồng đều.

Thiết kế tốt và đo lường đúng quan trọng ngang với cỡ mẫu.

### 6.3. Cỡ mẫu là số đơn vị có thông tin độc lập

Với thử nghiệm phân nhóm theo URL, số URL hoặc số cụm URL có thể là thành phần quan trọng của cỡ mẫu. Số impressions lặp lại trên các URL đó làm dữ liệu chi tiết hơn nhưng không tạo ra cùng lượng thông tin như thêm các đơn vị độc lập.

## 7. Mức tác động tối thiểu đáng quan tâm (MDE)

Minimum Detectable Effect (MDE) là mức tác động nhỏ nhất mà thiết kế được lập để có xác suất phát hiện đã định trước, nếu tác động thực sự đạt mức đó.

Trong quyết định kinh doanh, nên chọn MDE gần với mức tác động tối thiểu đáng triển khai, không chỉ là mức dễ phát hiện.

### 7.1. MDE theo điểm phần trăm và phần trăm tương đối

Giả sử CTR nền là 5%.

- Tăng lên 5,5% là tăng 0,5 điểm phần trăm.
- So với baseline 5%, đó là tăng tương đối 10%.

Hai cách mô tả khác nhau:
- Absolute lift: 0,5 percentage points.
- Relative lift: 10%.

Luôn ghi rõ đang dùng cách nào. Tránh viết “CTR tăng 10%” nếu thực chất chỉ tăng 0,5 điểm phần trăm.

### 7.2. Chọn MDE theo giá trị thực tiễn

MDE có thể dựa trên:
- Số lead đủ điều kiện tăng thêm.
- Doanh thu đóng góp.
- Chi phí triển khai.
- Rủi ro kỹ thuật.
- Nguồn lực nội dung và phát triển.
- Mức giảm chấp nhận được ở guardrail.

Ví dụ, thay đổi title trên hàng nghìn trang có thể cần mức cải thiện lớn hơn một chỉnh sửa thủ công cho 5 trang trọng điểm vì chi phí và rủi ro khác nhau.

### 7.3. MDE không phải tác động quan sát được

MDE phải được xác định trước. Không lấy mức chênh lệch sau khi xem dữ liệu rồi gọi đó là MDE của thử nghiệm.

## 8. Các yếu tố quyết định cỡ mẫu và power

Power là xác suất phát hiện tác động theo giả định khi tác động thực sự đạt mức đã định. Statistical power thường được đặt ở 80% hoặc 90%, tùy rủi ro và chi phí của quyết định.

| Yếu tố | Ảnh hưởng đến cỡ mẫu |
|---|---|
| MDE nhỏ hơn | Cần nhiều dữ liệu hơn |
| Variance lớn hơn | Cần nhiều dữ liệu hơn |
| Baseline rate gần 50% với phép đo tỷ lệ | Variance nhị thức lớn hơn |
| Alpha thấp hơn | Thường cần nhiều dữ liệu hơn |
| Power cao hơn | Cần nhiều dữ liệu hơn |
| Phân bổ lệch giữa hai nhóm | Thường kém hiệu quả hơn phân bổ cân bằng |
| Cluster correlation cao | Cần điều chỉnh tăng cỡ mẫu |
| Dữ liệu thiếu hoặc loại nhiều | Cần tuyển thêm đơn vị |
| Nhiều phép kiểm định | Cần kiểm soát sai lầm nhiều lần, thường tăng yêu cầu dữ liệu |

### 8.1. Alpha và beta

- Alpha (\(\alpha\)): xác suất sai lầm loại I được kiểm soát theo thiết kế, tức bác bỏ H0 khi H0 đúng.
- Beta (\(\beta\)): xác suất sai lầm loại II theo một tác động cụ thể, tức không phát hiện tác động đó khi nó thực sự tồn tại.
- Power: \(1-\beta\).

Với alpha 5% và power 80%, beta là 20% tại mức tác động và giả định dùng trong tính toán.

### 8.2. Power không phải xác suất kết quả đúng

Power 80% không có nghĩa là kết quả có 80% khả năng đúng. Nó là xác suất phát hiện hiệu ứng ở mức giả định nếu hiệu ứng đó tồn tại và các giả định của mô hình phù hợp.

### 8.3. Không dùng power hậu nghiệm để thay thế khoảng tin cậy

Sau khi thử nghiệm kết thúc, báo cáo effect estimate và confidence interval thường hữu ích hơn việc tính observed power từ effect đã quan sát. Nếu kết quả không có ý nghĩa thống kê, hãy xem khoảng tin cậy còn tương thích với những tác động nào.

## 9. Tính cỡ mẫu khi so sánh hai tỷ lệ

Với tỷ lệ chuyển đổi, CTR hoặc một kết quả nhị phân, có thể dùng công thức xấp xỉ cho hai tỷ lệ độc lập với phân bổ hai nhóm bằng nhau.

\[
n \approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_1(1-p_1)+p_2(1-p_2)}
\right]^2
}{
(p_2-p_1)^2
}
\]

Trong đó:
- \(n\): số quan sát cần có ở mỗi nhóm.
- \(p_1\): tỷ lệ nền kỳ vọng của control.
- \(p_2\): tỷ lệ mục tiêu cần phát hiện.
- \(\bar p=(p_1+p_2)/2\).
- \(z_{1-\alpha/2}\): phân vị chuẩn cho alpha hai phía.
- \(z_{1-\beta}\): phân vị chuẩn tương ứng với power.

Công thức là xấp xỉ cho hai tỷ lệ độc lập, không tự điều chỉnh clustering, repeated measures hoặc nhiều phép kiểm định.

### 9.1. Ví dụ tính toán

Giả sử:
- Tỷ lệ lead hợp lệ trên phiên organic của control là 10%.
- Mức cải thiện nhỏ nhất cần phát hiện là 2 điểm phần trăm, từ 10% lên 12%.
- Alpha hai phía là 5%.
- Power là 80%.
- Phân bổ hai nhóm bằng nhau.

Ta có:
- \(p_1=0,10\).
- \(p_2=0,12\).
- \(\bar p=0,11\).
- \(z_{0,975}\approx1,96\).
- \(z_{0,80}\approx0,84\).

Thay vào công thức cho kết quả xấp xỉ **3.837 quan sát độc lập mỗi nhóm**. Tổng cộng cần khoảng 7.674 quan sát độc lập.

Đây là con số minh họa cho giả định hai tỷ lệ độc lập. Nếu đơn vị được phân nhóm theo URL hoặc cụm trang, cần điều chỉnh theo tương quan trong cụm; không thể lấy 7.674 impressions rồi mặc định đã đủ.

### 9.2. Khi tỷ lệ nền chưa rõ

Có thể:
- Dùng dữ liệu lịch sử tương đương.
- Chạy pilot để ước lượng baseline và variance.
- Dùng giả định thận trọng.
- Tính nhiều kịch bản cho baseline khác nhau.

Không dùng một baseline từ trang khác loại, thị trường khác hoặc giai đoạn mùa vụ khác mà không giải thích.

### 9.3. Tỷ lệ hiếm

Khi conversion rate rất thấp hoặc số sự kiện ít, xấp xỉ chuẩn có thể không phù hợp. Cần cân nhắc phương pháp exact, mô phỏng hoặc mô hình phù hợp với dữ liệu hiếm.

## 10. Tính cỡ mẫu khi so sánh trung bình

Với chỉ số liên tục như clicks mỗi trang, revenue mỗi landing page hoặc thời gian xử lý lead, có thể dùng công thức xấp xỉ cho hai trung bình độc lập, phân bổ bằng nhau:

\[
n \approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2\sigma^2}{\delta^2}
\]

Trong đó:
- \(\sigma\): độ lệch chuẩn dự kiến của chỉ số.
- \(\delta\): chênh lệch trung bình nhỏ nhất cần phát hiện.
- Các z-value phụ thuộc alpha và power.
- \(n\): số đơn vị mỗi nhóm.

### 10.1. Ví dụ

Giả sử clicks organic mỗi trang trong cửa sổ đo có độ lệch chuẩn 30 click. Đội SEO muốn phát hiện mức tăng trung bình 15 click mỗi trang, với alpha 5% hai phía và power 80%.

\[
n \approx
\frac{2(1,96+0,84)^2 \times 30^2}{15^2}
\]

\[
n \approx
\frac{2 \times 7,84 \times 900}{225}
\approx 62,72
\]

Cần khoảng **63 trang mỗi nhóm** theo giả định đơn giản về hai nhóm độc lập. Trong thực tế cần tăng cỡ mẫu nếu có tương quan theo danh mục, biến động theo thời gian hoặc tỷ lệ trang không đủ dữ liệu.

### 10.2. Phân phối lệch

Clicks và revenue thường có phân phối lệch: một số trang rất lớn, nhiều trang nhỏ. Trung bình có thể bị chi phối bởi vài URL. Có thể cân nhắc:
- Log transformation khi phù hợp.
- Robust statistics.
- Bootstrap theo đúng đơn vị phân nhóm.
- Mô hình count hoặc gamma phù hợp.
- Phân tích median hoặc quantile như chỉ số phụ.

Không biến đổi dữ liệu chỉ để có p-value đẹp. Phương pháp cần được chọn dựa trên câu hỏi và đặc tính dữ liệu.

## 11. Điều chỉnh cỡ mẫu khi có clustering

Trong SEO, nhiều quan sát thường nằm trong cùng một cụm:
- URL cùng template.
- Trang cùng danh mục.
- Trang cùng quốc gia hoặc locale.
- Nhiều ngày đo trên cùng một URL.
- Nhiều truy vấn gắn với cùng trang.

Các quan sát trong cùng cụm có thể tương quan. Khi đó cần điều chỉnh cỡ mẫu hoặc phương pháp phân tích.

### 11.1. Design effect

Với cụm có kích thước trung bình \(m\) và intraclass correlation \(\rho\), design effect xấp xỉ:

\[
DE = 1+(m-1)\rho
\]

Cỡ mẫu hiệu dụng gần đúng:

\[
n_{\text{effective}} \approx \frac{n_{\text{observed}}}{DE}
\]

Ví dụ:
- Mỗi cụm có trung bình 10 quan sát.
- ICC giả định là 0,10.
- \(DE=1+(10-1)\times0,10=1,9\).

Nếu có 1.900 quan sát trong thiết kế cụm, lượng thông tin tương đương độc lập chỉ khoảng 1.000 quan sát theo xấp xỉ này.

### 11.2. Số cụm cũng quan trọng

Có nhiều impressions nhưng chỉ 5 trang trong treatment và 5 trang trong control vẫn là một thử nghiệm có rất ít đơn vị được phân nhóm. Cần đủ số cụm và xem xét số cụm, không chỉ tổng số lần đo.

### 11.3. Phân tích theo cụm

Có thể dùng:
- Cluster-robust standard errors.
- Mixed-effects models.
- Aggregation ở cấp đơn vị randomization.
- Bootstrap theo cụm.
- Randomization inference ở cấp cụm.

Chọn phương pháp dựa trên thiết kế thực tế và năng lực phân tích. Không dùng standard error thông thường nếu giả định độc lập bị vi phạm nghiêm trọng.

### 11.4. Repeated measures

Đo cùng trang mỗi ngày tạo dữ liệu lặp, không phải mỗi ngày là một trang độc lập. Cần mô hình hóa thời gian hoặc tổng hợp theo cửa sổ phù hợp để tránh tăng giả cỡ mẫu.

## 12. Hiểu biến động của dữ liệu

Biến động (variability) là mức độ các quan sát khác nhau. Trong SEO, biến động có thể đến từ bản chất dữ liệu và các sự kiện bên ngoài.

### 12.1. Biến động tự nhiên

- Ngày trong tuần.
- Giờ trong ngày.
- Mùa vụ.
- Ngày lễ.
- Thời tiết hoặc sự kiện địa phương.
- Thay đổi nhu cầu.
- Truy vấn thương hiệu và non-brand.
- Cơ cấu thiết bị.
- Khác biệt giữa các trang.

### 12.2. Biến động do hệ thống tìm kiếm

- Crawl và index không đồng thời.
- Thay đổi thứ hạng.
- Search features xuất hiện hoặc biến mất.
- Cập nhật thuật toán.
- Thay đổi đối thủ.
- SERP thay đổi theo quốc gia hoặc thiết bị.
- Cách Google tổng hợp và hiển thị dữ liệu.

### 12.3. Biến động do website

- Deploy.
- Lỗi server.
- Thay đổi internal links.
- Thay đổi canonical hoặc robots.
- Nội dung mới.
- Redirect.
- Tốc độ trang.
- Thay đổi tracking hoặc consent.

### 12.4. Biến động do đo lường

- Event bị gửi trùng hoặc thiếu.
- Tag bị thay đổi.
- Consent mode ảnh hưởng dữ liệu quan sát.
- Timezone khác nhau.
- Attribution window khác nhau.
- Bộ lọc hoặc định nghĩa thay đổi.
- Dữ liệu bị sampling hoặc thresholding theo công cụ.

Trước khi phân tích tác động, cần kiểm tra thay đổi trong hệ thống đo lường.

## 13. Phân biệt độ lệch chuẩn, sai số chuẩn và khoảng tin cậy

Ba khái niệm này trả lời các câu hỏi khác nhau.

### 13.1. Standard deviation

Độ lệch chuẩn (SD) mô tả mức độ phân tán của các quan sát quanh trung bình. SD lớn nghĩa là dữ liệu giữa các đơn vị biến động nhiều.

### 13.2. Standard error

Sai số chuẩn (SE) mô tả mức độ biến động của ước lượng qua các mẫu lặp lại theo mô hình. Với trung bình mẫu và các quan sát độc lập:

\[
SE(\bar x)=\frac{s}{\sqrt n}
\]

Trong đó:
- \(s\) là độ lệch chuẩn mẫu.
- \(n\) là số quan sát độc lập.

SE không phải SD của dữ liệu thô. Nếu quan sát có tương quan, công thức đơn giản này có thể đánh giá SE quá thấp.

### 13.3. Confidence interval

Khoảng tin cậy (CI) mô tả vùng giá trị tương thích với dữ liệu theo một phương pháp và mức tin cậy đã chọn.

Với ước lượng gần chuẩn:

\[
CI \approx \hat\theta \pm z_{1-\alpha/2}\times SE(\hat\theta)
\]

Khoảng tin cậy 95% theo cách diễn giải tần suất có nghĩa là nếu lặp lại quy trình lấy mẫu và xây dựng khoảng rất nhiều lần trong cùng điều kiện, khoảng 95% các khoảng tạo ra sẽ bao phủ tham số thật. Nó không có nghĩa là có 95% xác suất tham số cố định nằm trong khoảng đã quan sát.

### 13.4. Đọc độ rộng của khoảng tin cậy

- CI hẹp: ước lượng chính xác hơn theo mô hình.
- CI rộng: còn nhiều bất định.
- CI nằm hoàn toàn trên 0: phù hợp với tác động tăng ở mức alpha tương ứng nếu giả định đúng.
- CI nằm hoàn toàn dưới 0: phù hợp với tác động giảm.
- CI bao gồm 0: dữ liệu chưa phân biệt rõ tác động dương, âm hoặc không có tác động.

CI cũng cần được so với ngưỡng ý nghĩa thực tiễn, không chỉ so với 0.

## 14. P-value và ý nghĩa thống kê

P-value là xác suất, giả sử H0 và các giả định của mô hình là đúng, quan sát được dữ liệu có mức cực đoan bằng hoặc hơn dữ liệu thực tế theo thống kê kiểm định đã chọn.

P-value không phải:
- Xác suất H0 đúng.
- Xác suất kết quả chỉ do may rủi.
- Xác suất thử nghiệm sẽ lặp lại thành công.
- Độ lớn của tác động.
- Mức độ quan trọng về kinh doanh.

### 14.1. Ý nghĩa thống kê

Nếu p-value nhỏ hơn alpha đã định trước, kết quả được gọi là có ý nghĩa thống kê theo phép kiểm định đó.

Ví dụ, với alpha 0,05 và p-value 0,03, có thể bác bỏ H0 theo thiết kế. Điều này không chứng minh tác động lớn, có lợi hoặc có thể khái quát ra toàn bộ website.

### 14.2. P-value không đo độ lớn

Một thay đổi CTR tăng 0,02 điểm phần trăm có thể đạt p-value nhỏ nếu dữ liệu rất lớn. Một thay đổi tăng 2 điểm phần trăm có thể chưa đạt ý nghĩa thống kê nếu mẫu nhỏ và biến động lớn.

Luôn báo cáo effect size và CI cùng p-value.

### 14.3. P-value lớn không chứng minh không có tác động

Nếu p-value lớn, dữ liệu chưa đủ bằng chứng để bác bỏ H0. Có thể:
- Tác động thật sự rất nhỏ.
- Cỡ mẫu chưa đủ.
- Dữ liệu biến động lớn.
- Thiết kế có nhiễu.
- Đo lường không chính xác.

Không kết luận “không có tác động” chỉ từ p-value lớn.

### 14.4. Tránh diễn giải nhị phân

Thay vì chỉ viết “pass/fail”, hãy báo cáo:
- Ước lượng tác động.
- Khoảng tin cậy.
- P-value nếu phù hợp.
- Cỡ mẫu và số đơn vị.
- MDE.
- Các giả định.
- Guardrail.
- Giới hạn suy luận.

## 15. Ý nghĩa thống kê và ý nghĩa thực tiễn

Ý nghĩa thống kê nói về bằng chứng so với mô hình giả thuyết. Ý nghĩa thực tiễn nói về mức độ tác động đáng quan tâm trong bối cảnh kinh doanh.

### 15.1. Tác động nhỏ nhưng có ý nghĩa thống kê

Website lớn có thể có hàng triệu impressions. Một cải thiện CTR rất nhỏ vẫn có thể tạo p-value thấp. Nhưng nếu số click tăng thêm quá ít, chi phí triển khai có thể lớn hơn lợi ích.

### 15.2. Tác động lớn nhưng chưa có ý nghĩa thống kê

Website nhỏ có thể thấy qualified lead tăng đáng kể về tỷ lệ, nhưng chỉ có vài chục lead. CI rộng và p-value lớn. Kết quả có thể đáng theo dõi thêm, nhưng chưa đủ cơ sở để tuyên bố tác động chắc chắn.

### 15.3. Ma trận diễn giải

| Kết quả thống kê | Ý nghĩa thực tiễn | Cách diễn giải |
|---|---|---|
| Có ý nghĩa | Tác động đủ lớn | Bằng chứng hỗ trợ triển khai nếu guardrail đạt |
| Có ý nghĩa | Tác động quá nhỏ | Có khác biệt nhưng lợi ích có thể không đáng chi phí |
| Chưa có ý nghĩa | CI vẫn chứa tác động đáng kể | Chưa kết luận; có thể cần thêm dữ liệu hoặc thiết kế tốt hơn |
| Chưa có ý nghĩa | CI loại trừ tác động đáng triển khai | Có bằng chứng rằng lợi ích lớn như ngưỡng đặt ra khó xảy ra |
| Có tác động bất lợi | Tác động vượt ngưỡng rủi ro | Dừng hoặc rollback theo quy tắc đã định |

### 15.4. Định nghĩa ngưỡng thực tiễn trước

Ví dụ:
- CTR tăng ít nhất 0,5 điểm phần trăm.
- Qualified leads trên mỗi 1.000 organic sessions tăng ít nhất 5%.
- Không làm qualified lead rate giảm quá 2 điểm phần trăm.
- Lợi ích kỳ vọng lớn hơn chi phí triển khai và bảo trì.

Các ngưỡng cần xuất phát từ economics và mục tiêu thực tế của doanh nghiệp.

### 15.5. Equivalence và non-inferiority

Không tìm thấy khác biệt có ý nghĩa thống kê không chứng minh hai phương án tương đương. Nếu câu hỏi là “phiên bản mới không kém phiên bản cũ quá mức chấp nhận”, cần định nghĩa biên non-inferiority. Nếu muốn chứng minh hai phương án đủ tương đương, cần thiết kế equivalence test với biên tương đương xác định trước.

## 16. Nhiều phép kiểm định và nguy cơ false positive

Nếu thực hiện nhiều phép kiểm định, xác suất có ít nhất một kết quả dương tính giả sẽ tăng.

Ví dụ:
- Kiểm tra 20 nhóm truy vấn.
- Kiểm tra 10 loại trang.
- Kiểm tra 5 thiết bị.
- Kiểm tra 4 chỉ số.

Nếu chọn nhóm có p-value nhỏ nhất sau khi xem tất cả, kết quả có thể xuất hiện chỉ do thử nhiều lần.

### 16.1. Xác định primary metric và phân tích khám phá

- Primary metric: chỉ số chính, được xác định trước.
- Secondary metrics: các chỉ số phụ đã nêu trước.
- Exploratory analysis: phân tích bổ sung để tạo giả thuyết cho nghiên cứu tiếp theo.

Không trình bày phát hiện khám phá như thể đã được xác nhận trong kế hoạch ban đầu.

### 16.2. Bonferroni

Một cách kiểm soát family-wise error là chia alpha cho số phép kiểm định:

\[
\alpha_{\text{per-test}}=\frac{\alpha}{m}
\]

Trong đó \(m\) là số phép kiểm định. Cách này đơn giản nhưng có thể bảo thủ, làm giảm power.

### 16.3. Holm và false discovery rate

Holm điều chỉnh p-value theo thứ tự để kiểm soát family-wise error và thường ít bảo thủ hơn Bonferroni.

Benjamini-Hochberg kiểm soát false discovery rate trong một nhóm kiểm định theo các giả định phù hợp. Phương pháp này hữu ích khi phân tích nhiều nhóm, nhưng cần nói rõ đang kiểm soát loại sai lầm nào.

### 16.4. Không phân nhóm sau khi thấy kết quả rồi chỉ báo nhóm thắng

Nếu treatment chỉ tăng ở mobile hoặc một quốc gia, hãy xem phân tích đó là khám phá trừ khi tương tác nhóm đã được dự kiến và có đủ power. Cần thử nghiệm xác nhận trước khi khái quát.

## 17. Peeking, stopping rule và thử nghiệm kéo dài

Kiểm tra p-value mỗi ngày và dừng ngay khi p nhỏ hơn 0,05 có thể làm tăng xác suất dương tính giả nếu dùng kiểm định cố định mà không điều chỉnh cho việc xem lặp lại.

### 17.1. Quy tắc dừng cần được xác định trước

Có thể định nghĩa:
- Cỡ mẫu tối thiểu.
- Thời gian tối thiểu.
- Số chu kỳ kinh doanh cần bao phủ.
- Thời gian chờ crawl/index.
- Thời điểm kết thúc.
- Điều kiện dừng khẩn cấp vì tác động bất lợi.

### 17.2. Không dừng vì kết quả vừa đẹp

Nếu liên tục xem dữ liệu rồi dừng ở thời điểm có p-value thấp, phép kiểm định không còn giữ nguyên mức alpha đã công bố.

Nếu cần kiểm tra liên tục, dùng thiết kế sequential testing hoặc alpha-spending đã được định nghĩa trước, không tự điều chỉnh bằng cảm tính.

### 17.3. Dừng sớm vì rủi ro

Có thể dừng sớm nếu xuất hiện:
- Lỗi index nghiêm trọng.
- Tăng 5xx.
- Nội dung sai hoặc gây hiểu lầm.
- Lead chất lượng giảm vượt ngưỡng.
- Rủi ro bảo mật hoặc pháp lý.

Đây là stopping rule an toàn hoặc guardrail, cần được phân biệt với dừng vì thấy kết quả thống kê thuận lợi.

## 18. Thời gian thử nghiệm và độ trễ riêng của SEO

SEO không phải lúc nào cũng phản ứng ngay sau khi thay đổi được publish. Crawler cần khám phá, crawl và xử lý trang. Thứ hạng, impressions và click có thể thay đổi theo các chu kỳ khác nhau.

### 18.1. Tính đến crawl và index lag

Nếu treatment thay đổi title hoặc nội dung:
- Trang cần được crawl lại.
- Google cần xử lý nội dung mới.
- SERP cần phản ánh thay đổi.
- Dữ liệu Search Console cần có thời gian cập nhật.

Không bắt đầu cửa sổ đo chính ngay khi deploy nếu phần lớn URL chưa được crawl lại.

### 18.2. Bao phủ chu kỳ tìm kiếm

Thời gian cần đủ để bao phủ các biến động:
- Ngày trong tuần.
- Cuối tuần.
- Ngày lễ.
- Chu kỳ mua hàng.
- Mùa vụ.
- Thời gian ra quyết định của khách hàng.

Không có số tuần cố định phù hợp cho mọi website. Chọn thời gian dựa trên tốc độ crawl, chu kỳ dữ liệu và lượng đơn vị.

### 18.3. Độ trễ chuyển đổi

Một người có thể nhấp từ Google hôm nay và trở thành khách hàng sau nhiều tuần. Nếu primary metric là closed-won revenue, cần theo dõi đủ lâu cho cohort trưởng thành hoặc dùng một chỉ số trung gian đã được xác nhận có quan hệ với kết quả cuối.

### 18.4. Đồng bộ thời gian

Khi ghép Search Console, GA4 và CRM:
- Xác định timezone.
- Xác định ngày bắt đầu và kết thúc.
- Đồng nhất định nghĩa conversion.
- Ghi độ trễ dữ liệu.
- Không so sánh cohort chưa đủ thời gian.

## 19. Thiết kế thử nghiệm SEO để giảm sai lệch

### 19.1. Chọn trang đủ điều kiện

Loại hoặc đánh dấu riêng các trang:
- Mới xuất bản và chưa có baseline.
- Không index.
- Đang redirect.
- Có lỗi kỹ thuật.
- Vừa thay đổi nội dung khác.
- Traffic quá thấp để đo.
- Có vấn đề dữ liệu.

Không loại trang sau khi xem kết quả chỉ vì nó làm treatment kém đi. Tiêu chí loại cần được xác định trước.

### 19.2. Ghép nhóm và ngẫu nhiên hóa

Có thể phân tầng theo:
- Template.
- Nhóm intent.
- Traffic nền.
- Impressions.
- Vị trí trung bình.
- Loại sản phẩm.
- Quốc gia hoặc locale.

Sau đó ngẫu nhiên hóa trong từng tầng để treatment và control cân bằng hơn.

### 19.3. Hạn chế thay đổi đồng thời

Nếu thử nghiệm title, không nên đồng thời đổi:
- H1.
- Nội dung chính.
- Schema.
- Internal links.
- Canonical.
- Template.
- CTA.

Nếu bắt buộc phải thay đổi nhiều thành phần, cần thiết kế thử nghiệm đa yếu tố hoặc xác định rõ can thiệp là một gói thay đổi.

### 19.4. Theo dõi mức độ tuân thủ treatment

Ghi lại:
- Trang nào đã nhận treatment.
- Thời điểm deploy.
- Trang nào chưa được crawl lại.
- Trang nào bị rollback.
- Trang nào bị thay đổi ngoài kế hoạch.

Phân tích theo assignment ban đầu và ghi rõ các sai lệch thực thi. Không chỉ chọn các trang có treatment hoạt động tốt nhất.

### 19.5. Kiểm soát contamination

Contamination xảy ra khi nhóm control bị ảnh hưởng bởi treatment hoặc ngược lại. Ví dụ:
- Internal links từ trang treatment trỏ sang control.
- Template dùng chung khiến control cũng nhận thay đổi.
- Sitemap hoặc canonical thay đổi toàn site.
- Một chiến dịch marketing tác động không đồng đều.
- Nội dung của một trang làm thay đổi hành vi trên các trang khác.

Ghi nhận và hạn chế lan truyền giữa nhóm.

## 20. Tuân thủ hướng dẫn Google khi thử nghiệm website

Thử nghiệm SEO cần tránh tạo trải nghiệm khác nhau nhằm đánh lừa Googlebot và người dùng.

Theo hướng dẫn Google về website testing:
- Không hiển thị nội dung cho Googlebot khác với nội dung người dùng nhận được chỉ nhằm thao túng kết quả.
- Nếu thử nghiệm yêu cầu chuyển người dùng từ URL gốc sang URL biến thể, dùng redirect tạm thời (thường là 302) thay vì redirect vĩnh viễn 301/308; gỡ redirect khi thử nghiệm kết thúc.
- Tránh để các phiên bản thử nghiệm tồn tại lâu sau khi kết thúc.
- Với URL biến thể có nội dung trùng lặp hoặc gần trùng lặp, khai báo rel=canonical trỏ về URL gốc được ưu tiên theo hướng dẫn.
- Khi kết thúc, đưa website về cấu hình dự định và kiểm tra redirect, canonical, internal links.

Không triển khai cloaking hoặc thay đổi nội dung chỉ dựa trên user-agent crawler để tạo kết quả giả.

### 20.1. SEO A/B test và thử nghiệm trải nghiệm người dùng khác nhau

Một thử nghiệm UX có thể phân người dùng vào các phiên bản khác nhau bằng cookie. Một thử nghiệm SEO thường quan tâm cách thay đổi được crawl và index theo URL hoặc nhóm trang. Hai thiết kế có đơn vị phân nhóm và rủi ro khác nhau.

Không áp dụng nguyên xi phương pháp A/B test của quảng cáo hoặc UX cho mọi thay đổi SEO.

### 20.2. Ghi lại cách Googlebot nhìn thấy trang

Có thể dùng URL Inspection, log và kiểm tra rendered page để xác nhận:
- Nội dung treatment được phục vụ.
- Không có cloaking ngoài ý muốn.
- Canonical và robots đúng.
- Trang không bị challenge hoặc redirect.
- Google có thể crawl tài nguyên cần thiết.

## 21. Đo lường và phân tích dữ liệu thử nghiệm

### 21.1. Search Console

Có thể dùng:
- Impressions.
- Clicks.
- CTR.
- Average position.
- Query.
- Page.
- Device.
- Country.

Search Console giúp phân tích hiệu suất trên Google Search, nhưng không cung cấp mọi biến số cần thiết cho thử nghiệm. Dữ liệu có thể bị giới hạn bởi cách báo cáo và thời gian cập nhật.

### 21.2. GA4

Có thể dùng:
- Organic sessions.
- Landing page.
- Key events.
- Lead events.
- Revenue.
- Device.
- Landing page path.

GA4 đo hành vi sau khi người dùng truy cập và chịu ảnh hưởng của consent, tagging, attribution và cấu hình đo lường.

### 21.3. CRM và hệ thống kinh doanh

Dùng để đo:
- Lead hợp lệ.
- Qualified lead.
- Opportunity.
- Closed won/lost.
- Revenue.
- Contribution.
- Thời gian xử lý.

Nếu mục tiêu là chất lượng lead, không thể chỉ dựa vào form_submit trong GA4.

### 21.4. Log và dữ liệu kỹ thuật

Dùng để kiểm tra:
- Googlebot requests.
- Crawl status.
- Response codes.
- Redirects.
- Indexation changes.
- Deploy times.
- Errors.
- CDN/WAF events.

Dữ liệu kỹ thuật giúp giải thích tại sao một nhóm trang chưa nhận được treatment đầy đủ.

### 21.5. Không kỳ vọng số liệu các công cụ trùng tuyệt đối

Search Console clicks, GA4 sessions và CRM leads đo các khái niệm khác nhau. Chúng có thể khác do:
- Click không tạo session.
- Consent hoặc ad blocker.
- Timezone.
- Sessionization.
- Attribution.
- Duplicate handling.
- Offline conversion lag.

Hãy đối chiếu theo định nghĩa, không ép các tổng số bằng nhau.

## 22. Ước lượng tác động và đọc kết quả

Báo cáo nên tập trung vào effect estimate, không chỉ p-value.

### 22.1. Chênh lệch tuyệt đối

Nếu CTR control là 5,0% và treatment là 5,6%:

\[
\Delta = 5,6\%-5,0\%=0,6
\]

Tác động là tăng 0,6 điểm phần trăm.

### 22.2. Chênh lệch tương đối

\[
\text{Relative lift} =
\frac{5,6\%-5,0\%}{5,0\%}\times100\%=12\%
\]

CTR tăng tương đối 12%. Cần báo cáo cả hai con số để người đọc không hiểu nhầm.

### 22.3. Khoảng tin cậy của chênh lệch

Giả sử một mô hình phân tích phù hợp với đơn vị phân nhóm và tương quan trong dữ liệu cho kết quả:
- Chênh lệch CTR: +0,6 điểm phần trăm.
- 95% CI: từ +0,1 đến +1,1 điểm phần trăm.
- p-value: 0,02.

Đây là ví dụ giả định. Nếu mô hình và thiết kế hợp lệ, dữ liệu hỗ trợ rằng tác động dương theo phép kiểm định. Nhưng vẫn cần hỏi:
- +0,1 điểm phần trăm có đủ giá trị không?
- Tác động có bền qua các nhóm trang không?
- Qualified leads có bị giảm không?
- Chi phí triển khai là bao nhiêu?
- Kết quả có được xác nhận ở giai đoạn khác không?

### 22.4. Xem phân phối, không chỉ trung bình

Một số trang có thể tăng mạnh trong khi phần lớn không thay đổi. Hãy xem:
- Median.
- Phân vị.
- Biểu đồ phân phối.
- Tác động theo nhóm trang.
- Số đơn vị tăng, giảm và không đổi.
- Outliers.

Không để một vài URL có traffic rất lớn che khuất kết quả của phần còn lại.

## 23. Giới hạn suy luận và các yếu tố gây nhiễu

Ngay cả khi kết quả có ý nghĩa thống kê, kết luận vẫn chỉ có giá trị trong phạm vi thiết kế và dữ liệu.

### 23.1. Mùa vụ và xu hướng chung

Nếu treatment được triển khai đúng vào mùa cao điểm, tăng trưởng có thể không do treatment. Dùng nhóm control đồng thời hoặc mô hình thời gian phù hợp để giảm nhầm lẫn.

### 23.2. Google algorithm updates

Một cập nhật hệ thống tìm kiếm có thể ảnh hưởng mạnh đến nhiều trang. Nếu treatment và control chịu tác động khác nhau do chủ đề hoặc template, chênh lệch có thể bị nhiễu.

Ghi nhận các cập nhật đã biết và tránh diễn giải một thay đổi đồng thời thành tác động của thử nghiệm.

### 23.3. Thay đổi đối thủ và SERP

Đối thủ có thể thay title, giá, nội dung hoặc cấu trúc. SERP có thể xuất hiện thêm AI features, video, local pack hoặc quảng cáo. CTR có thể thay đổi dù thứ hạng không đổi.

### 23.4. Tính đại diện

Thử nghiệm trên 20 trang danh mục không tự khái quát cho:
- Trang sản phẩm.
- Blog.
- Trang địa phương.
- Quốc gia khác.
- Thiết bị khác.
- Website khác ngành.

Phạm vi kết luận nên giới hạn ở nhóm được thử nghiệm hoặc nhóm tương tự có cơ sở.

### 23.5. Survivorship và selection bias

Nếu chỉ phân tích các trang còn hoạt động hoặc có impressions sau treatment, có thể bỏ qua các trang bị mất index hoặc không còn dữ liệu. Tiêu chí bao gồm và loại trừ phải được định nghĩa trước.

### 23.6. Regression to the mean

Nếu chọn các trang có traffic giảm bất thường để thử nghiệm, một phần có thể tự trở lại mức trung bình ngay cả khi không có can thiệp. Đây là hồi quy về trung bình.

Cần có nhóm control và baseline đủ dài để tránh quy toàn bộ sự phục hồi cho thay đổi.

### 23.7. Spillover và interference

Một thay đổi internal link hoặc navigation có thể ảnh hưởng cả treatment lẫn control. Khi các đơn vị ảnh hưởng lẫn nhau, giả định độc lập bị vi phạm. Có thể cần randomize theo cụm lớn hơn hoặc chọn thiết kế khác.

### 23.8. Kết quả ngắn hạn và dài hạn

CTR tăng trong vài tuần không đảm bảo:
- Traffic bền vững.
- Lead chất lượng cao.
- Doanh thu tăng.
- Nội dung vẫn phù hợp sau cập nhật.
- Không có tác động đến crawl hoặc index về sau.

Theo dõi guardrail và kết quả dài hạn khi rủi ro hoặc chu kỳ kinh doanh yêu cầu.

## 24. Ra quyết định sau thử nghiệm

Không nên dùng một quy tắc duy nhất dựa trên p-value.

### 24.1. Triển khai

Có thể triển khai khi:
- Thiết kế và dữ liệu đạt yêu cầu.
- Tác động ước lượng có hướng và quy mô phù hợp.
- CI hỗ trợ mức tác động có ý nghĩa thực tiễn.
- Guardrail không bị vi phạm.
- Lợi ích kỳ vọng vượt chi phí và rủi ro.
- Phạm vi áp dụng được xác định rõ.

### 24.2. Không triển khai

Không triển khai khi:
- Tác động có hại vượt ngưỡng.
- Lợi ích nhỏ hơn chi phí.
- Guardrail bị vi phạm.
- Kết quả không ổn định hoặc không thể lặp lại.
- Có vấn đề kỹ thuật hoặc chính sách.

### 24.3. Chưa kết luận

Kết luận chưa đủ bằng chứng khi:
- CI rộng.
- Cỡ mẫu thấp.
- Treatment chưa được áp dụng đủ.
- Dữ liệu bị thiếu.
- Có sự kiện đồng thời gây nhiễu.
- Cả tác động có lợi và bất lợi đáng kể đều còn nằm trong CI.

Trong trường hợp này, có thể kéo dài thử nghiệm theo kế hoạch đã định, cải thiện thiết kế hoặc thực hiện thử nghiệm xác nhận. Không được chỉ kéo dài đến khi đạt p-value mong muốn.

### 24.4. Kết luận không có lợi ích đáng kể

Nếu CI đủ hẹp và loại trừ mức tác động tối thiểu đáng triển khai, có thể kết luận rằng dữ liệu không hỗ trợ lợi ích lớn như kỳ vọng trong phạm vi thử nghiệm. Đây là kết luận mạnh hơn nhiều so với việc chỉ nói p-value lớn.

## 25. Mẫu báo cáo thử nghiệm SEO

Một báo cáo có thể dùng cấu trúc sau.

### 25.1. Tóm tắt

- Tên thử nghiệm.
- Người phụ trách.
- Ngày bắt đầu/kết thúc.
- Câu hỏi.
- Giả thuyết.
- Quyết định đề xuất.

### 25.2. Thiết kế

- Treatment.
- Control.
- Unit of randomization.
- Unit of analysis.
- Số đơn vị mỗi nhóm.
- Cách phân nhóm.
- Thời gian baseline.
- Thời gian đo.
- Điều kiện dừng.
- MDE.
- Alpha và power.

### 25.3. Chất lượng dữ liệu

- Số đơn vị đủ điều kiện.
- Số đơn vị bị loại và lý do.
- Tỷ lệ treatment thực thi thành công.
- Tỷ lệ trang đã được crawl lại.
- Lỗi tracking.
- Missing data.
- Sự kiện bên ngoài.
- Mức độ contamination.

### 25.4. Kết quả

| Thành phần | Treatment | Control | Chênh lệch |
|---|---:|---:|---:|
| Primary metric | Giá trị | Giá trị | Effect estimate |
| 95% CI | — | — | Khoảng tác động |
| p-value | — | — | Theo phép kiểm định |
| Guardrail 1 | Giá trị | Giá trị | Chênh lệch |
| Guardrail 2 | Giá trị | Giá trị | Chênh lệch |
| Qualified leads | Giá trị | Giá trị | Chênh lệch |

Bảng cần ghi rõ đơn vị, mẫu số và khoảng thời gian. Không đưa số liệu minh họa vào báo cáo thật.

### 25.5. Giới hạn và kết luận

Nêu:
- Kết quả có hỗ trợ giả thuyết không?
- Tác động có ý nghĩa thực tiễn không?
- Có thể khái quát cho nhóm nào?
- Giả định nào chưa được kiểm chứng?
- Có yếu tố gây nhiễu nào?
- Cần xác nhận thêm điều gì?
- Quyết định: triển khai, không triển khai hoặc chưa kết luận.

## 26. Tình huống thực hành: thử nghiệm title trên nhóm trang danh mục

Một website bán thiết bị gia dụng muốn kiểm tra mẫu title mới có cải thiện CTR của trang danh mục hay không.

### 26.1. Thiết kế

Giả sử pilot và phân tích power theo CTR ở cấp trang, có điều chỉnh tương quan theo danh mục, cho thấy cần tối thiểu 60 trang mỗi nhóm. Nếu website không có đủ số trang đủ điều kiện hoặc dữ liệu nền không đáp ứng giả định, không nên coi con số này là cỡ mẫu mặc định cho thử nghiệm khác.

- 120 trang danh mục đủ điều kiện.
- Chia ngẫu nhiên 60 trang treatment và 60 trang control.
- Treatment dùng mẫu title mới.
- Control giữ nguyên title.
- Chỉ số chính: CTR theo trang trong cửa sổ đo đã xác định.
- Guardrail: qualified leads trên mỗi trang và tỷ lệ URL bị mất index.
- Phân tích ở cấp trang, điều chỉnh baseline và tương quan theo nhóm danh mục.

### 26.2. Điều kiện trước khi bắt đầu

- Các trang có impressions nền đủ để phân tích.
- Nhóm được cân bằng theo template, intent và traffic.
- Không có thay đổi title khác trong thời gian thử nghiệm.
- Ghi ngày deploy và ngày crawler xử lý lại.
- Xác định thời gian chờ và cửa sổ đo trước khi xem kết quả.

### 26.3. Ví dụ kết quả giả định

Giả sử mô hình phù hợp cho kết quả:
- CTR treatment cao hơn 0,6 điểm phần trăm.
- 95% CI từ +0,1 đến +1,1 điểm phần trăm.
- p-value 0,02.
- Khoảng tin cậy của qualified leads không vượt qua biên suy giảm chấp nhận đã xác định trước (non-inferiority margin).
- Không có tăng lỗi index đáng kể.

### 26.4. Diễn giải

Kết quả hỗ trợ tác động dương trong nhóm trang và khoảng thời gian đã thử nghiệm. Tuy nhiên:
- Chưa chứng minh title mới hiệu quả với mọi loại trang.
- Cần xem tác động theo thiết bị và intent.
- Cần kiểm tra tính ổn định sau khi triển khai rộng.
- Không khẳng định mọi mức tăng click đều tạo doanh thu tương ứng.

Nếu triển khai, có thể mở rộng theo giai đoạn và tiếp tục theo dõi guardrail.

## 27. Tình huống thực hành: thử nghiệm nội dung cho trang dịch vụ

Một website dịch vụ B2B muốn thêm phần giải thích phạm vi triển khai, yêu cầu kỹ thuật và quy trình onboarding vào trang dịch vụ. Nhóm giả thuyết nội dung mới sẽ giảm lead không phù hợp và tăng qualified lead rate.

### 27.1. Thiết kế

- Chọn các trang dịch vụ tương đồng.
- Ghép theo ngành, traffic nền, intent và loại khách hàng.
- Phân nhóm treatment/control trong từng tầng.
- Chỉ treatment nhận phần nội dung mới.
- Primary metric: qualified leads trên mỗi organic session.
- Secondary metrics: form completion, lead rate và time on page.
- Guardrail: tổng qualified lead volume và tốc độ trang.

### 27.2. Điều cần tránh

- Không thay form, CTA và giá cùng lúc nếu giả thuyết chỉ là nội dung giải thích.
- Không chỉ đo số form thô.
- Không loại lead ngoài ngành sau khi xem kết quả mà không có tiêu chí trước.
- Không kết luận từ một vài hợp đồng nếu chu kỳ sales dài.
- Không dùng số session như số quan sát độc lập nếu phân nhóm theo URL.

### 27.3. Giới hạn kết luận

Nếu qualified lead rate tăng nhưng tổng lead giảm, cần xem cả số lượng và chất lượng. Nếu số lead ít và CI rộng, kết quả có thể chưa đủ để triển khai trên toàn site. Có thể cần thời gian theo dõi cohort dài hơn.

## 28. Các sai lầm phổ biến khi đánh giá thử nghiệm

| Sai lầm | Vì sao sai | Cách cải thiện |
|---|---|---|
| Coi impressions là quan sát độc lập | Nhiều impressions có thể thuộc cùng trang/cụm | Xác định unit và điều chỉnh clustering |
| Chọn MDE sau khi xem kết quả | Làm méo thiết kế và kỳ vọng | Định nghĩa trước |
| Chỉ báo p-value | Không cho biết quy mô tác động | Báo effect size và CI |
| p lớn nghĩa là không tác động | Có thể do power thấp | Xem CI và MDE |
| p nhỏ nghĩa là có lợi ích | Tác động có thể quá nhỏ | Đánh giá practical significance |
| Dừng khi p vừa nhỏ hơn 0,05 | Tăng false positive do peeking | Định nghĩa stopping rule |
| Thử nhiều nhóm rồi chọn nhóm thắng | Multiple testing | Xác định primary và điều chỉnh |
| Chỉ so sánh trước/sau | Không kiểm soát xu hướng chung | Dùng control hoặc thiết kế chuỗi thời gian |
| Phân nhóm theo traffic sau treatment | Có thể tạo selection bias | Phân nhóm trước |
| Không theo dõi crawl/index lag | Cửa sổ đo chưa phản ánh treatment | Xác định thời gian xử lý |
| Thay nhiều yếu tố cùng lúc | Không biết yếu tố nào tạo tác động | Tách can thiệp hoặc thiết kế factorial |
| Khái quát ra toàn website | Mẫu không đại diện | Giới hạn kết luận và xác nhận thêm |
| Dùng observed power để chứng minh | Không bổ sung thông tin đáng tin sau kết quả | Báo CI và effect estimate |
| Bỏ qua guardrail | Tối ưu một chỉ số nhưng gây hại chỉ số khác | Định nghĩa guardrail trước |

## 29. Checklist đánh giá cỡ mẫu và kết quả thử nghiệm

### Câu hỏi và thiết kế
- [ ] Có giả thuyết H0 và H1.
- [ ] Có estimand và primary metric.
- [ ] Có secondary metrics và guardrails.
- [ ] Xác định unit of randomization.
- [ ] Xác định unit of analysis.
- [ ] Treatment và control được định nghĩa trước.
- [ ] Có kế hoạch randomization hoặc control phù hợp.
- [ ] Có tiêu chí loại trừ trước khi xem kết quả.

### Cỡ mẫu và power
- [ ] Baseline có nguồn rõ.
- [ ] MDE được xác định trước.
- [ ] Alpha và power được chọn trước.
- [ ] Đã xem variance.
- [ ] Đã xem cluster correlation và repeated measures.
- [ ] Có dự phòng dữ liệu thiếu.
- [ ] Số cụm đủ để phân tích.
- [ ] Không dùng impressions làm số đơn vị độc lập một cách máy móc.

### Thực thi và đo lường
- [ ] Ghi thời điểm deploy.
- [ ] Theo dõi treatment compliance.
- [ ] Theo dõi crawl/index lag.
- [ ] Kiểm tra tracking.
- [ ] Đồng nhất timezone và định nghĩa.
- [ ] Theo dõi sự kiện đồng thời.
- [ ] Có stopping rule.
- [ ] Không peeking không điều chỉnh.

### Phân tích và kết luận
- [ ] Báo effect estimate.
- [ ] Báo confidence interval.
- [ ] Báo p-value nếu phù hợp.
- [ ] Kiểm soát multiple testing.
- [ ] Đánh giá practical significance.
- [ ] Kiểm tra guardrails.
- [ ] Nêu giới hạn và giả định.
- [ ] Không khẳng định nhân quả vượt thiết kế.
- [ ] Quyết định rõ: triển khai, không triển khai hoặc chưa kết luận.

## 30. Tài liệu tham khảo

- [Google Search Central – Website testing](https://developers.google.com/search/docs/crawling-indexing/website-testing): hướng dẫn thử nghiệm website, tránh cloaking và xử lý URL/redirect khi thử nghiệm.
- [Google Search Console Help – Performance report](https://support.google.com/webmasters/answer/7576553): cách đọc clicks, impressions, CTR, position và phân tích theo trang/truy vấn.
- [NIST/SEMATECH e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/): nền tảng về phân tích dữ liệu, biến động, thiết kế thử nghiệm và suy luận thống kê.
- [American Statistical Association – Statement on Statistical Significance and P-Values](https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf): cách diễn giải p-value và cảnh báo về việc dùng ngưỡng ý nghĩa thống kê như kết luận duy nhất.
- [ASA – The ASA Statement on P-Values: Context, Process, and Purpose](https://doi.org/10.1080/00031305.2016.1154108): giải thích vai trò và giới hạn của p-value trong nghiên cứu.
- [Penn State – STAT 200: Introduction to Statistical Concepts](https://online.stat.psu.edu/stat200/): tài liệu về lấy mẫu, phân phối, kiểm định giả thuyết, khoảng tin cậy và so sánh tỷ lệ.
- [Google Analytics – About key events](https://support.google.com/analytics/answer/9267568): phân biệt hành động quan trọng và dữ liệu đo lường sau khi người dùng truy cập website.

Đánh giá một thử nghiệm SEO không dừng ở việc treatment có số liệu cao hơn control. Cần xác định đúng đơn vị độc lập, chọn MDE có ý nghĩa, tính cỡ mẫu và power phù hợp, đo mức biến động, đọc effect estimate cùng khoảng tin cậy và phân biệt ý nghĩa thống kê với ý nghĩa thực tiễn. Kết luận chỉ có giá trị trong phạm vi thiết kế, mẫu, thời gian và giả định đã nêu. Khi có tương quan theo trang, độ trễ crawl/index, mùa vụ hoặc thay đổi đồng thời, phải điều chỉnh cách phân tích và giới hạn tuyên bố. Một báo cáo tốt có thể kết luận triển khai, không triển khai hoặc chưa đủ bằng chứng; cả ba đều hữu ích nếu được hỗ trợ bằng dữ liệu và diễn giải trung thực.
