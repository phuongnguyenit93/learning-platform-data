# Las Vegas: bảo đảm đúng và thời gian thực hiện ngẫu nhiên

Thuật toán Las Vegas sử dụng lựa chọn ngẫu nhiên trong quá trình thực hiện, nhưng kết quả mà nó trả về luôn đúng. Ngẫu nhiên ảnh hưởng đến đường đi thực thi và thời gian chạy, không làm giảm độ tin cậy của đáp án. Một lần chạy có thể nhanh, lần khác chậm; vì vậy, ta mô tả hiệu năng bằng biến ngẫu nhiên \(T(x,R)\), trong đó \(x\) là đầu vào cố định và \(R\) là các lựa chọn ngẫu nhiên.

Sắp xếp nhanh ngẫu nhiên (randomized Quicksort) là ví dụ tiêu biểu. Thuật toán chọn pivot ngẫu nhiên, nhưng dù chọn pivot nào, phép phân hoạch và các lời gọi đệ quy vẫn sắp xếp đúng. Thời gian kỳ vọng trên một đầu vào cố định là \(\Theta(n\log n)\), trong khi một chuỗi lựa chọn pivot rất xấu vẫn có thể làm thời gian đạt \(\Theta(n^2)\). Đây là điểm cốt lõi của Las Vegas: bảo đảm đúng được tách khỏi thời gian thực hiện.

Bài học thuộc chương **Thuật toán ngẫu nhiên** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần sử dụng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Định nghĩa thuật toán Las Vegas và mô hình hóa thời gian chạy bằng biến ngẫu nhiên.
- Phân biệt bảo đảm đúng của Las Vegas với xác suất sai của Monte Carlo.
- Phân biệt kỳ vọng theo lựa chọn ngẫu nhiên với trung bình theo phân bố đầu vào.
- Phân tích randomized Quicksort bằng truy hồi kỳ vọng và số lần so sánh.
- Phân biệt thời gian kỳ vọng với cận xấu nhất của một lần chạy.
- Đọc và sử dụng cận xác suất đơn giản cho thời gian chạy.
- Nhận diện vai trò của giả định đầu vào cố định, bộ sinh số ngẫu nhiên và mô hình đối thủ.

## 1. Ngẫu nhiên nằm ở đâu trong thuật toán?

Một thuật toán tất định luôn đưa ra cùng các quyết định khi nhận cùng một đầu vào và cùng trạng thái ban đầu. Thuật toán ngẫu nhiên có thể rút thăm, chọn một chỉ số ngẫu nhiên, xáo trộn dữ liệu hoặc dùng một cấu trúc được tạo bằng các lựa chọn ngẫu nhiên.

Ta mô hình hóa:

- \(x\): đầu vào của thuật toán.
- \(R\): chuỗi bit ngẫu nhiên hoặc các kết quả rút thăm.
- \(A(x;R)\): lần chạy của thuật toán trên đầu vào \(x\) với lựa chọn ngẫu nhiên \(R\).
- \(T(x;R)\): thời gian chạy của lần thực hiện đó.
- \(Y(x;R)\): kết quả thuật toán trả về.

Với đầu vào \(x\) được giữ cố định, thay đổi \(R\) có thể làm thay đổi số bước, nhánh được chọn hoặc cấu trúc trung gian. Las Vegas bảo đảm rằng mọi kết quả được trả về đều thỏa đặc tả bài toán; điều thay đổi giữa các lần chạy là chi phí thực hiện.

Một thuật toán Las Vegas cần có các tính chất:

1. **Tính đúng:** nếu thuật toán trả về kết quả, kết quả đó đúng với đầu vào.
2. **Tính dừng:** thuật toán kết thúc với xác suất 1 trong mô hình xác suất đang xét.
3. **Thời gian kỳ vọng hữu hạn:** trong phân tích hiệu năng thông thường, kỳ vọng thời gian chạy là hữu hạn.

Một số định nghĩa cho phép có các chuỗi ngẫu nhiên xác suất bằng 0 khiến thuật toán không dừng. Điều quan trọng là xác suất không kết thúc bằng 0 và kỳ vọng thời gian cần được nêu rõ. Trong cài đặt thực tế, bộ sinh số ngẫu nhiên giả và giới hạn tài nguyên cũng phải được xem xét.

