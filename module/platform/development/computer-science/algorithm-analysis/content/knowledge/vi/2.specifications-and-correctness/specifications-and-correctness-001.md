# Đặc tả đầu vào, đầu ra và điều kiện hợp lệ

Một thuật toán chỉ có thể được đánh giá là đúng khi ta biết chính xác nó phải nhận dữ liệu nào, phải tạo ra kết quả gì và những trường hợp nào được xem là hợp lệ. Nếu các điều kiện này còn mơ hồ, hai người có thể cài đặt hai thuật toán khác nhau, cho ra hai kết quả khác nhau nhưng đều nghĩ rằng mình đã làm đúng yêu cầu.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta học cách đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng các mô hình phân tích phù hợp. Đặc tả là điểm bắt đầu của quá trình đó: nó xác định miền đầu vào mà thuật toán cần xử lý, ý nghĩa của đầu ra và các giả định mà lập luận đúng đắn dựa vào. Khi miền đầu vào và yêu cầu đầu ra được xác định rõ, ta mới có thể chứng minh thuật toán đáp ứng yêu cầu và phân tích chi phí theo kích thước đầu vào một cách có ý nghĩa.

Sau bài học này, bạn có thể:

- Mô tả miền dữ liệu đầu vào bằng kiểu, cấu trúc, miền giá trị và các ràng buộc giữa các thành phần.
- Phân biệt dữ liệu đúng định dạng, dữ liệu đúng cấu trúc và dữ liệu hợp lệ về mặt ý nghĩa.
- Viết điều kiện trước, điều kiện sau và hợp đồng của một thuật toán.
- Xác định rõ đầu ra khi có nhiều đáp án, không có đáp án hoặc đầu vào không hợp lệ.
- Từ đặc tả, suy ra các trường hợp kiểm thử quan trọng, nhất là trường hợp biên.

## 1. Đặc tả là hợp đồng giữa yêu cầu và thuật toán

Đặc tả thuật toán là mô tả chính xác hành vi cần có của thuật toán. Nó trả lời ba câu hỏi:

1. **Đầu vào là gì?** Dữ liệu có kiểu và cấu trúc nào, được phép nhận những giá trị nào, có những quan hệ hoặc giới hạn nào?
2. **Đầu ra là gì?** Kết quả có kiểu và hình dạng nào, biểu diễn điều gì, phải thỏa mãn những tính chất nào?
3. **Điều kiện áp dụng là gì?** Thuật toán được phép giả định điều gì về đầu vào, và phải xử lý thế nào khi điều kiện đó không được đáp ứng?

Hợp đồng này tạo ra một ranh giới rõ ràng giữa bên gọi và bên thực hiện thuật toán. Bên gọi có trách nhiệm cung cấp đầu vào thỏa mãn các điều kiện đã công bố. Thuật toán có trách nhiệm tạo ra đầu ra đáp ứng yêu cầu tương ứng, đồng thời tuân thủ các quy định về lỗi và tác dụng phụ.

Không nên xem đặc tả là phần văn bản phụ được viết sau khi đã có mã nguồn. Đặc tả quyết định bài toán thực sự là gì. Nếu yêu cầu chỉ nói “tìm một phần tử trong mảng” thì vẫn còn nhiều câu hỏi chưa được trả lời: mảng có thể rỗng không, có được sắp xếp không, cần trả về giá trị hay chỉ số, nếu có nhiều phần tử bằng nhau thì chọn phần tử nào, nếu không tìm thấy thì trả về gì? Mỗi câu trả lời có thể dẫn đến thuật toán và độ phức tạp khác nhau.

## 2. Mô hình hóa điều kiện đầu vào và đầu ra

Ta có thể mô tả một bài toán bằng các thành phần sau:

- \(D\): tập hợp tất cả dữ liệu có thể được biểu diễn ở dạng đầu vào.
- \(P(x)\): vị từ xác định đầu vào \(x\) có hợp lệ hay không.
- \(D_P = \{x \in D \mid P(x)\}\): miền đầu vào hợp lệ.
- \(R\): tập hợp các kết quả có thể được biểu diễn.
- \(Q(x, y)\): vị từ cho biết kết quả \(y\) có đáp ứng yêu cầu đối với đầu vào \(x\) hay không.

Với mỗi đầu vào hợp lệ \(x\), thuật toán phải tạo ra một kết quả \(y\) sao cho \(Q(x,y)\) đúng. Trong bài toán có một kết quả duy nhất, yêu cầu có thể được mô hình hóa bằng hàm \(f: D_P \rightarrow R\), với \(y=f(x)\). Trong bài toán có nhiều kết quả chấp nhận được, ta thường mô tả bằng quan hệ \(Q\) thay vì ép đầu ra phải bằng một giá trị duy nhất.

Ví dụ, với bài toán tìm một đường đi từ đỉnh \(s\) đến đỉnh \(t\), có thể có nhiều đường đi hợp lệ. Đặc tả cần nói rõ chỉ cần trả về một đường đi bất kỳ, hay phải trả về đường đi ngắn nhất, hay phải chọn đường đi theo một quy tắc phá hòa cụ thể. Nếu chỉ cần một đường đi bất kỳ, nhiều kết quả khác nhau vẫn có thể cùng thỏa mãn đặc tả.

