# Phân biệt dự đoán kết quả với ước lượng tác động trung bình có điều kiện (CATE) theo đặc trưng trước can thiệp

## 1. Hai câu hỏi khác nhau trong một bài toán học máy

Giả sử một nền tảng thương mại điện tử muốn gửi mã giảm giá để khuyến khích khách hàng quay lại mua hàng. Nhóm phân tích có thể xây dựng mô hình để trả lời hai câu hỏi:

1. **Dự đoán kết quả:** Khách hàng nào có khả năng mua hàng trong tuần tới?
2. **Ước lượng tác động:** Khách hàng nào có khả năng mua thêm vì được nhận mã giảm giá?

Hai câu hỏi nghe gần nhau nhưng mục tiêu thống kê rất khác nhau. Mô hình dự đoán kết quả tìm những người có xác suất mua hàng cao. Mô hình ước lượng tác động tìm những người mà hành động gửi mã làm thay đổi kết quả của họ nhiều nhất.

Một khách hàng vốn đã chắc chắn mua hàng có thể có xác suất mua rất cao dù không nhận mã. Gửi mã cho người này làm tăng số đơn được gắn với chiến dịch nhưng chưa chắc tạo ra đơn hàng tăng thêm. Ngược lại, một khách hàng có xác suất mua tự nhiên thấp có thể phản ứng mạnh với ưu đãi. Nếu mục tiêu là tạo tác động tăng thêm, nhóm thứ hai có thể đáng ưu tiên hơn.

Trong mô-đun **AI_MACHINE_LEARNING**, các mô hình học máy được dùng để chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Chủ đề này mở rộng tư duy đó sang ước lượng tác động nhân quả không đồng nhất: mô hình cần học sự khác biệt giữa kết quả khi có can thiệp và kết quả khi không có can thiệp.

Sau bài học, bạn có thể:

- Phân biệt dự đoán kết quả với ước lượng tác động của can thiệp.
- Diễn giải potential outcomes, ATE, ATT và CATE.
- Giải thích vì sao không thể quan sát đồng thời hai kết quả tiềm năng của cùng một cá thể.
- Xác định vai trò của đặc trưng trước can thiệp và nguy cơ rò rỉ thông tin sau can thiệp.
- Nêu các giả định cần thiết để nhận diện tác động nhân quả từ dữ liệu.
- Mô tả các phương pháp T-learner, S-learner, X-learner, R-learner và causal forest.
- Chọn cách đánh giá phù hợp cho CATE và chính sách can thiệp.

## 2. Dự đoán kết quả không đồng nghĩa với ước lượng tác động

### 2.1. Mô hình dự đoán trả lời điều gì?

Với đặc trưng đầu vào \(X=x\), mô hình dự đoán kết quả có thể ước lượng:

\[
m(x)=E[Y\mid X=x].
\]

Nếu \(Y\) là biến nhị phân, mô hình có thể ước lượng:

\[
P(Y=1\mid X=x).
\]

Ví dụ, mô hình dự đoán khả năng khách hàng mua hàng trong tuần tới dựa trên lịch sử mua, tần suất truy cập và loại thiết bị. Mô hình có thể đạt chất lượng dự đoán tốt bằng cách xếp hạng khách hàng có khả năng mua cao.

Tuy nhiên, xác suất đó phản ánh kết quả quan sát được trong môi trường dữ liệu hiện tại. Nếu một số khách hàng đã nhận mã giảm giá, kết quả của họ có thể đã chịu ảnh hưởng của mã. Mô hình dự đoán kết quả thông thường không tự tách riêng phần kết quả do can thiệp tạo ra.

### 2.2. Mô hình tác động trả lời điều gì?

Mô hình tác động hỏi: với cùng một nhóm đặc trưng trước can thiệp, kết quả kỳ vọng sẽ thay đổi bao nhiêu nếu thực hiện can thiệp so với không thực hiện?

Gọi \(W\) là biến can thiệp:

\[
W=
\begin{cases}
1,& \text{cá thể nhận can thiệp},\\
0,& \text{cá thể không nhận can thiệp}.
\end{cases}
\]

Ví dụ:

- \(W=1\): khách hàng nhận mã giảm giá.
- \(W=0\): khách hàng không nhận mã.
- \(Y=1\): khách hàng mua hàng trong khoảng thời gian xác định.
- \(Y=0\): khách hàng không mua hàng trong khoảng thời gian đó.

Mô hình tác động ước lượng chênh lệch kết quả giữa hai trạng thái can thiệp. Đại lượng này có ý nghĩa nhân quả chỉ khi thiết kế dữ liệu và các giả định nhận diện phù hợp.

### 2.3. Ví dụ: xác suất mua cao chưa chắc là tác động cao

Giả sử một thử nghiệm ngẫu nhiên cho thấy:

| Nhóm khách hàng | Tỷ lệ mua khi không nhận mã | Tỷ lệ mua khi nhận mã | Tác động tăng thêm |
| --- | ---: | ---: | ---: |
| Nhóm A: thường xuyên mua | 78% | 80% | +2 điểm phần trăm |
| Nhóm B: ít mua gần đây | 12% | 32% | +20 điểm phần trăm |

Nếu chỉ dự đoán xác suất mua sau chiến dịch, nhóm A có thể được xếp hạng cao hơn vì tỷ lệ mua của họ là 80%. Nhưng nếu mục tiêu là tạo ra đơn hàng tăng thêm, nhóm B có tác động ước lượng lớn hơn: 20 điểm phần trăm so với 2 điểm phần trăm.

Điều này cho thấy:

- **Propensity to buy** là xu hướng mua hàng.
- **Treatment effect** là phần thay đổi do can thiệp.
- Hai đại lượng có thể tương quan, nhưng không thể thay thế cho nhau.

Một chiến dịch tối ưu theo xác suất mua có thể gửi ưu đãi cho những người vốn đã mua. Một chiến dịch tối ưu theo tác động có thể tập trung vào những người có khả năng thay đổi hành vi nhờ ưu đãi.

