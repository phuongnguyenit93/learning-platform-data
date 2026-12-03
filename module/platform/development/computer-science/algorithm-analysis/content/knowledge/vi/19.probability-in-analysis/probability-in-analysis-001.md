# Không gian mẫu, biến cố và nguồn ngẫu nhiên

Phân tích thuật toán thường phải trả lời câu hỏi: thuật toán tốn bao nhiêu thời gian hoặc bộ nhớ khi đầu vào hay các lựa chọn bên trong chương trình có tính ngẫu nhiên? Để trả lời, trước hết cần mô tả rõ điều gì có thể xảy ra, mỗi khả năng có xác suất bao nhiêu và nguồn ngẫu nhiên đến từ đâu.

Ba khái niệm nền tảng là **không gian mẫu**, **biến cố** và **nguồn ngẫu nhiên**. Chúng tạo nên mô hình xác suất dùng để mô tả đầu vào, các bước chọn ngẫu nhiên và chi phí chạy của thuật toán. Một mô hình rõ ràng giúp ta biết kết luận đang nói về dữ liệu ngẫu nhiên, lựa chọn ngẫu nhiên của thuật toán hay cả hai.

## 1. Mô hình xác suất và không gian mẫu

Một phép thử ngẫu nhiên là một quá trình có kết quả chưa biết trước, dù tập hợp các kết quả có thể xảy ra đã được xác định. **Không gian mẫu**, ký hiệu \(\Omega\), là tập tất cả kết quả có thể có của phép thử.

Ví dụ:

- Tung một đồng xu: \(\Omega=\{\text{sấp},\text{ngửa}\}\).
- Gieo một xúc xắc sáu mặt: \(\Omega=\{1,2,3,4,5,6\}\).
- Chọn ngẫu nhiên một vị trí trong mảng có n phần tử: \(\Omega=\{0,1,\ldots,n-1\}\).
- Xáo trộn n phần tử phân biệt: \(\Omega\) là tập mọi hoán vị của n phần tử, có \(n!\) kết quả.

Để mô tả đầy đủ một mô hình xác suất, ta cần không gian mẫu cùng quy tắc gán xác suất cho các kết quả. Trong trường hợp hữu hạn hoặc đếm được, có thể gán cho mỗi kết quả \(\omega\) một xác suất \(P(\omega)\), sao cho:

\[
P(\omega)\geq 0,\qquad
\sum_{\omega\in\Omega}P(\omega)=1
\]

Xác suất của một tập kết quả A được tính bằng:

\[
P(A)=\sum_{\omega\in A}P(\omega)
\]

Trong mô hình tổng quát, bộ ba \((\Omega,\mathcal{F},P)\) được gọi là không gian xác suất. \(\mathcal{F}\) là tập các biến cố được phép xét, còn P là hàm xác suất thỏa mãn các tiên đề xác suất. Với các phép thử hữu hạn thường gặp trong phân tích thuật toán, ta thường lấy mọi tập con của \(\Omega\) làm biến cố.

Ba thành phần này trả lời ba câu hỏi khác nhau: kết quả nào có thể xuất hiện, ta quan tâm đến những tập kết quả nào, và mỗi tập kết quả có xác suất bao nhiêu.

## 2. Kết quả có thể xảy ra và xác suất của chúng

Một không gian mẫu chỉ liệt kê các kết quả có thể xảy ra; nó chưa nói các kết quả có khả năng xuất hiện ngang nhau hay không.

Nếu mọi kết quả trong không gian mẫu hữu hạn đều có xác suất bằng nhau, ta có mô hình **đồng khả năng**. Khi đó:

\[
P(A)=\frac{|A|}{|\Omega|}
\]

Ví dụ, khi chọn đều một số nguyên từ 1 đến 10, xác suất chọn được số chẵn là \(5/10=1/2\).

