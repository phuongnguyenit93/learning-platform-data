# Cận cho tìm phần tử lớn nhất bằng các phép so sánh

Cho một dãy gồm \(n\) phần tử có khóa có thể so sánh theo một thứ tự toàn phần. Bài toán tìm phần tử lớn nhất yêu cầu trả về một phần tử có khóa không nhỏ hơn khóa của mọi phần tử còn lại. Trong mô hình chỉ được dùng phép so sánh giữa hai khóa, mọi thuật toán đúng trong trường hợp xấu nhất cần ít nhất \(n-1\) phép so sánh khi \(n\geq1\). Một lượt quét tuyến tính dùng đúng \(n-1\) phép so sánh, nên cận dưới này là chặt và thuật toán quét là tối ưu về số phép so sánh.

Lập luận cốt lõi dựa trên các ứng viên còn có thể là lớn nhất. Ban đầu cả \(n\) phần tử đều có thể là cực đại. Một phép so sánh giữa hai ứng viên chỉ chứng minh được rằng phần tử nhỏ hơn không thể là lớn nhất; phần tử thắng vẫn có thể là cực đại. Vì thế, mỗi phép so sánh loại bỏ nhiều nhất một ứng viên. Muốn còn đúng một ứng viên được chứng nhận là lớn nhất, cần loại bỏ ít nhất \(n-1\) ứng viên.

Bài học thuộc chương **Cận dưới** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Phát biểu mô hình so sánh cho bài toán tìm cực đại.
- Chứng minh cận dưới \(n-1\) bằng cách đếm ứng viên chưa thua.
- Diễn giải chứng minh bằng đối thủ và cây quyết định.
- Thiết kế thuật toán quét đạt đúng \(n-1\) phép so sánh.
- Phân biệt số phép so sánh với thời gian chạy tổng thể.
- Nhận diện các giả định về khóa phân biệt, thứ tự toàn phần và kích thước đầu vào.
- Dùng cận dưới để đánh giá tính tối ưu của một thuật toán.

## 1. Phát biểu bài toán

Cho dãy:

\[
A=(a_1,a_2,\ldots,a_n)
\]

Mỗi phần tử có một khóa \(key(a_i)\). Ta cần tìm một chỉ số \(j\) sao cho:

\[
key(a_j)\geq key(a_i)
\quad\text{với mọi }1\leq i\leq n
\]

Nếu các khóa phân biệt, phần tử lớn nhất là duy nhất. Nếu có khóa trùng nhau, có thể trả về bất kỳ phần tử nào có khóa bằng giá trị lớn nhất.

Trong bài này, ta xét \(n\geq1\). Nếu \(n=0\), dãy rỗng không có phần tử lớn nhất; thuật toán phải báo trạng thái rỗng hoặc xử lý theo đặc tả riêng. Nếu \(n=1\), phần tử duy nhất là lớn nhất và không cần phép so sánh.

### 1.1. Mô hình so sánh

Mô hình so sánh giả định thuật toán có thể:

- Đọc và giữ các phần tử đầu vào.
- Chọn hai phần tử \(a_i,a_j\) và hỏi khóa nào lớn hơn.
- Dùng kết quả so sánh trước đó để quyết định phép so sánh tiếp theo.
- Trả về chỉ số của phần tử lớn nhất.

Mỗi phép so sánh giữa hai khóa có chi phí đơn vị. Thuật toán không được khai thác trực tiếp cách mã hóa số, phép toán trên bit, bảng tra cứu theo miền giá trị hoặc cấu trúc đặc biệt khác của khóa.

Mô hình này phù hợp khi khóa là các đối tượng tổng quát chỉ hỗ trợ phép so sánh, chẳng hạn chuỗi, ngày giờ, bản ghi theo một trường ưu tiên hoặc đối tượng có hàm comparator.

### 1.2. Mục tiêu của cận dưới

Ta muốn chứng minh rằng mọi thuật toán đúng trong mô hình so sánh đều cần ít nhất:

\[
\boxed{n-1}
\]

phép so sánh.