## 3. Khung potential outcomes

### 3.1. Hai kết quả tiềm năng

Với mỗi cá thể \(i\), định nghĩa hai kết quả tiềm năng:

- \(Y_i(1)\): kết quả nếu cá thể nhận can thiệp.
- \(Y_i(0)\): kết quả nếu cá thể không nhận can thiệp.

Tác động điều trị cá thể (*Individual Treatment Effect — ITE*) là:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Nếu \(Y\) là doanh thu, ITE có thể biểu diễn số tiền doanh thu tăng hoặc giảm. Nếu \(Y\) là biến nhị phân, ITE biểu diễn chênh lệch kết quả theo thang xác suất hoặc giá trị 0/1.

### 3.2. Vấn đề cơ bản của suy luận nhân quả

Với cùng một cá thể tại cùng một thời điểm, ta chỉ quan sát được một trạng thái can thiệp. Kết quả thực tế là:

\[
Y_i=W_iY_i(1)+(1-W_i)Y_i(0).
\]

Nếu cá thể nhận can thiệp, ta quan sát \(Y_i(1)\) nhưng không quan sát \(Y_i(0)\). Nếu không nhận, ta quan sát \(Y_i(0)\) nhưng không quan sát \(Y_i(1)\).

Đây thường được gọi là **fundamental problem of causal inference**. Không có dữ liệu thông thường nào cho phép quan sát trực tiếp cả hai kết quả tiềm năng của cùng một người trong cùng một tình huống.

Do đó, không thể kiểm tra trực tiếp ITE thật của từng cá thể. Ta cần dùng nhóm so sánh, thiết kế thử nghiệm hoặc các giả định thống kê để ước lượng tác động trung bình cho một nhóm cá thể tương tự.

### 3.3. CATE là gì?

**Conditional Average Treatment Effect (CATE)** là tác động điều trị trung bình có điều kiện theo đặc trưng \(X=x\):

\[
\boxed{
\tau(x)=E[Y(1)-Y(0)\mid X=x]
}
\]

CATE trả lời câu hỏi:

> Trong nhóm cá thể có đặc trưng trước can thiệp gần với \(x\), kết quả trung bình sẽ thay đổi bao nhiêu nếu được can thiệp?

Ví dụ, \(X\) có thể gồm:

- Lịch sử mua hàng trước chiến dịch.
- Thời gian từ lần mua gần nhất.
- Số lần truy cập trong tháng trước.
- Nhóm tuổi hoặc khu vực nếu được phép và phù hợp mục tiêu.
- Mức chi tiêu trước can thiệp.

Nếu kết quả là xác suất mua hàng, CATE bằng 0,15 có thể được diễn giải là can thiệp làm tăng xác suất mua trung bình 15 điểm phần trăm trong nhóm có đặc trưng tương ứng, theo các giả định của thiết kế.

CATE là tác động trung bình có điều kiện của một nhóm, không phải tác động thật đã biết của từng cá thể. Hai người có cùng giá trị đặc trưng được mô hình dự đoán có thể vẫn có tác động cá thể khác nhau.

### 3.4. ATE và ATT

Từ CATE, có thể định nghĩa các đại lượng tổng hợp:

**Average Treatment Effect (ATE):**

\[
ATE=E[Y(1)-Y(0)]=E[\tau(X)].
\]

ATE là tác động trung bình trong quần thể mục tiêu.

**Average Treatment Effect on the Treated (ATT):**

\[
ATT=E[Y(1)-Y(0)\mid W=1].
\]

ATT là tác động trung bình trong nhóm thực sự nhận can thiệp.

ATE và ATT có thể khác nhau nếu nhóm được chọn nhận can thiệp khác với toàn bộ quần thể. Trung bình CATE theo phân phối đặc trưng của quần thể mục tiêu cho ATE; trung bình theo phân phối đặc trưng của nhóm được điều trị cho ATT, khi các điều kiện nhận diện phù hợp.

## 4. Liên hệ giữa CATE và hai mô hình kết quả

Đặt:

\[
\mu_1(x)=E[Y\mid W=1,X=x],
\]

\[
\mu_0(x)=E[Y\mid W=0,X=x].
\]

Nếu giả định nhận diện nhân quả được thỏa mãn, hai hàm kết quả này có thể được dùng để nhận diện hai kết quả tiềm năng có điều kiện:

\[
E[Y(1)\mid X=x]=\mu_1(x),
\]

\[
E[Y(0)\mid X=x]=\mu_0(x).
\]

Khi đó:

\[
\boxed{\tau(x)=\mu_1(x)-\mu_0(x)}
\]

Đây là nền tảng của nhiều phương pháp meta-learner: học kết quả kỳ vọng trong nhóm điều trị và nhóm đối chứng, sau đó lấy hiệu để ước lượng CATE.

Điều kiện nhận diện rất quan trọng. Nếu người nhận can thiệp vốn đã khác người không nhận ở những yếu tố liên quan đến kết quả mà mô hình không quan sát được, hiệu giữa hai nhóm có thể phản ánh cả tác động của can thiệp lẫn khác biệt nền.

### 4.1. Vì sao dự đoán Y có thể sai mục tiêu?

Theo quy tắc xác suất toàn phần:

\[
E[Y\mid X=x]
=
e(x)\mu_1(x)+(1-e(x))\mu_0(x),
\]

trong đó:

\[
e(x)=P(W=1\mid X=x)
\]

là propensity score, tức xác suất nhận can thiệp theo đặc trưng trước can thiệp.

Mô hình dự đoán kết quả quan sát có thể học giá trị trung bình pha trộn này. Nó không trực tiếp học hiệu \(\mu_1(x)-\mu_0(x)\).

Ngay cả khi mô hình dự đoán \(Y\) rất chính xác, nó vẫn có thể xếp hạng sai nhóm có tác động lớn. Độ chính xác dự đoán kết quả và độ chính xác ước lượng tác động là hai tiêu chí khác nhau.

## 5. Đặc trưng trước can thiệp và nguy cơ rò rỉ thông tin

