# Tiền điều kiện, hậu điều kiện và quan hệ giữa chúng

## 1. Vì sao cần đặc tả trước khi phân tích thuật toán?

Một thuật toán nhận dữ liệu đầu vào, thực hiện các phép tính và tạo ra kết quả. Để xác định thuật toán có đúng hay không, ta cần nói rõ hai điều: đầu vào nào được phép đưa vào thuật toán và kết quả nào được xem là đúng.

Hai yêu cầu đó được diễn đạt bằng **tiền điều kiện** và **hậu điều kiện**:

- **Tiền điều kiện** mô tả những gì phải đúng trước khi thuật toán bắt đầu.
- **Hậu điều kiện** mô tả những gì thuật toán cam kết đúng sau khi hoàn tất.

Cặp điều kiện này tạo thành một đặc tả có thể dùng để thiết kế, kiểm chứng và so sánh thuật toán. Trong phân tích thuật toán, đặc tả còn giúp xác định miền đầu vào cần xét khi đánh giá thời gian và bộ nhớ. Một kết luận về độ phức tạp chỉ có ý nghĩa khi kích thước đầu vào và các giả định về dữ liệu được xác định rõ.

Bài học thuộc module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, tập trung vào phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Ta sẽ dùng logic mệnh đề, quan hệ giữa trạng thái trước và sau khi chạy lệnh, cùng ký pháp bộ ba Hoare để diễn đạt và chứng minh hợp đồng của một đoạn chương trình.

Sau bài học, người học có thể:

- Phân biệt tiền điều kiện, hậu điều kiện và điều kiện bất biến.
- Viết đặc tả cho một thao tác hoặc hàm bằng các mệnh đề có thể kiểm tra.
- Diễn giải bộ ba Hoare và điều kiện để bộ ba đó đúng.
- Kiểm tra quan hệ giữa tiền điều kiện, chương trình và hậu điều kiện.
- Tính tiền điều kiện yếu nhất cho các phép gán và một số cấu trúc điều khiển cơ bản.
- Nhận ra đặc tả quá mạnh, quá yếu hoặc không đủ để bảo đảm tính đúng đắn.
- Phân biệt tính đúng từng phần với tính đúng toàn phần, bao gồm yêu cầu kết thúc.

## 2. Trạng thái chương trình và mệnh đề logic

Để nói về điều gì đúng trước và sau khi chạy chương trình, ta cần khái niệm **trạng thái**. Một trạng thái là tập hợp giá trị hiện tại của các biến và dữ liệu mà chương trình có thể quan sát hoặc thay đổi.

Ví dụ, với hai biến nguyên x và y, một trạng thái có thể là:

\[
\sigma = \{x \mapsto 4,\ y \mapsto 7\}
\]

Một **mệnh đề** là phát biểu có giá trị đúng hoặc sai trên một trạng thái. Ví dụ:

\[
P(x,y): x \ge 0 \land y \ge 0
\]

Mệnh đề P đúng trong trạng thái vừa nêu. Mệnh đề:

\[
Q(x,y): x > y
\]

lại sai vì 4 không lớn hơn 7.

Mệnh đề có thể nói về:

- Giá trị và miền của đầu vào, chẳng hạn n là số nguyên không âm.
- Quan hệ giữa nhiều biến, chẳng hạn left <= right.
- Thuộc tính của cấu trúc dữ liệu, chẳng hạn mảng đã được sắp xếp tăng dần.
- Quan hệ giữa dữ liệu trước và sau khi chạy, chẳng hạn kết quả bằng tổng các phần tử đầu vào.

Các ký hiệu logic thường dùng:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(P \land Q\) | P và Q cùng đúng |
| \(P \lor Q\) | Ít nhất một trong P hoặc Q đúng |
| \(\neg P\) | Phủ định của P |
| \(P \Rightarrow Q\) | Nếu P đúng thì Q đúng |
| \(\forall x\) | Với mọi giá trị x trong miền xét |
| \(\exists x\) | Tồn tại ít nhất một giá trị x trong miền xét |

