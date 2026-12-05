# Phân biệt tỉ số cạnh tranh với bảo đảm xấp xỉ cho bài toán ngoại tuyến

Tỉ số cạnh tranh và bảo đảm xấp xỉ đều so sánh chất lượng lời giải của thuật toán với lời giải tối ưu. Tuy nhiên, hai khái niệm trả lời hai câu hỏi khác nhau vì chúng đặt thuật toán trong hai mô hình thông tin khác nhau.

Trong bài toán trực tuyến (online), thuật toán phải ra quyết định khi dữ liệu đến dần và chưa biết toàn bộ tương lai. Nó có thể phải chấp nhận một quyết định khó đảo ngược trước khi biết các yêu cầu tiếp theo. Tỉ số cạnh tranh đo mức thiệt hại lớn nhất do thiếu thông tin tương lai bằng cách so sánh chi phí của thuật toán trực tuyến với lời giải tối ưu ngoại tuyến biết trước toàn bộ chuỗi yêu cầu.

Trong bài toán ngoại tuyến (offline), thuật toán được cung cấp toàn bộ thể hiện của một instance trước khi chọn lời giải. Nếu bài toán khó đến mức chưa biết thuật toán đa thức nào tìm tối ưu trong mọi trường hợp, ta có thể dùng thuật toán xấp xỉ. Bảo đảm xấp xỉ đo chất lượng lời giải mà thuật toán đa thức tạo ra so với tối ưu của chính instance đó.

Hai tỉ số có hình thức toán học gần nhau, nhưng không thể thay thế nhau. Tỉ số cạnh tranh đánh giá cái giá của việc phải quyết định khi chưa thấy tương lai; bảo đảm xấp xỉ đánh giá cái giá của việc chấp nhận lời giải gần tối ưu để có thể tính trong tài nguyên cho phép. Khi đọc một kết quả, phải xác định thuật toán biết gì, đối thủ được phép chọn đầu vào thế nào, đại lượng nào được tối ưu và bảo đảm áp dụng cho từng instance hay cho chuỗi yêu cầu.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Phân tích trực tuyến** và tập trung phân biệt tỉ số cạnh tranh với bảo đảm xấp xỉ cho bài toán ngoại tuyến.

Sau bài học, bạn có thể:

- Mô tả khác biệt về thông tin giữa thuật toán trực tuyến và ngoại tuyến.
- Định nghĩa tỉ số cạnh tranh cho bài toán tối thiểu hóa và tối đa hóa.
- Giải thích vai trò của đối thủ, chuỗi yêu cầu và lời giải tối ưu ngoại tuyến.
- Phân biệt bảo đảm xấp xỉ theo từng instance với tỉ số cạnh tranh trên chuỗi đầu vào.
- Tính tỉ số cạnh tranh của chiến lược thuê hoặc mua trong bài toán ski rental.
- Chứng minh thuật toán xấp xỉ 2 cho bài toán Vertex Cover.
- Đọc các bảo đảm có hằng số cộng, bảo đảm kỳ vọng và bảo đảm theo xác suất.
- Phân biệt cận trên của thuật toán với cận dưới của bài toán.
- Hiểu khi nào PTAS và FPTAS phù hợp.
- Đánh giá một tuyên bố thuật toán bằng cách kiểm tra mô hình, giả định và lượng từ trong định nghĩa.

## 1. Hai mô hình thông tin

### 1.1. Bài toán trực tuyến

Một bài toán trực tuyến nhận đầu vào dưới dạng chuỗi yêu cầu:

\[
\sigma=(r_1,r_2,\ldots,r_n)
\]

Khi nhận yêu cầu \(r_i\), thuật toán phải quyết định dựa trên những gì đã thấy:

\[
r_1,r_2,\ldots,r_i
\]

Nó chưa biết các yêu cầu \(r_{i+1},\ldots,r_n\). Một số quyết định có thể không thể hoàn tác hoặc chỉ có thể hoàn tác với chi phí.

Ví dụ:
- Thuê hay mua một thiết bị khi chưa biết sẽ cần dùng trong bao lâu.
- Chọn trang nào rời bộ nhớ đệm khi chưa biết trang nào sẽ được truy cập tiếp.
- Chấp nhận hay từ chối một yêu cầu đặt chỗ khi chưa biết các yêu cầu tương lai.
- Gán tác vụ mới cho máy chủ khi chưa biết tải sắp đến.

Một thuật toán trực tuyến có thể được đánh giá trên mọi chuỗi yêu cầu hợp lệ, kể cả chuỗi được chọn để làm lộ điểm yếu của chiến lược.

### 1.2. Bài toán ngoại tuyến

Một bài toán ngoại tuyến nhận toàn bộ instance \(x\) trước khi tính lời giải. Thuật toán có thể xem mọi thành phần của x trước khi chọn hành động hoặc cấu trúc kết quả.

Ví dụ:
- Nhận toàn bộ đồ thị rồi tìm một tập đỉnh phủ.
- Nhận toàn bộ danh sách công việc rồi lập lịch.
- Nhận toàn bộ tập mục rồi chọn một tập con thỏa ràng buộc.
- Nhận toàn bộ dữ liệu rồi sắp xếp.

Ngoại tuyến không có nghĩa bài toán dễ. Một bài toán có thể biết toàn bộ đầu vào nhưng vẫn NP-khó, khiến việc tìm nghiệm tối ưu trong thời gian đa thức chưa được biết đến. Khi đó, thuật toán xấp xỉ có thể tạo lời giải tốt với thời gian tính toán khả thi.

### 1.3. Bảng so sánh mô hình

| Khía cạnh | Trực tuyến | Ngoại tuyến |
|---|---|---|
| Thông tin đầu vào | Đến dần theo thời gian | Toàn bộ instance có sẵn |
| Thời điểm quyết định | Trước khi thấy tương lai | Sau khi có thể xem toàn bộ dữ liệu |
| Quyết định cũ | Có thể không đảo ngược | Có thể dùng thông tin toàn cục để lập kế hoạch |
| Đối tượng so sánh | Thường là OPT biết trước toàn bộ chuỗi | OPT của cùng instance |
| Bảo đảm thường gặp | Tỉ số cạnh tranh | Tỉ số xấp xỉ |
| Khó khăn chính | Thiếu thông tin tương lai | Chi phí tính nghiệm tối ưu |

Một thuật toán ngoại tuyến có thể dùng lời giải tối ưu để làm chuẩn dù bản thân nó không tính được OPT. Một thuật toán trực tuyến cũng thường được so với OPT ngoại tuyến như một chuẩn tham chiếu lý tưởng.

## 2. Lời giải tối ưu dùng làm chuẩn

Để định nghĩa một tỉ số, cần xác định rõ đối tượng so sánh.

### 2.1. OPT cho một instance

Với một instance ngoại tuyến x, gọi:

\[
OPT(x)
\]

là giá trị mục tiêu của lời giải tối ưu cho x.

