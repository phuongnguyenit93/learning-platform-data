# Baseline phổ biến, gần đây và quy tắc kinh doanh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của baseline trong hệ gợi ý và vì sao cần có mô hình đơn giản để làm mốc so sánh.
2. Xây dựng danh sách sản phẩm phổ biến toàn cục và phổ biến theo phân khúc người dùng.
3. Tính độ phổ biến gần đây bằng cửa sổ thời gian hoặc trọng số suy giảm theo tuổi tương tác.
4. Phân biệt quy tắc nghiệp vụ dùng để lọc ứng viên với quy tắc dùng để điều chỉnh thứ hạng.
5. Kết hợp popularity, recency và business rules thành một baseline dễ kiểm tra.
6. Xử lý cold-start, item mới, người dùng mới, dữ liệu tương tác ngầm và thiên lệch do mức độ hiển thị.
7. Đánh giá baseline bằng temporal split, ranking metrics và chỉ số vận hành.
8. Triển khai ví dụ bằng Python/pandas, đồng thời tránh leakage từ tương lai và dữ liệu test.

Bài thuộc chương **Hệ gợi ý** của module **AI_MACHINE_LEARNING**. Một hệ gợi ý cần chọn các mục phù hợp với người dùng từ một catalog lớn. Trước khi dùng collaborative filtering, factorization hoặc mô hình học sâu, cần có baseline đơn giản để xác nhận dữ liệu, quy trình tạo ứng viên và cách đánh giá. Baseline phổ biến, gần đây và quy tắc kinh doanh thường đủ nhanh để triển khai, dễ giải thích và tạo mốc định lượng cho các mô hình phức tạp hơn.

## 1. Baseline trong hệ gợi ý là gì?

Baseline là phương pháp đơn giản dùng làm điểm tham chiếu. Một baseline tốt cần:

- Dễ xây dựng và tái lập.
- Dùng đúng thông tin có sẵn tại thời điểm đưa ra gợi ý.
- Có thể chạy được với người dùng hoặc item chưa từng xuất hiện.
- Tạo ra danh sách ứng viên có thể đánh giá bằng cùng metric với mô hình khác.
- Có chi phí thấp để dùng làm fallback khi mô hình chính lỗi hoặc thiếu dữ liệu.

Ví dụ với nền tảng học trực tuyến:

- Popularity: gợi ý khóa học được nhiều người đăng ký nhất.
- Recent popularity: gợi ý khóa học đang tăng lượt đăng ký trong tuần gần đây.
- Business rules: chỉ gợi ý khóa học đang mở đăng ký, phù hợp ngôn ngữ và cấp độ của người học.

Baseline không cần cá nhân hóa sâu mới có giá trị. Nó giúp trả lời câu hỏi: mô hình phức tạp có thực sự tốt hơn một danh sách phổ biến được lọc hợp lý hay không?

## 2. Dữ liệu tối thiểu cho baseline

Một bảng tương tác thường có các cột:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| user_id | Người dùng hoặc tài khoản | U102 |
| item_id | Sản phẩm/nội dung được tương tác | COURSE_21 |
| event_type | Loại tương tác | view, click, enroll, purchase |
| event_time | Thời điểm xảy ra tương tác | 2026-10-12 09:30 |
| context | Ngữ cảnh | trang chủ, tìm kiếm, email |
| segment | Phân khúc người dùng đã xác định tại thời điểm tương tác (nếu có) | beginner |
| event_value | Giá trị bổ sung nếu có | thời lượng xem, số lượng |

Bảng item/catalog nên chứa thông tin có thể dùng để lọc:

| Trường | Ý nghĩa |
|---|---|
| item_id | Khóa định danh item |
| available_from / available_to | Khoảng thời gian item có thể được cung cấp |
| status | Trạng thái hoạt động |
| category | Danh mục |
| language | Ngôn ngữ |
| region | Khu vực áp dụng |
| price | Giá hoặc mức phí |
| inventory | Tồn kho hoặc số chỗ còn lại |
| age/content restrictions | Điều kiện đủ tuổi hoặc nội dung |

Tất cả timestamp cần có timezone thống nhất. Trước khi tính popularity, phải xác định event nào thể hiện ý định đủ mạnh. Một lượt xem, một lượt click, một lượt đăng ký và một giao dịch mua không có ý nghĩa tương đương.

## 3. Xác định tín hiệu tương tác

Với implicit feedback (tương tác ngầm), hệ thống không nhận được điểm đánh giá trực tiếp. Ta quan sát hành vi như xem, nhấp, lưu, đăng ký hoặc mua.

Có thể định nghĩa trọng số sự kiện:

| Event | Ví dụ trọng số ban đầu | Diễn giải |
|---|---:|---|
| impression | 0 hoặc rất nhỏ | Đã được hiển thị, chưa chắc quan tâm |
| view | 1 | Có xem nội dung |
| click | 2 | Có chủ động mở |
| save/favorite | 3 | Có ý định giữ lại |
| enroll/purchase | 5 | Hành động có cam kết cao |

Các con số chỉ minh họa cách thiết kế. Trọng số cần được kiểm tra theo mục tiêu sản phẩm và không nên cộng cơ học mọi sự kiện lặp.

