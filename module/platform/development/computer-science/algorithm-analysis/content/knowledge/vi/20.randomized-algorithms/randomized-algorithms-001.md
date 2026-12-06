# Phân biệt thuật toán ngẫu nhiên với phân tích đầu vào ngẫu nhiên

Khi phân tích một thuật toán, từ “ngẫu nhiên” có thể nói đến hai đối tượng hoàn toàn khác nhau:

1. **Thuật toán ngẫu nhiên (*randomized algorithm*)** sử dụng các lựa chọn ngẫu nhiên bên trong quá trình chạy, chẳng hạn chọn pivot ngẫu nhiên, lấy mẫu hoặc chọn nhánh theo một bit ngẫu nhiên.
2. **Phân tích đầu vào ngẫu nhiên (*random input analysis*)** giả định dữ liệu đầu vào được lấy theo một phân phối xác suất đã nêu, rồi tính chi phí trung bình của thuật toán trên phân phối đó. Bản thân thuật toán có thể hoàn toàn xác định.

Hai khái niệm này độc lập. Một thuật toán xác định vẫn có thể được phân tích trên đầu vào ngẫu nhiên. Một thuật toán ngẫu nhiên vẫn có thể được phân tích trên từng đầu vào cố định, kể cả đầu vào do đối thủ chọn. Cũng có thể đồng thời có cả đầu vào ngẫu nhiên và các lựa chọn ngẫu nhiên bên trong thuật toán.

Để không nhầm lẫn, ta phải xác định rõ **nguồn ngẫu nhiên nằm ở đâu**: trong dữ liệu đầu vào, trong quyết định của thuật toán, hay ở cả hai. Sau đó mới chọn đại lượng cần phân tích: thời gian xấu nhất, thời gian kỳ vọng trên một đầu vào cố định, thời gian trung bình theo phân phối đầu vào, xác suất trả lời sai hay một bảo đảm với xác suất cao.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phạm vi học tập là: “Analyze algorithm correctness, time and space using asymptotic notation, loops, recurrences, amortized and probabilistic analysis, lower bounds, complexity, parallel algorithms, I/O costs and empirical measurement.” Nội dung này kết hợp phân tích tính đúng đắn, thời gian, bộ nhớ, ký pháp tiệm cận, hệ thức truy hồi, phân tích khấu hao và xác suất, cận dưới, độ phức tạp, thuật toán song song, I/O và đo thực nghiệm. Bài học thuộc chương **Thuật toán ngẫu nhiên** và tập trung phân biệt lựa chọn ngẫu nhiên của thuật toán với giả định xác suất về đầu vào.

Sau bài học, bạn có thể:

- Xác định nguồn ngẫu nhiên đến từ dữ liệu hay từ thuật toán.
- Viết đúng kỳ vọng chi phí cho thuật toán xác định trên đầu vào ngẫu nhiên.
- Viết đúng kỳ vọng chi phí của thuật toán ngẫu nhiên trên một đầu vào cố định.
- Phân biệt thời gian xấu nhất, thời gian kỳ vọng và thời gian trung bình theo phân phối đầu vào.
- Giải thích vì sao một thuật toán xác định có thể có thời gian trung bình tốt nhưng thời gian xấu nhất kém.
- Giải thích vì sao thuật toán ngẫu nhiên có thể đạt thời gian kỳ vọng tốt trên mọi đầu vào cố định.
- Phân biệt thuật toán Las Vegas và Monte Carlo.
- Phân tích ví dụ QuickSort với pivot xác định và pivot ngẫu nhiên.
- Nêu rõ giả định về phân phối đầu vào, tính độc lập và mô hình đối thủ.
- Trình bày kết quả phân tích xác suất mà không nhập nhằng giữa kỳ vọng và bảo đảm xác suất cao.

## 1. Hai nguồn ngẫu nhiên khác nhau

Hãy bắt đầu bằng cách xem đầu vào và thuật toán là hai thành phần riêng.

Gọi x là một đầu vào cụ thể. Với thuật toán xác định A, cùng một x luôn dẫn đến cùng chuỗi thao tác và cùng chi phí theo mô hình đã chọn. Ta ký hiệu:

\[
T_A(x)
\]

là thời gian chạy của A trên x.

Với thuật toán ngẫu nhiên, kết quả chạy còn phụ thuộc vào các bit ngẫu nhiên R được sử dụng trong quá trình thực thi. Ta ký hiệu:

\[
T_A(x,R)
\]

là thời gian chạy khi đầu vào là x và các lựa chọn ngẫu nhiên là R.

Phân phối của R thường được mô hình hóa bằng các bit độc lập, công bằng hoặc bằng một phép chọn đều trên một tập hữu hạn. Giả định này phải được nêu rõ trong chứng minh.

### 1.1. Đầu vào ngẫu nhiên

Nếu thuật toán xác định A nhận đầu vào X được lấy từ phân phối D, thời gian chạy trở thành biến ngẫu nhiên vì X là biến ngẫu nhiên:

\[
T_A(X)
\]

Chi phí trung bình theo phân phối D là:

\[
\boxed{\mathbb{E}_{X\sim D}[T_A(X)]}
\]

Thuật toán không cần sinh số ngẫu nhiên. Sự ngẫu nhiên chỉ nằm trong cách dữ liệu được chọn.

Ví dụ: QuickSort luôn chọn phần tử đầu tiên làm pivot. Nếu đầu vào là một hoán vị đều ngẫu nhiên của n khóa phân biệt, vị trí tương đối của pivot đầu tiên là ngẫu nhiên. Ta có thể tính số phép so sánh kỳ vọng theo phân phối hoán vị này.

### 1.2. Thuật toán ngẫu nhiên trên đầu vào cố định

Nếu đầu vào x được giữ cố định nhưng thuật toán dùng các bit ngẫu nhiên R, thời gian chạy là biến ngẫu nhiên theo R:

\[
T_A(x,R)
\]

Thời gian kỳ vọng trên chính đầu vào x là:

\[
\boxed{\mathbb{E}_{R}[T_A(x,R)]}
\]

Không cần giả định đầu vào x được chọn ngẫu nhiên. Ta có thể phân tích một đầu vào bất kỳ đã được cố định trước khi thuật toán rút thăm.

Ví dụ: QuickSort chọn pivot đều ngẫu nhiên trong đoạn hiện tại. Với mọi thứ tự đầu vào cố định gồm các khóa phân biệt, số phép so sánh kỳ vọng là O(n log n).

### 1.3. Cả đầu vào và thuật toán đều ngẫu nhiên

Nếu X được lấy từ phân phối D và thuật toán cũng sử dụng R, chi phí phụ thuộc cả hai:

\[
T_A(X,R)
\]

Nếu X và R độc lập, kỳ vọng tổng thể có thể viết:

\[
\mathbb{E}_{X\sim D}\left[
  \mathbb{E}_{R}[T_A(X,R)\mid X]
\right]
\]