Khi viết đặc tả, cần nói rõ miền giá trị. Chẳng hạn, n là số nguyên không âm khác với n là số thực không âm. Điều kiện chỉ số mảng cũng phụ thuộc vào quy ước đánh chỉ số và kích thước mảng.

## 3. Tiền điều kiện

Tiền điều kiện, thường ký hiệu là P, là mệnh đề phải đúng trước khi thực hiện thao tác hoặc chương trình. Nó xác định miền trạng thái đầu vào mà đặc tả cam kết xử lý.

Ví dụ, thao tác lấy phần tử ở vị trí i của mảng A có thể yêu cầu:

\[
P: 0 \le i < \operatorname{length}(A)
\]

Tiền điều kiện bảo đảm vị trí i tồn tại. Nếu thuật toán còn yêu cầu mảng đã được sắp xếp tăng dần, ta bổ sung thuộc tính đó:

\[
P:
0 \le i < \operatorname{length}(A)
\land
\forall j,\ 0 \le j < \operatorname{length}(A)-1
\Rightarrow A[j] \le A[j+1]
\]

Một tiền điều kiện tốt cần đáp ứng ba yêu cầu:

1. **Đủ rõ:** người gọi biết phải cung cấp dữ liệu nào.
2. **Có thể kiểm tra hoặc chứng minh:** điều kiện được diễn đạt bằng các thuộc tính xác định, tránh những từ mơ hồ như “dữ liệu hợp lệ” nếu chưa định nghĩa hợp lệ nghĩa là gì.
3. **Không hạn chế quá mức:** chỉ yêu cầu những gì thuật toán thực sự cần để bảo đảm cam kết.

Ví dụ, hàm tìm phần tử lớn nhất trong một mảng có thể yêu cầu mảng không rỗng:

\[
P: n = \operatorname{length}(A) \land n > 0
\]

Nếu thuật toán được thiết kế để xử lý cả mảng rỗng bằng cách trả về một giá trị trạng thái riêng, tiền điều kiện có thể được nới rộng. Việc lựa chọn phụ thuộc vào hợp đồng mà người thiết kế muốn cung cấp.

Tiền điều kiện không nhất thiết phải được kiểm tra bằng câu lệnh if ở đầu hàm. Trong một hợp đồng, nó có thể là trách nhiệm của bên gọi. Tuy nhiên, ở những ranh giới hệ thống cần bảo vệ dữ liệu, chương trình thường kiểm tra các điều kiện quan trọng để báo lỗi sớm và dễ chẩn đoán.

## 4. Hậu điều kiện

Hậu điều kiện, thường ký hiệu là Q, là mệnh đề phải đúng sau khi chương trình hoàn tất bình thường, với giả định tiền điều kiện đã được thỏa mãn.

Ví dụ, hàm tính tổng các phần tử của mảng A có thể có hậu điều kiện:

\[
Q: result = \sum_{i=0}^{n-1} A[i]
\]

Hậu điều kiện cần mô tả kết quả theo ý nghĩa của bài toán, thay vì chỉ nhắc lại cách cài đặt. Nếu chỉ viết “result đã được gán” thì đặc tả không cho biết kết quả có chính xác hay không.

Một số ví dụ:

| Thao tác | Hậu điều kiện có ý nghĩa |
|---|---|
| Tăng x lên 1 | Giá trị mới của x bằng giá trị cũ cộng 1 |
| Tìm phần tử lớn nhất | Kết quả là một phần tử của mảng và không nhỏ hơn bất kỳ phần tử nào |
| Sắp xếp mảng | Mảng đầu ra không giảm và chứa đúng các phần tử của đầu vào |
| Tìm kiếm giá trị v | Nếu báo tìm thấy, vị trí trả về chứa v; nếu báo không thấy, không vị trí hợp lệ nào chứa v |

