# Thiết kế negative sampling và hạn chế thiên lệch của dữ liệu tương tác

Trong hệ gợi ý, dữ liệu thường được tạo từ hành vi quan sát được như click, xem, nghe, thêm giỏ hàng, mua hoặc đánh giá. Một tương tác đã xảy ra thường là tín hiệu tích cực, nhưng một sản phẩm không xuất hiện trong lịch sử không có nghĩa người dùng không thích sản phẩm đó. Người dùng có thể chưa từng nhìn thấy sản phẩm, sản phẩm chưa được phân phối, hoặc họ chưa có cơ hội tương tác.

Vì vậy, huấn luyện mô hình từ implicit feedback cần một cách tạo ví dụ âm (negative sampling) có chủ đích. Cách lấy mẫu ảnh hưởng trực tiếp đến bài toán mà mô hình học, thứ hạng sản phẩm, độ phổ biến của item và mức độ thiên lệch trong hệ thống.

Bài học thuộc chương **Hệ gợi ý** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào thiết kế negative sampling, hiểu đúng dữ liệu tương tác và giảm thiên lệch do exposure, popularity, position và selection.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt explicit feedback và implicit feedback.
2. Giải thích vì sao không tương tác không đồng nghĩa với không thích.
3. Xác định mục tiêu và phân phối lấy mẫu âm cho từng bài toán gợi ý.
4. So sánh uniform, popularity-based, hard, in-batch và time-aware negative sampling.
5. Nhận diện false negatives và ảnh hưởng của negative sampling ratio.
6. Hiểu negative sampling làm thay đổi mục tiêu tối ưu và calibration như thế nào.
7. Nhận diện exposure bias, position bias, popularity bias, selection bias và feedback loops.
8. Dùng propensity weighting, randomized exposure và các cách lấy mẫu có kiểm soát khi phù hợp.
9. Thiết kế train/validation/test theo thời gian và tránh leakage.
10. Đánh giá cả ranking quality, coverage, diversity và mức độ thiên lệch.

## 2. Dữ liệu tương tác trong hệ gợi ý

### 2.1. Explicit feedback

Explicit feedback là phản hồi người dùng cung cấp trực tiếp:

- Rating 1–5 sao.
- Like/dislike.
- Thích/không thích một nội dung.
- Đánh giá hoặc phản hồi có cấu trúc.

Nếu người dùng đánh giá 1 sao, đây có thể là tín hiệu âm trực tiếp. Nếu người dùng đánh giá 5 sao, đây là tín hiệu dương trực tiếp. Tuy nhiên, ngay cả explicit feedback cũng có thể thiên lệch vì chỉ một phần người dùng chủ động đánh giá.

### 2.2. Implicit feedback

Implicit feedback được suy ra từ hành vi:

- Click vào sản phẩm.
- Xem trang hoặc video.
- Nghe một bài hát.
- Thêm sản phẩm vào giỏ hàng.
- Mua hàng hoặc đăng ký.
- Tìm kiếm, lưu hoặc chia sẻ nội dung.

Hành vi có thể có cường độ khác nhau. Một lượt click thường yếu hơn một giao dịch mua; thời gian xem dài có thể là tín hiệu quan tâm nhưng cũng có thể do nội dung phát tự động.

### 2.3. Tương tác quan sát được không phải sở thích đầy đủ

Giả sử người dùng u chưa click sản phẩm i. Có nhiều khả năng:

- Người dùng chưa từng được hiển thị sản phẩm.
- Sản phẩm xuất hiện ở vị trí ít được chú ý.
- Người dùng đã thấy nhưng không quan tâm.
- Người dùng muốn xem sau.
- Sản phẩm không còn hàng hoặc không phù hợp tại thời điểm đó.
- Log bị thiếu hoặc sự kiện không được ghi nhận.

Do đó:

\[
\text{Không có tương tác}\ne\text{Không thích}.
\]

Đây là khác biệt quan trọng nhất giữa implicit feedback và nhãn âm có xác nhận.

### 2.4. Biểu diễn ma trận tương tác

Với U người dùng và I item, ma trận tương tác nhị phân:

\[
r_{ui}=
\begin{cases}
1,&\text{nếu ghi nhận tương tác dương giữa u và i},\\
0,&\text{nếu chưa ghi nhận tương tác}.
\end{cases}
\]

Giá trị 0 trong ma trận implicit feedback thường có nghĩa là **chưa quan sát thấy**, không nhất thiết là negative đã được xác minh.

Ma trận thường rất thưa: mỗi người dùng chỉ tương tác với một phần nhỏ trong toàn bộ item. Negative sampling tạo một tập con các cặp chưa quan sát để mô hình có thể học và tối ưu hiệu quả hơn.

## 3. Cơ chế sinh dữ liệu và nguồn thiên lệch

### 3.1. Tách exposure khỏi preference

Một tương tác chỉ có thể được ghi nhận nếu người dùng có cơ hội tiếp xúc với item. Có thể mô hình hóa đơn giản:

\[
O_{ui}=E_{ui}\cdot C_{ui},
\]

trong đó:

- \(E_{ui}=1\): người dùng u được hiển thị item i.
- \(C_{ui}=1\): người dùng tương tác sau khi được hiển thị.
- \(O_{ui}=1\): tương tác được ghi nhận.

Khi \(E_{ui}=0\), ta không quan sát được \(C_{ui}\). Không thể kết luận người dùng sẽ click hay không nếu item được hiển thị.

### 3.2. Phân rã xác suất tương tác

Một biểu diễn trực quan:

\[
P(O_{ui}=1\mid u,i)
=P(E_{ui}=1\mid u,i)
\cdot P(C_{ui}=1\mid E_{ui}=1,u,i).
\]

Tỷ lệ tương tác quan sát được chịu ảnh hưởng của cả cơ chế phân phối item và sở thích sau khi tiếp xúc. Nếu chỉ học từ \(O_{ui}\), mô hình có thể học lại chính sách hiển thị cũ cùng với sở thích.

### 3.3. Exposure bias

Exposure bias xuất hiện khi người dùng chỉ có cơ hội tương tác với item được hệ thống đưa ra. Item không được hiển thị sẽ ít có cơ hội tạo tương tác, dù người dùng có thể thích nó.

Ví dụ: một hệ thống chỉ đề xuất sản phẩm phổ biến. Sản phẩm mới ít được hiển thị, ít có click và tiếp tục bị xếp thấp vì thiếu tương tác. Dữ liệu huấn luyện phản ánh chính sách phân phối cũ.

### 3.4. Position bias

Vị trí hiển thị ảnh hưởng xác suất được click. Item ở đầu danh sách thường được chú ý nhiều hơn item ở cuối, ngay cả khi mức độ phù hợp tương tự.

Nếu mô hình coi click là preference thuần túy, nó có thể gán lợi thế cho item từng được đặt ở vị trí cao. Khi dùng click logs, cần lưu vị trí, bối cảnh và chính sách ranking đã tạo ra exposure.

### 3.5. Popularity bias

Item phổ biến thường có nhiều tương tác hơn, vì:

- Nhiều người biết đến item.
- Hệ thống thường xuyên hiển thị item.
- Item có nhiều lượt tương tác cũ nên tiếp tục được đề xuất.
- Item mới hoặc niche có ít cơ hội được quan sát.

Mô hình học từ tương tác thô có thể ưu tiên item phổ biến và làm giảm cơ hội khám phá item ít phổ biến nhưng phù hợp với một nhóm người dùng.

### 3.6. Selection bias

Dữ liệu tương tác được chọn bởi chính hệ thống hiển thị, hành vi người dùng và quy trình ghi log. Nếu chỉ lưu các item được click, ta không biết đầy đủ tập item đã được hiển thị nhưng không được click.

Nếu chỉ thu thập nhãn từ những trường hợp được đội vận hành xem xét, dữ liệu còn có thiên lệch lựa chọn theo chính sách kiểm tra.

### 3.7. Feedback loop

Một vòng lặp phổ biến:

1. Mô hình ưu tiên item phổ biến.
2. Item phổ biến được hiển thị nhiều hơn.
3. Item đó nhận thêm tương tác.
4. Dữ liệu mới khiến mô hình tin item đó còn tốt hơn.
5. Item ít phổ biến càng ít cơ hội được khám phá.

Vòng lặp có thể làm giảm diversity, coverage và cơ hội cho item mới. Negative sampling không tự giải quyết được vòng lặp nếu dữ liệu exposure và chính sách hiển thị vẫn thiên lệch.

