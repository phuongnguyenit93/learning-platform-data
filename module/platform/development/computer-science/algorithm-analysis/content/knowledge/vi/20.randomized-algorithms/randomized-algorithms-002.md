# Las Vegas: bảo đảm đúng và thời gian thực hiện ngẫu nhiên

Một thuật toán ngẫu nhiên có thể dùng các lựa chọn ngẫu nhiên để thay đổi đường thực thi. Tuy nhiên, không phải thuật toán ngẫu nhiên nào cũng đánh đổi độ chính xác lấy tốc độ. Thuật toán kiểu **Las Vegas** luôn trả về kết quả đúng khi kết thúc; điều ngẫu nhiên nằm ở lượng thời gian hoặc số phép toán cần thực hiện. Có lần chạy nhanh, có lần chậm, nhưng một kết quả sai không được chấp nhận.

Quicksort chọn pivot ngẫu nhiên là ví dụ quen thuộc. Pivot khác nhau có thể tạo ra các phân hoạch cân bằng hoặc lệch, làm số phép so sánh thay đổi. Dù phân hoạch xấu, thuật toán vẫn sắp xếp đúng; điều thay đổi là thời gian chạy. Với các khóa phân biệt, thời gian kỳ vọng là \(O(n\log n)\), trong khi một lần chạy vẫn có thể tốn \(O(n^2)\).

Sau bài học, người học có thể:

- Phân biệt thuật toán Las Vegas với thuật toán Monte Carlo.
- Mô hình hóa thời gian chạy như một biến ngẫu nhiên phụ thuộc vào đầu vào và các lựa chọn ngẫu nhiên.
- Phân biệt thời gian kỳ vọng, thời gian xấu nhất và thời gian trung bình theo phân phối đầu vào.
- Giải thích vì sao Quicksort chọn pivot ngẫu nhiên luôn đúng nhưng có thời gian ngẫu nhiên.
- Phân tích một thuật toán Las Vegas bằng cách tính kỳ vọng trên các lựa chọn ngẫu nhiên.
- Đánh giá giới hạn của bảo đảm kỳ vọng khi hệ thống cần kiểm soát độ trễ từng lần chạy.

## 1. Thuật toán ngẫu nhiên và nguồn ngẫu nhiên

Thuật toán ngẫu nhiên (randomized algorithm) sử dụng các bit ngẫu nhiên hoặc phép chọn ngẫu nhiên trong quá trình thực hiện. Cùng một đầu vào có thể dẫn đến những đường thực thi khác nhau ở các lần chạy khác nhau.

Ta mô hình hóa:

- \(x\): đầu vào cố định, có kích thước \(n\).
- \(R\): chuỗi lựa chọn ngẫu nhiên mà thuật toán nhận được.
- \(T(x,R)\): thời gian hoặc số phép toán khi chạy trên \(x\) với lựa chọn \(R\).
- \(A(x,R)\): kết quả thuật toán tạo ra.

Với một thuật toán xác định, đầu vào \(x\) cố định thường quyết định một đường thực thi và một chi phí. Với thuật toán ngẫu nhiên, \(T(x,R)\) là biến ngẫu nhiên ngay cả khi \(x\) không đổi.

Điều quan trọng là xác định đại lượng nào được lấy kỳ vọng. Trong phân tích Las Vegas, ta thường cố định đầu vào rồi lấy kỳ vọng theo lựa chọn ngẫu nhiên:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Đây là thời gian kỳ vọng theo nội bộ thuật toán, không phải mặc nhiên là trung bình trên một tập dữ liệu đầu vào.

## 2. Định nghĩa bảo đảm Las Vegas

Một thuật toán Las Vegas có hai đặc điểm:

1. **Tính đúng đắn:** nếu thuật toán kết thúc, kết quả trả về luôn thỏa đặc tả của bài toán.
2. **Thời gian ngẫu nhiên:** số bước thực hiện phụ thuộc vào các lựa chọn ngẫu nhiên.

Trong mô hình thường dùng, thuật toán phải kết thúc với xác suất 1 và có thời gian kỳ vọng hữu hạn. Khi đó:

\[
\Pr_R[A(x,R)\text{ là kết quả đúng}]=1,
\]

và:

\[
\mathbb{E}_R[T(x,R)]<\infty.
\]