Với bài toán tối thiểu hóa, OPT(x) là chi phí nhỏ nhất. Với bài toán tối đa hóa, OPT(x) là giá trị lớn nhất.

### 2.2. OPT cho một chuỗi yêu cầu

Trong bài toán trực tuyến, gọi:

\[
OPT(\sigma)
\]

là chi phí của chiến lược tối ưu nếu biết trước toàn bộ chuỗi \(\sigma\), nhưng vẫn tuân theo các quy tắc hợp lệ của bài toán.

OPT có thể được tính bằng một thuật toán ngoại tuyến chuyên biệt hoặc chỉ tồn tại như một chuẩn toán học. Thuật toán trực tuyến không được sử dụng thông tin tương lai của OPT khi đưa ra quyết định; OPT chỉ được dùng để đánh giá sau khi chuỗi kết thúc.

### 2.3. Cùng một chuỗi, hai cách ra quyết định

Giả sử một cửa hàng phải quyết định giữ hàng tồn kho hoặc đặt thêm hàng khi nhu cầu đến từng ngày. Chiến lược trực tuyến chỉ thấy nhu cầu đến hiện tại. Một chiến lược ngoại tuyến biết trước nhu cầu cả tháng có thể đặt hàng đúng thời điểm hơn.

Khi so sánh, cả hai được đánh giá trên cùng chuỗi nhu cầu. Khác biệt là thông tin có sẵn lúc ra quyết định.

### 2.4. Không so với hai instance khác nhau

Một bảo đảm cạnh tranh phải so chi phí thuật toán và OPT trên cùng chuỗi \(\sigma\). Một bảo đảm xấp xỉ phải so giá trị thuật toán và OPT trên cùng instance x.

Nếu lấy chi phí của thuật toán trên một chuỗi và OPT của một chuỗi khác, tỉ số không còn mô tả chất lượng của thuật toán trên đầu vào đã xét.

## 3. Tỉ số cạnh tranh cho bài toán tối thiểu hóa

Xét một thuật toán trực tuyến A cho bài toán tối thiểu hóa chi phí. Với chuỗi yêu cầu \(\sigma\), chi phí của A là:

\[
Cost_A(\sigma)
\]

Tỉ số cạnh tranh của A là hằng số nhỏ nhất c sao cho, với mọi chuỗi hợp lệ \(\sigma\):

\[
Cost_A(\sigma)\leq c\cdot OPT(\sigma)
\]

Trong nhiều định nghĩa tổng quát, cho phép thêm một hằng số cộng \(\beta\):

\[
\boxed{
Cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
}
\]

với mọi \(\sigma\).

Hằng số \(\beta\) có thể hấp thụ chi phí khởi tạo hoặc những trường hợp OPT nhỏ. Khi \(\beta=0\), ta có bảo đảm thuần theo tỉ lệ.

### 3.1. Lượng từ quan trọng

Câu “A là c-competitive” có nghĩa là tồn tại một hằng số c và có thể có \(\beta\), sao cho bất đẳng thức đúng với mọi chuỗi đầu vào hợp lệ.

Đây là bảo đảm worst-case. Không đủ để chứng minh trên vài chuỗi mẫu hoặc trên dữ liệu trung bình.

### 3.2. Tỉ số trên một chuỗi và tỉ số worst-case

Với một chuỗi cụ thể, có thể tính:

\[
R_A(\sigma)=
\frac{Cost_A(\sigma)}{OPT(\sigma)}
\]

nếu OPT dương. Tỉ số cạnh tranh worst-case là cận trên của tỉ số này trên mọi chuỗi hợp lệ, theo định nghĩa đang dùng.

Một chuỗi dễ có thể cho \(R_A(\sigma)=1\), nhưng điều đó không chứng minh thuật toán 1-competitive. Phải xét cả những chuỗi bất lợi.

### 3.3. Trường hợp OPT bằng 0

Nếu OPT(\(\sigma\)) = 0 mà A có chi phí dương, tỉ số thuần có thể không hữu hạn. Một định nghĩa dùng hằng số cộng:

\[
Cost_A(\sigma)\leq cOPT(\sigma)+\beta
\]

có thể xử lý trường hợp này nếu \(\beta\) phù hợp. Khi báo cáo kết quả, cần nêu rõ quy ước về OPT bằng 0 và chi phí khởi tạo.

### 3.4. Bài toán tối đa hóa

Với bài toán tối đa hóa lợi ích, một quy ước thường dùng là:

\[
ALG_A(\sigma)\geq \frac{OPT(\sigma)}{c}
\]

với mọi chuỗi \(\sigma\), trong đó c ≥ 1.

Tương đương, khi ALG dương:

\[
\frac{OPT(\sigma)}{ALG_A(\sigma)}\leq c
\]

Một số tài liệu dùng quy ước nghịch đảo hoặc định nghĩa khác tùy bài toán. Vì vậy phải đọc rõ bất đẳng thức thay vì chỉ nhìn tên “competitive ratio”.

## 4. Đối thủ trong phân tích trực tuyến

Đối thủ (adversary) mô tả cách chọn chuỗi yêu cầu để kiểm tra thuật toán.

### 4.1. Đối thủ biết thuật toán

Trong phân tích worst-case, đối thủ có thể chọn một chuỗi hợp lệ bất lợi cho thuật toán đã biết. Đây không phải là dự đoán ngẫu nhiên; nó là cách phát biểu rằng bảo đảm phải đúng với mọi chuỗi.

Với thuật toán xác định, đối thủ có thể xây dựng một chuỗi làm lộ các quyết định trước đó của thuật toán.

### 4.2. Đối thủ cố định (oblivious adversary)

Đối thủ cố định chọn toàn bộ chuỗi đầu vào trước khi thấy kết quả các lần tung đồng xu của thuật toán ngẫu nhiên. Chuỗi không phụ thuộc vào kết quả ngẫu nhiên cụ thể.

Đây là mô hình thường dùng khi phân tích thuật toán trực tuyến ngẫu nhiên.

### 4.3. Đối thủ thích nghi (adaptive adversary)

Đối thủ thích nghi có thể chọn yêu cầu tiếp theo dựa trên những gì đã quan sát được, có thể bao gồm hành vi hoặc trạng thái của thuật toán.

Mô hình này mạnh hơn và có thể làm bảo đảm của thuật toán ngẫu nhiên khó đạt hơn. Phải nêu đối thủ được quan sát điều gì: hành động công khai, trạng thái nội bộ hay kết quả ngẫu nhiên.

### 4.4. Không bỏ qua mô hình đối thủ

Một tuyên bố như “thuật toán đạt tỉ số cạnh tranh 2” chưa đầy đủ nếu không rõ:
- Thuật toán xác định hay ngẫu nhiên.
- Đối thủ cố định hay thích nghi.
- Bảo đảm worst-case hay kỳ vọng.
- Có hằng số cộng hay không.
- Đầu vào có bị giới hạn bởi giả định nào không.