### 2.1. Điều kiện trước và điều kiện sau

**Điều kiện trước** (*precondition*) là mệnh đề phải đúng trước khi thuật toán bắt đầu. Nó thường mô tả miền đầu vào hợp lệ và các giả định mà thuật toán được phép sử dụng.

**Điều kiện sau** (*postcondition*) là mệnh đề phải đúng khi thuật toán kết thúc. Nó mô tả quan hệ giữa đầu vào ban đầu và kết quả được trả về.

Một hợp đồng thường được viết dưới dạng bộ ba Hoare:

\[
\{P\}\ A\ \{Q\}
\]

Trong đó \(P\) là điều kiện trước, \(A\) là thuật toán hoặc chương trình, còn \(Q\) là điều kiện sau. Cách viết này có nghĩa: nếu \(P\) đúng trước khi chạy \(A\), và \(A\) kết thúc, thì \(Q\) phải đúng sau khi chạy.

Ví dụ với phép tính tổng các số nguyên trong mảng:

- Điều kiện trước: \(A\) là một dãy hữu hạn gồm các số nguyên biểu diễn được trong kiểu dữ liệu đã chọn.
- Điều kiện sau: kết quả \(s\) bằng tổng toán học của mọi phần tử trong \(A\).

\[
\{A \text{ là dãy số nguyên hợp lệ}\}\ 
\operatorname{sum}(A)=s\ 
\{s=\sum_{i=0}^{n-1} A[i]\}
\]

Ký pháp trên giúp tách hai việc thường bị trộn lẫn: điều kiện nào được giả định khi gọi thuật toán, và tính chất nào thuật toán phải bảo đảm.

### 2.2. Đúng từng phần và đúng toàn phần

Một bộ ba Hoare cơ bản thường nói về tính đúng đắn từng phần: nếu thuật toán kết thúc thì kết quả thỏa mãn điều kiện sau. Để bảo đảm thuật toán thực sự giải quyết bài toán, ta còn cần chứng minh nó kết thúc với mọi đầu vào hợp lệ. Tính đúng đắn toàn phần kết hợp cả hai yêu cầu:

- **Tính đúng đắn:** khi kết thúc, kết quả thỏa mãn đặc tả.
- **Tính kết thúc:** thuật toán kết thúc sau hữu hạn bước với mọi đầu vào thuộc miền đã cam kết.

Đặc tả đầu vào và đầu ra không thay thế chứng minh tính kết thúc, nhưng nó xác định phạm vi mà chứng minh đó phải bao phủ. Nếu thuật toán chỉ được cam kết xử lý mảng không rỗng, ta không thể dùng trường hợp mảng rỗng để bác bỏ hợp đồng ấy. Ngược lại, nếu mảng rỗng thuộc miền hợp lệ thì thuật toán phải có hành vi được quy định cho trường hợp này.

## 3. Mô tả đầu vào đầy đủ

Một mô tả đầu vào tốt cần nhiều hơn tên biến và kiểu dữ liệu. Với mỗi thành phần, hãy xem xét các khía cạnh sau.

### 3.1. Kiểu và cấu trúc dữ liệu

Ghi rõ đầu vào là số đơn, chuỗi, mảng, ma trận, cây, đồ thị, bản ghi hay cấu trúc kết hợp. Nếu là cấu trúc lồng nhau, cần mô tả cả hình dạng và quan hệ giữa các phần.

Ví dụ “ma trận số nguyên” chưa đủ để mô tả một ma trận vuông. Nếu thuật toán cần ma trận vuông cấp \(n\), đặc tả phải yêu cầu có đúng \(n\) hàng và mỗi hàng có đúng \(n\) phần tử. Với đồ thị, cần xác định cách biểu diễn đỉnh và cạnh, đồ thị có hướng hay vô hướng, có cho phép cạnh song song hoặc khuyên hay không.

### 3.2. Miền giá trị và giới hạn

Nêu rõ giá trị tối thiểu, tối đa, dấu, độ chính xác và các giới hạn về kích thước. Chẳng hạn:

- \(n\) là số nguyên và \(1 \le n \le 10^6\).
- Mỗi phần tử \(a_i\) thuộc đoạn \([-10^9, 10^9]\).
- Chuỗi đầu vào có tối đa 4.096 ký tự Unicode.
- Trọng số cạnh là số không âm.

Giới hạn giá trị có thể ảnh hưởng trực tiếp đến lựa chọn kiểu số và độ phức tạp. Nếu tổng của \(n\) số có thể vượt phạm vi của kiểu số nguyên 32 bit, dùng kiểu 32 bit có thể gây tràn số dù công thức toán học đúng. Nếu \(n\) có thể rất lớn, một thuật toán \(O(n^2)\) có thể không đáp ứng giới hạn thời gian.

### 3.3. Ràng buộc giữa các thành phần