Với thao tác thay đổi dữ liệu, hậu điều kiện thường cần liên hệ trạng thái trước và trạng thái sau. Ta có thể dùng tên riêng cho giá trị cũ, ví dụ \(x_0\), để tránh nhầm lẫn:

\[
Q: x_{\text{new}} = x_0 + 1
\]

Nếu chỉ viết \(x = x + 1\) mà không phân biệt giá trị trước và sau, biểu thức có thể không rõ nghĩa trong logic đặc tả.

Hậu điều kiện cũng có thể là một quan hệ giữa đầu vào và đầu ra. Ví dụ, với hàm căn bậc hai nguyên, nếu đầu vào là số nguyên n không âm và đầu ra là r, có thể yêu cầu:

\[
Q: r \ge 0
\land r^2 \le n
\land n < (r+1)^2
\]

Điều kiện này xác định r là phần nguyên của căn bậc hai của n mà không phụ thuộc vào cách thuật toán tính r.

## 5. Quan hệ giữa tiền điều kiện, chương trình và hậu điều kiện

Tiền điều kiện và hậu điều kiện không phải hai mệnh đề độc lập. Chúng liên hệ với nhau thông qua hành vi của chương trình.

Gọi:

- P là tiền điều kiện.
- C là đoạn chương trình hoặc thao tác.
- Q là hậu điều kiện.

Ta viết **bộ ba Hoare**:

\[
\{P\}\ C\ \{Q\}
\]

Bộ ba này biểu diễn phát biểu: nếu chương trình C bắt đầu trong một trạng thái thỏa mãn P và C kết thúc bình thường, thì trạng thái sau khi chạy thỏa mãn Q.

Đây là ý nghĩa của tính đúng từng phần. Ta sẽ phân biệt yêu cầu kết thúc ở phần sau.

Ví dụ:

\[
\{x \ge 0\}\quad x := x+1 \quad \{x \ge 1\}
\]

Nếu x ban đầu không âm, sau phép gán x tăng thêm một đơn vị nên x mới ít nhất bằng 1. Bộ ba đúng.

Một ví dụ khác:

\[
\{a \le b\}\quad m := b \quad \{m \ge a \land m=b\}
\]

Sau phép gán, m bằng b. Vì tiền điều kiện bảo đảm a không lớn hơn b, hậu điều kiện được thỏa mãn.

### 5.1. Điều kiện logic để bộ ba đúng

Với chương trình xác định và kết thúc bình thường, có thể hiểu quan hệ trên như sau: mọi trạng thái đầu thỏa P, khi chạy C, phải tạo ra trạng thái cuối thỏa Q.

Nếu ký hiệu \(C(\sigma)\) là trạng thái sau khi chạy C từ trạng thái đầu \(\sigma\), thì:

\[
\forall \sigma,\quad
P(\sigma) \land C\text{ kết thúc}
\Rightarrow Q(C(\sigma))
\]

Trong mô hình có nhiều kết quả có thể xảy ra, yêu cầu được áp dụng cho mọi kết quả mà chương trình được phép tạo ra. Điều này ngăn ta chứng minh đúng bằng cách chỉ chọn một đường chạy thuận lợi.

### 5.2. Tiền điều kiện đủ và tiền điều kiện cần

Một tiền điều kiện của hợp đồng thường là điều kiện **đủ** để bảo đảm hậu điều kiện. Nó không nhất thiết là điều kiện yếu nhất hoặc điều kiện duy nhất có thể dùng.

Ví dụ, với lệnh:

    x = x + 1

và hậu điều kiện x >= 1, tiền điều kiện x >= 0 là đủ. Nhưng x >= 5 cũng đủ, dù hạn chế đầu vào nhiều hơn mức cần thiết. Tiền điều kiện x >= 0 hữu ích hơn vì cho phép nhiều đầu vào hợp lệ hơn.

