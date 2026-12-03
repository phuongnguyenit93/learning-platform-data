# Phân biệt thuật toán ngẫu nhiên với phân tích đầu vào ngẫu nhiên

Khi một thuật toán có thời gian chạy kỳ vọng \(O(n\log n)\), cần xác định xác suất được lấy theo đâu. Có thể thuật toán là xác định nhưng đầu vào được giả sử chọn ngẫu nhiên; cũng có thể đầu vào được cố định, còn chính thuật toán tung đồng xu hoặc chọn ngẫu nhiên để quyết định cách thực hiện.

Hai mô hình này trả lời hai câu hỏi khác nhau. **Phân tích trường hợp trung bình** (*average-case analysis*) lấy trung bình theo một phân bố đầu vào. **Thuật toán ngẫu nhiên** (*randomized algorithm*) sử dụng các bit ngẫu nhiên trong quá trình chạy; ta có thể phân tích thời gian hoặc xác suất sai của nó trên một đầu vào đã cố định. Phân biệt đúng nguồn ngẫu nhiên giúp phát biểu bảo đảm chính xác và hiểu được thuật toán có chịu được đầu vào bất lợi hay không.

## 1. Hai nguồn ngẫu nhiên khác nhau

Gọi \(x\) là đầu vào và \(R\) là chuỗi bit ngẫu nhiên mà thuật toán sử dụng. Thời gian chạy có thể viết:

\[
T(x,R).
\]

Với một đầu vào \(x\) cố định, thời gian kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán là:

\[
\boxed{\mathbb{E}_{R}[T(x,R)]}.
\]

Đây là đại lượng thường dùng để phân tích thuật toán ngẫu nhiên. Đầu vào không cần ngẫu nhiên; ta giữ nguyên \(x\) và lấy trung bình qua các lần chạy với những chuỗi bit ngẫu nhiên khác nhau.

Ngược lại, với một thuật toán xác định \(A\) và một phân bố đầu vào \(D\), thời gian kỳ vọng theo đầu vào là:

\[
\boxed{\mathbb{E}_{X\sim D}[T_A(X)]}.
\]

Ở đây thuật toán không sử dụng ngẫu nhiên. Biến ngẫu nhiên là đầu vào \(X\), được lấy theo phân bố \(D\).

Nếu cả đầu vào và thuật toán đều ngẫu nhiên, ta có thể xét:

\[
\mathbb{E}_{X\sim D,\,R}[T(X,R)].
\]

Khi đó phải nêu rõ phân bố đầu vào, cách tạo bit ngẫu nhiên và quan hệ giữa hai nguồn này.

## 2. Average-case analysis: thuật toán xác định, đầu vào ngẫu nhiên

Trong phân tích trường hợp trung bình, ta chọn một phân bố \(D\) trên các đầu vào hợp lệ rồi tính thời gian kỳ vọng của thuật toán xác định:

\[
\mathbb{E}_{X\sim D}[T_A(X)]
=\sum_x \Pr[X=x]\,T_A(x).
\]

Kết quả phụ thuộc trực tiếp vào phân bố \(D\). Nếu đổi phân bố đầu vào, thời gian trung bình có thể đổi theo.

Ví dụ, một thuật toán tìm kiếm tuyến tính trên mảng có thể tìm thấy phần tử ở vị trí đầu rất nhanh và phải duyệt gần hết mảng trong nhiều trường hợp khác. Nếu truy vấn luôn tìm phần tử đầu tiên, thời gian trung bình khác với trường hợp truy vấn chọn đều một vị trí trong mảng.

Với thuật toán sắp xếp xác định, một đầu vào đã sắp xếp có thể tạo ra hành vi rất khác đầu vào đảo ngược. Nói “thời gian trung bình của thuật toán là \(O(n\log n)\)” mà không nói cách chọn đầu vào là chưa đủ thông tin.

## 3. Randomized algorithm: đầu vào cố định, thuật toán ngẫu nhiên

Một thuật toán ngẫu nhiên sử dụng lựa chọn ngẫu nhiên trong khi chạy. Các lựa chọn có thể ảnh hưởng đến:

- Cấu trúc các bước xử lý.
- Thứ tự duyệt dữ liệu.
- Phần tử đại diện hoặc pivot được chọn.
- Khả năng thuật toán trả về kết quả sai trong một số lần chạy.

Để phân tích thời gian kỳ vọng trên đầu vào cố định \(x\), ta xét:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Đầu vào có thể được chọn bởi người dùng hoặc đối thủ trước khi thuật toán tạo bit ngẫu nhiên. Nếu cận kỳ vọng đúng với mọi \(x\), thuật toán có bảo đảm trên từng đầu vào cố định theo mô hình ngẫu nhiên đã chọn.