### 5.1. Vì sao phải dùng đặc trưng trước can thiệp?

CATE theo \(X\) có ý nghĩa khi \(X\) mô tả trạng thái của cá thể trước khi nhận can thiệp. Các đặc trưng này có thể dùng để:

- Mô tả nhóm mục tiêu.
- Điều chỉnh khác biệt nền giữa nhóm điều trị và đối chứng.
- Tìm nhóm có tác động không đồng nhất.
- Ước lượng tác động cho một cá thể mới trước khi quyết định can thiệp.

Ví dụ trong chiến dịch giảm giá, các biến như số lần mua trong 90 ngày trước chiến dịch, chi tiêu trước chiến dịch và thời gian từ lần mua gần nhất là đặc trưng trước can thiệp.

### 5.2. Không dùng biến sau can thiệp một cách tùy tiện

Các biến được tạo ra sau can thiệp có thể là kết quả trung gian của chính can thiệp. Ví dụ:

- Số lần mở email sau khi gửi ưu đãi.
- Lượt truy cập sau khi nhận quảng cáo.
- Số lần sử dụng mã giảm giá.
- Mức chi tiêu sau khi nhận ưu đãi.

Nếu đưa các biến này vào mô hình CATE như đặc trưng điều chỉnh, ta có thể loại bỏ một phần tác động cần đo hoặc tạo thiên lệch do điều kiện hóa trên biến hậu can thiệp.

Một quy tắc an toàn là xác định rõ **thời điểm ra quyết định** và chỉ dùng thông tin đã có tại thời điểm đó. Nếu câu hỏi là “nên gửi ưu đãi cho ai hôm nay?”, không dùng dữ liệu phát sinh sau khi gửi ưu đãi để xây dựng đặc trưng quyết định.

### 5.3. Confounder, mediator và collider

- **Confounder:** biến trước can thiệp ảnh hưởng cả xác suất nhận can thiệp và kết quả. Bỏ sót confounder có thể gây nhiễu.
- **Mediator:** biến nằm trên đường truyền tác động từ can thiệp tới kết quả. Điều chỉnh mediator có thể làm thay đổi estimand, chẳng hạn từ tổng tác động sang một dạng tác động trực tiếp.
- **Collider:** biến chịu ảnh hưởng từ hai nguyên nhân; điều kiện hóa trên collider có thể mở ra mối liên hệ giả giữa các nguyên nhân.

Không phải biến trước can thiệp nào cũng cần đưa vào mô hình, và không phải biến sau can thiệp nào cũng luôn bị cấm trong mọi phân tích. Cần xác định estimand và cấu trúc nhân quả trước khi chọn tập đặc trưng.

## 6. Điều kiện để diễn giải CATE theo nghĩa nhân quả

Một mô hình linh hoạt không thể tự tạo ra nhận diện nhân quả nếu thiết kế dữ liệu không hỗ trợ. Các giả định phổ biến gồm:

### 6.1. Consistency và treatment được định nghĩa rõ

Kết quả quan sát của cá thể phải tương ứng với kết quả tiềm năng của trạng thái can thiệp thực tế:

\[
Y=Y(W).
\]

Cần định nghĩa rõ can thiệp là gì, liều lượng, thời điểm và thời gian theo dõi. Nếu “nhận ưu đãi” bao gồm nhiều loại ưu đãi rất khác nhau, treatment có thể không còn là một can thiệp thống nhất.

### 6.2. Không có nhiễu chưa đo lường có điều kiện (conditional exchangeability)

Một giả định thường dùng là:

\[
(Y(1),Y(0))\perp W\mid X.
\]

Nghĩa là sau khi điều kiện hóa trên các đặc trưng trước can thiệp \(X\), việc nhận can thiệp không còn liên quan với các kết quả tiềm năng chưa quan sát.

Trong thử nghiệm ngẫu nhiên có kiểm soát, việc phân bổ ngẫu nhiên giúp hỗ trợ giả định này theo thiết kế. Trong dữ liệu quan sát, giả định này khó kiểm chứng và có thể sai nếu còn confounder chưa được đo.

Ví dụ, nhóm marketing có thể gửi mã cho khách hàng mà nhân viên dự đoán sắp rời bỏ. Nếu mô hình không có dữ liệu về đánh giá nội bộ đó, khác biệt giữa nhóm nhận và không nhận mã có thể bị nhiễu.

### 6.3. Positivity hoặc overlap

Với mọi nhóm đặc trưng thuộc quần thể mục tiêu, cần có xác suất nhận và không nhận can thiệp đủ lớn:

\[
0<P(W=1\mid X=x)<1.
\]

Nếu một nhóm khách hàng luôn nhận ưu đãi và một nhóm khác không bao giờ nhận, dữ liệu không cung cấp đối chứng phù hợp để so sánh trong những nhóm đó.

Propensity score gần 0 hoặc 1 cho thấy overlap yếu. Khi đó ước lượng có thể bất ổn, phương sai lớn và phụ thuộc mạnh vào ngoại suy của mô hình.

### 6.4. Không có can thiệp chéo giữa các cá thể

Một giả định thường gặp là treatment của một cá thể không làm thay đổi kết quả của cá thể khác, hay không có interference đáng kể.

Giả định này có thể bị vi phạm trong mạng xã hội, thị trường cạnh tranh, chương trình giới thiệu bạn bè hoặc chiến dịch có hiệu ứng lan truyền. Nếu có spillover, cần định nghĩa treatment và estimand ở cấp nhóm hoặc mạng lưới phù hợp.

### 6.5. Thiết kế thời gian và đo lường nhất quán

Cần xác định:

- Thời điểm bắt đầu can thiệp.
- Cửa sổ đo kết quả.
- Đặc trưng nào đã được ghi nhận trước can thiệp.
- Cách xử lý đối tượng mất theo dõi hoặc không tuân thủ can thiệp.
- Quy tắc xác định nhóm điều trị và đối chứng.