Đây là cận dưới cho số phép so sánh trong trường hợp xấu nhất. Nó không khẳng định mọi đầu vào đều buộc thuật toán thực hiện đúng \(n-1\) phép so sánh; một cài đặt có thể dừng sớm nếu đặc tả hoặc thông tin phụ cho phép. Cận nói rằng không thuật toán so sánh tổng quát nào bảo đảm dùng ít hơn \(n-1\) phép cho mọi đầu vào có khóa phân biệt.

## 2. Thuật toán quét tuyến tính

Một thuật toán đơn giản giữ phần tử lớn nhất đã thấy trong phần đầu dãy:

~~~text
FIND-MAX(A, n):
    if n == 0:
        report "no maximum"
        return NONE

    currentMax = A[0]

    for i = 1 to n - 1:
        if A[i] > currentMax:
            currentMax = A[i]

    return currentMax
~~~

Thuật toán thực hiện một phép so sánh cho mỗi phần tử từ vị trí 1 đến vị trí \(n-1\). Do đó:

\[
C(n)=n-1
\]

với \(n\geq1\).

Thời gian chạy theo số phép so sánh là:

\[
T(n)=\Theta(n)
\]

Bộ nhớ phụ là \(O(1)\), nếu chỉ lưu phần tử hoặc chỉ số cực đại hiện tại.

## 3. Chứng minh tính đúng đắn của thuật toán quét

Ta dùng bất biến vòng lặp:

> Sau khi xử lý xong chỉ số \(i\), phần tử currentMax là phần tử lớn nhất trong đoạn \(A[0..i]\).

### 3.1. Khởi tạo

Trước vòng lặp, currentMax bằng \(A[0]\). Đoạn đã xử lý chỉ gồm một phần tử, nên phần tử đó hiển nhiên là lớn nhất trong đoạn.

### 3.2. Duy trì

Giả sử trước vòng lặp tại chỉ số \(i\), currentMax là phần tử lớn nhất trong \(A[0..i-1]\).

Ta so sánh \(A[i]\) với currentMax:

- Nếu \(A[i]\) lớn hơn, cập nhật currentMax thành \(A[i]\). Khi đó phần tử mới lớn hơn mọi phần tử trước đó.
- Nếu \(A[i]\) không lớn hơn, giữ nguyên currentMax. Phần tử lớn nhất trong đoạn cũ vẫn lớn nhất sau khi thêm \(A[i]\).

Vì vậy, bất biến tiếp tục đúng cho đoạn \(A[0..i]\).

### 3.3. Kết thúc

Khi vòng lặp kết thúc, mọi phần tử từ \(A[0]\) đến \(A[n-1]\) đã được xử lý. Theo bất biến, currentMax là phần tử lớn nhất của toàn dãy. Thuật toán trả về kết quả đúng.

## 4. Chứng minh cận dưới bằng ứng viên chưa thua

Ta gọi một phần tử là **ứng viên chưa thua** nếu đến thời điểm hiện tại chưa có phép so sánh nào chứng minh nó nhỏ hơn một phần tử khác.

Ban đầu chưa có phép so sánh nào, nên mọi phần tử đều là ứng viên:

\[
|\mathcal C_0|=n
\]

Trong đó \(\mathcal C\) là tập ứng viên chưa thua.

Khi so sánh hai phần tử:

- Nếu cả hai đều là ứng viên, kết quả cho biết một phần tử nhỏ hơn và loại phần tử đó khỏi tập ứng viên.
- Nếu một phần tử đã thua trước đó, phép so sánh với nó không thể loại thêm một ứng viên chưa thua nào.
- Nếu hai phần tử đều đã thua, phép so sánh cũng không làm giảm số ứng viên.

Vì vậy, một phép so sánh loại bỏ nhiều nhất một ứng viên chưa thua:

\[
|\mathcal C_{t+1}|\geq|\mathcal C_t|-1
\]

Để xác định chắc chắn phần tử lớn nhất, cuối cùng chỉ được còn một ứng viên:

\[
|\mathcal C_{\text{final}}|=1
\]

Ban đầu có \(n\) ứng viên và mỗi phép so sánh giảm số ứng viên nhiều nhất một. Do đó cần ít nhất \(n-1\) phép so sánh:

\[
n-C\leq1
\]

hay:

\[
\boxed{C\geq n-1}
\]

Đây là cận dưới cho mọi thuật toán đúng trong mô hình so sánh trên đầu vào có khóa phân biệt.

### 4.1. Vì sao hai ứng viên chưa thua khiến thuật toán chưa thể dừng?

Giả sử còn hai ứng viên \(x\) và \(y\), cả hai chưa từng thua trong một phép so sánh. Các kết quả đã quan sát không chứng minh \(x<y\) hay \(y<x\).

Ta có thể chọn các giá trị phù hợp với mọi kết quả so sánh trước đó sao cho \(x\) lớn hơn tất cả phần tử khác. Ta cũng có thể chọn một cách gán giá trị phù hợp khác sao cho \(y\) lớn hơn tất cả phần tử khác. Vì hai trường hợp đều tương thích với thông tin thuật toán đã thu thập, thuật toán chưa thể biết phải trả về \(x\) hay \(y\).

Do đó, một thuật toán đúng không thể kết thúc khi vẫn còn ít nhất hai ứng viên chưa thua.

## 5. Cách nhìn đối thủ (adversary)

Có thể diễn giải chứng minh bằng một đối thủ trả lời các phép so sánh của thuật toán.

Đối thủ duy trì tập các phần tử chưa thua. Khi thuật toán so sánh hai phần tử chưa thua, đối thủ chọn một kết quả nhất quán với một thứ tự toàn phần trong đó phần tử thắng lớn hơn phần tử thua. Phần tử thua bị loại khỏi tập ứng viên; phần tử thắng vẫn có thể là lớn nhất.

Nếu thuật toán so sánh một ứng viên với phần tử đã thua, đối thủ có thể trả lời theo một thứ tự phù hợp mà không làm mất thêm ứng viên nào. Mỗi phép so sánh vẫn chỉ loại bỏ tối đa một ứng viên.

Đối thủ có thể duy trì ít nhất:

\[
n-t
\]

ứng viên sau \(t\) phép so sánh. Nếu \(t<n-1\), còn ít nhất hai ứng viên. Thuật toán chưa có đủ thông tin để xác định cực đại.

Lập luận đối thủ không cần biết trước thuật toán sẽ so sánh cặp nào. Nó trả lời thích nghi theo từng phép so sánh, đồng thời duy trì tính nhất quán của các kết quả với ít nhất một thứ tự khóa hợp lệ.

## 6. Cách nhìn qua cây quyết định

Một thuật toán so sánh có thể được biểu diễn bằng cây quyết định:

- Mỗi nút trong là một phép so sánh giữa hai khóa.
- Mỗi nhánh ra tương ứng với kết quả so sánh.
- Mỗi lá là một kết luận mà thuật toán có thể trả về.

Với các khóa phân biệt, phần tử lớn nhất có thể là bất kỳ một trong \(n\) phần tử. Cây quyết định phải phân biệt các khả năng này.

Chỉ đếm số lá cho ta cận yếu:

\[
2^h\geq n
\quad\Rightarrow\quad
h\geq\log_2 n
\]

với cây nhị phân có chiều cao \(h\). Cận này không đủ để chứng minh \(n-1\), vì nó chỉ đếm số kết quả cần phân biệt.

Lập luận ứng viên chưa thua bổ sung cấu trúc đặc biệt của bài toán tìm cực đại: mỗi phần tử không phải cực đại phải có ít nhất một bằng chứng thua. Mỗi phép so sánh tạo bằng chứng cho nhiều nhất một phần tử. Có \(n-1\) phần tử không phải cực đại, nên cần ít nhất \(n-1\) phép so sánh.

Đây là ví dụ cho thấy không phải lúc nào đếm lá của cây quyết định cũng cho cận mạnh nhất. Cần khai thác cấu trúc của những thông tin mà một phép so sánh có thể cung cấp.

## 7. Cận dưới là chặt: thuật toán đạt \(n-1\)

Ta đã có hai kết quả:

- Mọi thuật toán so sánh đúng cần ít nhất \(n-1\) phép so sánh trong trường hợp xấu nhất.
- Thuật toán quét tuyến tính tìm được cực đại bằng đúng \(n-1\) phép so sánh.

