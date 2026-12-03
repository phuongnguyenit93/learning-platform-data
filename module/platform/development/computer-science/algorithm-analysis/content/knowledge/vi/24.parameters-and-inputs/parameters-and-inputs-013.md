# Độ phức tạp nhạy theo chứng chỉ hoặc mức khó của từng trường hợp

Hai đầu vào có cùng độ dài có thể đòi hỏi lượng công việc rất khác nhau. Một mảng đã gần có thứ tự thường dễ sắp xếp hơn mảng đảo ngược; một đồ thị thưa có ít cạnh hơn nhiều so với đồ thị dày cùng số đỉnh; một truy vấn tìm kiếm có thể kết thúc ngay khi gặp chứng cứ phù hợp. Vì vậy, ngoài cận worst-case chỉ phụ thuộc kích thước `n`, ta còn có thể phân tích chi phí theo từng đầu vào hoặc theo một đại lượng mô tả cấu trúc của đầu vào.

Một cách đo mức khó của từng trường hợp là **độ phức tạp chứng chỉ** (certificate complexity). Trong mô hình truy vấn cho hàm Boolean, chứng chỉ là một tập vị trí đầu vào mà giá trị đã biết tại các vị trí đó đủ để xác định chắc chắn kết quả của hàm. Kích thước chứng chỉ nhỏ có thể cho thấy một đầu vào có thể được xác nhận bằng ít thông tin. Tuy nhiên, chứng chỉ nhỏ không tự động bảo đảm thuật toán tìm thấy chứng chỉ đó nhanh: vị trí chứng cứ có thể chưa biết và thuật toán phải truy vấn nhiều vị trí để tìm ra nó.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích thuật toán theo kích thước đầu vào, tham số cấu trúc và lượng thông tin cần thiết để xác định kết quả. Bài học này phân biệt độ phức tạp trên từng đầu vào với worst-case và average-case, định nghĩa `C(f,x)` trong mô hình truy vấn, giải thích quan hệ giữa chứng chỉ và cận dưới số truy vấn, rồi mở rộng sang thuật toán nhạy theo số nghịch thế, số cạnh và kích thước đầu ra.

## 1. Vì sao chỉ dùng kích thước n đôi khi chưa đủ?

Ký hiệu `T(n)` thường mô tả thời gian lớn nhất của thuật toán trên mọi đầu vào có kích thước `n`:

\[
T(n)=\max_{|x|=n}T_A(x)
\]

Trong đó `T_A(x)` là thời gian thuật toán `A` thực sự dùng trên đầu vào cụ thể `x`. Cận worst-case rất quan trọng vì nó đưa ra bảo đảm cho mọi đầu vào, nhưng có thể che khuất khác biệt lớn giữa các trường hợp.

Ví dụ, insertion sort chạy trong `Θ(n²)` ở trường hợp xấu nhất. Nhưng nếu mảng đã được sắp xếp, nó chỉ cần một lượt kiểm tra tuyến tính và chạy trong `Θ(n)`. Nếu biết thêm số nghịch thế `I(x)` của mảng, ta có thể mô tả chi phí sát hơn:

\[
T_A(x)=O(n+I(x))
\]

Khi `I(x)=0`, thời gian là tuyến tính; khi `I(x)=Θ(n²)`, cận trở thành bậc hai. Tham số `I(x)` phản ánh mức độ đầu vào lệch khỏi thứ tự tăng dần.

Một phân tích nhạy theo đầu vào không thay thế worst-case. Nó bổ sung thông tin bằng cách chỉ ra cấu trúc nào làm một trường hợp dễ hoặc khó hơn.

## 2. Độ phức tạp trên từng đầu vào

Với một thuật toán cố định `A` và đầu vào cụ thể `x`, ký hiệu:

\[
T_A(x)=\text{số thao tác hoặc thời gian A dùng trên x}
\]

Đại lượng này phụ thuộc vào mô hình tính toán và cách cài đặt. Từ đó có thể xây dựng các cách tổng hợp khác nhau:

- **Worst-case theo kích thước:** lấy giá trị lớn nhất trên mọi đầu vào độ dài `n`.
- **Best-case theo kích thước:** lấy giá trị nhỏ nhất trên các đầu vào độ dài `n`.
- **Average-case:** lấy kỳ vọng theo một phân phối đầu vào đã xác định.
- **Instance-specific:** giữ nguyên đầu vào `x` và phân tích chi phí của chính trường hợp đó.
- **Parameterized/input-sensitive:** biểu diễn chi phí theo `n` và thêm tham số cấu trúc `k(x)`, chẳng hạn số nghịch thế hoặc số cạnh.

Các khái niệm này trả lời những câu hỏi khác nhau. Worst-case cho bảo đảm mạnh nhất trên mọi đầu vào; average-case cần phân phối; instance-specific mô tả một trường hợp; còn phân tích nhạy theo tham số tìm ra đại lượng cấu trúc giải thích vì sao chi phí thay đổi.

## 3. Chứng chỉ trong mô hình truy vấn

Xét một hàm Boolean:

\[
f:\{0,1\}^n\rightarrow\{0,1\}
\]

Thuật toán truy vấn không nhất thiết đọc toàn bộ `n` bit. Nó có thể chọn một vị trí `i`, hỏi giá trị `x_i`, rồi quyết định truy vấn vị trí tiếp theo dựa trên các câu trả lời đã nhận.

Với một đầu vào cụ thể `x`, một **chứng chỉ** cho kết quả `f(x)` là một tập vị trí `S` sao cho mọi đầu vào `z` khớp với `x` tại các vị trí trong `S` đều có cùng kết quả:

\[
\forall z\in\{0,1\}^n:\quad
z_i=x_i\ (i\in S)\Longrightarrow f(z)=f(x)
\]

Nói cách khác, nếu đã biết các bit của `x` tại `S`, không thể thay đổi các bit còn lại để làm kết quả hàm Boolean đổi khác.

Độ phức tạp chứng chỉ trên đầu vào `x` là kích thước nhỏ nhất của một chứng chỉ:

\[
\boxed{C(f,x)=\min\{|S|:S\text{ là chứng chỉ cho }f(x)\}}
\]

Độ phức tạp chứng chỉ worst-case của hàm là:

\[
C(f)=\max_{x\in\{0,1\}^n}C(f,x)
\]

Có thể tách theo giá trị đầu ra:

\[
C_0(f)=\max_{x:f(x)=0}C(f,x),\qquad
C_1(f)=\max_{x:f(x)=1}C(f,x)
\]

và `C(f)=max(C₀(f),C₁(f))` khi cả hai lớp đầu vào đều không rỗng.

## 4. Ví dụ: hàm OR có chứng chỉ rất khác nhau giữa hai loại đầu vào

Xét hàm OR trên `n` bit:

\[
OR_n(x_1,\ldots,x_n)=x_1\lor x_2\lor\cdots\lor x_n
\]

Hàm trả về `1` nếu có ít nhất một bit bằng `1`; chỉ trả về `0` khi tất cả bit đều bằng `0`.

### Đầu vào có kết quả bằng 1

Giả sử `x_j=1` tại một vị trí nào đó. Chỉ cần biết bit `x_j=1` là đủ kết luận OR bằng `1`, bất kể các bit còn lại có giá trị gì. Vì thế:

\[
C(OR_n,x)=1\quad\text{khi }OR_n(x)=1
\]

### Đầu vào có kết quả bằng 0

Nếu mọi bit đều bằng `0`, biết một số bit bằng `0` vẫn chưa đủ. Một bit chưa biết có thể bằng `1` và làm kết quả OR đổi thành `1`. Do đó phải biết cả `n` bit:

\[
C(OR_n,0^n)=n
\]

Suy ra:

\[
C_1(OR_n)=1,\qquad C_0(OR_n)=n,\qquad C(OR_n)=n
\]

Ví dụ cho thấy chứng chỉ phụ thuộc mạnh vào từng đầu vào: mọi đầu vào dương đều có chứng chỉ kích thước `1`, trong khi đầu vào toàn số `0` cần chứng chỉ kích thước `n`.

## 5. Chứng chỉ tạo ra cận dưới số truy vấn

Một thuật toán truy vấn tất định chỉ được dừng khi các câu trả lời đã nhận đủ để xác định kết quả. Trên một đầu vào `x`, tập vị trí mà thuật toán đã truy vấn tại thời điểm dừng phải là một chứng chỉ cho `f(x)`. Nếu không, sẽ tồn tại một đầu vào khác khớp với mọi câu trả lời đã thấy nhưng có giá trị hàm khác; thuật toán không thể phân biệt hai đầu vào đó.