Sai lệch thời gian có thể làm đặc trưng sau can thiệp lọt vào tập X hoặc làm kết quả của nhóm được đo trong khoảng thời gian khác nhau.

## 7. Các phương pháp ước lượng CATE

Các phương pháp thường kết hợp mô hình học máy cổ điển hoặc mô hình tổ hợp để học hàm kết quả, propensity score hoặc trực tiếp học dị biệt tác động.

### 7.1. T-learner

T-learner (*Two-model learner*) huấn luyện hai mô hình kết quả riêng:

- Mô hình \(\hat\mu_1(x)\) trên nhóm được điều trị.
- Mô hình \(\hat\mu_0(x)\) trên nhóm đối chứng.

Ước lượng:

\[
\hat\tau_T(x)=\hat\mu_1(x)-\hat\mu_0(x).
\]

**Ưu điểm:**

- Dễ hiểu và dễ triển khai.
- Có thể dùng các mô hình dự đoán quen thuộc như random forest, gradient boosting hoặc mô hình tuyến tính.
- Cho phép hai nhóm có quan hệ đặc trưng-kết quả khác nhau.

**Hạn chế:**

- Nếu một nhóm có ít mẫu, mô hình kết quả của nhóm đó có thể kém ổn định.
- Sai số của hai mô hình cộng dồn khi lấy hiệu.
- Mỗi mô hình có thể dự đoán tốt kết quả riêng nhưng hiệu giữa chúng vẫn sai.

T-learner là baseline hữu ích, nhưng không phải bảo đảm rằng CATE được ước lượng tốt.

### 7.2. S-learner

S-learner (*Single-model learner*) đưa biến treatment \(W\) vào cùng tập đặc trưng và huấn luyện một mô hình:

\[
\hat\mu(x,w)=\widehat{E}[Y\mid X=x,W=w].
\]

Sau đó dự đoán cùng một cá thể ở hai trạng thái:

\[
\hat\tau_S(x)=\hat\mu(x,1)-\hat\mu(x,0).
\]

**Ưu điểm:**

- Chỉ cần một mô hình kết quả.
- Có thể chia sẻ thông tin giữa hai nhóm điều trị và đối chứng.
- Có thể tiết kiệm dữ liệu khi số mẫu ở một nhóm ít.

**Hạn chế:**

- Nếu mô hình không học được tương tác giữa \(X\) và \(W\), tác động có thể bị xem như gần đồng nhất.
- Một mô hình quá mạnh về dự đoán kết quả có thể không chú ý đủ đến tương tác nhỏ nhưng quan trọng cho CATE.
- Cần biểu diễn treatment và các tương tác phù hợp với thuật toán.

### 7.3. X-learner

X-learner được thiết kế để khai thác sự khác biệt quy mô giữa nhóm điều trị và đối chứng.

Một quy trình khái quát:

1. Ước lượng \(\hat\mu_0(x)\) và \(\hat\mu_1(x)\).
2. Với nhóm điều trị, tạo pseudo-effect:
   \[
   D_i^{(1)}=Y_i-\hat\mu_0(X_i).
   \]
3. Với nhóm đối chứng, tạo pseudo-effect:
   \[
   D_i^{(0)}=\hat\mu_1(X_i)-Y_i.
   \]
4. Huấn luyện hai mô hình dự đoán pseudo-effect theo X.
5. Kết hợp hai mô hình hiệu ứng, thường có trọng số liên quan đến propensity score.

Ý tưởng là dùng mô hình kết quả của nhóm đối diện để ước lượng kết quả phản thực còn thiếu, rồi học trực tiếp hiệu ứng giả lập từ các mẫu có treatment tương ứng.

**Ưu điểm:** có thể hiệu quả khi quy mô hai nhóm rất khác nhau và một nhóm có nhiều dữ liệu hơn.

**Hạn chế:** pseudo-effect phụ thuộc chất lượng mô hình kết quả ban đầu; cách kết hợp phải được triển khai đúng theo định nghĩa propensity và nhóm dùng để huấn luyện từng mô hình.

### 7.4. R-learner

R-learner dùng kỹ thuật residualization để tách phần kết quả và treatment có thể giải thích bằng đặc trưng X.

Đặt:

\[
m(x)=E[Y\mid X=x], \qquad e(x)=P(W=1\mid X=x).
\]

R-learner tìm hàm \(\tau(x)\) bằng cách tối thiểu hóa một loss dạng:

\[
\sum_{i=1}^{n}
\left[
(Y_i-\hat m(X_i))-(W_i-\hat e(X_i))\tau(X_i)
\right]^2
+\lambda\mathcal{R}(\tau).
\]

Trong đó \(\mathcal{R}\) là khoản regularization để kiểm soát độ phức tạp của hàm tác động.

Phương pháp này giảm ảnh hưởng của phần kết quả và treatment được giải thích bởi X trước khi học tác động. Trong thực hành, các mô hình phụ \(\hat m\), \(\hat e\) nên được ước lượng bằng cross-fitting để giảm overfitting và tránh dùng dự đoán in-sample quá lạc quan.

### 7.5. Doubly robust learner

Một hướng khác tạo pseudo-outcome từ cả mô hình kết quả và propensity score. Với treatment nhị phân, một dạng pseudo-outcome doubly robust là:

\[
\begin{aligned}
\phi_i={}&\hat\mu_1(X_i)-\hat\mu_0(X_i)\\
&+\frac{W_i(Y_i-\hat\mu_1(X_i))}{\hat e(X_i)}\\
&-\frac{(1-W_i)(Y_i-\hat\mu_0(X_i))}{1-\hat e(X_i)}.
\end{aligned}
\]

Sau đó hồi quy \(\phi_i\) theo X để học CATE.

Tính chất doubly robust thường nói rằng ước lượng có thể nhất quán nếu một trong hai nhóm mô hình nuisance — mô hình kết quả hoặc propensity — được đặc tả đúng, cùng với các điều kiện chính quy và giả định nhận diện phù hợp. Điều này không có nghĩa phương pháp miễn nhiễm với confounding chưa đo lường, overlap kém hoặc mọi sai sót triển khai.