Do đó:

\[
\boxed{C_{\min}(n)=n-1}
\]

Đây là số phép so sánh tối ưu chính xác, không chỉ là cùng bậc tiệm cận.

Với \(n\geq2\):

\[
C_{\min}(n)=\Theta(n)
\]

Thuật toán quét là tối ưu trong mô hình so sánh theo tiêu chí số phép so sánh.

### 7.1. Ví dụ với tám phần tử

Với \(n=8\), thuật toán quét cần:

\[
8-1=7
\]

phép so sánh.

Cận dưới cũng yêu cầu ít nhất 7 phép. Không thuật toán so sánh nào có thể bảo đảm tìm cực đại của tám khóa phân biệt bằng 6 phép hoặc ít hơn.

## 8. Bảng diễn giải theo kích thước đầu vào

| Số phần tử \(n\) | Cận dưới | Số phép của thuật toán quét |
|---:|---:|---:|
| 1 | 0 | 0 |
| 2 | 1 | 1 |
| 3 | 2 | 2 |
| 8 | 7 | 7 |
| 100 | 99 | 99 |
| 1.000.000 | 999.999 | 999.999 |

Ở mọi kích thước \(n\geq1\), thuật toán quét đạt cận dưới chính xác.

## 9. Vì sao không thể dùng ít hơn bằng cách so sánh theo nhóm?

Trong mô hình so sánh cơ bản, một phép so sánh nhận hai khóa và trả về quan hệ giữa chúng. Kết quả chỉ chứng minh phần tử nhỏ hơn không thể là cực đại. Dù một phép so sánh có thể giúp suy ra nhiều quan hệ thứ tự qua tính bắc cầu, nó vẫn chỉ tạo ra một phần tử thua mới trực tiếp.

Ví dụ:

\[
a>b,\qquad b>c
\]

Từ đó suy ra \(a>c\), nhưng phần tử \(c\) đã bị loại khi so sánh với \(b\); phép so sánh thứ hai không loại thêm một ứng viên chưa thua nào ngoài \(c\). Muốn chứng minh cả \(b\) và \(c\) không phải cực đại, cần hai phần tử thua khác nhau và do đó cần hai kết quả so sánh thích hợp.

Nếu phần cứng hỗ trợ phép lấy cực đại của một vector bằng một lệnh SIMD, lệnh đó có thể thực hiện nhiều so sánh phần cứng song song. Khi ấy đơn vị đếm không còn là một phép so sánh vô hướng. Cận dưới \(n-1\) vẫn nói về tổng số quan hệ so sánh nhị phân cần thiết trong mô hình đã định nghĩa; thời gian tường có thể khác khi nhiều phép so sánh chạy đồng thời.

## 10. Khóa trùng nhau

Chứng minh cận dưới thường giả định các khóa phân biệt để phần tử thua trong một phép so sánh được xác định rõ. Đây là giả định đủ cho cận trong trường hợp xấu nhất: thuật toán phải xử lý được cả đầu vào mà mọi khóa đều phân biệt.

Nếu khóa có thể trùng:

- Phép so sánh có thể trả về bằng nhau.
- Nhiều phần tử có thể cùng đạt giá trị lớn nhất.
- Thuật toán có thể trả về bất kỳ phần tử nào trong nhóm cực đại.

Các trường hợp bằng nhau không làm thuật toán quét cần nhiều hơn \(n-1\) phép so sánh. Nhưng để chứng minh cận dưới trong trường hợp xấu nhất, chỉ cần xét tập con đầu vào có khóa phân biệt. Vì thuật toán phải đúng trên cả tập con đó, cận \(n-1\) vẫn áp dụng.

Nếu bài toán yêu cầu trả về tất cả vị trí có giá trị lớn nhất, đặc tả đã thay đổi. Thuật toán phải xác định cực đại rồi còn phải tìm mọi phần tử bằng cực đại; cận và số phép so sánh cần được phân tích theo yêu cầu mới.

## 11. Tìm giá trị lớn nhất và tìm chỉ số lớn nhất

Hai cách trả kết quả phổ biến:

- Trả về giá trị cực đại.
- Trả về chỉ số hoặc tham chiếu đến phần tử cực đại.

