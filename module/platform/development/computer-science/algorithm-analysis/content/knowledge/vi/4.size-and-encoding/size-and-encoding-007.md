# Mã nhị phân, mã một ngôi và ảnh hưởng đến phân loại đa thức

Khi đánh giá độ phức tạp của một thuật toán, ta đo thời gian và bộ nhớ theo **độ dài biểu diễn của đầu vào**. Độ dài này có thể rất khác với giá trị số mà đầu vào biểu diễn. Một số nguyên lớn có thể được viết bằng ít bit trong hệ nhị phân, nhưng cần số ký hiệu tỷ lệ với chính giá trị đó nếu dùng mã một ngôi.

Sự khác biệt này có thể làm thay đổi cách phân loại một thuật toán. Một thuật toán chạy trong thời gian đa thức theo giá trị số có thể cần thời gian mũ theo độ dài đầu vào khi các số được mã hóa nhị phân. Ngược lại, nếu số được mã hóa một ngôi, giá trị số bị giới hạn bởi độ dài biểu diễn, nên cùng thuật toán có thể chạy trong thời gian đa thức theo kích thước đầu vào.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc phân biệt mã nhị phân và mã một ngôi giúp người học hiểu chính xác kích thước đầu vào, nhận diện thuật toán giả đa thức và diễn giải đúng các kết luận về thời gian đa thức, độ khó bài toán và khả năng mở rộng theo quy mô dữ liệu.

## 1. Độ dài đầu vào là thước đo trong phân tích độ phức tạp

Một bài toán thường mô tả dữ liệu bằng các giá trị toán học như số nguyên, danh sách số, đồ thị hoặc chuỗi. Máy tính nhận dữ liệu dưới dạng một chuỗi ký hiệu hữu hạn. Vì vậy, khi nói thuật toán chạy trong thời gian đa thức, biến đầu vào cần được hiểu là **độ dài chuỗi mã hóa**, không mặc nhiên là giá trị lớn nhất xuất hiện trong dữ liệu.

Gọi \(x\) là một thể hiện của bài toán và \(\lvert x\rvert\) là số ký hiệu trong cách mã hóa của nó. Một thuật toán có thời gian đa thức nếu tồn tại hằng số \(c\) và một đa thức \(p\) sao cho thời gian chạy trên mọi đầu vào hợp lệ \(x\) được chặn bởi:

\[
T(x) \leq p(\lvert x\rvert)
\]

Thông thường ta viết \(T(x)=O(\lvert x\rvert^c)\) để nhấn mạnh bậc đa thức. Số mũ \(c\) phải là hằng số, không phụ thuộc vào đầu vào.

Cần phân biệt ba đại lượng:

- **Giá trị số:** con số mà dữ liệu biểu diễn, chẳng hạn \(N=1024\).
- **Độ dài mã hóa:** số bit hoặc ký hiệu cần để biểu diễn \(N\).
- **Kích thước toàn bộ đầu vào:** độ dài của tất cả các giá trị, dấu, dấu phân cách và thông tin cấu trúc cần thiết để mô tả một thể hiện bài toán.

Một thuật toán có thể phụ thuộc tuyến tính vào giá trị \(N\), nhưng điều đó chưa đủ để kết luận thuật toán có thời gian đa thức theo kích thước đầu vào. Ta còn phải biết \(N\) được mã hóa như thế nào.

## 2. Mã nhị phân biểu diễn số bằng vị trí

Trong hệ nhị phân, mỗi chữ số là 0 hoặc 1 và vị trí của chữ số quyết định trọng số theo lũy thừa của 2. Với một số nguyên không âm:

\[
N = \sum_{i=0}^{k} b_i 2^i,\qquad b_i \in \{0,1\}
\]

Ví dụ:

\[
13 = 1\cdot 2^3 + 1\cdot 2^2 + 0\cdot 2^1 + 1\cdot 2^0
\]

Do đó, biểu diễn nhị phân của 13 là 1101.

Với \(N\geq 1\), số bit trong biểu diễn nhị phân chuẩn là:

\[
\ell_2(N)=\lfloor \log_2 N \rfloor + 1
\]

Với \(N=0\), có thể dùng một bit 0. Vì vậy, độ dài biểu diễn nhị phân của một số nguyên dương có quy mô:

\[
\ell_2(N)=\Theta(\log N)
\]