Một số điều kiện không thể diễn đạt bằng cách kiểm tra từng giá trị riêng lẻ. Chúng mô tả quan hệ giữa nhiều phần của đầu vào, ví dụ:

- Hai mảng \(A\) và \(B\) có cùng độ dài.
- Mảng \(A\) đã được sắp xếp không giảm.
- Trong một cây có \(n\) đỉnh, số cạnh bằng \(n-1\) và đồ thị liên thông.
- Mỗi mã định danh trong danh sách là duy nhất.
- Tổng số lượng của các nhóm không vượt quá giới hạn tài nguyên.

Những ràng buộc này thường là tiền đề của thuật toán. Tìm kiếm nhị phân dựa vào thứ tự của mảng; thuật toán duyệt cây dựa vào cấu trúc cây; thuật toán dùng bảng băm để ánh xạ duy nhất cần biết khóa có thể phân biệt các phần tử theo quy tắc nào.

### 3.4. Ý nghĩa, đơn vị và quy ước

Kiểu dữ liệu có thể đúng nhưng ý nghĩa vẫn sai. Một số `30` có thể là 30 giây, 30 phút hoặc 30 độ. Một chỉ số có thể bắt đầu từ 0 hoặc 1. Một ngày giờ có thể được hiểu theo UTC hoặc múi giờ địa phương.

Đặc tả nên nêu rõ:

- Đơn vị đo và quy tắc chuyển đổi đơn vị.
- Quy ước đánh chỉ số, thứ tự hàng/cột và thứ tự các trường.
- Quy tắc mã hóa văn bản, phân biệt chữ hoa/chữ thường và chuẩn hóa Unicode khi có liên quan.
- Ý nghĩa của giá trị đặc biệt như `null`, chuỗi rỗng, số 0 hoặc giá trị thiếu.
- Mốc thời gian, múi giờ và cách xử lý thời điểm không tồn tại hoặc bị lặp khi đổi giờ mùa hè, nếu bài toán có thời gian.

Không nên mặc định rằng `0`, `null`, trường bị bỏ qua và trường rỗng có cùng ý nghĩa. Trong nhiều hệ thống, chúng biểu diễn các trạng thái khác nhau.

### 3.5. Kích thước và mô hình tài nguyên

Đối với phân tích thuật toán, cần xác định kích thước đầu vào được đo bằng gì. Với mảng, kích thước thường là số phần tử \(n\). Với đồ thị, cần ít nhất số đỉnh \(V\) và số cạnh \(E\). Với chuỗi, có thể cần phân biệt số byte, số điểm mã Unicode hoặc số ký tự theo quy ước của bài toán.

Nếu dữ liệu có nhiều chiều, không nên gộp tất cả thành một biến kích thước khi điều đó che mất cấu trúc chi phí. Ví dụ, một thuật toán trên đồ thị có thể có thời gian phụ thuộc vào cả \(V\) và \(E\). Một thuật toán xử lý ma trận có thể phụ thuộc vào số hàng \(r\), số cột \(c\), hoặc tích \(rc\).

Giới hạn tài nguyên cũng có thể là một phần của hợp đồng: kích thước tối đa, dung lượng bộ nhớ cho phép, giới hạn số bản ghi hoặc giới hạn kích thước mỗi bản ghi. Những giới hạn này cần được thống nhất với môi trường thực thi và mục tiêu phân tích.

## 4. Phân biệt các lớp hợp lệ của dữ liệu

Trong thực tế, “đầu vào hợp lệ” thường gồm nhiều lớp điều kiện. Phân biệt chúng giúp xác định nên kiểm tra ở đâu và thông báo lỗi nào là phù hợp.

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Đúng định dạng | Dữ liệu có thể được phân tích theo cú pháp đã công bố không? | Chuỗi JSON có dấu ngoặc và dấu phẩy đúng vị trí |
| Đúng cấu trúc | Các trường và thành phần có đủ, đúng kiểu, đúng hình dạng không? | Trường `items` là mảng; mỗi phần tử có trường `id` |
| Hợp lệ về ngữ nghĩa | Các giá trị có thỏa mãn quy tắc của bài toán không? | Ngày bắt đầu không sau ngày kết thúc |
| Thỏa tiền điều kiện thuật toán | Đầu vào có đáp ứng giả định mà thuật toán sử dụng không? | Mảng được sắp xếp trước khi tìm kiếm nhị phân |

Ví dụ, chuỗi `"abc"` có thể đúng định dạng JSON và đúng kiểu chuỗi, nhưng không hợp lệ nếu trường đó phải chứa một số nguyên dương. Một mảng số nguyên có thể đúng kiểu và đúng miền giá trị, nhưng vẫn không thỏa tiền điều kiện nếu thuật toán yêu cầu mảng đã sắp xếp.

Đừng gộp mọi trường hợp vào một khái niệm “lỗi dữ liệu”. Việc phân loại giúp hệ thống trả về thông báo cụ thể, giúp người gọi sửa đúng vấn đề và giúp người phân tích xác định thuật toán được phép dựa vào giả định nào.

## 5. Mô tả đầu ra không mơ hồ

