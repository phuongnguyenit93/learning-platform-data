# Thuật toán mũ chính xác và việc giảm cơ số hàm mũ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt thuật toán chính xác với thuật toán xấp xỉ.
- Đọc và so sánh các cận thời gian dạng \(O(c^n\operatorname{poly}(n))\).
- Giải thích vì sao giảm cơ số từ \(2\) xuống \(1.9\), hoặc từ \(1.62\) xuống \(1.5\), có thể tạo khác biệt lớn khi \(n\) tăng.
- Phân tích truy hồi phân nhánh và tìm cơ số từ phương trình đặc trưng.
- Dùng kỹ thuật meet-in-the-middle để giảm việc liệt kê \(2^n\) tập con xuống khoảng \(2^{n/2}\).
- Hiểu cách measure-and-conquer dùng một thước đo có trọng số để cải thiện cận phân nhánh.
- Nhận diện vai trò của quy tắc rút gọn, quy hoạch động trên tập con và giới hạn bộ nhớ.
- Phân biệt cận theo kích thước đầu vào với cận theo một tham số.
- Hiểu cách SETH tạo ra rào cản có điều kiện đối với việc giảm cơ số của một số bài toán.
- Đánh giá đúng một tuyên bố cải thiện thuật toán mũ mà không nhầm cận trên với cận dưới.

## 1. Thuật toán chính xác có thể cần thời gian mũ

Một thuật toán chính xác phải trả về đáp án đúng theo đặc tả cho mọi đầu vào hợp lệ. Với bài toán quyết định, nó phải trả đúng Có hoặc Không. Với bài toán tối ưu hóa, nó phải tìm được giá trị tối ưu và một nghiệm đạt giá trị đó nếu cần.

Một số bài toán có thuật toán chính xác đa thức đã biết. Những bài toán khác, đặc biệt nhiều bài toán NP-hard, thường được giải bằng thuật toán chính xác có thời gian tăng theo hàm mũ của kích thước đầu vào.

Ví dụ:

- Thử mọi tập con của \(n\) phần tử cần \(2^n\) trường hợp.
- Thử mọi hoán vị của \(n\) đối tượng cần \(n!\) trường hợp.
- Quy hoạch động trên mọi tập con thường có \(2^n\) trạng thái.
- Một thuật toán phân nhánh có thể tạo ra cây tìm kiếm với số nút tăng theo \(c^n\).

Thời gian mũ không đồng nghĩa thuật toán vô dụng. Nếu \(n\) nhỏ hoặc vừa, một thuật toán chính xác mũ có thể là lựa chọn phù hợp khi cần nghiệm tối ưu, chứng minh không tồn tại nghiệm hoặc xác nhận một phương án.

Điểm quan trọng là tìm cách giảm số trạng thái hoặc số nhánh phải xử lý, từ đó giảm cơ số của hàm mũ.

## 2. Dạng thời gian \(c^n\operatorname{poly}(n)\)

Một thuật toán mũ thường được mô tả bằng:

\[
T(n)=O(c^n n^d)
\]

trong đó:

- \(n\) là kích thước đầu vào hoặc tham số đang phân tích.
- \(c>1\) là cơ số hàm mũ.
- \(d\geq0\) là hằng số biểu diễn số mũ của thừa số đa thức.

Ta cũng có thể viết gọn:

\[
T(n)=O(c^n\operatorname{poly}(n)).
\]

Nếu cùng một tham số \(n\), cơ số \(c\) nhỏ hơn thường tạo ra thời gian tăng chậm hơn đáng kể khi \(n\) lớn.

Ví dụ:

\[
2^n,\qquad 1.9^n,\qquad 1.5^n
\]

đều là hàm mũ. Tuy nhiên, tốc độ tăng của chúng rất khác nhau.

Cần giữ rõ tham số đang được dùng. Một thuật toán \(O(2^k n^3)\) có cơ số 2 theo tham số \(k\), không phải theo toàn bộ kích thước đầu vào \(n\). Nếu \(k\ll n\), thuật toán có thể rất hiệu quả.

## 3. Vì sao giảm cơ số tạo khác biệt lớn?

Xét tỷ số giữa hai thuật toán có thời gian lần lượt là \(c_1^n\) và \(c_2^n\), với \(1<c_1<c_2\):

\[
\frac{c_2^n}{c_1^n}
=
\left(\frac{c_2}{c_1}\right)^n.
\]

Tỷ số này tăng theo hàm mũ. Vì vậy, chênh lệch nhỏ giữa hai cơ số sẽ ngày càng quan trọng khi \(n\) tăng.

Ví dụ:

\[
\frac{2^n}{1.9^n}
=
\left(\frac{2}{1.9}\right)^n.
\]

Khi \(n=100\), tỷ số đã lớn hơn 160. Khi \(n\) tiếp tục tăng, khoảng cách còn lớn hơn nhiều.

Một ví dụ khác:

\[
\frac{2^{100}}{1.5^{100}}
=
\left(\frac43\right)^{100},
\]

là một tỷ số rất lớn, dù hai thuật toán chỉ khác nhau ở cơ số.