Vì chứng chỉ nhỏ nhất có kích thước `C(f,x)`, số truy vấn của mọi cây quyết định tất định đúng trên `x` phải thỏa:

\[
Q_A(x)\geq C(f,x)
\]

Lấy worst-case trên các đầu vào:

\[
\boxed{D(f)\geq C(f)}
\]

Trong đó `D(f)` là độ phức tạp truy vấn tất định worst-case của hàm. Đây là một cận dưới thông tin: thuật toán không thể dừng trước khi đã quan sát đủ dữ kiện để loại trừ mọi đầu vào cho kết quả khác.

Chứng chỉ không nhất thiết cho ta một thuật toán đạt đúng kích thước chứng chỉ. Nó chỉ cho biết số truy vấn không thể thấp hơn mức đó trên đầu vào tương ứng.

## 6. Chứng chỉ nhỏ không đồng nghĩa tìm được chứng chỉ nhanh

Với `OR_n`, mọi đầu vào có ít nhất một bit `1` đều có chứng chỉ kích thước `1`. Nhưng thuật toán tuần tự:

```python
def contains_one(bits):
    for i, bit in enumerate(bits):
        if bit == 1:
            return True
    return False
```

có thể phải đọc nhiều bit trước khi gặp bit `1`. Nếu bit `1` duy nhất nằm ở vị trí cuối, thuật toán truy vấn gần `n` vị trí dù chứng chỉ nhỏ nhất của đầu vào chỉ có một bit.

Lý do là thuật toán chưa biết vị trí chứng chỉ. Nó phải loại trừ khả năng các vị trí chưa đọc đều bằng `0` trước khi có thể dừng. Đối với đầu vào toàn `0`, nó thực sự phải đọc đủ `n` bit.

Điểm phân biệt:

- `C(f,x)` đo số bit tối thiểu cần biết nếu chọn đúng các vị trí chứng chỉ.
- `Q_A(x)` đo số truy vấn thuật toán `A` thực hiện để tìm ra đủ thông tin trên `x`.
- `C(f,x)≤Q_A(x)` với mọi thuật toán truy vấn tất định đúng, nhưng có thể có khoảng cách lớn.

Vì vậy, không nên diễn giải chứng chỉ kích thước `1` thành kết luận “mọi thuật toán đều giải đầu vào này trong một truy vấn”.

## 7. Chứng chỉ của các hàm Boolean khác

Với hàm AND:

\[
AND_n(x)=x_1\land x_2\land\cdots\land x_n
\]

- Nếu kết quả là `0`, chỉ cần một bit `0` làm chứng chỉ.
- Nếu kết quả là `1`, phải biết tất cả `n` bit đều bằng `1`.

Do đó `C₀(AND_n)=1`, `C₁(AND_n)=n`.

Với hàm PARITY (XOR tất cả bit), mọi bit đều ảnh hưởng đến kết quả. Nếu còn một bit chưa biết, ta có thể lật bit đó để đổi parity. Vì vậy, với mọi đầu vào:

\[
C(PARITY_n,x)=n
\]

Các ví dụ này cho thấy cấu trúc logic của hàm quyết định kích thước chứng chỉ. Với OR và AND, một đầu ra có thể được chứng minh bằng một bit; với PARITY, phải biết toàn bộ đầu vào.

## 8. Chứng chỉ Boolean khác witness trong NP

Trong lý thuyết độ phức tạp, từ “chứng chỉ” đôi khi được dùng theo một nghĩa khác: một witness ngắn chứng minh đầu vào là YES của bài toán thuộc NP. Ví dụ, với CLIQUE, một tập `k` đỉnh là witness; ta có thể kiểm tra mọi cặp đỉnh trong tập có cạnh hay không trong thời gian đa thức.

Hai khái niệm cần phân biệt:

| Khái niệm | Chứng chỉ Boolean `C(f,x)` | Witness của bài toán NP |
|---|---|---|
| Mục đích | Xác định giá trị hàm bằng cách cố định một số vị trí đầu vào | Chứng minh một đầu vào YES |
| Thành phần | Vị trí và giá trị bit đã biết | Một cấu trúc hoặc chuỗi chứng cứ |
| Điều kiện | Mọi đầu vào khớp các vị trí đó phải có cùng kết quả | Bộ kiểm tra xác nhận witness hợp lệ |
| Đầu vào NO | Vẫn có chứng chỉ cho giá trị `0` với hàm Boolean toàn phần | Không nhất thiết có witness ngắn tương tự |