Trong mô hình so sánh, thuật toán quét có thể lưu chỉ số bestIndex thay vì sao chép giá trị. Số phép so sánh vẫn là \(n-1\), và bộ nhớ phụ vẫn \(O(1)\).

Nếu phần tử là bản ghi lớn, lưu chỉ số có thể giảm chi phí sao chép dữ liệu. Tuy nhiên, thao tác đọc khóa và truy cập phần tử phải được tính theo mô hình bộ nhớ cụ thể.

## 12. Cận dưới số phép so sánh và cận dưới thời gian

Nếu mỗi phép so sánh có chi phí hằng số, cận dưới số phép so sánh kéo theo cận dưới thời gian:

\[
T(n)=\Omega(n)
\]

Thuật toán quét có \(n-1\) phép so sánh và số thao tác phụ tuyến tính, nên:

\[
T(n)=\Theta(n)
\]

Nhưng hai phát biểu không hoàn toàn đồng nghĩa:

- Cận số phép so sánh đo số lần thuật toán yêu cầu so sánh hai khóa.
- Cận thời gian đo tổng công việc trong mô hình máy, có thể bao gồm đọc dữ liệu, truy cập bộ nhớ, điều khiển vòng lặp và ghi kết quả.

Trong một mô hình mà phép so sánh có chi phí không hằng số, chẳng hạn so sánh hai chuỗi dài, tổng thời gian phụ thuộc độ dài khóa và số ký tự phải kiểm tra. Cận \(n-1\) vẫn là cận số lần gọi comparator, nhưng chưa mô tả đầy đủ chi phí ký tự.

## 13. Đầu vào phải được xem xét đầy đủ

Với các khóa tổng quát, thuật toán không thể bỏ qua một phần tử chưa được kiểm tra rồi vẫn bảo đảm tìm cực đại. Một phần tử chưa được so sánh có thể có giá trị lớn hơn mọi phần tử đã xét.

Đối với thuật toán quét, mỗi phần tử ngoài phần tử đầu tiên được so sánh với cực đại hiện tại một lần. Phần tử đầu tiên được dùng làm mốc ban đầu, không cần so sánh với chính nó.

Nếu dữ liệu nằm trên đĩa hoặc đến từ luồng:

- Có thể phải đọc từng phần tử để loại trừ khả năng nó lớn hơn cực đại hiện tại.
- Cận số phép so sánh vẫn là \(n-1\) trong mô hình so sánh.
- Cận I/O phụ thuộc kích thước block, cách lưu trữ và khả năng đọc tuần tự.

Không nên suy ra số lần đọc đĩa chỉ từ số phép so sánh nếu mô hình I/O chưa được định nghĩa.

## 14. Có thể tìm cực đại song song không?

Thuật toán có thể chia dãy thành các nhóm, tìm cực đại cục bộ rồi so sánh các cực đại cục bộ. Cách này tạo cấu trúc cây và có thể giảm độ sâu phụ thuộc (span).

Ví dụ, nếu chia thành các cặp:

1. So sánh các phần tử theo cặp.
2. Giữ phần tử thắng ở mỗi cặp.
3. Lặp lại trên các phần tử thắng.

Với \(n\) là lũy thừa của 2, số vòng là \(\log_2 n\). Các phép so sánh trong cùng một vòng có thể chạy song song, nhưng tổng số phép so sánh vẫn:

\[
\frac n2+\frac n4+\cdots+1=n-1
\]

Nếu \(n\) không phải lũy thừa của 2, có thể ghép các phần tử theo tầng và chuyển phần tử lẻ sang tầng tiếp theo; tổng số phép so sánh vẫn \(n-1\).

Do đó:

- **Work:** tổng số phép so sánh là \(n-1=\Theta(n)\).
- **Span:** với cây cân bằng, số vòng so sánh là \(\Theta(\log n)\).
- **Số bộ xử lý:** nếu có đủ tài nguyên, một tầng có thể dùng nhiều phép so sánh đồng thời.

Song song hóa giảm thời gian theo đường găng, không làm biến mất cận dưới tổng số phép so sánh trong mô hình nhị phân.