Điều kiện xác suất 1 cho phép tồn tại các chuỗi bit có xác suất bằng 0 khiến một mô hình lý thuyết không kết thúc; các chuỗi đó không làm giảm xác suất kết thúc của thuật toán. Trong thiết kế thực tế, vẫn cần xác định rõ điều kiện dừng và tránh vòng lặp có thể chạy mãi với xác suất dương.

Một thuật toán Las Vegas không được tuyên bố kết quả chưa kiểm chứng là đúng chỉ vì lựa chọn ngẫu nhiên thường thành công. Nếu thuật toán dùng thử nghiệm ngẫu nhiên để tìm ứng viên, nó cần một bước kiểm tra đủ mạnh để chỉ chấp nhận ứng viên đúng.

## 3. Las Vegas và Monte Carlo khác nhau ở đâu?

Hai nhóm đều sử dụng ngẫu nhiên, nhưng đặt bảo đảm ở hai phía khác nhau:

| Tiêu chí | Las Vegas | Monte Carlo |
|---|---|---|
| Kết quả khi kết thúc | Luôn đúng | Có thể sai với xác suất bị chặn |
| Đại lượng ngẫu nhiên chính | Thời gian hoặc số bước | Tính đúng của kết quả; thời gian thường được khống chế |
| Cách đạt bảo đảm | Chỉ chấp nhận kết quả đã được xác minh | Chấp nhận xác suất sai nhỏ theo mô hình |
| Ví dụ điển hình | Quicksort pivot ngẫu nhiên | Kiểm tra nguyên tố xác suất không có bước chứng nhận đầy đủ |

Ví dụ, một thuật toán kiểm tra nguyên tố có thể chọn một số phép thử ngẫu nhiên và trả lời “có vẻ là nguyên tố”. Nếu số hợp thành vẫn có thể vượt qua tất cả phép thử với xác suất nhỏ, đây là thuật toán Monte Carlo. Nếu thuật toán chỉ dùng phép thử để tìm một chứng cứ rồi kiểm tra chứng cứ đó bằng một thủ tục xác định trước khi trả lời, nó có thể được thiết kế theo kiểu Las Vegas; thời gian tìm chứng cứ là ngẫu nhiên, còn kết quả được chấp nhận luôn đúng.

Không nên phân loại chỉ dựa trên việc thuật toán có gọi hàm sinh số ngẫu nhiên hay không. Cần hỏi: thuật toán có thể trả về đáp án sai không, và đại lượng nào được bảo đảm?

## 4. Thời gian kỳ vọng không phải thời gian xấu nhất

Với một đầu vào cố định \(x\), thời gian chạy có thể nhận nhiều giá trị:

\[
T(x,R)\in\{t_1,t_2,\ldots\}.
\]

Thời gian kỳ vọng là trung bình có trọng số theo xác suất:

\[
\mathbb{E}_R[T(x,R)]
=\sum_t t\Pr[T(x,R)=t].
\]

Thời gian xấu nhất theo lựa chọn ngẫu nhiên là:

\[
T_{\max}(x)=\max_R T(x,R),
\]

trên các lựa chọn có thể xảy ra. Hai đại lượng trả lời hai câu hỏi khác nhau:

- Kỳ vọng: nếu chạy lại nhiều lần trên cùng đầu vào với nguồn ngẫu nhiên mới, chi phí trung bình là bao nhiêu?
- Xấu nhất: một lần chạy bất lợi nhất có thể tốn bao nhiêu?

Một thuật toán có kỳ vọng \(O(n\log n)\) vẫn có thể có trường hợp xấu nhất \(O(n^2)\). Bảo đảm kỳ vọng không tự động giới hạn độ trễ của từng yêu cầu.

## 5. Quicksort chọn pivot ngẫu nhiên

Quicksort chọn ngẫu nhiên một phần tử trong đoạn hiện tại làm pivot, phân hoạch phần tử nhỏ hơn và lớn hơn, rồi sắp xếp đệ quy hai đoạn con. Với các khóa phân biệt, pivot có thể có bất kỳ hạng nào từ nhỏ nhất đến lớn nhất.

Giả mã ở mức khái quát:

    randomizedQuicksort(A, left, right):
        if left >= right:
            return

        p = chooseRandomIndex(left, right)
        swap(A[p], A[right])
        q = partition(A, left, right)

        randomizedQuicksort(A, left, q - 1)
        randomizedQuicksort(A, q + 1, right)