Một witness NP thường được kiểm tra trong thời gian đa thức theo kích thước đầu vào. Nhưng kích thước witness không phải là `C(f,x)`: witness có thể không phải một tập vị trí của đầu vào gốc và không nhất thiết cố định giá trị hàm trên mọi cách hoàn thiện các bit chưa biết.

Khi đọc tài liệu, cần xác định “certificate” đang nói về query complexity của hàm Boolean hay witness kiểm chứng được của một bài toán NP.

## 9. Thuật toán nhạy theo số nghịch thế

Độ phức tạp nhạy theo đầu vào không chỉ dùng chứng chỉ Boolean. Ta có thể chọn một tham số mô tả mức độ khó của cấu trúc dữ liệu.

Với mảng `A`, một **nghịch thế** là cặp chỉ số `(i,j)` sao cho:

\[
i<j\quad\text{và}\quad A[i]>A[j]
\]

Gọi `I(A)` là tổng số nghịch thế. Mảng đã tăng dần có `I(A)=0`; mảng giảm dần gồm các phần tử phân biệt có `I(A)=n(n-1)/2`.

Insertion sort dịch các phần tử lớn hơn khóa đang chèn sang phải. Mỗi lần dịch tương ứng với việc xử lý một nghịch thế. Vì có `I(A)` nghịch thế và thêm `O(n)` chi phí vòng lặp/khởi tạo, thời gian có cận:

\[
T(A)=O(n+I(A))
\]

Trong mô hình so sánh và dịch chuyển chuẩn, số lần dịch chuyển tỷ lệ với `I(A)`, nên đây là mô tả nhạy theo mức độ có thứ tự của đầu vào.

| Đầu vào | Số nghịch thế `I(A)` | Thời gian insertion sort |
|---|---:|---:|
| Đã tăng dần | `0` | `Θ(n)` |
| Gần tăng dần, `I(A)=O(n)` | `O(n)` | `O(n)` |
| Đảo ngược, phần tử phân biệt | `n(n-1)/2` | `Θ(n²)` |

Phân tích này giải thích vì sao insertion sort thường hiệu quả trên đoạn dữ liệu nhỏ hoặc gần có thứ tự, dù worst-case của nó là bậc hai.

## 10. Tham số cấu trúc của đồ thị

Với đồ thị `G=(V,E)`, thời gian BFS/DFS dùng danh sách kề là:

\[
T(G)=O(V+E)
\]

Số đỉnh `V` và số cạnh `E` là hai tham số đầu vào có ý nghĩa riêng. Hai đồ thị cùng `V` nhưng có `E` rất khác nhau sẽ có lượng công việc duyệt cạnh khác nhau.

- Trên cây liên thông, `E=V-1`, nên BFS/DFS có thời gian `Θ(V)`.
- Trên đồ thị thưa với `E=O(V)`, thời gian là `O(V)`.
- Trên đồ thị dày với `E=Θ(V²)`, thời gian duyệt toàn bộ cạnh là `Θ(V²)`.

Đây là phân tích theo tham số cấu trúc `E`, không nhất thiết là certificate complexity theo nghĩa Boolean. Nó vẫn là một ví dụ quan trọng của việc mô tả chi phí theo từng loại đầu vào thay vì chỉ dùng một biến kích thước tổng quát.

## 11. Độ phức tạp nhạy theo kích thước đầu ra

Một số bài toán phải xuất ra một cấu trúc có kích thước thay đổi theo đầu vào. Nếu đầu ra có `k` phần tử, thuật toán cần ít nhất `Ω(k)` thời gian chỉ để ghi chúng trong mô hình mỗi phần tử đầu ra cần một thao tác.

Thuật toán **output-sensitive** biểu diễn thời gian theo cả kích thước đầu vào và đầu ra. Ví dụ, một số thuật toán tìm bao lồi có cận dạng:

\[
O(n\log h)
\]