## 15. Phân biệt tìm cực đại với tìm hai phần tử lớn nhất

Tìm một phần tử lớn nhất cần \(n-1\) phép so sánh. Nếu yêu cầu tìm cả phần tử lớn thứ hai, bài toán khó hơn vì cần xác định những phần tử đã thua trực tiếp trước cực đại.

Một thuật toán dạng giải đấu có thể ghi lại danh sách đối thủ mà phần tử thắng cuối cùng đã đánh bại. Phần tử lớn thứ hai phải là phần tử lớn nhất trong danh sách đối thủ đó.

Với giải đấu cân bằng và \(n\) là lũy thừa của 2, cực đại đã thắng \(\log_2 n\) đối thủ. Tìm lớn thứ hai cần thêm \(\log_2 n-1\) phép so sánh sau khi đã tìm cực đại. Tổng số phép so sánh là:

\[
n-1+\log_2 n-1
\]

Phần mở rộng này cho thấy thay đổi yêu cầu đầu ra có thể làm cận dưới thay đổi. Không được dùng cận \(n-1\) của bài toán tìm một cực đại để kết luận cho bài toán tìm nhiều thứ hạng.

## 16. Khi nào cận so sánh không phải toàn bộ câu chuyện?

Một số miền khóa có cấu trúc cho phép dùng thông tin ngoài phép so sánh:

- Khóa là số nguyên trong miền nhỏ, có thể dùng bảng đánh dấu hoặc cấu trúc trực tiếp.
- Dữ liệu đã được tiền xử lý hoặc có metadata bảo đảm một phần tử là cực đại.
- Phần cứng có phép toán vector xử lý nhiều lane cùng lúc.
- Dữ liệu được tổ chức thành cây có sẵn cực đại ở nút gốc.

Trong các trường hợp này, mô hình đầu vào hoặc đơn vị chi phí đã thay đổi. Cận \(n-1\) áp dụng cho bài toán tổng quát trong mô hình so sánh, không phải một định luật cho mọi biểu diễn dữ liệu và mọi phần cứng.

Ngay cả khi không dùng phép so sánh, nếu thuật toán phải đọc một dãy tùy ý chưa có metadata, nó vẫn cần xem xét đủ thông tin để không bỏ sót một phần tử cực đại. Cận thời gian hoặc I/O cho yêu cầu đọc dữ liệu cần được chứng minh theo mô hình tương ứng.

## 17. Quy trình chứng minh một cận dưới

Khi phân tích một bài toán bằng cận dưới, có thể làm theo trình tự:

1. Xác định chính xác đầu ra cần trả về.
2. Nêu mô hình tính toán, ở đây là phép so sánh nhị phân giữa hai khóa.
3. Xác định các khả năng đầu vào mà thuật toán phải phân biệt.
4. Chọn một đại lượng tiến triển, ở đây là số ứng viên chưa thua.
5. Chứng minh mỗi thao tác chỉ thay đổi đại lượng đó một lượng bị chặn.
6. Xác định điều kiện dừng cần thiết để thuật toán đúng.
7. Từ trạng thái ban đầu và trạng thái cuối, suy ra số thao tác tối thiểu.
8. Tìm thuật toán đạt cận để chứng minh tính chặt.
9. Kiểm tra các giả định như khóa phân biệt, thứ tự toàn phần và chi phí comparator.
10. Phân biệt cận cho số phép so sánh với cận thời gian, bộ nhớ và I/O.

Với bài toán tìm cực đại, đại lượng phù hợp là số ứng viên chưa thua. Nó bắt đầu bằng \(n\), phải kết thúc bằng 1, và mỗi phép so sánh loại bỏ nhiều nhất một ứng viên.

## 18. Những lỗi thường gặp