## 4. Negative sampling giải quyết vấn đề gì?

### 4.1. Tạo cặp so sánh để học

Với mỗi người dùng u:

- Positive item \(i^+\): item có tương tác dương được ghi nhận.
- Candidate negative \(i^-\): item chưa có tương tác dương được chọn để làm đối tượng so sánh.

Trong huấn luyện, mô hình học điểm của positive cao hơn negative hoặc dự đoán xác suất tương tác cao hơn cho positive.

### 4.2. Không phải gán nhãn âm chắc chắn

Một negative được lấy từ các item chưa quan sát là **sampled negative** hoặc unlabeled-as-negative trong mục tiêu huấn luyện. Nó không nhất thiết là item người dùng đã thấy và chủ động từ chối.

Khi viết báo cáo, nên phân biệt:

- Explicit negative: phản hồi âm được ghi nhận trực tiếp.
- Exposed non-click: đã hiển thị nhưng không click trong một cửa sổ quan sát xác định.
- Unobserved item: chưa có tương tác được ghi nhận; exposure có thể không biết.
- Sampled negative: mẫu từ tập ứng viên chưa quan sát, được dùng như negative proxy cho mục tiêu huấn luyện.

### 4.3. Vì sao không dùng toàn bộ cặp chưa tương tác?

Nếu có hàng triệu item và mỗi user chỉ tương tác với vài item, số cặp chưa quan sát rất lớn. Tạo tất cả cặp có thể:

- Tốn bộ nhớ và chi phí huấn luyện.
- Làm số negative áp đảo positive.
- Đưa vào rất nhiều item không có cơ hội được hiển thị.
- Làm mục tiêu học bị chi phối bởi những cặp dễ và ít thông tin.

Negative sampling chọn một tập con có kiểm soát để tối ưu chi phí và tạo tín hiệu huấn luyện phù hợp hơn.

### 4.4. Negative sampling là một phần của định nghĩa bài toán

Phân phối lấy mẫu âm quyết định những item nào mô hình thường phải phân biệt với positive. Uniform negative trả lời một câu hỏi khác với hard negative hoặc popularity negative.

Vì vậy, cần ghi lại:

- Tập candidate item.
- Quy tắc loại trừ positive.
- Phân phối lấy mẫu.
- Số negative trên mỗi positive.
- Có lấy mẫu có hoàn lại hay không.
- Thời điểm tính popularity và lịch sử tương tác.
- Cách xử lý false negatives và item mới.

## 5. Các chiến lược negative sampling

Không có một phân phối negative sampling tốt nhất cho mọi hệ gợi ý. Lựa chọn phụ thuộc mục tiêu sản phẩm, độ phổ biến item, quy mô catalog, mức độ tin cậy của exposure logs và cách đánh giá.

### 5.1. Uniform negative sampling

Chọn ngẫu nhiên item từ catalog chưa nằm trong positive history của user:

\[
q(i^-\mid u)=
\frac{1}{|\mathcal I\setminus\mathcal I_u^+|},
\]

trong đó \(\mathcal I_u^+\) là tập item có tương tác dương đã biết của user u trong phạm vi dữ liệu huấn luyện.

Ưu điểm:

- Dễ triển khai và tái lập.
- Bao phủ rộng catalog.
- Ít ưu tiên item chỉ vì phổ biến.
- Phù hợp làm baseline.

Hạn chế:

- Phần lớn negative có thể quá dễ, mô hình nhanh phân biệt được mà không học được thứ hạng tinh tế.
- Có thể lấy item người dùng chưa từng được hiển thị.
- Item rất hiếm có thể được lấy với tỷ lệ cao so với exposure thực tế.

### 5.2. Popularity-based negative sampling

Lấy mẫu item theo mức độ phổ biến:

\[
q(i)\propto f_i^\alpha,
\]

trong đó \(f_i\) là tần suất tương tác hoặc exposure của item và \(\alpha\) điều khiển độ lệch:

- \(\alpha=0\): uniform trên tập ứng viên.
- \(\alpha=1\): tỷ lệ thuận với tần suất.
- \(0<\alpha<1\): làm phẳng phân phối popularity.

Lấy negative phổ biến có thể tạo đối thủ khó hơn vì các item này thường có nhiều tương tác và điểm mô hình cao. Tuy nhiên, popularity không đồng nghĩa item đã được user tiếp xúc hoặc không thích. Cách lấy mẫu này có thể làm tăng false negatives.

Nên tính \(f_i\) chỉ từ dữ liệu train tại thời điểm tương ứng; không dùng popularity của tương lai để lấy negative cho quá khứ.

### 5.3. Hard negative sampling

Hard negatives là các item mô hình hiện tại chấm điểm cao nhưng user chưa có tương tác dương được ghi nhận.

Quy trình:

1. Dùng mô hình hiện tại xếp hạng candidate items.
2. Loại các positive đã biết.
3. Lấy một số item có score cao trong phần còn lại.
4. Huấn luyện để positive của user xếp cao hơn các item đó.

Ưu điểm:

- Tập trung vào các trường hợp mô hình dễ nhầm.
- Tăng tín hiệu học ở vùng ranh giới.
- Có thể cải thiện ranking khi negative dễ không còn hữu ích.

Rủi ro:

- Item được chấm cao có thể thực sự phù hợp nhưng chưa được quan sát.
- Mô hình có thể tự củng cố sai lầm của chính nó.
- Hard negative quá khó hoặc là false negative làm gradient nhiễu.

### 5.4. Semi-hard negative

Semi-hard negative có điểm tương đối cao nhưng không phải những item cực khó hoặc gần như chắc chắn là positive. Có thể chọn trong một khoảng thứ hạng hoặc score:

\[
t_{\mathrm{low}} < s(u,i^-) < t_{\mathrm{high}}.
\]

Cách này nhằm giữ tín hiệu phân biệt mà giảm nguy cơ lấy những item có khả năng là false negative cao nhất. Khoảng score phải được hiệu chỉnh theo mô hình và dữ liệu, không có ngưỡng chung.

### 5.5. In-batch negatives

Trong một mini-batch gồm các cặp user–positive item, positive item của user khác có thể được dùng làm negative candidate cho user hiện tại.

Ví dụ batch:

\[
(u_1,i_1^+),\ (u_2,i_2^+),\ (u_3,i_3^+).
\]

Khi tính loss cho \(u_1\), các item \(i_2^+\) và \(i_3^+\) có thể là negative candidates.

Ưu điểm:

- Tận dụng batch, giảm chi phí lấy mẫu riêng.
- Tạo nhiều negative cho mỗi bước cập nhật.
- Phù hợp với contrastive learning và two-tower retrieval.

Hạn chế:

- \(i_2^+\) có thể cũng là item user \(u_1\) thích nhưng chưa tương tác.
- Batch có nhiều item phổ biến có thể làm phân phối negative lệch.
- Cần xử lý positive trùng hoặc nhiều tương tác của cùng user trong batch.

Có thể dùng mask để loại những cặp user–item đã biết là positive khỏi negative matrix.

### 5.6. Exposure-aware negative sampling

Nếu hệ thống lưu impression logs, có thể lấy negative từ các item đã được hiển thị nhưng không có tương tác trong một cửa sổ thời gian.

Đây là tín hiệu đáng tin cậy hơn unobserved item vì user đã có cơ hội tiếp xúc. Tuy nhiên, non-click vẫn không chứng minh dislike:

- Vị trí hiển thị có thể quá thấp.
- Người dùng chưa chú ý tới item.
- Item được hiển thị sai thời điểm.
- Impression có thể không thực sự nằm trong viewport.

Nên lưu vị trí, thời gian hiển thị, thiết bị và bối cảnh để có thể điều chỉnh position/exposure bias.

### 5.7. Context-aware và availability-aware sampling

Negative candidate phải có khả năng xuất hiện trong bối cảnh mục tiêu:

- Sản phẩm phải còn hàng tại thời điểm tương tác.
- Nội dung phải được phát hành và có quyền truy cập.
- Dịch vụ phải hoạt động tại khu vực người dùng.
- Sự kiện phải chưa kết thúc.

Lấy một item không thể mua tại thời điểm đó làm negative có thể dạy mô hình một ranh giới không có ý nghĩa.

### 5.8. Time-aware negative sampling

Với tương tác theo thời gian, candidate negative tại thời điểm t nên được xác định từ catalog và thông tin có sẵn ở thời điểm t:

\[
\mathcal N_u(t)=
\mathcal I(t)\setminus\mathcal I_u^+(t),
\]

trong đó \(\mathcal I(t)\) là catalog khả dụng tại t và \(\mathcal I_u^+(t)\) là các positive đã biết trước hoặc tại t.

Không dùng tương tác tương lai để tạo feature hoặc quyết định negative trong train nếu mục tiêu là mô phỏng hệ thống tại thời điểm t. Điều này có thể khiến một item user mua sau đó bị lấy làm negative ở quá khứ; đây là false negative không thể loại bỏ hoàn toàn nếu không dùng thông tin tương lai. Có thể giảm rủi ro bằng cách dùng exposure logs, cửa sổ quan sát hợp lý hoặc giữ các tương tác chưa rõ trạng thái ở dạng unlabeled.

### 5.9. Mixed negative sampling

Có thể trộn nhiều phân phối:

\[
q(i\mid u)=
\lambda_1q_{\mathrm{uniform}}(i\mid u)
+\lambda_2q_{\mathrm{pop}}(i)
+\lambda_3q_{\mathrm{hard}}(i\mid u),
\]

với:

\[
\lambda_j\ge0,\qquad
\sum_j\lambda_j=1.
\]

Ví dụ, một phần negative lấy uniform để giữ độ bao phủ, một phần lấy theo popularity để tạo đối thủ thực tế hơn, và một phần hard negative để cải thiện phân biệt ở vùng khó.

Tỷ trọng cần được tuning trên validation theo mục tiêu ranking và kiểm tra false negative rate nếu có nhãn xác minh.

### 5.10. So sánh các chiến lược

| Chiến lược | Phân phối/nguồn | Điểm mạnh | Rủi ro chính |
| --- | --- | --- | --- |
| Uniform | Đều trên item chưa tương tác | Đơn giản, bao phủ catalog | Nhiều negative dễ và chưa từng exposure |
| Popularity | Tỷ lệ theo tần suất item | Tạo negative cạnh tranh hơn | Tăng false negatives và popularity bias |
| Hard | Top score từ mô hình hiện tại | Tập trung vùng mô hình nhầm | Tự củng cố lỗi, chọn nhầm positive tiềm ẩn |
| Semi-hard | Vùng score trung gian | Cân bằng độ khó | Cần hiệu chỉnh khoảng score |
| In-batch | Positive item của user khác | Hiệu quả tính toán | False negatives giữa user, batch popularity |
| Exposure-aware | Impression không click | Có bằng chứng đã tiếp xúc | Position bias và attention vẫn còn |
| Context/time-aware | Item hợp lệ ở bối cảnh/thời điểm | Candidate thực tế hơn | Cần log và catalog lịch sử chính xác |
| Mixed | Kết hợp nhiều nguồn | Cân bằng độ bao phủ và độ khó | Nhiều tham số, khó diễn giải hơn |

## 6. False negatives và cách giảm rủi ro

### 6.1. False negative là gì?

False negative trong negative sampling là một item được lấy làm negative nhưng thực tế người dùng có thể thích hoặc sẽ tương tác nếu có cơ hội.

Ví dụ:

- Người dùng mua một cuốn sách nhưng chưa từng click vào trang sản phẩm trước đó.
- Người dùng nghe một bài hát nhiều lần ở ứng dụng khác.
- Item mới phù hợp nhưng chưa được hệ thống hiển thị.
- Người dùng chỉ mua một sản phẩm trong nhiều lựa chọn phù hợp.

Nếu mô hình bị phạt vì xếp item đó cao, tín hiệu huấn luyện mâu thuẫn với sở thích tiềm ẩn.

### 6.2. False negatives làm sai mục tiêu như thế nào?

Với pairwise ranking, mục tiêu muốn:

\[
s(u,i^+)>s(u,i^-).
\]

Nếu \(i^-\) thực sự là item phù hợp, mô hình bị yêu cầu hạ điểm một lựa chọn tốt. Nhiều false negatives có thể:

- Làm giảm recall ở nhóm item niche.
- Khiến mô hình ưu tiên item phổ biến hoặc dễ phân biệt.
- Làm embedding user/item bị kéo theo hướng không mong muốn.
- Tạo bất ổn khi dùng hard negatives.

### 6.3. Loại trừ positive đã biết

Tối thiểu, sampler nên loại các item có positive interaction đã biết trong tập train của user.

Với nhiều loại sự kiện, cần định nghĩa rõ loại nào được xem là positive:

- Purchase có thể là positive mạnh.
- Add-to-cart là positive trung gian.
- Click có thể là positive yếu.
- Hide/dislike có thể là explicit negative nếu event có ý nghĩa rõ.

Không gộp mọi event thành một nhãn nhị phân nếu cường độ và ý nghĩa của chúng khác nhau.

### 6.4. Multi-positive masking

Nếu một user có nhiều positive item, khi lấy in-batch negatives cần mask toàn bộ positive đã biết của user đó, không chỉ positive nằm trong cặp hiện tại.

Nếu không, một positive khác của cùng user có thể bị dùng làm negative và tạo gradient đối nghịch.

### 6.5. Downweight thay vì gán âm cứng

Với item có trạng thái không chắc chắn:

- Bỏ qua khỏi negative pool.
- Gán trọng số loss thấp hơn.
- Dùng soft label nếu có căn cứ.
- Chờ đủ cửa sổ quan sát trước khi xác định trạng thái.
- Dùng impression/attention signal để phân biệt chưa thấy và đã thấy nhưng không tương tác.

Không tự động gán mọi item chưa tương tác thành negative có độ tin cậy như nhau.

### 6.6. Không dùng tương lai để loại false negative một cách vô thức

Giả sử train kết thúc ở ngày T và user tương tác với item i vào ngày T+10. Khi huấn luyện tại T, hệ thống chưa biết tương tác tương lai đó. Nếu dùng toàn bộ lịch sử đến T+10 để loại i khỏi negative pool của mẫu ở ngày T, ta đã dùng thông tin tương lai trong quá trình tạo dữ liệu train.

Điều đó có thể chấp nhận trong một benchmark offline có quy tắc đặc biệt, nhưng không còn mô phỏng chính xác quy trình triển khai theo thời gian. Cần chọn và ghi rõ một trong hai mục tiêu:

- **Point-in-time training:** chỉ dùng thông tin có sẵn tại thời điểm tạo mẫu.
- **Retrospective benchmark construction:** dùng nhãn tương lai để xác định candidate/negative cho mục đích đánh giá hồi cứu, nhưng không tuyên bố đây là quy trình train online thực tế.

Với hệ thống dự báo tương lai, ưu tiên point-in-time training và chấp nhận rằng một phần unlabeled sample có thể là false negative.

## 7. Negative sampling ratio và phân phối lấy mẫu

### 7.1. Số negative trên mỗi positive

Một mẫu huấn luyện có thể ghép một positive với \(m\) negative:

\[
(u,i^+,i_1^-,\ldots,i_m^-).
\]

Các tỷ lệ thường được thử như 1:1, 1:4, 1:10 hoặc lớn hơn, nhưng không có tỷ lệ tối ưu chung.

Khi tăng m:

- Có nhiều cặp so sánh hơn cho mỗi positive.
- Chi phí tính toán và bộ nhớ tăng.
- Mô hình có thể nhận nhiều negative dễ, làm loãng tín hiệu.
- Nếu negative pool nhiễm false negatives, số mẫu sai cũng tăng.

Nên theo dõi validation ranking metric, độ ổn định và chi phí thay vì mặc định càng nhiều negative càng tốt.

### 7.2. Lấy mẫu có hoàn lại và không hoàn lại

**Có hoàn lại (with replacement):**

- Một item có thể được lấy nhiều lần.
- Dễ lấy mẫu từ phân phối q.
- Có thể tạo duplicate negative trong cùng một batch.

**Không hoàn lại (without replacement):**

- Mỗi item chỉ xuất hiện một lần trong một lần lấy mẫu.
- Giảm duplicate trong batch.
- Có thể không đủ candidate khi catalog nhỏ hoặc user có lịch sử tương tác dài.

Nếu lấy mẫu theo popularity, xác suất biên của từng item trong trường hợp không hoàn lại không còn đơn giản như lấy mẫu độc lập. Cần biết sampler thực tế khi dùng importance correction.

### 7.3. Negative sampling distribution