Đặc tả đầu ra cần xác định cả hình thức biểu diễn lẫn ý nghĩa của kết quả.

### 5.1. Kiểu, hình dạng và ý nghĩa

Nêu rõ thuật toán trả về một giá trị, một chỉ số, một danh sách, một cấu trúc hay một trạng thái. Nếu kết quả là danh sách, hãy xác định danh sách có thể rỗng không, thứ tự có ý nghĩa không và các phần tử có được phép lặp không.

Ví dụ, “trả về các phần tử thỏa điều kiện” chưa đủ rõ. Kết quả có cần giữ thứ tự xuất hiện trong đầu vào không? Có cần loại bỏ phần tử trùng lặp không? Nếu không có phần tử nào thỏa điều kiện, trả về danh sách rỗng hay một trạng thái riêng?

### 5.2. Tính đầy đủ và tính duy nhất

Đặc tả phải nói rõ thuật toán cần trả về:

- Một đáp án bất kỳ thỏa điều kiện.
- Đáp án đầu tiên hoặc cuối cùng theo thứ tự đã định.
- Tất cả đáp án thỏa điều kiện.
- Đáp án tối ưu theo một tiêu chí, chẳng hạn nhỏ nhất, lớn nhất hoặc ngắn nhất.

Nếu có nhiều đáp án tối ưu, cần quyết định có chấp nhận bất kỳ đáp án tối ưu nào hay phải áp dụng quy tắc phá hòa. Ví dụ, khi có nhiều đường đi cùng độ dài ngắn nhất, có thể chấp nhận bất kỳ đường đi nào; cũng có thể yêu cầu chọn đường đi có dãy mã đỉnh nhỏ nhất theo thứ tự từ điển. Yêu cầu thứ hai chặt chẽ hơn và có thể làm thay đổi thuật toán.

### 5.3. Không có đáp án và đầu vào không hợp lệ

Hai tình huống này cần được phân biệt:

- **Đầu vào không hợp lệ:** dữ liệu không thỏa điều kiện trước hoặc không thể được diễn giải theo hợp đồng.
- **Không có đáp án:** đầu vào hợp lệ, nhưng không tồn tại kết quả thỏa yêu cầu bài toán.

Ví dụ, một mảng chưa được sắp xếp là đầu vào không hợp lệ đối với hợp đồng tìm kiếm nhị phân yêu cầu mảng tăng dần. Một mảng đã sắp xếp nhưng không chứa giá trị cần tìm là đầu vào hợp lệ và kết quả là “không tìm thấy”.

Đặc tả nên chỉ rõ cách biểu diễn mỗi trường hợp: mã lỗi, ngoại lệ, kiểu kết quả tùy chọn, giá trị sentinel hoặc trạng thái riêng. Nếu dùng một giá trị đặc biệt như `-1`, phải bảo đảm giá trị đó không thể bị nhầm với một kết quả hợp lệ.

### 5.4. Độ chính xác số và tác dụng phụ

Với kết quả số thực, cần xác định cách hiểu độ chính xác. Có thể yêu cầu kết quả chính xác tuyệt đối trong miền số nguyên, hoặc cho phép sai số tuyệt đối/tương đối trong một ngưỡng. Không nên dùng phép so sánh số thực bằng nhau tuyệt đối khi đặc tả thực sự cho phép sai số.

Nếu thuật toán sửa đổi đầu vào, ghi dữ liệu ra ngoài, cập nhật trạng thái hoặc tiêu thụ tài nguyên có thể quan sát được, các tác dụng phụ đó cũng thuộc đặc tả. Chẳng hạn, một hàm sắp xếp có thể sắp xếp trực tiếp mảng ban đầu hoặc trả về mảng mới. Hai cách có thể cho cùng dãy kết quả nhưng khác hành vi đối với bên gọi.

## 6. Ví dụ xây dựng đặc tả

### 6.1. Tìm giá trị lớn nhất trong mảng

Yêu cầu ban đầu: “Tìm số lớn nhất trong mảng.” Câu này còn thiếu quy định về mảng rỗng, kiểu phần tử và kết quả.

Một đặc tả rõ ràng có thể là:

**Đầu vào**

- Mảng \(A\) gồm \(n\) số nguyên.
- \(1 \le n \le 10^6\).
- Mỗi phần tử thuộc miền số nguyên được biểu diễn an toàn bởi kiểu số mà cài đặt sử dụng.

**Điều kiện trước**

\[
n \ge 1 \quad \land \quad \forall i,\ A[i] \in \mathbb{Z}
\]

**Đầu ra**

- Trả về một số nguyên \(m\).
- \(m\) bằng giá trị lớn nhất xuất hiện trong \(A\).

**Điều kiện sau**

\[
m \in A \quad \land \quad \forall i \in [0,n-1],\ A[i] \le m
\]

Đặc tả này không yêu cầu trả về vị trí xuất hiện của giá trị lớn nhất. Nếu bài toán cần vị trí, phải bổ sung quy tắc: trả về vị trí đầu tiên, vị trí cuối cùng hay bất kỳ vị trí nào chứa giá trị lớn nhất.

