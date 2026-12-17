# Thiết kế đặc trưng cục bộ và đặc trưng chuyển trạng thái

## 1. Vì sao cần thiết kế đặc trưng cho dữ liệu chuỗi?

Trong dữ liệu chuỗi, thứ tự quan sát mang thông tin. Hai bản ghi có cùng giá trị tổng thể nhưng xuất hiện theo thứ tự khác nhau có thể mô tả hai hành vi hoàn toàn khác nhau.

Ví dụ:

- Máy công nghiệp chuyển từ chạy ổn định sang rung mạnh rồi dừng.
- Người dùng xem trang sản phẩm, thêm hàng vào giỏ rồi thanh toán.
- Đơn hàng đi qua các trạng thái mới tạo, chờ xác nhận, đang giao và hoàn tất.
- Cảm biến ghi nhận nhiệt độ, áp suất và độ rung theo từng khoảng thời gian.
- Một hệ thống nhận chuỗi sự kiện đăng nhập, truy vấn, cập nhật và đăng xuất.

Nếu chỉ tính trung bình hoặc tổng số lần xuất hiện trên toàn bộ chuỗi, ta có thể bỏ mất thứ tự, thời điểm và cách các sự kiện nối tiếp nhau.

**Đặc trưng cục bộ** mô tả tín hiệu trong một vùng thời gian hoặc một cửa sổ quan sát gần thời điểm cần dự báo. **Đặc trưng chuyển trạng thái** mô tả quan hệ giữa trạng thái trước và trạng thái sau, tần suất chuyển tiếp, hướng chuyển, thời lượng lưu lại và các mẫu chuyển tiếp lặp lại.

Hai nhóm đặc trưng này bổ sung cho nhau:

- Đặc trưng cục bộ trả lời: gần đây điều gì đã xảy ra và tín hiệu biến thiên ra sao?
- Đặc trưng chuyển trạng thái trả lời: hệ thống đang chuyển theo hướng nào và thường đi qua những trạng thái nào?

Trong mô-đun **AI_MACHINE_LEARNING**, thiết kế đặc trưng là bước chuyển dữ liệu thực tế thành biểu diễn mà mô hình có thể học. Với dữ liệu chuỗi, đặc trưng cần giữ thông tin theo thời gian, phản ánh đúng trạng thái có thể biết tại thời điểm dự báo và tránh rò rỉ thông tin tương lai.

Sau bài học, bạn có thể:

- Phân biệt đặc trưng cục bộ và đặc trưng chuyển trạng thái.
- Xác định cửa sổ quan sát phù hợp với mục tiêu và tần suất dữ liệu.
- Tạo thống kê cục bộ từ giá trị, sai phân và tín hiệu cảm biến.
- Biểu diễn trạng thái, chuyển tiếp, n-gram và thời lượng ở trạng thái.
- Xây dựng đặc trưng chuyển tiếp từ chuỗi sự kiện hoặc chuỗi trạng thái.
- Xử lý riêng từng chuỗi và giữ ranh giới giữa các đối tượng.
- Tránh dùng cửa sổ tương lai hoặc trạng thái chưa quan sát khi dự báo.
- Đánh giá giá trị của từng nhóm đặc trưng bằng validation theo thời gian.
- Triển khai ví dụ tạo đặc trưng bằng pandas và scikit-learn.

## 2. Hai góc nhìn về một chuỗi

### 2.1. Đặc trưng cục bộ

Đặc trưng cục bộ được tính từ một cửa sổ nhỏ quanh thời điểm quan tâm. Với chuỗi số \(x_t\), cửa sổ quá khứ dài \(w\) tại thời điểm \(t\) có thể là:

\[
W_t=(x_{t-w+1},\ldots,x_{t-1},x_t).
\]

Từ cửa sổ này có thể tính:

- Giá trị cuối cùng.
- Trung bình và trung vị.
- Độ lệch chuẩn.
- Min, max và biên độ.
- Tổng hoặc số lần vượt ngưỡng.
- Sai phân và tốc độ thay đổi.
- Độ dốc tuyến tính.
- Phân vị và các thống kê robust.

Các đặc trưng này giúp mô hình hiểu mức độ, xu hướng và biến động gần đây.

### 2.2. Đặc trưng chuyển trạng thái

Nếu chuỗi được biểu diễn thành trạng thái rời rạc:

\[
S_1,S_2,\ldots,S_t,
\]

ta có thể tạo đặc trưng mô tả các cặp chuyển tiếp:

\[
(S_{t-1},S_t).
\]

Ví dụ:

- Bình thường → Cảnh báo.
- Cảnh báo → Bình thường.
- Cảnh báo → Lỗi.
- Lỗi → Bảo trì.

Các đặc trưng chuyển trạng thái có thể gồm:

- Trạng thái hiện tại.
- Trạng thái trước đó.
- Cặp trạng thái trước-sau.
- Số lần chuyển tiếp trong cửa sổ.
- Tỷ lệ từng loại chuyển tiếp.
- Số bước kể từ lần chuyển gần nhất.
- Thời lượng ở trạng thái hiện tại.
- Số lần chuyển qua lại giữa hai trạng thái.
- Mẫu trạng thái liên tiếp có độ dài cố định.

### 2.3. Ví dụ hai góc nhìn bổ sung

Giả sử cảm biến máy có chuỗi:

| Thời điểm | Nhiệt độ | Trạng thái |
| --- | ---: | --- |
| 1 | 60 | Bình thường |
| 2 | 62 | Bình thường |
| 3 | 68 | Cảnh báo |
| 4 | 75 | Cảnh báo |
| 5 | 82 | Lỗi |

Đặc trưng cục bộ ở thời điểm 5 có thể là:

- Nhiệt độ hiện tại: 82.
- Trung bình ba bước gần nhất: 75.
- Độ tăng so với bước trước: 7.
- Độ lệch chuẩn trong cửa sổ.

Đặc trưng chuyển trạng thái có thể là:

- Trạng thái hiện tại: Lỗi.
- Trạng thái trước: Cảnh báo.
- Chuyển tiếp gần nhất: Cảnh báo → Lỗi.
- Số lần chuyển vào trạng thái Cảnh báo trong 4 bước gần nhất.
- Số bước kể từ khi vào trạng thái Cảnh báo.

Nhóm cục bộ mô tả mức nhiệt và xu hướng; nhóm chuyển trạng thái mô tả tiến trình vận hành.

## 3. Xác định cửa sổ cục bộ

### 3.1. Cửa sổ trượt

Cửa sổ trượt (*sliding window*) lấy một đoạn liên tiếp có độ dài cố định:

\[
W_t=(x_{t-w+1},\ldots,x_t).
\]

Sau mỗi bước, cửa sổ dịch một vị trí. Cách này phù hợp khi cần cập nhật đặc trưng liên tục theo thời gian.

Ví dụ:

- Cửa sổ 5 mẫu cho tín hiệu cảm biến.
- Cửa sổ 24 giờ cho dữ liệu theo giờ.
- Cửa sổ 7 ngày cho nhu cầu theo ngày.

### 3.2. Cửa sổ theo thời lượng

Nếu timestamp không đều, cửa sổ theo số hàng có thể đại diện cho những khoảng thời gian rất khác nhau. Khi đó có thể dùng cửa sổ theo thời lượng, ví dụ 30 phút gần nhất hoặc 7 ngày gần nhất.

Cần phân biệt:

- Cửa sổ 10 quan sát: chứa 10 bản ghi gần nhất.
- Cửa sổ 10 phút: chứa mọi bản ghi trong khoảng 10 phút trước origin.

Hai cách chỉ tương đương khi tần suất quan sát đều.

### 3.3. Cửa sổ quá khứ, trung tâm và tương lai

Có ba kiểu cửa sổ thường gặp:

- **Trailing window:** kết thúc tại thời điểm hiện tại, chỉ dùng quá khứ và hiện tại.
- **Centered window:** đối xứng quanh thời điểm quan tâm, có thể dùng cả dữ liệu trước và sau.
- **Forward window:** bắt đầu tại thời điểm hiện tại và nhìn về tương lai.

Trong dự báo trực tuyến, trailing window thường là lựa chọn an toàn. Centered hoặc forward window chỉ hợp lệ khi nhiệm vụ là phân tích ngoại tuyến và toàn bộ cửa sổ đã quan sát được tại thời điểm gán nhãn. Không được dùng chúng làm feature cho dự báo tương lai nếu cửa sổ chứa dữ liệu chưa có tại forecast origin.

### 3.4. Chọn độ dài cửa sổ

Cửa sổ ngắn:

- Phản ứng nhanh với thay đổi.
- Giữ được sự kiện cục bộ.
- Nhạy với nhiễu và dao động ngẫu nhiên.

Cửa sổ dài:

- Làm mượt nhiễu.
- Mô tả mức nền và chu kỳ dài hơn.
- Có thể che khuất sự kiện ngắn hoặc phản ứng chậm với thay đổi chế độ.

Nên thử nhiều độ dài có ý nghĩa nghiệp vụ, chẳng hạn 5, 15 và 60 mẫu hoặc 1 giờ, 6 giờ và 24 giờ. Chọn bằng validation theo thời gian, không chọn chỉ vì kết quả trên test.

## 4. Đặc trưng cục bộ cho tín hiệu số

### 4.1. Giá trị hiện tại và các độ trễ

Với chuỗi số \(x_t\), các lag:

\[
x_t,x_{t-1},x_{t-2},\ldots,x_{t-k}
\]

mô tả mức hiện tại và lịch sử gần nhất. Giá trị hiện tại chỉ hợp lệ nếu đã được quan sát tại thời điểm tạo feature.

Lag có thể giúp mô hình học:

- Tính liên tục của tín hiệu.
- Tác động trễ.
- Chu kỳ ngắn.
- Thay đổi từ bước này sang bước khác.

### 4.2. Thống kê trong cửa sổ

Với cửa sổ \(W_t\), các thống kê thường dùng:

**Trung bình:**

\[
\mu_t=\frac{1}{w}\sum_{i=0}^{w-1}x_{t-i}.
\]

**Độ lệch chuẩn:**

\[
\sigma_t=
\sqrt{\frac{1}{w-1}
\sum_{i=0}^{w-1}(x_{t-i}-\mu_t)^2}.
\]

**Biên độ:**

\[
range_t=\max(W_t)-\min(W_t).
\]

**Trung vị:**

\[
median_t=\operatorname{median}(W_t).
\]

Mean nhạy với ngoại lai; median và quantile có thể bền vững hơn khi tín hiệu có spike.

### 4.3. Sai phân và tốc độ thay đổi