Mỗi bit mới cho phép biểu diễn một khoảng giá trị lớn gấp đôi. Một chuỗi \(k\) bit có thể biểu diễn \(2^k\) mẫu bit khác nhau và giá trị không dấu lớn nhất là \(2^k-1\).

**Ví dụ: số 13 trong hệ nhị phân**

~~~text
1101
~~~

Biểu diễn này dùng 4 bit.

Mã nhị phân tiết kiệm không gian khi biểu diễn số lớn. Độ dài tăng theo logarit của giá trị, nên một số có giá trị rất lớn vẫn có thể được mô tả bằng một chuỗi bit tương đối ngắn.

## 3. Mã một ngôi biểu diễn số bằng số lượng ký hiệu

Mã một ngôi (unary encoding) biểu diễn một số nguyên không âm bằng cách lặp lại cùng một ký hiệu. Một quy ước thường dùng là:

\[
U(N)=1^N0
\]

Nghĩa là viết \(N\) ký hiệu 1 rồi thêm một ký hiệu kết thúc 0. Ký hiệu kết thúc giúp phân biệt ranh giới khi ghép nhiều số trong một đầu vào. Với quy ước này, độ dài mã một ngôi là \(N+1\), tức:

\[
\ell_U(N)=\Theta(N)
\]

Ví dụ, số 13 được biểu diễn thành 13 ký hiệu 1 rồi đến ký hiệu 0:

~~~text
11111111111110
~~~

Trong một số bài giảng, người ta bỏ ký hiệu kết thúc khi chỉ biểu diễn một số độc lập. Khác biệt hằng số này không ảnh hưởng đến bậc tăng trưởng: mã một ngôi vẫn có độ dài tuyến tính theo giá trị.

Mã một ngôi dễ hiểu và dễ đếm, nhưng rất tốn chỗ khi giá trị lớn. Một số có giá trị một triệu cần xấp xỉ một triệu ký hiệu, trong khi mã nhị phân chỉ cần khoảng 20 bit.

## 4. So sánh độ dài mã nhị phân và mã một ngôi

| Giá trị \(N\) | Mã nhị phân | Độ dài nhị phân | Độ dài mã một ngôi \(N+1\) |
|---:|---|---:|---:|
| 3 | 11 | 2 bit | 4 ký hiệu |
| 5 | 101 | 3 bit | 6 ký hiệu |
| 13 | 1101 | 4 bit | 14 ký hiệu |
| 16 | 10000 | 5 bit | 17 ký hiệu |
| 1.024 | 10000000000 | 11 bit | 1.025 ký hiệu |

Với \(N\) lớn:

- Mã nhị phân cần \(\Theta(\log N)\) bit.
- Mã một ngôi cần \(\Theta(N)\) ký hiệu.
- Độ dài mã một ngôi có thể lớn hơn độ dài mã nhị phân theo cấp số nhân.

Có thể nhìn rõ khác biệt bằng cách đặt \(N=2^k\):

\[
\ell_2(2^k)=k+1
\]

Trong khi:

\[
\ell_U(2^k)=2^k+1
\]

Nếu gọi \(L\) là độ dài biểu diễn nhị phân, thì giá trị \(N\) có thể tăng theo hàm mũ của \(L\). Với mã một ngôi, giá trị \(N\) chỉ tăng tuyến tính theo độ dài biểu diễn.

## 5. Vì sao cách mã hóa ảnh hưởng đến phân loại đa thức?

Định nghĩa thời gian đa thức sử dụng độ dài đầu vào. Vì vậy, nếu một thuật toán chạy \(O(N)\) bước, ta phải thay \(N\) bằng quan hệ giữa giá trị số và độ dài mã hóa.

### Cùng một thuật toán, hai cách mã hóa

Xét thuật toán thực hiện một vòng lặp đúng \(N\) lần:

~~~python
def count_to_n(N):
    count = 0
    for _ in range(N):
        count += 1
    return count
~~~

Giả sử \(N=2^k\).

**Nếu đầu vào được mã hóa nhị phân:**

Độ dài đầu vào \(L=k+1\), còn số vòng lặp là \(N=2^k\). Do đó:

\[
T(L)=\Theta(2^{L-1})=\Theta(2^L)
\]

Vì \(L=k+1\), thời gian tăng theo hàm mũ của độ dài đầu vào. Thuật toán không có thời gian đa thức theo \(L\).

**Nếu đầu vào được mã hóa một ngôi:**

Độ dài đầu vào \(L=N+1\). Số vòng lặp tỷ lệ với \(L\), nên:

\[
T(L)=\Theta(L)
\]

Thuật toán có thời gian đa thức theo độ dài đầu vào.

**So sánh một vòng lặp chạy \(N\) lần**

| Cách mã hóa | Độ dài đầu vào | Thời gian chạy theo độ dài |
|---|---:|---|
| Nhị phân | \(\Theta(\log N)\) | Hàm mũ, \(\Theta(2^L)\) khi xét các giá trị như \(N=2^k\) |
| Một ngôi | \(\Theta(N)\) | Tuyến tính, \(\Theta(L)\) |

Đây là lý do không thể chỉ nhìn vào số vòng lặp theo giá trị số rồi kết luận thuật toán đa thức hay mũ. Phải xác định độ dài mã hóa trước.

### Quy tắc tổng quát

Giả sử một thuật toán có thời gian \(O(N^c)\), trong đó \(c\) là hằng số dương.

- Với mã một ngôi, \(L=\Theta(N)\), nên thời gian là \(O(L^c)\): đa thức theo độ dài đầu vào.
- Với mã nhị phân, \(L=\Theta(\log N)\), do đó \(N\leq 2^L\) và thời gian \(O(N^c)\) có thể được chặn bởi \(O(2^{cL})\). Đây là cận mũ theo độ dài đầu vào; nếu thời gian thật là \(\Theta(N^c)\) trên các giá trị lớn tương ứng thì mức tăng trưởng cũng là hàm mũ theo \(L\).

Ngược lại, thuật toán chạy đa thức theo số bit của đầu vào nhị phân cũng chạy đa thức theo độ dài mã một ngôi, vì độ dài nhị phân không lớn hơn độ dài một ngôi quá một hệ số đa thức. Tuy nhiên, chiều ngược lại không đúng: một thuật toán đa thức theo độ dài mã một ngôi có thể là hàm mũ theo độ dài mã nhị phân.

## 6. Kích thước mã hóa của một danh sách số

Trong bài toán thực tế, đầu vào thường gồm nhiều số nguyên thay vì một số duy nhất. Khi đó, độ dài mã hóa là tổng độ dài của các số và phần phân cách.

Giả sử đầu vào có \(n\) số nguyên dương \(a_1,a_2,\ldots,a_n\), được phân cách bằng dấu phân cách hoặc một cơ chế mã hóa có thể giải mã.

Với mã nhị phân, độ dài tổng thể có dạng:

\[
L_{\mathrm{bin}} =
\Theta\left(n+\sum_{i=1}^{n}\log(a_i+1)\right)
\]

Số hạng \(n\) đại diện cho chi phí dấu phân cách hoặc thông tin cấu trúc ở mức tuyến tính. Cách mã hóa cụ thể có thể thay đổi hằng số và chi tiết, nhưng không làm thay đổi nhận định rằng mỗi số cần số bit theo logarit của giá trị.

Với mã một ngôi:

\[
L_{\mathrm{unary}} =
\Theta\left(n+\sum_{i=1}^{n}a_i\right)
\]

Nếu có thêm dấu, độ dài trường hoặc ký hiệu kết thúc, chúng được cộng vào kích thước đầu vào. Với các định dạng chuẩn, phần phụ trội này thường không thay đổi bậc tăng trưởng chính.

Điều này đặc biệt quan trọng với bài toán tối ưu hóa có trọng số, dung lượng hoặc chi phí. Số lượng phần tử có thể nhỏ, nhưng một giá trị dung lượng được mã hóa nhị phân có thể rất lớn so với số bit dùng để mô tả nó.

## 7. Thuật toán giả đa thức

Một thuật toán được gọi là **giả đa thức (pseudo-polynomial)** khi thời gian chạy là đa thức theo giá trị số của đầu vào và số lượng phần tử, nhưng không nhất thiết là đa thức theo độ dài mã hóa nhị phân.

Nói cách khác, thuật toán có thể chạy trong \(O(nW)\), với \(W\) là một giá trị số được đưa vào. Nếu \(W\) được mã hóa nhị phân, độ dài của nó chỉ là \(\Theta(\log W)\), nên \(O(nW)\) có thể tăng theo hàm mũ của độ dài đầu vào.

Thuật toán giả đa thức vẫn có thể rất hữu ích khi các giá trị số nhỏ hoặc bị chặn bởi một đa thức theo kích thước đầu vào. Tuy nhiên, không được gọi nó là thuật toán đa thức chỉ dựa trên biểu thức \(O(nW)\) mà chưa xét cách mã hóa \(W\).

