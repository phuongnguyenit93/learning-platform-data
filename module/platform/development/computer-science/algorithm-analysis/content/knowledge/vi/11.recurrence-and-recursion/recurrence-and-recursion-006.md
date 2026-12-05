# Đệ quy và truy hồi

## Truy hồi cho nhánh xấu nhất và nhánh được chọn theo điều kiện

Khi một thuật toán đệ quy gặp điều kiện, chương trình có thể chỉ gọi tiếp một trong nhiều lời gọi đệ quy có thể có. Chẳng hạn, tìm kiếm nhị phân so sánh khóa cần tìm với phần tử giữa rồi chỉ đi sang nửa trái hoặc nửa phải. Đường đi thực tế được quyết định bởi dữ liệu đầu vào. Nếu muốn phân tích trường hợp xấu nhất, ta phải tìm đầu vào khiến đường đi được chọn có tổng chi phí lớn nhất.

Đây là điểm khác biệt giữa **truy hồi của một lần thực thi cụ thể** và **truy hồi mô tả trường hợp xấu nhất**. Một lần thực thi chỉ đi theo nhánh mà điều kiện chọn. Truy hồi xấu nhất lấy cực đại trên những nhánh thực sự có thể xảy ra với đầu vào hợp lệ. Nếu thuật toán thực hiện nhiều lời gọi đệ quy trong cùng một lần chạy, chi phí các lời gọi đó thường phải cộng lại; không được nhầm phép cộng này với phép lấy cực đại giữa các nhánh loại trừ nhau.

Bài học thuộc chương **Đệ quy và truy hồi** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Viết truy hồi cho đường thực thi được một điều kiện lựa chọn.
- Xây dựng truy hồi trường hợp xấu nhất bằng cách lấy cực đại trên các nhánh khả thi.
- Phân biệt nhánh loại trừ nhau với nhiều lời gọi đệ quy được thực hiện trong cùng lần chạy.
- Xác định điều kiện đầu, chi phí ngoài lời gọi đệ quy và miền đầu vào của truy hồi.
- Phân tích truy hồi có kích thước bài toán con khác nhau.
- Giải thích vì sao nhánh lớn nhất không phải lúc nào cũng khả thi hoặc lặp lại được.
- Áp dụng mô hình vào tìm kiếm nhị phân, cây tìm kiếm và Quicksort.
- Phân biệt cận xấu nhất với thời gian kỳ vọng khi nhánh được chọn phụ thuộc dữ liệu hoặc ngẫu nhiên.

## 1. Từ đường thực thi đến hệ thức truy hồi

Một hệ thức truy hồi mô tả chi phí của bài toán kích thước n thông qua chi phí của một hoặc nhiều bài toán nhỏ hơn. Dạng tổng quát có thể viết:

\[
T(n)=\text{chi phí ngoài lời gọi đệ quy}
+\text{chi phí các lời gọi con}
\]

Muốn lập truy hồi đúng, cần trả lời bốn câu hỏi:

1. Trạng thái nào được truyền sang lời gọi tiếp theo?
2. Kích thước bài toán con là bao nhiêu?
3. Có bao nhiêu lời gọi con thực sự được thực hiện trong một lần chạy?
4. Ngoài các lời gọi con, chương trình làm bao nhiêu công việc?

Ví dụ, một hàm giảm n đi 1 trong mỗi lời gọi:

    function descend(n):
        if n <= 0:
            return
        do_constant_work()
        descend(n - 1)

Nếu mỗi lời gọi ngoài trường hợp cơ sở tốn một lượng công việc hằng số, ta có:

\[
T(n)=T(n-1)+\Theta(1),\quad n>0
\]

với:

\[
T(0)=\Theta(1)
\]

Khai triển:

\[
T(n)=T(n-1)+c
\]

\[
=T(n-2)+2c
\]

\[
=\cdots=T(0)+nc
\]

Suy ra:

\[
T(n)=\Theta(n)
\]

Truy hồi phản ánh một đường đệ quy duy nhất: mỗi lời gọi tạo đúng một lời gọi tiếp theo.

### 1.1. Trạng thái có thể cần nhiều thông tin hơn n

Không phải lúc nào kích thước n cũng mô tả đầy đủ trạng thái. Một hàm có thể phụ thuộc vào đoạn mảng, vị trí hiện tại, số phần tử còn lại, ngân sách thao tác hoặc một thuộc tính của dữ liệu.

Có thể viết:

\[
T(n,x)
\]

trong đó n là kích thước và x là trạng thái bổ sung. Nếu điều kiện nhánh phụ thuộc x, hai đầu vào cùng kích thước n vẫn có thể chọn những lời gọi con khác nhau.

Ví dụ:

    function search(A, low, high, target):
        if low > high:
            return not_found

        mid = floor((low + high) / 2)

        if A[mid] == target:
            return mid
        if target < A[mid]:
            return search(A, low, mid - 1, target)
        else:
            return search(A, mid + 1, high, target)

Hai đầu vào có cùng độ dài đoạn tìm kiếm có thể đi sang trái hoặc phải. Kích thước đoạn mới gần bằng một nửa, nhưng trạng thái cụ thể và kết quả của phép so sánh quyết định nhánh.

Khi chỉ cần phân tích độ phức tạp theo n, ta thường loại bỏ chi tiết trạng thái bằng cách tìm cận lớn nhất trên mọi trạng thái hợp lệ có kích thước n.

## 2. Truy hồi cho nhánh được chọn theo điều kiện

Xét một hàm có hai nhánh, mỗi nhánh thực hiện đúng một lời gọi đệ quy:

    function solve(state):
        if base_case(state):
            return answer

        if condition(state):
            do_A()
            return solve(next_A(state))
        else:
            do_B()
            return solve(next_B(state))