Một kết quả đúng trong mô hình đối thủ yếu hơn không tự động đúng trong mô hình đối thủ mạnh hơn.

## 5. Thuật toán trực tuyến ngẫu nhiên

Thuật toán trực tuyến có thể sử dụng ngẫu nhiên để tránh một số chuỗi bất lợi cố định.

### 5.1. Bảo đảm kỳ vọng

Với thuật toán ngẫu nhiên A và đối thủ cố định, một bảo đảm kỳ vọng cho bài toán tối thiểu hóa có thể có dạng:

\[
\mathbb{E}[Cost_A(\sigma)]
\leq c\cdot OPT(\sigma)+\beta
\]

với mọi chuỗi \(\sigma\) được chọn độc lập với các kết quả ngẫu nhiên của A.

Kỳ vọng lấy theo các lựa chọn ngẫu nhiên của thuật toán. Bảo đảm này không có nghĩa mọi lần chạy đều đạt tỉ số c.

### 5.2. Bảo đảm theo xác suất cao

Một kết quả mạnh hơn có thể nói:

\[
\Pr\left[
Cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
\right]\geq 1-\delta
\]

với tham số lỗi \(\delta\). Cần chỉ rõ xác suất được tính trên ngẫu nhiên nào và bảo đảm áp dụng cho từng chuỗi hay đồng thời cho một tập chuỗi.

### 5.3. Kỳ vọng không phải worst-case từng lần chạy

Nếu chi phí trung bình theo ngẫu nhiên là nhỏ, vẫn có thể tồn tại một số kết quả ngẫu nhiên làm thuật toán trả chi phí lớn. Không được đổi một bảo đảm kỳ vọng thành một bảo đảm chắc chắn.

### 5.4. Phân tích đối thủ và ngẫu nhiên

Với đối thủ cố định, ta thường:
1. Cố định chuỗi \(\sigma\).
2. Lấy kỳ vọng chi phí của A theo các lựa chọn ngẫu nhiên.
3. So sánh với OPT(\(\sigma\)).
4. Chứng minh bất đẳng thức cho mọi chuỗi cố định.

Thứ tự lượng từ này quan trọng. Nếu đối thủ có thể quan sát ngẫu nhiên và điều chỉnh chuỗi, bài toán phân tích thay đổi.

## 6. Ví dụ trực tuyến: thuê hay mua (ski rental)

Ski rental là ví dụ kinh điển cho việc thiếu thông tin tương lai tạo ra tỉ số cạnh tranh.

### 6.1. Mô hình

Một người cần dùng thiết bị trượt tuyết trong T ngày, nhưng không biết trước T.

- Thuê mỗi ngày tốn 1 đơn vị.
- Mua thiết bị tốn B đơn vị một lần.
- Khi đã mua, không cần trả tiền thuê những ngày sau.
- Người dùng phải quyết định thuê hay mua trước khi biết tổng số ngày sử dụng.

Đây là bài toán tối thiểu hóa chi phí.

### 6.2. OPT ngoại tuyến

Nếu biết trước T:
- Nếu T ≤ B, thuê T ngày có chi phí T.
- Nếu T > B, mua ngay có chi phí B.

Vì vậy:

\[
\boxed{OPT(T)=\min(T,B)}
\]

OPT biết trước thời gian sử dụng, còn chiến lược trực tuyến thì không.

### 6.3. Chiến lược ngưỡng

Một chiến lược xác định đơn giản là:
- Thuê trong B ngày đầu nếu vẫn cần dùng.
- Nếu cần dùng thêm sau ngưỡng đó, mua thiết bị vào ngày tiếp theo.

Nếu mùa kết thúc trước hoặc đúng ngưỡng mua, chi phí là T. Nếu mùa kéo dài vượt ngưỡng, chi phí thuê xấp xỉ B cộng chi phí mua B, tổng không vượt 2B theo quy ước tính thời điểm mua.

Do đó:

\[
Cost_A(T)\leq 2\min(T,B)
\]

và:

\[
\boxed{Cost_A(T)\leq 2OPT(T)}
\]

Chiến lược này 2-competitive theo mô hình đã nêu.

### 6.4. Hai trường hợp

**Trường hợp 1: T ≤ B**

Thuật toán chỉ thuê:

\[
Cost_A(T)=T=OPT(T)
\]

Tỉ số bằng 1.

**Trường hợp 2: T > B**

Thuật toán thuê đến ngưỡng rồi mua:

\[
Cost_A(T)\leq 2B
\]

Trong khi:

\[
OPT(T)=B
\]

nên:

\[
\frac{Cost_A(T)}{OPT(T)}\leq2
\]

### 6.5. Ý nghĩa

Thuật toán không thể luôn đạt OPT vì không biết T. Nếu mua quá sớm, mùa có thể kết thúc ngay sau đó và việc mua là lãng phí. Nếu thuê quá lâu, tổng tiền thuê có thể vượt giá mua.

Ngưỡng B cân bằng hai rủi ro. Tỉ số cạnh tranh đo mức chi phí tối đa của sự thiếu thông tin đó.

### 6.6. Cận dưới trực giác

Không có chiến lược xác định nào có thể biết chính xác thời điểm mùa kết thúc. Nếu chiến lược mua sớm, một chuỗi kết thúc ngay trước hoặc sau quyết định mua có thể khiến nó tốn gần giá mua cộng tiền thuê. Nếu chiến lược chờ lâu, một chuỗi kéo dài có thể làm tiền thuê lớn hơn đáng kể so với mua ngay.

Phân tích cận dưới chính thức phải mô hình hóa chính xác thời điểm thuê, mua và quy ước ngày. Với mô hình thời gian liên tục chuẩn, tỉ số 2 là tối ưu cho thuật toán xác định. Nếu thời gian được tính theo ngày nguyên, quy ước thời điểm mua rời rạc có thể cho phép tinh chỉnh ngưỡng; chẳng hạn thuê B−1 ngày rồi mua cho cận trên 2−1/B khi B là số nguyên dương. Điểm cần nhớ ở đây là cận cạnh tranh xuất phát từ giới hạn thông tin tương lai, không phải từ việc bài toán ngoại tuyến khó tính.

## 7. Bảo đảm xấp xỉ cho bài toán ngoại tuyến

Xét bài toán tối thiểu hóa có instance x và thuật toán ngoại tuyến A. A nhận toàn bộ x rồi trả một lời giải hợp lệ có chi phí \(ALG(x)\).

A là thuật toán xấp xỉ hệ số \(\alpha\) nếu:

\[
\boxed{
ALG(x)\leq\alpha\cdot OPT(x)
}
\]

với mọi instance x thuộc phạm vi xét, trong đó \(\alpha\geq1\).

Đây là bảo đảm worst-case theo từng instance. Thuật toán có thể không tìm nghiệm tối ưu, nhưng luôn trả nghiệm hợp lệ có chi phí không vượt quá \(\alpha\) lần tối ưu.