## 2. Las Vegas và Monte Carlo

Hai họ thuật toán ngẫu nhiên thường gặp khác nhau ở nơi đặt rủi ro:

| Thuộc tính | Las Vegas | Monte Carlo |
|---|---|---|
| Kết quả khi trả về | Luôn đúng | Có thể sai với xác suất bị chặn |
| Đại lượng ngẫu nhiên chính | Thời gian hoặc số bước | Tính đúng của kết quả |
| Mục tiêu phân tích | Thời gian kỳ vọng, đuôi phân bố | Xác suất sai và thời gian |
| Ví dụ điển hình | Randomized Quicksort | Kiểm tra nguyên tố Miller–Rabin với số vòng hữu hạn |

Trong Las Vegas, một lần chạy chậm vẫn trả về đáp án đúng. Trong Monte Carlo, một lần chạy có thể rất nhanh nhưng đáp án có một xác suất sai khác 0.

### 2.1. Vì sao Quicksort ngẫu nhiên là Las Vegas?

Quicksort chọn một pivot, phân hoạch các phần tử thành những phần nhỏ hơn và lớn hơn pivot, rồi sắp xếp đệ quy hai phần. Với bất kỳ pivot nào, nếu phép phân hoạch đúng và các lời gọi con sắp xếp đúng, kết quả cuối cùng vẫn có thứ tự.

Pivot xấu chỉ làm hai bài toán con mất cân bằng, khiến thời gian tăng. Nó không làm thuật toán trả về một thứ tự sai.

### 2.2. Một kiểm tra ngẫu nhiên chưa chắc là Las Vegas

Nếu thuật toán lấy mẫu một vài phần tử rồi kết luận một thuộc tính mà không xác minh đầy đủ, nó có thể đưa ra kết luận sai. Khi đó thuật toán có thể thuộc Monte Carlo.

Muốn có một thuật toán Las Vegas từ một quy trình thử nghiệm, cần một bộ kiểm chứng xác định và đủ mạnh để xác nhận mọi kết quả được chấp nhận. Nếu kiểm chứng chỉ có thể phát hiện một số lỗi hoặc cũng có xác suất sai, bảo đảm Las Vegas chưa được thiết lập.

## 3. Kỳ vọng thời gian trên đầu vào cố định

Với đầu vào \(x\) cố định, thời gian \(T(x;R)\) là biến ngẫu nhiên do \(R\) quyết định. Thời gian kỳ vọng:

\[
\mathbb{E}_R[T(x;R)]
=\sum_r \Pr(R=r)\,T(x;r)
\]

trong trường hợp \(R\) có miền rời rạc. Với biến ngẫu nhiên liên tục, tổng được thay bằng tích phân.

Một bảo đảm thường được quan tâm là:

\[
\max_{x\in\mathcal I_n}
\mathbb{E}_R[T(x;R)]
=O(f(n))
\]

Trong đó \(\mathcal I_n\) là tập đầu vào có kích thước \(n\). Công thức này có nghĩa: với mọi đầu vào kích thước \(n\), lấy kỳ vọng theo ngẫu nhiên của thuật toán, rồi xét đầu vào bất lợi nhất. Đây là cận thời gian kỳ vọng trong trường hợp xấu nhất theo đầu vào.

Không được nhầm công thức đó với:

\[
\mathbb{E}_{X,R}[T(X;R)]
\]

trong đó \(X\) cũng là biến ngẫu nhiên theo một phân bố đầu vào. Biểu thức thứ hai phụ thuộc phân bố đầu vào và là một dạng phân tích trung bình theo đầu vào.

### 3.1. Ví dụ về đầu vào cố định

Một mảng đã được sắp xếp tăng dần vẫn là đầu vào cố định. Randomized Quicksort chọn pivot ngẫu nhiên từ các vị trí hiện tại. Vì pivot không bị buộc phải là phần tử đầu hoặc cuối, thời gian kỳ vọng vẫn là \(\Theta(n\log n)\) trên mảng đã sắp xếp.