### Đếm sự kiện hay đếm người dùng duy nhất?

Một item có thể được một người dùng mở 50 lần. Nếu đếm toàn bộ event, người dùng đó có thể chi phối popularity. Hai cách thường gặp:

- **Event count:** đếm tổng tương tác; phản ánh hoạt động và mức độ tiêu thụ.
- **Unique-user count:** đếm số người dùng duy nhất có tương tác; phản ánh độ rộng của sự quan tâm.

Nên so sánh cả hai. Với item có thể được xem lặp lại nhiều lần như video hoặc bài học, unique-user count thường là baseline ít bị một nhóm nhỏ chi phối hơn. Với nội dung có giá trị theo tần suất sử dụng, event count vẫn có thể hữu ích.

## 4. Popularity toàn cục

Popularity toàn cục xếp item theo tổng số tương tác trong một giai đoạn. Công thức đơn giản:

\[
P(i)=\sum_{e\in E_i}w(e),
\]

trong đó \(E_i\) là tập sự kiện của item \(i\), còn \(w(e)\) là trọng số của event.

Một biến thể đếm người dùng duy nhất:

\[
P_{\text{users}}(i)=
\left|\{u:\text{user }u\text{ đã tương tác với }i\}\right|.
\]

### Khi nào dùng?

- Người dùng mới chưa có lịch sử.
- Trang khám phá hoặc danh sách xu hướng chung.
- Fallback khi mô hình cá nhân hóa không trả kết quả.
- Benchmark đơn giản để so sánh mô hình phức tạp.

### Hạn chế

- Mọi người nhận danh sách gần giống nhau.
- Item lâu đời có lợi thế tích lũy lượt tương tác.
- Item mới ít có cơ hội xuất hiện.
- Item được hiển thị nhiều có thể tiếp tục nhận nhiều tương tác hơn.
- Popularity không đồng nghĩa phù hợp với từng người dùng.

Popularity toàn cục là baseline cần có, nhưng không nên mặc định là thứ hạng cuối cùng cho mọi bề mặt sản phẩm.

## 5. Popularity theo phân khúc

Một bước đơn giản để tăng mức phù hợp là tính popularity trong nhóm người dùng hoặc ngữ cảnh tương đồng:

\[
P(i\mid g)=
\sum_{e\in E_i,\;group(u_e)=g}w(e).
\]

Nhóm \(g\) có thể dựa trên:

- Ngôn ngữ hoặc khu vực.
- Cấp độ người học.
- Danh mục nội dung đã quan tâm.
- Loại thiết bị hoặc kênh truy cập.
- Nhóm khách hàng hoặc giai đoạn vòng đời.

Ví dụ, người học mới bắt đầu có thể được gợi ý các khóa nhập môn phổ biến trong nhóm beginner; người học nâng cao có thể nhận danh sách khác.

### Không phân khúc quá nhỏ

Nếu tạo quá nhiều nhóm, mỗi nhóm có ít tương tác và popularity trở nên nhiễu. Cần có fallback:

1. Dùng popularity của nhóm nếu nhóm có đủ dữ liệu.
2. Nếu nhóm quá nhỏ, lùi về nhóm cha hoặc popularity toàn cục.
3. Nếu item không còn khả dụng, lọc item trước khi trả danh sách.

Một quy tắc đơn giản là chỉ dùng popularity theo nhóm khi số người dùng hoặc số tương tác vượt ngưỡng tối thiểu đã chọn trên validation.

### Tránh dùng thuộc tính nhạy cảm không cần thiết

Phân khúc cần có lý do sản phẩm rõ ràng. Không suy diễn thuộc tính nhạy cảm từ hành vi để tạo danh sách khác biệt nếu không có căn cứ và cơ chế quản trị phù hợp. Luôn kiểm tra chất lượng gợi ý giữa các nhóm và tránh làm nhóm nhỏ bị thiếu lựa chọn.

## 6. Popularity gần đây (recent popularity)

Popularity tích lũy lâu dài có thể chậm phản ứng với xu hướng mới. Recent popularity chỉ tính tương tác trong một cửa sổ thời gian:

\[
P_{\text{recent}}(i;t,W)=
\sum_{e\in E_i,\;t-W\le time(e)\le t}w(e).
\]

Trong đó:

- \(t\) là thời điểm tạo gợi ý.
- \(W\) là độ dài cửa sổ, ví dụ 7 hoặc 30 ngày.
- Chỉ sử dụng sự kiện đã xảy ra trước hoặc tại \(t\).

Ví dụ:

- Xu hướng 24 giờ: phù hợp tin tức hoặc nội dung theo sự kiện.
- Xu hướng 7 ngày: phù hợp nội dung thay đổi hàng tuần.
- Xu hướng 30 ngày: ổn định hơn, phù hợp catalog ít biến động.

### Chọn cửa sổ thời gian

Cửa sổ ngắn phản ứng nhanh nhưng biến động mạnh; cửa sổ dài ổn định hơn nhưng có thể bỏ lỡ xu hướng mới. Nên thử một số cửa sổ theo chu kỳ thực tế của sản phẩm, sau đó đánh giá trên nhiều mốc thời gian.

