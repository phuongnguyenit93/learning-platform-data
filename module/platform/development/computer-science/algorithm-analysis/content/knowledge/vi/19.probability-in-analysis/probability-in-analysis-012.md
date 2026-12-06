# Vai trò của đối thủ và thứ tự chọn đầu vào, chọn ngẫu nhiên

Kết quả phân tích một thuật toán có thể thay đổi đáng kể tùy theo cách đầu vào được chọn và thời điểm thuật toán nhận các lựa chọn ngẫu nhiên. Một thuật toán tất định thường được đánh giá bằng đầu vào xấu nhất. Với thuật toán ngẫu nhiên, cần nói rõ đối thủ có phải cam kết đầu vào trước khi biết kết quả ngẫu nhiên hay được quan sát các lựa chọn trong lúc chạy rồi mới quyết định yêu cầu tiếp theo.

Có ba mô hình thường bị nhầm lẫn:

- Đầu vào được chọn theo một phân phối ngẫu nhiên, còn thuật toán có thể hoàn toàn tất định.
- Đầu vào được cố định trước, còn thuật toán tự tung đồng xu hoặc chọn ngẫu nhiên trong khi chạy.
- Đối thủ chọn đầu vào hoặc chuỗi yêu cầu, có thể trước khi chạy hoặc thích nghi theo những gì quan sát được.

Thứ tự các quyết định xác định chính xác đại lượng kỳ vọng đang được tính và mức bảo đảm mà thuật toán có thể đưa ra. Bài học này mô hình hóa các thứ tự đó, phân biệt đối thủ không thích nghi và đối thủ thích nghi, giải thích mô hình đầu vào có thứ tự ngẫu nhiên, rồi trình bày nguyên lý minimax của Yao để chứng minh cận dưới cho thuật toán ngẫu nhiên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thuật toán tất định với thuật toán ngẫu nhiên.
- Xác định nguồn ngẫu nhiên đến từ đầu vào, thuật toán hay đối thủ.
- Viết đúng biểu thức chi phí xấu nhất, chi phí trung bình và chi phí kỳ vọng của thuật toán ngẫu nhiên.
- Giải thích đối thủ chọn đầu vào trước khi thuật toán tung đồng xu là đối thủ không thích nghi.
- Phân biệt đối thủ thích nghi với đối thủ biết trước toàn bộ hạt giống ngẫu nhiên.
- Mô tả mô hình đầu vào có thứ tự ngẫu nhiên và các giả định của mô hình.
- So sánh việc xáo trộn đầu vào với việc ngẫu nhiên hóa quyết định bên trong thuật toán.
- Phân tích hai cách tạo ra kỳ vọng tốt cho Quicksort.
- Phát biểu và chứng minh dạng cận dưới cơ bản của nguyên lý Yao.
- Chọn mô hình đối thủ phù hợp với ứng dụng và diễn giải đúng phạm vi của kết quả.

## 2. Mô hình chi phí và các nguồn ngẫu nhiên

Gọi \(x\) là một đầu vào, \(r\) là chuỗi kết quả ngẫu nhiên của thuật toán, và \(A\) là thuật toán. Ký hiệu:

\[
C(A,x,r)
\]

là chi phí thực tế khi chạy thuật toán \(A\) trên đầu vào \(x\) với kết quả ngẫu nhiên \(r\).

Chi phí có thể là:

- Số phép so sánh.
- Số lần ghi hoặc di chuyển phần tử.
- Số thao tác trên cấu trúc dữ liệu.
- Thời gian chạy trong một mô hình máy xác định.
- Số yêu cầu, vòng truyền thông hoặc đơn vị I/O.

Nếu thuật toán tất định, không có biến \(r\), nên chi phí chỉ phụ thuộc đầu vào:

\[
C(A,x).
\]

Nếu thuật toán ngẫu nhiên, cùng một đầu vào có thể dẫn đến các lần chạy có chi phí khác nhau. Kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán là:

\[
E_r[C(A,x,r)].
\]

Để biểu diễn chi phí, ta phải xác định rõ đại lượng nào được lấy trung bình.

### 2.1. Ba nguồn ngẫu nhiên thường gặp

**Ngẫu nhiên từ đầu vào.** Đầu vào được lấy từ một phân phối \(D\). Thuật toán có thể tất định. Khi đó:

\[
E_{x\sim D}[C(A,x)].
\]

**Ngẫu nhiên từ thuật toán.** Đầu vào \(x\) được cố định, nhưng thuật toán chọn pivot, lấy mẫu, chọn nhánh hoặc thực hiện một quyết định ngẫu nhiên. Khi đó:

\[
E_r[C(A,x,r)].
\]

**Ngẫu nhiên từ cả hai phía.** Đầu vào và thuật toán đều có yếu tố ngẫu nhiên. Nếu hai nguồn độc lập, kỳ vọng có thể viết:

\[
E_{x\sim D,r}[C(A,x,r)].
\]

Nếu chúng phụ thuộc, phải dùng phân phối kết hợp hoặc kỳ vọng có điều kiện thích hợp. Không thể tự giả định hai nguồn độc lập chỉ vì chúng được tạo ở hai nơi khác nhau.

### 2.2. Vì sao cần nêu nguồn ngẫu nhiên?

Cùng một con số \(O(n\log n)\) có thể mô tả những bảo đảm khác nhau:

- Trung bình trên một phân phối đầu vào cụ thể.
- Kỳ vọng theo các đồng xu của thuật toán với từng đầu vào cố định.
- Kỳ vọng theo cả đầu vào lẫn thuật toán.
- Cận đúng với xác suất cao trên một nguồn ngẫu nhiên.

Một kết quả trung bình theo phân phối đầu vào không tự động bảo đảm hiệu năng tốt trên mọi đầu vào. Một kết quả kỳ vọng theo đồng xu của thuật toán trên từng đầu vào cố định lại có ý nghĩa mạnh hơn đối với đối thủ chọn đầu vào trước khi thuật toán chạy.

## 3. Thuật toán tất định và đối thủ chọn đầu vào xấu nhất