Do đó, trong thiết kế thuật toán chính xác, việc giảm cơ số từ 2 xuống 1.9 hoặc 1.6 có thể quan trọng hơn việc giảm một thừa số đa thức nhỏ.

## 4. So sánh cơ số phải giữ nguyên mô hình và tham số

Khi so sánh hai cận, cần kiểm tra:

1. Cùng giải một bài toán và cùng yêu cầu chính xác hay không?
2. Cùng đo theo kích thước đầu vào hay cùng đo theo tham số không?
3. Có cùng giả định về cấu trúc dữ liệu và phép toán không?
4. Có tính cả tiền xử lý, bộ nhớ và chi phí khôi phục nghiệm không?
5. Một cận là worst-case, còn cận kia là kỳ vọng hay không?

Ví dụ, không thể so sánh trực tiếp \(1.5^k n^3\) với \(1.8^n\) nếu \(k\) là một tham số nhỏ có thể khác xa \(n\).

Tương tự, cận \(O(1.5^n)\) kỳ vọng không tương đương với cận worst-case \(O(1.8^n)\). Cần nêu rõ loại bảo đảm.

Một cải thiện cơ số chỉ có ý nghĩa khi các đại lượng được so sánh trong cùng một mô hình và cùng một thước đo đầu vào.

## 5. Vét cạn tập con: cận cơ sở \(2^n\)

Cho \(n\) phần tử và yêu cầu tìm một tập con thỏa điều kiện nào đó, chẳng hạn tổng bằng \(T\).

Mỗi phần tử có hai lựa chọn:

- Chọn phần tử vào tập con.
- Không chọn phần tử vào tập con.

Theo quy tắc nhân, số tập con là:

\[
2\cdot2\cdots2=2^n.
\]

Một thuật toán vét cạn có thể duyệt mọi mặt nạ bit:

~~~text
enumerateSubsets(A):
    n = length(A)

    for mask from 0 to 2^n - 1:
        candidate = empty set

        for i from 0 to n - 1:
            if bit(mask, i) == 1:
                add A[i] to candidate

        if candidate satisfies the condition:
            return candidate

    return NO_SOLUTION
~~~

Có \(2^n\) mặt nạ. Nếu kiểm tra mỗi mặt nạ tốn \(O(n)\), thời gian là:

\[
O(n2^n).
\]

Đây là cận trên của cách vét cạn. Nó chưa chứng minh mọi thuật toán chính xác cho bài toán cần \(2^n\) thời gian.

## 6. Meet-in-the-middle giảm \(2^n\) xuống \(2^{n/2}\)

Meet-in-the-middle chia đầu vào thành hai nửa có kích thước gần bằng nhau, giải một phần trên mỗi nửa rồi ghép kết quả.

Xét Subset Sum: cho các số nguyên \(a_1,\ldots,a_n\) và mục tiêu \(T\), cần xác định có tập con nào có tổng đúng bằng \(T\) không.

Chia các phần tử thành hai nhóm:

\[
A_L,\quad A_R,
\]

mỗi nhóm có khoảng \(n/2\) phần tử.

Sinh tất cả tổng tập con của mỗi nửa:

\[
S_L=\{\text{tổng tập con của }A_L\},
\]

\[
S_R=\{\text{tổng tập con của }A_R\}.
\]

Mỗi tập có tối đa khoảng \(2^{n/2}\) tổng.

Một tập con của toàn bộ đầu vào có tổng \(T\) khi và chỉ khi tồn tại:

\[
x\in S_L,\quad y\in S_R,\quad x+y=T.
\]

Ta có thể sắp xếp \(S_R\), rồi với mỗi \(x\in S_L\), tìm kiếm \(T-x\) bằng tìm kiếm nhị phân.

Pseudocode:

~~~text
meetInTheMiddleSubsetSum(A, T):
    split A into left and right halves

    L = all subset sums of left
    R = all subset sums of right

    sort R

    for x in L:
        if binarySearch(R, T - x):
            return YES

    return NO
~~~

Số tổng được tạo ở mỗi nửa không vượt \(2^{\lceil n/2\rceil}\). Việc sắp xếp và tìm kiếm thêm thừa số đa thức. Do đó:

\[
T(n)=O(2^{n/2}\operatorname{poly}(n)).
\]

Bộ nhớ cũng thường là:

\[
S(n)=O(2^{n/2}).
\]

Thuật toán vẫn chính xác: nó xét đầy đủ mọi tổng có thể của hai nửa và kiểm tra mọi cách ghép tương ứng. Nó giảm cơ số theo số phần tử từ 2 xuống \(\sqrt2\), vì:

\[
2^{n/2}=(\sqrt2)^n.
\]

Đây là một ví dụ điển hình về giảm cơ số bằng cách đổi cấu trúc tìm kiếm.

## 7. Ví dụ số cho meet-in-the-middle

Giả sử \(n=40\).

Vét cạn toàn bộ tập con cần xét:

\[
2^{40}\approx1.1\times10^{12}
\]

tập con.