Đây là phân tích kết hợp. Kết quả phụ thuộc cả phân phối đầu vào D lẫn quy tắc tạo số ngẫu nhiên của thuật toán.

Nếu X và R không độc lập, phải xác định phân phối chung của chúng. Không được tự ý tách kỳ vọng thành hai phần độc lập khi giả định độc lập không đúng.

## 2. Bảng phân biệt các mô hình

Có thể phân loại bài toán bằng hai câu hỏi độc lập:

- Thuật toán có sử dụng lựa chọn ngẫu nhiên bên trong hay không?
- Đầu vào được xem là cố định hay được lấy theo một phân phối xác suất?

| Loại thuật toán | Mô hình đầu vào | Đại lượng thường phân tích |
|---|---|---|
| Xác định | Đầu vào cố định, xét trường hợp xấu nhất | \(\max_x T_A(x)\) |
| Xác định | Đầu vào theo phân phối D | \(\mathbb{E}_{X\sim D}[T_A(X)]\) |
| Ngẫu nhiên | Mỗi đầu vào x được cố định trước | \(\mathbb{E}_{R}[T_A(x,R)]\), rồi có thể lấy cực đại theo x |
| Ngẫu nhiên | Đầu vào theo D và thuật toán dùng R | \(\mathbb{E}_{X,R}[T_A(X,R)]\), với phân phối chung được xác định |

Bảng này cho thấy “ngẫu nhiên” không phải một loại phân tích duy nhất. Ta phải nói rõ đang ngẫu nhiên hóa thuật toán, ngẫu nhiên hóa đầu vào hay cả hai.

### 2.1. Ví dụ ngắn để phân biệt

Giả sử có một dãy n số nguyên.

- Nếu chương trình luôn chọn phần tử đầu làm pivot, chương trình là xác định. Nếu ta giả định dãy là một hoán vị ngẫu nhiên, đó là phân tích đầu vào ngẫu nhiên.
- Nếu chương trình chọn pivot bằng cách rút một chỉ số đều ngẫu nhiên, chương trình là ngẫu nhiên. Ta có thể giữ nguyên dãy đầu vào và lấy kỳ vọng theo các lần rút pivot.
- Nếu dữ liệu được tạo ngẫu nhiên và chương trình cũng rút pivot ngẫu nhiên, cả hai nguồn ngẫu nhiên đều xuất hiện.

Không nên gọi cả ba trường hợp đơn giản là “thuật toán chạy ngẫu nhiên”, vì điều đó che khuất giả định cần thiết cho chứng minh.

## 3. Phân tích trung bình theo đầu vào của thuật toán xác định

Với một thuật toán xác định A, chi phí trên đầu vào x là một hàm cố định \(T_A(x)\). Phân tích trường hợp xấu nhất xét đầu vào làm chi phí lớn nhất:

\[
T_{\text{worst}}(n)=
\max_{x:\,|x|=n}T_A(x)
\]

Phân tích trung bình cần một phân phối D trên các đầu vào có kích thước n:

\[
T_{\text{avg},D}(n)=
\mathbb{E}_{X\sim D,\ |X|=n}[T_A(X)]
\]

Cùng một thuật toán có thể có nhiều thời gian trung bình khác nhau nếu chọn các phân phối đầu vào khác nhau.

### 3.1. Phải nêu phân phối

Câu “thuật toán có thời gian trung bình O(n log n)” chưa đầy đủ nếu không nói đầu vào được lấy theo phân phối nào.

Một số giả định có thể gặp:

- Mọi hoán vị của n phần tử phân biệt có xác suất bằng nhau.
- Mỗi phần tử được sinh độc lập theo cùng một phân phối.
- Các khóa được chọn đều trong một miền hữu hạn.
- Đồ thị được lấy từ một mô hình sinh đồ thị cụ thể.
- Dữ liệu thực tế tuân theo một phân phối được ước lượng từ quan sát.

Các giả định này không tương đương. Ví dụ, “hoán vị đều” nói về thứ tự của một tập khóa đã cố định; “các khóa độc lập, phân phối đều” nói về giá trị của từng phần tử. Hai mô hình có thể dẫn đến các xác suất khác nhau.

### 3.2. Trung bình tốt không loại bỏ trường hợp xấu

Giả sử một thuật toán có thời gian O(n log n) trung bình theo phân phối D, nhưng có một số đầu vào đặc biệt khiến nó chạy \(\Theta(n^2)\).

Kết luận trung bình chỉ nói rằng các đầu vào theo D có tổng trọng số xác suất tạo ra chi phí kỳ vọng ở mức đã chứng minh. Nó không nói rằng mọi đầu vào đều chạy nhanh.

Nếu ứng dụng có thể nhận dữ liệu do người dùng tùy ý gửi, phân phối D có thể không phản ánh dữ liệu thực tế. Khi đó cần báo cáo cả cận xấu nhất hoặc chọn một thuật toán có bảo đảm phù hợp hơn.

### 3.3. Ví dụ: chèn trực tiếp vào mảng đã sắp xếp

Thuật toán insertion sort có thể phải dịch chuyển nhiều phần tử khi chèn một khóa vào vị trí đầu.

- Với dãy đã tăng dần, số phép dịch chuyển gần bằng 0 và thời gian là \(\Theta(n)\).
- Với dãy giảm dần, mỗi phần tử mới có thể phải đi qua gần như toàn bộ phần tử trước đó; tổng số dịch chuyển là \(\Theta(n^2)\).
- Với hoán vị đều ngẫu nhiên của các khóa phân biệt, số nghịch thế kỳ vọng là \(n(n-1)/4\), nên số dịch chuyển kỳ vọng có bậc \(\Theta(n^2)\).

Ví dụ này cho thấy thời gian trung bình phụ thuộc vào phân phối. “Dữ liệu thường có vẻ lộn xộn” không phải là một mô hình xác suất đủ chính xác để chứng minh cận.

## 4. Phân tích thuật toán ngẫu nhiên trên đầu vào cố định

Với thuật toán ngẫu nhiên A, cố định x trước khi rút các bit ngẫu nhiên. Ta xét:

\[
\mathbb{E}_{R}[T_A(x,R)]
\]

Đây là thời gian kỳ vọng của thuật toán trên x. Để có một bảo đảm cho mọi đầu vào kích thước n, ta xét:

\[
\boxed{
T_{\text{expected-worst}}(n)=
\max_{|x|=n}\mathbb{E}_{R}[T_A(x,R)]
}
\]

Cách viết này có ý nghĩa: với mỗi đầu vào cố định, lấy kỳ vọng theo lựa chọn ngẫu nhiên; sau đó chọn đầu vào có kỳ vọng lớn nhất.

Nếu đại lượng trên là O(f(n)), ta có bảo đảm thời gian kỳ vọng O(f(n)) cho mọi đầu vào có kích thước n, trong mô hình ngẫu nhiên đã nêu.

### 4.1. Không cần đầu vào ngẫu nhiên