Nhưng không phải phép thử nào cũng đồng khả năng. Nếu một chương trình nhận dữ liệu từ nhật ký người dùng, một số loại bản ghi có thể xuất hiện thường xuyên hơn loại khác. Nếu thuật toán chọn pivot theo trọng số, các vị trí khác nhau cũng có thể có xác suất khác nhau.

Giả sử một phép thử có ba kết quả a, b, c với xác suất lần lượt là 0,5; 0,3; 0,2. Khi đó xác suất của biến cố “kết quả là a hoặc c” là:

\[
P(\{a,c\})=0,5+0,2=0,7
\]

Không được lấy số kết quả thuận lợi chia cho tổng số kết quả nếu chúng không đồng khả năng. Trong phân tích thuật toán, giả định “đầu vào ngẫu nhiên” hoặc “chọn đều” phải được nêu rõ thay vì mặc định.

## 3. Biến cố và các phép toán trên biến cố

**Biến cố** là một tập con của không gian mẫu. Biến cố A xảy ra khi kết quả của phép thử thuộc A.

Với một không gian mẫu \(\Omega\), các phép toán thường dùng gồm:

- **Biến cố chắc chắn:** \(\Omega\), luôn xảy ra và có xác suất 1.
- **Biến cố không thể:** \(\varnothing\), không xảy ra và có xác suất 0.
- **Biến cố đối:** \(A^c=\Omega\setminus A\), xảy ra khi A không xảy ra.
- **Hợp:** \(A\cup B\), xảy ra khi ít nhất một trong hai biến cố xảy ra.
- **Giao:** \(A\cap B\), xảy ra khi cả hai biến cố cùng xảy ra.

Một số quy tắc cơ bản:

\[
P(A^c)=1-P(A)
\]

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

Nếu A và B không thể xảy ra đồng thời, \(A\cap B=\varnothing\), khi đó:

\[
P(A\cup B)=P(A)+P(B)
\]

Ví dụ, khi gieo một xúc xắc công bằng, gọi A là biến cố ra số chẵn và B là biến cố ra số lớn hơn 4:

- \(A=\{2,4,6\}\)
- \(B=\{5,6\}\)
- \(A\cap B=\{6\}\)

Do đó:

\[
P(A\cup B)=\frac{3}{6}+\frac{2}{6}-\frac{1}{6}
=\frac{4}{6}
\]

Trong phân tích thuật toán, biến cố có thể mô tả việc một pivot nằm trong một phần tư đầu mảng, một lần băm xảy ra va chạm, thuật toán cần nhiều hơn một số phép so sánh, hoặc một lần chạy vượt quá ngưỡng thời gian.

## 4. Xác suất có điều kiện

Xác suất có điều kiện mô tả xác suất của A khi đã biết B xảy ra. Nếu \(P(B)>0\), ta định nghĩa:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

Thông tin B làm thay đổi tập kết quả mà ta cần xét. Thay vì xét toàn bộ \(\Omega\), ta chỉ xét những kết quả thuộc B và chuẩn hóa xác suất trên tập đó.

Ví dụ, gieo một xúc xắc công bằng. Gọi A là “ra số chẵn” và B là “ra số lớn hơn 3”. Khi biết B xảy ra, các kết quả có thể còn lại là \(\{4,5,6\}\). Trong đó hai kết quả chẵn là 4 và 6:

\[
P(A\mid B)=\frac{2}{3}
\]

Trong thuật toán, xác suất có điều kiện thường xuất hiện sau khi đã quan sát một phần quá trình. Chẳng hạn, xác suất lần chọn pivot tiếp theo thuộc nửa trái có thể phụ thuộc vào các pivot đã chọn trước đó và phần tử còn lại trong đoạn đang xét.

Không nên giả định các lựa chọn ở những bước khác nhau có cùng phân phối nếu trạng thái của thuật toán đã thay đổi. Cần mô tả xác suất theo trạng thái hiện tại hoặc theo điều kiện đã biết.

## 5. Độc lập giữa các biến cố

Hai biến cố A và B độc lập nếu việc biết A xảy ra không làm thay đổi xác suất của B. Khi \(P(A)>0\) và \(P(B)>0\), điều này tương đương:

\[
P(A\cap B)=P(A)P(B)
\]

Ví dụ, tung hai đồng xu công bằng và độc lập. Kết quả lần tung thứ nhất không ảnh hưởng đến lần tung thứ hai. Xác suất cả hai lần đều ngửa là:

\[
P(\text{ngửa lần 1 và lần 2})
=\frac12\cdot\frac12=\frac14
\]

Độc lập là một giả định quan trọng trong nhiều phép phân tích. Tuy nhiên, các bước chọn trong thuật toán không phải lúc nào cũng độc lập. Nếu thuật toán chọn một phần tử rồi loại nó khỏi tập ứng viên, lần chọn tiếp theo diễn ra trên tập đã thay đổi. Các lựa chọn không hoàn lại thường phụ thuộc nhau.

Với nhiều biến cố, độc lập từng cặp chưa chắc đã đủ để kết luận toàn bộ chúng độc lập đồng thời. Khi một chứng minh cần tích xác suất của nhiều bước, phải xác định chính xác giả định độc lập nào đang được sử dụng.

## 6. Biến ngẫu nhiên và đại lượng chi phí

**Biến ngẫu nhiên** là một hàm gán một giá trị số cho mỗi kết quả trong không gian mẫu. Nó giúp chuyển kết quả của phép thử thành đại lượng có thể tính toán.

Ví dụ:

- X là số lần xuất hiện mặt ngửa khi tung đồng xu nhiều lần.
- X là vị trí được chọn làm pivot.
- X là số phép so sánh trong một lần chạy thuật toán.
- T là thời gian chạy hoặc số ô nhớ phụ được sử dụng.

Với biến ngẫu nhiên rời rạc X, phân phối xác suất cho biết:

\[
P(X=x)=P(\{\omega\in\Omega:X(\omega)=x\})
\]

Kỳ vọng của X là trung bình có trọng số theo xác suất:

\[
\mathbb{E}[X]=\sum_x xP(X=x)
\]

Nếu X chỉ nhận các giá trị x₁, x₂, ..., xₖ, ta có thể viết:

\[
\mathbb{E}[X]=\sum_{i=1}^{k}x_iP(X=x_i)
\]

Ví dụ, một thuật toán có thể dùng 2, 4 hoặc 8 phép so sánh với xác suất tương ứng 0,5; 0,3; 0,2. Số phép so sánh kỳ vọng là:

\[
\mathbb{E}[X]=2(0,5)+4(0,3)+8(0,2)=3,6
\]

Kỳ vọng không nhất thiết là một giá trị mà biến ngẫu nhiên thực sự nhận được trong một lần chạy. Nó là trung bình theo mô hình xác suất trên nhiều kết quả có thể.

Khi phân tích thuật toán, ta thường định nghĩa biến ngẫu nhiên T là chi phí chạy. Trước khi tính \(\mathbb{E}[T]\), phải xác định không gian mẫu và nguồn ngẫu nhiên tạo ra T.

## 7. Ba nguồn ngẫu nhiên cần phân biệt

Trong phân tích thuật toán, từ “ngẫu nhiên” có thể chỉ những nguồn khác nhau. Phân biệt chúng giúp tránh nhầm lẫn giữa phân tích trung bình và phân tích thuật toán ngẫu nhiên.

### 7.1. Phân phối của đầu vào

Đầu vào được xem là một biến ngẫu nhiên theo một phân phối đã cho. Thuật toán có thể hoàn toàn xác định: cùng một đầu vào luôn tạo ra cùng kết quả và cùng số bước.

Ví dụ, xét thuật toán tìm kiếm tuyến tính trên mảng có n phần tử. Nếu khóa cần tìm được đặt đều ở một trong n vị trí, số phép so sánh phụ thuộc vào vị trí đó. Đây là phân tích trung bình theo phân phối vị trí của đầu vào.

