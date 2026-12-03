# Kỳ vọng theo ngẫu nhiên nội tại với một đầu vào đã cố định

Một thuật toán ngẫu nhiên có thể thực hiện những bước khác nhau trong các lần chạy khác nhau, ngay cả khi đầu vào không thay đổi. Sự khác biệt đến từ các lựa chọn ngẫu nhiên bên trong thuật toán, chẳng hạn chọn pivot, lấy mẫu, chọn hàm băm hoặc quyết định thứ tự xử lý. Vì vậy, thời gian chạy không còn chỉ là hàm của đầu vào; nó còn phụ thuộc vào các bit ngẫu nhiên được sinh trong lần chạy.

Một cách bảo đảm thường dùng là xét **thời gian kỳ vọng theo ngẫu nhiên nội tại trên một đầu vào cố định**. Ta giữ nguyên đầu vào `x`, cho thuật toán chạy với các kết quả ngẫu nhiên có thể có, rồi lấy kỳ vọng thời gian chạy theo phân phối của những lựa chọn ngẫu nhiên đó. Cách phân tích này trả lời câu hỏi: với đầu vào cụ thể đã cho, trung bình qua các lần tung đồng xu nội bộ, thuật toán tốn bao nhiêu thời gian?

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích thời gian và bộ nhớ theo quy mô đầu vào, đồng thời phân biệt cận xấu nhất, trung bình, kỳ vọng và xác suất. Bài học này tập trung vào nguồn ngẫu nhiên bên trong thuật toán, cách định nghĩa kỳ vọng khi đầu vào đã cố định và cách phát biểu bảo đảm đúng phạm vi.

## 1. Cố định đầu vào, để ngẫu nhiên bên trong thay đổi

Gọi `A` là một thuật toán ngẫu nhiên, `x` là một đầu vào cụ thể và `R` là toàn bộ kết quả ngẫu nhiên mà thuật toán có thể sử dụng trong lần chạy. Thời gian chạy có thể viết:

\[
T_A(x,R)
\]

Khi giữ `x` cố định, đại lượng ngẫu nhiên duy nhất trong biểu thức là `R`. Thời gian kỳ vọng trên đầu vào `x` được định nghĩa:

\[
\mathbb{E}_R[T_A(x,R)]
 = \sum_r \Pr(R=r)\,T_A(x,r)
\]

Nếu `R` có miền liên tục, tổng được thay bằng tích phân. Trong các thuật toán thực tế, `R` có thể là chuỗi bit ngẫu nhiên, một dãy lựa chọn pivot hoặc các mẫu được lấy từ một bộ sinh số giả ngẫu nhiên.

Điểm quan trọng là đầu vào `x` không được lấy kỳ vọng trong biểu thức này. Ta không chọn ngẫu nhiên một đầu vào từ một phân phối; ta giữ nguyên một đầu vào và chỉ lấy trung bình theo các lựa chọn ngẫu nhiên nội tại.

## 2. Phát biểu một bảo đảm kỳ vọng trên mọi đầu vào cố định

Một bảo đảm thời gian kỳ vọng theo đầu vào cố định thường có dạng:

\[
\forall x\in I_n:\quad
\mathbb{E}_R[T_A(x,R)]\leq c\,f(n)
\]

Trong đó:

- `I_n` là tập mọi đầu vào hợp lệ có kích thước `n`.
- `R` là ngẫu nhiên nội tại của thuật toán, theo đúng phân phối mà thuật toán sử dụng.
- `c` là hằng số dương và không phụ thuộc vào đầu vào cụ thể.
- `f(n)` mô tả tốc độ tăng của thời gian kỳ vọng.

Vì bất đẳng thức đúng với mọi đầu vào `x` có kích thước `n`, đây cũng là một bảo đảm cho thời gian kỳ vọng trong trường hợp xấu nhất theo đầu vào:

\[
\max_{x\in I_n}\mathbb{E}_R[T_A(x,R)] = O(f(n))
\]

Ta thường gọi đây là **worst-case expected time**: lấy kỳ vọng theo ngẫu nhiên nội tại trước, sau đó xét đầu vào làm kỳ vọng lớn nhất.

Nếu chỉ chứng minh được kỳ vọng nhỏ cho một đầu vào cụ thể hoặc cho một số loại đầu vào, không thể tự động kết luận bảo đảm đúng cho mọi đầu vào cùng kích thước. Phạm vi của lượng từ “với mọi `x`” là một phần thiết yếu của phát biểu.

