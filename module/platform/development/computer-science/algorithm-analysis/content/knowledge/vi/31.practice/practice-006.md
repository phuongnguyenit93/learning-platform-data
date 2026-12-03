# Tính thời gian cùng bộ nhớ cho thuật toán đệ quy

Thuật toán đệ quy giải một bài toán bằng cách gọi lại chính nó trên các bài toán con. Cách viết này thường làm rõ cấu trúc của lời giải, nhưng chi phí không chỉ nằm ở số phép toán trong thân hàm. Mỗi lời gọi có thể tạo một khung ngăn xếp, giữ biến cục bộ và chờ các lời gọi con hoàn tất. Vì vậy, cần phân tích riêng thời gian thực hiện và bộ nhớ sống tại thời điểm cao nhất.

Một thuật toán có thể chạy trong \(O(n\log n)\) thời gian nhưng dùng \(O(n)\) bộ nhớ phụ; một thuật toán khác có thể chạy trong \(O(2^n)\) thời gian nhưng chỉ cần \(O(n)\) ngăn xếp. Số lời gọi được tạo trong toàn bộ quá trình không đồng nghĩa với số lời gọi đồng thời còn nằm trên ngăn xếp.

Sau bài học, người học có thể:

- Xác định trường hợp cơ sở, kích thước bài toán con và số lời gọi đệ quy.
- Lập hệ thức truy hồi thời gian từ cấu trúc lời gọi.
- Giải hệ thức truy hồi bằng khai triển, cây đệ quy hoặc định lý Master khi phù hợp.
- Tính độ sâu đệ quy và bộ nhớ ngăn xếp cực đại.
- Phân biệt tổng số lời gọi, số lời gọi đồng thời và tổng lượng cấp phát trong cả lần chạy.
- Cộng bộ nhớ phụ, bộ nhớ đầu ra và bộ nhớ giữ qua các lời gọi.
- So sánh đệ quy với vòng lặp, đệ quy đuôi và memoization.

## 1. Cấu trúc của một thuật toán đệ quy

Một thuật toán đệ quy thường có ba thành phần:

1. **Trường hợp cơ sở:** trả lời trực tiếp khi bài toán đủ nhỏ.
2. **Bước thu nhỏ:** biến bài toán hiện tại thành một hoặc nhiều bài toán con nhỏ hơn.
3. **Bước kết hợp:** dùng kết quả của các bài toán con để tạo kết quả của bài toán hiện tại.

Ví dụ tính giai thừa:

    factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Trường hợp cơ sở là \(n\le1\). Mỗi lời gọi khác tạo một lời gọi với đối số giảm 1. Khi lời gọi con trả về, lời gọi hiện tại nhân kết quả với \(n\).

Để phân tích đúng, cần nhìn cả cây lời gọi và trạng thái mà mỗi lời gọi giữ trong lúc chờ lời gọi con.

## 2. Đếm thời gian bằng hệ thức truy hồi

Gọi \(T(n)\) là thời gian chạy của thuật toán trên đầu vào kích thước \(n\). Nếu một lời gọi tạo \(a\) bài toán con, mỗi bài toán con có kích thước gần \(n/b\), và phần công việc ngoài lời gọi đệ quy tốn \(f(n)\), ta có dạng:

\[
T(n)=aT(n/b)+f(n).
\]

Đây là một dạng hệ thức truy hồi chia để trị. Với các bài toán con có kích thước khác nhau, ta phải viết tổng:

\[
T(n)=\sum_{i=1}^{a}T(n_i)+f(n),
\]

trong đó \(n_i\) là kích thước bài toán con thứ \(i\).

Không nên tự động dùng công thức \(aT(n/b)+f(n)\) nếu các nhánh không có cùng kích thước hoặc số nhánh phụ thuộc dữ liệu. Khi đó, cần dùng cận xấu nhất, trung bình hoặc kỳ vọng theo mô hình của bài toán.

