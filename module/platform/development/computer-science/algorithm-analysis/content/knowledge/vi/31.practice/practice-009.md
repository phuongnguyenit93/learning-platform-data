# Chỉ rõ nguồn ngẫu nhiên trong một phân tích kỳ vọng

Một phân tích kỳ vọng chỉ có ý nghĩa khi ta nói rõ đại lượng nào được xem là ngẫu nhiên và phân phối xác suất của nó là gì. Trong phân tích thuật toán, nguồn ngẫu nhiên có thể đến từ dữ liệu đầu vào, từ các lựa chọn ngẫu nhiên bên trong thuật toán, hoặc từ môi trường thực thi. Ba nguồn này mô tả ba mô hình khác nhau. Nếu không phân biệt chúng, ta có thể chứng minh một kết quả đúng cho đầu vào ngẫu nhiên nhưng lại trình bày như thể nó đúng cho mọi đầu vào của một thuật toán ngẫu nhiên.

Ví dụ, tìm kiếm tuyến tính trên mảng có vị trí khóa được chọn đều ngẫu nhiên có số phép so sánh kỳ vọng \((n+1)/2\). Thuật toán không hề tung đồng xu; sự ngẫu nhiên nằm trong vị trí khóa của đầu vào. Ngược lại, quicksort chọn pivot ngẫu nhiên có thể được phân tích trên một mảng cố định bất kỳ; sự ngẫu nhiên nằm trong các lựa chọn pivot do thuật toán thực hiện. Một chương trình chạy chậm vì lịch CPU hoặc độ trễ mạng dao động lại liên quan đến môi trường, không tự động trở thành một phân tích kỳ vọng của thuật toán.

Bài học này xây dựng cách khai báo nguồn ngẫu nhiên bằng không gian xác suất, biến ngẫu nhiên và phân phối. Ta sẽ phân biệt kỳ vọng theo đầu vào với kỳ vọng theo bit ngẫu nhiên của thuật toán, dùng kỳ vọng có điều kiện để phân tích từng bước, rồi thực hành với tìm kiếm tuyến tính, quicksort ngẫu nhiên và băm phổ dụng. Cuối cùng, ta lập một mẫu kiểm tra để không bỏ sót giả định về tính độc lập, đối thủ và cách sinh số ngẫu nhiên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nêu rõ nguồn ngẫu nhiên trong một phân tích kỳ vọng.
- Phân biệt đầu vào ngẫu nhiên, lựa chọn ngẫu nhiên nội bộ và biến động môi trường.
- Mô hình hóa đầu vào X và băng ngẫu nhiên R bằng không gian xác suất.
- Viết đúng kỳ vọng thời gian trên đầu vào cố định và kỳ vọng theo phân phối đầu vào.
- Phân biệt thời gian kỳ vọng trường hợp xấu nhất với thời gian trung bình trên đầu vào.
- Dùng luật kỳ vọng toàn phần và kỳ vọng có điều kiện để phân tích thuật toán.
- Phân tích số phép so sánh của tìm kiếm tuyến tính khi vị trí khóa ngẫu nhiên.
- Chứng minh cận kỳ vọng của số phép so sánh trong quicksort chọn pivot ngẫu nhiên.
- Phân tích xác suất va chạm của một họ hàm băm phổ dụng.
- Nhận diện giả định độc lập và mô hình đối thủ.
- Phân biệt thuật toán Las Vegas và Monte Carlo trong cách sử dụng ngẫu nhiên.
- Ghi lại nguồn ngẫu nhiên và giả định cần thiết để người khác tái lập phân tích.

## 2. Ba nơi có thể xuất hiện sự ngẫu nhiên

### 2.1. Ngẫu nhiên trong dữ liệu đầu vào

Đầu vào X được lấy từ một phân phối D. Thuật toán có thể hoàn toàn xác định: cùng một đầu vào luôn tạo cùng đường thực thi.

Kỳ vọng thời gian chạy khi đó là:

\[
\mathbb{E}_{X\sim D}[T(X)].
\]

Chỉ X được lấy ngẫu nhiên theo D. Không gian lựa chọn của thuật toán không cần chứa bit ngẫu nhiên.

Ví dụ:

- Một hoán vị được chọn đều trong tất cả n! hoán vị.
- Vị trí của phần tử cần tìm được chọn đều trong mảng.
- Các khóa được sinh độc lập theo một phân phối đã cho.
- Đồ thị được chọn từ một mô hình ngẫu nhiên như G(n,p).

Kết quả kỳ vọng phụ thuộc trực tiếp vào phân phối D. Nếu đổi phân phối đầu vào, kết quả có thể thay đổi dù mã thuật toán không đổi.

### 2.2. Ngẫu nhiên trong thuật toán

Một thuật toán ngẫu nhiên có thể tự rút các bit hoặc lấy mẫu để quyết định bước tiếp theo. Ký hiệu R biểu diễn toàn bộ băng ngẫu nhiên hoặc chuỗi lựa chọn ngẫu nhiên mà thuật toán sử dụng.

Với đầu vào cố định x, thời gian chạy là một biến ngẫu nhiên theo R:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Đây là cách phân tích quan trọng của thuật toán ngẫu nhiên: giữ nguyên đầu vào và lấy kỳ vọng theo lựa chọn nội bộ của thuật toán.

Ví dụ:

- Quicksort chọn pivot ngẫu nhiên.
- Thuật toán chọn mẫu ngẫu nhiên trước khi xử lý.
- Thuật toán kiểm tra một chứng cứ bằng cách lấy ngẫu nhiên vị trí.
- Thuật toán băm chọn một hàm từ họ hàm băm tại thời điểm khởi tạo.
- Thuật toán Las Vegas chọn các bước ngẫu nhiên nhưng luôn trả lời đúng.