## 3. Phân biệt với trường hợp trung bình theo phân phối đầu vào

Có hai nguồn ngẫu nhiên khác nhau thường bị gộp làm một:

1. **Ngẫu nhiên nội tại:** thuật toán tự tung đồng xu hoặc sinh số ngẫu nhiên khi chạy.
2. **Ngẫu nhiên của đầu vào:** đầu vào được chọn theo một phân phối xác suất `D`.

Nếu đầu vào cũng là biến ngẫu nhiên `X`, thời gian trung bình trên đầu vào và ngẫu nhiên nội tại là:

\[
\mathbb{E}_{X\sim D, R}[T_A(X,R)]
 = \mathbb{E}_{X\sim D}\left[
     \mathbb{E}_R[T_A(X,R)\mid X]
   \right]
\]

Trong biểu thức này, ta lấy kỳ vọng theo cả hai nguồn ngẫu nhiên. Ngược lại, với đầu vào cố định `x`, chỉ có kỳ vọng bên trong:

\[
\mathbb{E}_R[T_A(x,R)]
\]

| Cách phân tích | Điều được giữ cố định | Điều được lấy kỳ vọng |
|---|---|---|
| Kỳ vọng theo ngẫu nhiên nội tại trên `x` | Đầu vào `x` | Các lựa chọn ngẫu nhiên của thuật toán `R` |
| Average-case theo phân phối `D` với thuật toán tất định | Phân phối `D` | Đầu vào `X` |
| Kỳ vọng trên cả đầu vào và thuật toán ngẫu nhiên | Không cố định đầu vào cụ thể | Cả `X` và `R` |

Một thuật toán có thể có thời gian kỳ vọng nhỏ với mọi đầu vào cố định, nên không cần giả định dữ liệu đầu vào “ngẫu nhiên”. Đây là điểm mạnh của bảo đảm kỳ vọng theo ngẫu nhiên nội tại.

## 4. Ví dụ: randomized quicksort

Quicksort chọn một phần tử pivot, phân hoạch các phần tử thành hai phía rồi sắp xếp đệ quy. Nếu luôn chọn phần tử đầu tiên làm pivot, đầu vào đã có thứ tự có thể khiến các lần phân hoạch rất lệch và thời gian chạy đạt `Θ(n²)`.

Randomized quicksort chọn pivot ngẫu nhiên đều trong đoạn đang xét. Ta sẽ chứng minh rằng với bất kỳ đầu vào cố định gồm `n` khóa phân biệt, số phép so sánh kỳ vọng là `Θ(n log n)`.

### Biến chỉ báo cho một cặp phần tử

Sắp các khóa theo thứ tự tăng dần và gọi chúng là `z_1, z_2, ..., z_n`. Với mỗi cặp `i < j`, đặt biến chỉ báo:

\[
X_{ij}=\begin{cases}
1 & \text{nếu } z_i \text{ và } z_j \text{ được so sánh}\\
0 & \text{nếu không}
\end{cases}
\]

Hai khóa `z_i` và `z_j` được so sánh khi và chỉ khi phần tử được chọn làm pivot đầu tiên trong đoạn khóa từ `z_i` đến `z_j` là một trong hai đầu mút `z_i` hoặc `z_j`. Nếu một khóa nằm giữa được chọn trước, hai đầu mút bị tách sang hai nhánh và không còn được so sánh với nhau.

Trong đoạn có `j-i+1` khóa, mỗi khóa có xác suất như nhau được chọn đầu tiên. Có hai lựa chọn làm cặp được so sánh, nên:

\[
\Pr(X_{ij}=1)=\frac{2}{j-i+1}
\]

### Cộng kỳ vọng của mọi cặp

Gọi `C` là tổng số phép so sánh. Ta có:

\[
C=\sum_{1\leq i<j\leq n}X_{ij}
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[C]
 =\sum_{1\leq i<j\leq n}\mathbb{E}[X_{ij}]
 =\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}
\]

Rút gọn theo khoảng cách `d=j-i`:

\[
\mathbb{E}[C]
 =2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
 =2(n+1)H_n-4n
\]

Trong đó `H_n=1+1/2+...+1/n` là số điều hòa và `H_n=Θ(log n)`. Do đó:

\[
\mathbb{E}[C]=\Theta(n\log n)
\]

