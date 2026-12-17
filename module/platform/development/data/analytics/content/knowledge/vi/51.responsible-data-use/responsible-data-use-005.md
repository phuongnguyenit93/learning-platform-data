# Đánh giá tính đại diện và chênh lệch chất lượng dữ liệu giữa các nhóm

Một dashboard cho thấy tỷ lệ session tạo qualified request ở khu vực North là 10%, còn South là 15%. Nhóm sản phẩm muốn kết luận khách ở South có hành vi khác và thay đổi chính sách vận hành. Nhưng dữ liệu North ghi nhận được 90% outcome, trong khi South chỉ ghi nhận 60%. Sự kiện đến muộn, trường địa điểm bị thiếu và nhãn trạng thái cũng có chất lượng khác nhau giữa hai khu vực.

Trong tình huống này, chênh lệch 5 điểm phần trăm có thể phản ánh hành vi thật, nhưng cũng có thể phản ánh **ai được quan sát, điều gì được ghi nhận và cách hệ thống đo lường ở mỗi nhóm**. Nếu bỏ qua chất lượng dữ liệu, nhóm có thể biến lỗi tracking thành nhận định về khách hàng hoặc đưa ra quyết định bất lợi cho một khu vực.

Bài **“Đánh giá tính đại diện và chênh lệch chất lượng dữ liệu giữa các nhóm”** thuộc chương **Trách nhiệm với dữ liệu** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này hướng dẫn cách xác định population phù hợp, kiểm tra độ bao phủ và sai lệch chọn mẫu, đo lường chất lượng dữ liệu theo nhóm, định lượng bất định và quyết định khi nào chưa đủ căn cứ để so sánh.

> **Nguyên tắc:** Trước khi so sánh kết quả giữa các nhóm, hãy xác minh rằng các nhóm được định nghĩa phù hợp, có cơ hội được quan sát tương đương, được đo bằng cùng một quy tắc và có đủ chất lượng để hỗ trợ kết luận. Chênh lệch trong dữ liệu có thể là chênh lệch thực tế, chênh lệch đo lường hoặc cả hai.

*Các nhóm North/South, tên bảng, trường, thời điểm và số liệu trong bài là giả định học tập. Chúng không đại diện dữ liệu thật của doanh nghiệp. Khi đánh giá các nhóm nhạy cảm hoặc thuộc tính được bảo vệ, cần xác định mục đích, quyền sử dụng và cách tiếp cận phù hợp với policy và quy định áp dụng; không tự suy đoán hoặc thu thập thuộc tính nhạy cảm.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt population mục tiêu, sampling frame, sample được quan sát và population mà kết luận thực sự áp dụng.
2. Giải thích vì sao tính đại diện phụ thuộc câu hỏi, đơn vị phân tích, thời gian và cơ chế chọn vào dữ liệu.
3. Đo coverage, completeness, validity, accuracy, uniqueness, consistency, timeliness và label quality theo từng nhóm.
4. Nhận diện undercoverage, nonresponse, survivorship, selection bias, measurement bias và missing-not-at-random.
5. Phân biệt chênh lệch hành vi với chênh lệch khả năng ghi nhận hoặc chất lượng nhãn.
6. Định lượng missingness và thực hiện sensitivity analysis khi outcome không quan sát được.
7. Thiết kế lấy mẫu phân tầng, oversampling, weighting và calibration với giả định rõ ràng.
8. So sánh tỷ lệ và sai số giữa nhóm bằng denominator, khoảng tin cậy và phương pháp phù hợp.
9. Nhận diện Simpson's paradox, confounding, collider bias và giới hạn của so sánh thô.
10. Xây dựng kiểm tra SQL, Python hoặc R để lập hồ sơ chất lượng dữ liệu theo nhóm.
11. Trình bày giới hạn, uncertainty và nhóm không được bao phủ một cách trung thực.
12. Đưa ra khuyến nghị có trách nhiệm, biết khi nào cần bổ sung dữ liệu, điều tra tracking hoặc dừng quyết định.

## 1. Tính đại diện có nghĩa gì?

Một tập dữ liệu có tính đại diện khi những quan sát được dùng trong phân tích đủ phù hợp để trả lời câu hỏi về population mục tiêu, theo các đặc điểm liên quan tới outcome và estimand. Không có một bộ dữ liệu “đại diện cho mọi thứ”. Một sample có thể phù hợp để mô tả người dùng app trong một tuần nhưng không phù hợp để kết luận về toàn bộ khách thuê trong một năm.

### 1.1. Bốn khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Target population** | Tập đối tượng mà câu hỏi muốn kết luận về | Tất cả phiên đủ điều kiện bắt đầu hành trình booking trong bốn tuần |
| **Sampling frame** | Danh sách/nguồn mà từ đó đối tượng có thể được chọn hoặc ghi nhận | Bảng eligible sessions do hệ thống tạo |
| **Observed sample** | Những đơn vị thực sự có dữ liệu cần cho phân tích | Phiên có outcome event được ghi nhận và đã mature |
| **Analysis population** | Những đơn vị cuối cùng được đưa vào một phép tính cụ thể | Eligible sessions có outcome đã quan sát, sau exclusions đã định nghĩa |

Một lỗi phổ biến là gọi observed sample là “toàn bộ khách hàng”. Nếu một số app version, market hoặc kênh không gửi event, những đối tượng đó có thể không xuất hiện trong sample dù vẫn thuộc target population.

### 1.2. Bắt đầu từ estimand, không bắt đầu từ bảng dữ liệu

Trước khi mở warehouse, viết rõ đại lượng muốn ước lượng:
- Tỷ lệ nào?
- Trong population nào?
- Ở thời gian nào?
- Đơn vị là user, session, request hay booking?
- So sánh nhóm nào?
- Kết quả sẽ hỗ trợ quyết định gì?

Ví dụ: “Tỷ lệ eligible sessions tạo ít nhất một qualified request trong bảy ngày, theo market group, trên tất cả phiên đủ điều kiện bắt đầu trong các tuần đã chọn.”

Định nghĩa này buộc analyst phải tìm cả eligible sessions và outcome, thay vì chỉ đếm event được ghi nhận.

### 1.3. Tính đại diện không đồng nghĩa với sample size lớn

Một triệu dòng có thể vẫn thiên lệch nếu:
- Chỉ có người dùng một nền tảng.
- Chỉ có khách đã hoàn tất booking.
- Một số market không gửi event.
- Nhóm ít tương tác bị loại khỏi tracking.
- Một kênh có cơ chế log khác.
- Dữ liệu chỉ giữ lại các giao dịch thành công.

Một sample nhỏ nhưng được chọn đúng cách có thể phù hợp hơn một dump rất lớn được tạo bởi cơ chế chọn sai. Sample size giúp giảm sai số ngẫu nhiên; nó không tự sửa bias hệ thống.