Khi dùng mô hình học máy linh hoạt cho các thành phần nuisance, cross-fitting là thực hành quan trọng để kiểm soát sai lệch do học trên cùng quan sát.

### 7.6. Causal forest

Causal forest mở rộng ý tưởng rừng ngẫu nhiên để tìm các vùng đặc trưng có tác động điều trị khác nhau. Thay vì chỉ chọn phép chia làm giảm sai số dự đoán Y, cây nhân quả tìm cách phát hiện sự dị biệt của tác động giữa các nhóm.

Các triển khai hiện đại thường kết hợp:

- Nhiều cây để giảm phương sai.
- Chia mẫu trung thực (*honest splitting*): dùng các phần dữ liệu khác nhau cho lựa chọn cấu trúc và ước lượng giá trị tại lá.
- Điều kiện địa phương hoặc moment condition để ước lượng tác động.
- Điều chỉnh nuisance như propensity score hoặc hàm kết quả trong một số biến thể.

Causal forest có thể ước lượng CATE linh hoạt khi quan hệ tác động phi tuyến và có tương tác phức tạp. Tuy nhiên, rừng ngẫu nhiên dự đoán kết quả thông thường không tự trở thành causal forest chỉ vì nó cũng là một ensemble của cây.

### 7.7. Uplift modeling

Trong marketing, **uplift modeling** thường tập trung vào mức tăng xác suất phản hồi do can thiệp. Với kết quả nhị phân, uplift theo nhóm đặc trưng có thể được biểu diễn như:

\[
U(x)=P(Y=1\mid W=1,X=x)-P(Y=1\mid W=0,X=x),
\]

dưới các giả định nhận diện thích hợp.

Uplift giúp ưu tiên người có khả năng phản hồi tăng thêm nhờ chiến dịch. Đây là ứng dụng gần gũi của CATE khi kết quả là nhị phân.

## 8. Vai trò của mô hình tổ hợp

Các thuật toán tổ hợp có thể được sử dụng ở nhiều thành phần của quy trình CATE:

- Random forest hoặc gradient boosting để ước lượng \(\mu_0(x)\) và \(\mu_1(x)\).
- Mô hình tổ hợp để ước lượng propensity score \(e(x)\).
- Causal forest để học trực tiếp sự dị biệt của tác động.
- Mô hình linh hoạt trong X-learner, R-learner hoặc doubly robust learner.

Cần phân biệt hai việc:

1. Dùng ensemble để dự đoán kết quả quan sát.
2. Dùng phương pháp nhân quả có cấu trúc để biến dự đoán đó thành ước lượng tác động.

Một random forest có thể dự đoán doanh thu tốt nhưng vẫn ước lượng tác động kém nếu nhóm điều trị và đối chứng khác nhau do confounding, hoặc nếu mô hình không học được phần tương tác treatment-feature.

Ensemble có thể giảm phương sai và mô tả quan hệ phi tuyến, nhưng không tự bảo đảm giả định nhân quả. Chất lượng dữ liệu, thiết kế treatment và overlap vẫn là nền tảng.

## 9. Thiết kế dữ liệu và quy trình huấn luyện

### 9.1. Bảng dữ liệu tối thiểu

Một tập dữ liệu CATE thường cần:

| Cột | Ý nghĩa |
| --- | --- |
| ID | Mã cá thể hoặc đơn vị phân tích |
| X | Các đặc trưng đo trước can thiệp |
| W | Trạng thái điều trị: 0 hoặc 1 |
| Y | Kết quả đo trong cửa sổ đã xác định |
| time | Thời điểm đo hoặc thời điểm bắt đầu can thiệp nếu cần |

Cần xác định đơn vị phân tích. Nếu treatment được phân bổ ở cấp cửa hàng nhưng dữ liệu có nhiều giao dịch trong mỗi cửa hàng, không thể coi các giao dịch là quan sát độc lập mà bỏ qua cấu trúc phân cụm.

### 9.2. Chọn đặc trưng trước can thiệp

Ví dụ chiến dịch giảm giá:

- Tổng số đơn trong 90 ngày trước chiến dịch.
- Tổng chi tiêu trước chiến dịch.
- Số ngày từ lần mua gần nhất.
- Số lần truy cập trước chiến dịch.
- Nhóm khách hàng được xác định trước khi phân bổ treatment.

Không đưa số lượt mở email sau khi nhận mã vào X nếu mục tiêu là quyết định gửi mã từ đầu. Biến đó có thể là mediator hoặc biến hậu can thiệp.

### 9.3. Chia dữ liệu

Tùy thiết kế, có thể dùng:

- Random split có stratification theo treatment.
- Group split nếu nhiều quan sát thuộc cùng một cá thể, cửa hàng hoặc cụm.
- Temporal split nếu muốn đánh giá khả năng áp dụng cho giai đoạn tương lai.

Với thử nghiệm ngẫu nhiên, cần giữ nguyên cấu trúc phân tầng hoặc phân cụm của thiết kế khi chia dữ liệu. Với dữ liệu quan sát, phải kiểm tra overlap trong các partition.

### 9.4. Cross-fitting

Trong các phương pháp dùng mô hình phụ, chẳng hạn R-learner hoặc doubly robust learner, có thể chia training data thành các fold:

1. Fit nuisance models trên các fold khác.
2. Tạo dự đoán out-of-fold cho mỗi mẫu.
3. Dùng các dự đoán này để xây dựng residual hoặc pseudo-outcome.
4. Fit mô hình CATE trên dữ liệu đã tạo.

Cross-fitting giúp giảm việc một quan sát được dùng để vừa fit mô hình phụ vừa tạo residual cho chính nó. Nó không thay thế các giả định nhận diện nhân quả và không tự khắc phục dữ liệu thiếu overlap.

## 10. Đánh giá mô hình CATE

Đánh giá CATE khó hơn đánh giá dự đoán thông thường vì không quan sát được cả hai kết quả tiềm năng của từng cá thể.