Phép phân hoạch xác định vị trí pivot và bảo đảm các phần tử ở hai phía thỏa thứ tự tương ứng. Việc chọn pivot ngẫu nhiên chỉ quyết định cách chia bài toán, không làm thay đổi quy tắc sắp xếp.

Vì mỗi lần phân hoạch bảo toàn các phần tử và đặt pivot vào vị trí đúng tương đối, thuật toán luôn sắp xếp đúng khi kết thúc. Một pivot rất xấu có thể tạo một đoạn con gần bằng đoạn ban đầu, nhưng không làm kết quả sai.

## 6. Phân tích số phép so sánh kỳ vọng của Quicksort

Giả sử có \(n\) khóa phân biệt. Sau khi sắp xếp theo thứ tự lý thuyết, đánh số hạng từ 1 đến \(n\). Xét hai khóa có hạng \(i<j\).

Hai khóa này được so sánh với nhau khi và chỉ khi một trong hai được chọn làm pivot đầu tiên trong tập các khóa có hạng từ \(i\) đến \(j\). Nếu một khóa khác trong khoảng này được chọn trước, hai khóa \(i\) và \(j\) sẽ nằm ở hai bài toán con khác nhau và không còn được so sánh với nhau.

Trong tập có \(j-i+1\) khóa, mỗi khóa có xác suất như nhau được chọn đầu tiên. Hai khóa ở hai đầu có xác suất:

\[
\Pr[X_{ij}=1]=\frac{2}{j-i+1},
\]

trong đó \(X_{ij}=1\) nếu cặp \(i,j\) được so sánh.

Gọi \(C_n\) là tổng số phép so sánh. Ta có:

\[
C_n=\sum_{1\le i<j\le n}X_{ij}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[C_n]
=\sum_{1\le i<j\le n}\mathbb{E}[X_{ij}]
=\sum_{1\le i<j\le n}\frac{2}{j-i+1}.
\]

Rút gọn tổng:

\[
\mathbb{E}[C_n]
=2(n+1)H_n-4n,
\]

với:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
=\Theta(\log n).
\]

Do đó:

\[
\mathbb{E}[C_n]=\Theta(n\log n).
\]

Đây là kỳ vọng theo lựa chọn pivot ngẫu nhiên trên một đầu vào cố định gồm các khóa phân biệt. Trong khi đó, nếu pivot liên tục là phần tử cực trị, số phép so sánh có thể đạt:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Vì vậy, Quicksort ngẫu nhiên là Las Vegas: kết quả luôn đúng, thời gian kỳ vọng \(O(n\log n)\), nhưng thời gian xấu nhất vẫn là \(O(n^2)\).

## 7. Chọn ngẫu nhiên để tránh phụ thuộc vào thứ tự đầu vào

Nếu luôn chọn phần tử đầu tiên làm pivot, một dãy đã tăng dần có thể khiến phân hoạch cực lệch ở mọi mức. Lựa chọn ngẫu nhiên làm cho vị trí pivot không còn bị quyết định bởi thứ tự cố định đó.

Với đầu vào đã cố định, mỗi vị trí trong đoạn được chọn với xác suất bằng nhau. Do đó, phân tích kỳ vọng có thể thực hiện trên các hạng của khóa, không cần giả định dữ liệu đầu vào được xáo trộn ngẫu nhiên từ trước.

Một cách khác là xáo trộn toàn bộ mảng một lần rồi dùng Quicksort xác định. Nếu phép xáo trộn tạo hoán vị đều, thứ tự pivot tương đương với việc chọn pivot ngẫu nhiên trong các đoạn theo mô hình phù hợp. Tuy nhiên, chi phí xáo trộn cũng phải được tính; Fisher–Yates tạo hoán vị đều trong \(O(n)\) thời gian.

Ngẫu nhiên hóa không loại bỏ mọi trường hợp xấu. Nó làm cho trường hợp xấu khó xuất hiện theo xác suất của các lựa chọn, và cung cấp cận kỳ vọng khi mô hình chọn ngẫu nhiên được đáp ứng.

## 8. Ví dụ khác: Quickselect

Quickselect tìm phần tử có hạng \(k\) mà không cần sắp xếp toàn bộ mảng. Thuật toán chọn pivot, phân hoạch, rồi chỉ tiếp tục ở phía chứa hạng cần tìm.

Nếu pivot có hạng \(r\):

- Nếu \(r=k\), trả về pivot.
- Nếu \(k<r\), tiếp tục ở phía trái.
- Nếu \(k>r\), tiếp tục ở phía phải với hạng đã điều chỉnh.