Ngược lại, nếu tiền điều kiện quá yếu, bộ ba có thể sai. Với cùng lệnh trên, tiền điều kiện true không bảo đảm hậu điều kiện x >= 1 vì đầu vào x = -4 sẽ tạo ra x = -3.

## 6. Kiểm chứng một đặc tả bằng ví dụ

Một cách thực hành tốt là chọn trạng thái biên để kiểm tra mối quan hệ P, C và Q. Các ví dụ không thay thế chứng minh tổng quát, nhưng giúp phát hiện lỗi trong đặc tả.

Xét đoạn chương trình:

    if (a >= b) {
        m = a;
    } else {
        m = b;
    }

Ta muốn m là giá trị lớn nhất trong hai số a và b. Có thể viết:

\[
P: a,b \in \mathbb{Z}
\]

\[
Q: (m \ge a) \land (m \ge b)
\land (m=a \lor m=b)
\]

Để kiểm tra, xét hai trường hợp:

- Nếu a >= b, chương trình gán m = a. Khi đó m >= a đúng, m >= b đúng và m = a đúng.
- Nếu a < b, chương trình gán m = b. Khi đó m >= a đúng, m >= b đúng và m = b đúng.

Hai nhánh bao phủ mọi quan hệ thứ tự giữa a và b, vì vậy hậu điều kiện được thỏa mãn.

Nếu chỉ dùng hậu điều kiện m >= a và m >= b, chương trình có thể trả về một số rất lớn không phải a hoặc b mà vẫn thỏa. Mệnh đề m = a hoặc m = b làm đặc tả chặt chẽ hơn và bảo đảm kết quả là một trong hai đầu vào.

Một ví dụ phản chứng:

    x = x - 1

Đặc tả dự định:

\[
\{x \ge 0\}\quad x := x-1 \quad \{x \ge 0\}
\]

Chọn đầu vào x = 0. Sau lệnh, x = -1, làm hậu điều kiện sai. Chỉ một phản ví dụ là đủ bác bỏ bộ ba.

Có thể sửa theo hai hướng, tùy yêu cầu bài toán:

- Nếu muốn kết quả không âm, yêu cầu tiền điều kiện x >= 1.
- Nếu đầu vào được phép bằng 0, sửa hậu điều kiện thành x >= -1.

Việc sửa phải dựa trên ý nghĩa nghiệp vụ của thao tác, không chỉ nhằm làm cho phép chứng minh dễ hơn.

## 7. Tiền điều kiện yếu nhất

Khi đã biết chương trình C và hậu điều kiện Q, ta có thể hỏi: điều kiện đầu vào yếu nhất nào vẫn bảo đảm Q sau khi chạy C?

Điều kiện đó được gọi là **tiền điều kiện yếu nhất**, ký hiệu:

\[
wp(C,Q)
\]

Nó là điều kiện đủ yếu để mọi trạng thái đầu thỏa mãn nó đều dẫn đến trạng thái cuối thỏa Q, theo ngữ nghĩa đang xét. Nếu một trạng thái thỏa mãn tiền điều kiện yếu nhất thì trạng thái đó được chấp nhận; nới lỏng thêm nữa có thể làm mất bảo đảm Q.

### 7.1. Phép gán

Với phép gán đơn giản:

    x = E

tiền điều kiện yếu nhất cho hậu điều kiện Q được tính bằng cách thay mọi lần xuất hiện của x trong Q bằng biểu thức E:

\[
wp(x := E,Q)=Q[E/x]
\]

Ví dụ:

    x = x + 2

Hậu điều kiện mong muốn:

\[
Q: x \ge 10
\]

Thay x mới bằng x cũ cộng 2:

\[
wp(x := x+2,\ x \ge 10)
\equiv x+2 \ge 10
\]

Rút gọn:

\[
wp \equiv x \ge 8
\]

Vì vậy, nếu x ban đầu ít nhất bằng 8, sau phép gán x = x + 2 thì x mới ít nhất bằng 10.

Ví dụ có hai biến:

    y = x * 3