### 10.1. Vì sao RMSE dự đoán Y chưa đủ?

Một mô hình có RMSE thấp khi dự đoán Y có thể chỉ học tốt mức kết quả nền. Mô hình đó chưa chắc xếp hạng đúng các nhóm có tác động điều trị lớn.

Ví dụ, nếu nhóm khách hàng trung thành luôn mua hàng dù có ưu đãi hay không, mô hình dự đoán mua hàng sẽ rất tốt cho nhóm này. Nhưng nếu ưu đãi không làm thay đổi hành vi của họ, họ không phải nhóm có uplift cao.

### 10.2. PEHE trong dữ liệu mô phỏng

Nếu dữ liệu mô phỏng cung cấp cả \(Y(1)\) và \(Y(0)\), ta biết tác động thật:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Có thể tính sai số PEHE:

\[
PEHE=
\sqrt{
\frac{1}{n}\sum_{i=1}^{n}
(\hat\tau(X_i)-\tau_i)^2
}.
\]

PEHE hữu ích trong benchmark mô phỏng hoặc dữ liệu bán tổng hợp có ground truth. Với dữ liệu thực, không thể tính trực tiếp PEHE cá thể vì không quan sát được cả hai kết quả tiềm năng.

### 10.3. Đánh giá bằng thử nghiệm ngẫu nhiên

Nếu có holdout ngẫu nhiên hoặc RCT, có thể:

- Chia nhóm theo mức CATE dự đoán.
- So sánh tỷ lệ kết quả giữa treatment và control trong từng nhóm.
- Kiểm tra xem các nhóm được dự đoán có uplift cao có thật sự thể hiện chênh lệch lớn hơn không.
- Ước lượng tác động trung bình theo decile hoặc quantile của điểm CATE.

Đây là cách kiểm tra calibration theo nhóm. Mỗi nhóm cần đủ mẫu ở cả treatment và control để chênh lệch ước lượng có ý nghĩa.

### 10.4. Uplift curve, Qini và AUUC

Trong bài toán uplift, có thể xếp hạng cá thể theo CATE dự đoán rồi đánh giá tác động tăng thêm khi chọn dần các cá thể đứng đầu.

- **Uplift curve:** mô tả tác động tăng thêm tích lũy theo tỷ lệ quần thể được chọn.
- **Qini curve / Qini coefficient:** so sánh mức tăng thêm tích lũy với một đường baseline theo định nghĩa của phương pháp.
- **AUUC:** diện tích dưới uplift curve, với cách tính phụ thuộc quy ước triển khai.

Các metric này thường cần dữ liệu treatment/control đáng tin cậy và cách ước lượng uplift phù hợp. Cần ghi rõ quy ước, baseline và cách chuẩn hóa khi so sánh giữa các bộ dữ liệu.

### 10.5. Policy value

Nếu mục tiêu là chọn ai sẽ được can thiệp, có thể đánh giá chính sách \(\pi(X)\), trong đó \(\pi(X)=1\) nghĩa là chính sách chọn can thiệp.

Policy value là kết quả kỳ vọng khi áp dụng chính sách đó:

\[
V(\pi)=E[Y(\pi(X))].
\]

Có thể so sánh chính sách dựa trên CATE với các baseline:

- Không can thiệp ai.
- Can thiệp tất cả.
- Chọn ngẫu nhiên cùng ngân sách.
- Chọn theo xác suất kết quả dự đoán.
- Chọn theo CATE dự đoán.

Trong RCT hoặc với dữ liệu có xác suất phân bổ đã biết, có thể dùng các ước lượng policy value dựa trên propensity hoặc inverse probability weighting. Cần tính cả chi phí can thiệp nếu mục tiêu là lợi ích ròng.

## 11. Ví dụ Python: T-learner trên dữ liệu mô phỏng

Ví dụ dưới đây tạo một thử nghiệm ngẫu nhiên với tác động không đồng nhất. Hai mô hình RandomForestRegressor được huấn luyện riêng trên nhóm điều trị và đối chứng. Hiệu hai dự đoán là ước lượng CATE.

Trong dữ liệu mô phỏng, ta biết công thức tác động thật nên có thể tính PEHE để minh họa. Với dữ liệu thực, không có cột tác động thật để tính metric này.

~~~python
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n_samples = 6000

X = rng.normal(size=(n_samples, 4))

# Tác động thay đổi theo đặc trưng trước can thiệp.
tau_true = (
    0.5
    + 1.0 * (X[:, 0] > 0)
    - 0.4 * X[:, 1]
)

# Kết quả nền nếu không nhận can thiệp.
mu0 = (
    1.0
    + 0.7 * X[:, 0]
    - 0.3 * X[:, 1]
    + 0.2 * X[:, 2] ** 2
)

# Thử nghiệm ngẫu nhiên: mỗi cá thể có xác suất nhận treatment là 0.5.
W = rng.binomial(1, 0.5, size=n_samples)

# Chỉ quan sát kết quả ứng với treatment thực tế.
Y = (
    mu0
    + W * tau_true
    + rng.normal(0, 1, size=n_samples)
)

(
    X_train,
    X_test,
    W_train,
    W_test,
    Y_train,
    _Y_test,
    _tau_train,
    tau_test,
) = train_test_split(
    X,
    W,
    Y,
    tau_true,
    test_size=0.25,
    random_state=42,
    stratify=W,
)

model_control = RandomForestRegressor(
    n_estimators=300,
    min_samples_leaf=20,
    random_state=42,
    n_jobs=-1,
)

model_treated = RandomForestRegressor(
    n_estimators=300,
    min_samples_leaf=20,
    random_state=43,
    n_jobs=-1,
)

control_mask = W_train == 0
treated_mask = W_train == 1

model_control.fit(
    X_train[control_mask],
    Y_train[control_mask],
)

model_treated.fit(
    X_train[treated_mask],
    Y_train[treated_mask],
)

mu0_hat = model_control.predict(X_test)
mu1_hat = model_treated.predict(X_test)

cate_hat = mu1_hat - mu0_hat