Mỗi bước phân hoạch vẫn tốn tuyến tính theo kích thước đoạn hiện tại. Một chuỗi pivot xấu có thể làm kích thước giảm từ \(n\) xuống \(n-1\), dẫn đến thời gian \(O(n^2)\). Với pivot ngẫu nhiên đều, thời gian kỳ vọng của Quickselect là \(O(n)\).

Thuật toán vẫn trả về đúng phần tử có hạng \(k\), vì phân hoạch xác định chính xác phần tử nào nằm trước và sau pivot. Ngẫu nhiên chỉ quyết định số phần tử còn lại phải xử lý.

Ví dụ này cho thấy một thuật toán Las Vegas không nhất thiết sắp xếp toàn bộ dữ liệu. Nó có thể dùng ngẫu nhiên để giảm kỳ vọng số công việc, trong khi phép kiểm tra thứ tự vẫn bảo đảm câu trả lời chính xác.

## 9. Las Vegas bằng thử, kiểm tra và lặp lại

Một mẫu thiết kế khác là chọn ngẫu nhiên một ứng viên, kiểm tra ứng viên bằng điều kiện xác định, rồi chỉ chấp nhận nếu kiểm tra thành công:

    repeat:
        candidate = generateRandomCandidate()
    until verify(candidate)

    return candidate

Nếu hàm verify chỉ chấp nhận ứng viên hợp lệ, kết quả cuối cùng luôn đúng. Thời gian chạy phụ thuộc số lần thử.

Giả sử mỗi lần thử độc lập có xác suất \(p>0\) tạo ra ứng viên được chấp nhận. Số lần thử \(K\) có phân phối hình học:

\[
\Pr[K=k]=(1-p)^{k-1}p,\qquad k\ge 1.
\]

Kỳ vọng số lần thử là:

\[
\mathbb{E}[K]=\frac1p.
\]

Nếu mỗi lần thử có chi phí \(c\), thời gian kỳ vọng là:

\[
\mathbb{E}[T]=\frac{c}{p}.
\]

Thuật toán kết thúc với xác suất 1 khi \(p>0\), nhưng không có cận xấu nhất hữu hạn cho số lần thử nếu có thể thử mãi. Nếu \(p\) rất nhỏ, thời gian kỳ vọng cũng lớn. Một thiết kế thực tế có thể đặt giới hạn số lần thử rồi chuyển sang thuật toán xác định; cách này tạo cận thời gian nhưng cần bảo đảm nhánh dự phòng cũng giải quyết bài toán đúng.

### Ví dụ: lấy mẫu cho đến khi đạt điều kiện

Giả sử cần chọn ngẫu nhiên một phần tử thỏa một điều kiện đã biết cách kiểm tra. Mỗi lần lấy mẫu độc lập có xác suất \(p\) đạt điều kiện. Thuật toán lấy mẫu và kiểm tra cho đến khi tìm được phần tử hợp lệ.

Khi dừng, phần tử chắc chắn thỏa điều kiện. Số lần lấy mẫu có kỳ vọng \(1/p\). Nếu chỉ có \(r\) phần tử hợp lệ trong tổng \(n\) phần tử và lấy mẫu đều có hoàn lại, \(p=r/n\), nên số lần thử kỳ vọng là \(n/r\).

Nếu không tồn tại phần tử hợp lệ, \(p=0\), thuật toán không kết thúc. Vì thế điều kiện tồn tại ứng viên là một phần của tiền đề thuật toán, hoặc cần thêm cơ chế xác định để phát hiện trường hợp không có nghiệm.

## 10. Phân biệt kỳ vọng theo ngẫu nhiên và trung bình theo đầu vào

Có hai nguồn biến thiên thường bị nhầm lẫn:

1. Đầu vào thay đổi theo một phân phối.
2. Thuật toán chọn ngẫu nhiên trong khi đầu vào đã cố định.

Gọi \(X\) là biến ngẫu nhiên biểu diễn đầu vào và \(R\) là nguồn ngẫu nhiên nội bộ. Khi đó:

\[
\mathbb{E}_{X,R}[T(X,R)]
=\mathbb{E}_X\left[\mathbb{E}_R[T(X,R)\mid X]\right].
\]

