# Số lời gọi đệ quy khác với số khung ngăn xếp cùng tồn tại

Khi phân tích một thuật toán đệ quy, ta thường đếm số lần hàm tự gọi chính nó. Tuy nhiên, **tổng số lời gọi trong toàn bộ quá trình chạy** không phải là **số lời gọi đang hoạt động cùng một lúc**. Sự khác biệt này quyết định cách tính bộ nhớ ngăn xếp.

Một lời gọi đệ quy tạo ra một khung ngăn xếp (stack frame) để lưu trạng thái cần thiết như tham số, biến cục bộ, địa chỉ quay về và thông tin thực thi khác. Khung này thường được giữ lại cho đến khi lời gọi hoàn tất. Khi lời gọi con trả về, khung của nó được giải phóng và lời gọi cha tiếp tục. Vì vậy, một thuật toán có thể tạo ra rất nhiều lời gọi theo thời gian nhưng chỉ giữ một số lượng nhỏ khung ngăn xếp đồng thời.

Để phân tích đúng không gian của thuật toán, cần tách ba đại lượng: tổng số lời gọi, độ sâu đệ quy lớn nhất và tổng dung lượng các khung đang hoạt động tại thời điểm đỉnh.

## 1. Cây lời gọi và hai cách đếm khác nhau

Có thể biểu diễn quá trình đệ quy bằng **cây lời gọi (recursion tree)**:

- Mỗi nút là một lần gọi hàm.
- Cạnh từ nút cha đến nút con biểu diễn một lời gọi đệ quy được phát sinh.
- Gốc là lời gọi ban đầu.
- Lá là những lời gọi đi đến trường hợp cơ sở hoặc không tiếp tục gọi đệ quy.

Từ cây này, ta phân biệt:

**Tổng số lời gọi \(C(n)\):** số nút của toàn bộ cây lời gọi. Đại lượng này đếm tất cả lời gọi đã được thực hiện trong suốt quá trình chạy, kể cả những lời gọi đã kết thúc.

**Độ sâu đệ quy lớn nhất \(D(n)\):** số nút tối đa trên một đường đi từ gốc đến lá, tính cả lời gọi ban đầu. Trong cách thực thi đệ quy tuần tự thông thường, đây là số lời gọi có thể đang hoạt động đồng thời ở thời điểm sâu nhất.

Nếu mọi lời gọi có một khung ngăn xếp kích thước không vượt quá hằng số \(s\), thì dung lượng ngăn xếp cực đại có cận:

\[
S_{\mathrm{stack}}(n)=O(sD(n))=O(D(n)).
\]

Nếu kích thước khung thay đổi theo lời gọi, phải cộng kích thước các khung trên đường đi đang hoạt động:

\[
S_{\mathrm{stack}}(n)
=
\max_{\text{thời điểm }t}
\sum_{f\in\text{các khung đang hoạt động tại }t}
\operatorname{size}(f).
\]

Do đó, chỉ biết \(C(n)\) chưa đủ để suy ra bộ nhớ ngăn xếp. Cần biết cấu trúc cây lời gọi, cách thực thi và lượng trạng thái mỗi khung lưu giữ.

## 2. Vì sao tổng số lời gọi không bằng số khung cùng tồn tại?

Trong thực thi đệ quy tuần tự, một lời gọi cha tạm dừng khi chờ lời gọi con. Lời gọi con có thể tạo thêm lời gọi cháu, nhưng khi nhánh đó hoàn tất, các khung con được tháo khỏi ngăn xếp theo thứ tự ngược với lúc tạo ra. Sau đó chương trình mới tiếp tục phần còn lại của lời gọi cha.

Ví dụ, một lời gọi có hai lời gọi con được thực hiện lần lượt:

~~~text
call A
├── call B
│   └── call D
└── call C
~~~

Khi xử lý nhánh B, các lời gọi A, B và D có thể cùng hoạt động. Sau khi D và B trả về, khung của chúng được giải phóng. Khi chương trình chuyển sang C, khung D và B không còn trên ngăn xếp; các khung đang hoạt động là A và C.