## 3. Ví dụ: giai thừa đệ quy

Với hàm factorial, mỗi lời gọi thực hiện một số phép toán hằng số rồi gọi một bài toán kích thước \(n-1\). Hệ thức:

\[
T(n)=T(n-1)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=T(n-1)+\Theta(1)\\
&=T(n-2)+2\Theta(1)\\
&=\cdots\\
&=T(1)+(n-1)\Theta(1).
\end{aligned}
\]

Do đó:

\[
T(n)=\Theta(n).
\]

Số lời gọi đệ quy cũng là \(\Theta(n)\). Tuy nhiên, tại một thời điểm, các lời gọi chưa trả về tạo thành một chuỗi sâu tối đa \(n\), nên ngăn xếp cần \(O(n)\) khung lời gọi.

## 4. Đếm bộ nhớ ngăn xếp

Khi một hàm gọi hàm khác, chương trình phải lưu trạng thái của lời gọi hiện tại để tiếp tục sau khi lời gọi con trả về. Khung lời gọi (stack frame) thường chứa:

- Địa chỉ quay về.
- Tham số hoặc tham chiếu đến tham số.
- Biến cục bộ còn cần dùng.
- Thanh ghi hoặc trạng thái thực thi cần bảo toàn.
- Thông tin quản lý của runtime.

Nếu độ sâu đệ quy cực đại là \(h\) và mỗi khung dùng \(O(1)\) bộ nhớ, bộ nhớ ngăn xếp là:

\[
S_{\mathrm{stack}}(n)=O(h).
\]

Nếu mỗi khung giữ một mảng hoặc cấu trúc kích thước phụ thuộc \(n\), phải cộng phần đó. Khi ấy không thể chỉ lấy độ sâu nhân với một hằng số.

Độ sâu là số lời gọi đang hoạt động đồng thời trên một đường từ gốc đến lá, không phải tổng số nút trong toàn bộ cây lời gọi.

## 5. Ví dụ: tìm kiếm nhị phân đệ quy

Tìm kiếm nhị phân trên dãy đã sắp xếp chia đoạn ứng viên thành một nửa sau mỗi bước:

    binarySearch(A, low, high, x):
        if low > high:
            return NOT_FOUND

        mid = low + (high - low) // 2

        if A[mid] == x:
            return mid
        if x < A[mid]:
            return binarySearch(A, low, mid - 1, x)
        return binarySearch(A, mid + 1, high, x)

Mỗi lời gọi chỉ tạo tối đa một lời gọi con, và kích thước giảm còn khoảng một nửa. Thời gian:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1)
=\Theta(\log n).
\]

Độ sâu đệ quy cũng là \(O(\log n)\). Nếu mỗi khung giữ số tham số và biến cục bộ hằng số, bộ nhớ ngăn xếp là:

\[
S_{\mathrm{stack}}(n)=O(\log n).
\]

Phiên bản lặp có thể dùng hai chỉ số low và high, nên bộ nhớ phụ ngoài mảng đầu vào là \(O(1)\). Hai phiên bản có cùng bậc thời gian nhưng khác chi phí ngăn xếp.

## 6. Tổng số lời gọi không phải độ sâu ngăn xếp

Xét thuật toán đệ quy tạo hai lời gọi con cho mỗi nút cho đến độ sâu \(h\). Nếu cây đầy đủ, tổng số lời gọi có thể là:

\[
1+2+4+\cdots+2^h=\Theta(2^h).
\]

Nhưng nếu hai lời gọi con được thực hiện tuần tự:

    solve(u):
        solve(left(u))
        solve(right(u))

thì lời gọi con bên trái kết thúc trước khi lời gọi bên phải bắt đầu. Đường hoạt động sâu nhất chỉ dài \(h+1\), nên ngăn xếp có thể chỉ cần \(O(h)\) khung nếu mỗi khung dùng bộ nhớ hằng số.

Vì vậy:

- Tổng số lời gọi phản ánh lượng công việc CPU.
- Độ sâu cực đại phản ánh số khung đệ quy đồng thời.
- Bộ nhớ sống còn phụ thuộc dữ liệu mỗi khung giữ trong lúc chờ.

Nếu hai nhánh được chạy song song, nhiều lời gọi có thể đồng thời hoạt động và bộ nhớ cực đại có thể lớn hơn đáng kể.

## 7. Ví dụ: Fibonacci đệ quy ngây thơ

Định nghĩa:

\[
F(n)=
\begin{cases}
n, & n\le1,\\
F(n-1)+F(n-2), & n>1.
\end{cases}
\]

Hàm đệ quy trực tiếp:

    fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Hệ thức thời gian:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Số lời gọi tăng theo hàm mũ; một cận quen thuộc là:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Tuy nhiên, độ sâu đệ quy chỉ là \(O(n)\), vì nhánh sâu nhất lần lượt giảm \(n,n-1,\ldots,1\). Khi hai nhánh được đánh giá tuần tự, ngăn xếp cực đại là \(O(n)\), không phải \(O(2^n)\).

Ví dụ này cho thấy một thuật toán có thời gian hàm mũ vẫn có thể dùng bộ nhớ ngăn xếp tuyến tính.

## 8. Memoization thay đổi cả thời gian và bộ nhớ

Fibonacci có thể tránh tính lại cùng một trạng thái bằng memoization:

    fibMemo(n):
        if memo contains n:
            return memo[n]

        if n <= 1:
            return n

        memo[n] = fibMemo(n - 1) + fibMemo(n - 2)
        return memo[n]

Mỗi giá trị \(F(i)\) được tính một lần, nên có \(O(n)\) trạng thái và \(O(n)\) công việc ngoài tra cứu:

\[
T(n)=O(n)
\]

với giả định tra cứu bảng nhớ có chi phí kỳ vọng \(O(1)\). Bảng memo dùng \(O(n)\) bộ nhớ; độ sâu đệ quy vẫn \(O(n)\). Tổng bộ nhớ phụ là \(O(n)\).

Nếu dùng cây cân bằng cho bảng nhớ, mỗi tra cứu có thể tốn \(O(\log n)\), nên cận thời gian thay đổi thành \(O(n\log n)\). Phải nêu cấu trúc lưu trữ khi phân tích.

## 9. Đệ quy chia để trị: Merge sort

Merge sort chia mảng thành hai nửa, sắp xếp mỗi nửa rồi trộn kết quả:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Cây đệ quy có \(\log_2 n\) mức. Mỗi mức xử lý tổng cộng \(\Theta(n)\) phần tử trong các bước trộn. Vì vậy:

\[
T(n)=\Theta(n\log n).
\]

Độ sâu ngăn xếp là \(O(\log n)\). Tuy nhiên, merge sort cần vùng phụ để trộn. Nếu dùng một mảng phụ kích thước \(n\) được tái sử dụng qua các mức, bộ nhớ phụ là \(O(n)\), cộng \(O(\log n)\) ngăn xếp:

\[
S(n)=O(n).
\]

Nếu cài đặt tạo các mảng con mới ở từng lời gọi, nhiều vùng nhớ có thể cùng sống trong quá trình đệ quy. Cận bộ nhớ thực tế phụ thuộc cách sao chép và thời điểm giải phóng các mảng con. Phải phân tích vòng đời của vùng nhớ, không chỉ nhìn công thức thời gian.

## 10. Định lý Master cho thời gian

Với hệ thức:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó \(a\ge1\), \(b>1\), định lý Master so sánh \(f(n)\) với:

\[
n^{\log_b a}.
\]

Ba trường hợp phổ biến:

1. Nếu \(f(n)=O(n^{\log_b a-\delta})\) với \(\delta>0\), thì:

\[
T(n)=\Theta(n^{\log_b a}).
\]

2. Nếu \(f(n)=\Theta(n^{\log_b a}\log^k n)\) với \(k\ge0\), thì:

\[
T(n)=\Theta(n^{\log_b a}\log^{k+1}n).
\]

3. Nếu \(f(n)=\Omega(n^{\log_b a+\delta})\) và điều kiện đều đặn phù hợp được thỏa mãn, thì:

\[
T(n)=\Theta(f(n)).
\]

Định lý Master áp dụng cho dạng hệ thức cụ thể. Nếu kích thước bài toán con không bằng nhau, số nhánh thay đổi theo dữ liệu hoặc hàm \(f(n)\) không thỏa điều kiện, cần dùng cây đệ quy, thế ngược hoặc phương pháp khác.

## 11. Cây đệ quy và tổng công việc

Cây đệ quy biểu diễn:

- Mỗi nút là một lời gọi.
- Các con là những lời gọi con.
- Chi phí tại nút là công việc ngoài các lời gọi con.

Để tính thời gian, cộng chi phí của mọi nút trong cây. Để tính độ sâu ngăn xếp, tìm đường dài nhất từ gốc đến lá. Hai phép tính dùng cùng cây nhưng trả lời hai câu hỏi khác nhau.

Ví dụ với:

\[
T(n)=2T(n/2)+n,
\]

mỗi mức có tổng chi phí \(n\), có \(\log_2 n+1\) mức, nên tổng là \(n\log n\).

Nếu mỗi nút chỉ gọi một nhánh con nhưng tổng số nhánh khác nhau theo dữ liệu, phải đếm số nút thực tế hoặc dùng cận cho trường hợp xấu nhất. Không thể suy ra thời gian chỉ từ độ sâu.

## 12. Hệ thức truy hồi cho bộ nhớ

Hệ thức thời gian và bộ nhớ thường khác nhau. Với bộ nhớ, điều quan trọng là vùng nào còn sống khi lời gọi con chạy.

Nếu mỗi lời gọi tạo một bài toán con kích thước \(n/b\), giữ \(g(n)\) bộ nhớ trong lúc chờ và không giải phóng nó trước khi lời gọi con kết thúc, một dạng cận là:

\[
S(n)=S(n/b)+g(n).
\]

Nếu tạo \(a\) lời gọi con tuần tự, bộ nhớ ngăn xếp không nhất thiết là \(aS(n/b)\), vì các lời gọi có thể không sống đồng thời. Với các nhánh chạy song song hoặc giữ kết quả của mọi nhánh, bộ nhớ có thể tăng theo tổng các nhánh.

Một số trường hợp:

- Một nhánh con, mỗi khung \(O(1)\): bộ nhớ theo độ sâu.
- Hai nhánh tuần tự, mỗi khung \(O(1)\): bộ nhớ ngăn xếp vẫn theo độ sâu.
- Hai nhánh song song, mỗi nhánh giữ cấu trúc lớn: bộ nhớ có thể cộng qua các nhánh đang hoạt động.
- Mỗi lời gọi tạo mảng con và giữ đến khi cha hoàn tất: phải cộng các mảng còn sống trên đường gọi.

## 13. Độ sâu đệ quy và kích thước bài toán

Nếu kích thước giảm 1 mỗi lần:

\[
n,n-1,n-2,\ldots,1,
\]

độ sâu là \(\Theta(n)\).

Nếu kích thước giảm theo hệ số \(b>1\):

\[
n,n/b,n/b^2,\ldots,1,
\]

độ sâu là \(\Theta(\log_b n)\).

Nếu mỗi bước giảm theo quy tắc khác, giải số bước \(h\) nhỏ nhất sao cho kích thước sau \(h\) bước đạt trường hợp cơ sở.

Ví dụ, với \(n\leftarrow n-2\), độ sâu vẫn \(\Theta(n)\). Với \(n\leftarrow\lfloor\sqrt n\rfloor\), lấy logarithm hai lần cho thấy độ sâu cỡ \(\Theta(\log\log n)\) trong mô hình số nguyên đủ lớn.