Không dùng một cửa sổ duy nhất cho mọi danh mục nếu tốc độ tiêu thụ khác nhau đáng kể. Nội dung tin tức có vòng đời ngắn; khóa học hoặc phần mềm có thể duy trì nhu cầu trong nhiều tháng.

## 7. Time decay — suy giảm theo tuổi tương tác

Thay vì cắt bỏ hoàn toàn tương tác cũ ngoài cửa sổ, có thể giảm dần trọng số theo thời gian:

\[
P_{\text{decay}}(i;t)=
\sum_{e\in E_i,\;time(e)\le t}
w(e)\exp\left(
-\frac{t-time(e)}{\tau}
\right).
\]

Trong đó \(\tau\) là hằng số thời gian, dùng cùng đơn vị với tuổi sự kiện.

Ví dụ nếu \(\tau=7\) ngày:

- Sự kiện vừa xảy ra có trọng số gần 1.
- Sau 7 ngày, trọng số còn \(e^{-1}\approx0,368\).
- Sau 14 ngày, trọng số còn \(e^{-2}\approx0,135\).

### Half-life

Một cách diễn giải dễ hiểu hơn là half-life \(h\): thời gian để trọng số giảm còn một nửa.

\[
w(\Delta t)=2^{-\Delta t/h}.
\]

Hai cách viết tương đương khi \(\tau=h/\ln 2\).

Half-life ngắn làm xu hướng mới nổi bật hơn; half-life dài giữ lại sức hút dài hạn. Có thể chọn riêng theo loại item hoặc danh mục, nhưng cần tránh điều chỉnh quá nhiều tham số dựa trên test.

## 8. Kết hợp popularity dài hạn và xu hướng gần đây

Một baseline có thể kết hợp tín hiệu dài hạn và ngắn hạn:

\[
S(i)=\alpha\widetilde P_{\text{all}}(i)
+(1-\alpha)\widetilde P_{\text{recent}}(i).
\]

Trong đó hai điểm popularity cần được chuẩn hóa về thang đo tương thích trước khi cộng. Có thể dùng min-max, rank percentile hoặc log transform tùy phân phối.

Ví dụ:

- \(\alpha\) lớn: ưu tiên item có sức hút ổn định.
- \(\alpha\) nhỏ: ưu tiên item đang tăng tương tác.

Không nên cộng trực tiếp tổng lượt tương tác nhiều năm với lượt tương tác 7 ngày nếu không chuẩn hóa; thang đo khác nhau sẽ khiến một thành phần lấn át thành phần còn lại.

### Phân biệt item phổ biến và item đang tăng nhanh

Popularity cao phản ánh quy mô hiện tại. Momentum phản ánh tốc độ tăng:

\[
M(i)=
\frac{P_{\text{recent}}(i)+\delta}
{P_{\text{previous}}(i)+\delta},
\]

với \(\delta>0\) để tránh chia cho 0.

Một item mới có thể có momentum cao từ nền rất thấp. Vì vậy, nên kết hợp momentum với một ngưỡng tối thiểu về số tương tác và kiểm tra độ tin cậy trước khi đẩy lên đầu danh sách.

## 9. Quy tắc kinh doanh trong hệ gợi ý

Business rules là các điều kiện hoặc ưu tiên xuất phát từ chính sách sản phẩm, vận hành, pháp lý hoặc mục tiêu kinh doanh.

Ví dụ:

- Chỉ gợi ý khóa học còn mở đăng ký.
- Không gợi ý item người dùng đã mua hoặc đã hoàn thành.
- Chỉ hiển thị sản phẩm có hàng trong khu vực giao hàng.
- Không hiển thị nội dung vượt giới hạn độ tuổi.
- Giới hạn số item cùng một danh mục trong một trang.
- Ưu tiên nội dung mới ra mắt trong một khoảng thời gian.
- Loại item đã bị gỡ hoặc tạm ngừng.

Business rules giúp hệ gợi ý tạo danh sách có thể sử dụng được. Một mô hình có score cao vẫn không nên đề xuất item không khả dụng hoặc vi phạm điều kiện hiển thị.

## 10. Hard filter và soft reranking

Có hai nhóm quy tắc khác nhau:

### Hard filter — lọc bắt buộc

Loại item không đủ điều kiện trước khi xếp hạng:

- Item đã bị gỡ.
- Không có hàng hoặc hết chỗ.
- Không phù hợp khu vực hoặc quyền truy cập.
- Vi phạm giới hạn tuổi/nội dung.
- Người dùng đã sở hữu item và không có lý do gợi ý lại.

Hard filter thường phải được áp dụng nhất quán cho mọi mô hình, kể cả baseline và mô hình học.

### Soft reranking — điều chỉnh thứ hạng

Giữ item đủ điều kiện nhưng cộng/trừ điểm:

- Ưu tiên item mới ra mắt.
- Giảm điểm item đã xuất hiện quá nhiều lần.
- Tăng điểm danh mục đang được chiến dịch hỗ trợ.
- Khuyến khích đa dạng danh mục.

Soft rule có thể viết:

\[
S'(u,i)=S(u,i)+B(u,i),
\]

trong đó \(B(u,i)\) là điểm thưởng/phạt theo quy tắc.

Không dùng soft reranking để lách một điều kiện bắt buộc. Ví dụ item hết hàng phải bị loại, không chỉ bị trừ điểm.

## 11. Thứ tự xử lý trong một baseline

Một pipeline baseline có thể gồm:

1. Xác định thời điểm truy vấn và ngữ cảnh người dùng.
2. Tạo tập item ứng viên từ popularity, recent popularity hoặc segment popularity.
3. Lọc item không khả dụng theo hard rules.
4. Loại item đã tương tác nếu chính sách yêu cầu.
5. Tính điểm kết hợp popularity và recency.
6. Điều chỉnh bằng soft business rules.
7. Áp dụng giới hạn đa dạng hoặc quota.
8. Trả top-K cùng lý do gợi ý nếu cần.

Thứ tự này có thể thay đổi theo sản phẩm. Nếu lọc sau khi lấy top-K, danh sách có thể còn ít hơn K item; vì vậy cần tạo đủ ứng viên dự phòng trước bước lọc.

### Tạo candidate pool lớn hơn K

Nếu trang cần 20 item, có thể lấy 100–200 ứng viên từ popularity, sau đó lọc và rerank để còn 20 item. Candidate pool quá nhỏ có thể khiến các bộ lọc loại hết danh sách; pool quá lớn làm tăng chi phí xử lý.

## 12. Cold-start cho người dùng mới và item mới

### Người dùng mới

Khi chưa có lịch sử tương tác, hệ thống không thể cá nhân hóa theo hành vi quá khứ. Có thể:

- Dùng popularity toàn cục.
- Dùng popularity theo ngôn ngữ, khu vực hoặc ngữ cảnh có sẵn.
- Hỏi người dùng chọn chủ đề hoặc mục tiêu.
- Dùng context của phiên hiện tại.

Không nên giả định người dùng mới có cùng sở thích với người dùng trung bình; popularity chỉ là fallback.

### Item mới

Item mới chưa có tương tác nên popularity bằng 0. Có thể:

- Tạo quota khám phá cho item mới đủ điều kiện.
- Dùng metadata như danh mục, ngôn ngữ, giá, tác giả hoặc chủ đề.
- Cho điểm khởi tạo dựa trên nhóm item tương tự, nếu có quy tắc đáng tin cậy.
- Dùng prior theo danh mục thay vì cộng điểm tùy tiện.

### Cân bằng khám phá và khai thác

Nếu chỉ xếp theo popularity, item cũ tiếp tục nhận hiển thị và tương tác; item mới khó có cơ hội được biết đến. Một quota nhỏ cho item mới hoặc một chính sách exploration có kiểm soát giúp thu thập thêm bằng chứng. Cần theo dõi chất lượng và không hiển thị item mới nếu chưa đáp ứng điều kiện an toàn/khả dụng.

## 13. Popularity bias và exposure bias

Popularity bias là xu hướng hệ gợi ý ưu tiên item vốn đã phổ biến, khiến item ít phổ biến ít được khám phá.

Exposure bias xảy ra khi dữ liệu tương tác chỉ quan sát được đối với item đã được hiển thị. Một item không có click có thể do:

- Người dùng đã thấy nhưng không quan tâm.
- Item chưa từng được hiển thị.
- Item nằm dưới fold hoặc ít được chú ý.
- Item chỉ hiển thị cho một nhóm người dùng nhỏ.

Do đó, số click không phải thước đo thuần túy về sở thích. Nó chịu ảnh hưởng của chính sách hiển thị trước đó.

### Cách giảm tác động

- Theo dõi impression cùng click/engagement.
- Phân biệt không click sau khi được hiển thị với chưa từng được hiển thị.
- Giới hạn số vị trí cho cùng một item/danh mục.
- Dành một phần traffic cho exploration có kiểm soát.
- Đo catalog coverage, diversity và novelty cùng relevance.
- Dùng thử nghiệm online để đánh giá tác động của chính sách hiển thị.

Không nên kết luận item không được yêu thích chỉ vì nó ít tương tác nếu item đó cũng ít được hiển thị.

## 14. Đánh giá offline bằng temporal split

Với hệ gợi ý, tương lai phải được dự đoán từ quá khứ. Random split theo dòng có thể để một tương tác xảy ra sau thời điểm dự đoán lọt vào train, tạo leakage.

Một cách chia phù hợp:

- Train: tương tác trước thời điểm \(T_1\).
- Validation: tương tác trong khoảng sau \(T_1\) đến \(T_2\).
- Test: tương tác sau \(T_2\).

Tại mỗi mốc đánh giá, popularity chỉ được tính từ tương tác có timestamp không vượt quá thời điểm truy vấn. Catalog và trạng thái khả dụng cũng cần được tái dựng theo thời điểm đó nếu dữ liệu có lịch sử thay đổi.

### Một lưu ý quan trọng về nhãn âm