Mảng rỗng bị loại khỏi miền hợp lệ. Một hợp đồng khác có thể cho phép mảng rỗng và trả về một kết quả kiểu tùy chọn, chẳng hạn `None` khi không có phần tử. Cả hai lựa chọn đều có thể hợp lý; điều quan trọng là phải chọn và công bố một lựa chọn duy nhất.

### 6.2. Tìm kiếm nhị phân và quy tắc chọn chỉ số

Yêu cầu ban đầu: “Tìm \(x\) trong mảng đã sắp xếp.” Ta cần làm rõ chiều sắp xếp, quy ước chỉ số, trường hợp không tìm thấy và cách xử lý phần tử trùng lặp.

Một đặc tả cụ thể:

**Đầu vào**

- Mảng \(A\) gồm \(n \ge 0\) số nguyên, đánh chỉ số từ 0.
- \(A\) được sắp xếp không giảm: \(A[i] \le A[i+1]\) với mọi \(0 \le i < n-1\).
- Giá trị cần tìm là số nguyên \(x\).

**Điều kiện trước**

\[
\forall i \in [0,n-2],\ A[i] \le A[i+1]
\]

**Đầu ra**

- Trả về chỉ số nhỏ nhất \(k\) sao cho \(A[k]=x\), nếu có.
- Trả về `-1` nếu không có phần tử nào bằng \(x\).

**Điều kiện sau**

Nếu \(k=-1\), thì:

\[
\forall i \in [0,n-1],\ A[i] \ne x
\]

Nếu \(k \ne -1\), thì:

\[
0 \le k < n \quad \land \quad A[k]=x
\]

Và vì cần chỉ số nhỏ nhất:

\[
k=0 \quad \lor \quad A[k-1] < x
\]

Điều kiện cuối cùng làm rõ hành vi khi có nhiều phần tử bằng \(x\). Một thuật toán chỉ trả về một vị trí bất kỳ có thể đúng với yêu cầu yếu hơn, nhưng chưa đủ để đáp ứng đặc tả này.

Điểm cần chú ý về chi phí: kiểm tra toàn bộ mảng đã sắp xếp cần \(O(n)\) thời gian. Nếu thuật toán tìm kiếm nhị phân được cam kết chạy \(O(\log n)\), hợp đồng thường đặt việc bảo đảm thứ tự mảng lên bên gọi hoặc thực hiện kiểm tra ở một ranh giới khác. Không thể vừa yêu cầu thuật toán tự kiểm tra mọi phần tử ở mỗi lần gọi, vừa tuyên bố tổng thời gian của toàn bộ thao tác là \(O(\log n)\).

### 6.3. Kiểm tra một khoảng thời gian

Giả sử đầu vào gồm thời điểm bắt đầu \(s\) và kết thúc \(e\). Yêu cầu “kiểm tra khoảng thời gian hợp lệ” vẫn mơ hồ nếu chưa biết quy ước biên.

Ta có thể chọn đặc tả:

- \(s\) và \(e\) là hai thời điểm hợp lệ, cùng được biểu diễn theo UTC.
- Khoảng thời gian được hiểu là nửa kín \([s,e)\): bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc.
- Điều kiện hợp lệ là \(s < e\).
- Đầu ra là `true` khi \(s < e\), ngược lại là `false`.

Quy ước nửa kín giúp hai khoảng liên tiếp \([a,b)\) và \([b,c)\) không bị xem là chồng lấn tại thời điểm \(b\). Nếu bài toán dùng khoảng đóng \([s,e]\), kết quả ở ranh giới sẽ khác. Vì vậy, quy ước biên là một phần của đặc tả chứ không phải chi tiết tùy ý trong cài đặt.

## 7. Từ đặc tả đến kiểm tra dữ liệu

Kiểm tra dữ liệu (*validation*) là quá trình xác minh đầu vào thực tế có thỏa hợp đồng hay không. Có thể chia việc kiểm tra theo nơi chịu trách nhiệm:

- **Tại ranh giới nhận dữ liệu:** phân tích cú pháp, kiểm tra trường bắt buộc, kiểu, kích thước và quy tắc ngữ nghĩa. Đây thường là nơi phù hợp để tạo thông báo lỗi cho người dùng hoặc hệ thống gọi.
- **Tại giao diện giữa các thành phần:** xác nhận các tiền điều kiện quan trọng khi dữ liệu đến từ một thành phần khác có mức tin cậy hoặc hợp đồng khác.
- **Bên trong thuật toán:** duy trì các bất biến và có thể kiểm tra những giả định cục bộ khi điều đó hữu ích cho độ tin cậy hoặc gỡ lỗi.

Không phải mọi tiền điều kiện đều cần được quét lại ở mọi lần gọi. Nếu một hàm nhận mảng đã sắp xếp và được dùng trong một chương trình có ranh giới kiểm tra rõ ràng, việc quét toàn bộ mảng trước mỗi lần tìm kiếm nhị phân sẽ làm thay đổi chi phí từ \(O(\log n)\) thành \(O(n)\). Hợp đồng có thể quy định bên gọi phải cung cấp mảng đã sắp xếp; một thành phần tạo mảng sẽ chịu trách nhiệm bảo đảm thuộc tính đó.