Độ sâu lớn có thể gây tràn ngăn xếp dù tổng thời gian chỉ tuyến tính. Vì vậy, khi đánh giá thuật toán đệ quy, phải báo cả \(T(n)\) và \(S_{\mathrm{stack}}(n)\).

## 14. Bộ nhớ phụ, bộ nhớ đầu vào và bộ nhớ đầu ra

Khi báo cáo độ phức tạp bộ nhớ, cần nói rõ đang tính loại nào:

- **Bộ nhớ đầu vào:** vùng lưu dữ liệu ban đầu.
- **Bộ nhớ phụ:** vùng thuật toán dùng thêm, thường không tính đầu vào.
- **Ngăn xếp đệ quy:** khung lời gọi và biến cục bộ.
- **Bộ nhớ đầu ra:** cấu trúc kết quả được trả về.
- **Bộ nhớ tạm thời:** mảng, bảng memo, heap hoặc vùng sao chép.

Một thuật toán có thể dùng \(O(\log n)\) bộ nhớ phụ ngoài ngăn xếp nhưng tổng bộ nhớ phụ là \(O(n)\) khi tính cả mảng tạm. Cần nêu quy ước để người đọc hiểu con số.

Với bài toán tìm đường đi, nếu thuật toán đệ quy tạo ra danh sách kết quả dài \(L\), riêng đầu ra cần \(\Omega(L)\) bộ nhớ. Không nên gọi toàn bộ là bộ nhớ ngăn xếp.

## 15. Đệ quy đuôi và tối ưu ngăn xếp

Một lời gọi là đệ quy đuôi (tail recursion) khi lời gọi đệ quy là thao tác cuối cùng của hàm; hàm không còn phép tính nào cần thực hiện sau khi lời gọi trả về.

Ví dụ:

    factorialTail(n, acc):
        if n <= 1:
            return acc
        return factorialTail(n - 1, acc * n)

Trong runtime hỗ trợ tối ưu đệ quy đuôi (tail-call optimization), lời gọi mới có thể tái sử dụng khung hiện tại, làm bộ nhớ ngăn xếp giảm từ \(O(n)\) xuống \(O(1)\).

Nhưng không phải mọi ngôn ngữ hoặc runtime đều bảo đảm tối ưu này. Không nên kết luận bộ nhớ \(O(1)\) chỉ vì hàm có dạng đệ quy đuôi; cần biết ngữ nghĩa và khả năng của môi trường chạy.

Nếu không có tối ưu đệ quy đuôi, chuyển sang vòng lặp tường minh thường giúp kiểm soát bộ nhớ ngăn xếp.

## 16. Đệ quy và lặp: cùng kết quả, khác chi phí

Một phép tính có thể được viết bằng đệ quy hoặc vòng lặp. Hai cách có thể có cùng thời gian tiệm cận nhưng khác:

- Chi phí tạo và giải phóng khung lời gọi.
- Độ sâu ngăn xếp.
- Khả năng tối ưu của compiler.
- Độ rõ ràng của biểu diễn bài toán.
- Cách lưu trạng thái trung gian.

Ví dụ, tìm kiếm nhị phân lặp dùng \(O(1)\) bộ nhớ phụ; phiên bản đệ quy dùng \(O(\log n)\) ngăn xếp. Với merge sort, đệ quy diễn đạt tự nhiên cấu trúc chia để trị, còn phiên bản bottom-up có thể tránh ngăn xếp đệ quy nhưng vẫn cần vùng phụ để trộn.

Không nên mặc định vòng lặp luôn nhanh hơn hoặc đệ quy luôn chậm hơn. Cần đo trong runtime thực tế và so sánh cùng đặc tả.

## 17. Đệ quy song song và bộ nhớ đồng thời

Trong một thuật toán chia để trị song song, các bài toán con có thể chạy đồng thời. Khi đó, nhiều cây con cùng hoạt động, và bộ nhớ cực đại có thể gần tổng bộ nhớ của các tác vụ đang chạy.