Phân tích Las Vegas thường quan tâm đến \(\mathbb{E}_R[T(x,R)]\) với từng đầu vào cố định \(x\). Phân tích trung bình theo đầu vào quan tâm đến \(\mathbb{E}_X[T(X)]\) theo phân phối dữ liệu.

Ví dụ, Quicksort xác định có thể chạy nhanh trên dữ liệu ngẫu nhiên nhưng chậm trên dãy đã có thứ tự. Đó là phân tích trung bình theo đầu vào. Quicksort ngẫu nhiên có thể có thời gian kỳ vọng \(O(n\log n)\) ngay cả khi đầu vào đã cố định, vì pivot được chọn ngẫu nhiên. Đây là kỳ vọng theo thuật toán.

Hai kết quả có thể cùng đúng, nhưng giả định và cách chứng minh khác nhau. Khi phát biểu một cận kỳ vọng, phải nêu rõ lấy kỳ vọng theo nguồn nào.

## 11. Kỳ vọng hữu ích nhưng không mô tả toàn bộ phân phối

Hai thuật toán có cùng thời gian kỳ vọng vẫn có thể có độ trễ rất khác nhau. Một thuật toán có thể luôn chạy gần mức trung bình; thuật toán khác có thể thường rất nhanh nhưng thỉnh thoảng cực chậm.

Ví dụ giả định:

| Trường hợp | Xác suất | Thời gian |
|---|---:|---:|
| A | 1 | 100 |
| B, chạy nhanh | 0,99 | 1 |
| B, chạy chậm | 0,01 | 9.901 |

Cả hai đều có thời gian kỳ vọng 100, nhưng phân phối thời gian rất khác nhau. Nếu một dịch vụ có giới hạn thời gian cho từng yêu cầu, chỉ so sánh kỳ vọng là chưa đủ.

Ngoài kỳ vọng, có thể cần xem:

- Thời gian xấu nhất.
- Phân vị 95%, 99% hoặc 99,9%.
- Xác suất vượt một ngưỡng thời gian.
- Khả năng một lần chạy kéo dài quá lâu.

Các đại lượng này bổ sung cho nhau. Một bảo đảm Las Vegas về tính đúng đắn không tự cung cấp bảo đảm độ trễ.

## 12. Tái lập và kiểm thử thuật toán Las Vegas

Vì kết quả thời gian thay đổi giữa các lần chạy, kiểm thử cần ghi lại cả đầu vào và trạng thái ngẫu nhiên khi có thể. Một seed cố định giúp tái hiện một đường thực thi để gỡ lỗi; thay seed giúp khảo sát nhiều trường hợp.

Quy trình thực nghiệm có thể gồm:

1. Dùng nhiều kích thước đầu vào khác nhau.
2. Thử dữ liệu đã sắp xếp, đảo ngược, nhiều khóa trùng và dữ liệu có cấu trúc đặc biệt.
3. Chạy nhiều seed độc lập cho mỗi đầu vào.
4. Ghi số phép so sánh, số lần phân hoạch, số bước thử và thời gian thực tế.
5. Báo cáo trung bình, trung vị, phân vị cao và giá trị lớn nhất quan sát được.
6. Đối chiếu số liệu với cận lý thuyết; không dùng số lần chạy hữu hạn để tuyên bố đã chứng minh cận xấu nhất.

Với Quicksort, số phép so sánh là một đại lượng ổn định hơn thời gian đồng hồ vì ít chịu ảnh hưởng của bộ lập lịch, bộ nhớ đệm và tải hệ thống. Khi đánh giá hiệu năng thực tế, vẫn cần đo thời gian, nhưng nên ghi rõ môi trường và cách sinh dữ liệu.

## 13. Ngẫu nhiên giả và nguồn entropy

Trong phân tích thuật toán, ta thường giả định các lựa chọn là độc lập và phân phối đều. Chương trình thực tế thường dùng bộ sinh số giả ngẫu nhiên (PRNG), tạo chuỗi xác định từ seed.

Một PRNG phù hợp cho thuật toán cần:

- Phân phối đủ tốt cho mô hình phân tích.
- Tránh thiên lệch khi ánh xạ số ngẫu nhiên vào một khoảng chỉ số.
- Cho phép seed và trạng thái được quản lý rõ ràng.
- Đáp ứng yêu cầu bảo mật nếu thuật toán dùng ngẫu nhiên trong bối cảnh an ninh.