Sai phân bậc một:

\[
\Delta x_t=x_t-x_{t-1}.
\]

Sai phân bậc hai:

\[
\Delta^2x_t=\Delta x_t-\Delta x_{t-1}.
\]

Sai phân bậc một mô tả thay đổi gần nhất; sai phân bậc hai mô tả sự thay đổi của tốc độ thay đổi.

Nếu khoảng thời gian giữa các mẫu khác nhau, tốc độ thay đổi nên được chuẩn hóa theo thời lượng:

\[
rate_t=\frac{x_t-x_{t-1}}{time_t-time_{t-1}}.
\]

### 4.4. Độ dốc cục bộ

Có thể fit đường thẳng trên cửa sổ:

\[
x_{t-i}\approx \beta_0+\beta_1 i.
\]

Hệ số \(\beta_1\) biểu diễn xu hướng tăng hoặc giảm cục bộ. Độ dốc giúp phân biệt:

- Giá trị cao nhưng đang giảm.
- Giá trị trung bình nhưng đang tăng nhanh.
- Giá trị ổn định trong một khoảng.

### 4.5. Số lần vượt ngưỡng và thời gian vượt ngưỡng

Nếu có ngưỡng cảnh báo \(c\), tạo:

\[
count_t=\sum_{i=0}^{w-1}\mathbb{1}(x_{t-i}>c).
\]

Có thể tạo thêm tỷ lệ vượt ngưỡng:

\[
ratio_t=\frac{count_t}{w}.
\]

Một feature khác là số bước liên tiếp vượt ngưỡng gần nhất. Nó phân biệt một spike đơn lẻ với tình trạng kéo dài.

Ngưỡng phải được xác định từ tiêu chuẩn kỹ thuật hoặc fit trên training data. Không chọn ngưỡng bằng cách quan sát toàn bộ test.

### 4.6. Đặc trưng robust

Nếu tín hiệu có nhiễu hoặc spike:

- Median.
- Interquartile range (IQR).
- Median absolute deviation (MAD).
- Quantile thấp và cao.
- Tỷ lệ mẫu bị clipping hoặc vượt ngưỡng.

Các thống kê robust có thể giảm ảnh hưởng của một số điểm cực đoan, nhưng không tự giải quyết lỗi cảm biến hoặc thay đổi chế độ thực sự.

## 5. Đặc trưng cục bộ cho chuỗi sự kiện

### 5.1. Event count

Với chuỗi sự kiện có timestamp, có thể đếm số sự kiện trong cửa sổ:

\[
count_c(t,w)=
\sum_{i=t-w+1}^{t}\mathbb{1}(event_i=c).
\]

Ví dụ, số lần đăng nhập thất bại trong 10 phút gần nhất hoặc số lần máy phát cảnh báo trong một giờ.

### 5.2. Tần suất sự kiện

Nếu cửa sổ có độ dài thời gian \(w\), tần suất:

\[
frequency_c(t,w)=\frac{count_c(t,w)}{w}.
\]

Cần dùng cùng đơn vị thời gian khi so sánh các cửa sổ. Nếu cửa sổ có độ dài khác nhau do thiếu dữ liệu, dùng số đếm thô có thể gây sai lệch.

### 5.3. Thời gian kể từ sự kiện gần nhất

Với loại sự kiện \(c\):

\[
timeSince_c(t)=t-\max\{u\leq t:event_u=c\}.
\]

Đặc trưng này hữu ích khi sự kiện gần đây có ý nghĩa hơn sự kiện xảy ra từ lâu.

Nếu sự kiện chưa từng xuất hiện, cần quy định giá trị thiếu hoặc một cờ riêng, thay vì mặc định khoảng thời gian bằng 0.

### 5.4. Khoảng cách giữa các sự kiện

Inter-arrival time là thời gian giữa hai sự kiện liên tiếp:

\[
\Delta t_i=time_i-time_{i-1}.
\]

Có thể tính trung bình, median, độ lệch chuẩn và quantile của khoảng cách sự kiện trong cửa sổ. Nhịp sự kiện có thể mang thông tin về mức hoạt động hoặc dấu hiệu bất thường.

## 6. Đặc trưng trạng thái và chuyển trạng thái

### 6.1. Mã hóa trạng thái

Giả sử hệ thống có tập trạng thái:

\[
\mathcal{S}=\{A,B,C,D\}.
\]

Có thể biểu diễn trạng thái hiện tại bằng:

- Mã category.
- One-hot encoding.
- Embedding nếu có nhiều trạng thái và mô hình hỗ trợ.
- Nhóm trạng thái theo ý nghĩa nghiệp vụ.

Không nên mã hóa category A=1, B=2, C=3 rồi xem khoảng cách số là có ý nghĩa nếu các trạng thái không có thứ tự tự nhiên.

### 6.2. Trạng thái trước và trạng thái hiện tại

Một cặp feature đơn giản:

\[
previousState_t=S_{t-1},
\qquad
currentState_t=S_t.
\]

Cặp này cho phép mô hình phân biệt cùng một trạng thái hiện tại nhưng đến từ những đường đi khác nhau.

Ví dụ, trạng thái Cảnh báo sau Bình thường có thể mang ý nghĩa khác trạng thái Cảnh báo sau Lỗi.

### 6.3. Mã hóa cặp chuyển tiếp

Có thể tạo category cho cặp:

\[
transition_t=(S_{t-1},S_t).
\]