Nếu hai lời gọi con tuần tự, cha có thể giữ một khung trong lúc xử lý từng nhánh. Nếu chạy song song, cả hai nhánh có thể cùng giữ stack frame, mảng tạm và dữ liệu trung gian.

Vì vậy, phân tích song song cần xét:

- Tổng công việc (work).
- Độ dài đường găng (span).
- Số tác vụ đang hoạt động đồng thời.
- Bộ nhớ của từng tác vụ và dữ liệu dùng chung.
- Chi phí tạo task, đồng bộ và truyền dữ liệu.

Một thuật toán có work \(O(n\log n)\) và span \(O(\log^2 n)\) không tự động dùng bộ nhớ \(O(\log n)\); bộ nhớ phụ thuộc cách lập lịch và số nhánh đang sống cùng lúc.

## 18. Quy trình phân tích một thuật toán đệ quy

Khi nhận mã đệ quy, hãy thực hiện:

1. **Xác định tham số kích thước.** Đầu vào giảm theo \(n\), số bit, số đỉnh hay một đại lượng khác?
2. **Tìm trường hợp cơ sở.** Khi nào hàm dừng và chi phí ở đó là bao nhiêu?
3. **Liệt kê lời gọi con.** Có bao nhiêu lời gọi, kích thước từng lời gọi và chúng chạy tuần tự hay song song?
4. **Đếm công việc ngoài đệ quy.** So sánh, sao chép, cấp phát, kết hợp kết quả tốn bao nhiêu?
5. **Lập hệ thức thời gian.** Viết \(T(n)\) với đúng số nhánh và kích thước con.
6. **Giải hệ thức.** Dùng khai triển, cây đệ quy, thế ngược hoặc định lý Master khi đủ điều kiện.
7. **Tính độ sâu.** Tìm số bước trên đường gọi dài nhất.
8. **Đếm bộ nhớ mỗi khung.** Xem biến cục bộ, mảng tạm và dữ liệu nào còn sống khi gọi con.
9. **Tính bộ nhớ phụ khác.** Memoization, cache, output và cấu trúc dùng chung.
10. **Phân biệt tổng lời gọi với lời gọi đồng thời.** Đặc biệt với cây đệ quy phân nhánh.
11. **Kiểm tra cách cài đặt.** Tail-call optimization, cấp phát mảng con, giải phóng vùng nhớ và song song hóa có thể thay đổi peak memory.
12. **Báo riêng thời gian và bộ nhớ.** Không suy ra bộ nhớ từ số phép toán hoặc số lời gọi tổng.

## 19. Những lỗi thường gặp

**Đồng nhất tổng số lời gọi với độ sâu ngăn xếp.** Cây đệ quy có thể có số nút hàm mũ nhưng đường sâu nhất chỉ dài tuyến tính.

**Nhân số nhánh với bộ nhớ của mỗi nhánh dù các nhánh chạy tuần tự.** Chỉ cộng bộ nhớ của các lời gọi còn sống đồng thời; cần xét thứ tự thực thi.

**Chỉ viết hệ thức thời gian mà quên bộ nhớ.** Một hàm có thời gian \(O(n\log n)\) vẫn có thể dùng \(O(n)\) hoặc \(O(\log n)\) bộ nhớ phụ tùy cách cài đặt.

**Coi mọi lời gọi đệ quy đều dùng \(O(1)\) bộ nhớ.** Một khung có thể giữ mảng, chuỗi hoặc cấu trúc kích thước phụ thuộc \(n\).

**Coi đệ quy đuôi luôn được tối ưu.** Tối ưu phụ thuộc ngôn ngữ và runtime; nếu không được bảo đảm, ngăn xếp vẫn có thể sâu tuyến tính.

**Dùng định lý Master cho hệ thức không đúng dạng.** Các nhánh có thể không cùng kích thước hoặc số lượng thay đổi theo dữ liệu. Cần dùng phương pháp phù hợp.