### Ví dụ: bài toán tổng tập con (Subset Sum)

Cho một tập các số nguyên dương \(a_1,\ldots,a_n\) và một mục tiêu \(T\). Cần xác định có tồn tại tập con nào có tổng bằng đúng \(T\) hay không.

Quy hoạch động có thể dùng trạng thái:

\[
DP[i][s] =
\begin{cases}
\text{true} & \text{nếu có tập con của } i \text{ số đầu tạo tổng } s\\
\text{false} & \text{nếu không}
\end{cases}
\]

Với mỗi số \(a_i\), trạng thái tổng \(s\) được cập nhật từ hai khả năng: không chọn hoặc chọn số đó. Bảng trạng thái có \(O(nT)\) ô, dẫn đến thời gian \(O(nT)\) và có thể tối ưu bộ nhớ xuống \(O(T)\).

Nếu các số được mã hóa nhị phân, độ dài biểu diễn của \(T\) chỉ là \(O(\log T)\). Giá trị \(T\) có thể lớn theo hàm mũ của số bit dùng để biểu diễn nó. Vì vậy, thời gian \(O(nT)\) không bảo đảm là đa thức theo độ dài đầu vào nhị phân.

Nếu các số và mục tiêu được mã hóa một ngôi, việc viết mục tiêu \(T\) đã cần \(\Theta(T)\) ký hiệu. Khi đó \(T\) bị chặn bởi độ dài đầu vào, và \(O(nT)\) là đa thức theo kích thước đầu vào. Đây là ví dụ điển hình cho việc mã hóa có thể ảnh hưởng đến phân loại độ phức tạp của một biến thể bài toán.

Vì vậy, Subset Sum với các số được mã hóa nhị phân là bài toán NP-complete quen thuộc, còn biến thể mà các số được mã hóa một ngôi có thuật toán quy hoạch động đa thức theo độ dài đầu vào và thuộc P.

~~~python
def subset_sum(values, target):
    reachable = [False] * (target + 1)
    reachable[0] = True

    for value in values:
        for total in range(target, value - 1, -1):
            if reachable[total - value]:
                reachable[total] = True

    return reachable[target]
~~~

Vòng lặp tổng chạy theo chiều giảm để mỗi phần tử chỉ được sử dụng tối đa một lần trong một lượt cập nhật. Thuật toán dùng \(O(nT)\) thời gian và \(O(T)\) bộ nhớ phụ. Độ phức tạp này là giả đa thức khi \(T\) được mã hóa nhị phân.

## 8. Đa thức theo độ dài mã hóa và các lớp độ phức tạp

Trong lý thuyết độ phức tạp, một bài toán được mô tả bằng các thể hiện hữu hạn, thường là chuỗi trên một bảng chữ cái hữu hạn. Cách mã hóa xác định chuỗi nào đại diện cho thể hiện nào và độ dài chuỗi được dùng để đo tài nguyên.

- **P:** lớp các bài toán quyết định có thể giải bằng thuật toán tất định trong thời gian đa thức theo độ dài mã hóa đầu vào.
- **NP:** lớp các bài toán quyết định mà một lời chứng cho câu trả lời “có” có thể được kiểm tra trong thời gian đa thức theo độ dài đầu vào.
- **NP-hard:** các bài toán ít nhất khó như mọi bài toán trong NP theo phép quy dẫn đa thức phù hợp.
- **NP-complete:** các bài toán vừa thuộc NP vừa NP-hard.

Các lớp này được định nghĩa đối với một cách mã hóa chuẩn của thể hiện. Khi thay đổi cách mã hóa theo một cách làm độ dài tăng hoặc giảm theo hàm mũ, việc phân loại có thể thay đổi.

Với các cách mã hóa được chuyển đổi qua lại bằng thuật toán đa thức và có độ dài biểu diễn liên hệ đa thức theo cả hai chiều, tính chất thời gian đa thức được bảo toàn. Mã nhị phân và mã một ngôi không thỏa điều kiện này cho số nguyên không bị chặn, bởi chuyển một số nhị phân sang một ngôi có thể cần thời gian và đầu ra tỷ lệ với giá trị số, tức tăng theo hàm mũ của số bit đầu vào.