Gọi \(q(i\mid u)\) là phân phối lấy negative cho user u. Phân phối có thể phụ thuộc:

- Item popularity.
- Exposure của user.
- Context, thời gian và availability.
- Điểm mô hình hiện tại.
- Nhóm item hoặc taxonomy.

Phải lưu lại hoặc có thể tái tạo q nếu cần phân tích loss, tái lập huấn luyện hoặc hiệu chỉnh sampling bias.

### 7.4. Importance correction

Khi lấy mẫu từ q khác phân phối mục tiêu, objective huấn luyện có thể nhấn mạnh những item được lấy thường xuyên hơn. Một số mục tiêu sampled-softmax hoặc noise-contrastive estimation dùng hiệu chỉnh theo xác suất lấy mẫu, chẳng hạn trừ log sampling probability khỏi logit của negative:

\[
\tilde s(u,i)=s(u,i)-\log q(i\mid u).
\]

Đây là dạng hiệu chỉnh thường gặp, nhưng công thức chính xác phụ thuộc loss, sampler, lấy mẫu có/không hoàn lại và số lần xuất hiện kỳ vọng. Không áp dụng máy móc cho mọi BPR hoặc pointwise BCE. Cần dùng đúng objective và derivation của thuật toán.

### 7.5. Negative sampling làm thay đổi calibration

Nếu huấn luyện pointwise classifier trên một tập được tạo với tỷ lệ positive/negative nhân tạo, mô hình học xác suất trong phân phối mẫu đã tạo. Xác suất đó không tự động bằng xác suất click trong traffic thật.

Ví dụ: dữ liệu thật có tỷ lệ positive rất nhỏ, nhưng training sampler tạo 1 positive và 4 negative cho mỗi user-positive. Prior của tập train đã khác xa prior trong hệ thống. Điểm số có thể hữu ích cho ranking nhưng không nên diễn giải trực tiếp thành xác suất tương tác thật nếu chưa hiệu chỉnh.

### 7.6. Chọn ratio và q theo mục tiêu

| Mục tiêu | Gợi ý thiết kế |
| --- | --- |
| Baseline đơn giản | Uniform negatives với một ratio nhỏ, ghi lại seed. |
| Ranking top đầu | Thử mixed hoặc semi-hard negatives; đánh giá top-K trên candidate set thực tế. |
| Retrieval catalog lớn | In-batch negatives hoặc sampled softmax để giảm chi phí. |
| Item phổ biến áp đảo | Thử phân phối popularity làm phẳng, theo dõi long-tail coverage. |
| Có impression logs | Dùng exposure-aware negatives và lưu vị trí/propensity. |
| Dữ liệu theo thời gian | Dùng catalog và lịch sử khả dụng tại thời điểm tạo mẫu. |

## 8. Negative sampling gắn với hàm loss

### 8.1. Pointwise binary cross-entropy

Mô hình tạo score \(s(u,i)\), sau sigmoid thành xác suất trên tập huấn luyện được lấy mẫu:

\[
\hat p(u,i)=\sigma(s(u,i)).
\]

Binary cross-entropy:

\[
\mathcal L_{\mathrm{BCE}}=
-y\log\hat p
-(1-y)\log(1-\hat p).
\]

Positive interaction có y=1; sampled negative thường được gán y=0. Cách này dễ dùng với classifier hoặc neural recommender, nhưng nhãn 0 vẫn chỉ là negative proxy nếu lấy từ unobserved items.

### 8.2. Pairwise ranking và BPR

Bayesian Personalized Ranking (BPR) tối ưu thứ tự tương đối giữa positive và negative:

\[
\boxed{
\mathcal L_{\mathrm{BPR}}=
-\sum_{(u,i^+,i^-)}
\log\sigma\left(
s(u,i^+)-s(u,i^-)
\right)
}.
\]

Mục tiêu là positive có score cao hơn negative. BPR đặc biệt gắn chặt với negative sampling vì mỗi bộ ba huấn luyện được tạo từ một positive và một negative được lấy mẫu.

Phân phối q quyết định mô hình thường phải thắng những loại negative nào. Nếu q thiên về item phổ biến, loss nhấn mạnh các so sánh với item phổ biến; nếu q thiên về hard negatives, loss tập trung vào item mô hình hiện tại dễ nhầm.

### 8.3. Sampled softmax

Trong retrieval nhiều item, full softmax trên toàn catalog có thể tốn kém:

\[
\mathcal L_{\mathrm{softmax}}=
-\log
\frac{\exp(s(u,i^+))}
{\sum_{j\in\mathcal I}\exp(s(u,j))}.
\]

Sampled softmax thay mẫu số toàn catalog bằng một tập candidate gồm positive và một số negative được lấy mẫu. Một số triển khai hiệu chỉnh logits theo q để giảm sai lệch do sampling.

Khi dùng sampled softmax, cần kiểm tra:

- q có được truyền đúng vào loss không.
- Có xử lý accidental hits (negative trùng positive) không.
- Negative được lấy có/không hoàn lại.
- Số lần xuất hiện kỳ vọng của mỗi candidate được tính thế nào.
- Loss đang xấp xỉ full softmax hay định nghĩa một objective riêng.

### 8.4. Contrastive learning và in-batch negatives

Trong dual encoder/two-tower, user và item được ánh xạ vào vector:

\[
s(u,i)=\frac{z_u^\top z_i}{\tau},
\]

với \(\tau\) là temperature. Positive được kéo gần nhau trong embedding, negative được đẩy xa.

In-batch negatives giúp tận dụng ma trận similarity giữa user và item trong batch. Tuy nhiên, nếu hai user có sở thích chồng lấn, positive của user này có thể là positive tiềm ẩn của user khác. Cần mask các positive đã biết và đánh giá tác động false negatives.

### 8.5. So sánh các objective

| Objective | Tín hiệu học | Vai trò của negative sampling | Đầu ra |
| --- | --- | --- | --- |
| Pointwise BCE | Dự đoán nhãn tương tác 0/1 | Tạo các ví dụ gán 0 | Logit/probability trên phân phối mẫu |
| BPR | Positive phải xếp trên negative | Tạo cặp so sánh | Ranking score |
| Sampled softmax | Positive cạnh tranh với candidate negatives | Xấp xỉ/định nghĩa mẫu số trên catalog | Phân phối score trên candidate set |
| Contrastive/in-batch | Positive gần, negative xa trong embedding | Dùng các item trong batch hoặc hard negatives | Similarity/embedding score |

Không nên so sánh trực tiếp giá trị loss giữa các objective khác nhau; chúng tối ưu mục tiêu và phân phối mẫu khác nhau.

## 9. Xây dựng negative sampler theo thời điểm

Một sampler thực tế cần tôn trọng catalog, lịch sử tương tác và thống kê popularity có sẵn tại thời điểm tạo mẫu. Hàm dưới đây minh họa popularity-based sampling không hoàn lại.

~~~python
from collections import defaultdict
import numpy as np


def sample_negative_items(
    user_id,
    catalog_asof_t,
    known_positive_asof_t,
    item_popularity_asof_t,
    n_negatives,
    alpha=0.75,
    rng=None,
):
    """Sample candidate negatives using only information available at time t."""
    if rng is None:
        rng = np.random.default_rng()

    known = known_positive_asof_t.get(user_id, set())
    candidates = [
        item_id
        for item_id in catalog_asof_t
        if item_id not in known
    ]

    if len(candidates) < n_negatives:
        raise ValueError("Not enough eligible items for negative sampling")

    counts = np.asarray(
        [item_popularity_asof_t.get(item_id, 0) for item_id in candidates],
        dtype=float,
    )
    weights = np.power(counts + 1.0, alpha)
    probabilities = weights / weights.sum()

    return rng.choice(
        np.asarray(candidates),
        size=n_negatives,
        replace=False,
        p=probabilities,
    )


# Ví dụ: các snapshot này chỉ chứa thông tin có trước thời điểm t.
known_positive_asof_t = defaultdict(set)
known_positive_asof_t["user_17"] = {"item_2", "item_8"}

catalog_asof_t = [
    "item_1", "item_2", "item_3", "item_4",
    "item_5", "item_6", "item_7", "item_8",
]
item_popularity_asof_t = {
    "item_1": 120,
    "item_2": 80,
    "item_3": 35,
    "item_4": 20,
    "item_5": 10,
    "item_6": 5,
    "item_7": 2,
    "item_8": 60,
}