Ví dụ, để chọn đều một số nguyên trong đoạn có \(m\) giá trị, lấy một số bit rồi dùng phép lấy dư có thể tạo thiên lệch nếu số lượng giá trị không chia hết cho kích thước không gian bit. Có thể dùng rejection sampling để loại các giá trị vượt miền phù hợp.

Ngẫu nhiên giả thường đủ cho phân tích hiệu năng và mô phỏng, nhưng không mặc nhiên an toàn cho mật mã. Nếu đối thủ có thể dự đoán seed hoặc trạng thái PRNG, họ có thể dự đoán pivot hoặc lựa chọn ngẫu nhiên và tìm cách tạo đầu vào bất lợi. Khi cần chống đối thủ, phải dùng nguồn ngẫu nhiên mật mã và thiết kế phù hợp với mô hình đe dọa.

## 14. Khi nào nên chọn Las Vegas?

Las Vegas phù hợp khi:

- Kết quả sai không thể chấp nhận.
- Có phép kiểm tra xác định để xác nhận ứng viên hoặc kết quả.
- Kỳ vọng thời gian tốt hơn đáng kể so với một lựa chọn xác định đơn giản.
- Hệ thống có thể chấp nhận biến động thời gian hoặc có cơ chế giới hạn thời gian.
- Nguồn ngẫu nhiên có chất lượng phù hợp với giả định phân tích.

Không nên chỉ dựa vào cận kỳ vọng nếu yêu cầu nghiệp vụ đòi hỏi deadline cứng. Khi đó có thể cần:

- Giới hạn số lần thử rồi chuyển sang thuật toán xác định.
- Dùng thuật toán có cận xấu nhất phù hợp.
- Theo dõi deadline và trả trạng thái có kiểm soát nếu chưa hoàn tất.
- Chọn cấu trúc dữ liệu giúp giới hạn công việc của từng thao tác.

Một chiến lược dự phòng chỉ hợp lệ nếu nó bảo toàn tính đúng đắn và có cận thời gian đã được phân tích.

## 15. Quy trình phân tích một thuật toán Las Vegas

Khi gặp thuật toán dùng lựa chọn ngẫu nhiên nhưng yêu cầu kết quả chính xác, hãy phân tích theo thứ tự:

1. **Xác định đầu vào cố định.** Ghi rõ kích thước và các giả định về dữ liệu.
2. **Xác định nguồn ngẫu nhiên.** Thuật toán chọn pivot, mẫu, thứ tự hay ứng viên như thế nào?
3. **Chứng minh tính đúng đắn.** Chỉ ra bất biến hoặc bước kiểm tra bảo đảm mọi kết quả được trả về đều hợp lệ.
4. **Kiểm tra điều kiện kết thúc.** Thuật toán có kết thúc với xác suất 1 không? Có trường hợp \(p=0\) khiến lặp vô hạn không?
5. **Định nghĩa biến ngẫu nhiên chi phí.** Chọn số phép so sánh, số lần thử hoặc thời gian chạy.
6. **Tính kỳ vọng.** Dùng xác suất của từng sự kiện và tính tuyến tính của kỳ vọng khi phù hợp.
7. **Tính trường hợp xấu nhất.** Xác định chuỗi lựa chọn bất lợi có thể làm chi phí tăng đến đâu.
8. **Phân biệt nguồn kỳ vọng.** Kỳ vọng theo lựa chọn ngẫu nhiên hay theo phân phối đầu vào?
9. **Đánh giá độ trễ.** Nếu có deadline, xem phân vị, xác suất vượt ngưỡng hoặc chiến lược dự phòng.
10. **Kiểm tra giả định triển khai.** PRNG, ánh xạ chỉ số, seed và mô hình độc lập có phù hợp với chứng minh không?

## 16. Những lỗi thường gặp

**Gọi thuật toán là Las Vegas chỉ vì có dùng số ngẫu nhiên.** Cần chứng minh kết quả luôn đúng khi kết thúc. Nếu có xác suất trả lời sai, thuật toán thuộc mô hình Monte Carlo hoặc cần một bước xác minh bổ sung.

**Cho rằng thời gian kỳ vọng \(O(n\log n)\) có nghĩa mọi lần chạy đều như vậy.** Một lần chạy vẫn có thể đạt \(O(n^2)\). Kỳ vọng không phải cận xấu nhất.

**Nhầm kỳ vọng theo ngẫu nhiên với trung bình theo đầu vào.** Phải nói rõ nguồn xác suất. Một đầu vào cố định với pivot ngẫu nhiên khác với đầu vào được lấy mẫu ngẫu nhiên cho thuật toán xác định.