### 1.4. Census cũng không loại bỏ mọi sai lệch

Ngay cả khi có dữ liệu của toàn bộ đơn vị trong frame, vẫn có thể gặp:
- Coverage error: một số đơn vị không có trong frame.
- Measurement error: event hoặc nhãn ghi sai.
- Processing error: join, dedup hoặc mapping sai.
- Missing outcomes: chưa đủ maturity hoặc không gửi event.
- Definition drift: metric thay đổi giữa kỳ.
- Selection into the frame: chỉ một nhóm được hệ thống ghi nhận.

“Có tất cả các dòng trong bảng” không có nghĩa là “đã quan sát toàn bộ population”.

## 2. Xác định population, đơn vị và khung quan sát

Tính đại diện chỉ có thể đánh giá khi population được định nghĩa đủ cụ thể.

### 2.1. Xác định đơn vị phân tích

Các đơn vị thường gặp:
- **Person/user:** Một người duy nhất theo canonical identity.
- **Session:** Một phiên truy cập; một người có thể có nhiều phiên.
- **Request:** Một yêu cầu dịch vụ; một session có thể có nhiều request.
- **Booking:** Một giao dịch; một user có thể tạo nhiều booking.
- **Event:** Một sự kiện ghi nhận; một đối tượng có thể tạo nhiều event.
- **Market-day/week:** Đơn vị tổng hợp theo thị trường và thời gian.

Không đổi đơn vị giữa numerator và denominator. Ví dụ, không chia số booking cho số user rồi gọi là booking conversion nếu metric contract định nghĩa session conversion.

### 2.2. Viết inclusion và exclusion criteria

Ghi rõ:
- Đối tượng nào đủ điều kiện?
- Thời điểm bắt đầu eligibility?
- Điều kiện nào loại trừ?
- Test/bot/duplicate xử lý ra sao?
- Outcome window là bao lâu?
- Cần đủ thời gian follow-up không?
- Những nhóm nào chưa có tracking hoặc chưa được phép sử dụng?

Các tiêu chí phải áp dụng nhất quán giữa nhóm. Nếu một market loại bỏ booking pending nhưng market khác tính pending là chưa hủy, so sánh không còn cùng một metric.

### 2.3. Phân biệt coverage với response rate

Coverage có thể được đo là số đơn vị trong target population được quan sát chia cho số đơn vị đủ điều kiện theo một frame đáng tin cậy.

\[
Coverage_g =
\frac{N_{\text{observed},g}}
{N_{\text{eligible},g}}.
\]

Response rate thường áp dụng cho khảo sát hoặc lời mời tham gia; denominator có thể là số người đủ điều kiện được mời. Không gọi mọi tỷ lệ ghi nhận event là response rate.

Nếu không có một denominator độc lập đáng tin cậy cho target population, không thể khẳng định coverage chính xác. Khi đó, ghi rõ coverage chỉ được đo so với frame hiện có và frame có thể thiếu đối tượng.

### 2.4. Xác định nhóm so sánh có ý nghĩa

Nhóm có thể được định nghĩa theo:
- Market/địa bàn vận hành.
- App version hoặc kênh.
- Thiết bị hoặc loại kết nối.
- Cohort thời gian.
- Loại dịch vụ.
- Nhóm khách mới/quay lại nếu metric và policy cho phép.

Không tạo nhóm chỉ vì dữ liệu có sẵn. Tránh suy luận thuộc tính nhạy cảm từ địa chỉ, ngôn ngữ, hành vi hoặc proxy. Khi cần đánh giá thuộc tính được bảo vệ, làm việc với data owner, privacy/legal và reviewer phù hợp để xác định mục đích, quyền và cách đo.

## 3. Các chiều chất lượng dữ liệu cần kiểm tra

Chất lượng không phải một con số duy nhất. Một nhóm có completeness cao vẫn có thể có label accuracy thấp; một nhóm có dữ liệu chính xác nhưng đến muộn có thể không dùng được cho báo cáo realtime.

### 3.1. Tám chiều thường dùng

| Chiều | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| **Completeness** | Trường/outcome cần thiết có được ghi nhận không? | Tỷ lệ session có outcome event |
| **Validity** | Giá trị có đúng domain và quy tắc không? | Status nằm trong danh sách hợp lệ |
| **Accuracy** | Giá trị có phản ánh thực tế không? | Audit booking status với nguồn đối soát |
| **Uniqueness** | Có duplicate ở grain cần phân tích không? | Một canonical booking xuất hiện nhiều lần |
| **Consistency** | Định nghĩa có giống nhau giữa nguồn/nhóm không? | Status mapping giữa app version |
| **Timeliness** | Dữ liệu có đến đúng hạn và đủ maturity? | Tỷ lệ event đến sau 24 giờ |
| **Coverage** | Bao nhiêu đơn vị đủ điều kiện được quan sát? | Observed eligible sessions / total eligible sessions |
| **Lineage** | Có truy nguyên nguồn và transformation không? | Source version, pipeline, metric version |

Có thể bổ sung representativeness, label quality, linkage quality và stability theo nhiệm vụ.

### 3.2. Chất lượng theo nhóm phải dùng denominator phù hợp

Ví dụ:
- Outcome coverage = sessions có outcome quan sát / eligible sessions.
- Location completeness = sessions có market/location field hợp lệ / sessions có record cần field đó.
- Late-arrival share = units có event đến muộn hơn ngưỡng / units có event được quan sát.
- Label accuracy = nhãn đúng trong audit / tổng nhãn được audit.
- Duplicate rate = duplicate units / units theo định nghĩa dedup.

Không so sánh số lượng missing tuyệt đối giữa nhóm có quy mô khác nhau. Hãy báo cả numerator, denominator và rate.

### 3.3. Không gộp mọi chiều thành một quality score

Một composite score có thể che giấu vấn đề nghiêm trọng:
- North có coverage 90%, label accuracy 95%.
- South có coverage 60%, label accuracy 80%.
- Một trung bình có trọng số có thể tạo ra “quality 85%” nhưng không nói nhóm nào đang bị thiếu dữ liệu.

Báo từng chiều quan trọng theo nhóm. Nếu cần score phục vụ monitoring, công bố thành phần, trọng số, threshold, cách xử lý missing và lý do nghiệp vụ; không dùng score tổng để thay thế điều tra.

### 3.4. Chất lượng có thể khác nhau ở nhiều tầng

Kiểm tra theo:
- Nhóm đối tượng.
- Source/app version.
- Device/network.
- Market/timezone.
- Thời điểm triển khai instrumentation.
- Pipeline và warehouse partition.
- Metric/model version.
- Người nhập liệu hoặc quy trình vận hành nếu hợp pháp và phù hợp.