Trong implicit feedback, không click hoặc không mua không đồng nghĩa chắc chắn không thích. Nếu dùng các item chưa tương tác làm negative, phải mô tả cách lấy negative và giới hạn của phép đánh giá. Với dữ liệu chỉ ghi nhận hành vi dương, offline recall có thể đo việc tìm lại tương tác tương lai, nhưng không đo đầy đủ mức hài lòng.

## 15. Ranking metrics cho baseline

### Precision@K

\[
P@K=\frac{\text{số item liên quan trong top-K}}{K}.
\]

Đo độ chính xác của danh sách được hiển thị.

### Recall@K

\[
R@K=\frac{\text{số item liên quan trong top-K}}
{\text{tổng số item liên quan trong tập kiểm tra}}.
\]

Đo tỷ lệ item liên quan được tìm thấy trong top-K.

### Hit Rate@K

Hit Rate@K bằng 1 nếu có ít nhất một item liên quan trong top-K, ngược lại bằng 0; sau đó lấy trung bình trên người dùng. Metric này dễ hiểu nhưng không phản ánh số lượng hoặc vị trí của các item liên quan.

### NDCG@K

NDCG đánh giá cả độ liên quan và vị trí xếp hạng:

\[
DCG@K=\sum_{r=1}^{K}
\frac{2^{rel_r}-1}{\log_2(r+1)},
\qquad
NDCG@K=\frac{DCG@K}{IDCG@K}.
\]

Item liên quan nằm ở vị trí cao được thưởng nhiều hơn. Với relevance nhị phân, \(rel_r\) bằng 0 hoặc 1; có thể dùng mức relevance nhiều cấp nếu có rating hoặc hành động khác nhau.

### MAP@K và MRR

- MAP@K lấy trung bình Average Precision@K giữa người dùng, hữu ích khi có nhiều item liên quan.
- MRR đo nghịch đảo thứ hạng của item liên quan đầu tiên, phù hợp khi chỉ cần một kết quả tốt xuất hiện sớm.

Không có metric ranking nào thay thế được đánh giá sản phẩm. Nên chọn metric theo trải nghiệm cần tối ưu.

## 16. Đo coverage, diversity và novelty

Một baseline popularity có thể có Recall@K tốt nhưng luôn trả cùng một danh sách. Cần theo dõi thêm:

- **Catalog coverage:** tỷ lệ item trong catalog xuất hiện trong ít nhất một danh sách gợi ý.
- **User coverage:** tỷ lệ người dùng nhận được đủ số item gợi ý hợp lệ.
- **Intra-list diversity:** mức khác biệt giữa các item trong cùng danh sách.
- **Novelty:** mức độ ít phổ biến của item được gợi ý, có thể đo bằng self-information dựa trên popularity.
- **Serendipity:** mức độ bất ngờ nhưng vẫn hữu ích của gợi ý.

Một cách tính novelty thường dùng:

\[
Novelty(i)=-\log_2 P(i),
\]

với \(P(i)\) là xác suất item được tương tác trong phân phối tham chiếu. Item hiếm có novelty cao hơn. Tuy nhiên, novelty cao không tự động tốt; item hiếm nhưng không phù hợp không nên được ưu tiên.

### Vì sao cần nhiều metric?

Nếu baseline luôn đề xuất 10 khóa học phổ biến nhất:

- Nó có thể có relevance khá tốt cho người dùng mới.
- Catalog coverage rất thấp.
- Danh sách giữa các người dùng gần như giống nhau.
- Item mới và niche content ít được khám phá.

Do đó, cần báo relevance và chất lượng phân phối item cùng lúc.

## 17. Ví dụ Python: popularity toàn cục và theo phân khúc

Ví dụ dưới dùng pandas để tính popularity từ dữ liệu tương tác. Giả sử bảng có các cột user_id, item_id, event_type, event_time và segment. Thời điểm cutoff được xác định trước để tránh dùng tương tác tương lai.

~~~python
import pandas as pd

events = events.copy()
events["event_time"] = pd.to_datetime(
    events["event_time"],
    utc=True,
)

cutoff = pd.Timestamp("2026-10-01T00:00:00Z")
window_start = cutoff - pd.Timedelta(days=30)

event_weight = {
    "view": 1.0,
    "click": 2.0,
    "save": 3.0,
    "enroll": 5.0,
}

eligible_events = events.loc[
    (events["event_time"] >= window_start)
    & (events["event_time"] < cutoff)
    & events["event_type"].isin(event_weight)
].copy()

eligible_events["weight"] = eligible_events["event_type"].map(
    event_weight
)

global_popularity = (
    eligible_events.groupby("item_id")
    .agg(
        weighted_events=("weight", "sum"),
        unique_users=("user_id", "nunique"),
        event_count=("item_id", "size"),
    )
    .sort_values(
        ["weighted_events", "unique_users"],
        ascending=False,
    )
)

segment_popularity = (
    eligible_events.groupby(["segment", "item_id"])
    .agg(
        weighted_events=("weight", "sum"),
        unique_users=("user_id", "nunique"),
    )
    .reset_index()
    .sort_values(
        ["segment", "weighted_events", "unique_users"],
        ascending=[True, False, False],
    )
)

print(global_popularity.head(10))
print(segment_popularity.head(10))
~~~