### 7.1. Bài toán tối thiểu hóa

Với minimization:
- OPT là chi phí nhỏ nhất.
- ALG là chi phí thuật toán trả về.
- Tỉ số xấp xỉ thường là ALG/OPT.
- Giá trị càng gần 1 càng tốt.

Ví dụ, thuật toán 2-approx bảo đảm:

\[
ALG(x)\leq2OPT(x)
\]

### 7.2. Bài toán tối đa hóa

Với maximization, quy ước thường dùng là:

\[
ALG(x)\geq\frac{OPT(x)}{\alpha}
\]

Tức thuật toán thu được ít nhất \(1/\alpha\) giá trị tối ưu.

Ví dụ, thuật toán 2-approx cho bài toán tối đa hóa bảo đảm đạt ít nhất một nửa OPT.

Một số tài liệu biểu diễn tỉ số là OPT/ALG. Phải đọc bất đẳng thức để tránh đảo chiều.

### 7.3. Lời giải phải hợp lệ

Bảo đảm xấp xỉ không chỉ nói về giá trị mục tiêu. Thuật toán phải trả một lời giải thỏa mọi ràng buộc của instance.

Một lời giải có chi phí thấp nhưng vi phạm ràng buộc không phải là lời giải xấp xỉ hợp lệ.

### 7.4. Bảo đảm áp dụng cho mọi instance

Một thuật toán 2-approx không có nghĩa mọi instance đều đạt đúng một nửa tối ưu. Nhiều instance có thể cho nghiệm tối ưu; định nghĩa chỉ yêu cầu cận đúng với mọi instance trong miền áp dụng.

## 8. Ví dụ ngoại tuyến: Vertex Cover 2-approx

Vertex Cover là bài toán trên đồ thị vô hướng \(G=(V,E)\). Ta cần chọn tập đỉnh C sao cho mỗi cạnh có ít nhất một đầu mút thuộc C.

Mục tiêu là tối thiểu hóa số đỉnh được chọn.

Bài toán này NP-khó nói chung, nhưng có thuật toán xấp xỉ hệ số 2 đơn giản.

### 8.1. Thuật toán dùng matching cực đại

Một matching là tập cạnh đôi một không chung đỉnh. Matching là cực đại (maximal) nếu không thể thêm cạnh nào khác mà vẫn giữ tính chất đôi một không chung đỉnh.

Thuật toán:
1. Khởi tạo matching M rỗng.
2. Duyệt các cạnh; nếu cả hai đầu mút của một cạnh chưa thuộc cạnh nào trong M, thêm cạnh đó vào M.
3. Với mỗi cạnh trong M, đưa cả hai đầu mút vào C.
4. Trả về C.

Mã giả:

    function approximate_vertex_cover(G):
        M = empty set
        matched = empty set

        for each edge (u, v) in E:
            if u not in matched and v not in matched:
                add (u, v) to M
                add u and v to matched

        C = empty set
        for each edge (u, v) in M:
            add u to C
            add v to C

        return C

Đây là một cách xây dựng matching cực đại theo thứ tự duyệt cạnh. Thời gian có thể là O(|V|+|E|) với cấu trúc đánh dấu phù hợp.

### 8.2. Chứng minh C là vertex cover

Giả sử tồn tại cạnh (u,v) mà cả u và v đều không thuộc C.

Vì C chứa cả hai đầu mút của mọi cạnh trong M, điều này có nghĩa u và v không thuộc bất kỳ cạnh nào của M. Khi thuật toán xét cạnh (u,v), cả hai đầu mút đều chưa được đánh dấu, nên cạnh này có thể được thêm vào M.

Điều đó mâu thuẫn với việc thuật toán đã duyệt tất cả cạnh và tạo matching cực đại.

Vậy mọi cạnh đều có ít nhất một đầu mút trong C. C là vertex cover hợp lệ.

### 8.3. Chứng minh hệ số 2

Matching M gồm các cạnh đôi một không chung đỉnh.

Bất kỳ vertex cover hợp lệ nào cũng phải chọn ít nhất một đầu mút của mỗi cạnh trong M. Vì các cạnh trong M không chung đỉnh, các lựa chọn này là những đỉnh khác nhau.

Do đó:

\[
OPT(G)\geq |M|
\]

Thuật toán chọn đúng hai đầu mút cho mỗi cạnh matching:

\[
|C|=2|M|
\]

Kết hợp hai bất đẳng thức:

\[
|C|=2|M|\leq2OPT(G)
\]

Vì vậy:

\[
\boxed{|C|\leq2OPT(G)}
\]

Thuật toán là 2-approx cho Vertex Cover.

### 8.4. Ví dụ

Xét đồ thị có các cạnh:

\[
E=\{(a,b),(b,c),(c,d),(d,e)\}
\]

Một matching có thể là:

\[
M=\{(a,b),(c,d)\}
\]

Thuật toán chọn:

\[
C=\{a,b,c,d\}
\]

Đây là vertex cover hợp lệ, nhưng không nhất thiết tối ưu. Một vertex cover tối ưu là \(\{b,d\}\), có kích thước 2. Trong ví dụ này, thuật toán trả 4 đỉnh và đạt đúng cận hệ số 2.

Ví dụ minh họa rằng bảo đảm 2-approx là cận trên worst-case; có instance thuật toán có thể trả lời kém hơn OPT, nhưng không vượt quá hai lần OPT.

### 8.5. Điều gì làm ví dụ này là ngoại tuyến?

Thuật toán có toàn bộ tập cạnh E để duyệt và xây dựng matching trước khi trả vertex cover. Nó không phải quyết định có chấp nhận một đỉnh hoặc một cạnh khi chưa biết phần còn lại của đồ thị.

Tỉ số 2 ở đây là bảo đảm xấp xỉ của một thuật toán ngoại tuyến, không phải tỉ số cạnh tranh của thuật toán trực tuyến.

## 9. Hai loại tỉ số: giống công thức, khác ý nghĩa

Với minimization, hai dạng thường thấy:

**Trực tuyến:**

\[
Cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
\]

**Ngoại tuyến xấp xỉ:**

\[
ALG_A(x)\leq\alpha\cdot OPT(x)
\]

Cả hai so sánh một lời giải do thuật toán tạo ra với tối ưu. Tuy nhiên:

| Câu hỏi | Tỉ số cạnh tranh | Bảo đảm xấp xỉ |
|---|---|---|
| Thuật toán biết gì? | Chỉ biết tiền tố yêu cầu hiện tại | Biết toàn bộ instance |
| Chuẩn so sánh | OPT biết trước toàn bộ chuỗi | OPT của instance |
| Nguồn sai khác chính | Thiếu thông tin tương lai | Không tìm nghiệm tối ưu trong giới hạn tính toán |
| Đối thủ | Chọn chuỗi yêu cầu bất lợi | Chọn instance bất lợi |
| Bảo đảm | Trên mọi chuỗi hợp lệ | Trên mọi instance hợp lệ |
| Mục tiêu | Giới hạn thiệt hại do quyết định sớm | Giới hạn chất lượng mất đi do xấp xỉ |
| Tham số | c, có thể thêm \(\beta\) | \(\alpha\), có thể có dạng cộng hoặc xác suất |
| Ví dụ | Ski rental, paging | Vertex Cover, Set Cover, TSP metric |