Điều đó khác với việc giả định đầu vào thuận lợi hoặc ngẫu nhiên. Một thuật toán ngẫu nhiên tốt có thể dùng ngẫu nhiên để tránh hành vi xấu trên một đầu vào được sắp đặt trước.

## 4. Ví dụ: Quick Sort xác định và Quick Sort ngẫu nhiên

Quick Sort chọn một pivot, phân hoạch mảng thành các phần tử nhỏ hơn và lớn hơn pivot, rồi đệ quy sắp xếp hai phần. Thời gian chạy phụ thuộc mạnh vào cách chọn pivot.

### Quick Sort với quy tắc pivot xác định

Giả sử luôn chọn phần tử đầu tiên làm pivot. Nếu đầu vào đã tăng dần hoặc giảm dần và các khóa phân biệt, pivot có thể liên tục là phần tử nhỏ nhất hoặc lớn nhất. Phân hoạch tạo hai phần có kích thước \(0\) và \(n-1\).

Truy hồi thời gian khi đó là:

\[
T(n)=T(n-1)+\Theta(n),
\]

nên:

\[
T(n)\in\Theta(n^2).
\]

Nếu phân tích trường hợp trung bình, ta có thể giả sử đầu vào là một hoán vị ngẫu nhiên đều. Với giả thiết đó, vị trí của pivot có thể được xem như phân bố đều theo hạng. Đây là xác suất trên đầu vào.

### Randomized Quick Sort

Randomized Quick Sort chọn pivot bằng cách lấy ngẫu nhiên một chỉ số trong đoạn hiện tại. Với một mảng đã cố định, mỗi lần chạy có thể chọn pivot khác nhau.

Với \(n\) khóa phân biệt, xác suất hai khóa có hạng \(i<j\) được so sánh trong thuật toán là:

\[
\Pr[\text{khóa }i\text{ và }j\text{ được so sánh}]
=\frac{2}{j-i+1}.
\]

Hai khóa được so sánh khi một trong hai được chọn làm pivot đầu tiên trong đoạn hạng từ \(i\) đến \(j\). Nếu một khóa khác trong đoạn được chọn trước, hai khóa này rơi vào hai phân đoạn khác nhau và không bao giờ được so sánh với nhau.

Gọi \(C\) là tổng số phép so sánh. Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{1\le i<j\le n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n\\
&\in\Theta(n\log n),
\end{aligned}
\]

trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
=\Theta(\log n)
\]

là số điều hòa thứ \(n\).

Kết quả này đúng cho một thứ tự đầu vào cố định gồm các khóa phân biệt, khi mỗi pivot được chọn đều và độc lập theo quy tắc của thuật toán. Vì thế, Randomized Quick Sort có số phép so sánh kỳ vọng \(O(n\log n)\) trên từng đầu vào cố định, không cần giả sử đầu vào được xáo trộn ngẫu nhiên.

Tuy nhiên, cận xấu nhất theo chuỗi lựa chọn pivot vẫn là:

\[
T_{\mathrm{worst}}(n)\in\Theta(n^2).
\]

Ngẫu nhiên hóa cải thiện bảo đảm kỳ vọng theo lựa chọn của thuật toán; nó không xóa bỏ mọi chuỗi lựa chọn có thể tạo phân hoạch lệch.

## 5. Hai phát biểu có vẻ giống nhau nhưng khác lượng từ

Hãy so sánh:

**Trường hợp trung bình của thuật toán xác định:**

\[
\mathbb{E}_{X\sim D}[T_A(X)]\in O(n\log n).
\]

Phát biểu này nói rằng đầu vào được lấy theo phân bố \(D\), còn thuật toán \(A\) là xác định.

**Thời gian kỳ vọng của thuật toán ngẫu nhiên:**

\[
\forall x,\quad
\mathbb{E}_{R}[T_A(x,R)]\in O(n\log n).
\]

Phát biểu này nói rằng với mọi đầu vào cố định \(x\), thời gian trung bình qua các lựa chọn ngẫu nhiên của thuật toán được chặn bởi \(O(n\log n)\).

Khác biệt nằm ở lượng từ và biến được lấy kỳ vọng. Kết quả đầu tiên có thể không đúng nếu phân bố đầu vào thay đổi. Kết quả thứ hai không yêu cầu phân bố đầu vào, miễn là cận được chứng minh đồng đều cho mọi đầu vào hợp lệ.

## 6. Hai loại thuật toán ngẫu nhiên: Las Vegas và Monte Carlo