Một kết quả mạnh thường có dạng: với mọi đầu vào cố định x, kỳ vọng theo R của thời gian chạy không vượt một cận nào đó.

### 2.3. Ngẫu nhiên từ môi trường thực thi

Thời gian đo trên máy có thể thay đổi do:

- Lịch cấp CPU của hệ điều hành.
- Tác vụ nền.
- Độ trễ mạng.
- Cache nóng hoặc lạnh.
- Tranh chấp bộ nhớ.
- Tải của máy chủ.
- Nhiễu từ thiết bị lưu trữ.

Ta có thể ký hiệu các yếu tố môi trường là E và viết thời gian đo được thành \(T(X,R,E)\). Tuy nhiên, nếu mục tiêu là phân tích thuật toán, không nên âm thầm đưa E vào mô hình xác suất.

Chỉ lấy kỳ vọng theo E khi câu hỏi thực sự liên quan đến hiệu năng hệ thống dưới một mô hình tải hoặc lịch chạy cụ thể. Nếu đang chứng minh số phép so sánh của quicksort, độ trễ của hệ điều hành không phải nguồn ngẫu nhiên cần thiết cho chứng minh đó.

### 2.4. Bảng phân biệt

| Nguồn ngẫu nhiên | Biến được lấy mẫu | Thuật toán có thể xác định không? | Ví dụ |
|---|---|---|---|
| Đầu vào | X theo D | Có | Tìm kiếm trên vị trí khóa đều |
| Nội bộ thuật toán | R theo phân phối bit hoặc lựa chọn | Không | Quicksort chọn pivot ngẫu nhiên |
| Môi trường | E theo mô hình vận hành | Có hoặc không | Độ trễ mạng, lịch CPU |
| Kết hợp | (X,R), có thể thêm E | Tùy mô hình | Đầu vào ngẫu nhiên và pivot ngẫu nhiên |

Không được kết luận rằng một thuật toán có thời gian kỳ vọng tốt trên mọi đầu vào chỉ vì nó chạy nhanh trên đầu vào ngẫu nhiên. Cũng không được kết luận rằng thuật toán ngẫu nhiên có thời gian kỳ vọng tốt trên từng đầu vào chỉ từ một thí nghiệm với nhiều đầu vào khác nhau.

## 3. Mô hình xác suất cho phân tích thuật toán

### 3.1. Không gian xác suất

Một mô hình xác suất được mô tả bởi bộ ba:

\[
(\Omega,\mathcal{F},\Pr),
\]

trong đó:

- \(\Omega\) là tập tất cả kết quả có thể xảy ra.
- \(\mathcal{F}\) là tập các biến cố được xét.
- \(\Pr\) gán xác suất cho các biến cố.

Trong phân tích thuật toán rời rạc, ta thường có thể mô tả \(\Omega\) trực tiếp và dùng xác suất trên các lựa chọn hữu hạn.

Ví dụ, nếu thuật toán tung một đồng xu công bằng ba lần, \(\Omega\) gồm tám chuỗi bit có xác suất bằng nhau.

### 3.2. Biến ngẫu nhiên

Biến ngẫu nhiên là một hàm gán một giá trị số cho mỗi kết quả trong không gian xác suất.

Ví dụ:

- \(C\): số phép so sánh.
- \(T\): thời gian chạy theo mô hình số bước.
- \(M\): số lần va chạm trong bảng băm.
- \(K\): số lần thuật toán lấy mẫu.
- \(S\): kích thước vùng nhớ đang sử dụng.

Kỳ vọng của biến ngẫu nhiên rời rạc C là:

\[
\mathbb{E}[C]
=
\sum_{c}c\Pr[C=c].
\]

Ta phải xác định phân phối của C bằng cách xác định nguồn ngẫu nhiên nào tạo ra nó.

### 3.3. Ký hiệu kỳ vọng có chỉ số

Để tránh nhầm lẫn, nên ghi nguồn lấy kỳ vọng:

\[
\mathbb{E}_{X\sim D}[T(X)]
\]

là kỳ vọng theo đầu vào X.

\[
\mathbb{E}_{R}[T(x,R)]
\]

là kỳ vọng theo ngẫu nhiên nội bộ R với x cố định.

Nếu cả đầu vào và thuật toán đều ngẫu nhiên:

\[
\mathbb{E}_{X\sim D,R}[T(X,R)].
\]

Ký hiệu có chỉ số giúp người đọc nhận ra ngay mô hình đang được sử dụng.

### 3.4. Kỳ vọng lồng nhau

Nếu X và R độc lập, ta có thể viết:

\[
\mathbb{E}_{X,R}[T(X,R)]
=
\mathbb{E}_{X}
\left[
\mathbb{E}_{R}[T(X,R)\mid X]
\right].
\]

Ý nghĩa: trước hết cố định đầu vào X và lấy kỳ vọng theo thuật toán; sau đó lấy trung bình kết quả đó theo phân phối đầu vào.

Nếu X và R không độc lập, vẫn có thể dùng luật kỳ vọng có điều kiện, nhưng phải mô tả đúng phân phối chung. Không được tự giả định độc lập nếu cách sinh đầu vào và hạt giống thuật toán có liên hệ.

## 4. Ba phát biểu thường bị nhầm lẫn

### 4.1. Trung bình trên đầu vào ngẫu nhiên

Với thuật toán xác định A và đầu vào \(X\sim D\):

\[
\mathbb{E}_{X\sim D}[T_A(X)]\le f(n).
\]