Đầu vào có thể là:

- Dãy đã sắp xếp.
- Dãy đảo ngược.
- Dữ liệu do đối thủ tạo.
- Một đồ thị có cấu trúc đặc biệt.
- Một trường hợp đã được chọn có chủ đích.

Miễn là đầu vào được cố định trước các lựa chọn ngẫu nhiên và chứng minh lấy kỳ vọng trên đúng nguồn R, ta vẫn có thể phân tích kỳ vọng.

### 4.2. Một lần chạy có thể chậm

Kỳ vọng tốt không đồng nghĩa mọi lần chạy đều nhanh. Một số chuỗi lựa chọn ngẫu nhiên có thể tạo ra đường chạy tốn nhiều thời gian.

Ví dụ, QuickSort chọn pivot ngẫu nhiên có thời gian kỳ vọng O(n log n) trên một đầu vào cố định, nhưng nếu mọi pivot tình cờ luôn là phần tử nhỏ nhất hoặc lớn nhất trong đoạn hiện tại, độ sâu đệ quy và số phép so sánh có thể đạt \(\Theta(n^2)\).

Vì vậy, cần phân biệt:

- **Kỳ vọng:** trung bình theo các kết quả ngẫu nhiên của thuật toán.
- **Xác suất cao:** xác suất thuật toán vượt một ngưỡng chi phí là rất nhỏ.
- **Cận cho mọi lần chạy:** mọi chuỗi bit ngẫu nhiên đều bị giới hạn bởi một cận.

Ba loại bảo đảm này không thể thay thế cho nhau.

## 5. Ví dụ trọng tâm: QuickSort xác định và QuickSort ngẫu nhiên

QuickSort là ví dụ rõ ràng để thấy cùng một họ thuật toán có thể được phân tích theo hai nguồn ngẫu nhiên khác nhau.

Giả sử có n khóa phân biệt. Mỗi lần phân hoạch, thuật toán chọn một pivot, đưa các khóa nhỏ hơn về một phía và các khóa lớn hơn về phía còn lại, rồi đệ quy trên hai đoạn.

### 5.1. QuickSort xác định chọn phần tử đầu

Phiên bản xác định luôn chọn phần tử đầu đoạn làm pivot.

Nếu đầu vào đã được sắp xếp tăng dần, pivot ở mỗi bước là phần tử nhỏ nhất của đoạn hiện tại. Hai đoạn sau phân hoạch có kích thước 0 và n-1.

Số phép so sánh thỏa mãn:

\[
C(n)=C(n-1)+(n-1),\qquad C(0)=0
\]

Khai triển:

\[
\begin{aligned}
C(n)
&=(n-1)+(n-2)+\cdots+1\\
&=\frac{n(n-1)}2
\end{aligned}
\]

Do đó:

\[
\boxed{C(n)=\Theta(n^2)}
\]

Đây là một đầu vào cố định gây trường hợp xấu cho phiên bản pivot đầu tiên.

### 5.2. QuickSort xác định trên hoán vị ngẫu nhiên

Bây giờ vẫn dùng phiên bản chọn phần tử đầu, nhưng giả định đầu vào là một hoán vị đều ngẫu nhiên của n khóa phân biệt.

Do thứ tự đầu vào là ngẫu nhiên, phần tử đầu có thứ hạng đều trong các vị trí 1 đến n. Pivot có thể là phần tử nhỏ nhất, lớn nhất hoặc nằm ở giữa với xác suất tương ứng.

Sau khi phân hoạch, thứ tự tương đối bên trong mỗi đoạn con vẫn có tính đối xứng cần thiết để áp dụng lập luận đệ quy. Vì vậy, kích thước hai đoạn con có cùng phân phối như khi pivot được chọn đều ngẫu nhiên theo thứ hạng.

Ta có thể phân tích kỳ vọng bằng truy hồi:

\[
E[C_n]
=
n-1+\frac1n\sum_{k=0}^{n-1}
\left(E[C_k]+E[C_{n-1-k}]\right)
\]

Vì hai tổng đối xứng:

\[
E[C_n]
=
n-1+\frac2n\sum_{k=0}^{n-1}E[C_k]
\]

Nghiệm có bậc:

\[
\boxed{E[C_n]=\Theta(n\log n)}
\]

Đây là **phân tích đầu vào ngẫu nhiên của một thuật toán xác định**. Thuật toán không rút số ngẫu nhiên; giả định ngẫu nhiên nằm trong thứ tự dữ liệu.

### 5.3. QuickSort ngẫu nhiên trên đầu vào cố định

Một phiên bản khác chọn pivot bằng cách rút một chỉ số đều ngẫu nhiên trong đoạn hiện tại.

Với bất kỳ đầu vào cố định gồm các khóa phân biệt, mỗi thứ hạng pivot từ nhỏ nhất đến lớn nhất đều có xác suất như nhau. Vì vậy, truy hồi kỳ vọng có dạng:

\[
E[C_n]
=
n-1+\frac1n\sum_{k=0}^{n-1}
\left(E[C_k]+E[C_{n-1-k}]\right)
\]

Nghiệm vẫn là:

\[
\boxed{E[C_n]=\Theta(n\log n)}
\]

Lần này, đầu vào không cần ngẫu nhiên. Nguồn ngẫu nhiên nằm trong quyết định chọn pivot của thuật toán.

### 5.4. Công thức chính xác bằng biến chỉ báo

Có thể tính số phép so sánh kỳ vọng của QuickSort ngẫu nhiên bằng biến chỉ báo.

Sắp các khóa theo thứ hạng tăng dần:

\[
z_1<z_2<\cdots<z_n
\]

Với mỗi cặp \(i<j\), đặt:

\[
I_{ij}=
\begin{cases}
1,&\text{nếu }z_i\text{ và }z_j\text{ được so sánh}\\
0,&\text{nếu không}
\end{cases}
\]

Tổng số phép so sánh là:

\[
C_n=\sum_{1\leq i<j\leq n}I_{ij}
\]

Hai khóa \(z_i,z_j\) được so sánh khi một trong hai là pivot đầu tiên được chọn trong nhóm khóa có thứ hạng từ i đến j. Nếu một khóa nằm giữa chúng được chọn trước, hai khóa sẽ đi vào hai nhánh khác nhau và không được so sánh trực tiếp với nhau.

Trong nhóm có \(j-i+1\) khóa, mỗi khóa có cơ hội như nhau được chọn đầu tiên. Chỉ hai đầu mút làm cặp i,j được so sánh, nên:

\[
\Pr(I_{ij}=1)=\frac{2}{j-i+1}
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
E[C_n]
&=\sum_{1\leq i<j\leq n}E[I_{ij}]\\
&=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n
\end{aligned}
\]

Trong đó:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
\]

là số điều hòa và \(H_n=\Theta(\log n)\). Vì thế:

\[
E[C_n]=\Theta(n\log n)
\]