Do đó, khi đọc một phát biểu như “bài toán thuộc P” hoặc “thuật toán chạy đa thức”, cần hiểu cách mã hóa chuẩn đã được sử dụng. Trong các bài toán số học và tối ưu hóa, mã nhị phân thường là mặc định vì phù hợp với cách biểu diễn số gọn trong máy tính.

## 9. Vì sao mã nhị phân thường được dùng làm chuẩn?

Mã nhị phân biểu diễn số lớn một cách gọn nhẹ. Nếu một bài toán nhận số nguyên \(N\), mô tả đầu vào bằng nhị phân cần số bit theo \(\log N\), phản ánh kích thước thông tin cần thiết để chỉ ra giá trị đó.

Mã một ngôi có thể hữu ích trong các bài toán lý thuyết, mô hình hóa số lượng đơn vị hoặc khi muốn khảo sát một biến thể mà giá trị số bị giới hạn tuyến tính bởi độ dài đầu vào. Tuy nhiên, mã một ngôi không phù hợp làm mặc định cho số nguyên lớn vì bản thân việc tạo và đọc chuỗi mã hóa đã cần thời gian tỷ lệ với \(N\).

Một số lưu ý khi xác định kích thước đầu vào:

- Dùng biểu diễn chuẩn, không thêm các số 0 ở đầu một cách tùy ý để làm tăng độ dài chuỗi.
- Tính cả dấu âm, dấu phân cách, độ dài trường và thông tin cấu trúc khi chúng có trong định dạng.
- Với danh sách hoặc đồ thị, tính cả số phần tử và cách mã hóa các quan hệ giữa chúng.
- Với số hữu tỉ, cần tính độ dài của cả tử số và mẫu số.
- Với chuỗi, số ký tự và số bit mã hóa một ký tự có thể khác nhau tùy bảng mã.
- Nếu thuật toán tạo đầu ra rất dài, cần tính cả chi phí ghi đầu ra khi phân tích toàn bộ quá trình.

## 10. Phân biệt thời gian đa thức, giả đa thức và hàm mũ

| Loại thời gian | Dạng ví dụ | Ý nghĩa khi đầu vào mã hóa nhị phân |
|---|---|---|
| Đa thức theo độ dài | \(O(L^2)\) | Tăng theo một lũy thừa cố định của số bit đầu vào |
| Giả đa thức | \(O(nT)\) | Đa thức theo số lượng phần tử và giá trị \(T\), nhưng có thể mũ theo \(\log T\) |
| Hàm mũ theo độ dài | \(O(2^L)\) | Tăng theo hàm mũ của số bit đầu vào |

Một phép kiểm tra hữu ích là viết lại biểu thức thời gian theo biến \(L\), trong đó \(L\) là độ dài mã hóa. Nếu biểu thức còn chứa một giá trị số \(N\), hãy dùng quan hệ giữa \(N\) và \(L\) của cách mã hóa đang xét để chuyển đổi.

Ví dụ:

- Nếu \(N\) mã hóa nhị phân, \(N\leq 2^L\), nên vòng lặp \(N\) lần có thể cần thời gian mũ theo \(L\).
- Nếu \(N\) mã hóa một ngôi, \(N=O(L)\), nên vòng lặp \(N\) lần là đa thức theo \(L\).
- Nếu thuật toán chỉ cần \(O(\log N)\) thao tác trên số \(N\), chi phí này là tuyến tính theo độ dài mã nhị phân của \(N\).

Không nên kết luận rằng mọi thuật toán xử lý số lớn đều là hàm mũ. Kết luận phụ thuộc vào cách thuật toán sử dụng giá trị số. Phép toán trên số nguyên \(b\) bit có thể có chi phí đa thức theo \(b\), và \(b\) chính là một phần của độ dài đầu vào.

## 11. Quy trình phân tích ảnh hưởng của mã hóa

Khi gặp một bài toán có các tham số số nguyên, hãy lần lượt thực hiện:

1. **Xác định thể hiện bài toán:** liệt kê các số, chuỗi, danh sách hoặc cấu trúc cần mã hóa.
2. **Chọn cách mã hóa:** nhị phân, một ngôi hay một định dạng chuẩn khác.
3. **Tính độ dài mã hóa:** biểu diễn độ dài theo giá trị số, số phần tử và chi phí phân cách.
4. **Viết thời gian theo giá trị:** xác định thuật toán thực hiện bao nhiêu phép toán theo \(N\), \(T\), \(W\) hoặc các tham số khác.
5. **Chuyển sang độ dài đầu vào:** thay các giá trị bằng quan hệ với \(L\) theo cách mã hóa đã chọn.
6. **Phân loại:** xác định biểu thức cuối là đa thức, giả đa thức hay tăng theo hàm mũ.
7. **Nêu giả định:** ghi rõ cách mã hóa, đơn vị chi phí và điều kiện giới hạn giá trị.