trong đó `n` là số điểm đầu vào và `h` là số đỉnh của bao lồi. Khi bao lồi có ít đỉnh, thuật toán có thể làm ít công việc hơn so với một cận chỉ dùng `n` như `O(n log n)`, tùy thuật toán cụ thể và giả định đầu vào.

Không thể bỏ qua chi phí xuất kết quả. Nếu thuật toán báo cáo mọi phần tử của một tập có `k` phần tử, cận tổng phải có ít nhất thành phần `Ω(k)`.

## 12. Tham số nhạy theo đầu vào và tham số hóa độ phức tạp

Một biểu thức `T(n,k)` có thể cho thấy thuật toán phụ thuộc vào kích thước đầu vào `n` và một tham số cấu trúc `k`. Nhưng cần phân biệt **input-sensitive analysis** với **parameterized complexity**.

- Phân tích nhạy theo đầu vào mô tả thời gian thay đổi theo một đại lượng đo trên chính thể hiện `x`, chẳng hạn số nghịch thế, số cạnh hoặc kích thước lời giải.
- Phân tích tham số hóa thường hỏi liệu thời gian có dạng `f(k)·n^c` với số mũ `c` độc lập với `k` hay không. Đây là cơ sở của khái niệm fixed-parameter tractable (FPT).

Ví dụ, một thuật toán có thời gian `O(n+k²)` là nhạy theo `k`. Nó cũng có dạng FPT `f(k)·n^c` với `f(k)=k²+1` và `c=1` (sau khi chặn tổng bằng tích thích hợp). Tuy nhiên, không phải mọi biểu thức có tham số đều là FPT: `n^k` có số mũ phụ thuộc `k` và thường không được xem là FPT.

Việc gọi một thuật toán là input-sensitive hoặc FPT cần dựa trên biểu thức và vai trò chính xác của tham số, không chỉ vì công thức có nhiều biến.

## 13. Cận dưới theo chứng chỉ và mức khó của trường hợp

Chứng chỉ có thể tạo cận dưới cho số truy vấn trên một đầu vào. Nếu thuật toán cần xác định giá trị `f(x)`, mọi tập câu trả lời tại lá quyết định phải là chứng chỉ. Do đó:

\[
Q_A(x)\geq C(f,x)
\]

Đây là cận dưới theo trường hợp trong mô hình truy vấn. Nó có thể khác nhau giữa các đầu vào cùng độ dài.

Tuy nhiên, cần thận trọng khi chuyển kết luận này sang mô hình thời gian tổng quát:

- Một truy vấn có thể tốn nhiều hơn một đơn vị thời gian nếu truy cập dữ liệu phức tạp.
- Chứng chỉ có thể nhỏ nhưng vị trí của nó chưa biết.
- Thuật toán có thể cần chi phí tiền xử lý hoặc xây dựng cấu trúc dữ liệu.
- Với thuật toán ngẫu nhiên, cận dưới truy vấn cần mô hình và loại bảo đảm riêng; lập luận cho cây quyết định tất định không tự động chuyển nguyên vẹn sang mọi thuật toán ngẫu nhiên.

Vì vậy, chứng chỉ là công cụ chứng minh cận dưới rất hữu ích, nhưng không phải mô hình đầy đủ cho mọi chi phí của mọi chương trình.

## 14. Worst-case, average-case và độ khó của từng trường hợp

Gọi `X` là biến ngẫu nhiên mô tả đầu vào theo phân phối `D`. Ba đại lượng thường gặp là:

\[
T_{worst}(n)=\max_{|x|=n}T_A(x)
\]

\[
T_{best}(n)=\min_{|x|=n}T_A(x)
\]

\[
T_{avg}(n)=\mathbb{E}_{X\sim D}[T_A(X)]
\]

Instance-specific `T_A(x)` không phải trung bình và cũng không phải cực đại. Nó giữ lại chi phí trên một đầu vào cụ thể. Average-case chỉ có nghĩa khi phân phối `D` được nêu; nếu thay đổi phân phối, kết quả trung bình có thể thay đổi.

Ví dụ với OR:

- Đầu vào toàn `0` buộc thuật toán tuần tự đọc đủ `n` bit.
- Đầu vào có bit `1` đầu tiên ở vị trí `j` khiến thuật toán dừng sau khoảng `j` truy vấn.
- Nếu các bit độc lập và có xác suất `q` bằng `1`, kỳ vọng số truy vấn của thuật toán quét từ trái sang phải có thể được tính theo phân phối đó; kết quả phụ thuộc `q`.