Meet-in-the-middle chỉ cần tạo hai danh sách, mỗi danh sách có tối đa:

\[
2^{20}=1,048,576
\]

tổng.

Thay vì duyệt khoảng một nghìn tỷ tập con, ta xử lý khoảng một triệu tổng ở mỗi nửa, cộng chi phí sắp xếp và tìm kiếm.

Bảng so sánh:

| Số phần tử \(n\) | Vét cạn \(2^n\) | Mỗi nửa \(2^{n/2}\) |
|---:|---:|---:|
| 20 | 1.048.576 | 1.024 |
| 30 | 1.073.741.824 | 32.768 |
| 40 | 1.099.511.627.776 | 1.048.576 |
| 50 | khoảng \(1.13\times10^{15}\) | 33.554.432 |

Các con số này chỉ đếm trạng thái hoặc tổng tập con, chưa tính thời gian tạo, sắp xếp, tìm kiếm và bộ nhớ. Dù vậy, chúng cho thấy tác động của việc giảm một nửa số mũ.

## 8. Phân nhánh và truy hồi thời gian

Nhiều thuật toán chính xác hoạt động bằng cách chọn một quyết định rồi chia bài toán thành các trường hợp nhỏ hơn.

Nếu một lời gọi kích thước \(n\) tạo hai lời gọi con có kích thước \(n-1\), ta có:

\[
T(n)\leq2T(n-1)+\operatorname{poly}(n).
\]

Bỏ qua thừa số đa thức để xét cơ số hàm mũ, truy hồi này có nghiệm dạng \(O(2^n)\).

Nếu thay vào đó các nhánh giảm kích thước khác nhau:

\[
T(n)\leq T(n-a)+T(n-b)+\operatorname{poly}(n),
\]

với \(a,b>0\), ta có thể tìm một cơ số nhỏ hơn bằng phương pháp branching number.

Giả sử nghiệm có dạng \(T(n)\approx c^n\). Thay vào phần đệ quy:

\[
c^n=c^{n-a}+c^{n-b}.
\]

Chia hai vế cho \(c^n\):

\[
1=c^{-a}+c^{-b}.
\]

Nghiệm \(c>1\) của phương trình này là cơ số đặc trưng của truy hồi.

## 9. Ví dụ truy hồi Fibonacci

Xét:

\[
T(n)\leq T(n-1)+T(n-2)+\operatorname{poly}(n).
\]

Bỏ qua thừa số đa thức trong việc xác định cơ số, đặt \(T(n)=c^n\):

\[
1=c^{-1}+c^{-2}.
\]

Nhân với \(c^2\):

\[
c^2=c+1.
\]

Nghiệm dương lớn hơn 1 là:

\[
\varphi=\frac{1+\sqrt5}{2}\approx1.618.
\]

Vì vậy, nghiệm truy hồi có cận:

\[
T(n)=O(\varphi^n\operatorname{poly}(n)).
\]

So với truy hồi hai nhánh cùng giảm \(n-1\), có cận \(O(2^n\operatorname{poly}(n))\), việc một nhánh giảm hai đơn vị đã làm cơ số giảm từ 2 xuống khoảng 1.618.

Đây là lý do phân tích chính xác mức giảm của từng nhánh quan trọng hơn việc chỉ đếm số nhánh.

## 10. Branching number tổng quát

Xét truy hồi:

\[
T(k)\leq
\sum_{i=1}^{r}T(k-d_i)+\operatorname{poly}(k),
\]

trong đó \(d_i>0\) là mức giảm tham số ở nhánh thứ \(i\).

Ta tìm cơ số \(\alpha>1\) thỏa:

\[
\boxed{
\sum_{i=1}^{r}\alpha^{-d_i}=1.
}
\]

Giá trị \(\alpha\) được gọi là branching number của quy tắc phân nhánh trong mô hình này.

Ví dụ:

| Các mức giảm | Phương trình | Cơ số xấp xỉ |
|---|---|---:|
| \(1,1\) | \(2/\alpha=1\) | 2 |
| \(1,2\) | \(\alpha^{-1}+\alpha^{-2}=1\) | 1,618 |
| \(2,2\) | \(2\alpha^{-2}=1\) | 1,414 |
| \(1,3\) | \(\alpha^{-1}+\alpha^{-3}=1\) | 1,466 |

Các mức giảm lớn hơn làm mỗi nhánh nhỏ hơn và thường giảm branching number.

Nếu mỗi nút còn có chi phí đa thức để chọn nhánh, cập nhật trạng thái hoặc kiểm tra điều kiện, thừa số đa thức được giữ trong cận tổng:

\[
T(k)=O(\alpha^k\operatorname{poly}(k)).
\]

Phải bảo đảm mọi nhánh được liệt kê đều bao phủ các khả năng cần thiết để thuật toán chính xác.

## 11. Ví dụ: Vertex Cover với truy hồi Fibonacci

Bài toán Vertex Cover: cho đồ thị \(G=(V,E)\), cần tìm tập đỉnh \(C\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\). Bài toán quyết định hỏi có vertex cover kích thước không quá \(k\) hay không.