Một chênh lệch gắn với market có thể thực chất do một app version chỉ được triển khai ở market đó. Hãy tìm tầng hệ thống trước khi quy kết cho người dùng hoặc vận hành.

## 4. Những cơ chế tạo ra chênh lệch giữa các nhóm

### 4.1. Undercoverage

Một số đơn vị thuộc target population không có trong sampling frame hoặc không thể được quan sát.

Ví dụ:
- Khách đặt qua tổng đài không có trong bảng app session.
- Market có kết nối yếu làm event không gửi lên.
- App version cũ không ghi nhận event mới.
- Khu vực offline không có dữ liệu realtime.

Hậu quả: sample có thể đại diện cho người dùng có khả năng được tracking tốt hơn.

### 4.2. Nonresponse và voluntary participation

Người được mời khảo sát nhưng không trả lời có thể khác người trả lời. Người chủ động bật location sharing có thể khác người từ chối. Nếu sự tham gia liên quan đến outcome, tỷ lệ trên nhóm tham gia không tự đại diện toàn bộ.

Cần so sánh đặc điểm có sẵn của respondents và nonrespondents ở mức được phép, kiểm tra lý do không phản hồi và cân nhắc weighting/sensitivity analysis. Không suy đoán lý do cá nhân từ việc không phản hồi.

### 4.3. Survivorship bias

Nếu chỉ phân tích người đã hoàn tất booking, ta bỏ qua người rời hành trình trước khi xác nhận. Nếu chỉ đánh giá xe còn hoạt động, ta bỏ xe đã ngừng cung cấp vì trải nghiệm kém hoặc vận hành khó khăn.

Luôn hỏi: “Những đơn vị nào đã biến mất khỏi bảng và vì sao?”

### 4.4. Selection bias và collider bias

Selection bias xảy ra khi việc được đưa vào sample liên quan đến cả yếu tố phân tích và outcome. Collider bias là trường hợp điều kiện hóa trên một biến chịu ảnh hưởng của hai biến khác, có thể tạo ra mối liên hệ giả.

Ví dụ: chỉ phân tích các booking đã được xác nhận. Xác nhận có thể chịu ảnh hưởng của cả khả năng cung cấp xe và mức độ sẵn sàng của khách. Điều kiện hóa trên confirmed booking có thể tạo ra liên hệ giữa hai yếu tố ngay cả khi chúng độc lập trong population.

Vì vậy, chọn sample theo trạng thái downstream có thể làm thay đổi mối quan hệ cần đo. Vẽ causal diagram hoặc xác định estimand trước khi lọc.

### 4.5. Measurement bias

Các nhóm có thể được đo khác nhau:
- Event được phát ra ở thời điểm khác.
- Status mapping khác giữa app versions.
- Nhân viên ghi lý do hủy theo taxonomy khác nhau.
- Cùng một câu hỏi khảo sát được dịch không tương đương.
- Thiết bị hoặc mạng khiến một số event bị mất.
- Một nhóm có nhiều sự kiện ngoài hệ thống.

Measurement bias có thể làm khác biệt quan sát được dù hành vi thật giống nhau.

### 4.6. Label bias

Nhãn dùng làm ground truth có thể sai hoặc không đồng nhất:
- Fraud label dựa vào kết quả điều tra chỉ thực hiện cho một số nhóm.
- Cancellation reason do nhân viên chọn theo quy trình khác nhau.
- Support escalation phụ thuộc vào khả năng liên hệ support.
- Complaint label phản ánh ai có xu hướng gửi complaint, không chỉ mức độ vấn đề.

Nếu label quality khác nhau, so sánh model performance giữa nhóm có thể gây hiểu nhầm.

## 5. Missing data và outcome chưa quan sát

Missingness phải được xem như một phần của phân tích, không phải bước làm sạch có thể xử lý tùy ý.

### 5.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| True zero | Đã quan sát đầy đủ và số sự kiện thực sự bằng 0 | Có thể giữ giá trị 0 |
| Missing | Không có giá trị hoặc không ghi nhận | Không tự đổi thành 0 |
| Pending/censored | Chưa đủ cửa sổ quan sát | Chờ maturity hoặc xử lý như censored |
| Not applicable | Trường không áp dụng cho đơn vị | Tách khỏi denominator theo contract |
| Suppressed | Giá trị bị ẩn để bảo vệ disclosure | Không suy ngược hoặc tự điền |
| Invalid | Giá trị không đáp ứng domain/rule | Quarantine hoặc sửa theo rule đã duyệt |

### 5.2. Ba cơ chế missingness

**MCAR — Missing Completely At Random:** Khả năng thiếu không phụ thuộc dữ liệu quan sát hoặc không quan sát. Đây là giả định mạnh, hiếm khi có thể xác nhận chỉ từ dữ liệu.

**MAR — Missing At Random:** Sau khi điều kiện hóa trên biến quan sát được, missingness không còn phụ thuộc giá trị thiếu. Có thể dùng weighting hoặc imputation nếu mô hình missingness và biến giải thích phù hợp.

**MNAR — Missing Not At Random:** Khả năng thiếu còn phụ thuộc chính giá trị không quan sát hoặc yếu tố chưa quan sát. Ví dụ người gặp vấn đề nghiêm trọng có thể ít hoàn thành khảo sát; event mất nhiều hơn khi mạng yếu trong đúng nhóm có hành vi khác.

Không thể kết luận MAR chỉ vì đã thêm nhiều biến vào model. Cần domain reasoning và sensitivity analysis.

### 5.3. Đo missingness theo nhóm

Với mỗi nhóm, báo:
- Eligible units.
- Observed units.
- Missing units.
- Missing rate.
- Pending và not applicable riêng.
- Lý do missing nếu có và được phép phân tích.
- Thời điểm, source/app version và maturity.

Missing rate khác nhau là một tín hiệu cần điều tra. Nó không tự cho biết missingness là MCAR, MAR hay MNAR.

### 5.4. Bounds khi outcome bị thiếu

Nếu không biết outcome của các đơn vị missing, có thể tính worst-case bounds cho tỷ lệ nhị phân:

\[
Lower_g = \frac{PositiveObserved_g}{Eligible_g}
\]

\[
Upper_g = \frac{PositiveObserved_g + Missing_g}{Eligible_g}.
\]

Lower giả định tất cả outcome missing đều âm tính; upper giả định tất cả đều dương tính. Đây là khoảng giới hạn cực đoan, không phải confidence interval và thường rộng. Nó giúp thể hiện rằng kết luận có thể thay đổi nếu outcome missing khác với outcome observed.

### 5.5. Imputation cần giả định và kiểm tra