Phát biểu này nói rằng thời gian trung bình theo phân phối D bị chặn bởi f(n).

Nó không bảo đảm mọi đầu vào đều có thời gian không vượt f(n). Một số đầu vào có thể rất tốn kém nhưng hiếm theo D.

### 4.2. Kỳ vọng của thuật toán ngẫu nhiên trên từng đầu vào

Với thuật toán ngẫu nhiên A và đầu vào x cố định:

\[
\mathbb{E}_{R}[T_A(x,R)]\le f(|x|).
\]

Nếu bất đẳng thức đúng với mọi x, đây là bảo đảm kỳ vọng theo ngẫu nhiên nội bộ trong trường hợp xấu nhất trên đầu vào.

Ta có thể lấy cực đại theo x:

\[
\max_{|x|=n}
\mathbb{E}_{R}[T_A(x,R)].
\]

Đây là thời gian kỳ vọng trường hợp xấu nhất theo đầu vào.

### 4.3. Kỳ vọng chung theo đầu vào và thuật toán

Nếu đầu vào cũng được lấy từ D và thuật toán cũng dùng R:

\[
\mathbb{E}_{X\sim D,R}[T_A(X,R)].
\]

Đây là trung bình qua cả hai nguồn. Nó có thể nhỏ hơn nhiều so với bảo đảm trường hợp xấu nhất trên đầu vào.

### 4.4. Vì sao không được đổi chỗ cực đại và kỳ vọng?

Hai biểu thức:

\[
\max_x \mathbb{E}_R[T(x,R)]
\]

và:

\[
\mathbb{E}_R[\max_x T(x,R)]
\]

không nhất thiết bằng nhau.

Biểu thức thứ nhất cho phép mỗi đầu vào có phân phối thời gian riêng rồi lấy kỳ vọng; biểu thức thứ hai chọn đầu vào xấu nhất sau khi đã biết kết quả ngẫu nhiên R. Đó là hai mô hình thứ tự lựa chọn khác nhau.

Tương tự, trung bình theo một phân phối đầu vào D không thể thay cho cực đại trên mọi đầu vào.

## 5. Mẫu khai báo nguồn ngẫu nhiên

Trước khi tính kỳ vọng, hãy ghi rõ các thành phần sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đối tượng ngẫu nhiên | X, R hay E là biến ngẫu nhiên? |
| Phân phối | Phân phối đều, độc lập, có điều kiện hay phân phối khác? |
| Đối tượng cố định | Đầu vào x, tập khóa hay cấu trúc dữ liệu nào được giữ cố định? |
| Biến cần phân tích | Số so sánh, thời gian, lỗi hay bộ nhớ? |
| Quan hệ độc lập | Các lần rút mẫu có độc lập không? |
| Đối thủ | Đối thủ chọn đầu vào trước hay sau khi thấy lựa chọn ngẫu nhiên? |
| Kết quả | Kỳ vọng theo nguồn nào và áp dụng cho lớp đầu vào nào? |

Một phát biểu tốt có thể viết như sau:

> Cố định tùy ý mảng gồm n khóa phân biệt. Thuật toán chọn mỗi pivot đồng đều trong đoạn đang xử lý, độc lập với các lựa chọn trước đó khi điều kiện theo đoạn hiện tại được xác định. Kỳ vọng số phép so sánh được lấy theo các lựa chọn pivot, không lấy trung bình theo phân phối đầu vào.

Đây là một mô hình có thể kiểm tra và chứng minh.

## 6. Ví dụ 1: Tìm kiếm tuyến tính với vị trí khóa ngẫu nhiên

### 6.1. Mô tả

Có mảng gồm n phần tử. Giả sử khóa cần tìm chắc chắn xuất hiện và vị trí của nó được chọn đều trong n vị trí.

Thuật toán tìm kiếm tuyến tính là xác định. Nguồn ngẫu nhiên nằm ở đầu vào: vị trí xuất hiện của khóa.

Gọi X là vị trí của khóa, đánh số từ 1 đến n:

\[
\Pr[X=i]=\frac{1}{n}.
\]

Số phép so sánh C bằng X.

### 6.2. Tính kỳ vọng

Ta có:

\[
\mathbb{E}[C]
=
\sum_{i=1}^{n}i\Pr[X=i].
\]

Thay phân phối đều:

\[
\mathbb{E}[C]
=
\frac{1}{n}\sum_{i=1}^{n}i
=
\frac{n(n+1)}{2n}.
\]

Do đó:

\[
\boxed{\mathbb{E}[C]=\frac{n+1}{2}.}
\]

Đây là kỳ vọng theo vị trí khóa trong đầu vào, không phải kỳ vọng theo ngẫu nhiên của thuật toán.

### 6.3. Khi khóa có thể không tồn tại

Giả sử xác suất khóa có mặt là q. Nếu có mặt, vị trí được chọn đều; nếu không có mặt, thuật toán kiểm tra đủ n phần tử.

Khi đó:

\[
\mathbb{E}[C]
=
q\frac{n+1}{2}
+
(1-q)n.
\]

Công thức cho thấy kết quả phụ thuộc xác suất không tìm thấy. Chỉ nói “vị trí ngẫu nhiên” mà không nêu khả năng vắng mặt là chưa đủ.

### 6.4. Phân phối vị trí không đều

Nếu xác suất khóa nằm ở vị trí i là \(p_i\), với:

\[
\sum_{i=1}^{n}p_i=1,
\]

thì:

\[
\mathbb{E}[C]=\sum_{i=1}^{n}i p_i.
\]

Nếu các vị trí đầu có xác suất lớn hơn, kỳ vọng nhỏ hơn. Nếu các vị trí cuối có xác suất lớn hơn, kỳ vọng tăng.