Kết quả này đúng với mọi thứ tự đầu vào cố định gồm các khóa phân biệt, vì xác suất ở trên chỉ phụ thuộc thứ hạng của các khóa và cách chọn pivot ngẫu nhiên. Một số chuỗi lựa chọn pivot vẫn có thể tạo ra thời gian `Θ(n²)`, nhưng trung bình theo các lựa chọn ngẫu nhiên của thuật toán, số phép so sánh là `Θ(n log n)`.

## 5. Vì sao có thể lấy kỳ vọng từng phần rồi cộng?

Trong chứng minh quicksort, các biến chỉ báo `X_ij` không nhất thiết độc lập. Tuy nhiên, để tính kỳ vọng của tổng, ta chỉ cần tính tuyến tính của kỳ vọng:

\[
\mathbb{E}\left[\sum_i X_i\right]
 =\sum_i\mathbb{E}[X_i]
\]

Tính chất này đúng ngay cả khi các biến phụ thuộc nhau, miễn các kỳ vọng tồn tại. Vì thế, ta có thể tính xác suất từng cặp được so sánh rồi cộng lại mà không cần chứng minh các sự kiện độc lập.

Đây là một kỹ thuật phổ biến trong phân tích thuật toán ngẫu nhiên:

1. Chọn một đại lượng tổng cần phân tích, chẳng hạn số phép so sánh hoặc số lần va chạm.
2. Viết đại lượng đó thành tổng các biến chỉ báo.
3. Tính xác suất mỗi biến chỉ báo bằng `1` khi đầu vào cố định.
4. Cộng các kỳ vọng để thu được kỳ vọng của tổng.

## 6. Kỳ vọng không có nghĩa mọi lần chạy đều nhanh

Một cận kỳ vọng mô tả trung bình có trọng số của các kết quả ngẫu nhiên. Nó không khẳng định rằng mọi lần chạy đều có chi phí dưới cận đó.

Ví dụ, randomized quicksort có thể gặp chuỗi pivot liên tục rất xấu và chạy trong `Θ(n²)`. Cận kỳ vọng `Θ(n log n)` vẫn đúng vì những chuỗi lựa chọn này có xác suất đủ nhỏ để không làm kỳ vọng tăng lên bậc hai.

Kỳ vọng cũng không tự cho biết xác suất vượt một ngưỡng cụ thể. Với biến ngẫu nhiên không âm `T`, bất đẳng thức Markov cho:

\[
\Pr(T\geq k\mathbb{E}[T])\leq\frac{1}{k}
\qquad (k>0)
\]

Đây là một cận tổng quát nhưng có thể khá lỏng. Muốn chứng minh thuật toán hoàn tất trong `O(f(n))` với xác suất rất cao, thường cần phân tích đuôi mạnh hơn, chẳng hạn bất đẳng thức Chernoff hoặc một lập luận riêng về phân phối thời gian.

Vì vậy, cần phân biệt:

- **Thời gian kỳ vọng:** trung bình theo các kết quả ngẫu nhiên.
- **Bảo đảm với xác suất cao:** xác suất thời gian vượt ngưỡng là rất nhỏ.
- **Cận xấu nhất theo mọi kết quả ngẫu nhiên:** giới hạn áp dụng cho cả chuỗi bit ngẫu nhiên bất lợi nhất.

Ba phát biểu này cung cấp những mức bảo đảm khác nhau.

## 7. Las Vegas và Monte Carlo

Hai nhóm thuật toán ngẫu nhiên thường được phân biệt theo cách xử lý tính đúng đắn.

**Thuật toán Las Vegas** luôn trả về kết quả đúng, nhưng thời gian chạy có thể phụ thuộc vào các lựa chọn ngẫu nhiên. Randomized quicksort là ví dụ: cách chọn pivot thay đổi thời gian, nhưng thuật toán vẫn sắp xếp đúng. Ta thường phân tích thời gian kỳ vọng trên mỗi đầu vào cố định.

**Thuật toán Monte Carlo** có thời gian chạy được giới hạn theo thiết kế, nhưng có thể trả lời sai với một xác suất nhỏ. Ví dụ, một phép kiểm tra tính nguyên tố ngẫu nhiên có thể kết luận “có khả năng nguyên tố” với xác suất sai được chặn. Với loại thuật toán này, cần nêu riêng cận thời gian và xác suất sai.

Kỳ vọng thời gian và xác suất đúng là hai thuộc tính khác nhau. Một thuật toán Las Vegas có thể luôn đúng nhưng có thời gian kỳ vọng cần phân tích; một thuật toán Monte Carlo có thể chạy trong thời gian giới hạn nhưng cần định lượng xác suất sai. Không nên dùng một cận kỳ vọng để thay cho bảo đảm đúng hoặc bảo đảm xác suất.