Một thuật toán phân nhánh chọn đỉnh \(v\) có bậc ít nhất 2:

- Nhánh 1: chọn \(v\) vào cover. Khi đó xóa \(v\) và giảm ngân sách \(k\) đi 1.
- Nhánh 2: không chọn \(v\). Khi đó tất cả láng giềng của \(v\) phải được chọn; vì bậc \(v\geq2\), ngân sách giảm ít nhất 2.

Các quy tắc tiền xử lý xử lý đỉnh cô lập và đỉnh bậc 1 trước khi phân nhánh.

Truy hồi theo ngân sách còn lại là:

\[
T(k)\leq T(k-1)+T(k-2)+\operatorname{poly}(n).
\]

Do đó:

\[
T(k)=O(\varphi^k\operatorname{poly}(n)).
\]

Đây là thuật toán chính xác theo tham số \(k\). Nếu \(k\) nhỏ, nó có thể nhanh ngay cả khi số đỉnh \(n\) lớn.

Nếu chỉ biết \(k\leq n\), ta cũng có cận thô \(O(\varphi^n\operatorname{poly}(n))\), nhưng cận theo \(k\) thường thể hiện rõ lợi ích tham số hóa hơn.

## 12. Measure-and-conquer: dùng thước đo có trọng số

Trong một thuật toán phân nhánh, kích thước đầu vào \(n\) không phải lúc nào cũng mô tả đúng tiến triển.

Một nhánh có thể loại bỏ nhiều đỉnh nhưng để lại các thành phần khó; nhánh khác loại bỏ ít đỉnh nhưng làm cấu trúc còn lại đơn giản đáng kể.

Measure-and-conquer giải quyết vấn đề này bằng cách định nghĩa một thước đo \(\mu(I)\) cho trạng thái \(I\), thay vì chỉ dùng số phần tử.

Ví dụ:

\[
\mu(I)=
w_1n_1+w_2n_2+\cdots+w_rn_r,
\]

trong đó \(n_j\) đếm số đối tượng thuộc loại \(j\), còn \(w_j\) là trọng số được chọn.

Nếu nhánh thứ \(i\) làm thước đo giảm ít nhất \(\Delta_i\), ta có:

\[
T(\mu)\leq
\sum_iT(\mu-\Delta_i)+\operatorname{poly}(n).
\]

Cơ số \(\alpha\) được xác định bởi:

\[
\sum_i\alpha^{-\Delta_i}=1.
\]

Bằng cách chọn trọng số hợp lý, ta có thể chứng minh mỗi nhánh giảm thước đo nhiều hơn so với phân tích chỉ đếm số đỉnh, từ đó thu được cận cơ số tốt hơn.

Thước đo phải không âm, giảm trong mọi nhánh và bị chặn trên bởi một hàm của kích thước đầu vào. Nếu không, cận theo \(\mu\) không chuyển thành cận theo \(n\).

## 13. Quy tắc rút gọn trước khi phân nhánh

Trước khi tạo nhánh, thuật toán chính xác thường áp dụng các quy tắc rút gọn để loại bỏ phần việc không cần thiết.

Ví dụ trong Vertex Cover:

- Đỉnh cô lập không cần nằm trong cover.
- Với đỉnh bậc 1 có láng giềng \(u\), tồn tại một cover tối ưu chứa \(u\): nếu một cover chứa \(v\) nhưng không chứa \(u\), có thể thay \(v\) bằng \(u\) mà không tăng kích thước. Vì vậy có thể chọn \(u\), xóa các cạnh kề \(u\) đã được phủ và tiếp tục trên đồ thị còn lại.
- Nếu một đỉnh có bậc vượt quá ngân sách \(k\), mọi cover kích thước không quá \(k\) phải chứa đỉnh đó.
- Các thành phần liên thông độc lập có thể được giải riêng và ghép nghiệm.

Một quy tắc rút gọn hợp lệ phải bảo toàn khả năng tồn tại nghiệm theo ngân sách hoặc bảo toàn giá trị tối ưu theo đúng đặc tả.

Nếu sau rút gọn kích thước và tham số giảm đáng kể, cây tìm kiếm nhỏ hơn. Tuy nhiên, không được chỉ quan sát thực nghiệm rồi giả định mọi đầu vào đều được rút gọn nhiều; cận worst-case phải chứng minh mức giảm tối thiểu.

## 14. Quy hoạch động trên tập con: từ \(n!\) xuống \(2^n\)

Một số bài toán tối ưu có thể được giải bằng cách lưu trạng thái theo tập con.

Ví dụ bài toán người du lịch (TSP): tìm chu trình có tổng trọng số nhỏ nhất đi qua mỗi thành phố đúng một lần rồi quay về điểm xuất phát.

Vét cạn mọi thứ tự thăm thành phố cần khoảng \(n!\) hoán vị.

Thuật toán Held–Karp dùng trạng thái:

\[
DP[S][j]
\]

là chi phí nhỏ nhất của một đường đi bắt đầu tại thành phố gốc, đi qua đúng tập thành phố \(S\) và kết thúc tại \(j\).