Không thể suy ra một bảo đảm từ bảo đảm kia chỉ vì hai công thức có cùng dạng tỉ số.

## 10. Cùng một bài toán có thể có cả mô hình trực tuyến và ngoại tuyến

Một chủ đề ứng dụng có thể được mô hình hóa theo nhiều cách.

### 10.1. Lập lịch

**Ngoại tuyến:** biết toàn bộ danh sách công việc và thời lượng, rồi phân công máy để tối thiểu hóa makespan. Nếu bài toán khó, có thể thiết kế thuật toán xấp xỉ.

**Trực tuyến:** công việc đến dần và phải gán ngay cho máy. Tương lai chưa biết; đánh giá bằng tỉ số cạnh tranh so với lịch tối ưu biết trước toàn bộ công việc.

Cùng mục tiêu makespan, nhưng thông tin và quy tắc quyết định khác nhau.

### 10.2. Bộ nhớ đệm

**Ngoại tuyến:** biết trước chuỗi truy cập, có thể tính chiến lược thay trang tối ưu (ví dụ Belady trong mô hình paging chuẩn).

**Trực tuyến:** chỉ biết trang đang được yêu cầu, phải chọn trang để loại bỏ mà chưa biết lần truy cập tiếp theo. LRU hoặc các chính sách khác được phân tích bằng tỉ số cạnh tranh trong mô hình tương ứng.

### 10.3. Đặt chỗ

**Ngoại tuyến:** biết toàn bộ yêu cầu đặt chỗ, có thể chọn tập yêu cầu tối ưu theo sức chứa.

**Trực tuyến:** phải chấp nhận hoặc từ chối mỗi yêu cầu khi nó đến. Một quyết định chấp nhận có thể chiếm tài nguyên cho yêu cầu tương lai có giá trị cao hơn. Tỉ số cạnh tranh đánh giá chiến lược trước chuỗi yêu cầu bất lợi.

### 10.4. Lưu trữ và mua sắm

**Ngoại tuyến:** biết toàn bộ nhu cầu dự kiến và tối ưu lịch mua hàng.

**Trực tuyến:** nhu cầu tương lai chưa biết, quyết định đặt hàng phải dựa trên dữ liệu hiện tại. Bảo đảm cạnh tranh đo chi phí của việc thiếu dự báo hoàn hảo.

## 11. Bảo đảm xấp xỉ với hằng số cộng

Không phải mọi định nghĩa xấp xỉ đều có dạng thuần \(\alpha OPT\). Một số kết quả cho phép hằng số cộng:

\[
ALG(x)\leq\alpha OPT(x)+\beta
\]

Điều này hữu ích khi OPT nhỏ hoặc bằng 0, hoặc khi có chi phí cố định không thể tránh.

Tuy nhiên, cần giải thích:
- \(\beta\) có phụ thuộc kích thước đầu vào không?
- \(\beta\) là hằng số toàn cục hay phụ thuộc tham số bài toán?
- Bảo đảm áp dụng cho mọi instance hay chỉ khi OPT vượt ngưỡng?
- Có thể biến đổi hoặc chuẩn hóa mục tiêu để loại bỏ \(\beta\) không?

Nếu \(\beta\) tăng theo N, nó có thể làm bảo đảm yếu đi đáng kể và không còn là một hằng số cộng độc lập.

Tương tự, trong phân tích cạnh tranh, hằng số cộng có thể xử lý chi phí khởi tạo hoặc trường hợp OPT bằng 0. Không nên bỏ qua nó khi so sánh hai định nghĩa.

## 12. Xấp xỉ và độ phức tạp tính toán

Thuật toán xấp xỉ thường được nghiên cứu khi bài toán tối ưu khó tính chính xác trong thời gian đa thức.

### 12.1. Thời gian đa thức và chất lượng

Một thuật toán xấp xỉ cần nêu cả:
- Thời gian chạy theo kích thước instance.
- Bộ nhớ.
- Tính hợp lệ của lời giải.
- Hệ số xấp xỉ.
- Giả định đầu vào và mô hình tính toán.

Một hệ số tốt nhưng thuật toán chạy theo thời gian mũ có thể không hữu ích cho mục tiêu thiết kế thuật toán đa thức.

### 12.2. PTAS

Một Polynomial-Time Approximation Scheme (PTAS) là một họ thuật toán: với mỗi \(\varepsilon>0\) cố định, thuật toán tạo nghiệm gần tối ưu với hệ số có thể tiến sát 1, và thời gian là đa thức theo kích thước input khi \(\varepsilon\) cố định.

Với minimization, thường yêu cầu:

\[
ALG(x)\leq(1+\varepsilon)OPT(x)
\]

Thời gian có thể là \(n^{f(1/\varepsilon)}\), tức số mũ phụ thuộc \(\varepsilon\).

### 12.3. FPTAS

Fully Polynomial-Time Approximation Scheme (FPTAS) yêu cầu thời gian đa thức theo cả kích thước input và \(1/\varepsilon\), thường là:

\[
poly(n,1/\varepsilon)
\]

FPTAS mạnh hơn PTAS về tốc độ phụ thuộc tham số chính xác. Một FPTAS cho minimization thường bảo đảm nghiệm có chi phí không vượt \((1+\varepsilon)OPT\), theo định nghĩa bài toán cụ thể.

### 12.4. Họ APX

APX là lớp các bài toán tối ưu có thuật toán xấp xỉ hệ số hằng số trong thời gian đa thức, theo quy ước phân lớp tương ứng.

Việc một bài toán thuộc APX không có nghĩa nó có PTAS. Kết quả hardness of approximation có thể cho thấy một hệ số nhất định không thể cải thiện dưới giả định độ phức tạp đã nêu.

### 12.5. Không nhầm hệ số với thời gian

Một thuật toán 1.1-approx có thể chạy chậm hơn đáng kể một thuật toán 2-approx. Khi chọn thuật toán, cần cân bằng:
- Chất lượng lời giải.
- Thời gian chạy.
- Bộ nhớ.
- Kích thước instance.
- Độ ổn định và khả năng triển khai.

## 13. Bảo đảm kỳ vọng cho thuật toán xấp xỉ

Một thuật toán ngoại tuyến có thể dùng ngẫu nhiên để tạo nghiệm xấp xỉ.

Với minimization, một bảo đảm kỳ vọng có dạng:

\[
\mathbb{E}[ALG(x)]\leq\alpha OPT(x)
\]