Quicksort tất định luôn chọn phần tử đầu làm pivot có thể chạy \(\Theta(n^2)\) trên chính đầu vào đó. Randomization thay đổi phân bố các lần chạy, không cần giả định người dùng cung cấp dữ liệu ngẫu nhiên.

## 4. Randomized Quicksort

Quicksort sắp xếp đoạn \(A[lo..hi]\) bằng cách chọn pivot, phân hoạch đoạn và xử lý hai phía.

Mã giả:

~~~text
RANDOMIZED-QUICKSORT(A, lo, hi):
    if lo >= hi:
        return

    p = random integer from lo to hi
    swap A[p] with A[hi]
    q = PARTITION(A, lo, hi)

    RANDOMIZED-QUICKSORT(A, lo, q - 1)
    RANDOMIZED-QUICKSORT(A, q + 1, hi)
~~~

Thủ tục phân hoạch dùng pivot ở cuối đoạn, di chuyển các phần tử nhỏ hơn hoặc bằng pivot về một phía và đặt pivot vào vị trí cuối cùng của nó trong thứ tự đã sắp xếp.

Nếu các khóa phân biệt, pivot được chọn đều từ \(n\) phần tử nên mỗi phần tử có xác suất \(1/n\) trở thành pivot. Sau khi phân hoạch, pivot không còn thuộc hai bài toán con.

Với dữ liệu có nhiều khóa trùng nhau, cần quy định cách phân hoạch phù hợp, thường là phân hoạch ba vùng: nhỏ hơn, bằng và lớn hơn pivot. Phân hoạch hai phía không phù hợp có thể tạo ra các đoạn con rất mất cân bằng khi nhiều khóa bằng nhau. Dù dùng cách nào, tính đúng đắn của phép phân hoạch phải được chứng minh riêng.

## 5. Tính đúng đắn không phụ thuộc pivot

Giả sử đoạn đầu vào cần sắp xếp là \(A[lo..hi]\). Sau phân hoạch, pivot \(p\) nằm tại vị trí \(q\), và:

- Mọi phần tử ở bên trái pivot không lớn hơn pivot.
- Mọi phần tử ở bên phải pivot không nhỏ hơn pivot.
- Hai đoạn con chứa đúng các phần tử còn lại, không mất hoặc nhân đôi phần tử.

Nếu hai lời gọi đệ quy sắp xếp đúng hai đoạn con, kết quả của đoạn trái đứng trước pivot và kết quả đoạn phải đứng sau pivot. Ghép ba phần này tạo thành một đoạn đã sắp xếp.

Trường hợp cơ sở là đoạn có không quá một phần tử, vốn đã có thứ tự. Quy nạp theo độ dài đoạn chứng minh Quicksort đúng.

Điểm quan trọng là lập luận không dùng giả thiết pivot phải nằm gần trung vị. Pivot có thể là phần tử nhỏ nhất hoặc lớn nhất; khi đó hiệu năng xấu nhưng các điều kiện phân hoạch và tính đúng đắn vẫn giữ nguyên.

## 6. Truy hồi thời gian có điều kiện theo pivot

Giả sử các khóa phân biệt và đoạn hiện tại có \(n\) phần tử. Nếu pivot có hạng \(r\), với \(r\) chạy từ 0 đến \(n-1\), hai đoạn con có kích thước:

\[
r\quad\text{và}\quad n-1-r
\]

Phân hoạch tốn \(\Theta(n)\). Nếu \(T(n)\) là thời gian kỳ vọng trên đầu vào cố định có \(n\) phần tử, pivot đều ngẫu nhiên nên:

\[
T(n)=
\frac1n\sum_{r=0}^{n-1}
\left(T(r)+T(n-1-r)\right)
+cn
\]

với \(T(0)=T(1)=\Theta(1)\) và \(c>0\) là hằng số chi phí phân hoạch trên mỗi phần tử.

Do hai tổng có cùng các chỉ số theo thứ tự ngược nhau:

\[
T(n)=
\frac2n\sum_{r=0}^{n-1}T(r)+cn
\]