Nếu khóa không xuất hiện hoặc thường nằm gần cuối mảng, chi phí trung bình sẽ khác. Kết quả phụ thuộc vào mô hình dữ liệu đầu vào, không phải thuật toán tự tung đồng xu.

### 7.2. Lựa chọn ngẫu nhiên bên trong thuật toán

Đầu vào có thể được cố định, nhưng thuật toán tự đưa ra lựa chọn ngẫu nhiên trong lúc chạy.

Ví dụ:

- QuickSort chọn pivot ngẫu nhiên trong đoạn đang xét.
- Thuật toán lấy mẫu ngẫu nhiên một số phần tử để ước lượng.
- Thuật toán băm chọn một hàm băm từ một họ hàm.
- Thuật toán ngẫu nhiên hóa thứ tự xử lý các phần tử để tránh trường hợp xấu.

Với đầu vào cố định I, các lựa chọn ngẫu nhiên khác nhau có thể dẫn đến số bước chạy khác nhau. Ta xét kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán:

\[
\mathbb{E}_{R}[T(I,R)]
\]

Trong đó R biểu diễn các kết quả ngẫu nhiên được sử dụng khi chạy thuật toán.

### 7.3. Ngẫu nhiên từ môi trường và tải công việc

Một chương trình thực tế còn chịu ảnh hưởng của các yếu tố thay đổi theo thời gian: thứ tự yêu cầu đến, kích thước truy vấn, dữ liệu cache, tải hệ thống hoặc lịch chạy của các tiến trình khác.

Các yếu tố này có thể được mô hình hóa như biến ngẫu nhiên nếu ta có dữ liệu hoặc giả định phù hợp. Chẳng hạn, một máy chủ nhận yêu cầu theo phân phối tải đã đo được; thời gian xử lý một lô yêu cầu phụ thuộc vào số lượng và loại yêu cầu.

Cần tách chi phí thuật toán khỏi nhiễu đo đạc của môi trường. Nếu mục tiêu là chứng minh độ phức tạp lý thuyết, ta thường đếm phép toán trong mô hình máy đã chọn. Nếu mục tiêu là dự đoán thời gian thực tế, phải bổ sung mô hình tải và hệ thống.

## 8. Nguồn ngẫu nhiên trong thuật toán và bộ sinh giả ngẫu nhiên

Máy tính số thường tạo các giá trị dùng trong thuật toán bằng **bộ sinh giả ngẫu nhiên** (PRNG). PRNG tạo ra một dãy số trông có vẻ ngẫu nhiên theo các phép kiểm định thống kê, nhưng dãy này được xác định hoàn toàn bởi trạng thái ban đầu, thường gọi là seed.

Nếu dùng cùng thuật toán PRNG và cùng seed, chương trình thường tạo lại cùng dãy giá trị. Điều này hữu ích khi tái lập thí nghiệm và gỡ lỗi.

Trong chứng minh lý thuyết, ta thường mô hình hóa mỗi lần gọi bộ sinh như một lựa chọn độc lập và phân phối đều, nếu PRNG được giả định đủ tốt cho mục đích phân tích. Đây là một giả định của mô hình. PRNG thực tế có chu kỳ, trạng thái hữu hạn và không tạo ra các mẫu độc lập tuyệt đối như nguồn ngẫu nhiên lý tưởng.

Cần phân biệt:

- **Nguồn ngẫu nhiên lý tưởng:** mô hình toán học giả định các lựa chọn tuân theo phân phối đã nêu.
- **PRNG:** thuật toán xác định tạo dãy giả ngẫu nhiên từ seed.
- **Nguồn entropy:** dữ liệu khó dự đoán được hệ thống thu thập để khởi tạo hoặc bổ sung trạng thái ngẫu nhiên.

Với phân tích độ phức tạp thông thường, giả định PRNG tạo lựa chọn gần đều có thể phù hợp. Với ứng dụng mật mã, yêu cầu về tính không dự đoán được nghiêm ngặt hơn và cần bộ sinh mật mã chuyên dụng.