Với một trạng thái cụ thể x, chỉ một trong hai nhánh được thực hiện. Chi phí của lần chạy đó có dạng:

\[
T(x)=
\begin{cases}
c_A(x)+T(x_A),&\text{nếu condition}(x)\text{ đúng}\\
c_B(x)+T(x_B),&\text{nếu condition}(x)\text{ sai}
\end{cases}
\]

Trong đó x_A và x_B là trạng thái được truyền cho lời gọi tiếp theo. Đây là mô tả theo đường thực thi thực tế, chưa phải truy hồi xấu nhất theo kích thước.

### 2.1. Điều kiện quyết định nhánh nào được chạy

Nếu điều kiện phụ thuộc dữ liệu, không thể giả định chương trình được quyền chọn nhánh đắt nhất ở mỗi lần chạy. Với một đầu vào cố định, giá trị điều kiện được xác định bởi trạng thái và chỉ một nhánh được thực hiện.

Ví dụ:

    if target < A[mid]:
        search_left()
    else:
        search_right()

Nếu target nhỏ hơn A[mid], chương trình đi trái. Nếu không, chương trình đi phải. Ta không cộng chi phí search_left và search_right trong một lần chạy.

Để tìm trường hợp xấu nhất, ta hỏi: trong tất cả đầu vào hợp lệ kích thước n, đầu vào nào tạo ra đường đi có chi phí lớn nhất?

### 2.2. Định nghĩa hàm xấu nhất theo đầu vào

Gọi \(\mathcal{I}_n\) là tập các đầu vào hợp lệ có kích thước n. Nếu T(x) là thời gian chạy trên đầu vào x, định nghĩa:

\[
W(n)=\max_{x\in\mathcal{I}_n}T(x)
\]

Đối với nhánh A, gọi \(\mathcal{I}_{n,A}\) là tập đầu vào kích thước n khiến điều kiện chọn A. Tương tự, \(\mathcal{I}_{n,B}\) là tập đầu vào khiến chương trình chọn B.

Khi cả hai tập đều không rỗng, truy hồi xấu nhất có dạng khái quát:

\[
\begin{aligned}
W(n)=\max\{&
\max_{x\in\mathcal{I}_{n,A}}
[c_A(x)+T(x_A)],\\
&
\max_{x\in\mathcal{I}_{n,B}}
[c_B(x)+T(x_B)]
\}
\end{aligned}
\]

Cách viết này giữ lại quan hệ giữa điều kiện, kích thước bài toán con và trạng thái tiếp theo. Trong nhiều bài toán, ta có thể chặn chi phí và kích thước bài toán con bằng các hàm chỉ phụ thuộc n để thu được truy hồi đơn giản hơn.

Nếu một nhánh không thể xảy ra với bất kỳ đầu vào hợp lệ nào ở kích thước n, nhánh đó không được đưa vào phép lấy cực đại chính xác.

### 2.3. Dạng rút gọn thường dùng

Giả sử:

- Nhánh A có chi phí ngoài lời gọi đệ quy không quá \(c_A(n)\), sau đó giải bài toán kích thước không quá \(n_A(n)\).
- Nhánh B có chi phí ngoài lời gọi đệ quy không quá \(c_B(n)\), sau đó giải bài toán kích thước không quá \(n_B(n)\).
- Cả hai nhánh đều có thể xảy ra.

Một cận trên cho trường hợp xấu nhất là:

\[
W(n)\le
\max\left\{
c_A(n)+W(n_A(n)),
c_B(n)+W(n_B(n))
\right\}
\]

Nếu các cận này chặt và có đầu vào đạt hoặc tiến sát các nhánh tương ứng, có thể viết truy hồi Θ bằng phép cực đại.

Trong nhiều tài liệu, dạng rút gọn được viết:

\[
W(n)=
\max\{W_A(n),W_B(n)\}+g(n)
\]

Dạng này phù hợp khi chi phí ngoài lời gọi của hai nhánh cùng bậc g(n), nhưng không nên dùng nếu chi phí nhánh khác nhau đáng kể. Khi đó phải giữ \(c_A\) và \(c_B\) riêng.

## 3. Vì sao dùng max thay vì cộng?

Phép cực đại xuất hiện khi các nhánh là những lựa chọn loại trừ nhau trong một lần thực thi. Phép cộng xuất hiện khi cùng một lần thực thi phải hoàn tất nhiều lời gọi con.

### 3.1. Chỉ chọn một nhánh

    if condition:
        solve(left_part)
    else:
        solve(right_part)

Một lần chạy chỉ gọi solve(left_part) hoặc solve(right_part). Nếu hai lời gọi có chi phí lần lượt là T_L và T_R, cận xấu nhất giữa các đầu vào có thể chọn hai nhánh là:

\[
W(n)=\max\{W_L(n),W_R(n)\}+g(n)
\]

với g(n) là chi phí kiểm tra và công việc chung.

Không viết \(W_L(n)+W_R(n)\), vì hai lời gọi không cùng xảy ra.

### 3.2. Thực hiện cả hai lời gọi con

    left_result = solve(left_part)
    right_result = solve(right_part)
    return combine(left_result, right_result)

Cả hai lời gọi đều được thực hiện tuần tự. Thời gian của một lần chạy là:

\[
T(n)=T(n_L)+T(n_R)+g(n)
\]

Nếu kích thước phân hoạch phụ thuộc đầu vào, truy hồi xấu nhất là:

\[
W(n)=
\max_{\text{phân hoạch hợp lệ}}
\{W(n_L)+W(n_R)+g(n)\}
\]

Ở đây phép cộng nằm bên trong phép cực đại: với một phân hoạch cụ thể, cả hai bài toán con đều phải giải; sau đó ta chọn phân hoạch khả thi gây chi phí lớn nhất.