Nếu hậu điều kiện là y > 12, tiền điều kiện yếu nhất là:

\[
3x > 12
\]

Nếu x là số nguyên, điều kiện tương đương x >= 5. Nếu x là số thực, điều kiện tương đương x > 4. Miền kiểu dữ liệu ảnh hưởng đến bước rút gọn.

Khi biểu thức có thể không xác định, chẳng hạn phép chia cho 0 hoặc truy cập chỉ số ngoài phạm vi, tiền điều kiện phải bao gồm điều kiện để biểu thức được xác định. Ví dụ, với phép gán y = a / b, cần có b khác 0; nếu dùng số nguyên có giới hạn, còn phải xét các trường hợp tràn theo ngôn ngữ.

### 7.2. Hai phép gán liên tiếp

Xét chương trình:

    x = x + 1
    y = 2 * x

Muốn hậu điều kiện cuối là y >= 10, ta tính ngược từ lệnh cuối:

\[
wp(y := 2x,\ y \ge 10)
\equiv 2x \ge 10
\equiv x \ge 5
\]

Sau đó tính ngược qua lệnh đầu:

\[
wp(x := x+1,\ x \ge 5)
\equiv x+1 \ge 5
\equiv x \ge 4
\]

Vậy tiền điều kiện yếu nhất của cả chuỗi là:

\[
wp(C,\ y \ge 10) \equiv x \ge 4
\]

Nếu x ban đầu bằng 4, sau lệnh thứ nhất x bằng 5, sau lệnh thứ hai y bằng 10. Hậu điều kiện được thỏa mãn.

### 7.3. Câu lệnh điều kiện

Với câu lệnh:

    if B:
        C1
    else:
        C2

tiền điều kiện yếu nhất là:

\[
wp(C,Q)=
(B \Rightarrow wp(C_1,Q))
\land
(\neg B \Rightarrow wp(C_2,Q))
\]

Ý nghĩa: nếu điều kiện B đúng thì nhánh thứ nhất phải bảo đảm Q; nếu B sai thì nhánh thứ hai phải bảo đảm Q.

Ví dụ, xét phép chọn số lớn nhất ở phần trước. Hậu điều kiện yêu cầu m >= a và m >= b, đồng thời m bằng một trong hai đầu vào. Với nhánh B là a >= b:

- Nhánh gán m = a thỏa Q khi a >= b.
- Nhánh còn lại gán m = b thỏa Q khi a < b.

Do đó, với đầu vào là các số nguyên, tiền điều kiện có thể là true: mọi cặp a, b đều được xử lý.

### 7.4. Ghép nối chương trình

Với hai đoạn lệnh C1 rồi C2:

\[
wp(C_1;C_2,Q)
=
wp(C_1,wp(C_2,Q))
\]

Ta tính từ cuối chương trình về đầu chương trình. Trước hết tìm điều kiện cần có trước C2 để Q đúng; sau đó tìm điều kiện cần có trước C1 để điều kiện trung gian đó đúng.

Cách tính ngược này hữu ích khi thiết kế chương trình từ yêu cầu đầu ra. Nó giúp xác định đầu vào phải thỏa điều gì trước khi viết mã.

## 8. Phân biệt tính đúng từng phần và tính đúng toàn phần

Bộ ba Hoare cơ bản:

\[
\{P\}\ C\ \{Q\}
\]

thường diễn đạt **tính đúng từng phần**: nếu C kết thúc, trạng thái cuối thỏa Q. Phát biểu này không tự chứng minh rằng C chắc chắn kết thúc.

Ví dụ:

    while (x >= 0):
        x = x + 1

Với tiền điều kiện x >= 0, vòng lặp không kết thúc trong số học nguyên không giới hạn. Một phát biểu chỉ nói rằng “nếu vòng lặp kết thúc thì Q đúng” có thể đúng một cách rỗng khi không có lần chạy nào kết thúc. Điều đó không đủ để gọi thuật toán là đúng theo yêu cầu thực tế.