### 6.5. Kết luận đúng và kết luận sai

Kết luận đúng:

- Với vị trí khóa phân bố đều và khóa chắc chắn có mặt, số phép so sánh kỳ vọng là \((n+1)/2\).

Kết luận sai:

- Tìm kiếm tuyến tính luôn dùng khoảng n/2 phép so sánh.
- Thuật toán tìm kiếm tuyến tính có ngẫu nhiên nội bộ.
- Mọi đầu vào có cùng số phép so sánh kỳ vọng.

## 7. Ví dụ 2: Quicksort chọn pivot ngẫu nhiên

### 7.1. Nguồn ngẫu nhiên

Cố định một mảng gồm n khóa phân biệt. Quicksort chọn pivot ngẫu nhiên đồng đều trong đoạn đang xử lý.

Đầu vào được giữ cố định. Nguồn ngẫu nhiên duy nhất trong phân tích là chuỗi lựa chọn pivot R.

Ta muốn tính kỳ vọng số phép so sánh khóa:

\[
\mathbb{E}_R[C(x,R)].
\]

### 7.2. Đánh số theo thứ tự khóa

Gọi các khóa theo thứ tự tăng dần là:

\[
z_1<z_2<\cdots<z_n.
\]

Xét cặp khóa \(z_i,z_j\) với \(i<j\).

Hai khóa này được so sánh khi nào?

Trong quicksort, hai khóa được so sánh nếu một trong hai khóa trở thành pivot đầu tiên được chọn trong tập các khóa từ \(z_i\) đến \(z_j\). Nếu một khóa ở giữa được chọn trước, hai khóa sẽ thuộc hai phân đoạn khác nhau và không còn được so sánh trực tiếp.

### 7.3. Xác suất một cặp được so sánh

Tập khóa nằm giữa hai đầu mút và bao gồm cả hai có:

\[
j-i+1
\]

phần tử.

Do pivot được chọn đồng đều, mỗi phần tử trong tập này có xác suất như nhau trở thành pivot đầu tiên.

Cặp \(z_i,z_j\) được so sánh nếu pivot đầu tiên là \(z_i\) hoặc \(z_j\). Có hai lựa chọn thuận lợi, nên:

\[
\Pr[z_i,z_j\text{ được so sánh}]
=
\frac{2}{j-i+1}.
\]

### 7.4. Biến chỉ thị

Đặt biến ngẫu nhiên:

\[
I_{ij}=
\begin{cases}
1 & \text{nếu }z_i,z_j\text{ được so sánh},\\
0 & \text{nếu không.}
\end{cases}
\]

Tổng số phép so sánh là:

\[
C=\sum_{1\le i<j\le n}I_{ij}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[C]
=
\sum_{1\le i<j\le n}\mathbb{E}[I_{ij}].
\]

Vì kỳ vọng của biến chỉ thị bằng xác suất biến cố:

\[
\mathbb{E}[I_{ij}]
=
\Pr[I_{ij}=1]
=
\frac{2}{j-i+1}.
\]

Suy ra:

\[
\mathbb{E}[C]
=
\sum_{1\le i<j\le n}
\frac{2}{j-i+1}.
\]

### 7.5. Gom tổng theo khoảng cách

Đặt \(d=j-i\). Với mỗi d từ 1 đến n-1, có n-d cặp cách nhau d vị trí.

Do đó:

\[
\mathbb{E}[C]
=
2\sum_{d=1}^{n-1}\frac{n-d}{d+1}.
\]

Đặt số điều hòa:

\[
H_n=\sum_{k=1}^{n}\frac{1}{k}.
\]

Ta thu được:

\[
\boxed{
\mathbb{E}[C]
=
2(n+1)H_n-4n.
}
\]

Vì:

\[
H_n=\ln n+O(1),
\]

nên:

\[
\mathbb{E}[C]=O(n\log n).
\]

Kết quả này đúng với mọi đầu vào cố định có các khóa phân biệt; kỳ vọng được lấy theo các lựa chọn pivot ngẫu nhiên.

### 7.6. Điều gì đã được ngẫu nhiên hóa?

Không phải thứ tự đầu vào. Mảng có thể đã sắp xếp, giảm dần hoặc theo bất kỳ thứ tự cố định nào. Quicksort ngẫu nhiên chọn pivot để tránh việc cấu trúc đầu vào cố định buộc thuật toán luôn phân hoạch lệch.

Nếu thay bằng quicksort chọn phần tử đầu tiên làm pivot và giả sử đầu vào là hoán vị ngẫu nhiên, ta có một phân tích khác: thuật toán xác định nhưng đầu vào được lấy từ phân phối hoán vị. Hai cách có thể dẫn đến cận kỳ vọng tương tự, nhưng nguồn xác suất khác nhau.

## 8. Ví dụ 3: Băm phổ dụng và xác suất va chạm

### 8.1. Mô hình

Có tập khóa cố định S gồm n khóa khác nhau và bảng băm có m ô.

Ta chọn một hàm băm h ngẫu nhiên từ một họ hàm băm H. Giả sử họ này thỏa tính chất phổ dụng:

\[
\Pr_{h\sim H}[h(x)=h(y)]\le\frac{1}{m}
\]

với mọi cặp khóa khác nhau x và y.

Nguồn ngẫu nhiên là lựa chọn hàm h. Tập khóa S được giữ cố định.

### 8.2. Đếm cặp va chạm

Với mỗi cặp không thứ tự \(\{x,y\}\), đặt:

\[
I_{xy}=
\begin{cases}
1 & \text{nếu }h(x)=h(y),\\
0 & \text{nếu không.}
\end{cases}
\]

Số cặp va chạm là:

\[
M=\sum_{\{x,y\}\subseteq S}I_{xy}.
\]

Có \(\binom{n}{2}\) cặp khóa.

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[M]
=
\sum_{\{x,y\}\subseteq S}\mathbb{E}[I_{xy}].
\]

Từ tính phổ dụng:

\[
\mathbb{E}[I_{xy}]
=
\Pr[h(x)=h(y)]
\le\frac{1}{m}.
\]

Do đó:

\[
\boxed{
\mathbb{E}[M]\le\frac{\binom{n}{2}}{m}.
}
\]

### 8.3. Không cần độc lập giữa mọi cặp

Để dùng tính tuyến tính của kỳ vọng, không cần các biến chỉ thị \(I_{xy}\) độc lập với nhau. Chỉ cần biết kỳ vọng riêng của từng biến.

Đây là điểm thường bị nhầm: tổng kỳ vọng luôn bằng tổng các kỳ vọng hữu hạn, ngay cả khi các biến phụ thuộc.

Nếu muốn chứng minh xác suất nhiều va chạm đồng thời hoặc phương sai của M, có thể cần thông tin mạnh hơn về sự phụ thuộc.

### 8.4. Giới hạn của kết quả

Kết quả trên giả sử tập khóa được cố định trước khi hàm h được chọn hoặc ít nhất độc lập với lựa chọn h theo mô hình đang xét.

Nếu đối thủ được xem h rồi mới chọn khóa có chủ đích gây va chạm, bảo đảm phổ dụng cho từng cặp khóa cố định không tự động bảo vệ trước đối thủ thích nghi như vậy.

Vì thế, phải nói rõ thời điểm đối thủ chọn dữ liệu so với thời điểm thuật toán chọn hàm băm.

## 9. Luật kỳ vọng toàn phần và kỳ vọng có điều kiện

### 9.1. Luật kỳ vọng toàn phần

Với biến ngẫu nhiên C và biến cố phân hoạch theo các trường hợp B:

\[
\mathbb{E}[C]
=
\sum_b \mathbb{E}[C\mid B=b]\Pr[B=b].
\]

Ta có thể chia thuật toán thành các trường hợp, tính kỳ vọng trong mỗi trường hợp rồi lấy trung bình theo xác suất xảy ra trường hợp đó.

### 9.2. Ví dụ tìm kiếm có khả năng vắng mặt

Gọi B là biến cố khóa có mặt. Nếu:

\[
\Pr[B]=q,
\]

thì:

\[
\mathbb{E}[C]
=
\mathbb{E}[C\mid B]\Pr[B]
+
\mathbb{E}[C\mid\neg B]\Pr[\neg B].
\]

Với vị trí đều khi có mặt:

\[
\mathbb{E}[C\mid B]=\frac{n+1}{2},
\qquad
\mathbb{E}[C\mid\neg B]=n.
\]

Thay vào:

\[
\mathbb{E}[C]
=
q\frac{n+1}{2}+(1-q)n.
\]

### 9.3. Kỳ vọng có điều kiện trong thuật toán nhiều bước

Một thuật toán ngẫu nhiên có thể đưa ra lựa chọn ở từng bước. Ta có thể cố định lịch sử các bước trước đó, rồi phân tích lựa chọn kế tiếp.

Ví dụ, trong quicksort, sau khi biết pivot hiện tại, hai đoạn con được xác định. Ta phân tích kỳ vọng số so sánh còn lại có điều kiện theo pivot, rồi lấy trung bình qua mọi pivot có thể.

Cách này tạo ra truy hồi kỳ vọng.

### 9.4. Tuyến tính của kỳ vọng

Nếu:

\[
C=X_1+\cdots+X_k,
\]

thì:

\[
\mathbb{E}[C]
=
\mathbb{E}[X_1]+\cdots+\mathbb{E}[X_k].
\]

Không cần các \(X_i\) độc lập.

Tính chất này đặc biệt hữu ích khi đếm số lần một sự kiện xảy ra bằng biến chỉ thị, như số cặp được so sánh, số va chạm hoặc số lần một phần tử được lấy mẫu.

## 10. Độc lập, có điều kiện và các giả định phải nêu

### 10.1. Độc lập không phải mặc định

Nhiều chứng minh giả định các lần rút ngẫu nhiên độc lập. Ví dụ, nếu mỗi lần chọn pivot là một phép lấy mẫu đều trong đoạn hiện tại, cần mô tả điều kiện của phép lấy mẫu ở từng bước.

Một thuật toán có thể dùng bộ sinh số giả ngẫu nhiên với trạng thái liên tục. Các đầu ra không tự động là các biến độc lập thực sự trong mô hình toán học.

### 10.2. Độc lập có điều kiện

Một số lựa chọn có thể không độc lập vô điều kiện nhưng độc lập khi đã biết lịch sử trước đó.

Ví dụ, thuật toán chọn một pivot đồng đều từ đoạn hiện tại. Phân phối pivot phụ thuộc vào đoạn hiện tại, mà đoạn này phụ thuộc các pivot trước. Tuy nhiên, điều kiện theo trạng thái hiện tại, pivot mới vẫn được chọn đồng đều trong đoạn đó.

Phân tích cần dùng xác suất có điều kiện đúng với trạng thái.

### 10.3. Không cần độc lập trong mọi phép cộng kỳ vọng

Nếu chỉ muốn tính kỳ vọng của tổng các biến chỉ thị, tính tuyến tính đủ dùng.

Nhưng để tính:

- Phương sai.
- Xác suất tất cả sự kiện cùng xảy ra.
- Cận đuôi mạnh.
- Xác suất thất bại sau nhiều vòng.

thì có thể cần độc lập, độc lập đôi một hoặc một điều kiện phụ thuộc có kiểm soát.

Không được dùng một định lý xác suất đòi hỏi độc lập nếu mô hình chỉ chứng minh được các xác suất biên.

## 11. Đối thủ chọn đầu vào trước hay sau ngẫu nhiên?

### 11.1. Đối thủ không thích nghi

Đối thủ chọn đầu vào x trước khi thuật toán sinh các bit ngẫu nhiên R.

Sau đó thuật toán chạy trên x với R. Ta phân tích:

\[
\max_x\mathbb{E}_R[T(x,R)].
\]

Đây là mô hình thường dùng khi chứng minh thuật toán ngẫu nhiên có thời gian kỳ vọng tốt trên mọi đầu vào cố định.

### 11.2. Đối thủ thích nghi

Một đối thủ thích nghi có thể quan sát một phần hoặc toàn bộ lựa chọn ngẫu nhiên rồi mới quyết định hành động tiếp theo.

Khi đó đầu vào hoặc chuỗi thao tác có thể phụ thuộc vào R. Phân phối chung không còn là tích đơn giản của một đầu vào cố định và một băng ngẫu nhiên độc lập.

Ví dụ, một bảng băm có hàm h được công khai. Nếu người dùng có thể gửi khóa sau khi biết h, họ có thể tìm các khóa va chạm có chủ đích.

### 11.3. Cách nêu mô hình đối thủ

Một báo cáo nên nói rõ:

- Đối thủ biết thuật toán đến mức nào?
- Đối thủ biết hạt giống hoặc hàm băm không?
- Đối thủ chọn đầu vào trước hay sau khi quan sát lựa chọn ngẫu nhiên?
- Đối thủ có thể điều chỉnh yêu cầu dựa trên các kết quả trước đó không?
- Thuật toán có thay đổi hạt giống hoặc làm mới cấu trúc ngẫu nhiên không?

Không có mô hình đối thủ rõ ràng, một bảo đảm xác suất có thể bị diễn giải rộng hơn phạm vi chứng minh.

## 12. Las Vegas và Monte Carlo

### 12.1. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng, nhưng thời gian chạy có thể là biến ngẫu nhiên.

Đại lượng thường phân tích là:

\[
\mathbb{E}_R[T(x,R)].
\]

Ví dụ, một thuật toán tìm kiếm cấu trúc có thể thử các lựa chọn ngẫu nhiên cho đến khi tìm được chứng cứ hợp lệ. Kết quả cuối luôn đúng, nhưng số lần thử thay đổi.

### 12.2. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được kiểm soát, nhưng kết quả có thể sai với xác suất nhỏ.

Đại lượng cần phân tích gồm:

\[
\Pr_R[\text{thuật toán trả lời sai trên }x].
\]

Có thể đồng thời phân tích thời gian và xác suất lỗi.

### 12.3. Lặp lại để giảm xác suất lỗi

Nếu một thuật toán Monte Carlo có xác suất lỗi độc lập mỗi lần chạy không vượt \(\delta\), và ta lặp k lần rồi dùng quy tắc tổng hợp phù hợp, xác suất lỗi có thể giảm theo k.

Tuy nhiên, công thức giảm lỗi phụ thuộc:

- Các lần chạy có độc lập không?
- Lỗi là một phía hay hai phía?
- Quy tắc bỏ phiếu hoặc kiểm tra kết quả là gì?

Không thể chỉ nói “chạy nhiều lần” mà không mô tả quy tắc và giả định độc lập.

## 13. Phân biệt ngẫu nhiên toán học với bộ sinh số trong chương trình

### 13.1. Mô hình lý thuyết

Chứng minh thường giả sử các bit ngẫu nhiên độc lập và công bằng, hoặc giả sử lựa chọn đều trong một tập hữu hạn.

Đây là mô hình toán học rõ ràng để phân tích.

### 13.2. Bộ sinh giả ngẫu nhiên

Trong chương trình, một bộ sinh giả ngẫu nhiên thường tạo chuỗi xác định từ seed. Nếu seed được chọn ngẫu nhiên, có thể mô hình hóa xác suất theo seed, nhưng các giá trị trong chuỗi không nhất thiết độc lập tuyệt đối như bit lý tưởng.

Khi áp dụng chứng minh lý thuyết vào chương trình thực tế, cần nêu:

- Bộ sinh nào được dùng.
- Seed được tạo từ đâu.
- Có tái sử dụng seed không.
- Phân phối đầu ra có phù hợp giả định của thuật toán không.
- Có nguy cơ đối thủ dự đoán được seed hay không.

### 13.3. Tái lập thí nghiệm

Trong thí nghiệm, lưu seed giúp tái tạo cùng chuỗi lựa chọn giả ngẫu nhiên. Điều này hữu ích để gỡ lỗi và so sánh phiên bản.

Để ước lượng kỳ vọng, cần nhiều seed độc lập hoặc được lấy theo quy trình lấy mẫu phù hợp. Lặp lại cùng một seed chỉ tái tạo cùng một lần chạy, không tạo thêm mẫu độc lập.

## 14. Từ kỳ vọng đến xác suất vượt ngưỡng

Kỳ vọng không cho biết toàn bộ phân phối. Hai thuật toán có cùng thời gian kỳ vọng có thể có độ biến động rất khác nhau.

Nếu C là số bước không âm, bất đẳng thức Markov cho biết:

\[
\Pr[C\ge a]\le\frac{\mathbb{E}[C]}{a}
\]