Ví dụ:

- Normal_to_Warning.
- Warning_to_Normal.
- Warning_to_Failure.
- Failure_to_Maintenance.

Nếu có \(K\) trạng thái, số cặp có hướng tối đa là \(K^2\). Nếu một số chuyển tiếp bị cấm theo quy trình, chỉ cần biểu diễn các cạnh hợp lệ.

### 6.4. Ma trận đếm chuyển tiếp

Định nghĩa:

\[
N_{ij}=
\sum_t\mathbb{1}(S_{t-1}=i,S_t=j).
\]

Ma trận \(N\) mô tả số lần chuyển từ từng trạng thái sang từng trạng thái khác.

Có thể chuẩn hóa theo hàng:

\[
P_{ij}=\frac{N_{ij}}{\sum_jN_{ij}}
\]

để tạo xác suất chuyển thực nghiệm, nếu mẫu số lớn hơn 0.

Đặc trưng có thể dùng cho mô hình là:

- Số lần chuyển từ i sang j trong cửa sổ.
- Tỷ lệ chuyển từ i sang j.
- Xác suất chuyển đã ước lượng từ training data.
- Mức thay đổi của tỷ lệ chuyển qua các cửa sổ.

Nếu tính ma trận chuyển từ toàn bộ dữ liệu rồi dùng cho train/test, có nguy cơ rò rỉ thông tin tương lai. Ma trận xác suất dùng làm feature phải được ước lượng chỉ từ phần dữ liệu huấn luyện hoặc từ lịch sử sẵn có tại từng origin.

### 6.5. Số lần thay đổi trạng thái

Trong cửa sổ:

\[
changeCount_t=
\sum_{i=t-w+2}^{t}\mathbb{1}(S_i\neq S_{i-1}).
\]

Tỷ lệ thay đổi:

\[
changeRate_t=\frac{changeCount_t}{w-1}.
\]

Đặc trưng này mô tả độ ổn định của hệ thống. Một thiết bị liên tục đổi giữa Bình thường và Cảnh báo có thể cần được kiểm tra, dù trạng thái cuối cùng đang là Bình thường.

### 6.6. Chuyển tiếp lặp lại và dao động

Một số hệ thống có hiện tượng chuyển qua lại:

\[
A\rightarrow B\rightarrow A\rightarrow B.
\]

Có thể tạo:

- Số lần chuyển A → B.
- Số lần chuyển B → A.
- Số cặp A ↔ B trong cửa sổ.
- Độ dài chuỗi luân phiên liên tiếp.
- Số lần quay lại trạng thái trước.

Các đặc trưng này hữu ích để nhận diện dao động hoặc trạng thái không ổn định.

## 7. N-gram và mẫu trạng thái liên tiếp

### 7.1. State n-gram

N-gram là chuỗi gồm n trạng thái liên tiếp.

Ví dụ với chuỗi:

\[
A,B,B,C,A
\]

các bigram là:

\[
(A,B),(B,B),(B,C),(C,A).
\]

Các trigram là:

\[
(A,B,B),(B,B,C),(B,C,A).
\]

N-gram giữ thông tin thứ tự cục bộ. Nó có thể phân biệt chuỗi có cùng tần suất trạng thái nhưng thứ tự khác nhau.

### 7.2. Đếm n-gram trong cửa sổ

Có thể đếm số lần mỗi bigram hoặc trigram xuất hiện trong cửa sổ gần nhất. Với vocabulary trạng thái lớn, số n-gram tiềm năng tăng nhanh theo \(K^n\), nên cần giới hạn n hoặc chỉ giữ các mẫu có đủ support.

### 7.3. N-gram như feature category

Có thể đưa n-gram gần nhất vào mô hình dưới dạng category, hoặc one-hot encode các mẫu quan trọng.

Nếu số mẫu rất lớn, có thể dùng:

- Chọn top n-gram trên training data.
- Gom mẫu hiếm thành OTHER.
- Hashing trick.
- Embedding hoặc mô hình chuỗi nếu phù hợp.

Vocabulary phải được học trên training data. N-gram chưa từng thấy trong train cần có cách xử lý rõ ràng.

## 8. Thời lượng ở trạng thái và thời gian chuyển tiếp

### 8.1. Dwell time

Dwell time là thời lượng hệ thống lưu lại trong một trạng thái trước khi chuyển sang trạng thái khác.

Với các timestamp chuyển trạng thái \(t_1,t_2,\ldots\), thời lượng một đoạn trạng thái có thể là:

\[
d_i=t_{i+1}-t_i.
\]

Các feature có thể gồm:

- Thời lượng hiện tại ở trạng thái.
- Dwell time trung bình của trạng thái.
- Median và quantile dwell time.
- Thời lượng dài nhất trong cửa sổ.
- Số đoạn trạng thái vượt thời lượng cảnh báo.

### 8.2. Thời gian kể từ lần chuyển gần nhất

\[
timeSinceTransition_t=t-t_{lastTransition}.
\]

Feature này giúp phân biệt một trạng thái vừa mới xuất hiện với một trạng thái đã kéo dài lâu.

### 8.3. Thời lượng có thể vi phạm giả định Markov đơn giản