## 9. Ví dụ: chọn pivot ngẫu nhiên

Xét một bước của QuickSort trên đoạn mảng có n phần tử phân biệt. Thuật toán chọn một vị trí làm pivot. Nếu chọn đều, không gian mẫu của lựa chọn này là:

\[
\Omega=\{0,1,\ldots,n-1\}
\]

Mỗi vị trí có xác suất \(1/n\). Gọi X là thứ hạng của pivot trong đoạn đã sắp xếp, đánh số từ 1 đến n. Vì các phần tử phân biệt và vị trí được chọn đều:

\[
P(X=r)=\frac1n,\qquad 1\leq r\leq n
\]

Một pivot ở gần giữa thường chia mảng thành hai phần có kích thước tương đối cân bằng. Pivot ở gần đầu hoặc cuối có thể tạo ra một phần rất nhỏ và một phần gần bằng n - 1.

Có thể định nghĩa biến cố A là “pivot nằm trong một nửa giữa của thứ tự”:

\[
A=\left\{r:\left\lceil\frac n4\right\rceil
\leq r \leq
\left\lfloor\frac{3n}{4}\right\rfloor\right\}
\]

Xác suất của A bằng số thứ hạng thỏa điều kiện chia cho n. Khi n lớn, xác suất này xấp xỉ 1/2. Biến cố A mô tả một lần chọn pivot tương đối cân bằng; nó chưa tự chứng minh toàn bộ QuickSort có thời gian kỳ vọng O(n log n). Muốn có kết luận đó, cần phân tích chuỗi phân hoạch và tổng chi phí ở mọi mức đệ quy.

Ví dụ này cho thấy quy trình: xác định tập lựa chọn, gán xác suất, định nghĩa biến ngẫu nhiên hoặc biến cố liên quan, rồi mới phân tích chi phí.

## 10. Ví dụ: xáo trộn ngẫu nhiên một hoán vị

Một thuật toán có thể cần một hoán vị ngẫu nhiên đồng đều của n phần tử. Không gian mẫu là tập mọi hoán vị:

\[
\Omega=S_n,\qquad |\Omega|=n!
\]

Muốn hoán vị đầu ra đồng đều, mỗi hoán vị phải có xác suất \(1/n!\).

Thuật toán Fisher–Yates thực hiện điều này bằng cách chọn phần tử cho vị trí cuối cùng, rồi tiếp tục trên phần chưa cố định:

~~~python
import random

def fisher_yates(items):
    a = list(items)

    for i in range(len(a) - 1, 0, -1):
        j = random.randrange(i + 1)
        a[i], a[j] = a[j], a[i]

    return a
~~~

Ở vòng lặp có chỉ số i, thuật toán chọn đều một chỉ số j trong đoạn từ 0 đến i rồi đổi chỗ hai phần tử. Nếu mỗi lựa chọn là đều và độc lập có điều kiện theo các lựa chọn trước đó, mỗi hoán vị có xác suất:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac11=\frac1{n!}
\]

Có n - 1 lần chọn, mỗi lần O(1), nên thời gian là O(n) và bộ nhớ phụ của bản sao a là O(n). Nếu cho phép xáo trộn tại chỗ, phần bộ nhớ phụ có thể là O(1), không tính vùng lưu trữ đầu vào.

Nếu thay randrange(i + 1) bằng cách lấy một số ngẫu nhiên rồi dùng phép chia lấy dư mà không xử lý độ lệch, các giá trị j có thể không đồng đều khi miền của bộ sinh không chia hết cho i + 1. Khi đó thuật toán có thể tạo ra phân phối hoán vị lệch. Tính đúng đắn của phân phối phụ thuộc cả vào cách sinh số ngẫu nhiên.

## 11. Kết hợp ngẫu nhiên của đầu vào và thuật toán

Trong một số bài toán, cả đầu vào I và lựa chọn ngẫu nhiên R của thuật toán đều được mô hình hóa bằng biến ngẫu nhiên. Chi phí khi đó là:

\[
T=T(I,R)
\]

Kỳ vọng tổng thể là:

\[
\mathbb{E}_{I,R}[T(I,R)]
\]

Ta có thể tính kỳ vọng theo từng nguồn ngẫu nhiên. Theo quy tắc kỳ vọng lặp:

\[
\mathbb{E}_{I,R}[T]
=
\mathbb{E}_{I}\left[
  \mathbb{E}_{R\mid I}[T\mid I]
\right]
\]

Cách viết này nhấn mạnh rằng trước tiên có thể cố định đầu vào I rồi tính kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán, sau đó lấy trung bình theo phân phối đầu vào.

Một phân tích cần nói rõ đang dùng đại lượng nào:

- Kỳ vọng theo đầu vào, với thuật toán xác định.
- Kỳ vọng theo lựa chọn ngẫu nhiên, với đầu vào cố định.
- Kỳ vọng đồng thời theo đầu vào và lựa chọn ngẫu nhiên.

Ba đại lượng có thể khác nhau. Một kết luận về kỳ vọng trên phân phối đầu vào không tự động bảo đảm rằng thuật toán chạy nhanh trên mọi đầu vào cố định.

## 12. Thuật toán Las Vegas và Monte Carlo

Hai nhóm thuật toán ngẫu nhiên thường được phân biệt theo loại bảo đảm mà chúng cung cấp.

**Thuật toán Las Vegas** luôn trả về kết quả đúng, nhưng thời gian chạy có thể là biến ngẫu nhiên. Phân tích thường quan tâm đến thời gian kỳ vọng hoặc xác suất vượt quá một ngưỡng thời gian.

Ví dụ, một thuật toán tìm kiếm có thể chọn ngẫu nhiên thứ tự kiểm tra phần tử nhưng vẫn kiểm tra đủ để bảo đảm tìm đúng nếu phần tử tồn tại. Lựa chọn ngẫu nhiên ảnh hưởng thời gian, không ảnh hưởng tính đúng đắn.

**Thuật toán Monte Carlo** có thời gian chạy được giới hạn theo thiết kế, nhưng có thể trả về kết quả sai với xác suất nhỏ. Ta phân tích xác suất lỗi và thường có thể giảm nó bằng cách lặp lại thuật toán hoặc kết hợp nhiều phép thử độc lập.

Khi trình bày một thuật toán ngẫu nhiên, cần nói rõ điều gì được bảo đảm: kết quả luôn đúng, thời gian bị chặn, thời gian kỳ vọng hay xác suất lỗi. Chỉ viết “thuật toán có xác suất” mà không xác định loại bảo đảm sẽ không đủ để đánh giá.

## 13. Cách mô tả một mô hình ngẫu nhiên trong phân tích

Một mô hình xác suất dùng cho phân tích thuật toán nên ghi rõ các thành phần:

1. **Đối tượng ngẫu nhiên:** đầu vào, vị trí pivot, bit ngẫu nhiên, hoán vị, hàm băm hay tải hệ thống.
2. **Không gian mẫu:** liệt kê hoặc mô tả mọi kết quả có thể xảy ra.
3. **Phân phối xác suất:** các kết quả có đồng khả năng không; nếu không, xác suất của chúng là gì?
4. **Quan hệ giữa các lần chọn:** các lựa chọn độc lập, độc lập có điều kiện hay phụ thuộc theo trạng thái?
5. **Biến ngẫu nhiên cần phân tích:** số phép so sánh, số lần va chạm, thời gian chạy, bộ nhớ hoặc chỉ báo lỗi.
6. **Điều kiện được cố định:** đầu vào có cố định hay cũng được lấy từ một phân phối?
7. **Loại kết luận:** xác suất của biến cố, kỳ vọng, phương sai, cận xác suất cao hay cận trường hợp xấu nhất.

