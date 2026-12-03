# Cây đệ quy không cân bằng và các đường đi có độ sâu khác nhau

Khi phân tích thuật toán chia để trị, ta thường vẽ cây đệ quy: mỗi nút là một lời gọi, các nút con là những bài toán nhỏ hơn được tạo ra từ lời gọi đó. Với phép chia cân bằng, các nhánh thường có độ sâu gần bằng nhau. Nhưng nhiều thuật toán tạo ra các bài toán con có kích thước khác nhau; một số nhánh kết thúc sớm, trong khi nhánh khác tiếp tục sâu hơn.

Trong trường hợp này, chỉ biết độ sâu của một đường đi hoặc chỉ đếm số mức của cây là chưa đủ để kết luận thời gian chạy. Cần xem **chi phí tại mỗi nút, số nút ở từng mức, kích thước các bài toán con và độ sâu của mọi đường đi**. Bài học này trình bày cách đọc cây đệ quy không cân bằng, cộng chi phí theo mức và phân tích các thuật toán có đường đi dài ngắn khác nhau.

## 1. Cây đệ quy biểu diễn điều gì?

Xét một thuật toán giải bài toán kích thước \(n\). Mỗi lời gọi có thể:

- Thực hiện một lượng công việc trực tiếp \(g(n)\).
- Sinh ra một hoặc nhiều lời gọi con có kích thước \(n_1,n_2,\ldots,n_k\).
- Dừng tại trường hợp cơ sở khi kích thước đủ nhỏ.

Hệ thức truy hồi tổng quát có dạng:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+g(n)
\]

với các điều kiện cơ sở được xác định riêng. Nếu số nhánh hoặc kích thước bài toán con thay đổi theo dữ liệu, số \(k\) và các \(n_i\) cũng có thể thay đổi.

Trong cây đệ quy:

- Gốc là lời gọi ban đầu với kích thước \(n\).
- Mỗi nút trong biểu diễn một lời gọi chưa kết thúc.
- Cạnh nối một lời gọi với lời gọi con do nó tạo ra.
- Nút lá là lời gọi đạt trường hợp cơ sở.
- Độ sâu của nút là số cạnh từ gốc đến nút đó.
- Độ cao của cây là độ sâu lớn nhất của một nút lá.

Nếu \(g(m)\) là chi phí trực tiếp tại nút có kích thước \(m\), tổng thời gian có thể được tính bằng:

\[
T(n)=\sum_{v\in\text{nút trong}}g(\operatorname{size}(v))
+\sum_{v\in\text{lá}}T_{\mathrm{base}}(v)
\]

Công thức nhắc ta rằng tổng chi phí phụ thuộc toàn bộ nút của cây, không chỉ nhánh sâu nhất.

## 2. Độ sâu các đường đi có thể khác nhau

Một cây đệ quy không cân bằng có thể có các đường đi từ gốc đến lá dài ngắn khác nhau. Một nhánh có thể nhanh chóng chạm trường hợp cơ sở, trong khi nhánh khác tiếp tục tạo bài toán con.

Có ba đại lượng cần phân biệt:

- **Độ sâu nhỏ nhất:** số bước ít nhất từ gốc đến một lá.
- **Độ sâu lớn nhất:** số bước nhiều nhất từ gốc đến một lá, cũng là độ cao của cây.
- **Độ sâu trung bình có trọng số:** trung bình độ sâu của lá theo trọng số hoặc xác suất gắn với chúng, nếu bài toán cần đại lượng trung bình.

Độ sâu lớn nhất thường quyết định số khung lời gọi đệ quy có thể đồng thời tồn tại trên một luồng thực thi tuần tự. Nhưng nó không tự quyết định tổng thời gian. Một cây có độ sâu \(O(\log n)\) vẫn có thể có \(\Theta(n)\) hoặc nhiều nút; một cây có độ sâu \(\Theta(n)\) cũng có thể chỉ là một chuỗi gồm \(\Theta(n)\) nút.

Ví dụ đơn giản:

- Một cây chỉ có một nhánh con ở mỗi nút, dài \(n\), có độ sâu \(\Theta(n)\) và \(\Theta(n)\) nút.
- Một cây nhị phân cân bằng có độ sâu \(\Theta(\log n)\) nhưng có thể có \(\Theta(n)\) nút nếu có \(\Theta(n)\) lá.

Do đó, hãy tính tổng công việc của cây sau khi xác định độ sâu và cấu trúc phân nhánh.

## 3. Cộng chi phí theo từng mức

Gọi \(W_d\) là tổng chi phí trực tiếp của tất cả nút ở độ sâu \(d\):

\[
W_d=\sum_{\substack{v:\operatorname{depth}(v)=d}}g(\operatorname{size}(v))
\]

Nếu độ sâu lớn nhất là \(H\), tổng chi phí là:

\[
T(n)=\sum_{d=0}^{H}W_d
\]

Cách tính này thường dễ hơn việc khai triển từng nhánh riêng lẻ. Quy trình là:

1. Xác định kích thước bài toán ở mỗi nút.
2. Tính chi phí trực tiếp của nút.
3. Cộng chi phí của các nút cùng độ sâu.
4. Tìm số mức và xử lý những nhánh đã kết thúc sớm.
5. Cộng chi phí các mức để được tổng thời gian.

Nếu mỗi mức có chi phí không vượt quá \(O(n)\) và có \(O(\log n)\) mức, tổng thời gian không vượt quá \(O(n\log n)\). Để kết luận \(\Theta(n\log n)\), còn cần chứng minh có \(\Omega(\log n)\) mức mà tổng chi phí ở mỗi mức đủ lớn, hoặc đưa ra một cận dưới tương đương.

Không được mặc định mỗi mức luôn có chi phí bằng nhau. Trong cây không cân bằng, một số nhánh có thể đã dừng, nên tổng chi phí ở các mức gần đáy có thể giảm.

## 4. Ví dụ: chia thành hai phần có tỷ lệ khác nhau

Xét thuật toán chia bài toán kích thước \(n\) thành hai bài toán con gần bằng \(n/3\) và \(2n/3\), sau đó thực hiện công việc tuyến tính để kết hợp kết quả:

\[
T(n)=T(\lfloor n/3\rfloor)
+T(n-\lfloor n/3\rfloor)+\Theta(n)
\]

Giả sử các lời gọi có kích thước không quá 2 là trường hợp cơ sở. Hai kích thước con có tổng bằng \(n\), nhưng không bằng nhau khi \(n\) không chia hết cho 3 hoặc khi tỷ lệ chia khác nhau.

### 4.1. Độ sâu của nhánh ngắn và nhánh dài

Nếu luôn đi theo nhánh nhỏ hơn, kích thước giảm gần theo hệ số \(1/3\). Đường đi này chạm trường hợp cơ sở sau \(\Theta(\log_3 n)\) bước.

Nếu luôn đi theo nhánh lớn hơn, kích thước giảm gần theo hệ số \(2/3\). Đường đi này cần \(\Theta(\log_{3/2}n)\) bước.

Hai độ sâu có hằng số khác nhau, nhưng đều thuộc \(\Theta(\log n)\). Vì vậy cây không cân bằng ở từng nút, nhưng chiều cao tổng thể vẫn là logarithmic.

### 4.2. Chi phí ở một mức

Ở một mức mà tất cả các nút vẫn còn lớn hơn trường hợp cơ sở, tổng kích thước bài toán của các nút ở mức đó vẫn là \(n\). Lý do là mỗi nút chia kích thước \(m\) thành hai phần có tổng đúng \(m\).

Nếu chi phí trực tiếp tại mỗi nút là \(\Theta(m)\), tổng chi phí ở mức đó là:

\[
W_d=\Theta\left(\sum_{v\text{ ở mức }d}\operatorname{size}(v)\right)
=\Theta(n)
\]

Trước khi nhánh ngắn nhất chạm trường hợp cơ sở, có \(\Theta(\log n)\) mức như vậy. Do đó tổng chi phí có cận dưới \(\Omega(n\log n)\).