Trong Markov chain rời rạc đồng nhất, thời gian ở trạng thái thường có dạng hình học theo số bước nếu xác suất rời trạng thái không đổi ở mỗi bước. Nếu thời gian lưu lại có phân phối khác đáng kể, hoặc xác suất rời trạng thái phụ thuộc thời lượng đã ở đó, chỉ biết trạng thái hiện tại có thể chưa đủ.

Khi thời lượng có vai trò quan trọng, có thể:

- Thêm dwell time vào feature.
- Chia trạng thái theo các mức thời lượng.
- Dùng semi-Markov model.
- Dùng survival analysis cho thời gian đến sự kiện chuyển tiếp.

## 9. Kết hợp đặc trưng cục bộ và chuyển trạng thái

### 9.1. Hai nhóm mô tả hai loại thông tin

| Đặc trưng cục bộ | Đặc trưng chuyển trạng thái |
| --- | --- |
| Giá trị hiện tại và lag | Trạng thái trước và hiện tại |
| Rolling mean/std/min/max | Số lần chuyển trong cửa sổ |
| Sai phân và độ dốc | Cặp chuyển tiếp gần nhất |
| Số lần vượt ngưỡng | Tỷ lệ từng loại chuyển tiếp |
| Tần suất sự kiện | Số bước kể từ lần chuyển |
| Inter-arrival time | Dwell time |
| Quantile và MAD | N-gram trạng thái |

### 9.2. Ví dụ phát hiện tình trạng máy

Một mô hình dự báo máy có khả năng chuyển sang lỗi trong bước tiếp theo có thể dùng:

**Đặc trưng cục bộ:**

- Nhiệt độ hiện tại.
- Trung bình nhiệt độ 10 phút.
- Độ lệch chuẩn độ rung 5 phút.
- Độ dốc nhiệt độ.
- Số lần áp suất vượt ngưỡng.

**Đặc trưng chuyển trạng thái:**

- Trạng thái vận hành hiện tại.
- Trạng thái ngay trước đó.
- Chuyển tiếp gần nhất.
- Số lần Bình thường → Cảnh báo trong một giờ.
- Thời gian đã ở trạng thái Cảnh báo.
- Số lần chuyển qua lại giữa Bình thường và Cảnh báo.

Kết hợp hai nhóm giúp mô hình hiểu cả tín hiệu vật lý lẫn tiến trình vận hành.

### 9.3. Tránh đặc trưng trùng lặp

Nhiều feature có thể tương quan mạnh:

- Rolling mean 7 và rolling mean 8.
- Lag 1 và rolling mean 2.
- State current và one-hot state current.
- Transition pair và hai category thành phần.

Không cần giữ tất cả nếu chúng không mang thông tin bổ sung. Có thể so sánh theo nhóm feature, dùng regularization hoặc feature importance trên validation.

## 10. Nhiều chuỗi và ranh giới đối tượng

### 10.1. Không trộn lịch sử của các đối tượng

Nếu dữ liệu có nhiều thiết bị, người dùng hoặc đơn hàng, mỗi chuỗi cần được xử lý độc lập.

Không được để:

- Lag cuối của thiết bị A trở thành lag đầu của thiết bị B.
- Rolling window chứa quan sát của hai cửa hàng.
- Transition nối trạng thái cuối của người dùng này với trạng thái đầu của người dùng khác.
- Dwell time tính qua ranh giới giữa hai phiên.

### 10.2. Tạo lag và rolling theo nhóm

Với pandas, cần sắp xếp theo ID và timestamp rồi group trước khi tạo lag:

~~~python
df = df.sort_values(["series_id", "time"]).copy()

df["lag_1"] = (
    df.groupby("series_id")["value"]
    .shift(1)
)

df["rolling_mean_5"] = (
    df.groupby("series_id")["value"]
    .transform(
        lambda values: values.rolling(
            window=5,
            min_periods=5,
        ).mean()
    )
)
~~~

Nếu feature là rolling quá khứ cho target tại cùng thời điểm, cần shift trước khi rolling. Nếu hàng đại diện forecast origin và giá trị hiện tại đã có, rolling có thể kết thúc tại origin.

### 10.3. Tạo transition theo nhóm

Chuyển tiếp phải được tính bên trong từng series:

~~~python
df["previous_state"] = (
    df.groupby("series_id")["state"]
    .shift(1)
)

df["transition"] = (
    df["previous_state"].astype("string")
    + "->"
    + df["state"].astype("string")
)
~~~

Các hàng đầu mỗi series chưa có trạng thái trước đó. Cần giữ missing hoặc tạo nhãn START riêng, không nối với series trước.

## 11. Tránh leakage khi tạo đặc trưng

### 11.1. Chốt thời điểm feature có sẵn

Với mỗi feature, hãy trả lời:

- Feature được ghi nhận vào thời điểm nào?
- Hệ thống biết giá trị đó vào lúc nào?
- Nó có được cập nhật hồi tố không?
- Cửa sổ có chứa quan sát sau forecast origin không?
- Trạng thái được gán bằng thông tin nào?

Timestamp sự kiện và timestamp hệ thống nhận được sự kiện có thể khác nhau. Trong triển khai thực tế, feature chỉ hợp lệ nếu hệ thống đã nhận được nó tại thời điểm ra quyết định.

### 11.2. Không dùng chuyển tiếp tương lai

Nếu dự báo trạng thái ở \(t+1\), không được dùng:

- Trạng thái thực tế tại \(t+1\).
- Cặp chuyển tiếp \(S_t\rightarrow S_{t+1}\) nếu \(S_{t+1}\) là target.
- Số lần chuyển trong cửa sổ kéo dài qua \(t+1\).
- Dwell time kết thúc bằng thời điểm chuyển tương lai chưa xảy ra.

Có thể dùng trạng thái hiện tại, trạng thái trước đó, số lần chuyển trong quá khứ và thời lượng đã trôi qua đến origin.

### 11.3. Ước lượng thống kê từ train

Các đại lượng như:

- Xác suất chuyển toàn cục.
- Vocabulary n-gram.
- Mean/std để chuẩn hóa.
- Ngưỡng phân vị.
- Tần suất hiếm của từng trạng thái.

phải được ước lượng từ training data trong mỗi fold. Khi validation hoặc test được dùng, chỉ áp dụng các thống kê đã fit trên train hoặc các cập nhật lịch sử hợp lệ tại origin.

### 11.4. Chia dữ liệu theo thời gian

Không xáo trộn ngẫu nhiên các hàng nếu mục tiêu là dự báo tương lai. Nên:

- Train ở giai đoạn trước.
- Validation ở giai đoạn tiếp theo.
- Test ở giai đoạn cuối.
- Purge các nhãn hoặc cửa sổ chồng lấn vượt ranh giới.
- Giữ các series độc lập khi chia theo đối tượng.

## 12. Ví dụ Python: tạo đặc trưng cục bộ và chuyển trạng thái

Ví dụ dưới đây tạo feature từ một chuỗi cảm biến có các cột series_id, time, value và state. Mỗi hàng là forecast origin; mục tiêu minh họa là dự báo trạng thái ở bước tiếp theo.

~~~python
import numpy as np
import pandas as pd

df = df.sort_values(["series_id", "time"]).copy()

grouped_value = df.groupby("series_id")["value"]
grouped_state = df.groupby("series_id")["state"]

# Đặc trưng cục bộ: giá trị và lag.
df["lag_1"] = grouped_value.shift(1)
df["lag_2"] = grouped_value.shift(2)
df["diff_1"] = df["value"] - df["lag_1"]

# Rolling trailing window kết thúc tại forecast origin.
df["rolling_mean_5"] = (
    grouped_value.transform(
        lambda x: x.rolling(5, min_periods=5).mean()
    )
)

df["rolling_std_5"] = (
    grouped_value.transform(
        lambda x: x.rolling(5, min_periods=5).std()
    )
)

# Đặc trưng chuyển trạng thái.
df["previous_state"] = grouped_state.shift(1)

df["transition"] = (
    df["previous_state"].astype("string")
    + "->"
    + df["state"].astype("string")
)

df["state_changed"] = (
    df["state"].ne(df["previous_state"])
    & df["previous_state"].notna()
).astype("int8")

# Đếm số lần thay đổi trong 5 chuyển tiếp gần nhất, tính riêng từng series.
df["transition_count_5"] = (
    df.groupby("series_id")["state_changed"]
    .transform(
        lambda x: x.rolling(5, min_periods=1).sum()
    )
)

# Target trạng thái ở bước tiếp theo trong cùng series.
df["target_state"] = (
    df.groupby("series_id")["state"]
    .shift(-1)
)

feature_cols = [
    "lag_1",
    "lag_2",
    "diff_1",
    "rolling_mean_5",
    "rolling_std_5",
    "previous_state",
    "transition",
    "state_changed",
    "transition_count_5",
]

model_data = df.dropna(
    subset=feature_cols + ["target_state"]
).copy()

print(model_data[feature_cols + ["target_state"]].head())
~~~

### 12.1. Đọc ví dụ

- Mỗi chuỗi được sắp xếp theo thời gian.
- Lag, rolling và trạng thái trước được tính riêng theo series_id.
- Rolling window kết thúc tại forecast origin, bao gồm giá trị hiện tại.
- transition mô tả chuyển từ trạng thái trước sang trạng thái hiện tại.
- transition_count_5 đếm số lần thay đổi trong 5 chuyển tiếp gần nhất.
- target_state là trạng thái ở bước tiếp theo và chỉ dùng làm nhãn.
- Các hàng đầu thiếu lịch sử và hàng cuối thiếu target tương lai được loại khỏi tập supervised.

Trong ví dụ, state tại origin đã được quan sát. Nếu trạng thái được suy ra từ một quy trình xử lý có độ trễ, cần dùng trạng thái mà hệ thống thực sự biết tại origin thay vì nhãn đã được hiệu chỉnh sau đó.

### 12.2. Lưu ý về kiểu dữ liệu

Các feature category như previous_state và transition cần được mã hóa phù hợp trước khi đưa vào estimator. Với scikit-learn, có thể dùng OneHotEncoder trong ColumnTransformer hoặc Pipeline.

Không nên chuyển category thành số nguyên tùy tiện rồi dùng như đại lượng liên tục nếu không có thứ tự tự nhiên.

## 13. Đánh giá giá trị của từng nhóm đặc trưng

### 13.1. Baseline và ablation

Có thể tạo các cấu hình:

- Baseline: chỉ dùng giá trị hiện tại hoặc lag đơn giản.
- Local-only: chỉ dùng đặc trưng cục bộ.
- Transition-only: chỉ dùng đặc trưng chuyển trạng thái.
- Combined: kết hợp cả hai nhóm.