## 8. Mô hình đối thủ và giả định đầu vào cố định

Phát biểu kỳ vọng theo ngẫu nhiên nội tại trên đầu vào cố định giả định đầu vào `x` được xác định độc lập với các lựa chọn ngẫu nhiên trong lần chạy. Đây thường được gọi là mô hình đối thủ không quan sát được ngẫu nhiên (oblivious adversary) trong các phân tích liên quan.

Nếu một đối thủ có thể quan sát các lựa chọn ngẫu nhiên rồi mới quyết định phần đầu vào tiếp theo, đầu vào không còn cố định độc lập với `R`. Khi đó, bảo đảm đã chứng minh cho đầu vào cố định có thể không còn áp dụng. Đây là điểm quan trọng với thuật toán trực tuyến, giao thức tương tác hoặc cấu trúc dữ liệu phục vụ các truy vấn được chọn thích nghi.

Với thuật toán xử lý một đầu vào hoàn chỉnh như randomized quicksort, ta thường giả định mảng được cung cấp trước khi thuật toán chọn pivot. Trong bối cảnh này, phân tích theo đầu vào cố định là phù hợp.

## 9. Cách trình bày một bảo đảm kỳ vọng cho rõ ràng

Khi viết kết quả phân tích, nên nêu đủ các thành phần:

1. **Thuật toán:** thuật toán ngẫu nhiên nào và ngẫu nhiên được dùng ở bước nào?
2. **Đầu vào:** đầu vào cố định `x` hay được lấy từ phân phối `D`?
3. **Nguồn lấy kỳ vọng:** chỉ ngẫu nhiên nội tại `R`, chỉ đầu vào `X`, hay cả hai?
4. **Đại lượng:** thời gian, số phép so sánh, bộ nhớ, số lần thử hay một đại lượng khác?
5. **Phạm vi đầu vào:** một đầu vào cụ thể, mọi đầu vào kích thước `n`, hay chỉ một lớp đầu vào?
6. **Mức bảo đảm:** cận kỳ vọng, cận với xác suất cao hay cận xấu nhất trên mọi kết quả ngẫu nhiên?

Ví dụ, phát biểu chính xác cho randomized quicksort là: “Với mọi mảng cố định gồm `n` khóa phân biệt, nếu mỗi pivot được chọn đều và độc lập trong đoạn đang phân hoạch, số phép so sánh kỳ vọng theo các lựa chọn pivot là `Θ(n log n)`.” Phát biểu này chỉ rõ đầu vào, nguồn ngẫu nhiên và đại lượng được phân tích.

## 10. Những lỗi thường gặp

- **Nhầm kỳ vọng theo random bits với average-case theo input:** đầu vào cố định không cần có phân phối xác suất.
- **Không nêu thứ tự lấy kỳ vọng và cực đại:** worst-case expected time là `max_x E_R[T(x,R)]`, không phải một phát biểu mơ hồ về “trung bình của trường hợp xấu nhất”.
- **Cho rằng cận kỳ vọng áp dụng cho từng lần chạy:** một số kết quả ngẫu nhiên vẫn có thể tạo chi phí lớn.
- **Suy ra xác suất cao chỉ từ kỳ vọng:** muốn có bảo đảm đuôi cần thêm bất đẳng thức hoặc lập luận xác suất.
- **Bỏ qua mô hình đối thủ:** đầu vào thích nghi với các lựa chọn ngẫu nhiên có thể phá vỡ giả định đầu vào cố định.
- **Nhầm thời gian với tính đúng đắn:** Las Vegas luôn đúng nhưng thời gian ngẫu nhiên; Monte Carlo có thể sai với xác suất được chặn.
- **Không xác định phân phối của lựa chọn ngẫu nhiên:** kết quả kỳ vọng chỉ đúng với cách lấy mẫu hoặc chọn ngẫu nhiên đã nêu.

Khi phân tích một thuật toán ngẫu nhiên trên đầu vào cố định, hãy xem thời gian chạy là biến ngẫu nhiên theo các lựa chọn nội tại. Tính kỳ vọng trên nguồn ngẫu nhiên đó, rồi phát biểu rõ cận áp dụng cho một đầu vào hay cho mọi đầu vào cùng kích thước. Cách trình bày này tách bạch được bảo đảm kỳ vọng, average-case theo phân phối dữ liệu và bảo đảm xác suất cao, từ đó giúp đánh giá đúng mức độ tin cậy của kết quả phân tích.