Mặt khác, mọi nhánh đều giảm kích thước ít nhất theo một tỷ lệ hằng số khi \(n\) đủ lớn, nên chiều cao cây là \(O(\log n)\). Tổng kích thước các nút ở bất kỳ mức nào không vượt quá \(n\), vì những nhánh đã dừng không sinh thêm nút. Chi phí mỗi mức là \(O(n)\), do đó tổng chi phí là \(O(n\log n)\).

Kết hợp hai cận:

\[
T(n)=\Theta(n\log n)
\]

Ví dụ cho thấy các đường đi có thể dài khác nhau mà tổng thời gian vẫn có cùng bậc với cây cân bằng.

## 5. Ví dụ: quicksort và các mức độ lệch khác nhau

Quicksort chọn một phần tử làm chốt, phân hoạch các phần tử còn lại thành hai nhóm rồi sắp xếp đệ quy hai nhóm. Gọi \(k\) là số phần tử ở một phía của chốt. Kích thước hai bài toán con là \(k\) và \(n-k-1\).

Hệ thức cho một lần phân hoạch là:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n)
\]

với \(0\leq k\leq n-1\) và trường hợp cơ sở kích thước 0 hoặc 1.

### 5.1. Phân hoạch gần cân bằng

Nếu chốt thường chia dãy thành hai phần gần bằng nhau, cây đệ quy có độ sâu \(\Theta(\log n)\). Tổng kích thước các đoạn ở một mức không vượt quá \(n\), và chi phí phân hoạch của các đoạn đang hoạt động có tổng \(O(n)\).

Có \(\Theta(\log n)\) mức, do đó:

\[
T(n)=\Theta(n\log n)
\]

### 5.2. Phân hoạch lệch cực đại

Nếu chốt luôn là phần tử nhỏ nhất hoặc lớn nhất, một phía có 0 phần tử và phía kia có \(n-1\) phần tử:

\[
T(n)=T(0)+T(n-1)+\Theta(n)
\]

Bỏ qua chi phí hằng của nhánh rỗng:

\[
T(n)=T(n-1)+\Theta(n)
\]

Khai triển:

\[
T(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
\]

Suy ra:

\[
T(n)=\Theta(n^2)
\]

Cây lúc này gần như một đường thẳng: mỗi mức chỉ có một bài toán lớn tiếp tục, nhưng kích thước giảm một đơn vị. Độ sâu là \(\Theta(n)\), và chi phí ở các mức giảm dần từ \(n\) xuống 1.

### 5.3. Cây có nhánh nông và nhánh sâu

Trong thực tế, các lần phân hoạch không nhất thiết đều cân bằng hoặc đều lệch cực đại. Một số nhánh có thể kết thúc sớm, trong khi các nhánh khác tiếp tục sâu. Cây có thể chứa cả lá ở độ sâu nhỏ và lá ở độ sâu lớn.

Để phân tích một lần chạy cụ thể, cần xem các giá trị \(k\) ở từng nút. Để phân tích trường hợp xấu nhất, lấy cách phân hoạch gây tổng chi phí lớn nhất. Để phân tích kỳ vọng của quicksort ngẫu nhiên, phải tính kỳ vọng theo cách chọn chốt hoặc theo phân bố thứ tự đầu vào đã nêu. Không thể lấy một cây bất kỳ rồi gọi nó là cây trung bình.

## 6. Một đường đi dài không luôn đồng nghĩa với tổng thời gian lớn

Độ sâu lớn nhất cho biết số lời gọi lồng nhau tối đa, nhưng tổng thời gian còn phụ thuộc số lượng nút và chi phí tại từng nút.

Xét hai cây có cùng độ sâu \(H\):

- Cây A chỉ có một nút con tiếp tục ở mỗi mức. Tổng số nút là \(\Theta(H)\).
- Cây B có nhiều nhánh ở mỗi mức. Tổng số nút có thể lớn hơn rất nhiều, thậm chí theo hàm mũ của \(H\) nếu mỗi nút liên tục sinh hai con và không có nhánh nào dừng sớm.

Ngược lại, một cây có nhiều lá nông có thể chứa nhiều nút dù không có đường đi quá dài.

Vì vậy, không nên suy ra tổng thời gian chỉ từ độ sâu lớn nhất. Cần biết số nút ở mỗi mức hoặc tổng chi phí của tất cả nút.

Một cận tổng quát hữu ích là:

\[
T(n)\leq (H+1)\cdot \max_{0\leq d\leq H}W_d
\]

Nếu \(H=O(\log n)\) và mỗi \(W_d=O(n)\), suy ra \(T(n)=O(n\log n)\). Cận này là cận trên; muốn có cận dưới, phải chứng minh đủ nhiều mức có chi phí ít nhất \(\Omega(n)\) hoặc tính trực tiếp một phần cây có tổng chi phí tương ứng.

## 7. Đếm số nút và số lá

Trong cây đệ quy, số lá giúp hiểu có bao nhiêu bài toán cơ sở được giải. Tuy nhiên, số lá không luôn bằng kích thước đầu vào; quan hệ đó phụ thuộc cách chia.

Nếu mỗi nút trong là nút nhị phân có đúng hai con, cây nhị phân đầy đủ thỏa:

\[
L=I+1
\]

Trong đó \(L\) là số lá và \(I\) là số nút trong. Tổng số nút là:

\[
N=I+L=2L-1
\]

Do đó, nếu có \(\Theta(n)\) lá, số nút cũng là \(\Theta(n)\). Nếu mỗi nút có chi phí hằng số, tổng chi phí là \(\Theta(n)\).

Nếu cây có nút chỉ sinh một con, hoặc số con thay đổi, công thức trên không còn áp dụng trực tiếp. Khi đó, hãy đếm số cạnh: với một cây có \(N\) nút, tổng số cạnh luôn là \(N-1\). Nếu \(d(v)\) là số con của nút \(v\), ta có:

\[
\sum_{v\text{ là nút trong}}d(v)=N-1
\]

Quan hệ này giúp kiểm tra số nút và cấu trúc cây, nhưng để tính thời gian vẫn cần cộng chi phí tại các nút.

## 8. Định lý Master và giới hạn của nó

Định lý Master cổ điển thường áp dụng cho truy hồi có dạng:

\[
T(n)=aT(n/b)+f(n)
\]

với số nhánh \(a\), tỷ lệ chia \(b\) và kích thước các bài toán con bằng nhau hoặc có dạng tương đương theo giả định của định lý.

Với cây không cân bằng như:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

các bài toán con có kích thước khác nhau. Không nên áp dụng máy móc định lý Master bằng cách thay cả hai nhánh thành \(T(n/2)\). Có thể giải bằng cây đệ quy như phần trước hoặc dùng một định lý tổng quát hơn, chẳng hạn Akra–Bazzi, khi các điều kiện của định lý được thỏa mãn.

Với truy hồi có phân hoạch phụ thuộc dữ liệu như quicksort, cần xác định đang xét trường hợp xấu nhất, tốt nhất hay kỳ vọng. Một công thức duy nhất có thể cần phép cực đại, cực tiểu hoặc kỳ vọng trên các kích thước phân hoạch.

## 9. Phân tích bộ nhớ của cây không cân bằng

Cây đệ quy cũng giúp phân tích bộ nhớ, nhưng cần phân biệt bộ nhớ của toàn bộ cây với số khung lời gọi đồng thời.

Trong thực thi đệ quy tuần tự:

- Stack giữ các lời gọi trên một đường đi hiện tại.
- Khi một lời gọi con kết thúc, khung của nó có thể được giải phóng trước khi xử lý nhánh tiếp theo.
- Vì vậy, bộ nhớ stack thường tỷ lệ với độ sâu lớn nhất, không phải tổng số nút của cây.

Nếu mỗi khung lời gọi dùng \(O(1)\) bộ nhớ, stack là \(O(H)\). Cây có độ sâu \(O(\log n)\) thường cần stack \(O(\log n)\); cây lệch thành chuỗi độ sâu \(O(n)\) có thể cần stack \(O(n)\).

Với thực thi song song, nhiều nhánh có thể chạy đồng thời. Khi đó, bộ nhớ đỉnh có thể bao gồm khung lời gọi và dữ liệu tạm của nhiều nhánh cùng lúc. Nếu mỗi nhánh cấp phát một vùng dữ liệu riêng, tổng bộ nhớ có thể phụ thuộc số nhánh đang hoạt động và chính sách lập lịch.

Ngoài stack, phải tính các mảng phụ, bản sao đầu vào, bộ đệm và kết quả trung gian. Độ sâu cây chỉ là một phần của phân tích không gian.

## 10. Quy trình giải truy hồi bằng cây không cân bằng

Khi gặp một truy hồi có các bài toán con không cùng kích thước, hãy làm theo các bước:

1. **Viết đầy đủ truy hồi.** Liệt kê từng kích thước con, chi phí tại nút và trường hợp cơ sở.
2. **Kiểm tra tiến triển.** Mỗi bài toán con phải nhỏ hơn bài toán cha đủ để cuối cùng đạt trường hợp cơ sở.
3. **Vẽ vài mức đầu.** Ghi kích thước tại từng nút để nhận ra nhánh nông, nhánh sâu và số nhánh.
4. **Tìm cận chiều cao.** Dùng tỷ lệ giảm của nhánh lớn nhất để chặn độ sâu tối đa.
5. **Tìm cận cho chi phí mỗi mức.** Cộng \(g(m)\) của các nút cùng độ sâu; chú ý những nhánh đã kết thúc.
6. **Đếm nút hoặc lá nếu cần.** Dùng cấu trúc cây để tính số lời gọi và chi phí trường hợp cơ sở.
7. **Cộng chi phí toàn cây.** Tính \(\sum_d W_d\), không chỉ lấy chi phí của một đường đi.
8. **Chứng minh cả cận trên và cận dưới.** Cận trên giới hạn mọi mức; cận dưới xác định đủ mức hoặc đủ nút có chi phí đáng kể.
9. **Phân tích riêng bộ nhớ.** Dùng độ sâu để ước lượng stack và tính thêm dữ liệu tạm hoặc nhánh chạy đồng thời.
10. **Xác định loại bảo đảm.** Nêu rõ kết quả là tốt nhất, xấu nhất, trung bình hay kỳ vọng theo lựa chọn ngẫu nhiên.

## 11. Bài tập tự luyện

1. Một thuật toán chia \(n\) thành hai bài toán con kích thước gần \(n/3\) và \(2n/3\), rồi thực hiện \(\Theta(n)\) thao tác kết hợp. Hãy xác định cận độ sâu của nhánh ngắn nhất và dài nhất.
2. Với truy hồi \(T(n)=T(\lfloor n/3\rfloor)+T(n-\lfloor n/3\rfloor)+\Theta(n)\), hãy giải thích vì sao tổng kích thước các nút ở một mức chưa kết thúc vẫn không vượt quá \(n\).
3. Quicksort luôn chọn chốt nhỏ nhất. Hãy viết truy hồi, mô tả cây và tính tổng chi phí.
4. Một cây đệ quy có độ sâu \(O(\log n)\), mỗi nút có chi phí hằng số. Vì sao chưa thể kết luận tổng thời gian là \(O(\log n)\)?
5. Một cây có nhiều lá ở độ sâu nhỏ và một số lá ở độ sâu lớn. Đại lượng nào quyết định stack của thực thi đệ quy tuần tự? Đại lượng nào quyết định tổng thời gian?
6. Giải thích vì sao định lý Master cổ điển không áp dụng trực tiếp cho truy hồi có hai nhánh kích thước \(n/3\) và \(2n/3\).
7. So sánh bộ nhớ đỉnh khi hai nhánh được chạy tuần tự và khi chúng được chạy đồng thời.

Cây đệ quy không cân bằng cần được phân tích bằng toàn bộ cấu trúc của nó. Độ sâu lớn nhất cho biết đường đi dài nhất và thường giúp ước lượng stack; tổng thời gian được xác định bằng cách cộng chi phí tại mọi nút hoặc theo từng mức. Khi các đường đi có độ sâu khác nhau, việc xác định rõ kích thước nhánh, số nút, chi phí cục bộ và những nhánh đã kết thúc giúp ta giải truy hồi chính xác và chọn đúng loại bảo đảm.