rng = np.random.default_rng(42)
negatives = sample_negative_items(
    user_id="user_17",
    catalog_asof_t=catalog_asof_t,
    known_positive_asof_t=known_positive_asof_t,
    item_popularity_asof_t=item_popularity_asof_t,
    n_negatives=3,
    alpha=0.75,
    rng=rng,
)
print(negatives)
~~~

### 9.1. Đọc sampler

- known_positive_asof_t chỉ chứa positive đã biết tại thời điểm tạo mẫu.
- catalog_asof_t chỉ chứa item đã phát hành và có thể được phân phối tại thời điểm đó.
- item_popularity_asof_t được tính từ log có trước thời điểm đó.
- alpha=0 tạo phân phối uniform; alpha lớn hơn làm tăng xác suất lấy item phổ biến.
- replace=False tránh lặp item trong cùng một lần lấy mẫu.

Trong hệ thống thực, các snapshot phải được tạo đúng theo event time và availability. Ví dụ dùng string ID chỉ minh họa cấu trúc; dữ liệu thực có thể dùng integer IDs hoặc mapping đã được version hóa.

### 9.2. Vì sao sampler không loại tương tác tương lai?

Hàm chỉ loại positive đã biết tại thời điểm t. Một item user tương tác vào ngày sau có thể được lấy làm negative ở ngày t. Đây là false negative tiềm ẩn nhưng phản ánh đúng thông tin hệ thống biết tại thời điểm đó.

Nếu loại bỏ mọi positive trong toàn bộ tương lai, sampler dùng thông tin hindsight. Cách làm đó có thể phù hợp với một số benchmark hồi cứu, nhưng phải tách khỏi đánh giá point-in-time và không được dùng để mô tả quy trình online.

### 9.3. Mở rộng sang mixed sampling

Có thể chọn nguồn negative trước, rồi lấy item từ nguồn tương ứng:

~~~python
def choose_negative_source(rng, weights):
    sources = list(weights)
    probabilities = np.asarray([weights[name] for name in sources], dtype=float)
    probabilities = probabilities / probabilities.sum()
    return rng.choice(sources, p=probabilities)


source = choose_negative_source(
    rng,
    {
        "uniform": 0.5,
        "popularity": 0.3,
        "hard": 0.2,
    },
)
~~~

Ví dụ chỉ minh họa chọn nguồn; mỗi nguồn cần có candidate generator riêng và phải áp dụng cùng quy tắc loại positive, availability và point-in-time.

## 10. Ví dụ BPR loss với PyTorch

Giả sử mô hình đã tạo:

- pos_scores có shape [batch_size], là score của positive item.
- neg_scores có shape [batch_size, n_negatives], là score của các negative được lấy cho từng user.

BPR loss:

~~~python
import torch
import torch.nn.functional as F


def bpr_loss(pos_scores, neg_scores):
    pairwise_difference = pos_scores.unsqueeze(1) - neg_scores
    return -F.logsigmoid(pairwise_difference).mean()
~~~

Nếu score positive cao hơn score negative, hiệu số dương và loss nhỏ. Nếu negative có score cao hơn positive, loss tăng.

### 10.1. Regularization

Trong matrix factorization, có thể thêm regularization cho embedding của user và item để hạn chế norm quá lớn:

\[
\mathcal L=
\mathcal L_{\mathrm{BPR}}
+\lambda\left(
\|p_u\|_2^2+
\|q_{i^+}\|_2^2+
\|q_{i^-}\|_2^2
\right).
\]

Regularization được áp dụng cho các embedding liên quan tới batch theo cách triển khai cụ thể. Hệ số lambda cần được chọn trên validation.

### 10.2. Negative sampling thay đổi BPR objective

BPR không tối ưu mọi cặp positive–unobserved theo trọng số bằng nhau. Nó tối ưu kỳ vọng trên phân phối cặp được lấy:

\[
\mathbb E_{(u,i^+)\sim D^+,\ i^-\sim q(\cdot\mid u)}
\left[
-\log\sigma(s(u,i^+)-s(u,i^-))
\right].
\]

Đổi q là đổi các cặp mà mô hình được yêu cầu xếp hạng. Do đó, khi so sánh hai mô hình, phải ghi rõ negative sampler và số negative.

## 11. Hạn chế exposure bias và position bias

Negative sampling xử lý việc tạo candidate âm trong huấn luyện, nhưng không tự khôi phục những tương tác không thể quan sát. Muốn giảm exposure bias cần hiểu và ghi nhận chính sách phân phối item.

### 11.1. Ghi impression logs

Một impression record hữu ích nên có:

- User/session và item.
- Thời điểm hiển thị.
- Vị trí trong danh sách hoặc bề mặt hiển thị.
- Context: thiết bị, khu vực, truy vấn, trang hoặc phiên.
- Policy/model/ranking version tạo ra danh sách.
- Propensity hoặc xác suất item được hiển thị nếu có thể tính.
- Click, dwell time, add-to-cart, purchase và các event tiếp theo.

Không có impression logs, một item không được click có thể là chưa từng được hiển thị. Khi đó không thể phân biệt chắc chắn exposure failure với preference.

### 11.2. Randomized exposure và exploration

Một phần traffic có thể được dùng để thử nghiệm phân phối item có kiểm soát:

- Randomize một số vị trí hoặc candidate trong phạm vi an toàn.
- Thử hiển thị item mới cho nhóm người dùng phù hợp.
- Dùng interleaving hoặc A/B test để so sánh ranking policy.
- Lưu xác suất lựa chọn để có thể đánh giá counterfactual.

Exploration cần giới hạn theo rủi ro, quyền riêng tư, trải nghiệm và yêu cầu nghiệp vụ. Nếu không biết xác suất một item được chọn, việc sửa bias hồi cứu sẽ khó hơn.

### 11.3. Position bias

Một mô hình đơn giản:

\[
P(\text{click}\mid u,i,k)
\approx
P(\text{examine}\mid k)
\cdot
P(\text{relevant}\mid u,i),
\]

trong đó k là vị trí hiển thị. Đây là giả định đơn giản của position-based model; hành vi thực tế có thể phức tạp hơn.

Các cách giảm position bias:

- Thu thập vị trí và impression.
- Ước lượng examination propensity theo vị trí từ dữ liệu randomized hoặc thiết kế phù hợp.
- Dùng inverse propensity weighting khi đánh giá/học và các giả định được đáp ứng.
- Thử nghiệm vị trí ngẫu nhiên có kiểm soát.
- Đánh giá ranking trên dữ liệu có cơ chế exposure được ghi nhận.

Không coi mọi non-click ở vị trí cuối là negative tương đương non-click ở vị trí đầu.

### 11.4. Inverse propensity weighting (IPS)

Giả sử \(p_{ui}\) là xác suất user u được hiển thị item i dưới logging policy. Một trọng số inverse propensity:

\[
w_{ui}=\frac{1}{p_{ui}}.
\]

Ví dụ, một tương tác có xác suất được hiển thị thấp nhưng vẫn xảy ra có thể mang thông tin về các trường hợp hiếm; IPS tăng trọng số của nó để bù việc những trường hợp tương tự ít được quan sát.

Với mục tiêu đánh giá một policy mới \(\pi\) từ log của policy cũ \(\pi_0\), dạng IPS minh họa:

\[
\hat V_{\mathrm{IPS}}(\pi)=
\frac1N\sum_{t=1}^{N}
\frac{\pi(a_t\mid x_t)}
{\pi_0(a_t\mid x_t)}r_t,
\]

trong đó \(x_t\) là context, \(a_t\) là item/action đã được chọn và \(r_t\) là reward quan sát. Công thức chính xác phụ thuộc cách định nghĩa action, slate và reward.

### 11.5. Self-normalized IPS (SNIPS)

Trọng số IPS lớn có thể làm estimator có phương sai cao. Một dạng chuẩn hóa:

\[
\hat V_{\mathrm{SNIPS}}(\pi)=
\frac{
\sum_t w_t r_t
}{
\sum_t w_t
},
\qquad
w_t=\frac{\pi(a_t\mid x_t)}{\pi_0(a_t\mid x_t)}.
\]

SNIPS thường ổn định hơn về phương sai trong một số tình huống, nhưng có thể có bias hữu hạn mẫu. Cả IPS và SNIPS đều cần logging propensity đáng tin cậy và support overlap.

### 11.6. Clipping và các giả định

Nếu propensity rất nhỏ, trọng số \(1/p\) có thể rất lớn và làm estimator bất ổn. Có thể clipping:

\[
w_t^{\mathrm{clip}}=\min(w_t,w_{\max}).
\]

Clipping giảm variance nhưng tạo thêm bias. IPS cần:

- Propensity được ghi hoặc ước lượng đúng.
- Policy mới chỉ chọn action có support trong logging policy (positivity/overlap).
- Reward được ghi nhất quán.
- Không có confounder quan trọng bị bỏ sót trong cách ước lượng propensity.

Không dùng IPS như một phép sửa chữa tự động nếu dữ liệu không có thông tin exposure/propensity.

### 11.7. IPS trong huấn luyện và đánh giá là hai mục tiêu khác nhau

IPS có thể được dùng để reweight loss khi học từ logged feedback hoặc để ước lượng giá trị của policy mới. Công thức và giả định phụ thuộc mục tiêu cụ thể.

Không lấy một trọng số inverse propensity chung rồi áp dụng cho mọi negative sampling objective. Cần xác định xác suất nào được dùng:

- Xác suất được exposure.
- Xác suất được chọn vào log.
- Xác suất negative được sampler lấy.
- Xác suất action của logging policy.

Đây là các xác suất khác nhau và không thể thay thế tùy tiện cho nhau.

## 12. Hạn chế popularity bias và feedback loops

### 12.1. Đo popularity bias

Không chỉ đo accuracy hoặc NDCG. Nên theo dõi:

- Tỷ lệ recommendation thuộc top popular items.
- Phân phối exposure theo popularity bucket.
- Catalog coverage: tỷ lệ item được đề xuất.
- Long-tail exposure và long-tail interaction.
- Novelty hoặc self-information của item được đề xuất.
- Diversity trong danh sách và giữa người dùng.

Một mô hình có NDCG cao nhưng chỉ đề xuất vài item phổ biến có thể không phù hợp mục tiêu khám phá hoặc hỗ trợ nhà cung cấp nhỏ.

### 12.2. Reweighting và sampling

Có thể thử:

- Làm phẳng popularity distribution khi lấy negative.
- Reweight loss để tránh một số item chi phối.
- Tăng exposure có kiểm soát cho long-tail items.
- Thêm regularization hoặc objective đa mục tiêu.
- Giới hạn lặp item quá nhiều trong danh sách.

Những cách này có thể giảm thiên lệch nhưng cũng có thể làm giảm relevance hoặc tăng rủi ro đề xuất item kém phù hợp. Cần đánh giá trade-off.

### 12.3. Diversity và coverage

**Catalog coverage:**

\[
\operatorname{Coverage}=
\frac{\text{số item duy nhất được đề xuất}}
{\text{tổng số item có thể đề xuất}}.
\]

**Intra-list diversity** có thể được tính từ khoảng cách hoặc độ khác biệt trung bình giữa các item trong cùng danh sách:

\[
\operatorname{ILD}(L)=
\frac{2}{|L|(|L|-1)}
\sum_{i<j,\ i,j\in L}d(i,j).
\]

Định nghĩa d phải phù hợp domain, chẳng hạn khác biệt thể loại, nội dung hoặc embedding. Diversity cao không tự động tốt nếu danh sách mất liên quan.

### 12.4. Fairness giữa nhà cung cấp và nhóm người dùng

Trong marketplace hoặc nền tảng nội dung, exposure có thể tập trung vào một nhóm nhà cung cấp. Cần xem:

- Exposure share theo nhóm nhà cung cấp.
- Cơ hội hiển thị cho item mới.
- Relevance và coverage theo nhóm người dùng.
- Chênh lệch chất lượng đề xuất giữa các phân khúc.

Không nên chỉ cân bằng tổng exposure mà bỏ qua chất lượng. Fairness cần được định nghĩa theo mục tiêu sản phẩm và nhóm liên quan.

### 12.5. Vòng lặp phản hồi

Để theo dõi feedback loop:

1. Ghi model/ranking version cho từng impression.
2. Đo exposure và interaction theo cohort.
3. Theo dõi mức tập trung popularity theo thời gian.
4. Có exploration có kiểm soát để thu thập thông tin ngoài chính sách hiện tại.
5. Đánh giá offline bằng propensity-aware method nếu có giả định hợp lệ.
6. Xác nhận bằng A/B test hoặc thử nghiệm trực tuyến phù hợp.

## 13. Đánh giá recommender và ảnh hưởng của negative sampling

Metric offline phụ thuộc candidate set và cách tạo negative. Hai mô hình có thể đổi thứ hạng nếu candidate distribution thay đổi.

### 13.1. Sampled ranking evaluation

Một cách đánh giá phổ biến:

1. Giữ một hoặc một số positive item trong validation/test của user.
2. Lấy thêm một tập negative candidates.
3. Xếp hạng positive cùng các candidate negatives.
4. Tính Hit Rate@K, Recall@K, NDCG@K hoặc MRR.

Cách này tiết kiệm hơn xếp hạng toàn catalog, nhưng kết quả phụ thuộc:

- Số lượng negative được lấy.
- Phân phối q của negative.
- Quy tắc loại trừ lịch sử tương tác.
- Catalog và availability tại thời điểm đánh giá.

Nếu chỉ lấy 100 negative uniform, bài toán có thể dễ hơn nhiều so với xếp hạng hàng trăm nghìn item trong catalog.

### 13.2. Full-catalog ranking evaluation

Khi khả thi, xếp hạng toàn bộ item hợp lệ tại thời điểm dự đoán giúp đánh giá gần hơn với retrieval/ranking thực tế:

- Chỉ dùng item đã phát hành và có thể phân phối.
- Lọc item mà user đã tương tác trước đó nếu mục tiêu là khám phá item mới.
- Giữ positive trong giai đoạn test làm relevant items.
- Tính metric trên toàn candidate set hợp lệ.

Full-catalog evaluation tốn chi phí hơn nhưng ít phụ thuộc vào một negative sampler nhân tạo.

### 13.3. Sampled metrics không tương đương full-catalog metrics

Recall@K hoặc NDCG@K trên một positive cộng 100 negative không thể mặc định so sánh trực tiếp với metric trên toàn catalog. Tăng số negative hoặc đổi q có thể làm điểm giảm dù model không thay đổi.

Khi báo cáo sampled ranking:

- Ghi số negative trên mỗi user.
- Ghi phân phối sampling và seed.
- Ghi candidate filtering.
- Dùng cùng protocol cho các mô hình được so sánh.
- Không so sánh số liệu giữa các báo cáo có protocol khác nhau như thể chúng cùng thước đo.

### 13.4. Chọn negative cho evaluation

Negative evaluation thường có thể lấy uniform hoặc theo candidate distribution thực tế. Hard negatives có thể kiểm tra khả năng phân biệt các lựa chọn cạnh tranh, nhưng nếu chỉ dùng hard negatives, metric phản ánh một bài toán khó khác.

Không nên dùng cùng một tập negative đã được tuning để tối ưu mô hình rồi coi kết quả là đánh giá độc lập. Candidate protocol cần được khóa trước khi so sánh cuối.

### 13.5. Đánh giá theo thời gian

Với recommender, một quy trình chronological split thường hợp lý:

- Train: tương tác trước thời điểm \(T_0\).
- Validation: tương tác trong \([T_0,T_1)\).
- Test: tương tác trong \([T_1,T_2)\).

Tại mỗi thời điểm dự đoán, candidate item phải tồn tại và khả dụng. Feature user/item, popularity và lịch sử chỉ được tính từ dữ liệu đã có trước thời điểm đó.

### 13.6. Nhiều positive trong test

Nếu user có nhiều positive trong giai đoạn test, metric nên tính trên toàn bộ relevant items theo quy tắc đã định. Không chỉ giữ một positive tùy tiện nếu mục tiêu là đánh giá khả năng tìm nhiều item phù hợp.

Nếu một item có nhiều event, cần quy định event nào tạo relevance và cách gộp:

- Click.
- Add-to-cart.
- Purchase.
- Watch completion.
- Explicit rating.

Có thể dùng graded relevance cho các mức tương tác khác nhau thay vì gộp mọi event thành một positive nhị phân.