**Quên bộ nhớ của memoization.** Memoization giảm thời gian bằng cách lưu kết quả; bảng nhớ có thể chiếm \(O(n)\) hoặc lớn hơn.

**Bỏ qua cách cấp phát mảng con.** Sao chép từng bài toán con có thể làm tăng bộ nhớ sống và chi phí thời gian.

**Nhầm peak memory với tổng lượng cấp phát.** Một chương trình có thể cấp phát nhiều byte trong toàn bộ lần chạy nhưng chỉ giữ một lượng nhỏ đồng thời; hoặc ngược lại, giữ một vùng lớn lâu dài.

## 20. Bài tập tự kiểm tra

### Bài 1. Hệ thức thời gian và ngăn xếp

Một hàm gọi đúng một lần hàm con với kích thước \(n-1\), mỗi lời gọi làm \(O(1)\) công việc. Hãy tìm thời gian và bộ nhớ ngăn xếp xấu nhất.

**Gợi ý:** Có \(n\) mức gọi; mỗi mức đóng góp hằng số thời gian và một khung.

### Bài 2. Tổng lời gọi và độ sâu

Một hàm tạo hai lời gọi con trên các bài toán con nhỏ hơn và thực hiện chúng tuần tự. Cây lời gọi đầy đủ có độ sâu \(h\). Hãy so sánh tổng số lời gọi với số khung ngăn xếp cực đại nếu mỗi khung dùng \(O(1)\) bộ nhớ.

**Gợi ý:** Tổng nút có thể là \(\Theta(2^h)\), còn một đường gọi sâu nhất có \(h+1\) khung.

### Bài 3. Fibonacci

Với Fibonacci đệ quy ngây thơ, thời gian là hàm mũ theo \(n\). Vì sao bộ nhớ ngăn xếp vẫn chỉ là \(O(n)\)? Memoization thay đổi thời gian và bộ nhớ thế nào?

**Gợi ý:** Hai nhánh được thực hiện tuần tự; memoization lưu \(O(n)\) kết quả và giảm thời gian xuống \(O(n)\).

### Bài 4. Merge sort

Merge sort có hệ thức thời gian \(T(n)=2T(n/2)+\Theta(n)\). Hãy tìm thời gian, độ sâu ngăn xếp và bộ nhớ phụ nếu dùng một mảng phụ kích thước \(n\) được tái sử dụng.

**Gợi ý:** Có \(\log n\) mức, mỗi mức có tổng công việc \(\Theta(n)\); mảng phụ chiếm \(O(n)\).

### Bài 5. Tail recursion

Một hàm đệ quy đuôi có \(n\) lời gọi lồng nhau. Khi nào bộ nhớ ngăn xếp có thể là \(O(1)\), và khi nào vẫn là \(O(n)\)?

**Gợi ý:** Phụ thuộc runtime có bảo đảm tail-call optimization hay không.

## 21. Kết luận

Phân tích thuật toán đệ quy cần hai hệ thức hoặc lập luận riêng: thời gian phụ thuộc tổng công việc của mọi lời gọi, còn bộ nhớ ngăn xếp phụ thuộc độ sâu và lượng dữ liệu còn sống trong các khung đồng thời. Cây lời gọi giúp đếm tổng công việc; đường dài nhất giúp xác định độ sâu; vòng đời của mảng và trạng thái trung gian quyết định bộ nhớ cực đại.

Khi đánh giá một thuật toán đệ quy, hãy nêu rõ trường hợp cơ sở, số nhánh, kích thước bài toán con, công việc ngoài lời gọi, độ sâu, bộ nhớ mỗi khung và cấu trúc phụ. Sau đó mới kết luận thời gian và bộ nhớ. Cùng một thuật toán có thể có thời gian không đổi về bậc nhưng bộ nhớ khác nhau đáng kể giữa đệ quy, lặp, memoization và thực thi song song.