Nếu combined cải thiện validation so với local-only, transition features có thể mang thông tin bổ sung. Nếu không cải thiện, có thể chúng dư thừa, nhiễu hoặc được định nghĩa chưa phù hợp.

### 13.2. Đánh giá đúng theo thời gian

Với dự báo tương lai, validation phải nằm sau train theo thời gian. Feature selection, chuẩn hóa và ước lượng transition statistics phải được fit bên trong mỗi fold.

Nếu cùng một đối tượng xuất hiện ở nhiều giai đoạn, cần quyết định rõ mục tiêu là dự báo tương lai cho đối tượng đã biết hay dự báo cho đối tượng mới.

### 13.3. Metric phù hợp

Tùy bài toán:

- Hồi quy: MAE, RMSE, MASE.
- Phân loại trạng thái: precision, recall, F1, balanced accuracy.
- Phân loại nhiều lớp mất cân bằng: macro-F1 hoặc per-class recall.
- Dự báo xác suất: log loss và calibration.
- Phát hiện sự kiện chuyển: precision/recall theo sự kiện và độ trễ phát hiện.

Nên xem metric theo trạng thái hiếm và theo từng series, không chỉ một điểm trung bình.

### 13.4. Kiểm tra feature importance cẩn thận

Feature importance có thể bị chia nhỏ giữa các feature tương quan như rolling mean 5 và lag 1. Permutation importance trên dữ liệu chuỗi cũng cần được thực hiện cẩn thận: xáo trộn từng hàng độc lập có thể phá vỡ cấu trúc thời gian theo cách không thực tế.

Có thể đánh giá theo nhóm feature hoặc ablation để hiểu nhóm thông tin nào thực sự đóng góp.

## 14. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng thống kê toàn chuỗi | Mất thông tin cục bộ và thứ tự | Tạo cửa sổ trailing và feature theo thời gian |
| Dùng centered rolling cho dự báo trực tuyến | Cửa sổ có thể chứa tương lai | Dùng trailing window kết thúc tại origin |
| Không phân biệt số hàng với thời lượng | Tần suất không đều làm cửa sổ lệch ý nghĩa | Dùng time-based window hoặc chuẩn hóa tần suất |
| Nối transition giữa hai series | Tạo chuyển tiếp giả | Group theo series và xử lý START riêng |
| Mã hóa trạng thái category thành số tùy tiện | Tạo thứ tự/khoảng cách giả | Dùng one-hot hoặc encoding phù hợp |
| Tính transition matrix trên toàn bộ dữ liệu | Thống kê train chứa thông tin tương lai | Fit trên train hoặc lịch sử có sẵn |
| Dùng trạng thái tương lai làm feature | Target leakage trực tiếp | Chỉ dùng trạng thái đã quan sát tại origin |
| Không xét dwell time | Bỏ mất thông tin thời lượng | Tạo duration và time-since-transition |
| Tạo quá nhiều n-gram | Số tổ hợp tăng theo lũy thừa số trạng thái | Giới hạn n, support và vocabulary |
| Chọn cửa sổ theo test | Overfit vào giai đoạn kiểm tra | Chọn bằng validation theo thời gian |
| Chỉ xem feature importance | Feature tương quan làm tầm quan trọng bị phân tán | Ablation theo nhóm và kiểm tra ngoài mẫu |
| Bỏ qua độ trễ ghi nhận dữ liệu | Feature có thể chưa sẵn có tại origin | Dùng timestamp hệ thống nhận được dữ liệu |

## 15. Quy trình thực hành đề xuất

1. **Xác định mục tiêu:** dự báo giá trị, phân loại trạng thái hay dự báo chuyển tiếp.
2. **Xác định đơn vị chuỗi:** thiết bị, người dùng, đơn hàng hoặc phiên.
3. **Định nghĩa forecast origin:** thời điểm hệ thống cần tạo dự báo.
4. **Xác định trạng thái:** tạo vocabulary trạng thái có ý nghĩa và nhất quán.
5. **Khảo sát tần suất:** xác định cửa sổ theo số mẫu hay thời lượng.
6. **Tạo local features:** lag, rolling statistics, difference, slope, threshold count và event rate.
7. **Tạo transition features:** previous/current state, transition pair, transition count, n-gram và dwell time.
8. **Xử lý theo series:** group trước khi shift, rolling hoặc đếm transition.
9. **Kiểm tra availability:** xác nhận từng feature đã có tại forecast origin.
10. **Chia dữ liệu theo thời gian:** fit vocabulary, threshold và transition statistics trên train.
11. **Huấn luyện baseline:** chỉ dùng local features trước.
12. **Ablation:** thêm transition features và so sánh trên validation.
13. **Đánh giá:** metric theo lớp, sự kiện, series và horizon.
14. **Kiểm tra drift:** theo dõi tần suất trạng thái, chuyển tiếp và phân phối feature.
15. **Triển khai:** lưu quy tắc tạo feature và thứ tự trạng thái cùng phiên bản mô hình.

## 16. Bài tập tự luyện

### Bài 1 — Phân biệt hai nhóm đặc trưng

Một máy có chuỗi nhiệt độ và trạng thái:

Normal, Normal, Warning, Warning, Failure.

1. Nêu ba đặc trưng cục bộ có thể tạo từ nhiệt độ.
2. Nêu ba đặc trưng chuyển trạng thái.
3. Vì sao hai nhóm có thể bổ sung thông tin cho nhau?