Giả sử thành phố gốc là \(0\), và \(S\) là tập con của các thành phố còn lại, không chứa \(0\). Với mỗi \(j\ne0\), trạng thái cơ sở là:

\[
DP[\{j\}][j]=w_{0j}.
\]

Chuyển trạng thái:

\[
DP[S][j]
=
\min_{i\in S\setminus\{j\}}
\left(DP[S\setminus\{j\}][i]+w_{ij}\right).
\]

Có \(2^n\) tập con và tối đa \(n\) lựa chọn điểm cuối. Mỗi chuyển trạng thái xét tối đa \(n\) thành phố trước đó. Vì vậy:

\[
T(n)=O(n^2 2^n),
\]

\[
S(n)=O(n2^n).
\]

Sau khi tính các trạng thái cho tập tất cả thành phố không phải gốc, chi phí chu trình là:

\[
\min_{j\ne0}\left(DP[V\setminus\{0\}][j]+w_{j0}\right).
\]

Biểu thức này thêm \(O(n)\) công việc, không làm thay đổi bậc thời gian hoặc bộ nhớ.

So với vét cạn \(n!\), quy hoạch động giảm số trạng thái xuống \(2^n\) nhân một thừa số đa thức.

Đây không phải lúc nào cũng là giảm cơ số từ \(c^n\) sang \(d^n\) với cùng dạng biểu diễn, nhưng nó là một cải thiện mạnh trong số lượng trạng thái mũ.

## 15. Chọn đúng biểu diễn trạng thái

Cải thiện thuật toán mũ thường đến từ việc tìm một biểu diễn trạng thái không lặp lại công việc.

Trong quy hoạch động:

- Nhiều nhánh tìm kiếm khác nhau có thể đi đến cùng một trạng thái con.
- Nếu kết quả của trạng thái chỉ phụ thuộc vào thông tin được lưu trong khóa trạng thái, ta chỉ cần giải một lần.
- Memoization lưu kết quả để tái sử dụng.
- Bottom-up DP tính các trạng thái theo thứ tự phụ thuộc.

Tuy nhiên, trạng thái phải chứa đủ thông tin để bảo đảm tính tối ưu con. Nếu hai tình huống có tương lai khả thi khác nhau nhưng bị gộp thành một trạng thái, thuật toán có thể sai.

Ví dụ, với TSP, chỉ lưu tập thành phố đã thăm mà không lưu thành phố cuối cùng là chưa đủ, vì chi phí nối tiếp phụ thuộc vào điểm cuối.

Một thiết kế trạng thái tốt giúp giảm số lời gọi trùng lặp mà vẫn giữ tính chính xác.

## 16. Branch-and-bound: giảm tìm kiếm bằng cận

Branch-and-bound là phương pháp tìm nghiệm tối ưu bằng cách phân nhánh không gian nghiệm và dùng cận để loại bỏ những nhánh không thể cải thiện nghiệm tốt nhất hiện có.

Với bài toán tối thiểu hóa:

- Một nghiệm khả thi đã biết cung cấp upper bound cho giá trị tối ưu.
- Một cận dưới cho nhánh hiện tại có thể chứng minh nhánh không thể tốt hơn nghiệm tốt nhất.
- Nếu cận dưới của nhánh không nhỏ hơn upper bound hiện tại, có thể loại nhánh.

Với bài toán tối đa hóa, vai trò cận trên và cận dưới đổi tương ứng.

Branch-and-bound vẫn là thuật toán chính xác nếu mọi nhánh bị loại đều được chứng minh không chứa nghiệm tốt hơn. Nó có thể giảm mạnh số nút trong thực tế.

Tuy nhiên, nếu không có chứng minh về mức cắt tỉa trong trường hợp xấu nhất, không thể kết luận cơ số worst-case đã giảm. Một heuristic tốt thường xuyên cắt được nhiều nhánh không đồng nghĩa nó luôn cắt được một tỷ lệ cố định trên mọi đầu vào.

## 17. Cải thiện cơ số và thừa số đa thức

Giả sử hai thuật toán có cận:

\[
T_1(n)=O(1.8^n n^5),
\]

\[
T_2(n)=O(1.9^n n^2).
\]

Thuật toán thứ nhất có cơ số nhỏ hơn nhưng thừa số đa thức lớn hơn. Với \(n\) đủ lớn, cơ số nhỏ hơn sẽ chi phối.

Tỷ số phần hàm mũ và đa thức là:

\[
\frac{1.9^n n^2}{1.8^n n^5}
=
\left(\frac{1.9}{1.8}\right)^n\frac1{n^3}.
\]

Thừa số mũ cuối cùng thắng mọi thừa số đa thức cố định. Nhưng ở kích thước nhỏ, thuật toán có cơ số thấp hơn chưa chắc chạy nhanh hơn do hằng số ẩn và chi phí cài đặt.

Một tính chất hữu ích là nếu \(1<c_1<c_2\), thì với mọi \(d\) cố định:

\[
n^d c_1^n=O(c_2^n).
\]