Với thuật toán tất định \(A\), chi phí trên đầu vào \(x\) là xác định. Phân tích trường hợp xấu nhất xét đầu vào có chi phí lớn nhất:

\[
T_{\mathrm{worst}}(n)
=
\max_{x\in\mathcal X_n} C(A,x),
\]

trong đó \(\mathcal X_n\) là tập các đầu vào hợp lệ có kích thước \(n\).

Có thể hình dung một đối thủ biết thuật toán và chọn một đầu vào gây chi phí lớn nhất. Đối thủ không cần can thiệp trong khi thuật toán chạy; chỉ cần chọn đầu vào trước khi thực thi.

### 3.1. Ví dụ: Quicksort chọn phần tử đầu làm pivot

Xét Quicksort tất định luôn chọn phần tử đầu tiên của đoạn làm pivot. Nếu đầu vào đã được sắp xếp tăng dần và các khóa phân biệt, pivot mỗi lần là phần tử nhỏ nhất của đoạn.

Phân hoạch tạo ra một đoạn rỗng và một đoạn còn \(n-1\) phần tử. Số phép so sánh thỏa mãn truy hồi:

\[
T(n)=T(n-1)+\Theta(n).
\]

Khai triển:

\[
T(n)=\Theta(n+(n-1)+\cdots+1)
=\Theta(n^2).
\]

Đối thủ có thể chọn thứ tự tăng dần hoặc giảm dần tùy quy tắc chọn pivot, tạo ra các phân hoạch lệch tương tự.

### 3.2. Đối thủ không cần biết tương lai của thuật toán

Với thuật toán tất định, toàn bộ hành vi đã được xác định bởi đầu vào. Một đầu vào xấu nhất có thể được tính trước bằng cách phân tích thuật toán.

Trong mô hình này, không có câu hỏi về việc đối thủ có nhìn thấy đồng xu hay không, vì thuật toán không tung đồng xu. Câu hỏi về thời điểm đối thủ chọn đầu vào trở nên quan trọng khi thuật toán có ngẫu nhiên hoặc khi yêu cầu được cung cấp từng bước.

## 4. Phân tích trung bình theo phân phối đầu vào

Phân tích trung bình không có nghĩa là lấy trung bình trên mọi đầu vào với trọng số bằng nhau trong mọi tình huống. Nó cần một phân phối xác suất cụ thể.

Gọi \(D_n\) là phân phối trên tập đầu vào kích thước \(n\). Với thuật toán tất định \(A\), chi phí trung bình là:

\[
T_{\mathrm{avg}}(n)
=
E_{x\sim D_n}[C(A,x)].
\]

Phân phối \(D_n\) là một phần của giả định bài toán. Nó có thể mô tả:

- Một hoán vị ngẫu nhiên đều.
- Dữ liệu được lấy mẫu từ một nguồn thực tế.
- Khóa độc lập theo một phân phối xác định.
- Một mô hình đầu vào do ứng dụng cung cấp.

### 4.1. Ví dụ: tìm kiếm tuyến tính

Giả sử một mảng có \(n\) phần tử và khóa cần tìm chắc chắn xuất hiện đúng một lần. Thuật toán tìm kiếm tuyến tính kiểm tra từ trái sang phải.

Nếu vị trí của khóa được chọn đều trong \(n\) vị trí, số lần kiểm tra \(X\) phân bố đều trên \(1,2,\ldots,n\). Vì vậy:

\[
E[X]
=
\frac{1+2+\cdots+n}{n}
=
\frac{n+1}{2}.
\]

Nếu khóa vắng mặt, thuật toán phải kiểm tra đủ \(n\) phần tử. Nếu xác suất khóa vắng mặt là \(q\), còn khi xuất hiện vị trí của khóa đều, kỳ vọng là:

\[
E[X]
=
q n+(1-q)\frac{n+1}{2}.
\]

Kết quả thay đổi theo phân phối đầu vào. Không thể đưa ra một con số trung bình duy nhất mà không nêu giả định về vị trí hoặc khả năng vắng mặt của khóa.

### 4.2. Trung bình không thay thế trường hợp xấu nhất

Một thuật toán có chi phí trung bình nhỏ vẫn có thể có đầu vào hiếm nhưng rất đắt. Nếu ứng dụng có thể nhận đầu vào do người dùng ác ý kiểm soát, phân phối trung bình được giả định có thể không đại diện cho dữ liệu thật.

Phân tích trung bình hữu ích khi phân phối có cơ sở. Nếu đối thủ được quyền chọn đầu vào tùy ý, cần một mô hình xấu nhất hoặc mô hình đối thủ phù hợp.

## 5. Thuật toán ngẫu nhiên trên đầu vào cố định

Một thuật toán ngẫu nhiên sử dụng các lựa chọn nội bộ để thay đổi hành vi. Trong mô hình phổ biến, đối thủ chọn đầu vào trước khi thuật toán sinh các số ngẫu nhiên.

Với một đầu vào cố định \(x\), chi phí kỳ vọng là:

\[
T_A(x)=E_r[C(A,x,r)].
\]

Nếu muốn bảo đảm cho mọi đầu vào kích thước \(n\), ta xét:

\[
\boxed{
T_{\mathrm{rand,worst}}(n)
=
\max_{x\in\mathcal X_n}
E_r[C(A,x,r)].
}
\]

Thứ tự phép toán rất quan trọng: trước hết lấy kỳ vọng theo ngẫu nhiên của thuật toán cho từng đầu vào, sau đó lấy giá trị lớn nhất trên các đầu vào.

Đây là bảo đảm kỳ vọng theo trường hợp xấu nhất của đầu vào. Nó khác với việc lấy trung bình đồng thời trên một phân phối đầu vào và trên đồng xu của thuật toán.

### 5.1. Ví dụ: Quicksort chọn pivot ngẫu nhiên

Quicksort có thể chọn pivot ngẫu nhiên đều trong đoạn đang xét. Với một đầu vào cố định có các khóa phân biệt, mỗi khóa có xác suất như nhau được chọn làm pivot đầu tiên.

Một cặp khóa có thứ hạng \(i<j\) được so sánh nếu một trong hai khóa là pivot đầu tiên được chọn trong đoạn khóa từ \(i\) đến \(j\). Vì đoạn có \(j-i+1\) khóa:

\[
P(\text{so sánh }i,j)=\frac{2}{j-i+1}.
\]

Dùng tổng các biến chỉ báo cho các cặp khóa, kỳ vọng số phép so sánh là:

\[
E[C]
=
2(n+1)H_n-4n
=
\Theta(n\log n).
\]

Cận kỳ vọng này đúng với mọi thứ tự đầu vào cố định, miễn lựa chọn pivot thực sự độc lập và đều theo mô hình đã mô tả.

Một lần chạy riêng lẻ vẫn có thể có phân hoạch rất lệch và chi phí \(\Theta(n^2)\). Kết quả kỳ vọng không loại bỏ mọi lần chạy xấu; nó giới hạn trung bình trên các lựa chọn ngẫu nhiên cho từng đầu vào cố định.

## 6. Đối thủ không thích nghi (oblivious adversary)

Đối thủ không thích nghi phải cam kết toàn bộ đầu vào hoặc chuỗi yêu cầu trước khi biết các kết quả ngẫu nhiên của thuật toán.

Đối thủ có thể:

- Biết mã thuật toán và cách thuật toán sử dụng ngẫu nhiên.
- Biết phân phối của các lựa chọn ngẫu nhiên.
- Chọn đầu vào khó nhất theo hiểu biết của mình.
- Không quan sát kết quả đồng xu cụ thể trước khi chốt đầu vào.

Trong mô hình này, đầu vào \(x\) được cố định trước khi lấy mẫu \(r\). Bảo đảm của thuật toán ngẫu nhiên thường có dạng:

\[
\max_x E_r[C(A,x,r)].
\]

Đối thủ không thích nghi vẫn có thể chọn một đầu vào xấu nhất cho thuật toán. Điều đối thủ không thể làm là thay đổi đầu vào dựa trên kết quả ngẫu nhiên vừa được tiết lộ.

### 6.1. Vì sao ngẫu nhiên hóa có thể giúp?

Nếu thuật toán tất định luôn đưa ra cùng một quyết định cho cùng một trạng thái, đối thủ có thể tìm một đầu vào khai thác quyết định đó.

Nếu thuật toán chọn ngẫu nhiên, đối thủ không biết trước quyết định cụ thể khi phải cam kết đầu vào. Với một đầu vào cố định, thuật toán có thể có nhiều đường thực thi khác nhau, và kỳ vọng trên các đường đó có thể được giới hạn tốt.

Ngẫu nhiên hóa không tự động bảo đảm hiệu năng tốt. Cần chứng minh phân phối lựa chọn ngẫu nhiên làm giảm xác suất các đường thực thi đắt.

### 6.2. Đối thủ vẫn được chọn đầu vào sau khi biết thuật toán

Không thích nghi không có nghĩa là đối thủ hoàn toàn không biết thuật toán. Đối thủ có thể nghiên cứu thuật toán, biết quy tắc chọn pivot, biết phân phối ngẫu nhiên và chọn một đầu vào cố định rất khó.

Điểm hạn chế duy nhất là đối thủ không được quan sát kết quả ngẫu nhiên cụ thể rồi thay đổi đầu vào dựa trên kết quả đó.

## 7. Đối thủ thích nghi (adaptive adversary)

Đối thủ thích nghi có thể quan sát một phần lịch sử thực thi rồi chọn hành động hoặc yêu cầu tiếp theo dựa trên những gì đã thấy.

Mô hình này thường xuất hiện trong:

- Thuật toán trực tuyến nhận yêu cầu theo thời gian.
- Giao thức tương tác.
- Hệ thống phục vụ yêu cầu từ người dùng.
- Cấu trúc dữ liệu mà các thao tác tiếp theo phụ thuộc trạng thái hiện tại.
- Mô hình an ninh trong đó người tấn công quan sát phản hồi của hệ thống.

Đối thủ thích nghi không nhất thiết biết toàn bộ các đồng xu trong tương lai. Trong mô hình trực tuyến tiêu chuẩn, đối thủ chỉ quan sát lịch sử đã được tiết lộ và lựa chọn yêu cầu kế tiếp dựa trên lịch sử đó.

### 7.1. Lịch sử quan sát được

Gọi \(h_t\) là lịch sử quan sát được sau \(t\) bước. Một chiến lược đối thủ thích nghi có thể chọn yêu cầu tiếp theo:

\[
x_{t+1}=g(h_t),
\]

trong đó \(g\) là quy tắc của đối thủ.

Nếu thuật toán vừa tung một đồng xu và công khai kết quả, kết quả đó có thể nằm trong \(h_t\). Đối thủ có thể dùng thông tin này để chọn yêu cầu tiếp theo.

Khi đó đầu vào không còn là một chuỗi hoàn chỉnh được chốt từ đầu. Nó được tạo dần trong lúc thuật toán chạy.

Với một chiến lược đối thủ \(g\) đã xác định, chuỗi yêu cầu \(\sigma_g\) được tạo từ lịch sử và các kết quả ngẫu nhiên đã tiết lộ. Đại lượng cần xét có dạng:

\[
E_r[C(A,\sigma_g(r),r)].
\]

Nếu muốn bảo đảm trước mọi chiến lược thuộc lớp đối thủ cho phép, ta lấy cực đại hoặc supremum theo \(g\). Điều kiện quan trọng là phải mô tả rõ lịch sử mà \(g\) được phép quan sát.

### 7.2. Đối thủ biết toàn bộ hạt giống là mô hình mạnh hơn

Cần phân biệt hai dạng:

- **Thích nghi theo lịch sử:** đối thủ chỉ biết các lựa chọn ngẫu nhiên hoặc hành động đã được tiết lộ.
- **Biết trước toàn bộ hạt giống:** đối thủ biết tất cả kết quả ngẫu nhiên mà thuật toán sẽ dùng, kể cả kết quả chưa xuất hiện.

Dạng thứ hai mạnh hơn nhiều. Nếu thuật toán dựa vào việc giữ bí mật các lựa chọn tương lai, một đối thủ biết toàn bộ hạt giống có thể phá vỡ lợi ích đó.