Nếu event table có nhiều impression nhưng không có event_type tương ứng, không nên đưa impression vào popularity như một tương tác tích cực. Cũng cần kiểm tra event trùng lặp và quy tắc tính một lần cho mỗi người dùng/item nếu muốn unique-user popularity.

## 18. Ví dụ Python: recent popularity có time decay

Ví dụ dưới tính điểm suy giảm theo tuổi tương tác. Tất cả sự kiện đều phải có timestamp trước cutoff.

~~~python
import numpy as np
import pandas as pd

events = events.copy()
events["event_time"] = pd.to_datetime(
    events["event_time"],
    utc=True,
)

cutoff = pd.Timestamp("2026-10-01T00:00:00Z")
history = events.loc[events["event_time"] < cutoff].copy()

weights = {
    "view": 1.0,
    "click": 2.0,
    "save": 3.0,
    "purchase": 5.0,
}
history = history.loc[history["event_type"].isin(weights)].copy()
history["event_weight"] = history["event_type"].map(weights)

age_days = (
    cutoff - history["event_time"]
).dt.total_seconds() / 86400.0

half_life_days = 14.0
decay = np.power(2.0, -age_days / half_life_days)
history["decayed_weight"] = history["event_weight"] * decay

recent_score = (
    history.groupby("item_id")["decayed_weight"]
    .sum()
    .sort_values(ascending=False)
)

print(recent_score.head(20))
~~~

Trong hệ thống chạy hàng ngày, cutoff cần được cập nhật theo thời điểm tạo danh sách. Không dùng timestamp của tương tác sau cutoff dù dữ liệu đã có sẵn trong kho.

## 19. Ví dụ Python: áp dụng hard rules và soft reranking

Ví dụ dưới đây giả định đã có một bảng candidate score từ popularity. Bảng catalog chứa trạng thái và điều kiện hiển thị. Hard filters được áp dụng trước; sau đó mới cộng điểm ưu tiên mềm.

~~~python
import pandas as pd

def recommend_with_rules(
    candidates,
    catalog,
    user_context,
    top_k=10,
):
    # candidates: item_id, popularity_score, recent_score
    # catalog: item_id, active, language, region, category
    merged = candidates.merge(
        catalog,
        on="item_id",
        how="inner",
    )

    # Hard filters: item phải đang hoạt động và phù hợp ngữ cảnh.
    eligible = merged.loc[
        merged["active"]
        & (merged["language"] == user_context["language"])
        & (merged["region"] == user_context["region"])
    ].copy()

    # Soft score: chuẩn hóa trước khi cộng.
    for column in ["popularity_score", "recent_score"]:
        maximum = eligible[column].max()
        if pd.notna(maximum) and maximum > 0:
            eligible[column + "_norm"] = (
                eligible[column] / maximum
            )
        else:
            eligible[column + "_norm"] = 0.0

    eligible["business_bonus"] = (
        eligible["category"]
        .eq(user_context.get("preferred_category"))
        .astype(float) * 0.05
    )

    eligible["final_score"] = (
        0.6 * eligible["popularity_score_norm"]
        + 0.4 * eligible["recent_score_norm"]
        + eligible["business_bonus"]
    )

    # Ví dụ: không gợi ý lại item đã hoàn thành.
    completed = set(user_context.get("completed_items", []))
    eligible = eligible.loc[
        ~eligible["item_id"].isin(completed)
    ]

    return eligible.sort_values(
        ["final_score", "popularity_score"],
        ascending=False,
    ).head(top_k)
~~~

Các trọng số 0,6; 0,4 và bonus 0,05 chỉ để minh họa. Trong thực tế, cần chọn chúng bằng validation hoặc quy tắc sản phẩm đã được phê duyệt. Nếu catalog có trạng thái theo thời gian, phải dùng trạng thái tại cutoff chứ không dùng trạng thái hiện tại để đánh giá lịch sử.

## 20. Ví dụ Python: đánh giá top-K theo người dùng

Đoạn mã sau tính Precision@K, Recall@K và Hit Rate@K trên tập test có relevance đã biết. Đây là đánh giá retrieval/ranking; với implicit feedback, item không tương tác vẫn có thể là chưa biết chứ không chắc chắn là negative.

~~~python
from collections import defaultdict

def ranking_metrics_at_k(
    recommendations,
    relevant_items,
    k=10,
):
    precisions = []
    recalls = []
    hits = []

    for user_id, ranked_items in recommendations.items():
        relevant = set(relevant_items.get(user_id, set()))
        top_items = list(ranked_items[:k])
        hit_count = len(set(top_items) & relevant)

        precisions.append(hit_count / k)
        recalls.append(
            hit_count / len(relevant) if relevant else 0.0
        )
        hits.append(float(hit_count > 0))

    return {
        "precision_at_k": (
            sum(precisions) / len(precisions)
            if precisions else 0.0
        ),
        "recall_at_k": (
            sum(recalls) / len(recalls)
            if recalls else 0.0
        ),
        "hit_rate_at_k": (
            sum(hits) / len(hits) if hits else 0.0
        ),
        "users_evaluated": len(precisions),
    }