Công thức này đúng cho QuickSort chọn pivot đều ngẫu nhiên trên đầu vào cố định có khóa phân biệt. Nó cũng mô tả kỳ vọng của phiên bản pivot đầu tiên khi đầu vào là hoán vị đều ngẫu nhiên.

### 5.5. So sánh hai kết luận

| Phiên bản | Giả định | Kết luận |
|---|---|---|
| Pivot đầu tiên, xác định | Đầu vào đã sắp xếp | \(\Theta(n^2)\) |
| Pivot đầu tiên, xác định | Hoán vị đều ngẫu nhiên | Kỳ vọng \(\Theta(n\log n)\) |
| Pivot đều ngẫu nhiên | Mỗi đầu vào cố định có khóa phân biệt | Kỳ vọng \(\Theta(n\log n)\) |
| Pivot đều ngẫu nhiên | Chuỗi lựa chọn ngẫu nhiên luôn chọn cực trị | Có thể chạy \(\Theta(n^2)\) |

Hai dòng giữa có cùng bậc kỳ vọng nhưng dựa trên hai giả định xác suất khác nhau. Đây chính là điểm cần ghi rõ khi trình bày kết quả.

## 6. Thời gian kỳ vọng và thời gian với xác suất cao

Một cận kỳ vọng là phát biểu về trung bình của biến ngẫu nhiên. Nó không tự động cho biết xác suất một lần chạy vượt một ngưỡng cụ thể.

Giả sử chi phí ngẫu nhiên T không âm và:

\[
\mathbb{E}[T]\leq \mu
\]

Bất đẳng thức Markov cho biết với mọi a > 0:

\[
\Pr(T\geq a\mu)\leq\frac1a
\]

Đây là một cách chuyển cận kỳ vọng thành cận xác suất, nhưng thường khá lỏng.

Một chứng minh xác suất cao mạnh hơn có thể cho biết:

\[
\Pr(T>c f(n))\leq n^{-k}
\]

với các hằng số c,k dương. Khi đó, xác suất thời gian vượt c f(n) giảm đa thức theo n.

### 6.1. Không suy ra bảo đảm xác suất cao chỉ từ O kỳ vọng

Từ \(\mathbb{E}[T]=O(n\log n)\), ta không thể tự kết luận rằng mọi lần chạy đều có thời gian O(n log n), hoặc rằng xác suất chạy chậm là cực nhỏ.

Muốn có bảo đảm xác suất cao, phải chứng minh thêm một cận đuôi xác suất (*tail bound*) bằng các công cụ thích hợp, chẳng hạn bất đẳng thức Chernoff, Hoeffding hoặc phân tích martingale khi điều kiện áp dụng được thỏa mãn.

### 6.2. Lặp lại thuật toán để giảm xác suất lỗi

Với thuật toán Monte Carlo, có thể chạy độc lập nhiều lần để giảm xác suất trả lời sai, nếu cấu trúc bài toán cho phép kết hợp kết quả đúng cách.

Ví dụ, nếu mỗi lần chạy có xác suất sai không quá 1/3 và các lần chạy độc lập, lấy đa số trong số lẻ lần chạy có thể làm xác suất sai giảm theo hàm mũ của số lần lặp, theo bất đẳng thức Chernoff.

Cần xác định rõ:
- Các lần chạy có thực sự độc lập không.
- Kết quả được kết hợp bằng đa số, OR, AND hay một phép kiểm tra khác.
- Cách kết hợp có bảo toàn tính đúng đắn không.
- Chi phí tăng thêm do lặp lại.

Không phải mọi thuật toán ngẫu nhiên đều có thể giảm lỗi bằng cách lấy đa số đơn giản.

## 7. Thuật toán Las Vegas và Monte Carlo

Thuật toán ngẫu nhiên thường được chia thành hai nhóm theo cách xử lý tính đúng đắn.

### 7.1. Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng, nhưng thời gian chạy phụ thuộc vào các lựa chọn ngẫu nhiên.

Các đặc điểm:

- Với mọi đầu vào hợp lệ, kết quả trả về luôn đúng.
- Số bước hoặc thời gian chạy là biến ngẫu nhiên.
- Ta thường phân tích thời gian kỳ vọng hoặc xác suất vượt ngưỡng.
- Có thể có một lần chạy dài bất thường, tùy thuật toán.

Một thuật toán tìm kiếm ngẫu nhiên có bước kiểm tra kết quả trước khi chấp nhận có thể là Las Vegas: nó có thể thử nhiều lần, nhưng chỉ trả về khi đã xác minh được đáp án.

### 7.2. Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được giới hạn theo mô hình đã nêu, nhưng có xác suất trả lời sai khác 0.

Một bảo đảm thường có dạng:

\[
\Pr_R[A(x;R)\text{ trả lời sai}]\leq\delta
\]

với mọi đầu vào cố định x, trong đó \(\delta\) là xác suất lỗi tối đa.

Có hai kiểu lỗi thường gặp:

- **Lỗi một phía:** chỉ có thể trả lời sai theo một hướng; một loại kết quả luôn được xác nhận chính xác.
- **Lỗi hai phía:** có thể trả lời sai theo cả hai hướng, nhưng xác suất sai bị chặn.

### 7.3. So sánh

| Thuộc tính | Las Vegas | Monte Carlo |
|---|---|---|
| Kết quả | Luôn đúng | Có thể sai với xác suất bị chặn |
| Thời gian | Ngẫu nhiên | Thường có cận thời gian đã định trước hoặc cận kỳ vọng được nêu rõ |
| Đại lượng phân tích | Thời gian kỳ vọng, xác suất chạy lâu | Xác suất lỗi, thời gian, đôi khi cả hai |
| Cách dùng | Chấp nhận thời gian thay đổi để giữ đúng tuyệt đối | Chấp nhận xác suất lỗi nhỏ để có thời gian hoặc tài nguyên thuận lợi |

Tên gọi này mô tả quan hệ giữa tính đúng và thời gian, không chỉ mô tả việc chương trình có dùng bộ sinh số ngẫu nhiên.

### 7.4. Tách hai bảo đảm

Một thuật toán có thể có cả bảo đảm thời gian và bảo đảm lỗi. Ví dụ, ta có thể cần chứng minh đồng thời:

\[
\Pr_R[\text{trả lời sai}]\leq\delta
\]

và:

\[
\Pr_R[T_A(x,R)>t]\leq\varepsilon
\]

Hai xác suất này trả lời hai câu hỏi khác nhau. Xác suất sai không phải xác suất chạy chậm.

## 8. Phân phối đầu vào và mô hình đối thủ

Khi phân tích thuật toán ngẫu nhiên, việc đầu vào được chọn trước hay sau khi biết các lựa chọn ngẫu nhiên có thể làm thay đổi kết luận.

### 8.1. Đối thủ cố định đầu vào trước