Đây là truy hồi kỳ vọng. Ta không thể chọn một kích thước con cố định như \(n/2\), vì kích thước thực tế phụ thuộc pivot ngẫu nhiên.

## 7. Giải truy hồi kỳ vọng bằng khai triển

Từ:

\[
T(n)=\frac2n\sum_{r=0}^{n-1}T(r)+cn
\]

nhân hai vế với \(n\):

\[
nT(n)=2\sum_{r=0}^{n-1}T(r)+cn^2
\]

Viết công thức tương tự cho \(n-1\):

\[
(n-1)T(n-1)
=2\sum_{r=0}^{n-2}T(r)+c(n-1)^2
\]

Lấy phương trình thứ nhất trừ phương trình thứ hai:

\[
nT(n)-(n-1)T(n-1)
=2T(n-1)+c(2n-1)
\]

Sắp xếp:

\[
nT(n)=(n+1)T(n-1)+c(2n-1)
\]

Chia cho \(n(n+1)\):

\[
\frac{T(n)}{n+1}
=\frac{T(n-1)}n
+c\frac{2n-1}{n(n+1)}
\]

Tổng các số hạng ở vế phải tạo thành một tổng điều hòa. Vì:

\[
H_n=\sum_{i=1}^{n}\frac1i
=\Theta(\log n)
\]

nên:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Kết quả cho biết thời gian kỳ vọng của randomized Quicksort là \(O(n\log n)\), đồng thời cận dưới \(\Omega(n\log n)\) đến từ việc thuật toán phân hoạch qua các mức và phải xử lý các phần tử. Vì thế bậc kỳ vọng là \(\Theta(n\log n)\).

## 8. Phân tích bằng số lần so sánh

Có một cách nhìn khác, thường trực quan hơn. Đánh số các phần tử theo thứ tự tăng dần:

\[
z_1<z_2<\cdots<z_n
\]

Xét cặp \(z_i,z_j\), với \(i<j\). Hai phần tử này được so sánh với nhau trong Quicksort khi và chỉ khi một trong hai trở thành pivot đầu tiên trong tập:

\[
\{z_i,z_{i+1},\ldots,z_j\}
\]

Nếu một phần tử nằm giữa \(z_i\) và \(z_j\) được chọn trước, nó phân chia hai phần tử vào hai bài toán con khác nhau; khi đó \(z_i\) và \(z_j\) sẽ không được so sánh trực tiếp.

Mỗi phần tử trong tập trên có xác suất bằng nhau trở thành pivot đầu tiên. Có \(j-i+1\) phần tử, trong đó hai phần tử đầu mút là \(z_i,z_j\). Vì vậy:

\[
\Pr(z_i\text{ được so sánh với }z_j)
=\frac{2}{j-i+1}
\]

Gọi \(X_{ij}\) là biến chỉ báo bằng 1 nếu cặp đó được so sánh, bằng 0 nếu không. Tổng số so sánh:

\[
X=\sum_{1\leq i<j\leq n}X_{ij}
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[X]
=\sum_{1\leq i<j\leq n}\mathbb E[X_{ij}]
=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}
\]

Nhóm theo khoảng cách \(d=j-i\):

\[
\mathbb E[X]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
\]

Rút gọn:

\[
\mathbb E[X]=2(n+1)H_n-4n
=\Theta(n\log n)
\]

Do đó, số phép so sánh kỳ vọng cũng là \(\Theta(n\log n)\).

## 9. Thời gian xấu nhất vẫn là bậc hai

Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất của đoạn hiện tại, một phía có \(n-1\) phần tử và phía còn lại rỗng. Truy hồi trở thành:

\[
T_{\text{worst}}(n)
=T_{\text{worst}}(n-1)+cn
\]

Khai triển:

\[
T_{\text{worst}}(n)
=c(n+(n-1)+\cdots+2)+O(1)
=\Theta(n^2)
\]

Randomization không loại bỏ khả năng có chuỗi pivot xấu. Nó làm cho chuỗi lựa chọn như vậy hiếm hơn khi pivot được chọn đều và độc lập với thứ tự dữ liệu.