metrics = ranking_metrics_at_k(
    recommendations=baseline_recommendations,
    relevant_items=test_relevant_items,
    k=10,
)
print(metrics)
~~~

Trong bài toán có nhiều mức relevance, hãy dùng NDCG@K hoặc MAP@K. Khi người dùng không có item liên quan trong test, cần định nghĩa trước có loại họ khỏi mẫu số hay tính recall bằng 0; phải áp dụng cùng quy tắc cho mọi baseline.

## 21. Xây dựng benchmark baseline công bằng

Nên so sánh ít nhất các phương án:

| Baseline | Tín hiệu | Vai trò |
|---|---|---|
| Global popularity | Tương tác tích lũy | Mốc đơn giản nhất |
| Segment popularity | Tương tác trong nhóm | Fallback có ngữ cảnh |
| Recent popularity | Tương tác trong cửa sổ gần | Bắt xu hướng |
| Time-decayed popularity | Tương tác có suy giảm theo tuổi | Cân bằng dài hạn/ngắn hạn |
| Business-rule baseline | Popularity cộng luật sản phẩm | Danh sách có thể triển khai |
| Personalized model | Lịch sử và đặc trưng người dùng/item | So sánh với mô hình học |

Đảm bảo mọi phương án:

- Dùng cùng mốc thời gian và cùng candidate eligibility.
- Được đánh giá trên cùng tập người dùng và item test.
- Không dùng tương tác tương lai để tính popularity.
- Có cùng K và cùng định nghĩa relevance.
- Báo cả chất lượng lẫn coverage và chi phí.

### Bảng kết quả mẫu

| Baseline | Precision@10 | Recall@10 | NDCG@10 | Catalog coverage | Latency |
|---|---:|---:|---:|---:|---:|
| Global popularity | Đo | Đo | Đo | Đo | Đo |
| Segment popularity | Đo | Đo | Đo | Đo | Đo |
| Recent popularity | Đo | Đo | Đo | Đo | Đo |
| Time decay | Đo | Đo | Đo | Đo | Đo |
| Business rules | Đo | Đo | Đo | Đo | Đo |

Bảng là mẫu để ghi số đo, không chứa kết quả benchmark giả định.

## 22. Online evaluation và theo dõi sau triển khai

Offline metrics không thể mô phỏng đầy đủ hành vi người dùng vì danh sách gợi ý ảnh hưởng đến item được nhìn thấy và tương tác tiếp theo.

Có thể dùng A/B test để so sánh:

- Click-through rate (CTR).
- Enroll/purchase/conversion rate.
- Watch time hoặc completion rate.
- Retention hoặc số phiên quay lại.
- Tỷ lệ item bị ẩn/bỏ qua.
- Số cảnh báo hoặc phản hồi tiêu cực.

Không tối ưu CTR đơn độc nếu click không dẫn đến giá trị thực. Ví dụ tiêu đề gây tò mò có thể tăng click nhưng giảm completion hoặc satisfaction.

Theo dõi thêm:

- Phân phối item được hiển thị.
- Catalog coverage.
- Tỷ lệ item mới được khám phá.
- Chất lượng theo phân khúc.
- Tỷ lệ candidate bị hard filter.
- Tỷ lệ danh sách trả về ít hơn K item.
- Tốc độ cập nhật popularity và độ trễ dữ liệu.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Đếm mọi event như nhau | View và purchase thể hiện mức ý định khác nhau | Định nghĩa event weight theo mục tiêu |
| Để một người dùng lặp chi phối popularity | Một tài khoản hoạt động mạnh có thể làm item tăng hạng | So sánh event count với unique-user count |
| Chỉ dùng popularity toàn cục | Danh sách giống nhau cho mọi người | Thử popularity theo nhóm và fallback |
| Dùng cửa sổ recent không có cutoff | Tương tác tương lai lọt vào score lịch sử | Tính score theo as-of timestamp |
| Cộng raw score dài hạn và ngắn hạn | Hai thành phần có thang đo khác nhau | Chuẩn hóa hoặc dùng rank-based score |
| Lọc sau khi lấy đúng K ứng viên | Kết quả có thể thiếu item | Tạo candidate pool lớn hơn K |
| Dùng soft rule cho điều kiện bắt buộc | Item không hợp lệ vẫn có thể xuất hiện | Hard filter trước reranking |
| Gọi item chưa click là negative chắc chắn | Bỏ qua exposure bias và unlabeled feedback | Dùng impression, audit hoặc đánh giá thận trọng |
| Random split theo event | Có thể rò rỉ tương tác tương lai | Temporal split và group-aware split |
| Chỉ đo relevance | Baseline có thể lặp lại vài item phổ biến | Theo dõi coverage, diversity và novelty |
| Tối ưu CTR đơn độc | Click có thể không đồng nghĩa giá trị | Đo conversion, completion, retention và satisfaction |
| Không có fallback | Người dùng mới hoặc lỗi dịch vụ nhận danh sách rỗng | Dùng global/segment popularity và kiểm tra eligibility |

## 24. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Event count và unique users

Item A có 1.000 lượt xem từ 20 người dùng. Item B có 700 lượt xem từ 500 người dùng.