Không nên gộp hai mô hình này thành một. Khi một định lý nói “đối thủ thích nghi”, phải đọc định nghĩa chính xác về thông tin đối thủ được quan sát.

Nếu đối thủ biết toàn bộ chuỗi ngẫu nhiên \(r\) trước khi chọn một đầu vào tĩnh, chi phí xấu nhất theo mô hình này có dạng:

\[
E_r\left[\max_{x\in\mathcal X}C(A,x,r)\right].
\]

Biểu thức này khác với đối thủ không thích nghi:

\[
\max_{x\in\mathcal X}E_r[C(A,x,r)].
\]

Vì với mỗi \(r\), giá trị lớn nhất không nhỏ hơn giá trị tại bất kỳ đầu vào cố định nào, nên:

\[
E_r\left[\max_x C(A,x,r)\right]
\ge
\max_x E_r[C(A,x,r)].
\]

Đây là cách thấy rõ lợi thế thông tin của đối thủ biết trước hạt giống: đối thủ có thể chọn đầu vào riêng cho từng chuỗi ngẫu nhiên.

### 7.3. Đối thủ thích nghi có thể khai thác thông tin mới

Giả sử một hệ thống chọn ngẫu nhiên một trong nhiều máy chủ rồi công khai máy chủ đã chọn. Nếu người gửi yêu cầu tiếp theo được quyền quan sát máy chủ và chọn yêu cầu nhằm gây tải lên máy chủ đó, chuỗi yêu cầu phụ thuộc vào kết quả ngẫu nhiên trước đó.

Một phân tích chỉ giả định chuỗi yêu cầu cố định từ đầu không tự động áp dụng cho mô hình này. Cần chứng minh lại với chiến lược đối thủ thích nghi hoặc dùng một cơ chế ngẫu nhiên mà thông tin tiết lộ không giúp đối thủ tạo ra chi phí lớn.

## 8. Thứ tự chọn đầu vào và chọn ngẫu nhiên

Có thể mô tả các mô hình bằng thứ tự các quyết định.

### 8.1. Đối thủ không thích nghi

1. Thuật toán được công bố.
2. Đối thủ chọn và cam kết đầu vào \(x\).
3. Thuật toán sinh kết quả ngẫu nhiên \(r\).
4. Thuật toán chạy trên \(x\) với \(r\).

Đối thủ biết thuật toán nhưng không biết kết quả ngẫu nhiên cụ thể khi chọn \(x\).

### 8.2. Đối thủ thích nghi trực tuyến

1. Thuật toán được công bố.
2. Thuật toán bắt đầu và có thể sinh lựa chọn ngẫu nhiên.
3. Một phần hành vi hoặc kết quả ngẫu nhiên được tiết lộ.
4. Đối thủ quan sát lịch sử và chọn yêu cầu kế tiếp.
5. Quá trình tiếp tục cho đến khi kết thúc.

Đầu vào được tạo thành một chuỗi phụ thuộc vào lịch sử. Phân tích cần xét mọi chiến lược đối thủ được phép.

### 8.3. Đối thủ biết trước hạt giống

1. Thuật toán được công bố.
2. Hạt giống ngẫu nhiên được chọn.
3. Đối thủ biết hạt giống hoặc toàn bộ chuỗi ngẫu nhiên.
4. Đối thủ chọn đầu vào để khai thác đúng chuỗi đó.
5. Thuật toán chạy.

Đây là mô hình mạnh hơn đối thủ không thích nghi thông thường. Bảo đảm kỳ vọng trên từng đầu vào cố định không đủ để bảo vệ trước đối thủ được quyền chọn đầu vào sau khi biết toàn bộ hạt giống.

### 8.4. Đầu vào có thứ tự ngẫu nhiên

1. Một tập phần tử hoặc đa tập dữ liệu được xác định.
2. Một hoán vị ngẫu nhiên của tập đó được sinh.
3. Thuật toán nhận các phần tử theo thứ tự đã xáo trộn.
4. Thuật toán xử lý thứ tự này.

Đây là mô hình phân phối đầu vào. Nó không giống với việc thuật toán tự chọn pivot ngẫu nhiên, dù hai mô hình có thể dẫn đến phân tích kỳ vọng tương tự.

## 9. Mô hình đầu vào có thứ tự ngẫu nhiên

Trong mô hình thứ tự ngẫu nhiên, tập phần tử được giữ cố định nhưng thứ tự xuất hiện là một hoán vị ngẫu nhiên, thường là đều.

Gọi \(S\) là tập hoặc đa tập đầu vào và \(\Pi(S)\) là một hoán vị ngẫu nhiên. Với thuật toán tất định \(A\), chi phí kỳ vọng là:

\[
E_{\pi}[C(A,\pi(S))].
\]

Đối thủ có thể chọn tập \(S\), nhưng không được chọn thứ tự cuối cùng sau khi biết kết quả xáo trộn.

Mô hình này phù hợp khi thứ tự dữ liệu được tạo bởi một nguồn ngẫu nhiên đáng tin cậy, hoặc khi một hệ thống thực sự xáo trộn dữ liệu trước khi thuật toán xử lý.

### 9.1. Ví dụ: Quicksort tất định trên hoán vị ngẫu nhiên

Xét Quicksort luôn chọn phần tử đầu tiên làm pivot. Nếu đầu vào được sắp xếp tăng dần, thuật toán có thể chạy \(\Theta(n^2)\).

Nhưng nếu tập khóa cố định và thứ tự đầu vào là một hoán vị đều, phần tử đầu tiên có xác suất như nhau để mang bất kỳ hạng nào. Sau khi phân hoạch, thứ tự tương đối trong mỗi đoạn con cũng có tính ngẫu nhiên phù hợp với mô hình.

Vì vậy số phép so sánh kỳ vọng là \(\Theta(n\log n)\).

Kết quả này đến từ thứ tự đầu vào ngẫu nhiên, không phải từ việc Quicksort tự tung đồng xu.

### 9.2. Điều kiện của mô hình hoán vị đều

Không thể dùng kết quả hoán vị đều nếu dữ liệu có thứ tự thiên lệch. Ví dụ:

- Dữ liệu được thêm theo thời gian và thường đã gần có thứ tự.
- Các bản ghi được nhóm theo khách hàng hoặc phân vùng.
- Hệ thống luôn đưa dữ liệu mới nhất lên đầu.
- Một nguồn bên ngoài có thể cố ý sắp xếp đầu vào.

Nếu ứng dụng có các cấu trúc này, cần mô hình hóa phân phối thực tế hoặc dùng thuật toán có bảo đảm xấu nhất thích hợp.

### 9.3. Chi phí xáo trộn

Nếu muốn biến đầu vào tùy ý thành hoán vị ngẫu nhiên, hệ thống phải thực hiện bước xáo trộn. Bước đó có chi phí thời gian và có thể cần bộ nhớ phụ.

Khi đánh giá toàn bộ hệ thống, tổng chi phí phải bao gồm:

\[
T_{\mathrm{total}}
=
T_{\mathrm{shuffle}}+T_{\mathrm{algorithm}}.
\]

Không nên báo cáo chi phí của thuật toán sau xáo trộn như thể bước xáo trộn miễn phí, trừ khi dữ liệu đã được cung cấp ngẫu nhiên bởi nguồn bên ngoài.

## 10. Hai cách tạo kỳ vọng tốt cho Quicksort

Quicksort cho thấy rõ sự khác biệt giữa ngẫu nhiên từ đầu vào và ngẫu nhiên từ thuật toán.

| Mô hình | Đầu vào | Pivot | Nguồn ngẫu nhiên |
|---|---|---|---|
| Quicksort tất định trên đầu vào ngẫu nhiên | Hoán vị đều của tập khóa cố định | Phần tử đầu đoạn | Thứ tự đầu vào |
| Quicksort ngẫu nhiên trên đầu vào cố định | Thứ tự tùy ý nhưng cố định | Chọn đều trong đoạn | Thuật toán |

Trong cả hai trường hợp, thứ hạng pivot đầu tiên trong đoạn có thể được xem là đều trên các khóa của đoạn. Phân tích cặp khóa dẫn đến số phép so sánh kỳ vọng \(\Theta(n\log n)\).

Tuy nhiên, bảo đảm áp dụng cho những mô hình khác nhau:

- Với đầu vào ngẫu nhiên, kết quả lấy trung bình trên hoán vị.
- Với pivot ngẫu nhiên, kết quả lấy trung bình trên đồng xu của thuật toán cho từng đầu vào cố định.

Nếu một đối thủ có thể chọn thứ tự đầu vào sau khi biết toàn bộ lựa chọn pivot, mô hình thứ hai không còn là đối thủ không thích nghi tiêu chuẩn.

## 11. Nguyên lý minimax của Yao

Nguyên lý Yao là công cụ quan trọng để chứng minh cận dưới cho thuật toán ngẫu nhiên. Ý tưởng là thay vì phân tích trực tiếp mọi thuật toán ngẫu nhiên, ta chọn một phân phối khó trên các đầu vào rồi chứng minh mọi thuật toán tất định đều có chi phí kỳ vọng lớn dưới phân phối đó.

### 11.1. Mô hình hữu hạn

Giả sử:

- \(\mathcal X\) là tập đầu vào hữu hạn.
- \(\mathcal D\) là tập thuật toán tất định hợp lệ.
- \(C(d,x)\) là chi phí của thuật toán tất định \(d\) trên đầu vào \(x\).
- Một thuật toán ngẫu nhiên tương đương với việc lấy mẫu một thuật toán tất định từ một phân phối trên \(\mathcal D\), chẳng hạn bằng cách cố định toàn bộ hạt giống ngẫu nhiên.

Với một phân phối đầu vào \(\mu\), chi phí kỳ vọng của thuật toán tất định \(d\) là:

\[
E_{x\sim\mu}[C(d,x)].
\]

Thuật toán tất định tốt nhất đối với phân phối \(\mu\) có chi phí:

\[
\min_{d\in\mathcal D}E_{x\sim\mu}[C(d,x)].
\]

### 11.2. Dạng cận dưới của Yao

Với bài toán tối thiểu hóa chi phí, nguyên lý Yao cho bất đẳng thức:

\[
\boxed{
\min_{A\ \mathrm{ngẫu\ nhiên}}
\max_{x\in\mathcal X}
E_r[C(A,x,r)]
\ge
\max_{\mu}
\min_{d\in\mathcal D}
E_{x\sim\mu}[C(d,x)].
}
\]

Vế trái là chi phí kỳ vọng xấu nhất trên đầu vào của thuật toán ngẫu nhiên tốt nhất.

Vế phải là giá trị của phân phối đầu vào khó nhất: chọn phân phối \(\mu\), rồi xem thuật toán tất định tốt nhất có thể làm tốt đến đâu trên phân phối đó.

Nếu ta tìm được một phân phối \(\mu\) sao cho mọi thuật toán tất định đều có chi phí kỳ vọng ít nhất \(L\), thì mọi thuật toán ngẫu nhiên đều có chi phí kỳ vọng xấu nhất ít nhất \(L\).

Dạng Yao ở đây xét một đầu vào được lấy từ phân phối \(\mu\) độc lập với lựa chọn ngẫu nhiên của thuật toán, tức mô hình đối thủ không thích nghi. Không thể tự động dùng cùng bất đẳng thức để kết luận cho đối thủ trực tuyến thích nghi; khi đầu vào được tạo từ lịch sử quan sát, cần mô hình và định lý cận dưới phù hợp với trò chơi tương tác đó.

### 11.3. Chứng minh ý tưởng

Cố định một phân phối đầu vào \(\mu\) và một thuật toán ngẫu nhiên \(A\).

Ta có:

\[
\max_x E_r[C(A,x,r)]
\ge
E_{x\sim\mu}E_r[C(A,x,r)].
\]

Vế phải là chi phí trung bình của thuật toán ngẫu nhiên khi đầu vào được lấy theo \(\mu\).

Một thuật toán ngẫu nhiên có thể được xem là phân phối trên các thuật toán tất định \(d\), mỗi thuật toán tương ứng với một kết quả ngẫu nhiên hoặc một hạt giống được cố định. Vì vậy:

\[
E_{x\sim\mu}E_r[C(A,x,r)]
=
E_{d\sim A}E_{x\sim\mu}[C(d,x)].
\]

Trung bình của một tập giá trị không nhỏ hơn giá trị nhỏ nhất trong tập đó:

\[
E_{d\sim A}E_{x\sim\mu}[C(d,x)]
\ge
\min_{d\in\mathcal D}E_{x\sim\mu}[C(d,x)].
\]

Kết hợp lại:

\[
\max_x E_r[C(A,x,r)]
\ge
\min_{d\in\mathcal D}E_{x\sim\mu}[C(d,x)].
\]

Bất đẳng thức đúng với mọi thuật toán ngẫu nhiên \(A\) và mọi phân phối \(\mu\). Lấy cực tiểu theo \(A\), rồi cực đại theo \(\mu\), ta thu được dạng cận dưới đã nêu.

### 11.4. Cách dùng Yao trong thực hành chứng minh

Một chứng minh theo Yao thường có các bước:

1. Chọn một phân phối \(\mu\) trên các đầu vào hợp lệ.
2. Mô tả rõ phân phối, không chỉ nói chung chung rằng đầu vào “khó”.
3. Xét một thuật toán tất định bất kỳ.
4. Chứng minh chi phí kỳ vọng của thuật toán đó dưới \(\mu\) ít nhất là \(L\).
5. Vì thuật toán tất định được chọn tùy ý, cận đúng cho mọi thuật toán tất định.
6. Áp dụng Yao để kết luận mọi thuật toán ngẫu nhiên đều có chi phí kỳ vọng xấu nhất ít nhất \(L\) trong mô hình đối thủ tương ứng.

Điểm khó thường nằm ở bước 4: phải chọn phân phối khiến mọi chiến lược tất định đều gặp khó khăn, chứ không chỉ khiến một thuật toán cụ thể chạy chậm.

## 12. Ví dụ trực giác cho Yao: tìm kiếm trong một vị trí chưa biết

Giả sử có \(n\) vị trí và đúng một vị trí chứa mục tiêu. Một thuật toán phải kiểm tra các vị trí lần lượt, mỗi lần kiểm tra một vị trí. Nếu gặp mục tiêu thì dừng.

Chọn phân phối đầu vào đều: vị trí chứa mục tiêu là một trong \(n\) vị trí với xác suất \(1/n\).

Với một thuật toán tất định không kiểm tra lặp vị trí, thứ tự kiểm tra là một hoán vị cố định. Nếu mục tiêu ở vị trí được kiểm tra thứ \(k\), thuật toán dùng \(k\) lần kiểm tra.

Vì vị trí mục tiêu đều:

\[
E[C]
=
\frac1n\sum_{k=1}^{n}k
=
\frac{n+1}{2}.
\]

Mọi thứ tự kiểm tra tất định đều có cùng kỳ vọng dưới phân phối đều này. Do đó, thuật toán tất định tốt nhất cũng cần \((n+1)/2\) lần kiểm tra kỳ vọng.

Theo Yao, mọi thuật toán ngẫu nhiên có chi phí kỳ vọng xấu nhất ít nhất \((n+1)/2\) trong mô hình tìm kiếm này. Ngẫu nhiên hóa thứ tự kiểm tra không thể làm giảm cận vì đối thủ có thể chọn vị trí mục tiêu trước khi thuật toán chạy.

Ví dụ này cho thấy một phân phối đầu vào có thể chứng minh rằng ngẫu nhiên hóa không giúp vượt qua một cận dưới vốn đã xuất hiện đối với mọi thuật toán tất định dưới phân phối đó.

## 13. Phân biệt Yao với phân tích trung bình thông thường

Phân tích trung bình thường bắt đầu từ một thuật toán cụ thể và tính kỳ vọng chi phí của nó dưới một phân phối đầu vào.

Yao đảo hướng lập luận:

- Ta chọn một phân phối đầu vào.
- Ta chứng minh thuật toán tất định tốt nhất cũng không thể có kỳ vọng thấp hơn một cận.
- Từ đó suy ra cận dưới cho mọi thuật toán ngẫu nhiên trong mô hình tương ứng.

| Phân tích trung bình | Nguyên lý Yao |
|---|---|
| Chọn thuật toán rồi tính kỳ vọng | Chọn phân phối đầu vào để chứng minh giới hạn cho mọi thuật toán |
| Thường nhằm đánh giá hiệu năng | Thường nhằm chứng minh cận dưới |
| Có thể chỉ xét một thuật toán cụ thể | Phải xét thuật toán tất định bất kỳ |
| Phân phối thường đến từ ứng dụng hoặc mô hình | Phân phối được thiết kế để làm bài toán khó |
| Không tự động chứng minh cận dưới cho thuật toán ngẫu nhiên | Cho cận dưới ngẫu nhiên thông qua bài toán tất định theo phân phối |

Yao không nói rằng mọi thuật toán ngẫu nhiên đều có chi phí đúng bằng giá trị ở vế phải. Bất đẳng thức cung cấp một cận dưới. Để chứng minh tối ưu, cần thêm một thuật toán đạt cận trên tương ứng.

## 14. Chọn mô hình đối thủ trong ứng dụng

Không có một mô hình đối thủ duy nhất phù hợp với mọi hệ thống.

### 14.1. Dữ liệu do người dùng gửi trước khi xử lý

Nếu người dùng gửi toàn bộ tệp rồi hệ thống mới chạy thuật toán, mô hình đối thủ không thích nghi thường là điểm bắt đầu hợp lý. Người gửi có thể biết thuật toán nhưng chưa biết các lựa chọn ngẫu nhiên nội bộ chưa được công khai.

Nếu người gửi có thể gửi nhiều yêu cầu và quan sát phản hồi sau mỗi yêu cầu, mô hình thích nghi có thể phù hợp hơn.

### 14.2. Dịch vụ trực tuyến

Với dịch vụ nhận yêu cầu liên tục, đối thủ có thể quan sát thời gian phản hồi, trạng thái công khai hoặc quyết định đã tiết lộ rồi chọn yêu cầu tiếp theo.