Trong mô hình đối thủ không thích nghi (*oblivious adversary*), đối thủ chọn x trước khi thuật toán rút các bit ngẫu nhiên. Sau đó thuật toán dùng R trên đầu vào x.

Bảo đảm thường được viết:

\[
\forall x,\quad
\mathbb{E}_{R}[T_A(x,R)]\leq f(|x|)
\]

hoặc:

\[
\forall x,\quad
\Pr_R[A(x;R)\text{ sai}]\leq\delta
\]

Đây là dạng bảo đảm mạnh theo từng đầu vào cố định.

### 8.2. Đối thủ quan sát được lựa chọn ngẫu nhiên

Trong mô hình đối thủ thích nghi (*adaptive adversary*), đối thủ có thể quan sát một phần lựa chọn ngẫu nhiên hoặc trạng thái chạy rồi chọn hành động tiếp theo.

Khi đó, đầu vào hoặc chuỗi thao tác có thể phụ thuộc vào R. Không thể tự động dùng chứng minh dành cho đầu vào cố định độc lập với R.

Một cấu trúc băm ngẫu nhiên, ví dụ, có thể có bảo đảm tốt nếu khóa được cố định trước khi hàm băm bí mật được chọn. Nếu đối thủ biết hàm băm rồi mới chọn khóa để gây va chạm, mô hình bảo đảm đã khác.

### 8.3. Kỳ vọng theo đầu vào và theo random bits

Hai biểu thức sau không giống nhau:

\[
\max_x\mathbb{E}_R[T(x,R)]
\]

và:

\[
\mathbb{E}_R\left[\max_xT(x,R)\right]
\]

Biểu thức thứ nhất cho phép chọn một đầu vào cố định rồi lấy kỳ vọng theo random bits. Biểu thức thứ hai xét cực đại theo đầu vào sau khi đã biết một kết quả R cụ thể, nên mô tả một khả năng đối thủ mạnh hơn.

Trong mọi trường hợp:

\[
\max_x\mathbb{E}_R[T(x,R)]
\leq
\mathbb{E}_R[\max_xT(x,R)]
\]

Không nên tráo đổi phép cực đại và phép kỳ vọng trong chứng minh.

## 9. Ví dụ khác: băm ngẫu nhiên và dữ liệu ngẫu nhiên

Bảng băm thường dùng hàm băm để ánh xạ khóa vào các ô. Va chạm xảy ra khi hai khóa được ánh xạ vào cùng một vị trí.

Có hai mô hình phân tích khác nhau.

### 9.1. Hàm băm ngẫu nhiên, tập khóa cố định

Ta cố định tập khóa S trước. Thuật toán chọn một hàm băm h từ một họ hàm băm theo một phân phối đã xác định.

Chi phí tra cứu hoặc số va chạm trở thành biến ngẫu nhiên theo h:

\[
\mathbb{E}_{h}[T(S,h)]
\]

Nếu họ hàm băm thỏa tính chất phổ quát phù hợp, ta có thể chứng minh cận kỳ vọng cho số va chạm hoặc độ dài chuỗi trong mô hình tải được xác định.

Ở đây, nguồn ngẫu nhiên là việc chọn hàm băm. Tập khóa không cần ngẫu nhiên.

### 9.2. Hàm băm cố định, khóa ngẫu nhiên

Ta chọn một hàm băm cố định h, rồi giả định các khóa đầu vào được sinh theo phân phối D.

Chi phí trung bình là:

\[
\mathbb{E}_{X\sim D}[T(X,h)]
\]

Đây là phân tích đầu vào ngẫu nhiên. Một hàm băm cụ thể có thể hoạt động tốt trên phân phối D nhưng rất kém trên một tập khóa được tạo có chủ đích.

### 9.3. Điều cần báo cáo

Khi phân tích bảng băm, hãy nói rõ:

- Họ hàm băm nào được chọn.
- Phân phối chọn hàm h.
- Tập khóa được cố định hay ngẫu nhiên.
- Hệ số tải của bảng.
- Mô hình xử lý va chạm.
- Đối thủ có biết hàm băm trước khi chọn khóa không.

Nếu thiếu các giả định này, câu “tra cứu kỳ vọng O(1)” có thể bị hiểu rộng hơn điều chứng minh thực sự bảo đảm.

## 10. Phân tích kỳ vọng bằng biến chỉ báo

Một công cụ hữu ích khi tính số thao tác ngẫu nhiên là biến chỉ báo (*indicator variable*).

Với một sự kiện E, định nghĩa:

\[
I_E=
\begin{cases}
1,&\text{nếu E xảy ra}\\
0,&\text{nếu E không xảy ra}
\end{cases}
\]

Khi đó:

\[
\mathbb{E}[I_E]=\Pr(E)
\]

Nếu tổng chi phí là số lần các sự kiện xảy ra:

\[
X=\sum_{i=1}^{m}I_i
\]

thì tính tuyến tính của kỳ vọng cho:

\[
\boxed{\mathbb{E}[X]=\sum_{i=1}^{m}\mathbb{E}[I_i]}
\]

Tính chất quan trọng là không cần các biến chỉ báo độc lập để dùng tính tuyến tính của kỳ vọng.

### 10.1. Ví dụ đếm va chạm

Giả sử có m khóa được ánh xạ độc lập đều vào một bảng có M ô. Với mỗi cặp khóa i,j, đặt \(I_{ij}=1\) nếu hai khóa va chạm.

Nếu các vị trí băm độc lập và đều, xác suất một cặp va chạm là:

\[
\Pr(I_{ij}=1)=\frac1M
\]

Tổng số cặp va chạm là:

\[
X=\sum_{i<j}I_{ij}
\]

Do đó:

\[
\mathbb{E}[X]
=
\binom m2\frac1M
=
\frac{m(m-1)}{2M}
\]

Đây là một kỳ vọng theo lựa chọn vị trí băm ngẫu nhiên khi tập khóa đã được cố định và mô hình băm đáp ứng giả định đã nêu.

### 10.2. Không cần giả định độc lập giữa mọi biến chỉ báo

Các sự kiện va chạm của các cặp có thể phụ thuộc lẫn nhau. Ví dụ, nếu khóa A va chạm với B và B va chạm với C trong một bảng chỉ có một số ô, xác suất A va chạm với C cũng bị ảnh hưởng.

Tuy nhiên, để tính kỳ vọng tổng X, tính tuyến tính vẫn áp dụng. Độc lập thường cần cho các bất đẳng thức xác suất mạnh hơn, chứ không phải cho bước cộng kỳ vọng này.

## 11. Kỳ vọng của tổng chi phí và các bước có điều kiện

Một thuật toán ngẫu nhiên có thể thực hiện nhiều bước, mỗi bước phụ thuộc vào trạng thái trước đó. Khi đó, có thể dùng kỳ vọng có điều kiện và quy tắc kỳ vọng lặp.

Nếu X là một biến ngẫu nhiên và Y là thông tin về trạng thái, ta có:

\[
\mathbb{E}[X]
=
\mathbb{E}[\mathbb{E}[X\mid Y]]
\]

Điều này cho phép phân tích thuật toán theo lựa chọn ngẫu nhiên đầu tiên, sau đó tính chi phí kỳ vọng của các nhánh còn lại.

### 11.1. Dạng truy hồi kỳ vọng

Với QuickSort, pivot ngẫu nhiên xác định kích thước hai bài toán con. Nếu pivot có thứ hạng k, chi phí gồm n-1 phép so sánh phân hoạch và chi phí hai bài toán con.

Lấy kỳ vọng theo k cho truy hồi:

\[
E[C_n]=n-1+\frac1n\sum_{k=0}^{n-1}
(E[C_k]+E[C_{n-1-k}])
\]

Đây là truy hồi kỳ vọng: trạng thái con được quyết định bởi biến ngẫu nhiên k.

### 11.2. Không thay kỳ vọng bằng cách chọn kích thước trung bình

Một lỗi thường gặp là lấy kích thước bài toán con kỳ vọng rồi thay vào một hàm chi phí phi tuyến như thể:

\[
\mathbb{E}[f(X)]=f(\mathbb{E}[X])
\]

Điều này nói chung không đúng.

Ví dụ, chi phí của một cây đệ quy phụ thuộc tổng chi phí hai nhánh. Cần lấy kỳ vọng của toàn biểu thức theo mọi giá trị k, hoặc dùng một định lý phù hợp, thay vì chỉ thế kích thước nhánh trung bình vào công thức.

## 12. Giả định về bộ sinh số ngẫu nhiên

Trong chứng minh lý thuyết, R thường được xem là nguồn ngẫu nhiên lý tưởng có phân phối đã nêu. Trong chương trình thực tế, ta thường dùng bộ sinh số giả ngẫu nhiên (*pseudorandom number generator*).

Một bộ sinh giả ngẫu nhiên tạo ra chuỗi số từ một trạng thái khởi tạo hoặc seed. Với cùng seed và cùng thuật toán, chuỗi thường có thể tái tạo để gỡ lỗi và tái lập thí nghiệm.

### 12.1. Mô hình lý thuyết và cài đặt

Khi chứng minh pivot được chọn đều, cần bảo đảm phép chọn chỉ số không gây thiên lệch modulo. Ví dụ, lấy một số nguyên ngẫu nhiên rồi dùng phần dư cho kích thước mảng có thể làm xác suất các chỉ số không hoàn toàn bằng nhau nếu miền số nguồn không chia hết cho kích thước.

Có thể dùng phép lấy mẫu đều có điều chỉnh hoặc hàm thư viện bảo đảm phân phối phù hợp.

### 12.2. Seed và khả năng tái lập

Ghi lại seed giúp tái tạo một lần chạy cụ thể. Điều này hữu ích khi:

- Một lần chạy tạo kết quả bất thường.
- Benchmark có biến động lớn.
- Cần so sánh hai phiên bản thuật toán trên cùng chuỗi lựa chọn.
- Cần tái hiện lỗi trong kiểm thử.

Nếu mỗi lần chạy dùng seed khác nhau mà không ghi lại, việc so sánh thực nghiệm có thể khó giải thích.

### 12.3. Ngẫu nhiên cho hiệu năng và ngẫu nhiên cho bảo mật

Một bộ sinh đủ dùng để xáo trộn pivot cho mục tiêu hiệu năng chưa chắc phù hợp cho bảo mật. Nếu đối thủ có thể dự đoán seed hoặc chuỗi số, họ có thể tìm cách dự đoán lựa chọn của thuật toán.

Phải chọn nguồn ngẫu nhiên theo mô hình đe dọa và mục tiêu. Phân tích độ phức tạp lý thuyết thường giả định các lựa chọn độc lập, đều; cài đặt cần xem liệu bộ sinh có đáp ứng đủ giả định đó hay không.

## 13. Phân biệt tính đúng đắn với xác suất của dữ liệu

Một thuật toán xác định đúng trên mọi đầu vào thì việc đầu vào ngẫu nhiên không làm thay đổi tính đúng đắn của nó. Xác suất chỉ ảnh hưởng đến chi phí nếu thời gian chạy phụ thuộc vào dữ liệu.

Ngược lại, thuật toán Monte Carlo có thể trả lời sai trên một đầu vào cố định do các lựa chọn ngẫu nhiên. Khi đó, ta phải phân tích xác suất lỗi theo R, không thể chỉ nói đầu vào là “thường gặp”.

Cần tách ít nhất ba câu hỏi:

1. **Đúng trên mọi đầu vào?** Đây là tính đúng đắn tất định.
2. **Đúng với xác suất nào trên mỗi đầu vào cố định?** Đây là bảo đảm xác suất của thuật toán ngẫu nhiên.
3. **Chi phí trung bình theo phân phối đầu vào là bao nhiêu?** Đây là phân tích đầu vào ngẫu nhiên.

Một thuật toán có thể có kết quả đúng tuyệt đối nhưng thời gian kỳ vọng; hoặc có thời gian bị chặn nhưng xác suất lỗi nhỏ. Đó là các đặc tính khác nhau.

## 14. Cách đọc và trình bày một kết quả phân tích

Khi đọc một tuyên bố như “thuật toán chạy O(n log n) trung bình”, hãy kiểm tra:

- Đầu vào có cố định hay lấy theo phân phối?
- Nếu ngẫu nhiên, phân phối nào được sử dụng?
- Thuật toán có rút các bit ngẫu nhiên hay không?
- Nếu có, các lựa chọn có độc lập và đều không?
- Kỳ vọng được lấy theo X, theo R hay cả hai?
- Cận là trên mọi đầu vào, trung bình theo D hay chỉ trên một tập dữ liệu?
- Đối thủ chọn đầu vào trước hay sau khi quan sát lựa chọn ngẫu nhiên?
- Tuyên bố nói về thời gian, bộ nhớ, số phép so sánh hay xác suất lỗi?
- Đây là cận kỳ vọng hay cận xác suất cao?

### 14.1. Mẫu trình bày cho thuật toán xác định trên đầu vào ngẫu nhiên

Một kết luận rõ ràng có thể viết:

> Thuật toán A là xác định. Giả sử đầu vào là một hoán vị được chọn đều trong tất cả n! hoán vị của n khóa phân biệt. Kỳ vọng số phép so sánh của A là O(n log n). Với một đầu vào tùy ý đã cố định, thời gian xấu nhất vẫn có thể là O(n²).

### 14.2. Mẫu trình bày cho thuật toán ngẫu nhiên trên đầu vào cố định

Một kết luận rõ ràng có thể viết:

> Thuật toán B chọn mỗi pivot đều ngẫu nhiên trong đoạn hiện tại. Với mọi đầu vào cố định gồm n khóa phân biệt, kỳ vọng số phép so sánh theo các lựa chọn pivot là O(n log n). Một chuỗi lựa chọn không thuận lợi vẫn có thể dẫn đến O(n²) phép so sánh.