1. Item nào phổ biến hơn theo event count?
2. Item nào phổ biến hơn theo unique-user count?
3. Vì sao nên báo cả hai?

### Bài 2 — Time decay

Một item có 100 tương tác với trọng số 1, xảy ra đúng 7 ngày trước. Half-life là 7 ngày.

1. Trọng số còn lại của mỗi tương tác là bao nhiêu?
2. Tổng điểm suy giảm của item là bao nhiêu nếu không có tương tác khác?
3. Nếu half-life tăng lên 14 ngày, điểm thay đổi theo hướng nào?

### Bài 3 — Hard filter và soft reranking

Một sản phẩm có popularity score cao nhưng đã hết hàng. Một sản phẩm khác có score thấp hơn nhưng còn hàng.

1. Quy tắc nào phải được áp dụng trước?
2. Vì sao không nên chỉ trừ điểm sản phẩm hết hàng?

### Bài 4 — Popularity theo nhóm

Một nhóm người dùng chỉ có 12 tương tác trong 30 ngày, trong khi nhóm cha có 20.000 tương tác.

Bạn sẽ dùng popularity nhóm nhỏ hay fallback lên nhóm cha? Nêu điều kiện cần xem xét.

### Bài 5 — Leakage

Bạn tạo danh sách top item cho ngày 1 tháng 9 nhưng dùng dữ liệu tương tác đến hết tháng 9 để tính popularity.

Vì sao kết quả offline không hợp lệ? Cần thay đổi cách tính như thế nào?

### Bài 6 — Đánh giá baseline

Global popularity có Recall@10 cao hơn segment popularity, nhưng catalog coverage thấp hơn nhiều. Bạn sẽ chọn mô hình nào cho trang khám phá và cần thêm số đo nào?

### Gợi ý tự đối chiếu

1. A đứng đầu theo event count (1.000 so với 700); B đứng đầu theo unique-user count (500 so với 20). Hai metric phản ánh quy mô hoạt động và độ rộng người quan tâm.
2. Half-life 7 ngày nên sau 7 ngày trọng số còn \(2^{-1}=0,5\). Tổng điểm là 50. Half-life 14 ngày cho trọng số \(2^{-0,5}\approx0,707\), tổng điểm khoảng 70,7.
3. Áp dụng hard filter trước: sản phẩm hết hàng bị loại. Trừ điểm chỉ là soft rule, vẫn có thể để item hết hàng lọt vào top-K.
4. Thường fallback lên nhóm cha nếu 12 tương tác chưa đủ bằng chứng; cần xem số người dùng duy nhất, độ đa dạng, độ ổn định và ngưỡng dữ liệu tối thiểu đã chọn trên validation.
5. Đó là leakage từ tương lai. Tại ngày 1 tháng 9, chỉ dùng tương tác có timestamp trước cutoff đó; catalog availability cũng phải phản ánh trạng thái tại thời điểm đánh giá.
6. Với trang khám phá, coverage và diversity có thể quan trọng hơn một mức tăng nhỏ về Recall@10. So sánh NDCG, novelty, diversity, user coverage, phản hồi online và chất lượng theo phân khúc trước khi quyết định.

## 25. Checklist trước khi triển khai baseline

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Tín hiệu | Event nào được tính là quan tâm và trọng số ra sao? |
| Đếm | Có cần đếm event, unique user hay cả hai? |
| Cutoff | Popularity được tính đúng theo thời điểm tạo gợi ý chưa? |
| Cửa sổ | Cửa sổ recent/half-life có phù hợp vòng đời item không? |
| Chuẩn hóa | Điểm dài hạn và ngắn hạn đã ở thang đo tương thích chưa? |
| Phân khúc | Nhóm có đủ dữ liệu; fallback có được định nghĩa không? |
| Candidate | Candidate pool có đủ lớn sau khi lọc không? |
| Hard rules | Trạng thái, quyền truy cập, khu vực và tồn kho đã được kiểm tra chưa? |
| Soft rules | Bonus/penalty có được kiểm tra bằng validation không? |
| Cold-start | Có danh sách fallback cho user và item mới không? |
| Bias | Có theo dõi exposure bias và popularity bias không? |
| Evaluation | Có temporal split, ranking metrics và cùng candidate policy không? |
| Diversity | Có đo catalog coverage, novelty và diversity không? |
| Online | Có A/B test và metric giá trị thực sau click không? |
| Monitoring | Có theo dõi stale data, danh sách rỗng, latency và drift không? |
| Tái lập | Có lưu cutoff, cửa sổ, trọng số, luật và phiên bản dữ liệu không? |

**Ghi nhớ:** Popularity tạo baseline đơn giản; recent popularity giúp phản ứng với xu hướng; time decay làm tương tác cũ giảm dần ảnh hưởng; business rules bảo đảm danh sách phù hợp điều kiện sản phẩm. Hãy tách hard filter khỏi soft reranking, dùng cutoff thời gian để tránh leakage, và đánh giá đồng thời relevance, coverage, diversity, novelty cùng chi phí vận hành. Baseline tốt là mốc rõ ràng để chứng minh mô hình cá nhân hóa phức tạp thực sự tạo thêm giá trị.