Điều này giải thích vì sao cơ số thường được dùng để so sánh bậc tăng trưởng tiệm cận, trong khi thừa số đa thức vẫn quan trọng trong thực nghiệm.

## 18. Thời gian và bộ nhớ có thể đánh đổi

Một thuật toán giảm thời gian bằng cách lưu nhiều trạng thái có thể cần bộ nhớ mũ.

Ví dụ meet-in-the-middle:

- Tạo khoảng \(2^{n/2}\) tổng ở mỗi nửa.
- Lưu và sắp xếp một danh sách có kích thước mũ.
- Đổi lại, tránh duyệt toàn bộ \(2^n\) tập con.

Một thuật toán quy hoạch động có thể giảm số lần tính lặp nhưng cần bảng \(2^n\) trạng thái.

Khi chọn thuật toán, phải xét cả:

\[
T(n)\quad\text{và}\quad S(n).
\]

Một cận thời gian \(O(1.5^n)\) có thể không dùng được nếu bộ nhớ \(O(1.5^n)\) vượt dung lượng máy. Trong trường hợp đó, thuật toán có bộ nhớ nhỏ hơn nhưng thời gian lớn hơn có thể phù hợp hơn.

Các kỹ thuật giảm bộ nhớ gồm:

- Lưu hai lớp DP thay vì toàn bộ bảng nếu chỉ cần giá trị cuối.
- Duyệt trạng thái theo thứ tự để giải phóng trạng thái cũ.
- Dùng tìm kiếm sâu và hoàn tác trạng thái.
- Chia nhỏ bài toán và tạo kết quả theo lô.
- Dùng cấu trúc dữ liệu nén nếu trạng thái có tính thưa.

Mỗi tối ưu hóa bộ nhớ phải giữ đủ thông tin để khôi phục nghiệm nếu bài toán yêu cầu xuất nghiệm, không chỉ giá trị tối ưu.

## 19. Cơ số theo tham số khác cơ số theo kích thước đầu vào

Một thuật toán tham số hóa có thể có thời gian:

\[
T(n,k)=O(c^k n^d),
\]

trong đó \(k\) là tham số đo một khía cạnh khó của đầu vào, còn \(n\) là kích thước tổng thể.

Ví dụ Vertex Cover có thuật toán:

\[
O(\varphi^k\operatorname{poly}(n)).
\]

Nếu \(k\) nhỏ, thuật toán có thể chạy tốt dù \(n\) lớn.

Không nên gọi đây là \(O(\varphi^n)\) nếu phân tích thực sự dùng \(k\). Cũng không nên kết luận thuật toán đa thức theo toàn bộ đầu vào khi \(k\) có thể tăng tuyến tính theo \(n\).

Cần nêu:

- Tham số là gì.
- Cận có dạng \(f(k)n^d\) hay không.
- \(k\) có thể lớn đến mức nào.
- Thuật toán có cận worst-case hay kỳ vọng.

## 20. SETH và giới hạn có điều kiện của việc giảm cơ số

Strong Exponential Time Hypothesis (SETH) là giả thuyết cho rằng với mọi \(\varepsilon>0\), tồn tại một \(k\) đủ lớn sao cho \(k\)-SAT không có thuật toán tất định thời gian:

\[
O((2-\varepsilon)^n),
\]

với \(n\) là số biến.

SETH chưa được chứng minh. Nếu chấp nhận giả thuyết này, nó tạo ra rào cản có điều kiện đối với việc giảm cơ số của một số thuật toán chính xác.

Ví dụ, nếu một quy dẫn từ \(k\)-SAT sang bài toán đích giữ số biến hoặc tham số chỉ tăng theo một hệ số kiểm soát được, ta có thể suy ra rằng một thuật toán cơ số quá nhỏ cho bài toán đích sẽ dẫn đến thuật toán vi phạm SETH cho \(k\)-SAT.

Nhưng cần kiểm tra mức tăng tham số qua quy dẫn. Một quy dẫn đa thức có thể làm kích thước tăng từ \(n\) lên \(n^3\), không đủ để truyền trực tiếp cận cơ số theo \(n\).

SETH không nói mọi bài toán NP-hard đều cần cơ số 2. Nó chỉ tạo ra các rào cản có điều kiện cho những bài toán và tham số có quy dẫn phù hợp.

## 21. Cận trên tốt hơn không chứng minh cận dưới tối ưu

Nếu tìm được thuật toán \(O(1.7^n)\), ta đã chứng minh một cận trên tốt hơn thuật toán \(O(2^n)\), nếu cả hai dùng cùng tham số và cùng mô hình.

Nhưng không thể kết luận \(1.7^n\) là tối ưu chỉ vì chưa biết thuật toán tốt hơn.

Để nói cơ số là tối ưu, cần một cận dưới phù hợp. Cận dưới có thể là:

- Vô điều kiện trong một mô hình tính toán cụ thể.
- Có điều kiện dưới ETH hoặc SETH.
- Cận dưới theo một mô hình hạn chế như mạch, truy vấn hoặc phép toán.
- Cận dưới theo tham số với giả định rõ ràng.