Thuật toán ngẫu nhiên thường được chia thành hai nhóm theo cách sử dụng ngẫu nhiên và yêu cầu đúng đắn.

### Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng, nhưng thời gian chạy phụ thuộc vào các lựa chọn ngẫu nhiên.

Ví dụ, Randomized Quick Sort luôn sắp xếp đúng nếu cài đặt phân hoạch đúng. Pivot ngẫu nhiên chỉ ảnh hưởng số phép so sánh và thời gian chạy, không ảnh hưởng thứ tự kết quả cuối cùng.

Các bảo đảm thường gặp:

- Kết quả luôn đúng.
- Thời gian kỳ vọng được phân tích theo bit ngẫu nhiên.
- Có thể tồn tại một lần chạy chậm, dù thời gian kỳ vọng nhỏ.

### Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được giới hạn hoặc kiểm soát tốt, nhưng có thể trả lời sai với xác suất nhỏ.

Ví dụ, một phép kiểm tra tính nguyên tố ngẫu nhiên có thể trả lời “hợp số” khi tìm được bằng chứng phù hợp, hoặc trả lời “có vẻ nguyên tố” với xác suất sai được chặn bởi tham số thuật toán. Tùy thuật toán, lỗi có thể chỉ xảy ra theo một hướng hoặc theo cả hai hướng.

Các bảo đảm thường gặp:

- Thời gian chạy có cận xác định hoặc cận kỳ vọng.
- Xác suất trả lời sai không vượt quá \(\varepsilon\).
- Có thể giảm xác suất sai bằng cách lặp lại độc lập và kết hợp kết quả.

Không nên đánh đồng xác suất sai của Monte Carlo với thời gian chạy kỳ vọng của Las Vegas. Một đại lượng đo độ tin cậy, đại lượng kia đo chi phí tính toán.

## 7. Khuếch đại độ tin cậy bằng lặp lại

Giả sử một thuật toán Monte Carlo có xác suất sai không quá \(1/3\) trên mỗi lần chạy. Nếu các lần chạy độc lập và ta có cách kết hợp kết quả phù hợp, có thể giảm xác suất sai.

Ví dụ, với bài toán có một đáp án đúng duy nhất và mỗi lần chạy trả lời đúng với xác suất ít nhất \(2/3\), chạy độc lập \(r\) lần rồi lấy đa số. Bất đẳng thức Chernoff cho thấy xác suất đa số sai giảm theo hàm mũ theo \(r\):

\[
\Pr[\text{đa số sai}]\le e^{-\Omega(r)}.
\]

Do đó, để xác suất sai không vượt quá \(\varepsilon\), có thể cần:

\[
r=O(\log(1/\varepsilon))
\]

lần chạy độc lập.

Phép khuếch đại chỉ hợp lệ khi giả thiết độc lập và cách kết hợp kết quả được đáp ứng. Nếu các lần chạy dùng chung trạng thái ngẫu nhiên hoặc lỗi có tương quan, không thể tự động áp dụng cận này.

## 8. Vai trò của đối thủ và thời điểm chọn đầu vào

Khi phân tích thuật toán ngẫu nhiên, cần xác định đối thủ có biết hoặc quan sát được các lựa chọn ngẫu nhiên hay không.

### Đối thủ không thích nghi

Đối thủ chọn đầu vào trước khi thuật toán tạo các bit ngẫu nhiên. Sau đó thuật toán dùng ngẫu nhiên để xử lý đầu vào đã cố định.

Nhiều phân tích chuẩn của Randomized Quick Sort và băm phổ quát dùng mô hình này. Cận kỳ vọng được chứng minh cho từng đầu vào cố định.

### Đối thủ thích nghi

Đối thủ có thể quan sát một phần hành vi ngẫu nhiên hoặc trạng thái công khai rồi chọn đầu vào hay yêu cầu tiếp theo dựa trên thông tin đó. Mô hình này mạnh hơn và có thể phá vỡ một số bảo đảm vốn đúng khi đầu vào được cố định từ trước.

Ví dụ, nếu hệ thống dùng một hàm băm ngẫu nhiên nhưng để lộ đủ thông tin về hàm đã chọn, người dùng có thể tìm các khóa gây va chạm rồi gửi chúng. Bảo đảm kỳ vọng cho tập khóa cố định độc lập với hàm băm không tự động bao phủ một tập khóa được tạo sau khi hàm băm bị quan sát.

Để đối phó, hệ thống có thể cần giữ bí mật hạt giống, thay đổi hàm băm theo phiên, giới hạn số truy vấn hoặc dùng một thiết kế có bảo đảm trước đối thủ thích nghi. Cần nêu rõ mô hình đối thủ trước khi khẳng định thuật toán có bảo đảm nào.