Không có một con số “trung bình” duy nhất nếu không nói rõ phân phối đầu vào.

## 15. Quy trình phân tích độ phức tạp nhạy theo chứng chỉ hoặc từng trường hợp

Khi gặp một thuật toán có chi phí thay đổi theo đầu vào, hãy thực hiện:

1. **Cố định mô hình tính toán:** đơn vị chi phí là phép so sánh, truy vấn bit, phép toán RAM, thao tác I/O hay thời gian thực nghiệm?
2. **Định nghĩa chi phí trên từng đầu vào:** ký hiệu `T_A(x)` và xác định thao tác nào được đếm.
3. **Chọn đại lượng cấu trúc:** chứng chỉ `C(f,x)`, số nghịch thế, số cạnh, kích thước đầu ra hoặc tham số phù hợp khác.
4. **Chứng minh tham số phản ánh công việc:** chỉ ra vì sao mỗi phần của thuật toán phụ thuộc vào đại lượng đó.
5. **Tìm cận dưới nếu dùng chứng chỉ:** chứng minh mọi thuật toán trong mô hình truy vấn phải biết đủ thông tin để xác định kết quả.
6. **Không nhầm chứng chỉ với khả năng tìm chứng chỉ:** xác định thuật toán có biết vị trí chứng cứ hay phải tìm kiếm.
7. **Tách các cách tổng hợp:** worst-case, best-case, average-case và instance-specific phải được ghi riêng.
8. **Nếu có phân phối, nêu rõ phân phối:** không dùng kỳ vọng mà không xác định nguồn ngẫu nhiên.
9. **So sánh với cận theo n:** xác định phân tích nhạy theo đầu vào cải thiện hoặc bổ sung điều gì so với worst-case.
10. **Nêu giới hạn:** tham số có thể không dễ tính trước; việc tính nó cũng có chi phí và phải được đưa vào phân tích.

## 16. Những lỗi thường gặp

- **Đồng nhất chứng chỉ nhỏ với thời gian chạy nhỏ:** thuật toán có thể chưa biết vị trí chứng chỉ.
- **Nhầm `C(f,x)` với `C(f)`:** một là kích thước chứng chỉ của một đầu vào, một là giá trị lớn nhất trên mọi đầu vào.
- **Nhầm chứng chỉ Boolean với witness NP:** chúng có định nghĩa và mục đích khác nhau.
- **Coi cận worst-case là chi phí của mọi đầu vào:** worst-case chỉ lấy đầu vào đắt nhất trong lớp đang xét.
- **Nêu average-case mà không có phân phối:** kỳ vọng phụ thuộc cách chọn đầu vào.
- **Chọn tham số nhưng không liên hệ với công việc:** một đại lượng chỉ hữu ích khi có thể chứng minh nó chặn hoặc mô tả chi phí.
- **Quên chi phí tính tham số:** nếu phải tính `I(x)` hoặc xây dựng cấu trúc phụ, chi phí đó thuộc thuật toán.
- **Nhầm input-sensitive với FPT:** dạng phụ thuộc tham số chưa chắc có số mũ của `n` độc lập với tham số.
- **Dùng cận truy vấn như cận thời gian cho mọi mô hình:** cần tính chi phí thực hiện mỗi truy vấn.
- **Bỏ qua kích thước đầu ra:** thuật toán không thể ghi `k` phần tử trong ít hơn `Ω(k)` thao tác xuất.

Phân tích nhạy theo chứng chỉ hoặc mức khó của từng trường hợp giúp giải thích vì sao các đầu vào cùng kích thước có thể có chi phí khác nhau. Certificate complexity `C(f,x)` đo số vị trí tối thiểu đủ để xác định giá trị hàm trên đầu vào `x` và tạo cận dưới số truy vấn tất định. Những tham số như số nghịch thế, số cạnh hoặc kích thước đầu ra mô tả các dạng cấu trúc khác làm thay đổi lượng công việc. Khi báo cáo kết quả, cần giữ rõ mô hình, phân phối và vai trò của tham số, đồng thời không suy ra thời gian chạy nhỏ chỉ từ việc tồn tại một chứng chỉ ngắn.