Cây có năm lời gọi, nhưng số lời gọi cùng tồn tại tại một thời điểm không phải năm. Trong ví dụ này, độ sâu lớn nhất là ba khung.

Đối với một cây lời gọi được duyệt theo chiều sâu, số khung đồng thời phụ thuộc vào đường đi sâu nhất, không phụ thuộc trực tiếp vào tổng số nút của cây.

## 3. Ví dụ: Fibonacci đệ quy có số lời gọi tăng theo hàm mũ

Xét cách cài đặt Fibonacci trực tiếp:

~~~python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Với \(n>1\), mỗi lời gọi tạo ra hai lời gọi con: một lời gọi với \(n-1\), một lời gọi với \(n-2\). Nếu đếm cả lời gọi ban đầu và các lời gọi cơ sở, tổng số lời gọi \(C(n)\) thỏa mãn:

\[
C(n)=1+C(n-1)+C(n-2),
\]

với:

\[
C(0)=C(1)=1.
\]

Đây là hệ thức truy hồi có tốc độ tăng theo hàm mũ. Ta có:

\[
C(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Như vậy, tổng số lời gọi tăng rất nhanh theo \(n\).

Nhưng xét số khung ngăn xếp cùng tồn tại. Để đạt độ sâu lớn nhất, chương trình có thể đi theo nhánh \(fib(n-1)\), rồi tiếp tục theo nhánh \(fib(n-2)\), cho đến trường hợp cơ sở. Mỗi bước giảm đối số một đơn vị trên đường đi này. Nếu tính cả lời gọi ban đầu, độ sâu lớn nhất là:

\[
D(n)=n
\]

với \(n\ge1\).

Mỗi khung của hàm này chỉ giữ một số ít thông tin như giá trị \(n\), trạng thái tính toán và giá trị tạm cần thiết. Nếu xem kích thước mỗi khung là \(O(1)\), bộ nhớ ngăn xếp cực đại là:

\[
S_{\mathrm{stack}}(n)=\Theta(n).
\]

Hai kết quả của cùng một thuật toán:

| Đại lượng | Tốc độ tăng |
|---|---|
| Tổng số lời gọi \(C(n)\) | \(\Theta(\varphi^n)\) |
| Số khung ngăn xếp cực đại \(D(n)\) | \(\Theta(n)\) |
| Bộ nhớ ngăn xếp khi mỗi khung \(O(1)\) | \(\Theta(n)\) |

Fibonacci đệ quy là ví dụ rõ ràng cho thấy số lời gọi toàn bộ có thể tăng theo hàm mũ trong khi số khung ngăn xếp cùng tồn tại chỉ tăng tuyến tính. Các nhánh đệ quy được thực hiện tuần tự; kết quả của nhánh thứ nhất được trả về trước khi nhánh tiếp theo hoàn tất.

Lưu ý: phân tích trên giả định cách thực thi đệ quy thông thường, không chạy hai lời gọi con song song. Nếu triển khai song song các nhánh, số tác vụ và trạng thái hoạt động đồng thời có thể khác.

## 4. Ví dụ: duyệt cây nhị phân

Xét hàm duyệt cây theo thứ tự trước (preorder):

~~~python
def preorder(node):
    if node is None:
        return

    visit(node)
    preorder(node.left)
    preorder(node.right)
~~~

Giả sử cây có \(n\) nút thực. Mỗi nút được thăm một lần; nếu cả lời gọi với nút rỗng cũng được tính, số lời gọi còn bao gồm các nhánh kết thúc tại con rỗng. Tổng số lời gọi vẫn là \(\Theta(n)\).

Tuy nhiên, số khung ngăn xếp cực đại phụ thuộc vào **chiều cao cây** \(h\):

\[
D(n)=\Theta(h+1).
\]

- Nếu cây cân bằng, chiều cao \(h=\Theta(\log n)\), nên ngăn xếp đệ quy là \(O(\log n)\).
- Nếu cây lệch hoàn toàn như một danh sách liên kết, chiều cao \(h=\Theta(n)\), nên ngăn xếp đệ quy là \(O(n)\).

Do đó, hai cây có cùng số nút vẫn có thể cần lượng bộ nhớ ngăn xếp rất khác nhau.

**Cây cân bằng** có các nhánh phân bố tương đối đều:

~~~text
        A
      /   \
     B     C
    / \   / \
   D   E F   G
~~~

Với \(n\) nút, chiều cao là \(\Theta(\log n)\), nên stack space là \(O(\log n)\).

**Cây lệch** có mỗi nút chỉ còn một nhánh con:

~~~text
A
 \
  B
   \
    C
     \
      D
~~~

Với \(n\) nút, chiều cao là \(\Theta(n)\), nên stack space là \(O(n)\).

Điều này cũng giải thích vì sao phân tích bộ nhớ cho thuật toán đệ quy trên cây thường cần biểu diễn theo chiều cao \(h\), sau đó mới thay \(h\) bằng \(\log n\) hoặc \(n\) tùy cấu trúc cây. Không thể chỉ đếm số nút rồi kết luận số khung ngăn xếp.

## 5. Ví dụ: Merge Sort có nhiều lời gọi nhưng độ sâu nhỏ

Merge Sort chia dãy thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn kết quả. Với \(n\) là lũy thừa của 2, ta có thể mô tả số lời gọi:

\[
C(n)=2C(n/2)+1
\]

với \(C(1)=1\), nếu tính cả lời gọi tại các nút trong và các lá. Cây lời gọi có \(n\) lá và \(n-1\) nút trong, nên:

\[
C(n)=2n-1=\Theta(n).
\]

Trong khi đó, mỗi nhánh giảm kích thước bài toán còn một nửa. Độ sâu đệ quy thỏa mãn:

\[
D(n)=1+D(n/2)=\Theta(\log n).
\]

Nếu mỗi khung ngăn xếp chỉ giữ các chỉ số đoạn, tham chiếu mảng và một số biến điều khiển có kích thước hằng số, bộ nhớ ngăn xếp là:

\[
S_{\mathrm{stack}}(n)=O(\log n).
\]

Tuy nhiên, Merge Sort còn cần bộ nhớ cho thao tác trộn. Một bộ đệm phụ có thể chứa \(\Theta(n)\) phần tử. Vì thế, với cách cài đặt thông dụng dùng mảng phụ:

- Ngăn xếp đệ quy: \(O(\log n)\).
- Bộ đệm trộn: \(O(n)\).
- Tổng không gian phụ: \(O(n)\).

Đây là một phân biệt quan trọng: **stack space** chỉ là phần bộ nhớ dành cho các lời gọi đang hoạt động; **auxiliary space** còn bao gồm mảng phụ, cấu trúc dữ liệu tạm và các vùng cấp phát khác.

## 6. Tính độ sâu bằng hệ thức truy hồi

Đối với thuật toán đệ quy, ta có thể lập một hệ thức riêng cho độ sâu thay vì dùng hệ thức đếm tổng số lời gọi.

Nếu một lời gọi kích thước \(n\) tạo ra các lời gọi con có kích thước \(n_1,n_2,\ldots,n_k\) và được thực thi tuần tự theo chiều sâu, độ sâu lớn nhất thỏa mãn:

\[
D(n)=1+\max_{1\le i\le k}D(n_i)
\]

với \(D(n)=1\) tại trường hợp cơ sở, nếu tính lời gọi cơ sở là một khung.

Dấu **max** xuất hiện vì các nhánh được thực hiện lần lượt. Khi một nhánh hoàn tất, khung của nhánh đó được tháo ra trước khi nhánh kế tiếp đi sâu. Độ sâu đỉnh do nhánh sâu nhất quyết định.

Ngược lại, tổng số lời gọi thường được tính bằng cách cộng số lời gọi của tất cả nhánh:

\[
C(n)=1+\sum_{i=1}^{k}C(n_i).
\]

Hai hệ thức có cấu trúc khác nhau:

- \(C(n)\) dùng tổng để đếm tất cả lời gọi.
- \(D(n)\) dùng giá trị lớn nhất để đếm số tầng lời gọi cùng tồn tại trong thực thi tuần tự.

Ví dụ, với một lời gọi tạo ra hai bài toán con cùng kích thước \(n/2\):

\[
C(n)=1+2C(n/2),
\qquad
D(n)=1+D(n/2).
\]

Với trường hợp cơ sở kích thước 1, ta có \(C(n)=\Theta(n)\), nhưng \(D(n)=\Theta(\log n)\). Tổng số lời gọi tuyến tính không có nghĩa ngăn xếp cũng cần tuyến tính khung.

## 7. Dung lượng mỗi khung cũng ảnh hưởng đến bộ nhớ

Độ sâu đệ quy cho biết số khung cùng tồn tại, nhưng không phải lúc nào mỗi khung cũng có cùng kích thước.

Một khung có thể chứa:

- Tham số và biến cục bộ.
- Các giá trị tạm cần dùng sau khi lời gọi con trả về.
- Địa chỉ quay về và trạng thái thực thi.
- Vùng dữ liệu cục bộ có kích thước phụ thuộc đầu vào, nếu ngôn ngữ hoặc cách triển khai cho phép.

Nếu mỗi khung dùng \(O(1)\) bộ nhớ, stack space thường cùng bậc với độ sâu. Nhưng nếu lời gọi ở mức \(i\) giữ một mảng cục bộ kích thước \(m_i\), bộ nhớ cực đại cần cộng kích thước của tất cả khung đang hoạt động trên đường đi:

\[
S_{\mathrm{stack}}(n)
=
O\left(\max_{\text{đường đi hoạt động}}
\sum_i s_i\right),
\]

trong đó \(s_i\) là kích thước khung tại mức \(i\).

Ví dụ, nếu mỗi mức giữ một mảng có kích thước giảm một nửa, tổng dung lượng trên đường đi có dạng:

\[
n+\frac n2+\frac n4+\cdots=O(n).
\]

Nếu chỉ đếm số khung mà không xét dữ liệu mỗi khung giữ lại, ta có thể đánh giá thấp bộ nhớ ngăn xếp.

## 8. Đệ quy đuôi và tối ưu hóa của trình biên dịch

Một lời gọi đệ quy là **đệ quy đuôi (tail recursion)** khi kết quả của lời gọi đệ quy được trả về trực tiếp, không còn phép tính nào cần thực hiện trong khung hiện tại sau khi lời gọi con kết thúc.

Ví dụ về dạng đệ quy đuôi:

~~~python
def factorial_tail(n, acc=1):
    if n <= 1:
        return acc
    return factorial_tail(n - 1, acc * n)
~~~

Về mặt thuật toán, nếu mỗi lời gọi tạo một khung mới và giữ khung cha, độ sâu có thể là \(\Theta(n)\). Một số ngôn ngữ hoặc trình biên dịch hỗ trợ **tail-call optimization (TCO)**, biến lời gọi đuôi thành bước nhảy hoặc vòng lặp để tái sử dụng khung hiện tại. Khi TCO được áp dụng, bộ nhớ ngăn xếp có thể giảm xuống \(O(1)\).

Không phải môi trường chạy nào cũng bảo đảm TCO. Vì vậy, khi phân tích chương trình cụ thể, cần kiểm tra ngôn ngữ, trình biên dịch và cấu hình tối ưu hóa. Không nên mặc định mọi đệ quy đuôi đều dùng bộ nhớ hằng số.

## 9. Đệ quy tuần tự và đệ quy song song

Các công thức dùng độ sâu lớn nhất ở trên giả định các lời gọi con được thực hiện tuần tự theo kiểu depth-first. Nếu thuật toán khởi chạy nhiều nhánh đệ quy đồng thời trên các bộ xử lý khác nhau, nhiều nhánh có thể cùng hoạt động.

Trong trường hợp song song:

- Tổng số lời gọi vẫn đếm toàn bộ nút trong cây công việc.
- Độ sâu cây vẫn biểu diễn số mức phụ thuộc trên đường dài nhất.
- Số khung hoặc tác vụ đang tồn tại đồng thời còn phụ thuộc cách lập lịch, số bộ xử lý, hàng đợi tác vụ và việc runtime giữ lại trạng thái của các nhánh.

Vì vậy, độ sâu cây không phải lúc nào cũng đủ để mô tả toàn bộ bộ nhớ của một chương trình đệ quy song song. Cần phân tích thêm số tác vụ đang chờ, dữ liệu được chia sẻ, dữ liệu cục bộ và chi phí của bộ lập lịch.

## 10. Cách phân tích không gian cho thuật toán đệ quy

Có thể áp dụng quy trình sau:

1. **Vẽ hoặc mô tả cây lời gọi.** Xác định mỗi lời gọi tạo ra những lời gọi con nào.
2. **Đếm tổng số lời gọi.** Lập hệ thức \(C(n)\) bằng cách cộng số lời gọi ở tất cả nhánh.
3. **Tìm đường đi sâu nhất.** Lập hệ thức \(D(n)\) bằng cách lấy nhánh sâu nhất.
4. **Xác định kích thước khung.** Kiểm tra tham số, biến cục bộ và dữ liệu tạm mà mỗi lời gọi giữ lại.
5. **Tính stack space.** Cộng kích thước các khung đồng thời trên đường đi hoạt động sâu nhất.
6. **Tính các bộ nhớ phụ khác.** Bao gồm mảng phụ, cấu trúc dữ liệu, bộ đệm và vùng cấp phát trên heap.
7. **Kiểm tra cách thực thi.** Xác định lời gọi chạy tuần tự hay song song và môi trường có tối ưu hóa đệ quy đuôi hay không.
8. **Công bố rõ kết quả.** Tách tổng số lời gọi, độ sâu đệ quy, stack space và tổng auxiliary space.

Một bảng ghi kết quả có thể giúp tránh nhập nhằng:

| Đại lượng | Câu hỏi | Cách phân tích điển hình |
|---|---|---|
| Tổng số lời gọi | Có bao nhiêu lần gọi được thực hiện trong toàn bộ quá trình? | Tổng số nút của cây lời gọi |
| Độ sâu đệ quy | Có bao nhiêu lời gọi cùng hoạt động ở thời điểm sâu nhất? | Số nút trên đường đi sâu nhất |
| Stack space | Các khung đang hoạt động chiếm bao nhiêu bộ nhớ? | Tổng kích thước khung trên đường đi hoạt động |
| Auxiliary space | Thuật toán cần tổng cộng bao nhiêu bộ nhớ phụ? | Stack space cộng các vùng nhớ phụ khác |

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Có \(n\) lời gọi trong toàn bộ chương trình thì cần \(O(n)\) khung ngăn xếp. | Các lời gọi có thể diễn ra tuần tự; chỉ những khung chưa trả về mới cùng tồn tại. |
| Cây lời gọi có nhiều nút thì độ sâu cũng lớn. | Tổng số nút và chiều cao cây là hai đại lượng khác nhau. |
| Fibonacci đệ quy có số lời gọi hàm mũ nên stack space cũng hàm mũ. | Trong thực thi tuần tự, số khung cực đại chỉ theo đường đi sâu nhất, là \(O(n)\). |
| Độ sâu đệ quy luôn bằng bộ nhớ phụ. | Còn phải tính kích thước từng khung và các mảng, bộ đệm hay cấu trúc dữ liệu phụ. |
| Đệ quy đuôi luôn dùng \(O(1)\) stack space. | Chỉ khi môi trường thực thi thực sự áp dụng tối ưu hóa lời gọi đuôi. |
| Đệ quy song song có stack space bằng độ sâu cây. | Nhiều nhánh có thể đồng thời giữ trạng thái; phải tính cả tác vụ đang chờ và chi phí lập lịch. |
| Bộ nhớ ngăn xếp và heap là cùng một vùng. | Khung lời gọi thường nằm trên call stack; dữ liệu cấp phát động thường nằm trên heap hoặc vùng quản lý riêng. |

Khi phân tích một thuật toán đệ quy, hãy đếm riêng tổng số lần gọi và số khung hoạt động cùng lúc. Tổng số lời gọi phản ánh lượng công việc được thực hiện; đường đi sâu nhất phản ánh độ sâu đệ quy trong thực thi tuần tự; kích thước các khung và dữ liệu phụ quyết định lượng bộ nhớ thực sự cần giữ.