Ví dụ, phát biểu “QuickSort có thời gian kỳ vọng O(n log n)” cần làm rõ pivot được chọn ngẫu nhiên như thế nào, lựa chọn có phân phối đều trên các phần tử hiện tại hay không, và đầu vào có được cố định trước các lựa chọn ngẫu nhiên hay không.

Nếu không gian mẫu hoặc phân phối thay đổi, kết quả phân tích cũng có thể thay đổi. Một chứng minh dựa trên pivot đồng đều không áp dụng nguyên vẹn cho một bộ chọn pivot thiên lệch.

## 14. Những lỗi thường gặp

- **Chỉ liệt kê kết quả mà không gán xác suất:** không gian mẫu chưa đủ để xác định mô hình xác suất.
- **Mặc định mọi kết quả đồng khả năng:** công thức số kết quả thuận lợi chia tổng số kết quả chỉ đúng trong mô hình đồng khả năng.
- **Nhầm ngẫu nhiên của đầu vào với ngẫu nhiên của thuật toán:** một thuật toán xác định trên đầu vào ngẫu nhiên khác với một thuật toán ngẫu nhiên trên đầu vào cố định.
- **Giả định độc lập không có căn cứ:** lựa chọn không hoàn lại hoặc phụ thuộc trạng thái thường tạo ra các biến cố phụ thuộc.
- **Coi kỳ vọng là bảo đảm cho từng lần chạy:** kỳ vọng mô tả trung bình theo phân phối, không giới hạn mọi kết quả riêng lẻ.
- **Bỏ qua cách sinh số ngẫu nhiên:** phép lấy dư hoặc cách chọn chỉ số không phù hợp có thể tạo phân phối lệch.
- **Không nói rõ điều kiện cố định:** kỳ vọng theo đầu vào và kỳ vọng theo lựa chọn ngẫu nhiên trả lời những câu hỏi khác nhau.
- **Không xác định loại thuật toán ngẫu nhiên:** cần phân biệt bảo đảm đúng tuyệt đối của Las Vegas với xác suất lỗi của Monte Carlo.

## 15. Quy trình xây dựng không gian xác suất

Khi gặp một thuật toán có yếu tố ngẫu nhiên, hãy thực hiện lần lượt:

1. Xác định nguồn ngẫu nhiên đến từ đầu vào, thuật toán hay môi trường.
2. Mô tả tập kết quả có thể xảy ra \(\Omega\).
3. Xác định biến cố cần quan tâm dưới dạng tập con của \(\Omega\).
4. Gán xác suất cho từng kết quả hoặc mô tả quy tắc phân phối.
5. Xác định các lần chọn có độc lập hay phụ thuộc theo lịch sử.
6. Định nghĩa biến ngẫu nhiên biểu diễn chi phí hoặc tính chất cần đo.
7. Nêu rõ đầu vào được cố định hay được lấy từ một phân phối.
8. Chọn đại lượng cần tính: xác suất, kỳ vọng hoặc cận xác suất.
9. Kiểm tra các giả định có phù hợp với cách cài đặt và nguồn dữ liệu thực tế hay không.

Một mô hình tốt phải đủ cụ thể để người khác có thể xác định cùng không gian mẫu, cùng phân phối và cùng biến ngẫu nhiên khi lặp lại phép phân tích.

## 16. Ghi nhớ

Không gian mẫu \(\Omega\) mô tả mọi kết quả có thể xảy ra. Biến cố là tập con của không gian mẫu, còn xác suất gán mức độ có khả năng cho từng biến cố. Biến ngẫu nhiên chuyển kết quả thành đại lượng số như số phép so sánh hoặc thời gian chạy.

Trong phân tích thuật toán, ngẫu nhiên có thể đến từ phân phối đầu vào, lựa chọn nội tại của thuật toán hoặc môi trường thực thi. Cần xác định rõ nguồn, phân phối, quan hệ độc lập và điều kiện được cố định trước khi tính xác suất hay kỳ vọng. Khi mô hình được mô tả chính xác, các kết luận về hiệu năng trung bình và bảo đảm xác suất mới có ý nghĩa.