### 3.3. Bảng phân biệt

| Cấu trúc chương trình | Số lời gọi con trong một lần chạy | Cách kết hợp chi phí |
|---|---:|---|
| if/else, mỗi nhánh có một lời gọi | Một lời gọi | max giữa các nhánh khả thi khi xét xấu nhất |
| if/else, mỗi nhánh có nhiều lời gọi | Các lời gọi trong nhánh được chọn | Cộng trong từng nhánh, rồi lấy max giữa nhánh |
| Hai lời gọi liên tiếp sau điều kiện | Cả hai lời gọi | Cộng chi phí hai lời gọi |
| Hai lời gọi chạy song song | Cả hai được khởi chạy | Thời gian song song thường phụ thuộc max, bộ nhớ phụ thuộc tổng trạng thái đồng thời |
| Một lời gọi đệ quy duy nhất | Một lời gọi | Chi phí con cộng chi phí ngoài lời gọi |

Phải đọc cấu trúc điều khiển trước khi chọn phép toán. Chỉ nhìn thấy hai biểu thức T(n/2) trong mã nguồn chưa đủ để quyết định cộng hay lấy max.

## 4. Ví dụ 1: Tìm kiếm nhị phân

Tìm kiếm nhị phân trên một mảng đã sắp xếp. Sau khi kiểm tra phần tử giữa, thuật toán chỉ tiếp tục trên nửa trái hoặc nửa phải.

Với đoạn có n phần tử, kích thước phần còn lại không quá:

\[
\left\lceil\frac{n-1}{2}\right\rceil
\]

Chi phí ngoài lời gọi đệ quy là Θ(1). Truy hồi xấu nhất có thể viết:

\[
W(n)=W\left(\left\lceil\frac{n-1}{2}\right\rceil\right)+\Theta(1)
\]

với \(W(0)=\Theta(1)\).

Ta có thể chặn đơn giản:

\[
W(n)\le W(\lceil n/2\rceil)+c
\]

Mỗi lời gọi giảm kích thước ít nhất gần một nửa. Sau k mức, kích thước không quá khoảng \(n/2^k\). Dừng khi:

\[
\frac{n}{2^k}\le1
\]

Suy ra:

\[
2^k\ge n
\quad\Longrightarrow\quad
k\ge\log_2 n
\]

Do đó độ sâu là Θ(log n). Mỗi mức tốn Θ(1), nên:

\[
\boxed{W(n)=\Theta(\log n)}
\]

### 4.1. Vì sao không cộng hai nửa?

Mã tìm kiếm nhị phân không tìm đồng thời ở cả hai nửa. Phép so sánh loại bỏ một nửa và chỉ giữ một nửa còn lại. Vì vậy truy hồi là một lời gọi trên nhánh được chọn, không phải:

\[
W(n)=W(n/2)+W(n/2)+\Theta(1)
\]

Truy hồi có hai lời gọi n/2 sẽ mô tả một thuật toán khác, chẳng hạn thuật toán phải tìm trong cả hai nửa.

### 4.2. Hai nhánh có kích thước hơi khác nhau

Với n lẻ hoặc chẵn, nửa trái và nửa phải có thể chênh nhau một phần tử. Nếu ký hiệu kích thước lần lượt là \(n_L\) và \(n_R\), ta có:

\[
W(n)=\max\{W(n_L),W(n_R)\}+\Theta(1)
\]

trong đó chỉ một trong hai kích thước được chọn trong một lần chạy. Vì cả hai đều không quá \(\lceil n/2\rceil\), cận trên vẫn là Θ(log n). Nếu tồn tại đầu vào khiến đường tìm kiếm tiếp tục qua Θ(log n) mức, cận dưới cũng là Ω(log n).

## 5. Ví dụ 2: Nhánh giảm một hoặc giảm một nửa

Xét một thủ tục trừu tượng mà trạng thái có một kích thước n. Tùy thuộc thuộc tính của dữ liệu, thủ tục chọn một trong hai phép giảm:

    function reduce(state, n):
        if n <= 1:
            return

        if first_item_has_property(state):
            reduce(remove_one_item(state), n - 1)
        else:
            reduce(keep_half(state), floor(n / 2))

        do_constant_work()

Giả sử mỗi nhánh đều có thể xảy ra ở đầu vào hợp lệ, mỗi lời gọi có thêm Θ(1) công việc, và có một họ đầu vào khiến thuộc tính của nhánh A tiếp tục đúng sau mỗi lần loại bỏ một phần tử.

Truy hồi xấu nhất theo kích thước là:

\[
W(n)=
\max\{W(n-1),W(\lfloor n/2\rfloor)\}
+\Theta(1)
\]

với \(W(1)=\Theta(1)\).

Vì n - 1 không nhỏ hơn floor(n/2) khi n đủ lớn, nếu W không giảm theo kích thước thì nhánh n - 1 chi phối phép cực đại. Ta nhận được:

\[
W(n)=W(n-1)+\Theta(1)
\]

và:

\[
\boxed{W(n)=\Theta(n)}
\]

Điều này có nghĩa một đầu vào có thể khiến thủ tục liên tục chọn nhánh giảm một đơn vị, tạo ra đường đệ quy dài tuyến tính.

### 5.1. Vì sao phải kiểm tra nhánh có thể lặp lại?

Không phải cứ thấy một nhánh có kích thước n - 1 là có thể kết luận trường hợp xấu nhất Θ(n). Có thể điều kiện chỉ cho phép nhánh đó xảy ra một lần, hoặc sau khi đi vào nhánh đó thì trạng thái bắt buộc chuyển sang loại khác.

Ví dụ, nếu nhánh A chỉ khả thi ở trạng thái ban đầu, còn mọi trạng thái tiếp theo đều buộc chọn B với kích thước giảm một nửa, đường đi dài nhất có thể là:

\[
n\longrightarrow n-1\longrightarrow
\left\lfloor\frac{n-1}{2}\right\rfloor
\longrightarrow\cdots
\]

Độ sâu khi đó là Θ(log n), không phải Θ(n).

Truy hồi theo n chỉ chính xác khi mô hình hóa được trạng thái đủ để biết những nhánh nào có thể xảy ra tiếp theo. Nếu tính khả thi phụ thuộc lịch sử hoặc cấu trúc dữ liệu, cần mở rộng trạng thái hoặc chứng minh một cận trên bảo thủ.

## 6. Ví dụ 3: Cây tìm kiếm và nhánh được chọn

Xét tìm kiếm một khóa trong cây tìm kiếm nhị phân. Tại mỗi nút, thuật toán so sánh khóa cần tìm với khóa của nút hiện tại và chỉ đi sang trái hoặc phải.

Nếu cây cân bằng, chiều cao là Θ(log n). Mỗi bước đi xuống một mức và thực hiện O(1) phép so sánh, nên:

\[
W(n)=W(\lfloor n/2\rfloor)+\Theta(1)
\]

và:

\[
W(n)=\Theta(\log n)
\]

Nếu cây lệch thành một chuỗi, nhánh được chọn có thể đi qua n nút. Khi đó:

\[
W(n)=W(n-1)+\Theta(1)
\]

và:

\[
W(n)=\Theta(n)
\]

Điều kiện so sánh vẫn chỉ chọn một nhánh ở mỗi nút. Sự khác biệt về thời gian đến từ kích thước và hình dạng cây, tức trạng thái mà nhánh được chọn dẫn tới.

### 6.1. Cần nêu giả định về cấu trúc cây

Không thể nói mọi cây tìm kiếm nhị phân đều có truy hồi giảm một nửa. Chỉ cây được bảo đảm cân bằng mới có chiều cao O(log n). Cây nhị phân thông thường có thể lệch và có chiều cao Θ(n).

Vì vậy, truy hồi phải phản ánh giả định cấu trúc:

- Cây cân bằng: kích thước bài toán con được chặn bởi một phần cố định của n.
- Cây không cân bằng: kích thước nhánh được chọn có thể là n - 1.
- Cây ngẫu nhiên: có thể phân tích kỳ vọng theo phân phối hình dạng cây, nếu mô hình đầu vào được nêu rõ.

## 7. Ví dụ 4: Quicksort và nhiều lời gọi con

Quicksort phân hoạch mảng quanh pivot rồi sắp xếp cả đoạn bên trái và đoạn bên phải. Khác với tìm kiếm nhị phân, sau bước partition, cả hai lời gọi con đều được thực hiện.

Nếu pivot có k phần tử nhỏ hơn nó, kích thước hai đoạn là k và n - k - 1. Bước partition tốn Θ(n). Truy hồi cho một lần chạy là:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n)
\]

Nếu k phụ thuộc đầu vào hoặc lựa chọn pivot, và mọi vị trí pivot trong miền lấy cực đại đều có thể xuất hiện với đầu vào hợp lệ, trường hợp xấu nhất lấy cực đại trên các vị trí đó:

\[
W(n)=
\max_{0\le k<n}
\{W(k)+W(n-k-1)\}
+\Theta(n)
\]

Khi pivot luôn tạo một đoạn rỗng và một đoạn có n - 1 phần tử:

\[
W(n)=W(n-1)+\Theta(n)
\]

Khai triển:

\[
W(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
\]

Suy ra:

\[
\boxed{W(n)=\Theta(n^2)}
\]

Nếu mỗi lần chia gần cân bằng, truy hồi là:

\[
T(n)=2T(n/2)+\Theta(n)
\]

và có nghiệm Θ(n log n).

Điểm quan trọng: Quicksort gọi cả hai nhánh, nên chi phí của chúng được cộng. Phép cực đại nằm bên ngoài để chọn phân hoạch gây thời gian xấu nhất.

## 8. Nhánh khả thi và nhánh không khả thi

Một lỗi phổ biến khi lập truy hồi là lấy cực đại trên tất cả biểu thức có thể tưởng tượng, kể cả nhánh không thể xuất hiện theo điều kiện hoặc ràng buộc đầu vào.

Giả sử mã có dạng:

    if n is even:
        solve(size = n - 1)
    else:
        solve(size = floor(n / 2))

Với một n cố định, chỉ một nhánh có thể chạy. Nếu n chẵn, nhánh n - 1 được chọn; nếu n lẻ, nhánh floor(n/2) được chọn.

Không thể viết chính xác:

\[
W(n)=\max\{W(n-1),W(\lfloor n/2\rfloor)\}+\Theta(1)
\]

cho mọi n, bởi nhánh được chọn bị xác định trực tiếp bởi tính chẵn lẻ. Hàm chi phí có thể cần tách theo trường hợp:

\[
W(n)=
\begin{cases}
W(n-1)+\Theta(1),&n\text{ chẵn}\\
W(\lfloor n/2\rfloor)+\Theta(1),&n\text{ lẻ}
\end{cases}
\]

Đây là truy hồi theo n cho một quy tắc nhánh xác định từ n. Nếu đầu vào còn có trạng thái dữ liệu, phải đưa trạng thái đó vào mô hình.

### 8.1. Khi phép max là cận trên an toàn nhưng không chặt

Ta có thể lấy cực đại trên một tập nhánh rộng hơn tập nhánh thực sự khả thi để tạo cận trên bảo thủ. Điều này đôi khi hữu ích khi chưa mô hình hóa đầy đủ trạng thái.

Tuy nhiên, cận thu được có thể lỏng. Nếu nhánh n - 1 được đưa vào dù không thể lặp lại, truy hồi có thể cho O(n) trong khi thuật toán thực tế chỉ cần O(log n).

Cần phân biệt:

- **Truy hồi chính xác:** chỉ xét những nhánh có thể xảy ra và trạng thái kế tiếp hợp lệ.
- **Truy hồi chặn trên:** có thể xét một tập rộng hơn để chứng minh không vượt quá một mức chi phí.
- **Truy hồi chặt:** ngoài cận trên, cần chứng minh có đầu vào đạt hoặc tiến sát tốc độ đó.

### 8.2. Xác định tập trạng thái có thể đạt tới

Khi điều kiện phụ thuộc dữ liệu, có thể mô tả tập trạng thái đạt được sau mỗi lời gọi. Ví dụ:

- Một phần tử đã bị loại khỏi mảng.
- Một khoảng chỉ số đã được thu hẹp.
- Một bit trạng thái đã chuyển từ 0 sang 1.
- Một ngân sách hoặc số lần thử đã giảm.

Nếu một nhánh làm trạng thái chuyển sang miền mà nhánh đó không còn khả thi, ta không được lặp lại nhánh ấy trong truy hồi xấu nhất.

Đôi khi cần dùng nhiều hàm truy hồi cho các loại trạng thái khác nhau. Ví dụ, \(W_0(n)\) mô tả trạng thái chưa gặp một sự kiện, còn \(W_1(n)\) mô tả trạng thái đã gặp sự kiện. Truy hồi có thể là:

\[
W_0(n)=\max\{W_0(n-1),W_1(\lfloor n/2\rfloor)\}+c
\]

\[
W_1(n)=W_1(\lfloor n/2\rfloor)+c
\]

Cách mô hình hóa này giữ lại thông tin cần thiết mà một hàm chỉ theo n có thể bỏ mất.

## 9. Truy hồi theo nhánh và kỳ vọng

Truy hồi xấu nhất lấy giá trị lớn nhất trên các đầu vào hoặc lựa chọn hợp lệ. Nếu nhánh được chọn theo một biến ngẫu nhiên, ta có thể cần phân tích kỳ vọng thay vì cực đại.

Giả sử tại mỗi lời gọi:

- Nhánh A được chọn với xác suất p và tạo bài toán con kích thước n_A.
- Nhánh B được chọn với xác suất 1 - p và tạo bài toán con kích thước n_B.
- Chi phí ngoài lời gọi là c(n).

Nếu các xác suất và phân phối trạng thái sau lời gọi được mô tả đầy đủ, một dạng truy hồi kỳ vọng là:

\[
E(n)=pE(n_A)+(1-p)E(n_B)+c(n)
\]

Đây chỉ là dạng đơn giản khi p và kích thước bài toán con đã được xác định hoặc phân phối phù hợp. Nếu xác suất phụ thuộc trạng thái, cần lấy kỳ vọng có điều kiện theo trạng thái đó.

### 9.1. Không thay max bằng trung bình nếu không có phân phối

Trong trường hợp xấu nhất:

\[
W(n)=\max\{W_A(n),W_B(n)\}
\]

trong trường hợp hai nhánh loại trừ nhau và cùng khả thi.

Trong trường hợp kỳ vọng:

\[
E(n)=pE_A(n)+(1-p)E_B(n)
\]

Phép trung bình có trọng số cần xác suất p. Nếu không có phân phối hoặc giả định xác suất, không thể tự chọn p = 1/2.

Ví dụ, một nhánh có chi phí n² nhưng chỉ xảy ra với xác suất rất nhỏ; nhánh còn lại có chi phí n. Cận xấu nhất có thể là Θ(n²), trong khi kỳ vọng có thể nhỏ hơn, tùy xác suất nhánh đắt.

### 9.2. Kỳ vọng của nhánh được chọn theo dữ liệu

Ngay cả thuật toán tất định cũng có thể có thời gian kỳ vọng nếu đầu vào được lấy ngẫu nhiên theo một phân phối. Khi đó, xác suất chọn nhánh đến từ phân phối đầu vào, không phải từ lệnh ngẫu nhiên trong thuật toán.

Ví dụ, tìm kiếm tuyến tính dừng khi gặp phần tử cần tìm. Nếu vị trí phần tử phân bố đều, số phép so sánh kỳ vọng là (n + 1)/2. Nếu phần tử thường nằm gần cuối, kỳ vọng lớn hơn. Phải nêu phân phối vị trí mới có thể viết truy hồi hoặc tổng kỳ vọng tương ứng.

## 10. Giải truy hồi nhánh bằng cách khai triển

Khi truy hồi có một lời gọi con được chọn, ta thường có thể khai triển theo đường đi.

### 10.1. Mỗi lần giảm một đơn vị

\[
W(n)=W(n-1)+c,\qquad W(0)=d
\]

Khai triển n lần:

\[
W(n)=d+nc
\]

Do đó:

\[
W(n)=\Theta(n)
\]

### 10.2. Mỗi lần giảm một nửa

\[
W(n)=W(\lfloor n/2\rfloor)+c,\qquad W(1)=d
\]

Sau k lần:

\[
n_k\le\frac{n}{2^k}
\]

Dừng khi \(n_k\le1\), nên k = Θ(log n). Mỗi mức tốn c, vì vậy:

\[
W(n)=\Theta(\log n)
\]

### 10.3. Kích thước giảm theo một tỷ lệ cố định

Nếu:

\[
W(n)=W(\lfloor \alpha n\rfloor)+\Theta(1)
\]

với \(0<\alpha<1\) là hằng số, kích thước giảm theo cấp số nhân:

\[
n,\ \alpha n,\ \alpha^2n,\ldots
\]

Số mức k thỏa:

\[
\alpha^k n\le1
\]

Lấy log:

\[
k\ge\frac{\log n}{\log(1/\alpha)}
\]

Vì \(\alpha\) cố định, số mức là Θ(log n), nên W(n) = Θ(log n).

### 10.4. Nhánh được chọn có chi phí ngoài lời gọi tăng theo n

Nếu:

\[
W(n)=W(n-1)+\Theta(n)
\]

thì:

\[
W(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
\]

Suy ra:

\[
W(n)=\Theta(n^2)
\]

Không chỉ kích thước bài toán con quyết định độ phức tạp; chi phí công việc thực hiện ở mỗi mức cũng phải được cộng.

## 11. Cận trên bằng cách chọn nhánh lớn nhất

Khi không thể xác định chính xác nhánh nào sẽ được chọn ở từng trạng thái, có thể xây dựng cận trên bằng cách xem mọi nhánh khả thi và chọn nhánh có chi phí tiếp diễn lớn nhất.

Ví dụ:

\[
W(n)\le
\max\{W(n-1),W(\lfloor n/2\rfloor)\}+c
\]

Nếu W không giảm theo n, ta có:

\[
W(\lfloor n/2\rfloor)\le W(n-1)
\]

với n đủ lớn. Do đó:

\[
W(n)\le W(n-1)+c
\]

và suy ra W(n) = O(n).

Để kết luận Θ(n), cần thêm một lập luận dưới: có đầu vào hợp lệ khiến nhánh giảm một đơn vị được chọn đủ nhiều lần, hoặc có một đường thực thi cần Ω(n) bước.

Nếu không chứng minh được điều đó, kết luận an toàn chỉ là O(n), không phải Θ(n).

### 11.1. Tính đơn điệu của hàm xấu nhất

Hàm xấu nhất W(n) thường không giảm theo n trong mô hình đầu vào cho phép mọi trường hợp nhỏ được mở rộng thành đầu vào lớn hơn với chi phí ít nhất tương ứng. Tuy nhiên, không nên mặc định điều này đúng trong mọi bài toán có ràng buộc đặc biệt.

Nếu cần dùng tính đơn điệu để so sánh W(n/2) với W(n-1), hãy nêu lý do hoặc dùng một cận bao đơn giản đã được chứng minh.

### 11.2. Không lấy cực đại của riêng kích thước bài toán con

Một nhánh có kích thước con lớn hơn chưa chắc có tổng chi phí lớn hơn nếu chi phí ngoài lời gọi khác nhau.

Ví dụ:

\[
W_A(n)=W(n-1)+1
\]

\[
W_B(n)=W(\lfloor n/2\rfloor)+n^2
\]

Dù nhánh A tạo bài toán con lớn hơn, nhánh B có chi phí ngoài lời gọi n². Truy hồi đúng phải so sánh tổng chi phí của từng nhánh:

\[
W(n)=\max\{
W(n-1)+1,\ 
W(\lfloor n/2\rfloor)+n^2
\}
\]

Không thể chỉ nhìn vào n_A và n_B để chọn nhánh.

## 12. Khi nhánh tạo nhiều lời gọi con

Một nhánh điều kiện có thể tạo ra nhiều lời gọi đệ quy. Khi đó, cần cộng chi phí các lời gọi nằm trong nhánh được chọn, rồi lấy cực đại giữa các nhánh.

Ví dụ:

    if mode == A:
        solve(left)
        solve(right)
    else:
        solve(one_side)

Giả sử nhánh A tạo hai bài toán con kích thước n₁ và n₂, nhánh B tạo một bài toán con kích thước m. Truy hồi xấu nhất có dạng:

\[
W(n)=\max\{
W(n_1)+W(n_2)+g_A(n),\
W(m)+g_B(n)
\}
\]

Cấu trúc này có cả phép cộng và phép cực đại. Phép cộng thể hiện hai lời gọi được thực hiện trong nhánh A; phép cực đại chọn nhánh A hoặc B gây chi phí lớn hơn trong trường hợp xấu nhất.

Nếu nhánh A thực hiện hai lời gọi song song, thời gian hoàn tất lý tưởng có thể gần max của hai thời gian con cộng chi phí điều phối, nhưng bộ nhớ có thể cần giữ trạng thái của cả hai nhánh đồng thời. Đây là mô hình phân tích song song và phải nêu rõ giả định tài nguyên.

## 13. Đệ quy có nhánh xấu nhất trong các thuật toán quen thuộc

### 13.1. Tìm kiếm trong danh sách liên kết

Tìm một khóa trong danh sách liên kết bằng cách đi từ nút đầu. Mỗi bước chỉ chuyển sang nút kế tiếp nếu khóa hiện tại không khớp.

Nếu tìm thấy ở nút đầu, chỉ cần Θ(1). Nếu phần tử ở cuối hoặc không tồn tại, phải duyệt n nút:

\[
W(n)=W(n-1)+\Theta(1)=\Theta(n)
\]

Đây là ví dụ một nhánh dừng ngay và một nhánh tiếp tục trên trạng thái nhỏ hơn. Trường hợp xấu nhất là chuỗi tiếp tục dài nhất.

### 13.2. Tìm kiếm trong cây nhị phân không cân bằng

Mỗi lần so sánh chọn một con trái hoặc phải. Nếu cây cân bằng, độ sâu O(log n). Nếu cây lệch, độ sâu O(n). Truy hồi phụ thuộc chiều cao thực tế của cây:

\[
W(h)=W(h-1)+\Theta(1)
\]

với h là chiều cao. Vì vậy W(h) = Θ(h), và theo n có thể là Θ(log n) hoặc Θ(n) tùy cấu trúc cây.

### 13.3. Quickselect

Quickselect phân hoạch quanh pivot nhưng chỉ đệ quy vào một phía chứa phần tử có thứ hạng cần tìm. Nếu kích thước phía được chọn là k, thời gian một lần chạy có dạng:

\[
T(n)=T(k)+\Theta(n)
\]

Trường hợp xấu nhất có thể chọn phía kích thước n - 1 lặp lại:

\[
W(n)=W(n-1)+\Theta(n)=\Theta(n^2)
\]

Nếu pivot ngẫu nhiên và có giả định phân phối phù hợp, thời gian kỳ vọng có thể là Θ(n). Cận kỳ vọng không thay thế cận xấu nhất; chúng dùng những phép phân tích khác nhau.

### 13.4. Tìm kiếm nhị phân trên cây hoặc mảng

Mỗi lần so sánh chọn một trong hai phía, nhưng chỉ một phía được xử lý. Nếu cấu trúc bảo đảm mỗi phía có kích thước không quá một tỷ lệ cố định nhỏ hơn 1 của n, độ sâu là Θ(log n). Nếu không có bảo đảm cân bằng, nhánh được chọn có thể giữ gần như toàn bộ dữ liệu và dẫn đến Θ(n).

## 14. Trình tự lập truy hồi cho nhánh xấu nhất

Có thể dùng quy trình sau cho một thuật toán đệ quy có điều kiện:

1. Xác định trạng thái đầy đủ của một lời gọi, gồm kích thước và thuộc tính dữ liệu có ảnh hưởng đến điều kiện.
2. Xác định trường hợp cơ sở và chi phí tại trường hợp cơ sở.
3. Liệt kê từng nhánh điều kiện có thể xảy ra trên đầu vào hợp lệ.
4. Với mỗi nhánh, xác định chi phí ngoài lời gọi, số lời gọi con và kích thước hoặc trạng thái của từng lời gọi.
5. Nếu các nhánh loại trừ nhau, lấy cực đại giữa tổng chi phí của từng nhánh khi phân tích xấu nhất.
6. Nếu một nhánh thực hiện nhiều lời gọi con, cộng chi phí các lời gọi đó trước khi so sánh với nhánh khác.
7. Kiểm tra các nhánh có thực sự khả thi và có thể lặp lại ở những lời gọi tiếp theo hay không.
8. Giải truy hồi bằng khai triển, cây đệ quy, thế hoặc một định lý phù hợp.
9. Chứng minh cận dưới nếu muốn kết luận Θ, không chỉ O.
10. Nếu cần thời gian kỳ vọng, xác định phân phối xác suất và lập truy hồi kỳ vọng riêng.

Truy hồi là mô hình của hành vi chương trình. Một biểu thức đúng phải phản ánh chính xác những lời gọi xảy ra, trạng thái mà chúng nhận và chi phí bên ngoài chúng.

## 15. Những lỗi thường gặp

1. **Cộng hai nhánh if/else.** Một lần chạy chỉ chọn một nhánh; trường hợp xấu nhất lấy cực đại giữa các nhánh khả thi.
2. **Lấy max khi chương trình thực hiện cả hai lời gọi.** Nếu hai lời gọi đều chạy tuần tự, phải cộng chi phí của chúng.
3. **Lấy max trên nhánh không thể xảy ra.** Điều kiện và ràng buộc trạng thái có thể loại bỏ một nhánh ở một số kích thước.
4. **Chỉ so sánh kích thước bài toán con.** Chi phí ngoài lời gọi của từng nhánh cũng có thể khác nhau.
5. **Bỏ mất trạng thái dữ liệu.** Cùng n nhưng thuộc tính dữ liệu khác nhau có thể chọn nhánh khác nhau.
6. **Giả định nhánh xấu nhất lặp lại được.** Một nhánh có thể chỉ khả thi một lần do trạng thái thay đổi.
7. **Nhầm truy hồi xấu nhất với truy hồi kỳ vọng.** Kỳ vọng cần xác suất hoặc phân phối đầu vào rõ ràng.
8. **Dùng Master theorem máy móc.** Truy hồi có max, kích thước không đều hoặc trạng thái phụ thuộc dữ liệu có thể không thuộc dạng chuẩn.
9. **Kết luận Θ chỉ từ cận trên.** Cần chứng minh một đường thực thi hoặc họ đầu vào đạt cận dưới tương ứng.
10. **Quên trường hợp cơ sở.** Truy hồi cần xác định miền n và giá trị khi bài toán đủ nhỏ.
11. **Bỏ qua chi phí kiểm tra điều kiện.** So sánh, phân hoạch hoặc cập nhật trạng thái có thể tốn O(n), không phải luôn O(1).
12. **Đồng nhất tổng số lời gọi với độ sâu.** Thời gian và bộ nhớ ngăn xếp có thể phụ thuộc những đại lượng khác nhau.

## 16. Bài tập tự kiểm tra

### Bài 1: Chỉ một nhánh được gọi

Một hàm có dạng:

    if condition:
        solve(problem_of_size(n - 1))
    else:
        solve(problem_of_size(floor(n / 2)))
    constant_work()

Giả sử cả hai nhánh đều khả thi ở mọi kích thước và có thể lặp lại, mỗi lời gọi có chi phí hằng số. Viết truy hồi xấu nhất và xác định bậc.

**Đáp án:**

\[
W(n)=\max\{W(n-1),W(\lfloor n/2\rfloor)\}+\Theta(1)
\]

Nhánh n - 1 có thể lặp lại và chi phối, nên:

\[
W(n)=W(n-1)+\Theta(1)=\Theta(n)
\]

### Bài 2: Tìm kiếm nhị phân

Một thuật toán so sánh phần tử giữa và chỉ đệ quy trên nửa đoạn phù hợp. Viết truy hồi xấu nhất và giải.

**Đáp án:**

\[
W(n)=W(\lceil n/2\rceil)+\Theta(1)
\]

với W(1) = Θ(1). Kích thước giảm một nửa mỗi mức, có Θ(log n) mức:

\[
W(n)=\Theta(\log n)
\]

### Bài 3: Hai lời gọi đều được thực hiện

Một hàm luôn giải hai bài toán con kích thước n/2 rồi làm Θ(n) công việc. Viết truy hồi.

**Đáp án:**

Cả hai lời gọi đều được thực hiện:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Theo Master theorem, T(n) = Θ(n log n).

### Bài 4: Quicksort xấu nhất

Quicksort phân hoạch thành hai đoạn kích thước k và n - k - 1, rồi gọi đệ quy trên cả hai. Viết truy hồi xấu nhất và xác định trường hợp pivot cực đoan.

**Đáp án:**

\[
W(n)=\max_{0\le k<n}
\{W(k)+W(n-k-1)\}+\Theta(n)
\]

Khi k = 0 hoặc k = n - 1:

\[
W(n)=W(n-1)+\Theta(n)=\Theta(n^2)
\]

### Bài 5: Nhánh lớn nhưng không lặp lại

Ở lời gọi đầu, thuật toán có thể tạo bài toán con n - 1. Sau nhánh đó, trạng thái buộc mọi lời gọi tiếp theo giảm một nửa. Vì sao không thể tự động kết luận độ sâu Θ(n)?

**Đáp án:**

Nhánh giảm một đơn vị chỉ xảy ra một lần. Đường tiếp theo có dạng n → n - 1 → floor((n - 1)/2) → ... và sau đó giảm theo tỷ lệ. Độ sâu chỉ Θ(log n), cộng thêm một lời gọi ban đầu. Cần giữ trạng thái trong mô hình để biết nhánh nào còn khả thi.

### Bài 6: So sánh max và tổng

Một nhánh if gọi solve(A) rồi solve(B) tuần tự; nhánh else chỉ gọi solve(C). Viết dạng truy hồi xấu nhất.

**Đáp án:**

Nếu chi phí ngoài lời gọi của hai nhánh là g_A và g_B:

\[
W(n)=\max\{
W(A)+W(B)+g_A(n),\
W(C)+g_B(n)
\}
\]

Cộng hai lời gọi trong nhánh if vì cả hai đều chạy; lấy max giữa if và else vì chúng loại trừ nhau.

### Bài 7: Truy hồi kỳ vọng

Một thuật toán chọn nhánh A với xác suất 1/4, tạo bài toán con kích thước n/2; chọn nhánh B với xác suất 3/4, tạo bài toán con kích thước n - 1. Mỗi lần có chi phí Θ(1). Viết truy hồi kỳ vọng dưới giả định xác suất và trạng thái tiếp theo đúng như mô tả.

**Đáp án:**

\[
E(n)=\frac14E(\lfloor n/2\rfloor)
+\frac34E(n-1)+\Theta(1)
\]

Đây là truy hồi kỳ vọng. Truy hồi xấu nhất nếu cả hai nhánh đều khả thi sẽ lấy cực đại thay vì trung bình có trọng số.

### Bài 8: Nhánh có chi phí ngoài lời gọi khác nhau

Một nhánh gọi bài toán n - 1 với chi phí ngoài lời gọi Θ(1); nhánh kia gọi bài toán n/2 nhưng cần Θ(n²) công việc trước khi gọi. Viết truy hồi xấu nhất.

**Đáp án:**

\[
W(n)=\max\{
W(n-1)+\Theta(1),\
W(\lfloor n/2\rfloor)+\Theta(n^2)
\}
\]

Không thể chỉ chọn nhánh có bài toán con lớn hơn. Phải so sánh tổng chi phí của cả nhánh.

### Bài 9: Nhánh theo tính chẵn lẻ

Một hàm luôn giảm n đi 1 nếu n chẵn và giảm n xuống floor(n/2) nếu n lẻ. Viết truy hồi theo n.

**Đáp án:**

\[
W(n)=
\begin{cases}
W(n-1)+\Theta(1),&n\text{ chẵn}\\
W(\lfloor n/2\rfloor)+\Theta(1),&n\text{ lẻ}
\end{cases}
\]

Không được thay ngay bằng max của hai nhánh cho từng n, vì điều kiện xác định duy nhất nhánh được chọn.

## 17. Kết luận về truy hồi của nhánh được chọn

Một truy hồi đúng phải mô tả các lời gọi đệ quy thực sự xảy ra trên một đường thực thi. Khi điều kiện chọn một trong nhiều nhánh loại trừ nhau, thời gian của lần chạy đi theo nhánh được chọn; trường hợp xấu nhất lấy cực đại trên các nhánh khả thi và trên những đầu vào có thể tạo ra chúng.

Nếu một nhánh thực hiện nhiều lời gọi con, chi phí các lời gọi đó phải cộng lại trước khi so sánh với nhánh khác. Nếu nhánh được chọn phụ thuộc trạng thái dữ liệu, cần giữ đủ thông tin để biết nhánh nào có thể xảy ra và có thể lặp lại bao nhiêu lần. Một cận trên có thể xét nhiều nhánh hơn thực tế, nhưng muốn kết luận Θ phải chứng minh thêm cận dưới.

Khi phân tích thuật toán đệ quy, hãy tách rõ cấu trúc điều khiển, trạng thái, kích thước bài toán con, chi phí ngoài lời gọi và loại bảo đảm đang cần. Cách làm này giúp tránh nhầm giữa đường chạy cụ thể, trường hợp xấu nhất và thời gian kỳ vọng, đồng thời tạo cơ sở vững chắc để giải các hệ thức truy hồi phức tạp hơn.