với \(a>0\).

Ví dụ, nếu thời gian kỳ vọng không vượt 100 đơn vị, ta có:

\[
\Pr[T\ge1000]\le0.1.
\]

Đây là cận tổng quát, có thể lỏng. Để có cận đuôi tốt hơn, cần giả định mạnh hơn về phân phối hoặc cấu trúc phụ thuộc.

Khi yêu cầu hệ thống có giới hạn thời gian nghiêm ngặt, chỉ báo cáo kỳ vọng có thể chưa đủ; cần phân tích xác suất vượt deadline hoặc phân vị cao.

## 15. Mẫu bài giải cho một phân tích kỳ vọng

Khi gặp bài toán, hãy viết theo trình tự sau:

**Bước 1: Xác định đại lượng cần phân tích.**

Ví dụ số phép so sánh C, thời gian T hoặc số va chạm M.

**Bước 2: Chỉ rõ nguồn ngẫu nhiên.**

Đầu vào X, lựa chọn nội bộ R, môi trường E hay kết hợp.

**Bước 3: Xác định đối tượng được giữ cố định.**

Ví dụ cố định mảng x, tập khóa S hoặc đồ thị G.

**Bước 4: Nêu phân phối.**

Đều, Bernoulli, phân phối đầu vào D, họ hàm băm phổ dụng hoặc phân phối có điều kiện.

**Bước 5: Định nghĩa biến ngẫu nhiên.**

Viết C, T hoặc M thành hàm của các biến ngẫu nhiên đã nêu.

**Bước 6: Tính kỳ vọng.**

Dùng tổng trực tiếp, biến chỉ thị, luật kỳ vọng toàn phần hoặc truy hồi kỳ vọng.

**Bước 7: Kiểm tra giả định.**

Độc lập, độc lập có điều kiện, tính đều, đối thủ và khả năng đầu vào thích nghi.

**Bước 8: Phát biểu đúng phạm vi kết quả.**

Nói rõ kết quả đúng cho đầu vào cố định, trung bình theo phân phối đầu vào hay trung bình theo cả hai nguồn.

## 16. Bảng kiểm nguồn ngẫu nhiên

Trước khi chấp nhận một lời giải, hãy kiểm tra:

| Câu hỏi | Dấu hiệu của một mô hình đầy đủ |
|---|---|
| Nguồn ngẫu nhiên nằm ở đâu? | Nêu rõ X, R hoặc E |
| Biến nào được giữ cố định? | Ghi rõ đầu vào hoặc cấu trúc |
| Phân phối là gì? | Nêu xác suất hoặc quy tắc lấy mẫu |
| Kỳ vọng lấy theo biến nào? | Dùng chỉ số dưới ký hiệu kỳ vọng |
| Có giả định độc lập không? | Nêu độc lập hoặc độc lập có điều kiện |
| Đối thủ chọn khi nào? | Trước hoặc sau khi thấy ngẫu nhiên |
| Biến cần phân tích là gì? | Số so sánh, thời gian, lỗi, va chạm |
| Kết quả áp dụng cho lớp đầu vào nào? | Một đầu vào cố định, mọi đầu vào hoặc phân phối D |
| Thực nghiệm có tái lập được không? | Lưu seed và mô tả bộ sinh |

## 17. Những lỗi thường gặp

- **Nói “đầu vào ngẫu nhiên” nhưng không nêu phân phối.** Không thể tính kỳ vọng nếu không biết xác suất của các trường hợp.
- **Nhầm ngẫu nhiên của đầu vào với ngẫu nhiên nội bộ.** Hai mô hình có thể cho cùng công thức nhưng phạm vi bảo đảm khác nhau.
- **Gọi thời gian trung bình theo đầu vào là thời gian kỳ vọng trường hợp xấu nhất.** Một phân phối thuận lợi không đại diện cho mọi đầu vào.
- **Không chỉ rõ biến nào được giữ cố định.** Người đọc không biết kỳ vọng đang lấy trên đối tượng nào.
- **Giả định các lần rút độc lập mà không chứng minh.** Phụ thuộc có thể làm sai cận xác suất.
- **Dùng tính độc lập khi chỉ cần tuyến tính kỳ vọng.** Điều này thêm giả định không cần thiết.
- **Quên phân phối của trường hợp không tìm thấy.** Kỳ vọng tìm kiếm thay đổi nếu khóa có thể vắng mặt.
- **Dùng kết quả quicksort ngẫu nhiên cho mọi biến thể pivot.** Chứng minh phụ thuộc quy tắc chọn pivot.
- **Áp dụng tính phổ dụng cho đối thủ thích nghi.** Cần kiểm tra thời điểm đối thủ chọn khóa so với hàm băm.
- **Coi seed cố định là nhiều lần thử độc lập.** Cùng seed thường tạo cùng chuỗi giả ngẫu nhiên.
- **Coi kỳ vọng nhỏ là bảo đảm deadline.** Cần thêm cận đuôi hoặc phân tích phân vị.
- **Đưa nhiễu hệ thống vào chứng minh thuật toán mà không mô hình hóa.** Biến động môi trường không tự động là nguồn ngẫu nhiên của thuật toán.
- **Báo cáo kết quả mà không ghi giả định.** Kết quả có thể bị áp dụng sai phạm vi.

## 18. Bài tập tự kiểm tra

### Bài 1: Xác định nguồn ngẫu nhiên

Một thuật toán tìm kiếm tuyến tính xác định chạy trên mảng mà vị trí khóa được chọn đều. Nguồn ngẫu nhiên nằm ở đâu?