Tuy nhiên, không nên dùng “bên gọi phải bảo đảm” để bỏ qua việc xác định trách nhiệm. Đặc tả cần chỉ ra bên nào bảo đảm điều kiện và điều gì xảy ra nếu điều kiện bị vi phạm. Với dữ liệu đến từ người dùng hoặc mạng, không thể mặc định dữ liệu đã đáng tin cậy chỉ vì một thuật toán phía sau cần dữ liệu hợp lệ.

### 7.1. Chọn hành vi khi dữ liệu không hợp lệ

Một hệ thống có thể chọn một trong các chính sách sau, tùy bài toán:

1. **Từ chối:** trả lỗi hoặc ném ngoại lệ khi đầu vào vi phạm hợp đồng.
2. **Chuẩn hóa:** chuyển dữ liệu về dạng chuẩn nếu phép chuyển đổi có ý nghĩa rõ ràng, chẳng hạn loại bỏ khoảng trắng ở hai đầu chuỗi tên.
3. **Bỏ qua phần tử:** chỉ phù hợp khi đặc tả cho phép bỏ qua phần tử lỗi và quy định cách báo cáo.
4. **Dùng giá trị mặc định:** chỉ phù hợp khi giá trị mặc định có ý nghĩa nghiệp vụ rõ ràng.

Không nên âm thầm sửa dữ liệu theo một quy tắc mà người gọi không biết. Ví dụ, tự đổi một số âm thành 0 có thể che giấu lỗi đầu vào và làm kết quả có vẻ hợp lệ nhưng sai ý nghĩa. Nếu chuẩn hóa làm thay đổi dữ liệu, hãy ghi rõ phép biến đổi và liệu đầu ra có được tính từ dữ liệu gốc hay dữ liệu đã chuẩn hóa.

### 7.2. Các trường hợp số cần quy định riêng

Đặc tả có dùng số nên xem xét các trường hợp sau:

- **Tràn số nguyên:** kết quả trung gian hoặc kết quả cuối có thể vượt miền biểu diễn của kiểu dữ liệu hay không?
- **Số thực không hữu hạn:** `NaN`, `+Infinity` và `-Infinity` có được chấp nhận không?
- **Sai số làm tròn:** so sánh chính xác hay so sánh với dung sai?
- **Chia cho 0:** đây là đầu vào không hợp lệ, một trường hợp cần trả trạng thái riêng hay một phép toán có quy ước đặc biệt?
- **Giá trị cực biên:** phép cộng, nhân, lấy trị tuyệt đối hoặc đổi dấu có an toàn ở giá trị nhỏ nhất/lớn nhất của kiểu hay không?

Ví dụ, nếu đầu vào là hai số nguyên 64 bit và yêu cầu tính tích, chỉ nói “trả về tích \(a \times b\)” chưa đủ khi tích có thể vượt miền 64 bit. Đặc tả cần chọn cách xử lý: giới hạn miền đầu vào để tích luôn biểu diễn được, dùng số nguyên độ chính xác tùy ý, trả lỗi tràn số hoặc định nghĩa rõ phép tính theo modulo.

## 8. Dùng đặc tả để thiết kế trường hợp kiểm thử

Kiểm thử không thay thế đặc tả. Đặc tả là căn cứ để quyết định kết quả nào đúng; kiểm thử chọn một số đầu vào cụ thể để kiểm tra cài đặt có tuân thủ căn cứ đó không.

Một cách hiệu quả là chia đầu vào thành các lớp tương đương: những giá trị được xử lý theo cùng một quy tắc. Sau đó chọn đại diện từ mỗi lớp và chú ý các ranh giới giữa chúng.

Với bài toán tìm giá trị lớn nhất trong mảng không rỗng, các trường hợp nên có gồm:

| Nhóm trường hợp | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Một phần tử | `[7]` | Kết quả chính là phần tử duy nhất |
| Tăng dần | `[-3, 0, 8, 12]` | Phần tử cuối là lớn nhất |
| Giảm dần | `[12, 8, 0, -3]` | Phần tử đầu là lớn nhất |
| Có số âm | `[-9, -4, -11]` | Không mặc định giá trị lớn nhất là 0 |
| Trùng giá trị lớn nhất | `[2, 9, 9, 1]` | Giá trị trả về đúng; nếu có yêu cầu vị trí thì phải đúng quy tắc chọn vị trí |
| Giá trị ở biên kiểu | Giá trị nhỏ nhất/lớn nhất được phép | Không tràn hoặc xử lý sai kiểu |

Với đầu vào không hợp lệ, cần kiểm tra riêng hành vi đã cam kết. Nếu mảng rỗng bị cấm, hãy xác minh hệ thống từ chối nó theo đúng cách được mô tả. Nếu mảng rỗng được phép và kết quả là tùy chọn, hãy xác minh trạng thái “không có giá trị” được trả về chính xác.

Các kỹ thuật hữu ích gồm:

- **Kiểm thử giá trị biên:** thử tại giới hạn, ngay dưới giới hạn và ngay trên giới hạn.
- **Kiểm thử lớp tương đương:** chọn đại diện cho từng nhóm đầu vào có cùng hành vi.
- **Kiểm thử thuộc tính:** kiểm tra một tính chất phải đúng với nhiều đầu vào được sinh tự động. Ví dụ, kết quả của hàm tìm giá trị lớn nhất phải là phần tử thuộc mảng và không nhỏ hơn bất kỳ phần tử nào.
- **Kiểm thử đối chiếu:** so sánh với một lời giải đơn giản, dễ tin cậy trên các đầu vào nhỏ.

Khi viết kiểm thử, nên diễn đạt kỳ vọng theo điều kiện sau thay vì chỉ sao chép cách cài đặt. Với bài toán có nhiều đáp án hợp lệ, kiểm thử nên xác minh tính chất của đáp án thay vì buộc kết quả bằng một đáp án duy nhất không được đặc tả yêu cầu.

## 9. Các lỗi đặc tả thường gặp

**Bỏ sót trường hợp biên.** Không nói rõ mảng rỗng, danh sách một phần tử, giá trị âm, dữ liệu cực lớn hoặc phần tử trùng lặp có được phép hay không. Hậu quả là các cài đặt có hành vi không thống nhất.

**Nhầm dữ liệu không hợp lệ với bài toán không có lời giải.** Một đồ thị hợp lệ nhưng không có đường đi từ \(s\) đến \(t\) khác với một cấu trúc đồ thị sai định dạng hoặc vi phạm điều kiện đầu vào.

**Dùng từ ngữ định tính mà không định nghĩa.** Những từ như “nhanh”, “gần nhất”, “đầu tiên”, “duy nhất”, “hợp lệ” cần có tiêu chí đo hoặc quy tắc cụ thể.

**Không quy định thứ tự và phần tử trùng.** Nếu đầu ra là danh sách, cần nói rõ thứ tự có được bảo toàn không và có loại bỏ trùng lặp không.

**Không nói rõ tác dụng phụ.** Một hàm có thể sửa trực tiếp đầu vào dù người gọi mong đợi dữ liệu gốc được giữ nguyên.

**Đặc tả mâu thuẫn với mục tiêu hiệu năng.** Yêu cầu quét toàn bộ đầu vào để xác thực ở mỗi lần gọi nhưng đồng thời tuyên bố tổng chi phí chỉ phụ thuộc logarit vào kích thước đầu vào là một ví dụ. Cần xác định rõ chi phí kiểm tra thuộc giai đoạn nào và ai chịu trách nhiệm.

**Đặt tiền điều kiện quá chặt.** Nếu thuật toán có thể xử lý mảng rỗng một cách tự nhiên, cấm mảng rỗng mà không có lý do sẽ làm giảm miền sử dụng. Điều kiện trước nên phản ánh yêu cầu thực sự của bài toán hoặc giới hạn cần thiết của thuật toán.

**Không xác định kiểu và miền biểu diễn.** Công thức toán học có thể đúng nhưng cài đặt vẫn sai do tràn số, mất độ chính xác hoặc chuyển kiểu không an toàn.

## 10. Quy trình viết một đặc tả có thể kiểm chứng

Khi nhận một yêu cầu bằng ngôn ngữ tự nhiên, hãy lần lượt thực hiện các bước sau:

1. **Xác định đối tượng và mục tiêu.** Thuật toán xử lý loại dữ liệu nào và cần trả lời câu hỏi gì?
2. **Liệt kê mọi thành phần đầu vào.** Ghi kiểu, cấu trúc, miền giá trị, kích thước, đơn vị và quy ước biểu diễn.
3. **Viết các ràng buộc.** Bao gồm ràng buộc riêng lẻ, ràng buộc giữa các thành phần và các giả định mà thuật toán cần.
4. **Xác định miền hợp lệ.** Phân biệt lỗi định dạng, lỗi cấu trúc, lỗi ngữ nghĩa và vi phạm tiền điều kiện.
5. **Mô tả đầu ra.** Nêu kiểu, hình dạng, ý nghĩa, tính đầy đủ, thứ tự, quy tắc phá hòa và độ chính xác.
6. **Quy định các trường hợp đặc biệt.** Xác định hành vi khi đầu vào rỗng, không có lời giải, có nhiều lời giải hoặc vi phạm hợp đồng.
7. **Nêu tác dụng phụ và trách nhiệm kiểm tra.** Chỉ rõ dữ liệu có bị sửa đổi không, thành phần nào xác minh từng điều kiện và cách báo lỗi.
8. **Suy ra trường hợp kiểm thử.** Chọn ví dụ bình thường, giá trị biên, lớp tương đương và đầu vào không hợp lệ.
9. **Đối chiếu với mục tiêu phân tích.** Xác định biến kích thước đầu vào và tính cả chi phí kiểm tra vào giai đoạn thực thi mà nó thực sự thuộc về.

Có thể dùng mẫu ngắn sau để ghi lại hợp đồng cho một thuật toán:

```text
Tên bài toán:

Đầu vào:
- Thành phần và kiểu dữ liệu:
- Miền giá trị và kích thước:
- Ràng buộc giữa các thành phần:
- Quy ước và đơn vị:

Điều kiện trước:
- ...

Đầu ra:
- Kiểu và hình dạng:
- Ý nghĩa:
- Quy tắc thứ tự, trùng lặp hoặc phá hòa:
- Độ chính xác và tác dụng phụ:

Điều kiện sau:
- ...

Trường hợp đặc biệt và lỗi:
- Đầu vào rỗng:
- Không có lời giải:
- Đầu vào không hợp lệ:

Kích thước dùng trong phân tích:
- ...
```

Mẫu này không phải biểu mẫu bắt buộc cho mọi bài toán. Với một hàm đơn giản, vài dòng điều kiện trước và sau có thể là đủ. Với một API hoặc thuật toán xử lý dữ liệu phức tạp, cần ghi chi tiết hơn để các bên có thể triển khai và kiểm tra độc lập.

## 11. Bài tập tự kiểm tra

### Bài 1: Làm rõ yêu cầu

Một hàm nhận danh sách số và trả về “số đứng thứ hai”. Hãy liệt kê ít nhất bốn điểm cần làm rõ trước khi cài đặt.

**Gợi ý:** Cần xác định “thứ hai” là phần tử ở vị trí thứ hai sau khi sắp xếp hay giá trị phân biệt lớn thứ hai; danh sách có thể rỗng hoặc chỉ có một phần tử không; phần tử trùng có được tính nhiều lần không; và kết quả khi không tồn tại giá trị phù hợp.

### Bài 2: Viết điều kiện sau

Một thuật toán nhận mảng số nguyên và trả về số lượng phần tử dương. Hãy viết điều kiện sau bằng lời và bằng ký hiệu toán học.

**Đáp án tham khảo:** Nếu kết quả là \(c\), thì \(c\) bằng số chỉ số \(i\) trong miền \(0 \le i < n\) thỏa mãn \(A[i] > 0\):

\[
c = \left|\{i \mid 0 \le i < n \land A[i] > 0\}\right|
\]

Điều kiện trước cần nêu \(A\) là một dãy hữu hạn các số nguyên và xác định rõ miền giá trị nếu kiểu biểu diễn có giới hạn.

### Bài 3: Phân biệt hai trường hợp

Một hàm tìm đường đi nhận đồ thị và hai đỉnh \(s,t\). Hãy nêu một ví dụ đầu vào không hợp lệ và một ví dụ đầu vào hợp lệ nhưng không có lời giải.

**Đáp án tham khảo:** Đầu vào không hợp lệ có thể là đồ thị tham chiếu đến một đỉnh không tồn tại, trong khi đặc tả yêu cầu mọi đầu mút cạnh phải thuộc tập đỉnh. Đầu vào hợp lệ nhưng không có lời giải có thể là đồ thị gồm hai thành phần liên thông tách biệt, trong đó \(s\) thuộc thành phần thứ nhất và \(t\) thuộc thành phần thứ hai.

## 12. Kết nối với phân tích thuật toán

Đặc tả quyết định tập đầu vào mà ta cần phân tích. Khi nói một thuật toán có thời gian \(O(n \log n)\), ta phải biết \(n\) đo đại lượng nào và đầu vào nào thuộc miền hợp lệ. Với đồ thị, \(V\) và \(E\) thường là hai biến độc lập cần giữ lại. Với ma trận, số hàng và số cột có thể ảnh hưởng khác nhau đến chi phí.

Đặc tả đầu ra cũng ảnh hưởng đến độ phức tạp. Trả về một phần tử thỏa điều kiện có thể rẻ hơn trả về tất cả phần tử; tìm một đường đi có thể khác chi phí so với tìm đường đi ngắn nhất; trả về một đáp án tối ưu bất kỳ có thể khác với việc áp dụng thêm quy tắc phá hòa. Vì vậy, không thể phân tích độ phức tạp một cách đáng tin cậy nếu chưa biết chính xác kết quả nào được chấp nhận.

Cuối cùng, chi phí xác thực đầu vào cần được đặt đúng chỗ trong mô hình. Nếu mỗi lần gọi phải kiểm tra \(n\) phần tử, chi phí đó là \(O(n)\). Nếu dữ liệu đã được xác thực một lần và nhiều thao tác sau dùng chung bảo đảm ấy, chi phí kiểm tra có thể được phân bổ cho giai đoạn chuẩn bị. Cách tính nào phù hợp phụ thuộc vào hợp đồng và kịch bản sử dụng thực tế.

Một đặc tả tốt giúp ba hoạt động khớp với nhau: người gọi biết phải cung cấp gì, người triển khai biết phải bảo đảm điều gì, và người phân tích biết cần chứng minh cũng như đo chi phí trên miền dữ liệu nào. Đó là nền tảng để đánh giá một thuật toán vừa đúng với yêu cầu, vừa phù hợp với quy mô đầu vào.