**Tính đúng toàn phần** gồm hai nghĩa vụ:

1. Nếu đầu vào thỏa P, chương trình phải kết thúc sau hữu hạn bước.
2. Khi kết thúc, trạng thái phải thỏa Q.

Vì vậy, khi đặc tả một thuật toán cần trả kết quả, ta thường phải chứng minh cả tính đúng của kết quả và sự kết thúc.

Một công cụ thường dùng để chứng minh vòng lặp kết thúc là **hàm biến thể** (variant): một đại lượng được xác định trên trạng thái vòng lặp, có giá trị trong tập có thứ tự tốt, và giảm nghiêm ngặt sau mỗi lượt. Vì không thể giảm nghiêm ngặt vô hạn lần trong một tập như số nguyên không âm, vòng lặp phải kết thúc.

Ví dụ:

    while (i < n):
        i = i + 1

Với tiền điều kiện i <= n và i là số nguyên, có thể chọn biến thể:

\[
V = n-i
\]

Trong mỗi lượt, i tăng 1 nên V giảm 1. Khi i đạt n, điều kiện sai và vòng lặp dừng. Nếu i ban đầu lớn hơn n, vòng lặp cũng dừng ngay; khi đó cần điều chỉnh miền tiền điều kiện hoặc cách chọn biến thể nếu muốn chứng minh một phát biểu tổng quát hơn.

## 9. Đặc tả cho hàm và cấu trúc dữ liệu

Trong phát triển phần mềm, tiền điều kiện và hậu điều kiện thường được viết như hợp đồng của hàm. Một hợp đồng tốt nói rõ điều kiện gọi hàm và kết quả mà hàm cam kết trả về.

Ví dụ, hàm tìm phần tử lớn nhất:

**Tiền điều kiện:**

\[
P: n = \operatorname{length}(A) \land n > 0
\]

**Hậu điều kiện:**

\[
Q:
0 \le result < n
\land
\forall j,\ 0 \le j < n
\Rightarrow A[result] \ge A[j]
\]

Hợp đồng này yêu cầu hàm trả về chỉ số của một phần tử lớn nhất. Nếu có nhiều phần tử cùng đạt cực đại, bất kỳ chỉ số nào trong số đó đều được chấp nhận. Nếu yêu cầu phải trả về chỉ số nhỏ nhất trong các vị trí cực đại, cần bổ sung điều kiện:

\[
\forall j,\ 0 \le j < result
\Rightarrow A[j] < A[result]
\]

Đối với hàm sắp xếp, chỉ yêu cầu đầu ra không giảm là chưa đủ. Thuật toán có thể xóa hết dữ liệu và trả về một mảng toàn số 0 mà vẫn thỏa tính không giảm. Hậu điều kiện cần đồng thời bảo đảm:

1. Thứ tự: với mọi i hợp lệ, A[i] <= A[i+1].
2. Bảo toàn phần tử: đầu ra chứa đúng đa tập phần tử của đầu vào.

Có thể diễn đạt thuộc tính thứ hai bằng quan hệ đa tập:

\[
\operatorname{multiset}(A_{\text{out}})
=
\operatorname{multiset}(A_{\text{in}})
\]

Đây là ví dụ cho thấy hậu điều kiện phải phản ánh đầy đủ ý nghĩa của kết quả, không chỉ một thuộc tính dễ kiểm tra.

## 10. Chất lượng đặc tả và những lỗi thường gặp

Một đặc tả có thể đúng về mặt logic nhưng vẫn ít giá trị nếu không mô tả đủ yêu cầu. Hãy chú ý các lỗi sau:

1. **Tiền điều kiện quá mạnh:** từ chối nhiều đầu vào mà thuật toán có thể xử lý. Ví dụ, yêu cầu mảng đã sắp xếp khi thuật toán chỉ cần mảng không rỗng.
2. **Tiền điều kiện quá yếu:** cho phép trạng thái khiến chương trình lỗi hoặc không thể bảo đảm kết quả, chẳng hạn cho phép chỉ số ngoài phạm vi.
3. **Hậu điều kiện quá yếu:** chỉ yêu cầu kết quả có tồn tại mà không mô tả kết quả có đúng ý nghĩa hay không.
4. **Hậu điều kiện thiếu quan hệ với đầu vào:** nói kết quả là một số không âm nhưng không bảo đảm nó được tính từ dữ liệu đầu vào.
5. **Bỏ sót trường hợp biên:** mảng rỗng, một phần tử, giá trị trùng nhau, cận bằng nhau hoặc kích thước nhỏ nhất hợp lệ.
6. **Không xét lỗi khi thực thi:** phép chia cho 0, tràn số, truy cập bộ nhớ ngoài phạm vi hoặc lỗi I/O có thể khiến chương trình không đạt hậu điều kiện.
7. **Nhầm tính đúng từng phần với tính đúng toàn phần:** chứng minh kết quả nếu kết thúc nhưng bỏ qua khả năng vòng lặp chạy mãi.

Để đánh giá một đặc tả, hãy tự hỏi:

- Người gọi phải bảo đảm điều gì trước khi gọi?
- Hàm hứa điều gì sau khi trả về bình thường?
- Kết quả có liên hệ chính xác với dữ liệu đầu vào không?
- Các trường hợp biên đã được mô tả chưa?
- Có yêu cầu thuật toán phải kết thúc với mọi đầu vào hợp lệ không?
- Các giả định về kiểu dữ liệu, kích thước và cấu trúc dữ liệu có được nói rõ không?

## 11. Từ đặc tả đến phân tích thời gian và bộ nhớ

Đặc tả xác định miền đầu vào và điều kiện kết quả; phân tích độ phức tạp xác định tài nguyên cần dùng trên miền đó. Hai công việc này bổ sung cho nhau.

Giả sử hàm sắp xếp nhận mảng A có n phần tử. Tiền điều kiện có thể yêu cầu n không âm và các phần tử thuộc kiểu số nguyên. Hậu điều kiện yêu cầu đầu ra được sắp xếp và bảo toàn đa tập phần tử. Sau khi đặc tả rõ, ta mới phân tích số phép so sánh, số lần ghi và bộ nhớ phụ theo n.

Nếu tiền điều kiện còn quy định các phần tử nằm trong khoảng từ 0 đến k, thuật toán có thể tận dụng miền giá trị đó. Khi ấy độ phức tạp có thể phụ thuộc đồng thời vào n và k. Bỏ qua điều kiện miền giá trị có thể khiến mô hình phân tích thiếu biến đầu vào quan trọng.

Một số câu hỏi cần đặt ra khi nối đặc tả với phân tích tài nguyên:

- Kích thước đầu vào được đo bằng số phần tử, số bit, số ký tự hay một tham số khác?
- Tiền điều kiện có giới hạn miền giá trị hoặc cấu trúc dữ liệu không?
- Hậu điều kiện có yêu cầu tạo bản sao, giữ nguyên dữ liệu gốc hoặc duy trì một cấu trúc phụ không?
- Chi phí bộ nhớ có tính cả đầu ra và vùng nhớ phụ không?
- Thuật toán có phải xử lý mọi đầu vào thỏa tiền điều kiện hay chỉ một phân bố đầu vào cụ thể?

Ví dụ, một thuật toán có thể chạy trong O(n) thời gian nếu đầu vào đã được sắp xếp theo tiền điều kiện. Nếu đầu vào tùy ý, thuật toán có thể cần O(n log n). Cả hai kết luận đều có thể đúng, nhưng chúng áp dụng cho hai miền đầu vào khác nhau. Đặc tả cho biết chính xác miền nào đang được phân tích.

## 12. Bài tập tự kiểm tra

### Bài 1: Xác định tiền điều kiện