với mỗi instance x cố định.

Điều này có nghĩa trung bình theo ngẫu nhiên của thuật toán được khống chế. Không nhất thiết mọi lần chạy đều đạt hệ số \(\alpha\).

Một bảo đảm theo xác suất cao có dạng:

\[
\Pr[ALG(x)\leq\alpha OPT(x)]\geq1-\delta
\]

với \(\delta\) là xác suất thất bại cho phép.

Cần phân biệt:
- Kỳ vọng của giá trị mục tiêu.
- Xác suất một lần chạy đạt hệ số.
- Xác suất thuật toán trả lời hợp lệ.
- Bảo đảm cho từng instance hay trung bình trên phân phối instance.

Nếu thuật toán luôn trả lời hợp lệ nhưng chất lượng ngẫu nhiên, ta có thể phân tích kỳ vọng chi phí. Nếu thuật toán có xác suất thất bại không trả lời hợp lệ, cần nêu rõ trường hợp đó.

## 14. Cận dưới và giới hạn xấp xỉ

Một thuật toán xấp xỉ có cận trên \(\alpha\) cho biết tồn tại thuật toán đạt chất lượng đó. Một kết quả hardness có thể chứng minh không thể đạt hệ số tốt hơn trong một mô hình hoặc dưới giả định độ phức tạp nhất định.

### 14.1. Cận trên

Chứng minh thuật toán A là \(\alpha\)-approx thường gồm:
1. Chứng minh A luôn trả lời hợp lệ.
2. Liên hệ giá trị ALG với một đại lượng trung gian.
3. Chứng minh OPT phải ít nhất hoặc nhiều nhất một lượng tương ứng.
4. Kết hợp bất đẳng thức để thu được hệ số \(\alpha\).

Trong Vertex Cover, matching cực đại cho:
\[
OPT\geq|M|
\]
và thuật toán trả:
\[
ALG=2|M|
\]
nên ALG ≤ 2OPT.

### 14.2. Cận dưới xấp xỉ

Một kết quả hardness of approximation thường nói rằng, nếu một giả định phức tạp đúng, không tồn tại thuật toán đa thức đạt hệ số tốt hơn một ngưỡng cho bài toán đó.

Kết quả này không nói thuật toán hiện tại chậm trong thực nghiệm. Nó là giới hạn lý thuyết cho mọi thuật toán thuộc mô hình và lớp thời gian được xét.

### 14.3. Cận cạnh tranh

Trong trực tuyến, cận dưới cạnh tranh thường xây dựng một chuỗi hoặc một họ chuỗi khiến mọi thuật toán trực tuyến phải chịu chi phí ít nhất một tỉ lệ nào đó so với OPT.

Cận này đến từ thông tin tương lai bị che giấu. Nó khác với hardness of approximation của bài toán ngoại tuyến.

### 14.4. Bảng phân biệt cận

| Kết quả | Đối tượng bị giới hạn | Lý do chính |
|---|---|---|
| Cận trên xấp xỉ | Một thuật toán ngoại tuyến cụ thể | Chứng minh chất lượng nghiệm |
| Hardness of approximation | Mọi thuật toán trong mô hình thời gian được xét | Giả định độ phức tạp |
| Cận trên cạnh tranh | Một thuật toán trực tuyến cụ thể | Phân tích trên mọi chuỗi |
| Cận dưới cạnh tranh | Mọi thuật toán trực tuyến trong mô hình | Đối thủ khai thác thiếu thông tin |

## 15. Cách đọc một tuyên bố bảo đảm

Khi đọc bài báo, sách hoặc tài liệu thuật toán, không nên dừng ở câu “đạt hệ số 2”. Hãy xác định từng thành phần.

### 15.1. Đối tượng đầu vào

- Một instance đầy đủ hay một chuỗi yêu cầu?
- Đầu vào có đến theo thời gian không?
- Có biết trước độ dài chuỗi không?
- Có ràng buộc miền giá trị hay phân phối không?

### 15.2. Mô hình quyết định

- Thuật toán được xem toàn bộ dữ liệu hay chỉ tiền tố?
- Có được sửa quyết định trước không?
- Có được trì hoãn quyết định không?
- Có được dùng ngẫu nhiên không?

### 15.3. Đối thủ hoặc lượng từ

- Bảo đảm cho mọi instance hay mọi chuỗi?
- Đối thủ cố định hay thích nghi?
- Thuật toán xác định hay ngẫu nhiên?
- Kỳ vọng lấy theo biến ngẫu nhiên nào?

### 15.4. Hàm mục tiêu

- Minimization hay maximization?
- Chi phí, lợi ích, makespan hay số phần tử?
- Có chi phí khởi tạo không?
- OPT có thể bằng 0 không?

### 15.5. Hệ số và phần cộng

- Tỉ số là ALG/OPT hay OPT/ALG?
- Có hằng số cộng \(\beta\) không?
- Hệ số có phụ thuộc tham số đầu vào không?
- Có yêu cầu \(\varepsilon\) cố định hay là đầu vào?

### 15.6. Độ phức tạp tính toán

- Thuật toán chạy đa thức hay giả đa thức?
- Bộ nhớ có bị giới hạn?
- Có tiền xử lý?
- Có cần cập nhật online?
- Bảo đảm áp dụng cho toàn bộ pipeline hay chỉ phần lõi?

## 16. So sánh bằng ví dụ lập lịch

Giả sử có P máy giống nhau và các công việc có thời lượng \(p_1,\ldots,p_n\). Mục tiêu là tối thiểu hóa makespan, tức thời điểm máy hoàn thành cuối cùng.

### 16.1. Ngoại tuyến

Nếu biết toàn bộ thời lượng công việc, thuật toán có thể sắp xếp hoặc phân công dựa trên toàn bộ danh sách. Một thuật toán xấp xỉ có thể bảo đảm makespan không vượt quá \(\alpha OPT\).

Toàn bộ công việc có sẵn trước khi lập lịch.

### 16.2. Trực tuyến

Nếu công việc đến từng cái một và phải gán ngay cho một máy, thuật toán chỉ biết các công việc đã đến. Một chiến lược như gán công việc mới cho máy đang có tải nhỏ nhất có thể được phân tích bằng tỉ số cạnh tranh.

Một công việc lớn đến cuối có thể làm lộ nhược điểm của các quyết định trước đó. Thuật toán không thể quay lại phân công cũ nếu mô hình không cho phép di chuyển công việc.

### 16.3. Không thể đổi nhãn cho cùng một kết quả

Một lịch ngoại tuyến có bảo đảm xấp xỉ 1.5 không tự động là thuật toán trực tuyến 1.5-competitive. Để biến nó thành thuật toán trực tuyến, phải xác định cách đưa ra quyết định khi chỉ có tiền tố đầu vào, và chứng minh lại bảo đảm trên mọi chuỗi.