Với một đầu vào cố định có các khóa phân biệt, một thứ tự pivot cụ thể vẫn có thể xảy ra. Vì vậy, không được phát biểu rằng randomized Quicksort có cận xấu nhất \(O(n\log n)\) cho mọi lần chạy.

## 10. Kỳ vọng không có nghĩa mọi lần chạy đều nhanh

Giả sử thời gian kỳ vọng là \(cn\log n\). Điều đó không ngăn một số lần chạy có thời gian gần \(n^2\). Các lần chạy chậm có thể hiếm đến mức vẫn không làm kỳ vọng vượt bậc \(n\log n\).

Khi báo cáo thuật toán Las Vegas, nên nêu ít nhất:

- Cận xấu nhất của một lần chạy.
- Kỳ vọng thời gian trên đầu vào cố định.
- Điều kiện xác suất được dùng để lấy kỳ vọng.
- Nếu có, xác suất thời gian vượt một ngưỡng cụ thể.

Một con số kỳ vọng duy nhất không mô tả đầy đủ độ trễ của hệ thống nếu ứng dụng nhạy với các trường hợp đuôi phân bố.

## 11. Xác suất đuôi và bất đẳng thức Markov

Với biến ngẫu nhiên không âm \(T\) có kỳ vọng hữu hạn, bất đẳng thức Markov cho:

\[
\Pr(T\geq a)\leq\frac{\mathbb E[T]}a
\]

Với mọi \(a>0\).

Nếu biết:

\[
\mathbb E[T]\leq cn\log n
\]

thì với \(k>0\):

\[
\Pr(T\geq kcn\log n)\leq\frac1k
\]

Cận này đúng nhưng thường khá lỏng. Nó cho một bảo đảm tổng quát mà không cần biết chi tiết phân bố thời gian. Muốn có cận đuôi mạnh hơn, cần phân tích sâu cấu trúc ngẫu nhiên của thuật toán và có thể dùng bất đẳng thức Chernoff, Hoeffding hoặc các công cụ phù hợp với biến ngẫu nhiên đang xét.

Không được suy ra xác suất rất nhỏ cho một lần chạy chậm chỉ từ kỳ vọng \(O(n\log n)\). Muốn kết luận như vậy phải chứng minh một cận xác suất cụ thể.

## 12. Thời gian kỳ vọng và số lần thử lại

Một số thuật toán Las Vegas tạo một ứng viên rồi kiểm tra ứng viên bằng một thủ tục xác định. Nếu ứng viên chưa đạt điều kiện, thuật toán thử lại.

Giả sử mỗi lần thử độc lập:

- Xác suất chấp nhận một ứng viên đúng là \(p>0\).
- Chi phí của mỗi lần thử bị chặn trên bởi \(c\).
- Bộ kiểm chứng không bao giờ chấp nhận ứng viên sai.

Số lần thử \(N\) có phân bố hình học:

\[
\Pr(N=k)=(1-p)^{k-1}p
\]

và:

\[
\mathbb E[N]=\frac1p
\]

Vì số lần thử kỳ vọng là \(1/p\) và mỗi lần thử tốn không quá \(c\), thời gian kỳ vọng bị chặn bởi:

\[
\mathbb E[T]\leq\frac cp
\]

Kết quả được chấp nhận luôn đúng vì bộ kiểm chứng là xác định và sound. Một ứng viên sai có thể bị loại, nhưng không thể được trả về như kết quả cuối.

Nếu bộ kiểm chứng có thể bỏ sót ứng viên sai, lập luận trên không còn đủ để chứng minh Las Vegas. Khi đó vẫn có xác suất trả về kết quả sai.

## 13. Ví dụ khác: danh sách bỏ qua ngẫu nhiên

Skip list là cấu trúc dữ liệu có nhiều tầng liên kết. Mỗi phần tử được thăng lên các tầng cao hơn bằng các lần tung đồng xu hoặc lấy mẫu hình học. Các tầng cao giúp bỏ qua nhiều phần tử trong khi tìm kiếm.

Tính ngẫu nhiên quyết định chiều cao của mỗi nút và hình dạng của cấu trúc. Nhưng tìm kiếm vẫn so sánh khóa theo thứ tự và trả về đúng vị trí hoặc kết luận không có khóa. Chèn và xóa cũng duy trì các liên kết theo quy tắc xác định.