Quy trình này giúp phát hiện những thuật toán có vẻ đa thức khi viết theo giá trị số nhưng không đa thức theo kích thước biểu diễn.

## 12. Những nhầm lẫn thường gặp

- **Đồng nhất giá trị số với kích thước đầu vào:** số \(N\) có thể có giá trị rất lớn nhưng mã nhị phân chỉ dài \(\Theta(\log N)\).
- **Kết luận đa thức từ biểu thức \(O(nT)\):** nếu \(T\) là giá trị số được mã hóa nhị phân, biểu thức này có thể là giả đa thức.
- **Cho rằng mã một ngôi và mã nhị phân chỉ khác hằng số:** độ dài của chúng lần lượt tăng tuyến tính và logarit theo giá trị, tức khác nhau theo cấp số nhân.
- **Bỏ qua dấu phân cách và cấu trúc:** kích thước toàn bộ đầu vào bao gồm cả thông tin cần để phân biệt các trường dữ liệu.
- **Cho rằng đổi cách mã hóa luôn giữ nguyên độ phức tạp:** chỉ những cách mã hóa có quan hệ độ dài và phép chuyển đổi bị chặn đa thức mới bảo toàn các phân loại thời gian đa thức theo cách thông thường.
- **Gọi thuật toán giả đa thức là đa thức:** phải kiểm tra thời gian theo độ dài mã hóa, không chỉ theo giá trị của tham số.
- **Bỏ qua chi phí tạo đầu ra:** nếu thuật toán phải xuất \(N\) ký hiệu, riêng thao tác ghi đầu ra đã cần ít nhất thời gian tỷ lệ với độ dài đầu ra.

## 13. Tự kiểm tra

**Câu 1.** Số nguyên dương \(N\) có độ dài biểu diễn nhị phân là bao nhiêu?

Đáp án: \(\lfloor\log_2 N\rfloor+1\) bit, tức \(\Theta(\log N)\).

**Câu 2.** Với quy ước \(U(N)=1^N0\), độ dài mã một ngôi là bao nhiêu?

Đáp án: \(N+1\) ký hiệu, tức \(\Theta(N)\).

**Câu 3.** Thuật toán chạy \(O(N^2)\) có chắc là đa thức theo độ dài đầu vào không?

Đáp án: không thể kết luận nếu chưa biết cách mã hóa. Với mã một ngôi, thời gian là đa thức theo độ dài. Với mã nhị phân, thời gian có thể là hàm mũ theo độ dài bit.

**Câu 4.** Vì sao thuật toán quy hoạch động Subset Sum \(O(nT)\) được gọi là giả đa thức khi các số mã hóa nhị phân?

Đáp án: vì \(T\) là giá trị số có thể lớn theo hàm mũ của số bit dùng để biểu diễn nó. Thời gian đa thức theo \(T\) không nhất thiết đa thức theo độ dài đầu vào.

**Câu 5.** Nếu mọi số trong một thể hiện được mã hóa một ngôi, quan hệ giữa giá trị của mỗi số và độ dài toàn bộ đầu vào là gì?

Đáp án: mỗi giá trị không vượt quá độ dài toàn bộ đầu vào, bỏ qua khác biệt hằng số do dấu phân cách và ký hiệu kết thúc.

## 14. Kết nối cách mã hóa với mục tiêu phân tích thuật toán

Mã nhị phân và mã một ngôi cho thấy kích thước đầu vào là một khái niệm gắn với biểu diễn. Một thuật toán không được gọi là đa thức chỉ vì số phép toán là đa thức theo giá trị số. Phải chứng minh thời gian chạy là đa thức theo số ký hiệu cần thiết để mô tả thể hiện.

Khi đánh giá một thuật toán, người học cần kết hợp ba việc: mô hình hóa dữ liệu, xác định cách mã hóa và phân tích số thao tác theo độ dài biểu diễn. Nhờ đó, có thể phân biệt thuật toán đa thức với thuật toán giả đa thức, hiểu vì sao một số bài toán thay đổi độ khó khi dùng mã hóa khác nhau, và lựa chọn mô hình phù hợp để đánh giá giải pháp theo quy mô đầu vào.