Có thể cân nhắc:
- Complete-case analysis khi giả định và giới hạn được nêu rõ.
- Single/multiple imputation khi phù hợp với cơ chế missingness và mô hình.
- Inverse probability weighting.
- Pattern-mixture hoặc delta-adjustment cho MNAR sensitivity.
- Bounds và scenario analysis khi không thể nhận diện outcome.

Không impute chỉ để làm bảng không còn NULL. Báo rõ số đơn vị được impute, biến dùng, giả định và độ nhạy của kết luận.

## 6. Đo lường và nhãn có nhất quán giữa các nhóm không?

Ngay cả khi coverage bằng nhau, định nghĩa và quy trình đo vẫn có thể không tương đương.

### 6.1. Measurement invariance

Một khái niệm như “trải nghiệm tốt”, “ý định đặt thuê” hoặc “mức độ tin cậy” cần được đo tương đương giữa nhóm. Nếu câu hỏi khảo sát được dịch khác nghĩa hoặc một market dùng thang điểm khác, so sánh mean có thể không hợp lệ.

Kiểm tra:
- Nội dung và bản dịch câu hỏi.
- Response scale và cách trình bày.
- Điều kiện hiển thị câu hỏi.
- Thứ tự câu hỏi và survey mode.
- Tỷ lệ bỏ qua từng câu.
- Reliability/validity của thang đo.
- Differential item functioning khi phù hợp.

Không coi một cột có cùng tên là cùng một phép đo.

### 6.2. Audit label

Một audit label nên:
1. Xác định population và sampling frame của audit.
2. Lấy mẫu độc lập hoặc phân tầng theo nhóm cần kiểm tra.
3. Dùng reviewer và rubric nhất quán.
4. Blind reviewer với thông tin không cần thiết nếu phù hợp.
5. Đo agreement và adjudicate bất đồng.
6. Báo sample size và uncertainty theo nhóm.
7. Lưu version rubric và thời điểm audit.

Nếu nhóm có ít mẫu audit, khoảng tin cậy rộng; không xếp hạng chỉ từ vài chục trường hợp.

### 6.3. Inter-rater agreement

Khi nhiều người gán nhãn, tỷ lệ đồng thuận thô có thể hữu ích nhưng chưa điều chỉnh agreement ngẫu nhiên. Có thể cân nhắc Cohen's kappa cho hai reviewer và nominal categories, weighted kappa cho thứ bậc, hoặc Krippendorff's alpha trong thiết kế phù hợp.

Không dùng một chỉ số agreement mà không kiểm tra prevalence, class imbalance, missing ratings và thiết kế mẫu. Một kappa thấp có thể xuất hiện khi prevalence rất lệch dù agreement thô cao.

### 6.4. Data drift và definition drift

Phân biệt:
- **Data drift:** Phân phối input thay đổi.
- **Label drift:** Tỷ lệ hoặc định nghĩa outcome thay đổi.
- **Concept drift:** Quan hệ giữa feature và outcome thay đổi.
- **Instrumentation drift:** Cách event được ghi nhận thay đổi.
- **Definition drift:** Metric contract hoặc status mapping thay đổi.

Ghi version và ngày thay đổi để không nối các kỳ không tương thích thành một trend duy nhất.

## 7. So sánh kết quả giữa các nhóm một cách đúng đắn

### 7.1. Báo cả numerator và denominator

Ví dụ:
- North: 900/9.000 observed sessions = 10%.
- South: 900/6.000 observed sessions = 15%.

Chỉ báo 10% và 15% không cho biết hai nhóm có cùng coverage, cùng outcome maturity hoặc cùng quy tắc ghi nhận hay không.

### 7.2. So sánh absolute và relative difference

Absolute difference:

\[
RD = p_B - p_A.
\]

Relative ratio:

\[
RR = \frac{p_B}{p_A}.
\]

Với 10% và 15%:
- RD = +5 điểm phần trăm.
- RR = 1,5, tức tỷ lệ quan sát ở B cao hơn 50% tương đối so với A.

Hai cách diễn đạt trả lời câu hỏi khác nhau. Relative ratio có thể phóng đại cảm nhận khi baseline rất nhỏ; luôn kèm absolute rates và denominator.

### 7.3. Dùng uncertainty và sample size

Với tỷ lệ, cân nhắc Wilson interval hoặc phương pháp phù hợp hơn Wald khi sample nhỏ hoặc tỷ lệ gần 0/1. Với chênh lệch hai tỷ lệ, dùng phương pháp phù hợp thiết kế và báo cả khoảng tin cậy. Nếu dữ liệu cluster theo market, household hoặc user, không giả định mọi quan sát độc lập.

Đừng nói “không có khác biệt” chỉ vì p-value lớn. Có thể dữ liệu thiếu precision. Ngược lại, p-value nhỏ không chứng minh khác biệt quan trọng về nghiệp vụ hoặc nguyên nhân.

### 7.4. Multiple comparisons và subgroup discovery

Khi thử nhiều nhóm, nhiều metric và nhiều khoảng thời gian, xác suất tìm thấy một chênh lệch ngẫu nhiên tăng lên.

- Pre-specify nhóm và outcome chính nếu có thể.
- Ghi rõ phân tích exploratory.
- Điều chỉnh multiple testing hoặc dùng hierarchical model khi phù hợp.
- Báo toàn bộ nhóm quan trọng, không cherry-pick nhóm thuận lợi.
- Không công bố nhóm nhỏ nếu policy disclosure không cho phép.
- Xác nhận phát hiện ở kỳ hoặc sample độc lập khi cần.

### 7.5. Simpson's paradox và composition

Một chênh lệch tổng thể có thể đảo chiều khi phân tầng theo biến liên quan. Ví dụ, North có nhiều booking ở nhóm fee LOW, South có nhiều booking ở nhóm fee HIGH; nếu cancellation rate khác nhau theo fee band, tỷ lệ gộp có thể phản ánh composition thay vì khác biệt trong từng fee band.

Hãy:
- So sánh tỷ lệ trong các strata phù hợp.
- Kiểm tra mix và denominator.
- Xác định estimand: so sánh population thực tế hay standardized population.
- Không chọn cách gộp chỉ vì nó tạo kết quả mong muốn.

### 7.6. Không biến chênh lệch thành nhãn về con người

Tránh phát biểu “khách South kém chất lượng” hoặc “nhân viên nhóm B làm sai nhiều hơn” khi dữ liệu có thể bị ảnh hưởng bởi coverage, nguồn, workload, quy trình hoặc điều kiện khác. Mô tả đúng điều được đo và kiểm tra cơ chế tạo ra chênh lệch.

## 8. Thiết kế sample để cải thiện tính đại diện

### 8.1. Lấy mẫu phân tầng