### 13.7. Metric ranking thường dùng

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Hit Rate@K | Có ít nhất một relevant item trong top K hay không | Hữu ích khi mỗi user có ít positive test. |
| Recall@K | Tỷ lệ relevant items được tìm thấy trong top K | Cần xác định tập relevant của từng user. |
| Precision@K | Tỷ lệ item trong top K là relevant | Nhạy với độ đầy đủ của nhãn. |
| NDCG@K | Đánh giá thứ hạng có discount theo vị trí | Hỗ trợ graded relevance. |
| MRR | Reciprocal rank của relevant item đầu tiên | Phù hợp khi kết quả đầu tiên quan trọng. |
| MAP | Trung bình precision tại các vị trí relevant | Phù hợp với nhiều relevant items. |
| Catalog coverage | Tỷ lệ catalog được đề xuất | Đo độ bao phủ, không đo relevance trực tiếp. |

Với implicit feedback, các metric dựa trên nhãn quan sát có thể đánh giá thấp item phù hợp nhưng chưa được exposure. Cần diễn giải metric cùng cơ chế thu thập dữ liệu.

## 14. Quy trình thực nghiệm khuyến nghị

Một quy trình có thể tái lập cần ghi rõ thời điểm, candidate pool, negative sampler và metric.

### 14.1. Xác định mục tiêu và sự kiện positive

Viết rõ:

- Đơn vị dự đoán: user-item, session-item hay context-item.
- Event nào được xem là positive.
- Có explicit negative hay chỉ unobserved.
- Prediction time và horizon.
- Catalog availability và điều kiện eligibility.

Không gộp click, purchase và dwell time thành cùng một tín hiệu nếu ý nghĩa khác nhau mà không có trọng số hoặc quy tắc rõ ràng.

### 14.2. Tạo split trước khi tạo negative

1. Chọn chronological/group split phù hợp.
2. Xác định train cutoff.
3. Tạo train interactions chỉ từ dữ liệu trước cutoff.
4. Tính positive history và popularity theo snapshot hợp lệ.
5. Tạo negative samples cho train bằng thông tin có sẵn.
6. Tạo validation/test candidate sets theo protocol đã khóa.

Không lấy mẫu negative trên toàn bộ log rồi mới chia train/test nếu việc lấy mẫu dùng thông tin tương lai.

### 14.3. Baseline và ablation

Nên so sánh:

- Popularity baseline.
- Uniform negative sampling.
- Popularity-based negative sampling.
- Mixed sampling.
- Hard/semi-hard sampling nếu có mô hình đủ ổn định.
- Exposure-aware training nếu có impression logs.

Giữ cố định model architecture, split và evaluation protocol khi so sánh sampler. Sau đó mới kiểm tra các tổ hợp model/sampler khác.

### 14.4. Theo dõi nhiều chiều

Ngoài ranking metrics, theo dõi:

- Catalog coverage.
- Long-tail exposure.
- Diversity và novelty.
- Phân phối recommendation theo popularity bucket.
- False negative audit trên một mẫu được xác minh.
- Số lượng cảnh báo/đề xuất có thể xử lý.
- Latency, throughput và chi phí retrieval.

### 14.5. Lưu cấu hình thực nghiệm

Mỗi run nên lưu:

- Train/validation/test cutoff và phiên bản dữ liệu.
- Định nghĩa positive event và cửa sổ thời gian.
- Catalog snapshot và eligibility rule.
- Negative sampler, q, ratio, replacement và random seed.
- Model architecture, loss và hyperparameters.
- Candidate set/evaluation protocol và metric.
- Logging policy/propensity nếu có.

Nếu không lưu sampler và candidate protocol, rất khó tái lập hoặc giải thích vì sao metric thay đổi.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi mọi item không tương tác là dislike | Tạo nhãn âm sai vì user có thể chưa thấy item. | Phân biệt unobserved, exposed non-click và explicit negative. |
| Chỉ lấy uniform negatives | Phần lớn negative có thể quá dễ, ít giống candidate thực tế. | Thử popularity, semi-hard hoặc mixed sampling có kiểm soát. |
| Chỉ lấy hard negatives | Tăng false negatives và củng cố lỗi của mô hình hiện tại. | Trộn uniform/semi-hard, audit false negatives và mask positives. |
| Lấy negative từ toàn catalog không xét availability | Mô hình bị phạt với item chưa phát hành hoặc không thể mua. | Dùng catalog snapshot theo thời điểm. |
| Tính popularity từ toàn bộ lịch sử | Dùng thông tin tương lai để lấy mẫu train. | Tính popularity point-in-time từ train history. |
| Loại positive tương lai khỏi train negative pool | Leakage hindsight trong huấn luyện theo thời gian. | Chỉ dùng positive đã biết tại thời điểm tạo mẫu. |
| Dùng positive của user khác làm in-batch negative mà không mask | Positive tiềm ẩn bị gán âm. | Mask known positives và kiểm tra batch duplicates. |
| Tăng negative ratio không giới hạn | Tăng chi phí và có thể thêm nhiều false negatives. | Tune ratio theo validation và mục tiêu vận hành. |
| Diễn giải BPR score như xác suất click | Ranking score không tự động là xác suất đã hiệu chuẩn. | Calibration riêng nếu cần xác suất. |
| Coi negative sampling q là exposure propensity | Dùng sai trọng số correction. | Phân biệt sampling probability, exposure propensity và logging policy propensity. |
| Không ghi impression/position | Không phân biệt chưa thấy với đã thấy nhưng không click. | Ghi impression logs, vị trí và policy version. |
| Dùng IPS với propensity không đáng tin | Trọng số có thể bias hoặc variance rất lớn. | Ước lượng/ghi propensity hợp lệ, kiểm tra overlap và clipping có báo cáo. |
| Đánh giá bằng một positive + 100 uniform negatives rồi so full-catalog | Metric không cùng candidate protocol. | Báo rõ sampled protocol hoặc dùng full-catalog ranking. |
| Chỉ theo dõi NDCG/Recall | Bỏ qua popularity concentration và coverage. | Bổ sung diversity, novelty, coverage và long-tail exposure. |
| Chỉ review top-score cases | Không biết false negatives ở vùng score thấp. | Lấy mẫu ngẫu nhiên ngoài vùng cảnh báo để audit. |
| Random split tương tác theo dòng | Leakage theo user, session hoặc thời gian. | Chọn chronological/group split phù hợp. |

## 16. Checklist thiết kế Negative Sampling

**Bài toán và dữ liệu**

- [ ] Đã xác định user, item, context và prediction time.
- [ ] Đã định nghĩa positive events và explicit negatives.
- [ ] Unobserved items không bị coi là negative chắc chắn.
- [ ] Có phân biệt impression, exposure, click và non-click.
- [ ] Catalog availability và eligibility được xác định theo thời gian.

**Negative sampler**

- [ ] Đã chọn uniform, popularity, hard, in-batch, exposure-aware hoặc mixed.
- [ ] Đã ghi phân phối q và các tham số.
- [ ] Đã xác định negative ratio và with/without replacement.
- [ ] Đã loại known positives của user.
- [ ] Đã mask multi-positive trong in-batch negatives.
- [ ] Hard negatives có kiểm soát false negative.
- [ ] Popularity và lịch sử được tính point-in-time.

**Bias và đánh giá**

- [ ] Có impression logs, vị trí và policy version nếu cần debias exposure.
- [ ] Không nhầm negative sampling probability với exposure propensity.
- [ ] IPS/SNIPS chỉ dùng khi propensity và support assumptions hợp lệ.
- [ ] Candidate evaluation protocol được khóa và ghi lại.
- [ ] Đã xem xét full-catalog ranking khi khả thi.
- [ ] Có metric relevance cùng coverage, diversity, novelty và long-tail exposure.
- [ ] Có audit ngẫu nhiên vùng score thấp để phát hiện false negatives.

**Thực nghiệm và vận hành**

- [ ] Train/validation/test split phản ánh thời gian hoặc nhóm.
- [ ] Negative train chỉ dùng thông tin có tại thời điểm tạo mẫu.
- [ ] Model, loss, sampler, seed và candidate protocol được version hóa.
- [ ] Có theo dõi feedback loops và drift.
- [ ] Có exploration hoặc quy trình thu thập nhãn mới phù hợp.

## 17. Bài tập thực hành

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả từ hệ thống thực tế.

### Bài A — Unobserved có phải negative?

Một user chưa từng click item X. Item X chưa từng được hiển thị cho user đó.

1. Có thể kết luận user không thích X không?
2. X có thể được lấy làm sampled negative không?
3. Nếu lấy, cần ghi rõ giả định nào?

### Bài B — Tính popularity sampling probability

Ba item có số tương tác train lần lượt là 100, 25 và 4. Dùng:

\[
q(i)\propto(f_i+1)^{0.5}.
\]

1. Tính trọng số chưa chuẩn hóa của mỗi item.
2. Tính gần đúng xác suất lấy từng item.
3. Nếu alpha=0, phân phối thay đổi thế nào?

### Bài C — Negative ratio

Một tập train có 10.000 positive interactions. Mỗi positive lấy 5 negatives.

1. Có bao nhiêu cặp negative được tạo nếu không loại do thiếu candidate?
2. Tổng số positive và negative sample là bao nhiêu?
3. Vì sao tỷ lệ 1:5 không có nghĩa dữ liệu thực có 5 negative cho mỗi positive?

### Bài D — False negative

User A đã mua item 1 và item 2. Trong in-batch training, item 2 xuất hiện như positive của user khác và được dùng làm negative cho A.

1. Đây là lỗi gì?
2. Cần mask dựa trên thông tin nào?
3. Nếu A chưa từng tương tác với item 3 nhưng item 3 rất phù hợp, vấn đề nào vẫn còn?

### Bài E — Pointwise và BPR

Một positive có score 2, negative có score 1. Sau một bước cập nhật, score positive thành 1,2 và negative thành 1,5.

1. Hiệu số positive–negative ban đầu là bao nhiêu?
2. Hiệu số sau cập nhật là bao nhiêu?
3. BPR loss thay đổi theo hướng nào?

### Bài F — Exposure và propensity

Item A có xác suất được hiển thị 0,5; item B có xác suất được hiển thị 0,1. Một tương tác được ghi nhận ở mỗi item.

1. Trọng số inverse propensity thô của mỗi tương tác là bao nhiêu?
2. Vì sao item B có trọng số lớn hơn?
3. Nêu một rủi ro khi propensity rất nhỏ.

### Bài G — Position bias

Hai item có relevance tương tự nhưng một item thường nằm ở vị trí 1, item còn lại ở vị trí 10.

1. Vì sao click rate thô có thể khác nhau?
2. Cần log thông tin gì để phân tích?
3. Nêu hai cách giảm position bias.

### Bài H — Sampled evaluation

Mô hình A đạt NDCG@10 = 0,82 với một positive và 100 uniform negatives. Mô hình B đạt 0,76 khi xếp hạng toàn catalog.

1. Có thể kết luận A tốt hơn B không?
2. Vì sao candidate set làm metric khác nhau?
3. Cần thiết kế lại phép so sánh thế nào?

### Bài I — Chronological split

Một user tương tác item A ngày 1, item B ngày 5 và item C ngày 20. Train cutoff là ngày 10.

1. Những positive nào có thể thuộc train history tại ngày 10?
2. Khi lấy negative cho mẫu ngày 5, có được dùng tương tác item C ngày 20 để loại item C khỏi candidate không?
3. Vì sao?

### Bài J — Feedback loop và long-tail

Một recommender tăng NDCG nhưng tỷ lệ exposure của top 1% item tăng từ 40% lên 85%, catalog coverage giảm mạnh.

1. Hệ thống có dấu hiệu thiên lệch nào?
2. Nêu ba metric bổ sung.
3. Đề xuất hai can thiệp và trade-off cần theo dõi.

## 18. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Không. User chưa được tiếp xúc với item.
2. Có thể lấy làm sampled negative proxy để tạo candidate so sánh, nhưng phải thừa nhận đó là unlabeled-as-negative và có nguy cơ false negative.
3. Ghi rõ sampling distribution, exposure chưa biết và mục tiêu loss; không diễn giải thành dislike đã xác nhận.

**Bài B.**

Trọng số:

\[
w_1=\sqrt{101}\approx10{,}05,\quad
w_2=\sqrt{26}\approx5{,}10,\quad
w_3=\sqrt5\approx2{,}24.
\]

Tổng xấp xỉ 17,39:

\[
q_1\approx0{,}578,\quad
q_2\approx0{,}293,\quad
q_3\approx0{,}129.
\]

Khi alpha=0, mọi item có trọng số 1 và xác suất bằng \(1/3\).

**Bài C.**

1. \(10.000\times5=50.000\) negative samples.
2. Tổng cộng 60.000 samples nếu tính 10.000 positive và 50.000 negative.
3. Đây là tỷ lệ do sampler tạo ra, không phải tỷ lệ sở thích hoặc tỷ lệ negative thật trong traffic.

**Bài D.**

1. False negative do in-batch negative collision.
2. Mask toàn bộ positive đã biết của user A trong train history, không chỉ positive của cặp hiện tại.
3. Item 3 vẫn có thể là false negative tiềm ẩn vì chưa quan sát tương tác không chứng minh user không thích.

**Bài E.**

1. Hiệu số ban đầu \(2-1=1\).
2. Hiệu số mới \(1{,}2-1{,}5=-0{,}3\).
3. BPR loss tăng vì positive không còn được xếp trên negative.

**Bài F.**

1. A: \(1/0{,}5=2\); B: \(1/0{,}1=10\).
2. Tương tác của B xảy ra trong điều kiện item ít có cơ hội được hiển thị hơn nên IPS gán trọng số lớn hơn để bù xác suất exposure thấp.
3. Trọng số rất lớn gây variance cao; có thể cần clipping và báo rõ bias–variance trade-off.

**Bài G.**

1. Item ở vị trí 1 có xác suất được nhìn thấy cao hơn, nên click rate có thể cao dù relevance tương tự.
2. Log impression, vị trí, context, policy version và propensity/examination probability nếu có.
3. Randomized position/exposure; propensity weighting hoặc mô hình position bias dựa trên dữ liệu phù hợp.

**Bài H.**

1. Không. Hai metric được tính trên candidate sets khác nhau.
2. Một positive cộng 100 uniform negatives là bài toán dễ hơn hoặc khác phân phối so với toàn catalog; thứ hạng và metric phụ thuộc tập đối thủ.
3. Chạy cả hai mô hình trên cùng full catalog nếu khả thi, hoặc cùng sampled candidate set và cùng q, K, filtering, seed; báo rõ protocol.

**Bài I.**

1. Tại ngày 10, A và B đã xảy ra; C chưa xảy ra.
2. Không trong point-in-time training. Tương tác ngày 20 là thông tin tương lai so với ngày 5.
3. Loại C bằng dữ liệu tương lai sẽ tạo hindsight leakage; sampler phải dùng lịch sử và catalog có sẵn tại thời điểm mẫu.

**Bài J.**

1. Popularity bias và feedback loop: exposure tập trung vào top items, long-tail bị giảm cơ hội.
2. Catalog coverage, long-tail exposure, intra-list diversity, novelty hoặc exposure share theo nhóm nhà cung cấp.
3. Thêm exploration có kiểm soát và mixed sampling/reweighting; theo dõi relevance, conversion, fairness và số item kém phù hợp tăng lên.

## 19. Ghi nhớ

- Trong implicit feedback, **không quan sát tương tác không đồng nghĩa không thích**. Unobserved item là unlabeled, không phải explicit negative.
- Negative sampling tạo candidate âm để huấn luyện hiệu quả; phân phối q quyết định những cặp so sánh mà mô hình học.
- Uniform, popularity, hard, semi-hard, in-batch, exposure-aware và mixed sampling có ưu/nhược điểm khác nhau.
- False negatives có thể làm mô hình hạ điểm item phù hợp; cần loại known positives, mask multi-positive và kiểm soát hard negatives.
- Negative ratio, replacement, q và loss (BCE, BPR, sampled softmax, contrastive) cùng xác định objective thực tế.
- Anomaly-like ranking score hoặc BPR score không tự động là xác suất click đã calibration.
- Exposure, position, popularity và selection bias ảnh hưởng dữ liệu tương tác; cần impression logs, propensity và exploration có kiểm soát khi phù hợp.
- IPS/SNIPS yêu cầu propensity và support assumptions hợp lệ; sampling probability khác exposure propensity.
- Sampled ranking metrics phụ thuộc candidate set và q; full-catalog evaluation hữu ích khi khả thi.
- Split theo thời gian, catalog availability và lịch sử point-in-time để tránh leakage; theo dõi cả relevance, coverage, diversity, long-tail exposure và feedback loops.
- Trong module **AI_MACHINE_LEARNING**, thiết kế negative sampling phải gắn với mục tiêu sản phẩm, cơ chế thu thập tương tác và cách đánh giá ngoài mẫu, không chỉ với sự tiện lợi của sampler.