print("Estimated CATE for first 10 samples:")
print(cate_hat[:10])

# Chỉ dùng được vì dữ liệu mô phỏng có tác động thật đã biết.
pehe = np.sqrt(np.mean((cate_hat - tau_test) ** 2))
print("PEHE on simulated test data:", pehe)
~~~

### 11.1. Diễn giải ví dụ

- Hai random forest học hàm kết quả riêng cho nhóm control và treatment.
- CATE được ước lượng bằng hiệu dự đoán giữa hai trạng thái.
- Treatment được phân bổ ngẫu nhiên nên ví dụ minh họa không có confounding do lựa chọn treatment theo X.
- PEHE chỉ được tính vì công thức sinh dữ liệu cho phép biết tác động thật.
- Random forest có thể làm mượt các biến động nhỏ; độ sâu cây, số cây và kích thước lá ảnh hưởng đến bias-variance của CATE.
- Ví dụ không tạo khoảng tin cậy và không chứng minh mô hình sẽ hoạt động tốt trên dữ liệu quan sát thực tế.

### 11.2. Áp dụng cho dữ liệu thực

Khi dùng dữ liệu thực, cần có cột treatment và kết quả quan sát, nhưng không có cột CATE thật. Hãy:

1. Xác định thời điểm can thiệp và cửa sổ kết quả.
2. Chỉ dùng đặc trưng trước can thiệp.
3. Xác định thiết kế ngẫu nhiên hay quan sát.
4. Kiểm tra confounder và overlap.
5. Dùng validation/cross-fitting để chọn mô hình.
6. Đánh giá theo nhóm bằng RCT hoặc phương pháp policy evaluation phù hợp.
7. Báo cáo bất định và giới hạn nhận diện.

## 12. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng xác suất mua để thay cho uplift | Khả năng mua cao không có nghĩa ưu đãi tạo ra mức tăng cao | Ước lượng chênh lệch kết quả giữa hai trạng thái treatment |
| Gọi dự đoán Y là CATE | Mô hình dự đoán kết quả quan sát không tách tác động can thiệp | Định nghĩa estimand và potential outcomes trước |
| Nghĩ có thể quan sát ITE thật | Mỗi cá thể chỉ quan sát một kết quả tiềm năng | Ước lượng tác động trung bình theo nhóm hoặc dùng dữ liệu mô phỏng |
| Dùng đặc trưng sau can thiệp | Có thể điều chỉnh mất mediator hoặc gây leakage | Chốt thời điểm quyết định và dùng X trước can thiệp |
| Bỏ qua confounding | Chênh lệch treatment/control có thể do khác biệt nền | Thiết kế RCT hoặc nêu rõ giả định điều chỉnh confounder |
| Không kiểm tra overlap | Có thể ngoại suy ở vùng gần như chỉ có treatment hoặc control | Xem phân phối propensity và giới hạn quần thể mục tiêu |
| Nghĩ random forest thông thường là causal forest | Rừng dự đoán Y không tự học estimand nhân quả | Dùng learner hoặc estimator được thiết kế cho treatment effect |
| Đánh giá CATE bằng RMSE của Y | Sai số dự đoán kết quả không đo trực tiếp sai số tác động | Dùng RCT, uplift/policy evaluation hoặc PEHE trong mô phỏng |
| Tính PEHE trên dữ liệu thực | Không quan sát được cả hai potential outcomes | Chỉ dùng PEHE khi có ground truth mô phỏng hoặc bán tổng hợp |
| Bỏ qua bất định của CATE | Ước lượng theo nhóm nhỏ có thể rất nhiễu | Báo cáo khoảng tin cậy hoặc độ bất định phù hợp |

## 13. Quy trình thực hành đề xuất

1. **Định nghĩa can thiệp:** mô tả treatment, đối chứng, liều lượng, thời điểm và thời gian theo dõi.
2. **Định nghĩa kết quả:** chọn outcome và cửa sổ đo nhất quán.
3. **Chọn estimand:** xác định cần ATE, ATT hay CATE cho quần thể nào.
4. **Xây dựng X trước can thiệp:** chỉ dùng thông tin có sẵn tại thời điểm quyết định.
5. **Kiểm tra thiết kế:** xác định RCT hay dữ liệu quan sát, confounder và cấu trúc phân cụm.
6. **Kiểm tra overlap:** xem propensity score và vùng đặc trưng thiếu đối chứng.
7. **Xây baseline:** bắt đầu với T-learner hoặc S-learner và mô hình đơn giản.
8. **Thử phương pháp khác:** so sánh X-learner, R-learner, doubly robust learner hoặc causal forest nếu phù hợp.
9. **Cross-fitting:** dùng cho các mô hình nuisance khi phương pháp yêu cầu hoặc hưởng lợi từ out-of-fold prediction.
10. **Đánh giá:** dùng thử nghiệm holdout, calibration theo nhóm, uplift curve hoặc policy value.
11. **Phân tích dị biệt:** xem CATE theo nhóm và kiểm tra độ bất định.
12. **Triển khai chính sách:** cân nhắc chi phí, ngân sách, rủi ro và giám sát hiệu quả theo thời gian.

## 14. Bài tập tự luyện

### Bài 1 — Phân biệt prediction và CATE

Một mô hình dự đoán khả năng mua hàng sau chiến dịch của khách hàng A là 0,9 và khách hàng B là 0,4.

1. Có thể kết luận khách hàng A hưởng lợi từ mã giảm giá nhiều hơn B không?
2. Cần ước lượng thêm những đại lượng nào để trả lời câu hỏi tác động?
3. Vì sao hai khách hàng có xác suất mua cao nhất chưa chắc là nhóm nên nhận ưu đãi?

### Bài 2 — Tính CATE từ hai hàm kết quả

Một mô hình ước lượng cho một nhóm đặc trưng:

\[
\hat\mu_1(x)=0,42,\qquad \hat\mu_0(x)=0,27.
\]