Ngược lại, một chiến lược trực tuyến có tỉ số cạnh tranh tốt không nhất thiết là thuật toán ngoại tuyến xấp xỉ tốt nhất khi được cấp toàn bộ dữ liệu.

## 17. Đánh giá thực nghiệm và vai trò của benchmark

Tỉ số cạnh tranh và bảo đảm xấp xỉ là kết quả lý thuyết worst-case. Benchmark trả lời câu hỏi thuật toán hoạt động ra sao trên tập dữ liệu và môi trường cụ thể.

### 17.1. Với thuật toán trực tuyến

Nên thử:
- Chuỗi yêu cầu ngắn và dài.
- Chuỗi có giai đoạn thay đổi đột ngột.
- Chuỗi lặp lại mẫu.
- Chuỗi đối kháng được xây dựng theo quyết định của thuật toán.
- Nhiều seed nếu thuật toán ngẫu nhiên.

Ghi:
- Chi phí thuật toán.
- OPT ngoại tuyến tính trên cùng chuỗi để làm baseline.
- Tỉ số thực nghiệm.
- Số quyết định không thể đảo ngược.
- Thời gian xử lý mỗi yêu cầu và bộ nhớ trạng thái.

OPT có thể được tính bằng một bộ giải ngoại tuyến hoặc thuật toán tối ưu riêng cho bài toán.

### 17.2. Với thuật toán xấp xỉ ngoại tuyến

Nên thử:
- Instance nhỏ có thể tính OPT chính xác.
- Instance lớn có cận dưới hoặc baseline mạnh.
- Nhiều cấu trúc đầu vào khác nhau.
- Trường hợp thưa, dày, lệch hoặc suy biến tùy bài toán.

Ghi:
- Giá trị ALG.
- OPT nếu biết chính xác.
- Tỉ số ALG/OPT hoặc OPT/ALG theo quy ước.
- Thời gian chạy.
- Bộ nhớ.
- Tỷ lệ instance thuật toán trả nghiệm hợp lệ.
- Thời gian tiền xử lý và hậu xử lý.

### 17.3. Benchmark không chứng minh worst-case

Nếu mọi instance thử nghiệm cho tỉ số 1.05, không thể kết luận thuật toán là 1.05-approx nếu chưa có chứng minh cho mọi instance.

Nếu mọi chuỗi đã thử cho tỉ số cạnh tranh 1.2, không thể kết luận worst-case competitive ratio là 1.2.

Benchmark có thể phát hiện lỗi triển khai, đánh giá hằng số thực tế và tìm instance khó, nhưng không thay thế chứng minh.

### 17.4. So sánh công bằng

Khi so hai thuật toán, phải giữ:
- Cùng instance hoặc cùng chuỗi.
- Cùng quy tắc tính chi phí.
- Cùng giới hạn thời gian và bộ nhớ.
- Cùng định nghĩa OPT.
- Cùng điều kiện ngẫu nhiên hoặc seed nếu phù hợp.

Không so kết quả của một thuật toán trên instance nhỏ với OPT của instance khác.

## 18. Quy trình xác định loại bảo đảm

Khi gặp một bài toán tối ưu, hãy đi theo các bước:

1. **Xác định thời điểm biết dữ liệu.** Có toàn bộ input trước khi quyết định hay dữ liệu đến dần?
2. **Xác định quyết định có thể đảo ngược không.** Nếu không, thiếu thông tin tương lai có thể là yếu tố chính.
3. **Định nghĩa OPT.** OPT của instance đầy đủ hay OPT biết trước toàn bộ chuỗi?
4. **Chọn thước đo.** Minimization hay maximization? Chi phí hoặc lợi ích cụ thể là gì?
5. **Nếu trực tuyến, xác định đối thủ.** Đối thủ cố định hay thích nghi? Thuật toán xác định hay ngẫu nhiên?
6. **Nếu ngoại tuyến, xác định mục tiêu xấp xỉ.** Hệ số \(\alpha\), PTAS hay FPTAS?
7. **Viết bất đẳng thức.** Nêu rõ chiều của tỉ số và hằng số cộng nếu có.
8. **Chứng minh tính hợp lệ.** Thuật toán luôn tạo lời giải thỏa ràng buộc không?
9. **Chứng minh hệ số.** Dùng bất biến, matching, charging, potential hoặc lập luận đối thủ phù hợp.
10. **Phân tích thời gian và bộ nhớ.** Bảo đảm chất lượng không thay thế phân tích tài nguyên.
11. **Kiểm tra cận dưới.** Cận áp dụng cho thuật toán, cho bài toán hay cho mô hình thông tin?
12. **Benchmark.** Tính tỉ số thực nghiệm trên cùng instance hoặc chuỗi, và ghi rõ đây là quan sát chứ không phải chứng minh worst-case.

## 19. Những nhầm lẫn thường gặp

### 19.1. Cho rằng mọi tỉ số so với OPT đều là cùng một khái niệm

Công thức có thể giống nhau nhưng mô hình thông tin khác nhau. Tỉ số cạnh tranh có yếu tố quyết định trực tuyến; bảo đảm xấp xỉ thường xét thuật toán ngoại tuyến nhận toàn bộ instance.

### 19.2. Cho rằng OPT trực tuyến cũng không biết tương lai

Trong định nghĩa cạnh tranh chuẩn, OPT là chuẩn ngoại tuyến biết toàn bộ chuỗi. Nếu OPT cũng bị giới hạn thông tin như A, phép so sánh không còn đo cái giá của việc thiếu thông tin.

### 19.3. Cho rằng thuật toán xấp xỉ không cần biết toàn bộ dữ liệu

Thuật toán xấp xỉ ngoại tuyến được cấp toàn bộ instance. Nếu dữ liệu đến dần, cần thêm mô hình online và chứng minh cạnh tranh.

### 19.4. Đảo chiều tỉ số cho bài toán tối đa hóa

Với minimization, ALG ≤ αOPT. Với maximization, thường dùng ALG ≥ OPT/α. Đảo chiều có thể khiến một bảo đảm tốt trở thành phát biểu vô nghĩa.

### 19.5. Nhầm cận trên với cận dưới

Một thuật toán đạt 2-approx không chứng minh hệ số 2 là tốt nhất có thể. Cần một kết quả hardness hoặc cận dưới riêng để nói không thể cải thiện.

### 19.6. Dùng benchmark để tuyên bố hệ số worst-case

Một tập instance hữu hạn không đại diện cho mọi instance. Bảo đảm worst-case cần chứng minh toán học.

### 19.7. Bỏ qua chi phí khởi tạo

Nếu OPT nhỏ, một chi phí cố định có thể làm tỉ số thuần rất lớn. Cần xem định nghĩa có hằng số cộng hoặc quy ước loại bỏ instance suy biến hay không.

### 19.8. Không nêu mô hình đối thủ