- **Dùng cận \(\Omega(\log n)\) từ số lá cây quyết định rồi dừng lại.** Cận đó quá yếu cho bài toán tìm cực đại; cần khai thác số phần tử phải thua.
- **Cho rằng một phép so sánh loại bỏ hai ứng viên.** Với hai ứng viên được so sánh, chỉ phần tử thua bị loại; phần tử thắng vẫn có thể là cực đại.
- **Quên chứng minh thuật toán đạt cận.** Cận dưới chỉ cho biết giới hạn; cần một thuật toán có \(n-1\) phép để kết luận tối ưu.
- **Nhầm cận dưới trường hợp xấu nhất với mọi đầu vào.** Một số đầu vào có thể được xử lý với ít phép hơn nếu có thông tin phụ.
- **Không nêu mô hình so sánh.** Cận \(n-1\) không tự động áp dụng cho mô hình khai thác bit, miền khóa hoặc phép toán vector.
- **Bỏ qua trường hợp \(n=0\) và \(n=1\).** Dãy rỗng không có cực đại; một phần tử cần 0 phép so sánh.
- **Cho rằng song song hóa làm giảm tổng work.** Cây giải đấu vẫn dùng tổng cộng \(n-1\) phép so sánh, dù span giảm còn \(O(\log n)\).
- **Áp dụng cận tìm một cực đại cho bài toán tìm nhiều thứ hạng.** Đầu ra khác có thể cần thêm phép so sánh.
- **Coi một lần gọi comparator luôn là thời gian hằng số.** So sánh chuỗi hoặc khóa lớn có thể phụ thuộc kích thước biểu diễn.
- **Nhầm số phép so sánh với số lần đọc dữ liệu hoặc I/O.** Các đại lượng cần mô hình riêng.

## 19. Bài tập tự luyện

**Bài 1.** Một thuật toán so sánh đã thực hiện 6 phép so sánh trên 10 phần tử có khóa phân biệt. Theo lập luận ứng viên chưa thua, còn ít nhất bao nhiêu ứng viên có thể là lớn nhất?

**Gợi ý đáp án:** Ban đầu có 10 ứng viên. Mỗi phép so sánh loại bỏ nhiều nhất một ứng viên, nên sau 6 phép còn ít nhất \(10-6=4\) ứng viên chưa thua. Thuật toán chưa thể chứng nhận một phần tử là lớn nhất.

**Bài 2.** Chứng minh thuật toán quét từ trái sang phải dùng đúng \(n-1\) phép so sánh khi \(n\geq1\).

**Gợi ý đáp án:** Phần tử đầu tiên được gán làm cực đại hiện tại mà không cần so sánh. Mỗi một trong \(n-1\) phần tử còn lại được so sánh đúng một lần với cực đại hiện tại. Tổng số phép là \(n-1\).

**Bài 3.** Một cây giải đấu tìm cực đại của 16 phần tử. Tổng số phép so sánh là bao nhiêu? Nếu các so sánh cùng tầng chạy song song, số vòng là bao nhiêu?

**Gợi ý đáp án:** Tổng work là \(16-1=15\) phép so sánh. Cây cân bằng có \(\log_2 16=4\) tầng, nên span theo số vòng là 4.

**Bài 4.** Vì sao cận \(\Omega(\log n)\) từ số lá cây quyết định chưa chứng minh được cận \(\Omega(n)\) cho bài toán tìm cực đại?

**Gợi ý đáp án:** Đếm lá chỉ dùng việc có \(n\) khả năng phần tử cực đại, nên cho cận \(\log_2 n\). Nó không khai thác rằng mỗi phần tử không phải cực đại phải thua ít nhất một phép so sánh và mỗi phép chỉ tạo được tối đa một phần tử thua mới. Đếm ứng viên hoặc bằng chứng thua mới cho cận \(n-1\).

## Kết luận

Trong mô hình so sánh với \(n\) khóa phân biệt, mỗi phép so sánh chỉ có thể loại bỏ nhiều nhất một ứng viên chưa thua khỏi khả năng là phần tử lớn nhất. Ban đầu có \(n\) ứng viên và khi kết thúc chỉ được còn một, nên mọi thuật toán đúng cần ít nhất \(n-1\) phép so sánh trong trường hợp xấu nhất. Thuật toán quét tuyến tính dùng đúng \(n-1\) phép, vì vậy đạt cận dưới và tối ưu chính xác về số phép so sánh. Khi diễn giải kết quả, cần giữ rõ mô hình so sánh, giả định đầu vào và phân biệt tổng work với thời gian, span, bộ nhớ hoặc chi phí I/O.