Với cách chọn chiều cao hình học phù hợp:

- Chiều cao kỳ vọng của một nút là hằng số.
- Số tầng kỳ vọng có bậc \(O(\log n)\).
- Tìm kiếm, chèn và xóa có thời gian kỳ vọng \(O(\log n)\) trong mô hình chuẩn.
- Một cấu trúc bất lợi vẫn có thể suy biến thành danh sách dài, khiến một thao tác tốn \(O(n)\).

Skip list là ví dụ Las Vegas vì ngẫu nhiên ảnh hưởng hình dạng và thời gian thao tác, còn thứ tự khóa và tính đúng đắn của các liên kết được duy trì. Khi cài đặt, cần đặt giới hạn tầng hoặc xử lý trường hợp chiều cao ngẫu nhiên vượt giới hạn tài nguyên.

## 14. Bộ nhớ của randomized Quicksort

Quicksort tại chỗ chỉ cần một số biến phụ cho phân hoạch, nhưng các lời gọi đệ quy cần ngăn xếp.

- Độ sâu xấu nhất có thể là \(O(n)\) khi các lần chia liên tục lệch hẳn.
- Độ sâu kỳ vọng là \(O(\log n)\) với pivot ngẫu nhiên đều trên các khóa phân biệt.
- Mảng dữ liệu được phân hoạch tại chỗ, không cần tạo hai mảng con mới trong cách cài đặt chuẩn.

Nếu cần giới hạn bộ nhớ stack trong trường hợp xấu nhất, có thể luôn gọi đệ quy trên đoạn nhỏ hơn và lặp trên đoạn lớn hơn:

~~~text
QUICKSORT-BOUNDED-STACK(A, lo, hi):
    while lo < hi:
        q = RANDOMIZED-PARTITION(A, lo, hi)

        if q - lo < hi - q:
            QUICKSORT-BOUNDED-STACK(A, lo, q - 1)
            lo = q + 1
        else:
            QUICKSORT-BOUNDED-STACK(A, q + 1, hi)
            hi = q - 1
~~~

Mỗi lời gọi đệ quy xử lý phía có kích thước không quá một nửa đoạn hiện tại. Vì vậy, độ sâu stack được chặn bởi \(O(\log n)\) ngay cả khi thời gian phân hoạch có trường hợp xấu nhất. Kỹ thuật này giới hạn bộ nhớ stack, không biến thời gian xấu nhất của Quicksort thành \(O(n\log n)\).

## 15. Đối thủ và giả định về thứ tự lựa chọn

Một bảo đảm kỳ vọng luôn cần nêu rõ ai biết gì và khi nào:

- Đầu vào có được cố định trước khi thuật toán tung đồng xu không?
- Pivot được chọn độc lập và đều từ đoạn hiện tại không?
- Đối thủ có quan sát các lựa chọn ngẫu nhiên trước khi chọn dữ liệu tiếp theo không?
- Bộ sinh số có thực sự cung cấp phân bố gần đều như giả định không?

Phân tích randomized Quicksort chuẩn xét một đầu vào cố định và các lựa chọn pivot độc lập, đều. Kỳ vọng được lấy theo lựa chọn pivot.

Nếu một đối thủ thích nghi có thể quan sát lựa chọn ngẫu nhiên rồi thay đổi đầu vào hoặc trạng thái để ép thuật toán vào trường hợp xấu, chứng minh dựa trên đầu vào cố định có thể không còn áp dụng. Đây không phải lỗi của phép tính kỳ vọng; đó là thay đổi mô hình đối thủ.

## 16. Tái lập kết quả và bộ sinh số ngẫu nhiên

Trong cài đặt, có thể dùng seed để tái lập một chuỗi lựa chọn:

- Cùng đầu vào và cùng seed thường tạo cùng chuỗi pivot với cùng bộ sinh.
- Seed khác tạo một lần chạy khác.
- Ghi lại seed giúp tái hiện lỗi hoặc trường hợp chạy chậm.