Một phân tích dựa trên chuỗi yêu cầu được cố định từ đầu có thể không đủ. Cần xác định đối thủ được quan sát những gì, có thể gửi yêu cầu nào và có giới hạn tốc độ hay không.

### 14.3. Hệ thống băm

Một hàm băm ngẫu nhiên có thể phân phối khóa tốt nếu khóa được chọn trước khi đối thủ biết hàm băm cụ thể. Nếu đối thủ biết hàm băm đã chọn rồi mới tạo khóa, họ có thể tìm các khóa cùng băm vào một ô.

Vì vậy, cần phân biệt:

- Khóa được cam kết trước khi chọn hàm băm.
- Hàm băm được chọn bí mật sau khi khóa đã cố định.
- Đối thủ quan sát hàm băm rồi mới chọn khóa.
- Đối thủ có thể gửi khóa dần và quan sát độ dài chuỗi va chạm.

Các mô hình này có thể dẫn đến bảo đảm khác nhau. Việc chọn ngẫu nhiên hàm băm không tự động bảo vệ trước đối thủ biết trước hàm băm cụ thể.

### 14.4. Hệ thống có bước xáo trộn dữ liệu

Nếu hệ thống xáo trộn dữ liệu bằng một bộ sinh số ngẫu nhiên đáng tin cậy trước khi xử lý, mô hình thứ tự ngẫu nhiên có thể thích hợp.

Nếu đối thủ có thể dự đoán hạt giống hoặc kiểm soát thuật toán xáo trộn, giả định hoán vị đều có thể không còn đúng.

## 15. Bảng tổng hợp các mô hình

| Mô hình | Ai chọn đầu vào? | Ngẫu nhiên xuất hiện khi nào? | Đại lượng thường phân tích |
|---|---|---|---|
| Trường hợp xấu nhất tất định | Đối thủ chọn đầu vào khó nhất | Không có | \(\max_x C(A,x)\) |
| Trung bình theo đầu vào | Đầu vào theo phân phối \(D\) | Trước khi chạy | \(E_{x\sim D}[C(A,x)]\) |
| Ngẫu nhiên hóa, đối thủ không thích nghi | Đối thủ cam kết \(x\) trước | Thuật toán tung đồng xu sau đó | \(\max_x E_r[C(A,x,r)]\) |
| Thứ tự ngẫu nhiên | Tập dữ liệu được cố định, thứ tự được xáo | Sau khi tập được chọn, trước khi xử lý | \(E_\pi[C(A,\pi(S))]\) |
| Đối thủ thích nghi | Chọn yêu cầu dựa trên lịch sử quan sát | Trong quá trình chạy | Kỳ vọng theo chiến lược đối thủ và đồng xu |
| Đối thủ biết trước hạt giống | Chọn đầu vào sau khi biết toàn bộ ngẫu nhiên | Hạt giống được tiết lộ trước | Cận mạnh hơn, phụ thuộc mô hình tiết lộ |

Các biểu thức trong bảng là dạng khái quát. Với thuật toán trực tuyến hoặc đối thủ thích nghi, cần mô hình hóa chiến lược và lịch sử chính xác hơn thay vì dùng một biến đầu vào tĩnh.

## 16. Những lỗi thường gặp

- **Không nói rõ ai chọn đầu vào.** Cần xác định đầu vào cố định, ngẫu nhiên hay do đối thủ chọn.
- **Nhầm đầu vào ngẫu nhiên với thuật toán ngẫu nhiên.** Một bên lấy mẫu dữ liệu; bên kia lấy mẫu quyết định nội bộ.
- **Lấy kỳ vọng rồi lấy cực đại sai thứ tự.** Bảo đảm thường gặp là cực đại theo đầu vào của kỳ vọng theo đồng xu, không phải kỳ vọng của đầu vào đã được chọn sau khi biết đồng xu.
- **Cho rằng đối thủ không thích nghi không biết thuật toán.** Đối thủ có thể biết thuật toán và phân phối ngẫu nhiên, chỉ không được thấy kết quả cụ thể trước khi cam kết đầu vào.
- **Gọi mọi đối thủ thích nghi là biết toàn bộ hạt giống.** Đối thủ trực tuyến thường chỉ thấy lịch sử đã tiết lộ, không thấy các đồng xu tương lai.
- **Dùng mô hình hoán vị đều cho dữ liệu có thứ tự thiên lệch.** Phải có cơ sở cho giả định xáo trộn đều.
- **Bỏ qua chi phí xáo trộn.** Nếu hệ thống tự xáo trộn, bước đó cũng tiêu tốn thời gian và bộ nhớ.
- **Dùng kỳ vọng để khẳng định mọi lần chạy đều nhanh.** Kỳ vọng không phải cận xấu nhất cho từng lần chạy.
- **Áp dụng Yao mà không chọn phân phối cụ thể.** Cần chỉ rõ phân phối khó và chứng minh cận cho mọi thuật toán tất định.
- **Chỉ phân tích một thuật toán tất định khi dùng Yao.** Bước cốt lõi là cận đúng với mọi thuật toán tất định hợp lệ.
- **Nhầm cận dưới Yao với cận trên của thuật toán ngẫu nhiên.** Yao cho cận dưới; cần phân tích thuật toán cụ thể để có cận trên.
- **Bỏ qua thông tin đối thủ quan sát được.** Trong hệ thống tương tác, cần mô tả chính xác lịch sử công khai.
- **Giả định hạt giống ngẫu nhiên luôn bí mật.** Nếu đối thủ biết hoặc dự đoán được hạt giống, bảo đảm có thể thay đổi.

## 17. Bài tập tự kiểm tra

### Bài 1: Chọn đầu vào trước đồng xu

Một thuật toán ngẫu nhiên nhận một mảng hoàn chỉnh. Người dùng phải gửi mảng trước khi thuật toán chọn pivot. Mô hình đối thủ nào phù hợp?

**Lời giải.** Đối thủ không thích nghi: mảng được cam kết trước khi thuật toán sinh lựa chọn pivot. Có thể phân tích \(\max_x E_r[C(A,x,r)]\).