## 9. Cách viết đúng một kết quả kỳ vọng

Một kết quả phân tích tốt nên nói rõ:

1. Đầu vào được cố định hay được lấy từ phân bố nào?
2. Thuật toán có dùng bit ngẫu nhiên không?
3. Kỳ vọng lấy theo đầu vào, theo lựa chọn ngẫu nhiên của thuật toán hay cả hai?
4. Cận đúng với mọi đầu vào hay chỉ trung bình theo một phân bố?
5. Kết quả luôn đúng hay có xác suất sai?
6. Đối thủ chọn đầu vào trước hay sau khi quan sát lựa chọn ngẫu nhiên?
7. Cận thời gian là kỳ vọng, xấu nhất hay xác suất vượt ngưỡng?

Ví dụ về phát biểu đủ rõ:

> Với mọi mảng cố định gồm \(n\) khóa phân biệt, Randomized Quick Sort chọn pivot đều ngẫu nhiên trong mỗi đoạn đang xét. Kỳ vọng số phép so sánh theo các lựa chọn pivot là \(2(n+1)H_n-4n=\Theta(n\log n)\). Thuật toán luôn trả về thứ tự đúng, nhưng một chuỗi lựa chọn pivot bất lợi vẫn có thể dẫn đến \(\Theta(n^2)\) phép so sánh.

Phát biểu này chỉ rõ đầu vào cố định, nguồn ngẫu nhiên, đại lượng được kỳ vọng, tính đúng đắn và giới hạn xấu nhất.

## 10. Bảng so sánh

| Đặc điểm | Average-case analysis | Randomized algorithm |
|---|---|---|
| Nguồn ngẫu nhiên | Đầu vào theo phân bố \(D\) | Bit ngẫu nhiên của thuật toán |
| Thuật toán | Thường là xác định | Có sử dụng lựa chọn ngẫu nhiên |
| Đại lượng kỳ vọng | \(\mathbb{E}_{X\sim D}[T_A(X)]\) | \(\mathbb{E}_{R}[T_A(x,R)]\) với \(x\) cố định |
| Phụ thuộc phân bố đầu vào | Có | Không nhất thiết |
| Có thể xử lý đầu vào cố định bất lợi | Không được bảo đảm chỉ nhờ average-case | Có thể có cận kỳ vọng cho từng đầu vào |
| Ví dụ | Quick Sort xác định trên hoán vị đều | Randomized Quick Sort trên mảng cố định |

## 11. Những lỗi thường gặp

- **Nói thuật toán ngẫu nhiên có thời gian trung bình tốt mà không nêu nguồn ngẫu nhiên:** cần chỉ rõ kỳ vọng theo đầu vào hay theo bit ngẫu nhiên.
- **Dùng average-case để khẳng định mọi đầu vào đều nhanh:** kết quả trung bình chỉ đúng theo phân bố đã giả định.
- **Cho rằng randomized algorithm luôn nhanh trên mọi lần chạy:** một lần chạy vẫn có thể rơi vào chuỗi lựa chọn bất lợi.
- **Nhầm Las Vegas với Monte Carlo:** Las Vegas luôn đúng nhưng thời gian ngẫu nhiên; Monte Carlo có thể sai với xác suất bị chặn.
- **Quên giả thiết độc lập khi lặp lại:** không thể dùng cận khuếch đại nếu các lần chạy có tương quan không được kiểm soát.
- **Bỏ qua đối thủ thích nghi:** một cận cho đầu vào cố định không tự động bảo vệ trước đầu vào được chọn sau khi quan sát ngẫu nhiên.
- **Chỉ báo cáo kỳ vọng mà bỏ cận xấu nhất hoặc xác suất đuôi:** hệ thống nhạy với độ trễ có thể cần thêm các bảo đảm này.
- **Đồng nhất kỳ vọng thời gian với xác suất sai:** đây là hai đại lượng khác nhau và phải phân tích riêng.

Phân tích trường hợp trung bình lấy trung bình trên một phân bố đầu vào; thuật toán ngẫu nhiên lấy trung bình trên các lựa chọn ngẫu nhiên do thuật toán tạo ra. Một thuật toán ngẫu nhiên có thể có bảo đảm kỳ vọng trên từng đầu vào cố định, nhưng vẫn có lần chạy chậm hoặc xác suất sai tùy loại thuật toán. Nêu rõ biến ngẫu nhiên, mô hình đối thủ và loại bảo đảm là điều kiện để đọc đúng kết quả phân tích.