Seed cố định hữu ích khi gỡ lỗi và đo hiệu năng, nhưng một benchmark chỉ dùng một seed không đại diện cho phân bố thời gian. Nên chạy nhiều seed độc lập, báo cáo trung vị, phân vị cao và giá trị lớn nhất quan sát được, đồng thời ghi rõ kích thước và loại dữ liệu.

Bộ sinh số giả tạo ra chuỗi xác định từ seed. Phân tích toán học thường giả định các lựa chọn độc lập và đều; khi dùng bộ sinh giả, cần cân nhắc chất lượng bộ sinh và yêu cầu bảo mật. Với thuật toán không có yêu cầu chống đối thủ, bộ sinh giả tốt thường đủ cho thử nghiệm; hệ thống an ninh cần nguồn ngẫu nhiên phù hợp với mô hình đe dọa.

## 17. So sánh Las Vegas, Monte Carlo và thuật toán tất định

| Tiêu chí | Tất định | Las Vegas | Monte Carlo |
|---|---|---|---|
| Quyết định thực thi | Cố định theo đầu vào | Có ngẫu nhiên | Có ngẫu nhiên |
| Kết quả trả về | Đúng theo đặc tả | Luôn đúng | Có thể sai với xác suất giới hạn |
| Thời gian | Không ngẫu nhiên nếu mô hình đầu vào cố định | Là biến ngẫu nhiên | Có thể ngẫu nhiên |
| Bảo đảm thường báo cáo | Worst-case hoặc average-case theo input | Expected time và worst-case của lần chạy | Error probability và runtime |
| Rủi ro chính | Đầu vào bất lợi | Lần chạy chậm | Kết quả sai với xác suất nhỏ |

Một thuật toán có thể đồng thời có cận xấu nhất tất định cho thời gian và dùng ngẫu nhiên trong một phần khác, nhưng việc phân loại cần dựa vào bảo đảm đúng và vai trò của random bits, không chỉ tên gọi.

## 18. Quy trình phân tích một thuật toán Las Vegas

Khi phân tích một thuật toán Las Vegas, hãy làm theo trình tự:

1. Xác định đầu vào \(x\) và các lựa chọn ngẫu nhiên \(R\).
2. Viết biến ngẫu nhiên thời gian \(T(x;R)\).
3. Chứng minh mọi kết quả được trả về đều đúng.
4. Chứng minh thuật toán dừng với xác suất 1 và kỳ vọng thời gian hữu hạn.
5. Xác định phân bố của lựa chọn ngẫu nhiên ở mỗi bước.
6. Lập truy hồi kỳ vọng hoặc dùng biến chỉ báo để đếm sự kiện.
7. Tính kỳ vọng trên đầu vào cố định, rồi xét đầu vào xấu nhất nếu cần.
8. Phân tích cận xấu nhất của một lần chạy riêng.
9. Nếu ứng dụng nhạy với độ trễ, phân tích xác suất đuôi.
10. Nêu giả định về đối thủ, bộ sinh số và khả năng quan sát random bits.

Với Quicksort, bước 3 đến từ tính đúng đắn của partition và quy nạp; bước 5 là pivot đều; bước 6 dùng truy hồi theo hạng pivot hoặc biến chỉ báo cặp phần tử; bước 8 cho cận \(\Theta(n^2)\).

## 19. Những lỗi thường gặp