### Bài 2 — Chọn cửa sổ

Một cảm biến ghi dữ liệu mỗi phút. Mục tiêu là phát hiện rung tăng nhanh trong 10 phút gần nhất.

1. Nên thử cửa sổ trailing có độ dài nào?
2. Nêu hai thống kê cục bộ ngoài giá trị hiện tại.
3. Vì sao centered window không phù hợp cho dự báo trực tuyến?

### Bài 3 — Đếm chuyển tiếp

Chuỗi trạng thái là:

A, A, B, C, B, B, A.

1. Liệt kê các bigram.
2. Có bao nhiêu lần thay đổi trạng thái?
3. Tính số lần chuyển A → B và B → A.
4. Đặc trưng nào mô tả hiện tượng chuyển qua lại?

### Bài 4 — Ranh giới nhiều chuỗi

Có hai thiết bị:

- Thiết bị X kết thúc ở Warning.
- Thiết bị Y bắt đầu ở Failure.

1. Vì sao không được tạo transition Warning → Failure giữa hai thiết bị?
2. Cách tạo previous_state đúng trong pandas là gì?
3. Cần xử lý hàng đầu mỗi series như thế nào?

### Bài 5 — Kiểm tra leakage

Mục tiêu là dự báo trạng thái ở bước kế tiếp.

1. Có được dùng transition từ trạng thái hiện tại sang trạng thái bước kế tiếp không?
2. Có được dùng số lần chuyển trong cửa sổ kết thúc tại trạng thái hiện tại không?
3. Nếu transition probability được ước lượng từ toàn bộ dữ liệu train và test, có rủi ro gì?

### Đáp án tự đối chiếu

**Bài 1:** Đặc trưng cục bộ có thể gồm nhiệt độ hiện tại, rolling mean, rolling standard deviation, sai phân hoặc độ dốc. Đặc trưng chuyển trạng thái có thể gồm trạng thái trước, cặp chuyển tiếp gần nhất, số lần vào Warning và dwell time. Một nhóm mô tả tín hiệu đo, nhóm kia mô tả tiến trình trạng thái.

**Bài 2:** Có thể thử trailing window 5 và 10 phút. Thống kê gồm rolling standard deviation, max-min, slope hoặc số lần vượt ngưỡng. Centered window dùng các điểm sau thời điểm hiện tại nên không có sẵn khi ra dự báo.

**Bài 3:** Bigram: A→A, A→B, B→C, C→B, B→B, B→A. Có 4 lần thay đổi trạng thái. A→B xuất hiện 1 lần; B→A xuất hiện 1 lần. Có thể dùng số cặp chuyển qua lại A↔B hoặc n-gram để mô tả dao động.

**Bài 4:** Hai thiết bị là hai chuỗi độc lập; nối chúng tạo chuyển tiếp không tồn tại trong thực tế. Dùng groupby theo series_id rồi shift(1). Hàng đầu mỗi series giữ missing hoặc gán START nếu mô hình cần trạng thái bắt đầu riêng.

**Bài 5:** Không được dùng transition tới trạng thái tương lai vì nó chứa target. Có thể dùng số lần chuyển trong cửa sổ quá khứ kết thúc tại origin. Transition probability phải được fit trên train của từng fold; nếu tính cả test, thống kê đã nhìn thấy phân phối tương lai và có thể gây leakage.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Local feature** | Thống kê hoặc biểu diễn từ cửa sổ quan sát gần thời điểm quan tâm. |
| **Trailing window** | Cửa sổ kết thúc tại origin, chỉ dùng quá khứ và hiện tại. |
| **Centered window** | Cửa sổ đối xứng, có thể dùng dữ liệu tương lai. |
| **Rolling statistic** | Mean, std, min, max, quantile hoặc thống kê cửa sổ khác. |
| **Event count** | Số lần một loại sự kiện xuất hiện trong cửa sổ. |
| **Transition** | Cặp trạng thái trước và trạng thái sau. |
| **Transition matrix** | Số đếm hoặc xác suất chuyển giữa các trạng thái. |
| **State n-gram** | Mẫu gồm n trạng thái liên tiếp có giữ thứ tự. |
| **Dwell time** | Thời lượng hệ thống lưu trong một trạng thái. |
| **Time since transition** | Thời gian kể từ lần chuyển trạng thái gần nhất. |
| **Series boundary** | Ranh giới giữa các chuỗi độc lập, không được nối lag hoặc transition qua ranh giới. |
| **Target leakage** | Dùng trạng thái hoặc dữ liệu tương lai trong feature. |
| **Ablation** | So sánh mô hình khi bỏ hoặc thêm một nhóm đặc trưng. |
| **Feature availability** | Thời điểm feature thực sự có thể được truy cập trong vận hành. |

**Kết luận:** Đặc trưng cục bộ mô tả tín hiệu và sự kiện trong cửa sổ gần thời điểm dự báo; đặc trưng chuyển trạng thái mô tả đường đi, tần suất chuyển, mẫu trạng thái và thời lượng lưu lại. Kết hợp hai nhóm có thể giúp mô hình hiểu cả mức đo lẫn tiến trình của hệ thống. Để đặc trưng có giá trị thực tế, cần xác định đúng cửa sổ và forecast origin, xử lý riêng từng chuỗi, chỉ dùng thông tin đã có, fit thống kê trên training data và kiểm chứng đóng góp bằng validation theo thời gian.