Một kết quả thuật toán thường có dạng:

\[
\text{Upper bound: }O(c^n\operatorname{poly}(n)).
\]

Một kết quả độ khó có dạng:

\[
\text{Lower bound: không có }O(d^n\operatorname{poly}(n))
\]

dưới một giả thuyết hoặc mô hình nào đó. Hai phát biểu phải được chứng minh riêng.

## 22. Đo thực nghiệm các thuật toán mũ

Với thuật toán mũ, tăng kích thước đầu vào một lượng nhỏ có thể làm thời gian tăng rất mạnh. Vì vậy, thí nghiệm cần được thiết kế cẩn thận.

Nên đo:

- Thời gian tổng và thời gian cho từng giai đoạn.
- Số trạng thái được tạo.
- Số nút phân nhánh.
- Số nhánh bị cắt bởi bound.
- Số trạng thái trùng được memoization loại bỏ.
- Bộ nhớ đỉnh.
- Kích thước đầu vào lớn nhất giải xong trong giới hạn thời gian.
- Ảnh hưởng của phân bố và cấu trúc đầu vào.

Để ước lượng cơ số thực nghiệm, có thể so sánh thời gian khi tăng \(n\) thêm một đơn vị. Nếu mô hình gần \(T(n)\approx Cc^n n^d\), tỷ số:

\[
\frac{T(n+1)}{T(n)}
\]

tiến gần \(c\) khi \(n\) đủ lớn và thừa số đa thức biến đổi chậm. Tuy nhiên, dữ liệu hữu hạn, cache, bộ nhớ và các nhánh không đồng đều có thể làm tỷ số dao động.

Không nên suy ra một cận worst-case chỉ từ vài bộ dữ liệu thực nghiệm.

## 23. Ví dụ so sánh ba chiến lược chính xác

Xét một bài toán có thể giải bằng ba cách:

| Chiến lược | Cận thời gian minh họa | Bộ nhớ | Đặc điểm |
|---|---:|---:|---|
| Vét cạn mọi tập con | \(O(2^n\operatorname{poly}(n))\) | Có thể \(O(n)\) nếu duyệt tuần tự | Đơn giản, không cần lưu toàn bộ trạng thái |
| Meet-in-the-middle | \(O(2^{n/2}\operatorname{poly}(n))\) | \(O(2^{n/2})\) | Cơ số theo \(n\) nhỏ hơn, cần danh sách lớn |
| DP theo tổng mục tiêu \(T\) | \(O(nT)\) | \(O(T)\) | Giả đa thức, tốt khi \(T\) nhỏ |

Không có chiến lược nào luôn tốt nhất:

- Nếu \(n\) nhỏ và bộ nhớ hạn chế, vét cạn có thể phù hợp.
- Nếu \(n\) vừa và bộ nhớ đủ, meet-in-the-middle có thể vượt trội.
- Nếu \(T\) nhỏ so với \(2^{n/2}\), DP giả đa thức có thể nhanh hơn.
- Nếu đầu vào có cấu trúc đặc biệt, quy tắc rút gọn hoặc phân nhánh có thể hiệu quả hơn cả ba.

Lựa chọn nên dựa trên tham số thật sự chi phối chi phí và tài nguyên sẵn có.

## 24. Quy trình phân tích và cải thiện cơ số

Khi tối ưu một thuật toán chính xác mũ, hãy thực hiện:

1. Xác định bài toán, yêu cầu chính xác và tham số đang đo.
2. Viết cận cơ sở của thuật toán hiện tại.
3. Tách số trạng thái, số nhánh, chi phí mỗi nút và bộ nhớ.
4. Tìm các trạng thái trùng có thể gộp bằng memoization hoặc DP.
5. Xem xét chia đôi đầu vào bằng meet-in-the-middle.
6. Thiết kế quy tắc rút gọn bảo toàn nghiệm.
7. Chọn quy tắc phân nhánh làm giảm tham số nhiều nhất có thể.
8. Viết truy hồi cho mọi nhánh và giải phương trình branching number.
9. Nếu kích thước không phản ánh tiến triển, xây dựng thước đo có trọng số.
10. Tính cả chi phí đa thức ở mỗi trạng thái.
11. Kiểm tra bộ nhớ có chịu được số trạng thái hay không.
12. Phân biệt cận theo \(n\) với cận theo tham số \(k\).
13. So sánh cơ số trong cùng một mô hình và cùng loại bảo đảm.
14. Kiểm tra cận dưới hoặc giả thuyết như SETH trước khi tuyên bố tối ưu.
15. Đo trên nhiều cấu trúc đầu vào và ghi lại số nút, trạng thái, thời gian, bộ nhớ.

## 25. Những lỗi thường gặp