Một thuật toán ngẫu nhiên có thể có bảo đảm trước đối thủ cố định nhưng không có cùng bảo đảm trước đối thủ thích nghi. Thiếu mô tả đối thủ khiến tuyên bố chưa đủ rõ.

## 20. Bài tập tự kiểm tra

### Bài 1: Mô hình thông tin

Một thuật toán nhận từng yêu cầu đặt chỗ và phải chấp nhận hoặc từ chối ngay. Đây là mô hình nào?

**Đáp án tham khảo:** Trực tuyến, vì quyết định được đưa ra trước khi biết toàn bộ yêu cầu tương lai.

### Bài 2: OPT trực tuyến

Trong phân tích cạnh tranh, OPT thường được phép biết điều gì?

**Đáp án tham khảo:** Biết trước toàn bộ chuỗi yêu cầu, nhưng vẫn tuân theo các quy tắc hợp lệ của bài toán.

### Bài 3: Tỉ số cạnh tranh

Với bài toán tối thiểu hóa, phát biểu c-competitive có dạng nào?

**Đáp án tham khảo:**

\[
Cost_A(\sigma)\leq cOPT(\sigma)+\beta
\]

với mọi chuỗi hợp lệ \(\sigma\), trong đó có thể chọn \(\beta=0\) nếu định nghĩa không cần hằng số cộng.

### Bài 4: Bài toán tối đa hóa

Một thuật toán 3-approx cho bài toán tối đa hóa thường bảo đảm gì?

**Đáp án tham khảo:**

\[
ALG(x)\geq OPT(x)/3
\]

theo quy ước tỉ số nêu trong bài.

### Bài 5: Ski rental

Giá thuê mỗi ngày là 1 và giá mua là B. OPT nếu biết trước T ngày sử dụng là bao nhiêu?

**Đáp án tham khảo:**

\[
OPT(T)=\min(T,B)
\]

### Bài 6: Chiến lược ski rental

Chiến lược thuê đến ngưỡng B rồi mua có bảo đảm cạnh tranh nào trong mô hình chuẩn?

**Đáp án tham khảo:** 2-competitive, vì chi phí không vượt 2 min(T,B).

### Bài 7: Matching

Vì sao mọi vertex cover có kích thước ít nhất |M| với M là matching?

**Đáp án tham khảo:** M có các cạnh đôi một không chung đỉnh; vertex cover phải chọn ít nhất một đầu mút của mỗi cạnh, và các đầu mút được chọn phải là các đỉnh khác nhau.

### Bài 8: Vertex Cover 2-approx

Thuật toán chọn cả hai đầu mút của mỗi cạnh trong matching cực đại có kích thước bao nhiêu?

**Đáp án tham khảo:** \(|C|=2|M|\leq2OPT\), nên là 2-approx.

### Bài 9: Tính hợp lệ

Một thuật toán trả tập đỉnh nhỏ nhưng bỏ sót một cạnh không được phủ. Nó có phải là nghiệm xấp xỉ không?

**Đáp án tham khảo:** Không. Nó không phải vertex cover hợp lệ; bảo đảm xấp xỉ yêu cầu nghiệm thỏa ràng buộc.

### Bài 10: Đối thủ cố định

Đối thủ cố định trong phân tích thuật toán ngẫu nhiên chọn chuỗi khi nào?

**Đáp án tham khảo:** Chọn toàn bộ chuỗi trước khi thấy kết quả ngẫu nhiên của thuật toán.

### Bài 11: Kỳ vọng

Nếu \(\mathbb{E}[Cost_A(\sigma)]\leq2OPT(\sigma)\), có nghĩa mọi lần chạy đều tốn không quá 2OPT không?

**Đáp án tham khảo:** Không. Đây chỉ là bảo đảm kỳ vọng theo ngẫu nhiên; một số lần chạy có thể vượt ngưỡng.

### Bài 12: PTAS và FPTAS

Khác biệt chính về thời gian là gì?

**Đáp án tham khảo:** PTAS đa thức theo kích thước input khi \(\varepsilon\) cố định; FPTAS đa thức theo cả kích thước input và \(1/\varepsilon\).

### Bài 13: Cận dưới

Một thuật toán 2-approx có chứng minh mọi thuật toán đa thức phải kém hơn hệ số 2 không?

**Đáp án tham khảo:** Không. Cần kết quả hardness of approximation riêng.

### Bài 14: Cùng bài toán, hai mô hình

Lập lịch công việc đến dần và lập lịch khi biết toàn bộ danh sách khác nhau ở đâu?

**Đáp án tham khảo:** Bản trực tuyến phải gán công việc ngay khi đến; bản ngoại tuyến được xem toàn bộ danh sách trước. Vì vậy một bản dùng tỉ số cạnh tranh, bản kia có thể dùng bảo đảm xấp xỉ.

### Bài 15: Benchmark

Nếu 1.000 instance thử nghiệm đều có tỉ số 1.1, có thể tuyên bố thuật toán 1.1-approx không?

**Đáp án tham khảo:** Không. Benchmark chỉ mô tả tập đã thử; cần chứng minh bảo đảm cho mọi instance thuộc miền áp dụng.

## 21. Ghi nhớ

Tỉ số cạnh tranh đánh giá thuật toán trực tuyến khi nó phải quyết định trước khi biết tương lai. Với bài toán tối thiểu hóa, một dạng bảo đảm là:

\[
Cost_A(\sigma)\leq cOPT(\sigma)+\beta
\]

trên mọi chuỗi yêu cầu hợp lệ. OPT là chuẩn ngoại tuyến biết trước toàn bộ chuỗi. Đối thủ, tính xác định hay ngẫu nhiên và cách lấy kỳ vọng đều là một phần của mô hình.

Bảo đảm xấp xỉ đánh giá thuật toán ngoại tuyến được cung cấp toàn bộ instance. Với minimization, thường viết \(ALG(x)\leq\alpha OPT(x)\); với maximization, thường viết \(ALG(x)\geq OPT(x)/\alpha\). Thuật toán phải trả lời hợp lệ và đạt hệ số cho mọi instance trong phạm vi xét.

Ski rental minh họa tỉ số cạnh tranh 2 do không biết thời gian sử dụng trong tương lai. Vertex Cover minh họa bảo đảm xấp xỉ 2: matching cực đại cho cận dưới \(|M|\leq OPT\), còn thuật toán chọn hai đầu mút mỗi cạnh nên có \(|C|=2|M|\leq2OPT\).

Hai loại bảo đảm có thể có công thức tương tự nhưng đo hai giới hạn khác nhau: thiếu thông tin tương lai và giới hạn tính toán nghiệm tối ưu. Khi trình bày kết quả, hãy nêu mô hình thông tin, đối thủ, hàm mục tiêu, chiều tỉ số, hằng số cộng, bảo đảm ngẫu nhiên và thời gian chạy. Benchmark giúp quan sát hiệu năng trên dữ liệu thực tế, nhưng không thay thế chứng minh worst-case.