Hai mẫu này đều có thể cho cùng bậc kỳ vọng nhưng khác nguồn xác suất và khác phạm vi bảo đảm.

## 15. Những lỗi lập luận thường gặp

### 15.1. Gọi dữ liệu ngẫu nhiên là thuật toán ngẫu nhiên

Một chương trình không dùng random vẫn là thuật toán xác định, dù dữ liệu đầu vào được sinh bằng bộ sinh số ngẫu nhiên.

### 15.2. Gọi thời gian kỳ vọng là thời gian xấu nhất

Cận kỳ vọng không giới hạn mọi lần chạy. Cần nêu rõ có thể tồn tại chuỗi random bits khiến thuật toán chạy lâu hơn.

### 15.3. Không nêu phân phối đầu vào

Trung bình theo hoán vị đều khác trung bình theo dữ liệu có thứ tự, dữ liệu có nhiều khóa trùng hoặc dữ liệu lấy từ một hệ thống thực tế.

### 15.4. Tự ý giả định các lựa chọn độc lập

Một chứng minh dùng xác suất độc lập phải kiểm tra bộ sinh hoặc cơ chế lấy mẫu thực sự đáp ứng giả định đó. Không thể suy ra độc lập chỉ vì mỗi lựa chọn được gọi là “ngẫu nhiên”.

### 15.5. Đổi thứ tự cực đại và kỳ vọng

\[
\max_x\mathbb{E}_R[T(x,R)]
\]

không đồng nghĩa với:

\[
\mathbb{E}_R[\max_xT(x,R)]
\]

Hai biểu thức mô tả các mô hình đối thủ khác nhau.

### 15.6. Dùng một lần chạy để kết luận về kỳ vọng

Một lần chạy nhanh hoặc chậm không đủ để xác định kỳ vọng. Cần chứng minh toán học hoặc thực hiện đủ thí nghiệm với thiết kế phù hợp và báo cáo độ biến động.

### 15.7. Nhầm xác suất lỗi với xác suất chạy chậm

Thuật toán có thể luôn đúng nhưng có thời gian ngẫu nhiên; cũng có thể chạy trong thời gian cố định nhưng có xác suất sai. Hai đại lượng cần được đo và chứng minh riêng.

## 16. Đo thực nghiệm cho hai nguồn ngẫu nhiên

Đo thực nghiệm cần tách hai yếu tố: cách tạo đầu vào và cách tạo lựa chọn ngẫu nhiên trong thuật toán.

### 16.1. Thí nghiệm với thuật toán xác định

Để đo thời gian trung bình theo đầu vào:

1. Chọn rõ phân phối D, ví dụ hoán vị đều của n khóa phân biệt.
2. Sinh nhiều đầu vào độc lập theo D.
3. Chạy cùng một thuật toán xác định trên từng đầu vào.
4. Ghi số phép so sánh, số lần dịch chuyển hoặc thời gian chạy.
5. Báo cáo trung bình, độ lệch hoặc phân vị phù hợp.
6. Bổ sung các đầu vào có cấu trúc đặc biệt để quan sát trường hợp xấu.

Vì thuật toán xác định, cùng một đầu vào sẽ tạo cùng đường chạy theo cùng môi trường và cấu hình. Biến thiên giữa các mẫu đến từ đầu vào.

### 16.2. Thí nghiệm với thuật toán ngẫu nhiên

Để đo kỳ vọng theo lựa chọn ngẫu nhiên:

1. Cố định một tập đầu vào x.
2. Chạy thuật toán nhiều lần với các seed độc lập.
3. Ghi chi phí và kết quả đúng/sai của từng lần.
4. Tính trung bình theo các lần chạy.
5. Lặp lại trên nhiều đầu vào cố định, gồm cả trường hợp bất lợi.
6. Ghi seed để tái lập các lần chạy đáng chú ý.

Biến thiên giữa các lần chạy trên cùng x đến từ R.

### 16.3. Thí nghiệm kết hợp

Nếu cả đầu vào và thuật toán đều ngẫu nhiên, có thể dùng thiết kế hai tầng:

- Tạo nhiều đầu vào \(x_1,\ldots,x_m\) theo D.
- Với mỗi \(x_i\), chạy thuật toán với nhiều seed.
- Tính trung bình trong từng đầu vào để ước lượng \(\mathbb{E}_R[T(x_i,R)]\).
- Sau đó tính trung bình giữa các đầu vào để ước lượng kỳ vọng theo D.

Cách này cho phép quan sát riêng biến thiên do dữ liệu và biến thiên do random bits.

### 16.4. Không chỉ báo cáo trung bình

Với thuật toán ngẫu nhiên, trung bình có thể che giấu một số lần chạy rất chậm. Nên cân nhắc báo cáo:

- Trung bình và trung vị.
- Phân vị 90%, 95% hoặc 99%.
- Giá trị lớn nhất quan sát được.
- Độ lệch chuẩn hoặc khoảng tin cậy.
- Số lần chạy và cách tạo seed.
- Cấu trúc, phân phối và kích thước đầu vào.

Các thống kê thực nghiệm không thay thế chứng minh toán học. Chúng giúp kiểm tra giả định, phát hiện lỗi cài đặt và hiểu hành vi thực tế.

## 17. Quy trình chọn mô hình phân tích

Khi gặp một bài toán có yếu tố ngẫu nhiên, hãy đi theo trình tự:

1. **Cố định đối tượng cần phân tích.** Xác định thuật toán, đầu vào và thước đo chi phí.
2. **Xác định nguồn ngẫu nhiên.** Dữ liệu X, lựa chọn của thuật toán R hay cả hai.
3. **Nêu phân phối.** Mô tả rõ D và cách lấy mẫu; nếu xét R, nêu tính độc lập và phân phối của các lựa chọn.
4. **Xác định thời điểm chọn đầu vào.** Đầu vào được cố định trước random bits hay có thể phụ thuộc vào các lựa chọn đã quan sát.
5. **Viết biến chi phí.** Dùng \(T_A(x)\) cho thuật toán xác định hoặc \(T_A(x,R)\) cho thuật toán ngẫu nhiên.
6. **Chọn phép toán xác suất.** Lấy kỳ vọng theo X, theo R hoặc cả hai; nếu cần cận xấu nhất, lấy cực đại đúng thứ tự.
7. **Phân tích tính đúng đắn.** Nếu thuật toán Monte Carlo, xác định xác suất lỗi; nếu Las Vegas, chứng minh kết quả luôn đúng.
8. **Chứng minh cận.** Dùng truy hồi kỳ vọng, biến chỉ báo, tính tuyến tính kỳ vọng hoặc bất đẳng thức xác suất phù hợp.
9. **Tách kỳ vọng và xác suất cao.** Nếu yêu cầu xác suất chạy chậm nhỏ, chứng minh cận đuôi riêng.
10. **Đối chiếu thực nghiệm.** Tách mẫu đầu vào và seed để biết nguồn biến thiên.
11. **Báo cáo giả định.** Ghi rõ phạm vi mà kết luận có hiệu lực và không mở rộng kết luận ra ngoài mô hình.