### Bài 2: Chọn yêu cầu theo phản hồi

Một dịch vụ nhận yêu cầu từng bước. Người gửi quan sát phản hồi của yêu cầu trước rồi chọn yêu cầu tiếp theo. Đây là mô hình nào?

**Lời giải.** Đối thủ thích nghi theo lịch sử quan sát được. Chuỗi yêu cầu phụ thuộc vào phản hồi và hành vi đã tiết lộ.

### Bài 3: Phân tích đầu vào ngẫu nhiên

Một thuật toán tất định xử lý một hoán vị đều của tập khóa cố định. Kỳ vọng được lấy theo nguồn ngẫu nhiên nào?

**Lời giải.** Kỳ vọng được lấy theo thứ tự đầu vào ngẫu nhiên. Thuật toán không cần có đồng xu nội bộ.

### Bài 4: Phân tích Quicksort ngẫu nhiên

Đầu vào được cố định, pivot được chọn đều trong mỗi đoạn. Chi phí nào thể hiện bảo đảm kỳ vọng xấu nhất theo đầu vào?

**Lời giải.**

\[
\max_x E_r[C(A,x,r)].
\]

Với Quicksort chọn pivot đều, kỳ vọng số phép so sánh là \(O(n\log n)\) cho mọi đầu vào cố định có khóa phân biệt.

### Bài 5: Cận dưới Yao

Muốn dùng Yao chứng minh mọi thuật toán ngẫu nhiên có chi phí kỳ vọng ít nhất \(L\), cần chứng minh điều gì?

**Lời giải.** Tìm một phân phối \(\mu\) trên đầu vào sao cho mọi thuật toán tất định hợp lệ đều có chi phí kỳ vọng ít nhất \(L\) dưới \(\mu\). Khi đó thuật toán ngẫu nhiên cũng có chi phí xấu nhất theo đầu vào ít nhất \(L\).

### Bài 6: Biết hạt giống

Một đối thủ biết toàn bộ hạt giống của thuật toán trước khi chọn đầu vào. Có thể dùng trực tiếp bảo đảm đối thủ không thích nghi không?

**Lời giải.** Không. Đối thủ đã biết kết quả ngẫu nhiên cụ thể và có thể chọn đầu vào để khai thác nó. Đây là mô hình mạnh hơn giả định đối thủ không thích nghi thông thường.

### Bài 7: Chi phí xáo trộn

Một thuật toán có chi phí \(O(n\log n)\) khi đầu vào là hoán vị ngẫu nhiên, nhưng hệ thống phải tự xáo trộn mảng trước khi chạy. Tổng chi phí nên được mô tả thế nào?

**Lời giải.** Cần cộng chi phí xáo trộn với chi phí thuật toán:

\[
T_{\mathrm{total}}=T_{\mathrm{shuffle}}+T_{\mathrm{algorithm}}.
\]

Nếu xáo trộn tốn \(O(n)\), tổng vẫn là \(O(n\log n)\), nhưng bước xáo trộn không được xem là miễn phí.

### Bài 8: Phân tích trung bình và cận xấu nhất

Một thuật toán có chi phí kỳ vọng \(O(n)\) dưới phân phối đầu vào đều. Có thể kết luận chi phí xấu nhất là \(O(n)\) không?

**Lời giải.** Không. Một số đầu vào có thể có chi phí lớn hơn nhiều. Kết quả chỉ áp dụng cho kỳ vọng theo phân phối đã nêu.

## 18. Quy trình chọn mô hình trước khi chứng minh

Trước khi viết một phân tích xác suất, hãy trả lời lần lượt:

1. Tập đầu vào hợp lệ là gì?
2. Ai kiểm soát nội dung đầu vào?
3. Đầu vào được chọn một lần hay được tạo dần theo yêu cầu?
4. Đầu vào có phân phối xác suất không? Nếu có, phân phối nào?
5. Thuật toán có dùng ngẫu nhiên nội bộ không?
6. Các lựa chọn ngẫu nhiên được giữ bí mật hay được tiết lộ?
7. Đối thủ biết thuật toán, biết phân phối hay biết cả hạt giống?
8. Đối thủ có thể quan sát lịch sử và thay đổi yêu cầu tiếp theo không?
9. Chi phí cần giới hạn là kỳ vọng, trường hợp xấu nhất hay cận với xác suất cao?
10. Nếu dùng Yao, phân phối khó nào sẽ được dùng để chặn mọi thuật toán tất định?

Một chứng minh chỉ có ý nghĩa trong mô hình đã xác định. Thay đổi thứ tự chọn đầu vào và chọn ngẫu nhiên có thể thay đổi hoàn toàn tập chiến lược mà đối thủ được phép sử dụng.

## 19. Kết luận

Phân tích xác suất của thuật toán phụ thuộc vào nguồn ngẫu nhiên và thứ tự các quyết định. Với đầu vào ngẫu nhiên, ta lấy kỳ vọng theo phân phối dữ liệu. Với thuật toán ngẫu nhiên và đầu vào cố định, ta lấy kỳ vọng theo các lựa chọn nội bộ rồi xét đầu vào xấu nhất. Với đối thủ không thích nghi, đầu vào được cam kết trước khi biết kết quả ngẫu nhiên. Với đối thủ thích nghi, yêu cầu tiếp theo có thể phụ thuộc vào lịch sử đã quan sát.

Mô hình thứ tự ngẫu nhiên giả định tập dữ liệu được cố định nhưng thứ tự xuất hiện là ngẫu nhiên. Mô hình này khác với việc thuật toán tự chọn pivot, dù hai cách có thể tạo ra cùng một phân phối về cấu trúc phân hoạch trong một số thuật toán như Quicksort.

Nguyên lý Yao cung cấp một cách chứng minh cận dưới cho thuật toán ngẫu nhiên: tìm một phân phối đầu vào mà mọi thuật toán tất định đều có chi phí kỳ vọng lớn. Khi phân tích, hãy nêu rõ đối thủ được biết gì, chọn gì và vào thời điểm nào; đồng thời phân biệt kỳ vọng với bảo đảm cho từng lần chạy.