- **Nói thuật toán Las Vegas có thể trả kết quả sai nhưng hiếm.** Nếu kết quả sai có xác suất khác 0, đó không phải bảo đảm Las Vegas.
- **Nhầm kỳ vọng thời gian với cận xấu nhất.** Randomized Quicksort có thời gian kỳ vọng \(\Theta(n\log n)\), nhưng một lần chạy vẫn có thể tốn \(\Theta(n^2)\).
- **Giả định đầu vào phải ngẫu nhiên.** Bảo đảm kỳ vọng của Quicksort ngẫu nhiên áp dụng cho đầu vào cố định khi pivot được chọn ngẫu nhiên độc lập.
- **Dùng truy hồi cân bằng \(2T(n/2)\) cho mọi pivot.** Kích thước hai đoạn con là biến ngẫu nhiên; cần lấy trung bình theo hạng pivot.
- **Cho rằng kỳ vọng nhỏ đồng nghĩa xác suất chạy chậm rất nhỏ.** Cần một cận đuôi riêng để đưa ra kết luận đó.
- **Bỏ qua tính đúng đắn của bước phân hoạch.** Ngẫu nhiên không tự bảo đảm kết quả đúng; thuật toán cơ sở vẫn phải đúng với mọi lựa chọn.
- **Không nêu mô hình đối thủ.** Đối thủ thích nghi có thể làm thay đổi điều kiện của chứng minh trên đầu vào cố định.
- **Chỉ đo một seed.** Một lần chạy không thể đại diện cho phân bố thời gian.
- **Cho rằng giới hạn stack cải thiện thời gian xấu nhất.** Đệ quy phía nhỏ chỉ giới hạn bộ nhớ stack, không loại bỏ các phân hoạch lệch.
- **Coi bộ sinh giả là nguồn ngẫu nhiên hoàn hảo.** Phân tích lý thuyết và đặc tính bộ sinh thực tế là hai lớp giả định cần phân biệt.

## 20. Bài tập tự luyện

**Bài 1.** Một thuật toán chọn ngẫu nhiên pivot nhưng luôn phân hoạch đúng và gọi đệ quy trên hai phía. Vì sao thuật toán vẫn trả về thứ tự đúng dù pivot có thể là phần tử nhỏ nhất?

**Gợi ý đáp án:** Phân hoạch đặt pivot vào vị trí đúng tương đối với hai phía; hai đoạn con chứa đúng các phần tử còn lại. Theo quy nạp, nếu hai lời gọi con sắp xếp đúng thì toàn đoạn được sắp xếp. Vị trí pivot chỉ ảnh hưởng kích thước bài toán con, không ảnh hưởng tính đúng.

**Bài 2.** Với Quicksort ngẫu nhiên trên \(n\) khóa phân biệt, pivot có xác suất bao nhiêu để là phần tử nhỏ nhất hoặc lớn nhất ở một lời gọi?

**Gợi ý đáp án:** Có hai phần tử cực trị trong \(n\) khóa và mỗi phần tử được chọn làm pivot với xác suất \(1/n\). Xác suất chọn một trong hai cực trị là \(2/n\) khi \(n>1\).

**Bài 3.** Nếu thời gian chạy \(T\) không âm và \(\mathbb E[T]\leq 100\), dùng Markov để chặn \(\Pr(T\geq1000)\).

**Gợi ý đáp án:** \(\Pr(T\geq1000)\leq\mathbb E[T]/1000\leq100/1000=0,1\). Đây là cận trên tổng quát, không nhất thiết chặt.

**Bài 4.** Một thuật toán tạo ứng viên ngẫu nhiên, rồi dùng bộ kiểm chứng xác định để chỉ chấp nhận ứng viên đúng. Nếu xác suất một lần thử tạo ứng viên được chấp nhận là \(p>0\), số lần thử kỳ vọng là bao nhiêu?

**Gợi ý đáp án:** Số lần thử có phân bố hình học, nên \(\mathbb E[N]=1/p\). Vì bộ kiểm chứng không chấp nhận ứng viên sai, kết quả được trả về luôn đúng; nếu mỗi lần thử có chi phí kỳ vọng không quá \(c\), thời gian kỳ vọng không quá \(c/p\).

## Kết luận

Thuật toán Las Vegas dùng ngẫu nhiên để lựa chọn cách thực hiện nhưng bảo đảm mọi kết quả được trả về đều đúng. Đại lượng cần phân tích là thời gian chạy như một biến ngẫu nhiên trên đầu vào cố định. Randomized Quicksort có thời gian kỳ vọng \(\Theta(n\log n)\) nhờ pivot đều, dù thời gian xấu nhất của một lần chạy vẫn là \(\Theta(n^2)\). Kỳ vọng không thay thế phân tích cận xấu nhất hoặc xác suất đuôi; nó cũng không đồng nghĩa với trung bình trên một phân bố đầu vào. Một báo cáo đầy đủ cần nêu giả định về random bits, đầu vào, đối thủ, tính dừng và cách bảo đảm tính đúng.