## 18. Bài tập tự kiểm tra

### Bài 1: Phân loại nguồn ngẫu nhiên

Một chương trình luôn chọn phần tử đầu tiên làm pivot. Đầu vào được sinh bằng cách xáo trộn đều một tập khóa. Đây là thuật toán ngẫu nhiên hay phân tích đầu vào ngẫu nhiên?

**Đáp án tham khảo:** Đây là thuật toán xác định được phân tích trên đầu vào ngẫu nhiên. Chương trình không dùng random bits để chọn pivot.

### Bài 2: Pivot ngẫu nhiên trên đầu vào cố định

Một chương trình chọn pivot đều ngẫu nhiên trong đoạn hiện tại. Đầu vào là một dãy đã sắp xếp cố định. Nguồn ngẫu nhiên của thời gian chạy nằm ở đâu?

**Đáp án tham khảo:** Nằm ở các lựa chọn pivot R của thuật toán. Đầu vào không cần được xem là ngẫu nhiên.

### Bài 3: Viết kỳ vọng đúng

Với thuật toán xác định A và đầu vào X lấy theo D, biểu thức thời gian trung bình là gì?

**Đáp án tham khảo:**

\[
\mathbb{E}_{X\sim D}[T_A(X)]
\]

### Bài 4: Thuật toán ngẫu nhiên trên đầu vào x

Với thuật toán ngẫu nhiên A và đầu vào cố định x, biểu thức thời gian kỳ vọng là gì?

**Đáp án tham khảo:**

\[
\mathbb{E}_{R}[T_A(x,R)]
\]

### Bài 5: Phân biệt ba mô hình

Một thuật toán có thời gian kỳ vọng O(n log n) trên mỗi đầu vào cố định. Điều đó có khẳng định mọi lần chạy đều O(n log n) không?

**Đáp án tham khảo:** Không. Một số chuỗi random bits có thể tạo lần chạy chậm hơn. Cận kỳ vọng không phải cận cho từng lần chạy.

### Bài 6: QuickSort pivot đầu tiên

Với QuickSort xác định chọn phần tử đầu và đầu vào đã sắp xếp, truy hồi số phép so sánh là gì?

**Đáp án tham khảo:**

\[
C(n)=C(n-1)+(n-1),\quad C(0)=0
\]

Suy ra \(C(n)=n(n-1)/2=\Theta(n^2)\).

### Bài 7: QuickSort ngẫu nhiên

Vì sao chọn pivot đều ngẫu nhiên giúp kỳ vọng số phép so sánh là O(n log n) trên một đầu vào cố định có khóa phân biệt?

**Đáp án tham khảo:** Vì mọi thứ hạng pivot có xác suất bằng nhau ở mỗi đoạn. Truy hồi kỳ vọng lấy trung bình chi phí của mọi cách chia đoạn và có nghiệm O(n log n).

### Bài 8: Las Vegas và Monte Carlo

Thuật toán luôn trả kết quả đúng nhưng thời gian chạy thay đổi theo random bits thuộc nhóm nào?

**Đáp án tham khảo:** Las Vegas.

### Bài 9: Đầu vào thích nghi

Vì sao bảo đảm trên đầu vào cố định trước khi rút random bits có thể không áp dụng cho đối thủ được quan sát lựa chọn ngẫu nhiên rồi mới tạo đầu vào?

**Đáp án tham khảo:** Vì khi đó đầu vào có thể phụ thuộc vào random bits, nên phân phối chung và thứ tự chọn đầu vào đã thay đổi. Chứng minh cho x cố định không tự động bao phủ mô hình thích nghi.

### Bài 10: Biến chỉ báo

Nếu X là tổng của các biến chỉ báo \(I_1,\ldots,I_m\), kỳ vọng của X bằng gì? Có cần các biến độc lập không?

**Đáp án tham khảo:**

\[
\mathbb{E}[X]=\sum_{i=1}^{m}\mathbb{E}[I_i]
\]

Không cần độc lập để dùng tính tuyến tính của kỳ vọng.

### Bài 11: Trung bình và xác suất cao

Từ \(\mathbb{E}[T]=O(n\log n)\), có thể kết luận xác suất T lớn hơn \(n^2\) là không đáng kể theo một cận cụ thể không?

**Đáp án tham khảo:** Không thể kết luận một cận đuôi mạnh nếu chưa áp dụng thêm bất đẳng thức xác suất và điều kiện phù hợp. Markov có thể cho một cận thô khi biết kỳ vọng.

### Bài 12: Thiết kế thí nghiệm

Muốn đo riêng biến thiên do random bits, cần làm gì với đầu vào?

**Đáp án tham khảo:** Cố định cùng một đầu vào, chạy nhiều lần với seed độc lập, ghi chi phí từng lần. Sau đó có thể lặp lại quy trình trên các đầu vào cố định khác.

## 19. Ghi nhớ

Thuật toán ngẫu nhiên và phân tích đầu vào ngẫu nhiên là hai khái niệm khác nhau. Thuật toán ngẫu nhiên sử dụng các bit R bên trong quá trình chạy; phân tích đầu vào ngẫu nhiên giả định dữ liệu X được lấy từ một phân phối D. Thuật toán xác định vẫn có thể có thời gian trung bình theo D, còn thuật toán ngẫu nhiên vẫn có thể được phân tích trên từng đầu vào cố định.

Các biểu thức cần phân biệt là:

\[
\mathbb{E}_{X\sim D}[T_A(X)]
\]

cho thuật toán xác định trên đầu vào ngẫu nhiên;

\[
\mathbb{E}_{R}[T_A(x,R)]
\]

cho thuật toán ngẫu nhiên trên đầu vào cố định; và

\[
\mathbb{E}_{X,R}[T_A(X,R)]
\]

khi cả đầu vào lẫn thuật toán đều ngẫu nhiên theo một phân phối chung đã nêu.

QuickSort minh họa sự khác biệt: chọn pivot đầu tiên trên hoán vị đều ngẫu nhiên cho kỳ vọng O(n log n), trong khi chọn pivot ngẫu nhiên cho kỳ vọng O(n log n) trên mỗi đầu vào cố định có khóa phân biệt. Hai kết luận giống nhau về bậc nhưng dựa trên hai nguồn xác suất khác nhau.

Khi trình bày một kết quả, hãy nêu nguồn ngẫu nhiên, phân phối, giả định độc lập, mô hình đối thủ và đại lượng đang lấy kỳ vọng. Phân biệt thời gian kỳ vọng với bảo đảm xác suất cao, phân biệt xác suất lỗi với xác suất chạy chậm, và không dùng kết quả trung bình để khẳng định mọi lần chạy đều nhanh.