**Bỏ qua điều kiện dừng của vòng lặp thử lại.** Nếu xác suất chấp nhận \(p=0\), thuật toán không kết thúc. Nếu \(p\) rất nhỏ, thời gian kỳ vọng lớn.

**Cho rằng chọn pivot ngẫu nhiên bảo đảm phân hoạch cân bằng ở mọi bước.** Pivot vẫn có thể là cực trị; điều được cải thiện là xác suất và kỳ vọng trên toàn bộ lựa chọn.

**Chỉ báo cáo trung bình khi hệ thống cần giới hạn độ trễ.** Cần thêm cận xấu nhất hoặc xác suất vượt ngưỡng và phân vị cao.

**Dùng PRNG không phù hợp với giả định.** Thiên lệch khi chọn chỉ số hoặc trạng thái dễ đoán có thể làm thay đổi hành vi và làm mất bảo đảm phân tích.

## 17. Bài tập tự kiểm tra

### Bài 1. Phân loại

Một thuật toán chọn ngẫu nhiên một ứng viên, kiểm tra ứng viên bằng một thủ tục xác định và chỉ trả về nếu kiểm tra thành công. Nếu không thành công, thuật toán thử lại. Thuật toán thuộc Las Vegas hay Monte Carlo? Nêu điều kiện cần để kết luận.

**Gợi ý:** Xem kết quả có thể sai hay không và xác suất tìm được ứng viên hợp lệ có dương hay không.

### Bài 2. Thời gian kỳ vọng

Mỗi lần thử độc lập có xác suất \(p=0{,}2\) thành công và chi phí cố định 5 đơn vị. Tính số lần thử kỳ vọng và thời gian kỳ vọng đến khi thành công.

**Gợi ý:** Dùng phân phối hình học với \(\mathbb{E}[K]=1/p\).

### Bài 3. Quicksort ngẫu nhiên

Với \(n\) khóa phân biệt, vì sao một cặp khóa hạng \(i<j\) có xác suất \(2/(j-i+1)\) được so sánh? Dùng tính tuyến tính của kỳ vọng để giải thích cách tính tổng số phép so sánh.

**Gợi ý:** Xét pivot đầu tiên được chọn trong đoạn hạng từ \(i\) đến \(j\).

### Bài 4. Bảo đảm kỳ vọng và xấu nhất

Một thuật toán có thời gian kỳ vọng \(O(n)\), nhưng một chuỗi lựa chọn ngẫu nhiên bất lợi có thể làm thời gian \(O(n^2)\). Phát biểu nào đúng về bảo đảm của thuật toán? Vì sao không thể dùng cận kỳ vọng để cam kết deadline cứng?

**Gợi ý:** Phân biệt trung bình theo nguồn ngẫu nhiên với cực đại trên các lựa chọn.

### Bài 5. Hai nguồn xác suất

Một chương trình chạy trên dữ liệu được lấy ngẫu nhiên và bản thân chương trình cũng chọn pivot ngẫu nhiên. Hãy viết biểu thức kỳ vọng theo hai nguồn và giải thích thứ tự lấy kỳ vọng.

**Gợi ý:** Dùng \(\mathbb{E}_{X,R}[T(X,R)]=\mathbb{E}_X[\mathbb{E}_R[T(X,R)\mid X]]\).

## 18. Kết luận

Thuật toán Las Vegas dùng ngẫu nhiên để quyết định đường thực thi, nhưng mọi kết quả được trả về đều đúng. Vì vậy, đại lượng cần phân tích là thời gian hoặc số phép toán như một biến ngẫu nhiên. Quicksort chọn pivot ngẫu nhiên có thời gian kỳ vọng \(\Theta(n\log n)\) trên các khóa phân biệt, dù trường hợp xấu nhất vẫn là \(\Theta(n^2)\).

Khi đánh giá một thuật toán Las Vegas, hãy chứng minh tính đúng đắn riêng với phân tích thời gian, xác định rõ kỳ vọng lấy theo lựa chọn ngẫu nhiên nào, kiểm tra điều kiện kết thúc và không nhầm bảo đảm kỳ vọng với bảo đảm độ trễ từng lần chạy. Nếu hệ thống cần deadline cứng, phải bổ sung cận xấu nhất hoặc chiến lược dự phòng có chứng minh.