**Lời giải.** Nguồn ngẫu nhiên nằm trong dữ liệu đầu vào, cụ thể là vị trí của khóa. Thuật toán không có lựa chọn ngẫu nhiên nội bộ.

### Bài 2: Tính kỳ vọng tìm kiếm

Mảng có 20 phần tử, khóa chắc chắn có mặt và vị trí phân bố đều. Số phép so sánh kỳ vọng là bao nhiêu?

**Lời giải.**

\[
\mathbb{E}[C]=\frac{20+1}{2}=10.5.
\]

### Bài 3: Khóa có thể vắng mặt

Khóa có xác suất 0,8 xuất hiện ở vị trí đều trong mảng 10 phần tử; xác suất 0,2 không xuất hiện. Kỳ vọng số phép so sánh là bao nhiêu?

**Lời giải.**

\[
\mathbb{E}[C]
=
0.8\frac{11}{2}+0.2(10)
=4.4+2
=6.4.
\]

### Bài 4: Quicksort

Trong quicksort ngẫu nhiên, đầu vào được giữ cố định và pivot được chọn ngẫu nhiên. Kỳ vọng lấy theo biến nào?

**Lời giải.** Kỳ vọng lấy theo các lựa chọn pivot R, với đầu vào x cố định: \(\mathbb{E}_R[C(x,R)]\).

### Bài 5: Xác suất so sánh một cặp

Trong quicksort ngẫu nhiên, xét hai khóa có hạng i và j, i nhỏ hơn j. Xác suất chúng được so sánh là bao nhiêu?

**Lời giải.** Chúng được so sánh khi pivot đầu tiên trong đoạn hạng từ i đến j là một trong hai đầu mút. Xác suất bằng \(2/(j-i+1)\).

### Bài 6: Tuyến tính kỳ vọng

Có ba biến chỉ thị phụ thuộc nhau. Có được cộng kỳ vọng của chúng để tính kỳ vọng tổng không?

**Lời giải.** Có. Tính tuyến tính của kỳ vọng không yêu cầu độc lập.

### Bài 7: Băm phổ dụng

Một họ hàm băm thỏa xác suất va chạm của mỗi cặp khóa không vượt \(1/m\). Với n khóa cố định, cận kỳ vọng số cặp va chạm là gì?

**Lời giải.**

\[
\mathbb{E}[M]\le\frac{\binom{n}{2}}{m}.
\]

### Bài 8: Đối thủ thích nghi

Nếu người dùng biết hàm băm h trước khi gửi khóa, bảo đảm cho mỗi cặp khóa cố định có tự động chống được người dùng chọn khóa gây va chạm không?

**Lời giải.** Không. Bảo đảm cho cặp khóa cố định không tự động áp dụng khi khóa được chọn sau khi biết h. Cần mô hình đối thủ thích nghi và giả định bảo mật hoặc cơ chế làm mới phù hợp.

### Bài 9: Las Vegas

Một thuật toán luôn trả kết quả đúng nhưng số bước phụ thuộc vào các lần chọn ngẫu nhiên. Thuật toán thuộc loại nào?

**Lời giải.** Đây là thuật toán Las Vegas. Ta thường phân tích kỳ vọng thời gian theo lựa chọn ngẫu nhiên nội bộ.

### Bài 10: Monte Carlo

Một thuật toán chạy tối đa 1.000 bước nhưng có xác suất sai không quá 0,001 trên mỗi đầu vào cố định. Đại lượng xác suất cần báo cáo là gì?

**Lời giải.** Xác suất lỗi theo các lựa chọn ngẫu nhiên nội bộ, chẳng hạn \(\Pr_R[\text{trả lời sai trên }x]\le0.001\).

### Bài 11: Seed

Một chương trình chạy 100 lần với cùng seed và cùng đầu vào. Có thể xem 100 lần chạy là 100 mẫu độc lập để ước lượng kỳ vọng không?

**Lời giải.** Không. Nếu bộ sinh xác định theo seed và trạng thái khởi tạo giống nhau, các lần chạy tái tạo cùng chuỗi lựa chọn. Cần seed độc lập hoặc quy trình lấy mẫu độc lập phù hợp.

## 19. Kết luận

Một phân tích kỳ vọng phải chỉ rõ nguồn ngẫu nhiên, phân phối và biến được giữ cố định. Ngẫu nhiên có thể nằm trong đầu vào, trong các lựa chọn nội bộ của thuật toán hoặc trong môi trường thực thi. Kỳ vọng theo đầu vào không đồng nghĩa với kỳ vọng theo thuật toán, và cả hai không tự động tạo thành bảo đảm cho từng đầu vào.

Với tìm kiếm tuyến tính, vị trí khóa ngẫu nhiên tạo ra kỳ vọng \((n+1)/2\). Với quicksort ngẫu nhiên, đầu vào có thể cố định còn pivot là nguồn ngẫu nhiên; biến chỉ thị cho từng cặp khóa cho phép suy ra kỳ vọng số phép so sánh \(2(n+1)H_n-4n=O(n\log n)\). Với băm phổ dụng, hàm băm được chọn ngẫu nhiên và tập khóa cố định, từ đó kỳ vọng số cặp va chạm không vượt \(\binom{n}{2}/m\).

Trước khi áp dụng một kết quả, hãy kiểm tra phân phối, tính độc lập, mô hình đối thủ và cách sinh ngẫu nhiên. Khi trình bày kỳ vọng, ghi rõ chỉ số của biến được lấy trung bình. Một mô hình xác suất được khai báo đầy đủ giúp người đọc biết chính xác kết quả áp dụng cho trường hợp nào và có thể tự kiểm tra từng giả định của chứng minh.