1. Tính CATE ước lượng.
2. Diễn giải kết quả theo điểm phần trăm.
3. Kết quả này có chứng minh tác động nhân quả nếu dữ liệu có confounding chưa đo lường không?

### Bài 3 — Potential outcomes

Một cá thể có kết quả tiềm năng:

\[
Y(1)=120,\qquad Y(0)=90.
\]

Trong dữ liệu thực tế cá thể nhận treatment.

1. Kết quả nào được quan sát?
2. Kết quả nào không được quan sát?
3. ITE thật bằng bao nhiêu trong ví dụ giả định?
4. Vì sao không thể tính ITE thật như vậy cho từng cá thể trong dữ liệu thực?

### Bài 4 — Nhận diện leakage

Một nhóm muốn dự đoán tác động của email quảng cáo. Họ đưa số lần mở email sau khi gửi vào tập đặc trưng X.

1. Vì sao đây là vấn đề?
2. Biến đó có thể đóng vai trò gì trong đường truyền tác động?
3. Hãy nêu ba đặc trưng trước can thiệp phù hợp hơn.

### Bài 5 — Chọn phương pháp

Một thử nghiệm có 10.000 cá thể đối chứng nhưng chỉ 1.000 cá thể được điều trị. Nhóm muốn ước lượng CATE và cân nhắc T-learner, X-learner.

1. T-learner có thể gặp hạn chế nào?
2. Vì sao X-learner có thể đáng thử?
3. Có thể bỏ qua kiểm tra overlap và đánh giá không?

### Đáp án tự đối chiếu

**Bài 1:** Không thể kết luận A có tác động cao hơn chỉ từ xác suất mua sau chiến dịch. Cần ước lượng kết quả kỳ vọng ở cả hai trạng thái, \(\mu_1(x)\) và \(\mu_0(x)\), rồi lấy hiệu. A có thể vốn đã mua dù không nhận ưu đãi; B có thể thay đổi hành vi mạnh hơn khi được can thiệp.

**Bài 2:**

\[
\hat\tau(x)=0,42-0,27=0,15.
\]

Tác động ước lượng là tăng 15 điểm phần trăm trong xác suất kết quả dương của nhóm đặc trưng đó. Nếu có confounding chưa đo lường, hiệu hai hàm kết quả có thể không được nhận diện nhân quả.

**Bài 3:** Quan sát \(Y(1)=120\) vì cá thể nhận treatment; \(Y(0)=90\) không được quan sát. Trong ví dụ giả định, ITE bằng 30. Trong dữ liệu thực, kết quả phản thực không xuất hiện nên phải ước lượng từ nhóm so sánh và các giả định.

**Bài 4:** Số lần mở email xảy ra sau treatment, có thể là mediator và chưa tồn tại tại thời điểm quyết định gửi. Dùng nó có thể làm rò rỉ thông tin sau can thiệp hoặc loại bỏ một phần tác động cần đo. Các biến trước can thiệp có thể là số lần mở email trong chiến dịch trước, số lần mua 90 ngày trước và thời gian từ lần mua gần nhất trước chiến dịch.

**Bài 5:** T-learner phải học mô hình kết quả trên nhóm điều trị nhỏ hơn, nên mô hình \(\hat\mu_1\) có thể có phương sai cao. X-learner dùng mô hình kết quả của nhóm đối diện để tạo pseudo-effect, rồi học tác động riêng theo nhóm; kết hợp propensity có thể tận dụng sự chênh lệch quy mô. Tuy vậy, vẫn phải kiểm tra overlap, chất lượng mô hình nuisance và đánh giá trên validation hoặc thử nghiệm độc lập.

## 15. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Outcome prediction** | Ước lượng kết quả quan sát có điều kiện theo đặc trưng. |
| **Potential outcomes** | Hai kết quả tiềm năng \(Y(1)\) và \(Y(0)\) dưới hai trạng thái treatment. |
| **ITE** | Chênh lệch kết quả tiềm năng của một cá thể; không quan sát trực tiếp được. |
| **CATE** | Tác động trung bình có điều kiện theo đặc trưng trước can thiệp. |
| **ATE** | Tác động trung bình trên quần thể mục tiêu. |
| **ATT** | Tác động trung bình trong nhóm thực sự được điều trị. |
| **Propensity score** | Xác suất nhận treatment theo đặc trưng trước can thiệp. |
| **Confounding** | Yếu tố ảnh hưởng cả treatment và outcome, làm nhiễu chênh lệch quan sát. |
| **Overlap** | Mỗi nhóm đặc trưng có khả năng nhận cả treatment và control. |
| **T-learner** | Hai mô hình kết quả riêng cho treatment và control. |
| **S-learner** | Một mô hình kết quả có thêm biến treatment. |
| **X-learner** | Học pseudo-effect và kết hợp mô hình hiệu ứng theo propensity. |
| **R-learner** | Residualize outcome và treatment trước khi học CATE. |
| **Causal forest** | Rừng cây được thiết kế để ước lượng tác động không đồng nhất. |
| **Uplift** | Mức tăng kết quả do can thiệp trong một nhóm. |
| **Cross-fitting** | Tạo dự đoán out-of-fold cho các thành phần nuisance để giảm overfitting. |
| **Policy value** | Kết quả kỳ vọng khi áp dụng một chính sách phân bổ can thiệp. |

**Kết luận:** Dự đoán kết quả cho biết ai có khả năng đạt kết quả, còn CATE ước lượng mức thay đổi kết quả kỳ vọng do can thiệp trong nhóm có đặc trưng trước can thiệp tương tự. CATE dựa trên khung potential outcomes, cần xác định rõ treatment, outcome, thời điểm đo và các giả định như consistency, conditional exchangeability, positivity và không có interference. T-learner, S-learner, X-learner, R-learner, doubly robust learner và causal forest là những cách kết hợp mô hình học máy để ước lượng tác động không đồng nhất. Đánh giá CATE cần dữ liệu thử nghiệm hoặc phương pháp policy/uplift phù hợp; độ chính xác dự đoán Y không thay thế được bằng chứng về tác động nhân quả.