Một thao tác đọc A[i] từ mảng A có n phần tử, đánh chỉ số từ 0. Điều kiện tối thiểu về chỉ số là gì?

**Đáp án:**

\[
0 \le i < n
\]

Nếu n có thể bằng 0 thì không có chỉ số hợp lệ; tiền điều kiện trên tự động loại trường hợp đó khi thao tác đọc phần tử được gọi.

### Bài 2: Kiểm tra bộ ba Hoare

Xét:

    x = x * 2

Bộ ba sau có đúng không?

\[
\{x \ge 3\}\quad x := 2x \quad \{x \ge 6\}
\]

**Đáp án:** Có. Với x ban đầu ít nhất bằng 3, sau phép gán x mới bằng 2 lần giá trị cũ nên ít nhất bằng 6, giả sử phép nhân không tràn và số học có ý nghĩa như mô hình đã chọn.

### Bài 3: Tìm tiền điều kiện yếu nhất

Chương trình:

    y = x - 4

Hậu điều kiện yêu cầu y > 0. Hãy tìm tiền điều kiện yếu nhất trên số nguyên.

**Đáp án:**

\[
wp(y := x-4,\ y>0)
\equiv x-4>0
\]

Vì x là số nguyên, điều kiện tương đương:

\[
x \ge 5
\]

### Bài 4: Tìm lỗi trong đặc tả

Chương trình:

    if (x >= 0):
        y = x
    else:
        y = -x

Đặc tả có tiền điều kiện true và hậu điều kiện y >= 0. Đặc tả có đúng không?

**Đáp án:** Có, với giả định số học không tràn và phép lấy đối của x được xác định. Nếu x không âm thì y = x >= 0; nếu x âm thì y = -x > 0. Hậu điều kiện đúng cho cả hai nhánh. Nếu muốn đặc tả đầy đủ ý nghĩa giá trị tuyệt đối, hậu điều kiện nên viết y = |x|, hoặc mô tả theo hai trường hợp như trên.

### Bài 5: Phân biệt tính đúng từng phần và toàn phần

Xét vòng lặp:

    while (x > 0):
        x = x + 1

Với tiền điều kiện x > 0, vòng lặp có tính đúng toàn phần không?

**Đáp án:** Không. x tăng sau mỗi lượt nên điều kiện x > 0 luôn đúng và vòng lặp không kết thúc. Một lập luận chỉ xét hậu điều kiện sau khi kết thúc không chứng minh được tính đúng toàn phần.

## 13. Quy trình viết và kiểm chứng đặc tả

Khi thiết kế một hàm hoặc thuật toán, có thể thực hiện theo trình tự sau:

1. Mô tả bài toán bằng lời: đầu vào là gì, đầu ra phải có ý nghĩa gì?
2. Xác định miền đầu vào hợp lệ và viết tiền điều kiện P.
3. Viết hậu điều kiện Q bằng các quan hệ có thể kiểm tra giữa đầu vào và đầu ra.
4. Kiểm tra các trường hợp biên và tìm phản ví dụ có thể làm Q sai.
5. Chứng minh mỗi nhánh hoặc mỗi bước của chương trình duy trì quan hệ cần thiết để đạt Q.
6. Nếu thuật toán có vòng lặp, bổ sung bất biến vòng lặp để chứng minh trạng thái trung gian và hàm biến thể để chứng minh kết thúc.
7. Sau khi tính đúng đắn được xác định, phân tích thời gian và bộ nhớ theo kích thước đầu vào trong miền P.

Một đặc tả tốt là cầu nối giữa yêu cầu bài toán và mã nguồn. Tiền điều kiện nói rõ thuật toán được phép giả định điều gì; hậu điều kiện nói rõ kết quả phải bảo đảm điều gì; quan hệ giữa chúng cho phép chứng minh rằng chương trình thực hiện đúng cam kết. Khi đặc tả được viết chính xác, việc so sánh các thuật toán về tính đúng đắn và tài nguyên trở nên minh bạch hơn.