- **Nói giảm cơ số từ 2 xuống 1.9 là thành đa thức.** Cả hai vẫn là thời gian mũ.
- **So sánh hai cơ số trên hai tham số khác nhau.** Phải nêu rõ \(n\), \(k\) hoặc thước đo tương ứng.
- **Đếm số nhánh mà bỏ qua mức giảm mỗi nhánh.** Truy hồi phụ thuộc cả số nhánh lẫn kích thước con.
- **Dùng branching number mà không chứng minh mức giảm.** Mỗi \(\Delta_i\) phải được bảo đảm trong mọi trạng thái thuộc trường hợp phân tích.
- **Coi meet-in-the-middle là không tốn bộ nhớ.** Danh sách \(2^{n/2}\) tổng vẫn là bộ nhớ mũ.
- **Nhầm cận trên với cận dưới.** Tìm được thuật toán \(O(1.7^n)\) không chứng minh mọi thuật toán cần ít nhất \(1.7^n\).
- **Coi branch-and-bound luôn cải thiện worst-case.** Hiệu quả cắt tỉa trên dữ liệu thử không phải chứng minh tiệm cận.
- **Bỏ qua thừa số đa thức.** Cơ số là quan trọng về lâu dài, nhưng hằng số và số mũ đa thức vẫn ảnh hưởng kích thước thực tế.
- **Nhầm thuật toán theo tham số với thuật toán theo toàn bộ đầu vào.** Cận \(c^k n^d\) phụ thuộc vào \(k\).
- **Dùng SETH như định lý.** Đây là giả thuyết, nên mọi cận suy ra phải được ghi là có điều kiện.
- **Bỏ qua yêu cầu khôi phục nghiệm.** Lưu giá trị tối ưu ít bộ nhớ hơn có thể không đủ để xuất nghiệm.
- **Suy ra cơ số từ một vài phép đo.** Thực nghiệm hữu ích để đánh giá nhưng không thay thế chứng minh worst-case.

## 26. Tự kiểm tra

### Câu 1

Hai thuật toán có thời gian \(O(2^n)\) và \(O(1.8^n)\). Cả hai thuộc loại thời gian nào?

**Đáp án:** Cả hai đều là thời gian mũ. Thuật toán thứ hai có cơ số nhỏ hơn nên tăng chậm hơn về tiệm cận khi cùng tham số \(n\).

### Câu 2

Vì sao meet-in-the-middle có thể giảm \(2^n\) xuống \(2^{n/2}\) cho Subset Sum?

**Đáp án:** Chia đầu vào thành hai nửa, liệt kê tổng tập con của mỗi nửa rồi tìm hai tổng có tổng bằng mục tiêu. Mỗi danh sách chỉ có khoảng \(2^{n/2}\) phần tử.

### Câu 3

Với truy hồi \(T(n)\leq T(n-1)+T(n-2)+\operatorname{poly}(n)\), cơ số đặc trưng là bao nhiêu?

**Đáp án:** Cơ số \(\varphi=(1+\sqrt5)/2\approx1.618\), vì nó thỏa \(1=\varphi^{-1}+\varphi^{-2}\).

### Câu 4

Trong Vertex Cover, vì sao nhánh không chọn đỉnh \(v\) có thể giảm ngân sách ít nhất 2 khi bậc \(v\geq2\)?

**Đáp án:** Nếu không chọn \(v\), mọi láng giềng của \(v\) phải được chọn để phủ các cạnh kề \(v\). Có ít nhất hai láng giềng, nên ngân sách giảm ít nhất 2.

### Câu 5

Thuật toán \(O(\varphi^k n^3)\) có phải luôn là thuật toán đa thức theo kích thước đầu vào \(n\) không?

**Đáp án:** Không. Đây là cận theo tham số \(k\). Nếu \(k\) có thể tăng tuyến tính theo \(n\), thành phần \(\varphi^k\) vẫn là hàm mũ theo \(n\).

### Câu 6

SETH có chứng minh vô điều kiện rằng không thuật toán nào có thể giảm cơ số cho mọi bài toán NP-hard không?

**Đáp án:** Không. SETH là giả thuyết và chỉ tạo ra cận dưới có điều kiện cho các bài toán có quy dẫn và tham số phù hợp. Nó không áp dụng đồng loạt cho mọi bài toán NP-hard.

## Kết luận

Thuật toán chính xác mũ vẫn có thể hữu ích khi kích thước đầu vào vừa phải, và việc giảm cơ số thường là mục tiêu quan trọng của thiết kế thuật toán. Meet-in-the-middle chia đôi không gian tìm kiếm để giảm \(2^n\) xuống khoảng \(2^{n/2}\); phân nhánh có truy hồi \(T(k)\leq T(k-1)+T(k-2)\) tạo cơ số Fibonacci \(\varphi\); measure-and-conquer cải thiện phân tích bằng thước đo có trọng số; còn quy hoạch động trên tập con gộp các trạng thái trùng để thay vét cạn hoán vị bằng \(2^n\) nhân đa thức. Mọi cải thiện phải giữ tính chính xác, tính cả bộ nhớ và chi phí mỗi trạng thái, đồng thời so sánh trên cùng tham số. Một cận trên với cơ số nhỏ hơn chưa chứng minh tính tối ưu; các rào cản cơ số thường cần cận dưới riêng hoặc giả thuyết có điều kiện như SETH.