Chia population thành strata có ý nghĩa trước khi chọn mẫu, ví dụ market × channel hoặc app version × cohort. Lấy mẫu trong từng tầng để bảo đảm các nhóm cần phân tích đều được quan sát.

Ưu điểm:
- Bảo đảm nhóm nhỏ có đủ quan sát cho phân tích.
- Hỗ trợ ước lượng theo từng nhóm.
- Có thể tăng precision nếu strata đồng nhất nội bộ.

Lưu ý: sample phân tầng có thể không có tỷ lệ nhóm giống population. Khi tính overall estimate, cần dùng weights phù hợp.

### 8.2. Oversampling nhóm ít quan sát

Có thể lấy nhiều mẫu hơn ở nhóm hiếm hoặc nhóm có coverage thấp để audit quality. Đây không phải lý do để thay đổi denominator population.

Nếu oversample một nhóm:
- Lưu xác suất chọn mẫu hoặc sampling fraction.
- Ghi rõ thiết kế.
- Dùng trọng số khi ước lượng population-level metrics.
- Tách mục đích audit chất lượng khỏi mục đích ước lượng KPI.
- Không dùng sample audit đã oversample như dữ liệu tự nhiên.

### 8.3. Weighting và post-stratification

Nếu biết tỷ trọng population theo nhóm, có thể tính trọng số:

\[
w_g = \frac{PopulationShare_g}{SampleShare_g}.
\]

Ước lượng overall theo nhóm:

\[
\hat p_{weighted} = \sum_g PopulationShare_g \times \hat p_g.
\]

Phương pháp này giả định trong mỗi nhóm, observed sample đủ đại diện cho phần không quan sát sau khi điều kiện hóa trên các biến dùng để phân tầng/weighting. Nếu missingness còn phụ thuộc outcome chưa quan sát, weighting không tự sửa MNAR.

### 8.4. Effective sample size

Trọng số quá chênh lệch có thể làm giảm lượng thông tin hữu hiệu. Một chẩn đoán thường dùng:

\[
n_{eff} = \frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Nếu n_eff thấp hơn nhiều so với số dòng thực, estimate có thể thiếu precision. Báo weight distribution, maximum weight và n_eff; cân nhắc trimming chỉ khi có rationale, rồi báo sensitivity.

### 8.5. Calibration và raking

Có thể điều chỉnh weights để khớp các tổng population đã biết theo một số biến như market, channel hoặc cohort. Cần:
- Biến calibration có chất lượng và được phép dùng.
- Có overlap đủ giữa sample và population.
- Tránh cells quá nhỏ.
- Kiểm tra weights cực đoan.
- Báo các margin khớp và margin không khớp.
- Không giả định khớp vài margin sẽ loại bỏ mọi bias.

Nếu một nhóm hoàn toàn không xuất hiện trong sample, không thể tạo thông tin từ weighting đơn thuần. Cần bổ sung nguồn, thiết kế lấy mẫu mới hoặc giới hạn population kết luận.

## 9. Sensitivity analysis khi chất lượng dữ liệu khác nhau

Khi không thể xác định đầy đủ cơ chế missingness hoặc measurement error, sensitivity analysis giúp xem kết luận thay đổi ra sao dưới các giả định khác nhau.

### 9.1. Các kịch bản cần thử

- Outcome missing ở nhóm A có tỷ lệ dương thấp hơn observed 5 điểm phần trăm.
- Outcome missing ở nhóm B có tỷ lệ dương cao hơn observed 10 điểm phần trăm.
- Một phần label ở nhóm có audit accuracy thấp bị phân loại sai.
- Event đến muộn được bổ sung sau snapshot.
- Loại một app version có tracking lỗi.
- Dùng weighting theo market/channel thay vì sample share thô.
- Chuyển metric definition từ event-level sang canonical-session-level.

Ghi rõ kịch bản nào có căn cứ từ audit và kịch bản nào chỉ là stress test giả định.

### 9.2. Tách sampling uncertainty và data-quality uncertainty

Confidence interval thông thường có thể phản ánh sampling uncertainty theo mô hình, nhưng không tự bao gồm:
- Missingness MNAR.
- Measurement bias.
- Label error.
- Frame undercoverage.
- Sai lệch do join hoặc dedup.
- Definition drift.

Đừng dùng một CI hẹp để tạo cảm giác chắc chắn nếu các sai lệch hệ thống chưa được đánh giá.

### 9.3. Khi nào không thể kết luận?

Dừng so sánh hoặc giới hạn kết luận khi:
- Không biết denominator population.
- Một nhóm không có coverage đủ để ước lượng.
- Metric definition khác nhau giữa nhóm.
- Outcome chưa mature.
- Label quality không đạt ngưỡng đã phê duyệt.
- Sai lệch có thể đảo chiều kết luận và không có dữ liệu để đánh giá.
- Nhóm quá nhỏ để báo cáo an toàn hoặc đủ precision.
- Nguồn không thể truy nguyên.

Có thể báo “chưa đủ bằng chứng” cùng kế hoạch cải thiện data quality. Không ép ra một thứ hạng khi dữ liệu chưa hỗ trợ.

## 10. Quy trình đánh giá tính đại diện và chất lượng theo nhóm

### Bước 1 — Chốt câu hỏi và estimand

Viết population, đơn vị, outcome, thời gian, nhóm so sánh và quyết định. Ghi rõ liệu cần mô tả từng nhóm hay standardized overall estimate.

### Bước 2 — Lập bản đồ nguồn và frame

Xác định nguồn nào chứa eligible population, nguồn nào ghi outcome, các phiên bản tracking và nhóm có thể bị thiếu. Xác minh denominator độc lập nếu có thể.

### Bước 3 — Định nghĩa quality metrics

Chọn chiều cần thiết: coverage, completeness, validity, timeliness, accuracy, uniqueness, label quality và lineage. Viết numerator/denominator cho từng quality metric.

### Bước 4 — Lập profile theo nhóm

Tính count, rate, missing, late, invalid và audit results. Báo cả numerator/denominator. Không chỉ tạo một quality score tổng.

### Bước 5 — Điều tra chênh lệch

Phân tầng theo app version, channel, time, source và quy trình. Xem log thay đổi instrumentation, mapping và pipeline. Phân biệt lỗi kỹ thuật với hành vi thực.

### Bước 6 — Chọn phương pháp xử lý

Tùy cơ chế:
- Sửa nguồn/tracking nếu có lỗi.
- Chờ maturity nếu outcome pending.
- Lấy mẫu/audit bổ sung nếu label quality chưa rõ.
- Weighting/imputation nếu assumptions phù hợp.
- Sensitivity/bounds nếu MNAR không thể loại trừ.
- Thu hẹp population hoặc dừng kết luận nếu thiếu dữ liệu.

### Bước 7 — Kiểm tra uncertainty và harm

Đánh giá sample size, confidence intervals, multiple testing, subgroup coverage, proxy risk và tác động downstream. Không công bố chênh lệch nhóm nhỏ trái policy.

### Bước 8 — Báo cáo và theo dõi

Nêu kết quả, giới hạn, nhóm thiếu coverage, owner, action, thời hạn và điều kiện đánh giá lại. Theo dõi chất lượng sau khi thay đổi tracking hoặc quy trình.

## 11. Ví dụ thực hành: North và South có tỷ lệ qualified request khác nhau không?

*Case giả định độc lập. Tất cả số liệu dưới đây được tạo cho bài học, không phải dữ liệu sản xuất.*

### 11.1. Bối cảnh và định nghĩa

Một nhóm muốn so sánh tỷ lệ session tạo qualified request trong bảy ngày giữa hai market group. Eligible population được xác định từ một bảng frame đã được kiểm tra; mỗi đơn vị là một unique eligible session. Outcome chỉ được xem là quan sát được khi event pipeline đã nhận event hoặc đã xác nhận không có event sau khi cửa sổ theo dõi và độ trễ ingestion hoàn tất.

### 11.2. Profile theo nhóm

| Chỉ số | North | South |
| --- | ---: | ---: |
| Eligible sessions | 10.000 | 10.000 |
| Sessions có outcome quan sát | 9.000 | 6.000 |
| Sessions có qualified request trong observed set | 900 | 900 |
| Sessions thiếu outcome | 1.000 | 4.000 |
| Location field hợp lệ trong observed set | 8.550 | 4.800 |
| Events đến muộn hơn 24 giờ | 180 | 600 |
| Labels đúng trong audit | 475/500 | 400/500 |

Giả định audit labels là sample ngẫu nhiên độc lập 500 đơn vị mỗi nhóm, cùng rubric và cùng reviewer process. Đây là giả định học tập cần xác minh trong dự án thật.

### 11.3. Các tỷ lệ chất lượng

**Outcome coverage**

- North: 9.000 / 10.000 = 90%.
- South: 6.000 / 10.000 = 60%.

**Observed conversion**

- North: 900 / 9.000 = 10%.
- South: 900 / 6.000 = 15%.

**Location completeness trong observed set**

- North: 8.550 / 9.000 = 95%.
- South: 4.800 / 6.000 = 80%.

**Late-arrival share trong observed set**

- North: 180 / 9.000 = 2%.
- South: 600 / 6.000 = 10%.

**Label audit accuracy**

- North: 475 / 500 = 95%.
- South: 400 / 500 = 80%.

Chênh lệch label accuracy là 15 điểm phần trăm trong audit giả định. Với 500 mẫu mỗi nhóm, sai số chuẩn xấp xỉ của difference là:

\[
SE = \sqrt{\frac{0,95(0,05)}{500}+\frac{0,80(0,20)}{500}}
\approx 0,0204.
\]

Khoảng tin cậy Wald 95% xấp xỉ cho chênh lệch 15 điểm phần trăm là 11,0 đến 19,0 điểm phần trăm. Trong thực tế nên cân nhắc Wilson hoặc phương pháp phù hợp với thiết kế audit và class distribution.

### 11.4. Worst-case bounds cho outcome missing

North có 1.000 session missing:
- Lower bound: 900 / 10.000 = 9%.
- Upper bound: (900 + 1.000) / 10.000 = 19%.

South có 4.000 session missing:
- Lower bound: 900 / 10.000 = 9%.
- Upper bound: (900 + 4.000) / 10.000 = 49%.

Các bounds này giả định cực đoan: tất cả outcome missing đều âm tính cho lower bound hoặc đều dương tính cho upper bound. Chúng không phải ước lượng kỳ vọng hoặc confidence interval.

Với South trừ North, khoảng chênh lệch cực đoan có thể từ 9% − 19% = −10 điểm phần trăm đến 49% − 9% = +40 điểm phần trăm. Dấu của chênh lệch chưa được xác định khi không có giả định về missing outcomes.

### 11.5. Kết luận đúng

Có thể nói:
- Observed conversion là 10% ở North và 15% ở South.
- Outcome coverage thấp hơn đáng kể ở South.
- Location completeness và label audit accuracy cũng thấp hơn ở South.
- Chênh lệch observed rate có thể bị ảnh hưởng bởi selection và measurement differences.

Chưa thể nói:
- South thực sự có conversion cao hơn North 5 điểm phần trăm trong toàn bộ eligible population.
- Người dùng South có hành vi tốt/xấu hơn.
- Thiếu outcome có thể coi là không chuyển đổi.
- Một nguyên nhân cụ thể đã gây ra chênh lệch.

### 11.6. Hành động tiếp theo

1. Data Engineering kiểm tra event delivery, app version, ingestion lag và coverage theo market/device.
2. Analyst kiểm tra outcome maturity, canonical session key, duplicate và metric contract.
3. Data owner xác minh frame eligible có bao gồm các kênh ngoài app không.
4. Reviewer audit thêm label ở South bằng cùng rubric và quy trình.
5. Chỉ so sánh lại khi coverage và measurement được cải thiện hoặc đã có phương pháp xử lý missingness được phê duyệt.
6. Không dùng kết quả hiện tại để xếp hạng market hoặc thay đổi điều kiện giao dịch.

## 12. SQL: profile coverage và chất lượng theo nhóm

Ví dụ dưới đây truy vấn một safe aggregate view trong warehouse được phê duyệt. Các trường khóa ở cấp dòng đã được xử lý trong môi trường nội bộ; output chỉ chứa aggregate. Tên bảng/cột là placeholder học tập.

~~~sql
-- Example over an approved, pre-aggregated quality view.
-- Grain: market_group x cohort_week.
SELECT
    market_group,
    SUM(eligible_sessions) AS eligible_sessions,
    SUM(outcome_observed_sessions) AS observed_sessions,
    SUM(qualified_request_sessions) AS qualified_sessions,
    SUM(location_complete_sessions) AS location_complete_sessions,
    SUM(late_over_24h_sessions) AS late_sessions,
    SUM(audited_labels) AS audited_labels,
    SUM(correct_labels) AS correct_labels,

    SUM(outcome_observed_sessions)::numeric
      / NULLIF(SUM(eligible_sessions), 0) AS outcome_coverage,

    SUM(qualified_request_sessions)::numeric
      / NULLIF(SUM(outcome_observed_sessions), 0)
      AS observed_conversion,

    SUM(location_complete_sessions)::numeric
      / NULLIF(SUM(outcome_observed_sessions), 0)
      AS location_completeness,

    SUM(late_over_24h_sessions)::numeric
      / NULLIF(SUM(outcome_observed_sessions), 0)
      AS late_arrival_share,

    SUM(correct_labels)::numeric
      / NULLIF(SUM(audited_labels), 0) AS label_audit_accuracy

FROM analytics.v_group_quality_weekly
WHERE cohort_week >= DATE '2026-10-05'
  AND cohort_week < DATE '2026-11-02'
  AND source_status = 'COMPLETE'
GROUP BY market_group
ORDER BY market_group;
~~~

Trước khi dùng:
- Xác minh grain của view là market × cohort week và các tuần không chồng lấn.
- Xác minh numerator/denominator có cùng population và maturity.
- Không cộng distinct counts qua các tuần nếu cùng một entity có thể xuất hiện ở nhiều tuần.
- Nếu cùng session xuất hiện nhiều tuần, cần định nghĩa cohort assignment hoặc dedup trước khi aggregate.
- Kiểm tra suppression, rare groups và khả năng differencing trước khi chia sẻ output.

## 13. Python: tính coverage, observed rate và bounds

Ví dụ dùng aggregate synthetic của case. Code không đọc dữ liệu thật.

~~~python
import pandas as pd

quality = pd.DataFrame([
    {
        "group": "North",
        "eligible": 10_000,
        "observed": 9_000,
        "positive": 900,
        "location_complete": 8_550,
        "late_24h": 180,
        "audit_n": 500,
        "audit_correct": 475,
    },
    {
        "group": "South",
        "eligible": 10_000,
        "observed": 6_000,
        "positive": 900,
        "location_complete": 4_800,
        "late_24h": 600,
        "audit_n": 500,
        "audit_correct": 400,
    },
])

assert (quality["observed"] <= quality["eligible"]).all()
assert (quality["positive"] <= quality["observed"]).all()
assert (quality["location_complete"] <= quality["observed"]).all()
assert (quality["late_24h"] <= quality["observed"]).all()
assert (quality["audit_correct"] <= quality["audit_n"]).all()

quality["missing"] = quality["eligible"] - quality["observed"]
quality["coverage"] = quality["observed"] / quality["eligible"]
quality["observed_rate"] = quality["positive"] / quality["observed"]
quality["location_completeness"] = (
    quality["location_complete"] / quality["observed"]
)
quality["late_share"] = quality["late_24h"] / quality["observed"]
quality["label_accuracy"] = (
    quality["audit_correct"] / quality["audit_n"]
)

# Worst-case bounds: missing outcomes are all negative or all positive.
quality["rate_lower_bound"] = quality["positive"] / quality["eligible"]
quality["rate_upper_bound"] = (
    quality["positive"] + quality["missing"]
) / quality["eligible"]

columns = [
    "group", "eligible", "observed", "missing", "coverage",
    "observed_rate", "location_completeness", "late_share",
    "label_accuracy", "rate_lower_bound", "rate_upper_bound",
]
print(quality[columns].to_string(index=False))
~~~

Không diễn giải bounds như khoảng tin cậy. Chúng thể hiện mức độ không xác định do outcome missing theo hai kịch bản cực đoan.

## 14. R base: profile chất lượng và bounds

~~~r
quality <- data.frame(
  group=c("North","South"),
  eligible=c(10000,10000),
  observed=c(9000,6000),
  positive=c(900,900),
  location_complete=c(8550,4800),
  late_24h=c(180,600),
  audit_n=c(500,500),
  audit_correct=c(475,400),
  stringsAsFactors=FALSE
)

stopifnot(
  all(quality$observed <= quality$eligible),
  all(quality$positive <= quality$observed),
  all(quality$location_complete <= quality$observed),
  all(quality$late_24h <= quality$observed),
  all(quality$audit_correct <= quality$audit_n)
)

quality$missing <- quality$eligible - quality$observed
quality$coverage <- quality$observed / quality$eligible
quality$observed_rate <- quality$positive / quality$observed
quality$location_completeness <-
  quality$location_complete / quality$observed
quality$late_share <- quality$late_24h / quality$observed
quality$label_accuracy <- quality$audit_correct / quality$audit_n

quality$rate_lower_bound <- quality$positive / quality$eligible
quality$rate_upper_bound <-
  (quality$positive + quality$missing) / quality$eligible

print(quality)
~~~

Khi đưa code vào production, thêm schema validation, source freshness, metric version, privacy/disclosure checks và logging. Không export identifiers chỉ để tính các tỷ lệ trên.

## 15. Bài tập độc lập: đánh giá tính đại diện theo kênh

*Case này độc lập với North/South ở phần 11. Số liệu hoàn toàn giả định.*

Một nhóm muốn ước lượng tỷ lệ eligible sessions tạo qualified request trong một kỳ. Frame population đáng tin cậy cho biết:

| Channel | Eligible sessions | Observed outcome | Qualified requests trong observed |
| --- | ---: | ---: | ---: |
| Mobile | 8.000 | 5.600 | 560 |
| Web | 2.000 | 1.800 | 270 |

Giả định:
- Một session chỉ thuộc một channel.
- Eligible frame bao phủ đúng population mục tiêu.
- Outcome quan sát được đã mature.
- Không có duplicate giữa hai nhóm.
- Tỷ lệ observed trong từng channel được dùng làm ước lượng cho phần missing chỉ dưới giả định MAR trong channel; cần kiểm tra sensitivity nếu giả định này không vững.

### Câu hỏi

1. Tính outcome coverage của Mobile và Web.
2. Tính observed conversion rate của từng channel.
3. Tính observed pooled conversion rate trên 7.400 sessions.
4. Tính tỷ trọng Mobile/Web trong target population và trong observed sample.
5. Tính weighted population estimate dùng target population shares.
6. Vì sao weighted estimate khác observed pooled rate?
7. Tính worst-case bounds riêng cho Mobile và Web.
8. Có thể kết luận channel gây ra conversion difference không?
9. Nêu hai nguyên nhân hệ thống có thể làm coverage khác nhau.
10. Đề xuất ba bước kiểm tra tiếp theo trước khi dùng kết quả để phân bổ ngân sách.
11. Nếu không có eligible population frame, phần nào trong phép tính không còn xác định được?
12. Viết một đoạn kết luận cho Product, có số liệu, giả định và giới hạn.

## 16. Lời giải gợi ý

### 16.1. Coverage và observed rates

Mobile:

\[
Coverage_M = \frac{5.600}{8.000}=70\%.
\]

\[
Rate_M = \frac{560}{5.600}=10\%.
\]

Web:

\[
Coverage_W = \frac{1.800}{2.000}=90\%.
\]

\[
Rate_W = \frac{270}{1.800}=15\%.
\]

### 16.2. Observed pooled rate

\[
Rate_{observed} =
\frac{560+270}{5.600+1.800}
=\frac{830}{7.400}
\approx 11,22\%.
\]

Tỷ trọng population:
- Mobile: 8.000 / 10.000 = 80%.
- Web: 2.000 / 10.000 = 20%.

Tỷ trọng observed sample:
- Mobile: 5.600 / 7.400 ≈ 75,68%.
- Web: 1.800 / 7.400 ≈ 24,32%.

Observed sample có tỷ trọng Web cao hơn population vì coverage của Web cao hơn.

### 16.3. Weighted estimate

Dùng target population shares:

\[
\hat p_{weighted}
=0,80(0,10)+0,20(0,15)
=\boxed{11,00\%}.
\]

Weighted estimate thấp hơn observed pooled rate khoảng 0,22 điểm phần trăm vì observed sample over-represents Web, nhóm có observed rate cao hơn.

Đây chỉ là ước lượng có điều kiện theo giả định rằng observed sessions đại diện cho missing sessions trong từng channel. Weighting sửa khác biệt composition đã biết, không tự sửa MNAR.

### 16.4. Worst-case bounds

Mobile có 2.400 missing:
- Lower: 560 / 8.000 = 7%.
- Upper: (560 + 2.400) / 8.000 = 37%.

Web có 200 missing:
- Lower: 270 / 2.000 = 13,5%.
- Upper: (270 + 200) / 2.000 = 23,5%.

Bounds rất rộng, đặc biệt ở Mobile do coverage thấp. Chúng cho thấy observed rate 10% chưa đủ xác định population rate nếu không có giả định hoặc dữ liệu bổ sung.

### 16.5. Diễn giải và hành động

Không thể kết luận channel gây ra conversion difference. Chênh lệch có thể đến từ user mix, campaign, thiết bị, app version, latency, tracking, source coverage hoặc các yếu tố khác.

Bước tiếp theo:
1. Data Engineering kiểm tra event delivery, app version, network và ingestion lag theo channel.
2. Analyst xác minh eligible frame, maturity, session dedup và metric definition.
3. Lấy audit sample ở Mobile và Web để kiểm tra outcome capture; chạy sensitivity theo missingness.
4. Chỉ dùng weighted estimate khi giả định, weights và uncertainty được ghi rõ.
5. Không phân bổ ngân sách chỉ từ observed rates nếu data quality gap chưa được giải quyết.

Kết luận mẫu:

> “Trong observed sample, conversion là 10% ở Mobile (560/5.600) và 15% ở Web (270/1.800). Tuy nhiên, outcome coverage khác nhau: 70% ở Mobile và 90% ở Web; vì vậy observed pooled rate 11,22% phản ánh composition của sample hơn là population mix. Nếu giả định observed sessions đại diện cho missing sessions trong từng channel, weighted estimate theo population shares là 11,00%, nhưng worst-case bounds còn rộng. Cần kiểm tra tracking và missingness theo channel trước khi dùng kết quả để thay đổi ngân sách.”

## 17. Checklist trước khi so sánh dữ liệu giữa các nhóm

### A. Population và thiết kế

- [ ] Target population được mô tả bằng đối tượng, thời gian và điều kiện eligibility.
- [ ] Đơn vị phân tích và grain rõ ràng.
- [ ] Sampling frame và nguồn denominator được xác minh.
- [ ] Inclusion/exclusion áp dụng nhất quán.
- [ ] Outcome window và maturity giống nhau.
- [ ] Nhóm được định nghĩa phù hợp với câu hỏi và policy.
- [ ] Không suy đoán thuộc tính nhạy cảm từ proxy.
- [ ] Ghi rõ sample được quan sát và nhóm không có coverage.

### B. Chất lượng theo nhóm

- [ ] Coverage có numerator/denominator rõ.
- [ ] Completeness, validity, accuracy và uniqueness được kiểm tra.
- [ ] Timeliness, late-arriving và pending được tách riêng.
- [ ] Label quality được audit bằng rubric nhất quán.
- [ ] Source/app version và metric definition không bị trộn.
- [ ] Missing, zero, not applicable và suppressed không bị đánh đồng.
- [ ] Có profile theo group, source, channel và time khi cần.
- [ ] Không thay nhiều chiều chất lượng bằng một score tổng.

### C. Phương pháp và uncertainty

- [ ] Selection, nonresponse, survivorship và collider risks được xem xét.
- [ ] Measurement/label bias được đánh giá.
- [ ] Denominator khớp với estimand.
- [ ] Có sample size, uncertainty và multiple-comparison caveat.
- [ ] Weighting dùng population shares và giả định được ghi rõ.
- [ ] Effective sample size/weight extremes được kiểm tra khi dùng weights.
- [ ] MNAR sensitivity hoặc bounds được xem xét khi cần.
- [ ] Simpson's paradox và composition effects được kiểm tra.
- [ ] Không diễn giải chênh lệch mô tả thành quan hệ nhân quả.

### D. Trách nhiệm và quyết định

- [ ] Data owner, metric owner và reviewer được xác định.
- [ ] Disclosure và privacy review phù hợp trước khi chia sẻ.
- [ ] Không dùng kết quả thiếu coverage để xếp hạng hoặc gây bất lợi cho nhóm.
- [ ] Cảnh báo và giới hạn xuất hiện cạnh kết luận.
- [ ] Có hành động sửa nguồn/tracking, owner và thời hạn.
- [ ] Có điều kiện dừng hoặc đánh giá lại khi quality gap còn lớn.
- [ ] Mục đích sử dụng kết quả không mở rộng ngoài approval.

## Ghi nhớ

Một chênh lệch giữa các nhóm chỉ có ý nghĩa khi biết **nhóm nào thuộc population, ai được quan sát, outcome được đo ra sao và chất lượng có tương đương không**. Coverage, completeness, label accuracy và timeliness cần được đo riêng theo nhóm; denominator và đơn vị phải khớp với metric contract.

Weighting và imputation có thể hữu ích nhưng luôn dựa trên assumptions. Khi missingness có thể phụ thuộc outcome chưa quan sát, hãy dùng bounds và sensitivity analysis thay vì giả vờ có một estimate chính xác. Khi tracking hoặc nhãn khác nhau, ưu tiên sửa hệ thống đo lường trước khi diễn giải thành khác biệt hành vi.

Trong **DATA_ANALYTICS**, đánh giá tính đại diện và chất lượng dữ liệu là một phần của trách nhiệm phân tích. Nếu không biết population, không thể đo coverage; nếu không hiểu missingness và measurement, không thể diễn giải chênh lệch nhóm một cách đáng tin. Hãy báo rõ điều dữ liệu cho phép kết luận, điều còn chưa biết và bước cần làm để cải thiện bằng chứng.

